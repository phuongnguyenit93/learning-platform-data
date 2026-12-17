# Ghi lại điều kiện môi trường để người khác có thể tái tạo dự án

> **Trọng tâm bài học:** Ghi lại mã nguồn, Python, nền tảng, phụ thuộc, cấu hình và các bước xác minh để một người khác dựng được ứng dụng từ môi trường sạch. **Nguyên tắc cốt lõi:** Bàn giao công thức dựng đã kiểm chứng cùng giới hạn của nó, không sao chép môi trường ảo và không đưa bí mật vào hồ sơ dùng chung.

## Mục tiêu học tập

- Phân biệt phạm vi tương thích, tái tạo một bản chạy đã biết và tái lập đầu ra từng byte.
- Thu thập đúng phiên bản interpreter, công cụ, nền tảng và phụ thuộc từ môi trường của dự án.
- Soạn hồ sơ môi trường phân tách khai báo, snapshot/lockfile, cấu hình và bằng chứng kiểm tra.
- Kiểm chứng bản dựng sạch bằng kiểm tra phụ thuộc, kiểm thử và tín hiệu đầu ra cụ thể.
- Chẩn đoán sai khác môi trường và xử lý nguồn phụ thuộc riêng mà không chia sẻ bí mật.

Một ứng dụng chạy được trên máy người viết chưa chắc chạy được trên máy đồng đội, trong CI hoặc trên máy chủ. Mã nguồn có thể giống nhau nhưng trình thông dịch, thư viện hệ thống, tập phụ thuộc, cấu hình và dữ liệu lại khác nhau. Câu trả lời “cài Python rồi chạy” vì thế chưa phải là hướng dẫn tái tạo môi trường.

Trong phát triển ứng dụng Python, hồ sơ môi trường phải đủ rõ để một người không biết cách bạn cài đặt máy có thể lấy một phiên bản mã nguồn, dựng môi trường mới và kiểm chứng kết quả. Điều này áp dụng cho công cụ dòng lệnh, chương trình xử lý tác vụ nền và dịch vụ web chạy bằng WSGI hoặc ASGI.

## 1. Xác định điều cần tái tạo trước khi ghi chép

Có ba mức thường bị đánh đồng:

- **Tương thích:** ứng dụng được hỗ trợ trên một khoảng phiên bản, chẳng hạn CPython 3.12.x và Linux x86-64.
- **Tái tạo một bản chạy đã biết:** người khác dựng lại bộ phiên bản đã được kiểm thử, dùng cấu hình và dữ liệu tương đương, rồi vượt qua cùng bộ kiểm tra.
- **Tái lập đầu ra từng byte:** ngoài môi trường còn phải kiểm soát thời gian, thứ tự dữ liệu, seed ngẫu nhiên, trình biên dịch, tài nguyên bên ngoài và quá trình đóng gói. Một file ghim phiên bản thư viện không tự bảo đảm mức này.

Với phần lớn dự án ứng dụng, mục tiêu ban đầu hợp lý là mức thứ hai. Hãy viết rõ mục tiêu đó cùng tiêu chí đạt. Ví dụ:

> Tại commit được chọn, một môi trường sạch có thể cài phụ thuộc, kiểm tra tính nhất quán của chúng, chạy bộ kiểm thử và khởi động ứng dụng bằng cấu hình mẫu. Không cần sao chép môi trường ảo hay dùng dữ liệu sản xuất.

Phân biệt thêm **phạm vi được hỗ trợ** với **cấu hình đã thực sự kiểm chứng**. Dòng “hỗ trợ Python 3.12” là cam kết của dự án; dòng “đã kiểm tra bằng CPython 3.12.x trên Linux x86-64” là bằng chứng cụ thể. Không suy từ một lần chạy thành công rằng mọi hệ điều hành và mọi bản vá đều hoạt động.

```mermaid
flowchart TD
    A["Định danh mã nguồn và mục tiêu tái tạo"] --> B["Ghi Python, nền tảng và công cụ"]
    B --> C["Lưu khai báo và snapshot hoặc lockfile"]
    C --> D["Mô tả cấu hình, dịch vụ và dữ liệu thử"]
    D --> E["Dựng môi trường mới từ hồ sơ"]
    E --> F["Kiểm tra phụ thuộc và hành vi ứng dụng"]
    F --> G{"Đạt tiêu chí đã ghi?"}
    G -->|Có| H["Lưu bằng chứng và bàn giao"]
    G -->|Không| I["Tìm sai khác và cập nhật công thức"]
    I --> E
```

Nhánh quay lại bắt buộc dựng mới sau khi sửa hồ sơ. Nếu chỉ sửa môi trường hiện có rồi kiểm tra tiếp, một gói cài thủ công có thể che giấu thiếu sót của công thức.

## 2. Hồ sơ môi trường cần chứa những gì?

Ghi những điều có thể làm thay đổi việc cài đặt hoặc hành vi của ứng dụng, không xuất toàn bộ máy tính vào tài liệu.

| Nhóm | Thông tin cần ghi | Vì sao cần |
| --- | --- | --- |
| Mã nguồn | Commit, nhánh phát hành hoặc tag và trạng thái thay đổi cục bộ | Cùng môi trường nhưng khác mã nguồn vẫn có thể cho kết quả khác |
| Python | CPython/PyPy, phiên bản cụ thể đã kiểm tra, khoảng hỗ trợ | Khác bản Python có thể thay đổi cú pháp, ABI và wheel cài được |
| Nền tảng | Hệ điều hành, bản phân phối khi liên quan, kiến trúc CPU | Mã native và thư viện hệ thống phụ thuộc nền tảng |
| Công cụ | Công cụ tạo môi trường, công cụ cài/khóa phụ thuộc, phiên bản của chúng | Bộ giải phụ thuộc và quy tắc cài đặt có thể khác nhau |
| Phụ thuộc Python | Khai báo trực tiếp, bản khóa hoặc snapshot đã giải, nhóm dev/runtime | Người dùng cần dựng đúng nhóm, không cài thiếu thư viện kiểm thử |
| Phụ thuộc hệ thống | Tên gói, phiên bản hoặc nguồn image, lý do cần | Có thư viện Python cần compiler, header hoặc thư viện chia sẻ |
| Cấu hình | Tên biến, bắt buộc hay tùy chọn, mặc định, ví dụ không nhạy cảm | Môi trường ảo không chứa cấu hình ứng dụng |
| Dịch vụ ngoài | Cơ sở dữ liệu, cache, hàng đợi, phiên bản và cách khởi động | Có thể cài xong Python nhưng ứng dụng vẫn không kết nối được |
| Dữ liệu ban đầu | Migration, seed giả lập, file mẫu và cách tạo | Lược đồ hoặc dữ liệu cũ làm sai kết quả kiểm thử |
| Cách chạy | Thư mục làm việc, lệnh CLI/web/worker, cổng, quyền truy cập cần thiết | Import path và cách khởi động có thể khác nhau |
| Xác minh | Lệnh kiểm tra, tín hiệu thành công, ngày và phạm vi đã kiểm chứng | “Không báo lỗi khi cài” chưa chứng minh ứng dụng hoạt động |

Chỉ ghi một yêu cầu khi có cơ sở. Ví dụ, không ghi “bắt buộc Linux” nếu mới chỉ biết nhóm đang dùng Linux; hãy ghi “Linux là nền tảng đã kiểm chứng, Windows chưa được kiểm tra”.

### Những thông tin không nên lưu vào kho mã

Không đưa mật khẩu, token, khóa riêng, chuỗi kết nối thật, bản sao dữ liệu khách hàng, địa chỉ nội bộ nhạy cảm hoặc toàn bộ kết quả `env`/`set` vào hồ sơ môi trường. Các đầu ra chẩn đoán và URL phụ thuộc cũng cần được xem lại trước khi chia sẻ.

Một đường dẫn như `/home/lan/project/.venv/bin/python` có ích khi chẩn đoán trên máy của Lan, nhưng không phải điều kiện để người khác chạy ứng dụng. Hồ sơ dùng chung nên ghi cách chọn đúng interpreter, không yêu cầu sao chép tên người dùng hay đường dẫn tuyệt đối của người viết.

## 3. Thu thập thông tin từ đúng môi trường đang chạy

### 3.1. Xác nhận Python thực sự được gọi

Chạy từ thư mục gốc dự án, sau khi kích hoạt môi trường cần ghi nhận:

```bash
python --version
python -m pip --version
python -c "import sys, platform; print('implementation:', sys.implementation.name); print('python:', platform.python_version()); print('os:', platform.system(), platform.release()); print('machine:', platform.machine()); print('executable:', sys.executable); print('in_venv:', sys.prefix != sys.base_prefix)"
```

Dùng `python -m pip` giúp gắn thao tác với interpreter vừa gọi. Nếu chạy `pip` độc lập, nó có thể trỏ sang Python khác. Kiểm tra `executable` trước khi tin rằng bạn đã ghi nhận đúng môi trường.

Phép so sánh `sys.prefix != sys.base_prefix` là kiểm tra thông dụng cho môi trường tạo bằng `venv`, không phải phép nhận diện mọi loại môi trường, container hoặc trình quản lý Python. Khi dùng công cụ khác, ghi cả cách công cụ đó chọn interpreter.

Trên Windows có thể chọn một Python đã cài bằng Python Launcher, ví dụ `py -3.12`; trên máy Unix có thể có lệnh `python3.12`. Các lệnh này chỉ hoạt động nếu máy đã có bản Python tương ứng. Tài liệu cần nêu cách chuẩn bị Python hoặc nơi xem hướng dẫn của tổ chức, chứ không coi việc tạo `venv` là bước cài Python.

### 3.2. Ghi nhận phụ thuộc và kiểm tra tính nhất quán

Với dự án dùng `pip`, có thể thu thập:

```bash
python -m pip list
python -m pip freeze
python -m pip check
```

Ba lệnh có mục đích khác nhau:

- `pip list` thuận tiện để xem danh sách gói đang cài.
- `pip freeze` tạo các dòng yêu cầu từ trạng thái hiện tại. Cần kiểm tra đầu ra trước khi dùng làm hồ sơ chia sẻ.
- `pip check` kiểm tra tính tương thích của các yêu cầu phụ thuộc mà các gói đã khai báo. Nó không chạy kiểm thử ứng dụng, không kiểm tra kết nối cơ sở dữ liệu và không thay thế kiểm tra bảo mật.

Chỉ lấy snapshot từ môi trường dành riêng cho dự án. Nếu môi trường chứa công cụ thử nghiệm hoặc thư viện của nhiều dự án, `pip freeze` sẽ ghi cả các gói không cần thiết. Ngược lại, một chức năng chưa từng được chạy có thể dùng thư viện chưa được khai báo; một snapshot của máy hiện tại không bảo đảm đã phát hiện hết thiếu sót trong mã nguồn.

### 3.3. Ghi nguồn cài đặt khi nó có ảnh hưởng

Phiên bản gói chưa mô tả hết nguồn gốc của nó. Cần ghi nhận nếu ứng dụng lấy thư viện từ:

- Kho gói riêng thay vì chỉ từ kho công khai.
- Một commit Git cụ thể.
- Một wheel do tổ chức tự xây dựng.
- Một đường dẫn cục bộ hoặc một package đang cài ở chế độ editable.

Đường dẫn cục bộ dạng `file:///home/lan/libs/helper` trên máy người viết không phải nguồn cài có thể dùng ở máy khác. Với phụ thuộc Git, nhánh hoặc tag có thể không đủ để định danh nội dung bất biến; ghi commit đã kiểm chứng khi quy trình yêu cầu. Với kho riêng, ghi cách được cấp quyền và tên cấu hình cần dùng, không ghi token vào URL.

## 4. Chọn đúng nơi lưu: khai báo, bản khóa và hướng dẫn

Không cần đưa mọi thứ vào một file. Một bộ hồ sơ gọn thường gồm các phần sau, tùy quy ước sẵn có của dự án:

```text
project/
├── pyproject.toml              # Metadata và khai báo, nếu dự án dùng nó
├── requirements.in             # Phụ thuộc trực tiếp trong ví dụ dùng pip
├── requirements.snapshot.txt   # Snapshot đã kiểm chứng trong ví dụ
├── .env.example                # Tên cấu hình và giá trị giả an toàn
├── docs/
│   └── environment.md          # Điều kiện, quy trình dựng và bằng chứng kiểm tra
└── tests/                     # Kiểm chứng hành vi quan trọng
```

Đây là sơ đồ minh họa, không phải yêu cầu phải tạo mọi file. Nếu dự án đã có công cụ sinh lockfile, giữ định dạng và quy trình của công cụ đó; không tạo thêm một “nguồn sự thật” cạnh tranh rồi quên cập nhật một trong hai.

### 4.1. Khai báo trực tiếp trả lời “dự án cần gì?”

Ví dụ trong `pyproject.toml`:

```toml
[project]
name = "environment-demo"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
```

Đoạn trên chỉ minh họa metadata và khoảng Python được chấp nhận, không phải cấu hình đóng gói hoàn chỉnh. `requires-python` không cài hay tự lựa chọn Python giúp người dùng. Tương tự, file `.python-version` chỉ có tác dụng với công cụ biết đọc nó; bản thân Python và `venv` không coi đó là lệnh cài interpreter.

Phụ thuộc trực tiếp thể hiện ý định của người bảo trì. Phụ thuộc gián tiếp là gói được kéo vào vì các gói trực tiếp cần chúng. Cần giữ cả ý định lẫn kết quả giải phụ thuộc, thay vì để người tiếp nhận tự đoán gói nào là thiết yếu.

### 4.2. Snapshot trả lời “lần này đã cài gì?”

Một cách đơn giản trong môi trường `pip` là:

```bash
python -m pip freeze > requirements.snapshot.txt
```

Snapshot ghim phiên bản giúp giảm biến động, nhưng không đồng nghĩa với lockfile đầy đủ cho mọi nền tảng:

- Gói được cài có thể phụ thuộc hệ điều hành hoặc phiên bản Python của máy tạo snapshot.
- Một số gói công cụ có thể bị loại khỏi đầu ra mặc định tùy phiên bản Python và `pip`; ghi công cụ cài đặt riêng thay vì giả định snapshot chứa chúng.
- Nó không lưu compiler, thư viện hệ thống, dịch vụ ngoài hay cấu hình.
- Cùng tên và phiên bản có thể có nhiều artifact như wheel theo kiến trúc hoặc bản mã nguồn.
- Artifact có thể không còn truy cập được từ mạng nơi triển khai.

Lockfile do một công cụ quản lý có thể lưu thêm nguồn, marker, hash hoặc nhiều kết quả theo nền tảng. Khả năng cụ thể tùy định dạng. Không gọi mọi file `requirements*.txt` là lockfile chỉ vì tên file chứa chữ “lock”.

### 4.3. Hash và nơi lưu artifact tăng mức kiểm soát

Nếu quy trình dùng requirements có đầy đủ hash, lệnh cài có thể là:

```bash
python -m pip install --require-hashes -r requirements.txt
```

Chỉ dùng lệnh này khi file thực sự được tạo cho chế độ kiểm tra hash, có các yêu cầu được ghim phù hợp và hash cho các phụ thuộc cần cài. Không thêm vài hash tượng trưng vào file rồi coi là đã khóa toàn bộ. Không tự bịa hash trong tài liệu.

Hash kiểm tra artifact tải xuống có khớp giá trị đã ghi hay không. Nó không chứng minh thư viện an toàn hoặc tác giả đáng tin. Khi cần tái tạo lâu dài hay cài ngoại tuyến, tổ chức còn phải lưu những artifact được phép sử dụng và ghi nền tảng của chúng; có danh sách phiên bản mà không còn tải được gói vẫn chưa đủ.

## 5. Viết hướng dẫn dựng môi trường như một quy trình có thể làm theo

Một `docs/environment.md` hữu ích có thể theo khung này:

Khung dưới đây là chỉ dẫn ghi chép, không phải biên bản đã kiểm chứng; mỗi dòng yêu cầu dữ kiện phải được thay bằng kết quả thực tế của dự án.

```markdown
# Môi trường phát triển

## Phạm vi
- Commit/tag được kiểm tra: ghi định danh mã nguồn và trạng thái thay đổi cục bộ.
- Ngày kiểm tra: ghi ngày chạy quy trình dựng sạch theo dạng năm-tháng-ngày.
- Mục tiêu: dựng mới và chạy kiểm thử; không cam kết đầu ra từng byte.

## Điều kiện trước khi bắt đầu
- Python: ghi implementation, bản cụ thể đã kiểm tra, khoảng được hỗ trợ.
- Hệ điều hành và kiến trúc: ghi kết quả kiểm tra trên máy dựng sạch.
- Công cụ cài phụ thuộc: ghi tên, phiên bản và nguồn cài được phép sử dụng.
- Gói hệ thống hoặc dịch vụ ngoài: ghi tên, phiên bản, cách chuẩn bị; nếu không cần thì ghi rõ không có.

## Dựng môi trường sạch
1. Lấy đúng mã nguồn và chuyển vào thư mục gốc.
2. Tạo môi trường mới từ đúng Python.
3. Cài đúng nhóm phụ thuộc từ bản khóa/snapshot đã lưu.
4. Cấu hình bằng giá trị phát triển an toàn.
5. Tạo dữ liệu và chạy migration trên cơ sở dữ liệu dùng để thử.

## Xác minh
- Kiểm tra phụ thuộc: ghi lệnh thật và đầu ra thành công cần đối chiếu.
- Kiểm thử: ghi lệnh thật, nhóm kiểm thử và điều kiện đạt.
- Khởi động: ghi lệnh thật, thư mục làm việc và dấu hiệu sẵn sàng.
- Dữ liệu/kết quả mong đợi: ghi dữ liệu thử an toàn và các trường cần so sánh.

## Giới hạn đã biết
- Nền tảng hoặc nhóm phụ thuộc: liệt kê phần chưa kiểm chứng, không gọi là đã hỗ trợ.
- Nguồn riêng: ghi quy trình xin quyền và tên cấu hình; không chép thông tin đăng nhập.
```

Điền bằng dữ kiện thực tế trước khi chia sẻ. Nếu chưa chạy bước nào, ghi “chưa kiểm chứng” và giới hạn bàn giao thay vì trình bày chỉ dẫn mẫu như một kết quả đã đạt.

### Cấu hình cần là một hợp đồng rõ ràng

Ví dụ cho dịch vụ web, có thể ghi:

| Biến | Bắt buộc | Giá trị phát triển mẫu | Ghi chú |
| --- | --- | --- | --- |
| `APP_ENV` | Có | `development` | Không dùng chế độ phát triển để triển khai công khai |
| `LOG_LEVEL` | Không | `INFO` | Ghi mức mặc định thực tế của ứng dụng |
| `DATABASE_URL` | Có nếu dùng cơ sở dữ liệu | Chuỗi kết nối giả theo loại cơ sở dữ liệu | Cấp giá trị thật qua kênh quản lý bí mật |
| `API_TOKEN` | Chỉ cho tích hợp ngoài | Không đặt token thật trong file mẫu | Có thể dùng dịch vụ giả khi kiểm thử |

Chỉ đưa các biến ứng dụng thực sự đọc vào hồ sơ dự án. Bảng trên là mẫu, không phải các biến mọi ứng dụng Python đều hỗ trợ.

Một file `.env.example` không tự nạp cấu hình vào Python. Phải ghi rõ ứng dụng đọc file qua thư viện nào, công cụ chạy nạp nó hay người dùng phải đặt biến trong shell. Nên kiểm tra biến bắt buộc khi khởi động để lỗi thiếu cấu hình xuất hiện sớm và có thông báo rõ.

## 6. Sản phẩm mẫu: từ môi trường đang dùng sang bản dựng sạch

Bài thực hành nhỏ này dùng một chương trình dòng lệnh có phụ thuộc Python, nhưng không gọi mạng khi chạy chương trình. Mạng chỉ cần cho bước tải gói nếu chưa có nguồn cài cục bộ. Nó minh họa **snapshot cho nền tảng đang kiểm tra**, chưa phải khóa đa nền tảng hay phát hành sản xuất.

### 6.1. Chuẩn bị ba thành phần đầu vào

Tạo một thư mục thực hành riêng. Dùng Python 3.12 đã cài và ghi lại bản vá thật bằng lệnh ở phần 3. Không dùng số phiên bản minh họa thay cho kết quả máy của bạn.

Nội dung `requirements.in`:

```text
httpx
```

Dòng này cố ý chưa ghim phiên bản để thể hiện khai báo đầu vào. Lần giải đầu tiên phụ thuộc thời điểm và nguồn gói. Sau khi giải và kiểm tra, phải lưu snapshot để người tiếp nhận không lặp lại thao tác giải tự do đó.

Nội dung `app.py`:

```python
import json
import os
import platform
from importlib.metadata import version

import httpx


def main() -> None:
    request = httpx.Request("GET", "https://example.invalid/health")
    result = {
        "mode": os.environ.get("APP_MODE", "development"),
        "python": platform.python_version(),
        "httpx": version("httpx"),
        "method": request.method,
        "path": request.url.path,
    }
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
```

Chương trình chỉ tạo đối tượng request trong bộ nhớ, không gửi yêu cầu HTTP. Địa chỉ minh họa không phải một API cần truy cập.

Nội dung `.env.example`:

```dotenv
APP_MODE=development
```

Trong bài này, `app.py` đọc biến từ tiến trình và **không đọc file `.env`**. File mẫu chỉ ghi lại tên và ví dụ cấu hình.

### 6.2. Tạo môi trường nguồn và chụp trạng thái

Ví dụ trên shell POSIX, với lệnh `python3.12` đã có sẵn:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python --version
python -m pip --version
python -m pip install -r requirements.in
python -m pip check
python -m pip freeze > requirements.snapshot.txt
APP_MODE=development python app.py
```

Đầu ra là một dòng JSON có `mode` bằng `development`, `method` bằng `GET`, `path` bằng `/health`; `python` và `httpx` là phiên bản thật trong môi trường. Ghi lại chúng trong hồ sơ kiểm chứng. Không có một phiên bản `httpx` cố định được giả định sẵn cho lần giải này.

Đọc lại `requirements.snapshot.txt`. Nó phải chứa phụ thuộc đã cài cùng phụ thuộc gián tiếp cần thiết, không chứa đường dẫn cá nhân hoặc URL mang thông tin đăng nhập. Ghi riêng phiên bản `pip` và nguồn cài được dùng. Không chạy `pip install --upgrade` không giới hạn trong hướng dẫn tái tạo rồi mong mọi lần chạy vẫn giống nhau.

### 6.3. Kiểm chứng bằng môi trường mới, không sửa môi trường cũ

Vẫn trên POSIX:

```bash
deactivate
python3.12 -m venv .venv-repro
. .venv-repro/bin/activate
python --version
python -m pip --version
python -m pip install -r requirements.snapshot.txt
python -m pip check
APP_MODE=development python app.py
```

Chọn cùng bản Python cụ thể đã ghi. Nếu công cụ bootstrap khác phiên bản, ghi nhận khác biệt và dùng phiên bản đã được dự án xác nhận theo nguồn cài tin cậy. Không chỉ nhìn tên lệnh `python3.12` rồi kết luận bản vá trùng nhau.

Trên Windows có thể làm các bước tương đương bằng PowerShell mà không cần kích hoạt môi trường:

```powershell
py -3.12 -m venv .venv-repro
.\.venv-repro\Scripts\python.exe --version
.\.venv-repro\Scripts\python.exe -m pip --version
.\.venv-repro\Scripts\python.exe -m pip install -r requirements.snapshot.txt
.\.venv-repro\Scripts\python.exe -m pip check
$env:APP_MODE = "development"
.\.venv-repro\Scripts\python.exe app.py
```

Đây là cú pháp thay thế cho một lần dựng sạch trên Windows, không phải bằng chứng snapshot tạo trên nền tảng khác sẽ cài được. Nếu dự án hỗ trợ cả hai, phải kiểm tra cả hai và lưu kết quả hoặc bản khóa theo chính sách nền tảng của dự án.

Đối chiếu các trường JSON. Khi Python và thư viện đúng bản, cấu hình như nhau, kết quả mong đợi phải nhất quán. Nếu bản dựng mới cài được nhưng phiên bản khác hồ sơ, chưa đạt tiêu chí tái tạo đã đặt ra.

### 6.4. Lưu phần cần thiết, không lưu `.venv`

Với dự án thực tế, đưa mã nguồn, khai báo, snapshot/lockfile, hướng dẫn và ví dụ cấu hình an toàn vào quản lý phiên bản. Loại `.venv`, `.venv-repro`, cache, file bí mật và dữ liệu riêng khỏi kho mã.

Không sao chép thư mục môi trường ảo giữa máy. Script bên trong có thể chứa đường dẫn interpreter tuyệt đối; wheel native có thể chỉ chạy trên một nền tảng. Cách chuyển giao đúng là chuyển **công thức dựng và bằng chứng**, rồi tạo lại môi trường tại nơi nhận.

### 6.5. Nghiệm thu sản phẩm và phân tích thiết kế

Sản phẩm hoàn chỉnh của ca này gồm `app.py`, `requirements.in`, snapshot sinh từ lần cài thật, `.env.example` và hồ sơ ghi mã nguồn, Python, nền tảng, `pip`, nguồn cài cùng kết quả hai lần chạy. Ở môi trường dựng lại, `pip check` phải không báo phụ thuộc hỏng; JSON phải có đúng năm trường `mode`, `python`, `httpx`, `method`, `path`. Ba giá trị cố định là `development`, `GET`, `/health`; hai trường phiên bản phải khớp hồ sơ nguồn. Không yêu cầu JSON giống từng byte nếu bản Python hoặc thư viện đã chủ động thay đổi, nhưng khi đó phải lập bản kiểm chứng mới, không ghi là tái tạo bản cũ.

Ba quyết định thiết kế cần giữ:

1. **Tách khai báo khỏi snapshot:** `requirements.in` nêu phụ thuộc trực tiếp, còn snapshot lưu kết quả giải thật. Người tiếp nhận cài snapshot thay vì giải lại `httpx` thả nổi, nhờ vậy giảm biến động ngoài ý muốn.
2. **Không gọi mạng trong chương trình mẫu:** Tạo `httpx.Request` đủ kiểm tra import, phiên bản và hành vi cơ bản mà không lệ thuộc một API bên ngoài. Đây không phải kiểm thử kết nối HTTP; bước tải gói vẫn cần nguồn cài truy cập được.
3. **Tách môi trường nguồn và môi trường tái tạo:** `.venv-repro` được dựng mới để phát hiện thư viện hoặc bước cấu hình đang tồn tại ngầm trong môi trường cũ. `python -m pip` gắn lệnh cài với interpreter đang kiểm tra.

**Nhánh ngoại lệ:** Nếu snapshot chứa một phụ thuộc `file://` chỉ tồn tại trên máy nguồn, dừng bàn giao và xác định nguồn chia sẻ được phép dùng, chẳng hạn wheel được lưu trong kho của tổ chức hoặc commit có quyền đọc. Không đơn giản xóa dòng đó để cài cho qua. Tạo lại snapshot theo nguồn đã thống nhất, kiểm tra không lộ bí mật rồi dựng mới một lần nữa. Nếu máy nhận không có wheel phù hợp kiến trúc, đối chiếu điều kiện native hoặc công bố nền tảng đó chưa được kiểm chứng; không tự bỏ ghim để che lỗi.

## 7. Mở rộng hồ sơ cho ứng dụng web và tác vụ nền

Với ứng dụng nhiều thành phần, phần Python chỉ là một lớp. Hãy ghi cả điều kiện để hệ thống hoạt động.

### Cơ sở dữ liệu và dữ liệu thử

Nêu loại và phiên bản máy chủ đã kiểm chứng, driver Python, encoding khi liên quan, tên các biến kết nối và lệnh migration đúng với dự án. Định nghĩa cách tạo dữ liệu giả đủ để chạy smoke test. Không yêu cầu người tiếp nhận sao chép dữ liệu sản xuất để dựng môi trường học tập hoặc kiểm thử.

Thứ tự thường là khởi động cơ sở dữ liệu thử, xác nhận sẵn sàng, tạo lược đồ, chạy migration rồi nạp seed. Lệnh cụ thể phụ thuộc dự án. Các bước migration phải chỉ vào cơ sở dữ liệu thử đã xác định; đừng để việc “kiểm tra tái tạo” vô tình thay đổi dữ liệu dùng chung.

### Máy chủ WSGI/ASGI

Ghi loại giao diện, package máy chủ được cài, import target, thư mục làm việc, host, port và chế độ chạy. Ví dụ hình thức:

```text
ASGI: <máy-chủ> <module>:<ứng-dụng> <các-tham-số-đã-kiểm-chứng>
WSGI: <máy-chủ> <module>:<ứng-dụng> <các-tham-số-đã-kiểm-chứng>
```

Đây là mẫu mô tả, không phải lệnh để dán chạy. Hồ sơ của dự án phải thay bằng lệnh thật. Nêu rõ lệnh nào dành cho phát triển, lệnh nào cho triển khai và nền tảng máy chủ hỗ trợ. Không mặc định rằng máy chủ phát triển hoặc mọi máy chủ WSGI đều dùng được trong mọi môi trường.

Smoke test nên có tín hiệu quan sát cụ thể, chẳng hạn một endpoint sẵn sàng trả mã thành công và dữ liệu dự kiến. Nêu rõ kiểm tra đó có bao gồm kết nối cơ sở dữ liệu hay chỉ xác nhận tiến trình HTTP đã khởi động.

### Worker, cache và hàng đợi

Ghi broker/cache, phiên bản, cách cấp cấu hình, lệnh chạy worker và cách gửi một tác vụ thử không gây tác dụng bên ngoài. Nếu kiểm thử có thể gửi email, gọi dịch vụ trả phí hay thay đổi dữ liệu, phải chuyển sang môi trường thử hoặc dịch vụ giả. “Dựng lại môi trường” không phải lý do để dùng thông tin truy cập sản xuất.

### Thư viện hệ thống và container

Một số gói cài được từ wheel trên máy A nhưng phải biên dịch từ mã nguồn trên máy B. Khi đó cần ghi compiler, header và thư viện native thực sự cần. `pip freeze` không nhìn thấy những điều kiện này.

Container giúp mô tả lớp hệ điều hành nhưng không xóa hết khác biệt. Cần ghi kiến trúc, image nền và cách cấu hình volume/dịch vụ. Tag image có thể thay đổi; digest định danh nội dung cụ thể hơn, nhưng vẫn cần bảo đảm nguồn image còn truy cập được và xác định đúng nền tảng. File cấu hình container không chứa bí mật thật.

## Lỗi thường gặp và cách sửa

Đừng lập tức cài thêm gói ngẫu nhiên. Thu hẹp sai khác theo thứ tự để giữ được nguyên nhân.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| `ModuleNotFoundError` dù vừa chạy `pip install` | `pip` có thể cài vào Python khác, hoặc thiếu nhóm phụ thuộc; ứng dụng vẫn không import được | So sánh `sys.executable` với `python -m pip --version`, cài bằng đúng interpreter từ snapshot và khai báo bổ sung nếu thật sự thiếu gói |
| Không tìm được bản phân phối phù hợp rồi xóa ghim phiên bản | Python, kiến trúc hoặc nguồn gói không có artifact tương ứng; bỏ ghim có thể tạo bộ phụ thuộc khác bản đã kiểm chứng | Đối chiếu Python, kiến trúc và nguồn cài trong hồ sơ; dùng nền tảng đã kiểm chứng hoặc kiểm thử một bản phụ thuộc mới có chủ đích |
| Biên dịch extension thất bại trên máy nhận | Không có wheel phù hợp và máy thiếu compiler/header/thư viện native; snapshot Python không lưu các điều kiện này | Đọc lỗi build, xác nhận gói hệ thống thực sự thiếu, bổ sung tên/phiên bản/cách chuẩn bị vào hồ sơ và dựng sạch lại |
| Có `.env.example` nhưng ứng dụng vẫn lỗi thiếu cấu hình | File mẫu không tự đặt biến cho tiến trình; ứng dụng không đọc được giá trị bắt buộc | Ghi cơ chế nạp thật; trong ví dụ POSIX dùng `APP_MODE=development python app.py`, trên PowerShell đặt `$env:APP_MODE` trước khi chạy |
| Import thành công nhưng kết nối cơ sở dữ liệu hoặc hàng đợi thất bại | Dịch vụ ngoài chưa sẵn sàng, sai host/port hoặc thiếu quyền thử; kiểm tra phụ thuộc không phát hiện được lỗi này | Kiểm tra riêng trạng thái dịch vụ thử, cấu hình và quyền truy cập; ghi thứ tự khởi động, migration và seed an toàn |
| Đồng đội nhận bộ phiên bản khác dù cùng mã nguồn | Cài lại từ khai báo thả nổi, khác nguồn hoặc nhóm cài có thể giải ra kết quả khác | Dựng sạch từ cùng snapshot/lockfile, Python, nhóm cài và nguồn đã ghi; so sánh phiên bản trước khi nghiệm thu |
| Chỉ lỗi khi đổi hệ điều hành | Wheel native, marker, đường dẫn, quyền file hoặc encoding khác nhau; một snapshot không chứng minh hỗ trợ mọi nền tảng | Thêm lần kiểm chứng trên nền tảng mới, lưu đầu vào phù hợp hoặc công bố giới hạn; không sao chép `.venv` từ máy cũ |
| Kiểm thử khác kết quả giữa hai máy cùng phụ thuộc | Locale, múi giờ, thời gian, dữ liệu hoặc seed thay đổi hành vi; ghim package chưa đủ tái lập đầu ra | Xác định yếu tố ảnh hưởng, cố định dữ liệu/seed hoặc khai báo múi giờ cần thiết, ghi vào hồ sơ rồi kiểm tra lại trên môi trường sạch |

Mỗi thay đổi đã xác nhận phải quay lại khai báo và hướng dẫn, không chỉ tồn tại dưới dạng “mình vừa chạy thêm một lệnh trên máy”. Sau khi sửa, dùng một môi trường sạch nữa để chứng minh công thức đã đủ.

## 8. Giữ hồ sơ sống cùng mã nguồn

Hồ sơ môi trường nên được cập nhật trong cùng thay đổi với việc nâng Python, đổi công cụ quản lý phụ thuộc, thêm thư viện native, đổi cơ sở dữ liệu hay thay cách khởi động ứng dụng.

Một chu trình bảo trì đáng tin cậy:

1. Sửa khai báo trực tiếp khi nhu cầu thay đổi.
2. Sinh lại bản khóa/snapshot theo công cụ đã chọn, không sửa đầu ra sinh tự động một cách tùy tiện.
3. Đọc phần thay đổi của cả phụ thuộc trực tiếp lẫn gián tiếp; xác nhận không lẫn đường dẫn cục bộ hay bí mật.
4. Dựng môi trường mới bằng đúng quy trình dành cho người tiếp nhận.
5. Chạy kiểm tra phụ thuộc, kiểm thử và smoke test phù hợp.
6. Cập nhật ngày kiểm chứng, nền tảng, phiên bản công cụ và giới hạn đã biết.

CI hữu ích vì liên tục thử quy trình trên runner mới. Tuy nhiên, job dùng cache quá rộng hoặc kế thừa nhiều gói sẵn có vẫn có thể che giấu thiếu sót. Cần một đường kiểm chứng cài từ các đầu vào được lưu, thay vì chỉ xác nhận môi trường của người viết chưa hỏng.

### Tự rà soát khả năng bàn giao

Giả sử đồng đội có đúng commit của bạn, một Python phù hợp và quyền đọc kho mã, nhưng không có `.venv`, file `.env` thật hoặc lịch sử lệnh của bạn.

- Họ biết bản Python và nền tảng nào đã được kiểm tra không?
- Họ phân biệt được khai báo trực tiếp với bản phụ thuộc đã giải không?
- Họ có dựng được bằng các bước đã viết mà không phải tự tìm gói còn thiếu không?
- Họ có biết biến nào bắt buộc, cách nạp chúng và cách lấy quyền truy cập mà không chia sẻ bí mật không?
- Họ có tạo được dữ liệu thử, chạy ứng dụng và nhận ra kết quả đúng không?
- Nếu một nền tảng chưa được hỗ trợ, tài liệu có nói rõ thay vì để họ tự phát hiện không?

**Cách tự đối chiếu:** nếu còn câu trả lời “không”, xác định thiếu dữ kiện, thiếu artifact hay thiếu kiểm chứng. Bổ sung đúng phần đó rồi giao lại cho một môi trường sạch. Chỉ mô tả quá trình trên máy hiện tại mà chưa thử dựng mới thì chưa đủ để khẳng định có thể tái tạo.

## Bài thực hành

Các dữ kiện dưới đây là tình huống học tập độc lập, không phải kết quả đã chạy trên máy của người học. Chỉ thao tác trong môi trường thử; không cần truy cập dịch vụ sản xuất.

### Bài 1 — Lập hồ sơ cho một bản chạy đã biết

**Đầu vào:** Bộ mã nguồn bài tập được định danh `R1`; CPython 3.12.8, Ubuntu 22.04 x86-64 và `pip` 24.3.1 là cấu hình đã kiểm chứng trong đề. Có `requirements.in`, `requirements.snapshot.txt`, `app.py` và thư mục `tests`. Ứng dụng không cần dịch vụ ngoài, không cần gói hệ thống bổ sung và mặc định chạy ở chế độ phát triển. `python -m pip check` không báo phụ thuộc hỏng; `python -m unittest discover -s tests` chạy thành công 12 kiểm thử; `python app.py` in `ready`. Windows chưa được kiểm tra.

**Yêu cầu đầu ra:** Viết một hồ sơ ngắn gồm phạm vi, phiên bản/nền tảng, vai trò hai file phụ thuộc, ba lệnh xác minh cùng tín hiệu đạt và giới hạn hỗ trợ. Phân loại mục tiêu là tương thích, tái tạo bản chạy hay tái lập từng byte; không suy rộng sang mọi Python 3.12.x. Khi dùng mẫu cho dự án thật, định danh `R1` phải được thay bằng commit thực tế, không coi đây là một tag có sẵn.

### Bài 2 — Sửa lỗi chọn nhầm interpreter

**Đầu vào:** Trên POSIX, phụ thuộc đã được cài từ snapshot bằng `./.venv/bin/python -m pip install -r requirements.snapshot.txt`. Chạy `python app.py` lại báo `ModuleNotFoundError: No module named 'httpx'`. Lệnh `python -c "import sys; print(sys.executable)"` trả `/usr/bin/python3`, còn `./.venv/bin/python -m pip --version` chỉ vào thư mục của `.venv`. Đề bài xác nhận snapshot có `httpx` và dùng đúng bản Python của hồ sơ.

**Yêu cầu đầu ra:** Nêu nguyên nhân, viết ba lệnh dùng interpreter tường minh để kiểm tra phụ thuộc, kiểm tra phiên bản `httpx` và chạy ứng dụng. Giải thích vì sao không cần cài thêm vào Python hệ thống hoặc xóa ghim trong snapshot.

### Bài 3 — Chặn bàn giao một snapshot không di chuyển được

**Đầu vào:** Ứng dụng cần `httpx` và package nội bộ `shared-helper`. Snapshot có dòng `-e /home/mai/libs/shared-helper`; hồ sơ nguồn cài còn chứa URL kho riêng kèm token thật. Máy nhận chỉ có quyền đọc kho ứng dụng, chưa có quyền truy cập package nội bộ. Chưa có wheel hay commit dùng chung được xác nhận.

**Yêu cầu đầu ra:** Lập bảng hai lỗi, hệ quả và cách xử lý; viết ghi chú bàn giao đã loại thông tin nhạy cảm, nêu rõ điều kiện còn thiếu và tiêu chí được tiếp tục kiểm chứng. Không chép lại token, không xóa `shared-helper` để cài cho qua và không tuyên bố bản dựng sạch đã đạt.

### Bài 4 — Thiết kế quy trình cho dịch vụ web và worker

**Đầu vào:** Dự án giả lập đã có snapshot runtime gồm Uvicorn, driver cơ sở dữ liệu và worker. Phạm vi đã kiểm chứng là CPython 3.12.8 trên Linux x86-64. Dịch vụ thử dùng PostgreSQL 16 và Redis 7 với cấu hình phát triển riêng, không dùng tài khoản hay dữ liệu sản xuất. Ứng dụng đọc `DATABASE_URL` và `REDIS_URL` trực tiếp từ biến tiến trình. Các lệnh do dự án cung cấp là `python -m demo.db migrate`, `python -m demo.db seed --dataset demo`, `python -m demo.worker` và `python -m demo.enqueue --task noop`. ASGI target là `demo.api:app`. Endpoint `http://127.0.0.1:8000/health` trả HTTP 200 với JSON `{"status":"ready","database":"ok","queue":"ok"}` khi cả hai dịch vụ sẵn sàng. Tác vụ `noop` không gửi thư, không gọi dịch vụ trả phí; trạng thái cuối phải là `completed`. Trên máy ARM64, một package native trong snapshot chưa có wheel và chưa có quy trình build được kiểm chứng.

**Yêu cầu đầu ra:** Viết thứ tự dựng và nghiệm thu từ môi trường mới đến health check, worker và tác vụ thử; ghi lệnh khởi động ASGI chỉ lắng nghe loopback ở cổng 8000. Nêu ít nhất ba bằng chứng phải lưu và quyết định xử lý nhánh ARM64. Không cần tự sáng tác mật khẩu, lệnh cấp quyền hay quy trình build chưa có dữ kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hồ sơ ghi nguồn `R1` theo dữ kiện bài tập, CPython 3.12.8, Ubuntu 22.04 x86-64, `pip` 24.3.1; không cần dịch vụ ngoài hay gói hệ thống bổ sung, không cần biến cấu hình bắt buộc. `requirements.in` là khai báo trực tiếp; snapshot là đầu vào cài lại đã giải. Từ môi trường mới có đúng Python, cài snapshot rồi chạy:

```bash
python -m pip check
python -m unittest discover -s tests
python app.py
```

Điều kiện đạt lần lượt là không có phụ thuộc hỏng, 12 kiểm thử thành công và dòng `ready`. Hồ sơ phải ghi ngày chạy thật khi người học kiểm chứng, không biến dữ kiện đề thành bằng chứng tự thực hiện. Mục tiêu là tái tạo bản chạy đã biết; chưa có yêu cầu kiểm soát mọi yếu tố để so sánh từng byte. Windows và các cấu hình khác chưa được kiểm chứng, vì một cấu hình đạt không chứng minh cả khoảng hỗ trợ.

**Bài 2.** Lệnh `python` đang gọi Python hệ thống, không phải interpreter đã nhận phụ thuộc. Dùng cùng interpreter của `.venv` cho cả ba thao tác:

```bash
./.venv/bin/python -m pip check
./.venv/bin/python -c "from importlib.metadata import version; print(version('httpx'))"
./.venv/bin/python app.py
```

So sánh phiên bản in ra và hành vi ứng dụng với hồ sơ nguồn. Cài vào Python hệ thống chỉ che lỗi chọn interpreter và làm bẩn môi trường khác; xóa ghim không giải quyết nguyên nhân vì snapshot đã có đúng gói.

**Bài 3.** Hai lỗi cần phân biệt:

| Lỗi | Hệ quả | Xử lý |
| --- | --- | --- |
| Phụ thuộc editable ở đường dẫn cá nhân | Máy nhận không có mã nguồn tương ứng; bỏ dòng sẽ làm thiếu package ứng dụng cần | Yêu cầu nguồn nội bộ chia sẻ được phép dùng, như wheel được định danh hoặc repository kèm commit và quyền đọc; cập nhật công thức theo nguồn đã xác nhận |
| Token thật nằm trong URL | Hồ sơ chia sẻ làm lộ quyền truy cập và snapshot vẫn không bảo đảm người nhận có quyền hợp lệ | Gỡ token khỏi bản chia sẻ; xử lý thu hồi/đổi token theo quy trình của tổ chức nếu đã lộ; ghi cơ chế cấp quyền riêng, không nhúng bí mật |

Ghi chú an toàn có thể viết: “Chưa nghiệm thu tái tạo môi trường. `shared-helper` hiện phụ thuộc nguồn cục bộ; người nhận chưa có nguồn và quyền cài hợp lệ. Chỉ tiếp tục khi có artifact hoặc commit dùng chung đã xác nhận, quyền truy cập được cấp qua kênh riêng và hồ sơ không chứa thông tin đăng nhập.” Sau đó tạo snapshot phù hợp, dựng lại từ môi trường sạch và chạy đủ kiểm tra. Không đoán phiên bản của package nội bộ vì đề chưa cung cấp.

**Bài 4.** Quy trình gồm: lấy đúng mã nguồn; tạo môi trường mới bằng đúng Python; ghi phiên bản Python, `pip`, nền tảng và cài snapshot; chạy `python -m pip check`; chuẩn bị PostgreSQL 16 và Redis 7 dành riêng cho thử nghiệm, xác nhận cả hai sẵn sàng; đặt biến tiến trình trỏ vào chúng; chạy migration rồi seed; khởi động ứng dụng và worker trong các terminal dùng cùng interpreter, thư mục gốc và cấu hình thử.

```bash
python -m demo.db migrate
python -m demo.db seed --dataset demo
python -m uvicorn demo.api:app --host 127.0.0.1 --port 8000
```

Hai lệnh đầu phải chạy xong trước khi khởi động ASGI; lệnh cuối giữ terminal chạy máy chủ. Ở terminal khác đã chọn cùng môi trường và cấu hình, chạy `python -m demo.worker`; từ terminal kiểm tra gửi `python -m demo.enqueue --task noop` và quan sát trạng thái `completed`. Đọc endpoint đã cho, đối chiếu HTTP 200 và đủ ba trường JSON. Đây chỉ là cấu hình kiểm chứng cục bộ, không phải hướng dẫn triển khai công khai.

Bằng chứng cần lưu gồm: mã nguồn cùng fingerprint Python/nền tảng/công cụ; đầu vào phụ thuộc và kết quả `pip check`; kết quả migration/seed; health JSON; trạng thái tác vụ thử. Không lưu giá trị bí mật của biến kết nối. Với ARM64, dừng công bố hỗ trợ và ghi “chưa kiểm chứng”; dùng nền tảng đã kiểm chứng hoặc mở một vòng xác minh build/phiên bản phụ thuộc mới. Không tự bỏ ghim hay sao chép `.venv` từ x86-64 vì như vậy không chứng minh khả năng tái tạo trên ARM64.

</details>

## Câu hỏi tự kiểm tra

1. `requires-python` khác phiên bản Python ghi trong biên bản kiểm chứng như thế nào? Nó có tự cài interpreter không?
2. Vì sao `pip freeze` từ môi trường dùng chung cho nhiều dự án không phải đầu vào bàn giao đáng tin cậy?
3. Điều gì chưa được chứng minh khi `pip check` thành công?
4. Vì sao file `.env.example` không bảo đảm một tiến trình con có cấu hình đúng?
5. Hash artifact giúp kiểm soát điều gì, và vì sao không thay thế đánh giá độ an toàn của thư viện?
6. Nếu CI dùng cache cũ vẫn xanh nhưng runner sạch cài thất bại, cần ưu tiên bằng chứng nào và sửa ở đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `requires-python` biểu đạt khoảng Python được khai báo chấp nhận; biên bản ghi implementation và phiên bản cụ thể đã kiểm tra. Nó không tự cài hoặc chọn interpreter, nên phải có bước chuẩn bị và xác nhận Python riêng.
2. Snapshot sẽ chứa cả gói không thuộc dự án, có thể kèm đường dẫn cục bộ hoặc nguồn không chia sẻ được. Cần môi trường riêng, rà soát nguồn và dựng sạch để kiểm tra tập phụ thuộc đúng, không chỉ chuyển nguyên danh sách máy nguồn.
3. Lệnh chỉ xác nhận các yêu cầu phụ thuộc mà package đã khai báo đang nhất quán. Chưa chứng minh mã ứng dụng chạy đúng, dịch vụ ngoài truy cập được, cấu hình đầy đủ hoặc thư viện an toàn; cần kiểm thử và smoke test riêng.
4. File mẫu chỉ là tài liệu trừ khi ứng dụng hoặc công cụ chạy có cơ chế nạp nó. Tiến trình con nhận biến từ môi trường lúc được khởi động, nên phải ghi cách nạp và đặt biến đúng trước khi chạy.
5. Hash giúp phát hiện artifact tải xuống không khớp nội dung đã ghi. Một artifact độc hại vẫn có thể có hash hợp lệ nếu chính nó đã được ghi vào hồ sơ; vì vậy còn cần chọn nguồn tin cậy và đánh giá phụ thuộc.
6. Ưu tiên bản dựng sạch theo công thức vì cache có thể giữ package hoặc artifact không còn được khai báo hay tải được. Sửa khai báo/lockfile, nguồn artifact hoặc điều kiện hệ thống tương ứng rồi kiểm chứng lại, không chỉ xóa lỗi bằng cài thủ công trong CI.

</details>

## Checklist trước khi xuất bản

- [ ] Hồ sơ định danh đúng mã nguồn và nêu trạng thái thay đổi cục bộ của bản đã kiểm tra.
- [ ] Đã ghi implementation, phiên bản Python cụ thể, nền tảng, kiến trúc và phiên bản công cụ cài đặt.
- [ ] Phạm vi đã kiểm chứng được tách khỏi khoảng hỗ trợ; nền tảng chưa thử được nêu rõ.
- [ ] Khai báo trực tiếp và snapshot/lockfile có vai trò rõ ràng, cùng quy trình cập nhật không mâu thuẫn.
- [ ] Nguồn phụ thuộc truy cập được từ máy nhận, không còn đường dẫn cá nhân hoặc thông tin đăng nhập trong bản chia sẻ.
- [ ] Mọi biến bắt buộc có mô tả, cách nạp và giá trị mẫu an toàn; không coi `.env.example` là cơ chế nạp tự động.
- [ ] Gói native, dịch vụ ngoài, migration và seed cần thiết có điều kiện cùng thứ tự thực hiện; không dùng dữ liệu sản xuất.
- [ ] Đã dựng môi trường mới từ các đầu vào lưu cùng dự án, không sao chép `.venv` hoặc dựa vào package cài ngầm.
- [ ] Có kết quả kiểm tra phụ thuộc, kiểm thử/smoke test và tín hiệu đạt cụ thể cho từng loại ứng dụng liên quan.
- [ ] Đã lưu ngày, cấu hình và kết quả kiểm chứng; nhánh lỗi/giới hạn có cách xử lý và không lộ bí mật trong log.

## Kết luận

Tái tạo môi trường là chuyển giao một quy trình đã kiểm chứng, không phải gửi danh sách thư viện hay sao chép `.venv`. Mã nguồn được định danh, Python và nền tảng rõ ràng, phụ thuộc có nguồn gốc, cấu hình an toàn, dữ liệu thử và lệnh xác minh phải khớp với nhau. Khi các điều kiện ấy được lưu cùng dự án, việc bàn giao, kiểm thử, đóng gói và triển khai ứng dụng Python ít phụ thuộc hơn vào trí nhớ của một người.

## Tài liệu tham khảo

- [Python — venv](https://docs.python.org/3/library/venv.html): Tra cứu cách tạo môi trường ảo, lựa chọn interpreter và giới hạn di chuyển của môi trường.
- [pip — pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/): Đối chiếu chức năng xuất yêu cầu từ môi trường đang cài và các tùy chọn liên quan; không nhầm snapshot với phép giải phụ thuộc mới.
- [pip — pip check](https://pip.pypa.io/en/stable/cli/pip_check/): Tra cứu phạm vi kiểm tra tính nhất quán của phụ thuộc và tín hiệu thành công/thất bại.
- [pip — Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): Tra cứu ghim phiên bản, kiểm tra hash và lưu artifact khi cần tăng khả năng tái tạo cài đặt.
- [Python Packaging User Guide — pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/): Tra cứu metadata dự án, `requires-python` và khai báo phụ thuộc để phân biệt ý định hỗ trợ với cấu hình đã kiểm chứng.
