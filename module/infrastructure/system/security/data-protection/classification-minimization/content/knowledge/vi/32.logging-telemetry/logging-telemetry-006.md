# Trace context: Liên kết telemetry xuyên dịch vụ nhưng không lan truyền dữ liệu nhạy cảm

> **Chương:** Logging và telemetry  
> **Chủ đề:** Trace context  
> **Ngữ cảnh mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **trace, span, span context, trace ID, span ID, parent–child relationship, sampling flag, trace state và baggage**; phân biệt dữ liệu liên kết kỹ thuật với dữ liệu nghiệp vụ.
2. Hiểu nguyên lý **W3C Trace Context** và propagation qua HTTP, RPC, message broker, async workers; không coi các header trace là thông tin nhận dạng hoặc căn cứ phân quyền.
3. Thiết kế **trace context tối thiểu** hỗ trợ điều tra lỗi mà không sao chép raw PII, secret, access token, nội dung request/response hoặc tài liệu vào telemetry.
4. Phân loại và giới hạn **trace headers, resource attributes, span attributes, events, links, baggage, log correlation IDs, exemplars, service graph và dashboard metadata**.
5. Nhận diện rủi ro **header spoofing, trace-id collision/injection, baggage propagation, cross-tenant correlation, high-cardinality attributes, exporter/provider leakage** và sai lệch trust boundary.
6. Tích hợp context an toàn cho **Spring Boot/Java, OpenTelemetry API, MDC, thread pools, Reactor và messaging** theo nguyên tắc preserve correlation nhưng không preserve bí mật.
7. Thiết kế **allowlist, privacy-safe attribute projection, truncation, validation, fail-safe, exporter/collector controls, sampling và retention** với policy có kiểm chứng.
8. Phân biệt **context đã truyền**, **span đã được record**, **span được export**, **log được ingest** và **dữ liệu thực tế đã xóa khỏi mọi bản sao**.
9. Viết **policy-as-code, cấu trúc sự kiện mẫu, bảng kiểm thử, chỉ số giám sát và case study** trong hệ thống giao vận đa dịch vụ.

## 1. Trace context là gì?

**Trace context** là tập thông tin kỹ thuật cho phép nhiều thành phần của một hệ thống phân tán biết một công việc đang thuộc **trace nào**, span hiện tại có liên hệ với span trước như thế nào, cùng một số thông tin về quá trình truyền context. Nó hỗ trợ quan sát luồng xử lý của request **không cần nhúng toàn bộ dữ liệu nghiệp vụ vào log**.

Ví dụ khách hàng gửi yêu cầu xem trạng thái giao hàng:

~~~text
Mobile App
  -> API Gateway
  -> Order Service
  -> Delivery Service
  -> Notification Service
  -> Message Broker
  -> Async Delivery Worker
~~~

Khi các service cùng được liên kết theo trace, đội vận hành có thể biết request đang chậm ở đâu, bước nào trả lỗi, retry nào xuất hiện và kết quả xử lý là gì.

Tuy nhiên, **một trace ID chỉ là khóa liên kết telemetry**. Nó không được dùng thay **người dùng đã xác thực, tenantRef có thẩm quyền, permission, case assignment, business purpose hay audit identity**. Trace context có thể đi qua ranh giới mạng và chứa dữ liệu do bên ngoài gửi đến.

### 1.1. Ví dụ đúng và sai về mức dữ liệu

**Đủ để debug:** operation=GetDeliveryStatus, route=/api/orders/{orderRef}/status, http.response.status_code=200, latency=45ms, peer.service=delivery-service, traceId ngẫu nhiên.

**Không nên có:** họ tên khách hàng, số điện thoại, địa chỉ giao, Bearer token, toàn bộ URL với query raw, request body chứa hồ sơ, SMS payload, nội dung chứng từ, AI prompt hay SQL parameters.

Mục tiêu là **giữ ngữ cảnh thực thi**, không biến telemetry thành một **bản sao thứ hai của cơ sở dữ liệu khách hàng**.

## 2. Trace, span và quan hệ parent–child

| Khái niệm | Ý nghĩa | Điều không nên suy |
| --- | --- | --- |
| **Trace** | Biểu diễn một luồng công việc phân tán có liên kết | Một trace không nhất thiết tương đương một người dùng |
| **Span** | Đơn vị công việc với khoảng thời gian, attributes, events, status | Span không tự chứa quyền truy cập |
| **Trace ID** | Định danh của trace, thường là 16 byte trong W3C context | Không phải user ID, session token hay secret |
| **Span ID** | Định danh của một span, thường là 8 byte trong W3C context | Không phải business transaction ID |
| **Parent span ID** | Liên kết một span với span cha khi có quan hệ parent–child | Không phải dữ liệu chứng minh nguồn đã tin cậy |
| **Span context** | Trace ID, span ID, trace flags và trace state liên quan | Không mặc định an toàn khi đi từ internet |
| **Span attributes** | Metadata được gắn thêm như operation, status, service | Không được gắn raw PII chỉ vì có chỗ chứa |
| **Span events** | Mốc sự kiện trong span, đôi khi có attributes | Không phải nơi dump exception body |
| **Span links** | Liên hệ với span context khác, thường hữu ích cho async/batch | Không phải quan hệ phân quyền |
| **Resource attributes** | Metadata tiến trình/service/instance | Có thể lộ hostname, region, account hoặc tenant |
| **Baggage** | Cặp key/value truyền theo context cho downstream | Không phải kho đựng user profile hoặc secrets |

### 2.1. Một trace có thể có nhiều spans

~~~mermaid
flowchart LR
    A["API Gateway span"] --> B["Order Service span"]
    B --> C["Delivery Service span"]
    B --> D["Notification publish span"]
    D --> E["Queue consume span"]
    E --> F["Worker delivery span"]
~~~

Các span có thể chồng lấp, tách nhánh hoặc liên hệ theo **links** thay vì một cây cha-con đơn giản. Với batch consumer, không nhất thiết có một parent duy nhất tương ứng tất cả message đầu vào.

### 2.2. Trace context và business correlation

Một **business order reference** có thể cần tồn tại nhiều ngày; trace của một lần gọi API chỉ tồn tại quanh thực thi và một chu kỳ lưu telemetry. Không nên đưa business identifier raw vào trace ID hoặc dùng cùng một traceId cố định qua mọi hoạt động của một khách hàng.

Nếu cần liên kết vận hành với case cụ thể, cân nhắc **safe internal correlation reference** có quyền hạn chế hoặc **tra cứu hai chiều qua kho có ACL**, thay gắn mã khách hàng trực tiếp lên mọi span và log.

## 3. W3C Trace Context: Traceparent

Trong HTTP, chuẩn W3C sử dụng header **traceparent** để truyền thông tin liên kết tối thiểu.

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các phần thường gồm:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| version | 00 | Phiên bản định dạng |
| trace-id | 4bf92f3577b34da6a3ce929d0e0e4736 | 16 byte ID dưới dạng 32 chữ hex |
| parent-id | 00f067aa0ba902b7 | 8 byte ID dưới dạng 16 chữ hex |
| trace-flags | 01 | Cờ của trace, trong đó có sampled bit |

Các giá trị ví dụ trên là **dữ liệu kỹ thuật minh họa**, không phải ID thật. Các định dạng/giá trị được chấp nhận và ứng xử khi version khác cần theo **bộ propagator và đặc tả phiên bản triển khai**, không tự parse bằng regex thiếu kiểm thử. Không tạo ID toàn số 0 khi cần valid context.

### 3.1. Header có thể do client tự gửi

Một request ngoài internet có thể tùy ý gửi **traceparent**. Nó giúp *liên kết phân tán* nhưng không chứng thực người gọi. **Không dùng trace ID để quyết định session, tenant, billing scope, quyền xem hồ sơ hoặc rate-limit identity**.

### 3.2. Sampled bit không phải policy bảo mật

Sampled flag hỗ trợ truyền một gợi ý/quyết định sampling theo ngữ nghĩa công cụ. Nó không chứng minh dữ liệu an toàn để ghi hoặc export. Một bên ngoài có thể đặt cờ sampled; backend vẫn phải có chính sách thu thập và hạn metadata riêng.

### 3.3. Trường hợp thiếu hoặc không hợp lệ

Nếu header không có, sai cấu trúc hoặc bị từ chối theo trust policy, service có thể **khởi tạo context mới** phù hợp. Không để lỗi parsing gây vô hạn allocation, không log nguyên header chưa được làm sạch để debug, và không chấp nhận chuỗi trace ID tùy ý đưa thẳng vào index/dashboard.

## 4. Tracestate: Metadata theo hệ thống tracing

**tracestate** đi kèm trace context để các tracing systems hoặc vendor truyền state liên quan trong giới hạn đặc tả. Nó không phải nơi lưu hồ sơ cá nhân hoặc token.

~~~http
tracestate: vendora=opaque-value,vendorb=opaque-value
~~~

### 4.1. Những câu hỏi khi đánh giá tracestate

- Thành phần nào được phép thêm hoặc sửa entry?
- Value có chứa **customerRef, account number, internal hostname, deployment secret, sampling rule nhạy cảm** không?
- Có cần chuyển tracestate tới **third-party domain** hay chỉ intra-service?
- Các proxy, gateway, SaaS và collector có thể **ghi nguyên header** vào access log không?
- Có giới hạn kích thước, số entries và ký tự theo propagator không?
- Khi không tin source, cần **drop/replace hoặc giữ subset** nào?

Không dùng tracestate làm kênh truyền business data do không có hợp đồng ownership, retention và authorization phù hợp.

### 4.2. Không coi tracestate là bảo mật bằng mã hóa

Giá trị “opaque” không đồng nghĩa bí mật được mã hóa an toàn. Hệ thống nhận và các intermediaries có thể đọc header. Quy tắc tối thiểu là **không đặt dữ liệu bí mật vào tracestate** ngay từ đầu.

## 5. Baggage: Lợi ích và rủi ro lan truyền nhãn

**Baggage** là metadata dạng key/value thường được truyền xuyên process cùng context, phù hợp cho một lượng nhỏ thông tin thực sự cần ở downstream. Vì tính lan truyền rộng, baggage là nguồn rủi ro privacy đặc biệt.

Ví dụ **cần tránh**:

~~~http
baggage: customerEmail=real.person@example.com,phone=+84123456789
~~~

Ngay cả khi chỉ một service cần phone, baggage có thể xuất hiện ở **nhiều HTTP requests, spans, logs, outbound clients hoặc provider instrumentation**.

Ví dụ an toàn hơn khi có lý do và policy:

~~~http
baggage: workload-class=interactive,traffic-zone=internal
~~~

Cần xác minh các key này không tạo side-channel hoặc lộ domain/tenant trong bối cảnh cụ thể. **Không có danh sách key “an toàn tuyệt đối” cho mọi tổ chức**.

### 5.1. Baggage không phải mặc nhiên span attributes

Không phải mọi SDK/exporter tự chuyển toàn bộ baggage thành span attributes. Tuy vậy, instrumentation, libraries hoặc **baggage span processor** do ứng dụng cấu hình có thể làm vậy. Do đó phải kiểm tra **cả đường propagation và đường thu/export**. Không dựa vào giả định baggage chưa export thì không rủi ro: nó vẫn xuất hiện trên wire.

### 5.2. Hợp đồng baggage allowlist

Baggage chỉ nên chứa **key do đội nền tảng phê duyệt**, giá trị giới hạn, đã kiểm tra nguồn tin cậy, không chứa PII/secrets, có lý do truyền downstream. Nếu một service không cần baggage, có thể không cấu hình Baggage propagator hoặc **loại header** khi crossing boundary theo thiết kế.

### 5.3. Không truyền tenant identity qua baggage để cấp quyền

Giả sử client gửi **baggage: tenant-id=tenant-A**. Header này do client kiểm soát; một API không được lấy nó làm **effective tenant**. Tenant phải đến từ **authenticated principal, resource ownership và authorization service**. Nếu cần tenant attribution cho telemetry, dùng metadata đã xác minh ở server và quyết định rõ có được export không.

## 6. OpenTelemetry context: Carrier, propagator và scope

Trong OpenTelemetry, **context** có thể mang span hiện hành và baggage theo API. **Propagator** làm nhiệm vụ trích (extract) context từ một **carrier** như HTTP headers hoặc message metadata, rồi chèn (inject) sang downstream.

~~~mermaid
flowchart TD
    A[Inbound headers / message metadata] --> B[Propagator extracts context]
    B --> C[Current execution context]
    C --> D[Span created with parent or link]
    C --> E[Instrumented outbound call]
    E --> F[Propagator injects approved headers]
    D --> G[Span processor / exporter]
    G --> H[Collector / trace backend]
    I[Security policy and trust boundary] --> B
    I --> E
    I --> G
~~~

Các đường **B→C→E** là propagation; **D→G→H** là collection/export. Một hệ thống có thể propagate trace context nhưng **không record/export mọi span** do sampling; ngược lại span/log vẫn có thể thu dữ liệu dù một downstream không hỗ trợ propagation.

### 6.1. Trace continuity khác tự động gắn PII

Không cần gửi **email, phone, order details** để downstream biết request thuộc trace nào. Trace/span IDs đủ cho quan hệ kỹ thuật. Khi cần business correlation, lưu **bản ánh xạ an toàn trong hệ thống có quyền** thay copy toàn bộ business payload vào mọi span.

### 6.2. Cấu hình propagator phải có owner

Một service có thể được cấu hình **W3C Trace Context, Baggage hoặc format khác**. Cần inventory các propagator được kích hoạt, nơi dùng và quy tắc giao tiếp với vendor. Không bật nhiều kiểu propagation tràn lan mà không đánh giá header/log leakage.

## 7. Trace context không phải định danh và phân quyền

Một số nhầm lẫn nghiêm trọng:

| Sai lầm | Vì sao sai | Hướng đúng |
| --- | --- | --- |
| “Có cùng trace ID thì cùng user.” | Một trace có thể qua nhiều actor/service, ID có thể từ nguồn không tin | Xác thực principal và authorization độc lập |
| “Có traceparent hợp lệ nghĩa request được tin cậy.” | Header không phải chứng thực | Kiểm tra identity/token và resource permission |
| “Baggage tenant là tenant đã được xác minh.” | Client có thể gửi bất kỳ value | Tenant từ server auth/ownership |
| “Span attributes là audit evidence đầy đủ.” | Sampling có thể bỏ span, attrs có thể sai/thiếu | Audit với record riêng theo policy |
| “Trace ID đủ để chứng minh ai truy cập raw.” | Không có authoritative actor/action/purpose | Audit event với identity, scope và outcome |
| “Trace ID ngẫu nhiên là không nhạy cảm.” | Có thể liên kết nhiều thao tác và link qua dashboards | Tính quyền/retention/correlation |
| “Trace flags cho phép export.” | Sampling flag không là policy | Data collection/export policy riêng |

### 7.1. Audit trail và distributed tracing bổ sung nhau

**Trace** dùng để debug performance/error path, có thể sampled. **Security/privacy audit** cần đáp ứng yêu cầu bằng chứng riêng: actor, action, resource, purpose, authorization decision/outcome, timestamp và integrity controls theo policy. Không dựa vào sampled traces để làm sổ audit đầy đủ.

### 7.2. Trace IDs cũng có thể là dữ liệu liên kết

Một trace ID không trực tiếp nói ai là khách, nhưng **nếu có thể tra nó từ log cùng tài khoản, support ticket hay request IP**, nó có thể trở thành metadata liên kết với cá nhân. Cần kiểm soát **quyền xem trace, dashboard sharing, retention và cross-tenant access**, không công khai ID cùng raw snippets.

## 8. Kiểm kê các vị trí trace context xuất hiện

Một chương trình classification/minimization cần biết context lan tới đâu:

| Vị trí | Dữ liệu thường thấy | Rủi ro |
| --- | --- | --- |
| Incoming HTTP headers | traceparent/tracestate/baggage | Untrusted input, log raw headers |
| Reverse proxy/API gateway | Header copy, access logs | Wide log access, public tracing links |
| Java thread context | Current span, MDC | Leak khi thread reuse |
| Reactor async context | Context gắn reactive chain | Mất scope hoặc gán nhầm request |
| gRPC metadata | Propagated trace context | Metadata copied to logging interceptor |
| Kafka/RabbitMQ headers | Trace fields theo message | Retention/replay và downstream recipients |
| Span attributes/events | Route, status, exception metadata | PII/secrets từ instrumentation |
| Application structured logs | trace_id, span_id, operation | User/customer correlation và log body |
| Metrics exemplars | Trace ID gắn vào sample | Cross-domain trace links |
| Collector buffers | Spans trước sampling/filter | Raw copy tạm, queue/disk |
| Trace backend storage | Indexed spans và fields | Searchable data, retention |
| Support links/chat tickets | Deep link tới trace | Share tới người ngoài scope |
| APM/RUM SDK | Browser route, URL, session metadata | Client-side PII and consent |
| Third-party observability | Exported trace payload | Vendor purpose, region, retention |
| CI/test fixtures | Synthetic trace/log examples | Nguy cơ vô tình dùng raw prod |
| Backup/snapshot của telemetry | Old traces, indexes, attachments | Phục hồi data cũ |

### 8.1. Không chỉ quét application log

Một span tự động được tạo từ HTTP client có thể capture **URL, method, route, server address** và exporter đẩy ra provider ngay cả khi logger không ghi body. Instrumentation, agent config, collector transformations và backend indexing đều cần review.

## 9. Data classification của trace fields

Trace data nên được phân theo **nội dung và khả năng liên kết**, không theo nhãn “observability”.

| Field/nhóm | Rủi ro điển hình | Chính sách gợi ý |
| --- | --- | --- |
| Trace ID/span ID ngẫu nhiên | Liên kết sự kiện, không là business identity | Giữ khi cần, ACL/retention phù hợp |
| Operation/route template | Ít nhạy cảm nếu không chứa tài nguyên cụ thể | Dùng template, không raw path |
| HTTP method/status | Thường hữu ích cho debug | Cho theo service contract |
| Request URL query | Có thể chứa token, email, orderRef | Không thu nguyên chuỗi; chuẩn hóa route |
| User/tenant IDs | Linkable identity, business scope | Tránh raw; dùng lookup riêng nếu cần |
| IP/client geo | Dữ liệu có thể liên kết người | Giảm độ chính xác hoặc bỏ theo purpose |
| Authorization/Cookie | Credential hoặc session | Deny ở mọi đường telemetry |
| Baggage/tracestate | Có thể do bên ngoài kiểm soát | Allowlist/drop theo boundary |
| SQL statements/parameters | Raw PII, credentials, secrets | Không capture binds/raw queries |
| Exceptions/stack traces | Message có dữ liệu nội bộ hoặc raw values | Sanitized error type/code |
| HTTP body/response | Hồ sơ, địa chỉ, tài liệu, token | Không thu mặc định |
| Messaging payload | Before/after values, free text | Không log/enrich span từ payload |
| Resource attributes | Host, cloud account, region, deployment | ACL và field allowlist |
| AI prompt/completion | PII, trade secrets, content | Không thu raw theo mặc định |
| Third-party URLs | Có bearer signed links | Lưu domain/route class nếu cần, bỏ token |

### 9.1. Một attribute không luôn cùng độ nhạy ở mọi nơi

Ví dụ route **/orders/{orderRef}** là template; giá trị thực **/orders/ABC123** có thể tiết lộ một reference hoặc tenant. Một **error.code=ORDER_NOT_FOUND** ít nhạy cảm hơn **error.message="Khách X số Y..."**. Phải xét actual values và nơi nhận, không chỉ tên attribute.

### 9.2. Field unknown cần review

Instrumentation mới có thể thêm attributes không nằm trong taxonomy. Với telemetry egress nhạy cảm, cấu hình **allowlist hoặc processor hạn fields**, đồng thời inventory/schema review; không mặc định mọi attribute có prefix custom là được gửi đi.

## 10. Trust boundary: External client, internal services và vendor

Một trace có thể đi qua nhiều ranh giới:

~~~mermaid
flowchart LR
    A[Public client] --> B[API Gateway / trust boundary]
    B --> C[Internal Order Service]
    C --> D[Internal Delivery Service]
    C --> E[Partner API / external boundary]
    C --> F[Telemetry collector]
    F --> G[Observability provider]
    H[Classification and egress policy] --> B
    H --> E
    H --> F
~~~

**Chính sách propagation phải áp tại boundary**, không chỉ từng application.

### 10.1. Từ public internet vào hệ thống

Inbound traceparent có thể là **untrusted correlation hint**. Tuỳ mục tiêu vận hành, gateway có thể:

- Chấp nhận một remote trace context **đã validate** nhưng không nâng bất kỳ quyền nào.
- Tạo trace context mới và ghi **link có điều kiện** tới context cũ nếu cần chẩn đoán, thay vì giữ cùng trace xuyên tenant.
- Bỏ **baggage/tracestate** không thuộc allowlist.
- Bảo vệ khỏi headers quá dài, quá nhiều entries, giá trị sai định dạng và amplification.
- Gắn server-side metadata đã xác thực **trong boundary riêng**, không phản hồi ngược raw business identity ra client.

Không có quy tắc “luôn drop mọi traceparent ngoài internet” hoặc “luôn chấp nhận” áp cho mọi mô hình. **Threat model và nhu cầu distributed tracing** quyết định xử lý.

### 10.2. Từ nội bộ sang partner

Khi gọi API bên ngoài, trace header có thể lộ **một phần sơ đồ service, vendor state hoặc correlation ID**. Chọn **outbound propagation policy** theo recipient: có thể không truyền baggage/tracestate, hoặc chỉ truyền traceparent với bên đã có hợp đồng tracing. **Không đưa internal security context** sang bên nhận ngoài mục đích.

### 10.3. Từ collector sang SaaS

Collector export không chỉ trace ID mà có thể kèm attributes, events, errors và resource metadata. Cần **recipient/purpose/region approval**, transport security, data retention, RBAC, deletion workflow và kiểm tra policy ở exporter. **TLS chỉ bảo vệ đường truyền, không làm nội dung mặc nhiên được phép chia sẻ**.

## 11. Header spoofing, amplification và correlation misuse

Một attacker có thể đặt trace IDs cố định, sampled flag hoặc baggage dài nhằm gây tốn lưu trữ, liên kết sai request hoặc tạo mảnh log đáng ngờ.

### 11.1. Những rủi ro cần test

- **Trace ID injection:** đối tượng ngoài chọn ID trùng với một trace khác để gây nhiễu correlation.
- **Baggage pollution:** key/value tùy ý vượt qua gateway và lan tới nhiều service.
- **High-cardinality abuse:** trace attrs hoặc baggage sinh hàng triệu nhãn nếu đẩy sang metrics.
- **Oversized headers:** vượt budget, gây lỗi proxy/collector hoặc tăng chi phí.
- **Log injection:** xuống dòng/control chars trong baggage được logger in raw.
- **Cross-tenant inference:** link trace IDs từ dashboard một tenant sang tenant khác.
- **Sampling manipulation:** header do bên ngoài yêu cầu sampled, tăng lượng telemetry.
- **Information disclosure:** trace URLs hoặc tracestate có giá trị vendor/internal.

### 11.2. Kiểm soát

Validate header theo propagator, giới hạn kích thước/entries, allowlist baggage, không xuất raw header logs, kiểm tra authorization trên trace search UI, đặt rate/cost budgets. Khi vượt ranh giới, dùng **new trace hoặc sanitized propagation** theo policy. Không để dữ liệu trace ảnh hưởng quyết định access hoặc trực tiếp được execute như code/query.

## 12. Trace context tối thiểu nên mang gì?

Một contract thực dụng:

| Thông tin | Truyền trên wire? | Ghi vào telemetry? |
| --- | --- | --- |
| Validated traceparent | Có, trên đường tracing được phép | Trace/span IDs phục vụ correlation |
| tracestate | Chỉ khi vendor/partner contract cần | Không export raw nếu không có lý do |
| baggage | Rất ít key cho nhiệm vụ kỹ thuật | Không tự copy toàn bộ vào span |
| User ID, email, phone | Không dùng làm trace context | Tránh raw; audit system riêng khi cần |
| Access token/Cookie/API key | Không | Không |
| Authenticated tenant scope | Không lấy từ trace headers | Chỉ metadata server-derived nếu có purpose/ACL |
| Business case/orderRef | Không mặc định | Dùng safe lookup hoặc masked reference khi cần |
| Purpose/consent/permission | Không tin giá trị trong baggage | Audit/authorization records độc lập |
| Route template, status, latency | Không cần nằm trong header trace | Có, theo attribute allowlist |
| Full SQL or HTTP body | Không | Không mặc định |

### 12.1. “Ít key” quan trọng hơn “mã hóa key”

Nếu một service phải truyền data để vận hành, hãy đưa vào **API payload đã được kiểm soát** theo recipient-specific contract và auth, không nhét vào baggage để né schema review. Ngay cả dữ liệu đã mã hóa trong baggage vẫn có lifecycle/key/recipient issues và có thể bị log.

## 13. HTTP server: Extract, validate và tạo span

Một inbound HTTP flow có thể:

1. Gateway nhận request và **kiểm tra authentication/rate policy** độc lập.
2. Propagator parse trace headers được phép; untrusted/invalid context được xử lý theo policy.
3. Application tạo server span, dùng **route template** và status code làm attributes.
4. Security/IAM xác minh tenant/resource/actor; **không dựa vào trace context**.
5. Downstream được inject header đã chọn, không copy toàn bộ baggage.
6. Log chứa trace_id/span_id để correlation, không chứa credential/body.
7. Span và logs được export qua collector với **field filter, access và retention**.

### 13.1. Ví dụ một request an toàn hơn

~~~http
GET /api/orders/ORDER-DEMO-041/status HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
Accept: application/json
~~~

Trong telemetry, đặt **http.route=/api/orders/{orderRef}/status**, không tự ghi **ORDER-DEMO-041** vào span name hay URL attribute. Authentication/session headers không nằm trong ví dụ và không nên được dump.

### 13.2. Không trả ngược header nội bộ tùy tiện

Một server có thể truyền trace IDs cho client để hỗ trợ support theo hợp đồng, nhưng không echo **tracestate/baggage** chứa metadata nội bộ. Một trace identifier công khai nên được coi là **support reference**, không là credential cho người dùng xem trace.

## 14. HTTP client: Inject context có kiểm soát

Một outbound HTTP interceptor có thể inject trace context mà không tự copy business identifiers. Cần xử lý theo destination policy:

| Destination | Gợi ý |
| --- | --- |
| Internal service cùng boundary đã duyệt | Có thể propagate traceparent và approved tracestate |
| Partner theo hợp đồng tracing | Chọn minimum headers và recipient scope |
| Public webhook không yêu cầu tracing | Có thể tạo trace mới/không truyền baggage |
| OAuth/token endpoint | Tránh header data không cần; không log request/response secrets |
| AI/OCR external service | Không gửi raw prompt qua attrs/baggage; chỉ propagation đã duyệt |
| Untrusted redirect destination | Reevaluate propagation, không đem internal baggage theo redirect |

### 14.1. Redirect và retry

HTTP client có thể **follow redirect** sang host mới hoặc retry request ở endpoint khác. Instrumentation phải xét **host mới, auth headers và baggage**; không copy vô điều kiện mọi header vào redirect. Retry có thể tạo nhiều spans cùng một business operation; tránh gắn raw idempotency keys nếu là secret hoặc có thể liên kết cá nhân.

### 14.2. Không tự sửa trace IDs để mã hóa dữ liệu

Trace IDs nên được tạo theo cơ chế của tracing SDK và đặc tả để tránh collision. Không đặt order ID hoặc customer ID dưới dạng “hex encoded” trong trace ID — điều này lộ business identity và làm trace ID dự đoán được.

## 15. Java/Spring Boot và OpenTelemetry: Cách instrument an toàn

Một ứng dụng Spring Boot có thể dùng **OpenTelemetry instrumentation/agent hoặc starter tương thích** để propagate context và tạo spans. API và version cụ thể phụ thuộc stack đã chọn; ví dụ sau là **minh họa nguyên tắc**, không phải cấu hình dependency hoàn chỉnh.

### 15.1. Manual span tránh raw attributes

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class DeliveryStatusLookup {
    private final Tracer tracer;

    public DeliveryStatusLookup(Tracer tracer) {
        this.tracer = tracer;
    }

    public void lookup(String orderRef) {
        Span span = tracer.spanBuilder("delivery.status.lookup")
                .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Chỉ ghi thuộc tính đã qua policy, không ghi raw orderRef.
            span.setAttribute("operation.kind", "status_lookup");
            span.setAttribute("data.access_mode", "status_only");
            performAuthorizedLookup(orderRef);
            span.setAttribute("operation.outcome", "success");
        } catch (RuntimeException e) {
            span.setAttribute("operation.outcome", "error");
            // Không gắn e.getMessage() nếu có thể chứa PII/secrets.
            throw e;
        } finally {
            span.end();
        }
    }

    private void performAuthorizedLookup(String orderRef) {
        // Domain service giả định: thực hiện auth và business lookup.
    }
}
~~~

Lưu ý nếu muốn ghi exception qua SDK, cần xem **nội dung e.getMessage(), stack trace, cause và exception attributes** có dữ liệu nhạy cảm hay không. Không gọi recordException(e) một cách mặc định trên dữ liệu chưa kiểm soát; có thể dùng **sanitized error category/code** theo policy.

### 15.2. Instrumentation tự động vẫn cần review

Agent có thể tạo spans và attributes cho HTTP/DB/messaging mà code nghiệp vụ không gọi setAttribute. Do đó cần kiểm tra **cấu hình capture headers, URL query, SQL statements, message metadata, exception events và resource attributes**. Không chỉ review manual spans.

### 15.3. Thứ tự control

**Minimize tại instrumentation source → sanitize trước export → collector defense-in-depth → backend ACL/retention.** Không lấy collector filtering làm lý do cho phép mọi service thu raw data vào bộ nhớ và local queues.

## 16. Extract/inject Java: Header carrier và policy

Mã sau minh họa **cách dùng TextMapPropagator** với một carrier không chứa raw nghiệp vụ. Nó giả định bộ propagator đã được cấu hình trong SDK/GlobalOpenTelemetry phù hợp.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

public final class TraceHeaderPropagation {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    public static Context extract(Map<String, String> inbound) {
        // Caller phải validate/sanitize headers theo trust policy trước.
        return GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.current(), inbound, GETTER);
    }

    public static void inject(Context approvedContext,
                              Map<String, String> outbound) {
        // Outbound carrier chỉ đến endpoint đã được policy duyệt.
        GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(approvedContext, outbound, SETTER);
    }
}
~~~

### 16.1. Hạn chế của ví dụ

Đây không phải middleware production: Map đơn giản **không biểu diễn tốt multi-valued headers**, case-insensitive HTTP names và provider-specific metadata. Cần adapter của framework và policy trước/sau propagation; không tự cho người dùng thay đổi carrier của request đã có Authorization. **Với messaging, cần setter/getter cho carrier riêng** và phân biệt event keys.

### 16.2. Tách context và request authorization

Context extract có thể trả **remote span context**, nhưng không phải authenticated principal. Authorization phải dùng identity/session được xác minh; trace context vẫn chỉ phục vụ observability.

## 17. Structured logging và MDC: Chỉ liên kết, không sao chép

MDC (Mapped Diagnostic Context) của một số logging frameworks chứa metadata liên quan thread/context. Có thể đưa **trace_id/span_id** vào structured logs để ghép với spans.

~~~json
{
  "timestamp": "2026-11-30T09:00:00Z",
  "level": "INFO",
  "service": "order-service",
  "operation": "delivery.status.lookup",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "result_code": "SUCCESS",
  "duration_ms": 45
}
~~~

Đây là minh họa, không chứa raw orderRef, phone hoặc Authorization. Nếu hệ thống cần bản ánh xạ tới business case, lưu trong **authorized investigation system**, không in raw identifiers vào mọi log line.

### 17.1. MDC có thể bị rò giữa thread requests

Thread pool tái sử dụng thread. Nếu custom code đặt MDC nhưng không clear/restore đúng, log của user B có thể mang traceId/tenant từ user A. Ưu tiên cơ chế correlation do instrumentation/framework quản lý; với thủ công cần **try/finally và restore previous MDC**, không gọi clear bừa khiến context của tầng gọi bị mất.

### 17.2. Log attributes cũng cần classification

Trace ID, span ID và operation code hữu ích; nhưng **logger.error("Failed for " + customerEntity)** có thể tạo bản sao raw data trong log. Không để logger tự stringify domain entities, DTO hoặc exception có nội dung PII.

### 17.3. Trace links trong ticket

Một ticket chứa URL tới trace backend phải kiểm tra **RBAC của backend**; deep link không tự là credential hoặc phép chia sẻ. Không dán screenshots có raw span attributes vào kênh công cộng.

## 18. Context propagation qua thread pools và tác vụ bất đồng bộ

Khi xử lý bất đồng bộ, task có thể chạy trên thread khác. **Current context không tự được giữ đúng trong mọi kiểu executor**, và MDC truyền qua ThreadLocal có nguy cơ bị mất hoặc gán sai. Một request có thể được trace chính xác ở API nhưng các spans do worker tạo thành trace mới không liên kết.

### 18.1. Hai vấn đề khác nhau

- **Mất correlation:** worker không có parent context nên không nối vào trace.
- **Rò context sai người:** worker dùng context/MDC còn sót từ task khác, khiến log của tenant B bị gắn nhầm trace/metadata tenant A.

Vấn đề thứ hai còn có thể dẫn tới sai scope truy vấn nếu developer dùng MDC/baggage làm nguồn authority; thiết kế đúng **không bao giờ dùng MDC làm tenant authorization**.

### 18.2. Scope an toàn với Java Executor

Ví dụ **ý tưởng capture và restore context bằng OpenTelemetry Context**:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

public final class ContextAwareTasks {
    public static void executeWithCurrentTrace(
            Executor executor, Runnable task) {
        // Capture ở thread tạo task.
        Context parent = Context.current();
        executor.execute(() -> {
            // Scope tự restore context trước đó sau khi chạy.
            try (Scope ignored = parent.makeCurrent()) {
                task.run();
            }
        });
    }
}
~~~

Đoạn này minh họa OpenTelemetry **Context**, không tự giải quyết MDC của mọi logging framework hoặc lifecycle của request. Nếu dùng Java virtual threads, CompletableFuture, scheduled jobs, thread pools riêng hoặc third-party executor, cần test thực tế với instrumentation/version được chọn.

### 18.3. Không capture raw request entity

Hãy truyền **context references kỹ thuật** chứ không capture toàn bộ HTTP request, authentication token hoặc CustomerEntity vào task chỉ để giữ tracing. Business payload cần giao qua interface có quyền và lifetime riêng.

### 18.4. Span end và scope

Tránh để span context còn active sau khi task kết thúc, hoặc end span quá sớm trước khi async work hoàn tất. Một span có thể là parent của task, nhưng **trace continuity không đồng nghĩa một transaction cơ sở dữ liệu chung**.

## 19. Reactor, WebFlux và reactive context

Spring WebFlux/Reactor có execution model khác thread-per-request. Thread có thể xử lý nhiều stream; custom **ThreadLocal/MDC** không nhất thiết gắn đúng subscriber.

### 19.1. Cách tiếp cận

- Ưu tiên **automatic instrumentation/context propagation** tương thích với phiên bản Spring/Reactor/OpenTelemetry.
- Khi dùng Reactor Context thủ công, tránh biến nó thành kho user profile.
- Không lưu **Authorization header hoặc raw tenant/customer identifiers** trong context chỉ vì dễ truy cập downstream.
- Luôn kiểm tra backend authorization từ nguồn tin cậy, không tin baggage/MDC.
- Thử trên **subscribeOn/publishOn, retryWhen, flatMap, parallel, timeout và cancellation**.
- Đảm bảo cleanup khi reactive chain dừng hoặc exception, tránh MDC giữa subscriber.
- Nếu dùng bridge từ Reactor Context sang ThreadLocal, review scope và tắt/ghi đè đúng điểm.

### 19.2. Ví dụ conceptual

~~~text
Incoming HTTP request
  -> Extract trace context
  -> Authenticate principal independently
  -> Reactive pipeline stores approved tracing context
  -> Child spans for service and DB operations
  -> Outbound injects approved trace headers
  -> Subscriber completes/cancels
  -> Context scope cleaned/restored
~~~

Không minh họa bằng cách gắn **MDC.put("customerEmail", ...)** vào reactive map vì đây là mẫu sai vừa về privacy vừa có nguy cơ leakage giữa threads.

### 19.3. Kiểm thử reactive cross-request

Tạo hai request đồng thời cho tenant giả A và B, chạy qua cùng schedulers, rồi xác minh logs/spans không lẫn **trace_id, safe tenant classification và business operation**. Không chứng minh chỉ bằng một request tuần tự chạy thành công.

## 20. Message broker: Kafka, RabbitMQ, queue và scheduled jobs

Context có thể được truyền qua message headers. **Message producer** có một span publish, **consumer** có span receive/process; cách nối parent/links phụ thuộc instrumentation và topology.

~~~mermaid
flowchart LR
    A[HTTP receive span] --> B[Producer send span]
    B --> C[(Broker message + metadata)]
    C --> D[Consumer process span]
    C --> E[Retry/DLQ workflow]
    D --> F[Notification API]
    E --> G[Replay worker]
~~~

### 20.1. Header của message là dữ liệu, không phải quyền

Một message từ bên ngoài broker boundary có thể chứa **traceparent, baggage hoặc arbitrary headers**. Consumer phải validate schema/trust, không nhận **tenant-id** trong baggage làm quyền truy vấn. Tenant đến từ **authenticated producer/authorized event context và domain mapping**.

### 20.2. Producer và consumer khác thời điểm

Message có thể được consume sau nhiều giờ, khi user đã logout, token hết hạn hoặc purpose thay đổi. **Trace context** có thể tiếp tục liên kết theo một cách hữu ích, nhưng **authorization và retention phải re-evaluate** theo workflow, không kéo dài authority của người gọi từ lúc publish.

### 20.3. Fan-in, fan-out và span links

Một batch consumer xử lý 100 messages với nhiều trace IDs không có **một parent duy nhất** đúng nghĩa. **Span links** thường diễn đạt quan hệ với nhiều contexts tốt hơn việc ép tất cả thành một trace tree. Không tự nối unrelated tenants vào một trace có quyền tìm kiếm rộng chỉ để tiện dashboard.

### 20.4. DLQ và replay lưu trace context

Broker replay có thể phát lại baggage cũ hoặc tracestate vendor-specific. Trước reprocess, validate **current schema, deletion/retention decisions và current permissions**. Không đưa raw Kafka payload vào trace events để debug retry.

## 21. Span attributes, events và semantic conventions: Allowlist theo mục đích

Instrumentation thường dùng tên thuộc tính theo **OpenTelemetry semantic conventions** hoặc tên custom. Bộ attribute names/version có thể thay đổi theo SDK/semconv; cần review version đang triển khai thay vì hardcode giả định vĩnh viễn.

### 21.1. Ví dụ phân tầng fields

| Nhóm | Có thể giữ | Cần chặn hoặc review |
| --- | --- | --- |
| HTTP | method, route template, status | full URL, raw query, headers/body |
| RPC | method/service name chuẩn hóa | raw request protobuf, identity payload |
| Messaging | system, operation, generic topic class | raw message body/key liên kết user |
| DB | operation type, DB system, sanitized collection | SQL bind values, full statements có literals |
| Error | sanitized error class/code | message từ input/raw exception |
| Service resource | service name, environment class | secrets, exact host paths nhạy cảm |
| Business context | data.classification, access.mode (taxonomy) | phone/email/orderRef/subjectRef raw |
| AI/OCR | operation type, model class theo policy, latency | prompt/completion/document content |
| Security decision | policy ID/version, allow/deny code đã duyệt | raw actor/subject/token, credential |

### 21.2. Đặt tên span

Một span name như **GET /users/real.email@example.com** có thể bị index và hiển thị ở service maps. Dùng **GET /users/{userRef}**, **db.query**, **notification.send**, **delivery.status.lookup**. Không để user-controlled strings tạo tên span.

### 21.3. Attribute truncation không tương đương redaction

Giới hạn length/cardinality giúp chi phí và giảm tác động, nhưng chuỗi bị cắt vẫn có thể chứa số điện thoại hoặc token ở phần đầu. Phải **omit/sanitize semantic fields trước**, sau đó mới áp kích thước và sampling.

### 21.4. Span events

Events có thể rất tiện khi đánh dấu retry, timeout hoặc state transition. Dùng **reason_code=RECIPIENT_UNAUTHORIZED**, không đính **recipientAddress, full payload, scanner match excerpt**. Với trường hợp cần chứng cứ, gắn **evidenceRef** đến kho bảo vệ riêng.

## 22. URLs, SQL, HTTP headers và exception: Các nguồn leak phổ biến

| Source | Dạng rò rỉ | Cách thay thế |
| --- | --- | --- |
| URL path | /customers/actual-id/orders/real-ref | Route template và safe operation |
| URL query | email, token, signed URL | Chỉ query key names đã duyệt hoặc bỏ toàn bộ |
| Authorization | Bearer, Basic credentials | Không capture |
| Cookie | Session cookie, personalization | Không capture |
| HTTP request body | Address, phone, document | Operation/size class nếu thật sự cần |
| HTTP response body | Raw profile, OCR text | Status, code, duration |
| SQL statement | Inline literals chứa contact | DB operation/collection và sanitized query shape |
| SQL parameter binds | PII, tokens, passwords | Không collect |
| Exception message | ToString() của entity hoặc raw payload | Error type và controlled reason code |
| Exception stack | File path, source internals | ACL/retention và filtered attributes |
| Message key/payload | PII hoặc subject ID | Safe event type/topic/consumer state |
| AI prompt/completion | Toàn bộ hồ sơ dùng trong request | Token count band, operation, error code |
| RPC metadata | Authentication/custom raw headers | Explicit allowlist |

### 22.1. Redaction tại nguồn là ưu tiên

**Chặn capture** thường an toàn hơn gửi raw đi rồi mới redact trong collector. Collector filtering có thể là lớp thứ hai nhưng raw có thể đã xuất hiện tại **process memory, SDK queue, agent debug, network buffer, sidecar và crash dump**.

### 22.2. Khi SQL instrumentation thu statement

Có những công cụ thu SQL text đã loại parameters nhưng câu query vẫn chứa **literal values** do application nối string. Tốt nhất **parameterize query trong nghiệp vụ** và cấu hình instrumentation theo chính sách. Không quảng bá query shape là chắc chắn vô hại nếu schema/table names tiết lộ bí mật.

### 22.3. HTTP client redirects

Nếu tracing được inject vào outbound request rồi HTTP client redirect sang host khác, phải đánh giá destination mới và baggage/tracestate. **Không truyền internal tracing metadata hoặc auth headers tới host lạ** chỉ vì code tự follow redirect.

## 23. Trace–log–metric correlation và data minimization

Ba loại telemetry có mục đích khác nhau:

- **Traces:** liên kết chuỗi công việc, thời gian, status, spans và links.
- **Logs:** chi tiết sự kiện hoặc lỗi với mức dữ liệu đã tối thiểu hóa.
- **Metrics:** thống kê số lượng, độ trễ, tỉ lệ lỗi và labels có số giá trị hữu hạn.

Các hệ thống có thể correlation qua **trace_id/span_id** trong logs hoặc **exemplars** từ metrics. Điều đó tiện cho SRE nhưng cũng tạo khả năng **join dữ liệu** ở quy mô lớn.

### 23.1. Không gắn user ID vào metric labels

Một metric label customerEmail hoặc orderRef có thể gây **high cardinality** và lộ dữ liệu qua dashboards. Dùng **service, operation, route template, status class, deployment environment và policy-defined categories**. Một metric phục vụ performance không cần danh tính người dùng.

### 23.2. Exemplar tạo liên kết sang traces

Metric exemplar có thể chứa trace ID để mở trace tương ứng. Kiểm soát **RBAC qua toàn đường drill-down**: người được xem dashboard metrics không tự được xem mọi span chứa customer metadata. Một link trace không được thay authorization.

### 23.3. Audit và sampled telemetry

Một event bảo mật yêu cầu evidence có thể không xuất hiện ở traces do sampling. Nếu cần audit, xây **audit pipeline riêng có scope và integrity**; có thể ghi **auditEventRef** ở span theo policy, không đổi log debug thành nguồn audit pháp lý duy nhất.

## 24. Sampling: Giảm lượng trace không thay loại dữ liệu

Sampling có thể quyết định span/trace nào được lưu:

| Kiểu | Cách hoạt động tổng quan | Lưu ý bảo vệ dữ liệu |
| --- | --- | --- |
| Head-based | Quyết định từ sớm | Có thể mất dữ liệu phục vụ debug, không là redaction |
| Parent-based | Tham khảo parent context | Untrusted inbound flag không phải authority |
| Probability/rate | Lấy một tỷ lệ/tốc độ | Chưa chắc bắt được mọi sự cố |
| Tail-based | Quyết định sau khi thấy spans một thời gian | Collector đã nhận/buffer dữ liệu trước khi drop |
| Rules-based | Ưu tiên errors/latency/operations | PII trong errors vẫn phải sanitize |
| Remote sampling | Vendor/controller cung cấp policy | Kiểm tra trust/config và drift |

### 24.1. Sampling không phải phương tiện privacy chính

Nếu một span chứa raw password, giảm sampling xuống 1% vẫn có nguy cơ **1% số trace chứa password**. Phải loại secret ngay ở instrumentation, không dùng sampling để hợp lý hóa việc thu raw.

### 24.2. Tail sampler xử lý data trước khi bỏ

Collector tail sampling thường phải **buffer hoặc giữ nhiều spans để ra quyết định**; dữ liệu có thể đi qua process memory/queue trước khi bị drop. Do đó policy filtering/deny tại source hoặc trước tail sampler vẫn rất quan trọng.

### 24.3. Sampling và investigation

Trên hệ thống xử lý dữ liệu Restricted, có thể giảm sampling nhưng tăng **low-content operational counters** cho errors; security audit cần coverage riêng. Không tăng sampling toàn bộ rồi thu body/headers để điều tra một incident.

## 25. Span links, async traces, retries và trace boundaries

**Span link** cho phép liên hệ một span với context khác mà không nhất thiết tạo quan hệ parent–child. Hữu ích trong:

- Batch processing nhiều messages.
- Fan-in/fan-out workflows.
- Retry làm việc theo một decision mới.
- Workload được enqueue lâu sau request gốc.
- Consumer xử lý event từ nhiều producers.
- Tách trust boundary nhưng vẫn muốn liên kết sự kiện theo phạm vi có quyền.

### 25.1. Link là quan hệ kỹ thuật, không là quyền

Một worker xử lý event của tenant B không tự được quyền đọc dữ liệu tenant A chỉ vì có span link sang trace A. **Business authorization** vẫn phải kiểm tra actor/workload, resource và purpose.

### 25.2. Không lạm dụng trace lâu dài

Một workflow kéo dài nhiều ngày có thể có nhiều traces liên kết qua **jobRef/evidenceRef có kiểm soát**. Đừng dùng cùng traceId cố định cho mọi hoạt động suốt đời khách hàng; nó vừa tạo correlation lớn vừa làm performance/retention sai mô hình.

### 25.3. Retry không nhất thiết là một request thành công

Một span client ghi **requested=SEND** không chứng minh downstream đã nhận; retry hoặc timeout có thể gây trùng tác vụ. Traces giúp quan sát sự kiện, nhưng kết luận delivery phải dựa **outbox/provider/consumer evidence** theo workflow, không chỉ status “OK” trên một span.

## 26. Collector, exporter, processor và data-plane boundaries

Một deployment telemetry điển hình:

~~~mermaid
flowchart TD
    A[Applications and SDKs] --> B[Local agent / collector]
    B --> C[Filter and transform processors]
    C --> D[Sampling / batching / queue]
    D --> E[Export to approved backend]
    E --> F[Trace search / dashboards]
    E --> G[Long-term telemetry storage]
    H[Privacy allowlist and policy] --> A
    H --> C
    H --> E
    I[RBAC/retention and audit] --> F
    I --> G
~~~

### 26.1. Layered controls

1. **Source instrumentation:** không capture body/secret/PII ngoài mục đích.
2. **SDK/span processor:** áp attribute limits và clear fields không được duyệt.
3. **Local agent/collector:** filter/transform, batch/queue bảo vệ, TLS/mTLS theo topology.
4. **Egress/exporter:** chỉ recipient/region/dataset có quyền, allowlist fields.
5. **Backend:** tenant isolation, RBAC, retention, search-index controls.
6. **Incident/disposal:** scrub existing data/copies theo policy và bằng chứng.

### 26.2. Processor ordering

Nếu sampler, routing hoặc exporter được chạy **trước processor lọc PII**, raw data có thể đã tới thành phần khác. Thiết kế theo actual pipeline order và test end-to-end. Không cho rằng một rule redact ở collector sẽ sửa dữ liệu đã ghi tại **app local logs, sidecar disk queue hoặc provider intake**.

### 26.3. Collector queues và failed exports

Retry/batching có thể dùng **in-memory/disk-backed queue**, chứa raw spans nếu đã ingest. Đây là một bản sao cần quản trị: file permissions, encryption, key access, capacity, TTL/lifecycle, backup/restore và cleanup khi service shutdown/decommission.

### 26.4. Telemetry routes cũng cần classification

Một collector có thể fan-out cùng trace sang vendor A, internal storage và security analytics. Mỗi recipient có purpose/fields/retention khác nhau; **không dùng một payload giàu raw attributes cho mọi bên chỉ vì đơn giản cấu hình**.

## 27. Trace backend, third-party provider và quyền truy cập

Observability platform có thể có dashboard, service map, span search, raw event search, share link, API export, workspace replication và integrations. **Trace data là một dataset riêng**, không tự “nội bộ” chỉ vì đội SRE sở hữu.

### 27.1. Đánh giá provider và recipient

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Dữ liệu nào được gửi? | Trace IDs, attrs, events, logs, URLs, resource metadata |
| Mục đích là gì? | Performance, incident response, service health hay security |
| Có field nào không cần? | Raw user IDs, full URL, error message chứa PII |
| Nơi lưu và xử lý? | Region/account/provider/subprocessors theo policy |
| Ai được tìm kiếm? | SRE, support, developers, vendor operators |
| Có export/share? | API key scope, dashboard public links, integrations |
| Retention? | Traces, logs, search indexes, snapshots, queues |
| Có quyền xử lý xóa/sửa? | Mechanism, acknowledgment và verification |
| Có backup/restore? | Snapshot và dữ liệu cũ trở lại như thế nào |
| Có incident procedure? | Block egress, credential rotation và evidence |

### 27.2. Tách quyền dashboard với quyền raw spans

Một người xem latency dashboard không nhất thiết cần xem mọi trace. Tạo **role/view** theo nhu cầu: overview metrics có thể rộng hơn raw traces; raw event/debug views cần approval hoặc time-bounded access khi chứa metadata nhạy cảm.

### 27.3. Không đưa trace ID vào link công khai như credential

Một deep link chứa trace ID chỉ nên là **locator**; backend phải kiểm tra authorization cho dataset/tenant/time window. Không xây API **GET /traces/{traceId}** trả raw spans cho bất kỳ ai biết ID.

### 27.4. API key và exporter credentials

Exporter keys là secrets và thường cho phép ghi dữ liệu vào vendor. Không log keys khi export fail, không gắn vào trace attributes, không truyền bằng baggage. Dùng secret manager và giới hạn endpoint/permissions/rotation phù hợp.

## 28. Browser RUM, mobile telemetry và client-side tracing

Web/mobile SDK hoạt động ở phía người dùng nên có thể thấy **URL thật, referrer, form data, DOM contents, console output, network headers, device metadata, crash snapshots**. Một số công cụ còn ghi replay hoặc screenshots.

### 28.1. Khác biệt so với tracing backend

- Client code chạy trong môi trường có thể bị sửa; **không là nguồn tin cậy cho permission**.
- URL có thể chứa **email, case ref, reset token**.
- Console logs có thể ghi state, error objects hoặc response body.
- Navigation/interaction names có thể là text do user nhập.
- Session replay/screenshots có thể chứa raw form fields.
- SDK tự động instrument XHR/fetch có thể record URLs/query và headers.
- Baggage/tracestate đi từ client tới API là **untrusted data**.

### 28.2. Privacy-by-design cho RUM

1. Chỉ instrument events và network dimensions **cần cho performance UX**.
2. Dùng route templates và **remove query/hash fragments** theo policy.
3. Không thu text của input fields, contenteditable, message/chat hoặc tài liệu.
4. Tắt/giới hạn replay/screenshots nếu không có purpose/authorization và masking đã được kiểm chứng.
5. Cấu hình allowlist/denylist **trước khi SDK gửi dữ liệu**; test SDK update.
6. Chọn session identifiers tạm thời theo purpose và giới hạn liên kết đa phiên.
7. Tách telemetry performance khỏi analytics/marketing nếu phạm vi/mục đích khác nhau.
8. Kiểm tra bên nhận, retention, key và quyền support đối với RUM data.

### 28.3. Consent và nghĩa vụ phụ thuộc bối cảnh

Khi nào cần thông báo, lựa chọn hoặc căn cứ xử lý cụ thể phụ thuộc pháp luật/chính sách áp dụng. Không tự khẳng định một hành vi UI nào đủ đáp ứng mọi trường hợp. Trọng tâm kỹ thuật là **không thu raw fields không cần**, áp policy có owner và khả năng kiểm chứng.

## 29. Retention, xóa và bản sao telemetry

Trace context không tồn tại chỉ trong process. Sau export, có thể có **trace index, log index, metrics exemplars, collector queues, cold archive, backup, support ticket, screenshots và bản copy của provider**.

| Target | Điều cần review |
| --- | --- |
| SDK buffer | Cấu hình memory và flush/cancel |
| Collector queue | Disk persistence, TTL, ACL, encryption |
| Trace backend | Span field schema, index lifecycle và query rights |
| Log backend | Structured logs, indexes, cold storage |
| Metrics/exemplars | Link traces và labels có thể liên kết người |
| Provider export | Region, subprocessor, retention và deletion process |
| Backup/snapshot | Bản đã hết hạn còn trong archive không |
| Incident case | Evidence hold riêng theo scope |
| CI/test telemetry | Synthetic fixtures, staging trace data |
| Browser/mobile cache | SDK storage, offline send queue |

### 29.1. Phân biệt các hành động xóa

- **Disable collection:** ngăn thu dữ liệu mới.
- **Remove attribute:** ngăn một field tiếp tục được ghi/export.
- **Restrict access:** hạn người được xem dataset hiện có.
- **Delete trace/index:** xử lý dữ liệu ở target có hỗ trợ xóa.
- **Expire retained data:** xử lý theo data lifecycle của backend.
- **Delete external copy:** yêu cầu/đối soát ở provider theo contract.
- **Rebuild search index:** loại field/trace đã dispose khỏi index mới.
- **Backup lifecycle:** hết hạn snapshot/restore gate theo chính sách.
- **Crypto-erasure:** chỉ khi key/data dependency và holds được đánh giá.

### 29.2. Trace ID không phải công tắc xóa mọi bản copy

Dữ liệu tương ứng một request có thể nằm trong traces, log entries, metrics exemplars và support tickets. **Xóa traceId ở APM không tự xóa log index, DLQ, provider backup hoặc screenshot đã chia sẻ.**

### 29.3. Không bịa retention window chung

Thời hạn lưu phụ thuộc **service/data categories, purpose, rủi ro, nghĩa vụ và policy được xác minh**. Trace performance ngắn hạn có thể có lifecycle khác security audit hay incident evidence. Không áp một mốc ngày cố định cho mọi bản telemetry.

### 29.4. Restore có thể làm dữ liệu cũ xuất hiện lại

Nếu khôi phục trace/log storage từ snapshot trước deletion, phải **reapply deletion/restriction decisions và index policy trước khi cho phép query**. Restore rehearsal cần kiểm tra cả trace backend RBAC và leaked fields cũ.

## 30. Khi phát hiện PII hoặc secret trong trace context

Đây là tình huống DLP cho chính observability. Một span chứa raw phone, token hoặc baggage đưa email vào mọi outbound headers là **sự cố thu thập/chia sẻ dữ liệu cần xử lý theo scope**, không chỉ là lỗi format.

### 30.1. Quy trình containment

1. **Xác minh detector/finding và source:** header, instrumentation, log statement, exception hay exporter.
2. **Ngừng thu và lan truyền từ nguồn**: sửa baggage, header capture, span attributes, logger, SDK config.
3. Nếu có secret, đánh giá **revoke/rotate credential** theo thẩm quyền và dependency thực.
4. Xác định **trace span/log/provider destinations**, thời gian, asset category và người có quyền xem.
5. Hạn quyền query/export và share links trong lúc đánh giá.
6. Đánh giá có **subject/tenant/linkability** và onward sharing nào.
7. Dùng đúng deletion/retention/incident workflow; **không xóa mù dữ liệu đang hold**.
8. Xử lý indexes, caches, collector queues, cold storage, provider copies nếu thuộc scope.
9. Nếu gửi sang bên ngoài, ghi **ACK → APPLIED → VERIFIED** riêng theo bằng chứng.
10. Viết regression test ngăn cùng field tái xuất trong spans/logs khi retry/error.
11. Đóng case với giới hạn kiểm chứng rõ, không tuyên bố mọi bản đã bị xóa chỉ vì một query zero hits.

### 30.2. Không tạo thêm bản sao khi điều tra

Một analyst đính kèm raw span JSON vào ticket chung có thể làm rò dữ liệu lần thứ hai. Ưu tiên **safe evidenceRef, masked excerpt khi cần, metadata rule/source/target**, raw evidence chỉ trong vault có quyền và retention riêng.

### 30.3. Telemetry có thể không thấy đủ mọi sự kiện

Do sampling, dropped spans, network failures hoặc ingestion errors, **không tìm thấy một trace không chứng minh request chưa xảy ra**, và **phát hiện một attribute không tự chứng minh user đã thấy thông tin**. Kết luận mức độ phơi lộ phải dựa evidence phù hợp.

## 31. Policy-as-code: Trace context và telemetry minimization

Pseudo YAML sau chỉ minh họa chính sách, **không phải cấu hình vendor có thể triển khai nguyên văn**.

~~~yaml
policy_id: privacy_safe_trace_context
version: 5
taxonomy_ref: approved_data_classification_v2

purpose:
  - distributed_request_debugging
  - service_reliability_monitoring
  - approved_incident_investigation

propagation:
  inbound:
    validate_w3c_trace_context: true
    reject_oversized_headers: true
    traceparent_is_not_authentication: true
    untrusted_baggage_default: drop
    allowed_baggage_keys:
      - workload-class
      - traffic-zone
    baggage_value_format: restricted_enum
  outbound:
    trusted_internal:
      traceparent: allow
      tracestate: approved_entries_only
      baggage: approved_keys_only
    external_unapproved:
      baggage: drop
      tracestate: drop
      traceparent: risk_review_or_new_trace

collection:
  span_name: static_or_route_template
  allowed_span_attributes:
    - operation.kind
    - operation.outcome
    - data.access_mode
    - http.request.method
    - http.route
    - http.response.status_code
    - peer.service
  forbidden_attributes:
    - raw_customer_email
    - raw_phone
    - delivery_address
    - authorization_header
    - cookie
    - sql_bind_values
    - request_or_response_body
    - raw_ai_prompt_or_completion
    - bearer_signed_url
  error_recording: sanitized_code_and_type
  raw_baggage_to_span: forbidden
  resource_attributes: approved_allowlist

export:
  sanitize_before_external_export: true
  approved_recipient_and_region_required: true
  collector_queue_protection_required: true
  sampling_is_not_a_privacy_control: true
  cross_tenant_raw_trace_search: denied

governance:
  raw_pii_in_logs_and_trace_evidence: forbidden
  trace_ids_not_used_for_authorization: true
  retention_policy_ref: approved_telemetry_lifecycle
  audit_access_to_raw_traces: true
  record_per_target_deletion_outcomes: true
  on_unknown_classification: restrict_or_review
~~~

### 31.1. Policy phải gắn vào điểm thực thi

- HTTP gateway / SDK propagators: header validation và baggage filtering.
- Instrumentation: span/attribute allowlist, URL/SQL/error capture settings.
- Logger/MDC: structured fields, no raw DTO, thread scope cleanup.
- Broker producer/consumer: headers, retry/DLQ và trusted identity.
- Collector: transform/drop fields, route/export/sampling order.
- Trace backend: RBAC, tenant isolation, retention, query audit.
- Incident/deletion process: per-copy evidence và restore reconciliation.

Một YAML được merge không tự chứng minh tất cả service đã áp. Cần đo **policy version deployed, effective field presence và negative tests** trên đường export thực.

### 31.2. Fail behavior phải phân biệt use case

Nếu collector không nhận được spans, một request nghiệp vụ có thể vẫn cần chạy; nhưng không vì vậy mà SDK được **dump raw body vào file fallback**. Với logging/audit bắt buộc cho nghiệp vụ rủi ro, phải thiết kế **secure audit failure path riêng**; không áp fail-open/fail-closed tùy tiện cho mọi endpoint.

## 32. Telemetry schema và evidence ledger tối thiểu

Một contract minh họa cho span đã được làm sạch:

~~~json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service": "order-service",
  "operation": "delivery.status.lookup",
  "http": {
    "method": "GET",
    "route": "/api/orders/{orderRef}/status",
    "status_code": 200
  },
  "data": {
    "classification_band": "Confidential",
    "access_mode": "status_only"
  },
  "result_code": "SUCCESS",
  "duration_ms": 45,
  "policy_version": "trace-context-v5"
}
~~~

Đây không phải cấu trúc chuẩn bắt buộc của OTLP hay một SDK cụ thể, chỉ minh họa dữ liệu được phép ghi vào nội bộ theo policy. Không có full URL, subjectRef, phone, SQL bind, request body, bearer token hoặc AI prompt.

### 32.1. Event review cho telemetry privacy

~~~json
{
  "reviewRef": "TRACE-PRIVACY-DEMO-028",
  "sourceServiceRef": "ORDER-SERVICE",
  "dataCategory": "personal.contact",
  "findingCode": "RAW_CONTACT_IN_SPAN_ATTRIBUTE",
  "originType": "AUTO_INSTRUMENTATION",
  "traceScopeRef": "TRACE-SCOPE-DEMO",
  "policyRef": "privacy_safe_trace_context-v5",
  "actions": [
    {
      "target": "source-instrumentation",
      "action": "DISABLE_RAW_ATTRIBUTE",
      "state": "VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-A"
    },
    {
      "target": "external-trace-backend",
      "action": "DELETE_SCOPED_EXISTING_DATA",
      "state": "PENDING_PROVIDER_VERIFICATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Dữ liệu và IDs chỉ mang tính mô phỏng. Một traceScopeRef cũng có thể liên kết với cá nhân hoặc case; review ledger phải có ACL/retention, không đưa raw findings vào SIEM chung.

### 32.2. Schema review khi nâng phiên bản agent

Một instrumentation update có thể thêm fields hoặc đổi tên theo semantic conventions. CI nên so **observed attribute keys** với allowlist, test values synthetic và kiểm tra exporter output. Không suy version mới tự được bảo vệ vì application code không đổi.

## 33. Bộ kiểm thử trace context, privacy và security

| Tình huống | Kết quả cần kiểm chứng |
| --- | --- |
| HTTP request có traceparent hợp lệ | Trace liên kết theo policy |
| Header thiếu hoặc invalid | Context mới/safe fallback, không crash hoặc log raw |
| Client tự chọn trace ID của tenant khác | Không dùng để vượt auth hoặc xem trace khác |
| Header quá dài | Bị giới hạn đúng boundary |
| Baggage chứa email/phone | Bị loại trước lan truyền/export theo rule |
| Baggage có key lạ | Không được propagate nếu ngoài allowlist |
| Tracestate chứa secret | Bị chặn/strip, không log |
| Sampled flag do client đặt | Không vượt telemetry/security policy |
| Gateway tới partner | Không gửi internal baggage/secret |
| Redirect sang host khác | Reevaluate headers/destination |
| HTTP route chứa orderRef thật | Telemetry chỉ ghi route template |
| URL query có signed token | Không xuất raw URL |
| Authorization/Cookie được bật capture | Negative test fail và rule chặn |
| Spring manual span với entity ToString | Không tạo raw payload |
| Auto instrumentation HTTP/DB | Attribute keys/values đều phù hợp |
| SQL bind có email | Không xuất query parameter |
| Exception chứa token | Sanitized reason code, không raw message |
| Thread pool reuse A rồi B | MDC/context không lẫn |
| WebFlux publishOn/flatMap | Correlation đúng theo subscriber |
| CompletableFuture task | Context được restore/cleanup |
| Kafka producer→consumer | Trace continuity, không dùng baggage auth |
| Kafka DLQ replay | Header validation và current permissions |
| Batch nhiều messages | Span links/correlation đúng, không trộn quyền |
| Metric label nhận user ID | Không xuất high-cardinality identifier |
| Exemplar dẫn tới trace | Backend RBAC vẫn enforce |
| Tail sampling bỏ trace | Raw sensitive fields đã bị chặn ở source |
| Collector processor order sai | Test phát hiện raw trước export |
| Collector disk queue | Permissions/encryption/TTL đúng |
| SaaS exporter thêm resource attrs mới | Quarantine/review field ngoài allowlist |
| RUM navigation có email trong URL | URL được chuẩn hóa |
| RUM SDK capture form values | Không thu raw |
| Trace deep link chia sẻ public | Không bypass query authorization |
| Cross-tenant trace search | Không trả dữ liệu tenant khác |
| Sampling tắt span nhưng audit phải có | Audit pipeline riêng vẫn đáp ứng policy |
| Secret đã lỡ export | Playbook containment, rotation khi cần |
| Xóa trace ở backend A | Không tự đánh dấu logs/backup B là deleted |
| Restore trace backup cũ | Reapply privacy/deletion controls |
| SDK upgrade đổi semantic attrs | Schema regression phát hiện |
| Client gửi trace IDs định dạng 0/corrupt | Propagator reject/replace phù hợp |

### 33.1. Given–When–Then

~~~text
Given:
  - client gửi baggage có customerEmail và token
  - API Gateway là untrusted ingress boundary
When:
  - request được propagate tới Order Service
Then:
  - baggage không thuộc allowlist bị drop
  - traceparent được xử lý theo trust policy
  - service vẫn xác thực principal độc lập
  - exporter không chứa email hoặc token

Given:
  - hai requests của tenant A và B chạy trên một executor
  - middleware dùng MDC và async tasks
When:
  - thread được tái sử dụng
Then:
  - mỗi log thuộc trace request chính xác
  - không rò MDC/attrs của A sang B
  - tenant authorization không dựa MDC

Given:
  - SQL query dùng bind parameter chứa phone
  - auto instrumentation có thể tạo db span
When:
  - span được export
Then:
  - chỉ có operation/query shape đã duyệt
  - không có SQL bind/raw phone
  - test kiểm tra chính payload exporter

Given:
  - collector tail sampling bỏ một trace
  - service đã vô tình ghi Authorization trong span
When:
  - privacy test đánh giá data flow
Then:
  - vẫn coi là lỗi thu raw trước sampler
  - sửa instrumentation, không chỉ giảm sampling

Given:
  - trace backend đã xóa một span
  - cùng request vẫn có logs và snapshot
When:
  - yêu cầu kiểm chứng data disposition
Then:
  - không ghi overall VERIFIED nếu targets khác pending
  - ghi owner, phương pháp và residual risk riêng
~~~

### 33.2. Fixture và phương pháp

Ưu tiên **synthetic customers, fake tokens, test domains và test tenants**. Dùng instrumented integration tests chạy qua gateway, HTTP client, queue, collector, exporter mock và trace backend sandbox; kiểm tra **output wire payload**, không chỉ instrumentation config. Không gửi token thật vào test để chứng minh detector hoạt động.

## 34. Case study: Trace context trong nền tảng giao vận

Một hệ thống phục vụ trạng thái đơn hàng có:

~~~text
Mobile Client
  -> API Gateway
  -> Order Service
  -> Delivery Service
  -> Notification Service
  -> Kafka notification-events
  -> Notification Worker
  -> Third-party email/SMS provider

Telemetry:
  OpenTelemetry SDK/agent
  -> Collector
  -> Internal APM + External Observability SaaS
~~~

### 34.1. Hiện trạng

1. API nhận **traceparent/baggage** từ mobile client.
2. Baggage được một đoạn middleware tùy biến thêm **customerEmail**.
3. Order Service đặt span name theo raw URL có **orderRef**.
4. Exception của Delivery Service in toàn bộ domain entity với phone/address.
5. Notification producer copy baggage sang Kafka headers; retry/DLQ giữ payload.
6. Notification Worker dùng thread pool nhưng MDC không clear đúng, gây trộn trace.
7. Một HTTP client follow redirect sang provider mới và gửi baggage theo.
8. Collector tail sampling bỏ nhiều spans, nhưng trước đó ghi disk queue với raw fields.
9. APM có trace search quyền rộng cho nhiều developer.
10. Một metric exemplar dẫn từ dashboard công khai nội bộ tới trace chứa raw contact.
11. External SaaS lưu span attributes ở region/retention chưa review rõ.
12. Một production snapshot được clone sang staging để điều tra, có log/trace cũ.
13. Security yêu cầu không cho raw contact/secret xuất sang telemetry, nhưng vẫn giữ khả năng debug latency và errors.

### 34.2. Threat analysis theo điểm chặn

| Vị trí | Vấn đề | Giải pháp |
| --- | --- | --- |
| Client→Gateway | Baggage untrusted | Validate, allowlist/drop, không dùng cho auth |
| Gateway→Order | Trace ID có thể bị client chọn | Trace continuity theo policy, không là tenant ID |
| Order spans | Raw URL/orderRef | Route template, safe operation |
| Delivery exception | Domain entity ToString | Sanitized error code, safe stack policy |
| Kafka header | Email trong baggage | Không propagate PII, versioned metadata contract |
| Async worker | MDC reuse | Proper context scope and cleanup |
| Provider redirect | Leak internal tracing | Reevaluate outbound destination/headers |
| Tail sampler | Raw data vào buffer trước drop | Source minimization, processor ordering |
| APM RBAC | Developer xem raw của tenant khác | Tenant/workload scope, restricted raw view |
| Metrics exemplar | Public drill-down link | Trace backend authorization |
| External SaaS | Recipient/region/retention drift | Egress policy, contract, audit |
| Staging snapshot | Old sensitive traces | Synthetic data/controlled copy and lifecycle |

### 34.3. Thiết kế mới

1. Gateway nhận traceparent theo trust policy và bỏ toàn bộ baggage không được duyệt.
2. Principal/tenant được xác minh bằng **auth service**, không từ trace headers.
3. Order Service ghi **operation=delivery.status.lookup** và route template.
4. Chỉ gắn **data.access_mode=status_only**, response status, duration và sanitized code.
5. Delivery Service không log raw CustomerEntity hay exception message chứa PII.
6. Event producer chỉ phát fields recipient thật sự cần; trace propagation tách khỏi data contract.
7. Worker restore context đúng cho mỗi task và không dùng MDC cho permission.
8. Outbound provider không nhận internal baggage/tracestate ngoài hợp đồng.
9. SDK config/collector allowlist lọc attributes trước khi gửi external.
10. Tail sampler vẫn có thể dùng để giảm chi phí, nhưng không được coi privacy filter.
11. Dashboards metrics và trace search có RBAC khác nhau; trace deep link không bypass.
12. Traces/logs/collector queues có retention, disposal và restore gates theo policy.
13. Một alert phát hiện email/token trong telemetry có playbook containment và evidenceRef.
14. Test cross-tenant, async, redirect, Kafka replay, RUM URL, exporter payload và backend access.

### 34.4. Mẫu telemetry trước và sau

**Trước (không nên):**

~~~json
{
  "name": "GET /orders/ORDER-REAL-123/status?email=real@example.com",
  "attributes": {
    "customer.phone": "+84000000000",
    "auth.token": "REDACTED_DEMO_TOKEN_SHOULD_NOT_APPEAR",
    "exception.message": "Cannot ship to Person A at raw address"
  },
  "baggage": {
    "customerEmail": "real@example.com"
  }
}
~~~

Các giá trị trên chỉ là **ví dụ giả** để nhận diện dạng lỗi, không phải dữ liệu cá nhân hay token thật.

**Sau (theo policy tối thiểu):**

~~~json
{
  "name": "GET /api/orders/{orderRef}/status",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "attributes": {
    "operation.kind": "delivery_status_lookup",
    "data.access_mode": "status_only",
    "http.response.status_code": 200,
    "operation.outcome": "success"
  }
}
~~~

### 34.5. Điều kiện nghiệm thu

- Một trace vẫn liên kết được qua Gateway, Order, Delivery và Worker.
- Baggage không chứa/không lan truyền email, phone, auth secrets.
- Không còn full URL/SQL bind/domain entity trong spans hoặc logs.
- Context được restore/cleanup đúng khi thread/reactive reuse.
- Không lẫn trace IDs giữa tenant A và B khi chạy đồng thời.
- Kafka headers/retry/DLQ được kiểm tra và có retention/permission.
- Redirect sang provider mới không mang internal baggage.
- Collector queues/exporter payload không chứa raw fields bị cấm.
- RBAC dashboard không cấp quyền xem mọi trace.
- Khi đã lỡ thu dữ liệu, disposition có target/evidence rõ.
- Dữ liệu staging/test không chứa production PII ngoài exception hợp lệ.
- Không đánh đồng trace presence với security audit coverage.

### 34.6. Bài tập

1. Vì sao traceparent hợp lệ không chứng minh người gửi được xác thực?
2. Một business orderRef có nên được đặt trong trace ID không?
3. Baggage khác span attributes như thế nào?
4. Vì sao một collector sampling 1% vẫn có thể vi phạm minimization?
5. Cách ngăn log của tenant A bị gắn context tenant B khi thread reuse?
6. Trong batch Kafka, nên dùng parent-child hay span links?
7. Vì sao lưu raw URL trong span name có thể gây leakage?
8. RUM SDK có thể thu gì dù backend không log request body?
9. Khi gửi trace sang external SaaS, cần đánh giá những metadata nào?
10. Nếu cần liên hệ trace với hồ sơ nghiệp vụ, nên đặt mapping ở đâu?
11. Mốc nào chứng minh một trace đã được export nhưng không cho biết đã được đọc?
12. Khi xóa trace ở APM, còn cần kiểm tra những bản nào?

## 35. Checklist review Trace context trước production

- **Scope:** Có purpose rõ cho trace/log/metric và người chịu trách nhiệm.
- **IDs:** Trace ID/span ID là correlation, không là actor/tenant auth.
- **W3C:** traceparent/tracestate được parse đúng và validate ở trust boundary.
- **Baggage:** Key/value allowlist, không chứa phone/email/token/case raw.
- **Ingress:** Client headers không được tin làm quyền hoặc policy decision.
- **Egress:** Partner/provider nhận tối thiểu header và metadata được duyệt.
- **Routes:** Span names dùng route templates, không raw path/query.
- **Attributes:** Có semantic/category allowlist và unknown-field handling.
- **Errors:** Không tự thu raw exception message/domain entity.
- **SQL:** Không log bind parameters và literal values nhạy cảm.
- **HTTP:** Authorization/Cookie/body và signed URLs không được capture.
- **Messaging:** Kafka/RabbitMQ headers/retries/DLQ được bảo vệ theo lifecycle.
- **Async:** Executor, CompletableFuture, scheduled, Reactor context không bị trộn.
- **MDC:** Có cleanup/restore đúng, không chứa customer profile.
- **Sampling:** Chỉ giảm dung lượng, không thay sanitization.
- **Collector:** Filter trước external export, disk queues được quản trị.
- **Resource attrs:** Host/region/account/service metadata được review.
- **RUM:** URL, forms, replay/screenshot có privacy controls được kiểm thử.
- **AI/OCR:** Prompt/completion/document text không xuất raw vào span.
- **Metrics:** Không gắn identifiers high-cardinality, exemplars có RBAC.
- **Trace backend:** Tenant isolation, per-role query/export permission.
- **Provider:** Recipient, region, contract, retention và copy scope rõ.
- **Retention:** Trace/log/exemplar/collector/backup có lifecycle.
- **Deletion:** Không nhầm xóa một trace với xóa mọi bản sao.
- **Incidents:** Secret/PII leak có workflow containment và safe evidence.
- **Test fixtures:** Synthetic, không dùng token hoặc hồ sơ thật.
- **Regression:** Agent/SDK/semconv upgrade làm test attribute schema.
- **Evidence:** Có per-target method, outcome và giới hạn xác minh.
- **Audit:** Security audit có thiết kế riêng, không phụ thuộc trace sampling.
- **Closure:** Unknown/partial targets không bị đánh dấu VERIFIED.

## 36. Tổng kết

**Trace context** giúp các dịch vụ trong hệ thống phân tán liên kết spans, logs và quá trình thực thi; nhưng **trace IDs, tracestate, baggage và metadata quan sát không phải identity, permission hay mục đích sử dụng dữ liệu**. Khi telemetry được truyền qua gateway, queue, collector và nhà cung cấp, một giá trị trong header hoặc attribute có thể tạo ra nhiều bản sao ngoài chủ đích.

Quy trình triển khai phù hợp là **xác định mục đích quan sát → thiết kế trace/span context tối thiểu → validate W3C headers và trust boundaries → không đưa PII/secrets vào baggage, URL, SQL, logs và span attributes → propagate context đúng qua HTTP/async/messaging → enforce allowlist tại nguồn và collector → bảo vệ exporter, trace backend và RUM → quản lý sampling, RBAC, retention, xóa và restore → kiểm thử dữ liệu thực tế đi qua wire và per-target evidence**.

Một hệ thống đạt yêu cầu khi **vẫn điều tra được latency và lỗi xuyên dịch vụ mà không cần phát raw customer data vào telemetry**, không nhầm trace IDs thành business authority, không lan truyền context sai giữa các request/tenant và không tuyên bố việc xóa telemetry đã hoàn tất nếu các bản sao/provider còn chưa được kiểm chứng.



