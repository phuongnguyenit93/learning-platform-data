# API data contract

Trong chương **API và message** thuộc module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **API data contract** là thỏa thuận có thể kiểm chứng giữa bên cung cấp (producer/provider) và bên sử dụng (consumer/client) về **cấu trúc, ý nghĩa, chất lượng, quy tắc xử lý, quyền truy cập, phiên bản và vòng đời** của dữ liệu được trao đổi qua API hoặc message. Hợp đồng này không chỉ nói một trường là string hay integer; nó còn cần xác định **trường nào thực sự cần, dùng cho mục đích gì, có nhạy cảm không, người nhận được phép thấy dạng raw/masked/aggregate nào, và khi thay đổi schema thì nghĩa vụ nào phải theo dữ liệu**.

Ví dụ ứng dụng giao hàng cung cấp API trả trạng thái đơn. Người dùng chỉ cần mã trạng thái và thời điểm dự kiến, nhưng service lại trả toàn bộ entity gồm tên, số điện thoại, địa chỉ, ghi chú hỗ trợ và token thanh toán. Dù UI chỉ hiển thị hai trường, raw payload đã vượt ranh giới tới trình duyệt hoặc hệ thống khác. Một API contract tốt xác định **projection trả ra** và kiểm tra runtime để cấm các trường không được duyệt. Cùng nguyên tắc áp dụng cho message broker: một event chỉ cần thông báo trạng thái đổi không nên phát toàn bộ hồ sơ khách hàng tới mọi subscriber.

Bài học bám theo mục tiêu của mô-đun: **phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, mục đích sử dụng đến phạm vi chia sẻ; áp dụng masking, giảm thu thập, retention, xóa dữ liệu và bảo vệ logs, backups, bản sao và dữ liệu kiểm thử trong suốt vòng đời**. Các mẫu OpenAPI, JSON Schema, AsyncAPI, Protocol Buffers, Java/Spring Boot, SQL và YAML dưới đây là ví dụ học tập; cần đối chiếu với phiên bản framework, tooling, chính sách và nghĩa vụ thực tế trước khi triển khai.

> **Quy tắc cốt lõi:** **Contract phải mô tả dữ liệu được phép tạo/nhận/chia sẻ, không chỉ dữ liệu có thể serialize.** Schema validation, authorization, purpose controls, field projection, event delivery và retention là những kiểm soát bổ sung nhau; một file OpenAPI đúng cú pháp không tự bảo đảm tính riêng tư hoặc quyền truy cập tại runtime.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **API data contract, interface schema, transport protocol, data product contract, access policy, business workflow và retention schedule**.
2. Định nghĩa trường dữ liệu ở mức **name, type, format, constraints, units, nullability, semantics, classification, purpose, source, owner và lifecycle**.
3. Thiết kế request/response DTO theo **allowlist, strict validation, output projection, least privilege và separation of concerns**.
4. Sử dụng **OpenAPI/JSON Schema**, hiểu các lựa chọn với **GraphQL, gRPC/Protocol Buffers, AsyncAPI và event schemas**.
5. Rà soát **PII, secrets, regulated fields, tenant/record/field permissions, masking, pseudonymization, inferred data và unknown labels**.
6. Phân biệt **authentication, authorization, consent/legal basis khi áp dụng, purpose limitation và data minimization**.
7. Xử lý **required/optional/nullable, default, unknown fields, nested objects, polymorphism, timestamps, money, enum, identifiers và pagination**.
8. Thiết kế **schema evolution, backward/forward compatibility, expand–migrate–contract, API versions và consumer-driven tests**.
9. Quản trị **message contracts**, DLQ, retry/replay, idempotency, webhook recipients, schema registry, tombstones và deletion propagation.
10. Kiểm soát dữ liệu trong **errors, debug logs, API gateway, telemetry, cache, export, test fixtures, backups và external vendors**.
11. Áp dụng **Java/Spring Boot DTO/controller/service, SQL safe projection, OpenAPI, JSON Schema, YAML policy, Mermaid và pseudocode**.
12. Xây **CI/CD quality gates, integration/contract tests, negative authorization tests, privacy regressions, monitoring và runbook** cho contract changes.

## 2. API data contract là gì?

API contract mô tả một **cam kết có phiên bản** về các hành vi mà producer phải đáp ứng và consumer được phép kỳ vọng. Một data contract đủ tốt có thể gồm:

- **Operation**: endpoint, method, message topic/event type hoặc RPC method.
- **Identity/tenant**: chủ thể, resource scope và cách ủy quyền.
- **Payload schema**: fields, type/format, required/nullability, range, enum và nested shapes.
- **Semantic contract**: ý nghĩa, units, timezone, status transitions và business invariants.
- **Sensitive data profile**: nhãn, mức C/I/A, masking và allowed representation.
- **Purpose/recipient**: mục đích được phép, consumer categories và ranh giới chia sẻ.
- **Quality/freshness**: nguồn sự thật, thời điểm cập nhật, consistency và completeness.
- **Behavior**: error responses, pagination, filtering, idempotency và concurrency rules.
- **Lifecycle**: event retention, cache, deletion/correction, version deprecation và evidence.
- **Governance**: owner, approvals, exception process và review triggers.

### 2.1. Contract là lời hứa ở ranh giới

Một field tồn tại trong database không có nghĩa nó thuộc API. Một field thuộc API public không mặc nhiên có quyền xuất hiện trong debug logs. Một field được gửi cho partner A không mặc nhiên được gửi cho partner B.

### 2.2. Contract không chỉ mô tả kiểu dữ liệu

String không nói liệu đó là phone, email, opaque reference, secret hay free-text note. Integer không nói đó là VND, số giây, milliseconds hay epoch. Business semantics và data classification cần được định nghĩa.

### 2.3. Contract cần có enforcement

OpenAPI/AsyncAPI là artifact để thống nhất và hỗ trợ kiểm thử; runtime authorization, validation, field omission, rate/resource controls và lifecycle enforcement mới quyết định dữ liệu nào thực sự qua ranh giới.

### 2.4. Không làm quá mức cho mọi endpoint

Một health endpoint trả trạng thái có thể chỉ cần schema đơn giản. Với dữ liệu khách hàng, thanh toán, dữ liệu regulated hay API đối tác, cần chi tiết về permissions, purpose, masking và lifecycle. Độ sâu contract phải tương xứng rủi ro.

## 3. Các loại API/message contract thường gặp

| Loại | Giao diện | Đơn vị dữ liệu | Điểm dễ sai |
|---|---|---|---|
| REST/HTTP JSON | GET/POST/PATCH + JSON | Request/response | Overposting, overfetching |
| GraphQL | Query/mutation/subscription | Selected fields/resolvers | Nested authorization, introspection/data graph |
| gRPC/Protocol Buffers | RPC + typed messages | Protobuf fields | Unknown fields, field numbers, default semantics |
| Webhook | Outbound HTTP event | Event payload | Recipient auth, replay, secrets |
| Event bus/Kafka | Pub/sub asynchronous | Event envelope/payload | Multiple consumers, retention/DLQ/replay |
| Queue/workflow | Command/job message | Work item | Duplicate execution, stale authorization |
| Data export API | Download/report | File/object | Bulk PII sharing, TTL/copies |
| Streaming API | SSE/WebSocket | Sequence of updates | Long-lived subscriptions, tenancy drift |
| AI/tool API | Tool schema/prompts | Context/result | Raw context leakage, provider recipients |

### 3.1. Chia sẻ qua API và event khác nhau

Request/response thường có requester cụ thể ở thời điểm gọi. Event pub/sub có thể được lưu trong topic, sao chép qua brokers và đến nhiều consumers sau đó; việc phát event phải đánh giá recipient scope cả hiện tại và tương lai.

### 3.2. Transport encryption không quyết định purpose

TLS bảo vệ đường truyền nhưng không tự hạn ai được subscribe topic, gọi download endpoint hoặc dùng data cho một mục đích khác.

### 3.3. Hợp đồng đồng bộ và bất đồng bộ đều cần version

Một consumer cũ có thể vẫn đọc event từ DLQ hoặc replay nhiều tháng sau. Thay đổi cấu trúc phải tính đến dữ liệu lịch sử, không chỉ producer mới.

## 4. Mô hình producer – contract – consumer – policy

~~~mermaid
flowchart LR
    A["Authoritative business data"] --> B["Producer/application"]
    B --> C["Allowed field projection + sanitization"]
    C --> D["API or event contract validation"]
    D --> E{"Identity, tenant, purpose, action allowed?"}
    E -->|No| F["Denied + minimal audit"]
    E -->|Yes| G["API response / broker publish"]
    G --> H["Approved consumer / recipient"]
    H --> I["Authorized use + retention + deletion"]
    J["Data inventory + classification"] --> C
    K["Access/purpose policy"] --> E
    L["Schema registry + version tests"] --> D
    M["Copy/recipient inventory"] --> I
~~~

### 4.1. Producer chịu trách nhiệm tối thiểu hóa output

Client có thể yêu cầu field subset, nhưng producer phải tự giới hạn fields theo policy. Không dựa vào việc frontend không render một thuộc tính.

### 4.2. Consumer có trách nhiệm độc lập

Nhận dữ liệu hợp lệ từ một API không tự cho phép dùng ngoài purpose, giữ vô hạn hoặc chia sẻ cho subrecipient. Contract cần chỉ rõ obligations và data flow.

### 4.3. Schema registry không thay policy engine

Schema registry giúp quản lý type/version, không tự kiểm tra người dùng có quyền đọc raw phone. Tương tự, IAM role không bảo đảm payload chỉ có fields được duyệt.

## 5. Data inventory: biết trường nào tồn tại trước khi hợp đồng hóa

Trước khi định nghĩa API, kiểm kê những nguồn dữ liệu được sử dụng:

| Asset | Ví dụ field | Rủi ro/nghĩa vụ |
|---|---|---|
| orders | orderRef, status, completedAt | Linkability, Integrity |
| recipient_contact | phone, address | Personal contact/Confidential |
| payments | credentialRef, paymentStatus | High sensitivity/Integrity |
| support_cases | noteText, orderRef | Unstructured/Unknown |
| delivery_events | time, route, outcome | Location/time inference |
| session_identity | subjectRef, tenantRef, scopes | Authentication/authorization |
| export_registry | recipient, fileVersion, expiresAt | Data sharing/retention |
| logs/backups | request bodies/snapshots | Secondary copies |

### 5.1. Field-level classification

Không chỉ đặt Confidential trên cả API. Một response có routeName Internal, customerPhone Confidential và paymentCredential Restricted. Contract nên có field profile và cơ chế từ chối field chưa được duyệt.

### 5.2. Unknown là trạng thái cần xử lý

Free-text support note có thể chứa identity documents hay secrets. Không tự gán Public chỉ vì PII scanner không phát hiện pattern. Tách xử lý unstructured data với default deny hoặc scoped review.

### 5.3. Source truth và data lineage

Một field response nên liên kết với sourceAssetRef/sourceFieldRef và transformationRef có quyền. Điều đó giúp phát hiện nơi field nhạy cảm đã được sao qua nhiều APIs, events, BI exports và AI/RAG connectors.

### 5.4. Metadata cũng có rủi ro

Tên schema, resource key, tenant IDs hoặc field tên nhạy cảm có thể tiết lộ business architecture. Contract repository và schema registry cũng cần access control, audit và retention.

## 6. Thiết kế trường dữ liệu: schema và semantics

Định nghĩa fields theo **hợp đồng business**, không chỉ Java type.

| Thuộc tính | Câu hỏi |
|---|---|
| Name/path | Tên field và JSON path có ổn định? |
| Type | String, integer, decimal, boolean, object, array? |
| Required/optional | Có bắt buộc trong operation này không? |
| Nullable | Có cho phép giá trị null không? |
| Format | Date-time, UUID, opaque ID, URI, email? |
| Range/length | Min/max và giới hạn bytes/depth? |
| Unit/currency | Milliseconds, seconds, VND, decimal scale? |
| Enumeration | Unknown/future enum values được xử lý sao? |
| Default | Default khi không gửi có khác null không? |
| Semantics | “Completed” nghĩa đã đối soát hay chỉ đã gửi? |
| Classification | Internal/Confidential/Restricted/Unknown? |
| Purpose/recipient | Ai được xem dạng nào? |
| Source/provenance | Giá trị lấy ở nguồn nào, bản nào? |
| Lifecycle | Có được cache/log/export/retain? |
| Evolution | Khi thay tên/type sẽ tương thích thế nào? |

### 6.1. Required khác nullable

Một field có thể bắt buộc phải hiện diện nhưng giá trị được phép null; hoặc không bắt buộc xuất hiện và khi vắng sẽ không được suy thành null. Client cần biết sự khác nhau, đặc biệt khi PATCH.

### 6.2. Timestamp có timezone

Một time field nên dùng định dạng không mơ hồ như RFC 3339 date-time và nêu timezone/precision/time meaning; lưu ý eventTime khác receivedAt hay processedAt. Không đổi đơn vị seconds → milliseconds âm thầm.

### 6.3. Money và decimal

Không dùng float nhị phân cho số tiền chính xác khi không có chính sách rounding phù hợp. Contract nên có currency code và integer minor units hoặc decimal string với scale được duyệt; định nghĩa rounding/overflow.

### 6.4. Identifiers không là secrets

Một orderRef có thể là opaque reference dùng tra cứu, nhưng không phải bằng chứng quyền sở hữu. API phải authorize resource lookup theo verified identity/tenant; không dùng “ai biết orderRef cũng được đọc”.

## 7. Required, optional, null, empty và PATCH

Sự khác nhau của các trạng thái này có thể dẫn đến sai lệch quyền hoặc dữ liệu.

| Trạng thái JSON | Ý nghĩa có thể có trong contract PATCH | Nguy cơ |
|---|---|---|
| Field absent | Không thay đổi | Code mapper có thể gán null |
| Field null | Xóa giá trị nếu operation cho phép | Xóa nhầm hoặc bypass validation |
| Empty string | Giá trị rỗng hợp lệ/không hợp lệ tùy field | Overwrite sai |
| Empty array | Thay danh sách bằng rỗng | Mất quyền/recipient |
| Unknown field | Reject hoặc ignore theo policy | Mass assignment/shadow data |
| Duplicate JSON key | Parser-dependent | Hành vi không nhất quán giữa gateway/app |

### 7.1. Merge Patch vs JSON Patch

Nếu dùng JSON Merge Patch hoặc JSON Patch, phải định nghĩa rõ semantics chuẩn tương ứng, operation authorization và field allowlist. Không coi generic object mapper cập nhật entity từ JSON là an toàn.

### 7.2. Optional không có nghĩa không validate

Một email/phone optional khi có mặt vẫn cần format/length/allowed purpose và sanitization thích hợp. Có thể không nhận phone hoàn toàn nếu workflow không cần nó.

### 7.3. Xóa giá trị có nghĩa vụ riêng

Một DELETE hoặc PATCH null cho customer data có thể kích hoạt data correction/deletion workflow, audit và downstream propagation, không chỉ set database column bằng null rồi coi mọi bản sao biến mất.

## 8. Hợp đồng an toàn: allowlist thay vì serialize entity

### 8.1. Rủi ro Entity-as-DTO

Một ORM entity có thể thêm cột mới như internalRiskScore, paymentToken hoặc recipientPhone. Nếu controller trả entity trực tiếp, field mới tự xuất hiện trong JSON và được ghi vào client cache/logs ngay cả khi frontend bỏ qua.

### 8.2. DTO theo operation

- OrderStatusView: orderRef, status, estimatedDeliveryAt.
- SupportOrderView: orderRef, maskedPhone, deliveryStatus trong case được assign.
- DeliveryPartnerTask: taskRef, contact đúng purpose và expiry có quyền.
- OrderExportProfile: chỉ fields được approved, bulk export là action riêng.
- OrderUpdateRequest: các trường caller thực sự được sửa, không nhận ownerRole hoặc tenantRef.

### 8.3. Không tin annotation ẩn một field là toàn bộ bảo vệ

Một serialization annotation có thể ẩn field trong một DTO nhưng endpoint khác, Map/JSON conversion, logging, events, GraphQL resolver hoặc export vẫn mở raw. Cần data contract + runtime tests cho từng đường chia sẻ.

### 8.4. Chỉ nhận field đã duyệt

Unknown fields nên được từ chối ở các request nhạy cảm để phát hiện client drift hoặc injection. Với public API cần forward compatibility, có thể dùng explicit extension namespace có validation và classification riêng, không tự gộp arbitrary extension vào entity.

## 9. Chỉ dẫn về data classification và nghĩa vụ

### 9.1. Nhãn bảo mật

Confidentiality cho biết hậu quả khi lộ; Integrity cho biết hậu quả nếu bị sửa; Availability cho biết hậu quả nếu bị xóa/mất. Một action EXPORT có trọng tâm C, một PATCH paymentStatus có trọng tâm I, một DELETE backup có thể ảnh hưởng A.

### 9.2. Obligation metadata

Ngoài nhãn cần xem purposeRef, approved recipients, region/contract restrictions, consent/legal basis khi áp dụng, retentionRuleRef, activeHoldRef, redactionProfile và data subject rights.

### 9.3. Classification propagation

Nếu một field Confidential được copy nguyên vào event, output thường cần bảo vệ tương ứng. Aggregation/masking/tokenization **không tự hạ nhãn**; phải xem khả năng liên kết/suy luận và declassification có thẩm quyền.

### 9.4. Đưa policy vào enforcement

Hợp đồng có thể khai x-sensitive-data: Confidential (metadata do tổ chức định nghĩa), nhưng code/gateway/broker phải thực thi projection, auth và retention. Không dựa vào custom schema extension như security control duy nhất.

## 10. Purpose limitation và recipient scope

Một API có thể xác thực đúng client nhưng vẫn thu hoặc gửi quá mục đích.

### 10.1. Producer contract

Định nghĩa từng operation phục vụ workflow nào và fields nào là tối thiểu. Ví dụ GET /orders/{orderRef}/status không cần full address/paymentCredential.

### 10.2. Consumer contract

Đối tác vận chuyển có thể cần contact để giao hàng, nhưng BI consumer chỉ cần aggregate. Consumer không tự được đổi purpose sang quảng cáo hoặc training AI.

### 10.3. Data sharing review

Khi thêm partner/SaaS connector/webhook consumer, phải đánh giá receiver identity, country/region, fields, purpose, retention và downstream copies. “Đã dùng TLS” không giải quyết nghĩa vụ người nhận.

### 10.4. Không truyền raw identity chỉ để correlation

Dùng opaque eventRef/orderRef được kiểm soát nếu cần linking; cũng phải đánh giá linkability, access và retention. Không dùng phone làm correlation ID.

## 11. Authentication, authorization và tenancy

API data contract phải mô tả quyền hành động nhưng **không tự thay authorization implementation**.

### 11.1. Authentication

Verify caller/workload bằng phương thức thích hợp: session, OIDC/OAuth access token, mTLS hoặc workload identity. Token audience, issuer, expiration và scope phải được xác thực theo provider context.

### 11.2. Authorization

Xác định actor được READ/UPDATE/EXPORT/DELETE trên resource cụ thể theo tenant, case assignment, purpose, field visibility và policy current version.

### 11.3. Tenant và IDOR/BOLA

GET /orders/12345 không được trả đơn của tenant khác chỉ vì ID hợp lệ. Backend phải scope query bằng verified tenantRef và authorize record trước khi trả.

### 11.4. Field-level authorization/BOPLA

Một actor được phép đọc order status không tự có quyền đọc supportNote, rawPhone hay internalRiskScore. Field projection phải được enforcement ngay cả với GraphQL nested fields và bulk exports.

### 11.5. Mass assignment

Request JSON như {"status":"DELIVERED","ownerRole":"ADMIN"} phải không thể sửa thuộc tính ngoài allowlist, dù object mapper có thể bind chúng nếu code nhận generic entity. Test các trường phân quyền và lifecycle bị cấm.

### 11.6. Không lấy tenantRef trực tiếp từ payload rồi tin

Nếu API cần tenant context, tạo nó từ verified authentication/authorized routing. Path/body tenantRef chỉ là input cần so với authorized scope; không trở thành authority.

## 12. Kiểm soát overfetching, overposting và bulk access

### 12.1. Overfetching

API trả toàn entity thay vì trạng thái; client nhận thêm dữ liệu không cần. Biện pháp: DTO projection, explicit fields và data classification review.

### 12.2. Overposting

Client gửi các trường không được phép chỉnh sửa; backend bind vào entity. Biện pháp: input DTO riêng, strict validation, service authorization và explicit mutation logic.

### 12.3. Bulk export

Dù từng record được phép đọc, download hàng triệu records có rủi ro riêng. Contract cho bulk endpoints cần action EXPORT, scope/row limits, purpose, request approval, rate/budget, destination, audit và TTL.

### 12.4. Pagination

Define limit cap, cursors, stable sorting, filtering và tenant scope. Không cho client dùng pageSize vô hạn hoặc filter tùy ý để scan dữ liệu của người khác.

### 12.5. Filter và sort fields

Sort/filter trên field Restricted có thể tiết lộ giá trị qua thứ tự/kết quả, dù response không có field. Authorization phải áp cả predicates, joins và derived outputs, không chỉ JSON fields.

## 13. Error contract không được rò dữ liệu

Khi request sai, server thường có xu hướng trả stack trace, SQL, raw input hoặc provider exception.

### 13.1. Error schema tối thiểu

- code: mã lỗi ổn định (ví dụ ORDER_NOT_ACCESSIBLE).
- message: mô tả chung phù hợp với người gọi.
- correlationRef: opaque reference.
- retryable hoặc retryAfter nếu cần.
- fieldErrors với allowlisted field names, không lặp nguyên raw input.
- Không chứa token, secret, raw SQL, phone hay internal infrastructure paths.

### 13.2. Không giúp liệt kê hồ sơ trái quyền

Một API có thể dùng cùng response cho ID không tồn tại và ID không được phép khi cần chống enumeration. Phải cân bằng tính dùng được và threat model; không tự trả nội dung customer nếu không authorize.

### 13.3. Validation error

Một exception “email invalid: value X” có thể phản chiếu PII trong response/log. Trả code FIELD_FORMAT_INVALID và field name an toàn, không echo raw data.

### 13.4. Trace/correlation identifiers

CorrelationRef hữu ích nhưng không phải secret/authorization. Không encode phone, customerRef hoặc access token vào trace ID.

## 14. Input validation và output validation

### 14.1. Request validation

Kiểm tra type/required/format/length/range/enum/nesting/array size, business invariants, tenant context và content type. Validate ở boundary nhưng authorize trong service/domain.

### 14.2. Response validation

Quan trọng không kém: producer có thể vô tình trả field mới hoặc nhãn cao do entity serialization. Dùng response schema contract tests, golden fixtures và restricted-field detectors với synthetic canaries.

### 14.3. Unknown fields

Trong request chứa dữ liệu nhạy cảm, từ chối unknown fields giúp tránh shadow processing và phát hiện incompatibility. Trong response, consumer cần chọn rõ xử lý forward-compatible unknowns nhưng không được lưu/chia sẻ chúng tùy tiện.

### 14.4. Defense against size/depth abuse

JSON sâu, arrays lớn, uploads, recursive GraphQL hoặc compressed payload có thể gây resource exhaustion. Contract nên giới hạn request size, nesting, pagination và GraphQL complexity.

### 14.5. Runtime mismatch

Schema trong repo có thể khác binary đang chạy, API gateway hoặc broker mapping. Cần runtime contract checks và integration tests trong environment phù hợp.

## 15. Contract của output masked và raw phải tách bạch

### 15.1. Masking khác anonymization

MaskedPhone như "+84******123" vẫn có thể linkable hoặc suy ra cá nhân. Contract nêu representation và allowed viewer, không tuyên bố Public vì che vài ký tự.

### 15.2. Raw data access phải có action riêng

Nếu support cần raw phone trong một case ngoại lệ, có thể dùng endpoint và quyền RAW_CONTACT_READ riêng, purpose/time-bound và audit. Không trả raw mặc định rồi mask ở frontend.

### 15.3. Partner profiles

Một partner giao hàng có thể cần contact trong thời hạn thực hiện task, nhưng một partner analytics không cần. Producer xây approved projection theo recipient thay vì để mỗi consumer tự loại trường.

### 15.4. Tokenization

Tokenization có thể thay raw identifiers và key map được giữ trong vault có quyền; không xem token mặc định anonymous. API contract mô tả token scope, khả năng liên kết/expiry và rules of use.

## 16. Contract review: vai trò và trách nhiệm

| Vai trò | Câu hỏi phê duyệt | Trách nhiệm |
|---|---|---|
| API product owner | Operation và business semantics có đúng? | Purpose, SLA/version |
| Data owner | Fields nào cần chia sẻ? | Classification, permitted scope |
| Consumer owner | Cần fields nào để thực hiện tác vụ? | Data use, retries/copies |
| API developer | Runtime implementation đúng schema? | DTO/projection/validation |
| Security reviewer | AuthN/Z, BOLA/BOPLA, abuse/capability? | Threat modeling |
| Privacy/compliance khi áp dụng | Purpose, consent/obligations/retention? | Review theo bối cảnh |
| Data steward | Catalog/label/lineage có đúng? | Metadata/quality |
| SRE/operations | Limits, reliability, monitoring? | Runtime behavior |
| Event platform owner | Topic/registry/consumer scope? | Messaging controls |
| External sponsor | Partner identity, contract/expiry? | Recipient accountability |

### 16.1. Phê duyệt không thay kiểm thử

Một schema được data owner chấp thuận vẫn cần validation, negative authorization tests và producer/consumer contract tests. Một đoạn code chạy qua lint không chứng minh data minimization.

### 16.2. Khi mâu thuẫn

Consumer muốn thêm phone “cho tiện”, nhưng data owner chỉ duyệt masked form. Cần giải pháp thay thế hoặc review use-case có thẩm quyền; không tự thêm field vì consumer yêu cầu.

### 16.3. Có owner cho từng phiên bản

Khi service bị decommission, contract artifacts/consumers và retained message copies có vòng đời riêng. Không để API version cũ phát dữ liệu nhạy cảm vì không ai còn chịu trách nhiệm.

## 17. OpenAPI 3.1: contract cho API lấy trạng thái đơn

OpenAPI mô tả API HTTP bằng operations, parameters, responses, components và security requirements. Ví dụ sau **cố ý chỉ trả trạng thái**, không cho raw recipientPhone hay paymentCredential đi qua operation này. Cần validate trong tooling hỗ trợ OpenAPI 3.1 và kiểm tra runtime implementation.

~~~yaml
openapi: 3.1.0
info:
  title: Governed Order Status API
  version: 1.0.0
  description: Status lookup with explicit minimal field profile
servers:
  - url: https://api.example.invalid
paths:
  /v1/orders/{orderRef}/status:
    get:
      operationId: getOrderStatus
      summary: Read an authorized order status
      security:
        - bearerAuth: []
      parameters:
        - name: orderRef
          in: path
          required: true
          description: Opaque reference, not an authorization token
          schema:
            type: string
            pattern: '^[A-Za-z0-9_-]{8,80}$'
      responses:
        '200':
          description: Status projection; no personal contact fields
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderStatusView'
        '400':
          description: Invalid request
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProblemView'
        '401':
          description: Authentication required
        '403':
          description: Access denied
        '404':
          description: Not found or not visible under policy
        '429':
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderStatusView:
      type: object
      additionalProperties: false
      required:
        - orderRef
        - status
      properties:
        orderRef:
          type: string
          description: Controlled opaque reference
          maxLength: 80
          x-classification: INTERNAL
        status:
          type: string
          enum: [CREATED, IN_TRANSIT, DELIVERED, CANCELLED]
          x-classification: INTERNAL
        estimatedDeliveryAt:
          type:
            - string
            - 'null'
          format: date-time
          description: UTC-aware date-time when known
          x-classification: INTERNAL
    ProblemView:
      type: object
      additionalProperties: false
      required: [code, correlationRef]
      properties:
        code:
          type: string
          enum:
            - INVALID_REQUEST
            - ACCESS_DENIED
            - ORDER_NOT_ACCESSIBLE
            - RATE_LIMITED
        correlationRef:
          type: string
          maxLength: 128
        message:
          type: string
          maxLength: 200
~~~

### 17.1. Schema là giới hạn đầu ra, không là authorization

Security scheme nói cách xác thực; nó không tự xác định user được đọc orderRef thuộc tenant nào. Controller/service vẫn cần kiểm tra record ownership/case purpose.

### 17.2. Field classification extension

Các thuộc tính x-classification là **metadata tùy biến** của tổ chức, không phải khả năng enforcement chuẩn của OpenAPI. Cần policy engine, code projection và CI tests hiểu extension.

### 17.3. additionalProperties: false

Cơ chế này giúp contract test phát hiện response field thừa trong object. Tuy nhiên serializer/service vẫn có thể trả dữ liệu không đúng nếu runtime không validate output; kiểm thử phải gửi request thật.

### 17.4. JSON Schema trong OpenAPI 3.1

OpenAPI 3.1 sử dụng một dialect dựa trên JSON Schema 2020-12; kiểu null dùng trong mảng type như ví dụ. Với OpenAPI 3.0 hoặc generator cũ, cú pháp và hỗ trợ khác; không copy mù giữa phiên bản.

### 17.5. Ví dụ domain an toàn giả định

orderRef là reference có thể liên kết, nên dù nhãn Internal vẫn có thể cần ràng buộc theo tenant/record. Không dùng format UUID làm lý do bỏ authorization.

## 18. JSON Schema: validation của request có whitelist

Một endpoint PATCH cập nhật **ghi chú giao hàng không nhạy cảm** có thể chỉ cho phép một tập nhỏ fields, không cho client sửa ownerRef hoặc paymentStatus.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/order-status-update-v1",
  "title": "OrderStatusUpdateRequest",
  "type": "object",
  "additionalProperties": false,
  "minProperties": 1,
  "properties": {
    "estimatedDeliveryAt": {
      "type": ["string", "null"],
      "format": "date-time"
    },
    "deliveryNoteCategory": {
      "type": "string",
      "enum": ["CUSTOMER_UNAVAILABLE", "ADDRESS_CLARIFICATION", "OTHER"]
    }
  }
}
~~~

### 18.1. Schema không biểu thị toàn bộ business rules

Một status update có thể chỉ được phép sau event nhất định. JSON Schema không tự kiểm tra workflow transition, actor, tenant hay retention/hold; domain service phải enforce.

### 18.2. minProperties khác required

minProperties: 1 yêu cầu object có ít nhất một thuộc tính đã được chấp nhận. Nếu property có null, domain phải định nghĩa null là xóa giá trị, chưa biết hay đặt null.

### 18.3. Format validation tùy validator

Với JSON Schema 2020-12, hành vi của format có thể khác nhau giữa các validator/chế độ assertion. Test date-time string thực, limits và timezone thay vì giả định tool nào cũng reject mọi format sai.

### 18.4. Reject unknown properties ở mutation nhạy cảm

Một request chứa role:"ADMIN" hoặc tenantRef ngoài whitelist nên bị từ chối, không âm thầm bind vào entity. Bảo vệ này kết hợp với authorization trong service.

## 19. GraphQL data contract: field selection không bằng quyền đọc

GraphQL cho phép consumer yêu cầu fields cụ thể, nhưng nếu resolver có thể trả raw phone hoặc support notes, việc UI chỉ hỏi status **không** ngăn một client khác yêu cầu trường đó.

### 19.1. Schema minh họa

~~~graphql
type OrderStatus {
  orderRef: ID!
  status: DeliveryStatus!
  estimatedDeliveryAt: DateTime
}

enum DeliveryStatus {
  CREATED
  IN_TRANSIT
  DELIVERED
  CANCELLED
}

type Query {
  orderStatus(orderRef: ID!): OrderStatus
}
~~~

### 19.2. Field-level authorization

Mỗi resolver cần enforce authorized tenant/resource/field và context đã xác minh. Một field rawContact cần resolver/operation riêng với purpose và grants, không đặt sẵn cùng generic Order entity cho mọi người dùng.

### 19.3. Nested access và batching

Một GraphQL query có thể duyệt nhiều relations từ một object; dataloader/batching phải preserve tenant/authorization context ở mỗi fetched record. Tránh một global cache trả dữ liệu của tenant trước cho tenant sau.

### 19.4. Depth, complexity và introspection

Giới hạn query depth/complexity, pagination và sensitive introspection theo threat model. GraphQL introspection cho biết schema chứ không nên tự mở data; nhưng schema cũng có thể tiết lộ sensitive metadata.

### 19.5. Subscription security

Long-lived subscriptions cần kiểm tra membership/token expiry và tenant/permission changes theo thời gian, không chỉ tại handshake ban đầu. Event payload và client caches cũng có lifecycle riêng.

## 20. gRPC/Protocol Buffers contract: field numbers và presence

Protocol Buffers có schema strongly typed phù hợp RPC/messaging, nhưng compatibility đòi hiểu **field numbers, reserved IDs, unknown fields và default/presence**.

~~~proto
syntax = "proto3";
package delivery.contract.v1;

option java_package = "example.delivery.contract.v1";

message OrderStatusRequest {
  string order_ref = 1;
}

message OrderStatusView {
  string order_ref = 1;
  DeliveryStatus status = 2;
  optional string estimated_delivery_at = 3;
}

enum DeliveryStatus {
  DELIVERY_STATUS_UNSPECIFIED = 0;
  CREATED = 1;
  IN_TRANSIT = 2;
  DELIVERED = 3;
  CANCELLED = 4;
}

service OrderStatusService {
  rpc GetOrderStatus(OrderStatusRequest) returns (OrderStatusView);
}
~~~

### 20.1. Không dùng field number cũ cho nghĩa mới

Khi bỏ một field, cân nhắc reserved field number/name trong schema evolution để không vô tình tái sử dụng number với semantics khác. Việc đổi tên mà giữ number có các vấn đề khi convert JSON; review cả hai representation.

### 20.2. Unspecified enum value

Protobuf enum có zero value. Consumer phải có xử lý hợp lệ cho unspecified/future values và không nhầm mặc định với trạng thái kinh doanh như DELIVERED.

### 20.3. optional và presence

Proto3 optional mang presence cho scalar field khi được hỗ trợ; missing khác empty string. Với PATCH cần biểu diễn update semantics cẩn thận (field masks hoặc message riêng) và không để default value tự xóa dữ liệu.

### 20.4. gRPC metadata

Authentication tokens trong gRPC metadata không được log vào tracing. Call credentials, deadlines, tenant context và service authorization vẫn cần enforced, không được thay bằng schema typed.

### 20.5. Unknown fields và privacy

Một consumer mới/cũ có thể truyền hoặc lưu unknown fields tùy runtime/serialization path. Không để gateway proxy-forward field chưa phân loại sang recipient khác chỉ vì protobuf parser hỗ trợ unknown fields.

## 21. API contract cho message/event và AsyncAPI

Event contract thường bao gồm **envelope**, **business payload**, **schema version**, **authorization/recipient scope** và **delivery semantics**.

### 21.1. Event envelope đề xuất

- eventRef/uniqueness key.
- eventType và eventSchemaVersion.
- aggregateRef/subjectRef ở dạng opaque.
- tenantScopeRef và origin service.
- occurredAt (business event) và publishedAt.
- correlationRef/causationRef nếu cần.
- classification/purposeRef và policy version.
- payload theo allowlisted event schema.
- retentionTopicRef/expiry policy.

### 21.2. Ví dụ AsyncAPI 2.x-style

~~~yaml
asyncapi: 2.6.0
info:
  title: Delivery Status Events
  version: 1.0.0
channels:
  delivery.status.changed.v1:
    publish:
      operationId: publishDeliveryStatusChanged
      message:
        $ref: '#/components/messages/DeliveryStatusChanged'
components:
  messages:
    DeliveryStatusChanged:
      name: DeliveryStatusChanged
      contentType: application/json
      payload:
        type: object
        additionalProperties: false
        required:
          - eventRef
          - eventType
          - schemaVersion
          - orderRef
          - deliveryStatus
          - occurredAt
        properties:
          eventRef:
            type: string
            maxLength: 128
          eventType:
            type: string
            enum: [DELIVERY_STATUS_CHANGED]
          schemaVersion:
            type: string
            enum: [1]
          orderRef:
            type: string
            maxLength: 80
          deliveryStatus:
            type: string
            enum: [CREATED, IN_TRANSIT, DELIVERED, CANCELLED]
          occurredAt:
            type: string
            format: date-time
~~~

### 21.3. Giới hạn và version tooling

Ví dụ là phong cách AsyncAPI 2.6, trong đó operation publish/subscribe được nhìn từ perspective của ứng dụng mô tả. AsyncAPI 3.x có cấu trúc operations khác; dùng specification và tooling theo version thực. Schema ở đây minh họa nội dung, chưa cấu hình security, broker binding hoặc delivery policies hoàn chỉnh.

### 21.4. Không phát full entity

Một event chỉ cần thông báo trạng thái đổi thường không cần customerPhone/address/supportNote. Consumer thật sự cần contact cho purpose được duyệt có thể gọi authorized API hoặc nhận riêng một event profile có recipient controls.

### 21.5. Topic là ranh giới chia sẻ

Một topic có nhiều consumers, kể cả consumers tương lai. ACL broker và consumer registry phải quản lý access và retention của mỗi dataset/event class. Published event có thể được copy qua mirror, DLQ và data lake.

## 22. Message payload contract: envelope và privacy boundaries

Một envelope giúp diagnostics nhưng không tự làm payload safe.

### 22.1. JSON event mẫu

~~~json
{
  "eventRef": "evt-demo-9001",
  "eventType": "DELIVERY_STATUS_CHANGED",
  "schemaVersion": "1",
  "aggregateRef": "ORDER-OPAQUE-REF",
  "tenantScopeRef": "TENANT-SCOPE-APPROVED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "correlationRef": "CORRELATION-OPAQUE",
  "payload": {
    "deliveryStatus": "IN_TRANSIT",
    "routeCategory": "LOCAL"
  }
}
~~~

### 22.2. Envelope fields cũng cần bảo vệ

tenantScopeRef, aggregateRef và correlationRef có thể linkable. Đừng đặt raw phone trong event key hoặc log correlation; broker headers cũng cần phân loại và redaction.

### 22.3. Retention của event payload

Sự kiện có thể được lưu lâu hơn một request response, bao gồm replicas, compacted topics, streams và mirror. Contract phải tham chiếu retention schedule, purpose và xử lý event deletion/tombstones ở consumers.

### 22.4. Trace context và credentials

Correlation context phục vụ trace, không cấp authority. Không đặt bearer token, password hoặc raw PII vào messaging headers/baggage để consumer “tiện xử lý”.

## 23. Command vs event và lý do data minimization khác nhau

### 23.1. Command

Một command yêu cầu một bên thực hiện hành động (ví dụ AssignDeliveryTask). Nó cần đủ dữ liệu để người nhận được phép làm nhiệm vụ, nhưng phải có authorization tại receiver, idempotency, expiry và owner.

### 23.2. Event

Một event mô tả điều đã xảy ra (DeliveryStatusChanged). Nó không nên mang mọi thông tin của entity gốc; publisher có thể không biết toàn bộ subscribers tương lai.

### 23.3. Query/request

Consumer chủ động hỏi dữ liệu tại thời điểm cần, producer enforce current permissions; phù hợp khi chia sẻ raw contact có purpose/scope hẹp hơn broadcasting.

### 23.4. Tradeoff

Việc event chỉ có reference khiến consumer phải gọi API để lấy thông tin khi cần; có network cost và availability dependence nhưng giúp centralize current field permissions. Cần cân bằng integrity/availability, không ép mọi use case thành reference-only bất kể performance.

### 23.5. Nhạy cảm theo audience

Một event cho nội bộ analytics và một command tới partner vận chuyển có audience khác. Đừng dùng chung full entity schema rồi khai fields "không được đọc" trong tài liệu mà không tách topic/recipient.

## 24. Schema evolution và backward/forward compatibility

Một thay đổi có thể tương thích ở **wire format** nhưng không tương thích về **business semantics, privacy hoặc consumer assumptions**.

| Thay đổi | Rủi ro | Hướng xử lý |
|---|---|---|
| Thêm optional field | Consumer cũ ignore, nhưng có thể leak PII | Contract/privacy review + tests |
| Thêm required request field | Client cũ lỗi | Default/migration/version |
| Bỏ response field | Client phụ thuộc lỗi | Deprecation + migration |
| Đổi type | Decode/validation lỗi | New field/version |
| Đổi enum values | Consumer exhaustiveness lỗi | Unknown fallback/version tests |
| Đổi units/timezone | Silent business corruption | New name/semantic version |
| Đổi nullability | Client null handling sai | Clear semantics/migration |
| Tăng maxLength | Storage/validation/risk | Review storage and sanitization |
| Đổi field classification | Recipients/quyền thay | Impact analysis + policy |
| Thêm nested PII object | Mở rộng chia sẻ | Hard gate |
| Đổi event key/partition | Order/replay/correlation thay | Migration plan |
| Đổi retention | Old copies vẫn tồn tại | Lifecycle review |
| Thêm OAuth scope | Recipient access rộng | Explicit approval |

### 24.1. Compatibility là hai chiều

Backward-compatible producer output giúp consumer cũ đọc phiên bản mới; forward-compatible consumer có thể hiểu output mới trong giới hạn. Tùy tooling/semantics, hai khái niệm được dùng khác; luôn ghi producer/consumer version matrix và thực hiện tests thay vì tranh luận nhãn.

### 24.2. Data minimization là compatibility constraint

Thêm raw phone là wire-compatible nếu field optional, nhưng **không privacy-compatible** với consumer không được phép nhận phone. Không mặc định approve vì schema registry báo compatible.

### 24.3. Không biến unknown fields thành nơi chứa dữ liệu mới

Một consumer cũ có thể store nguyên JSON để phục vụ replay; khi producer thêm field nhạy cảm, dữ liệu mới sẽ lọt vào backups/logs của consumer. Cần data-profile enforcement, projection/field allowlist và compatibility review theo recipient.

### 24.4. Semantic versioning phải gắn hành vi

Chỉ đổi số 1.0 → 2.0 không đảm bảo migration. Define breaking changes, deprecation windows, feature flags, consumer readiness và rollback/forward strategy.

## 25. Expand–migrate–contract cho API schema changes

~~~mermaid
flowchart TD
    A["Change proposal + data classification"] --> B["Consumer impact and schema diff"]
    B --> C{"Compatible + privacy-approved?"}
    C -->|No| D["Versioned endpoint/event or redesign"]
    C -->|Yes| E["Expand: support old+new formats"]
    D --> E
    E --> F["Migrate consumers, contract tests"]
    F --> G["Measure old field/version usage"]
    G --> H{"All consumers ready?"}
    H -->|No| I["Continue support within approved window"]
    I --> G
    H -->|Yes| J["Contract: remove deprecated fields"]
    J --> K["Reconcile old copies, logs, DLQ, exports"]
~~~

### 25.1. Đổi tên field

Đôi khi producer phát song song old và new fields trong giai đoạn migrate. Nếu cả hai chứa PII, nó tạo duplicate exposure; time-box, audit recipients, không giữ đồng thời lâu hơn cần.

### 25.2. API major version

Có thể dùng URI/header/media type versioning. Contract cần quy tắc công khai về version, deprecation, supported clients và data handling, không tự coi /v2 là bảo đảm bảo mật.

### 25.3. Event schema version

Một topic v1 có messages giữ lịch sử; consumer replay sau deployment có thể gặp cả v1 và v2. Cần validation/adapters và xử lý payload fields đã bị cấm theo current policy.

### 25.4. Contract removal

Xóa field cũ khỏi schema nhưng gateway cache, retained events, file exports, BI/report hoặc logs vẫn có thể chứa dữ liệu. Contract retirement cần lifecycle/cleanup audit.

## 26. Compatibility matrix và consumer-driven contract tests

Một producer có thể có hàng chục consumers, mỗi consumer triển khai không cùng lúc.

### 26.1. Matrix tối thiểu

| Producer | Consumer | Expectation | Kết quả |
|---|---|---|---|
| API v1 | Web v1 | Status fields v1 | Test pass/fail |
| API v2 | Mobile v1 | Optional field behavior | Validate |
| API v2 | Partner v1 | No new PII fields | Privacy gate |
| Event v2 | Warehouse consumer v1 | Enum fallback | Validate |
| Event v2 | DLQ replay worker v1 | Historical schema handling | Validate |
| gRPC v2 | gRPC client v1 | Reserved/unknown behavior | Validate |

### 26.2. Consumer-driven contracts

Consumer tests ghi kỳ vọng thực tế về fields, errors, status codes và semantics. Không cho consumer yêu cầu dữ liệu nhạy cảm trái policy; need-to-know vẫn do data owner/governance quyết định.

### 26.3. Producer verification

Chạy contract tests trên build thực, không chỉ so YAML. Test auth scopes, field omission và negative responses từ backend/policy layer.

### 26.4. Contract drift

API gateway, feature flag, serializer hoặc dependency có thể khác spec. Giám sát runtime/probe trong môi trường synthetic để phát hiện field mới ngoài allowlist.

### 26.5. Version retirement

Có data về consumers đã migrate, lingering tokens, old-topic retention và deadline được phê duyệt. Không bỏ một endpoint chỉ vì không thấy requests trong logs thiếu coverage.

## 27. Data contract cho streaming/webhook

Webhook gửi sự kiện tới URL do recipient đăng ký; khác request/response nội bộ vì bên gửi phải quản lý recipient identity và delivery retries.

### 27.1. Authentication của webhook

Dùng mechanism như HMAC signature hoặc mTLS tùy thỏa thuận, kiểm tra timestamp/replay window và secret rotation. Không gửi raw secrets trong body/logs; signature xác thực sender/integrity theo thiết kế, không làm payload tự an toàn.

### 27.2. Event-level authorization

Không cho một subscriber nhận events của tenant khác qua topic/subscription filter yếu. Check recipient/tenant scope ở registration **và lúc publish** khi policy có thể thay đổi.

### 27.3. Payload minimization

Webhook chỉ cần eventRef, taskRef, status và timestamp có thể không cần full customer address. Nếu partner cần địa chỉ, dùng authorized scoped fetch hoặc event variant có nghĩa vụ rõ.

### 27.4. Retry và retention

Webhook delivery queue có payload copy, attempts và dead-letter state. Retention/TTL, access, encryption và xóa phải phù hợp. Retry sau contract/consent revocation cần current policy checks và exception handling.

### 27.5. At-least-once delivery

Webhook/event có thể đến trùng; consumer dedupe bằng eventRef/idempotency key và xử lý side effects đúng một cách có kiểm soát. Không tuyên bố exactly-once end-to-end chỉ vì broker cung cấp một feature.

## 28. Idempotency, ordering, replay và corrections

### 28.1. Idempotency key

Một POST có retry có thể tạo nhiều records hoặc gửi nhiều emails nếu không idempotent. Định nghĩa key scope theo verified tenant/actor/operation, TTL, request fingerprint và behavior conflict. Không dùng raw phone/password làm key.

### 28.2. Message ordering

Các events cùng aggregate có thể cần thứ tự. Contract ghi aggregateRef, sequence/version và replay semantics; khi consumer thấy version 7 sau version 9, không overwrite status mới bằng bản cũ.

### 28.3. Outbox pattern

Để tránh database transaction thành công nhưng publish event thất bại, có thể dùng transactional outbox và relay. Outbox table là bản sao payload, phải có access/retention/sanitization.

### 28.4. Dead letter queues

DLQ có thể giữ raw event lâu hơn topic gốc, được nhiều operator xem. Tối thiểu hóa DLQ payload/evidence, có TTL và repair workflow; không copy secrets vào exception record.

### 28.5. Deletion tombstones

Khi source xử lý deletion, downstream consumers cần áp current deletion/correction registry trước replay/rebuild. Event "DELETE_REQUESTED" không chứng minh mọi copies đã được xóa; ghi per-copy actual outcomes.

### 28.6. Backfill và batch reprocessing

Chạy lại historical events có thể đưa trường đã bỏ khỏi contract hoặc dữ liệu đã phải xóa quay về indexes. Backfill gate phải revalidate purpose/labels/retention/tenant và tombstones theo policy hiện hành.

## 29. Java/Spring Boot: DTO request/response theo contract

Một Spring Boot service nên có **API DTO riêng với persistence entity**, và tách quyền business trong service khỏi việc bind JSON.

### 29.1. DTO trạng thái đơn

~~~java
import java.time.OffsetDateTime;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record OrderStatusLookupRequest(
    @NotBlank
    @Pattern(regexp = "^[A-Za-z0-9_-]{8,80}$")
    String orderRef
) {}

public enum DeliveryStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

public record OrderStatusView(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 29.2. Không đưa raw entity vào response DTO

Không có field recipientPhone, shippingAddress, supportNote, paymentCredential hoặc userRole trong OrderStatusView. Thêm field mới vào ORM entity không tự làm response đổi.

### 29.3. Required, null và schema đồng bộ

Nếu estimatedDeliveryAt có thể null, OpenAPI contract phải nói rõ; Java OffsetDateTime nullable không tự được ghi trong generated schema đúng. Test producer JSON output và OpenAPI schema thực.

### 29.4. Input validation chưa đủ authorization

OrderRef hợp format không có nghĩa caller được đọc đơn. Tenant/record/purpose authorization phải diễn ra ở service, không tin query parameter hay PathVariable như credential.

## 30. Java/Spring Boot: controller và authorization theo tenant/record

Ví dụ dưới đây dùng interfaces minh họa; provider identity resolver phải dựa vào authentication đã được xác minh, không tin tenant từ body/path do client truyền tùy ý.

~~~java
import java.time.OffsetDateTime;
import jakarta.validation.constraints.Pattern;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

public record VerifiedCaller(
    String actorRef,
    String authorizedTenantRef,
    String purposeRef
) {}

public record OrderStatusRow(
    String orderRef,
    DeliveryStatus status,
    OffsetDateTime estimatedDeliveryAt
) {}

interface VerifiedCallerResolver {
    VerifiedCaller requireAuthenticatedCaller();
}

interface ScopedOrderStatusRepository {
    OrderStatusRow findWithinTenant(String tenantRef, String orderRef);
}

interface OrderAuthorization {
    void requireStatusRead(
        VerifiedCaller caller, String orderRef, String purposeRef
    );
}

@Validated
@RestController
@RequestMapping("/v1/orders")
public final class OrderStatusController {
    private final VerifiedCallerResolver identity;
    private final ScopedOrderStatusRepository repository;
    private final OrderAuthorization authorization;

    public OrderStatusController(
        VerifiedCallerResolver identity,
        ScopedOrderStatusRepository repository,
        OrderAuthorization authorization
    ) {
        this.identity = identity;
        this.repository = repository;
        this.authorization = authorization;
    }

    @GetMapping("/{orderRef}/status")
    public ResponseEntity<OrderStatusView> getStatus(
        @PathVariable
        @Pattern(regexp = "^[A-Za-z0-9_-]{8,80}$")
        String orderRef
    ) {
        VerifiedCaller caller =
            identity.requireAuthenticatedCaller();

        authorization.requireStatusRead(
            caller, orderRef, caller.purposeRef()
        );

        OrderStatusRow row = repository.findWithinTenant(
            caller.authorizedTenantRef(), orderRef
        );

        if (row == null) {
            return ResponseEntity.notFound().build();
        }

        OrderStatusView output = new OrderStatusView(
            row.orderRef(),
            row.status(),
            row.estimatedDeliveryAt()
        );
        return ResponseEntity.ok(output);
    }
}
~~~

### 30.1. Authorization nên gắn với resource và tenant

Ví dụ kiểm tra statusRead trước query nhưng production cần đảm bảo record ownership/authorized case, không cho check dựa mỗi orderRef ngoài tenant. Có thể đưa authorization vào domain query/service để tránh TOCTOU; ví dụ chỉ minh họa control boundaries.

### 30.2. Repository projection phải nhỏ

Không cần SELECT * toàn bảng đơn rồi hy vọng DTO không log entity. Query chỉ lấy fields cần theo tenant/ref và policy.

### 30.3. Không trả raw exception

Unauthorized/NotFound/error mapping cần một safe error contract (401/403/404 tùy threat model) mà không tiết lộ record existence trái quyền. API gateway, proxy và service logs cũng phải sanitize.

### 30.4. Scope field đầu ra không do user tự khai

Một endpoint rawContact khác phải có permission riêng và purpose; không chỉ thêm includeSensitive=true trên URL rồi trả raw.

### 30.5. Code còn thiếu thành phần production

Authentication config, Spring Security, DB implementation, transaction boundaries, rate limits, error mapping, tenant integrity và negative tests là phần phải xây. Đừng coi snippet là service production hoàn chỉnh.

## 31. Java/Spring Boot: input update DTO và chống mass assignment

### 31.1. DTO riêng cho operation được phép

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record DeliveryNoteUpdateRequest(
    @NotNull
    DeliveryNoteCategory category,
    @Size(max = 200)
    String safeComment
) {}

public enum DeliveryNoteCategory {
    CUSTOMER_UNAVAILABLE,
    ADDRESS_CLARIFICATION,
    OTHER
}
~~~

### 31.2. Không map thẳng vào persistence entity

Nếu client gửi tenantRef, ownerRole, paymentStatus hoặc rawPhone, chúng không thuộc DTO. Đối với payload có yêu cầu strict unknown-field rejection, cấu hình Jackson/ObjectMapper/JSON parsing theo endpoint hoặc DTO contract và test thực; behavior mặc định có thể khác theo version.

### 31.3. Free text là trường có rủi ro

safeComment dù giới hạn 200 ký tự vẫn có thể chứa số điện thoại, secret hoặc identity data. Nếu purpose không cần free text, nên bỏ hẳn field; nếu cần, có field classification/retention, display safeguards, DLP và review.

### 31.4. Mỗi action cần authorize

Một user được quyền đọc trạng thái không tự được UPDATE delivery note. Khi sửa, service phải kiểm tra actor, case assignment, lifecycle, tenant và allowed transition, không dựa hoàn toàn vào @Valid.

### 31.5. PATCH semantics

Nếu cho partial update, dùng cấu trúc phân biệt absent/null/value hoặc JSON Patch/field masks phù hợp. Không tự coi null/empty có cùng ý nghĩa.

## 32. Java/Spring Boot: tạo event payload tối thiểu

Khi business state đổi, event publisher chỉ nên phát fields được consumer duyệt. Tránh serialize nguyên OrderEntity thành JSON rồi gửi toàn topic.

~~~java
import java.time.Instant;

public record DeliveryStatusChangedEvent(
    String eventRef,
    String eventType,
    String schemaVersion,
    String orderRef,
    DeliveryStatus status,
    Instant occurredAt
) {}

public final class DeliveryEventFactory {
    public DeliveryStatusChangedEvent fromApprovedTransition(
        String trustedEventRef,
        String controlledOrderRef,
        DeliveryStatus status,
        Instant trustedOccurredAt
    ) {
        return new DeliveryStatusChangedEvent(
            trustedEventRef,
            "DELIVERY_STATUS_CHANGED",
            "1",
            controlledOrderRef,
            status,
            trustedOccurredAt
        );
    }
}
~~~

### 32.1. Tạo từ transition đã xác minh

Không để client tự gửi eventType và orderRef tùy ý rồi service publish như sự thật. Lấy dữ liệu từ business transition có authorization, integrity và source provenance.

### 32.2. Event key không nên chứa PII

OrderRef có thể là opaque nhưng vẫn linkable; topic/headers/partition key có retention và access. Không dùng phone/address làm Kafka key hoặc trace baggage.

### 32.3. Không có nghĩa mọi consumer cần orderRef

Nếu analytics chỉ cần aggregate counts, có thể phát event với scope nhỏ hơn hoặc tính aggregate tại nguồn; cân bằng consumer needs và privacy.

### 32.4. Outbox và actual delivery

Event factory chỉ tạo object. Persist/publish phải có transaction/outbox hoặc cơ chế reliability phù hợp; consumer idempotency, retry/DLQ, retention và authorization riêng.

## 33. SQL: projection theo tenant và purpose

Đây là truy vấn minh họa cho read model; các tên bảng/columns giả định. Verified tenantRef phải đến từ auth context của server.

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM order_status_read_model o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND o.visibility_state = 'ACTIVE';
~~~

### 33.1. Không dùng SELECT *

Một bảng có thể được thêm phone/risk score mà không đổi API. Query allowlist fields giúp giảm dữ liệu vào service memory/logs, không chỉ giảm JSON response.

### 33.2. Row authorization có thể cần thêm điều kiện

Một support agent có thể chỉ xem case được assign dù cùng tenant. Predicate/authorization logic phải áp role, caseRef/purpose và record ownership phù hợp, không xem tenant match là mọi quyền.

### 33.3. Cần chống query injection

Dùng bind parameters/query builder được kiểm chứng, không concatenate user input vào SQL. SQL safe không thay tenant authorization.

### 33.4. Retention/deletion state

Một row không còn được phép phục vụ sau deletion hoặc case closure phải được chặn theo policy actual state; visibility_state là ví dụ, không thay tombstone/hold evaluation thật.

## 34. SQL: transactional outbox và schema metadata

Một outbox giữ payload chờ publish, nên bản thân nó là **bản sao dữ liệu** cần hạn quyền và lifecycle.

~~~sql
CREATE TABLE delivery_event_outbox (
    event_ref           VARCHAR(160) PRIMARY KEY,
    tenant_ref          VARCHAR(160) NOT NULL,
    aggregate_ref       VARCHAR(160) NOT NULL,
    event_type          VARCHAR(120) NOT NULL,
    schema_version      VARCHAR(40) NOT NULL,
    payload             JSONB NOT NULL,
    purpose_ref         VARCHAR(160) NOT NULL,
    classification_ref  VARCHAR(120) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL,
    publish_state       VARCHAR(80) NOT NULL,
    published_at        TIMESTAMPTZ,
    retention_rule_ref  VARCHAR(160) NOT NULL
);

CREATE TABLE consumed_event_dedup (
    consumer_ref        VARCHAR(160) NOT NULL,
    tenant_ref          VARCHAR(160) NOT NULL,
    event_ref           VARCHAR(160) NOT NULL,
    completed_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_ref, tenant_ref, event_ref)
);
~~~

### 34.1. Outbox là phần của data map

Payload có thể nằm trong backup, WAL, query logs, replicas và DLQ. Giảm fields tại producer, đặt retention và không để publisher debug log payload toàn bộ.

### 34.2. Dedupe không bảo đảm global exactly-once

Consumer cần atomicity/idempotency cho business side effects. Một dedup table giúp trong scope của nó nhưng không tự kiểm soát email hoặc provider API đã gọi ngoài transaction.

### 34.3. Retention rule là tham chiếu

Không bịa TTL chỉ vì bảng outbox có createdAt. Lịch retention, hold và deletion workflow đến từ approved record family/purpose. Giảm backlog và reconcile những bản quá hạn.

### 34.4. Kiểm tra JSONB payload thực

Một JSONB schema lỏng có thể chứa field mới do code bug. Validate event payload trước transaction và kiểm tra field profiles; không dùng chỉ schema_version string làm bằng chứng.

## 35. YAML: policy-as-code cho API data contract

Ví dụ **policy mô hình hóa**, không phải cú pháp được Spring/AsyncAPI tự đọc. Các registry/controls cần được kết nối với runtime.

~~~yaml
policy_id: API-DATA-CONTRACT-DEMO
version: 3
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
topic: API data contract

governance:
  producer_owner_role: order_api_owner
  data_owner_role: order_data_owner
  consumer_owner_role: approved_consumer_sponsor
  security_review_role: application_security
  privacy_review: when_applicable
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  classification_registry_ref: TRUSTED_DATA_CATALOG
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

interfaces:
  - interface_ref: order_status_v1
    kind: REST_RESPONSE
    approved_purpose: order_status_lookup
    required_authorization:
      - verified_tenant_scope
      - record_access_check
      - order_status_read_action
    allowed_fields:
      - orderRef
      - status
      - estimatedDeliveryAt
    forbidden_fields:
      - recipientPhone
      - fullShippingAddress
      - paymentCredential
      - supportNoteRaw
      - internalRiskScore
    response_unknown_fields: REJECT_CONTRACT_TEST
    request_unknown_fields: REJECT
    output_profile_ref: ORDER_STATUS_MINIMAL

  - interface_ref: delivery_status_event_v1
    kind: ASYNC_EVENT
    topic_ref: APPROVED_DELIVERY_STATUS_TOPIC
    approved_purpose: delivery_status_notifications
    allowed_payload_fields:
      - eventRef
      - eventType
      - schemaVersion
      - orderRef
      - deliveryStatus
      - occurredAt
    forbidden_payload_fields:
      - recipientPhone
      - paymentCredential
      - unreviewedFreeText
    schema_registry_compatibility: REVIEW_WIRE_AND_PRIVACY
    consumer_access: APPROVED_REGISTERED_CONSUMERS
    replay_requires_current_policy: true

controls:
  output_projection_allowlist: true
  input_validation_and_limits: true
  tenant_and_record_authorization: true
  field_level_action_separation: true
  bulk_export_requires_independent_permission: true
  do_not_log_raw_authentication_or_business_payload: true
  deny_unreviewed_field_classification: true
  require_current_policy_before_external_egress: true
  sanitize_errors_and_trace_attributes: true

change_management:
  schema_diff_required: true
  semantic_and_unit_review: true
  new_sensitive_field_requires_data_owner_approval: true
  new_consumer_requires_recipient_review: true
  separate_old_new_version_migration: true
  do_not_assume_optional_field_is_privacy_compatible: true
  consumer_contract_tests: required
  negative_authorization_tests: required

lifecycle:
  requests_and_responses: ephemeral_except_approved_logs
  delivery_topic_retention_rule_ref: APPROVED_EVENT_RETENTION
  outbox_retention_rule_ref: APPROVED_OUTBOX_RETENTION
  dlq_retention_rule_ref: APPROVED_DLQ_RETENTION
  cache_retention_rule_ref: APPROVED_CACHE_RETENTION
  exports_and_backups: register_managed_copies
  downstream_deletion_propagation: required_when_applicable
  active_hold_check_before_disposition: true

evidence:
  schema_version_and_deployment_ref: required
  producer_consumer_test_results: required
  actual_runtime_payload_categorization: required
  invalid_payloads_log_raw_data: false
  evidence_retention_ref: APPROVED_CONTRACT_EVIDENCE_SCHEDULE

review_triggers:
  - field_added_or_removed
  - classification_or_purpose_changed
  - schema_or_business_semantics_changed
  - new_consumer_or_external_recipient
  - oauth_scope_or_broker_acl_changed
  - retention_or_deletion_policy_changed
  - incident_or_unexpected_payload_field
  - model_training_or_rag_integration_changed
~~~

### 35.1. Policy-as-code không tự enforce

Một YAML có allowed_fields không ngăn serializer mới trả raw contact nếu code không gọi policy/DTO. Cần CI diff, runtime authorization, API gateway controls và negative tests.

### 35.2. Không mặc định độ dài retention

RetentionRuleRef trỏ tới schedule thực; một event có classification cao không tự cho biết phải giữ bao lâu. Hợp đồng phải ghi đúng data family/purpose và hold exceptions.

### 35.3. Scope của API vs quyền consumer

Ngay cả khi một consumer được phép đọc event schema, broker ACL và subscription scope vẫn phải hạn tenant/data category và downstream sharing.

## 36. CI/CD contract gates và pipeline triển khai

~~~mermaid
flowchart TD
    A["API/event schema change proposal"] --> B["Schema diff and semantic classification"]
    B --> C["Data owner + purpose/recipient review"]
    C --> D["Static OpenAPI/JSON Schema validation"]
    D --> E["Producer/consumer compatibility tests"]
    E --> F["AuthN/AuthZ + field/tenant negative tests"]
    F --> G["Synthetic PII/secret leak checks"]
    G --> H["Logs/cache/DLQ/backup impact review"]
    H --> I{"All required gates pass?"}
    I -->|No| J["Block or authorized exception"]
    I -->|Yes| K["Staged rollout / version migration"]
    K --> L["Runtime contract drift monitoring"]
    L --> M["Deprecation / retained-copy cleanup"]
~~~

### 36.1. Gate về wire format

Validate parser/schema/generator và các consumer known versions. Nhưng một field mới có thể tương thích wire mà trái purpose; cần riêng privacy/recipient review.

### 36.2. Gate về authorization

Thử caller hợp lệ/không hợp lệ, tenant khác, role có view nhưng không export, user không được xem field raw; không chỉ test HTTP 200 happy path.

### 36.3. Gate về dữ liệu trong logs/errors

Dùng synthetic sensitive canaries để xác nhận producer, gateway, APM và error handlers không log payload cấm. Không đưa production PII/secret vào CI fixtures.

### 36.4. Runtime contract drift

Một deployment thay ObjectMapper, GraphQL resolver hoặc auto-instrumentation có thể thêm field ra output. Monitoring/schema validation và synthetic probes nên phát hiện chứ không chỉ dựa vào spec PR.

### 36.5. Exception phải có phạm vi

Nếu cần rollout bất tương thích, ghi owner, approval, affected consumers, deprecation plan và time-limited mitigation. Không disable mọi security checks cho “tương thích”.

## 37. Contract test strategy: producer, consumer và policy

### 37.1. Producer schema tests

- Fields trả ra đúng allowlist, type, required/null.
- Không có recipientPhone/paymentCredential/unreviewedNote.
- Date-time format đúng; max lengths/bounds hợp lệ.
- HTTP errors theo stable code/message contract.
- Không serialize ORM internals khi entity thêm field.

### 37.2. Consumer contract tests

- Known versions decode đúng.
- Enum mới/unknown có fallback được thiết kế.
- Missing optional field không gây lỗi hoặc silent misinterpretation.
- Consumer không dựa vào field trái purpose.
- Runtime object caching/logging theo approved profile.

### 37.3. Authorization tests

- Tenant A không đọc record tenant B.
- Support masked-view đúng nhưng raw export denied.
- Read permission không cho update/delete.
- Expired token/unapproved app bị deny.
- Bulk pagination không vượt allowed scope.
- GraphQL nested resolvers áp cùng record permission.

### 37.4. Messaging tests

- Unauthorized consumer không subscribe topic nhạy cảm.
- Event payload không chứa fields forbidden.
- Dedupe và out-of-order không gây duplicate business effect.
- DLQ/retry không log raw content.
- Replay sau deletion/label change áp current obligations.
- Old event versions còn decode/trả error an toàn.

### 37.5. Data lifecycle tests

- Cache và export có TTL theo schedule.
- Deletion/correction propagate tới consumers/materializations.
- Partner webhook copies được theo dõi.
- Backup restore không hồi sinh record đã xử lý xóa.
- Hold scope không bị phá và không mở read quyền ngoài policy.

## 38. Java: kiểm thử schema/field allowlist ở response

Ví dụ dùng Jackson để xác nhận **response DTO không thêm thuộc tính**. Đây là unit-level guard, không thay end-to-end authorization/data-plane tests.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.OffsetDateTime;
import java.util.Set;

public final class OrderResponseContractCheck {
    private final ObjectMapper mapper;

    public OrderResponseContractCheck(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void requireOnlyApprovedFields(OrderStatusView view)
        throws Exception {

        JsonNode json = mapper.valueToTree(view);
        Set<String> approved = Set.of(
            "orderRef", "status", "estimatedDeliveryAt"
        );

        var fieldNames = json.fieldNames();
        while (fieldNames.hasNext()) {
            String name = fieldNames.next();
            if (!approved.contains(name)) {
                throw new AssertionError(
                    "UNAPPROVED_RESPONSE_FIELD: " + name
                );
            }
        }

        if (!json.hasNonNull("orderRef") ||
            !json.hasNonNull("status")) {
            throw new AssertionError("REQUIRED_FIELD_MISSING");
        }
    }
}
~~~

### 38.1. Không chỉ test một DTO instance

Test status values, null estimatedDeliveryAt, serializer settings, views, subclassing, error responses, different controllers và all endpoints. Các serialization modules/versions có thể thay output JSON.

### 38.2. Không dùng response test thay auth test

Một response chỉ có ba fields vẫn có thể lộ status của tenant khác. Contract phải bao gồm record/tenant authorization và những trường không được phép.

### 38.3. Chú ý output error

Exception handler có thể trả nguyên raw request body hoặc validation errors, làm hỏng hợp đồng dù happy-path DTO an toàn.

## 39. Cache, gateway, CDN và secondary data paths

Một API response tối thiểu vẫn có thể tồn tại ở nhiều nơi ngoài DB.

### 39.1. HTTP cache headers và private data

Sử dụng cache-control hợp lý theo data sensitivity và token/user context. Với response cá nhân, shared CDN caches sai key/headers có thể trả nội dung user A cho user B. Không mặc định Cache-Control public cho dữ liệu cá nhân.

### 39.2. Gateway request/response logging

API gateway/service mesh có thể record bodies để debug dù application không log. Review log policy, request sampling, WAF events, traces, retention và third-party recipients.

### 39.3. Response compression và snapshots

Compression không làm data anonymous; network proxies, error-reporting agents và browser caches có thể giữ raw payload. Giảm fields ngay tại producer.

### 39.4. Browser/local clients

Mobile app hoặc browser có thể persist API response trong offline store. Contract/consumer obligations cần xác định caching, storage protection, expiry và data subject deletion behavior.

### 39.5. CDN invalidation khác deletion of all copies

Invalidate một key có thể dừng serving từ cache quản lý, nhưng không chứng minh edge logs/backups hoặc downloaded files đã mất. Ghi actual outcomes và limitations.

## 40. APIs dùng trong AI/RAG và data analytics

### 40.1. Tool/function schema

Một AI tool API có JSON Schema mô tả parameters. Tool schema nên chỉ cho phép actions/fields cần thiết; không trao quyền đọc database rộng cho agent chỉ cần order status.

### 40.2. Prompt/context minimization

Nếu RAG retrieval đã lấy raw phone/notes rồi nhét vào prompt, model output có thể không hiển thị raw nhưng dữ liệu đã được đưa tới model provider. Áp ACL/field allowlist trước retrieval và context construction.

### 40.3. Contract cho model inference outputs

Define output schema, field labels, confidence/unknown semantics và data source lineage khi cần; không chấp nhận model-generated identity field như dữ liệu authoritative không xác minh.

### 40.4. Vendor API recipient

Nếu inference/data enrichment đưa payload tới external provider, cần purpose, contract, region, allowed fields, retention/deletion và telemetry policies; HTTPS/token không tự cho phép chia sẻ.

### 40.5. Training/evaluation exports

Một API đọc features để train model không tự có quyền chuyển raw support notes sang provider. Tách training data contracts, dataset versions và model impact/deletion review.

### 40.6. API response injection

Data được truy xuất hoặc tool output có thể chứa nội dung không đáng tin. Không coi JSON fields hay RAG text là lệnh cấp quyền. Authorization và allowed actions ở tool controller/service, không trong câu văn do data source đưa vào.

## 41. Retention, deletion và access khi dữ liệu đã ra khỏi API

Một contract có thể giới hạn field ở thời điểm phát nhưng cần hiểu **data lifecycle sau khi consumer nhận**. Đối với module bảo vệ dữ liệu, API và event không kết thúc trách nhiệm ở HTTP 200 hay broker ACK.

### 41.1. Những bản sao dễ bị quên

| Nơi tồn tại | Ví dụ | Cần làm rõ |
|---|---|---|
| Application memory | Request/response objects | Lifetime, logging, dumps |
| API gateway/WAF | Request/response samples | Field sanitization/retention |
| Client/browser cache | Cached JSON/local storage | Per-user scope, deletion |
| Mobile offline store | Downloaded order list | Encryption/TTL, offboarding |
| Broker topic | Retained events/replicas | ACL, retention, delete semantics |
| Outbox/inbox | Pending payloads | Cleanup and recovery |
| Retry queue/DLQ | Failed event payload | Redaction, TTL, permissions |
| Data warehouse | Ingested event projections | Purpose, schema, deletion |
| Analytics exports | CSV/BI extracts | Recipient, TTL, copy inventory |
| Logs/traces | Error dumps, APM spans | Raw PII/secret controls |
| Backups/snapshots | Historic dataset version | Rotation/restore gate |
| Vendor/partner | Webhook/API receiver | Obligations, evidence |
| AI/RAG | Prompts, vector indexes | ACL, source lineage, reindex |

### 41.2. Response retention

Một HTTP response có thể được client lưu lâu hơn server dự kiến. Contract và consumer guidance cần mô tả caching/retention, nhưng đừng khẳng định mọi unmanaged client chắc chắn tuân thủ. Với high-risk fields, kiểm soát purpose/recipient ngay từ lúc gửi.

### 41.3. Event retention khác business retention

Broker retention là cơ chế vận hành, không tự là lịch giữ dữ liệu được duyệt. Data warehouse/consumer có thể giữ dữ liệu lâu hơn topic; contract cần data map và lineage tới downstream copies.

### 41.4. Deletion event cần phân biệt ý định và kết quả

DELETE_REQUESTED, DELETE_AUTHORIZED, DELETE_EXECUTED và VERIFIED có nghĩa khác nhau. Một event có thể kích hoạt deletion nhưng không chứng minh mọi sink đã xóa; ghi per-consumer results, holds, unknown và retry backlog.

### 41.5. Immutable backups và tombstones

Một hệ thống có thể giữ immutable backup theo approved rotation; khi restore phải áp current deletion/correction registry và IAM trước serving. Không tuyên bố physical erasure nếu backup hoặc provider copies vẫn còn.

### 41.6. Legal hold và purpose

Hold có thể ngăn disposition trong scope nhưng không mở quyền read/export. Khi hold release, xác định expiration theo schedule và các obligations hiện hành, không giữ data vĩnh viễn chỉ vì từng có hold.

## 42. Security threat model cho API data contract

Một hợp đồng dữ liệu sai có thể gây **thu thập thừa, lộ dữ liệu, sửa trái quyền, replay sai hoặc xóa bản cần giữ**.

### 42.1. Threats theo ranh giới

- **Broken Object Level Authorization (BOLA):** đổi orderRef để đọc đơn tenant khác.
- **Broken Object Property Level Authorization (BOPLA):** API xuất raw contact/riskscore trái quyền.
- **Mass assignment:** client chỉnh role, owner, status/retention bằng field ngoài profile.
- **Excessive data exposure:** producer serialize entity có nhiều field không cần.
- **Unrestricted bulk export:** consumer đọc lượng lớn records vượt mục đích.
- **Schema drift:** field mới được tự động xuất hiện và bị consumer khác lưu.
- **Webhook forged/replayed:** attacker gửi events giả hoặc lại một event cũ.
- **Event consumer impersonation:** subscriber ngoài scope đọc topic restricted.
- **Cross-tenant routing:** broker key/filter/warehouse join sai.
- **Sensitive metadata leakage:** IDs, schema registry, topic names, logs chứa PII.
- **DoS via payload/query:** nested JSON, GraphQL recursion, giant arrays.
- **Stale data resurrection:** replay/outbox/backup đưa record deleted quay lại.
- **Downstream purpose drift:** consumer dùng dữ liệu đúng schema cho quảng cáo/AI ngoài quyền.
- **AI prompt/tool injection:** external text điều hướng tool vượt quyền.

### 42.2. Defense in depth

Áp authentication, resource/tenant/field authorization, bounded validation, field projection, broker topic ACL, OAuth scopes, replay/idempotency controls, output schema tests, policy labels, retention/deletion và audit. Một mechanism riêng lẻ không đủ.

### 42.3. Không dùng client-provided classification

Client gửi "classification":"PUBLIC" không làm raw support note thành Public. Classification/purpose phải được resolve từ trusted catalog/policy owner, áp khi ingest/egress.

### 42.4. Integrity và Availability

Một API paymentStatus có thể không chứa nhiều PII nhưng nếu cho phép bất kỳ client sửa trạng thái thì tác động Integrity cao. Một DELETE backup action có thể gây mất Availability nghiêm trọng; data protection không chỉ confidentiality.

### 42.5. Privacy risk khác security-only

Một API có xác thực và mã hóa nhưng trả contact cho consumer sai purpose vẫn có thể vi phạm data minimization/sharing obligations. Đánh giá người nhận và nhu cầu business riêng.

## 43. Runbook khi thay đổi API/event contract

### 43.1. Trước thiết kế

1. Ghi change request, operation/topic/consumer owner.
2. Xác định fields mới/bỏ/đổi semantics và nguồn dữ liệu.
3. Phân loại field, C/I/A, purpose và expected recipients.
4. Kiểm tra source-to-output lineage, copies và consumer matrix.
5. Đánh giá effective access, tenant/record/field scope và export rights.
6. Xác định retention/deletion/hold tác động đến old/new versions.
7. Chọn compatible change hoặc new version/migration.
8. Đặt deprecation/rollback plan.

### 43.2. Trước merge

1. Validate OpenAPI/JSON Schema/AsyncAPI/proto artifacts.
2. Diff fields/types/required/null/default/enum/units.
3. Review sensitive additions dù wire compatible.
4. Chạy producer and consumer contract tests.
5. Chạy negative authorization/tenant tests.
6. Kiểm tra output JSON, logs/error bodies và traces với synthetic canaries.
7. Kiểm tra schema registry consumer compatibility theo đúng version tool.
8. Yêu cầu approved owner/security/privacy review khi cần.

### 43.3. Khi deploy

1. Deploy expand/migration plan có thể rollback.
2. Quan sát runtime schemas và actual field profiles.
3. Chạy canary clients/consumers trong scope hợp lệ.
4. Theo dõi 4xx/5xx, DLQ, consumer lag, parser errors và outbox backlog.
5. Kiểm tra không có unauthorized fields hoặc cross-tenant exposure.
6. Ghi contractVersion/deploymentRef/actual evidence.

### 43.4. Sau deprecation

1. Xác minh consumers chuyển phiên bản và signed-off.
2. Xóa old endpoints/topic/event fields theo approved plan.
3. Reconcile caches, brokers, DLQ, exports, logs, object versions và copies.
4. Recheck data retention/holds trước disposition.
5. Cập nhật catalog/lineage/access profiles.
6. Báo kết quả và những copies không kiểm chứng được.

### 43.5. Rollback không làm mất nghĩa vụ

Một version rollback có thể phát lại raw fields từng bị cấm. Trước khi bật lại, kiểm tra **current classification và policy**, không tự coi old code từng chạy thì luôn được phép chạy.

## 44. Monitoring và quality metrics của API data contract

| Metric/control | Ý nghĩa | Chú ý |
|---|---|---|
| % critical APIs có contract version/owner | Governance coverage | Không đồng nghĩa enforcement |
| % fields có classification/purpose | Data metadata quality | Unknown phải nêu |
| Response fields ngoài allowlist | Potential overexposure | Ưu tiên high-risk |
| Sensitive synthetic canary detections | Leakage regression | Không dùng production secret |
| AuthN/Z negative test pass | Access control coverage | Phải theo operation/tenant |
| Cross-tenant access incidents | Isolation | Review rủi ro cao |
| Consumer compatibility failures | Breaking change | Phân biệt wire/semantic |
| Producer schema drift | Spec/runtime mismatch | Theo deployment |
| Unknown/unregistered consumers | Recipient risk | Broker/SaaS coverage |
| DLQ/replay stale messages | Lifecycle/consistency | Không log raw payload |
| Duplicate/late event rate | Reliability | Dedupe business effect |
| Expired outbox/DLQ copies | Retention backlog | Hold exceptions |
| Retention/deletion propagation lag | Lifecycle timeliness | Per consumer/copy |
| Raw credentials in errors/logs | High-risk violation | Chặn từ nguồn |
| Oversized requests/queries | DoS/cost | Bounded parsing |
| Enum unknown/fallback occurrence | Evolution signal | Không silently map success |
| API version consumption | Migration readiness | Logs coverage |
| External export count/volume | Data sharing | Không public raw labels |
| Contract exception expiries | Governance | Owner/approval |
| Unobserved providers/links | Unknown coverage | Không ẩn |

### 44.1. Dashboard dùng chính contract

Một metric có label customerEmail/rawPhone có thể làm rò dữ liệu và high cardinality. Chỉ dùng service/operation/status/route template, approved aggregates và bounded categories.

### 44.2. 0 vi phạm chưa chắc an toàn

Nếu contract tester bị tắt, chưa scan đủ endpoints hoặc runtime logs thiếu coverage, có thể không thấy lỗi. Báo eligible scope, executed tests, scanner health và unknown.

### 44.3. SLI vs sample traces

Nếu monitoring API chỉ dùng trace samples được ưu tiên lỗi, số lỗi/tổng traces có thể bị bias. Đo full request counters/verified telemetry và nêu sampling assumptions.

## 45. Case study: hệ thống giao hàng và hợp đồng API tối thiểu

### 45.1. Bối cảnh

Một doanh nghiệp giả lập có Order Service (Spring Boot), Delivery Service, Partner Gateway, warehouse, CRM, event broker, mobile app, support portal và một AI support bot.

Dữ liệu nguồn:

~~~text
orders:
  orderRef             INTERNAL/LINKABLE
  tenantRef            INTERNAL/SCOPE
  status               INTERNAL
  estimatedDeliveryAt  INTERNAL
  customerRef          CONFIDENTIAL/LINKABLE
  recipientPhone       CONFIDENTIAL
  shippingAddress      CONFIDENTIAL
  paymentCredential    RESTRICTED
  supportNote          UNKNOWN_UNSTRUCTURED
~~~

Các nhãn minh họa, không thay policy thật.

### 45.2. Thiết kế ban đầu sai

- GET /orders/{orderRef} trả OrderEntity gồm mọi fields.
- Frontend tự ẩn phone/address cho người dùng không có quyền.
- Partner webhook phát full entity trong event DELIVERED.
- GraphQL resolver đọc order bằng ID không scope tenant.
- API gateway log full request/response body.
- Outbox/DLQ giữ events nhiều tháng không có schedule.
- Data warehouse consumer đăng ký event và dùng raw phone cho analytics.
- Khi khách yêu cầu xóa, team xóa DB row nhưng replay event cũ khiến cache hiện dữ liệu.

### 45.3. Risk analysis

| Điểm sai | Hậu quả | Contract/control sửa |
|---|---|---|
| Entity serialization | Overfetch PII/secret | Output DTO allowlist |
| UI-only masking | Raw đến client | Backend projection+auth |
| Full entity webhook | Chia sẻ ngoài purpose | Minimal event / scoped API |
| Missing tenant scope | BOLA | Verified tenant/record auth |
| Gateway raw logs | Secondary PII copies | Sanitization/no raw capture |
| DLQ retention thiếu | Over-retention | Managed lifecycle |
| Consumer purpose drift | Data misuse | Approved recipient/field profile |
| Replay sau deletion | Stale resurrection | Tombstones/restore gate |

### 45.4. Thiết kế hợp đồng mới

1. **OrderStatusView**: chỉ orderRef, status, estimatedDeliveryAt.
2. **SupportOrderView**: chỉ scope case assigned, phone masked trừ permission đặc biệt.
3. **PartnerDeliveryTask**: fields chính xác để giao hàng, recipient/time window cụ thể và audit.
4. **DeliveryStatusChanged**: eventRef, opaque orderRef, status, occurredAt; không raw phone.
5. **OrderExport**: action/approval riêng với scope/TTL, không mượn GET permission.
6. **RAG Support Tool**: chỉ truy vấn approved documents/fields và kiểm tra current ACL trước context.
7. **Data deletion**: source change → downstream candidate list → per-consumer verification, active hold/backup policy.
8. **API contract pipeline**: spec diff, producer/consumer tests, negative tenant/field tests và data-leak canaries.

### 45.5. Sơ đồ luồng cải tiến

~~~mermaid
flowchart LR
    A["Order DB / controlled sources"] --> B["Order Service auth + projection"]
    B --> C["Status REST response"]
    B --> D["Minimal outbox event"]
    D --> E["Broker topic with scoped ACL"]
    E --> F["Approved consumers"]
    B --> G["Partner task profile + recipient policy"]
    G --> H["Partner Gateway"]
    I["Current label/purpose/retention registry"] --> B
    I --> E
    J["Deletion/correction tombstones"] --> F
    K["Contract tests + synthetic data"] --> B
    K --> D
~~~

### 45.6. Chỉ số thành công

Không còn forbidden fields trong API/event outputs được test; negative tenant tests pass; role READ không cho raw EXPORT; event consumers decode đúng version; DLQ/backups có retention; deletion propagation có actual evidence; external recipient copies pending được báo rõ.

### 45.7. Điều không được kết luận

“Response schema không chứa raw phone” không tự chứng minh database logs/gateway/vendor không còn phone. “Đã xóa record trong source” không tự chứng minh model training weights hay bản đối tác không còn ảnh hưởng. Scope được xác minh phải được ghi cụ thể.

## 46. Ma trận kiểm thử API data contract

| Test case | Kết quả mong đợi |
|---|---|
| GET status đúng tenant/record | 200, minimal fields |
| GET status sai tenant | Denied/not visible |
| API trả ORM entity có phone mới | Contract regression fail |
| Frontend không render raw phone nhưng JSON có | Fail data exposure |
| Support READ masked phone | Đúng field/profile |
| Support gọi raw contact không quyền | Denied/audited |
| READ hợp lệ nhưng EXPORT raw | Export denied |
| POST body có ownerRole ADMIN | Unknown/unauthorized field rejected |
| PATCH absent field | No unintended change |
| PATCH null | Theo explicit semantics |
| PATCH empty string | Validate business rule |
| JSON duplicate keys | Parser policy nhất quán |
| Required field missing | 400 safe error |
| Optional absent | Đúng contract |
| Date-time không timezone | Reject hoặc normalize theo spec |
| Unit seconds bị đổi thành milliseconds | Semantic compatibility fail |
| Amount float rounding | Financial data contract review |
| New enum không được client biết | Fallback/version test |
| Unknown response field Restricted | Privacy gate fail |
| GraphQL nested resolver sai tenant | Denied |
| GraphQL query quá sâu/large | Complexity limit |
| gRPC field number reused | Compatibility review fail |
| gRPC unknown field forwarding sang vendor | Policy gate fail |
| Event thiếu schemaVersion | Contract fail |
| Event có raw paymentCredential | Publish rejected |
| Broker subscriber ngoài scope | Access denied |
| Event key là phone | Privacy fail |
| Webhook signature/timestamp invalid | Reject/replay defense |
| Webhook retry trùng eventRef | No duplicate business side effect |
| Consumer nhận out-of-order status | Không overwrite version mới |
| Outbox đã commit nhưng publish chưa | Retry/reconcile, no silent loss |
| Event publish success nhưng handler fail | DLQ/retry theo policy |
| DLQ lỗi bị log full event | Privacy fail |
| Topic retention quá schedule | Lifecycle finding |
| Partner mới subscribe mà không review | Recipient gate fail |
| API token audience/issuer sai | Authentication denied |
| API cursor đọc sang tenant khác | Isolation fail |
| pageSize vô hạn | Bounded limit |
| Filter Restricted field làm lộ giá trị | Authorization review |
| Error response echo raw phone | Leak fail |
| Exception log chứa SQL bind token | Leak fail |
| Gateway capture response body raw | Privacy configuration fail |
| Client cache share user A với user B | Cache isolation fail |
| Synthetic PII canary lọt vào APM | Regression fail |
| Deleted source row vẫn trong search index | Propagation fail |
| Replay tombstone bị bỏ | Resurrection fail |
| Backup restore hiện lại deleted record | Restore gate fail |
| Active hold, delete event tới | Scoped hold handling |
| Schema registry báo compatible nhưng thêm phone | Privacy review fail |
| Consumer v1 với event v2 | Compatibility test |
| Partner contract hết, webhook vẫn phát | Recipient authorization fail |
| Async consumer dùng data ngoài purpose | Governance finding |
| Unknown source classification | Review/deny default |
| CI scanner offline | Unknown coverage, không clean |
| Test chỉ happy path | Chưa đủ authorization assurance |
| Support note chứa secret trong free text | Sanitization/handling review |
| RAG tool được cấp full DB query | Least privilege fail |
| GraphQL field allowed nhưng bulk query quá rộng | Quota/scope limits |
| API docs liệt kê sensitive internal schema | Metadata access review |
| Rate-limiting giảm telemetry của audit | Audit pipeline review |
| Deprecate API nhưng old cache còn | Copy cleanup review |
| Provider delete API Accepted, copy chưa verify | Pending, không Verified |
| Consumer dịch status UNKNOWN thành DELIVERED | Semantic fail |
| External partner tải CSV và forward | Out-of-control copy limitation |
| Data owner duyệt field nhưng runtime xuất thêm | Contract drift fail |

### 46.1. Positive tests không kém quan trọng

Một policy deny everything có thể giữ data kín nhưng làm hệ thống giao hàng không dùng được. Kiểm thử người dùng có quyền đọc đúng profile, partner có quyền theo nhiệm vụ và recovery workflows có thể thực hiện an toàn.

### 46.2. Negative tests nhiều lớp

Không chỉ kiểm API status code; xem actual JSON payload, GraphQL nested object, broker event, webhook body, gateway logs và DLQ nếu được phép. Không suy an toàn từ một test ở một đường duy nhất.

### 46.3. Synthetic dữ liệu và canaries

Tạo phone/credential giả trong test fixture, không gửi production secrets vào pipeline CI. Nếu phát hiện canary trong observability backend, đây là tín hiệu phải sửa source capture và cleanup copies đã tạo.

## 47. Anti-patterns thường gặp

| Anti-pattern | Rủi ro | Cách thay |
|---|---|---|
| Trả ORM entity trực tiếp | Field mới tự lộ | Output DTO allowlist |
| UI-only masking | Raw đã tới client | Backend projection |
| Request bind toàn entity | Mass assignment | Input DTO + authorization |
| Validate schema = authorize | BOLA/BOPLA | Resource/action checks |
| Authenticated = được mọi record | Cross-tenant access | Tenant/record scope |
| Dùng orderRef làm auth token | Enumeration/IDOR | Verified actor + policy |
| Xem optional schema field là privacy-safe | Sensitive field thêm | Data owner review |
| SELECT * từ source | Field mới chảy vào API | Query projection |
| Log full request body | Secondary PII copy | Minimal event/error codes |
| Chỉ dùng HTTPS | Recipient misuse | Purpose/ACL/retention |
| Full entity in pub/sub event | Broadcast PII | Minimal payload |
| Broker topic ai cũng subscribe | Data disclosure | ACL + consumer registry |
| TenantRef từ JSON là authority | Scope spoofing | Trusted auth context |
| GraphQL selected fields đủ | Resolver có thể lộ | Field-level auth |
| Proto field numbers reuse | Decode sai | Reserved/deprecation |
| Unknown protobuf fields proxy tùy ý | Privacy drift | Explicit projection |
| Enum mới map thành thành công | Integrity bug | Unknown-safe semantics |
| Đổi units mà không version | Silent corruption | Semantic contract |
| Client tự xử lý permission | Bypass | Server enforcement |
| Error echo invalid token | Leak | Safe error schema |
| Logs retain raw SQL binds | Secret/PII | Bound error category |
| DLQ không có retention | Over-retention | Managed TTL/holds |
| Retry không idempotent | Duplicate side effects | Scoped dedupe |
| Outbox publish success là consumer processed | False state | Consumer acknowledgments |
| Delete source là xóa all | Downstream copies | Deletion propagation |
| Model training file delete = model unlearned | Unsupported claim | Impact review |
| AI tool có DB admin | Overbroad scope | Narrow tools/schema |
| Schema registry compatible = approved | Privacy scope bypass | Privacy gates |
| Một endpoint cho mọi partner profiles | Over-sharing | Recipient-specific projections |
| Bỏ old version khi logs im | Unknown consumers | Usage evidence + migration |
| Không có owner/schemaVersion | Drift | Contract governance |
| Metadata không nhạy cảm | Architecture leak | Catalog access controls |
| CI tests có raw production data | New data copy | Synthetic fixtures |

## 48. Bài tập tình huống

### Tình huống A — API GET chỉ hiển thị hai fields nhưng JSON có phone

**Câu hỏi:** Contract đã tối thiểu hóa chưa?

**Gợi ý:** Chưa; client vẫn nhận raw phone. Sửa backend DTO/projection và test response schema, không chỉ UI.

### Tình huống B — Client đổi orderRef sang tenant khác

**Câu hỏi:** Validator ID hợp lệ có đủ không?

**Gợi ý:** Không. Kiểm tra verified tenant, record ownership, purpose và action, ngăn BOLA.

### Tình huống C — Thêm optional recipientPhone vào OpenAPI

Schema registry báo backward-compatible.

**Câu hỏi:** Có nên tự phát hành?

**Gợi ý:** Không. Thêm dữ liệu nhạy cảm là thay đổi chia sẻ; cần data owner, recipient review và field enforcement.

### Tình huống D — PATCH null và absent

Client gửi null cho estimatedDeliveryAt và service xóa giá trị; trước đây null được hiểu unknown.

**Câu hỏi:** Vấn đề?

**Gợi ý:** Semantic contract mismatch. Phân biệt absent/null/default, migration/version tests và explicit update semantics.

### Tình huống E — Event chứa full entity vì consumer “có thể cần sau”

**Câu hỏi:** Đây có phải minimization?

**Gợi ý:** Không. Phát minimal status event; consumer cần field khác sử dụng authorized API/profile.

### Tình huống F — Partner webhook không còn hợp đồng

Events vẫn gửi vào endpoint cũ.

**Câu hỏi:** Contract cần gì?

**Gợi ý:** Recipient registry, contract/purpose validity checks, token revocation, delivery queue cleanup và copy follow-up.

### Tình huống G — Outbox và DLQ giữ events sau source deletion

**Câu hỏi:** Có nên xóa mọi message ngay?

**Gợi ý:** Xem hold/retention, deletion registry, replay gate và per-copy disposal; không tự phá evidence cần giữ.

### Tình huống H — Protobuf field number 5 được dùng lại

Consumer cũ hiểu bytes theo semantics khác.

**Câu hỏi:** Sửa ra sao?

**Gợi ý:** Không reuse field number, reserve, migration/version tests, đánh giá JSON representation.

### Tình huống I — SQL có tenant predicate nhưng GraphQL resolver thiếu

**Câu hỏi:** Contract có phải chỉ cần REST tests?

**Gợi ý:** Không. Mọi protocol/resource path cần enforce same data authorization; thêm GraphQL nested negative tests.

### Tình huống J — Error log chứa raw payment token

Team đề xuất sampling logs xuống 1%.

**Câu hỏi:** Có đủ không?

**Gợi ý:** Không. Token bị cấm phải bị loại trước logger/collector; xử lý copies đã ghi.

### Tình huống K — AI tool API cho phép query tự do

AI support bot cần status nhưng được cấp SQL/warehouse export.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Overbroad tools/permissions; schema hẹp, authz trên tool, no raw prompt/context leak.

### Tình huống L — API v1 không có request nhiều tuần

Team muốn xóa endpoint ngay.

**Câu hỏi:** Cần xác minh gì?

**Gợi ý:** Usage logs coverage, clients, vendor integrations, deprecation window, DLQ/replay và retained copies.

### Tình huống M — Broker schema compatible nhưng event mới có raw address

**Câu hỏi:** Có an toàn không?

**Gợi ý:** Không tự an toàn. Wire compatibility khác data-sharing/purpose compatibility.

### Tình huống N — Cache trả dữ liệu người A cho người B

**Câu hỏi:** Contract liên quan gì?

**Gợi ý:** Sensitive response cache policy, per-user key, authorization và isolation; DTO đúng schema vẫn có thể lộ.

### Tình huống O — Archive backup phục hồi deleted record

**Câu hỏi:** Control nào thiếu?

**Gợi ý:** Current tombstone/deletion registry và restore/replay gate trước serving.

### Tình huống P — API tests pass nhưng scanner mất quyền

**Câu hỏi:** Có thể báo tất cả contracts compliant?

**Gợi ý:** Không. Báo phạm vi tests/versions/consumers chưa quan sát và owner/next action.

## 49. Checklist thiết kế và vận hành API data contract

### 49.1. Governance, field scope và semantics

- [ ] API/event/consumer có owner, purpose và version.
- [ ] Fields có type, required/null, format, limits, units/timezone và business semantics.
- [ ] Có data inventory/lineage và classification ở field-level.
- [ ] Unknown/unstructured fields có conservative handling/review.
- [ ] Không serialize entity trực tiếp làm public response.
- [ ] Request DTO riêng với entity persistence.
- [ ] Có allowed field profiles cho từng operation/recipient.
- [ ] Có explicit policy cho masked/raw/aggregate representations.
- [ ] Không tự declassify vì field bị hash/mask/aggregate.
- [ ] Metadata schema, topic names và IDs cũng được bảo vệ.

### 49.2. Authorization và validation

- [ ] AuthN đúng issuer/audience/expiry/context.
- [ ] Verified tenant và record authorization ở backend.
- [ ] Field-level action separation: READ vs EXPORT vs UPDATE/DELETE.
- [ ] GraphQL nested resolvers và gRPC service enforce permissions.
- [ ] Unknown mutation fields bị xử lý theo policy.
- [ ] Không mass-assign identity/owner/retention/role fields.
- [ ] Rate/page/query complexity/array bounds đầy đủ.
- [ ] Filtering/sorting/aggregation không làm lộ Restricted fields.
- [ ] Safe errors không echo raw input/SQL/credentials.
- [ ] Producer response validation kiểm tra forbidden fields.

### 49.3. Versioning và messaging

- [ ] Có schema diff, consumer matrix và semantic compatibility review.
- [ ] Optional field mới vẫn qua privacy/data owner review.
- [ ] Proto field numbers không reuse trái contract.
- [ ] Enum/default/unknown/nullable được định nghĩa rõ.
- [ ] Có expand–migrate–contract và deprecation window.
- [ ] Event envelope/payload tối thiểu, không full entity broadcast.
- [ ] Broker ACL/subscriber scope, external webhooks đã được duyệt.
- [ ] Có idempotency/ordering/retry/DLQ behavior đã kiểm thử.
- [ ] Historical events và replay tôn trọng current deletion/label policy.
- [ ] Outbox/consumer dedupe có reliability và retention plan.

### 49.4. Data lifecycle và copies

- [ ] Gateway/logging/tracing không giữ raw payload cấm.
- [ ] Cache/CDN/mobile offline storage có isolation và retention.
- [ ] Topic, outbox, DLQ, exports, backups có approved schedules.
- [ ] Deletion/correction event có actual downstream outcomes.
- [ ] Legal hold được kiểm tra riêng với access permissions.
- [ ] Restore/replay không hồi sinh deleted data.
- [ ] Vendor/partner/AI recipients có purpose, ACL và copy ledger.
- [ ] Không tuyên bố universal erasure khi external copies chưa xác minh.
- [ ] Contract evidence cũng có quyền và retention, không chứa secrets.

### 49.5. Test/CI/CD/operations

- [ ] OpenAPI/JSON Schema/AsyncAPI/proto artifacts được validate bằng tooling version phù hợp.
- [ ] Producer/consumer/contract tests chạy trong CI.
- [ ] Negative tenant/record/field/access tests đủ đường.
- [ ] Có synthetic PII/secret canaries cho API/gateway/logs/events.
- [ ] Test PATCH absent/null, enum unknown, units/timezone và schema drift.
- [ ] Test broker unauthorized subscriber, duplicates, DLQ, replay.
- [ ] Test migration, rollback, old versions và retained copies.
- [ ] Contract deployment có owner/approval/exception.
- [ ] Runtime monitoring đo fields ngoài allowlist và policy drift.
- [ ] Có Unknown coverage reports cho consumers/connectors chưa quan sát.
- [ ] Có incident/runbook khi phát hiện raw PII, broken auth hoặc mismatched schema.
- [ ] Không coi schema lint PASS là bảo đảm bảo mật hoặc privacy compliance.

---

**Điểm cần ghi nhớ:** **API data contract** xác định **dữ liệu nào được phép đi qua ranh giới giữa producer và consumer, với cấu trúc/ý nghĩa/phiên bản gì, ai được truy cập, vì mục đích nào và trong vòng đời ra sao**. REST, GraphQL, gRPC và asynchronous messaging có kỹ thuật khác nhau nhưng cùng phải thực thi **field allowlist, tenant/record/field authorization, safe validation, producer projection và consumer obligations**. **Schema compatibility không tự là privacy compatibility**; một field optional chứa thông tin nhạy cảm vẫn có thể mở rộng chia sẻ trái mục đích. Messages, logs, caches, DLQ, exports, backups, AI/provider copies phải có retention/deletion riêng và không được hồi sinh dữ liệu đã xử lý xóa khi replay. Chỉ báo contract được đáp ứng **trong phạm vi thực sự đã kiểm thử và xác minh**, thể hiện Unknown/Pending trung thực và không tạo thêm raw sensitive data trong chính các artifacts kiểm thử hay vận hành.
