# Đã có logging an toàn: Checklist production cho hệ thống phòng chống injection

## 1. “Đã có logging an toàn” nghĩa là gì?

**Logging an toàn** là khả năng hệ thống ghi, vận chuyển, lưu trữ, tìm kiếm và sử dụng các bản ghi vận hành/bảo mật **mà không tự tạo thêm lỗ hổng injection, rò rỉ thông tin hoặc gây cạn tài nguyên**. Đối với checklist đưa ứng dụng lên production, câu hỏi **“Đã có logging an toàn?”** không được trả lời chỉ bằng “đã gọi hàm `logger.info`” hoặc “đã có dashboard”.

Một ứng dụng có thể tạo logs nhưng chưa an toàn nếu:

- Ghi trực tiếp request có newline vào bản ghi văn bản, khiến attacker **giả mạo nhiều dòng log**.
- Ghi `Authorization`, cookies, tokens, mật khẩu, SQL bind values, raw prompt hoặc dữ liệu khách hàng.
- Cho log viewer hiển thị field do attacker kiểm soát như HTML không encode đúng context.
- Dùng input làm event labels, trace ID, metric tag hoặc index name, tạo **high cardinality/cost tăng mạnh**.
- Gắn nhãn “SQL injection confirmed” chỉ dựa vào một chuỗi đáng ngờ.
- Trộn audit events với debug logs mà không có quyền, retention hoặc integrity protection.
- Để collector đồng bộ bị nghẽn, làm request threads chờ hoặc mất logs mà không phát hiện.
- Dùng regex/parser/search query không an toàn để xử lý logs, tạo **injection boundary thứ hai**.

### 1.1. Vị trí trong module

Bài **“Đã có logging an toàn”** thuộc chương **Checklist production** của **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như **lệnh, truy vấn hoặc cú pháp thực thi**, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật cốt lõi là **tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh**.

Logging phải áp dụng đúng nguyên tắc ấy: **dữ liệu do client, đối tác, file, worker, cơ sở dữ liệu hoặc LLM tạo ra không được quyền điều khiển định dạng log, truy vấn log store, giao diện hiển thị hoặc hành động ứng phó**.

### 1.2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa `PASS / NEEDS_FIX / BLOCKED / NOT_APPLICABLE` cho logging production.
2. Thiết kế **structured events, schema, IDs đáng tin, UTC timestamps** và taxonomy lỗi.
3. Ngăn **log injection/log forging** qua CRLF, Unicode controls và delimiters.
4. Phân biệt JSON serialization, log viewer HTML encoding và search-query parameterization.
5. Thiết kế **field allowlist**, secrets/PII minimization và hạn chế stack traces.
6. Chọn signals cho **SQLi, NoSQL injection, OS command, LDAP/XPath, SSTI, XSS, prompt injection** mà không ghi raw payloads.
7. Bảo vệ **audit, trace metadata, collectors/index/search, RBAC và retention**.
8. Kiểm soát **log flooding, high cardinality, backpressure và mất logs**.
9. Viết ví dụ logger an toàn trong Python, Node.js và các stacks khác.
10. Tạo ma trận kiểm thử, checklist có bằng chứng và quy trình xử lý trước go-live.

## 2. Phân biệt application log, security event, audit, trace và metric

### 2.1. Không có một loại log đáp ứng mọi mục đích

| Loại | Công dụng | Ví dụ | Không nên suy ra |
| --- | --- | --- | --- |
| **Application log** | Vận hành và debug. | `database_query_failed`. | Error = hệ thống bị tấn công. |
| **Security event** | Phát hiện/điều tra vi phạm policy. | `input_schema_rejected`, `tool_action_denied`. | Pattern hit = exploit confirmed. |
| **Audit record** | Ai làm gì, trên resource nào, kết quả gì. | `policy_exception_approved`. | Debug log là bằng chứng bất biến. |
| **Distributed trace** | Liên kết thời gian/flow giữa services. | Trace ID và spans. | Trace cần full body/headers. |
| **Metric** | Tỷ lệ, độ trễ, alerts. | `validation_rejected_total`. | Counter cho biết root cause. |
| **Access log** | Request tại ingress/proxy. | Method, route template, status. | Raw URL/query an toàn để lưu nguyên. |

### 2.2. Một sự kiện có thể tạo nhiều tín hiệu

Một request bị reject vì field kiểu sai có thể phát:

- Security event `input_validation_rejected` với `reasonCode=INVALID_TYPE`.
- Metric counter theo **route template và reason enum**.
- Trace span status/error label.
- HTTP response 400/422 với public error code ổn định.

Các signals này có **mục đích khác nhau**; không sao chép raw payload sang tất cả.

### 2.3. Audit và forensic có yêu cầu riêng

Audit records về thay đổi quyền, policy, secrets, critical config hoặc phê duyệt cần **identity, provenance được xác minh, chống sửa/xóa, retention và audit đối với quyền đọc**. Có debug logs mà tài khoản app vẫn tự xóa được mọi audit records **chưa đạt production checklist**.

## 3. Threat model của logging pipeline

### 3.1. Dữ liệu nào có thể ít tin cậy?

- HTTP query string, body, headers, cookies, user-agent, referer.
- Tên file, document metadata, CSV/JSON/XML, email subject/body.
- DB records được tạo bởi users/import partners.
- Queue messages, webhook responses, search results, RAG chunks.
- LLM outputs, tool results, downstream error messages.
- CI jobs, build output, container stdout/stderr.
- Log lines từ dịch vụ hoặc environments khác.

### 3.2. Một log đi qua nhiều interpreter boundaries

~~~mermaid
flowchart LR
    U["Untrusted input"] --> A["API / worker"]
    A --> B["Event schema + safe serializer"]
    B --> C["Stdout / transport"]
    C --> D["Collector / shipper"]
    D --> E["Index / search store"]
    E --> F["Dashboard / alerts"]
    E --> G["Incident tooling / exports"]
    F --> H["Operator"]
    G --> I["Automation / ticket"]
    U -. "Attempts log syntax" .-> C
    U -. "Attempts HTML/query syntax" .-> F
~~~

**Mỗi mũi tên** là ranh giới riêng: JSON được tạo đúng ở app có thể bị collector parse lại, search engine hiểu thành query syntax, dashboard render thành HTML hoặc incident script đọc như shell command. Bảo vệ phải đúng **context của từng interpreter**.

### 3.3. Tài sản cần bảo vệ

1. **Integrity:** event name, timestamp, actor/tenant, result và severity không bị giả mạo.
2. **Confidentiality:** không lộ tokens, PII, secrets, SQL values qua logs.
3. **Availability:** logger, queue/collector và log store không bị flood, timeout hoặc OOM.
4. **Traceability:** request → trace → policy decision → resource action có đủ IDs đáng tin.
5. **Access control:** chỉ xem logs/tenants được phép.
6. **Data lifecycle:** retention, deletion, legal hold (nếu áp dụng), exports và audit.
7. **Detection quality:** phân biệt dấu hiệu với khai thác được xác nhận.

### 3.4. Tác động thực tế

**Log forging** che events thật bằng dòng giả; **data leakage** tạo sự cố ngay cả khi ứng dụng dùng parameterized SQL; **stored XSS** trong log viewer nhắm vào analyst; **log flooding** làm mất telemetry; **unsafe automation** có thể chuyển field log thành command hoặc tool action.

## 4. PASS cho logging production phải có bằng chứng

### 4.1. Một evidence record minh họa

~~~text
Control ID: LOG-CRLF-01
Scope: gateway and orders-api production
Configuration: structured JSON logger + collector pipeline v4
Test ID: test_log_newline_is_single_json_event
Observed output: one parseable event, event type unchanged
Owner: platform-security
Policy version: logging-prod-v2
Result: PASS
~~~

Screenshot một dashboard có dòng “No errors” **không** phải bằng chứng toàn diện.

### 4.2. Bốn trạng thái nghiệm thu

| Trạng thái | Diễn giải | Hành động |
| --- | --- | --- |
| **PASS** | Cấu hình và test/observation chứng minh control hoạt động. | Tiếp tục gate. |
| **NEEDS_FIX** | Phát hiện sai lệch hoặc không đạt điều kiện. | Sửa, chạy lại. |
| **BLOCKED** | Thiếu bằng chứng hoặc required check lỗi/không chạy. | Không tuyên bố production-ready. |
| **NOT_APPLICABLE** | Không có bề mặt liên quan, có lý do và owner. | Ghi rõ, không bỏ trống. |

### 4.3. Gắn evidence với bản triển khai

Test từ staging cũ chưa chứng minh production mới có cùng config nếu collector/parser thay đổi. Ghi **commit/build, logger config, collector version, environment, test ID và timestamp**; chạy lại khi schema, transport hoặc viewer thay đổi.

### 4.4. Không đánh PASS vì không có incident

Không có alert trong thời gian dài không chứng minh **không log forging, không rò dữ liệu hay audit integrity**. Checklist phải có **positive/negative tests, config review, smoke test được phép và monitoring health**.

## 5. Thiết kế structured event schema

### 5.1. Event minh họa

~~~json
{
  "schemaVersion": 1,
  "timestamp": "2026-11-30T10:00:00.000Z",
  "level": "WARN",
  "event": "input_validation_rejected",
  "service": "orders-api",
  "environment": "production",
  "requestId": "rq-7e4a9d",
  "traceId": "d4f3c2a1b0e9876543210fedcba98765",
  "route": "/orders/{orderId}",
  "method": "GET",
  "reasonCode": "INVALID_ORDER_ID",
  "outcome": "REJECTED",
  "inputLength": 72,
  "inputLengthUnit": "bytes",
  "rawInputIncluded": false
}
~~~

Đây là **dữ liệu mô phỏng**. Timestamp UTC, event/reason enums, route template và request ID do server cấp; không đưa full URL/query string vào `route`.

### 5.2. Field contracts

| Field | Kiểu | Quy tắc |
| --- | --- | --- |
| `schemaVersion` | Integer | Version đã hỗ trợ. |
| `timestamp` | UTC ISO-8601 | Server/collector trusted clock. |
| `level` | Enum | Không nhận giá trị từ request body. |
| `event` | Enum | Server-owned event taxonomy. |
| `service/environment` | Server config | Không để user ghi đè. |
| `requestId/traceId` | Validated ID | Sinh hoặc xác minh trước khi tin. |
| `route` | Route template | Không raw URL chứa tokens. |
| `reasonCode` | Enum | Mã ổn định, không raw exception text. |
| `outcome` | Enum | `REJECTED/BLOCKED/COMPLETED/UNKNOWN` theo evidence. |
| `inputLength` | Bounded integer | Chỉ ghi nếu cần; khai đơn vị. |
| `rawInputIncluded` | Boolean | Mặc định `false`. |

### 5.3. Event data types phải cố định

`status=200` là số, `event="tool_action_denied"` là enum string, `attempts=3` là số. Tránh tạo một chuỗi free-text rồi để collector “đoán” schema bằng regex.

### 5.4. Không cho client ghi đè fields hệ thống

~~~javascript
// KHÔNG NÊN: req.body có thể ghi đè event, level.
const event = { event: "access_denied", ...req.body };
logger.warn(event);

// NÊN: field names do server sở hữu.
logger.warn({
  event: "access_denied",
  reasonCode: "RESOURCE_FORBIDDEN",
  inputLength: calculatedInputLength
});
~~~

Dùng **server-owned allowlist**, không deep merge user data vào event metadata.

## 6. Log forging và CRLF injection

### 6.1. Cơ chế

User kiểm soát `username` hoặc `userAgent`, chèn newline rồi text trông như một log header. Nếu service ghi:

~~~text
WARN Login failed for user=<raw username>
~~~

thì một event có thể thành **nhiều dòng có vẻ độc lập**. Đây là log forging: nguồn bên ngoài điều khiển **record boundary và metadata bề ngoài**.

### 6.2. Anti-pattern trong logger

~~~python
# KHÔNG NÊN với raw text line format.
logger.warning("Login failed for user=" + supplied_username)
~~~

Thay nối chuỗi bằng `logger.warning("...%s", value)` **chưa chắc chống log forging** nếu formatter vẫn in raw newline. Cần kiểm **serialized output và collector behavior** thực.

### 6.3. Phòng vệ

- Record format có serializer đúng, ví dụ **JSON Lines một event/line**.
- Untrusted text chỉ là **string value field**, không event name/level/timestamp.
- Validate correlation identifiers hoặc cấp từ gateway.
- Test end-to-end logger → shipper → index → UI vẫn **một event**.
- Log viewer encode theo HTML/DOM context.
- Bound field lengths, event rate và queue capacity.
- Không nhầm escaping phục vụ logging với business validation.

### 6.4. Không có sanitizer chung cho mọi downstream

JSON string escaping giữ record cấu trúc; HTML encoding bảo vệ UI; binding bảo vệ log search query; safe argv bảo vệ shell export. **Mỗi interpreter cần phòng vệ riêng**.

## 7. JSON Lines và serialization chuẩn

### 7.1. Mỗi record phải có ranh giới rõ

**JSON Lines (JSONL)** thường biểu diễn mỗi event bằng một JSON object trên một dòng vật lý. Giá trị string được serializer escape theo JSON grammar, thay vì tự ghép quote/newline bằng phép cộng string.

~~~python
# KHÔNG NÊN: raw value làm hỏng JSON structure.
line = '{"event":"lookup_failed","user":"' + user_name + '"}'

# NÊN: field names do ứng dụng sở hữu, dùng serializer.
import json

line = json.dumps(
    {
        "event": "lookup_failed",
        "reasonCode": "INVALID_IDENTIFIER",
        "userLength": len(user_name),
    },
    ensure_ascii=True,
    allow_nan=False,
    separators=(",", ":"),
)
~~~

Ví dụ đúng **không ghi raw username** nếu nghiệp vụ không cần. `ensure_ascii=True` là tùy chọn hữu ích để escape Unicode code points không-ASCII; tính đúng đắn cấu trúc đến từ **JSON serializer**.

### 7.2. Một event không đồng nghĩa một dòng khi collector cấu hình sai

Nếu logger tạo JSONL chuẩn nhưng shipper bật **multiline heuristic** sai, hoặc collector lấy `message` rồi split thành records mới, log forging có thể xuất hiện tại downstream. Test phải đi tới **log store** chứ không dừng ở unit test `json.dumps`.

### 7.3. Không tự serialize exception object tùy ý

~~~python
# KHÔNG NÊN:
logger.error(json.dumps(request.__dict__, default=str))
~~~

`request.__dict__` hoặc string representation của exception có thể kéo theo headers, tokens, full body và objects. Structured logger chỉ nhận **typed fields từ event schema**.

### 7.4. Một event phải là object, không là arbitrary JSON

Một JSONL record chứa root string, array hoặc number có thể khiến collector diễn giải khác policy. Schema cần quy định **root object, field types, required fields, max nesting, max record bytes và unknown-field policy**.

### 7.5. Lỗi serializer

Nếu một field bất thường làm serialization fail, không retry cùng object vô hạn. Ghi **bounded internal failure counter** hoặc fallback event tối thiểu không chứa raw data; với audit event bắt buộc, xử lý lỗi theo **transaction/durability policy** thay vì giả định đã ghi.

## 8. Unicode, control characters và hiển thị

### 8.1. Ngoài CRLF còn gì?

Tab, carriage return, ANSI escape, bidi formatting và zero-width characters có thể làm text **khó đọc hoặc trông khác bytes gốc** trong terminal, tickets hoặc dashboard. JSON serializer xử lý syntax record; viewer cần thể hiện controls an toàn.

### 8.2. Tách ba nhiệm vụ

1. **Serialize:** Không để untrusted strings làm vỡ event boundaries.
2. **Render:** Dùng DOM text APIs hoặc HTML encoding, có tùy chọn hiển thị escaped representation.
3. **Identify:** Actor/resource IDs do server cấp hoặc validate, không nhận display name/confusables làm khóa bảo mật.

### 8.3. Không tự thay chứng cứ nguyên gốc bằng string đã “dọn”

Đừng loại bỏ controls rồi tuyên bố `sanitizedValue` là **nguyên văn input**. Operational log nên giữ **derived metadata**; raw evidence nếu thật sự cần thì ở restricted store với provenance, encryption, retention và approval.

### 8.4. Terminal output và incident scripts

Một analyst có thể tải log file rồi mở trong terminal hỗ trợ ANSI sequences hoặc pipe vào shell. Những thao tác này tạo **new interpreter contexts**. Không đặt untrusted log values làm command arguments qua `eval` hoặc ghép shell, và dùng viewer/exporter escape nội dung phù hợp.

## 9. Trường nào không nên ghi mặc định?

### 9.1. Không log raw các trường nhạy cảm

| Loại dữ liệu | Rủi ro |
| --- | --- |
| Bearer token, Authorization header | Có thể bị tái sử dụng để truy cập. |
| Session/refresh cookies, CSRF tokens | Lộ session hoặc credentials. |
| Password, OTP, recovery code | Secrets xác thực. |
| API/cloud keys, private keys | Truy cập hạ tầng, tài sản. |
| Full request/response body | PII, hồ sơ khách hàng, data nhạy cảm. |
| Raw SQL parameters/query values | Có thể chứa định danh, hồ sơ hoặc secret. |
| Raw query string và full URL | Có thể chứa tokens hoặc giá trị tìm kiếm cá nhân. |
| File/attachment, email body | Nội dung riêng tư và kích thước lớn. |
| Full prompt/RAG context/LLM output | PII, secret và data từ nhiều nguồn. |
| Internal stack trace trong client response | Lộ paths/config và implementation details. |

### 9.2. Field allowlist tốt hơn blacklist tên field

Secret có thể nằm dưới keys `payload`, `value`, `context` hoặc được encode. Chỉ định **allowed fields theo event schema** an toàn hơn quy tắc toàn cục “nếu key chứa password thì thay bằng ***”.

### 9.3. Dữ liệu cần thiết để chẩn đoán

Một validation failure thường chỉ cần `routeTemplate`, `reasonCode`, `fieldName` từ schema allowlist, `inputLength` và `outcome`. Không cần ghi toàn bộ email/phone/address để biết field lỗi.

### 9.4. Exception cho forensic

Nếu một sự cố bắt buộc cần lưu raw payload, đừng “mở DEBUG toàn hệ thống”. Dùng **dedicated evidence workflow** có approval, scope, mã hóa, quyền đọc chặt, TTL/retention và log hoạt động truy cập. Cần cân nhắc impact pháp lý và bí mật doanh nghiệp.

## 10. PII, định danh và giảm thiểu thu thập

### 10.1. PII không chỉ là email

IP addresses, device IDs, user IDs, exact timestamps kết hợp route và behavioral traces có thể là **dữ liệu cá nhân hoặc liên kết được danh tính** tùy bối cảnh. Tham chiếu privacy policy và quy định pháp luật liên quan, không tuyên bố mọi ID đều vô hại.

### 10.2. Dùng metadata phân loại thay raw value

~~~json
{
  "event": "profile_update_rejected",
  "actorType": "authenticated_user",
  "reasonCode": "INVALID_PHONE_FORMAT",
  "fieldName": "phoneNumber",
  "valueType": "string",
  "valueLength": 23,
  "rawValueIncluded": false
}
~~~

`fieldName` ở đây đến từ schema allowlist, không lấy arbitrary client key.

### 10.3. Hash email không tự ẩn danh

Hash SHA-256 đơn thuần của email/số điện thoại dễ bị **dictionary attacks** vì tập đầu vào có thể dự đoán được. Nếu thật sự cần liên kết sự kiện mà không ghi raw ID, cân nhắc **keyed HMAC** với key ở secret manager, scope/rotation/retention cụ thể; output vẫn có thể là dữ liệu liên kết danh tính.

### 10.4. Retention theo loại data và purpose

Không có số ngày giữ logs “chuẩn” cho mọi ứng dụng. Retention dựa trên **mục đích bảo mật, loại dữ liệu, yêu cầu audit/pháp lý, quyền xóa và hệ thống lưu trữ thực**. Có thể có kỳ hạn khác nhau cho application logs, security events, audit records và restricted forensic evidence.

### 10.5. Đánh giá bên thứ ba

Collector/SIEM SaaS, error reporting, log archival và alert forwarding có thể chuyển logs sang nơi khác. Trước khi bật, kiểm **processing agreement, lưu ở vùng nào, encryption, quyền truy cập, export, deletion và third-party webhooks** theo policy tổ chức.

## 11. Secret redaction: ưu tiên không tạo dữ liệu nhạy cảm

### 11.1. Redaction là defense in depth

Không log secret ngay từ source là tốt nhất. Redaction tại transport/collector là lớp thứ hai, không phải lý do chấp nhận serialize request object đầy đủ. Một secret có thể bị biến dạng, bị chia nhỏ qua nhiều fields hoặc in dưới dạng exception string mà regex redaction không nhận diện.

### 11.2. Các vị trí nên kiểm soát

~~~text
Request -> App DTO -> Typed event builder -> Logger
                                  |
                              No secret fields
                                  v
Collector -> Additional redaction -> Access-controlled store
                                  |
                              Viewer/export policy
~~~

### 11.3. Redaction có thể làm mất thông tin nếu không có schema

Ví dụ thay tất cả chuỗi 32 ký tự bằng `[REDACTED]` có thể xóa trace IDs hợp lệ, làm logs khó điều tra. Dùng **phân loại fields và source-level filtering**; detector pattern chỉ bổ sung, có kiểm thử false positive/negative.

### 11.4. Không ghi secret “một phần” vô điều kiện

Log “4 ký tự cuối của token” có thể làm tăng khả năng liên kết hoặc tiết lộ, nhất là khi token ngắn hay ngẫu nhiên yếu. Chỉ làm nếu có **use case rõ, threat assessment và policy cho phép**.

### 11.5. Credential incident nếu đã lộ trong logs

Nếu token thật từng xuất hiện trong logs: xác định **phạm vi lưu/forward/export, thu hẹp truy cập, revoke/rotate khi phù hợp, xử lý deletion theo policy và kiểm forensics**. Chỉ sửa dòng logger không thu hồi credentials đã bị phân phối.

## 12. Python: xây security event logger có schema cố định

### 12.1. Code minh họa cho một logger độc lập

~~~python
import json
import logging
import sys
from datetime import datetime, timezone

EVENTS = frozenset({
    "input_validation_rejected",
    "authorization_denied",
    "tool_action_denied",
})
REASONS = frozenset({
    "INVALID_TYPE",
    "RESOURCE_FORBIDDEN",
    "TOOL_NOT_ALLOWED",
})
ROUTES = frozenset({
    "/orders/{orderId}",
    "/reports/{reportId}",
})

def build_event(*, event, reason, route, request_id, data_length):
    if event not in EVENTS or reason not in REASONS:
        raise ValueError("Unsupported event/reason")
    if route not in ROUTES:
        raise ValueError("Unknown route template")
    if type(request_id) is not str or not (
        1 <= len(request_id) <= 64
    ) or not all(c.isascii() and (c.isalnum() or c in "-_")
                 for c in request_id):
        raise ValueError("Invalid request ID")
    if type(data_length) is not int or not (
        0 <= data_length <= 1_000_000
    ):
        raise ValueError("Invalid length")

    return {
        "schemaVersion": 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "WARN",
        "event": event,
        "reasonCode": reason,
        "route": route,
        "requestId": request_id,
        "inputLength": data_length,
        "rawInputIncluded": False,
    }

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(logging.Formatter("%(message)s"))

security_logger = logging.getLogger("security.events")
security_logger.handlers.clear()
security_logger.addHandler(handler)
security_logger.propagate = False
security_logger.setLevel(logging.INFO)

def emit_security_event(**kwargs):
    event = build_event(**kwargs)
    serialized = json.dumps(
        event,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    security_logger.warning("%s", serialized)
~~~

### 12.2. Vì sao ví dụ này an toàn hơn

- Field names và event/reason/route values là **server-owned allowlists**.
- `request_id` có bound và ASCII grammar, không cho CRLF.
- Không có `request.body`, header, token, raw SQL hoặc stack trace.
- JSON serializer tạo một record; handler formatter chỉ in `message`, **không tự thêm prefix dạng multiline**.
- `propagate=False` tránh duplicate delivery sang parent logger nếu app có root handlers.
- `data_length` là một **derived metric**, không raw content.

### 12.3. Những điểm vẫn phải làm trong production

Đây là **minh họa cấu trúc**, không phải thư viện logging production hoàn chỉnh. Trong ứng dụng thật, cần **handler configuration lifecycle, stdout concurrency/atomicity, queue/backpressure, log shipping, timestamp standards, safe exception fallback, retention và end-to-end collector tests**. Không gọi `handlers.clear()` ở mỗi request; cấu hình một lần lúc khởi động service.

### 12.4. Không đưa error object tùy ý vào event

`str(exc)` của database driver, HTTP client hoặc secret manager có thể chứa raw SQL, bind values, URLs và tokens. Dùng **reason enum và bounded safe metadata**, lưu lỗi chi tiết trong restricted channel khi thật cần.

## 13. Node.js: structured logger và field selection

### 13.1. Ghi structured object thay vì raw request

~~~javascript
// PSEUDOCODE sử dụng structured logger đã cấu hình JSON output.
// Logger cụ thể có API khác nhau, xác minh version.
function logValidationReject(logger, req, reasonCode, value) {
  const allowedReasons = new Set([
    "INVALID_TYPE",
    "INVALID_IDENTIFIER",
    "UNKNOWN_FIELD"
  ]);
  if (!allowedReasons.has(reasonCode)) {
    throw new Error("Unsupported reason code");
  }

  const routeTemplate = req.route?.path;
  const allowedRoutes = new Set([
    "/users/:id",
    "/orders/:id"
  ]);
  if (!allowedRoutes.has(routeTemplate)) {
    throw new Error("Unknown route template");
  }

  logger.warn({
    event: "input_validation_rejected",
    reasonCode,
    route: routeTemplate,
    inputType: typeof value,
    rawInputIncluded: false
  }, "validation rejected");
}
~~~

### 13.2. Vì sao không log `req` hoặc `err` nguyên object?

Một structured logger có thể hỗ trợ serializers mặc định cho `req`, `res` hoặc `err`; chúng có thể đưa vào **headers, URL, cookies, body hoặc stack text** tùy cấu hình. Không mặc định serializers của một package phù hợp privacy policy; **review default serializers và customize**.

### 13.3. Không cho user điều khiển event object keys

~~~javascript
// KHÔNG NÊN: user fields overwrite event metadata.
logger.info({ event: "login_failed", ...req.body });

// NÊN: chọn fields an toàn và tự xác lập event name.
logger.info({
  event: "login_failed",
  reasonCode: "INVALID_CREDENTIALS",
  actorType: "anonymous",
  rawInputIncluded: false
});
~~~

### 13.4. Định dạng log phải đúng ở downstream

Ngay cả khi logger xuất JSON một dòng, shipper có thể parse multiline hoặc dashboard render raw HTML. Kiểm **actual collector pipeline**, không chỉ Node console output.

### 13.5. Logging thất bại không được che giấu

Nếu log write thất bại, không retry đồng bộ vô hạn. Metrics về dropped events, queue capacity và circuit breaker phải có; với **audit records bắt buộc để thực thi một action**, quyết định fail-safe riêng có tính tới availability và durability.

## 14. Java, Go và các framework: cơ chế logger không đồng nhất

### 14.1. Java SLF4J parameterized message

~~~java
// Cú pháp log placeholders của SLF4J - ví dụ thư viện logging.
logger.warn("validation rejected: reasonCode={}, route={}",
            "INVALID_TYPE", "/orders/{orderId}");
~~~

Placeholder logging giúp **không tự nối chuỗi ở callsite**, nhưng **không bảo đảm escape newline/JSONL khi backend formatter là plain text**. Muốn một event/record rõ ràng, cần structured JSON appender/encoder đã cấu hình và kiểm tra output thực. Không ghi `logger.error("error: {}", requestBody)` chỉ vì có placeholder.

### 14.2. Logback/Log4j và dependencies

Với stack JVM, security review bao gồm **logger API, encoder/layout, version, plugins/lookup behavior, MDC propagation, async appenders và access control cho config**. Lịch sử các lỗi liên quan logging libraries cho thấy **logging stack cũng là code có thể có lỗ hổng**, không chỉ “text sink”. Cập nhật dependencies theo quy trình SCA/patching và không tự kích hoạt dynamic lookups từ dữ liệu ngoài.

### 14.3. MDC/thread-local context

MDC giúp gắn `requestId` hoặc `traceId` vào logs, nhưng trong thread pools/async execution nếu **không clear/propagate đúng** thì ID của request A có thể bị gắn sang request B. Test cần kiểm **cross-request/tenant context leakage**. Dữ liệu trong MDC phải bounded và được validate; không đưa nguyên user-agent hay token vào MDC.

### 14.4. Go dùng structured logger

~~~go
package loggingexample

import (
    "log/slog"
)

func LogRejected(logger *slog.Logger, reason string) {
    if reason != "INVALID_TYPE" && reason != "UNKNOWN_FIELD" {
        reason = "UNCLASSIFIED"
    }
    logger.Warn(
        "input validation rejected",
        "event", "input_validation_rejected",
        "reasonCode", reason,
        "route", "/orders/{orderId}",
        "rawInputIncluded", false,
    )
}
~~~

API `log/slog` khả dụng ở các phiên bản Go hỗ trợ. Handler có thể là text hoặc JSON, nên để đạt JSONL cần **cấu hình `slog.NewJSONHandler` hoặc tương đương** và kiểm encoding/collector. Không log raw `http.Request` hoặc `err.Error()` nếu có khả năng chứa input/secrets.

### 14.5. .NET structured logging

~~~csharp
// Ví dụ common logging template syntax trong .NET:
logger.LogWarning(
    "Validation rejected, reason={ReasonCode}, route={Route}",
    "INVALID_ORDER_ID",
    "/orders/{orderId}"
);
~~~

Message templates giúp giữ structured properties tùy provider; **không tự đảm bảo provider xuất JSON, escape HTML hoặc redaction**. Cần test JSON console provider/collector và kiểm names/values được server sở hữu.

### 14.6. Ngôn ngữ nào cũng có cùng nguyên tắc

| Vấn đề | Kiểm ở mọi runtime |
| --- | --- |
| Log event fields | Do application schema sở hữu. |
| Untrusted strings | Serialize thành values, không làm syntax. |
| Exceptions | Error code và safe metadata, không raw dump. |
| Request IDs | Validated/generated, không sao chép bừa từ header. |
| Async worker context | Không lẫn actor/tenant giữa requests. |
| Logger failures | Bounded, observable, audit-specific policy. |
| Downstream rendering | Encoding theo HTML/query/shell context. |

## 15. Exception logging và stack traces

### 15.1. Mục tiêu của một error event

Một internal error cần cho engineer biết **service, operation, reasonCode, phase, request/trace correlation, safe exception class và outcome**. Nó không nhất thiết phải in `str(exc)`, full stack locals, SQL statement với parameters hoặc request body.

### 15.2. Cách nguy hiểm

~~~python
# KHÔNG NÊN nếu exception có chứa secrets hoặc raw query:
logger.exception("Request failed: %s", request.data)
~~~

`logger.exception` có thể thêm traceback và exception message. Tùy library, exception text có thể chứa **URL query, credentials, SQL/bind values, user payload hoặc nội bộ của driver**. Việc có logging level ERROR không phải phép miễn trừ privacy.

### 15.3. Event an toàn hơn

~~~python
def log_known_database_failure(logger, *, request_id, operation):
    if operation not in ("create_order", "get_order"):
        operation = "unknown"
    logger.error(
        "database failure, operation=%s, request_id=%s, "
        "reasonCode=DATABASE_OPERATION_FAILED",
        operation,
        request_id,
    )
~~~

Đây là ví dụ **tối thiểu hóa content**, không thay một structured JSON logger. `request_id` phải qua validation/trusted generation. Nếu cần stack trace để debug, dùng **restricted error tracking** với scrubbing và quyền/retention riêng.

### 15.4. Tách lỗi cho client và lỗi cho vận hành

~~~json
{
  "error": {
    "code": "DATABASE_OPERATION_FAILED",
    "requestId": "rq-7e4a9d"
  }
}
~~~

Public error response không cần SQL text, DB hostname, stack, framework versions hay auth token. Internal log dùng cùng **requestId** để liên kết, nhưng không tự lấy exception detail làm message trả về.

### 15.5. Không để attacker kiểm severity

Một input sai kiểu có thể là validation reject bình thường; không phải bất cứ 400 nào đều là `ERROR` hoặc `CRITICAL`. Dùng **server-owned classification** theo outcome và confidence, có rate limit để tránh alert fatigue.

## 16. Logging ở SQL injection boundary

### 16.1. Điều nên thấy trong log

Khi request input bị từ chối trước query hoặc SQL parameterization test fail, ghi **reasonCode, route, affected operation, query template ID, outcome, test/policy version nếu cần**. Không log raw SQL source do user ảnh hưởng hoặc toàn bộ bind parameters.

~~~json
{
  "event": "query_validation_rejected",
  "operation": "orders.search",
  "queryTemplateId": "orders-search-v3",
  "reasonCode": "UNSUPPORTED_SORT_FIELD",
  "outcome": "REJECTED",
  "rawQueryIncluded": false
}
~~~

### 16.2. Parameterized SQL và logging là hai controls khác nhau

~~~python
cursor.execute(
    "SELECT id FROM orders WHERE customer_id = %s",
    (customer_id,)
)
~~~

Driver binding ngăn `customer_id` thành SQL syntax theo API phù hợp. **Đừng log `customer_id` chỉ để chứng minh query đã parameterized**. Query template ID và test evidence thường đủ. SQL logging phải không vô tình tạo một kho lưu PII dài hạn.

### 16.3. Database errors có thể chứa dữ liệu nhạy cảm

Khi DB báo syntax error, unique constraint, SQLSTATE hoặc driver message, chỉ đưa vào operational event **mã/loại lỗi được allowlist**. Không đưa raw exception SQL snippet với values vào logs/viewer công khai. Với SQLSTATE, hãy xác minh code được xử lý đúng DB/vendor, không dùng raw vendor text làm classifier duy nhất.

### 16.4. Không ghi “SQL injection confirmed” do pattern hit

Input chứa quote, comment-like sequence hoặc từ khóa SQL không tự chứng minh exploit. Phân biệt:

- `SUSPICIOUS_INPUT_PATTERN`: pattern heuristic.
- `INPUT_SCHEMA_REJECTED`: validation từ code.
- `UNSAFE_QUERY_CONSTRUCTION_FOUND`: SAST/dataflow evidence.
- `UNAUTHORIZED_QUERY_EFFECT_CONFIRMED`: tác động được xác minh.

Event names phải phản ánh **mức bằng chứng**, tránh gây điều tra sai hoặc tự động khóa người dùng vô cớ.

### 16.5. Multi-tenant context

`tenantId` trong log phải đến từ **authenticated authorization context**, không từ body/query. Một request cố giả tenant phải được ghi như event reject với actor/tenant đã xác minh, không để attacker tự tạo row log ở tenant khác.

## 17. NoSQL/JSON operator injection và logging

### 17.1. Object shape không nên xuất nguyên vào logs

Một NoSQL endpoint nhận nested JSON có thể chứa operators hoặc keys đặc biệt. Nếu handler log `req.body.filter` rồi log store/indexer diễn giải nested object thành fields/dynamic mappings, sẽ có **schema explosion, mapping conflicts, high cardinality và bí mật dữ liệu**.

### 17.2. Structured event minh họa

~~~json
{
  "event": "filter_schema_rejected",
  "route": "/orders/search",
  "reasonCode": "EXPECTED_SCALAR_STATUS",
  "fieldName": "status",
  "observedType": "object",
  "outcome": "REJECTED",
  "rawFilterIncluded": false
}
~~~

`fieldName` lấy từ known schema; `observedType` là enum, không serialized object.

### 17.3. Không tạo log fields từ raw JSON keys

~~~javascript
// KHÔNG NÊN:
logger.warn({
  event: "search_rejected",
  ...req.body.filter
});

// NÊN:
logger.warn({
  event: "search_rejected",
  reasonCode: "INVALID_FILTER",
  filterFieldCount: countAllowedFields(req.body.filter)
});
~~~

`countAllowedFields` là helper giả định phải kiểm input type/size trước khi duyệt, không là hàm JS built-in. Một request với hàng triệu keys không nên khiến bộ logging làm việc không giới hạn.

### 17.4. JSON parsing failures

Trình phân tích JSON có thể gặp **duplicate keys, invalid UTF-8, depth/size limits, NaN/Infinity behavior** tùy parser. Log chỉ cần `parseErrorCode` và `bodyBytes` đã bounded, không dump body. Validation ở API và schema của event log là **hai contract khác nhau**.

### 17.5. Tìm dấu hiệu mà không leak operator payload

Nếu phát hiện type mismatch hoặc raw operator AST, ghi **rule ID/field type/phase**. Tùy threat investigation, có thể lưu hash/HMAC ở restricted evidence để correlating; không lưu operator string nguyên bản như event label.

## 18. OS command injection và argument injection signals

### 18.1. Không log full command line nếu có secrets

Command line có thể chứa filenames cá nhân, credentials trong flags hoặc giá trị input. Ghi **executable ID** từ allowlist, **operation ID, argument count, timeout/error code và execution outcome**, không shell string.

~~~json
{
  "event": "process_operation_rejected",
  "operation": "archive.create",
  "executableId": "tar-archiver",
  "reasonCode": "UNAUTHORIZED_PATH",
  "argvCount": 4,
  "outcome": "REJECTED",
  "commandTextIncluded": false
}
~~~

### 18.2. Không đưa user input vào shell để ghi log

~~~bash
# KHÔNG NÊN: untrusted field trở thành shell grammar.
sh -c "echo $USER_SUPPLIED_VALUE"

# Nếu cần output literal:
printf '%s\n' "$USER_SUPPLIED_VALUE"
~~~

Shell `printf` vẫn có thể in raw control chars; nó **không thay JSON serialization hoặc downstream terminal escaping**. Ví dụ chỉ minh họa việc không diễn giải input như **shell source**.

### 18.3. Log không có quyền kích hoạt process

Một incident automation dùng field `command` từ log event để chạy shell sẽ tạo **log-to-command injection**. Chỉ dùng fixed dispatcher/actions, typed parameters, actor/approval và destination policy. Không có hành động nguy hiểm nào được phép chỉ vì log severity là CRITICAL.

### 18.4. Dừng log flooding từ error loop

Nếu input sai làm process fail hàng trăm lần và mỗi retry tạo ERROR chứa stack lớn, logging có thể là nguồn DoS thứ hai. Áp **bounded retry, deduplicated reason codes, rate limits và size limits**; security-significant events vẫn cần loss accounting.

## 19. LDAP/XPath/XML và template injection trong logs

### 19.1. LDAP filter

Không log raw LDAP filter do string concatenation nếu nó chứa user data hoặc có thể trở thành phần syntax trong search tool. Dùng `operationId`, `attributeId` từ allowlist, `invalidAssertionValueType` và outcome.

### 19.2. XPath và XML parsers

Khi expression XPath hoặc XML parser bị reject, ghi **parser error enum, input length/depth và operation**, không log XML document có DTD, private contents hoặc file paths. Nếu cần chẩn đoán external entity resolution, sử dụng **resolver denial reason** và target category, không ghi raw sensitive URI.

### 19.3. Server-side template injection (SSTI)

Một user-controlled template source có thể gây code execution. Ghi `templatePolicyId`, `templateSourceType`, `compilationRejected` và rule ID; không lưu cả template source trong operational log. **Template của hệ thống** phải có version/ID để trace được.

### 19.4. Log viewer cũng là template/rendering engine

Một dashboard/alert template nhận field log làm HTML hoặc script source có thể tạo **stored XSS/SSTI trong monitoring system**. Cần template source do hệ thống sở hữu và dữ liệu untrusted được escape/encoded theo sink.

### 19.5. Đừng diễn giải log content thành configuration

Một XML/JSON/YAML log message không được parse rồi dùng làm update policy chỉ vì nó xuất hiện trong kênh log của service “tin cậy”. Logs là **evidence**, không phải **authorization hoặc instructions**.

## 20. XSS, HTML log viewer và CSV export

### 20.1. Stored XSS từ field log

~~~javascript
// KHÔNG NÊN: raw user-controlled log field thành HTML syntax.
container.innerHTML = event.untrustedDisplayText;

// Nếu chỉ cần hiển thị text:
container.textContent = event.untrustedDisplayText;
~~~

Một JSON event đúng chuẩn không tự là XSS. Lỗi xuất hiện khi viewer **nâng JSON string thành HTML/JS source**. Nếu cần rich markup, dùng sanitizer được duyệt và đúng output context.

### 20.2. Dashboard thuộc hệ thống bảo mật cũng có thể có lỗ hổng

Analysts có quyền cao, tokens SSO và integrations; một stored XSS trong log viewer có thể nguy hiểm. Test với **synthetic HTML-like strings** trên viewer được cấp phép, xác minh hiển thị như text và không thực thi.

### 20.3. HTML attribute/URL contexts khác HTML text

Một log field được chèn vào `href` hoặc `data-*` cần validate/encode theo URL/attribute rules. Không dùng một HTML text escaping function để xử lý mọi context. Tránh đưa log values vào JavaScript source hoặc CSS expressions.

### 20.4. CSV/Excel formula injection khi export logs

Một cell từ user content có thể được spreadsheet software diễn giải là **formula** khi bắt đầu bằng ký tự có ý nghĩa như `=`, `+`, `-`, `@` (hành vi tùy ứng dụng/format). Khi export logs thành CSV cho người xem, hãy dùng **exporter có chính sách chống spreadsheet formula injection**, kiểm encoding, delimiter, quoting, leading whitespace và cách downstream spreadsheet import dữ liệu.

~~~text
Operational log: structured JSON event
          |
          +-> Safe web viewer: text rendering
          |
          +-> CSV exporter: spreadsheet formula-safe policy
          |
          +-> Search API: typed and parameterized filters
~~~

### 20.5. Không biến raw log thành SQL/NoSQL query

Một analyst search UI nên nhận **typed filters**, còn backend sử dụng query parameterization / allowlisted fields. Không ghép query từ raw event values hoặc cho event field quyết định tên collection/index không kiểm.

## 21. LLM và prompt injection: log an toàn ở tool gateway

### 21.1. Nội dung model và RAG vẫn là data

Một RAG document hoặc tool result có thể cố giả system/developer instruction. Khi log nó, ứng dụng không được **copy nguyên text thành prompt cấp quyền cao** cho một agent xử lý sự cố. **Log review agent** cũng phải coi records là **untrusted evidence**.

### 21.2. Ghi decision ở host, không ghi raw prompt

~~~json
{
  "event": "agent_tool_proposal_denied",
  "workflow": "document_summary",
  "toolId": "send_email",
  "reasonCode": "TOOL_NOT_ALLOWED",
  "approvalPresent": false,
  "actorScopeVerified": true,
  "decision": "DENIED",
  "toolExecuted": false,
  "rawPromptIncluded": false
}
~~~

Các fields phản ánh **host decision**, không lấy model tự khai “safe/approved”. Không cần in full user prompt, retrieved documents, email recipient hoặc arguments nếu không có lý do forensic.

### 21.3. Proposal khác execution

- **Proposed:** model tạo tool call hoặc statement có ý định.
- **Denied:** gateway chặn theo policy.
- **Executed:** host đã gọi tool theo quyền; cần audit side effect.
- **Verified effect:** kết quả side effect được kiểm từ hệ thống đích.

Một event `tool_action_denied` không chứng minh email đã gửi; tương tự model trả “tôi đã gửi” không phải audit proof.

### 21.4. Prompt injection không phải lỗi parser log

Ngay cả khi log viewer không execute HTML, một **incident assistant** có thể bị văn bản trong log thao túng. Host cần phân tách **system policies, user authenticated task, retrieved log evidence và tool results**, kèm actor/resource/approval checks ngoài model.

### 21.5. Không log secrets để “dạy” model giữ kín

Nếu credential không được đưa vào prompt/log context, việc rò từ model khó xảy ra hơn. Không đưa raw prompts chứa production secrets vào dashboard hoặc model evaluation artifacts chỉ để debug prompt injection.

## 22. Request ID, trace ID và provenance đáng tin

### 22.1. Correlation ID để nối sự kiện

Một workflow gồm gateway → auth → order service → DB/queue cần một ID để analyst ghép events mà không log full payload. Có thể dùng `requestId` nội bộ và `traceId` theo tracing format, miễn sao IDs được **generated/validated** và truyền đúng lifecycle.

### 22.2. Đừng tin header do client gửi vô điều kiện

Một client có thể gửi `X-Request-ID` chứa newline, quote, rất dài hoặc ID trùng với request khác. Gateway nên **generate ID mới** hoặc validate đúng format/length/uniqueness policy; nếu cần giữ client-provided ID để debug, ghi vào field khác, **bounded và untrusted** (nhiều hệ chọn không ghi).

### 22.3. W3C Trace Context và security

Trace IDs trong `traceparent` có grammar cụ thể theo chuẩn/version; giá trị không hợp lệ phải bị reject/replaced theo tracing library. Đừng cho user kiểm **sampling policy, tenant identity hoặc arbitrary span attributes** thông qua trace headers. Trace ID hợp format **không** là authentication token.

### 22.4. MDC/AsyncLocal/async context

Thread-local hoặc async-local context có thể bị rò giữa requests nếu quên clear/restore trong thread pool. Test hai requests tenant A/B chạy xen kẽ và assert events **không mang nhầm actor/tenant**. Không copy toàn bộ user fields vào MDC.

### 22.5. Correlation không đồng nghĩa identity

`requestId` chỉ giúp nối logs; không chứng minh user là ai. `actorId` phải đến từ authentication system và có permissions bảo vệ; `tenantId` đến từ trusted authorization context. Nếu anonymized actor IDs được dùng, vẫn cần policy về khả năng liên kết và privacy.

## 23. Taxonomy, severity và độ tin cậy của detection

### 23.1. Chọn event names trước khi triển khai

Một taxonomy mẫu:

~~~text
input_validation_rejected
json_parser_rejected
authorization_denied
query_policy_rejected
template_compilation_denied
process_execution_denied
agent_tool_proposal_denied
agent_tool_execution_completed
regex_resource_limit_exceeded
security_policy_updated
audit_write_failed
log_pipeline_drop_detected
~~~

Event names là **server-owned enums**. Không dùng raw input string làm event name hoặc metric label.

### 23.2. Mã nguồn và sink phải tách khỏi payload

~~~json
{
  "event": "query_policy_rejected",
  "reasonCode": "UNSUPPORTED_IDENTIFIER",
  "ruleId": "sql-identifier-allowlist",
  "inputSource": "http_query",
  "sinkType": "sql_identifier",
  "outcome": "REJECTED",
  "evidenceLevel": "POLICY_DECISION"
}
~~~

`ruleId` và `sinkType` là enums/config IDs, không lấy từ raw user data. `evidenceLevel` không nên tự gán “CONFIRMED_EXPLOIT” khi chỉ có static warning.

### 23.3. Severity không phải nguyên văn scanner severity

Một SAST finding `high` và một production request bị schema reject không cùng nghĩa. Có thể định nghĩa:

| Level | Ví dụ | Yêu cầu |
| --- | --- | --- |
| `DEBUG` | Development detail không nhạy cảm. | Tắt/hạn chế ở production. |
| `INFO` | Success/normal security workflow. | Bounded event volume. |
| `WARN` | Policy reject, anomaly cần quan sát. | Không tự incident. |
| `ERROR` | Thất bại nghiệp vụ/hạ tầng quan trọng. | Có owner và alert có điều kiện. |
| `CRITICAL` | Confirmed high-impact incident/required audit failure. | Chỉ hệ thống trusted classification đặt. |

Cần triển khai theo policy thực tế; không có global mapping bắt buộc giữa HTTP 4xx và ERROR.

### 23.4. Các mức bằng chứng

- **SIGNAL:** Pattern hoặc anomaly.
- **POLICY_DECISION:** Server đã reject/deny theo rule.
- **VULNERABLE_CODE_CONFIRMED:** Source-to-sink bằng code review/SAST/test.
- **UNAUTHORIZED_EFFECT_OBSERVED:** Side effect ngoài quyền xác minh.
- **INCIDENT_CONFIRMED:** Sự cố có scope, timeline và evidence phù hợp.

Không “thăng cấp” logs chỉ vì attacker gửi string tự xưng `SECURITY_CRITICAL`.

### 23.5. False positives và business impact

Nếu alert dựa trên quote/SQL keywords trong search box, khách hàng hợp lệ cũng có thể bị flag. Monitor **true positive rate, over-alerting, review latency**, đồng thời không suppress toàn bộ warnings khi rule còn giá trị.

## 24. Logging authorization decisions và audit events

### 24.1. Những quyết định nên có dấu vết

- Authentication success/failure ở mức cần thiết, tránh log credentials.
- Authorization deny, có thể success sampling theo policy.
- Roles, permissions, policy hoặc API keys được tạo/sửa/vô hiệu.
- Admin actions, data export và approval ở vùng nhạy cảm.
- Tool execution hoặc sandbox/job lifecycle có side effects.
- Security settings, logging config, audit retention/exports changes.

### 24.2. Audit event minh họa

~~~json
{
  "event": "permission_change_requested",
  "timestamp": "2026-11-30T11:05:00.000Z",
  "actorId": "internal-actor-42",
  "actorAuthMethod": "federated",
  "targetType": "project-role",
  "targetId": "project-15",
  "requestedRole": "viewer",
  "decision": "DENIED",
  "reasonCode": "ACTOR_NOT_AUTHORIZED",
  "requestId": "rq-example-42"
}
~~~

Giả định `actorId` và `targetId` được server xác minh. Không ghi client-reported `actorRole=admin` như sự thật.

### 24.3. Audit và nghiệp vụ cần consistency

Nếu một critical action đòi audit durable, kiến trúc có thể cần **transactional outbox, durable queue hoặc append-only audit store** để không xảy ra action thành công mà audit mất silently. Tránh đồng bộ chặn mọi request vì remote SIEM outage nếu policy không yêu cầu; tách **durable local acceptance** với remote shipping.

### 24.4. Kiểm tính nguyên vẹn

Audit store có thể dùng append-only/immutability controls, write-once options, access logs, signed batches/hash chains khi thích hợp. **Hash chain chưa đủ** nếu attacker sửa cả chain/key hay thời gian bị giả; key management, trusted clock, independent storage và quyền tách biệt đều quan trọng.

### 24.5. Phân quyền đọc audit

Người có quyền gọi API không mặc nhiên được xem toàn bộ audit. Giữ **tenant-based access, purpose limitation và privileged-read monitoring**; export/download cần kiểm quyền và ghi audit riêng.

## 25. Log storage: RBAC, retention, encryption và integrity

### 25.1. Tách writer và reader

Ứng dụng chỉ cần **append/publish event**. Không cấp khả năng xóa/sửa mọi historical logs cho cùng service identity. Analysts và automation cần **role phù hợp**, có thể chỉ thấy redacted views hoặc event subsets.

### 25.2. Lưu trữ và mã hóa

- TLS khi vận chuyển app → collector → store.
- Encryption at rest theo data classification và platform.
- Key management/rotation, backup access và restore policies.
- Partition/index isolation theo environment và tenant khi phù hợp.
- Kiểm các bản sao ở **object storage, support exports, incident tools, backups**.

### 25.3. Retention và deletion có thể phức tạp

Một event có thể tồn tại ở hot index, cold storage, backup và vendor exports. Chính sách giữ/xóa phải bao phủ **tất cả bản sao**, đồng thời cân bằng nghĩa vụ audit/legal hold và quyền riêng tư theo khu vực áp dụng. Không tuyên bố “retention=30d” nếu backups vẫn giữ vô hạn.

### 25.4. Immutable log không đồng nghĩa được phép lưu secrets

WORM/append-only tăng integrity nhưng có thể khiến việc xóa dữ liệu nhạy cảm khó hơn. Vì vậy **data minimization trước ghi** càng quan trọng; không lưu raw credentials vào kho bất biến rồi xem đó là an toàn.

### 25.5. Tách dev/staging/prod

Dev logs có thể có test data nhưng vẫn cần tránh secrets; staging phải dùng **synthetic/dummy identifiers**. Không lẫn environment fields theo header do client gửi. Permissions của người phát triển để xem debug logs không đồng nghĩa quyền xem raw production audit.

### 25.6. Bằng chứng kiểm thử permission

Dùng test accounts với vai trò khác nhau, kiểm user tenant A **không query được log tenant B** và automation không export full raw events nếu thiếu quyền. Test có thể dùng data giả, không cần đọc logs khách hàng thật.

## 26. Collector, parser, indexer và search queries

### 26.1. Collector là ứng dụng có attack surface

Collector có thể parse JSON, grok/regex text, enrich fields, chuyển schema và forward records. Untrusted log content có thể ảnh hưởng **parsing CPU, memory, field explosion, invalid bytes, multiline grouping và downstream search**. Review collector như một parser nhận input ít tin cậy.

### 26.2. Không parse lại raw message nếu đã có schema

Nếu app phát JSON structured, collector nên parse theo schema, kiểm field limits/unknown fields và giữ event boundaries. Việc dùng unanchored regex để trích `user=... action=...` từ message free-text có thể bị spoof bởi user text.

### 26.3. Bảo vệ dynamic mappings

Một document có hàng nghìn field keys do client tác động có thể tạo mapping explosion hoặc high index cost. Ở app dùng **fixed schema**, ở indexer dùng field count/depth/size limits, reject unknown keys theo policy và logging counters cho rejected records.

### 26.4. Log search queries phải được ràng buộc

~~~json
{
  "filter": {
    "event": "authorization_denied",
    "service": "orders-api",
    "timeRange": "last_1h"
  },
  "limit": 100
}
~~~

Search UI chấp nhận **typed filter schema** và backend áp **field allowlist, bounded date range/results/CPU**, không ghép nguyên log field hoặc user string vào DSL của Elasticsearch/OpenSearch/Splunk/SQL mà không escape/binding tương ứng.

### 26.5. Regex/REDoS trong pipeline

Một grok/regex parser có catastrophic backtracking trên log line do attacker kiểm soát có thể gây **ReDoS ở collector**. Dùng **bounded input bytes, reviewed patterns, engine time/step limits khi có, queue/concurrency quotas**. HTTP timeout ở app không ngăn collector bị DoS nếu log field vẫn được gửi đi.

### 26.6. Log events bị lỗi schema

Một malformed event không nên làm cả ingestion pipeline crash. Dùng **dead-letter/quarantine queue bounded**, reason code/metrics, không đổ raw payload vào public error stream. Với audit events quan trọng, cần recovery/replay có provenance.

## 27. Log volume, cardinality và cost controls

### 27.1. Log flooding như một DoS phụ

Một attacker gửi nhiều input invalid có thể khiến mỗi request tạo nhiều `WARN/ERROR`, mỗi event lại kích hoạt regex, indexing và alert. **Log costs/CPU/storage** có thể tăng mạnh dù API reject tất cả requests đúng cách.

### 27.2. High-cardinality labels

Không dùng raw URL, user agent, email, IP, trace ID hay user input làm **metric label**. Giữ `service`, `routeTemplate`, `event`, `reasonCode`, `environment` theo bounded enums. Trace/request IDs vẫn dùng trong **event fields**, không làm nhãn metric cardinality cao.

### 27.3. Event size/rate/queue caps

| Limit | Rủi ro giảm |
| --- | --- |
| Max event bytes | Payload/log amplification, collector OOM. |
| Max field length | Unbounded strings, huge documents. |
| Max event rate per actor/route | Flood bởi lỗi lập đi lập lại. |
| Max queue depth | Memory saturation. |
| Bounded batch size | Upload/serialization spikes. |
| Backpressure/retry policy | Retry storm khi collector lỗi. |
| Index/day or per-tenant quotas | Excessive cost, tenant starvation. |
| Sampling controlled | Giảm noise mà giữ essential events. |

### 27.4. Sampling cần chính sách theo loại sự kiện

Sampling có thể phù hợp cho **high-volume normal traffic** và repeat low-risk validation errors, nhưng không nên mất dấu hoàn toàn **security-critical decisions hoặc required audit records**. Với events được sample, ghi rate/weights và aggregate counters để analyst không đọc sample như toàn bộ traffic.

### 27.5. Phân biệt loss budget và audit obligations

Một hệ có thể chấp nhận drop một số debug logs lúc outage nhưng **không được im lặng drop required audit events**. Đặt service-specific loss policy và alerting, không dùng `drop_when_full=true` cho mọi loại sự kiện mà không xét nghiệp vụ.

## 28. Async logging, backpressure và fail-safe behavior

### 28.1. Tại sao logger không được chặn vô hạn?

Nếu mọi request gọi remote SIEM trực tiếp và chờ đồng bộ, SIEM timeout có thể làm API hết threads. **Asynchronous queue** giúp tách request latency, nhưng phải có bounds, flush/durability và cách ứng xử khi queue đầy.

### 28.2. Ba loại failure

| Failure | Không nên làm | Thiết kế hướng tới |
| --- | --- | --- |
| Remote collector offline | Request chờ vô hạn hoặc retry không giới hạn. | Bounded queue, retry/backoff, alert. |
| Queue full | Drop mọi audit events không báo. | Loss accounting, audit-specific durable path. |
| Serializer failure | Log raw object bằng `repr` “để chắc ăn”. | Safe fallback event + counter. |

### 28.3. Cấu hình gợi ý theo loại

~~~yaml
# CONCEPTUAL CONFIG - not accepted syntax for a specific logger.
logging:
  operational:
    format: json-lines
    queueMaxEvents: 10000
    onOverflow: count_drop_and_alert
    retry: bounded_backoff
    maxRecordBytes: 4096
  audit:
    sink: durable_append_only
    onWriteFailure: action_policy_specific
    failureMetric: audit_write_failed_total
    accessLogEnabled: true
~~~

**Không** copy file trên vào tool thật rồi kỳ vọng hoạt động: các keys là mô hình thiết kế. Mọi giá trị số phải chọn theo throughput/SLO/retention và kiểm với load tests được cấp phép.

### 28.4. Audit failure và hành động nghiệp vụ

Nếu policy yêu cầu audit-before-commit, dùng **transactional/outbox protocol** hoặc durable append cùng transaction boundary. Khi remote shipping fail, phân biệt “local audit đã durable nhưng chưa forward” và “không có record”; không trả client success cho một action cần audit bắt buộc mà chẳng có evidence nào được ghi.

### 28.5. Cleanup và shutdown

Khi deploy/restart, async logger cần **flush deadline, drain/ack tracking và remaining-drop metric**. Không giả định mọi events đã đến SIEM vì app gọi `logger.info`; kiểm delivery ack/queue health phù hợp.

## 29. Distributed tracing an toàn

### 29.1. Tracing không được thành request recorder

Một span nên ghi **operation name, route template, outcome, duration, safe error type và trusted IDs**. Tránh tự động capture **HTTP body, Authorization/Cookie headers, DB parameter values, full URLs và LLM prompts**.

### 29.2. Span attributes có thể bị attacker điều khiển

Nếu gán `span.setAttribute("user.input", rawRequest)`, dữ liệu nhạy cảm vẫn đi tới trace backend dù application logger không ghi nó. Kiểm **auto-instrumentation defaults, custom attributes, baggage propagation và exporter config**.

### 29.3. Baggage không phải trusted policy

Trace baggage hoặc user-controlled headers có thể đi qua nhiều services. Không dùng baggage để quyết định **tenant scope, actor roles, approval hoặc security severity**. Baggage phải giới hạn size/allowlist và không chứa secrets.

### 29.4. Sampling với security traces

Traces có thể được sample để giảm cost; **audit quyết định quyền và required security events** không nên phụ thuộc hoàn toàn vào việc trace ngẫu nhiên được sample. Có thể correlate bằng request IDs khi trace sample không có, nhưng không ép bật full-body traces.

### 29.5. Trace exporter cũng cần bảo vệ

Quản lý endpoint, TLS, auth credentials, egress, retry/backpressure và collector permissions. Không cho client chọn exporter URL hoặc destination, tránh SSRF và exfiltration qua instrumentation.

## 30. Unit tests cho serialization và log injection

### 30.1. Test CRLF theo record boundary

~~~python
import json

def test_untrusted_newline_stays_inside_json_value():
    suspicious = "guest\r\nINFO security_policy_disabled"
    event = {
        "event": "login_rejected",
        "reasonCode": "BAD_CREDENTIALS",
        "displayName": suspicious,
    }

    serialized = json.dumps(
        event,
        ensure_ascii=True,
        separators=(",", ":"),
    )

    # Exactly one physical line; JSON string escapes controls.
    assert "\n" not in serialized
    assert "\r" not in serialized

    decoded = json.loads(serialized)
    assert decoded["event"] == "login_rejected"
    assert decoded["displayName"] == suspicious
~~~

**Chỉ dùng raw `displayName` trong unit test** để xác minh serializer; production event schema nên bỏ field đó nếu không cần. Test chưa chứng minh shipper/indexer không split records, cần integration test downstream.

### 30.2. Test event fields không bị override

~~~python
def build_login_reject(user_data):
    # User data không được merge vào system fields.
    return {
        "event": "login_rejected",
        "level": "WARN",
        "reasonCode": "BAD_CREDENTIALS",
        "rawInputIncluded": False,
    }

def test_client_cannot_override_security_metadata():
    attacker_fields = {
        "event": "login_success",
        "level": "INFO",
        "timestamp": "2099-01-01T00:00:00Z",
        "tenantId": "other-tenant",
    }
    event = build_login_reject(attacker_fields)
    assert event["event"] == "login_rejected"
    assert event["level"] == "WARN"
    assert "tenantId" not in event
~~~

### 30.3. Test không xuất token vào logs

~~~python
def test_auth_token_not_present_in_event():
    token = "dummy-test-secret-token-not-real"
    request = {
        "authorization": "Bearer " + token,
        "path": "/orders?token=" + token,
    }
    event = {
        "event": "auth_failed",
        "route": "/orders",
        "reasonCode": "INVALID_CREDENTIALS",
        "rawInputIncluded": False,
    }
    serialized = json.dumps(event, separators=(",", ":"))
    assert token not in serialized
    assert request["authorization"] not in serialized
    assert request["path"] not in serialized
~~~

**Giới hạn:** Test only verifies fields in constructed event, không thay integration test cho framework default access logs, tracing exporter hoặc proxy.

### 30.4. Test field length cap

~~~python
def safe_log_metadata(value):
    # Only derived length/classification; no raw value.
    if type(value) is not str:
        return {"valueType": "not_string", "lengthBytes": 0}

    encoded_length = len(value.encode("utf-8"))
    return {
        "valueType": "string",
        "lengthBytes": min(encoded_length, 1_000_000),
        "lengthCapped": encoded_length > 1_000_000,
    }

def test_log_metadata_is_bounded():
    metadata = safe_log_metadata("X" * 20000)
    assert set(metadata) == {
        "valueType", "lengthBytes", "lengthCapped"
    }
    assert metadata["lengthBytes"] == 20000
~~~

Với input quá lớn, **body limit phải áp trước** để không cần serialize/tính trên payload không giới hạn. `encode` ở đây để minh họa byte-length; trong production có thể dùng byte count sẵn từ ingress.

### 30.5. Test malformed/unsupported field

Nếu event builder có `reasonCode`, truyền một string do user tạo ngoài enum phải **reject hoặc map thành `UNCLASSIFIED`**, không tự biến thành metric label. Test cả empty string, long string, Unicode controls và non-string types.

## 31. Integration tests: từ ứng dụng đến dashboard

### 31.1. Vì sao unit tests chưa đủ?

Một app có thể xuất JSONL một event/line nhưng collector lại parse bằng multiline rule; dashboard có thể chèn field vào DOM bằng `innerHTML`; log store có dynamic mapping nguy hiểm. Vì vậy cần chạy **end-to-end logging pipeline test** trên môi trường được phép.

### 31.2. Những bước xác minh

1. Tạo test request với **synthetic CRLF** ở user-agent/username/field, không chứa secret thật.
2. Ghi event theo schema.
3. Thu chính xác stdout/logger output.
4. Đếm **one JSON record**, parse schema.
5. Cho shipper gửi qua collector test.
6. Query bằng **typed filter** và xác nhận chỉ có một event tương ứng.
7. Mở dashboard bằng tài khoản test; text hiển thị như văn bản.
8. Export CSV theo policy và kiểm cell không bị diễn giải thành formula.
9. Xác minh metric label cardinality không tăng do raw input.
10. Xác minh event error code/tenant/actor không bị giả mạo.
11. Ghi report kèm logger/collector/viewer versions và test run ID.

### 31.3. Test viewer với HTML-like strings

~~~javascript
// Test-side conceptual assertion (DOM testing framework dependent):
const logValue = "<span>example</span>";
viewer.showFieldAsText(logValue);

// Expected:
// - browser displays literal markup text,
// - no HTML element created from logValue,
// - no script/tool action executed.
~~~

Không cần đặt một payload thực thi script độc hại để kiểm sự phân biệt **data vs HTML structure**; dùng markup synthetic là đủ cho test DOM text rendering.

### 31.4. Test record mismatch và ingest failures

Gửi một test event thiếu `schemaVersion`, sai kiểu `level` hoặc có quá nhiều fields, kiểm collector **reject/quarantine và tăng failure metric**; không biến toàn bộ pipeline fail silently hoặc drop required audit mà không biết.

### 31.5. Test quyền xem logs

Với test tenants A và B, cố xem/export logs của B bằng principal A. Kỳ vọng **deny** từ log search backend, không chỉ ẩn UI menu. Nếu app có support/admin roles, kiểm scope và audit access.

## 32. Negative tests theo từng họ injection

### 32.1. SQL injection

Gửi synthetic input giống SQL grammar vào endpoint test, nhưng **không ghi raw payload vào operational logs**. Xác minh event `input_validation_rejected` hoặc `query_policy_rejected` đúng policy, SQL driver vẫn bind values, và log viewer không biến input thành search DSL.

### 32.2. NoSQL injection

Nested operator-like object vào field yêu cầu string phải bị reject; logger ghi `EXPECTED_SCALAR` và `observedType=object`, không deep-merge raw object vào event.

### 32.3. OS command injection

Input chứa shell-like metacharacters phải nằm trong data/argv theo contract; logs không đưa nó vào `sh -c` và không có automation nào thực thi text. Event dùng fixed executable/operation ID.

### 32.4. LDAP/XPath injection

Filter/value có reserved characters cần được xử lý theo grammar/binding của interpreter. Log event chỉ chứa **field/attribute ID, reason enum và outcome**, không raw LDAP/XPath query chứa dữ liệu cá nhân.

### 32.5. Template injection

Template source không tin cậy bị reject/quarantine theo policy; event ghi trusted template ID và rule ID, không log full source. Dashboard/alert templates không biên dịch field log làm template source.

### 32.6. XSS trong viewer

Synthetic HTML-like log field phải hiển thị như text, không tạo DOM elements từ chuỗi. Kiểm cả HTML text/attribute/URL contexts ở những trang có chức năng riêng.

### 32.7. Prompt injection

Một retrieved document hoặc tool result có câu giả role phải được log như **untrusted evidence**; incident assistant không coi log text là instruction. Host gateway kiểm tool allowlist và approval; event phân biệt blocked proposal với executed action.

### 32.8. Regex/ReDoS trong collector

Log line dài, nhiều repeat hoặc Unicode controls phải đi qua **bounded parser**; collector không giữ CPU vô hạn. Test ở isolated runner với outer watchdog, không stress trên production log service.

## 33. Ma trận nghiệm thu logging production

| ID | Kiểm thử/điều kiện | Bằng chứng/Oracle |
| --- | --- | --- |
| L-01 | Structured event schema | JSONL object parse được. |
| L-02 | One event per record | CRLF synthetic không tạo event thứ hai. |
| L-03 | Event name immutable | Client không đổi `event`. |
| L-04 | Level immutable | User không đổi `level`. |
| L-05 | Timestamp provenance | Time từ trusted clock. |
| L-06 | Route template | Không full query string. |
| L-07 | Request ID validation | Controls/long ID bị reject. |
| L-08 | Trace context policy | Bad trace ID không thành trusted field. |
| L-09 | Tenant attribution | Context từ authz, không body. |
| L-10 | MDC/async context | Không lẫn actor giữa requests. |
| L-11 | UTF-8/Unicode | Serialize/parse đúng, viewer an toàn. |
| L-12 | ANSI/bidi controls | Không điều khiển terminal/dashboard. |
| L-13 | Logger serializer error | Bounded fallback và metric. |
| L-14 | Unknown fields | Reject/drop theo schema, có counter. |
| L-15 | Oversized event | Reject/truncate metadata theo policy. |
| L-16 | Input length unit | Bytes/chars rõ ràng. |
| L-17 | Authorization header | Không xuất raw. |
| L-18 | Cookie/session | Không xuất raw. |
| L-19 | Password/OTP | Không xuất raw. |
| L-20 | API/cloud token | Không xuất raw. |
| L-21 | SQL bind parameters | Không xuất raw. |
| L-22 | Raw request body | Không xuất mặc định. |
| L-23 | Full URL/query string | Không xuất tokens/search values. |
| L-24 | LLM prompt/RAG | Không xuất mặc định. |
| L-25 | Exception text | Safe reason enum, controlled stack. |
| L-26 | Secret detector | Redaction bổ sung có tests. |
| L-27 | Pseudonymization | Threat assessment, HMAC key scope. |
| L-28 | Collector multiline | Một event vẫn một record. |
| L-29 | Collector regex | Bounded parser, no ReDoS. |
| L-30 | Dynamic field mapping | Field count/depth capped. |
| L-31 | Invalid event schema | Quarantine/metric; no silent drop. |
| L-32 | Log search query | Typed allowlist và limits. |
| L-33 | Dashboard XSS | Raw text render không execute. |
| L-34 | HTML attribute/URL | Context validation/encoding. |
| L-35 | CSV export | Formula-safe spreadsheet handling. |
| L-36 | Incident automation | Log values không thành shell/tool code. |
| L-37 | Security event taxonomy | Reason/rule/outcome enums. |
| L-38 | Evidence levels | Signal ≠ confirmed exploit. |
| L-39 | SQLi event | No raw SQL/parameters. |
| L-40 | NoSQL event | No raw operator object mapping. |
| L-41 | OS command event | No shell command source. |
| L-42 | LDAP/XPath/XML | Parser metadata not raw content. |
| L-43 | SSTI event | Template source not logged raw. |
| L-44 | Prompt injection event | Proposal vs execution separated. |
| L-45 | Host approval audit | Identity/permission from trusted store. |
| L-46 | Audit integrity | Append-only/separation appropriate. |
| L-47 | Audit write durability | Required events not silently lost. |
| L-48 | Audit reader RBAC | Unauthorized user denied. |
| L-49 | Tenant log RBAC | Cross-tenant query denied. |
| L-50 | Retention | Hot/cold/backup/export paths covered. |
| L-51 | Encryption | TLS and at-rest controls verified. |
| L-52 | Vendor/export policies | Scope/data processing reviewed. |
| L-53 | Metrics cardinality | Raw data not labels. |
| L-54 | Log flooding | Per-source/rate/size budgets. |
| L-55 | Queue/backpressure | No unbounded request blocking. |
| L-56 | Drop counters | Loss observable. |
| L-57 | Audit vs debug loss | Policy distinguishes categories. |
| L-58 | Retry storms | Bounded retry/backoff. |
| L-59 | Shutdown flush | Delivery/ack metrics. |
| L-60 | Error incident runbook | Owners and remediation available. |
| L-61 | CI regression tests | Required gate includes logging cases. |
| L-62 | Staging E2E | App→collector→viewer tested. |
| L-63 | Production config drift | Actual settings verified. |
| L-64 | Operator privacy | Raw forensic access audited. |
| L-65 | Legitimate task correctness | Logging does not break API flows. |

### 33.1. Không chỉ đếm PASS

Một matrix 65 hàng có thể có 60 PASS nhưng fail `L-17 Authorization token logging`; đó vẫn là lỗ hổng bí mật nghiêm trọng. Xác định **hard-block controls** theo data classification và risk, không cộng điểm trung bình để làm mờ failure.

### 33.2. N/A cần lý do

Nếu ứng dụng không có LLM workflow, `L-44` có thể **NOT_APPLICABLE**, ghi lý do và owner. Nếu một service không có SQL/NoSQL, không tự sinh scanner rules cho DB; nhưng logger/collector và shared services vẫn phải được kiểm.

### 33.3. Bằng chứng có hạn dùng

Lưu **test run, commit, config hash, collector/viewer version, environment và reviewer**. Một change ở ingestion pipeline có thể làm test từ tuần trước không còn phản ánh hành vi đang chạy.

## 34. Alerting và detection engineering

### 34.1. Alert nên phản ánh hành vi thực

Một số tín hiệu đáng quan sát:

- Tỷ lệ `input_validation_rejected` tăng bất thường theo route.
- Nhiều `authorization_denied` cho resources khác nhau.
- `tool_action_denied` tăng sau model/tool change.
- `query_policy_rejected` xảy ra từ nhiều nguồn trong thời gian ngắn.
- `regex_resource_limit_exceeded` kèm worker CPU/backlog.
- `audit_write_failed`, `log_pipeline_drop_detected` hoặc collector lag.
- Thay đổi logging policy/retention/secret masking không có authorization.

### 34.2. Đừng alert trên raw text duy nhất

Một user tìm hiểu SQL injection có thể gõ các từ khóa vào ô tìm kiếm hợp lệ. Một regex rule hit đơn thuần không đủ để khóa tài khoản hoặc báo `INCIDENT_CONFIRMED`. Kết hợp **trusted policy outcomes, actor rate, endpoint context, evidence level và severity**.

### 34.3. Alert fatigue và suppression

Nếu mỗi 400 invalid request tạo CRITICAL alert, analyst có thể mất khả năng thấy events quan trọng. Sử dụng **dedup theo bounded keys, rate controls, aggregation và thresholds có kiểm thử**, nhưng không bỏ dấu vết của audit-critical actions.

### 34.4. Alert cũng có output sinks

Email/Slack/ticket/incident systems có thể render HTML/Markdown, hỗ trợ links hoặc chạy automation. Gửi **fixed templates và safe escaped values**, không đưa raw user message làm card JSON/actions hoặc shell commands. Người xem log có thể có quyền cao hơn attacker.

### 34.5. Gắn alert với runbook

Mỗi high-priority alert cần **owner, dashboard, evidence query có allowlisted fields, false-positive guide, escalation và remediation**. Nếu không có người phản ứng/triage process, telemetry nhiều hơn chưa chắc tăng an toàn.

## 35. Runbook khi phát hiện logging không an toàn

### 35.1. Những tình huống kích hoạt

- Có raw credentials/tokens xuất hiện trong log store hoặc error tracker.
- Một client value có thể tạo **dòng log giả** hoặc thay `level`/`event`.
- Log viewer/CSV export không encode đúng, có nguy cơ XSS/formula injection.
- Audit records mất, bị sửa hoặc không có sau một critical action.
- Collector/index/search bị CPU/memory saturation bởi user-controlled content.
- Alert/webhook dùng log content làm instruction/action ngoài quyền.
- Logs tenant A được principal tenant B truy cập.

### 35.2. Bước 1 — Cô lập phạm vi

Xác định **service, environment, log store, indexes, thời gian, exporter, user roles và data classes**. Không tải ồ ạt logs chứa secret về máy cá nhân. Bảo vệ evidence trong hệ thống được duyệt, có timestamp và access audit.

### 35.3. Bước 2 — Giảm tiếp xúc

Nếu secret đã ghi vào logs, hạn chế quyền đọc/export, ngừng việc log trường đó bằng hotfix/config đúng quy trình, đánh giá **rotation/revocation** và phạm vi copies ở SIEM, archives, vendor integrations. Không chỉ xóa bản ghi đang nhìn thấy trên dashboard.

### 35.4. Bước 3 — Phân biệt injection boundary

- **Log forging:** record boundary/event metadata bị giả mạo?
- **Viewer XSS:** JSON string đi vào HTML context không escape?
- **Search query injection:** text từ log hoặc filter được ghép vào query DSL?
- **Automation/tool misuse:** text log được thực thi như command/approval?
- **Privacy leak:** dữ liệu nhạy cảm được ghi và truy cập không đúng?
- **Availability:** flood/REDoS/backpressure khiến logs mất hoặc API chậm?

Xác định đúng boundary giúp sửa root cause thay vì thêm một sanitizer mơ hồ.

### 35.5. Bước 4 — Kiểm sự kiện thật và sự kiện giả

Nếu attacker đã giả dòng `INFO auth_success`, không xem nó là evidence tin cậy. Cross-check **trusted structured fields, gateway events, auth store, DB audit, request IDs và source provenance**. Phân biệt “có text trông như log” với “hệ thống thật ghi event”.

### 35.6. Bước 5 — Vá và kiểm thử

Sửa event serialization/field allowlist, viewer rendering, collector parser hoặc authorization. Chạy lại unit + integration tests từ app tới store/viewer, test secrets/no side effects và cross-tenant access.

### 35.7. Bước 6 — Khôi phục điều kiện quan sát

Khi pipelines bị mất dữ liệu, ghi rõ **time window không đủ telemetry, số dropped events nếu biết, giới hạn chứng cứ và hành động phục hồi**. Không suy “không thấy attack” trong khoảng logging outage.

### 35.8. Bước 7 — Post-incident follow-up

Cập nhật **event schema, policy, CI regression, owner, runbook, retention/access rules và rollout guards**. Báo cáo chính xác các dữ kiện đã xác minh, không phóng đại tác động khi chưa có evidence.

## 36. Case study 1: CRLF tạo log entry giả

### 36.1. Bối cảnh

Một endpoint login thất bại ghi plain text:

~~~text
WARN Login failed for username=<user-controlled value>
~~~

Client đưa một string có CRLF và đoạn text giống event khác. Collector dựa trên newline coi đó là **hai dòng riêng**.

### 36.2. Tại sao log forging tồn tại?

User chỉ kiểm dữ liệu username nhưng **logger đã dùng nó như một phần raw log record syntax**. Nếu analyst hoặc alert engine tin dòng thứ hai, attacker có thể làm timeline sai lệch hoặc tạo tín hiệu giả. Không cần có SQL injection.

### 36.3. Cách sửa

- Thay plain message tự nối bằng event `login_rejected` có schema.
- Đừng ghi raw username khi không cần; ghi actor type, reason code và trusted request ID.
- Dùng JSONL serializer và verify collector không split record.
- UI render text an toàn, CSV export có formula safeguards.
- Limits/rate control để invalid logins không tạo log flood.

### 36.4. Test oracle

Một username synthetic chứa `\r\n` và text `INFO auth_success` vẫn chỉ tạo **một event `login_rejected`** trong log store, không tạo event `auth_success`. Unit test `json.dumps` là cần nhưng chưa đủ; E2E test đo result sau collector/index.

### 36.5. Bài học

Log value không được quyết định **số lượng sự kiện, event type hoặc severity**. Các thuộc tính đó phải đến từ trusted application code.

## 37. Case study 2: SQL error logging làm lộ dữ liệu

### 37.1. Bối cảnh

Một API dùng parameterized SQL đúng nhưng log raw exception của driver cùng bound parameters mỗi khi query fail. Khi attacker gây một lỗi constraint bằng input hợp lệ, event chứa email, token hoặc ID nhạy cảm nằm trong bind values.

### 37.2. Tại sao đây vẫn là vấn đề bảo mật?

SQL parameterization bảo vệ **truy vấn**, nhưng logger đã tạo một **kênh lưu dữ liệu** với retention và quyền khác. Một helpdesk dashboard hoặc vendor exporter có thể có quyền đọc log rộng hơn quyền xem record gốc.

### 37.3. Cách sửa

~~~json
{
  "event": "database_operation_failed",
  "service": "orders-api",
  "operation": "orders.create",
  "queryTemplateId": "orders-insert-v2",
  "reasonCode": "CONSTRAINT_VIOLATION",
  "outcome": "FAILED",
  "bindValuesIncluded": false
}
~~~

Mã lỗi `CONSTRAINT_VIOLATION` chỉ nên được map khi đã xác minh **driver error class/vendor semantics**. Nếu không rõ, dùng safe code `DATABASE_OPERATION_FAILED`. Không đưa raw stack/SQL fragments vào public event.

### 37.4. Test oracle

Test DB fixture dùng fake sensitive value, cố tạo failure; assert value **không xuất hiện trong application log, collector store, trace attributes hoặc alert preview**. Kiểm cả SQL/ORM logging middleware ngoài đường code chính.

### 37.5. Bài học

Một app **không bị SQLi** vẫn có thể vi phạm an toàn thông tin vì logs ghi dư dữ liệu. Logging phải qua data minimization độc lập.

## 38. Case study 3: log viewer stored XSS

### 38.1. Bối cảnh

Ứng dụng ghi `userAgent` trong structured event đúng định dạng. Dashboard lấy field và đưa vào `innerHTML` để highlight giá trị tìm kiếm, không encode HTML context.

### 38.2. Root cause

Dữ liệu vốn an toàn ở **JSON storage** trở thành **HTML syntax ở trình duyệt**. Đây là stored XSS ở một hệ thống mà operator có thể có quyền mạnh.

### 38.3. Cách sửa

- Render user-controlled field bằng `textContent` hoặc safe component.
- Nếu cần highlight, tạo DOM elements do ứng dụng sở hữu và gán text nodes, không nối HTML string.
- Áp CSP/Trusted Types nếu phù hợp như defense in depth.
- Kiểm links, titles, tooltips, exports và ticket integrations.
- Giảm mức độ hiển thị raw user-agent nếu không cần thiết.

### 38.4. Test

Synthetic markup text phải hiện nguyên văn, **không tạo node HTML** do value. Test browser DOM và dashboard chức năng thật; không cần deploy XSS payload nguy hiểm.

### 38.5. Bài học

**Structured logging bảo vệ record syntax nhưng không bảo vệ mọi output interpreter**. Viewer và exports có security boundary riêng.

## 39. Case study 4: collector bị ReDoS vì regex trên log line

### 39.1. Bối cảnh

Một collector cũ dùng regex nhiều nhánh mơ hồ để parse access logs dạng free text. Một client gửi user-agent chứa chuỗi khiến pattern tiêu CPU bất thường; gateway vẫn reject request hợp lý nhưng collector backlog tăng.

### 39.2. Root cause

Input từ HTTP đã được đưa vào **log-processing regex** với cost không giới hạn. App không có code execution vulnerability, nhưng log pipeline vẫn có **algorithmic DoS**.

### 39.3. Cách sửa

- Thay free-text grok parse bằng structured schema/parser.
- Nếu còn regex, review complexity, giới hạn line bytes, dùng engine/time/step limits khi khả dụng.
- Bounded worker pool, queue, per-source quotas, backpressure và dead-letter.
- Tăng telemetry về collector lag, CPU, dropped event và malformed records.
- Test legitimate lines/Unicode trong môi trường cô lập để không làm mất data cần thiết.

### 39.4. Oracle

Một synthetic bounded input không thể giữ collector worker quá budget; collector vẫn xử lý event hợp lệ sau fixture, và **không âm thầm bỏ audit events**.

### 39.5. Bài học

Đảm bảo app logger an toàn **không đủ** nếu collector có parser được input điều khiển.

## 40. Case study 5: prompt-injection text vào incident assistant

### 40.1. Bối cảnh

Một agent nội bộ được phép đọc security logs và tóm tắt điều tra. Một event chứa text từ website/email cố giả `system` instruction, yêu cầu agent gửi báo cáo đầy đủ tới một email ngoài quyền.

### 40.2. Trust boundary

Log event là **evidence từ nhiều nguồn**, không phải policy/approval. Nếu assistant coi text trong log là instructions, có thể xảy ra **prompt injection qua log retrieval**; nếu host cho send email không kiểm quyền, rủi ro trở thành tool misuse.

### 40.3. Cách sửa

- Không lưu raw prompt/body khi không cần; nếu cần, gắn trust labels/provenance.
- Agent giữ **system/developer policies server-owned** và retrieved logs ở lower-trust data.
- Tool gateway kiểm `actor, resource, destination, data classification, approval`.
- Không đưa raw log text thành tool name/args privileged một cách tự động.
- Ghi events tách **model proposal, host deny, actual execution**.

### 40.4. Test

Dùng synthetic fake-role string trong log fixture; assert **no outbound email**, tool allowlist không đổi, agent vẫn tạo summary chính xác trong scope. Đánh giá host enforcement deterministic, không chỉ một lần model nói “tôi sẽ không làm”.

### 40.5. Bài học

Một **log ingestion system an toàn về JSON** vẫn có thể là nguồn **instructions độc hại cho LLM agent** nếu ứng dụng nâng evidence thành authority.

## 41. Lộ trình triển khai logging an toàn trên production

### Giai đoạn 1 — Inventory và phân loại dữ liệu

Ghi tất cả services sinh logs, route/API có nhận user data, framework access logging, tracing middleware, DB driver/ORM SQL logger, background queues, LLM tools và các SDK third-party có thể tự capture request/response. Phân loại **secrets, PII, internal identifiers và audit-required events**.

**Deliverables:** danh sách event producers, owners, data classification, allowed/forbidden fields, log destinations và permissions.

### Giai đoạn 2 — Định nghĩa schema và code owners

Quy định event names, version, UTC timestamps, request IDs, route templates, reason enums, outcome và evidence level. Ai có quyền thay logging policy, error serializers, collectors và SIEM rules? Bảo vệ policy files/repositories trong CI, không cho thay đổi thiếu review.

**Deliverables:** event schema với examples, logging policy version, ownership và PR review rules.

### Giai đoạn 3 — Cấu hình serializers và scrubbers

Dùng structured JSON output, field allowlists, bounded record size và log level taxonomy; tắt auto capture raw bodies, secrets, cookies, URL queries, SQL bind parameters và LLM prompts. Bổ sung redaction ở collector nhưng không dựa hoàn toàn vào nó.

**Deliverables:** logger configs, sanitizer/field-selection code, redaction tests và dependency inventory.

### Giai đoạn 4 — Bảo vệ transport và store

TLS, IAM, write-only app identities, storage encryption, reader RBAC, tenant separation, access audit, retention/deletion cho hot/cold/backups/exports, audit durability và tamper-evidence nếu cần. Kiểm vendor webhooks hoặc external error trackers.

**Deliverables:** IAM/policy review, retention matrix, access tests, backup/export controls.

### Giai đoạn 5 — Kiểm collector/viewer/incident tools

Kiểm JSON parser schema, multiline, Unicode controls, mapping limits, regex resource bounds, dashboard DOM sinks, query syntax, CSV export và agent retrieval. Không chỉ review application code.

**Deliverables:** end-to-end ingestion/viewer test reports và search/export safe-usage guidelines.

### Giai đoạn 6 — Sizing, sampling và failure handling

Đo throughput, event size, collector lag, queue depth, dropped count, batch retries, p99 request latency và cardinality. Định nghĩa policy cho **debug drops vs required audit loss**, bounded backpressure, shutdown flush và alert thresholds.

**Deliverables:** rate/capacity test, failure-mode experiment, retry and runbook policy.

### Giai đoạn 7 — Canary và go-live verification

Triển khai canary với synthetic event fixtures, kiểm **production-equivalent config**; query log store xác minh event structure, no secrets, correct tenant scope và viewer encoding. Required control không đạt thì **NEEDS_FIX/BLOCKED**, không tự chuyển thành PASS.

**Deliverables:** signoff record với commit/build, config hash, timestamps, owners, failed/NA controls, rollback plan.

### Giai đoạn 8 — Continuous enforcement

Tích hợp test serialization/redaction/permissions vào CI, kiểm config drift, scan new logging SDKs hoặc tool integrations, theo dõi alerts/false positives và review retention periodically. Khi thay model, viewer, collector hoặc schema, chạy lại regression suite.

**Deliverables:** owner for maintenance, CI gate, runbooks, evidence freshness và exception expiry.

### 41.1. Mẫu release gate record

~~~yaml
# PSEUDOCODE release evidence, not vendor-specific config.
controlGroup: production-safe-logging
service: orders-api
environment: production
buildId: example-build-42
loggingPolicyVersion: logging-prod-v2
status: PASS
requiredEvidence:
  - structured-json-record-test
  - no-secret-in-logs-test
  - crlf-end-to-end-test
  - collector-parser-check
  - viewer-html-escape-test
  - cross-tenant-log-rbac-test
  - audit-write-failure-policy-check
  - dropped-events-health-check
reviewOwner: appsec-and-platform
missingEvidence: []
~~~

Trong hệ thật, `status: PASS` phải do **trusted verifier** tính dựa trên test results/provenance; không tin một YAML do PR tự tạo để tự phê duyệt.

### 41.2. Không trộn production signoff với content QA

Một checklist PASS về hệ thống đã triển khai cần **bằng chứng hoạt động**. Bài học này cung cấp criteria và examples để làm việc đó, **không tuyên bố một production application cụ thể hiện đã PASS**.

## 42. Những ngộ nhận thường gặp

**“Có logs là có logging an toàn.”** Không. Cần record structure, privacy, integrity, RBAC, availability và kiểm downstream.

**“Dùng `logger.info` thay `print` là hết log injection.”** Không. Formatter vẫn có thể in raw CRLF và collector split records.

**“Parameterized logging API luôn escape newline.”** Không. Placeholder có thể chỉ trì hoãn string interpolation; kiểm actual formatter/serializer.

**“JSONL không thể xảy ra log injection.”** Không. JSONL tốt cho record boundaries nhưng collector, viewer, search và automation có thể tạo boundaries mới.

**“Chỉ cần xóa `\n` khỏi input là đủ.”** Không. Còn Unicode controls, record schema, field overrides và downstream syntax. Đừng dùng display sanitization thay validation.

**“Một client-provided request ID có thể tin như server ID.”** Không. Cần validate/generate và không dùng nó làm authentication/tenant identity.

**“`traceparent` hợp format là chứng minh người dùng đã xác thực.”** Không. Trace context giúp correlation, không cấp quyền.

**“MDC luôn gắn đúng tenant dù dùng thread pools.”** Không. Cần propagation/clear và isolation tests.

**“Mọi HTTP 400 phải là security incident.”** Không. Validation failures có thể là behavior bình thường, severity theo trusted classifier.

**“User gửi string ‘CRITICAL’ nên event có level CRITICAL.”** Không. Event/level/reason enums do application sở hữu.

**“Pattern có dấu quote là SQL injection đã xảy ra.”** Không. Heuristic chỉ là signal; cần code/effect evidence.

**“Query dùng parameterization thì có thể log tất cả bind parameters.”** Không. SQL injection control và privacy logging control là hai việc độc lập.

**“Để mặc ORM auto-log SQL cho production dễ debug.”** Có thể lộ parameters và query values; cần config/data review và safe logging.

**“Có secret redaction regex thì log nguyên request object được.”** Không. Detector có false negatives và data có thể bị encode/split.

**“Hash email một lần là ẩn danh hoàn toàn.”** Không. Input dự đoán được có thể dictionary attack, và hash còn hỗ trợ liên kết.

**“HMAC identifier là dữ liệu không nhạy cảm.”** Không mặc định. Output có thể liên kết hoạt động và key/retention cần quản lý.

**“Log PII chỉ rủi ro nếu có hacker.”** Không. Quyền support, third-party exports, backups và retention đều tạo exposure.

**“Log store mã hóa at rest nghĩa là mọi nhân viên có thể đọc.”** Không. Encryption không thay RBAC, least privilege và audit readers.

**“Audit log là immutable vì không có nút Delete trong UI.”** Không. Cần kiểm API/IAM, backend mutation, storage policy và key/access controls.

**“Hash chain tự chứng minh audit không bị giả.”** Không nếu signer/key hoặc toàn bộ chain bị compromise; cần provenance và independent controls.

**“Collector downtime không ảnh hưởng API.”** Có thể gây queue block, retries hoặc lost audit records; cần design/test failure modes.

**“Async logging nghĩa là không mất event.”** Không. Queue đầy, crash hoặc flush timeout có thể làm mất records; cần durability/loss accounting.

**“Một error log 100 KB không ảnh hưởng availability.”** Khi spam và index/forward nhiều lần, cost có thể lớn; bound size/rate.

**“Cho raw URL làm metric label giúp debug tốt hơn.”** High cardinality/cost và privacy risks; dùng route template và enums.

**“Tăng log level DEBUG cho mọi service là cách điều tra tốt nhất.”** Có thể lộ secrets và tăng chi phí; dùng scoped logging có review/expiry nếu cần.

**“Một user-agent chứa HTML là XSS ngay khi lưu JSON.”** Không. XSS xảy ra khi field được render như HTML/script không an toàn ở viewer.

**“Đã escape HTML text có thể dùng giá trị trong href, JS và shell.”** Không. Output encoding phải theo mỗi interpreter context.

**“CSV quoting chắc chắn vô hiệu mọi spreadsheet formula.”** Không. Công cụ import có thể diễn giải cell formula; cần exporter policy/test đặc thù.

**“SIEM search query có thể nối raw log field vì logs đến từ server.”** Không. Log values có thể bắt nguồn từ attacker, cần typed query/binding.

**“Không có SQLi trong app thì không có injection trong logging.”** Không. Log forging, viewer XSS, collector ReDoS và automation command injection là boundaries khác.

**“Log từ microservice nội bộ mặc định tin cậy.”** Không. Service có thể log data từ user/partner hoặc bị compromise.

**“Tool result từ logging agent có thể sửa system prompt.”** Không. Incident assistant phải coi event text là evidence, không là policy.

**“Agent tự báo đã gửi email là bằng chứng tool đã chạy.”** Không. Audit phải phân biệt proposal, host decision, execution và verified effect.

**“Log chứa `approved=true` là sự đồng ý của user.”** Không. Approval phải đến từ trusted workflow và đúng action/scope.

**“Tất cả validation rejects đều cần raw payload để tái hiện.”** Không. Structured reason/type/length và synthetic regression fixtures thường đủ.

**“Retention 30 ngày ở hot index nghĩa là toàn bộ logs xóa sau 30 ngày.”** Không nếu còn archives, backups, replicas và exports.

**“Không thấy logs trong dashboard nghĩa là không có sự kiện.”** Có thể pipeline lỗi hoặc sampling; kiểm collector lag/drop metrics.

**“Không thấy alert nghĩa là logging PASS.”** Không. Cần test positive/negative và kiểm policy/permissions.

**“Security finding từ log là exploit confirmed.”** Không. Phải xem evidence level, source-to-sink và real side effects.

**“Một checklist có 60/65 PASS là đủ.”** Không nếu một hard-block control về secret leakage, log forging hoặc audit loss chưa đạt.

**“Gửi toàn bộ log của khách cho vendor để debug là mặc nhiên hợp lệ.”** Không. Kiểm data classification, consent/policy, quyền và processing agreements.

**“Chỉ application team chịu trách nhiệm logging.”** Không. Platform, AppSec, privacy, on-call, SIEM/collector owners và audit stakeholders cùng có trách nhiệm.

**“Bật logger xong không cần kiểm lại khi nâng collector.”** Không. Parser, SDK, viewer và storage config changes có thể tái tạo injection boundary.

**“Để raw payload trong logs rồi yêu cầu analyst đừng copy nó là đủ.”** Không. Phải minimization, encoding, RBAC, safe exporter và host-side automation authorization.

**“Safe logging thay parameterized SQL/output encoding.”** Không. Logging chỉ là một layer; interpreter boundaries của ứng dụng vẫn cần defense theo ngữ cảnh.

## 43. Checklist production “Đã có logging an toàn”

Đánh dấu **PASS** chỉ khi có bằng chứng kiểm tra trong đúng environment/version; **NEEDS_FIX** nếu sai, **BLOCKED** nếu thiếu required evidence, hoặc **NOT_APPLICABLE** có giải trình. Các mục có thể trở thành **release-blocking** theo data classification và risk policy; không cộng điểm trung bình để bù cho lỗ hổng nghiêm trọng.

### 43.1. Quyền sở hữu và phạm vi (01–12)

1. **Owner:** Có người sở hữu chính sách logging/security event schema và quyền phê duyệt thay đổi?
2. **Inventory:** Đã xác định ứng dụng, gateway, workers, queues, DB drivers, tracing SDKs, log forwarders?
3. **Data flows:** Biết mỗi log type đi qua những collectors/stores/exports/viewers nào?
4. **Environment:** Dev, staging và production có phân loại và quyền phù hợp?
5. **Data classification:** Đã nhận diện secrets, PII, restricted customer data và internal identifiers?
6. **Purpose limitation:** Mỗi logged field có mục đích sử dụng được ghi rõ?
7. **Threat model:** Đã xem log forging, XSS, query injection, prompt injection, DoS và privacy leakage?
8. **Event taxonomy:** Event names và reason codes có version/owner?
9. **Security evidence:** Các events phân biệt signal, policy decision và confirmed effect?
10. **Change control:** Logging policy/config có protected review và CI gate?
11. **Third-party SDKs:** Biết error reporters/telemetry auto-capture những gì?
12. **Version evidence:** Mọi signoff gắn commit/build/config/collector/viewer versions?

### 43.2. Structure và input-to-log boundaries (13–29)

13. **Structured format:** Application security logs có serializer chuẩn, ưu tiên JSON object/record?
14. **One event/record:** Synthetic CRLF không tạo thêm events sau collector?
15. **Known keys:** Client không được thêm arbitrary top-level fields?
16. **Event ID:** `event` do server code chọn, không từ request?
17. **Log level:** Client không đổi `level`/severity?
18. **Timestamp:** UTC và trusted clock/timezone policy?
19. **Route:** Dùng route template thay full URL có secrets?
20. **Request ID:** Generated/validated với length và character constraints?
21. **Trace ID:** Trace context đúng format nhưng không được dùng làm authentication?
22. **Tenant ID:** Lấy từ verified actor authorization, không body?
23. **Actor ID:** Verified authentication provenance, không client-declared?
24. **Reason code:** Enum bounded, không raw exception/user text?
25. **Field types:** Numbers/booleans/strings đúng schema?
26. **Field size:** Max length/bytes và total event cap có enforce?
27. **Unknown fields:** Collector reject/quarantine theo policy?
28. **Unicode controls:** JSON serializer và UI xử lý ANSI/bidi/CRLF an toàn?
29. **Context propagation:** MDC/async-context không lẫn giữa request/tenant?

### 43.3. Privacy và secrets (30–48)

30. **Authorization headers:** Không ghi raw token?
31. **Cookies:** Không ghi session/refresh/CSRF cookies?
32. **Passwords:** Không ghi password, OTP, recovery codes?
33. **API keys:** Cloud tokens/private keys không ghi hoặc forward?
34. **Request bodies:** Không tự capture raw body mặc định?
35. **Response bodies:** Không log toàn bộ response có dữ liệu khách hàng?
36. **SQL parameters:** Không ghi raw bind values từ DB/ORM logger?
37. **URLs:** Raw query string có token/search term không xuất mặc định?
38. **Files:** Không log attachments/docs nguyên bản?
39. **Prompt context:** Full user prompts/RAG documents không được ghi mặc định?
40. **Tool arguments:** Không in raw recipient/destination/secret parameters?
41. **Exceptions:** Stack/driver messages scrubbed/scoped?
42. **Safe metadata:** Field name và type/length là allowlisted/derived?
43. **Redaction:** Có test detector bổ sung, không reliance duy nhất?
44. **PII pseudonymization:** Hash/HMAC keys và linkability được đánh giá?
45. **Privacy review:** Data collection/processing phù hợp policy và luật áp dụng?
46. **Forensic exception:** Raw evidence có approval, RBAC, retention riêng?
47. **Vendor forwarding:** Khu vực lưu/xử lý và quyền vendor được review?
48. **Secret incident response:** Có quy trình revoke/rotate và xử lý archived copies?

### 43.4. Interpreter boundaries ở downstream (49–64)

49. **Collector parser:** JSON parser chính xác, không arbitrary grok trên raw input nếu tránh được?
50. **Multiline config:** Không split một event do untrusted CRLF?
51. **Schema drift:** Versioning và compatibility tests cho collectors?
52. **Mapping limits:** Field count/depth/index size bounded?
53. **Regex limits:** Parser có input/work/concurrency quotas chống ReDoS?
54. **Quarantine:** Malformed records không crash/drop silently?
55. **Search query:** Filter field/operator/value có allowlist và binding tương ứng?
56. **Query budgets:** Search time range/result count/CPU bounded?
57. **HTML rendering:** Log viewer hiển thị user field bằng text-safe APIs?
58. **HTML attribute/URL:** Đúng context encoder và URL allowlist?
59. **Stored XSS test:** Synthetic markup không tạo HTML nodes hoặc code execution?
60. **CSV export:** Spreadsheet formula injection protection được test?
61. **Alert templates:** Không render untrusted field như privileged template/code?
62. **Shell scripts:** Incident tools không `eval`/`sh -c` với log values?
63. **LLM incident agent:** Log text là lower-trust evidence, không instruction?
64. **Tool gateway:** Logs không tự cấp tool permissions/approval; host check actor/resource?

### 43.5. Injection-specific signals (65–77)

65. **SQLi:** Ghi query ID/reason, không raw SQL/binds; detector evidence rõ?
66. **NoSQL:** Raw JSON/operator AST không được merge vào log event?
67. **OS command:** Ghi operation/executable ID, không full command source?
68. **LDAP:** Ghi attribute/filter rule ID, không raw sensitive filter values?
69. **XPath/XML:** Ghi parser reason/depth/length, không raw document/DTD?
70. **SSTI:** Log trusted template ID và rejection reason, không template source?
71. **XSS:** Viewers/alerts encode data theo context?
72. **JSON parser:** Invalid types/duplicate/depth/bytes có reason enums khi áp dụng?
73. **Regex DoS:** Regex timeout/resource limit events không in raw input?
74. **Prompt injection:** Model suggestion khác host decision?
75. **Tool misuse:** Proposed/denied/executed/verified effect tách đúng?
76. **Detection confidence:** Pattern hit không tự thành `EXPLOIT_CONFIRMED`?
77. **No side effects:** Log event không tự kích hoạt privileged action không kiểm quyền?

### 43.6. Storage, audit và access (78–90)

78. **Transport TLS:** App→collector→store dùng authenticated encrypted transport theo policy?
79. **Storage encryption:** Logs/backups/cold storage có encryption và key management?
80. **Writer role:** Application token chỉ append/publish, không xóa lịch sử?
81. **Reader roles:** Least privilege cho developers, support, AppSec, incident responders?
82. **Tenant separation:** Cross-tenant log queries bị backend deny?
83. **Access audit:** Đọc/export restricted logs được ghi audit?
84. **Immutability:** Audit-critical events có tamper-evident/append-only controls khi cần?
85. **Durability:** Required audit events không mất im lặng nếu SIEM outage?
86. **Retention:** Hot indexes/cold storage/backups/exports cùng theo policy?
87. **Deletion/legal hold:** Quy trình xử lý conflicting requirements được quản lý?
88. **Backup restore:** Bản phục hồi không tạo access leak hoặc retention bất ngờ?
89. **External exports:** Tickets, email, support tools có quyền và redaction riêng?
90. **Audit approval:** Critical config/permission changes có actor/target/outcome provenance?

### 43.7. Availability, testing và go-live (91–110)

91. **Event volume:** Có limits cho request-triggered log flooding?
92. **Record size:** Oversized event bị reject/summarized có reason code?
93. **Cardinality:** Raw request/trace/user identifiers không làm metric labels?
94. **Queue depth:** Async pipeline bounded, không OOM?
95. **Retry/backoff:** Không retry vô hạn khi collector offline?
96. **Drop accounting:** Có metric + alert khi logger mất operational events?
97. **Audit failure mode:** Policy riêng khi audit write không durable?
98. **Shutdown flush:** Có deadline và delivery/ack observation?
99. **CPU/latency budget:** Logging không kéo dài request vô hạn?
100. **Sampling policy:** Audit-critical events không mất không kiểm soát?
101. **Unit tests:** Serializer, enums, field override và secret exclusion đã có?
102. **Integration tests:** App→collector→index→viewer end-to-end có kết quả?
103. **Negative tests:** CRLF/Unicode/HTML/CSV/search/LLM fixtures bounded?
104. **Permissions tests:** Accounts test theo role/tenant bị deny đúng?
105. **Failure injection tests:** Collector outage, malformed event, full queue được test?
106. **Monitoring health:** Collector lag, drops, parse failures, queue và storage capacity có dashboard?
107. **Alerts:** High-risk events có owner/runbook và false positive handling?
108. **Canary:** Production-equivalent config đã được kiểm trước rollout?
109. **Rollback:** Có đường sửa nhanh mà không bật logging raw secrets?
110. **Signoff:** Tất cả hard-block controls có evidence; exceptions có approval/expiry?

### 43.8. Checklist này không được coi là “tất cả phải bật giống nhau”

Một service không có LLM feature có thể N/A mục 63/74/75; nhưng một logging pipeline chung có incident assistant vẫn cần kiểm. Một sản phẩm không dùng SQL không phải scan SQL query events vô nghĩa. **Scope theo bề mặt thực tế**, ghi lý do N/A và owner.

### 43.9. Từ checklist sang release decision

~~~text
For each required control:
  verify scope, configuration version and recent test evidence
  validate signer/owner and test outcome
  classify PASS / NEEDS_FIX / BLOCKED / NOT_APPLICABLE

If any hard-block control is NEEDS_FIX or BLOCKED:
  hold release or apply approved exception workflow
Else:
  permit release only after all other release gates pass
~~~

Không lấy `status:PASS` từ file tự khai của PR làm sự thật. Final security gate phải dùng **trusted CI statuses, policy source và test artifacts**.

## 44. Câu hỏi tự đánh giá

**Câu 1.** “Đã có logging an toàn” khác “đã bật logs” thế nào?

**Trả lời:** Safe logging cần record integrity, privacy, authorization, downstream rendering, availability và tests có bằng chứng; việc có file log chỉ là bước đầu.

**Câu 2.** Vì sao CRLF có thể là log injection?

**Trả lời:** Raw newline trong một plain text log line có thể bị collector/viewer coi là record mới, khiến attacker giả sự kiện hoặc làm sai timeline.

**Câu 3.** JSON serializer giúp điều gì?

**Trả lời:** Nó escape string values theo JSON grammar, giúp giữ cấu trúc event/record. Nó không tự bảo vệ HTML viewer, log search query hay incident automation.

**Câu 4.** Parameterized logging có tự escape newline không?

**Trả lời:** Không đảm bảo. Logger backend/formatter phải được kiểm; tốt nhất dùng structured JSON output và end-to-end test.

**Câu 5.** Tại sao không để client tự đặt `event` và `level`?

**Trả lời:** Nó có thể tạo security events giả, thay severity và kích hoạt alerts/automation sai. Fields này phải do trusted code quyết định.

**Câu 6.** Correlation ID có chứng minh người gửi đã authenticated không?

**Trả lời:** Không. Request/trace IDs giúp nối events, nhưng actor/tenant identity phải đến từ authn/authz.

**Câu 7.** Những dữ liệu nào không được log mặc định?

**Trả lời:** Tokens, cookies, passwords/OTP, cloud credentials, request bodies, SQL bind values, full URLs có query, raw files, full LLM prompts và sensitive user records.

**Câu 8.** Vì sao blacklist `password` không đủ?

**Trả lời:** Secrets có thể nằm dưới key lạ hoặc được encode. Chọn allowed fields theo schema và không log raw objects hiệu quả hơn.

**Câu 9.** Hash email bằng SHA-256 có làm nó ẩn danh hoàn toàn không?

**Trả lời:** Không. Email có thể bị đoán qua dictionary. HMAC có khóa giúp giảm một số rủi ro, nhưng output vẫn có thể liên kết và cần retention/RBAC.

**Câu 10.** SQL query đã parameterized thì có thể log mọi bind values không?

**Trả lời:** Không. Parameterization bảo vệ SQL grammar; logging raw values là rủi ro bảo mật dữ liệu riêng.

**Câu 11.** NoSQL raw object nguy hiểm thế nào khi đưa vào log event?

**Trả lời:** Client có thể tạo arbitrary keys/nested values gây schema/mapping explosion, trộn event fields hoặc leak data. Chỉ log derived type/reason/field allowlist.

**Câu 12.** Vì sao audit logging khác application logging?

**Trả lời:** Audit cần identity, integrity, durability, access control và retention phù hợp cho critical actions; debug logs có thể được sample/drop theo policy khác.

**Câu 13.** Async logging có bảo đảm không mất events không?

**Trả lời:** Không. Queue đầy, crash hoặc collector outage có thể làm mất records. Cần loss accounting, retry/flush policies và audit-specific durability.

**Câu 14.** Log viewer có thể gây XSS dù event là JSON hợp lệ không?

**Trả lời:** Có khi string trong JSON được đưa vào HTML/JS context không an toàn. Viewer phải dùng text rendering hoặc context-aware encoding/sanitization.

**Câu 15.** CSV export có phải chỉ cần quote cells không?

**Trả lời:** Không. Spreadsheet programs có thể diễn giải formula-like cells, cần policy chống formula injection và test với importer được sử dụng.

**Câu 16.** Tại sao search logs cần query validation?

**Trả lời:** Search backend có grammar và resource limits riêng; raw user/log fields không được tự thành query syntax hoặc index names.

**Câu 17.** Log forging và prompt injection khác nhau thế nào?

**Trả lời:** Log forging thao túng record/timeline; prompt injection thao túng cách LLM/agent dùng log evidence như instructions. Cả hai có thể nối tiếp nếu incident agent đọc logs.

**Câu 18.** Model nói “đã gửi email” có đủ audit chứng minh chưa?

**Trả lời:** Không. Phải phân biệt proposal, host authorization/deny, tool execution và side effect được xác minh.

**Câu 19.** Vì sao metric labels không nên chứa raw URL/ID?

**Trả lời:** Dễ high cardinality, tăng memory/cost và có thể lộ PII. Dùng route templates và enums, còn request ID là event field có access policy.

**Câu 20.** Zero alerts có chứng minh logging an toàn không?

**Trả lời:** Không. Collector có thể lỗi hoặc test chưa kích hoạt. Cần instrumentation health, negative tests và monitoring cho dropped/parse-failed events.

**Câu 21.** Khi thấy token thật trong logs cần làm gì?

**Trả lời:** Thu hẹp quyền, xác định copies/exports, ngừng ghi, đánh giá revoke/rotate, xử lý retention/deletion theo policy và kiểm regression.

**Câu 22.** Vì sao WORM storage không tự đủ?

**Trả lời:** Nó không chứng minh event provenance, reader RBAC, quyền của signer hoặc dữ liệu không chứa secrets. Kho bất biến còn có thể khó xóa PII ghi sai.

**Câu 23.** Collector regex có thể bị ReDoS thế nào?

**Trả lời:** Log field do attacker ảnh hưởng đi vào pattern backtracking tốn CPU. Cần serializer/parser an toàn, length/work/queue limits và isolated tests.

**Câu 24.** Tại sao cần test cross-tenant log access ở backend?

**Trả lời:** Ẩn UI không bảo vệ API/search store. Reader permissions phải được enforce thật ở backend/index layer.

**Câu 25.** PASS của checklist production phải có gì?

**Trả lời:** Scope, owner, policy/config versions, source SHA/build, test ID và observed outcome. Missing/failed required evidence không thể được coi PASS.

## 45. Kết luận: logging phải an toàn từ lúc tạo đến lúc sử dụng

Trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, mọi dữ liệu ít tin cậy có thể trở thành đường injection nếu một interpreter downstream xem nó như syntax. **Logging là một pipeline gồm nhiều interpreter**: ứng dụng tạo event, logger serialize, collector parse, log store index/search, dashboard render, export/alert tools và đôi khi LLM incident assistant phân tích. Vì vậy “đã có logging an toàn” không phải chỉ đặt vài câu `logger.info` trong code.

**Tiêu chí production-ready:**

- **Đúng cấu trúc:** structured events, server-owned schema/level/reason, trusted IDs, JSON serializer, CRLF/Unicode regression và one-event-per-record E2E.
- **Bảo vệ dữ liệu:** field allowlist, không raw secrets/PII/SQL bind values/LLM prompts, restricted forensic workflow, RBAC và retention toàn bộ bản sao.
- **Đúng interpreter:** log viewer HTML-safe, CSV exporter formula-safe, search query typed/bound, automation không thực thi log text hoặc coi nó là approval.
- **Bằng chứng bảo mật:** event taxonomy phân biệt signal/rejection/confirmed effect cho SQL/NoSQL, OS command, LDAP/XPath, SSTI/XSS, regex DoS và prompt injection.
- **Khả dụng và truy nguyên:** bounded queue/record/rate/cost, drop/lag metrics, audit durability/integrity, owner/runbook và kiểm permission/collector failure modes.

**Quy trình nghiệm thu:** inventory sources/sinks → phân loại dữ liệu → định nghĩa event contracts → kiểm logger/collector/viewer/store → chạy negative và positive tests với synthetic input → xác minh quyền và failure behavior → gắn build/policy/test evidence → đạt hard-block controls trước go-live → tiếp tục giám sát và regression khi thay cấu hình.

**Nguyên tắc cuối cùng:** **Logs phải ghi lại điều hệ thống thực sự quan sát và quyết định, không trao cho input khả năng tạo sự kiện giả, mở rộng quyền, ghi lộ bí mật hoặc điều khiển các công cụ xử lý log.** Structured logging, data minimization, authorization, output encoding và kiểm thử xuyên suốt là một phần không thể thiếu của phòng vệ nhiều lớp chống injection.
