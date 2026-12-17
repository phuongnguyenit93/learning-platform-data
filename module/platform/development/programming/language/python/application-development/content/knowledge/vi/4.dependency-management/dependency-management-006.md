# Khóa phiên bản và tái lập môi trường bằng công cụ quản lý phù hợp

> **Trọng tâm bài học:** Chọn một công cụ quản lý phụ thuộc làm nguồn chuẩn và dùng tệp khóa để dựng lại môi trường Python từ checkout sạch. **Nguyên tắc cốt lõi:** Khóa cả đồ thị phụ thuộc, kiểm tra tính nhất quán với khai báo và kiểm thử đúng Python, nền tảng, nhóm runtime thay vì coi cài đặt thành công là đủ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt khai báo khoảng phiên bản, tệp khóa, constraints và bản chụp từ `pip freeze`.
- Chọn một luồng quản lý phụ thuộc phù hợp, xác định tệp cần commit và tệp không được lưu vào Git.
- Tạo và kiểm chứng môi trường sạch bằng uv hoặc pip-tools, đồng thời kiểm soát Python, nguồn gói và nhóm phụ thuộc.
- Phát hiện khóa lỗi thời, hash sai và môi trường có gói thừa mà không vô hiệu hóa kiểm tra an toàn.
- Thiết kế quy trình CI, cập nhật có review và truy vết bộ phụ thuộc tới artifact phát hành.

Một ứng dụng Python chạy được trên máy người viết chưa chắc chạy được trên máy đồng nghiệp hoặc trong môi trường phát hành. Hai lần cài đặt cùng câu lệnh có thể nhận các phiên bản khác nhau, chọn gói nhị phân khác nhau hoặc sử dụng một Python khác. Kết quả có thể là lỗi khởi động công cụ dòng lệnh, lỗi tích hợp cơ sở dữ liệu, thay đổi hành vi API hoặc worker tác vụ nền không tương thích với dịch vụ web.

Khóa phiên bản giúp biến quyết định “ứng dụng này được phép dùng những phụ thuộc nào?” thành một đầu vào có thể kiểm tra, lưu trong Git và dùng lại. Tuy nhiên, một tệp khóa không tự mô tả toàn bộ hệ điều hành, cấu hình triển khai, dữ liệu hay bí mật vận hành. Cần xác định rõ phần nào được khóa và phần nào phải kiểm soát bằng quy trình khác.

Bài học này hướng đến **phát triển và phát hành ứng dụng Python**: công cụ dòng lệnh, API, dịch vụ WSGI/ASGI và tiến trình nền. Trọng tâm là chọn công cụ phù hợp, tạo một bộ phụ thuộc đã giải quyết, cài đúng bộ đó và cập nhật có kiểm soát.

## 1. Hiểu đúng thứ cần tái lập

### 1.1. Bốn lớp đầu vào của một lần cài đặt

Có thể hình dung kết quả cài đặt như sau:

```text
Khai báo phụ thuộc + chính sách giải quyết + môi trường đích + nguồn gói
                              |
                              v
                      Bộ giải quyết phụ thuộc
                              |
                              v
                   Kết quả đã khóa phiên bản
                              |
                              v
              Cài đặt vào môi trường ảo được kiểm soát
```

Bốn lớp quan trọng cần phân biệt:

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| Yêu cầu của ứng dụng | `httpx>=0.27,<1` | Biểu đạt khoảng phiên bản mà dự án cho phép |
| Kết quả giải quyết | Một phiên bản HTTPX cụ thể cùng các phụ thuộc bắc cầu | Ghi nhận một phương án tương thích |
| Môi trường thực thi | CPython, phiên bản Python, Linux, kiến trúc CPU | Quyết định những nhánh phụ thuộc và bản phân phối có thể dùng |
| Đầu vào cài đặt | Chỉ mục gói, wheel, sdist, hash, cấu hình cài đặt | Quyết định nguồn và nội dung gói thực sự được lấy về |

**Phụ thuộc trực tiếp** là gói ứng dụng chủ động khai báo, chẳng hạn HTTPX để gọi API hoặc một trình điều khiển cơ sở dữ liệu. **Phụ thuộc bắc cầu** là gói mà các phụ thuộc đó yêu cầu. Khóa riêng phụ thuộc trực tiếp không khóa được toàn bộ đồ thị phụ thuộc.

Ví dụ minh họa, không phải đồ thị phụ thuộc của một phiên bản cụ thể:

```text
Ứng dụng
├── thư viện HTTP A == phiên bản X
│   ├── thư viện TLS B == phiên bản Y
│   └── thư viện kết nối C == phiên bản Z
└── thư viện cấu hình D == phiên bản T
```

Nếu chỉ ghi `A==X` và `D==T`, lần cài sau vẫn có thể chọn `B` hoặc `C` mới. Tệp khóa đầy đủ cần ghi nhận cả những lựa chọn bắc cầu liên quan.

Sơ đồ sau nối bốn lớp đầu vào với các cửa kiểm chứng. Một nhánh thất bại phải quay lại thay đổi có review, không âm thầm giải quyết lại trong lúc phát hành.

```mermaid
flowchart TD
    A["Khai báo trực tiếp và nhóm phụ thuộc"] --> E["Giải quyết bằng công cụ đã chọn"]
    B["Python, hệ điều hành và kiến trúc đích"] --> E
    C["Nguồn gói và chính sách artifact"] --> E
    E --> F["Tệp khóa được review và commit"]
    F --> G["Đồng bộ môi trường sạch với kiểm tra khóa"]
    A --> G
    G --> H{"Khóa nhất quán và cài được?"}
    H -->|Không| I["Dừng, điều tra và gửi thay đổi có review"]
    H -->|Có| J["Kiểm thử phát triển và khởi động runtime"]
    J --> K["Lưu artifact cùng bằng chứng phát hành"]
    I --> A
```

### 1.2. Khai báo khoảng phiên bản không đồng nghĩa với khóa

```text
httpx>=0.27,<1
```

Dòng này cho bộ giải quyết quyền chọn nhiều phiên bản. Đây là một **chính sách chấp nhận**, không phải bằng chứng hai lần cài sẽ giống nhau.

```text
httpx==0.27.2
```

Dòng thứ hai cố định phiên bản của một gói. Nó vẫn chưa cố định toàn bộ phụ thuộc bắc cầu, nguồn gói, artifact hay Python. Con số trên chỉ minh họa cú pháp, không phải khuyến nghị dùng một bản phát hành cụ thể.

Trong một quy trình tốt, hai lớp cùng tồn tại:

- Tệp khai báo diễn đạt nhu cầu và giới hạn tương thích của dự án.
- Tệp khóa ghi kết quả giải quyết được nhóm chấp nhận và kiểm thử.

Không nhất thiết thay mọi khoảng phiên bản trong `pyproject.toml` bằng `==`. Làm vậy có thể khiến việc bảo trì khó hơn mà vẫn không thay thế được khóa toàn bộ đồ thị.

### 1.3. Cài đặt, khóa và đồng bộ là ba việc khác nhau

- **Giải quyết và khóa:** tìm một tập phiên bản thỏa mọi yêu cầu rồi ghi kết quả.
- **Cài đặt:** thêm hoặc cập nhật các gói cần thiết trong môi trường.
- **Đồng bộ:** đưa tập gói của môi trường về tập được yêu cầu, thường bao gồm loại bỏ gói không còn được chọn theo chính sách của công cụ.

Một lệnh cài đặt thông thường không nhất thiết xóa gói thừa. Vì vậy, “đã chạy lệnh cài thành công” chưa chứng minh môi trường giống với tệp khóa. Cách dễ kiểm tra nhất là dựng lại một môi trường ảo mới từ đầu.

### 1.4. Mức tái lập cần cam kết

Với phần lớn ứng dụng, mục tiêu thực tế là:

> Từ cùng mã nguồn, cùng tệp khóa và cùng cấu hình môi trường đích, quy trình cài đặt chọn đúng các phiên bản và artifact phù hợp, hoặc thất bại rõ ràng nếu không thể thực hiện.

Điều này không đồng nghĩa hai thư mục `.venv` sẽ giống nhau từng byte. Đường dẫn tuyệt đối, metadata tạo lúc cài, mã bytecode hoặc bước biên dịch có thể khác. Nếu cần bản dựng giống nhau từng byte, phải kiểm soát thêm công cụ biên dịch, đầu vào dựng, timestamp và quy trình đóng gói.

## 2. Những gì phải quản lý bên cạnh tệp khóa

### 2.1. Phiên bản Python và nền tảng

`requires-python` trong metadata dự án nêu phạm vi Python được hỗ trợ, không tự cố định một trình thông dịch cụ thể. Chẳng hạn:

```toml
requires-python = ">=3.12,<3.13"
```

Khai báo này vẫn cho phép nhiều bản vá của Python 3.12. Nếu nhóm cần tái lập ở mức bản vá, hãy chọn và ghi lại phiên bản đầy đủ trong cấu hình môi trường phát triển và CI. Việc cố định một bản Python không có nghĩa bỏ qua các bản vá bảo mật; cập nhật Python phải là một thay đổi được kiểm thử và phát hành có kiểm soát.

Cùng phiên bản một gói có thể có:

- Wheel riêng cho hệ điều hành hoặc kiến trúc CPU.
- Wheel phụ thuộc ABI của Python.
- Bản nguồn `sdist` cần biên dịch tại máy cài.
- Phụ thuộc chỉ áp dụng theo điều kiện nền tảng.

Ví dụ khai báo điều kiện:

```toml
[project]
name = "python-service-demo"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "httpx>=0.27,<1",
  "colorama>=0.4,<1; sys_platform == 'win32'",
]
```

Ở đây, gói thứ hai chỉ áp dụng khi điều kiện nền tảng đúng. Đây là ví dụ về **environment marker**, không phải cấu hình bắt buộc cho dự án mẫu ở phần sau. Việc Linux không cài gói đó không tự động là sai lệch.

Một tệp khóa đa nền tảng có thể chứa nhiều nhánh hợp lệ và nhiều artifact. Khi cài, công cụ chọn nhánh phù hợp. Không nên diễn giải “đa nền tảng” thành “mọi máy đều nhận cùng một danh sách wheel”.

### 2.2. Nhóm phụ thuộc, extras và vai trò tiến trình

Một ứng dụng web thường có ít nhất hai loại phụ thuộc:

- **Runtime:** framework web, máy chủ WSGI/ASGI, thư viện API, ORM, driver cơ sở dữ liệu và thư viện hàng đợi nếu tiến trình thực sự dùng chúng.
- **Development:** trình kiểm thử, formatter, linter, công cụ đo độ bao phủ và công cụ hỗ trợ phát triển.

Một tệp khóa có thể bao phủ nhiều nhóm, nhưng lệnh cài phải xác định nhóm nào được chọn. Nếu máy chủ ASGI được đặt nhầm trong nhóm phát triển, kiểm thử trên máy cá nhân có thể thành công còn bản triển khai lại thiếu chương trình khởi động.

**Extras** là tập tính năng tùy chọn do một gói công bố, chẳng hạn cú pháp `package[feature]`. **Nhóm phụ thuộc của dự án** là cách nhóm phát triển tổ chức công cụ và môi trường của chính dự án. Hai khái niệm này không nên dùng thay thế nhau.

Nếu API và worker dùng chung một kho mã, có thể dùng chung tệp khóa nhưng cài các nhóm phù hợp với từng vai trò. Nhóm cần ghi rõ cấu hình được triển khai và kiểm thử từng tổ hợp. Không được chỉ kiểm thử môi trường “cài tất cả” rồi suy ra mọi môi trường tối giản đều hoạt động.

### 2.3. Nguồn gói và artifact

Cùng tên và số phiên bản chưa đủ mô tả nội dung nếu nguồn gói có thể thay đổi. Một quy trình đáng tin cậy cần quản lý:

- Chỉ mục gói nào được dùng và gói nào được lấy từ nguồn nào.
- Cách cấp thông tin xác thực cho kho riêng.
- Hash của các artifact khi công cụ hỗ trợ.
- Chính sách dùng wheel hoặc dựng từ mã nguồn.
- Tính sẵn có lâu dài của artifact đã khóa.

Hash xác minh rằng nội dung tải về khớp nội dung được chấp nhận. Hash **không** chứng minh gói không có lỗ hổng, không có mã độc hoặc phù hợp với ứng dụng. Nếu artifact biến mất khỏi kho, tệp khóa có hash cũng không tự khôi phục được artifact đó. Với yêu cầu lưu trữ lâu dài, cần kho lưu artifact hoặc cơ chế mirror phù hợp.

Không đưa token, mật khẩu hay URL chứa thông tin xác thực vào tệp khóa, `pyproject.toml` hoặc lịch sử Git. Với gói nội bộ, cần cấu hình nguồn rõ ràng thay vì để bộ giải quyết tùy ý chọn gói cùng tên từ nhiều kho.

### 2.4. Phụ thuộc ngoài Python

Tệp khóa Python thường không quản lý đầy đủ:

- Thư viện hệ thống mà driver cơ sở dữ liệu hoặc thư viện xử lý ảnh cần.
- Máy chủ cơ sở dữ liệu, Redis hoặc message broker.
- Mã hóa ký tự, múi giờ, locale và biến môi trường.
- Chứng thư tin cậy, dữ liệu cấu hình và bí mật.
- Toolchain và phụ thuộc của bước dựng từ mã nguồn, tùy cơ chế dựng và công cụ.

Đối với dịch vụ WSGI/ASGI, ghi rõ thêm phiên bản nền triển khai, lệnh khởi động và cấu hình vận hành. Đối với container, cố định ảnh nền theo chính sách của nhóm; khi cần định danh bất biến, dùng digest thay vì chỉ dựa vào một tag có thể thay đổi.

## 3. Chọn một công cụ làm chủ quy trình

Không có ích lợi khi một dự án đồng thời xem nhiều tệp khóa do nhiều công cụ tạo ra là nguồn chuẩn mà không có quy tắc đồng bộ.

| Tình huống | Cách tiếp cận phù hợp | Điều cần thống nhất |
|---|---|---|
| Ứng dụng mới, muốn quản lý khai báo, khóa và môi trường trong một luồng | uv với `pyproject.toml` và `uv.lock` | Phiên bản uv, nhóm được cài, chính sách cập nhật |
| Dự án đã tổ chức theo Poetry | Tiếp tục dùng Poetry và `poetry.lock` | Dùng quy trình khóa/cài của Poetry đã được nhóm chuẩn hóa |
| Hệ thống phát hành nhận tệp requirements, muốn giữ quy trình pip | pip-tools để biên dịch tệp khóa, pip để cài | Tệp đầu vào, môi trường biên dịch khóa, kiểm tra hash |
| Dự án đã dùng Pipenv ổn định | Tiếp tục dùng `Pipfile` và `Pipfile.lock` | Lệnh triển khai phải kiểm tra tính nhất quán của khóa |
| Ứng dụng phụ thuộc nhiều vào thư viện native ngoài Python | Xem xét hệ sinh thái quản lý cả môi trường như Conda | Phạm vi nền tảng và cách khóa riêng của hệ sinh thái đó |

Các lựa chọn không có nghĩa hoàn toàn tương đương. Định dạng khóa, khả năng biểu diễn điều kiện và cơ chế đồng bộ khác nhau. Không đổi tên `poetry.lock` thành `uv.lock`, cũng không giả định một tệp `requirements.txt` có cùng ngữ nghĩa với mọi định dạng khóa.

**Lựa chọn mặc định cho ví dụ trong bài là uv.** Phần thay thế bằng pip-tools dành cho dự án cần tệp requirements. Hãy chọn **một** luồng làm nguồn chuẩn; không chạy luồng thứ hai để âm thầm ghi đè kết quả của luồng thứ nhất.

Trong một dự án thực tế, cần lưu cả phiên bản công cụ quản lý được nhóm chấp nhận. Cập nhật công cụ khóa cũng có thể thay đổi định dạng tệp hoặc kết quả giải quyết, nên không để mọi lần chạy CI tự lấy công cụ mới nhất mà không có kiểm soát.

## 4. Sản phẩm mẫu: khai báo, khóa, đồng bộ và kiểm chứng với uv

### Kịch bản và đầu ra nghiệm thu

Một nhóm có công cụ dòng lệnh `python-service-demo` để kiểm tra môi trường trước khi tích hợp tác vụ gọi API. Đầu vào gồm Python 3.12, uv đã được nhóm chọn phiên bản, truy cập được nguồn gói đã phê duyệt, HTTPX là phụ thuộc runtime và pytest chỉ dành cho phát triển. Ví dụ không yêu cầu token, cơ sở dữ liệu hoặc kết nối API thật, nên việc nghiệm thu không phụ thuộc một dịch vụ bên ngoài.

Sản phẩm đầu-cuối gồm mã ứng dụng, hai kiểm thử, khai báo phụ thuộc, `uv.lock` do uv sinh và `.python-version`. Thành viên mới phải dựng được môi trường phát triển từ chúng; runtime phải chạy được cùng ứng dụng khi không cài pytest. Đây là ứng dụng chạy từ mã nguồn, không phải một wheel đã đóng gói.

### 4.1. Tạo đầu vào rõ ràng

Giả sử uv đã được cài theo cách chuẩn của nhóm và có sẵn Python 3.12 tương thích. Các phiên bản trong ví dụ chỉ là phạm vi minh họa cho cơ chế, không phải danh sách phiên bản mới nhất hoặc khuyến nghị bảo mật.

Cấu trúc dự án mẫu:

```text
python-service-demo/
├── pyproject.toml
├── app.py
└── tests/
    └── test_app.py
```

Nội dung `pyproject.toml`:

```toml
[project]
name = "python-service-demo"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "httpx>=0.27,<1",
]

[dependency-groups]
dev = [
  "pytest>=8,<9",
]
```

Đây là ứng dụng chạy từ mã nguồn trong thư mục dự án, chưa cấu hình để dựng và cài chính dự án như một distribution. Khi cần phát hành một wheel hoặc khai báo entry point cho công cụ dòng lệnh, phải bổ sung cấu hình đóng gói thích hợp. Việc khóa phụ thuộc không thay thế phần cấu hình đó.

Nội dung `app.py`:

```python
from importlib.metadata import version
import json
import platform

import httpx


def build_client() -> httpx.Client:
    return httpx.Client(timeout=2.0, follow_redirects=False)


def environment_report() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "httpx": version("httpx"),
    }


if __name__ == "__main__":
    print(json.dumps(environment_report(), ensure_ascii=False))
```

Nội dung `tests/test_app.py`:

```python
from app import build_client, environment_report


def test_client_configuration():
    with build_client() as client:
        assert client.timeout.connect == 2.0
        assert client.follow_redirects is False


def test_environment_report_has_dependency_version():
    report = environment_report()
    assert report["python"]
    assert report["httpx"]
```

Các phép kiểm tra này không gọi API bên ngoài. Chúng chỉ tạo một kiểm tra tối thiểu cho cấu hình ứng dụng và việc nạp phụ thuộc. Khi xây dựng dịch vụ thật, cần thêm kiểm thử hành vi API, truy vấn cơ sở dữ liệu và tác vụ nền có liên quan.

### 4.2. Tạo và lưu tệp khóa

Chạy từ thư mục gốc dự án:

```bash
uv python pin 3.12
uv lock
uv sync --locked
uv run --locked python app.py
uv run --locked python -m pytest
```

Ý nghĩa:

1. `uv python pin 3.12` ghi lựa chọn Python cho dự án vào `.python-version`. Lựa chọn `3.12` cố định dòng minor, chưa cố định bản vá. Khi yêu cầu vận hành chặt hơn, thay bằng phiên bản đầy đủ đã được nhóm chọn và đồng bộ với CI.
2. `uv lock` giải quyết phụ thuộc theo khai báo và tạo hoặc cập nhật `uv.lock`.
3. `uv sync --locked` kiểm tra tệp khóa phù hợp với khai báo rồi đồng bộ môi trường dự án. Nếu cần đổi khóa để thỏa khai báo, lệnh phải thất bại thay vì tự thay khóa.
4. `uv run --locked` chạy lệnh trong môi trường dự án với yêu cầu khóa không được tự cập nhật.
5. Kiểm thử xác minh rằng bộ phụ thuộc được chọn hoạt động với mã hiện tại.

Kết quả in ra từ `app.py` phụ thuộc phiên bản thực tế đã chọn. Không chép một kết quả giả định vào tài liệu như thể đã chạy và xác nhận bộ phiên bản cụ thể.

Đưa vào Git:

```text
pyproject.toml
uv.lock
.python-version
app.py
tests/
```

Không đưa `.venv/`, cache tải gói hoặc thông tin xác thực vào Git. Các thư mục này không phải nguồn chuẩn của môi trường.

Không tự viết hay sửa tay danh sách package trong `uv.lock`. Công cụ cần duy trì mối quan hệ giữa phiên bản, điều kiện, nguồn và artifact. Nếu cần thay đổi phụ thuộc, thay khai báo qua quy trình của công cụ rồi tạo lại khóa.

### 4.3. Kiểm tra việc dựng lại từ trạng thái sạch

Một máy đã cài nhiều gói có thể che giấu thiếu sót. Kiểm chứng bằng một bản checkout sạch hoặc một môi trường CI mới:

```bash
uv sync --locked
uv run --locked python -m pytest
uv run --locked python app.py
```

Điều kiện của lần kiểm chứng:

- Bản checkout có đủ mã nguồn, `pyproject.toml`, `uv.lock` và lựa chọn Python.
- Phiên bản uv theo cấu hình chuẩn của nhóm.
- Môi trường dự án được tạo mới, không kế thừa gói từ môi trường khác.
- Nguồn gói và thông tin xác thực cần thiết được cung cấp đúng cách.
- Lệnh không sửa `pyproject.toml` hay `uv.lock`.

Cache có thể giúp tăng tốc, nhưng không nên là điều kiện duy nhất khiến một artifact còn truy cập được. Một kiểm tra không dùng cache sẽ giúp phát hiện phụ thuộc vào artifact đã biến mất hoặc cấu hình kho gói chỉ tồn tại trên máy cá nhân.

### 4.4. Phân biệt `--locked` và `--frozen`

Hai cờ không mang cùng ý nghĩa:

| Chế độ | Ý nghĩa chính | Dùng khi nào |
|---|---|---|
| `--locked` | Yêu cầu tệp khóa hiện có phù hợp với khai báo; không tự thay khóa | CI và các bước cần phát hiện khai báo thay đổi nhưng chưa khóa lại |
| `--frozen` | Dùng tệp khóa sẵn có mà không kiểm tra khóa đã cập nhật theo khai báo hay chưa | Chỉ khi quy trình đã kiểm tra tính nhất quán ở bước khác và cố ý cần hành vi này |

`--frozen` không phải “khóa mạnh hơn”. Nếu một người sửa `pyproject.toml` nhưng quên cập nhật khóa, chế độ bỏ qua kiểm tra tính mới có thể che giấu sai sót. Trong luồng đơn giản của bài, ưu tiên `--locked`.

### 4.5. Môi trường phát triển và runtime

Với cấu hình mẫu chỉ có nhóm `dev` nêu trên, môi trường phát triển dùng:

```bash
uv sync --locked
uv run --locked python -m pytest
```

Môi trường runtime không cần pytest:

```bash
uv sync --locked --no-dev
.venv/bin/python app.py
```

Lệnh cuối là ví dụ đường dẫn môi trường ảo trên hệ điều hành kiểu Unix. Trong triển khai thật, lệnh chạy phải trỏ tới đúng Python hoặc chương trình đã cài trong môi trường của ứng dụng.

Cần lưu ý: sau khi đồng bộ không có nhóm `dev`, chạy một lệnh `uv run` với lựa chọn nhóm mặc định có thể lại đồng bộ nhóm phát triển. Nếu muốn dùng `uv run` trong runtime của ví dụ này, giữ lựa chọn nhóm nhất quán:

```bash
uv run --locked --no-dev python app.py
```

Nếu dự án cấu hình thêm các nhóm mặc định khác, phải xem toàn bộ lựa chọn nhóm, không suy ra rằng `--no-dev` tự loại mọi công cụ phát triển do nhóm tự đặt tên.

Đối với dịch vụ web, thay `app.py` bằng entry point phù hợp và bảo đảm máy chủ WSGI/ASGI thuộc bộ phụ thuộc runtime. Đối với worker, làm tương tự với chương trình nhận tác vụ. Kiểm thử import thành công chưa đủ chứng minh hai tiến trình khởi động được với cấu hình phát hành.

### 4.6. Phân tích thiết kế và nhánh ngoại lệ

**Ba quyết định thiết kế:**

1. **Một nguồn chuẩn:** `pyproject.toml` thể hiện ý định, `uv.lock` ghi toàn bộ lựa chọn đã giải quyết. Giữ hai vai trò này tách biệt giúp review được lý do nâng cấp lẫn tác động lên phụ thuộc bắc cầu, thay vì sửa khóa bằng tay.
2. **Kiểm thử không dùng mạng:** `build_client` chỉ cấu hình HTTPX; kiểm thử không gửi request. Lỗi kết nối Internet của một API không thể bị nhầm với lỗi tái lập môi trường.
3. **Tách dev/runtime nhưng dùng cùng khóa:** pytest thuộc `dev`; HTTPX thuộc runtime vì ứng dụng import trực tiếp. Kiểm tra cả hai cấu hình phát hiện gói bị đặt sai nhóm mà môi trường “cài tất cả” có thể che giấu.

**Đầu ra và cách nghiệm thu:**

| Bước | Sản phẩm quan sát được | Điều kiện đạt |
|---|---|---|
| Khóa lần đầu | `uv.lock` và `.python-version` bên cạnh mã mẫu | Khóa do uv sinh; không tự chế hash hay danh sách bắc cầu |
| Chạy trong môi trường dev | Hai kiểm thử trong `tests/test_app.py` được thu thập và thành công | Lệnh pytest thoát với mã 0; không gọi API ngoài |
| Chạy báo cáo | Một đối tượng JSON có đúng hai khóa `python`, `httpx`, giá trị là chuỗi phiên bản | Python thuộc phạm vi khai báo; HTTPX khớp bản đã cài từ khóa |
| Checkout sạch | Các lệnh ở 4.3 hoàn tất mà không đổi khai báo/khóa | Có thể xem diff Git; không dựa vào `.venv` cũ |
| Đồng bộ runtime | `app.py` vẫn in báo cáo sau `uv sync --locked --no-dev` | Chạy qua đúng Python runtime; pytest không thuộc tập gói được chọn |

Không chép một file `uv.lock` rút gọn vào ví dụ: tệp thật phải được sinh bởi công cụ trong môi trường đã chọn. Các điều kiện trên là tiêu chí để người học tự nghiệm thu, không phải tuyên bố bài học đã chạy thử một bộ phiên bản cụ thể.

**Nhánh ngoại lệ có thể tái hiện:** Sau khi đã có khóa hợp lệ, thêm `"packaging>=24,<25"` vào danh sách `dependencies` của bản sao bài mẫu nhưng chưa chạy `uv lock`. Gói này thêm một yêu cầu runtime mới, nên `uv sync --locked` phải thất bại nếu khóa chưa chứa kết quả phù hợp; CI dừng trước kiểm thử/phát hành. Cách sửa là xem xét yêu cầu mới, chạy `uv lock`, review diff của cả khai báo lẫn khóa rồi kiểm tra lại môi trường sạch. Nếu thay đổi là nhầm lẫn, hoàn nguyên dòng khai báo. Không đổi sang `--frozen` chỉ để vượt cửa kiểm tra.

**Trường hợp biên khác:** Nếu khóa còn nhất quán nhưng kho gói mất quyền truy cập hoặc artifact cần thiết không còn, lệnh cài vẫn có thể thất bại. Giữ khóa để điều tra, kiểm tra quyền và kho lưu artifact; không bỏ hash hoặc lấy ngẫu nhiên gói từ một nguồn khác. Đây là ranh giới giữa “đã khóa lựa chọn” và “bảo đảm các đầu vào luôn sẵn có”.

## 5. Luồng thay thế: pip-tools và requirements có hash

Luồng này phù hợp khi hạ tầng triển khai dùng pip và nhận tệp requirements. Tên `requirements.lock` dưới đây là quy ước của dự án; pip đọc nội dung tệp, không yêu cầu phần mở rộng phải là `.txt`.

### 5.1. Tách tệp do người sửa và tệp được sinh

Tạo `requirements.in` để người phát triển sửa:

```text
httpx>=0.27,<1
```

Trong môi trường công cụ đã được chuẩn hóa, có phiên bản Python, pip và pip-tools được nhóm quản lý, chạy:

```bash
pip-compile --generate-hashes --output-file=requirements.lock requirements.in
```

`pip-compile` giải quyết các phụ thuộc và ghi phiên bản chính xác cùng hash cho những artifact được phép theo kết quả biên dịch. Đưa cả `requirements.in` và `requirements.lock` vào Git. Không sửa tay hash và không thay hash bằng một chuỗi minh họa.

Kết quả biên dịch có thể phụ thuộc Python, nền tảng, cấu hình chỉ mục và phiên bản công cụ. Không mặc định coi tệp được sinh trên một nền tảng là khóa phổ quát cho mọi nền tảng. Nếu cần các khóa riêng, đặt tên rõ mục tiêu, chẳng hạn `requirements-linux-py312.lock`, và kiểm thử đúng nơi sử dụng. Các tên này là ví dụ quy ước, không phải định dạng bắt buộc của pip-tools.

### 5.2. Cài vào môi trường ảo mới

Trong một checkout sạch, dùng Python đúng mục tiêu để tạo môi trường và cài:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python -m pip check
```

Các lệnh trên minh họa môi trường Unix. Chúng giả định `.venv` chưa tồn tại và `python3.12` là trình thông dịch đúng mục tiêu của nhóm.

`--require-hashes` yêu cầu việc cài đặt đáp ứng chế độ kiểm tra hash của pip. Với bộ phụ thuộc kiểu này, phải khóa đầy đủ phiên bản và cung cấp hash cho các yêu cầu cần cài; không chỉ hash một vài gói trực tiếp. Khi nội dung tải về không khớp, quy trình phải dừng, không bỏ kiểm tra để “chạy cho xong”.

`pip check` kiểm tra sự tương thích metadata phụ thuộc của các gói đã cài. Nó không kiểm chứng tính đúng đắn nghiệp vụ, cũng không tự chứng minh môi trường không có gói thừa hoặc mọi artifact đúng nguồn mong muốn.

Nếu cài vào môi trường cũ, `pip install -r requirements.lock` không bảo đảm xóa tất cả gói thừa. Có thể dùng quy trình đồng bộ với pip-tools, nhưng phải xác định đúng môi trường đích và bảo vệ công cụ quản lý cần thiết. Với CI, môi trường ảo mới thường dễ hiểu và dễ kiểm chứng hơn việc sửa một môi trường đã dùng lâu ngày.

### 5.3. Tệp constraints không thay thế danh sách cần cài

Phân biệt:

```bash
python -m pip install -r requirements.lock
```

và:

```bash
python -m pip install -c constraints.txt some-package
```

- `-r` đưa yêu cầu từ tệp vào tập cần cài.
- `-c` chỉ giới hạn các phiên bản được phép nếu một gói được yêu cầu ở nơi khác.

Một gói chỉ xuất hiện trong constraints không tự được cài. Constraints hữu ích để áp chính sách dùng chung, nhưng không tự tạo ra một manifest đầy đủ cho ứng dụng.

### 5.4. Vì sao không mặc định dùng `pip freeze` làm quy trình khóa?

`pip freeze` hữu ích để quan sát và ghi lại trạng thái gói của một môi trường. Tuy nhiên, nếu môi trường đã bị dùng lẫn nhiều mục đích, kết quả có thể chứa:

- Gói thử nghiệm không còn được ứng dụng dùng.
- Công cụ phát triển không nên có trong runtime.
- Gói bắc cầu nhưng không có thông tin rõ về yêu cầu trực tiếp ban đầu.
- Tham chiếu editable hoặc đường dẫn chỉ tồn tại trên máy cá nhân.

Dữ liệu đó không tự cung cấp chính sách tương thích, hash artifact hay bằng chứng ứng dụng thật sự cần mọi gói. Một bản freeze từ môi trường sạch có thể dùng trong một quy trình phù hợp, nhưng không nên nhầm “chụp lại máy hiện tại” với “thiết kế đầu vào tái lập của dự án”.

Với ứng dụng cần bảo trì lâu dài, nên giữ tệp khai báo có chủ đích và sinh khóa bằng công cụ giải quyết thay vì lấy môi trường cá nhân làm nguồn sự thật duy nhất.

## 6. Đưa tệp khóa vào CI và quy trình phát hành

### 6.1. CI phải kiểm tra, không âm thầm sửa khóa

Một luồng tối thiểu:

```text
Checkout mã và khóa
        |
        v
Chuẩn bị Python + công cụ quản lý đúng cấu hình
        |
        v
Đồng bộ ở chế độ kiểm tra khóa
        |
        v
Chạy kiểm thử và kiểm tra tích hợp
        |
        v
Dựng gói hoặc artifact triển khai
        |
        v
Kiểm tra khởi động ở cấu hình runtime
```

Với dự án uv mẫu:

```bash
uv sync --locked
uv run --locked python -m pytest
```

Những lệnh này chỉ mô tả phần quản lý phụ thuộc và kiểm thử. Hệ thống CI vẫn cần chuẩn bị uv và Python theo phiên bản đã chấp nhận. Không để việc chuẩn bị công cụ biến thành một lần cập nhật không được xem xét.

Nếu `pyproject.toml` và `uv.lock` không nhất quán, CI phải báo lỗi. Người phát triển sửa khai báo hoặc tạo lại khóa rồi gửi cả hai cùng thay đổi. Không chữa lỗi này bằng cách cho CI tự chạy một lần giải quyết mới rồi tiếp tục phát hành mà không review.

### 6.2. Cache là tối ưu hóa, không phải nguồn chuẩn

Nếu cache phụ thuộc được dùng, khóa cache nên xét ít nhất các thành phần liên quan:

```text
hệ điều hành + kiến trúc + Python + công cụ + nội dung tệp khóa
```

Không dùng tên nhánh đơn thuần làm bằng chứng cache còn phù hợp. Ưu tiên cache tải gói hoặc cache dựng do công cụ hỗ trợ. Tái sử dụng nguyên thư mục môi trường ảo giữa các Python hoặc đường dẫn khác nhau có thể gây lỗi khó chẩn đoán.

Một kiểm thử quan trọng là: khi cache trống, cùng đầu vào vẫn dựng và chạy được. Nếu chỉ cache cũ mới giúp cài thành công, quy trình chưa tái lập đáng tin cậy.

### 6.3. Cập nhật chủ động, theo thay đổi nhỏ

Không khóa phiên bản rồi bỏ mặc vô thời hạn. Hãy tách hai loại thay đổi:

- **Thay đổi yêu cầu:** thêm gói, bỏ gói hoặc thay khoảng tương thích trong khai báo.
- **Làm mới lựa chọn trong khoảng hiện tại:** cập nhật những phiên bản đã khóa mà không đổi nhu cầu của ứng dụng.

Ví dụ với uv, khi chủ động nâng một gói trong phạm vi được cho phép:

```bash
uv lock --upgrade-package httpx
uv sync --locked
uv run --locked python -m pytest
```

Nếu phiên bản muốn dùng nằm ngoài khoảng khai báo, trước hết phải thay đổi khoảng đó có chủ đích. Một lệnh nâng cấp không nên được dùng để che giấu xung đột với chính sách phiên bản.

Với pip-tools:

```bash
pip-compile --upgrade-package httpx --generate-hashes --output-file=requirements.lock requirements.in
```

Sau đó dựng môi trường mới và chạy kiểm thử như phần trước. Đây là một đợt thay đổi mới cần xem xét, không phải lệnh chạy tự động trong mọi lần triển khai.

Khi review diff của khóa, chú ý:

- Gói trực tiếp nào thay đổi và lý do thay đổi.
- Các phụ thuộc bắc cầu thay đổi theo.
- Nguồn gói hoặc URL artifact có thay đổi không.
- Gói mới xuất hiện và gói cũ bị loại bỏ.
- Điều kiện Python, nền tảng và nhóm phụ thuộc có thay đổi không.
- Kết quả kiểm thử các tiến trình thực sự phát hành.

Không dựa riêng vào việc số phiên bản tăng ít hay nhiều để suy ra thay đổi an toàn. Một bản vá cũng cần được xác nhận trong ngữ cảnh ứng dụng.

### 6.4. Gắn môi trường với một lần phát hành

Mỗi lần phát hành nên truy ra được:

| Thành phần | Bằng chứng cần có |
|---|---|
| Mã nguồn | Commit hoặc tag phát hành |
| Bộ phụ thuộc | Tệp khóa thuộc cùng commit |
| Python | Phiên bản và loại trình thông dịch dùng để dựng/chạy |
| Công cụ | Phiên bản công cụ khóa/cài quan trọng |
| Nền hệ thống | Ảnh nền hoặc mô tả môi trường đích |
| Artifact | Wheel, image hoặc gói triển khai được lưu với định danh rõ ràng |
| Kiểm thử | Kết quả trên cấu hình và nền tảng liên quan |

Rollback ưu tiên đưa lại artifact đã kiểm thử cùng cấu hình tương ứng. Nếu chỉ quay mã nguồn về commit cũ nhưng cài lại phụ thuộc theo khoảng mở, đó chưa phải khôi phục môi trường cũ.

Tệp khóa cũ cũng không bảo đảm migration cơ sở dữ liệu có thể đảo ngược. Quản lý phiên bản phụ thuộc và quản lý thay đổi dữ liệu là hai phần phối hợp, không thay thế nhau.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân / hệ quả cần kiểm tra | Cách xử lý có kiểm soát |
|---|---|---|
| Máy cá nhân chạy được, CI lỗi thiếu gói | Gói chỉ tồn tại ngoài khai báo hoặc ở nhóm không được cài | Tái hiện trên môi trường mới; đưa gói được import trực tiếp vào đúng nhóm của `pyproject.toml`, chạy `uv lock` rồi `uv sync --locked` và kiểm thử |
| CI báo khóa không còn phù hợp | Khai báo đổi nhưng chưa cập nhật khóa | Giữ `--locked`; nếu thay đổi có chủ đích thì chạy `uv lock` ở nhánh phát triển, review diff khai báo/khóa và commit cả hai trước khi chạy CI lại |
| Cùng khóa nhưng một nền tảng không cài được | Marker, wheel, ABI hoặc thư viện hệ thống không phù hợp | Đọc tên artifact lỗi, đối chiếu Python/OS/kiến trúc của đích; nếu thiếu wheel thì chọn bản có wheel tương thích hoặc chuẩn hóa toolchain/thư viện hệ thống để dựng từ nguồn, rồi kiểm thử đúng đích |
| Tải gói thất bại dù phiên bản đã khóa | Kho riêng thiếu quyền, mạng lỗi hoặc artifact không còn | Phân biệt lỗi xác thực, kết nối và không tìm thấy artifact từ thông báo; cấp lại quyền qua secret hoặc khôi phục artifact từ kho được phê duyệt, không tùy tiện đổi sang nguồn khác |
| Hash không khớp | Tệp tải sai, cache hỏng, cấu hình nguồn sai hoặc nội dung khác kỳ vọng | Dừng cài, đối chiếu khóa đã review và nguồn; thử tải lại không dùng cache nhưng vẫn giữ kiểm tra hash. Nếu vẫn sai thì điều tra nguồn, không xóa hash |
| Bộ giải quyết báo xung đột | Các yêu cầu không có giao hoặc Python không phù hợp | Đọc chuỗi ràng buộc; ví dụ `A<2` và `A>=2` không thể cùng thỏa. Xác định yêu cầu cần thay hoặc gói cha cần nâng, sửa khai báo có review rồi giải quyết và kiểm thử lại; không ép `--no-deps` |
| Runtime thiếu lệnh máy chủ | Máy chủ chỉ được cài gián tiếp hoặc nằm trong nhóm phát triển | Chuyển máy chủ cần dùng sang phụ thuộc runtime, khóa lại rồi khởi động entry point thật sau `uv sync --locked --no-dev`; kiểm thử môi trường dev không thay thế bước này |
| Môi trường vẫn có gói không nằm trong bộ cần dùng | Cài chồng lên môi trường cũ làm giữ lại gói thừa | Với pip, tạo `.venv` mới rồi cài `--require-hashes -r requirements.lock` thay vì tiếp tục cài chồng; với mẫu uv, dùng `uv sync --locked --no-dev` để đồng bộ đúng runtime và kiểm tra lại |
| Mỗi máy tự tạo diff khóa dù không sửa khai báo | Khác công cụ, cấu hình nguồn hoặc đầu vào môi trường | So sánh phiên bản công cụ/Python và cấu hình chỉ mục; chuẩn hóa chúng theo cấu hình nhóm rồi tạo lại khóa trong môi trường chuẩn, review diff thay vì nhận mọi diff máy cá nhân |

Khi gặp xung đột, tránh dùng `--no-deps`, ép cài chồng hoặc bỏ hash như một cách sửa mặc định. Các thao tác đó có thể tạo ra môi trường mà bộ giải quyết chưa từng xác nhận là hợp lệ. Trước hết cần xác định yêu cầu nào thực sự không tương thích.

Để thu thập thông tin ban đầu mà không thay đổi bộ phụ thuộc, có thể kiểm tra:

```bash
python --version
python -m pip --version
python -m pip check
```

Những lệnh này chỉ có ý nghĩa khi `python` là trình thông dịch của môi trường đang chẩn đoán. Với dự án uv, có thể chạy tương đương qua môi trường dự án hoặc dùng đường dẫn Python trong `.venv`. Không giả định pip ở dòng lệnh luôn thuộc cùng Python với ứng dụng.

## Bài thực hành

Thực hiện các bài độc lập dưới đây trên thư mục hoặc checkout dành riêng cho bài đó. Các bài yêu cầu môi trường mới không được dùng lại `.venv` từ bài khác; không cần đoán phiên bản mới nhất.

### Bài 1 — Phân loại đầu vào và sản phẩm khóa

**Dữ kiện:** Kho mã ứng dụng có `pyproject.toml` khai báo `httpx>=0.27,<1`, `uv.lock` đã được uv sinh, `.python-version` ghi `3.12`, `.venv/`, `.env` chứa token và `tests/`. Đội dự án chọn uv làm công cụ chuẩn, hỗ trợ CPython 3.12 trên Linux.

**Yêu cầu đầu ra:** Lập bảng gồm từng tệp/thư mục, vai trò, có commit hay không và lý do. Nêu hai đầu vào chưa được khóa đủ nếu chỉ có lựa chọn Python `3.12` và khoảng HTTPX; phân biệt phần nào `uv.lock` giải quyết, phần nào vẫn phải quản lý ngoài khóa.

### Bài 2 — Dựng và kiểm tra môi trường runtime

**Dữ kiện:** Một checkout mới chứa đúng `pyproject.toml`, `app.py` và `tests/test_app.py` ở sản phẩm mẫu, nhưng chưa có `uv.lock` hoặc `.venv`. Có sẵn uv đã được nhóm chấp nhận và Python 3.12; chỉ nhóm `dev` được cấu hình mặc định.

**Yêu cầu đầu ra:** Viết chuỗi lệnh tạo khóa, kiểm thử hai hàm rồi đồng bộ runtime không có pytest. Sau đó xuất báo cáo JSON và kiểm tra trực tiếp trong runtime rằng HTTPX import được nhưng pytest không được cài. Ghi rõ tệp sinh ra cần commit và vì sao không dùng một lệnh `uv run` mặc định để kiểm tra runtime sau cùng.

### Bài 3 — Khóa lỗi thời trong CI

**Dữ kiện:** Một nhánh đã khóa HTTPX và pytest theo sản phẩm mẫu. Lập trình viên thêm `packaging>=24,<25` vào `dependencies` nhưng không sinh lại khóa. CI chạy `uv sync --locked` trước kiểm thử và nhận lỗi khóa cần cập nhật.

**Yêu cầu đầu ra:** Viết hai phương án sửa theo hai ý định: phụ thuộc mới là có chủ đích, hoặc được thêm nhầm. Với mỗi phương án, nêu tệp nào phải thay đổi, lệnh kiểm chứng và điều kiện cho phép phát hành. Giải thích vì sao đổi riêng cờ sang `--frozen` không đáp ứng mục tiêu CI.

### Bài 4 — Hash sai và giới hạn của constraints

**Dữ kiện:** Dự án pip-tools có `requirements.in` ghi `httpx>=0.27,<1`, `requirements-linux-py312.lock` do `pip-compile --generate-hashes` sinh cho Linux/CPython 3.12 và chứa đầy đủ phụ thuộc. Lần cài trong môi trường mới dừng vì hash artifact HTTPX không khớp. Đồng thời `constraints.txt` có `packaging==24.2` nhưng không tệp yêu cầu nào cần packaging. Không được dùng dữ liệu hash giả.

**Yêu cầu đầu ra:** Nêu quy trình điều tra hash ít nhất ba bước, lệnh cài lại vẫn bật kiểm tra hash khi đã xử lý nguyên nhân, và kết luận packaging có tự được cài vì constraints hay không. Trình bày khi nào cần sinh và review khóa mới thay vì sửa hash trực tiếp. Không chạy artifact chưa xác minh.

### Bài 5 — Thiết kế quy trình API và worker

Một nhóm phát triển API và worker tác vụ nền dùng chung một kho mã. Dự án khai báo khoảng phiên bản của framework, máy chủ ASGI, driver cơ sở dữ liệu và thư viện hàng đợi. Pytest chỉ dùng cho phát triển. Nhóm muốn lập một quy trình với các yêu cầu sau:

1. Thành viên mới cài được từ checkout sạch.
2. CI phát hiện khai báo thay đổi nhưng chưa cập nhật tệp khóa.
3. Bản runtime không cài pytest nhưng vẫn khởi động được API và worker.
4. Nâng một thư viện API phải được review mà không tạo cập nhật hàng loạt ngoài ý muốn.
5. Có thể truy lại chính xác bộ phụ thuộc của một lần phát hành.

Hãy chọn một trong hai luồng công cụ của bài và trình bày:

- Tệp nào là đầu vào do người sửa, tệp nào là kết quả được sinh.
- Tệp nào phải commit và thư mục nào không được commit.
- Lệnh hoặc bước đồng bộ dành cho phát triển, CI và runtime.
- Cách ghi lựa chọn Python, công cụ và nền triển khai.
- Cách kiểm tra từ môi trường sạch và xử lý diff khóa.
- Những đầu vào ngoài Python mà tệp khóa chưa quản lý.

**Yêu cầu đầu ra:** Một kế hoạch phát hành có các bước từ checkout đến lưu artifact, kèm điều kiện dừng, hai kiểm tra khởi động riêng cho API/worker và hồ sơ truy vết. Không cần tự đoán các phiên bản mới nhất. Hãy chọn các phiên bản được nhóm giả định đã đánh giá và nêu rõ đây là đầu vào của bài tập; không tự bịa tên module hay lệnh khởi động khi dữ kiện chưa cung cấp.

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

### Bài 1 — Bảng phân loại

| Thành phần | Vai trò | Commit? | Vì sao |
|---|---|---|---|
| `pyproject.toml` | Yêu cầu trực tiếp, nhóm, metadata | Có | Thể hiện chính sách tương thích để review và giải quyết lại |
| `uv.lock` | Kết quả giải quyết, nguồn và artifact theo định dạng công cụ | Có | Giữ quyết định phụ thuộc cùng mã nguồn |
| `.python-version` | Lựa chọn trình thông dịch | Có | Thành viên mới và CI có cùng chỉ dẫn chọn Python |
| `.venv/` | Môi trường được dựng tại máy cài | Không | Phụ thuộc đường dẫn và nền tảng; phải tái tạo từ đầu vào |
| `.env` chứa token | Bí mật và cấu hình riêng | Không | Không để lộ thông tin xác thực trong Git |
| `tests/` | Bằng chứng hành vi được kỳ vọng | Có | Cần chạy lại khi khóa hoặc môi trường thay đổi |

Hai khoảng mở cần phân biệt: `httpx>=0.27,<1` chưa chọn một phiên bản và đồ thị bắc cầu; `uv.lock` giải quyết phần đó. `3.12` chưa chọn bản vá cụ thể của Python; phải ghi và quản lý bản vá ở cấu hình môi trường/CI nếu cần mức tái lập này. Khóa không thay thế việc cố định nền hệ điều hành và các thư viện native.

### Bài 2 — Chuỗi lệnh và điều kiện đạt

Chạy ở thư mục gốc của checkout dành riêng cho bài:

```bash
uv python pin 3.12
uv lock
uv sync --locked
uv run --locked python -m pytest
uv sync --locked --no-dev
.venv/bin/python app.py
.venv/bin/python -c "import httpx; import importlib.util; assert importlib.util.find_spec('pytest') is None; print('runtime-ok')"
```

Chuỗi trên giả định Unix như sản phẩm mẫu. Hai kiểm thử phải thành công, báo cáo có chuỗi phiên bản Python và HTTPX, lệnh cuối in `runtime-ok` và thoát mã 0. Kiểm tra dùng trực tiếp Python trong `.venv` nên không gọi cơ chế đồng bộ có thể cài lại dev. Commit `uv.lock` và `.python-version` cùng mã, khai báo, kiểm thử; không commit `.venv`. Ở đây `3.12` vẫn chỉ là lựa chọn minor, đúng mức đầu vào bài cho trước, không phải bằng chứng đã khóa bản vá.

### Bài 3 — Sửa theo đúng ý định

- **Thêm gói là chủ đích:** Giữ dòng packaging trong `pyproject.toml`, chạy `uv lock` bằng công cụ chuẩn, review `uv.lock` và những thay đổi bắc cầu. Commit cả khai báo lẫn khóa, rồi chạy `uv sync --locked` và `uv run --locked python -m pytest` trong checkout sạch; kiểm tra runtime với nhóm phù hợp trước khi phát hành.
- **Thêm gói là nhầm:** Hoàn nguyên riêng thay đổi packaging trong khai báo để trở về ý định đã khóa. Nếu khóa chưa bị sửa thì không cần làm mới khóa; cùng lệnh đồng bộ có kiểm tra và kiểm thử phải thành công.

Đổi sang `--frozen` bỏ qua việc kiểm tra khóa còn cập nhật với khai báo nên có thể tiếp tục với bộ phụ thuộc không phản ánh ý định mới. CI sẽ mất chính điều kiện cần bảo vệ, dù cài đặt có thành công.

### Bài 4 — Điều tra trước khi cài lại

1. Dừng cài khi hash sai; giữ thông tin tên gói, artifact và nguồn được báo lỗi nhưng không công khai token.
2. Đối chiếu khóa trong commit được phê duyệt với bản đang dùng, kiểm tra cấu hình chỉ mục, mirror và quyền truy cập. Không thay khóa để hợp thức hóa nội dung tải về chưa rõ nguồn.
3. Nếu nghi cache hỏng, xác minh lại bằng tải mới từ nguồn đã phê duyệt và vẫn kiểm tra hash. Nếu vẫn sai, điều tra với người quản lý kho gói; không thực thi artifact.
4. Chỉ sau khi xác nhận nguyên nhân và nguồn đúng, thử lại trên môi trường mới. Ví dụ Unix, `.venv` dưới đây chưa tồn tại:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir --require-hashes -r requirements-linux-py312.lock
.venv/bin/python -m pip check
```

Không dùng cache có thể loại trừ một nguyên nhân nhưng không tự bảo đảm nguồn an toàn; hash vẫn bắt buộc. Nếu cần thay đổi phiên bản, nguồn hoặc artifact được chấp nhận theo chính sách, sinh lại khóa bằng công cụ chuẩn cho đúng môi trường đích, review diff và chạy kiểm thử. Không sửa tay một hash để vừa với tệp lạ.

Packaging không tự được cài chỉ vì có trong `constraints.txt`: constraints giới hạn ứng viên của yêu cầu đã có, không bổ sung yêu cầu cài mới. Kết luận này dựa trên dữ kiện không có gói nào trong bài yêu cầu packaging.

### Bài 5 — Một phương án dùng uv

- `pyproject.toml` khai báo trực tiếp các gói thực sự được API và worker sử dụng; máy chủ ASGI và thư viện worker nằm trong runtime, pytest nằm trong `dev`.
- `uv.lock` được sinh bởi công cụ, lưu cùng khai báo và không sửa tay.
- Python được chọn rõ ràng; nếu cần mức bản vá thì không chỉ ghi `3.12`. Phiên bản uv và nền CI cũng được quản lý.
- Thành viên mới và CI dùng `uv sync --locked` từ checkout sạch; CI chạy kiểm thử với dev và dừng khi khóa không nhất quán. Chỉ cho phát hành khi đồng bộ và các kiểm tra đều đạt.
- Runtime dùng `uv sync --locked --no-dev` cho cấu hình chỉ có nhóm dev mặc định như đã giả định. Kiểm tra riêng entry point API bằng yêu cầu sức khỏe cục bộ và entry point worker bằng tác vụ thử được kiểm soát trên broker thử nghiệm. Lấy tên module, cổng, hàng đợi và lệnh thật từ cấu hình ứng dụng; dữ kiện bài không cung cấp nên không thể khẳng định một câu lệnh cụ thể.
- Khi đã triển khai, lệnh khởi động trỏ đúng môi trường runtime và không vô tình đồng bộ dev lại. Nếu API/worker cài các nhóm khác nhau, kiểm tra từng tổ hợp thay vì chỉ kiểm tra “cài tất cả”.
- Cập nhật một gói có chủ đích bằng `uv lock --upgrade-package httpx` nếu đó là gói cần nâng trong dự án, rồi review cả những thay đổi bắc cầu cần thiết, không yêu cầu đồ thị bắc cầu bất biến bằng mọi giá. Khoảng khai báo phải cho phép bản được chọn.
- Mã nguồn, khóa và artifact được liên kết trong hồ sơ gồm commit, phiên bản Python/uv, nền hệ thống, định danh artifact, nhóm được cài và kết quả kiểm thử. Rollback ưu tiên artifact đã lưu và kiểm thử, không giải quyết lại từ khoảng mở.
- `.venv`, cache và bí mật không được commit. Cơ sở dữ liệu, broker, thư viện hệ thống, cấu hình và migration được quản lý ngoài phạm vi khóa Python.

Nếu chọn pip-tools, vẫn phải tách `requirements.in` khỏi kết quả khóa, sinh khóa trong môi trường đích phù hợp, cài vào môi trường mới với kiểm tra hash và tách rõ bộ phụ thuộc phát triển/runtime. Việc có tệp tên `requirements.lock` không tự đáp ứng yêu cầu nếu bên trong còn khoảng mở hoặc thiếu phụ thuộc bắc cầu. Cần thêm bước CI biên dịch kiểm tra bằng công cụ/môi trường chuẩn và so sánh với khóa đã commit; không âm thầm nhận một kết quả khóa mới rồi phát hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `httpx==0.27.2` trong khai báo trực tiếp chưa đủ để tái lập toàn bộ bộ phụ thuộc?
2. `requires-python = ">=3.12,<3.13"` khác lựa chọn một trình thông dịch Python đầy đủ ở điểm nào?
3. Khi nào một tệp khóa đa nền tảng cài danh sách gói khác nhau mà cả hai lần cài vẫn đúng?
4. Vì sao `--frozen` không phải phiên bản “an toàn hơn” của `--locked`?
5. Hash artifact xác minh điều gì, và không chứng minh hai điều gì về chất lượng/an toàn gói?
6. Vì sao `pip check` thành công chưa đủ kết luận môi trường sạch đúng tập gói runtime?
7. Khi cập nhật một gói trực tiếp, có nhất thiết mọi phụ thuộc bắc cầu phải giữ nguyên không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–7</summary>

1. Nó chỉ cố định một gói trực tiếp. Các phụ thuộc bắc cầu vẫn có thể được chọn lại, còn Python, nền tảng, nguồn và artifact chưa được kiểm soát chỉ bởi dòng này.
2. `requires-python` mô tả phạm vi được hỗ trợ, không chỉ định executable hoặc bản vá phải dùng. Cần cơ chế chọn Python cùng cấu hình CI/môi trường nếu muốn cố định trình thông dịch.
3. Khi các nhánh marker hoặc artifact phụ thuộc nền tảng khác nhau, chẳng hạn một gói chỉ áp dụng trên Windows. Tái lập phải được đánh giá theo môi trường đích và nhóm đã chọn, không yêu cầu mọi nền tảng nhận cùng wheel.
4. `--locked` phát hiện khóa cần đổi để khớp khai báo, còn `--frozen` dùng khóa mà bỏ qua kiểm tra tính cập nhật đó. Chế độ sau chỉ phù hợp khi quy trình đã kiểm tra nhất quán ở nơi khác.
5. Hash kiểm chứng nội dung tải về khớp nội dung đã được chấp nhận trong khóa. Nó không chứng minh không có lỗ hổng và không chứng minh không có mã độc; vẫn cần đánh giá nguồn, cập nhật và kiểm thử.
6. `pip check` kiểm tra quan hệ phụ thuộc qua metadata, không loại hoặc báo đầy đủ mọi gói thừa theo ý định dự án và không thay kiểm thử khởi động. Một môi trường cài chồng vẫn có thể vượt kiểm tra này.
7. Không. Bản gói trực tiếp mới có thể cần cập nhật bắc cầu để tạo đồ thị tương thích. Cần review các thay đổi liên quan và kiểm thử, thay vì coi mục tiêu “nâng một gói” là cấm mọi thay đổi bắc cầu.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định đúng một công cụ và một luồng khóa làm nguồn chuẩn; ghi phiên bản công cụ trong cấu hình nhóm.
- [ ] Khai báo đầy đủ phụ thuộc trực tiếp của từng tiến trình, đặt máy chủ API và thư viện worker trong bộ runtime phù hợp.
- [ ] Commit khai báo, khóa do công cụ sinh và cấu hình lựa chọn Python; loại `.venv`, cache và bí mật khỏi Git.
- [ ] Ghi rõ Python, hệ điều hành, kiến trúc và nhóm phụ thuộc được hỗ trợ; kiểm tra từng tổ hợp thực sự phát hành.
- [ ] Dựng được môi trường mới từ checkout sạch mà không sửa khai báo hoặc khóa; CI dừng khi khóa lỗi thời.
- [ ] Kiểm tra nguồn gói và hash theo khả năng công cụ; hash sai phải dừng, không vô hiệu hóa để cài tiếp.
- [ ] Chạy kiểm thử với nhóm phát triển và kiểm tra khởi động riêng trong môi trường runtime không có pytest.
- [ ] Thử dựng với cache trống hoặc bị vô hiệu hóa để xác nhận artifact và quyền truy cập không chỉ còn trên máy cá nhân.
- [ ] Review diff cập nhật gồm gói trực tiếp, bắc cầu, marker, nguồn và artifact; xử lý thay đổi ngoài dự kiến trước khi gộp.
- [ ] Lưu artifact phát hành cùng commit, khóa, cấu hình môi trường và kết quả kiểm thử; ghi phương án rollback không giải quyết lại tùy ý.

## Kết luận

Khóa phiên bản là cách ghi lại một quyết định phụ thuộc đã được chấp nhận, không phải lời hứa rằng mọi máy tính tự nhiên giống nhau. Một quy trình tái lập đáng tin cậy kết hợp **khai báo có chủ đích, khóa đầy đủ, môi trường đích rõ ràng, cài đặt có kiểm tra và kiểm thử trên cấu hình phát hành**.

Với ứng dụng Python, hãy chọn một công cụ làm nguồn chuẩn, lưu tệp khóa cùng mã nguồn và cập nhật bằng các thay đổi có thể review. Khi môi trường sạch vẫn dựng và chạy được mà không tự sửa khóa, nhóm mới có một nền tảng vững để đóng gói, triển khai và bảo trì ứng dụng.

## Tài liệu tham khảo

- [uv — Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/): Tra cứu kiểm tra tính cập nhật của khóa, khác biệt `--locked`/`--frozen` và đồng bộ theo nhóm.
- [uv — Project structure](https://docs.astral.sh/uv/concepts/projects/layout/): Tra cứu vai trò của `pyproject.toml`, `uv.lock` và môi trường dự án, để không nhầm khóa với `.venv`.
- [pip-tools — Tài liệu chính thức](https://pip-tools.readthedocs.io/): Tra cứu `pip-compile`, tạo hash, nâng cấp theo gói và tính phụ thuộc môi trường của kết quả biên dịch.
- [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): Tra cứu chế độ `--require-hashes`, yêu cầu khóa đầy đủ và giới hạn khi cài từ mã nguồn.
- [pip — User guide](https://pip.pypa.io/en/stable/user_guide/): Tra cứu mục Constraints Files và phân biệt tệp giới hạn phiên bản với tập yêu cầu cần cài.
