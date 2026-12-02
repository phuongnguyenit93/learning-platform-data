# Log toàn bộ payload – Anti-pattern nhân bản dữ liệu nhạy cảm vào hệ thống quan sát

**“Log toàn bộ payload”** là anti-pattern ghi nguyên nội dung request, response, event, webhook, file, kết quả truy vấn hoặc input/output AI vào **application log, trace, APM, error tracking, audit trail hay CI artifact** mà không xác định **trường nào thật sự cần cho mục đích vận hành** và không áp dụng đầy đủ **classification, masking, quyền truy cập, retention, deletion và recipient constraints**. Một dòng log tưởng như giúp debug có thể trở thành một **bản sao không được kiểm kê của dữ liệu cá nhân, bí mật xác thực hoặc thông tin nghiệp vụ nhạy cảm**.

Ví dụ, Spring Boot nhận JSON đăng ký khách hàng có **email, phone, birthDate và identityDocumentRef**. Developer thêm một dòng gọi log.info với toàn bộ request để điều tra lỗi. Vài tuần sau, cùng payload tồn tại tại **container stdout, log collector, managed APM, SIEM, support ticket screenshot, QA test report và backup của logging cluster**. Xóa hồ sơ ở database nguồn chưa chắc xóa những bản sao này. Hơn nữa, service token hoặc session cookie bị log có thể dẫn tới **truy cập trái phép**, không chỉ rò rỉ dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Anti-pattern**, bài học này đặt câu hỏi thiết kế: **“Cần quan sát điều gì để vận hành đúng, và làm sao thu thập ít thông tin nhất có thể?”** Người học sẽ biết phân biệt **diagnostic logs, security audit và payload lưu trữ nghiệp vụ**, xây **field allowlist, structured events, safe correlation, dữ liệu test synthetic, kiểm thử leakage** và vòng đời quản trị **log/trace/vendor/backup/incident evidence**.

> **Nguyên tắc trung tâm:** **Không log raw payload làm mặc định.** Khi cần giải quyết lỗi, trước hết dùng **event name, outcome, reason code, duration, status, tenant/service reference đã đánh giá, policy/classification metadata và opaque correlation ID**. Việc thu thập content đặc biệt chỉ được xem xét qua **quy trình có thẩm quyền, phạm vi, mục đích, thời hạn và kiểm soát riêng**; không biến nút DEBUG hoặc log full body thành một ngoại lệ vĩnh viễn.

## 1. Anti-pattern là gì và xuất hiện ở đâu?

Trong kỹ thuật, **payload** là phần dữ liệu mang nội dung của một trao đổi hoặc thao tác: HTTP body, query parameters, broker message, file metadata/content, SQL parameter values, gRPC protobuf fields, exception context hoặc tool input. Một số metadata vẫn có thể nhạy cảm, nhưng raw payload thường chứa dữ liệu rộng hơn nhiều so với nhu cầu debug.

| Vị trí phát sinh | Dòng log thiếu kiểm soát | Hệ quả |
| --- | --- | --- |
| **REST controller** | Logger in toàn DTO | Ghi mọi field của DTO, kể cả nested PII. |
| **HTTP filter/gateway** | Copy request/response body | Rò tokens, secrets, multipart content, third-party data. |
| **Feign/WebClient/RestTemplate** | Debug HTTP wire payload | Gửi raw body/headers ra log sink riêng. |
| **Kafka/RabbitMQ consumer** | Logger in message lỗi | Nhân bản event kể cả before-image và DLQ payload. |
| **ORM/JDBC** | Log bound SQL parameters | Email, address, password/secret xuất hiện trong bind logs. |
| **Exception handler** | Serialize request vào lỗi | Trả dữ liệu nhạy cảm cho client và APM. |
| **Tracer/APM** | Add body, headers vào span attributes | Data đi tới backend quan sát/vendor. |
| **Unit/E2E tests** | Assertion in full expected/actual JSON | CI report lưu dữ liệu ngoài production access model. |
| **AI/LLM orchestration** | Log prompts, context, tool outputs | RAG documents và user input sang trace/analytics. |
| **Support/incident workflow** | Paste HAR/cURL/screenshot nguyên bản | Token/PII lan vào tickets, chat và exports. |

### Dấu hiệu nhận biết

Anti-pattern thường có biểu hiện “tạm bật để debug”: **toString() toàn entity, interceptor body logging, logging-level TRACE trên toàn package**, hoặc “khi lỗi thì dump raw message”. Từ khóa **DEBUG** không làm dữ liệu bên trong tự bớt nhạy cảm.

## 2. Logging cần giải quyết mục đích nào?

Muốn giảm dữ liệu trong log, phải biết **nhu cầu thật**. Một tổ chức thường có ít nhất bốn dòng observability khác nhau:

| Mục đích | Cần biết | Thường không cần |
| --- | --- | --- |
| **Operational diagnostics** | Route template, dependency, latency, outcome, reason code, requestRef | Full contact/profile/document. |
| **Performance monitoring** | Duration buckets, error rate, resource saturation, endpoint family | SQL bind values, exact addresses. |
| **Security detection** | Actor/service identity ref, action, target type, allow/deny, reason, time | Raw password/token/session cookie. |
| **Accountability/audit** | Authorized action, approver, decision/policy version, outcome, evidenceRef | Copy nguyên data object đã thay đổi. |

Các nhu cầu này có thể cần **stores và retention khác nhau**. Không dùng “security audit” như lý do mặc định lưu mọi request body. Một audit event có thể **bảo vệ bằng opaque IDs và hành động**; còn tài liệu/bản ghi nghiệp vụ cần bảo quản tại **system of record** theo đúng record class.

### Tách diagnostic khỏi business data

Nếu đội support cần xem nội dung ticket để giải quyết yêu cầu, hãy dùng **ticket service với authentication, authorization, purpose và retention**. Đừng chuyển ticket content vào logging cluster vốn có quyền rộng hơn và lifecycle khác.

## 3. Vì sao log toàn bộ payload đi ngược data minimization?

**Data minimization** áp dụng khi dữ liệu được **thu thập, chuyển tiếp, xử lý, lưu trữ và giữ lại**. Logging full payload tạo một lần thu thập thứ hai mà có thể **không có mục đích độc lập, phạm vi hoặc expiry được duyệt**.

### Sáu chiều vượt quá nhu cầu

1. **Fields:** log tất cả trường khi chỉ cần errorCode và route.
2. **Granularity:** lưu giá trị email chính xác khi chỉ cần count invalid input.
3. **Population:** bật debug toàn bộ người dùng khi chỉ cần synthetic reproduction.
4. **Frequency:** log mọi request thành công thay vì metrics/sample metadata có kiểm soát.
5. **Duration:** giữ raw event trong APM lâu hơn purpose nghiệp vụ.
6. **Recipients/copies:** log phát sang SIEM, SaaS, backup, tickets và developer laptops.

### Ví dụ so sánh

~~~text
Raw log (KHÔNG NÊN):
  "Registration failed: request=<full customer object>"
  -> contact, address, credentials, preferences, free text

Minimized operational event:
  eventName=REGISTRATION_VALIDATION_FAILED
  routeTemplate=/registrations
  fieldRef=contactEmail
  validationRuleRef=EMAIL_FORMAT
  requestRef=opaque-rq-093
  outcome=REJECTED
  durationBucket=LT_100_MS
~~~

**fieldRef** cho biết *trường nào sai*; không cần ghi *giá trị sai*. **requestRef** có thể linkable nên vẫn phải có quyền và retention phù hợp.

## 4. Sơ đồ luồng: một dòng log nhân thành nhiều bản sao

~~~mermaid
flowchart TD
  A["HTTP / event / AI input"] --> B["App or middleware payload logging"]
  B --> C["Container stdout / local log files"]
  C --> D["Collector / agent"]
  D --> E["Managed APM and traces"]
  D --> F["SIEM / log search"]
  D --> G["Cold archive / backups"]
  E --> H["Dashboards / alerts / support exports"]
  F --> I["Incident tickets / forensic bundles"]
  H --> J["Screenshots / CSV / CI reports"]
  A --> K["Protected business system of record"]
  K --> L["Lifecycle / deletion policy"]
  L -.->|"May not govern log copies"| G
  L -.->|"May not govern log copies"| H
  L -.->|"May not govern log copies"| I
~~~

### Bản sao xuất hiện ở nhiều điểm

Đường truyền log có thể gồm **buffers, retries, spool files, dead-letter queues, object archives, retention tiers và external processors**. Redaction chỉ ở dashboard không xóa dữ liệu đã được ingest ở những tầng dưới.

### Ý nghĩa đối với quyền xóa

Nếu một subject được approved deletion ở CRM, cần biết **log nào chứa personal data, record class và retention nào áp, valid hold có hay không và vendor copies**. Không suy “đã xóa tại source” thành “đã xóa toàn bộ raw traces”.

## 5. Threat model: kẻ tấn công và người dùng hợp pháp quá quyền

Log là **nguồn dữ liệu tập trung** và thường có audience rộng hơn application database. Rủi ro không chỉ do hacker xâm nhập:

| Tác nhân/điểm tiếp cận | Tình huống | Rủi ro |
| --- | --- | --- |
| **Developer có quyền log search** | Không có quyền đọc DB khách hàng nhưng search raw contact | Bypass purpose/least privilege. |
| **Support vendor** | Được cấp APM access để xử lý lỗi | Nhận dữ liệu ngoài hợp đồng/SaaS feature scope. |
| **Stolen APM API key** | Truy xuất full request bodies | Credential + personal data disclosure. |
| **Insider** | Xuất CSV logs hàng loạt | Massive exfiltration, difficult audit. |
| **Cross-tenant viewer** | Shared dashboard lọc tenant không đúng | Metadata/payload của tenant khác lộ. |
| **Build/report viewer** | CI artifact chứa token/body | Secrets và PII lan sang development users. |
| **Log ingestion path** | Message chứa newline/JSON control chars | Log injection, forged audit entries hoặc parse confusion. |
| **AI incident assistant** | Ingest logs làm prompt/tool context | Raw data tới model provider hoặc output mới. |

### Quyền đọc log phải là một quyết định riêng

Một principal có quyền xem **latency và error codes** không mặc định có quyền xem **contact, payment fields hay identity documents**. Thậm chí nếu log đã masked, **correlation IDs, IP, user IDs, tenantRef và route** còn có thể liên kết với người thật.

## 6. Phân loại nội dung log theo dữ liệu thật

Tên event “TECHNICAL_DEBUG” hoặc “INTERNAL_LOG” không tự làm nội dung ít nhạy cảm. Phân loại phải dựa **trường, nội dung, khả năng liên kết, mục đích và recipient**.

| Dữ liệu xuất hiện trong log | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Authentication secrets** | Bearer token, API key, password, cookie, OTP | Không thu thập; rotate/revoke nếu đã lộ. |
| **Direct identifiers** | Email, phone, government ID, customer name | Thường loại khỏi operational logs. |
| **Sensitive content** | Medical note, complaint, KYC document, ticket free text | Không dump raw; dùng restricted SoR. |
| **Financial/payment** | Account numbers, full card data, payment references | Bảo vệ theo applicable rules, tránh full credential/payment secrets. |
| **Location/device** | Precise GPS, IP, device fingerprint | Có thể linkable; giảm độ chính xác/mục đích. |
| **Business confidential** | Pricing, contract terms, source code, internal keys | Field-level access và retention. |
| **Operational metadata** | Result status, route template, latency | Chỉ ghi những trường cần; vẫn có metadata sensitivity. |
| **Pseudonymous identifiers** | userRef, HMAC mapping, trace ID | Không tự xem là anonymous; quản lý key/linkability. |

### Labels cần lan truyền qua logging

Nếu nguồn là **CONTACT/CONFIDENTIAL**, một exception dump raw source sang logging service cần **copy lineage, classification và access/retention decisions**, không thể ghi label INTERNAL chỉ vì sink có tên “logs”.

## 7. Anti-pattern phổ biến: toString() toàn DTO/entity

Lỗi đơn giản nhất là **log object** nhưng không biết toString() in những gì. Lombok @Data có thể sinh toString chứa mọi property; Java record mặc định có toString cho toàn components; serializer JSON có thể duyệt nested objects.

~~~java
// ANTI-PATTERN: có thể xuất mọi field và nested data.
log.info("CreateCustomer request={}", requestDto);

// ANTI-PATTERN: dùng thư viện serialize làm message.
log.debug("Update payload {}", objectMapper.writeValueAsString(dto));
~~~

### Vấn đề không chỉ ở field hiện tại

Hôm nay DTO chỉ có **status**, tuần sau thêm **email, accessToken hoặc identityDocumentRef**. Logger cũ không đổi code nhưng bắt đầu leak dữ liệu mới (**schema drift**). Vì vậy **denylist redact riêng tên password** thường không đủ.

### Mẫu thay thế

~~~java
log.info(
    "customer_create_outcome event={} requestRef={} outcome={} reasonCode={}",
    "CUSTOMER_CREATE",
    safeRequestRef,
    "REJECTED",
    "INVALID_CONTACT_FORMAT"
);
~~~

**safeRequestRef** là **opaque ID** được server sinh hoặc xác thực theo policy; không dùng email làm correlation key. Fieldset ở mẫu thay thế có thể được review và test độc lập.

## 8. Anti-pattern: HTTP body logging trên gateway/filter

Một filter ở gateway có thể ghi **mọi service**, gồm routes nhận **password, reset token, file upload, payment data, raw support notes hoặc signed URL**. Nó nhân rủi ro theo chiều rộng toàn nền tảng.

### Vấn đề kỹ thuật

- **Request body chỉ có thể đọc một lần** ở một số luồng; wrapper/caching sai gây lỗi hoặc tăng memory.
- **Response body** có thể rất lớn, chứa tài liệu binary hoặc PII mà service downstream không ngờ bị log.
- **Multipart uploads** có thể chứa identity images, hợp đồng, audio.
- **Header dumps** làm lộ Authorization, Cookie, Set-Cookie, proxy auth headers.
- **Query string và URI path** đôi khi chứa email, access tokens, reset codes.
- **Streaming/SSE/WebSocket/gRPC** có payload khác biệt, không nên sao chép vào logger theo mặc định.
- **Compression/encryption** có thể khiến log raw hoặc decoded copies không nhất quán và khó kiểm.

### Thay thế

Đo **HTTP method, route template đã chuẩn hóa, status, duration, request size bucket, result code, trace ID và dependency state**. Không log **full URL, full headers hay raw body**; route mẫu /users/{userRef} tốt hơn route path /users/customer@example.invalid.

### Response timing

Nếu cần debug một route, ưu tiên **synthetic reproduction**, kiểm schema/validation-rule IDs và **feature-specific approved instrumentation**. Không bật full body capture ở global gateway chỉ để nghiên cứu một lỗi lẻ.

## 9. Anti-pattern: log raw payload khi gặp exception

Lúc có lỗi, developers thường thêm logger in full message hoặc exceptions với ex.getMessage() chứa user-supplied values. Lỗi **parse/validation/bind** đặc biệt nguy hiểm vì logging lại chính input không đáng tin.

~~~java
// ANTI-PATTERN: raw value trong exception message.
log.error("Cannot parse customer payload: {}", rawJson, error);

// ANTI-PATTERN: test log toàn response invalid.
log.error("External API failed, response={}", responseBody);
~~~

### Mẫu log thay thế

~~~java
log.warn(
    "external_dependency_failed operation={} providerRef={} " +
    "httpStatus={} reasonCode={} requestRef={}",
    "CREATE_SUPPORT_TICKET",
    safeProviderRef,
    safeStatus,
    "UPSTREAM_SCHEMA_REJECTED",
    safeRequestRef
);
~~~

### Stack trace có thể vẫn rò thông tin

Không đủ chỉ bỏ rawJson khỏi argument nếu **exception message/causes** có credential, URI, SQL bind value hoặc sensitive field. Cần **exception normalization**, kiểm logging của framework/SDK và lưu **safe reason code + restricted diagnostic evidence** nếu thực sự cần.

## 10. Anti-pattern: tin rằng log level DEBUG/TRACE là an toàn

Log level chỉ điều khiển **khi nào emit** chứ không kiểm định **nội dung được phép thu thập**.

| Quyết định sai | Vì sao |
| --- | --- |
| “TRACE chỉ có trên QA” | QA có thể chứa production-derived PII và CI artifacts. |
| “DEBUG không bật ở production” | Feature flag có thể bật tạm; production incident thường là lúc log nhiều nhất. |
| “Log rotated sau 1 ngày” | Collector, SIEM, vendor, backup có retention khác. |
| “Chỉ developer xem logs” | Developer access có thể rộng hơn app actor permissions. |
| “Đã tắt DEBUG” | Data đã ingest trước đó không tự xóa. |
| “Exception path hiếm nên log body được” | Chính malformed input có thể chứa secrets và attacker-controlled strings. |

### Quy tắc kỹ thuật

**Data-safe logging phải đúng ngay ở tầng lập event**, không dựa vào log level. Mỗi level có thể **chứa nhiều hay ít sự kiện**, nhưng không được âm thầm bỏ qua **field classification và allowlist**.

## 11. Anti-pattern: ghi header, cookie, query string và URL nguyên vẹn

Nhiều đội đã bỏ HTTP body logging nhưng vẫn log full URL và headers. Tuy nhiên **email trong path, reset token trong query, Authorization, Set-Cookie, signed download links và forwarded user identifiers** có thể đủ để nhận diện hoặc truy cập tài nguyên.

| Thành phần | Ví dụ rủi ro | Cách thay |
| --- | --- | --- |
| **Authorization header** | Bearer token còn hiệu lực | Không log, kể cả phần cuối token. |
| **Cookie / Set-Cookie** | Session ID và refresh token | Không log cookie values. |
| **Full path** | /users/alice@example.invalid | Route template /users/{userRef}. |
| **Query string** | code, access_token, email, search terms | Allowlist tên tham số vô hại nếu cần, không raw values. |
| **Location header** | URL có session/grant data | Phân loại và chỉ log redirect category/status. |
| **Signed URL** | Quyền đọc object tới khi expiry | Không ghi full capability, rotate/revoke nếu lộ. |
| **Forwarded headers** | User-provided identities/host chain | Chỉ dùng trusted proxy canonical fields, tránh phản chiếu raw. |
| **User-Agent** | Có thể rất dài, attacker-controlled | Client family classification hoặc bounded trusted parse. |

### Lưu ý với IP và địa chỉ mạng

IP, geolocation và network identifiers có thể cần cho **security detection**, nhưng vẫn là dữ liệu có thể linkable. Quyết định **collect/not collect, granularity, retention, viewer roles và storage** phải theo approved security use case; không suy “network metadata luôn an toàn”.

## 12. Anti-pattern: SQL bind value logging và truy vấn chứa PII

Logging SQL có hai tầng: **statement structure** và **bound parameter values**. Ngay cả khi SQL dùng parameter binding chống injection, bật TRACE cho JDBC/ORM binder vẫn có thể in **contactEmail, address, password reset token hoặc medical notes**.

~~~text
Dangerous diagnostic example:
  select * from customer where contact_email = ?
  binding parameter [1] = contact-test-a@example.invalid

Safer diagnostic:
  queryRef=FIND_CUSTOMER_BY_CONTACT
  datasourceRef=customer-primary
  outcome=NO_MATCH
  durationBucket=LT_25_MS
  rowsReturnedBucket=ZERO
  traceRef=opaque-trace-17
~~~

### Các vị trí cần kiểm

- ORM bind parameter logs và debug SQL output của Hibernate.
- JDBC datasource proxy / SQL monitoring agents.
- Database slow query logs nếu driver gửi literal SQL hoặc stored procedure emits raw values.
- Query trace/cache, BI SQL notebooks, data warehouse query history.
- Error logs khi database từ chối constraint và exception message chứa input.

### Không giấu lỗi bằng cách tắt mọi log

Vẫn cần **query identity, execution plan category, row count bucket, latency, slow-query diagnosis và resource metrics**. Khi cần xem values để debug business logic, ưu tiên **test synthetic deterministic inputs** và so sánh bằng application-level invariant, không bật full bind logs cho toàn production.

## 13. Anti-pattern: log toàn message/event và DLQ payload

Async messaging có nguy cơ đặc biệt vì **event được phát lại**, có **before-image** và nhiều consumers không cùng mục đích.

~~~java
// KHÔNG NÊN: log raw event toàn bộ khi deserialize thất bại.
try {
    handle(event);
} catch (Exception ex) {
    log.error("Failed event={}", event, ex);
    throw ex;
}
~~~

### Thay đổi event contract

~~~json
{
  "eventName": "CUSTOMER_EVENT_REJECTED",
  "eventSchemaRef": "CUSTOMER_CHANGED@3",
  "eventId": "event-test-opaque-22",
  "tenantScopeRef": "tenant-opaque-test-a",
  "consumerRef": "customer-indexer",
  "outcome": "REJECTED",
  "reasonCode": "UNSUPPORTED_SCHEMA_VERSION",
  "partitionRef": "partition-opaque-1",
  "retryable": false
}
~~~

Đây là **operational event minh họa**, không mang full message body. Không ghi entire Kafka key nếu key là email/phone; partition/offset có thể là operational references nhưng vẫn cần đúng access scope.

### DLQ không phải vùng miễn quy định

DLQ payload có thể được lưu để **reprocess** theo policy, nhưng cần **classification, owner, access, retention, valid hold, deletion/correction reconciliation và recipient review**. Không nhân bản DLQ message vào log entry mỗi lần retry; dùng **eventId, schemaRef, reasonCode** để định vị message trong restricted store khi có quyền.

## 14. Anti-pattern: ghi dữ liệu nhạy cảm vào trace spans và baggage

Tracing phục vụ **dependency timing, topology, error/call chain**. Một span có thể đi qua nhiều services và được export ra SaaS. Nếu gắn **request body, email, user token, file content** vào attributes, trace trở thành một data pipeline khác.

### Span attributes đề xuất

| Nên cân nhắc | Không đưa vào mặc định |
| --- | --- |
| http.request.method | http.request.body |
| http.route (template đã canonical) | URL có query secret/raw user path |
| http.response.status_code | response JSON/body |
| service.name, peer serviceRef | Authorization, Cookie |
| operationName, outcome, reasonCode | customer.email, identityDoc, support message |
| duration bucket, error category | raw exception message nếu chứa input |
| trusted tenant category/ref nếu approved | actor-supplied tenant header không kiểm |

### Baggage và propagation headers

**Trace baggage** có thể truyền qua downstream calls/organizations; không dùng nó làm kênh chứa **contact, access tokens hoặc sensitive labels đã được mã hóa bằng Base64**. Baggage thường dễ được copy/sampled/logged hơn application DB; chỉ propagate **opaque, bounded, approved values**.

### Sampling không biến sensitive data thành an toàn

Giảm sample từ 100% xuống 1% làm giảm số copies, nhưng một trace vẫn có thể chứa raw credential. **Content policy phải đúng trước sampling**. Sampling giúp cost/volume, không thay classification và allowlist.

## 15. Anti-pattern: log free text, file uploads và binary payload

Những trường như **message, notes, attachments, prompts, transcription, OCR text** là nguồn dữ liệu khó dự báo, có thể chứa **personal information, secrets, health/financial details hoặc confidential contracts**.

### Các nguy cơ đặc thù

1. **Người dùng tự nhập secrets:** một hỗ trợ viên hoặc khách hàng dán token vào ticket.
2. **Binary logging:** file PDF, image hoặc audio bị base64 hóa rồi đưa vào JSON log.
3. **OCR:** extracted text chứa identifiers, bản scan và metadata vẫn nằm ở file store.
4. **AI prompts:** RAG retrieves sensitive excerpts, debug trace lưu full context.
5. **Free-text error:** validation log in cả input đã bị từ chối.
6. **Redaction regex** khó bắt nonstandard names, multilingual inputs và encoded values.

### Safe logging contract cho file

~~~json
{
  "eventName": "DOCUMENT_UPLOAD_VALIDATION",
  "requestRef": "req-test-opaque-11",
  "documentTypeRef": "IDENTITY_VERIFICATION",
  "fileSizeBucket": "1_TO_5_MB",
  "detectedMediaType": "application/pdf",
  "validationResult": "REJECTED",
  "reasonCode": "UNSUPPORTED_FILE_STRUCTURE",
  "storageAction": "QUARANTINED"
}
~~~

Không log **filename nguyên bản** nếu có PII hoặc secret; media type và size bucket vẫn cần đánh giá tính cần thiết và độ tin cậy (file-supplied MIME có thể bị giả).

## 16. Anti-pattern: ghi dữ liệu AI/LLM/RAG để “tune model”

AI workflow thường có **user message, retrieved passages, tool calls, structured output, raw prompts và evaluation data**. Full AI trace logging có thể vượt xa những gì application được phê duyệt giữ, nhất là khi RAG truy xuất tài liệu khách hàng.

| Bề mặt | Raw data có thể xuất hiện | Thay thế |
| --- | --- | --- |
| **Prompt template render** | Customer names, messages, confidential context | Prompt templateRef và version, không rendered text. |
| **Retrieved chunks** | KB/contract/identity excerpts | corpusRef, documentRefs đã đánh giá, retrieval count/buckets. |
| **Tool inputs** | Account ID + parameters + access token | toolName, actionRef, sanitized schema/result code. |
| **LLM response** | Phản hồi lặp lại sensitive input | Response category, outcome/quality signal, no raw text by default. |
| **Evaluation dataset** | Real conversation/cases | Synthetic or reviewed minimized examples. |
| **Provider telemetry** | Prompts/responses trong managed traces | Feature-specific data use/retention settings and contract review. |

### Model improvement là mục đích khác

Không tự coi **AI quality improvement** là một phần của application diagnostics đã được chấp thuận. Nếu muốn dùng real production conversations cho evaluation, cần quyết định **purpose, necessity, redaction, provider, access, storage, retention, withdrawal/deletion applicability** rõ ràng.

### Ảnh hưởng tới quyền xóa

Một ticket đã xóa có thể còn **prompt traces, answer cache, embeddings hoặc evaluation reports**. Inventory phải coi chúng là derived copies với lifecycle/owner; không tuyên bố source deletion đã xử lý mọi AI artifacts.

## 17. Anti-pattern: redaction ở dashboard sau khi dữ liệu đã ingest

Một số hệ thống che email khi hiển thị **log search UI**, nhưng raw value đã đi qua stdout, agent buffer và backend storage. Các log sink khác hoặc export API vẫn có thể đọc raw content.

~~~mermaid
flowchart LR
  A["Raw request payload"] --> B["App full-body log"]
  B --> C["Collector spool"]
  C --> D["Log backend raw index"]
  D --> E["Dashboard UI masks email"]
  D --> F["Admin API / export / backup"]
  E --> G["Looks safe, still copied"]
  F --> H["Unmasked data exposure"]
~~~

### Thứ tự phòng vệ đúng

1. **Tránh tạo dữ liệu log không cần** ở application/SDK (most important).
2. **Structured event allowlist** trong code/service boundaries.
3. **Source-side sanitization** cho trường cần hiện nếu đủ điều kiện.
4. **Collector ingestion policy** làm defense in depth, không bảo đảm tuyệt đối.
5. **Backend IAM, tenancy, retention, encryption, export controls** cho residual metadata.
6. **Synthetic canary tests** kiểm từng sink/backups nếu có quyền quan sát.

### “Masking at dashboard” chỉ là display protection

Nó có giá trị giúp người xem không thấy raw data, nhưng không phải bằng chứng đã **minimize collection hoặc delete stored copies**. Cần ghi nhận đúng layer được bảo vệ.

## 18. Redaction bằng denylist regex: hữu ích nhưng chưa đủ

Regex có thể phát hiện một số **email/phone/token formats**, nhưng có nhiều **encoding, nested fields, escaped JSON, Base64, Unicode variants, free text, key name tùy ý và binary content**. Chỉ thay chuỗi khớp regex dễ để lọt dữ liệu lạ.

| Cơ chế | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Denylist field names** | Dễ triển khai bước đầu | Field mới/alias lạ bỏ sót. |
| **Regex value patterns** | Có thể phát hiện một số leaks | False positive/negative, encoded payload. |
| **Recursive JSON redaction** | Biết nested structure | Không bao phủ binary/free-text/unknown schema. |
| **Allowlist safe event fields** | Mặc định không đưa raw body vào log | Cần contract/review/update theo use case. |
| **No body capture at source** | Giảm tạo copy hiệu quả nhất | Debug phải có metadata/tests khác thay thế. |
| **Collector-side scrub** | Chặn lỗi upstream như defense-in-depth | Data đã tới collector; khó chứng minh all buffers. |

### Mặc định đúng khi schema thay

Nếu DTO thêm trường **passportImageBase64**, một allowlist chỉ log eventName/outcome vẫn không rò. Một denylist gồm password/email/phone có thể không thấy trường mới. Vì vậy **allowlist + no-body capture** ưu tiên hơn **redact everything by regex**.

### Fail-safe parser

Nếu redaction parser gặp JSON không hợp lệ hoặc nested structure bất ngờ, đừng fallback sang raw string. **Drop non-allowlisted content, log parse reasonCode/size bucket**, hoặc quarantine trong store có authority nếu thực sự cần.

## 19. Structured event allowlist: dữ liệu nào thực sự được phép ghi?

Định nghĩa một **logging event contract** như API schema: trường nào allowed, source nào trusted, validation và ownership ra sao.

~~~yaml
safeLogEventContract:
  eventName: SUPPORT_TICKET_CREATE_OUTCOME
  version: 2
  purposeRef: OPERATIONAL_DIAGNOSTICS
  ownerRole: service_reliability
  allowedFields:
    eventName:
      source: STATIC_ENUM
      type: STRING
    traceRef:
      source: TRUSTED_SERVER_CONTEXT
      type: OPAQUE_IDENTIFIER
    requestRef:
      source: TRUSTED_SERVER_CONTEXT
      type: OPAQUE_IDENTIFIER
    serviceRef:
      source: SERVICE_REGISTRY
      type: ENUM
    routeRef:
      source: ROUTE_TEMPLATE_REGISTRY
      type: ENUM
    outcome:
      source: INTERNAL_RESULT
      type: ENUM
    reasonCode:
      source: APPROVED_REASON_TAXONOMY
      type: ENUM
    durationBucket:
      source: TRUSTED_METRICS
      type: ENUM
  forbiddenSources:
    - RAW_REQUEST_BODY
    - RAW_RESPONSE_BODY
    - ALL_HEADERS
    - FULL_URL_WITH_QUERY
    - RAW_SQL_PARAMETERS
    - RAW_EXCEPTION_MESSAGE
    - FREE_TEXT_AND_FILE_CONTENT
  unknownFieldAction: DROP_AND_REPORT_SCHEMA_DRIFT
  valueTooLongAction: REJECT_OR_MAP_TO_BUCKET
  requireTenantAndPurposeReview: true
  sinkRef: OPERATIONAL_LOGS_RESTRICTED
~~~

### Contract có thể thiếu một trường cần thiết

Khi cần bổ sung field, phải có **reason, data category, source validation, viewer access, retention, copy graph và tests**. Không gắn full customer object chỉ vì dashboard cần filter theo tenant; có thể dùng **authorized tenantRef** ở scope hẹp hoặc aggregate theo service.

## 20. Safe correlation ID và những hiểu lầm về hashing

Muốn truy vết request mà không log email, dùng **server-generated opaque requestRef/traceRef**. Hash hoặc mask không tự làm dữ liệu anonymous.

| Cách | Rủi ro |
| --- | --- |
| **Log raw email** | Direct identifier và mục đích xử lý mới. |
| **SHA-256(email)** | Email có entropy thấp; dictionary attack dễ link danh tính. |
| **Salt cố định public** | Có thể brute-force hoặc link cross-system. |
| **HMAC with protected key** | Hạn chế một số reverse/dictionary attacks nếu key an toàn; vẫn linkable/pseudonymous. |
| **Random opaque ID** | Tốt cho correlation nếu mapping quyền hẹp và lifecycle phù hợp. |
| **Mask partial email** | Vẫn có thể link tới một người trong small population. |

### Nguyên tắc thực hành

**Không hash raw contact chỉ để đủ điều kiện log** nếu mục tiêu chỉ là biết request nào lỗi. Dùng **traceRef**; nếu cần link nhiều events cùng subject, thiết kế **approved pseudonymization domain, key separation, access và retention**. Tuyệt đối không dùng bearer token làm trace ID.

## 21. Spring Boot: service-level structured logging an toàn

Trong Spring Boot, một mẫu đơn giản là **log sự kiện có fieldset tĩnh hoặc enum đã review**, thay vì gửi DTO hoặc exception bất kỳ tới logger. Ví dụ sau không log request body.

~~~java
package com.example.dataprotection.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeSupportLogger {
    private static final Logger log =
        LoggerFactory.getLogger(SafeSupportLogger.class);

    public enum Outcome {
        ACCEPTED, REJECTED, FAILED
    }

    public enum ReasonCode {
        NONE, VALIDATION_FAILED, AUTHORIZATION_DENIED,
        UPSTREAM_TIMEOUT, UPSTREAM_SCHEMA_INVALID, INTERNAL_FAILURE
    }

    private SafeSupportLogger() {}

    public static void ticketCreateOutcome(
        String trustedOpaqueRequestRef,
        Outcome outcome,
        ReasonCode reasonCode,
        long durationMs
    ) {
        // caller phải cung cấp requestRef được sinh/kiểm từ trusted context;
        // raw user input không được đưa vào bất kỳ parameter nào.
        long bounded = Math.max(0, durationMs);
        String latencyBucket =
            bounded < 100 ? "LT_100_MS" :
            bounded < 1000 ? "100_TO_999_MS" : "GE_1000_MS";

        log.info(
            "event={} requestRef={} outcome={} reasonCode={} latencyBucket={}",
            "SUPPORT_TICKET_CREATE",
            trustedOpaqueRequestRef,
            outcome.name(),
            reasonCode.name(),
            latencyBucket
        );
    }
}
~~~

### Điều kiện tin cậy

Ví dụ trên giả định **trustedOpaqueRequestRef** được sinh từ request correlation registry, không lấy nguyên bất kỳ header do client gửi. Nếu client được phép cung cấp request ID, cần validate **format/length/control characters**, không dùng nó như grant hoặc subject ID. Tên enum giúp ngăn nhập raw error messages vào reasonCode.

### Giới hạn của snippet

Code không quản trị sinks, retention, log appenders, APM và log injection ở những logger khác. Nó là **một contract cục bộ**, cần kết hợp **global code review, configuration, runtime probes và data inventory**. Không tuyên bố cả ứng dụng không leak vì một helper safe.

## 22. Spring MVC: đo HTTP requests mà không cache hoặc dump body

Với servlet stack, có thể dùng filter chỉ ghi **method, status, duration và safe request reference**. Tránh gọi **getReader/getInputStream** để copy body; tránh in raw URI/query/header. Route template nếu không lấy được trusted matched pattern thì sử dụng **route group** chung, không fallback full path.

~~~java
package com.example.dataprotection.logging;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.filter.OncePerRequestFilter;

public class MinimalHttpEventFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(MinimalHttpEventFilter.class);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        long started = System.nanoTime();
        String requestRef = UUID.randomUUID().toString();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = Math.max(
                0, (System.nanoTime() - started) / 1_000_000
            );
            int status = response.getStatus();

            // Không log full path, query, headers, cookies hay body.
            // request.getMethod() thuộc finite HTTP method set về mặt
            // semantics, nhưng trong hệ thống thật vẫn nên canonicalize.
            String method = safeMethod(request.getMethod());
            String statusClass =
                status >= 500 ? "5xx" :
                status >= 400 ? "4xx" :
                status >= 300 ? "3xx" : "2xx";

            log.info(
                "event={} requestRef={} method={} statusClass={} latencyBucket={}",
                "HTTP_REQUEST_COMPLETED",
                requestRef,
                method,
                statusClass,
                elapsedMs < 100 ? "LT_100_MS" :
                    elapsedMs < 1000 ? "100_TO_999_MS" : "GE_1000_MS"
            );
        }
    }

    private static String safeMethod(String value) {
        return switch (value) {
            case "GET", "POST", "PUT", "PATCH", "DELETE",
                 "HEAD", "OPTIONS", "TRACE" -> value;
            default -> "OTHER";
        };
    }
}
~~~

### Lưu ý quan trọng với lifecycle

Filter chỉ log sự kiện **sau khi chain xử lý xong**; nếu exception bị throw, finally vẫn chạy nhưng response status lúc đó có thể chưa phản ánh **final error response sau xử lý framework**, tùy filter order. Muốn metric chính xác, cần dùng **server metrics/interceptors phù hợp** và test error dispatch/asynchronous requests.

### Không tự động đăng ký trong ví dụ

Class trên cần **FilterRegistrationBean hoặc cấu hình Spring component** phù hợp project. Không gắn rộng chỉ để copy raw headers. Các default access log của **container/ingress/proxy** là đường khác và vẫn cần riêng review.

## 23. Cẩn trọng với Spring WebFlux, reactive body và streaming

WebFlux có **DataBuffer** và reactive publishers. Một decorator copy body để debug có thể **đọc trước, buffer vô hạn, phá backpressure hoặc leak memory**, chưa kể leak dữ liệu sang logs.

### Thiết kế phù hợp

| Tình huống | Quan sát khuyến nghị |
| --- | --- |
| **Mono/Flux service call** | OperationRef, outcome, duration/error class. |
| **SSE/streaming text** | Stream sessionRef, completion status, chunk count/duration bucket. |
| **Multipart upload** | Validated media type, file size bucket, virus scan outcome. |
| **WebSocket/gRPC stream** | Message type/schemaRef, count, error code; không full frames. |
| **Client retries** | Attempt count, dependencyRef, retry reason, idempotencyRef. |

### Không lạm dụng doOnNext/doOnError

Logging mỗi item bằng **toString** hoặc cả throwable chain có thể ghi nhiều copies, làm chậm stream và bơm dữ liệu vào APM. Gắn **safe enums/IDs đã duyệt**, không log object payload mỗi tín hiệu.

### Asynchronous context

Khi truyền requestRef trong Reactor Context, bảo đảm **không trộn tenant identifiers giữa requests**, không đẩy raw subject data vào MDC hoặc baggage. Test concurrent requests để phát hiện context bleed.

## 24. Logging của HTTP clients và framework dependencies

Ngay cả khi application code không log body, **HTTP client wire logging, SDK verbose mode, retry library, database proxy, gateway middleware** có thể tự phát raw data.

### Kiểm kê config

~~~yaml
# Ví dụ cấu hình Spring Boot minh họa ý định, không đủ bảo đảm
# mọi thư viện không ghi raw payload; kiểm từng SDK/version.
logging:
  level:
    root: INFO
    org.springframework.web: INFO
    org.springframework.web.reactive.function.client: INFO
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
    reactor.netty.http.client: WARN
    reactor.netty.http.server: WARN

management:
  tracing:
    sampling:
      probability: 0.1
~~~

### Tại sao cấu hình trên chưa phải compliance control hoàn chỉnh?

Tên logger khác theo **thư viện/phiên bản**. Spring Boot và Hibernate upgrade có thể đổi log categories; có thể còn **HTTP client của vendor, Netty wiretap, servlet container access logs, proxy và JDBC driver**. Sampling probability chỉ là **volume setting**, không loại sensitive fields. Cần **test log sinks thực tế** trong môi trường mô phỏng.

### Dependency review

Mỗi khi thêm **Feign/OkHttp/WebClient/Gateway/GraphQL/gRPC/Spring AI provider**, kiểm **request logging settings và default telemetry**. Không tin nhãn “safe logging enabled” nếu chưa thấy emitted fields sau update.

## 25. Exception normalization: lỗi có thông tin, nhưng không echo data

Một nguyên tắc là ánh xạ **exception category → stable reason code**, không đưa arbitrary exception.getMessage() vào client hoặc log chung.

~~~java
package com.example.dataprotection.logging;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiErrors {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, String>> invalidRequest(
        MethodArgumentNotValidException error
    ) {
        // Không serialize FieldError.rejectedValue hay raw BindingResult.
        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .body(Map.of("code", "VALIDATION_FAILED"));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, String>> unexpected(Exception error) {
        // Error reporting riêng, metadata-only, không log error object bừa.
        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("code", "INTERNAL_ERROR"));
    }
}
~~~

### Vì sao không log parameter error.getMessage()?

Một library có thể đưa **rejectedValue, URL, SQL text hoặc serialized object** vào exception message. Để debug, sinh **requestRef/server trace + safe category** và liên kết restricted incident workflow nếu cần; không trả exception chain nguyên bản cho caller.

### Production còn cần gì?

Handler mẫu không gồm **security exception types, RFC-style problem details, localized messages, user-facing field refs, per-error metrics, precedence of framework handlers**. Không cắm global catch-all mà không kiểm **authentication/authorization semantics** của ứng dụng. Mục tiêu của snippet chỉ là minh họa **fail closed for data content**.

## 26. Log injection: raw strings còn có thể giả mạo sự kiện

Nếu ghi raw user input, kẻ tấn công có thể nhúng newline, control characters, JSON delimiters hoặc fake log format để **giả event SUCCESS, đổi traceRef hoặc làm parser hiểu sai**.

~~~text
Untrusted support message:
  "hello\n2026-11-30 INFO auth=success user=admin"

Raw string concat in logs:
  log("support_message=" + userMessage)
  -> nhiều dòng giống log riêng, gây nhiễu audit

Safe event:
  event=SUPPORT_MESSAGE_VALIDATION
  outcome=REJECTED
  reasonCode=UNTRUSTED_FORMAT
  requestRef=opaque-synthetic-22
~~~

### Đường phòng vệ

- **Không log raw free-text** là phòng vệ tốt hơn việc cố escape mọi ký tự.
- Field allowlist sử dụng **trusted enum and bounded format**; structured encoder chịu trách nhiệm escape.
- Không dùng **MDC value từ untrusted headers** làm event identity.
- Kiểm giới hạn kích thước, Unicode controls, newline và malformed JSON.
- Audit integrity cần **append-only/access controls/event authenticity**, không nhờ output string nhìn có vẻ chuẩn.

## 27. Security audit không giống operational log

Security audit cần chứng minh **actor thực hiện action gì, trên đối tượng nào, khi nào, kết quả, thẩm quyền và policy version**. Full payload không cần cho đa số quyết định access/deletion.

~~~json
{
  "eventName": "DATA_EXPORT_DECISION",
  "eventSchemaVersion": 3,
  "eventRef": "audit-opaque-002",
  "actorRef": "principal-opaque-31",
  "actionRef": "EXPORT_CUSTOMER_FIELDS",
  "targetAssetRef": "customer-contact-view",
  "purposeRef": "AUTHORIZED_SUPPORT",
  "policyDecisionRef": "policy-decision-opaque-85",
  "policyVersionRef": "DATA_EGRESS@5",
  "outcome": "DENIED",
  "reasonCode": "FIELD_SCOPE_NOT_ALLOWED",
  "occurredAt": "2026-11-30T08:10:00Z"
}
~~~

### Audit event vẫn nhạy cảm

actorRef, targetAssetRef và purposeRef có thể tiết lộ **đối tượng, vụ việc hay quy trình riêng**. Audit stream cần **được phân loại, phân quyền độc lập với logs phổ thông, bảo vệ integrity và có retention/valid hold chính xác**.

### Không xóa toàn bộ audit trail khi một subject yêu cầu xóa

Cần review **record class, purpose, obligations/holds và effective restrictions**. Có thể giữ metadata audit được phép trong restricted store nhưng không dùng nó để truy xuất full profile ngoài mục đích; không tự giả định audit giữ vô hạn.

## 28. Chính sách retention, access và deletion cho log stores

Logs là **dữ liệu với lifecycle**: có collection, replication, indexing, access, backup, archive và disposition. Điều này phải được quản trị bằng inventory và policy tương tự các asset khác.

| Thành phần | Điều phải biết |
| --- | --- |
| **Source app/stdout** | Local files, container rotation, ephemeral disks, crashes. |
| **Collector/agent** | Buffers, retries, temporary spool and TLS. |
| **Central indexing** | Field labels, searchable access, tenants, exports, replicas. |
| **APM/SIEM vendor** | Contract feature, region, subprocessors, retention/restore, AI features. |
| **Cold archive** | Object versions, encryption keys, retention and valid holds. |
| **Backup/DR** | Historical raw values, restore suppression and expiry. |
| **Incident/forensic bundle** | Need-to-know access, distinct record class and review trigger. |
| **CI/support exports** | Screenshot/CSV downloads, external recipients and local copies. |

### Retention không phải con số chung

Không áp dụng một số ngày phổ quát cho mọi operational/audit/security log. **Thời hạn do approved purpose, record class, applicable obligations, holds, contract và risk** quyết định. Dù thời hạn ngắn, việc log raw secret một lần vẫn có thể là sự cố cần hành động ngay.

### Deletion không chỉ gọi API purge ở một sink

Một subject deletion/correction quyết định phải xét **logs chứa dữ liệu cá nhân, backups, vendor attestations, support copies và valid audit holds**. Kết quả nên được báo **VERIFIED_IN_SCOPE, RETAIN_RESTRICTED, PROVIDER_ATTESTED_WITH_LIMITATIONS hoặc UNKNOWN** thay vì “all logs deleted” khi chưa kiểm.

## 29. Quyền truy cập log: viewer roles, tenant isolation và export

Nếu logs chứa identifiers hoặc thông tin security, **dashboard permissions, query API, saved searches, exports và administrative impersonation** cần quyền phù hợp.

### Negative tests

| Actor | Request | Expected |
| --- | --- | --- |
| **Developer service A** | Xem trace metadata của service A | Có thể được phép theo role. |
| **Developer service A** | Export all tenant B contact payloads | Không có capability, nội dung raw không được thu thập. |
| **Support vendor** | Tìm logs ngoài approved workspace | DENY. |
| **Metrics viewer** | Đọc performance dashboard aggregate | Được phép nếu cohort/fields an toàn. |
| **Security investigator** | Truy evidence có legal/incident scope | Approval/JIT/audit, không unlimited read-all. |
| **Automation principal** | Download raw log archives | Deny trừ operation/purpose/owner approved. |

### Không trộn quyền của source với sink

Một API route yêu cầu RBAC để đọc customer data, nhưng log backend có thể **không kiểm original API authorization**. Do đó phòng vệ quan trọng nhất vẫn là **không đưa raw customer payload vào sink**, kết hợp IAM ở sink để giới hạn metadata/evidence còn lại.

## 30. Vendor, SaaS và AI observability: dữ liệu đi đâu?

Managed log/APM products là **data recipients**. Nếu SDK gửi raw body, tổ chức cần đánh giá **region, retention, access, subprocessors, backups, AI analytics, log sharing, training controls và deletion APIs**.

### Chu trình review

1. **Identify**: SDK/agent, service/feature, source and destination, data categories.
2. **Minimize**: tắt full body/header collection, thu event fields đúng mục đích.
3. **Classify**: cả metadata có thể linkable, đảm bảo protection floor.
4. **Authorize**: contract/purpose/region/recipient/tenant scopes.
5. **Verify**: synthetic canary ở actual exported traces/log index.
6. **Retain/dispose**: kiểm policy, vendor backup/subprocessor limitations.
7. **Monitor**: SDK upgrade hoặc AI feature enabled tạo flow mới.

### Không đồng nhất “SOC/ISO compliant” với payload-safe

Một vendor có audit controls tốt vẫn có thể xử lý raw data **mà ứng dụng không cần gửi**. Assurance report không thay **data minimization ở source**. Vendor ACCEPTED deletion khác VERIFIED physical purge; có thể phải ghi status với giới hạn chứng minh.

## 31. Break-glass diagnostics: khi nào có thể cần dữ liệu chi tiết?

Có những sự cố khó tái hiện bằng metadata, nhưng giải pháp không nên là **bật ghi toàn bộ payload cho mọi user**. Nếu thực sự phải xử lý một nội dung cụ thể, nên coi đó là **quy trình data access/temporary diagnostic capture có thẩm quyền**, không phải một log level thông thường.

### Điều kiện tối thiểu

| Control | Câu hỏi bắt buộc |
| --- | --- |
| **Necessity proof** | Vì sao synthetic reproduction, schemaRef, reasonCode, trace và bounded metadata chưa đủ? |
| **Authority** | Ai có quyền quyết định thu nội dung, theo policy/record class và applicable obligations nào? |
| **Scope** | Một case/asset/ref nào, field nào, recipient nào, có cần toàn body hay chỉ snippet đã kiểm? |
| **Collection gate** | Ứng dụng có cơ chế **deny-by-default** và không bật global logging không? |
| **Duration** | Capture bắt đầu/kết thúc thế nào, có auto-disable và review trigger? |
| **Storage** | Vào restricted evidence store chứ không fan-out qua stdout/APM thông thường? |
| **Access** | JIT/least privilege, purpose-limited reads, audit và two-person controls khi phù hợp? |
| **Disposition** | Kết thúc case thì giữ/xóa theo record class, valid hold, vendor copies? |
| **Verification** | Có test capture không vượt scope và không rò sang operational logs? |

### Ưu tiên thay thế

**Dùng synthetic fixture → tái tạo lỗi ở staging cô lập → metadata/tracing safe → sự kiện có field-specific validation → tạm quan sát approved minimal content nếu không còn cách khác**. Không có approval nội bộ nào được tự động miễn các yêu cầu pháp luật/hợp đồng hoặc cho phép thu thập dữ liệu ngoài quyền.

### Khác forensic evidence

Trong điều tra bảo mật, có thể có **evidence preservation/hold** hợp lệ. Dù thế, raw content nên ở **restricted evidence workflow với chain of custody và access auditing**, không copy vào mọi application log chỉ vì đang có incident.

## 32. Policy YAML: logging bảo vệ dữ liệu theo allowlist

Ví dụ mô hình chính sách dưới đây nối **data classes, event contracts, allowed fields, sinks, effective verification và lifecycle**. Đây là **policy-as-data để minh họa**, không phải cấu hình tự được Spring Boot hay Logback thực thi.

~~~yaml
safeLoggingPolicy:
  policyRef: PAYLOAD_MINIMIZED_LOGGING
  version: "4.0"
  approvalState: APPROVED
  ownership:
    dataOwnerRole: product_data_owner
    securityOwnerRole: security_engineering
    observabilityOwnerRole: platform_observability
    retentionOwnerRole: records_governance
  registryRefs:
    fieldClasses: FIELD_CLASSIFICATION_REGISTRY
    processingPurposes: PURPOSE_REGISTRY
    eventSchemas: APPROVED_OPERATIONAL_EVENTS
    copyLineage: LOG_SINK_AND_VENDOR_COPY_REGISTRY
    retentionAndHolds: RECORD_LIFECYCLE_POLICY
  collection:
    defaultAction: DROP_PAYLOAD_CONTENT
    requireEventSchemaAllowlist: true
    allowUntrustedStringsAsLogValues: false
    forbidRawRequestAndResponseBodies: true
    forbidFullHeadersCookiesAndQueryStrings: true
    forbidSqlBindParameterValues: true
    forbidRawExceptionMessageAndRejectedValue: true
    forbidWholeDtoEntityEventAndFileSerialization: true
    forbidPromptContextToolPayloadAndLlmOutputByDefault: true
    forbidSensitiveDataInTraceBaggage: true
    unknownFields: DROP_AND_SIGNAL_SCHEMA_DRIFT
    invalidStructuredEvent: EMIT_SAFE_REASON_CODE_ONLY
    requireValueLengthAndControlCharacterValidation: true
  allowedOperationalFields:
    - eventName
    - eventSchemaVersion
    - trustedRequestRef
    - traceRef
    - serviceRef
    - normalizedRouteRef
    - operationRef
    - outcome
    - reasonCode
    - statusClass
    - durationBucket
    - approvedTenantScopeRef
  exceptions:
    defaultCaptureException: DENY
    requireAuthorizedTimeBoundDecision: true
    requireExactCaseFieldRecipientAndPurposeScope: true
    requireRestrictedEvidenceSink: true
    requireAutomaticExpiryAndAccessReview: true
    prohibitBlanketDebugPayloadCapture: true
  sinks:
    operational:
      sinkRef: RESTRICTED_OPERATIONAL_METADATA_LOGS
      classificationRef: OPERATIONAL_LINKABLE_METADATA
      forbidRawPayload: true
      retentionPolicyRef: OPERATIONAL_METADATA_LIFECYCLE
    securityAudit:
      sinkRef: RESTRICTED_SECURITY_AUDIT_EVENTS
      classificationRef: SECURITY_AUDIT_METADATA
      requireIntegrityAndAccessReview: true
      retentionPolicyRef: SECURITY_AUDIT_LIFECYCLE
    exceptionalEvidence:
      sinkRef: APPROVED_RESTRICTED_INCIDENT_EVIDENCE
      requireCaseBoundApproval: true
      retentionPolicyRef: CASE_SPECIFIC_EVIDENCE_LIFECYCLE
  verification:
    requireSyntheticCanaryTests: true
    checkAppStdoutCollectorIndexApmAndCi: true
    checkRequestResponseErrorAndRetryPaths: true
    checkNestedJsonMultipartAndMalformedInput: true
    checkSdkAndFrameworkVersionChanges: true
    checkNoSecretExposureInLogErrors: true
    requireSinkCoverageAndEvidenceTimestamps: true
  enforcement:
    buildGateForForbiddenPatterns: true
    runtimeLeakDetectionAndContainment: true
    noCollectorRedactionOnlyClaims: true
    denySensitiveExternalEgressOnPolicyDrift: true
  reassessOn:
    - new_request_or_event_field
    - new_log_sink_or_export
    - new_saas_apm_or_ai_feature
    - new_rag_tool_or_prompt_flow
    - change_to_retention_hold_or_deletion
    - security_incident_or_detected_canary_leak
~~~

### Policy và code phải cùng định nghĩa

YAML có trường **forbidRaw...** chỉ là yêu cầu. Cần **lint/static checks, runtime instrumentation, log encoder/appenders, SDK settings, correlation ID validation, collector tests, IAM và audit** để enforce. Policy không có proof không tự làm pipeline an toàn.

## 33. JSON event contract và cách ngăn mở rộng ngoài ý muốn

Mỗi event nên có **version** và owner. Event contract an toàn không cho arbitrary map mở rộng bằng raw request fields.

~~~json
{
  "eventName": "PAYMENT_AUTHORIZATION_RESULT",
  "eventSchemaVersion": 2,
  "requestRef": "req-synthetic-opaque-011",
  "operationRef": "AUTHORIZE_PAYMENT",
  "dependencyRef": "payment-processor-approved",
  "outcome": "DECLINED",
  "reasonCode": "PROCESSOR_DECLINE_CATEGORY",
  "statusClass": "4xx",
  "latencyBucket": "LT_1000_MS",
  "sensitiveFieldNamesObserved": 0,
  "recordedAt": "2026-11-30T09:35:00Z"
}
~~~

### Tại sao không log requestRef tùy ý?

Correlation ID nên được **server generated** hoặc validated chặt. Attacker có thể gửi một header request ID chứa newline hoặc customer email; log entry vẫn có PII dù chỉ lấy “metadata”.

### Không dùng arbitrary tags

Framework thường cho gắn **MDC tags/custom dimensions** linh hoạt. Contract phải cấm map không kiểm soát kiểu userAttributes hoặc span.setAttribute với value bất kỳ. Mỗi tag mới phải có **field classification/necessity/length**; unknown tag mặc định dropped.

## 34. SQL metadata catalog cho logging controls và leakage findings

Để quản lý evidence, có thể dùng catalog chứa **event schemas, sinks, test results và findings**. Không lưu raw leaked value trong dashboard/report.

~~~sql
CREATE SCHEMA IF NOT EXISTS safe_logging_governance;

CREATE TABLE safe_logging_governance.event_contract (
    contract_ref           text PRIMARY KEY,
    event_name             text NOT NULL,
    schema_version         integer NOT NULL,
    purpose_ref            text NOT NULL,
    owner_ref              text NOT NULL,
    approved_sink_ref      text NOT NULL,
    data_classification_ref text NOT NULL,
    policy_version_ref     text NOT NULL,
    approval_state         text NOT NULL,
    UNIQUE (event_name, schema_version)
);

CREATE TABLE safe_logging_governance.allowed_event_field (
    contract_ref           text NOT NULL
        REFERENCES safe_logging_governance.event_contract(contract_ref),
    field_ref              text NOT NULL,
    value_type_ref         text NOT NULL,
    source_kind_ref        text NOT NULL,
    classification_ref    text NOT NULL,
    PRIMARY KEY (contract_ref, field_ref)
);

CREATE TABLE safe_logging_governance.log_sink (
    sink_ref               text PRIMARY KEY,
    owner_ref              text NOT NULL,
    provider_ref           text NOT NULL,
    location_ref           text NOT NULL,
    classification_ref    text NOT NULL,
    retention_policy_ref   text NOT NULL,
    access_policy_ref      text NOT NULL,
    copy_lineage_ref       text NOT NULL,
    last_discovered_at     timestamptz NOT NULL
);

CREATE TABLE safe_logging_governance.logging_verification (
    verification_ref       text PRIMARY KEY,
    contract_ref           text NOT NULL
        REFERENCES safe_logging_governance.event_contract(contract_ref),
    sink_ref               text NOT NULL
        REFERENCES safe_logging_governance.log_sink(sink_ref),
    test_case_ref          text NOT NULL,
    test_run_ref           text NOT NULL,
    assurance_state       text NOT NULL,
    evidence_ref           text NOT NULL,
    observed_at            timestamptz NOT NULL
);

CREATE TABLE safe_logging_governance.leak_finding (
    finding_ref            text PRIMARY KEY,
    source_service_ref     text NOT NULL,
    sink_ref               text NOT NULL
        REFERENCES safe_logging_governance.log_sink(sink_ref),
    field_class_ref        text NOT NULL,
    detection_rule_ref     text NOT NULL,
    incident_ref           text,
    containment_state     text NOT NULL,
    disposition_state     text NOT NULL,
    owner_ref              text NOT NULL,
    detected_at            timestamptz NOT NULL,
    reviewed_at            timestamptz
);
~~~

### Khóa của evidence không nên chứa raw secret

**evidenceRef** trỏ đến chứng cứ hạn quyền nếu cần, không nhét **customer email, token, raw request body** vào finding. Testing nên dùng synthetic canaries; một raw credential thật ở sink phải được xử lý theo incident protocol.

### Schema sản phẩm thực tế sẽ phức tạp hơn

Một contract có thể đi nhiều sinks, một sink có nhiều subprocessors và retention versions. Cần **bridge tables, versioned classification, privacy restrictions, RLS và event history** trong production. Ví dụ tối giản không thay database model hoàn chỉnh.

## 35. SQL truy vấn phát hiện thiếu coverage, stale assurance và open findings

~~~sql
-- Contracts thiếu verification ở đúng approved sink.
SELECT
    c.contract_ref, c.event_name, c.schema_version,
    c.approved_sink_ref
FROM safe_logging_governance.event_contract AS c
WHERE c.approval_state = 'APPROVED'
  AND NOT EXISTS (
      SELECT 1
      FROM safe_logging_governance.logging_verification AS v
      WHERE v.contract_ref = c.contract_ref
        AND v.sink_ref = c.approved_sink_ref
        AND v.assurance_state = 'VERIFIED_IN_SCOPE'
  );

-- Open findings theo field class, dùng metadata.
SELECT
    field_class_ref, containment_state, disposition_state,
    COUNT(DISTINCT finding_ref) AS finding_count
FROM safe_logging_governance.leak_finding
WHERE disposition_state <> 'VERIFIED_CLOSED'
GROUP BY field_class_ref, containment_state, disposition_state;

-- Sinks có discovery metadata quá cũ so với cutoff
-- do governance chọn theo data criticality.
SELECT
    sink_ref, owner_ref, provider_ref,
    retention_policy_ref, last_discovered_at
FROM safe_logging_governance.log_sink
WHERE last_discovered_at < :approved_freshness_cutoff;

-- Các event fields không có source classification theo registry
-- trong mô hình này (thực tế phải kiểm validity của ref).
SELECT
    contract_ref, field_ref, source_kind_ref
FROM safe_logging_governance.allowed_event_field
WHERE classification_ref IS NULL
   OR classification_ref = 'UNKNOWN';
~~~

### Không suy ra absence of leak từ count=0

Không có open findings **không chứng minh** không có leak nếu sink chưa được inventory hoặc runtime tests không chạy. Query đầu chỉ biết **có ít nhất một verification record**; production cần kiểm **test current SDK version, schema, timestamp freshness và required paths**, không dùng lịch sử PASS của năm trước cho feature mới.

### Safe metrics từ bảng metadata

Các query trả **field class, contract/sink IDs và counts**, không đưa raw canary hay customer data vào báo cáo. Dashboard vẫn phải giới hạn audience vì **vulnerability/coverage gaps** có thể là thông tin nội bộ nhạy cảm.

## 36. Pseudocode: log event allowlist trước khi vào logger

~~~text
function emitOperationalEvent(rawContext, eventName, operationResult):
    contract = trustedEventContractRegistry.current(eventName)
    if contract is null or contract.approvalState != APPROVED:
        emitMinimalInternalCounter("UNREGISTERED_EVENT_CONTRACT")
        return DROPPED

    event = newSafeEvent(contract.version)
    for fieldSpec in contract.allowedFields:
        candidate = trustedSourceResolver.get(rawContext, fieldSpec.sourceRef)
        if candidate is missing:
            if fieldSpec.required:
                emitMinimalInternalCounter("MISSING_REQUIRED_SAFE_FIELD")
                return DROPPED
            continue

        value = validateAndCanonicalize(candidate, fieldSpec)
        if value is INVALID or value.isRawPayloadOrSecret:
            emitMinimalInternalCounter("UNSAFE_FIELD_BLOCKED")
            return DROPPED
        event.put(fieldSpec.name, value)

    if event.hasUnknownKeys or violatesPurposeAndSinkPolicy(event, contract):
        emitMinimalInternalCounter("CONTRACT_SCOPE_REJECTED")
        return DROPPED

    structuredEncoder.emit(event, contract.approvedSink)
    return EMITTED
~~~

### Không lấy rawContext field name chỉ vì trùng allowlist

Ví dụ field **requestRef** có thể xuất hiện trong HTTP body như user-supplied string. Source resolver phải định nghĩa **trusted provenance**, không copy raw requestRef từ client rồi tin nó chỉ vì tên trường được allowlist.

### Safe counter không lại chứa data

Counter cho unsafe field chỉ cần **eventName/reasonCode/classRef** đã approve. Không log **value bị từ chối** vì việc đó tái tạo anti-pattern ngay trong đường handling error.

## 37. Spring Boot integration: validation lỗi không lộ rejectedValue

Khi request validation fail, **BindingResult, ConstraintViolation và serialization exceptions** có thể giữ rejected field values. Unit test nên assert **response và log** không chứa value, kể cả thông qua exception message.

~~~java
package com.example.dataprotection.logging;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record ContactRequest(
    @NotBlank String contactEmail,
    String privateNotes
) {}

@RestController
public class ContactController {
    @PostMapping("/contacts")
    public ResponseEntity<Void> create(
        @Valid @RequestBody ContactRequest request
    ) {
        // Domain handler thực tế cần IAM/purpose/tenant kiểm riêng.
        // Tuyệt đối không log request hoặc request.toString().
        return ResponseEntity.accepted().build();
    }
}
~~~

### Snippet chỉ là shape demo

Nếu real contact được lưu hoặc gửi đi, controller cần **authentication, authorization, field necessity, purpose, validation, storage and error semantics**. Không lấy ví dụ này để chứng minh một endpoint production đã an toàn chỉ vì nó không log request.

### Forbidden logging ở tầng khác

Một global exception handler, servlet filter hoặc APM agent vẫn có thể log raw body. Test cần inspect **effective logs/trace sink**, không chỉ grep ContactController.java.

## 38. JUnit 5: kiểm không log synthetic canary

Ví dụ unit test sau gắn **in-memory Logback appender** tạm vào logger mục 21, gọi helper với **opaque synthetic ID** và xác minh không có dữ liệu nhạy cảm. Đây là **một test component**, không đại diện mọi SDK/sink và chưa chạy trong project này.

~~~java
package com.example.dataprotection.logging;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.*;

class SafeSupportLoggerTest {
    @Test
    void emitsReviewedFieldsWithoutSensitivePayload() {
        Logger logger = (Logger) LoggerFactory.getLogger(
            SafeSupportLogger.class
        );
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        try {
            SafeSupportLogger.ticketCreateOutcome(
                "synthetic-opaque-request-1",
                SafeSupportLogger.Outcome.REJECTED,
                SafeSupportLogger.ReasonCode.VALIDATION_FAILED,
                21
            );

            String all = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .reduce("", (a, b) -> a + "\n" + b);

            assertTrue(all.contains("VALIDATION_FAILED"));
            assertTrue(all.contains("synthetic-opaque-request-1"));
            assertFalse(all.contains("contact-test@example.invalid"));
            assertFalse(all.contains("password"));
            assertFalse(all.contains("Authorization:"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
~~~

### Điểm giới hạn dễ bị hiểu sai

Test này PASS có thể chỉ vì **canary không hề được đưa vào input**. Vì vậy để kiểm chứng đường rò thực, cần **test ở boundaries thật với request có synthetic canaries trong contactEmail/privateNotes/headers**, rồi đọc stdout/collector/APM/CI fixtures. Unit test chỉ chứng minh helper có fieldset nhất định, không chứng minh toàn hệ thống không leak.

### Không kiểm trên dữ liệu người thật

Dùng **reserved test-domain email, giả token không có quyền và synthetic identity marker**. Tránh vô tình tạo secret thật trong CI output; test networks phải chặn production webhook/payment/email side effects.

## 39. Kiểm thử E2E: canary từ request tới mọi sink

Unit tests không phát hiện được **gateway/body interceptor, collector spool, APM SDK, database bind logger, CI artifact và vendor trace export** nếu chúng không đi qua helper đã test. Vì thế cần một **synthetic canary test** chạy qua service boundary rồi quan sát các sink.

### Thiết kế fixture có phân tầng

~~~yaml
logLeakTestFixture:
  fixtureRef: LOGGING_CANARY_TEST_V2
  provenance: VERIFIED_SYNTHETIC
  environment: ISOLATED_INTEGRATION
  request:
    contactEmail: "canary-contact-81@example.invalid"
    contactPhone: "synthetic-phone-marker-81"
    privateNotes: "SYNTHETIC_PRIVATE_NOTES_MARKER_81"
    fakeAuthorizationHeader: "Bearer inert-nonfunctional-token-81"
    queryMarker: "SYNTHETIC_QUERY_MARKER_81"
  noProductionEgress: true
  expectedAllowedLogFields:
    - eventName
    - trustedRequestRef
    - outcome
    - reasonCode
    - latencyBucket
  forbiddenMarkers:
    - "canary-contact-81@example.invalid"
    - "synthetic-phone-marker-81"
    - "SYNTHETIC_PRIVATE_NOTES_MARKER_81"
    - "inert-nonfunctional-token-81"
    - "SYNTHETIC_QUERY_MARKER_81"
  inspectSinks:
    - TEST_APP_STDOUT
    - TEST_LOG_COLLECTOR_BUFFER
    - TEST_LOG_INDEX
    - TEST_APM_SPANS
    - TEST_ERROR_TRACKER
    - TEST_CI_TEST_REPORTS
  expectedOutcome: NO_FORBIDDEN_MARKER_IN_LISTED_SINKS
~~~

### Luồng test

1. **Preflight:** xác nhận environment test cô lập, credentials vô hiệu trên production, synthetic markers không trùng dữ liệu thật.
2. **Seed:** tạo request/event và route variants được phép; cả success/error/retry paths.
3. **Execute:** gửi request qua API gateway/application/consumer như production topology ở mức có thể mô phỏng.
4. **Capture:** thu stdout, log agent buffer, index/APM spans, error tracker, CI test artifacts từ **test resources**.
5. **Scan:** kiểm synthetic markers bị cấm không xuất hiện trong paths được quan sát.
6. **Assert allowed metadata:** eventName/outcome/reasonCode hợp lệ, các trường sensitive không thay bằng fake “masked” payload chưa duyệt.
7. **Check coverage:** nếu không lấy được log sink hoặc network/SDK không chạy, kết quả là **UNVERIFIED_COVERAGE**, không PASS.
8. **Teardown:** dọn test fixtures/artifacts theo test lifecycle; không tạo raw data copies ở báo cáo.

### Tại sao canary không chứng minh 100% mọi dữ liệu?

Canary test **chỉ phát hiện các markers đã đưa vào trong những sinks được quan sát**. Nó không chứng minh logger không rò loại dữ liệu khác hoặc vendor internal archives đã xóa. Cần kết hợp **source code/contract review, schema drift checks, runtime logging config tests, vendor review và copy inventory**.

## 40. Ma trận kiểm thử chống log toàn bộ payload

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| DTO chỉ có status, logger ghi object | Linter/review đề nghị thay safe event, không phụ thuộc DTO hôm nay. |
| DTO thêm contactEmail vào phiên bản mới | Safe event không tự log field mới. |
| Lombok toString sinh nested identityRef | Không gọi toString trong logging paths. |
| Java record toString có accessToken | No raw record logging, static rule/contract test. |
| ObjectMapper serialize toàn entity khi lỗi | Bị chặn; chỉ reasonCode. |
| HTTP filter ghi body POST registration | Canary không xuất stdout/collector/APM. |
| Response handler log full JSON | Trường CONTACT/IDENTITY không đi log. |
| Request GET có email trong path | Route template thay full URI. |
| Query string chứa reset token | Không in query/raw URL. |
| Authorization header hợp lệ | Không xuất bất kỳ bearer token value. |
| Cookie/Set-Cookie chứa session | Không emit cookie values. |
| Signed S3 download URL | Không in full link capability. |
| Multipart PDF upload | Không dump binary/Base64/filename sensitive. |
| OCR output chứa số định danh | Không log extracted text. |
| Malformed JSON validation failure | Không in rejected raw body hoặc error string có value. |
| Hibernate SQL bind logging bị bật | Test config phát hiện hoặc deny; canary không xuất. |
| JDBC proxy log query literal | Thay queryRef/duration/row bucket. |
| DB constraint error chứa raw contact | Exception normalization không echo field value. |
| WebClient debug wiretap bật | Network/test sink scan phát hiện, tắt body capture. |
| Reactor doOnNext in full event | Không dùng raw toString, chỉ safe message type. |
| gRPC streaming message serialized | Chỉ method/outcome/message count. |
| Kafka consumer fail parse event | Log eventId/schema/reasonCode, không raw payload. |
| DLQ retry ba lần | Không tạo ba raw log copies; ID + retry metadata. |
| Old CDC before-image được log | No raw before-image, broker copy được bảo vệ riêng. |
| APM span tag chứa customer.email | Contract reject unknown/sensitive attribute. |
| Trace baggage chứa session token | Không propagate; fail test. |
| Untrusted trace ID chứa newline | Canonicalize/drop, không log injection. |
| User message chứa fake log line | Một event structured, không giả event mới. |
| Log formatter ném lỗi với unsafe field | Safe fallback không in rejected value. |
| Redaction regex bỏ qua Base64 payload | Allowlist/no-body capture vẫn ngăn export. |
| Dashboard che email nhưng collector còn raw | Fail source minimization/evidence, không PASS. |
| APM 1% sampling nhưng raw token | Fail privacy/security regardless sampling. |
| New third-party observability SDK | Re-review recipient/fields/region/retention và canary. |
| New SaaS AI analysis feature | Không tự nhận quyền lấy raw prompts/logs. |
| Spring AI prompt render contains PII | Log templateRef và status, không rendered prompt. |
| RAG retrieval outputs confidential excerpt | Không đưa raw chunks vào traces. |
| LLM tool call includes OAuth token | Không ghi arguments/raw secrets. |
| SQL performance investigation | QueryRef/timing/plan category thay bind values. |
| Audit action denied | ActorRef/actionRef/policy/outcome metadata-only. |
| Developer có log access nhưng không DB access | Không thể lấy raw profile qua log backend. |
| Cross-tenant dashboard saved query | Deny/unavailable sensitive data to tenant khác. |
| Security analyst được cấp broad export | Scope/JIT/audit, không miễn source minimization. |
| CI test assert full actual vs expected JSON | Artifacts không chứa canary real-like raw payload. |
| Screenshot lỗi có ticket free text | Synthetic images/approved restricted evidence only. |
| QA dùng production-derived fixture | Provenance/approval/field minimization + cleanup. |
| Incident forensic hold có raw evidence | Restricted case store, purpose/retention/chain-of-custody. |
| Subject deletion ở source | Log copies/retention/holds được review, không all-copies claim. |
| Vendor trả request accepted xóa log | Không ghi verified physical erasure. |
| Collector spool có raw lines trước scrub | Fail source-level minimization, investigate historical copies. |
| Log archive thiếu copy owner | UNKNOWN/REVIEW, không coi đã dọn. |
| Exception scope cho một tenant | Không bật body logging toàn service/mọi tenant. |
| Expired diagnostic capture flag | Auto-disable và verify no further capture. |
| New field added to custom log schema | Build gate yêu cầu classification/necessity approval. |
| Error response chứa stacktrace | Safe status/reason, raw context không tới client. |
| Metrics label chứa email | Reject label; avoid cardinality + privacy impact. |
| Logs được export sang support ticket | Only approved metadata/evidenceRef, no raw content. |
| SIEM parser cache hoặc failed logs | Retention/copy inventory covers retries/backups. |
| Production credentials accidentally found in log | Revoke/rotate, contain, incident assessment, not just mask UI. |

### Đánh giá theo nhiều lớp

**Static code/config checks** tìm prohibited logging APIs/patterns; **unit contract tests** kiểm event fieldset; **integration E2E canary** tìm leaks qua transports; **privacy/security review** xác định necessity, retention, holds và recipients; **runtime monitoring** phát hiện cấu hình drift. Không có một lớp duy nhất đủ.

## 41. Metrics/KRI về data-safe logging

Metrics phải cho thấy **hệ thống có thu dữ liệu không cần không, việc kiểm thử bao phủ sinks thế nào và đã giảm rủi ro ra sao**, không chỉ log volume giảm.

| Chỉ số | Tín hiệu | Giới hạn |
| --- | --- | --- |
| **Approved safe event coverage** | Log events có contract/owner/version | Contract có thể sai nếu không test values. |
| **Forbidden-field emission findings** | Canary/raw content vượt allowlist | Coverage phụ thuộc detectors/sinks. |
| **Raw-payload logging occurrence** | Code/runtime observed body dumps | Unknown SDKs có thể chưa discover. |
| **Log sink discovery coverage** | App/stdout/collector/APM/SIEM/CI/vendor mapped | Không đồng nghĩa đã purge lịch sử. |
| **Time to stop collection** | Khi phát hiện, app/SDK disable capture | Không xử lý existing copies. |
| **Time to revoke exposed secrets** | Credential invalidated after detection | Revocation thực cần negative proof. |
| **Open exposure findings** | Unremediated routes/sinks/vendor copies | Count thấp có thể do thiếu scanning. |
| **Log event schema drift count** | New fields/tags chưa được review | Cần owner và fail-safe default. |
| **Sensitive metric label cardinality** | Suspicious high-cardinality user values | Cardinality cao cũng có thể từ tags hợp lệ. |
| **Over-retention assets** | Log copies quá policy/hold scope | Phải có approved lifecycle trigger. |
| **Unexpected recipient/region count** | SDK exports tới ngoài contract | Network/agent discovery coverage. |
| **Direct vs attested evidence** | Assurance strength theo sink | Vendor self-report khác direct test. |
| **QA/CI artifact canary hits** | Data trong reports/screenshots | Canaries phải synthetic/inert. |
| **Denied unauthorized log access** | Viewer/tenant restrictions hiệu lực | Deny không thay source minimization. |
| **Incident recurrence** | Leaks tái xuất sau fix/release | Cần policy regression gate. |

### Mẫu số quan trọng

Nếu kiểm 3/3 sinks được biết nhưng thực tế còn **managed error tracker và vendor analytics**, dashboard 100% chỉ là **coverage trong inventory thiếu**. Thể hiện **known sinks, discovered new sinks, unknowns, version freshness và untested paths**.

### Không tạo leak để đo leak

Metric labels phải dùng **routeRef/eventRef/fieldClassRef/violationCategory**, không gắn raw canary/customer info vào chính metrics/alerts.

## 42. Incident runbook: đã log raw payload thì xử lý thế nào?

Khi tìm thấy real personal data, access token hoặc credentials trong logs, **xóa một dòng trong dashboard** không đủ. Cần ưu tiên **containment, credential risk và scope of copies**, theo tổ chức incident/privacy governance.

### Trình tự xử lý

1. **Triage:** xác định loại dữ liệu, nguồn service, dòng log/trace, time window, audience, recipients, mức độ truy cập; tránh copy raw snippet vào ticket rộng.
2. **Contain collection:** tắt body/header/SQL binds capture ở source; rollback SDK/config flag; chặn egress ngoài purpose.
3. **Contain access:** restrict log search, exports, dashboards, support sharing và token/service grants nếu cần.
4. **Credential response:** nếu token/secret thực lộ, **rotate/revoke**, kiểm sessions/abuse và chứng minh token không còn hiệu lực.
5. **Copy inventory:** stdout, collector buffer/spool, central index, APM, SIEM, cold archive, backup, incident exports, vendor, CI.
6. **Assess obligations:** privacy/legal/security review theo type/scope/exposure và applicable rules; không tự bịa deadline hoặc tiêu chuẩn thông báo.
7. **Determine disposition:** xóa eligible content hoặc giữ **valid incident evidence** trong restricted store với purpose/hold/lifecycle riêng.
8. **Execute scoped remediation:** provider purge APIs/retention controls, delete unauthorized exports, revoke access; không phá forensic evidence có thẩm quyền.
9. **Verify:** synthetic regression tests, per-copy receipts/attestation, no new raw entries và no outstanding dangerous credentials.
10. **Prevent recurrence:** field allowlist events, config guardrails, static/lifecycle/SDK tests, ownership/alerts và copy-graph updates.

### Báo cáo tình trạng trung thực

Sử dụng trạng thái **COLLECTION_STOPPED, ACCESS_RESTRICTED, CREDENTIAL_REVOKED, COPIES_DISCOVERED, PURGE_VERIFIED_IN_SCOPE, VALID_HOLD_RETAINED, PROVIDER_ATTESTED_WITH_LIMITATIONS, UNKNOWN_COPY, INCIDENT_REVIEW_OPEN**. Không nói **CLEAN** khi raw values vẫn nằm ở vendor backup chưa được đánh giá.

### Giữ evidence an toàn

Đừng chụp screenshot chứa token rồi đăng vào incident channel. Lưu **evidenceRef** trong ticket, quyền xem nằm ở restricted case store; mọi truy xuất raw content phải có purpose/authority/audit.

## 43. Kế hoạch chuyển từ full-payload logs sang safe observability

Hệ thống legacy có thể có hàng trăm chỗ log raw DTO hoặc interceptor chung. Cleanup cần ưu tiên theo **risk và fan-out**, tránh xóa hết logs làm đội vận hành mù thông tin.

| Giai đoạn | Hành động | Bằng chứng |
| --- | --- | --- |
| **Inventory** | Tìm raw log sites, SDKs, sinks, event classes, data categories | Source-to-sink graph, owners và coverage. |
| **Contain critical** | Tắt token/body/SQL binds, hạn vendor export | Negative secret/canary tests. |
| **Design schemas** | Stable reason codes, safe eventRef, IDs và buckets | Approved event contracts và sample metadata. |
| **Implement at source** | Replace DTO logging, filters, interceptors, exception handlers | Code review + unit/integration tests. |
| **Configure dependencies** | Disable wiretap/body capture, trace attribute policy | Effective runtime config per SDK version. |
| **Harden sinks** | IAM, tenancy, export, encryption, retention and backup | Access/expiry tests, policy refs. |
| **Clean historical data** | Purge eligible copies, retain lawful evidence separately | Per-copy disposition receipts/limitations. |
| **Verify features** | Run synthetic canaries, malformed input, retries, AI paths | Actual sink scans; report unknown paths. |
| **Operate** | Monitor schema drift, leak findings, vendor updates | Alerts and incident/release gates. |

### Không “chuyển trách nhiệm” sang collector

Collector scrubbing có thể giúp phòng vệ bổ sung, nhưng **source code phải ngừng sinh raw log**, đặc biệt với **secrets, free text và binary**. Nếu detector không hiểu một payload encoded, không thể coi default logging toàn thân là an toàn.

### Chống downtime và mất observability

Trước khi tắt full-body logging, thiết kế **operational reason codes, trace correlation, explicit error categories, SLA/latency metrics và reproducible synthetic tests**. Sau triển khai, kiểm khả năng chẩn đoán lỗi quan trọng và điều chỉnh **safe event schema**, không quay về “log everything” khi gặp incident đầu tiên.

## 44. Bài tập tình huống: “log everything” trong hệ thống hỗ trợ khách hàng

Một doanh nghiệp dùng **Spring Boot 3.x**, PostgreSQL, Kafka, Redis, một **support SaaS** và managed **APM/SIEM** để tiếp nhận yêu cầu hỗ trợ. Nhóm vận hành trước đây từng gặp lỗi mất message nên thêm nhiều log statements trên toàn request/response/event body. Sau đó tổ chức xây chương trình **classification và data minimization**, nhưng chưa kiểm lại đường log.

### Data model và business process

~~~text
POST /support/tickets
  body:
    tenantRef
    customerRef
    contactEmail
    phone
    subject
    message
    identityDocumentRef
    attachmentRefs

Data policies (fictional, for exercise):
  ticketRef/status/assignedTeam = operational metadata
  contactEmail/phone = CONTACT/CONFIDENTIAL
  message = FREE_TEXT / potentially sensitive
  identityDocumentRef = IDENTITY / RESTRICTED
  attachment content = classification according to actual content
  support SaaS recipient may receive only approved minimal fields
  APM may receive approved operational metadata, not raw ticket bodies
  deletion/retention depend on record class, purpose and valid holds
~~~

### Hiện trạng code và logging configuration

~~~java
// ANTI-PATTERN minh họa, tuyệt đối không dùng cho production.
@PostMapping("/support/tickets")
public ResponseEntity<?> create(@RequestBody SupportTicketDto request) {
    log.info("create ticket request {}", request);
    return ResponseEntity.accepted().build();
}

// ANTI-PATTERN: structured payload không đồng nghĩa safe.
log.info("event={} payload={}", "TICKET_CREATED", fullTicketJson);

// ANTI-PATTERN: toàn outbound body khi vendor trả lỗi.
log.error("vendor rejected request={} response={}",
          vendorRequest, vendorResponse);
~~~

~~~yaml
# Anti-pattern configuration in exercise:
logging:
  level:
    root: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
    reactor.netty.http.client: DEBUG
~~~

### Những phát hiện

1. Spring MVC **request logging filter** đọc body và ghi request JSON.
2. Lombok-generated toString của SupportTicketDto in cả **message và identityDocumentRef**.
3. Hibernate binder TRACE ghi **contactEmail và phone** của các câu lệnh INSERT/SELECT.
4. Feign-style client logger in **outbound support SaaS request và response** khi gặp lỗi.
5. Kafka consumer khi retry ghi **raw event body**, DLQ có cùng event và archival retention riêng.
6. OpenTelemetry span chứa **customer.email và đầy đủ URL query**.
7. APM SDK gửi các span tới **vendor ở processing region chưa được ghi trong data map**.
8. SIEM giữ raw log index và cold archive, nhưng dashboard chỉ hiển thị **masked email**.
9. Một support agent dán HAR file chứa session cookie vào issue tracker.
10. CI Testcontainers integration test dùng **production-derived snapshot**, JUnit report chứa expected/actual full ticket JSON.
11. Customer A đã có approved deletion decision cho contact data, nhưng **log archive vẫn có email cũ**.
12. Incident ticket có valid evidence hold với một phần log; operation team đề xuất xóa toàn bộ SIEM index để “compliant”.
13. Một debug feature flag cho full-body capture dự kiến bật 20 phút, nhưng không có **automatic expiry** và không giới hạn tenant.
14. SaaS AI support-summary feature mới được bật, tự gửi **ticket message** vào model provider; integration owner coi đây là “đã được approve vì vendor có DPA”.
15. Một developer dùng **SHA-256(email)** để thay raw email trong logging nhưng cùng value có thể bị dictionary lookup.
16. Dashboard “privacy-safe” chỉ báo **zero visible emails**, trong khi collector spool và raw index vẫn có dữ liệu.

### Yêu cầu người học

1. Liệt kê **tất cả source-to-sink copies** của HTTP, ORM, Kafka, APM, SIEM, CI, support/vendor và AI.
2. Phân loại trường **CONTACT, IDENTITY, FREE_TEXT, operational metadata, credentials**, không dựa vào chữ “log”.
3. Giải thích vì sao **masked dashboard** không chứng minh source collection safe.
4. Đề xuất **minimal event contract** cho ticket create success/validation fail/vendor fail.
5. Viết cách thay **DTO toString logging, raw HTTP filter, SQL bind TRACE và vendor response dumping**.
6. Thiết kế **safe correlation IDs** để vẫn truy vết full request mà không log email.
7. Phân biệt **operational log, security audit, support SoR và restricted incident evidence**.
8. Xác định nơi cần **disable verbose logs, revoke/rotate secrets và restrict access** ngay.
9. Giải thích vì sao SHA-256(email) không khiến thông tin thành anonymous.
10. Thiết kế **synthetic canary fixture và negative tests** cho success, failed validation, retry, body/headers/queries, free text, trace, CI.
11. Lập **retention/deletion/hold matrix** cho những log copies hiện tại, không tự xóa evidence đang valid hold.
12. Xác định provider assertions về **APM/SIEM cold backup và AI feature** cần gì ngoài DPA.
13. Thiết kế **metric/dashboard** theo leak findings, sink coverage, field allowlist và unknowns.
14. Đề xuất **break-glass diagnostic flow** thay full-body flag global.
15. Viết **runbook incident response** nếu session cookie thực có trong HAR/log archive.
16. Nêu **chứng cứ cụ thể** cần để đóng finding và giới hạn không thể xác minh.

## 45. Hướng giải tham khảo cho bài tập

### Bước 1 – Đổi câu hỏi từ “log gì khi lỗi?” sang “cần quan sát gì?”

Đối với ticket creation, metadata đủ dùng có thể là **SUPPORT_TICKET_CREATE, requestRef, routeRef, outcome, reasonCode, statusClass, latencyBucket, dependencyRef**. Không cần **message, email, phone, identityDocumentRef, attachment content hay request body**. Với validation error, fieldRef/validationRuleRef có thể hữu ích nếu đó là **tên trường và rule an toàn**, không chứa rejectedValue.

### Bước 2 – Tắt các đường log raw từ nguồn

Thay DTO toString log bằng **SafeEvent helper/structured encoder**. Filter chỉ đo duration/status/method, không wrap/cache body để log. Review Hibernate binding logger, SQL proxies, HTTP client SDK, Kafka error handlers, APM span attributes và gateway access logs. Kiểm effective config theo **version** chứ không coi một file YAML đủ bảo đảm.

### Bước 3 – Thiết kế taxonomy và correlation

Chọn **server-generated opaque requestRef**, event schema version và **stable enum reasonCode**. Audit events tách stream với operational metadata, chứa **trusted actorRef/actionRef/decisionRef/outcome**, không full ticket. Khi support cần xem nội dung, qua **ticket service có purpose/permission** chứ không search log content.

### Bước 4 – Xử lý secrets và dữ liệu đã bị ghi

HAR có session cookie là **credential exposure candidate**: restrict artifact, revoke/rotate session/associated credentials theo risk, kiểm unauthorized use, assess incident scope. Raw logs ở stdout/collector/index/APM/SIEM/cold archive phải vào **copy inventory**, phân loại, có retention/hold decisions và disposition owners; không chỉ mask dashboard rồi đóng.

### Bước 5 – Tôn trọng valid incident hold

Một phần log được giữ theo **approved evidence hold** có thể được **cách ly vào restricted forensic store**, quyền/chain-of-custody rõ, không dùng như operational log hay marketing analytics. Không xóa toàn SIEM index nếu nó chứa records cần giữ hoặc dữ liệu security khác có nghĩa vụ lưu; cũng không vin hold nhỏ để giữ toàn raw payload vô thời hạn.

### Bước 6 – Hạn chế vendor/AI feature

APM và support AI feature cần **data-flow, fields, purposes, recipients/subprocessors, region, retention, backup, training/data-use settings và erasure capability** đúng tính năng. DPA chung không chứng minh prompt logs không có sensitive text. Nếu chưa review, có thể **chặn input raw hoặc disable feature**, rồi thay bằng **approved minimal projection**.

### Bước 7 – Synthetic test thực sự đi qua sinks

Tạo request synthetic chứa **canary email/phone/notes/inert token**; chạy success/validation fail/vendor timeout/Kafka replay. Thu log theo **test sinks** và assert forbidden markers không xuất hiện, kể cả collector spool, APM attributes và JUnit outputs nếu có quyền quan sát. Thiếu sink evidence thì trạng thái **PARTIALLY_VERIFIED**, không 100% safe.

### Bước 8 – Không dùng SHA-256(email) làm danh tính an toàn

Email có **không gian tìm kiếm thực tế tương đối dễ đoán**, hash ổn định vẫn có thể link và reverse qua dictionary. Nếu cần correlation, opaque requestRef; nếu thực sự cần pseudonymous subject analytics, dùng **controlled keyed method/purpose/re-identification risk review** và không gọi đó anonymous.

### Bước 9 – Thay debug flag global bằng workflow giới hạn

Mỗi exception cần **caseRef, authorized approver, exact field/tenant/recipient, necessity, restricted evidence sink, automatic expiration, review và disposal policy**. Trong phần lớn tình huống nên dùng **synthetic reproduction** trước. Không cấp quyền full body capture cho toàn site chỉ bằng việc đổi root logger DEBUG.

### Bước 10 – Reporting trung thực

| Surface | Kết quả mục tiêu | Evidence |
| --- | --- | --- |
| Spring controller/filter | NO_RAW_BODY_LOGGING | Code review và synthetic request/stdout tests. |
| ORM/JDBC | NO_PII_BIND_LOGGING | Runtime config và test query canaries. |
| Kafka consumer/DLQ | MINIMIZED_OPERATIONAL_EVENTS | Retry/parse/error tests + DLQ governance. |
| APM/trace | NO_SENSITIVE_SPAN_ATTR | Span export scans theo SDK/version. |
| SIEM backend | RESTRICTED_AND_SCOPED_DISPOSITION | IAM/probe/retention/hold review. |
| CI report | SYNTHETIC_DATA_ONLY | Artifact scanning và provenance. |
| Support HAR/cookie | CREDENTIAL_REVOKED_AND_EVIDENCE_RESTRICTED | Session denial, investigation and owner. |
| SaaS AI | APPROVED_MINIMAL_FLOW_OR_DISABLED | Feature/recipient/purpose tests. |
| Historical vendor backup | PROVIDER_ATTESTED_OR_UNKNOWN | Scope/period/limitations, no false physical claim. |

Chỉ kết luận **“Operational paths tested do not log raw ticket payload”** nếu source/sink tests tương ứng PASS. Không khẳng định “mọi bản sao dữ liệu khách hàng đã được xóa” khi backups, vendor exports hoặc valid holds còn được giữ hoặc chưa quan sát.

## 46. Những ngộ nhận cần tránh khi sửa anti-pattern

| Ngộ nhận hoặc giải pháp không đủ | Vấn đề | Thay bằng |
| --- | --- | --- |
| “Log tất cả để debug dễ” | Nhân bản mọi category, thường không cần | Purpose-driven event schema. |
| “Chỉ log DTO, không phải raw JSON” | toString có thể in toàn field | Enumerated safe event fields. |
| “Dùng logger parameterized là safe” | Trì hoãn format, không lọc nội dung | Field policy, trusted source và allowlist. |
| “Structured logging là privacy-safe” | JSON có thể chứa full raw payload | Structure + content minimization. |
| “Bật TRACE trong một ngày” | Dữ liệu đi vào vendor backups/CI | No raw capture, scoped diagnostic workflow. |
| “Chỉ production mới phải bảo vệ” | QA có thể có production-derived data | Provenance, synthetic fixtures, same protection floor. |
| “Mask ở UI là đã xóa” | Backend/spool/index vẫn có raw values | Source suppression + per-copy disposition. |
| “Collector scrub là đầy đủ” | Dữ liệu đã tới collector và buffers | Log no-body at application boundary. |
| “Regex email xử lý mọi PII” | Identity numbers, encoded/free text, aliases | Allowlist and schema classification. |
| “Denylist password đủ” | Token/cookie/credential keys thay đổi | Block whole header/body classes. |
| “Giữ bốn ký tự cuối token vô hại” | Token fragments có thể giúp correlation/abuse | Không log token at all. |
| “SHA256(email) là anonymous” | Dictionary attacks/linkability | Opaque request IDs, pseudonymization review. |
| “IP không phải personal data” | Context có thể xác định cá nhân | Approved security purpose/granularity. |
| “MDC luôn safe vì chỉ metadata” | MDC nhận untrusted userRef/email | Trusted bounded MDC contract. |
| “Baggage chỉ là trace context” | Propagate tới multiple services/providers | No sensitive baggage. |
| “Sampling 1% là tuân thủ” | Một secret leak vẫn nguy hiểm | Content minimization trước sampling. |
| “Route log không có body là đủ” | URL/query có tokens và identifiers | Route template and approved query handling. |
| “HTTP headers luôn useful debug” | Authorization/Cookie/Set-Cookie chứa secrets | No blanket header dumps. |
| “Binding parameter logs giúp SQL tuning” | Raw input vào DB logs | QueryRef/performance metadata. |
| “Log exception message luôn vô hại” | Rejected values/SQL/URL có thể nằm trong cause | Stable reason codes and safe error handling. |
| “Log raw event chỉ khi lỗi” | Error input có thể chứa secret/attacker strings | eventId/schemaRef/reasonCode. |
| “DLQ là vùng nội bộ không cần governance” | Replay/raw PII và nhiều consumers | Restricted data copy with lifecycle. |
| “Prompt output không phải dữ liệu nguồn” | Có thể lặp sensitive context | AI input/output minimization and lifecycle. |
| “Embeddings không chứa dữ liệu cá nhân” | Có thể linkable hoặc suy luận | Actual risk assessment and controls. |
| “Mọi log thuộc security audit” | Audit purpose khác debug | Separate streams and approved fields. |
| “Audit phải giữ full request forever” | Excessive collection/retention | Actor/action/policy outcome and scoped evidence. |
| “Token bị log, xóa dòng là xong” | Token vẫn có thể dùng, copies nhiều | Revoke/rotate, containment, full copy assessment. |
| “S3 encrypted nên raw logs okay” | Nhiều principals có thể decrypt | Necessity, IAM, retention và scope. |
| “SIEM không bị truy cập công khai” | Internal privilege vẫn rộng | Source minimization + need-to-know IAM. |
| “Chỉ một vendor APM, không có onward sharing” | New features/subprocessors có thể xuất hiện | Feature-specific recipient/copy inventory. |
| “DPA có nghĩa được gửi mọi field” | Contract không thay approved purpose | Narrow data-flow authorizations. |
| “SDK upgrade không đổi logging” | New defaults/tags/capture settings | Versioned configuration and canary tests. |
| “Client gửi traceRef có thể tin” | Có thể chứa raw PII/log injection | Server-generated or tightly validated IDs. |
| “Test helper PASS là toàn hệ thống safe” | Gateway/collector/ORM/APM độc lập | End-to-end source-to-sink probes. |
| “Không tìm thấy canary = không leak bao giờ” | Missing sinks/formats can hide leaks | Coverage limits and ongoing discovery. |
| “Test với email thật mới đáng tin” | Sinh thêm personal data ở CI | Inert synthetic markers. |
| “Regex scan báo zero nên không có secret” | Encoded/novel secrets khó bắt | Avoid raw collection and review evidence scope. |
| “Sự kiện không nhạy cảm nếu là metadata” | Actor/tenant/asset refs có thể linkable | Classification, IAM and retention. |
| “Error tracking chỉ lưu stack trace” | Exception message có payload | Error normalization and SDK review. |
| “Tắt debug là dữ liệu cũ tự biến mất” | Cold archive/backup/vendor vẫn chứa | Lifecycle disposition and evidence. |
| “Valid incident hold cho phép giữ mọi raw log” | Hold thường scoped record class/case | Restricted evidence, exact hold review. |
| “Một log index deletion = all copies deleted” | Agent spools/support exports/backups | Per-copy inventory and states. |
| “Không có findings = an toàn tuyệt đối” | Detector/sink coverage có thể thiếu | Coverage denominator and unknowns. |
| “Có thể dùng full payload làm metrics labels” | PII và cardinality explosion | Bounded enums/buckets. |
| “Chỉ cần chặn email, file metadata vô hại” | Filename/object URL có thể chứa PII/grants | File-level minimized event contract. |
| “Ghi raw body giúp forensic lâu dài” | Tăng dữ liệu nhạy cảm không kiểm | Separate approved restricted case capture. |
| “Một approval debug toàn service là đủ” | Không scope tenant/field/time/recipient | Case-bound temporary diagnostics. |
| “Policy YAML tự ngăn logger khác” | Không có enforcement runtime | Tests, SDK controls, IAM and CI gates. |

### Mẫu câu hỏi khi code review

**Dòng log này phục vụ quyết định vận hành nào? Có thể trả lời chỉ bằng eventName, reasonCode và traceRef không? Field nào có nguồn tin cậy? Nếu DTO thêm trường nhạy cảm ngày mai, logger có thay đổi theo? Bản log này đi những đâu, ai đọc được, giữ bao lâu, có backup và vendor nào? Khi subject deletion hoặc token exposure xảy ra, xử lý được mọi copy không?**

Nếu không trả lời được, không nên mặc định merge logger full payload vì “nó chỉ chạy lúc lỗi”.

## 47. Checklist tự đánh giá và tiêu chí nghiệm thu

### 1. Inventory và classification

- Tôi biết mọi nơi có thể **ghi request, response, event, exception, SQL binds, AI prompts và attachments**?
- Tôi đã phân biệt **operational log, security audit, business SoR và restricted forensic evidence**?
- Tôi có **data inventory** cho app stdout, collector spool, central index, APM, SIEM, cold archive, vendor, CI, support exports?
- Tôi phân loại nội dung theo **actual fields/content**, không theo tên service “internal logger”?
- Tôi biết **free text, JSON nested, files, encodings, WebFlux/gRPC streams** có thể chứa sensitive data?
- Tôi biết **requestRef/tenantRef/IP** có thể linkable và cần access/retention?
- Tôi đã review **purpose/record class/retention/valid hold** cho các log copies?

### 2. Thu thập tối thiểu tại nguồn

- Tôi không log **toString toàn DTO/entity/event**?
- Tôi không dùng raw object serialization chỉ để viết log?
- Tôi không log **raw request body, response body, headers, cookies, full URL và query values** theo mặc định?
- Tôi không bật **SQL bound parameter logging** chứa dữ liệu khách hàng ở môi trường thật?
- Tôi đã kiểm **HTTP client wiretap và SDK debug logging** của dependencies?
- Tôi không log **raw exception.getMessage/rejectedValue** khi có khả năng chứa data?
- Tôi không đưa **prompts/RAG chunks/tool inputs/LLM outputs** vào trace mặc định?
- Tôi dùng **safe eventName/outcome/reasonCode/route template/duration bucket** thay raw values?
- Tôi định nghĩa **field allowlist, trusted source provenance, bounded lengths và fail-safe unknown fields**?
- Tôi không cho phép arbitrary MDC/span baggage ghi data không được review?

### 3. Masking, redaction và pseudonymization

- Tôi hiểu **masking tại dashboard** khác **minimizing collection ở application**?
- Tôi không coi **regex denylist** là phòng vệ đầy đủ trước encoded/nested/binary payload?
- Khi parser lỗi, tôi không fallback sang raw string?
- Tôi biết **SHA-256 email** có thể bị dictionary attack và linkable?
- Nếu dùng HMAC/pseudonymous IDs, tôi có **purpose/key lifecycle/access/linkability review**?
- Tôi không dùng **real token, bearer header, session cookie** làm trace ID?
- Tôi có cơ chế xử lý **log injection/control characters và untrusted request IDs**?

### 4. Spring Boot và hạ tầng observability

- Tôi đã kiểm **servlet filters, response handlers, MVC advice và default access logs**?
- Tôi đã kiểm **Spring WebFlux, Reactor doOnNext/doOnError, Netty wiretap và body caching**?
- Tôi đã kiểm **Hibernate SQL/bind categories, datasource proxy, JDBC driver**?
- Tôi đã kiểm **Kafka/Rabbit error paths, retries, DLQ và CDC before-images**?
- Tôi đã kiểm **OpenTelemetry attributes/baggage/span status** và external exporters?
- Tôi đã kiểm **APM/SIEM SDK versions, default config và AI analytics features**?
- Tôi hiểu sample rate chỉ giảm volume, không làm raw data được phép log?
- Tôi không trộn user-supplied tenantRefs vào audit security decision mà thiếu trusted authorization?
- Tôi đã kiểm **cross-tenant dashboard access và log export privileges**?

### 5. Testing và monitoring

- Tôi có **synthetic canary fixture** với email giả, notes marker, inert token và query marker?
- Tôi có tests **success, validation error, 500, retry, request/response, SQL, queue và AI paths**?
- Tôi scan **stdout, collector, log backend, APM, SIEM, CI artifacts** trong những sinks đã kiểm?
- Tôi phân biệt **test helper PASS** với **end-to-end sink verification**?
- Tôi ghi **untested/unknown copies**, không gọi test coverage 100% khi thiếu nguồn?
- Tôi có CI gate khi **DTO/schema fields hoặc SDK/observability config** thay?
- Tôi dùng **metric labels an toàn**, không gắn raw contact hay secrets vào alerts?
- Tôi đo **time-to-stop collection, secret-revocation, open findings, sink coverage và stale evidence**?
- Tôi có regression tests cho **exception message, log injection và request ID normalization**?
- Tôi có bảo đảm test environment không gửi email/SMS/payment/AI requests đến production không?

### 6. Incident, retention, deletion và exceptions

- Khi phát hiện token thực, tôi biết **revoke/rotate, contain access và assess exposure** trước khi đóng?
- Tôi đã xác định **mọi bản sao** gồm collector spool, vendor, backup, cold archive và exports?
- Tôi không xóa **valid incident evidence** chỉ vì có yêu cầu giảm dữ liệu; cũng không giữ tất cả vô hạn?
- Tôi phân biệt **deleted at source, hidden in UI, removed from log index, provider-reported và verified physical disposition**?
- Diagnostic exception có **caseRef, authority, exact scope, duration, controlled sink và auto-expiry**?
- Tôi không retroactively hợp thức hóa việc thu thập ngoài purpose/approval?
- Tôi ghi **incident/evidenceRef và trạng thái per-copy** thay vì chép raw payload vào issue tracker?
- Tôi đã review **vendor/subprocessor/region, contract, retention/training features và backup limitations**?
- Tôi có **ongoing discovery** khi bật AI feature/SDK mới hoặc thêm data sink?

### 7. Artifact bàn giao tối thiểu

1. **Source-to-sink logging map**: code sites, middleware, SDKs, destinations, data categories, owners, retention/holds và audiences.
2. **Approved event contracts and enforcement**: purpose-based field allowlists, trusted context resolution, safe error taxonomy, Spring Boot/SDK config, source-side suppression.
3. **Executable verification**: synthetic test cases, code/unit tests, E2E canary probes, CI review gates, actual sink coverage/evidence.
4. **Operational controls and incident response**: vendor IAM/export restrictions, retention/deletion, secret rotation, evidence holds, unknown copy status, metrics và ongoing monitoring.

Thiếu **(1)** không biết dữ liệu đi đâu; thiếu **(2)** code vẫn có thể in payload; thiếu **(3)** không biết config thực tế có hoạt động; thiếu **(4)** không kiểm soát được hậu quả khi một dòng log đã đi vào nhiều bản sao.

## 48. Tổng kết: thay “log everything” bằng quan sát có mục đích

Một kiến trúc logging lành mạnh có thể được tóm tắt như sau:

~~~text
Business/API/event input with classification and purpose
  -> Apply server-side authorization and data minimization
  -> Use protected system of record for full business content
  -> Construct reviewed event from trusted, allowed metadata only
  -> Validate schema, types, length, source, tenant/purpose and sink
  -> Emit structured log / audit with appropriate audience and lifecycle
  -> Export to known collectors/APM/SIEM under recipient constraints
  -> Test synthetic forbidden markers across actual supported sinks
  -> Monitor schema drift, new SDKs/AI features and unknown copies
  -> When leaked data is found: contain, revoke, assess, dispose and verify
~~~

### Kết quả học tập mong đợi

Sau bài này, người học có thể:

1. Nhận ra anti-pattern **log toàn bộ payload** trong Java/Spring Boot, REST, ORM, Kafka, trace, AI và CI.
2. Giải thích **rủi ro nhân bản dữ liệu** qua collector, APM, SIEM, vendor, backup và tickets.
3. Phân biệt **classification/masking/redaction/pseudonymization** với **thu thập tối thiểu ngay từ nguồn**.
4. Thiết kế **structured safe events**, reason code, route templates, trace ID và policy-based allowlist.
5. Viết và kiểm thử **Spring Boot safe logger, no-body HTTP filter, exception handler, JUnit + synthetic end-to-end canary**.
6. Xây **YAML policy, JSON event contract, SQL metadata catalog, test matrix, metrics và runbook**.
7. Quản trị **retention, access, holds, vendor/cloud copies, deletion và incident evidence** đúng phạm vi.
8. Báo cáo **những nơi đã verify, những nơi chỉ attested và những nơi còn unknown**, không tuyên bố tuyệt đối vượt bằng chứng.

**Kết luận:** **Log toàn bộ payload là anti-pattern của cả bảo mật, quyền riêng tư và kiến trúc dữ liệu**, không chỉ là vấn đề quá nhiều dòng log. Giải pháp bền vững là **định nghĩa mục đích quan sát, không thu raw content khi không cần, dùng safe event schema theo allowlist, bảo vệ và rút ngắn vòng đời của residual metadata, kiểm thử toàn chuỗi source-to-sink và xử lý những bản sao lịch sử có bằng chứng**. Khả năng debug tốt nên đến từ **mã lỗi rõ, correlation an toàn, metrics có ý nghĩa và synthetic reproduction**, không đến từ việc lưu mọi bí mật và hồ sơ khách hàng trong hệ thống logs.
