# Luồng log và monitoring không làm lộ input

Log, metric, trace và security event giúp đội vận hành hiểu request đã đi qua hệ thống như thế nào, phát hiện lỗi parser, điều tra sự cố và theo dõi hiệu quả của các kiểm soát bảo mật. Nhưng telemetry thường được gửi tới nhiều hệ thống, lưu lâu hơn dữ liệu nghiệp vụ và có nhiều người hoặc công cụ truy cập. Nếu ghi nguyên request, header, exception hoặc nội dung đã bị từ chối, chính luồng quan sát có thể trở thành nơi rò rỉ token, password, dữ liệu cá nhân, nội dung XSS hoặc file nhạy cảm.

**Luồng log và monitoring không làm lộ input** nghĩa là thiết kế đường đi của telemetry sao cho dữ liệu được giảm thiểu và phân loại ngay tại nguồn, được redact trước khi serialize hoặc chuyển tiếp, chỉ giữ những trường có mục đích vận hành rõ ràng, rồi được bảo vệ ở collector, storage, dashboard và export. Không nên trông chờ một bộ lọc ở cuối pipeline sẽ cứu được mọi dữ liệu nhạy cảm đã bị ghi vào nhiều nơi.

Nguyên tắc cốt lõi là ghi lại *sự kiện và kết quả kiểm soát*, không sao chép toàn bộ input. Ví dụ, ghi `JSON_DUPLICATE_KEY` và số byte body có ích hơn ghi nguyên JSON chứa password. Ghi `UNSAFE_URL_SCHEME` có ích hơn ghi toàn bộ URL có query token. Khi cần điều tra sâu, dùng một quy trình evidence riêng, có phê duyệt, quyền truy cập hạn chế và thời hạn rõ ràng.

## 1. Xác định dữ liệu nào có thể rò rỉ

Input không tin cậy xuất hiện ở nhiều vị trí hơn request body. Trước khi thiết kế logging, lập danh sách nguồn dữ liệu và các hệ thống nhận telemetry.

| Nguồn | Ví dụ dữ liệu rủi ro | Rủi ro khi ghi log |
|---|---|---|
| HTTP headers | `Authorization`, `Cookie`, `Set-Cookie`, API key, custom token | Chiếm phiên, truy cập API, lộ credential |
| URL | Query token, email, search term, identifier trong path | Lộ qua access log, proxy log, referrer và analytics |
| Request body | Password, thông tin thanh toán, nội dung người dùng, file metadata | Lộ PII, secret hoặc nội dung độc hại |
| Parser/validator error | Exception chứa raw value, offset, fragment input | Echo input nhạy cảm hoặc log injection |
| File upload | Filename, EXIF, document metadata, file content | Lộ thông tin cá nhân, malware sample hoặc nội dung riêng tư |
| Authentication context | Session ID, access token, refresh token, credential claims | Chiếm tài khoản hoặc tiết lộ danh tính |
| Trace context/baggage | User ID, tenant, email hoặc metadata tùy ý | Lan truyền dữ liệu qua nhiều service và vendor |
| Browser security report | `blocked-uri`, `document-uri`, `source-file`, query string | Report giả, XSS trong dashboard, lộ URL |
| Application exception | SQL, filesystem path, stack trace, object dump | Lộ kiến trúc nội bộ và giá trị đầu vào |
| Monitoring labels | Raw path, user ID, request ID, IP | Cardinality cao và tạo bản sao dữ liệu nhạy cảm |

### 1.1. Phân loại trước khi ghi

Mỗi field cần được xếp vào một nhóm:

- **Public/operational:** route template, HTTP method, status code, parser type, release ID.
- **Internal metadata:** service name, policy version, dependency name, error category.
- **Personal data:** email, phone, IP, user/tenant identifier hoặc dữ liệu có thể liên kết một cá nhân.
- **Secret/authentication data:** password, cookie, session ID, access/refresh token, API key, private key.
- **User content:** comment, search text, HTML, JSON body, filename hoặc file content.
- **Security evidence:** dữ liệu cần bảo toàn cho điều tra nhưng có thể chứa nội dung nhạy cảm.

Phân loại phải dựa trên ý nghĩa và khả năng kết hợp dữ liệu. Một request ID ngẫu nhiên không phải password, nhưng ID ổn định được dùng để theo dõi một người qua nhiều hệ thống có thể trở thành pseudonymous identifier. Một URL không có token rõ ràng vẫn có thể chứa email hoặc thông tin sức khỏe trong query.

### 1.2. Đặt mục đích cho từng trường

Trước khi thêm field vào log event, trả lời ba câu hỏi:

1. Field này giúp phát hiện lỗi, đo SLO hay điều tra tình huống nào?
2. Có thể thay bằng enum, category, length, count, route ID hoặc hash có kiểm soát không?
3. Ai cần truy cập, trong bao lâu và có thể xuất field này sang vendor nào?

Nếu không xác định được mục đích và người dùng của field, không nên ghi nó mặc định. Việc “có thể hữu ích sau này” không phải lý do đủ để sao chép raw input vào telemetry.

## 2. Thiết kế pipeline telemetry an toàn

Một pipeline tốt có nhiều lớp kiểm soát. Lớp đầu tiên là nơi ứng dụng tạo event; sau đó là serializer, transport, collector, storage, query/dashboard và export.

```mermaid
flowchart LR
    A[Untrusted request/input] --> B[Parser and application]
    B --> C[Event builder: allowlist fields]
    C --> D[Redaction and size limits]
    D --> E[Structured serializer]
    E --> F[Authenticated telemetry transport]
    F --> G[Collector validation and filtering]
    G --> H[Access-controlled storage]
    H --> I[Dashboard / alert / export]
    I --> J[Context-safe rendering and audit]
```

Ở mỗi bước, chỉ chuyển tiếp dữ liệu cần thiết. Redaction tại event builder bảo vệ cả log local và các destination tiếp theo. Collector vẫn cần validate và filter vì producer có thể lỗi hoặc gửi event từ phiên bản cũ, nhưng collector không nên là lớp đầu tiên nhìn thấy secret.

### 2.1. Allowlist event fields

Tạo event từ các field được định nghĩa rõ thay vì serialize toàn bộ request, response hoặc object runtime.

```ts
logger.info({
  event_name: 'input.validation.rejected',
  request_id: requestContext.requestId,
  route_id: 'profile.update',
  parser: 'json',
  error_code: 'UNKNOWN_FIELD',
  http_status: 400,
  body_bytes: requestBodyLength,
  release: buildInfo.releaseId
}, 'Request rejected by schema validation');
```

Ví dụ ghi category và metadata có giới hạn. Không thêm `req.headers`, `req.body`, `req.cookies`, `error.message` hoặc object user nguyên vẹn vào event để “có đủ context”.

### 2.2. Redact trước serializer và transport

Redaction nên diễn ra khi tạo event, trước khi serializer biến object thành JSON hoặc text. Nếu chỉ lọc sau khi ghi file, dữ liệu đã có thể xuất hiện trong local disk, stdout collector, crash dump hoặc hệ thống forward khác.

Một cách làm là xây dựng DTO log riêng có kiểu và chỉ cho phép các trường an toàn. Không dựa hoàn toàn vào một danh sách tên field như `password`, vì secret có thể nằm dưới tên khác (`credential`, `auth`, `tokenValue`) hoặc trong nested object. Kết hợp allowlist field, phân loại schema và quy tắc redaction cho các trường đặc biệt.

### 2.3. Mỗi destination là một sink riêng

Ứng dụng có thể gửi cùng event tới stdout, file, SIEM, APM, error monitoring, data lake hoặc vendor analytics. Kiểm tra tất cả destination, kể cả bản sao tạm, retry queue, dead-letter queue và backup. Một sink được bảo vệ không có nghĩa mọi sink khác cũng được bảo vệ.

Không đưa raw input vào message queue chỉ để “đến collector rồi mới redact”. Queue, retry và dead-letter thường có retention dài, nhiều consumer và quyền truy cập rộng hơn dự kiến.

## 3. Structured logging và log injection

Structured logging giúp giữ ranh giới giữa các record và phân tích theo field. Nhưng structured logger chỉ bảo vệ serialization theo format của nó; nó không tự quyết định field nào được phép ghi, không redacts secrets và không bảo vệ mọi dashboard downstream.

### 3.1. Tránh nối raw input vào message

Không ghi log theo cách nối chuỗi với dữ liệu không tin cậy:

```ts
// Không an toàn: input có thể chứa CR/LF hoặc nội dung gây hiểu nhầm.
logger.info(`request failed: ${externalRequestId} ${rawPath}`);
```

Input có CR/LF, delimiter hoặc chuỗi giả timestamp/level có thể tạo log forging trong text log. Raw path cũng có thể chứa query token hoặc PII.

Hãy dùng field riêng với giá trị đã giới hạn:

```ts
logger.warn({
  event_name: 'request.rejected',
  request_id: requestContext.requestId,
  route_id: 'document.download',
  error_code: 'INVALID_REQUEST_TARGET'
}, 'Request rejected');
```

### 3.2. JSON serialization không phải redaction

JSON serializer escape quote, backslash và control characters theo JSON grammar, giúp input không tạo thêm JSON field hoặc record mới khi được đặt trong string value. Nhưng serializer vẫn ghi nguyên nội dung nếu ứng dụng truyền password hoặc token vào field. Vì vậy, cần allowlist và redaction trước serialization.

Sau khi JSON log được đưa vào HTML dashboard, CSV export hoặc terminal, mỗi sink lại có quy tắc output riêng. Dashboard phải render nội dung như text và encode HTML; CSV export cần chống formula injection; terminal viewer phải xử lý control characters. Không coi “log là JSON” đồng nghĩa an toàn ở mọi nơi.

### 3.3. Tên field và event name phải do ứng dụng kiểm soát

Không cho client tự đặt tên field, severity hoặc event name. Nếu attacker điều khiển `level=error`, `event=admin.login.success` hoặc key động trong log object, hệ thống phân tích có thể hiểu sai sự kiện. Dùng enum hoặc constant do ứng dụng định nghĩa.

## 4. Redaction cho header, URL và body

Redaction cần được thực hiện theo cấu trúc dữ liệu, không chỉ bằng regex trên một chuỗi log hoàn chỉnh.

### 4.1. HTTP headers

Mặc định không ghi giá trị của các header nhạy cảm:

- `Authorization` và proxy authentication headers.
- `Cookie` và `Set-Cookie`.
- API key hoặc custom credential headers.
- CSRF token nếu có thể liên kết với phiên.
- Header chứa PII hoặc dữ liệu tùy ý do client gửi.

Nếu cần phân tích header, ghi tên header đã allowlist, có/không có giá trị, hoặc category đã phân loại. Ví dụ ghi `authorization_present=true` thay vì ghi bearer token. Nếu cần biết scheme, ghi `Bearer` hoặc `Basic` mà không lưu credential phía sau.

### 4.2. URL, path và query

Không ghi URL đầy đủ mặc định. Dùng route template, method và status:

```text
route_id=account.password_reset
method=POST
status=204
```

Nếu cần query metadata, ghi tên parameter đã allowlist và số lượng, không ghi value. Với parameter nhạy cảm, có thể ghi `reset_token_present=true` hoặc `query_redacted=true`. Tránh ghi fragment hoặc URL do client gửi vào dashboard mà không encode.

Path cũng có thể chứa dữ liệu nhạy cảm như email hoặc account number. Route template giúp giảm leakage và cardinality. Nếu cần điều tra resource cụ thể, dùng identifier nội bộ đã phân loại và access control riêng.

### 4.3. Request/response body

Mặc định không ghi raw body của request hoặc response. Với validation failure, ghi:

- Parser/schema ID và version.
- Error category và số lỗi.
- Field path đã lọc, nếu field name không nhạy cảm.
- Body byte count và size bucket.
- Route ID, release và request ID nội bộ.

Không ghi field value, password, token, payment data, health data, user-generated HTML hoặc file content. Với response, không serialize toàn bộ object domain vì nó có thể chứa field nội bộ chưa được phép trả cho client.

### 4.4. File upload và content inspection

File metadata có thể nhạy cảm. Filename có thể chứa tên người dùng hoặc đường dẫn; EXIF có thể chứa GPS/device metadata; document có thể chứa author, revision history hoặc embedded content. Log file category, byte count, scanner result code và quarantine ID thay vì filename/path/raw file.

Nếu cần giữ file làm evidence, lưu trong kho cách ly riêng, không public, có checksum, access audit, encryption và retention. Không đính kèm file trực tiếp vào log event hoặc ticket chung.

## 5. Xử lý parser error và exception mà không echo input

Parser exception thường tiện cho debug nhưng có thể bao gồm fragment input, filename, schema path hoặc internal path. Không chuyển `error.message` nguyên văn sang client hoặc log có phạm vi truy cập rộng.

### 5.1. Map exception sang error code ổn định

```ts
type ParseFailureCode =
  | 'MALFORMED_JSON'
  | 'DUPLICATE_KEY'
  | 'BODY_TOO_LARGE'
  | 'UNSUPPORTED_ENCODING'
  | 'SCHEMA_MISMATCH';

function toSafeParseEvent(error: unknown) {
  const code = classifyParserError(error) as ParseFailureCode;
  return {
    event_name: 'input.parser.rejected',
    error_code: code,
    parser: 'json'
  };
}
```

`classifyParserError` cần map các loại lỗi đã biết sang enum, còn lỗi không nhận diện thành category chung. Không đưa exception object vào event bằng cách spread hoặc serialize tự động.

### 5.2. Stack trace ở nơi có kiểm soát

Stack trace có thể cần cho lỗi nội bộ bất ngờ. Ghi nó vào error monitoring có quyền hạn phù hợp, không trả cho client. Trước khi gửi, kiểm tra exception context để không kèm request body, environment variables, SQL parameters hoặc object dump. Tắt hoặc giới hạn local variable capture nếu APM/error tracker có tính năng này.

Đặt sampling cho lỗi lặp lại để tránh một input độc hại tạo hàng triệu bản sao stack trace. Giữ counter tổng để không mất tín hiệu tần suất.

### 5.3. Không log object runtime nguyên vẹn

Không dùng `JSON.stringify(req)`, `logger.error({ request: req })` hoặc serialize toàn bộ domain entity. Object có thể chứa circular references, credential, internal state, ORM metadata và nested user input. Tạo một event DTO mới với field allowlist.

## 6. Correlation ID, trace context và baggage

Request ID và trace context giúp nối event qua nhiều service, nhưng chúng cũng có thể bị caller kiểm soát hoặc mang dữ liệu không cần thiết.

### 6.1. Tạo ID nội bộ tại trust boundary

Ingress nên tạo request ID ngẫu nhiên, format và độ dài cố định. Nếu client gửi `X-Request-ID`, giữ nó trong field external riêng sau validation nếu thực sự cần, không cho ghi đè ID nội bộ. Không dùng email, user ID, IP hoặc timestamp chi tiết làm correlation ID.

Propagate ID qua proxy/service bằng request context có kiểu. Không đọc raw header ở mọi tầng và không nối ID vào message tự do. ID dùng để tìm event, không phải credential hoặc bằng chứng authorization.

### 6.2. Trace context

Dùng thư viện OpenTelemetry/W3C propagator được duy trì để parse `traceparent` và `tracestate`. Một trace ID hợp lệ về cú pháp không chứng minh caller đáng tin; trust boundary có thể tiếp tục hoặc bắt đầu trace mới theo policy.

`baggage` có thể truyền key/value qua nhiều service. Không đưa token, email, account number hoặc dữ liệu cá nhân vào baggage. Allowlist key cần thiết, giới hạn tổng byte/member và không log toàn bộ baggage mặc định.

### 6.3. Tránh high-cardinality metrics

Không dùng request ID, trace ID, user ID, email, raw URL hoặc IP làm metric label. Metrics cần tập giá trị giới hạn như route ID, parser type, error code, status class và service. Chi tiết cần điều tra thuộc event/log có access control, không phải label của time-series metric.

## 7. Monitoring: đo tín hiệu thay vì lưu payload

Monitoring tốt dùng counter, histogram và category để quan sát hành vi mà không cần sao chép input.

| Metric | Dữ liệu đo | Label an toàn gợi ý |
|---|---|---|
| `parser_rejections_total` | Số request bị parser từ chối | Service, parser, error code, route ID |
| `validation_failures_total` | Số schema/domain validation failure | Schema version, rule category, route ID |
| `http_responses_total` | Số response theo status | Service, method, route ID, status |
| `request_body_bytes` | Phân bố kích thước body | Route ID, content type category |
| `parse_duration_seconds` | Thời gian parse/validate | Parser, route, outcome |
| `sanitizer_filtered_total` | Số lần sanitizer loại content | Policy ID/version, category |
| `csp_violations_total` | CSP violation theo directive/disposition | Policy ID, directive, enforce/report-only |
| `redaction_failures_total` | Số lần redaction/serialization lỗi | Service, logger, error category |
| `telemetry_dropped_total` | Event bị drop do quota/transport | Destination, reason category |

Không gắn raw field value vào metric. Với số lượng lỗi validation, có thể đo tổng lỗi và nhóm lỗi, không lưu từng giá trị đã bị từ chối.

### 7.1. Theo dõi tỷ lệ và baseline

Số event tuyệt đối thường tăng cùng traffic. Theo dõi tỷ lệ trên tổng request, phân vị latency, size bucket, release ID và source category. Alert khi có thay đổi bất thường so với baseline, không alert cho mọi input sai đơn lẻ.

Ví dụ, parser rejection tăng sau deploy có thể do schema mới không tương thích client cũ; tăng đồng thời nhiều loại malformed header từ nhiều nguồn có thể là probing. `redaction_failures_total` tăng cần ưu tiên vì hệ thống có thể không đảm bảo policy dữ liệu.

### 7.2. Sampling có kiểm soát

Sampling giúp giảm chi phí trace/log, nhưng không nên làm mất toàn bộ security event. Có thể sample trace thành công ở tỷ lệ thấp hơn, đồng thời giữ counter tổng và luôn ghi một event metadata nhỏ cho loại lỗi quan trọng. Không sample dựa trên raw input hoặc secret.

Với incident đang điều tra, có thể tăng sampling tạm thời theo service/route đã xác định, có owner, thời hạn và giới hạn dung lượng. Không bật capture toàn bộ request body như biện pháp mặc định.

## 8. CSP report và security event là input không tin cậy

CSP report, WAF event callback và browser telemetry có thể đến từ client hoặc bên ngoài. Nội dung report cần được parse, validate, giới hạn và redact như một request public.

Các field như `document-uri`, `blocked-uri`, `source-file`, `referrer` có thể chứa path/query. Không fetch URL trong report; không render trực tiếp report trong HTML dashboard; không dùng report để chứng minh browser thật đã gửi.

Ghi các thuộc tính đã lọc:

```json
{
  "event_name": "browser.csp.violation",
  "policy_id": "web-app-csp-v4",
  "directive": "script-src",
  "disposition": "enforce",
  "blocked_resource_category": "external-script",
  "route_id": "account.settings",
  "release": "2026.12.12.2"
}
```

Không ghi raw `blocked-uri` hoặc toàn bộ report. Dùng category để phân tích, và chỉ giữ thêm metadata đã redacted nếu có mục đích điều tra được phê duyệt.

## 9. Bảo vệ collector, storage và dashboard

Redaction tốt ở ứng dụng vẫn cần kiểm soát nơi telemetry được nhận và lưu.

### 9.1. Transport và collector

- Xác thực service gửi telemetry bằng identity/mTLS hoặc cơ chế phù hợp.
- Mã hóa transport và xác thực destination.
- Chỉ cho phép schema/event name đã đăng ký; từ chối field lạ hoặc quá lớn theo policy.
- Giới hạn event size, batch size, queue depth và retry.
- Tách tenant/service stream nếu quyền truy cập khác nhau.
- Không cho client công khai ghi trực tiếp vào index nội bộ.
- Có dead-letter policy không lưu payload nhạy cảm vô thời hạn.

Collector nên validate schema và kiểm tra redaction như defense-in-depth. Nếu phát hiện field cấm, có thể drop event hoặc chuyển vào quarantine đã kiểm soát; không copy raw event sang nhiều log để báo lỗi.

### 9.2. Storage, retention và backup

Đặt retention theo mục đích và mức nhạy cảm, không giữ tất cả log vô thời hạn. Áp dụng encryption at rest, access control, audit truy cập và quản lý backup/replica. Xóa hoặc expire dữ liệu theo cùng policy ở index chính, cold storage, export và backup khi khả thi.

Log có thể chứa dữ liệu nhạy cảm dù đã redact một số field. Xem telemetry như data store có phân loại, không phải file tạm vô hại.

### 9.3. Dashboard và export

Dashboard thường render nội dung do user hoặc browser report gửi. Render field như text đã encode HTML; không đưa report vào `innerHTML` hoặc template raw. Khi export CSV, neutralize cell có thể bị spreadsheet diễn giải thành formula. Khi hiển thị terminal, xử lý control characters. Khi tạo link từ URL trong event, parse và áp dụng allowlist scheme/host trước.

Không cho mọi developer đọc mọi index. Dùng role theo service/environment, quyền riêng cho security evidence và audit query/export. Export cần ghi actor, phạm vi, lý do và thời điểm.

## 10. Redaction policy và kiểm soát drift

Redaction nên là policy có version và owner. Danh sách field cấm cần được cập nhật khi API thêm field hoặc authentication flow thay đổi.

### 10.1. Field classification và policy version

Ví dụ policy:

```yaml
policyId: application-telemetry-v3
default: allowlisted-fields-only
redact:
  headers:
    - authorization
    - cookie
    - set-cookie
  bodyFields:
    - password
    - accessToken
    - refreshToken
    - paymentCard
limits:
  eventBytes: 16384
  stringBytes: 512
  nestedDepth: 5
ownership:
  owner: platform-security
review:
  nextReview: "YYYY-MM-DD"
```

Đây là manifest minh họa; adapter phải thực thi schema và field path đúng theo từng event type. `default: allowlisted-fields-only` có nghĩa field không nằm trong schema log không được tự động serialize. Không dùng một regex duy nhất để tìm secret trong mọi loại payload.

### 10.2. Redaction ở source và collector

Source phải loại field nhạy cảm trước khi ghi hoặc gửi. Collector có thể áp dụng quy tắc bổ sung cho schema cũ, event từ service chưa nâng cấp hoặc field bị phát hiện ngoài dự kiến. Hai lớp cần dùng cùng policy version hoặc có mapping tương thích để tránh kết quả khác nhau.

Nếu redaction lỗi, không fallback sang ghi raw event. Tùy loại telemetry, drop event, ghi một metadata event an toàn hoặc đưa event vào quarantine không chứa payload. Đếm `redaction_failures_total` để phát hiện sự cố của chính lớp bảo vệ.

### 10.3. Kiểm tra drift

Định kỳ so sánh:

- Event schema trong code với schema registry.
- Redaction policy version với version đã phê duyệt.
- Runtime service/release với inventory.
- Destination thực tế với allowlist collector.
- Dashboard/export permission với role policy.
- Retention thực tế với thời hạn đã phê duyệt.

Field mới không được tự động xuất hiện trong log chỉ vì object request được mở rộng. Schema log cần được review độc lập với API response schema.

## 11. Khi cần giữ evidence chi tiết

Có trường hợp cần lưu payload hoặc artifact để điều tra fraud, malware hoặc incident. Đây là luồng evidence đặc biệt, không phải logging thường ngày.

Trước khi thu thập:

1. Xác định mục đích, phạm vi, dữ liệu cần giữ và cơ sở phê duyệt.
2. Ưu tiên sample tối thiểu hoặc fixture tái tạo thay vì raw user data.
3. Lưu vào kho cách ly riêng, mã hóa và có quyền truy cập theo case.
4. Ghi checksum, source, thời điểm nhận và chain-of-custody metadata.
5. Không render/execute file hoặc HTML; phân tích trong sandbox phù hợp.
6. Đặt retention, legal hold và điều kiện xóa rõ ràng.
7. Audit mọi lần truy cập, export hoặc chuyển giao.

Không gửi raw payload qua ticket, chat, email hoặc dashboard chung. Nếu cần chia sẻ, tạo bản đã redact hoặc reference tới evidence store có access control.

## 12. Kiểm thử luồng log và monitoring

Kiểm thử phải chứng minh dữ liệu nhạy cảm không xuất hiện ở bất kỳ điểm nào của pipeline, không chỉ trong message đầu tiên của logger.

### 12.1. Redaction test fixtures

Tạo fixture tổng hợp chứa marker riêng cho:

- `Authorization: Bearer TEST_SECRET_MARKER`.
- Cookie/session marker.
- Password và refresh token giả.
- Email/phone giả và query token giả.
- HTML/XSS marker và CR/LF.
- Filename/path chứa thông tin giả.
- Nested object có key nhạy cảm.

Chạy fixture qua parser, validation failure, exception handler, logger, queue, collector, storage và export. Quét output để xác minh marker nhạy cảm không xuất hiện ở destination không được phép. Không dùng credential thật trong test.

### 12.2. Test matrix

| Test | Kết quả mong đợi |
|---|---|
| Request hợp lệ | Event chỉ có allowlisted metadata |
| JSON/schema parser reject | Có error code/category; không có raw body hoặc fragment |
| Authentication failure | Không log token/cookie; chỉ ghi scheme/presence nếu cần |
| URL chứa query secret | Log dùng route ID; query value không xuất hiện |
| CR/LF trong input | Không tạo log record giả hoặc dòng mới ngoài dự kiến |
| Nested secret field | Redaction/allowlist ngăn field đi vào event |
| Exception chứa raw value | Mapper không serialize exception message tùy tiện |
| CSP report có URL/query | Report endpoint giới hạn và lưu category đã redact |
| High-cardinality input | Metric không tạo label theo request ID/raw path/user ID |
| Collector nhận field không schema | Event bị reject/drop/quarantine theo policy |
| Redaction component lỗi | Không fallback sang raw event; có safe failure metric |
| Dashboard/export | HTML/CSV/terminal render an toàn |
| Retention expiry | Event và replica hết hạn theo policy |
| Access/export audit | Truy cập telemetry nhạy cảm được ghi nhận |

### 12.3. Kiểm tra end-to-end sau deploy

Gửi request test với marker giả qua môi trường staging, sau đó kiểm tra từng destination: application log, proxy log, APM, trace backend, SIEM, error tracker, dashboard, queue retry và export. Đảm bảo marker chỉ xuất hiện ở test harness được kiểm soát và không xuất hiện trong index dùng chung.

Kiểm thử lại sau khi thêm middleware, đổi logger, nâng parser, đổi APM agent, thay collector hoặc thêm vendor mới. Một thay đổi không liên quan logging vẫn có thể làm object request được serialize rộng hơn.

## 13. Alerting và incident response cho leakage

Các tín hiệu cần cảnh báo gồm:

- Secret marker hoặc field bị cấm xuất hiện trong telemetry scan.
- Redaction failure hoặc collector schema rejection tăng đột biến.
- Event size, queue depth hoặc dropped telemetry vượt ngưỡng.
- Service gửi event tới destination chưa được phê duyệt.
- Access/export bất thường trên index security evidence.
- Metric cardinality tăng do label mới chứa ID hoặc path.
- Dashboard có stored XSS hoặc CSV formula risk được phát hiện.

Khi phát hiện leakage:

1. Xác định field, service, release, destination và khoảng thời gian bị ảnh hưởng.
2. Ngăn phát sinh thêm: tắt field capture hoặc destination lỗi theo change/incident process.
3. Nếu có credential, revoke/rotate; không chỉ xóa log.
4. Hạn chế quyền truy cập index/export và bảo toàn audit metadata cần thiết.
5. Xác định bản sao trong queue, backup, cold storage, vendor và dashboard.
6. Redact/delete theo retention, privacy và legal process đã được phê duyệt.
7. Thông báo các owner liên quan và đánh giá nghĩa vụ xử lý disclosure.
8. Sửa schema/policy, thêm regression test và xác minh sau deploy.

Không xóa toàn bộ log một cách tùy tiện nếu chúng là evidence cần giữ; phối hợp security/privacy/legal owner để cân bằng bảo toàn bằng chứng và giảm exposure.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Log toàn bộ request/response | Lộ secret, PII và user content | Event DTO allowlist và data minimization |
| Redact sau khi đã ghi | Secret đã xuất hiện ở local log/queue/forwarder | Redact tại source trước serialization |
| Chỉ redact theo tên `password` | Bỏ sót token/credential dưới tên khác | Schema classification, allowlist và secret scanning |
| Ghi raw exception | Echo input, SQL hoặc filesystem path | Map sang error code; stack trace ở sink hạn chế |
| Nối input vào text log | Log forging qua CR/LF/delimiter | Structured logging và field riêng |
| Coi JSON serializer là redaction | Secret vẫn được serialize nguyên vẹn | Loại field trước khi serialize |
| Dùng raw URL làm metric label | Lộ query và cardinality cao | Route template và category |
| Đưa PII vào trace baggage | Dữ liệu lan qua nhiều service/vendor | Allowlist baggage và size limits |
| CSP report render trực tiếp trong dashboard | Stored XSS trong hệ thống vận hành | Validate, redact và render text theo context |
| Quên queue/dead-letter/backup | Dữ liệu tồn tại ngoài index chính | Inventory toàn bộ replica và retention |
| Bật body capture toàn cục để debug | Tạo kho dữ liệu nhạy cảm mới | Sampling metadata; evidence store riêng khi được duyệt |
| Không audit export | Không biết ai đã tải telemetry | RBAC, export audit và access review |

## 15. Checklist triển khai

### Tại nguồn phát sinh event

- [ ] Xác định mục đích và phân loại từng field.
- [ ] Dùng event DTO allowlist, không serialize request/response/entity nguyên vẹn.
- [ ] Redact header, cookie, token, password, URL query và user content trước serialization.
- [ ] Dùng route ID, error code và category thay raw input.
- [ ] Tạo request ID nội bộ; giới hạn trace baggage và không dùng PII làm ID.
- [ ] Giới hạn event bytes, string length, nested depth và số lỗi.
- [ ] Structured logging; không nối raw input vào message.

### Trong pipeline và storage

- [ ] Transport telemetry được xác thực và mã hóa.
- [ ] Collector validate schema, field allowlist và size limits.
- [ ] Retry/dead-letter queue không giữ raw payload ngoài policy.
- [ ] Storage/backup có encryption, RBAC, retention và access audit.
- [ ] Vendor/destination được phê duyệt và có data processing scope rõ.
- [ ] Dashboard/CSV/terminal/export xử lý output theo context.
- [ ] Metric labels có cardinality thấp.

### Monitoring, audit và incident

- [ ] Có metrics cho parser rejection, validation, redaction failure và dropped telemetry.
- [ ] Alert dựa trên baseline, owner và runbook.
- [ ] CSP/WAF/browser reports được xem là untrusted input và redact trước lưu.
- [ ] Policy/schema có version, owner và drift detection.
- [ ] Có fixture test secret, PII, CR/LF, nested field và exception.
- [ ] Có end-to-end test qua mọi destination sau thay đổi logger/collector.
- [ ] Có quy trình revoke secret, tìm replica, redact/delete và audit khi leakage.
- [ ] Evidence chi tiết có kho riêng, approval, access log và expiry.

## 16. Kết luận

Luồng log và monitoring an toàn bắt đầu từ quyết định không thu thập dữ liệu không cần thiết. Hãy phân loại field, tạo event theo allowlist, redact trước serialization, dùng structured logging và đo bằng category/metric có cardinality thấp. Sau đó bảo vệ collector, storage, dashboard, export, queue và backup bằng schema validation, authentication, encryption, access control, audit và retention.

Khi cần điều tra sâu, dùng evidence workflow riêng thay vì bật raw request capture cho mọi người. Kiểm thử bằng marker giả xuyên suốt toàn pipeline và xử lý redaction failure như một vấn đề bảo mật. Telemetry chỉ giúp hệ thống an toàn hơn khi chính nó không trở thành nơi lưu trữ input nguy hiểm và secret ngoài kiểm soát.
