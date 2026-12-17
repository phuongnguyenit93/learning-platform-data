# Nhận diện lỗi PATH, quyền truy cập và cài nhầm package vào môi trường

> **Trọng tâm bài học:** Phân biệt lỗi phân giải lệnh qua `PATH`, lỗi import do lệch môi trường và lỗi quyền truy cập dữ liệu bằng bằng chứng từ chính tiến trình gặp lỗi. **Nguyên tắc cốt lõi:** Chọn interpreter trước, gọi pip qua interpreter đó, rồi sửa đúng đường dẫn hoặc quyền cần thiết thay vì cài lại hay tăng quyền hàng loạt.

## Mục tiêu học tập

- Phân biệt vai trò của `PATH`, `PYTHONPATH`, `sys.path` và `sys.executable` khi chẩn đoán lỗi.
- Thu thập và đối chiếu đường dẫn interpreter, pip và module trong terminal, IDE hoặc dịch vụ.
- Sửa một ca cài nhầm package bằng cặp lệnh cài và chạy dùng cùng interpreter.
- Xác định thao tác, đường dẫn và tài khoản liên quan đến lỗi quyền truy cập mà không cấp quyền rộng.
- Kiểm chứng cách sửa bằng thao tác từng thất bại, kiểm thử liên quan và cấu hình khởi chạy có thể tái tạo.

Một ứng dụng Python có thể chạy được ở terminal nhưng lỗi trong IDE, hoặc báo cài thư viện thành công nhưng vẫn gặp `ModuleNotFoundError`. Nguyên nhân thường không nằm ở mã nghiệp vụ: lệnh được chạy bằng một Python khác, thư viện được cài vào một môi trường khác, hoặc tiến trình không có quyền truy cập nơi cần dùng.

Bài này thuộc chương **Môi trường Python** trong phạm vi xây dựng và phát hành ứng dụng Python. Những kỹ năng dưới đây áp dụng từ công cụ dòng lệnh đến dịch vụ web, tác vụ nền và chương trình kiểm thử: xác định đúng interpreter, cài đúng phụ thuộc và sửa quyền truy cập mà không làm hỏng Python của hệ điều hành.

## 1. Hiểu chuỗi lựa chọn trước khi sửa lỗi

### 1.1. Có bốn câu hỏi khác nhau

Khi gõ:

```bash
python -m pip install requests
python app.py
```

cần phân biệt bốn điều:

1. Shell chọn chương trình nào khi thấy tên `python`?
2. Chương trình Python đó thuộc môi trường nào?
3. `pip` đang cài package vào đâu?
4. Tiến trình chạy ứng dụng tìm module trên những đường dẫn nào và có được phép đọc chúng không?

Có thể hình dung:

```mermaid
flowchart TD
    A["Lệnh trong terminal hoặc cấu hình dịch vụ"] --> B["Shell chọn executable qua PATH hoặc đường dẫn rõ ràng"]
    B --> C["Python đang chạy: sys.executable và sys.prefix"]
    C --> D["Tìm và nạp module qua sys.path"]
    C --> E["Gọi pip bằng chính interpreter để cài phụ thuộc"]
    E --> D
    D --> F["Truy cập đường dẫn dữ liệu bằng tài khoản chạy"]
    F --> G["Kiểm chứng lại chức năng và kiểm thử liên quan"]
```

Một lỗi ở đầu chuỗi có thể gây biểu hiện ở cuối chuỗi. Ví dụ, `pip install` thành công nhưng chạy nhầm interpreter sẽ khiến import thất bại. Ngược lại, interpreter và package đều đúng nhưng ứng dụng không đọc được tệp cấu hình thì vẫn lỗi quyền truy cập.

### 1.2. PATH không phải đường dẫn tìm module

| Khái niệm | Vai trò | Cách kiểm tra |
|---|---|---|
| `PATH` | Danh sách thư mục để shell tìm chương trình như `python`, `pip`, `pytest` | Công cụ phân giải lệnh của shell |
| `sys.executable` | Đường dẫn interpreter của tiến trình Python hiện tại | `python -c "import sys; print(sys.executable)"` |
| `sys.prefix` | Prefix của môi trường Python đang chạy | In từ mô-đun `sys` |
| `sys.path` | Danh sách vị trí Python tìm module khi import | In từ mô-đun `sys` |
| `PYTHONPATH` | Biến môi trường có thể bổ sung vị trí tìm module | Kiểm tra biến môi trường, không nhầm với `PATH` |
| `site-packages` | Nơi thường chứa thư viện bên thứ ba | Kiểm tra `pip --version`, `pip show` và `site` |

Thêm thư mục chứa thư viện vào `PATH` không khiến Python import được thư viện đó. Tương tự, sửa `PYTHONPATH` không làm shell tìm được lệnh `python`. Không nên dùng hai biến này như cách chữa mọi lỗi môi trường.

### 1.3. Kích hoạt môi trường không phải điều kiện bắt buộc

Môi trường ảo thường chứa:

```text
Linux/macOS:  .venv/bin/python
Windows:      .venv\Scripts\python.exe
```

Lệnh kích hoạt chủ yếu điều chỉnh môi trường của shell, đặc biệt là đặt thư mục chứa executable của môi trường ảo lên trước trong `PATH`. Nó không biến tất cả tiến trình trên máy thành tiến trình của môi trường đó. IDE đã mở, notebook kernel hoặc dịch vụ đang chạy có thể vẫn dùng Python khác.

Cách ít mơ hồ nhất là gọi interpreter bằng đường dẫn rõ ràng:

```bash
# Linux/macOS, đứng tại thư mục dự án
./.venv/bin/python -m pip --version
./.venv/bin/python app.py
```

```powershell
# Windows PowerShell, đứng tại thư mục dự án
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe app.py
```

Trong phần còn lại, `python` biểu thị interpreter đã được kiểm tra. Khi đang nghi ngờ môi trường, thay nó bằng đường dẫn đầy đủ hoặc đường dẫn tương đối như trên.

## 2. Quy trình chẩn đoán tối thiểu

Đừng bắt đầu bằng việc cài lại Python hay tăng quyền. Trước tiên ghi lại lệnh gây lỗi, thư mục hiện tại và toàn bộ thông báo lỗi. Sau đó thu thập ba bằng chứng: **interpreter**, **pip** và **vị trí package**.

### 2.1. Xác định lệnh thực sự được shell chọn

Trên Bash hoặc Zsh của Linux/macOS:

```bash
pwd
command -v python
command -v python3
command -v pip
type -a python
type -a python3
```

Một số máy chỉ có `python3`, không có `python`. `command -v` và `type -a` còn giúp phát hiện alias hoặc hàm shell, không chỉ tệp thực thi. Nếu shell báo không có một lệnh trong danh sách thì đó chính là một dữ kiện, không phải lý do chạy mọi lệnh dưới quyền quản trị.

Trên Windows PowerShell:

```powershell
Get-Location
Get-Command python -All
Get-Command py -All
Get-Command pip -All
where.exe python
where.exe pip
```

`Get-Command` có thể cho thấy alias, hàm và chương trình theo cách PowerShell phân giải lệnh. `where.exe` tìm các tệp phù hợp trong vị trí tìm kiếm của nó; dùng tên `where.exe` để không nhầm với alias `where` của PowerShell. Nếu không có Python launcher `py`, không cần cố sử dụng nó: có thể gọi một interpreter đã biết bằng đường dẫn cụ thể.

Trên Windows Command Prompt:

```bat
cd
where python
where py
where pip
```

Nhiều kết quả không tự động có nghĩa là lỗi. Nó có nghĩa là cần biết chương trình nào đang được chọn trong đúng shell dùng để chạy ứng dụng.

### 2.2. Hỏi chính interpreter đang chạy

```bash
python -c "import sys; print('executable:', sys.executable); print('version:', sys.version); print('prefix:', sys.prefix); print('base_prefix:', sys.base_prefix)"
python -m pip --version
```

Trong môi trường được tạo bằng `venv`, `sys.prefix` khác `sys.base_prefix` là dấu hiệu thông thường cho thấy interpreter đang chạy trong môi trường ảo. Đó là kiểm tra cho `venv`, không phải phép nhận dạng duy nhất cho mọi công cụ quản lý môi trường.

Ví dụ rút gọn trên Linux:

```text
executable: /home/linh/projects/report-api/.venv/bin/python
prefix: /home/linh/projects/report-api/.venv
base_prefix: /usr
pip 24.x from /home/linh/projects/report-api/.venv/lib/python3.x/site-packages/pip (python 3.x)
```

Các đường dẫn đều nằm trong `.venv` của cùng dự án là tín hiệu tốt. Tên phiên bản ở đây chỉ minh họa, không phải yêu cầu cài phiên bản đó.

Nếu thay `python` bằng `python3`, hãy thay đồng bộ ở tất cả lệnh kiểm tra và cài đặt. Không dùng `python3 -m pip` để cài rồi mặc nhiên cho rằng `python app.py` dùng cùng interpreter.

### 2.3. Kiểm tra package bằng chính Python đó

Ví dụ với thư viện Requests:

```bash
python -m pip show requests
python -c "import requests; print(requests.__file__)"
python -m pip check
```

- `pip show` cho biết thông tin distribution đã cài và trường `Location`.
- `requests.__file__` cho biết tệp module thực sự được import trong lần chạy này.
- `pip check` kiểm tra tính tương thích của các phụ thuộc đã khai báo trong môi trường. Nó không chứng minh ứng dụng đang dùng đúng môi trường, không phát hiện mọi lỗi import và không thay thế kiểm thử ứng dụng.

Tên distribution dùng để cài không luôn trùng tên module dùng để import. Ví dụ, distribution `beautifulsoup4` cung cấp module `bs4`. Nếu đang kiểm tra một package khác, cần dùng đúng hai tên tương ứng.

Với module dạng namespace, thuộc tính `__file__` có thể không hữu ích như với module thông thường. Khi cần xem các vị trí tìm kiếm của một module:

```bash
python -c "import importlib.util; s = importlib.util.find_spec('requests'); print(s); print(None if s is None else s.origin)"
python -c "import sys; print('\n'.join(sys.path))"
python -m site
```

Nếu module con hoặc package cha có lỗi khi được nạp, `find_spec` cũng có thể phát sinh lỗi. Đây là công cụ quan sát đường dẫn, không phải cách bỏ qua lỗi import.

## 3. Nhận diện và sửa lỗi PATH

### 3.1. Không tìm thấy lệnh

Biểu hiện thường gặp:

```text
python: command not found
'python' is not recognized as an internal or external command
The term 'python' is not recognized as the name of a cmdlet
```

Các khả năng cần phân biệt:

- Python chưa được cài ở môi trường máy đang dùng.
- Python đã cài nhưng thư mục chứa executable chưa nằm trong `PATH` của shell hiện tại.
- Máy dùng tên `python3`, còn tài liệu hoặc script gọi `python`.
- Terminal cũ chưa nhận thay đổi sau khi cài hoặc sửa biến môi trường.
- Lệnh chạy trong container, CI hoặc tài khoản dịch vụ khác với terminal đang kiểm tra.

Hướng xử lý:

1. Thử nhận diện interpreter sẵn có bằng các lệnh ở mục 2.1.
2. Nếu biết vị trí interpreter, gọi trực tiếp vị trí đó và kiểm tra `sys.executable`.
3. Nếu vừa thay đổi cấu hình hệ thống, mở terminal mới rồi kiểm tra lại.
4. Nếu thực sự chưa có Python, cài bằng cơ chế phù hợp với hệ điều hành hoặc môi trường triển khai, rồi tạo môi trường riêng cho dự án.

Không tạo một liên kết `python` trỏ tùy ý vào Python của hệ điều hành chỉ để làm hết lỗi tên lệnh. Các công cụ hệ thống có thể phụ thuộc vào cách bố trí Python hiện có.

### 3.2. Có lệnh nhưng sai Python

Giả sử có hai interpreter:

```text
/usr/bin/python3
/home/linh/projects/report-api/.venv/bin/python
```

Nếu shell chọn `/usr/bin/python3`, cài thư viện vào `.venv` không giúp lệnh đó import được thư viện. Đổi lại đúng cặp lệnh:

```bash
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python app.py
```

Nếu muốn kích hoạt để thao tác thuận tiện:

```bash
# Bash/Zsh
source .venv/bin/activate
python -c "import sys; print(sys.executable)"
```

```powershell
# PowerShell
.\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"
```

```bat
REM Windows Command Prompt
.venv\Scripts\activate.bat
python -c "import sys; print(sys.executable)"
```

Luôn kiểm tra lại sau kích hoạt. Dấu `(.venv)` trên prompt chỉ là gợi ý hiển thị, không mạnh bằng bằng chứng từ tiến trình Python.

Với shell có lưu bộ nhớ đệm vị trí lệnh, có thể cần làm mới cơ chế đó. Ví dụ, Bash hỗ trợ `hash -r`. Không áp dụng một lệnh của Bash cho mọi shell; nếu chưa chắc, mở shell mới rồi kiểm tra.

### 3.3. Windows mở Microsoft Store hoặc chọn một alias ngoài dự kiến

Trên Windows, tên `python` có thể được một App Execution Alias tiếp nhận. Nếu chạy `python` mở Microsoft Store hoặc chỉ về vị trí không mong đợi:

1. Kiểm tra `Get-Command python -All` và `where.exe python`.
2. Xác định interpreter thực sự đã cài.
3. Dùng đường dẫn của interpreter đó để tạo hoặc chạy môi trường dự án.
4. Nếu cần dùng tên lệnh ngắn, xem lại `PATH` và App Execution Aliases trong phần cài đặt của Windows.

Không tắt mọi alias hoặc xóa mọi mục Python trong `PATH` khi chưa biết mục nào thuộc công cụ nào. Một máy có nhiều phiên bản Python là tình huống bình thường.

### 3.4. `pip` đúng nhưng lệnh `pytest`, `uvicorn` hoặc CLI khác lại sai

Package có thể tạo chương trình dòng lệnh trong `bin` hoặc `Scripts` của môi trường. Shell có thể vẫn tìm thấy một chương trình cùng tên ở nơi khác.

Dùng kiểu gọi mô-đun nếu công cụ hỗ trợ:

```bash
./.venv/bin/python -m pytest
./.venv/bin/python -m uvicorn myapp.main:app
```

Các lệnh trên là ví dụ, cần có đúng công cụ và module ứng dụng trong dự án. Không phải mọi distribution đều hỗ trợ `python -m <tên>`. Với CLI không hỗ trợ kiểu gọi này, dùng đường dẫn đến executable của chính môi trường đó.

Nếu một môi trường ảo được sao chép hoặc di chuyển từ máy khác, đường dẫn được lưu trong script CLI có thể không còn hợp lệ. Môi trường ảo không nên được xem là gói triển khai có thể chép tùy ý. Tạo lại môi trường từ khai báo phụ thuộc thường an toàn hơn sửa tay từng script.

## 4. Nhận diện cài nhầm package vào môi trường

### 4.1. Vì sao `pip install` thành công nhưng import vẫn lỗi?

Lệnh `pip` độc lập và lệnh `python` độc lập được shell phân giải riêng. Ví dụ:

```text
pip      → Python toàn cục
python   → Python trong .venv
```

Khi đó, `pip install requests` cài vào Python toàn cục, còn ứng dụng trong `.venv` không nhìn thấy package này. Điều ngược lại cũng có thể xảy ra.

Nguyên tắc thực hành:

> Dùng interpreter chạy ứng dụng để gọi pip, chẳng hạn `<interpreter> -m pip --version` hoặc `<interpreter> -m pip install -r requirements.txt`.

So sánh:

```bash
pip --version
python -m pip --version
```

Nếu hai đường dẫn khác nhau, đừng kết luận rằng phải gỡ một trong hai. Trước tiên chọn đúng môi trường dự án, rồi cài phụ thuộc vào môi trường ấy.

### 4.2. Những dạng lệch môi trường phổ biến

| Tình huống | Dấu hiệu cần xem | Cách xử lý chính |
|---|---|---|
| Cài bằng `pip`, chạy bằng Python khác | `pip --version` không cùng môi trường với `sys.executable` | Gọi `<interpreter> -m pip` |
| Cài dưới tài khoản khác | Package ở home của tài khoản cài, tiến trình chạy dưới tài khoản khác | Cài vào môi trường dự án được cấp quyền phù hợp |
| IDE chọn interpreter khác terminal | `sys.executable` trong IDE khác terminal | Chọn lại interpreter hoặc cấu hình chạy |
| Notebook dùng kernel khác | `sys.executable` trong cell không thuộc môi trường mong muốn | Chọn đúng kernel và khởi động lại khi cần |
| Cài trên máy chủ nhưng chạy trong container | Package có trên host, không có trong image/container | Khai báo và cài phụ thuộc trong quy trình build image |
| Lệnh kiểm thử hoặc server lấy từ môi trường khác | Vị trí `pytest`/`uvicorn` không thuộc `.venv` | Gọi qua Python đã chọn hoặc executable của `.venv` |
| Dùng `--user` và trông chờ `.venv` thấy được | Package ở user site, môi trường ảo mặc định cách ly | Cài bình thường vào `.venv`, không dùng `--user` |

Trong notebook, đoạn kiểm tra tối thiểu là:

```python
import sys
print(sys.executable)
print(sys.prefix)
```

Đừng chỉ kiểm tra terminal tích hợp bên cạnh notebook. Terminal và kernel là hai tiến trình độc lập.

### 4.3. Cùng interpreter nhưng vẫn không import được

Khi đã chắc chắn interpreter đúng, xem tiếp:

**Tên package và tên import khác nhau.** Kiểm tra tài liệu hoặc metadata của thư viện thay vì thử cài hàng loạt tên gần giống. Không suy tên distribution chỉ từ một lỗi import.

**Cài nhầm tên gần giống.** Đọc lại đúng tên trong tệp phụ thuộc hoặc tài liệu của dự án. Một tên gõ sai không chỉ gây lỗi kỹ thuật mà còn có thể dẫn đến cài package không đáng tin.

**Tệp cục bộ che khuất thư viện.** Nếu dự án có `requests.py` hoặc thư mục `requests/`, import có thể chọn nó thay vì thư viện Requests. Kiểm tra `requests.__file__`. Nếu nó trỏ vào tệp tự viết không đúng ý định, đổi tên tệp hoặc thư mục đó rồi khởi động lại tiến trình đang chạy. Không cố sửa vấn đề này bằng cách cài đi cài lại thư viện.

**Thư mục làm việc hoặc bố cục dự án khác nhau.** Chạy một file sâu trong cây thư mục và chạy một package bằng cờ `-m` có thể tạo ngữ cảnh import khác nhau. Với dự án có cấu hình đóng gói, có thể cần cài dự án vào môi trường, chẳng hạn `python -m pip install -e .` trong môi trường phát triển. Chỉ dùng lệnh này tại thư mục chứa cấu hình dự án phù hợp và sau khi hiểu nó sẽ cài những gì.

**Biến `PYTHONPATH` hoặc thiết lập môi trường can thiệp.** Nếu `sys.path` chứa đường dẫn ngoài dự kiến, kiểm tra cấu hình shell, IDE và dịch vụ. Không bổ sung thêm đường dẫn ngẫu nhiên để che lỗi, vì cách đó có thể làm máy cá nhân chạy được nhưng CI hoặc production thất bại.

**Lỗi thực chất không phải thiếu package.** `ImportError`, lỗi thư viện động, lỗi phần mở rộng biên dịch hoặc lỗi bên trong module có thể xuất hiện dù package đã được cài. Đọc cả traceback. Nếu một package A import package B rồi B lỗi, tên A có mặt trên máy chưa đủ để chứng minh chuỗi phụ thuộc hoạt động.

### 4.4. `No module named pip` không đồng nghĩa Python hỏng

Thông báo này có nghĩa là interpreter được chọn không tìm thấy mô-đun `pip`:

```text
/path/to/python: No module named pip
```

Có thể đang dùng một Python tối giản hoặc môi trường được tạo không có pip. Trước tiên xác minh đường dẫn interpreter. Với bản Python có hỗ trợ `ensurepip`, có thể khởi tạo pip bằng:

```bash
python -m ensurepip --upgrade
python -m pip --version
```

Một số bản phân phối không cung cấp `ensurepip` theo cách này hoặc cần cài thêm thành phần `venv` qua trình quản lý gói hệ điều hành. Trong trường hợp đó, làm theo chính sách của hệ điều hành hoặc đội vận hành. Không tải và chạy một script cài đặt không rõ nguồn gốc, cũng không tự chuyển sang `sudo pip` để bỏ qua vấn đề.

## 5. Nhận diện và xử lý lỗi quyền truy cập

### 5.1. Xác định thao tác bị từ chối và đường dẫn đích

Thông báo có thể chứa:

```text
PermissionError: [Errno 13] Permission denied: './data/output.csv'
ERROR: Could not install packages due to an OSError: [Errno 13] Permission denied
Access is denied
```

Hãy trả lời ba câu hỏi trước khi sửa:

1. Tiến trình muốn **đọc**, **ghi**, **tạo**, **xóa** hay **thực thi** thứ gì?
2. Đường dẫn bị từ chối nằm trong dự án, trong `.venv`, trong thư mục cache, hay thuộc hệ thống?
3. Tiến trình đang chạy dưới tài khoản nào, và có chính sách hoặc khóa tệp nào tác động không?

Ví dụ, lỗi ghi vào thư mục hệ thống dưới `/usr/lib` khi cài package khác hoàn toàn lỗi ghi `./data/output.csv` khi ứng dụng chạy. Tăng quyền cho bước cài đặt không giải quyết được việc chương trình đang ghi dữ liệu vào sai thư mục.

### 5.2. Quan sát quyền trước khi thay đổi

Linux/macOS:

```bash
whoami
id
ls -ld . .venv
```

Với đường dẫn thật xuất hiện trong thông báo lỗi, xem cả thư mục chứa nó:

```bash
ls -ld /duong/dan/thu-muc-cha
ls -l /duong/dan/tep-bi-loi
```

Hai đường dẫn này là chỗ giữ chỗ, cần thay bằng đường dẫn thật. Với thư mục trên hệ POSIX, quyền tìm kiếm/đi qua thư mục cũng quan trọng; chỉ có quyền đọc file chưa chắc đủ để truy cập nó. ACL, mount chỉ đọc và chính sách bảo mật cũng có thể khiến quyền thể hiện bằng các bit thông thường chưa giải thích hết lỗi.

Windows PowerShell:

```powershell
whoami
Get-Acl .
Get-Acl .\.venv
```

`Get-Acl` cung cấp thông tin ACL để phân tích, không phải một phép thử duy nhất kết luận mọi nguyên nhân. Một tệp đang bị tiến trình khác mở khóa chặt, phần mềm bảo vệ hoặc thư mục chỉ đọc theo chính sách có thể tạo biểu hiện tương tự.

### 5.3. Đang cố cài vào Python hệ thống

Nếu đích cài đặt nằm trong thư mục hệ thống mà tài khoản không được ghi, giải pháp phát triển thông thường là môi trường riêng trong thư mục dự án mà bạn có quyền ghi:

```bash
# Linux/macOS: python3 ở đây phải là interpreter đã kiểm tra
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

```powershell
# Windows PowerShell: dùng interpreter nền đã kiểm tra
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Các ví dụ tạo `.venv` giả định thư mục đó chưa có hoặc đã được xác nhận phù hợp. Nếu đang có một `.venv` đáng ngờ, đừng tạo chồng lên rồi hy vọng nó sạch. Tạo một môi trường mới với tên khác, kiểm tra được ứng dụng trước khi loại bỏ môi trường cũ.

Không dùng `sudo pip install`, không mở terminal Administrator và không cấp quyền ghi rộng chỉ để cài phụ thuộc dự án. Những cách đó có thể sửa triệu chứng nhưng làm thay đổi thư viện dùng chung hoặc tạo tệp thuộc chủ sở hữu khác trong dự án.

### 5.4. `externally-managed-environment` là hàng rào bảo vệ

Một số môi trường Python do hệ điều hành quản lý từ chối cài package trực tiếp và báo:

```text
error: externally-managed-environment
```

Đây không nhất thiết là lỗi quyền tệp thông thường. Nó cho biết môi trường được đánh dấu để một công cụ bên ngoài quản lý. Với ứng dụng của dự án, dùng `venv`. Với chương trình thuộc hệ thống, dùng cơ chế quản lý gói phù hợp theo chính sách máy đó.

Không chọn cờ vượt qua hàng rào này như cách sửa mặc định. Việc buộc ghi đè có thể khiến trình quản lý gói hệ điều hành và pip cùng quản lý những tệp liên quan.

### 5.5. `.venv` hoặc dự án thuộc sai chủ sở hữu

Điều này thường xảy ra sau khi từng chạy lệnh dưới quyền quản trị, giải nén bằng tài khoản khác hoặc sao chép từ một môi trường khác.

Ưu tiên:

1. Xác nhận đây là thư mục của chính dự án, không phải tài nguyên dùng chung của hệ thống.
2. Giữ lại tệp mã nguồn, cấu hình và khai báo phụ thuộc cần thiết.
3. Tạo môi trường mới bằng tài khoản sẽ dùng để phát triển hoặc vận hành.
4. Cài lại từ khai báo phụ thuộc và chạy kiểm thử.

Nếu cần sửa chủ sở hữu hoặc ACL, hãy giới hạn vào đúng đối tượng sau khi xác minh trách nhiệm quản lý. Trên máy công ty hoặc máy chủ dùng chung, có thể cần người quản trị thực hiện. Không dùng `chmod -R 777`, không đổi chủ sở hữu cả cây hệ thống và không xóa thư mục khi chưa chắc nó chỉ chứa dữ liệu có thể tái tạo.

### 5.6. PowerShell chặn `Activate.ps1`

Nếu lỗi nói script không được phép chạy do execution policy, không nên diễn giải nó thành “Python không có quyền cài thư viện”. Script kích hoạt đang bị chặn trước khi bạn chạy ứng dụng.

Có thể tránh kích hoạt:

```powershell
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe app.py
```

Nếu máy có chính sách bảo mật tổ chức, giữ nguyên chính sách đó. Chỉ cân nhắc thay đổi execution policy khi có thẩm quyền và hiểu phạm vi tác động. Không tắt bảo vệ toàn máy chỉ để chạy một môi trường ảo.

### 5.7. Lỗi quyền khi ứng dụng truy cập dữ liệu

Nếu import được nhưng đọc cấu hình hoặc ghi kết quả thất bại, tiếp tục kiểm tra đường dẫn dữ liệu và tài khoản chạy. Với dịch vụ WSGI/ASGI hay tác vụ nền:

- Mã nguồn và môi trường Python thường chỉ cần quyền đọc và thực thi phù hợp.
- Thư mục log, upload, cache hoặc dữ liệu tạm mới là các vị trí cần quyền ghi có kiểm soát.
- Thư mục làm việc của dịch vụ có thể khác terminal, khiến `./data` trỏ sang nơi khác.
- Tài khoản dịch vụ không mặc nhiên đọc được thư mục home cá nhân của người triển khai.

Không giải quyết bằng cách cho tiến trình web quyền quản trị. Chọn thư mục dữ liệu phù hợp, thiết lập quyền cho đúng tài khoản và để mã nguồn tách khỏi dữ liệu có thể ghi.

## 6. Ba tình huống chẩn đoán hoàn chỉnh

### Tình huống A: Đã cài Requests nhưng ứng dụng CLI vẫn lỗi

**Dữ kiện:**

```text
pip --version
→ pip 24.x from /usr/local/lib/python3.x/site-packages/pip (python 3.x)

python -c "import sys; print(sys.executable)"
→ /home/linh/projects/report-cli/.venv/bin/python

python app.py
→ ModuleNotFoundError: No module named 'requests'
```

**Suy luận:** Lệnh pip độc lập không thuộc môi trường đang chạy ứng dụng. Chưa có bằng chứng mã nguồn sai.

**Sửa trong môi trường dự án:**

```bash
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -c "import requests; print(requests.__file__)"
./.venv/bin/python app.py
```

Ví dụ này giả định `requirements.txt` của dự án đã khai báo Requests. Nếu dự án dùng quy trình khác, cài theo khai báo đã chọn thay vì bổ sung một thư viện tùy ý rồi bỏ quên cập nhật phụ thuộc.

**Tiêu chí đạt:** Module được import từ `.venv`, ứng dụng chạy qua thao tác từng thất bại và quy trình kiểm thử của dự án đạt. Không cần gỡ Requests khỏi Python toàn cục nếu chưa biết môi trường đó phục vụ việc gì.

### Tình huống B: Không kích hoạt được môi trường trên Windows

**Dữ kiện:**

- `.venv\Scripts\python.exe` tồn tại.
- Chạy `Activate.ps1` bị execution policy từ chối.
- Máy được tổ chức quản lý.

**Suy luận:** Đây là việc chạy script PowerShell bị chặn, chưa phải bằng chứng môi trường Python hỏng.

**Thử không cần kích hoạt:**

```powershell
.\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pytest
```

Lệnh cuối áp dụng khi dự án có pytest. Nếu hai lệnh đầu thành công, có thể làm việc với interpreter rõ ràng mà không thay chính sách bảo mật toàn máy.

**Tiêu chí đạt:** Interpreter và pip đều thuộc `.venv`; lệnh chạy hoặc kiểm thử dùng đúng môi trường. Không lấy việc prompt chưa có `(.venv)` làm lý do kết luận thất bại.

### Tình huống C: Dịch vụ web lỗi dù terminal chạy được

**Dữ kiện:**

- Người triển khai chạy ứng dụng thành công bằng `.venv/bin/python`.
- Dịch vụ báo thiếu module hoặc không ghi được log.
- Dịch vụ chạy bằng tài khoản riêng.

**Suy luận theo hai nhánh:**

1. Nếu lỗi thiếu module, kiểm tra executable trong cấu hình khởi chạy dịch vụ. Cấu hình phải trỏ tới interpreter hoặc executable server đúng môi trường, không trông chờ shell tương tác đã kích hoạt trước đó.
2. Nếu lỗi ghi log, kiểm tra đường dẫn log và quyền của tài khoản dịch vụ. Cài lại package không sửa được lỗi ghi dữ liệu.

**Cách kiểm chứng:** Thu thập `sys.executable`, thư mục làm việc và đường dẫn lỗi từ đúng ngữ cảnh dịch vụ. Nếu thêm log chẩn đoán tạm thời, không ghi biến môi trường hoặc thông tin bí mật hàng loạt. Sau khi chỉnh cấu hình, khởi động lại hoặc triển khai lại theo quy trình của hệ thống rồi kiểm tra đúng chức năng từng lỗi.

**Tiêu chí đạt:** Dịch vụ dùng đúng môi trường và chỉ có quyền cần thiết trên đúng thư mục dữ liệu. Terminal cá nhân chạy được không phải bằng chứng đủ cho dịch vụ.

## 7. Sản phẩm mẫu: CLI ghi báo cáo môi trường

### Bối cảnh và đầu vào

Nhóm phát triển có một CLI nhỏ cần Requests. Trên máy Linux, pip toàn cục đã có Requests nhưng `.venv` mới của dự án chưa có; trên Windows, một thành viên không chạy được script kích hoạt. Cả hai cần cùng một sản phẩm: tạo `data/env-report.json` chứa interpreter và vị trí thư viện thực sự được nạp, không gọi mạng và không cần quyền quản trị.

Trong **thư mục dự án thử nghiệm mới có quyền ghi**, tạo hai tệp dưới đây và thư mục `data`. Đây là bài kiểm chứng cài/chạy đúng môi trường, không phải công cụ sửa quyền tự động. Tệp `requirements.txt` tối thiểu:

```text
requests
```

Khai báo trên phục vụ bài thử ngắn; khi đưa vào dự án phát hành, dùng phiên bản hoặc tệp khóa phụ thuộc đã được nhóm kiểm thử, không coi một phụ thuộc chưa khóa là bản build tái lập hoàn chỉnh.

Tệp `env_report.py` hoàn chỉnh:

```python
import argparse
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description="Ghi báo cáo môi trường Python")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "data" / "env-report.json",
    )
    args = parser.parse_args()
    print(f"Interpreter: {sys.executable}")

    try:
        import requests
    except ImportError as exc:
        print(f"Import thất bại: {exc}", file=sys.stderr)
        return 2

    report = {
        "executable": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "cwd": str(Path.cwd()),
        "requests_file": getattr(requests, "__file__", None),
        "requests_version": getattr(requests, "__version__", None),
    }
    if report["requests_version"] is None:
        print(
            f"Module Requests không có phiên bản; kiểm tra {report['requests_file']}",
            file=sys.stderr,
        )
        return 2

    try:
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except FileExistsError:
        print("Tệp đích đã tồn tại; chọn --output khác để không ghi đè.", file=sys.stderr)
        return 4
    except PermissionError as exc:
        print(f"Không có quyền tạo báo cáo: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"Không ghi được báo cáo: {exc}", file=sys.stderr)
        return 3

    print(f"Đã ghi: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Cài, chạy và nghiệm thu đầu-cuối

Linux/macOS, sau khi kiểm tra `python3` là interpreter nền phù hợp và `.venv` chưa tồn tại:

```bash
python3 -m venv .venv
mkdir -p data
./.venv/bin/python -m pip --version
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python env_report.py
./.venv/bin/python -m pip check
cat data/env-report.json
```

Windows PowerShell, với `python` nền đã được kiểm tra và `.venv` chưa tồn tại:

```powershell
python -m venv .venv
New-Item -ItemType Directory -Force .\data | Out-Null
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe env_report.py
.\.venv\Scripts\python.exe -m pip check
Get-Content .\data\env-report.json
```

Chỉ tiếp tục sang bước sau nếu bước trước thành công. Trước khi cài đúng, một môi trường sạch chưa có Requests sẽ in interpreter rồi kết thúc với mã `2`; việc này không tạo báo cáo. Sau khi cài đúng, chương trình trả mã `0` và tạo JSON có đủ sáu khóa trong `report`: `executable` và `prefix` chỉ vào `.venv` của dự án, `requests_file` chỉ vào thư viện mong muốn, `requests_version` có giá trị, `cwd` phản ánh thư mục chạy thực tế. Đường dẫn và phiên bản cụ thể phụ thuộc máy, không so sánh chúng với một chuỗi cố định trong tài liệu. Có thể xem mã thoát ngay sau lệnh chạy qua `echo $?` trên Bash hoặc `$LASTEXITCODE` trên PowerShell.

### Phân tích thiết kế và các nhánh biên

1. **Một interpreter cho cài và chạy:** Các lệnh `-m pip` và CLI cùng đi qua `.venv`, loại bỏ việc shell chọn riêng một pip toàn cục. Không cần kích hoạt nên trường hợp PowerShell chặn `Activate.ps1` vẫn dùng được.
2. **Nạp thư viện thật và lưu bằng chứng:** Chương trình import Requests trước khi ghi kết quả, khác với chỉ hỏi `pip show`. Vị trí module và phiên bản giúp phát hiện lệch môi trường hoặc tên tệp cục bộ che thư viện; chúng vẫn cần được người đọc đối chiếu, không phải chứng nhận tự động rằng toàn bộ phụ thuộc an toàn.
3. **Đường dẫn mặc định neo theo tệp mã:** Báo cáo mặc định nằm dưới thư mục chứa script, tránh việc đổi thư mục làm việc khiến `./data` âm thầm trỏ sang chỗ khác. Nếu truyền `--output` tương đối thì đường dẫn đó lại được tính theo thư mục làm việc; cần chủ động kiểm tra `cwd`.
4. **Không ghi đè và không tự nâng quyền:** Chế độ `x` bảo vệ báo cáo cũ. Chạy lần hai với cùng đích trả mã `4`; chọn `--output data/env-report-second.json` thay vì xóa dữ liệu chưa xem. Nếu thiếu thư mục cha, ổ đĩa chỉ đọc hoặc không có quyền ghi, mã `3` yêu cầu sửa đúng đường dẫn/quyền hoặc chọn thư mục dữ liệu được cấp phép, không chạy lại với Administrator.

Một import có thể thất bại vì phụ thuộc con, không chỉ vì thiếu chính Requests; hãy đọc thông báo lỗi đầy đủ trước khi cài thêm. Lỗi khác phát sinh bên trong module có thể còn đưa ra traceback, cần điều tra thay vì che đi. Nếu ghi bị gián đoạn, tệp đích có thể đã được tạo một phần; kiểm tra nội dung rồi dùng tên mới, không coi việc tệp tồn tại là thành công. Khi đưa mô hình này vào dịch vụ web, cấu hình riêng thư mục dữ liệu được cấp quyền thay vì trông chờ mã nguồn được phép ghi.

## 8. Khi nào nên tạo lại môi trường?

Nên cân nhắc tạo môi trường mới khi:

- Môi trường đã được sao chép hoặc di chuyển và CLI trỏ về vị trí cũ.
- Không còn biết package nào được cài thủ công hoặc bởi công cụ nào.
- Môi trường có quyền sở hữu không phù hợp và toàn bộ phụ thuộc có thể cài lại từ khai báo.
- Python nền đã bị gỡ hoặc thay đổi làm môi trường không còn hoạt động.

Quy trình an toàn:

1. Xác định interpreter nền và phiên bản mà dự án yêu cầu.
2. Giữ nguyên môi trường cũ để đối chiếu nếu còn cần điều tra.
3. Tạo môi trường mới, chẳng hạn `.venv-rebuild`, bằng tài khoản đúng.
4. Cài từ tệp phụ thuộc hoặc quy trình khóa phụ thuộc của dự án. Không mặc định chép toàn bộ trạng thái lỗi từ môi trường cũ.
5. Chạy kiểm thử và chạy thử ứng dụng bằng interpreter mới.
6. Cập nhật IDE, cấu hình dịch vụ hoặc CI sang môi trường đã kiểm chứng.
7. Chỉ loại bỏ môi trường cũ sau khi xác nhận nó không chứa mã nguồn, dữ liệu hay tài nguyên cần giữ.

Không cần tạo lại môi trường nếu nguyên nhân chỉ là một terminal đang gọi sai đường dẫn. Chọn lại đúng interpreter là thay đổi nhỏ hơn và dễ kiểm chứng hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `pip install` báo thành công nhưng ứng dụng vẫn thiếu module | `pip` và `python` được phân giải độc lập, package nằm ngoài môi trường chạy | In `sys.executable`, dùng chính đường dẫn đó gọi `-m pip --version` và `-m pip install -r requirements.txt`, rồi import lại |
| Thêm `site-packages` vào `PATH` để chữa import | `PATH` chọn executable, không bổ sung đường dẫn import; lỗi không được giải quyết | Chọn đúng interpreter trước, kiểm tra `sys.path` và vị trí module; cài phụ thuộc vào môi trường đó thay vì sửa nhầm biến |
| Tin prompt `(.venv)` dù IDE hoặc dịch vụ vẫn lỗi | Tiến trình khác không thừa hưởng kích hoạt của terminal; đang chạy Python khác | In `sys.executable` ngay trong ngữ cảnh lỗi, cấu hình interpreter/đường dẫn server của chính ngữ cảnh đó |
| Cài đi cài lại Requests nhưng `requests.__file__` vẫn trỏ vào dự án | Tệp `requests.py` cục bộ che thư viện, có thể gây lỗi import vòng hoặc thiếu thuộc tính | Đổi tên tệp cục bộ, sửa import liên quan và khởi động lại tiến trình; đối chiếu `__file__` lần nữa |
| Dùng `sudo pip`, Administrator hoặc cờ vượt bảo vệ khi cài bị chặn | Đang ghi vào Python hệ thống hoặc môi trường do hệ điều hành quản lý; có thể phá thư viện dùng chung | Tạo môi trường dự án mới trong thư mục có quyền ghi, cài qua interpreter của môi trường mới theo chính sách máy |
| Tắt execution policy toàn máy vì không chạy được `Activate.ps1` | Nhầm chặn script kích hoạt với lỗi Python; hạ bảo vệ không cần thiết | Gọi `.\.venv\Scripts\python.exe` trực tiếp; giữ chính sách tổ chức và chỉ đổi chính sách khi có thẩm quyền |
| Chạy web service với quyền quản trị để sửa lỗi ghi log | Tài khoản dịch vụ hoặc đường dẫn dữ liệu sai; quyền quá rộng tăng hậu quả khi ứng dụng có lỗi | Đọc đường dẫn và tài khoản trong lỗi, cấp quyền đúng thư mục log/dữ liệu hoặc đổi đường dẫn được phép ghi; không cấp quyền ghi cho toàn bộ mã nguồn |
| Sao chép `.venv` rồi sửa tay từng lệnh CLI bị hỏng | Script có thể chứa đường dẫn interpreter cũ; sửa một lệnh chưa sửa hết môi trường | Tạo môi trường mới bằng Python nền đúng, cài từ khai báo phụ thuộc và cập nhật cấu hình chạy sau khi kiểm thử |

## Bài thực hành

### Bài 1. Phân loại nguyên nhân

Với mỗi trường hợp, xác định nhóm lỗi chính, bằng chứng cần kiểm tra tiếp và một cách sửa không tăng quyền tùy tiện.

**A.** `pip show requests` thấy package ở Python toàn cục. `sys.executable` của ứng dụng nằm trong `.venv`. Ứng dụng báo thiếu `requests`.

**B.** PowerShell báo không được chạy `Activate.ps1`, nhưng gọi `.venv\Scripts\python.exe --version` thành công.

**C.** `python -m pip install` bị từ chối vì `externally-managed-environment`.

**D.** `python -m pip show requests` trả về thư viện trong `.venv`, nhưng `requests.__file__` trỏ đến `requests.py` trong thư mục mã nguồn dự án.

**E.** Terminal dùng `.venv` chạy server thành công. Dịch vụ dùng `/usr/bin/python3` và báo thiếu module ứng dụng cần.

**F.** Ứng dụng import đủ thư viện, nhưng ghi `/srv/app-data/export.csv` bị từ chối dưới tài khoản dịch vụ.

### Bài 2. Viết quy trình kiểm tra có thể bàn giao

**Dữ kiện:** Dự án `report-cli` có `app.py`, `requirements.txt` khai báo Requests và một `.venv` đã tạo. Terminal chạy được nhưng IDE báo thiếu `requests`; chưa biết IDE chọn Python nào. Không cần đoán phiên bản hoặc đường dẫn tuyệt đối trên máy khác.

**Đầu ra:** Viết biên bản kiểm tra gồm các lệnh/đoạn mã cần chạy và vị trí chạy chúng để ghi lại:

- Thư mục chạy lệnh.
- Lệnh tạo môi trường và interpreter nền được chọn.
- Đường dẫn interpreter thực tế từ `sys.executable`.
- Đường dẫn pip từ `<interpreter> -m pip --version`.
- Vị trí một thư viện mà dự án dùng.
- Lệnh chạy hoặc kiểm thử qua chính interpreter đó.
- Vị trí dữ liệu cần ghi và tài khoản chạy, nếu có.

Thêm một đối chiếu interpreter trong IDE với terminal và tiêu chí xác nhận sau khi sửa. Nếu chưa thu thập được kết quả thực tế, để trường kết quả là “chưa thu thập”, không tự bịa đường dẫn.

Không cố tình gây lỗi bằng cách sửa quyền hệ thống hoặc gỡ Python. Có thể thực hành việc lệch môi trường bằng hai môi trường ảo riêng trong thư mục thử nghiệm, chỉ cài thư viện cần thiết vào một môi trường rồi so sánh. Chỉ xóa các môi trường thử nghiệm sau khi xác nhận chúng không chứa dữ liệu cần giữ.

### Bài 3. Xử lý biên mà không hạ bảo vệ

**Dữ kiện:** Trên Windows, `Activate.ps1` bị execution policy chặn. Đường dẫn `.venv\Scripts\python.exe` hoạt động và đã có Requests. Với sản phẩm mẫu, thư mục `data` tồn tại và đã có một báo cáo hợp lệ ở `data\env-report.json`. Người học không có quyền thay đổi chính sách tổ chức.

**Đầu ra:** Viết lệnh kiểm tra pip và lệnh tạo báo cáo thứ hai mà không kích hoạt môi trường, không ghi đè báo cáo cũ. Dự đoán mã thoát nếu quên đổi tên đích. Nêu bằng chứng cần đọc nếu chọn thư mục khác rồi gặp `PermissionError`.

### Bài 4. Thiết kế phương án khôi phục dịch vụ

**Dữ kiện:** Dịch vụ Linux `report-api` chạy bằng tài khoản `report-svc`, hiện gọi `/usr/bin/python3`. Môi trường `/srv/report-api/.venv` bị sao chép từ máy khác. Mã nguồn và `requirements.txt` ở `/srv/report-api` chỉ cho dịch vụ đọc; log ghi tại `/var/lib/report-api/logs`, hiện tài khoản dịch vụ không có quyền ghi. Người triển khai có một khu vực staging được cấp quyền để tạo môi trường mới; thay đổi ACL production phải qua quản trị viên.

**Đầu ra:** Đề xuất trình tự 5–7 bước bao phủ tạo môi trường mới, cài phụ thuộc, kiểm thử, cập nhật cấu hình interpreter, yêu cầu quyền log đúng phạm vi, kiểm chứng dưới tài khoản dịch vụ và khả năng quay lại cấu hình cũ. Chỉ rõ hai điều kiện phải đạt trước khi khởi động lại dịch vụ và những thay đổi không được tự thực hiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho bài 1–4</summary>

**Bài 1.** Các trường hợp được tách theo bằng chứng, không theo cảm giác “Python bị hỏng”:

| Trường hợp | Nhận định chính | Bằng chứng cần kiểm tra tiếp | Hành động phù hợp |
|---|---|---|---|
| A | Cài khác môi trường chạy | Đường dẫn từ `.venv` gọi `-m pip --version` và `-m pip show requests` | Dùng Python của `.venv` gọi pip và cài theo khai báo dự án |
| B | Chính sách chạy script PowerShell, không phải Python hỏng | Gọi trực tiếp interpreter để xem `sys.executable` và pip | Gọi interpreter trực tiếp; không cần hạ chính sách toàn máy |
| C | Môi trường do công cụ ngoài quản lý | Interpreter hiện tại và thông báo hướng dẫn của bản phân phối | Tạo môi trường riêng hoặc dùng cơ chế quản lý được quy định |
| D | Module cục bộ che thư viện đã cài | Đường dẫn module sau khi đổi tên và khởi động lại | Đổi tên xung đột, khởi động lại tiến trình và kiểm tra vị trí import |
| E | Dịch vụ chọn sai interpreter so với môi trường chạy được | Cấu hình khởi chạy và `sys.executable` trong dịch vụ | Sửa đường dẫn khởi chạy và kiểm chứng trong ngữ cảnh dịch vụ |
| F | Lỗi quyền dữ liệu, không phải lỗi cài package | Tài khoản dịch vụ, quyền đích và quyền đi qua thư mục cha | Kiểm tra tài khoản, thư mục cha và quyền ghi đúng phạm vi |

**Bài 2.** Trong terminal của `report-cli`, ghi thư mục hiện tại và chạy lệnh in `sys.executable`, `sys.prefix`, `sys.base_prefix`; tiếp theo dùng đường dẫn interpreter thu được gọi `-m pip --version`, `-m pip show requests` và `-c "import requests; print(requests.__file__)"`. Trong cấu hình chạy IDE, cho chạy đoạn kiểm tra `sys.executable` tương tự, thay vì suy từ terminal tích hợp. Ghi interpreter nền và lệnh tạo môi trường từ quy trình dự án nếu có bằng chứng; chưa có thì ghi rõ chưa thu thập. Nếu hai interpreter khác nhau, chọn lại `.venv` cho cấu hình IDE rồi chạy `app.py` cùng kiểm thử liên quan. Ghi rõ đường dẫn dữ liệu/tài khoản khi ứng dụng có truy cập dữ liệu. Biên bản đạt phải cho người khác trả lời được “Python nào, pip nào, package ở đâu, chạy bằng tài khoản nào?”; chỉ ghi “đã activate và cài thư viện” chưa chứng minh đã sửa đúng tiến trình.

**Bài 3.** Từ thư mục dự án chạy:

```powershell
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe env_report.py --output .\data\env-report-second.json
$LASTEXITCODE
```

Giả định tên thứ hai chưa tồn tại và thư mục có quyền ghi, mã thoát là `0`. Nếu không truyền `--output`, đích mặc định đã tồn tại nên mã thoát là `4`, không ghi đè. Khi gặp `PermissionError`, xem đường dẫn trong lỗi, tài khoản chạy, ACL của đích và thư mục cha, cả khả năng tệp bị khóa; không đổi execution policy vì nó không phải nguyên nhân của thao tác ghi này.

**Bài 4.** Một phương án 7 bước:

1. Lưu cấu hình khởi chạy cũ, ghi lệnh từng lỗi và thống nhất cửa sổ thay đổi; không xóa `.venv` cũ hay dữ liệu để còn đối chiếu.
2. Chọn Python nền đúng yêu cầu dự án, tạo môi trường mới ngay tại vị trí triển khai cuối đã được cấp phép bằng tài khoản triển khai phù hợp. Nếu staging không phải vị trí cuối, dùng nó để kiểm thử, sau đó tạo lại ở vị trí cuối, không sao chép `.venv`.
3. Dùng interpreter mới cài từ `requirements.txt` hoặc tệp khóa đã phê duyệt, kiểm tra pip và đường dẫn module, chạy kiểm thử trong staging.
4. Yêu cầu quản trị viên cấp đúng quyền cần thiết cho `report-svc` trên `/var/lib/report-api/logs` và quyền đi qua thư mục cha; giữ mã nguồn/môi trường không cho dịch vụ ghi. Không tự `chmod -R 777` hay đổi ACL vượt thẩm quyền.
5. Chuẩn bị cấu hình khởi chạy trỏ đến executable server hoặc interpreter mới bằng đường dẫn rõ ràng, xác định thư mục làm việc và đường dẫn log. Trước khi khởi động lại phải đạt **hai điều kiện**: import/kiểm thử bằng môi trường mới thành công; tài khoản dịch vụ có thể truy cập môi trường và ghi log đúng đích sau thay đổi được phê duyệt.
6. Theo quy trình vận hành, áp dụng cấu hình và khởi động lại, kiểm tra interpreter trong ngữ cảnh dịch vụ, chức năng từng lỗi và việc ghi log thật. Không ghi hàng loạt biến môi trường hoặc bí mật khi chẩn đoán.
7. Nếu kiểm chứng không đạt, khôi phục cấu hình trước thay đổi theo kế hoạch đã thống nhất, ghi rõ cấu hình cũ vốn cũng có lỗi để không tuyên bố dịch vụ đã khỏe; giữ môi trường mới và bằng chứng cho lần sửa tiếp. Chỉ dọn môi trường cũ sau khi xác nhận không còn được dùng và không chứa dữ liệu cần giữ.

Thứ tự này tách lỗi interpreter khỏi lỗi quyền log; cài thêm package không thể tự cấp quyền ghi dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Thêm `site-packages` vào `PATH` có làm một Python khác import được thư viện không? Vì sao?
2. Vì sao `python -m pip` đáng tin hơn gọi `pip` độc lập, và nó vẫn có thể sai ở điểm nào?
3. Dấu `(.venv)` trên prompt chứng minh được gì về notebook kernel hoặc dịch vụ đang chạy?
4. `pip show requests` đúng vị trí nhưng import vẫn sai thì `requests.__file__` giúp phân biệt trường hợp nào?
5. `externally-managed-environment` khác lỗi quyền tệp thông thường ở điểm nào, và hướng xử lý mặc định là gì?
6. Vì sao `pip check` thành công vẫn chưa đủ để kết luận ứng dụng đã được sửa?
7. Dịch vụ đọc được mã nguồn nhưng không ghi được log thì nên cấp thêm quyền cho đối tượng nào, và vì sao không chạy cả dịch vụ bằng Administrator/root?

<details>
<summary>Mở đáp án cho câu hỏi 1–7</summary>

1. **Không.** `PATH` giúp shell tìm executable, còn import dùng `sys.path` của tiến trình Python. Cần chọn đúng interpreter và cài phụ thuộc vào môi trường của nó, không thêm đường dẫn thư viện vào biến chọn chương trình.
2. Nó gắn pip với chính interpreter đang gọi, tránh việc tên `pip` trỏ nơi khác. Nếu bản thân `python` đã là interpreter sai thì vẫn cài nhầm; phải kiểm tra `sys.executable` hoặc gọi đường dẫn rõ ràng trước.
3. Nó chỉ gợi ý shell đó đã được chỉnh prompt/kích hoạt. Kernel và dịch vụ là tiến trình khác nên cần kiểm tra interpreter ngay trong từng tiến trình, không suy từ prompt.
4. Nó cho thấy module thực sự được nạp từ đâu, có thể là `requests.py` cục bộ thay vì thư viện trong `.venv`. Metadata distribution đã cài không quyết định mọi ưu tiên của đường dẫn import.
5. Đây là chính sách đánh dấu môi trường được công cụ bên ngoài quản lý, không nhất thiết do thiếu bit quyền ghi. Mặc định dùng `venv` cho ứng dụng hoặc cơ chế quản lý hệ điều hành theo chính sách, không vượt hàng rào để ép pip ghi vào hệ thống.
6. Nó kiểm tra quan hệ phụ thuộc đã khai báo trong môi trường được gọi, không xác nhận mọi import, đường dẫn dữ liệu, quyền truy cập hay cấu hình chạy của ứng dụng. Phải chạy lại đúng thao tác lỗi và các kiểm thử liên quan trong ngữ cảnh thật.
7. Cấp quyền ghi cần thiết cho đúng tài khoản dịch vụ trên thư mục log và quyền truy cập thư mục cha, sau khi xác minh đích. Tăng quyền toàn tiến trình mở rộng phạm vi tổn hại nếu ứng dụng có lỗi, trong khi nguyên nhân chỉ là quyền ở một vị trí dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Đã chạy kiểm tra trong đúng terminal, IDE, kernel, container hoặc dịch vụ gặp lỗi.
- [ ] `sys.executable` trỏ đến interpreter dự định dùng.
- [ ] Lệnh pip được gọi qua interpreter đó và cài vào môi trường mong muốn.
- [ ] Tên distribution và tên module import đã được phân biệt.
- [ ] Vị trí module thực tế không bị tệp cục bộ hoặc đường dẫn ngoài dự kiến che khuất.
- [ ] Đường dẫn dữ liệu và quyền của tài khoản chạy đã được kiểm tra nếu có lỗi truy cập.
- [ ] Không dùng quyền quản trị, quyền ghi toàn cục hoặc cờ bỏ hàng rào bảo vệ như cách sửa mặc định.
- [ ] Đã chạy lại đúng thao tác từng thất bại và các kiểm thử liên quan.
- [ ] Các cấu hình khởi chạy và khai báo phụ thuộc đã phản ánh cách chạy đã kiểm chứng.
- [ ] Với CLI mẫu, đã kiểm tra nhánh đích tồn tại không ghi đè và nhánh lỗi ghi không báo thành công.

Điểm mấu chốt là sửa theo bằng chứng: **lỗi tên lệnh thì kiểm tra cách shell chọn executable; lỗi import thì kiểm tra interpreter và vị trí module; lỗi truy cập thì kiểm tra thao tác, đường dẫn và tài khoản**. Càng giữ môi trường dự án tách biệt và cách gọi interpreter rõ ràng, ứng dụng càng dễ tái tạo khi chuyển từ máy phát triển sang CI, tác vụ nền hoặc máy chủ web.

## Tài liệu tham khảo

- [Python: venv — Creation of virtual environments](https://docs.python.org/3/library/venv.html): Tra cách tạo môi trường, khác biệt giữa kích hoạt và gọi interpreter trực tiếp, cùng giới hạn khi di chuyển môi trường.
- [pip: User Guide](https://pip.pypa.io/en/stable/user_guide/): Tra cách gọi pip qua interpreter và cài package theo khai báo của dự án.
- [Python: The initialization of the sys.path module search path](https://docs.python.org/3/library/sys_path_init.html): Tra thứ tự hình thành đường dẫn tìm module và tác động của biến môi trường, thư mục script, môi trường ảo.
- [Python Packaging: Externally Managed Environments](https://packaging.python.org/en/latest/specifications/externally-managed-environments/): Tra ý nghĩa môi trường được quản lý bên ngoài và lý do dùng môi trường ảo thay vì ghi đè Python hệ thống.
- [Microsoft Learn: about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): Tra phạm vi, chính sách và ràng buộc khi PowerShell từ chối chạy script kích hoạt.
