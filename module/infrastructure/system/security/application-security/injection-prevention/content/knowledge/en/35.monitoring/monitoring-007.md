# Repeated rejected input: Giám sát đầu vào bị từ chối lặp lại để phát hiện thăm dò injection

## 1. Repeated rejected input là gì?

Một ứng dụng nhận dữ liệu từ HTTP, WebSocket, GraphQL, gRPC, CLI, queue, webhook hoặc file import. Có những lần dữ liệu **không hợp lệ hoặc không được phép** nên bị từ chối ở một ranh giới kiểm soát:

- Request body không khớp JSON Schema.
- ID hoặc enum không thuộc tập giá trị được chấp nhận.
- Một filter chứa operator/field không nằm trong allowlist.
- Một URL không thuộc scheme/host được phép.
- Một tên file chứa path segment không được phép.
- Một truy vấn quá sâu hoặc quá tốn tài nguyên.
- Một rule của WAF/API gateway phát hiện biểu hiện bất thường.
- Người gọi vượt rate limit hoặc thiếu quyền với tài nguyên.

**Repeated rejected input** là tình huống **những sự kiện từ chối dữ liệu đầu vào xuất hiện nhiều lần theo một hoặc nhiều mẫu liên quan**, ví dụ cùng nguồn, cùng API operation, cùng loại sai lệch, hoặc cùng nhóm tenant trong một khoảng thời gian.

Điểm cần nhấn mạnh: **một lượt bị từ chối không chứng minh có tấn công**, và **một chuỗi bị từ chối cũng chưa đủ kết luận chắc chắn rằng nguồn đang khai thác injection**.

Một SDK cũ, client thiếu field sau nâng phiên bản, cấu hình đồng bộ sai hoặc một browser form gây gửi lại request cũng có thể tạo nhiều lỗi 400/422. Monitoring tốt phải phát hiện tín hiệu rủi ro **mà vẫn phân biệt nguyên nhân kỹ thuật và hành vi hợp lệ**.

Bài thuộc chương **Monitoring** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module là những lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây trọng tâm là **phát hiện hành vi và vận hành phòng vệ** khi ứng dụng đang từ chối dữ liệu; không dùng monitoring như giải pháp thay cho các API an toàn.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Định nghĩa một **rejection event** đủ rõ để tổng hợp mà không thu raw payload nhạy cảm.
2. Phân biệt **validation rejection**, **authorization denial**, **WAF block**, **rate limit** và **internal error**.
3. Chọn **identity/correlation keys** phù hợp qua IP, principal, API key, tenant, session và route.
4. Thiết kế **count, ratio, unique target, diversity, burst và trend** metrics trong các cửa sổ thời gian.
5. Dùng sliding windows, ngưỡng tối thiểu, deduplication và baselines để giảm false positives.
6. Biết hạn chế của thống kê trong memory so với Redis/stream processing/distributed workers.
7. Thiết kế structured logs, OpenTelemetry metrics/traces, dashboard và alert labels có cardinality hữu hạn.
8. Tránh log/metric injection, rò PII, secrets, query strings và raw attacker-controlled payloads.
9. Tách **phát hiện nghi vấn injection** khỏi **chứng minh lỗ hổng hoặc hành động chặn**.
10. Triển khai triage, phản ứng theo mức rủi ro và unit/integration tests cho hệ thống monitoring.

## 2. Tín hiệu bị từ chối có thể xuất hiện ở nhiều lớp

Một request có thể bị từ chối trước khi đến application handler, trong khi thực thi business logic, hoặc sau khi gọi hệ phụ thuộc.

| Lớp | Ví dụ từ chối | Có phải bằng chứng injection? | Cần theo dõi |
| --- | --- | --- | --- |
| CDN/WAF | Rule chặn mẫu biểu thức đáng ngờ | **Không tự chứng minh**; có thể false positive | Rule ID/phiên bản, action, confidence |
| Reverse proxy | Quá body limit, request malformed | Không nhất thiết | HTTP status, source class, route nếu biết |
| API gateway | Request schema/reputation policy | Có thể là client bug | API operation, rejection category |
| Authentication | Thiếu/sai credential | Thường là auth failure | Auth outcomes, account enumeration policy |
| Authorization | Action/resource bị cấm | Có thể là resource probing | Quyền/ngữ cảnh được phép ghi nhận |
| Input validation | Type/range/enum/length sai | Thường gặp ở client hợp lệ | Stable validation code, field ID |
| Query builder | Field/sort/operator không có trong allowlist | Có thể là thăm dò query structure | Rejection code, operation |
| URL/file policy | Scheme/host/path nằm ngoài policy | Có thể là khai thác SSRF/path traversal | Category, sink policy |
| Template/document policy | Bị từ chối vì template/markup không được phép | Có thể là probing | Rule/category; không log nội dung |
| Query budget | GraphQL depth/cost quá cao | Dấu hiệu resource abuse | Query cost bucket, operation ID |
| Rate limiter | Vượt quota | Chỉ cho thấy có nhiều requests | Quota scope, threshold type |
| Database driver | SQL syntax/internal error | **Thường là lỗi server**, không phải validation bình thường | Internal diagnostic, secure alert |

### 2.1. Đừng gộp toàn bộ HTTP 4xx thành “injection attempt”

HTTP `400`, `401`, `403`, `404`, `409`, `413`, `422`, `429` có những ý nghĩa khác nhau. Ví dụ:
- `401` lặp lại có thể do token hết hạn, clock skew hoặc brute-force login.
- `404` lặp lại có thể do crawler, đường dẫn cũ hoặc resource enumeration.
- `409` lặp lại có thể do optimistic concurrency conflict.
- `429` lặp lại có thể là retry storm từ một SDK.
- `422` lặp lại có thể do schema mismatch giữa client/server.
- `403` có thể phản ánh authorization policy, không nhất thiết input chứa cú pháp injection.

Nếu một dashboard cộng tất cả làm `injection_rejections_total`, cảnh báo sẽ sai và đội vận hành mất niềm tin vào tín hiệu.

### 2.2. Phân nhóm ba trạng thái khác nhau

**Rejected:** request bị policy từ chối trước khi thao tác ngoài ý định xảy ra.

**Detected/flagged:** hệ thống ghi dấu nghi vấn nhưng có thể vẫn cho xử lý, ví dụ WAF ở chế độ monitor-only.

**Failed:** hệ thống gặp lỗi ngoài ý định, ví dụ một SQL parser exception sau khi ứng dụng ghép raw user input.

Ba trạng thái có ý nghĩa bảo mật khác nhau. **Không được coi `500 DB syntax error` là “đã từ chối injection an toàn”**. Đó có thể là lỗi lập trình nghiêm trọng phải ưu tiên điều tra.

## 3. Threat model: lặp lại vì tấn công hay vì sự cố tích hợp?

Có nhiều nguồn hợp lệ tạo repeated rejections:

1. SDK cũ gửi enum value không còn được hỗ trợ.
2. Mobile app offline tự retry cùng request sai khi có kết nối.
3. Một scheduled job gửi sai timestamp mỗi phút.
4. Batch import nhiều bản ghi có cùng lỗi validation.
5. User điền lại form sai định dạng nhiều lần.
6. Một CDN hoặc network proxy gom nhiều người vào cùng public IP.
7. Ngày triển khai schema mới khiến toàn bộ clients cũ bị `422`.
8. Clock drift làm nhiều token bị coi hết hạn.
9. Một merchant/partner đổi cấu trúc webhook mà không báo trước.
10. Quota sai cấu hình khiến legitimate traffic bị `429`.

Ngược lại, repeated rejections cũng có thể tương ứng với:
- Thăm dò các giá trị nằm ngoài schema với nhiều biến thể.
- Thử thay đổi cấu trúc field/operator trên cùng endpoint.
- Lặp yêu cầu tới nhiều tài nguyên không thuộc quyền truy cập.
- Thăm dò những URL schemes hoặc file paths không được phép.
- Tập trung vào cùng sink nhạy cảm với tốc độ cao.
- Một nhóm nguồn phân tán thử nhiều inputs có đặc điểm tương tự.

**Monitoring cần kết hợp số lần, tần suất, độ đa dạng, vị trí bị từ chối và ngữ cảnh**, không nhảy từ “có vài lỗi” sang “đây là attacker”.

### 3.1. Phân biệt nguyên nhân trước khi gắn nhãn bảo mật

Một event `VALIDATION_FAILED` mới tăng 30 lần sau deployment có khả năng là regression hoặc contract mismatch. Nếu tăng cùng lúc trên hàng trăm principals, cùng client version và cùng field, giả thuyết tích hợp thường đáng kiểm tra trước.

Một source không xác thực, trong vài giây thử nhiều operation với nhiều policy violation khác nhau, có thể cần triage theo hướng abuse nhanh hơn. Nhưng ngay cả trường hợp ấy, hệ thống cần bằng chứng hỗ trợ và response tương xứng.

## 4. Những dấu hiệu đặc trưng của injection probing

Một ứng dụng phòng chống injection có thể đặt **reason codes** cho những lớp validation liên quan đến parser boundary.

| Sink/risk area | Rejection reason ví dụ | Điều cần hiểu |
| --- | --- | --- |
| SQL dynamic sort | `UNSUPPORTED_SORT_FIELD` | Field ngoài allowlist; không có nghĩa SQL injection đã xảy ra |
| NoSQL filter | `FILTER_OPERATOR_NOT_ALLOWED` | Client cố cung cấp operator/structure không hợp đồng |
| OS command options | `UNSUPPORTED_TOOL_OPTION` | Không cho raw options từ client |
| File path | `PATH_OUTSIDE_ALLOWED_ROOT` | Canonical path bị cấm; cần test filesystem race/symlink riêng |
| URL fetch | `URL_DESTINATION_DENIED` | Scheme/host/IP bị policy từ chối; còn phải chống redirects/DNS rebinding |
| LDAP search | `UNSUPPORTED_FILTER_FIELD` | Không cho client tự chọn arbitrary filter structure |
| XPath | `UNSUPPORTED_XPATH_SELECTOR` | Không cho arbitrary selectors/expressions |
| XML parser | `DTD_NOT_ALLOWED` | Chặn DTD/entity feature theo policy; resource limits vẫn cần |
| Template engine | `UNSUPPORTED_TEMPLATE_FEATURE` | Không cho untrusted templates dùng feature đặc quyền |
| HTML rich text | `MARKUP_POLICY_REJECTED` | HTML sanitizer/markup allowlist; không thay output encoding |
| GraphQL | `QUERY_COMPLEXITY_EXCEEDED` | Giới hạn availability, không trực tiếp chứng minh injection |
| Prompt/tool workflow | `UNTRUSTED_TOOL_INSTRUCTION_BLOCKED` | Policy boundary đã chặn một nội dung/thao tác, không suy chắc ý định |

Bảng dùng **tên minh họa**. Từng tổ chức cần phân biệt `validation reason` thật, WAF signature/category và domain authorization, không tạo một code mới cho mỗi payload string.

### 4.1. Không suy “blocked = safe”

Một ứng dụng chặn input có dấu nháy đơn vẫn có thể có SQL injection ở một tham số khác. Ngược lại, một request hợp lệ chứa dấu nháy đơn có thể được xử lý an toàn bằng prepared statements.

**Tín hiệu repeated rejected input không chứng minh parser boundary đã an toàn**. Kiểm chứng phải dựa vào:
- Prepared/parameterized queries.
- Typed NoSQL builders.
- Fixed command + argv array.
- XPath variable binding.
- Template variable binding.
- Output encoding đúng context.
- Authorization và least privilege.
- Security tests và code review.

### 4.2. Lỗi 5xx mới xuất hiện khi probing có thể nguy hiểm hơn lỗi 4xx

Nếu request chứa data bất thường làm phát sinh một chuỗi `SQL_SYNTAX_ERROR` nội bộ hoặc `TEMPLATE_RENDER_FAILURE` không mong đợi, hệ thống có thể đã để dữ liệu đi vào parser không đúng cách.

Nên tạo **tín hiệu riêng** cho “unexpected parser/execution failure correlated with rejected inputs”, thay vì cộng nó vào successful rejection. Việc phân loại cần giới hạn thông tin trong logging nội bộ, không tiết lộ chi tiết parser cho client.

## 5. Định nghĩa sự kiện từ chối trước khi làm dashboard

Một hệ thống monitoring không thể có chất lượng tốt nếu event name và reason mỗi endpoint một kiểu.

Một event chuẩn hóa nên trả lời:
- **Khi nào**?
- **Ranh giới nào** đã từ chối?
- **Loại rule/policy nào**?
- **Operation nào**?
- **Nguồn nào**, theo một hoặc nhiều scope được phép ghi?
- **Hành động thực tế là gì**: block/challenge/monitor?
- **Tần suất và tương quan** với các events khác?
- **Có liên quan sự cố hạ tầng/deploy** không?

### 5.1. Event schema minh họa

```json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "event_name": "input_rejected",
  "schema_version": 1,
  "request_id": "req_example_42",
  "service": "orders-api",
  "environment": "production",
  "operation": "orders.search",
  "boundary": "application_validation",
  "reason": "UNSUPPORTED_SORT_FIELD",
  "decision": "rejected",
  "http_status": 400,
  "source_class": "authenticated_client",
  "principal_ref": "pseudonym_73a",
  "tenant_ref": "pseudonym_2bf",
  "client_version": "sdk-3.4",
  "rule_version": "sort-policy-v2",
  "input_size_bucket": "0-1kb",
  "latency_bucket": "0-100ms"
}
```

**Giá trị trong JSON là dữ liệu minh họa.** Những thuộc tính ID và timestamps phải được tạo/kiểm soát ở runtime; `principal_ref`/`tenant_ref` nên tuân policy ẩn danh/pseudonymization. Event không chứa raw input `sortBy`, token, password, request body hoặc toàn bộ query string.

### 5.2. Event phải có một primary rejection reason

Một request có thể vi phạm nhiều validation rules. Nếu ghi một event cho từng field, một request chứa mười fields sai có thể bị đếm thành mười “attempts”.

Đề xuất:
- **Một event `input_rejected` chính cho một logical request**.
- `reason` là primary reason theo chính sách chọn ổn định.
- `reason_count` có thể lưu số rules vi phạm nếu cần.
- Một tập `secondary_reason` có giới hạn, không đưa vào metric labels tùy ý.
- Security event riêng như `waf_rule_match` vẫn có thể tồn tại, nhưng khi đo **requests bị từ chối** phải deduplicate theo request ID/trace context.

Nếu cần thống kê số trường sai, tạo metric riêng `validation_rules_rejected_total`, không nhầm với `rejected_requests_total`.

### 5.3. Phân biệt `reason` và `action`

Một WAF ở chế độ `monitor` phát hiện dấu hiệu bất thường nhưng **không block**. Khi đó event thuộc loại **detected**, không phải **rejected**.

Một rate limiter có thể trả `429` dù input hoàn toàn hợp lệ. Nó phản ánh **quota denial**, không nhất thiết input validation rejection.

## 6. Correlation: tránh đếm trùng qua WAF, gateway, API và database

Một request có thể trải qua:

```mermaid
flowchart LR
    A["Client"] --> B["CDN/WAF"]
    B --> C["Gateway"]
    C --> D["Application"]
    D --> E["Database"]
    B --> F["Security events"]
    C --> F
    D --> F
    E --> F
    F --> G["Correlator by request_id"]
    G --> H["Canonical rejected-request event"]
    G --> I["Stage-specific diagnostics"]
```

Nếu WAF báo một rule match, gateway ghi `403` và application ghi `VALIDATION_FAILED`, việc cộng ba log lines thành “ba lần thử” có thể sai.

**Nên tách hai câu hỏi:**
1. Có bao nhiêu **logical requests** thực sự bị từ chối?
2. Có bao nhiêu **rule matches/diagnostic signals** trên các request ấy?

### 6.1. Request ID phải đi từ trusted ingress

Khi request ID do client cung cấp, nó có thể bị giả mạo, trùng lặp hoặc chứa ký tự gây log injection. Một trusted edge có thể:
- Tạo opaque request ID mới.
- Hoặc xác minh incoming correlation headers theo contract/trusted-proxy chain.
- Truyền ID có kiểm soát qua services.
- Giới hạn độ dài/charset.
- Không đưa ID vào metrics labels.

Nếu WAF chặn trước gateway và chưa có cùng ID, cần correlation bằng **trusted edge event ID**, không dựa vào raw attacker-provided `X-Request-ID`.

### 6.2. Trường hợp retries

Hai HTTP requests gửi lại cùng body có thể là hai physical attempts nhưng một logical business operation. Cần quyết định:
- **Security attempt metric:** đếm số request thực sự tới boundary.
- **Business operation metric:** đếm theo idempotency key/operation ID nếu được trust và áp đúng.
- **Transport retry metric:** biết requests nào là retries.

Không sử dụng idempotency key từ client như identity tin cậy cho security aggregation khi nó có thể được tự chọn hoặc tái sử dụng tùy ý.

## 7. Identifiers: chọn scope theo quyết định cần đưa ra

Nguồn phổ biến để tổng hợp:
- Authenticated principal ID.
- API key hoặc service account ID (không log secret).
- Tenant ID.
- Session/device identifier có độ tin cậy được định nghĩa.
- Source network address.
- Trusted client application/version.
- API operation/route template.
- Rule/rejection reason.
- ASN/geographic group nếu có cơ sở hợp lệ và policy quyền riêng tư.

**Không có một khóa duy nhất chính xác trong mọi tình huống.**

### 7.1. IP address không đồng nghĩa một người dùng

Một public IP có thể đại diện:
- NAT của doanh nghiệp.
- Mobile carrier.
- Trường học.
- Wi-Fi công cộng.
- Reverse proxy hoặc VPN exit node.

Chặn toàn bộ IP vì nhiều rejection có thể làm ảnh hưởng nhiều người vô can. Ngược lại, một attacker có thể phân tán traffic qua nhiều IPs.

Cách tiếp cận tốt:
- Với authenticated traffic, ưu tiên principal/API key/tenant scopes theo policy.
- Với anonymous traffic, kết hợp network identifiers với path/rate/risk; tăng thận trọng khi block.
- Phân biệt IPv4/IPv6 và chính sách aggregation.
- Không dùng network address làm dữ liệu duy nhất chứng minh danh tính/ý định.

### 7.2. `X-Forwarded-For` và trusted proxy chain

Một client có thể gửi header `X-Forwarded-For` giả nếu backend tin header ngoài trusted proxy policy.

Chỉ sử dụng địa chỉ mà:
1. Proxy/edge đáng tin đã xác định từ connection và topology.
2. Application server cấu hình đúng trusted proxy hops/CIDRs.
3. Untrusted incoming proxy headers được loại bỏ hoặc xử lý theo policy.

**Không dùng `req.headers["x-forwarded-for"]` nguyên bản làm authoritative source IP**. Nếu sai, attacker có thể gây chặn nhầm một người khác hoặc phá số liệu monitoring.

### 7.3. IPv6 privacy addresses

Một thiết bị có thể dùng nhiều IPv6 source addresses theo cơ chế privacy. Nếu chỉ count exact IP, các attempts từ cùng thiết bị có thể bị phân tán. Nếu gom prefix quá rộng, có thể chặn nhầm nhiều users.

Quyết định prefix aggregation phải theo use case/network evidence và privacy policy; không mặc định mọi `/64` là một user.

### 7.4. Identity pseudonymization

Một log có `principal_id` vẫn có thể là personal data. Một số hệ thống dùng **HMAC với secret key** để tạo pseudonymous stable references cho security analysis trong một retention window.

Về nguyên tắc:
- Không dùng plain unsalted hash khi IDs có tập giá trị nhỏ hoặc dễ đoán.
- Bảo vệ HMAC key trong secret manager.
- Có quy trình rotation và TTL.
- Không nhầm pseudonymization với anonymization tuyệt đối.
- Khi cần điều tra một account cụ thể, truy xuất theo quyền audit, không mở toàn bộ mappings cho mọi người.

## 8. Event taxonomy: mã nội bộ ổn định và hữu hạn

Một nhóm reason codes có thể gồm:

```text
INVALID_JSON
INVALID_TYPE
INVALID_ENUM
INVALID_LENGTH
INVALID_IDENTIFIER
UNSUPPORTED_FILTER_FIELD
UNSUPPORTED_FILTER_OPERATOR
UNSUPPORTED_SORT_FIELD
DISALLOWED_URL_SCHEME
DISALLOWED_URL_DESTINATION
PATH_POLICY_DENIED
UNSUPPORTED_TEMPLATE_FEATURE
GRAPHQL_QUERY_COST_EXCEEDED
AUTHENTICATION_FAILURE
AUTHORIZATION_DENIED
RATE_LIMIT_EXCEEDED
WAF_POLICY_MATCH
UNEXPECTED_PARSER_FAILURE
```

**Đây không phải catalog bắt buộc.** Mục tiêu là reason được chọn từ **server-owned constants** với semantics đủ lâu bền.

### 8.1. Không dùng raw exception message làm rejection reason

Sai:

```javascript
// KHÔNG NÊN: metrics label chứa dynamic raw user/error text.
rejectionsCounter.add(1, {
  reason: err.message,
  input: req.query.filter,
});
```

Vấn đề:
- Rò PII/secrets.
- Metric cardinality không giới hạn.
- Nhãn chứa cú pháp do attacker điều khiển.
- Lỗi logic khi thông điệp thay đổi theo i18n/framework version.
- Observability backend có thể quá tải.

Đúng về nguyên tắc:

```javascript
rejectionsCounter.add(1, {
  boundary: "validation",
  reason: "UNSUPPORTED_FILTER_FIELD",
  operation: "orders.search",
});
```

Tất cả nhãn trên phải được phát sinh từ **tập giá trị cố định** đã duyệt. Nếu operation từ route path có ID cụ thể, dùng **route template** như `/orders/:id`, không dùng `/orders/12345`.

### 8.2. Không ghi payload để “học mẫu” vô hạn

Raw payload có thể chứa:
- Credentials/access tokens.
- Email, phone, địa chỉ, nội dung tài liệu.
- Health/financial data.
- Raw SQL/query strings hoặc prompt chứa bí mật.
- Control characters gây log forging.
- Nội dung rất lớn gây tốn log storage.

Chỉ cần metadata đủ cho quyết định: `reason`, `boundary`, `operation`, size bucket, confidence/rule ID, result status và có thể có **fingerprint được tạo an toàn** nếu thật sự cần.

Một fingerprint không nên là plain hash của raw password/token/low-entropy values; dùng HMAC có chính sách retention/access riêng và xem xét rủi ro correlation.

## 9. Metrics, logs và traces: ba lớp bổ sung

| Loại dữ liệu | Trả lời câu hỏi | Thuộc tính phù hợp | Tránh |
| --- | --- | --- | --- |
| **Counter metrics** | Bao nhiêu lần bị từ chối? | Service, env, operation, reason, decision | IP/user ID/payload/error message làm labels |
| **Histogram metrics** | Input sizes hoặc latency phân bố thế nào? | Size/duration buckets, operation | Full request body, dynamic bucket labels |
| **Structured logs** | Request nào bị từ chối, vì policy nào? | Event ID, trusted source reference, request ID | Secrets, raw body, unbounded fields |
| **Traces** | Rejection xuất hiện tại service nào? | Span status, safe attributes, correlation | Raw query/URL/token như span attributes |
| **Security event stream** | Các nguồn nào có nhiều patterns liên quan? | Pseudonymous IDs, stable reasons, timestamps | Không giới hạn retention/privacy access |

### 9.1. Tại sao high-cardinality metrics nguy hiểm?

Nếu mỗi request có một label `request_id` hoặc `ip_address`, hệ thống metrics có thể tạo hàng triệu series. Điều này làm tăng RAM/CPU, chi phí, độ trễ và khả năng mất tín hiệu khi cần quan sát.

**Quy tắc:**
- Metrics aggregate trên nhãn hữu hạn.
- Per-principal/IP investigation qua **logs/stream processor** có retention và truy cập phù hợp.
- Không đưa raw `user_agent` hoặc `request_path` vào metric labels nếu giá trị không bounded.
- Nếu buộc lưu source identity trong một feature store, giới hạn cardinality/TTL và đảm bảo cách quản lý riêng với time-series metrics.

### 9.2. Logs cần sampling có kiểm soát

Nếu một nguồn gửi 100.000 requests bị từ chối, ghi đầy đủ mọi diagnostic lớn có thể biến hệ thống logging thành mục tiêu DoS.

Có thể:
- Giữ counter cho toàn bộ events khi khả thi.
- Sample detailed events với tỷ lệ rõ.
- Giữ đủ sự kiện đầu/cuối/boundary khi cần điều tra.
- Gộp repeated identical reasons trong thời gian ngắn.
- Tạo một summarized incident event khi ngưỡng đạt.
- Ghi rõ sampling rate để không suy count sai từ logs.

**Không cắt logs tùy tiện rồi dùng số log lines làm chính xác số requests.** Counters hoặc stream aggregates phải là nguồn phù hợp cho volume.

## 10. Những chỉ số hữu ích hơn “số lần 400”

Một số chỉ số:

| Metric | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| `rejected_requests_total` | Counter số requests bị từ chối | Volume theo operation/reason |
| `attempted_requests_total` | Tổng attempts đã quan sát | Denominator cho rejection ratio |
| `rejection_ratio` | Rejected / attempted trong window | Tỷ lệ lỗi khi đủ mẫu |
| `unique_reasons` | Số lý do khác nhau trong group/window | Diversity của hành vi |
| `unique_operations` | Số operations khác nhau bị chạm | Scope của probing hoặc client bug |
| `reject_burst_peak` | Số rejections trong short window | Burst bất thường |
| `rejections_per_principal` | Rejections/group/rolling window | Alert có ngữ cảnh identity |
| `waf_policy_matches_total` | WAF matches, không đồng nghĩa blocks | Correlation với ứng dụng |
| `unexpected_parser_errors_total` | Unexpected internal parser failures | Cảnh báo root cause có thể nghiêm trọng |
| `rate_limit_denials_total` | Requests vượt quota | Theo dõi bảo vệ availability |

### 10.1. Tỷ lệ phải có denominator rõ

Nếu một nguồn gửi 10 requests và cả 10 bị reject, ratio = 100%. Một nguồn khác gửi 100.000 requests và 1.000 bị reject, ratio = 1%.

Nguồn thứ nhất có ratio cao nhưng sample nhỏ; nguồn thứ hai có absolute rejected count lớn.

**Nên kết hợp minimum sample count và absolute count/ratio**, ví dụ:
- Không alert ratio trước khi có ít nhất 20 requests trong 5 phút.
- Cảnh báo soft nếu có >= 30 rejected requests và tỷ lệ >= 70%.
- Điều tra riêng nếu rejected volume đột biến dù ratio thấp.

Các con số là **minh họa**, không phải ngưỡng chuẩn có thể áp cho mọi hệ thống. Phải hiệu chỉnh theo traffic baseline, business criticality và false-positive tolerance.

### 10.2. Tính tỷ lệ từ cùng scope và window

Không chia rejected count của `orders.search` cho toàn bộ traffic của service nếu muốn ratio của operation ấy. Không dùng denominator 24 giờ cho numerator 5 phút.

`rejection_ratio = rejected(window, scope) / attempted(window, scope)`.

Nếu denominator bằng 0 hoặc thiếu dữ liệu, không gán ratio là 100%. Dùng giá trị absent/unknown, có thể hiển thị N/A.

### 10.3. Baseline và thay đổi theo deployment

Một rejection rate tăng sau release có thể phản ánh schema incompatibility. Dashboard cần overlay:
- Deployment time.
- Client SDK version mix.
- Configuration/feature flag changes.
- WAF rule update.
- Authentication provider incidents.
- Traffic peak, scheduled batch import.
- Tenant-specific maintenance.

**Không auto-block chỉ từ một spike nếu toàn bộ clients mới đồng loạt bị từ chối sau deployment.**

## 11. Cửa sổ thời gian: fixed, sliding và tumbling windows

Có nhiều cách đếm repeated rejections:

**Fixed/tumbling window:** ví dụ phút 12:00:00–12:00:59. Dễ triển khai nhưng hoạt động gần ranh giới phút có thể làm burst bị chia hai nhóm.

**Sliding rolling window:** tại thời điểm hiện tại, xét toàn bộ events trong 60 giây vừa qua. Phát hiện burst sát ranh giới tốt hơn nhưng có chi phí bộ nhớ/trạng thái.

**Sliding-window approximation:** chia thành buckets ngắn và tổng hợp, đủ cho nhiều use case.

**Exponentially weighted moving average (EWMA):** nhạy với thay đổi xu hướng, cần hiểu smoothing và traffic baseline.

**Stream processing event time:** cần watermarks/late-arriving events/dedup khi logs đến trễ hoặc không đúng thứ tự.

### 11.1. Một ngưỡng không thích hợp cho mọi operation

- Login có thể có tỷ lệ failed attempts tự nhiên khác file export.
- Public search có nhiều invalid queries hơn một webhook được ký.
- Mobile clients có network retries khác server-to-server integrations.
- API chỉ vài request/giờ không nên dùng cùng baseline tuyệt đối với endpoint 50.000 req/s.

Phân theo service/operation hoặc loại workload, nhưng tránh tạo quá nhiều cấu hình nhỏ gây khó vận hành.

### 11.2. Không dùng thời gian từ client làm căn cứ tuyệt đối

Client có thể sửa timestamp. Với runtime rate limiting, dùng server-side monotonic clock hoặc server-controlled timestamps. Với distributed streams, dùng trusted ingest/event timestamps và cơ chế chấp nhận late data có giới hạn.

## 12. Mô hình detection nhiều tín hiệu

Một quyết định điều tra có thể kết hợp:

1. Count > threshold trong 1 phút.
2. Ratio > ngưỡng khi đủ total requests.
3. Diversify: nhiều reason codes hoặc operations bất thường.
4. Sensitive policy classes: URL destination, path root, query operator.
5. Query fail/error rate tăng liên quan thời điểm.
6. Client version hoặc deployment biến động.
7. Principal/session/API key đã có lịch sử sai.
8. Traffic spread qua nhiều IPs có chung authenticated identity.
9. Hoạt động đến từ nguồn không xác thực.
10. Những hoạt động đọc dữ liệu sau các rejection có bất thường không.

Có thể dùng **risk score** nhưng phải:
- Ghi rõ ý nghĩa từng feature.
- Không dùng protected/sensitive personal traits để suy ý định.
- Có false-positive review.
- Phân biệt “detection confidence” với “attack certainty”.
- Không biến score thành quyết định khóa tài khoản vĩnh viễn mà không có human review.

### 12.1. Quy tắc alert minh họa

```text
soft_alert if:
  rejects_5m >= 30
  AND attempted_5m >= 40
  AND rejection_ratio_5m >= 0.70

escalate_triage if:
  sensitive_policy_reasons_5m >= 10
  OR unexpected_parser_failures_5m >= 3

do_not_auto_block if:
  global_rejection_spike_after_deploy
  AND many_legitimate_clients_affected
```

Các ngưỡng **minh họa dùng cho giảng giải**. Một failure trong hệ thống metrics không được tự khiến mọi client bị block. Hãy định nghĩa fallback/availability policy riêng.

## 13. Python: tham chiếu sliding-window detector trong một process

Đoạn code này minh họa logic detection theo **server monotonic time** trong bộ nhớ. Đây **không phải một production distributed rate limiter**.

```python
from collections import defaultdict, deque
from dataclasses import dataclass
from time import monotonic

@dataclass(frozen=True)
class AlertDecision:
    key: str
    attempted: int
    rejected: int
    rejection_ratio: float
    alert: bool

class RollingRejectDetector:
    def __init__(
        self,
        window_seconds: float = 300.0,
        min_attempts: int = 40,
        min_rejects: int = 30,
        min_rejection_ratio: float = 0.70,
        max_keys: int = 20_000,
    ):
        if window_seconds <= 0 or min_attempts < 1:
            raise ValueError("Invalid window settings")
        if min_rejects < 1 or not 0.0 <= min_rejection_ratio <= 1.0:
            raise ValueError("Invalid detection settings")
        if max_keys < 1:
            raise ValueError("Invalid key capacity")

        self.window_seconds = window_seconds
        self.min_attempts = min_attempts
        self.min_rejects = min_rejects
        self.min_rejection_ratio = min_rejection_ratio
        self.max_keys = max_keys
        self._events = defaultdict(deque)

    def observe(
        self,
        group_key: str,
        rejected: bool,
        now: float | None = None,
    ) -> AlertDecision:
        if not isinstance(group_key, str) or not group_key:
            raise ValueError("Invalid group key")
        if type(rejected) is not bool:
            raise TypeError("Expected boolean rejection outcome")

        timestamp = monotonic() if now is None else now

        # Demo guard, not production-quality eviction.
        if group_key not in self._events and (
            len(self._events) >= self.max_keys
        ):
            raise RuntimeError("Detector key capacity exceeded")

        window = self._events[group_key]
        cutoff = timestamp - self.window_seconds

        while window and window[0][0] <= cutoff:
            window.popleft()

        window.append((timestamp, rejected))

        attempted = len(window)
        rejected_count = sum(1 for _, is_rejected in window if is_rejected)
        ratio = rejected_count / attempted

        alert = (
            attempted >= self.min_attempts
            and rejected_count >= self.min_rejects
            and ratio >= self.min_rejection_ratio
        )

        return AlertDecision(
            key=group_key,
            attempted=attempted,
            rejected=rejected_count,
            rejection_ratio=ratio,
            alert=alert,
        )
```

### 13.1. Những bảo đảm mà code demo **không** có

- Không an toàn khi nhiều threads/processes cùng cập nhật.
- Không tổng hợp cross-pod, cross-region.
- Không xử lý out-of-order timestamps hoặc replay.
- Không tự xóa keys cũ nếu key đó không được truy cập lại.
- Mỗi observation đều quét deque để tính số rejected: tốn O(n) trong window.
- `max_keys` không giới hạn tổng số events trên một key.
- Nếu capacity vượt, code throw exception, **không phải hành vi production nên copy nguyên**.
- Không có TTL, eviction/sampling, event dedup hay metric export.
- Không tự rate limit hoặc block.
- Không xác thực `group_key`; caller phải tạo nó từ trusted identity.
- Không có privacy/retention policy cho key.

### 13.2. Tại sao demo dùng timestamp monotonic?

Monotonic clock không bị clock wall-time nhảy lùi/tiến do NTP theo cách wall clock có thể xảy ra. Nhưng nó chỉ thích hợp **trong một process lifetime**. Không dùng monotonic timestamp của node A để so trực tiếp với node B.

Một distributed detector cần nguồn thời gian/coordinator thích hợp và chính sách event-time/ingest-time.

### 13.3. Định nghĩa rõ group key

Có thể tạo `group_key` từ:
- Opaque trusted principal pseudonym + operation.
- API key ID (không secret) + operation.
- Trusted network source representation + operation đối với anonymous traffic.

Đừng đưa raw IP/email/token vào một key được công khai trên metrics hoặc response. Phân tách **key nội bộ trong state store** khỏi **label set của time-series metrics**.

## 14. Kiểm thử detector: baseline, ratio và boundary

Với `RollingRejectDetector` ở mục 13, unit tests có thể xác nhận:

```python
def test_no_alert_without_min_attempts():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=10,
        min_rejects=8,
        min_rejection_ratio=0.8,
    )

    for t in range(7):
        decision = detector.observe("source-A", True, now=float(t))

    assert decision.rejected == 7
    assert decision.attempted == 7
    assert decision.alert is False

def test_alert_when_both_count_and_ratio_pass():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=10,
        min_rejects=8,
        min_rejection_ratio=0.8,
    )

    outcomes = [True] * 9 + [False]

    for t, outcome in enumerate(outcomes):
        decision = detector.observe(
            "source-A",
            outcome,
            now=float(t),
        )

    assert decision.attempted == 10
    assert decision.rejected == 9
    assert decision.rejection_ratio == 0.9
    assert decision.alert is True

def test_old_events_expire_from_window():
    detector = RollingRejectDetector(
        window_seconds=10,
        min_attempts=3,
        min_rejects=3,
        min_rejection_ratio=1.0,
    )

    detector.observe("source-A", True, now=0.0)
    detector.observe("source-A", True, now=1.0)
    decision = detector.observe("source-A", True, now=11.0)

    assert decision.attempted == 1
    assert decision.rejected == 1
    assert decision.alert is False

def test_different_sources_are_not_mixed():
    detector = RollingRejectDetector(
        window_seconds=60,
        min_attempts=3,
        min_rejects=3,
        min_rejection_ratio=1.0,
    )

    detector.observe("A", True, now=0.0)
    detector.observe("B", True, now=1.0)
    decision_a = detector.observe("A", True, now=2.0)

    assert decision_a.attempted == 2
    assert decision_a.alert is False
```

**Điều kiện test:** values truyền `now` phải tăng không giảm trong mỗi key. Code demo không được thiết kế để xử lý late-arriving events.

### 14.1. Test sai số giới hạn thời gian

Các sự kiện tại `t = 0` và `t = 10` với window 10 giây sẽ được hiểu thế nào? Code dùng điều kiện `timestamp <= cutoff` để loại sự kiện ở ranh giới. Phải document rule này và test, tránh dashboard/rate limiter dùng inclusive/exclusive boundaries khác nhau.

### 14.2. Test giới hạn tài nguyên

Đơn vị test trên chưa kiểm tra một nguồn gửi hàng triệu events. Production phải có load/soak tests và bảo vệ:
- Max keys.
- Max per-key event state.
- Eviction/TTL.
- Atomic updates.
- Memory/CPU budgets.
- Backpressure và failure policy.

Một hệ thống chống DoS không nên tự biến thành DoS sink vì lưu vô hạn những attempts mà nó muốn theo dõi.

## 15. Distributed detection: Redis, stream processors và cardinality

Khi nhiều API pods xử lý traffic, một bộ đếm trong từng process không nhìn thấy **tổng attempts**. Cần chọn kiến trúc tương ứng SLO.

### 15.1. Các mô hình

| Mô hình | Ưu điểm | Giới hạn |
| --- | --- | --- |
| In-process counter | Đơn giản, latency thấp | Không tổng hợp cross-pod; reset khi restart |
| Redis counters + TTL | Shared state, fast atomic increment | Cần key policy, expiry, failure handling |
| Redis sorted sets/time buckets | Hỗ trợ window linh hoạt | RAM và cleanup chi phí cao |
| Kafka/stream processor | Correlation và event-time windows | Complexity, lag, dedup/watermarks |
| Metrics alert rules | Tổng hợp low-cardinality nhanh | Không phù hợp per-IP/per-user labels lớn |
| Security analytics store | Điều tra đa chiều, retention controlled | Có độ trễ và privacy/access requirements |

### 15.2. Redis fixed-window: có thể làm atomic nhưng có boundary artifact

Ví dụ conceptual Redis key:

```text
security:rejects:v1:<opaque_source_ref>:<operation_id>:<minute_bucket>
```

Một increment atomic với TTL giúp giới hạn trạng thái. Nhưng:
- Không tự tạo **sliding 60-second window**.
- Burst gần ranh giới phút có thể bị chia đôi.
- Nếu `INCR` và `EXPIRE` là hai thao tác riêng, crash có thể để key không có TTL.
- Key chứa source identifier có thể là dữ liệu nhạy cảm; cần bảo vệ Redis ACL, không lộ key qua metrics.
- Attackers có thể cố tạo nhiều distinct keys, gây memory pressure.
- Không cần lưu raw request body.

Nên dùng **atomic script/transaction hoặc server-side primitive** đúng engine/version để gắn tăng đếm và expiry theo cách được kiểm tra. Đối với rate limiting thực sự, cần xử lý race, double counting/retries, failover và consistency; không gọi một ví dụ `INCR` đơn lẻ là production-ready limiter.

### 15.3. Sliding-window approximation bằng buckets

Giải pháp tiết kiệm trạng thái:
- Chia 5 phút thành 10 buckets, mỗi bucket 30 giây.
- Lưu rejects và attempts theo bucket.
- Tính tổng trên buckets trong phạm vi window.
- Có TTL dọn state.
- Có thể ước tính fractions của bucket rìa nếu cần.

Trade-off: accuracy tại ranh giới và chi phí trạng thái. Khi threshold dùng để **tạo alert triage**, một sai số nhỏ có thể chấp nhận hơn khi threshold dùng để **chặn tài khoản**; chính sách phải phản ánh điều ấy.

### 15.4. Failure mode của shared detector

Nếu Redis/stream analytics không khả dụng, application vẫn cần xử lý request theo **validation, authorization, binding** bình thường. Quyết định cho phép/chặn khi không có detector là **security-availability trade-off** theo sản phẩm:
- Critical endpoint có thể giữ mandatory authentication/quota policy khác.
- Monitoring alert có thể mất tạm thời nhưng app không được bỏ validation.
- Không dùng fallback tự động sang một policy yếu hơn mà không có đánh giá.

Đừng để mất telemetry đồng nghĩa mọi request được “bỏ qua security validation”.

## 16. Prometheus/PromQL: cảnh báo volume và ratio có ngữ nghĩa

Prometheus phù hợp với **các chỉ số tổng hợp có cardinality được kiểm soát**, không phù hợp tạo time series cho mỗi IP, account, request ID hoặc payload.

Giả sử application instrumentation xuất một counter có **một observation cho mỗi request đi qua application input boundary**:

```text
input_requests_total{
  service="orders-api",
  operation="orders.search",
  decision="accepted"
}

input_requests_total{
  service="orders-api",
  operation="orders.search",
  decision="rejected",
  reason="UNSUPPORTED_SORT_FIELD"
}
```

Đây là **minh họa nhãn**, không phải output Prometheus exposition hoàn chỉnh. `service`, `operation`, `decision` và `reason` phải đến từ tập giá trị hữu hạn. Với `accepted`, `reason` có thể là một giá trị cố định như `NONE` hoặc bỏ thuộc tính, nhưng aggregation phải thống nhất.

### 16.1. Số input rejections trong năm phút

```promql
sum by (service, operation) (
  increase(input_requests_total{decision="rejected"}[5m])
)
```

`increase` dành cho **counter** và xét biến động trong cửa sổ, bao gồm cách Prometheus xử lý counter resets/scrape extrapolation. Nó có thể cho kết quả không nguyên số do ước lượng. Đừng dùng nó như bản ghi chứng cứ chính xác cho từng request; khi cần truy vết chi tiết hãy dựa vào canonical security events.

### 16.2. Rejection ratio, chỉ khi denominator có ý nghĩa

```promql
sum by (service, operation) (
  increase(input_requests_total{decision="rejected"}[5m])
)
/
clamp_min(
  sum by (service, operation) (
    increase(input_requests_total[5m])
  ),
  1
)
```

`clamp_min(..., 1)` tránh phép chia cho zero trong mẫu minh họa nhưng **không có nghĩa khi số requests thật bằng 0 thì ratio đáng tin**. Cần thêm điều kiện minimum sample count và xử lý missing telemetry.

### 16.3. Một điều kiện alert minh họa

```promql
(
  sum by (service, operation) (
    increase(input_requests_total{decision="rejected"}[5m])
  ) >= 30
)
and on (service, operation)
(
  sum by (service, operation) (
    increase(input_requests_total[5m])
  ) >= 40
)
and on (service, operation)
(
  (
    sum by (service, operation) (
      increase(input_requests_total{decision="rejected"}[5m])
    )
    /
    clamp_min(
      sum by (service, operation) (
        increase(input_requests_total[5m])
      ), 1
    )
  ) >= 0.70
)
```

Nếu alert manager cấu hình `for: 2m`, điều kiện cần tồn tại liên tục trong thời gian quy định trước khi firing; lựa chọn này ảnh hưởng độ nhạy và độ trễ.

**Điều kiện trên tạo alert theo service/operation, không theo một attacker identity cụ thể.** Để triage theo principal/IP, dùng log analytics/stream processor có giới hạn và quyền truy cập phù hợp.

### 16.4. Những bẫy khi dùng PromQL

- Không so `increase` trên tổng denied WAF events với application attempted requests nếu nhiều requests **không tới app**.
- Không dùng metric `http_requests_total{status=~"4.."}` làm tương đương `rejected_input`.
- Không tạo `operation` từ raw `request.path`.
- Không dùng `reason=err.message`.
- Không để metrics thiếu/đứt quãng xuất thành “0% bị từ chối” mà không ghi trạng thái unknown.
- Dùng scrape interval và retention phù hợp; window 1 phút không ổn nếu thu metric quá thưa.
- Xem xét **sudden changes theo deployment** trước khi kết luận security abuse.

### 16.5. Dashboard gợi ý

Một dashboard useful có thể thể hiện:

1. Input rejections theo service/operation trong 5m/1h/24h.
2. Rejection ratio trên cùng denominator.
3. Top stable reason categories.
4. WAF matches vs actual WAF blocks.
5. Unexpected parser failures, 5xx và query latency gần thời điểm tăng rejections.
6. Rate-limit denials và queue/admission pressure.
7. Distribution theo client SDK version (nếu version tags hữu hạn).
8. Deploy/WAF-rule/auth-provider change markers.
9. Tỷ lệ logs sampled/telemetry drops.
10. Open incidents, response actions, false-positive annotations.

**Không hiển thị raw user payload lên dashboard công khai hoặc chia sẻ link logs nhạy cảm trong alert.**

## 17. OpenTelemetry instrumentation: ghi một outcome có chủ đích

Với Node.js và OpenTelemetry API, có thể tạo counter có thuộc tính được kiểm soát. Ví dụ dưới đây tập trung vào **input policy outcome**, không thay middleware/auth logic đầy đủ.

```javascript
import { metrics } from "@opentelemetry/api";

const meter = metrics.getMeter("security-input-observability", "1.0");

const inputRequests = meter.createCounter("input_requests", {
  description: "App input-policy outcomes, one event per request",
  unit: "{request}",
});

const ALLOWED_OPERATIONS = new Set([
  "orders.search",
  "documents.download",
  "users.update",
]);

const ALLOWED_REASONS = new Set([
  "NONE",
  "INVALID_TYPE",
  "INVALID_ENUM",
  "INVALID_LENGTH",
  "UNSUPPORTED_SORT_FIELD",
  "UNSUPPORTED_FILTER_OPERATOR",
  "URL_DESTINATION_DENIED",
  "PATH_POLICY_DENIED",
  "OTHER_REJECTION",
]);

function checkedLabel(value, allowed, fallback) {
  return allowed.has(value) ? value : fallback;
}

export function recordInputDecision({
  operation,
  accepted,
  reason,
}) {
  const safeOperation = checkedLabel(
    operation,
    ALLOWED_OPERATIONS,
    "other_operation"
  );

  const safeReason = accepted
    ? "NONE"
    : checkedLabel(reason, ALLOWED_REASONS, "OTHER_REJECTION");

  inputRequests.add(1, {
    service: "orders-api",
    operation: safeOperation,
    decision: accepted ? "accepted" : "rejected",
    reason: safeReason,
  });
}
```

**Lưu ý:**
- `service: "orders-api"` là **literal đáng tin** do code định nghĩa, không lấy service label từ request/user input.
- Phải đảm bảo **mỗi request chỉ gọi `recordInputDecision` một lần** cho input boundary đã chọn.
- `OTHER_REJECTION` giúp không tự tạo nhãn khi thêm reason mới, nhưng phải phát metrics/logs nội bộ về **unknown reason configuration** để không im lặng che policy drift.
- API là ví dụ dùng package `@opentelemetry/api`; cần cấu hình MeterProvider/exporter ở runtime riêng. Một counter được tạo chưa chứng minh telemetry được xuất/thu thập.
- Backend/Prometheus exporter có quy tắc dịch tên metrics (ví dụ thêm hậu tố `_total`), phải xác nhận tên thực tế trước khi áp PromQL ở mục 16.
- Không đưa `principal_id`, `ip`, `tenant_id`, `user_agent`, `request_id` hay raw form data vào attributes.

### 17.1. Centralized decision recording vs HTTP response status

Một middleware chỉ quan sát `res.statusCode >= 400` không đủ để kết luận input bị từ chối. Một query có thể trả 404 do object không tồn tại; một 500 có thể là server defect; một WAF chặn request trước khi app nhận được.

Nên có **semantic decision event** được tạo từ validation/policy layer hoặc error mapper có taxonomy rõ. Phần `http_status` vẫn có thể được log cùng request, nhưng **không thay `reason` và `boundary`**.

### 17.2. Accepted ở ranh giới input chưa có nghĩa business success

Một request có input đúng schema có thể bị:
- Từ chối do authorization.
- Trả 404 vì resource không tồn tại.
- Trả 409 do version conflict.
- Gặp internal server error.

Khi counter `decision="accepted"` ở input boundary, ý nghĩa chỉ là **input contract đã chấp nhận**, không phải toàn request thành công. Để tránh hiểu nhầm, có thể đặt tên `input_policy_decisions_total` thay `input_requests_total` và document scope.

### 17.3. Metrics và logs phải có cùng taxonomy

Nếu app instrumentation dùng `UNSUPPORTED_SORT_FIELD` nhưng security event stream ghi `SORT_INVALID`, dashboard correlation khó khăn. Một shared enumeration/registry có versioning, tests và owner giúp tránh drift.

## 18. Chống rò rỉ dữ liệu khi ghi sự kiện reject

Một hệ thống phát hiện injection thường nhận chính những chuỗi mà attacker kiểm soát. **Đừng biến monitoring thành một data exfiltration sink.**

### 18.1. Không lưu những trường nào mặc định?

Tránh raw:
- Authorization header, cookies, bearer tokens, API keys.
- Password/MFA/OTP hoặc password reset token.
- Full request body hoặc GraphQL variables.
- Raw SQL statements và bind values.
- File contents, URL query chứa secret.
- Customer names, email, phone, địa chỉ nếu không cần.
- Full prompts hoặc tài liệu AI/RAG.
- Stack trace chứa internal secrets.
- Form text có newline/control characters.
- Upload binary/file metadata không cần.

Tùy pháp lý và business policy, ngay cả IP, device ID, tenant ID và HMAC pseudonyms có thể vẫn được xem là personal data; áp retention/access policies tương ứng.

### 18.2. Giữ metadata, không giữ mẫu raw

Thay vì log:

```json
{
  "reason": "INVALID_INPUT",
  "raw_query": "user-supplied unbounded text..."
}
```

hãy log:

```json
{
  "event_name": "input_rejected",
  "reason": "INVALID_IDENTIFIER",
  "operation": "documents.download",
  "input_type": "string",
  "input_size_bucket": "1-4kb",
  "character_policy": "ascii-id-v3",
  "request_id": "req_example_91"
}
```

Ngưỡng bucket nên cố định. Nếu cần biết input có các ký tự control/Unicode classes, ghi một **safe classification** do server sinh, không log nguyên byte.

### 18.3. Payload fingerprint có thể gây side channel

Không dùng plain SHA-256 của low-entropy values để “ẩn danh” chúng nếu người điều tra hoặc bên có log có thể đoán input và so hash. HMAC với secret key mạnh hơn trong nhiều trường hợp, nhưng vẫn giữ khả năng tương quan, rủi ro mapping và yêu cầu bảo vệ key.

Một tổ chức có thể chọn **không ghi fingerprint payload** mà dùng reason/operation/source context để giảm thu thập dữ liệu.

### 18.4. Log injection và alert content

Dùng structured JSON logging; output renderer/log viewer phải encode text đúng context. Không đưa raw header/client input vào Markdown alert mà không escape/giới hạn vì có thể gây injection vào ticket, bot hoặc dashboard. Các fields do attacker kiểm soát phải được xem là dữ liệu trong suốt pipeline.

## 19. Sampling, dedup, retention và khả năng điều tra

Một security pipeline thường phải cân bằng:
- **Độ chính xác số lượt.**
- **Chi tiết điều tra.**
- **Chi phí lưu trữ.**
- **Quyền riêng tư.**
- **Sẵn sàng khi bị flood.**

### 19.1. Sampling áp dụng ở đâu?

Có thể giữ:
- Counter/tổng hợp chi phí thấp cho tất cả requests trong khả năng hệ thống.
- Structured event đầy đủ cho một phần được chọn theo policy.
- Một event khi đạt threshold.
- Một incident summary khi window đóng.
- Tất cả **unexpected parser failures** và permission boundary violations có mức rủi ro cao, với rate caps để tránh flood.

Nếu sampling logs, ghi `sampling_probability` hoặc policy version trong metadata nội bộ để điều tra biết giới hạn thống kê. Không lấy “10 log records” làm bằng chứng chính xác chỉ có 10 requests.

### 19.2. Dedupe tại nhiều cấp

- **Ingress request dedup:** dùng trusted request ID khi các tầng cùng ghi cùng request.
- **Event delivery dedup:** event bus có thể gửi lại một event do at-least-once delivery.
- **Alert dedup:** không mở ticket mới cho cùng incident mỗi phút.
- **Case-level aggregation:** gộp các events liên quan thành một investigation với timeline.

Mỗi cấp có key và TTL khác nhau. Không để dedupe theo raw client-provided value khiến attacker vô hiệu hóa detection bằng cách tái sử dụng một ID tùy ý.

### 19.3. Retention và forensic hold

- Retention cho telemetry ngắn hạn khác audit trail.
- Access tới IP/principal pseudonymized logs phải phân quyền.
- Expiry/TTL được triển khai ở index và backup theo policy.
- Khi có incident cần legal/security hold, thực hiện theo quy trình được phê duyệt.
- Không tự tăng retention vô hạn khi có spike.

**Khả năng quan sát không đồng nghĩa quyền thu thập dữ liệu vô hạn.**

## 20. Rate limiting không phải nhãn “kẻ tấn công”

Một ứng dụng có thể giới hạn 100 requests/phút theo principal. Khi vượt, nó trả 429. Đây là **quyết định bảo vệ tài nguyên**, không tự là một phát hiện SQL injection.

Một nguồn có nhiều `INVALID_ENUM` có thể:
- Là test automation.
- Là SDK cũ.
- Là một script thăm dò.
- Bị một retry loop.

Cần kết hợp authentication context, client version, release timeline và sensitive policy violations trước khi nâng mức phản ứng.

### 20.1. Rate limits theo nhiều khóa

Có thể áp:
- Per authenticated principal.
- Per API key/service integration.
- Per tenant.
- Per trusted source address/network scope.
- Per sensitive endpoint/action.
- Global capacity protection.

**Không để attacker tùy chọn khóa rate limit** như `tenantId` raw, username trong body hoặc `X-Forwarded-For` chưa xác thực. Các khóa phải do trusted boundary xác định.

### 20.2. Limits và alerts phục vụ mục tiêu khác nhau

**Rate limiter:** quyết định ngay có cho request đi tiếp không, phải có performance/atomicity/failure behavior.

**Alert detector:** phát hiện xu hướng để triage, có thể cho phép latency vài phút và enrichment từ logs.

Không dùng một detector Python single-process để thay distributed limiter production; cũng không suy “đã có rate limiter nên không cần monitoring”. Traffic bị chặn vẫn là tín hiệu quan trọng.

### 20.3. Tránh phản hồi tiết lộ detection threshold

Public response nên dùng error code/HTTP semantics ổn định, ví dụ `429 RATE_LIMITED` theo policy. Không cần trả “bạn bị chặn vì gửi 27 payloads giống injection” hoặc thông tin chi tiết về scoring model.

Security monitoring nên có **internal reason** rõ cho người vận hành, còn client nhận thông điệp đúng quyền và tránh tạo oracle có lợi cho việc điều chỉnh thăm dò.

## 21. Progressive response: từ quan sát tới hành động

Một hệ thống có thể dùng **response ladder** theo confidence và thiệt hại nếu false positive:

| Mức | Điều kiện minh họa | Hành động | Giới hạn |
| --- | --- | --- | --- |
| 0 — Observe | Chưa vượt baseline | Metrics/logs | Không block |
| 1 — Investigate | Spike count/ratio có đủ mẫu | Alert triage | Kiểm tra deployment/SDK |
| 2 — Slow down | Nhiều rejections trong cửa sổ ngắn | Rate limit/tarpit có kiểm soát | Không gây nghẽn thread/connection |
| 3 — Challenge | Anonymous high-risk automation | Challenge theo policy | Khả năng tiếp cận, UX và abuse |
| 4 — Temporary restrict | Strong multi-signal evidence | Scope-limited block/hold | TTL, appeal, audit, rollback |
| 5 — Incident | Dấu hiệu exploit thành công hoặc data exposure | IR playbook, fix root cause | Bằng chứng/containment |

### 21.1. Mỗi hành động phải có TTL và rollback

Một nguồn được chặn vì 100 invalid requests có thể là đối tác bị lỗi schema. Nếu chặn vô thời hạn, việc deploy bản sửa phía họ vẫn không khôi phục được.

Nên:
- TTL phù hợp (ví dụ phút/giờ theo policy).
- Manual override/audit.
- Review nếu chặn nhiều legitimate users.
- Không mở khóa chỉ vì client làm thay identity header.
- Có customer support escalation khi false positive.
- Không dùng status code khác nhau quá nhiều nếu sẽ tạo oracle.

### 21.2. Tránh block theo IP nếu scope rộng và độ tin cậy thấp

Một nhà cung cấp mạng có thể cho nhiều người dùng chia sẻ IP. Nếu rule cho phép, ưu tiên hạn theo **account/API key/operation** trước khi chặn toàn bộ network source. Khi cần network block, phải xét blast radius, expiry và exemption rules.

### 21.3. Tarpit và challenge cũng tiêu thụ tài nguyên

Cố tình sleep để làm chậm attacker có thể làm cạn worker threads và connections. Nếu dùng throttling, áp qua gateway/queue/token bucket với bounded resource use, không `sleep` vô hạn trong request handler.

## 22. Triage một cảnh báo repeated rejected input

Một runbook hợp lý:

1. **Xác minh telemetry:** alert có phát ra vì metric mới bị đổi tên, mất scrape hoặc duplicate instrumentation?
2. **Xác định scope:** service, operation, boundary, stable rejection reason, window, numerator/denominator.
3. **Đánh giá baseline:** so cùng giờ/ngày, deployment và client version.
4. **Xác định nguồn:** authenticated principal/tenant/API key hoặc trusted network source theo policy.
5. **Đếm unique entities/reasons:** một lỗi lặp lại hay nhiều biểu hiện khác nhau?
6. **Correlate WAF/gateway/app:** request IDs và timestamps có khớp không? Có đếm trùng không?
7. **Kiểm tra 5xx/parser errors:** có unexpected SQL/template/OS/XML/GraphQL failures gần thời điểm đó?
8. **Kiểm tra tác động:** query latency, DB load, resource reads, export volume, authz failures, data leakage.
9. **Tìm thay đổi vận hành:** SDK version, feature flag, schema, WAF update, token provider.
10. **Phân loại:** likely integration regression, user mistake, automation, suspicious probing, confirmed incident hoặc unknown.
11. **Chọn hành động tỷ lệ thuận:** fix client/docs, rollback policy, rate limit, protect endpoint hoặc incident response.
12. **Ghi lại quyết định và kết quả:** false positive/true positive/unknown, time to resolve, rule tuning.

### 22.1. Không dùng raw payload để tự động “giải thích ý đồ”

Một LLM hoặc classifier có thể hỗ trợ phân nhóm metadata, nhưng không nên có quyền đọc full secrets/payloads tùy tiện. Khi dùng AI trong triage:
- Cung cấp sanitized/structured metadata tối thiểu.
- Không để untrusted request text đóng vai instruction cho agent.
- Không để agent tự block/delete dữ liệu nếu thiếu approval policy.
- Kiểm soát log output và prompts.
- Đánh giá model errors/false positives.

**Prompt injection cũng có thể xuất hiện trong chính telemetry text**, nếu raw attacker-controlled strings được đưa cho một trợ lý phân tích có tool privileges.

## 23. Phân biệt spike sau release với một cuộc thăm dò

Giả sử sau một deployment:
- `VALIDATION_FAILED` tăng mạnh trên `orders.search`.
- Hầu hết events đến từ `sdk-2.7`.
- Cùng field `sort` bị reject.
- Các sources là nhiều tenants lâu năm.
- Không có parser 5xx tăng tương ứng.

Giả thuyết hợp lý: **schema/SDK incompatibility** hoặc feature flag mismatch. Cần:
1. Kiểm tra contract change.
2. So sánh input schema versions.
3. Rollback/fix deployment nếu cần.
4. Phát hành SDK guidance.
5. Theo dõi rejection rate hồi phục.
6. Không chặn hàng loạt khách hàng vì họ dùng SDK cũ.

Ngược lại, nếu chỉ một số anonymous sources có high-rate rejections trong một thời gian ngắn, lý do đa dạng và nhắm tới các policy nhạy cảm, nên tăng triage security. Tuy nhiên **không mặc định gán kết luận tấn công khi chưa có đủ bằng chứng**.

## 24. Low-and-slow probing và distributed attempts

Một attacker có thể gửi số lượng rất ít requests trên mỗi IP, nhưng trải dài thời gian hoặc phân tán qua nhiều sources.

Với cách đếm `rejections_per_ip_5m` đơn thuần, hoạt động đó có thể không vượt threshold.

Các cách tăng khả năng phát hiện:
- Tính distinct operations/reason categories ở phạm vi phù hợp.
- Dùng longer windows bên cạnh short bursts.
- Correlate qua authenticated identity/API key khi có.
- Tìm patterns bất thường theo cùng operation và input policy categories.
- So baseline theo time/day/deployment.
- Quan sát unexpected parser errors/cost spikes.
- Dùng threat intel/reputation phù hợp chính sách.
- Áp quotas ở những endpoints nhạy cảm bất kể kết quả detection.

**Không nên gộp mọi người dùng toàn cầu thành một “attacker cluster” chỉ vì cùng invalid field sau deploy.** Cần đối chiếu legitimate causes và bảo vệ privacy trước khi cross-source correlation.

## 25. Phát hiện những rejection patterns liên quan từng injection context

### 25.1. SQL và dynamic query structure

Quan sát:
- `UNSUPPORTED_SORT_FIELD`, `UNSUPPORTED_QUERY_FIELD` tăng bất thường.
- Một client gửi nhiều malformed filters.
- 5xx SQL parser/ORM failures liên quan.
- Query cost hoặc result size tăng.

Phòng vệ gốc:
- Parameterized queries cho values.
- Allowlist/identifier builders cho tên cột/field.
- Không trả raw DB errors.
- Least-privilege DB accounts.

**Rejecting untrusted sort fields là một dấu hiệu policy hoạt động, không chứng minh mọi SQL sink đã an toàn.**

### 25.2. NoSQL

Quan sát:
- Operator-like keys trong JSON bị reject.
- Unexpected nested object types tại field vốn là string.
- Schema mismatch tại filter DSL.

Phòng vệ gốc:
- Typed input schemas.
- Fixed query operators.
- Không forward raw JSON filters.
- Authorization theo tenant/resource.

### 25.3. OS commands/filesystem paths

Quan sát:
- `PATH_POLICY_DENIED`.
- Unsupported CLI option fields.
- Path resolution/symlink policy failures.
- Program execution failures sau input bất thường.

Phòng vệ gốc:
- Tránh shell.
- Dùng argv arrays và option allowlist.
- Canonical path/root confinement.
- File ACL và process privileges.

### 25.4. LDAP/XPath/XML

Quan sát:
- Unsupported selector/filter field.
- Invalid XML character/DTD policy errors.
- Bất thường parser complexity/depth.

Phòng vệ gốc:
- LDAP filter/DN escaping đúng context.
- XPath/XQuery variable binding.
- Secure XML parser/XXE controls.
- Bounded document sizes/entity expansion.

### 25.5. Template/XSS/HTML

Quan sát:
- Rich text sanitizer reject không có nghĩa SQL injection.
- Unexpected template compilation/render failures.
- Markup policy violations lặp lại trên cùng editor/version.

Phòng vệ gốc:
- Không biên dịch untrusted template source.
- Dùng template variables.
- HTML sanitizer chỉ cho rich markup theo allowlist.
- Output encoding/DOM text APIs cho plain data.

### 25.6. Prompt injection và tool workflows

Quan sát:
- Một untrusted document/request cố khiến workflow gọi tool ngoài policy, nếu runtime có **trusted tool-policy enforcement**.
- Nhiều policy denials theo operation class, không log full prompt/document.

Phòng vệ gốc:
- Tách instruction và untrusted content.
- Tool allowlist/authorization.
- Confirmation/approval cho hành động nhạy cảm.
- Không cấp secrets/tools không cần.
- Không tin classifier text là bằng chứng ý định.

**Không biến monitoring prompt injection thành việc lưu mọi cuộc hội thoại nhạy cảm để tìm keywords.** Thu thập có mục đích, hạn chế quyền truy cập và xem xét false positives.

## 26. Event normalization: một taxonomy từ edge đến backend

Trong kiến trúc nhiều dịch vụ, các tầng có thể đặt tên khác nhau cho cùng một outcome:

```text
WAF       -> rule "protocol-anomaly"
Gateway   -> "invalidArgument"
API       -> "VALIDATION_FAILED"
Worker    -> "schema_violation"
```

Nếu dashboard chỉ nhóm theo raw labels, cùng một nguyên nhân thành nhiều categories.

### 26.1. Chuẩn hóa **ý nghĩa**, không xóa dữ liệu để “làm sạch”

Một mapping nội bộ minh họa:

| Native signal | Canonical boundary | Canonical decision | Canonical reason |
| --- | --- | --- | --- |
| WAF rule blocked | `waf` | `blocked` | `WAF_POLICY_MATCH` |
| Gateway invalid JSON | `gateway_parse` | `rejected` | `INVALID_JSON` |
| API enum mismatch | `application_validation` | `rejected` | `INVALID_ENUM` |
| API unsupported sort | `query_policy` | `rejected` | `UNSUPPORTED_SORT_FIELD` |
| Rate limiter 429 | `quota_policy` | `denied` | `RATE_LIMIT_EXCEEDED` |
| Unexpected SQL syntax exception | `database_execution` | `failed` | `UNEXPECTED_PARSER_FAILURE` |

Một **reason** có thể giống nhau ở nhiều operations nhưng nguyên nhân gốc khác; giữ `boundary`/`service` và deployment context để triage.

### 26.2. Không biến input bất kỳ thành label qua normalization

Một hàm `normalizeReason(errorMessage)` dùng regex để lấy tên bảng, path hoặc raw value rồi đặt làm metric label là sai. Chọn từ **mapping table của các error/exception categories đã biết**, fallback thành `OTHER_REJECTION` hoặc `INTERNAL_ERROR`. Unknown categories cần telemetry riêng để review catalog, không tự tạo code mới theo request.

### 26.3. Versioning của event schema

Khi đổi reason codes hay semantics:
- Tăng `schema_version` theo policy.
- Document mapping cũ → mới.
- Giữ dashboard/alerts tương thích trong migration.
- Chạy contract tests trên producer và consumer.
- Không đổi `rejected` thành `blocked` hoặc ngược lại mà không cập nhật ý nghĩa các counters.
- Kiểm tra sample/dedup logic không làm volume nhảy ảo.

## 27. URL encoding, normalization và parser boundaries trong telemetry

Có thể có nhiều biểu diễn của cùng dữ liệu ở các tầng:
- Percent-encoded URL.
- JSON escaped Unicode.
- HTML entity text.
- UTF-8 bytes.
- Double-encoded strings.
- Unicode normalization variants.

Khi triage, đừng so raw strings giữa WAF/gateway/app rồi kết luận chúng khác nguồn hoặc giống nhau tuyệt đối.

### 27.1. Tránh decode nhiều lần trong monitoring pipeline

Nếu application decode query params một lần nhưng analytics pipeline tự percent-decode lần thứ hai, dashboard có thể hiển thị một nội dung **khác với giá trị mà application thực sự xử lý**.

Nên:
1. Mỗi producer báo rõ `representation_stage` nếu cần.
2. Parser ở application chịu trách nhiệm protocol decoding.
3. Security event ưu tiên **semantic outcome** và **validator rule ID**.
4. Không tự diễn giải raw payload từ event như HTML/XML/SQL.
5. Nếu có forensic raw capture theo ngoại lệ, gắn access controls và encoding semantics rõ.

**Telemetry không nên trở thành parser thứ hai không được kiểm soát.**

### 27.2. Fingerprinting và normalization có thể tạo collision

Một hệ thống strip whitespace, lowercase, xóa punctuation rồi băm chuỗi có thể khiến những giá trị thực sự khác nhau được nhóm vào cùng fingerprint. Nếu dùng fingerprint để **chặn người dùng**, collision có thể gây false positive nghiêm trọng.

Tốt hơn dùng chính **rejection reason + operation + trusted source key** cho detection phổ biến; không dựa vào một “sanitized payload hash” mơ hồ.

## 28. Availability: không để pipeline giám sát trở thành điểm yếu mới

Attacker có thể tạo lượng rejections lớn nhằm:
- Làm đầy log storage.
- Tạo metric time-series explosion.
- Làm nghẽn collector/exporter.
- Tạo hàng triệu keys trong Redis.
- Khiến SIEM phải chạy query đắt.
- Tạo alert storm làm đội vận hành quá tải.
- Làm API chậm vì ghi log đồng bộ.

Một thiết kế cần **budget** cho observability:

| Tài nguyên | Biện pháp |
| --- | --- |
| Log bytes | Field allowlist, max event size, sampling |
| Metrics series | Stable operation/reason labels, avoid dynamic IDs |
| Correlation state | TTL, max keys, bounded per-key state |
| Queue/storage | Batch writes, backpressure, retention |
| Collector CPU/RAM | Limits, load tests, queue sizing |
| Alert volume | Grouping, dedup, cooldown, suppression |
| Investigator time | Severity classes, runbook, known rollout markers |
| Response latency | Non-blocking telemetry when policy allows |

### 28.1. Backpressure không được phá validation

Nếu analytics service bị chậm, input validation và authorization vẫn phải hoạt động bình thường. Không có lý do để cho raw user filter đi thẳng vào SQL chỉ vì security event queue đang đầy.

### 28.2. Fail-open hay fail-closed phụ thuộc tác vụ

**Monitoring-only enrichment** có thể cần degrade gracefully để giữ application availability.

**Mandatory security policy enforcement** như authn/authz/transactional quota có thể có fail-closed behavior khi phụ thuộc bắt buộc hỏng.

Không sử dụng một quy tắc duy nhất “telemetry chết thì block mọi request” hoặc “telemetry chết thì bỏ mọi security policy”. Phải ghi rõ từng thành phần là:
- Observability only.
- Advisory risk signal.
- Synchronous enforcement.
- Critical authorization control.

### 28.3. Telemetry ingestion lag

Nếu event stream bị trễ hai phút, một cảnh báo hiện tại có thể đang mô tả sự kiện cách đây hai phút. Dashboard cần hiển thị ingest lag và coverage; response automation không nên giả định mọi event là real-time.

## 29. SQL truy vấn sự kiện: aggregate theo metadata an toàn

Trong một security event store, có thể tổng hợp theo **operation/reason** mà không cần raw payload. Ví dụ trên SQLite test database:

```python
def top_rejections(conn, start_iso, end_iso, minimum_count=10):
    if minimum_count < 1 or minimum_count > 100_000:
        raise ValueError("Invalid minimum_count")

    return conn.execute(
        """
        SELECT
            operation,
            reason,
            COUNT(*) AS rejected_count
        FROM input_rejection_events
        WHERE event_timestamp >= ?
          AND event_timestamp < ?
        GROUP BY operation, reason
        HAVING COUNT(*) >= ?
        ORDER BY rejected_count DESC
        LIMIT 100
        """,
        (start_iso, end_iso, minimum_count),
    ).fetchall()
```

**Các điều kiện để đọc đúng:**
- `event_timestamp` trong ví dụ là **trusted canonical UTC timestamp** ở định dạng ISO có thể so sánh lexical theo contract; production nên dùng kiểu timestamp của DB/schema.
- Bảng đã chứa **canonical events đã dedup**, nếu không `COUNT(*)` đếm deliveries/log lines chứ không phải requests.
- `start_iso`/`end_iso` được validate đúng timestamp schema, còn values vẫn **parameterized**.
- `operation`/`reason` được tạo từ server-owned catalog, không là raw user strings.
- Nếu events được sampling, count có bias; dùng preaggregated counters khi cần volume chính xác.
- Query chạy bằng account có quyền đọc telemetry phù hợp; không cho public user truy cập metadata nguồn nhạy cảm.

**Ngay trong monitoring analytics cũng phải dùng SQL bind parameters.** Đây là một điểm giao nhau giữa chủ đề bài và phòng chống injection ở database layer.

## 30. Case study: report search có filter bị từ chối sau một bản phát hành

### 30.1. Bối cảnh

Một nền tảng đa tenant có endpoint:

```http
POST /api/reports/search
Content-Type: application/json
Authorization: Bearer ...
```

Request hợp lệ:

```json
{
  "status": "PAID",
  "sortBy": "created",
  "direction": "desc",
  "limit": 50
}
```

Server:
- Validate JSON types và enums.
- Allowlist `sortBy`/`direction`.
- Lấy tenant từ authenticated principal.
- Dùng SQL prepared statements cho values.
- Chỉ SELECT reporting views theo quyền.
- Đặt max result rows/timeouts.

API bắt đầu ghi `UNSUPPORTED_SORT_FIELD` từ nhiều requests.

### 30.2. Alert đầu tiên

```text
service: reporting-api
operation: reports.search
window: 5 minutes
attempts: 2,000
rejections: 900
ratio: 45%
reason: UNSUPPORTED_SORT_FIELD
alert: elevated rejections
```

Nếu chỉ nhìn số `900`, nhóm vận hành có thể nghĩ đang bị tấn công mạnh.

Nhưng triage cho thấy:
- Spike bắt đầu sau deployment `web-client-v4`.
- Phần lớn requests đến từ `web-client-v3`.
- Client cũ vẫn gửi `sortBy="lastUpdated"` trong khi server mới chỉ accept `"created"`/`"total"`.
- Sources phân bố trên nhiều tenants lâu năm.
- Không có spike `UNEXPECTED_PARSER_FAILURE` hay resource exfiltration signal.
- WAF không thấy tăng đáng kể những policy matches liên quan.

**Kết luận phù hợp:** nhiều khả năng là **client/server contract regression**, không đủ bằng chứng để gọi là injection attack. Hành động: khôi phục compatibility hoặc cập nhật client/schema, theo dõi rejection rate và tránh tự động khóa khách hàng.

### 30.3. Một cảnh báo khác

Trong cùng hệ thống, một nhóm anonymous requests liên tục:
- Dùng các sort/filter values ngoài allowlist.
- Thử nhiều operations khác nhau trong thời gian ngắn.
- Gây tăng `PATH_POLICY_DENIED` và `URL_DESTINATION_DENIED` tại những endpoint liên quan.
- Không có SDK version hợp lệ.
- Có một số unexpected parser failures ở một service khác.

Đây là **tín hiệu đáng điều tra** hơn, nhưng vẫn cần:
1. Correlate bằng trusted source/request metadata.
2. Kiểm tra false positives (QA/pentest được ủy quyền, misconfiguration, fuzzing nội bộ).
3. Review parser failures và SQL construction ở service khác.
4. Xác định có quyền nào bị vượt và data nào bị đọc hay không.
5. Giới hạn nguồn theo risk/TTL, không block cả NAT/shared IP bừa bãi.
6. Fix root cause nếu injection thực sự tồn tại.

### 30.4. Mô hình luồng phản ứng

```mermaid
flowchart TD
    A["Policy rejects input"] --> B["Canonical event: stable reason + request ID"]
    B --> C["Metrics + bounded stream state"]
    C --> D{"Threshold + context?"}
    D -->|"Không"| E["Observe baseline"]
    D -->|"Có"| F["Correlate deploy/client/WAF/parser"]
    F --> G{"Likely cause?"}
    G -->|"Integration regression"| H["Fix SDK/schema/rollback"]
    G -->|"Suspected abuse"| I["Triage + scoped mitigation"]
    G -->|"Confirmed exploit"| J["Incident response + fix parser boundary"]
    K["Tenant-safe authz + SQL binding"] --- A
    L["Privacy-safe logs + TTL"] --- B
```

### 30.5. Điều không được quên

Một repeated rejected-input alert **không bảo đảm những requests không bị từ chối là an toàn**. Nếu có SQL concatenation ở query khác, một input trông hoàn toàn hợp schema vẫn có thể khai thác. **Monitoring không thay prevention và security testing.**

## 31. Kiểm thử thực thi: từ event đến cảnh báo

Một chương trình detection có thể có unit tests cho bộ đếm nhưng vẫn đếm sai toàn hệ thống. Cần kiểm thử qua các tầng.

### 31.1. Unit tests của event taxonomy

Kiểm tra:
- Mã reason unknown chuyển thành fallback hữu hạn.
- Input chứa control characters không đi vào metric labels.
- Operation là route ID trusted, không phải URL path có ID động.
- `accepted` có reason `NONE`.
- `rejected` không bị ghi thành `failed`.
- `WAF monitor-only` không bị đếm thành request blocked.
- Field count nhiều không làm đếm request nhiều lần.
- Không ghi raw password/token/body.

### 31.2. Unit tests detector và thresholds

Ngoài tests ở mục 14:
- Exact threshold: bằng ngưỡng, ngay dưới, ngay trên.
- Window edges: t=0, t=59.999, t=60.0 với window 60.
- Rejection ratio: 8/10, 9/10, 1/1 và denominator 0 trong aggregator.
- Source separation: hai principals chung NAT/IP không bị nhập nhằng.
- Lỗi time/event order.
- Duplicate event IDs.
- High-cardinality keys và cap behavior.
- Long key strings, Unicode hoặc invalid identifiers.
- Clock changes/late arrivals khi dùng event-time.
- Recovery sau detector restart/Redis failover.

### 31.3. Integration tests qua gateway + app

Tạo requests có kiểm soát trên test environment:
1. Request hợp lệ → input accepted metric tăng một lần.
2. Invalid enum → canonical reject reason và HTTP response code đúng.
3. WAF block tại edge → không bị đếm thành app request accepted.
4. WAF monitor-only match → metric match tăng nhưng `blocked requests` không tăng.
5. Một request có nhiều invalid fields → 1 rejected request và rule count riêng.
6. Retry cùng request qua network → đếm attempts theo định nghĩa, không trùng event delivery.
7. App exception 500 → internal failure signal, không tự thành validation rejection.
8. Logged event không chứa raw form secret hoặc request body.
9. Correlation WAF/gateway/app không tính triple.
10. Telemetry sink unavailable → app vẫn giữ validation/authz policy.
11. Multi-region events → state/window/bucket behavior đúng với system design.
12. Alert khi vượt ngưỡng, không auto-block khi chỉ có low-confidence signal.

### 31.4. Test traffic hợp lệ tránh false positives

Đây là phần thường bị thiếu. Test phải tạo:
- SDK cũ gửi field không còn được hỗ trợ.
- Client retry storm sau lỗi network.
- Batch import với nhiều invalid rows.
- Thao tác người dùng nhập sai form nhiều lần.
- Nhiều users chung NAT egress.
- QA/security test đã được ủy quyền và có tag nội bộ.
- Deployment thay validation schema.
- Public API docs có ví dụ cũ.

Kiểm tra hệ thống có phát hiện nhưng **không tự chặn quá mức**. Có mechanism để review/tune false positives mà không lộ cách bypass enforcement.

### 31.5. Test resource budgets khi bị flood

Trong stress test:
- Giới hạn cardinality của metrics.
- Giới hạn Redis key/state count.
- Queue backpressure và exporter lag.
- Event size/rate caps.
- Memory/CPU của collector/detector.
- Không có stack traces/raw payload bắn liên tục ra logs.
- No security bypass khi telemetry fails.
- Rollback/TTL của các action tự động.

**Một detector không chịu nổi rejection flood sẽ thất bại đúng lúc cần dùng nhất.**

## 32. Đánh giá chất lượng detection sau vận hành

Chất lượng không chỉ là “đã cảnh báo bao nhiêu lần”:

| Chỉ số | Cách hiểu | Cẩn trọng |
| --- | --- | --- |
| True positive investigations | Những case được xác nhận relevant | Cần ground truth và review |
| False positive rate | Cảnh báo hóa ra legitimate | Một số case không đủ dữ liệu |
| Alert precision | Confirmed positive / reviewed alerts | Bias nếu chỉ review severity cao |
| Detection recall | Tỷ lệ attacks được phát hiện | Khó đo nếu không biết hết attacks |
| Time to triage | Thời gian bắt đầu điều tra | Không nên đánh đổi bằng quá nhiều alerts |
| Time to mitigation | Thời gian tới action phù hợp | Nên tính cả quality của action |
| Block collateral damage | Người dùng hợp lệ bị ảnh hưởng | Cần ưu tiên khi auto-block |
| Telemetry coverage | % traffic có canonical events | Thiếu coverage làm false negatives |
| Observability cost | Storage/series/CPU/alerts | Phải giới hạn chi phí |
| Rule drift | Những reasons mới không mapping | Tránh mất tín hiệu khi đổi schema |

### 32.1. Không coi tất cả alerts không được xác nhận là false positive

Có những case không đủ forensic data để kết luận. Nên có nhãn:
- Confirmed attack.
- Likely malicious.
- Likely benign integration/client issue.
- Confirmed benign.
- Unknown/insufficient evidence.

Gắn ground truth từ security review, bug tickets, deployment timeline và authorized test campaigns khi có. **Không dùng phản ứng chặn của detector làm bằng chứng rằng detector đã đúng**.

### 32.2. Tune thresholds theo dữ liệu và tác động

Trước khi auto-enforce:
- Chạy monitor-only/shadow mode.
- Xem distribution của legitimate clients.
- Đánh giá false-positive blast radius (đặc biệt NAT, paid partners).
- Xác định TTL/review process.
- Kiểm tra response logic, proxy behavior và performance.
- Roll out dần theo nhóm nhỏ nếu phù hợp.
- Có khả năng emergency rollback.

Không công bố một ngưỡng cứng duy nhất cho mọi API như “10 rejects trong một phút là chắc chắn tấn công”. Ngưỡng phải có evidence và được review.

## 33. Runbook ngắn: khi nào cần xử lý khẩn cấp?

### 33.1. Mức điều tra thông thường

Tín hiệu:
- Tăng validation rejections ở một field/SDK.
- Không có parser 5xx hoặc data access anomalies.
- Nhiều legitimate users bị ảnh hưởng.

Hành động:
1. Kiểm tra release và schema versions.
2. Liên hệ team sở hữu endpoint.
3. Đánh giá rollback/fix.
4. Ghi chú vào dashboard để giảm báo động sai.
5. Theo dõi recovery.

### 33.2. Mức security triage ưu tiên

Tín hiệu:
- Nhiều sensitive policy denials.
- Đa dạng operations không khớp client workflow.
- Bursts cao hoặc distributed low-and-slow patterns.
- Một số 5xx unexpected parser/query failures.

Hành động:
1. Correlate safe telemetry theo trusted IDs.
2. Kiểm tra parser boundary có bug không.
3. Tăng safeguards ở endpoint có rủi ro, scoped theo principal/operation.
4. Điều tra data exposure/side effects/DB permission.
5. Tạo incident nếu xác nhận impact hoặc có dấu hiệu mạnh.
6. Bảo toàn bằng chứng phù hợp retention/IR policy.

### 33.3. Mức incident

Tín hiệu:
- Xác nhận injection thành công.
- Dữ liệu bị đọc ngoài quyền.
- Hành động trái phép hoặc service compromise.
- Availability bị ảnh hưởng đáng kể.

Hành động:
1. Kích hoạt incident response process.
2. Contain theo blast radius, không làm mất bằng chứng không cần thiết.
3. Vá/loại bỏ đường injection, disable endpoint nếu cần.
4. Kiểm tra authorization, least privilege, output encoding và downstream sinks.
5. Rotate credentials khi có nguy cơ lộ.
6. Đánh giá ảnh hưởng dữ liệu, logs, backups và tenants.
7. Deploy regression tests và xác minh recovery.
8. Post-incident review về detection gap và false positives.

**Repeated rejected input là tín hiệu đầu vào cho điều tra, không phải bằng chứng đủ để kết luận sự cố đã xảy ra.**

## 34. Anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Cách thay thế |
| --- | --- | --- |
| Gọi mọi HTTP 4xx là injection | 4xx có nhiều nguyên nhân | Semantic reason taxonomy |
| Đếm WAF + gateway + app thành ba attempts | Trùng một request | Canonical event + correlation |
| Xem 500 SQL error là “rejected safely” | Có thể là parser bug | Separate unexpected failure alert |
| Dùng raw exception message làm reason label | Rò dữ liệu/cardinality | Server-owned reason constants |
| Label metric bằng IP/user/email | Series explosion/privacy | Low-cardinality metrics; logs có quyền |
| Tin client `X-Forwarded-For` | Spoof source key | Trusted proxy configuration |
| Chặn IP chung NAT sau vài lỗi | Collateral damage | Principal/API-key scope và review |
| Alert dựa vào ratio 100% của 1/1 | Sample quá nhỏ | Minimum attempts và volume |
| Chỉ dùng count, bỏ denominator | Volume cao có thể bình thường | Count + ratio + baseline |
| Một threshold cho mọi endpoint | Workload khác nhau | Per-operation policy |
| Chỉ dùng 1 phút window | Bỏ low-and-slow probes | Short + long windows |
| Giữ mọi request raw payload | Privacy/security/log DoS | Safe metadata + bounded collection |
| Hash raw tokens không có secret | Dễ đoán/dictionary risk | Tránh hash payload, hoặc HMAC khi cần |
| Đếm logs đã sampled như count thật | Bias volume | Counters/preaggregates |
| Dùng Redis key không TTL | Memory leak | Atomic TTL và eviction policy |
| Dùng single-process counter cho distributed cluster | Không thấy tổng traffic | Shared aggregation/stream |
| Tạo blocking logger trong request path | Telemetry gây latency/DoS | Async bounded pipeline |
| Auto-block mọi spike sau release | Client regression | Deploy correlation và triage |
| Tarpit sleep dài trong worker | Exhaust connections | Gateway throttling/admission |
| Response tiết lộ rule threshold | Detection oracle | Generic safe public code |
| Đưa raw payload vào LLM triage có tools | Prompt injection/secret leak | Sanitized metadata, limited tools |
| Chỉ có WAF nên bỏ prepared SQL | Prevention vẫn cần | Bind + typed builders + authz |
| Monitoring thay privacy/access control | Dữ liệu vẫn có thể lộ | Data governance + ACL |
| Không test false-positive cases | Khóa user hợp lệ | Benign traffic integration tests |
| Không có response rollback/TTL | Chặn kéo dài | Scoped, reversible mitigation |
| Mất metrics coi như không có attacks | Telemetry có thể down | Coverage/ingest lag checks |
| Alert storm tạo ticket vô hạn | Tốn nhân lực, trôi sự cố | Grouping, dedup, cooldown |

## 35. Checklist code review và vận hành

1. **Định nghĩa:** đâu là `rejected input`, đâu là auth denial, quota và internal failure?
2. **Schema:** canonical event có version và stable reason codes chưa?
3. **Boundary:** biết WAF/gateway/app/DB nào tạo event không?
4. **Action:** phân biệt block, challenge, monitor-only và failure?
5. **Count:** mỗi logical request bị từ chối được đếm một lần ở canonical counter?
6. **Dedupe:** event delivery retries có gây double count không?
7. **Correlation:** request ID do trusted ingress quản lý?
8. **Route:** operation label là template/code-owned, không raw path?
9. **Labels:** metric dimensions có cardinality hữu hạn?
10. **PII:** không log raw body, password, tokens hoặc queries?
11. **IP:** có trusted proxy configuration và xử lý NAT/shared IP?
12. **Principals:** aggregation keys có đến từ trusted auth context?
13. **Tenant:** source/tenant IDs có được pseudonymize/bảo vệ theo policy?
14. **Fingerprint:** có tránh plain hash low-entropy secrets?
15. **Metrics:** có rejected count, attempted count, ratio, reasons và failure signals?
16. **Window:** có short/long windows theo workload?
17. **Denominator:** ratio dùng cùng scope/time và minimum sample?
18. **Baselines:** so theo deployment, SDK, business cycles và traffic patterns?
19. **Errors:** 5xx/parser failures có alert riêng, không lẫn với rejected?
20. **WAF:** rule match có bị hiểu nhầm thành successful block?
21. **Sampling:** log sampling không làm sai volume estimate?
22. **Retention:** TTL, retention, access and audit cho security telemetry?
23. **Metrics exporter:** có coverage/lag/drop monitoring không?
24. **Store limits:** Redis state keys, event size, queue, collector memory có cap?
25. **Distributed:** counts cross-pod/region đúng semantics?
26. **Late events:** ingest-time/event-time policy và clock assumptions rõ?
27. **Alerts:** thresholds có minimum counts, ratios và false-positive evidence?
28. **Rule ownership:** security/platform/product team nào sở hữu?
29. **Client regressions:** có kiểm tra SDK/deploy/feature flag trước block?
30. **Automation:** risk score có giải thích được và không kết luận chắc khi thiếu bằng chứng?
31. **Response:** block/throttle có scope/TTL/rollback/appeal?
32. **Public errors:** response không lộ detection rules hoặc internal parser detail?
33. **Authorization:** monitoring không thay principal/resource/tenant ACL?
34. **SQL/NoSQL:** queries vẫn bind/typed/allowlist?
35. **OS/XPath/template:** sink APIs an toàn ở từng parser?
36. **Output encoding:** payload đã đi vào HTML/log/ticket/LLM có được đối xử là data?
37. **Tests:** positive, negative, threshold boundaries, ratio, duplicate, latency?
38. **False positives:** có test shared NAT/SDK cũ/batch import/retry storm?
39. **Failure mode:** telemetry down không bỏ qua mandatory security controls?
40. **Review:** có ghi incident/false-positive outcomes để tune rules?
41. **Capacity:** monitoring pipeline chịu được rejection flood theo SLO?
42. **Operations:** có runbook, owner, dashboard và on-call routing?
43. **Privacy compliance:** mục đích thu thập và retention được phê duyệt?
44. **Versioning:** metric/reason rename có migration và contract tests?
45. **Evidence:** đã phân biệt suspicious pattern với confirmed exploit?

**Một rule “chặn sau N lỗi” không đủ để gọi là monitoring chống injection có chất lượng.** Phải biết những lỗi nào được đếm, ai bị ảnh hưởng, cách suy diễn ngữ cảnh và điều gì xảy ra khi detector sai hoặc unavailable.

## 36. Câu hỏi tự đánh giá

1. Repeated rejected input khác một rejected request ở điểm nào?
2. Vì sao nhiều lỗi 400/422 không tự chứng minh đang có SQL injection?
3. Một SDK cũ gây 1000 validation errors có thể trông giống tấn công như thế nào?
4. `WAF_POLICY_MATCH` khi WAF monitor-only có là request bị chặn không?
5. Tại sao một SQL parser exception 500 không nên coi là validation rejection?
6. Một request có ba invalid fields nên đếm bao nhiêu rejected requests?
7. Tại sao correlation giữa edge/gateway/app cần trusted request ID?
8. Nếu client tự cung cấp `X-Request-ID` và `X-Forwarded-For`, rủi ro gì có thể xuất hiện?
9. Một public IP có đại diện chắc chắn cho một user không?
10. IPv6 temporary addresses ảnh hưởng per-IP counting thế nào?
11. Vì sao nên dùng principal/API key context cho authenticated traffic?
12. Mã reason khác raw exception message ở đâu?
13. Tại sao không đưa IP/email/request ID vào Prometheus labels?
14. Structured logging có tự giải quyết được PII leakage không?
15. Khi log đã được sample, số log lines có còn là chính xác rejected count không?
16. Rejection count và rejection ratio bổ sung nhau thế nào?
17. Vì sao 1/1 = 100% không đủ làm alert severity cao?
18. Fixed window có edge artifact nào?
19. Sliding window có chi phí bộ nhớ như thế nào?
20. Vì sao in-process detector không đủ cho cross-pod traffic?
21. Redis `INCR` mà không gắn TTL atomic có rủi ro gì?
22. Khi metrics/Redis down, validation và authorization có nên bị bỏ qua không?
23. Tại sao monitor-only signal và enforcing rate limit phải được phân biệt?
24. Một `429` có chắc chắn phản ánh malicious input không?
25. Khi nào nên kiểm tra SDK/deployment timeline trước khi rate-limit?
26. Một user chung NAT với nhiều người khác có thể bị chặn nhầm ra sao?
27. Low-and-slow probing khó phát hiện bằng five-minute IP threshold vì sao?
28. Tại sao cần tách `unexpected_parser_failures_total`?
29. Có nên log raw payload để tìm các payload injection phổ biến không?
30. Vì sao plain hash của token/email không chắc bảo vệ privacy?
31. Monitoring có thể bị log/metric injection bằng cách nào?
32. Dùng LLM có tools để phân tích raw attacker request mang rủi ro gì?
33. Rejection events thuộc GraphQL query cost có cùng nghĩa với SQL injection không?
34. Tại sao số lần bị từ chối không chứng minh những requests được chấp nhận là an toàn?
35. Một progressive response cần TTL và rollback vì sao?
36. Rate limiting và alert detection có những mục tiêu khác nhau nào?
37. Bạn sẽ kiểm tra những gì khi rejection spike ngay sau deployment?
38. Một alert có 100 rejected requests nhưng không có attempted denominator có hạn chế gì?
39. PromQL `increase` counter khác đếm từng event trong audit log thế nào?
40. Một phản hồi public nên công bố nội bộ rule ID/threshold đến mức nào?
41. Kiểm thử false positive nào quan trọng đối với partner API?
42. Làm sao ngăn rejection flood phá observability pipeline?
43. Khi nào repeated rejected input có thể cần kích hoạt incident response?
44. Những preventive controls nào phải còn dù monitoring hoạt động tốt?
45. Dữ liệu nào bạn cần để phân biệt suspicious probing với confirmed exploit?

## 37. Tổng kết

**Repeated rejected input** là một **tín hiệu giám sát hành vi**: nhiều requests bị policy từ chối theo nguồn, operation hoặc reason trong một khoảng thời gian có thể phản ánh thăm dò injection, automation abuse **hoặc** sự cố client/SDK và business workflow. Vì vậy cần thiết kế event schema và detection pipeline đủ rõ để phân biệt **rejected**, **detected/monitor-only**, **rate-limited** và **unexpected failed**.

Một hệ thống đáng tin nên dùng **stable reason codes**, **trusted identities**, **canonical request-level correlation**, low-cardinality metrics và privacy-safe structured events. Khi phát hiện, kết hợp **count + ratio + minimum sample + baselines + diverse signals** và phân tích theo short/long windows; tuyệt đối không suy chắc attacker identity chỉ từ một IP hoặc một 4xx spike. Prometheus/PromQL phù hợp đo tổng hợp theo service/operation; per-principal investigations nên nằm trong analytics store có TTL, phân quyền và retention rõ. Khi dùng distributed counters, cần atomicity, expiry, load limits và failure policy.

Phản ứng nên **tỷ lệ thuận và có thể đảo ngược**: quan sát, cảnh báo, triage, giảm tốc độ, challenge hoặc tạm giới hạn theo scope/TTL. Kiểm tra deployment/SDK/batch jobs để tránh false positives; đừng auto-block hàng loạt vì một validation schema regression. Đồng thời, không log raw payload/credentials, không biến dữ liệu tấn công thành metric labels hoặc prompt có quyền gọi tools.

Quan trọng nhất, **monitoring không phải một hình thức parameterization hoặc authorization**. Input validation, prepared SQL/typed NoSQL filters, safe OS argv, XPath variable binding, template controls, output encoding, least privilege và resource budgets vẫn phải bảo vệ ứng dụng ngay cả khi detector không có dữ liệu hoặc bỏ lỡ tín hiệu.

**Câu hỏi code review cốt lõi:** “Chúng ta đang phát hiện **những request nào thực sự bị từ chối**, bằng **tín hiệu đủ tin cậy và không làm lộ dữ liệu**, hay chỉ đang đếm lỗi HTTP rồi chặn người dùng — và nếu monitoring sai hoặc ngừng hoạt động, các ranh giới chống injection vẫn có được cưỡng chế không?”




