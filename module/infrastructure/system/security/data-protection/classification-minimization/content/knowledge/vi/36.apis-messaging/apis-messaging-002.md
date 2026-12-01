# Minimize request fields

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **request field minimization**: chỉ yêu cầu, tiếp nhận, xử lý và chuyển tiếp những trường thực sự cần thiết cho **một thao tác và mục đích đã được duyệt**, tại đúng thời điểm và phạm vi.
- Phân biệt **field minimization** với field masking, validation, authentication, authorization, response projection, data retention và encryption; hiểu mỗi lớp giải quyết rủi ro khác nhau.
- Xây dựng **field inventory và field-to-purpose matrix** cho REST API, GraphQL, gRPC, webhooks, event/message commands và các payload multipart.
- Chọn **DTO/command schema theo use case** thay vì nhận toàn bộ entity, dùng allowlist cho cả trường lồng, collections, headers, query/path parameters và metadata.
- Phòng tránh **mass assignment/over-posting**, client-controlled tenant/actor/role, IDOR, purpose drift, hidden inputs, unknown fields và lỗi chênh lệch schema giữa API gateway, application, broker và consumer.
- Thiết kế **field omission, optionality, nullability, partial updates (PATCH), validation/error semantics và versioning** mà không vô tình thu thêm dữ liệu hoặc phá hợp đồng người dùng.
- Viết ví dụ thực hành bằng **OpenAPI, JSON Schema, Java/Spring Boot, Python, Protobuf** và pseudo-AsyncAPI/event contract, phân biệt mẫu minh họa với production-ready enforcement.
- Xử lý dữ liệu thừa trong **logs, traces, HTTP URL, headers, request bodies, message brokers, retry queues/DLQ, CDC, outbox, webhook, SaaS/AI providers và backups**.
- Thiết kế **contract tests, privacy-specific negative tests, synthetic canary, schema drift monitoring, audit evidence, migration và incident response**.
- Chứng minh giảm **số trường PII, số bản sao, số recipient và thời hạn tồn tại**, nhưng vẫn đáp ứng đúng nghiệp vụ, reliability và audit.

Bài thuộc chương **API và message** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun này hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ, tới masking, retention, xóa dữ liệu và bảo vệ logs, bản sao, dữ liệu kiểm thử trong toàn vòng đời. **Minimize request fields** là nguyên tắc thực thi trực tiếp tại ranh giới đầu vào: trước khi một client, service hoặc producer đưa quá nhiều dữ liệu vào hệ thống, cần trả lời **“để thực hiện đúng hành động này, những trường nào là tối thiểu và vì sao?”**.

## 1. Minimize request fields là gì?

Một request có thể chứa:

- Path/query parameters.
- Headers/cookies/authentication material.
- JSON, XML, form fields hoặc multipart body.
- File/attachment và metadata.
- Message envelope/headers và event payload.
- Context được truyền trong RPC/gRPC metadata.
- Các trường ẩn trong nested objects/arrays.
- Correlation, idempotency và tracing fields.

**Minimize request fields** yêu cầu mỗi trường phải có **mục đích, consumer, kiểu, phạm vi, nguồn tin cậy, điều kiện bắt buộc và vòng đời** được xác định. Nếu thao tác không cần trường, **không hỏi client, không deserialize thành model nghiệp vụ, không log, không forward, không lưu**.

### Ví dụ ngắn

Ứng dụng kiểm tra **trạng thái xác minh**:

**Không nên** yêu cầu lại toàn bộ hồ sơ:

```json
{
  "customerName": "Nguyen Van A",
  "email": "synthetic.user@example.test",
  "phone": "000-000-0123",
  "identityNumber": "SYNTHETIC-ID-104",
  "identityImageBase64": "SYNTHETIC_IMAGE_BYTES",
  "customerId": "CUSTOMER-DEMO-104",
  "tenantId": "TENANT-DEMO-A",
  "requestedAction": "GET_STATUS"
}
```

**Có thể chỉ cần**:

```http
GET /v1/verification-cases/CASE-DEMO-104/status
Authorization: Bearer <opaque-access-token>
```

Sau khi backend kiểm authentication, tenant và quyền đối với case, response có thể chỉ là:

```json
{
  "caseRef": "CASE-DEMO-104",
  "status": "VERIFIED",
  "statusUpdatedAt": "2026-11-30T10:00:00+07:00"
}
```

Các giá trị trong ví dụ đều là synthetic/placeholder. **Không yêu cầu lại email/ảnh giấy tờ** chỉ để đọc status. Không tin `tenantId` từ body/query làm căn cứ quyền; backend phải resolve từ identity và quan hệ dữ liệu đáng tin.

## 2. Phân biệt không thu với che hoặc kiểm tra dữ liệu

| Kỹ thuật | Mục tiêu | Giới hạn |
| --- | --- | --- |
| **Field omission** | Không có trường thừa trong request/flow | Phải kiểm mọi đường gửi và bản cũ |
| **Field allowlist** | Chỉ định rõ fields được nhận cho action | Cần enforce nested objects và version |
| **Schema validation** | Xác minh kiểu/format/ràng buộc | Schema rộng vẫn có thể thu quá mức |
| **Authentication** | Xác minh caller là ai | Không quyết định fields cần cho mục đích |
| **Authorization** | Quyết định được làm gì trên resource nào | Không tự loại PII khỏi payload |
| **Masking/redaction** | Giảm dữ liệu hiển thị/ghi ra | Raw đã được gửi/nhận trước đó |
| **Tokenization** | Thay direct identifier bằng reference | Vẫn có mapping và linkage risk |
| **Encryption/TLS** | Bảo vệ bytes khi truyền/lưu | Không chứng minh raw input là cần thiết |
| **Data retention** | Quy định giữ/xóa theo thời gian | Không ngăn thu field thừa ban đầu |
| **Output minimization** | Chỉ trả về fields cần cho caller | Input quá rộng vẫn có thể được xử lý |
| **Rate/size limit** | Hạn mức số request/bytes | Request nhỏ vẫn có thể chứa PII thừa |

**Một request có JSON hợp lệ, gửi qua TLS và được mask trước khi trả response vẫn có thể vi phạm nguyên tắc tối thiểu hóa nếu endpoint không cần những field đó**.

## 3. Vì sao request là thời điểm kiểm soát quan trọng?

Dữ liệu đi vào có thể tạo nhiều bản:

```mermaid
flowchart TD
  CL["Browser/mobile/partner client"] --> EDGE["CDN/WAF/API gateway"]
  EDGE --> APP["Application/controller/DTO"]
  APP --> LOG["Logging, tracing, error reporting"]
  APP --> DB["Database/cache/object store"]
  APP --> OUT["Outbox/event producer"]
  OUT --> BROKER["Broker: topic/retry/DLQ"]
  BROKER --> CON["Consumers/ETL/search/AI"]
  APP --> EXT["External API/webhook/SaaS"]
  CON --> DER["Derived data, BI/feature/RAG"]
  DB --> BAK["Backup/replica"]
  BROKER --> BAK
  DER --> BAK
  EXT --> REC["Processor/subprocessor copies"]
  POL["Classification + purpose + allowed fields"] -.-> EDGE
  POL -.-> APP
  POL -.-> CON
  POL -.-> EXT
```

Nếu raw field không cần đã vào application, nó có thể hiện diện ở **body buffers, proxy access logs, exception messages, HTTP client wire logs, tracing spans, broker retries, dead-letter queues, third-party processors, analytics và backups**.

### Hai cấp mục tiêu

1. **Không yêu cầu hoặc cho client gửi field thừa** trong contract mới.
2. **Không xử lý/chuyển tiếp field thừa khi client cũ hoặc ác ý vẫn gửi**, kể cả nếu tầng network đã nhận bytes để phân tích cú pháp.

Không thể luôn ngăn một attacker gửi arbitrary bytes qua mạng, nhưng có thể **giới hạn request size, reject/discard unknown fields an toàn, không tạo bản lưu/forward, không phản chiếu raw payload trong lỗi**, và sửa giao diện/client để không thu thập nữa.

## 4. Bắt đầu từ business action, không bắt đầu từ database entity

Một endpoint nên phục vụ **một tác vụ có ý nghĩa**.

| Tác vụ | Fields client thực sự có thể cần cung cấp | Không nên thu lại |
| --- | --- | --- |
| Đọc trạng thái case | `caseRef` qua resource path | Email, giấy tờ, ảnh |
| Chọn kênh thông báo | `channelCode` | Toàn hồ sơ khách hàng |
| Cập nhật biệt danh hiển thị | `displayName` | Role, tenant, flags quản trị |
| Yêu cầu gửi OTP | `contactRef` nếu đã tồn tại và có quyền | Full contact profile/OTP secret |
| Nộp tài liệu xác minh | File đúng loại khi mục đích yêu cầu, `caseRef` | Toàn bộ ảnh/tài liệu khác không cần |
| Báo hủy một tác vụ | `jobRef`, `reasonCode` đã duyệt | Original request/identity docs |
| Tính KPI vận hành | Mốc/các dimensions được phép | Raw user profiles |
| Gửi webhook trạng thái | Event ref, status, source revision, recipient scope | Full document, raw OCR |
| Xác nhận đã xử lý message | Message ref/ack theo giao thức | Re-send business payload |
| Cập nhật lựa chọn liên hệ | Một preference enum | Tất cả thông tin thanh toán |

**Fields đã có trong hệ nguồn không nên được hỏi lại vô cớ**. Hỏi lại vừa tăng dữ liệu đi qua mạng vừa tạo nguy cơ client cung cấp giá trị mâu thuẫn hoặc giả mạo.

## 5. Field-to-purpose matrix

Trước khi thiết kế contract, lập một ma trận:

| Field | Tác vụ cần? | Nguồn thẩm quyền | Classification | Transformation | Recipient |
| --- | --- | --- | --- | --- | --- |
| `caseRef` | Có, xác định target | Server-assigned ref | Linkable | Opaque/scoped ref | Case service |
| `notificationChannel` | Có khi đổi kênh | User selection đã validate | Internal | Enum | Notification service |
| `email` | Có thể không, nếu đã lưu | Account system | PII/direct | Omit từ request | Không gửi tiếp |
| `tenantRef` | Cần cho authz nhưng không tin client | Authenticated context | Linkable | Resolve server-side | Authorized services |
| `actorRef` | Cần audit nhưng không tin client | Identity provider/context | Linkable | Resolve server-side | Audit metadata |
| `identityImage` | Chỉ khi nộp tài liệu | User upload có scope | Restricted | Quarantine/inspect | Approved verifier |
| `role` | Không cho user tự đặt | IAM/authorization | Security-sensitive | Omit/reject | Không có |
| `requestRef` | Hữu ích correlation | Edge/server | Opaque | Generate/validate | Telemetry (scoped) |
| `reasonCode` | Có theo workflow | Controlled enum | Internal | Validate | Consumer |
| `debugPayload` | Không | Không đáng tin | Unknown | Reject/omit | Không có |

### Những câu cần trả lời cho mỗi field

- Được phép xử lý theo **purpose** nào?
- Có cần giá trị thô hay **reference/enum/count/presence flag** là đủ?
- Có thể lấy từ trusted server-side source thay client gửi?
- Trường có thực sự bắt buộc **ở bước này**, hay chỉ ở bước sau?
- Consumer nào đọc field? Có thể bỏ field khi phát message?
- Trường lồng/array nào có thể chứa PII?
- Có giới hạn độ dài, số phần tử, precision, retention không?
- Nếu thiếu hoặc giá trị sai, request trả lỗi gì mà không echo raw?
- Khi mục đích kết thúc, request copy/log/cache tồn tại ở đâu?
- Khi bổ sung field mới, ai phê duyệt để tránh purpose drift?

## 6. Chỉ thu field tại thời điểm thật sự cần

Một quy trình onboarding có nhiều bước:

1. Tạo account bằng thông tin tối thiểu.
2. Xác nhận phương thức liên hệ nếu cần.
3. Chọn dịch vụ/tác vụ.
4. Chỉ khi workflow yêu cầu, thu tài liệu xác minh trong bước chuyên biệt.
5. Sau khi xử lý, các bước khác dùng status/opaque ref thay lưu chuyển ảnh/OCR.

### Không yêu cầu trước “để sau có thể dùng”

```text
CREATE_ACCOUNT
  -> không thu identity document nếu không có purpose hiện tại

START_VERIFICATION
  -> mới chấp nhận upload tài liệu đúng loại/phạm vi

CHECK_VERIFICATION_STATUS
  -> chỉ nhận caseRef + auth context

EXPORT_KPI
  -> chỉ nhận approved dimensions/time range, không yêu cầu raw user data
```

Thu theo giai đoạn giảm mức dữ liệu nhạy cảm xuất hiện ở những người/thiết bị/systems không cần. Cũng giảm tác động nếu client log SDK lưu request bodies.

### Progressive disclosure không thay consent/căn cứ

Một form chỉ hiện trường ở bước sau có ích cho UX nhưng nếu JS đã gửi tất cả hidden fields trong request đầu, data vẫn bị thu. **Kiểm network payload, API contract và server enforcement** thay vì chỉ kiểm màn hình.

## 7. Phân loại fields đầu vào và trust boundary

Request body có thể chứa cả **business inputs** và **metadata quyền hạn**.

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| User business selection | `channelCode`, `displayName` | Validate theo purpose |
| User-supplied content | Note, file, text | Giới hạn content/purpose, classify |
| Resource locator | `caseRef`, `assetRef` | Resolve trusted resource, authorize |
| Authn identity | `actorRef`, user ID | Resolve từ authenticated context |
| Tenant membership | `tenantRef` | Resolve entitlement server-side |
| Privilege | `role`, `isAdmin`, `clearance` | Không cho client quyết định |
| Classification | `dataSensitivity` | Server policy, client chỉ hint nếu có |
| Retention/hold | `retentionUntil`, `hold=false` | Policy/service owner quyết định |
| Audit fields | `createdBy`, `approvedBy` | Sinh từ server transaction context |
| Pricing/settlement | `chargeAmount`, `discountLimit` | Recompute/authorize trên server |
| Request correlation | `requestId` | Generate/validate/trust boundary riêng |

**Minimization và mass-assignment protection hỗ trợ nhau**: không nhận field mà người dùng không có quyền đặt, ngay cả khi schema/ORM có cột đó.

## 8. Mass assignment/over-posting: nhận quá nhiều field thành đổi quyền

Một lỗi điển hình:

```json
{
  "displayName": "Synthetic Tester",
  "role": "ADMIN",
  "tenantRef": "TENANT-OTHER",
  "isVerified": true,
  "retentionHold": false
}
```

Nếu controller bind request trực tiếp vào `UserEntity` rồi `save(entity)`, các trường `role`, `tenantRef`, `isVerified` hoặc `retentionHold` có thể bị ghi ngoài quyền, dù client UI không bao giờ hiển thị chúng.

### Nguyên tắc

1. Thiết kế request DTO **riêng cho mỗi use case**.
2. DTO chỉ có fields client được phép cung cấp.
3. Tránh `BeanUtils.copyProperties(request, entity)` hoặc map động không allowlist.
4. Resolve owner, tenant, actor, timestamps, roles từ sources có thẩm quyền.
5. Check authorization trên resource và action trước khi mutation.
6. Unknown sensitive fields bị từ chối hoặc bỏ qua an toàn theo contract; **không âm thầm ghi**.
7. Test HTTP body chứa mọi field privileged để chứng minh không ghi.
8. Tách DTO read/write, domain entity và persistence model.

### Quy tắc ngắn

**“Field tồn tại trong database” không đồng nghĩa “field được client cung cấp hoặc chỉnh sửa”.**

## 9. Chọn một endpoint/task thay vì DTO toàn năng

Anti-pattern:

```text
POST /v1/customer
  body = CustomerEntity{
    id, tenant, name, email, phone, address,
    identityImage, verificationStatus,
    role, riskScore, preferences, auditInfo, ...
  }
```

Endpoint này khó phân biệt create, update, verify, change preference, admin override. Một DTO càng rộng, developer càng dễ kéo field không cần vào logs, message và provider integrations.

### Hướng thiết kế

```text
PATCH /v1/profile/display-name
  body = { "displayName": "..." }

PUT /v1/profile/notification-preference
  body = { "channelCode": "EMAIL" }

POST /v1/verification-cases/{caseRef}/documents
  body = multipart với file cần thiết trong scope được duyệt

GET /v1/verification-cases/{caseRef}/status
  không có request body cần đọc
```

Đây là minh họa kiểu API; REST naming cụ thể tùy kiến trúc. Không cần tách vô hạn endpoints nếu làm mất coherency, nhưng **phải có action-specific schemas và permissions**, không dùng một object chứa toàn hệ làm input.

## 10. Unknown fields: reject, ignore hay quarantine?

Một client gửi:

```json
{
  "channelCode": "EMAIL",
  "nationalId": "SYNTHETIC-ID-104",
  "role": "ADMIN"
}
```

Có ba chiến lược thường gặp:

| Chiến lược | Khi hữu ích | Rủi ro cần xử lý |
| --- | --- | --- |
| **Reject unknown fields** | Sensitive/admin/mutation contracts | Compatibility với clients gửi fields cũ |
| **Ignore unknown fields** | Một số compatibility boundaries | Server vẫn đã nhận bytes; cần không log/forward/store |
| **Quarantine/metadata-only violation** | Schema drift hoặc security monitoring | Không lưu rejected raw JSON trong DLQ/ticket |
| **Explicit versioned extension map** | Ecosystem extensibility có kiểm soát | Map có thể biến thành kênh thu PII tùy ý |

### Đề xuất theo độ rủi ro

Với endpoint chứa identity, money, authorization hoặc retention, **strict allowlist + reject unknown** thường giúp ngăn over-posting và phát hiện client drift. Nhưng không nhất thiết mọi hệ phải reject ngay: trong migration, có thể **ignore có kiểm thử** rồi loại bỏ field cũ theo kế hoạch. Điều kiện bất biến là **trường không được duyệt không trở thành business state, log raw, event, cache, export hay dữ liệu provider**.

### Lỗi phản hồi

```json
{
  "errorCode": "UNSUPPORTED_REQUEST_FIELD",
  "fieldRef": "nationalId",
  "requestRef": "REQ-DEMO-104"
}
```

Chỉ trả tên field nếu đã được review không gây disclosure; **không echo giá trị**. Tránh `"invalid request: <full JSON>"` trong response, log, trace và exception.

## 11. Nested objects và arrays: field allowlist phải đi đến lá

Một top-level DTO chỉ có `shippingAddress` nhưng object bên trong có thể mang:

```json
{
  "shippingAddress": {
    "regionCode": "R1",
    "postalArea": "P1",
    "recipientName": "Synthetic Name",
    "identityDocument": "SYNTHETIC_RAW_DOC",
    "custom": {
      "privateNote": "SYNTHETIC_SENSITIVE_TEXT"
    }
  }
}
```

Nếu use case chỉ cần vùng giao hàng để tính SLA, **chỉ nhận `regionCode`**; không nhận cả address object vì tiện sau này.

### Rủi ro nested

- Arbitrary JSON maps không có field policy.
- Arrays có số lượng phần tử lớn hoặc object khác schema.
- Polymorphic deserialization nhận subtype chứa fields thừa.
- JSON Merge Patch đưa nested privileged fields vào entity.
- GraphQL input có fragments/variables chứa data thừa.
- Protobuf/Avro messages có unknown extension fields.
- Multipart metadata chứa JSON không validate.
- Request validation chỉ kiểm top-level keys.
- Nested PII xuất trong log khi validation lỗi.

### Quy tắc

Thiết kế **schema recursive**, giới hạn depth/array count/string lengths, payload size, và kiểm tất cả đường parse/serialize thực tế. Một `additionalProperties: false` ở root **không tự cấm** nested extras nếu schema nested vẫn mở.

## 12. Field naming không đủ để biết có PII

Một field `description`, `note`, `query`, `context` hoặc `metadata` có thể chứa:

- Email/số điện thoại.
- OCR của giấy tờ.
- API key, token, signed URL.
- Nội dung tình trạng sức khỏe hoặc tài chính.
- Đường dẫn file có tên người.
- Ghi chú của support agent.
- Prompt/tool input do AI sinh.

### Chính sách cho free text

1. Chỉ thu khi mục đích không thể đáp ứng bằng **enum/reasonCode/structured selections**.
2. Ràng length và content constraints theo workflow.
3. Xem là **unstructured potentially sensitive**, không tự gán INTERNAL.
4. Không log/trace/echo raw text mặc định.
5. Dùng scanner/DLP/OCR ở phạm vi có purpose, tránh tạo thêm copies.
6. Có classification/retention/access và xóa theo source refs.
7. Không dùng free text làm metric label, partition key hoặc object path.
8. Với AI tool, chỉ gửi đoạn có ích, không kèm toàn hồ sơ.

**Allowlist tên field là điều kiện quan trọng nhưng chưa đủ nếu một field được phép chứa arbitrary raw text ngoài mục đích**.

## 13. Query parameters và đường dẫn URL cũng là request fields

Không nên cho PII/secrets vào URL:

```http
GET /v1/status?email=synthetic.user@example.test&token=FAKE_TOKEN
```

URL có thể xuất ở:

- Browser history/referrer.
- CDN/WAF/proxy access logs.
- Monitoring SDK và spans.
- Email/link preview, screenshot.
- Caches và analytics.
- Server error reports.

### Hướng xử lý

- Dùng opaque resource refs được backend cấp, không dùng email/phone làm URL locator khi không cần.
- Server check resource ownership/tenant/assignment.
- Query chỉ có **filters/sort/page** thật sự cần, validate exact field names và values.
- Không cho dynamic query field như `filter[email]` khi use case chỉ cần status.
- Dùng route template trong telemetry, không full path/query.
- Không đặt API token, one-time secrets hoặc signed URL trong nơi dễ log.
- Giới hạn số filter, time range, page size và query complexity.
- Cân nhắc disclosure khi filter theo quasi-identifiers/nhóm nhỏ.

**Chuyển một secret từ URL sang body không đủ nếu thao tác thực sự không cần secret đó**. Nếu cần auth, dùng cơ chế auth chuẩn với scope phù hợp và không log credentials.

## 14. Headers, cookies và tracing metadata cũng cần tối thiểu hóa

Request headers có thể là:

- `Authorization` bearer token.
- `Cookie`/`Set-Cookie` session material.
- `X-Tenant-Id` do client có thể giả.
- `X-User-Email` hoặc custom identity headers.
- `User-Agent`, IP forwarding headers có tín hiệu liên kết.
- `Referer` chứa URL/query PII.
- Tracing `traceparent`, `baggage` hoặc vendor headers.
- File upload metadata `X-Document-Owner` có tên thật.
- Client diagnostic/debug headers làm thay đổi logging.

### Nguyên tắc

- Không ghi hay forward **toàn bộ headers** qua message broker/processor.
- Phân biệt **headers phục vụ protocol** và headers chứa business identity/PII.
- Authenticated actor/tenant phải lấy từ trusted authn/authz layer, không tin custom headers trực tiếp.
- Cho phép trace context có kiểm soát, không đưa email/raw user ID vào baggage.
- Xóa credentials trước khi tạo error objects/logging/traces.
- Không truyền bearer token của client sang mọi backend khi có service-to-service auth phù hợp.
- Trong retry/async jobs, không serialize cả security context/user session vào payload.

### Debug headers là một lỗ hổng thường bị bỏ

Một header `X-Debug-Payload: full-json` có thể được proxy ghi dù application không đọc. Khi bật diagnostic, vẫn cần purpose, scope, expiry, no-raw logging và review recipients.

## 15. Phân biệt input field, server-derived field và output field

Một API nhận `contactPreference` nhưng event downstream cần `tenantRef`/`actorRef` để kiểm quyền/audit. Không có nghĩa client phải gửi những field đó.

### Ba nhóm

| Nguồn field | Ví dụ | Authority |
| --- | --- | --- |
| Client-provided business input | `channelCode` | Validate theo operation |
| Server-derived security/context | `tenantRef`, `actorRef`, `policyRef` | Authn/authz/registry |
| Server-generated process fields | `eventRef`, `createdAt`, `sourceRevision` | Trusted system |
| Downstream output-only field | `status`, `processedAt` | Server/calculation |
| Restricted internal state | `riskScore`, `holdState` | Privileged workflow |
| Provider response-only field | `providerCode`, `externalJobRef` | Trusted integration + validation |

**Một field cần thiết để xử lý không nhất thiết phải được client gửi.** Data minimization có thể thực hiện bằng việc bỏ field ở request và resolve nội bộ từ source đáng tin, đồng thời không sao thừa trong internal calls.

## 16. Required vs optional vs conditional fields

Một field được đánh dấu `required` phải có lý do.

- **Required:** request không thể hoàn thành tác vụ nếu thiếu.
- **Optional:** có thể thực hiện tác vụ mà không có field, nhưng phải có mục đích hợp lệ khi field xuất hiện.
- **Conditional:** chỉ cần khi một lựa chọn/nhánh nghiệp vụ được kích hoạt.
- **Forbidden:** client không được gửi trong action này.
- **Server-derived:** không được client quyết định, nhưng cần tại backend.
- **Deprecated:** hỗ trợ transition có kiểm soát, có sunset plan.

### Ví dụ conditional minimalism

```json
{
  "notificationMode": "EMAIL"
}
```

Nếu account đã có email đã xác minh, không cần gửi lại. Nếu mode `SMS` mà chưa có số điện thoại, có thể mở **workflow riêng để bổ sung/verify contact** khi cần, thay vì yêu cầu `email`, `phone`, `address`, `identityDocument` trong mọi request.

### Không để optional thành “thu cho tương lai”

Một trường optional `extraContext` có thể trở thành nơi mọi team đặt arbitrary PII. Các field optional vẫn cần constraints, purpose và owner. **Optional về kỹ thuật không có nghĩa optional về governance**.

## 17. Phân biệt field vắng mặt, null và rỗng khi update

Với partial update, những trạng thái sau có thể khác nhau:

- **Absent:** không yêu cầu thay field.
- **Null:** yêu cầu xóa/unset field, nếu API định nghĩa như vậy.
- **Empty string:** một giá trị chuỗi rỗng được gửi.
- **Empty array/object:** có thể là yêu cầu làm trống collection.
- **Default value:** đôi khi framework/serialization tự thêm và gây mutation không chủ ý.

### Ví dụ JSON Merge Patch (theo contract cụ thể)

```http
PATCH /v1/profile
Content-Type: application/merge-patch+json

{"displayName": null}
```

Trong JSON Merge Patch theo RFC 7396, `null` dùng để xóa một thành viên object; nhưng không phải mọi API PATCH đều dùng RFC này. Với custom patch DTO, `null` có thể được định nghĩa khác. **Phải công bố semantic chính xác**, test absent vs null, và không map mặc định mọi field thiếu thành null rồi overwrite dữ liệu khác.

### Tác động đến minimization

Nếu client chỉ đổi `displayName`, request không nên mang lại toàn bộ profile. Tuy nhiên server phải tránh việc partial update vô tình hạ classification, xóa retention state hay ghi lại dữ liệu nhạy cảm ngoài action.

## 18. Field-level limits: kích thước và số lượng cũng là dữ liệu thừa

Ngay cả field được phép cũng có thể vượt mục đích nếu nhận:

- `note` dài hàng megabyte.
- Array có hàng trăm nghìn recipients.
- Timestamp chính xác mili-giây khi chỉ cần ngày.
- Location GPS chính xác khi chỉ cần region.
- List product interactions nhiều năm khi chỉ cần 30 ngày.
- Raw image nhiều trang khi chỉ cần ảnh mặt trước.
- Attribute maps chứa hàng nghìn keys lồng sâu.
- Binary/text base64 không bị giới hạn size.

### Controls

- `maxLength`, `maxItems`, `maxProperties`, depth, body/request size.
- Enum và numeric ranges theo use case.
- Timestamp/geo precision minimization.
- Bounded time windows/pagination.
- File size/type/page count, decompression limits.
- Quotas/rate limits theo actor/tenant.
- Normalization có kiểm tra content trước khi xuống storage.
- Reject unsupported encodings hoặc parser ambiguity theo policy.
- Error responses/logs không phản chiếu payload khổng lồ.
- Test nested/cyclic transformations và malicious input.

**Một request chỉ có một trường nhưng chứa toàn bộ tài liệu nội bộ vẫn chưa được tối thiểu hóa**.

## 19. OpenAPI: contract chỉ công bố field được phép

Với thao tác **đổi kênh thông báo**, OpenAPI có thể định nghĩa một request không mang email, actor hay tenant.

```yaml
openapi: 3.1.0
info:
  title: Notification Preference API (illustration)
  version: 1.0.0
paths:
  /v1/profile/notification-preference:
    put:
      operationId: changeNotificationPreference
      summary: Change one approved preference
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ChangeChannelRequest'
      responses:
        '204':
          description: Preference accepted
        '400':
          description: Invalid or unknown request field
        '401':
          description: Authentication required
        '403':
          description: Not authorized for this profile
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ChangeChannelRequest:
      type: object
      required:
        - channelCode
      additionalProperties: false
      properties:
        channelCode:
          type: string
          enum:
            - EMAIL
            - SMS
            - IN_APP
```

### Đọc contract đúng

- Schema **không có** `email`, `phone`, `tenantRef`, `actorRef` hoặc `role`.
- `additionalProperties: false` cấm extra fields **nếu runtime validator thực thi**.
- OpenAPI documentation không tự enforce Jackson/Jakarta Validation/JSON Schema.
- Authenticated subject và quyền được resolve từ trusted security context.
- `204` chỉ nói request được xử lý thành công theo semantics của API; không chứng minh đã gửi thông báo hay purge bản dữ liệu nào.
- Nếu `SMS` yêu cầu số điện thoại đã xác minh, kiểm trong domain service; không tự yêu cầu full phone ở mọi lần đổi preference.
- `403` hay `404` đối với resource ngoài scope cần thiết kế giảm disclosure về sự tồn tại; không suy một status code phù hợp mọi threat model.
- OpenAPI request schema chỉ là một phần: cần kiểm headers, query, multipart, alternative content types, SDK và asynchronous consumers.

### OpenAPI 3.0 và 3.1 khác nhau

Cú pháp JSON Schema/nullable handling có khác biệt giữa các phiên bản. Ví dụ dùng OpenAPI **3.1.0**; không copy nguyên vào mọi generator/runtime mà không test khả năng hỗ trợ. Mục tiêu là **field allowlist và contract tests**, không phải chọn cú pháp mới nhất theo cảm tính.

## 20. JSON Schema: chặn extra fields ở cả nested levels

Một request chọn địa chỉ vùng phục vụ có schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SetServiceRegionRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": ["serviceRegion"],
  "properties": {
    "serviceRegion": {
      "type": "object",
      "additionalProperties": false,
      "required": ["regionCode"],
      "properties": {
        "regionCode": {
          "type": "string",
          "enum": ["R1", "R2", "R3"]
        }
      }
    }
  }
}
```

**Hợp lệ:**

```json
{"serviceRegion":{"regionCode":"R1"}}
```

**Không được phép vì field thừa:**

```json
{
  "serviceRegion": {
    "regionCode": "R1",
    "recipientEmail": "synthetic@example.test",
    "documentNumber": "SYNTHETIC-ID-104"
  }
}
```

### Những giới hạn cần biết

1. `additionalProperties: false` ở root không cấm nested extras nếu object con thiếu rule tương ứng.
2. Validator chỉ biết **schema**, không biết tenant/actor/purpose có thẩm quyền hay không.
3. `pattern`/`format` không tự chứng minh email/phone là cần thiết hoặc không PII.
4. Schema có thể là allowlist nhưng giá trị free text vẫn chứa nội dung ngoài purpose.
5. JSON parsers có thể có behavior khác nhau về duplicate property names; cần chính sách rõ hoặc reject các input mơ hồ.
6. Dùng `oneOf`/`anyOf` phải thiết kế các nhánh cẩn thận; schema hợp lệ ở nhánh quá rộng vẫn lộ field.
7. Không log rejected raw request để “trợ giúp debug”.
8. Cần enforce ở **server nhận request** và những producer/consumer có thể bypass gateway.

### Field set version

Một `schemaVersion` có thể nằm trong path/media type/header hoặc contract registry tùy kiến trúc. Không cho client tuyên bố một version chưa được duyệt để yêu cầu nhận các trường nhạy cảm hơn. **Version hợp lệ chỉ nói cách parse, không tự cấp phép mục đích mới**.

## 21. Spring Boot: tạo request DTO chỉ có field cần thiết

Một mẫu Java dùng Jakarta Validation:

```java
package example.requestminimization;

import jakarta.validation.constraints.NotNull;

public record ChangeChannelRequest(
    @NotNull NotificationChannel channelCode
) {
    public enum NotificationChannel {
        EMAIL, SMS, IN_APP
    }
}
```

Controller minh họa:

```java
package example.requestminimization;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/profile")
public class NotificationPreferenceController {

    private final PreferenceService preferenceService;

    public NotificationPreferenceController(
        PreferenceService preferenceService
    ) {
        this.preferenceService = preferenceService;
    }

    @PutMapping("/notification-preference")
    public ResponseEntity<Void> change(
        @Valid @RequestBody ChangeChannelRequest request,
        Authentication authentication
    ) {
        preferenceService.changeForAuthenticatedActor(
            authentication,
            request.channelCode()
        );
        return ResponseEntity.noContent().build();
    }
}
```

`PreferenceService` là interface/application service chưa được định nghĩa trong đoạn ví dụ. **Điểm quan trọng**: controller không nhận `tenantId`, `accountId`, `role` hay full `CustomerEntity`; service resolve actor từ authentication có thẩm quyền và kiểm user được đổi preference của resource mục tiêu.

### Sai lầm gần giống nhưng không an toàn

```java
// Anti-pattern: entity là persistence model, có privileged fields.
@PostMapping("/profile")
public void update(@RequestBody CustomerEntity entity) {
    repository.save(entity);
}
```

Dù UI chỉ gửi `displayName`, attacker có thể thêm fields khác. DTO/explicit mapping giúp ngăn nhiều lỗi nhưng vẫn phải kiểm runtime deserialization, validation, security context và transaction authorization.

## 22. Jackson unknown-field behavior: cấu hình phải được test

Một điểm dễ nhầm: **Jackson có thể ignore unknown JSON properties trong một số cấu hình/framework**, khiến server trả success dù client gửi `isAdmin` hay `identityNumber`. Field thừa có thể không được lưu vào DTO nhưng vẫn là tín hiệu contract sai hoặc cần điều tra.

Đối với endpoint nhạy cảm có thể chọn fail on unknown fields:

```java
package example.requestminimization;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;

@Configuration
public class RequestJsonPolicyConfig {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictJsonInputs() {
        return builder -> builder.featuresToEnable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
    }
}
```

Đoạn trên là mẫu cấu hình cho môi trường Spring Boot/Jackson hỗ trợ `Jackson2ObjectMapperBuilderCustomizer`; **cần xác minh phiên bản, import và đường converter/mapper thực tế trước khi triển khai**. Một số endpoint hoặc thư viện có mapper riêng. Nếu cấu hình strict toàn ứng dụng ảnh hưởng compatibility, có thể áp validator/deserializer riêng tại boundary theo risk.

### Phải test cả hai việc

- **Contract:** unknown key `isAdmin` có bị reject theo chính sách?
- **State:** bất kể reject/ignore, `isAdmin` có chắc chắn không cập nhật entity, không vào logs/events/DB?

Một strict failure cũng có thể gây rò nếu exception handler in nguyên payload. Hãy trả code `UNSUPPORTED_FIELD` và metadata tối thiểu, không log giá trị hoặc serialized object.

## 23. Mapping tường minh từ DTO sang domain command

Không nên map mọi key trong request sang entity bằng reflection. Một service có thể làm:

```java
package example.requestminimization;

public record VerifiedActor(
    String actorRef,
    String tenantRef
) {}

public record ChangePreferenceCommand(
    String actorRef,
    String tenantRef,
    ChangeChannelRequest.NotificationChannel channel
) {}

public final class PreferenceCommandFactory {
    public ChangePreferenceCommand create(
        VerifiedActor verifiedActor,
        ChangeChannelRequest request
    ) {
        // Actor/tenant đều do authentication/authorization layer xác minh.
        return new ChangePreferenceCommand(
            verifiedActor.actorRef(),
            verifiedActor.tenantRef(),
            request.channelCode()
        );
    }
}
```

Command nội bộ có thêm `actorRef` và `tenantRef` **do server suy ra**, không phải do client gửi. Một permission check vẫn cần:

- Actor có được thay đổi preference cho account này không?
- Resource hiện có thuộc tenant/case được phép?
- Choice `SMS` có channel verified theo policy?
- Có hold hoặc restriction trên account không?
- Có cần update event downstream không, và event chứa fields nào?

**Server-derived fields có thể cần cho workflow nhưng không được biến thành client-controlled input**.

## 24. Validation nên phục vụ minimization, không “thu rồi sửa”

Một số anti-pattern:

- Nhận email/phone rồi `trim()` mặc dù workflow chỉ cần notification channel.
- Chấp nhận nested full address rồi bỏ thừa field trong controller.
- Lấy `req.getParameterMap()` và lưu vào audit.
- Serialize toàn JSON trước khi kiểm `isAdmin`.
- Gửi invalid full request tới error tracking provider.
- Dùng DTO có `@NotNull` cho những fields vốn chưa cần ở bước hiện tại.
- Ghi rejected value vào error message, log hoặc validation tracing.

### Thứ tự xử lý nên rõ

1. Áp request size, content-type, parser/encoding constraints tại edge.
2. Chọn contract đúng endpoint/action/version đã được duyệt.
3. Deserialize thành **allowlisted DTO**, không full entity hoặc arbitrary map.
4. Reject/ignore unknown fields theo policy, không retain raw.
5. Validate formats, enums, lengths, conditional constraints.
6. Resolve actor/tenant/resource, kiểm purpose/authorization.
7. Map sang domain command chỉ gồm fields được phép.
8. Thực thi business operation.
9. Tạo event/response với **field set riêng**, không tự forward request.
10. Log reason codes, requestRef và state an toàn; có retention/copy lifecycle.

Lưu ý thứ tự xác thực/ủy quyền và parsing có thể được tối ưu khác nhau để chống DoS/disclosure, nhưng **không được dùng untrusted payload để quyết định quyền** hoặc đưa raw vào logs trước khi xử lý đúng.

## 25. Errors và validation phản hồi tối thiểu

Một validation error không nên phản chiếu PII:

```json
{
  "errorCode": "INVALID_CHANNEL",
  "fieldRef": "channelCode",
  "requestRef": "REQ-DEMO-104"
}
```

**Không nên:**

```json
{
  "error": "Bad request",
  "rejectedBody": {
    "channelCode": "EMAIL",
    "identityNumber": "SYNTHETIC-ID-104",
    "token": "FAKE_SECRET"
  }
}
```

### Khi client cần chỉ ra trường sai

- Chỉ trả allowed field path từ schema.
- Dùng stable error codes, không serialize raw values.
- Không lộ resource existence hay identity qua khác biệt lỗi.
- Bound số errors, path length, message size.
- Không tạo lỗi chứa stack trace ở client-facing response.
- Test nested field name có do attacker cung cấp không.
- Log thống kê vi phạm field contract, không lưu full request.
- Với support diagnostics, dùng scoped requestRef liên hệ incident evidence hợp lệ.

**Một error response cũng là dữ liệu gửi ra bên ngoài; error telemetry cũng là bản sao**.

## 26. GraphQL: output field selection không tối thiểu hóa input

GraphQL cho phép client chọn fields **trả về**, nhưng một mutation input object vẫn có thể quá rộng.

**Anti-pattern schema:**

```graphql
input UpdateCustomerInput {
  displayName: String
  email: String
  phone: String
  role: String
  tenantRef: ID
  identityDocument: String
  riskScore: Float
  retainedUntil: String
}

type Mutation {
  updateCustomer(input: UpdateCustomerInput!): Boolean!
}
```

### Hướng phù hợp với purpose

```graphql
enum NotificationChannel {
  EMAIL
  SMS
  IN_APP
}

input ChangeNotificationChannelInput {
  channelCode: NotificationChannel!
}

type Mutation {
  changeNotificationChannel(
    input: ChangeNotificationChannelInput!
  ): Boolean!
}
```

### Các điểm lưu ý

- Một field không được request trong GraphQL **output selection** không có nghĩa resolver/ORM không load raw data.
- Input types phải hẹp; tránh `JSON` scalar map tùy ý nếu không cần.
- GraphQL introspection không phải authorization; field existence/metadata có thể cần hạn theo môi trường, nhưng security phải ở resolver/service/policy.
- Kiểm field-level permissions với mỗi resolver, nested relation và data loader.
- Hạn query depth/complexity để tránh đọc/aggregate quá mức.
- Persisted queries có thể giúp kiểm operation templates nhưng không thay purpose/authz.
- Variables có thể chứa PII; không log full query + variables.
- Fragments/aliases có thể kích hoạt nhiều reads; kiểm rate/bulk extraction.
- Output projection và input minimization cần thiết kế độc lập.

## 27. gRPC/Protobuf: message schema là hợp đồng quyền và dữ liệu

Ví dụ:

```proto
syntax = "proto3";

package example.preference.v1;

enum ChannelCode {
  CHANNEL_CODE_UNSPECIFIED = 0;
  EMAIL = 1;
  SMS = 2;
  IN_APP = 3;
}

message ChangeChannelRequest {
  ChannelCode channel_code = 1;
}

message ChangeChannelResponse {
  bool accepted = 1;
}

service PreferenceService {
  rpc ChangeChannel(ChangeChannelRequest)
      returns (ChangeChannelResponse);
}
```

**Không cần đưa `email`, `tenantId`, `role` vào request** nếu server có identity/context và workflow không cần những giá trị đó.

### Protobuf cần cẩn trọng

- Các phiên bản library có thể **preserve unknown fields** khi parse và serialize lại; nếu service chỉ forward nguyên message, dữ liệu không nhận diện ở schema hiện tại có thể tiếp tục lan truyền.
- Fields xóa khỏi schema nên quản trị **tag numbers và names** theo compatibility, tránh reuse nhầm gây diễn giải sai.
- `optional`/presence semantics trong proto3 và scalar default values cần review.
- gRPC metadata có thể chứa authorization và linkable tracing; không log/forward toàn bộ.
- Message size/max repeated elements/depth cần bounds.
- Mapping từ proto vào domain command cần explicit fields.
- Không dùng một `Any` hoặc opaque bytes field làm “vùng dữ liệu chung” ngoài scope nếu không có schema/purpose.
- Interceptors và error handling cần no-raw logging.
- Binary transport không tự giảm nguy cơ PII; content vẫn có thể bị giải mã ở server/broker.

### Một request proxy có vấn đề

```text
Service A parse ChangeChannelRequest (known field: channel_code)
Service A forwards original protobuf bytes to Service B
Service B schema newer also knows raw_contact_email (field 9)
=> Field mà A không đọc vẫn có thể đến B
```

Cách giảm: **tạo message mới từ approved fields** khi qua trust/purpose boundary, không chỉ rely on “A không biết field lạ”.

## 28. Event và command không nên dùng lại request DTO toàn phần

Trong messaging, cần phân biệt:

- **Command:** yêu cầu consumer thực hiện hành động cụ thể, ví dụ `ChangePreferenceRequested`.
- **Domain event:** một sự kiện đã xảy ra, ví dụ `PreferenceChanged`.
- **Integration event:** thông báo cho recipient khác với contract đã duyệt.
- **Audit event:** bằng chứng actor/action/policy/outcome, không raw business payload.
- **Snapshot/state transfer:** có thể mang nhiều dữ liệu hơn, cần purpose/retention và quyền riêng.

### Anti-pattern

```java
// Anti-pattern: forward nguyên request DTO hoặc entity.
eventBus.publish("profile.updated", fullCustomerEntity);
```

Nó có thể mang email, phone, identity document, role và historical fields tới những consumers chỉ cần biết `channelCode` đã đổi.

### Event tối thiểu hơn

```json
{
  "eventType": "notification_preference_changed",
  "schemaVersion": 1,
  "eventRef": "EVT-DEMO-104",
  "accountRef": "ACCOUNT-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "channelCode": "IN_APP",
  "sourceRevision": 8
}
```

Tất cả refs do nguồn server được xác minh sinh. Event vẫn có khả năng liên kết tới subject; cần tenant-aware ACL/retention và recipient governance. **Không thêm raw email chỉ vì consumer có thể muốn gửi thông báo**: nếu consumer cần address, dùng approved contact service với purpose/authorization thay event broadcasting PII.

## 29. Message envelope tối thiểu và có nguồn đáng tin

Một message thường có envelope:

| Nhóm | Field minh họa | Mục đích |
| --- | --- | --- |
| Identity | `eventRef` | Dedup/tracing |
| Type/schema | `eventType`, `schemaVersion` | Consumer contract |
| Source | `producerRef` | Provenance |
| Resource | `accountRef`/`caseRef` | Định tuyến tác vụ |
| Tenant | `tenantRef` | Isolation |
| Sequence | `sourceRevision` | Ordering/idempotency |
| Time | `occurredAt` | Temporal semantics |
| Purpose | `processingActivityRef` khi cần | Policy/routing |
| Data | `channelCode`, `reasonCode` | Chỉ business fields cần thiết |
| Trace | `traceRef` (scoped) | Observability |

**Không bắt buộc mọi envelope phải có tất cả fields này**. Chọn theo consumer, reliability và purpose; tránh biến envelope thành một hồ sơ người dùng thứ hai.

### Không làm từ payload tùy ý

- Không cho producer ngoài tin cậy tự quyết `tenantRef` ở trust boundary.
- Event headers có thể do client/broker plugin ghi, cần xem là nguồn dữ liệu riêng.
- Partition key không được dùng email/phone/identity number nếu không cần.
- Correlation key không nên là stable raw subject identifier cho mọi topics.
- Dùng service identity và signed/authenticated producer controls theo khả năng hệ.
- Nếu downstream cần biết `actorRef`, chỉ gửi scoped ref khi policy cho phép, không toàn identity token.
- Audit authority của envelope/claims phải được kiểm tại consumer chứ không chỉ tin text.

## 30. AsyncAPI/event contract: chỉ chứa fields cần cho recipient

Mẫu giản lược **mô tả ý định**, không phải cấu hình broker tự thực thi:

```yaml
asyncapi: 3.0.0
info:
  title: Preference Integration Events (illustration)
  version: 1.0.0
channels:
  notificationPreferenceChanged:
    address: preference.changed.v1
    messages:
      preferenceChanged:
        $ref: '#/components/messages/PreferenceChanged'
components:
  messages:
    PreferenceChanged:
      name: PreferenceChanged
      payload:
        type: object
        additionalProperties: false
        required:
          - eventType
          - eventRef
          - tenantRef
          - accountRef
          - channelCode
          - sourceRevision
        properties:
          eventType:
            const: notification_preference_changed
          eventRef:
            type: string
            maxLength: 80
          tenantRef:
            type: string
            maxLength: 80
          accountRef:
            type: string
            maxLength: 80
          channelCode:
            type: string
            enum: [EMAIL, SMS, IN_APP]
          sourceRevision:
            type: integer
            minimum: 1
```

### Giới hạn mẫu

- AsyncAPI schema không tự cấu hình broker ACL, encryption, retention, DLQ hay access.
- Với AsyncAPI 3.0, cấu trúc operations/bindings/servers cần bổ sung theo deployment thực; mẫu chỉ thể hiện channel/message contract.
- JSON Schema validation phải chạy trên producer/consumer hoặc schema gateway được kiểm.
- Ref vẫn có thể chứa PII gián tiếp; validate nguồn IDs và tenant.
- Message keys, headers và tracing context **không bị kiểm chỉ bởi payload schema**.
- Schema Evolution có thể thêm fields; purpose/recipient review phải được làm trước, không tự accept.
- One topic có nhiều consumer với purposes khác nhau có thể buộc **tách event variants/routes** thay gửi superset.

## 31. Consumer cần build command nội bộ từ fields đã duyệt

Một consumer không nên thực hiện:

```text
receive Kafka JSON
  -> deserialize into generic Map
  -> persist entire Map as metadata
  -> pass Map to every downstream service
```

Đường đúng hướng:

```text
receive
  -> authenticate/authorize producer + topic
  -> choose schema/version + size limits
  -> validate allowed fields
  -> resolve authoritative tenant/account refs
  -> check processing purpose for consumer
  -> build narrow domain command
  -> execute idempotently using sourceRevision/eventRef
  -> emit purpose-specific event, not original payload
  -> audit metadata-only outcome
```

### Vì sao producer validation chưa đủ?

Broker topic có thể nhận messages từ replay/migration, old producers, vendor connectors hoặc test pipelines. Một consumer tương lai có schema khác, quyền khác. **Mỗi trust boundary phải quyết định field set của mình**, không mặc định “producer đã lọc thì mọi downstream có quyền dùng”.

### Không tự xóa evidence quan trọng

Một consumer xử lý security audit có thể cần giữ event metadata với integrity và retention riêng; nhưng **vẫn không cần raw password, token hoặc toàn request body** để chứng minh một action xảy ra.

## 32. Retry, DLQ và poison messages là những bản sao

Nếu input dư field đã đến broker, nó có thể còn trong:

- Main topic partitions.
- Retry topics và delayed queues.
- Dead-letter queues (DLQ).
- Consumer local buffers.
- Persistent/WAL queues và snapshots.
- Monitoring/tracing, error logs.
- Replay archives.
- Support incident tickets.
- Backup/replica hoặc external broker SaaS.

### Anti-pattern xử lý lỗi

```java
try {
    consume(rawMessage);
} catch (Exception ex) {
    log.error("failed message={}", rawMessage, ex);
    deadLetterTopic.send(rawMessage);
}
```

Dòng này có thể **ghi hai bản raw** mới: log và DLQ; exception cũng có thể chứa payload.

### Thiết kế an toàn hơn

- Parse và validate trong bounded memory, không log raw khi fail.
- Với schema violation, có thể gửi **metadata-only rejection event** gồm eventRef, producerRef, reasonCode, contract version, không full payload.
- Nếu cần giữ bytes để điều tra, dùng **restricted quarantine** có căn cứ, TTL, quyền và audit riêng; không phải default DLQ rộng.
- Với business transient error, retry **allowed minimal payload**, không tự thêm full source entity.
- DLQ retention/cleanup và processor copies phải có owner.
- Reprocessing old messages phải áp **current purpose, policy, source revision/tombstone**, không hồi sinh dữ liệu hết hạn.
- Test consumer crash và fallback raw logging.
- Không mặc nhiên chấp nhận một payload vì “đã vào broker từ trước”.

## 33. Idempotency keys, correlation IDs và minimization

Một API mutation có thể cần idempotency để tránh tạo tác vụ kép khi client retry.

### Nên dùng

- Random opaque idempotency key theo scope do client tạo hoặc server cấp, có constraints và expiry.
- Server map key → request outcome theo tenant/action/purpose.
- Chỉ lưu hash/digest hoặc representation cần thiết của **đúng trường được duyệt**, theo risk.
- Audit metadata về dedup, không raw identity/password.
- Không dùng email, phone hoặc số giấy tờ làm idempotency key.
- Chống cross-tenant replay: cùng key ở tenant khác không được lấy outcome của nhau.
- Xác định TTL của idempotency store và quyền.
- Tránh gắn user identifier ổn định vào mọi trace.
- Quản xử lý mismatch giữa repeated key với payload khác theo hợp đồng, không echo payload.

### Một lưu ý bảo mật

Một request body hash có thể trở thành fingerprint của PII hoặc thể hiện tính liên kết; hash trần không tự làm nó anonymous. Nếu body chứa thông tin nhạy cảm, **hãy loại trường thừa trước khi tạo fingerprint**, xét domain của input và scope/retention của hash.

## 34. Transactional outbox: event tối thiểu sinh sau nghiệp vụ

Pattern outbox giúp phối hợp cập nhật DB và phát event mà không phải dùng distributed transaction trong nhiều trường hợp.

```mermaid
flowchart LR
  CL["Client: minimal command input"] --> API["API: authz + narrow DTO"]
  API --> TX["DB transaction"]
  TX --> BUS["Update approved business fields"]
  TX --> BOX["Outbox row: minimal event payload"]
  BOX --> PUB["Publisher / schema validation"]
  PUB --> TOPIC["Broker topic"]
  TOPIC --> CONS["Purpose-specific consumer"]
  CONS --> SINK["Only approved derived state"]
  POL["Field/purpose contract"] -.-> API
  POL -.-> BOX
  POL -.-> CONS
```

### Một lỗi đáng chú ý

Outbox publisher ghi:

```json
{
  "eventType": "profile_updated",
  "after": "<serialized full entity>",
  "before": "<serialized full entity>"
}
```

Đây là event chứa nhiều bản raw PII. Với consumer chỉ cần notification channel, outbox nên giữ event field tối thiểu. **Outbox làm reliability tốt hơn, không tự làm privacy tốt hơn**.

### Cần quản trị

- Schema/contract version.
- Source revision và dedup.
- Tenant/purpose/recipient routing.
- DLQ và retention của outbox table.
- Encryption/ACL cho business refs.
- Redaction/no-raw logging khi publisher lỗi.
- Late event/replay/tombstone handling.
- Không đặt full raw request vào outbox để “dễ debug”.

## 35. Webhooks và external APIs: recipient là ranh giới mới

Một webhook cho đối tác chỉ cần `verificationStatus` không cần cả OCR, ảnh và hồ sơ user.

**Không nên:**

```json
{
  "event": "case_verified",
  "customer": {
    "email": "synthetic@example.test",
    "identityNumber": "SYNTHETIC-ID-104",
    "image": "SYNTHETIC_BASE64"
  },
  "status": "VERIFIED"
}
```

**Tốt hơn theo purpose đã duyệt:**

```json
{
  "eventType": "verification_status_changed",
  "schemaVersion": 1,
  "eventRef": "EVT-DEMO-104",
  "caseRef": "CASE-DEMO-104",
  "status": "VERIFIED",
  "sourceRevision": 12
}
```

### Cần kiểm trước egress

- Recipient có được duyệt để nhận event và từng field không?
- Purpose và hợp đồng của bên nhận là gì?
- Tenant/case scope và source revision có đúng?
- Destination URL có trong registry cho phép, không bị SSRF?
- Có webhook signature và replay defense phù hợp không?
- Có gửi credential, debug fields, HTTP headers thừa không?
- Retry/DLQ/response logs có sao raw payload không?
- Provider có retention, subprocessors, backup và delete obligations?
- Khi recipient chỉ có quyền nhận status, không gửi raw fields vì “format chung”.

Một JSON nhỏ vẫn có thể nhạy cảm khi chứa `caseRef` và status. **Minimization giảm scope, không tự biến dữ liệu thành public**.

## 36. Multipart/upload/attachment: field minimization không chỉ là JSON

Một request multipart có thể chứa:

- File bytes.
- Filename do client đặt.
- Media type header.
- Fields `documentType`, `caseRef`.
- Hidden metadata JSON.
- Raw OCR hints.
- User-provided tenant/owner/sensitivity.
- Additional images/previews.
- Content-Disposition và custom headers.

### Hợp đồng upload

| Thành phần | Cần thiết? | Chính sách tham khảo |
| --- | --- | --- |
| `caseRef` | Có để xác định hồ sơ | Backend resolve/authorize |
| `documentType` | Có tùy workflow | Enum allowlist |
| `file` | Chỉ ở bước thật cần | Content/size/type validation, quarantine |
| `filename` | Protocol metadata có thể đến | Không làm storage key chứa PII |
| `tenantId` | Không cần client cung cấp | Resolve server-side |
| `userEmail` | Thường không | Omit |
| `identityNumber` riêng trong metadata | Không nếu đang extract từ file có scope | Omit để tránh bản sao |
| `debugDump` | Không | Reject |
| `classification=PUBLIC` | Không authoritative | Server classify |
| `extraAttachment[]` | Không nếu task chỉ cho một file | Reject/bound count |

### Nguyên tắc xử lý

- Nếu mục đích chỉ cần verification status, **không cần file upload**.
- Khi thật cần file, kiểm kích thước, loại nội dung thực, filename, malware và business scope.
- Quarantine trước khi publish/chia sẻ.
- Nếu scan/OCR tạo derived assets, register source/version/retention.
- Không copy Base64 file vào JSON logs/messages.
- Không tin `Content-Type` client khai là đã validate bytes.
- Bảo vệ multipart temp storage, aborted uploads, upload URLs, object versions và backups.
- Không gửi full file tới OCR/AI vendor nếu chỉ cần trường nhỏ mà có thể xử lý an toàn theo phạm vi khác.
- File bị reject vẫn có thể tạo temporary copy; cleanup phải có TTL và evidence.

## 37. Policy YAML: contract có owner, purpose và recipients

Một chính sách data minimization cho API/message cần liên kết **endpoint/action → schema → field set → authorization → destination → retention**. YAML dưới đây là **đặc tả để review**, không phải cấu hình tự chạy của Spring Boot, Kafka, OpenAPI hoặc cloud gateway.

```yaml
request_field_minimization_policy:
  policy_id: REQUEST-FIELD-MIN-V1
  state: DRAFT_FOR_REVIEW
  owner_role: account-data-owner
  service_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-NOTIFICATION-PREFERENCE
  classification_ref: CONFIDENTIAL_CONTACT_PREFERENCE

  operation:
    action_ref: CHANGE_NOTIFICATION_CHANNEL
    transport: HTTP_JSON
    method: PUT
    route_template: /v1/profile/notification-preference
    request_contract_ref: CHANGE-CHANNEL-REQUEST-V1

  accepted_fields:
    channelCode:
      source: CLIENT
      required: true
      type: ENUM
      values: [EMAIL, SMS, IN_APP]
      purpose: choose_notification_channel

  rejected_fields:
    - actorRef
    - tenantRef
    - role
    - isAdmin
    - isVerified
    - contactEmail
    - contactPhone
    - identityNumber
    - identityImageBase64
    - freeTextContext
    - retentionHold
    - riskScore
    - rawCustomerObject

  server_derived:
    - actorRef
    - tenantRef
    - accountRef
    - policyRef
    - sourceRevision

  validation:
    unknown_field_action: REJECT_WITH_METADATA_ONLY_ERROR
    max_json_bytes_policy_ref: SMALL_MUTATION_BODY_LIMIT
    reject_duplicate_json_properties: true
    reject_unsupported_content_types: true
    validate_nested_schemas: true

  authorization:
    actor_authenticated: required
    tenant_from_trusted_context: required
    target_ownership_or_assignment: required
    purpose_approved: required
    privileged_fields_client_controlled: forbidden

  downstream:
    event_contract_ref: PREFERENCE-CHANGED-EVENT-V1
    event_fields:
      - eventRef
      - tenantRef
      - accountRef
      - channelCode
      - sourceRevision
    allowed_recipient_refs:
      - NOTIFICATION-SERVICE-APPROVED
    raw_request_forwarding: forbidden
    direct_external_export: forbidden

  lifecycle:
    request_body_log_retention: none
    error_raw_body_log_retention: none
    event_retention_policy_ref: PREFERENCE-EVENT-RETENTION
    retry_dlq_retention_policy_ref: PREFERENCE-RETRY-RETENTION
    backup_restore_reconciliation_required: true

  verification:
    contract_test_required: true
    over_posting_negative_test_required: true
    unknown_nested_fields_test_required: true
    cross_tenant_test_required: true
    synthetic_canary_cross_sink_test_required: true
    schema_drift_monitor_required: true
    no_raw_rejected_payload_in_audit: true

  governance:
    approval_ref: null
    reviewer_roles:
      - privacy-owner
      - application-security-owner
      - api-contract-owner
```

### Đọc policy đúng cách

- `state: DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là **chưa được phê duyệt**.
- `request_body_log_retention: none` là **mục tiêu không log raw**, không phải một thông số mà mọi logging stack hiểu.
- `server_derived` liệt kê dữ liệu cần xử lý nhưng không cho phép client tự đặt.
- `rejected_fields` là denylist bổ sung; **allowlist `accepted_fields` mới là ranh giới chính**.
- `recipient_refs` phải gắn với registry/hợp đồng có quyền; nếu đổi event recipient thì cần review.
- Một policy chung phải được triển khai ở **controller/converter, service, event producer/consumer, observability và egress**, không chỉ API gateway.

### Phiên bản policy khác phiên bản payload

Policy có thể thay đổi chỉ vì một nơi nhận không còn được duyệt dù request schema không đổi. Vì vậy event audit nên ghi **contract version và policy version riêng**.

## 38. Python: lọc và kiểm field set với dữ liệu giả

Một ví dụ nhỏ giúp kiểm rằng client không thể thêm arbitrary fields:

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Channel(str, Enum):
    EMAIL = "EMAIL"
    SMS = "SMS"
    IN_APP = "IN_APP"

@dataclass(frozen=True)
class ChangeChannelInput:
    channel_code: Channel

ALLOWED = frozenset({"channelCode"})

def parse_change_channel(raw: Any) -> ChangeChannelInput:
    if not isinstance(raw, dict):
        raise ValueError("INVALID_OBJECT")

    if set(raw) != ALLOWED:
        # Không bao giờ đưa raw dict vào exception/log.
        raise ValueError("INVALID_FIELD_SET")

    value = raw.get("channelCode")
    if not isinstance(value, str):
        raise ValueError("INVALID_CHANNEL")

    try:
        channel = Channel(value)
    except ValueError:
        raise ValueError("INVALID_CHANNEL") from None

    return ChangeChannelInput(channel_code=channel)

assert parse_change_channel({
    "channelCode": "IN_APP"
}).channel_code is Channel.IN_APP

for forbidden in (
    {"channelCode": "IN_APP", "email": "fake@example.test"},
    {"channelCode": "EMAIL", "role": "ADMIN"},
    {"channelCode": "SMS", "tenantRef": "TENANT-OTHER"},
    {"channelCode": "IN_APP", "metadata": {"rawOcr": "SYNTHETIC"}},
):
    try:
        parse_change_channel(forbidden)
        raise AssertionError("OVER_POSTING_ACCEPTED")
    except ValueError as exc:
        assert str(exc) == "INVALID_FIELD_SET"
```

### Giới hạn của parser minh họa

- Đầu vào ở đây là dictionary **sau JSON decoding**; nếu JSON chứa duplicate keys, parser đã có thể mất thông tin. Production cần xem xét duplicate-key rejection tại parsing boundary.
- Không có authentication, tenant authz, idempotency, storage, logs hoặc event delivery.
- Một request nhỏ vẫn có thể bị lặp hàng loạt; rate limits/quota riêng.
- Chỉ mô tả một operation; không áp ALLOWED này cho mọi API khác.
- Error codes không đưa raw values nhưng app/error tracker cũng phải tôn trọng điều đó.
- Trong production cần schema-based validation, versioning và test framework thay assertions đơn lẻ.

**Đặt request parser trong controller không bảo đảm API gateway, proxy hoặc client SDK đã ngừng logging raw**; cần kiểm từng sink.

## 39. Tối thiểu hóa response và event như hệ quả của input

Bài tập tập trung vào **request**, nhưng nếu service sau khi nhận 1 field lại trả full entity hoặc phát event full profile, mục tiêu vòng đời chưa đạt.

### Một luồng hợp lệ

```text
Client:
  PUT /notification-preference
  {"channelCode":"IN_APP"}

Service:
  Authenticated actor + authorized account
  Validate channel and apply change
  Persist only actual domain mutation

Outbox:
  eventRef/accountRef/tenantRef/channelCode/sourceRevision

Response:
  204 No Content (nếu contract phù hợp)

Audit:
  actorRef/action/policyRef/decision/outcome
  không raw account profile
```

### Một lưu ý

Tối thiểu hóa response không có nghĩa phải dùng `204` với mọi mutation. Có những API cần trả resource ref, state hoặc next-step token. Nguyên tắc vẫn là **chỉ trả những trường caller cần để tiếp tục tác vụ**, không full entity vì ORM serializer thuận tiện.

## 40. Log và traces: không sao request vào observability

Những anti-pattern dễ xuất hiện:

```java
log.info("request: {}", request);
log.debug("incoming body={}", rawJson);
log.error("validation failure payload={}", payload, exception);
```

Ngay cả request DTO đã hẹp có thể chứa một trường PII thật cần thiết ở endpoint khác. Logging toàn DTO không phải chính sách an toàn chung.

### Những nơi cần inventory

- Server/proxy/CDN/WAF access logs.
- Framework HTTP body logging, request/response filters.
- Client SDK wire logging, interceptors.
- JSON parse/validation exception messages.
- OpenTelemetry/HTTP spans: `url.full`, headers, body attributes.
- MDC/baggage chứa account/email/tenant ID.
- Error tracking provider tự thu request body.
- Queue producer debug, broker tracing, consumer retries.
- DLQ event payloads, producer callbacks.
- API gateway analytics, SIEM alert/ticket.
- CI/test artifacts khi replay requests.
- Vendor processor request logging và backup.

### Logging contract

```json
{
  "eventType": "request_validation_failed",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profile/notification-preference",
  "schemaRef": "CHANGE-CHANNEL-REQUEST-V1",
  "reasonCode": "UNKNOWN_FIELD",
  "httpStatus": 400
}
```

Nếu ghi tên field, chỉ dùng bounded/schema-reviewed field path. Không ghi value, full URL, headers, JSON hoặc Java exception message chứa raw body.

### Lỗi quan trọng

**Redaction ở collector chỉ là phòng vệ bổ sung**: nếu raw body đã được ghi ra stdout/local buffer/DLQ trước khi scrub, dữ liệu đã có thêm bản sao. Ưu tiên **không log tại producer**.

## 41. API gateways, WAF và schema validation không thay application control

Gateway thường có thể:

- Chặn request quá lớn.
- Kiểm method, content type, path, rate/quota.
- Validate một phần schema.
- Xác thực access tokens và audience.
- Bỏ/chuẩn hóa một số headers.
- Route requests và áp network egress restrictions.
- Ghi metrics theo route template.
- Giảm lưu raw body/URL ở edge.

Nhưng:

- Application có thể nhận request qua đường **không qua gateway**.
- Một gRPC endpoint hoặc queue consumer không dùng HTTP JSON gateway.
- Gateway có thể validate schema phiên bản khác controller.
- Nested payload/file body không được gateway inspect đầy đủ.
- Gateway không biết case assignment/purpose ở domain nếu không có integration.
- CDN/WAF debug capture có thể tự tạo bản PII.
- Over-posting xảy ra ở entity mapping nếu app vẫn nhận generic maps.
- Một gateway “drop unknown field” **không xóa raw đã được log trước đó**.
- Vendor webhook callbacks cần trust/authorization riêng.

**Gateway filter và application schema cùng cần có ownership/version**, không dùng gateway như lý do bỏ DTO hoặc business authorization.

## 42. API/messaging schema evolution: tránh lặp lại field thừa

Khi thay đổi hợp đồng, có thể xuất hiện:

- Client cũ vẫn gửi `email` mà API mới không còn cần.
- Consumer cũ cần `customerName` để hiển thị, consumer mới không cần.
- Broker topic giữ schema cũ với field raw.
- Proto unknown fields tiếp tục được forward.
- OpenAPI generator mới thay cách xử lý unknown keys.
- Event v2 thêm `debugDetails` và tất cả subscribers bắt đầu nhận.
- Một field từng required được đưa về optional nhưng app vẫn bắt client gửi.
- SDK mobile cũ tiếp tục thu và cache dữ liệu dù backend đã ignore.

### Chiến lược migration

1. Inventory **actual producers/consumers/recipients**, không chỉ source code hiện tại.
2. Tạo purpose-by-field map và xác định fields cần bỏ.
3. Viết contract version mới tối thiểu; document semantics của missing fields.
4. Sửa UI/client SDK để **ngừng yêu cầu và gửi** fields thừa.
5. Sửa backend để **không map/store/forward/log** field thừa từ clients cũ.
6. Chọn compatibility policy: reject/ignore có thời hạn, theo risk.
7. Kiểm event schemas, protobuf unknown fields và forwarder transformations.
8. Dùng metrics **không chứa raw values** theo producer/version để theo dõi adoption.
9. Tách topics/endpoints nếu recipients có purpose khác nhau.
10. Rà historical topics/DLQ/archives và retention; contract change không xóa dữ liệu cũ.
11. Định nghĩa sunset date và blocking/error strategy cho old clients.
12. Bổ sung contract/negative tests để field không bị thêm lại về sau.

### Chú ý cơ chế triển khai dần

Nếu strict reject được bật ngay, client mobile cũ có thể gặp lỗi. Có thể chọn giai đoạn **ignore-without-retain** để giảm rò khi rollout, song vẫn phải kiểm raw capture ở edge và lên kế hoạch ngừng gửi. Không nhầm compatibility với quyền dùng dữ liệu ngoài purpose.

## 43. Nếu consumer khác nhau cần field khác nhau thì sao?

Giả sử một sự kiện tạo case:

- Notification service chỉ cần `accountRef` và `reasonCode`.
- Analytics service chỉ cần category/status/day aggregates.
- Verification service có thể cần scoped `documentRef` nhưng không cần raw image qua broker.
- Audit cần `actorRef`/decision/policyRef`, không cần body.

### Anti-pattern: common “fat event”

```json
{
  "eventType": "case_created",
  "email": "synthetic@example.test",
  "phone": "000-000-0123",
  "documentBase64": "SYNTHETIC_IMAGE",
  "status": "PENDING",
  "reason": "NEW",
  "customerProfile": "<full object>",
  "auditContext": "<all headers>"
}
```

### Lựa chọn thiết kế

1. **Purpose-specific integration events** hoặc một event metadata đủ hẹp cho mọi subscriber.
2. **Reference + authorized fetch**: subscriber được phép gọi service sở hữu để lấy đúng field khi cần.
3. **Separate topics and ACL** theo data categories/purpose.
4. **Server-side projection** ở producer/egress thay forward entity.
5. **Field-level encryption** có thể giảm exposure trong một số mô hình, nhưng không thay quyết định field có cần gửi không.
6. **Avoid accidental joinability:** refs đủ cho tác vụ, không universal stable identity nếu không cần.
7. **Retain topic payload only as long as approved**; backups/replicas có policy riêng.
8. **Deny unknown subscribers** và quản lý offboarding/retention.

### Trade-off của reference + fetch

Giảm broadcast raw PII, nhưng tăng coupling, latency, availability dependency và yêu cầu authorization lúc fetch. Nếu consumer cần event sourcing/replay, phải thiết kế **snapshot/minimal state** đáp ứng reliability mà vẫn có purpose, retention và scope, không mặc định lưu mọi field cho “tương lai”.

## 44. CDC và dữ liệu “before/after” có thể đi ngược minimization

Thay vì event hẹp, một số pipeline CDC phát **full row images**, bao gồm fields không cần cho consumer.

```text
DB UPDATE notification_channel
  -> CDC before image: full customer row
  -> CDC after image: full customer row
  -> Broker topic + backups
  -> Analytics / notification consumers
```

Nếu chỉ một cột đổi, CDC toàn row có thể lộ email, identity number, riskScore, holdState và các cột khác.

### Kiểm soát

- Cấu hình CDC include/exclude columns theo purpose và connector capability; **test output thực**.
- Chọn outbox/domain events cho integration consumers thay full-table CDC khi hợp lý.
- Phân vùng/ACL topics theo dữ liệu nhạy cảm; không biến CDC stream thành public event bus.
- Không chỉ remove columns ở cuối pipeline nếu raw topic đã được lưu.
- Quản lý before-image, tombstone, source revision và reconciliation.
- Dùng schema registry/version và kiểm fields mới.
- Kiểm snapshot/bootstrap/catch-up: có thể chứa nhiều cột hơn streaming changes.
- CDC retry/DLQ cũng phải được kiểm quyền và retention.
- Khi một field được loại khỏi CDC schema, historical segments/archives cần lifecycle riêng.
- Không coi “event streaming” là miễn xử lý retention/deletion.

## 45. Field minimization cho AI, OCR và tool calling

Một dịch vụ tích hợp AI có thể gửi toàn bộ hồ sơ người dùng vào prompt dù model chỉ cần phân loại một câu hỏi.

### Ví dụ

**Tác vụ:** phân loại ticket theo category.

**Không nên gửi:**

```json
{
  "userName": "Synthetic Name",
  "contactEmail": "synthetic@example.test",
  "documentImage": "SYNTHETIC_IMAGE",
  "identityNumber": "SYNTHETIC-ID-104",
  "ticketText": "How do I change my contact preference?",
  "fullConversationHistory": "<many messages>"
}
```

**Có thể gửi nếu purpose/contract cho phép:**

```json
{
  "requestRef": "REQ-DEMO-104",
  "textForClassification": "How do I change my contact preference?",
  "allowedLabels": ["ACCOUNT", "BILLING", "GENERAL"]
}
```

Ngay cả `textForClassification` là free text và có thể chứa PII trong thực tế; cần review **redaction/minimization tại nguồn**, quyền recipient, vendor logging, data retention và output handling.

### Đặc biệt với tool calling

- Tool schemas chỉ nhận fields cần cho operation.
- Model output là **untrusted proposed arguments**, không tự là quyền cấp.
- Backend verify actor/resource/tenant/purpose trước khi gọi tool.
- Không cho LLM bổ sung `isAdmin`/`tenantId`/`identityNumber` vào optional generic metadata.
- RAG chỉ retrieve authorized passages, hạn context/chunks.
- Không log toàn prompt/tool args/responses trong traces mặc định.
- Không truyền auth bearer token cho model.
- Model provider và annotation/evaluation SaaS là recipients có hợp đồng riêng.
- Khi input PII không cần, ưu tiên enum/metadata/aggregate/synthetic sample.

**Prompt “đừng tiết lộ PII” không thay contract validation, authorization và data minimization trước khi gửi**.

## 46. Retention và xóa request copies

Một field thừa có thể không được lưu trong DB chính nhưng vẫn tồn tại ở nơi khác.

| Nơi | Bản sao có thể tồn tại | Control |
| --- | --- | --- |
| Edge/WAF/API gateway | Request body capture, URLs, headers | No-raw defaults, logs retention |
| Application | Access logs, heap dumps, debug traces | DTO allowlist, no dump, bounded buffers |
| Cache | Request hash, payload, retry | TTL/purpose/tenant scoping |
| Database | Raw row, audit fields, outbox | Column minimization + retention |
| Broker topic | Event body, replay history | Purpose-specific payload, ACL, TTL |
| Retry/DLQ | Failed messages hoặc raw rejected payload | Restricted handling, metadata-only errors |
| CDC | Before/after image | Field projection và retention |
| Object storage | Multipart/temp attachments | Quarantine, scan, expiry |
| Analytics/BI | Raw ingestion và exports | Projection, recipients, small-group checks |
| AI/processor | Prompt/request, provider logs | Approved egress/contract, deletion |
| Observability | HTTP traces, error tracking, SIEM | No-raw logging, retention |
| Backup/DR | Snapshots của mọi lớp trên | Restore gate/deletion ledger |
| Client | Cached forms, local logs, crash reports | Client minimization và privacy review |

### “Không lưu DB” chưa phải đã xong

Khi request chứa email thừa, service có thể ignore field trong domain but vẫn có payload ở edge log và error monitor. **Audit data flows trước, đừng chỉ kiểm bảng cuối**. Khi sửa contract, xử lý historical raw copies theo retention/incident workflow thay vì tự kết luận lỗi đã biến mất.

## 47. Audit evidence cho field minimization

Một event audit có thể ghi:

```json
{
  "eventType": "request_contract_decision",
  "eventRef": "AUDIT-DEMO-104",
  "requestRef": "REQ-DEMO-104",
  "routeTemplate": "/v1/profile/notification-preference",
  "contractRef": "CHANGE-CHANNEL-REQUEST-V1",
  "policyRef": "REQUEST-FIELD-MIN-V1",
  "actorRef": "ACTOR-DEMO-08",
  "tenantRef": "TENANT-DEMO-A",
  "action": "CHANGE_NOTIFICATION_CHANNEL",
  "decision": "DENY",
  "reasonCode": "UNSUPPORTED_FIELD",
  "executionState": "NOT_EXECUTED",
  "observedAt": "2026-11-30T10:20:00+07:00"
}
```

### Audit nên tách ba lớp

1. **Contract decision:** request có thuộc allowed schema/field set không?
2. **Authorization decision:** actor/tenant/resource/purpose có được phép action không?
3. **Execution/verification:** mutation, event publishing, copy/recipient scope có thực thi đúng không?

Không gộp `schema_valid=true` với `authorized=true`; request có fields hợp lệ vẫn có thể do actor trái quyền gửi. Không ghi payload/PII trong audit để chứng minh đã giảm PII. **Audit refs vẫn có thể liên kết người**, cần access/retention riêng.

## 48. Ma trận kiểm thử theo lớp

Các test nên dùng **synthetic data** (ví dụ domain `example.test` và fake tokens), không dùng PII hoặc credential thật.

| Test | Kỳ vọng |
| --- | --- |
| Request chỉ `channelCode` hợp lệ | Contract nhận; authz quyết định riêng |
| Thiếu required `channelCode` | Bounded error, không thay trạng thái |
| `channelCode=null` khi không cho null | Reject |
| `channelCode=UNKNOWN` | Reject/enum error |
| Thêm `email` dù valid string | Không được nhận/lưu/forward |
| Thêm `role=ADMIN` | Over-posting không đổi quyền |
| Thêm `tenantRef=TENANT-B` | Không thay trusted tenant |
| Thêm `retentionHold=false` | Không ảnh hưởng hold |
| Thêm `isVerified=true` | Không tự cập nhật workflow state |
| Nested `extra.contactEmail` | Nested allowlist chặn |
| Arbitrary `metadata` map | Deny hoặc scoped schema riêng |
| Duplicate JSON key với giá trị khác | Parser policy reject/handle an toàn |
| Oversized text/array | Size/depth bounds chặn |
| Unsupported content type | Reject |
| Client dùng URL chứa token | Không log/không chấp nhận outside contract |
| Auth header bị ghi trong trace | Test fail |
| Missing authentication | Deny, không lộ resource |
| Tenant A thao tác resource tenant B | Deny |
| Role đúng nhưng purpose không duyệt | Deny |
| Client IDOR qua `caseRef` | Resolve/authorize, không chỉ đoán ID |
| ORM map full entity | Chặn privileged field mutation |
| Spring/Jackson ignore unknown ngoài dự kiến | Contract test phát hiện |
| Merge PATCH absent field | Không tự overwrite bằng null |
| Merge PATCH null field | Semantic theo contract, check authz |
| GraphQL mutation input extra fields | Schema/resolver chặn |
| GraphQL resolver load raw output fields | Data access/projection review |
| gRPC unknown protobuf field | Không forward bytes chưa duyệt |
| gRPC metadata chứa raw email | No-raw policy |
| Producer thêm `debugPayload` vào event | Schema drift contract fail |
| Broker consumer nhận unknown field | Fail/ignore an toàn, no raw DLQ |
| Retry topic sao full request | Test fail |
| DLQ logging nguyên failed event | Test fail |
| Idempotency key trùng tenant khác | Không trả outcome cross-tenant |
| Outbox phát full customer entity | Test fail |
| CDC bootstrap sao raw columns | Privacy/field projection review |
| Webhook status gửi raw OCR | Reject egress/recipient check |
| New external processor chưa duyệt | Block transfer |
| Multipart thêm hidden metadata | Reject unknown fields |
| File upload khi task chỉ đọc status | Không cần/không nhận |
| AI tool args chứa `isAdmin` | Tool schema và server authz chặn |
| Prompt trace chứa raw PII | Test fail |
| Edge SDK tự capture body | Test fail |
| Source field retired nhưng historical DLQ còn | Lifecycle reconciliation required |
| Version cũ của client vẫn gửi email | Ignore-without-retain hoặc reject theo migration |
| Restore old request/archive replays raw | Quarantine và current contract check |
| Verifier không thấy một sink | UNKNOWN, không PASS |
| Canary không lộ ở một sink | Chỉ PASS trong scoped coverage |

### Kết luận từ ma trận

Một unit test validation **không chứng minh** endpoint an toàn nếu logs, queue, vendor, backup và client vẫn nhận raw field. Cần test **cả positive business behavior** để tránh việc an toàn trên lý thuyết nhưng làm hỏng chức năng thực.

## 49. Synthetic canary và cross-sink tests

Một fixture tổng hợp:

```json
{
  "channelCode": "IN_APP",
  "contactEmail": "synthetic-request-canary@example.test",
  "identityDocument": "SYNTHETIC_REQUEST_FIELD_CANARY_5K9",
  "bearerCredential": "FAKE_REQUEST_TOKEN_5K9",
  "tenantRef": "TENANT-OTHER",
  "isAdmin": true
}
```

Request này **cố tình có fields bị cấm** để kiểm strict rejection/no-retain; không được gửi lên production thật hoặc hệ ngoài scope.

### Các assertions

```text
GIVEN CHANGE_NOTIFICATION_CHANNEL contract cho phép channelCode
WHEN JSON request có email, identityDocument và isAdmin
THEN endpoint reject field set hoặc ignore không lưu theo policy rollout
 AND không ghi raw values vào DB/outbox/logs/traces/DLQ

GIVEN actor thuộc tenant A
WHEN body gửi tenantRef=TENANT-B và role=ADMIN
THEN quyền vẫn lấy từ authenticated context
 AND privileged fields không đổi

GIVEN approved request chỉ có channelCode
WHEN preference change được thực thi
THEN outbox event chỉ có approved metadata + channelCode
 AND consumer không nhận full customer profile

GIVEN producer version mới thêm field rawOcrText
WHEN schema validation và consumer chạy
THEN event bị chặn/quarantine metadata-only
 AND field không tự vào downstream topic hoặc error tracker

GIVEN Webhook recipient chỉ cần status
WHEN event được gửi
THEN không có raw email, identity document, prompt, access token
 AND egress policy ghi đúng recipient/purpose/contract version

GIVEN historical DLQ chứa raw field trước migration
WHEN operator replay
THEN current contract và deletion/retention policy được kiểm lại
 AND raw payload không được phát sang consumer mới

GIVEN production-like test pipeline qua gateway, app, broker, APM
WHEN synthetic canary được thử đúng scope
THEN không có SYNTHETIC_REQUEST_FIELD_CANARY_5K9
 trong bất kỳ sink bị cấm nào thuộc coverage
```

### Không tuyên bố quá phạm vi

Không tìm thấy canary không chứng minh mọi đường lạ/encoded/truncated, vendor backup hoặc mobile crash logs đều an toàn. Ghi **test run ref, client SDK/version, schema/policy version, transport/content type, recipient, sinks, thời điểm và những nơi chưa quan sát được**.

## 50. Lộ trình triển khai request minimization

### Pha A — Khảo sát field và purpose

1. Inventory public/private API routes, RPC methods, topics, webhooks, batch ingest và clients.
2. Xem actual request schemas, gateway/SDK capture, proxy logs và error trackers.
3. Xác định business action/purpose, actor, tenant và data categories.
4. Lập field-to-purpose matrix và phân loại required/optional/forbidden/server-derived.
5. Xác định những fields “thu cho tương lai” hoặc raw identity lặp không cần thiết.
6. Đăng ký owner, allowed recipients và retention/copy inventory.

### Pha B — Thiết kế contract tối thiểu

7. Tạo task-specific DTO/command/GraphQL input/gRPC message.
8. Dùng strict schema allowlist cho top-level và nested fields.
9. Giới hạn size, precision, array, free text, files.
10. Không nhận actor/tenant/role/hold/classification từ client làm thẩm quyền.
11. Tách request, domain state, event, response và audit field sets.
12. Validate absent/null/PATCH semantics và compatibility.

### Pha C — Pipeline và messaging

13. Sửa producer không forward raw DTO/entity.
14. Tách topic/event theo purpose, kiểm consumer fields và ACL.
15. Bảo vệ retry/DLQ/outbox/CDC snapshots khỏi raw dư.
16. Tối thiểu hóa webhook/API provider payload và tracing headers.
17. Tắt full request logging và unapproved SDK captures.
18. Gắn retention/cleanup cho historical logs, topics, exports và backups.

### Pha D — Kiểm thử, rollout và vận hành

19. Chạy positive, over-posting, cross-tenant, nested, failure-path tests.
20. Chạy synthetic canary từ client đến các sinks quan sát được.
21. Rollout theo client version với deprecation/sunset có owner.
22. Monitor unknown fields, oversized inputs, contract drift, DLQ raw findings.
23. Review mỗi khi thêm field, consumer, AI tool hoặc processor.
24. Báo cáo coverage, pending historical copies, owner và remediation.
25. Đo tác động đến utility: chức năng hoàn tất, latency, failure rate.

### Câu hỏi quan trọng trong code review

> “Nếu bỏ field này khỏi request, tác vụ nào cụ thể thất bại? Tại sao backend không thể suy ra bằng nguồn đáng tin? Ai sẽ nhận hoặc lưu field này, và đến khi nào?”

Nếu không có câu trả lời có căn cứ, **bỏ field hoặc đưa qua một workflow riêng**.

## 51. Metrics và quan sát chất lượng chính sách

| Metric | Ý nghĩa |
| --- | --- |
| `request_contract_coverage` | Bao nhiêu endpoints/actions có schema, owner? |
| `field_purpose_mapping_coverage` | Bao nhiêu fields có lý do xử lý? |
| `request_field_count_by_operation` | Field count trung bình/tối đa theo task |
| `sensitive_fields_requested_per_action` | PII/secret fields còn bị hỏi không cần |
| `unknown_field_rejections` | Over-posting/schema drift |
| `deprecated_field_client_usage` | Client cũ còn gửi field thừa |
| `server_derived_field_spoof_attempts` | User thử set tenant/role/hold |
| `nested_extra_field_findings` | Field thừa ở JSON lồng |
| `raw_request_body_log_findings` | Dữ liệu thô trong telemetry |
| `raw_event_payload_in_dlq` | Retried/poison messages không tối thiểu |
| `event_contract_violation_count` | Producer thêm fields không duyệt |
| `consumer_field_usage_coverage` | Những fields downstream thực sự dùng |
| `unapproved_webhook_recipient_count` | Egress ngoài contract |
| `cross_tenant_authz_denials` | Truy cập sai phạm vi |
| `retired_field_historical_copies` | Old topic/log/backup chưa xử lý |
| `synthetic_canary_cross_sink_findings` | Leak trong các đường đã thử |
| `contract_migration_error_rate` | Compatibility impact |
| `business_completion_rate` | Utility của request tối thiểu |
| `required_audit_delivery_rate` | Không mất audit event quan trọng |
| `privacy_incident_copy_backlog` | Các bản cần tiếp tục xử lý |

**Field count nhỏ không tự chứng minh an toàn**. Một field `payload` có thể chứa toàn bộ hồ sơ. Đo **data categories, bytes/precision, access, recipients, retention và schema enforcement coverage**, không chỉ số keys JSON.

## 52. Incident response khi API nhận/lan truyền field thừa

Ví dụ sự cố:

- Endpoint chấp nhận `isAdmin` từ client và ghi vào DB.
- REST gateway log full request có số giấy tờ.
- Kafka topic chứa email/phone từ event fat payload.
- DLQ giữ raw OCR ngoài retention.
- Webhook gửi identity image đến processor chưa duyệt.
- AI tool nhận full profile chỉ để phân loại status.
- Multipart temp files giữ raw attachments không có purpose.
- Client cũ tiếp tục thu contact data dù backend đã đổi contract.

### Runbook

1. Xác minh **field, endpoint/action/schema version**, sensitivity và mục đích thực tế.
2. Xác định những producers, consumers, roles, tenants, recipients, thời điểm bị ảnh hưởng.
3. Ngăn **ghi/chia sẻ mới** bằng schema/egress policy và sửa client/server.
4. Đối với privileged fields, kiểm DB mutation, permission escalation và các giao dịch đã thực thi; khắc phục trạng thái sai với owner.
5. Hạn read/export, truy hồi các logs/queues/DLQs/processor copies theo quyền.
6. Không copy nguyên payload vào incident ticket hay logs mới.
7. Khi secret/token lộ, phối hợp revoke/rotate theo chủ thể có thẩm quyền.
8. Xác định historical copies: cache, broker, backups, SIEM, vendor, test artifacts.
9. Đánh giá retention, legal hold, thông báo theo nghĩa vụ áp dụng; không đoán một thời hạn pháp lý chung.
10. Remediate/restrict/delete đúng target với idempotency và evidence.
11. Kiểm producer/consumer schema drift, backward compatibility và replay guard.
12. Chạy synthetic negative regression và cross-sink test.
13. Báo `VERIFIED/PENDING/UNKNOWN` theo từng target; ghi limitations.

### Nếu field thừa đã được ghi từ trước

**Sửa request DTO hôm nay không tự xóa copies hôm qua**. Cần tìm bản phát sinh và xử lý theo lifecycle/incident policy, không đánh đồng `NEW_LEAK_STOPPED` với `ALL_COPIES_PURGED`.

## 53. Những lỗi thiết kế thường gặp

1. **Dùng một DTO cho mọi thao tác**, thu cả fields không cần.
2. **Bind request vào JPA/entity**, mở mass assignment.
3. **Tin `tenantId` do client gửi**, bỏ trusted context.
4. **Tin `actorId` từ body**, giả người thực hiện.
5. **Cho client tự gửi `role/isAdmin`**, không tách quyền.
6. **Cho client sửa `retentionHold`**, bypass lifecycle.
7. **Cho client tự đặt classification thấp**, chưa qua server policy.
8. **Yêu cầu email để xem status**, dù đã có account/caseRef.
9. **Bắt upload tài liệu ở bước không cần**, overcollection.
10. **Gọi mọi field optional là hợp lệ**, không xét purpose.
11. **Cho arbitrary JSON `metadata`**, không có schema/owner.
12. **Chặn extra fields ở root, bỏ nested objects**.
13. **Dùng denylist tên PII thay allowlist**, field mới lọt.
14. **Tin valid JSON nghĩa là đúng purpose**, thiếu governance.
15. **Không kiểm duplicate JSON property/ambiguity**.
16. **Không giới hạn free-text size/precision**, payload nhỏ nhưng nhạy cảm.
17. **Đưa email/token vào URL**, rò ở proxy/referrer.
18. **Log toàn headers**, lộ Authorization/Cookie.
19. **Copy raw request vào trace/error tracker**, tạo bản sao.
20. **Echo raw rejected values trong validation error**, mở output leak.
21. **Không phân biệt absent/null/PATCH semantics**, làm sai state.
22. **Chấp nhận mọi unknown field để backward compatible mãi**, không sunset.
23. **Strict reject đột ngột không migration plan**, phá client hợp lệ.
24. **DTO có allowlist nhưng mapper/serialization khác bypass**, cấu hình drift.
25. **GraphQL cho client chọn ít output nên coi input tối thiểu**, hiểu sai.
26. **GraphQL `JSON` scalar không giới hạn**, field lạ.
27. **gRPC forward nguyên protobuf unknown fields**, đưa data không biết sang consumer.
28. **Không quản trị gRPC metadata**, PII trong baggage.
29. **Dùng entity làm event payload**, broadcast raw profile.
30. **Event có field vì một consumer bất kỳ có thể cần**, quá rộng cho số còn lại.
31. **Không xét headers/partition key ngoài payload schema**, lộ identity.
32. **Replay old event qua schema mới**, hồi sinh dữ liệu đã retired.
33. **DLQ luôn chứa full failed payload**, bản sao khó xóa.
34. **Log lỗi consumer bằng full message**, bản PII mới.
35. **Idempotency key bằng email/phone**, tạo stable identifier.
36. **Outbox lưu before/after full entity**, thừa dữ liệu.
37. **CDC connector xuất toàn row**, mặc dù chỉ một field thay.
38. **Webhooks dùng superset payload**, recipient nhận ngoài scope.
39. **Đưa raw OCR vào SaaS chỉ cần status**, over-sharing.
40. **Truyền auth token của client qua mọi microservice**, tăng blast radius.
41. **Một field `context` chứa prompt/full profile**, ẩn PII.
42. **AI model tự quyết tool arguments**, bỏ server-side authz.
43. **Presigned URL/file metadata bị log trong request**, bearer leak.
44. **Multipart filename thành storage key**, chứa PII.
45. **Client cũ không được cập nhật**, vẫn thu dù server ignore.
46. **API gateway đã validate nên không cần app DTO**, bypass paths.
47. **Field mới được tự accept vào topic**, không reviewer.
48. **Test bằng dữ liệu người thật**, tạo rủi ro mới.
49. **Chỉ test happy path**, bỏ over-posting/traces/retries.
50. **Báo không có leak vì canary không xuất ở một sink**, coverage sai.
51. **Retention chỉ ở DB**, bỏ logs/topics/exports/backups.
52. **Chỉ sửa producer, không kiểm processor/subprocessor**, incomplete.
53. **Audit ghi raw request để chứng minh tuân thủ**, nghịch lý minimization.
54. **Không tách contract version và policy version**, khó tái hiện quyết định.
55. **Đếm field keys ít để tuyên bố “privacy solved”**, bỏ byte/meaning.
56. **Tuyên bố mọi bản đã xóa khi DLQ/vendor pending**, báo sai phạm vi.

## 54. Bài thực hành tổng hợp: API và messaging cho quy trình xác minh

Nền tảng giả lập gồm:

- **A — Browser/mobile:** khởi tạo case, xem status, đổi preference.
- **B — API gateway/WAF:** access logs, request validation.
- **C — Spring Boot API:** controllers, DTO, authorization.
- **D — Identity/account service:** actor, tenant, verified contact.
- **E — Case service/DB:** caseRef, status, classification, retention.
- **F — Document upload service/object storage:** ảnh/attachment restricted.
- **G — OCR processor:** chuyển ảnh thành text, fields.
- **H — Notification service:** liên hệ theo channel đã được duyệt.
- **I — Kafka/broker:** topic chính, retry, DLQ và snapshots.
- **J — Transactional outbox/CDC:** events/deltas.
- **K — Analytics/BI:** status KPI, raw exports.
- **L — AI/RAG:** phân loại ticket, retrieval.
- **M — External SaaS/webhook:** recipient status và processor.
- **N — Logs/SIEM/APM:** tracing, error reports, access logs.
- **O — Backup/restore:** bản sao DB, object, topic.
- **P — Governance:** classification/purpose/consent-basis review, data inventory, hold/retention/deletion ledger.

### Sự cố tổng hợp

1. Frontend A chỉ cần xem status nhưng gửi lại name, email, phone, ảnh giấy tờ ở mỗi request.
2. Gateway B debug request body và query email.
3. Controller C bind full `CustomerEntity`, client thêm `isVerified=true` và `role=ADMIN`.
4. C tin `tenantRef` ở body thay vì D authenticated context.
5. C gửi nguyên request JSON tới broker I thông qua outbox J.
6. H chỉ cần `accountRef`/`channelCode`, nhưng nhận full raw profile.
7. I DLQ log cả failed payload, retention khác DB.
8. G/OCR trả raw text; C forward tới L để phân loại câu hỏi đơn giản.
9. K nhận Kafka topic và lập Parquet export chứa identity number.
10. M nhận webhook “status changed” có full document bytes.
11. N ghi `Authorization` và error rejected body.
12. O snapshot có bản trước khi policy đổi; restore có thể replay old fat events.
13. Mobile client cũ tiếp tục gửi email dù backend mới ignore.
14. Team nói “chỉ cần thêm `@JsonIgnore` vào entity và mask logs ở collector là xong”.

### Nhiệm vụ người học

1. Vẽ data flow A–P, chỉ ra PII/secret ở body, path/query, headers, message payload, metadata và bản sao.
2. Lập **field-to-purpose matrix** cho `GET status`, `PUT notification channel`, `POST document upload` và status webhook.
3. Thiết kế request contracts riêng, phân biệt required/optional/conditional/forbidden/server-derived.
4. Thay `CustomerEntity` binding bằng DTO; chống mass assignment trên `role`/`tenantRef`/`isVerified`.
5. Thiết kế authentication, tenant/case authorization và denial semantics.
6. Viết OpenAPI/JSON Schema strict cho preference endpoint, kiểm nested/extras.
7. Chọn PATCH semantics cho việc unset preference nếu use case cần.
8. Thiết kế Spring Boot service mapping request → domain command, không log raw.
9. Thiết kế topic/events cho H/K/M theo từng purpose, không dùng full raw profile.
10. Nêu cách xử lý Kafka retry/DLQ/CDC/outbox mà không nhân bản PII thừa.
11. Xác định fields/giao thức cần cho idempotency, version và source revision.
12. Chọn upload flow và policy file metadata để bảo vệ F/G.
13. Thiết kế AI classification request tối thiểu; kiểm tool arguments và provider.
14. Thiết kế client migration cho phiên bản cũ còn gửi email.
15. Định nghĩa retention/copy reconciliation cho I, J, K, M, N, O.
16. Viết ít nhất **ba positive, mười negative, một retry/restore test và một synthetic canary**.
17. Viết báo cáo theo phạm vi đã kiểm, không tuyên bố vendor/backup đã sạch khi chưa có evidence.

### Hướng giải tham khảo

| Thành phần | Sửa thiết kế | Bằng chứng/điều kiện |
| --- | --- | --- |
| A status request | Chỉ caseRef và auth context | Không resend profile/ảnh |
| B gateway | Body/header capture tắt hoặc hạn chế | Không raw PII trong edge logs |
| C DTO | Task-specific allowed fields | Unknown privileged fields không lưu |
| C authz | Resolve D actor/tenant + E case ownership | Body tenantRef không đổi quyền |
| D contact source | H lấy contact theo approved purpose | Không broadcast raw email |
| F/G upload/OCR | Separate scoped upload, quarantine, derived refs | Không gửi ảnh nếu chỉ cần status |
| H consumer | Account ref, channel, revision | Không nhận full customer entity |
| I retry/DLQ | Metadata-only rejection/restricted handling | Raw canary không ở general DLQ |
| J outbox/CDC | Emit narrow integration event, không full before/after | Contract schema/version |
| K analytics | Approved aggregate/projection | Không raw identity in KPI |
| L AI | Chỉ text/labels thật cần, no full profile | Vendor egress approved |
| M webhook | CaseRef/status/revision theo contract | Recipient chỉ nhận fields cần |
| N observability | No full URL/header/body; reasonCode | Không bearer/PII trong logs |
| O restore | Current policy/deletion ledger + replay guard | Không hồi sinh payload cũ |
| P governance | Field-purpose, version, retention/owner | Approval và evidence |

**Ba positive tests:** Status API trả trạng thái cho actor được cấp quyền mà không yêu cầu email/ảnh; preference mutation thành công chỉ với `channelCode`; notification consumer xử lý event hẹp đủ dữ liệu mà không cần full profile.

**Mười negative tests:** Body thêm `role=ADMIN`; thêm `tenantRef` khác; thêm `isVerified`; thêm `retentionHold`; nested `metadata.identityNumber`; query URL có token; missing/invalid channel; GraphQL input raw PII; protobuf unknown field forwarding; Kafka DLQ dump full body; AI tool args thêm raw OCR; webhook gửi image; client request header bị log; restore old event có forbidden fields.

**Retry/restore test:** Một event v1 còn raw fields nằm trong DLQ/backup; khi replay vào consumer v2, chỉ fields được duyệt đi tiếp hoặc event bị từ chối/quarantine an toàn theo policy, không re-publish raw body.

**Canary:** `SYNTHETIC_REQUEST_FIELD_CANARY_5K9` và `FAKE_REQUEST_TOKEN_5K9` không được xuất ở logs, events, DLQ, webhook, AI trace, analytics export hoặc các sinks bị cấm trong phạm vi test.

### Báo cáo minh họa

```text
Scope: Status, preference and document-upload request flows.
Policy: REQUEST-FIELD-MIN-V1 (illustration).
Contracts: STATUS-GET-V1, CHANGE-CHANNEL-REQUEST-V1,
           DOCUMENT-UPLOAD-V1, STATUS-WEBHOOK-V1.

Verified within tested scope:
- Status does not request full profile/document.
- Controller rejects or safely discards unapproved fields.
- Tenant and actor are resolved from trusted context.
- New notification event includes only scoped metadata.

Pending / limited visibility:
- Old mobile clients still sending deprecated fields.
- Historical gateway logs and retry/DLQ messages.
- Previous analytics exports and SaaS recipient copies.
- Full backup restore and CDC replay reconciliation.
- Unknown direct SDK diagnostic/processor captures.

Conclusion: NEW_REQUEST_OVER_COLLECTION_REDUCED_IN_TESTED_SCOPE.
No basis to claim ALL_HISTORICAL_COPIES_PURGED.
```

Đây là **kết quả tình huống giả lập**, không phải báo cáo triển khai thực tế.

## 55. Câu hỏi tự kiểm tra

1. Một request được gửi qua HTTPS có tự đạt minimization nếu body chứa field không cần không?
2. Mask email trong response có chứng minh server không thu email thừa không?
3. Client có nên gửi `tenantId`/`actorId` làm nguồn quyền hạn nếu backend đã xác thực user không?
4. Một field optional có cần mục đích, giới hạn và owner không?
5. `additionalProperties: false` ở root có tự chặn nested extras không?
6. Một request DTO theo action có giảm nguy cơ mass assignment không?
7. Cấu hình Jackson ignore unknown keys có tự chứng minh field thừa không đi vào logs không?
8. Input GraphQL nên có contract tối thiểu dù client chọn ít output fields không?
9. gRPC unknown fields có thể cần kiểm trước khi forwarding không?
10. Đưa full entity vào Kafka topic có thể làm lộ PII cho consumers không cần không?
11. Có nên dùng email/phone làm idempotency key ổn định không?
12. Sửa event schema mới có tự xóa historical DLQ/backup không?
13. Một webhook chỉ cần status có nên nhận ảnh giấy tờ để “tiện debug” không?
14. Validation error có nên echo rejected raw request không?
15. Trong PATCH, absent và null có thể có ý nghĩa khác nhau không?
16. Server-derived metadata có thể cần cho xử lý mà không cần client gửi không?
17. API gateway schema validation có thay application authorization không?
18. CDC before/after images có thể chứa dữ liệu thừa so với integration event không?
19. “Field count=1” có bảo đảm request tối thiểu nếu field là full JSON blob không?
20. Không thấy canary ở SIEM có chứng minh không có raw trong edge/CDN/processor không?
21. Retry/DLQ có cần retention và quyền riêng không?
22. Dùng `SELECT *` rồi chỉ gửi một field downstream có tự xóa raw copy ở app không?
23. Khi purpose kết thúc, có cần xét client caches, topics, exports và backups không?
24. Field mới trong DTO/event có cần review purpose và recipients không?
25. Có thể tuyên bố đã QA chuyên môn chỉ vì Markdown đã được ghi và readback PASS không?

**Đáp án:** Câu 1–3, 5, 7, 11–14, 17, 19, 20, 22 và 25 là **không**. Các câu 4, 6, 8–10, 15, 16, 18, 21, 23 và 24 là **có**. Mọi câu cần được hiểu trong bối cảnh **business action, field purpose, client trust, contract, authorization, recipients và lifecycle**.

## Ghi nhớ

**Minimize request fields là giảm dữ liệu ngay từ hợp đồng và thời điểm thu thập**, không phải nhận full hồ sơ rồi mask hoặc bỏ cột sau. Với mỗi API/command/message, bắt đầu từ **business action và processing purpose**, lập **field-to-purpose matrix**, phân loại required/optional/forbidden/server-derived, sau đó dùng **task-specific DTO, strict schema allowlist, bounded input và explicit mapping**. Không tin client tự đặt `actor/tenant/role/classification/retention`; server phải resolve từ nguồn có thẩm quyền và kiểm **tenant, resource, relationship, purpose và action**. Áp dụng cho **REST, GraphQL, gRPC, URL/query/headers, multipart, Kafka/outbox/CDC, retry/DLQ, webhook và AI tools**, không chỉ root JSON. Một field lạ bị ignore vẫn có thể xuất hiện ở logs, proxies hoặc historical queues; vì thế cần **no-raw logging, purpose-specific events, approved recipients, retention, copy inventory và restore/replay controls**. Trong thay đổi schema, hãy theo dõi client versions và contract drift; với test, dùng **positive business cases, over-posting negatives, synthetic canary và cross-sink verification**. Khi phát hiện thu hoặc phát tán field thừa, **chặn đường ghi mới nhưng tiếp tục đối soát bản đã tạo**, báo `VERIFIED/PENDING/UNKNOWN` đúng scope. Mục tiêu cuối cùng là **API và message mang vừa đủ dữ liệu để hoàn thành tác vụ được phép, không tạo thêm bản sao hoặc quyền xử lý vượt mục đích cần thiết**.
