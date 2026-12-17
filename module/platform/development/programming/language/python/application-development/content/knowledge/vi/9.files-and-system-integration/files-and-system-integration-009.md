# Tránh chèn lệnh shell và xử lý an toàn đường dẫn từ đầu vào

> **Trọng tâm bài học:** Thiết kế chức năng đọc báo cáo sao cho đầu vào chỉ chọn tài nguyên được phép, không trở thành lệnh shell, tùy chọn thực thi hay đường dẫn tùy ý. **Nguyên tắc cốt lõi:** Tách phân quyền, hợp đồng tên, cơ chế mở tệp và hạn mức tài nguyên thành các lớp bảo vệ độc lập; ưu tiên thư viện Python và chỉ gọi chương trình cố định khi thật sự cần.

## Mục tiêu học tập

- Phân biệt việc tránh shell diễn giải dữ liệu với việc kiểm soát tùy chọn của chương trình đích.
- Thiết kế hợp đồng tên lưu trữ hoặc ID báo cáo và kiểm tra quyền trước khi mở tài nguyên.
- Áp dụng `dir_fd`, `O_NOFOLLOW` và `fstat()` trong điều kiện triển khai Linux đã nêu, đồng thời chỉ rõ giới hạn của chúng.
- Kiểm soát kích thước, thời gian chờ và vòng đời tài nguyên khi đọc tệp hoặc gọi tiến trình ngoài.
- Kiểm chứng kết quả bằng dữ liệu bình thường, ca biên và ca từ chối vô hại; xử lý lỗi mà không tiết lộ chi tiết hệ thống.

Trong ứng dụng Python, thao tác “đếm dòng của một báo cáo” có thể đi qua nhiều ranh giới: tên tệp từ API, thư mục lưu trữ trên máy chủ, quyền của tài khoản chạy dịch vụ và chương trình ngoài được gọi để xử lý tệp. Một chuỗi hợp lệ về mặt cú pháp chưa chắc là một tệp người dùng được phép đọc; một tệp đúng cũng không khiến câu lệnh shell ghép từ chuỗi trở nên an toàn.

Bài học này xây dựng một chức năng nhỏ: đọc báo cáo văn bản trong kho của ứng dụng và đếm ký tự xuống dòng. Từ chức năng đó, ta tách hai vấn đề độc lập:

- **An toàn tiến trình:** dữ liệu không được biến thành mã lệnh hoặc tùy chọn ngoài dự kiến.
- **An toàn hệ thống tệp:** đầu vào chỉ được chọn tài nguyên đã cho phép, không được tự quyết định vị trí mà dịch vụ sẽ đọc hoặc ghi.

Mặc định nên dùng thư viện Python. Chỉ gọi chương trình ngoài khi nó đem lại chức năng thực sự cần thiết.

## 1. Xác định quyền mà đầu vào được phép có

Giả sử dịch vụ nhận `report_name` và trả số ký tự `\n` trong một tệp. Hợp đồng đầu vào của chức năng là:

| Thành phần | Chính sách của ví dụ |
| --- | --- |
| Vị trí lưu | Thư mục do cấu hình triển khai chọn, không lấy từ yêu cầu HTTP |
| Tên báo cáo | Phần tên dài 1–64 ký tự ASCII gồm chữ, số, `_`, `-`; ký tự đầu là chữ hoặc số; đuôi chính xác `.txt` |
| Phạm vi | Một tệp trực tiếp trong kho; không hỗ trợ đường dẫn con |
| Loại đối tượng | Tệp thường, không chấp nhận liên kết tượng trưng ở tên tệp |
| Kích thước | Tối đa 10 MiB, tức 10.485.760 byte |
| Quyền truy cập | Ứng dụng phải kiểm tra người gọi được đọc báo cáo này trước khi mở tệp |
| Trạng thái báo cáo | Tệp đã công bố là bất biến; tiến trình nhập dữ liệu không ghi tiếp vào tệp đó |

Tên như `report_2025-06.txt` là dữ liệu bình thường. Các tên như `report final.txt`, tên rỗng hoặc `summary.csv` bị từ chối vì không thuộc hợp đồng, không phải vì ứng dụng đoán xem chúng có nguy hiểm hay không.

Chính sách cố ý hẹp. Nếu cần tên hiển thị có dấu hoặc khoảng trắng, lưu tên đó trong cơ sở dữ liệu và ánh xạ một ID báo cáo sang tên lưu trữ do máy chủ sinh. Không cần biến tên hiển thị thành đường dẫn thật.

### Ranh giới tin cậy

```mermaid
flowchart TD
    A["Yêu cầu: ID hoặc tên báo cáo"] --> B{"Đúng hợp đồng và được phép đọc?"}
    B -->|Không| R["Phản hồi từ chối có kiểm soát"]
    B -->|Có| C["Chọn kho từ cấu hình tin cậy"]
    C --> D["Mở tên theo mô tả thư mục đã giữ"]
    D --> E{"Tệp thường và trong hạn mức?"}
    E -->|Không| R
    E -->|Có| F["Xử lý bằng Python hoặc công cụ cố định"]
    F --> G["Đóng tài nguyên và trả kết quả"]
    D -->|Lỗi mở tệp| R
    F -->|Lỗi hoặc quá thời gian| R
```

“Đã đăng nhập” không đồng nghĩa “được đọc mọi tệp trong kho”. Với ứng dụng nhiều khách hàng, kho phải được chọn từ ánh xạ tài khoản đã xác thực ở phía máy chủ, hoặc từ bản ghi đã kiểm tra quyền. Không ghép tên khách hàng nhận từ yêu cầu vào đường dẫn cấu hình.

## 2. Tách chương trình, đối số và dữ liệu

### 2.1. Không nhờ shell diễn giải yêu cầu

`subprocess.run()` có thể chạy trực tiếp một chương trình với danh sách đối số. Đây là lựa chọn mặc định khi thật sự cần tiến trình ngoài:

- Phần tử đầu là chương trình cố định, tốt nhất là đường dẫn tuyệt đối từ cấu hình triển khai tin cậy.
- Các phần tử tiếp theo là từng đối số riêng, không phải các đoạn của một câu lệnh cần ghép lại.
- Giữ `shell=False`.
- Không thêm dấu nháy thủ công vào từng đối số. Khi không có shell, khoảng trắng trong một phần tử vẫn thuộc chính đối số đó.

Tránh `os.system()`, chuỗi ghép đưa vào `shell=True`, cũng như việc chạy trình thông dịch lệnh rồi chuyển chuỗi từ người dùng cho nó. Đổi API bên ngoài nhưng vẫn gọi shell ở bên trong không làm mất ranh giới nguy hiểm.

Các ký hiệu đường ống, chuyển hướng, mở rộng biến môi trường hay mở rộng tên tệp là chức năng của shell. Nếu cần nối hai thao tác, ưu tiên nối dữ liệu trong Python; nếu cần ghi kết quả, mở tệp đích bằng API tệp thay vì tạo chuỗi chuyển hướng.

### 2.2. Danh sách đối số chưa phải toàn bộ biện pháp bảo vệ

Gọi `subprocess.run()` bằng danh sách đối số với `shell=False` ngăn shell diễn giải dữ liệu, nhưng chương trình đích vẫn có bộ phân tích tùy chọn riêng. Vì vậy:

- Không cho người dùng chọn executable hoặc truyền cả danh sách cờ tùy ý.
- Nếu giao diện có lựa chọn định dạng, ánh xạ các giá trị nghiệp vụ sang tập đối số cố định.
- Dùng dấu kết thúc tùy chọn `--` chỉ khi tài liệu của chính chương trình xác nhận hỗ trợ. Không giả định mọi công cụ đều hiểu nó.
- Tốt hơn nữa, truyền nội dung qua đầu vào chuẩn khi công cụ hỗ trợ, để tên tệp không trở thành đối số.
- Không để đầu vào chọn tệp cấu hình, plugin hoặc chế độ thực thi mã của chương trình ngoài.

Thư viện trích dẫn chuỗi không thay thế được thiết kế này. `shlex.quote()` phục vụ một số shell kiểu POSIX, không phải cơ chế làm sạch đường dẫn hay giải pháp chung cho Windows. Nếu không cần shell, đừng tạo chuỗi dành cho shell ngay từ đầu.

## 3. Đường dẫn không chỉ là chuỗi ký tự

### 3.1. Ghép đường dẫn không có nghĩa là nhốt nó trong thư mục

`pathlib.Path` giúp thao tác đường dẫn rõ ràng hơn, nhưng không tự tạo một vùng cách ly. Đường dẫn tuyệt đối, thành phần thư mục cha, liên kết tượng trưng và thay đổi hệ thống tệp đều có thể làm vị trí thực tế khác với hình thức ban đầu.

Không kiểm tra phạm vi bằng tiền tố chuỗi. Hai đường dẫn có cùng phần chữ đầu không nhất thiết có quan hệ cha–con. Khi cần kiểm tra quan hệ cấu trúc, dùng các phép toán đường dẫn như `relative_to()` hoặc `is_relative_to()` trên đường dẫn đã được giải quyết phù hợp.

`Path.resolve()` có ích để giải quyết liên kết và chuẩn hóa vị trí, nhưng cần hiểu giới hạn:

- Kiểm tra chuỗi chuẩn hóa chưa xác minh người gọi có quyền với tệp đó.
- Giữa lần kiểm tra và lần mở, đối tượng có thể đã thay đổi. Đây là lỗi **thời điểm kiểm tra khác thời điểm sử dụng**, thường gọi là TOCTOU.
- Tệp đích chưa tồn tại cần một chiến lược tạo tệp khác, không chỉ tái dùng kiểm tra dành cho đọc tệp có sẵn.
- Kiểm tra phạm vi không tự ngăn hard link hay việc một tài khoản có quyền ghi thay đổi nội dung tệp.

Nếu cây thư mục chỉ do ứng dụng quản lý và không thể bị thay đổi đồng thời bởi bên không tin cậy, kiểm tra đường dẫn đã giải quyết có thể là một phần của chính sách. Nếu phải chịu thay đổi đồng thời, cần mở đối tượng theo cơ chế hệ điều hành thích hợp, không dựa riêng vào kết quả kiểm tra trước đó.

### 3.2. Giảm quyền biểu đạt của đầu vào

Với ví dụ này, API không nhận đường dẫn bất kỳ. Nó chỉ nhận một tên tệp thuộc danh sách ký tự cho phép. Không có nhu cầu hỗ trợ thư mục con, nên không cần xây một bộ chuẩn hóa đường dẫn đa mục đích.

Quy tắc quan trọng là **từ chối**, không âm thầm sửa tên:

- Không cắt bỏ thành phần đường dẫn rồi tiếp tục, vì như vậy có thể chọn nhầm một báo cáo khác.
- Không đổi hoa–thường, bỏ dấu hoặc xóa ký tự rồi coi đó là cùng tài nguyên, trừ khi hợp đồng đã định nghĩa rõ cách ánh xạ và xử lý trùng tên.
- Với HTTP, xác thực giá trị mà framework đã giải mã. Không tự giải mã lặp lại ở nhiều lớp.
- Mỗi tầng phải dùng cùng một tên lưu trữ chuẩn, không xác thực một giá trị rồi mở một giá trị khác.

## 4. Sản phẩm mẫu: đọc báo cáo trong kho được bảo vệ

Kịch bản đầu-cuối: sau khi tầng nghiệp vụ xác nhận người gọi được đọc báo cáo, chức năng nhận tên lưu trữ và trả số byte xuống dòng. Báo cáo `report_2025-06.txt` chứa `b"first\nsecond\nlast without newline"` nên kết quả là `2`; báo cáo `empty.txt` rỗng nên kết quả là `0`. Tên hiển thị có khoảng trắng không thuộc hợp đồng và phải nhận phản hồi từ chối, không được tự sửa thành tên khác.

Ví dụ sau dành cho **Python 3.11+ trên Linux**. Lưu mã thành `safe_reports.py` khi thực hành. Các API `dir_fd`, `O_DIRECTORY` và `O_NOFOLLOW` là lựa chọn có chủ đích, không phải mã đa nền tảng.

Các điều kiện triển khai bắt buộc:

1. Đường dẫn kho là cấu hình tin cậy, tuyệt đối; các thư mục tổ tiên được quản trị bảo vệ.
2. Tài khoản không tin cậy không có quyền ghi vào kho, kể cả qua nhóm hoặc ACL. Không chạy dịch vụ bằng tài khoản quản trị.
3. Luồng nhập dữ liệu chỉ công bố tệp thường do ứng dụng tạo; không nhận symlink hoặc hard link làm báo cáo. Tệp đã công bố không được sửa tại chỗ.
4. Việc kiểm tra quyền đọc của người gọi diễn ra ở tầng nghiệp vụ trước khi gọi các hàm dưới đây.

Các cờ mở tệp bổ sung khả năng bảo vệ, không thay thế bốn điều kiện trên. Đặc biệt, `O_NOFOLLOW` không phải biện pháp chống hard link và chỉ tác động đến thành phần cuối được mở.

```python
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator
import os
import re
import stat


MAX_INPUT_BYTES = 10 * 1024 * 1024
REPORT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.txt")


def validate_report_name(value: str) -> str:
    if not isinstance(value, str) or REPORT_NAME.fullmatch(value) is None:
        raise ValueError("Tên báo cáo không hợp lệ")
    return value


@contextmanager
def report_store(root: Path) -> Iterator[int]:
    # root phải đến từ cấu hình máy chủ, không đến từ yêu cầu của người dùng.
    if not root.is_absolute():
        raise ValueError("Kho báo cáo phải dùng đường dẫn tuyệt đối")

    required_flags = ("O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK")
    if os.name != "posix" or any(
        not hasattr(os, flag) for flag in required_flags
    ) or os.open not in os.supports_dir_fd:
        raise RuntimeError("Môi trường không hỗ trợ cơ chế mở tệp yêu cầu")

    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    root_fd = os.open(root, flags)
    try:
        yield root_fd
    finally:
        os.close(root_fd)


@contextmanager
def open_report_at(root_fd: int, raw_name: str) -> Iterator[BinaryIO]:
    name = validate_report_name(raw_name)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    file_fd = os.open(name, flags, dir_fd=root_fd)
    try:
        info = os.fstat(file_fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Báo cáo phải là tệp thường")
        if info.st_size > MAX_INPUT_BYTES:
            raise ValueError("Báo cáo vượt giới hạn kích thước")

        # finally bên ngoài sở hữu file_fd và luôn đóng nó.
        with os.fdopen(file_fd, "rb", closefd=False) as source:
            yield source
    finally:
        os.close(file_fd)


def count_newlines(root_fd: int, raw_name: str) -> int:
    total_bytes = 0
    total_newlines = 0
    with open_report_at(root_fd, raw_name) as source:
        while True:
            block = source.read(64 * 1024)
            if not block:
                break
            total_bytes += len(block)
            if total_bytes > MAX_INPUT_BYTES:
                raise ValueError("Báo cáo vượt giới hạn kích thước")
            total_newlines += block.count(b"\n")
    return total_newlines
```

Cách gọi sau chỉ minh họa phần xử lý sau khi tầng nghiệp vụ đã xác nhận quyền truy cập:

```python
from pathlib import Path
from safe_reports import report_store, count_newlines

with report_store(Path("/srv/report-app/inbox")) as root_fd:
    result = count_newlines(root_fd, "report_2025-06.txt")
    print(result)
```

### Tại sao mở theo mô tả thư mục?

`root_fd` là mô tả tệp đang trỏ đến thư mục kho đã mở. `os.open(name, dir_fd=root_fd)` tra tên tương đối từ đúng thư mục đó, không từ thư mục làm việc hiện tại. Do hợp đồng chỉ cho một thành phần tên, không có chuỗi thư mục trung gian do người dùng chọn.

`O_NOFOLLOW` từ chối symlink ở tên cuối. `fstat()` kiểm tra chính đối tượng đã mở thay vì kiểm tra một đường dẫn rồi mở lại. `O_NONBLOCK` giúp tránh bị treo lúc mở một số loại đối tượng không phải tệp thường trước khi kiểm tra loại; nó không làm thao tác đọc tệp thường trở thành bất đồng bộ. `O_CLOEXEC` giúp mô tả không vô tình tồn tại qua lần thực thi chương trình mới.

Vòng đọc chia khối giữ bộ nhớ ở mức nhỏ và kiểm tra tổng byte thực đọc, ngoài kiểm tra kích thước ban đầu. Đây không phải ảnh chụp nhất quán nếu một tiến trình khác sửa nội dung trong lúc đọc. Tính bất biến sau công bố vẫn là điều kiện để kết quả có ý nghĩa.

Hàm đếm **ký tự xuống dòng**, không đếm bản ghi CSV hay dòng logic của mọi định dạng. Một đoạn văn bản không kết thúc bằng `\n` không làm tăng bộ đếm thêm một. Khi nghiệp vụ cần số bản ghi, dùng bộ phân tích định dạng tương ứng và định nghĩa rõ cách tính tiêu đề, bản ghi rỗng và lỗi định dạng.

### Chạy trọn kịch bản bằng dữ liệu mẫu

Sau khi lưu khối triển khai trên thành `safe_reports.py`, lưu đoạn sau thành `demo_reports.py` cùng thư mục và chạy `python demo_reports.py` trên Linux. Kho tạm chỉ minh họa dữ liệu do chương trình tự tạo; môi trường sản xuất vẫn phải đáp ứng các điều kiện quyền và tính bất biến đã liệt kê. Ví dụ này không thay thế tầng xác thực, phân quyền của API.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from safe_reports import count_newlines, report_store


def main() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "report_2025-06.txt").write_bytes(
            b"first\nsecond\nlast without newline"
        )
        (root / "empty.txt").write_bytes(b"")

        with report_store(root) as root_fd:
            for name in ("report_2025-06.txt", "empty.txt"):
                print(f"{name}: {count_newlines(root_fd, name)}")

            try:
                count_newlines(root_fd, "report final.txt")
            except ValueError:
                print("Tên ngoài hợp đồng: từ chối")


if __name__ == "__main__":
    main()
```

Đầu ra mong đợi:

```text
report_2025-06.txt: 2
empty.txt: 0
Tên ngoài hợp đồng: từ chối
```

Ba lựa chọn thiết kế quyết định kết quả:

1. **Tên một thành phần và kho do máy chủ chọn:** người gọi không được quyết định cây thư mục; kiểm tra quyền trên báo cáo vẫn phải diễn ra riêng trước thao tác mở.
2. **Kiểm tra đối tượng đã mở:** `fstat()` áp dụng lên cùng mô tả được đọc, tránh mô hình kiểm tra một đường dẫn rồi mở lại; `O_NOFOLLOW` bổ sung chính sách không nhận symlink ở thành phần cuối, không thay thế quyền kho.
3. **Đọc nhị phân theo khối, có hạn mức:** kết quả không phụ thuộc bộ mã văn bản, bộ nhớ không tăng theo toàn bộ tệp và tệp vượt hạn mức bị từ chối. Nhánh tệp rỗng trả `0`; nhánh tên ngoài hợp đồng dừng trước `os.open()`; không nhánh nào cần shell.

### Nếu ứng dụng chạy trên Windows

Không bỏ `O_NOFOLLOW` hoặc `dir_fd` rồi tuyên bố cơ chế vẫn tương đương. Mô hình reparse point, quyền truy cập và cú pháp đường dẫn của Windows khác POSIX. Có thể giữ giao diện ID báo cáo và kho chỉ ứng dụng được ghi, nhưng phần mở tệp cần được thiết kế, kiểm thử theo nền tảng thực tế. Ví dụ trên chủ động báo lỗi khi môi trường không hỗ trợ thay vì âm thầm hạ mức bảo vệ.

## 5. Khi thật sự cần gọi công cụ ngoài

Giả sử hệ thống Linux đã có một lý do vận hành để dùng `wc`. Ta có thể giữ nguyên phần mở tệp an toàn, rồi truyền nội dung qua đầu vào chuẩn. Đường dẫn `/usr/bin/wc` dưới đây phải được quản trị xác nhận khi triển khai; không nhận nó từ người dùng và không để tài khoản dịch vụ sửa executable hoặc các thư mục chứa nó.

```python
import subprocess

from safe_reports import open_report_at


WC_EXECUTABLE = "/usr/bin/wc"  # Giá trị cố định của bản triển khai Linux này.


def count_with_wc(root_fd: int, raw_name: str) -> int:
    with open_report_at(root_fd, raw_name) as source:
        completed = subprocess.run(
            [WC_EXECUTABLE, "-l"],
            stdin=source,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            check=True,
            timeout=3,
            cwd="/",
            env={"LC_ALL": "C"},
            text=True,
            encoding="ascii",
            close_fds=True,
        )
    return int(completed.stdout.strip())
```

Có một số quyết định thiết kế đáng chú ý:

- Tên báo cáo không xuất hiện trong danh sách đối số. Chương trình chỉ nhận `-l` cố định và dữ liệu từ tệp đã mở.
- Không cần shell, chuyển hướng hay nối chuỗi câu lệnh.
- `cwd` cố định tránh phụ thuộc vào nơi dịch vụ tình cờ được khởi chạy.
- Môi trường con được giới hạn thay vì thừa hưởng toàn bộ biến cấu hình và bí mật của tiến trình web. Công cụ khác có thể cần thêm biến; chỉ bổ sung những biến đã xác định.
- `check=True` biến mã thoát khác không thành `CalledProcessError`; `timeout` giới hạn thời gian chờ. Tầng gọi vẫn phải xử lý hai loại lỗi này.
- Với `wc -l` cố định và không có tên tệp trong đối số, đầu ra thành công chỉ là một bộ đếm ngắn. Không suy rộng rằng thu toàn bộ `stdout` và `stderr` vào bộ nhớ luôn an toàn với mọi chương trình.

Giới hạn kích thước ban đầu của `open_report_at()` chỉ đủ cho phiên bản tiến trình ngoài này khi tệp giữ nguyên sau công bố. Nếu nguồn còn thay đổi hoặc công cụ có đầu ra lớn, cần thiết kế luồng vào/ra có hạn mức; không chỉ thêm `timeout`. Trong ví dụ, phiên bản Python vừa đơn giản hơn vừa kiểm soát được số byte thực đọc.

`subprocess.run()` chờ đồng bộ. Không đặt thao tác kéo dài trực tiếp trên vòng lặp sự kiện của ứng dụng ASGI. Chuyển sang worker có giới hạn song song hoặc dùng API tiến trình bất đồng bộ với cơ chế timeout và hủy phù hợp. Với công cụ tạo tiến trình con, timeout cho tiến trình trực tiếp cũng chưa phải chính sách quản lý toàn bộ cây tiến trình; phải thiết kế vòng đời công việc riêng.

## 6. Đưa vào API, tác vụ nền và luồng ghi tệp

### 6.1. Xử lý lỗi theo ý nghĩa, không trả chi tiết hệ thống

Không gửi nguyên traceback, đường dẫn nội bộ hoặc `stderr` về phía khách gọi. Tầng nghiệp vụ có thể chuyển lỗi thành các nhóm sau:

| Tình huống | Phản hồi bên ngoài | Thông tin nên ghi nội bộ |
| --- | --- | --- |
| Tên sai hợp đồng | Yêu cầu không hợp lệ | Mã lỗi, ID yêu cầu, không cần toàn bộ dữ liệu đầu vào |
| Không có quyền đọc hoặc không tìm thấy | Thông báo theo chính sách che giấu sự tồn tại của ứng dụng | ID người gọi, ID báo cáo, quyết định phân quyền |
| Tệp sai loại hoặc vượt hạn mức | Không thể xử lý báo cáo | Lý do kiểm tra thất bại, kích thước nếu có |
| Công cụ hết thời gian | Công việc quá thời gian cho phép | Thời lượng, loại công cụ, mã công việc |
| Công cụ lỗi hoặc kho cấu hình sai | Lỗi xử lý phía máy chủ | Mã thoát, chi tiết kỹ thuật trong log được bảo vệ |

Đừng gộp mọi `OSError` thành “không tìm thấy”. Lỗi quyền của tài khoản dịch vụ, kho bị cấu hình sai và lỗi thiết bị cần được phát hiện để vận hành sửa. Nếu ghi một giá trị từ yêu cầu vào log, dùng trường log có cấu trúc và giới hạn độ dài; không ghép nó thành một dòng log không kiểm soát.

### 6.2. Hạn mức thuộc về toàn bộ chức năng

Một yêu cầu an toàn về cú pháp vẫn tiêu tốn CPU, mô tả tệp và thời gian. Khi đưa lên WSGI hoặc ASGI, cần thêm:

- Giới hạn kích thước yêu cầu và tệp tải lên trước khi xử lý.
- Số công việc đồng thời, dung lượng hàng đợi và hạn mức theo người dùng.
- Tài khoản dịch vụ ít quyền, không cần quyền ghi vào mã nguồn hoặc executable.
- Thời gian xử lý tối đa và cách dọn công việc khi máy khách ngắt kết nối.
- Mã công việc và trạng thái rõ ràng nếu dùng hàng đợi tác vụ nền; kiểm tra lại quyền và sự tồn tại của báo cáo tại thời điểm thực thi nếu chúng có thể đã thay đổi.

Không đưa bí mật vào đối số dòng lệnh. Trên một số hệ thống, đối số có thể bị quan sát qua công cụ quản lý tiến trình. Cũng không để cơ chế retry lặp lại vô hạn một đầu vào không hợp lệ.

### 6.3. Đọc an toàn không tự giải quyết ghi an toàn

Không dùng nguyên quy trình đọc để ghi đè một tệp nhận từ người dùng. Luồng tạo báo cáo nên có chính sách riêng:

1. Máy chủ sinh tên lưu trữ, kiểm tra quyền tạo và hạn mức.
2. Tạo tệp tạm bằng cơ chế thư viện bảo đảm tên duy nhất, trong thư mục riêng được kiểm soát; không tự đoán tên tạm có thể trùng.
3. Ghi có giới hạn dung lượng, xác thực nội dung và đóng tệp.
4. Công bố bằng thao tác đổi tên phù hợp trong cùng hệ thống tệp, dưới sự điều phối của ứng dụng. Nếu không được ghi đè, phải dùng cơ chế bảo đảm không ghi đè; một lần kiểm tra tồn tại trước đó là chưa đủ.
5. Dọn tệp tạm khi có lỗi và chỉ cho phép đọc sau khi công bố thành công.

`os.replace()` phù hợp với chính sách **cho phép thay thế** đích trong điều kiện nền tảng hỗ trợ; không phải cơ chế chống ghi đè. Tính nguyên tử khi đổi tên cũng không đồng nghĩa đã bảo đảm dữ liệu bền vững sau mất điện. Các yêu cầu đó phải được quyết định theo nghiệp vụ, không suy ra từ việc đường dẫn đã được xác thực.

## 7. Kiểm thử bằng dữ liệu bình thường và ca từ chối vô hại

Các kiểm thử dưới đây không cần shell hoặc chương trình ngoài. Chúng xác nhận hợp đồng tên, cách mở trong kho và ý nghĩa chính xác của bộ đếm. Chạy trên Linux với `safe_reports.py` ở cùng thư mục.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from safe_reports import (
    MAX_INPUT_BYTES,
    count_newlines,
    report_store,
    validate_report_name,
)


class ReportTests(unittest.TestCase):
    def test_accepts_storage_name(self):
        name = "report_2025-06.txt"
        self.assertEqual(validate_report_name(name), name)

    def test_rejects_names_outside_contract(self):
        values = ("", "report final.txt", "summary.csv", "a" * 65 + ".txt")
        for value in values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_report_name(value)

    def test_counts_newline_bytes_not_logical_records(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "report_2025-06.txt").write_bytes(
                b"first\nsecond\nlast without newline"
            )
            with report_store(root) as root_fd:
                self.assertEqual(count_newlines(root_fd, "report_2025-06.txt"), 2)

    def test_empty_report(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "empty.txt").write_bytes(b"")
            with report_store(root) as root_fd:
                self.assertEqual(count_newlines(root_fd, "empty.txt"), 0)

    def test_missing_report(self):
        with TemporaryDirectory() as directory:
            with report_store(Path(directory)) as root_fd:
                with self.assertRaises(FileNotFoundError):
                    count_newlines(root_fd, "missing.txt")

    def test_rejects_oversized_regular_report(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with (root / "large.txt").open("wb") as destination:
                destination.truncate(MAX_INPUT_BYTES + 1)
            with report_store(root) as root_fd:
                with self.assertRaises(ValueError):
                    count_newlines(root_fd, "large.txt")


if __name__ == "__main__":
    unittest.main()
```

Bộ kiểm thử này là khởi đầu, không phải bằng chứng rằng mọi cấu hình triển khai đều an toàn. Trước phát hành, bổ sung kiểm thử quyền đọc giữa các tài khoản bằng các báo cáo mẫu bình thường; xác minh quyền thư mục thực tế của tài khoản dịch vụ; và kiểm tra việc đóng tài nguyên khi xử lý lỗi. Với phiên bản tiến trình ngoài, có thể dùng mock để xác nhận chương trình, đối số, môi trường và timeout đều cố định, rồi kiểm thử tích hợp trên đúng ảnh triển khai.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ghép yêu cầu thành chuỗi rồi nhờ shell chạy | Dữ liệu đi vào bộ diễn giải lệnh thay vì chỉ là dữ liệu của chức năng | Chọn thư viện Python; nếu cần công cụ ngoài, dùng chương trình cố định, danh sách đối số và `shell=False` như mục 5 |
| Cho rằng danh sách đối số cho phép nhận mọi cờ từ khách gọi | Chương trình đích vẫn có ngữ nghĩa tùy chọn riêng và có thể thực hiện việc ngoài hợp đồng | Chỉ nhận giá trị nghiệp vụ trong danh sách cho phép và ánh xạ sang đối số cố định; ở ví dụ `wc`, chỉ truyền nội dung qua `stdin` |
| Kiểm tra kho bằng tiền tố chuỗi hoặc chỉ ghép `root` với đầu vào | Quan hệ chữ đầu không chứng minh quan hệ thư mục, còn thao tác ghép không xác minh đối tượng thực | Nhận ID hoặc tên một thành phần, lấy kho từ cấu hình và mở theo `dir_fd` trong điều kiện Linux đã nêu |
| Coi `resolve()` hoặc `O_NOFOLLOW` là toàn bộ biện pháp bảo vệ | Có thể bỏ quên thay đổi giữa kiểm tra và mở, hard link hoặc quyền ghi vào kho | Bảo vệ kho và tổ tiên, kiểm tra bằng `fstat()` sau mở, chỉ công bố tệp thường bất biến; không tuyên bố các cờ này chống mọi kiểu liên kết |
| Tự xóa khoảng trắng để chấp nhận `report final.txt` | Tên sau sửa có thể ánh xạ sang báo cáo khác, khiến xác thực và sử dụng không cùng một giá trị | Từ chối tên sai hợp đồng; giữ tên hiển thị trong cơ sở dữ liệu và tra tên lưu trữ sau kiểm tra quyền |
| Dùng `read()` không hạn mức hoặc chỉ thêm `timeout` cho công cụ | Bộ nhớ, dữ liệu đọc và số công việc đồng thời vẫn có thể vượt ngân sách dù cú pháp đầu vào đúng | Đọc theo khối, kiểm tra tổng byte, giới hạn hàng đợi và song song; thiết kế hạn mức đầu ra riêng nếu công cụ tạo đầu ra lớn |
| Trả nguyên lỗi hệ điều hành, hoặc biến mọi lỗi thành “không tìm thấy” | Cách thứ nhất lộ chi tiết nội bộ; cách thứ hai che lỗi cấu hình cần vận hành xử lý | Chuyển lỗi theo bảng mục 6.1, ghi log có cấu trúc trong nơi được bảo vệ và chỉ trả mã/thông báo công khai đã định nghĩa |

## Bài thực hành

Chỉ dùng dữ liệu bình thường và các giá trị ngoài hợp đồng vô hại dưới đây. Không cần chạy shell hay dựng tình huống khai thác để hoàn thành bài.

### Bài 1. Hai chế độ nghiệp vụ

Một API cho phép người dùng chọn chế độ `newlines` hoặc `bytes` cho báo cáo `june.txt`, có nội dung `b"one\ntwo\n"`. Tên báo cáo tuân theo hợp đồng đã nêu; kho và quyền đọc được máy chủ quản lý.

Yêu cầu đầu ra: nêu kết quả hai chế độ; thiết kế ánh xạ chỉ chấp nhận hai giá trị đó; chỉ rõ cách xử lý chế độ `preview`, tên `report final.txt` và tên hợp lệ nhưng không được phép đọc. Cuối cùng, đề xuất cách hỗ trợ tên hiển thị `Báo cáo tháng 6` mà không nhận thêm quyền chọn đường dẫn. Nếu triển khai chế độ `bytes`, vẫn phải giới hạn tổng byte thực đọc.

### Bài 2. Biên của hợp đồng tên

Đầu vào lần lượt là `a.txt`, `report_06.txt`, `report final.txt`, `summary.csv`, chuỗi rỗng, tên gồm 64 chữ `a` rồi `.txt`, và tên gồm 65 chữ `a` rồi `.txt`. Chỉ gọi `validate_report_name()`, không tạo tệp.

Yêu cầu đầu ra: lập bảng 7 dòng ghi chấp nhận hay `ValueError`, nêu lý do; giải thích giới hạn 64 áp dụng cho phần nào của tên. Thêm một nhận xét: tên qua bước này có đủ để được mở hay chưa?

### Bài 3. Hợp đồng lỗi của API

Một API đã chọn chính sách công khai: `400/INVALID_REQUEST` cho tên sai, `404/REPORT_UNAVAILABLE` chung cho không có quyền hoặc không tồn tại, `422/REPORT_REJECTED` cho tệp quá lớn, `504/PROCESSING_TIMEOUT` cho công cụ hết thời gian và `500/PROCESSING_FAILED` cho lỗi cấu hình kho. Thông báo `404` không được phân biệt hai nguyên nhân nội bộ.

Sáu ca độc lập: tên `report final.txt`; người B không được đọc `june.txt`; người A được đọc nhưng `missing.txt` không tồn tại; người A được đọc `large.txt` có kích thước 10.485.761 byte; công cụ cố định hết 3 giây; kho cấu hình không mở được do quyền dịch vụ sai.

Yêu cầu đầu ra: bảng 6 dòng gồm HTTP/mã công khai, có gọi bộ mở báo cáo hay không, và thông tin nội bộ cần ghi. Không ghi traceback, đường dẫn nội bộ hoặc `stderr` vào phản hồi công khai. Giải thích tại sao không thử mở khi đã biết người B không có quyền.

### Bài 4. Kiểm chứng tích hợp công cụ bằng mock

Giả sử khối `count_with_wc()` ở mục 5 được lưu thành `wc_reports.py`. Trong kho tạm riêng, tạo `june.txt` chứa `b"one\ntwo\n"`. Dùng mock của `unittest.mock`, không thực thi chương trình ngoài.

Yêu cầu đầu ra: thiết kế ba ca kiểm thử độc lập cho kết quả thành công `stdout="2\n"`, `subprocess.TimeoutExpired` và `subprocess.CalledProcessError`. Ở ca thành công, xác nhận kết quả `2`, executable/đối số cố định, `shell=False`, `timeout=3`, môi trường chỉ có `LC_ALL=C`, và `stdin` là tệp đã mở rồi được đóng sau lời gọi. Ở hai ca lỗi, xác nhận đúng ngoại lệ truyền tới tầng gọi, không có retry tự động, không còn giữ tệp mở. Giải thích mock chứng minh được điều gì và chưa chứng minh được điều gì trên máy triển khai.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `newlines` trả `2`, `bytes` trả `8`: hai byte xuống dòng nằm trong tám byte tổng cộng, không cần giải mã văn bản. Nhận đúng hai giá trị nghiệp vụ rồi chọn hàm phía máy chủ, không chuyển trực tiếp chế độ thành cờ công cụ. Một nhánh đếm byte có thể bổ sung vào `safe_reports.py` như sau, dùng lại cơ chế mở và hạn mức của bài:

```python
def count_bytes(root_fd: int, raw_name: str) -> int:
    total = 0
    with open_report_at(root_fd, raw_name) as source:
        while True:
            block = source.read(64 * 1024)
            if not block:
                return total
            total += len(block)
            if total > MAX_INPUT_BYTES:
                raise ValueError("Báo cáo vượt giới hạn kích thước")


def measure_report(root_fd: int, raw_name: str, mode: str) -> int:
    # Tầng gọi phải kiểm tra quyền trên báo cáo trước khi gọi hàm này.
    if mode == "newlines":
        return count_newlines(root_fd, raw_name)
    if mode == "bytes":
        return count_bytes(root_fd, raw_name)
    raise ValueError("Chế độ không hợp lệ")
```

`preview` bị từ chối vì ngoài danh sách cho phép. Tên có khoảng trắng bị từ chối, không âm thầm sửa; thiếu quyền đọc phải bị từ chối trước khi mở, dù tên hợp lệ. Lưu tên hiển thị trong cơ sở dữ liệu; API nhận ID báo cáo, kiểm tra quyền trên bản ghi rồi tra tên lưu trữ do ứng dụng sinh. Nếu cần công cụ ngoài, mỗi chế độ cũng chỉ được ánh xạ sang bộ đối số cố định phía máy chủ.

**Bài 2.** Kết quả của kiểm tra tên:

| Đầu vào | Kết quả | Lý do |
| --- | --- | --- |
| `a.txt` | Chấp nhận | Phần tên có một chữ và đúng đuôi |
| `report_06.txt` | Chấp nhận | Các ký tự thuộc tập cho phép |
| `report final.txt` | `ValueError` | Có khoảng trắng |
| `summary.csv` | `ValueError` | Không đúng đuôi `.txt` |
| Chuỗi rỗng | `ValueError` | Không có phần tên và đuôi bắt buộc |
| 64 chữ `a` rồi `.txt` | Chấp nhận | Phần tên đạt đúng giới hạn 64 ký tự |
| 65 chữ `a` rồi `.txt` | `ValueError` | Vượt giới hạn phần tên |

Giới hạn 64 không gồm bốn ký tự `.txt`; regex cho một ký tự đầu và tối đa 63 ký tự tiếp. Tên hợp lệ chỉ vượt qua hợp đồng cú pháp: vẫn phải có quyền đọc, kho hợp lệ, tệp tồn tại, đúng loại và trong hạn mức.

**Bài 3.** Bảng theo chính sách đề bài, không phải bộ mã HTTP bắt buộc cho mọi ứng dụng:

| Ca | HTTP/mã công khai | Gọi bộ mở báo cáo? | Ghi nội bộ |
| --- | --- | --- | --- |
| Tên có khoảng trắng | `400/INVALID_REQUEST` | Không | ID yêu cầu, lý do sai hợp đồng |
| Người B thiếu quyền | `404/REPORT_UNAVAILABLE` | Không | ID người gọi, ID báo cáo, quyết định từ chối |
| Tệp hợp lệ về tên nhưng không tồn tại | `404/REPORT_UNAVAILABLE` | Có, nhận lỗi mở | ID yêu cầu/báo cáo, loại lỗi không tồn tại |
| Tệp 10.485.761 byte | `422/REPORT_REJECTED` | Có, từ chối sau `fstat()` | Kích thước và hạn mức 10.485.760 byte |
| Công cụ hết thời gian | `504/PROCESSING_TIMEOUT` | Có | Mã công việc, thời lượng, loại công cụ |
| Quyền dịch vụ trên kho sai | `500/PROCESSING_FAILED` | Không mở được kho nên chưa mở báo cáo | Lỗi vận hành trong log được bảo vệ |

Không mở cho người B vì quyền là điều kiện trước thao tác tài nguyên, không phải điều kiểm tra sau khi đã đọc. Hai phản hồi `404` phải dùng cùng mã và thông báo công khai; chi tiết khác nhau chỉ dành cho log có quyền truy cập phù hợp. Điều này không tự chứng minh các đặc tính khác như thời gian phản hồi đã đồng nhất.

**Bài 4.** Patch `wc_reports.subprocess.run` vì đó là nơi hàm tra cứu API. Ở từng ca tạo lại kho tạm và mock mới. Ca thành công có thể kiểm tra theo mẫu sau:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess

from safe_reports import report_store
from wc_reports import count_with_wc


with TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "june.txt").write_bytes(b"one\ntwo\n")
    result = subprocess.CompletedProcess(
        args=["/usr/bin/wc", "-l"], returncode=0, stdout="2\n", stderr=""
    )
    with report_store(root) as root_fd:
        with patch("wc_reports.subprocess.run", return_value=result) as run:
            assert count_with_wc(root_fd, "june.txt") == 2
            run.assert_called_once()
            args, options = run.call_args
            assert args == (["/usr/bin/wc", "-l"],)
            assert options["shell"] is False
            assert options["check"] is True
            assert options["timeout"] == 3
            assert options["cwd"] == "/"
            assert options["env"] == {"LC_ALL": "C"}
            assert options["stdin"].closed
```

Với hai ca lỗi, đặt `side_effect` lần lượt là `subprocess.TimeoutExpired(cmd=["/usr/bin/wc", "-l"], timeout=3)` và `subprocess.CalledProcessError(returncode=1, cmd=["/usr/bin/wc", "-l"], stderr="sample failure")`. Bao lời gọi bằng `assertRaises()` tương ứng; sau đó kiểm tra `run.call_count == 1` và `run.call_args.kwargs["stdin"].closed`. Các context manager đóng tệp cả khi ngoại lệ truyền ra, nên tầng API có thể chuyển lỗi theo hợp đồng mà không giữ tài nguyên.

Để xác nhận `stdin` còn mở đúng lúc gọi, dùng một hàm `side_effect` kiểm tra `not options["stdin"].closed`, `options["stdin"].read() == b"one\ntwo\n"` rồi trả `CompletedProcess` ở ca thành công. Mock xác nhận hợp đồng gọi và dọn tài nguyên, không xác nhận executable tồn tại, quyền hệ điều hành hay hành vi thật của công cụ; các điểm đó cần kiểm thử tích hợp trên ảnh triển khai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `shell=False` và danh sách đối số chưa cho phép ứng dụng nhận cờ tùy ý từ người dùng?
2. Phân biệt hợp đồng tên tệp với phân quyền đọc báo cáo. Một trong hai có thay thế được phần còn lại không?
3. `dir_fd` và `fstat()` giải quyết những việc gì khác nhau trong quy trình mở báo cáo?
4. `O_NOFOLLOW` có bảo đảm nội dung tệp bất biến và ngăn mọi loại liên kết không? Vì sao?
5. Với dữ liệu `b"tail"`, vì sao kết quả đếm xuống dòng là `0` chứ không phải `1`?
6. Vì sao một `timeout` tiến trình không thay thế hạn mức byte, số công việc song song hoặc chính sách dọn cả cây tiến trình?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chúng bỏ bước shell diễn giải, nhưng chương trình đích vẫn phân tích tùy chọn. Vì vậy chỉ ánh xạ lựa chọn nghiệp vụ sang tập đối số cố định, không trao quyền chọn chức năng ngoài hợp đồng.
2. Hợp đồng tên xác định hình thức dữ liệu được chấp nhận; phân quyền xác định ai được đọc tài nguyên cụ thể. Tên đúng vẫn có thể thuộc người khác, còn có quyền không khiến một chuỗi sai hợp đồng trở thành tên hợp lệ; cả hai đều cần.
3. `dir_fd` xác định thư mục gốc cho việc tra tên tương đối; `fstat()` lấy thuộc tính của đối tượng đã mở để kiểm tra loại và kích thước. Hai API không tự thực hiện phân quyền nghiệp vụ hay giữ nội dung bất biến.
4. Không. Trong ví dụ, cờ này từ chối symlink ở thành phần cuối, không chống hard link và không ngăn bên có quyền ghi sửa nội dung. Kho được bảo vệ và quy trình công bố tệp bất biến vẫn là điều kiện bắt buộc.
5. Hàm đếm số byte `\n` hiện diện, không đếm dòng logic hay số đoạn văn bản. `b"tail"` không có byte xuống dòng nên trả `0`; yêu cầu đếm bản ghi cần định nghĩa và bộ phân tích khác.
6. Thời gian chờ chỉ giới hạn một khía cạnh của lời gọi. Trong thời gian đó vẫn có thể tiêu tốn nhiều tài nguyên; tiến trình con của công cụ cũng cần được quản lý theo vòng đời riêng, không suy ra đã được dọn chỉ vì tiến trình trực tiếp hết hạn.

</details>

## Checklist trước khi xuất bản

- [ ] API chỉ nhận ID hoặc tên lưu trữ theo hợp đồng; tên hiển thị không được dùng làm đường dẫn.
- [ ] Quyền đọc báo cáo được xác nhận trước khi mở; báo cáo mẫu của tài khoản khác bị từ chối trong kiểm thử phân quyền.
- [ ] Kho là cấu hình tuyệt đối tin cậy; tài khoản không tin cậy không có quyền ghi kho hoặc thư mục tổ tiên.
- [ ] Nền tảng hỗ trợ các API/cờ yêu cầu; triển khai không âm thầm bỏ `dir_fd` hay `O_NOFOLLOW` để chạy trên nền tảng khác.
- [ ] Loại và kích thước được kiểm tra trên mô tả đã mở; luồng nhập chỉ công bố tệp thường bất biến, không nhận liên kết làm báo cáo.
- [ ] Phiên bản Python đọc theo khối, giới hạn tổng byte; các ca rỗng, thiếu tệp, vượt 10 MiB và tên ngoài hợp đồng có kết quả mong đợi.
- [ ] Nếu dùng công cụ ngoài, executable và đối số cố định; không có shell; dữ liệu báo cáo truyền qua tệp đã mở ở `stdin`.
- [ ] Môi trường, thư mục làm việc, thời gian chờ và ngân sách đầu ra của công cụ đã được xác định theo công cụ thực tế.
- [ ] Tệp và mô tả thư mục được đóng ở cả nhánh thành công lẫn lỗi; công việc nền có hạn mức song song và cách dọn khi hủy.
- [ ] Lỗi công khai không chứa đường dẫn nội bộ, traceback hoặc `stderr`; log có cấu trúc và chỉ người được phép truy cập.
- [ ] Mock xác nhận hợp đồng gọi; kiểm thử tích hợp riêng xác nhận quyền kho và công cụ thật trên đúng ảnh triển khai.
- [ ] Luồng ghi có chính sách công bố, ghi đè và dọn tệp tạm riêng, không suy ra từ cơ chế đọc.

## Kết luận

Thiết kế an toàn bắt đầu bằng việc giới hạn điều người dùng được lựa chọn. Hãy để thư viện Python xử lý công việc khi có thể; khi cần tiến trình ngoài, cố định chương trình và cấu trúc đối số, không dùng shell để diễn giải dữ liệu. Với hệ thống tệp, kết hợp hợp đồng tên hoặc ID, phân quyền nghiệp vụ, kho được bảo vệ và cơ chế mở phù hợp nền tảng. Cuối cùng, giới hạn tài nguyên và kiểm thử trên đúng môi trường triển khai: không một bước “làm sạch chuỗi” đơn lẻ nào thay thế được toàn bộ các ranh giới đó.

## Tài liệu tham khảo

- [Python — subprocess](https://docs.python.org/3/library/subprocess.html): Tra cứu danh sách đối số, `shell`, `run()`, `check`, `timeout`, môi trường tiến trình và phần lưu ý bảo mật.
- [Python — os](https://docs.python.org/3/library/os.html): Tra cứu `os.open()`, `dir_fd`, `supports_dir_fd`, các cờ mở tệp, `fstat()` và giới hạn hỗ trợ theo nền tảng.
- [Python — pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu `resolve()`, `relative_to()`, `is_relative_to()` và phân biệt thao tác đường dẫn với kiểm soát quyền tài nguyên.
- [Python — tempfile](https://docs.python.org/3/library/tempfile.html): Tra cứu `TemporaryDirectory` và cơ chế tạo tài nguyên tạm do thư viện quản lý, phục vụ ví dụ và kiểm thử độc lập.
