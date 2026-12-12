"""
Số liệu kiểm thử được ghi cứng trong báo cáo và slide.

generate_report.py và generate_slides.py gọi `check_unit_test_count()` trước khi xuất file, để
nếu ai thêm/bớt unittest mà quên sửa chữ trong tài liệu thì script dừng ngay thay vì xuất tài liệu
ghi sai số (lỗi "22/22" từng lọt vào bản nộp).
"""

from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UNIT_TESTS_IN_DOCS = 31


def check_unit_test_count(expected: int = UNIT_TESTS_IN_DOCS) -> None:
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    from tests import test_suite

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_suite)
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    passed = result.testsRun - len(result.failures) - len(result.errors)
    if result.testsRun != expected or passed != expected:
        raise SystemExit(
            f"[STOP] tests/test_suite.py có {result.testsRun} unittest ({passed} đạt), "
            f"nhưng tài liệu đang ghi {expected}/{expected}. Sửa số trong generate_report.py / "
            f"generate_slides.py và UNIT_TESTS_IN_DOCS rồi chạy lại."
        )
