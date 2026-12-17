# Xây dựng bộ phân tích với argparse và thông báo trợ giúp

> **Trọng tâm bài học:** Khai báo giao diện dòng lệnh bằng `argparse` để cùng một cấu hình sinh trợ giúp, chuyển kiểu và từ chối lời gọi không hợp lệ. **Nguyên tắc cốt lõi:** Kiểm tra cấu trúc và quan hệ giữa đối số trước mọi thao tác có tác dụng phụ; tách parser khỏi logic dữ liệu để kiểm thử được hợp đồng giao diện.

## Mục tiêu học tập

- Phân biệt đối số vị trí, tùy chọn nhận giá trị và cờ bật/tắt bằng các lời gọi cụ thể.
- Xây dựng parser có kiểu dữ liệu, tập lựa chọn, nhóm loại trừ và trợ giúp mô tả rõ mặc định.
- Phân loại ràng buộc để đặt đúng vào `type`, kiểm tra sau `parse_args` hoặc tầng xử lý tài nguyên.
- Thiết kế lệnh con và phân phối đến hàm xử lý mà không trộn logic nghiệp vụ vào parser.
- Kiểm chứng mã thoát, stdout, stderr và các trường hợp biên bằng kiểm thử giao diện CLI.

Một ứng dụng dòng lệnh cần làm rõ ba điều trước khi thực hiện công việc: người dùng muốn làm gì, dữ liệu đầu vào là gì và cách sửa một lời gọi không hợp lệ. `argparse` trong thư viện chuẩn Python giải quyết phần giao tiếp đó: phân tích đối số, chuyển kiểu, kiểm tra một số ràng buộc và sinh trợ giúp từ cùng một khai báo.

Trong phát triển ứng dụng Python, kỹ năng này dùng cho công cụ xử lý dữ liệu, lệnh quản trị cơ sở dữ liệu, tác vụ vận hành dịch vụ web, công cụ kiểm thử và lệnh phát hành. Một bộ phân tích tốt không chỉ giúp lệnh chạy được. Nó còn tạo ra giao diện ổn định để con người và các quy trình tự động cùng sử dụng.

Các ví dụ dưới đây dùng Python 3.10 trở lên và không cần cài thư viện bên ngoài.

## 1. Từ lời gọi lệnh đến dữ liệu có cấu trúc

Xét lời gọi:

```bash
python greet.py "An Nguyễn" --times 2
```

Shell xử lý dấu nháy trước khi chuyển đối số cho Python. Chương trình nhận một đối số tên có khoảng trắng, không phải hai từ riêng và không có dấu nháy bao quanh giá trị.

Luồng xử lý nên được tách thành các bước:

```mermaid
flowchart TD
    A["Danh sách token từ dòng lệnh"] --> B["argparse: cấu trúc, kiểu và choices"]
    B -->|Hợp lệ| C["Namespace chứa giá trị đã chuyển kiểu"]
    B -->|Sai cú pháp| E["Trợ giúp sử dụng và lỗi trên stderr; mã 2"]
    C --> D{"Quan hệ giữa đối số hợp lệ?"}
    D -->|Không| E
    D -->|Có| F["Logic ứng dụng đọc và xử lý tài nguyên"]
    F -->|Thành công| G["Kết quả trên stdout hoặc tệp; mã 0"]
    F -->|Lỗi vận hành| H["Thông báo lỗi trên stderr; mã 1"]
```

`argparse` không thay thế logic nghiệp vụ. Nó có thể kiểm tra `--times` là số nguyên, nhưng không tự biết một tài khoản có quyền phát hành ứng dụng hay cơ sở dữ liệu có đang kết nối được hay không.

Một ví dụ tối thiểu hoàn chỉnh, lưu thành `greet.py`:

```python
import argparse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="In lời chào theo tên người dùng.",
        allow_abbrev=False,
    )
    parser.add_argument("name", help="Tên người nhận lời chào")
    parser.add_argument(
        "--times", type=int, default=1, metavar="N",
        help="Số lần in lời chào",
    )
    args = parser.parse_args(argv)

    if args.times < 1:
        parser.error("--times phải lớn hơn hoặc bằng 1")

    for _ in range(args.times):
        print(f"Xin chào, {args.name}!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Khi không truyền `argv` vào `main`, `parse_args(None)` đọc các đối số của tiến trình, bỏ qua tên chương trình. Khi kiểm thử, có thể gọi `main(["An", "--times", "2"])` mà không cần thay đổi `sys.argv`.

Lệnh `python greet.py --help` đã hoạt động dù ta chưa tự viết nhánh xử lý `--help`. Mặc định, parser tạo cả `-h` và `--help`, in trợ giúp rồi kết thúc với mã `0`.

## 2. Thiết kế giao diện trước khi khai báo đối số

Trước khi thêm nhiều `add_argument`, hãy viết vài lời gọi mà người dùng sẽ sử dụng thường xuyên. Ví dụ một công cụ tóm tắt tệp CSV:

```bash
python csv_summary.py sales.csv
python csv_summary.py sales.csv --limit 100 --format json
python csv_summary.py sales.csv --delimiter ";" --output summary.json --format json
```

Hợp đồng của công cụ:

| Thành phần | Ý nghĩa | Khi không cung cấp |
| --- | --- | --- |
| `INPUT` | Đường dẫn tệp CSV cần đọc | Báo thiếu đối số |
| `--delimiter KÝ_TỰ` | Một ký tự phân cách | Dấu phẩy |
| `--encoding TÊN` | Bảng mã dùng để đọc | `utf-8-sig` |
| `--limit N` | Chỉ xử lý tối đa N bản ghi dữ liệu | Đọc đến hết tệp |
| `--format {text,json}` | Định dạng kết quả | `text` |
| `--output TỆP` | Ghi kết quả ra một tệp mới | In ra stdout |
| `--quiet` | Không in xác nhận ghi tệp thành công | Có xác nhận trên stderr |
| `--verbose` | In thêm thông tin chẩn đoán | Không in chi tiết |
| `--version` | Hiển thị phiên bản | Không áp dụng |

Các quyết định cần được giữ nhất quán:

- `INPUT` bắt buộc nên là đối số vị trí, không cần một tùy chọn `--input` bắt buộc nếu không có lý do rõ ràng.
- `--limit 0` là hợp lệ: đọc tiêu đề nhưng không xử lý bản ghi dữ liệu nào.
- Kết quả máy có thể đọc được nằm trên stdout; thông báo vận hành nằm trên stderr.
- `--quiet` không làm mất kết quả trên stdout và không che lỗi. Nó chỉ bỏ thông báo xác nhận đã ghi tệp.
- Công cụ chỉ tạo tệp kết quả mới, không âm thầm ghi đè tệp đã tồn tại.
- Nếu giới hạn số bản ghi, công cụ không tuyên bố đã kiểm tra toàn bộ phần còn lại của tệp.

Tên tùy chọn là một phần của giao diện công khai. Khi script triển khai hoặc tác vụ nền đã phụ thuộc vào `--format json`, đổi tên hoặc đổi ý nghĩa của tùy chọn có thể làm hỏng quy trình đó.

## 3. Các khối xây dựng của argparse

### Đối số vị trí và tùy chọn có tên

```python
parser.add_argument("input", metavar="INPUT", help="Tệp cần đọc")
parser.add_argument("-o", "--output", metavar="TỆP", help="Tệp kết quả")
```

`input` được xác định theo vị trí. `-o` và `--output` là hai tên cho cùng một tùy chọn, thường lưu vào `args.output`.

Với một tùy chọn như `--dry-run`, tên thuộc tính mặc định là `dry_run`. Có thể dùng `dest` để chọn tên khác, nhưng chỉ nên làm khi nó khiến mã rõ hơn. `metavar` chỉ thay nhãn trong trợ giúp, không đổi tên thuộc tính hay thực hiện kiểm tra dữ liệu.

Một tùy chọn nhận giá trị là tùy chọn về sự có mặt, không có nghĩa giá trị của nó cũng tùy ý. Với khai báo mặc định, `--output` phải đi cùng một giá trị; `--output` đứng một mình là lỗi.

### Chuyển kiểu và tập giá trị hữu hạn

```python
from pathlib import Path

parser.add_argument("input", type=Path)
parser.add_argument("--workers", type=int, default=2, metavar="N")
parser.add_argument("--format", choices=("text", "json"), default="text")
```

Sau khi phân tích, `args.workers` là số nguyên và `args.input` là `Path`. Lựa chọn như `--format yaml` bị từ chối tự động.

`type=Path` chỉ tạo đối tượng đường dẫn. Nó không đảm bảo tệp tồn tại, có quyền đọc hoặc vẫn còn ở đó khi mở. Những lỗi tài nguyên này phải được xử lý ở bước thực thi.

Không dùng `type=bool` cho cờ bật/tắt. Trong Python, `bool("false")` là `True` vì đó là chuỗi không rỗng. Cờ đơn giản nên dùng:

```python
parser.add_argument("--dry-run", action="store_true", help="Chỉ mô tả, không thay đổi dữ liệu")
```

Không có cờ thì giá trị là `False`; có cờ thì là `True`. Cờ chỉ được phân tích thành dữ liệu. Chính logic ứng dụng phải thực sự tôn trọng chế độ chạy thử.

### Giá trị lặp và nhiều giá trị trong một lần xuất hiện

Hai giao diện sau không giống nhau:

```python
parser.add_argument("--tag", action="append", default=[], help="Có thể dùng nhiều lần")
parser.add_argument("--files", nargs="+", help="Một hoặc nhiều tệp")
```

- `--tag api --tag nightly` tạo danh sách `["api", "nightly"]`.
- `--files a.csv b.csv` tạo danh sách `["a.csv", "b.csv"]`.
- `nargs="+"` yêu cầu ít nhất một giá trị; `nargs="*"` cho phép không có giá trị.

Tùy chọn nhận nhiều giá trị có thể hấp thụ những từ mà người dùng định dành cho đối số vị trí phía sau. Đừng thêm `nargs="*"` hoặc `nargs="+"` chỉ để có vẻ linh hoạt; hãy thử các cách gọi thực tế để chắc giao diện không mơ hồ.

`nargs="?"` có ý nghĩa khác: nhận tối đa một giá trị. Ví dụ:

```python
parser.add_argument(
    "--color",
    nargs="?",
    const="always",
    default="auto",
    choices=("auto", "always", "never"),
)
```

| Lời gọi | Giá trị |
| --- | --- |
| Không có `--color` | `auto` |
| `--color` không kèm giá trị | `always` |
| `--color never` | `never` |

`default` áp dụng khi tùy chọn vắng mặt; `const` áp dụng khi tùy chọn có mặt nhưng không nhận giá trị. Với giao diện có đối số vị trí kế tiếp, dạng `--color=always` thường rõ ràng hơn một tùy chọn có giá trị tùy ý.

### Nhóm trình bày và nhóm loại trừ

`add_argument_group` chỉ nhóm nội dung trong trợ giúp. Nó không tạo một `Namespace` lồng nhau và không bổ sung ràng buộc.

```python
output_group = parser.add_argument_group("Kết quả")
output_group.add_argument("--output", metavar="TỆP")
output_group.add_argument("--format", choices=("text", "json"), default="text")
```

Ngược lại, `add_mutually_exclusive_group` bổ sung ràng buộc không được dùng đồng thời:

```python
verbosity = parser.add_mutually_exclusive_group()
verbosity.add_argument("--quiet", action="store_true")
verbosity.add_argument("--verbose", action="store_true")
```

Ở đây, không chọn cờ nào vẫn hợp lệ. Chỉ dùng `required=True` trên nhóm loại trừ nếu thật sự bắt buộc người dùng chọn đúng một thành viên.

## 4. Chuyển kiểu có kiểm tra bằng ArgumentTypeError

`type=int` chặn chuỗi không phải số nguyên, nhưng vẫn chấp nhận số âm. Một hàm chuyển kiểu riêng có thể vừa chuyển đổi vừa áp dụng một ràng buộc cục bộ:

```python
def non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("cần một số nguyên") from None
    if number < 0:
        raise argparse.ArgumentTypeError("phải lớn hơn hoặc bằng 0")
    return number
```

Khai báo `type=non_negative_int` truyền chính hàm, không gọi hàm tại thời điểm xây parser. `argparse` gọi nó với giá trị người dùng nhập và kết hợp thông báo lỗi với tên đối số tương ứng.

Phân biệt ba tầng kiểm tra:

| Tầng | Ví dụ | Nơi xử lý thích hợp |
| --- | --- | --- |
| Một giá trị độc lập | Giới hạn không âm | `type`, `choices` |
| Quan hệ giữa đối số | `--start` không được lớn hơn `--end` | Sau `parse_args`, dùng `parser.error` |
| Dữ liệu và tài nguyên thực | CSV lỗi, tệp không đọc được | Logic thực thi, trả mã lỗi vận hành |

Hàm `type` nên nhanh, có tính xác định và không gây thay đổi tài nguyên. Không nên kết nối cơ sở dữ liệu, gọi API hoặc tạo tệp trong hàm chuyển kiểu. Tương tự, `argparse.FileType` có thể mở tệp ngay khi phân tích; với ứng dụng cần kiểm soát rõ thời điểm mở và đóng tệp, nhận `Path` rồi dùng `with` sau khi kiểm tra toàn bộ đối số thường dễ quản lý hơn.

## 5. Ví dụ hoàn chỉnh: công cụ tóm tắt CSV

Lưu mã sau vào `csv_summary.py`. Chương trình đọc một hàng tiêu đề, đếm các bản ghi dữ liệu hợp lệ theo số cột và xuất bản tóm tắt. Một hàng rỗng hoàn toàn do `csv.reader` trả về được bỏ qua; hàng có các trường rỗng vẫn là một bản ghi dữ liệu.

```python
import argparse
import csv
import json
import sys
from pathlib import Path


VERSION = "1.0.0"


def non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("cần một số nguyên") from None
    if number < 0:
        raise argparse.ArgumentTypeError("phải lớn hơn hoặc bằng 0")
    return number


def delimiter_char(value: str) -> str:
    if len(value) != 1 or value in "\r\n\0":
        raise argparse.ArgumentTypeError(
            "cần đúng một ký tự, không phải ký tự xuống dòng hoặc NUL"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-summary",
        description="Tóm tắt các cột và số bản ghi được xử lý trong tệp CSV.",
        epilog=(
            "Ví dụ: python csv_summary.py sales.csv "
            "--limit 100 --format json"
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument(
        "input", type=Path, metavar="INPUT",
        help="Đường dẫn tệp CSV có hàng tiêu đề",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {VERSION}",
    )

    reading = parser.add_argument_group("Đọc dữ liệu")
    reading.add_argument(
        "--delimiter", type=delimiter_char, default=",", metavar="KÝ_TỰ",
        help="Ký tự phân cách trường",
    )
    reading.add_argument(
        "--encoding", default="utf-8-sig", metavar="TÊN",
        help="Bảng mã của tệp đầu vào",
    )
    reading.add_argument(
        "--limit", type=non_negative_int, default=None, metavar="N",
        help="Số bản ghi tối đa; không đặt thì đọc đến hết tệp",
    )

    output = parser.add_argument_group("Kết quả")
    output.add_argument(
        "--format", choices=("text", "json"), default="text",
        help="Định dạng kết quả",
    )
    output.add_argument(
        "-o", "--output", type=Path, default=None, metavar="TỆP",
        help="Tạo tệp kết quả mới; không đặt thì in ra stdout",
    )

    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument(
        "--quiet", action="store_true",
        help="Không in xác nhận ghi tệp; vẫn báo lỗi",
    )
    verbosity.add_argument(
        "--verbose", action="store_true",
        help="In thêm chẩn đoán ra stderr",
    )
    return parser


def summarize_csv(
    path: Path,
    *,
    delimiter: str,
    encoding: str,
    limit: int | None,
) -> dict:
    with path.open("r", encoding=encoding, newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        header = next(reader, None)
        if not header:
            raise ValueError("tệp CSV không có hàng tiêu đề hợp lệ")

        rows = 0
        if limit != 0:
            for record_number, row in enumerate(reader, start=2):
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError(
                        f"bản ghi CSV số {record_number} có {len(row)} cột; "
                        f"tiêu đề có {len(header)} cột"
                    )
                rows += 1
                if limit is not None and rows >= limit:
                    break

    return {
        "source": str(path),
        "columns": header,
        "rows_processed": rows,
        "limit": limit,
    }


def render_summary(summary: dict, output_format: str) -> str:
    if output_format == "json":
        return json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    return (
        f"Nguồn: {summary['source']}\n"
        f"Số cột: {len(summary['columns'])}\n"
        f"Bản ghi đã xử lý: {summary['rows_processed']}\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.verbose:
            print(f"Đang đọc: {args.input}", file=sys.stderr)

        summary = summarize_csv(
            args.input,
            delimiter=args.delimiter,
            encoding=args.encoding,
            limit=args.limit,
        )
        result = render_summary(summary, args.format)

        if args.output is None:
            sys.stdout.write(result)
        else:
            # Chế độ x chỉ tạo tệp mới, không ghi đè tệp đã có.
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(result)
            if not args.quiet:
                print(f"Đã ghi: {args.output}", file=sys.stderr)

        if args.verbose:
            print(
                f"Đã xử lý {summary['rows_processed']} bản ghi dữ liệu.",
                file=sys.stderr,
            )
        return 0
    except (OSError, ValueError, LookupError, csv.Error) as exc:
        print(f"{parser.prog}: lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

### Những lựa chọn đáng chú ý trong mã

**Parser độc lập với thao tác dữ liệu.** `build_parser()` không đọc CSV. Vì thế, `--help`, `--version` và kiểm thử parser không cần có tệp đầu vào thực.

**Tên hiển thị không tạo lệnh thực thi.** `prog="csv-summary"` làm thông báo hiển thị tên đó. Nó không cài một chương trình tên `csv-summary` vào hệ thống. Trong bài này vẫn chạy qua `python csv_summary.py`; muốn có lệnh cài đặt được cần cấu hình điểm vào khi đóng gói ứng dụng.

**Không chấp nhận viết tắt ngầm.** `allow_abbrev=False` buộc người dùng viết đúng tên dài. Nếu cho phép viết tắt, một cách gọi từng hợp lệ như `--for` có thể trở nên mơ hồ sau khi bổ sung tùy chọn mới có cùng tiền tố.

**CSV được đọc qua thư viện chuẩn.** `newline=""` để bộ đọc CSV xử lý xuống dòng đúng cách. Không dùng `line.split(",")`, vì trường CSV có thể chứa dấu phân cách hoặc xuống dòng bên trong dấu nháy.

**Giới hạn áp dụng cho bản ghi, không phải dòng vật lý.** Biến `record_number` đếm các bản ghi mà bộ đọc trả về, kể cả bản ghi rỗng được bỏ qua. Một bản ghi có thể trải qua nhiều dòng trong tệp. `rows_processed` chỉ đếm những bản ghi dữ liệu được chấp nhận.

**Không giả vờ là trình xác thực CSV toàn diện.** Công cụ kiểm tra tiêu đề có tồn tại, một số lỗi cú pháp qua `strict=True` và số cột của phần dữ liệu đã đọc. Nó chưa kiểm tra tên cột trùng, kiểu dữ liệu của từng trường hay quy tắc nghiệp vụ. `--limit` có thể khiến phần sau không được đọc và do đó không được kiểm tra.

**Lỗi được chia theo trách nhiệm.** Đối số sai do parser xử lý. Các lỗi đọc, giải mã, bảng mã không biết, CSV hoặc ghi tệp được chuyển thành thông báo ngắn và mã `1`. Không bắt toàn bộ `Exception`, vì lỗi lập trình ngoài dự kiến không nên bị che như một lỗi nhập liệu bình thường.

**Không ghi đè không có nghĩa là ghi nguyên tử.** Chế độ `x` tránh thay thế tệp đã có, nhưng nếu lỗi xảy ra trong lúc ghi thì một tệp kết quả chưa đầy đủ vẫn có thể tồn tại. Công cụ phát hành hoặc xuất dữ liệu quan trọng cần thiết kế thêm cơ chế tệp tạm, hoàn tất rồi công bố kết quả và dọn dẹp khi lỗi.

### Thử với dữ liệu nhỏ

Tạo `sales.csv` bằng trình soạn thảo với nội dung:

```csv
sku,quantity
A001,3
A002,5
```

Sau đó gọi:

```bash
python csv_summary.py sales.csv
python csv_summary.py sales.csv --limit 1 --format json
python csv_summary.py sales.csv --limit 0
```

Kết quả JSON của lời gọi thứ hai:

```json
{
  "source": "sales.csv",
  "columns": [
    "sku",
    "quantity"
  ],
  "rows_processed": 1,
  "limit": 1
}
```

Lời gọi thứ nhất báo hai bản ghi đã xử lý; lời gọi thứ ba báo không bản ghi nào, nhưng vẫn đọc được hai cột từ tiêu đề.

Các lời gọi sau phải bị từ chối ở tầng phân tích đối số:

```bash
python csv_summary.py sales.csv --limit -1
python csv_summary.py sales.csv --format yaml
python csv_summary.py sales.csv --quiet --verbose
python csv_summary.py sales.csv --delimiter "::"
```

Nếu `sales.csv` không tồn tại, đó không phải lỗi cú pháp đối số. Chương trình đã phân tích được lời gọi, rồi thất bại ở bước mở tệp và trả mã `1`.

## 6. Viết thông báo trợ giúp để người dùng tự làm tiếp

Trợ giúp tốt trả lời nhanh: lệnh dùng để làm gì, đầu vào bắt buộc là gì, những tùy chọn phổ biến thay đổi điều gì và một ví dụ đúng trông ra sao.

`ArgumentParser` cung cấp các vị trí khác nhau cho những nội dung này:

| Thành phần | Nên chứa |
| --- | --- |
| `prog` | Tên lệnh dùng trong thông báo |
| `description` | Một hoặc hai câu nêu kết quả công cụ tạo ra |
| `help` của từng đối số | Ý nghĩa, đơn vị, hành vi quan trọng |
| `metavar` | Nhãn ngắn gọn như `N`, `INPUT`, `TỆP` |
| `epilog` | Ví dụ gọi lệnh hoặc ghi chú cuối |
| Nhóm đối số | Phân chia theo công việc, như đọc dữ liệu và xuất kết quả |

So sánh hai cách viết:

- Mơ hồ: `help="Giới hạn"`.
- Có thể hành động: `help="Số bản ghi tối đa; không đặt thì đọc đến hết tệp"`.

Không nên lặp lại tên tùy chọn bằng một câu không thêm thông tin. Với `--timeout`, hãy ghi đơn vị và phạm vi, chẳng hạn “Thời gian chờ kết nối tính bằng giây; phải lớn hơn 0”. Với `--output`, cần nói rõ ghi đè hay tạo mới, và mặc định kết quả đi đâu.

`ArgumentDefaultsHelpFormatter` bổ sung giá trị mặc định vào phần trợ giúp phù hợp. Nó làm người dùng thấy ngay các giá trị như dấu phẩy, `utf-8-sig` và `text`. Tuy nhiên, giá trị kỹ thuật `None` chưa đủ mô tả hành vi, nên phần `help` vẫn phải giải thích “đọc đến hết tệp” hoặc “in ra stdout”.

Nếu cần giữ xuống dòng cho một nhóm ví dụ, có thể dùng `RawDescriptionHelpFormatter` để giữ định dạng trong `description` và `epilog`. Không mặc định rằng chọn formatter này cũng tự thêm giá trị mặc định như `ArgumentDefaultsHelpFormatter`; đó là các hành vi khác nhau. Nên chọn định dạng đơn giản đáp ứng đúng nhu cầu trước khi tự kết hợp hoặc tùy biến.

Một số lưu ý thực tế:

- Để argparse tự sinh dòng `usage` khi có thể. Chuỗi `usage` tự viết rất dễ lạc hậu khi thêm tùy chọn.
- Trong chuỗi `help`, cú pháp như `%(default)s` được nội suy. Muốn hiển thị dấu phần trăm nguyên văn, dùng `%%`, ví dụ `help="Ngưỡng cảnh báo theo %%"`.
- `help=argparse.SUPPRESS` chỉ giấu tùy chọn khỏi trợ giúp, không phải biện pháp bảo mật và không ngăn người dùng gọi tùy chọn đó.
- Các câu do ứng dụng viết có thể bằng tiếng Việt, nhưng tên mục và thông báo nội bộ của argparse không tự được Việt hóa chỉ vì `description` bằng tiếng Việt.
- Cách xuống dòng và một số nhãn mặc định có thể khác theo phiên bản Python hoặc độ rộng màn hình. Hãy kiểm tra nội dung quan trọng thay vì phụ thuộc mọi khoảng trắng trong trợ giúp.

Đọc trợ giúp như một người chưa xem mã nguồn: nếu họ vẫn phải đoán đơn vị, định dạng tệp, quy tắc ghi đè hoặc ý nghĩa của cờ im lặng, giao diện chưa được mô tả đủ.

## 7. Kiểm tra quan hệ giữa các đối số

Không phải mọi ràng buộc đều phù hợp với `type` hoặc nhóm loại trừ. Ví dụ, một công cụ xử lý khoảng số có thể cho phép cả hai tùy chọn nhưng yêu cầu đầu khoảng không lớn hơn cuối khoảng:

```python
parser.add_argument("--start", type=int, default=0)
parser.add_argument("--end", type=int, required=True)
args = parser.parse_args(argv)

if args.start > args.end:
    parser.error("--start không được lớn hơn --end")
```

Đoạn mã này dùng trong hàm đã có `parser` và `argv`. `parser.error("thông báo")` in cách dùng và thông báo ra stderr, rồi phát sinh `SystemExit(2)` theo cơ chế mặc định. Không cần tự `print` thêm cùng thông báo trước đó.

Các trường hợp tương tự gồm:

- `--certificate` và `--private-key` phải có cùng nhau.
- `--pretty` chỉ có ý nghĩa khi xuất JSON.
- Chế độ `--dry-run` không được đi cùng một hành động chỉ dùng để xác nhận đã thực thi.

Hãy hoàn tất các kiểm tra này trước khi mở tệp để ghi, tạo bản ghi trong cơ sở dữ liệu hoặc gọi một API có tác dụng phụ.

## 8. Khi một công cụ có nhiều lệnh con

Một CLI có vài hành động độc lập thường dễ hiểu hơn với lệnh con:

```text
text-tool count "xin chào"
text-tool upper "xin chào"
```

Thay vì tạo nhiều cờ hành động loại trừ nhau trên một parser lớn, có thể dùng `add_subparsers`. Ví dụ sau lưu thành `text_tool.py` và chạy qua Python:

```python
import argparse


def count_words(args: argparse.Namespace) -> str:
    return str(len(args.text.split()))


def uppercase(args: argparse.Namespace) -> str:
    return args.text.upper()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="text-tool",
        description="Các thao tác văn bản đơn giản.",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(
        dest="command", required=True, title="Lệnh con",
    )

    count_parser = commands.add_parser(
        "count", help="Đếm từ theo khoảng trắng", allow_abbrev=False,
    )
    count_parser.add_argument("text", help="Văn bản cần đếm")
    count_parser.set_defaults(handler=count_words)

    upper_parser = commands.add_parser(
        "upper", help="Chuyển văn bản thành chữ hoa", allow_abbrev=False,
    )
    upper_parser.add_argument("text", help="Văn bản cần chuyển đổi")
    upper_parser.set_defaults(handler=uppercase)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(args.handler(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Thử các lớp trợ giúp:

```bash
python text_tool.py --help
python text_tool.py count --help
python text_tool.py upper --help
python text_tool.py count "xin chào"
```

Trợ giúp gốc giải thích các hành động có sẵn; trợ giúp lệnh con mô tả đầu vào của hành động đó. `required=True` yêu cầu chọn một lệnh con. `set_defaults(handler=count_words)` gắn hàm xử lý để `main` không phải chứa chuỗi `if/elif` dài theo tên lệnh.

Tùy chọn khai báo trên parser gốc thường được đặt trước tên lệnh con. Tùy chọn riêng của lệnh con đặt sau tên lệnh con. Đừng hứa rằng một cờ toàn cục có thể đặt ở mọi vị trí nếu chưa thiết kế và kiểm tra hành vi đó. Nếu tái sử dụng tùy chọn qua parser cha, cần kiểm soát xung đột `-h/--help` và giá trị mặc định, không sao chép khai báo một cách máy móc.

## 9. Dữ liệu đặc biệt, đối số lạ và phạm vi parser

### Đường dẫn có khoảng trắng hoặc bắt đầu bằng dấu gạch ngang

Đường dẫn có khoảng trắng cần được truyền thành một đối số, ví dụ:

```bash
python csv_summary.py "data/sales 2025.csv"
```

Dấu `--` kết thúc phần tùy chọn. Nó hữu ích khi đối số vị trí trông giống tên tùy chọn:

```bash
python csv_summary.py --format json -- -sales.csv
```

Sau `--`, `-sales.csv` được hiểu là giá trị `INPUT`. Các tùy chọn cần xử lý phải đứng trước dấu phân cách đó.

Với một giá trị tùy chọn có dấu gạch ngang đầu chuỗi, dạng gắn bằng dấu bằng thường tránh nhầm lẫn, chẳng hạn `--pattern=-draft` trong một công cụ có tùy chọn `--pattern`. Chỉ thêm dấu nháy quanh `"-draft"` không đảm bảo argparse thôi xem nó như một tùy chọn: dấu nháy đã được shell xử lý trước đó.

### Đối số không nhận diện được

`parse_args()` mặc định báo lỗi khi gặp đối số không biết. Đây thường là điều mong muốn để phát hiện lỗi gõ tên cờ.

`parse_known_args()` trả về cặp `(namespace, remaining)` thay vì tự từ chối toàn bộ phần chưa biết. Nó phù hợp với công cụ bọc cần chuyển một phần đối số sang chương trình khác. Không nên dùng nó chỉ để “đỡ báo lỗi”, vì `--fomrat json` có thể bị bỏ qua thay vì được phát hiện. Khi có cơ chế chuyển tiếp, cần xác định rõ phần nào do parser hiện tại sở hữu và phần nào được chuyển đi.

Khi phân tích trong mã Python, truyền một danh sách token:

```python
args = build_parser().parse_args(
    ["data/sales 2025.csv", "--format", "json"]
)
```

Không truyền nguyên chuỗi lệnh và không dùng `.split()` tùy tiện để xử lý một chuỗi có dấu nháy, vì nó không tái hiện đúng cách shell phân tách đối số. Cũng không đưa tên `python` hoặc tên script vào danh sách này.

### Parser không phải ranh giới bảo mật

Việc một đối số đã qua `choices` hoặc `type` không có nghĩa mọi cách sử dụng tiếp theo đều an toàn. Công cụ vẫn phải kiểm tra quyền, giới hạn đường dẫn phù hợp với nghiệp vụ và sử dụng thư viện cơ sở dữ liệu đúng cách. Nếu cần gọi chương trình khác, không biến các giá trị vừa phân tích thành một chuỗi lệnh shell ghép thủ công. Tránh đặt bí mật trong đối số dòng lệnh khi môi trường có thể để lộ chúng qua lịch sử shell, thông tin tiến trình hoặc nhật ký.

## 10. Kiểm thử giao diện dòng lệnh

Vì parser đã được tách khỏi xử lý CSV, có thể kiểm thử phần giao diện mà không tạo tệp dữ liệu. Lưu đoạn sau thành `test_csv_summary.py`, cùng thư mục với `csv_summary.py`:

```python
import argparse
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from csv_summary import build_parser


class ParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = build_parser()

    def test_defaults(self) -> None:
        args = self.parser.parse_args(["sales.csv"])
        self.assertIsInstance(args, argparse.Namespace)
        self.assertEqual(args.input, Path("sales.csv"))
        self.assertEqual(args.format, "text")
        self.assertEqual(args.delimiter, ",")
        self.assertIsNone(args.limit)
        self.assertIsNone(args.output)
        self.assertFalse(args.quiet)
        self.assertFalse(args.verbose)

    def test_explicit_values(self) -> None:
        args = self.parser.parse_args([
            "sales.csv", "--limit", "0", "--format", "json",
            "--delimiter", ";",
        ])
        self.assertEqual(args.limit, 0)
        self.assertEqual(args.format, "json")
        self.assertEqual(args.delimiter, ";")

    def test_invalid_calls_exit_with_two(self) -> None:
        invalid_cases = [
            [],
            ["sales.csv", "--limit", "-1"],
            ["sales.csv", "--limit", "abc"],
            ["sales.csv", "--format", "yaml"],
            ["sales.csv", "--quiet", "--verbose"],
            ["sales.csv", "--delimiter", "::"],
            ["sales.csv", "--unknown"],
            ["sales.csv", "--for", "json"],
        ]
        for argv in invalid_cases:
            with self.subTest(argv=argv):
                with redirect_stderr(io.StringIO()) as stderr:
                    with self.assertRaises(SystemExit) as caught:
                        self.parser.parse_args(argv)
                self.assertEqual(caught.exception.code, 2)
                self.assertTrue(stderr.getvalue())

    def test_help_exits_successfully(self) -> None:
        with redirect_stdout(io.StringIO()) as stdout:
            with self.assertRaises(SystemExit) as caught:
                self.parser.parse_args(["--help"])
        self.assertEqual(caught.exception.code, 0)
        help_text = stdout.getvalue()
        self.assertIn("INPUT", help_text)
        self.assertIn("--limit", help_text)
        self.assertIn("--format", help_text)
        self.assertIn("Ví dụ:", help_text)

    def test_option_terminator(self) -> None:
        args = self.parser.parse_args(["--", "-sales.csv"])
        self.assertEqual(args.input, Path("-sales.csv"))


if __name__ == "__main__":
    unittest.main()
```

Có thể chạy bộ kiểm thử bằng:

```bash
python -m unittest -v test_csv_summary
```

Các kiểm thử này xác nhận cấu trúc và quy tắc của giao diện, không xác nhận việc đọc CSV hay ghi tệp. Với kiểm thử tích hợp, cần thêm các trường hợp tệp rỗng, CSV sai số cột, bảng mã không hợp lệ, đường dẫn có khoảng trắng, thư mục không ghi được và tệp kết quả đã tồn tại. Khi kiểm tra xuất JSON, hãy phân tích stdout bằng `json.loads` thay vì chỉ so một dòng văn bản. Đồng thời xác nhận thông báo chẩn đoán không bị trộn vào JSON.

### Mã thoát và luồng xuất

Theo thiết kế mặc định của parser và quy ước trong ví dụ:

| Kết quả | Mã thoát | Đầu ra chính |
| --- | --- | --- |
| Xử lý thành công | `0` | Dữ liệu trên stdout hoặc tệp đích |
| `--help`, `--version` | `0` | Thông tin trên stdout |
| Đối số thiếu, sai kiểu, sai lựa chọn hoặc xung đột | `2` | Cách dùng và lỗi trên stderr |
| Lỗi đọc, giải mã hoặc ghi dữ liệu | `1` | Lỗi vận hành trên stderr |

`parse_args` mặc định có thể kết thúc qua `SystemExit`; đó là hành vi phù hợp với chương trình CLI. Trong kiểm thử, bắt `SystemExit` để kiểm tra mã thoát. Trong mã thư viện, đừng gọi parser sâu bên trong hàm nghiệp vụ hoặc bắt `SystemExit` rồi giả vờ rằng thao tác đã thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `--dry-run false` vẫn cho giá trị đúng khi khai báo `type=bool` | Chuỗi `"false"` không rỗng nên `bool("false")` bằng `True`; người dùng có thể hiểu nhầm chế độ thực thi | Sai: `type=bool` → Đúng: `action="store_true"`; bật bằng `--dry-run`, tắt bằng cách không truyền cờ |
| Mở tệp đầu ra trong hàm `type` rồi mới phát hiện đối số khác sai | Chuyển kiểu được thực hiện trong lúc parse; lời gọi thất bại vẫn có thể tạo hoặc làm rỗng tệp | Nhận `type=Path`, kiểm tra toàn bộ quan hệ đối số rồi mới mở tệp bằng `with`; dùng chế độ `x` nếu chỉ cho phép tạo mới |
| `--quiet --verbose` cùng được chấp nhận dù giao diện nói loại trừ | `add_argument_group` chỉ đổi cách trình bày, không tạo ràng buộc | Khai báo cả hai bằng `add_mutually_exclusive_group()`; kiểm thử lời gọi kết hợp phải thoát `2` |
| Lệnh xuất JSON chứa thêm dòng “Đang đọc” và không phân tích được | Ghi chẩn đoán bằng `print` mặc định làm bẩn stdout mà script khác đang đọc | Dùng `print(message, file=sys.stderr)` cho chẩn đoán; kiểm thử `json.loads(stdout)` với `--verbose --format json` |
| Parser chỉ nhận `data/sales` thay vì cả `data/sales 2025.csv` | Tự dùng `.split()` trên chuỗi lệnh hoặc không đặt dấu nháy khi gọi shell | Trong Python truyền `["data/sales 2025.csv", "--format", "json"]`; tại shell dùng `"data/sales 2025.csv"` |
| Gõ nhầm `--fomrat json` nhưng công cụ vẫn chạy | Dùng `parse_known_args` rồi bỏ quên phần dư khiến lỗi chính tả bị che | Với CLI không chuyển tiếp, dùng `parse_args`; nếu có chuyển tiếp, xử lý rõ danh sách `remaining`, không âm thầm bỏ đi |
| `--help` gây lỗi “không tìm thấy tệp” hoặc đòi kết nối dịch vụ | Logic đọc dữ liệu được chạy trước khi parser xử lý hành động trợ giúp | Tách `build_parser` khỏi thực thi, gọi `parse_args` trước I/O và kiểm thử `--help` khi đường dẫn dữ liệu không tồn tại |

## Bài thực hành

Mỗi bài dùng một bản sao độc lập của `csv_summary.py` trong mục 5, trừ bài 4 là công cụ riêng. Không cần hoàn thành bài trước mới giải được bài sau; khi bổ sung chức năng, giữ tên cờ và mặc định cũ, ngoại trừ thay đổi định dạng JSON đã được bài 2 nêu rõ.

### Bài 1. Ràng buộc một giá trị và nội dung tệp

Đầu vào là `sales.csv` có nội dung sau, với một hàng tiêu đề và hai bản ghi:

```csv
sku,quantity
A001,3
A002,5
```

Thêm `--expected-columns N` không bắt buộc, với N là số nguyên dương. Khi bỏ tùy chọn, giữ hành vi cũ. Yêu cầu đầu ra: N bằng `2` xử lý thành công và đếm `2` bản ghi; N bằng `3` trả mã `1`, có lỗi trên stderr và không ghi kết quả; N bằng `0` trả mã `2` ngay ở parser. `--help` phải mô tả ý nghĩa và không mở tệp. Giải thích vì sao kiểm tra N dương và kiểm tra số cột không nằm cùng một tầng.

### Bài 2. Quan hệ đối số và kiểm tra trước tác dụng phụ

Dùng bản gốc, thêm cờ `--pretty` chỉ hợp lệ khi có `--format json`. Quy ước mới: JSON không có cờ này được xuất gọn một dòng; có cờ thì thụt lề `2` khoảng trắng. Dữ liệu riêng của bài là `sales.csv` có tiêu đề `sku,quantity` và hai bản ghi `A001,3`, `A002,5`; cả hai cách xuất phải phân tích thành cùng một đối tượng JSON. Lời gọi `python csv_summary.py missing.csv --pretty --format text --output new.txt` phải thoát `2` trước khi đọc tệp hay tạo `new.txt`, kể cả khi `missing.csv` không tồn tại. Viết lời trợ giúp và chỉ ra vị trí kiểm tra quan hệ.

### Bài 3. Kiểm thử các yêu cầu mới không cần dữ liệu thật

Cho một bản parser đã bổ sung độc lập hai yêu cầu: `--expected-columns` nhận số nguyên dương với mặc định `None`, `--pretty` là cờ mặc định `False`. Hàm `validate_arguments(parser, args)` gọi `parser.error` nếu `args.pretty` đúng nhưng `args.format` khác `"json"`; hàm này không thực hiện I/O. Viết kiểm thử `unittest` cho bốn trường hợp: `--expected-columns 0` thoát `2`; giá trị `2` được chuyển thành số nguyên; `--pretty --format text` bị từ chối sau parse; `--help` thoát `0` và chứa mô tả của cả hai tùy chọn. Tất cả dùng token `missing.csv` khi cần INPUT nhưng không tạo tệp đó. Giải thích vì sao chỉ gọi `parse_args` chưa đủ kiểm thử quan hệ giữa hai cờ.

### Bài 4. Thiết kế và tổng hợp lệnh con cấu hình

Viết `config_tool.py` để có hai lời gọi `python config_tool.py config show app.json` và `python config_tool.py config validate app.json`. Tệp đầu vào mẫu là `{"port": 8000}`; cấu hình hợp lệ phải là một đối tượng JSON có `port` là số nguyên từ `1` đến `65535`, không chấp nhận boolean. `show` chỉ đọc và in JSON, không xác thực quy tắc cổng; `validate` in `Cấu hình hợp lệ` khi đạt. Cả hai không được sửa tệp. Thiếu lệnh con phải thoát `2`; tệp thiếu, JSON lỗi hoặc cổng không hợp lệ khi validate phải thoát `1`. Nêu trước các lớp trợ giúp gốc, `config` và từng hành động, sau đó xây parser và hàm xử lý. Dùng `{"port": true}` làm trường hợp biên để chứng minh không nhầm boolean với số nguyên.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1.** Thêm hàm chuyển kiểu sau cạnh `non_negative_int`, rồi thêm khai báo vào nhóm `reading` trong `build_parser`:

```python
def positive_int(value: str) -> int:
    number = non_negative_int(value)
    if number == 0:
        raise argparse.ArgumentTypeError("phải lớn hơn 0")
    return number
```

```python
reading.add_argument(
    "--expected-columns", type=positive_int, default=None, metavar="N",
    help="Số cột mong đợi; phải lớn hơn 0; bỏ qua thì không kiểm tra số cột mong đợi",
)
```

Thêm tham số từ khóa `expected_columns: int | None = None` vào chữ ký `summarize_csv`. Ngay sau nhánh từ chối thiếu tiêu đề, trước khi đọc bản ghi dữ liệu, chèn:

```python
if expected_columns is not None and len(header) != expected_columns:
    raise ValueError(
        f"tiêu đề có {len(header)} cột; mong đợi {expected_columns} cột"
    )
```

Trong `main`, truyền thêm `expected_columns=args.expected_columns` khi gọi `summarize_csv`. Giá trị `0` sai ngay khi chuyển kiểu nên parser thoát `2`; giá trị `3` là cú pháp hợp lệ nhưng không khớp nội dung tệp nên `ValueError` đi qua nhánh lỗi vận hành và trả `1`. Vì phần ghi kết quả chạy sau `summarize_csv`, lỗi này không tạo tệp đầu ra. Mặc định `None` giữ nguyên hành vi cũ; `--limit 0` vẫn đọc và kiểm tra tiêu đề.

**Bài 2.** Thêm khai báo sau vào nhóm `output` của parser:

```python
output.add_argument(
    "--pretty", action="store_true",
    help="Thụt lề JSON bằng 2 khoảng trắng; chỉ dùng với --format json",
)
```

Ngay sau `args = parser.parse_args(argv)` và trước khối `try` trong `main`, thêm:

```python
if args.pretty and args.format != "json":
    parser.error("--pretty chỉ dùng với --format json")
```

Đổi chữ ký `render_summary` thành `render_summary(summary: dict, output_format: str, pretty: bool = False) -> str`. Trong nhánh JSON, dùng:

```python
return json.dumps(
    summary, ensure_ascii=False, indent=2 if pretty else None,
) + "\n"
```

Truyền `args.pretty` làm đối số thứ ba ở chỗ gọi `render_summary`. Việc chọn thụt lề chỉ thay biểu diễn, không thay dữ liệu; có thể so hai đối tượng qua `json.loads`. Kiểm tra trước `try` bảo đảm lời gọi với `missing.csv` sai quan hệ thoát `2` từ parser chứ không rơi vào lỗi mở tệp mã `1`, và `new.txt` không được tạo.

**Bài 3.** Fixture parser cần có `--expected-columns` dùng bộ chuyển kiểu số nguyên dương và `--pretty` dùng `store_true`, với trợ giúp lần lượt chứa “Số cột mong đợi” và “Thụt lề JSON”. Hàm kiểm tra quan hệ theo hợp đồng đầu vào là:

```python
def validate_arguments(parser, args):
    if args.pretty and args.format != "json":
        parser.error("--pretty chỉ dùng với --format json")
```

Dưới đây là tệp kiểm thử độc lập, chạy với module `csv_summary` đã có fixture đó:

```python
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from csv_summary import build_parser, validate_arguments


class ExtendedParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_zero_columns(self):
        with redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as caught:
                self.parser.parse_args([
                    "missing.csv", "--expected-columns", "0",
                ])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--expected-columns", stderr.getvalue())

    def test_columns_are_converted(self):
        args = self.parser.parse_args([
            "missing.csv", "--expected-columns", "2",
        ])
        self.assertIs(type(args.expected_columns), int)
        self.assertEqual(args.expected_columns, 2)

    def test_pretty_requires_json(self):
        args = self.parser.parse_args([
            "missing.csv", "--pretty", "--format", "text",
        ])
        with redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as caught:
                validate_arguments(self.parser, args)
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--pretty", stderr.getvalue())

    def test_new_help(self):
        with redirect_stdout(io.StringIO()) as stdout:
            with self.assertRaises(SystemExit) as caught:
                self.parser.parse_args(["--help"])
        self.assertEqual(caught.exception.code, 0)
        help_text = " ".join(stdout.getvalue().split())
        self.assertIn("--expected-columns", help_text)
        self.assertIn("Số cột mong đợi", help_text)
        self.assertIn("--pretty", help_text)
        self.assertIn("Thụt lề JSON", help_text)


if __name__ == "__main__":
    unittest.main()
```

Parser xử lý từng khai báo, không tự suy ra quan hệ `pretty`/`format`; vì vậy kiểm thử thứ ba phải gọi thêm `validate_arguments`. Việc không gọi xử lý CSV giúp các kiểm thử chạy được dù `missing.csv` không tồn tại. Trong ứng dụng, `main` cũng phải gọi hàm kiểm tra quan hệ này trước mọi I/O.

**Bài 4.** Hợp đồng trợ giúp: gốc liệt kê nhóm lệnh `config`; `config --help` liệt kê `show` và `validate`; `config show --help` mô tả đọc tệp và in JSON; `config validate --help` mô tả quy tắc cổng và cam kết chỉ đọc. Mã hoàn chỉnh:

```python
import argparse
import json
import sys
from pathlib import Path


def show_config(args):
    with args.path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    print(json.dumps(data, ensure_ascii=False, indent=2))


def validate_config(args):
    with args.path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("cấu hình phải là một đối tượng JSON")
    port = data.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("port phải là số nguyên từ 1 đến 65535")
    print("Cấu hình hợp lệ")


def build_parser():
    parser = argparse.ArgumentParser(
        description="Công cụ vận hành ứng dụng: chỉ đọc cấu hình JSON.",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser(
        "config", help="Xem hoặc kiểm tra cấu hình", allow_abbrev=False,
    )
    actions = config.add_subparsers(dest="action", required=True)
    show = actions.add_parser(
        "show", help="Đọc tệp và in JSON, không sửa tệp",
        description="Đọc tệp JSON và in nội dung; không kiểm tra quy tắc cổng.",
        allow_abbrev=False,
    )
    show.add_argument("path", type=Path, metavar="TỆP", help="Tệp cấu hình JSON")
    show.set_defaults(handler=show_config)
    validate = actions.add_parser(
        "validate", help="Kiểm tra cấu hình, không sửa tệp",
        description=(
            "Chỉ đọc JSON: yêu cầu đối tượng có port là số nguyên 1..65535, "
            "không nhận boolean."
        ),
        allow_abbrev=False,
    )
    validate.add_argument("path", type=Path, metavar="TỆP", help="Tệp cấu hình JSON")
    validate.set_defaults(handler=validate_config)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.handler(args)
        return 0
    except (OSError, ValueError) as exc:
        print(f"{parser.prog}: lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

`required=True` ở cả hai tầng khiến thiếu `config` hoặc thiếu hành động đều thoát `2`. `json.JSONDecodeError` và lỗi giải mã UTF-8 thuộc nhánh `ValueError`; lỗi mở tệp thuộc `OSError`, nên được báo trên stderr với mã `1`. `show` chấp nhận `{"port": true}` vì chỉ trình bày JSON, còn `validate` từ chối bằng phép so sánh `type(port) is int`: trong Python, `isinstance(True, int)` lại trả `True`. Chỉ mở bằng chế độ `r` bảo đảm hai hành động không sửa nội dung cấu hình.

</details>

## Câu hỏi tự kiểm tra

1. `metavar="INPUT"` có đổi tên thuộc tính trong `Namespace` hoặc kiểm tra tệp tồn tại không? Vì sao?
2. `default` và `const` khác nhau thế nào khi dùng `nargs="?"` cho `--color`?
3. Tại sao một hàm `type` không nên mở tệp đầu ra hoặc gọi API có tác dụng phụ?
4. `add_argument_group` khác `add_mutually_exclusive_group` ở điều kiện chấp nhận đối số nào?
5. Điều gì xảy ra với `python csv_summary.py -- --format json`? Liệu `--format` còn được xem là tùy chọn không?
6. Tại sao `--help` trả mã `0`, đối số sai trả `2`, còn tệp không tồn tại trả `1` trong ví dụ? Các đầu ra đó đi đâu?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Không. `metavar` chỉ thay nhãn hiển thị trong trợ giúp; tên thuộc tính do tên đối số hoặc `dest` quyết định. `type=Path` cũng chỉ tạo đường dẫn, còn việc tồn tại phải được xác nhận khi mở tệp ở tầng thực thi.
2. `default="auto"` áp dụng khi không truyền `--color`; `const="always"` áp dụng khi có `--color` nhưng không có giá trị; `--color never` dùng giá trị được truyền. Tách ba trường hợp giúp tránh nhầm “vắng mặt” với “có cờ nhưng bỏ giá trị”.
3. Parser có thể chuyển kiểu một đối số rồi mới phát hiện đối số khác sai. Gây tác dụng phụ trong bước đó làm một lời gọi thất bại vẫn thay đổi tài nguyên, đồng thời khiến trợ giúp và kiểm thử phụ thuộc tài nguyên ngoài. Nhận giá trị thuần, hoàn tất kiểm tra rồi mới thực thi.
4. Nhóm trình bày chỉ gom các dòng trợ giúp, không ngăn chọn đồng thời. Nhóm loại trừ từ chối chọn nhiều thành viên; chỉ khi đặt `required=True` nó mới bắt buộc có đúng một lựa chọn.
5. Sau `--`, `--format` là dữ liệu vị trí chứ không còn là tùy chọn. Parser chỉ cần một INPUT nên nhận `--format` làm INPUT rồi báo `json` là đối số thừa, thoát `2`. Muốn đọc tệp tên `--format` và xuất JSON thì đặt tùy chọn trước dấu phân cách: `python csv_summary.py --format json -- --format`.
6. Trợ giúp là yêu cầu thông tin thành công nên mặc định đi stdout và thoát `0`; đối số sai bị parser báo cách dùng và lỗi trên stderr với `2`. Tệp thiếu là lỗi vận hành sau parse, do `main` báo stderr và trả `1`. Sự phân biệt giúp script gọi ngoài chọn cách xử lý thay vì phải đoán từ văn bản.

</details>

## Checklist trước khi xuất bản

- [ ] `--help` và `--version` thoát `0` mà không mở tệp hay kết nối dịch vụ.
- [ ] Đầu vào bắt buộc, mặc định, đơn vị và quy tắc tạo mới/ghi đè đều được mô tả trong trợ giúp.
- [ ] Giá trị không phải số, số ngoài miền và giá trị ngoài `choices` đều bị từ chối với mã `2`.
- [ ] `--limit 0` vẫn đọc tiêu đề, báo `0` bản ghi và không tuyên bố đã kiểm tra phần dữ liệu còn lại.
- [ ] Cặp `--quiet --verbose` bị từ chối; quan hệ đối số bổ sung được kiểm tra trước I/O.
- [ ] Đường dẫn có khoảng trắng và INPUT bắt đầu bằng dấu gạch ngang đều có lời gọi kiểm thử rõ ràng.
- [ ] `--verbose --format json` tạo stdout phân tích được bằng `json.loads`; chẩn đoán chỉ nằm trên stderr.
- [ ] Tệp thiếu, CSV sai số cột và bảng mã không hợp lệ trả mã `1` với thông báo ngắn trên stderr.
- [ ] Tệp đầu ra đã tồn tại không bị ghi đè; tài liệu nói rõ chế độ `x` không bảo đảm ghi nguyên tử.
- [ ] Các lớp trợ giúp lệnh con, kiểm thử `SystemExit` và việc từ chối tùy chọn lạ đều được rà soát.

## Tổng kết

Một parser tốt là bản mô tả thực thi được của giao diện: cùng một khai báo sinh dữ liệu có cấu trúc, phát hiện lỗi sớm và hướng dẫn người dùng sửa lời gọi. Giữ phần này tách khỏi cơ sở dữ liệu, API, tác vụ nền và logic phát hành giúp ứng dụng Python dễ kiểm thử, dễ đóng gói và ít gây bất ngờ hơn khi được dùng trong tự động hóa.

## Tài liệu tham khảo

- [Python — argparse](https://docs.python.org/3/library/argparse.html): Tra cứu `ArgumentParser`, `add_argument`, các formatter, nhóm đối số, lệnh con và hành vi báo lỗi mặc định; đối chiếu ghi chú phiên bản khi dùng tính năng mới hơn Python 3.10.
- [Python — argparse tutorial](https://docs.python.org/3/howto/argparse.html): Hướng dẫn chính thức về đối số vị trí, tùy chọn, chuyển kiểu và thiết kế trợ giúp qua từng ví dụ.
- [PEP 389 — argparse: New Command Line Parsing Module](https://peps.python.org/pep-0389/): Tra cứu lý do đưa `argparse` vào thư viện chuẩn và các yêu cầu thiết kế như lệnh con, thông báo lỗi và trợ giúp; dùng API hiện hành để đối chiếu chi tiết triển khai.
- [Python — csv](https://docs.python.org/3/library/csv.html): Tra cứu `csv.reader`, `newline=""`, dialect và `csv.Error` cho phần thực thi của công cụ mẫu.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra cứu `assertRaises`, `subTest` và cấu trúc bộ kiểm thử để kiểm chứng parser cùng mã thoát CLI.
