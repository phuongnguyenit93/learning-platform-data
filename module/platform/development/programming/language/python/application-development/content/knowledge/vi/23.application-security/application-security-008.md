# Giữ bí mật cấu hình và loại bỏ thông tin nhạy cảm khỏi lỗi, log

> **Trọng tâm bài học:** Thiết kế đường đi của bí mật cấu hình, quyền sử dụng và các ranh giới lỗi, log trong ứng dụng Python. **Nguyên tắc cốt lõi:** Chỉ thành phần cần dùng mới nhận bí mật, còn phản hồi và log chỉ xuất những trường đã duyệt; che chuỗi sau khi đã thu thập thừa không thay thế được việc giảm dữ liệu ngay từ thiết kế.

## Mục tiêu học tập

- Phân loại cấu hình, bí mật, dữ liệu hạn chế và định danh quan sát để xác định nơi được phép nhận từng nhóm.
- Thiết kế luồng cấp, kiểm tra, xoay vòng và thu hồi bí mật theo quyền tối thiểu mà không đưa giá trị vào kênh chẩn đoán.
- Áp dụng schema log cho phép và mã lỗi công khai ổn định thay cho việc tuần tự hóa cấu hình hoặc ngoại lệ.
- Kiểm chứng luồng thành công, từ chối quyền và lỗi phụ thuộc bằng fixture tổng hợp cùng đích log trong bộ nhớ.
- Rà soát các đường xuất dữ liệu của CLI, WSGI/ASGI và tác vụ nền mà không truy cập dữ liệu hay bí mật thật.

Một ứng dụng Python thường cần mật khẩu cơ sở dữ liệu, thông tin xác thực của dịch vụ ngoài và các khóa phục vụ ký hoặc mã hóa. Ứng dụng phải sử dụng những giá trị này để làm việc, nhưng người gọi API, người dùng CLI và hệ thống thu thập log không mặc nhiên có quyền đọc chúng. Thiết kế tốt không chỉ giấu mật khẩu khi in cấu hình. Nó còn giới hạn nơi được nhận bí mật, quyền của danh tính sử dụng bí mật và những dữ kiện được phép đi qua ranh giới lỗi.

Bài này thuộc phần bảo mật ứng dụng Python, áp dụng cho cả công cụ dòng lệnh, dịch vụ WSGI/ASGI và tác vụ nền. Mục tiêu là xây dựng một đường đi có kiểm soát từ nguồn cấu hình đến thành phần cần dùng, đồng thời tạo phản hồi lỗi và log đủ hữu ích mà không mang theo dữ liệu nhạy cảm. Các ví dụ chỉ dùng giá trị giả trong bộ nhớ, không đọc biến môi trường, không lấy bí mật thật và không kết nối dịch vụ nào.

## 1. Xác định điều gì được phép đi qua từng ranh giới

### Bí mật không đồng nghĩa với toàn bộ cấu hình

Phân loại trước khi viết bộ nạp cấu hình hoặc formatter cho log:

| Nhóm | Ví dụ | Cách xử lý mặc định |
| --- | --- | --- |
| Cấu hình vận hành không nhạy cảm | Tên chế độ chạy, giới hạn số tác vụ | Có thể ghi nếu thuộc danh sách trường đã duyệt |
| Bí mật xác thực | Mật khẩu, khóa API, token truy cập | Chỉ chuyển đến thành phần cần dùng; không đưa vào log hoặc phản hồi |
| Dữ liệu cá nhân hoặc nghiệp vụ hạn chế | Địa chỉ liên hệ, nội dung biểu mẫu, dữ liệu khách hàng | Giảm thu thập; không ghi nguyên văn chỉ vì nó không phải mật khẩu |
| Dữ liệu dẫn xuất vẫn nhạy cảm | URL có thông tin đăng nhập, header xác thực, đối tượng lỗi chứa yêu cầu gốc | Xử lý theo dữ liệu gốc, không xem là an toàn chỉ vì đã ghép thành chuỗi khác |
| Định danh quan sát nội bộ | Mã yêu cầu ngẫu nhiên do ứng dụng tạo | Có thể đưa vào log và phản hồi theo chính sách lưu giữ |

Tên biến không đủ để xác định mức nhạy cảm. Một trường tên `details`, `context` hoặc `url` có thể chứa cả thông tin xác thực. Ngược lại, ghi `password_configured: true` có thể đủ để chẩn đoán việc thiếu cấu hình mà không cần biết giá trị mật khẩu.

Mã yêu cầu nội bộ không phải quyền truy cập. Nó chỉ dùng để đối chiếu sự kiện. Không lấy token của người dùng làm mã yêu cầu, không cắt vài ký tự của bí mật để làm mã theo dõi và không băm bí mật chỉ để đưa nó vào log. Các biến thể đó tạo thêm dữ liệu cần bảo vệ mà thường không giải quyết nhu cầu vận hành.

### Ba ranh giới cần thiết kế riêng

```mermaid
flowchart TD
    A["Nguồn cấu hình đã được cấp quyền"] --> B["Bộ nạp và kiểm tra cấu hình"]
    B --> C["Thành phần tích hợp có quyền tối thiểu"]
    C --> D["Logic ứng dụng chỉ nhận giao diện hẹp"]
    D --> E["Ranh giới chuyển lỗi thành mã an toàn"]
    E --> F["Phản hồi công khai: mã lỗi và mã yêu cầu"]
    E --> G["Sự kiện chỉ gồm trường theo schema"]
    G --> H["Đích log có quyền đọc và lưu giữ giới hạn"]
```

Có hai nguyên tắc khác nhau trong sơ đồ:

- **Giảm tiếp xúc:** thành phần không cần bí mật thì không nhận bí mật, kể cả dưới dạng đối tượng cấu hình tổng hợp.
- **Giảm dữ liệu xuất ra:** điểm xử lý lỗi và bộ ghi log chỉ xuất một tập trường đã duyệt, không tự tuần tự hóa mọi thứ mà chúng nhận được.

Việc một hệ thống log chỉ dành cho nhân viên không khiến nó trở thành nơi lưu bí mật hợp lệ. Log thường được sao chép, lập chỉ mục, lưu lâu hơn ứng dụng và cấp quyền cho nhiều vai trò hơn kho bí mật.

## 2. Quản lý cấu hình theo vòng đời thay vì chỉ che một lần

### Phân phối bí mật đến đúng thành phần

Trong triển khai thực, nguồn bí mật có thể là một dịch vụ quản lý bí mật hoặc cơ chế cấp bí mật của nền tảng chạy ứng dụng. Lựa chọn cụ thể phụ thuộc hạ tầng, nhưng cần làm rõ các điểm sau:

1. Danh tính nào được phép đọc từng bí mật?
2. Ứng dụng nhận giá trị khi khởi động hay khi cần sử dụng?
3. Khi phiên bản bí mật thay đổi, tiến trình và các kết nối đang mở nhận giá trị mới thế nào?
4. Ai được thu hồi quyền và xác nhận việc thu hồi đã có hiệu lực?
5. Dữ liệu nào được ghi nhận để kiểm toán mà không lưu chính giá trị bí mật?

Không mặc định cấp cho ứng dụng quyền liệt kê hoặc đọc mọi bí mật trong một dự án. Một dịch vụ chỉ cần mật khẩu dành cho tài khoản đọc báo cáo không nên có quyền đọc bí mật của bộ phận thanh toán hay quyền quản trị cơ sở dữ liệu. Tách biệt các môi trường phát triển, kiểm thử và vận hành; việc một giá trị dùng được ở cả ba nơi là một rủi ro, không phải tiện ích cần giữ lại.

Biến môi trường là một kênh truyền cấu hình, không phải tự thân là kho bí mật có kiểm soát truy cập, xoay vòng và kiểm toán đầy đủ. Tệp `.env` cũng không tự trở nên an toàn vì có dấu chấm đầu tên. Nếu sử dụng tệp cấu hình cục bộ, phải quản lý quyền đọc, bản sao, đồng bộ và việc đưa vào kho mã. Tệp mẫu chỉ nên chứa tên biến và giá trị giả. Quy tắc bỏ qua tệp trong hệ thống quản lý phiên bản không xóa được dữ liệu đã từng được ghi vào lịch sử.

Không truyền bí mật qua đối số dòng lệnh nếu môi trường có thể lưu hoặc hiển thị đối số đó. Không đưa bí mật vào URL, nhãn giám sát, tên tác vụ hay khóa bộ nhớ đệm. Chúng là những đường xuất dữ liệu khác, dù không mang tên “log”.

### Kiểm tra lúc khởi động và không hạ xuống chế độ thiếu an toàn

Bộ nạp cấu hình nên:

- Phân biệt cấu hình bắt buộc và tùy chọn.
- Kiểm tra kiểu, sự hiện diện và những miền giá trị có thể xác định an toàn.
- Báo lỗi bằng mã ổn định, không nhắc lại đầu vào bị từ chối.
- Dừng khởi động khi thiếu bí mật bắt buộc, thay vì dùng mật khẩu mẫu hoặc bỏ qua xác thực.
- Không ghi toàn bộ mapping cấu hình để giải thích vì sao kiểm tra thất bại.

Việc “không có giá trị mặc định cho mật khẩu” quan trọng hơn việc đặt một mặc định có vẻ khó đoán. Nếu thiếu cấu hình bắt buộc, ứng dụng chưa sẵn sàng nhận công việc. Một endpoint kiểm tra tình trạng sẵn sàng có thể phản ánh điều đó nhưng không được trả về danh sách giá trị bí mật đang thiếu hay nội dung cấu hình đã nạp.

### Xoay vòng và thu hồi

Xoay vòng không chỉ là thay chuỗi trong kho bí mật. Cần có kế hoạch cấp phiên bản mới, chuyển thành phần sử dụng sang phiên bản đó, làm mới các kết nối hoặc tiến trình liên quan, kiểm tra hoạt động bằng kết quả không nhạy cảm và thu hồi phiên bản cũ. Một số hệ thống cho phép hai thông tin xác thực cùng tồn tại trong thời gian chuyển đổi; không giả định mọi hệ thống đều có khả năng này.

Nếu giá trị thật đã xuất hiện ở nơi không phù hợp, xóa một dòng log hoặc một tệp chưa đủ. Xử lý theo quy trình sự cố: hạn chế tiếp cận bản sao, thu hồi hoặc xoay vòng giá trị bị lộ, xác định phạm vi qua dữ liệu kiểm toán đã được cấp quyền và khắc phục đường xuất dữ liệu. Không sao chép giá trị đó sang phiếu công việc, ảnh chụp màn hình hoặc cuộc trao đổi hỗ trợ để mô tả sự cố.

## 3. Quyền tối thiểu phải đi cùng với bí mật tối thiểu

Giữ kín một tài khoản quản trị dùng khắp ứng dụng vẫn để lại phạm vi hậu quả quá lớn. Quyền tối thiểu cần xuất hiện ở nhiều lớp:

| Lớp | Quyết định phòng vệ |
| --- | --- |
| Danh tính tiến trình | Chỉ cấp quyền đọc những cấu hình cần cho đúng dịch vụ và môi trường |
| Tài khoản cơ sở dữ liệu | Chỉ cấp thao tác trên tập dữ liệu mà chức năng thực sự cần |
| Vai trò triển khai | Tách quyền phát hành, quyền quản lý bí mật và quyền sử dụng bí mật nếu hạ tầng hỗ trợ |
| Logic ứng dụng | Kiểm tra quyền phía máy chủ trước khi gọi thành phần đọc hoặc ghi dữ liệu |
| Phụ thuộc trong mã | Truyền một giao diện hẹp thay vì đối tượng chứa mọi bí mật |
| Hệ thống log | Tách quyền gửi sự kiện, quyền xem sự kiện và quyền thay đổi thời gian lưu giữ |

Ví dụ, bộ xử lý yêu cầu báo cáo có thể chỉ nhận một hàm `fetch_total()` đã được khởi tạo đúng quyền ở lớp tích hợp. Nó không cần giữ toàn bộ cấu hình cơ sở dữ liệu. Cách truyền phụ thuộc này không thay thế quyền của cơ sở dữ liệu, nhưng làm giảm cơ hội để logic không liên quan vô tình ghi hoặc trả lại mật khẩu.

Quyền của người gọi phải lấy từ ngữ cảnh đã được máy chủ xác thực và phân quyền. Một chuỗi `report:read` do người dùng tự gửi trong JSON không tạo ra quyền đọc báo cáo. Trong bài, tập quyền là fixture được truyền trực tiếp để minh họa chỗ đặt kiểm tra; không có cơ chế xác thực mạng được triển khai.

## 4. Thiết kế lỗi và log thành hợp đồng có dữ liệu tối thiểu

### Phản hồi công khai khác với lỗi nội bộ

Một lỗi của thư viện kết nối có thể chứa tham số kết nối. Một lỗi phân tích dữ liệu có thể chứa chính dữ liệu đầu vào. Vì vậy, không chuyển `str(exc)`, `repr(exc)`, `exc.args` hoặc đối tượng lỗi sang người dùng chỉ vì đó là loại lỗi quen thuộc.

Phản hồi công khai nên có mã ổn định, thông điệp ngắn có ích và mã yêu cầu do ứng dụng tạo. Ví dụ:

```json
{
  "error": "DEPENDENCY_UNAVAILABLE",
  "message": "Dịch vụ tạm thời chưa sẵn sàng.",
  "request_id": "req_00000000000000000000000000000000"
}
```

Mã yêu cầu toàn số không ở đây chỉ là dữ liệu minh họa. Trong ví dụ mã, ứng dụng tạo mã ngẫu nhiên mới cho mỗi lần xử lý.

Không cần thông báo tên máy chủ, chuỗi kết nối, câu lệnh cơ sở dữ liệu hoặc đường dẫn nội bộ để người dùng biết nên thử lại sau. Với CLI, cùng một nguyên tắc áp dụng cho nội dung xuất ra và mã thoát. Với tác vụ nền, áp dụng cho trạng thái công việc, nội dung thử lại và hàng đợi lưu công việc thất bại. Không tuần tự hóa đối tượng ngoại lệ vào thông báo hàng đợi.

Chỉ bắt ngoại lệ rộng ở ranh giới có trách nhiệm chuyển lỗi không dự kiến thành kết quả an toàn. Các lớp bên trong nên dùng loại lỗi miền rõ ràng khi có thể. Không bắt lỗi rồi giả vờ thành công, không tự tiếp tục một giao dịch đang ở trạng thái không xác định. Cơ chế đóng tài nguyên và hoàn tác giao dịch vẫn phải do lớp sở hữu tài nguyên thực hiện.

### Ưu tiên danh sách cho phép thay vì che theo tên khóa

Che các khóa `password` và `token` là một lớp bổ sung có ích, nhưng không đủ: dữ liệu có thể nằm trong thông điệp tự do, chuỗi URL, cấu trúc lồng nhau hoặc một khóa tên khác. Một bộ lọc theo biểu thức chính quy cũng không thể nhận biết mọi giá trị nhạy cảm.

Với sự kiện vận hành thường gặp, cách chắc chắn hơn là xác định schema nhỏ:

```text
request_id: định danh nội bộ được tạo cho lần xử lý
event: một trong các tên sự kiện đã định nghĩa
error_code: mã lỗi tương ứng đã định nghĩa
```

Không có trường `message` tự do, `payload`, `headers`, `settings` hoặc `exception`. Người phát triển muốn thêm dữ kiện phải quyết định rõ kiểu, nguồn gốc, mức nhạy cảm và thời gian lưu giữ của trường mới. Chẳng hạn, số lượng bản ghi có thể chấp nhận được trong một tình huống nhưng vẫn là dữ liệu kinh doanh hạn chế trong tình huống khác.

Log có cấu trúc giúp tránh ghép chuỗi tùy ý, nhưng không tự loại bỏ bí mật. Một đối tượng JSON chứa token vẫn làm lộ token. Mã hóa JSON còn giúp biểu diễn ký tự xuống dòng dưới dạng dữ liệu trong bản ghi; điều đó không thay thế việc loại bỏ nội dung không được phép ghi.

### Các đường xuất dữ liệu dễ bị bỏ sót

- `logger.exception()` và `exc_info=True` có thể đưa thông điệp ngoại lệ cùng traceback vào log với formatter thông thường.
- `stack_info=True`, công cụ debug hoặc công cụ thu thập biến cục bộ có thể bổ sung dữ liệu ngoài thông điệp chính.
- `dataclass` có thể tự tạo `repr` chứa mọi trường nếu không cấu hình riêng.
- Middleware, máy chủ WSGI/ASGI, thư viện HTTP, tracing và công cụ báo lỗi có thể có handler hoặc chính sách ghi riêng.
- Access log có thể lưu URL và query string. Không thiết kế API đặt bí mật vào những vị trí này.
- Log CLI, thông báo CI, kết quả kiểm thử và artifact phát hành cũng có thể là nơi xuất dữ liệu.

Một formatter an toàn cho logger của ứng dụng không sửa được các logger khác. Cần thống nhất chính sách ở lớp tích hợp, giới hạn nội dung theo từng nguồn và kiểm tra cấu hình vận hành. Không bật trang debug hoặc trả traceback cho người dùng trên môi trường vận hành. Khi cần chẩn đoán sâu, dùng kênh hạn chế quyền và thu thập tối thiểu theo quy trình đã duyệt; không bật ghi toàn bộ dữ liệu thật để “xem cho nhanh”.

## 5. Sản phẩm mẫu: ứng dụng báo cáo với ranh giới an toàn

Kịch bản đầu-cuối là một bộ xử lý báo cáo giả định trong tiến trình: cấu hình được kiểm tra, quyền đọc được xác nhận, phụ thuộc giả trả tổng số rồi bộ xử lý tạo phản hồi và một sự kiện log. Không có máy chủ, cơ sở dữ liệu hay endpoint thật trong sản phẩm mẫu này. Dùng Python 3.10 trở lên với hai tệp học tập `safe_boundary.py` và `test_safe_boundary.py` ở cùng thư mục.

| Đầu vào tổng hợp | Giá trị dùng trong kịch bản | Đầu ra cần đạt |
| --- | --- | --- |
| Mapping cấu hình | `APP_MODE="test"`, `DB_PASSWORD=MARKER` với `MARKER` được định nghĩa trong bộ kiểm thử ở mục 6 | Nhận `Settings`; biểu diễn `repr` không chứa marker |
| Ngữ cảnh quyền đã tin cậy trong fixture | `frozenset({"report:read"})` | Cho phép gọi hàm đọc giả đúng một lần trong lần xử lý thành công |
| Phụ thuộc chỉ chạy trong bộ nhớ | `lambda: 7` | Trả trạng thái 200, `total=7`, mã yêu cầu mới và sự kiện `REQUEST_OK` tương ứng |
| Nhánh ngoại lệ độc lập | Hàm giả phát sinh `DependencyUnavailable(MARKER)` | Trả 503 và mã `DEPENDENCY_UNAVAILABLE`; cả phản hồi lẫn log đều không có marker hay traceback |

Sản phẩm gồm bộ xử lý dưới đây và bộ kiểm thử hoàn chỉnh ở mục 6. Cấu hình được kiểm thử riêng với bộ xử lý để thể hiện nguyên tắc nghiệp vụ không nhận đối tượng chứa bí mật; không tạo kết nối giả mang mật khẩu chỉ để ghép thêm một bước. Các kết quả trong bảng là tiêu chí kỳ vọng để tự kiểm, không phải kết quả từ hệ thống đang vận hành.

Ví dụ sau chỉ dùng thư viện chuẩn. Bộ nạp nhận mapping do bên gọi cung cấp, không truy cập biến môi trường hay tệp. Hàm đọc dữ liệu là một phụ thuộc trong tiến trình, không mở kết nối. Mật khẩu mẫu trong phần kiểm thử là chuỗi đánh dấu tổng hợp, không dùng được để xác thực.

Có thể đặt phần mã này vào `safe_boundary.py` khi thực hành trong dự án học tập riêng:

```python
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import json
import logging
import re
from typing import TextIO
from uuid import uuid4


class ConfigError(ValueError):
    def __init__(self) -> None:
        super().__init__("CONFIG_INVALID")


@dataclass(frozen=True)
class Settings:
    mode: str
    db_password: str = field(repr=False)


def load_settings(values: Mapping[str, str]) -> Settings:
    # values được truyền vào; không đọc cấu hình của máy đang chạy.
    mode = values.get("APP_MODE", "production")
    password = values.get("DB_PASSWORD")
    if type(mode) is not str or mode not in {"production", "test"}:
        raise ConfigError()
    if type(password) is not str or not password:
        raise ConfigError()
    return Settings(mode=mode, db_password=password)


# Mỗi sự kiện chỉ được đi kèm đúng một mã lỗi đã duyệt.
EVENT_CODES = {
    "REQUEST_OK": "NONE",
    "REQUEST_REJECTED": "ACCESS_DENIED",
    "DEPENDENCY_FAILED": "DEPENDENCY_UNAVAILABLE",
    "REQUEST_FAILED": "INTERNAL_ERROR",
}
AUDIT_KEYS = {"request_id", "event", "error_code"}
TRACE_PATTERN = re.compile(r"req_[0-9a-f]{32}")
REJECTED_RECORD = {
    "event": "AUDIT_RECORD_REJECTED",
    "error_code": "AUDIT_SCHEMA_INVALID",
}


class SafeJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = getattr(record, "safe_fields", None)
        valid = type(fields) is dict
        if valid:
            valid = (
                all(type(key) is str for key in fields)
                and set(fields) == AUDIT_KEYS
                and all(type(value) is str for value in fields.values())
            )
        if valid:
            valid = (
                fields["event"] in EVENT_CODES
                and fields["error_code"] == EVENT_CODES[fields["event"]]
                and TRACE_PATTERN.fullmatch(fields["request_id"]) is not None
            )
        # Không gọi getMessage(), không dùng record.msg, exc_info,
        # stack_info hoặc tuần tự hóa toàn bộ record.__dict__.
        output = fields if valid else REJECTED_RECORD
        return json.dumps(output, ensure_ascii=False, sort_keys=True)


def build_audit(stream: TextIO) -> logging.Logger:
    # Logger riêng để fixture không làm thay đổi cấu hình logger toàn cục.
    logger = logging.Logger("safe_audit", level=logging.INFO)
    logger.propagate = False
    handler = logging.StreamHandler(stream)
    handler.setFormatter(SafeJsonFormatter())
    logger.addHandler(handler)
    return logger


def write_event(
    audit: logging.Logger,
    event: str,
    request_id: str,
) -> None:
    # event chỉ đến từ hằng số trong mã ứng dụng.
    audit.info(
        "audit",
        extra={
            "safe_fields": {
                "request_id": request_id,
                "event": event,
                "error_code": EVENT_CODES[event],
            }
        },
    )


class DependencyUnavailable(RuntimeError):
    pass


def public_error(
    code: str,
    message: str,
    request_id: str,
) -> dict[str, str]:
    return {
        "error": code,
        "message": message,
        "request_id": request_id,
    }


def handle_report(
    fetch_total: Callable[[], int],
    audit: logging.Logger,
    granted_scopes: frozenset[str],
) -> tuple[int, dict[str, object]]:
    request_id = f"req_{uuid4().hex}"
    if "report:read" not in granted_scopes:
        write_event(audit, "REQUEST_REJECTED", request_id)
        return 403, public_error(
            "ACCESS_DENIED", "Bạn không có quyền thực hiện thao tác.", request_id
        )

    try:
        total = fetch_total()
        if type(total) is not int or total < 0:
            raise ValueError("RESULT_CONTRACT_INVALID")
    except DependencyUnavailable:
        write_event(audit, "DEPENDENCY_FAILED", request_id)
        return 503, public_error(
            "DEPENDENCY_UNAVAILABLE",
            "Dịch vụ tạm thời chưa sẵn sàng.",
            request_id,
        )
    except Exception:
        # Ranh giới ngoài cùng: không xuất đối tượng ngoại lệ.
        write_event(audit, "REQUEST_FAILED", request_id)
        return 500, public_error(
            "INTERNAL_ERROR", "Không thể hoàn tất yêu cầu.", request_id
        )

    write_event(audit, "REQUEST_OK", request_id)
    return 200, {"total": total, "request_id": request_id}
```

### Phân tích thiết kế: những quyết định quan trọng trong ví dụ

`ConfigError` luôn có nội dung `CONFIG_INVALID`. Nếu chế độ chạy không hợp lệ, bộ nạp không ghép giá trị bị từ chối vào thông điệp. Khi tích hợp điểm khởi động, có thể báo mã này rồi dừng khởi động; không in mapping đầu vào để giải thích thêm. Trong ví dụ, kiểm tra mật khẩu chỉ xác nhận đó là chuỗi không rỗng. Nó không chứng minh mật khẩu đúng, không đo độ mạnh và không thay thế chính sách của hệ thống cấp bí mật.

`field(repr=False)` giảm khả năng lộ mật khẩu khi vô tình xem biểu diễn của `Settings`. Nó **không** mã hóa mật khẩu và không che được thuộc tính `settings.db_password`. Việc chuyển đối tượng sang dictionary bằng một hàm tuần tự hóa tổng quát vẫn có thể lấy trường đó. Không dùng toàn bộ đối tượng cấu hình làm dữ liệu log, kể cả khi `repr` đã được làm sạch.

`handle_report` không nhận `Settings`. Chỉ thành phần tích hợp cần thông tin kết nối mới nên nhận bí mật tương ứng. Việc kiểm tra `report:read` diễn ra trước khi gọi phụ thuộc. Trong triển khai thật, tập quyền đến từ lớp xác thực và phân quyền đáng tin cậy, không lấy trực tiếp từ dữ liệu yêu cầu.

`SafeJsonFormatter` kiểm tra chính xác tập khóa, kiểu chuỗi và quan hệ sự kiện với mã lỗi. Khi bản ghi không đúng schema, nó xuất một sự kiện từ chối cố định thay vì tuần tự hóa bản ghi gốc. Nó cũng không thêm traceback mặc dù một `LogRecord` có thể mang `exc_info`. Đây là hợp đồng của formatter riêng này, không phải hành vi mặc định của `logging`.

Biểu thức kiểm tra mã yêu cầu chỉ kiểm tra định dạng, không nhận biết dữ liệu bí mật. Bảo đảm quan trọng là mã được tạo bên trong `handle_report`, không nhận từ người gọi. Không thay phần tạo mã bằng một header tùy ý rồi trông chờ biểu thức chính quy xác định header đó có nhạy cảm hay không.

Ví dụ cố ý không đưa nội dung ngoại lệ, tên lớp ngoại lệ hoặc thông điệp của thư viện vào log. Mã lỗi và mã yêu cầu đủ để phân nhóm các tình huống minh họa. Khi cần thêm dữ kiện vận hành, phải thiết kế trường có miền giá trị giới hạn, không mở lại một trường văn bản tự do.

### Giới hạn của ví dụ

- Quyền ở cơ sở dữ liệu, nguồn bí mật, máy chủ web và hệ thống thu thập log nằm ngoài mô hình trong tiến trình này.
- `frozen=True` không biến đối tượng Python thành vùng nhớ bảo mật. Không hứa xóa sạch bí mật khỏi bộ nhớ chỉ bằng cách xóa một biến Python.
- Bản ghi bị từ chối không có mã yêu cầu vì trường đó chưa được coi là hợp lệ. Trong vận hành, cần theo dõi sự kiện từ chối để phát hiện chỗ gọi sai, không âm thầm xem là thành công.
- Lỗi ghi log, đầy bộ đệm hoặc mất đường gửi log cần chính sách vận hành riêng. Với nhật ký bắt buộc cho giao dịch nhạy cảm, phải xác định rõ có được tiếp tục khi không ghi được hay không. Không thay đổi chính sách đó bằng một `except: pass` tùy tiện.
- Tránh đưa thông tin nhạy cảm vào luồng thành công cũng quan trọng như luồng lỗi. Bộ xử lý ở đây chỉ trả tổng số giả lập; một API thật vẫn phải kiểm soát trường dữ liệu được trả về theo quyền.

## 6. Kiểm thử bằng fixture tổng hợp trong tiến trình

Kiểm thử cần chứng minh cả điều được phép xuất và điều không được phép xuất. Chỉ khẳng định “không thấy mật khẩu” là chưa đủ nếu log không hoạt động hoặc lỗi bị nuốt. Các kiểm thử dưới đây còn xác nhận mã HTTP, mã lỗi, việc từ chối gọi phụ thuộc và khả năng đối chiếu mã yêu cầu.

Tất cả dữ liệu đều do bài tạo ra. `StringIO` đóng vai trò đích log trong bộ nhớ; không dùng log của hệ thống thật và không đọc cấu hình của máy. Có thể đặt phần này vào `test_safe_boundary.py` trong dự án học tập riêng:

```python
from io import StringIO
import json
import unittest

from safe_boundary import (
    ConfigError,
    DependencyUnavailable,
    build_audit,
    handle_report,
    load_settings,
)


MARKER = "SYNTHETIC_SECRET_MARKER_NOT_A_CREDENTIAL_008"
READ_SCOPE = frozenset({"report:read"})


class BoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.stream = StringIO()
        self.audit = build_audit(self.stream)

    def records(self) -> list[dict[str, str]]:
        return [
            json.loads(line)
            for line in self.stream.getvalue().splitlines()
        ]

    def assert_no_marker(self, body: object) -> None:
        visible = json.dumps(body, ensure_ascii=False) + self.stream.getvalue()
        self.assertNotIn(MARKER, visible)
        self.assertNotIn("Traceback", visible)

    def test_config_uses_only_fixture_and_hides_secret_in_repr(self) -> None:
        settings = load_settings({"APP_MODE": "test", "DB_PASSWORD": MARKER})
        self.assertEqual(settings.mode, "test")
        self.assertEqual(settings.db_password, MARKER)
        self.assertNotIn(MARKER, repr(settings))

    def test_invalid_config_does_not_echo_input(self) -> None:
        with self.assertRaises(ConfigError) as caught:
            load_settings({"APP_MODE": MARKER, "DB_PASSWORD": MARKER})
        self.assertEqual(str(caught.exception), "CONFIG_INVALID")
        self.assertNotIn(MARKER, repr(caught.exception))
        with self.assertRaises(ConfigError):
            load_settings({"APP_MODE": "test"})

    def test_success_has_correlated_safe_event(self) -> None:
        status, body = handle_report(lambda: 7, self.audit, READ_SCOPE)
        self.assertEqual(status, 200)
        self.assertEqual(body["total"], 7)
        records = self.records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "REQUEST_OK")
        self.assertEqual(records[0]["error_code"], "NONE")
        self.assertEqual(records[0]["request_id"], body["request_id"])
        self.assert_no_marker(body)

    def test_denied_permission_never_calls_dependency(self) -> None:
        calls = []

        def fake_reader() -> int:
            calls.append("called")
            return 7

        status, body = handle_report(fake_reader, self.audit, frozenset())
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "ACCESS_DENIED")
        self.assertEqual(calls, [])
        self.assertEqual(self.records()[0]["event"], "REQUEST_REJECTED")
        self.assert_no_marker(body)

    def test_exceptions_do_not_cross_boundary(self) -> None:
        cases = [
            (DependencyUnavailable(MARKER), 503, "DEPENDENCY_UNAVAILABLE"),
            (RuntimeError(MARKER), 500, "INTERNAL_ERROR"),
        ]
        for failure, expected_status, expected_code in cases:
            with self.subTest(code=expected_code):
                self.stream.seek(0)
                self.stream.truncate(0)

                def fake_reader() -> int:
                    raise failure

                status, body = handle_report(fake_reader, self.audit, READ_SCOPE)
                self.assertEqual(status, expected_status)
                self.assertEqual(body["error"], expected_code)
                records = self.records()
                self.assertEqual(len(records), 1)
                self.assertEqual(records[0]["error_code"], expected_code)
                self.assertEqual(records[0]["request_id"], body["request_id"])
                self.assertEqual(
                    set(records[0]), {"request_id", "event", "error_code"}
                )
                self.assert_no_marker(body)

    def test_invalid_dependency_result_is_not_success(self) -> None:
        status, body = handle_report(lambda: -1, self.audit, READ_SCOPE)
        self.assertEqual(status, 500)
        self.assertEqual(body["error"], "INTERNAL_ERROR")
        self.assert_no_marker(body)

    def test_formatter_rejects_raw_message_and_extra_field(self) -> None:
        # Đây là đầu vào tổng hợp có chủ đích cho phép thử formatter.
        self.audit.error(MARKER)
        self.audit.info(
            "audit",
            extra={
                "safe_fields": {
                    "request_id": "req_" + "0" * 32,
                    "event": "REQUEST_OK",
                    "error_code": "NONE",
                    "password": MARKER,
                }
            },
        )
        records = self.records()
        self.assertEqual(len(records), 2)
        for record in records:
            self.assertEqual(record["event"], "AUDIT_RECORD_REJECTED")
            self.assertEqual(record["error_code"], "AUDIT_SCHEMA_INVALID")
        self.assert_no_marker({})


if __name__ == "__main__":
    unittest.main()
```

Điểm cần quan sát khi tự chạy bộ kiểm thử trong dự án học tập:

| Tình huống | Kết quả cần có | Dữ liệu không được xuất |
| --- | --- | --- |
| Cấu hình hợp lệ | Nhận đối tượng cấu hình; `repr` không có marker | Giá trị mật khẩu giả trong biểu diễn đối tượng |
| Cấu hình không hợp lệ | Nhận `CONFIG_INVALID` | Giá trị đầu vào bị từ chối |
| Không có quyền | Nhận 403 và không gọi hàm đọc | Dữ liệu từ phụ thuộc không được phép gọi |
| Phụ thuộc chưa sẵn sàng | Nhận 503 và mã lỗi đã định nghĩa | Thông điệp ngoại lệ chứa marker |
| Lỗi ngoài dự kiến | Nhận 500, không giả thành công | Thông điệp ngoại lệ và traceback |
| Kết quả sai hợp đồng | Nhận 500 | Kết quả không hợp lệ dưới dạng phản hồi thành công |
| Log sai schema | Có sự kiện từ chối cố định | Thông điệp thô và trường bổ sung chứa marker |

Bộ kiểm thử này không chứng minh mọi log trong một ứng dụng lớn đều an toàn. Nó chỉ xác nhận hợp đồng của các thành phần được đưa vào fixture. Với một dự án thật, mở rộng kiểm thử tích hợp bằng dữ liệu tổng hợp cho từng đường xuất đã cấu hình: phản hồi của framework, handler lỗi CLI, middleware, tracing, tác vụ nền và cấu hình handler log. Không thay fixture bằng dữ liệu sản xuất để làm kiểm thử “sát thực tế”.

Các kiểm thử không rò rỉ cũng phải tránh tự làm lộ dữ liệu khi thất bại. Ở đây thông báo thất bại có thể chứa marker vì marker là dữ liệu tổng hợp. Không dùng cùng cách khẳng định rồi in toàn bộ đầu ra khi đầu vào là bí mật thật.

## 7. Đưa nguyên tắc vào CLI, web và tác vụ nền

### CLI

Bộ phận phân tích tham số và điểm khởi động phải phân biệt lỗi sử dụng với lỗi nội bộ. Người dùng nhận hướng dẫn ngắn hoặc mã lỗi, không nhận biểu diễn đối tượng cấu hình. Một cờ tăng mức chi tiết không nên tự mở quyền in bí mật. Nếu CLI xuất JSON cho chương trình khác, giữ schema lỗi ổn định và tách nó khỏi log chẩn đoán theo hợp đồng của công cụ.

### Dịch vụ WSGI hoặc ASGI

Đặt ranh giới chuyển lỗi ở nơi có thể tạo phản hồi đúng một lần. Tránh để middleware và endpoint cùng ghi một lỗi với các mức chi tiết khác nhau. Cấu hình phản hồi lỗi, access log và công cụ theo dõi phải được xem như những đường xuất độc lập. Với ứng dụng bất đồng bộ, phải giữ đúng ngữ nghĩa hủy tác vụ và đóng tài nguyên, không mở rộng khối bắt lỗi để biến mọi tín hiệu điều khiển thành phản hồi thành công.

### Tác vụ nền

Một công việc thất bại có thể được lưu lại lâu để xử lý sau. Đừng nhúng bí mật vào đối số công việc hoặc tuần tự hóa toàn bộ lỗi vào kết quả. Thiết kế dữ liệu công việc tối thiểu, chỉ cho thành phần chạy công việc quyền truy cập cần thiết và dùng mã lỗi đã duyệt để phân loại khả năng thử lại. Không thử lại vô hạn chỉ vì đã che được thông điệp lỗi.

### Kiểm soát kho log

Giới hạn quyền đọc, thời gian lưu giữ và việc xuất dữ liệu từ kho log. Mã hóa khi truyền và lưu là cần thiết nhưng không làm cho việc thu thập thừa trở nên hợp lý. Một sự kiện có schema tốt và được lưu trong kho có quyền quá rộng vẫn có thể tiết lộ thông tin vận hành không nên công khai. Đồng thời, đừng xóa những sự kiện bảo mật cần thiết chỉ để giảm rủi ro dữ liệu; hãy giữ chúng ở dạng tối thiểu, có mục đích và có thời hạn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi `settings`, `asdict(settings)` hoặc toàn bộ mapping khi khởi động thất bại | `repr=False` chỉ tác động đến biểu diễn được sinh; tuần tự hóa tổng quát vẫn có thể lấy mật khẩu | Chỉ phát mã `CONFIG_INVALID`; nếu cần trạng thái, thiết kế trường boolean đã duyệt thay vì giá trị cấu hình |
| Trả `str(exc)` cho API hoặc lưu ngoại lệ vào kết quả tác vụ | Thông điệp của thư viện có thể chứa dữ liệu đầu vào hoặc thông tin kết nối | Chuyển lỗi miền thành mã ổn định tại ranh giới; chỉ trả thông điệp cố định và mã yêu cầu nội bộ |
| Che khóa `password` nhưng cho phép trường `message` tự do | Bí mật có thể nằm trong giá trị chuỗi hoặc khóa khác nên lọc theo tên bỏ sót | Dùng tập khóa cho phép, miền giá trị giới hạn và loại bỏ toàn bộ bản ghi không hợp lệ bằng sự kiện cố định |
| Gọi `logger.exception()` với formatter mặc định trong khi logger ứng dụng đã được làm sạch | Handler khác hoặc cơ chế lan truyền có thể vẫn xuất thông điệp và traceback | Kiểm kê handler của chính ứng dụng bằng cấu hình học tập, đặt chính sách từng đường xuất; kiểm thử handler dự kiến bằng marker tổng hợp, không nạp log thật |
| Dùng một tài khoản quyền rộng cho mọi chức năng | Giấu mật khẩu không hạn chế được tác động khi thành phần dùng sai quyền | Cấp danh tính riêng theo dịch vụ, môi trường và thao tác; truyền hàm `fetch_total` thay vì toàn bộ cấu hình vào nghiệp vụ |
| Thiếu bí mật thì dùng mật khẩu mẫu hoặc bỏ qua xác thực | Khởi động thành công giả che khuất cấu hình lỗi và tạo chế độ vận hành không an toàn | Từ chối khởi động với mã cố định; fixture thiếu khóa phải sinh `ConfigError`, không tạo giá trị mặc định |
| Chỉ khẳng định marker không có trong log | Log có thể trống vì handler hỏng hoặc lỗi bị nuốt, làm phép thử đạt giả | Đồng thời kiểm tra số bản ghi, schema, mã lỗi, mã yêu cầu và trạng thái kết quả như các test ở mục 6 |

## Bài thực hành

Các bài độc lập dưới đây dùng mã mẫu ở mục 5–6 làm nền, chỉ bổ sung fixture trong bộ nhớ. Mỗi bài tự tạo `StringIO` và logger riêng; không truy cập mạng, biến môi trường, tệp cấu hình, log hay bí mật thật.

1. **Kiểm tra cấu hình, mức cơ bản.** Đầu vào là ba mapping: `{"APP_MODE": "test", "DB_PASSWORD": ""}`, `{"APP_MODE": 7, "DB_PASSWORD": MARKER}` và `{"APP_MODE": "test", "DB_PASSWORD": 7}`. Viết kiểm thử cho từng mapping. Đầu ra: cả ba phát sinh `ConfigError`, thông điệp đúng `CONFIG_INVALID` và biểu diễn lỗi không nhắc lại marker; giải thích vì sao không dùng mật khẩu dự phòng.
2. **Từ chối quyền không liên quan.** Đầu vào là `frozenset({"profile:read"})`, hàm đọc giả thêm một phần tử vào danh sách đếm rồi trả 7 và logger trong bộ nhớ. Đầu ra: trạng thái 403, mã `ACCESS_DENIED`, danh sách đếm rỗng và đúng một sự kiện `REQUEST_REJECTED` có mã yêu cầu khớp phản hồi. Viết kiểm thử và chỉ rõ vị trí chặn trước khi gọi phụ thuộc.
3. **Kiểm tra quan hệ sự kiện với mã lỗi.** Tự tạo một bản ghi `safe_fields` gồm mã yêu cầu `"req_" + "0" * 32`, `event="REQUEST_OK"`, `error_code="INTERNAL_ERROR"`. Đầu ra: đúng một bản ghi chỉ có `event="AUDIT_RECORD_REJECTED"` và `error_code="AUDIT_SCHEMA_INVALID"`; giải thích vì sao đủ tên trường vẫn chưa đủ để chấp nhận.
4. **Ngoại lệ không chuyển được thành chuỗi.** Tạo lớp `UnprintableError(Exception)` có `__str__` phát sinh `RuntimeError("SYNTHETIC_FORMAT_FAILURE")`; hàm đọc giả phát sinh `UnprintableError(MARKER)`, tập quyền có `report:read`. Đầu ra: 500, mã `INTERNAL_ERROR`, đúng một sự kiện `REQUEST_FAILED` cùng mã yêu cầu; phản hồi và log không chứa marker, chuỗi lỗi định dạng hay traceback. Viết kiểm thử mà không gọi `str` ngoại lệ ở phần kiểm tra.
5. **Thiết kế tổng hợp cho tác vụ nền giả định.** Đầu vào là tác vụ `daily_total` chỉ cần trả số 7 từ hàm giả; quyền tổng hợp `report:read` chỉ đến từ fixture tin cậy; trạng thái công việc được giữ trong một dictionary và sự kiện trong `StringIO`. Vẽ sơ đồ tên thành phần và lập bảng ít nhất bốn dòng gồm cấu hình không hợp lệ, thiếu quyền, thành công, phụ thuộc chưa sẵn sàng. Đầu ra phải nêu thành phần duy nhất được nhận cấu hình có marker, giao diện hẹp vào nghiệp vụ, mã kết quả được lưu, trường log cho phép và một phép thử tổng hợp cho mỗi dòng. Không triển khai hàng đợi hay lịch chạy thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Lặp qua ba mapping bằng `subTest`, bọc `load_settings(values)` trong `assertRaises(ConfigError)` rồi khẳng định `str(caught.exception) == "CONFIG_INVALID"` và marker không thuộc `repr(caught.exception)`. Mapping thứ nhất thiếu giá trị, thứ hai sai kiểu chế độ và thứ ba sai kiểu mật khẩu. Từ chối sớm giúp không đưa ứng dụng vào trạng thái sẵn sàng giả; mật khẩu dự phòng sẽ che mất lỗi cấu hình.
2. Khởi tạo `calls = []`; hàm giả thêm `"called"` vào đó. Gọi `handle_report` với quyền đã cho, rồi khẳng định `calls == []`, trạng thái 403, mã lỗi và sự kiện đúng, `len(records) == 1`, `records[0]["request_id"] == body["request_id"]`. Nhánh kiểm tra `report:read` nằm trước khối gọi `fetch_total`, nên một quyền bất kỳ không đủ mở đường đọc dữ liệu.
3. Gửi bản ghi bằng `audit.info("audit", extra={"safe_fields": fields})` rồi so sánh toàn bộ dictionary đã giải mã với `{"event": "AUDIT_RECORD_REJECTED", "error_code": "AUDIT_SCHEMA_INVALID"}`. Không có `request_id` trong bản ghi từ chối theo thiết kế của ví dụ. `REQUEST_OK` chỉ ghép được với `NONE`; kiểm tra quan hệ này ngăn sự kiện mang nghĩa mâu thuẫn dù có đủ ba khóa.
4. Hàm giả chỉ `raise UnprintableError(MARKER)`. Sau lời gọi, khẳng định 500, `body["error"] == "INTERNAL_ERROR"`, đúng một bản ghi `REQUEST_FAILED` với `error_code="INTERNAL_ERROR"` và mã yêu cầu khớp; tìm các chuỗi bị cấm chỉ trong JSON của phản hồi và nội dung `StringIO`. Không kiểm tra bằng `str(failure)`. Ranh giới bắt lỗi không định dạng ngoại lệ nên lỗi từ `__str__` không cản trở phản hồi an toàn.
5. Luồng hợp lệ: mapping tổng hợp → bộ nạp → lớp tích hợp giả giữ cấu hình → nghiệp vụ chỉ nhận `fetch_total` → ranh giới tác vụ → dictionary kết quả và sự kiện theo schema. Cấu hình lỗi dừng trước nghiệp vụ, lưu `CONFIG_INVALID` bằng thông điệp cố định nếu lớp điều phối cần lưu trạng thái; không ép nó vào schema sự kiện yêu cầu khi schema chưa hỗ trợ lỗi khởi động. Thiếu quyền lưu `ACCESS_DENIED` với sự kiện `REQUEST_REJECTED`; thành công lưu tổng 7 với `REQUEST_OK/NONE`; phụ thuộc lỗi lưu `DEPENDENCY_UNAVAILABLE` với `DEPENDENCY_FAILED`. Ba sự kiện yêu cầu chỉ có `request_id`, `event`, `error_code`. Dùng từng mapping hoặc hàm giả riêng cho bốn phép thử; kiểm tra không gọi nghiệp vụ khi cấu hình lỗi, không gọi phụ thuộc khi thiếu quyền, kết quả 7 khi thành công và không có marker ở nhánh phụ thuộc lỗi. Cách phân tách này tránh nhét bí mật hoặc đối tượng ngoại lệ vào trạng thái công việc.

</details>

## Câu hỏi tự kiểm tra

1. Biến môi trường và kho quản lý bí mật khác nhau ở những trách nhiệm nào?
2. Vì sao `field(repr=False)` không đủ để bảo vệ một đối tượng cấu hình khỏi việc bị ghi log?
3. Log JSON có cấu trúc đã bảo đảm không chứa bí mật hay chưa? Vì sao?
4. Vì sao mã yêu cầu phải được sinh nội bộ, thay vì lấy vài ký tự của bí mật hoặc một header tùy ý?
5. Khi nào bắt `Exception` là hợp lý trong bài, và vì sao không biến mọi lỗi thành kết quả thành công?
6. Thay phiên bản bí mật trong nguồn cấp đã hoàn tất xoay vòng chưa? Còn cần kiểm chứng điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Biến môi trường là kênh đưa cấu hình vào tiến trình. Kho quản lý bí mật còn có trách nhiệm kiểm soát danh tính được đọc, cấp phiên bản, hỗ trợ xoay vòng, thu hồi và kiểm toán theo khả năng nền tảng; chọn kênh truyền không tự giải quyết các trách nhiệm đó.
2. Tùy chọn này chỉ bỏ trường khỏi `repr` được dataclass sinh. Thuộc tính vẫn đọc được và tuần tự hóa tổng quát vẫn có thể lấy nó, nên cần giới hạn nơi nhận cấu hình và không dùng đối tượng cấu hình làm dữ liệu log.
3. Chưa. JSON quy định cách biểu diễn dữ liệu, không quyết định quyền xuất dữ liệu; một trường token được mã hóa JSON vẫn là token bị lộ. Cần schema cho phép và giới hạn giá trị của từng trường.
4. Mã nội bộ tách nhu cầu đối chiếu sự kiện khỏi thông tin xác thực và dữ liệu người gọi. Một chuỗi đúng mẫu không chứng minh nguồn dữ liệu an toàn, còn cắt hoặc băm bí mật vẫn tạo thêm dữ liệu nhạy cảm để bảo vệ.
5. Bắt tại ranh giới ngoài cùng có trách nhiệm đổi lỗi không dự kiến thành phản hồi an toàn là hợp lý. Lớp bên trong nên dùng lỗi miền và hoàn tác, đóng tài nguyên theo quyền sở hữu; giả thành công khiến bên gọi hành động dựa trên trạng thái sai và che mất công việc thất bại.
6. Chưa. Cần xác nhận thành phần dùng đã chuyển sang phiên bản mới, các kết nối hoặc tiến trình cần làm mới đã được xử lý, hoạt động đạt qua kết quả không nhạy cảm và phiên bản cũ đã bị thu hồi. Chỉ đổi nguồn mà bỏ quên bên sử dụng có thể để giá trị cũ tiếp tục tồn tại.

</details>

## Checklist trước khi xuất bản

- [ ] Đã phân loại từng trường cấu hình và từng trường đầu ra, gồm cả dữ liệu dẫn xuất như URL có thông tin xác thực.
- [ ] Mỗi danh tính ứng dụng chỉ được cấp quyền dùng bí mật và tài nguyên của đúng dịch vụ, môi trường, thao tác cần thiết.
- [ ] Bộ nạp từ chối thiếu hoặc sai kiểu cấu hình bắt buộc bằng mã cố định, không nhắc lại giá trị và không có mật khẩu dự phòng.
- [ ] Nghiệp vụ chỉ nhận giao diện hẹp; cấu hình chứa bí mật không được truyền đến handler phản hồi hay bộ ghi log.
- [ ] Phản hồi lỗi chỉ chứa mã ổn định, thông điệp đã duyệt và mã yêu cầu nội bộ; không có ngoại lệ hay traceback.
- [ ] Formatter kiểm tra tập khóa, kiểu dữ liệu và quan hệ sự kiện với mã lỗi; bản ghi không hợp lệ chỉ sinh sự kiện cố định.
- [ ] Fixture tổng hợp kiểm chứng cả số bản ghi, kết quả đúng và việc marker không xuất hiện, không chỉ kiểm tra log rỗng.
- [ ] Nhánh thiếu quyền đã có phép thử chứng minh phụ thuộc không được gọi; nhánh lỗi không bị trả thành công.
- [ ] Từng đường xuất dự kiến của CLI, web và tác vụ nền có chính sách riêng cho debug, traceback, access log, tracing và dữ liệu công việc.
- [ ] Có kế hoạch kiểm chứng chuyển phiên bản và thu hồi khi xoay vòng, cùng quyền đọc và thời hạn lưu log; tài liệu và bài thử không chứa bí mật thật.

## Ghi nhớ

Một thiết kế đạt yêu cầu phải trả lời được bốn câu hỏi: thành phần nào thật sự cần bí mật, vì sao nó có đúng quyền đó, những trường nào được phép xuất ra và phép thử tổng hợp nào chứng minh ranh giới đang được giữ. Nếu câu trả lời cuối chỉ là “đã thêm một bộ lọc mật khẩu”, thiết kế vẫn còn phụ thuộc quá nhiều vào việc nhận ra bí mật sau khi nó đã đi vào đường ghi log.

## Tài liệu tham khảo

1. [Python Logging HOWTO](https://docs.python.org/3/howto/logging.html) — Tra cách tạo logger, handler, formatter và hành vi ghi thông tin ngoại lệ để xác định đúng ranh giới kiểm soát log.
2. [Python dataclasses](https://docs.python.org/3/library/dataclasses.html) — Tra `field(repr=False)`, `frozen` và các hàm chuyển đổi đối tượng; phân biệt việc ẩn biểu diễn với bảo vệ dữ liệu thực sự.
3. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Tra vòng đời bí mật, quyền tối thiểu, xoay vòng và thu hồi trong thiết kế triển khai.
4. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — Tra dữ liệu cần tránh ghi, bảo vệ nhật ký và tiêu chí kiểm thử để kiểm soát các đường xuất dữ liệu.
