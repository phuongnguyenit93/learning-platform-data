# Chọn và kiểm tra trình thông dịch, phiên bản Python và kiến trúc hệ thống

> **Trọng tâm bài học:** Chọn và kiểm chứng đúng tệp thực thi Python, phiên bản, bản triển khai và kiến trúc của tiến trình sẽ chạy ứng dụng. **Nguyên tắc cốt lõi:** Lấy bằng chứng từ chính runtime trong từng ngữ cảnh chạy, rồi gắn công cụ và phụ thuộc với runtime đó; tên lệnh hoặc nhãn “máy 64 bit” không đủ để kết luận môi trường đã đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên lệnh, tệp thực thi, bản triển khai Python, phiên bản và môi trường thư viện.
- Kiểm tra Python đang chạy, thư mục môi trường và chương trình `pip` tương ứng.
- Phân biệt kiến trúc phần cứng, hệ điều hành và tiến trình Python.
- Chọn phiên bản theo yêu cầu ứng dụng và khả năng tương thích của phụ thuộc.
- Áp dụng cùng một bộ kiểm tra cho terminal, IDE, công cụ kiểm thử và máy triển khai.

Một ứng dụng Python không chạy bằng “Python trên máy” theo nghĩa chung chung. Nó chạy bằng **một trình thông dịch cụ thể**, tại một đường dẫn cụ thể, với phiên bản, kiến trúc và tập thư viện riêng. Chọn sai trình thông dịch có thể khiến công cụ dòng lệnh không tìm thấy thư viện, dịch vụ web không nạp được trình điều khiển cơ sở dữ liệu hoặc tác vụ nền hoạt động khác với tiến trình API.

Bài học này hướng dẫn chọn và nhận diện đúng Python cho phát triển ứng dụng: từ chạy mã tại máy cá nhân đến kiểm thử, đóng gói và triển khai. Trọng tâm là xác định **thứ thực sự đang chạy**, không chỉ kiểm tra đã cài Python hay chưa.

## 1. Trình thông dịch là điểm bắt đầu của môi trường ứng dụng

Với lệnh:

```bash
python app.py
```

shell tìm cách giải quyết tên `python`, sau đó chương trình được tìm thấy mới đọc `app.py`. Tên `python` có thể trỏ tới Python của hệ điều hành, môi trường ảo, một trình quản lý phiên bản, một alias hoặc một chương trình trung gian. Nó không bảo đảm giống lệnh `python` ở terminal khác.

Các khái niệm cần tách biệt:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Tên lệnh | Tên shell được yêu cầu chạy | `python`, `python3`, `python3.12` |
| Tệp thực thi | Chương trình Python thực sự được khởi chạy | `/opt/project/.venv/bin/python` |
| Bản triển khai | Cách hiện thực ngôn ngữ Python | CPython, PyPy |
| Phiên bản Python | Phiên bản ngôn ngữ và runtime | `3.12.8` trong một kết quả minh họa |
| Kiến trúc tiến trình | Môi trường thực thi của chương trình Python | x86-64, ARM64, tiến trình 32 bit |
| Môi trường thư viện | Nơi Python tìm và nạp các gói | Một môi trường ảo riêng cho dự án |

**CPython** là bản triển khai thường được gọi là “Python” trong các hướng dẫn cài đặt. **PyPy** là một bản triển khai khác. Hai trình thông dịch cùng hỗ trợ một phiên bản ngôn ngữ không đồng nghĩa mọi thư viện nhị phân hoặc đặc điểm vận hành đều giống nhau.

Đối với một ứng dụng thông thường, hãy bắt đầu bằng CPython nếu dự án không có yêu cầu khác. Chỉ chọn bản triển khai khác khi đã kiểm chứng các thư viện, công cụ kiểm thử và cách triển khai của ứng dụng tương thích.

### Một phiên bản không tương đương một môi trường

Hai môi trường đều dùng CPython 3.12 vẫn có thể khác nhau hoàn toàn về gói cài đặt. Vì thế, kết quả `Python 3.12.x` chưa giải thích được lỗi `ModuleNotFoundError`. Bạn còn phải biết Python đang dùng nằm ở đâu và các gói được cài cho Python nào.

```mermaid
flowchart TD
    A["Shell, IDE hoặc cấu hình dịch vụ"] --> B["Giải quyết tên lệnh hoặc đường dẫn"]
    B --> C["Tệp thực thi Python được khởi chạy"]
    C --> D["Phiên bản, bản triển khai và kiến trúc tiến trình"]
    C --> E["Tiền tố môi trường và nơi tìm gói"]
    D --> F{"Đạt hợp đồng runtime?"}
    E --> G["Nạp phụ thuộc bằng Python đã chọn"]
    F -->|Có| G
    F -->|Không| H["Dừng và chọn lại runtime; không sửa Python hệ thống"]
    G --> I["Chạy và kiểm thử mã ứng dụng"]
```

Hai nhánh thông tin đều quan trọng: đúng phiên bản nhưng sai môi trường gói vẫn có thể lỗi import; đúng môi trường gói nhưng runtime ngoài phạm vi hỗ trợ vẫn chưa đủ điều kiện chạy. Sơ đồ mô tả quan hệ kiểm tra, không hàm ý mọi gói đã được nạp trước khi kiểm tra runtime.

## 2. Đọc đúng số phiên bản

Một số phiên bản như `3.12.8` có ba thành phần:

- `3`: phiên bản major.
- `12`: phiên bản minor, thường là mốc để xét hỗ trợ tính năng và tương thích gói nhị phân.
- `8`: phiên bản micro, thường được gọi là bản vá.

Bản vá có thể sửa lỗi hoặc vấn đề bảo mật, nhưng vẫn cần kiểm thử ứng dụng trước khi thay runtime trong môi trường vận hành. Không nên xem việc nâng bản vá là không có rủi ro; cũng không nên cố định mãi một bản vá cũ mà không có quy trình cập nhật.

Phiên bản tiền phát hành có thể chứa dấu như `a`, `b` hoặc `rc`. Không lấy một bản tiền phát hành làm mặc định cho ứng dụng sản xuất chỉ vì số phiên bản của nó cao hơn. Việc dùng bản như vậy phải có mục đích kiểm thử và đánh giá tương thích rõ ràng.

Kiểm tra nhanh:

```bash
python --version
```

Hoặc khi môi trường dùng tên `python3`:

```bash
python3 --version
```

Đây là **hai lần gọi hai tên lệnh**, không phải hai cách bảo đảm gọi cùng một chương trình. Nếu kết quả khác nhau, cần điều tra đường dẫn trước khi chạy ứng dụng hoặc cài thư viện.

Để đọc phiên bản bằng mã thay vì phân tích chuỗi hiển thị:

```python
import sys

print(sys.version_info.major)
print(sys.version_info.minor)
print(sys.version_info.micro)
print(sys.version_info.releaselevel)
```

Không so sánh phiên bản theo thứ tự từ điển của chuỗi. Ví dụ, chuỗi `"3.9"` và `"3.12"` không được sắp xếp theo quy tắc phiên bản khi dùng phép so sánh chuỗi thông thường. Với yêu cầu chỉ liên quan major/minor trong chính Python đang chạy, có thể so sánh tuple:

```python
import sys

if sys.version_info[:2] < (3, 11):
    raise RuntimeError("Ứng dụng cần Python từ 3.11 trở lên")
```

Đây chỉ là ví dụ kiểm tra ngưỡng tối thiểu. Ngưỡng thật phải đến từ hợp đồng tương thích của dự án.

## 3. Kiểm tra Python thực sự đang chạy

### 3.1. Bắt đầu bằng thông tin do chính runtime cung cấp

Chạy bằng tên lệnh bạn dự định dùng cho dự án:

```bash
python -c "import sys; print(sys.executable); print(sys.version); print(sys.implementation.name)"
```

Nếu tên lệnh được chọn là `python3`, hãy thay `python` bằng `python3` trong toàn bộ các lệnh kiểm tra tiếp theo. Đừng đổi tên lệnh tùy tiện giữa các bước.

Các giá trị quan trọng:

| Thuộc tính | Câu hỏi được trả lời |
|---|---|
| `sys.executable` | Tiến trình này đang dùng tệp thực thi Python nào? |
| `sys.version` | Chuỗi phiên bản đầy đủ, gồm thông tin build nào? |
| `sys.version_info` | Các thành phần phiên bản có thể kiểm tra bằng mã là gì? |
| `sys.implementation.name` | Bản triển khai có tên nội bộ là gì, chẳng hạn `cpython`? |
| `sys.prefix` | Tiền tố môi trường đang được dùng là gì? |
| `sys.base_prefix` | Tiền tố của Python nền bên dưới môi trường `venv` là gì? |

Trong các tình huống chạy Python thông thường, `sys.executable` là bằng chứng trực tiếp hơn việc nhìn tên lệnh đã gõ. Một số môi trường nhúng đặc biệt có thể không cung cấp đường dẫn có ích; bài này tập trung vào Python dùng để phát triển và chạy ứng dụng độc lập.

### 3.2. Tìm cách shell giải quyết tên lệnh

Trên shell kiểu POSIX, có thể kiểm tra:

```bash
command -v python
command -v python3
```

Nếu đang dùng Bash hoặc Zsh, `type -a` giúp nhìn thêm các kết quả cùng tên, kể cả alias hoặc hàm shell:

```bash
type -a python
type -a python3
```

Trên PowerShell:

```powershell
Get-Command python -All
Get-Command python3 -All
where.exe python
```

`Get-Command` có thể giúp nhận diện alias, function và ứng dụng. `where.exe` chủ yếu tìm tệp theo đường dẫn tìm kiếm, nên không thay thế đầy đủ việc kiểm tra cách PowerShell giải quyết lệnh.

Nếu máy có lệnh `py` với khả năng chọn phiên bản, có thể yêu cầu một phiên bản cụ thể rồi tự kiểm chứng:

```powershell
py -3.12 -c "import sys; print(sys.executable); print(sys.version)"
```

Ví dụ trên chỉ phù hợp khi bản Python tương ứng và công cụ `py` đã có sẵn. Không giả định mọi máy đều có cùng trình quản lý Python hay cùng cơ chế tìm kiếm phiên bản. Dù dùng công cụ nào, kết quả từ chính tiến trình được khởi chạy vẫn là bước kiểm tra cuối cùng.

### 3.3. Nhận diện môi trường `venv`

```bash
python -c "import sys; print('prefix:', sys.prefix); print('base_prefix:', sys.base_prefix); print('venv:', sys.prefix != sys.base_prefix)"
```

Trong môi trường tạo bởi `venv`, `sys.prefix` thường chỉ tới môi trường ảo còn `sys.base_prefix` chỉ tới Python nền. Hai giá trị khác nhau là dấu hiệu hữu ích để nhận biết `venv`.

Không dùng riêng phép kiểm tra này để kết luận về mọi hệ thống quản lý môi trường. Một môi trường Conda, một container và một `venv` không phải cùng một cơ chế. Ví dụ, Python bên trong container vẫn có thể không nằm trong `venv`.

Tên môi trường hiển thị ở đầu dòng terminal chỉ là trợ giúp giao diện. Nó không đáng tin bằng việc hỏi runtime về đường dẫn và tiền tố đang dùng.

## 4. Phân biệt phần cứng, hệ điều hành và tiến trình Python

“Máy 64 bit” chưa đủ để kết luận Python đang là 64 bit. Có ít nhất ba lớp:

1. **Phần cứng:** CPU có kiến trúc và khả năng gì?
2. **Hệ điều hành hoặc môi trường thực thi:** hệ điều hành, máy ảo, container hay lớp giả lập cung cấp môi trường nào?
3. **Tiến trình Python:** tệp thực thi Python đang chạy có kiến trúc và độ rộng con trỏ nào?

Một hệ điều hành 64 bit có thể chạy một số ứng dụng 32 bit nếu có hỗ trợ tương ứng. Trên một số máy ARM, một bản Python x86-64 có thể chạy qua lớp dịch kiến trúc. Việc chạy được không có nghĩa đây là cấu hình tối ưu hoặc phù hợp với gói nhị phân của dự án.

### 4.1. Kiểm tra từ Python

```bash
python -c "import platform, struct; print('system:', platform.system()); print('machine:', platform.machine()); print('pointer_bits:', struct.calcsize('P') * 8)"
```

Diễn giải:

- `platform.system()` cho biết tên hệ điều hành nhìn từ Python, ví dụ Linux, Darwin hoặc Windows.
- `platform.machine()` cho biết nhãn kiến trúc do môi trường hệ điều hành báo lại. Nó có thể chịu ảnh hưởng của chế độ tương thích, giả lập hoặc nền tảng đang chạy.
- `struct.calcsize('P') * 8` cho biết số bit của con trỏ trong tiến trình Python hiện tại. Đây là phép kiểm tra thực dụng cho câu hỏi tiến trình có con trỏ 32 hay 64 bit.

**Con trỏ 64 bit không cho biết đó là x86-64 hay ARM64.** Hai họ kiến trúc này đều có thể dùng con trỏ 64 bit. Ngược lại, chỉ nhìn nhãn kiến trúc hệ điều hành cũng chưa đủ để kết luận độ rộng con trỏ của Python.

Các nhãn thường gặp:

| Nhãn | Cách hiểu thông thường |
|---|---|
| `x86_64`, `AMD64` | Họ x86 64 bit; `AMD64` không có nghĩa máy buộc phải dùng CPU hãng AMD |
| `aarch64`, `arm64` | Họ ARM 64 bit |
| `i386`, `i686`, `x86` | Thường liên quan họ x86 32 bit; cần xét công cụ và nền tảng đang báo |

Đừng biến bảng nhãn thành bộ quy tắc tuyệt đối cho mọi hệ điều hành. Khi có mâu thuẫn, đối chiếu thông tin tiến trình Python với kiểu gói cài đặt, môi trường chạy và tài liệu của nền tảng đó.

### 4.2. Đối chiếu ở lớp hệ điều hành

Trên hệ POSIX, lệnh sau là một nguồn đối chiếu bổ sung:

```bash
uname -m
```

Trên PowerShell, có thể đọc hai thông tin khác nhau của tiến trình PowerShell và hệ điều hành:

```powershell
[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess
```

Hai giá trị này **không đo tiến trình Python**. Ví dụ, PowerShell 64 bit có thể khởi chạy Python 32 bit. Vì vậy vẫn phải dùng phép kiểm tra trong Python cho chính tiến trình cần chạy ứng dụng.

Với WSL, container hoặc máy ảo, thực hiện kiểm tra **bên trong môi trường đó**. Kết quả từ Python cài trên máy chủ bên ngoài không thay thế được kết quả của Python đang chạy ứng dụng bên trong.

### 4.3. Vì sao kiến trúc ảnh hưởng đến phụ thuộc?

Mã Python thuần thường ít phụ thuộc kiến trúc hơn. Nhưng ứng dụng thực tế có thể dùng các phần mở rộng native để xử lý dữ liệu, mã hóa, kết nối cơ sở dữ liệu hoặc tăng tốc tính toán. Những phần này có thể được cung cấp dưới dạng wheel gắn với:

- Bản triển khai hoặc phiên bản Python.
- ABI, tức giao diện nhị phân mà phần mở rộng cần tương thích.
- Hệ điều hành và nền tảng đóng gói.
- Kiến trúc CPU và các yêu cầu hệ thống liên quan.

Một tệp wheel mang nhãn `cp312-cp312-win_amd64` không phải gói dùng chung cho mọi Python 3.12. Các nhãn đó cho thấy gói hướng tới CPython 3.12, ABI tương ứng và Windows x86-64. Không thể đổi tên tệp để biến nó thành wheel cho Linux hoặc ARM64.

Một số wheel dùng ABI ổn định hoặc chứa mã Python thuần nên tương thích rộng hơn. Ngược lại, cùng là Linux x86-64 vẫn chưa đủ để bảo đảm tương thích: cách đóng gói và thư viện hệ thống cũng có thể khác nhau.

Nếu không có wheel phù hợp, công cụ cài đặt có thể thử biên dịch từ mã nguồn. Khi đó có thể cần compiler, header và thư viện hệ thống. Lỗi cài đặt không tự động chứng minh phải đổi Python sang 32 bit hay hạ xuống một phiên bản bất kỳ.

## 5. Chọn phiên bản theo hợp đồng tương thích

Không chọn chỉ theo tiêu chí “mới nhất” hoặc “máy tôi đã có sẵn”. Điểm khởi đầu là yêu cầu của ứng dụng.

### 5.1. Thứ tự ra quyết định

1. **Đọc yêu cầu dự án.** Kiểm tra khoảng phiên bản được khai báo, môi trường CI đã kiểm thử và runtime triển khai dự kiến.
2. **Kiểm tra phụ thuộc quan trọng.** Đặc biệt là framework web, trình điều khiển cơ sở dữ liệu, thư viện có phần native và các công cụ đóng gói.
3. **Kiểm tra nơi vận hành.** Nền tảng triển khai có cung cấp hoặc cho phép cài đúng phiên bản, bản triển khai và kiến trúc không?
4. **Chọn bản phát hành ổn định trong giao điểm tương thích.** Xác minh tình trạng hỗ trợ của nhánh phiên bản tại thời điểm ra quyết định; không suy ra tình trạng hỗ trợ chỉ từ việc tải được bộ cài.
5. **Chốt chính sách cập nhật.** Có mốc kiểm thử và nâng bản vá, không để phiên bản runtime trôi không kiểm soát.

Nếu không có giao điểm, đó là vấn đề cần giải quyết bằng nâng phụ thuộc, thay cấu hình triển khai hoặc điều chỉnh yêu cầu có kiểm thử. Không ép cài gói không tương thích để che sự mâu thuẫn.

### 5.2. Phân biệt phạm vi hỗ trợ với bản đang triển khai

Ví dụ minh họa cho một dự án giả định:

```toml
[project]
requires-python = ">=3.11,<3.13"
```

Khai báo này nói gói yêu cầu Python từ 3.11 và dưới 3.13. Nó không tự chọn trình thông dịch, không cài Python và không chứng minh mọi phụ thuộc đã tương thích. Khoảng phiên bản phải phản ánh phạm vi dự án thực sự hỗ trợ; không sao chép cận trên này vào mọi ứng dụng.

Nhóm có thể đồng thời quy định:

- Phạm vi người dùng được hỗ trợ: Python 3.11 và 3.12.
- CI kiểm thử cả hai nhánh trong phạm vi đó.
- Dịch vụ sản xuất dùng một bản vá cụ thể của CPython 3.12 trên Linux ARM64.
- Nâng bản vá sau khi vượt qua kiểm thử và triển khai thử.

Đây là các quyết định khác nhau. Chỉ dùng `requires-python` không đủ để tái tạo chính xác runtime đang vận hành. Ngược lại, cố định một runtime triển khai không có nghĩa thư viện đóng gói chỉ hỗ trợ đúng bản vá đó.

### 5.3. Tránh phụ thuộc vào Python do hệ điều hành quản lý

Không thay thế hoặc xóa Python hệ thống chỉ để làm cho lệnh `python` trỏ tới phiên bản mong muốn. Các công cụ của hệ điều hành có thể phụ thuộc vào bản đó.

Hướng an toàn là cài hoặc chọn runtime ứng dụng riêng theo cách được nền tảng hỗ trợ, rồi tạo môi trường riêng cho dự án. Việc thay đổi alias trong shell cá nhân cũng không làm các dịch vụ nền, IDE hoặc công cụ CI tự động dùng cùng runtime.

## 6. Gắn `pip` và công cụ phát triển với đúng Python

Hai lệnh sau có thể dùng hai môi trường khác nhau:

```bash
python app.py
pip install some-package
```

Tên `pip` cũng được shell tìm độc lập. Vì vậy ưu tiên dạng:

```bash
python -m pip --version
```

Kết quả thường cho biết phiên bản `pip`, nơi gói `pip` được nạp và phiên bản Python liên quan. Đối chiếu đường dẫn đó với môi trường đang chọn.

Khi cần cài phụ thuộc cho chính Python này, dùng cùng một nguyên tắc:

```bash
python -m pip install -r requirements.txt
```

Lệnh trên **có thay đổi môi trường**, không phải bước kiểm tra chỉ đọc. Chỉ chạy sau khi đã xác nhận đúng trình thông dịch và dự án thực sự có tệp yêu cầu đó.

Nếu Python báo `No module named pip`, kết luận đúng là **Python được gọi chưa có mô-đun `pip` khả dụng**. Đừng lập tức chạy một lệnh `pip` khác trên `PATH`, vì nó có thể thuộc Python khác. Hãy bổ sung `pip` theo phương thức được hỗ trợ cho bản phân phối hoặc môi trường của bạn.

Cùng nguyên tắc đó, khi dự án đã có các công cụ tương ứng:

```bash
python -m pytest
python -m uvicorn app:app
```

Các tên mô-đun và đích ứng dụng chỉ là ví dụ. Việc gọi mô-đun bằng `python -m` gắn việc khởi chạy với Python đã chọn; nó không tự cài công cụ hoặc tự sửa mọi cấu hình dự án.

### Dùng đường dẫn rõ ràng khi cần loại bỏ nhập nhằng

Với một môi trường `venv` đã có sẵn trên POSIX:

```bash
./.venv/bin/python -c "import sys; print(sys.executable)"
./.venv/bin/python -m pip --version
```

Trên PowerShell:

```powershell
& .\.venv\Scripts\python.exe -c "import sys; print(sys.executable)"
& .\.venv\Scripts\python.exe -m pip --version
```

Kích hoạt môi trường chủ yếu giúp shell ưu tiên các chương trình trong môi trường đó. Bạn không bắt buộc kích hoạt để gọi Python bằng đường dẫn đầy đủ. Ngược lại, kích hoạt ở một terminal không bảo đảm terminal khác hoặc IDE tự đổi theo.

Nếu đổi sang một nhánh Python khác hoặc chuyển kiến trúc, nên tạo lại môi trường dự án từ phụ thuộc đã khai báo thay vì chép hoặc sửa tay môi trường cũ. Môi trường ảo không phải gói di động để sao chép tùy ý giữa các hệ điều hành và kiến trúc.

## 7. Một bản kiểm tra runtime có thể dùng lại

Đoạn mã dưới đây chỉ in thông tin, không cài gói và không thay cấu hình. Có thể lưu thành `check_runtime.py` trong dự án để chạy bằng Python muốn xác minh:

```python
import platform
import struct
import sys


def main():
    print("executable:", sys.executable)
    print("implementation:", platform.python_implementation())
    print("version:", sys.version.replace("\n", " "))
    print("release_level:", sys.version_info.releaselevel)
    print("system:", platform.system())
    print("machine:", platform.machine())
    print("pointer_bits:", struct.calcsize("P") * 8)
    print("prefix:", sys.prefix)
    print("base_prefix:", sys.base_prefix)
    print("in_venv:", sys.prefix != sys.base_prefix)


if __name__ == "__main__":
    main()
```

Chạy:

```bash
python check_runtime.py
python -m pip --version
```

Hãy chạy lại bằng nút Run/Debug trong IDE. Nếu hai nơi cho `executable` khác nhau, hãy chọn lại trình thông dịch trong cấu hình dự án của IDE. Mở đúng thư mục dự án hoặc nhìn thấy tên `.venv` chưa đủ để xác nhận cấu hình Run/Debug.

Khi chia sẻ kết quả chẩn đoán, lưu ý đường dẫn có thể chứa tên tài khoản hoặc tên dự án nội bộ. Chỉ gửi những thông tin cần thiết cho người hỗ trợ, không đăng công khai toàn bộ môi trường hay bí mật cấu hình.

### Kiểm tra điều kiện runtime bằng mã

Với dự án giả định yêu cầu CPython, Python 3.11 hoặc 3.12 và tiến trình có con trỏ 64 bit:

```python
import struct
import sys


def check_runtime():
    problems = []

    if sys.implementation.name != "cpython":
        problems.append("Cần bản triển khai CPython")

    version = sys.version_info[:2]
    if not ((3, 11) <= version < (3, 13)):
        problems.append("Cần Python 3.11 hoặc 3.12")

    if sys.version_info.releaselevel != "final":
        problems.append("Cần bản phát hành ổn định, không phải bản tiền phát hành")

    if struct.calcsize("P") * 8 != 64:
        problems.append("Cần tiến trình Python có con trỏ 64 bit")

    if problems:
        raise SystemExit("Runtime không phù hợp:\n- " + "\n- ".join(problems))

    print("Đạt các điều kiện runtime được kiểm tra")


if __name__ == "__main__":
    check_runtime()
```

Bộ kiểm tra này không xác nhận CPU cụ thể, thư viện hệ thống, toàn bộ phụ thuộc hay mức độ an toàn của bản vá. Nó chỉ xác nhận các điều kiện được viết trong mã. Nếu dịch vụ chỉ hỗ trợ Linux ARM64, cần kiểm tra thêm môi trường đích và khả năng tương thích của gói, không suy ra ARM64 từ số 64.

## 8. Từ máy phát triển tới ứng dụng vận hành

### 8.1. Công cụ dòng lệnh

Lệnh do quá trình cài gói tạo ra có thể gắn với Python đã dùng khi cài. Nếu đổi môi trường nhưng vẫn gọi một tệp lệnh cũ trên `PATH`, công cụ có thể tiếp tục chạy bằng Python cũ. Hãy kiểm tra cả đường dẫn lệnh và `sys.executable` trong chế độ chẩn đoán của ứng dụng nếu có.

Trên POSIX, một script có dòng đầu:

```python
#!/usr/bin/env python3
```

sẽ tìm `python3` qua `PATH` khi được thực thi theo cơ chế shebang của hệ điều hành. Dòng này thuận tiện nhưng không cố định một phiên bản Python. Nó không thay thế yêu cầu phiên bản và quy trình cài đặt của ứng dụng.

### 8.2. API, WSGI/ASGI và tác vụ nền

API, worker nền và tác vụ định kỳ là những tiến trình riêng. Việc API dùng đúng `.venv` không chứng minh worker nền cũng dùng đúng. Với từng tiến trình, xác minh:

- Tệp thực thi và lệnh khởi động.
- Thư mục làm việc và cấu hình môi trường cần thiết.
- Bản Python, kiến trúc và các phụ thuộc liên quan.
- Đường dẫn cấu hình dịch vụ, không chỉ cấu hình terminal của người phát triển.

Một dịch vụ do hệ thống quản lý có thể không đọc file cấu hình shell cá nhân hoặc không nhận `PATH` giống terminal tương tác. Vì vậy cấu hình lệnh khởi động bằng đường dẫn rõ ràng thường dễ chẩn đoán hơn dựa vào việc “đã activate trước đó”.

### 8.3. CI và container

Trong CI, ghi lại thông tin runtime ở đầu bước kiểm thử. Với container, chạy kiểm tra trong image hoặc container được xây cho đúng nền tảng đích. Image nhiều kiến trúc có thể dẫn đến runtime khác nhau tùy nền tảng được chọn khi build và chạy.

Kiểm thử trên macOS ARM64 không thay thế hoàn toàn kiểm thử triển khai trên Linux x86-64. Không nhất thiết mọi máy phát triển phải giống máy chủ, nhưng các khác biệt có thể tác động tới phụ thuộc và vận hành cần được kiểm thử ở môi trường đại diện cho nơi triển khai.

## Lỗi thường gặp và cách sửa

Đi từ bằng chứng ít gây thay đổi nhất trước. Đừng bắt đầu bằng xóa Python hay cài lại toàn bộ hệ thống.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách kiểm chứng trước khi sửa | Cách sửa cụ thể |
|---|---|---|---|
| `python` và `python3` báo phiên bản khác nhau nhưng dùng thay nhau | Hai tên lệnh trỏ tới hai runtime, khiến kiểm thử và chạy thật khác phiên bản | Chạy `sys.executable` bằng từng tên lệnh | Chọn một tệp thực thi đạt yêu cầu và dùng đường dẫn đó nhất quán cho chạy mã, tạo môi trường và kiểm thử |
| Terminal chạy được, IDE báo thiếu gói | Run/Debug chọn Python khác, nên tìm thư viện ở môi trường khác | Chạy bản kiểm tra runtime trong cả hai nơi | Chọn đúng `.venv` trong cấu hình trình thông dịch và cấu hình Run/Debug, chạy lại bản kiểm tra trong IDE để xác nhận |
| Đã chạy `pip install` nhưng vẫn `ModuleNotFoundError` | Gói được cài vào môi trường khác; cài lại bằng `pip` trần có thể lặp lỗi | Đối chiếu `python -m pip --version` với `sys.executable` | Sau khi xác nhận runtime dự án, dùng chính nó với `-m pip install -r requirements.txt` nếu dự án có tệp này; không cài vào Python hệ thống để chữa tạm |
| `python` mở chương trình cài đặt hoặc không chạy | Tên lệnh đang trỏ tới alias/stub hoặc chưa có runtime phù hợp; ứng dụng chưa được khởi chạy | Kiểm tra cách shell giải quyết lệnh rồi chọn tệp thực thi thật | Chọn hoặc cài runtime ứng dụng bằng cách nền tảng hỗ trợ, sửa cấu hình chọn lệnh và gọi lại đường dẫn thật để kiểm chứng |
| Gói nhị phân báo không tương thích nhưng vẫn ép cài | Sai phiên bản, ABI, hệ điều hành hoặc kiến trúc; đổi tên wheel không chuyển đổi mã máy | Đọc thông báo lỗi, đối chiếu runtime và nhãn gói | Lấy bản phát hành có tag tương thích với runtime đích hoặc dùng quy trình build từ nguồn được gói hỗ trợ; không sửa tên wheel |
| Cài gói chuyển sang biên dịch và thất bại | Không có wheel phù hợp hoặc thiếu thành phần build; đổi kiến trúc tùy tiện có thể phát sinh lỗi khác | Kiểm tra yêu cầu chính thức của gói và lỗi compiler/header, không đổi kiến trúc theo phỏng đoán | Chọn tổ hợp runtime có wheel được hỗ trợ hoặc bổ sung đúng công cụ build/thư viện hệ thống trong môi trường build rồi kiểm thử lại |
| Python là 32 bit trên hệ điều hành 64 bit | Đã chọn bộ cài hoặc môi trường 32 bit; phụ thuộc yêu cầu tiến trình 64 bit có thể không nạp được | Kiểm tra độ rộng con trỏ trong chính Python | Chọn Python 64 bit phù hợp họ CPU, tạo lại môi trường bằng Python đó và cài lại từ khai báo phụ thuộc, không chép `.venv` cũ |
| Đổi `PATH` nhưng terminal vẫn dùng Python cũ | Alias, shim, bộ nhớ đệm lệnh hoặc terminal chưa cập nhật môi trường giữ cách giải quyết tên cũ | Xem `type`/`Get-Command`, mở terminal mới rồi kiểm tra lại | Sửa alias hoặc cấu hình trình quản lý phiên bản gây xung đột, làm mới phiên shell rồi xác minh `sys.executable`; dùng đường dẫn rõ ràng để loại nhập nhằng |
| API chạy được nhưng worker nền lỗi import | Các tiến trình dùng môi trường khác nhau; activate ở terminal không đổi cấu hình dịch vụ | Kiểm tra lệnh khởi động và runtime của từng tiến trình | Đặt đường dẫn Python dự án trong cấu hình riêng của API và worker, khởi động lại có kiểm soát rồi đọc chẩn đoán từng tiến trình |

Thông báo `ModuleNotFoundError` cũng có thể xuất phát từ tên import sai, cấu trúc dự án hoặc thư mục làm việc. Chỉ chuyển sang điều tra các nguyên nhân đó sau khi đã xác nhận trình thông dịch và nơi cài gói, thay vì mặc định mọi lỗi import đều do sai Python.

## 9. Sản phẩm mẫu: cổng kiểm tra runtime cho một dịch vụ nhỏ

### Bối cảnh và dữ kiện đầu vào

Một nhóm phát triển ứng dụng gồm API và worker xử lý tác vụ nền. Các dữ kiện sau là **giả định của tình huống minh họa**, không phải cam kết hỗ trợ hiện tại của một sản phẩm cụ thể:

- Dự án khai báo `requires-python = ">=3.11,<3.13"`.
- Nhóm đã kiểm thử các phụ thuộc quan trọng trên CPython 3.11 và 3.12.
- Môi trường triển khai được chốt là Linux ARM64, dùng CPython 3.12 bản phát hành ổn định và tiến trình 64 bit.
- Máy phát triển có hai Python. Các kết quả quan sát như sau:

```text
Lệnh: python check_runtime.py
executable: /usr/bin/python3
implementation: CPython
version: 3.10.14
release_level: final
system: Linux
machine: aarch64
pointer_bits: 64
prefix: /usr
base_prefix: /usr

Lệnh: ./.venv/bin/python check_runtime.py
executable: /home/dev/orders/.venv/bin/python
implementation: CPython
version: 3.12.8
release_level: final
system: Linux
machine: aarch64
pointer_bits: 64
prefix: /home/dev/orders/.venv
base_prefix: /opt/python/3.12
```

Đây là các trường quan sát được trích từ báo cáo chẩn đoán giả định, không phải toàn bộ đầu ra nguyên văn của script ở mục 7. Hai bản vá được ghi cụ thể để phân tích tình huống, không phải khuyến nghị phiên bản nên dùng hiện tại. Khi kiểm tra máy thật phải đọc số phiên bản và mức phát hành đầy đủ, đồng thời xác minh tình trạng hỗ trợ của bản đã chọn.

### Sản phẩm đầu ra: `runtime_guard.py`

Tệp hoàn chỉnh dưới đây chỉ dùng thư viện chuẩn. Nó xuất báo cáo JSON, trả mã thoát `0` nếu đạt các điều kiện đã khai báo, hoặc `1` kèm lý do trên stderr nếu không đạt. Yêu cầu của cổng là **runtime triển khai CPython 3.12 trên Linux ARM64**, hẹp hơn phạm vi gói `>=3.11,<3.13`.

```python
import json
import platform
import struct
import sys


def main():
    report = {
        "executable": sys.executable,
        "implementation": sys.implementation.name,
        "version": list(sys.version_info[:3]),
        "release_level": sys.version_info.releaselevel,
        "system": platform.system(),
        "machine": platform.machine(),
        "pointer_bits": struct.calcsize("P") * 8,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "in_venv": sys.prefix != sys.base_prefix,
    }
    problems = []
    if report["implementation"] != "cpython":
        problems.append("Cần CPython")
    if tuple(report["version"][:2]) != (3, 12):
        problems.append("Runtime triển khai phải thuộc nhánh Python 3.12")
    if report["release_level"] != "final":
        problems.append("Không chấp nhận bản tiền phát hành")
    if report["system"] != "Linux":
        problems.append("Cần môi trường chạy Linux")
    if report["machine"].casefold() not in {"aarch64", "arm64"}:
        problems.append("Nhãn kiến trúc không thuộc danh sách ARM64 đã chấp nhận")
    if report["pointer_bits"] != 64:
        problems.append("Cần tiến trình có con trỏ 64 bit")

    report["ok"] = not problems
    report["problems"] = problems
    print(json.dumps(report, ensure_ascii=False, indent=2))
    for problem in problems:
        print("Runtime không phù hợp: " + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Tại thư mục dự án giả định đã có `.venv`, chạy lần lượt:

```bash
./.venv/bin/python runtime_guard.py
./.venv/bin/python -m pip --version
```

Với dữ kiện `.venv` ở trên, JSON đầu ra đầy đủ của cổng là:

```json
{
  "executable": "/home/dev/orders/.venv/bin/python",
  "implementation": "cpython",
  "version": [
    3,
    12,
    8
  ],
  "release_level": "final",
  "system": "Linux",
  "machine": "aarch64",
  "pointer_bits": 64,
  "prefix": "/home/dev/orders/.venv",
  "base_prefix": "/opt/python/3.12",
  "in_venv": true,
  "ok": true,
  "problems": []
}
```

Mã thoát là `0`; stderr trống. Trên POSIX có thể đọc mã thoát bằng `echo $?` **ngay sau** lệnh chạy cổng. Nếu muốn chặn bước tiếp theo, dùng `&&`, chẳng hạn `./.venv/bin/python runtime_guard.py && ./.venv/bin/python -m pip --version`; không dùng dấu `;` nếu mục đích là dừng khi cổng thất bại. Trong CI, lưu báo cáo làm bằng chứng chẩn đoán đã che thông tin nhạy cảm, rồi chỉ chạy kiểm thử và triển khai khi cổng thành công.

Để khép kín luồng từ chọn runtime tới vận hành, nhóm cấu hình cả API và worker dùng `/home/dev/orders/.venv/bin/python` ở môi trường minh họa này, chạy cổng bằng đường dẫn đó trong từng ngữ cảnh dịch vụ, sau đó kiểm tra phụ thuộc và kiểm thử chức năng. Ở máy triển khai có đường dẫn khác, phải cấu hình và kiểm chứng lại đường dẫn thực tế chứ không chép đường dẫn máy phát triển. Tệp cổng không cài thư viện, không thay đổi `PATH` và không khởi chạy API thay cho hệ thống quản lý dịch vụ.

### Phân tích quyết định thiết kế

1. **Chọn bằng bằng chứng runtime:** Chọn `./.venv/bin/python`: nhánh 3.12 nằm trong khoảng yêu cầu, bản triển khai là CPython và các thông tin kiến trúc phù hợp với giả định môi trường. Python 3.10 ở `/usr/bin/python3` không đạt ngưỡng tối thiểu dù là tiến trình 64 bit. Cổng kiểm tra mức phát hành riêng để không vô tình chấp nhận một bản `rc` có cùng major/minor.
2. **Gắn công cụ với cùng Python:** Chạy `./.venv/bin/python -m pip --version`, sau đó đối chiếu vị trí `pip` với môi trường dự án. Cách gọi này tránh việc `pip` trần trên `PATH` thuộc Python khác; bước kiểm tra chỉ đọc nên thực hiện trước bước cài đặt.
3. **Tách nhãn kiến trúc và độ rộng con trỏ:** Số 64 chỉ phản ánh độ rộng con trỏ. Cả x86-64 và ARM64 đều có thể cho kết quả đó. Trong bài, nhãn `aarch64` cung cấp thêm bằng chứng; khi triển khai phải xác minh lại bên trong môi trường chạy thật. Danh sách `aarch64`/`arm64` là quy ước của môi trường giả định đã kiểm chứng, không phải cách phát hiện CPU vật lý đúng cho mọi hệ thống giả lập.
4. **Kiểm tra từng tiến trình, không chỉ terminal:** Chọn đúng Python trong IDE và CI; xác minh các phụ thuộc đã cài; kiểm thử API và worker; kiểm tra lệnh khởi động riêng của mỗi tiến trình; xác minh runtime và phụ thuộc bên trong môi trường triển khai. Một bản kiểm tra runtime không thay thế kiểm thử chức năng hay kiểm tra kết nối cơ sở dữ liệu.
5. **Giữ môi trường dự án tách khỏi hệ thống:** Python hệ thống có thể phục vụ công cụ của hệ điều hành. `.venv` là môi trường riêng của một dự án, có vòng đời và đường dẫn riêng; không nên dùng nó để thay thế trình thông dịch hệ thống. Vì vậy cổng chỉ báo cáo và dừng khi sai, không tự sửa đường dẫn hoặc cài lại Python.

### Nhánh ngoại lệ và giới hạn nghiệm thu

| Đầu vào thay đổi | Kết quả của cổng | Hành động tiếp theo |
|---|---|---|
| Gọi `/usr/bin/python3`, CPython 3.10.14, Linux ARM64, 64 bit | Mã thoát `1`, báo sai nhánh Python | Chọn lại đường dẫn Python 3.12 đạt yêu cầu, không sửa Python hệ thống |
| CPython 3.12 bản `rc`, các trường khác đạt | Mã thoát `1`, báo bản tiền phát hành | Chọn bản phát hành ổn định đã được nhóm kiểm thử |
| Linux x86-64, Python 3.12 ổn định, con trỏ 64 bit | Mã thoát `1`, báo nhãn kiến trúc không đạt | Kiểm tra đúng image/nền tảng đích ARM64; 64 bit một mình không đủ |
| Runtime đạt nhưng Python chưa có `pip` | Cổng trả `0`, bước `-m pip --version` báo lỗi | Bổ sung `pip` theo phương thức được runtime hỗ trợ, sau đó xác minh và kiểm thử phụ thuộc |

Trường `in_venv` là thông tin chẩn đoán, không là điều kiện bắt buộc của cổng: một container có runtime riêng có thể không dùng `venv`. Cổng cũng chưa kiểm tra mức hỗ trợ của bản vá, ABI của từng wheel hoặc thư viện hệ thống. Những tiêu chí đó cần bước kiểm tra phụ thuộc và quy trình cập nhật riêng, không được suy ra chỉ từ `ok: true`.

## Bài thực hành

Các bài dưới đây độc lập và tăng dần độ khó. Mọi phiên bản, đường dẫn và cấu hình là dữ kiện giả định để luyện suy luận, không phải yêu cầu cài thêm runtime lên máy đang học.

### Bài 1 — Chọn trình thông dịch cho CLI

Một CLI kiểm kê yêu cầu CPython `>=3.11,<3.13`, bản ổn định và tiến trình 64 bit. Ứng dụng dùng mã Python thuần, chạy trên Linux x86-64; không có yêu cầu buộc dùng nhánh 3.12. Hai ứng viên:

| Ứng viên | Đường dẫn | Phiên bản / mức phát hành | Bản triển khai | Độ rộng con trỏ |
|---|---|---|---|---|
| A | `/opt/catalog/.venv/bin/python` | 3.11.9 / final | CPython | 64 bit |
| B | `/opt/tools/python` | 3.12.8 / final | CPython | 32 bit |

**Đầu ra cần nộp:** Chọn ứng viên, nêu lý do loại ứng viên còn lại và viết hai lệnh chỉ đọc: một lệnh in đường dẫn/phiên bản/độ rộng con trỏ, một lệnh kiểm tra `pip` gắn với Python đã chọn. Không chạy cài đặt.

### Bài 2 — Xử lý sai môi trường ở IDE

Dự án cho phép CPython 3.11 hoặc 3.12. Terminal in `sys.executable` là `/home/dev/invoice/.venv/bin/python` và import `httpx` thành công. IDE in `/usr/bin/python3`, phiên bản 3.11.9, và báo `ModuleNotFoundError: No module named 'httpx'`. Lệnh kiểm tra `pip` bằng Python trong `.venv` chỉ tới `/home/dev/invoice/.venv/lib/python3.12/site-packages/pip`.

**Đầu ra cần nộp:** Nêu nguyên nhân phù hợp nhất, ba bước sửa/kiểm chứng trong IDE và một thao tác cần tránh. Giả định dự án đã có phụ thuộc cần thiết trong `.venv`; không yêu cầu cài gói ở Python hệ thống.

### Bài 3 — Phân tích wheel không phù hợp

Container đích chạy CPython 3.12 ổn định trên Linux ARM64, `machine: aarch64`, con trỏ 64 bit. Nhóm có một wheel giả định của gói nội bộ là `nativecalc-1.0.0-cp312-cp312-win_amd64.whl`. Một thành viên đề nghị đổi phần `win_amd64` trong tên thành nhãn Linux để cài.

**Đầu ra cần nộp:** Giải thích ba phần tag `cp312-cp312-win_amd64`, chỉ rõ yếu tố tương thích và không tương thích với container, bác bỏ hoặc chấp nhận đề nghị đổi tên kèm lý do. Đề xuất hai hướng hợp lệ để có phụ thuộc dùng được, đồng thời nêu một bước xác minh sau đó.

### Bài 4 — Thiết kế nghiệm thu API và worker

Dịch vụ `notifier` chốt runtime **CPython 3.11 ổn định, Linux x86-64, tiến trình 64 bit**. Image đích đã được xác minh dùng nhãn kiến trúc `x86_64`. API dùng `/srv/notifier/.venv/bin/python`, báo 3.11.9/final và nạp đủ phụ thuộc. Worker trong cùng image đang dùng `/usr/bin/python3`, báo 3.10.14/final. Cả hai là tiến trình 64 bit; Python hệ thống phục vụ công cụ hệ điều hành và không được thay thế.

**Đầu ra cần nộp:** Viết một bảng nghiệm thu tối thiểu năm điều kiện cho từng tiến trình; chỉ ra cấu hình cần sửa. Nêu cách điều chỉnh cổng kiểm tra ở sản phẩm mẫu để phù hợp hợp đồng mới và cách dùng mã thoát để chặn kiểm thử/triển khai khi một tiến trình không đạt. Phải có ca kiểm tra âm cho phiên bản sai và cho nhãn kiến trúc sai, cùng việc kiểm tra phụ thuộc và chức năng không do cổng đảm nhiệm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chọn A vì CPython 3.11.9 ổn định nằm trong khoảng hỗ trợ và có con trỏ 64 bit. B mới hơn về nhánh nhưng chỉ 32 bit nên không đạt hợp đồng; ưu tiên số phiên bản cao hơn không khắc phục điều này.

```bash
/opt/catalog/.venv/bin/python -c "import sys, struct; print(sys.executable); print(sys.version); print(struct.calcsize('P') * 8)"
/opt/catalog/.venv/bin/python -m pip --version
```

Hai lệnh hỏi đúng runtime đã chọn mà không cài gói. Việc `pip` chưa có, nếu xảy ra, là lỗi ở bước xác minh công cụ chứ không thay đổi kết luận A đạt các điều kiện runtime đã cho.

**Bài 2.** IDE đang chạy Python hệ thống, không phải môi trường có `httpx`; việc cả hai phiên bản đều được dự án hỗ trợ không làm hai tập thư viện giống nhau. Ba bước: (1) chọn `/home/dev/invoice/.venv/bin/python` làm trình thông dịch dự án; (2) kiểm tra cấu hình Run/Debug thực sự dùng lựa chọn đó thay vì ghi đè bằng `/usr/bin/python3`; (3) chạy lại chẩn đoán và `import httpx` trong cùng cấu hình Run/Debug. Tránh cài `httpx` vào Python hệ thống chỉ để làm lỗi biến mất, vì làm vậy che sai cấu hình và tạo thêm môi trường ngoài kiểm soát.

**Bài 3.** Tag thứ nhất `cp312` chỉ CPython 3.12, tag thứ hai `cp312` chỉ ABI CPython 3.12, còn `win_amd64` chỉ nền tảng Windows x86-64. Hai tag đầu có vẻ khớp runtime, nhưng hệ điều hành và họ CPU không khớp Linux ARM64. Đổi tên không chuyển đổi mã native hay thư viện liên kết nên phải bác bỏ. Hai hướng hợp lệ: lấy wheel Linux ARM64 có tag tương thích được bên phát hành hỗ trợ, hoặc build từ nguồn theo hướng dẫn chính thức của gói với toolchain/thư viện hệ thống cho môi trường đích. Sau đó cài trong môi trường kiểm thử đại diện và chạy kiểm tra import cùng kiểm thử chức năng gói; chỉ cài thành công chưa chứng minh phần native hoạt động đúng.

**Bài 4.** Dùng bảng sau cho **cả API và worker**, không lấy kết quả API thay worker:

| Điều kiện | Bằng chứng và tiêu chí đạt |
|---|---|
| Python được chọn có chủ đích | Lệnh khởi động dùng `/srv/notifier/.venv/bin/python`, chẩn đoán ở ngữ cảnh dịch vụ trả đường dẫn dự án |
| Bản triển khai và phiên bản | `sys.implementation.name == 'cpython'`, major/minor là `(3, 11)`, mức phát hành `final` |
| Hệ điều hành | `platform.system() == 'Linux'` trong image đang chạy |
| Kiến trúc | `platform.machine()` là nhãn `x86_64` đã xác minh và độ rộng con trỏ là 64 |
| Công cụ và phụ thuộc | `-m pip --version` trỏ tới môi trường dự án; các import cần thiết của từng tiến trình thành công |
| Chức năng vận hành | API qua kiểm thử yêu cầu/đáp ứng, worker qua kiểm thử nhận và xử lý một tác vụ thử trong môi trường nghiệm thu |

Sửa lệnh khởi động worker để dùng Python của `.venv`, không đổi `/usr/bin/python3`. Với cổng mẫu, đổi tuple nhánh sang `(3, 11)`, cập nhật thông báo lỗi tương ứng và tập nhãn kiến trúc thành `{"x86_64"}`; giữ kiểm tra CPython, Linux, `final` và con trỏ 64 bit. Tập nhãn phải khớp môi trường đã xác minh, không mở rộng tùy tiện chỉ để cổng xanh.

Chạy cổng trong ngữ cảnh API và worker; mã `1` ở bất kỳ ngữ cảnh nào phải làm bước nghiệm thu thất bại và không triển khai tiếp. Có thể dùng `&&` cho các bước shell hoặc cơ chế dừng khi mã thoát khác `0` của CI. Ca âm thứ nhất dùng Python 3.10.14 sẽ thất bại vì nhánh sai; ca âm thứ hai dùng môi trường `aarch64` dù vẫn 64 bit cũng phải thất bại. Khi cả hai qua cổng, vẫn chạy kiểm tra phụ thuộc và kiểm thử chức năng trong bảng vì cổng không kiểm tra các phần đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên lệnh `python` ở hai terminal chưa chứng minh chúng dùng cùng môi trường? Bằng chứng nào trực tiếp hơn?
2. Hai môi trường đều báo CPython 3.12.8 nhưng chỉ một nơi import được gói. Điều này có mâu thuẫn không và cần so sánh thêm gì?
3. Trong container, `sys.prefix == sys.base_prefix` có chứng minh Python đang chạy trên máy chủ thay vì trong container không?
4. Nếu `pointer_bits` bằng 64 thì có thể kết luận `machine` phải là ARM64 không? Hai trường này trả lời hai câu hỏi nào?
5. Khai báo `requires-python = ">=3.11,<3.13"` có tự chọn Python cho IDE, cài runtime hoặc chứng minh toàn bộ phụ thuộc tương thích không?
6. Tại sao vẫn cần kiểm thử và kế hoạch quay lui khi cập nhật bản vá trong cùng một nhánh Python?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Từng shell có thể có `PATH`, alias hoặc trình quản lý phiên bản khác nhau. Hỏi `sys.executable` trong chính tiến trình được khởi chạy là bằng chứng trực tiếp hơn tên lệnh; cần đối chiếu thêm phiên bản và các tiền tố môi trường khi chẩn đoán.
2. Không mâu thuẫn: phiên bản Python không mô tả các gói đã cài. So sánh `sys.executable`, `sys.prefix` và vị trí do `python -m pip --version` trả về để xác định hai môi trường trước khi xem tiếp tên import hoặc cấu trúc dự án.
3. Không. Quan hệ hai tiền tố này giúp nhận biết `venv`, không nhận biết ranh giới container; Python riêng bên trong container có thể không dùng `venv` và vẫn có hai giá trị bằng nhau.
4. Không. `pointer_bits` đo độ rộng con trỏ của tiến trình; `platform.machine()` báo nhãn kiến trúc do môi trường hệ điều hành cung cấp. x86-64 và ARM64 đều có thể cho con trỏ 64 bit, và nhãn còn cần được diễn giải theo môi trường thực tế.
5. Không có tác dụng nào trong ba tác dụng đó. Đây là ràng buộc phiên bản của dự án/gói; việc chọn tệp thực thi, cung cấp runtime và kiểm chứng phụ thuộc là các công việc riêng cần cấu hình và kiểm thử.
6. Bản vá có thể sửa hành vi runtime hoặc tương tác với phần native và thư viện hệ thống. Kiểm thử phát hiện ảnh hưởng với ứng dụng cụ thể, còn kế hoạch quay lui giúp khôi phục dịch vụ nếu triển khai phát sinh lỗi; điều đó không phải lý do trì hoãn cập nhật vô thời hạn.

</details>

## Checklist trước khi xuất bản

- [ ] Biết đường dẫn `sys.executable` của Python dùng cho dự án.
- [ ] Đã kiểm tra bản triển khai, phiên bản đầy đủ và mức phát hành.
- [ ] Phiên bản nằm trong phạm vi dự án hỗ trợ và phù hợp với phụ thuộc quan trọng.
- [ ] Đã phân biệt nhãn kiến trúc hệ điều hành với độ rộng con trỏ của tiến trình Python.
- [ ] Dùng `python -m pip` hoặc đường dẫn Python rõ ràng để tránh cài nhầm môi trường.
- [ ] Terminal, IDE, CI và từng tiến trình ứng dụng đều có runtime được lựa chọn có chủ đích.
- [ ] Không sửa hoặc thay thế Python hệ thống để giải quyết cấu hình riêng của dự án.
- [ ] Có quy trình kiểm thử khi cập nhật runtime, không chỉ kiểm tra một lần lúc khởi tạo.
- [ ] Đã kiểm tra tag và khả năng nạp phụ thuộc native trên môi trường đại diện cho hệ điều hành và kiến trúc đích.
- [ ] Cổng kiểm tra trả lỗi với ít nhất một ca sai phiên bản và một ca sai kiến trúc, đồng thời chặn bước tiếp theo khi lỗi.
- [ ] Báo cáo chẩn đoán chia sẻ ra ngoài đã che đường dẫn nội bộ và không chứa bí mật cấu hình.

## Kết luận

Chọn Python đúng là một quyết định về **runtime của ứng dụng**, không đơn thuần là có lệnh `python` trên máy. Hãy xác minh đường dẫn, bản triển khai, phiên bản, kiến trúc tiến trình và môi trường gói bằng chính Python sẽ chạy chương trình. Khi các thông tin đó rõ ràng, việc quản lý phụ thuộc, kiểm thử, đóng gói và triển khai ứng dụng Python sẽ bớt phụ thuộc vào cấu hình tình cờ của từng máy.

## Tài liệu tham khảo

1. [Python Documentation — `sys`](https://docs.python.org/3/library/sys.html): Tra cứu `executable`, `version_info`, `implementation`, `prefix` và `base_prefix` để đọc bằng chứng từ chính trình thông dịch.
2. [Python Documentation — `platform`](https://docs.python.org/3/library/platform.html): Tra cứu ý nghĩa và giới hạn của các trường nhận diện hệ điều hành, kiến trúc và bản triển khai Python.
3. [Python Documentation — `venv`](https://docs.python.org/3/library/venv.html): Tra cứu cách môi trường ảo liên hệ với Python nền, cơ chế kích hoạt và lý do không nên coi môi trường là gói di động.
4. [Python Packaging User Guide — Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): Tra cứu ba thành phần tag Python–ABI–nền tảng dùng để đánh giá khả năng tương thích của wheel.
5. [pip Documentation — User Guide](https://pip.pypa.io/en/stable/user_guide/): Tra cứu cách gọi `python -m pip` để gắn công cụ cài đặt với Python được chọn và cách quản lý cài đặt gói.
