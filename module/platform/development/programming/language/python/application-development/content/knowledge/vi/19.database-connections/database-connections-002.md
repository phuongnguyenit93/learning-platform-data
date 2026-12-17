# Thiết lập kết nối và cấu hình thông tin truy cập an toàn

> **Trọng tâm bài học:** Tách hợp đồng cấu hình, nguồn bí mật và vòng đời kết nối để ứng dụng Python phát hiện lỗi trước khi xử lý công việc. **Nguyên tắc cốt lõi:** Cấu hình hợp lệ chưa chứng minh kết nối an toàn; phải xác minh đúng máy chủ, cấp quyền tối thiểu và thu hồi tài nguyên mà không ghi lộ bí mật.

## Mục tiêu học tập

- Thiết kế hợp đồng cấu hình có kiểu dữ liệu, nguồn cung cấp và thứ tự ưu tiên rõ ràng.
- Kiểm tra trường bắt buộc, giới hạn số và chính sách TLS bằng dữ liệu giả, không mở kết nối mạng.
- Phân biệt kết nối, giao dịch và đơn vị công việc để đặt đúng ranh giới commit, rollback và trả tài nguyên.
- Tính ngân sách pool cho nhiều worker, bản sao dịch vụ và tác vụ nền.
- Phân loại lỗi cấu hình, xác thực, chứng chỉ và cạn pool để chọn cách xử lý không làm lộ thông tin truy cập.

Một ứng dụng Python có thể chạy đúng trên máy cá nhân nhưng không khởi động được khi chuyển thành dịch vụ web hoặc tác vụ nền. Nguyên nhân thường không nằm ở câu SQL: ứng dụng nhận sai tên cơ sở dữ liệu, thiếu bí mật truy cập, không xác minh chứng chỉ máy chủ hoặc giữ kết nối quá lâu. Thiết lập kết nối vì vậy phải được xem là một phần của thiết kế ứng dụng, không phải một dòng mã đặt ở đầu chương trình.

Bài học này trình bày cách tách cấu hình khỏi mã, kiểm tra cấu hình trước khi kết nối, quản lý vòng đời kết nối và xử lý lỗi mà không làm lộ thông tin truy cập. Các ví dụ chỉ dùng dữ liệu giả và SQLite trong bộ nhớ. Không có tài khoản thật, máy chủ thật hay yêu cầu mạng nào trong bài.

## 1. Hiểu những gì xảy ra khi mở kết nối

Với cơ sở dữ liệu chạy trên máy chủ, ứng dụng thường đi qua các bước:

1. Nhận cấu hình của môi trường đang chạy.
2. Kiểm tra các trường bắt buộc và giới hạn giá trị.
3. Nạp trình điều khiển phù hợp với hệ quản trị cơ sở dữ liệu.
4. Thiết lập đường truyền, xác minh danh tính máy chủ và xác thực tài khoản ứng dụng.
5. Tạo một phiên làm việc hoặc mượn kết nối từ pool.
6. Thực hiện một đơn vị công việc, kết thúc giao dịch rồi trả tài nguyên.

```mermaid
flowchart TD
    A["Nguồn cấu hình và nguồn bí mật"] --> B["Kiểm tra hợp đồng cấu hình"]
    B --> C{"Cấu hình hợp lệ?"}
    C -->|Không| D["Dừng và báo tên trường lỗi"]
    C -->|Có| E["Adapter của driver hoặc lớp ORM"]
    E --> F["Mở kết nối hoặc mượn từ pool"]
    F --> G["Thực hiện đơn vị công việc"]
    G --> H["Commit hoặc rollback"]
    H --> I["Đóng hoặc trả kết nối"]
```

**Driver** là thư viện giao tiếp với cơ sở dữ liệu. **ORM** là lớp ánh xạ dữ liệu sang đối tượng; ORM vẫn cần driver và cấu hình bảo mật đúng. **Pool** là tập kết nối được quản lý để tái sử dụng, tránh chi phí mở phiên mới cho mỗi truy vấn.

Cần phân biệt ba vòng đời:

- **Kết nối:** tài nguyên giao tiếp với cơ sở dữ liệu.
- **Giao dịch:** nhóm thay đổi cần cùng thành công hoặc cùng được hủy.
- **Request, lệnh CLI hoặc job:** đơn vị công việc của ứng dụng, có thể dùng một hay nhiều giao dịch.

Đóng giao dịch không nhất thiết đóng kết nối. Đóng một đối tượng kết nối do pool cấp có thể chỉ trả nó về pool. Không suy diễn hành vi của driver này sang driver khác.

### SQLite khác kết nối máy chủ ở đâu?

SQLite làm việc với cơ sở dữ liệu nhúng, thường là một tệp hoặc vùng nhớ trong tiến trình. Nó không dùng cặp tên tài khoản và mật khẩu máy chủ theo cách các hệ quản trị như PostgreSQL hay MySQL thường dùng. Khi dùng SQLite dạng tệp, quyền đọc/ghi thư mục, quyền tệp, bản sao lưu và bảo vệ ổ đĩa là những phần quan trọng của kiểm soát truy cập. Đặt một biến tên `DB_PASSWORD` không tự tạo cơ chế bảo vệ tệp SQLite.

## 2. Xác định hợp đồng cấu hình

Trước khi viết hàm kết nối, hãy xác định ứng dụng cần gì và ai cung cấp từng giá trị.

| Nhóm | Ví dụ trường cấu hình | Điều cần kiểm tra |
|---|---|---|
| Đích kết nối | Máy chủ, cổng, tên cơ sở dữ liệu | Đúng môi trường; không nhầm cơ sở dữ liệu thật với môi trường kiểm thử |
| Danh tính | Tài khoản ứng dụng, vai trò truy cập | Chỉ có quyền phục vụ chức năng cần thiết |
| Bí mật | Mật khẩu hoặc thông tin xác thực ngắn hạn | Không rỗng, không nằm trong mã nguồn, không xuất hiện trong log |
| Bảo vệ đường truyền | Yêu cầu TLS, xác minh chứng chỉ và tên máy chủ, nguồn tin cậy | Không chỉ mã hóa mà còn xác minh đúng máy chủ |
| Giới hạn chờ | Thời gian thiết lập kết nối, chờ pool, thực thi truy vấn | Mỗi giới hạn có ý nghĩa riêng; đơn vị rõ ràng |
| Giới hạn tài nguyên | Kích thước pool, số kết nối bổ sung | Tính theo tổng số tiến trình và bản sao ứng dụng |

Đừng gom mọi thứ vào một chuỗi rồi truyền đi khắp chương trình. Một đối tượng cấu hình có kiểu rõ ràng giúp phát hiện lỗi sớm và giảm nguy cơ vô tình ghi bí mật ra màn hình.

### Thứ tự ưu tiên phải rõ ràng

Một quy ước triển khai có thể là:

1. Giá trị không nhạy cảm mặc định trong mã hoặc tệp cấu hình được quản lý phiên bản.
2. Giá trị riêng của từng môi trường do hệ thống triển khai cung cấp.
3. Bí mật lấy từ kho bí mật hoặc cơ chế cấp thông tin xác thực của nền tảng.

Đây là quy ước của ứng dụng, không phải thứ tự mà Python tự áp dụng. Nhóm phát triển phải quyết định cách hợp nhất các nguồn. Không để một tệp cấu hình cục bộ vô tình ghi đè cấu hình sản xuất. Nếu đã chọn một nguồn bí mật bắt buộc mà nguồn đó không khả dụng, báo lỗi rõ ràng thay vì âm thầm dùng tài khoản dự phòng.

## 3. Tách bí mật khỏi mã nguồn và bản phát hành

Một cách triển khai hợp lý là đóng gói cùng một bản ứng dụng rồi cấp cấu hình khác nhau khi chạy ở môi trường phát triển, kiểm thử và sản xuất.

### Trên máy phát triển

Có thể dùng tệp cấu hình riêng hoặc cơ chế nạp biến môi trường để thuận tiện, nhưng cần hiểu giới hạn:

- Python không tự nạp tệp `.env`; việc đó cần cơ chế khởi chạy hoặc thư viện được lựa chọn rõ ràng.
- Tệp `.env` chứa bí mật vẫn là tệp văn bản. Đừng coi định dạng này là mã hóa.
- Không đưa tệp bí mật vào Git, ảnh container, gói phân phối hoặc tệp đính kèm báo lỗi.
- Tệp mẫu chỉ ghi tên trường và giá trị giả. Mỗi nhà phát triển dùng tài khoản và cơ sở dữ liệu phù hợp, không chia sẻ tài khoản quản trị sản xuất.
- Quy tắc bỏ qua của Git không xóa nội dung đã được theo dõi trước đó. Nếu bí mật đã lộ, cần thu hồi hoặc thay mới bí mật, không chỉ xóa một dòng khỏi bản mã hiện tại.

### Trong môi trường triển khai

Ưu tiên cơ chế quản lý bí mật của nền tảng: quyền truy cập theo danh tính dịch vụ, kho bí mật có kiểm soát hoặc thông tin xác thực ngắn hạn khi hệ thống hỗ trợ. Ứng dụng chỉ đọc phần bí mật cần cho nhiệm vụ của nó.

Biến môi trường là một cách **chuyển cấu hình**, không tự bảo đảm bí mật. Chúng có thể bị lộ qua công cụ chẩn đoán, việc in toàn bộ môi trường hoặc quyền truy cập tiến trình. Không ghi toàn bộ môi trường để tìm lỗi cấu hình. Nếu bí mật được cấp dưới dạng tệp, kiểm soát quyền đọc tệp và không sao chép nó vào thư mục kết quả hay bản sao lưu không phù hợp.

Không truyền mật khẩu qua tham số dòng lệnh nếu có lựa chọn an toàn hơn, vì tham số có thể lưu trong lịch sử lệnh hoặc xuất hiện trong thông tin tiến trình. Khi làm việc qua công cụ hỗ trợ, chỉ chia sẻ thông báo lỗi đã loại bỏ dữ liệu nhạy cảm.

### Tài khoản của ứng dụng nên có quyền nào?

Dùng nguyên tắc quyền tối thiểu:

- Dịch vụ chỉ đọc báo cáo không cần quyền sửa dữ liệu hay thay đổi cấu trúc bảng.
- Tài khoản chạy ứng dụng hằng ngày không nên đồng thời là tài khoản quản trị hoặc tài khoản chạy migration.
- Môi trường phát triển, kiểm thử và sản xuất có danh tính tách biệt.
- Khi có nhiều dịch vụ, dùng danh tính riêng giúp thu hồi quyền và xác định nguồn truy cập dễ hơn.

TLS không thay thế các giới hạn quyền này. Một kết nối được mã hóa vẫn có thể sử dụng tài khoản được cấp quá nhiều quyền.

## 4. Sản phẩm mẫu: nạp cấu hình và mô phỏng kết nối

**Kịch bản đầu-cuối:** Một CLI kiểm tra trạng thái kho dữ liệu trước khi nhận công việc. Đầu vào là `MOCK_ENV` bên dưới, gồm địa chỉ `.invalid`, cổng `5432`, thời gian chờ `5` giây và chính sách `verify-server`; đầu ra là mã kết quả và thông báo không chứa bí mật. Trường hợp biên là thiếu `DB_PASSWORD`: CLI phải dừng trước khi tạo tài nguyên giả.

Sản phẩm mẫu gồm hai khối Python trong mục này, ghép theo thứ tự vào cùng một tệp và dùng Python 3.10 trở lên. Khối đầu dùng một `Mapping`, không đọc môi trường thật, không đọc tệp và không mở kết nối mạng. Cách truyền nguồn cấu hình vào hàm giúp kiểm thử riêng phần cấu hình trước khi tích hợp với nền tảng triển khai.

`DB_TLS_POLICY` trong ví dụ là **tên cấu hình do ứng dụng tự định nghĩa**. Giá trị `verify-server` có nghĩa ứng dụng yêu cầu cả mã hóa, xác minh chuỗi chứng chỉ và xác minh tên máy chủ. Nó không phải tham số có thể truyền nguyên xi cho mọi driver.

```python
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RemoteDBSettings:
    host: str
    port: int
    database: str
    username: str
    password: str = field(repr=False)
    connect_timeout_seconds: int
    tls_policy: str


def required(source: Mapping[str, str], name: str) -> str:
    value = source.get(name)
    if value is None or value == "":
        raise ValueError(f"Thiếu cấu hình bắt buộc: {name}")
    return value


def required_text(source: Mapping[str, str], name: str) -> str:
    value = required(source, name).strip()
    if not value:
        raise ValueError(f"Cấu hình không được chỉ có khoảng trắng: {name}")
    return value


def integer_in_range(
    source: Mapping[str, str], name: str, minimum: int, maximum: int
) -> int:
    raw = required_text(source, name)
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"Cấu hình phải là số nguyên: {name}") from None
    if not minimum <= value <= maximum:
        raise ValueError(f"Cấu hình nằm ngoài giới hạn cho phép: {name}")
    return value


def load_settings(source: Mapping[str, str]) -> RemoteDBSettings:
    tls_policy = required_text(source, "DB_TLS_POLICY")
    if tls_policy != "verify-server":
        raise ValueError("DB_TLS_POLICY không đáp ứng chính sách của ứng dụng")

    return RemoteDBSettings(
        host=required_text(source, "DB_HOST"),
        port=integer_in_range(source, "DB_PORT", 1, 65535),
        database=required_text(source, "DB_NAME"),
        username=required_text(source, "DB_USER"),
        password=required(source, "DB_PASSWORD"),
        connect_timeout_seconds=integer_in_range(
            source, "DB_CONNECT_TIMEOUT_SECONDS", 1, 60
        ),
        tls_policy=tls_policy,
    )


MOCK_ENV = {
    "DB_HOST": "database.example.invalid",
    "DB_PORT": "5432",
    "DB_NAME": "training_app",
    "DB_USER": "mock_app_user",
    "DB_PASSWORD": "mock-value-not-a-real-credential",
    "DB_CONNECT_TIMEOUT_SECONDS": "5",
    "DB_TLS_POLICY": "verify-server",
}

settings = load_settings(MOCK_ENV)
print("Đã kiểm tra cấu hình giả; chưa mở kết nối.")
```

Những lựa chọn đáng chú ý:

- Các lỗi cấu hình chỉ nêu **tên trường**, không kèm giá trị vừa nhận.
- Mật khẩu không bị gọi `.strip()`: dấu cách có thể thuộc chính giá trị bí mật. Chính sách xác thực mật khẩu thực tế thuộc về nhà cung cấp danh tính và cơ sở dữ liệu.
- `repr=False` tránh đưa mật khẩu vào biểu diễn mặc định của đối tượng. Nó **không** mã hóa dữ liệu, không ngăn truy cập thuộc tính và không bảo vệ việc chuyển cả đối tượng thành từ điển hoặc JSON.
- Giới hạn 1–60 giây là quy ước minh họa của ứng dụng, không phải giới hạn chung của cơ sở dữ liệu. Chọn giá trị thực dựa trên thời hạn của request, job và hạ tầng.
- Địa chỉ kết thúc bằng `.invalid` và mật khẩu mẫu chỉ là dữ liệu giả. Hàm trên kiểm tra hình dạng cấu hình, không chứng minh máy chủ tồn tại, chứng chỉ hợp lệ hoặc tài khoản đăng nhập được.

Trong ứng dụng thật, lớp khởi động có thể cung cấp `os.environ` hoặc kết quả lấy bí mật cho hàm nạp cấu hình. Không đọc bí mật ở mọi hàm xử lý nghiệp vụ. Hãy nạp một lần cho vòng đời phù hợp, truyền đối tượng cấu hình vào lớp kết nối và có chính sách làm mới rõ ràng khi bí mật hết hạn hoặc được luân chuyển.

Khối thứ hai hoàn tất luồng bằng một adapter **hoàn toàn giả**. Nó không dùng driver mạng, không xác thực tài khoản và không mô phỏng giao thức TLS. `MockConnection` chỉ giữ trạng thái trong bộ nhớ để quan sát việc thu hồi tài nguyên.

```python
from contextlib import closing


class MockConnection:
    def __init__(self, timeout_seconds: int) -> None:
        self.timeout_seconds = timeout_seconds
        self.closed = False

    def read_status(self) -> str:
        if self.closed:
            raise RuntimeError("Tài nguyên giả đã đóng")
        return "ready"

    def close(self) -> None:
        self.closed = True


def open_mock_connection(config: RemoteDBSettings) -> MockConnection:
    return MockConnection(config.connect_timeout_seconds)


def run_mock_cli(source: Mapping[str, str]) -> int:
    try:
        config = load_settings(source)
    except ValueError as error:
        # Chỉ dùng thông báo do bộ nạp đã kiểm soát ở trên tạo ra.
        print(f"Từ chối cấu hình: {error}")
        return 2

    with closing(open_mock_connection(config)) as connection:
        print(f"Tác vụ giả: {connection.read_status()}")
    assert connection.closed
    print("Đã đóng tài nguyên giả.")
    return 0


success_code = run_mock_cli(MOCK_ENV)
assert success_code == 0
missing_secret = dict(MOCK_ENV)
missing_secret.pop("DB_PASSWORD")
rejected_code = run_mock_cli(missing_secret)
assert rejected_code == 2
```

Khi chạy cả hai khối theo thứ tự, đầu ra mong đợi là:

```text
Đã kiểm tra cấu hình giả; chưa mở kết nối.
Tác vụ giả: ready
Đã đóng tài nguyên giả.
Từ chối cấu hình: Thiếu cấu hình bắt buộc: DB_PASSWORD
```

Ba quyết định thiết kế của luồng này:

1. **Nạp trước, cấp tài nguyên sau:** nhánh thiếu bí mật trả mã `2` trước lời gọi adapter, không dùng bí mật dự phòng và không thử lại vô hạn.
2. **Adapter nhận đối tượng đã kiểm tra:** lớp xử lý công việc không đọc trực tiếp nguồn cấu hình. Adapter thật sau này phải ánh xạ riêng chính sách TLS sang tham số driver; adapter giả hiện tại không cung cấp bằng chứng về bảo mật đường truyền.
3. **Thu hồi tài nguyên nằm ngoài nghiệp vụ:** `closing` gọi `close()` khi thoát khối, kể cả nếu `read_status()` phát sinh ngoại lệ. Ngoại lệ nghiệp vụ không bị nuốt; lớp gọi có thể ánh xạ nó sang thông báo đã lọc, thay vì in nguyên văn ngoại lệ driver.

Đây là kiểm chứng hợp đồng và luồng điều khiển bằng fixture trơ, không phải phép thử khả năng đăng nhập hay chứng chỉ của một cơ sở dữ liệu thật. Ví dụ SQLite ở mục 6 bổ sung thao tác dữ liệu cục bộ và giao dịch, không sử dụng bí mật giả này.

## 5. Từ cấu hình hợp lệ đến kết nối được bảo vệ

Khi bổ sung driver thật, nên đặt phần ánh xạ trong một adapter nhỏ, chẳng hạn hàm `open_connection(settings)`. Adapter là nơi duy nhất biết tên tham số của driver, cách cấu hình TLS, thời gian chờ và cách đóng kết nối.

Không có một bộ tham số dùng chung cho mọi hệ quản trị. Với driver được chọn, phải xác định đủ các yêu cầu sau trong tài liệu chính thức của chính driver và dịch vụ cơ sở dữ liệu:

1. Cách yêu cầu mã hóa đường truyền.
2. Cách xác minh chuỗi chứng chỉ bằng nguồn tin cậy phù hợp.
3. Cách xác minh tên máy chủ trong chứng chỉ khớp với đích kết nối.
4. Ý nghĩa và đơn vị của thời gian chờ thiết lập kết nối.
5. Quy tắc giao dịch, đóng kết nối và tái sử dụng kết nối.
6. Cơ chế cung cấp mật khẩu, token hoặc danh tính dịch vụ.

Không xử lý lỗi chứng chỉ bằng cách tắt xác minh. Hãy kiểm tra tên máy chủ đã cấu hình, nguồn chứng chỉ tin cậy, thời hạn chứng chỉ và hướng dẫn của bên vận hành. Việc chỉ bật một cờ có tên gần giống “SSL” chưa đủ để kết luận máy chủ đã được xác minh.

Nếu driver hỗ trợ các tham số kết nối tách biệt, dùng chúng để tránh tự ghép chuỗi chứa bí mật. Nếu bắt buộc dùng DSN hoặc URL, tạo bằng công cụ được thư viện hỗ trợ và mã hóa thành phần theo đúng định dạng. Ký tự đặc biệt trong mật khẩu không được làm thay đổi cấu trúc URL. Không tự nội suy mật khẩu vào URL rồi in URL đó khi có lỗi.

**Kết nối an toàn và truy vấn an toàn là hai việc khác nhau.** Thông tin cấu hình không được ghép vào SQL. Giá trị do người dùng nhập phải đi qua tham số truy vấn của driver. Một kết nối xác thực đúng không làm cho truy vấn ghép chuỗi trở nên an toàn.

## 6. Thực hành vòng đời kết nối với SQLite trong bộ nhớ

Đoạn mã sau dùng thư viện chuẩn, chỉ tạo dữ liệu tạm trong bộ nhớ và không cần cấu hình máy chủ. Nó minh họa việc mở kết nối, kết thúc giao dịch, đóng cursor và đóng kết nối. Chạy riêng đoạn này không sử dụng `settings` của ví dụ trước.

```python
import sqlite3
from contextlib import closing


with closing(
    sqlite3.connect(":memory:", timeout=3.0, isolation_level="DEFERRED")
) as connection:
    with connection:
        connection.execute(
            "CREATE TABLE notes ("
            "id INTEGER PRIMARY KEY, "
            "label TEXT NOT NULL"
            ")"
        )
        connection.execute(
            "INSERT INTO notes (id, label) VALUES (?, ?)",
            (1, "Kiểm tra kết nối trong bộ nhớ"),
        )

    with closing(connection.cursor()) as cursor:
        cursor.execute("SELECT label FROM notes WHERE id = ?", (1,))
        row = cursor.fetchone()

    if row is not None:
        print(row[0])
```

Kết quả mong đợi:

```text
Kiểm tra kết nối trong bộ nhớ
```

Trong ví dụ:

- `closing(...)` bảo đảm gọi `close()` khi rời khối, kể cả khi phát sinh ngoại lệ.
- Với cách quản lý giao dịch đang dùng ở đây, `with connection:` commit giao dịch đang mở nếu khối kết thúc bình thường và rollback khi có lỗi. Context manager của kết nối SQLite **không tự đóng kết nối**; vì vậy vẫn cần khối `closing` bên ngoài.
- `isolation_level="DEFERRED"` thể hiện lựa chọn quản lý giao dịch của ví dụ. Khi dùng một cấu hình autocommit khác hoặc một driver khác, phải đọc lại quy tắc tương ứng; không sao chép máy móc ý nghĩa của `with`.
- Dấu `?` là kiểu placeholder của SQLite. Driver khác có thể dùng kiểu khác. Giá trị `(1,)` là tuple một phần tử, không phải chuỗi SQL được ghép động.
- `timeout=3.0` của SQLite liên quan đến thời gian chờ khi gặp khóa cơ sở dữ liệu, không phải thời gian thiết lập kết nối TCP và cũng không phải giới hạn tổng thời gian cho mọi truy vấn.
- Mỗi kết nối riêng đến `:memory:` thông thường có cơ sở dữ liệu riêng. Không dùng ví dụ này để suy ra rằng nhiều worker web sẽ cùng nhìn thấy một kho dữ liệu bền vững.

Trong ứng dụng SQLite dùng tệp, đường dẫn tương đối có thể trỏ đến vị trí khác khi thư mục chạy thay đổi. Việc mở kết nối còn có thể tạo một tệp mới nếu tệp đích chưa tồn tại. Cần xác định đường dẫn và chính sách tạo cơ sở dữ liệu ngay từ đầu; không để một lỗi đường dẫn trông giống như “cơ sở dữ liệu bị mất bảng”.

## 7. Gắn vòng đời kết nối với loại ứng dụng

### Công cụ dòng lệnh

Một lệnh ngắn có thể nạp cấu hình, mở một kết nối, thực hiện một đơn vị công việc rồi đóng trong `finally` hoặc context manager. Khi có lỗi, trả mã thoát phù hợp và thông báo ngắn. Không in cấu hình đầy đủ chỉ vì chương trình chạy trên máy cá nhân.

Nếu lệnh xử lý một tập dữ liệu lớn, đừng mặc định giữ một giao dịch ghi xuyên suốt cả quá trình. Ranh giới giao dịch phải dựa trên tính nhất quán mong muốn và khả năng xử lý lại, không chỉ dựa trên thời gian tồn tại của tiến trình.

### Dịch vụ web WSGI hoặc ASGI

Pool thường tồn tại trong vòng đời của một tiến trình worker. Một request mượn kết nối khi cần, hoàn tất hoặc hủy giao dịch và trả kết nối ngay sau đơn vị công việc. Không chia sẻ tùy tiện một kết nối hay một phiên ORM giữa các request đồng thời.

Với mô hình nhiều tiến trình, tránh tạo kết nối mạng dùng chung trước khi tách worker nếu thư viện không hỗ trợ cách đó. Khởi tạo và thu hồi tài nguyên theo hướng dẫn của máy chủ ứng dụng và thư viện pool.

Trong ASGI, driver đồng bộ có thể chặn event loop. Chọn driver bất đồng bộ phù hợp hoặc cơ chế chạy thao tác đồng bộ ngoài event loop theo framework. Việc thêm `async def` không tự biến một lệnh cơ sở dữ liệu đồng bộ thành bất đồng bộ. Driver async cũng cần kết thúc giao dịch và trả kết nối khi request lỗi hoặc bị hủy.

### Tác vụ nền

Mỗi job cần ranh giới tài nguyên rõ ràng. Không giữ kết nối qua thời gian chờ dài giữa các job. Nếu job được chạy lại, tính an toàn của việc lặp lại thao tác ghi phải do thiết kế nghiệp vụ bảo đảm, chẳng hạn dùng khóa nghiệp vụ duy nhất; không chỉ dựa vào việc kết nối lại được.

### Tính giới hạn pool trên toàn hệ thống

Giả sử một bản sao ứng dụng có 4 tiến trình worker, mỗi worker có pool tối đa 5 kết nối và không có kết nối bổ sung. Một bản sao có thể dùng đến:

```text
4 worker × 5 kết nối = 20 kết nối
```

Nếu triển khai đồng thời 3 bản sao thì riêng nhóm dịch vụ này có thể dùng đến 60 kết nối. Cần cộng thêm worker nền, migration, phiên quản trị và dư địa cho thời điểm thay phiên triển khai. Nếu pool cho phép mở thêm kết nối khi cao tải, phải cộng cả phần đó. Đây là phép tính ngân sách, không phải khuyến nghị dùng các con số trên cho mọi ứng dụng.

## Lỗi thường gặp và cách sửa

Không phải lỗi nào cũng nên thử lại. Trước hết, xác định lỗi xảy ra ở lớp nào.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thiếu trường hoặc sai kiểu nhưng vẫn mở kết nối | Chưa kiểm tra hợp đồng tại khởi động; lỗi xuất hiện muộn hoặc ứng dụng trỏ nhầm cơ sở dữ liệu | Kiểm tra nguồn và tên trường, từ chối giá trị không hợp lệ trước adapter; không đoán tên cơ sở dữ liệu hay dùng bí mật mặc định |
| Không đến được máy chủ, hết thời gian chờ rồi thử lại vô hạn | Đích kết nối, tuyến mạng hoặc dịch vụ không sẵn sàng; request treo và có thể dồn tải | Kiểm tra qua kênh vận hành được phép; giới hạn số lần thử, thời gian và khoảng nghỉ trong thời hạn của công việc |
| Xác thực thất bại rồi in mật khẩu để chẩn đoán | Sai danh tính, bí mật hết hạn hoặc nhận nhầm phiên bản; log trở thành nơi rò rỉ bí mật | Đối chiếu danh tính và phiên bản bí mật qua kênh có quyền, thay mới theo quy trình; chỉ log nhóm lỗi, không thử tài khoản quản trị thay thế |
| Xác minh chứng chỉ thất bại rồi tắt xác minh | Sai tên máy chủ, nguồn tin cậy hoặc chứng chỉ hết hạn; bỏ kiểm tra sẽ mất bảo đảm đang nói chuyện với đúng máy chủ | Sửa đích, bộ chứng chỉ tin cậy hoặc chứng chỉ theo hướng dẫn vận hành; giữ chính sách xác minh tên máy chủ và chuỗi chứng chỉ |
| Không đủ quyền rồi cấp toàn quyền cho tài khoản ứng dụng | Danh tính chưa khớp chức năng; quyền quá rộng làm tăng phạm vi dữ liệu có thể bị thay đổi | Xác định đúng thao tác và đối tượng dữ liệu cần dùng, cấp đúng quyền tối thiểu; tách danh tính migration khỏi danh tính chạy hằng ngày |
| Chờ pool quá lâu rồi chỉ tăng kích thước pool | Kết nối chưa trả, giao dịch dài hoặc vượt ngân sách toàn hệ thống; tăng pool có thể làm cạn giới hạn máy chủ | Kiểm tra đường lỗi và đường hủy có trả kết nối, rút ngắn giao dịch; tính lại mọi worker, bản sao và phần mở thêm trước khi đổi giới hạn |

Nếu thử lại lỗi tạm thời, cần giới hạn số lần, tổng thời gian và khoảng nghỉ. Việc thử lại phải tôn trọng thời hạn của request hoặc job. Không thử lại lỗi cấu hình hay lỗi xác thực theo một vòng lặp không giới hạn.

Đặc biệt, nếu mất kết nối sau khi gửi thao tác ghi, ứng dụng có thể **chưa biết** giao dịch đã được commit hay chưa. Không tự động gửi lại thao tác chỉ vì chưa nhận phản hồi; cần cơ chế đối chiếu hoặc thiết kế thao tác có thể lặp an toàn.

### Ghi log ở mức đủ dùng

Một bản ghi phù hợp có thể chứa tên sự kiện, loại tác vụ, thời gian chờ, mã tương quan và nhóm lỗi đã được ánh xạ. Tránh ghi:

- Mật khẩu, token và URL hoặc DSN có chứa bí mật.
- Toàn bộ đối tượng cấu hình, biến môi trường hay tham số khởi động.
- Dữ liệu người dùng hoặc tham số SQL không cần thiết cho chẩn đoán.
- Nguyên văn ngoại lệ driver nếu chưa biết nó có kèm chuỗi kết nối hay không.

Thông báo ra ngoài cho người dùng dịch vụ có thể là “Chưa thể truy cập dữ liệu, vui lòng thử lại sau”, kèm mã tham chiếu. Chi tiết kỹ thuật đã được lọc thuộc về kênh vận hành có quyền truy cập phù hợp. Tránh cả hai cực đoan: lộ mọi thứ trong log và nuốt lỗi hoàn toàn khiến không thể điều tra.

## 8. Kiểm thử trước khi đưa vào ứng dụng

Có thể kiểm thử phần lớn hợp đồng cấu hình mà không gọi mạng:

- Cấu hình giả đầy đủ được nạp thành công.
- Thiếu `DB_PASSWORD` báo tên trường, không đưa giá trị khác vào lỗi.
- Cổng không phải số hoặc ngoài khoảng hợp lệ bị từ chối.
- Chính sách TLS không đạt yêu cầu bị từ chối ngay khi nạp cấu hình.
- Biểu diễn mặc định của đối tượng cấu hình không chứa mật khẩu giả.
- Mật khẩu giả có dấu cách đầu hoặc cuối được giữ nguyên.

Ví dụ kiểm tra độc lập sau khi đã định nghĩa mã ở mục 4:

```python
assert settings.host == "database.example.invalid"
assert settings.password not in repr(settings)

missing_password = dict(MOCK_ENV)
missing_password.pop("DB_PASSWORD")
try:
    load_settings(missing_password)
except ValueError as error:
    assert str(error) == "Thiếu cấu hình bắt buộc: DB_PASSWORD"
else:
    raise AssertionError("Cấu hình thiếu mật khẩu phải bị từ chối")

with_spaces = dict(MOCK_ENV)
with_spaces["DB_PASSWORD"] = " mock-only "
assert load_settings(with_spaces).password == " mock-only "
```

Các kiểm tra này chỉ chứng minh hành vi của mã nạp cấu hình. Chúng không kiểm chứng TLS, quyền thực tế hay khả năng kết nối. Những việc đó thuộc kiểm thử tích hợp trong môi trường đã được cấp phép, với danh tính riêng và dữ liệu kiểm thử. Không chuyển bài kiểm thử đơn vị thành một chương trình dò thử tài khoản hoặc địa chỉ cơ sở dữ liệu thật.

Khi kiểm thử lớp kết nối bằng đối tượng giả, hãy kiểm tra cả đường thành công và đường có ngoại lệ: commit hoặc rollback có được gọi đúng lúc, tài nguyên có được trả lại không và log có giữ nguyên quy tắc che bí mật không. Kết nối giả không thể chứng minh driver thật có xác minh chứng chỉ; cần tách rõ bằng chứng ở từng lớp.

## Bài thực hành

Các bài chỉ dùng fixture giả, phép tính và thiết kế trên giấy; không gọi máy chủ, không dùng bí mật thật. Hoàn thành đầu ra của từng bài trước khi mở đáp án.

### Bài 1: Bổ sung ca kiểm thử cấu hình

Dùng `MOCK_ENV` để tạo ba bản sao riêng: thiếu `DB_HOST`, cổng bằng `"0"` và chính sách TLS bằng `"unknown-policy"`. Viết kiểm tra rằng mỗi trường hợp bị từ chối, nhưng thông báo lỗi không chứa mật khẩu giả. Không sửa dữ liệu gốc giữa các ca.

**Đầu ra:** ba ca kiểm thử độc lập, mỗi ca xác nhận có `ValueError`, thông báo nhắc đúng trường lỗi và không chứa giá trị `DB_PASSWORD`.

### Bài 2: Tính ngân sách kết nối

Một hệ thống có 2 bản sao dịch vụ web. Mỗi bản sao chạy 3 worker, mỗi worker có tối đa 4 kết nối, không cho phép mở thêm. Một nhóm tác vụ nền dùng tối đa 5 kết nối cho toàn nhóm. Tính giới hạn lý thuyết của hai nhóm này, chưa tính quản trị và triển khai chồng phiên.

**Đầu ra:** phép tính riêng cho web, tổng web cộng tác vụ nền và một câu nêu vì sao tổng đó chưa đủ để đặt giới hạn máy chủ.

### Bài 3: Giải thích vòng đời tài nguyên

Đọc ví dụ SQLite và giải thích tại sao có cả `with connection:` lẫn `closing(connection)`. Sau đó mô tả cần thay đổi gì khi chuyển sang mượn kết nối từ pool, không viết mã gọi máy chủ thật.

**Đầu ra:** bảng hai hàng phân biệt kết thúc giao dịch với thu hồi kết nối, mô tả đường thành công và đường có ngoại lệ, cùng một lưu ý về hợp đồng trả tài nguyên của pool.

### Bài 4: Thiết kế thứ tự nguồn và hành vi khi thiếu bí mật

Một bản phát hành CLI có các nguồn giả sau:

- Mặc định không nhạy cảm: `DB_PORT="5432"`, `DB_CONNECT_TIMEOUT_SECONDS="5"`, `DB_TLS_POLICY="verify-server"`.
- Cấu hình triển khai: `DB_HOST="database.example.invalid"`, `DB_NAME="training_app"`, `DB_USER="mock_app_user"`, `DB_PORT="6543"`, `DB_CONNECT_TIMEOUT_SECONDS="9"`.
- Nguồn bí mật bắt buộc: `DB_PASSWORD="mock-value-not-a-real-credential"`.
- Một tệp cục bộ còn sót lại có `DB_TLS_POLICY="unknown-policy"`. Chính sách bản phát hành không cho phép nạp tệp cục bộ.

Thiết kế cách hợp nhất khi nguồn bí mật hoạt động và nhánh xử lý khi nguồn đó không khả dụng. Không đọc tệp hay nguồn thật.

**Đầu ra:** bảng cấu hình hiệu lực có che mật khẩu; ba bước xử lý nguồn theo thứ tự; quyết định có gọi adapter hay không cho mỗi nhánh. Không được dùng bí mật mặc định dự phòng hoặc hạ yêu cầu TLS.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lỗi thiếu máy chủ phải xuất hiện ở bước nạp cấu hình; cổng phải nằm trong khoảng 1–65535; chính sách TLS phải khớp hợp đồng của ứng dụng. Có thể kiểm tra bằng các bản sao độc lập như sau, sau khi đã định nghĩa bộ nạp ở mục 4:

```python
cases = []
missing_host = dict(MOCK_ENV)
missing_host.pop("DB_HOST")
cases.append((missing_host, "DB_HOST"))

invalid_port = dict(MOCK_ENV)
invalid_port["DB_PORT"] = "0"
cases.append((invalid_port, "DB_PORT"))

invalid_tls = dict(MOCK_ENV)
invalid_tls["DB_TLS_POLICY"] = "unknown-policy"
cases.append((invalid_tls, "DB_TLS_POLICY"))

for source, field_name in cases:
    try:
        load_settings(source)
    except ValueError as error:
        message = str(error)
        assert field_name in message
        assert MOCK_ENV["DB_PASSWORD"] not in message
    else:
        raise AssertionError(f"Phải từ chối cấu hình sai: {field_name}")

assert MOCK_ENV["DB_PORT"] == "5432"
assert MOCK_ENV["DB_TLS_POLICY"] == "verify-server"
```

Mỗi ca chỉ thay đổi một trường, nên nếu kiểm tra thất bại có thể xác định đúng điều kiện cần sửa. Không ca nào cần driver thật hoặc kết nối mạng.

**Bài 2.** Phần web là `2 × 3 × 4 = 24`; cộng nhóm nền được `24 + 5 = 29` kết nối. Đây chưa phải toàn bộ số kết nối cần dự trù cho máy chủ, vì còn phiên quản trị, migration và các bản sao cùng tồn tại trong lúc triển khai.

**Bài 3.** Hai lớp quản lý giải quyết hai trách nhiệm khác nhau:

| Lớp | Khi thành công | Khi có ngoại lệ |
|---|---|---|
| `with connection:` trong cấu hình SQLite của ví dụ | Commit giao dịch đang mở | Rollback giao dịch đang mở khi ngoại lệ đi ra khỏi khối |
| `closing(connection)` | Gọi `close()` khi rời khối | Vẫn gọi `close()` khi rời khối |

Khối giao dịch quyết định commit hoặc rollback; khối quản lý tài nguyên bảo đảm đóng hoặc trả kết nối. Với pool, phải dùng context manager hoặc API trả tài nguyên theo hợp đồng của pool, thay vì mặc định mọi `close()` đều hủy kết nối vật lý. Không để một lỗi nghiệp vụ khiến request giữ kết nối vô thời hạn.

**Bài 4.** Khi nguồn bí mật hoạt động, bảng cấu hình hiệu lực là:

| Trường | Giá trị hiệu lực | Nguồn |
|---|---|---|
| `DB_HOST` | `database.example.invalid` | Triển khai |
| `DB_NAME` | `training_app` | Triển khai |
| `DB_USER` | `mock_app_user` | Triển khai |
| `DB_PORT` | `6543` | Triển khai ghi đè mặc định |
| `DB_CONNECT_TIMEOUT_SECONDS` | `9` | Triển khai ghi đè mặc định |
| `DB_TLS_POLICY` | `verify-server` | Mặc định được chấp thuận |
| `DB_PASSWORD` | `[đã che]` | Nguồn bí mật bắt buộc |

Ba bước: (1) bắt đầu từ các mặc định không nhạy cảm, (2) ghi đè bằng cấu hình triển khai được cho phép, không nạp tệp cục bộ, (3) lấy bí mật từ nguồn bắt buộc rồi kiểm tra hợp đồng trước khi gọi adapter. Bảng trên chỉ là bản đối chiếu đã chọn trường, không phải chỉ dẫn ghi log toàn bộ đối tượng cấu hình.

Nếu nguồn bí mật không khả dụng, dừng khởi động, trả lỗi đã lọc và **không gọi adapter**. Nếu nguồn có giá trị và toàn bộ cấu hình hợp lệ, có thể gọi adapter đã chọn; trong bài này chỉ dùng adapter giả. Không nạp tệp cục bộ giúp bản phát hành không vô tình hạ chính sách TLS, còn việc không dự phòng bí mật giúp lỗi cấp phát không bị che giấu.

</details>

## Câu hỏi tự kiểm tra

1. Biến môi trường có tự bảo đảm bí mật không? Vì sao không nên ghi toàn bộ môi trường để chẩn đoán?
2. `repr=False` bảo vệ điều gì, và có ngăn `asdict()` hoặc mã khác đọc mật khẩu không?
3. Cấu hình `DB_TLS_POLICY="verify-server"` được bộ nạp chấp nhận có chứng minh máy chủ đã được xác minh chưa?
4. Vì sao không nên gọi `.strip()` lên mọi trường, kể cả mật khẩu?
5. Thời gian chờ kết nối mạng, chờ pool và tham số `timeout` của `sqlite3.connect()` khác nhau thế nào?
6. Điều gì cần cân nhắc nếu mất kết nối sau khi gửi một thao tác ghi nhưng chưa nhận được kết quả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Biến môi trường chỉ là kênh chuyển cấu hình; quyền truy cập tiến trình hoặc công cụ chẩn đoán vẫn có thể làm lộ giá trị. Chỉ ghi các trường chẩn đoán đã chọn và được phép, không in cả môi trường chứa bí mật.
2. Nó loại trường đó khỏi `repr` được dataclass sinh tự động. Thuộc tính vẫn đọc được, và chuyển cả đối tượng bằng `asdict()` vẫn có thể mang theo bí mật; vì vậy không coi đây là mã hóa hay cơ chế lọc log tổng quát.
3. **Chưa.** Bộ nạp chỉ kiểm tra chính sách khai báo của ứng dụng. Adapter thật phải ánh xạ đúng sang driver và việc tích hợp mới có thể chứng minh chuỗi tin cậy, tên máy chủ và danh tính được xử lý đúng; adapter giả không kiểm chứng được chúng.
4. Khoảng trắng có thể là một phần hợp lệ của bí mật. Chuẩn hóa tùy tiện sẽ đổi giá trị được cấp và làm xác thực thất bại; chỉ chuẩn hóa những trường mà hợp đồng cho phép, như tên máy chủ trong ví dụ.
5. Thời gian chờ mạng giới hạn một giai đoạn thiết lập kết nối; thời gian chờ pool giới hạn việc đợi mượn tài nguyên; `timeout` của SQLite liên quan đến chờ khóa. Chúng không thay thế nhau và không mặc nhiên giới hạn tổng thời gian thực thi truy vấn.
6. Kết quả commit có thể chưa xác định đối với ứng dụng dù máy chủ đã hoàn tất. Cần đối chiếu theo mã nghiệp vụ hoặc cơ chế xử lý lặp an toàn trước khi quyết định thử lại; gửi lại mù quáng có thể tạo thay đổi trùng.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê nguồn cho từng trường và kiểm chứng thứ tự ghi đè bằng fixture, không cho tệp cục bộ ghi đè bản phát hành trái chính sách.
- [ ] Từ chối thiếu trường bắt buộc, cổng sai phạm vi và thời gian chờ sai đơn vị trước khi gọi adapter.
- [ ] Giữ nguyên giá trị bí mật theo hợp đồng, không tự cắt khoảng trắng hoặc chèn bí mật dự phòng.
- [ ] Xác nhận không có bí mật trong mã, tệp mẫu, gói phân phối, ảnh container hoặc dữ liệu kiểm thử.
- [ ] Đối chiếu ánh xạ TLS với tài liệu driver: mã hóa, nguồn tin cậy và kiểm tra tên máy chủ đều được yêu cầu, không hạ xác minh khi có lỗi.
- [ ] Tách danh tính chạy ứng dụng khỏi migration và quản trị, chỉ cấp quyền của chức năng cần dùng.
- [ ] Kiểm tra đường thành công, ngoại lệ và hủy công việc đều kết thúc giao dịch rồi đóng hoặc trả kết nối theo hợp đồng thư viện.
- [ ] Tính giới hạn kết nối của mọi worker, bản sao, nhóm nền và phần mở thêm; dành ngân sách cho quản trị và triển khai chồng phiên.
- [ ] Kiểm tra log và thông báo lỗi không chứa mật khẩu giả, DSN chứa bí mật hoặc toàn bộ đối tượng cấu hình.
- [ ] Phân biệt lỗi không thử lại với lỗi tạm thời; giới hạn thử lại và có quyết định riêng cho thao tác ghi chưa biết kết quả commit.
- [ ] Ghi rõ fixture và SQLite trong bộ nhớ không chứng minh TLS, quyền máy chủ hay kết nối thật; tách kế hoạch kiểm thử tích hợp có cấp phép khỏi bài học này.

## Kết luận

Một thiết lập kết nối đáng tin cậy gồm hợp đồng cấu hình rõ ràng, bí mật được cấp đúng nơi, danh tính có quyền tối thiểu, đường truyền được xác minh và tài nguyên được thu hồi đúng vòng đời. Kiểm tra cấu hình trước khi mở kết nối; phân biệt thời gian chờ mạng, chờ pool và thực thi truy vấn; xử lý lỗi mà không ghi lộ bí mật. Những nguyên tắc này giữ nguyên khi ứng dụng Python phát triển từ một lệnh CLI thành dịch vụ WSGI, ASGI hoặc hệ thống tác vụ nền.

## Tài liệu tham khảo

- [Python Standard Library — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu `connect`, thời gian chờ khóa, cơ sở dữ liệu trong bộ nhớ và hành vi context manager khi quản lý giao dịch.
- [Python Standard Library — dataclasses](https://docs.python.org/3/library/dataclasses.html): Tra cứu `field(repr=False)` và `asdict` để phân biệt ẩn trường trong biểu diễn với bảo vệ bí mật thực sự.
- [PostgreSQL — libpq SSL Support](https://www.postgresql.org/docs/current/libpq-ssl.html): Tra cứu sự khác nhau giữa xác minh chuỗi chứng chỉ và xác minh cả tên máy chủ; chỉ áp dụng đúng cho client dùng libpq, không suy rộng thành tên tham số chung cho mọi driver.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): Tra cứu vòng đời bí mật, quyền truy cập tối thiểu, cấp phát và luân chuyển thông tin xác thực trong triển khai ứng dụng.
