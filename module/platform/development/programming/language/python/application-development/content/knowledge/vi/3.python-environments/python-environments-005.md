# Quản lý nhiều phiên bản Python và tính tương thích giữa môi trường

> **Trọng tâm bài học:** Chọn đúng trình thông dịch cho từng dự án và kiểm chứng ứng dụng trên các tổ hợp Python, phụ thuộc, hệ điều hành đã cam kết. **Nguyên tắc cốt lõi:** Môi trường ảo gắn với Python đã tạo ra nó; thay lựa chọn trong shell không nâng cấp môi trường cũ và cài đặt thành công chưa chứng minh tương thích hành vi.

## Mục tiêu học tập

- Phân biệt phiên bản Python, bản cài interpreter, bộ chọn phiên bản và môi trường ảo bằng bằng chứng từ tiến trình thực tế.
- Khai báo dải Python hỗ trợ và dependency marker nhất quán với cú pháp, API được sử dụng.
- Tạo các môi trường độc lập cho ít nhất hai nhánh Python và xác minh đúng executable, pip của từng môi trường.
- Chẩn đoán lỗi môi trường theo lớp: cú pháp, API, phụ thuộc, ABI, nền tảng và cấu hình tiến trình.
- Thiết kế ma trận kiểm thử, kiểm tra artifact trong môi trường sạch và xác định giới hạn của kết luận tương thích.

## Bối cảnh và phạm vi

Một ứng dụng Python chạy được trên máy của người viết chưa chắc chạy được trên máy đồng nghiệp, trong CI hay trên máy chủ. Khác biệt có thể nằm ở trình thông dịch, thư viện, hệ điều hành hoặc cách khởi động tiến trình, chứ không chỉ ở mã nguồn.

Bài học này hướng dẫn tổ chức nhiều bản Python trên cùng máy, tạo môi trường độc lập cho từng dự án và kiểm chứng khả năng chạy của ứng dụng qua các môi trường. Phạm vi bao gồm công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tác vụ nền. Mục tiêu không phải cài càng nhiều công cụ càng tốt, mà là trả lời được ba câu hỏi:

- Tiến trình này thực sự đang dùng Python nào?
- Tổ hợp Python, phụ thuộc và nền tảng nào được ứng dụng cam kết hỗ trợ?
- Có thể dựng lại và kiểm thử tổ hợp đó từ một môi trường sạch không?

## 1. Phân biệt phiên bản Python, bản cài đặt và môi trường ảo

### 1.1. Phiên bản không đồng nghĩa với môi trường

Trong phiên bản dạng `3.12.7`:

- `3` là phiên bản chính.
- `12` là phiên bản phụ, thường gắn với thay đổi ngôn ngữ, thư viện chuẩn và giao diện cho phần mở rộng native.
- `7` là bản vá trong nhánh đó.

Đây chỉ là ví dụ cách đọc số phiên bản, không phải đề xuất bản vá để cài. Khi triển khai, chọn bản vá còn được hỗ trợ và đã được nhóm phê duyệt tại thời điểm thực hiện.

Hai bản Python cùng số phiên bản vẫn có thể khác nhau về kiến trúc CPU, cách biên dịch, thư viện hệ thống hoặc nhà phân phối. `Python 3.12` trên Linux x86-64 và `Python 3.12` trên macOS ARM64 không phải hai môi trường có thể sao chép thư mục cài đặt cho nhau.

### 1.2. Bốn lớp cần quản lý

| Lớp | Ví dụ | Trách nhiệm |
|---|---|---|
| Bản cài trình thông dịch | Một executable Python 3.11 hoặc 3.12 | Cung cấp runtime và thư viện chuẩn |
| Bộ chọn phiên bản | Trình quản lý phiên bản, `PATH`, launcher | Quyết định lệnh `python` trỏ đến đâu |
| Môi trường ảo | `.venv` tạo bằng `venv` | Tách các gói đã cài của dự án |
| Bộ phụ thuộc và cấu hình | Metadata dự án, tệp khóa, biến môi trường | Xác định ứng dụng được dựng và chạy như thế nào |

`venv` không tải một nhánh Python mới. Nó tạo môi trường từ Python đang thực thi lệnh tạo môi trường. Muốn có môi trường Python 3.12, trước hết cần một bản cài Python 3.12 phù hợp.

```text
Máy phát triển
├── Python 3.11 ──> dự án A/.venv
└── Python 3.12 ──> dự án B/.venv
                  └─> môi trường kiểm thử A trên Python 3.12
```

Một dự án có thể cần nhiều môi trường kiểm thử, nhưng mỗi môi trường chỉ gắn với một trình thông dịch cụ thể.

```mermaid
flowchart TD
    A["Chính sách Python và nền tảng hỗ trợ"] --> B["Chọn bản cài interpreter cho từng tổ hợp"]
    B --> C["Tạo môi trường ảo mới"]
    C --> D["Xác minh executable và phiên bản"]
    D --> E["Cài artifact và bộ phụ thuộc phù hợp"]
    E --> F["Kiểm tra metadata, kiểm thử và smoke test"]
    F --> G{"Mọi tổ hợp bắt buộc đều đạt?"}
    G -->|Có| H["Ghi bằng chứng và công bố phạm vi hỗ trợ"]
    G -->|Không| I["Khoanh vùng lỗi theo interpreter, phụ thuộc hoặc nền tảng"]
    I --> B
```

Mỗi lượt đi qua sơ đồ đại diện một tổ hợp thực sự, không phải chỉ đổi tên thư mục. Nhánh lỗi quay lại bước chọn và dựng môi trường để tránh sửa chồng lên môi trường đã mất khả năng truy vết.

### 1.3. Kích hoạt môi trường chỉ thay đổi cách tìm lệnh

Lệnh kích hoạt thường đưa thư mục chứa executable của môi trường lên đầu `PATH` và điều chỉnh dấu nhắc. Nó không biến đổi một tiến trình Python đã chạy và không sửa mọi cấu hình của IDE, notebook hay dịch vụ hệ thống.

Vì vậy:

```bash
source .venv/bin/activate
python -m pip --version
python -c "import sys; print(sys.executable)"
```

hai lệnh cuối mới là bằng chứng về Python và pip đang được dùng. Chuỗi `(.venv)` trên dấu nhắc chỉ là tín hiệu hỗ trợ.

Có thể bỏ qua kích hoạt và gọi thẳng executable:

```bash
.venv/bin/python -m pip --version
.venv/bin/python -m pytest
```

Đây là cách rõ ràng cho script, CI và cấu hình dịch vụ.

## 2. Định nghĩa “tương thích” trước khi chọn công cụ

Một tổ hợp môi trường chạy được khi các lớp liên quan đều phù hợp. Có thể dùng mô hình kiểm tra sau:

```text
Tương thích ứng dụng
= cú pháp và API Python phù hợp
+ phụ thuộc phù hợp
+ ABI và nền tảng phù hợp
+ cấu hình và dịch vụ ngoài phù hợp
+ hành vi đã được kiểm thử
```

Dấu cộng ở đây có nghĩa là cùng phải đáp ứng, không phải một phép đo số học.

### 2.1. Tương thích cú pháp

Ví dụ cú pháp khai báo bí danh kiểu bằng từ khóa `type` cần Python 3.12 trở lên:

```python
# Không đặt đoạn này trong tệp phải được Python 3.11 đọc.
type Record = dict[str, object]
```

Python phải phân tích cú pháp cả tệp trước khi chạy các nhánh điều kiện. Bọc cú pháp trên trong `if sys.version_info >= (3, 12)` không giúp một trình phân tích cú pháp cũ đọc được nó.

Nếu dự án vẫn hỗ trợ Python 3.11, có thể dùng cách viết tương thích hơn:

```python
Record = dict[str, object]
```

`from __future__ import annotations` thay đổi cách xử lý annotation trong phạm vi của tính năng đó; nó không mở khóa mọi cú pháp của các bản Python tương lai.

### 2.2. Tương thích API và hành vi

Tệp có thể phân tích cú pháp thành công nhưng lỗi khi import một tên chưa có trong thư viện chuẩn của phiên bản đang chạy. Ngoài ra, mã có thể chạy mà cho hành vi khác do thay đổi về cảnh báo, xử lý dữ liệu, thứ tự thực thi hoặc API thư viện.

Khi một tính năng có gói backport, chỉ thêm gói nếu ứng dụng thực sự sử dụng tính năng đó. Không cài backport hàng loạt để tạo cảm giác “đã tương thích”. Ví dụ, nếu cần decorator `override` trên cả Python 3.11 và 3.12:

```python
import sys

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override
```

Tên distribution để cài là `typing-extensions`; tên module để import là `typing_extensions`. Hai cách đặt tên này không nhất thiết giống nhau.

### 2.3. Tương thích phụ thuộc

Một gói có thể hỗ trợ Python 3.11 nhưng không hỗ trợ 3.13; bản mới hơn của chính gói đó có thể lại bỏ hỗ trợ một nhánh Python cũ. Giải phụ thuộc thành công trên một bản Python không chứng minh sẽ giải được trên mọi bản trong dải hỗ trợ.

Ngay cả khi trình giải tìm được một tổ hợp, ứng dụng vẫn cần kiểm thử. Metadata của thư viện không thay thế kiểm chứng hành vi thực tế của ứng dụng.

### 2.4. Tương thích nhị phân và hệ điều hành

Gói thuần Python thường dễ dùng lại giữa các nền tảng hơn gói có thành phần C, C++ hoặc Rust. Với phần mở rộng native, cần xem thêm:

- Nhánh và loại trình thông dịch: CPython không mặc nhiên tương đương PyPy.
- ABI: giao diện nhị phân giữa interpreter và phần mở rộng.
- Hệ điều hành, kiến trúc CPU và thư viện hệ thống.
- Có wheel phù hợp hay phải biên dịch từ mã nguồn.

Wheel có tag như `cp312` thường chỉ đến CPython 3.12; tag `abi3` có ý nghĩa khác về ABI ổn định. Không tự đổi tên wheel để ép cài cho một môi trường khác.

Một wheel Linux dùng được trên một nhóm bản phân phối không đồng nghĩa dùng được trên mọi Linux. Chẳng hạn, môi trường dựa trên glibc và môi trường dựa trên musl có khác biệt quan trọng. Thành công trên máy phát triển chưa đủ để kết luận thành công trong image triển khai.

## 3. Đặt chính sách phiên bản cho ứng dụng

Trước khi cài công cụ quản lý, viết rõ một chính sách nhỏ. Ví dụ cho ứng dụng `taskboard`:

| Nội dung | Chính sách minh họa |
|---|---|
| Nhánh triển khai chính | Python 3.12 |
| Dải Python được cam kết | Python 3.11, 3.12 và 3.13 |
| Trình thông dịch | CPython |
| Nền tảng triển khai | Linux x86-64 |
| Nền tảng phát triển | Linux, macOS hoặc Windows |
| Kiểm chứng bắt buộc | Kiểm thử ứng dụng trên cả ba nhánh; smoke test trên nền tảng triển khai |

Đây là tình huống học tập, không phải tuyên bố về vòng đời hỗ trợ hiện tại của các nhánh Python. Khi áp dụng, đối chiếu vòng đời Python, thư viện và nền tảng hosting tại thời điểm ra quyết định.

Phân biệt ba khái niệm:

1. **Dải hỗ trợ:** người dùng được quyền kỳ vọng ứng dụng chạy ở đâu.
2. **Nhánh mặc định của nhóm:** môi trường thông thường để phát triển và chạy chính.
3. **Phiên bản triển khai cụ thể:** một bản vá và bộ phụ thuộc đã kiểm thử, có thể truy vết.

Một thư viện phát hành cho nhiều người thường cần dải hỗ trợ rộng hơn một dịch vụ nội bộ chỉ chạy trong image do nhóm kiểm soát. Đừng duy trì nhiều nhánh chỉ vì “có thể cài được”. Mỗi nhánh làm tăng chi phí kiểm thử, xử lý lỗi và cập nhật phụ thuộc.

### Khai báo dải hỗ trợ trong metadata

Ví dụ phần liên quan trong `pyproject.toml`:

```toml
[project]
name = "taskboard"
version = "0.1.0"
requires-python = ">=3.11,<3.14"
dependencies = [
    "typing-extensions>=4.8; python_version < '3.12'",
]

[project.optional-dependencies]
test = ["pytest"]
```

Đoạn này minh họa metadata phiên bản và phụ thuộc, không phải toàn bộ cấu hình đóng gói. Dự án vẫn cần cấu hình build và bố cục package phù hợp.

- `requires-python` cho trình cài biết Python nào phù hợp với distribution này.
- Nó không tự cài Python, không đổi executable đang chạy và không tạo môi trường ảo.
- Giới hạn `<3.14` ở đây thể hiện chính sách chủ động chỉ công bố ba nhánh đã xác minh. Không nên sao chép giới hạn trên sang mọi dự án một cách máy móc.
- Dependency marker chỉ thêm `typing-extensions` khi điều kiện đúng. Mã import cũng phải tương ứng với chính sách đó.
- Metadata rộng không phải bằng chứng kiểm thử rộng. Nếu công bố ba nhánh, CI cần có cách xác minh cả ba.

Với ứng dụng chỉ hỗ trợ một nhánh triển khai, một dải như `>=3.12,<3.13` có thể thể hiện chính sách đó. Việc khóa đúng bản vá để dựng image lại là một lớp riêng.

## 4. Cài nhiều bản Python mà không phá Python hệ thống

### 4.1. Nguyên tắc tổ chức

Không thay symlink hoặc ghi đè Python do hệ điều hành quản lý chỉ để dự án dùng bản khác. Các công cụ hệ thống có thể phụ thuộc vào interpreter và gói do hệ điều hành cung cấp.

Một cấu trúc hợp lý:

- Python hệ thống: để hệ điều hành quản lý.
- Python phục vụ phát triển: cài riêng theo người dùng hoặc qua công cụ quản lý phiên bản.
- Gói của dự án: cài trong môi trường ảo của dự án.
- Công cụ dùng chung: có môi trường riêng, tránh trộn với phụ thuộc chạy ứng dụng.

Không dùng `sudo pip install` như cách mặc định để vượt lỗi quyền hoặc lỗi môi trường được quản lý từ bên ngoài. Nếu installer từ chối thay đổi Python hệ thống, tạo môi trường ảo phù hợp thay vì cưỡng ép ghi vào môi trường đó.

### 4.2. Chọn một bộ quản lý phiên bản chính

Có thể sử dụng trình cài chính thức cùng executable có phiên bản, hoặc công cụ như pyenv hay công cụ quản lý môi trường khác. Điều quan trọng là biết công cụ nào sở hữu bản cài đặt và công cụ nào đang chọn interpreter.

| Cách tổ chức | Phù hợp khi | Cần chú ý |
|---|---|---|
| Các bản cài đặt riêng, gọi đường dẫn rõ ràng | Ít nhánh Python, muốn cấu hình trực tiếp | Tránh nhầm `PATH` và nhầm thư mục cài đặt |
| Bộ quản lý phiên bản theo dự án | Nhiều dự án dùng nhiều nhánh | Hiểu cơ chế chọn phiên bản và shim |
| Container hoặc image chuẩn của nhóm | Cần gần môi trường triển khai | Container không thay thế kiểm thử và vẫn cần quản lý phiên bản |

Không bắt buộc phối hợp nhiều bộ quản lý cùng lúc. Nếu một công cụ đã chọn interpreter theo dự án, thêm một công cụ khác cùng sửa `PATH` có thể làm việc chẩn đoán khó hơn.

### 4.3. Ví dụ quy trình với pyenv trên môi trường Unix phù hợp

Trong đoạn dưới, các chuỗi nằm trong dấu `<...>` là chỗ cần thay bằng số phiên bản đầy đủ đã được chọn; không chạy nguyên văn các placeholder.

```text
pyenv install --list
pyenv install <ban-va-3.11-da-duoc-duyet>
pyenv install <ban-va-3.12-da-duoc-duyet>
pyenv install <ban-va-3.13-da-duoc-duyet>
pyenv local <ban-va-3.12-da-duoc-duyet>
```

Sau khi cài và khởi tạo pyenv đúng cho shell đang dùng:

```bash
pyenv version
pyenv which python
python -c "import sys; print(sys.executable); print(sys.version)"
```

Lệnh chọn phiên bản theo thư mục thường tạo hoặc cập nhật `.python-version`. Tệp chọn phiên bản giúp nhóm thống nhất công cụ, nhưng không chứa phụ thuộc và không thay thế `requires-python`.

Nếu dùng cơ chế shell override, lựa chọn trong shell có thể ưu tiên hơn lựa chọn trong thư mục. Nếu gọi một executable bằng đường dẫn tuyệt đối, executable đó không bị thay bằng phiên bản do shim chọn. Khi kết quả khác dự kiến, xem công cụ báo nguồn của lựa chọn phiên bản thay vì chỉ đọc tệp cấu hình.

Một số bản Python được bộ quản lý biên dịch tại máy cài đặt và cần công cụ build cùng header hệ thống. Lỗi build interpreter phải được giải quyết ở lớp này trước khi nghĩ đến môi trường ảo của ứng dụng.

### 4.4. Ví dụ trên Windows khi có Python launcher tương ứng

Nếu máy đã cài launcher hỗ trợ cách gọi `py -3.x`, có thể dùng PowerShell:

```powershell
py -3.11 -c "import sys; print(sys.executable); print(sys.version)"
py -3.12 -c "import sys; print(sys.executable); print(sys.version)"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip --version
```

Các lệnh chọn nhánh chỉ thành công nếu launcher tìm được bản cài tương ứng. Nếu máy dùng một cơ chế quản lý Python khác, dùng lệnh liệt kê và chọn interpreter của cơ chế đó, hoặc gọi đường dẫn tuyệt đối tới `python.exe` đã xác minh.

Không giả định lệnh `python`, lệnh `py` và nút chạy của IDE cùng chọn một bản cài. Chúng là ba điểm cấu hình cần được kiểm tra độc lập.

## 5. Tạo môi trường theo từng interpreter

### 5.1. Tạo và xác minh môi trường chính

Giả sử `python3.12` trên máy đã trỏ đến bản cài 3.12 được chọn:

```bash
python3.12 -m venv .venv
.venv/bin/python -c "import sys; print(sys.executable); print(sys.version)"
.venv/bin/python -m pip --version
```

Không phải mọi hệ thống đều cung cấp tên `python3.12` trong `PATH`. Khi không có, thay bằng đường dẫn tới interpreter do bộ quản lý phiên bản cung cấp.

Dùng `python -m pip` giúp gắn pip với chính interpreter được gọi. Lệnh trần `pip` có thể thuộc môi trường khác. Cùng nguyên tắc này, dùng `python -m pytest`, `python -m uvicorn` hoặc lệnh module tương ứng khi công cụ hỗ trợ.

### 5.2. Tạo nhiều môi trường kiểm thử

Ví dụ trên Unix, sau khi các executable tương ứng đã sẵn sàng:

```bash
python3.11 -m venv .venv-py311
python3.12 -m venv .venv-py312
python3.13 -m venv .venv-py313
```

Tên thư mục giúp nhận diện mục đích; bản thân tên không đảm bảo phiên bản. Vẫn cần kiểm tra `sys.version` trong từng môi trường.

```bash
.venv-py311/bin/python -c "import sys; print(sys.executable, sys.version)"
.venv-py312/bin/python -c "import sys; print(sys.executable, sys.version)"
.venv-py313/bin/python -c "import sys; print(sys.executable, sys.version)"
```

Trong PowerShell, đường dẫn executable có dạng:

```powershell
.\.venv-py312\Scripts\python.exe -c "import sys; print(sys.executable, sys.version)"
```

### 5.3. Không nâng nhánh Python bằng cách sửa môi trường cũ

Môi trường tạo từ Python 3.11 không trở thành môi trường 3.12 chỉ vì bạn đổi `.python-version` hoặc sửa `PATH`.

Khi chuyển nhánh Python:

1. Cài interpreter đích.
2. Tạo môi trường mới với interpreter đó.
3. Cài lại phụ thuộc từ nguồn khai báo hoặc tệp khóa phù hợp.
4. Kiểm thử.
5. Chỉ loại bỏ môi trường cũ khi không còn cần để đối chiếu hoặc quay lại.

Không sao chép `site-packages` từ môi trường cũ. Việc đó bỏ qua quá trình giải phụ thuộc và có thể mang theo extension nhị phân sai ABI.

Không xem tùy chọn cập nhật một `venv` như chiến lược chuyển nhánh Python. Tạo lại là đường đi dễ kiểm chứng hơn, kể cả sau nhiều thay đổi tích lũy trong môi trường.

### 5.4. Môi trường ảo không phải vật phẩm di động

Môi trường có thể chứa symlink, đường dẫn tuyệt đối và script có shebang trỏ tới vị trí cũ. Vì vậy không:

- Commit toàn bộ `.venv` vào kho mã.
- Nén `.venv` trên macOS rồi giải nén để chạy trên Linux.
- Đổi tên hoặc di chuyển thư mục dự án rồi mặc nhiên tin môi trường vẫn đúng.
- Dùng một môi trường dùng chung cho nhiều dự án có bộ phụ thuộc khác nhau.

Thứ cần chuyển giữa các máy là mã nguồn, khai báo môi trường, tệp khóa phù hợp và hướng dẫn dựng lại; không phải thư mục môi trường đã cài trên một máy bất kỳ.

## 6. Tách khai báo phụ thuộc khỏi kết quả đã giải

### 6.1. Ba loại thông tin khác nhau

| Loại | Trả lời câu hỏi | Giới hạn |
|---|---|---|
| Phụ thuộc trực tiếp và dải phiên bản | Ứng dụng cần gì? | Chưa cố định toàn bộ phụ thuộc bắc cầu |
| Constraints | Những phiên bản nào được phép chọn? | Không tự yêu cầu cài mọi gói trong tệp |
| Tệp khóa hoặc bộ pin triển khai | Tổ hợp cụ thể nào sẽ được dựng? | Phạm vi Python/nền tảng phụ thuộc công cụ và nội dung khóa |

Không gọi mọi `requirements.txt` là tệp khóa có đầy đủ tính chất như nhau. Có tệp chỉ liệt kê tên gói, có tệp pin một phần, có tệp pin toàn bộ và kèm hash.

### 6.2. `pip freeze` là ảnh chụp, không tự tạo chính sách

```bash
.venv/bin/python -m pip freeze
```

Kết quả mô tả các distribution đã cài trong môi trường hiện tại theo quy tắc của lệnh. Nó có thể chứa gói thử nghiệm, gói dư hoặc tham chiếu local không phù hợp để chia sẻ. Nó không tự chứng minh khả năng tái tạo trên mọi Python và hệ điều hành.

Để tạo bộ phụ thuộc triển khai, nhóm cần một quy trình giải và khóa có chủ đích, từ môi trường sạch, có kiểm thử. Nếu chọn cách dùng bộ pin riêng cho từng nhánh, cần cập nhật cả các bộ đó và ghi rõ phạm vi áp dụng.

### 6.3. Khóa phụ thuộc cho nhiều môi trường

Có hai hướng thường gặp:

- **Khóa đa môi trường:** công cụ biểu diễn nhiều điều kiện Python/nền tảng trong một tệp. Cần xác minh khóa thực sự bao phủ các tổ hợp nhóm hỗ trợ.
- **Khóa theo tổ hợp:** mỗi nhánh Python hoặc nền tảng có tệp khóa riêng. Dễ thấy phạm vi nhưng có nguy cơ lệch nhau nếu quy trình cập nhật không đồng bộ.

Không suy ra tính đa nền tảng chỉ từ việc tệp có tên `lock`. Ví dụ, bản khóa được tạo trên Linux có thể chưa chứa nhánh phụ thuộc chỉ cần cho Windows, tùy cơ chế của công cụ.

Nếu dùng một requirements đã giải riêng cho Python 3.12 trên Linux, ví dụ cách cài là:

```bash
.venv/bin/python -m pip install -r requirements-py312-linux.txt
.venv/bin/python -m pip check
```

Tên tệp ở trên là quy ước minh họa, không phải tệp có sẵn trong mọi dự án. `pip check` kiểm tra các yêu cầu phụ thuộc đã khai báo trong môi trường đã cài; nó không phát hiện mọi lỗi import, ABI, API hoặc logic ứng dụng.

Chỉ thêm `--require-hashes` khi requirements đã được chuẩn bị đầy đủ cho chế độ kiểm tra hash. Hash hỗ trợ xác minh artifact, không khẳng định artifact đó an toàn hoặc đúng về chức năng.

### 6.4. Không dùng một môi trường bẩn để kết luận tương thích

Nếu kiểm thử chạy nhờ một gói chỉ tồn tại trên máy cá nhân mà không được khai báo, người dùng và CI vẫn thất bại. Khi nghi có phụ thuộc ẩn, tạo môi trường sạch, cài từ nguồn được công bố rồi chạy lại.

Với ứng dụng có thành phần native, còn phải xét gói hệ điều hành. Một gói Python kết nối cơ sở dữ liệu có thể cần thư viện client hoặc công cụ build. Không giải quyết lỗi thiếu thư viện hệ thống bằng cách tùy tiện nâng mọi gói Python.

## 7. Chẩn đoán môi trường bằng bằng chứng

Tạo một báo cáo nhỏ chạy bằng chính interpreter đang nghi ngờ:

```python
# env_report.py
import json
import platform
import sys
import sysconfig

report = {
    "executable": sys.executable,
    "python_version": platform.python_version(),
    "implementation": platform.python_implementation(),
    "platform": sys.platform,
    "machine": platform.machine(),
    "prefix": sys.prefix,
    "base_prefix": sys.base_prefix,
    "inside_standard_venv": sys.prefix != sys.base_prefix,
    "extension_suffix": sysconfig.get_config_var("EXT_SUFFIX"),
}

print(json.dumps(report, ensure_ascii=False, indent=2))
```

Trong môi trường tạo bằng `venv` chuẩn, `sys.prefix != sys.base_prefix` là chỉ dấu hữu ích. Không dùng nó như bộ nhận diện tuyệt đối cho mọi loại môi trường do mọi công cụ cung cấp.

Chạy bằng đường dẫn rõ ràng:

```bash
.venv/bin/python env_report.py
.venv/bin/python -m pip --version
.venv/bin/python -m pip check
```

Khi chia sẻ báo cáo, che phần đường dẫn chứa thông tin riêng nếu cần. Không in toàn bộ biến môi trường để “debug cho nhanh”, vì chúng có thể chứa mật khẩu cơ sở dữ liệu, token hoặc khóa dịch vụ.

### Kiểm tra sai lệch giữa các điểm chạy

| Điểm chạy | Cần xác minh |
|---|---|
| Terminal | Interpreter sau khi shell khởi tạo và chọn phiên bản |
| IDE | Interpreter của workspace, cấu hình run và test |
| Notebook | Kernel thực sự đang chạy, không chỉ terminal khởi động notebook |
| CI | Interpreter được thiết lập cho từng job và bộ phụ thuộc được cài |
| Dịch vụ web | Executable trong cấu hình khởi động tiến trình |
| Tác vụ nền | Interpreter của worker, scheduler và lệnh được gọi từ cron |

Thay lựa chọn trong terminal không tự sửa cấu hình IDE hoặc kernel đang chạy. Dừng và khởi động lại tiến trình khi cần kiểm chứng thay đổi môi trường.

## 8. Xây dựng ma trận kiểm thử tương thích

### 8.1. Chọn các chiều có ý nghĩa

Với `taskboard`, ma trận tối thiểu minh họa là:

| Nhánh Python | Kiểm thử đơn vị | Cài bản đóng gói | Smoke test Linux triển khai |
|---|---|---|---|
| 3.11 | Bắt buộc | Bắt buộc | Theo chính sách hỗ trợ thực tế |
| 3.12 | Bắt buộc | Bắt buộc | Bắt buộc vì là nhánh triển khai chính |
| 3.13 | Bắt buộc | Bắt buộc | Theo chính sách hỗ trợ thực tế |

Nếu công cụ CLI được phát hành cho cả Windows và macOS, cần thêm kiểm thử phù hợp trên hai nền tảng đó. Không nhất thiết nhân mọi chiều thành toàn bộ tích Descartes, nhưng phải giải thích các tổ hợp bị lược bỏ và không công bố rộng hơn phần đã kiểm chứng.

Cần thử cả hai việc khác nhau:

1. **Dựng được môi trường:** giải phụ thuộc, cài package và import thành công.
2. **Ứng dụng hoạt động đúng:** kiểm thử chức năng, tích hợp, entry point và hành vi quan trọng.

### 8.2. Quy trình thủ công rõ ràng cho từng nhánh

Nếu dự án đã có cấu hình đóng gói và extra `test` như ví dụ, một lượt kiểm thử trong môi trường 3.12 có thể là:

```bash
.venv-py312/bin/python -m pip install ".[test]"
.venv-py312/bin/python -m pip check
.venv-py312/bin/python -m pytest -q
```

Thực hiện quy trình tương ứng với executable của 3.11 và 3.13. Không chỉ đổi một biến tên phiên bản trong log trong khi cả ba lượt vẫn gọi cùng executable.

Ví dụ trên kiểm thử theo dải phụ thuộc được khai báo. Nếu mục tiêu là kiểm chứng đúng bộ triển khai đã khóa, thay bước cài bằng quy trình cài bộ khóa và package của dự án do nhóm quy định. Hai mục tiêu này có thể cần các job riêng.

Cài không editable giúp tiến gần hơn tới bản phân phối thực. Một lượt cài editable có ích khi phát triển, nhưng có thể che lỗi thiếu tệp khi đóng gói. Với phát hành, nên dựng artifact và kiểm thử artifact đó trong môi trường sạch; tránh để mã nguồn trong thư mục làm việc vô tình được import thay cho bản đã cài.

### 8.3. Đưa cùng nguyên tắc vào CI

Mỗi job nên:

1. Chọn đúng interpreter và ghi lại phiên bản đầy đủ.
2. Dựng môi trường sạch.
3. Cài đúng bộ phụ thuộc dành cho mục tiêu kiểm thử.
4. Cài ứng dụng hoặc artifact cần xác minh.
5. Chạy `pip check`, kiểm thử và smoke test phù hợp.
6. Lưu kết quả đủ để truy vết phiên bản mã nguồn, Python và bộ khóa.

Không để nhánh bị thiếu interpreter bị bỏ qua âm thầm. Nếu công bố hỗ trợ Python 3.13 nhưng job 3.13 chưa chạy được, đó là khoảng trống kiểm chứng, không phải một lượt kiểm thử đạt.

Cache chỉ là tối ưu hiệu năng. Khóa cache cần xét Python, nền tảng, kiến trúc và nội dung khóa phụ thuộc khi liên quan. Tái sử dụng cache của các wheel phù hợp thường an toàn hơn sao chép nguyên môi trường ảo giữa các job khác nhau. Khi có lỗi khó giải thích, chạy một lượt không dùng cache để tách lỗi môi trường khỏi lỗi mã nguồn.

### 8.4. Kiểm thử cảnh báo khi nâng Python

Một lượt bổ sung trên phạm vi mã nguồn của dự án có thể biến `DeprecationWarning` thành lỗi:

```bash
.venv-py312/bin/python -W error::DeprecationWarning -m pytest -q
```

Cảnh báo từ phụ thuộc có thể làm lượt kiểm thử thất bại dù mã của nhóm chưa trực tiếp sai. Phân loại nguồn và xử lý có chọn lọc; không tắt mọi cảnh báo trên toàn bộ dự án chỉ để CI xanh.

## 9. CLI, dịch vụ web và tác vụ nền phải dùng cùng chính sách

### 9.1. Công cụ dòng lệnh

Script entry point được cài trong môi trường gắn với interpreter của môi trường đó. Nếu có nhiều bản cùng tên trên máy, `PATH` quyết định bản nào được gọi.

Sau khi cài CLI, kiểm tra cả:

- Lệnh gọi qua entry point của bản đã cài.
- Lệnh gọi module, nếu ứng dụng có hỗ trợ `python -m ten_package`.
- Mã thoát, thông báo lỗi, encoding và thao tác với đường dẫn trên nền tảng được hỗ trợ.

Không khắc phục nhầm CLI bằng cách chép file thực thi từ môi trường khác. Cài lại package vào đúng môi trường và kiểm tra nơi lệnh được tìm thấy.

### 9.2. Dịch vụ web WSGI/ASGI

Chọn interpreter cho cả ứng dụng và máy chủ Python phục vụ ứng dụng. Ví dụ, nếu dùng Uvicorn cho một ứng dụng ASGI và đã cài gói tương ứng:

```bash
.venv/bin/python -m uvicorn taskboard.web:app --host 127.0.0.1 --port 8000
```

Tên module và đối tượng `app` chỉ là ví dụ. Mục đích của đường dẫn rõ ràng là bảo đảm server chạy bằng môi trường đã chọn, không phải một bản Uvicorn toàn cục.

Đừng chỉ kiểm thử `import taskboard`. Smoke test web cần xác minh ứng dụng khởi động, route quan trọng phản hồi đúng và kết nối dịch vụ cần thiết hoạt động. Giao thức WSGI hoặc ASGI không xóa khác biệt Python hay nền tảng của web server và phụ thuộc.

### 9.3. Cơ sở dữ liệu và worker nền

Một ứng dụng có thể gồm web process, worker xử lý hàng đợi và scheduler. Nếu mỗi thành phần chạy một interpreter hoặc bộ phụ thuộc khác nhau ngoài chủ đích, lỗi có thể chỉ xuất hiện khi job được lấy ra khỏi hàng đợi.

Cần ghi rõ phiên bản cho từng loại tiến trình và kiểm thử:

- Khả năng kết nối, truy vấn và xử lý giao dịch của driver cơ sở dữ liệu.
- Định dạng thông điệp trao đổi giữa web và worker.
- Khả năng đọc job được tạo trước khi nâng phiên bản.
- Migration dữ liệu và tính tương thích của phiên bản ứng dụng cũ trong quá trình triển khai chuyển tiếp.

Tránh giả định dữ liệu `pickle` sẽ dùng an toàn và ổn định giữa mọi môi trường. Ngoài rủi ro thực thi mã khi nhận dữ liệu không tin cậy, đối tượng được tuần tự hóa còn phụ thuộc module, lớp và phiên bản thư viện. Với giao tiếp giữa dịch vụ, ưu tiên định dạng có schema rõ ràng phù hợp nhu cầu, chẳng hạn JSON, và kiểm thử tương thích schema.

## 10. Giữ môi trường triển khai có thể tái tạo

### 10.1. Mã nguồn giống nhau chưa đủ

Một bản triển khai cần truy vết ít nhất:

```text
phiên bản mã nguồn
+ phiên bản Python đầy đủ
+ bộ phụ thuộc/khóa và artifact
+ nền tảng đích
+ cấu hình khởi động
+ dịch vụ ngoài có liên quan
```

Image container nên được dựng từ nguồn rõ ràng. Nếu dùng tag chỉ nhánh Python, image nhận được có thể thay đổi theo thời gian. Pin image bằng digest tăng khả năng truy vết và tái tạo, nhưng đồng thời đòi hỏi quy trình chủ động cập nhật bản vá bảo mật. “Pin cố định” không có nghĩa “không bao giờ nâng cấp”.

Không đưa `.venv` từ máy cá nhân vào image. Dựng môi trường hoặc cài package trong image cho đúng Python và nền tảng đích.

### 10.2. Chỉ định executable trong cấu hình dịch vụ

Dịch vụ hệ thống thường không đọc file khởi tạo shell của tài khoản phát triển. Vì vậy lệnh `python` chạy đúng trong terminal chưa chứng minh cấu hình service sẽ đúng.

Dùng đường dẫn rõ ràng tới môi trường hoặc dùng một image đã chứa runtime. Với service bên ngoài container, xác minh tài khoản chạy, thư mục làm việc, executable và quyền truy cập dữ liệu. Không dựa vào việc ai đó đã kích hoạt `.venv` trong một terminal.

### 10.3. Bản vá cũng cần kiểm thử

Nâng bản vá trong cùng nhánh thường ít rủi ro hơn đổi nhánh phụ, nhưng không phải cam kết mọi ứng dụng sẽ không bị ảnh hưởng. Vẫn nên dựng lại, chạy bộ kiểm thử và smoke test, nhất là với phần mở rộng native, mã phụ thuộc chi tiết triển khai hoặc hệ thống có yêu cầu vận hành chặt chẽ.

## 11. Quy trình chuyển một ứng dụng sang nhánh Python mới

Ví dụ chuyển nhánh triển khai chính từ 3.11 sang 3.12:

### Bước 1: Kiểm kê ràng buộc

Ghi nhận dải Python trong metadata, bộ phụ thuộc, thư viện native, driver cơ sở dữ liệu, web server, worker và nền tảng hosting. Kiểm tra bản đích có được các thành phần đó hỗ trợ theo yêu cầu của dự án không.

### Bước 2: Tạo nhánh kiểm chứng môi trường mới

Giữ môi trường 3.11 đang làm mốc so sánh. Tạo môi trường 3.12 riêng; không chỉnh sửa tại chỗ môi trường đang dùng để triển khai.

### Bước 3: Giải và cài phụ thuộc có kiểm soát

Nếu cần nâng thư viện để hỗ trợ Python mới, ghi rõ những thay đổi đó. Không gom thêm nâng framework lớn, đổi cơ sở dữ liệu và chỉnh nghiệp vụ không liên quan nếu có thể tránh. Giảm số biến thay đổi giúp xác định nguồn lỗi.

### Bước 4: Kiểm thử từ đơn vị đến vận hành

Chạy unit test, integration test, cài artifact, CLI smoke test, khởi động web và kiểm thử worker. Kiểm tra cảnh báo, thay đổi hành vi và các đường đi lỗi quan trọng.

Không chỉ so thời gian chạy một lệnh đơn lẻ rồi kết luận bản mới nhanh hơn. Nếu hiệu năng quan trọng, dùng cùng workload và điều kiện đo có kiểm soát, đo cả độ trễ, lỗi và mức dùng tài nguyên.

### Bước 5: Triển khai thử và chuẩn bị quay lại

Dựng artifact hoặc image mới, triển khai vào môi trường thử nghiệm rồi theo dõi các chỉ dấu quan trọng. Nếu dùng rollout từng phần, bảo đảm phiên bản cũ và mới có thể cùng trao đổi dữ liệu trong khoảng chuyển tiếp.

Quay lại interpreter cũ không đủ nếu schema cơ sở dữ liệu hoặc thông điệp hàng đợi đã bị thay đổi không tương thích. Kế hoạch quay lại phải xét cả mã, phụ thuộc, cấu hình và dữ liệu.

### Bước 6: Cập nhật cam kết sau khi xác minh

Chỉ sửa dải hỗ trợ, lựa chọn mặc định, tài liệu dựng môi trường và ma trận CI khi đã có bằng chứng phù hợp. Khi bỏ một nhánh hỗ trợ, bỏ có chủ đích và thông báo theo quy trình phát hành của dự án; không để nhánh đó biến mất chỉ vì một job CI bị vô hiệu hóa.

## 12. Sản phẩm mẫu: phát hành CLI trên hai nhánh Python

### Bối cảnh và hợp đồng đầu ra

Nhóm phát hành CLI `taskboard` để chuẩn hóa tiêu đề tác vụ. Riêng sản phẩm mẫu này cam kết **CPython 3.11 và 3.12 trên Linux x86-64**, hẹp hơn chính sách minh họa ba nhánh ở mục 3. Máy thực hành đã có hai interpreter đó; ví dụ không yêu cầu cài hay thay Python hệ thống.

Đầu vào là một đối số tiêu đề, chẳng hạn `"  Viết   tài liệu  "`. Đầu ra thành công là một dòng JSON chứa tiêu đề `Viết tài liệu`, phiên bản Python đầy đủ và executable thực sự, với mã thoát `0`. Chuỗi chỉ chứa khoảng trắng bị từ chối, thông báo đi ra stderr và mã thoát là `2`. Không có phụ thuộc runtime ngoài thư viện chuẩn.

### Bộ mã nguồn hoàn chỉnh

Tạo các tệp dưới đây trong một thư mục dự án trống. Tên thư mục `src` quan trọng vì nó giúp kiểm thử bản đã cài thay vì vô tình import package ngay từ thư mục gốc.

```text
taskboard-demo/
├── pyproject.toml
├── src/
│   └── taskboard/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       └── tasks.py
└── tests/
    └── test_tasks.py
```

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "taskboard"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
dependencies = []

[project.optional-dependencies]
test = ["pytest>=7,<9"]

[project.scripts]
taskboard = "taskboard.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

`src/taskboard/__init__.py`:

```python
"""CLI chuẩn hóa tiêu đề tác vụ."""
```

`src/taskboard/tasks.py`:

```python
def normalize_title(value: str) -> str:
    title = " ".join(value.split())
    if not title:
        raise ValueError("Tiêu đề không được rỗng")
    return title
```

`src/taskboard/cli.py`:

```python
import argparse
import json
import platform
import sys

from taskboard.tasks import normalize_title


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="taskboard")
    parser.add_argument("title", help="Tiêu đề cần chuẩn hóa")
    args = parser.parse_args(argv)
    try:
        title = normalize_title(args.title)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps({
        "title": title,
        "python": platform.python_version(),
        "executable": sys.executable,
    }, ensure_ascii=False))
    return 0
```

`src/taskboard/__main__.py`:

```python
from taskboard.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

`tests/test_tasks.py`:

```python
import pytest

from taskboard.cli import main
from taskboard.tasks import normalize_title


def test_normalize_title():
    assert normalize_title("  Viết   tài liệu  ") == "Viết tài liệu"


def test_reject_empty_title():
    with pytest.raises(ValueError, match="Tiêu đề không được rỗng"):
        normalize_title("  \n\t ")


def test_cli_rejects_empty_title(capsys):
    with pytest.raises(SystemExit) as result:
        main(["  "])
    assert result.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Tiêu đề không được rỗng" in captured.err
```

### Dựng một artifact, kiểm chứng hai môi trường

Các lệnh Bash sau dành cho Linux của tình huống, chạy từ thư mục gốc dự án vừa tạo. `python3.11` và `python3.12` phải là executable đã xác minh; nếu tên này không có, dùng đường dẫn tuyệt đối tới bản cài tương ứng. Mạng hoặc nguồn package nội bộ phải cung cấp được công cụ build và pytest.

```bash
set -eu
PROJECT_ROOT="$(pwd)"
python3.12 -m venv .venv-build
.venv-build/bin/python -m pip install build
.venv-build/bin/python -m build --wheel

for branch in 3.11 3.12; do
    ENV="$PROJECT_ROOT/.venv-py${branch//./}"
    "python$branch" -m venv "$ENV"
    "$ENV/bin/python" -c "import sys; assert sys.version_info[:2] == tuple(map(int, sys.argv[1].split('.'))); print(sys.executable); print(sys.version)" "$branch"
    "$ENV/bin/python" -m pip install "$PROJECT_ROOT/dist/taskboard-0.1.0-py3-none-any.whl[test]"
    "$ENV/bin/python" -m pip check
    (
        cd /tmp
        "$ENV/bin/python" -c "import taskboard; print(taskboard.__file__)"
        "$ENV/bin/python" -m pytest --import-mode=importlib "$PROJECT_ROOT/tests" -q
        "$ENV/bin/python" -m taskboard "  Viết   tài liệu  "
        "$ENV/bin/taskboard" "  Viết   tài liệu  "
        if "$ENV/bin/taskboard" "  "; then
            echo "SAI: CLI đã chấp nhận tiêu đề rỗng" >&2
            exit 1
        else
            code=$?
            test "$code" -eq 2
        fi
    )
done
```

Đường dẫn `taskboard.__file__` phải thuộc `site-packages` của đúng môi trường, không phải `src` trong dự án hay một package trùng tên ở `/tmp`. Nếu thư mục làm việc ngoài dự án có module trùng tên, đổi sang thư mục sạch rồi chạy lại. Không xóa package hay tệp không thuộc dự án để vượt lỗi.

Kết quả kỳ vọng cho **mỗi nhánh** là `pip check` không báo phụ thuộc hỏng, ba kiểm thử đạt, hai cách gọi CLI cho cùng tiêu đề chuẩn hóa và ca rỗng trả mã `2`. Trường `python` phải thuộc nhánh đang kiểm thử; trường `executable` của entry point có thể khác cách biểu diễn đường dẫn symlink nhưng phải cùng môi trường. Đây là tiêu chí để người học chạy xác minh, không phải bản ghi rằng các lệnh đã được thực thi trong bài viết.

Sản phẩm bàn giao gồm wheel, mã kiểm thử và bảng bằng chứng cho hai dòng `3.11/Linux x86-64`, `3.12/Linux x86-64`: phiên bản đầy đủ, executable, kết quả cài, số test, mã thoát CLI và commit nguồn. Các bản vá thực tế phải được ghi sau khi chạy, không điền số giả. Ví dụ này chưa khóa phiên bản build/pytest, nên chỉ minh họa kiểm chứng tương thích; muốn dựng tái tạo cho phát hành phải bổ sung bộ khóa công cụ, hash artifact và môi trường build theo chính sách nhóm.

### Phân tích thiết kế và ngoại lệ

1. **Dải hỗ trợ tường minh:** `>=3.11,<3.13` đi cùng hai lượt kiểm thử; không dùng cú pháp chỉ có từ 3.12 trong package. Giới hạn trên ở đây là hợp đồng bài mẫu, không phải quy tắc chung cho mọi thư viện.
2. **Một wheel, hai môi trường sạch:** package thuần Python cho phép dùng cùng artifact; vẫn phải kiểm thử từng nhánh vì wheel `py3-none-any` không chứng minh tương thích API hay hành vi. Nếu thêm native extension, phải xem lại wheel theo interpreter, ABI và nền tảng.
3. **Tách nghiệp vụ và adapter CLI:** `normalize_title` kiểm thử không cần shell; `main` chuyển lỗi dữ liệu thành hợp đồng CLI nhất quán. `argparse` cũng xử lý thiếu đối số bằng mã `2` thay vì traceback.
4. **Không dựa vào kích hoạt shell:** đường dẫn executable rõ ràng, bố cục `src` và chạy ngoài source tree giúp phát hiện cài sai môi trường hoặc đóng gói thiếu tệp. Báo cáo đường dẫn chỉ dùng để chẩn đoán, cần che thông tin riêng trước khi chia sẻ.

**Nhánh ngoại lệ:** Nếu thiếu interpreter 3.11, vòng lặp phải thất bại tại bước tạo môi trường; không được thay bằng 3.12 rồi ghi kết quả cho cả hai nhánh. Nếu ca rỗng trả `0`, dừng nghiệm thu để sửa adapter và kiểm thử. Nếu cả hai nhánh đạt trên Linux, kết luận vẫn chưa bao gồm macOS, Windows, Python 3.13 hay môi trường web/worker có phụ thuộc khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả cần kiểm tra | Cách sửa cụ thể |
|---|---|---|
| `pip install` thành công nhưng `import` lỗi không thấy module | pip và Python thuộc hai môi trường | So `sys.executable` với `python -m pip --version`; cài bằng đúng interpreter |
| Đổi `.python-version` nhưng ứng dụng vẫn dùng bản cũ | Môi trường ảo hoặc tiến trình đã chạy vẫn gắn với bản cũ | Tạo môi trường mới, chọn lại trong IDE, khởi động lại tiến trình |
| `SyntaxError` chỉ trên Python cũ | Mã hoặc phụ thuộc dùng cú pháp mới | Xác minh phiên bản tối thiểu; đổi cách viết hoặc điều chỉnh dải hỗ trợ có chủ đích |
| `No matching distribution found` | Sai tên gói, nguồn gói, dải phiên bản, Python hoặc không có distribution phù hợp | Đọc điều kiện phiên bản và nguồn index, xác minh Python/nền tảng; không nâng toàn bộ gói ngay |
| Cài trên laptop được, image thất bại khi build wheel | Nền tảng khác hoặc thiếu toolchain/thư viện hệ thống | Xem gói nào cần build, wheel đích và thư viện native liên quan |
| `ImportError` khi nạp extension | ABI, kiến trúc hoặc thư viện động không phù hợp | Dựng lại môi trường trên nền tảng đích và cài đúng artifact |
| IDE chạy được nhưng cron không chạy | Khác executable, thư mục làm việc hoặc biến môi trường | Chỉ định đường dẫn, cấu hình và quyền rõ ràng |
| Chỉ CI lỗi sau khi phục hồi cache | Cache không khớp môi trường hoặc che phụ thuộc ẩn | Chạy sạch, kiểm tra khóa cache và khai báo phụ thuộc |
| `pip check` đạt nhưng web vẫn lỗi | Kiểm tra metadata không bao phủ API, cấu hình và dịch vụ ngoài | Chạy import test, integration test và smoke test đúng điểm khởi động |

Không bắt đầu bằng việc xóa mọi cache, cài lại toàn máy hoặc nâng toàn bộ thư viện. Trước hết lưu bằng chứng về interpreter, gói, nền tảng và lệnh gây lỗi. Sau đó thay một yếu tố có liên quan, kiểm tra lại và ghi nhận kết quả.

## Bài thực hành

### Bài 1. Chọn interpreter và thu bằng chứng

Máy Linux đã có `/opt/python311/bin/python3.11` và `/opt/python312/bin/python3.12`, được xác minh lần lượt là CPython 3.11 và 3.12. Shell hiện dùng Python 3.12. Dự án `invoice-cli` yêu cầu Python 3.11; chưa có môi trường ảo và chưa cần cài thư viện.

**Đầu ra:** Viết các lệnh tạo `.venv-invoice` bằng interpreter đúng, rồi in executable, nhánh Python và vị trí pip. Nêu hai dấu hiệu đủ để phát hiện việc môi trường bị tạo nhầm bằng 3.12. Không sửa Python hệ thống hay `PATH` toàn máy.

### Bài 2. Sửa tương thích cú pháp và API

Một package khai báo `requires-python = ">=3.11,<3.13"`, nhưng `models.py` chứa `type Record = dict[str, object]` và `from typing import override`. CI Python 3.11 báo `SyntaxError`; người sửa chỉ đặt hai dòng đó trong `if sys.version_info >= (3, 12)`. Nhóm cho phép dùng `typing-extensions` làm backport và package thực sự sử dụng `override`.

**Đầu ra:** Viết nội dung thay thế cho phần alias/import và phần `dependencies` trong TOML để cả 3.11 và 3.12 có thể import. Giải thích vì sao điều kiện runtime không giải quyết lỗi cú pháp; liệt kê bằng chứng phải thu trên hai nhánh để xác nhận bản sửa.

### Bài 3. Đánh giá wheel và khóa cache

Một phụ thuộc native chỉ có wheel mang bộ tag `cp312-cp312-manylinux_2_28_x86_64` trong nguồn package được nhóm duyệt. Ba môi trường đích là: **A:** CPython 3.12/Linux glibc 2.31/x86-64; **B:** CPython 3.11/Linux glibc 2.31/x86-64; **C:** CPython 3.12/Linux musl/aarch64. Giả sử pip đủ mới để nhận diện tag này. CI hiện sao chép nguyên `.venv` bằng khóa cache `deps-LOCK_HASH` cho cả ba.

**Đầu ra:** Lập bảng A/B/C nêu wheel là ứng viên hay bị loại theo tag, giải thích nguyên nhân và bước kiểm chứng tiếp theo. Đề xuất khóa cache mới cùng loại dữ liệu nên cache; nêu cách xử lý khi chưa có artifact phù hợp cho B/C mà không đổi tên wheel hoặc bỏ kiểm tra tương thích.

### Bài 4. Chứng minh cùng ứng dụng chạy trên hai nhánh Python

#### Đề bài

Bạn đang chuẩn bị phát hành một CLI nhỏ. Chính sách bài tập là hỗ trợ CPython 3.11 và 3.12; không có dữ liệu sản xuất, không có yêu cầu cài thêm cơ sở dữ liệu hay dịch vụ ngoài.

Tạo package tối thiểu hoặc dùng một dự án thử nghiệm đã có cấu hình đóng gói, với chức năng chuẩn hóa tên tác vụ:

```python
# taskboard/tasks.py

def normalize_title(value: str) -> str:
    title = " ".join(value.split())
    if not title:
        raise ValueError("Tiêu đề không được rỗng")
    return title
```

Viết kiểm thử:

```python
# tests/test_tasks.py
import pytest

from taskboard.tasks import normalize_title


def test_normalize_title():
    assert normalize_title("  Viết   tài liệu  ") == "Viết tài liệu"


def test_reject_empty_title():
    with pytest.raises(ValueError):
        normalize_title("  \n\t ")
```

Yêu cầu thực hiện trên máy thực hành có hai interpreter phù hợp:

1. Tạo hai môi trường độc lập và ghi lại executable, phiên bản đầy đủ của từng môi trường.
2. Khai báo dải Python hỗ trợ là `>=3.11,<3.13` cho riêng bài tập này và khai báo phụ thuộc kiểm thử.
3. Cài dự án theo cùng một quy trình trong từng môi trường, không dùng gói của môi trường còn lại.
4. Chạy `pip check` và hai kiểm thử trong cả hai môi trường.
5. Thêm một CLI entry point hoặc điểm gọi module, rồi kiểm tra mã thoát và kết quả đầu ra trên cả hai nhánh.
6. Đổi lựa chọn phiên bản mặc định của shell và quan sát môi trường ảo đã tạo có tự đổi phiên bản không.
7. Viết một kết luận ngắn: đã xác minh tổ hợp nào, chưa xác minh tổ hợp nào, cần thêm gì nếu phát hành cho nền tảng khác.

Không coi dòng “2 passed” trên một nhánh là kết quả của cả bài. Bằng chứng phải gắn với từng executable và từng môi trường.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

#### Bài 1

```bash
/opt/python311/bin/python3.11 -m venv .venv-invoice
.venv-invoice/bin/python -c "import sys; print(sys.executable); print(sys.version_info[:2]); print(sys.base_prefix)"
.venv-invoice/bin/python -m pip --version
```

Nhánh phải là `(3, 11)`, `sys.base_prefix` phải trỏ về bản cài 3.11 được chọn, và đường dẫn executable/pip phải thuộc `.venv-invoice`. Hai dấu hiệu tạo nhầm bằng 3.12 là nhánh báo `(3, 12)` và `sys.base_prefix` trỏ về bản cài 3.12. Khi đó xác minh bản cài rồi tạo lại môi trường bằng đúng interpreter; chỉ chỉnh dấu nhắc không sửa được môi trường đã tạo sai. Nếu pip nằm ngoài môi trường thì đó là lỗi chọn công cụ cần sửa riêng bằng cách gọi `python -m pip` của đúng môi trường.

#### Bài 2

```python
import sys

Record = dict[str, object]

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override
```

```toml
[project]
requires-python = ">=3.11,<3.13"
dependencies = [
    "typing-extensions>=4.8; python_version < '3.12'",
]
```

Phần TOML được ghép vào metadata hiện có, giữ nguyên tên/version/build của dự án. Parser 3.11 phải đọc cả tệp trước khi xét `if`, nên phải thay cú pháp `type`, không chỉ che bằng điều kiện. Import có điều kiện giải quyết API `override` vì nhánh không được chọn không thực thi; marker chỉ cài backport trên Python cần nó. Tạo hai môi trường sạch, cài package, chạy `pip check`, import `models` và kiểm thử chức năng dùng alias/decorator trên mỗi nhánh; chỉ import thành công chưa đủ chứng minh hành vi toàn ứng dụng.

#### Bài 3

| Đích | Đánh giá từ tag | Hành động |
|---|---|---|
| A | Ứng viên: CPython 3.12, ABI cp312, glibc từ 2.28 và x86-64 đều phù hợp dữ kiện | Kiểm tra danh sách tag bằng `python -m pip debug --verbose`, cài trong môi trường sạch, import và chạy integration test native |
| B | Loại: cp312/cp312 không phải wheel cho CPython 3.11 | Tìm wheel cp311 phù hợp hoặc dựng từ source được duyệt với toolchain đích rồi kiểm thử |
| C | Loại: cả họ libc và kiến trúc đều khác | Tìm wheel musllinux/aarch64 phù hợp hoặc dựng source trên nền tảng đích nếu dự án hỗ trợ |

Tag phù hợp chỉ là điều kiện lựa chọn artifact, không chứng minh mọi thư viện động hay hành vi đều đúng. Nếu nguồn được duyệt chưa có wheel/source phù hợp cho B/C, ghi rõ blocker phát hành và làm việc theo quy trình bổ sung artifact; không báo hai tổ hợp đó đã đạt. Nếu cần thu hẹp cam kết thì đó là quyết định chính sách có chủ đích, không tự thay interpreter để che lỗi.

Cache tệp tải/wheel với khóa chứa **loại interpreter + phiên bản Python + hệ điều hành/họ libc + kiến trúc + hash bộ khóa**, chẳng hạn `CPython-3.12-Linux-glibc2.31-x86_64-LOCK_HASH`; dùng phiên bản đầy đủ khi nội dung cache phụ thuộc bản vá. Đây là mẫu cấu trúc khóa, không phải bản ghi phiên bản đã chạy. Mỗi job vẫn tạo `venv` mới và để installer chọn wheel hợp lệ; không cache nguyên môi trường giữa ba đích. Khóa cache không thể biến một bộ khóa phụ thuộc chỉ dành cho A thành bộ khóa hợp lệ cho B/C.

#### Bài 4. Gợi ý tự đối chiếu

- Hai thư mục môi trường phải báo hai nhánh Python khác nhau như đề bài; không chỉ có tên thư mục khác nhau.
- Đổi lựa chọn mặc định của shell không chuyển một `venv` cũ sang interpreter mới.
- Package kiểm thử phải được khai báo trong cấu hình hoặc quy trình cài, không chỉ có sẵn trên máy.
- Nếu import chỉ thành công khi đứng ở một thư mục đặc biệt trong source tree, cần kiểm tra lại cấu hình đóng gói và cách kiểm thử bản đã cài.
- Kết quả trên hai Python trong cùng một hệ điều hành chưa chứng minh chạy trên hệ điều hành khác.
- Bài tập không yêu cầu khẳng định một bản Python nhanh hơn hoặc an toàn hơn bản còn lại.

Một lời giải có thể dùng bố cục `src`, build backend và hai entry point như sản phẩm mẫu, nhưng phải thêm extra kiểm thử cùng dải hỗ trợ của chính bài này. Trong mỗi môi trường, cài artifact kèm extra `test`, chạy `pip check`, chạy hai test đã cho và kiểm tra CLI với đầu vào hợp lệ/rỗng. Hai test kiểm tra riêng hai hợp đồng nghiệp vụ: chuẩn hóa khoảng trắng và từ chối tiêu đề không có nội dung.

Bảng nghiệm thu tối thiểu có hai dòng theo interpreter, ghi phiên bản đầy đủ, executable, kết quả `pip check`, hai test, stdout/stderr và mã thoát CLI. Sau khi đổi lựa chọn shell, gọi lại đường dẫn Python của môi trường cũ: nhánh không tự đổi vì môi trường vẫn gắn với interpreter tạo nó. Kết luận chỉ nêu hai tổ hợp hệ điều hành/kiến trúc thực tế đã chạy; thêm nền tảng mới đòi hỏi cài và kiểm thử artifact tại đó. Không có log của một nhánh thì nhánh đó chưa được xác minh, dù nhánh còn lại đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thay `.python-version` không làm một `venv` đã tạo bằng Python 3.11 chuyển sang 3.12?
2. `requires-python`, `.python-version` và bộ khóa phụ thuộc giải quyết ba việc khác nhau nào?
3. Vì sao `pip check` đạt vẫn chưa đủ để kết luận một dịch vụ ASGI hoạt động đúng?
4. Điều gì xảy ra nếu dùng cùng một wheel native `cp312-cp312` cho Python 3.11? Tag `abi3` có phải cam kết mọi nền tảng đều chạy được không?
5. Terminal đã kích hoạt đúng môi trường nhưng worker nền vẫn dùng Python khác. Cần kiểm tra ở đâu và vì sao?
6. Khi nào kết quả trên hai nhánh Python ở Linux vẫn chưa đủ cho cam kết CLI chạy trên Windows và macOS?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `.python-version` tác động đến cơ chế chọn interpreter của công cụ ở những lần gọi phù hợp tiếp theo. `venv` giữ liên kết và cấu hình từ bản cài đã tạo nó; muốn đổi nhánh cần tạo môi trường mới, cài lại và kiểm thử, không sửa tên thư mục.
2. `requires-python` mô tả dải phiên bản package chấp nhận; `.python-version` hướng bộ quản lý chọn bản làm việc; bộ khóa xác định tổ hợp phụ thuộc trong phạm vi công cụ hỗ trợ. Không tệp nào trong ba loại tự thay thế cả việc cài interpreter lẫn kiểm thử ứng dụng.
3. `pip check` đối chiếu metadata phụ thuộc đã cài, không chạy route, lifespan, driver cơ sở dữ liệu hay cấu hình. Phải kiểm thử ứng dụng và smoke test đúng lệnh khởi động ASGI để phát hiện lỗi ngoài metadata.
4. Installer tuân thủ tag sẽ loại wheel `cp312-cp312` trên CPython 3.11. `abi3` liên quan ABI ổn định của CPython, vẫn có giới hạn phiên bản tối thiểu và nền tảng/kiến trúc; nó không biến wheel thành artifact dùng trên mọi máy.
5. Kiểm tra executable trong cấu hình worker/scheduler, tài khoản chạy, thư mục làm việc và cấu hình triển khai; ghi `sys.executable` ngay trong tiến trình nghi ngờ. Worker không kế thừa thay đổi từ một terminal không khởi động nó, và tiến trình đã chạy cần được khởi động lại theo quy trình.
6. Hai lượt trên Linux mới bao phủ hai nhánh ở nền tảng đó. Nếu công bố Windows/macOS, cần thêm tổ hợp và smoke test CLI tương ứng vì đường dẫn, encoding, entry point và phụ thuộc native có thể khác; không suy ra từ wheel thuần Python hoặc từ unit test đơn lẻ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ CPython/PyPy, nhánh Python, hệ điều hành và kiến trúc được cam kết, không chỉ ghi “Python 3”.
- [ ] Đối chiếu `requires-python` và dependency marker với cú pháp/API thật; import thành công trên nhánh thấp nhất được hỗ trợ.
- [ ] Xác minh `sys.executable`, phiên bản đầy đủ và `python -m pip --version` cho từng môi trường bắt buộc.
- [ ] Tạo môi trường sạch bằng interpreter đúng, không sao chép `.venv` hoặc `site-packages` từ máy khác.
- [ ] Cài đúng artifact và bộ phụ thuộc dành cho từng tổ hợp; kiểm tra module được import từ bản đã cài, không từ source tree ngoài ý muốn.
- [ ] Xác nhận wheel native khớp interpreter, ABI, libc và kiến trúc, đồng thời chạy import/integration test trên nền tảng đích.
- [ ] Chạy `pip check`, unit test và smoke test CLI/web/worker trong phạm vi thực tế của bản phát hành; ghi kết quả riêng cho từng nhánh.
- [ ] Kiểm tra ca rỗng/sai dữ liệu và mã thoát CLI hoặc đường đi lỗi tương ứng; thiếu interpreter phải làm job thất bại rõ ràng.
- [ ] Chỉ định executable trong IDE, CI và cấu hình dịch vụ, không dựa vào shell đã kích hoạt trên máy cá nhân.
- [ ] Khóa cache theo interpreter/nền tảng/kiến trúc/bộ khóa thích hợp; có ít nhất một lượt dựng sạch để phát hiện phụ thuộc ẩn.
- [ ] Lưu commit, phiên bản Python, bộ khóa, hash artifact và lệnh khởi động; che đường dẫn riêng và không đưa token/biến môi trường bí mật vào báo cáo.
- [ ] Khi nâng Python, xác minh khả năng quay lại của mã, phụ thuộc, schema và thông điệp đang lưu; chỉ cập nhật cam kết sau khi các job bắt buộc đạt.

## 13. Những nguyên tắc cần giữ khi làm việc hằng ngày

- Chọn interpreter trước, tạo môi trường ảo sau; môi trường ảo không phải công cụ tải mọi phiên bản Python.
- Dùng executable rõ ràng và `python -m ...` để giảm nhầm công cụ thuộc môi trường khác.
- Khai báo dải hỗ trợ trong metadata, chọn nhánh làm việc theo dự án và khóa triển khai là các lớp bổ sung cho nhau.
- Tạo lại môi trường khi đổi nhánh Python; không chuyển `site-packages` hoặc sao chép `.venv` giữa các nền tảng.
- Kiểm tra cả cú pháp, API, phụ thuộc, ABI, dịch vụ ngoài và hành vi ứng dụng.
- Chỉ công bố các tổ hợp có kế hoạch kiểm chứng; một lần cài thành công không phải bằng chứng tương thích đầy đủ.
- Gắn phiên bản vào CI, điểm khởi động web, worker và artifact phát hành, không chỉ vào terminal của người phát triển.

Quản lý nhiều phiên bản Python hiệu quả là làm cho việc chọn, dựng lại và xác minh môi trường trở nên rõ ràng. Khi mỗi bản phát hành có thể trả lời chính xác “chạy bằng gì, cài từ đâu và đã kiểm thử ở đâu”, sự khác biệt giữa máy phát triển và môi trường triển khai sẽ dễ kiểm soát hơn.

## Tài liệu tham khảo

- [Python: venv — Creation of virtual environments](https://docs.python.org/3/library/venv.html). Tra cứu cách tạo, kích hoạt, xác minh môi trường và giới hạn khi di chuyển hoặc tạo lại môi trường.
- [Python Packaging User Guide: pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/). Tra cứu metadata dự án, `requires-python`, dependency marker và khai báo entry point.
- [Python Packaging User Guide: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/). Tra cứu ba thành phần interpreter/ABI/platform của wheel và ý nghĩa các họ tag nền tảng.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/). Tra cứu chính xác phạm vi kiểm tra phụ thuộc đã cài và mã thoát, tránh đồng nhất kết quả này với kiểm thử ứng dụng.
- [pyenv: tài liệu chính thức](https://github.com/pyenv/pyenv). Tra cứu cơ chế shim, thứ tự chọn phiên bản và khác biệt giữa cấu hình shell, local và global.
- [Python Developer’s Guide: Status of Python versions](https://devguide.python.org/versions/). Đối chiếu vòng đời hỗ trợ của nhánh Python khi quyết định chính sách thật, thay vì coi số phiên bản trong ví dụ là khuyến nghị hiện tại.
