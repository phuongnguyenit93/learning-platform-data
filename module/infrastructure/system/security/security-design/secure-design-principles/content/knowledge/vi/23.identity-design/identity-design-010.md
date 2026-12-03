# Thiết kế identity có thể audit

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **identity có thể audit** (auditable identity) là gì, khác thế nào với việc chỉ có đăng nhập hoặc chỉ lưu access log.
- Thiết kế các định danh **ổn định, duy nhất trong phạm vi được xác định, không phụ thuộc tên hiển thị** cho người dùng, service, workload, phiên, credential và job.
- Phân biệt **chủ thể khởi tạo**, **danh tính được xác thực**, **danh tính thực thi**, **danh tính được ủy quyền thay mặt**, **đối tượng bị tác động** và **bên ra quyết định quyền**.
- Xây mô hình sự kiện để trả lời: **ai làm gì, với tài nguyên nào, bằng quyền gì, khi nào, từ đâu, quyết định ra sao và tác dụng thực tế có xảy ra không**.
- Thiết kế luồng audit xuyên API, policy service, queue/worker, database, storage và control plane mà không đánh mất ngữ cảnh danh tính ở ranh giới tin cậy.
- Bảo vệ **tính toàn vẹn, tính khả dụng, khả năng truy xuất và quyền riêng tư** của audit trail; không ghi token, khóa bí mật hoặc dữ liệu nhạy cảm không cần thiết.
- Phân tích đồng thời, retry, timeout, sự kiện lặp, thứ tự log và trường hợp nghiệp vụ commit thành công nhưng việc ghi audit bị trễ.
- Xây threat model, ma trận test dương/âm, tiêu chí nghiệm thu và kế hoạch vận hành cho kiến trúc identity có thể audit trước khi triển khai.

## 1. Identity có thể audit là gì?

**Identity design** là thiết kế cách hệ thống **nhận diện và xác minh** người dùng, workload, thiết bị hoặc tác nhân khác. **Auditability** là khả năng tái dựng một hành động bảo mật từ những bằng chứng **đáng tin, đầy đủ trong phạm vi cần thiết, có liên kết và khó bị sửa xóa trái phép**.

Một identity được thiết kế để audit phải giúp trả lời được:

> Ai thực sự khởi tạo thay đổi này? Danh tính nào được xác thực? Dịch vụ nào đã thực hiện? Hành động nào được yêu cầu? Quyền nào cho phép hoặc từ chối? Đối tượng và trạng thái nào bị tác động? Hệ thống có bằng chứng kết quả cuối cùng hay không?

Điều đó khác với log một dòng như `User admin updated record`, vì `admin` có thể là role dùng chung, còn `record` không cho biết tài sản nào. Log `HTTP 200` cũng không chứng minh database đã commit hoặc tác vụ bất đồng bộ đã hoàn tất.

**Thiết kế identity có thể audit** kết hợp ba mặt:

1. **Danh tính có thể quy chiếu:** định danh đáng tin được cấp, xác minh, duy trì vòng đời và phân biệt đúng chủ thể.
2. **Ngữ cảnh quyết định:** ai được phép hành động, có đại diện cho ai khác không, quyền/action/resource/context nào được đánh giá.
3. **Bằng chứng có thể kiểm tra:** sự kiện được phát, lưu, liên kết, bảo vệ và truy vấn theo chính sách.

Audit không biến một hệ thống có phân quyền sai thành an toàn. Nó là lớp **phát hiện, giải trình, điều tra và kiểm chứng vận hành** hỗ trợ các nguyên tắc bảo mật khác.

### Ví dụ nhanh

Một nhân viên hỗ trợ tải hóa đơn của khách hàng để xử lý sự cố:

- **Log yếu:** `2026-12-03 admin downloaded invoice`.
- **Bằng chứng tốt hơn:** actor là user hỗ trợ có ID ổn định, session/MFA phù hợp, case hỗ trợ được phê duyệt, tenant và hóa đơn mục tiêu, hành động `invoice:read`, policy revision, quyết định `ALLOW`, workload đã thực thi, request/job correlation và sự kiện bytes được phát ở đường hợp lệ.
- **Không nên:** ghi nguyên token truy cập, URL ký bearer hoặc bytes hóa đơn vào audit.

Không phải mọi môi trường đều cần giữ toàn bộ các field trên. Chọn **mức chi tiết tương xứng với tác động, yêu cầu điều tra và nguyên tắc tối thiểu hóa dữ liệu**.

## 2. Auditable khác với log nhiều

| Khả năng | Có ý nghĩa gì? | Dấu hiệu thiếu |
| --- | --- | --- |
| **Attribution** | Gắn hành động với danh tính đã xác minh phù hợp | Chỉ lưu tên hiển thị hoặc `admin` dùng chung |
| **Context** | Ghi action, resource, tenant, nguyên nhân, quyền/phiên thích hợp | Log chung chung “success” |
| **Correlation** | Nối request, quyết định policy, DB commit, job và artifact | Mỗi service phát log không có liên kết |
| **Outcome evidence** | Phân biệt thử, từ chối, chấp thuận, đã commit, đã phát dữ liệu | `200 OK` bị coi là bằng chứng hoàn tất |
| **Integrity** | Ngăn hoặc phát hiện sửa xóa trái phép theo threat model | Worker có thể xóa log của chính nó |
| **Availability** | Audit vẫn có thể thu thập/truy xuất trong kịch bản lỗi đã dự tính | Queue audit đầy nhưng mất log im lặng |
| **Privacy** | Bằng chứng đủ dùng nhưng không lộ credential/nội dung thừa | Log toàn bộ request body hoặc token |
| **Lifecycle** | Retention, truy cập, khôi phục, legal hold và xóa theo chính sách | Log tồn tại vô hạn, ai cũng đọc được |
| **Verification** | Có test phát hiện thiếu/sai event và đường bypass | Dashboard thấy nhiều event nhưng không biết đủ hay thiếu |

**Nhiều log không đồng nghĩa audit tốt.** Một triệu dòng chứa email, token và đường dẫn nhưng không có ID ổn định, kết quả commit hay ngữ cảnh quyền có thể vừa khó điều tra vừa tạo thêm rủi ro rò rỉ.

## 3. Những danh tính phải phân biệt

Trong một request có thể có **nhiều danh tính khác vai trò**. Nếu gộp thành `user_id` duy nhất, kết luận điều tra có thể sai.

| Vai trò | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Initiating actor** | Ai/điều gì khởi tạo yêu cầu nghiệp vụ? | Nhân viên A nhấn “Export” |
| **Authenticated principal** | Credential/session nào đã được xác minh? | `user-71` qua IdP được cấu hình |
| **Effective subject** | Chính sách đang áp dụng quyền của ai? | A, hoặc service được cấp quyền riêng |
| **Delegator / on-behalf-of** | Có người/đơn vị nào ủy nhiệm có kiểm soát? | API tạo job thay mặt A |
| **Executing workload** | Process/service nào thực sự chạm tài nguyên? | `invoice-export-worker/prod` |
| **Policy decision point** | Thành phần/chính sách nào ra quyết định? | Policy service revision `p-42` |
| **Target subject** | Danh tính nào bị sửa nếu đây là thao tác quản trị identity? | User B được gán role |
| **Resource owner / tenant** | Dữ liệu thuộc phạm vi nào? | Hóa đơn tenant C |
| **Approver** | Ai chấp thuận tác vụ đặc quyền theo quy trình? | Người duyệt hỗ trợ khác A |

**Một service identity hợp lệ không nói ai là người dùng cuối.** Nếu worker ghi `actor=export-worker` cho mọi job thì audit không truy được người yêu cầu. Nếu ghi `actor=user-A` mà bỏ workload thực thi, cũng khó điều tra lỗi quyền máy.

### Không nhầm audit trail với chứng minh không thể chối bỏ tuyệt đối

Nhật ký ứng dụng có thể tạo bằng chứng hữu ích về hoạt động, nhưng **không tự bảo đảm non-repudiation** theo nghĩa mật mã/pháp lý. Một hệ thống có khóa signer bị lộ, tài khoản bị chiếm hoặc thời gian không đáng tin vẫn có thể có event ký hợp lệ nhưng kết luận về người thực sự điều khiển credential cần điều tra thêm.

## 4. Định danh ổn định và khả năng quy chiếu qua thời gian

Audit là nhìn lại quá khứ. Nếu hệ thống dùng email, tên hiển thị, nickname hoặc tên Pod làm khóa danh tính chính, chúng có thể **đổi, tái sử dụng hoặc không duy nhất**.

### Nguyên tắc cho identifier

1. **Immutable/stable ID** cho một thực thể trong phạm vi phát hành: không tái sử dụng ID người dùng đã xóa cho người mới.
2. **Namespace/issuer rõ:** ID `123` của IdP A không phải ID `123` của IdP B.
3. **Tách ID và nhãn:** tên, email, role hiển thị có thể đổi; ID tham chiếu không được đổi âm thầm.
4. **Tenant context:** một người có thể là thành viên nhiều tenant, với role khác nhau tại các thời điểm khác nhau.
5. **Workload logical ID khác instance ID:** `export-worker/prod` khác với một Pod cụ thể hoặc version triển khai.
6. **Link credential có điều kiện:** một credential/token ID/fingerprint không nên bị lưu dưới dạng bearer secret; có thể dùng tham chiếu không thể dùng để đăng nhập.
7. **Lưu lịch sử thay đổi:** gán/thu hồi role, đổi tenant membership, merge user, rename và deprovision phải có event/metadata phù hợp.
8. **Giới hạn phạm vi công bố:** stable ID vẫn có thể là dữ liệu nhận dạng; không phải mọi bên được xem nó.

### Ví dụ không nên dùng email làm actor key duy nhất

```text
Ngày 1: "admin@example.test" thuộc tài khoản user-17, duyệt yêu cầu J1.
Ngày 20: user-17 rời tổ chức; email được cấp cho người khác.
Ngày 25: tài khoản user-92 dùng email "admin@example.test".

Audit chỉ có email -> dễ quy nhầm quyết định J1 cho user-92.
Audit có issuer + stable subject ID -> phân biệt user-17 và user-92.
```

### Một định danh có namespace

```json
{
  "principal_ref": {
    "principal_type": "human",
    "issuer_ref": "approved-corporate-idp",
    "subject_id": "usr-opaque-017",
    "tenant_context": "tenant-A"
  }
}
```

Tránh đưa raw token, JWT claims chưa được xác minh hoặc dữ liệu định danh không cần thiết vào `principal_ref`. Khi hệ thống cần bảo vệ quyền riêng tư cao, có thể sử dụng **pseudonymous references** trong event và quản lý bảng ánh xạ có quyền truy cập hẹp, bảo đảm vẫn truy lại được khi được phép điều tra.

## 5. Xác thực danh tính không đồng nghĩa phân quyền hoặc audit đầy đủ

Một request có token được ký hợp lệ chỉ cho biết **một nhóm claim đã được xác minh đúng ngữ cảnh**. Hệ thống vẫn phải quyết định user có quyền trên tài nguyên và có điều kiện bổ sung nào không.

Ví dụ:

```text
Identity verification:
  issuer = trusted-idp
  subject = user-A
  audience = invoice-api
  credential status = valid

Authorization request:
  principal = user-A
  action = invoice:export
  resource = invoice-B1, tenant-B
  context = tenant-A membership + policy state

Decision:
  DENY

Outcome:
  no export job and no bytes of invoice-B1
```

Audit cần phân biệt **event xác thực**, **event yêu cầu quyền**, **decision** và **outcome**. Nếu chỉ log login thành công, không biết hệ thống đã từ chối hay cấp quyền truy cập sai đối tượng.

### Những trạng thái cần diễn đạt riêng

| Trạng thái | Cách hiểu | Bằng chứng |
| --- | --- | --- |
| `ATTEMPTED` | Một thao tác được yêu cầu | Request/command đã đến boundary |
| `AUTHENTICATED` | Danh tính được xác minh | Verifier result |
| `AUTHORIZED` | Một quyết định cho phép đúng action/resource | Decision ID + policy revision |
| `DENIED` | Chính sách từ chối | Decision + reason category |
| `INDETERMINATE` | Không xác định được quyền do lỗi/thiếu dữ kiện | Error category, không suy ra ALLOW |
| `COMMITTED` | Thay đổi bền vững thực sự đã được lưu | Transaction ID/version |
| `PUBLISHED` | Artifact/capability đã được cấp qua đường hợp lệ | Artifact ID/issuer event |
| `FAILED` | Không hoàn thành hoặc không rõ kết quả | Failure stage và reconciliation state |
| `REVOKED` | Một grant/session/credential được vô hiệu hóa | Revocation event và phạm vi hiệu lực |

**Đừng ghi `SUCCESS` quá sớm** khi một job mới chỉ được enqueue. Job có thể chưa chạy, bị từ chối lúc thực thi hoặc chỉ hoàn thành một phần.

## 6. Sự kiện identity cần audit theo vòng đời

Thiết kế identity không chỉ audit lúc có request. Nhiều sự cố bắt đầu ở **thời điểm tạo/sửa/xóa quyền**.

### Ma trận lớp sự kiện

| Nhóm sự kiện | Ví dụ | Thông tin đặc biệt cần giữ |
| --- | --- | --- |
| **Provisioning** | Tạo account, liên kết IdP, tạo service identity | Ai yêu cầu, ai phê duyệt, issuer, scope |
| **Deprovisioning** | Vô hiệu hóa user, thu hồi workload identity | Effective time, session/token ảnh hưởng |
| **Authentication** | Login success/failure, MFA challenge, device binding | Principal ref nếu đã xác định, assurance, outcome |
| **Session lifecycle** | Issue, rotate, revoke, expire | Session reference không dùng được như bearer token |
| **Credential lifecycle** | Cấp, rotate, revoke signing key/token/certificate | Credential reference/fingerprint, owner, expiry |
| **Authorization** | ALLOW/DENY/INDETERMINATE cho action nhạy cảm | Action, resource, tenant, policy revision |
| **Role/ACL change** | Grant/revoke role, tenant membership, share grant | Actor, target, trước/sau ở mức an toàn, lý do |
| **Delegation/impersonation** | Support truy cập thay khách hàng, token exchange | Initiator, approver, effective subject, scope |
| **Break-glass** | Kích hoạt quyền khẩn cấp | Approval, incident ID, TTL, session, kết quả |
| **Service activity** | Workload gọi API đặc quyền, đọc/ghi storage | Caller workload + end-user/job context |
| **Policy/configuration** | Thay trust anchor, issuer, IAM, RBAC, authz rule | Ai thay, object/version, phê duyệt, kết quả |
| **Audit-system control** | Thay retention, khóa audit, tắt collector, đổi quyền đọc log | Control-plane actor, impact, approval |
| **Incident/recovery** | Thu hồi hàng loạt, failover, restore identity store | Người thực thi, thời điểm, phạm vi, hậu kiểm |

Không nhất thiết phải ghi chi tiết mọi lần đọc tệp công khai. Dùng **phân loại theo tác động**: đăng nhập thất bại có thể ghi ở mức an toàn để phát hiện brute-force; thao tác quản trị quyền hoặc đọc dữ liệu mật cần correlation và kết quả mạnh hơn. Cân bằng chống flooding, chi phí và quyền riêng tư.

## 7. Một sự kiện audit tốt cần có những trường nào?

Trước khi chọn sản phẩm SIEM, hãy thiết kế **event contract**. Một sự kiện nên có các nhóm:

- **Định danh sự kiện:** event ID server cấp, schema version, event type, producer.
- **Thời gian:** event time UTC, receive time và sequence/transaction reference khi cần.
- **Danh tính:** actor, service thực thi, effective subject, target account/role nếu liên quan.
- **Yêu cầu:** action, resource, tenant, request/job ID, nguồn request được tin cậy ở mức nào.
- **Quyết định:** decision ID, outcome, policy revision, reason code có thể công bố.
- **Kết quả:** attempted/denied/committed/failed, resource version, artifact ref, correlation.
- **Bảo vệ:** nhãn nhạy cảm, retention class và metadata integrity; không chứa secrets.

### JSON sự kiện minh họa

```json
{
  "event_id": "evt-opaque-729",
  "schema_version": "identity-audit.v1",
  "event_type": "authorization.resource_access",
  "occurred_at": "2026-12-03T03:15:19Z",
  "observed_at": "2026-12-03T03:15:20Z",
  "producer": {
    "service_id": "invoice-api",
    "environment": "production",
    "instance_ref": "instance-opaque-25"
  },
  "actor": {
    "kind": "human",
    "issuer_ref": "corporate-idp",
    "subject_ref": "user-A"
  },
  "executing_workload_ref": "invoice-api/prod",
  "effective_subject_ref": "user-A",
  "delegation_ref": null,
  "action": "invoice:read",
  "resource": {
    "type": "invoice",
    "id": "invoice-B1",
    "tenant_ref": "tenant-B",
    "version": 12
  },
  "policy": {
    "decision_id": "dec-opaque-8",
    "revision": "policy-42",
    "outcome": "DENY",
    "reason_category": "outside-authorized-scope"
  },
  "result": {
    "stage": "authorization",
    "effect": "NO_RESOURCE_ACCESS",
    "committed": false
  },
  "correlation": {
    "trace_id": "trace-opaque-91",
    "request_id": "req-server-88",
    "causation_event_id": "evt-opaque-728",
    "job_id": null
  },
  "retention_class": "security-decision",
  "contains_raw_credential": false
}
```

Đây là **schema ví dụ**, không phải quy định chung cho mọi ngành. Các ID/giá trị chỉ là dữ liệu giả. Trường `contains_raw_credential=false` là một khẳng định được kỳ vọng; phải có **kiểm thử cấu trúc và kiểm tra redaction** để chứng minh, không tin field này một cách mù quáng.

### Những gì không được coi là nguồn danh tính tự động

- `X-User-Id`, `X-Service-Name` hoặc `X-Tenant-Id` do client tự gửi.
- `email`/`displayName` chưa qua nguồn xác thực.
- `requestId` từ caller chưa được kiểm tra định dạng/giới hạn.
- Payload của queue có `approved=true` hoặc `actor="admin"` do producer không được xác thực.
- JWT được decode mà chưa xác minh issuer, signature, audience và thời hạn.

Các field không đáng tin có thể được lưu dưới dạng **input đã được lọc/sanitized** để hỗ trợ điều tra, nhưng **không được đánh dấu là verified actor**.

## 8. Luồng đồng bộ: từ xác minh identity đến audit outcome

Một HTTP request đọc hóa đơn có thể trải qua những điểm sau:

```mermaid
sequenceDiagram
    actor U as User A
    participant E as API / Identity verifier
    participant P as Policy evaluator
    participant D as Resource metadata
    participant S as Private storage
    participant AU as Audit collector
    U->>E: GET /invoice/B1 + credential
    E->>E: Verify identity, issue server request ID
    E->>D: Read authoritative B1 metadata
    D-->>E: B1 belongs to tenant B
    E->>P: Decide(A, invoice:read, B1)
    P-->>E: DENY + decision ID + revision
    E->>AU: Audit: actor A, workload E, action, B1, DENY
    E-->>U: No bytes or usable download link
    Note over E,S: Storage must not be used to release B1 content
```

### Điểm nào chịu trách nhiệm ghi audit?

- **Identity boundary** ghi authentication/session result theo contract.
- **Policy decision point (PDP)** có thể ghi bằng chứng về quyết định policy.
- **Policy enforcement point (PEP)** ghi request/decision *được thực thi* và kết quả tương ứng.
- **Database/storage** có thể phát access/transaction evidence độc lập theo IAM và cấu hình.
- **Audit aggregation layer** thu thập, bảo vệ và nối các event.

Không nên bắt tất cả service ghi một loại event giống hệt rồi **đếm như nhiều hành động**. Nên xác định **source of truth cho từng giai đoạn**, event ID và cách de-duplicate.

### Vì sao chỉ log PDP chưa đủ?

Policy service có thể trả `DENY` đúng, nhưng endpoint legacy vẫn đọc storage trực tiếp. PDP log không chứng minh PEP đã chặn request. Cần integration/E2E test và evidence từ đường thực thi, không chỉ log của bộ máy quyết định.

## 9. Luồng bất đồng bộ: nối identity qua queue và worker

Một job export được tạo bởi user A, chạy bởi worker W sau nhiều phút và được tải qua API có thể sinh **nhiều quyết định quyền khác nhau**.

```mermaid
flowchart TD
    A["User A: yêu cầu export"] --> API["API: verify human identity"]
    API --> P1{"Authorize export resources"}
    P1 -->|"DENY/ERROR"| X["Không tạo job được cấp quyền"]
    P1 -->|"ALLOW"| J[("Job store: actor, scope, tenant, version")]
    J --> Q["Queue: job reference"]
    Q --> W["Worker with verified service identity"]
    W --> G{"Load job + validate effective scope"}
    G -->|"DENY/ERROR"| F["Fail without private output"]
    G -->|"ALLOW"| S[("Scoped storage read")]
    S --> OUT[("Private artifact")]
    OUT --> DL["Download API: authorize recipient"]
    API --> AUD[("Protected audit trail")]
    W --> AUD
    DL --> AUD
    X --> AUD
    F --> AUD
```

### Phải giữ lại những mối quan hệ nào?

1. **Job creator:** human principal/issuer đã được xác minh khi tạo.
2. **Request authorizer:** decision ID, action, resource set và policy revision.
3. **Job identity:** ID server cấp, version, trạng thái và TTL/scope.
4. **Worker identity:** service/workload thực tế nhận việc.
5. **Execution authorization:** kết quả đánh giá quyền tại thời điểm chạy theo chính sách.
6. **Output artifact:** ID, owner, phạm vi, version và thời điểm công bố.
7. **Downloader:** người hoặc capability thực sự dùng để nhận artifact.
8. **Causation chain:** sự kiện nào dẫn tới job, job nào sinh artifact, quyết định nào cho tải.

**Không được ghi toàn bộ mọi hành động vào actor của worker.** Worker là *executing workload*, trong khi A có thể là *initiating actor*; cả hai khác với người đã phê duyệt một quyền đặc biệt.

### Event và kết quả cần phân biệt

```text
E1: export.requested      actor=A, workload=billing-api, job=J
E2: export.authorized     actor=A, decision=D1, scope=[A1]
E3: export.job_created    actor=A, committed job J, state=READY
E4: export.started        workload=W, job=J, effective actor=A
E5: export.execution_auth workload=W, job=J, decision=D2
E6: export.completed      workload=W, artifact=R, private
E7: export.downloaded     downloader=C, artifact=R, decision=D3
```

Sự kiện E6 không đồng nghĩa user A đã tải file. E3 không đồng nghĩa worker đã xử lý. Nếu E4 bị phát lại, job store và audit consumer cần **deduplication/idempotency** phù hợp.

## 10. Delegation, impersonation và quyền hỗ trợ

Một số sản phẩm cho phép nhân viên hỗ trợ hoặc automation tác động thay người dùng. Đây là nơi audit dễ **quy nhầm chủ thể** nhất.

### Các khái niệm

- **Delegation:** một chủ thể được trao quyền có phạm vi để hành động vì hoặc thay một chủ thể khác.
- **Impersonation:** cơ chế đăng nhập/chạy dưới identity của đối tượng khác, cần sự kiểm soát chặt; cách thể hiện tùy hệ thống.
- **Break-glass:** cấp quyền khẩn cấp có giới hạn, phê duyệt/audit/giám sát theo chính sách.
- **Service acting on behalf of user:** workload thực thi yêu cầu có actor và scope từ user, không phải tự biến thành user.

### Ví dụ support access

```text
initiating_actor: support-user-17
authenticated_actor: support-user-17
effective_subject: tenant-customer-42
delegation_grant: support-case-981 / invoice-read / expires-at
approver: security-reviewer-5 (nếu policy yêu cầu)
executing_workload: billing-api/prod
action: invoice:read
resource: invoice-A1
outcome: ALLOW / DENY / ERROR
```

Khi hệ thống chỉ ghi `actor=tenant-customer-42`, nó che mất người support thực hiện. Khi chỉ ghi `actor=support-user-17` mà không có effective subject/delegation, cũng không biết quyền truy cập từ đâu.

### Điều kiện kiểm soát

- Không dùng header `act_as=user-X` chưa xác minh.
- Delegation phải có authority, scope, actor, resource, purpose, expiry, revocation.
- User support không mặc nhiên được quản trị trust anchor hoặc tải dữ liệu toàn tenant.
- Nếu yêu cầu separation of duties, approver phải khác initiating actor theo chính sách.
- Kết quả truy cập và quyền được cấp **phải audit độc lập**.
- Cơ chế break-glass phải có kiểm soát thay vì một account admin chung không có owner.

## 11. Những thao tác identity có tác động cao

Các hành động thay đổi **ai được tin hoặc ai có quyền** thường quan trọng hơn một lần đọc thông thường. Không chỉ ghi trạng thái cuối; cần biết **chuỗi tạo quyền**.

| Hành động | Thông tin cần audit | Điều phải tránh |
| --- | --- | --- |
| Tạo service identity | Owner, environment, issuer, quyền ban đầu, approver | Không ghi mỗi tên account |
| Thêm role admin | Actor, target, tenant/scope, policy, approval, version | Không chỉ ghi “updated user” |
| Xóa role | Grant trước/sau, thời điểm hiệu lực, session ảnh hưởng | Không coi thay field là revoke hoàn tất |
| Đổi trust anchor/issuer | Người sửa, object/config version, approval, rollout result | Không log raw private key |
| Rotate credential | Reference/fingerprint có kiểm soát, affected workload, outcome | Không ghi token/key mới |
| Tắt MFA/chỉnh recovery | Actor, target, phương thức xác minh, reason category | Không log recovery secret |
| Sửa policy IAM/RBAC | Principal, resource, actions, before/after diff được lọc | Không để role admin tự xóa audit |
| Tạo access/share grant | Grantor, grantee, action/resource, expiry, delegated scope | Không đưa link bearer vào log |
| Tạo break-glass session | Incident, authorizer/approver, TTL, operations | Không dùng chung credential không truy được người |
| Xóa account | Actor, target stable ID, deprovision steps, retention handling | Không tái sử dụng ID đã xóa |

### Event cho một thay đổi role

```json
{
  "event_type": "identity.role_grant.committed",
  "actor_ref": "security-admin-19",
  "target_subject_ref": "user-77",
  "tenant_ref": "tenant-A",
  "role": "invoice-approver",
  "old_membership_version": 11,
  "new_membership_version": 12,
  "approval_ref": "change-opaque-123",
  "decision_ref": "authz-dec-302",
  "effect": "COMMITTED",
  "credential_or_secret": null
}
```

Tùy threat model, có thể lưu **diff đã được lọc** thay vì raw object cấu hình. Điều quan trọng là điều tra được **quyền nào đã thay đổi, bởi ai, có đúng approval và có commit không**.

## 12. Hợp đồng audit: tính đúng, đủ, chống sửa và riêng tư

Một audit trail đáng tin phải có **bất biến**:

1. Mỗi thao tác identity nhạy cảm đã commit có một bằng chứng outcome liên kết với transaction hoặc nguồn kết quả có thẩm quyền.
2. Sự kiện `DENY` không được mô tả là quyền đã cấp; sự kiện `ALLOW` không tự chứng minh side effect đã commit.
3. Không thể gán user do client tự khai thành verified actor mà không có bước xác thực.
4. Event có owner, schema version, event ID, thời gian, action, outcome và resource ref trong phạm vi yêu cầu.
5. Service không thể dễ dàng sửa/xóa những event đã được nhận vào audit store theo quyền chạy bình thường.
6. Credential/bearer capability không xuất hiện trong log hoặc error payload.
7. Hành động mất audit evidence bắt buộc được xử lý theo **chính sách failure được thiết kế trước**, không âm thầm bỏ qua.
8. Audit reader được cấp quyền xem đúng phạm vi, không vì có log mà được thấy dữ liệu mọi tenant.

### Sự kiện phải phản ánh trạng thái thực tế

Nếu API phát `role_grant.committed` **trước khi** database transaction commit, sau đó transaction rollback, audit sẽ khẳng định sai là đã cấp quyền. Nếu DB commit xong nhưng process crash trước lúc gửi log, audit có thể thiếu event.

Thiết kế cần cơ chế **liên kết giao dịch** phù hợp, nhất là với sự kiện kết quả có mức quan trọng cao.

## 13. Transactional outbox và lỗi “commit thành công, audit thất bại”

Trong hệ phân tán, database và audit broker thường **không cùng một giao dịch nguyên tử**. Một giải pháp phổ biến là **transactional outbox**: ghi thay đổi nghiệp vụ và record audit/outbox trong cùng transaction database; publisher chuyển record sang audit sink sau commit.

```mermaid
sequenceDiagram
    participant API as Role management API
    participant P as Policy
    participant DB as Identity DB + Outbox
    participant REL as Outbox relay
    participant AUD as Audit sink
    API->>P: Authorize admin role grant
    P-->>API: ALLOW
    API->>DB: Begin transaction
    API->>DB: Conditional role update
    API->>DB: Insert role_grant.committed event in outbox
    DB-->>API: Transaction committed
    API-->>API: Respond with committed outcome
    REL->>DB: Read pending outbox entry
    REL->>AUD: Deliver idempotent event
    AUD-->>REL: Ack accepted
    REL->>DB: Mark delivered
```

**Lợi ích:** nếu DB transaction rollback, không có role grant hoặc committed-event outbox được ghi. Nếu audit sink tạm thời lỗi, event vẫn có thể được gửi lại từ outbox sau đó.

**Giới hạn cần hiểu rõ:**

- Outbox chỉ bảo đảm nhất quán **với những dữ liệu cùng transactional store**. Một thay đổi IAM ở cloud hoặc hành động gọi hệ thống ngoài có thể yêu cầu workflow/đối soát khác.
- Relay có thể gửi **nhiều lần** khi mất acknowledgment; audit sink nên de-duplicate theo event ID hoặc chấp nhận at-least-once rõ ràng.
- Không khẳng định **exactly-once end-to-end** chỉ vì dùng outbox.
- Audit sink có thể bị chậm hoặc mất kết nối; cần theo dõi backlog và deadline.
- Outbox và DB cần được bảo vệ trước tài khoản có quyền xóa/sửa dữ liệu tùy ý.
- Nếu operation bắt buộc audit trước khi tiếp tục theo chính sách, cần định nghĩa rõ điều kiện **durability** (ví dụ outbox commit) và **availability**; không chỉ dựa vào asynchronous fire-and-forget.

### Audit denial trước transaction

Một request bị từ chối thường không có business transaction. Vẫn có thể phát `authorization.denied` qua pipeline riêng, nhưng cần thiết kế failure/flood control theo độ nhạy. Không giả định denial event nằm trong outbox nghiệp vụ vốn chỉ được tạo sau khi quyền ALLOW.

## 14. Khi audit pipeline gặp lỗi: fail secure theo chính sách

Không có một quy tắc “nếu SIEM down thì chặn tất cả” phù hợp mọi hệ thống. Phải phân biệt **event loại nào là bắt buộc để hoạt động tiếp**.

| Hành động | Khi audit sink tạm không dùng được | Cách đánh giá |
| --- | --- | --- |
| Đăng nhập thất bại thông thường | Có thể tiếp tục từ chối login và lưu event có kiểm soát nếu được thiết kế | Không bỏ bảo vệ brute-force, phải theo dõi mất sự kiện |
| Đọc dữ liệu ít nhạy cảm | Có thể cho phép theo policy nếu có telemetry/buffer phù hợp và rủi ro được chấp nhận | Không biến thiếu audit thành bỏ authz |
| Đọc dữ liệu nhạy cảm yêu cầu dấu vết | Có thể cần bằng chứng durable trước khi phát dữ liệu | Phù hợp chính sách và mức độ tác động |
| Cấp role admin / đổi trust anchor | Thường nên yêu cầu audit record bền vững cùng thay đổi | Tránh thay đổi đặc quyền không truy xuất được |
| Break-glass | Cần cơ chế audit độc lập/khả dụng cao đã được xét trước | Không tạo cửa hậu “không log khi khẩn cấp” |
| Xuất báo cáo bất đồng bộ | Ghi job/outbox bền vững, đối soát audit kết quả | Không báo completed nếu chỉ enqueue |
| Audit event retry | Idempotent và giới hạn nguồn lực | Không nhân đôi ý nghĩa hành động |

**Điều kiện quan trọng:** nhánh lỗi **không làm cấp thêm quyền**, và không báo sự kiện không đúng outcome. Với hành động buộc phải có audit bền vững, nếu không thể đáp ứng thì **không commit hành động** hoặc vận hành theo quy trình khẩn cấp được phê duyệt; không tự chuyển sang silent mode.

### Backpressure và bảo vệ khả dụng

Một attacker có thể tạo hàng triệu login thất bại để làm đầy log/disk. Hệ thống cần:

- Giới hạn payload, cấu trúc field, kích cỡ event và tốc độ theo threat model.
- Queue/buffer có quota và ưu tiên loại event quan trọng.
- Cảnh báo khi audit drop/retry/backlog tăng; không im lặng.
- Không dùng log payload do client gửi để tạo injection hay phá hệ thống truy vấn.
- Tách quyền/nguồn lực audit khỏi quyền ghi dữ liệu nghiệp vụ hợp lý.
- Kịch bản recovery khi bộ gom event hoặc storage audit gặp sự cố.

Không nên giảm rủi ro log flooding bằng cách **bỏ hoàn toàn sự kiện cấp quyền admin**. Phân loại sự kiện và bảo vệ dung lượng theo mức rủi ro.

## 15. Tính toàn vẹn và chống sửa xóa audit trail

Một log nằm cùng database và cùng role admin với ứng dụng có thể bị sửa/xóa bởi chính thành phần bị chiếm. Audit cần độ tin cậy phù hợp với kẻ tấn công được giả định.

### Các lớp bảo vệ

| Kiểm soát | Giá trị | Giới hạn |
| --- | --- | --- |
| **Append-only API** | Ứng dụng chỉ thêm event qua giao diện | Nếu backend admin có quyền sửa, vẫn có thể bị thay |
| **Separate audit identity** | Producer không có quyền xóa event đã ghi | Collector/owner vẫn cần được bảo vệ |
| **Write-once/retention lock khi hỗ trợ** | Giảm khả năng sửa/xóa trong cửa sổ giữ | Phải hiểu cơ chế, admin policy, chi phí và legal hold |
| **Integrity hash/signature** | Giúp phát hiện thay đổi payload theo thiết kế | Không ngăn xóa toàn bộ lịch sử nếu không có anchor ngoài |
| **Hash chaining** | Phát hiện một số thay đổi/đứt chuỗi event | Không chống được viết lại cả chuỗi nếu cùng bên giữ khóa/anchor |
| **Independent timestamps/sequence** | Hỗ trợ kiểm chứng thứ tự, độ trễ và gap | Clock skew vẫn tồn tại, event phân tán có thể đến lệch |
| **Replication/backup audit** | Giúp phục hồi sau sự cố | Bản sao cũng cần ACL, retention và integrity |
| **Separation of duties** | Người sửa IAM không thể tùy tiện xóa log thay đổi IAM | Quản trị đặc quyền cao vẫn là rủi ro cần kiểm soát |
| **Continuous reconciliation** | So sánh log với DB/state/IAM thực tế | Không phát hiện mọi can thiệp không có dấu vết |

**Không tuyên bố hash chain tự làm log “không thể bị sửa”.** Tính chống sửa cần xem nguồn khóa, bảo vệ anchor, quyền quản trị và khả năng đối chiếu từ nguồn độc lập.

### Chuỗi bằng chứng nhiều nguồn

Ví dụ thay role user B:

- API application event: ai yêu cầu và policy outcome.
- Identity DB transaction/outbox: role version đã commit.
- Control-plane event: nếu role thật là cloud IAM, thay đổi đã được backend chấp nhận.
- Audit collector: nhận được event, timestamp, hash/receipt theo thiết kế.

Các nguồn này không hoàn toàn độc lập nếu cùng dùng một account toàn quyền. Phải ghi rõ **trust boundary và quyền của từng nguồn**.

## 16. Thời gian, thứ tự và correlation

Trong hệ phân tán, event có thể đến **không theo thứ tự xử lý thực tế** vì queue, retry, network delay hoặc clock skew.

### Nên lưu gì?

- `occurred_at`: thời điểm producer ghi nhận event, dùng UTC theo chuẩn hệ thống.
- `observed_at`: thời điểm collector nhận.
- `event_id`: ID bất biến/duy nhất theo phạm vi thiết kế.
- `request_id`, `job_id`, `trace_id`: liên kết hoạt động xuyên service.
- `causation_event_id`: event trực tiếp gây ra event hiện tại, khi có thể xác định.
- `transaction_id`/`resource_version`: giúp tái dựng thứ tự cập nhật ở nguồn dữ liệu.
- `sequence` trong một stream/resource khi backend bảo đảm, nếu cần.
- `producer_id` và `environment`: phân biệt event từ các hệ thống khác.

### Những điều không nên giả định

1. Hai event có timestamp khác nhau **không chứng minh** thứ tự toàn hệ thống khi clock lệch.
2. `observed_at` muộn hơn chưa chắc event xảy ra muộn hơn.
3. `trace_id` có thể bị caller gửi hoặc giả; phải có cách khởi tạo/kiểm tra và không coi nó là quyền.
4. Event đến hai lần không có nghĩa nghiệp vụ thực hiện hai lần.
5. Một event không xuất hiện có thể do pipeline chậm, bị mất hoặc đường bypass — không kết luận ngay rằng hành động không xảy ra.

**Điều tra có căn cứ** thường kết hợp event time, commit sequence, resource version, source evidence và độ trễ quan sát.

## 17. Quyền riêng tư, data minimization và retention của audit

Audit trail có thể chứa dữ liệu nhạy cảm: IP, thiết bị, tài nguyên được truy cập, email, tenant, thói quen hoạt động hoặc kết quả xác minh MFA. Vì thế **log cũng là một kho dữ liệu cần bảo vệ**.

### Nguyên tắc thiết kế

- Ghi **ID tham chiếu** khi đủ, không ghi raw PII, nội dung file hay token.
- Không ghi password, MFA OTP/secret, refresh token, JWT bearer, cookie hoặc URL ký có hiệu lực.
- Ghi **reason category** thay vì copy nguyên toàn bộ policy/input chứa dữ liệu nhạy cảm.
- Phân biệt event security với event analytics; không tái dùng tự do dữ liệu audit cho mục đích khác.
- Áp **RBAC/ABAC, tenant scoping và break-glass** cho người đọc audit.
- Định nghĩa retention theo loại sự kiện, nghĩa vụ tổ chức/pháp lý và nhu cầu điều tra; không có một TTL duy nhất phù hợp mọi dữ liệu.
- Hỗ trợ quy trình đáp ứng quyền riêng tư, legal hold, xóa/giảm nhận dạng theo quy định áp dụng và giới hạn hệ thống; không tự khẳng định phải giữ mọi event mãi mãi.
- Lọc thông tin khi export audit cho đối tác hoặc tenant; không phát event của tenant khác.
- Bảo vệ backup, replica, index tìm kiếm và SIEM; log có thể bị lộ qua những nơi này dù API chính hạn chế.

### Ví dụ redaction

```text
Không nên:
  actor_email: real.person@example.test
  Authorization: Bearer <raw-token>
  signed_download_url: https://...?...secret...
  request_body: { full_document_content: ... }

Nên cân nhắc:
  actor_ref: user-opaque-42
  credential_ref: token-fingerprint-or-jti-reference
  resource_ref: document-opaque-91
  action: document:download
  outcome: DENY
  reason_category: policy-scope-mismatch
```

**Token fingerprint** chỉ an toàn khi cách tính và đầu ra **không tạo credential có thể sử dụng lại hoặc dễ liên kết trái mục đích**. Tránh log hash đơn giản của secret có entropy thấp; bảo vệ pseudonymization key nếu sử dụng.

## 18. Mẫu thiết kế Python: audit context tách khỏi dữ liệu client

Ví dụ sau mô tả cách một use case mang **trusted identity context** và tạo audit event có cấu trúc. Nó không tự triển khai xác thực mật mã, storage hay transactional outbox.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol
from datetime import datetime, timezone
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class VerifiedPrincipal:
    issuer_ref: str
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class VerifiedWorkload:
    service_id: str
    environment: str


@dataclass(frozen=True)
class IdentityAuditContext:
    actor: VerifiedPrincipal
    workload: VerifiedWorkload
    request_id: str
    correlation_id: str
    delegated_scope_ref: str | None = None


@dataclass(frozen=True)
class Resource:
    id: str
    tenant_ref: str
    version: int


class Authorizer(Protocol):
    def decide(self, actor, action, resource) -> Decision:
        ...


class EventRecorder(Protocol):
    def append(self, event: dict) -> None:
        ...


def make_audit_event(context, action, resource, outcome, decision_ref):
    return {
        "event_id": str(uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "event_type": "authorization.decision",
        "actor_ref": context.actor.subject_ref,
        "actor_issuer_ref": context.actor.issuer_ref,
        "executing_workload_ref": context.workload.service_id,
        "environment": context.workload.environment,
        "action": action,
        "resource_ref": resource.id,
        "resource_tenant_ref": resource.tenant_ref,
        "resource_version": resource.version,
        "outcome": outcome,
        "decision_ref": decision_ref,
        "request_id": context.request_id,
        "correlation_id": context.correlation_id,
        "delegation_ref": context.delegated_scope_ref,
    }
```

**Giới hạn:** `VerifiedPrincipal`/`VerifiedWorkload` chỉ là dataclass. Trong Python, caller cùng process có thể tự tạo object trông giống “đã xác minh”. Phải có **trust boundary** tạo context từ bằng chứng thực và không chấp nhận context serialized từ client chỉ vì đúng schema.

### Đường kiểm tra quyền minh họa

```python
# Pseudocode; error types, metadata repo và event sink cần triển khai.
def read_sensitive_resource(context, resource_id, repo,
                            authorizer, storage, audit):
    resource = repo.get_authoritative(resource_id)
    if resource is None:
        # Có thể log request denied/not found với resource ref đã lọc,
        # không tự tiết lộ sự tồn tại của resource cho caller.
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            context.actor, "resource:read", resource
        )
    except PolicyUnavailable:
        decision = Decision.INDETERMINATE

    # Chỉ một kết quả ALLOW hợp lệ mới được tiếp tục.
    event = make_audit_event(
        context=context,
        action="resource:read",
        resource=resource,
        outcome=decision.value,
        decision_ref="server-policy-decision-reference",
    )

    # Nếu chính sách bắt buộc durable audit trước khi đọc,
    # audit.append phải đáp ứng hợp đồng độ bền của hệ thống.
    audit.append(event)

    if decision is not Decision.ALLOW:
        raise NotFoundOrForbidden()

    # Storage thực phải enforce scope/version/IAM phù hợp.
    # Event trên là decision evidence, KHÔNG phải bằng chứng
    # đã trả bytes; outcome thực cần event riêng.
    return storage.read_scoped(resource.id, resource.version)
```

**Thận trọng:** ví dụ dùng `audit.append` đồng bộ theo một giả định: operation chỉ được phép tiếp tục sau khi record audit đáp ứng độ bền yêu cầu. Trong production, event denied, event access success/failure và outbox có thể có **chính sách khác nhau**; nếu audit sink timeout cần diễn đạt kết quả chưa biết, tránh retry vô hạn hoặc cấp quyền sai. Mã chưa xử lý toàn bộ exception và kiểm soát side effect.

### Event outcome khác với quyết định quyền

Nếu `storage.read_scoped` lỗi, **decision là ALLOW nhưng kết quả đọc thất bại**. Cần phát hoặc đối soát một event execution result độc lập với status `FAILED`; không được dùng decision event để kết luận đã đọc dữ liệu.

## 19. Mẫu atomic role change và audit bằng outbox

Với thao tác thay role, sự kiện `COMMITTED` phải gắn với transaction ghi trạng thái:

```python
# Pseudocode, không chạy nguyên trạng: database interface phải
# bảo đảm thay đổi role và outbox record trong cùng transaction.
def grant_role(actor, target, role, tenant, expected_version,
               policy, db, event_factory):
    decision = policy.check(
        actor=actor,
        action="identity:grant-role",
        target=target,
        tenant=tenant,
        role=role,
    )
    if decision is not Decision.ALLOW:
        raise NotAuthorized()

    with db.transaction() as tx:
        before = tx.get_membership_for_update(target, tenant)
        if before.version != expected_version:
            raise VersionConflict()

        after = tx.grant_role_conditional(
            target=target,
            tenant=tenant,
            role=role,
            expected_version=expected_version,
        )
        if after is None:
            raise VersionConflict()

        tx.insert_outbox_event(event_factory.role_grant_committed(
            actor_ref=actor.subject_ref,
            target_ref=target,
            tenant_ref=tenant,
            role=role,
            previous_version=before.version,
            new_version=after.version,
        ))

    # Commit transaction đã hoàn thành.
    # Relay gửi outbox asynchronously, có thể trễ hoặc duplicate.
    return after.version
```

**Điều mã đang mô tả:** cập nhật quyền và lưu event outbox cùng transaction; không thể ghi `role_grant.committed` khi DB rollback trong hệ thống đã đáp ứng contract trên.

**Những điều chưa chứng minh:** authorization đúng khi có race giữa policy và update, quyền DB thực tế, outbox delivery, receipt/retention, threat model khi DBA có thể xóa cả event và dữ liệu. Cần kết hợp optimistic version, audit trail độc lập, isolation và integration tests phù hợp.

## 20. Mẫu lỗi thiết kế khiến identity không thể audit

| Anti-pattern | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| Nhiều nhân viên dùng `admin` chung | Không quy được hành động về người cụ thể | Human identity riêng, approval/break-glass có audit |
| Dùng email/tên làm ID duy nhất | Có thể đổi/tái sử dụng | Stable issuer+subject reference |
| Worker chỉ log `service=worker` | Mất initiating actor và delegated scope | Audit cả workload, actor và job |
| Trust `X-User-Id` từ client | Actor bị giả mạo | Verified principal từ authn boundary |
| Token valid ⇒ bỏ object authz | Nhầm xác thực với phân quyền | Explicit principal/action/resource/context |
| Log `ALLOW` là “đã hoàn tất” | Bỏ qua commit/side effect | Decision và execution outcome riêng |
| Truy cập raw DB/storage không qua PEP | Audit đường API không đủ | Complete mediation + access evidence |
| Chỉ ghi event khi request thành công | Không thấy denied/abuse/failed grants | Phân loại attempt/deny/failed events |
| Log mọi request body/token | Audit thành kho rò rỉ credential | Schema allow-list + redaction test |
| Có outbox nhưng không theo dõi relay lag | “Bền vững” nhưng không quan sát được | Backlog metric, retry, reconciliation |
| App có quyền xóa audit store | Attacker xóa dấu vết sau xâm nhập | Tách quyền, retention lock, độc lập log |
| Dùng timestamp client làm thứ tự thật | Có thể giả/clock skew | Server times + sequence/resource version |
| Không có event thay IAM/trust policy | Không biết ai mở rộng quyền | Control-plane audit và versioned change |
| Break-glass “không log” | Tạo đường đặc quyền không giải trình | Phê duyệt và audit độc lập theo policy |
| Event ID khác mỗi lần retry | Consumer đếm lặp một hành động | Stable event ID tại nguồn và dedup |
| Correlation ID được coi là quyền | Caller tự tạo trace ID rồi được tin | Correlation chỉ phục vụ trace, không authz |
| Sự kiện DENY chứa object private details | Lộ sự tồn tại/dữ liệu qua log | Metadata cần thiết và quyền xem hạn chế |
| Không kiểm tra bản sao SIEM/backup | Log lộ qua đường phụ | IAM/retention/redaction trên toàn vòng đời |

## 21. Threat modeling: từ tấn công identity đến can thiệp audit

Một hệ thống có identity có thể audit vẫn phải đối mặt với attacker kiểm soát client, workload bị chiếm, quyền operator rộng hoặc nguồn log bị gián đoạn.

### Các câu hỏi cốt lõi

- Attacker có thể **gán hành động của mình cho user khác** bằng header/session/subject không?
- Có thể **ẩn executing workload** sau một service account dùng chung không?
- Có thể dùng token có chữ ký đúng nhưng **sai audience/tenant** để tạo log actor sai không?
- Một admin có thể vừa cấp quyền, vừa sửa hoặc xóa audit evidence về lần cấp đó không?
- Có những đường nào **không đi qua collector**: direct storage, backup, queue consumer, legacy route, control plane?
- Nếu audit sink mất kết nối, hành động nhạy cảm có bị **commit không có bằng chứng** ngoài chính sách?
- Một attacker tạo nhiều failed-login event có làm hệ thống mất khả dụng hay mất event quan trọng không?
- Audit log có trở thành **kho PII/token/signed URL** dễ bị đọc hơn hệ thống chính không?
- Khi role bị thu hồi sau một job, có thể truy lại ai chạy job, theo quyền nào, tại thời điểm nào không?

### Ma trận đe dọa

| Kịch bản | Invariant bị đe dọa | Hậu quả | Kiểm soát và kiểm thử |
| --- | --- | --- | --- |
| Client đặt `actor_id=admin` | Actor phải được xác minh | Quy nhầm/thao tác trái quyền | Authn boundary, test header spoof |
| Shared workload key bị lộ | Audit cần phân biệt service thực | Không biết nguồn, blast radius lớn | Identity theo workload, rotation |
| Job mất actor gốc | Chuỗi ủy thác có thể truy | Không biết ai yêu cầu export | Job record + correlation/causation |
| Policy timeout, endpoint vẫn đọc | DENY/ERROR không tạo quyền | Lộ dữ liệu và event mâu thuẫn | Fail-secure E2E + side effect |
| API ghi success trước commit | Outcome phải phản ánh DB | Audit khẳng định sai | Outbox/transaction test |
| Relay gửi event lặp | Một action không bị đếm sai | Sai điều tra/alert | Event ID + dedup test |
| DBA xóa audit cùng DB | Bằng chứng khó bị xóa | Che giấu cấp quyền | Audit sink độc lập + controls |
| Log secret trong exception | Không phát credential | Token bị lạm dụng | Redaction, error-path test |
| Role admin được cấp không approval | Quyền theo policy/SoD | Leo thang đặc quyền | Approval binding, audit checks |
| Break-glass bỏ ghi event | Truy xuất quyền khẩn cấp | Không giải trình được | Mandatory audit path |
| Event time sai/đến trễ | Điều tra đúng quan hệ nhân quả | Nhầm thứ tự thay đổi | Version/sequence + dual timestamps |
| Log flood làm đầy disk | Audit quan trọng khả dụng | Mất event hoặc DoS | Quota/backpressure/priorities |
| Tenant A đọc event tenant B | Audit cũng cần authz | Lộ thông tin vận hành nhạy cảm | Tenant-scoped audit reader |
| Service bị chiếm đổi retention | Không tự xóa trail | Xóa bằng chứng | Privilege separation + control-plane audit |
| Signing key audit bị lộ | Integrity verification không thể tin | Event giả có chữ ký | KMS/HSM, rotation, independent anchor |
| Retention quá lâu không kiểm soát | Privacy/data minimization | Tăng rủi ro PII | Data classes + retention review |

## 22. Kiểm thử identity có thể audit: unit, contract, integration và E2E

### 22.1. Unit test

Kiểm tra logic tạo event và mapping context:

- Không phát `verified_actor` từ claim chưa xác minh.
- Mỗi event có `event_id`, schema version và action/resource/outcome phù hợp.
- Người dùng có cùng display name nhưng khác stable ID **không bị gộp**.
- `DENY`, `INDETERMINATE` và timeout không bị chuyển thành `SUCCESS`.
- Event `ALLOW` không tự nhận `COMMITTED` nếu chưa có bằng chứng commit.
- Event của worker giữ original actor, workload và `job_id`.
- Redaction không cho raw token/secret/cookie vào event.
- Event retry tái dùng event ID theo contract, không tạo “hành động mới” giả.

### 22.2. Contract test

Các thành phần cần thống nhất:

| Interface | Điều cần kiểm chứng |
| --- | --- |
| Identity verifier | Issuer/subject/audience/expiry; không cấp principal khi lỗi |
| Policy adapter | ALLOW/DENY/INDETERMINATE, decision ID, revision, reason category |
| Audit event producer | Field bắt buộc, schema version, giới hạn kích thước, redaction |
| Audit collector | Authn producer, append policy, receipt/ack, de-duplicate |
| Job repository | Actor/scope/generation có nguồn thẩm quyền, không tin queue payload |
| Transaction/outbox | Business commit và outbox event có tính nguyên tử |
| Audit query API | Tenant scope, masking, retention và quyền điều tra |
| IAM/control-plane connector | Thay role/policy có actor và outcome phù hợp |

### 22.3. Integration và E2E matrix

| ID | Ca kiểm thử | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| A01 | User A đăng nhập hợp lệ | Audit chứa verified actor đúng issuer/subject | Auth service + sink |
| A02 | Token giả hoặc sai issuer/audience | Không ghi như authenticated success | Verifier + event |
| A03 | Hai người cùng email/tên hiển thị | Stable subject ID phân biệt | Identity store + query |
| A04 | User A đọc tài liệu tenant B | DENY; không lộ bytes; event đúng actor/action/resource | API + storage + audit |
| A05 | Policy timeout | Không cấp quyền; event lỗi đúng category | Fault injection + audit |
| A06 | Admin cấp role hợp lệ | Thay đổi DB và committed event tương ứng | Transaction + outbox |
| A07 | DB rollback cấp role | Không có committed-event giả | DB + outbox |
| A08 | DB commit rồi relay crash | Event vẫn trong outbox và được phát lại | Outbox + sink |
| A09 | Relay gửi lại cùng event | Dedup hoặc semantics at-least-once rõ | Event ID + consumer |
| A10 | Worker xử lý export A1 cho user A | Audit có cả actor A và worker identity | Queue + job + audit |
| A11 | Message giả thay actor hoặc scope | Worker không gán actor giả hoặc đọc trái quyền | Worker + storage |
| A12 | Break-glass truy cập dữ liệu | Có incident/approval/TTL và evidence | Admin + audit + approval |
| A13 | Support “act as B” không có grant | DENY; không đổi effective actor | Delegation verifier |
| A14 | Operator thử xóa audit | Bị từ chối/báo động theo policy | Audit ACL + alerts |
| A15 | Producer gửi event chứa bearer token | Redaction hoặc từ chối event, không lưu raw secret | Pipeline + logs |
| A16 | Tenant A gọi audit search tenant B | Không trả event B | Query authz |
| A17 | Audit sink không sẵn sàng khi cấp admin | Hành vi fail theo durability policy, không mất committed outcome | DB + queue + API |
| A18 | Đổi trust anchor hoặc service IAM | Event control-plane đúng identity/scope | Config version + sink |
| A19 | Event đến lệch thứ tự | Query dùng causal/transaction relationship đúng | Replay + event metadata |
| A20 | Credential rotation/revoke | Actor/credential ref vẫn truy được theo policy, không lộ key | Lifecycle test |
| A21 | API legacy đọc storage trực tiếp | Không bypass authz/audit theo chính sách | Alternate route + storage log |
| A22 | Logout/revoke session rồi dùng token cũ | Không authenticated success ngoài hiệu lực | Session store + auth |
| A23 | Log flood thử nghiệm | Quan sát backpressure, không bỏ event ưu tiên im lặng | Queue/metrics/sink |
| A24 | Audit retention hết hạn | Data lifecycle thực thi theo policy và legal hold | Storage lifecycle |
| A25 | Một job retry nhiều lần | Phân biệt attempt/execution/committed effect | Job state + audit |
| A26 | Artifacts downloaded qua signed URL | Nối issuer/capability và downstream access theo khả năng hệ thống | Issuer + storage access |

**Giới hạn cần nêu:** Không phải storage provider nào cũng trả chi tiết identity người tải qua signed URL như API ứng dụng. Vì bearer capability có thể được chuyển tiếp, audit cần phân biệt **ai phát link**, **ai được dự kiến nhận**, và **điều thực tế backend quan sát**; không tự tuyên bố biết người thật đã bấm link.

### Given–When–Then

```text
Given: User A có ID ổn định và request ID do server cấp.
When: A yêu cầu quyền đọc tài liệu B1 nhưng policy từ chối.
Then: Không có bytes/URL có hiệu lực.
And: Audit nêu đúng actor A, action, B1, DENY và policy decision.

Given: Một admin được phê duyệt cấp role cho user B.
When: Database commit thay đổi role.
Then: Có committed event bền vững liên kết transaction/version.
And: Nếu relay retry, không bị hiểu thành nhiều lần cấp role khác nhau.

Given: Export worker chạy job của user A.
When: Worker xử lý job sau khi queue gửi message.
Then: Audit nối actor A, workload worker, job, scope và outcome.
And: Worker không tin trường actor tự khai từ message chưa xác minh.

Given: Audit collector không khả dụng.
When: Một thao tác yêu cầu mandatory durable audit được thực hiện.
Then: Hành động tuân thủ chính sách dừng/buffer bền vững được định nghĩa.
And: Không âm thầm commit rồi mất bằng chứng bắt buộc.
```

## 23. Test code minh họa

Unit test event giúp phát hiện lỗi mapping, nhưng không thay integration test với identity issuer và audit sink thật.

```python
# Ví dụ pytest mô tả mục tiêu, không chạy nguyên trạng nếu
# exception, auth verifier, publisher, fixture chưa được triển khai.
def test_audit_does_not_confuse_actor_and_workload():
    context = IdentityAuditContext(
        actor=VerifiedPrincipal(
            issuer_ref="trusted-idp",
            subject_ref="user-A",
            tenant_ref="tenant-A",
        ),
        workload=VerifiedWorkload(
            service_id="export-worker",
            environment="production",
        ),
        request_id="req-server-1",
        correlation_id="trace-1",
        delegated_scope_ref="job-J1",
    )
    resource = Resource(
        id="invoice-A1",
        tenant_ref="tenant-A",
        version=3,
    )

    event = make_audit_event(
        context, "invoice:export", resource, "ALLOW", "dec-1"
    )

    assert event["actor_ref"] == "user-A"
    assert event["executing_workload_ref"] == "export-worker"
    assert event["delegation_ref"] == "job-J1"
    assert event["resource_ref"] == "invoice-A1"


def test_event_must_not_contain_raw_credential():
    # Validator nên inspect serialization thực và nested fields.
    event = {
        "event_type": "authn.login.failed",
        "actor_ref": "user-opaque",
        "reason_category": "invalid-credential",
    }
    serialized = str(event)
    assert "Bearer " not in serialized
    assert "refresh_token" not in serialized
    assert "password" not in serialized


def test_decision_event_is_not_commit_evidence():
    context = create_test_identity_audit_context()
    resource = Resource("invoice-A1", "tenant-A", 3)
    event = make_audit_event(
        context, "invoice:read", resource, "ALLOW", "dec-7"
    )

    assert event["event_type"] == "authorization.decision"
    assert event["outcome"] == "ALLOW"
    assert event.get("committed") is not True
```

**Đặc biệt:** test thứ hai chỉ là kiểm tra chuỗi rất đơn giản, **không thể chứng minh mọi secret đều không bị log**; test production cần dùng schema allow-list, injection token giả an toàn ở mọi nhánh lỗi, log collector thật và phát hiện các vị trí copy bí mật. Không dùng secret production trong kiểm thử.

## 24. Chỉ số vận hành để nhận biết audit có còn đáng tin

Một dashboard audit nên theo dõi **độ tin cậy của bằng chứng**, không chỉ số log/giây.

- **Outbox backlog và lag:** khoảng thời gian từ business commit tới audit sink nhận.
- **Event ingestion success/failure:** số receipt, retry, dead-letter hoặc drop theo loại event.
- **Schema validation failures:** event thiếu actor/action/outcome hoặc sai phiên bản.
- **Missing correlation:** tỉ lệ job không nối được creator, execution và artifact.
- **Anonymous/unknown actor ratio:** theo kỳ vọng của loại hoạt động; tăng bất thường cần điều tra.
- **Credential/role changes:** xu hướng cấp quyền cao, revoke, break-glass và thay trust anchor.
- **Denied sensitive attempts:** tăng bất thường, theo tenant/workload nhưng tránh lộ dữ liệu ra dashboard rộng.
- **Timestamp skew và late arrival:** phát hiện nguồn log có clock hoặc network bất thường.
- **Tamper/permission alerts:** nỗ lực xóa/chỉnh retention, thay quyền đọc audit hoặc đóng collector.
- **Retention/backups:** bản sao nào còn được truy xuất, legal hold và lifecycle.
- **Redaction violations:** phát hiện token hoặc sensitive payload giả trong canary tests.
- **Cross-source reconciliation:** số role grants trong source DB khác số committed audit evidence sau deadline.

### Mẫu phân loại trạng thái

```text
PASS:
  Sự kiện cần thiết đã được nhận/xác minh và quan hệ nhân quả có đủ.

PENDING:
  Business commit đã có, event durable trong outbox nhưng chưa tới sink;
  lag còn trong giới hạn được chấp nhận.

FAIL:
  Event bị thiếu quá deadline, sai actor/outcome, bị sửa/xóa trái phép
  hoặc lộ credential.

UNKNOWN:
  Chưa đủ bằng chứng hoặc nguồn log không thể truy vấn.

NOT_APPLICABLE:
  Loại sự kiện không yêu cầu cho luồng này, có lý do được phê duyệt.
```

**Đừng biến `UNKNOWN` thành `PASS`.** Một hệ thống được thiết kế để audit phải có cách nhận ra rằng **bản thân việc audit đang thiếu dữ kiện**.

## 25. Quy trình thiết kế identity có thể audit trước triển khai

### Bước 1 — Liệt kê các subject và điểm thẩm quyền

Tạo danh sách human identity, service identity, batch job, delegated subject, account hỗ trợ, admin, policy issuer và storage identity. Phân biệt stable subject ID, alias và credential.

### Bước 2 — Xác định hành động và tài sản nhạy cảm

Ví dụ: login, MFA reset, tạo user, cấp role, đổi policy, cấp credential, truy cập tài liệu riêng tư, export, ký URL, break-glass, backup và xóa log.

### Bước 3 — Vẽ đường thực thi và ranh giới tin cậy

Đánh dấu client → identity verifier → API/PEP → PDP → DB/storage → queue/worker → artifact → audit collector. Xác định đường bypass và những nguồn dữ liệu caller tự khai.

### Bước 4 — Viết invariant và event contract

Với mỗi hành động, xác định ai được phép, actor nào phải xác minh, resource/scope nào bị tác động, outcome nào cần ghi và mức độ **durable/latency** chấp nhận được.

### Bước 5 — Chọn cơ chế liên kết và nhất quán

Sử dụng request/job/trace/causation IDs, policy decision ID và transaction/version khi phù hợp. Đối với thay đổi trạng thái quan trọng, cân nhắc outbox; đừng gửi `COMMITTED` trước commit.

### Bước 6 — Thiết kế bảo vệ audit store

Phân quyền producer/reader/admin, tách nhiệm vụ, append-only/retention, integrity, backup, khóa và kiểm soát thay policy/retention; ghi rõ giới hạn của mỗi biện pháp.

### Bước 7 — Thiết kế riêng tư và vòng đời

Dùng field allow-list, redaction, pseudonymous identifiers, TTL/retention theo loại sự kiện, quyền xem audit theo tenant, cơ chế xử lý dữ liệu cần xóa hoặc giữ.

### Bước 8 — Kiểm thử lỗi và đường vòng

Sai issuer/audience, header giả, policy timeout, DB rollback, audit relay crash, retry duplicate, job actor bị sửa, quyền support hết hạn, SIEM outage, log flooding, direct storage/legacy API.

### Bước 9 — Tạo bằng chứng nghiệm thu và owner

Có matrix **invariant → event → producer → sink → query → test → owner**. Khi phát hiện GAP, ghi rủi ro và kế hoạch sửa thay vì chỉ kiểm tra số lượng log.

## 26. ADR minh họa cho auditability của identity

```yaml
# Quyết định kiến trúc minh họa, không phải cấu hình triển khai.
decision_id: ADR-IDENTITY-AUDIT-010
title: auditable-identity-and-durable-privilege-change-evidence
status: proposed
scope:
  - human-identity-and-sessions
  - workload-identity
  - role-and-policy-administration
  - delegated-support-access
  - async-export-jobs
invariants:
  - verified-principal-not-supplied-by-client-header
  - never-mix-actor-workload-effective-subject
  - privileged-commits-have-durable-linked-audit-record
  - denial-and-error-never-converted-to-allow
  - no-raw-credential-in-audit
design:
  - issuer-scoped-stable-subject-ids
  - structured-schema-versioned-events
  - job-request-causation-and-transaction-references
  - transactional-outbox-for-local-privileged-commits
  - separate-writer-reader-audit-administration-rights
  - category-based-retention-and-redaction
failure_policy:
  - block-sensitive-changes-if-mandatory-durability-unavailable
  - monitor-outbox-lag-and-audit-sink-errors
  - never-use-audit-failure-to-bypass-authorization
verification:
  - header-spoof-and-wrong-audience-tests
  - commit-rollback-outbox-tests
  - async-actor-propagation-tests
  - denied-request-side-effect-tests
  - audit-immutability-and-redaction-tests
  - retention-and-query-authorization-tests
residual_risks:
  - privileged-operator-or-source-store-compromise
  - clock-skew-and-delayed-event-delivery
  - bearer-capability-holder-attribution-limitations
  - independent-provider-control-plane-logging-gaps
owner: identity-security-and-platform-teams
```

## 27. Bài thực hành: điều tra một lần export trái quyền

**Bối cảnh:** Một công ty có SaaS hóa đơn đa tenant. API, export worker và notification service dùng chung `platform-admin`. IdP chỉ lưu email, không có stable ID. Khi một user yêu cầu export, API lưu message `{"user":"admin@example.test","tenantId":"A","invoiceIds":["A1","B1"],"approved":true}`. Worker tin payload, đọc object storage bằng quyền máy toàn bộ bucket và tạo ZIP. Log chỉ có `export-worker completed`. Đôi lúc DB ghi job thành công nhưng publisher audit timeout. Nhóm vận hành cấp quyền hỗ trợ khẩn cấp bằng tài khoản chung; sự kiện audit ở cùng DB và role có thể xóa.

### Nhiệm vụ

1. **Lập đồ thị danh tính:** human, user session, API workload, worker, storage identity, policy service, operator, approver và audit sink.
2. **Xác định ít nhất tám lỗ hổng**: account dùng chung, email tái sử dụng, message actor tự khai, sai object-level authz, job scope không có thẩm quyền, outcome không có correlation, audit sink phụ thuộc và audit có thể xóa.
3. **Thiết kế stable IDs:** issuer+subject cho human, service ID/env cho workload, job ID/generation và transaction/resource reference.
4. **Thiết kế schema sự kiện** cho login, tạo export, policy decision, job creation, worker execution, ZIP publish, ZIP download, role grant và break-glass.
5. **Viết luồng export an toàn:** API xác thực actor và authorize từng object; queue chỉ chuyển job reference; worker xác minh own identity + job scope + quyền theo policy; storage bị giới hạn quyền.
6. **Phân biệt event attempted, allowed, committed và downloaded**; chỉ ra khi nào có thể kết luận dữ liệu đã thực sự được phát.
7. **Đề xuất transactional outbox và xử lý retry** cho event job/role; xác định kiểm soát khi audit sink unavailable.
8. **Đề xuất bảo vệ audit store:** producer append, reader chỉ truy vấn theo quyền, admin audit tách nhiệm vụ, retention và kiểm tra tamper.
9. **Viết tối thiểu mười kịch bản test âm**, gồm giả header, sai audience, cross-tenant, policy timeout, outbox rollback, relay retry, audit redaction, worker actor giả, quyền support hết hạn và quyền xóa audit.
10. **Lập kế hoạch migration/incident investigation**: chuyển khỏi shared identity, gắn actor/job context, review credential/role, xử lý những giai đoạn log cũ không thể quy nguồn.

### Gợi ý hướng giải

- Không cố đoán actor từ email hoặc service account chung của log cũ. **Đánh dấu khoảng không chắc chắn** và chỉ kết luận trong giới hạn bằng chứng còn lại.
- Tách human principal, workload caller, delegated effective subject và object/tenant scope. Token hoặc event từ client không được tự trở thành verified context.
- Khi API tạo job, lưu actor/scope server-side, decision ID và transaction/outbox record phù hợp. Worker lấy dữ liệu từ nguồn có thẩm quyền.
- E2E phải chứng minh không có ZIP chứa B1 nếu A không có quyền, dù worker có credential đúng.
- Audit của role grant phải liên kết transaction, còn log denied/attempt cần pipeline thích hợp dù không có DB commit.
- Không cho người quản trị ứng dụng xóa log quản trị của chính họ; khi có break-glass phải có actor/incident/approval/thời hạn và giám sát.
- Giảm dữ liệu audit: lưu ID tham chiếu và reason category; không dump token, hóa đơn hoặc signed URL.
- Khi hệ thống cũ không có stable ID/correlation, không nên **tạo lại những liên kết chưa được chứng minh** chỉ để có báo cáo đẹp.

## 28. Những hiểu lầm thường gặp

**“Có login và JWT là audit được danh tính.”** Không đủ. Token có thể hợp lệ nhưng hệ thống vẫn không liên kết được role change, job và storage access; xác thực không thay audit outcome.

**“Lưu email là biết chính xác người dùng.”** Không luôn đúng, vì email có thể đổi, tái cấp hoặc chia sẻ; cần stable issuer-scoped subject reference.

**“Service account riêng đủ để audit user cuối.”** Không. Cần initiating actor/delegated authority và job context, không chỉ workload thực thi.

**“Log `200` chứng minh thao tác đã commit.”** Không. HTTP success, policy allow, DB commit và artifact delivered là những giai đoạn khác nhau.

**“Hash chain làm log không thể bị xóa.”** Không. Nếu attacker giữ quyền chỉnh cả chain, khóa và anchor, họ có thể sửa lịch sử trong mô hình chưa đủ bảo vệ.

**“Ghi tất cả request body giúp điều tra tốt nhất.”** Không. Dễ lộ secret/PII, tạo surface mới và tăng chi phí; schema theo nhu cầu điều tra tốt hơn.

**“Outbox giải quyết exactly-once trên mọi hệ thống.”** Không. Nó gắn transaction cục bộ với event bền vững; relay vẫn có thể gửi lặp và các dịch vụ ngoài cần xử lý riêng.

**“Audit sink lỗi thì luôn phải dừng toàn bộ sản phẩm.”** Không nhất thiết. Cần chính sách theo loại hành động, độ nhạy và durability, tránh cả silent loss lẫn làm mất khả dụng không cần thiết.

**“Timestamp UTC là đủ suy ra mọi thứ tự.”** Không. Cần transaction version, event causation và xem xét clock skew/late arrival.

**“Signed URL log được thì biết ai đã tải.”** Không luôn đúng vì bearer capability có thể được chuyển tiếp; phân biệt người phát, người nhận dự kiến và endpoint/storage thực sự quan sát.

**“Không có event tức là hành động không xảy ra.”** Không thể kết luận khi pipeline lỗi, route bypass hoặc log bị xóa; cần đối chiếu nhiều nguồn và đánh dấu không chắc chắn.

## 29. Checklist thiết kế identity có thể audit

- [ ] Có stable ID và issuer/namespace rõ ràng cho human, service/workload, target subject và các job quan trọng.
- [ ] Không dùng email/display name, header client hoặc token chưa xác minh làm nguồn actor chính.
- [ ] Phân biệt initiating actor, authenticated principal, effective subject, delegated scope, executing workload và approver.
- [ ] Quyền trên action/resource/tenant/context được kiểm tra riêng với authentication.
- [ ] Event taxonomy có provisioning, deprovisioning, login/MFA, session/credential, role, policy, delegation và break-glass khi liên quan.
- [ ] Mỗi event nhạy cảm có event ID, schema version, producer, environment, actor, action, resource, outcome và thời gian phù hợp.
- [ ] Audit dùng các trạng thái attempted, denied, allowed, committed, failed, published/downloaded đúng ngữ nghĩa; không đánh đồng.
- [ ] Policy decision ID/revision và kết quả PEP được liên kết khi điều tra yêu cầu.
- [ ] Job bất đồng bộ giữ actor/job ID/scope/generation và workload thực thi, không tin payload tự khai.
- [ ] Correlation/causation IDs được quản lý và không bị coi là quyền bảo mật.
- [ ] Resource version/transaction ref giúp xác minh commit và thứ tự khi timestamp không đủ.
- [ ] Thao tác thay quyền quan trọng có durable evidence; tránh success event trước commit.
- [ ] Outbox/relay có idempotency, retry, backlog alert và cơ chế đối soát theo phạm vi thiết kế.
- [ ] Audit sink lỗi có chính sách fail-secure/durability theo loại hành động, không bỏ authz để phục vụ tiếp.
- [ ] Producer không thể tùy ý xóa audit record đã nhận; quyền reader/admin được tách thích hợp.
- [ ] Đã xem tamper evidence, retention/lock/backup và giới hạn của hash/signature trong threat model.
- [ ] Sự kiện không có raw password, MFA secret, token, private key, signed URL bearer hoặc bytes dữ liệu nhạy cảm không cần thiết.
- [ ] Audit query/API và SIEM/backup được phân quyền, hạn chế truy xuất chéo tenant, có retention và xử lý riêng tư.
- [ ] Có audit control-plane cho trust anchors, IAM/RBAC, service identities, retention policy và emergency access.
- [ ] Có test dương/âm cho identity spoof, wrong audience, policy timeout, cross-tenant và support delegation.
- [ ] Có test DB rollback/commit, event retry, worker crash, duplicate, out-of-order, mất audit sink và log flooding.
- [ ] Kết quả nghiệm thu đối chiếu business DB, job, storage, artifact và audit, không chỉ HTTP 200/403 hoặc line coverage.
- [ ] Event thiếu/sai/không thể xác minh được đánh dấu `FAIL` hoặc `UNKNOWN` theo policy, không tự cho `PASS`.
- [ ] Có owner và trigger review khi đổi IdP, policy, service identity, queue, storage, event schema, retention hoặc admin workflow.

## Kết luận

**Thiết kế identity có thể audit** là thiết kế danh tính, ủy quyền và luồng xử lý sao cho có thể tái dựng một hành động bảo mật bằng bằng chứng có nguồn đáng tin: **ai khởi tạo, danh tính nào thực thi, quyền gì được kiểm tra, tài sản nào bị tác động và kết quả thực tế có xảy ra không**. Cần stable IDs, phân biệt actor với workload và delegated subject, event schema theo giai đoạn, liên kết request/job/transaction, bảo vệ audit trail trước sửa xóa và chống rò credential. Với những hành động nhạy cảm, transactional outbox, event idempotency, failure semantics và đối chiếu nhiều nguồn giúp giữ tính nhất quán giữa **thay đổi quyền** và **bằng chứng của thay đổi đó**. Kết hợp **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing và defense in depth** giúp identity có thể giải trình mà không biến audit thành một đường lộ dữ liệu hoặc một điểm tin cậy không được kiểm soát.
