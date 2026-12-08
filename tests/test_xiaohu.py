import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

from rsshub.extensions import cache
from tests.base import BaseTestCase

NS = {'a': 'http://www.w3.org/2005/Atom'}
DAYS = {'days': [{'d': '2026-12-08', 'n': 1100}, {'d': '2026-12-07', 'n': 900}]}
ACCOUNTS = {
    'sama': {'n': 'Sam Altman', 'g': 'founder', 'r': 'OpenAI CEO'},
    'Gradio': {'n': 'Gradio', 'g': 'company', 'r': '机器学习应用构建工具'},
}


def day_payload():
    return {'date': '2026-12-08', 'tw': [
        {
            'id': '1', 'h': 'sama', 'k': 'post',
            'tx': '我们发布了新模型 <script>alert(1)</script>',
            'o': 'We shipped a new model',
            'u': 'https://x.com/sama/status/1', 'at': '2026-12-08T10:00:00Z',
            'lk': 100, 'rt': 20, 'vw': 5000, 'c': '模型发布',
            'm': [{'u': 'https://pic.xiaohu.ai/a.webp'},
                  {'u': 'javascript:alert(1)', 'v': True}],
        },
        {
            'id': '2', 'h': 'Gradio', 'k': 'rt', 'tx': '', 'o': '',
            'u': 'https://x.com/Gradio/status/2', 'at': '2026-12-08T11:00:00Z',
            'in': {'h': 'sama', 'tx': '被转推的原文',
                   'u': 'https://x.com/sama/status/9', 'm': []},
        },
        {
            'id': '3', 'h': 'sama', 'k': 'quote',
            'tx': '值得一读', 'o': '',
            'u': 'https://x.com/sama/status/3', 'at': '2026-12-08T09:00:00Z',
            'in': {'h': 'Gradio', 'tx': '引用内容',
                   'u': 'https://x.com/Gradio/status/8'},
        },
        {'id': '4', 'h': 'sama', 'k': 'post', 'tx': '', 'o': '',
         'u': 'https://x.com/sama/status/4', 'at': '2026-12-08T08:00:00Z',
         'm': [{'u': 'https://pic.xiaohu.ai/b.webp'}]},
        {'id': '1', 'h': 'sama', 'k': 'post', 'tx': '重复',
         'u': 'https://x.com/sama/status/1', 'at': '2026-12-08T07:00:00Z'},
        {'h': 'sama', 'k': 'post', 'tx': '无 id'},
    ], 'acc': ACCOUNTS}


def fake_get(url, **kwargs):
    response = Mock()
    response.json.return_value = dict(DAYS) if url.endswith('/days') else day_payload()
    return response


class XiaohuTestCase(BaseTestCase):
    def test_feed_renders_tweets_in_reverse_chronological_order(self):
        cache.clear()
        with patch('requests.get', side_effect=fake_get):
            result = self.client.get('/xiaohu/x')
        self.assertEqual(result.status_code, 200)
        root = ET.fromstring(result.data)
        titles = [entry.findtext('a:title', '', NS) for entry in root.findall('a:entry', NS)]
        self.assertEqual(len(titles), 4)
        self.assertIn('转推 @sama', titles[0])
        self.assertTrue(titles[1].startswith('Sam Altman：'))
        contents = [entry.findtext('a:content', '', NS) for entry in root.findall('a:entry', NS)]
        self.assertIn('&lt;script&gt;', contents[1])
        self.assertIn('https://pic.xiaohu.ai/a.webp', contents[1])
        self.assertNotIn('javascript:', ''.join(contents))
        self.assertIn('引用内容', contents[2])
        self.assertIn('被转推的原文', contents[0])
        self.assertIn('[图片/视频]', titles[3])

    def test_default_limit_and_query_filters(self):
        cache.clear()
        with patch('requests.get', side_effect=fake_get):
            feed = self.client.get('/xiaohu/x?account=Gradio')
            root = ET.fromstring(feed.data)
            self.assertEqual(len(root.findall('a:entry', NS)), 1)
            capped = self.client.get('/xiaohu/x?limit=2')
            self.assertEqual(len(ET.fromstring(capped.data).findall('a:entry', NS)), 2)
            missing = self.client.get('/xiaohu/x?account=nobody')
        self.assertEqual(missing.status_code, 404)

    def test_invalid_parameters_do_not_fetch(self):
        cache.clear()
        with patch('requests.get') as get:
            for query in ('lang=xx', 'date=2026-13-01', 'date=2026-02-30', 'date=yesterday'):
                self.assertEqual(self.client.get('/xiaohu/x?' + query).status_code, 400)
            get.assert_not_called()
        with patch('requests.get', side_effect=fake_get):
            self.assertEqual(self.client.get('/xiaohu/x?date=2020-01-01').status_code, 404)

    def test_upstream_failure_is_not_cached(self):
        cache.clear()
        broken = Mock()
        broken.json.return_value = {'oops': True}
        calls = []

        def side_effect(url, **kwargs):
            calls.append(url)
            return broken if len(calls) == 1 else fake_get(url)

        with patch('requests.get', side_effect=side_effect) as get:
            self.assertEqual(self.client.get('/xiaohu/x').status_code, 502)
            result = self.client.get('/xiaohu/x')
            self.assertEqual(result.status_code, 200)
            ET.fromstring(result.data)
            self.assertEqual(get.call_count, 3)

    def test_parser_sanitizes_and_dedupes_without_network(self):
        from rsshub.spiders.xiaohu.x import parse_item
        tweet = {'id': '5', 'h': 'SAMA', 'k': 'post', 'tx': '\x00hello',
                 'o': 'hello', 'u': 'ftp://evil/5', 'at': '2026-12-08T00:00:00Z',
                 'm': [{'u': 'http://ok/img.png'}]}
        self.assertIsNone(parse_item(tweet, ACCOUNTS))
        tweet['u'] = 'https://x.com/sama/status/5'
        item = parse_item(tweet, ACCOUNTS)
        self.assertNotIn('\x00', item['description'])
        self.assertIn('Sam Altman', item['title'])
        self.assertIn('http://ok/img.png', item['description'])


if __name__ == '__main__':
    unittest.main()
