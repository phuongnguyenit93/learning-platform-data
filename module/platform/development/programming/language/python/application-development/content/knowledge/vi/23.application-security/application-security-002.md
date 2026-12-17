# Phòng tránh SQL injection, chèn lệnh và chèn nội dung template

> **Trọng tâm bài học:** Giữ dữ liệu tách khỏi cấu trúc SQL, thao tác hệ thống và nguồn template ở từng tầng ứng dụng Python. **Nguyên tắc cốt lõi:** Liên kết giá trị qua tham số, chọn thao tác từ tập cố định và render mẫu tin cậy với dữ liệu được escape đúng ngữ cảnh.

## Mục tiêu học tập

- Phân biệt kiểm tra đầu vào, tham số hóa, escape đầu ra và phân quyền theo trách nhiệm của từng lớp.
- Thiết kế truy vấn với giá trị được liên kết riêng và tên bảng, cột, cách sắp xếp do chương trình kiểm soát.
- Chọn API Python thay cho shell hoặc mô tả hợp đồng adapter bằng đối số cố định, shell tắt và mock.
- Kiểm chứng luồng render template tin cậy bằng tên có dấu, dấu câu thông thường và trường hợp chế độ chưa hỗ trợ.

Một ứng dụng Python thường đưa dữ liệu qua nhiều bộ xử lý: cơ sở dữ liệu phân tích SQL, hệ điều hành khởi tạo tiến trình, bộ máy template dựng HTML. Mỗi bộ xử lý có một ngôn ngữ riêng. Rủi ro xuất hiện khi dữ liệu được dùng để quyết định cấu trúc của ngôn ngữ đó thay vì chỉ cung cấp một giá trị.

Bài học này tập trung vào thiết kế phòng vệ cho công cụ dòng lệnh, API, dịch vụ WSGI/ASGI và tác vụ nền. Các ví dụ chỉ dùng dữ liệu bình thường, cơ sở dữ liệu trong bộ nhớ, thư mục tạm hoặc lời gọi tiến trình đã được giả lập. Không cần dịch vụ bên ngoài, tài khoản sản xuất hay chương trình hệ thống để tìm hiểu các nguyên tắc.

## 1. Giữ ranh giới giữa cấu trúc và dữ liệu

Ba nhóm xử lý có cùng một yêu cầu: chương trình kiểm soát cấu trúc; đầu vào chỉ được đi vào vị trí dữ liệu đã định nghĩa.

| Nơi nhận dữ liệu | Cấu trúc do ứng dụng kiểm soát | Cách truyền dữ liệu phù hợp |
| --- | --- | --- |
| Cơ sở dữ liệu | Câu SQL, bảng, cột, phép sắp xếp | Tham số được driver liên kết với câu SQL |
| Chức năng tạo báo cáo | Thao tác Python và tên tệp do chương trình chọn | Đối số của API Python, dữ liệu có kiểu và giới hạn |
| Tiến trình ngoài khi thật sự cần | Chương trình thực thi, tập đối số và môi trường đã duyệt | Danh sách đối số cố định, không qua shell |
| Template HTML | Template được quản lý cùng mã nguồn | Biến dữ liệu được escape theo ngữ cảnh đầu ra |

### 1.1. Không chỉ dữ liệu từ biểu mẫu mới cần kiểm soát

Đầu vào còn có thể đến từ tham số CLI, JSON của API, hàng đợi tác vụ, tệp nhập, cấu hình có thể sửa và dữ liệu đã lưu trong cơ sở dữ liệu. Việc một giá trị đã được lưu trước đó không biến nó thành mã đáng tin cậy. Một ghi chú khách hàng đọc từ cơ sở dữ liệu vẫn là dữ liệu khi được đưa vào template hay báo cáo.

Ví dụ, với chức năng xuất danh bạ:

1. API nhận tên hiển thị và chế độ xuất.
2. Tầng nghiệp vụ kiểm tra quyền đọc danh bạ, kiểu dữ liệu và chế độ được hỗ trợ.
3. Tầng truy cập dữ liệu dùng câu SQL cố định cùng tham số.
4. Tác vụ nền dùng lại cùng quy tắc khi nhận yêu cầu từ hàng đợi.
5. Tầng trình bày đưa kết quả vào template tin cậy dưới dạng biến.

Không bước nào được coi chuỗi nhận từ bước trước là một đoạn chương trình mới.

```mermaid
flowchart TD
    A["Dữ liệu từ CLI, API hoặc hàng đợi"] --> B["Kiểm tra kiểu, giới hạn và quyền"]
    B --> C{"Hợp đồng hợp lệ?"}
    C -->|Không| H["Trả lỗi, không tạo tác dụng phụ"]
    C -->|Có| D["Chọn SQL cố định và liên kết giá trị"]
    D --> E["Tạo mô hình hiển thị bằng API Python"]
    E --> F["Chọn template từ kho tin cậy"]
    F --> G["Render HTML với dữ liệu được escape"]
```

Các mũi tên mô tả luồng dữ liệu, không chuyển quyền sở hữu cấu trúc cho dữ liệu. Nhánh từ chối kết thúc trước truy vấn hoặc thao tác báo cáo; các tầng bên trong vẫn giữ hợp đồng của chính mình.

### 1.2. Các lớp kiểm soát có nhiệm vụ khác nhau

- **Kiểm tra đầu vào:** xác nhận kiểu, độ dài, miền giá trị và ý nghĩa nghiệp vụ. Chẳng hạn, chế độ xuất chỉ có hai lựa chọn.
- **Tham số hóa:** giữ giá trị SQL tách khỏi cấu trúc câu SQL bằng cơ chế của driver.
- **Chọn thao tác từ tập cố định:** chuyển nhãn nghiệp vụ thành một hàm, một câu truy vấn hoặc một tập đối số đã được lập trình sẵn.
- **Escape đầu ra:** biểu diễn văn bản đúng với ngữ cảnh hiển thị. Escape HTML không thay cho tham số SQL.
- **Phân quyền:** xác định người gọi được đọc hoặc thay đổi bản ghi nào. Một câu truy vấn đã tham số hóa vẫn phải có điều kiện phạm vi dữ liệu phù hợp.
- **Giới hạn quyền và tài nguyên:** giảm phạm vi ảnh hưởng khi có lỗi khác, nhưng không thay thế thiết kế ở các lớp trên.

Không nên xây dựng một hàm “làm sạch mọi chuỗi” dùng cho cả SQL, lệnh hệ điều hành và HTML. Các đích nhận có quy tắc khác nhau. Tên người có dấu, dấu câu trong ghi chú và văn bản Unicode hợp lệ cần được giữ nguyên như dữ liệu.

## 2. Phòng tránh SQL injection bằng tham số hóa

### 2.1. Để driver liên kết giá trị

Với `sqlite3`, dấu `?` là vị trí dành cho một giá trị. Truyền các giá trị trong đối số thứ hai của `execute()` hoặc trong từng hàng của `executemany()`. Cấu trúc câu truy vấn nằm trong chuỗi SQL cố định; driver chịu trách nhiệm liên kết dữ liệu.

Ví dụ độc lập dưới đây chỉ tạo cơ sở dữ liệu trong bộ nhớ:

```python
import sqlite3


def find_contact(connection, full_name):
    if not isinstance(full_name, str):
        raise ValueError("Tên phải là văn bản")
    if not 1 <= len(full_name) <= 100:
        raise ValueError("Tên phải có từ 1 đến 100 ký tự")

    return connection.execute(
        "SELECT id, full_name, note FROM contacts WHERE full_name = ?",
        (full_name,),
    ).fetchall()


connection = sqlite3.connect(":memory:")
try:
    connection.execute(
        """
        CREATE TABLE contacts (
            id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            note TEXT NOT NULL
        )
        """
    )
    with connection:
        connection.executemany(
            "INSERT INTO contacts (id, full_name, note) VALUES (?, ?, ?)",
            [
                (1, "Lan Nguyễn", "Hẹn thứ Sáu, mang sổ tay."),
                (2, "Mai Trần", "Thích cà phê và sách."),
            ],
        )

    rows = find_contact(connection, "Lan Nguyễn")
    assert rows == [(1, "Lan Nguyễn", "Hẹn thứ Sáu, mang sổ tay.")]
    assert find_contact(connection, "An Lê") == []
finally:
    connection.close()
```

Các điểm quan trọng:

- `(full_name,)` là tuple có một phần tử. Dấu phẩy là cần thiết trong cú pháp Python.
- Không đặt placeholder trong dấu nháy của SQL. Nó đại diện cho giá trị, không phải một phần văn bản đã ghép sẵn.
- Kiểm tra độ dài phục vụ hợp đồng dữ liệu; chính việc liên kết tham số giữ dữ liệu tách khỏi SQL.
- Giao dịch kiểm soát tính nguyên vẹn của thay đổi. Nó không thay cho tham số hóa.
- Context manager của kết nối `sqlite3` quản lý giao dịch; ví dụ vẫn đóng kết nối bằng `finally`.

Driver của hệ quản trị khác có thể dùng ký hiệu placeholder khác. Dùng đúng giao diện của driver đang sử dụng, không tự chuyển cú pháp bằng thao tác chuỗi. Với giá trị số, ngày tháng hoặc giá trị rỗng, truyền kiểu dữ liệu được driver hỗ trợ thay vì tự xây dựng cách biểu diễn SQL.

### 2.2. Tên bảng, tên cột và cách sắp xếp phải do chương trình chọn

Placeholder dành cho **giá trị**, không phải cách cho phép người gọi chỉ định tùy ý tên bảng, tên cột hoặc từ khóa SQL. Khi giao diện cần nhiều cách sắp xếp, hãy nhận nhãn nghiệp vụ rồi ánh xạ sang những câu SQL cố định.

Đoạn sau dùng lại bảng `contacts` ở ví dụ trước; các hàm có thể được đặt cùng mô-đun để gọi trước khi đóng kết nối:

```python
LIST_QUERIES = {
    "name": (
        "SELECT id, full_name, note FROM contacts "
        "ORDER BY full_name, id LIMIT ?"
    ),
    "recent": (
        "SELECT id, full_name, note FROM contacts "
        "ORDER BY id DESC LIMIT ?"
    ),
}


def list_contacts(connection, sort_mode="name", limit=20):
    if not isinstance(sort_mode, str) or sort_mode not in LIST_QUERIES:
        raise ValueError("Chế độ sắp xếp không được hỗ trợ")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Số kết quả phải là số nguyên từ 1 đến 100")

    query = LIST_QUERIES[sort_mode]
    return connection.execute(query, (limit,)).fetchall()
```

Ở đây, `sort_mode` chỉ chọn một mục có sẵn trong từ điển. Nó không trở thành một đoạn SQL. `limit` là giá trị số nguyên được kiểm tra rồi liên kết qua tham số. Cách kiểm tra kiểu chính xác cũng tránh việc chấp nhận boolean như một giới hạn số trong hợp đồng này.

Với nhiều điều kiện lọc, ưu tiên API dựng truy vấn của thư viện hoặc một tập mẫu truy vấn được kiểm soát. Nếu bắt buộc xây dựng truy vấn từ các thành phần, mọi thành phần cấu trúc phải xuất phát từ mã tin cậy; các giá trị vẫn phải được truyền riêng. Không nhận tên bảng hay biểu thức sắp xếp tự do rồi cố sửa chúng bằng cách xóa ký tự.

### 2.3. ORM hỗ trợ nhưng không tự giải quyết mọi trường hợp

Dùng API biểu thức và tham số của ORM giúp tập trung quy tắc truy vấn. Tuy nhiên, cần giữ cùng nguyên tắc tại các điểm dùng SQL viết tay, công cụ báo cáo, migration có tham số hoặc bộ lọc được dựng trong tác vụ nền.

Khi đọc một lời gọi cơ sở dữ liệu, hãy trả lời được hai câu hỏi riêng:

1. Toàn bộ cấu trúc SQL đến từ đâu?
2. Các giá trị được truyền đến driver ở đối số nào?

Một hàm mang tên “query” không đủ để kết luận rằng hai phần đã tách biệt. Cần đọc hợp đồng của API mà ứng dụng dùng.

### 2.4. Quyền cơ sở dữ liệu và xử lý lỗi

Tham số hóa không quyết định người gọi được xem bản ghi nào. Với ứng dụng nhiều tổ chức, điều kiện phạm vi tổ chức phải được gắn từ danh tính đã xác thực và được liên kết như các giá trị khác. Không tin nhãn tổ chức trong dữ liệu nhận từ người gọi để thay thế kiểm tra quyền.

Tài khoản cơ sở dữ liệu của dịch vụ chỉ nên có quyền cần cho luồng chạy thông thường. Tác vụ nâng cấp lược đồ có thể dùng danh tính riêng. Tách các quyền này giúp giảm rủi ro từ lỗi lập trình hoặc cấu hình ngoài vấn đề chèn dữ liệu.

Khi lỗi xảy ra, trả thông báo nghiệp vụ phù hợp cho người gọi. Nhật ký nội bộ nên ghi mã sự kiện, thao tác và mã yêu cầu; không mặc định ghi toàn bộ tham số SQL, dữ liệu cá nhân, mật khẩu hay nội dung truy vấn có thông tin nhạy cảm.

## 3. Phòng tránh chèn lệnh: ưu tiên API Python

### 3.1. Loại bỏ nhu cầu gọi shell

Nhiều công việc của ứng dụng không cần một ngôn ngữ lệnh trung gian:

| Công việc | Lựa chọn Python thường phù hợp |
| --- | --- |
| Đọc hoặc ghi văn bản | `pathlib.Path` |
| Sao chép tệp | `shutil` |
| Tạo nội dung JSON | `json` |
| Tạo tệp nén thông dụng | `zipfile` hoặc `tarfile` với chính sách đường dẫn phù hợp |
| Tính toán và lọc dữ liệu | Hàm Python hoặc thư viện xử lý dữ liệu |

Dùng API Python làm rõ kiểu đầu vào và đầu ra, đồng thời không đưa dữ liệu qua bộ phân tích cú pháp của shell. Điều này không tự giải quyết mọi vấn đề về quyền tệp, đường dẫn hay kích thước dữ liệu; các giới hạn đó vẫn phải được thiết kế riêng.

Ví dụ tạo một báo cáo cục bộ bằng Python, không khởi tạo tiến trình:

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory


REPORTS = {
    "summary": {
        "title": "Danh bạ nhóm",
        "names": ["Lan Nguyễn", "Mai Trần"],
    },
    "detail": {
        "title": "Ghi chú nhóm",
        "notes": ["Hẹn thứ Sáu, mang sổ tay."],
    },
}


def report_content(mode):
    if not isinstance(mode, str) or mode not in REPORTS:
        raise ValueError("Chế độ báo cáo không được hỗ trợ")
    return json.dumps(REPORTS[mode], ensure_ascii=False, indent=2)


with TemporaryDirectory() as directory:
    destination = Path(directory) / "report.json"
    destination.write_text(report_content("summary"), encoding="utf-8")
    saved = json.loads(destination.read_text(encoding="utf-8"))
    assert saved["names"] == ["Lan Nguyễn", "Mai Trần"]
```

Cả tên tệp lẫn thư mục gốc đều do ví dụ tạo ra. Người gọi chỉ chọn chế độ nghiệp vụ trong tập cho phép. Không có tham số đầu vào nào được dùng để tạo chuỗi lệnh. Thư mục tạm được dọn khi kết thúc khối `with`.

Trong dịch vụ thật, nếu cần nhận tên tài liệu từ người dùng, nên ánh xạ mã tài liệu sang vị trí lưu do máy chủ quản lý. Kiểm tra quyền truy cập tài liệu, chính sách đường dẫn và dung lượng là các yêu cầu riêng, kể cả khi không dùng shell.

### 3.2. Khi bắt buộc tích hợp chương trình ngoài

Có trường hợp cần một công cụ chuyên dụng không có API Python tương đương. Khi đó, thiết kế một lớp adapter nhỏ với hợp đồng hẹp:

- Chọn chương trình thực thi từ cấu hình triển khai tin cậy, tốt nhất bằng đường dẫn tuyệt đối do người quản trị kiểm soát.
- Truyền đối số bằng một danh sách hoặc tuple; đặt rõ `shell=False`.
- Giữ tập thao tác và cờ tùy chọn trong mã. Chỉ chấp nhận các chế độ nghiệp vụ đã định nghĩa.
- Không để người gọi chọn chương trình, thư mục làm việc, biến môi trường hoặc tùy chọn thực thi tùy ý.
- Đặt thời gian chờ, kiểm tra mã thoát, hạn chế quyền của tiến trình và tài nguyên ở tầng triển khai.
- Đọc quy tắc xử lý đối số của chính chương trình đích. Không qua shell không đồng nghĩa với mọi đối số đều hợp lệ về nghiệp vụ.

Không nên coi việc tự thêm dấu nháy vào một chuỗi lệnh là giải pháp chung. Quy tắc phân tích chuỗi phụ thuộc môi trường và công cụ. Tách danh sách đối số vẫn phải đi cùng việc kiểm soát ý nghĩa từng đối số.

### 3.3. Minh họa hợp đồng adapter bằng mock, không thực thi lệnh

Ví dụ sau chỉ kiểm tra một lời gọi đã giả lập. Đường dẫn công cụ và thư mục làm việc là định danh minh họa; không cần tồn tại. Mọi lời gọi tới `subprocess.run` trong ví dụ đều nằm trong phạm vi `patch.object`, vì vậy không khởi tạo chương trình nào.

```python
import subprocess
from unittest.mock import patch


REPORT_ARGV = {
    "summary": ("/opt/example/bin/report-renderer", "--mode", "summary"),
    "detail": ("/opt/example/bin/report-renderer", "--mode", "detail"),
}


def invoke_report_adapter(mode):
    if not isinstance(mode, str) or mode not in REPORT_ARGV:
        raise ValueError("Chế độ báo cáo không được hỗ trợ")

    subprocess.run(
        REPORT_ARGV[mode],
        shell=False,
        check=True,
        timeout=5,
        cwd="/srv/example/report-work",
        env={"LANG": "C.UTF-8"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


with patch.object(subprocess, "run") as run_mock:
    invoke_report_adapter("summary")
    run_mock.assert_called_once_with(
        ("/opt/example/bin/report-renderer", "--mode", "summary"),
        shell=False,
        check=True,
        timeout=5,
        cwd="/srv/example/report-work",
        env={"LANG": "C.UTF-8"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

with patch.object(subprocess, "run") as run_mock:
    try:
        invoke_report_adapter("preview")
    except ValueError:
        pass
    else:
        raise AssertionError("Phải từ chối chế độ ngoài hợp đồng")
    run_mock.assert_not_called()
```

Hai chế độ hợp lệ ánh xạ tới hai tuple hoàn toàn cố định. Nhãn `preview` chỉ là một tên chế độ chưa được hỗ trợ, không phải dữ liệu đặc biệt. Trường hợp này xác nhận ứng dụng dừng ở bước kiểm tra hợp đồng trước khi tới adapter.

`check=True` yêu cầu báo lỗi khi tiến trình có mã thoát không thành công; `timeout` giới hạn thời gian chờ của lời gọi trực tiếp. Chúng không tạo ra cơ chế cô lập hoàn chỉnh hay giới hạn mọi tiến trình con của công cụ. Giới hạn CPU, bộ nhớ, mạng và quyền truy cập tệp cần được triển khai riêng.

Môi trường tối thiểu trong ví dụ minh họa nguyên tắc chỉ cung cấp những giá trị đã duyệt. Danh sách thật phụ thuộc nền tảng và công cụ; không sao chép nguyên cấu hình minh họa để triển khai. Việc bỏ đầu ra trong ví dụ tránh tích lũy dữ liệu không cần thiết. Nếu cần lưu đầu ra của công cụ thật, phải có giới hạn dung lượng và chính sách lưu trữ thay vì mặc định giữ toàn bộ trong bộ nhớ.

Mock chỉ chứng minh hợp đồng lời gọi Python. Nó không chứng minh công cụ thật xử lý đối số đúng, không có tác dụng phụ hoặc được cấp quyền đúng. Bài học này không chạy công cụ bên ngoài và không yêu cầu thay mock bằng một chương trình thực.

## 4. Phòng tránh chèn nội dung template

### 4.1. Template là mã do ứng dụng quản lý

Một template thường chứa văn bản cố định, biến, điều kiện và vòng lặp. Vì vậy, phải phân biệt:

- **Nguồn template:** được viết, rà soát và phát hành cùng mã ứng dụng hoặc lấy từ kho mẫu tin cậy có kiểm soát thay đổi.
- **Dữ liệu để render:** tên, mô tả, ghi chú và các giá trị nghiệp vụ đưa vào biến của template.

Không biến ghi chú, nội dung biểu mẫu hay chuỗi đọc từ cơ sở dữ liệu thành nguồn template mới. Dựng HTML từ dữ liệu và diễn giải dữ liệu như một template là hai thao tác khác nhau.

Tên template cũng cần được kiểm soát. Với giao diện có nhiều mẫu báo cáo, nhãn nghiệp vụ nên ánh xạ sang các tên template cố định, không cho người gọi chọn đường dẫn template tự do.

Phần Sản phẩm mẫu bên dưới triển khai trọn vẹn luồng chọn mẫu lời chào và render dữ liệu thông thường bằng Jinja2. Các quy tắc về ngữ cảnh và phạm vi dữ liệu dưới đây áp dụng cho luồng đó.

### 4.2. Escape phải đúng ngữ cảnh

| Ngữ cảnh đầu ra | Quyết định thiết kế |
| --- | --- |
| Văn bản trong phần tử HTML | Autoescape HTML của template tin cậy |
| Thuộc tính HTML | Giữ tên thuộc tính cố định, đặt giá trị trong dấu nháy và kiểm tra ý nghĩa của thuộc tính |
| Địa chỉ liên kết | Kiểm tra chính sách địa chỉ và lược đồ được phép trước khi đưa vào thuộc tính; escape HTML chỉ là một lớp biểu diễn |
| Dữ liệu JSON | Dùng bộ tuần tự hóa JSON; không lắp ghép thủ công các phần của tài liệu JSON |
| Nội dung JavaScript hoặc CSS | Tránh đưa dữ liệu tự do trực tiếp vào mã; chọn thiết kế truyền dữ liệu tách biệt phù hợp với framework |
| Email hoặc tệp văn bản thuần | Dùng template phù hợp định dạng đó; không giả định escape HTML có ích cho mọi đầu ra |

UTF-8 quy định cách biểu diễn ký tự thành byte. Nó không xác định một chuỗi có được phép làm SQL, lệnh hay template hay không. Tương tự, việc văn bản chứa tiếng Việt hợp lệ không làm giảm nhu cầu tham số hóa hoặc escape.

Nếu sản phẩm thật sự cần cho người dùng soạn nội dung có định dạng, đó là một chức năng riêng với mô hình dữ liệu, bộ làm sạch HTML và chính sách hiển thị được thiết kế rõ ràng. Không mở quyền soạn template tùy ý như một bước mở rộng tự nhiên của ô ghi chú. Cơ chế sandbox của một thư viện template cũng không nên được coi là lý do để bỏ qua ranh giới này.

### 4.3. Giữ môi trường render nhỏ và dễ hiểu

Chỉ truyền các giá trị mà template cần, chẳng hạn chuỗi, số, danh sách hoặc cấu trúc trình bày đơn giản. Tránh truyền toàn bộ đối tượng yêu cầu, phiên đăng nhập, kết nối cơ sở dữ liệu hay đối tượng dịch vụ có nhiều chức năng không liên quan.

Bộ lọc và hàm bổ sung của template là một phần mã ứng dụng. Chúng cần hợp đồng đầu vào, kiểm tra kiểu và rà soát như những hàm Python khác. Một bộ lọc định dạng ngày không nên đồng thời có quyền đọc tệp hoặc thực thi công cụ.

## 5. Áp dụng nhất quán trong ứng dụng Python

### 5.1. Tách các tầng theo trách nhiệm

Một cấu trúc đơn giản cho chức năng báo cáo có thể gồm:

- Tầng giao tiếp CLI hoặc API: đọc yêu cầu, xác thực danh tính khi cần, chuyển đổi đầu vào theo hợp đồng.
- Tầng nghiệp vụ: kiểm tra quyền, chế độ và giới hạn phù hợp.
- Repository: sở hữu các câu SQL và dùng tham số của driver.
- Adapter hệ thống: ưu tiên API Python; nếu có tích hợp ngoài thì giữ hợp đồng rất hẹp.
- Tầng trình bày: chọn template tin cậy và truyền dữ liệu để escape đúng ngữ cảnh.

Đặt các quy tắc trọng yếu trong những hàm dùng chung thay vì chỉ ở một route. Tác vụ nền hoặc CLI quản trị có thể không đi qua bộ kiểm tra HTTP. Việc chuyển từ WSGI sang ASGI cũng không làm thay đổi yêu cầu tách dữ liệu và cấu trúc.

Các lựa chọn ở đầu yêu cầu phải được kiểm tra lại ở nơi có đủ thông tin nghiệp vụ. Chẳng hạn, một bộ phân tích JSON biết `mode` là chuỗi nhưng tầng báo cáo mới biết những chế độ nào được hỗ trợ. Dù đã kiểm tra ở ngoài, repository vẫn dùng tham số khi truy vấn.

### 5.2. Đối xử đúng với dữ liệu được lưu và dữ liệu hàng đợi

Giả sử API nhận yêu cầu tạo báo cáo rồi gửi một thông điệp cho worker. Thông điệp nên chứa mã báo cáo, chế độ nghiệp vụ và dữ liệu cần thiết theo lược đồ đã định nghĩa, không chứa câu SQL, chuỗi lệnh hay nguồn template để worker diễn giải.

Worker phải kiểm tra phiên bản thông điệp, kiểu dữ liệu, chế độ hợp lệ và phạm vi được phép xử lý. Nó chọn lại câu truy vấn và mẫu render từ mã của mình. Điều này giữ ranh giới phòng vệ ngay cả khi dữ liệu đã đi qua nơi lưu trung gian.

Không đưa bí mật hoặc đối tượng dịch vụ vào dữ liệu render chỉ vì một tác vụ chạy ở phía máy chủ. Phạm vi dữ liệu tối thiểu giúp giảm khả năng lộ thông tin khi cấu hình hiển thị thay đổi.

### 5.3. Quy định lỗi và quan sát vận hành

Phân biệt lỗi hợp đồng đầu vào với lỗi hệ thống:

- Chế độ chưa hỗ trợ hoặc giới hạn không hợp lệ: dừng trước truy vấn hay tác vụ và trả lỗi xác định.
- Không có quyền: từ chối ở tầng phân quyền, không dựa vào việc kết quả truy vấn tình cờ rỗng.
- Cơ sở dữ liệu không sẵn sàng, lỗi render hoặc adapter hết thời gian: xử lý như lỗi hệ thống, ghi sự kiện phù hợp và không trả stack trace cho người gọi.

Không tự động thử lại vô hạn một lỗi đầu vào. Với thao tác tạo tác dụng phụ, chính sách thử lại còn cần xét tính lặp an toàn của nghiệp vụ. Một lần kiểm tra tham số thành công không bảo đảm rằng thực hiện hai lần sẽ có cùng ý nghĩa với thực hiện một lần.

Nhật ký nên ưu tiên nhãn thao tác, mã kết quả và mã liên kết yêu cầu. Không cần chép toàn bộ tên, ghi chú, biến môi trường hoặc dữ liệu render để xác nhận một chức năng đã chạy. Phân quyền xem nhật ký và thời hạn lưu cũng thuộc thiết kế bảo mật của ứng dụng.

## 6. Kiểm chứng bằng các hợp đồng phòng vệ

Các ví dụ trong bài dùng tên thông thường, văn bản có dấu, dấu câu trong câu văn và một nhãn chế độ chưa hỗ trợ. Những dữ kiện này đủ để kiểm tra các hợp đồng cơ bản mà không cần xây dựng dữ liệu bất thường.

### 6.1. Xác định điều cần chứng minh

| Thành phần | Điều cần xác nhận | Cách đối chiếu trong bài |
| --- | --- | --- |
| Truy vấn theo tên | Tên đi vào đối số tham số, không quyết định cấu trúc SQL | Đọc lời gọi `execute()` và đối chiếu hàng trả về trong cơ sở dữ liệu trong bộ nhớ |
| Sắp xếp danh bạ | Nhãn chỉ chọn câu truy vấn đã định nghĩa | Kiểm tra `LIST_QUERIES`, kiểu và giới hạn `limit` |
| Báo cáo bằng Python | Chế độ chọn dữ liệu, không tạo chuỗi lệnh | Đối chiếu JSON trong thư mục tạm |
| Adapter tiến trình | Đối số cố định, shell tắt, chế độ ngoài hợp đồng dừng sớm | Mock xác nhận lời gọi và xác nhận không gọi với `preview` |
| Template HTML | Template cố định, dữ liệu là biến và có escape | Đối chiếu tên có dấu và văn bản có `&` ở đầu ra |

Rà soát cấu trúc quan trọng không kém kết quả trả về. Một ví dụ ra đúng dữ liệu chưa đủ chứng minh mọi đường gọi tuân thủ hợp đồng. Cần kiểm tra cả các đường xuất dữ liệu, tác vụ nền và chức năng quản trị có cùng loại đích nhận.

## Sản phẩm mẫu: lời chào HTML từ template tin cậy

**Kịch bản đầu-cuối:** Chức năng lời chào của một dịch vụ Python nhận nhãn `welcome`, tên `Lan Nguyễn` và ghi chú `Buổi gặp: cà phê & bánh.`. Sản phẩm cần tạo là một tài liệu HTML giữ nguyên tiếng Việt, biểu diễn dấu `&` đúng trong mã HTML và không lấy nguồn template từ yêu cầu. Đây là ví dụ độc lập, không cần kết nối mạng hay thực thi tiến trình.

Ví dụ Jinja2 dưới đây giả định môi trường học tập đã có thư viện `jinja2`. Template nằm trong hằng mã nguồn qua `DictLoader`; các biến nhận văn bản thông thường. Không có thao tác đọc template từ người gọi hay từ một địa chỉ bên ngoài.

```python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape


TRUSTED_TEMPLATES = {
    "welcome.html": (
        "<!doctype html>\n"
        '<html lang="vi">\n'
        '<meta charset="utf-8">\n'
        "<title>Lời chào</title>\n"
        "<h1>Xin chào {{ full_name }}</h1>\n"
        "<p>{{ note }}</p>\n"
        "</html>"
    )
}

TEMPLATE_NAMES = {"welcome": "welcome.html"}

environment = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)


def render_greeting(view, full_name, note):
    if not isinstance(view, str) or view not in TEMPLATE_NAMES:
        raise ValueError("Mẫu hiển thị không được hỗ trợ")
    if not isinstance(full_name, str) or not 1 <= len(full_name) <= 100:
        raise ValueError("Tên không hợp lệ")
    if not isinstance(note, str) or len(note) > 500:
        raise ValueError("Ghi chú không hợp lệ")

    template = environment.get_template(TEMPLATE_NAMES[view])
    return template.render(full_name=full_name, note=note)


rendered = render_greeting(
    "welcome",
    "Lan Nguyễn",
    "Buổi gặp: cà phê & bánh.",
)
assert "Lan Nguyễn" in rendered
assert "cà phê &amp; bánh." in rendered
```

**Đầu ra HTML hoàn chỉnh dự kiến:**

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Lời chào</title>
<h1>Xin chào Lan Nguyễn</h1>
<p>Buổi gặp: cà phê &amp; bánh.</p>
</html>
```

Tên riêng có dấu được giữ nguyên. Dấu nối ý trong văn bản bằng ký tự `&` được biểu diễn thành thực thể HTML, giúp nội dung vẫn hiển thị đúng như văn bản. Đây là kiểm tra bảo toàn dữ liệu thông thường, không phải kiểm tra bằng nội dung đặc biệt.

Trong ví dụ, biến chỉ nằm ở vị trí văn bản trong phần tử HTML. Autoescape bảo vệ cách biểu diễn dữ liệu ở ngữ cảnh này; nó không phải bộ kiểm tra mọi nội dung của trang. Cấu hình `StrictUndefined` giúp phát hiện biến bị thiếu để tránh âm thầm tạo trang sai, nhưng không thay cho phân quyền hay cơ chế kiểm soát nguồn template.

Không đánh dấu dữ liệu của người dùng là HTML đã tin cậy chỉ để làm kết quả “đẹp hơn”. Cũng không render lần thứ hai phần HTML đã tạo ra như nguồn template mới. Các quy tắc này cần giữ nguyên khi nội dung xuất phát từ cơ sở dữ liệu hoặc hàng đợi thay vì một biểu mẫu trực tiếp.

**Ba quyết định thiết kế:**

1. `DictLoader` giữ nguồn mẫu trong mã được rà soát; ánh xạ `TEMPLATE_NAMES` để nhãn nghiệp vụ chỉ chọn được tên mẫu đã duyệt.
2. Chỉ truyền hai chuỗi cần hiển thị, không truyền đối tượng dịch vụ; việc kiểm tra độ dài giữ hợp đồng dữ liệu nhỏ và rõ trước khi render.
3. Cấu hình escape tại `Environment` và nạp mẫu có đuôi `.html` giúp các lời gọi render dùng cùng chính sách, thay vì phụ thuộc từng người gọi nhớ escape thủ công.

**Nhánh ngoại lệ và biên:** Với nhãn `preview`, `render_greeting()` phải phát sinh `ValueError` với thông báo `Mẫu hiển thị không được hỗ trợ` trước `get_template()`, không trả HTML thay thế và không mở rộng tập mẫu. Ghi chú rỗng vẫn hợp lệ vì hợp đồng cho phép từ 0 đến 500 ký tự; kết quả là đoạn `<p></p>`. Tên rỗng bị từ chối bởi giới hạn 1 đến 100 ký tự, không được dùng một bản render thiếu tên như dấu hiệu thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng một hàm xóa dấu câu cho cả tên trong SQL và ghi chú HTML | Làm hỏng tên, dấu tiếng Việt hoặc nội dung hợp lệ; không tạo được ranh giới phù hợp từng đích nhận | Giữ văn bản theo hợp đồng; truyền tên qua tham số SQL và ghi chú qua biến template có autoescape |
| Coi tên cột hoặc chế độ sắp xếp là một giá trị SQL có thể liên kết | Placeholder không thay vai trò tên định danh hay từ khóa; truy vấn có thể không thực hiện cách sắp xếp mong muốn | Nhận nhãn `name` hoặc `recent`, chọn câu SQL cố định từ `LIST_QUERIES`, chỉ liên kết các giá trị như `limit` |
| Xem việc thêm dấu nháy quanh một chuỗi lệnh là đủ hoặc cho người gọi chọn tùy chọn thực thi | Ý nghĩa đối số vẫn phụ thuộc công cụ và môi trường, hợp đồng thao tác trở nên khó kiểm soát | Ưu tiên API Python; với adapter minh họa chỉ giữ tuple cố định, `shell=False` và lời gọi được mock trong toàn bộ ví dụ |
| Dùng nội dung ghi chú đã lưu làm nguồn template khi đọc lại | Việc lưu trữ không làm nội dung trở thành mã tin cậy; dữ liệu vượt trách nhiệm hiển thị | Chọn mẫu từ loader tin cậy, đưa ghi chú vào biến văn bản và không render lại kết quả như một mẫu mới |
| Cho rằng autoescape HTML tự kiểm tra mọi địa chỉ liên kết hoặc dữ liệu nhúng vào mã | Escape chỉ xử lý biểu diễn theo ngữ cảnh, không xác nhận ý nghĩa nghiệp vụ của nội dung | Giữ ví dụ ở nút văn bản HTML; với liên kết áp dụng chính sách địa chỉ riêng, với JSON dùng bộ tuần tự hóa, tránh nhúng chuỗi tự do vào JavaScript hoặc CSS |

## Bài thực hành

Chỉ dùng các fixture cục bộ và dữ liệu bình thường đã nêu. Không kết nối cơ sở dữ liệu thật, không chạy công cụ bên ngoài và giữ nguyên mock ở ví dụ adapter.

**Bài 1: mở rộng danh bạ.** Thêm một bản ghi có mã `3`, tên `Bình Đỗ`, ghi chú `Mang trà, bánh và sổ tay.` vào fixture SQLite. Dùng cách liên kết tham số hiện có. Hãy xác định kết quả khi tìm tên này và khi liệt kê chế độ `recent` với giới hạn `2`. Không thêm tên bảng hay tên cột vào đầu vào hàm.

**Bài 2: thêm lựa chọn báo cáo và xử lý chế độ chưa hỗ trợ.** Với dữ liệu `REPORTS` có hai tên `Lan Nguyễn`, `Mai Trần`, thiết kế một chế độ `names` trả JSON chỉ gồm danh sách hai tên theo thứ tự đó bằng API Python. Đầu ra bài làm gồm phần tử thêm vào ánh xạ dữ liệu, JSON dự kiến và kết quả khi gọi chế độ `preview`. Không bổ sung thực thi tiến trình.

**Bài 3: thêm dòng lời chào.** Trong template tin cậy, thêm một đoạn văn hiển thị biến `meeting_note`. Giá trị minh họa là `Lịch hẹn: đọc sách & uống trà.`. Hãy xác định phần văn bản cần thấy trong mã HTML sau render. Không chuyển biến thành nguồn template, không bỏ autoescape.

**Bài 4: đặt ranh giới ở tác vụ nền.** Xét thông điệp cục bộ `{"version": 1, "report_id": "contacts", "mode": "summary", "limit": 20}`; phiên bản được hỗ trợ là `1`, mã báo cáo được hỗ trợ là `contacts`, hai chế độ là `summary` và `detail`, giới hạn là số nguyên từ 1 đến 100. Danh tính và phạm vi được phép xử lý phải lấy từ ngữ cảnh xác thực tin cậy, không tự suy ra từ thông điệp. Lập bảng gồm trường cần kiểm tra, điều kiện chấp nhận, thành phần do mã worker chọn và kết quả khi đổi `mode` thành `preview`. Chỉ mô tả hợp đồng, không tạo kết nối hàng đợi.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1:** Truy vấn theo tên trả bản ghi mã `3` cùng tên và ghi chú nguyên vẹn. Chế độ `recent` sắp xếp theo mã giảm dần, nên hai bản ghi đầu có mã `3` và `2`. Phần thay đổi nằm ở dữ liệu fixture, không ở cấu trúc câu truy vấn tìm tên.
2. **Bài 2:** Thêm `"names": ["Lan Nguyễn", "Mai Trần"]` vào `REPORTS` hoặc ánh xạ hàm Python tương đương do ứng dụng sở hữu. Với `json.dumps(REPORTS["names"], ensure_ascii=False, indent=2)`, kết quả là một mảng JSON chứa `"Lan Nguyễn"` rồi `"Mai Trần"`; xuống dòng và thụt lề không thay đổi giá trị danh sách. `preview` vẫn bị từ chối bằng lỗi hợp đồng trước khi có tác dụng phụ. Không cần nới quyền chọn chương trình hay đường dẫn.
3. **Bài 3:** Thêm `<p>{{ meeting_note }}</p>` vào nguồn template tin cậy và truyền `meeting_note="Lịch hẹn: đọc sách & uống trà."` như một biến của `template.render()`. Đầu ra HTML chứa `Lịch hẹn: đọc sách &amp; uống trà.` ở vị trí văn bản. Trình duyệt hiển thị câu với ký tự `&` thông thường. Template là nguồn tin cậy, còn `meeting_note` chỉ là dữ liệu.
4. **Bài 4:** Bảng chấp nhận cần có `version` là số nguyên chính xác bằng `1`, `report_id` là chuỗi `contacts`, `mode` thuộc hai nhãn đã định nghĩa và `limit` có kiểu `int` chính xác trong khoảng 1–100. Kiểm tra quyền phải đối chiếu ngữ cảnh xác thực tin cậy với báo cáo cần xử lý. Worker tự chọn câu SQL cố định, vị trí lưu do máy chủ quản lý và template tin cậy. Với `preview`, trả lỗi hợp đồng trước truy vấn hoặc ghi tệp. Các kiểm tra này giữ thông điệp ở vai trò dữ liệu, không phải nơi vận chuyển mã để diễn giải.

</details>

## Câu hỏi tự kiểm tra

1. Kiểm tra độ dài tên và liên kết tham số SQL giải quyết hai yêu cầu khác nhau như thế nào?
2. Vì sao một nhãn sắp xếp không được coi như tên cột truyền qua placeholder?
3. Một adapter dùng `shell=False` có tự bảo đảm rằng mọi đối số đều phù hợp nghiệp vụ không? Vì sao?
4. Autoescape và `StrictUndefined` có vai trò gì khác nhau trong môi trường Jinja2?
5. Điều gì cần giữ nguyên khi dữ liệu chuyển từ API sang cơ sở dữ liệu rồi tới tác vụ nền, và vì sao mock không đủ để xác nhận quyền của công cụ thật?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–5</summary>

1. Độ dài xác định giá trị có phù hợp hợp đồng nghiệp vụ và tài nguyên hay không. Liên kết tham số giữ giá trị ở vị trí dữ liệu của SQL; tên đã đạt giới hạn vẫn phải được truyền riêng qua tham số.
2. Placeholder biểu diễn một giá trị, không xác định cấu trúc câu SQL. Nhãn phải chọn câu truy vấn đã định nghĩa để tên cột và phép sắp xếp vẫn do ứng dụng kiểm soát.
3. Không. Tắt shell loại bỏ bộ phân tích shell khỏi lời gọi nhưng chương trình đích vẫn có quy tắc đối số riêng, vì vậy adapter chỉ nhận chế độ ánh xạ tới các tuple cố định đã duyệt.
4. Autoescape biểu diễn dữ liệu theo quy tắc HTML trong ngữ cảnh được hỗ trợ. `StrictUndefined` làm việc thiếu biến trở thành lỗi dễ nhận ra; nó không escape thay autoescape và không biến nguồn template bên ngoài thành nguồn tin cậy.
5. Dữ liệu vẫn chỉ là giá trị; mỗi tầng tự chọn cấu trúc tin cậy và kiểm tra hợp đồng cùng quyền cần thiết. Mock chỉ ghi nhận lời gọi Python, không khởi tạo công cụ nên không chứng minh được quyền, tác dụng phụ hoặc cách xử lý đối số của chương trình thật.

</details>

## Checklist trước khi xuất bản

Trước khi đóng gói một CLI hoặc triển khai dịch vụ Python, rà soát theo nơi dữ liệu được diễn giải:

- [ ] Mọi giá trị của câu SQL đều đi qua tham số của driver; tên bảng, cột và cấu trúc truy vấn do mã kiểm soát.
- [ ] Quyền đọc hoặc sửa bản ghi được kiểm tra riêng, không bị nhầm với việc truy vấn đã tham số hóa.
- [ ] Công việc xử lý tệp và báo cáo ưu tiên API Python; chức năng có adapter ngoài không nhận cấu hình thực thi tự do từ người gọi.
- [ ] Những cấu hình triển khai như đường dẫn công cụ, thư mục làm việc và môi trường được quản lý như cấu hình tin cậy có kiểm soát thay đổi.
- [ ] Template được quản lý cùng ứng dụng, được chọn từ tập cố định và nhận dữ liệu bằng biến; escape phù hợp với nơi hiển thị.
- [ ] Nội dung đã lưu không được nâng thành SQL, lệnh hoặc nguồn template khi được đọc lại.
- [ ] CLI, API, tác vụ nền và chức năng quản trị dùng cùng hợp đồng phòng vệ; có đối chiếu fixture tên có dấu, văn bản có `&` và nhãn `preview` bị từ chối trước tác dụng phụ, giữ mock cho mọi lời gọi adapter.
- [ ] Lỗi và nhật ký đủ để chẩn đoán nhưng không làm lộ dữ liệu nhạy cảm; quyền của dịch vụ và giới hạn tài nguyên được thu hẹp theo nhiệm vụ.

Nguyên tắc xuyên suốt là dễ nhận ra trong mã: cấu trúc nằm trong những định nghĩa tin cậy; dữ liệu đi qua giao diện dành riêng cho giá trị. Khi thay đổi một chức năng, hãy giữ được ranh giới đó ở từng đích nhận, thay vì trông chờ một bước “làm sạch” ở đầu ứng dụng.

## Tài liệu tham khảo

- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra giao diện `execute()`, `executemany()`, liên kết tham số và cách quản lý giao dịch, đóng kết nối.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html): Tra hợp đồng danh sách đối số, `shell`, `check`, `timeout`, `env` và phạm vi của các giới hạn lời gọi; bài này chỉ dùng adapter được mock.
- [Jinja — API](https://jinja.palletsprojects.com/en/stable/api/): Tra `Environment`, loader, `select_autoescape`, `StrictUndefined` và cách truyền biến khi render mẫu tin cậy.
