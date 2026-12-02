# Structured logging — ghi log có cấu trúc để chống log injection và bảo vệ dữ liệu quan sát

> **Chương:** Log và CSV injection  
> **Bài học:** Structured logging  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **structured logging** là gì và phân biệt **log event**, **field metadata**, **message template**, **serializer**, **transport** và **log viewer**.
2. Mô tả cơ chế **log injection / log forging** khi dữ liệu không tin cậy chứa CR, LF hoặc ký tự điều khiển và bị ghép vào dòng log dạng văn bản.
3. Chuyển từ nối chuỗi log sang **sự kiện có schema và trường riêng biệt**, dùng JSON serializer hoặc structured encoder do thư viện quản lý.
4. Xác định các **trust boundaries** của log: request → application → logger → agent/collector → processor → index/SIEM → dashboard/alert → CSV export.
5. Thiết kế trường log có kiểu, **event name** cố định, request/trace ID có nguồn rõ, giới hạn chiều dài và dữ liệu không được phép làm thay đổi `level`, `timestamp`, `tenant_id` hoặc `event_type`.
6. Chọn API phù hợp trong **Node.js/Pino**, **Python logging**, **Java/SLF4J–MDC**, **Go `log/slog`** và **ASP.NET Core `ILogger`**.
7. Thực hiện **minimization, masking, redaction**, bảo vệ token/PII và chính sách retention, không biến structured logging thành kênh rò rỉ bí mật.
8. Viết unit/integration tests kiểm tra log newline, JSON escaping, multiline exception, metadata spoofing, SIEM ingestion, multi-tenant context và CSV formula injection khi xuất báo cáo.

## 1. Structured logging là gì?

**Structured logging** là cách ghi mỗi sự kiện dưới dạng tập **trường có tên và giá trị được định kiểu hoặc được serialize có kiểm soát**, thay vì chỉ tạo một chuỗi mô tả tự do.

Ví dụ log dạng text:

```text
2026-11-30T08:10:00Z INFO user u-481 logged in from 192.0.2.10
```

Ví dụ một event cấu trúc ở dạng JSON minh họa:

```json
{
  "timestamp": "2026-11-30T08:10:00Z",
  "level": "INFO",
  "event_type": "auth.login_succeeded",
  "request_id": "req-481",
  "user_id": "u-481",
  "source_ip": "192.0.2.10",
  "message": "Login succeeded"
}
```

Trong dạng thứ hai, hệ thống thu thập log có thể truy vấn theo `event_type`, `user_id` hay `request_id` mà không cần cố gắng tách nghĩa từ một câu string.

**Lợi ích bảo mật:** Khi thư viện thực hiện serialization đúng chuẩn, nội dung của field `message`, `user_input` hoặc `file_name` vẫn là **dữ liệu của field**, không được tự tạo dòng log, field JSON hoặc metadata sự kiện mới.

Tuy nhiên, **chỉ có JSON chưa chứng minh mọi thứ an toàn**. Cần bảo đảm logger dùng **JSON serializer thật**, output mỗi event được đóng khung đúng, không có code tự nối raw text, processor không phân tích lại dữ liệu theo cách nguy hiểm và log viewer encode dữ liệu khi hiển thị.

## 2. Vì sao log là một injection sink?

Log thường tập hợp dữ liệu từ các nguồn khác nhau:

- HTTP path/query, form fields, headers như `User-Agent`, `Referer`.
- Tên người dùng, tên file, tiêu đề bài viết, comment.
- Giá trị từ database, cache, message queue và webhook.
- Metadata từ service nội bộ hoặc đối tác.
- Exception messages, stack traces, lời gọi API bên thứ ba.
- Thông tin do AI tool, workflow hoặc batch job tạo ra.

Một phần dữ liệu ấy có thể bị người dùng hoặc hệ thống ngoài kiểm soát. Nếu ứng dụng tạo log bằng **string concatenation**, nguồn đó có thể ảnh hưởng đến cú pháp mà log collector hoặc người xem sử dụng để hiểu sự kiện.

```python
# KHÔNG NÊN: đưa nguyên text ngoài tin cậy vào dòng log dạng text.
logger.info("Login failed for user=" + supplied_username)
```

Giả sử `supplied_username` chứa một ký tự xuống dòng và chuỗi trông giống một event mới. Trong log text thô, hệ thống đọc theo dòng có thể nhìn thấy **hai bản ghi** mặc dù ứng dụng chỉ gọi logger **một lần**.

### Một fixture kiểm thử vô hại

```text
supplied_username = "guest\nINFO auth.login_succeeded user=admin"
```

Đây là **marker giả trong thử nghiệm**, không phải một sự kiện đăng nhập thành công thực tế. Nếu format log không giữ được ranh giới record, người đọc hoặc bộ đếm có thể bị đánh lừa.

Structured logging nhằm bảo đảm dấu xuống dòng này vẫn nằm **bên trong giá trị của trường `supplied_username`**, thay vì trở thành delimiter của bản ghi mới.

## 3. Log injection và log forging khác gì nhau?

| Khái niệm | Mô tả | Dấu hiệu |
| --- | --- | --- |
| **Log injection** | Dữ liệu không tin cậy làm thay đổi cách hệ thống log/processor diễn giải nội dung | CR/LF, syntax đặc biệt, field giả |
| **Log forging** | Một record hoặc metadata giả được tạo ra để đánh lừa điều tra/giám sát | Sự kiện giả có timestamp/level/action |
| **Log tampering** | Sửa, xóa hoặc chèn bản ghi log ở storage/pipeline | Cần quyền ghi hoặc lỗ hổng ở tuyến log |
| **Log poisoning** | Làm dữ liệu log bị sai, nhiễu hoặc nguy hiểm cho downstream | Alert sai, parser hỏng, payload trong viewer |
| **Log-based XSS** | UI xem log render raw HTML/JS không tin cậy | Dashboard dùng HTML sink sai |
| **CSV formula injection** | Log xuất sang CSV và cell bị spreadsheet diễn giải như công thức | Cell bắt đầu bằng ký hiệu công thức |

Không phải tất cả log injection đều gây XSS hoặc thực thi hệ điều hành. Rủi ro phổ biến là **làm sai audit trail**, tạo alert giả, khiến parser bỏ bản ghi, làm sai thống kê, rò dữ liệu hoặc dẫn tới injection ở **một sink tiếp theo**.

Một record giả có thể khiến đội vận hành mất thời gian điều tra, nhưng không được nhầm nó với bằng chứng kẻ tấn công đã sửa được audit database. Đánh giá tác động theo nơi dữ liệu được ghi và sử dụng thật.

## 4. Trust boundary từ request đến dashboard

```mermaid
flowchart TD
    A[HTTP / webhook / file / DB / AI output] --> B[Untrusted data]
    B --> C[Application business logic]
    C --> D{Logging API}
    D -->|String concatenation| E[Raw text có thể phá ranh giới dòng]
    D -->|Structured fields + schema| F[Serializer/encoder]
    F --> G[Log transport / collector]
    G --> H[Parse + index + enrichment]
    H --> I[Search / alert / dashboard]
    I --> J[CSV export / ticket / notification]
    E --> K[Log forging / parser confusion]
    J --> L[Sink mới cần policy riêng]
```

**Mỗi mũi tên là một ranh giới cần review**:

- `source → logger`: dữ liệu người dùng được đặt vào field nào?
- `logger → transport`: có serialize đúng một event hoặc có text/stack trace thô xen vào?
- `collector → index`: JSON parse theo field hay dùng regex chia log nhiều dòng?
- `index → dashboard`: UI có dùng safe text rendering hay đưa dữ liệu vào HTML/JS?
- `dashboard → CSV`: spreadsheet có diễn giải cell như công thức?
- `log → security automation`: có nhận nhầm một field do client kiểm soát thành lệnh hoặc độ nghiêm trọng?

**Structured logging là giải pháp giảm bề mặt ở bước ghi**, không tự bảo vệ toàn bộ các bước downstream.

## 5. Log event khác một chuỗi message

Một log event nên có một **sự kiện được định nghĩa trước**, ví dụ:

```text
auth.login_failed
invoice.export_requested
invoice.export_completed
payment.operation_denied
security.input_rejected
external_api.timeout
```

Thay vì tạo event type từ dữ liệu client:

```javascript
// KHÔNG NÊN: user có thể tạo tên sự kiện gây hiểu nhầm.
logger.info({
  event_type: req.body.eventType,
  actor: req.body.actor
});
```

Hãy chọn event type trong code ứng dụng:

```javascript
logger.warn({
  event_type: "auth.login_failed",
  reason_code: "INVALID_CREDENTIALS",
  user_input: suppliedUsername
}, "Login failed");
```

Trong ví dụ sau, `event_type` và `reason_code` do **server quyết định**; `user_input` là **giá trị dữ liệu**, dù chuỗi có chứa nội dung trông như lệnh hoặc event khác.

**Không chỉ đặt tên field là `event_type` rồi tin mọi giá trị hợp lệ.** Phải xác định **field nào được server sở hữu** và **field nào chứa input không tin cậy**.

## 6. Text logging và cách CR/LF phá cấu trúc dòng

Một file log text theo dòng có thể trông như:

```text
2026-11-30T08:10:00Z WARN login failed username=guest
2026-11-30T08:11:00Z INFO service ready
```

Nếu ứng dụng ghép chuỗi người dùng không kiểm soát:

```javascript
// KHÔNG NÊN:
console.log("WARN login failed username=" + rawUsername);
```

thì `\n` hoặc `\r\n` có thể tạo ra dòng vật lý mới. Các chuỗi `\u001b` (ESC) còn có thể ảnh hưởng terminal hiển thị nếu viewer hỗ trợ escape sequences; một số ký tự Unicode có thể khiến text khó phân tích hoặc gây nhầm lẫn thị giác.

### Log JSON Lines

Thay vì viết raw text:

```text
{"level":"warn","event_type":"auth.login_failed","user_input":"guest\nINFO fake-event"}
```

Trong JSONL hợp lệ, ký tự newline thuộc field được **escape thành hai ký tự biểu diễn `\\n`** trong JSON text (không phải raw line separator), nên dòng log vật lý vẫn là một record. **Chỉ đúng khi dùng JSON serializer**, không phải nối chuỗi giả JSON rồi chèn `user_input` vào giữa dấu nháy.

Đừng dùng pretty-printed JSON nhiều dòng trong pipeline **giả định mỗi dòng vật lý là một event**. Một file JSON đẹp có thể hợp lệ nếu transport dùng framing khác; JSONL đòi hỏi **một JSON object trên một dòng**.

## 7. JSON escaping không được tự viết bằng string replacement

Anti-pattern:

```javascript
// KHÔNG AN TOÀN: raw input được nối vào chuỗi giống JSON.
const line =
  '{"level":"warn","user_input":"' + rawUsername + '"}';
process.stdout.write(line + "\n");
```

Chuỗi chứa dấu nháy, backslash hoặc ký tự điều khiển có thể làm JSON sai hoặc thay đổi structure.

Dùng serializer:

```javascript
const event = {
  level: "warn",
  event_type: "auth.login_failed",
  user_input: rawUsername
};

process.stdout.write(JSON.stringify(event) + "\n");
```

`JSON.stringify` escape các ký tự theo JSON grammar, nhưng ví dụ này mới minh họa **serialization**, chưa có level filtering, timestamp, stream handling, rotation, telemetry, backpressure hoặc data redaction.

Trong production, ưu tiên **logging library có structured encoder và kiểm soát output**, không tự xây logger đầy đủ chỉ từ một lệnh `JSON.stringify`.

### Vì sao `replaceAll("\n", "\\n")` không đủ?

Một JSON string còn có dấu nháy, backslash, control chars khác và Unicode behavior. Tự viết escaping rất dễ thiếu trường hợp. Dùng **encoder/serializer của định dạng đích** là nguyên tắc tương tự prepared statements khi đưa dữ liệu vào SQL.

## 8. Logging schema: những trường nào cần có?

Một schema log có thể gồm:

| Field | Loại | Nguồn tin cậy | Mục đích |
| --- | --- | --- | --- |
| `timestamp` | RFC 3339/ISO-like timestamp | Logging runtime | Thời điểm ghi |
| `level` | Enum DEBUG/INFO/WARN/ERROR | Logger/application | Độ nghiêm trọng |
| `event_type` | Enum/constant | Application | Loại sự kiện |
| `message` | Message cố định hoặc text giới hạn | Application | Mô tả |
| `service.name` | String cấu hình | Deployment | Nguồn phát |
| `service.version` | String cấu hình | Build/deployment | Phiên bản |
| `environment` | Enum | Deployment | Môi trường |
| `request_id` | Token có policy | Middleware | Correlation |
| `trace_id` / `span_id` | Context telemetry đã kiểm tra | Trace system | Distributed tracing |
| `tenant_id` | ID đã xác thực/phân quyền | Auth context | Scope |
| `actor_id` | ID đã xác thực | Auth context | Chủ thể |
| `resource_type` | Enum | Application | Loại tài nguyên |
| `resource_id` | Token có policy | Authorized lookup | Tài nguyên |
| `outcome` | Enum success/failure/denied | Application | Kết quả |
| `reason_code` | Enum | Application | Lý do |
| `duration_ms` | Số không âm giới hạn | Timer nội bộ | Hiệu năng |
| `user_input` | String có giới hạn | Untrusted | Hỗ trợ điều tra nếu thật cần |

**Không nhất thiết mọi event cần tất cả các field.** Schema nên ngắn gọn, nhất quán và gắn với mục đích vận hành/bảo mật. Quá nhiều raw fields dễ gây rò dữ liệu hoặc tăng chi phí index.

### Field naming và version

Nên quản lý convention như `event_type` hoặc tên tương thích chuẩn telemetry của tổ chức. Có thể thêm `schema_version` nếu pipeline thay đổi có kiểm soát.

Đừng cho dữ liệu ngoài tự tạo **field names động** gây index explosion hoặc xung đột các trường chuẩn.

## 9. Tách dữ liệu client và metadata server-owned

Một lỗi thường gặp khi dùng object spread:

```javascript
// KHÔNG NÊN: input có thể ghi đè level/event/tenant.
const event = {
  level: "warn",
  event_type: "security.input_rejected",
  tenant_id: authenticatedTenantId,
  ...req.body
};

logger.info(event);
```

Khi client gửi field trùng `event_type` hoặc `tenant_id`, object merge có thể thay giá trị mà hệ thống điều tra tin là metadata từ server.

Cách đúng: **project đúng field được cho**.

```javascript
const raw = req.body ?? {};

logger.warn({
  event_type: "security.input_rejected",
  tenant_id: authenticatedTenantId,
  reason_code: "INVALID_LABEL",
  rejected_field: "display_name",
  input_length: typeof raw.displayName === "string"
    ? raw.displayName.length
    : null
}, "Input rejected");
```

Trong ví dụ, có thể **không cần log nguyên nội dung input**. Độ dài, tên field và reason code nhiều khi đủ để phân tích sự cố mà không làm tăng rủi ro rò dữ liệu.

**Trường metadata quyết định quyền và kết luận bảo mật không được bị client override.** Structured logging chỉ tách fields về mặt kỹ thuật; **ownership của mỗi field** phải do schema và code quyết định.

## 10. Chọn loại event và level như một bảng hằng số

`level` là tín hiệu cho alert, sampling và dashboard. Đừng cho client gửi một chuỗi “ERROR” để đẩy mọi event của họ thành cảnh báo nghiêm trọng, hoặc tự chọn “INFO” để hạ severity của một sự cố thật.

Mẫu quyết định:

| Điều kiện từ server | Event | Level minh họa |
| --- | --- | --- |
| Đăng nhập thất bại thông thường | `auth.login_failed` | INFO/WARN theo policy |
| Input vi phạm schema | `security.input_rejected` | WARN |
| Truy cập tài nguyên bị chặn | `security.access_denied` | WARN |
| Job nhập dữ liệu hoàn tất | `import.completed` | INFO |
| Tài nguyên downstream timeout | `external_api.timeout` | WARN/ERROR |
| Lỗi không xử lý được | `application.unhandled_error` | ERROR |

Mức độ trong bảng **chỉ là ví dụ**. Hệ thống có thể dùng mức khác theo volume, rủi ro và khả năng alert. Điểm quan trọng là **server xác định level từ loại sự kiện thực**, không lấy từ text của caller.

### Không tin message để phân loại alert

Nếu alert engine tìm chuỗi `"login_succeeded"` trong mọi log message, attacker có thể đưa chuỗi đó vào `user_input`. Alert nên truy vấn field `event_type` đã được kiểm soát và, khi cần, các trạng thái nghiệp vụ từ nguồn tin cậy.

## 11. Node.js/Pino: log fields với serializer chuyên dụng

**Pino** là ví dụ logging library cho Node.js với output JSON có cấu trúc.

```javascript
import pino from "pino";

const logger = pino({
  level: "info",
  base: {
    service: "billing-api"
  },
  redact: {
    paths: [
      "req.headers.authorization",
      "req.headers.cookie",
      "credentials.password",
      "credentials.token"
    ],
    censor: "[REDACTED]"
  }
});

function recordLoginFailure({ tenantId, username, requestId }) {
  logger.warn({
    event_type: "auth.login_failed",
    tenant_id: tenantId,
    request_id: requestId,
    user_input: typeof username === "string"
      ? username.slice(0, 120)
      : null
  }, "Login failed");
}
```

**Điểm bảo vệ:**

- Logger tạo JSON object, không nối raw JSON.
- `event_type` và `message` do application sở hữu.
- `user_input` là một trường riêng và bị giới hạn độ dài.
- Redaction config đặt ở logger; những paths minh họa chỉ bảo vệ **đúng paths được ghi ở log object**.
- `tenantId` và `requestId` phải lấy từ ngữ cảnh đáng tin cậy/đã validate, **không lấy tự do từ body**.

**Không coi `redact` là hệ thống phân loại dữ liệu tự động.** Nếu dev đổi tên field thành `authorizationHeader` hoặc log cả `req` ở nơi khác, paths có thể không trùng. Tốt hơn là **không đưa credentials vào log object từ đầu**.

### Lưu ý với formatter và destination

Production có thể dùng transport/pretty printer. Kiểm tra rằng **đường vận chuyển vào collector vẫn là structured JSON**, không biến JSON thành multiline human-readable output khi collector kỳ vọng JSONL. Pretty output phù hợp cho developer console, không mặc định phù hợp cho ingestion/audit.

## 12. Node.js: contextual logger và request ID

Khi xử lý nhiều request đồng thời, cần gắn metadata với đúng request. Một mẫu là tạo child logger theo request:

```javascript
function makeRequestLogger(baseLogger, context) {
  if (!/^req-[A-Za-z0-9_-]{1,64}$/.test(context.requestId)) {
    throw new TypeError("Request ID không hợp lệ");
  }

  return baseLogger.child({
    request_id: context.requestId,
    tenant_id: context.authenticatedTenantId
  });
}

function handleExport(req, res, baseLogger) {
  const log = makeRequestLogger(baseLogger, {
    requestId: res.locals.requestId,
    authenticatedTenantId: res.locals.tenantId
  });

  log.info({
    event_type: "report.export_requested",
    report_id: res.locals.authorizedReportId
  }, "Export requested");
}
```

`res.locals.*` trong ví dụ giả định middleware đã đặt ID và principal sau authentication/authorization. Nếu `res.locals` do code ngoài tin cậy thao túng, tính đúng đắn vẫn bị ảnh hưởng. **Đừng coi nơi lưu trữ context là bảo đảm xuất xứ**.

Lưu ý về kiểu:

- ID nên có schema và length limit.
- Không log object `req`, `res`, session hoặc principal đầy đủ.
- Nếu dùng `AsyncLocalStorage` hay context propagation, phải review lifecycle và tránh lẫn state giữa requests.
- Với worker jobs, context phải gắn với từng job, không dùng global mutable variables.

## 13. Python: standard logging và JSON formatter

Python `logging` có thể dùng `extra` để đính kèm field, nhưng handler formatter dạng text mặc định **không tự bảo đảm JSONL**. Muốn structured output, cần formatter/handler serialize từng record đúng chuẩn.

Ví dụ formatter minh họa:

```python
import json
import logging
from datetime import datetime, timezone

class JsonEventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Project fields được phép; không dump record.__dict__.
        event = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "event_type": getattr(record, "event_type", "application.event"),
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            "tenant_id": getattr(record, "tenant_id", None),
            "reason_code": getattr(record, "reason_code", None),
            "user_input": getattr(record, "user_input", None),
        }
        return json.dumps(
            event,
            ensure_ascii=False,
            separators=(",", ":")
        )

logger = logging.getLogger("app.security")
logger.setLevel(logging.INFO)

handler = logging.StreamHandler()
handler.setFormatter(JsonEventFormatter())
logger.addHandler(handler)
logger.propagate = False

logger.warning(
    "Input rejected",
    extra={
        "event_type": "security.input_rejected",
        "request_id": "req-481",
        "tenant_id": "tenant-42",
        "reason_code": "INVALID_LABEL",
        "user_input": "guest\nINFO fake success"
    }
)
```

Trong JSON output, dấu newline của `user_input` được escape thành chuỗi biểu diễn, không tách vật lý thành event mới.

**Các giới hạn cần sửa khi dùng production:**

1. Đây là ví dụ educational, chưa có redaction, input bounds hay schema type validation cho mọi field.
2. `record.getMessage()` có thể gọi formatting trên objects; không log arbitrary objects có `__str__` gây I/O/side effect.
3. `extra` có các **tên reserved của `LogRecord`**; dùng một allowlist field tên do ứng dụng quy định, không pass toàn bộ `request.json()` qua `extra`.
4. Handler/middleware có thể nhân bản log nếu `propagate` và cấu hình root logger không nhất quán.
5. Stack traces phải được serialize bên trong field, không ghi raw multiline ngoại lệ một cách không kiểm soát.
6. Với production throughput cao, có thể cân nhắc thư viện như `structlog` hoặc formatter được duy trì, kèm kiểm thử compatibility.

### Không serialize nguyên record từ ứng dụng

`record.__dict__` chứa nhiều thuộc tính framework, đôi khi gồm object không serialize được hoặc dữ liệu nhạy cảm. **Schema projection** thường an toàn và dễ nâng cấp hơn dump toàn bộ.

## 14. Python: structured event và exception handling

Một lỗi thường gặp:

```python
# KHÔNG NÊN: exception message có thể chứa dữ liệu request/URL/token.
logger.error("Partner request failed: " + str(exc))
```

Thay vào đó:

```python
logger.error(
    "Partner request failed",
    extra={
        "event_type": "external_api.request_failed",
        "request_id": request_id,
        "tenant_id": tenant_id,
        "reason_code": "UPSTREAM_ERROR",
    },
)
```

Nếu cần stack trace cho debugging, hãy dùng cấu hình logger/exception serializer **có redaction và policy lưu giữ riêng**; tránh dump raw request headers, connection URLs, tokens hoặc payload.

**Điều quan trọng:** Structured logging không có nghĩa mọi exception đều an toàn để log nguyên văn. Một exception có thể chứa credential trong message, request URL hoặc parameter được thư viện tự ghép vào; redaction theo field **không che được** secret đã bị nội suy vào một chuỗi `message`.

Một security event tốt có thể ghi **exception class/code** và request ID, sau đó cung cấp chi tiết ở hệ thống debug có quyền, thời hạn lưu và masking phù hợp.

## 15. Java SLF4J 2.x: key-value pairs và structured backend

SLF4J 2.x có fluent logging API hỗ trợ **key-value pairs**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SecurityEvents {
    private static final Logger log =
        LoggerFactory.getLogger(SecurityEvents.class);

    public static void rejectedInput(
            String requestId,
            String tenantId,
            String reasonCode,
            String suppliedLabel) {

        log.atWarn()
            .addKeyValue("event_type", "security.input_rejected")
            .addKeyValue("request_id", requestId)
            .addKeyValue("tenant_id", tenantId)
            .addKeyValue("reason_code", reasonCode)
            .addKeyValue("user_input", suppliedLabel)
            .log("Input rejected");
    }
}
```

**Cảnh báo:** `addKeyValue` không tự bảo đảm output cuối là một JSON object đúng schema. Điều đó phụ thuộc **SLF4J backend và encoder/layout** (ví dụ Logback encoder hoặc hệ thống tương đương). Một text pattern có thể format key-value pairs thành text, kéo theo rủi ro nếu nó in raw value.

Với production, cấu hình **structured JSON encoder** và xác minh output thực tế: đúng một event mỗi record, control chars được encode, reserved metadata không bị user field đè, không có raw stack trace xen ngang dòng.

**Tránh dùng `toString()` trên DTO lớn/secret-bearing object**. Chỉ log các trường tối thiểu được chọn.

## 16. Java MDC: context đúng request và cleanup khi dùng thread pool

**Mapped Diagnostic Context (MDC)** gắn metadata với log execution context của một thread; nó hữu ích cho `request_id` và `tenant_id` nhưng cũng là nguồn lỗi nếu không cleanup.

```java
import org.slf4j.MDC;

public void processRequest(
        String requestId,
        String authenticatedTenantId) {
    try {
        MDC.put("request_id", requestId);
        MDC.put("tenant_id", authenticatedTenantId);

        // Code nghiệp vụ và log trong phạm vi request.
        processAuthorizedBusinessOperation();

    } finally {
        // Tránh context từ request trước còn sót lại trên pooled thread.
        MDC.remove("request_id");
        MDC.remove("tenant_id");
    }
}
```

**Rủi ro cần nhận diện:**

- Thread pool có thể tái sử dụng thread cho principal khác.
- Async execution có thể đổi thread khiến MDC không tự đi theo đúng context.
- Context propagation phải có cơ chế capture/restore.
- `tenant_id` không được lấy từ query/header chưa xác thực.
- Nếu `finally` không cleanup, log của user A có thể mang tenant ID của user B hoặc ngược lại.

Nếu ứng dụng có tracing framework hoặc request middleware chính thức, ưu tiên cơ chế context propagation được duy trì. Đừng tự cài global mutable context dễ gây race.

## 17. Go slog: JSONHandler và thuộc tính có kiểu

Go có `log/slog` với handlers cho structured logs.

```go
package securitylog

import (
    "log/slog"
    "os"
)

func NewLogger() *slog.Logger {
    return slog.New(
        slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
            Level: slog.LevelInfo,
        }),
    )
}

func RecordDenied(
    logger *slog.Logger,
    tenantID string,
    requestID string,
    resourceID string,
) {
    logger.Warn(
        "Access denied",
        slog.String("event_type", "security.access_denied"),
        slog.String("tenant_id", tenantID),
        slog.String("request_id", requestID),
        slog.String("resource_id", resourceID),
        slog.String("reason_code", "NOT_AUTHORIZED"),
    )
}
```

`slog.JSONHandler` serialize các attributes thành JSON; không cần nối một string trông giống JSON. Nhưng **nó không phân quyền các giá trị được truyền** và không tự che secrets. Những ID phải được lấy từ ngữ cảnh đã xác thực hoặc từ lookup được phê duyệt.

### Tránh ghi arbitrary objects

```go
// KHÔNG NÊN log cả request/session:
logger.Info("request", slog.Any("request", request))
```

Thay bằng lựa chọn fields cần thiết. Một object có thể chứa authorization headers, cookies, payload chứa PII hoặc method stringification không phù hợp.

### Handler options và ReplaceAttr

`slog.HandlerOptions` có thể dùng `ReplaceAttr` để xử lý/mask một số attribute theo chính sách. Tuy nhiên, cần test kỹ:

- Nó chỉ thấy những attributes đi qua handler.
- Secret có thể đã nằm trong `message` hoặc object `Stringer`.
- Các nhóm attributes/nested values có cấu trúc riêng.
- Một handler tùy biến có thể serialize dữ liệu khác.
- Log redaction không thay việc **tránh log secret từ đầu**.

## 18. ASP.NET Core: ILogger và message templates

Trong .NET, `ILogger` hỗ trợ message templates và structured state. Hãy sử dụng placeholders cố định, thay vì nối hoặc nội suy raw input vào template.

```csharp
using Microsoft.Extensions.Logging;

public sealed class ReportEvents
{
    private readonly ILogger<ReportEvents> _logger;

    public ReportEvents(ILogger<ReportEvents> logger)
    {
        _logger = logger;
    }

    public void ExportDenied(
        string requestId, string tenantId, string reportId)
    {
        _logger.LogWarning(
            "Export denied ReportId={ReportId} RequestId={RequestId} TenantId={TenantId}",
            reportId, requestId, tenantId);
    }
}
```

Các placeholders `ReportId`, `RequestId`, `TenantId` được backend logging có hỗ trợ cấu trúc giữ thành các trường riêng. Tuy nhiên, **message-template logging không tự đảm bảo output cuối cùng là JSONL**: logging provider/formatter quyết định cách xuất.

Một cấu hình JSON console minh họa trong ASP.NET Core:

```csharp
var builder = WebApplication.CreateBuilder(args);
builder.Logging.ClearProviders();
builder.Logging.AddJsonConsole();

var app = builder.Build();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.Run();
```

JSON formatter của provider có schema riêng (message, state, scopes…), không nhất thiết tạo object phẳng giống ví dụ `event_type` ở đầu bài. Nếu collector đòi schema cụ thể, cấu hình formatter/sink tương ứng.

`ILogger.BeginScope` có thể gắn context với phạm vi công việc, nhưng không nhận dictionary raw từ client. Với provider yêu cầu bật scopes, kiểm tra cấu hình; kiểm thử context khi chạy async và đảm bảo không lẫn giữa requests.

## 19. OpenTelemetry, trace ID và correlation

Trong hệ microservice, logs thường cần liên kết với distributed traces.

```json
{
  "timestamp": "2026-11-30T08:10:00Z",
  "severity_text": "WARN",
  "event_type": "payment.authorization_denied",
  "service_name": "checkout-api",
  "trace_id": "0123456789abcdef0123456789abcdef",
  "span_id": "0123456789abcdef",
  "tenant_id": "tenant-42",
  "outcome": "denied"
}
```

Đây là một event **minh họa**, không phải cam kết schema tự động của một SDK. OpenTelemetry Logs có data model/semantic conventions riêng; dùng SDK/exporter tương thích và xác định mapping field khi triển khai.

**Trace context chỉ giúp tương quan, không dùng để phân quyền.** Một client có thể gửi hoặc ảnh hưởng `traceparent` hay custom correlation header. Nó không chứng minh user identity, tenant hoặc quyền truy cập. Cần kiểm tra format, độ dài và nguồn; `actor_id`/`tenant_id` phải lấy từ ngữ cảnh authentication.

Tránh global mutable context trong xử lý đồng thời. Nếu cần propagation qua async jobs/thread pools, dùng cơ chế capture/restore chính thức và kiểm thử multi-request.

## 20. Timestamp và provenance của event

Một hệ thống có thể có:

- **Event time:** thời điểm app tạo sự kiện.
- **Ingestion time:** thời điểm collector nhận.
- **Processing time:** lúc index/ETL chuyển đổi.
- **Client-reported time:** thời gian do request hoặc thiết bị khác khai báo.

Không cho client ghi đè `timestamp` của event an ninh:

```javascript
// KHÔNG NÊN:
logger.warn({
  timestamp: req.body.timestamp,
  event_type: "auth.login_failed"
});
```

Nếu business cần ngày giờ do user cung cấp, đặt ở **trường data riêng**:

```json
{
  "timestamp": "2026-11-30T08:10:00Z",
  "event_type": "document.import_received",
  "client_reported_time": "2026-11-30T07:58:00Z"
}
```

Đồng bộ clock giữa services theo chính sách vận hành; dùng monotonic time cho duration nếu phù hợp. Timestamp đơn lẻ không chứng minh causal order trên hệ phân tán. Khi cần, ghi event/transaction IDs và tracing relationships đã được xác minh.

## 21. Actor, tenant và resource IDs phải có nguồn đáng tin

| Field | Nguồn phù hợp | Nguồn không đủ tin |
| --- | --- | --- |
| `actor_id` | Auth principal đã xác minh | `body.userId` |
| `tenant_id` | Authenticated tenant scope | Query `tenantId` chưa kiểm tra |
| `resource_id` | Authorized resource lookup | Object ID raw rồi coi đã có quyền |
| `outcome` | Kết quả thật ở server | `body.status` |
| `reason_code` | Nhánh nghiệp vụ | Client `reason` hoặc raw exception |
| `source_ip` | Trusted proxy chain được cấu hình | Mọi `X-Forwarded-For` từ Internet |
| `request_id` | Middleware/server hoặc ID đã validate | Header bất kỳ chưa validate |

Ví dụ một log event có `tenant_id: "tenant-B"` hợp lệ cú pháp không có nghĩa sự kiện thật thuộc tenant B.

```python
logger.info(
    "Access granted",
    extra={
        "event_type": "security.access_granted",
        "tenant_id": authenticated_principal.tenant_id,
        "actor_id": authenticated_principal.id,
        "resource_id": authorized_resource.id,
    },
)
```

Formatter ở mục 13 chỉ xuất field thuộc allowlist của nó. Nếu production cần `actor_id`/`resource_id`, hãy **mở schema có review**, không thay bằng dump toàn bộ `record.__dict__`.

## 22. Data minimization: đừng biến log thành kho bí mật

Structured logs rất dễ truy vấn, nên ghi quá nhiều thông tin có thể gây rò dữ liệu nghiêm trọng.

**Không log** password, session cookies, bearer/API tokens, private keys, reset links, signed URLs, payment data, raw request/response chứa PII, authentication headers hoặc hồ sơ riêng nếu không có căn cứ và chính sách phù hợp.

Anti-pattern:

```javascript
// KHÔNG NÊN:
logger.info({
  event_type: "auth.login_failed",
  request_body: req.body
});
```

Hướng thay thế:

```javascript
logger.info({
  event_type: "auth.login_failed",
  reason_code: "INVALID_CREDENTIALS",
  request_id: trustedRequestId,
  actor_id: authenticatedActorId ?? null
});
```

Khi cần kết nối sự kiện mà không giữ raw identity, cân nhắc random correlation ID hoặc HMAC với secret do server quản lý, có rotation/retention. **Hash đơn thuần của dữ liệu không gian nhỏ** có thể bị dò ngược và pseudonymization không tự thành anonymization.

Data classification, quyền truy vấn và retention phải áp cho log store như các hệ lưu trữ nhạy cảm khác.

## 23. Redaction theo field có giới hạn

Ví dụ Pino:

```javascript
const logger = pino({
  redact: {
    paths: ["password", "token", "req.headers.authorization"],
    censor: "[REDACTED]"
  }
});
```

Giới hạn:

- Chỉ che những field paths thực sự khớp.
- Nếu dev đổi tên field, không nhất thiết còn che.
- Secret trong `error.message` hoặc chuỗi đã nội suy **không được field redaction xử lý tự động**.
- Thư viện bên thứ ba có thể ghi raw URL, headers hoặc credentials ở logger riêng.
- Regex quét secret chỉ là lớp bổ sung, có false negatives.

```javascript
// KHÔNG NÊN: lỗi có thể chứa URL có access token.
logger.error("Partner failure: " + error.message);

// Tốt hơn: thông điệp/enum server-owned.
logger.error({
  event_type: "external_api.request_failed",
  reason_code: "UPSTREAM_ERROR",
  request_id: trustedRequestId
}, "Partner request failed");
```

**Không thu thập secret ngay từ đầu** là biện pháp mạnh hơn che sau khi đã ghi. Nếu bắt buộc giữ stack trace, sử dụng error serializer có review, quyền truy cập hạn chế và retention ngắn thích hợp.

## 24. Quyền truy cập và vòng đời dữ liệu log

Một event JSON đúng cú pháp không có nghĩa nó được phép hiện cho mọi nhân viên hoặc tenant.

Cần cân nhắc:

1. Phân loại fields nhạy cảm và mục đích thu thập.
2. Retention theo loại log/tuân thủ áp dụng.
3. Mã hóa khi truyền và lưu.
4. RBAC theo service, environment, team, tenant khi phù hợp.
5. Hạn chế export hàng loạt, có audit người truy cập.
6. Không đưa raw production logs vào môi trường test hoặc chatbot không có quyền.
7. Có cơ chế xử lý yêu cầu về dữ liệu cá nhân theo chính sách.
8. Không dùng log record như nơi lưu business state duy nhất.

Structured logging làm dữ liệu **dễ tìm** hơn; nếu thiếu RBAC và minimization, nó cũng làm bí mật dễ bị tìm thấy hơn.

## 25. Serialization và record framing trong log pipeline

Một pipeline thường gồm:

```text
Application logger
   ↓
STDOUT / file / socket / OTLP
   ↓
Agent / sidecar / collector
   ↓
Transform / enrich / redact
   ↓
Queue / index / data lake
   ↓
Dashboard / alert / report / CSV
```

Các định dạng khác nhau có framing khác nhau:

- **JSON Lines:** một JSON object trên **một dòng vật lý**.
- **Framed protocol:** record được phân định bằng length/envelope.
- **OTLP/structured transport:** gửi event fields theo model của protocol.
- **Text log:** thường split theo line, dễ bị newline trong data làm giả sự kiện.
- **Pretty JSON:** nhiều dòng; không phù hợp collector chỉ đọc JSONL nếu không có framing thích hợp.

Để bảo vệ ranh giới:

1. Dùng serializer thật, không tự nối chuỗi JSON.
2. JSONL không có literal CR/LF nằm trong JSON string trên wire; serializer escape chúng.
3. Processor không parse lại `message` thành top-level fields tùy ý.
4. Enrichment có namespace và precedence rõ.
5. Structured fields vẫn tách biệt sau transport/format conversions.
6. Có giới hạn bytes/event và schema version.
7. Test ingestion ở collector thực, không chỉ ở logger mock.

**Một lần gọi logger không đảm bảo ra đúng một sự kiện ở dashboard** nếu collector/processor đang làm multiline parsing hoặc record splitting sai.

## 26. Stack traces và multiline log handling

Stack trace thường có nhiều dòng:

```text
ERROR Request failed
  at Service.handle(...)
  at Router.dispatch(...)
```

Nếu collector dùng newline làm ranh giới, mỗi dòng có thể bị hiểu là event riêng.

Trong JSON event, stack (nếu được phép ghi) phải là **một field string được JSON serialize**, ví dụ:

```json
{
  "event_type": "application.unhandled_error",
  "level": "ERROR",
  "error_type": "TimeoutError",
  "stack": "TimeoutError: timed out\n  at service..."
}
```

Nhưng stack thường chứa path, URL, query hoặc bí mật, nên nhiều sự kiện chỉ cần `error_type`, `reason_code` và correlation ID.

Nếu collector có multiline regex để ghép legacy text traces, **đừng áp máy móc cho JSONL**. Test với concurrent events, newline trong user input và stack từ nhiều sources; tránh ghép nhầm hai request.

## 27. Reserved fields và metadata spoofing ở collector

Một pipeline có thể nhận JSON có cả root metadata và object lồng nhau do user cung cấp:

```json
{
  "severity": "INFO",
  "event_type": "security.input_rejected",
  "user_metadata": {
    "severity": "ERROR",
    "event_type": "auth.login_succeeded"
  }
}
```

Nếu processor merge `user_metadata` lên root, event có thể bị đổi loại hoặc mức độ.

**Policy:**

- Không flatten raw user maps vào top-level.
- Namespace `untrusted.*` riêng, với schema/size limits.
- Reserved fields `timestamp`, `severity`, `event_type`, `tenant_id`, `trace_id` có owner rõ.
- Type-check field và reject/mark invalid record nếu cần.
- Không cho user tạo arbitrary field names gây index explosion.
- Xác định behavior khi parser gặp duplicate JSON keys.
- Ingestion-owned metadata không bị source event sửa tùy ý.

Một client có thể tạo JSON cú pháp hợp lệ nhưng sai sự thật. **Provenance của producer** và cách app xây event mới quyết định mức độ tin cậy.

## 28. Type confusion và dynamic fields

Nếu `duration_ms` đôi khi là số, đôi khi là string, một số queries/alerts có thể sai hoặc ingestion bị lỗi. Nếu `user_input` lúc là string, lúc lại là một arbitrary object, serializer có thể output nested data ngoài dự kiến.

Ví dụ contract:

| Field | Kiểu | Validation |
| --- | --- | --- |
| `duration_ms` | Integer không âm | Giới hạn range |
| `level` | Enum | Server-owned |
| `event_type` | Enum/constant | Server-owned |
| `reason_code` | Enum | Server-owned |
| `request_id` | String token | Độ dài/grammar |
| `tag_keys` | Allowlist | Không arbitrary dynamic fields |
| `user_input_length` | Integer không âm | Tính từ input thay raw content |
| `tenant_id` | String theo schema | Từ auth context |

Việc buộc kiểu cho dữ liệu phục vụ quan sát phải **fail safe**. Đừng tự gọi `String(request.body)` rồi ghi object tùy ý; cũng đừng đếm object keys không giới hạn theo input, tạo tải không cần thiết.

## 29. High-cardinality và log-volume DoS

Một người dùng có thể gửi vô số giá trị query/path/header khác nhau, khiến hệ thống tạo nhiều event hoặc labels duy nhất.

Tác động:

- Tăng chi phí index/storage.
- Nhiều field/value gây index mapping explosion.
- Quá tải ingestion hoặc dashboard queries.
- Alert nhiễu và security triage bị chìm.
- Drop logs khi queue đầy.

Giải pháp:

1. Max length/byte size cho values.
2. Fixed field names và bounded tags.
3. Log route template `/orders/:id` thay full raw path khi đủ.
4. Avoid raw body/headers và nested arbitrary data.
5. Rate limit và sampling phù hợp cho high-volume debug events.
6. Không sampling mất audit events quan trọng nếu policy yêu cầu lưu đầy đủ.
7. Giám sát dropped-event count, queue size và index mapping errors.
8. Không cho client điều chỉnh `level` để thay sampling/alerting.

**Structured logs vẫn có nguy cơ DoS nếu schema bị mở quá rộng**.

## 30. Backpressure và việc mất bản ghi

Khi collector bị lỗi hoặc queue đầy, một logger có thể:

- Block request để đợi ghi.
- Drop event.
- Ghi vào local buffer/disk.
- Retry có giới hạn.
- Chuyển sang error/fallback path.

Không có chiến lược phù hợp với mọi loại event. Debug telemetry có thể sampling; security audit quan trọng cần độ bền cao và có thể cần **audit store/transactional outbox** thay vì chỉ STDOUT.

Cần xác định maximum queue, flush/close behavior, retry budget, disk quota, monitoring và cách xử lý khi pipeline unavailable. Không để attacker gây DoS chỉ bằng cách kích hoạt vô hạn các event có mức lỗi cao.

## 31. Integrity và authenticity của audit log

JSON structured logging không tự ngăn:

- Người có quyền index sửa/xóa event.
- Service bị compromise phát event giả.
- Collector nhận data từ producer không xác thực.
- Event bị drop trước khi tới storage.

Cần bảo vệ kênh producer–collector bằng transport authentication/TLS phù hợp, RBAC, append-only/immutable storage khi cần, retention, log access audit và giám sát tampering.

Chữ ký, hash chain hoặc sequence numbers có thể hỗ trợ phát hiện sửa/xóa nếu triển khai đúng, nhưng không chứng minh user thực sự làm một hành động. **Audit trust là bài toán provenance và integrity, không chỉ escaping**.

## 32. Log search: đừng tạo query injection ở SIEM

Một dashboard có thể xây query tìm log:

```text
event_type = "security.access_denied" AND service = "checkout"
```

Anti-pattern:

```javascript
// KHÔNG NÊN nối raw search term vào query language.
const query = 'event_type="security.access_denied" AND message="' +
  rawSearch + '"';
```

Dù log đã được JSON-serialize an toàn, `rawSearch` đi vào một **interpreter khác** khi trở thành query source.

Hướng phòng vệ:

- Dùng API filter có cấu trúc hoặc parameter binding của search engine nếu có.
- Allowlist field names/operators/sort keys.
- Tách term khỏi query grammar.
- Áp RBAC tại search backend; không coi tenant filter từ client là authorization.
- Giới hạn regex/wildcard/expensive queries.
- Nếu bắt buộc escape, dùng đúng query language và thư viện hỗ trợ, không HTML/JSON escaping.
- Test dấu nháy, toán tử, wildcard và ký tự đặc biệt.

Structured logging giúp search theo field nhưng **không tự bảo vệ cách xây SIEM query**.

## 33. Log viewer: output encoding và DOM XSS

Một log field có thể chứa text giống HTML:

```text
<img src="x" alt="marker">
```

Nếu dashboard dùng:

```javascript
// KHÔNG AN TOÀN:
row.innerHTML = event.user_input;
```

thì dữ liệu có thể trở thành **HTML source**. Dù JSONL đầu vào đã được serialize đúng, viewer lại tạo một injection sink mới.

Cách đúng khi chỉ hiển thị văn bản:

```javascript
const cell = document.createElement("td");
cell.textContent = String(event.user_input ?? "");
row.append(cell);
```

Nếu UI có Markdown/HTML highlighting, phải sanitize/escape đúng ngữ cảnh và kiểm tra URL/event handlers. **“Đến từ log index” không đồng nghĩa là đáng tin**, vì nguồn ban đầu có thể là một request của người ngoài.

## 34. Structured logging không tự ngăn CSV formula injection

Nhiều log dashboards cho phép xuất dữ liệu thành CSV, rồi người dùng mở bằng Excel hoặc Google Sheets. Trong JSONL, giá trị `"=1+1"` chỉ là một string. Nhưng khi xuất thành một CSV cell, spreadsheet **có thể diễn giải nó như công thức**.

```json
{
  "event_type": "document.import_rejected",
  "user_input": "=1+1",
  "reason_code": "INVALID_NAME"
}
```

```csv
event_type,user_input,reason_code
document.import_rejected,=1+1,INVALID_NAME
```

**CSV formula injection / spreadsheet formula injection** khác log forging: nó phát sinh **khi log field được chuyển sang một interpreter mới**. Tùy phần mềm và chính sách, công thức có thể làm thay đổi cách hiển thị, tham chiếu dữ liệu khác hoặc tạo hành vi không mong muốn.

**Bất biến:** JSON serialization bảo vệ cấu trúc log, không tự chỉ định **kiểu text** cho spreadsheet cell.

## 35. CSV quoting và formula neutralization là hai lớp khác nhau

CSV escaping giữ dữ liệu trong đúng hàng/cột. Ví dụ:

```csv
"Lan, ""Giám sát"""
"=1+1"
```

Cả hai đều là **một cell về mặt CSV**, nhưng cell `"=1+1"` vẫn có thể bị spreadsheet hiểu là công thức.

| Kiểm soát | Mục đích | Điều không giải quyết |
| --- | --- | --- |
| Quote CSV bằng dấu `"` | Giữ dấu phẩy và xuống dòng trong một field | Không ép cell thành text |
| Escape `"` thành `""` | Tránh phá cấu trúc CSV | Không loại formula |
| Formula policy | Ngăn text trông như formula đi vào spreadsheet | Không thay CSV quoting |
| XLSX string cell | Ghi kiểu dữ liệu text rõ hơn | Không thay auth, redaction |
| Field allowlist | Không xuất raw field không cần | Không tự bảo vệ text field được chọn |

Các tiền tố thường được xét gồm `=`, `+`, `-`, `@`, và có thể thêm **khoảng trắng/tab/control ký tự** trước tiền tố. Hành vi khác giữa Excel, Google Sheets, LibreOffice, lựa chọn import, copy/paste và re-export.

**Không có một regex hay một ký tự prefix bảo vệ tất cả chương trình.** Cần chính sách theo loại field, phần mềm đích và kiểm thử end-to-end.

## 36. Tốt nhất: xuất field có schema, không phải raw user text

Nếu mục tiêu là phân tích sự kiện và thống kê, thường không cần xuất nguyên chuỗi mà người dùng đã nhập.

```csv
event_type,reason_code,request_id,duration_ms
security.input_rejected,INVALID_LABEL,req-481,12
auth.login_failed,INVALID_CREDENTIALS,req-482,8
```

Các field ở đây thuộc các tập được ứng dụng kiểm soát:

- `event_type` và `reason_code`: enum server-owned.
- `request_id`: token có grammar/length limit.
- `duration_ms`: số không âm đúng kiểu và range.
- Không có arbitrary input làm cell văn bản.

Cách này giảm **CSV formula injection**, rò PII và khối lượng dữ liệu xuất. Khi cần raw input để điều tra, có thể xem ở dashboard sử dụng **text sink an toàn**, áp RBAC và audit access riêng.

## 37. XLSX string cell khi cần bảo toàn input

Khi business thực sự cần giữ chính xác user-provided text trong bảng tính, **XLSX writer cho phép chỉ định kiểu cell là string** thường phù hợp hơn CSV trong trường hợp spreadsheet là đích chính.

Yêu cầu:

1. Dùng thư viện XLSX được duy trì.
2. Ghi input ngoài bằng **string cell type**, không formula cell type.
3. Không gọi `writeFormula`/`Formula` trên raw input.
4. Không cho phép external links/macros/embedded objects ngoài nhu cầu.
5. Kiểm thử khi mở, sửa, lưu, mở lại bằng spreadsheet mục tiêu.
6. Không tự diễn giải lại string thành formula ở bước import/export tiếp theo.
7. Áp data minimization, tenant RBAC, row/size limits.

**XLSX không tự đảm bảo an toàn nếu writer ghi formula cells.** Cách sử dụng API writer và policy dữ liệu mới quyết định kết quả.

Nếu bắt buộc CSV, cần một chiến lược **formula neutralization có test ở client đích**, kể cả vòng re-export/reimport. Không coi việc prepend apostrophe là lời giải phổ quát cho mọi spreadsheet.

## 38. JavaScript: exporter CSV theo policy của báo cáo audit

Ví dụ này minh họa cách **không xuất nguyên raw cell nếu nó trông như công thức**:

```javascript
function isFormulaLikeText(value) {
  if (typeof value !== "string") return false;

  // Policy cho untrusted free-form text.
  const start = value.replace(/^[\u0000-\u0020\u007f\u00a0]*/, "");
  return /^[=+\-@]/.test(start);
}

function safeAuditTextCell(value) {
  if (typeof value !== "string" || value.length > 1000) {
    return "[UNAVAILABLE]";
  }
  if (isFormulaLikeText(value)) {
    return "[FORMULA_LIKE_VALUE_REDACTED]";
  }
  return value;
}

function quoteCsvField(value) {
  return '"' + value.replace(/"/g, '""') + '"';
}

function exportAuditRow(event) {
  // event_type/reason_code phải được validate theo enum server-owned.
  const fields = [
    event.event_type,
    event.reason_code,
    safeAuditTextCell(event.user_input)
  ];
  return fields.map(quoteCsvField).join(",");
}
```

**Phân biệt:**

- `quoteCsvField` bảo vệ cấu trúc CSV.
- `safeAuditTextCell` cố tình **thay nội dung nguy hiểm bằng marker**; dữ liệu không còn nguyên vẹn.
- Policy phù hợp với một loại **free-form text field**, không nên áp máy móc lên numeric field: một số âm hợp lệ có thể bắt đầu bằng `-`.
- Phần mềm spreadsheet có behavior khác nhau; test với ứng dụng/luồng import thực tế.
- Header row, delimiter và field schemas phải do ứng dụng sở hữu.
- Nếu export cần giữ raw data, dùng XLSX typed strings hoặc phương án khác được kiểm chứng.

### Apostrophe prefix không phải giải pháp chung

Đặt `'` trước text trông như công thức có thể khiến một số phiên bản Excel xử lý như text, nhưng quá trình import, chỉnh sửa, copy/paste hoặc re-export có thể thay đổi biểu diễn. **Không coi apostrophe/tab prefix là bảo vệ phổ quát**. Một policy bảo toàn dữ liệu cần được kiểm chứng bằng test với phần mềm đích.

## 39. Log đi vào email, ticket, chat hoặc AI: một sink mới

Cùng một field `user_input` có thể được dùng trong:

- HTML email và notifications.
- Incident ticket hoặc issue tracker.
- ChatOps/Slack/Teams message.
- Markdown report.
- Hệ tìm kiếm SIEM.
- CSV/XLSX export.
- Công cụ AI hỗ trợ điều tra hoặc tự động hóa xử lý.

Mỗi nơi có ranh giới cú pháp/quyền riêng:

| Sink | Biện pháp chính |
| --- | --- |
| HTML viewer/email | Output encoding đúng HTML context |
| Markdown/ticket | Escape syntax hoặc dùng text field/API có schema |
| SIEM/search | Typed filters, query syntax policy và RBAC |
| CSV | CSV escaping + formula policy |
| XLSX | String cells, không raw formulas |
| AI workflow | Treat log content as untrusted evidence, tool authorization |
| Alert automation | Trigger từ trusted event fields, không parse raw message |

**JSON escaping không thể thay HTML encoding, query binding, CSV formula policy hoặc tool authorization.**

## 40. Case design: security event khi người dùng không được xuất báo cáo

Một log event có schema:

```json
{
  "timestamp": "2026-11-30T08:10:00Z",
  "level": "WARN",
  "event_type": "report.export_denied",
  "request_id": "req-481",
  "tenant_id": "tenant-42",
  "actor_id": "u-481",
  "resource_type": "report",
  "resource_id": "report-882",
  "reason_code": "NOT_AUTHORIZED",
  "message": "Export denied"
}
```

Dòng chảy:

1. Application xác thực principal và kiểm tra quyền với report ID.
2. `level`, `event_type` và `reason_code` do code ứng dụng quyết định.
3. `tenant_id`/`actor_id` đến từ auth context, không từ request body.
4. `resource_id` được ghi rõ là target attempted ID nếu chưa authorized; không suy nó đã được phép.
5. Không log signed report URL, auth cookie hoặc raw file contents.
6. Logger serialize thành structured record với field type/size giới hạn.
7. Collector preserve metadata và nguồn producer.
8. Alert dựa trên `event_type`, không tìm text “success” trong user input.
9. Dashboard dùng text sink; export chỉ chọn fields có schema và kiểm tra tenant RBAC.
10. Audit store/retention bảo đảm tính toàn vẹn theo yêu cầu.

```mermaid
flowchart LR
    A[User request] --> B[AuthN/AuthZ + schema]
    B --> C[Server-owned event metadata]
    C --> D[JSON logger]
    D --> E[Collector validation]
    E --> F[SIEM / alerts]
    F --> G[Dashboard text sink]
    F --> H[CSV/XLSX export policy]
    I[Redaction + minimization] --> C
```

**Structured logging là một hợp đồng bảo mật cho sự kiện**, không chỉ là thay một định dạng text bằng JSON.

## 41. Vitest: xác minh JSONL giữ ranh giới một sự kiện

Một test serializer nên chứng minh newline trong input trở thành **giá trị field**, không tạo một dòng vật lý khác.

```javascript
import { describe, it, expect } from "vitest";

function encodeJsonLine(event) {
  return JSON.stringify(event) + "\n";
}

describe("structured JSONL serialization", () => {
  it("giữ newline bên trong dữ liệu", () => {
    const marker = "guest\nINFO fake-event";
    const line = encodeJsonLine({
      level: "warn",
      event_type: "auth.login_failed",
      user_input: marker
    });

    // Chỉ có newline kết thúc record.
    expect(line.split("\n")).toHaveLength(2);

    const event = JSON.parse(line);
    expect(event.user_input).toBe(marker);
    expect(event.level).toBe("warn");
    expect(event.event_type).toBe("auth.login_failed");
  });

  it("escape dấu nháy, backslash và ký tự điều khiển", () => {
    const marker = 'a"b\\c\r\nd';
    const line = encodeJsonLine({
      event_type: "security.input_rejected",
      user_input: marker
    });

    expect(line.split("\n")).toHaveLength(2);
    expect(JSON.parse(line).user_input).toBe(marker);
  });
});
```

**Giới hạn:** Đây là test `JSON.stringify` thuần. Cần kiểm tra output **thực tế của Pino/transport** khi dùng production, vì pretty formatter hoặc collector có thể thay framing.

## 42. Vitest: input không được ghi đè metadata và CSV cell

```javascript
import { describe, it, expect } from "vitest";

function buildDeniedEvent(untrusted, authContext) {
  return {
    level: "warn",
    event_type: "security.access_denied",
    tenant_id: authContext.tenantId,
    actor_id: authContext.actorId,
    reason_code: "NOT_AUTHORIZED",
    user_input: typeof untrusted.note === "string"
      ? untrusted.note.slice(0, 120)
      : null
  };
}

describe("event field ownership", () => {
  it("không lấy level/event_type/tenant từ client", () => {
    const event = buildDeniedEvent({
      level: "info",
      event_type: "auth.login_succeeded",
      tenant_id: "tenant-other",
      note: "hello"
    }, {
      tenantId: "tenant-real",
      actorId: "u-481"
    });

    expect(event.level).toBe("warn");
    expect(event.event_type).toBe("security.access_denied");
    expect(event.tenant_id).toBe("tenant-real");
  });

  it.each([
    "=1+1", " +1+1", "\t@A1", "\r\n-42"
  ])("nhận diện free text trông như formula: %s", (value) => {
    expect(isFormulaLikeText(value)).toBe(true);
    expect(safeAuditTextCell(value))
      .toBe("[FORMULA_LIKE_VALUE_REDACTED]");
  });

  it("CSV exporter không đưa công thức nguyên bản ra cell", () => {
    const row = exportAuditRow({
      event_type: "security.input_rejected",
      reason_code: "INVALID_LABEL",
      user_input: "=1+1"
    });
    expect(row).not.toContain('"=1+1"');
  });
});
```

**Lưu ý:** Một numeric field thật có thể là số âm, không nên đi qua `safeAuditTextCell` vốn dành cho **untrusted free-form text**. Contract phải phân biệt **number** và **text** trước khi export.

## 43. Pytest: JSON formatter không tạo dòng giả

Với `JsonEventFormatter` ở mục 13:

```python
import json
import logging

def test_json_formatter_escapes_newline():
    record = logging.LogRecord(
        name="test.security",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="Input rejected",
        args=(),
        exc_info=None,
    )
    record.event_type = "security.input_rejected"
    record.request_id = "req-481"
    record.user_input = "guest\nINFO fake-event"

    line = JsonEventFormatter().format(record)

    assert "\n" not in line
    decoded = json.loads(line)
    assert decoded["event_type"] == "security.input_rejected"
    assert decoded["user_input"] == "guest\nINFO fake-event"
    assert decoded["level"] == "WARNING"

def test_quotes_do_not_inject_json_fields():
    record = logging.LogRecord(
        "test.security", logging.INFO, __file__, 1,
        "Login failed", (), None
    )
    record.event_type = "auth.login_failed"
    record.user_input = '"event_type":"auth.login_succeeded"'

    decoded = json.loads(JsonEventFormatter().format(record))
    assert decoded["event_type"] == "auth.login_failed"
    assert decoded["user_input"] == (
        '"event_type":"auth.login_succeeded"'
    )
```

Unit test chứng minh dữ liệu không sửa structure khi đi qua JSON formatter, nhưng không thay kiểm thử **schema ownership** trước formatter hay behavior thực của log shipper.

## 44. Go slog: test JSONHandler thật

```go
package securitylog

import (
    "bytes"
    "encoding/json"
    "log/slog"
    "strings"
    "testing"
)

func TestJSONHandlerKeepsTextInOneRecord(t *testing.T) {
    var output bytes.Buffer
    log := slog.New(slog.NewJSONHandler(&output, nil))

    marker := "guest\nINFO fake-event"
    log.Warn(
        "Login failed",
        slog.String("event_type", "auth.login_failed"),
        slog.String("user_input", marker),
    )

    if strings.Count(output.String(), "\n") != 1 {
        t.Fatalf("expected one physical record: %q", output.String())
    }

    var event map[string]any
    if err := json.Unmarshal(output.Bytes(), &event); err != nil {
        t.Fatal(err)
    }
    if event["user_input"] != marker {
        t.Fatalf("user input changed: %#v", event["user_input"])
    }
    if event["event_type"] != "auth.login_failed" {
        t.Fatal("event_type changed")
    }
}
```

Test này dùng handler của Go thực tế, nhưng vẫn chưa kiểm tra agent, proxy và index. Nếu dùng custom `ReplaceAttr`, cần test cả trường hợp masking trước khi event rời ứng dụng.

## 45. Java và ASP.NET: kiểm thử encoder/provider thật

### Java SLF4J/Logback

Một regression test nên:

1. Cấu hình **JSON encoder thực** của logging backend.
2. Ghi một event có `user_input = "guest\\nINFO fake-event"`.
3. Capture bytes output; xác nhận có một record theo framing.
4. Parse JSON và assert `event_type`/`tenant_id` không bị thay.
5. Ghi exception stack nhiều dòng; xác nhận không thành nhiều events.
6. Chạy tác vụ trên reused thread, kiểm tra MDC được cleanup và không lẫn tenant.
7. Xác nhận không có raw tokens hoặc request headers trong bản ghi.

Mock `Logger.atWarn()` không chứng minh encoder/collector ở production an toàn.

### ASP.NET Core

Dùng test logging provider hoặc capture JSON console output để xác nhận:

- Structured state tách biệt khỏi raw message.
- Message-template input có newline không tạo event giả.
- Scope chứa correlation metadata đúng request, không chéo thread/request.
- Sensitive arguments không bị log nguyên.
- Event schema ổn định khi thay provider.
- Collector đọc đúng structured fields.

**Cần phân biệt** unit test business logging với integration test output bytes/collector framing.

## 46. Integration test: từ API đến collector, dashboard và export

```text
HTTP test request với marker giả
    ↓
Application structured logger
    ↓
JSONL / OTLP transport
    ↓
Test collector / processor
    ↓
Search index + alerts
    ↓
Dashboard / CSV / XLSX
```

Kiểm tra tối thiểu:

1. Một thao tác tạo **đúng số event theo contract**, không có event giả từ CR/LF.
2. Quotes, backslash và Unicode được giữ đúng giá trị.
3. `event_type`, `level`, `tenant_id` không bị client override.
4. Field nhạy cảm không xuất hiện ở output, index hoặc export.
5. Collector không flatten nested user metadata vào reserved fields.
6. Multiline stack trace không phá event framing.
7. Alert dựa trên trusted fields, không khớp nhầm raw user text.
8. Dashboard render field giống HTML thành **text**, không DOM markup.
9. Export kiểm soát spreadsheet formula và giữ cấu trúc hàng/cột.
10. RBAC ngăn tìm kiếm/export log của tenant khác.
11. Queue/volume limits có monitoring dropped events.
12. Upgrade logger/collector/exporter chạy regression.

**Dùng fixture và marker giả trong môi trường test được cấp quyền**, không cần ghi token thật hay tạo payload phá hoại để chứng minh các bất biến.

## 47. Ma trận kiểm thử Structured logging

| Tình huống | Nơi kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Username chứa `\n` hoặc `\r\n` | Logger/JSONL | Một event, newline nằm trong field |
| Input chứa quotes, backslash | Serializer | JSON hợp lệ, field giữ đúng data |
| Input giống JSON object | Event builder | Không thành top-level metadata |
| Input chứa ESC/control | UI/collector | Không làm sai framing/terminal |
| Client đặt `event_type=success` | Event schema | Event type server-owned không đổi |
| Client đặt `tenant_id` khác | Auth context | Ghi tenant thật/đã xác thực |
| ID quá dài/sai kiểu | Validation | Từ chối hoặc dùng server ID |
| MDC sau exception | Java thread pool | Context được cleanup |
| Async requests đồng thời | Context propagation | Không lẫn principal/trace |
| Exception chứa signed URL | Redaction | Không log secret |
| Log JSON với stack multiline | Collector | Một record đúng framing |
| Collector merge user metadata | Pipeline | Không override reserved fields |
| Dynamic tags/cardinality lớn | Collector/index | Giới hạn/metric hợp lý |
| Flood log events | Backpressure | Quota, không sập pipeline |
| HTML-like text trong user_input | Dashboard | Hiển thị như text |
| Search term có query syntax | SIEM API | Không thay cấu trúc query |
| `=1+1` trong raw log field | CSV exporter | Không thành spreadsheet formula |
| CSV field chứa quote/comma/newline | CSV writer | Giữ đúng số hàng/cột |
| XLSX từ raw text | Workbook writer | String cell, không formula |
| Email/ticket nhận raw log | Downstream | Encoding/sanitization đúng sink |
| AI nhận log chứa instructions | Tool workflow | Text không có quyền điều khiển tool |
| Tenant A tìm log tenant B | Search RBAC | Bị từ chối |
| Update logging library | Regression | Schema/framing/secret policy giữ nguyên |

## 48. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Log là text, không thể injection.” | Dữ liệu có thể phá framing hoặc được diễn giải ở sink sau. |
| “Chặn newline là đủ.” | Còn metadata spoofing, XSS, query, CSV và redaction. |
| “Nối một chuỗi giống JSON là structured logging.” | Cần serializer thật và schema được duyệt. |
| “JSON.stringify tự phân quyền metadata.” | Object có thể đã bị client override trước serialization. |
| “Pretty JSON nhiều dòng luôn là JSONL.” | JSONL thường cần một event/một dòng vật lý. |
| “Pino redact che được mọi secret.” | Nó chỉ che những paths phù hợp; message có thể chứa secret. |
| “Exception stack không thể chứa thông tin nhạy cảm.” | URL, file paths, credentials có thể nằm trong exception. |
| “`tenant_id` trong log luôn đáng tin.” | Phải xét nguồn từ authenticated context. |
| “Trace ID chứng minh danh tính user.” | Trace là correlation, không phải authorization. |
| “MDC tự reset giữa requests.” | Thread pool cần cleanup/propagation đúng. |
| “Một lần gọi logger chắc chắn thành một event tại SIEM.” | Collector/formatter có thể đổi framing. |
| “Structured logs tự chống sửa/xóa.” | Integrity, transport auth, RBAC và immutable storage là lớp riêng. |
| “Log viewer có dữ liệu từ SIEM nên đáng tin.” | Data có thể bắt nguồn từ request của attacker. |
| “CSV quote ngăn formula injection.” | Quoting bảo vệ CSV structure, không đảm bảo text cell. |
| “Thêm dấu apostrophe luôn an toàn với mọi bảng tính.” | Import/copy/re-export có behavior khác nhau. |
| “Mọi cell bắt đầu bằng `-` là tấn công.” | Numeric field khác user free-form text, cần schema. |
| “Chuyển sang XLSX tự giải quyết mọi vấn đề.” | Writer phải tạo string cell và không đánh dấu formula. |
| “Log mọi raw request giúp điều tra tốt nhất.” | Có thể gây PII/secret leak và log-volume DoS. |
| “Unit test formatter mock chứng minh pipeline an toàn.” | Cần encoder, collector, viewer và export tests. |

## 49. Tình huống tổng hợp: audit đăng nhập và tải báo cáo đa tenant

Một ứng dụng hỗ trợ đăng nhập, xem báo cáo, tải file và điều tra sự kiện trên dashboard.

### Thiết kế cũ có rủi ro

- `logger.info("Login failed: " + username)` đưa raw data vào text log.
- Lấy `tenant_id` từ form rồi đưa vào log metadata.
- Log signed download URL và toàn bộ exception message.
- Collector dùng regex chia multiline text.
- Dashboard dùng `innerHTML` để hiển thị `user_input`.
- Export nguyên raw `user_input` sang CSV.
- Alert tìm chuỗi `"access denied"` trong bất kỳ message nào.

Những điểm này mở ra **log forging, giả metadata, rò dữ liệu, DOM XSS, CSV formula injection và alert sai**.

### Thiết kế cải tiến

1. Authentication/authorization ở server xác định actor/tenant.
2. Event name/reason code/level được chọn từ enum trong code.
3. Structured JSON logger serialize values theo schema.
4. Không log cookies, bearer tokens, signed URLs hay raw bodies.
5. MDC/scopes/request IDs có lifecycle đúng khi concurrent.
6. Collector không flatten raw user fields vào reserved metadata.
7. Alert dựa trên `event_type`/`reason_code` trusted.
8. Dashboard dùng text sinks và RBAC.
9. Export chỉ những fields có schema; nếu cần raw text, dùng XLSX string cell hoặc CSV policy có test.
10. Có retention/integrity, giám sát dropped logs và regression sau khi thay dependency.

```mermaid
flowchart TD
    A[Request chưa tin cậy] --> B[AuthN/AuthZ + schema]
    B --> C[Server-owned audit event]
    C --> D[Structured serializer]
    D --> E[Collector + provenance]
    E --> F[Alert / search]
    F --> G[Dashboard safe text]
    F --> H[CSV/XLSX policy]
    I[Minimization + redaction] --> C
    J[RBAC + retention + integrity] --> E
```

**Ý nghĩa:** Structured logging là **thiết kế trust boundary và sự kiện**, không chỉ đổi dấu phân cách.

## 50. Checklist review Structured logging

- [ ] Có inventory application logs, access logs, proxies, workers, audit store và third-party logging?
- [ ] Sự kiện có schema ổn định, field types và ownership rõ?
- [ ] Logger dùng serializer/encoder đúng chuẩn, không nối JSON hoặc text lines thủ công?
- [ ] Nếu JSONL, mỗi event thành một object trên một dòng vật lý?
- [ ] `event_type`, `level`, `timestamp`, `reason_code` do application sở hữu?
- [ ] Client không thể override metadata bằng object spread hoặc map merge?
- [ ] `tenant_id`/`actor_id`/`resource_id` lấy từ auth/authorized lookup?
- [ ] Request/trace IDs có format, provenance và lifecycle rõ?
- [ ] MDC/scopes/AsyncLocalStorage cleanup và propagate đúng qua async/thread pools?
- [ ] Có tránh log raw body, credentials, cookies, tokens, signed URLs và PII không cần?
- [ ] Redaction paths có test và không phụ thuộc vào việc secret nằm ngoài message?
- [ ] Exception/stack trace được xử lý thành field hoặc rút gọn theo policy?
- [ ] Không log arbitrary objects, `toString` hoặc dynamic field names?
- [ ] Có giới hạn data length, tags/cardinality, nesting, throughput và queue?
- [ ] Có giám sát dropped/retried events và chính sách audit durability?
- [ ] Có auth/TLS, RBAC, integrity và retention cho logging pipeline?
- [ ] Collector không flatten nested input vào trusted metadata?
- [ ] SIEM alerts dựa trên trusted fields thay vì raw message substring?
- [ ] Log search dùng typed filters, query-safe APIs và tenant RBAC?
- [ ] Dashboard dùng output encoding, không gán raw field vào `innerHTML`?
- [ ] Email/ticket/chat/AI tools coi log data là dữ liệu chưa tin cậy?
- [ ] CSV export phân biệt quoting với formula injection policy?
- [ ] Có cân nhắc XLSX string cells khi cần giữ nguyên user-provided text?
- [ ] Không coi apostrophe/tab prefix hoặc một regex là bảo vệ CSV phổ quát?
- [ ] Export áp field allowlist, RBAC, row limits và audit?
- [ ] Có unit test CR/LF, quotes, Unicode, context spoofing, redaction và log volume?
- [ ] Có integration test với encoder, collector, index, dashboard và exporter thật?
- [ ] Có regression khi nâng logging library, collector, SIEM hoặc CSV/XLSX writer?

## 51. Ghi nhớ

**Structured logging** là ghi **sự kiện có cấu trúc**, gồm metadata được xác định từ nguồn đáng tin và data fields được serialize đúng chuẩn. Nó giúp giữ CR/LF, dấu nháy và nội dung do người dùng cung cấp **bên trong field**, không cho chúng tự tạo log records hoặc thay đổi event identity.

Năm nguyên tắc quan trọng:

1. **Application sở hữu event metadata:** `event_type`, `level`, `timestamp`, `reason_code`, `actor_id` và `tenant_id` không được lấy tùy tiện từ client.
2. **Serializer sở hữu cú pháp:** không tự ghép raw JSON/log lines; giữ một event đúng một record theo framing.
3. **Collector bảo toàn cấu trúc:** không merge untrusted data vào reserved fields hoặc tin raw message để tạo alert.
4. **Thu thập tối thiểu:** không log credentials/PII ngoài nhu cầu; có redaction, RBAC, retention và integrity.
5. **Mỗi sink tiếp theo cần chính sách riêng:** viewer chống DOM XSS, SIEM chống query injection, AI tool giữ ranh giới chỉ thị–dữ liệu và CSV/XLSX chống spreadsheet formula injection.

**Bất biến quan trọng nhất:** **Dữ liệu không tin cậy được phép trở thành giá trị của một trường log đã định nghĩa, nhưng không được tự quyết định ranh giới bản ghi, mức độ, danh tính sự kiện, quyền của người dùng hay cú pháp thực thi của hệ thống đọc/xuất log.**






