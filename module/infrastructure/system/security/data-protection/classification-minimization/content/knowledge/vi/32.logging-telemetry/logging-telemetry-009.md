# Debug logging control – Kiểm soát nhật ký gỡ lỗi mà không làm lộ dữ liệu

**Debug logging control** là tập hợp quy tắc và cơ chế kỹ thuật nhằm quyết định **khi nào được ghi log gỡ lỗi, ghi những trường nào, ở mức chi tiết nào, ai được bật/tắt, log được chuyển đến đâu và tồn tại bao lâu**. Trọng tâm không phải tắt mọi thông tin phục vụ điều tra, mà là duy trì **khả năng chẩn đoán cần thiết với mức dữ liệu thấp nhất**, kể cả khi hệ thống gặp lỗi, một kỹ sư bật DEBUG khẩn cấp hoặc một thư viện bên thứ ba tự ghi request/response.

Ví dụ, để điều tra lỗi timeout khi gọi dịch vụ giao hàng, đội vận hành cần biết **route template, dependency, mã kết quả, thời gian, retry attempt và correlationRef**. Họ thường không cần **địa chỉ người nhận, số điện thoại, nội dung đơn hàng, Authorization header, cookie hoặc toàn bộ HTTP body**. Nếu chỉ bật DEBUG cho HTTP client và ghi nguyên request, log tập trung có thể biến thành một **bản sao dữ liệu nhạy cảm** tồn tại lâu hơn cả bản nghiệp vụ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Logging và telemetry**, bài này kết nối **kiểm kê, phân loại nhạy cảm, tối thiểu hóa thu thập/xử lý/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử**. Mục tiêu là bảo đảm logging hỗ trợ vận hành nhưng không phá vỡ giới hạn **mục đích, quyền truy cập và vòng đời** của dữ liệu nguồn.

> **Nguyên tắc trung tâm:** chỉ bật debug khi có nhu cầu cụ thể; **giới hạn phạm vi, thời gian, người sử dụng và trường dữ liệu ngay tại nguồn**; cho phép tăng chi tiết về **trạng thái kỹ thuật**, không tự cho phép tăng mức lộ **nội dung nhạy cảm**. Kết quả log phải có owner, label, retention, kiểm soát người nhận và bằng chứng cấu hình đang thực sự hiệu lực.

## 1. Vì sao debug logging là rủi ro của data protection?

Logging thường được cấu hình như một chức năng kỹ thuật, nhưng một sự kiện log có thể chứa dữ liệu được liên kết trực tiếp/gián tiếp với cá nhân, bí mật xác thực và nội dung nghiệp vụ. Một khi log được đẩy tới **collector, SIEM, tracing backend, nhà cung cấp observability, dashboard, ticket và export**, dữ liệu đã đi qua nhiều ranh giới khác với hệ thống nguồn.

| Hành vi | Rủi ro cụ thể |
| --- | --- |
| Ghi toàn bộ HTTP request/response khi DEBUG | PII, credentials, cookies, thẻ giao dịch hoặc dữ liệu người thứ ba vào log. |
| In trực tiếp đối tượng Customer/Order qua toString | DTO/entity chứa field không cần cho lỗi hiện tại. |
| Log query string đầy đủ | URL có thể chứa token, email, số điện thoại hoặc tìm kiếm riêng tư. |
| Bật SQL bind parameter logging | Giá trị từng tham số, kể cả PII hoặc secrets, đi vào log. |
| Ghi exception.getMessage không kiểm soát | Thư viện có thể nhúng input hoặc response từ hệ thống khác. |
| Log content từ AI prompt, tool inputs, retrieval results | Chuyển tài liệu nhạy cảm sang telemetry/vendor. |
| Bật DEBUG toàn hệ thống không giới hạn thời gian | Số lượng bản sao dữ liệu và chi phí tăng mạnh. |
| Dùng correlation ID bằng email/phone | Identifier theo dõi được cá nhân giữa nhiều dịch vụ. |
| Cho mọi developer xem log production | Mở rộng recipient ngoài nhu cầu hỗ trợ được giao. |
| Giữ log mãi để điều tra tương lai | Mâu thuẫn data minimization/retention và tăng rủi ro sau sự cố. |

**Encryption at rest không hợp thức hóa việc log dữ liệu thừa.** Người có quyền đọc dashboard hoặc decrypt tập log vẫn có thể thấy plaintext; dữ liệu có thể còn trong backups hoặc exports sau khi record tại hệ thống nguồn đã bị xóa.

## 2. Phân biệt log gỡ lỗi, log vận hành, audit và telemetry

Không phải mọi dữ liệu quan sát đều phục vụ cùng một mục đích hay có cùng thời hạn lưu.

| Loại | Mục đích | Ví dụ thông tin tối thiểu | Không nên mặc định chứa |
| --- | --- | --- | --- |
| **Operational log** | Chẩn đoán service và xử lý lỗi | Error code, service, route template, dependency, duration | Payload khách hàng, token, full URL. |
| **Debug log** | Phân tích một điều kiện kỹ thuật cụ thể | State transition, branch, retry count, sanitized metadata | Toàn bộ object/request vì bật DEBUG. |
| **Security audit** | Bằng chứng hành động bảo mật/quyền | ActorRef, action, resourceRef, outcome, policyRef | Password, access token, raw body. |
| **Application audit** | Truy vết quyết định nghiệp vụ có thẩm quyền | EventRef, decisionRef, revision, reasonCode | Snapshot đầy đủ mọi field trước/sau. |
| **Metric** | Đếm, phân bố và đánh giá hiệu năng | Request count, latency, error rate | Subject identifier trong nhãn metric. |
| **Distributed trace** | Theo dõi đường đi request qua service | Trace ID, span ID, service, route, status | PII trong baggage/span attributes. |
| **Crash/core dump** | Điều tra lỗi bộ nhớ hoặc process | Artifact được kiểm soát riêng | Mặc định phát hành ra log thông thường. |
| **Access log** | Quan sát truy cập tại gateway/load balancer | Route, status, bytes, duration, trusted actor class | Query strings, raw headers, full payload. |

Security audit thường cần **tính toàn vẹn, kiểm soát truy cập và retention riêng**, không nên bị xóa theo cách vô tình khi tắt DEBUG. Ngược lại, lấy nghĩa vụ giữ audit làm lý do **giữ vô hạn request payload trong debug log** là nhầm mục đích.

## 3. Mục tiêu thiết kế: hữu ích cho sự cố nhưng ít dữ liệu nhất

Một cấu hình debug hiệu quả cần trả lời được **điều gì xảy ra, ở đâu, lúc nào, vì sao quyết định kỹ thuật rẽ nhánh và ai có trách nhiệm xử lý**, nhưng không đòi hỏi tiết lộ toàn bộ dữ liệu nguồn.

### Sáu chiều tối thiểu hóa khi logging

| Chiều | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Fields** | Những key nào thật sự cần? | Ghi errorCode và upstreamName, không ghi customerProfile. |
| **Granularity** | Cần giá trị thật hay trạng thái/tổng? | Ghi paymentTokenPresent=true, không ghi paymentToken. |
| **Population** | Có cần mọi request/tenant? | Chỉ các workflow có sự cố và được phép, không dump toàn bộ hệ thống. |
| **Frequency/sample** | Có cần từng event? | Dùng sampling có kiểm soát cho DEBUG volume cao. |
| **Duration** | Cần bật và giữ trong bao lâu? | Time-boxed debug activation + log TTL riêng. |
| **Recipients/copies** | Những ai và hệ thống nào cần xem? | Restricted incident dashboard, không tự gửi tới mọi vendor. |

**Sampling không thay masking:** nếu 1% mẫu chứa raw secrets, vẫn có rò rỉ. **Redaction không thay purpose/authorization:** một dữ liệu đã được che vẫn có thể chứa các quasi-identifiers đủ liên kết tới cá nhân.

## 4. Data inventory dành riêng cho đường logging

Data map phải bao gồm **điểm phát log, trung gian, nơi lưu, người nhận, bản sao và thời hạn**, không chỉ tên bảng nghiệp vụ.

~~~mermaid
flowchart LR
    A["Application, SDK, gateway, worker"] --> B["In-process event allowlist"]
    B --> C["Redaction, size cap, log-level policy"]
    C --> D["Collector / agent"]
    D --> E["Processor / routing and sampling"]
    E --> F["Restricted log store / SIEM"]
    F --> G["Dashboard, on-call, approved investigator"]
    E --> H["Vendor / regional sink if approved"]
    F --> I["Archive / backup / export"]
    I --> J["Retention and disposition verification"]
    X["Trusted policy and schema registry"] --> B
    X --> D
    X --> E
~~~

### Inventory từng điểm phát

| Producer | Dữ liệu có thể bị ghi | Nơi cần kiểm tra |
| --- | --- | --- |
| HTTP controller/filter/interceptor | Body, headers, query, cookies, user/tenant | Framework middleware và custom request logging. |
| HTTP client SDK | Full upstream request/response | Wire logger, interceptor, retry/circuit breaker. |
| ORM/database driver | SQL text và bound values | Hibernate/JDBC log levels, slow query logs, DB audit. |
| Authentication/authorization middleware | JWT, session, security context, resource | Framework debug/trace mode, error handling. |
| Queue/event consumer | Message payload, headers, DLQ copy | Listener errors, serializer exceptions. |
| Background jobs/ETL | Import rows, file paths, batch samples | Job logs, workflow engine, data pipelines. |
| AI/LLM/RAG instrumentation | Prompt, tool args, retrieved docs, output | AI SDK, prompt tracing, observability exports. |
| Distributed tracing/metrics | URLs, baggage, attributes, labels | Instrumentation, collectors, dashboards. |
| Crash/error reporting | Stack, local variables, screenshots | Error SDK, dump uploaders, tickets. |
| Platform/edge | Access log, WAF payload samples, CDN URLs | Ingress controller, proxy, cloud security logs. |

**Chỉ sửa logger ở application không bảo đảm toàn đường an toàn.** Reverse proxy có thể đã ghi full URI, collector có thể giữ bản raw trước redaction, lỗi serialize có thể vào DLQ, hoặc một thư viện tự gửi dữ liệu tới vendor.

## 5. Classification của dữ liệu log và chính sách xử lý

**Một dòng log có thể nhạy cảm hơn từng trường dự kiến.** Ví dụ, route template không chứa PII, nhưng khi ghép với một customerRef ổn định, timestamp, IP và event sequence, log có thể làm lộ hành vi cá nhân.

| Trường/sự kiện | Category thường gặp | Hướng xử lý |
| --- | --- | --- |
| ErrorCode, serviceName, duration | Operational telemetry | Cho phép theo schema và retention phù hợp. |
| Route template | Technical metadata | Dùng mẫu route, không dùng full path chứa ID rõ. |
| Opaque correlationRef | Linkable metadata | Sinh ngẫu nhiên, tránh PII, hạn lưu và hạn truy cập. |
| TenantRef/actorRef | Identifiers có thể liên kết | Chỉ ghi khi cần audit/incident và đã được duyệt. |
| IP/User-Agent/deviceId | Network/device data có thể liên kết | Tối thiểu hóa, hạn chế địa chỉ đầy đủ nếu không cần. |
| Request/response body | UNKNOWN, có thể nhiều nhóm nhạy cảm | Mặc định không ghi. |
| Authorization/Cookie/Set-Cookie | Credentials/session secrets | Không bao giờ ghi giá trị. |
| Email/phone/address/identity document | Contact/ID sensitive | Không ghi raw trong debug logging thông thường. |
| Access token, API key, database password | Secret | Không log; nếu đã lộ cần ứng phó/rotate theo scope. |
| SQL parameters | Có thể chứa mọi category | Không bật bind-value logging trên dữ liệu production nhạy cảm. |
| Prompt, embeddings, retrieved text | AI/user content, có thể PII | Không capture raw theo mặc định; xét purpose/vendor. |

**Label minh họa chỉ là ví dụ.** Cần dùng label vocabulary, data category và policy được tổ chức phê duyệt. Một event chứa trường chưa biết phải được xử lý theo **protection floor an toàn**; không coi unknown tự bằng PUBLIC.

## 6. Log level: DEBUG và TRACE không phải giấy phép ghi payload

Các mức thông dụng gồm ERROR, WARN, INFO, DEBUG và TRACE, nhưng ý nghĩa chi tiết tùy logger/library. **Mức log quyết định tập sự kiện được phát; nó không tự kiểm duyệt giá trị trong sự kiện.**

| Mức | Sử dụng phù hợp | Lưu ý |
| --- | --- | --- |
| **ERROR** | Lỗi chưa xử lý hoặc thao tác thất bại nghiêm trọng | Exception message/stack vẫn có thể chứa dữ liệu nhạy cảm. |
| **WARN** | Hành vi bất thường, retry, degraded dependency | Không tự log full object để giải thích cảnh báo. |
| **INFO** | State change quan trọng, startup, controlled audit references | Không dùng log làm kho lịch sử hồ sơ cá nhân. |
| **DEBUG** | Nhánh xử lý, retry reason, sanitized metadata | Chỉ bật có mục đích, phạm vi hẹp, thời hạn. |
| **TRACE** | Điều tra flow cực chi tiết theo logger an toàn | Không bật tràn lan trong production; có thể volume rất cao. |
| **OFF** | Ngăn logger thông thường phát log | Không thay thế kiểm soát audit/error SDK/agent khác. |

### Production-safe defaults

- Root log level chỉ đủ để vận hành thông thường, thường là **INFO hoặc WARN** theo SLO/observability đã duyệt.
- Những logger có nguy cơ **in body, HTTP wire payload, SQL bind values, token hoặc security context** được disable/restrict độc lập.
- DEBUG/TRACE chỉ mở cho **logger names và context đã review**, không tự mở toàn root/package lớn.
- Hiệu lực **ở runtime và mọi instance** cần được kiểm chứng; cập nhật một pod không có nghĩa cả cluster cùng được kiểm soát.
- Audit logs thiết yếu được **thiết kế độc lập với debug toggles**, không bị mất khi giảm verbosity.

**Mức DEBUG không tự xấu.** Một logger DEBUG chỉ phát reasonCode, queueDepth và retryAttempt có thể hữu ích và an toàn; một logger ERROR in raw request body vẫn là rò rỉ. Quyết định phải dựa trên **event schema, nguồn dữ liệu, đường vận chuyển và người nhận**, không chỉ tên mức.

## 7. Structured logging và allowlist thay cho serialize toàn object

**Structured logging** dùng một schema có key/value được kiểm soát, giúp search và kiểm thử dễ hơn log text tùy ý. Nhưng nếu dùng structured logger để serialize toàn bộ CustomerEntity, dữ liệu thừa vẫn bị thu.

### Anti-pattern: log toàn bộ input

~~~java
// KHÔNG ÁP DỤNG: ví dụ minh họa hành vi nguy hiểm.
logger.debug("Submit order request={}", request);
logger.error("Failed to handle request={}", request, exception);
~~~

Các field mới được thêm vào DTO/entity có thể **tự xuất hiện trong log** qua toString, JSON serializer hoặc exception payload mà không qua review. Ngoài dữ liệu cá nhân, một bản ghi có thể chứa access credential hoặc ID của tenant khác.

### Event tối thiểu cho lỗi upstream

~~~json
{
  "event": "carrier_call_failed",
  "service": "delivery-service",
  "routeTemplate": "/orders/{orderRef}/shipment",
  "dependency": "carrier-gateway",
  "operation": "CREATE_SHIPMENT",
  "resultCode": "UPSTREAM_TIMEOUT",
  "retryAttempt": 2,
  "elapsedMs": 1830,
  "correlationRef": "corr-random-opaque-24"
}
~~~

Log này không cần tên, email, phone, địa chỉ, full URL hay response body của đối tác. Nếu cần theo dõi đúng đơn, **tham chiếu resource trong hệ thống có thẩm quyền** phải được quản trị theo role/purpose; không lặp lại raw identifier trong mọi log để tiện grep.

### Tiêu chí event tốt

1. **Event name và version** có nghĩa ổn định qua phiên bản phần mềm.
2. **Field allowlist** chỉ những gì phục vụ mục tiêu debug.
3. **Data types và kích thước giới hạn:** code, enum, số, boolean, opaque references.
4. **Mức nhạy cảm/phạm vi người nhận** được quản lý cho từng field.
5. **Không có trường objectDump, rawPayload, freeText bất kỳ** trong default schema.
6. **ReasonCode chuẩn hóa** thay exception text/response body tùy ý.
7. **Schema drift review** khi thêm trường mới, kể cả nested structures.
8. **Privacy tests** không chỉ kiểm tra JSON valid, còn kiểm tra dữ liệu không mong muốn.

## 8. Bắt buộc tối thiểu hóa trước khi phát log

Một biện pháp mạnh là **chỉ xây event từ những trường đã cho phép**, thay vì serialize toàn bộ object rồi cố xóa dữ liệu nhạy cảm bằng regex. Sau khi log bị phát ra, các bản copy trong memory buffer, agent, disk spool hoặc network exporter có thể đã tồn tại.

~~~mermaid
flowchart TD
    A["Request / business object"] --> B["Trusted log event builder"]
    P["Approved event schema & field classification"] --> B
    B --> C["Allowlist projection + fixed reason codes"]
    C --> D["Type/length/canonicalization validation"]
    D --> E["Sensitive field blocking / defense-in-depth redaction"]
    E --> F{"Event and debug policy permitted?"}
    F -->|No| G["Do not emit content"]
    F -->|Yes| H["Structured logger / appender"]
    H --> I["Collector, routing and approved sink"]
    I --> J["Scoped reader access and retention"]
~~~

### Vì sao thứ tự quan trọng?

**Projection trước serialization** giảm khả năng dữ liệu thừa rời khỏi request context. **Redaction tại collector** có thể là lớp phòng vệ bổ sung, nhưng nếu agent đã ghi raw input xuống local spool thì rủi ro không biến mất. **Quét nội dung** cũng không thay được field allowlist vì detector có thể bỏ sót tên riêng, free text đa ngôn ngữ hoặc một secret mới.

### Cách xử lý dữ liệu không thuộc schema

Một library thay đổi version làm xuất hiện trường mới trong log payload. Thay vì tự cho qua, pipeline cần **reject/drop field, emit metadata-only violation count và review event contract**. Không dump giá trị nguyên văn vào log để giải thích “đã thấy field lạ gì”.

## 9. Correlation IDs, trace IDs và baggage

Distributed tracing giúp ghép hành trình request mà không cần đặt tên/email ở mọi service. Tuy nhiên **identifier và baggage cũng là dữ liệu**, có thể liên kết các hành vi với cá nhân.

| Thành phần | Cách dùng an toàn hơn |
| --- | --- |
| **correlationRef** | Opaque, được tạo hoặc xác minh theo quy tắc tin cậy, không dùng phone/email. |
| **traceId/spanId** | Định danh kỹ thuật phù hợp chuẩn tracing; không nhúng PII vào ID. |
| **routeTemplate** | Ghi /orders/{orderRef} thay full URI có ID/raw query. |
| **span attributes** | Allowlist theo semantic purpose, bỏ body/token/query. |
| **baggage** | Giữ cực ít; có thể được truyền qua trust boundary và tới bên thứ ba. |
| **tenantRef** | Chỉ dùng nếu cần vận hành/quyền và có scope; không coi là giá trị vô hại. |
| **userRef/sessionRef** | Tránh dùng rộng trong span nếu aggregate/opaque correlation đủ. |

### Nguy cơ inherited context

MDC/thread-local có thể bị **rò ngữ cảnh giữa các request** nếu không xóa trong finally, đặc biệt với thread pools. Async/reactive execution có thể làm mất hoặc trộn trace context nếu propagation không được cấu hình đúng. **CorrelationRef do client gửi cũng cần xác thực/normalize/giới hạn độ dài và ký tự**, nếu không có thể gây log injection hoặc phá cấu trúc log.

### Tracing không thay quyền dữ liệu

Người có thể tìm trace ID không tự có quyền tra hồ sơ khách hàng nguồn. Nếu điều tra cần drill-down vào SoR, phải qua **một action API/audit có quyền** thay vì viết toàn bộ nội dung nghiệp vụ vào span attributes.

## 10. HTTP request/response logging và ranh giới ingress

Log HTTP có thể xuất hiện ở API gateway, reverse proxy, WAF, Spring filters, servlet container, client SDK, service mesh và upstream provider. **Không chỉ log tại controller mới đáng lo.**

### Những trường nguy hiểm

| Thành phần | Rủi ro | Hướng thay thế |
| --- | --- | --- |
| Full request URI | Query string chứa token/PII | Route template, method, status, duration. |
| Headers | Authorization, Cookie, Set-Cookie, credentials | Chỉ allowlist các header kỹ thuật thực sự cần; không log giá trị nhạy cảm. |
| Request body | Hồ sơ người dùng, file, free text | Chỉ size/type/schemaVersion, business reasonCode. |
| Response body | PII trả cho client hoặc lỗi upstream | ResultCode, response class, bounded status. |
| Client IP | Có thể liên kết hoặc định vị gần đúng | Giới hạn nơi/mục đích cần, xét giảm độ chi tiết. |
| User-Agent | Có thể hỗ trợ fingerprinting | Version family/aggregate nếu đủ mục tiêu. |
| Path variables | Order/subject identifiers | Route template; reference hẹp ở event được duyệt. |
| Multipart filename | Có thể chứa tên/email/ID | File type/size, opaque uploadRef. |
| Error response | Framework có thể echo input/token | Standardized reason code, no raw. |

### Spring request-body logging

Những filter ghi full payload, request caching wrappers hoặc debug middleware phải được review đặc biệt. Ngay cả khi controller không log, **caching wrapper có thể giữ bytes trong memory và ghi chúng khi lỗi**. Với upload hoặc streaming, body có thể vượt kích thước dự kiến; không bật toàn bộ body capture để xử lý một lỗi timeout.

### Client-side HTTP wire logs

HTTP clients có chế độ **wire/body logging** ở các framework và SDK. Bật chế độ này có thể ghi cả outbound headers, JWT, request và upstream response. Trên production, ưu tiên instrumentation quanh **operation name, upstream status, retry count, elapsedMs và sanitized exception class**, không mở full wire dump.

## 11. Exception, stack traces và error reporting

Stack trace giúp biết call path nhưng **exception.getMessage và custom exception details** có thể chứa input, URL, SQL parameters, username, filesystem path hoặc response từ đối tác.

### Ví dụ không nên làm

~~~java
// KHÔNG ÁP DỤNG: thông điệp exception có thể chứa dữ liệu nhạy cảm.
logger.error("Failed user update: " + exception.getMessage());
logger.error("Request {} failed: {}", request, exception.toString());
~~~

### Bản ghi an toàn hơn

~~~json
{
  "event": "address_update_failed",
  "errorClass": "UpstreamDependencyTimeout",
  "reasonCode": "CARRIER_GATEWAY_TIMEOUT",
  "operation": "UPDATE_DELIVERY_ADDRESS",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "correlationRef": "corr-opaque-25",
  "retryable": true
}
~~~

### Stack trace được phép tới mức nào?

Nếu cần stack trace cho incident đã duyệt, hãy đánh giá **logger-specific risk**, có thể log **exception class và stack frames** vào sink có quyền hẹp, không tùy tiện in message/cause/suppressed exceptions chứa raw data. Stack trace nhiều framework gồm exception message ở dòng đầu; **không giả định truyền Throwable cho logger sẽ tự redaction**.

### Error trackers

Các SDK error reporting có thể tự đính kèm **breadcrumbs, request context, local variables, user information, screenshots hoặc session replay**. Kiểm tra cấu hình auto-capture và quy trình scrub **trước khi gửi**, không chỉ dashboard “hide field”. Khi người dùng báo lỗi, không khuyến khích họ gửi raw token hoặc ảnh giấy tờ vào ticket để điều tra nếu metadata đủ.

## 12. SQL, JDBC và ORM bind-parameter logging

Đội phát triển đôi khi bật SQL DEBUG để hiểu query chậm. Có khác biệt quan trọng giữa **query template** và **giá trị bind params**:

~~~sql
-- Query template dùng placeholders, không tiết lộ phone.
SELECT order_ref, delivery_status
FROM delivery_order
WHERE contact_ref = ? AND tenant_ref = ?;
~~~

Nếu logger in các giá trị thực gắn với placeholders, log có thể chứa **contact identifier, địa chỉ, token hoặc cả payload dạng JSON**. ORM còn có thể log entity state hoặc failed SQL với params tùy thư viện.

### Cách quan sát hiệu năng ít dữ liệu

| Mục tiêu | Ưu tiên |
| --- | --- |
| Phát hiện truy vấn chậm | Query fingerprint/template, elapsedMs, row count/plan phù hợp. |
| Theo dõi transaction lỗi | Error code, SQL state/class, retry attempt, connection pool metrics. |
| Xem query nào chạy nhiều | Query hash/template ở quyền được duyệt, count và latency histogram. |
| Debug mapping/schema | Static schema metadata hoặc synthetic DB test, không raw production values. |
| Điều tra deadlock | TransactionRef, lock/resource metadata tối thiểu và access giới hạn. |

**Cấu hình logger ORM phụ thuộc phiên bản thư viện.** Ví dụ Hibernate 6 có logger cho JDBC parameter binding khác Hibernate 5. Trước khi bật/cấm cần xác minh version và effective runtime config. Không coi tắt SHOW_SQL là đủ nếu driver, proxy hoặc APM đang thu bound values.

## 13. Authentication, authorization và security debug

Chế độ debug của security framework có thể giúp phân tích authentication/authorization, nhưng cũng có thể ghi **headers, session/cookie context, principal, claims, policy decisions hoặc chi tiết request**.

| Điều cần điều tra | Thông tin tối thiểu |
| --- | --- |
| Vì sao action bị DENY | ActorClass, action, resourceType, policyRef, reasonCode, correlationRef. |
| Token bị từ chối | Token validation reason (expired/invalid audience), không token string. |
| Login fail rate | Counts theo endpoint/time window, không password hay MFA secret. |
| Cross-tenant access | Trusted tenant binding comparison outcome, không dump profile cả hai bên. |
| Permission drift | Effective role/policy revision, approved decision và evidence. |
| Session invalidation | SessionRef opaque và reason; không Cookie/Set-Cookie. |

### Security audit khác DEBUG

Một sự kiện **permission changed** cần audit có integrity/provenance; nó không nên biến mất khi tắt DEBUG. Tuy nhiên **audit actor/resource refs** vẫn có thể là dữ liệu liên kết cá nhân: hạn quyền, purpose, retention, export và sự kiện correction phù hợp.

### Ngăn việc bật chế độ global debug vô tình

Một số framework có setting debug riêng ngoài logger level. Cần kiểm tra **cả cờ debug của framework, verbose logging của middleware, body capture của gateway và chính sách của SDK**, không chỉ một giá trị root=INFO. Cấu hình an toàn cần được test bằng synthetic request với token giả và dữ liệu nhạy cảm giả để xác minh không xuất hiện trong sink.

## 14. Event bus, message consumer và dead-letter queue

Logging ở asynchronous workers dễ rò dữ liệu vì thông điệp thường chứa **toàn bộ event hoặc record gốc**; lỗi deserialization, retry và DLQ có thể tạo thêm bản sao ngoài database chính.

| Nguồn | Anti-pattern | Event được giảm phạm vi |
| --- | --- | --- |
| Kafka/RabbitMQ listener | Log nguyên message khi parse fail | eventType, schemaVersion, errorCode, byteCount. |
| Retry processor | In payload cho mỗi attempt | eventRef, retryAttempt, backoffMs, reasonCode. |
| Dead-letter handler | Dump raw body vào console để debug | DLQ reference, producer, validation reason, expiryRef. |
| Batch importer | Log 20 records lỗi đầy đủ | sourceFileRef, failedCount, categoryCount và mẫu synthetic. |
| CDC consumer | Ghi before/after images | TableRef, operationType, sourceRevision, lag. |
| Scheduler | Log toàn configuration có credentials | JobRef, configVersion, state và sanitized error code. |

### Phân biệt payload tối thiểu và khả năng khắc phục lỗi

Để biết vì sao event bị từ chối, thường chỉ cần **schema version, required field paths (không có giá trị), reasonCode, producer version và eventRef**. Nếu thực sự phải kiểm tra nội dung một event nhạy cảm, sử dụng **nguồn có thẩm quyền và quyền truy cập điều tra hạn chế**, không sao chép payload tới một log dùng chung.

### Bản sao do retry tạo ra

Một message có thể được log ở producer, broker, consumer, DLQ và reprocessor. Khi source đã được correction/deletion, những nơi này có thể còn bản thô với TTL khác. **Debug logging control phải kiểm kê cả queue payload capture và DLQ**, không chỉ log line cuối.

## 15. SDK, thư viện bên thứ ba và quyền tự gửi telemetry

Một ứng dụng có thể tự viết logger an toàn nhưng vẫn rò dữ liệu qua **dependency instrumentation**, ví dụ HTTP body logger, analytics SDK, client error tracker, database proxy, APM agent, session replay hoặc hỗ trợ chẩn đoán của cloud provider.

### Checklist khi tích hợp SDK

1. SDK có **tự thu user ID, IP, headers, query string, body, screenshots, breadcrumbs** không?
2. Có flag **verbose/debug/wire logging** ở runtime, môi trường và mọi worker không?
3. Sanitization xảy ra **trước khi SDK tạo/đẩy payload** hay chỉ khi hiển thị UI?
4. Dữ liệu đi qua **region, vendor, subprocessor hoặc account** nào?
5. Có thể **disable từng field/capture mode**, không chỉ tắt toàn SDK?
6. Có default **sampling, log buffering, retry/spool**, và retention của spool?
7. Khi SDK fail, exception handler có dump raw data để “bảo đảm không mất lỗi” không?
8. SDK/config version nào đang chạy, đã được thử với synthetic canary chưa?
9. Cơ chế xóa/correction/retention có chạm các bản vendor giữ không?
10. Ai được quyền bật remote diagnostics, có approval và expiry không?

### Đừng tin vào “redacted in dashboard”

Một dashboard hiển thị **** thay giá trị không chứng minh **agent, vendor ingestion store, DLQ, archive hoặc export** chưa nhận plaintext. Cần xác minh **đường đi thực tế và thời điểm redaction**. Nếu vendor không hỗ trợ pre-ingest filtering đủ mạnh, không gửi các field nguồn tới vendor.

## 16. AI, LLM và RAG debug traces

Ứng dụng AI tạo thêm bề mặt logging: **system/user prompts, chat history, retrieved chunks, tool arguments/results, image attachments, audio transcripts, structured outputs, evaluation examples và model-provider responses**.

| Dữ liệu | Vì sao dễ nhạy cảm | Log thay thế |
| --- | --- | --- |
| User prompt | Có thể chứa PII, bí mật kinh doanh, dữ liệu người thứ ba | PromptTemplateRef, lengthBucket, contentCategory. |
| System instructions | Có thể chứa chính sách nội bộ hoặc secret bị nhúng sai | Template version/hash, không full text. |
| Tool input | Có order/customer/credential lookup params | ToolName, action, resultCode, approved resourceRef. |
| Retrieved context | RAG document có ACL và label | DocumentRef count, retrievalStatus, coverage; không raw chunks. |
| Model response | Có thể lặp lại dữ liệu nhạy cảm từ prompt/retrieval | Format validity, outcome enum, token usage. |
| Images/audio/video | Có thông tin định danh trong pixels/voice | MediaType, size, processing status và opaqueRef. |
| Embedding/vector logs | Có thể link dữ liệu người dùng hoặc rò thông tin | IndexRef, query class, latency, numberOfHits. |
| Agent execution trace | Multi-step tool outputs và secret-bearing errors | Step type, action decision, sanitized failureRef. |

### Ví dụ log một lần gọi AI

~~~json
{
  "event": "assistant_request_completed",
  "workflowRef": "ORDER_STATUS_SUMMARY",
  "promptTemplateRef": "order-status-template@3",
  "providerClass": "APPROVED_MODEL_PROVIDER",
  "toolInvocationCount": 2,
  "retrievedDocumentCount": 1,
  "inputTokenCount": 230,
  "outputTokenCount": 68,
  "formatValidation": "PASS",
  "resultCode": "COMPLETED",
  "correlationRef": "ai-corr-opaque-17"
}
~~~

Không ghi raw prompt, tool args, retrieved text hoặc model output chỉ để tính token usage. Nếu cần đánh giá chất lượng nội dung, phải thiết kế **evaluation dataset và purpose/recipient/retention** riêng; không âm thầm tái sử dụng toàn bộ production debug traces để training hoặc analytics.

### Prompt injection và log contamination

Nội dung người dùng hoặc retrieved document là **dữ liệu không đáng tin**. Nếu đưa nguyên văn vào logs, chuỗi có dấu xuống dòng, JSON/control chars hoặc text giả mạo mức độ ERROR có thể gây khó đọc hay phá log parsing. Log event builder phải dùng **field allowlist, escaping của encoder và giới hạn độ dài**, không ghép raw content thành dòng log.

## 17. Spring Boot: cấu hình log level mặc định có kiểm soát

Trong Spring Boot, logging level có thể được cấu hình theo **package/logger name**. Ví dụ YAML sau là **định hướng**, không phải chính sách hoàn chỉnh cho mọi phiên bản Spring Boot/Logback/Hibernate:

~~~yaml
logging:
  level:
    root: INFO
    com.example.delivery: INFO
    org.springframework.security: WARN
    org.springframework.web: INFO
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
    org.springframework.web.filter.CommonsRequestLoggingFilter: OFF

# Ví dụ không publish endpoint loggers ra HTTP management surface.
# Nếu tổ chức cho phép thay mức động, cần lớp xác thực và TTL riêng.
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

### Cách đọc cấu hình

- **Root INFO** là mức mặc định để tránh phát DEBUG ồ ạt; không ngăn một INFO logger ghi raw content.
- **Hibernate SQL/bind logger** phụ thuộc phiên bản ORM; cần kiểm thử hiệu lực và driver/proxy khác.
- **CommonsRequestLoggingFilter** chỉ là một đường có thể tạo payload log; chưa chắc được ứng dụng đăng ký; các filter khác vẫn có thể thu dữ liệu.
- **Actuator loggers endpoint** có thể hỗ trợ đổi mức runtime; ví dụ chỉ cho exposure health,info nhằm giảm bề mặt cấu hình qua HTTP. Không suy rằng mọi management interface khác đã được khóa.
- **Security logger ở WARN** không bảo đảm Spring Security debug flag hoặc custom auth filter đang tắt; kiểm tra các cấu hình độc lập.

**Không bật DEBUG toàn package lớn chỉ vì một method lỗi.** Nếu cần, tạo những **sự kiện debug an toàn được review** ở logger riêng, rồi time-box logger đó.

### Môi trường development và production

Development có thể dùng dữ liệu synthetic để phân tích sâu hơn, nhưng **đừng mang mặc định debug đầy đủ sang staging có production clone**. Mức độ an toàn của log dựa trên **loại dữ liệu thực** chứ không phải tên môi trường. CI artifacts, console output và test failure reports cũng có thể nằm ở nhà cung cấp khác.

## 18. Logback: appender và logger name cần được review

Ví dụ logic cấu hình Logback cho môi trường production:

~~~xml
<!-- logback-spring.xml: ví dụ tối giản, cần review encoder/sink thực tế -->
<configuration>
    <springProfile name="prod">
        <appender name="SAFE_STDOUT" class="ch.qos.logback.core.ConsoleAppender">
            <encoder>
                <pattern>%d{ISO8601} %-5level %logger{36} - %msg%n</pattern>
            </encoder>
        </appender>

        <logger name="org.hibernate.SQL" level="WARN"/>
        <logger name="org.hibernate.orm.jdbc.bind" level="OFF"/>
        <logger name="org.springframework.security" level="WARN"/>
        <logger name="com.example.delivery.safe-debug" level="INFO"/>

        <root level="INFO">
            <appender-ref ref="SAFE_STDOUT"/>
        </root>
    </springProfile>
</configuration>
~~~

**Quan trọng:** pattern ở trên **không redaction nội dung %msg**. Nó chỉ là ví dụ của cấu trúc logger/appender và phải kết hợp event builder allowlist. Dùng JSON encoder/structured logging khi phù hợp nhưng **không thêm toàn bộ MDC hoặc exception payload vô kiểm soát**. Tính tương thích Spring Profile, XML parser, classpath và backend logger cần được kiểm tra theo phiên bản đang vận hành.

### Logger hierarchy và additivity

Mức effective level có thể được kế thừa từ root/parent. Additivity/appender routing cũng có thể làm một event xuất hiện ở **nhiều sink**, trong đó một sink không có retention/ACL phù hợp. Khi bật/tắt DEBUG phải kiểm tra **effective logger level, appender fan-out, encoder format và log collector destinations**.

### Đừng đặt secret trong config

Không đưa API token của vendor observability vào logback XML hoặc log context có thể in ra. Dùng cơ chế secret management phù hợp; nếu config dump bị bật, đảm bảo không in secret values.

## 19. Java: structured safe event builder

Một cách giảm rủi ro là **không cấp API logger nhận raw request/entity** ở các code paths phổ biến; chỉ cho viết sự kiện với những trường đã kiểm soát kiểu và độ dài.

~~~java
package com.example.delivery.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DeliveryDebugEvents {
    private static final Logger LOG =
        LoggerFactory.getLogger("com.example.delivery.safe-debug");

    public enum ReasonCode {
        CARRIER_TIMEOUT,
        UPSTREAM_UNAVAILABLE,
        RETRY_BUDGET_EXHAUSTED
    }

    private DeliveryDebugEvents() {}

    public static void carrierFailure(
        ReasonCode reasonCode,
        int attempt,
        long elapsedMillis,
        String trustedCorrelationRef
    ) {
        if (!LOG.isDebugEnabled()) {
            return;
        }

        // Chỉ nhận trusted ID do hệ thống tạo; không truyền raw user input.
        String ref = boundedOpaqueReference(trustedCorrelationRef);
        int safeAttempt = Math.max(0, Math.min(attempt, 100));
        long safeDuration = Math.max(0L, Math.min(elapsedMillis, 3_600_000L));

        LOG.debug(
            "event=carrier_call_failed reason={} attempt={} elapsedMs={} correlationRef={}",
            reasonCode.name(), safeAttempt, safeDuration, ref
        );
    }

    private static String boundedOpaqueReference(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            return "unavailable";
        }
        return value;
    }
}
~~~

### Vì sao thiết kế này tốt hơn log toàn object?

**Enum ReasonCode** chặn arbitrary exception message, **số nguyên/độ dài có giới hạn** tránh payload bất ngờ và **logger chuyên biệt** có thể bật tạm. Tuy nhiên kiểm tra pattern cho correlationRef **không biến một ID do client chọn thành ID đáng tin**: nguồn phải được tạo hoặc xác thực bởi lớp có thẩm quyền. Trong production nên dùng event schema có version/encoder structured thay vì dựa hoàn toàn vào parsing text.

### Điều cần tránh trong Java

Không gọi LOG.debug với DTO, entity, HttpServletRequest/Response, JWT, Authorization, byte[] payload, Throwable chứa message chưa review hoặc bất cứ cấu trúc nào có thể tự thêm field nhạy cảm khi code tiến hóa. **Không ghi full object bằng toString trong helper** rồi tự tin rằng pattern regex ở downstream sẽ bắt hết.

## 20. Java: bắt lỗi và log metadata thay exception message

Một service có thể gói lỗi thành **reasonCode và correlationRef** trước khi phát sự kiện. Ví dụ:

~~~java
package com.example.delivery;

import com.example.delivery.observability.DeliveryDebugEvents;
import com.example.delivery.observability.DeliveryDebugEvents.ReasonCode;

public final class CarrierCallHandler {
    public void onCarrierTimeout(String trustedCorrelationRef,
                                 int retryAttempt,
                                 long elapsedMillis) {
        DeliveryDebugEvents.carrierFailure(
            ReasonCode.CARRIER_TIMEOUT,
            retryAttempt,
            elapsedMillis,
            trustedCorrelationRef
        );

        // Response/exception cho caller được chuẩn hóa ở lớp riêng.
        // Không log nguyên upstream request/response hoặc user address.
    }
}
~~~

### Khi cần stack frames

Có thể dùng **exception class đã review, reasonCode, stack frame symbols** trong một sự kiện quyền hẹp. Nhưng phải hiểu cách logging framework xử lý Throwable, cause chain và message, vì một cuộc gọi logger kèm Throwable thường in cả **message**. Không dùng cách tạo stack string thủ công rồi upload về vendor nếu chưa có kiểm soát privacy/retention.

### Unit test cần chứng minh điều gì?

Một unit test có thể xác minh logger chỉ nhận ReasonCode/attempt/elapsedMs/reference trong event. **Không đủ nếu chỉ test source logger**: tích hợp phải kiểm tra Appender, encoder, collector, tracing SDK và tập log export với dữ liệu synthetic.

## 21. Redaction, masking và tokenization trong log

Các lớp bảo vệ nội dung log nên được hiểu đúng:

| Cách xử lý | Được gì | Giới hạn |
| --- | --- | --- |
| **Omit field** | Không phát giá trị ngay từ producer | Tốt khi không cần dữ liệu; vẫn phải kiểm tra đường logging khác. |
| **Strict allowlist** | Kiểm soát trường được phát | Schema cần review khi thay đổi. |
| **Constant masking** | Thay giá trị bằng [REDACTED] hoặc boolean | Phải thực hiện trước emission; nested fields có thể bị bỏ sót. |
| **Partial masking** | Có thể giữ vài ký tự phục vụ hỗ trợ | Có thể đủ để tái nhận diện; cần purpose và policy rõ. |
| **Tokenization** | Gắn tham chiếu thay plaintext | Mapping vault/lookup vẫn là dữ liệu nhạy cảm, cần quyền. |
| **One-way hashing** | Không lưu trực tiếp input | Low-entropy phone/email vẫn dễ dò; hash ổn định cho phép liên kết. |
| **Pattern scrubber** | Lớp cuối để bắt một số secret/PII rõ định dạng | False negatives/positives, unstructured content đa dạng. |
| **Data-classification-aware routing** | Chọn sink/access/retention theo label | Không sửa được sự kiện đã phát raw vào sink khác. |

### Thứ tự ưu tiên

1. **Không tạo field nếu không cần**.
2. **Projection allowlist + typed event** tại producer.
3. **Tối thiểu hóa precision, hạn chế IDs**, mask/token nếu có nhu cầu hợp lệ.
4. **Encoder/collector scrubbing** chỉ như lớp phòng vệ bổ sung.
5. **Sink labels/IAM/retention** theo dữ liệu còn lại.

Nếu một đội vận hành đề xuất “bật full request logging rồi áp regex xóa mọi số điện thoại”, cần xem đó là **thiết kế yếu**: thông tin nhạy cảm có thể không khớp regex, bị encode, phân mảnh, nằm trong ảnh hoặc chứa định danh ngoài pattern dự kiến.

## 22. Dynamic logging: bật DEBUG tạm thời nhưng không mở payload capture

Một số sự cố yêu cầu tăng verbosity mà không restart dịch vụ. **Dynamic debug logging** có lợi nếu được quản trị như một thay đổi quyền có tác động tới dữ liệu.

### Điều kiện tối thiểu của một activation

- **incidentRef hoặc taskRef** hợp lệ, nêu câu hỏi cần điều tra.
- **Requestor, approver và executor** với danh tính/trách nhiệm rõ.
- **Service/environment/cluster/pod hoặc logger-name allowlist**; không bật root toàn hệ thống.
- **Purpose và data category** liên quan, nhận diện log schema cho phép.
- **Thời điểm bắt đầu/kết thúc (TTL)** do policy giới hạn; có auto-revert.
- **Effective configuration verification** sau khi bật và sau khi hết hạn.
- **Data budget**: event count/rate, size và sampling ceiling nếu cần.
- **Destination allowlist + reader access** cho những log phát sinh.
- **Explicit denial** với request/response body capture, SQL bind values, secrets và forbidden logger.
- **Audit metadata** cho yêu cầu, phê duyệt, activation, changes và expiry.

### Scope nên hẹp tới đâu?

Ưu tiên **một nhóm logger đã thiết kế safe DEBUG events**, trong một service hoặc một worker/operation cụ thể. Nếu muốn lọc theo tenant/requestRef, kiểm tra **truyền thông tin định danh vào log có cần không, có thể dùng opaque correlationRef hay không**, và tránh biến tính năng debug thành công cụ theo dõi một cá nhân ngoài mục đích.

### Thời hạn mẫu

Một quy trình có thể đặt **ví dụ 15 phút** cho một activation, nhưng không phải chuẩn pháp lý hoặc thời gian tối ưu mặc định. Với sự cố phức tạp cần gia hạn, **đánh giá lại và phê duyệt có thời hạn mới**; không để cờ DEBUG bật vô thời hạn vì chưa ai đóng ticket.

## 23. State machine cho quyền bật log động

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> POLICY_CHECK
    POLICY_CHECK --> REJECTED: Unknown scope / forbidden logger
    POLICY_CHECK --> APPROVAL_PENDING: Eligible
    APPROVAL_PENDING --> APPROVED: Authorized approval
    APPROVAL_PENDING --> REJECTED: Not justified
    APPROVED --> ACTIVATING
    ACTIVATING --> ACTIVE: Effective state verified
    ACTIVATING --> FAILED_SAFE: Cannot enforce policy
    ACTIVE --> REVERTING: TTL expires
    ACTIVE --> REVERTING: Manual revoke / incident closed
    ACTIVE --> FAILED_SAFE: Drift / unsafe output detected
    REVERTING --> BASELINE_VERIFIED: All targets checked
    REVERTING --> FAILED_SAFE: Revert incomplete
    FAILED_SAFE --> BASELINE_VERIFIED: Safe configuration restored
    BASELINE_VERIFIED --> CLOSED
    REJECTED --> [*]
    CLOSED --> [*]
~~~

**ACTIVE chỉ có nghĩa verbosity được phép trong phạm vi đã kiểm soát**, không cho phép dump bí mật. Nếu activation thất bại một phần trên nhiều pods, kết quả không được báo toàn cluster success. Nếu auto-revert lỗi, cần **phát cảnh báo, ưu tiên khôi phục baseline và ghi trạng thái PARTIAL**.

### Những race condition cần xét

- Service restart giữa activation: cấu hình có trở về baseline hay mang theo DEBUG?
- Nhiều người cùng yêu cầu logger khác mức: precedence/expiry của từng yêu cầu?
- Cluster autoscaling: pod mới có tự được bật DEBUG ngoài phạm vi không?
- Ngắt kết nối control plane: timer/lease hết hạn có còn hiệu lực khi offline?
- Rollback/redeploy: cấu hình từ bản deploy cũ có làm tái bật logger nguy hiểm?
- Sink thay đổi khi activation còn sống: dữ liệu có bị chuyển sang nơi ngoài hợp đồng?

Không xây cơ chế phụ thuộc một **timer trên dashboard của người phê duyệt**. TTL phải được enforce ở hệ thống điều khiển hoặc agent tin cậy, có khả năng trở về baseline khi mất liên lạc theo thiết kế đã kiểm chứng.

## 24. Policy-as-data: debug log chỉ được bật trong phạm vi được phê duyệt

YAML sau là **mô hình chính sách phục vụ thiết kế**, không phải cấu hình tiêu chuẩn sẵn dùng của Spring Boot/Logback hoặc một sản phẩm observability. Phải ánh xạ từng rule vào control plane, application event builders và sink policies đã được kiểm chứng.

~~~yaml
debugLoggingControlPolicy:
  policyId: PRODUCTION_DEBUG_LOGGING_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: platform_observability_owner
  securityReviewerRole: application_security
  privacyReviewerRole: data_protection_governance
  dataLabelRegistryRef: APPROVED_DATA_CLASSIFICATION

  baseline:
    rootLevel: INFO
    blockRawRequestResponseBodies: true
    blockSecretsAndSessionCredentials: true
    blockUnapprovedSqlBindValues: true
    blockRawAiPromptsAndRetrievedDocuments: true
    blockUnboundedObjectSerialization: true
    allowStructuredEventsOnly: true
    requireMetadataOnlyForUnknownEventSchemas: true

  allowedDebugLoggers:
    - loggerRef: DELIVERY_SAFE_DEBUG
      loggerName: com.example.delivery.safe-debug
      allowedEventSchemaRefs:
        - CARRIER_CALL_FAILED@2
        - DELIVERY_STATE_DIAGNOSTIC@1
      permittedFields:
        - event
        - reasonCode
        - retryAttempt
        - elapsedMs
        - trustedCorrelationRef
      prohibitedFields:
        - requestBody
        - responseBody
        - customerProfile
        - deliveryAddress
        - authorization
        - cookie
        - sqlBoundValues
        - rawPrompt

  forbiddenLoggerPatterns:
    - ROOT_ALL_DEBUG
    - UNSCOPED_HTTP_WIRE_BODY
    - ORM_BIND_PARAMETER_VALUES
    - RAW_SECURITY_CONTEXT
    - FULL_AI_PAYLOAD_CAPTURE

  activation:
    requireIncidentOrTaskRef: true
    requirePurposeAndExpectedDiagnosticValue: true
    requireAuthenticationAndTwoRoleReviewForHighRiskScope: true
    requireExactServiceAndEnvironment: true
    requireAllowlistedLoggerNames: true
    prohibitWildcardRootOverride: true
    requireFiniteTtl: true
    exampleMaxTtlMinutes: 15
    requireFreshApprovalForExtension: true
    requireEventRateAndSizeBudget: true
    requireApprovedSinkRef: true
    requireReaderAccessPolicyRef: true
    requireEffectiveStateVerification: true
    revertToBaselineOnExpiry: true
    revertToBaselineOnPolicyError: true
    auditActivationAndReversion: true

  runtime:
    doNotEnableRawPayloadCapture: true
    requireVersionedConfigRevision: true
    rejectStaleOrUnsignedControlRequests: true
    checkNewPodsAndRestarts: true
    detectLoggerDriftAcrossInstances: true
    detectUnexpectedAppenderFanout: true
    stopEmissionOnSensitiveDataCanary: true

  pipeline:
    projectionAtSourceRequired: true
    optionalSecondaryScrubbing: true
    prohibitRawSpoolBeforeSanitization: true
    approvedSinkRegistryRef: OBSERVABILITY_SINKS
    requireRegionalAndVendorReview: true
    requireTenantAndIncidentScopedReadAccess: true
    requireLineageForExportsAndArchives: true

  lifecycle:
    debugEventRetentionPolicyRef: SHORT_LIVED_DEBUG_EVENTS
    auditEventRetentionPolicyRef: SECURITY_AUDIT_EVENTS
    incidentHoldRegistryRef: APPROVED_SCOPED_HOLDS
    requireDeletionAndCopyReview: true
    prohibitInfiniteRetentionByDebugReason: true

  reviewTriggers:
    - new_logger_or_event_field
    - spring_or_logging_library_upgrade
    - new_sdk_agent_collector_or_vendor
    - new_tenant_or_region_routing
    - logback_appender_or_encoder_change
    - incident_involving_sensitive_log_content
    - new_ai_prompt_or_sql_instrumentation
    - change_in_retention_or_classification
~~~

### Đọc đúng các trường chính sách

**exampleMaxTtlMinutes: 15** là ngưỡng minh họa, không phải một thời hạn khuyến nghị chung. **allowedDebugLoggers** nói tới logger đã có **schema sự kiện được review**; không phải bất kỳ method nào thêm DEBUG dưới package đó cũng được phép ghi raw data. **forbiddenLoggerPatterns** là danh mục logic cần triển khai mapping sang tên/thư viện cụ thể, không phải engine tự hiểu chuỗi bất kỳ.

**Một file YAML không bảo đảm runtime enforcement.** Phải test service instance, Logback, appenders, SDK, collector, HTTP management endpoints và log storage để chắc chắn không có đường bypass.

## 25. Ví dụ JSON: yêu cầu bật debug có phạm vi và TTL

~~~json
{
  "activationRef": "debug-act-opaque-73",
  "incidentRef": "incident-opaque-204",
  "purposeRef": "DIAGNOSE_CARRIER_TIMEOUT",
  "environment": "production",
  "serviceRef": "delivery-service",
  "deploymentRef": "delivery-deploy-42",
  "loggerAllowlist": [
    "com.example.delivery.safe-debug"
  ],
  "requestedLevel": "DEBUG",
  "allowedEventSchemaRefs": [
    "CARRIER_CALL_FAILED@2"
  ],
  "targetSelectorRef": "delivery-instance-group-2",
  "approvedSinkRef": "restricted-incident-logs",
  "readerAccessPolicyRef": "ONCALL_DIAGNOSTIC_READ",
  "captureRawRequestBody": false,
  "captureSqlBoundValues": false,
  "captureCredentials": false,
  "captureAiPrompt": false,
  "samplingMaxEventsPerMinute": 300,
  "requestedAt": "2026-11-30T08:00:00Z",
  "expiresAt": "2026-11-30T08:15:00Z",
  "approvalDecisionRef": "debug-approval-opaque-9",
  "policyRef": "PRODUCTION_DEBUG_LOGGING_BASELINE@3.0",
  "state": "APPROVED_NOT_ACTIVE"
}
~~~

### Các thuộc tính không được tin từ caller

**Requestor/approver identity, principal roles, tenant context, policy version hiện hành, time source và effective target set** phải lấy từ nguồn có thẩm quyền. Một JSON request tự ghi state=APPROVED không có nghĩa đã được phê duyệt. Sau khi bật, control plane phải trả metadata **effectiveLoggerLevel, targetInstances, revision, verifiedAt** từ runtime/collector.

### Metadata của quyết định đóng

~~~json
{
  "activationRef": "debug-act-opaque-73",
  "state": "BASELINE_VERIFIED",
  "revertedAt": "2026-11-30T08:15:00Z",
  "verifiedTargetCount": 4,
  "mismatchedTargetCount": 0,
  "effectiveLevel": "INFO",
  "policyRef": "PRODUCTION_DEBUG_LOGGING_BASELINE@3.0",
  "evidenceRef": "debug-reversion-evidence-13"
}
~~~

Đây chỉ là ví dụ format. **Nếu một target instance chưa được xác minh**, không ghi mismatchedTargetCount=0 hoặc BASELINE_VERIFIED như sự thật; trạng thái phải là PARTIAL/REVIEW với owner và hành động tiếp theo.

## 26. Mã giả: phê duyệt và kích hoạt DEBUG theo policy

~~~text
function requestDebugActivation(request, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_DEBUG_ACTIVATION", request.serviceRef)

    policy = trustedPolicyRegistry.getApprovedActiveDebugPolicy()
    if policy is null:
        return DENY("NO_APPROVED_DEBUG_POLICY")

    incident = trustedIncidentRegistry.resolveActive(request.incidentRef)
    if incident is null or not incident.allowsPurpose(request.purposeRef):
        return DENY("UNVERIFIED_DIAGNOSTIC_PURPOSE")

    service = trustedServiceInventory.resolve(request.serviceRef)
    target = trustedDeploymentRegistry.resolveExactScope(
        service, request.targetSelectorRef
    )
    if target.unknown or target.outsideApprovedEnvironment:
        return DENY("TARGET_SCOPE_UNVERIFIED")

    loggerPlan = trustedLoggerCatalog.resolveAllowlistedLoggers(
        request.loggerAllowlist
    )
    if loggerPlan.isWildcardOrContainsRawPayloadSources:
        return DENY("UNSAFE_LOGGER_SCOPE")

    if not trustedEventSchemaRegistry.allEventsAreReviewed(
        loggerPlan, request.allowedEventSchemaRefs
    ):
        return DENY("UNREVIEWED_DEBUG_EVENT_SCHEMA")

    expiresAt = trustedClock.now() + min(
        request.requestedDuration,
        policy.maximumApprovedDuration
    )
    if not trustedApprovals.satisfyPolicy(
        actor, incident, target, loggerPlan, expiresAt
    ):
        return PENDING_APPROVAL("APPROVAL_REQUIRED")

    if not trustedSinkRegistry.isAllowed(
        request.approvedSinkRef, loggerPlan.outputClassification
    ):
        return DENY("DESTINATION_NOT_APPROVED")

    plan = trustedActivationPlan.createWithImmutableRevision(
        incident = incident,
        target = target,
        safeLoggers = loggerPlan,
        expiry = expiresAt,
        policy = policy,
        readerAccess = trustedAccessRegistry.approvedReaderPolicy(request)
    )
    return APPROVED_TIMEBOXED_PLAN(plan)
~~~

### Ranh giới điều khiển

Control plane quyết định **được tăng verbosity cho các event an toàn đã review**, không biến một log ghi payload thành an toàn. Nếu logger package có method mới tự in request body, schema/policy phải chặn không cho phát hành hoặc phát cảnh báo drift trước khi cho kích hoạt.

## 27. Mã giả: áp cấu hình, tự khôi phục và xác minh runtime

~~~text
function activateApprovedDebug(planRef, executor):
    assertAuthorized(executor, "EXECUTE_DEBUG_ACTIVATION", planRef)
    plan = trustedPlanRegistry.loadUnexpiredApprovedPlan(planRef)
    if plan is null:
        return DENY("PLAN_NOT_APPROVED_OR_EXPIRED")

    assertCurrentPolicyAndTargetsMatch(plan)
    assertAppenderAndSinkRoutesAreStillApproved(plan)

    results = []
    for instance in trustedDeploymentRegistry.resolveLiveInstances(plan.target):
        response = trustedRuntimeController.setAllowedLoggerLevels(
            instance, plan.loggerNames, level = "DEBUG",
            lease = plan.expiresAt,
            policyRevision = plan.policyRevision
        )
        results.add(
            trustedRuntimeVerifier.checkExactLoggerAndSinkState(
                instance, response, plan
            )
        )

    trustedAudit.recordMetadataOnly(plan.reference, "ACTIVATION_ATTEMPT", results)
    if not allResultsPass(results):
        trustedRuntimeController.revertEveryReachableInstanceToBaseline(plan)
        return PARTIAL_OR_FAILED_SAFE("ACTIVATION_NOT_CONFIRMED")

    trustedLeaseAuthority.enableAuthoritativeExpiry(plan)
    return ACTIVE_WITH_EXACT_SCOPE_AND_EXPIRY(plan.reference)


function enforceDebugLeaseExpiry(planRef):
    plan = trustedPlanRegistry.load(planRef)
    if trustedClock.now() < plan.expiresAt and not plan.revoked:
        return NO_ACTION

    current = trustedDeploymentRegistry.resolveLiveInstances(plan.target)
    for instance in current:
        trustedRuntimeController.reconcileBaseline(
            instance,
            loggerNames = plan.loggerNames,
            policyRevision = trustedPolicyRegistry.currentRevision()
        )
    verification = trustedRuntimeVerifier.readActualLevelsAndSinkRoutes(current)

    if verification.allMatchesTrustedBaseline:
        trustedAudit.recordMetadataOnly(plan.reference, "BASELINE_VERIFIED")
        return CLOSED

    trustedAlerting.raiseHighPriority("DEBUG_REVERSION_INCOMPLETE", plan.reference)
    trustedRuntimeController.applyFailSafeConfiguration(current)
    return PARTIAL_FAILURE_WITH_REMEDIATION
~~~

### Thiết kế control plane khi lỗi

Nếu mất liên lạc tới một pod, **không chờ mãi đến khi người trực ca nhớ tắt**. Có thể dùng **lease đã ký/được xác thực, thời hạn cục bộ và reconciliation khi pod kết nối lại**, cùng baseline từ config registry. Không gán timestamp từ máy client làm mốc duy nhất; kiểm tra clock skew và tính toàn vẹn bản cấu hình.

### Multi-instance và version skew

Một cluster có nhiều phiên bản service có thể mang **khác logger names và event schema**. Plan phải ràng buộc deployment revision; nếu phiên bản mới không biết event safe đã duyệt, không tự mở wildcard logger thay thế. Mỗi target cần có evidence **effectiveLevel, configRevision và sink destinations**.

## 28. Spring Boot Actuator loggers: điểm điều khiển nhạy cảm

Một số cấu hình Spring Boot Actuator có endpoint **loggers** giúp đọc hoặc thay mức log đang chạy, tùy version, exposure và security setup. Nếu endpoint này được mở mà không kiểm soát, người có quyền truy cập có thể bật DEBUG/TRACE cho logger nguy hiểm.

### Yêu cầu khi cho phép thay logger runtime

| Vấn đề | Điều cần làm |
| --- | --- |
| **Endpoint exposure** | Không mở public; dùng management network/interface và authentication mạnh. |
| **Authorization** | Vai trò thay log level tách với quyền đọc health/metrics, cần approval policy. |
| **Logger allowlist** | Chỉ chấp nhận tên/level đã duyệt, không cho root wildcard. |
| **TTL** | Endpoint/framework thường không tự tạo thời hạn nghiệp vụ; xây lease/revert độc lập. |
| **Runtime verification** | Kiểm tra effective level và các pod sau thay đổi. |
| **Change audit** | Metadata người yêu cầu, lý do, scope, thời gian, policy revision. |
| **Restart behavior** | Xác nhận reboot/redeploy không duy trì DEBUG ngoài approval. |
| **Emergency revoke** | Khôi phục baseline nhanh và báo failure nếu một target chưa hồi. |
| **Secret protection** | Không log credential dùng để gọi management API. |

**Không coi “chỉ người có quyền admin mới vào được” là đủ.** Một tài khoản admin có thể quản lý health nhưng không có thẩm quyền thu dữ liệu cá nhân qua debug logs. Quyền tăng verbosity cần xét **mục đích và tác động tới dữ liệu**, không chỉ vai trò vận hành.

### Không cấp quyền debug qua biến cấu hình ngoài kiểm soát

Environment variable, config map, feature flag hoặc remote config đều có thể trở thành đường bypass nếu bất kỳ service owner nào tự đặt DEBUG toàn package. Cần **validation pipeline, policy-as-code/policy-as-data, drift detection và audit** cho mọi kênh thay đổi.

## 29. Observability pipeline: hạn chế dữ liệu trước khi egress

Một sự kiện sau khi phát có thể đi qua collector/agent, batch exporter, processor, SIEM, log store, object archive, alert webhook và ticket. Mỗi hop có thể **copy, transform, cache, sample hoặc gửi sang account/vendor** khác.

### Bản đồ đường đi

~~~mermaid
flowchart TD
    APP["Application safe event"] --> AGENT["Collector agent & local spool"]
    AGENT --> PROC["Processor allowlist, routing, scrubbing"]
    PROC --> INTERNAL["Restricted internal log store"]
    PROC --> SIEM["Security analysis sink"]
    PROC --> VENDOR["External observability vendor if approved"]
    INTERNAL --> UI["On-call dashboard"]
    INTERNAL --> EXPORT["Export / archive / incident evidence"]
    VENDOR --> BACKUP["Vendor retention / replicas / backups"]
    EXPORT --> LIFE["Copy lineage and disposition"]
    BACKUP --> LIFE
    POLICY["Classification, recipient and retention registry"] --> APP
    POLICY --> AGENT
    POLICY --> PROC
    POLICY --> INTERNAL
~~~

### Điểm cần xác minh

- **Agent local spool:** có ghi raw trước khi scrub không? Nếu disk đầy, event được xử lý thế nào?
- **Collector processors:** thứ tự filter/sampling/redaction/routing ra sao; có error branch dump original?
- **Exporter retry:** message nằm trong queue nội bộ bao lâu, có chứa field nhạy cảm không?
- **Sink routing:** một loại log có được gửi tới vendor/region chưa duyệt không?
- **Dashboard:** saved search/exports/share links có thể mở rộng quyền đọc không?
- **Alert webhook:** nội dung log có đi vào email/chat/ticket ngoài vùng kiểm soát không?
- **Archive/backup:** có copy mới với retention dài hơn debug purpose không?
- **Deletion/correction:** có thể truy tìm các bản thừa khi phát hiện dữ liệu đã lộ không?

### Nguyên tắc xử lý lỗi processor

Nếu parser gặp trường không nhận biết, không tự tạo **raw_error_payload** chứa toàn event ở DLQ. Ghi **eventRef, schemaVersion, reasonCode và count**. Những sự kiện không thể xử lý an toàn nên được **drop/quarantine metadata-only theo policy**, không fail-open sang sink public.

## 30. Multi-tenant, multi-region và quyền người đọc log

Debug log có thể được chia sẻ bởi nhiều teams/tenants trên một hệ thống quan sát. Cần xác định **ai có quyền tra metadata nào, ở region nào, để làm mục đích gì**.

| Vấn đề | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| **Shared log index** | Team A tìm được events tenant B | Access scopes, index/namespace isolation và query-time enforcement. |
| **Stable user identifiers** | Người vận hành ghép hành vi across services | Opaque time-limited references hoặc aggregate khi đủ. |
| **Log query export** | Tải hàng loạt events ra máy cá nhân | Action-specific authorization, export approval, audit. |
| **Vendor subprocessor** | Dữ liệu đi tới recipient chưa duyệt | Contract, data categories, region, retention, onward sharing review. |
| **Cross-region routing** | Traces/logs sang location ngoài chính sách | Residency-aware routing và reconciliation. |
| **Privileged support account** | Quyền đọc nhiều tenants | Just-in-time case-scoped access, review và monitoring. |
| **Alert/incident copy** | Raw event chuyển vào ticket/chat | Metadata-only incident references và limited details. |

**Người có quyền xem health metrics không tự có quyền xem log có actorRef**; người có quyền điều tra một incident không tự có quyền truy vấn mọi khách hàng nhiều năm. Dùng **purpose-limited access và audit log queries/exports**, không gắn quyền READ_ALL_LOGS cho mọi developer.

### Tách debug log với security audit

Security audit có thể cần retention/toàn vẹn và người đọc khác debug log. Không gom hết vào một bucket với retention lớn nhất để “đơn giản hóa”. Nếu cùng lưu trữ vật lý, vẫn cần **logical isolation, field policies, TTL và authorization** được xác minh theo từng record class.

## 31. Retention, backup, xóa và giới hạn của log dữ liệu cá nhân

**Debug activation TTL** và **log retention TTL** là hai khái niệm khác nhau. Tắt DEBUG sau 15 phút không tự xóa log đã tạo, cũng không xóa bản đã export tới SIEM hoặc vendor.

| Tài sản | Retention cần xác định | Rủi ro nếu không quản lý |
| --- | --- | --- |
| **Operational debug events** | Theo purpose/sự cố và record class được duyệt | Giữ metadata liên kết tới cá nhân nhiều năm không cần. |
| **Security audit** | Theo nghĩa vụ, mục đích và policy riêng | Bị xóa nhầm khi cleanup debug logs. |
| **Agent local spool** | Giới hạn ngắn với điều kiện retry và cleanup | Raw hoặc sanitized events còn trên ổ node. |
| **Collector queue/DLQ** | TTL và policy lỗi/reroute | Sự kiện lỗi tồn tại dài hơn sink chính. |
| **Search index/log store** | Dựa trên category, label, owner và trigger | Quyền tìm kiếm rộng, tính năng export. |
| **Saved dashboard/search result** | Scope và thời hạn của snapshot/query cache | Một bản sao ngoài TTL gốc. |
| **Incident ticket/attachment** | Bằng chứng cần thiết với access/hold riêng | Copy log có PII vào hệ thống hỗ trợ. |
| **Backup/archive of logs** | Backup retention/hold, restore suppression | Data đã xử lý ở sink chính hồi sinh. |
| **Vendor observability copies** | Hợp đồng, actual deletion scope và attestation | Không tự xóa khi source đã hết TTL. |
| **Developer local export** | Hạn chế hoặc cấm khi không cần | Raw log nằm ngoài inventory/monitoring. |

### Retention trigger cần rõ ràng

Một event debug có thể tính từ **thời điểm phát**, một incident artifact có thể tính từ **khi sự cố được đóng theo chính sách**, và audit evidence có thể có rule khác. Không lấy ngày đọc dashboard hoặc mỗi lần copy làm lý do reset retention vô hạn. Không áp một thời hạn pháp lý chung cho mọi dữ liệu/địa bàn.

### Legal hold

Nếu một tập log thuộc **scoped valid hold**, việc disposal có thể bị hạn chế; phải xác minh authority, phạm vi, duration/review trigger và quyền. **Hold không tự cho phép sử dụng dữ liệu cho debugging/analytics ngoài mục đích**, cũng không được dùng một cờ hold tùy tiện để giữ vô hạn mọi log.

### Khi nhận yêu cầu xóa/correction

Data owner cần xem liệu **opaque IDs, free text hoặc payload lỡ ghi vào logs** có liên kết tới dữ liệu thuộc yêu cầu không, và nghĩa vụ nào đang áp dụng. Với bản log đã tồn tại, có thể cần **redaction có kiểm chứng, restricted access, expiry, xử lý copy lineage, vendor coordination hoặc restore-time deletion reconciliation** theo khả năng nền tảng. Không tuyên bố đã xóa hết chỉ vì xóa một index chính.

## 32. Runbook khi DEBUG vô tình ghi PII hoặc secret

Một sự kiện log lộ dữ liệu cần được xử lý như **incident về dữ liệu**, không đơn thuần là lỗi mức log. Ưu tiên giảm lan truyền rồi thu thập bằng chứng tối thiểu, tránh tạo bản sao mới khi điều tra.

### Các bước thực hiện

1. **Triage nhanh:** xác minh event schema, logger/SDK, loại dữ liệu nhạy cảm, log time window, môi trường, policyRef và mức độ tin cậy; không paste secret/raw value vào ticket.
2. **Stop source:** hạ logger về baseline, tắt raw payload capture ở filter/client/agent, ngăn re-enable qua config drift; xác minh mọi instance.
3. **Contain sinks:** hạn chế read/export ở SIEM/log store, ngăn alert forwarding, vô hiệu hóa public/signed links nếu có và đánh giá local spool.
4. **Inventory copies:** primary, secondary index, collector queue, archive, backup, error tracker, vendor, dashboard exports, incident attachments và local downloads.
5. **Đánh giá exposure:** ai có quyền đọc, có bằng chứng read/export/download không, thời gian và phạm vi; phân biệt có cấu hình lộ với đã bị tải, không suy vắng log là không truy cập.
6. **Xử lý secrets:** nếu credentials còn khả năng sử dụng đã bị ghi, phối hợp owner đánh giá revoke/rotate phù hợp; chỉ xóa log không bảo đảm secret chưa bị lộ.
7. **Xác định phạm vi cá nhân/record classes:** đánh giá tác động và nghĩa vụ thông báo theo bối cảnh pháp lý áp dụng, không tự đặt hạn chung.
8. **Remediate copies:** dispose/redact/restrict khi đủ điều kiện; tôn trọng valid hold và evidence preservation scope, không xóa bừa mọi forensic record.
9. **Verify:** synthetic replay chứng minh không còn raw capture, effective IAM hạn quyền, vendor/copy disposition có trạng thái/evidence.
10. **Post-incident:** sửa event builders, policy registry, SDK defaults, CI tests, auto-revert và reviewer checklist; ghi owner/action/expiry.

### Bằng chứng cần nêu rõ giới hạn

Nếu đã revoke quyền dashboard nhưng chưa xử lý archive, ghi **ACCESS_RESTRICTED / ARCHIVE_PENDING_REVIEW**, không báo **ALL_COPIES_PHYSICALLY_DELETED**. Một vendor có thể chỉ cung cấp **attestation theo hợp đồng và retention**; hãy ghi đúng loại evidence, không đoán thao tác trên từng storage block.

### Điều tra có kiểm soát

Đội ứng phó có thể cần giữ một tập evidence tối thiểu trong trường hợp có nghĩa vụ/hold hợp lệ, nhưng phải tách **bằng chứng chính thức** với log debug thông thường. Không sử dụng lại bản chứa secret làm test data hoặc AI evaluation.

## 33. Metrics và monitoring cho Debug logging control

| Metric | Ý nghĩa | Cảnh báo thực tế |
| --- | --- | --- |
| **Unapproved DEBUG/TRACE instances** | Pod/process có mức log ngoài plan hợp lệ | Config drift hoặc activation bypass. |
| **Active debug leases** | Số activation còn hiệu lực, theo service/scope | Quá nhiều activation hoặc mở quá rộng. |
| **Expired lease unreverted** | Đã hết TTL nhưng runtime vẫn DEBUG | Auto-revert/agent failure. |
| **Activation verification coverage** | Tỷ lệ target instances đã xác minh | Một số pods không được kiểm tra. |
| **Forbidden logger enable attempts** | Cố bật HTTP wire, SQL bind hoặc root wildcard | Misconfiguration hoặc misuse. |
| **Raw sensitive content detection** | Synthetic canary/PII detector thấy nội dung không được phép | Event builder hoặc SDK bypass. |
| **Unknown event field rate** | Log schema có key mới không review | New code/SDK drift. |
| **Log event size and rate** | Kích thước/phút và sampling budget | Debug output bất thường, DoS hoặc data volume tăng. |
| **Unexpected sink/region fanout** | Event đến destination ngoài allowlist | Collector routing hoặc vendor config sai. |
| **Log reader privilege coverage** | Readers có owner/purpose/TTL | Global READ_ALL_LOGS role. |
| **Log export/downloads** | Số export theo incident và principal | Shadow copies, dữ liệu ra laptop. |
| **Audit separation effectiveness** | Audit quan trọng còn nguyên khi debug OFF | Control nhầm mức log làm mất audit. |
| **Retention policy coverage** | Sự kiện, queue, archive có rule/trigger | Orphaned log copies. |
| **Expired sensitive logs awaiting disposal** | Events hết hạn chưa xử lý | Cleanup/hold exception không rõ. |
| **Vendor deletion evidence backlog** | Copies ở vendor chưa có kết quả xác minh | Contract/lifecycle gap. |
| **Incident MTTC for logging leaks** | Thời gian giảm exposure sau phát hiện | Triage/rollback quá chậm. |
| **Synthetic leakage test pass rate** | Tỷ lệ CI/e2e tests không phát raw canary | Logging regressions. |
| **Trace attribute high cardinality** | Nhãn metric/span quá nhiều giá trị duy nhất | Dùng user/email/order ID trong labels. |

### Tránh KPI gây sai động lực

“Càng nhiều log càng tốt cho điều tra” có thể khuyến khích thu raw payload. “Ít cảnh báo PII” cũng chưa chứng minh dữ liệu an toàn nếu detector yếu hoặc không quét agent spool/vendor. Nên đo **khả năng giải quyết sự cố với dữ liệu tối thiểu**, **effective policy coverage**, **privacy leakage rate qua test corpus** và thời gian tự khôi phục baseline.

### Không biến metrics thành bề mặt thu PII mới

Prometheus/OpenTelemetry metric labels có **high cardinality** nếu dùng customerRef/email/requestId riêng cho từng lượt. Điều này tăng chi phí, khả năng liên kết người dùng và độ khó xóa. Ưu tiên **route template, service, status class, dependency type**, còn identity-level forensic correlation chỉ trong đường có quyền và thời hạn phù hợp.

## 34. Ma trận kiểm thử end-to-end

| Kịch bản | Kết quả cần đạt |
| --- | --- |
| Root log mặc định INFO trong production | DEBUG/TRACE ngoài plan không phát; audit thiết yếu vẫn hoạt động. |
| Request chứa Authorization và Cookie giả | Không xuất giá trị vào app/access/collector/vendor logs. |
| Request body chứa giấy tờ/địa chỉ synthetic | Không raw body ở INFO, DEBUG hoặc error paths. |
| Response body upstream chứa PII giả | Chỉ reasonCode/status/elapsedMs được log. |
| User gửi query string chứa token giả | Full URL không đến sink; routeTemplate an toàn. |
| Validation fail chứa unknown field | Không dump raw payload/unknown value vào error logs. |
| Client tự gửi correlationRef có xuống dòng | ID bị reject/normalize; không log injection. |
| DTO thêm trường nhạy cảm mới | Event allowlist không tự serialize field mới. |
| Exception.getMessage chứa secret giả | Structured event/exception handling không phát raw message. |
| App tự log safe event nhưng gateway ghi full URI | Integration test phát hiện đường bypass. |
| Hibernate SQL logger tăng verbosity | Bind values vẫn bị block; SQL template chỉ khi duyệt. |
| JDBC proxy/APM tự thu params | Được phát hiện và tắt/giảm ở producer hoặc pre-ingest. |
| Security debug flag bật nhầm | CI/config policy phát hiện và chặn production deploy. |
| Spring Actuator loggers endpoint truy cập anonymous | Request bị DENY, không đổi levels. |
| Principal có quyền health nhưng không loggers write | Không thể bật DEBUG hoặc TRACE. |
| Activation không có incidentRef/purpose | Bị REJECTED, không cấu hình runtime. |
| Activation root wildcard | DENY dù requester là developer có quyền đọc metrics. |
| Activation cho logger allowlisted/approved | Bật đúng scope và ghi metadata decision. |
| Activation cố bật HTTP wire/body logger | DENY hoặc restricted review theo policy, không raw body. |
| TTL hết hạn trong khi service bình thường | Tất cả target trở lại baseline, có evidence. |
| TTL hết hạn khi control plane không liên lạc | Fail-safe lease và alert/verification sau kết nối lại. |
| Pod restart trong activation | Cấu hình mới tuân thủ scope/expiry; không giữ DEBUG vô hạn. |
| Pod autoscale sau activation | Không tự bật ngoài authorized target set. |
| Hai plan trùng logger khác TTL | Precedence được áp và hết hạn không để lại mức sai. |
| Plan đã approve nhưng bị đổi logger list | Signature/revision mismatch bị DENY. |
| Logback appender additivity tạo bản thứ hai | Test phát hiện unauthorized sink/copy. |
| Collector parser lỗi | Không dump original raw event vào DLQ. |
| Agent buffer đầy hoặc retry | Không bỏ qua redaction hoặc giữ raw spool. |
| AI prompt/tool response có secret giả | Prompt/tool content không vào traces/vendor logs. |
| Kafka consumer retry chứa payload giả | Ghi eventRef/retry reason, không message body. |
| Client error tracking auto-capture screenshot | Privacy config/test chặn bản nhạy cảm. |
| Trace baggage có email giả | Field bị loại trước propagation ra service/vendor. |
| Tenant A có log query access | Không xem được events tenant B ngoài scope. |
| Vendor route đổi sang region chưa duyệt | Routing bị chặn/review và có evidence. |
| User export log ra CSV | Phải có quyền/mục đích/audit và lifecycle bản copy. |
| DEBUG tắt sau một sự cố | Audit activation/reversion vẫn được giữ theo policy riêng. |
| Request deletion/correction đến | Đánh giá logs/exports/backup/copies theo record class. |
| Scoped legal hold ảnh hưởng tập log | Không xóa trái hold; không mở quyền dùng ngoài purpose. |
| Một secret giả bị phát trong log | Alert, containment, kiểm kê sink/copies và remediation workflow. |

### Kiểm thử theo ba lớp

**Unit:** event builders, enum reason codes, field allowlist, bounded values, schema validation và activation policy predicates. **Integration:** Spring/Logback/HTTP client/ORM, Actuator, SDK, collectors, appenders, runtime level transitions, TTL và export. **End-to-end:** gửi **dữ liệu synthetic/canary không có khả năng sử dụng** qua workflow thực, tìm trong **tất cả sinks/copies có thể kiểm chứng**, thử các identities và kiểm tra baseline sau expiry.

**Một unit test PASS không chứng minh vendor ingestion an toàn.** Cần test đường thực sự chạy và giới hạn của các hệ thống không thể quan sát trực tiếp, ghi gap thay vì khẳng định 100% bao phủ.

## 35. Ví dụ test Java cho safe event builder

Mục tiêu đầu tiên là xác minh một logger chỉ phát các trường đã cho phép. Ví dụ dưới dùng **SLF4J + Logback test appender**, phụ thuộc vào backend và test framework cụ thể; không thay cho e2e test qua gateway/collector.

~~~java
package com.example.delivery.observability;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DeliveryDebugEventsTest {
    @Test
    void safeDebugEventRejectsUntrustedLogValue() {
        Logger log = (Logger) LoggerFactory.getLogger(
            "com.example.delivery.safe-debug"
        );
        Level previousLevel = log.getLevel();
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        log.addAppender(appender);

        try {
            log.setLevel(Level.DEBUG);
            String syntheticCanary = "TEST_SECRET_NEVER_LOG_123!";

            DeliveryDebugEvents.carrierFailure(
                DeliveryDebugEvents.ReasonCode.CARRIER_TIMEOUT,
                2,
                120L,
                syntheticCanary
            );

            String output = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .reduce("", (a, b) -> a + "\n" + b);

            assertTrue(output.contains("reason=CARRIER_TIMEOUT"));
            assertFalse(output.contains(syntheticCanary));
            assertTrue(output.contains("correlationRef=unavailable"));
        } finally {
            log.detachAppender(appender);
            log.setLevel(previousLevel);
            appender.stop();
        }
    }
}
~~~

### Giới hạn test này

Test chỉ chứng minh **một event builder không lặp canary khi truyền nhầm correlationRef**. Trong production, trustedCorrelationRef phải thực sự từ nguồn đáng tin; nếu input là email có dạng hợp lệ với regex, type check không thể nhận biết semantic PII. Ngoài ra các code paths khác, thư viện wire logger, MDC và collector vẫn có thể làm rò. Cần thêm **integration tests với synthetic HTTP body/headers**, kiểm tra cả **stdout/stderr, test reports, agent spool, logs vendor và error SDK** theo khả năng.

### Kiểm thử lifecycle của activation

Với control plane dynamic logging, viết tests cho **request không có approval, logger cấm, TTL hết, restart, scale-out, policy drift và auto-revert fail**. Đừng chỉ test một đường bật DEBUG thành công rồi bỏ qua lúc tắt.

## 36. Bài tập tình huống: DEBUG toàn hệ thống làm lộ dữ liệu giao hàng

Một nền tảng thương mại điện tử triển khai Spring Boot microservices gồm **order-service, delivery-service, customer-service, support-service và AI-support**. Khi hãng vận chuyển bên ngoài trả timeout thất thường, nhóm on-call bật DEBUG để điều tra.

~~~text
environment:
  Java / Spring Boot services in a multi-tenant Kubernetes cluster
  Logback appender to stdout
  sidecar collector reads stdout and forwards to central log store
  log store forwards selected errors to SIEM and external vendor

current production config:
  rootLogger = DEBUG
  org.springframework.security = DEBUG
  HTTP client wire logging = FULL
  Hibernate JDBC bind logging = TRACE
  request body logging filter = ON
  AI prompt tracing = ON

business data:
  delivery request contains contact channel, delivery address,
  recipient note, orderRef and customerRef
  support tickets may contain identity-document attachments
  model tool input can include order and contact references

observability data:
  correlationId uses the customer's email when available
  trace baggage carries tenantRef and userEmail
  error SDK captures request bodies and recent breadcrumbs
  dashboard applies display-only redaction to a few known fields
  local collector spool writes the original event before filtering

access and retention:
  all developers have broad read access to shared log index
  external vendor receives logs from several regions
  debug log retention = 180 days, copied into backup
  alert webhooks paste complete error messages into chat and tickets

incident:
  timeout began at 09:00
  root DEBUG enabled manually at 09:10 for "a few minutes"
  one application restart at 09:45 did not disable all verbose loggers
  a new pod created at 10:00 inherited DEBUG from config map
  operator found an authorization-like synthetic canary in vendor search
  a signed download link for a support attachment also appeared in logs
  no evidence yet whether either value was used or downloaded externally

proposed workaround:
  keep DEBUG active until issue resolves
  rely on vendor dashboard masking
  purge logs next quarter
  leave incident audit, telemetry and security traces mixed together
~~~

Nhóm bảo vệ dữ liệu yêu cầu một phương án **Debug logging control không làm mất khả năng chẩn đoán timeout**, nhưng phải loại đường thu raw PII/secrets, khắc phục log đã lộ và quản trị thay đổi mức log trên toàn cluster.

### Nhiệm vụ

1. **Data map:** liệt kê mọi producer, sidecar, collector spool, central store, SIEM, vendor, alert/ticket, exports và backups.
2. **Threat assessment:** chỉ ra các đường tiết lộ dù dashboard đã che một số trường.
3. **Log event schema:** xác định trường tối thiểu để điều tra timeout và có thể so sánh retries/latency theo dependency.
4. **Safe defaults:** thiết kế lại logger levels và tắt đường raw body/SQL params/AI prompt capture.
5. **Spring Boot/Logback:** mô tả cách bảo đảm config có hiệu lực, kể cả framework debug flag và HTTP client SDK.
6. **Correlation:** thay userEmail bằng opaque correlationRef, kiểm soát trace baggage và user identifiers.
7. **Dynamic activation:** tạo request/approval/TTL/logger allowlist/data budget và auto-revert.
8. **Cluster reliability:** xử lý pod restart, autoscaling, config drift, conflicting activations và control-plane failure.
9. **Privacy incident:** đề xuất containment, đánh giá đọc/xuất, secret/link rotation/revocation phù hợp và xử lý copies.
10. **Vendor và multi-tenant:** giảm người đọc, giới hạn region/recipient, xác minh pre-ingest sanitization.
11. **Retention:** tách debug log, audit, SIEM, incident evidence và backup; không dùng một TTL cho tất cả.
12. **Tests/metrics:** chứng minh timeout vẫn quan sát được và canary không xuất hiện trong sink/SDK/queue ngoài scope.

## 37. Hướng giải tham khảo cho tình huống

### Bước 1 – Khôi phục mức log an toàn ngay tại nguồn

Đưa root DEBUG về mức production baseline, tắt **HTTP client FULL body capture, request-body filter, ORM bind-value logging và raw AI prompt tracing** ở mọi instance và config source. Việc tắt phải được **verify theo pod/version**, kể cả instance mới autoscale và những cờ debug độc lập với Logback. Không tắt security audit cần thiết chỉ vì có chung từ “log”.

### Bước 2 – Xây sự kiện đủ chẩn đoán timeout

Delivery-service chỉ cần phát **carrier_call_failed** gồm **upstream, operation, reasonCode, retryAttempt, elapsedMs, circuitBreakerState, routeTemplate và trusted correlationRef**. Kết hợp metrics **timeout rate, P95/P99 latency, retry count, dependency status**, traces không chứa email hoặc payload. Nếu cần thêm thông tin, mở những event schema cụ thể đã review, không dump CustomerEntity hoặc upstream response.

### Bước 3 – Thu hẹp trace context và schema

Sinh correlationRef ngẫu nhiên/trusted, không dùng email; baggage giữ tối thiểu và không đưa userEmail sang downstream hoặc vendor. Event builder dùng typed fields/enum, length caps và **reject unknown/raw fields**. Redaction trong collector chỉ là defense in depth; **không lưu raw spool trước khi lọc**.

### Bước 4 – Time-box debug qua workflow có kiểm soát

Request chứa incidentRef, purpose, logger safe-debug, scope delivery-service, target pods, TTL minh họa 15 phút, approved sink, sampling budget và người phê duyệt. Control plane bật logger **sau authorization**, verify effective levels/appender routes, ghi audit metadata và **lease expire tự revert**. Nếu một pod không trở về baseline, báo PARTIAL/alert; deploy/restart/new pod phải được áp config hợp lệ.

### Bước 5 – Contain những log đã lộ

Hạn chế read/export ở central/vendor index, chặn raw alert forwarding, kiểm kê **local spool, secondary indexes, dashboards, tickets, downloads, archive và backups**. Với signed URL còn hiệu lực hoặc secrets có thể sử dụng, phối hợp owner đánh giá revoke/rotate. Phân biệt **dấu hiệu hiện diện trong vendor search** với **bằng chứng ai đã truy cập/tải**, không tự khẳng định đã exfiltrate hoặc chưa từng được đọc.

### Bước 6 – Quyền, vùng và retention

Giảm broad developer read access, dùng incident-scoped/JIT access; phân tách tenant scopes và approved vendor/region routing. Debug events có retention ngắn theo purpose; security audit và incident evidence có chính sách riêng. Kiểm tra backup/archive/vendor copies trước khi báo disposition; hold nếu có phải được xác minh theo phạm vi.

### Bước 7 – Chứng minh kết quả

Gửi synthetic request chứa **test-only token, email giả, địa chỉ giả, nested JSON và query string canary**. Chạy lỗi timeout để xác minh metrics/traces và safe log đủ điều tra, nhưng canary không xuất hiện ở **stdout, sidecar spool, collector, SIEM, vendor, alert/ticket hoặc CI reports** trong phạm vi kiểm tra. Kiểm thử TTL, restart, autoscaling và drift, rồi đọc lại effective logger levels và sink routes.

### Bước 8 – Phòng tái diễn

Đưa field schema và logger allowlist vào code review, CI policy tests, deployment guardrails và SDK instrumentation review. Bất kỳ yêu cầu bật raw payload nào phải được **đánh giá như một cơ chế thu dữ liệu đặc biệt**, không mặc định thêm một mức DEBUG. Lưu evidence activation/reversion và xử lý findings theo owner.

## 38. Sai lầm thường gặp và cách khắc phục

| Anti-pattern | Vì sao chưa đủ hoặc nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Bật root DEBUG khi production lỗi | Mọi thư viện phát log ngoài kiểm soát | Safe logger allowlist theo service/incident. |
| Cho rằng ERROR không chứa PII | Throwable/message có thể nhúng input | ReasonCode và exception handling được review. |
| DEBUG chỉ là thêm thông tin kỹ thuật | Nhiều logger in raw request/SQL binds | Field-level policies, source minimization. |
| Dựa vào regex xóa mọi PII sau khi thu raw | False negatives, spool chứa bản gốc | Không thu field, allowlist trước emission. |
| Bật body logging và chỉ che UI vendor | Vendor/queue vẫn nhận plaintext | Pre-ingest filtering và tắt capture ở nguồn. |
| Log toàn DTO/entity để dễ debug | Field mới tự xuất hiện khi code đổi | Typed structured events, schema review. |
| Ghi email làm correlationId | Dễ theo dõi cá nhân qua services | Opaque trusted correlationRef. |
| Đưa JWT/headers vào TRACE | Credential rò và có thể bị tái sử dụng | Không log headers secrets; metadata validation state. |
| SQL show_sql OFF là đã an toàn | JDBC proxy/ORM bind logger vẫn in values | Kiểm tra toàn query/driver/APM pipeline. |
| Tắt security audit cùng DEBUG | Mất bằng chứng quan trọng | Tách purpose, logger, storage và retention. |
| Không kiểm tra Spring Security debug flag | Verbose request context có thể còn | Test config flags độc lập, not just level. |
| In exception.getMessage tùy ý | Upstream có thể nhúng PII trong message | Safe error code, limited class/stack. |
| Log full URI và request path | Query/path chứa identifier | Route template và safe metadata. |
| Cho metric label bằng userId/email | High cardinality và leak linkable identity | Low-cardinality dimensions. |
| Để trace baggage chứa email | Propagate tới vendor/downstream | Minimal baggage và boundary filtering. |
| Chỉ scrub ở collector sau khi spool raw | Lộ tại local disk/error branch | Projection tại source và spool policy. |
| Tự gửi prompt/RAG chunks vào observability | Lộ tài liệu nhạy cảm và người nhận mới | Prompt metadata only, provider purpose review. |
| Kafka retry in nguyên message | Tạo bản sao qua retries/DLQ | EventRef + reasonCode, TTL và access control. |
| Mọi developer có quyền đọc production logs | Recipient scope quá rộng | JIT/case/tenant-scoped authorization. |
| Actuator loggers được public vì cần tiện | Anyone can escalate verbosity | Management isolation, permission, approval/TTL. |
| Root DEBUG bật với TTL nhưng no auto-revert | Quên tắt hoặc pod mới thừa kế | Lease-based expiry + runtime verification. |
| Chỉ thay mức trên một pod | Cluster còn pod DEBUG | Fleet reconciliation và target inventory. |
| Tắt DEBUG ở UI nghĩa là đã ngừng | Runtime/appender có thể khác | Effective logger and sink state checks. |
| Chỉ cho phép đổi Logback, quên SDK feature flags | Another capture route remains | Inventory all producers and toggles. |
| Bật DEBUG dài hạn vì lỗi chưa giải quyết | Tăng volume và người đọc liên tục | Reapproval, narrow scope, limited purpose. |
| Mã hóa log để giữ vô hạn | Encryption không thay purpose/retention | TTL/owner và copy disposition. |
| Xóa log sink chính là xong | Archive, vendor, backup, tickets còn | Copy lineage và scoped evidence. |
| Legal hold là lý do giữ mọi raw debug | Hold phải có scope/authority | Separate incident evidence/retention review. |
| Coi không có PII alert là không có leak | Detector không quét đủ hoặc sai | Synthetic e2e canaries + coverage reports. |
| Dùng data production thật để test log masking | Tự tạo exposure mới | Synthetic fixtures và unusable tokens. |
| Coi framework config sample là chuẩn mọi version | Library/SDK thay đổi semantics | Verify version + runtime integration tests. |
| Incident response gửi raw log vào chat để trao đổi | Tạo copy không có access/retention | Metadata-only ticket và controlled evidence ref. |

## 39. Checklist tự đánh giá

- Tôi phân biệt được **debug log, operational log, security audit, metrics, traces và error reports**?
- Tôi đã xác định **logging purpose, necessity, category, label, recipient, retention và owner**?
- Tôi có inventory **application, middleware, gateway, ORM, SDK, queue, AI, collector, vendor, archive và backup**?
- Tôi hiểu **mức log không tự loại dữ liệu nhạy cảm**, kể cả ERROR và DEBUG?
- Production root/logger defaults có phù hợp, không bật wildcard DEBUG/TRACE?
- Tôi biết những cờ **framework debug, HTTP wire logger, ORM bind-value logger, request-body filter** nào có thể ghi raw?
- Event schema dùng **field allowlist, typed reasonCode, bounded values, route templates**?
- Không log **Authorization, cookies, tokens, passwords, API keys, raw payload, ID documents, raw AI prompts**?
- Exception/error handling không in toàn bộ **getMessage, object, upstream response, local variables**?
- CorrelationRef được tạo/xác thực theo nguồn tin cậy, không dùng **email/phone/user profile**?
- Trace baggage và span attributes có loại **PII và secret** trước cross-service/vendor propagation?
- Spring Boot/Logback levels và appenders được kiểm tra theo **actual version/config/runtime**?
- Có đảm bảo **audit độc lập** với debug toggle và retention của security events?
- SDK/APM/error tracker không tự capture body, screenshots, session replay hoặc prompt ngoài policy?
- Collector không ghi **raw spool/DLQ** trước khi scrub, có kiểm soát error branches và retry?
- AI/RAG/tool instrumentation có **purpose/recipient/field scope** và không dump retrieved context?
- Dynamic activation yêu cầu **incidentRef, reason, approver, logger allowlist, target scope, TTL và approved sink**?
- Có policy chặn **root wildcard, raw body logger, SQL bind params, global security context**?
- TTL được enforce ở control plane/agent, không phụ thuộc trí nhớ hoặc dashboard timer?
- Khi có **restart, autoscaling, conflicting plan, control-plane outage**, logger trở về đúng baseline?
- Có **effective-level verification** sau bật, sau tắt, cho từng target pod?
- Appender fanout, collector routing và vendor destination có được kiểm chứng?
- Readers của production logs có **least privilege, tenant isolation, incident-scoped access và audit exports**?
- Retention của **debug log, audit, error SDK, incident evidence, backup** được quản trị tách biệt?
- Tắt DEBUG có được hiểu khác với **xóa những log đã phát**?
- Một request deletion/correction/hold có thể truy theo **copy lineage và record class**?
- Có runbook xử lý khi **PII, signed URL hoặc secret đã bị ghi vào log**?
- Khi secret leak, có đánh giá **revoke/rotate** chứ không chỉ xóa log?
- Incident report phân biệt **potential exposure, confirmed read/export và verified disposition**?
- Test dùng synthetic request/canary và kiểm cả **gateway, stdout, spool, SIEM, vendor, CI, alert/ticket**?
- Tests có bao phủ **schema drift, PII trong exception, forbidden logger, TTL/restart/scale, cross-tenant, vendor region**?
- Metrics có theo dõi **unsafe activation, expired leases, raw content detection, sink drift, privacy regression và retention**?
- Tôi chứng minh được debug events an toàn vẫn đủ để điều tra **reasonCode, state transitions, latency và retry**?
- Tôi hiểu rằng **bật DEBUG phải là một khả năng có kiểm soát dữ liệu**, không phải quyền mặc định của mọi kỹ sư?

## 40. Mẫu bộ hồ sơ triển khai tối thiểu

Một thay đổi **Debug logging control** có thể được review dựa trên bốn nhóm bằng chứng:

1. **Logging inventory & field schema:** producer, event names, category, allowed fields, forbidden fields, raw-capture paths, collector và recipients.
2. **Approved debug policy & activation plan:** logger/service/tenant scope, purpose, incidentRef, TTL, approval, event budget, sink và reader rights.
3. **Runtime + privacy verification:** effective levels/appender/sinks theo từng instance; synthetic canary tests; expiry/reversion evidence và violation alerts.
4. **Retention & incident disposition plan:** thời hạn các loại log, local spool/vendor/backup/exports, copy lineage, hold/exception và quy trình xử lý log lỡ chứa dữ liệu nhạy cảm.

Nếu thiếu nhóm (1), khó biết dữ liệu nào đang phát. Nếu thiếu (2), DEBUG có thể bị bật vô hạn. Nếu thiếu (3), cấu hình đẹp trên YAML không chứng minh hệ thống đang an toàn. Nếu thiếu (4), log thừa có thể tồn tại và tiếp tục lộ sau khi bug đã được sửa.

**Kết quả học tập mong đợi:** người học có thể **thiết kế Debug logging control** bằng cách phân biệt các loại telemetry và mục đích, giảm log fields trước emission, dùng structured allowlist, hạn chế raw HTTP/SQL/security/AI capture, quản trị Spring Boot/Logback/SDK và distributed tracing; bật DEBUG động theo incident, phạm vi, phê duyệt và TTL với auto-revert; bảo vệ log qua collectors, vendors, tenants, regions, backups và retention; đồng thời xây dựng **policy, code examples, test matrix, metrics, incident runbook và bằng chứng runtime** để vừa chẩn đoán được lỗi vừa duy trì **đúng dữ liệu, đúng mục đích, đúng người nhận và đúng thời hạn**.
