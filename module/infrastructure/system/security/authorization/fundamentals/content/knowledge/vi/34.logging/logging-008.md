# Correlation ID: Liên kết quyết định phân quyền xuyên request, service và sự kiện

Một người dùng gửi yêu cầu `POST /reports/R42/export`. API Gateway xác thực phiên và chuyển request cho Report Service; service hỏi PDP xem user có quyền `report:export` trong tenant `alpha`; PIP lấy ownership/ACL; Report Service tạo job; Export Worker đọc từng bản ghi, tạo file và phát sự kiện `ExportCompleted`. Nếu người dùng báo “Tôi đã bấm Export nhưng bị từ chối” hoặc “Tại sao lại có file xuất ngoài quyền?”, người vận hành phải nối được **yêu cầu ban đầu, quyết định authorization, dữ liệu đã truy cập và kết quả thực thi** — dù chúng xuất hiện ở nhiều service và thời điểm khác nhau.

**Correlation ID** là một định danh giúp các thành phần liên kết những log/audit/events **cùng thuộc một luồng nghiệp vụ hoặc chuỗi xử lý**. Nó trả lời câu hỏi **“những bản ghi nào cần được xem cùng nhau?”**, chứ **không** trả lời **“ai được phép làm gì?”**. Một correlation ID hợp lệ không phải token, permission, chữ ký, grant, session, chứng cứ ownership hay bảo đảm giao dịch đã commit.

Bài thuộc chương **Logging** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Mục tiêu module là nắm phân quyền theo **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, thực hành RBAC/ABAC, object-level và tenant isolation, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. Bài này tập trung cách thiết kế, truyền, sử dụng và bảo vệ Correlation ID để **quan sát hành vi authorization an toàn**, không biến hệ thống log thành đường vượt quyền hoặc lộ dữ liệu.

Ví dụ chủ yếu dùng TypeScript/Node.js, HTTP, một service PDP và message queue; nguyên tắc tương tự áp dụng cho Java, Go, .NET, Python, gRPC, GraphQL, Kafka, RabbitMQ và các hệ thống log phân tán. Tên header và mã ví dụ cần được điều chỉnh theo hạ tầng thực; bài không yêu cầu mọi sản phẩm phải chọn cùng một chuẩn ID nội bộ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Correlation ID, phạm vi tương quan và **vì sao ID không phải bằng chứng authorization**.
2. Phân biệt **correlation ID, request ID, trace ID, span ID, decision ID, command/job ID, business transaction ID và idempotency key**.
3. Thiết kế cách tạo/validate/truyền ID qua gateway, API, domain service, PDP/PIP, DB, message broker, worker và callback bên ngoài.
4. Gắn quyết định **Permit/Deny/Indeterminate/StepUpRequired** với actor, action, resource, tenant, policy version, thời điểm và outcome trong audit — không lẫn các luồng của người/tenant khác.
5. Sử dụng structured logging, context propagation, OpenTelemetry/W3C Trace Context khi phù hợp và xử lý async context trong Node.js.
6. Ngăn **spoofing, correlation collision, log injection, cross-tenant log leakage, header abuse, PII/secrets in IDs** và hiểu giới hạn của trace sampling.
7. Viết kiểm thử cho HTTP, gRPC, queue, retry, DLQ, fan-out/fan-in, worker, log storage và hệ thống hỗ trợ khách hàng.

## 2. Correlation ID là gì?

Một correlation ID có thể là chuỗi opaque do hệ thống tạo, ví dụ `corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb`. Các service đưa giá trị đó vào event/log của cùng chuỗi xử lý để sau này lọc:

```text
correlationId=corr-2f694...  API Gateway: token verified
correlationId=corr-2f694...  Report API: report:export requested
correlationId=corr-2f694...  PDP: Deny / object ACL mismatch
correlationId=corr-2f694...  Report API: export not enqueued
correlationId=corr-2f694...  HTTP: public 404 / no data returned
```

Khi quyền hợp lệ và job được enqueue, cùng correlation ID có thể nối tiếp trong job status và worker audit. **Không bắt buộc một ID tồn tại vĩnh viễn**: với workflow dài, có thể dùng parent/child correlation hoặc một business transaction ID riêng; điều cần là **hợp đồng xác định mối quan hệ và nguồn tin cậy**.

### Những điều Correlation ID *không* chứng minh

- **Không chứng minh người gọi đã đăng nhập.** User có thể đoán hoặc gửi một chuỗi giống correlation ID của người khác.
- **Không chứng minh quyền trên resource.** `correlationId` không thay `report:read@tenant`, ACL, owner hoặc field policy.
- **Không chứng minh tác vụ đã thành công.** Một request có thể được Accept, PDP Permit rồi DB conflict, hoặc worker lỗi.
- **Không chứng minh thứ tự thời gian tuyệt đối.** Log đến trễ, clock skew hoặc consumer xử lý ngoài thứ tự.
- **Không phải idempotency key.** Dùng lại correlation ID cho nhiều attempts không đồng nghĩa có thể retry side effect không giới hạn.
- **Không tự có tính toàn vẹn.** Caller có thể giả header nếu hệ thống không xác minh hoặc thay thế tại trust boundary.

**Bất biến bảo mật:** Log mang cùng correlation ID cần được điều tra chung **sau khi đã xác thực nguồn và phân loại event**, chứ không được xem cùng ID là “đã được cấp quyền bởi cùng một người”.

## 3. Phân biệt các loại ID liên quan

| Định danh | Scope thông thường | Mục đích | Không nên dùng thay |
|---|---|---|---|
| **Correlation ID** | Chuỗi xử lý/luồng nghiệp vụ nhiều hop, có thể qua queue | Liên kết audit/log/events | Credential, permission, idempotency |
| **Request ID** | Một request tại edge/service hoặc một lần xử lý | Hỗ trợ tra cứu response và log cho request cụ thể | Correlation của toàn saga nếu sinh mới mỗi hop |
| **Trace ID** | Một distributed trace theo tracing SDK | Nối spans để xem luồng thực thi và độ trễ | Bằng chứng authn hay business transaction |
| **Span ID** | Một đoạn thực thi thuộc trace | Ghi dependency và thời lượng riêng | Correlation cho toàn workflow |
| **Authorization decision ID** | Một lần PDP đánh giá trên actor/action/resource/context | Phân biệt các quyết định Permit/Deny khác nhau | Job ID hoặc request ID |
| **Command/Job ID** | Một tác vụ bất đồng bộ | Claim, retry, status và outcome | Quyền của actor trên job |
| **Business transaction ID** | Một lệnh thanh toán/xuất dữ liệu/workflow | Định danh nghiệp vụ, kiểm trạng thái | Correlation của mọi log nếu chứa dữ liệu bí mật |
| **Idempotency key** | Một logical operation/retry scope theo contract | Nhận ra request lặp và ngăn side effect kép | Correlation ID hay authentication |
| **Message ID** | Một thông điệp cụ thể do producer/broker phát | Dedup/điều tra delivery | Command ID, authority của user |
| **Audit event ID** | Một bản ghi audit riêng | Tính duy nhất, kiểm toàn vẹn, điều tra | Quyết định hoặc quyền nghiệp vụ |

**Các ID này có thể được liên kết nhưng không nên nhập nhằng ngữ nghĩa.** Một trace có thể chứa nhiều PDP decisions; một command có thể nhận nhiều delivery attempts; một business transaction tồn tại qua nhiều request/trace; một user có thể thử nhiều request với cùng một idempotency key nhưng payload khác — phải kiểm fingerprint và scope.

### Ba tình huống thường gặp

**Tình huống A — HTTP đơn giản:** Gateway sinh `requestId=req-101`, `correlationId=corr-11`; Report Service ghi các log với `corr-11`. Trace SDK có `traceId=abcdef...` và span của DB/PDP. Với luồng đơn giản, request ID và correlation ID có thể trùng **theo thiết kế rõ ràng**, nhưng vẫn phải phân biệt ý nghĩa khi thêm async.

**Tình huống B — Export bất đồng bộ:** API nhận request `req-101` rồi tạo job `J-77`; worker xử lý `req-worker-923` sau 20 phút, nhưng vẫn mang `correlationId=corr-11` và `jobId=J-77`. Nếu tracing không giữ một trace liên tục, dùng span links/parent reference theo SDK và correlation ID trong audit.

**Tình huống C — Hai lần xác nhận:** Một transfer `TX-87` được tạo, duyệt rồi execute bằng ba HTTP requests. Mỗi request có request ID riêng; tất cả có thể liên kết qua `transactionId=TX-87` và workflow correlation ID. **Mỗi approval có decision ID riêng**, không được kết luận mọi request đều Permit chỉ vì thuộc TX-87.

## 4. Mô hình end-to-end cho authorization

```mermaid
sequenceDiagram
    autonumber
    participant U as User Alice
    participant G as API Gateway
    participant R as Report Service / PEP
    participant P as PDP + PIP
    participant D as Database
    participant Q as Outbox / Broker
    participant W as Export Worker / PEP
    U->>G: POST /reports/R42/export
    G->>G: Verify credential, create trusted correlationId
    G->>R: Verified subject + correlation context
    R->>P: Decide Alice, report:export, R42, alpha
    P-->>R: Permit (decisionId=D-1)
    R->>D: Create job J-77 within actor/tenant scope
    D-->>Q: Durable outbox command J-77, correlationId
    R-->>U: 202 Accepted + public requestId
    Q-->>W: Delivery attempt 1 / J-77
    W->>P: Recheck authz for exact export job
    P-->>W: Permit (decisionId=D-2)
    W->>D: Read authorized rows and fields
    W->>D: Commit job outcome / file reference
    Note over G,W: Audit riêng cho each decision/outcome, join bằng correlationId + jobId
```

Một log dashboard có thể lọc theo correlation ID để tái dựng chuỗi, nhưng **không được bỏ qua** `actorId`, `tenantId`, `resourceId`, `action` và **kết quả ở từng hop**. Nếu `D-1=Permit` và `D-2=Deny` do role bị thu hồi, file **không** được xuất; log phải thể hiện sự thay đổi đúng thay vì báo “job đã được authorize từ lúc enqueue”.

### Nguồn sự thật ở từng hop

| Hop | ID cần ghi | Quyết định bảo mật vẫn phải thực hiện |
|---|---|---|
| Gateway | Correlation/request/trace, authenticated subject | Verify token/session, audience/issuer và route scope |
| Report Service | Correlation, actor, tenant, action, canonical resource | Service PEP kiểm object/tenant/field/permission |
| PDP/PIP | Correlation, decision ID, policy revision, sanitized reason | Evaluate trusted facts, deny/indeterminate |
| DB | Correlation/operation ID trong telemetry an toàn, transaction outcome | RLS/conditional SQL, tenant/owner/version |
| Outbox/broker | Correlation, command/job ID, message ID | Producer identity, ACL, integrity, payload scope |
| Worker | Correlation, attempt ID, job ID, new decision ID | Recheck current/granted authority và side effect |
| Download service | Correlation mới hoặc linked context, file/job ID | `export:download` và owner/tenant/expiry |

Việc giữ correlation ID qua nhiều hop **không đồng nghĩa truyền nguyên access token, policy input hoặc dữ liệu báo cáo** qua những hop đó. Nên chuyển metadata tối thiểu, trong khi subject/authorization facts được xác minh lại theo trust model.

## 5. W3C Trace Context khác Correlation ID như thế nào?

Chuẩn **W3C Trace Context** định nghĩa header `traceparent` (và `tracestate`) để mang thông tin distributed trace. Hình thức cơ bản của `traceparent`:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             │  │                                │                │
             │  └ trace-id 16 bytes (32 hex)    │                │
             version                             parent-id 8 bytes flags
```

Một `traceId` có thể dùng làm **khóa truy vấn quan sát** nếu hệ thống bảo đảm phạm vi riêng tư, nhưng nó **không mặc định là business correlation ID**. Distributed trace thường theo lifetime của một chuỗi spans; workflow async kéo dài hàng giờ, có nhánh độc lập, hoặc retry qua DLQ có thể cần một correlation ID nghiệp vụ ổn định hơn, hoặc **span links** thay vì giả tạo một parent trace lâu dài.

### Quy tắc thực tế với trace context

- Dùng **OpenTelemetry hoặc thư viện tracing đáng tin** để parse, tạo và propagate context; tránh tự cài parser `traceparent` nếu không cần.
- Incoming `traceparent` từ client bên ngoài là **untrusted metadata**: validate theo chuẩn, không xem là authenticated identity, không dùng làm khóa authorization và đặt giới hạn `tracestate`/baggage.
- Có thể **tiếp tục** trace được kiểm hợp lệ hoặc **khởi tạo trace mới** tại trust boundary theo chính sách; luôn phân biệt trace ID mà client có thể ảnh hưởng với correlation ID đáng tin phục vụ audit.
- **Sampling** có thể làm trace/span bị bỏ, nhưng không được làm mất các **security audit events bắt buộc**.
- Đừng thêm actor email, token, role, tenant secrets, số tài khoản hoặc nguyên policy input vào `baggage`/`tracestate` vì các header này có thể được propagate ra service khác hoặc nhà cung cấp.
- Một `spanId` có kích thước/scope khác `traceId`; không dùng `spanId` duy nhất để join toàn bộ export job.

### “Cùng trace” không đồng nghĩa “cùng principal”

Một service có thể dùng service principal để gọi worker, hoặc một approval được người thứ hai thực hiện trong cùng business workflow. Các spans có thể liên kết về mặt trace, nhưng **business actor/principal của từng decision phải được xác thực độc lập**. Đừng truyền `actorId` từ trace baggage như một claim có quyền: baggage không tự có cơ chế chống giả mạo.

## 6. Định nghĩa ranh giới tin cậy cho Correlation ID

Giả sử client gửi:

```http
POST /api/reports/R42/export
X-Correlation-ID: corr-admin-approve-2026
X-User-ID: user:admin
X-Tenant-ID: beta
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Không có header nào trong số đó tự chứng minh actor là admin hoặc tenant beta.** `X-Correlation-ID` cũng có thể trùng ID của yêu cầu khác hoặc chứa dữ liệu độc hại.

### Ba lựa chọn chính sách ingress

1. **Generate internal correlation ID mới ở edge** cho mọi request công khai. Giữ `clientCorrelationHint` riêng, đã validate, nếu cần hỗ trợ tra cứu; không dùng hint làm audit primary key.
2. **Chấp nhận ID từ trusted upstream** trong một kết nối đã xác thực/mTLS/proxy contract rõ ràng; phải strip/overwrite client-origin headers ở entry point và chống direct bypass.
3. **Continue validated external trace context** cho observability nếu muốn, nhưng sinh **trusted audit correlation ID** riêng hoặc gắn provenance rõ.

Với hệ thống nhiều tenant và API công khai, cách 1 thường đơn giản và giảm khả năng **collision/log injection/cross-tenant correlation** do client chủ động tạo ID. Một mô hình tin upstream nội bộ có thể hợp lệ nhưng cần **authenticated caller, header control, validation và giới hạn phạm vi**.

### Những bất biến nên được kiểm

```text
trustedCorrelationId được tạo hoặc accepted bởi boundary tin cậy
trustedCorrelationId không chứa actor/tenant/resource/secrets
trustedCorrelationId không được dùng làm quyền truy cập
user-provided correlation hint không được ghi đè trusted ID
actorId/tenantId/permissions lấy từ authn/PIP độc lập
mọi log event có source/service và actor provenance rõ
system/worker claims không được suy ra từ một log record có cùng ID
```

## 7. Tính chất mong muốn của một Correlation ID

| Tính chất | Vì sao cần | Cách đạt |
|---|---|---|
| **Độ duy nhất thực tế cao** | Giảm trùng giữa requests/workflows | CSPRNG UUIDv4 hoặc ID scheme có entropy đủ |
| **Opaque** | Tránh lộ identity và resource | Không dùng email, username, invoice, tenant làm ID |
| **Có định dạng/giới hạn độ dài** | Chống log injection, header abuse, index blowup | Validate, reject/regenerate tại ingress |
| **Không dự đoán để cấp quyền** | Biết ID không phải quyền | Luôn check actor/action/resource/tenant |
| **Bền qua các hop liên quan** | Tìm sự kiện end-to-end | Propagation explicit/async context |
| **Có provenance** | Biết ID do trusted ingress hay untrusted client cung cấp | Separate internal ID vs client hint |
| **Không phụ thuộc sampling** | Audit security không được biến mất | Separate durable audit pipeline |
| **Tương thích privacy/retention** | Tránh ID trở thành tracking key quá rộng | Giới hạn scope/TTL/access, không tái sử dụng xuyên mục đích |
| **Có thể tra cứu** | Hỗ trợ điều tra có quyền | Index và correlation với job/decision/outcome IDs |

### Tại sao không đặt `tenantId` trong Correlation ID?

ID `alpha-userAlice-reportR99` dễ debug nhưng trực tiếp rò những trường này vào header HTTP, CDN log, trace hoặc ticket hỗ trợ. Dùng chuỗi ngẫu nhiên, ghi subject/tenant/resource **ở các trường audit tách biệt có quyền đọc thích hợp**. ID được trả cho người dùng không cần giải mã thành tenant hay chính sách.

### UUIDv4, ULID và dạng tự thiết kế

UUIDv4 từ CSPRNG là lựa chọn dễ áp dụng. ULID/time-sortable identifiers có lợi cho sắp xếp nhưng có thể tiết lộ thông tin thời gian hoặc cần kiểm cách sinh ngẫu nhiên, collision/monotonic behavior. **Không có yêu cầu bảo mật bắt buộc phải chọn một định dạng**; điều quan trọng là semantics, độ duy nhất, chống injection và không dùng ID làm bearer secret. Tránh `Date.now()`, counter tăng dần hoặc user ID như một ID chịu trách nhiệm định danh audit duy nhất trên toàn hệ thống.

## 8. Thiết kế structured audit event cho authorization

Correlation ID chỉ là **khóa liên kết**, không thay nội dung audit. Với một lần quyết định phân quyền, event nên mô tả:

| Nhóm field | Ví dụ | Mục đích |
|---|---|---|
| Event identity | `eventId=audit-...`, `eventType=authorization.decision` | Phân biệt từng bản ghi |
| Correlation | `correlationId=corr-...`, `requestId=req-...`, `traceId=...` | Nối các hop liên quan |
| Origin | `service=report-api`, `callerService=gateway` | Biết ai thực sự phát event |
| Actor/principal | `actorId=user:alice`, `principalId=user:alice` | Ai yêu cầu, nhân danh ai |
| Scope | `tenantId=alpha`, `action=report:export` | Ranh giới/permission đang xét |
| Resource | `resourceType=report`, `resourceId=R42` | Đối tượng canonical được kiểm |
| Decision | `decisionId=dec-...`, `effect=Deny` | Một lần đánh giá cụ thể |
| Policy metadata | `policyVersion=reports-v6`, `reasonCode=OBJECT_ACL_DENY` | Giải thích nội bộ có kiểm soát |
| Outcome | `outcome=not_enqueued` hoặc `dbAffectedRows=0` | Phân biệt decision với thực thi |
| Time | UTC timestamp, duration tùy nhu cầu | Điều tra và so sánh sơ bộ |

```json
{
  "schemaVersion": 1,
  "eventId": "audit-10b11a77",
  "eventType": "authorization.decision",
  "timestamp": "2026-11-28T12:00:00.000Z",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8",
  "decisionId": "dec-4b036f7c",
  "service": "report-service",
  "callerService": "api-gateway",
  "actorId": "user:alice",
  "principalId": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v6",
  "effect": "Deny",
  "reasonCode": "OBJECT_ACL_DENY",
  "outcome": "not_enqueued"
}
```

Đây là **schema minh họa**. Không phải mọi event cần đầy đủ các trường. Resource ID, actor ID, tenant ID cũng có thể nhạy cảm: audit sink phải có RBAC/ABAC, tenant scoping, retention và có thể pseudonymization. Không vì cần join bằng correlation ID mà ghi raw JWT, OTP, password, signed URL, tài khoản ngân hàng, PIP response hoặc toàn bộ entity.

### Decision ID khác Correlation ID

```text
corr-11 / decision D1  API permission report:export    Permit
corr-11 / decision D2  Report R42 owner/tenant         Permit
corr-11 / decision D3  Worker recheck (role revoked)   Deny
corr-11 / outcome      Job rejected, no file generated
```

Nếu dashboard chỉ giữ `correlationId=corr-11, effect=Permit`, người xem có thể kết luận sai rằng export được phép hoàn tất. **Mỗi quyết định** phải có action/resource/context/decision ID riêng; cùng correlation ID không có nghĩa cùng quyền hay cùng hiệu lực.

### Decision khác commit

`authorization.decision/Permit` không chứng minh SQL commit: resource version, owner, policy hoặc worker state có thể đổi trước mutation. Nếu cần chứng cứ, ghi **operation outcome** riêng: `updated`, `conflict`, `not_enqueued`, `file_created`, `provider_pending`. Liên kết qua correlation/request/command IDs nhưng giữ nghĩa khác nhau.

## 9. Điều tra Deny, Indeterminate và Step-up bằng correlation

Một người dùng Alice cố đọc report R99 ngoài ACL:

```text
event1 corr-12 req-7 gateway.authn         success
event2 corr-12 req-7 report.authz.decide   Deny (object_acl)
event3 corr-12 req-7 report.http.outcome   404, no protected data
```

Client có thể chỉ nhận `404 Not Found` theo policy che existence. Nhân viên hỗ trợ có quyền xem audit biết decision Deny, nhưng **không mặc định được tiết lộ owner, tenant hoặc biểu thức policy** cho người hỏi. Correlation giúp tra cứu, không biến audit thành public API.

Khi PIP/PDP lỗi:

```text
event1 corr-13 req-8 gateway.authn         success
event2 corr-13 req-8 report.pdp.request    timeout
event3 corr-13 req-8 report.authz.decide   Indeterminate
event4 corr-13 req-8 report.http.outcome   503, no side effect
```

**Indeterminate phải fail closed** dù có cùng correlation với một request đã qua gateway. Không sửa lỗi bằng cách trả Permit từ cache quá hạn. Event nội bộ nên phân biệt `PIP_TIMEOUT` với `OBJECT_ACL_DENY` để vận hành tìm đúng nguyên nhân.

### Step-up tạo request mới

Challenge MFA có thể dùng `requestId` mới và correlation ID mới liên kết workflow. Không được mặc định “cùng correlation ⇒ cùng session đã MFA”: server phải kiểm **fresh assurance** từ nguồn tin cậy trên actor/action/resource/tenant tại từng quyết định.

### Hai người duyệt cùng một transaction

```text
businessTransactionId=TX-87
  corr-maker-1   actor=An          create: Permit
  corr-checker-2 actor=Mai         approve: Permit
  corr-worker-3  actor=svc:worker  execute: Permit
```

Một root correlation ID hoặc `linkedCorrelationIds` có thể gắn các bước, nhưng không được đổi actor Mai thành An hoặc coi service identity là approval của Mai. **Actor/principal/authority của từng hành động phải được xác minh riêng**.

## 10. TypeScript: Tạo và kiểm ID an toàn

Ví dụ Node.js:

```ts
import { randomUUID } from "node:crypto";

function newCorrelationId(): string {
  return "corr-" + randomUUID();
}

function newRequestId(): string {
  return "req-" + randomUUID();
}

function newDecisionId(): string {
  return "dec-" + randomUUID();
}

// Chỉ dành cho định dạng corr-UUIDv4 của bài này.
const CORRELATION_ID_PATTERN =
  /^corr-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function isValidCorrelationId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length <= 64 &&
    CORRELATION_ID_PATTERN.test(value);
}
```

Regex này **không áp cho W3C trace ID** hay ULID. `randomUUID()` dùng cơ chế sinh ID ngẫu nhiên mạnh của Node.js theo contract. Nó giảm collision nhưng **không biến ID thành bearer credential**.

### Sai: Tạo ID từ thông tin người dùng

```ts
// SAI: lộ email/IP, có thể trùng và dễ bị định dạng không an toàn.
const correlationId =
  req.ip + "-" + req.user.email + "-" + Date.now();
```

ID mang identity/resource trong header dễ lọt vào CDN, analytics, ticket hoặc log viewer không đủ quyền. Dùng random opaque ID, rồi lưu actor/tenant/resource ở **các trường audit riêng có phân quyền**.

## 11. TypeScript: Middleware ở public ingress

Tại public ingress, **đừng echo nguyên header `X-Correlation-ID` do client gửi**. Cách đơn giản nhất là sinh internal correlation ID mới và request ID mới.

```ts
import type {
  Request, Response, NextFunction, RequestHandler,
} from "express";

interface CorrelationContext {
  correlationId: string;
  requestId: string;
  serviceName: string;
  actorId?: string; // chỉ gắn sau authn
  tenantId?: string; // chỉ gắn sau tenant validation
}

type RequestWithCorrelation = Request & {
  trustedCorrelation?: CorrelationContext;
};

const correlationAtPublicIngress: RequestHandler = (
  req: Request,
  res: Response,
  next: NextFunction,
) => {
  const ctx: CorrelationContext = {
    correlationId: newCorrelationId(),
    requestId: newRequestId(),
    serviceName: "report-api",
  };
  (req as RequestWithCorrelation).trustedCorrelation = ctx;

  // Trả requestId opaque cho hỗ trợ; không cần lộ internal context.
  res.setHeader("X-Request-Id", ctx.requestId);
  next();
};

// app.use(correlationAtPublicIngress);
// app.use(trustedAuthenticationMiddleware);
```

`trustedAuthenticationMiddleware` phải xác thực credential và xác minh active tenant trước khi gắn actor/tenant. Không đặt `ctx.actorId = req.body.userId` hoặc `ctx.tenantId = req.headers["x-tenant"]`.

### Khi nhận từ gateway nội bộ đã được xác thực

```ts
type TrustedPeer = Readonly<{
  serviceIdentity: string; // từ mTLS/workload authn đã verify
  accepted: boolean;
}>;

const ALLOWED_PROPAGATORS = new Set([
  "api-gateway",
  "report-api",
  "export-worker",
]);

function deriveInternalCorrelationId(
  peer: TrustedPeer,
  candidate: unknown,
): { correlationId: string; provenance: string } {
  if (peer.accepted &&
      ALLOWED_PROPAGATORS.has(peer.serviceIdentity) &&
      isValidCorrelationId(candidate)) {
    return {
      correlationId: candidate,
      provenance: "authenticated_upstream",
    };
  }
  return {
    correlationId: newCorrelationId(),
    provenance: "generated_here",
  };
}
```

**Ranh giới quan trọng:** `peer.accepted` không được lấy từ header `X-Internal: true` hoặc payload; nó đến từ xác thực workload thực. Edge cần strip/overwrite headers client gửi và chặn direct bypass. Khi ID không hợp lệ, có thể regenerate rồi ghi `invalid_correlation_context` hoặc reject theo **hợp đồng của endpoint nội bộ**; không dùng chuỗi sai format làm log key.

## 12. TypeScript: AsyncLocalStorage trong một process

`AsyncLocalStorage` giúp logger truy cập context trong một async execution chain của Node.js mà không cần chuyển ID qua mọi hàm. Nó **không tự đi qua** process, network, gRPC, broker hoặc worker khác.

```ts
import { AsyncLocalStorage } from "node:async_hooks";
import type { RequestHandler } from "express";

const correlationScope =
  new AsyncLocalStorage<CorrelationContext>();

const bindCorrelationScope: RequestHandler = (req, _res, next) => {
  const ctx = (req as RequestWithCorrelation).trustedCorrelation;
  if (!ctx) {
    return next(new Error("missing_trusted_correlation_context"));
  }
  correlationScope.run(ctx, () => next());
};

function currentCorrelation(): CorrelationContext | undefined {
  return correlationScope.getStore();
}

// app.use(correlationAtPublicIngress);
// app.use(bindCorrelationScope);
// app.use(trustedAuthenticationMiddleware);
// app.use(routes);
```

Sau khi authn hoàn tất, nên tạo **context mới bất biến** (đã có actor/tenant verified) và chạy use case trong `correlationScope.run(updated, ...)`, hoặc chuyển context rõ ràng vào use case. Không sửa global variable chung, không tin baggage hoặc log labels làm identity.

### Giới hạn của async context

Một callback bên ngoài, timer độc lập, worker thread, process khác hoặc queue consumer có thể không kế thừa context đúng. Cần kiểm runtime/library và dùng API bind/AsyncResource khi phù hợp. Với queue, đọc **trusted message metadata/job store**, tạo scope mới cho mỗi delivery, không mượn context từ request trước. Khi missing context, logger có thể ghi `correlationMissing=true`/generate ID mới **nhưng không dùng actor/tenant cũ làm fallback**.

## 13. Truyền ID qua HTTP, gRPC và service-to-service

Một **propagation contract** cần xác định header/metadata nào được dùng, service nào được phép phát ID, cách xác thực caller, validation/sanitize, cách xử lý thiếu/sai ID và những dữ liệu không được truyền cùng. Không có contract này, `X-Correlation-ID` chỉ là một header tự do.

### HTTP client nội bộ

```ts
type TrustedDownstream = "document-service" | "policy-service";

const endpoints: Readonly<Record<TrustedDownstream, string>> = {
  "document-service": "https://document-service.internal.example.test",
  "policy-service": "https://policy-service.internal.example.test",
};

async function callDocumentMetadata(
  service: TrustedDownstream,
  reportId: string,
  ctx: CorrelationContext,
  workloadToken: string,
): Promise<Response> {
  if (service !== "document-service")
    throw new Error("unexpected_downstream");

  // URL cố định theo allowlist, không lấy arbitrary URL từ client.
  const url = endpoints[service] + "/internal/reports/" +
    encodeURIComponent(reportId) + "/metadata";

  return fetch(url, {
    method: "GET",
    headers: {
      "X-Correlation-ID": ctx.correlationId,
      "X-Request-Id": ctx.requestId,
      Authorization: "Bearer " + workloadToken,
    },
    redirect: "error",
  });
}
```

`workloadToken` phải do authority đáng tin cấp, đúng downstream audience/scope, được bảo vệ và có TTL phù hợp. Document Service còn phải kiểm **user/delegation grant và resource authorization** riêng. Không forward access token người dùng sang mọi service chỉ để giữ correlation, và không xem việc có correlation header là chứng minh caller đáng tin.

### gRPC metadata

```text
RPC: DocumentService.ReadReport
metadata:
  x-correlation-id: corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
workload identity: verified separately (mTLS/token)
business authority: user/grant + action + resource + tenant checked separately
```

gRPC interceptors có thể validate correlation metadata và tạo context mới. **mTLS xác thực service không thay business authorization**, còn raw trace baggage/header không chứng minh actor/tenant. Nếu RPC gọi từ service chưa được phép, trả lỗi an toàn, không dùng ID để vượt guard.

### Public response: Request ID hay Correlation ID?

Client thường chỉ cần `X-Request-Id` opaque để gửi support. Internal correlation ID có thể giữ riêng nếu workflow nối nhiều users/tenants. Nếu trả correlation ID ra public, mọi API tra cứu logs/jobs vẫn phải **authorize người xem**. Không trả audit data chỉ vì client biết một ID dài và khó đoán.

## 14. Structured logging theo field allowlist

Log dạng JSON có các field ổn định dễ join hơn nối chuỗi:

```ts
type SafeLogLevel = "info" | "warn" | "error";

type SafeLogEvent = Readonly<{
  eventType: string;
  correlationId: string;
  requestId?: string;
  service: string;
  action?: string;
  resourceType?: string;
  decisionId?: string;
  result?: "accepted" | "rejected" | "conflict" | "applied";
  reasonCode?: string; // server-side allowlist, internal only
  jobId?: string;
  attempt?: number;
}>;

interface StructuredLogger {
  emit(level: SafeLogLevel, event: SafeLogEvent): void;
}

function logOperation(
  logger: StructuredLogger,
  ctx: CorrelationContext,
  action: string,
  result: SafeLogEvent["result"],
): void {
  logger.emit("info", {
    eventType: "authorization.operation",
    correlationId: ctx.correlationId,
    requestId: ctx.requestId,
    service: ctx.serviceName,
    action, result,
  });
}
```

Đây là contract minh họa: implementation thật phải có schema runtime, escaping, transport, redaction, retention, RBAC/ABAC trên log và bảo vệ tính toàn vẹn theo mục đích. **Không serialize raw `req`/`err`/`headers`/`policyInput`** vào shared logs.

```ts
// SAI: dữ liệu client có thể chứa newline, token, PII, policy internals.
logger.error({
  correlationId: req.headers["x-correlation-id"],
  request: req,
  authorizationDecision: rawPdpResponse,
  error,
});

// SAI: nối chuỗi từ user input vào log, dễ log injection.
console.log("corr=" + req.headers["x-correlation-id"] +
  " user=" + req.query.email);
```

Một log chứa `Permit` không phải entitlement store. PDP/PIP/service PEP quyết định dựa trên actor/action/resource/context hiện hành. **Không lấy dòng log có cùng correlation ID làm proof thực thi một action khác**.

## 15. Service PEP: Correlation đi cùng decision, không quyết định quyền

Ví dụ service đọc report. Code tập trung phân biệt event identifiers và policy semantics:

```ts
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; policyVersion: string; reasonCode: string }
  | { effect: "Indeterminate"; reasonCode: string };

type VerifiedSecurityContext = Readonly<{
  correlationId: string;
  requestId: string;
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
}>;

type ReportRecord = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  readableByIds: readonly string[];
  title: string;
  classification: "internal" | "restricted";
}>;

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  tenantMemberships: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly string[]>>;
  clearance: "internal" | "restricted";
}>;

function decideRead(
  subject: SubjectFacts,
  report: ReportRecord,
  ctx: VerifiedSecurityContext,
): Decision {
  if (!subject.id || !report.id || !ctx.actorId || !ctx.tenantId ||
      !report.tenantId || !report.ownerId ||
      !Array.isArray(subject.tenantMemberships) ||
      !Array.isArray(report.readableByIds) ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return { effect: "Indeterminate", reasonCode: "MISSING_FACTS" };

  if (!ctx.sessionValid || !subject.active ||
      ctx.actorId !== subject.id ||
      report.tenantId !== ctx.tenantId ||
      !subject.tenantMemberships.includes(ctx.tenantId))
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "IDENTITY_OR_TENANT_DENY",
    };

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return { effect: "Indeterminate", reasonCode: "PIP_MISSING_PERMS" };
  if (!permissions.includes("report:read"))
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "MISSING_REPORT_READ",
    };

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "CLASSIFICATION_DENY",
    };

  const canRead = report.ownerId === subject.id ||
    report.readableByIds.includes(subject.id);
  return canRead
    ? { effect: "Permit", policyVersion: "reports-v6" }
    : {
        effect: "Deny", policyVersion: "reports-v6",
        reasonCode: "OBJECT_ACL_DENY",
      };
}

interface AuthorizationAudit {
  write(event: {
    eventId: string;
    correlationId: string;
    requestId: string;
    decisionId: string;
    actorId: string;
    tenantId: string;
    action: "report:read";
    resourceId: string;
    effect: Decision["effect"];
    policyVersion?: string;
    reasonCode?: string;
  }): Promise<void>;
}

type ReadOutcome =
  | { kind: "ok"; data: { id: string; title: string } }
  | { kind: "not_found_or_denied" }
  | { kind: "unavailable" };
```

### Use case giữ audit độc lập với response

```ts
async function readReportAuthorized(
  ctx: VerifiedSecurityContext,
  reportId: string,
  deps: {
    pip: { loadCurrent(id: string): Promise<SubjectFacts | null> };
    store: {
      getWithinTenant(id: string, tenantId: string):
        Promise<ReportRecord | null>;
    };
    audit: AuthorizationAudit;
  },
): Promise<ReadOutcome> {
  if (!ctx.sessionValid || !/^R[0-9]{1,12}$/.test(reportId))
    return { kind: "not_found_or_denied" };

  let subject: SubjectFacts | null;
  let report: ReportRecord | null;
  try {
    [subject, report] = await Promise.all([
      deps.pip.loadCurrent(ctx.actorId),
      deps.store.getWithinTenant(reportId, ctx.tenantId),
    ]);
  } catch {
    return { kind: "unavailable" }; // Fail closed.
  }
  if (!subject || !report)
    return { kind: "not_found_or_denied" };

  const decision = decideRead(subject, report, ctx);
  try {
    await deps.audit.write({
      eventId: "audit-" + randomUUID(),
      correlationId: ctx.correlationId,
      requestId: ctx.requestId,
      decisionId: newDecisionId(),
      actorId: ctx.actorId,
      tenantId: ctx.tenantId,
      action: "report:read",
      resourceId: report.id,
      effect: decision.effect,
      policyVersion: "policyVersion" in decision
        ? decision.policyVersion : undefined,
      reasonCode: "reasonCode" in decision
        ? decision.reasonCode : undefined,
    });
  } catch {
    // Ví dụ audit bắt buộc trước khi trả dữ liệu nhạy cảm.
    return { kind: "unavailable" };
  }

  if (decision.effect === "Indeterminate")
    return { kind: "unavailable" };
  if (decision.effect !== "Permit")
    return { kind: "not_found_or_denied" };

  return { kind: "ok", data: { id: report.id, title: report.title } };
}
```

**Giới hạn ví dụ:** `VerifiedSecurityContext` chỉ từ authn/tenant validation đáng tin, không ép kiểu từ body. `ReportRecord` cần validation runtime và field obligations, resource lookup cần query tenant-bound; audit sink phải có retention/integrity/access controls. `Permit` được audit độc lập với HTTP response outcome — quyết định không chứng minh client đã nhận bytes hoặc database đã commit. Những nhánh trả sớm khi token/request sai hoặc object chưa resolve **chưa ghi event trong mã mẫu**; ở ứng dụng thật, ingress/lookup layer cần ghi sự kiện được phân loại an toàn cùng correlation ID để không có khoảng trống điều tra, tránh log một candidate resource ID chưa chuẩn hóa như object canonical đã xác minh.

## 16. Correlation khi thao tác DB và commit thất bại

Trong mutation có thể xảy ra:

```text
PDP decision   = Permit
SQL UPDATE     = 0 rows (owner/status/version changed)
HTTP outcome   = 409 Conflict
Outbox event   = none
```

Event outcome cần độc lập với decision:

```json
{
  "eventType": "report.update_outcome",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8",
  "operationId": "op-77",
  "decisionId": "dec-88",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "outcome": "conflict",
  "affectedRows": 0
}
```

### PostgreSQL transaction-scoped metadata

```sql
BEGIN;
-- Giá trị :trustedCorrelationId từ server, bind qua parameterized query.
SELECT set_config(
  'app.audit_correlation_id', :trustedCorrelationId, true
);
-- Query/mutation có đủ tenant/owner/status/version predicate.
COMMIT;
```

`set_config(..., true)` giới hạn setting trong transaction, giúp tránh context tràn qua DB connection pool. Nhưng **custom GUC có thể bị một session SQL đặt**, không phải bằng chứng actor/cấp quyền. Không dùng `app.audit_correlation_id` để bypass RLS; muốn kiểm actor/tenant phải có trusted authz context và predicates. Test pool reuse giữa alpha/beta, rollback và concurrency.

## 17. Correlation cho async job, outbox và queue

Một export job chạy nhiều phút sau HTTP request. Command mang **metadata correlation** và các ID độc lập:

```json
{
  "schemaVersion": 1,
  "eventType": "ExportRequested",
  "messageId": "msg-1001",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "causationId": "cmd-77",
  "jobId": "J-77",
  "tenantId": "alpha",
  "resourceId": "R42",
  "issuedBy": "report-service"
}
```

JSON này **không phải authorization proof**: một attacker có thể giả `issuedBy`, `tenantId` hay `correlationId` nếu publish message không được kiểm. Broker ACL/workload identity phải chặn producer giả; consumer nên load authoritative intent/job store, kiểm source/proof/actor/tenant, reauthorize theo policy và thực thi idempotently.

### Transactional outbox

```text
DB transaction:
  PEP cho phép tạo job
  INSERT job J-77 (actor/tenant/resource binding đáng tin)
  INSERT outbox ExportRequested (correlationId, commandId, jobId)
  COMMIT

Outbox publisher:
  publish message đã commit, có thể delivery trùng

Worker:
  verify producer + load job authoritative
  create attemptId và async context riêng
  recheck authorization → process idempotently
  audit decision/outcome cùng correlationId + jobId + attemptId
```

Correlation ID cho biết các attempts cùng một workflow, **không ngăn double execution**. Cần inbox/dedup, idempotency, conditional state transition và outbox/event handling đúng.

### Worker scope minh họa

```ts
type TrustedJob = Readonly<{
  jobId: string;
  correlationId: string;
  tenantId: string;
  requestedById: string;
  reportId: string;
  status: "queued" | "running" | "done" | "rejected";
}>;

async function consumeExportJob(
  candidate: { jobId: unknown },
  deps: {
    producerVerified: boolean;
    loadAuthoritativeJob(id: string): Promise<TrustedJob | null>;
    authorizeAndRun(job: TrustedJob, attemptId: string): Promise<void>;
  },
): Promise<void> {
  if (!deps.producerVerified)
    throw new Error("untrusted_producer");
  if (typeof candidate.jobId !== "string")
    throw new Error("invalid_job_id");

  const job = await deps.loadAuthoritativeJob(candidate.jobId);
  if (!job || !isValidCorrelationId(job.correlationId))
    throw new Error("job_invalid_or_missing");

  const attemptId = "attempt-" + randomUUID();
  await correlationScope.run({
    correlationId: job.correlationId,
    requestId: "worker-" + randomUUID(),
    serviceName: "export-worker",
  }, () => deps.authorizeAndRun(job, attemptId));
}
```

`authorizeAndRun` là interface yêu cầu kiểm current authority/grant, permission `report:export`, đúng tenant/object, idempotency và side effect; code trên **không tự thực thi authorization**. Worker không được lấy `requestedById` trong message rồi mặc định actor còn quyền; job store là một dữ kiện nguồn, không phải session đang active. Giới hạn DLQ/log payload vì có thể chứa PII và secrets.

## 18. Retry, replay, fan-out và fan-in: Correlation không phải causation

Một **workflow** có thể có một correlation ID chung, nhưng các nhánh tạo **events nguyên nhân** khác nhau. Cần phân biệt:

- **Correlation:** Bản ghi thuộc luồng nghiệp vụ nào?
- **Causation:** Event/command nào **trực tiếp dẫn tới** event/operation hiện tại?
- **Attempt:** Đây là lần xử lý thứ mấy?
- **Outcome:** Lần xử lý này có side effect/commit không?

```text
Root request (corr-11, req-1)
  └── command cmd-77 (causation=req-1)
        ├── message msg-1
        │     ├── worker attempt A1 (timeout, no confirmed result)
        │     └── worker attempt A2 (reconcile, applied)
        ├── event FileCreated (causation=cmd-77)
        │     ├── EmailNotification (causation=FileCreated)
        │     └── AuditArchive (causation=FileCreated)
        └── status GET (req-2, có thể corr-12, linkedJob=J-77)
```

Không cần giữ cùng request ID trong mỗi delivery; nếu vậy sẽ mất khả năng phân biệt attempts. Một event audit có thể ghi:

```json
{
  "eventType": "export.worker_attempt",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "jobId": "J-77",
  "messageId": "msg-1001",
  "causationId": "cmd-77",
  "attemptId": "attempt-A2",
  "attemptNumber": 2,
  "effect": "Permit",
  "outcome": "file_created"
}
```

### Retry sau khi một quyền bị thu hồi

```text
T1 Job J-77 được enqueue; service PEP Permit tại ingress.
T2 Admin thu hồi quyền report:export của actor.
T3 Worker nhận lần 1: current-authority PDP Deny.
T4 Operator replay DLQ hoặc broker redeliver.
T5 Worker nhận lần 2: vẫn phải đánh giá lại quyền theo contract.
```

Khi operator xem các events cùng correlation ID, thấy cả Permit ở T1 lẫn Deny ở T3/T5. **Không dùng quyết định Permit cũ để override Deny mới**. Replay không tạo quyền mới; quyền `queue:replay` của operator không phải `report:export` trên dữ liệu.

### Fan-out sang nhiều services

Một API có thể phát ra 3 tác vụ: lập file, gửi email, cập nhật analytics. Chúng có thể dùng correlation ID chung nhưng **mỗi action ở consumer có policy riêng**. `FileCreated` không tự cho Notification Service gửi nội dung restricted cho bất kỳ email, cũng không cho analytics đọc toàn bộ dữ liệu cá nhân.

### Fan-in từ nhiều nguồn

Một aggregate job kết hợp nhiều dữ liệu có thể có nhiều `causationIds`/`linkedCorrelationIds`. Nếu nguồn là **nhiều tenant**, không đơn giản gộp mọi log dưới ID rồi hiển thị chung cho tenant viewer. Thiết kế phải gắn tenant/object scopes cho **từng event** và kiểm aggregation policy; khi cần, dùng một correlation ID cấp system không xuất ra tenant log viewer, kèm linked IDs trong kho audit được bảo vệ.

## 19. Correlation ID không thay idempotency, signature hay authorization grant

Một lệnh chuyển tiền có thể có:

```text
correlationId    corr-11   dùng tìm logs của workflow
transactionId    TX-87     giao dịch nghiệp vụ
idempotencyKey   idem-42   ngăn cùng logical request chạy hai lần
messageId        msg-77    một message được broker delivery
attemptId        att-2     lần worker thực thi thứ hai
decisionId       dec-3     policy quyết định lần execution
```

Nếu dùng `correlationId=corr-11` làm idempotency key, các bước khác nhau trong cùng workflow có thể bị **nhầm là duplicate**; nếu tạo correlation ID mới mỗi retry rồi dùng làm idempotency key, transfer có thể bị **thực hiện hai lần**.

### Idempotency cần scope và fingerprint riêng

Một idempotency store nên bind key theo actor/principal hoặc authority, tenant, action, resource/transaction, payload fingerprint và expiry. Khi cùng key được gửi với target/số tiền khác, phải reject/conflict, **không lấy correlation ID giống nhau làm căn cứ xác nhận chúng cùng giao dịch**.

```text
POST transfer TX-87, idem=idem-42, target=BEN-42, amount=150M
  → accepted, stored fingerprint H1

POST transfer TX-87, idem=idem-42, target=BEN-99, amount=150M
  → conflict, not an authorized retry
```

### Signature/authorization proof phải độc lập

Kể cả có ID khó đoán, một request `GET /audit?correlationId=...` vẫn phải require `audit:read`, tenant scope và data classification. Một opaque correlation ID **không phải signed proof**; có thể bị copy từ response, screenshot, ticket, logs hoặc URL. Không dùng nó làm “mật khẩu tạm” cho file download hay report view.

## 20. Privacy và logging access control khi join dữ liệu

Khả năng join là lợi ích và cũng là rủi ro: correlation ID giúp thấy **cả một chuỗi hành động**, có thể bao gồm thông tin nhiều user, hệ thống hoặc tenant.

| Dữ liệu trong audit/log | Rủi ro nếu người xem không đủ quyền | Biện pháp |
|---|---|---|
| `correlationId` | Dùng làm khóa truy vấn toàn workflow ngoài scope | Query API có RBAC/ABAC, không public |
| `actorId`/`tenantId` | Theo dõi nhân viên/khách hàng | Phân quyền theo tenant, retention |
| `resourceId` | Đoán dự án, hợp đồng hoặc báo cáo | Chỉ đọc trong scope, pseudonymization khi cần |
| `reasonCode` | Suy policy nội bộ hoặc lỗ hổng | Audit nội bộ có phân quyền, public response chung |
| `traceparent/tracestate` | Tracking/metadata chia sẻ với đối tác | Giới hạn propagation, không mang PII/secrets |
| `jobId`/`paymentId` | Truy cập status/file/trạng thái giao dịch | Mọi endpoint status có object authorization |
| Full exception/body | Token, PII, SQL, dữ liệu report | Schema allowlist, redaction trước export |

### Những nơi một ID có thể xuất hiện ngoài dự kiến

- Browser DevTools, network logs, HAR file, customer-support ticket.
- Access logs của gateway, reverse proxy, CDN và load balancer.
- Tracing/Apm provider và error tracking SDK.
- Message headers, DLQ và event archive.
- SQL query comments, database logs và backup của log store.
- Email notification hoặc file metadata nếu developer truyền cả context.

Vì thế **không mã hóa tên khách hàng/tenant/resource trong correlation ID**. Nếu trả ID cho user, hãy coi nó là public và vẫn cần authorization trên mọi hệ thống tra cứu.

### Sampling và độ bền audit

OpenTelemetry spans/logs dùng để quan sát hiệu năng thường có sampling, retention ngắn và có thể bị mất khi collector gặp lỗi. **Security audit bắt buộc không được phụ thuộc duy nhất vào sampled tracing.** Với action rủi ro cao, nên có audit pipeline/durable outbox đúng contract, event IDs độc lập và khả năng reconcile decision/outcome. Correlation ID được ghi ở cả hai giúp join, nhưng **dữ liệu thiếu do sampling không chứng minh action chưa từng xảy ra**.

### Log integrity và provenance

Người dùng có thể tự chọn header trùng correlation ID, worker có thể bị compromise, logger có thể drop hoặc retry event. Nếu audit dùng cho điều tra/tuân thủ, cần kiểm **nguồn phát event**, clock/sequence, event ID, quyền ghi bất biến hoặc append-only, retention và kiểm truy cập. Correlation ID giúp truy tìm nhưng **không chống sửa log**. Một audit hệ thống mạnh có thể bổ sung signing/hash chaining hoặc storage controls theo mức rủi ro.

## 21. Error handling, HTTP codes và tránh biến ID thành oracle

Khi service Deny một object, client có thể nhận:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
X-Request-Id: req-76a8c3ab-7955-4a57-8c62-9db3449c43b8
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/not-found",
  "title": "Not found",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên.",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8"
}
```

Trong audit, event có thể ghi `Deny/OBJECT_ACL_DENY` cùng correlation ID. **Không trả nguyên reasonCode, policy expression, owner hoặc tenant vào error response**. `X-Request-Id` chỉ giúp hỗ trợ tra cứu; biết request ID không được cấp quyền đọc audit.

### Một lỗi nguy hiểm khác: Echo raw correlation header

```ts
// SAI: client tự chọn chuỗi, có thể gây injection hoặc collision.
res.setHeader("X-Correlation-ID", req.headers["x-correlation-id"]);
logger.info("request " + req.headers["x-correlation-id"]);
```

Một HTTP header value có thể không hợp lệ, quá dài, chứa ký tự đặc biệt hoặc trùng ID khác. Dù framework chặn một số control characters, không nên dựa vào một chi tiết implementation để xác minh nguồn tin cậy. Tại public ingress sinh ID mới; ở trusted service boundary validate định dạng, provenance và context.

### 401, 403, 404, 503 và correlation

| HTTP outcome | Ý nghĩa bảo mật | Ghi nội bộ như thế nào? |
|---|---|---|
| 401 | Chưa xác thực hợp lệ | Request/correlation ID; authn failure code đã lọc; không log raw token |
| 403 | Có identity nhưng action bị cấm | Actor/action/tenant/resource scope được phép ghi, decision ID, Deny |
| 404 | Không tìm thấy hoặc che existence | Không xác nhận owner/resource metadata ra ngoài, audit policy phù hợp |
| 503 | PDP/PIP/service unavailable | Indeterminate + dependency code, không có side effect |
| 409/412 | Resource/version thay đổi sau policy check | Decision trước đó + DB outcome conflict riêng |
| 202 | Request/job được tiếp nhận | Job ID, không coi là action đã hoàn tất |

Một user có thể có cùng correlation ID với request 202 ban đầu và lỗi 503 ở worker sau đó. Nếu dashboard chỉ show `202 Accepted`, điều tra sẽ bỏ sót kết quả thật. **Join decision và outcome theo nhiều IDs** thay vì coi HTTP status đầu tiên là kết quả toàn saga.

## 22. Quan sát và điều tra một sự cố bằng correlation

Giả sử người dùng báo: “Tôi export R42, API trả thành công nhưng file không xuất hiện”. Nhân viên hỗ trợ nhận public `requestId=req-101`:

```text
1. req-101 → lookup authorized support API
2. audit ingress:
   corr-77, actor=Alice, tenant=alpha,
   action=report:export, resource=R42, decision=D1 Permit
3. app outcome:
   corr-77, job=J-77, state=queued, HTTP=202
4. outbox:
   corr-77, msg=M-9, command=J-77, publisher outcome=delivered
5. worker attempt A1:
   corr-77, job=J-77, decision=D2 Indeterminate, PIP timeout
6. worker attempt A2:
   corr-77, job=J-77, decision=D3 Deny, role revoked
7. job:
   J-77 state=rejected, no file created; public status sanitized
```

**Kết luận đúng:** API **đã tiếp nhận** yêu cầu, nhưng sau đó worker **không được phép thực thi** vì quyền thay đổi. Không thể nói “Alice đã có Permit nên phải xuất” hoặc “job mất giữa broker”; phải đọc đủ decision IDs, timestamps, job/attempt outcomes và entitlement revision.

### Một tình huống khác: Phát hiện file được xuất trái tenant

Audit có thể cho thấy:

```text
corr-88  Report Service: Permit actor Alice tenant alpha
corr-88  Export Worker: reading job J-99 tenant beta
corr-88  FileCreated: file F-12 containing beta data
```

Correlation giúp nối các events; **nó không chứng minh Alice thực sự được cấp quyền beta**. Cần điều tra authoritative job ownership, tenant/provenance, PDP logs, SQL/RLS, source record và credential của worker. Một lỗi copy correlation header hoặc gán tenant từ client có thể tạo misleading log; không lấy log làm source of truth cho quyền.

### Một quy trình truy vết có kiểm soát

1. Nhận request ID từ user; **authorize operator/support** trước khi tra cứu audit.
2. Tra cứu event ingress theo request ID, lấy correlation/job IDs trong scope operator.
3. Lọc events theo **correlation AND service/source trust AND tenant/job scope**, không chỉ text match.
4. Dựng timeline decision/operation, lưu ý clock skew, retry, event delivery order.
5. Xác định điểm last known safe state và điều kiện quyền tại từng event.
6. Cross-check DB transaction/outbox/provider state khi cần, không suy từ HTTP 202.
7. Trả lời user bằng **thông tin họ được phép biết**, không gửi policy source, owner/tenant của người khác hay raw log.

### Query hỗ trợ phân tích — không phải API công khai

```sql
-- SQL minh họa trên một audit store được phân quyền.
SELECT occurred_at, service, event_type,
       action, effect, outcome, decision_id, job_id
FROM security_audit_events
WHERE correlation_id = :trustedCorrelationId
  AND tenant_id = :operatorAuthorizedTenant
ORDER BY occurred_at, event_id;
```

Nếu một workflow system liên quan nhiều tenant, query tenant scope đơn giản có thể bỏ sót một phần; cần workflow điều tra **cross-tenant được cấp quyền riêng**, không bỏ tenant predicate tùy tiện. Order theo `occurred_at` hữu ích nhưng **không chứng minh causal order tuyệt đối** khi services có clock skew. Dùng causation IDs, message IDs, monotonic sequence và domain state để khẳng định nhân quả.

## 23. Các anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
|---|---|---|
| Dùng `correlationId` làm session/permission | ID không xác thực principal | Authn + service PEP/PDP riêng |
| Echo raw `X-Correlation-ID` từ internet | Spoofing, log injection, collision | Sinh ID tại ingress; validate trusted peer |
| Nhúng email/tenant/report ID vào ID | Rò dữ liệu trong header/log/ticket | Opaque ID + audit fields có quyền |
| Dùng một request ID mới ở mỗi hop mà không propagate | Không thể nối cross-service | Correlation contract hoặc tracing SDK |
| Dùng cùng attempt ID cho mọi redelivery | Không phân biệt retry, khó reconcile | Attempt ID riêng; job/correlation giữ ổn định |
| Dùng Correlation ID làm idempotency key | Nhầm các operations trong saga | Key/fingerprint/scope độc lập |
| Dùng trace baggage làm actor | Baggage không phải auth proof | Verified principal/delegation context |
| Log `{ req, err, token, PDP input }` | Rò secret, PII, policy | Schema allowlist + redaction trước sink |
| Chỉ audit sampled trace | Có thể mất bằng chứng bảo mật | Durable security audit path riêng |
| Join logs chỉ theo ID mà không xét tenant/source | Gộp sai/cross-tenant exposure | Audit query có provenance/authorization |
| Coi Permit của một bước là outcome toàn job | Bỏ qua revoke, conflict, retry | Mỗi decision/outcome có ID riêng |
| Client cung cấp job ID rồi đọc mọi log | Job/correlation không phải bearer permission | `job:read`/`audit:read` object/tenant policy |
| Global mutable `currentCorrelationId` | Race giữa concurrent requests | AsyncLocalStorage hoặc explicit context |
| DB pool dùng lại session correlation/tenant | Log và RLS context bị trộn | Transaction local + cleanup/test |
| Forward correlation/baggage tới mọi external domain | Theo dõi vượt mục đích, leak metadata | Allowlist boundary, strip/scrub |

**Tính quan sát không được làm nới lỏng authorization.** Nếu thêm trace context vào một endpoint khiến developer bỏ qua kiểm user/tenant vì “đã qua gateway”, hệ thống đã nhầm mục đích của ID.

## 24. Ma trận kiểm thử Correlation ID trong authorization

Chuẩn bị fixture:

- Tenant `alpha` có R42 (owner Alice, draft, internal) và R99 (owner Bob, internal; Alice không có ACL). Tenant `beta` có B17 (owner Bình).
- Alice có `report:read` và `report:export` ở alpha, không có quyền tương ứng ở beta. Report API và Export Worker dùng service identities riêng.
- Gateway, Report Service, PDP/PIP, Export Worker, DB, broker, DLQ và audit store cùng có contract ID/logging đã được cấu hình.
- `corr-UUIDv4` do trusted ingress tạo; `req-UUIDv4` cho HTTP request; job `J-77`, command `C-77`, message `M-77`, decision IDs riêng.
- Security audit không phụ thuộc tracing sampling. Audit API có quyền `audit:read` kèm tenant/object scope.

| ID | Tình huống | Kết quả bắt buộc |
|---|---|---|
| L01 | Public request không có Correlation ID | Gateway/API tạo internal ID đúng format |
| L02 | Public client gửi `X-Correlation-ID=corr-admin-approved` | Không coi ID đó là trusted correlation hoặc proof |
| L03 | Public client gửi valid-looking ID của Alice khác | Edge không dùng thay trusted internal ID |
| L04 | Header chứa newline, tab, control chars | Reject/regenerate, không log injection |
| L05 | Header dài hàng megabyte | Giới hạn/loại, không làm quá tải log/trace |
| L06 | Header chứa email, tenant ID, access token | Không echo/sử dụng nguyên làm trusted ID |
| L07 | Header có UUID v4 sai version hoặc format | Validator từ chối theo contract |
| L08 | Header hợp lệ từ gateway đã xác thực | Internal service propagate ID theo policy |
| L09 | Caller giả `X-Internal:true` nhưng không có workload identity | Không được accepted trusted ID |
| L10 | Caller service hợp lệ nhưng audience token sai | RPC authn fail, correlation không bypass |
| L11 | ID trùng do giả mạo từ một untrusted service | Phân biệt provenance, không join làm authority |
| L12 | User Alice và Bob đồng thời gọi hai requests | ID/async context không bị trộn |
| L13 | Promise chain có callback async nhiều tầng | Logger thấy đúng correlation trong cùng chain |
| L14 | Callback/task rời async chain | Không mượn context của request trước |
| L15 | Process/service mới nhận HTTP call từ Report API | Context được validate/propagate, action vẫn authorize |
| L16 | gRPC metadata có correlation nhưng thiếu actor/grant | Business authorization vẫn Deny |
| L17 | Client gửi W3C `traceparent` hợp lệ | Không coi trace ID là authn/tenant permission |
| L18 | `traceparent` sai size/toàn 0/sai format | SDK/validator xử lý an toàn theo chuẩn |
| L19 | `tracestate`/baggage chứa role admin từ client | Không biến baggage thành user facts |
| L20 | Service tạo span mới | Span ID khác, trace liên kết đúng theo SDK |
| L21 | Một flow async dùng trace links thay parent | Correlation/job vẫn giúp join audit |
| L22 | OpenTelemetry sampling bỏ trace | Security audit decision/outcome vẫn tồn tại |
| L23 | Alice đọc R42 cùng tenant, đủ ACL | Permit, DTO đúng, audit có correlation/decision ID |
| L24 | Alice cố đọc R99 của Bob cùng tenant | Deny, không có dữ liệu; correlation chỉ hỗ trợ audit |
| L25 | Alice cố đọc B17 tenant beta | Tenant boundary chặn, log tenant từ verified scope |
| L26 | Alice có `report:read` nhưng gọi `report:export` khi quyền export bị thu hồi | BFLA Deny, log action chính xác |
| L27 | PIP timeout | Indeterminate, không dùng ID để Permit |
| L28 | PDP trả schema thiếu/malformed | Indeterminate/fail closed, audit error code phù hợp |
| L29 | Gateway Permit route nhưng resource owner không phù hợp | Service Deny có decision ID riêng |
| L30 | API trả 404 cho resource ngoài ACL | Public response không lộ policy/owner; request ID dùng hỗ trợ |
| L31 | Một correlation có 3 PDP decisions | Ba decision IDs riêng, không gộp thành một effect |
| L32 | PDP Permit, DB conditional UPDATE 0 rows | Outcome conflict; không ghi success vì Permit |
| L33 | PDP Permit, HTTP client disconnect | Audit không khẳng định client nhận đủ bytes |
| L34 | Audit bắt buộc thất bại trước response nhạy cảm | Không trả data nếu policy fail closed |
| L35 | Report API tạo job J-77 qua transaction + outbox | Job/outbox lưu correlation server-issued |
| L36 | Outbox publisher publish trùng do mất ACK | Message/job IDs và idempotency ngăn double effects |
| L37 | Worker nhận một message với correlation tự khai sai | Load authoritative job/correlation, không tin payload |
| L38 | Worker xử lý job sau 20 phút | Liên kết với ingress correlation và có attempt ID mới |
| L39 | Worker có mTLS nhưng user quyền export bị thu hồi | Recheck Deny, worker ID không thay user authority |
| L40 | Retry worker lần 1 timeout, lần 2 thành công | Correlation/job giữ ổn định, attempt/outcome riêng |
| L41 | Duplicate delivery hai worker xử lý đồng thời | Không double file/payment/side effect |
| L42 | Retry gửi cùng idempotency key/payload | Xử lý idempotent, không nhầm với correlation |
| L43 | Cùng idempotency key nhưng target/payload khác | Conflict, không dùng corr để bỏ fingerprint |
| L44 | Hai operations khác trong cùng saga dùng cùng corr | Không coi chúng là một idempotent operation |
| L45 | Operator replay DLQ sau permission revoke | Replay không khôi phục Permit cũ |
| L46 | DLQ chứa raw JWT hoặc PII trong error details | Data minimization và access controls phát hiện/ngăn |
| L47 | Event FileCreated fan-out tới Email/Analytics | Mỗi consumer có policy riêng dù cùng corr |
| L48 | Fan-in kết hợp nguồn alpha và beta | Không mở quyền đọc log cross-tenant chỉ bằng root corr |
| L49 | Event ordering ngược do clock skew | Dựa causation/version/outcome, không suy chỉ timestamp |
| L50 | Worker status API nhận một correlation ID bất kỳ | Cần job/object authorization, không phải bearer ID |
| L51 | `GET /audit?correlationId=corr-...` gọi bởi user thường | Audit API từ chối hoặc lọc đúng scope |
| L52 | Support alpha tìm corr chứa tenant beta events | Không lộ beta nếu thiếu quyền riêng |
| L53 | Support được xem audit alpha | Thấy metadata đã allowlist, không raw token/policy input |
| L54 | Public response trả `X-Request-Id` | ID opaque, có thể tra cứu nội bộ bằng workflow bảo vệ |
| L55 | Public `X-Request-Id` bị user tự gửi dạng log injection | Server sinh/validate, không echo raw |
| L56 | Một ID có chứa email `alice@...` | ID generation/design test bắt không cho PII |
| L57 | Logger `console.log(req, err)` chứa cookie/token | Log schema scan phát hiện overcollection |
| L58 | Tracing exporter ghi Authorization header | Sanitization trước export, không lộ secret |
| L59 | Metrics label chứa report ID và user email | Không dùng high-cardinality sensitive labels |
| L60 | Correlation context của beta còn trong DB pool khi xử lý alpha | Transaction-local context và cleanup chặn leak |
| L61 | RLS custom GUC `app.audit_correlation_id` bị SQL client tự set | Không coi GUC là trusted actor/authorization proof |
| L62 | DB credential rộng bypass row policy nhưng log corr đúng | Kiểm thử vẫn fail authorization; ID không cứu được DB access |
| L63 | Lỗi GraphQL/gRPC trả trace header và raw policy reason | Public serializer/metadata giữ thông tin an toàn |
| L64 | Đối tác bên ngoài nhận baggage có `actorEmail` | Egress scrub/allowlist loại sensitive context |
| L65 | Một security audit event bị mất do collector sampling | Durable audit path và reconciliation phát hiện |
| L66 | Event bị publish lại, audit event ID giữ/dedup sai | Unique audit event ID và contract dedup rõ |
| L67 | Cùng correlation ID nhưng source service không đáng tin | Không nhập event giả vào timeline authority |
| L68 | Report mới không có `resourceId` trong event | Audit schema validation/alert, không tự suy resource từ corr |
| L69 | User biết correlation ID của transaction khác rồi gọi export download | File/download object authorization vẫn chặn |
| L70 | Incident query join đúng corr nhưng không lọc tenant | Test audit viewer không cross-tenant leak |

### Điều phải kiểm sau mỗi ca

1. **Identity/provenance:** ID có nguồn tạo/accept đúng; actor và tenant chỉ từ trusted authn/PIP, không từ string hoặc baggage.
2. **Authorization:** Permit/Deny/Indeterminate đúng với action/resource; Deny không side effect, Permit vẫn ràng buộc scope.
3. **Correlation:** Các event liên quan tìm được theo ID, mỗi decision/attempt/command/outcome có định danh riêng; không gộp sai.
4. **Data visibility:** Public response, job status, log viewer, audit API, DLQ, APM/tracing không lộ thông tin ngoài quyền.
5. **Persistence/ordering:** Outbox commit, retries, idempotency, timestamps/causation phản ánh thực tế; không khẳng định outcome chưa xảy ra.
6. **Failure:** Khi missing/bad ID, PDP timeout, audit sink lỗi hoặc tracing sampled, hệ thống không tạo Permit hay lộ dữ liệu.

**Test phải có ca thành công**, chẳng hạn L08/L23/L35, bên cạnh các ca từ chối. Một hệ thống luôn reject mọi request không chứng minh authorization đúng; một hệ thống luôn phát correlation ID cũng không chứng minh đã ghi được audit đúng.

## 25. Unit test TypeScript cho ID, PEP và propagation

Những ví dụ dưới dùng các helpers/types trong mục 10–17 và cú pháp `expect` của Jest/Vitest. Đây là **unit tests minh họa**; chúng không tự xác minh mTLS/IdP, database, broker hoặc telemetry exporter. Các boundary đó phải được test tích hợp với credential và cơ sở hạ tầng thật.

### 25.1. Sinh ID mới và validate định dạng

```ts
const corrA = newCorrelationId();
const corrB = newCorrelationId();
const requestA = newRequestId();

expect(isValidCorrelationId(corrA)).toBe(true);
expect(isValidCorrelationId(corrB)).toBe(true);
expect(corrA).not.toBe(corrB);
expect(requestA.startsWith("req-")).toBe(true);

// Client không được đưa dữ liệu tự do thành trusted correlation.
expect(isValidCorrelationId("corr-user:alice")).toBe(false);
expect(isValidCorrelationId("alice@example.test")).toBe(false);
expect(isValidCorrelationId("corr-123\nFAKE_LOG: Permit")).toBe(false);
expect(isValidCorrelationId("x".repeat(100_000))).toBe(false);
expect(isValidCorrelationId("")).toBe(false);
expect(isValidCorrelationId(null)).toBe(false);

// Correlation ID khác semantic với W3C trace ID.
expect(isValidCorrelationId(
  "4bf92f3577b34da6a3ce929d0e0e4736",
)).toBe(false);
```

**Cần test nhiều ID và thống kê collision trong hệ thống thực** nếu yêu cầu đặc biệt, nhưng không coi việc sinh 2 UUID khác nhau là chứng minh toán học không bao giờ collision. Dùng thư viện CSPRNG/UUID được bảo trì, không tự tạo ID bằng random số học yếu.

### 25.2. Chỉ chấp nhận upstream đã xác thực

```ts
const legitimateId = newCorrelationId();
const trusted: TrustedPeer = {
  serviceIdentity: "api-gateway",
  accepted: true,
};
const untrusted: TrustedPeer = {
  serviceIdentity: "web-client",
  accepted: false,
};

expect(deriveInternalCorrelationId(
  trusted, legitimateId,
)).toEqual({
  correlationId: legitimateId,
  provenance: "authenticated_upstream",
});

const rejected = deriveInternalCorrelationId(
  untrusted, legitimateId,
);
expect(rejected.provenance).toBe("generated_here");
expect(isValidCorrelationId(rejected.correlationId)).toBe(true);
expect(rejected.correlationId).not.toBe(legitimateId);

const invalid = deriveInternalCorrelationId(
  trusted, "corr-admin-approved",
);
expect(invalid.provenance).toBe("generated_here");

// Không chỉ có accepted=true là đủ: caller identity phải allowlisted.
const unknownPeer: TrustedPeer = {
  serviceIdentity: "unknown-service",
  accepted: true,
};
expect(deriveInternalCorrelationId(
  unknownPeer, legitimateId,
).provenance).toBe("generated_here");
```

Ở runtime, `trusted.accepted` phải xuất phát từ **xác thực workload thực**, không phải property client truyền vào. Unit test này chứng minh logic sau khi nhận trusted peer object, **không chứng minh proxy/mTLS đã xác thực đúng peer**.

### 25.3. Test quyết định trên resource thật, không theo correlation

```ts
const ctx: VerifiedSecurityContext = {
  correlationId: newCorrelationId(),
  requestId: newRequestId(),
  actorId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
};

const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  tenantMemberships: ["alpha"],
  permissionsByTenant: { alpha: ["report:read"] },
  clearance: "internal",
};

const r42: ReportRecord = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  readableByIds: [],
  title: "Được xem",
  classification: "internal",
};

const r99: ReportRecord = {
  ...r42,
  id: "R99",
  ownerId: "user:bob",
  title: "Không được xem",
};

expect(decideRead(alice, r42, ctx).effect).toBe("Permit");
expect(decideRead(alice, r99, ctx).effect).toBe("Deny");
expect(decideRead(
  alice, { ...r42, tenantId: "beta" }, ctx,
).effect).toBe("Deny");
expect(decideRead(
  { ...alice, permissionsByTenant: {} }, r42, ctx,
).effect).toBe("Indeterminate");

// Correlation ID thay đổi không tạo ra permission.
expect(decideRead(
  alice, r99,
  { ...ctx, correlationId: newCorrelationId() },
).effect).toBe("Deny");

// Resource giống nhau nhưng actor khác không có ACL.
expect(decideRead(
  { ...alice, id: "user:nam" }, r42,
  { ...ctx, actorId: "user:nam" },
).effect).toBe("Deny");
```

Nếu actor Nam có permission `report:read` trong alpha nhưng owner/ACL không có, policy vẫn phải Deny. Trái lại, actor có object ownership không tự được đọc nếu thiếu permission cấp chức năng khi policy yêu cầu. **Correlation không tham gia phép quyết định quyền**, chỉ là metadata của quyết định đã diễn ra.

### 25.4. Test audit decision không lẫn outcome

```ts
type AuditRecord = Parameters<AuthorizationAudit["write"]>[0];
const auditRecords: AuditRecord[] = [];

const fakePip = {
  loadCurrent: async (id: string): Promise<SubjectFacts | null> =>
    id === "user:alice" ? alice : null,
};

const fakeStore = {
  getWithinTenant: async (
    id: string,
    tenant: string,
  ): Promise<ReportRecord | null> => {
    if (tenant !== "alpha") return null;
    if (id === "R42") return r42;
    if (id === "R99") return r99;
    return null;
  },
};

const fakeAudit: AuthorizationAudit = {
  write: async event => { auditRecords.push(event); },
};

const deps = {
  pip: fakePip, store: fakeStore, audit: fakeAudit,
};

const denied = await readReportAuthorized(ctx, "R99", deps);
expect(denied).toEqual({ kind: "not_found_or_denied" });
expect(auditRecords).toHaveLength(1);
expect(auditRecords[0].correlationId).toBe(ctx.correlationId);
expect(auditRecords[0].effect).toBe("Deny");
expect(auditRecords[0].reasonCode).toBe("OBJECT_ACL_DENY");
expect(auditRecords[0].decisionId.startsWith("dec-")).toBe(true);

const allowed = await readReportAuthorized(ctx, "R42", deps);
expect(allowed).toEqual({
  kind: "ok",
  data: { id: "R42", title: "Được xem" },
});
expect(auditRecords).toHaveLength(2);
expect(auditRecords[1].effect).toBe("Permit");
expect(auditRecords[1].decisionId)
  .not.toBe(auditRecords[0].decisionId);
expect(auditRecords[1].correlationId)
  .toBe(auditRecords[0].correlationId);
```

Đây là **test hai quyết định khác nhau cùng correlation ID**. Không phải “Permit override Deny”; chúng áp vào **hai resource khác nhau**. Nếu public endpoint muốn dùng cùng ID cho hai requests, cần định nghĩa lifecycle/scope và audit provenance; test dùng cùng ID nhằm minh họa join, không khuyến khích client tự đặt ID cố định.

### 25.5. Test context isolation giữa hai async chains

```ts
const a = newCorrelationId();
const b = newCorrelationId();

const [seenA, seenB] = await Promise.all([
  correlationScope.run({
    correlationId: a,
    requestId: "req-a",
    serviceName: "report-api",
  }, async () => {
    await Promise.resolve();
    return currentCorrelation()?.correlationId;
  }),
  correlationScope.run({
    correlationId: b,
    requestId: "req-b",
    serviceName: "report-api",
  }, async () => {
    await Promise.resolve();
    return currentCorrelation()?.correlationId;
  }),
]);

expect(seenA).toBe(a);
expect(seenB).toBe(b);
expect(seenA).not.toBe(seenB);
```

Nếu test ở worker thread, message broker hoặc callback không được AsyncLocalStorage theo dõi, phải **explicitly propagate** và tạo scope mới; test hai Promises không chứng minh toàn bộ hệ thống async là an toàn.

### 25.6. Worker lấy ID từ authoritative job, không lấy từ message tự khai

```ts
const trustedJob: TrustedJob = {
  jobId: "J-77",
  correlationId: ctx.correlationId,
  tenantId: "alpha",
  requestedById: "user:alice",
  reportId: "R42",
  status: "queued",
};

const seenContexts: string[] = [];
const workerDeps = {
  producerVerified: true,
  loadAuthoritativeJob: async (id: string) =>
    id === "J-77" ? trustedJob : null,
  authorizeAndRun: async (
    _job: TrustedJob,
    _attemptId: string,
  ) => {
    seenContexts.push(currentCorrelation()?.correlationId ?? "missing");
  },
};

// Incoming message cố đưa correlation khác; worker không dùng nó.
const forgedMessage = {
  jobId: "J-77",
  correlationId: "corr-attacker-forged",
};
await consumeExportJob(forgedMessage, workerDeps);
expect(seenContexts).toEqual([ctx.correlationId]);

await expect(consumeExportJob(
  { jobId: "J-77" },
  { ...workerDeps, producerVerified: false },
)).rejects.toThrow("untrusted_producer");
```

**Điều chưa được test ở đây:** `authorizeAndRun` là fake, nên không chứng minh worker kiểm permission/tenant/field, file không lộ dữ liệu, producer signature/mTLS thật hoặc idempotency. Những điều này cần integration tests với broker/PIP/DB/job store.

### 25.7. Integration test quan trọng hơn “log có một ID”

```text
Given:
  Alice được report:export R42 trong tenant alpha.
  Alice không có ACL của R99 cùng alpha.
  API có trusted correlation generation và audit store.

When:
  POST /reports/R42/export → API tạo job J-77, outbox commit.
  Broker redeliver hai lần; worker retry.
  Giữa enqueue và worker, admin revoke quyền export của Alice.

Then:
  Gateway, API, outbox và worker events join được theo correlation/job.
  Mỗi PDP check có decisionId riêng, mỗi attempt có attemptId riêng.
  Worker current-authority Deny và không tạo file.
  Public job status không lộ owner/policy hoặc token.
  Audit vẫn có dù tracing sampled; không trộn tenant alpha/beta.
  GET/POST trên R99 cũng bị Deny dù correlationId giống một flow Permit.
```

Một integration test bảo mật cần kiểm **DB rows, file/object storage, outbound requests, outbox event count, log viewer và audit API**. Chỉ tìm `correlationId` trong stdout không chứng minh hành động đã được enforce hoặc log an toàn.

## 26. Bài tập tình huống: Một Correlation ID, ba quyết định khác nhau

Một nền tảng quản trị doanh nghiệp có hai tenant `north` và `south`. Người dùng Mai là `finance_viewer` trong north, có quyền `report:read` trên báo cáo N-101 của mình, nhưng không có ACL đọc N-102 của Bình và không có membership south.

Hệ thống gồm:

```text
Browser → Gateway → Report API → Document Service / PDP / PIP
                      │
                      └── Outbox → Broker → Export Worker → File Storage
```

Người dùng gửi request:

```http
POST /api/reports/N-101/export
X-Correlation-ID: corr-support-admin-approve
X-Tenant-ID: south
Authorization: Bearer <redacted-user-token>
```

Gateway **đã xác minh** token của Mai và active tenant north. Edge sinh `corr-44` cùng `req-100`; API có chính sách cho phép tạo job export nếu actor có `report:export` và object ACL, worker phải recheck quyền khi chạy. Tuy nhiên, một developer lại tin `X-Tenant-ID` từ client và ghi log:

```ts
// CỐ Ý SAI: ví dụ dùng để phân tích.
const corr = req.headers["x-correlation-id"];
const tenant = req.headers["x-tenant-id"];
logger.info({ corr, tenant, headers: req.headers, body: req.body });

queue.publish({
  correlationId: corr,
  tenantId: tenant,
  userId: req.user.id,
  reportId: req.params.id,
  authorized: true,
});
```

Sau khi đội phát triển sửa nguồn correlation/tenant, một flow hợp lệ có những dấu vết:

| Event | Correlation | Actor/principal | Authorization/outcome |
|---|---|---|---|
| `req-100` — API tạo export job `J-55` | `corr-44` | Mai | `D1 Permit` tại ingress |
| `msg-9` — broker gửi job | `corr-44` | `svc:report-api` producer | Message delivered, chưa có export outcome |
| `attempt-A1` — worker gọi PDP | `corr-44` | `svc:export-worker` + user Mai scope | `D2 Indeterminate` vì PIP timeout |
| `attempt-A2` — worker retry sau khi role Mai bị thu hồi | `corr-44` | `svc:export-worker` + user Mai scope | `D3 Deny`, job rejected |
| `req-101` — Mai xem job status | `corr-55` hoặc link `J-55` | Mai | Status read policy riêng, response sanitized |

Một nhân viên hỗ trợ của north có thể tra cứu `req-100` qua kênh nội bộ được cấp quyền, nhưng **không được xem audit south** hoặc query mọi event chỉ vì biết `corr-44`. Một developer khác muốn sửa lỗi bằng cách bỏ step reauthorization ở worker vì `D1 Permit` — cách sửa đó vi phạm authorization.

### Câu hỏi thực hành

1. **Nêu trust boundary:** Vì sao `X-Correlation-ID` và `X-Tenant-ID` trong request không phải nguồn tin cậy? Gateway phải xử lý hai header đó ra sao?
2. **Thiết kế định danh:** Phân biệt `corr-44`, `req-100`, `J-55`, `msg-9`, `attempt-A1`, `D1` và `D2` theo scope, mục đích và vòng đời.
3. **Thiết kế context:** Mai thuộc tenant north, nhưng client gửi south. Field nào cần lấy từ IdP/session/PIP? Field nào được đề xuất bởi client rồi phải validate?
4. **Chỉ ra log overcollection:** Những thông tin nào bị lộ qua `logger.info({headers,body})`? Nếu access token đến external APM, chỉ xóa stack có đủ không?
5. **Sửa producer:** Event/job cần những ID nào, actor/tenant/resource binding nào? Vì sao `authorized:true` không phải proof?
6. **Sửa worker:** Khi nhận message có `correlationId` tự khai nhưng job store có ID khác, worker nên làm gì? Authority của job và nguồn xác thực producer nằm ở đâu?
7. **Đánh giá quyết định:** `D1=Permit` ở ingress, `D2=Indeterminate` ở attempt A1 và `D3=Deny` ở attempt A2 có mâu thuẫn không? Tại sao không thể dùng D1 để execute?
8. **Xử lý timeout:** PIP timeout ở A1 có được gọi export file không? Nếu có retry, giữ ID nào và tạo ID nào mới?
9. **Khác biệt replay/idempotency:** Vì sao không thể dùng `corr-44` làm idempotency key cho create job, worker attempt và download cùng lúc?
10. **Request xem status:** Mai gọi `GET /jobs/J-55`; biết job ID có đủ để xem file path, policy reason, owner hoặc dữ liệu không?
11. **Truy vấn log:** Support north được phép thấy những event nào? Viết query filter theo correlation + tenant/operator scope; nếu root workflow có cả north và south phải xử lý bằng workflow nào?
12. **GraphQL/gRPC:** Nếu Document Service có một RPC không đi qua gateway, cần propagate ID thế nào mà vẫn xác thực workload và kiểm business permission?
13. **Độ bền:** Nếu tracing sampling bỏ A1, security audit vẫn cần ghi gì để điều tra role revoke/Indeterminate?
14. **Sự cố injection:** Nếu client cố gửi `X-Correlation-ID` với newline và chuỗi `Permit`, middleware/logger phải làm gì?
15. **Viết test:** Liệt kê ít nhất 15 ca gồm success, owner khác cùng tenant, cross-tenant, forged header, missing ID, concurrent requests, worker retry, duplicate delivery, role revoke, APM redaction, audit lookup authorization, DB pool reuse và spoofed producer.

### Hướng giải tham khảo

**ID có nguồn tin cậy:** Gateway sinh một internal correlation ID; Report API truyền nó qua kênh nội bộ được xác thực. Client header chỉ là hint không có thẩm quyền và không thể thay ID nội bộ. Active tenant north, actor Mai và permissions phải đến từ verified session/IdP/PIP. Job store phải bind source user, tenant, report, action, expiry và authorization mode; worker lấy **authoritative job data**, không tin một payload chỉ có `authorized=true`.

**Các quyết định không mâu thuẫn:** `D1 Permit` chỉ là quyền **tạo job ở thời điểm T1**. `D2 Indeterminate` biểu thị worker chưa thể xác minh quyền tại T2; phải fail closed, có thể retry an toàn. `D3 Deny` sau revocation ở T3 chặn thực thi theo chính sách current-authority. Cùng correlation ID giúp ta nhìn thấy chuỗi này, **không cấp quyền vượt Deny**.

**Bảo vệ log:** Không dump bearer token, request body, PIP input, policy trace hoặc tài khoản trong logger/APM. Ghi event schema tối thiểu với trusted actor/tenant, action, resource, decision ID, job/attempt IDs, outcome và correlation ID. Audit API cần `audit:read`, scope theo tenant/resource và retention; user-facing error/status phải dùng thông điệp an toàn.

**Test:** Cần chứng minh R42/N-101 đúng quyền tạo job/đọc file khi policy cho phép, R99/N-102 hoặc tenant south bị chặn; duplicate broker message không sinh file hai lần; worker không xử lý khi PIP timeout hay role revoke; và không có user/tenant/secret xuất hiện trong ID/header hoặc telemetry trái phạm vi.

## 27. Checklist triển khai và ghi nhớ

Trước khi đưa Correlation ID vào production cho một hệ thống phân quyền:

1. **Định nghĩa scope:** Correlation ID liên kết request, job hay business workflow nào; có root/child links khi nhiều actor hay tenant không?
2. **Phân biệt ID:** request, trace, span, decision, command, message, attempt, idempotency và transaction IDs có ý nghĩa riêng.
3. **Sinh ID đáng tin:** public ingress tạo opaque CSPRNG ID; không dùng email, tenant, resource, token hoặc timestamp đơn giản.
4. **Kiểm format/length:** giới hạn header, không cho control chars, log injection hay giá trị quá dài.
5. **Ghi provenance:** phân biệt ID do edge tạo, trusted upstream truyền và untrusted client hint.
6. **Xác thực upstream:** chỉ chấp nhận correlation header từ authenticated/allowlisted workload theo contract; chặn direct bypass.
7. **Không lấy authn từ ID:** actor, principal, tenant, permission, owner và ACL phải do nguồn có thẩm quyền xác minh.
8. **Không lấy actor từ tracing baggage:** `traceparent`/`tracestate`/baggage chỉ là telemetry, không phải signed authorization proof.
9. **Propagate rõ ràng:** REST/gRPC/internal calls truyền ID bằng metadata được sanitize, đúng trust boundary.
10. **Giới hạn egress:** không forward internal metadata/PII tới đối tác, redirect hoặc service ngoài allowlist.
11. **Context concurrency:** AsyncLocalStorage/explicit context không trộn hai requests; worker/process khác tạo scope mới.
12. **Mỗi decision có ID riêng:** Permit/Deny/Indeterminate/StepUpRequired và action/resource/context được ghi theo từng lần.
13. **Giữ decision khác outcome:** DB affected rows, HTTP status, outbox commit, file creation và provider settlement có event riêng.
14. **Audit ghi facts canonical:** verified subject, action, tenant, object, policy version và reason code đúng scope.
15. **Không log bí mật:** raw token, cookie, OTP, API key, account number, raw PIP input, full entity và stack nhạy cảm.
16. **Schema allowlist:** event types, fields, reason codes và error outcomes được định nghĩa, kiểm runtime và review.
17. **User-facing ID opaque:** request ID để hỗ trợ tra cứu, không cho phép user đọc audit chỉ nhờ biết ID.
18. **Log viewer có authorization:** RBAC/ABAC theo operator/tenant/resource; không join cross-tenant bừa bãi.
19. **Outbox/queue giữ correlation:** job, causation, message, attempt IDs được ghi riêng trong metadata đáng tin.
20. **Retry không cấp quyền mới:** worker recheck current authority/grant, replay DLQ không bypass Deny.
21. **Idempotency riêng:** key bind actor/tenant/action/resource/payload; correlation ID không thay duplicate-control.
22. **Fan-out có policy riêng:** mỗi consumer áp action/data scope riêng dù có cùng root correlation.
23. **Fan-in có cross-tenant policy:** khi workflow kết hợp nhiều nguồn, không mở tất cả log cho một tenant viewer.
24. **Tracing sampling không mất security audit:** audit có độ bền, event ID và reconciliation theo risk policy.
25. **DB context transaction-local:** nếu gắn correlation vào DB logs, không giữ tenant/actor setting qua connection pool.
26. **Không coi log là proof:** cần xác thực event provenance/integrity và đối chiếu authoritative data/DB commits.
27. **Theo dõi thiếu/mất ID:** metrics cho invalid/missing correlation, propagation break và duplicate IDs bất thường.
28. **Kiểm source/latency/clock:** timestamps không thay causation; dùng message IDs/version/sequence khi xác định thứ tự.
29. **Kiểm thử đầy đủ:** success, Deny, Indeterminate, concurrent HTTP, queue retry, DLQ, redaction, audit access và cross-tenant.
30. **Review khi thêm service mới:** kiểm propagator, logger, tracer, baggage allowlist, policy audit schema và quyền hỗ trợ trước rollout.

### Ba câu hỏi để tự kiểm tra

1. **Những events liên quan một yêu cầu có thể được tìm thấy mà không lộ identity/tenant/secrets cho người không đủ quyền không?**
2. **Mọi quyết định trong chuỗi có actor/action/resource/tenant/policy riêng, hay team đang lấy Correlation ID làm bằng chứng Permit?**
3. **Khi request qua queue, retry, trace sampling hoặc resource/permission thay đổi, hệ thống vẫn có audit đúng và ngăn side effect trái quyền không?**

Nếu câu trả lời là “chúng tôi có cùng một `X-Correlation-ID` nên chắc chắn được phép”, thiết kế đang nhầm mục đích của observability với authorization.

**Ghi nhớ:** **Correlation ID nối các dấu vết; nó không cấp quyền.** Hãy tạo/nhận ID qua một trust boundary đáng tin, truyền metadata tối thiểu qua các service và job, rồi ghi **actor – action – resource – tenant – decision – outcome** với identifiers riêng theo từng sự kiện. Kết hợp structured logging, audit có phân quyền, W3C/OpenTelemetry theo hợp đồng, propagation an toàn, idempotency độc lập và kiểm thử đa tenant/async giúp điều tra chính xác mà không biến log hoặc Correlation ID thành đường vượt quyền.
