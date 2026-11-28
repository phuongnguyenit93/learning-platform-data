# Thiết kế kiểm toán cho hành động nhạy cảm mà vẫn bảo vệ thông tin bí mật

## 1. Kiểm toán phải tạo được bằng chứng nhưng không trở thành nguồn rò rỉ

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**: request, response, HTTP, dữ liệu, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích đều cần được quy định rõ. Với những thao tác nhạy cảm, hợp đồng còn phải xác định **bằng chứng kiểm toán (audit evidence)** được tạo ra như thế nào và ai có quyền xem bằng chứng ấy.

Giả sử một nhân viên hỗ trợ khách hàng được phép **đề nghị hoàn tiền**, còn một người có thẩm quyền khác mới được **phê duyệt hoàn tiền**. Một request:

~~~http
POST /v1/refunds/REF-42/approvals HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: approve-REF-42-A1

{"decision":"approve","reasonCode":"CUSTOMER_DISPUTE_RESOLVED"}
~~~

Để chứng minh hệ thống đã hoạt động đúng, có thể cần biết:

- **Ai** thực sự khởi tạo thao tác và dùng danh tính nào?
- **Thao tác gì** được yêu cầu: phê duyệt hoàn tiền, từ chối, thay đổi quyền hay cấp credential?
- **Tài nguyên nào** bị tác động và thuộc **tenant** nào?
- **Khi nào** có yêu cầu, có quyết định phân quyền và có thay đổi trạng thái?
- **Quyết định phân quyền** là cho phép hay từ chối, dựa trên chính sách/phiên bản nào?
- **Kết quả thực tế** là đã commit, bị từ chối, đang chờ hay chưa thể xác nhận?
- **Có thể ghép chuỗi sự kiện** qua gateway, application, database và downstream bằng những định danh nào?

Tuy nhiên, nếu audit log ghi nguyên văn header `Authorization`, toàn bộ body, thông tin thẻ hoặc ghi chú riêng tư của khách hàng, chính hệ thống kiểm toán sẽ trở thành **kho dữ liệu bí mật có giá trị tấn công cao**.

**Nguyên tắc trung tâm:** Ghi đủ **ngữ cảnh và bằng chứng** cho mục đích kiểm toán, nhưng **không sao chép bí mật hoặc thông tin cá nhân không cần thiết**. Khả năng truy vết và giảm thiểu dữ liệu phải được thiết kế cùng nhau, không phải thêm bước che log sau khi hệ thống đã triển khai.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **audit trail**, access log, application log, security event và distributed trace.
2. Xác định **hành động cần kiểm toán** dựa trên rủi ro và bất biến nghiệp vụ.
3. Thiết kế **schema audit event** chứa actor, tenant, resource, action, quyết định, kết quả và định danh tương quan.
4. Ghi được **cả hành động thành công, bị từ chối và kết quả chưa chắc chắn** mà không kết luận sai.
5. Bảo vệ **secret, PII và dữ liệu nhạy cảm** bằng allowlist, phân loại, masking có kiểm soát và quyền truy cập riêng.
6. Kết hợp kiểm toán với **transaction/outbox, idempotency, lưu giữ chống sửa và quản trị vòng đời**.
7. Thiết kế kiểm thử để kiểm chứng **độ đầy đủ của bằng chứng** đồng thời **không lộ thông tin bí mật**.

## 2. Audit trail khác access log, application log và trace

Không nên dùng một file log tổng quát làm nguồn chứng cứ duy nhất cho mọi trường hợp.

| Nguồn dữ liệu | Câu hỏi chính | Ví dụ | Rủi ro nếu lạm dụng |
| --- | --- | --- | --- |
| **Access log** | Request nào đi qua endpoint, status/latency ra sao? | `POST /refunds/.../approvals → 200, 128 ms` | Có thể ghi URI, header, IP hoặc query nhạy cảm |
| **Application log** | Code xử lý như thế nào, lỗi ở đâu? | `Payment provider timeout` | Thường ghi body/exception quá mức |
| **Distributed trace** | Một request đi qua những dịch vụ và span nào? | `traceId` liên kết gateway → service → provider | Trace baggage/tags có thể chứa token hoặc PII |
| **Security event** | Đã có hành vi đáng nghi hoặc kiểm soát nào được kích hoạt? | `AUTHORIZATION_DENIED`, rate-limit abuse | Tần suất lớn, dễ bị flood nếu không giới hạn |
| **Audit trail** | Ai yêu cầu/được phép/thực hiện thay đổi nhạy cảm nào, kết quả gì? | `REFUND_APPROVAL_COMMITTED` cho `REF-42` | Nếu không bảo vệ, có thể lộ thông tin người dùng và chính sách |

Audit trail thường có các yêu cầu cao hơn về:

- **Tính đầy đủ có định nghĩa:** những loại hành động bắt buộc phải để lại event.
- **Tính toàn vẹn:** khó xóa, sửa hoặc chèn bằng chứng mà không bị phát hiện.
- **Khả năng truy xuất:** hỗ trợ tra cứu theo tenant, actor, resource và khoảng thời gian.
- **Ngữ nghĩa ổn định:** mã hành động/kết quả không đổi nghĩa khi tái cấu trúc code.
- **Quyền xem riêng:** không phải ai đọc được log kỹ thuật cũng được xem lịch sử nghiệp vụ nhạy cảm.
- **Thời hạn lưu và xóa:** có chính sách phù hợp với nghĩa vụ bảo mật và quyền riêng tư.

**Audit là một thành phần của thiết kế nghiệp vụ và bảo mật**, không phải chỉ là cấu hình bật log ở web server.

## 3. Những hành động nhạy cảm nào cần kiểm toán?

Thiết kế nên bắt đầu bằng **mô hình đe dọa và yêu cầu điều tra**, không bằng ý tưởng “ghi tất cả request”.

### 3.1. Nhóm hành động thường cần bằng chứng

| Nhóm | Ví dụ hành động | Bằng chứng quan trọng |
| --- | --- | --- |
| **Thay đổi quyền** | Cấp role admin, thay policy, ủy quyền, mở quyền xem dữ liệu | Actor, target principal, quyền trước/sau, chính sách và phê duyệt |
| **Tài chính** | Tạo/duyệt/hoàn tiền, thay hạn mức, điều chỉnh công nợ | Operation ID, resource ID, lượng tiền theo quy tắc, kết quả commit |
| **Thông tin bí mật** | Cấp API key, rotate, revoke credential, thay certificate | Credential ID, scope, owner, thao tác, không bao giờ lưu giá trị secret |
| **Dữ liệu cá nhân** | Xem/xuất/xóa dữ liệu nhạy cảm, thay consent | Mục đích, phạm vi dữ liệu, subject, kết quả, actor |
| **Tài khoản** | Đổi email đăng nhập, reset MFA, khóa/mở account | Actor, subject, phương thức kiểm tra, kết quả |
| **Quản trị hệ thống** | Đổi config production, tắt kiểm soát bảo mật, break-glass | Lý do, phiên phê duyệt, thời hạn, người thực hiện |
| **Tác vụ hàng loạt** | Export 100.000 hồ sơ, thay quyền nhiều user | Batch ID, phạm vi, outcome từng item hoặc bản tổng có khả năng đối soát |

Không nhất thiết mọi `GET` đều phải tạo một audit event nặng. Nhưng **GET dữ liệu đặc biệt nhạy cảm**, như tải bộ hồ sơ định danh hoặc export toàn bộ dữ liệu khách hàng, vẫn có thể cần kiểm toán **việc truy cập** dù không thay đổi dữ liệu.

### 3.2. Phân loại theo rủi ro

Một bảng quyết định mẫu:

| Mức | Ví dụ | Chính sách kiểm toán |
| --- | --- | --- |
| **Cao** | Hoàn tiền, thay vai trò admin, tải dữ liệu nhạy cảm, revoke key | Có audit có cấu trúc, bảo đảm bền vững, hạn chế quyền, cảnh báo phù hợp |
| **Trung bình** | Sửa profile, đổi cấu hình thông báo, đổi địa chỉ giao hàng | Audit theo trường/quyền và rủi ro; tránh đưa PII thô |
| **Thấp** | Đọc danh sách công khai, health check | Access/metrics có thể đủ, không cần ghi audit nghiệp vụ từng lượt |

Các ví dụ chỉ là gợi ý. Yêu cầu kiểm toán thực tế phụ thuộc vào ngành, rủi ro, dữ liệu, hợp đồng đối tác và quy định áp dụng.

## 4. Xác định ai, làm gì, trên cái gì và kết quả ra sao

Một audit event có ích không cần chứa toàn bộ request body, nhưng phải trả lời được những câu hỏi cốt lõi.

### 4.1. Các thành phần nên cân nhắc

| Nhóm trường | Ví dụ | Vai trò |
| --- | --- | --- |
| **Định danh sự kiện** | `eventId` | Phát hiện event trùng, tra cứu bằng chứng |
| **Loại sự kiện** | `REFUND_APPROVAL_COMMITTED` | Phân biệt ý định, quyết định và trạng thái thực thi |
| **Thời gian** | `occurredAt`, `recordedAt` | Phân biệt lúc xảy ra và lúc ghi nhận |
| **Actor** | `principalId`, `actorType` | Ai thực hiện trong hệ thống |
| **Người được đại diện** | `onBehalfOf`, `delegationId` | Quyền đại diện/ủy quyền nếu có |
| **Tenant** | `tenantId` lấy từ ngữ cảnh đã xác thực | Phân vùng, truy vết đúng tổ chức |
| **Đối tượng** | `resourceType`, `resourceId` | Tài nguyên nào được tác động |
| **Hành động** | `action`, `operationId` | Làm gì và gắn với workflow nào |
| **Phân quyền** | `authorization.decision`, `policyVersion` | Cho phép/từ chối theo chính sách nào |
| **Kết quả** | `outcome`, `effectState` | Có commit, bị từ chối, còn chờ hay bất định |
| **Tương quan** | `requestId`, `traceId`, `idempotencyRef` | Ghép các lượt gọi và bước downstream |
| **Lý do đã phân loại** | `reasonCode` | Điều tra mà không cần chép ghi chú tự do |
| **Nguồn phát** | `service`, `region`, `eventSchemaVersion` | Truy vết producer và tương thích schema |

### 4.2. Không mặc định mỗi request chỉ có một actor

Ví dụ:

- Nhân viên A click “Phê duyệt” trên trang admin.
- API Gateway xác thực session của A.
- Workflow Service chạy bằng service account riêng.
- Worker gửi lệnh qua credential machine-to-machine.

Nếu audit chỉ ghi **worker service account**, điều tra sẽ không biết ai khởi tạo. Nếu chỉ ghi **A**, điều tra có thể bỏ qua thành phần thực thi.

Thiết kế cần phân biệt:

- **Initiating actor:** người/hệ thống khởi tạo nghiệp vụ.
- **Authenticated principal:** danh tính thực tế đã được xác thực tại endpoint đang xử lý.
- **Executing service:** workload thực hiện bước kỹ thuật.
- **Delegated/on-behalf-of subject:** chủ thể được đại diện theo cơ chế ủy quyền đã kiểm tra.

Không tin trường `actorId` do client tùy ý gửi để làm bằng chứng danh tính. Actor được xác định từ **security context đáng tin**, hoặc từ một delegation token đã được xác minh và có scope đúng.

### 4.3. Tenant ID phải có nguồn tin cậy

Nếu request có:

~~~http
POST /v1/tenants/TENANT-81/refunds/REF-42/approvals HTTP/1.1
Authorization: Bearer <redacted>
~~~

`TENANT-81` trong URI chỉ là **đầu vào cần kiểm tra**. Audit nên ghi tenant được xác nhận sau khi server **kiểm tra quyền và quan hệ tài nguyên–tenant**, không lấy tenant từ URL rồi coi là đã được ủy quyền.

Nếu bị từ chối trước khi xác định tài nguyên thuộc tenant nào, sự kiện có thể ghi `requestedTenantId` riêng (được gắn nhãn **untrusted request input**) và không công bố thông tin tenant sở hữu tài nguyên thật.

## 5. Thiết kế schema audit event có cấu trúc

### 5.1. Ví dụ event phê duyệt hoàn tiền đã commit

~~~json
{
  "eventId": "AUD-20261127-000091",
  "eventSchemaVersion": 1,
  "eventType": "REFUND_APPROVAL_COMMITTED",
  "occurredAt": "2026-11-27T09:14:23.456Z",
  "recordedAt": "2026-11-27T09:14:23.482Z",
  "source": {
    "service": "refund-workflow",
    "environment": "production"
  },
  "actor": {
    "principalId": "USER-71",
    "type": "human",
    "authenticatedVia": "workforce-sso"
  },
  "executor": {
    "servicePrincipalId": "refund-worker-prod"
  },
  "tenantId": "TENANT-81",
  "resource": {
    "type": "refund",
    "id": "REF-42"
  },
  "action": "refund.approve",
  "authorization": {
    "decision": "allow",
    "policyId": "refund-approval-policy",
    "policyVersion": "v7"
  },
  "outcome": "committed",
  "effect": {
    "newStatus": "approved",
    "resourceVersion": 18
  },
  "reasonCode": "CUSTOMER_DISPUTE_RESOLVED",
  "correlation": {
    "requestId": "REQ-923",
    "traceId": "TRACE-9b17",
    "operationId": "OP-991"
  }
}
~~~

Đây là **schema minh họa**, không phải chuẩn audit JSON thống nhất cho mọi hệ thống. Điểm đáng chú ý:

- Không có access token, API key, private key hoặc session cookie.
- Không chép nguyên body chứa lời giải thích của khách hàng.
- Không cần email/số điện thoại nếu có thể đối chiếu `USER-71` theo quyền phù hợp.
- Có thể xác định **actor, resource, policy và kết quả commit**.
- Có `eventSchemaVersion` để phát triển cấu trúc mà không phá consumer kiểm toán.

### 5.2. Audit của hành động bị từ chối

~~~json
{
  "eventId": "AUD-20261127-000092",
  "eventType": "AUTHORIZATION_DENIED",
  "occurredAt": "2026-11-27T09:16:00Z",
  "actor": {
    "principalId": "USER-88",
    "type": "human"
  },
  "requestedAction": "refund.approve",
  "requestedResource": {
    "type": "refund",
    "id": "REF-42"
  },
  "authorization": {
    "decision": "deny",
    "reasonCode": "INSUFFICIENT_ROLE",
    "policyVersion": "v7"
  },
  "outcome": "rejected_before_execution",
  "correlation": {
    "requestId": "REQ-924"
  }
}
~~~

Sự kiện này chứng minh **đã có yêu cầu bị từ chối trước khi thực thi**. Không được ghi `outcome: committed` chỉ vì gateway đã trả một HTTP response thành công về mặt truyền tải.

Khi `requestedResource.id` là dữ liệu do caller gửi và chưa kiểm tra tính tồn tại, cần đánh dấu rõ là **requested**, không công bố thông tin nội bộ của tài nguyên nếu người gọi không có quyền biết.

### 5.3. Schema phải có giới hạn và hợp đồng

Một số quy tắc nên đặt ngay khi thiết kế:

- `eventId` phải có định danh ổn định để deduplicate.
- `eventType` và `action` dùng **mã máy ổn định**, không dùng câu tiếng Việt/Anh trên UI.
- `occurredAt` là thời điểm được lấy ở nguồn phù hợp, không tin mù quáng timestamp do caller gửi.
- `outcome` có tập giá trị và **định nghĩa rõ mức cam kết**.
- `resourceId` không được tự động coi là định danh có thể công khai.
- `details` nếu tồn tại phải có **schema allowlist**, hạn mức kích thước và phân loại dữ liệu.
- Không cho producer ghi object tùy ý hoặc request body nguyên gốc vào event để “dễ debug”.

## 6. Phân biệt request, quyết định, commit và kết quả downstream

Audit chính xác phải phản ánh **điều hệ thống thực sự biết**. Trong API tích hợp, một HTTP request có thể kích hoạt công việc qua nhiều bước.

~~~mermaid
sequenceDiagram
    participant C as Admin Client
    participant G as API Gateway
    participant W as Refund Workflow
    participant D as Database
    participant P as Payment Provider
    participant A as Audit Pipeline
    C->>G: POST approve refund
    G->>W: Authenticated request context
    W->>W: Authorization decision
    W->>D: Commit approval + audit outbox
    D-->>W: Commit success
    W->>P: Submit refund settlement operation
    P--xW: Response lost/timeout
    W->>A: Publish approval committed event
    Note over W: Settlement state uncertain
    W->>A: Publish settlement unknown/pending event
    W-->>C: Operation status, not invented success
~~~

### 6.1. Các giai đoạn cần tránh nhập nhằng

| Giai đoạn | Bằng chứng có thể có | Điều **không** được suy ra |
| --- | --- | --- |
| **Request received** | Gateway nhận request | Hành động đã được ủy quyền |
| **Authorization allowed** | Policy engine cho phép | Thay đổi đã commit |
| **Command accepted** | Workflow ghi nhận yêu cầu | Downstream đã hoàn tất |
| **State committed** | Database đã ghi trạng thái | Mọi hệ thống khác đã đồng bộ |
| **Downstream confirmed** | Provider xác nhận thành công | Toàn bộ luồng có nghĩa vụ phụ đều hoàn tất nếu còn bước khác |
| **Unknown** | Mất phản hồi hoặc chưa đối soát | Chắc chắn thất bại và có thể retry như lệnh mới |

Vì vậy, schema audit nên có **event type riêng theo mốc** hoặc một mô hình trạng thái có version rõ ràng. Tránh ghi một sự kiện `REFUND_SUCCEEDED` ngay sau khi chỉ **nhận** request mà chưa có kết quả thật.

### 6.2. HTTP 202 không phải bằng chứng hoàn thành

~~~http
HTTP/1.1 202 Accepted
Location: /v1/refund-operations/OP-991
Content-Type: application/json

{"operationId":"OP-991","state":"pending"}
~~~

Nếu server trả 202, audit có thể ghi `REFUND_REQUEST_ACCEPTED`, còn `REFUND_SETTLED` chỉ được ghi sau khi kết quả thanh toán được xác nhận. Nếu transaction commit trạng thái nội bộ đã xong nhưng provider chưa xác nhận, phải diễn đạt hai phạm vi cam kết khác nhau.

### 6.3. Audit cả thất bại trước thực thi và thất bại sau một phần thực thi

Một request bị từ chối 403 không có tác dụng phụ thì phù hợp với `rejected_before_execution`. Một request gặp 503 sau khi database đã commit không thể được ghi đơn giản là `failed_without_effect`.

Khi kết quả bất định, dùng trạng thái như `unknown`, `pending_reconciliation` cùng operation ID, rồi phát event bổ sung sau khi đối soát. **Không suy kết quả nghiệp vụ chỉ từ mã HTTP cuối cùng.**

## 7. Bảo vệ dữ liệu bằng allowlist thay vì log nguyên request

### 7.1. Mẫu anti-pattern: ghi toàn bộ body và headers

Sai về thiết kế:

~~~text
auditLog(
  request.headers,
  request.body,
  response.body,
  authenticatedUser
)
~~~

Nếu gọi API hoàn tiền, body/headers có thể chứa token, email, địa chỉ, chi tiết giao dịch hoặc dữ liệu cá nhân. Copy toàn bộ tạo ra **một bản sao dữ liệu ngoài vòng quản trị ban đầu** với retention và quyền xem khác.

### 7.2. Mẫu tốt hơn: event được xây dựng từ trường đã chọn

~~~text
auditEvent = {
    eventId: newAuditEventId(),
    eventType: "REFUND_APPROVAL_COMMITTED",
    actorId: trustedSecurityContext.principalId,
    tenantId: authorizedResource.tenantId,
    resourceId: refund.id,
    action: "refund.approve",
    decision: authorizationResult.decision,
    outcome: committedState.outcome,
    operationId: workflow.operationId,
    reasonCode: validatedRequest.reasonCode,
    occurredAt: serverClock.utcNow()
}

appendAuditEvent(auditEvent)
~~~

Đây là **pseudocode minh họa**. Quan trọng là producer sử dụng **dữ liệu đã được kiểm tra** và **schema do hệ thống kiểm soát**, không dùng một object `details` trôi nổi tự động serialize toàn bộ domain entity.

### 7.3. Ma trận dữ liệu nên và không nên ghi

| Dữ liệu | Có đưa vào audit không? | Lý do/giải pháp |
| --- | --- | --- |
| `eventId`, `requestId`, `operationId` | **Có** | Tra cứu/deduplication |
| Principal ID, tenant ID, resource ID | **Thường có**, theo quyền và mức nhạy cảm | Giúp truy vết mà không cần tên/email |
| Mã hành động và outcome | **Có** | Bằng chứng ngữ nghĩa |
| Policy ID/version, reason code | **Có**, nếu không lộ thông tin nguy hiểm | Giải thích quyết định |
| Header `Authorization` | **Không** | Bearer token có thể bị lạm dụng |
| Cookie phiên, refresh token, API key | **Không** | Là secret |
| Private key, mật khẩu, OTP, recovery code | **Không** | Giá trị xác thực cần bảo vệ nghiêm ngặt |
| PAN/CVV của thẻ | **Không đưa vào audit thông thường** | Dữ liệu thanh toán đặc biệt nhạy cảm |
| Email/số điện thoại/địa chỉ đầy đủ | **Chỉ khi thật sự cần** | Ưu tiên định danh nội bộ, tokenization |
| Nội dung ghi chú tự do | **Tránh mặc định** | Có thể chứa PII, secret, dữ liệu ngoài ý muốn |
| Scope trước/sau khi đổi quyền | **Có thể**, dạng mã scope | Quan trọng để điều tra leo thang quyền |
| Credential ID và scope | **Có**, nếu quyền xem phù hợp | Không cần giá trị secret |
| Mã lỗi kỹ thuật ổn định | **Có** | Hỗ trợ điều tra, không cần stack trace |
| Full response body | **Không mặc định** | Dễ chứa bản sao dữ liệu nhạy cảm |

**Masking không phải phép màu.** Nếu đã đưa bí mật vào pipeline rồi mới cố che bằng regex, có thể bỏ sót định dạng mới, nested field hoặc lỗi mã hóa. **Không thu thập ngay từ nguồn** an toàn hơn nhiều so với “thu rồi che”.

## 8. Không log secret, nhưng vẫn điều tra được credential nào được sử dụng

Khi API cấp, rotate hoặc revoke key, kiểm toán cần nhận diện **credential record**, không lưu credential secret.

### 8.1. Ví dụ audit cấp API key

~~~json
{
  "eventType":"SERVICE_CREDENTIAL_ISSUED",
  "eventId":"AUD-2001",
  "actor":{"principalId":"ADMIN-71"},
  "tenantId":"TENANT-81",
  "target":{
    "credentialId":"CRED-91",
    "ownerService":"orders-production",
    "environment":"production"
  },
  "scope":["payments:create","payments:read"],
  "outcome":"committed",
  "requestId":"REQ-2001"
}
~~~

Không cần ghi giá trị API key. Khi truy vết việc dùng key, hệ thống xác thực có thể log **`credentialId` hoặc key ID đáng tin** đã xác minh. Một header do client tự gửi như `X-Key-Id` không được coi là bằng chứng sở hữu nếu không gắn với việc kiểm tra credential thực tế.

### 8.2. Hash token thô có phải luôn an toàn?

Không. Việc log `SHA256(token)` có thể vẫn tạo **một định danh liên kết các request** và có khả năng rò thông tin trong một số tình huống, đặc biệt nếu token có entropy thấp hoặc đầu vào có thể đoán.

Nếu cần fingerprint:

- Ưu tiên **credential ID/token ID** do issuer cung cấp và đã được xác minh.
- Nếu phải dùng dẫn xuất, cân nhắc **HMAC với key riêng được bảo vệ**, chính sách rotation và giới hạn mục đích.
- Không dùng fingerprint như quyền xác thực hoặc làm bằng chứng duy nhất rằng token hợp lệ.
- Quản lý fingerprint như **dữ liệu có thể liên kết tới một chủ thể**, với retention và quyền xem phù hợp.

Không ghi token raw vào audit chỉ để sau này “tính hash cho tiện”.

### 8.3. Thao tác revoke phải có kết quả lan truyền

Ghi sự kiện `CREDENTIAL_REVOKE_REQUESTED` khi người quản trị bắt đầu. Nhưng nếu việc vô hiệu hóa phải lan đến nhiều verifier, **chưa thể kết luận đã revoke ở mọi nơi**.

Có thể cần:

~~~json
{
  "eventType":"CREDENTIAL_REVOCATION_EFFECTIVE",
  "credentialId":"CRED-91",
  "operationId":"OP-REVOKE-91",
  "outcome":"effective_in_defined_scope",
  "verification":{
    "scope":"payment-api-verifiers",
    "policyVersion":"v12"
  }
}
~~~

`effective_in_defined_scope` là **mã ứng dụng minh họa**. Phải xác định verifier nào thuộc phạm vi cam kết, TTL/cache bao lâu và bằng chứng kiểm thử. Không dùng một cờ `revoked=true` trong database để tuyên bố mọi token tự chứa trước đó đã vô hiệu tức thời.

## 9. Giảm thiểu dữ liệu cá nhân trong audit trail

Thông tin có vẻ “chỉ là ID” đôi khi vẫn có thể **liên kết đến cá nhân**. Audit cần tuân theo nguyên tắc giảm thiểu dữ liệu và mục đích sử dụng.

### 9.1. Ba câu hỏi trước khi thêm một field

1. **Có cần field này để trả lời câu hỏi điều tra đã xác định không?**
2. **Có cách thay thế bằng mã, ID hoặc nhóm dữ liệu ít nhạy cảm hơn không?**
3. **Ai sẽ đọc field, lưu trong bao lâu, và có kiểm soát được việc trích xuất không?**

Ví dụ kiểm toán cập nhật địa chỉ giao hàng:

Không nên mặc định ghi:

~~~json
{
  "oldAddress":"12 Example Street, Hanoi",
  "newAddress":"34 Another Street, Hanoi"
}
~~~

Có thể đủ để ghi:

~~~json
{
  "eventType":"SHIPPING_ADDRESS_UPDATED",
  "resource":{"type":"order","id":"ORD-42"},
  "changedFields":["shippingAddress"],
  "beforeVersion":17,
  "afterVersion":18,
  "outcome":"committed"
}
~~~

Nếu cần đối chiếu giá trị cũ/mới phục vụ tranh chấp, lưu chúng ở **kho dữ liệu bảo vệ chuyên biệt** với quyền truy cập hẹp, thay vì sao chép vào mọi audit index; audit có thể tham chiếu tới bản ghi bảo vệ đó.

### 9.2. Pseudonymization khác anonymization

- **Pseudonymization:** thay định danh trực tiếp bằng mã/token; vẫn có thể nhận diện lại nếu có bảng đối chiếu hoặc dữ liệu bổ trợ.
- **Anonymization thực sự:** dữ liệu không còn có thể xác định cá nhân theo phương pháp và bối cảnh đánh giá thích hợp.
- **Hash của email/số điện thoại:** chưa chắc là ẩn danh, vì tập giá trị có thể đoán được và hash có thể bị thử từ điển.

Do đó, không ghi `emailHash` rồi kết luận audit không còn chứa dữ liệu cá nhân. Quyền riêng tư cần được đánh giá trên cả **khả năng liên kết và tái nhận diện**.

### 9.3. Dữ liệu nào được tự do chuyển qua hệ thống kiểm toán?

Không có quy tắc “nếu event cần điều tra thì được tự do gom dữ liệu”. Mỗi loại dữ liệu nên có:

- **Mục đích xử lý** và người chịu trách nhiệm.
- **Phạm vi người được đọc**.
- **Vùng lưu trữ và khu vực dữ liệu** khi có yêu cầu.
- **Thời hạn lưu/điều kiện xóa**.
- **Cách đáp ứng yêu cầu riêng tư**, bao gồm giới hạn trích xuất và truy vấn.

Chi tiết pháp lý tùy khu vực và lĩnh vực; bài học tập trung vào thiết kế kỹ thuật, không thay thế tư vấn pháp lý hoặc chính sách của tổ chức.

## 10. Quyết định phân quyền phải có bằng chứng đáng tin

Một audit event ghi `authorization.decision = allow` chỉ hữu ích nếu quyết định ấy thực sự đến từ **thành phần phân quyền đáng tin**.

### 10.1. Quy trình đúng

~~~mermaid
flowchart TD
    A["Request API"] --> B["Xác thực principal"]
    B --> C["Xác định resource + tenant"]
    C --> D{"Kiểm tra quyền hành động"}
    D -- "Deny" --> E["Từ chối trước thực thi"]
    E --> F["Audit: AUTHORIZATION_DENIED"]
    D -- "Allow" --> G["Validate nghiệp vụ"]
    G --> H{"Thực thi thành công?"}
    H -- "Có" --> I["Commit state + audit outbox"]
    H -- "Không" --> J["Audit: REJECTED/FAILED/UNKNOWN phù hợp"]
    I --> K["Audit: COMMITTED"]
~~~

Không nên để client gửi `allowed=true` hoặc `role=admin` rồi sao chép thẳng vào audit. Phải dùng **kết quả kiểm tra policy trên server**, kèm policy identifier/version nếu có.

### 10.2. BOLA và BFLA

Trong API, hai nhóm lỗi phân quyền phổ biến:

- **Broken Object Level Authorization (BOLA):** caller có quyền gọi endpoint nhưng truy cập tài nguyên không thuộc quyền.
- **Broken Function Level Authorization (BFLA):** caller truy cập một chức năng/hành động mà role hoặc scope không cho phép.

Ví dụ caller có `refunds:read` nhưng gửi `POST /refunds/REF-42/approvals`, hệ thống phải kiểm tra **quyền phê duyệt** và **quyền trên REF-42**. Audit phải giúp điều tra cả hai kiểu từ chối mà **không tiết lộ tài nguyên thuộc tenant khác**.

### 10.3. Không tiết lộ tồn tại tài nguyên trong lỗi/audit tra cứu

Nếu một request `GET /tenants/B/refunds/REF-42` từ tenant A bị chặn, response có thể dùng 403 hoặc 404 tùy chính sách không tiết lộ. Audit nội bộ có thể ghi lý do từ chối đã xác minh, nhưng **người xem audit** cũng phải có quyền tương ứng. Không để một endpoint `/audit-events?resourceId=...` vô tình lộ rằng tài nguyên ở tenant khác tồn tại.

## 11. Cô lập multi-tenant trong ghi và đọc audit

### 11.1. Mỗi event cần gắn với phạm vi tenant

Ví dụ:

~~~json
{
  "tenantId":"TENANT-81",
  "actor":{"principalId":"USER-71"},
  "resource":{"type":"refund","id":"REF-42"},
  "eventType":"REFUND_APPROVAL_COMMITTED"
}
~~~

Nhưng `tenantId` chỉ có giá trị kiểm soát nếu được xác định từ **ngữ cảnh tin cậy và quyền đã kiểm tra**. Một payload có `tenantId` giả mạo không được cấp quyền ghi audit vào partition của tenant khác.

### 11.2. Quyền ghi và quyền xem phải tách biệt

| Chủ thể | Quyền hợp lý |
| --- | --- |
| Refund Workflow | Append event kiểm toán của phạm vi hoạt động mình |
| Audit Collector | Nhận, kiểm tra schema, phân vùng và lưu event |
| Security Analyst | Truy vấn event được ủy quyền theo mục đích điều tra |
| Tenant Admin | Có thể xem một phần lịch sử thuộc tenant, không mặc định xem thông tin nội bộ |
| Application Developer | Không mặc định xem mọi event production nhạy cảm |
| Audit Storage Operator | Vận hành hạ tầng, không cần đọc plaintext dữ liệu nghiệp vụ |

**Phân tách trách nhiệm (separation of duties)** giúp giảm khả năng một actor vừa gây thay đổi vừa xóa bằng chứng liên quan.

### 11.3. Truy vấn audit không được vượt tenant

Không nên xây API:

~~~http
GET /v1/audit-events?tenantId=TENANT-OTHER HTTP/1.1
Authorization: Bearer <redacted>
~~~

rồi chỉ lấy `tenantId` từ query để lọc. Server phải kiểm tra caller có quyền truy cập audit của tenant được yêu cầu, và không coi query parameter là nguồn xác thực scope.

Nếu tổ chức cần **cross-tenant investigation**, đó phải là một quyền riêng có audit tiếp theo, quy trình phê duyệt và giới hạn mục đích rõ.

### 11.4. Index, cache và export cũng phải cô lập

Ngay cả khi truy vấn database đúng, dữ liệu audit vẫn có thể lộ qua:

- Cache key không gắn tenant/security scope.
- Search index dùng chung nhưng thiếu kiểm soát document-level.
- Signed export URL thời hạn quá dài hoặc có thể đoán.
- Download báo cáo không xác thực ở endpoint riêng.
- Background job gửi kết quả sai recipient.

Thiết kế cần kiểm soát **đường đọc từ storage đến export**, không chỉ mỗi HTTP GET chính.

## 12. Audit access cũng là một hành động nhạy cảm

Một hệ thống audit có thể ghi rất nhiều dữ liệu về nhân viên, khách hàng và hoạt động quản trị. Vì vậy **người đọc audit** cũng cần để lại dấu vết.

Ví dụ:

~~~json
{
  "eventType":"AUDIT_REPORT_EXPORTED",
  "eventId":"AUD-3100",
  "actor":{"principalId":"SEC-ANALYST-8"},
  "scope":{
    "tenantId":"TENANT-81",
    "from":"2026-11-01T00:00:00Z",
    "to":"2026-11-27T23:59:59Z"
  },
  "reasonCode":"INCIDENT_INVESTIGATION",
  "caseId":"INC-204",
  "result":{"rowCount":812},
  "outcome":"completed"
}
~~~

Không cần log nội dung từng dòng đã export vào một event audit khác. Điều quan trọng là biết **ai đã truy xuất/xuất phạm vi nào, có căn cứ gì và kết quả gì**.

Đối với event kiểm toán việc đọc audit:

- Tránh tạo vòng lặp vô hạn “đọc một audit event sinh audit event khác rồi lại đọc...”.
- Chọn phạm vi ghi và nguồn lưu độc lập phù hợp.
- Không cho người xem audit tự sửa/xóa event cho các lần xem của chính mình.
- Có thể cần cơ chế phê duyệt cho export quy mô lớn hoặc break-glass.

## 13. Tính toàn vẹn: audit phải khó bị sửa hoặc xóa âm thầm

Một audit trail phục vụ điều tra cần khả năng nhận diện **mất, sửa, thêm hoặc đảo thứ tự sự kiện**, trong phạm vi hệ thống cam kết.

### 13.1. Append-only và immutable retention

Các cơ chế thường dùng:

- **Append-only** ở tầng ứng dụng: producer chỉ được ghi event mới, không update event cũ.
- **Object lock/WORM** hoặc storage hỗ trợ retention bất biến theo chính sách.
- Tách **audit account/project** khỏi tài khoản ứng dụng.
- Phân quyền ghi, đọc, vận hành và xóa theo **nhiệm vụ khác nhau**.
- Bản sao/backup an toàn để khôi phục sau sự cố.

**Append-only API không tự biến storage thành bất khả sửa.** Một người có quyền quản trị database vẫn có thể thay dữ liệu nếu không có lớp kiểm soát bổ sung.

### 13.2. Hash chain và dấu phát hiện sửa đổi

Một thiết kế có thể nối các event:

~~~text
H0 = anchor
H1 = HASH(H0 || canonical(event1))
H2 = HASH(H1 || canonical(event2))
H3 = HASH(H2 || canonical(event3))
~~~

Nếu event2 bị sửa sau khi chuỗi đã được neo đúng, việc kiểm chứng `H2` và các hash tiếp theo có thể phát hiện thay đổi.

Nhưng cần hiểu hạn chế:

- Nếu attacker sửa cả log **và toàn bộ hash không có trust anchor**, chuỗi có thể bị viết lại.
- Hash chain cần **thứ tự xác định và canonical serialization**; JSON thay đổi whitespace/thứ tự key có thể làm hash khác nếu không canonicalize.
- Có thể cần **ký/HMAC các mốc** hoặc gửi anchor ra hệ thống độc lập với quyền tách biệt.
- Hệ thống nhiều shard/partition cần quy tắc chuỗi theo từng partition hoặc Merkle tree phù hợp.
- Hash chỉ giúp **phát hiện thay đổi**, không tự khôi phục event đã mất.

### 13.3. Chống giả mạo nguồn phát

Nếu collector cho phép bất kỳ service gửi:

~~~json
{"eventType":"ADMIN_APPROVED","actorId":"CEO","outcome":"committed"}
~~~

thì một service bị chiếm có thể tạo audit giả. Cần:

- Xác thực workload phát event.
- Phân quyền **producer nào được phát event type nào**.
- Gắn `sourcePrincipal` từ kết nối hoặc hệ thống tin cậy, không chỉ từ payload.
- Kiểm tra schema, dấu thời gian, event ID và quota.
- Có thể ký event hoặc lô event ở nguồn đáng tin với quản lý khóa thích hợp.

**Bằng chứng chỉ mạnh bằng ranh giới tin cậy nơi nó được tạo ra.** Một sự kiện có chữ ký của service bị chiếm không tự chứng minh hành động là hợp pháp; nó giúp xác định sự kiện được ghi bằng credential của service nào.

## 14. Ghi audit và commit nghiệp vụ: tránh “đã thay đổi nhưng không có bằng chứng”

Một lỗi kiến trúc:

~~~text
1. Update refund trạng thái approved trong DB
2. Commit thành công
3. Gửi event audit qua network
4. Process crash trước bước 3
~~~

Kết quả: thay đổi nhạy cảm đã được thực hiện nhưng **audit event có thể mất**.

### 14.1. Transactional outbox

Khi trạng thái nghiệp vụ và outbox nằm trong **cùng một database transaction**, có thể ghi cả hai nguyên tử:

~~~text
BEGIN TRANSACTION
  -- Kiểm tra version, nghiệp vụ, quyền trong ranh giới phù hợp
  UPDATE refunds SET status='approved', version=18 WHERE id='REF-42' ...
  INSERT INTO audit_outbox(event_id, event_type, sanitized_payload, ...)
    VALUES('AUD-91', 'REFUND_APPROVAL_COMMITTED', <safe-fields>, ...)
COMMIT

Audit publisher:
  đọc audit_outbox chưa được xác nhận
  gửi đến collector
  đánh dấu đã gửi hoặc retry có kiểm soát
~~~

Điều kiện:

- Transaction thật sự bao gồm **ghi trạng thái và outbox**.
- Audit payload chỉ chứa **trường đã được cho phép**, không lưu raw body vào outbox.
- Publisher có retry và **stable event ID**.
- Collector/destination xử lý trùng theo event ID.
- Có giám sát queue backlog, dead-letter và thời gian chậm phát.

Outbox giảm nguy cơ “commit rồi mất event”, nhưng **không tự cho exactly-once delivery**. Publisher có thể gửi thành công rồi crash trước khi đánh dấu; lúc chạy lại sẽ gửi lần nữa. Consumer phải deduplicate.

### 14.2. Event bị từ chối trước transaction phải ghi ở đâu?

Một request bị 403 thường **không đi vào transaction cập nhật resource**. Cần một đường ghi security/audit event riêng:

~~~text
Authentication / Authorization
   |
   +-- denied -> security audit collector (bounded, trusted)
   |
   +-- allowed -> transaction + audit outbox
~~~

Không nên giả vờ mọi denied event được bảo đảm theo cùng cơ chế transaction như committed events. Hợp đồng kiểm toán cần chỉ ra **mức bền vững và giới hạn** cho từng loại.

### 14.3. Khi audit không khả dụng, cho thực thi hay từ chối?

Không có lựa chọn “fail-open” hoặc “fail-closed” chung cho mọi hành động:

| Hành động | Cân nhắc thiết kế |
| --- | --- |
| Cấp quyền admin, thay policy bảo mật, hoàn tiền lớn | Có thể yêu cầu bằng chứng durable trước/đồng thời với commit; nếu không đáp ứng thì **không thực thi** |
| Request đọc tài nguyên công khai | Không cần từ chối mọi request chỉ vì audit collector tạm lỗi |
| Sự kiện bị từ chối với lưu lượng tấn công lớn | Cần cơ chế giới hạn tài nguyên và tổng hợp, không để logging trở thành DoS |
| Job bất đồng bộ | Có thể lưu yêu cầu và audit outbox bền vững, xử lý phát event sau |

Điều phải tránh là tuyên bố audit **không mất sự kiện** trong khi ứng dụng thực tế chỉ gửi best-effort qua network sau commit.

## 15. Idempotency, retry và event audit trùng

Với một action như phê duyệt hoàn tiền:

1. Client gửi POST với `Idempotency-Key`.
2. Server commit approval và audit outbox.
3. Response bị mất do mạng.
4. Client retry cùng key.

Nếu server xử lý đúng idempotency, thao tác nghiệp vụ không tạo approval lần hai. Audit cần phân biệt:

- **Một sự kiện commit** cho trạng thái nghiệp vụ đã thay đổi.
- **Nhiều request attempts** do client retry, nếu việc ghi nhận attempts là yêu cầu.
- **Một operation ID** liên kết các attempts với cùng ý định.

Ví dụ:

~~~json
{
  "eventType":"REFUND_APPROVAL_COMMITTED",
  "eventId":"AUD-COMMIT-91",
  "operationId":"OP-991",
  "resourceId":"REF-42",
  "outcome":"committed"
}
~~~

Một retry sau commit có thể tạo event riêng:

~~~json
{
  "eventType":"IDEMPOTENT_REQUEST_REPLAYED",
  "eventId":"AUD-REPLAY-92",
  "operationId":"OP-991",
  "requestId":"REQ-925",
  "outcome":"replayed_existing_result"
}
~~~

Không nên tính hai event này thành **hai lần hoàn tiền** trong dashboard. Cần định nghĩa **đơn vị đếm**: request attempt, business operation, state transition hay downstream effect.

### 15.1. Deduplicate audit bằng key nào?

| Trường hợp | Khóa thích hợp |
| --- | --- |
| Collector nhận lặp cùng một event do publisher retry | `eventId` |
| Nhiều request cùng ý định nghiệp vụ | `operationId` hoặc idempotency key đã được chuẩn hóa |
| Một tài nguyên thay đổi nhiều phiên bản | `resourceId + resourceVersion` cho event commit duy nhất theo mô hình |
| Cùng một actor gọi nhiều lần khác nhau hợp lệ | Không dedup chỉ theo actor/action |

Đặc biệt, không chỉ dùng `resourceId` để dedup: một refund có thể đi qua nhiều trạng thái hợp lệ, và audit cần giữ **mọi chuyển trạng thái**.

## 16. Audit của batch, async job và thao tác có nhiều hệ thống

Với các tác vụ như export 10.000 hồ sơ hoặc thay quyền cho 500 người dùng, một HTTP 202 không đủ mô tả tác dụng phụ cuối.

### 16.1. Ghi event ở nhiều cấp

| Cấp | Event gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Request** | `BULK_ROLE_CHANGE_REQUESTED` | Caller bắt đầu yêu cầu |
| **Authorization** | `BULK_ROLE_CHANGE_ALLOWED/DENIED` | Policy cho phép hoặc chặn |
| **Job** | `BULK_ROLE_CHANGE_ACCEPTED` | Job đã được lưu để xử lý |
| **Item** | `ROLE_GRANTED` / `ROLE_CHANGE_REJECTED` | Kết quả trên từng principal |
| **Summary** | `BULK_ROLE_CHANGE_COMPLETED_WITH_ERRORS` | Trạng thái tổng sau khi biết kết quả |
| **Reconciliation** | `BULK_ROLE_CHANGE_RECONCILED` | Những kết quả bất định đã được xác minh |

Nếu kết quả từng item quá nhiều, có thể lưu theo **dòng kết quả có cấu trúc** và một audit event tổng tham chiếu tới artifact bất biến được bảo vệ. Nhưng phải bảo đảm **tra cứu lại được item nhạy cảm cụ thể** trong thời hạn cam kết.

### 16.2. Audit không tự giải quyết distributed transaction

Ví dụ:

~~~text
Order DB: hoàn tiền được duyệt
Payment provider: timeout, chưa rõ đã hoàn tiền chưa
Notification service: đã gửi email
~~~

Không thể ghi `REFUND_COMPLETED` như thể mọi hệ thống đã nhất quán chỉ vì workflow đã bắt đầu. Audit cần mô tả **phạm vi kết quả** và các event điều chỉnh:

- `REFUND_APPROVAL_COMMITTED`.
- `REFUND_SETTLEMENT_PENDING_RECONCILIATION`.
- `REFUND_SETTLEMENT_CONFIRMED` hoặc `REFUND_SETTLEMENT_FAILED` sau xác minh.

Nếu có **compensation**, ghi cả lý do, operation liên quan và kết quả bù trừ, không sửa xóa event lịch sử cũ để làm hệ thống trông như chưa có lỗi.

## 17. Bảo vệ audit storage, truy vấn và export

### 17.1. Các lớp bảo vệ

| Lớp | Yêu cầu |
| --- | --- |
| **Transport** | TLS, xác thực service và ranh giới tin cậy rõ |
| **Ingestion** | Schema validation, producer authorization, hạn chế kích thước/tốc độ |
| **Storage** | Mã hóa at rest, IAM tối thiểu, policy retention và backup |
| **Integrity** | Append-only/immutable retention và tamper-evidence theo nhu cầu |
| **Index/search** | Tenant/resource filtering, masking và giới hạn truy vấn |
| **Export** | Quyền riêng, lý do, TTL ngắn, bảo vệ file và audit việc export |
| **Operations** | Phân tách nhiệm vụ, giám sát truy cập quản trị và thao tác phá hủy |

### 17.2. Mã hóa không thay thế quyền truy cập

Mã hóa at rest bảo vệ dữ liệu khi một số lớp lưu trữ bị lộ. Nhưng nếu một tài khoản ứng dụng có quyền đọc toàn bộ audit index, dữ liệu vẫn có thể bị trích xuất thông qua API hợp lệ. Cần **IAM, authorization theo tenant, field-level controls và giám sát sử dụng**.

Các khóa mã hóa phải được quản lý bằng KMS/HSM hoặc cơ chế tương đương phù hợp. Không lưu encryption key cùng chỗ với ciphertext mà không có ranh giới bảo vệ.

### 17.3. Truy vấn audit có thể là API riêng

~~~http
GET /v1/audit-events?resourceType=refund&resourceId=REF-42&limit=50 HTTP/1.1
Host: audit.example.com
Authorization: Bearer <redacted>
Accept: application/json
~~~

Một response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items":[
    {
      "eventId":"AUD-91",
      "eventType":"REFUND_APPROVAL_COMMITTED",
      "occurredAt":"2026-11-27T09:14:23Z",
      "actorId":"USER-71",
      "resourceId":"REF-42",
      "outcome":"committed"
    }
  ],
  "page":{
    "nextCursor":null
  }
}
~~~

Với một hệ thống nhiều tenant, server phải xác minh caller được phép xem `REF-42` và loại event này. `Cache-Control: no-store` giúp hạn chế caching chuẩn nhưng **không thay thế** yêu cầu bảo vệ logs, bản export và client-side storage.

### 17.4. Phân trang audit và thứ tự sự kiện

Audit thường là chuỗi theo thời gian; nhiều event có cùng timestamp. API nên có **thứ tự xác định** như `occurredAt DESC, eventId DESC` hoặc sequence theo partition, không chỉ sort timestamp có thể trùng.

Nếu đang điều tra trong lúc event mới tiếp tục được ghi, trang offset có thể trùng/bỏ sót. Có thể dùng **cursor/keyset**, snapshot hoặc khoảng thời gian cố định tùy yêu cầu. Cần phân biệt:

- `occurredAt`: thời gian tại producer.
- `recordedAt`: thời gian collector lưu.
- **Ordering/sequence**: thứ tự có thể cam kết trong phạm vi nào.

Không tuyên bố thứ tự toàn cục chính xác giữa mọi dịch vụ phân tán chỉ vì timestamp đã được đồng bộ; clock skew, propagation và retry vẫn tồn tại.

## 18. Thời hạn lưu, quyền riêng tư và hủy dữ liệu audit

Không nên áp dụng “giữ audit vĩnh viễn” như mặc định. Lưu lâu làm tăng rủi ro rò rỉ, chi phí, trách nhiệm bảo vệ và xung đột với các yêu cầu dữ liệu cá nhân.

### 18.1. Phân loại retention theo mục đích

Một chính sách có thể phân loại:

| Loại dữ liệu | Mục đích | Cách quản lý |
| --- | --- | --- |
| Security login attempts | Phát hiện tấn công, điều tra | Retention vừa đủ, có thể tổng hợp/lược bớt nếu phù hợp |
| Quyết định cấp quyền admin | Kiểm toán thay đổi quyền | Cần truy vết dài hơn theo rủi ro/chính sách |
| Giao dịch tài chính | Đối soát và kiểm toán | Theo nghĩa vụ nghiệp vụ/pháp lý áp dụng |
| Debug traces | Chẩn đoán kỹ thuật | Thường ngắn hơn, lọc PII mạnh |
| Audit export records | Giám sát việc truy xuất dữ liệu audit | Có hạn mức và quản lý riêng |

Không đưa ra thời hạn cụ thể nếu chưa có yêu cầu thực tế. Các mốc retention cần được quyết định bởi chủ sở hữu dữ liệu, bảo mật, tuân thủ và yêu cầu hợp đồng liên quan.

### 18.2. Immutability và quyền xóa dữ liệu phải được thiết kế đồng thời

Một kho WORM không thể “xóa tùy ý” trước khi hết retention, trong khi một số dữ liệu có thể chịu yêu cầu xóa/giảm thiểu theo chính sách riêng tư.

Hướng thiết kế có thể gồm:

- **Không ghi PII thô ngay từ đầu**, giảm khả năng xung đột.
- Lưu định danh thay thế và giữ bảng liên kết nhạy cảm trong kho có quyền/retention riêng.
- Tách các trường dữ liệu cần lưu bằng chứng khỏi những giá trị có thể xóa/ẩn.
- Định nghĩa cơ chế hết hạn, legal hold, xóa và audit hành động xóa theo chính sách.
- Cân nhắc **crypto-shredding** trong các kiến trúc mã hóa phân vùng, nhưng phải đánh giá bản sao, chỉ mục, backup và khả năng phục hồi; hủy key không mặc nhiên bảo đảm mọi bản sao biến mất.

Không hứa đồng thời “event bất biến tuyệt đối không bao giờ xóa” và “mọi dữ liệu người dùng sẽ xóa tức thì ở mọi bản sao” nếu kiến trúc không thể đáp ứng.

### 18.3. Sự kiện audit được chỉnh sửa thế nào?

Nếu một sự kiện ghi sai vì bug, không nên **sửa lén bản ghi gốc**. Có thể phát event **correction/superseding**:

~~~json
{
  "eventType":"AUDIT_RECORD_CORRECTED",
  "eventId":"AUD-901",
  "correctsEventId":"AUD-91",
  "correctionCode":"MISCLASSIFIED_OUTCOME",
  "authorizedBy":"AUDIT-ADMIN-7",
  "occurredAt":"2026-11-27T12:00:00Z"
}
~~~

Quy trình correction cần quyền riêng và bản ghi giải thích. Vẫn cần xem xét trường hợp **phải xóa dữ liệu riêng tư theo yêu cầu áp dụng**, không thể lấy “append-only” làm lý do bỏ qua chính sách xử lý dữ liệu.

## 19. Độ tin cậy và hiệu năng của đường ghi audit

### 19.1. Vì sao audit pipeline có thể làm nghẽn API?

Nếu mỗi request đều chờ gọi audit collector qua mạng:

- Latency của API bị cộng thêm.
- Khi collector chậm, worker/API connection có thể bị giữ.
- Khi collector lỗi, một số thao tác nhạy cảm cần bị chặn, gây gián đoạn có chủ đích.
- Khi bị tấn công bằng request sai, số event deny có thể tăng đột biến.

Thiết kế nên phân loại:

- Event nào **bắt buộc durable đồng thời với commit**.
- Event nào có thể **queue/publish bất đồng bộ** sau khi ghi durable.
- Event nào có thể tổng hợp hoặc giới hạn do quá nhiều attempt.

### 19.2. Backpressure và sự kiện bị mất

Một collector có queue giới hạn cần chính sách khi queue đầy:

| Cách xử lý | Hậu quả | Phù hợp khi |
| --- | --- | --- |
| **Reject hành động nhạy cảm** | Bảo toàn yêu cầu có bằng chứng, nhưng giảm availability | Chính sách bắt buộc audit durable |
| **Ghi vào outbox bền vững** | Decouple publish, cần disk/quota và worker phục hồi | Có transaction và dung lượng quản lý được |
| **Buffer trong bộ nhớ** | Nhanh, nhưng mất event khi process crash | Chỉ khi chấp nhận mất theo yêu cầu |
| **Drop/sampling** | Có thể mất bằng chứng riêng lẻ | Chỉ cho telemetry ít quan trọng, không dùng bừa cho hành động cần kiểm toán |
| **Tổng hợp deny flood** | Giảm tải trong tấn công | Cần giữ đủ tín hiệu bảo mật và định nghĩa cách tổng hợp |

Không thể vừa tuyên bố **“không mất bất kỳ audit event nào”** vừa sử dụng buffer RAM rồi bỏ khi đầy mà không có phương án phục hồi.

### 19.3. SLO và metrics cần đo

- Tỷ lệ hành động nhạy cảm có audit event phù hợp.
- Số event outbox chưa publish và độ tuổi lâu nhất.
- Độ trễ từ `occurredAt` đến `recordedAt`.
- Số event bị từ chối do sai schema/producer không có quyền.
- Số event trùng được dedup.
- Lỗi toàn vẹn, chênh lệch event count và kết quả business.
- Tỷ lệ export/đọc audit bất thường.
- Số lần event có trường bị redaction từ chối hoặc phát hiện canary secret trong môi trường kiểm thử.

Không đưa `actorId`, email hoặc raw token làm **nhãn metric có cardinality không giới hạn**. Chúng có thể nằm trong log có quyền kiểm soát và TTL phù hợp, không phải label công khai của hệ thống monitoring.

## 20. Case study: phê duyệt hoàn tiền với người khởi tạo và người phê duyệt khác nhau

### 20.1. Yêu cầu nghiệp vụ

Một doanh nghiệp cần:

- Nhân viên hỗ trợ có quyền tạo **refund request**.
- Người quản lý tài chính có quyền **approve**.
- Người tạo yêu cầu không được tự phê duyệt chính yêu cầu của mình (*four-eyes principle*).
- Hoàn tiền thật sự được thực hiện qua một payment provider.
- Có thể điều tra một lần duyệt, lỗi network hoặc hành vi vượt quyền.
- Không lưu token, thông tin thẻ hoặc ghi chú riêng tư trong audit.

### 20.2. Tách thao tác và sự kiện

~~~text
POST /v1/refund-requests
  -> tạo yêu cầu, audit REFUND_REQUEST_CREATED

POST /v1/refund-requests/{id}/approvals
  -> kiểm tra quyền và người duyệt khác người tạo
  -> commit approval + audit outbox
  -> audit REFUND_APPROVAL_COMMITTED

POST /v1/refund-operations
  -> tạo lệnh tới payment provider có idempotency
  -> audit REFUND_SETTLEMENT_REQUESTED

Provider callback hoặc reconciliation
  -> audit REFUND_SETTLEMENT_CONFIRMED / FAILED / UNKNOWN
~~~

Mỗi mã event phản ánh **một mốc khác nhau**. Không sử dụng chung một trạng thái `success` cho cả approval nội bộ và settlement bên ngoài.

### 20.3. Ví dụ kiểm tra quyền

~~~text
principal = trustedAuthContext.principalId
refund = loadRefundWithinAuthorizedTenant(request.refundId)

requirePermission(principal, "refund.approve", refund)
require(principal != refund.createdBy)
require(refund.status == "pending_approval")
requireValidRequestVersion(request.ifMatch, refund.version)

transaction:
    refund.status = "approved"
    refund.approvedBy = principal
    refund.version += 1
    appendOutbox(sanitizedApprovalAuditEvent)
commit
~~~

Đây là pseudocode mô tả ý định. Triển khai thực phải phối hợp kiểm tra **concurrency** với transaction/conditional update để hai người không cùng approve từ một phiên bản cũ.

### 20.4. Một response HTTP và audit tương ứng

~~~http
POST /v1/refund-requests/REF-42/approvals HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
If-Match: "refund-v17"
Idempotency-Key: approve-REF-42-A1

{"decision":"approve","reasonCode":"CUSTOMER_DISPUTE_RESOLVED"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "refund-v18"

{"id":"REF-42","status":"approved"}
~~~

Audit:

~~~json
{
  "eventType":"REFUND_APPROVAL_COMMITTED",
  "actor":{"principalId":"MANAGER-71","type":"human"},
  "tenantId":"TENANT-81",
  "resource":{"type":"refund","id":"REF-42"},
  "action":"refund.approve",
  "authorization":{
    "decision":"allow",
    "policyVersion":"v7"
  },
  "effect":{
    "previousStatus":"pending_approval",
    "newStatus":"approved",
    "previousVersion":17,
    "newVersion":18
  },
  "outcome":"committed",
  "reasonCode":"CUSTOMER_DISPUTE_RESOLVED",
  "correlation":{"operationId":"OP-991","requestId":"REQ-923"}
}
~~~

Không cần đưa `Authorization` hoặc số thẻ vào bằng chứng approval.

### 20.5. Trường hợp bị từ chối vì tự phê duyệt

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/approval-not-permitted",
  "title":"Approval is not permitted",
  "status":403
}
~~~

Audit được ghi như **attempt bị chặn**:

~~~json
{
  "eventType":"REFUND_APPROVAL_REJECTED",
  "actor":{"principalId":"USER-52"},
  "resource":{"type":"refund","id":"REF-42"},
  "authorization":{"decision":"deny","reasonCode":"SELF_APPROVAL_FORBIDDEN"},
  "outcome":"rejected_before_execution"
}
~~~

Không được ghi `approved` vào tài nguyên. Client không được suy rằng “HTTP request đến server” là một lần phê duyệt.

### 20.6. Trường hợp settlement timeout

Sau khi approval commit, payment provider có thể timeout. Audit phải giữ:

~~~json
{
  "eventType":"REFUND_SETTLEMENT_PENDING_RECONCILIATION",
  "resource":{"type":"refund","id":"REF-42"},
  "operationId":"PAY-OP-91",
  "outcome":"unknown",
  "reasonCode":"DOWNSTREAM_RESPONSE_MISSING"
}
~~~

Sau đối soát, server phát event kết quả cuối. **Không viết lại event “unknown” thành “success”**; giữ chuỗi lịch sử và thêm mốc xác minh mới.

## 21. Ví dụ thứ hai: kiểm toán thay đổi quyền và secret

### 21.1. Thay vai trò quản trị

Một API:

~~~http
PUT /v1/tenants/TENANT-81/users/USER-91/role-bindings/admin HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json

{"enabled":true,"justificationCode":"INCIDENT_RESPONSE"}
~~~

Audit tối thiểu hữu ích:

~~~json
{
  "eventType":"ROLE_BINDING_GRANTED",
  "tenantId":"TENANT-81",
  "actor":{"principalId":"ADMIN-71"},
  "target":{"principalId":"USER-91"},
  "role":"admin",
  "action":"role.grant",
  "reasonCode":"INCIDENT_RESPONSE",
  "policyVersion":"v12",
  "outcome":"committed",
  "operationId":"ROLE-OP-92"
}
~~~

Các trường `actor` và `target` phải **khác khái niệm**. Nếu chỉ ghi `USER-91` mà không cho biết đó là người được cấp role hay người thực hiện, bằng chứng không đủ.

### 21.2. Cấp/revoke API key

Audit có thể ghi:

~~~json
{
  "eventType":"API_KEY_REVOKED",
  "actor":{"principalId":"SECURITY-ADMIN-7"},
  "credentialId":"CRED-91",
  "ownerService":"orders-production",
  "scope":["payments:create"],
  "reasonCode":"SUSPECTED_COMPROMISE",
  "outcome":"committed",
  "operationId":"KEY-OP-91"
}
~~~

**Không ghi giá trị API key**, không lưu secret dưới dạng Base64 để “dễ kiểm tra”. Cần phân biệt `CREDENTIAL_REVOKED_IN_CONTROL_PLANE` và `CREDENTIAL_REVOCATION_EFFECTIVE_IN_ALL_VERIFIERS` nếu có thời gian lan truyền.

### 21.3. Break-glass và quyền khẩn cấp

Nếu có cơ chế truy cập khẩn cấp vượt quy trình thông thường:

- Yêu cầu **lý do/case ID** và thời hạn truy cập.
- Áp dụng xác thực mạnh theo chính sách.
- Ghi audit cho **grant, usage và revoke**.
- Thông báo người giám sát hoặc kiểm tra hậu kỳ.
- Không cho chính actor khẩn cấp tự xóa bằng chứng.

Không dùng cơ chế break-glass như đường tắt thường xuyên cho các thao tác thiếu quyền.

## 22. Tài liệu API và schema audit nên công bố gì?

OpenAPI của endpoint nghiệp vụ cần mô tả:

- **Scope/role** được yêu cầu.
- Điều kiện trên tài nguyên, như trạng thái trước khi approve và tenant isolation.
- Kết quả HTTP 200/201/202/204/401/403/409/412/422 phù hợp.
- `Idempotency-Key` hoặc `If-Match` nếu được hỗ trợ.
- Operation resource/status nếu kết quả chạy nền.
- Trường correlation ID được server trả hoặc chấp nhận theo chuẩn nội bộ.

Nhưng **API public thường không cần công bố toàn bộ sơ đồ audit nội bộ**. Nếu cung cấp Audit API cho tenant/admin, phải công bố schema, quyền xem và sự khác nhau giữa sự kiện business, attempt và correction.

### 22.1. JSON Schema rút gọn cho audit event

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "occurredAt",
    "actor",
    "action",
    "outcome"
  ],
  "properties": {
    "eventId": {"type":"string","minLength":1},
    "eventType": {"type":"string","minLength":1},
    "occurredAt": {"type":"string","format":"date-time"},
    "actor": {
      "type":"object",
      "required":["principalId"],
      "properties":{
        "principalId":{"type":"string","minLength":1}
      },
      "additionalProperties":false
    },
    "tenantId":{"type":"string"},
    "action":{"type":"string","minLength":1},
    "outcome":{
      "type":"string",
      "enum":[
        "committed",
        "rejected_before_execution",
        "pending",
        "unknown",
        "failed"
      ]
    },
    "operationId":{"type":"string"}
  },
  "additionalProperties":false
}
~~~

Đây là **schema đơn giản để minh họa allowlist**, không bao gồm mọi field trong ví dụ lớn. Trong JSON Schema, `format: date-time` là annotation/validation tùy cấu hình validator và dialect; phải kiểm tra toolchain thực tế. Nếu một hệ thống dùng enum outcome mở rộng, cần chính sách tương thích rõ trước khi phát giá trị mới; không tự mặc định mọi consumer sẽ hiểu.

### 22.2. Định nghĩa schema cho từng event type

Thay vì một object `details` bất kỳ:

~~~json
{"eventType":"WHATEVER","details":{"anything":"anything"}}
~~~

nên có schema theo loại:

- `REFUND_APPROVAL_COMMITTED` cần `refundId`, actor, decision, version và operation.
- `ROLE_BINDING_GRANTED` cần target principal, role, scope và nguồn phê duyệt.
- `SERVICE_CREDENTIAL_ISSUED` cần credential ID, owner và scope nhưng cấm secret.
- `PERSONAL_DATA_EXPORTED` cần actor, mục đích, phạm vi và artifact ID, không phải dữ liệu xuất.

Khi schema tiến hóa, sử dụng `eventSchemaVersion`, khả năng đọc phiên bản cũ và kế hoạch xử lý field mới. Audit là dữ liệu lưu lâu; thay đổi schema có thể ảnh hưởng **công cụ điều tra sau nhiều năm**, không chỉ client thời điểm hiện tại.

## 23. Threat model cho audit pipeline

| Đe dọa | Cách xảy ra | Kiểm soát cần có |
| --- | --- | --- |
| **Secret leakage** | Log raw headers/body | Allowlist, redaction từ nguồn, kiểm thử canary |
| **PII overcollection** | Ghi full profile vào event | Data minimization, schema, phân loại field |
| **Cross-tenant leakage** | Audit query lọc tenant bằng param tự chọn | Authz theo tenant trên mỗi request/export |
| **Log injection** | User đưa newline/JSON đặc biệt vào note rồi phá định dạng log | Structured encoding, giới hạn/escape input |
| **Event forgery** | Producer giả tạo event có actor admin | Xác thực producer, trusted context, event type permissions |
| **Tampering** | Admin DB sửa/xóa event | WORM/append-only, phân tách nhiệm vụ, integrity anchors |
| **Event loss** | Business commit xong process crash trước publish | Transactional outbox và giám sát lag |
| **Duplicate events** | Publisher retry sau mất ACK | Stable event ID, collector deduplication |
| **False success** | Ghi “completed” khi provider timeout | Outcome unknown/pending và reconciliation |
| **Audit flood/DoS** | Tấn công tạo hàng triệu denied events | Rate limits, durable queue, tổng hợp có quy tắc |
| **Unauthorized export** | Analyst tải toàn bộ log nhạy cảm | Phân quyền hẹp, reason/case, audit export |
| **Backup leakage** | Backup audit nằm ngoài retention/policy | Mã hóa, retention, kiểm soát restore và xóa |
| **Inaccurate time/order** | Clock skew, event tới trễ | occurredAt/recordedAt, sequence và giới hạn cam kết |

Một thiết kế kiểm toán phải đánh giá **cả rủi ro không ghi đủ** lẫn **rủi ro ghi quá nhiều**. Không nên giải quyết thiếu bằng chứng bằng cách tự động nhân bản mọi dữ liệu vào audit.

## 24. Kiểm thử kiểm toán và quyền riêng tư

### 24.1. Ma trận kiểm thử

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Approve refund đúng quyền | Audit ghi actor/resource/action/policy và commit đúng |
| User thiếu quyền approve | Không thay state; có event deny phù hợp |
| Caller sửa tenant ID trong URL | Authz chặn, audit không tin tenant không được xác minh |
| Người tạo tự approve yêu cầu | Bị chặn theo separation-of-duties, có bằng chứng |
| Có header Bearer token | Token không xuất hiện trong event, log, trace, response |
| Body chứa ghi chú có email/PII | Audit không copy note nguyên văn nếu không cần |
| Cấp API key | Audit có credential ID/scope; không chứa secret value |
| Revoke key async | Audit phân biệt requested/committed/effective |
| Commit DB nhưng publisher crash | Outbox còn event để phát lại |
| Publisher gửi trùng sau retry | Collector dedup theo event ID; không mất attempt hợp lệ |
| Client retry idempotent POST | Không tạo hai business commits, audit phản ánh request attempts đúng |
| Provider timeout sau commit nội bộ | Audit không khẳng định settlement thành công |
| Audit storage không khả dụng | Hành động cần durable audit bị xử lý theo fail policy đã công bố |
| Analyzer tenant A truy vấn tenant B | Bị chặn, không lộ metadata |
| Analyst export báo cáo lớn | Có quyền, reason và event export tương ứng |
| Sửa/xóa event cũ trái phép | Bị chặn hoặc phát hiện qua integrity verification |
| Snapshot/backup audit | Tuân thủ retention, encryption và access policy |
| Tăng tải denied events | Không gây suy kiệt vô hạn, không tự drop event bắt buộc |
| Event chứa newline/JSON control chars | Structured logs không bị chèn thành event giả |
| Event schema version mới | Reader cũ xử lý theo chính sách tương thích |
| Audit correction | Event gốc giữ dấu vết, có correction và người chịu trách nhiệm |

### 24.2. Kiểm thử không lộ secret bằng canary giả

Trong **môi trường test**, tạo chuỗi giả:

~~~text
TEST_ONLY_FAKE_BEARER_TOKEN_ABC123
TEST_ONLY_FAKE_API_KEY_XYZ789
~~~

Đưa chuỗi thử nghiệm qua các trường **có nguy cơ bị log**, sau đó quét những nơi hệ thống được phép kiểm thử:

- Application logs.
- Gateway logs.
- Audit collector.
- Trace tags và exception/error outputs.
- Exported audit report.

**Kỳ vọng:** Các chuỗi canary không xuất hiện trong dữ liệu đã lưu hoặc xuất ra. Dù vậy, canary test **không chứng minh tuyệt đối** mọi secret tương lai đều được bảo vệ; cần tiếp tục allowlist, schema review và kiểm soát ingestion.

### 24.3. Kiểm tra đầy đủ sự kiện theo trạng thái commit

Ví dụ test:

~~~text
given refund REF-42 at version 17, status pending_approval
and actor MANAGER-71 has refund.approve

when approve request commits version 18
and audit publisher crashes before acknowledgment

then:
    refund.status == approved
    exactly one logical COMMITTED event exists by eventId/operationId
    outbox event is eventually published after recovery
    no raw credential or private customer note appears in event
~~~

Đây là **pseudocode tiêu chí nghiệm thu**. “Exactly one logical event” không đồng nghĩa network chỉ giao đúng một lần: transport có thể gửi trùng và destination cần deduplication.

## 25. Bài tập tình huống có lời giải

### Bài 1 — Log toàn request có vẻ tiện lợi

Developer đề xuất ghi `request.headers` và `request.body` vào audit cho mọi lần hoàn tiền. Vì sao nguy hiểm? Thiết kế thay thế là gì?

**Gợi ý:** Header/body có thể chứa bearer token, thông tin thanh toán và PII. Dùng event schema allowlist gồm trusted actor, action, refund ID, outcome, policy version, reason code, operation/request ID; không sao chép payload thô.

### Bài 2 — Thành công HTTP có nghĩa đã hoàn tiền?

API trả 202 sau khi nhận lệnh hoàn tiền. Audit có thể ghi `REFUND_SETTLED` không?

**Gợi ý:** Không; 202 thường chỉ là accepted. Ghi event đã nhận/queued, theo dõi operation và tạo event settlement confirmed khi có kết quả thật.

### Bài 3 — Actor và executor

Nhân viên A click phê duyệt, workflow chạy bằng service account B. Chỉ ghi B có đủ không?

**Gợi ý:** Không. Audit cần phân biệt initiating actor, authenticated principal/delegation và executing service để điều tra đúng hành vi và ranh giới tin cậy.

### Bài 4 — Tenant ID giả mạo

Một request gửi `tenantId=TENANT-B` trong body, nhưng token thuộc TENANT-A. Có thể dùng TENANT-B làm partition của audit không?

**Gợi ý:** Không. Tenant phải được xác minh qua security context, quan hệ tài nguyên và authorization. Giá trị body/URL có thể được ghi là **requested/untrusted** khi cần điều tra, không coi là phạm vi đã được cấp.

### Bài 5 — Commit rồi crash

Ứng dụng cập nhật quyền admin xong mới gửi audit qua HTTP; process chết ngay sau commit. Cần thay thiết kế thế nào?

**Gợi ý:** Khi cùng storage transaction, ghi thay đổi quyền và sanitized audit outbox nguyên tử; publisher gửi có retry và collector dedup. Với kiến trúc khác cần cơ chế tương đương và công bố giới hạn.

### Bài 6 — Hash chain tuyệt đối an toàn?

Một hệ thống lưu event cùng hash chain nhưng database admin có thể sửa tất cả hash và event. Có thể tuyên bố chống sửa tuyệt đối không?

**Gợi ý:** Không. Cần anchor/chữ ký hoặc điểm tin cậy độc lập, tách quyền, immutable storage; hash chain chỉ hỗ trợ phát hiện khi nền tảng tin cậy và quá trình xác minh được thiết kế đúng.

### Bài 7 — Log hash email có phải ẩn danh?

Audit thay email bằng `SHA256(email)` và tuyên bố không còn dữ liệu cá nhân. Điều gì sai?

**Gợi ý:** Email dễ đoán từ từ điển, hash vẫn có thể liên kết/nhận diện. Pseudonymization khác anonymization; nên giảm dữ liệu, dùng định danh nội bộ và bảo vệ mọi ánh xạ.

### Bài 8 — Thu hồi API key

Admin revoke client secret. Audit ghi `CREDENTIAL_REVOKED`. Những access token JWT đã phát trước đó có chắc chắn vô hiệu ngay không?

**Gợi ý:** Không. Hiệu lực của access token phụ thuộc resource server, TTL, denylist/introspection và cache. Audit cần ghi phạm vi hiệu lực thực tế của revocation.

### Bài 9 — Audit query không kiểm tra tenant

Một analyst chỉ có quyền TENANT-A nhưng đổi query sang TENANT-B và lấy được kết quả. Hệ thống sai ở lớp nào?

**Gợi ý:** Object/tenant-level authorization của Audit API và search/export pipeline. Không đủ nếu chỉ kiểm tra có token; phải kiểm tra quyền trên từng phạm vi kết quả.

### Bài 10 — Retry cùng operation

Client gửi POST phê duyệt với idempotency key, response mất rồi gửi lại. Có hai request attempts nhưng chỉ một commit. Báo cáo audit nên đếm mấy lần phê duyệt?

**Gợi ý:** Một lần **business commit** và có thể hai **request attempts** nếu hợp đồng yêu cầu. Phân biệt bằng operation/event ID để không nhân đôi thống kê nghiệp vụ.

### Bài 11 — Xóa dữ liệu và WORM

Một tổ chức lưu cả địa chỉ khách hàng trong WORM audit “mãi mãi”. Sau đó phát hiện cần giảm/xóa dữ liệu theo chính sách. Hướng ngăn vấn đề từ thiết kế là gì?

**Gợi ý:** Không thu thập địa chỉ thô nếu không cần, tách dữ liệu nhạy cảm khỏi evidence, retention hợp lý, quyền truy cập hẹp và quy trình xử lý yêu cầu dữ liệu theo nghĩa vụ áp dụng.

### Bài 12 — Audit collector ngừng hoạt động

Một API cấp quyền admin yêu cầu audit durable, nhưng collector đang lỗi. Có nên vẫn cấp quyền rồi hy vọng log sau?

**Gợi ý:** Không nếu chính sách cam kết không được commit khi không thể lưu bằng chứng. Cần outbox bền vững cùng transaction hoặc từ chối hành động theo fail policy đã định.

## 26. Checklist thiết kế audit an toàn cho API tích hợp

- [ ] Đã liệt kê **hành động nhạy cảm cần audit** dựa trên rủi ro và mục đích điều tra.
- [ ] Phân biệt **access log, application log, trace, security event và audit trail**.
- [ ] Audit event có schema và mã **eventType/action/outcome ổn định**, không phải text tùy tiện.
- [ ] Event ghi **actor đã xác thực**, executor/delegation khi cần và không tin actor ID từ body.
- [ ] Đã xác minh **tenant và resource ownership** trước khi ghi phạm vi đã được ủy quyền.
- [ ] Ghi **decision allow/deny**, policy/version và lý do phù hợp, không làm lộ thông tin ngoài quyền.
- [ ] Phân biệt **request received, authorized, accepted, committed, downstream confirmed, failed và unknown**.
- [ ] Không ghi **Authorization header, bearer token, API key, refresh token, mật khẩu, private key, OTP hoặc cookie**.
- [ ] Không mặc định ghi full request/response hoặc PII; sử dụng **field allowlist và data minimization**.
- [ ] Dữ liệu nhạy cảm cần giữ riêng có **encryption, authorization và retention** phù hợp.
- [ ] Credential được truy vết bằng **credential/key ID đã xác minh**, không bằng raw secret.
- [ ] Audit pipeline có **producer authentication**, schema validation, giới hạn kích thước và log-injection protection.
- [ ] Đã tách **quyền append, read, export, manage, delete**, có separation of duties.
- [ ] Có biện pháp chống sửa/xóa và kiểm chứng **tamper-evidence**, không tuyên bố hash đơn thuần là bất biến.
- [ ] Thay đổi nghiệp vụ quan trọng và audit outbox được ghi **nguyên tử khi kiến trúc hỗ trợ**.
- [ ] Publisher/collector có **event ID, retry, deduplication, backlog metrics** và xử lý mất ACK.
- [ ] Phân biệt **attempt và business commit** khi client retry với idempotency key.
- [ ] Khi outcome downstream chưa rõ, audit dùng **unknown/pending reconciliation**, không bịa thành công/thất bại.
- [ ] Audit API có **tenant isolation**, phân trang, field filtering, quyền xem/export và audit việc xem dữ liệu audit.
- [ ] Có **retention, backup, legal hold, deletion/correction policy** phù hợp với bảo mật và quyền riêng tư.
- [ ] Đã công bố đường xử lý khi audit sink lỗi: **durable outbox, block hoặc degraded mode** theo rủi ro.
- [ ] Có kiểm thử secret canary, PII leakage, denied actions, replay, crash-after-commit và event tampering.
- [ ] Có metrics về **event lag, thiếu event, duplicate, schema rejection và bất thường khi truy xuất audit**.
- [ ] Tài liệu OpenAPI/contract mô tả quyền, kết quả, correlation và phiên bản event theo nhu cầu consumer.

---

**Ghi nhớ:** Kiểm toán hành động nhạy cảm phải trả lời được **ai đã yêu cầu, ai có quyền, tác động tới tài nguyên nào, theo chính sách nào và kết quả thực sự ra sao**. Bằng chứng đáng tin đến từ **trusted identity, schema có cấu trúc, kết quả được phân biệt theo giai đoạn, cơ chế ghi bền vững và chống sửa đổi**; không đến từ việc sao chép toàn bộ request vào log. Để bảo vệ quyền riêng tư và thông tin bí mật, hãy **thu thập tối thiểu, không ghi credential/PII không cần thiết, kiểm soát truy cập theo tenant, quản lý retention và kiểm toán cả người đọc audit**. Với API tích hợp có retry, xử lý bất đồng bộ và hệ thống downstream, audit phải luôn phân biệt **ý định, commit, tác dụng phụ được xác nhận và kết quả còn bất định** để vừa phục vụ điều tra vừa không tạo thêm rủi ro bảo mật.
