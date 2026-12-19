import unittest
from unittest.mock import Mock, patch

import sign


SLIDER_URL = "https://www.52pojie.cn/waf_slider_verify"
HOME_URL = "https://www.52pojie.cn/"
NAVIGATION_ERROR = RuntimeError("Execution context was destroyed, most likely because of a navigation.")


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.page.url = SLIDER_URL
        self.state = {
            "bg": "background",
            "blk": "block",
            "block": {"x": 2},
            "slider": {"x": 0, "y": 0, "w": 10, "h": 10},
        }
        patches = (
            patch.object(sign.time, "sleep"),
            patch.object(sign, "_b64_img", return_value=object()),
            patch.object(sign, "_find_gap", return_value=(100, "test")),
            patch.object(sign, "_slide_drag"),
            patch.object(sign, "shot"),
            patch.object(sign, "log"),
        )
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def test_slider_poll_navigation_to_next_page(self):
        def evaluate(js):
            self.assertEqual(js, sign.SLIDER_JS)
            if self.page.evaluate.call_count == 1:
                return self.state
            self.page.url = HOME_URL
            raise NAVIGATION_ERROR

        self.page.evaluate.side_effect = evaluate
        self.assertTrue(sign.solve_slider(self.page, max_rounds=1))
        self.page.wait_for_load_state.assert_called_once_with("domcontentloaded", timeout=10000)

    def test_slider_poll_navigation_stays_then_recovers(self):
        self.page.evaluate.side_effect = [self.state, NAVIGATION_ERROR, {"block": {"x": 2}}]
        self.assertFalse(sign.solve_slider(self.page, max_rounds=1))
        self.assertEqual(self.page.evaluate.call_count, 3)
        self.page.wait_for_load_state.assert_called_once_with("domcontentloaded", timeout=10000)
        self.page.reload.assert_called_once_with(wait_until="domcontentloaded", timeout=60000)

    def test_slider_selector_timeout_after_navigation(self):
        self.page.wait_for_selector.side_effect = TimeoutError("canvas not found")
        self.page.url = HOME_URL
        self.assertTrue(sign.solve_slider(self.page, max_rounds=1))
        self.page.evaluate.assert_not_called()

    def test_slider_initial_evaluate_navigation(self):
        self.page.evaluate.side_effect = NAVIGATION_ERROR
        self.page.wait_for_load_state.side_effect = lambda *args, **kwargs: setattr(self.page, "url", HOME_URL)
        self.assertTrue(sign.solve_slider(self.page, max_rounds=1))

    def test_captcha_evaluate_navigation(self):
        self.page.url = "https://www.52pojie.cn/waf_text_verify"
        self.page.evaluate.side_effect = NAVIGATION_ERROR
        self.page.wait_for_load_state.side_effect = lambda *args, **kwargs: setattr(self.page, "url", HOME_URL)
        with patch.object(sign, "_OCR", object()), patch.object(sign, "probe", return_value={"verify": False, "challenge": False}) as probe:
            self.assertTrue(sign.solve_captcha(self.page, max_rounds=1))
        probe.assert_called_once_with(self.page)
        self.page.wait_for_load_state.assert_called_once_with("domcontentloaded", timeout=10000)

    def test_captcha_evaluate_navigation_still_verifying(self):
        self.page.url = HOME_URL
        self.page.evaluate.side_effect = NAVIGATION_ERROR
        with patch.object(sign, "_OCR", object()), patch.object(sign, "probe", return_value={"verify": True, "challenge": False}) as probe:
            self.assertFalse(sign.solve_captcha(self.page, max_rounds=1))
        probe.assert_called_once_with(self.page)
        self.page.wait_for_load_state.assert_called_once_with("domcontentloaded", timeout=10000)


if __name__ == "__main__":
    unittest.main()
