# Quy định mã thoát và chuyển lỗi nghiệp vụ thành kết quả của tiến trình

> **Trọng tâm bài học:** Chuyển kết quả nghiệp vụ thành mã thoát, dữ liệu đầu ra và thông báo nhất quán để người dùng lẫn tiến trình cha đều xử lý được. **Nguyên tắc cốt lõi:** Logic nghiệp vụ không tự kết thúc tiến trình; biên CLI phân loại kết quả theo hợp đồng đã công bố và chỉ báo thành công khi mục tiêu của lệnh thực sự hoàn tất.

## Mục tiêu học tập

- Phân biệt vai trò của `stdout`, `stderr` và mã thoát trong một lần chạy CLI.
- Thiết kế bảng mã thoát ổn định, tách lỗi sử dụng, từ chối nghiệp vụ và sự cố kỹ thuật.
- Ánh xạ ngoại lệ hoặc kiểu kết quả sang mã số tại biên CLI mà không gọi `sys.exit()` trong nghiệp vụ.
- Kiểm chứng mã thoát và kênh đầu ra bằng kiểm thử ở cấp tiến trình, kể cả nhánh sai tham số và lỗi dữ liệu.
- Xây dựng cách xử lý của tiến trình cha mà không thử lại mù quáng hoặc đánh mất mã thoát trong script bao ngoài.

Một lệnh Python không chỉ giao tiếp với người đang nhìn terminal. Nó còn có thể được gọi từ script triển khai, bộ lập lịch, tác vụ nền hoặc một tiến trình khác. Những bên gọi này cần biết lệnh **đã hoàn thành công việc hay chưa**, chứ không thể suy luận đáng tin cậy từ câu “Có lỗi xảy ra” được in ra màn hình.

Mã thoát là một phần của giao diện ứng dụng dòng lệnh. Thiết kế tốt phải nối được ba lớp: kết quả nghiệp vụ, cách trình bày cho người hoặc máy, và trạng thái kết thúc tiến trình. Bài này xây dựng một hợp đồng mã thoát, đặt việc chuyển đổi ở biên CLI và minh họa bằng một chương trình kiểm tra điều kiện giao đơn hàng.

## 1. Tiến trình trả kết quả qua những kênh nào?

Một lần chạy lệnh có ít nhất ba kênh quan sát được:

| Kênh | Vai trò chính | Ví dụ |
|---|---|---|
| `stdout` | Dữ liệu hoặc kết quả mà bên gọi muốn sử dụng | JSON chứa đơn hàng đã kiểm tra |
| `stderr` | Thông báo lỗi, cảnh báo, chẩn đoán | Không mở được kho dữ liệu |
| Mã thoát | Trạng thái kết thúc ngắn gọn dành cho bên gọi | `0` thành công, số khác `0` là không thành công theo hợp đồng |

Ba kênh này không thay thế nhau. `print("Lỗi")` không tự làm lệnh thất bại; một traceback xuất hiện trên `stderr` cũng không phải là giao diện dữ liệu nên phân tích bằng biểu thức chính quy.

```python
# Sai: in thông báo rồi để chương trình kết thúc bình thường.
print("Không thể duyệt đơn hàng")
# Nếu không có lỗi khác, tiến trình vẫn thường kết thúc với mã 0.
```

Tương tự, có nội dung trên `stderr` chưa chắc đồng nghĩa thất bại. Một lệnh có thể cảnh báo rằng đang dùng cấu hình mặc định rồi vẫn hoàn thành với mã `0`.

Một kết quả hoàn chỉnh có dạng:

```mermaid
flowchart TD
    A["Lời gọi CLI"] --> B{"Tham số hợp lệ?"}
    B -->|Không| C["argparse: stderr và mã 2"]
    B -->|Có| D["Đọc dữ liệu và thực hiện nghiệp vụ"]
    D --> E{"Phân loại kết quả ở biên CLI"}
    E -->|Đạt mục tiêu| F["Kết quả thành công và mã 0"]
    E -->|Từ chối nghiệp vụ| G["Mã 3, 4 hoặc 5 và mã lỗi có tên"]
    E -->|Sự cố kỹ thuật| H["Mã 1 hoặc 6 và chẩn đoán phù hợp"]
    F --> I["Xuất theo hợp đồng stdout và stderr"]
    G --> I
    H --> I
    I --> J["Tiến trình cha đọc dữ liệu và mã thoát"]
    C --> J
```

Sơ đồ mô tả luồng thông thường và các nhóm lỗi của ví dụ; thao tác `--help` và việc người dùng ngắt lệnh được quy định riêng ở các phần sau. Mỗi nhánh phải giữ cả mã thoát lẫn kênh đầu ra đúng hợp đồng, thay vì chỉ in một câu thông báo.

Không nên nhét toàn bộ thông tin vào mã thoát. Mã này chỉ phân nhóm kết quả; mã lỗi có tên, thông báo, danh sách bản ghi bị từ chối và định danh theo dõi nên nằm trong đầu ra có cấu trúc hoặc nhật ký.

## 2. Quy định mã thoát như một hợp đồng công khai

Quy ước nền tảng là `0` biểu thị thành công, còn mã khác `0` biểu thị một kết quả không thành công theo hợp đồng của lệnh. Ý nghĩa của từng số khác `0` không tự nhiên giống nhau giữa mọi ứng dụng.

Với một công cụ kiểm tra đơn hàng, có thể chọn chính sách sau:

| Mã | Tên trong chương trình | Ý nghĩa đối với bên gọi |
|---|---|---|
| `0` | `OK` | Đã hoàn thành mục tiêu được công bố của lệnh |
| `1` | `INTERNAL_ERROR` | Lỗi không dự kiến hoặc kho dữ liệu sai cấu trúc, cần điều tra/sửa chữa |
| `2` | `USAGE_ERROR` | Cú pháp, tùy chọn hoặc giá trị tham số CLI không hợp lệ |
| `3` | `REJECTED` | Đã đánh giá được yêu cầu nhưng quy tắc nghiệp vụ không cho phép |
| `4` | `NOT_FOUND` | Không tồn tại đối tượng nghiệp vụ được yêu cầu |
| `5` | `CONFLICT` | Phiên bản hoặc trạng thái hiện tại không khớp điều kiện mà bên gọi yêu cầu |
| `6` | `DEPENDENCY_UNAVAILABLE` | Không truy cập được tài nguyên/phụ thuộc cần thiết để thực hiện lệnh |
| `130` | `INTERRUPTED` | Người dùng hủy bằng thao tác ngắt; đây là quy ước được ứng dụng lựa chọn |

Đây là **chính sách của ví dụ**, không phải bảng mã bắt buộc của Python. Khi một lệnh đã được tích hợp vào script, việc đổi ý nghĩa các số cũng là thay đổi giao diện có thể làm hỏng tích hợp.

### Giữ miền mã nhỏ và rõ nghĩa

Để có tính di động, nên chọn các mã nhỏ, không âm. Trên nhiều hệ Unix, trạng thái thoát thông thường được quan sát trong phạm vi 8 bit; không dùng số lớn để mang định danh bản ghi hoặc mã HTTP. Windows có cách biểu diễn trạng thái tiến trình khác, nên không dựa vào việc cắt số để triển khai hợp đồng đa nền tảng.

Các shell thường dùng những giá trị như `126`, `127` và nhóm `128 + số tín hiệu` cho các tình huống riêng. Vì vậy, tránh tự cấp các giá trị này cho lỗi nghiệp vụ. `130` thường được gắn với thao tác ngắt bằng Ctrl+C trong môi trường Unix, nhưng không được suy ra rằng mọi cách kết thúc do tín hiệu trên mọi nền tảng đều đi qua hàm `main()` của Python.

Không cần tạo một mã thoát cho mỗi điều kiện nghiệp vụ. Ví dụ, `ORDER_UNPAID` và `ORDER_CANCELLED` có thể cùng trả `3`, còn chi tiết phân biệt nằm trong trường `error.code` của JSON.

### Xác định “thành công” theo mục tiêu của lệnh

“Không có dữ liệu” không tự động là lỗi:

- `orders list` tìm thấy không đơn nào: thường là thành công, trả danh sách rỗng và mã `0`.
- `orders show ORD-404` yêu cầu một đơn cụ thể không tồn tại: có thể trả `4`.
- `orders check ORD-001` được định nghĩa là kiểm tra xem đơn có đủ điều kiện giao không: không đủ điều kiện trả `3` theo hợp đồng đang chọn.
- Một lệnh khác chỉ có mục tiêu “tính và hiển thị kết luận”, kể cả kết luận không đủ điều kiện, có thể chọn mã `0`. Phải công bố rõ để bên gọi không nhầm.

Một số công cụ tìm kiếm cũng có thể dùng mã khác `0` cho kết quả “không khớp” chứ không phải sự cố. Do đó, bên gọi phải hiểu hợp đồng của đúng lệnh, không chỉ có một quy tắc “khác `0` thì thử lại”.

## 3. Phân loại lỗi trước khi ánh xạ

### Lỗi sử dụng CLI

Đây là các vấn đề có thể phát hiện từ lời gọi lệnh: thiếu tham số bắt buộc, tùy chọn không tồn tại, chuỗi không đổi được thành số hoặc giá trị phiên bản không dương.

`argparse` mặc định kết thúc với mã `2` khi phân tích tham số không thành công, và mã `0` khi xử lý `--help`. Nên giữ hành vi này nếu không có yêu cầu giao diện đặc biệt.

### Kết quả nghiệp vụ không thành công

Yêu cầu có cú pháp đúng, hệ thống đã đọc được dữ liệu, nhưng nghiệp vụ từ chối: đơn chưa thanh toán, tổng tiền không hợp lệ, đối tượng không tồn tại hoặc phiên bản đã thay đổi.

Đây thường là tình huống dự kiến. Chúng cần thông báo có ích, mã lỗi ổn định và mã thoát phù hợp, không cần traceback cho người dùng cuối.

### Lỗi phụ thuộc và lỗi nội bộ

Mất kết nối cơ sở dữ liệu, lỗi mở tệp, API không truy cập được hoặc cấu hình dịch vụ sai không phải là lời từ chối nghiệp vụ. Cũng không nên biến lỗi lập trình như `AttributeError` thành “Đơn chưa đủ điều kiện”. Làm vậy che mất lỗi thật và khiến hệ thống giám sát hiểu nhầm.

Một mã “phụ thuộc không truy cập được” chưa đủ để kết luận có thể thử lại. Lỗi quyền truy cập hoặc sai cấu hình có thể kéo dài cho tới khi được sửa. Nếu tự động hóa thật sự cần phân biệt lỗi tạm thời, hãy bổ sung một nhóm lỗi được định nghĩa rõ hoặc thông tin có cấu trúc, thay vì thử lại tất cả mã khác `0`.

### Tách biên CLI khỏi logic ứng dụng

Không gọi `sys.exit()` từ hàm tính toán, repository hoặc lớp nghiệp vụ. Những thành phần đó có thể được tái sử dụng trong API web, tác vụ nền và kiểm thử. Chúng nên trả kết quả hoặc ném ngoại lệ có ý nghĩa; CLI mới quyết định cách biến chúng thành kết quả tiến trình.

```python
# Không nên đặt trong lớp nghiệp vụ:
# if order.status != "paid":
#     sys.exit(3)

# Thay vào đó, lớp nghiệp vụ có thể phát sinh:
class OrderNotReady(Exception):
    pass
```

Ngoại lệ nghiệp vụ không phải lựa chọn duy nhất. Có thể dùng kiểu kết quả chứa `ok`, `value`, `error`. Nếu dùng kiểu kết quả, biên CLI vẫn phải kiểm tra và ánh xạ rõ ràng. Đừng coi mọi đối tượng trả về là thành công rồi bỏ qua trường lỗi.

## 4. Mẫu điểm vào: `main()` trả số, trình thông dịch kết thúc tiến trình

Một cấu trúc đơn giản, dễ kiểm thử là:

```python
import sys


def main() -> int:
    # Phân tích tham số, thực hiện công việc, trình bày kết quả.
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Lời gọi `main()` thông thường không tự kết thúc tiến trình. Dòng `sys.exit(main())`, tương đương `raise SystemExit(main())`, mới đưa giá trị trả về thành trạng thái thoát khi chạy tệp trực tiếp.

Các chi tiết quan trọng:

- `sys.exit(0)` biểu thị thành công; `sys.exit(3)` dùng mã số đã chọn.
- `sys.exit()` hoặc `sys.exit(None)` biểu thị thành công.
- `sys.exit("Thông báo lỗi")` in chuỗi ra `stderr` và kết thúc với mã `1`; chuỗi đó không trở thành một mã lỗi có tên cho tiến trình cha.
- Nếu `main()` vô tình trả `None`, `sys.exit(main())` có thể biến nhánh chưa xử lý thành thành công. Vì vậy, mọi đường đi dự kiến nên trả số rõ ràng.
- `sys.exit()` phát sinh `SystemExit`. Khối `finally` vẫn được thực hiện khi stack được tháo dỡ; nó không phải nút dừng tức thời bỏ qua mọi dọn dẹp.
- `SystemExit` và `KeyboardInterrupt` không thuộc `Exception`. Không bắt `BaseException` chỉ để gom mọi tình huống thành mã `1`.

Không dùng `os._exit()` cho luồng CLI thông thường: nó bỏ qua nhiều cơ chế dọn dẹp và đệm đầu ra của Python. Cũng không đặt `return` trong `finally`, vì nó có thể ghi đè kết quả hoặc nuốt ngoại lệ đang được truyền lên.

## 5. Ví dụ hoàn chỉnh: kiểm tra điều kiện giao đơn hàng

Ví dụ dùng Python 3.10 trở lên và thư viện chuẩn. Lệnh chỉ đọc dữ liệu, không cập nhật trạng thái đơn. Điều kiện để trả thành công là:

1. Đơn tồn tại và dữ liệu lưu trữ đọc được, đúng cấu trúc.
2. Nếu bên gọi đưa `--expect-version`, phiên bản phải khớp.
3. Tổng tiền lớn hơn `0` và trạng thái là `paid`.

Thứ tự kiểm tra cũng là một phần hành vi: nếu vừa sai phiên bản vừa chưa thanh toán, lệnh báo xung đột phiên bản trước. Trong ứng dụng thực, nên chọn thứ tự phù hợp rồi giữ ổn định.

### Dữ liệu đầu vào

Tạo `orders.json`:

```json
{
  "ORD-001": {"status": "paid", "total": "125000.00", "version": 2},
  "ORD-002": {"status": "pending", "total": "90000.00", "version": 1},
  "ORD-003": {"status": "cancelled", "total": "50000.00", "version": 3}
}
```

Tổng tiền được lưu bằng chuỗi rồi đọc thành `Decimal`, tránh dùng số dấu phẩy động nhị phân cho giá trị tiền. Trong ví dụ này, các trạng thái được chấp nhận trong kho là `paid`, `pending`, `cancelled`; phiên bản là số nguyên dương.

### Mã chương trình `order_check.py`

```python
from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import IntEnum
from pathlib import Path


class ExitCode(IntEnum):
    OK = 0
    INTERNAL_ERROR = 1
    USAGE_ERROR = 2
    REJECTED = 3
    NOT_FOUND = 4
    CONFLICT = 5
    DEPENDENCY_UNAVAILABLE = 6
    INTERRUPTED = 130


class KnownFailure(Exception):
    exit_code: ExitCode
    error_code: str


class OrderRejected(KnownFailure):
    exit_code = ExitCode.REJECTED
    error_code = "ORDER_NOT_READY"


class OrderNotFound(KnownFailure):
    exit_code = ExitCode.NOT_FOUND
    error_code = "ORDER_NOT_FOUND"


class VersionConflict(KnownFailure):
    exit_code = ExitCode.CONFLICT
    error_code = "VERSION_CONFLICT"


class StoreUnavailable(KnownFailure):
    exit_code = ExitCode.DEPENDENCY_UNAVAILABLE
    error_code = "STORE_UNAVAILABLE"


class StoreFormatError(Exception):
    """Kho dữ liệu vi phạm cấu trúc mà ứng dụng yêu cầu."""


@dataclass(frozen=True)
class Order:
    order_id: str
    status: str
    total: Decimal
    version: int


def positive_int(text: str) -> int:
    try:
        number = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("phải là số nguyên dương") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("phải là số nguyên dương")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Kiểm tra đơn hàng có đủ điều kiện giao hay không."
    )
    parser.add_argument("order_id")
    parser.add_argument("--db", type=Path, default=Path("orders.json"))
    parser.add_argument("--expect-version", type=positive_int)
    parser.add_argument("--json", action="store_true", dest="json_mode")
    parser.add_argument("--debug", action="store_true")
    return parser


def load_order(path: Path, order_id: str) -> Order:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StoreUnavailable("Không đọc được kho đơn hàng.") from exc
    except UnicodeError as exc:
        raise StoreFormatError("Kho đơn hàng không phải UTF-8 hợp lệ.") from exc

    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StoreFormatError("Kho đơn hàng không phải JSON hợp lệ.") from exc

    if not isinstance(document, dict):
        raise StoreFormatError("Gốc kho đơn hàng phải là một object.")
    if order_id not in document:
        raise OrderNotFound(f"Không tìm thấy đơn {order_id}.")

    record = document[order_id]
    if not isinstance(record, dict):
        raise StoreFormatError("Bản ghi đơn hàng phải là một object.")

    status = record.get("status")
    version = record.get("version")
    total_text = record.get("total")
    if not isinstance(status, str) or status not in {"paid", "pending", "cancelled"}:
        raise StoreFormatError("Trạng thái đơn hàng không hợp lệ.")
    if type(version) is not int or version < 1:
        raise StoreFormatError("Phiên bản đơn hàng phải là số nguyên dương.")
    if not isinstance(total_text, str):
        raise StoreFormatError("Tổng tiền phải được lưu bằng chuỗi thập phân.")

    try:
        total = Decimal(total_text)
    except InvalidOperation as exc:
        raise StoreFormatError("Tổng tiền không phải số thập phân hợp lệ.") from exc
    if not total.is_finite():
        raise StoreFormatError("Tổng tiền phải là số hữu hạn.")

    return Order(order_id, status, total, version)


def check_ready(order: Order, expected_version: int | None) -> None:
    if expected_version is not None and order.version != expected_version:
        raise VersionConflict(
            f"Phiên bản hiện tại là {order.version}, không phải {expected_version}."
        )
    if order.total <= 0:
        raise OrderRejected("Tổng tiền của đơn phải lớn hơn 0.")
    if order.status != "paid":
        raise OrderRejected("Đơn chưa ở trạng thái đã thanh toán.")


def report_failure(
    json_mode: bool, exit_code: ExitCode, error_code: str, message: str
) -> int:
    if json_mode:
        payload = {
            "ok": False,
            "error": {"code": error_code, "message": message},
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(f"{error_code}: {message}", file=sys.stderr)
    return int(exit_code)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        order = load_order(args.db, args.order_id)
        check_ready(order, args.expect_version)
    except KnownFailure as exc:
        return report_failure(
            args.json_mode, exc.exit_code, exc.error_code, str(exc)
        )
    except KeyboardInterrupt:
        return report_failure(
            args.json_mode, ExitCode.INTERRUPTED, "INTERRUPTED", "Đã hủy thao tác."
        )
    except Exception:
        if args.debug:
            logging.basicConfig(level=logging.DEBUG)
            logging.getLogger("order-check").exception("Lỗi kiểm tra đơn hàng")
        return report_failure(
            args.json_mode,
            ExitCode.INTERNAL_ERROR,
            "INTERNAL_ERROR",
            "Không thể hoàn tất kiểm tra; hãy kiểm tra dữ liệu hoặc nhật ký.",
        )

    if args.json_mode:
        payload = {
            "ok": True,
            "order_id": order.order_id,
            "version": order.version,
            "decision": "READY",
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(f"Đơn {order.order_id}: đủ điều kiện giao (phiên bản {order.version}).")
    return int(ExitCode.OK)


if __name__ == "__main__":
    sys.exit(main())
```

Các lớp `KnownFailure` nằm ở ranh giới ứng dụng của ví dụ nên mang sẵn thông tin phục vụ CLI. Với hệ thống lớn có cả API web và worker nền, nên giữ ngoại lệ miền nghiệp vụ độc lập với mã thoát, rồi đặt bảng ánh xạ từ loại ngoại lệ sang `ExitCode` trong adapter CLI. Một lỗi miền nghiệp vụ có thể được HTTP adapter biểu diễn bằng trạng thái HTTP khác, nhưng không vì vậy mà CLI phải trả số HTTP làm mã thoát.

### Chạy từ dữ liệu đầu vào đến kết quả tiến trình

Lưu JSON ở trên thành `orders.json` và toàn bộ mã thành `order_check.py` trong cùng thư mục. Từ thư mục đó, chạy bằng trình thông dịch Python 3.10 trở lên:

```bash
python order_check.py ORD-001 --db orders.json --expect-version 2 --json
rc=$?
printf 'Mã thoát: %s\n' "$rc"
```

`stdout` của **lệnh Python** là JSON sau; `stderr` rỗng và mã thoát là `0`. Dòng `printf` thuộc lệnh shell quan sát kết quả, không thuộc đầu ra của CLI:

```json
{"ok": true, "order_id": "ORD-001", "version": 2, "decision": "READY"}
```

Nhánh ngoại lệ có thể kiểm chứng ngay với cùng kho dữ liệu:

```bash
python order_check.py ORD-002 --db orders.json --expect-version 99 --json
rc=$?
printf 'Mã thoát: %s\n' "$rc"
```

Lệnh Python trả mã `5`, `stderr` rỗng và `stdout` là:

```json
{"ok": false, "error": {"code": "VERSION_CONFLICT", "message": "Phiên bản hiện tại là 1, không phải 99."}}
```

Đơn này vừa sai phiên bản vừa chưa thanh toán, nhưng xung đột được ưu tiên. Nếu bỏ `--expect-version`, cùng đơn trả mã `3` với `ORDER_NOT_READY`. Cả hai lần đều chỉ đọc kho; không có trạng thái đơn nào bị sửa khi thất bại.

### Quyết định thiết kế cần đọc cùng mã nguồn

Ba lựa chọn quan trọng và lý do của chúng:

1. **Tách đọc dữ liệu, kiểm tra nghiệp vụ và trình bày:** `load_order()`, `check_ready()` và `report_failure()` có trách nhiệm riêng. Nhờ đó có thể thử quy tắc thanh toán mà không cần khởi chạy tiến trình hoặc phân tích thông báo terminal.
2. **Dùng `IntEnum` cho nhóm kết quả, chuỗi cho mã lỗi chi tiết:** `ExitCode.REJECTED` tránh rải số `3` ở nhiều nhánh; `ORDER_NOT_READY` giúp máy nhận diện lỗi mà không phụ thuộc câu tiếng Việt. Có thể thêm một lý do từ chối mà không mở rộng bảng số thoát.
3. **Kiểm tra phiên bản trước điều kiện giao:** bên gọi biết kết luận đang dựa trên phiên bản khác với yêu cầu và cần đọc lại dữ liệu. Thứ tự này tạo kết quả xác định khi một đơn vi phạm nhiều điều kiện, thay vì để thứ tự bắt ngoại lệ vô tình quyết định giao diện.

- `--expect-version abc` hoặc `--expect-version 0` là lỗi tham số, để `argparse` xử lý bằng mã `2`.
- Không tìm thấy `ORD-404` trong một kho đọc được là mã `4`; không mở được cả kho là mã `6`. Không đánh đồng hai tình huống này.
- Ví dụ xem `--db` là cấu hình tài nguyên lúc chạy. Vì vậy, đường dẫn không đọc được trả `6`. Nếu một sản phẩm khác coi đường dẫn là toán hạng dữ liệu do người dùng phải cung cấp, sản phẩm đó có thể chọn chính sách khác và cần ghi rõ.
- JSON sai cấu trúc, sai kiểu hoặc không phải UTF-8 là vấn đề toàn vẹn dữ liệu lưu trữ, được xếp vào mã `1`; nó không trở thành “đơn không tồn tại” hoặc “chưa thanh toán”.
- `check_ready()` không in, không ghi tệp và không thoát tiến trình. Nó có thể được gọi lại từ một endpoint hoặc tác vụ nền.
- Ngoại lệ dự kiến không in stack trace. Ngoại lệ không dự kiến trả thông báo chung; `--debug` mới thêm traceback vào `stderr`. Không chia sẻ nhật ký debug khi chưa loại bỏ bí mật hoặc thông tin nhạy cảm.

Phần `try` minh họa việc chuyển lỗi trong quá trình đọc và kiểm tra nghiệp vụ. Lỗi ghi kết quả ra terminal, chẳng hạn `BrokenPipeError` khi đầu đọc của pipe đã đóng, cần một chính sách I/O riêng nếu công cụ được dùng cho luồng dữ liệu. Không biến những lỗi đó thành lời từ chối nghiệp vụ.

## 6. Quy định đầu ra cho người và máy

Ở chế độ mặc định của ví dụ:

- Thành công: thông báo ở `stdout`, mã `0`.
- Lỗi dự kiến: thông báo ở `stderr`, mã tương ứng, không traceback.

Ở chế độ `--json`, ví dụ chọn hợp đồng khác có chủ đích: **kết quả nghiệp vụ, dù thành công hay không, là một JSON object trên `stdout`**. `stderr` chỉ dành cho chẩn đoán. Nhờ vậy, bên gọi có thể đọc cùng một cấu trúc dữ liệu và vẫn dùng mã thoát để điều khiển luồng.

```json
{"ok": false, "error": {"code": "ORDER_NOT_READY", "message": "Đơn chưa ở trạng thái đã thanh toán."}}
```

Một lựa chọn hợp lệ khác là đặt JSON lỗi trên `stderr`, nhưng phải công bố kênh và kiểm thử nó nhất quán. Không thay đổi kênh tùy hứng theo từng ngoại lệ.

Trong mã minh họa, lỗi phân tích tham số xảy ra trước khi vào phần xử lý ứng dụng. `argparse` vẫn dùng văn bản trên `stderr` và mã `2`, kể cả khi lời gọi có `--json`; `--help` vẫn in trợ giúp dạng văn bản. Vì vậy, bên gọi phải kiểm tra mã `2` trước khi đòi phân tích JSON. Muốn mọi lỗi cú pháp cũng là JSON thì phải tùy biến parser và thiết kế rõ hành vi trợ giúp, không chỉ thêm một cờ `--json`.

Không cho bên gọi phân nhánh theo `error.message`: câu chữ có thể được dịch hoặc cải thiện. Dùng mã thoát để phân nhóm và `error.code` để phân biệt chi tiết. Khi thêm thanh tiến độ, nhật ký hoặc thông tin thời gian chạy, không in chúng xen vào `stdout` đang chứa JSON.

## 7. Quan sát và sử dụng mã thoát

### Bash

```bash
python order_check.py ORD-002 --db orders.json
rc=$?
printf 'Mã thoát: %s\n' "$rc"
```

Phải lưu `$?` ngay sau lệnh cần kiểm tra. Nếu chạy `echo`, `cat` hoặc lệnh khác trước khi lưu, giá trị này sẽ là trạng thái của lệnh mới hơn.

Một script có thể xử lý các kết quả dự kiến mà không phụ thuộc vào thông báo:

```bash
#!/usr/bin/env bash
# Không dùng set -e trong ví dụ này: ta chủ động xử lý từng mã.
python order_check.py ORD-002 --db orders.json --json > result.json
rc=$?

case "$rc" in
  0) printf 'Có thể tiếp tục bước giao hàng.\n' ;;
  3) printf 'Đơn bị từ chối theo quy tắc; không thử lại ngay.\n' >&2 ;;
  4) printf 'Cần kiểm tra lại mã đơn.\n' >&2 ;;
  5) printf 'Cần đọc lại phiên bản hiện tại trước khi quyết định.\n' >&2 ;;
  6) printf 'Kiểm tra kho dữ liệu, cấu hình và quyền truy cập.\n' >&2 ;;
  *) printf 'Không hoàn tất, mã %s.\n' "$rc" >&2 ;;
esac

exit "$rc"
```

Dòng `exit "$rc"` giúp script bao ngoài giữ kết quả của lệnh gốc. Nếu bỏ dòng này, `printf` thành công ở cuối script có thể vô tình biến một lần kiểm tra thất bại thành trạng thái thành công của script.

Cẩn thận với pipeline:

```bash
python order_check.py ORD-002 --json | tee result.json
```

Trong Bash mặc định, mã của pipeline là mã lệnh cuối, ở đây là `tee`, không nhất thiết là mã Python. `set -o pipefail` giúp pipeline báo thất bại nếu một thành phần thất bại, nhưng không có nghĩa nó luôn trả đúng mã của Python khi nhiều thành phần cùng lỗi. Muốn lấy chính xác trạng thái lệnh đầu trong Bash, phải đọc `${PIPESTATUS[0]}` ngay sau pipeline. Cơ chế này không phải cú pháp chung cho mọi shell.

### PowerShell

```powershell
python order_check.py ORD-002 --db orders.json
$rc = $LASTEXITCODE
Write-Output "Mã thoát: $rc"
```

Với chương trình native như Python, dùng `$LASTEXITCODE` để lấy mã số; không nhầm với `$?`, vốn biểu diễn trạng thái thành công/thất bại của thao tác trước đó trong PowerShell.

### Python gọi Python

```python
import json
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "order_check.py", "ORD-002", "--db", "orders.json", "--json"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=False,
)

if completed.returncode == 2:
    print("Lời gọi không hợp lệ:", completed.stderr)
elif completed.returncode in {0, 1, 3, 4, 5, 6, 130}:
    # Hợp đồng ví dụ bảo đảm JSON cho các nhánh xử lý này nếu xuất được đầu ra.
    result = json.loads(completed.stdout)
    print(completed.returncode, result)
else:
    print("Tiến trình kết thúc ngoài hợp đồng:", completed.returncode)
```

Dùng danh sách đối số tránh phải ghép một chuỗi shell và xử lý trích dẫn thủ công. `check=False` thích hợp khi mã khác `0` là các nhánh mà chương trình cha chủ động xử lý. Với `check=True`, các mã khác `0` gây `CalledProcessError`; đó là hành vi của bên gọi, không làm thay đổi mã mà tiến trình con trả về.

JSON không được bảo đảm nếu tiến trình chưa khởi động, bị buộc dừng, lỗi ghi đầu ra hoặc kết thúc ngoài những nhánh đã thiết kế. Trong chương trình cha dùng thật, vẫn cần xử lý lỗi khởi chạy, timeout và JSON bị thiếu/hỏng. Trên POSIX, `subprocess` có thể báo `returncode` âm khi tiến trình con bị một tín hiệu kết thúc; đừng nhầm biểu diễn này với quy ước `128 + tín hiệu` của shell.

## 8. Kiểm thử hợp đồng ở cấp tiến trình

Kiểm thử riêng `check_ready()` xác nhận quy tắc nghiệp vụ, nhưng không phát hiện được lỗi quên `sys.exit(main())`, in nhầm kênh hoặc entry point đóng gói không truyền mã trả về. Cần kiểm thử cả tiến trình thật.

Ma trận tối thiểu cho chương trình trên:

| Tình huống | Mã mong đợi | Điều cần kiểm tra thêm |
|---|---|---|
| `ORD-001`, phiên bản kỳ vọng `2` | `0` | JSON có `ok: true` |
| `ORD-002` chưa thanh toán | `3` | `ORDER_NOT_READY`, không traceback |
| `ORD-404` không tồn tại | `4` | `ORDER_NOT_FOUND` |
| `ORD-001`, phiên bản kỳ vọng `1` | `5` | `VERSION_CONFLICT` |
| Kho dữ liệu không tồn tại | `6` | Không báo nhầm là thiếu đơn |
| Kho JSON sai cú pháp | `1` | Không lộ traceback khi thiếu `--debug` |
| Thiếu mã đơn hoặc phiên bản không dương | `2` | Thông báo cú pháp ở `stderr` |
| `--help` | `0` | Có trợ giúp, không truy cập kho dữ liệu |

Ví dụ dưới đây dùng `pytest`. Lưu riêng thành `test_order_check.py` cạnh chương trình khi thực hành:

```python
import json
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).with_name("order_check.py")


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.parametrize(
    "order_id, extra, expected_rc, expected_error",
    [
        ("ORD-001", [], 0, None),
        ("ORD-002", [], 3, "ORDER_NOT_READY"),
        ("ORD-404", [], 4, "ORDER_NOT_FOUND"),
        ("ORD-001", ["--expect-version", "1"], 5, "VERSION_CONFLICT"),
    ],
)
def test_business_results(tmp_path, order_id, extra, expected_rc, expected_error):
    db = tmp_path / "orders.json"
    db.write_text(
        json.dumps({
            "ORD-001": {"status": "paid", "total": "125000.00", "version": 2},
            "ORD-002": {"status": "pending", "total": "90000.00", "version": 1},
        }),
        encoding="utf-8",
    )
    result = run_cli(order_id, "--db", db, "--json", *extra)
    assert result.returncode == expected_rc
    assert result.stderr == ""
    body = json.loads(result.stdout)
    assert body["ok"] is (expected_rc == 0)
    if expected_error is not None:
        assert body["error"]["code"] == expected_error


def test_storage_failures(tmp_path):
    db = tmp_path / "missing.json"
    result = run_cli("ORD-001", "--db", db, "--json")
    assert result.returncode == 6
    assert json.loads(result.stdout)["error"]["code"] == "STORE_UNAVAILABLE"

    db.write_text("{", encoding="utf-8")
    result = run_cli("ORD-001", "--db", db, "--json")
    assert result.returncode == 1
    assert json.loads(result.stdout)["error"]["code"] == "INTERNAL_ERROR"
    assert "Traceback" not in result.stderr


def test_parser_and_help():
    missing = run_cli()
    assert missing.returncode == 2
    assert missing.stdout == ""
    assert missing.stderr

    invalid = run_cli("ORD-001", "--expect-version", "0")
    assert invalid.returncode == 2
    assert invalid.stderr

    help_result = run_cli("--help")
    assert help_result.returncode == 0
    assert "--expect-version" in help_result.stdout
```

Nên bổ sung kiểm thử chế độ văn bản: khi lỗi nghiệp vụ, `stdout` phải rỗng còn `stderr` chứa thông báo. Khi chương trình có ghi dữ liệu, cần kiểm tra cả trạng thái lưu trữ sau lỗi, không chỉ mã thoát.

Với ứng dụng được đóng gói thành console script, hãy chạy thêm chính lệnh sau khi cài gói trong môi trường kiểm thử. Kiểm thử trực tiếp tệp `.py` không chứng minh được cấu hình entry point của bản phân phối là đúng.

## 9. Không để mã thoát hứa nhiều hơn điều hệ thống đã làm

### Thành công sau khi commit, không phải trước khi bắt đầu

Trong lệnh có cập nhật cơ sở dữ liệu, mã `0` chỉ được trả sau khi những thay đổi cần thiết đã được xác nhận thành công. Nếu lỗi nghiệp vụ xảy ra giữa một transaction, phải rollback hoặc dùng cơ chế giao dịch phù hợp trước khi biểu diễn kết quả cuối cùng.

Mã `5` không thể tự sửa race condition. Ví dụ chỉ đọc JSON để kiểm tra phiên bản; nó **không** bảo đảm phiên bản vẫn giữ nguyên ở một lệnh ghi chạy sau đó. Muốn cập nhật an toàn, điều kiện phiên bản và thao tác ghi phải được thực thi nguyên tử, chẳng hạn cập nhật có điều kiện trong transaction.

### Timeout không đồng nghĩa chưa có tác dụng phụ

Một yêu cầu gửi API có thể đã được dịch vụ xử lý dù CLI không nhận được phản hồi. Trả mã lỗi phụ thuộc không chứng minh được “chưa tạo đơn” hoặc “chưa trừ tiền”. Với thao tác có tác dụng phụ, cần khóa chống trùng, khóa idempotency hoặc bước đối soát trạng thái trước khi thử lại.

Không đặt chính sách “mã khác `0` thì chạy lại vô hạn”. Lỗi nghiệp vụ thường cần thay đổi dữ liệu; xung đột cần đọc lại trạng thái; lỗi nội bộ cần điều tra. Ngay cả lỗi tạm thời cũng cần giới hạn số lần thử và thời gian chờ.

### Xử lý hàng loạt phải có quy tắc tổng hợp

Một tiến trình chỉ có một mã thoát cuối cùng, trong khi một lệnh nhập dữ liệu có thể xử lý hàng nghìn bản ghi. Trước khi triển khai, cần xác định:

- Dừng ở lỗi đầu tiên hay tiếp tục các bản ghi độc lập?
- Có chấp nhận hoàn thành một phần không?
- Mã nào biểu diễn kết quả hỗn hợp?
- Báo cáo chi tiết từng bản ghi được lưu ở đâu?

Nếu có mã riêng cho “hoàn thành một phần”, phải ghi rõ những thay đổi nào đã được giữ lại. Không lấy số lượng bản ghi lỗi làm mã thoát: số lượng dễ vượt miền biểu diễn và không có ý nghĩa phân loại ổn định.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hậu quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ in lỗi rồi `return` không có giá trị | Tiến trình có thể báo thành công vì `None` được xem như mã `0` | Trả số rõ ràng, chẳng hạn `return int(ExitCode.REJECTED)` ở nhánh từ chối |
| Gọi `main()` nhưng không truyền kết quả cho `sys.exit()` | Số trả về bị bỏ qua | Dùng `sys.exit(main())` trong khối điểm vào |
| Bắt `Exception` rồi luôn trả `0` | Che lỗi trước bộ lập lịch và hệ thống triển khai | Bắt lỗi dự kiến riêng; nhánh lỗi không dự kiến trả `INTERNAL_ERROR`, không trả `OK` |
| Bắt mọi lỗi thành “không tìm thấy” | Nhầm sự cố kho dữ liệu với kết quả truy vấn | Chuyển `OSError` lúc đọc kho thành `StoreUnavailable`; chỉ trả `OrderNotFound` sau tra cứu hợp lệ |
| `sys.exit()` ngay trong repository | Khó tái sử dụng và kiểm thử vì lớp truy cập dữ liệu có thể dừng cả ứng dụng | Cho repository ném ngoại lệ có nghĩa; biên CLI ánh xạ ngoại lệ thành mã và kết thúc |
| Phân nhánh theo câu thông báo | Hỏng khi thay câu chữ hoặc ngôn ngữ | Kiểm tra mã `3` và `error.code == "ORDER_NOT_READY"`, không tìm chuỗi “chưa thanh toán” |
| Đổ nhật ký vào JSON trên `stdout` | Bên gọi không phân tích được dữ liệu | Chỉ xuất JSON kết quả vào `stdout`; đưa log/chẩn đoán vào `stderr` |
| Dùng mã HTTP làm mã thoát | Có thể mất thông tin và gây nhầm giao diện | Ánh xạ sang miền mã CLI nhỏ đã công bố, chẳng hạn “không tìm thấy” dùng `4`, không dùng `404` |
| Script bao ngoài chạy tiếp rồi bỏ mất trạng thái gốc | Hệ thống tự động hóa nhận kết quả sai vì lệnh cuối thay mã cần quan sát | Lưu `rc=$?` ngay sau lệnh Python và kết thúc script bằng `exit "$rc"` khi cần giữ nguyên kết quả |

## Bài thực hành

Dùng hợp đồng của `order_check.py` làm nền chung. Mỗi bài dưới đây độc lập, không cần kết quả của bài trước; mức độ tăng từ đọc hợp đồng đến kiểm thử ngoại lệ và thiết kế lệnh mới.

1. **Đọc kết quả cơ bản:** Một kho hợp lệ chỉ chứa `ORD-004`, trạng thái `paid`, tổng tiền `"0.00"`, phiên bản `1`. Với lời gọi `ORD-004 --json`, xác định mã thoát, `error.code`, nội dung thông báo và kênh đầu ra; giải thích vì sao trạng thái `paid` chưa đủ để thành công.
2. **Giải quyết hai lỗi cùng lúc:** Kho chứa `ORD-002` với trạng thái `pending`, tổng tiền `"90000.00"`, phiên bản `1`. Lập bảng kết quả cho hai lời gọi có `--json`: một có `--expect-version 99`, một không truyền phiên bản. Ghi mã thoát, `error.code` và thứ tự quy tắc dẫn đến kết quả.
3. **Kiểm chứng hợp đồng kênh:** Kho chứa `ORD-003`, trạng thái `cancelled`, tổng tiền `"50000.00"`, phiên bản `3`. Viết một kiểm thử tiến trình chạy hai lần, có và không có `--json`. Đầu ra kiểm thử phải chứng minh cả mã số, kênh rỗng, thông báo/mã lỗi và không có traceback, thay vì chỉ khẳng định rằng lệnh thất bại.
4. **Mô phỏng lỗi phụ thuộc:** Không thay đổi quyền tệp thật. Giả lập `Path.read_text()` phát sinh `PermissionError` khi chạy `main(["ORD-001", "--json"])`. Viết kiểm thử xác nhận mã `6`, JSON có `STORE_UNAVAILABLE`, không có `ORDER_NOT_FOUND` và `stderr` rỗng. Nêu vì sao cần thêm kiểm thử tiến trình cho hợp đồng đóng gói dù bài này dùng giả lập trong cùng tiến trình.
5. **Thiết kế lệnh tổng hợp:** Lệnh nhập 100 bản ghi có 7 bản ghi vi phạm nghiệp vụ; giả định 93 bản ghi còn lại đã được kiểm tra hợp lệ và kho có transaction. Chọn rollback toàn bộ hoặc giữ 93 bản ghi, rồi lập hợp đồng gồm số bản ghi đã lưu, mã thoát tổng hợp, JSON báo cáo và điều kiện thử lại. Nêu kết quả nếu transaction commit thất bại và không dùng số `7` chỉ vì có 7 bản ghi lỗi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Mã thoát là `3`, JSON trên `stdout` có `ok: false`, `error.code: "ORDER_NOT_READY"` và thông báo `"Tổng tiền của đơn phải lớn hơn 0."`; `stderr` rỗng. `Decimal("0.00") <= 0` nên bị từ chối trước kiểm tra trạng thái: đã thanh toán nhưng tổng tiền không hợp lệ vẫn không đạt mục tiêu giao hàng.

2. Kết quả đối chiếu:

   | Lời gọi | Mã thoát | `error.code` | Giải thích |
   |---|---|---|---|
   | Có `--expect-version 99 --json` | `5` | `VERSION_CONFLICT` | Phiên bản `1` không khớp `99`; dừng trước bước thanh toán |
   | Chỉ có `--json` | `3` | `ORDER_NOT_READY` | Bỏ điều kiện phiên bản, tổng tiền hợp lệ nhưng trạng thái `pending` bị từ chối |

   Hai nhánh đều là kết quả dự kiến, không phải lỗi đọc kho; không nên thử lại cùng tham số mà không thay đổi điều kiện.

3. Một kiểm thử `pytest` bổ sung bên cạnh các hàm `run_cli()` đã giới thiệu:

   ```python
   def test_rejected_channels(tmp_path):
       db = tmp_path / "orders.json"
       db.write_text(json.dumps({
           "ORD-003": {"status": "cancelled", "total": "50000.00", "version": 3}
       }), encoding="utf-8")

       plain = run_cli("ORD-003", "--db", db)
       assert plain.returncode == 3
       assert plain.stdout == ""
       assert "ORDER_NOT_READY" in plain.stderr
       assert "Đơn chưa ở trạng thái đã thanh toán." in plain.stderr
       assert "Traceback" not in plain.stderr

       machine = run_cli("ORD-003", "--db", db, "--json")
       assert machine.returncode == 3
       assert machine.stderr == ""
       body = json.loads(machine.stdout)
       assert body["ok"] is False
       assert body["error"]["code"] == "ORDER_NOT_READY"
       assert body["error"]["message"] == "Đơn chưa ở trạng thái đã thanh toán."
       assert "Traceback" not in machine.stdout
   ```

   Kiểm thử cả hai kênh ngăn việc thêm log vào `stdout` hoặc đổi nơi in lỗi mà không thay mã thoát. So khớp thông báo ở đây kiểm chứng chính ví dụ tiếng Việt; chương trình tích hợp vẫn nên phân nhánh theo mã, không theo thông báo.

4. Một kiểm thử trong cùng tiến trình, đặt trong `test_order_check.py` cạnh chương trình:

   ```python
   from unittest.mock import patch

   from order_check import main


   def test_permission_denied(capsys):
       with patch("order_check.Path.read_text", side_effect=PermissionError("denied")):
           rc = main(["ORD-001", "--json"])
       captured = capsys.readouterr()
       body = json.loads(captured.out)
       assert rc == 6
       assert body["ok"] is False
       assert body["error"]["code"] == "STORE_UNAVAILABLE"
       assert "ORDER_NOT_FOUND" not in captured.out
       assert captured.err == ""
   ```

   `PermissionError` là một loại `OSError`, được chuyển thành `StoreUnavailable` trước khi có thể tra cứu mã đơn. Giả lập tránh phụ thuộc quyền của tài khoản kiểm thử, nhưng việc gọi `main()` trực tiếp chưa chứng minh entry point thực sự truyền số đó cho `sys.exit()`; vẫn cần bộ kiểm thử tiến trình và lệnh sau cài gói.

5. Một phương án là **nguyên tử toàn lô**: kiểm tra trước, gặp 7 bản ghi bị từ chối thì rollback, số đã lưu là `0`, mã tổng hợp là `3`. JSON của lệnh nhập mới có thể là:

   ```json
   {
     "ok": false,
     "mode": "atomic",
     "received": 100,
     "valid": 93,
     "rejected": 7,
     "committed": 0,
     "error": {"code": "BATCH_REJECTED", "message": "Toàn lô chưa được lưu."}
   }
   ```

   Báo cáo chi tiết phải bổ sung định danh và lý do của từng bản ghi bị từ chối từ dữ liệu thật; đề không cho định danh nên không tự tạo chúng. Chỉ chạy lại sau khi sửa các bản ghi và xác nhận lần trước chưa commit. Nếu chọn giữ 93 bản ghi cũng hợp lệ, nhưng phải công bố mã hoàn thành một phần, báo cáo những bản ghi đã lưu và cơ chế chống nhập trùng. Nếu commit thất bại, không báo `0` hoặc `committed: 93`: phân loại lỗi kỹ thuật, xác nhận rollback; nếu trạng thái commit chưa rõ thì báo chưa xác định và đối soát trước khi thử lại. Mã `3` của phương án nguyên tử biểu thị nhóm từ chối, không biểu thị số bản ghi lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Một lệnh in cảnh báo vào `stderr` nhưng trả `0` có mâu thuẫn không? Bên gọi nên dùng dữ kiện nào để biết lệnh đạt mục tiêu?
2. `return 3` trong `main()` khác `sys.exit(3)` thế nào? Điều gì xảy ra nếu điểm vào chỉ gọi `main()` rồi bỏ qua kết quả?
3. Vì sao `sys.exit("ORDER_NOT_READY")` không thay thế được việc trả mã `3` và xuất JSON có `error.code`?
4. Tại sao `--json` của ví dụ không bảo đảm mọi lần chạy đều xuất JSON, kể cả khi gọi sai tham số?
5. Vì sao mã `6` không đủ để hệ thống tự động kết luận rằng có thể thử lại ngay và không gây trùng dữ liệu?
6. Trong Bash mặc định, vì sao `python order_check.py ORD-002 --json | tee result.json` có thể trả mã `0` dù Python từ chối đơn? `pipefail` có luôn cho đúng mã của Python không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn. `stderr` có thể chứa cảnh báo hoặc chẩn đoán; mã `0` xác nhận đạt mục tiêu theo hợp đồng của lệnh. Bên gọi dùng mã thoát và dữ liệu kết quả đã quy định, không xem việc có chữ trên `stderr` là bằng chứng duy nhất của thất bại.
2. `return 3` chỉ trả giá trị cho nơi gọi hàm; `sys.exit(3)` phát sinh `SystemExit` để kết thúc theo mã đã chọn nếu không bị chặn. Nếu chạy tệp chỉ có `main()` và hàm trả bình thường, giá trị `3` bị bỏ qua và tiến trình có thể kết thúc với mã `0`.
3. Đối số chuỗi của `sys.exit()` được in ra `stderr` và dùng mã `1`, không phải mã lỗi có tên mà tiến trình cha nhận riêng. Muốn nhóm kết quả `3` và chi tiết `ORDER_NOT_READY`, phải xuất dữ liệu có cấu trúc rồi kết thúc với mã số tương ứng.
4. Parser chạy trước phần chuyển lỗi ứng dụng; `argparse` mặc định trả mã `2` và thông báo văn bản trên `stderr`. `--help`, lỗi khởi chạy, tiến trình bị buộc dừng hoặc lỗi xuất dữ liệu cũng không theo nhánh JSON thông thường, nên tiến trình cha cần kiểm tra mã và xử lý đầu ra thiếu/hỏng.
5. Nhóm này có cả lỗi cấu hình và quyền truy cập kéo dài, không chỉ sự cố tạm thời. Với lệnh ghi dữ liệu, mất phản hồi còn có thể xảy ra sau khi dịch vụ đã thực hiện tác vụ; cần đối soát, giới hạn thử lại và cơ chế idempotency phù hợp, không suy ra an toàn từ một mã số.
6. Bash mặc định lấy mã của lệnh cuối pipeline là `tee`; ghi tệp thành công có thể cho `0`. `pipefail` trả trạng thái lỗi của thành phần thất bại ngoài cùng bên phải, nên không luôn là mã Python nếu nhiều thành phần lỗi. Muốn lấy riêng mã đầu tiên, đọc `${PIPESTATUS[0]}` ngay sau pipeline.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng mã công khai nêu rõ `0`, từng nhóm khác `0` và ý nghĩa “thành công” của đúng lệnh.
- [ ] Mọi nhánh dự kiến trong `main()` trả số rõ ràng, không vô tình trả `None`.
- [ ] Điểm vào dùng `sys.exit(main())` hoặc console script truyền đúng kết quả hàm; đã có kiểm thử tiến trình.
- [ ] Lớp nghiệp vụ và repository không gọi `sys.exit()`, không trộn quy tắc nghiệp vụ với in thông báo.
- [ ] Lỗi tham số, không tìm thấy đối tượng, xung đột, từ chối nghiệp vụ và lỗi kho được kiểm thử như các nhóm riêng.
- [ ] Lời gọi `--help` trả `0`, không đọc kho; lời gọi sai tham số trả `2` theo chính sách parser đã công bố.
- [ ] Hai chế độ văn bản và JSON có kiểm thử mã thoát, `stdout`, `stderr`; nhật ký không làm hỏng JSON.
- [ ] Ngoại lệ dự kiến không lộ traceback; chế độ debug chỉ đưa chẩn đoán vào kênh quy định và không chia sẻ bí mật.
- [ ] Có ca biên tổng tiền `0`, phiên bản không khớp, JSON hỏng và lỗi quyền đọc kho, không chuyển sai thành “không tìm thấy”.
- [ ] Script bao ngoài lưu ngay mã thoát và giữ lại khi kết thúc; pipeline không vô tình báo thành công thay cho lệnh Python.
- [ ] Lệnh có tác dụng phụ chỉ báo thành công sau xác nhận lưu; chính sách rollback, hoàn thành một phần và thử lại đã được công bố nếu có.
- [ ] Tiến trình cha xử lý cả lỗi khởi chạy, timeout, mã ngoài hợp đồng và đầu ra JSON thiếu/hỏng.

## Kết luận

Mã thoát là lời cam kết ngắn gọn giữa ứng dụng dòng lệnh và bên gọi. Hãy định nghĩa ý nghĩa trước, phân biệt từ chối nghiệp vụ với sự cố kỹ thuật, giữ logic nghiệp vụ độc lập với việc kết thúc tiến trình và kiểm thử cả mã số lẫn các kênh đầu ra. Khi hợp đồng này ổn định, cùng một ứng dụng Python có thể được dùng trực tiếp trên terminal hoặc tích hợp vào quy trình tự động mà không phải đoán ý nghĩa từ câu thông báo.

## Tài liệu tham khảo

- [Python — `sys.exit()`](https://docs.python.org/3/library/sys.html#sys.exit): Tra cứu cách chuyển đối số thành trạng thái thoát, ngoại lệ `SystemExit` và hành vi dọn dẹp khi kết thúc.
- [Python — `argparse`](https://docs.python.org/3/library/argparse.html): Tra cứu phân tích tham số, kiểu kiểm tra đầu vào, thông báo lỗi và hành vi trợ giúp của parser.
- [Python — `subprocess`](https://docs.python.org/3/library/subprocess.html): Tra cứu `run()`, `returncode`, `check`, thu thập các luồng đầu ra và xử lý timeout khi gọi tiến trình con.
- [GNU Bash — Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.html): Tra cứu các mục Exit Status, Pipelines và biến `PIPESTATUS` để giữ đúng kết quả khi dùng script hoặc pipeline.
