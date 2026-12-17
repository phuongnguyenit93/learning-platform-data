# Kiểm tra đối số, kiểu dữ liệu và tổ hợp tùy chọn không hợp lệ

> **Trọng tâm bài học:** Biến chuỗi đối số thành một cấu hình có kiểu, có miền giá trị và có quan hệ tùy chọn được kiểm chứng trước khi chạy nghiệp vụ. **Nguyên tắc cốt lõi:** Từ chối cấu hình sai trước mọi tác dụng phụ, phân biệt lỗi giao diện CLI với lỗi tài nguyên, và trả thông báo cùng mã thoát để người dùng lẫn chương trình gọi đều xử lý được.

## Mục tiêu học tập

- Phân biệt lỗi cú pháp, lỗi chuyển kiểu, lỗi miền giá trị, lỗi quan hệ tùy chọn và lỗi I/O.
- Khai báo bộ chuyển kiểu, `choices` và cờ boolean đúng với hợp đồng đầu vào.
- Thiết kế quy tắc loại trừ, phụ thuộc một chiều và tham số đi thành cặp mà không phụ thuộc thứ tự cờ.
- Tách kiểm tra cấu hình khỏi thao tác tạo tệp, gọi API và xử lý nghiệp vụ.
- Kiểm chứng mã thoát, standard output, standard error và các trường hợp biên bằng kiểm thử.
- Mở rộng CLI với số thập phân hữu hạn mà vẫn phân biệt được giá trị `0` với đầu vào chưa cung cấp.

Một công cụ dòng lệnh không chỉ cần chạy được với ví dụ đúng. Nó còn phải từ chối đầu vào sai đủ sớm, giải thích được nguyên nhân và không tạo tác dụng phụ khi cấu hình chưa hợp lệ. Trong phát triển ứng dụng Python, đây là ranh giới giữa giao diện terminal với phần xử lý dữ liệu, truy cập cơ sở dữ liệu, gọi API hoặc khởi động tác vụ nền.

Bài này sử dụng `argparse` trong thư viện chuẩn. Trọng tâm là thiết kế hợp đồng đầu vào: tham số nào bắt buộc, giá trị nào chấp nhận được, tùy chọn nào đi cùng nhau và lỗi nào thuộc trách nhiệm của bộ phân tích đối số.

## 1. Từ chuỗi trên terminal đến cấu hình có thể sử dụng

Xét lệnh:

```sh
python report_plan.py --format csv --limit 100 --output "bao cao.csv"
```

Shell xử lý dấu nháy trước khi Python nhận đối số. Giá trị của `--limit` ban đầu vẫn là chuỗi `"100"`; `--output` nhận một đối số có khoảng trắng, không phải hai đối số riêng. Bộ phân tích cần chuyển chuỗi thành kiểu phù hợp rồi kiểm tra ý nghĩa của chúng.

Một luồng xử lý nên có thứ tự rõ ràng:

```mermaid
flowchart TD
    A["Đối số do hệ điều hành truyền vào"] --> B["Phân tích cú pháp tùy chọn"]
    B --> C["Chuyển kiểu và kiểm tra từng giá trị"]
    B -->|Sai cú pháp| E["Báo lỗi CLI trên stderr, thoát mã 2"]
    C --> D["Kiểm tra quan hệ giữa các tùy chọn"]
    C -->|Sai kiểu hoặc miền| E
    D -->|Tổ hợp không hợp lệ| E
    D -->|Hợp lệ| F["Hoàn thiện cấu hình mặc định"]
    F --> G["Mở tài nguyên khi thực sự sử dụng"]
    G -->|Thành công| H["Thực hiện nghiệp vụ"]
    G -->|Lỗi tài nguyên| I["Báo lỗi thực thi theo quy ước ứng dụng"]
```

Đây là luồng tổng quát của CLI có thực thi nghiệp vụ. Chương trình lập kế hoạch ở mục 4 dừng sau khi hoàn thiện cấu hình rồi in JSON, không đi vào bước mở tài nguyên.

Các lớp kiểm tra không thay thế cho nhau:

| Lớp kiểm tra | Ví dụ bị từ chối | Cách xử lý phù hợp |
| --- | --- | --- |
| Cú pháp CLI | Thiếu giá trị sau `--limit`, tên tùy chọn không tồn tại | Để `argparse` báo lỗi |
| Chuyển kiểu | `--limit abc` | `type=int` hoặc hàm chuyển kiểu tùy chỉnh |
| Miền giá trị | `--limit 0`, định dạng ngoài danh sách hỗ trợ | Hàm `type` hoặc `choices` |
| Quan hệ giữa tham số | Ngày bắt đầu sau ngày kết thúc | Kiểm tra sau `parse_args()` |
| Tài nguyên và môi trường | Không mở được tệp, API từ chối kết nối | Xử lý tại thao tác I/O tương ứng |
| Nội dung nghiệp vụ | Tệp CSV thiếu cột doanh thu | Kiểm tra trong phần đọc và xử lý dữ liệu |

Không gọi API, tạo tệp báo cáo hoặc ghi cơ sở dữ liệu rồi mới kiểm tra tổ hợp tùy chọn. Một lệnh sai phải dừng trước những bước đó.

## 2. Khai báo rõ kiểu, giá trị mặc định và miền hợp lệ

### 2.1. `type` chuyển đổi giá trị, không tự hiểu nghiệp vụ

Khai báo sau chấp nhận cả số âm và số không:

```python
parser.add_argument("--limit", type=int, default=100)
```

`int` chỉ trả lời câu hỏi “chuỗi này có chuyển thành số nguyên được không?”. Nó không biết giới hạn bản ghi phải lớn hơn không. Với ràng buộc đó, viết một hàm vừa chuyển đổi vừa kiểm tra:

```python
import argparse


def positive_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("phải là số nguyên") from exc

    if value <= 0:
        raise argparse.ArgumentTypeError("phải lớn hơn 0")
    return value
```

Dùng `type=positive_int`, không gọi hàm ngay khi khai báo. Khi nhận giá trị sai, `argparse` ghép tên đối số với thông báo lỗi, in hướng dẫn sử dụng và kết thúc bằng mã lỗi dành cho đầu vào CLI.

Chỉ bắt các ngoại lệ dự kiến. Một khối `except Exception` bao quanh mọi thao tác có thể che cả lỗi lập trình, khiến người dùng bị báo “nhập sai” trong khi lỗi nằm trong ứng dụng.

### 2.2. Dùng `choices` cho tập giá trị hữu hạn

```python
parser.add_argument(
    "--format",
    choices=("json", "csv"),
    default="json",
)
```

Khai báo tập giá trị trực tiếp giúp phần trợ giúp và thông báo lỗi thống nhất. Tránh duy trì một danh sách trong `--help` nhưng lại kiểm tra bằng một danh sách khác trong mã nghiệp vụ.

`choices` được kiểm tra sau chuyển kiểu. Ví dụ `type=int, choices=(1, 2, 4)` phù hợp; `type=int, choices=("1", "2", "4")` không phù hợp vì kiểu giá trị đã thay đổi.

Nếu giao diện chỉ chấp nhận chữ thường, hãy nói rõ. Chỉ dùng `type=str.lower` khi chủ ý cho phép đầu vào không phân biệt hoa thường; không chuẩn hóa tùy tiện đường dẫn, mật khẩu hoặc giá trị có phân biệt chữ hoa và chữ thường.

### 2.3. Cờ boolean không phải chuỗi `True` hoặc `False`

Dùng hành động phù hợp:

```python
parser.add_argument("--verbose", action="store_true")
```

Không khai báo `type=bool` với mong muốn `--verbose False` trả về `False`. Trong Python, một chuỗi không rỗng như `"False"` có giá trị chân lý là `True`.

Nếu cần hai tùy chọn bật và tắt tường minh, có thể dùng hai cờ trong một nhóm loại trừ nhau:

```python
group = parser.add_mutually_exclusive_group()
group.add_argument("--cache", dest="cache", action="store_true")
group.add_argument("--no-cache", dest="cache", action="store_false")
parser.set_defaults(cache=True)
```

Trạng thái mặc định phải là quyết định có chủ ý, không phụ thuộc vào thứ tự viết các câu điều kiện phía sau.

### 2.4. Phân biệt “không truyền” và “giá trị mặc định”

Giả sử `--delimiter` chỉ có ý nghĩa với CSV. Nếu đặt mặc định là dấu phẩy ngay từ đầu, sau khi phân tích sẽ khó biết người dùng có thực sự truyền tùy chọn đó hay không.

Một cách đơn giản:

```python
parser.add_argument("--delimiter", default=None)
```

Sau đó:

1. Nếu người dùng truyền `--delimiter` nhưng chọn JSON, báo lỗi.
2. Nếu chọn CSV mà không truyền `--delimiter`, áp dụng dấu phẩy.
3. Nếu chọn JSON và không truyền, giữ trạng thái không áp dụng.

`None` là dấu hiệu “chưa cung cấp” hữu ích khi nó không đồng thời là một giá trị nghiệp vụ hợp lệ. Với tham số tùy chọn có thể nhận `0`, kiểm tra `value is not None` thay vì `if value`, vì `0` có thể là đầu vào hợp lệ nhưng có giá trị chân lý là sai.

Trong hệ thống cấu hình nhiều nguồn, còn cần lưu nguồn của giá trị: dòng lệnh, biến môi trường hay tệp cấu hình. Một giá trị bằng mặc định không chứng minh rằng người dùng chưa truyền nó.

## 3. Kiểm tra quan hệ giữa các tùy chọn

### 3.1. Loại trừ nhau

Với hai cách chọn đích xuất báo cáo:

```python
target = parser.add_mutually_exclusive_group(required=True)
target.add_argument("--output")
target.add_argument("--stdout", action="store_true")
```

Nhóm này yêu cầu đúng một lựa chọn:

- Chỉ `--output report.csv`: hợp lệ về cấu trúc.
- Chỉ `--stdout`: hợp lệ về cấu trúc.
- Cả hai: lỗi.
- Không có lựa chọn nào: lỗi.

Nếu bỏ `required=True`, nhóm chỉ yêu cầu “không đồng thời xuất hiện”, tức là cho phép không chọn gì. Đây là khác biệt giữa “tối đa một” và “đúng một”.

Nhóm loại trừ phù hợp cho các tùy chọn đơn lẻ. Nó không tự diễn đạt mọi quy tắc phức tạp như “nếu A thì phải có B và chỉ được dùng định dạng C”.

### 3.2. Phụ thuộc một chiều và đi thành cặp

Các quy tắc khác cần kiểm tra sau khi phân tích:

| Quy tắc | Biểu thức ý nghĩa |
| --- | --- |
| `--append` cần `--output` | Có append thì phải có output |
| `--delimiter` chỉ dùng với CSV | Có delimiter thì format phải là csv |
| `--start` và `--end` phải đi cùng | Cả hai cùng có hoặc cùng không có |
| Khoảng ngày hợp lệ | start không được sau end |

Đừng nhầm “A yêu cầu B” với “A và B luôn phải đi cùng”. Chế độ ghi nối cần đường dẫn đầu ra, nhưng chọn đường dẫn đầu ra không có nghĩa là bắt buộc ghi nối.

Nên phát hiện tổ hợp sai bằng thông báo chỉ thẳng mối quan hệ:

```text
--append yêu cầu --output.
--delimiter chỉ được dùng khi --format csv.
--start và --end phải được truyền cùng nhau.
```

Tránh âm thầm bỏ qua một tùy chọn. Nếu người dùng truyền `--delimiter ';'` với JSON mà chương trình vẫn chạy, họ có thể nghĩ yêu cầu của mình đã được áp dụng.

### 3.3. Không phụ thuộc thứ tự cờ

Hai lệnh có cùng tập tùy chọn nên có cùng ý nghĩa:

```sh
python report_plan.py --stdout --format csv --append
python report_plan.py --append --format csv --stdout
```

Trong ví dụ này, cả hai đều phải bị từ chối vì `--append` thiếu `--output`. Hãy phân tích đầy đủ trước rồi kiểm tra quan hệ, thay vì cập nhật trạng thái nghiệp vụ lần lượt theo từng chuỗi trong `sys.argv`.

## 4. Ví dụ hoàn chỉnh: CLI kiểm tra cấu hình xuất báo cáo

Bối cảnh cụ thể: nhóm vận hành muốn chuẩn bị báo cáo CSV cho tháng 1 năm 2025, tối đa 200 bản ghi, dùng dấu chấm phẩy và tạo mới `report.csv`. Đầu vào là lệnh `python report_plan.py --format csv --limit 200 --start 2025-01-01 --end 2025-01-31 --delimiter ';' --output report.csv`. Đầu ra của bài này là kế hoạch JSON hoàn chỉnh để lớp xuất báo cáo nhận lại, không phải dữ liệu báo cáo giả định.

Chương trình dưới đây **chỉ tạo kế hoạch dưới dạng JSON**, không đọc dữ liệu, không gọi API và không ghi tệp báo cáo. `--output`, `--append` và `--replace` mô tả cấu hình cho bước xuất báo cáo trong một ứng dụng lớn hơn. Chính kế hoạch luôn được in ra standard output để có thể kiểm tra hợp đồng CLI một cách độc lập.

Hợp đồng đầu vào:

- Định dạng là `json` hoặc `csv`, mặc định `json`.
- Số bản ghi tối đa phải là số nguyên dương.
- Ngày nhập theo dạng `YYYY-MM-DD`, phải tồn tại trong lịch.
- Hai mốc ngày cùng có hoặc cùng không có; khoảng ngày bao gồm cả hai đầu mút.
- Chọn đúng một đích: `--stdout` hoặc `--output PATH`.
- `--delimiter` chỉ dùng với CSV và phải là một ký tự được phép.
- `--append` và `--replace` loại trừ nhau, đều cần `--output`.
- Ghi nối chỉ hỗ trợ CSV trong hợp đồng của công cụ này. Đây không phải kết luận rằng mọi dạng dữ liệu JSON đều không thể ghi nối.
- Nếu không chọn append hoặc replace, kế hoạch yêu cầu tạo tệp mới; phần thực thi sau này phải từ chối ghi đè tệp đã tồn tại.

Lưu mã sau vào `report_plan.py` khi tự thực hành:

```python
import argparse
import json
import re
from datetime import date
from pathlib import Path


class UsageError(ValueError):
    """Cấu hình có kiểu hợp lệ nhưng vi phạm hợp đồng CLI."""


def positive_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("phải là số nguyên") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("phải lớn hơn 0")
    return value


def iso_date(raw: str) -> date:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw) is None:
        raise argparse.ArgumentTypeError("dùng ngày theo dạng YYYY-MM-DD")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("ngày không tồn tại trong lịch") from exc


def delimiter_char(raw: str) -> str:
    if len(raw) != 1 or raw in ("\r", "\n", "\x00"):
        raise argparse.ArgumentTypeError(
            "phải là một ký tự, không dùng CR, LF hoặc NUL"
        )
    return raw


def output_path(raw: str) -> Path:
    if not raw.strip():
        raise argparse.ArgumentTypeError("đường dẫn không được rỗng")
    return Path(raw)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Kiểm tra tùy chọn và in kế hoạch xuất báo cáo; không ghi tệp.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--format", choices=("json", "csv"), default="json",
        help="định dạng báo cáo, mặc định: json",
    )
    parser.add_argument(
        "--limit", type=positive_int, default=100,
        help="số bản ghi tối đa, mặc định: 100",
    )
    parser.add_argument("--start", type=iso_date, help="ngày bắt đầu YYYY-MM-DD")
    parser.add_argument("--end", type=iso_date, help="ngày kết thúc YYYY-MM-DD")
    parser.add_argument(
        "--delimiter", type=delimiter_char, default=None,
        help="dấu phân cách CSV; mặc định CSV dùng dấu phẩy",
    )

    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--output", type=output_path, metavar="PATH",
        help="đường dẫn báo cáo dự kiến, chưa tạo tệp",
    )
    target.add_argument(
        "--stdout", action="store_true",
        help="báo cáo dự kiến được xuất ra standard output",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--append", action="store_true", help="ghi nối CSV")
    mode.add_argument("--replace", action="store_true", help="cho phép thay tệp đích")
    return parser


def validate_options(args: argparse.Namespace) -> None:
    has_start = args.start is not None
    has_end = args.end is not None
    if has_start != has_end:
        raise UsageError("--start và --end phải được truyền cùng nhau.")
    if has_start and args.start > args.end:
        raise UsageError("--start không được sau --end.")

    if args.delimiter is not None and args.format != "csv":
        raise UsageError("--delimiter chỉ được dùng khi --format csv.")
    if args.append and args.output is None:
        raise UsageError("--append yêu cầu --output.")
    if args.replace and args.output is None:
        raise UsageError("--replace yêu cầu --output.")
    if args.append and args.format != "csv":
        raise UsageError("--append chỉ được dùng khi --format csv.")


def make_plan(args: argparse.Namespace) -> dict:
    # Chỉ gọi sau validate_options(). Không có thao tác I/O ở đây.
    delimiter = None
    if args.format == "csv":
        delimiter = args.delimiter if args.delimiter is not None else ","

    if args.stdout:
        write_mode = None
    elif args.append:
        write_mode = "append"
    elif args.replace:
        write_mode = "replace"
    else:
        write_mode = "create_new"

    return {
        "format": args.format,
        "limit": args.limit,
        "start": args.start.isoformat() if args.start is not None else None,
        "end": args.end.isoformat() if args.end is not None else None,
        "delimiter": delimiter,
        "target": "stdout" if args.stdout else "file",
        "output": str(args.output) if args.output is not None else None,
        "write_mode": write_mode,
    }


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        validate_options(args)
    except UsageError as exc:
        parser.error(str(exc))

    print(json.dumps(make_plan(args), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Thiết kế này tách ba trách nhiệm:

- `build_parser()` mô tả giao diện và cách chuyển kiểu. Đặt `type`, `choices` và nhóm loại trừ tại đây giúp phần trợ giúp cùng bộ phân tích dùng chung một hợp đồng, tránh hai danh sách quy tắc lệch nhau.
- `validate_options()` kiểm tra quan hệ mà không tạo tác dụng phụ; có thể kiểm thử riêng. Tách bước này giúp từ chối khoảng ngày đảo hoặc chế độ ghi sai trước khi bất kỳ tệp đích nào bị mở.
- `make_plan()` hoàn thiện cấu hình sau khi đã hợp lệ. Nó không cần tự đoán cách sửa lỗi của người dùng; chỉ tại đây mới áp dụng delimiter mặc định cho CSV để vẫn nhận ra một delimiter được truyền tường minh cho JSON.

Tham số `argv` của `main()` phục vụ kiểm thử: `None` để đọc đối số của tiến trình, hoặc một danh sách chuỗi để thử một trường hợp cụ thể. Danh sách truyền vào không bao gồm tên script.

### Chạy hợp lệ

Với lệnh trong bối cảnh vận hành, chương trình kết thúc mã `0` và in toàn bộ sản phẩm sau trên standard output:

```json
{
  "format": "csv",
  "limit": 200,
  "start": "2025-01-01",
  "end": "2025-01-31",
  "delimiter": ";",
  "target": "file",
  "output": "report.csv",
  "write_mode": "create_new"
}
```

Không có tệp `report.csv` nào được tạo ở bước này. Nếu tệp đã tồn tại, việc lập kế hoạch vẫn hợp lệ; lớp thực thi phải dùng chính sách tạo mới và báo lỗi tại lúc mở thay vì ghi đè. Hai mốc cùng là `2024-02-29` cũng hợp lệ, biểu diễn đúng một ngày; thay thành `2025-02-29` bị từ chối vì không tồn tại trong lịch, không có kế hoạch được in ra.

Các lệnh hợp lệ khác:

```sh
python report_plan.py --stdout
python report_plan.py --format csv --delimiter ';' --output report.csv
python report_plan.py --format csv --append --output report.csv --limit 200
python report_plan.py --stdout --start 2025-01-01 --end 2025-01-31
```

Ví dụ lệnh đầu in ra kế hoạch:

```json
{
  "format": "json",
  "limit": 100,
  "start": null,
  "end": null,
  "delimiter": null,
  "target": "stdout",
  "output": null,
  "write_mode": null
}
```

Dấu nháy quanh `';'` bảo đảm shell truyền dấu chấm phẩy như dữ liệu thay vì coi nó là ký hiệu điều khiển lệnh. Cách viết ký tự đặc biệt còn phụ thuộc shell đang sử dụng. Khi gọi từ mã Python, truyền danh sách đối số thay vì ghép một chuỗi lệnh rồi tự tách bằng khoảng trắng.

### Chạy không hợp lệ

```sh
python report_plan.py --stdout --limit 0
python report_plan.py --stdout --start 2025-02-30 --end 2025-03-01
python report_plan.py --stdout --start 2025-03-01 --end 2025-02-01
python report_plan.py --stdout --format json --delimiter ';'
python report_plan.py --stdout --append --format csv
python report_plan.py --stdout --output report.json
```

Mỗi lệnh thể hiện một lỗi khác nhau: miền số, lịch, quan hệ ngày, tùy chọn không áp dụng cho định dạng, thiếu điều kiện phụ thuộc và xung đột đích xuất. Thông báo của `argparse` có thể có bố cục khác giữa các phiên bản Python, nhưng cần chỉ ra tùy chọn hoặc quan hệ sai.

`allow_abbrev=False` giúp `--for` không vô tình được hiểu là `--format`. Điều này làm hợp đồng CLI ổn định hơn khi sau này bổ sung các tùy chọn có tiền tố giống nhau.

## 5. Đường dẫn hợp lệ về kiểu chưa chắc dùng được

`Path(raw)` tạo đối tượng biểu diễn đường dẫn; nó không chứng minh rằng tệp tồn tại, có thể đọc được hay được phép ghi. Hàm `output_path()` trong ví dụ chỉ loại chuỗi trắng/rỗng, không kiểm tra tài nguyên. Nó cũng không tự ý cắt khoảng trắng khỏi tên tệp đã được truyền vào.

Trong CLI thực sự thực thi kế hoạch:

- Mở nguồn dữ liệu và xử lý `FileNotFoundError`, `PermissionError` hoặc `OSError` tại nơi mở.
- Với chế độ tạo mới, mở tệp bằng chế độ `"x"` thay vì chỉ kiểm tra `exists()` rồi dùng `"w"`. Giữa kiểm tra và mở, tiến trình khác có thể tạo tệp.
- Chỉ cho phép thay tệp khi người dùng đã chọn chính sách tương ứng; không coi `--output` là đồng ý ghi đè.
- Nếu đọc và ghi tệp trong cùng lệnh, ngăn đầu ra trùng nguồn, kể cả các trường hợp đường dẫn tương đối hoặc liên kết trỏ cùng một tệp. Mức bảo vệ cần phù hợp với môi trường và độ nhạy của dữ liệu.
- Với dữ liệu quan trọng, cân nhắc ghi ra tệp tạm rồi thay thế đích sau khi hoàn thành, thay vì để lại tệp kết quả dở dang.

Không đặt thao tác có tác dụng phụ trong hàm `type`. Ví dụ, mở tệp đích để ghi ngay khi phân tích `--output` có thể làm thay đổi tệp trước khi chương trình phát hiện rằng `--start` và `--end` đang mâu thuẫn.

## 6. Số thực, ngày và các giá trị có bẫy

### Số thực hữu hạn

`float()` có thể chuyển được các chuỗi biểu diễn giá trị không hữu hạn. Vì vậy, với thời gian chờ hoặc tỷ lệ, chỉ kiểm tra chuyển kiểu là chưa đủ:

```python
import argparse
import math


def positive_finite_float(raw: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("phải là số thực") from exc
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("phải là số hữu hạn lớn hơn 0")
    return value
```

Với tỷ lệ, có thể cần thêm giới hạn trên, chẳng hạn không lớn hơn `1`. Với tiền, cân nhắc `Decimal` và quy định rõ số chữ số thập phân, đơn vị, làm tròn và cách xử lý giá trị không hữu hạn. Một số “đúng kiểu” vẫn có thể sai đơn vị hoặc sai miền nghiệp vụ.

### Ngày hợp lệ và ngày đúng định dạng

Chuỗi `2025-02-30` trông giống ngày nhưng không tồn tại. Chuỗi `01/02/2025` lại có thể mơ hồ giữa ngày/tháng và tháng/ngày. Trong ví dụ, kiểm tra mẫu bảo đảm đúng cách viết; `date.fromisoformat()` xác nhận tính hợp lệ của lịch.

Nếu dùng thời điểm thay vì ngày, phải quyết định múi giờ và cách diễn giải khoảng thời gian. Đừng nhận chuỗi không có múi giờ rồi âm thầm trộn với thời điểm UTC. Quy tắc “bao gồm ngày kết thúc” của báo cáo theo ngày không tự động áp dụng cho mọi khoảng timestamp.

### Cú pháp số không nhất thiết phải là chữ số thuần

`int(raw)` có các quy tắc cú pháp của Python. Nếu hợp đồng yêu cầu đúng một chuỗi chữ số ASCII, không có dấu hoặc ký tự phụ, cần kiểm tra mẫu trước khi chuyển đổi. Không cần siết chặt cú pháp nếu nghiệp vụ không yêu cầu; quan trọng là giao diện được công bố và kiểm tra nhất quán.

## 7. Thiết kế thông báo lỗi và mã thoát

Với hành vi mặc định trong ví dụ:

| Tình huống | Luồng xuất | Mã thoát |
| --- | --- | --- |
| `--help` | Standard output | `0` |
| Cấu hình hợp lệ, in kế hoạch thành công | Standard output | `0` |
| Sai cú pháp, kiểu hoặc quan hệ được đưa qua `parser.error()` | Standard error | `2` |

Đối với ứng dụng có I/O, có thể dùng mã `1` cho lỗi thực thi theo quy ước riêng đã công bố. Không gom mọi lỗi thành mã `0`, vì script gọi CLI sẽ hiểu đó là thành công.

Một thông báo tốt gồm tên vấn đề và cách sửa có thể hành động ngay:

```text
--limit: phải lớn hơn 0.
--start và --end phải được truyền cùng nhau.
--append chỉ được dùng khi --format csv.
```

Lỗi nhập liệu dự kiến không cần traceback dài. Ngược lại, không bắt toàn bộ lỗi chương trình rồi đổi thành `parser.error()`: lỗi kết nối dịch vụ hoặc lỗi thuật toán không phải là lỗi cú pháp CLI.

Không in thông báo tiến độ vào standard output khi nơi đó chứa JSON, CSV hoặc dữ liệu cho pipeline. Dùng standard error cho chẩn đoán. Nếu đầu vào có mật khẩu, token hoặc chuỗi kết nối, không lặp lại giá trị bí mật trong lỗi hoặc log; cần thận trọng cả với thông báo tự động của bộ phân tích. Ưu tiên kênh cung cấp bí mật phù hợp thay vì truyền trực tiếp trong đối số dòng lệnh.

## 8. Kiểm thử theo hợp đồng, không chỉ theo ví dụ thành công

Tách kiểm thử thành hai lớp:

1. Kiểm thử hàm chuyển kiểu và `validate_options()` bằng dữ liệu cụ thể.
2. Kiểm thử CLI qua `main(argv)` hoặc tiến trình con để xác nhận mã thoát, standard output, standard error và việc không tạo tác dụng phụ.

Ma trận tối thiểu cho chương trình mẫu:

| Đầu vào hoặc tình huống | Kết quả cần có |
| --- | --- |
| `--stdout` | Hợp lệ, áp dụng mặc định |
| `--stdout --limit 1` | Hợp lệ tại biên dưới |
| `--stdout --limit 0` | Từ chối vì miền giá trị |
| `--stdout --limit abc` | Từ chối vì không chuyển được kiểu |
| `--stdout --format xml` | Từ chối bởi `choices` |
| Không có đích xuất | Từ chối vì thiếu lựa chọn bắt buộc |
| Cả `--stdout` và `--output` | Từ chối vì xung đột |
| Chỉ có `--start` | Từ chối vì thiếu cặp ngày |
| Hai mốc ngày bằng nhau | Hợp lệ, báo cáo cho một ngày |
| Mốc bắt đầu sau kết thúc | Từ chối vì quan hệ ngày |
| `2024-02-29` và `2025-02-29` | Ngày đầu hợp lệ, ngày sau không hợp lệ |
| CSV không truyền delimiter | Áp dụng dấu phẩy |
| JSON có delimiter | Từ chối, không bỏ qua tùy chọn |
| `--append --replace` | Từ chối vì xung đột chế độ |
| `--append` với stdout | Từ chối vì thiếu đích tệp |
| `--append` với JSON và đích tệp | Từ chối vì hợp đồng định dạng |

Ví dụ kiểm thử bằng thư viện chuẩn, giả sử mô-đun `report_plan` chứa mã ở trên:

```python
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from report_plan import UsageError, build_parser, main, validate_options


class ReportPlanTests(unittest.TestCase):
    def test_zero_limit_is_cli_error(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as result:
                main(["--stdout", "--limit", "0"])
        self.assertEqual(result.exception.code, 2)
        self.assertIn("--limit", stderr.getvalue())

    def test_reversed_dates_are_semantic_error(self):
        args = build_parser().parse_args([
            "--stdout", "--start", "2025-03-01", "--end", "2025-02-01",
        ])
        with self.assertRaises(UsageError):
            validate_options(args)

    def test_valid_csv_plan_has_default_delimiter(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(["--stdout", "--format", "csv"])
        self.assertEqual(code, 0)
        plan = json.loads(stdout.getvalue())
        self.assertEqual(plan["delimiter"], ",")
        self.assertEqual(plan["target"], "stdout")


if __name__ == "__main__":
    unittest.main()
```

Không nên so khớp nguyên văn toàn bộ thông báo trợ giúp nếu mục tiêu là kiểm tra quy tắc nghiệp vụ; tên script, xuống dòng và cách trình bày có thể làm kiểm thử quá mong manh. Hãy kiểm tra mã thoát, tên tùy chọn và phần nội dung quan trọng.

Với CLI có ghi tệp hoặc gọi dịch vụ, bổ sung kiểm thử xác nhận rằng mọi cấu hình sai đều bị chặn **trước** khi mở tệp đích hoặc gửi yêu cầu. Có thể dùng thư mục tạm và đối tượng giả lập thay cho tài nguyên thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `--limit 0` vẫn được chấp nhận khi dùng `type=int` | Chuyển kiểu không kiểm tra miền nghiệp vụ, nên kế hoạch nhận giới hạn vô nghĩa. | Đổi `type=int` thành `type=positive_int`; kiểm thử cả `0`, `1` và `abc`. |
| `--verbose False` lại bật chế độ chi tiết | `bool("False")` là `True` vì chuỗi không rỗng; giao diện nhận giá trị trái với ý người dùng. | Sai: `type=bool`. Đúng: `action="store_true"`, hoặc hai cờ bật/tắt trong nhóm loại trừ. |
| JSON chạy thành công dù người dùng truyền `--delimiter ';'` | Áp dụng mặc định quá sớm hoặc bỏ qua tùy chọn không tương thích, tạo cảm giác yêu cầu đã được thực hiện. | Dùng `default=None`, từ chối delimiter tường minh với JSON rồi mới gán dấu phẩy cho CSV. |
| Min bằng `0` không được so sánh với max | Điều kiện `if args.min_amount` coi `0` là thiếu, làm lọt khoảng đảo. | Kiểm tra `is not None` cho cả hai đầu rồi mới so sánh `min > max`. |
| `--timeout nan` lọt qua kiểm tra `value <= 0` | Giá trị không hữu hạn có quy tắc so sánh khác số hữu hạn; tác vụ phía sau có thể nhận thời gian chờ không dùng được. | Kiểm tra `math.isfinite(value)` trước điều kiện miền; với `Decimal` dùng `is_finite()`. |
| Tệp đích bị xóa nội dung dù khoảng ngày sai | Mở tệp bằng chế độ ghi trong hàm `type` gây tác dụng phụ trước khi kiểm tra quan hệ. | Hàm chuyển kiểu chỉ tạo `Path`; gọi `validate_options()` trước I/O, dùng `"x"` cho chính sách tạo mới. |
| Pipeline coi đầu vào sai là thành công hoặc không đọc được JSON | Mọi nhánh trả mã `0`, hoặc thông báo tiến độ lẫn vào standard output. | Lỗi hợp đồng đi qua `parser.error()` để có mã `2` và stderr; stdout chỉ chứa sản phẩm, kiểm thử riêng cả hai luồng. |

## Bài thực hành

### Bài 1. Khai báo miền giá trị và cờ bật/tắt

Viết `build_parser()` tối giản với `--format` nhận `json` hoặc `csv` (mặc định `json`), `--limit` là số nguyên dương (mặc định `100`) và `--verbose` là cờ bật (mặc định tắt). Có thể dùng lại bộ chuyển kiểu `positive_int`, nhưng không cần đích xuất hay thao tác tệp trong bài độc lập này.

Đầu vào để đối chiếu là các danh sách `[]`, `["--format", "csv", "--limit", "1", "--verbose"]`, `["--format", "xml"]` và `["--limit", "0"]`. Đầu ra cần nộp gồm mã khai báo và bảng kết quả: ba giá trị cấu hình cho hai đầu vào hợp lệ, mã thoát cùng tên tùy chọn gây lỗi cho hai đầu vào không hợp lệ.

### Bài 2. Chặn số thực không hữu hạn

Một CLI độc lập có `--timeout`, mặc định `5.0` giây, chấp nhận số hữu hạn lớn hơn `0` và không quá `60`. Viết hàm chuyển kiểu và khai báo tham số, không dùng mạng hoặc ngủ để mô phỏng timeout.

Cho đầu vào `0.1`, `60`, `0`, `60.1`, `nan`, `inf`, `abc`. Đầu ra cần có giá trị `float` cho trường hợp hợp lệ và `ArgumentTypeError` có lý do cho từng trường hợp còn lại; khi chạy qua parser, mọi trường hợp sai phải kết thúc mã `2`. Giải thích tại sao chỉ dùng `0 < value <= 60` vẫn không thay cho yêu cầu kiểm tra tính hữu hạn một cách tường minh trong hợp đồng.

### Bài 3. Kiểm tra phụ thuộc mà không phụ thuộc thứ tự

Thiết kế CLI độc lập `archive_plan` nhận `--output PATH`, `--stdout`, `--compress` và `--level` là số nguyên trong tập `1, 6, 9`. Chọn đúng một trong output/stdout; compress cần output; level chỉ được truyền khi có compress. Nếu compress được bật mà level vắng mặt thì áp dụng mức `6`; khi không nén thì level kết quả là `None`.

Không tạo tệp. Đầu ra hợp lệ là dict có `target`, `output`, `compress`, `level`. Nộp phần parser, kiểm tra quan hệ và hoàn thiện dict, cùng kỳ vọng cho: `--stdout`; `--compress --output a.gz`; `--output a.gz --level 9`; `--stdout --compress`; `--output a.gz --compress --level 1`; và trường hợp đồng thời có output/stdout. Xác nhận rằng đổi vị trí các tùy chọn không đổi kết quả.

### Bài 4. Bổ sung khoảng giá trị và phụ thuộc

Mở rộng chương trình lập kế hoạch với hai tùy chọn:

- `--min-amount` và `--max-amount`: số tiền không âm, dùng `Decimal`.
- Cho phép không truyền cả hai, chỉ truyền một đầu hoặc truyền cả hai.
- Khi cả hai được cung cấp, giá trị nhỏ nhất không được lớn hơn giá trị lớn nhất.
- Giá trị `0` phải được xem là đã cung cấp.
- Từ chối giá trị không hữu hạn và thông báo rõ lỗi.
- Kế hoạch JSON biểu diễn số tiền bằng chuỗi thập phân, không tự chuyển sang `float`.

Trước khi viết mã, hãy bổ sung vào bảng kiểm thử các trường hợp: thiếu cả hai, min bằng `0`, min bằng max, min lớn hơn max, giá trị âm, chuỗi không phải số và giá trị không hữu hạn.

Để dữ kiện và đầu ra xác định, bài này dùng đơn vị VND, chấp nhận số chữ số thập phân bất kỳ, không tự làm tròn. Đối chiếu thêm các đầu vào: không có giới hạn; min `0`; chỉ max `10.50`; min `10.50` và max `10.50`; min `11` và max `10`; min `-1`; min `abc`; min `NaN`. Đầu ra là hai khóa `min_amount`, `max_amount` thêm vào JSON: chuỗi thập phân nếu được cung cấp, `null` nếu vắng mặt. Trường hợp sai trả mã `2` và không in kế hoạch.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Dùng đúng bộ chuyển kiểu dương thay vì chỉ `int`:

```python
def build_parser():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--format", choices=("json", "csv"), default="json")
    parser.add_argument("--limit", type=positive_int, default=100)
    parser.add_argument("--verbose", action="store_true")
    return parser
```

Đoạn này dùng `argparse` và `positive_int` đã trình bày ở mục 2. Kỳ vọng:

| Đầu vào | Kết quả |
| --- | --- |
| `[]` | `format="json", limit=100, verbose=False` |
| CSV, limit 1, verbose | `format="csv", limit=1, verbose=True` |
| `--format xml` | Thoát `2`, stderr nêu `--format` do ngoài `choices` |
| `--limit 0` | Thoát `2`, stderr nêu `--limit` do không lớn hơn 0 |

Parser thành công trả `Namespace`, không tự thoát; nếu bọc bằng `main()` theo mẫu thì trả mã `0`. Cờ `store_true` không nhận chuỗi `False`, vì trạng thái bật/tắt được quyết định bằng sự hiện diện của cờ.

**Bài 2.** Bộ chuyển kiểu phải kiểm tra cả hữu hạn và miền giới hạn:

```python
import argparse
import math


def timeout_seconds(raw):
    try:
        value = float(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout phải là số thực") from exc
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError("timeout phải hữu hạn")
    if not 0 < value <= 60:
        raise argparse.ArgumentTypeError("timeout phải lớn hơn 0 và không quá 60")
    return value


parser = argparse.ArgumentParser()
parser.add_argument("--timeout", type=timeout_seconds, default=5.0)
```

`0.1` và `60` lần lượt thành `0.1` và `60.0`; `0` và `60.1` lỗi miền; `nan` và `inf` lỗi không hữu hạn; `abc` lỗi chuyển kiểu. Hàm ném `ArgumentTypeError`, còn `parse_args()` biến lỗi đó thành stderr và mã `2`. Điều kiện ghép `0 < value <= 60` cũng loại được `nan` và `inf` trong miền cụ thể này, nhưng kiểm tra hữu hạn riêng biểu đạt đúng nguyên nhân và giữ ràng buộc khi sau này thay đổi biên trên. Không nên khẳng định mọi cách so sánh miền đều chặn được `nan`.

**Bài 3.** Có thể gói toàn bộ đường đi nhận đối số thành hàm không thao tác I/O tệp như sau:

```python
import argparse
from pathlib import Path


def archive_plan(argv):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", type=Path)
    target.add_argument("--stdout", action="store_true")
    parser.add_argument("--compress", action="store_true")
    parser.add_argument("--level", type=int, choices=(1, 6, 9), default=None)
    args = parser.parse_args(argv)
    if args.compress and args.output is None:
        parser.error("--compress yêu cầu --output")
    if args.level is not None and not args.compress:
        parser.error("--level chỉ dùng khi có --compress")
    level = args.level if args.level is not None else 6
    return {
        "target": "stdout" if args.stdout else "file",
        "output": str(args.output) if args.output is not None else None,
        "compress": args.compress,
        "level": level if args.compress else None,
    }
```

`--stdout` trả `{"target": "stdout", "output": None, "compress": False, "level": None}`. Compress với output trả target `file`, output `a.gz`, compress `True`, level `6`; thêm level `1` trả level `1`. Output với level `9` nhưng thiếu compress, stdout với compress, hoặc cả output/stdout đều thoát `2`. Hai trường hợp đầu là lỗi quan hệ; trường hợp cuối do nhóm loại trừ xử lý. Parser thu thập đầy đủ đầu vào trước khi áp quy tắc nên đổi thứ tự không đổi các kết quả trên; không có thao tác mở hay nén tệp.

**Bài 4.** Bổ sung import và hàm chuyển kiểu vào `report_plan.py`:

```python
from decimal import Decimal, InvalidOperation


def nonnegative_amount(raw: str) -> Decimal:
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("số tiền không hợp lệ") from exc
    if not value.is_finite():
        raise argparse.ArgumentTypeError("số tiền phải hữu hạn")
    if value < 0:
        raise argparse.ArgumentTypeError("số tiền không được âm")
    return value
```

Trong `build_parser()`, trước `return parser`, thêm:

```python
parser.add_argument("--min-amount", type=nonnegative_amount, default=None)
parser.add_argument("--max-amount", type=nonnegative_amount, default=None)
```

Ở cuối `validate_options()`, thêm quy tắc quan hệ:

```python
if (
    args.min_amount is not None
    and args.max_amount is not None
    and args.min_amount > args.max_amount
):
    raise UsageError("--min-amount không được lớn hơn --max-amount.")
```

Thêm hai mục vào dict trả về của `make_plan()`:

```python
"min_amount": str(args.min_amount) if args.min_amount is not None else None,
"max_amount": str(args.max_amount) if args.max_amount is not None else None,
```

Hai đoạn chèn sau cùng phải đặt trong đúng thân hàm và dict hiện có, không phải chạy độc lập. `str(Decimal)` không đi qua `float`, nên giữ giá trị thập phân và các số 0 cuối của đầu vào thông thường như `10.50`. Dạng số mũ hợp lệ có thể được biểu diễn bằng ký hiệu số mũ; đề bài không yêu cầu chuẩn hóa thành định dạng tiền hiển thị.

| Min / max được cung cấp | Hai giá trị JSON hoặc kết quả lỗi |
| --- | --- |
| Không có / không có | `null` / `null` |
| `0` / không có | `"0"` / `null` |
| Không có / `10.50` | `null` / `"10.50"` |
| `10.50` / `10.50` | `"10.50"` / `"10.50"`, khoảng bằng nhau hợp lệ |
| `11` / `10` | Lỗi quan hệ, thoát `2`, stdout rỗng |
| `-1`, `abc` hoặc `NaN` / không có | Lần lượt lỗi miền, chuyển kiểu hoặc không hữu hạn; thoát `2`, stdout rỗng |

Các ca được chạy với một đích hợp lệ, chẳng hạn thêm `--stdout`. Kiểm tra `is not None` bảo toàn min bằng `0`; kiểm tra hữu hạn trước phép so sánh tránh để `NaN` làm hỏng kiểm tra miền.

Phần chuyển kiểu nên trả về `Decimal` đã được kiểm tra miền; phần quan hệ chỉ so sánh khi cả hai giá trị không phải `None`. Dùng `is_finite()` của giá trị thập phân trước khi thực hiện so sánh miền. Trong ứng dụng thực tế, quy tắc số chữ số thập phân và đơn vị tiền cần được quyết định riêng; bài này đã chọn VND, không hạn chế số chữ số thập phân và không yêu cầu tự ý làm tròn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `type=int` không đủ để bảo đảm `--limit` là giới hạn bản ghi hợp lệ?
2. Nhóm loại trừ có `required=True` khác gì nhóm không có thuộc tính đó?
3. Tại sao đặt `--delimiter` mặc định là dấu phẩy ngay khi parse có thể gây khó cho kiểm tra tổ hợp JSON?
4. Lỗi không đủ quyền mở tệp nên đi qua `parser.error()` hay nhánh lỗi thực thi? Vì sao?
5. Điều gì xảy ra nếu kiểm tra `output.exists()` rồi mới mở `"w"` để thực hiện chính sách tạo mới?
6. Vì sao CLI xuất JSON cần kiểm thử standard output độc lập với standard error và mã thoát?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. `int` chỉ chuyển được chuỗi sang số nguyên; nó vẫn nhận `0` và số âm. Phải kiểm tra thêm miền dương theo hợp đồng, còn giới hạn trên nếu có cũng là quy tắc riêng.
2. `required=True` buộc đúng một thành viên xuất hiện, còn mặc định cho phép tối đa một, kể cả không chọn gì. Cả hai đều từ chối hai lựa chọn cùng lúc.
3. Sau parse, dấu phẩy có thể đến từ mặc định hoặc từ người dùng, nên không còn dấu hiệu đơn giản về việc tùy chọn đã được truyền. Dùng `None` làm dấu hiệu chưa cung cấp, kiểm tra quan hệ rồi mới điền mặc định; cấu hình nhiều nguồn có thể cần lưu nguồn riêng.
4. Đó là lỗi tài nguyên khi thực thi, không phải lỗi hình dạng CLI. Bắt ngoại lệ I/O phù hợp tại nơi mở và dùng mã thực thi đã công bố, ví dụ `1`, thay vì khiến người dùng sửa tùy chọn vốn hợp lệ.
5. Có khoảng đua: tiến trình khác có thể tạo tệp sau `exists()`, rồi `"w"` sẽ ghi đè nó. Mở `"x"` và xử lý `FileExistsError` thực thi chính sách tạo mới ngay tại thao tác mở.
6. Mã `0` không bảo đảm stdout là JSON hợp lệ nếu bị chèn tiến độ; dữ liệu JSON đúng cũng không bảo đảm mã thoát đúng. Kiểm tra ba thành phần riêng giúp pipeline dùng dữ liệu và nhận biết thất bại chính xác.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi tùy chọn có hợp đồng rõ về kiểu, miền, mặc định và ý nghĩa của việc không truyền.
- [ ] `--limit` chặn `0`, số âm và chuỗi không phải số; chấp nhận biên `1`.
- [ ] `choices` có cùng kiểu với kết quả chuyển đổi; giá trị ngoài tập kết thúc bằng lỗi CLI.
- [ ] Cờ boolean không dùng `type=bool` để diễn giải chuỗi bật/tắt.
- [ ] Thiếu đích xuất và hai đích cùng xuất hiện đều bị từ chối; chế độ ghi xung đột cũng bị chặn.
- [ ] Từng quy tắc phụ thuộc và tham số đi thành cặp có kiểm thử âm; đổi thứ tự cờ không đổi kết quả.
- [ ] Ngày không tồn tại, khoảng đảo và khoảng chỉ một ngày có kết quả được xác nhận.
- [ ] Số thực hoặc số thập phân bổ sung được kiểm tra hữu hạn; giá trị `0` hợp lệ không bị coi là thiếu.
- [ ] Cấu hình sai bị từ chối trước thao tác tệp, API hoặc cơ sở dữ liệu; hàm `type` không gây tác dụng phụ.
- [ ] Chính sách tạo mới dùng thao tác mở không ghi đè, còn lỗi tài nguyên được xử lý tại I/O, không giả thành lỗi cú pháp.
- [ ] Trợ giúp trả `0`, lỗi CLI trả `2`; stdout chỉ chứa sản phẩm, chẩn đoán dùng stderr và không lộ bí mật.
- [ ] Kiểm thử đối chiếu kế hoạch JSON đầy đủ cùng mặc định, không chỉ kiểm tra rằng lệnh không ném lỗi.

## Ghi nhớ

Điểm cốt lõi của bài là giữ ranh giới rõ ràng: `argparse` kiểm tra hình dạng giao diện, hàm chuyển kiểu kiểm tra từng giá trị, bộ kiểm tra cấu hình xử lý quan hệ, còn lớp nghiệp vụ kiểm tra dữ liệu và tài nguyên khi sử dụng. Khi hợp đồng này rõ, CLI có thể trở thành điểm vào đáng tin cậy cho cùng một ứng dụng Python dù phía sau là tác vụ xử lý dữ liệu, cơ sở dữ liệu hay dịch vụ web.

## Tài liệu tham khảo

- [Python — argparse](https://docs.python.org/3/library/argparse.html): Tra cứu `type`, `choices`, hành động boolean, nhóm loại trừ, `allow_abbrev`, `error()` và hành vi mã thoát mặc định.
- [Python — datetime](https://docs.python.org/3/library/datetime.html): Tra cứu `date.fromisoformat()`, kiểm tra ngày trong lịch và so sánh các đối tượng ngày; kiểm tra mẫu riêng khi hợp đồng yêu cầu đúng cách viết `YYYY-MM-DD`.
- [Python — decimal](https://docs.python.org/3/library/decimal.html): Tra cứu khởi tạo `Decimal`, `InvalidOperation` và `is_finite()` để kiểm tra số tiền mà không chuyển qua số thực nhị phân.
- [Python — unittest](https://docs.python.org/3/library/unittest.html): Tra cứu `assertRaises`, kiểm tra giá trị và tổ chức ca kiểm thử cho hàm chuyển kiểu, quy tắc quan hệ và mã thoát CLI.
