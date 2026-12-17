# Hỗ trợ mức độ chi tiết, định dạng đầu ra và khả năng dùng trong tự động hóa

> **Trọng tâm bài học:** Thiết kế CLI Python có mức chẩn đoán điều chỉnh được, đầu ra máy đọc ổn định và hành vi không tương tác để dùng chung trong terminal, cron và CI. **Nguyên tắc cốt lõi:** Giữ kết quả ở `stdout`, chẩn đoán ở `stderr` và trạng thái ở mã thoát; đổi mức log không được làm đổi hợp đồng dữ liệu.

## Mục tiêu học tập

- Phân biệt trách nhiệm của `stdout`, `stderr` và mã thoát khi ghép CLI vào một pipeline.
- Thiết kế các cờ `-v`, `-vv`, `-q` độc lập với định dạng và nội dung báo cáo.
- Lựa chọn JSON, JSONL hoặc CSV theo cấu trúc dữ liệu, kết quả rỗng và yêu cầu của chương trình nhận.
- Kiểm chứng hành vi thành công, dữ liệu sai, lỗi I/O và lỗi đối số qua ba kênh quan sát riêng biệt.
- Xây dựng cách công bố báo cáo chỉ sau khi CLI thành công và đề xuất mở rộng cho CI mà không phá hành vi mặc định.

Một công cụ dòng lệnh có thể chạy đúng khi người dùng gõ lệnh nhưng vẫn khó đưa vào cron, CI hoặc một chương trình khác. Nguyên nhân thường không nằm ở thuật toán: thông báo tiến trình bị trộn với JSON, mã thoát luôn bằng `0`, một câu hỏi xác nhận khiến job treo, hoặc định dạng bảng thay đổi làm script phân tích sai.

Trong phát triển ứng dụng Python, CLI không chỉ là giao diện cho người vận hành. Nó còn có thể là điểm nối giữa quá trình đóng gói, kiểm thử, tác vụ nền, cơ sở dữ liệu và dịch vụ web. Vì vậy, cần thiết kế đầu ra như một giao diện có hợp đồng rõ ràng, không phải tập hợp các lệnh `print()` tùy hứng.

Bài này xây dựng một CLI báo cáo tồn kho bằng thư viện chuẩn Python. Công cụ đọc dữ liệu, lọc các mặt hàng có số lượng nhỏ hơn hoặc bằng một ngưỡng, rồi xuất báo cáo. Tình huống không có tác dụng phụ lên cơ sở dữ liệu, giúp tập trung vào ba vấn đề: mức độ chi tiết, định dạng đầu ra và khả năng vận hành không tương tác.

## 1. Ba kênh kết quả phải có vai trò riêng

Một tiến trình CLI cung cấp ít nhất ba kênh mà chương trình gọi có thể quan sát:

| Kênh | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| `stdout` | Kết quả mà người gọi yêu cầu | Một tài liệu JSON, một bảng CSV, một báo cáo văn bản |
| `stderr` | Chẩn đoán và thông tin vận hành | Cảnh báo, lý do thất bại, log khi bật chế độ chi tiết |
| Mã thoát | Cho biết tiến trình thành công hay thất bại | `0` khi thành công; mã khác `0` khi thất bại |

Sơ đồ dưới đây tách đường đi của dữ liệu, chẩn đoán và trạng thái. Nhánh log không nối vào bộ render nên bật chế độ chi tiết không làm thay đổi báo cáo.

```mermaid
flowchart TD
    A["Đối số dòng lệnh"] --> B["Phân tích đối số"]
    B -->|Hợp lệ| C["Đọc và xác thực toàn bộ đầu vào"]
    B -->|Sai| E["stderr: thông báo lỗi"]
    C -->|Hợp lệ| D["Lọc và sắp xếp theo SKU"]
    C -->|Lỗi dữ liệu hoặc I/O| E
    D --> F["Render định dạng đã chọn"]
    F --> G["Ghi và flush stdout: chỉ dữ liệu"]
    G -->|Thành công| H["Mã thoát 0"]
    G -->|Lỗi ghi| E
    E --> I["Mã thoát khác 0"]
    C -.-> J["Logger theo mức chi tiết"]
    D -.-> J
    J -.-> K["stderr: log vận hành"]
```

Ví dụ chuyển hướng đúng trong Bash:

```bash
python stock_report.py --input inventory.json --format json \
  > report.json 2> report.log
```

`report.json` chỉ chứa dữ liệu. `report.log` có thể chứa chẩn đoán. Chương trình gọi vẫn phải kiểm tra mã thoát trước khi sử dụng tệp kết quả.

Không nên viết:

```python
print("Đang kết nối cơ sở dữ liệu")
print(json.dumps(result))
```

Nếu hai dòng đều đi ra `stdout`, toàn bộ đầu ra không còn là một tài liệu JSON hợp lệ. Chuyển dòng đầu sang `stderr`, hoặc tốt hơn là đưa nó qua hệ thống logging:

```python
logger.info("Đang kết nối cơ sở dữ liệu")
print(json.dumps(result))
```

Việc tách luồng không chỉ dành cho JSON. Một dòng “Hoàn tất!” chen vào CSV có thể bị hiểu thành một bản ghi dữ liệu. Thanh tiến trình, mã màu ANSI và ký tự điều khiển con trỏ cũng không thuộc về luồng dữ liệu máy đọc.

## 2. Mức độ chi tiết là chính sách chẩn đoán

### Không đồng nhất verbosity với nội dung báo cáo

Cần phân biệt hai lựa chọn độc lập:

- **Định dạng và nội dung kết quả:** JSON hay CSV, chọn cột nào, lấy bao nhiêu bản ghi.
- **Mức chẩn đoán:** có hiện thông tin tiến trình hoặc dữ liệu hỗ trợ điều tra lỗi hay không.

`--verbose` không nên tự thêm trường chẩn đoán vào JSON. Tương tự, chọn `--format json` không có nghĩa là tắt mọi lỗi. Lỗi vẫn phải xuất hiện trên `stderr` và được phản ánh bằng mã thoát.

Một chính sách dễ giải thích:

| Tùy chọn | Mức log thấp nhất | Ý nghĩa |
| --- | --- | --- |
| Không có | `WARNING` | Im lặng khi chạy bình thường; hiện cảnh báo và lỗi |
| `-v` | `INFO` | Thêm các mốc tiến trình và số lượng xử lý |
| `-vv` trở lên | `DEBUG` | Thêm quyết định nội bộ hữu ích khi điều tra |
| `-q`, `--quiet` | `ERROR` | Chỉ giữ lỗi |

Ở CLI minh họa, `--quiet` chỉ giảm **chẩn đoán**, không xóa báo cáo trên `stdout`. Đây là một lựa chọn thiết kế, không phải ý nghĩa bắt buộc của từ “quiet” trong mọi CLI. Phải ghi rõ trong `--help` để người dùng không đoán.

`-q` và `-v` được đặt trong một nhóm loại trừ nhau. Nếu người dùng truyền cả hai, chương trình báo lỗi đối số thay vì âm thầm áp dụng tùy chọn đứng cuối.

### Log cần giúp chẩn đoán mà không làm lộ dữ liệu

Nội dung phù hợp gồm:

- Đã bắt đầu đọc hoặc xác thực đầu vào.
- Có bao nhiêu bản ghi hợp lệ, bao nhiêu bản ghi được chọn.
- Đang dùng định dạng nào hoặc ngưỡng lọc nào.
- Loại lỗi I/O, mã yêu cầu hoặc tên bước xử lý nếu có.

Không đưa mật khẩu, token, chuỗi kết nối chứa bí mật hoặc toàn bộ dữ liệu khách hàng vào log, kể cả ở `DEBUG`. Không mặc định in traceback cho các lỗi người dùng có thể sửa như tệp JSON sai cú pháp. Với lỗi nội bộ, nên có cơ chế điều tra riêng và chính sách che dữ liệu nhạy cảm.

Nếu một thư viện phụ cũng ghi log, cần kiểm tra đầu ra của nó. Chỉ thiết kế logger của ứng dụng đúng chưa đủ nếu thư viện vẫn `print()` thông báo ra `stdout`.

### Tách logger khỏi phần hiển thị dữ liệu

Trong chương trình CLI, có thể cấu hình logging tại điểm vào:

```python
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
    stream=sys.stderr,
)
```

Phần xử lý nghiệp vụ dùng `logger.info()` hoặc `logger.debug()`, còn bộ xuất báo cáo chịu trách nhiệm tạo dữ liệu. Nếu tái sử dụng phần nghiệp vụ trong máy chủ web hay tác vụ nền, không cấu hình lại root logger ở giữa một hàm xử lý. Chính ứng dụng chủ phải quyết định cách thu thập log.

## 3. Chọn định dạng theo người nhận

### Văn bản cho người đọc

Văn bản có thể có tiêu đề, căn cột, mô tả kết quả rỗng và đơn vị. Nó thuận tiện khi thao tác trực tiếp nhưng không nên trở thành giao diện mà script phải cắt chuỗi để phân tích.

Ví dụ:

```text
Mặt hàng có số lượng <= 3
SKU	Số lượng
A-01	2
C-03	0
```

Nếu sau này đổi tiêu đề sang ngôn ngữ khác hoặc căn cột đẹp hơn, chương trình đọc văn bản có thể hỏng. Hướng dẫn người viết script dùng một định dạng máy đọc thay vì hứa ổn định khoảng trắng của bảng.

### JSON cho một kết quả có cấu trúc

JSON phù hợp khi cần dữ liệu lồng nhau và metadata:

```json
{
  "schema_version": 1,
  "max_quantity": 3,
  "count": 2,
  "items": [
    {"sku": "A-01", "quantity": 2},
    {"sku": "C-03", "quantity": 0}
  ]
}
```

Một lần chạy tạo đúng một tài liệu JSON trên `stdout`. Không nối nhiều tài liệu JSON độc lập rồi vẫn gọi đó là “JSON”. Trường `count` bằng độ dài `items`, còn số lượng vẫn là số, không phải chuỗi đã chèn dấu phân cách hàng nghìn.

Dữ liệu rỗng vẫn là thành công:

```json
{"schema_version": 1, "max_quantity": 3, "count": 0, "items": []}
```

Đừng thay bằng chuỗi `"Không có dữ liệu"`, đối tượng có cấu trúc khác, hoặc một lỗi nếu “không có mặt hàng phù hợp” là kết quả hợp lệ.

### JSON Lines cho các bản ghi độc lập

JSON Lines, thường dùng phần mở rộng `.jsonl`, đặt mỗi bản ghi JSON hoàn chỉnh trên một dòng vật lý:

```jsonl
{"schema_version": 1, "sku": "A-01", "quantity": 2}
{"schema_version": 1, "sku": "C-03", "quantity": 0}
```

Không pretty-print một bản ghi ra nhiều dòng trong định dạng này. Nếu chuỗi chứa ký tự xuống dòng, bộ mã hóa JSON phải biểu diễn nó bằng escape trong bản ghi.

JSONL thuận tiện cho pipeline và dữ liệu lớn, nhưng **chọn định dạng JSONL không tự làm chương trình tiết kiệm bộ nhớ**. Muốn xử lý streaming thật sự, cả đọc dữ liệu, biến đổi lẫn ghi đầu ra đều phải làm theo từng phần. Việc sắp xếp toàn bộ dữ liệu cũng có thể phá vỡ tính streaming.

Trong hợp đồng của bài này, JSONL không có dòng metadata riêng; mỗi dòng là một mặt hàng có `schema_version`. Kết quả rỗng có không dòng nào. Nếu cần cả ngưỡng lọc và số lượng ngay cả khi không có bản ghi, hãy dùng JSON.

### CSV cho dữ liệu phẳng

CSV hợp với bảng có tập cột cố định:

```csv
sku,quantity
A-01,2
C-03,0
```

Cần quy định tên và thứ tự cột, dấu phân cách, quy tắc quote, mã hóa và cách biểu diễn giá trị thiếu. Dùng `csv.writer` hoặc `csv.DictWriter`; không tự nối trường bằng dấu phẩy. Dấu phẩy, dấu nháy hoặc xuống dòng bên trong một trường phải được xử lý đúng theo định dạng.

CSV không mang kiểu dữ liệu đầy đủ. Khi đọc lại, chương trình cần biết `quantity` là số nguyên. Dữ liệu không có bản ghi vẫn xuất hàng tiêu đề, giúp trình đọc nhận biết schema.

Lưu ý bảo mật: quote CSV đúng không đồng nghĩa an toàn khi mở bằng phần mềm bảng tính. Một trường văn bản bắt đầu bằng ký tự được bảng tính hiểu là công thức có thể gây rủi ro. Với các trường văn bản tự do, cần một chính sách xuất dành cho bảng tính và ghi rõ việc biến đổi dữ liệu. SKU trong ví dụ bên dưới bị giới hạn ký tự nên không cho phép các tiền tố công thức đó.

### Không âm thầm đổi định dạng theo môi trường

Có thể tự chọn màu hoặc thanh tiến trình dựa trên `sys.stderr.isatty()`, nhưng không nên tự đổi từ JSON sang bảng chỉ vì phát hiện terminal. Một lệnh có `--format json` phải giữ JSON khi chạy trong terminal, qua pipe, cron hoặc CI.

Nếu bổ sung màu, một thiết kế phổ biến là `--color auto|always|never`. Chế độ `auto` chỉ dùng màu khi luồng hiển thị phù hợp. Đừng đưa mã ANSI vào JSON hoặc CSV, dù đang chạy tương tác. CLI minh họa không dùng màu hay thanh tiến trình.

## 4. Hợp đồng CLI minh họa

Lệnh có dạng:

```text
python stock_report.py --input PATH \
  [--max-quantity N] [--format text|json|jsonl|csv] [-v | -q]
```

Quy ước cụ thể:

- `--input` là bắt buộc. Giá trị `-` nghĩa là đọc từ `stdin`.
- Đầu vào là một mảng JSON; mỗi phần tử cần có `sku` và `quantity`.
- SKU dài từ 1 đến 64 ký tự, bắt đầu bằng chữ hoặc số ASCII; các ký tự còn lại là chữ, số, `_`, `.` hoặc `-`. SKU không được trùng nhau.
- `quantity` là số nguyên không âm. Giá trị JSON `true` và `false` không được chấp nhận làm số lượng.
- Các trường khác trong bản ghi được bỏ qua; không được tự động đưa chúng vào đầu ra.
- `--max-quantity` mặc định bằng `3`; giá trị phải là số nguyên không âm.
- `--format` mặc định là `text`, không phụ thuộc TTY. Script nên chỉ định định dạng một cách tường minh.
- Bản ghi được sắp xếp theo SKU bằng thứ tự chuỗi của Python, không theo locale.
- Đầu vào/đầu ra dùng UTF-8; đầu ra báo cáo dùng ký tự xuống dòng LF.
- Công cụ không hỏi tương tác, không yêu cầu nhập qua `input()`, không phụ thuộc thư mục home để lấy dữ liệu.
- Toàn bộ đầu vào được xác thực trước khi xuất báo cáo.

Mã thoát do ứng dụng quy định:

| Mã | Ý nghĩa trong công cụ này |
| --- | --- |
| `0` | Đọc, xác thực và ghi báo cáo thành công; có thể không có bản ghi phù hợp |
| `1` | Không hoàn tất do đầu đọc pipe đóng sớm |
| `2` | Đối số dòng lệnh không hợp lệ, do `argparse` xử lý |
| `3` | Lỗi I/O khi đọc hoặc ghi |
| `4` | Dữ liệu đầu vào không hợp lệ |
| `130` | Người dùng ngắt bằng `Ctrl+C`, theo quy ước của chương trình |

Các mã này không phải tiêu chuẩn chung cho mọi CLI. `130` là quy ước quen thuộc trong môi trường shell kiểu Unix; không nên suy diễn rằng mọi nền tảng hay mọi cách gửi tín hiệu đều tạo cùng mã trả về. Một lỗi nội bộ không được dự liệu cũng không được chuyển thành thành công.

Dữ liệu đầu vào dùng xuyên suốt ví dụ:

```json
[
  {"sku": "B-02", "quantity": 8},
  {"sku": "A-01", "quantity": 2},
  {"sku": "C-03", "quantity": 0}
]
```

Ở ngưỡng mặc định `3`, kết quả gồm `A-01` và `C-03`, theo đúng thứ tự đó.

## 5. Sản phẩm mẫu: CLI báo cáo tồn kho hoàn chỉnh

Mã dưới đây dành cho Python 3.10 trở lên, lưu dưới tên `stock_report.py`. Các hàm đọc, xác thực và render được tách riêng để dễ kiểm thử. Ví dụ ưu tiên hợp đồng rõ ràng cho dữ liệu vừa bộ nhớ, không phải một bộ xử lý streaming hoặc báo cáo hàng triệu bản ghi.

```python
import argparse
import csv
import io
import json
import logging
import os
import re
import sys


logger = logging.getLogger("stock_report")
SKU_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


class DataError(Exception):
    """Đầu vào đã đọc được nhưng không đúng hợp đồng dữ liệu."""


def configure_streams():
    # Chỉ gọi ở điểm vào của CLI, không gọi từ thư viện nghiệp vụ.
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(
            encoding="utf-8", errors="backslashreplace", newline="\n"
        )


def non_negative_int(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("phải là số nguyên không âm") from None
    if number < 0:
        raise argparse.ArgumentTypeError("phải là số nguyên không âm")
    return number


def build_parser():
    parser = argparse.ArgumentParser(
        description="Báo cáo mặt hàng có số lượng không vượt quá một ngưỡng."
    )
    parser.add_argument(
        "--input", required=True, help="Tệp JSON UTF-8; dùng - để đọc stdin"
    )
    parser.add_argument(
        "--max-quantity", type=non_negative_int, default=3,
        help="Ngưỡng số lượng, bao gồm cả giá trị này (mặc định: 3)"
    )
    parser.add_argument(
        "--format", choices=("text", "json", "jsonl", "csv"), default="text",
        help="Định dạng báo cáo (mặc định: text)"
    )
    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument(
        "-v", "--verbose", action="count", default=0,
        help="Tăng log: -v là INFO, -vv là DEBUG"
    )
    verbosity.add_argument(
        "-q", "--quiet", action="store_true",
        help="Chỉ ghi log lỗi; vẫn giữ báo cáo trên stdout"
    )
    return parser


def configure_logging(args):
    if args.quiet:
        level = logging.ERROR
    elif args.verbose >= 2:
        level = logging.DEBUG
    elif args.verbose == 1:
        level = logging.INFO
    else:
        level = logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )


def read_items(path):
    try:
        if path == "-":
            raw = sys.stdin.read()
        else:
            with open(path, "r", encoding="utf-8") as source:
                raw = source.read()
    except UnicodeError:
        raise DataError("Đầu vào phải là văn bản UTF-8 hợp lệ.") from None

    try:
        records = json.loads(raw)
    except ValueError:
        raise DataError("Đầu vào không phải JSON hợp lệ.") from None

    if not isinstance(records, list):
        raise DataError("Gốc JSON phải là một mảng.")

    items = []
    seen = set()
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise DataError(f"Bản ghi {index} phải là một đối tượng.")
        sku = record.get("sku")
        quantity = record.get("quantity")
        if not isinstance(sku, str) or not SKU_PATTERN.fullmatch(sku):
            raise DataError(f"SKU của bản ghi {index} không hợp lệ.")
        # bool là lớp con của int trong Python, nên cần loại riêng.
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise DataError(f"Số lượng của bản ghi {index} phải là số nguyên.")
        if quantity < 0:
            raise DataError(f"Số lượng của bản ghi {index} không được âm.")
        if sku in seen:
            raise DataError(f"Bản ghi {index} có SKU trùng.")
        seen.add(sku)
        items.append({"sku": sku, "quantity": quantity})
    return items


def select_items(items, max_quantity):
    selected = [item for item in items if item["quantity"] <= max_quantity]
    return sorted(selected, key=lambda item: item["sku"])


def render_report(items, max_quantity, output_format):
    if output_format == "json":
        document = {
            "schema_version": 1,
            "max_quantity": max_quantity,
            "count": len(items),
            "items": items,
        }
        return json.dumps(
            document, ensure_ascii=False, sort_keys=True, indent=2
        ) + "\n"

    if output_format == "jsonl":
        return "".join(
            json.dumps(
                {"schema_version": 1, **item},
                ensure_ascii=False, sort_keys=True,
            ) + "\n"
            for item in items
        )

    if output_format == "csv":
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(
            buffer, fieldnames=("sku", "quantity"), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(items)
        return buffer.getvalue()

    lines = [f"Mặt hàng có số lượng <= {max_quantity}", "SKU\tSố lượng"]
    lines.extend(f"{item['sku']}\t{item['quantity']}" for item in items)
    if not items:
        lines.append("Không có mặt hàng phù hợp.")
    return "\n".join(lines) + "\n"


def silence_broken_stdout():
    # Tránh lỗi flush lặp lại lúc Python kết thúc sau BrokenPipeError.
    # Hàm này dùng cho stdout thực của tiến trình CLI.
    fd = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(fd, sys.stdout.fileno())
    finally:
        os.close(fd)


def main(argv=None):
    args = build_parser().parse_args(argv)
    configure_logging(args)
    logger.debug(
        "Cấu hình: format=%s, max_quantity=%d", args.format, args.max_quantity
    )

    try:
        logger.info("Đang đọc và xác thực đầu vào")
        items = read_items(args.input)
    except DataError as exc:
        logger.error("%s", exc)
        return 4
    except OSError as exc:
        logger.error("Không đọc được dữ liệu đầu vào.")
        logger.debug("Loại lỗi I/O: %s", type(exc).__name__)
        return 3

    selected = select_items(items, args.max_quantity)
    logger.info("Đã đọc %d mặt hàng; chọn %d mặt hàng", len(items), len(selected))
    payload = render_report(selected, args.max_quantity, args.format)

    try:
        sys.stdout.write(payload)
        # Flush trong try để quan sát lỗi ghi trước khi trả mã thành công.
        sys.stdout.flush()
    except BrokenPipeError:
        silence_broken_stdout()
        return 1
    except OSError as exc:
        logger.error("Không ghi được báo cáo.")
        logger.debug("Loại lỗi I/O: %s", type(exc).__name__)
        return 3

    logger.debug("Đã ghi xong báo cáo")
    return 0


if __name__ == "__main__":
    configure_streams()
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("ERROR: Đã hủy thao tác.", file=sys.stderr)
        raise SystemExit(130)
```

### Các quyết định đáng chú ý

**`return 4` chưa tự kết thúc tiến trình.** `main()` trả số, rồi `raise SystemExit(main())` biến số đó thành mã thoát. Nếu chỉ gọi `main()` mà bỏ qua kết quả, shell có thể nhận `0` dù hàm đã trả một mã lỗi.

**`argparse` xử lý lỗi giao diện.** Ví dụ, `--format xml`, thiếu `--input`, số âm ở `--max-quantity` hoặc kết hợp `-v -q` làm chương trình kết thúc với mã `2`. `--help` là một yêu cầu thành công và kết thúc với mã `0`.

**Không dùng ngoại lệ để biểu diễn kết quả rỗng.** Một mảng `[]` hợp lệ hoặc không có SKU nào đạt ngưỡng đều tạo báo cáo thành công. Nếu muốn CI thất bại khi phát hiện tồn kho thấp, nên thêm một tùy chọn kiểm tra riêng cùng mã thoát được tài liệu hóa, thay vì âm thầm thay đổi ý nghĩa của lệnh báo cáo.

**Chẩn đoán không đưa nguyên dữ liệu vào lỗi.** Thông báo chỉ nêu vị trí bản ghi và loại vấn đề. Log `DEBUG` không in nội dung tệp hoặc giá trị bí mật. Mẫu cố ý không đưa traceback vào các lỗi dữ liệu và I/O đã dự liệu.

**Đầu ra được dựng sau khi xác thực đầy đủ.** Không có một nửa báo cáo thành công rồi mới phát hiện bản ghi cuối sai. Tuy vậy, một lần `write()` hoặc `flush()` vẫn có thể lỗi sau khi hệ điều hành đã nhận một phần dữ liệu. Không được xem `stdout` là một giao dịch nguyên tử.

**Giới hạn tài nguyên vẫn cần được xử lý khi triển khai.** Mẫu nạp toàn bộ tệp, tạo danh sách mới và dựng chuỗi báo cáo trong bộ nhớ. Với đầu vào lớn hoặc không đáng tin cậy, cần giới hạn kích thước, số bản ghi, độ sâu dữ liệu và thiết kế streaming hoặc xử lý theo lô phù hợp. Một số lỗi nội bộ hay giới hạn tài nguyên không nằm trong bảng ánh xạ lỗi dữ liệu của mẫu.

**Broken pipe là một chính sách riêng.** Khi lệnh phía sau đóng pipe sớm, chương trình không nên in một traceback khó hiểu. Mẫu coi việc chưa truyền hết báo cáo là thất bại và trả `1`. Một CLI khác có thể chọn quy ước khác, nhưng phải nói rõ, nhất là khi người dùng thường ghép lệnh với `head`.

### Kịch bản đầu-cuối và kết quả nghiệm thu

Một job cần gửi danh sách tồn kho thấp cho hệ thống khác. Dùng đúng ba bản ghi ở mục 4: `B-02` có `8`, `A-01` có `2`, `C-03` có `0`; lưu chúng thành `inventory.json` UTF-8. Lưu toàn bộ mã trên thành `stock_report.py` trong cùng thư mục, rồi chạy bằng Bash với Python 3.10 trở lên:

```bash
python stock_report.py --input inventory.json --max-quantity 3 \
  --format json -v > report.json 2> report.log
rc=$?
printf 'Mã thoát: %s\n' "$rc"
```

Ở nhánh thành công, mã thoát là `0`, `report.log` chứa hai dòng `INFO` về đọc đầu vào và chọn `2` trong `3` mặt hàng. Toàn bộ `report.json` là tài liệu sau, không có log hoặc mã màu:

```json
{
  "count": 2,
  "items": [
    {
      "quantity": 2,
      "sku": "A-01"
    },
    {
      "quantity": 0,
      "sku": "C-03"
    }
  ],
  "max_quantity": 3,
  "schema_version": 1
}
```

Ba điểm thiết kế thể hiện trực tiếp trong sản phẩm là: (1) xác thực toàn bộ trước khi render để không phát hành một báo cáo chứa dữ liệu chỉ hợp lệ một phần; (2) sắp xếp SKU và giữ kiểu số nguyên để người nhận so sánh ổn định, không phải cắt chuỗi trình bày; (3) tách logger khỏi bộ render để thêm `-v` vẫn giữ nguyên `report.json`. Trường phiên bản cho phép người nhận từ chối schema chưa hỗ trợ, thay vì diễn giải nhầm.

**Nhánh biên hợp lệ:** Thay đầu vào bằng `[]` vẫn trả `0`, JSON có `count: 0` và `items: []`; không coi thiếu mặt hàng cần bổ sung là lỗi vận hành. **Nhánh ngoại lệ:** Đầu vào `[{"sku":"A-01","quantity":true}]` trả `4`, không ghi báo cáo và có dòng `ERROR` trên `stderr`, vì giá trị boolean không phải số lượng tồn kho hợp lệ. Nếu chuyển hướng trực tiếp như lệnh trên, tệp báo cáo bị cắt trước khi CLI chạy; mục 7 trình bày cách công bố an toàn bằng tệp tạm.

## 6. Dùng cùng một lệnh trong terminal và script

### Người vận hành cần quan sát tiến trình

```bash
python stock_report.py --input inventory.json -v
```

Thông tin như sau đi ra `stderr`:

```text
INFO: Đang đọc và xác thực đầu vào
INFO: Đã đọc 3 mặt hàng; chọn 2 mặt hàng
```

Báo cáo vẫn đi ra `stdout`. Bật `-vv` bổ sung chẩn đoán nhưng không thay đổi các bản ghi được chọn hoặc schema dữ liệu.

### Chương trình khác cần JSON sạch

```bash
python stock_report.py --input inventory.json --format json \
  > report.json 2> report.log
rc=$?
if [ "$rc" -ne 0 ]; then
  printf 'Tạo báo cáo thất bại, mã %s\n' "$rc" >&2
  exit "$rc"
fi
```

`rc=$?` phải nằm ngay sau lệnh cần kiểm tra. Một lệnh khác chạy xen giữa sẽ làm `$?` chứa trạng thái của lệnh đó. Các ví dụ shell trong bài dùng Bash; không sao chép nguyên cú pháp này sang PowerShell.

### Đọc từ stdin

```bash
python stock_report.py --input - --format jsonl \
  < inventory.json > low-stock.jsonl
```

Ở đây `stdin` dành cho dữ liệu. Không thể đồng thời dùng nó để hỏi “Có tiếp tục không?”. Một ứng dụng có thao tác ghi dữ liệu nên có chế độ không tương tác rõ ràng; nếu thiếu lựa chọn bắt buộc thì thất bại sớm thay vì đợi nhập mãi.

### Ghép pipeline và giữ lỗi

Ví dụ sau cần cài công cụ `jq` để đọc trường `count`:

```bash
set -o pipefail
python stock_report.py --input inventory.json --format json | jq '.count'
rc=$?
exit "$rc"
```

Nếu không bật `pipefail`, trạng thái pipeline trong Bash thường là trạng thái của lệnh cuối. CLI có thể đã lỗi nhưng pipeline vẫn có vẻ thành công nếu lệnh cuối trả `0`.

Khi bật `pipefail`, Bash trả trạng thái của lệnh lỗi ở bên phải nhất, không nhất thiết là mã của Python. Nếu cần phân biệt lỗi từng công đoạn, lấy mảng `PIPESTATUS` ngay sau pipeline hoặc quản lý từng tiến trình riêng.

Tránh cách này khi bên nhận cần dữ liệu máy đọc:

```bash
# Sai với hợp đồng JSON: stderr bị nhập vào luồng dữ liệu.
python stock_report.py --input inventory.json --format json -v 2>&1 | jq '.'
```

### Gọi từ một chương trình Python

Dùng danh sách đối số để không phải tự ghép chuỗi shell:

```python
import json
import subprocess
import sys

try:
    result = subprocess.run(
        [
            sys.executable, "stock_report.py",
            "--input", "inventory.json",
            "--format", "json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )
except subprocess.TimeoutExpired:
    raise RuntimeError("CLI vượt quá thời gian cho phép") from None

if result.returncode != 0:
    raise RuntimeError(f"CLI thất bại với mã {result.returncode}")

report = json.loads(result.stdout)
if report["schema_version"] != 1:
    raise RuntimeError("Phiên bản schema chưa được hỗ trợ")

print(report["count"])
```

Chỉ phân tích dữ liệu sau khi kiểm tra trạng thái thành công. `stderr` có thể được lưu riêng để điều tra nhưng không nên tự động phát tán vào log công khai. Trong ứng dụng thật, dùng đường dẫn script, đường dẫn dữ liệu và thư mục làm việc đã biết; ví dụ trên giả định các tệp nằm trong thư mục hiện tại. `capture_output=True` giữ dữ liệu trong bộ nhớ, nên cũng không thích hợp với đầu ra không giới hạn.

## 7. Đưa vào cron hoặc CI mà không tạo báo cáo hỏng

### Không dựa vào môi trường của terminal

Một job nền có thể có `PATH`, locale, thư mục hiện tại và quyền truy cập khác với phiên shell đang mở. Hãy xác định:

- Trình thông dịch Python hoặc entry point nào được sử dụng, thuộc môi trường ảo nào.
- Đường dẫn cấu hình, đầu vào và đầu ra.
- Cách cung cấp bí mật, không đưa token trực tiếp vào đối số nếu có nguy cơ lộ qua danh sách tiến trình hoặc log.
- Thời gian chờ, giới hạn tài nguyên và cách ngắt job.
- Nơi lưu chẩn đoán, chính sách lưu giữ và thông báo khi thất bại.
- Có được chạy chồng nhiều phiên hay không.

CLI đọc file như mẫu không tự phát sinh retry. Nếu đổi nguồn thành API hoặc cơ sở dữ liệu, cần đặt timeout ở lớp kết nối và phân biệt lỗi tạm thời với lỗi dữ liệu. Không retry lỗi cú pháp JSON hoặc tham số sai như thể đó là lỗi mạng.

### Giữ báo cáo cũ cho đến khi có báo cáo mới hợp lệ

Lệnh chuyển hướng `> report.json` làm shell cắt nội dung tệp trước khi Python chạy. Nếu đầu vào lỗi, người dùng có thể mất báo cáo tốt lần trước và nhận một tệp rỗng. Có thể dùng tệp tạm cùng thư mục rồi chỉ thay thế khi lệnh thành công.

Ví dụ Bash dưới đây giả định thư mục `/srv/reports` đã tồn tại, ghi được và các đường dẫn triển khai đã được thiết lập:

```bash
#!/usr/bin/env bash
set -u
set -o pipefail

report=/srv/reports/low-stock.json
log=/srv/reports/low-stock.log

tmp=$(mktemp "${report}.tmp.XXXXXX") || exit 3
trap 'rm -f -- "$tmp"' EXIT

if /srv/stock/.venv/bin/python /srv/stock/stock_report.py \
    --input /srv/stock/data/inventory.json \
    --max-quantity 3 --format json > "$tmp" 2> "$log"; then
  mv -f -- "$tmp" "$report" || exit 3
else
  rc=$?
  printf 'Không thay báo cáo cũ; CLI trả mã %s\n' "$rc" >&2
  exit "$rc"
fi
```

Tệp tạm nằm cùng thư mục với báo cáo để việc thay thế trên hệ thống tệp hỗ trợ rename nguyên tử không đi qua bước sao chép giữa hai filesystem. Đây là bảo vệ cách công bố báo cáo, không phải bảo đảm độ bền dữ liệu khi mất điện hoặc giải pháp khóa nhiều job. Nếu chạy chồng, cần cơ chế khóa hay điều phối riêng. Tệp log trong ví dụ được ghi đè mỗi lần chạy; nếu cần lịch sử, phải thiết kế lưu log hoặc chuyển log sang hệ thống thu thập tập trung.

### Tính lặp lại và tác dụng phụ

Đối với cùng một tập dữ liệu và cùng tùy chọn, các định dạng máy đọc của mẫu có thứ tự bản ghi, cột và cách tuần tự hóa ổn định. Chương trình không chèn thời gian hiện tại hoặc thông báo ngẫu nhiên vào báo cáo. Điều này giúp so sánh kết quả, kiểm thử và lưu cache.

Tính ổn định của báo cáo khác với tính idempotent của thao tác. Khi CLI được mở rộng để ghi cơ sở dữ liệu, gửi thông báo hoặc gọi API thay đổi trạng thái:

- Xác định điều gì xảy ra nếu job bị gọi hai lần.
- Không retry thao tác có tác dụng phụ một cách mù quáng.
- Cân nhắc khóa duy nhất, giao dịch hoặc idempotency key theo hệ thống đích.
- Nếu có `--dry-run`, phải mô tả rõ nó bỏ qua những thay đổi nào; nó không tự bảo đảm lần chạy thật sau đó sẽ thành công.
- Các thao tác nguy hiểm cần lựa chọn xác nhận rõ ràng dành cho tự động hóa, không đơn thuần bỏ qua mọi bảo vệ khi phát hiện không có TTY.

## 8. Giữ tương thích cho người viết script

Khi có người dùng `json.loads()`, `jq`, `csv.DictReader` hoặc công cụ CI để đọc đầu ra, đầu ra đã trở thành API.

Những thay đổi có thể làm hỏng người gọi gồm:

- Đổi `quantity` từ số nguyên sang chuỗi có đơn vị.
- Đổi tên `items`, bỏ `schema_version`, hoặc đổi ý nghĩa ngưỡng lọc.
- Thay đổi việc kết quả rỗng trả `0` hay mã lỗi.
- Tự đưa cảnh báo vào đầu hoặc cuối JSON.
- Đổi thứ tự/tên cột CSV mà không có cơ chế chuyển đổi.
- Đổi định dạng mặc định và cho rằng mọi script đều đã chỉ định `--format`.

Nên ghi phiên bản schema cho định dạng có khả năng mang metadata. Sự hiện diện của `schema_version` không tự giải quyết tương thích; cần công bố thay đổi nào giữ tương thích, thay đổi nào đòi hỏi người gọi cập nhật. Với CSV, có thể gắn phiên bản vào tùy chọn hoặc tài liệu hợp đồng thay vì thêm một dòng chú thích phá vỡ hàng tiêu đề.

Người gọi JSON nên đọc theo tên khóa, không phụ thuộc khoảng trắng hoặc thứ tự khóa. Việc mẫu dùng `sort_keys=True` giúp kết quả tuần tự hóa dễ so sánh, không làm thứ tự khóa trở thành cách truy cập dữ liệu.

Thông báo lỗi văn bản có thể cải thiện mà không đổi schema báo cáo. Đừng buộc script tìm chuỗi “không tồn tại” hoặc “thất bại” để xác định lỗi. Nếu người gọi thật sự cần phân loại chi tiết hơn mã thoát, có thể bổ sung đầu ra lỗi có cấu trúc trên `stderr` bằng một tùy chọn riêng. Khi đó phải quy định các dòng log có cùng cấu trúc hay bị tắt; không trộn JSON lỗi với log văn bản rồi tuyên bố toàn bộ `stderr` là JSON.

## 9. Kiểm thử đúng hợp đồng, không chỉ nhìn màn hình

Một bộ kiểm thử CLI cần quan sát riêng `stdout`, `stderr` và mã thoát. Kiểm thử hàm lọc thành công chưa chứng minh script có thể chạy tự động.

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| JSON với dữ liệu mẫu | Mã `0`; `json.loads(stdout)` thành công; `count == 2` |
| Cùng lệnh với `-v` và `-vv` | Dữ liệu `stdout` không đổi; chẩn đoán chỉ tăng ở `stderr` |
| Có `-q` khi đầu vào sai | Mã `4`; lỗi vẫn hiện trên `stderr` |
| Không có mặt hàng phù hợp | Mã `0`; JSON có `items: []`; CSV vẫn có header; JSONL rỗng |
| Thiếu `--input` hoặc định dạng lạ | Mã `2`; thông báo cách dùng không làm giả báo cáo |
| Kết hợp `-v -q` | Bị từ chối như lỗi đối số |
| Tệp không đọc được | Mã `3`; không xuất một báo cáo thành công |
| JSON sai, gốc không phải mảng | Mã `4`; không có dữ liệu báo cáo trên `stdout` |
| `quantity: true`, số âm, SKU trùng | Mã `4`; kiểm tra dữ liệu không bị lỏng vì kiểu Python |
| Đảo thứ tự đầu vào | Thứ tự SKU trong kết quả vẫn như hợp đồng |
| Đọc bằng `--input -` | Không hỏi tương tác; nhận đúng dữ liệu từ stdin |
| CSV và JSONL | Dùng parser tương ứng để đọc lại; không chỉ so bằng mắt |
| Pipe bị đóng hoặc đầu ra không ghi được | Không báo thành công; không có traceback broken pipe thông thường |
| Ngắt thao tác, hết thời gian | Không treo vô hạn; hệ thống gọi phân biệt thất bại với kết quả rỗng |

Một số kiểm thử nên dùng tiến trình con thật. Cách này phát hiện lỗi cấu hình stream, mã thoát và vấn đề ở điểm vào chương trình mà kiểm thử gọi trực tiếp `main()` có thể bỏ sót. Khi kiểm thử CLI lỗi, truyền timeout để chính bộ kiểm thử không bị treo.

Với đầu ra máy đọc, ưu tiên kiểm thử cấu trúc và kiểu dữ liệu. Có thể bổ sung kiểm thử byte ổn định khi tính tái lập là yêu cầu rõ ràng, nhưng đừng chỉ kiểm thử nguyên chuỗi JSON nếu khoảng trắng không thuộc hợp đồng. Với thông báo dành cho con người, kiểm tra ý nghĩa và kênh xuất thay vì khóa mọi dấu cách vào một snapshot khó bảo trì.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| In “Đang xử lý” bằng `print()` trước JSON hoặc dùng `2>&1` để đưa tất cả vào parser JSON | Log trở thành một phần của luồng dữ liệu; `json.loads()` hoặc `jq` không đọc được toàn bộ đầu ra | Dùng logger ghi `stderr`; chuyển hướng `> report.json 2> report.log` và chỉ phân tích `stdout` khi mã thoát phù hợp |
| `-v` tự thêm trường debug vào JSON, hoặc `-q` xóa luôn báo cáo và lỗi | Trộn chính sách chẩn đoán với dữ liệu; script có thể nhận schema khác hoặc mất lý do thất bại | Chỉ đổi mức logger `WARNING → INFO → DEBUG`; `-q` đặt `ERROR`, vẫn giữ báo cáo và thông báo lỗi |
| `main()` trả mã lỗi nhưng entry point bỏ qua, hoặc đọc `$?` sau một lệnh `printf` khác | Trạng thái hàm không tự thành mã thoát; shell có thể thấy thành công hoặc trạng thái của lệnh không liên quan | Dùng `raise SystemExit(main())`; lấy `rc=$?` ngay sau lệnh; với pipeline Bash dùng `pipefail` hoặc lưu `PIPESTATUS` ngay lập tức |
| Chấp nhận `quantity: true` khi chỉ kiểm tra `isinstance(quantity, int)` | `bool` kế thừa `int`; dữ liệu sai có thể bị tính như tồn kho `1` | Kiểm tra và từ chối `isinstance(quantity, bool)` trước khi chấp nhận số nguyên, rồi kiểm tra không âm |
| Tạo CSV bằng `','.join(values)` và cho rằng quote đúng là đủ an toàn cho bảng tính | Dấu phẩy, nháy, xuống dòng có thể phá bản ghi; công thức bảng tính là rủi ro khác với cú pháp CSV | Dùng `csv.DictWriter` với cột cố định; với trường tự do cần chính sách xuất dành cho bảng tính. Giữ ràng buộc SKU của mẫu khi không cần văn bản tự do |
| Chuyển hướng thẳng vào báo cáo tốt lần trước rồi mới kiểm tra lỗi | Shell cắt tệp trước khi chạy CLI; đầu vào sai vẫn làm mất báo cáo cũ | Ghi tệp tạm cùng thư mục, chỉ `mv` khi CLI trả `0`, dùng `trap` dọn tệp tạm khi thất bại |
| Gọi `input()` để xác nhận sau khi đã dùng `--input -`, hoặc chờ hỏi trong CI | `stdin` đã thuộc về dữ liệu hoặc không có người trả lời; job đọc nhầm dữ liệu hay chờ vô hạn | Không hỏi trong CLI báo cáo; công cụ có tác dụng phụ phải có lựa chọn không tương tác rõ ràng, thiếu lựa chọn thì thất bại sớm; chương trình gọi đặt timeout |

## Bài thực hành

Bốn bài sau độc lập; mỗi bài bắt đầu từ mã gốc trong mục 5, không mặc nhiên dùng thay đổi của bài khác. Lệnh shell dùng Bash, Python 3.10 trở lên; thực hiện trong thư mục thử nghiệm có quyền ghi.

1. **Xuất dữ liệu và tách log.** `inventory.json` chứa `[{"sku":"B-02","quantity":8},{"sku":"A-01","quantity":2},{"sku":"C-03","quantity":0}]`. Viết lệnh lấy các mặt hàng có số lượng không quá `0` thành `zero-stock.csv`, lưu log `INFO` vào `zero-stock.log` và lấy ngay mã thoát. Nêu chính xác các hàng CSV cùng mã thoát dự kiến.
2. **Xử lý giá trị biên sai kiểu.** `invalid.json` chứa `[{"sku":"A-01","quantity":true}]`. Chạy với `--format json -q`; dự đoán riêng `stdout`, `stderr` và mã thoát. Chỉ ra điều kiện kiểm tra cần có để không coi boolean như số nguyên, giải thích vì sao không được xuất báo cáo rỗng thành công thay thế.
3. **Công bố báo cáo an toàn.** `report.json` đang chứa báo cáo JSON hợp lệ từ lần chạy trước; `invalid.json` chỉ chứa ký tự `[` nên JSON chưa hoàn chỉnh. Viết wrapper Bash gọi CLI xuất JSON, ghi vào tệp tạm cùng thư mục, chỉ thay `report.json` khi thành công, ghi chẩn đoán vào `report.log` và dọn tệp tạm. Với đầu vào đã cho, yêu cầu báo cáo cũ giữ nguyên byte và wrapper trả đúng mã lỗi của CLI. Giải thích vì sao chuyển hướng thẳng vào `report.json` không đáp ứng yêu cầu.
4. **Mở rộng cho CI mà không phá hợp đồng.** Thêm cờ `--fail-if-match` vào mã gốc; vẫn xuất báo cáo hợp lệ trước khi trả mã `5` nếu có mặt hàng đạt ngưỡng và cờ được bật. Lập bảng mã thoát khi bật/tắt cờ cho ba đầu vào: `[]`, `[{"sku":"B-02","quantity":8}]`, `[{"sku":"A-01","quantity":2}]`, tất cả dùng ngưỡng `3`. Chỉ rõ vị trí sửa parser và `main()`; lỗi dữ liệu hoặc lỗi ghi phải giữ mã cũ, không bị mã `5` che lấp. Cập nhật hướng dẫn người gọi về ý nghĩa của mã `5`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một lệnh phù hợp là:

```bash
python stock_report.py --input inventory.json --max-quantity 0 \
  --format csv -v > zero-stock.csv 2> zero-stock.log
rc=$?
printf 'Mã thoát: %s\n' "$rc"
```

`rc` bằng `0`; toàn bộ CSV gồm hai hàng sau, có xuống dòng cuối:

```csv
sku,quantity
C-03,0
```

Log `INFO` báo đã đọc `3`, chọn `1` mặt hàng ở tệp riêng. `A-01` không đạt ngưỡng `0`; lấy mã ngay sau CLI tránh vô tình đọc trạng thái của `printf`. Chỉ dùng tệp CSV sau khi kiểm tra mã thoát.

**Bài 2.** `stdout` rỗng, mã thoát là `4`; `stderr` chứa dòng `ERROR: Số lượng của bản ghi 1 phải là số nguyên.` rồi xuống dòng. `-q` chỉ loại thông tin dưới mức `ERROR`, không che lỗi dữ liệu. Điều kiện đúng là:

```python
if isinstance(quantity, bool) or not isinstance(quantity, int):
    raise DataError(f"Số lượng của bản ghi {index} phải là số nguyên.")
```

Trong Python, `bool` là lớp con của `int`; vì vậy chỉ kiểm tra `isinstance(quantity, int)` là chưa đủ. Đầu vào sai khác với đầu vào hợp lệ nhưng không có mặt hàng phù hợp: trả báo cáo rỗng thành công sẽ khiến người gọi tin dữ liệu đã được xác thực.

**Bài 3.** Wrapper có thể viết như sau:

```bash
#!/usr/bin/env bash
set -u

report=report.json
tmp=$(mktemp "${report}.tmp.XXXXXX") || exit 3
trap 'rm -f -- "$tmp"' EXIT

if python stock_report.py --input invalid.json --format json \
    > "$tmp" 2> report.log; then
  mv -f -- "$tmp" "$report" || exit 3
else
  rc=$?
  exit "$rc"
fi
```

CLI trả `4` vì JSON sai cú pháp; wrapper cũng trả `4`, xóa tệp tạm và không chạm nội dung báo cáo cũ. Lệnh `python stock_report.py --input invalid.json --format json > report.json` không an toàn vì shell cắt nội dung tệp trước khi CLI đọc đầu vào. Việc thay thế chỉ được thực hiện trong nhánh thành công; tệp tạm cùng thư mục tránh bước sao chép giữa hai filesystem, nhưng không tự giải quyết chạy chồng hay độ bền khi mất điện.

**Bài 4.** Thêm vào `build_parser()` trước `return parser`:

```python
parser.add_argument(
    "--fail-if-match", action="store_true",
    help="Vẫn xuất báo cáo; trả 5 nếu có mặt hàng đạt ngưỡng"
)
```

Trong `main()`, thay đoạn kết sau các nhánh bắt lỗi ghi bằng:

```python
logger.debug("Đã ghi xong báo cáo")
if args.fail_if_match and selected:
    return 5
return 0
```

Phần này chỉ chạy sau `write()` và `flush()` thành công. Vì các nhánh lỗi dữ liệu, I/O hoặc broken pipe đã trả mã trước đó, chúng không bị đổi thành “phát hiện tồn kho thấp”.

| Đầu vào ở ngưỡng `3` | Số mặt hàng trong báo cáo | Không bật cờ | Bật cờ |
| --- | --- | --- | --- |
| `[]` | `0` | `0` | `0` |
| Chỉ `B-02` có `8` | `0` | `0` | `0` |
| Chỉ `A-01` có `2` | `1` | `0` | `5` |

Giữ hành vi mặc định trả `0` khi tạo báo cáo thành công. Cần công bố rằng `5` là một kết quả kiểm tra nghiệp vụ có báo cáo hợp lệ, không phải lỗi ghi hay dữ liệu. Người gọi muốn lưu báo cáo của chế độ này phải chấp nhận cả `0` lẫn `5` cho bước công bố, rồi chuyển `5` thành trạng thái CI không đạt theo chính sách; không dùng nguyên wrapper chỉ chấp nhận `0` ở bài 3 cho mục đích đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `2>&1` có thể làm hỏng người nhận JSON dù CLI đã dùng đúng logger ghi `stderr`?
2. Tại sao nên từ chối tổ hợp `-v -q` thay vì âm thầm lấy tùy chọn xuất hiện cuối?
3. Vì sao chuyển từ `--format json` sang `--format jsonl` trong mẫu chưa làm giảm đáng kể bộ nhớ sử dụng?
4. Có `schema_version` đã đủ bảo đảm mọi thay đổi đầu ra đều tương thích chưa? Đổi `quantity` sang chuỗi có đơn vị gây vấn đề gì?
5. Nếu `main()` trả `4` nhưng entry point chỉ gọi `main()` và kết thúc bình thường, shell có chắc nhận `4` không?
6. Dùng `csv.DictWriter` đã loại bỏ mọi rủi ro khi mở CSV trong phần mềm bảng tính chưa? Vì sao mẫu vẫn giới hạn SKU?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `2>&1` nhập chẩn đoán vào cùng luồng dữ liệu trước khi truyền cho người nhận. Một dòng log nằm trước hoặc sau JSON khiến toàn luồng không còn là một tài liệu JSON; tách đúng bên trong CLI phải đi cùng chuyển hướng đúng bên ngoài.
2. Hai cờ thể hiện hai ý định trái nhau; chọn theo vị trí dễ tạo hành vi bất ngờ khi ghép script. Nhóm loại trừ trong `argparse` từ chối với mã `2`, buộc người gọi nêu rõ chính sách chẩn đoán thay vì thay đổi ngầm.
3. Đầu vào vẫn được đọc toàn bộ bằng `read()`, giải mã thành toàn bộ danh sách, lọc và sắp xếp trong bộ nhớ; JSONL cũng được nối thành một chuỗi trước khi ghi. Muốn streaming cần thay đổi luồng xử lý và cân nhắc cách bảo đảm thứ tự, không chỉ thay bộ render.
4. Chưa đủ: phiên bản chỉ là dấu hiệu để người gọi chọn cách giải mã; vẫn cần quy tắc thay đổi và kiểm tra phiên bản hỗ trợ. Đổi số nguyên thành chuỗi có đơn vị phá phép tính, so sánh và kiểm tra kiểu ở người nhận, nên không được xem như thay đổi trình bày vô hại.
5. Không. Giá trị trả về của hàm có thể bị bỏ qua và tiến trình kết thúc bình thường với `0`; dùng `raise SystemExit(main())` để truyền mã về hệ điều hành. Người gọi phải quan sát mã thoát của tiến trình, không suy đoán từ một dòng lỗi.
6. Chưa. Writer xử lý delimiter, quote và xuống dòng theo cú pháp CSV, không quyết định cách bảng tính diễn giải công thức. Mẫu giới hạn SKU bắt đầu bằng chữ/số ASCII và các ký tự được phép để không nhận các tiền tố công thức; nếu mở rộng sang văn bản tự do cần chính sách xuất dành cho bảng tính riêng và ghi rõ mọi biến đổi.

</details>

## Checklist trước khi xuất bản

- [ ] Chạy `--help` trả `0`, mô tả rõ định dạng mặc định, mức log, `stdin` và ý nghĩa `--quiet`.
- [ ] Chạy dữ liệu mẫu ở chế độ JSON trả `0`, parser đọc được toàn bộ `stdout`, `count == len(items) == 2` và `quantity` vẫn là số nguyên.
- [ ] So sánh `stdout` của cùng đầu vào khi không có cờ, có `-v`, có `-vv` và có `-q`: báo cáo không đổi; log chỉ nằm ở `stderr`, không có token hay toàn bộ dữ liệu nhạy cảm.
- [ ] Kiểm tra `--format xml`, thiếu `--input`, ngưỡng âm và `-v -q` đều trả `2`, không tạo báo cáo giả thành công.
- [ ] Kiểm tra JSON sai cú pháp, `quantity: true`, số âm và SKU trùng đều trả `4`, không có báo cáo trên `stdout`; `-q` vẫn hiện lỗi.
- [ ] Dùng `[]` và trường hợp không có mặt hàng đạt ngưỡng: JSON giữ schema với mảng rỗng, CSV có header, JSONL không có dòng; tất cả trả `0` ở mã gốc.
- [ ] Đảo thứ tự đầu vào rồi đọc lại JSON, CSV và từng dòng JSONL bằng parser tương ứng; SKU vẫn sắp xếp ổn định, CSV giữ đúng tên và thứ tự cột.
- [ ] Chạy `--input -` bằng dữ liệu chuyển hướng và đặt timeout ở chương trình gọi; CLI không gọi hỏi tương tác, không phụ thuộc môi trường terminal để chọn định dạng.
- [ ] Mô phỏng tệp không đọc được, lỗi ghi và pipe đóng sớm; tiến trình không báo thành công, broken pipe thông thường không làm lộ traceback.
- [ ] Thử job bằng đường dẫn Python và dữ liệu triển khai đã xác định; khi CLI lỗi, wrapper giữ nguyên báo cáo cũ, dọn tệp tạm và trả mã lỗi; nếu bật chế độ CI mở rộng thì đã tài liệu hóa riêng mã `5`.

## Kết luận

Một CLI dùng tốt trong tự động hóa cần có ranh giới rõ: kết quả ở `stdout`, chẩn đoán ở `stderr`, trạng thái ở mã thoát. Mức chi tiết không được làm biến dạng dữ liệu; định dạng máy đọc cần schema và quy ước ổn định; chạy nền phải không hỏi bất ngờ và phải kiểm soát được thất bại. Khi các hợp đồng này được thiết kế từ đầu, ứng dụng Python có thể phục vụ cả người vận hành lẫn pipeline mà không cần viết hai công cụ khác nhau.

## Tài liệu tham khảo

- [Python: argparse](https://docs.python.org/3/library/argparse.html)
  Tra cứu phân tích đối số, nhóm loại trừ nhau, `action="count"`, `choices`, xử lý lỗi và thông báo trợ giúp.
- [Python: logging](https://docs.python.org/3/library/logging.html)
  Tra cứu mức log, logger, cấu hình handler và `basicConfig()` để tách chẩn đoán khỏi dữ liệu báo cáo.
- [Python: json](https://docs.python.org/3/library/json.html)
  Tra cứu kiểu dữ liệu được mã hóa, `loads()`, `dumps()` và giới hạn khi nối các tài liệu JSON trên cùng luồng.
- [Python: csv](https://docs.python.org/3/library/csv.html)
  Tra cứu `DictWriter`, quy tắc quote, thứ tự trường và xử lý xuống dòng cho dữ liệu dạng bảng.
- [Python: subprocess](https://docs.python.org/3/library/subprocess.html)
  Tra cứu `run()`, danh sách đối số, thu riêng các luồng, `returncode` và timeout khi gọi CLI từ ứng dụng Python.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/)
  Tra cứu chuyển hướng, trạng thái pipeline, `pipefail`, `PIPESTATUS`, lệnh điều kiện và `trap` cho wrapper tự động hóa.
