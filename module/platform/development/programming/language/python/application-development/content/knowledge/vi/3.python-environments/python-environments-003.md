# Phân biệt Python toàn hệ thống, môi trường ảo và môi trường của công cụ

> **Trọng tâm bài học:** Phân biệt Python nền, môi trường của dự án và môi trường chạy công cụ bằng trình thông dịch và tập gói thực tế, không chỉ bằng tên thư mục. **Nguyên tắc cốt lõi:** Cài phụ thuộc và khởi chạy ứng dụng bằng cùng một Python đã xác minh; kích hoạt shell chỉ là tiện ích chọn lệnh, không phải bằng chứng cho mọi tiến trình trên máy.

## Mục tiêu học tập

- Phân loại được Python nền, Python hệ điều hành, môi trường dự án và môi trường công cụ trong một cấu hình có nhiều bản cài.
- Tạo và gọi trực tiếp một môi trường `venv` mà không phụ thuộc vào việc kích hoạt shell.
- Đối chiếu `sys.executable`, hai prefix và vị trí `pip` để phát hiện bước cài và bước chạy lệch nhau.
- Chọn nơi cài phụ thuộc ứng dụng, công cụ kiểm thử và công cụ quản lý dự án theo vai trò của chúng.
- Thiết kế cách khởi chạy CLI, IDE hoặc tác vụ nền dùng đúng môi trường và tái tạo được trên máy khác.

Khi gõ `python`, `pip`, `pytest` hoặc `poetry`, ta có thể đang gọi các chương trình thuộc những môi trường khác nhau. Một thư viện đã được cài thành công không có nghĩa mọi tiến trình Python trên máy đều import được thư viện ấy. Muốn phát triển, kiểm thử và triển khai ứng dụng ổn định, cần xác định **trình thông dịch nào chạy ứng dụng, phụ thuộc nằm ở đâu và ai quản lý môi trường đó**.

Bài này thuộc phần **Môi trường Python** của nội dung xây dựng và phát hành ứng dụng Python. Trọng tâm là phân biệt ba phạm vi: Python dùng chung trên máy, môi trường ảo của dự án và môi trường chạy công cụ phát triển. Sự phân biệt này áp dụng cho cả công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tiến trình xử lý tác vụ nền.

## 1. Mô hình tư duy: môi trường không chỉ là một tên thư mục

Một môi trường chạy Python có ít nhất các thành phần sau:

- **Trình thông dịch**: chương trình thực thi mã Python, chẳng hạn một tệp `python` hoặc `python.exe` cụ thể.
- **Thư viện chuẩn và cấu hình runtime**: các thành phần đi cùng bản cài Python.
- **Đường tìm module**: danh sách vị trí Python dùng để tìm mã khi gặp `import`; có thể xem qua `sys.path`.
- **Các gói bên thứ ba**: thường nằm trong một hoặc nhiều thư mục `site-packages`.
- **Các lệnh đi kèm gói**: ví dụ `pytest`, một lệnh CLI của ứng dụng hoặc một lệnh chạy máy chủ.

Không nên đồng nhất môi trường với thư mục mã nguồn. Một dự án nằm ở `projects/orders` vẫn có thể được chạy bằng Python toàn hệ thống nếu lệnh khởi chạy chọn nhầm trình thông dịch. Ngược lại, cùng một cây mã nguồn có thể được kiểm thử trong hai môi trường riêng cho hai phiên bản Python khác nhau.

Cũng cần phân biệt:

- **Phiên bản Python**, ví dụ một nhánh Python 3.x cụ thể.
- **Danh tính trình thông dịch**, tức đường dẫn đến chương trình Python thực sự được gọi.
- **Tập phụ thuộc**, tức các gói và phiên bản được cài trong môi trường mà trình thông dịch sử dụng.

Hai lệnh đều báo cùng phiên bản Python vẫn có thể dùng hai tập phụ thuộc khác nhau.

Sơ đồ sau minh họa một máy dùng cùng Python nền để tạo nhiều môi trường. Mũi tên “quản lý” không có nghĩa các gói của công cụ được chia sẻ sang dự án:

```mermaid
flowchart LR
    B["Python nền đã xác minh"] -->|tạo| A["Môi trường dự án orders-api"]
    B -->|tạo| C["Môi trường dự án orders-cli"]
    B -->|tạo| T["Môi trường riêng của công cụ"]
    T -->|cung cấp| M["Lệnh công cụ quản lý"]
    M -->|quản lý phụ thuộc| A
    S["Shell, IDE hoặc dịch vụ"] -->|chọn Python để chạy| A
    A -->|thực thi| R["Tiến trình ứng dụng API"]
```

## 2. Python toàn hệ thống và bản cài nền

### 2.1. “Toàn hệ thống” có hai cách dùng dễ gây hiểu nhầm

Trong hội thoại, “Python toàn hệ thống” thường chỉ Python được gọi ngoài môi trường ảo. Tuy nhiên, cần tách hai trường hợp:

1. **Python do hệ điều hành quản lý**: có thể được tiện ích hệ thống và trình quản lý gói của hệ điều hành sử dụng.
2. **Python nền do người dùng hoặc công cụ cài đặt**: chẳng hạn một bản cài riêng hoặc một bản do công cụ quản lý phiên bản cung cấp.

Trường hợp thứ hai không nhất thiết được cài cho mọi tài khoản trên máy. Trong bài này, **Python nền** là bản cài Python dùng làm cơ sở tạo môi trường ảo; **Python hệ điều hành** là bản thuộc quyền quản lý của hệ điều hành. Không phải mọi Python nền đều là Python hệ điều hành.

Ví dụ, một máy có thể đồng thời có:

- Python của hệ điều hành.
- Python do người dùng cài cho nhu cầu phát triển.
- `.venv` của dự án A tạo từ bản cài phát triển đó.
- `.venv` của dự án B cũng tạo từ cùng bản cài phát triển đó.

Hai môi trường ảo có thể dùng cùng phiên bản Python nhưng cài các phiên bản thư viện khác nhau.

### 2.2. Vì sao không cài mọi thứ vào Python dùng chung?

Giả sử ứng dụng quản lý đơn hàng yêu cầu thư viện `httpx` ở một phiên bản, trong khi một công cụ nội bộ cần một phiên bản không tương thích. Nếu hai bên dùng chung một tập gói, thao tác nâng cấp cho bên này có thể làm hỏng bên kia.

Các rủi ro chính gồm:

- Dự án tác động lẫn nhau khi cài hoặc gỡ phụ thuộc.
- Khó biết gói nào thực sự cần cho một ứng dụng.
- Kết quả kiểm thử bị ảnh hưởng bởi gói đã cài từ trước.
- Can thiệp vào gói Python do hệ điều hành quản lý có thể ảnh hưởng công cụ hệ thống.

Trên một số bản phân phối, môi trường Python nền được đánh dấu là do bên ngoài quản lý. Trình cài gói có thể từ chối thay đổi trực tiếp và báo lỗi liên quan đến `externally-managed-environment`. Đây không phải tín hiệu nên vượt qua bằng quyền quản trị; với phụ thuộc ứng dụng, hướng xử lý thông thường là tạo môi trường riêng.

**Không dùng `sudo pip install httpx` làm cách sửa mặc định.** Nếu một thành phần phải được hệ điều hành quản lý, dùng cơ chế quản lý gói thích hợp của hệ điều hành. Nếu đó là phụ thuộc dự án, cài vào môi trường của dự án.

### 2.3. Cài theo tài khoản người dùng vẫn chưa phải cô lập theo dự án

Cài gói với tùy chọn `--user` thường đưa gói vào vùng dành cho tài khoản hiện tại thay vì vùng cài đặt chung. Điều này giải quyết một số vấn đề quyền ghi nhưng **không tạo ranh giới phụ thuộc riêng cho từng dự án**.

Nhiều dự án do cùng tài khoản chạy vẫn có thể nhìn thấy và phụ thuộc vào tập gói đó. Vì vậy, “không cần quyền quản trị” và “được cô lập theo dự án” là hai tính chất khác nhau.

## 3. Môi trường ảo của dự án

### 3.1. Môi trường `venv` giải quyết vấn đề gì?

Một môi trường tạo bằng `venv` có khu vực cài gói và các chương trình khởi chạy riêng. Theo mặc định, nó không đưa các gói `site-packages` của bản cài nền vào phạm vi sử dụng của mình.

Đây là cách tách phụ thuộc Python giữa các ứng dụng:

```text
Python nền
├── môi trường của orders-cli
│   ├── gói chạy CLI
│   └── công cụ kiểm thử của orders-cli
└── môi trường của orders-api
    ├── framework web
    ├── trình điều khiển cơ sở dữ liệu
    └── máy chủ ASGI
```

Mỗi nhánh có thể được tạo, xóa và cài lại mà không chủ động thay đổi tập gói của nhánh còn lại.

`.venv` chỉ là tên thư mục được dùng phổ biến. Chính cấu trúc và cấu hình môi trường, không phải tên `.venv`, tạo nên môi trường ảo. Công cụ quản lý dự án cũng có thể đặt môi trường trong một thư mục cache ngoài kho mã nguồn.

### 3.2. Bên trong một môi trường có gì?

Cấu trúc cụ thể phụ thuộc nền tảng, nhưng thường có:

| Thành phần | Vai trò |
|---|---|
| `pyvenv.cfg` | Lưu thông tin liên hệ với Python nền và cấu hình môi trường |
| `bin/` trên POSIX hoặc `Scripts/` trên Windows | Chứa Python của môi trường, script kích hoạt và các lệnh được cài vào môi trường |
| Thư mục `site-packages` | Chứa các gói Python cài cho môi trường |

`venv` **không sao chép nguyên một hệ điều hành hoặc toàn bộ runtime thành một máy độc lập**. Một số thành phần được tham chiếu hoặc dùng từ bản cài nền. Vì vậy:

- Không coi môi trường là một hiện vật có thể chuyển nguyên thư mục sang máy khác.
- Sau khi thay đổi hoặc gỡ Python nền, có thể cần tạo lại môi trường.
- Hai môi trường khác nhau vẫn dùng chung nhiều tài nguyên hệ điều hành.

Tùy chọn tạo môi trường cho phép dùng gói hệ thống, chẳng hạn `--system-site-packages`, làm ranh giới phụ thuộc kém độc lập hơn. Chỉ dùng khi có lý do rõ ràng, không dùng như lối tắt để che giấu phụ thuộc còn thiếu.

### 3.3. Cô lập phụ thuộc không đồng nghĩa cô lập bảo mật

Một chương trình chạy trong `venv` vẫn có quyền của tài khoản chạy nó. Nó có thể đọc hoặc ghi các tệp mà tài khoản đó được phép truy cập, kết nối mạng hoặc sử dụng thông tin xác thực được cung cấp cho tiến trình.

`venv` cũng không tự quản lý mọi phụ thuộc bên ngoài Python, ví dụ:

- Máy chủ PostgreSQL.
- Thư viện hệ thống cần cho một phần mở rộng native.
- Trình biên dịch dùng khi xây dựng gói.
- Dịch vụ hàng đợi hoặc trình duyệt mà kiểm thử tích hợp cần gọi.

Nếu ứng dụng cần một môi trường triển khai đầy đủ, phải quản lý thêm các thành phần này. Container và môi trường ảo có thể được dùng cùng nhau; chúng giải quyết các lớp vấn đề khác nhau.

## 4. Môi trường của công cụ phát triển

### 4.1. Công cụ cũng là một ứng dụng

Nhiều công cụ được viết bằng Python và có phụ thuộc riêng. Ví dụ, một công cụ quản lý dự án cần những thư viện để đọc cấu hình, giải phụ thuộc và tải gói. Các thư viện này **không mặc nhiên là phụ thuộc của ứng dụng đang phát triển**.

Có hai vai trò cần tách:

```text
Môi trường chạy công cụ quản lý
    └── công cụ + các thư viện phục vụ chính công cụ
            │ tạo/quản lý/chạy lệnh trong
            ▼
Môi trường của dự án
    └── ứng dụng + thư viện chạy ứng dụng + phụ thuộc phát triển
```

Vì vậy, công cụ quản lý dự án chạy được không chứng minh ứng dụng đã có đủ gói. Ngược lại, ứng dụng chạy được không có nghĩa đã cài công cụ quản lý vào môi trường ứng dụng.

### 4.2. Ví dụ với công cụ được cài qua `pipx`

`pipx` phục vụ trường hợp cài và cung cấp lệnh cho các ứng dụng Python trong những môi trường riêng. Lệnh của công cụ được đưa ra để shell tìm thấy, còn các gói của nó không vì thế trở thành gói dùng chung cho mọi dự án.

Ví dụ về mô hình, không phải yêu cầu cài đặt:

```text
Môi trường riêng của Poetry
├── Poetry
└── các phụ thuộc để Poetry hoạt động

Môi trường orders-api do Poetry quản lý
├── mã ứng dụng
├── framework web
├── trình điều khiển cơ sở dữ liệu
└── pytest
```

Nếu `pytest` chỉ có trong môi trường `orders-api`, chạy nó trong môi trường của Poetry không phải cách kiểm thử đúng dự án. Cần gọi công cụ theo cơ chế chạy lệnh trong môi trường dự án, hoặc dùng trực tiếp Python của môi trường dự án.

Việc một công cụ có lệnh trong `PATH` chỉ cho biết shell có thể tìm thấy lệnh ấy. Nó không cho biết thư viện của công cụ đã được cài vào Python mà ứng dụng đang dùng.

### 4.3. Không phải công cụ nào cũng có một `venv` của riêng nó

“Môi trường của công cụ” là một vai trò kiến trúc, không phải quy tắc rằng mọi công cụ đều có cùng cấu trúc thư mục:

- Có công cụ Python được cài trong một môi trường riêng.
- Có công cụ được cài ngay trong môi trường phát triển của dự án.
- Có công cụ được phân phối dưới dạng chương trình độc lập và không cần một `venv` để tự chạy.
- Có công cụ tạo thêm môi trường tạm thời để xây dựng gói hoặc chạy một lệnh biệt lập.

Cần đọc ý nghĩa của từng lệnh: nó **cài cho chính công cụ**, **cài cho dự án**, hay **chạy trong một môi trường tạm thời**? Không suy luận từ việc cùng dùng một chương trình quản lý.

### 4.4. Công cụ nào nên nằm cùng môi trường với dự án?

Các công cụ cần hiểu mã hoặc import phụ thuộc của dự án thường nên có mặt trong môi trường phát triển tương ứng, ví dụ trình kiểm thử và các plugin của nó. Có thể khai báo chúng trong nhóm phụ thuộc phát triển thay vì đưa tất cả vào tập phụ thuộc chạy production.

Một trình định dạng mã độc lập có thể phù hợp với môi trường công cụ riêng. Tuy nhiên, phiên bản và cấu hình của nó vẫn cần được kiểm soát để cả nhóm có kết quả thống nhất.

Quy tắc thực dụng:

> Tách cách phân phối công cụ khỏi nơi công cụ cần thực thi. Một lệnh được cài riêng vẫn có thể điều phối công việc trong môi trường của dự án.

## 5. So sánh ba phạm vi

| Tiêu chí | Python nền hoặc Python dùng chung | Môi trường ảo của dự án | Môi trường chạy công cụ |
|---|---|---|---|
| Mục đích chính | Cung cấp Python; có thể phục vụ hệ điều hành hoặc nhiều nhu cầu dùng chung | Chạy, phát triển và kiểm thử một ứng dụng với tập phụ thuộc riêng | Chạy một công cụ hoặc một nhóm công cụ |
| Phụ thuộc được cài để phục vụ ai? | Phạm vi bản cài hoặc tài khoản, tùy cách cài | Dự án cụ thể | Chính công cụ |
| Có nên mặc định cài phụ thuộc ứng dụng vào đây? | Không | Có | Không, trừ khi đây cũng là môi trường dự án được chủ động lựa chọn |
| Có thể là nguồn để tạo `venv`? | Có | Không cần tạo môi trường lồng nhau như một thói quen | Tùy thiết kế công cụ; không mặc nhiên coi là Python nền của dự án |
| Có phải ranh giới bảo mật? | Không | Không | Không chỉ vì được cài riêng |
| Cách nhận diện đáng tin cậy | Đường dẫn Python, nguồn quản lý bản cài, cấu hình tiến trình | Python thực tế và cấu hình `venv` | Lệnh được gọi, cách cài công cụ, môi trường thực thi mà công cụ chọn |

Các cột này mô tả **vai trò**, không phải ba loại vật thể tuyệt đối tách biệt. Chẳng hạn, môi trường của một công cụ cài bằng `pipx` cũng là một môi trường ảo, nhưng nó không phải môi trường ảo của ứng dụng đang làm.

## 6. Shell chọn chương trình như thế nào?

### 6.1. `PATH` và việc kích hoạt môi trường

Khi gõ một lệnh không có đường dẫn đầy đủ, shell dùng quy tắc phân giải lệnh của nó, thường có tra cứu `PATH`. Script kích hoạt môi trường điều chỉnh shell hiện tại để ưu tiên thư mục lệnh của môi trường. Nó có thể đồng thời cập nhật dấu nhắc và đặt biến môi trường như `VIRTUAL_ENV`.

Kích hoạt không có nghĩa:

- Thay thế Python trên toàn máy.
- Chuyển tất cả terminal đang mở sang môi trường mới.
- Tự đổi Python trong IDE, notebook, dịch vụ hoặc tác vụ nền.
- Bảo đảm mọi lệnh trần đều thuộc môi trường, nếu shell có alias, hàm hoặc cấu hình khác can thiệp.

`deactivate` chủ yếu hoàn tác thay đổi của script kích hoạt trong shell hiện tại. Nó không gỡ gói và không xóa môi trường.

### 6.2. Không bắt buộc kích hoạt để sử dụng `venv`

Có thể gọi trực tiếp trình thông dịch trong môi trường:

```bash
# POSIX, đứng tại thư mục dự án
.venv/bin/python -m pip --version
.venv/bin/python -m pytest
```

```powershell
# Windows PowerShell, đứng tại thư mục dự án
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pytest
```

Lệnh kiểm thử yêu cầu `pytest` đã được cài trong môi trường. Dùng đường dẫn trực tiếp giúp giảm phụ thuộc vào trạng thái shell, đặc biệt trong CI, cấu hình IDE, tác vụ định kỳ và dịch vụ nền.

### 6.3. Vì sao ưu tiên `python -m pip`?

Một lệnh `pip` trần có thể trỏ đến bản cài khác với lệnh `python` mà ta định dùng. Khi gọi:

```bash
python -m pip install httpx
```

ta yêu cầu **Python được lệnh `python` chọn** chạy module `pip` của nó. Điều này gắn bước cài đặt với trình thông dịch rõ hơn, nhưng vẫn phải kiểm tra `python` có đúng môi trường mong muốn hay không.

Khi cần chắc chắn, dùng đường dẫn Python của môi trường:

```bash
.venv/bin/python -m pip install httpx
```

`python -m pip` không phải cơ chế tự động tìm môi trường dự án. Nếu `python` đang trỏ sai, thao tác vẫn nhắm sai môi trường.

## 7. Quy trình nhỏ: tạo và xác minh môi trường dự án

Ví dụ dưới đây dùng `venv` để thể hiện nguyên lý, không yêu cầu dự án phải kết hợp nhiều công cụ quản lý môi trường. Nếu đã chọn công cụ quản lý dự án, nên dùng nhất quán quy trình của công cụ ấy và kiểm tra Python mà nó thực sự chọn.

### 7.1. Tạo từ một Python nền đã biết

Trên POSIX:

```bash
# Kiểm tra bản Python nền trước khi tạo môi trường
python3 --version
python3 -c "import sys; print(sys.executable)"

# Tạo tại thư mục dự án
python3 -m venv .venv

# Xác minh bằng đường dẫn trực tiếp
.venv/bin/python -m pip --version
.venv/bin/python -c "import sys; print(sys.executable)"
```

Trên Windows PowerShell, nếu máy có Python launcher `py`:

```powershell
py -3 --version
py -3 -c "import sys; print(sys.executable)"
py -3 -m venv .venv

.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
```

Nếu không có `py`, dùng đường dẫn đến Python nền đã cài và kiểm tra. Với dự án yêu cầu một phiên bản Python cụ thể, phải chọn đúng bản đó **trước khi tạo**. Kích hoạt một môi trường không tự đổi phiên bản Python mà môi trường đã được tạo từ đó.

Một số bản phân phối tách thành phần hỗ trợ `venv` thành gói hệ điều hành riêng. Nếu tạo môi trường báo thiếu thành phần, xử lý theo cơ chế của bản phân phối thay vì cài gói ngẫu nhiên vào Python hệ thống.

### 7.2. Kích hoạt nếu muốn dùng lệnh ngắn

```bash
# POSIX với shell tương thích cú pháp này
source .venv/bin/activate
python -c "import sys; print(sys.executable)"
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"
```

Nếu PowerShell không cho chạy script kích hoạt theo chính sách hiện hành, vẫn có thể dùng trực tiếp `python.exe` trong môi trường. Không cần hạ chính sách bảo mật toàn máy chỉ để chạy được Python của dự án.

### 7.3. Cài và kiểm tra đúng nơi

Ví dụ trên POSIX:

```bash
.venv/bin/python -m pip install httpx
.venv/bin/python -c "import httpx; print(httpx.__file__)"
```

Trên Windows, thay phần `.venv/bin/python` bằng `.\.venv\Scripts\python.exe`.

Đường dẫn in ra cho thấy bản module được import thực tế. Nếu dự án có tệp cùng tên `httpx.py`, Python có thể import tệp trong dự án thay vì gói mong đợi. Vì vậy, khi điều tra lỗi, xem vị trí module hữu ích hơn việc chỉ xác nhận “pip báo đã cài”.

Lệnh cài trên chỉ phục vụ minh họa. Trong dự án thật, phụ thuộc cần được khai báo và quản lý cùng mã nguồn bằng cơ chế phù hợp, thay vì chỉ tồn tại dưới dạng các lệnh cài thủ công không được ghi lại.

## 8. Nhận diện môi trường bằng bằng chứng

### 8.1. Tập lệnh chẩn đoán tối thiểu

Chạy bằng chính trình thông dịch mà ứng dụng dự kiến sử dụng:

```python
import os
import sys

print("Python:", sys.executable)
print("Prefix:", sys.prefix)
print("Base prefix:", sys.base_prefix)
print("venv:", sys.prefix != sys.base_prefix)
print("VIRTUAL_ENV:", os.environ.get("VIRTUAL_ENV"))
```

Cách đọc trong phạm vi môi trường chuẩn tạo bằng `venv`:

- `sys.executable` cho biết đường dẫn trình thông dịch đang chạy.
- `sys.prefix` chỉ prefix môi trường đang dùng.
- `sys.base_prefix` chỉ prefix bản cài nền.
- Hai prefix khác nhau là dấu hiệu đang chạy trong `venv`.
- `VIRTUAL_ENV` là dấu vết của việc kích hoạt shell, không phải bằng chứng cuối cùng về trình thông dịch.

Một `venv` vẫn chạy được qua đường dẫn trực tiếp dù không đặt `VIRTUAL_ENV`. Ngược lại, chỉ có biến `VIRTUAL_ENV` không bảo đảm tiến trình Python được gọi đúng. Phép kiểm tra prefix này không nên được dùng làm bộ phân loại cho mọi công nghệ môi trường, chẳng hạn môi trường do Conda quản lý có mô hình riêng.

### 8.2. Xác minh cả bước cài và bước chạy

Dùng cùng Python để xem `pip` và danh sách gói:

```bash
python -m pip --version
python -m pip list
```

Lệnh đầu thường hiển thị vị trí module `pip` cùng phiên bản Python liên quan. Khi gói có vẻ đã cài nhưng không import được, cần so sánh:

1. Python đã dùng để cài gói.
2. Python đang chạy ứng dụng.
3. Đường dẫn của module thực sự được import, nếu import thành công.

Không kết luận chỉ dựa vào tên môi trường trên dấu nhắc. Dấu nhắc là thông tin giao diện và có thể không phản ánh đúng tiến trình đang lỗi.

### 8.3. Phân giải lệnh trong shell

Trên POSIX, có thể dùng:

```bash
command -v python
command -v pip
```

Trên PowerShell:

```powershell
Get-Command python
Get-Command pip
```

Các lệnh này giúp hiểu shell định gọi gì. Sau đó vẫn cần dùng `sys.executable` trong chính tiến trình Python để xác nhận kết quả cuối cùng, đặc biệt khi có wrapper hoặc cấu hình chuyển tiếp.

## 9. Áp dụng vào CLI, web và tác vụ nền

### 9.1. Ứng dụng dòng lệnh

Phân biệt hai tình huống:

- **Đang phát triển CLI**: chạy và kiểm thử trong môi trường dự án, nơi có mã nguồn và phụ thuộc phát triển.
- **Cài CLI để sử dụng như người dùng cuối**: có thể cài ứng dụng vào một môi trường riêng thông qua cơ chế như `pipx`.

Đây có thể là hai bản cài khác nhau. Sửa mã trong checkout không bảo đảm lệnh CLI đã cài cho người dùng sẽ chạy mã mới. Khi kiểm tra, cần xác định lệnh đang trỏ đến bản phát triển hay bản đã đóng gói.

### 9.2. Dịch vụ web WSGI hoặc ASGI

Framework, máy chủ và trình điều khiển cơ sở dữ liệu phải được cài trong môi trường mà tiến trình web sử dụng. Một máy chủ chạy bằng Python khác có thể không import được ứng dụng dù terminal của lập trình viên chạy tốt.

Cấu hình vận hành nên chỉ rõ:

- Chương trình hoặc trình thông dịch được khởi chạy.
- Thư mục làm việc và cách tìm mã ứng dụng.
- Các biến môi trường cần thiết.
- Tập phụ thuộc đã được cài trong môi trường triển khai.

Không dựa vào việc đã chạy `activate` trong một terminal cá nhân để bảo đảm dịch vụ chạy nền cũng dùng môi trường đó. Môi trường ảo cũng không tự chọn cổng mạng, thiết lập kết nối cơ sở dữ liệu hoặc cung cấp thông tin bí mật.

### 9.3. Worker xử lý nền

Một dịch vụ có thể gồm tiến trình API, tiến trình xử lý hàng đợi và lệnh migration. Mỗi tiến trình cần được khởi chạy bằng môi trường phù hợp với phiên bản mã và phụ thuộc của nó.

Tùy cách triển khai, các tiến trình có thể dùng chung một môi trường ứng dụng hoặc có môi trường riêng được dựng nhất quán. Điều quan trọng là không vô tình để API chạy bằng môi trường mới, còn worker hoặc migration chạy bằng Python dùng chung cũ.

### 9.4. IDE và notebook

Terminal tích hợp của IDE, cấu hình chạy chương trình và cấu hình kiểm thử có thể chọn Python độc lập. Kích hoạt môi trường trong terminal không nhất thiết cập nhật mọi cấu hình ấy.

Notebook còn có khái niệm **kernel**: tiến trình thực thi các ô mã. Giao diện notebook có thể chạy trong môi trường công cụ, trong khi kernel cần trỏ đến môi trường dự án. Muốn biết ô mã dùng Python nào, kiểm tra `sys.executable` ngay trong ô mã, không chỉ trong terminal.

## 10. Khả năng tái tạo và đóng gói

Một thư mục `.venv` hoạt động trên máy cá nhân không phải đặc tả đầy đủ của ứng dụng. Nó còn có thể chứa gói thừa, công cụ phát triển hoặc các đường dẫn gắn với máy đó.

Nên quản lý trong kho mã nguồn:

- Yêu cầu về phiên bản Python.
- Khai báo phụ thuộc của ứng dụng.
- Nhóm phụ thuộc phát triển nếu quy trình hỗ trợ.
- Tệp khóa hoặc cơ chế ràng buộc phiên bản thích hợp.
- Hướng dẫn tạo môi trường và khởi chạy ứng dụng.

Thông thường không đưa `.venv` vào Git và không dùng việc chép `.venv` làm quy trình phát hành. Trên CI hoặc môi trường triển khai, tạo môi trường mới từ đầu vào được quản lý rồi cài các phụ thuộc cần thiết.

Tệp khóa hỗ trợ ổn định lựa chọn phiên bản nhưng không làm mọi máy trở nên giống nhau. Hệ điều hành, kiến trúc, phiên bản Python và thư viện native vẫn có thể ảnh hưởng việc cài hoặc chạy. Cần kiểm thử trên điều kiện triển khai mục tiêu.

Cũng không nhầm **môi trường build tạm thời** với môi trường chạy ứng dụng: quá trình xây dựng gói có thể tạo một môi trường riêng để cài các công cụ build. Việc một thư viện có trong môi trường build không bảo đảm nó hiện diện khi người dùng chạy ứng dụng đã cài.

## Sản phẩm mẫu: kiểm chứng môi trường của một dự án API

### Kịch bản và đầu vào

Nhóm phát triển chuẩn bị dự án `orders-api` trên POSIX. Máy có Python nền 3.11 hỗ trợ `venv`, một công cụ quản lý dự án được cài riêng và terminal chưa kích hoạt môi trường nào. Nhóm cần một chương trình chẩn đoán có thể gọi từ terminal hoặc tác vụ nền để kiểm tra **đang chạy trong `venv` và import được `httpx` từ đâu**, trước khi cấu hình máy chủ API.

Dùng thư mục dự án mới, không ghi đè `.venv` đã tồn tại. Chọn `python3` nền sau khi kiểm tra đường dẫn; việc cài gói yêu cầu truy cập kho gói đã được nhóm cho phép. Phiên bản `httpx` dưới đây là đầu vào cố định của ví dụ, không phải tuyên bố về phiên bản mới nhất:

```bash
mkdir orders-api-env-demo
cd orders-api-env-demo
python3 -c "import sys; print(sys.executable); print(sys.version)"
python3 -m venv .venv
.venv/bin/python -m pip install "httpx==0.28.1"
.venv/bin/python -m pip --version
```

Lưu toàn bộ mã sau thành `env_probe.py` ngay trong thư mục `orders-api-env-demo`:

```python
import json
import os
import sys


def main():
    report = {
        "python": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "in_venv": sys.prefix != sys.base_prefix,
        "activation_hint": os.environ.get("VIRTUAL_ENV"),
    }
    if not report["in_venv"]:
        report["error"] = "Hãy chạy bằng Python của môi trường dự án."
        code = 2
    else:
        try:
            import httpx
        except ImportError as exc:
            report["error"] = str(exc)
            code = 3
        else:
            report["module_file"] = httpx.__file__
            report["module_version"] = getattr(httpx, "__version__", None)
            code = 0
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy bằng đường dẫn Python cụ thể, không cần `activate`:

```bash
.venv/bin/python env_probe.py
echo $?
```

**Sản phẩm đầu ra:** chương trình CLI in một đối tượng JSON hoàn chỉnh và trả mã thoát. Kiểm tra kết quả theo hợp đồng sau, thay vì so sánh đường dẫn tuyệt đối giữa hai máy:

| Trường hoặc kết quả | Điều kiện nghiệm thu |
|---|---|
| `python`, `prefix`, `base_prefix` | Xác định được Python đang chạy; `prefix` thuộc `.venv` vừa tạo và khác `base_prefix` |
| `in_venv` | Bằng `true` khi gọi bằng Python của `.venv` |
| `activation_hint` | Có thể là `null` nếu chưa kích hoạt; điều này không làm phép chạy thất bại |
| `module_file` | Trỏ đến bản `httpx` được kỳ vọng trong `site-packages` của dự án; nếu trỏ vào mã nguồn thì phải điều tra che khuất module |
| `module_version` | Bằng `0.28.1` với đúng bản phân phối đã cài cho ví dụ |
| Mã thoát | `0` khi hai bước kiểm tra thành công; `2` khi không chạy trong `venv`; `3` khi import thất bại |

Kết quả này xác minh môi trường chẩn đoán, **không thay thế kiểm thử API hoặc xác nhận rằng dịch vụ triển khai đã dùng cùng Python**. Cấu hình dịch vụ phải chỉ đến Python/máy chủ trong đúng môi trường và được kiểm tra lại ở tiến trình thực tế.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Dùng đường dẫn trực tiếp ở cả bước cài và chạy:** cùng `.venv/bin/python` chọn module `pip` và thực thi chương trình, giảm sai lệch do `PATH`, alias hoặc terminal khác.
2. **Xuất bằng chứng thay vì chỉ in “thành công”:** hai prefix kiểm tra `venv` chuẩn; `module_file` giúp nhận ra trường hợp có tệp `httpx.py` trong dự án. Vị trí module cần được người đọc đối chiếu, không phải chứng nhận tự động rằng gói an toàn hay đủ chức năng.
3. **Tách dấu vết kích hoạt khỏi tiêu chí đạt:** `activation_hint` chỉ để chẩn đoán. Một tác vụ nền không kích hoạt shell vẫn hợp lệ khi đã chọn đúng Python.
4. **Giữ công cụ quản lý ngoài phép kiểm chứng runtime:** công cụ quản lý chạy được không đủ; chương trình được thực thi bằng chính Python dự kiến chạy ứng dụng. Bản ghim trực tiếp giúp lặp lại ví dụ, nhưng chưa khóa toàn bộ phụ thuộc bắc cầu.

**Ngoại lệ 1:** nếu chạy `python3 env_probe.py` bằng Python nền, chương trình trả `2` trước khi thử import. Không sửa bằng cách cài `httpx` toàn hệ thống; gọi lại bằng `.venv/bin/python`.

**Ngoại lệ 2:** nếu `.venv` chưa cài được gói do mạng hoặc kho gói lỗi, import thất bại và chương trình trả `3`. Kiểm tra lỗi cài, cấu hình kho và `.venv/bin/python -m pip --version`, hoàn thành cài vào đúng môi trường rồi chạy lại; không dùng thành công của một công cụ cài riêng để suy ra gói đã có trong dự án. Nếu thông báo chỉ ra phụ thuộc bên trong `httpx`, xử lý phụ thuộc đó theo khai báo dự án thay vì tự động kết luận thiếu chính `httpx`.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `pip` báo đã cài nhưng ứng dụng báo `ModuleNotFoundError` | Bước cài và bước chạy dùng hai Python khác nhau; hoặc tên gói phân phối khác tên module import | Xem `sys.executable`, dùng cùng Python với `-m pip`, kiểm tra tên import đúng |
| `python` đúng môi trường nhưng `pytest` chạy sai | Lệnh `pytest` không nằm trong môi trường, hoặc bị shell phân giải sang nơi khác | Cài phụ thuộc kiểm thử vào môi trường phát triển; gọi `python -m pytest` bằng đúng Python |
| Công cụ quản lý chạy được nhưng ứng dụng không import được thư viện | Đang nhầm môi trường của công cụ với môi trường dự án | Cài phụ thuộc vào môi trường dự án và chạy trong môi trường đó |
| Ứng dụng chạy trong terminal nhưng lỗi trong IDE | IDE chọn interpreter hoặc cấu hình chạy khác | Chọn lại Python cho cả chạy và kiểm thử; xác minh bên trong tiến trình |
| Notebook không thấy gói vừa cài | Kernel và terminal không cùng Python | Xác minh Python trong kernel; chọn hoặc thiết lập kernel của dự án |
| Shell mới không còn môi trường đang dùng trước đó | Kích hoạt chỉ tác động shell trước; terminal mới có thể gọi Python dùng chung | Kích hoạt lại hoặc dùng đường dẫn Python trực tiếp |
| Lỗi môi trường do bên ngoài quản lý | Đang cài vào Python thuộc quyền quản lý khác; thao tác bị chặn để tránh xung đột quản lý gói | Dùng môi trường dự án; không mặc định bỏ qua cơ chế bảo vệ |
| Môi trường lỗi sau khi chuyển thư mục hoặc đổi máy | Đường dẫn và liên hệ với Python nền không còn hợp lệ | Tạo lại từ khai báo phụ thuộc và bản Python phù hợp |

Trước khi xóa hoặc cài lại môi trường, hãy thu thập bằng chứng chọn sai Python. Nếu nguyên nhân là cấu hình IDE hoặc lệnh khởi chạy, cài lại nhiều lần vẫn có thể tái tạo đúng lỗi cũ.

## Bài thực hành

Các đường dẫn trong đề là dữ kiện giả định, không phải yêu cầu truy cập các vị trí đó trên máy học viên. Với bài có lệnh, dùng đường dẫn tương ứng của môi trường tự tạo khi thực hành.

1. **Phân loại phạm vi:** máy có Python hệ điều hành `/usr/bin/python3`, Python nền phát triển `/opt/dev-python/bin/python3`, môi trường `/home/lan/orders/.venv` và môi trường riêng do `pipx` tạo cho Poetry. Dự án cần `httpx`, `pytest`; Poetry có các thư viện nội bộ của nó. Lập bảng nơi cài cho ba nhóm gói này và chỉ ra Python nào nên dùng để tạo `.venv`; nêu một rủi ro nếu gộp cả ba nhóm vào Python hệ điều hành.
2. **Sửa bước cài lệch:** ứng dụng báo `ModuleNotFoundError: No module named 'httpx'`; `sys.executable` là `/home/lan/orders/.venv/bin/python`, nhưng `pip --version` cho thấy module `pip` ở `/usr/lib/python3/site-packages`. Ứng dụng nằm tại `/home/lan/orders/app.py`. Viết ba lệnh dùng đường dẫn cụ thể để xem đúng `pip`, cài `httpx` vào đúng nơi và chạy lại ứng dụng. Giải thích vì sao không cần gỡ gói toàn máy để thử cách sửa này.
3. **Biên kích hoạt giả:** tác vụ nền có `VIRTUAL_ENV=/home/lan/orders/.venv`, nhưng báo `sys.executable=/opt/dev-python/bin/python3` và `sys.prefix == sys.base_prefix`. Môi trường `.venv` vẫn tồn tại và đủ gói. Hãy kết luận tác vụ có chạy trong `venv` chuẩn không; đề xuất lệnh chạy `app.py` cùng thư mục làm việc, rồi nêu hai bằng chứng phải kiểm tra lại trong tiến trình mới.
4. **Thiết kế tái tạo và vận hành:** dự án `orders` có API, worker và lệnh migration; mã và khai báo phụ thuộc đã được chuyển sang máy mới nhưng bản `.venv` cũ không dùng được. API và worker cần cùng nhóm phụ thuộc runtime, kiểm thử cần thêm `pytest`, còn Poetry được phân phối riêng. Lập kế hoạch tối đa sáu bước để tạo môi trường phát triển và triển khai, chọn Python cho ba tiến trình và xác minh chúng. Đầu ra phải chỉ rõ dữ liệu nào lưu trong Git, nhóm gói nào không bắt buộc vào production và cách xử lý khi Python nền thay đổi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Cài `httpx` vào môi trường dự án; cài `pytest` vào môi trường phát triển của dự án, thuộc nhóm phụ thuộc phát triển; giữ thư viện nội bộ Poetry trong môi trường Poetry. Chọn `/opt/dev-python/bin/python3` làm Python nền nếu phiên bản của nó đáp ứng yêu cầu dự án, rồi xác minh đường dẫn trước khi tạo. Python hệ điều hành không phải nơi mặc định cho các gói này vì nâng cấp phụ thuộc ứng dụng có thể tác động công cụ hệ thống và các dự án khác.
2. Ba lệnh tương ứng:

   ```bash
   /home/lan/orders/.venv/bin/python -m pip --version
   /home/lan/orders/.venv/bin/python -m pip install httpx
   /home/lan/orders/.venv/bin/python /home/lan/orders/app.py
   ```

   Lệnh có đường dẫn gắn bước cài với đúng Python đang chạy ứng dụng. Chưa có bằng chứng gói dùng chung cần bị xóa; gỡ nó có thể phá chương trình khác mà không sửa nguyên nhân lệch môi trường. Với dự án thật, cập nhật khai báo phụ thuộc thay vì chỉ giữ lệnh cài thủ công.
3. Không chạy trong `venv` chuẩn: hai prefix bằng nhau và trình thông dịch đang là Python nền. Cấu hình thư mục làm việc `/home/lan/orders`, chạy `/home/lan/orders/.venv/bin/python /home/lan/orders/app.py`. Trong tiến trình mới, xác minh `sys.executable` thuộc `.venv` và `sys.prefix != sys.base_prefix`; có thể xem thêm vị trí module ứng dụng cần. Không coi biến `VIRTUAL_ENV` có sẵn là đủ vì biến đó không quyết định tệp thực thi.
4. Một phương án sáu bước:
   - Lưu phiên bản Python được hỗ trợ, khai báo runtime, nhóm phát triển, tệp khóa/ràng buộc và hướng dẫn dựng/chạy trong Git; không lưu `.venv` như hiện vật phát hành.
   - Chọn và xác minh Python nền trên máy mới; giữ Poetry trong môi trường công cụ của nó, không sao chép gói của Poetry vào ứng dụng.
   - Tạo môi trường phát triển mới, cài runtime và nhóm kiểm thử theo đầu vào đã quản lý; chạy kiểm thử bằng Python của môi trường đó.
   - Tạo môi trường triển khai mới trên nền tảng đích, cài nhóm runtime; chỉ thêm `pytest` nếu quy trình triển khai thực sự cần, không mặc định đưa vào production.
   - Cấu hình API, worker và migration dùng các chương trình thuộc cùng môi trường triển khai; ghi rõ thư mục làm việc và biến cấu hình cần thiết. Xác minh Python trong từng tiến trình, kiểm tra import và chạy kiểm tra chức năng phù hợp.
   - Khi Python nền bị thay hoặc gỡ, tạo lại môi trường từ đầu vào đã quản lý và chạy lại kiểm thử, thay vì sửa đường dẫn thủ công rồi giả định mọi gói còn tương thích.

   Tách môi trường công cụ, phát triển và triển khai như vậy kiểm soát đúng vai trò; cùng mã nguồn không bảo đảm ba tiến trình tự chọn cùng Python.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Một máy phát triển có ba phạm vi:

- Python nền đã được cài một số gói dùng chung.
- Công cụ quản lý dự án được cài trong một môi trường riêng.
- Dự án `orders-api` có môi trường `.venv`, bên trong đã cài `httpx` và `pytest`.

Lập trình viên kích hoạt `.venv` trong terminal A. Terminal B đã mở từ trước và chưa kích hoạt. IDE đang chọn Python nền. Một tác vụ nền gọi một đường dẫn Python cố định thuộc Python nền.

Hãy trả lời:

1. Terminal A có bảo đảm lệnh chạy của IDE dùng `.venv` không?
2. Vì sao terminal B có thể không import được `httpx` dù terminal A import được?
3. Nếu cài một plugin vào môi trường của công cụ quản lý, plugin ấy có mặc nhiên được cài cho `orders-api` không?
4. Cần thay đổi gì để tác vụ nền dùng môi trường dự án mà không cần mở terminal kích hoạt?
5. Cần kiểm tra hai thông tin nào trước tiên khi nghi ngờ cài và chạy lệch môi trường?
6. Khi giao dự án cho một máy khác, nên gửi thư mục `.venv` hay quy trình tái tạo từ khai báo phụ thuộc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. IDE chọn trình thông dịch theo cấu hình của nó, không kế thừa một cách mặc định việc kích hoạt trong terminal A.
2. Hai terminal có trạng thái shell khác nhau và có thể chọn hai Python khác nhau. Cần xác nhận thực tế bằng `sys.executable`, không chỉ suy luận từ việc đã mở terminal.
3. Không. Phải xem plugin phục vụ công cụ hay dự án; cài vào phạm vi này không tự cài vào phạm vi kia.
4. Cấu hình chương trình khởi chạy dùng đường dẫn Python của `.venv`, đồng thời thiết lập thư mục làm việc và biến môi trường ứng dụng cần. Cần bảo đảm môi trường đã có các phụ thuộc của tác vụ.
5. Đường dẫn Python của tiến trình chạy ứng dụng và thông tin `pip` khi được gọi bằng chính Python dự định dùng để cài. Nếu cả hai khớp mà vẫn lỗi, tiếp tục kiểm tra tên module, đường tìm module và vị trí mã được import.
6. Dùng quy trình tái tạo với phiên bản Python và đầu vào phụ thuộc được quản lý. Không coi thư mục môi trường là bản phát hành có thể mang đi tùy ý.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ Python nền được chọn, phiên bản hỗ trợ và bên quản lý bản cài đó.
- [ ] Chạy phép kiểm tra `sys.executable` trong đúng tiến trình ứng dụng, không chỉ trong terminal khác.
- [ ] Với `venv` chuẩn, xác minh `sys.prefix != sys.base_prefix` và prefix khớp môi trường dự kiến.
- [ ] Kiểm tra `pip --version` qua chính Python dùng để chạy, bảo đảm cài và chạy cùng môi trường.
- [ ] Kiểm tra vị trí module quan trọng để phát hiện tệp cục bộ che khuất gói đã cài.
- [ ] Xác minh riêng cấu hình interpreter của IDE, kernel hoặc tác vụ nền có sử dụng trong dự án.
- [ ] Tách gói phục vụ công cụ quản lý khỏi phụ thuộc ứng dụng; khai báo nhóm kiểm thử rõ ràng.
- [ ] Thử khởi chạy từ shell chưa kích hoạt bằng đường dẫn Python cụ thể, không dựa vào `VIRTUAL_ENV`.
- [ ] Xử lý nhánh thiếu gói và Python dùng chung bằng chẩn đoán cụ thể, không mặc định dùng quyền quản trị hay bỏ qua bảo vệ hệ thống.
- [ ] Tái tạo môi trường mới từ phiên bản Python và khai báo phụ thuộc đã lưu; không coi việc chép `.venv` là nghiệm thu.
- [ ] Kiểm tra API, worker và migration dùng đúng môi trường triển khai và có đủ cấu hình ngoài Python.

## Kết luận

Python nền cung cấp runtime; môi trường dự án giữ phụ thuộc của ứng dụng; môi trường công cụ phục vụ hoạt động của chính công cụ. Một môi trường công cụ cũng có thể là môi trường ảo, nhưng không vì thế trở thành môi trường chạy ứng dụng.

Khi gặp sự cố, bắt đầu từ câu hỏi cụ thể: **“Tiến trình này đang chạy bằng tệp Python nào, và gói được cài vào đâu?”** Sau đó kiểm tra cách shell, IDE, kernel hoặc dịch vụ đã chọn trình thông dịch ấy. Cách tiếp cận này giúp giữ quy trình phát triển, kiểm thử và phát hành Python nhất quán mà không làm xáo trộn Python dùng chung trên máy.

## Tài liệu tham khảo

- [Python: venv — Creation of virtual environments](https://docs.python.org/3/library/venv.html)  
  Tra cứu cấu trúc môi trường, kích hoạt, cách dùng không cần kích hoạt và giới hạn tính di động của `venv`.
- [Python: sys — System-specific parameters and functions](https://docs.python.org/3/library/sys.html)  
  Tra cứu `sys.executable`, `sys.prefix` và `sys.base_prefix` để giải thích bằng chứng nhận diện trình thông dịch.
- [Python Packaging User Guide: Externally Managed Environments](https://packaging.python.org/en/latest/specifications/externally-managed-environments/)  
  Tra cứu cơ chế đánh dấu môi trường thuộc bên quản lý khác và lý do tránh thay đổi trực tiếp Python hệ thống.
- [pipx — tài liệu chính thức](https://pipx.pypa.io/stable/)  
  Tra cứu cách cài ứng dụng dòng lệnh Python trong môi trường riêng và phân biệt gói của công cụ với gói của dự án.
