# Điểm vào ứng dụng, hàm `main` và mẫu kiểm tra `__name__`

> **Trọng tâm bài học:** Tổ chức điểm vào để cùng một ứng dụng có thể chạy từ terminal, từ lệnh đã cài hoặc được nhập để kiểm thử mà không tự khởi động ngoài ý muốn. **Nguyên tắc cốt lõi:** Giữ nghiệp vụ có thể gọi lại, đặt tác dụng phụ trong luồng khởi động rõ ràng và chỉ chuyển mã trả về của `main` thành mã thoát tại ranh giới tiến trình.

## Mục tiêu học tập

- Phân biệt giá trị `__name__` khi chạy tệp, chạy mô-đun bằng `-m` và nhập mô-đun.
- Thiết kế `main(argv)` có thể kiểm thử trực tiếp và tách khỏi hàm nghiệp vụ.
- Kết nối `__main__.py` và `[project.scripts]` vào cùng một luồng xử lý CLI.
- Kiểm chứng đầu ra `stdout`, thông báo `stderr` và mã thoát của các nhánh thành công, lỗi tệp và lỗi tham số.
- Phát hiện và sửa tác dụng phụ khi nhập, lỗi relative import và việc bỏ qua mã trả về.
- Lựa chọn ranh giới khởi động phù hợp cho CLI, ứng dụng web và chương trình bất đồng bộ.

Một ứng dụng Python thường có nhiều cách khởi động: chạy từ terminal, gọi bằng một lệnh đã cài đặt, thực thi một package bằng `python -m`, hoặc để máy chủ nhập ứng dụng web. Nếu việc khởi động bị trộn vào mã nghiệp vụ, chỉ một câu lệnh `import` cũng có thể vô tình đọc tệp, phân tích tham số, kết nối cơ sở dữ liệu hay chạy một vòng lặp không kết thúc.

Trong chương **Cấu trúc dự án** của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**, bài này giải thích cách xác định điểm vào, thiết kế hàm `main` và sử dụng `if __name__ == "__main__":`. Mục tiêu là xây dựng ứng dụng có thể chạy như một chương trình nhưng vẫn được nhập an toàn để kiểm thử, tái sử dụng và tích hợp vào dịch vụ web hoặc tác vụ nền.

## 1. Phân biệt mã định nghĩa với mã khởi động

**Điểm vào ứng dụng** là nơi môi trường thực thi bắt đầu kích hoạt hành vi của ứng dụng. Nó không nhất thiết là một tệp tên `main.py` và cũng không nhất thiết là một hàm tên `main`.

Python thực thi các câu lệnh cấp mô-đun khi nạp mô-đun. Việc định nghĩa hàm cũng là một câu lệnh, nhưng **thân hàm chỉ chạy khi hàm được gọi**.

```python
# greeting.py
print("Đang nạp mô-đun")


def greet(name: str) -> str:
    return f"Xin chào, {name}!"
```

Khi một tiến trình mới thực hiện `import greeting`, dòng `print` chạy ngay. Thân `greet` chưa chạy. Nếu thêm `greet("Lan")` ở cấp mô-đun, lời gọi đó cũng xảy ra trong lúc nhập.

Một cách phân chia hữu ích:

| Lớp trách nhiệm | Công việc phù hợp | Có nên tự chạy khi nhập? |
| --- | --- | --- |
| Khai báo | Hàm, lớp, hằng số nhẹ | Thường có thể thực hiện khi nạp mô-đun |
| Nghiệp vụ | Tính toán, kiểm tra dữ liệu, xử lý một yêu cầu | Chỉ chạy khi được gọi |
| Khởi động | Đọc đối số CLI, cấu hình logging, mở tài nguyên | Đặt trong luồng khởi động rõ ràng |
| Vận hành dài hạn | Chạy máy chủ, tiêu thụ hàng đợi, tạo tiến trình | Không tự kích hoạt chỉ vì `import` |

Không phải mọi hoạt động cấp mô-đun đều sai. Chẳng hạn, tạo hằng số hoặc lấy một logger bằng `logging.getLogger(__name__)` thường là phù hợp. Vấn đề là những hành vi có tác dụng phụ lớn, phụ thuộc môi trường, chiếm tài nguyên hoặc khiến tiến trình bị giữ lại.

## 2. `__name__` mang ý nghĩa gì?

Python cung cấp biến `__name__` trong không gian tên của mỗi mô-đun. Giá trị của nó cho biết tên mà mô-đun đang được thực thi dưới đó.

Xét tệp:

```python
# probe.py
print(f"Tên hiện tại: {__name__}")
```

Hai tình huống cơ bản:

```bash
python probe.py
# Tên hiện tại: __main__

python -c "import probe"
# Tên hiện tại: probe
```

- Khi chạy tệp như chương trình cấp cao nhất, Python đặt `__name__` của nó thành chuỗi `"__main__"`.
- Khi nhập nó như một mô-đun, Python dùng tên mô-đun tương ứng, chẳng hạn `"probe"` hoặc `"taskdesk.cli"`.
- Khi thực thi mô-đun bằng `python -m taskdesk.cli`, mã của mô-đun được thực thi trong vai trò chương trình cấp cao nhất nên `__name__` tại đó cũng là `"__main__"`.

`__name__` không đơn thuần là tên tệp không có đuôi `.py`. Mô-đun nằm trong package có thể có tên đầy đủ chứa dấu chấm, và chế độ thực thi có thể khiến giá trị này trở thành `"__main__"`.

### Mẫu kiểm tra tên

```python
# greeting.py

def greet(name: str) -> str:
    return f"Xin chào, {name}!"


if __name__ == "__main__":
    print(greet("Lan"))
```

Chạy trực tiếp sẽ in lời chào; nhập mô-đun sẽ chỉ cung cấp hàm `greet`, không tự in lời chào.

Điều kiện này là một câu lệnh `if` bình thường. Dấu gạch dưới và chuỗi so sánh phải đúng:

```python
if __name__ == "__main__":
    print("Chạy chương trình chính")
```

Nó **không ngăn toàn bộ tệp chạy khi nhập**. Nó chỉ ngăn các câu lệnh nằm trong khối `if` được thực hiện khi điều kiện sai. Một kết nối cơ sở dữ liệu đặt trước khối này vẫn được mở trong lúc nhập.

## 3. Vì sao nên có hàm `main`?

Có thể đặt toàn bộ chương trình trong khối kiểm tra tên, nhưng cách đó khiến luồng khởi động dài, khó gọi trực tiếp trong kiểm thử và dễ phụ thuộc vào biến toàn cục.

Nên để khối kiểm tra tên chỉ làm nhiệm vụ chuyển quyền điều khiển:

```python
# app.py

def main() -> int:
    print("Ứng dụng đã chạy")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Trong Python, tên `main` là **quy ước thiết kế**, không phải từ khóa. Trình thông dịch không tự tìm rồi gọi hàm này. Lời gọi `main()` trong đoạn mã trên mới là hành động khởi động.

Một hàm `main` thường phụ trách:

1. Nhận và phân tích đầu vào của chương trình.
2. Nạp hoặc kiểm tra cấu hình cần cho lần chạy đó.
3. Chuẩn bị tài nguyên và gọi lớp nghiệp vụ.
4. Hiển thị kết quả hoặc thông báo lỗi phù hợp với giao diện đang dùng.
5. Trả mã kết thúc để bên gọi biết kết quả.

Nó không nên chứa toàn bộ thuật toán xử lý. Khi nghiệp vụ tách thành các hàm riêng, cùng một thao tác có thể được dùng từ CLI, endpoint web hoặc tác vụ nền mà không phải giả lập tham số terminal.

```mermaid
flowchart TD
    A["Chạy mô-đun bằng python -m"] --> C["Guard gọi main"]
    B["Lệnh CLI đã cài đặt"] --> D["Chương trình bao nhập và gọi main"]
    C --> E["main phân tích đầu vào"]
    D --> E
    E --> F["Hàm hoặc dịch vụ nghiệp vụ"]
    F --> G["Bộ thích nghi: tệp, cơ sở dữ liệu, API"]
    G --> H{"Thao tác thành công?"}
    H -->|Có| I["main in kết quả ra stdout, trả 0"]
    H -->|Lỗi vận hành đã xử lý| J["main báo lỗi ra stderr, trả 1"]
    I --> K["Ranh giới tiến trình chuyển mã trả về thành mã thoát"]
    J --> K
```

Hướng phụ thuộc nên đi từ lớp giao diện vào nghiệp vụ. Hàm nghiệp vụ không cần gọi ngược `main` hay biết chương trình được khởi động bằng lệnh nào. Sơ đồ thể hiện nhánh đã phân tích tham số hợp lệ; nhánh trợ giúp hoặc sai cú pháp được `argparse` kết thúc riêng bằng `SystemExit`.

## 4. Mã kết thúc và `SystemExit`

Đầu ra hiển thị cho con người và mã kết thúc dành cho hệ điều hành là hai kênh khác nhau.

| Tình huống | Quy ước thường dùng |
| --- | --- |
| Hoàn thành thành công | Trả `0` |
| Lỗi vận hành mà ứng dụng đã xử lý | Trả một số nguyên khác `0` |
| Sai cú pháp tham số do `argparse` xử lý | Thường kết thúc bằng mã `2` |
| Người dùng yêu cầu trợ giúp qua `argparse` | Thường kết thúc bằng mã `0` |

Ứng dụng có thể định nghĩa nhiều mã lỗi hơn, nhưng cần ghi rõ ý nghĩa và giữ ổn định để script hoặc hệ thống triển khai sử dụng.

```python
raise SystemExit(main())
```

Dòng này gọi `main`, rồi dùng kết quả làm mã kết thúc. `sys.exit(main())` là cách viết tương đương về mục đích; nó cũng phát sinh `SystemExit`.

Cần phân biệt:

```python
# Chỉ gọi hàm, không chuyển số trả về thành mã kết thúc.
if __name__ == "__main__":
    main()
```

Nếu `main()` chỉ `return 1` mà không phát sinh ngoại lệ, đoạn trên vẫn kết thúc bình thường; số `1` đã bị bỏ qua. Đây là lỗi dễ khiến pipeline tự động báo thành công dù ứng dụng đã xử lý một thất bại.

`SystemExit` cũng có thể nhận `None` hoặc chuỗi, nhưng nên thống nhất `main` của CLI trả số nguyên. `None` được hiểu là kết thúc thành công; một chuỗi không phải cách trả “kết quả văn bản thành công”, vì nó được dùng như thông báo lỗi và dẫn đến mã thoát khác `0`.

Không dùng `exit()` hoặc `quit()` làm giao diện kết thúc của chương trình sản xuất. Hai tên này dành cho tiện ích trong môi trường tương tác và không thay thế cho thiết kế rõ ràng bằng giá trị trả về cùng `SystemExit`.

## 5. Sản phẩm mẫu: CLI thống kê danh sách công việc

Ứng dụng **Taskdesk** đọc một tệp UTF-8. Mỗi dòng không rỗng là một công việc; dòng chỉ chứa khoảng trắng được bỏ qua. Lệnh in tổng số công việc và trả `0`. Nếu không đọc được tệp hoặc giải mã UTF-8 thất bại, lệnh báo lỗi qua luồng lỗi chuẩn và trả `1`.

Ví dụ này dùng Python từ 3.10 trở lên và thư viện chuẩn. Công cụ đóng gói được khai báo riêng trong `pyproject.toml`.

### 5.1. Cấu trúc dự án

```text
taskdesk-demo/
├── pyproject.toml
├── tasks.txt
├── src/
│   └── taskdesk/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       └── service.py
└── tests/
    └── test_cli.py
```

- `service.py`: thao tác nghiệp vụ đọc và đếm công việc.
- `cli.py`: chuyển đối số terminal thành lời gọi nghiệp vụ, định dạng kết quả và mã lỗi.
- `__main__.py`: cầu nối để chạy package bằng `python -m taskdesk`.
- `__init__.py`: giữ rỗng trong ví dụ này, không gọi CLI khi nhập package.
- `pyproject.toml`: khai báo cách đóng gói và tên lệnh được cài đặt.

Không cần thêm một tệp `main.py` chỉ vì ứng dụng có hàm `main`. Tên tệp nên phản ánh vai trò; ở đây `cli.py` thể hiện rõ giao diện dòng lệnh.

### 5.2. Hàm xử lý trong `service.py`

```python
# src/taskdesk/service.py
from pathlib import Path


def count_tasks(path: Path) -> int:
    """Đếm các dòng không rỗng trong một tệp UTF-8."""
    with path.open("r", encoding="utf-8") as stream:
        return sum(1 for line in stream if line.strip())
```

Việc mở tệp chỉ xảy ra khi gọi `count_tasks`. Lệnh `import taskdesk.service` không đọc tệp. Khối `with` đảm bảo tệp được đóng cả khi quá trình đọc phát sinh lỗi.

Hàm trả một số nguyên, không `print` và không kết thúc tiến trình. Một endpoint web có thể chuyển số đó thành JSON; CLI có thể chuyển thành câu chữ. Cách biểu diễn kết quả thuộc về giao diện gọi nó.

### 5.3. Hàm `main` trong `cli.py`

```python
# src/taskdesk/cli.py
import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .service import count_tasks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskdesk",
        description="Đếm công việc trong một tệp UTF-8.",
    )
    parser.add_argument("file", type=Path, help="Đường dẫn tệp công việc")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        total = count_tasks(args.file)
    except (OSError, UnicodeError) as exc:
        print(f"Không đọc được tệp {args.file}: {exc}", file=sys.stderr)
        return 1

    print(f"Tổng số công việc: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Các lựa chọn đáng chú ý:

- `main(None)` để `argparse` tự đọc tham số từ `sys.argv[1:]`.
- `main(["tasks.txt"])` dùng danh sách truyền vào, thuận tiện cho kiểm thử.
- Danh sách `argv` truyền trực tiếp **không chứa tên chương trình**.
- Khởi tạo parser nằm trong hàm, không phân tích tham số ngay khi nhập mô-đun.
- Lỗi tệp được xử lý ở ranh giới CLI, nơi có đủ ngữ cảnh để chọn thông báo và mã thoát.
- Kết quả thành công đi vào `stdout`; thông báo lỗi đi vào `stderr`.
- Không bắt tất cả ngoại lệ rồi lặng lẽ trả `0`. Lỗi lập trình ngoài dự kiến cần còn dấu vết để điều tra.

Với thiết kế này, `main` trả số nguyên trên những nhánh hoàn thành do ứng dụng xử lý. Tuy nhiên, `argparse` có thể phát sinh `SystemExit` ngay khi gặp `--help` hoặc tham số không hợp lệ, trước khi `main` đi đến `return`. Chú thích `-> int` không có nghĩa là hàm không thể phát sinh ngoại lệ.

Không nên dùng mặc định `argv=sys.argv[1:]`: biểu thức mặc định được đánh giá khi định nghĩa hàm, không phải mỗi lần gọi. Mặc định `None` tránh chụp cứng đối số từ thời điểm nhập mô-đun.

### 5.4. Điểm vào package trong `__main__.py`

```python
# src/taskdesk/__main__.py
from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

Tệp này ngắn có chủ đích. Khi chạy `python -m taskdesk`, Python tìm và thực thi `taskdesk.__main__` trong vai trò chương trình chính. Tệp chuyển tiếp đến cùng một hàm `main`, không chép lại parser hay nghiệp vụ.

Khối kiểm tra tên còn giúp việc nhập tường minh `taskdesk.__main__` không tự chạy CLI. Với một tệp `__main__.py` chỉ dùng để chuyển tiếp, có thể gặp cách viết gọi thẳng `main`; trong bài này vẫn giữ guard để tất cả mô-đun của ví dụ có hành vi nhập nhất quán.

### 5.5. Khai báo lệnh cài đặt

```toml
# pyproject.toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "taskdesk-demo"
version = "0.1.0"
description = "CLI thống kê danh sách công việc"
requires-python = ">=3.10"

[project.scripts]
taskdesk = "taskdesk.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

`taskdesk-demo` là tên bản phân phối; `taskdesk` là tên package dùng trong `import`. Hai tên không bắt buộc giống nhau.

Dòng `taskdesk = "taskdesk.cli:main"` có nghĩa là sau khi cài đặt, công cụ cài đặt cung cấp một lệnh tên `taskdesk`, nhập `taskdesk.cli` rồi gọi đối tượng `main`. Đây không phải đường dẫn tới tệp `.py`, và không viết `main()` trong giá trị cấu hình.

Ở cách chạy này, mô-đun `taskdesk.cli` được **nhập** nên guard của nó không phải nơi kích hoạt hàm. Chính chương trình bao do công cụ cài đặt tạo ra gọi `main` và chuyển giá trị trả về thành mã kết thúc.

### 5.6. Cài và chạy trong môi trường phát triển

Các lệnh dưới đây dùng shell POSIX, thực hiện từ thư mục gốc `taskdesk-demo`:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .

printf 'Viết kiểm thử\n\nĐóng gói ứng dụng\n' > tasks.txt

python -m taskdesk tasks.txt
python -m taskdesk.cli tasks.txt
taskdesk tasks.txt
```

Mỗi cách chạy đều in:

```text
Tổng số công việc: 2
```

`pip install -e .` là cách cài editable để phát triển. Nó giúp môi trường hiện tại tìm được package trong bố cục `src` và cung cấp lệnh đã khai báo; đây không phải yêu cầu phải dùng editable khi phát hành ứng dụng.

Đường dẫn tương đối `tasks.txt` được hiểu theo **thư mục làm việc hiện tại**, không theo vị trí `cli.py`. Chuyển thư mục rồi dùng cùng đường dẫn có thể đọc tệp khác hoặc báo không tìm thấy tệp. Nếu đầu vào nằm nơi khác, truyền đường dẫn tương ứng.

### 5.7. Phân tích thiết kế và nghiệm thu đầu-cuối

Bộ tệp từ mục 5.1 đến 5.6 là sản phẩm hoàn chỉnh: tạo đúng các tệp đã liệt kê, để `__init__.py` rỗng, cài dự án vào môi trường rồi truyền tệp đầu vào cho một trong ba lệnh. Bộ kiểm thử ở mục 8 bổ sung bước xác nhận hành vi trước khi phát hành.

Bốn quyết định thiết kế quan trọng:

1. **Một nghiệp vụ, nhiều cửa vào:** `count_tasks` chỉ nhận `Path` và trả số đếm; `__main__.py` và lệnh cài đặt cùng chuyển tới `cli.main`. Vì không chép thuật toán sang từng cửa vào, đổi cách đếm chỉ cần sửa tại `service.py`.
2. **Tài nguyên mở đúng lúc:** Tệp được mở trong `count_tasks` bằng `with`, không ở cấp mô-đun. Vì vậy nhập package không cần có `tasks.txt`, còn lỗi trong quá trình đọc vẫn đóng tài nguyên và đi về ranh giới CLI.
3. **Tách dữ liệu khỏi tín hiệu lỗi:** Kết quả nằm ở `stdout`, lỗi đọc nằm ở `stderr`, còn `0` hoặc `1` được chuyển thành mã thoát. Script gọi chương trình không phải suy đoán thành công chỉ từ câu chữ được in.
4. **Truyền đầu vào thay vì chụp trạng thái toàn cục:** `main(argv=None)` dùng đối số thật khi chạy CLI, nhưng nhận danh sách riêng trong kiểm thử. Kiểm thử không cần sửa `sys.argv` hay khởi động lại tiến trình để kiểm tra nghiệp vụ điều phối.

Các nhánh chấp nhận cần phân biệt:

| Đầu vào hoặc thao tác | Đầu ra mong đợi | Mã thoát và lý do |
| --- | --- | --- |
| Tệp `tasks.txt` chứa `Viết kiểm thử\n\nĐóng gói ứng dụng\n` | `stdout`: `Tổng số công việc: 2`; `stderr` rỗng | `0`, hai dòng không rỗng |
| Tệp tồn tại nhưng rỗng hoặc chỉ chứa khoảng trắng | `stdout`: `Tổng số công việc: 0`; `stderr` rỗng | `0`, không có công việc là dữ liệu hợp lệ |
| Đường dẫn không tồn tại hoặc không được phép đọc | `stdout` rỗng; `stderr` có tiền tố `Không đọc được tệp` | `1`, `OSError` được CLI xử lý |
| Tệp chứa byte không hợp lệ với UTF-8, chẳng hạn `0xff` | `stdout` rỗng; `stderr` có cùng tiền tố báo lỗi | `1`, lỗi giải mã thuộc `UnicodeError` |
| Không truyền đối số `file` | `stderr` có hướng dẫn dùng và lỗi thiếu đối số | `2`, parser phát sinh `SystemExit` trước khi đọc tệp |
| Truyền `--help` | `stdout` có hướng dẫn dùng; không đọc tệp | `0`, nhánh trợ giúp không phải lỗi |

Phần nội dung chi tiết sau tiền tố lỗi do hệ điều hành hoặc bộ giải mã tạo ra có thể khác nhau. Kiểm thử nên kiểm tra mã, kênh đầu ra và tiền tố ổn định, không khóa cứng toàn bộ thông báo hệ thống.

## 6. Bốn đường khởi động và sự khác nhau

| Cách gọi | Mã nào được dùng làm chương trình chính? | Điểm cần nhớ |
| --- | --- | --- |
| `python app.py` | Tệp được chỉ định | Phù hợp script độc lập; không tự thiết lập ngữ cảnh package cho relative import |
| `python -m taskdesk.cli` | Mã của mô-đun `taskdesk.cli` | Có ngữ cảnh package; guard trong `cli.py` được kích hoạt |
| `python -m taskdesk` | Mã trong `taskdesk/__main__.py` | Package cần có điểm vào `__main__.py` |
| `taskdesk` sau cài đặt | Chương trình bao của lệnh đã cài | Chương trình bao nhập rồi gọi `taskdesk.cli:main` |

Riêng `python -m taskdesk.cli` không cần `taskdesk/__main__.py`; tệp đó cần cho cách gọi vào **package** là `python -m taskdesk`.

### Vì sao không chạy `python src/taskdesk/cli.py`?

`cli.py` đang dùng relative import:

```python
from .service import count_tasks
```

Khi chạy tệp bằng đường dẫn như một script độc lập, nó không được nạp dưới ngữ cảnh package mà relative import này cần. Vì thế có thể gặp lỗi `attempted relative import with no known parent package`.

Không nên chữa bằng cách tự thêm đường dẫn tùy ý vào `sys.path`. Trong ví dụ này, cách khởi động được hỗ trợ là cài package vào đúng môi trường rồi chạy `python -m taskdesk`, `python -m taskdesk.cli` hoặc `taskdesk`.

Ngay cả khi đổi sang absolute import để tránh lỗi trước mắt, chạy bằng đường dẫn tệp vẫn không đương nhiên tương đương chạy bằng `-m`. Hãy xác định một giao diện khởi động rõ ràng và ghi nó trong hướng dẫn của dự án.

## 7. Điều guard không đảm bảo

### Không làm mô-đun trở nên không có tác dụng phụ

```python
# Không nên: kết nối vẫn xảy ra khi import.
connection = open_database_connection()


def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Đây là mã minh họa vấn đề, không phải đoạn có thể chạy độc lập. Muốn kiểm soát tài nguyên, hãy mở kết nối trong vòng đời khởi động hoặc trong thao tác thực sự cần nó, rồi bảo đảm đóng đúng lúc.

### Không đảm bảo “chỉ chạy đúng một lần trên toàn hệ thống”

Guard không phải khóa phân tán. Hai tiến trình đều có thể chạy `python -m taskdesk` và đều đi vào `main`. Một máy chủ nhiều worker cũng có nhiều tiến trình riêng.

Trong cùng một trình thông dịch, việc nhập lại cùng tên mô-đun thường dùng bộ nhớ đệm `sys.modules`, nhưng không nên lấy cơ chế đó làm bảo đảm cho nghiệp vụ “thực hiện một lần”. Tiến trình mới, nạp lại mô-đun và nạp dưới tên khác đều là những tình huống khác.

### Không ngăn ai gọi `main` sau khi nhập

```python
from taskdesk.cli import main

result = main(["tasks.txt"])
```

Đây là một lời gọi bình thường. Guard chỉ quyết định lời gọi tự động nằm trong khối `if`, không hạn chế quyền gọi hàm từ nơi khác.

### Không tạo cơ chế bảo mật

Tên mô-đun không xác thực người dùng hoặc quyền truy cập. Guard cũng không biến việc nhập một thư viện không đáng tin thành an toàn.

## 8. Kiểm thử điểm vào mà không kết thúc tiến trình kiểm thử

Tách `main` khỏi `raise SystemExit` cho phép kiểm thử phần điều phối như một hàm bình thường.

```python
# tests/test_cli.py
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from taskdesk.cli import main


class MainTests(unittest.TestCase):
    def test_counts_nonempty_lines(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tasks.txt"
            path.write_text("Viết bài\n\n  \nKiểm thử\n", encoding="utf-8")
            output = io.StringIO()

            with redirect_stdout(output):
                code = main([str(path)])

        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue(), "Tổng số công việc: 2\n")

    def test_missing_file_reports_error(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.txt"
            errors = io.StringIO()

            with redirect_stderr(errors):
                code = main([str(path)])

        self.assertEqual(code, 1)
        self.assertIn("Không đọc được tệp", errors.getvalue())

    def test_missing_argument_exits_with_two(self) -> None:
        errors = io.StringIO()
        with redirect_stderr(errors):
            with self.assertRaises(SystemExit) as caught:
                main([])

        self.assertEqual(caught.exception.code, 2)

    def test_help_exits_successfully(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            with self.assertRaises(SystemExit) as caught:
                main(["--help"])

        self.assertEqual(caught.exception.code, 0)
        self.assertIn("taskdesk", output.getvalue())


if __name__ == "__main__":
    unittest.main()
```

Sau khi đã cài editable vào môi trường đang dùng:

```bash
python -m unittest discover -s tests -v
```

Những kiểm thử này phân biệt rõ hai cơ chế:

- `main` trả mã số cho các nhánh nghiệp vụ đã xử lý.
- `argparse` phát sinh `SystemExit` cho trợ giúp hoặc lỗi cú pháp; kiểm thử bắt ngoại lệ để tiến trình kiểm thử không bị kết thúc.

### Kiểm tra việc nhập và mã thoát thực tế

Kiểm thử gọi hàm chưa chứng minh chương trình bao chuyển mã thoát đúng. Có thể kiểm tra riêng trong terminal:

```bash
python -c "import taskdesk; import taskdesk.cli; print('import OK')"

python -m taskdesk tasks.txt
echo $?

python -m taskdesk
echo $?
```

Kết quả mong đợi:

1. Lệnh nhập chỉ in `import OK`, không yêu cầu đối số và không đọc tệp công việc.
2. Với `tasks.txt` hợp lệ, lệnh chạy trả `0`.
3. Thiếu đối số bắt buộc, parser in hướng dẫn sử dụng và lệnh trả `2`.

Đọc `$?` ngay sau lệnh cần kiểm tra vì lệnh chạy tiếp theo sẽ thay giá trị đó. Với kiểm thử tích hợp tự động, có thể dùng một tiến trình con và kiểm tra `returncode`, `stdout`, `stderr`; khi gọi từ Python nên dùng `sys.executable` để chọn cùng trình thông dịch với môi trường kiểm thử.

## 9. Đặt điểm vào cho web, tác vụ nền và chương trình bất đồng bộ

### 9.1. Ứng dụng WSGI hoặc ASGI

Máy chủ WSGI/ASGI thường nhập một đối tượng ứng dụng, hoặc gọi một hàm tạo ứng dụng theo cấu hình của máy chủ. Vì vậy, ứng dụng phải cung cấp đối tượng hoặc hàm tạo ở vị trí mà máy chủ có thể tìm được.

Một tham chiếu kiểu `package.web:app` thường diễn tả “nhập mô-đun `package.web`, lấy đối tượng `app`”; cú pháp khởi động cụ thể phụ thuộc máy chủ. Nó không có nghĩa là chạy mô-đun đó như `__main__`.

Hệ quả thiết kế:

- Không đặt đối tượng `app` mà máy chủ cần **chỉ** bên trong guard; khi nhập, máy chủ sẽ không thấy nó.
- Không đặt lời gọi chạy máy chủ ở cấp mô-đun, khiến thao tác nhập khởi động thêm một máy chủ ngoài ý muốn.
- Tách cấu hình ứng dụng, cấu hình tiến trình máy chủ và nghiệp vụ thành các trách nhiệm rõ ràng.
- Kết nối cơ sở dữ liệu, HTTP client dùng chung và các tài nguyên có vòng đời nên được mở, đóng theo cơ chế vòng đời phù hợp của framework.
- Khi dùng nhiều worker hoặc trình tự nạp lại mã, đừng giả định mã nạp mô-đun chỉ chạy một lần cho toàn dịch vụ.

Có thể giữ CLI quản trị và ứng dụng web trong cùng một package, nhưng mỗi giao diện có điểm vào riêng. Chẳng hạn, CLI gọi dịch vụ nghiệp vụ để xử lý một tệp; endpoint web gọi cùng dịch vụ bằng dữ liệu đã được kiểm tra từ yêu cầu HTTP.

### 9.2. Tác vụ nền và nhiều tiến trình

Một worker hàng đợi có thể nhập mô-đun chứa các hàm tác vụ. Nếu mô-đun đó gọi vòng lặp CLI ngay khi nhập, worker sẽ bị chặn trước khi có thể tiếp nhận công việc.

Với chương trình tạo tiến trình bằng cơ chế `spawn`, tiến trình con có thể cần nhập lại mô-đun chính. Mã tạo tiến trình hoặc khởi động pool cần nằm trong luồng khởi động được bảo vệ phù hợp, thay vì tự chạy ở cấp mô-đun. Guard giúp ngăn việc nhập mô-đun dẫn đến tạo thêm tiến trình ngoài ý muốn; nó không thay thế các quy tắc quản lý pool và tài nguyên.

### 9.3. `main` bất đồng bộ

Khi điểm vào thực sự là một chương trình terminal bất đồng bộ, có thể dùng một hàm đồng bộ mỏng để khởi động event loop:

```python
# async_app.py
import asyncio


async def async_main() -> int:
    await asyncio.sleep(0)
    print("Đã hoàn tất công việc bất đồng bộ")
    return 0


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    raise SystemExit(main())
```

Không gọi trực tiếp `async_main()` rồi coi giá trị trả về là mã thoát: lời gọi đó tạo đối tượng coroutine, chưa thực thi thân hàm đến hoàn tất.

`asyncio.run` phù hợp ở ranh giới chương trình đồng bộ này. Không gọi nó bên trong một event loop đang chạy trên cùng luồng, chẳng hạn trong một endpoint ASGI; lúc đó framework đã sở hữu event loop và mã cần `await` coroutine theo luồng xử lý hiện có.

## Lỗi thường gặp và cách sửa

### Phân tích đối số ngay khi nhập

```python
# Không nên
args = parser.parse_args()
```

Nếu dòng này ở cấp mô-đun, công cụ kiểm thử hoặc máy chủ nhập mô-đun có thể bị phân tích nhầm tham số của chính nó. Đưa parser và lời gọi phân tích vào `main` hoặc hàm được `main` gọi.

### Lặp lại nghiệp vụ ở nhiều điểm vào

Nếu `__main__.py`, `cli.py` và lệnh cài đặt dùng ba bản xử lý khác nhau, chúng có thể trả mã lỗi hoặc tính kết quả không nhất quán. Cho tất cả các đường chạy CLI cùng gọi một `main`, rồi để `main` gọi một lớp nghiệp vụ chung.

### Gọi `main` cả ngoài và trong guard

```python
# Không nên
main()

if __name__ == "__main__":
    main()
```

Nhập mô-đun chạy một lần, còn chạy trực tiếp lại chạy hai lần. Nếu nghiệp vụ ghi dữ liệu hay gửi yêu cầu mạng, lỗi này có thể nhân đôi tác động.

**Cách sửa:** Xóa lời gọi `main()` ngoài guard và chỉ giữ `raise SystemExit(main())` bên trong guard. Lệnh cài đặt vẫn gọi hàm qua entry point, không cần thêm lời gọi cấp mô-đun.

### Kết thúc tiến trình trong hàm nghiệp vụ

Một hàm truy vấn dữ liệu mà gọi `sys.exit(1)` sẽ rất khó tái sử dụng trong web hoặc kiểm thử: `SystemExit` có thể làm dừng luồng chạy bên gọi thay vì chỉ báo một lỗi nghiệp vụ. Hàm nghiệp vụ nên trả dữ liệu hoặc phát sinh ngoại lệ có ý nghĩa; điểm vào quyết định cách trình bày và kết thúc chương trình.

### Nhầm lẫn giữa thư mục mã nguồn và thư mục làm việc

Chạy từ IDE, terminal hoặc dịch vụ hệ thống có thể tạo các thư mục làm việc khác nhau, khiến cùng tên `tasks.txt` đọc nhầm tệp hoặc báo không tìm thấy tệp. Không dựa vào việc “máy của mình luôn đứng ở thư mục dự án” để xác định vị trí cấu hình hay tệp đầu vào. Trong ví dụ, đường dẫn tệp là tham số tường minh; hãy truyền đường dẫn tuyệt đối hoặc đường dẫn tương đối tính từ thư mục làm việc đã xác định.

### Dùng tên mô-đun chính như nơi chia sẻ trạng thái

Không nên để các mô-đun nghiệp vụ nhập `__main__` để lấy cấu hình hoặc kết nối dùng chung. Điều đó gắn chúng với cách khởi động và có thể tạo trạng thái khác nhau khi mã được chạy dưới các tên mô-đun khác nhau. Hãy truyền phụ thuộc bằng tham số hoặc đặt các khai báo dùng chung trong mô-đun chuyên trách.

## Bài thực hành

Bốn bài độc lập, tăng dần từ nhận diện luồng chạy đến xử lý biên và đổi thiết kế điểm vào. Với bài 2–4, mỗi bài bắt đầu từ bản Taskdesk nguyên gốc ở mục 5, không cần áp dụng thay đổi của bài trước; không cần cơ sở dữ liệu, dịch vụ mạng hoặc package web.

### Bài 1: Dự đoán hành vi trước khi chạy

Cho tệp:

```python
# sample.py
print("A")


def main() -> int:
    print("B")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
```

Trả lời riêng cho từng trường hợp:

1. Chạy `python sample.py`: in gì và mã thoát là bao nhiêu?
2. Một tiến trình mới chạy `python -c "import sample"`: in gì?
3. Nếu thay `raise SystemExit(main())` bằng lời gọi `main()`, trường hợp 1 thay đổi như thế nào?
4. Nếu chuyển `print("A")` vào `main`, thao tác nhập còn in gì không?

Đầu ra cần nộp là bảng bốn dòng, mỗi dòng ghi thao tác, nội dung in và mã thoát khi có yêu cầu, kèm lý do.

### Bài 2: Thêm đầu ra ngắn gọn mà không đổi nghiệp vụ

Tệp UTF-8 `tasks.txt` chứa chính xác `Viết kiểm thử\n\nĐóng gói ứng dụng\n`. Thêm cờ `--quiet` để lệnh chỉ in `2` và xuống dòng thay vì cả câu. Yêu cầu đầu ra là phần sửa `cli.py` và kiểm thử chứng minh:

- Không sửa thuật toán trong `count_tasks`.
- `main(["--quiet", "tasks.txt"])` trả `0` khi đọc thành công.
- Thiếu tệp vẫn báo lỗi qua `stderr` và trả `1`.
- Việc `import taskdesk.cli` không tự in kết quả.
- Có kiểm thử cho cả chế độ mặc định và chế độ `--quiet`.

### Bài 3: Xử lý dữ liệu biên và lỗi giải mã

Dùng Taskdesk nguyên gốc, tạo trong thư mục tạm ba trường hợp độc lập: một tệp UTF-8 rỗng, một tệp ghi bằng `write_bytes(b"\xff")` và một đường dẫn `missing.txt` chưa được tạo. Gọi `main([str(path)])` riêng cho từng trường hợp.

Viết một hoặc nhiều kiểm thử thu cả `stdout` lẫn `stderr`; nộp bảng kết quả ba trường hợp gồm mã trả về, nội dung `stdout`, điều kiện kiểm tra `stderr` và lý do. Không dùng `except Exception` để biến mọi lỗi thành thành công và không yêu cầu thông báo hệ điều hành phải giống hệt trên mọi máy.

### Bài 4: Kiểm tra và đổi tên cả hai cửa vào

Dùng Taskdesk nguyên gốc với tệp UTF-8 `tasks.txt` chứa `Viết kiểm thử\nĐóng gói\n`. Trước khi đổi tên, chạy `python -m taskdesk tasks.txt` và `taskdesk tasks.txt` trong môi trường đã cài package. Sau đó đổi tên hàm `main` thành `run_cli` trong thiết kế của bạn và liệt kê mọi nơi cần cập nhật để hai lệnh vẫn hoạt động.

Đầu ra cần nộp: bảng vị trí cần đổi, đoạn cấu hình entry point mới, lệnh cài lại, và kế hoạch xác nhận cả hai cửa vào đều in `Tổng số công việc: 2`, trả `0`, còn nhập mô-đun không tự in gì. Kiểm tra thêm `python -m taskdesk.cli tasks.txt` để guard của `cli.py` không bị bỏ quên.

Không đổi tên thật nếu bạn chưa cập nhật cấu hình và câu lệnh cài đặt tương ứng; bài này nhằm nhận diện quan hệ giữa định nghĩa hàm, tệp chuyển tiếp và entry point đóng gói.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

1. `python sample.py` in `A`, rồi `B`; mã thoát là `3`. Mã cấp mô-đun chạy trước, guard đúng nên `main` được gọi và `SystemExit` nhận số `3`.
2. Tiến trình mới nhập `sample` chỉ in `A`, vì thân hàm chưa được gọi và điều kiện guard sai. Nếu không có lỗi khác, lệnh nhập kết thúc thành công.
3. Chỉ gọi `main()` vẫn in `A`, rồi `B`, nhưng kết thúc bình thường với mã `0` nếu không có lỗi khác; số trả về `3` bị bỏ qua thay vì chuyển cho hệ điều hành.
4. Chuyển `print("A")` vào `main` khiến nhập mô-đun không in gì, vì các câu lệnh in đều nằm trong hàm chưa được gọi.

### Đáp án bài 2

Thêm dòng sau vào `build_parser` trước `return parser`:

```python
parser.add_argument("--quiet", action="store_true", help="Chỉ in số công việc")
```

Thay dòng in kết quả thành công trong `main`, không đổi `try`/`except` hoặc `count_tasks`:

```python
print(total if args.quiet else f"Tổng số công việc: {total}")
return 0
```

`--quiet` chỉ là lựa chọn trình bày; nó không thay thuật toán đếm và không tắt thông báo lỗi. Có thể thêm hai phương thức sau vào lớp `MainTests` ở mục 8, dùng các import đã có:

```python
def test_default_and_quiet_output(self) -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "tasks.txt"
        path.write_text("Viết kiểm thử\n\nĐóng gói ứng dụng\n", encoding="utf-8")
        cases = [
            ([str(path)], "Tổng số công việc: 2\n"),
            (["--quiet", str(path)], "2\n"),
        ]
        for argv, expected in cases:
            with self.subTest(argv=argv):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors):
                    code = main(argv)
                self.assertEqual(code, 0)
                self.assertEqual(output.getvalue(), expected)
                self.assertEqual(errors.getvalue(), "")


def test_quiet_keeps_error_channel(self) -> None:
    with TemporaryDirectory() as directory:
        missing = Path(directory) / "missing.txt"
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = main(["--quiet", str(missing)])
    self.assertEqual(code, 1)
    self.assertEqual(output.getvalue(), "")
    self.assertIn("Không đọc được tệp", errors.getvalue())
```

Chạy `python -c "import taskdesk.cli"` trong môi trường đã cài: không được có nội dung trên hai luồng đầu ra và phải kết thúc thành công. Parser chỉ được tạo và sử dụng khi gọi `main`, nên việc nhập không cần tệp đầu vào.

### Đáp án bài 3

| Trường hợp | Mã trả về | `stdout` | Điều kiện với `stderr` và giải thích |
| --- | --- | --- | --- |
| Tệp rỗng | `0` | `Tổng số công việc: 0\n` | Rỗng; đếm không có dòng vẫn là thành công |
| Byte `0xff` | `1` | Rỗng | Chứa `Không đọc được tệp`; `UnicodeDecodeError` thuộc nhóm `UnicodeError` đã bắt |
| Đường dẫn chưa tạo | `1` | Rỗng | Chứa cùng tiền tố; `FileNotFoundError` thuộc `OSError` đã bắt |

Một phương thức thêm vào lớp `MainTests` có thể kiểm tra đủ ba nhánh:

```python
def test_empty_invalid_and_missing_files(self) -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        empty, invalid, missing = root / "empty.txt", root / "invalid.txt", root / "missing.txt"
        empty.write_text("", encoding="utf-8")
        invalid.write_bytes(b"\xff")
        cases = [(empty, 0), (invalid, 1), (missing, 1)]
        for path, expected_code in cases:
            with self.subTest(path=path.name):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors):
                    code = main([str(path)])
                self.assertEqual(code, expected_code)
                if expected_code == 0:
                    self.assertEqual(output.getvalue(), "Tổng số công việc: 0\n")
                    self.assertEqual(errors.getvalue(), "")
                else:
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn("Không đọc được tệp", errors.getvalue())
```

Không cần sửa nghiệp vụ: đọc tệp với `encoding="utf-8"` đã cung cấp đúng lỗi giải mã, còn CLI đã chuyển các lỗi vận hành này thành kết quả có thể kiểm tra.

### Đáp án bài 4

| Vị trí | Thay đổi cần có | Vì sao |
| --- | --- | --- |
| Định nghĩa trong `cli.py` | Đổi tên hàm từ `main` thành `run_cli`, giữ nguyên chữ ký còn lại | Tạo tên hàm mới, giữ nguyên hợp đồng đầu vào và mã trả về |
| Guard cuối `cli.py` | `raise SystemExit(run_cli())` | Cửa `python -m taskdesk.cli` không được gọi tên cũ |
| `__main__.py` | `from .cli import run_cli`, rồi `raise SystemExit(run_cli())` trong guard | Cửa `python -m taskdesk` chuyển tiếp tới đúng hàm |
| `[project.scripts]` | `taskdesk = "taskdesk.cli:run_cli"` | Lệnh đã cài nhập đúng đối tượng mới, không dùng dấu ngoặc gọi hàm |
| Kiểm thử và bên gọi khác | Cập nhật câu lệnh nhập và lời gọi từ `main` sang `run_cli` | Tránh tên cũ còn sót gây lỗi nhập hoặc lỗi gọi |

Sau khi đổi cấu hình entry point, cài lại dự án vào môi trường để lệnh được tạo lại theo khai báo mới. Đừng cho rằng sửa tên hàm trong mã sẽ tự sửa chương trình bao đã cài.

```bash
python -m pip install -e .
python -m taskdesk tasks.txt
echo $?
taskdesk tasks.txt
echo $?
python -m taskdesk.cli tasks.txt
echo $?
python -c "import taskdesk; import taskdesk.cli; import taskdesk.__main__"
echo $?
```

Đọc mã ngay sau từng lệnh. Ba lệnh CLI đều phải in câu thống kê `2` công việc và mã `0`; lệnh nhập không in gì và mã `0`. Kế hoạch này kiểm tra cả cầu nối package, guard mô-đun và chương trình bao, không chỉ khả năng gọi hàm trong cùng tiến trình.

</details>

## Câu hỏi tự kiểm tra

1. Python có tự tìm và gọi hàm tên `main` khi nhập một mô-đun không? Thành phần nào thực sự gọi nó trong một lệnh đã cài?
2. Vì sao có guard nhưng một kết nối cơ sở dữ liệu ở cấp mô-đun vẫn được mở khi nhập?
3. `python -m taskdesk.cli` và `python -m taskdesk` cần những tệp điểm vào khác nhau như thế nào?
4. Vì sao dùng `argv=None` thay cho `argv=sys.argv[1:]`, và danh sách đối số truyền trực tiếp có chứa tên chương trình không?
5. Điều gì khác nhau giữa `return 1` trong `main`, `raise SystemExit(main())` và trường hợp `argparse` xử lý `--help`?
6. Tại sao guard không bảo đảm nghiệp vụ chỉ chạy một lần khi triển khai nhiều worker? Với endpoint ASGI đang có event loop, vì sao không dùng `asyncio.run` để gọi nghiệp vụ bất đồng bộ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** `main` chỉ là quy ước đặt tên; một lời gọi tường minh mới thực thi thân hàm. Lệnh đã cài dùng chương trình bao do công cụ cài đặt tạo ra để nhập đối tượng được khai báo trong `[project.scripts]`, gọi nó và chuyển kết quả thành mã thoát.
2. Python vẫn thực thi câu lệnh cấp mô-đun khi nạp nó. Guard chỉ kiểm soát các câu lệnh thụt vào bên trong khối `if`, nên cần đưa việc mở kết nối vào hàm được gọi có chủ đích hoặc cơ chế vòng đời phù hợp.
3. Cách thứ nhất thực thi mô-đun `cli.py` dưới vai trò `__main__`, không cần `taskdesk/__main__.py`. Cách thứ hai yêu cầu tệp `taskdesk/__main__.py`, và trong thiết kế này tệp đó chuyển tiếp đến cùng hàm CLI để không nhân đôi nghiệp vụ.
4. Giá trị mặc định được tính khi định nghĩa hàm, nên `sys.argv[1:]` sẽ chụp đối số quá sớm. `None` cho phép parser lấy tham số hiện tại khi được gọi; khi truyền danh sách trực tiếp, chỉ đưa đối số của ứng dụng, không đưa tên chương trình.
5. `return 1` chỉ trả số cho bên gọi, không tự kết thúc tiến trình. `raise SystemExit(main())` chuyển số đó thành mã kết thúc; riêng `--help` khiến parser tự phát sinh `SystemExit(0)` trước khi `main` trả số, vì trợ giúp là nhánh kết thúc thành công.
6. Mỗi worker là một tiến trình có thể khởi động riêng; guard không có khóa hay trạng thái phối hợp liên tiến trình. Trong một endpoint ASGI đang chạy trên event loop, framework đã sở hữu vòng lặp đó, nên dùng `await` trong luồng bất đồng bộ thay vì cố khởi động event loop khác bằng `asyncio.run` trên cùng luồng.

</details>

## Checklist trước khi xuất bản

Một điểm vào được tổ chức tốt khi có thể trả lời “có” cho các câu hỏi sau:

- [ ] Nhập `taskdesk`, `taskdesk.cli` và `taskdesk.__main__` không tự phân tích đối số, in thống kê hay mở tệp công việc.
- [ ] `main([str(path)])` được kiểm thử bằng danh sách đối số riêng không chứa tên chương trình.
- [ ] `count_tasks` có thể được gọi mà không chạy CLI, không in kết quả và không kết thúc tiến trình.
- [ ] Mã lỗi nghiệp vụ `1` đến được hệ điều hành qua `SystemExit` hoặc chương trình bao, thay vì bị bỏ qua.
- [ ] `python -m taskdesk`, `python -m taskdesk.cli` và lệnh đã cài cho cùng kết quả, cùng mã thoát trên một tệp đầu vào.
- [ ] Tệp được mở trong thao tác cần đọc và đóng bằng `with`, kể cả khi đọc hoặc giải mã phát sinh lỗi.
- [ ] Điểm vào web hoặc worker có thể nhập nghiệp vụ mà không khởi động thêm máy chủ hay vòng lặp CLI.
- [ ] Hướng dẫn ghi rõ môi trường cài đặt, cách chạy có hỗ trợ và việc đường dẫn tương đối phụ thuộc thư mục làm việc; không dựa vào sửa `sys.path` tùy ý.
- [ ] Kiểm thử riêng tệp rỗng, đường dẫn chưa tồn tại và byte UTF-8 không hợp lệ; xác nhận đúng mã, `stdout` và `stderr`.
- [ ] `--help` được kiểm tra với `SystemExit(0)`, thiếu đối số với `SystemExit(2)`; các kiểm thử bắt ngoại lệ mà không làm dừng bộ kiểm thử.

## Tổng kết

Điều cần nhớ không chỉ là thuộc cú pháp `if __name__ == "__main__":`. Thiết kế đúng nằm ở việc giữ **khai báo có thể nhập**, **nghiệp vụ có thể gọi lại** và **khởi động có chủ đích**. Hàm `main` là nơi nối những phần đó với môi trường thực thi, còn guard quyết định khi nào chính mô-đun sẽ chủ động thực hiện sự nối kết ấy.

## Tài liệu tham khảo

- [Python: `__main__` — Top-level code environment](https://docs.python.org/3/library/__main__.html)
  Tra cứu giá trị `__name__`, mẫu guard, hàm `main` và cách tổ chức `__main__.py` cho package.
- [Python: `argparse` — Parser for command-line options, arguments and subcommands](https://docs.python.org/3/library/argparse.html)
  Tra cứu `parse_args`, danh sách đối số truyền trực tiếp, trợ giúp và hành vi khi cú pháp đầu vào không hợp lệ.
- [Python: `sys.exit`](https://docs.python.org/3/library/sys.html#sys.exit)
  Tra cứu quan hệ với `SystemExit`, ý nghĩa của số nguyên, `None` và chuỗi khi kết thúc chương trình.
- [PyPA: Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/)
  Tra cứu điểm vào `console_scripts`, tham chiếu đối tượng và chương trình bao gọi hàm CLI sau cài đặt.
