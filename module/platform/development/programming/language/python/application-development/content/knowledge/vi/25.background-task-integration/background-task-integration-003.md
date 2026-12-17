# Truyền mã công việc, trace context và payload có phiên bản qua hàng đợi bằng dữ liệu tuần tự hóa được

> **Trọng tâm bài học:** Thiết kế thông điệp JSON có danh tính công việc, trace context và phiên bản payload rõ ràng để producer và worker đọc cùng một ý nghĩa. **Nguyên tắc cốt lõi:** Chỉ truyền dữ liệu có giới hạn và kiểm tra hợp đồng trước khi chuyển cho bộ xử lý; tuần tự hóa thành công không chứng minh quyền thực thi hay bảo đảm hiệu ứng chỉ xảy ra một lần.

## Mục tiêu học tập

- Phân biệt mã công việc logic với mã thông điệp, mã lần thử và trace ID.
- Thiết kế phần bao thông điệp chứa loại công việc, ngữ cảnh truy vết và payload có phiên bản.
- Biến dữ liệu Python thành byte JSON UTF-8 và giải mã theo một hợp đồng có giới hạn rõ ràng.
- Đọc phiên bản trước khi diễn giải payload, chuyển dữ liệu cũ sang dạng nội bộ và từ chối phiên bản chưa hỗ trợ.
- Xác định lỗi nào là lỗi hợp đồng, lỗi nào có thể thử lại, đồng thời giữ khả năng theo dõi một công việc qua nhiều lần giao nhận.

Một API Python nhận yêu cầu tạo bản xem trước báo cáo. Thay vì giữ kết nối HTTP trong lúc xử lý, API ghi một thông điệp vào hàng đợi để worker xử lý sau. Khi ấy, lời gọi hàm trong cùng tiến trình đã trở thành một hợp đồng dữ liệu giữa những tiến trình có vòng đời, môi trường và thời điểm triển khai khác nhau.

Worker không nhận được biến cục bộ của request, phiên cơ sở dữ liệu, đối tượng người dùng đã đăng nhập hay span đang hoạt động trong API. Những gì cần vượt qua ranh giới hàng đợi phải được biểu diễn tường minh bằng dữ liệu. Bài này xây dựng hợp đồng đó cho ứng dụng Python có API và tác vụ nền, độc lập với thư viện hàng đợi hoặc máy chủ WSGI/ASGI cụ thể.

Mọi mã công việc, bộ dữ liệu, trace ID và thông điệp trong bài đều là giả lập. Các ví dụ chỉ mã hóa, kiểm tra và giải mã JSON trong bộ nhớ; không kết nối broker, không phát tác vụ, không truy vấn cơ sở dữ liệu và không thực thi nghiệp vụ báo cáo.

## 1. Hàng đợi truyền dữ liệu, không chuyển cả tiến trình

Một ranh giới tối giản có dạng:

```mermaid
flowchart TD
    A["API / bộ tạo việc"] --> B["Tạo envelope và payload có phiên bản"]
    B --> C["Mã hóa JSON UTF-8 thành bytes"]
    C --> D["Ranh giới hàng đợi"]
    D --> E["Kiểm tra kích thước, JSON và hợp đồng"]
    E --> F{"Dữ liệu hợp lệ?"}
    F -->|Có| G["Chuẩn hóa thành DTO nội bộ"]
    G --> H["Worker chọn bộ xử lý đã đăng ký"]
    F -->|Không| I["Trả mã lỗi cho adapter cách ly"]
```

Sơ đồ mô tả ranh giới tích hợp; ví dụ cục bộ ở phần 7 chỉ đi từ bytes đến DTO, không đi qua broker hoặc gọi bộ xử lý.

*Envelope* là phần bao chứa thông tin về thông điệp. *Payload* là dữ liệu nghiệp vụ mà bộ xử lý cần. Việc giải mã thành công mới chỉ chứng minh dữ liệu có cấu trúc phù hợp, chưa chứng minh công việc được phép chạy hoặc đã hoàn thành.

| Không nên đưa trực tiếp vào thông điệp | Dữ liệu thay thế |
|---|---|
| Đối tượng request của framework | Những trường nghiệp vụ thật sự cần, đã được kiểm tra |
| ORM model hoặc phiên cơ sở dữ liệu | Mã bản ghi; worker tự mở phiên và đọc lại nếu chính sách cho phép |
| Hàm, coroutine, module Python | Một `job_type` thuộc danh sách loại việc đã đăng ký |
| `datetime`, `UUID`, `Decimal` tùy ý | Chuỗi hoặc số theo quy ước công khai của hợp đồng |
| Handle tệp, socket, kết nối HTTP | Mã tham chiếu tới tài nguyên được phép, có chính sách vòng đời |
| Mật khẩu, cookie, access token, toàn bộ HTTP headers | Không chuyển; worker dùng danh tính dịch vụ và quyền riêng của nó |

Không dùng `repr()` rồi `eval()`, không gửi mã nguồn để worker chạy. Không dùng `pickle` cho thông điệp đến từ ranh giới không tin cậy: khôi phục một đối tượng tùy ý khác hẳn với đọc dữ liệu JSON. Cũng không dùng tên module hoặc đường dẫn hàm do bên gửi cung cấp để tự động `import` và gọi.

Khi truyền ID thay vì bản sao dữ liệu, cần quyết định worker sẽ đọc trạng thái ở thời điểm nào. Một `dataset_id` không tự bảo đảm dữ liệu còn tồn tại hoặc còn giống lúc nhận yêu cầu. Nếu nghiệp vụ cần ảnh chụp cố định, hợp đồng phải tham chiếu phiên bản dữ liệu hoặc một snapshot bất biến có thời hạn đủ dài.

## 2. Chọn đúng danh tính để không mất dấu công việc

Một công việc có thể được giao nhiều lần hoặc đi qua nhiều dịch vụ. Dùng một ID duy nhất cho tất cả các khái niệm sẽ làm log và cơ chế chống lặp sai nghĩa.

| Trường/khái niệm | Định danh điều gì? | Khi giao lại hoặc thử lại |
|---|---|---|
| `job_id` | Một yêu cầu công việc logic | Giữ nguyên cho những lần thử của cùng việc |
| `job_type` | Loại công việc trong hợp đồng | Không thay đổi chỉ vì retry |
| ID thông điệp của broker | Một lần gửi vật lý theo quy tắc của broker | Có thể đổi khi phát lại |
| `attempt_id` | Một lần worker bắt đầu xử lý | Tạo mới cho mỗi lần thử |
| `trace_id` | Một chuỗi hoạt động có quan hệ truy vết | Có thể dùng chung giữa nhiều công việc |
| `span_id` | Một thao tác trong trace | Mỗi thao tác mới có span ID mới |
| Khóa chống lặp nghiệp vụ | Hiệu ứng nào không được áp dụng hai lần | Theo quy tắc nghiệp vụ, không mặc định bằng mọi ID khác |

Ví dụ: cùng một lần gọi API tạo hai công việc thì hai `job_id` khác nhau có thể thuộc cùng trace. Ngược lại, người dùng gửi lại cùng yêu cầu qua một trace khác nhưng với khóa chống lặp đã được ứng dụng chấp nhận có thể vẫn trỏ về cùng công việc logic.

`job_id` nên được tạo tại điểm ứng dụng quyết định tạo công việc, rồi đi cùng bản ghi trạng thái và thông điệp. Không tạo `job_id` mới trong mỗi lần worker nhận lại thông điệp. Trong môi trường có thể giao nhận ít nhất một lần, việc đổi ID sẽ khiến hệ thống khó nhận ra bản giao lặp.

Bản thân `job_id` không tạo ra bảo đảm “chỉ chạy một lần”. Nếu worker tạo báo cáo rồi hỏng trước khi xác nhận thông điệp, broker có thể giao lại. Ngăn hiệu ứng lặp cần trạng thái bền vững, ràng buộc duy nhất hoặc thao tác nghiệp vụ có tính lũy đẳng. Một tập hợp ID trong bộ nhớ worker không bảo vệ được qua lần khởi động lại hay giữa nhiều worker.

## 3. Một hợp đồng JSON cụ thể

Bài này dùng một loại việc duy nhất: `report.preview`. Công việc giả lập mô tả yêu cầu xem trước tối đa 100 dòng của một bộ dữ liệu mẫu. Không có mã thực thi báo cáo trong thông điệp.

```json
{
  "envelope_version": 1,
  "job_id": "2868eec3-99b0-4cdd-b33e-1940178fb502",
  "job_type": "report.preview",
  "payload_version": 2,
  "created_at": "2025-03-01T08:15:00Z",
  "trace_context": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "payload": {
    "dataset_id": "fixture_sales_01",
    "max_rows": 20,
    "columns": ["day", "total_vnd"]
  }
}
```

### Phân chia trách nhiệm của các trường

- `envelope_version`: phiên bản cấu trúc phần bao. Bộ giải mã phải hiểu phần này trước khi biết cách tìm loại việc, trace context và payload.
- `job_id`: UUID dạng chuỗi chuẩn chữ thường, không phải đối tượng `UUID` của Python và không chứa thông tin cá nhân.
- `job_type`: tên loại việc ổn định. Đây là dữ liệu dùng để tra một registry tin cậy, không phải tên hàm để thực thi tùy ý.
- `payload_version`: phiên bản dữ liệu của riêng `report.preview`. Cặp `(job_type, payload_version)` xác định cách đọc payload.
- `created_at`: thời điểm tạo việc theo UTC, định dạng `YYYY-MM-DDTHH:MM:SSZ` trong hợp đồng này. Không dùng giờ địa phương thiếu múi giờ.
- `trace_context`: ngữ cảnh truy vết được phép truyền; ở bài này là `null` hoặc đối tượng chỉ chứa `traceparent`.
- `payload`: các trường nghiệp vụ của phiên bản đã khai báo.

Không đồng nhất phiên bản hợp đồng với phiên bản gói Python, bản phát hành ứng dụng hoặc mã triển khai. Một worker ở bản phát hành mới có thể vẫn đọc payload phiên bản 1 và 2.

### Các giới hạn của hợp đồng thực hành

| Thành phần | Ràng buộc |
|---|---|
| Mã hóa | UTF-8; một thông điệp là một đối tượng JSON |
| Kích thước body | Từ 1 đến 16.384 byte |
| Độ sâu sau giải mã | Tối đa 6, tính gốc là 0 |
| Số nút dữ liệu sau giải mã | Tối đa 256 giá trị, gồm đối tượng và mảng |
| Phần bao | Chỉ phiên bản 1, đúng tập trường đã nêu |
| Loại việc | Chỉ `report.preview` |
| Payload | Chỉ phiên bản 1 hoặc 2 |
| Bộ dữ liệu | Chỉ `fixture_sales_01`, `fixture_sales_02` |
| Số dòng | Số nguyên từ 1 đến 100, không chấp nhận boolean |
| Các cột ở phiên bản 2 | Mảng 1–3 tên cột không lặp, thuộc `day`, `orders`, `total_vnd` |
| Khóa JSON trùng | Từ chối, không âm thầm dùng giá trị sau cùng |
| Số đặc biệt và số thực | Từ chối trong hợp đồng này; các trường số đều là số nguyên |

Đây là giới hạn của ví dụ học tập, không phải giới hạn mặc định của JSON hay mọi broker. Ở ứng dụng thực, chọn các mức giới hạn từ dung lượng nghiệp vụ và cấu hình hạ tầng, đồng thời giữ thống nhất giữa producer và consumer. Giới hạn byte không thay thế giới hạn độ sâu hoặc số lượng phần tử.

## 4. Trace context phải được truyền tường minh

Biến theo ngữ cảnh của Python, thread-local hoặc `contextvars` có thể hữu ích trong một tiến trình. Chúng không tự đi qua hàng đợi. Producer cần lấy ngữ cảnh hiện tại bằng cơ chế propagation của thư viện tracing, chuyển nó thành các trường dữ liệu được phép, rồi consumer trích xuất trước khi tạo span xử lý.

Dạng `traceparent` phiên bản `00` dùng trong ví dụ:

```text
00-<trace-id gồm 32 ký tự hex>-<parent-id gồm 16 ký tự hex>-<flags gồm 2 ký tự hex>
```

Một số điểm dễ nhầm:

- `parent-id` trong giá trị đã truyền là ID span phía gửi, không phải span ID mới của worker.
- Worker tạo span xử lý mới. Không dùng nguyên span ID nhận được làm ID của span xử lý.
- Trace ID và parent ID toàn số `0` là không hợp lệ.
- Bit thấp nhất của flags cho biết cờ sampled. Không coi toàn bộ flags là một boolean và không dùng cờ này làm quyết định cấp quyền.
- Truy vết không phải xác thực: một trace ID có hình thức hợp lệ vẫn có thể do bên gửi tự chọn.

Với một thông điệp đơn, span xử lý có thể dùng ngữ cảnh trích xuất làm parent theo quy ước instrumentation. Với xử lý theo lô, fan-in hoặc nhiều quan hệ nhân quả, thư viện có thể dùng span links thay cho việc ép mọi nguồn thành một parent. Quyết định này cần nhất quán với công cụ truy vết đang dùng.

Nếu không có ngữ cảnh, producer ghi `trace_context: null`; consumer có thể bắt đầu trace mới theo chính sách của ứng dụng. Ví dụ bên dưới từ chối trường trace sai định dạng để lỗi hợp đồng dễ quan sát. Một hệ thống khác có thể chọn bỏ ngữ cảnh sai và bắt đầu trace mới, nhưng phải công bố, đo lường và kiểm thử lựa chọn đó, không vô tình làm rơi context.

Bài này chủ động không truyền `tracestate`, `baggage`, header HTTP tùy ý hay token. Nếu cần các trường đó, phải bổ sung quy tắc về độ dài, tên được phép và bảo vệ dữ liệu. Không đặt email, số điện thoại hoặc nội dung yêu cầu vào baggage chỉ vì nó thuận tiện cho tìm kiếm log. Khi tích hợp thật, ưu tiên propagator chuẩn của thư viện tracing; hàm kiểm tra dưới đây chỉ hỗ trợ tập con `traceparent` phiên bản `00`, không thay thế một bộ triển khai propagation đầy đủ.

## 5. Phiên bản payload và bước chuẩn hóa

Giả sử phiên bản 1 trước đây chỉ hỗ trợ số dòng và dùng tên `limit`. Thông điệp cũ vẫn có thể đang chờ trong hàng đợi khi producer mới được triển khai.

```json
{
  "envelope_version": 1,
  "job_id": "9d9988a4-8545-462b-b43e-1f446545180a",
  "job_type": "report.preview",
  "payload_version": 1,
  "created_at": "2025-03-01T08:10:00Z",
  "trace_context": null,
  "payload": {
    "dataset_id": "fixture_sales_02",
    "limit": 10
  }
}
```

Quy tắc tương thích của bài:

| Đầu vào | Chuẩn hóa nội bộ |
|---|---|
| Phiên bản 1: `dataset_id`, `limit` | `dataset_id`, `max_rows = limit`, `columns = ("day", "total_vnd")` |
| Phiên bản 2: `dataset_id`, `max_rows`, `columns` | Giữ ý nghĩa các trường, chuyển danh sách cột thành tuple nội bộ |
| Phiên bản khác | Từ chối bằng lỗi phiên bản chưa hỗ trợ |

Chuyển đổi này thường được gọi là *upcast*: đọc dạng cũ và chuyển sang mô hình nội bộ hiện tại. Nó là biến đổi dữ liệu thuần túy, không truy vấn dịch vụ khác và không có hiệu ứng nghiệp vụ.

Các cột mặc định của phiên bản 1 là một phần hợp đồng cũ đã biết, không phải giá trị do consumer tự đoán khi thiếu dữ liệu. Ở phiên bản 2, thiếu `columns` là lỗi. Một thông điệp khai báo phiên bản 2 nhưng mang trường `limit` cũng là lỗi, không phải lý do để thử đọc theo phiên bản 1.

Ví dụ này từ chối trường lạ ở từng phiên bản nhằm phát hiện sớm lệch hợp đồng. Điều đó có nghĩa thêm trường mới cũng có thể làm consumer cũ từ chối, dù thay đổi có vẻ “chỉ bổ sung”. Một hợp đồng chọn bỏ qua trường chưa biết sẽ có chính sách tương thích khác. Phải quyết định và kiểm thử rõ, không đồng thời giả định cả hai cách.

## 6. Bộ giải mã Python chỉ xử lý dữ liệu

Đoạn mã sau là ví dụ độc lập chỉ dùng thư viện chuẩn. Nó nhận `bytes`, kiểm tra phần bao và trả DTO nội bộ. DTO là đối tượng Python dùng bên trong worker, không phải thứ được gửi qua hàng đợi.

Thứ tự kiểm tra quan trọng: giới hạn byte trước UTF-8/JSON, giới hạn cấu trúc trước khi đọc phần bao, rồi xác nhận phiên bản phần bao và loại việc. Các trường danh tính, thời gian, trace context được kiểm tra trước khi trả kết quả; riêng payload phải được chọn theo phiên bản rồi mới kiểm tra giá trị nghiệp vụ và chuẩn hóa. Không chạy handler trong quá trình kiểm tra.

```python
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID


MAX_BYTES = 16_384
MAX_DEPTH = 6
MAX_NODES = 256
ENVELOPE_KEYS = {
    "envelope_version", "job_id", "job_type", "payload_version",
    "created_at", "trace_context", "payload",
}
DATASETS = {"fixture_sales_01", "fixture_sales_02"}
COLUMNS = {"day", "orders", "total_vnd"}
TRACEPARENT_00 = re.compile(
    r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})"
)
UTC_SECONDS = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


class ContractError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class PreviewRequest:
    dataset_id: str
    max_rows: int
    columns: tuple[str, ...]


@dataclass(frozen=True)
class DecodedJob:
    job_id: str
    job_type: str
    source_payload_version: int
    created_at: datetime
    traceparent: str | None
    request: PreviewRequest


def object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_json_key")
        result[key] = value
    return result


def small_integer(text: str) -> int:
    # Giới hạn số chữ số ngay khi parser đọc số nguyên.
    if len(text.lstrip("-")) > 9:
        raise ContractError("integer_too_long")
    return int(text)


def reject_non_integer_number(text: str):
    # Dùng cho cả số thực JSON và các hằng NaN/Infinity mà
    # bộ giải mã Python có thể nhận nếu không cấu hình lại.
    raise ContractError("non_integer_number")


def check_shape(value):
    stack = [(value, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise ContractError("structure_limit")
        if type(node) is dict:
            stack.extend((child, depth + 1) for child in node.values())
        elif type(node) is list:
            stack.extend((child, depth + 1) for child in node)


def exact_object(value, expected_keys):
    if type(value) is not dict or set(value) != expected_keys:
        raise ContractError("unexpected_fields")
    return value


def valid_job_id(value):
    if type(value) is not str:
        raise ContractError("invalid_job_id")
    try:
        parsed = UUID(value)
    except ValueError as exc:
        raise ContractError("invalid_job_id") from exc
    if str(parsed) != value or parsed.int == 0:
        raise ContractError("invalid_job_id")
    return value


def utc_datetime(value):
    if type(value) is not str or UTC_SECONDS.fullmatch(value) is None:
        raise ContractError("invalid_created_at")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ContractError("invalid_created_at") from exc
    return parsed.replace(tzinfo=timezone.utc)


def read_traceparent(context):
    if context is None:
        return None
    context = exact_object(context, {"traceparent"})
    value = context["traceparent"]
    match = TRACEPARENT_00.fullmatch(value) if type(value) is str else None
    if match is None:
        raise ContractError("invalid_traceparent")
    trace_id, parent_id, _flags = match.groups()
    if trace_id == "0" * 32 or parent_id == "0" * 16:
        raise ContractError("invalid_traceparent")
    return value


def read_payload(version, payload):
    if type(version) is not int or version not in {1, 2}:
        raise ContractError("unsupported_payload_version")
    expected = (
        {"dataset_id", "limit"}
        if version == 1
        else {"dataset_id", "max_rows", "columns"}
    )
    payload = exact_object(payload, expected)
    dataset = payload["dataset_id"]
    if type(dataset) is not str or dataset not in DATASETS:
        raise ContractError("invalid_dataset_id")
    rows = payload["limit"] if version == 1 else payload["max_rows"]
    # bool là lớp con của int trong Python; kiểm tra kiểu chính xác.
    if type(rows) is not int or not 1 <= rows <= 100:
        raise ContractError("invalid_max_rows")
    columns = ["day", "total_vnd"] if version == 1 else payload["columns"]
    if type(columns) is not list or not 1 <= len(columns) <= 3:
        raise ContractError("invalid_columns")
    if any(type(column) is not str or column not in COLUMNS for column in columns):
        raise ContractError("invalid_columns")
    if len(set(columns)) != len(columns):
        raise ContractError("duplicate_columns")
    return PreviewRequest(dataset, rows, tuple(columns))


def decode_message(raw: bytes) -> DecodedJob:
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise ContractError("invalid_body_size_or_type")
    try:
        document = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=object_without_duplicates,
            parse_int=small_integer,
            parse_float=reject_non_integer_number,
            parse_constant=reject_non_integer_number,
        )
    except ContractError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ContractError("invalid_json") from exc

    check_shape(document)
    if type(document) is not dict:
        raise ContractError("envelope_must_be_object")
    version = document.get("envelope_version")
    if type(version) is not int or version != 1:
        raise ContractError("unsupported_envelope_version")
    document = exact_object(document, ENVELOPE_KEYS)
    if document["job_type"] != "report.preview":
        raise ContractError("unsupported_job_type")
    return DecodedJob(
        job_id=valid_job_id(document["job_id"]),
        job_type="report.preview",
        source_payload_version=document["payload_version"],
        created_at=utc_datetime(document["created_at"]),
        traceparent=read_traceparent(document["trace_context"]),
        request=read_payload(document["payload_version"], document["payload"]),
    )


def encode_message(document: dict) -> bytes:
    # Đầu vào là dữ liệu cục bộ, không phải đối tượng request/ORM.
    try:
        raw = json.dumps(
            document,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError) as exc:
        raise ContractError("not_json_serializable") from exc
    decode_message(raw)  # Kiểm tra cùng hợp đồng trước ranh giới gửi.
    return raw
```

Đoạn mã dùng cú pháp chú thích kiểu của Python 3.10 trở lên. Nó không tạo luồng nền, không khởi động consumer và không có thao tác gửi thông điệp.

### Vì sao có cả kiểm tra JSON và kiểm tra nghiệp vụ?

`json.loads()` có thể đọc thành công `[]`, `null`, một chuỗi hoặc một đối tượng sai trường. Chúng đều là JSON nhưng không phải thông điệp của hợp đồng này. Tương tự, `max_rows: true` là dữ liệu JSON hợp lệ nhưng không phải số dòng hợp lệ.

Các hook của parser xử lý những trường hợp dễ bị bỏ qua: khóa trùng, số quá dài, số thực hoặc hằng đặc biệt. Giới hạn cấu trúc sau khi giải mã không ngăn parser nhìn thấy dữ liệu lồng sâu trước đó; vì vậy phải giới hạn byte trước, bắt lỗi đệ quy và vẫn cần giới hạn body tại cổng nhận/broker khi tích hợp thật. Đây không phải cơ chế bảo vệ tổng quát cho mọi nguồn dữ liệu độc hại.

Bộ giải mã trả thời gian có múi giờ UTC và payload đã chuẩn hóa, nhưng giữ `source_payload_version` để quan sát quá trình chuyển đổi. Nó không suy ra rằng thông điệp còn hạn chỉ vì `created_at` đúng định dạng. Nếu có thời hạn xử lý, phải định nghĩa trường và chính sách riêng, kể cả cách xử lý lệch đồng hồ.

## 7. Sản phẩm mẫu: đi qua ranh giới bytes mà không gửi tác vụ

Kịch bản đầu-cuối: producer giả lập tạo yêu cầu xem trước 20 dòng của `fixture_sales_01`, chỉ lấy `day` và `total_vnd`. Sản phẩm là cặp hàm mã hóa/giải mã ở phần 6 cùng fixture và kiểm chứng vòng đi-về dưới đây; ghép hai khối Python theo thứ tự thành một tệp minh họa độc lập, không thêm broker hay handler. Tên biến `fixture_text` nhấn mạnh đây là dữ liệu kiểm thử cục bộ, không phải một thông điệp đã được gửi.

```python
fixture_text = """
{
  "envelope_version": 1,
  "job_id": "2868eec3-99b0-4cdd-b33e-1940178fb502",
  "job_type": "report.preview",
  "payload_version": 2,
  "created_at": "2025-03-01T08:15:00Z",
  "trace_context": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "payload": {
    "dataset_id": "fixture_sales_01",
    "max_rows": 20,
    "columns": ["day", "total_vnd"]
  }
}
"""

# Phía nhận giả lập: không có broker hoặc handler nghiệp vụ.
received = decode_message(fixture_text.encode("utf-8"))
assert received.request.max_rows == 20
assert received.request.columns == ("day", "total_vnd")
assert received.source_payload_version == 2

# Phía tạo dữ liệu giả lập: cùng một hợp đồng mã hóa/giải mã.
local_document = json.loads(fixture_text)
wire_bytes = encode_message(local_document)
roundtrip = decode_message(wire_bytes)
assert roundtrip == received
```

Đầu ra dự kiến là một `DecodedJob` có `job_id` đúng như fixture, `job_type="report.preview"`, `source_payload_version=2`, thời gian UTC `2025-03-01T08:15:00+00:00`, traceparent giữ nguyên và `request=PreviewRequest("fixture_sales_01", 20, ("day", "total_vnd"))`. Chương trình không in gì khi mọi kỳ vọng đạt; kết quả cần quan sát là hai DTO bằng nhau, không phải báo cáo đã được tạo.

Ba lựa chọn thiết kế quyết định kết quả:

1. **Dữ liệu thay cho đối tượng sống:** `dataset_id` và tên cột đều thuộc tập fixture hữu hạn nên mã hóa được, không kéo theo request, phiên ORM hoặc quyền truy cập ngầm.
2. **Chuẩn hóa sau kiểm tra phiên bản:** DTO dùng tuple cột cố định và giữ phiên bản nguồn; bộ xử lý tương lai không cần tự đoán payload thuộc phiên bản nào.
3. **Một hợp đồng cho hai phía:** `encode_message` gọi lại decoder trước khi trả bytes, còn consumer vẫn kiểm tra độc lập vì dữ liệu đến không mặc nhiên đáng tin. So sánh DTO thay cho bytes tránh phụ thuộc khoảng trắng JSON.

**Nhánh biên:** Nếu thay riêng `max_rows` bằng `true`, JSON vẫn đọc được nhưng `read_payload` trả `invalid_max_rows` vì boolean không phải số dòng. Không có DTO được trả và không có handler được gọi; adapter tích hợp sẽ phân loại lỗi hợp đồng thay vì thử lại vô hạn. Nếu chỉ bỏ trace nguồn bằng `trace_context: null`, dữ liệu vẫn hợp lệ và DTO có `traceparent=None`; đó không phải lỗi nghiệp vụ.

Đây là mã minh họa để người học đọc hoặc chạy trong môi trường thực hành riêng, không phải kết quả đã được thực thi trong bài. Các `assert` nêu kỳ vọng cho fixture hợp lệ; không có tác vụ thật nào cần được khởi chạy để kiểm tra hợp đồng.

`wire_bytes` có thể khác về khoảng trắng so với chuỗi ban đầu nhưng biểu diễn cùng dữ liệu. Không dùng sự trùng khớp byte của JSON làm định nghĩa duy nhất cho “cùng công việc”. Thứ tự khóa và cách chèn khoảng trắng có thể thay đổi giữa các bộ mã hóa.

Nếu dùng chữ ký hoặc hàm băm để kiểm tra toàn vẹn, cần một quy tắc canonicalization riêng và quản lý khóa phù hợp. `sort_keys=True` tự nó không phải lời giải đầy đủ cho mọi hợp đồng ký JSON. `job_id`, trace context và timestamp cũng không mặc nhiên là khóa chống lặp nghiệp vụ.

## 8. Gắn vào API và worker mà không làm mờ trách nhiệm

Khi đưa hợp đồng vào ứng dụng thật, nên giữ ba lớp tách biệt:

1. **Lớp ứng dụng tạo việc:** kiểm tra quyền người gọi, quyết định nghiệp vụ, cấp `job_id`, lưu trạng thái cần thiết và tạo dữ liệu payload.
2. **Lớp vận chuyển:** mã hóa, đặt content type phù hợp, gửi/nhận body và quản lý xác nhận theo broker. Nếu context đặt ở header thay vì body, phải chọn một nguồn có thẩm quyền rõ ràng.
3. **Lớp worker:** kiểm tra hợp đồng, trích xuất trace context, tạo span xử lý, kiểm tra trạng thái/quyền ở phía worker khi cần rồi mới chuyển DTO cho bộ xử lý đã đăng ký.

`job_type` chỉ cho phép chọn trong registry do ứng dụng kiểm soát. Ví dụ này chỉ có một loại nên decoder đã trả `PreviewRequest`; không cần bất kỳ cơ chế `getattr`, `importlib` hoặc `eval` nào từ dữ liệu nhận được.

Nếu API vừa ghi cơ sở dữ liệu vừa gửi hàng đợi, có thể xảy ra tình huống ghi thành công nhưng chưa gửi, hoặc gửi thành công nhưng chưa ghi xong. Hợp đồng JSON không giải quyết tính nguyên tử đó. Một thiết kế outbox có thể lưu bản ghi nghiệp vụ và dữ liệu công việc trong cùng giao dịch, rồi có tiến trình chuyển tiếp riêng. Tiến trình chuyển tiếp vẫn phải giữ `job_id`, hỗ trợ giao lặp và dùng hợp đồng đã công bố.

Thông điệp chứa `dataset_id` cũng chưa cấp quyền đọc bộ dữ liệu. Worker cần phạm vi dữ liệu tin cậy và kiểm tra quyền thích hợp. Không tin một trường như `is_admin: true` do producer không được xác thực tự gửi. Nếu hệ thống nhiều khách hàng cần tenant ID, phải thiết kế thêm cách ràng buộc tenant với danh tính nguồn gửi; không chỉ thêm trường rồi coi như đã cách ly.

## 9. Lỗi hợp đồng, retry và quan sát

Không phải mọi lỗi đều được cải thiện bằng cách đưa lại đúng thông điệp vào cùng hàng đợi.

| Tình huống | Cách phân loại | Hướng xử lý ở lớp tích hợp |
|---|---|---|
| UTF-8/JSON lỗi, khóa trùng, quá giới hạn | Lỗi thông điệp | Cách ly theo chính sách, không lặp vô hạn |
| `payload_version` chưa được hỗ trợ | Consumer chưa hiểu hợp đồng | Cách ly có thể phục hồi, cảnh báo và kiểm tra thứ tự triển khai |
| Sai kiểu, thiếu trường, `max_rows` ngoài miền | Lỗi hợp đồng hoặc dữ liệu | Ghi mã lỗi, xử lý nguồn tạo dữ liệu |
| Kết nối cơ sở dữ liệu tạm gián đoạn sau khi giải mã | Lỗi hạ tầng có thể hồi phục | Retry hữu hạn với backoff theo chính sách |
| Bản ghi được tham chiếu đã bị xóa | Lỗi trạng thái nghiệp vụ | Không mặc định retry; áp dụng quy tắc sản phẩm |
| Cùng việc đã hoàn thành nhưng được giao lại | Giao lặp | Dựa trên trạng thái bền vững để không tạo hiệu ứng lần hai |

Bộ giải mã chỉ ném `ContractError` với mã lỗi. Nó không tự ACK, NACK, xóa thông điệp hoặc chuyển hàng đợi. Các thao tác đó phụ thuộc broker và thuộc adapter tích hợp. Không xác nhận thành công trước khi đã hoàn tất hiệu ứng nghiệp vụ và trạng thái cần giữ bền vững theo thiết kế.

Log thường cần các trường có cấu trúc: `job_id`, `job_type`, `payload_version`, mã lỗi, số lần thử và trace/span ID do hệ thống tracing đang quản lý. Với thông điệp chưa qua kiểm tra, không giả định `job_id` bên trong đã đáng tin cậy; có thể dùng ID giao nhận của adapter để tìm lại bản ghi cách ly. Không ghi toàn bộ body vào log theo mặc định.

Không dùng `job_id` hay trace ID làm nhãn của metric tổng hợp vì số giá trị có thể tăng rất lớn. Metric nên gom theo tập giá trị hữu hạn như loại việc, phiên bản được hỗ trợ và mã lỗi; ID cụ thể để trong log hoặc trace. Kho lưu thông điệp cách ly cần quyền truy cập và thời hạn lưu, ngay cả khi fixture của bài không có dữ liệu nhạy cảm.

Mỗi lần xử lý lại cần span và `attempt_id` mới; `job_id` và ý nghĩa payload vẫn giữ nguyên. Nếu một lần phát lại có ngữ cảnh gửi mới, phải áp dụng chính sách propagation đã chọn, không thay trace ID bằng `job_id` để cố “nối” hoạt động. Số lần thử thuộc metadata vận hành đáng tin cậy hoặc trạng thái bền vững, không dựa hoàn toàn vào một số tự khai trong payload.

## 10. Triển khai thay đổi khi hàng đợi chưa rỗng

Một trình tự an toàn cho chuyển từ payload 1 sang 2:

1. Công bố schema 2 cùng quy tắc đọc schema 1 và dữ liệu mẫu của cả hai.
2. Triển khai consumer đọc được cả 1 và 2, chuẩn hóa về cùng DTO. Giữ producer vẫn gửi 1 trong giai đoạn này.
3. Kiểm tra các nhóm worker, tiến trình chạy cũ và công cụ phát lại đều có khả năng đọc 2.
4. Mới chuyển producer sang gửi 2; theo dõi số thông điệp nhận theo phiên bản và lỗi không hỗ trợ.
5. Chỉ bỏ đọc 1 khi không còn thông điệp cũ có thể hợp lệ quay lại: hàng đợi, lịch retry, lưu trữ và vùng cách ly đều đã được xét đến.

Triển khai producer mới trước consumer mới có thể khiến thông điệp hợp lệ bị cách ly hàng loạt. Rollback consumer cũng cần tính đến việc producer đã bắt đầu tạo schema 2; không quay về bản chỉ hiểu schema 1 trong khi hàng đợi vẫn có schema 2 mà không có kế hoạch xử lý.

Không sửa ý nghĩa của một phiên bản đã phát hành. Chẳng hạn, không lặng lẽ biến `max_rows` từ “số dòng tối đa” thành “kích thước mỗi trang” mà vẫn giữ phiên bản 2. Một thay đổi tên, đơn vị, trường bắt buộc, miền giá trị hoặc mặc định có thể làm thay đổi kết quả nghiệp vụ dù JSON vẫn đọc được.

Tránh ghi đè thông điệp gốc khi upcast. Giữ được phiên bản nguồn và nguồn gốc bản phát lại giúp điều tra lỗi, còn bộ xử lý nghiệp vụ chỉ cần DTO đã chuẩn hóa. Việc sửa thông điệp trong vùng cách ly để phát lại phải là quy trình có kiểm soát, không phải hành vi tự động của decoder.

## 11. Kiểm thử hợp đồng mà không chạy nghiệp vụ

Có thể kiểm thử hoàn toàn bằng các fixture JSON phiên bản 1 và 2 ở trên. Không cần broker, dịch vụ ngoài hay bộ xử lý báo cáo để xác minh các kỳ vọng sau.

| Biến thể từ fixture | Kỳ vọng |
|---|---|
| V2 nguyên bản | DTO có 20 dòng, các cột `day`, `total_vnd` |
| V1 nguyên bản | DTO có 10 dòng, hai cột mặc định, phiên bản nguồn vẫn là 1 |
| V2 đổi `max_rows` thành `true` | `invalid_max_rows` |
| V2 bỏ `columns` hoặc thêm trường lạ | `unexpected_fields` |
| Giữ payload V1 nhưng khai báo phiên bản 2 | `unexpected_fields` |
| Đổi `payload_version` thành 3 | `unsupported_payload_version` |
| Đổi `envelope_version` thành 2 | `unsupported_envelope_version` |
| Đặt `job_type` thành tên hàm bất kỳ | `unsupported_job_type`, không có hàm nào được gọi |
| Hai khóa `job_id` trong JSON dạng văn bản | `duplicate_json_key` |
| Đổi `max_rows` thành `20.0` hoặc `NaN` | `non_integer_number` |
| Đổi `trace_context` thành `null` | Hợp lệ, chưa có traceparent nguồn |
| Thay trace ID trong `traceparent` bằng 32 số `0` | `invalid_traceparent` |
| Dùng bytes không giải mã được bằng UTF-8 | `invalid_json` |
| Body dài 16.385 byte | `invalid_body_size_or_type` trước khi parse |
| JSON trong giới hạn byte nhưng vượt độ sâu/số nút | Từ chối do giới hạn cấu trúc, hoặc lỗi parse nếu parser đã chạm giới hạn đệ quy |

Muốn kiểm tra khóa trùng, phải sửa văn bản JSON hoặc bytes gốc. Tạo `dict` Python với cùng khóa hai lần sẽ làm mất dấu bản trùng trước khi bộ giải mã được thử.

Ngoài kiểm thử decoder, cần kiểm thử hợp đồng giữa producer và consumer: fixture do producer tạo phải được mọi consumer đang còn được hỗ trợ đọc đúng nghĩa. Một bộ kiểm thử chỉ dùng producer và consumer mới nhất chưa chứng minh hệ thống an toàn trong lúc triển khai cuốn chiếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gửi ORM model hoặc `datetime` trực tiếp rồi dùng `default=str` cho mọi kiểu | Chuỗi tạo ra không có quy ước ổn định; consumer mất kiểu và có thể nhận dữ liệu thừa | Chỉ chọn ID và trường cho phép; thời gian chuyển rõ sang chuỗi UTC đúng hợp đồng rồi kiểm tra lại |
| Coi `json.loads()` thành công là thông điệp hợp lệ | `[]`, thiếu trường hoặc `max_rows: true` vẫn là JSON nhưng không có nghĩa nghiệp vụ cần thiết | Kiểm tra phần bao, phiên bản, tập trường và kiểu chính xác; `type(rows) is int` thay cho chỉ `isinstance(rows, int)` |
| Tạo `job_id` mới mỗi lần nhận lại, hoặc dùng trace ID để chống lặp | Mất liên kết công việc và có thể tạo hiệu ứng lần hai; nhiều công việc còn có thể chung trace | Giữ `job_id` của việc gốc, tạo `attempt_id`/span mới, dùng trạng thái hoặc ràng buộc lũy đẳng bền vững |
| Gửi cả HTTP headers để “giữ trace” và ghi cả body vào log | Có thể làm lộ cookie/token hoặc dữ liệu nhạy cảm; trace context không cấp quyền | Chỉ truyền `trace_context` đã cho phép, không có secret; log ID đã kiểm tra và mã lỗi thay cho body |
| Payload mang `limit` nhưng khai báo phiên bản 2, consumer thử đọc như phiên bản 1 | Che lỗi producer và làm ý nghĩa hợp đồng phụ thuộc phỏng đoán | Đọc đúng phiên bản công bố; V2 sai tập trường phải trả `unexpected_fields`, không fallback âm thầm |
| Producer gửi phiên bản mới khi một nhóm consumer vẫn chỉ đọc bản cũ | Thông điệp hợp lệ bị cách ly; rollback thiếu kế hoạch còn kéo dài sự cố | Triển khai consumer đọc cả hai trước, kiểm tra toàn bộ nhóm worker và công cụ phát lại rồi mới đổi producer |
| Retry mọi `ContractError`, hoặc ACK ngay sau khi parse | Cùng dữ liệu sai bị lặp mãi; ACK sớm có thể làm mất việc nếu nghiệp vụ hỏng | Adapter phân loại/cách ly lỗi hợp đồng, retry hữu hạn lỗi tạm thời và chỉ xác nhận theo thiết kế hiệu ứng bền vững |

## Bài thực hành

Các bài độc lập, chỉ yêu cầu suy luận trên dữ liệu giả lập và viết kết quả dự kiến; không gửi thông điệp, khởi động worker hoặc thực thi nghiệp vụ.

1. **Chuẩn hóa bản cũ:** Cho `payload_version=1` và payload `{"dataset_id":"fixture_sales_02","limit":10}`, các trường phần bao khác hợp lệ. Viết giá trị ba trường của `PreviewRequest` và phiên bản nguồn cần giữ trong `DecodedJob`.
2. **Kiểm tra biên V2:** Cho phần bao hợp lệ và payload gốc `{"dataset_id":"fixture_sales_01","max_rows":20,"columns":["day","total_vnd"]}`. Xét ba biến thể riêng biệt: A đổi `max_rows` thành `true`; B bỏ `columns`; C đổi `columns` thành `["day","day"]`. Lập bảng mã lỗi đầu tiên cho từng biến thể và giải thích vì sao JSON đọc được nhưng không có DTO hợp lệ.
3. **Giao lặp có trạng thái:** Một việc có `job_id="2868eec3-99b0-4cdd-b33e-1940178fb502"` được giao bằng hai mã giao nhận giả lập `delivery-fixture-01` và `delivery-fixture-02`. Lần đầu đã hoàn tất và lưu trạng thái bền vững trước khi bị giao lại; trace nguồn là `null`. Viết hai bản ghi quan sát dạng dữ liệu gồm `job_id`, mã giao nhận, `attempt_id` và kết quả; nêu quyết định về hiệu ứng nghiệp vụ ở lần hai và quy tắc span ID. Không cần tạo trace ID thực hay gọi tracing SDK.
4. **Thiết kế nâng phiên bản:** Nghiệp vụ xác nhận payload 1/2 không tính dòng tổng, còn phiên bản mới phải có `include_totals` kiểu boolean bắt buộc bên cạnh các trường V2. Hợp đồng vẫn từ chối trường lạ. Viết một payload V3 giả lập đầy đủ, quy tắc chuẩn hóa từ 1/2/3 và kế hoạch chuyển producer/consumer. Nêu điều kiện bỏ hỗ trợ V1 và cách tránh rollback về consumer không đọc được V3. Đây là đề xuất dữ liệu, không sửa hay chạy decoder ở phần 6.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `PreviewRequest(dataset_id="fixture_sales_02", max_rows=10, columns=("day", "total_vnd"))`, giữ `source_payload_version=1`. Hai cột là mặc định đã công bố của V1; chuẩn hóa không được đổi bộ dữ liệu hoặc che mất nguồn gốc phiên bản.
2. A: `invalid_max_rows` vì boolean bị loại bởi kiểm tra kiểu chính xác. B: `unexpected_fields` vì V2 bắt buộc có đúng tập trường, chưa tới bước kiểm tra giá trị cột. C: `duplicate_columns` vì tên cột đều hợp lệ nhưng bị lặp. Cú pháp JSON không bảo đảm ý nghĩa hợp đồng ở bất kỳ trường hợp nào.
3. Có thể ghi hai đối tượng dữ liệu sau; mã lần thử chỉ là nhãn fixture:

   ```json
   [
     {
       "job_id": "2868eec3-99b0-4cdd-b33e-1940178fb502",
       "delivery_id": "delivery-fixture-01",
       "attempt_id": "attempt-fixture-01",
       "result": "completed"
     },
     {
       "job_id": "2868eec3-99b0-4cdd-b33e-1940178fb502",
       "delivery_id": "delivery-fixture-02",
       "attempt_id": "attempt-fixture-02",
       "result": "already_completed"
     }
   ]
   ```

   Lần hai không áp dụng lại hiệu ứng vì trạng thái bền vững cho biết việc đã hoàn thành. Nếu tạo span quan sát cho lần nhận này thì dùng span ID mới; không tái dùng span của lần đầu. Trace nguồn `null` được xử lý theo chính sách bắt đầu trace mới, không biến `job_id` thành trace ID. Ví dụ dựa trên trạng thái hoàn tất đã cho, không tuyên bố hai bản ghi log tự giải quyết tranh chấp giữa nhiều worker.
4. Một payload V3 là `{"dataset_id":"fixture_sales_01","max_rows":20,"columns":["day","total_vnd"],"include_totals":true}` với `payload_version=3` ở phần bao. DTO mới bổ sung `include_totals`: V1 upcast `limit`, giữ hai cột mặc định và đặt `false`; V2 giữ các trường cũ và đặt `false`; V3 kiểm tra boolean bắt buộc rồi giữ giá trị. Giá trị `false` có căn cứ từ quyết định nghiệp vụ, không phải consumer tự đoán. Triển khai consumer đọc 1/2/3 trước, xác nhận mọi nhóm và công cụ phát lại đọc 3, sau đó đổi producer và theo dõi lỗi. Chỉ bỏ V1 khi hàng đợi, lịch retry, lưu trữ và vùng cách ly không còn bản V1 có thể hợp lệ quay lại. Bản rollback phải vẫn đọc V3; đổi producer về V2 không làm những thông điệp V3 đã tồn tại tự biến mất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thông điệp tuần tự hóa được vẫn có thể không được phép chạy?
2. Tại sao giữ `job_id` khi thử lại nhưng không tái sử dụng span ID của lần xử lý trước?
3. Một `traceparent` hợp lệ có cờ sampled có chứng minh người gửi được quyền đọc bộ dữ liệu không?
4. `max_rows: -1` và cơ sở dữ liệu tạm mất kết nối sau khi giải mã khác nhau thế nào về hướng retry?
5. Vì sao fixture khóa JSON trùng phải được giữ ở dạng văn bản/bytes thay vì tạo `dict` Python trước?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Tuần tự hóa chỉ chứng minh có thể biểu diễn dữ liệu. Còn phải kiểm tra schema, miền giá trị, danh tính nguồn gửi, quyền truy cập và trạng thái nghiệp vụ; hợp đồng JSON không thay thế các lớp này.
2. `job_id` theo công việc logic còn span theo một thao tác cụ thể. Lần thử mới vẫn là việc cũ nhưng là thao tác mới, nên cần span và `attempt_id` mới để không nhập nhằng lịch sử xử lý.
3. Không. Trace context và cờ sampled phục vụ truy vết, có thể do bên gửi chọn; xác thực và cấp quyền phải dựa trên cơ chế tin cậy riêng. Cờ đó không phải chứng từ quyền hạn.
4. Số dòng âm vi phạm miền dữ liệu nên giao lại cùng bytes không tự sửa được; cần phân loại/cách ly theo chính sách. Mất kết nối có thể hồi phục nên có thể retry hữu hạn với backoff, vẫn phải bảo vệ hiệu ứng lặp.
5. `dict` không giữ hai giá trị độc lập cho cùng khóa, nên dấu vết lỗi đã mất trước lúc thử decoder. Văn bản/bytes gốc cho phép `object_pairs_hook` nhận danh sách cặp và phát hiện `duplicate_json_key`.

</details>

## Checklist trước khi xuất bản

- [ ] Phần bao chỉ chứa dữ liệu JSON được cho phép, không chứa request/ORM, mã thực thi, cookie hoặc token.
- [ ] `job_id` giữ nguyên qua giao lặp; mã giao nhận, lần thử và span không bị đồng nhất với mã công việc.
- [ ] Cả phía tạo và phía nhận đều kiểm tra giới hạn 16.384 byte cùng giới hạn cấu trúc đã công bố.
- [ ] Fixture xác nhận khóa trùng, boolean thay số dòng, số thực, trường thiếu/lạ và phiên bản chưa hỗ trợ đều bị từ chối đúng mã lỗi.
- [ ] Trace context giả lập hỗ trợ cả `null` và `traceparent` hợp lệ; trace ID/parent ID toàn số `0` đều bị loại và không có quyết định cấp quyền dựa vào trace.
- [ ] V1 chuyển đúng `limit` và cột mặc định; V2 yêu cầu `columns`, không dùng fallback đoán phiên bản.
- [ ] Kết quả vòng đi-về được đối chiếu theo DTO và phiên bản nguồn, không phụ thuộc khoảng trắng hay thứ tự khóa JSON.
- [ ] Adapter có chính sách riêng cho lỗi hợp đồng và lỗi tạm thời; không ACK chỉ vì giải mã thành công.
- [ ] Thiết kế lũy đẳng dùng trạng thái bền vững; log không chứa toàn bộ body và metric không dùng ID có số giá trị tăng không giới hạn.
- [ ] Kế hoạch nâng/rollback xét consumer cũ, hàng đợi, retry, lưu trữ và vùng cách ly trước khi bỏ một phiên bản.
- [ ] Mọi ví dụ vẫn là fixture cục bộ: không kết nối broker, phát tác vụ, đọc dữ liệu thật hoặc gọi handler nghiệp vụ.

## Kết luận

Một thông điệp nền tốt không mang theo đối tượng của request mà mang một hợp đồng dữ liệu nhỏ, rõ và có thể kiểm tra. `job_id` nối trạng thái của công việc qua các lần thử; trace context nối những thao tác có quan hệ nhân quả; phiên bản payload cho phép producer và consumer tiến hóa không cùng nhịp. Tuần tự hóa được mới là điều kiện đầu tiên. Giới hạn dữ liệu, kiểm tra ý nghĩa, kế hoạch tương thích và xử lý giao lặp mới giúp hợp đồng đó đứng vững trong ứng dụng Python thực tế.

## Tài liệu tham khảo

- [Python — json: JSON encoder and decoder](https://docs.python.org/3/library/json.html)
  Tra cứu `object_pairs_hook`, `parse_int`, `parse_float`, `parse_constant`, `allow_nan` và các lưu ý về dữ liệu đầu vào không tin cậy.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
  Tra cứu cấu trúc, kiểm tra hợp lệ và ý nghĩa của `traceparent`, trace ID, parent ID và trace flags; đối chiếu với tập con phiên bản `00` trong ví dụ.
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
  Tra cứu cơ chế inject/extract để truyền ngữ cảnh qua ranh giới tiến trình và phân biệt trace context với baggage.
