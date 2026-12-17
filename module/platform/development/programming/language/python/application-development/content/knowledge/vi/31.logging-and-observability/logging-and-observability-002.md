# Log có cấu trúc, ngữ cảnh nghiệp vụ, request ID và correlation ID để liên kết sự kiện giữa các thành phần

> **Trọng tâm bài học:** Thiết kế sự kiện log có schema, ngữ cảnh nghiệp vụ và các ID đủ để nối luồng API → worker trong fixture Python ngoại tuyến. **Nguyên tắc cốt lõi:** Chỉ xuất trường trong allowlist, giữ hoặc đổi ID theo đúng phạm vi và luôn khôi phục context khi rời ranh giới xử lý, kể cả khi có ngoại lệ.

## Mục tiêu học tập

- Phân biệt log JSON có trường truy vấn được với thông báo tự do đặt trong JSON.
- Thiết kế hợp đồng trường có kiểu, đơn vị, giá trị `null` và danh mục sự kiện hữu hạn.
- Phân biệt phạm vi request, correlation, operation, job và parent request trong chuỗi sự kiện tổng hợp.
- Áp dụng `ContextVar`, token và `finally` để mô tả bind/reset đúng vòng đời, kể cả context lồng nhau.
- Đối chiếu đầu ra fixture theo allowlist, quan hệ ID, số lần thử và trường hợp thiếu context mà không chạy mã bài học.
- Giải thích giới hạn của log khi suy luận quan hệ nhân quả, kết quả nghiệp vụ và số công việc duy nhất.

Khi một ứng dụng Python lớn dần từ công cụ dòng lệnh thành API và tác vụ nền, một thao tác của người dùng có thể đi qua nhiều hàm, nhiều tiến trình và nhiều lần thử. Dòng log `xử lý thành công` không cho biết thành công ở bước nào, thuộc lần gọi nào hoặc liên quan đến công việc nào. Gắn thêm thật nhiều chuỗi mô tả cũng không giải quyết được nếu mỗi thành phần đặt tên và định dạng khác nhau.

Bài này xây dựng một hợp đồng log nhỏ: sự kiện có tên ổn định, trường dữ liệu có kiểu rõ ràng, ngữ cảnh được gắn đúng vòng đời và các ID có phạm vi xác định. Mục tiêu là nối được một chuỗi xử lý mà không đưa dữ liệu nhạy cảm vào log.

**Phạm vi ví dụ:** Python 3.12, chỉ dùng thư viện chuẩn. Mọi tên dịch vụ, ID, số lượng và lỗi trong bài đều là dữ liệu tổng hợp do fixture sở hữu. Mã chỉ mô tả các hàm làm việc trong bộ nhớ, không có lệnh chạy, máy chủ, HTTP client, cơ sở dữ liệu, hàng đợi thật hay bộ xuất log ra mạng. Không thay ID mẫu bằng ID thật hoặc đưa nội dung yêu cầu thực tế vào ví dụ.

## Từ một thông báo đến một sự kiện có hợp đồng

Giả sử ứng dụng tạo báo cáo gồm ba mục dữ liệu giả. Thành phần API chuẩn bị một thông điệp cho worker. Worker xử lý thông điệp và ghi kết quả. Dạng văn bản tự do có thể là:

```text
Đã nhận yêu cầu
Đã chuẩn bị công việc
Bắt đầu xử lý
Xong 3 mục
```

Nếu hai báo cáo chạy xen kẽ, không thể biết dòng cuối thuộc yêu cầu nào. Một sự kiện có cấu trúc tách phần nhận dạng sự kiện khỏi giá trị thay đổi:

```json
{"schema_version":1,"ts_utc":"2030-01-01T00:00:00.000Z","severity":"INFO","service":"offline-report-fixture","event_name":"report.job.completed","component":"worker","correlation_id":"corr-fixture-0001","operation_id":"op-fixture-0001","request_id":null,"job_id":"job-fixture-0001","parent_request_id":"req-fixture-0001","attempt":1,"outcome":"success","item_count":3,"duration_ms":4,"error_code":null}
```

Đây là **bản ghi minh họa**, không phải kết quả đo hoặc log đã được thực thi. Thời gian và độ trễ được chọn để đọc ví dụ.

Có cấu trúc không chỉ có nghĩa là đặt một chuỗi vào JSON. Nếu toàn bộ thông tin vẫn nằm trong `message: "job job-fixture-0001 mất 4 ms"`, công cụ truy vấn vẫn phải tách chuỗi. Trong hợp đồng trên:

- `event_name` nói sự kiện gì đã xảy ra; giá trị không chứa ID hoặc số lượng.
- `component` nói thành phần nào phát sự kiện.
- `outcome` nói kết quả tại ranh giới đang xét.
- `item_count` là số nguyên, không phải chuỗi `"3 mục"`.
- `duration_ms` có đơn vị được ghi ngay trong tên.
- Các ID là khóa nối, không phải nội dung mô tả.

Một dòng tương ứng với một JSON object là lựa chọn tuần tự hóa của bài. Không thụt dòng nhiều tầng khi xuất từng sự kiện, vì dấu xuống dòng vật lý là ranh giới bản ghi. Dùng bộ mã hóa JSON thay vì tự ghép dấu ngoặc và dấu nháy. `json.dumps()` hỗ trợ mã hóa và các tùy chọn phân cách; `allow_nan=False` ngăn xuất các giá trị số không thuộc JSON chuẩn như NaN. [Tài liệu `json` của Python 3.12](https://docs.python.org/3.12/library/json.html#json.dumps)

## Ngữ cảnh nghiệp vụ: đủ để trả lời câu hỏi, không phải bản sao dữ liệu

Ngữ cảnh nghiệp vụ là những dữ kiện cần để hiểu một sự kiện trong luồng xử lý. Với báo cáo tổng hợp này, các câu hỏi đáng trả lời là:

1. Sự kiện thuộc luồng báo cáo nào?
2. API đã chuẩn bị công việc hay worker đã hoàn thành nó?
3. Đây là lần thử thứ mấy của cùng công việc?
4. Có bao nhiêu mục tổng hợp được xử lý và kết quả thuộc nhóm nào?

Không cần tên người dùng, địa chỉ liên hệ, nội dung báo cáo hoặc câu lệnh cơ sở dữ liệu để trả lời những câu hỏi đó. Một ID chỉ nên được ghi nếu chính nó đã được đánh giá là phù hợp cho log. Đổi tên `email` thành `customer_key`, hoặc băm một giá trị cá nhân, không tự biến giá trị ấy thành dữ liệu vô hại.

### Hợp đồng trường của fixture

| Nhóm | Trường | Kiểu và ý nghĩa |
|---|---|---|
| Phiên bản | `schema_version` | Số nguyên `1`; phiên bản hợp đồng, không phải phiên bản Python |
| Thời gian | `ts_utc` | Chuỗi thời gian UTC của lúc tạo bản ghi |
| Phân loại | `severity`, `event_name` | Mức log và tên sự kiện từ danh mục hữu hạn |
| Nguồn | `service`, `component` | Tên dịch vụ cố định; thành phần `api`, `worker` hoặc `cli` |
| Liên kết luồng | `correlation_id` | ID chung của một luồng liên thành phần trong fixture |
| Liên kết nghiệp vụ | `operation_id` | ID của thao tác nghiệp vụ tổng hợp |
| Lần gọi | `request_id` | ID của một lần API xử lý; `null` khi worker không xử lý HTTP request |
| Công việc | `job_id` | ID ổn định của một công việc nền; `null` khi chưa thuộc công việc |
| Nguyên nhân trực tiếp | `parent_request_id` | Lần gọi API đã chuẩn bị công việc; không phải request hiện tại của worker |
| Thử lại | `attempt` | Số nguyên từ 1 đến 3 theo giới hạn riêng của fixture |
| Kết quả | `outcome`, `error_code` | Mã phân loại hữu hạn, không chứa thông điệp lỗi thô |
| Quy mô và chi phí | `item_count`, `duration_ms` | Số nguyên không âm, có giới hạn; có thể `null` nếu chưa có dữ kiện |

Đây là schema tự thiết kế cho bài học, không phải schema chuẩn của OpenTelemetry hoặc một framework web. `null` nghĩa là trường không áp dụng hoặc chưa có dữ kiện tại sự kiện đó; `0` là một giá trị đã biết. Không dùng chuỗi rỗng cho cả hai trường hợp.

### Allowlist thay vì ghi mọi thứ rồi che bớt

Allowlist quy định rõ trường nào được xuất và giá trị nào được chấp nhận. Fixture chỉ có các ID tổng hợp đã liệt kê sẵn. Một khóa ngoài hợp đồng không được tự động đưa vào bản ghi.

Những dữ liệu **không** thuộc hợp đồng gồm mật khẩu, token, cookie, header, chuỗi kết nối, nội dung yêu cầu, kết quả truy vấn, dữ liệu báo cáo, biến môi trường và chuỗi biểu diễn tùy ý của đối tượng. Mã bên dưới cũng không ghi `str(exception)`, traceback hoặc `record.__dict__` nguyên khối. Những nguồn này có thể chứa dữ liệu ngoài dự kiến dù tên sự kiện hoàn toàn vô hại.

Allowlist ở đây là hàng rào dữ liệu trong ví dụ, không phải cơ chế cô lập mã không đáng tin. Mã trong cùng tiến trình vẫn phải tuân thủ API ghi log và quy tắc của ứng dụng. Không xem formatter như một ranh giới bảo mật có thể thay thế kiểm soát truy cập, chính sách lưu trữ và rà soát dữ liệu.

## Đặt phạm vi đúng cho từng loại ID

Tên `request ID` và `correlation ID` không có một ý nghĩa duy nhất trong mọi sản phẩm. Nhóm phát triển cần ghi rõ quy ước của chính mình. Trong bài này, các ID có vai trò khác nhau:

| ID | Phạm vi theo quy ước bài học | Khi nào giữ, khi nào đổi? |
|---|---|---|
| `request_id` | Một lần API xử lý yêu cầu | Giữ trong các hàm của lần gọi đó; lần gọi khác có ID khác |
| `correlation_id` | Chuỗi sự kiện liên quan xuyên API và worker | Giữ khi chuyển công việc sang worker trong cùng luồng |
| `operation_id` | Một thao tác nghiệp vụ tổng hợp | Giữ qua các lần thử của cùng thao tác |
| `job_id` | Một công việc nền cụ thể | Giữ khi thử lại công việc ấy; công việc khác có ID khác |
| `parent_request_id` | Nguồn đã tạo công việc | Giữ như thông tin nguyên nhân, không đổi tên thành request hiện tại |
| `attempt` | Một lần thực hiện của công việc | Tăng khi thử lại, bắt đầu lại từ 1 cho công việc mới |

Một yêu cầu mới từ bên gọi có thể tạo một request ID mới nhưng vẫn thuộc thao tác nghiệp vụ cũ. Hệ thống thực tế phải định nghĩa chính sách nối lại luồng theo nghiệp vụ; không thể suy ra điều đó chỉ từ tên của hai trường ID. Fixture này chỉ có một yêu cầu API cho mỗi luồng để giữ bài tập tập trung.

**ID để quan sát không phải bằng chứng cấp quyền.** Không dùng correlation ID để xác nhận danh tính, cho phép truy cập tài nguyên hoặc chứng minh hai yêu cầu là của cùng một người. Nó cũng không phải khóa chống xử lý trùng: muốn bảo đảm một công việc chỉ có hiệu lực một lần cần thiết kế idempotency và ràng buộc dữ liệu riêng.

Việc hai sự kiện có cùng correlation ID giúp tìm một tập ứng viên liên quan. Nó không chứng minh quan hệ cha con hoặc thứ tự thực thi. Trong ví dụ, `parent_request_id` bổ sung cạnh nguyên nhân từ yêu cầu API sang công việc. Thời gian trên nhiều tiến trình có thể lệch nhau, nên chỉ sắp xếp timestamp không tạo được một thứ tự nhân quả hoàn chỉnh.

### Không đồng nhất correlation ID với trace ID

Tracing bổ sung mô hình span và quan hệ giữa các bước. Correlation ID tùy biến chỉ là một khóa nối theo hợp đồng của ứng dụng. OpenTelemetry định nghĩa các trường `TraceId`, `SpanId` và `TraceFlags` cho liên kết với trace; các trường này là tùy chọn, và khi có `SpanId` thì khuyến nghị có cả `TraceId`. Không gán chuỗi `corr-fixture-0001` vào trường trace chuẩn hoặc tự tạo span giả. [Mô hình dữ liệu log của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/logs/data-model/#trace-context-fields)

Nếu ứng dụng đã có tracing, hãy lấy trace context từ bộ công cụ tracing đúng phiên bản rồi ánh xạ sang hợp đồng log. Bài này không cài SDK, không tạo trace và không truyền dữ liệu ra hệ thống quan sát thật.

## Truyền ngữ cảnh qua các ranh giới

### Trong một lời gọi Python

Truyền tham số `context` tường minh là cách dễ nhìn nhất: hàm nhận gì thì dùng nấy. Cách này phù hợp với miền nghiệp vụ nhỏ và thư viện muốn tránh phụ thuộc vào logging toàn cục.

Khi nhiều tầng hàm cần cùng một ngữ cảnh, `ContextVar` cho phép lưu giá trị theo context hiện hành. Khác với một biến toàn cục chứa “request hiện tại”, nó tránh việc mọi tác vụ cùng ghi đè một ô nhớ dùng chung. Tài liệu Python 3.12 yêu cầu khai báo `ContextVar` ở mức module; `set()` trả token và `reset(token)` khôi phục giá trị trước đó. [Tài liệu `contextvars`](https://docs.python.org/3.12/library/contextvars.html#contextvars.ContextVar)

Quy tắc vòng đời là:

```text
Vào ranh giới xử lý
    → tạo ngữ cảnh bất biến từ fixture tin cậy
    → bind ngữ cảnh
    → phát sự kiện và gọi các hàm con
    → reset trong finally
Ra khỏi ranh giới, kể cả khi có lỗi
```

Dùng `finally` không chỉ để “xóa hết”. Với lời gọi lồng nhau, reset token cần khôi phục đúng ngữ cảnh bên ngoài. Gán `None` sau mỗi hàm sẽ làm mất ngữ cảnh cha.

### Qua tác vụ bất đồng bộ và luồng

Trong Python 3.12, `asyncio` hỗ trợ context variables; khi tạo task mà không truyền `context`, task nhận bản sao context hiện hành. `asyncio.to_thread()` cũng truyền context hiện hành sang hàm chạy trong luồng. Không suy rộng điều này thành mọi executor hoặc mọi thư viện luồng đều tự truyền context. [Tài liệu Task và luồng của Python 3.12](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.Task)

Bản sao context có thể vẫn tham chiếu đến cùng một đối tượng giá trị khả biến. Vì vậy ví dụ dùng dataclass `frozen=True` chỉ chứa chuỗi và số, không đặt một dictionary dùng chung rồi sửa dần. Tác vụ nền sống lâu hơn yêu cầu cũng cần vòng đời ngữ cảnh riêng, thay vì vô tình mang request context cũ mãi về sau.

### Qua tiến trình hoặc thông điệp

Context trong bộ nhớ không phải giao thức truyền liên tiến trình. Phải chọn các trường được phép, đặt chúng vào một envelope rõ ràng, rồi bind một context mới phía nhận. Không tuần tự hóa toàn bộ `Context`, request object hoặc `LogRecord`.

Luồng của fixture:

```text
API: request=req-fixture-0001, correlation=corr-fixture-0001
  │
  └─ envelope trong bộ nhớ:
       correlation_id, operation_id, job_id, parent_request_id
         │
         └─ worker: request=null, job=job-fixture-0001, attempt=1
                      correlation vẫn là corr-fixture-0001
```

Worker không “mượn” request ID của API để giả làm một lần gọi HTTP. Nó ghi `parent_request_id` và `job_id` đúng vai trò. Envelope dưới đây chỉ là một đối tượng bất biến trong bộ nhớ do chính fixture tạo; không có đầu vào từ mạng, không có header tùy chỉnh hoặc thông điệp ngoài quyền sở hữu.

Sơ đồ sau thể hiện hai vòng đời context và nhánh ngoại lệ; cạnh envelope chỉ là chuyển dữ liệu trong bộ nhớ, không phải giao tiếp mạng:

```mermaid
flowchart TD
    A["Fixture tạo context API số 0001"] --> B["Bind context API"]
    B --> C["Ghi accepted trong context API"]
    C --> D["Tạo envelope với ID trong allowlist"]
    D --> M["Ghi prepared trong context API"]
    M --> E["Finally reset context API"]
    E --> F["Worker tạo context mới từ envelope"]
    F --> G["Bind worker và ghi started"]
    G --> H{"Kết quả mô hình?"}
    H -->|Thành công| I["Ghi completed với item_count bằng 3"]
    H -->|Lỗi tạm thời giả định| J["Ghi retry_planned với mã cố định"]
    I --> K["Finally reset context worker"]
    J --> K
    K --> L["Đối chiếu schema và liên kết trong bộ nhớ"]
```

Nhánh lỗi tạm thời là thiết kế sự kiện cho ca riêng ở dưới, không phải nhánh đã được cài trong hàm worker thành công. Cả hai nhánh đều phải trả context về giá trị trước khi bind; kế hoạch thử lại không tự thực hiện một lần thử mới.

## Ví dụ hoàn chỉnh: hợp đồng log từ API đến worker

**Bối cảnh và đầu vào:** Một yêu cầu tổng hợp `req-fixture-0001` chuẩn bị `job-fixture-0001`, cùng `corr-fixture-0001` và `op-fixture-0001`. Worker nhận envelope do fixture tạo, dùng `attempt=1` và xử lý bộ ba mục tổng hợp đã cố định. Không lấy dữ liệu từ bên ngoài.

**Sản phẩm mẫu:** Ghép các khối định nghĩa Python từ mục này đến hết `fixture_contract_example` theo đúng thứ tự thành một mô-đun thư viện chuẩn. Mô-đun không có lệnh gọi ở cấp cao nhất để chạy luồng nghiệp vụ. Đầu ra được đặc tả là bốn bản ghi JSON một dòng trong `StringIO`: accepted → prepared → started → completed; bảng đối chiếu và các assertion bên dưới chỉ rõ giá trị phải có. Đây là kết quả kỳ vọng qua đọc mã, không phải báo cáo đã thực thi fixture.

Trong `logging`, `extra` bổ sung thuộc tính vào `LogRecord`; không dùng khóa trùng thuộc tính có sẵn như `name`, `message` hoặc `levelname`. Ví dụ dùng một thuộc tính riêng `fixture_event`, rồi formatter chỉ xuất các trường xác định. Cấu hình cũng tắt propagation cho logger fixture để không ghi trùng qua root handler. [API `logging` của Python 3.12](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug)

Các khối Python trong phần này nối tiếp nhau thành một ví dụ duy nhất. Chúng chỉ định nghĩa dữ liệu và hàm, không có điểm vào để tự thực thi bài học.

### Ngữ cảnh bất biến và danh mục sự kiện

```python
import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from io import StringIO


# Chỉ các giá trị tổng hợp do fixture sở hữu được chấp nhận.
CORRELATION_IDS = frozenset({"corr-fixture-0001", "corr-fixture-0002"})
OPERATION_IDS = frozenset({"op-fixture-0001", "op-fixture-0002"})
REQUEST_IDS = frozenset({"req-fixture-0001", "req-fixture-0002"})
JOB_IDS = frozenset({"job-fixture-0001", "job-fixture-0002"})

# name -> (level, outcome); outcome không do bên gọi nhập tự do.
EVENTS = {
    "report.request.accepted": (logging.INFO, "accepted"),
    "report.job.prepared": (logging.INFO, "prepared"),
    "report.job.started": (logging.INFO, "started"),
    "report.job.completed": (logging.INFO, "success"),
    "report.job.retry_planned": (logging.WARNING, "retry_planned"),
    "report.job.failed": (logging.ERROR, "failed"),
}
ERROR_CODES = frozenset({None, "fixture_temporary", "fixture_rejected"})


@dataclass(frozen=True)
class LogContext:
    component: str
    correlation_id: str
    operation_id: str
    request_id: str | None = None
    job_id: str | None = None
    parent_request_id: str | None = None
    attempt: int = 1

    def __post_init__(self):
        if self.component not in {"api", "worker", "cli"}:
            raise ValueError("invalid fixture component")
        if self.correlation_id not in CORRELATION_IDS:
            raise ValueError("invalid fixture correlation ID")
        if self.operation_id not in OPERATION_IDS:
            raise ValueError("invalid fixture operation ID")
        for value, allowed in (
            (self.request_id, REQUEST_IDS),
            (self.parent_request_id, REQUEST_IDS),
            (self.job_id, JOB_IDS),
        ):
            if value is not None and value not in allowed:
                raise ValueError("invalid fixture identifier")
        if type(self.attempt) is not int or not 1 <= self.attempt <= 3:
            raise ValueError("invalid fixture attempt")
        if self.component == "api" and self.request_id is None:
            raise ValueError("API fixture needs a request ID")
        if self.component != "api" and self.request_id is not None:
            raise ValueError("request ID belongs to API fixture only")
        if self.component == "worker" and self.job_id is None:
            raise ValueError("worker fixture needs a job ID")


CURRENT_CONTEXT: ContextVar[LogContext | None] = ContextVar(
    "offline_report_context", default=None
)


@contextmanager
def bind_context(context: LogContext):
    token = CURRENT_CONTEXT.set(context)
    try:
        yield
    finally:
        CURRENT_CONTEXT.reset(token)


def check_bounded_int(value: int | None, upper: int):
    # bool là lớp con của int, nhưng không phải số đếm trong schema này.
    if value is not None and (type(value) is not int or not 0 <= value <= upper):
        raise ValueError("invalid fixture numeric field")


@dataclass(frozen=True)
class SafeEvent:
    name: str
    context: LogContext | None
    item_count: int | None = None
    duration_ms: int | None = None
    error_code: str | None = None

    def __post_init__(self):
        if self.name not in EVENTS:
            raise ValueError("unknown fixture event")
        if self.context is not None and type(self.context) is not LogContext:
            raise ValueError("invalid fixture context")
        check_bounded_int(self.item_count, 100_000)
        check_bounded_int(self.duration_ms, 60_000)
        if self.error_code not in ERROR_CODES:
            raise ValueError("unknown fixture error code")
```

Giới hạn `3`, `100_000` và `60_000` là quyết định riêng của bài tập, không phải giới hạn của Python. Kiểm tra membership của ID chỉ bảo đảm giá trị thuộc danh mục tổng hợp; việc gắn đúng cặp operation và correlation vẫn do luồng tạo envelope và các ca đối chiếu chịu trách nhiệm.

### Formatter chỉ xuất allowlist

```python
class FixtureJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        doc = {
            "schema_version": 1,
            "ts_utc": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "severity": record.levelname,
            "service": "offline-report-fixture",
        }
        event = getattr(record, "fixture_event", None)
        if type(event) is not SafeEvent:
            # Không sao chép msg, args, exception hoặc thuộc tính lạ.
            doc["event_name"] = "logging.contract_violation"
            return json.dumps(doc, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":"))

        ctx = event.context
        doc.update({
            "event_name": (
                event.name if ctx is not None else "logging.context_missing"
            ),
            "component": ctx.component if ctx else "unscoped",
            "correlation_id": ctx.correlation_id if ctx else None,
            "operation_id": ctx.operation_id if ctx else None,
            "request_id": ctx.request_id if ctx else None,
            "job_id": ctx.job_id if ctx else None,
            "parent_request_id": ctx.parent_request_id if ctx else None,
            "attempt": ctx.attempt if ctx else None,
            "outcome": EVENTS[event.name][1] if ctx else "unknown",
            "item_count": event.item_count,
            "duration_ms": event.duration_ms,
            "error_code": event.error_code,
        })
        return json.dumps(doc, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":"))


def configure_fixture_logging(stream: StringIO) -> logging.Logger:
    # Chỉ sở hữu namespace fixture này, không thay cấu hình root/server.
    logger = logging.getLogger("offline_report_fixture")
    for previous in list(logger.handlers):
        logger.removeHandler(previous)
        previous.close()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.StreamHandler(stream)
    handler.setFormatter(FixtureJsonFormatter())
    logger.addHandler(handler)
    return logger


def emit_event(
    logger: logging.Logger,
    name: str,
    *,
    item_count: int | None = None,
    duration_ms: int | None = None,
    error_code: str | None = None,
):
    # Chụp ngữ cảnh ngay lúc gọi, không đợi đến lúc formatter xử lý.
    event = SafeEvent(
        name=name,
        context=CURRENT_CONTEXT.get(),
        item_count=item_count,
        duration_ms=duration_ms,
        error_code=error_code,
    )
    level, _ = EVENTS[name]
    logger.log(level, name, extra={"fixture_event": event})
```

Bốn chi tiết thiết kế đáng chú ý:

- Không có `default=str` để âm thầm biến đối tượng không hợp lệ thành chuỗi. Dữ liệu không đúng hợp đồng được phát hiện ở nơi tạo event trong fixture.
- Formatter không gọi `record.getMessage()` và không gắn `exc_info`. Một lời gọi logging ngoài hợp đồng chỉ tạo mã `logging.contract_violation`, không lộ thông điệp gốc.
- Khi thiếu context, sự kiện đổi thành `logging.context_missing`, tránh tạo cảm giác bản ghi nghiệp vụ đã được liên kết đầy đủ. Đây là lỗi chất lượng quan sát cần xử lý, không phải kết quả nghiệp vụ.
- `SafeEvent` giữ ảnh chụp bất biến của context tại thời điểm phát. Nếu sau này có bước đệm log, không đọc `CURRENT_CONTEXT` trong luồng tiêu thụ rồi kỳ vọng đó còn là context của nơi phát.

Ví dụ đặt formatter trực tiếp trên handler trong bộ nhớ. Có thể dùng `LoggerAdapter` hoặc filter để gắn ngữ cảnh trong một thiết kế khác; Logging Cookbook có các cách tiếp cận này. Không cần chồng tất cả cơ chế lên nhau. [Logging Cookbook của Python 3.12](https://docs.python.org/3.12/howto/logging-cookbook.html#adding-contextual-information-to-your-logging-output)

Cấu hình logger là trách nhiệm ở điểm khởi tạo ứng dụng, không phải trong mỗi request. Hàm cấu hình trên chỉ được dùng với logger fixture do bài sở hữu và stream trong bộ nhớ. Không sao chép thao tác gỡ handler vào thư viện, middleware hay logger đang do WSGI/ASGI server quản lý.

### Nối API và worker bằng envelope tổng hợp

Mã sau biểu diễn hai ranh giới trong cùng bộ nhớ để dễ quan sát hợp đồng. API **chuẩn bị** một thông điệp, không tuyên bố đã gửi thành công đến broker. Worker nhận đúng đối tượng fixture ấy rồi tạo ngữ cảnh mới.

```python
@dataclass(frozen=True)
class FixtureEnvelope:
    correlation_id: str
    operation_id: str
    job_id: str
    parent_request_id: str


def prepare_fixture_job(logger: logging.Logger) -> FixtureEnvelope:
    context = LogContext(
        component="api",
        correlation_id="corr-fixture-0001",
        operation_id="op-fixture-0001",
        request_id="req-fixture-0001",
    )
    with bind_context(context):
        emit_event(logger, "report.request.accepted")
        envelope = FixtureEnvelope(
            correlation_id=context.correlation_id,
            operation_id=context.operation_id,
            job_id="job-fixture-0001",
            parent_request_id=context.request_id,
        )
        emit_event(logger, "report.job.prepared")
        return envelope


def consume_fixture_job(
    logger: logging.Logger, envelope: FixtureEnvelope, *, attempt: int = 1
) -> None:
    # FixtureEnvelope chỉ đến từ prepare_fixture_job, không từ nguồn ngoài.
    context = LogContext(
        component="worker",
        correlation_id=envelope.correlation_id,
        operation_id=envelope.operation_id,
        job_id=envelope.job_id,
        parent_request_id=envelope.parent_request_id,
        attempt=attempt,
    )
    with bind_context(context):
        emit_event(logger, "report.job.started")
        fixture_items = ("fixture-item-a", "fixture-item-b", "fixture-item-c")
        # Chỉ tính số phần tử tổng hợp, không log nội dung phần tử.
        emit_event(logger, "report.job.completed", item_count=len(fixture_items))
```

`duration_ms` không được gán trong hàm worker vì ví dụ không đo thời lượng. Nếu cần đo một đoạn xử lý, dùng đồng hồ đơn điệu cho khoảng thời gian và giữ timestamp UTC cho thời điểm sự kiện; không bịa độ trễ từ thời gian trong ví dụ JSON. Không dùng chênh lệch hai timestamp của hai máy để khẳng định độ trễ chính xác.

`FixtureEnvelope` không phải bộ giải mã hay validator thông điệp thật. Nếu đổi sang hàng đợi hoặc lưu trữ ngoài tiến trình, cần hợp đồng tuần tự hóa, kiểm tra kiểu/giới hạn và chính sách nhận dữ liệu ở ranh giới riêng. Không đưa dữ liệu bên ngoài vào các hàm fixture này.

#### Đọc lại chuỗi sự kiện

Từ các lời gọi định nghĩa ở trên, ta kỳ vọng các quan hệ sau, không phụ thuộc vào timestamp cụ thể:

| Sự kiện | Thành phần | Request hiện tại | Job hiện tại | Liên kết giữ nguyên |
|---|---|---|---|---|
| `report.request.accepted` | `api` | `req-fixture-0001` | `null` | correlation và operation số 0001 |
| `report.job.prepared` | `api` | `req-fixture-0001` | `null` | correlation và operation số 0001 |
| `report.job.started` | `worker` | `null` | `job-fixture-0001` | correlation và operation số 0001 |
| `report.job.completed` | `worker` | `null` | `job-fixture-0001` | correlation và operation số 0001 |

Ở worker, `parent_request_id` vẫn là `req-fixture-0001`. Sự kiện `prepared` chưa có `job_id` trong log context vì mẫu API giữ context ở mức request. Nếu cần tìm chính xác công việc ngay từ sự kiện chuẩn bị, hãy mở một context con có `job_id` quanh sự kiện đó rồi reset về context request, thay vì đổi giá trị biến toàn cục. Với nhiều công việc trong một request, đây là phân biệt quan trọng.

#### Thử lại mà không làm đứt chuỗi

Giả sử bảng sự kiện tổng hợp bổ sung một nhánh lỗi tạm thời. Không có tác vụ thử lại thật trong bài:

| Lần thử | Kết quả mô hình | Mức | Giữ nguyên | Thay đổi |
|---|---|---|---|---|
| 1 | `report.job.retry_planned`, mã `fixture_temporary` | `WARNING` | correlation, operation, job, parent request | `attempt=1` |
| 2 | `report.job.completed` | `INFO` | cùng các ID trên | `attempt=2` |
| 3 ở một ca độc lập | `report.job.failed`, mã `fixture_rejected` | `ERROR` | các ID của ca độc lập | `attempt=3` |

Dòng thứ ba là một ca riêng, không phải sự kiện tiếp sau thành công ở dòng thứ hai. Một sự kiện lên kế hoạch thử lại không chứng minh bộ lập lịch đã nhận việc. Nếu thông điệp cần được giao lại hoặc lưu bền, sự kiện xác nhận tương ứng chỉ được ghi sau kết quả thực tế của thao tác đó.

Cùng `job_id` qua nhiều lần thử giúp phân biệt “hai công việc” với “một công việc thử hai lần”. Không tăng số công việc hoàn thành bằng cách đếm mọi log `started`, và không đếm mọi log `ERROR` như số thao tác thất bại duy nhất.

### Kiểm tra hợp đồng mà không phụ thuộc hạ tầng

Trước khi ghép vào CLI, API, cơ sở dữ liệu hoặc máy chủ WSGI/ASGI, có thể kiểm tra quan hệ ID và schema bằng fixture trong bộ nhớ. Đoạn dưới chỉ là định nghĩa ca đối chiếu, không tự gọi hàm, không chạy dịch vụ và không gửi log đi đâu.

```python
def fixture_contract_example():
    stream = StringIO()
    logger = configure_fixture_logging(stream)
    before = CURRENT_CONTEXT.get()
    try:
        envelope = prepare_fixture_job(logger)
        assert CURRENT_CONTEXT.get() is before
        consume_fixture_job(logger, envelope)
        assert CURRENT_CONTEXT.get() is before
        docs = [json.loads(line) for line in stream.getvalue().splitlines()]
        assert len(docs) == 4
        assert {d["correlation_id"] for d in docs} == {"corr-fixture-0001"}
        assert {d["operation_id"] for d in docs} == {"op-fixture-0001"}
        assert [d["event_name"] for d in docs] == [
            "report.request.accepted", "report.job.prepared",
            "report.job.started", "report.job.completed",
        ]
        worker_docs = [d for d in docs if d["component"] == "worker"]
        assert all(d["request_id"] is None for d in worker_docs)
        assert all(d["job_id"] == "job-fixture-0001" for d in worker_docs)
        assert all(d["parent_request_id"] == "req-fixture-0001"
                   for d in worker_docs)
        assert docs[-1]["item_count"] == 3
        assert type(docs[-1]["item_count"]) is int
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        stream.close()
```

Các assertion này chỉ mô tả một đường đi thành công. Chúng không chứng minh đã an toàn khi ghép vào mọi framework, không kiểm tra tính bền vững của log và không thay thế kiểm tra dữ liệu nhạy cảm. Những trường hợp cần thêm vào thiết kế kiểm chứng:

| Trường hợp | Điều cần đối chiếu |
|---|---|
| Hai luồng tổng hợp số 0001 và 0002 xen kẽ | Mỗi event giữ đúng cặp correlation/operation, không trộn ID |
| Context lồng nhau | Ra khỏi context con thì context cha được khôi phục |
| Hàm con phát sinh lỗi tổng hợp | `finally` vẫn reset; lần xử lý sau không mang context cũ |
| Phát sự kiện mà chưa bind | Có mã `logging.context_missing`, không tự tạo ID để che lỗi |
| Giá trị ngoài danh mục fixture | Bị từ chối bằng lỗi cố định; không log giá trị đã bị từ chối |
| Trường số là boolean hoặc vượt giới hạn | Bị từ chối, không âm thầm ép kiểu |
| Lời gọi logging ngoài API hợp đồng | Chỉ có marker `logging.contract_violation`, không có thông điệp thô |
| Gọi cấu hình fixture nhiều lần | Không tích lũy handler khiến một event bị ghi nhiều lần |
| Cùng job với hai lần thử | Giữ các ID của job, đổi `attempt`, không nhân đôi số công việc |

Ở trường hợp đồng thời, không ép một thứ tự tổng thể của tất cả dòng. Hãy kiểm tra thứ tự cần thiết trong từng luồng và tính nhất quán của liên kết. Với `ContextVar`, cũng cần kiểm tra tại đúng cơ chế tạo task/luồng mà ứng dụng sử dụng, thay vì lấy một bài kiểm tra đồng bộ làm bằng chứng cho môi trường bất đồng bộ.

## Tìm một luồng và giải thích điều chưa biết

Cách đọc log nên bắt đầu từ câu hỏi nghiệp vụ, không bắt đầu bằng việc mở tất cả bản ghi:

1. Tìm tập sự kiện có `correlation_id` tổng hợp đã biết.
2. Chia theo `component`, rồi xem các `request_id` và `job_id` trong tập đó.
3. Dùng `parent_request_id` xác định yêu cầu chuẩn bị công việc.
4. Với từng job, nhóm theo `attempt` và tìm kết quả của mỗi lần thử.
5. Kiểm tra có marker thiếu context hoặc vi phạm hợp đồng hay không.

Ví dụ, tập sự kiện có `report.job.prepared` nhưng không có `report.job.started` chỉ cho biết log đang thấy chưa có dấu hiệu worker bắt đầu. Không thể lập tức kết luận hàng đợi hỏng: thông điệp có thể chưa được gửi, log có thể bị mất, hoặc phần dữ liệu đang xem chưa bao phủ thời gian liên quan. Tên sự kiện chính xác giúp giữ đúng ranh giới của kết luận.

Tương tự, bản ghi `report.job.completed` cho biết đoạn mã đã phát sự kiện đó. Nó không tự chứng minh giao dịch cơ sở dữ liệu đã commit, dữ liệu đã được phát hành hoặc người dùng đã nhận kết quả. Khi kết nối các bước này trong ứng dụng thật, hãy đặt sự kiện sau ranh giới thành công tương ứng và dùng tên phản ánh đúng điều đã được xác nhận.

## Lỗi thường gặp và cách sửa

| Cách làm | Vấn đề | Cách thay trong hợp đồng này |
|---|---|---|
| Gắn mọi ID vào câu `message` | Phải tách chuỗi, khó giữ kiểu dữ liệu | Trường ID riêng và tên sự kiện ổn định |
| Đặt ID vào tên logger | Tạo tên động không cần thiết, khó cấu hình | Tên logger ổn định, ID nằm trong bản ghi |
| Dùng một dictionary toàn cục cho request hiện tại | Các lần xử lý có thể ghi đè nhau | Context cục bộ có vòng đời và giá trị bất biến |
| Chỉ bind mà không reset | Luồng sau có thể mang ngữ cảnh trước | Reset token trong `finally` |
| Tạo correlation ID mới ở mọi hàm | Mất khóa nối toàn luồng | Tạo ở ranh giới đã định nghĩa, giữ qua các bước |
| Giữ request ID API làm request hiện tại của worker | Nhầm hai phạm vi xử lý | `request_id=null`, giữ `parent_request_id` |
| Đọc context trong nơi xuất log trễ | Có thể đọc context khác nơi phát | Chụp snapshot tại lời gọi `emit_event` |
| Sao chép mọi thuộc tính của `LogRecord` | Dễ xuất dữ liệu ngoài hợp đồng | Chỉ lấy `fixture_event` kiểu `SafeEvent` rồi tạo từng trường allowlist như formatter mẫu; không xuất `record.__dict__` |
| Ghi lại cùng một lỗi ở mọi tầng | Một lỗi tạo nhiều bản ghi giống nhau | Chọn ranh giới chịu trách nhiệm báo kết quả, tầng khác bổ sung sự kiện khác khi có ý nghĩa |
| Ghi `completed` trước bước xác nhận cuối | Log gây hiểu nhầm về trạng thái thật | Đặt tên theo đúng bước đã hoàn thành |

Một hợp đồng log tốt cũng cần kế hoạch thay đổi. Thêm trường tùy chọn có thể vẫn tương thích với bên đọc cho phép khóa mới. Đổi tên trường, đổi kiểu hoặc đổi nghĩa `request_id` là thay đổi lớn hơn; cần phiên bản schema và cập nhật bên đọc có kiểm soát. Không đổi ý nghĩa ID âm thầm chỉ vì đổi thư viện logging.

## Bài thực hành

Năm bài độc lập sau chỉ yêu cầu đọc mã, lập bảng hoặc mô tả thiết kế trên giấy. Chỉ dùng dữ liệu tổng hợp trong danh mục fixture, không chạy mã bài học, không thêm hệ thống gửi thông điệp và không dùng nội dung từ log thật.

1. **Cơ bản, dựng hợp đồng đầu ra.** Cho luồng số 0002 với `correlation_id=corr-fixture-0002`, `operation_id=op-fixture-0002`, `request_id=req-fixture-0002`, `job_id=job-fixture-0002`, một lần thử và ba mục tổng hợp. Luồng có bốn sự kiện như đường thành công của sản phẩm mẫu. Lập bảng bốn dòng với `event_name`, `component`, `request_id`, `job_id`, `parent_request_id`, `attempt`, `item_count`; ghi thêm hai ID dùng chung cho toàn bảng. Phải phân biệt `null` với số 0 và không sao chép request hiện tại của API sang worker.
2. **Biên vòng đời context.** Cho `CURRENT_CONTEXT` ban đầu là `None`. API số 0001 đã bind, tạo envelope hợp lệ rồi một hàm con phát sinh lỗi tổng hợp trước khi API trả kết quả. Envelope được giữ trong kịch bản mô hình để xét riêng cách worker bind sau đó; không giả định công việc đã được gửi. Lập bảng trạng thái context tại năm mốc: trước API, trong API, sau khi lỗi thoát khỏi khối bind, trong worker dùng envelope ấy, sau worker. Giải thích vì sao context API không nên tiếp tục tồn tại nhưng worker vẫn có đủ dữ kiện liên kết; nêu cơ chế bảo đảm reset khi có lỗi.
3. **Biên thử lại.** Cho riêng luồng 0001, cùng một job có lần thử 1 bắt đầu rồi gặp mã `fixture_temporary` và chỉ lên kế hoạch thử lại. Trong mô hình, lần thử 2 bắt đầu rồi hoàn thành ba mục. Lập bảng bốn sự kiện worker với `event_name`, `attempt`, mức log, `outcome`, `error_code`, `item_count`. Liệt kê ID giữ nguyên, số công việc duy nhất và số lần thử quan sát được. Không thêm bộ lập lịch hay coi `retry_planned` là xác nhận giao lại công việc.
4. **Thiết kế context lồng nhau.** Cho context API số 0001 có `request_id=req-fixture-0001`, chưa có job; cần event `report.job.prepared` chứa `job-fixture-0001`. Thiết kế trên giấy một context con bất biến và phạm vi bind chỉ quanh event đó. Nộp bảng ba mốc trước/trong/sau context con với các trường ID, cùng giải thích điều xảy ra nếu phần phát event gặp lỗi tổng hợp. Không sửa context cha tại chỗ và không thêm đường truyền dữ liệu ngoài fixture.
5. **Tổng hợp, thiết kế truy vấn tối thiểu.** Cho tập dữ liệu tổng hợp độc lập gồm bốn event worker của `job-fixture-0002`: started ở attempt 1, retry_planned ở attempt 1, started ở attempt 2, completed ở attempt 2. Mọi event giữ `corr-fixture-0002`, `op-fixture-0002`, `parent_request_id=req-fixture-0002`; event completed có ba mục. Chọn các trường cần để trả lời “công việc thử lại mấy lần?” và “API nào tạo công việc?”. Nộp bảng hai câu hỏi với khóa nhóm, cách suy luận, kết quả và giới hạn kết luận khi log có thể thiếu; chỉ rõ vì sao không cần nội dung báo cáo. Đề xuất một kiểm tra phát hiện ghép nhầm operation/correlation khi mở rộng sang cả hai luồng 0001 và 0002.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Hai ID chung là `corr-fixture-0002` và `op-fixture-0002`. Bảng kỳ vọng:

   | `event_name` | `component` | `request_id` | `job_id` | `parent_request_id` | `attempt` | `item_count` |
   |---|---|---|---|---|---|---|
   | `report.request.accepted` | `api` | `req-fixture-0002` | `null` | `null` | 1 | `null` |
   | `report.job.prepared` | `api` | `req-fixture-0002` | `null` | `null` | 1 | `null` |
   | `report.job.started` | `worker` | `null` | `job-fixture-0002` | `req-fixture-0002` | 1 | `null` |
   | `report.job.completed` | `worker` | `null` | `job-fixture-0002` | `req-fixture-0002` | 1 | 3 |

   Worker có request hiện tại là `null` vì không xử lý HTTP request. Parent request giữ nguồn tạo job, không giữ nhầm hậu tố 0001. Chưa có số đếm thì dùng `null`, không gán 0; context API của mẫu cũng chưa gắn job ngay tại prepared.

2. Năm mốc lần lượt là `None` → context API 0001 → `None` → context worker 0001 → `None`. Trong worker, correlation/operation/job/parent request lấy từ envelope, còn `request_id=None`. `bind_context` lưu token và `reset(token)` trong `finally`, nên lỗi không làm rò context sang bước sau. Envelope giữ các giá trị bất biến được phép, không cần request object hoặc context API còn sống. Nếu không có bước nhận envelope trong mô hình thì không được tự suy ra worker đã bắt đầu.
3. Bảng riêng của hai lần thử:

   | `event_name` | `attempt` | Mức | `outcome` | `error_code` | `item_count` |
   |---|---|---|---|---|---|
   | `report.job.started` | 1 | INFO | `started` | `null` | `null` |
   | `report.job.retry_planned` | 1 | WARNING | `retry_planned` | `fixture_temporary` | `null` |
   | `report.job.started` | 2 | INFO | `started` | `null` | `null` |
   | `report.job.completed` | 2 | INFO | `success` | `null` | 3 |

   Giữ nguyên `corr-fixture-0001`, `op-fixture-0001`, `job-fixture-0001`, `parent_request_id=req-fixture-0001`; worker luôn có `request_id=null`. Có một công việc và hai lần thử quan sát được, tức một lần thử lại trong tập dữ liệu đã cho. Lần đầu chưa phải thất bại cuối cùng, và bản ghi lên kế hoạch không tự chứng minh đã giao việc. Các dòng started không được cộng thành hai công việc.
4. Cả ba mốc giữ correlation, operation và request số 0001; `parent_request_id` vẫn `None`. `job_id` lần lượt là `None` → `job-fixture-0001` → `None`. Tạo `LogContext` mới từ các trường cha rồi bổ sung job, bind con chỉ quanh prepared và reset token khi rời khối. Context cha không bị sửa vì là giá trị bất biến. Nếu phát event gặp lỗi, `finally` của khối con khôi phục đúng cha trước khi lỗi lan ra; `finally` của khối API tiếp tục khôi phục context trước API. Gán `None` thay reset ở khối con sẽ làm mất cha quá sớm.
5. Một phương án tối thiểu:

   | Câu hỏi | Khóa và trường | Suy luận và kết quả | Giới hạn |
   |---|---|---|---|
   | Job thử lại mấy lần? | Nhóm theo `job_id`, dùng `attempt` và `event_name` | Có hai attempt khác nhau chứa started; trong tập đã cho có một lần thử lại | Không chỉ đếm retry_planned vì đó mới là ý định; log thiếu có thể làm thiếu số lần thực hiện |
   | API nào tạo job? | `job_id`, `parent_request_id`; đối chiếu với `request_id` của API khi có dữ liệu API | Nguồn được ghi là `req-fixture-0002` | Tập worker chỉ cung cấp khóa nguồn, không chứng minh toàn bộ diễn biến API |

   Không cần nội dung báo cáo vì cả hai câu hỏi chỉ nói về vòng đời công việc. Để kiểm tra ghép nhầm, đối chiếu cặp correlation/operation với bảng ánh xạ fixture: 0001 đi cùng 0001, 0002 đi cùng 0002, rồi kiểm tra parent request và job tương ứng. Membership của từng ID không đủ, vì hai ID riêng lẻ hợp lệ vẫn có thể ghép sai cặp. Muốn kết luận tổng số lần thực sự đã chạy vẫn phải đánh giá độ đầy đủ của log.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một JSON object chỉ có trường `message` chứa toàn bộ thông tin chưa đủ cho hợp đồng log có cấu trúc?
2. Trong schema này, `duration_ms=null` khác `duration_ms=0` thế nào? Có nên thay cả hai bằng chuỗi rỗng không?
3. Correlation ID tùy biến có thay thế trace ID, bằng chứng cấp quyền hoặc khóa idempotency được không? Vì sao?
4. Nếu sau này thêm bước đệm log, tại sao phải chụp context ở `emit_event` thay vì đọc `CURRENT_CONTEXT` lúc formatter xử lý bản ghi?
5. Chỉ thấy prepared mà chưa thấy started thì kết luận nào có căn cứ? Điều gì chưa được chứng minh?
6. Vì sao `item_count=True` bị từ chối dù `bool` là lớp con của `int`? Việc chỉ kiểm tra kiểu số có thay thế giới hạn giá trị được không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. JSON chỉ là định dạng chứa dữ liệu. Nếu ID, số lượng và thời gian vẫn dồn trong `message`, bên đọc phải tách chuỗi và không có kiểu ổn định. Cần các trường riêng như `event_name`, `item_count`, `duration_ms` và các ID đã định nghĩa.
2. `null` biểu thị không áp dụng hoặc chưa có dữ kiện; 0 là thời lượng đã biết có giá trị bằng 0 theo cách đo đã chọn. Chuỗi rỗng làm mất phân biệt này và đổi kiểu nên không dùng thay thế.
3. Không. Correlation ID chỉ nối sự kiện theo quy ước ứng dụng; tracing còn có span và quan hệ trace chuẩn. ID quan sát không xác nhận danh tính hoặc quyền và không ngăn hiệu lực nghiệp vụ bị lặp, nên hai vấn đề đó cần cơ chế riêng.
4. Bước xuất trễ có thể chạy ở context khác hoặc sau khi context nguồn đã reset. `SafeEvent` giữ ảnh chụp bất biến ngay nơi phát nên bản ghi vẫn phản ánh đúng sự kiện ban đầu; context hiện tại ở nơi xuất không phải nguồn sự thật của event cũ.
5. Chỉ kết luận tập dữ liệu đang xét có dấu hiệu chuẩn bị nhưng chưa có dấu hiệu worker bắt đầu. Chưa chứng minh hàng đợi hỏng, chưa gửi, hoặc worker chưa từng chạy, vì dữ liệu có thể thiếu và prepared không xác nhận giao việc.
6. Schema yêu cầu số đếm nguyên chứ không phải giá trị logic; `type(value) is int` giữ đúng nghĩa đó, thay vì nhận `True` như số 1. Vẫn cần kiểm tra miền từ 0 đến 100.000 cho `item_count` vì đúng kiểu nhưng âm hoặc vượt giới hạn vẫn sai hợp đồng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi sự kiện nghiệp vụ có tên cố định trong `EVENTS`, không cài ID hoặc số lượng vào tên event/logger.
- [ ] Bản ghi chỉ chứa các trường allowlist; không thêm nội dung báo cáo, thông điệp ngoại lệ thô hoặc thuộc tính tùy ý của `LogRecord`.
- [ ] `item_count`, `duration_ms`, `attempt` giữ kiểu số nguyên và giới hạn đã nêu; boolean bị loại và `null` không bị đổi thành 0.
- [ ] Context bất biến được bind tại ranh giới API/worker; mọi đường thoát đều reset token trong `finally`, kể cả context con và lỗi tổng hợp.
- [ ] Mỗi event giữ ảnh chụp context tại thời điểm phát, không phụ thuộc context của bước xuất trễ.
- [ ] Worker có `request_id=null`, giữ parent request nguồn và đúng cặp correlation/operation/job của fixture; không coi ID là quyền truy cập.
- [ ] Hai lần thử của cùng job giữ nguyên các ID, đổi `attempt`; không đếm log started hoặc ERROR thành số job duy nhất.
- [ ] Bốn event thành công kỳ vọng, ba mục tổng hợp và việc khôi phục context đều đối chiếu được từ mã; không tuyên bố fixture đã được chạy.
- [ ] Thiếu context có marker `logging.context_missing`; lời gọi sai hợp đồng chỉ có marker `logging.contract_violation`, không lộ thông điệp gốc.
- [ ] Chỉ cấu hình logger và stream do fixture sở hữu; không sửa root/server logger, không tích lũy handler và không thêm đích xuất mạng.
- [ ] Mọi kết luận phân biệt prepared, retry_planned và completed với giao việc, thử lại hoặc commit thực tế; nguồn thời gian minh họa không bị dùng như số đo.

## Điểm cần giữ khi tích hợp ứng dụng Python

Giữ hợp đồng độc lập với nơi phát sự kiện. CLI có thể mở context ở đầu một lệnh, API mở ở đầu một lần xử lý, worker mở ở đầu một lần nhận công việc. Tầng nghiệp vụ phát tên sự kiện và các trường được phép; cấu hình formatter và handler nằm tại phần khởi tạo. Việc chọn thư viện JSON logging hay hệ thống thu thập sau đó không thay thế quyết định về ý nghĩa và vòng đời của ID.

Một chuỗi quan sát hữu ích cần đồng thời ba điều: **sự kiện có schema ổn định, ngữ cảnh phản ánh đúng bước nghiệp vụ và ID được giữ/đổi đúng ranh giới**. Khi một trong ba điều sai, thêm nhiều log hơn thường chỉ làm dữ liệu khó đọc hơn.

## Tài liệu tham khảo

1. [Python 3.12: `logging`](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug). Tra cứu `extra`, thuộc tính `LogRecord` và các lời gọi ghi log để tránh xung đột trường.
2. [Python 3.12: Logging Cookbook, thêm ngữ cảnh vào log](https://docs.python.org/3.12/howto/logging-cookbook.html#adding-contextual-information-to-your-logging-output). Đối chiếu cách dùng adapter/filter với lựa chọn chụp context và formatter trong bài.
3. [Python 3.12: `contextvars`](https://docs.python.org/3.12/library/contextvars.html#contextvars.ContextVar). Tra cứu vòng đời `ContextVar`, token và `reset()` cho ranh giới xử lý lồng nhau.
4. [Python 3.12: `asyncio` Task](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.Task). Tra cứu context của task và phần `asyncio.to_thread()` để phân biệt với việc truyền context qua mọi executor.
5. [Python 3.12: `json.dumps`](https://docs.python.org/3.12/library/json.html#json.dumps). Tra cứu tuần tự hóa JSON, `allow_nan` và `separators` khi biểu diễn mỗi sự kiện trên một dòng.
6. [OpenTelemetry: Logs Data Model, Trace Context Fields](https://opentelemetry.io/docs/specs/otel/logs/data-model/#trace-context-fields). Tra cứu `TraceId`, `SpanId`, `TraceFlags` và phân biệt các trường chuẩn với correlation ID tự thiết kế.
