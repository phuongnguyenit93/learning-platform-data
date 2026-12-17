# Tách mã ứng dụng, cấu hình môi trường, dữ liệu mẫu và tệp sinh ra

> **Trọng tâm bài học:** Phân loại mã, cấu hình, dữ liệu mẫu và tệp sinh ra theo vòng đời để quyết định nơi lưu, quyền ghi và phạm vi phát hành. **Nguyên tắc cốt lõi:** Giữ mã cùng tài nguyên phát hành ở vùng chỉ đọc, cấp cấu hình khi khởi động và lưu dữ liệu vận hành ngoài gói; không coi mọi tệp ngoài Git là có thể xóa.

## Mục tiêu học tập

- Phân loại ít nhất bốn nhóm tệp theo nguồn tạo, chính sách Git, nội dung wheel và khả năng tái tạo.
- Thiết kế cấu trúc tách mã chỉ đọc, cấu hình theo môi trường, fixture và vùng đầu ra có quyền ghi.
- Áp dụng thứ tự ưu tiên cấu hình và từ chối giá trị không hợp lệ trước khi thực hiện công việc.
- Kiểm chứng việc đọc tài nguyên gói không phụ thuộc thư mục làm việc, kể cả sau khi cài wheel.
- Xây dựng ca kiểm thử cho dữ liệu biên, đích đã tồn tại và chính sách dọn không làm mất trạng thái bền.

Một dự án Python không chỉ có các tệp `.py`. Khi ứng dụng lớn dần, kho mã còn xuất hiện cấu hình phát triển, dữ liệu thử, báo cáo, nhật ký, cơ sở dữ liệu cục bộ, tệp tải lên và gói phát hành. Nếu tất cả được đặt cạnh nhau mà không phân loại, một thao tác tưởng như vô hại có thể đưa mật khẩu vào Git, đóng gói nhầm dữ liệu khách hàng hoặc xóa mất dữ liệu đang sử dụng.

Trong chương **Cấu trúc dự án**, bài này tập trung vào ranh giới giữa các loại nội dung đó. Mục tiêu không phải tạo nhiều thư mục, mà là trả lời được bốn câu hỏi cho mỗi tệp:

1. Ai tạo ra và ai được phép sửa nó?
2. Nó có thay đổi giữa máy phát triển, kiểm thử và môi trường thật không?
3. Có cần đưa nó vào Git hoặc gói cài đặt không?
4. Có thể xóa rồi tái tạo nó một cách an toàn không?

Các nguyên tắc áp dụng từ công cụ dòng lệnh đến dịch vụ web Python, tiến trình tác vụ nền và ứng dụng chạy qua máy chủ WSGI hoặc ASGI. Cấu trúc thư mục tốt giúp cùng một mã nguồn được kiểm thử, đóng gói và triển khai ở nhiều môi trường mà không phải sửa mã cho từng máy.

## 1. Phân loại theo vòng đời trước khi chọn tên thư mục

Đuôi tệp không quyết định vai trò. Một tệp JSON có thể là dữ liệu mẫu được duyệt cùng mã nguồn, cấu hình chứa bí mật hoặc kết quả vừa được xuất từ hệ thống thật.

| Loại nội dung | Ví dụ | Có đưa vào Git? | Có đưa vào gói ứng dụng? | Chính sách chính |
|---|---|---|---|---|
| Mã ứng dụng | Hàm nghiệp vụ, bộ xử lý API, tác vụ nền | Có | Có, nếu cần khi chạy | Thay đổi qua quy trình phát triển và kiểm thử |
| Mẫu và lược đồ cấu hình | `.env.example`, mô tả biến môi trường | Thường có | Chỉ khi ứng dụng thực sự cần | Không chứa giá trị bí mật thật |
| Giá trị cấu hình của môi trường | Mật khẩu, URL cơ sở dữ liệu, khóa dịch vụ | Không đưa bí mật vào Git | Không nhúng bí mật vào wheel hay image | Cấp lúc chạy, kiểm tra hợp lệ, hạn chế quyền truy cập |
| Dữ liệu mẫu hoặc fixture | Đơn hàng giả, ca kiểm thử lỗi | Có nếu nhỏ, hợp pháp và đã làm sạch | Chỉ mẫu cần cho chức năng được phát hành | Tách khỏi dữ liệu thật, ghi rõ mục đích |
| Tài nguyên của ứng dụng | Mẫu email, SQL đọc lúc chạy, dữ liệu tham chiếu | Có | Có nếu cần khi chạy | Đọc như tài nguyên đi cùng phiên bản mã |
| Kết quả sinh ra | Báo cáo, độ bao phủ kiểm thử, tệp build | Thường không | Không, trừ chính sản phẩm phát hành được chọn | Có thể tái tạo, có vị trí và quy tắc dọn rõ ràng |
| Trạng thái vận hành | Tệp người dùng tải lên, cơ sở dữ liệu thật | Không | Không | Lưu bền, sao lưu và phục hồi độc lập với việc triển khai |

Hai phân biệt quan trọng:

- **Không đưa vào Git** không có nghĩa là **có thể xóa**. Cơ sở dữ liệu thật không thuộc kho mã nhưng vẫn phải được bảo vệ.
- **Dữ liệu** không đồng nghĩa với **dữ liệu biến đổi**. Một bảng mã quốc gia nhỏ được phát hành cùng ứng dụng có vòng đời gần mã nguồn hơn là gần các tệp tải lên.

Hãy mô tả vòng đời trước. Tên như `data`, `assets`, `var` hay `storage` chỉ có ý nghĩa khi nhóm đã biết chúng chứa gì.

## 2. Một cấu trúc làm việc có ranh giới rõ

Ví dụ sau dành cho công cụ Python tạo báo cáo đơn hàng. Cấu trúc vẫn dùng được khi bổ sung API hoặc tiến trình chạy báo cáo nền.

```text
report-project/
├── pyproject.toml
├── .gitignore
├── .env.example
├── src/
│   └── report_app/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── reports.py
│       └── resources/
│           └── orders.example.json
├── tests/
│   ├── test_reports.py
│   └── fixtures/
│       └── orders_invalid.json
├── docs/
│   └── configuration.md
├── data/
│   └── local/                  # dữ liệu đầu vào riêng của máy, không commit
├── var/
│   ├── reports/                # kết quả báo cáo cục bộ
│   ├── cache/                  # bộ nhớ đệm có thể tạo lại
│   └── tmp/                    # tệp trung gian của ứng dụng
├── dist/                       # wheel và source distribution được build
└── .venv/                      # môi trường Python của máy phát triển
```

Các thư mục như `var/`, `data/local/`, `dist/` và `.venv/` không cần tồn tại trong bản clone mới. Chương trình hoặc công cụ tạo chúng khi cần. Chú thích trong cây thư mục chỉ mô tả chính sách, không thay thế cấu hình Git hay cấu hình đóng gói.

### Mã nguồn không nên là nơi ghi dữ liệu

`src/report_app/` chứa phần ứng dụng được cài đặt. Không ghi báo cáo vào `src/report_app/reports/` chỉ vì đã có thể tìm được thư mục này bằng `__file__`.

Có ba lý do:

- Sau khi cài đặt, mã có thể nằm trong `site-packages`, không phải thư mục làm việc của người dùng.
- Tài khoản chạy dịch vụ có thể chỉ được đọc mã, không được ghi vào đó.
- Việc ghi vào thư mục gói khiến một lần cài đặt hoặc thay thế bản phát hành có thể làm mất kết quả cũ.

Trong triển khai, có thể hình dung hai vùng riêng: **mã và tài nguyên chỉ đọc**; **đường dẫn dữ liệu được cấp quyền ghi có chủ đích**.

### Không cần một thư mục cho mọi khái niệm

Một công cụ nhỏ có thể chỉ cần `src/`, `tests/` và `var/`. Không cần tạo trước hàng chục thư mục rỗng. Tuy nhiên, dù số thư mục ít, vẫn phải phân biệt rõ mã, bí mật, dữ liệu thử và dữ liệu vận hành. Tách trách nhiệm quan trọng hơn việc áp dụng nguyên xi cây thư mục của một dự án lớn.

## 3. Tách cấu hình khỏi mã, nhưng giữ cấu trúc cấu hình trong mã

Cấu hình trả lời các câu hỏi như: kết nối dịch vụ nào, giới hạn đầu vào bao nhiêu, ghi nhật ký ở mức nào, dùng thư mục lưu trữ nào. Những giá trị đó có thể thay đổi mà không thay đổi nghiệp vụ.

Không nên viết như sau:

```python
# Không nên: vừa gắn mã với một máy, vừa có nguy cơ lộ bí mật.
DATABASE_URL = "postgresql://app:real-password@internal-db/app"
REPORT_DIR = "/home/developer/Desktop/reports"
```

Tách cấu hình không có nghĩa là mọi giá trị đều phải trở thành biến môi trường. Một hằng số mô tả nghiệp vụ, chẳng hạn tập trạng thái đơn hàng được chấp nhận, có thể thuộc mã nguồn. Một giới hạn có ý nghĩa hợp đồng với khách hàng cũng cần được quản lý thay đổi cẩn thận, không nên trở thành một “nút vặn” tùy tiện.

### Ba lớp cần phân biệt

1. **Khai báo và kiểm tra cấu hình:** tên trường, kiểu dữ liệu, giá trị mặc định an toàn, quy tắc hợp lệ. Lớp này nằm trong mã và được kiểm thử.
2. **Hướng dẫn cấu hình:** biến nào bắt buộc, đơn vị, ví dụ, cách ưu tiên nguồn. Lớp này được quản lý phiên bản trong tài liệu hoặc `.env.example`.
3. **Giá trị thực tế:** mật khẩu, địa chỉ dịch vụ từng môi trường, khóa truy cập. Lớp này được cấp từ bên ngoài mã nguồn.

Với ứng dụng thật, bí mật có thể được cấp bằng cơ chế quản lý bí mật hoặc tệp được gắn vào môi trường chạy. Biến môi trường là một giao diện cấu hình tiện dụng, không phải kho bí mật tuyệt đối an toàn. Không in toàn bộ môi trường hay toàn bộ đối tượng cấu hình ra nhật ký.

### Xác định thứ tự ưu tiên

Ví dụ công cụ báo cáo dùng quy tắc:

```text
tham số dòng lệnh rõ ràng > biến môi trường > mặc định trong mã
```

Quy tắc này áp dụng cho những trường hỗ trợ cả ba nguồn. Trong ví dụ bên dưới, mức nhật ký có thể lấy từ dòng lệnh; giới hạn kích thước đầu vào chỉ lấy từ môi trường hoặc mặc định. Đường dẫn đầu vào và đầu ra là tham số bắt buộc, không tự đoán.

Nếu bổ sung tệp cấu hình, hãy ghi rõ nó đứng ở đâu trong thứ tự ưu tiên. Đừng để hai thư viện âm thầm đọc hai tệp `.env` khác nhau rồi ghi đè lẫn nhau.

### `.env.example` không phải `.env`

Một mẫu có thể chứa:

```dotenv
REPORT_LOG_LEVEL=INFO
REPORT_MAX_INPUT_BYTES=1048576
```

`REPORT_MAX_INPUT_BYTES` có đơn vị byte; `1048576` là 1 MiB. Mẫu trên không chứa khóa truy cập và có thể commit.

Python chuẩn không tự đọc `.env`. Trong bài này, chương trình đọc `os.environ`, còn các lệnh minh họa dùng `export` để cấp biến. Chép `.env.example` thành `.env` không làm các biến tự xuất hiện trong tiến trình. Nếu dự án chọn công cụ nạp `.env`, hãy gọi nó tại điểm khởi động, quy định đường dẫn rõ ràng và không bật nó ngầm cho mọi môi trường.

### Đọc cấu hình ở điểm khởi động, không ở thời điểm import

Tránh để thao tác `import` tạo thư mục, mở kết nối hoặc đọc cấu hình rồi lưu vĩnh viễn vào biến toàn cục. Điều đó khiến kiểm thử khó cô lập và làm thứ tự import ảnh hưởng đến cách ứng dụng chạy.

```python
# src/report_app/config.py
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    log_level: str
    max_input_bytes: int


def load_settings(
    environ: Mapping[str, str],
    *,
    log_level_override: str | None = None,
) -> Settings:
    level = (
        log_level_override
        if log_level_override is not None
        else environ.get("REPORT_LOG_LEVEL", "INFO")
    ).upper()
    allowed_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if level not in allowed_levels:
        raise ValueError("REPORT_LOG_LEVEL không hợp lệ")

    raw_limit = environ.get("REPORT_MAX_INPUT_BYTES", "1048576")
    try:
        limit = int(raw_limit)
    except ValueError as exc:
        raise ValueError("REPORT_MAX_INPUT_BYTES phải là số nguyên") from exc
    if limit <= 0:
        raise ValueError("REPORT_MAX_INPUT_BYTES phải lớn hơn 0")

    return Settings(log_level=level, max_input_bytes=limit)
```

Hàm nhận một ánh xạ thay vì tự truy cập môi trường. Nhờ vậy, kiểm thử có thể truyền `{}` hoặc một bộ giá trị riêng mà không sửa môi trường của cả tiến trình. `frozen=True` giúp tránh thay đổi vô tình trên đối tượng cấu hình này, không phải cơ chế bảo mật cho bí mật.

Ứng dụng dòng lệnh gọi hàm một lần trong `main()`. Dịch vụ web gọi lúc tạo ứng dụng hoặc khởi động tiến trình; tác vụ nền cũng cần được khởi động với cấu hình được kiểm tra tương tự. Cấu hình sai nên làm tiến trình dừng sớm với thông báo rõ, thay vì chỉ phát hiện sau khi nhận yêu cầu đầu tiên.

## 4. Dữ liệu mẫu, fixture và dữ liệu thật là ba việc khác nhau

### Dữ liệu mẫu phục vụ người sử dụng hoặc người học

Dữ liệu mẫu nên nhỏ, có chủ đích và đủ để minh họa chức năng. Trong ví dụ này, gói phát hành có lệnh xuất một tệp mẫu, vì vậy mẫu nằm trong `report_app/resources/` và được đóng gói cùng mã.

```json
[
  {"order_id": "DEMO-001", "status": "paid", "total_vnd": 120000},
  {"order_id": "DEMO-002", "status": "paid", "total_vnd": 200000},
  {"order_id": "DEMO-003", "status": "cancelled", "total_vnd": 80000}
]
```

Các mã `DEMO-*` là dữ liệu giả. `total_vnd` dùng số nguyên với đơn vị đồng Việt Nam, không dùng số thực để biểu diễn số tiền trong bài này.

Không lấy một bản xuất cơ sở dữ liệu thật rồi gọi nó là mẫu chỉ vì đã đổi tên tệp. Cần loại bỏ dữ liệu cá nhân, bí mật và các thông tin có thể kết hợp để nhận diện người dùng. Nếu không chứng minh được dữ liệu đã đủ an toàn và được phép sử dụng, hãy tạo dữ liệu tổng hợp.

### Fixture phục vụ một điều kiện kiểm thử cụ thể

Fixture có thể cố tình sai, thiếu trường hoặc chạm trường hợp biên. Nó không nhất thiết hợp lệ như dữ liệu mẫu để người dùng chạy thử.

Ví dụ `tests/fixtures/orders_invalid.json`:

```json
[
  {"order_id": "CASE-NEGATIVE", "status": "paid", "total_vnd": -1}
]
```

Mục đích là kiểm tra hệ thống từ chối số tiền âm. Đừng trộn fixture này với mẫu hướng dẫn rồi khiến lệnh chạy thử thất bại ngay lần đầu.

Với vài giá trị nhỏ, dữ liệu kiểm thử viết trực tiếp trong hàm kiểm thử thường dễ đọc hơn một tệp riêng. Chỉ tách thành fixture khi định dạng tệp, nội dung lớn hoặc việc dùng chung thực sự có ích.

### Dữ liệu nạp ban đầu không phải dữ liệu mẫu

Một số ứng dụng cần bảng quyền hạn hoặc danh mục bắt buộc để vận hành. Dữ liệu nạp ban đầu này phải có quy trình riêng: áp dụng cho môi trường nào, chạy lại có tạo bản ghi trùng không, có thể cập nhật ra sao, có làm thay đổi dữ liệu đang dùng không.

Không tự động nạp tài khoản mẫu hoặc đơn hàng giả khi dịch vụ production khởi động. Lệnh nạp dữ liệu demo nên là thao tác tường minh, bị giới hạn môi trường và tách khỏi bước khởi động thông thường.

Tương tự, **tệp migration mô tả cách thay đổi lược đồ** thường được quản lý cùng mã, còn **cơ sở dữ liệu sau khi áp dụng migration** là trạng thái của môi trường. Không vì cả hai liên quan tới cơ sở dữ liệu mà đặt chung chính sách xóa hay đóng gói.

## 5. Tệp sinh ra: có thể tái tạo đến đâu?

Tệp sinh ra thường bao gồm:

- `build/`, `dist/`, thông tin `*.egg-info/` do công cụ đóng gói tạo.
- Báo cáo kiểm thử, kết quả đo độ bao phủ, tệp biên dịch bytecode.
- Bộ nhớ đệm, tệp tạm trong quá trình xử lý.
- Báo cáo nghiệp vụ được xuất theo một lần chạy.

Tuy nhiên, một báo cáo là kết quả tạo ra từ mã nhưng vẫn có thể cần lưu để kiểm toán hoặc đối soát. Khả năng tạo lại phụ thuộc vào việc còn giữ đúng đầu vào, phiên bản mã và cấu hình liên quan hay không. Vì vậy, “được sinh ra” chưa đủ để kết luận “xóa lúc nào cũng được”.

Hãy gắn chính sách cụ thể:

| Vùng | Có thể xóa? | Lưu ý |
|---|---|---|
| Cache tính toán | Có, nếu có đường tái tạo đã xác định | Lần chạy sau có thể chậm hơn |
| Tệp tạm của một tác vụ đã kết thúc | Có theo thời hạn dọn đã quy định | Không xóa tệp tác vụ khác đang dùng |
| Wheel trong máy phát triển | Có thể build lại khi đủ đầu vào | Bản đã phát hành nên được lưu trong kho hiện vật phát hành |
| Báo cáo nghiệp vụ cần đối soát | Theo chính sách lưu trữ, không xóa tùy tiện | Cần liên hệ với phiên bản và nguồn dữ liệu |
| Tệp do người dùng tải lên | Không coi là cache | Có lưu bền, kiểm soát truy cập và sao lưu phù hợp |

Trong một dịch vụ web nhiều tiến trình, tên cố định như `/tmp/report.csv` rất dễ va chạm. Dùng thư mục tạm hoặc tên theo tác vụ; đóng tệp và dọn theo phạm vi sở hữu. Không giả định hai worker cùng nhìn thấy một ổ đĩa cục bộ, đặc biệt khi chúng chạy trên hai máy hoặc hai container khác nhau.

Đối với container, tệp ghi trong lớp ghi của container có thể mất khi container bị thay thế. Trạng thái cần giữ phải được đưa vào vùng lưu bền hoặc dịch vụ lưu trữ được cấu hình, không dựa vào việc thư mục vẫn còn sau khi triển khai.

## 6. Đường dẫn: phân biệt nơi cài mã và nơi người dùng làm việc

Đây là một lỗi rất phổ biến:

```python
# Đường dẫn tương đối được hiểu theo thư mục làm việc hiện tại.
with open("data/sample.json", encoding="utf-8") as file:
    content = file.read()
```

Đoạn mã có thể chạy được khi đứng ở gốc kho mã nhưng thất bại khi gọi chương trình từ nơi khác, chạy kiểm thử, chạy qua máy chủ WSGI/ASGI hoặc chạy tác vụ nền.

Không có một “gốc dự án” luôn sẵn khi ứng dụng đã được cài đặt. Hãy dùng nguồn xác định đường dẫn phù hợp với loại dữ liệu:

| Loại đường dẫn | Cách xác định |
|---|---|
| Tài nguyên đi kèm gói | `importlib.resources` |
| Tệp đầu vào, đầu ra của CLI | Tham số người dùng cung cấp, có quy ước về đường dẫn tương đối |
| Thư mục dữ liệu vận hành của dịch vụ | Cấu hình được cấp khi triển khai |
| Fixture trong kiểm thử | Tính từ vị trí tệp kiểm thử |
| Tệp trung gian ngắn hạn | Công cụ như `tempfile`, với phạm vi dọn rõ ràng |

### Tài nguyên gói không cần được coi là một đường dẫn ghi được

```python
from importlib.resources import files

sample_bytes = (
    files("report_app")
    .joinpath("resources/orders.example.json")
    .read_bytes()
)
```

Cách đọc này không phụ thuộc vào thư mục làm việc hiện tại. Đối tượng tài nguyên không phải lúc nào cũng là `pathlib.Path` thông thường. Nếu một thư viện bắt buộc nhận đường dẫn trên hệ thống tệp, có thể dùng `importlib.resources.as_file()` trong một khối `with`; không giữ đường dẫn tạm đó để sử dụng sau khi khối đã kết thúc.

Một fixture chỉ dành cho kiểm thử có thể được đọc như sau:

```python
from pathlib import Path

fixture_path = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "orders_invalid.json"
)
```

Không dùng cách đi ngược nhiều cấp từ `__file__` để tìm `data/` của kho mã trong mã ứng dụng đã phát hành. Việc nó hoạt động ở bản checkout không chứng minh nó sẽ hoạt động trong wheel.

### Quy ước đường dẫn CLI phải dễ đoán

Một quy ước hợp lý là đường dẫn tương đối do người dùng nhập được hiểu từ thư mục họ đang đứng khi gọi lệnh. Với chuỗi nhập `raw_path`, ứng dụng có thể dùng `Path(raw_path).expanduser().resolve()` để chuẩn hóa trước khi hiển thị hoặc kiểm tra, nhưng `resolve()` không tự biến một đường dẫn thành an toàn hay nằm trong vùng được cấp phép.

CLI tin cậy tham số của người vận hành không có cùng mô hình rủi ro với API nhận tên tệp từ người dùng trên mạng. Với API, không nối trực tiếp tên tệp không tin cậy vào một thư mục rồi cho phép đọc/ghi tùy ý. Hãy dùng mã định danh do hệ thống quản lý và cơ chế kiểm soát truy cập phù hợp.

## 7. Ví dụ hoàn chỉnh: công cụ tạo báo cáo không ghi vào mã nguồn

Ví dụ yêu cầu Python 3.11 trở lên, dùng thư viện chuẩn khi chạy. Người học có thể tạo các tệp theo cây thư mục đã giới thiệu. Mục đích là quan sát luồng dữ liệu, không phải xây một hệ thống báo cáo đầy đủ.

Luồng chính:

```mermaid
flowchart TD
    A["Tham số CLI"] --> B{"Lệnh được chọn"}
    B -->|sample| C["Đọc tài nguyên mẫu trong gói"]
    C --> D["Ghi tệp mẫu mới ngoài gói"]
    B -->|report| E["Nạp và kiểm tra cấu hình"]
    F["Biến môi trường"] --> E
    E --> G["Đọc đầu vào ngoài gói với giới hạn byte"]
    G --> H["Hàm nghiệp vụ không đọc môi trường hay đường dẫn"]
    H --> I["Ghi báo cáo mới ngoài gói"]
    E -->|Cấu hình sai| J["Dừng với mã thoát 2"]
    G -->|JSON sai hoặc quá lớn| J
    H -->|Đơn hàng không hợp lệ| J
    I -->|Đích đã tồn tại| J
    D -->|Đích đã tồn tại| J
```

### 7.1. Khai báo gói và tài nguyên được phát hành

`src/report_app/__init__.py` có thể để rỗng. Đặt dữ liệu mẫu ba đơn hàng ở `src/report_app/resources/orders.example.json`. `config.py` dùng nội dung ở mục 3.

`pyproject.toml` tối thiểu:

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "report-app-demo"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[project.scripts]
report-demo = "report_app.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
report_app = ["resources/*.json"]
```

Mục `package-data` là quyết định đưa mẫu cần lúc chạy vào gói phát hành. Việc một tệp có trong Git không tự bảo đảm nó có trong wheel, và `.gitignore` không phải danh sách xác định nội dung wheel. Với dự án thật, cần kiểm soát cả quy trình build và những tệp nó lấy vào.

### 7.2. Giữ nghiệp vụ độc lập với môi trường và hệ thống tệp

```python
# src/report_app/reports.py

def summarize_orders(rows: object) -> dict[str, int]:
    if not isinstance(rows, list):
        raise ValueError("Đầu vào phải là một danh sách đơn hàng")

    paid_count = 0
    paid_total = 0
    seen_ids: set[str] = set()

    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Mỗi đơn hàng phải là một đối tượng JSON")

        order_id = row.get("order_id")
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("order_id phải là chuỗi không rỗng")
        if order_id in seen_ids:
            raise ValueError("order_id không được trùng")
        seen_ids.add(order_id)

        status = row.get("status")
        if status not in ("paid", "cancelled"):
            raise ValueError("status phải là paid hoặc cancelled")

        amount = row.get("total_vnd")
        # bool là lớp con của int trong Python, cần loại riêng ở đây.
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("total_vnd phải là số nguyên không âm")

        if status == "paid":
            paid_count += 1
            paid_total += amount

    return {
        "order_count": len(rows),
        "paid_order_count": paid_count,
        "paid_total_vnd": paid_total,
    }
```

Hàm không biết dữ liệu đến từ một tệp, API hay cơ sở dữ liệu. Nó cũng không tự tìm `.env`, tạo thư mục hoặc ghi báo cáo. Khi mở rộng sang ứng dụng web, có thể dùng lại hàm này sau lớp đọc và chuyển đổi dữ liệu.

### 7.3. Để lớp dòng lệnh điều phối đầu vào, cấu hình và đầu ra

```python
# src/report_app/cli.py
import argparse
import json
import logging
import os
from importlib.resources import files
from pathlib import Path

from .config import load_settings
from .reports import summarize_orders


def write_new_file(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Không âm thầm ghi đè một tệp đã có.
    with path.open("xb") as file:
        file.write(content)


def read_orders(path: Path, max_bytes: int) -> object:
    with path.open("rb") as file:
        payload = file.read(max_bytes + 1)
    if len(payload) > max_bytes:
        raise ValueError("Tệp đầu vào vượt giới hạn kích thước")
    return json.loads(payload)


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="report-demo")
    commands = parser.add_subparsers(dest="command", required=True)

    sample = commands.add_parser("sample", help="Xuất dữ liệu mẫu")
    sample.add_argument("--output", type=Path, required=True)

    report = commands.add_parser("report", help="Tạo báo cáo đơn hàng")
    report.add_argument("--input", type=Path, required=True)
    report.add_argument("--output", type=Path, required=True)
    report.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default=None,
    )
    return parser


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()

    try:
        output = args.output.expanduser().resolve()

        if args.command == "sample":
            payload = (
                files("report_app")
                .joinpath("resources/orders.example.json")
                .read_bytes()
            )
        else:
            settings = load_settings(
                os.environ,
                log_level_override=args.log_level,
            )
            logging.basicConfig(level=settings.log_level)
            source = args.input.expanduser().resolve()
            if source == output:
                raise ValueError("Đầu vào và đầu ra phải khác nhau")
            rows = read_orders(source, settings.max_input_bytes)
            summary = summarize_orders(rows)
            payload = (
                json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
            ).encode("utf-8")

        write_new_file(output, payload)
    except (OSError, ValueError) as exc:
        parser.exit(status=2, message=f"Lỗi: {exc}\n")

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Phân tích các lựa chọn thiết kế:

- Chỉ `main()` đọc môi trường thật, sau khi biết người dùng muốn thực hiện lệnh nào. Nhờ vậy có thể kiểm thử `load_settings()` bằng ánh xạ riêng, không phụ thuộc `.env` hoặc thứ tự import.
- Lệnh `sample` đọc mẫu trong gói rồi chép ra vị trí người dùng chọn. Không sửa mẫu gốc, vì tài nguyên đi cùng phiên bản phát hành có thể chỉ được đọc trong `site-packages`.
- Lệnh `report` chỉ đọc tệp đầu vào được chỉ định. Không tự chuyển sang dữ liệu mẫu nếu đầu vào thiếu, vì một báo cáo demo có thể bị nhầm là kết quả từ dữ liệu thật.
- Hàm ghi tạo thư mục tại thời điểm thực hiện thao tác, không tạo khi import module. Việc import để kiểm thử hay lắp ghép ứng dụng vì thế không tự thay đổi hệ thống tệp.
- Chế độ `xb` từ chối tệp đã tồn tại để tránh làm mất báo cáo cũ. Lần chạy lại cần chọn tên khác hoặc chủ động quản lý kết quả cũ.
- Giới hạn đầu vào được kiểm tra bằng cách đọc tối đa giới hạn cộng một byte, thay vì đọc toàn bộ tệp rất lớn. Điều này giới hạn lượng byte đọc trong một lần kiểm tra, nhưng không thay thế mọi kiểm soát tài nguyên khi triển khai dịch vụ.

Đây vẫn là công cụ minh họa: thao tác ghi không phải một giao thức xuất bản nguyên tử. Nếu tiến trình bị dừng hoặc ổ đĩa đầy trong lúc ghi, có thể để lại tệp chưa hoàn chỉnh. Với kết quả cần được tiến trình khác đọc ngay, nên ghi vào tệp tạm trong cùng hệ thống tệp rồi công bố bằng thao tác thay thế phù hợp; đồng thời xác định rõ quy tắc ghi đè và tranh chấp giữa các tác vụ. Không đánh đồng “không ghi đè” với “ghi nguyên tử”.

Các nhánh ngoại lệ có kết quả xác định:

| Dữ kiện đầu vào hoặc trạng thái | Kết quả của CLI | Vì sao không tiếp tục? |
|---|---|---|
| `REPORT_MAX_INPUT_BYTES=0` khi chạy `report` | Báo lỗi cấu hình, mã thoát `2`, không tạo báo cáo mới | Cấu hình được kiểm tra trước khi đọc đầu vào và gọi hàm ghi |
| Hai đơn có cùng `order_id`, hoặc số tiền là JSON `true` | Báo lỗi nghiệp vụ, mã thoát `2`, không tạo báo cáo mới | Không được tạo thống kê từ dữ liệu không đáp ứng hợp đồng |
| Đường dẫn đầu ra đã tồn tại | Báo lỗi, mã thoát `2`, giữ nguyên nội dung tệp cũ | Mở bằng `xb` không cho ghi đè |
| Danh sách đầu vào là `[]` | Xuất ba thống kê đều bằng `0` | Không có đơn hàng là trường hợp hợp lệ, không phải lỗi đọc tệp |

### 7.4. Chạy từ gốc dự án

Trong một shell tương thích với các lệnh bên dưới:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .

export REPORT_LOG_LEVEL=INFO
export REPORT_MAX_INPUT_BYTES=1048576

report-demo sample --output data/local/orders.json
report-demo report \
  --input data/local/orders.json \
  --output var/reports/summary.json
```

Kết quả trong `var/reports/summary.json`:

```json
{
  "order_count": 3,
  "paid_order_count": 2,
  "paid_total_vnd": 320000
}
```

Đơn hàng bị hủy có giá trị `80000` đồng không được cộng vào số tiền đã thanh toán. Không thay đổi đơn vị hay cộng tất cả ba đơn hàng chỉ vì chúng cùng xuất hiện trong tệp.

Khi gọi từ một thư mục khác, dùng đường dẫn phù hợp với thư mục đó hoặc truyền đường dẫn tuyệt đối. Việc đọc mẫu trong gói vẫn hoạt động như cũ, vì nó không dựa vào `Path.cwd()`.

### 7.5. Kiểm thử không cần tệp môi trường thật

```python
# tests/test_reports.py
import json
import unittest
from pathlib import Path

from report_app.config import load_settings
from report_app.reports import summarize_orders


class ReportTests(unittest.TestCase):
    def test_only_paid_orders_contribute_to_total(self):
        rows = [
            {"order_id": "A", "status": "paid", "total_vnd": 120000},
            {"order_id": "B", "status": "cancelled", "total_vnd": 80000},
        ]
        self.assertEqual(
            summarize_orders(rows),
            {"order_count": 2, "paid_order_count": 1, "paid_total_vnd": 120000},
        )

    def test_negative_amount_fixture_is_rejected(self):
        fixture = Path(__file__).resolve().parent / "fixtures/orders_invalid.json"
        rows = json.loads(fixture.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            summarize_orders(rows)

    def test_cli_log_level_has_priority(self):
        settings = load_settings(
            {"REPORT_LOG_LEVEL": "WARNING"},
            log_level_override="DEBUG",
        )
        self.assertEqual(settings.log_level, "DEBUG")

    def test_invalid_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            load_settings({"REPORT_MAX_INPUT_BYTES": "0"})
```

Chạy sau khi cài gói trong môi trường phát triển:

```bash
python -m unittest discover -s tests
```

Các kiểm thử trên không cần mật khẩu, không gọi dịch vụ bên ngoài và không ghi vào `src/`. Chúng minh họa lợi ích trực tiếp của việc tách cấu hình và I/O khỏi nghiệp vụ.

Với kiểm thử cần ghi tệp, dùng `tempfile.TemporaryDirectory()` cho mỗi ca và dọn bằng khối `with`. Không để các ca cùng ghi `var/reports/summary.json`, vì chúng có thể ảnh hưởng nhau hoặc thất bại khi chạy song song.

## 8. Git, gói cài đặt và bản triển khai là ba bộ lọc khác nhau

### Chính sách Git

Một `.gitignore` phù hợp với ví dụ:

```gitignore
# Môi trường Python và tệp do công cụ tạo
.venv/
__pycache__/
*.py[cod]
*.egg-info/
build/
dist/

# Kết quả kiểm thử
.pytest_cache/
.coverage
htmlcov/

# Giá trị cấu hình riêng của môi trường
.env
.env.*
!.env.example

# Đầu vào riêng của máy và đầu ra cục bộ
/data/local/
/var/
```

Không dùng quy tắc quá rộng như `*.json` hoặc `/data/` nếu nó sẽ che mất các mẫu cần được quản lý phiên bản. Sau khi thêm tệp mới, cần xem danh sách thay đổi để chắc chắn fixture hoặc tài nguyên bắt buộc không bị bỏ qua ngoài ý muốn.

`.gitignore` chỉ ngăn việc thêm những tệp chưa được theo dõi theo quy tắc thông thường. Nó không xóa một bí mật đã được commit, không xóa lịch sử và không thu hồi khóa đã lộ. Khi bí mật đã bị đưa vào kho mã, cần xử lý việc thu hồi hoặc xoay vòng bí mật và khắc phục lịch sử theo quy trình của dự án; chỉ thêm dòng ignore là không đủ.

### Chính sách đóng gói

Trong ví dụ, chỉ mẫu cần cho lệnh `sample` được khai báo làm tài nguyên gói. Fixture dành riêng cho kiểm thử không phải dữ liệu ứng dụng cần đọc lúc chạy. Tùy công cụ build và cấu hình, source distribution có thể chứa thêm tệp phục vụ phát triển; không nên suy đoán nội dung của nó từ tên thư mục.

Một phép kiểm tra phát hành hữu ích là:

1. Build gói từ nguồn đã kiểm soát.
2. Cài wheel vào môi trường sạch, không dựa vào cài editable đang có.
3. Chuyển sang thư mục không chứa checkout.
4. Chạy lệnh xuất mẫu và lệnh báo cáo với đường dẫn tạm đã chỉ định.
5. Kiểm tra gói không chứa `.env`, dữ liệu cục bộ, báo cáo cũ hay thông tin nhạy cảm.

Kiểm thử bằng cài editable chỉ chứng minh đường chạy trong môi trường phát triển đó. Nó chưa chứng minh mọi tài nguyên cần thiết có mặt trong wheel.

### Chính sách triển khai

Nếu dùng container, `.dockerignore` quyết định tệp nào được gửi vào ngữ cảnh build. Nó không thay thế `.gitignore` hoặc cấu hình package data. Một lệnh sao chép cả kho mã vào image có thể mang theo tệp riêng của máy nếu ngữ cảnh build không được lọc.

Trong CI và production, nên tách:

- Mã và tài nguyên của bản phát hành.
- Cấu hình được cấp cho môi trường chạy.
- Bí mật được cấp theo quyền cần thiết.
- Kho lưu trạng thái bền và đầu ra cần lưu giữ.
- Các hiện vật build hoặc báo cáo kiểm thử lưu bởi hệ thống CI.

Đừng đưa `.venv/` của máy phát triển vào gói phát hành để thay cho quy trình cài đặt. Môi trường đó gắn với đường dẫn, phiên bản Python và hệ điều hành của máy đã tạo nó.

## 9. Áp dụng cho API, cơ sở dữ liệu và tác vụ nền

Với ứng dụng web, ranh giới không thay đổi, chỉ có thêm nhiều tiến trình và nguồn dữ liệu hơn.

| Thành phần | Nên chứa hoặc chịu trách nhiệm | Không nên làm |
|---|---|---|
| Mã ứng dụng và hàm tạo ứng dụng | Lắp ghép dịch vụ từ cấu hình đã kiểm tra | Ghi dữ liệu người dùng cạnh module |
| Cấu hình triển khai WSGI/ASGI | Cách khởi động, số tiến trình, thời hạn xử lý phù hợp môi trường | Chôn mật khẩu trong lệnh hoặc tệp được commit |
| Lớp truy cập cơ sở dữ liệu | Nhận thông tin kết nối, quản lý vòng đời kết nối | Tự chọn một cơ sở dữ liệu demo khi cấu hình thật bị thiếu |
| Worker tác vụ nền | Nhận cấu hình độc lập và truy cập kho dữ liệu được cấp quyền | Giả định tệp cục bộ của web worker tồn tại trên máy mình |
| Dữ liệu tải lên | Lưu ngoài mã, liên kết bằng mã định danh, kiểm soát truy cập | Lưu vào thư mục tài nguyên của gói |
| Nhật ký | Cung cấp thông tin vận hành, có cơ chế thu thập và lưu giữ | Ghi toàn bộ cấu hình, token hoặc nội dung dữ liệu nhạy cảm |

Một mô hình khởi động hợp lý là: đọc và kiểm tra cấu hình, tạo các thành phần phụ thuộc, khởi động ứng dụng, rồi tiếp nhận công việc. Thay đổi cấu hình thường cần khởi động lại hoặc triển khai lại tiến trình theo cơ chế đã quy định; không mặc định rằng sửa `.env` sẽ cập nhật mọi worker đang chạy.

Ở môi trường phát triển, có thể dùng một cơ sở dữ liệu trong `var/` nếu đã chấp nhận nó là trạng thái cục bộ. Tuy nhiên, lệnh “dọn kết quả” không được xóa toàn bộ `var/` nếu thư mục đó còn chứa cơ sở dữ liệu muốn giữ. Với trạng thái quan trọng, hãy tách đường dẫn và đặt tên đủ rõ để chính sách dọn không nhầm với cache.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chạy được từ gốc kho mã nhưng lỗi khi gọi nơi khác | Dùng `open("data/sample.json")` để tìm tài nguyên gói; đường dẫn bị hiểu theo nơi đứng của shell | Đổi sang `files("report_app").joinpath("resources/orders.example.json").read_bytes()`; kiểm tra từ ngoài checkout sau khi cài wheel |
| Kiểm thử cần tệp `.env` của một người | Đọc cấu hình toàn cục lúc import gây phụ thuộc ẩn; ca kiểm thử đổi kết quả theo máy hoặc thứ tự chạy | Gọi `load_settings({"REPORT_LOG_LEVEL": "WARNING"})` trong ca kiểm thử; truyền cấu hình vào thành phần thay vì đọc môi trường khi import |
| Mỗi lần chạy làm Git xuất hiện nhiều tệp mới | Đầu ra nằm trong vùng nguồn hoặc thiếu ignore; người phát triển dễ commit báo cáo riêng của máy | Ghi vào `var/reports/`, thêm `/var/` theo chính sách bài này; không dùng `*.json` vì sẽ che cả mẫu cần commit |
| Wheel lỗi thiếu mẫu email hoặc JSON dù cài editable chạy được | Tài nguyên có trong checkout nhưng chưa khai báo đóng gói; bản cài sạch không có tệp để đọc | Thêm `report_app = ["resources/*.json"]` trong `tool.setuptools.package-data`; kiểm tra nội dung và chạy chính wheel đó |
| Dịch vụ bị từ chối quyền ghi báo cáo sau khi cài đặt | Ghi dưới `src/report_app/` hoặc `site-packages`; tài khoản dịch vụ không có quyền ghi mã | Cấp đường dẫn đầu ra riêng có quyền ghi cho tài khoản chạy; giữ thư mục mã chỉ đọc, không chữa bằng cách mở quyền ghi toàn bộ gói |
| Bản triển khai chứa dữ liệu khách hàng | Build lấy cả thư mục làm việc; dữ liệu riêng bị phát tán cùng wheel hoặc image | Giới hạn package data, loại `.env`, `data/local/`, `var/` khỏi ngữ cảnh build khi phù hợp; rà nội dung hiện vật trước khi phát hành |
| Worker nền không tìm thấy tệp web vừa tạo | Dùng ổ đĩa cục bộ như kho chung; worker ở máy khác không có cùng tệp dù đường dẫn trông giống nhau | Dùng kho lưu trữ chung có kiểm soát truy cập; truyền mã định danh đối tượng qua hàng đợi thay vì đường dẫn chỉ có trên web worker |
| Lệnh dọn cache làm mất cơ sở dữ liệu | Xóa toàn bộ `var/` vì coi mọi tệp ngoài mã là tái tạo được; trạng thái bền mất theo cache | Tách `var/cache/` với `var/state/`; chỉ dọn vùng cache và tệp tạm đã hết hạn thuộc tác vụ, kiểm tra sao lưu cho trạng thái cần giữ |

Khi chỉnh một dự án đang có, có thể di chuyển từng nhóm tệp theo vòng đời. Cập nhật các điểm đọc/ghi, kiểm thử và cấu hình build đi cùng một thay đổi; đừng chỉ đổi vị trí thư mục rồi để đường dẫn cũ rải rác trong mã.

## Bài thực hành

Bốn bài độc lập dưới đây tăng dần từ phân loại đến kiểm chứng bản phát hành. Có thể dùng mã của sản phẩm mẫu làm nền, nhưng mỗi bài có đầu vào và sản phẩm cần nộp riêng. Không dùng dữ liệu thật hoặc bí mật thật; mỗi ca ghi tệp dùng thư mục tạm riêng hoặc tên đầu ra mới.

### Bài 1. Lập chính sách cho từng tệp

**Đầu vào:** Một dự án có tám tệp sau. `.env` chứa giá trị riêng của máy; `orders.json` là đầu vào tổng hợp do người vận hành tạo; `summary.json` chỉ là báo cáo chạy thử có thể tái tạo; `app.sqlite3` là trạng thái cần giữ.

```text
src/report_app/reports.py
.env.example
.env
src/report_app/resources/orders.example.json
tests/fixtures/orders_invalid.json
data/local/orders.json
var/reports/summary.json
var/state/app.sqlite3
```

**Đầu ra:** Bảng tám dòng với bốn cột: vai trò, có vào Git không, có cần trong wheel không, có được dọn như cache không. Nêu riêng cách xử lý `app.sqlite3` để lệnh dọn báo cáo không làm mất cơ sở dữ liệu. Bài này không yêu cầu tạo hay xóa tệp.

### Bài 2. Chạy CLI với đầu vào riêng và đổi thư mục làm việc

**Đầu vào:** Gói `report-app-demo` ở mục 7 đã được cài trong môi trường phát triển; tạo tệp UTF-8 `orders-b2.json` trong một thư mục tạm với nội dung sau:

```json
[
  {"order_id": "LAB-101", "status": "paid", "total_vnd": 45000},
  {"order_id": "LAB-102", "status": "cancelled", "total_vnd": 90000}
]
```

**Yêu cầu:** Đặt `REPORT_LOG_LEVEL=INFO`, `REPORT_MAX_INPUT_BYTES=1048576`; từ một thư mục không chứa checkout, chạy `report-demo sample` ra một tên tệp mới rồi chạy `report-demo report` với đầu vào trên. Dùng đường dẫn tuyệt đối cho mọi tham số tệp. Sau đó chạy lại lệnh báo cáo với đúng đầu ra đã có.

**Đầu ra:** Nhật ký lệnh, JSON báo cáo, mã thoát của hai lần tạo báo cáo và đối chiếu nội dung tệp trước/sau lần chạy lại. Phải chỉ ra vì sao việc xuất mẫu không cần thư mục làm việc là gốc kho mã. Không xóa tệp đầu vào khi dọn kết quả thử.

### Bài 3. Kiểm thử các ranh giới mà không dùng môi trường thật

**Đầu vào:** Dùng các hàm `summarize_orders`, `load_settings`, `write_new_file` ở mục 7 và năm ca độc lập:

1. Danh sách đơn hàng là `[]`.
2. Hai đơn đều có `order_id="DUP"`, `status="paid"`, `total_vnd=1000`.
3. Một đơn có `order_id="BOOL"`, `status="paid"`, `total_vnd=True` sau khi giải mã JSON `true`.
4. Ánh xạ cấu hình có `REPORT_MAX_INPUT_BYTES="0"`.
5. Tệp đích đã chứa chuỗi `GIU-NGUYEN` và được gọi ghi nội dung mới.

**Đầu ra:** Năm unit test, mỗi ca có khẳng định kết quả hoặc ngoại lệ cụ thể. Ca 5 phải dùng thư mục tạm riêng và kiểm tra lại nội dung cũ. Không sửa `os.environ`, không dùng `.env`, không ghi vào `src/` và không cần kết quả từ Bài 2.

### Bài 4. Thiết kế kiểm chứng phát hành và dọn an toàn

**Đầu vào:** Một nhóm gặp ba vấn đề độc lập: lệnh `sample` chỉ chạy khi cài editable; web worker ghi đường dẫn cục bộ rồi gửi đường dẫn đó cho worker ở máy khác; lịch dọn xóa toàn bộ `var/` trong khi `var/state/app.sqlite3` phải được giữ. Mẫu JSON đã nằm trong `src/report_app/resources/`; gói dùng setuptools; dữ liệu tải lên cũng cần lưu bền.

**Đầu ra:** Một kế hoạch sửa gồm cấu hình package data, quy trình kiểm tra wheel trong môi trường sạch từ ngoài checkout, sơ đồ hoặc mô tả nơi lưu dùng chung và quy tắc dọn chỉ rõ vùng được phép xóa. Tiêu chí nghiệm thu phải phát hiện cả thiếu tài nguyên lẫn mất trạng thái. Không thực hiện thao tác xóa dữ liệu thật để chứng minh kế hoạch.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Một phương án phân loại phù hợp với dữ kiện:

| Tệp | Vai trò | Git | Cần trong wheel | Dọn như cache? |
|---|---|---|---|---|
| `src/report_app/reports.py` | Mã nghiệp vụ | Có | Có | Không; đây là phần của bản phát hành |
| `.env.example` | Hướng dẫn cấu hình không có bí mật | Có | Không trong ví dụ này | Không; cần giữ cùng tài liệu nguồn |
| `.env` | Giá trị môi trường riêng | Không | Không | Không; phải quản lý thay đổi có chủ đích |
| `resources/orders.example.json` trong gói | Mẫu phục vụ lệnh `sample` | Có | Có | Không; thiếu nó làm chức năng phát hành bị lỗi |
| `tests/fixtures/orders_invalid.json` | Fixture từ chối số âm | Có | Không | Không trong kho nguồn; đây là đầu vào kiểm thử |
| `data/local/orders.json` | Đầu vào cục bộ | Không | Không | Không mặc định; chỉ xóa khi người sở hữu cho phép |
| `var/reports/summary.json` | Kết quả chạy thử tái tạo được | Không | Không | Có theo phạm vi bài thử, sau khi không còn ai dùng |
| `var/state/app.sqlite3` | Trạng thái bền | Không | Không | Không; cần sao lưu và chính sách lưu giữ |

Lệnh dọn chỉ được chọn vùng báo cáo/cache đã quy định, không chọn `var/` làm gốc xóa chung. Việc không theo dõi tệp bằng Git không chứng minh tệp đó có thể tái tạo.

**Bài 2.** Trong shell đã kích hoạt môi trường cài gói, hai biến môi trường được cấp như mục 7. Các lệnh dùng đường dẫn tuyệt đối đến thư mục tạm do người học chọn, không dùng đường dẫn tương đối tới checkout. Lệnh xuất mẫu tạo ba đơn `DEMO-*`; tệp đó độc lập với `orders-b2.json` và không phải đầu vào thay thế của báo cáo.

JSON báo cáo từ `orders-b2.json` phải là:

```json
{
  "order_count": 2,
  "paid_order_count": 1,
  "paid_total_vnd": 45000
}
```

Lần tạo báo cáo đầu tiên thành công với mã thoát `0`; chương trình in đường dẫn tuyệt đối của đầu ra. Lần chạy lại trả mã `2`, báo tệp đã tồn tại và giữ nguyên JSON cũ do `open("xb")`. Đơn bị hủy `90000` đồng không được cộng vào tổng đã thanh toán. Lệnh `sample` vẫn tìm được tài nguyên qua `importlib.resources`, không qua nơi đứng của shell. Phép kiểm tra cài editable này chưa thay thế được kiểm tra wheel ở Bài 4.

**Bài 3.** Có thể bổ sung lớp kiểm thử sau; mỗi hàm là một ca độc lập:

```python
import tempfile
import unittest
from pathlib import Path

from report_app.cli import write_new_file
from report_app.config import load_settings
from report_app.reports import summarize_orders


class BoundaryTests(unittest.TestCase):
    def test_empty_orders(self):
        self.assertEqual(
            summarize_orders([]),
            {"order_count": 0, "paid_order_count": 0, "paid_total_vnd": 0},
        )

    def test_duplicate_ids(self):
        row = {"order_id": "DUP", "status": "paid", "total_vnd": 1000}
        with self.assertRaises(ValueError):
            summarize_orders([row, dict(row)])

    def test_boolean_amount(self):
        row = {"order_id": "BOOL", "status": "paid", "total_vnd": True}
        with self.assertRaises(ValueError):
            summarize_orders([row])

    def test_zero_limit(self):
        with self.assertRaises(ValueError):
            load_settings({"REPORT_MAX_INPUT_BYTES": "0"})

    def test_existing_output_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "summary.json"
            output.write_bytes(b"GIU-NGUYEN")
            with self.assertRaises(FileExistsError):
                write_new_file(output, b"new content")
            self.assertEqual(output.read_bytes(), b"GIU-NGUYEN")
```

Danh sách rỗng là đầu vào hợp lệ nên trả thống kê bằng không. Mã trùng và kiểu `bool` bị từ chối để tránh báo cáo sai; giới hạn bằng không vi phạm hợp đồng cấu hình. Ca cuối kiểm tra đồng thời có ngoại lệ và không mất nội dung, thay vì chỉ kiểm tra chương trình báo lỗi.

**Bài 4.** Kế hoạch sửa có thể gồm:

- Khai báo `[tool.setuptools.package-data]` với `report_app = ["resources/*.json"]`; đây là tài nguyên chạy thật, không phải fixture. Kiểm tra wheel thực sự chứa mẫu và không chứa `.env`, đầu vào cục bộ hoặc trạng thái.
- Build từ nguồn đã kiểm soát, cài **wheel vừa build** vào một môi trường mới không cài editable, chuyển ra ngoài checkout rồi chạy `sample` và `report` với thư mục tạm. Mẫu ba đơn trong gói phải tạo báo cáo `3` đơn, `2` đã thanh toán, tổng `320000` đồng; nếu thiếu mẫu, kiểm tra phải thất bại thay vì lấy mẫu từ checkout.
- Web worker và worker nền truy cập cùng một kho đối tượng hoặc vùng lưu trữ chung đã được cấp quyền. Hàng đợi mang mã định danh đối tượng, không mang đường dẫn chỉ tồn tại trên máy web; tệp tải lên được giữ ngoài gói và có chính sách sao lưu/lưu giữ.
- Chỉ dọn `var/cache/` và tệp tạm đã hết hạn không còn tác vụ sở hữu. Báo cáo chạy thử được dọn riêng theo chính sách; không xóa `var/state/`, kho tải lên hoặc toàn bộ `var/`. Kiểm tra bằng bộ tệp tổng hợp trong thư mục tạm và xác nhận bản sao `app.sqlite3` thử không bị chọn, đồng thời kiểm chứng khả năng phục hồi trạng thái qua quy trình sao lưu.

Cấu hình đóng gói giải quyết sự khác biệt giữa checkout và wheel; kho chung giải quyết ranh giới giữa các máy; phạm vi dọn giải quyết vòng đời. Một thay đổi tên thư mục đơn thuần không sửa được cả ba lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tệp cùng đuôi `.json` có thể có chính sách Git và đóng gói khác nhau?
2. `.env.example` khác `.env` ở trách nhiệm nào, và việc chép tệp mẫu có tự cấp biến cho Python không?
3. Nếu `REPORT_LOG_LEVEL=WARNING` nhưng CLI nhận `--log-level DEBUG`, giá trị nào được chọn và vì sao?
4. Vì sao `importlib.resources` vẫn cần đi cùng khai báo package data và kiểm tra wheel?
5. Điều gì xảy ra nếu hàm chỉ kiểm tra `isinstance(total_vnd, int)` khi JSON chứa `true`?
6. Chế độ ghi `xb` có bảo đảm báo cáo luôn hoàn chỉnh khi máy hết dung lượng không? Điều này khác gì với chính sách giữ báo cáo để đối soát?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Vai trò và vòng đời mới quyết định chính sách: mẫu tổng hợp có thể commit và phát hành, còn JSON chứa dữ liệu riêng phải nằm ngoài Git/wheel. Đuôi tệp chỉ mô tả định dạng, không mô tả quyền sở hữu hay độ nhạy cảm.
2. `.env.example` mô tả tên biến, đơn vị và giá trị minh họa an toàn; `.env` có thể mang giá trị riêng hoặc bí mật. Python chuẩn không tự nạp `.env`, nên cần cấp môi trường tiến trình hoặc dùng cơ chế nạp được cấu hình tường minh.
3. Chọn `DEBUG` vì tham số CLI rõ ràng ưu tiên hơn môi trường cho trường này. Hàm nhận `log_level_override` để áp dụng quy tắc mà không sửa môi trường toàn cục; quy tắc không có nghĩa mọi trường đều có tham số CLI tương ứng.
4. API tài nguyên giải quyết cách tìm/đọc, không tự đưa tệp vào gói. Nếu wheel không chứa JSON, API vẫn không thể đọc nó; chỉ kiểm tra bản cài sạch ngoài checkout mới phát hiện phụ thuộc vào tệp nguồn còn sót lại.
5. JSON `true` trở thành `True`, mà `bool` là lớp con của `int`; phép kiểm tra đó vô tình chấp nhận nó và có thể cộng như `1` đồng. Cần loại `bool` trước hoặc kiểm tra hợp đồng kiểu chặt tương đương.
6. Không. `xb` chỉ từ chối đích đã tồn tại; lỗi trong lúc ghi vẫn có thể để lại tệp dở, nên xuất bản nguyên tử cần thiết kế riêng. Giữ báo cáo để đối soát là quyết định lưu trữ theo nghiệp vụ, không được suy ra từ chế độ mở tệp hay từ việc báo cáo là đầu ra sinh ra.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi vùng tệp có mô tả vòng đời, chủ sở hữu và quyết định Git/wheel/dọn riêng; trạng thái bền không bị gắn nhãn cache.
- [ ] Mã ứng dụng và tài nguyên trong gói chỉ cần quyền đọc; mọi thao tác ghi dùng đường dẫn ngoài gói được cấp rõ ràng.
- [ ] `.env.example` không có bí mật thật, ghi đúng đơn vị; `.env` và dữ liệu riêng không xuất hiện trong hiện vật phát hành.
- [ ] Cấu hình được kiểm tra tại khởi động, thứ tự ưu tiên được ghi rõ và ca giới hạn bằng `0` bị từ chối trước khi tạo báo cáo.
- [ ] Mẫu ba đơn là dữ liệu tổng hợp hợp lệ; fixture lỗi được tách riêng và không được nạp vào production khi khởi động.
- [ ] Wheel thực tế chứa `resources/orders.example.json`; lệnh `sample` chạy được sau khi cài sạch và chuyển ra ngoài checkout.
- [ ] Báo cáo mẫu trả `3` đơn, `2` đã thanh toán và `320000` đồng; ca danh sách rỗng, mã trùng và số tiền boolean được kiểm thử.
- [ ] Lần ghi vào đích đã có bị từ chối và nội dung cũ được xác nhận không đổi; giới hạn của việc ghi không nguyên tử được ghi rõ.
- [ ] Quy tắc Git, đóng gói và ngữ cảnh build được kiểm tra riêng, không dựa vào một tệp ignore để suy ra an toàn của mọi hiện vật.
- [ ] Phạm vi dọn chỉ chọn cache/tệp tạm/kết quả thử được phép; cơ sở dữ liệu và dữ liệu tải lên có vùng lưu bền, quyền truy cập và phương án phục hồi riêng.

## Kết luận

Tách mã, cấu hình, dữ liệu mẫu và tệp sinh ra là cách làm rõ **quyền sở hữu, vòng đời và nơi lưu trữ**, không chỉ là thao tác sắp xếp thư mục. Giữ mã và tài nguyên phát hành ở vùng ổn định; cấp cấu hình theo môi trường; dùng dữ liệu mẫu an toàn; đặt đầu ra và trạng thái vận hành ngoài gói cài đặt.

Khi các ranh giới này được thể hiện cả trong mã, kiểm thử, Git và quy trình build, ứng dụng Python sẽ dễ chuyển từ một lệnh chạy cục bộ sang dịch vụ web hoặc tác vụ nền mà không kéo theo các giả định về máy của người phát triển.

## Tài liệu tham khảo

- [Python: importlib.resources](https://docs.python.org/3/library/importlib.resources.html): Tra cứu `files()`, `as_file()` và cách đọc tài nguyên gói mà không giả định chúng là đường dẫn ghi được trên đĩa.
- [Python: pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu `Path`, quy tắc đường dẫn, `resolve()`, `mkdir()` và `open()` để tách nơi lưu mã với nơi đọc/ghi dữ liệu.
- [Setuptools: tài liệu chính thức](https://setuptools.pypa.io/): Tra mục **Data Files Support** để kiểm soát package data, tài nguyên phi mã và sự khác nhau giữa tệp trong nguồn với tệp được phát hành.
- [Git: gitignore](https://git-scm.com/docs/gitignore): Tra cú pháp mẫu bỏ qua, mẫu phủ định và giới hạn của ignore đối với tệp đã được theo dõi.
