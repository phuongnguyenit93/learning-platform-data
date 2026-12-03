# Audit log không thể bị sửa tùy tiện

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **audit log là bằng chứng về hành động và quyết định**, không phải chỉ là các dòng `console.log` phục vụ debug.
2. Phân biệt **append-only**, **tamper-resistant**, **tamper-evident**, **immutable storage**, **WORM**, **integrity verification**, **retention**, **durability** và **non-repudiation**, tránh khẳng định một cơ chế bảo đảm những thuộc tính mà nó không có.
3. Lập threat model khi service bị RCE, operator/admin có quyền cao, database bị chiếm, log pipeline ngừng hoạt động, thời gian bị sai và kẻ tấn công cố **sửa, xóa, chèn, sắp xếp lại hoặc che giấu sự kiện**.
4. Thiết kế **audit event schema** với actor, executor, action, target, tenant, decision, outcome, correlation và thời gian; phân biệt **ai yêu cầu**, **ai thi hành** và **điều gì thực sự xảy ra**.
5. Xây pipeline audit có identity riêng, quyền tối thiểu, **separation of duties**, append-only ingest, integrity controls, kiểm chứng định kỳ và replication tới trust domain độc lập.
6. Biết khi nào dùng **hash chain, chữ ký số/HMAC, Merkle tree, checkpoint/anchor độc lập, object versioning hoặc WORM retention**; hiểu giới hạn của từng cơ chế nếu log bị bỏ sót ngay từ đầu.
7. Xử lý thất bại audit một cách an toàn, không làm lộ secrets/PII, hỗ trợ truy vấn điều tra có kiểm soát và thiết kế bài kiểm thử chứng minh việc sửa log bị **ngăn chặn hoặc phát hiện có bằng chứng**.
8. Viết ADR, runbook, checklist và review quyết định kiến trúc về accountability trước khi triển khai.

## 1. Tình huống: người quản trị xóa dấu vết sau khi cấp quyền

Một SaaS nhiều tenant có API quản trị:

```http
POST /api/tenants/tenant-A/roles/assign HTTP/1.1
Authorization: Bearer <VERIFIED_ADMIN_TOKEN>
Content-Type: application/json

{"targetUserId":"user-77","roleId":"export-admin"}
```

API ghi một dòng log vào cùng database mà ứng dụng sử dụng:

```sql
INSERT INTO audit_logs (actor_id, action, target_id, created_at)
VALUES ('admin-12', 'role.assign', 'user-77', now());
```

Đội bảo mật cho rằng mọi thay đổi đều truy vết được. Nhưng service account `application_prod` có quyền `SELECT/INSERT/UPDATE/DELETE` trên bảng `audit_logs`, và database administrator có thể sửa cả dữ liệu nghiệp vụ lẫn bảng audit. Sau khi cấp quyền trái phép, kẻ tấn công có thể chạy:

```sql
-- PHẢN VÍ DỤ: một quyền nguy hiểm cần phải loại bỏ;
-- đây KHÔNG phải thao tác thực hiện trên hệ thống thật.
DELETE FROM audit_logs WHERE actor_id = 'admin-12';
```

Vấn đề không chỉ là “thiếu log”. **Người có động cơ sửa dữ liệu cũng có thể sửa bằng chứng về hành động của chính mình**. Kể cả một service account bị chiếm qua RCE có thể lợi dụng quyền database để che giấu hành vi. Nếu không có bản sao hoặc checkpoint độc lập, người điều tra khó biết log đã bị mất hay chưa từng tồn tại.

Để bảo vệ accountability, cần hỏi:

- Ai được tạo audit event?
- Ai được quyền **ghi nối thêm** và ai được quyền **sửa/xóa**?
- Log được giữ trong cùng trust boundary với hệ thống bị audit hay không?
- Có thể phát hiện event bị sửa, chèn, xóa, rollback hoặc sắp xếp lại không?
- Ai sở hữu cryptographic keys, retention policy và bằng chứng kiểm chứng?
- Nếu logging thất bại, thao tác nhạy cảm có được tiếp tục không?
- Làm sao bảo vệ dữ liệu cá nhân trong log mà vẫn giữ được chứng cứ?

> **Nguyên tắc:** Audit phải khó bị sửa trái phép **và** mọi thay đổi đến bằng chứng phải được kiểm tra độc lập. Một dòng log tồn tại không đồng nghĩa nó trung thực, đầy đủ hay bất biến.

## 2. Accountability: mục tiêu và phạm vi của audit log

**Accountability** là khả năng gắn hành động/điều kiện thay đổi hệ thống với chủ thể, quyết định, thời điểm và kết quả có thể kiểm chứng theo chính sách. Audit log là một thành phần của accountability, song không thể thay thế cơ chế xác thực, phân quyền hoặc kiểm soát tác động.

### 2.1. Phân biệt các loại log

| Loại dữ liệu | Mục đích chính | Có thể là bằng chứng audit? |
| --- | --- | --- |
| **Application debug log** | Chẩn đoán lỗi code, stack trace | Chỉ khi provenance, integrity và retention phù hợp; mặc định không |
| **Access log** | Request được gọi, trạng thái HTTP | Hữu ích để đối chiếu, chưa chứng minh side effect |
| **Security audit event** | Ai làm gì, với scope, decision/outcome nào | Được thiết kế làm bằng chứng có kiểm soát |
| **Database change log** | Thay đổi bảng, transaction/CDC | Hỗ trợ kiểm chứng dữ liệu nhưng có thể thiếu actor nghiệp vụ |
| **Infrastructure/control-plane audit** | IAM, KMS, policy, network, deploy, admin | Quan trọng để giám sát quyền sửa chính audit |
| **Business ledger** | Ghi nhận giao dịch và trạng thái nghiệp vụ | Là nguồn đối chiếu; có thể có bảo vệ độc lập |
| **Trace/metrics** | Hiệu năng, correlation, usage | Bổ trợ điều tra; không bảo đảm toàn vẹn/đầy đủ |

Một `HTTP 200` trong access log không chứng minh hành động cấp quyền đã commit. Một event `REQUEST_ACCEPTED` cũng không chứng minh bên nhận bên ngoài đã thực hiện giao dịch.

### 2.2. Các thuộc tính cần kiểm định riêng

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Completeness** | Sự kiện bắt buộc có được ghi đủ không? | Mọi lần đổi role đều có audit? |
| **Integrity** | Nội dung có bị thay đổi ngoài quy định? | Hash/chữ ký/checkpoint không khớp |
| **Authenticity/provenance** | Nguồn sự kiện có thực sự là producer đã khai? | Workload identity được verifier xác nhận |
| **Ordering** | Có thể dựng thứ tự liên quan đủ chính xác không? | Sequence per stream + DB commit order |
| **Availability/durability** | Có còn đọc được khi một thành phần lỗi? | Replica/backup độc lập |
| **Retention** | Giữ trong thời hạn được duyệt? | WORM retention + lifecycle policy |
| **Confidentiality** | Ai được xem dữ liệu audit? | Search/read ACL, encryption và redaction |
| **Verifiability** | Có thể kiểm lại bằng chứng từ nguồn độc lập? | External anchored checkpoint |
| **Attribution** | Có đủ actor, executor, grant và đối tượng? | Không gán mọi job cho “system” |

Một hệ thống có thể bảo vệ integrity rất tốt nhưng **không complete** nếu attacker bỏ qua logger hoàn toàn. Ngược lại, log được ghi đầy đủ nhưng bất kỳ admin nào cũng có thể xóa thì không đáng tin trong điều tra chống người nội bộ.

### 2.3. “Không thể bị sửa” cần diễn đạt chính xác

Trong kiến trúc thực tế, ít có hệ thống nào bảo đảm **mọi đối thủ, kể cả người kiểm soát vật lý/toàn bộ root keys, vĩnh viễn không thể thay đổi bất kỳ byte nào**. Mục tiêu nên cụ thể:

1. **Prevent**: principal vận hành bình thường không có API/quyền sửa/xóa audit đã ghi.
2. **Detect**: thay đổi, bỏ sự kiện hoặc rollback được phát hiện bằng integrity proofs, checkpoint hoặc đối chiếu nguồn độc lập.
3. **Preserve**: retention/replication ngăn một compromise đơn lẻ tiêu hủy toàn bộ chứng cứ.
4. **Respond**: có cảnh báo, bảo toàn bằng chứng và quy trình điều tra khi verification thất bại.

Khi viết yêu cầu, nên dùng cụm như “**append-only đối với application writers; WORM retention theo cấu hình được kiểm chứng; tampering bị phát hiện trong tối đa X phút theo checkpoint cadence**”, thay vì khẩu hiệu “log không bao giờ bị sửa”.

## 3. Threat model: kẻ tấn công muốn xóa dấu vết gì?

### 3.1. Tài sản và trust boundaries

Hệ thống minh họa gồm Browser, Admin API, Job Service, Documents DB, Audit Collector, Audit Storage, Security Verification Service và một checkpoint store độc lập.

```mermaid
flowchart LR
    USER["Actor / admin / attacker"]
    API["Business API<br/>AuthN + AuthZ"]
    DB[("Business DB")]
    AGENT["Audit producer<br/>bounded event emitter"]
    COL["Audit collector<br/>authenticate + validate"]
    STORE[("Protected audit store<br/>append/WORM controls")]
    VERIFY["Verifier<br/>separate identity"]
    ANCHOR[("Independent checkpoint store")]
    SOC["Security review / incident"]

    USER -->|"Command"| API
    API -->|"Business transaction"| DB
    API -->|"Signed/verified event context"| AGENT
    AGENT -->|"Authenticated transport"| COL
    COL -->|"Append + seal"| STORE
    COL -->|"Checkpoint/commitment"| ANCHOR
    VERIFY -->|"Read/check sequence + hashes"| STORE
    VERIFY -->|"Compare anchored values"| ANCHOR
    VERIFY -. "Mismatch/missing heartbeat" .-> SOC
```

Sơ đồ mô tả **trust boundaries đề xuất**, không khẳng định đơn giản “thêm collector” là log đã an toàn. Nếu API, collector, WORM policy, signing key và anchor đều do **cùng một compromised admin** toàn quyền quản lý, tính độc lập thực tế vẫn yếu.

### 3.2. Đối thủ có thể là ai?

1. **User không có quyền** cố giả actor trong request hoặc gửi fake audit event.
2. **Tenant admin có quyền hợp lệ** nhưng muốn giấu hành động nâng quyền, export hoặc xóa dữ liệu.
3. **Application RCE attacker** có quyền dưới danh tính workload và token được gắn với process.
4. **DB administrator** sửa rows, indexes, WAL hoặc backups trong phạm vi quyền của mình.
5. **Logging operator** có quyền cấu hình log sink, filter, retention, pipeline hoặc tắt collector.
6. **Cloud control-plane admin** có khả năng sửa IAM, object lifecycle, KMS grants hoặc routing.
7. **Insider có quyền đọc** sao chép audit logs chứa metadata nhạy cảm.
8. **Đối thủ trên đường truyền** ngắt, chèn, replay event nếu kênh/protocol không bảo vệ.
9. **Attacker chiếm signing key** có thể tạo chữ ký hợp lệ cho dữ liệu giả trong phạm vi khóa đó.
10. **Nhà cung cấp lưu trữ hoặc hệ thống bị hỏng** gây mất/rollback dữ liệu ngoài ý muốn.

Threat model cần nói rõ **quyền thực của mỗi đối thủ**. Không nên mô tả append-only trigger như bảo vệ chống một superuser có thể vô hiệu hóa trigger hoặc thay server binaries.

### 3.3. Những kỹ thuật che giấu thường gặp

| Thủ thuật | Hậu quả | Dấu hiệu/biện pháp cần có |
| --- | --- | --- |
| `DELETE` audit rows | Mất sự kiện | Không cho quyền xóa, WORM, sequence gaps |
| `UPDATE` actor/target/outcome | Quy kết sai | Append-only, hash/signature verification |
| Chèn event giả | Tạo bằng chứng không có thật | Producer identity, schema/issuer binding |
| Đổi timestamp | Che trình tự hoặc phạm vi điều tra | Receipt time + sequence + trusted checkpoint |
| Reorder rows | Làm sai diễn giải | Per-stream monotonic sequence, canonical chain |
| Rollback toàn bộ DB | Mất log mới nhưng hash nội bộ vẫn “hợp lệ” | External checkpoint + replication |
| Cắt đuôi chain | Giấu các event cuối | Published high-water mark/checkpoint và heartbeat |
| Ngừng producer/collector | Không có log mới | Mandatory event contract, monitoring gap, fail policy |
| Sửa/cắt filter | Bỏ qua những action nhạy cảm | Protected config + inventory/mutation tests |
| Retention giảm âm thầm | Xóa sớm hơn chính sách | SoD, WORM lock, alert/config audit |
| Xóa signing key | Không verify log cũ | Key escrow/public key archive/rotation policy |
| Lộ log chứa token | Tạo compromise mới | Minimize, redact, ACL, encryption |

### 3.4. Điểm giới hạn của mọi audit

Nếu một server bị chiếm **trước khi tạo event** và kẻ tấn công thực hiện một hành động bằng đường không được giám sát, hệ thống log có thể không có bằng chứng của hành động đó. Hash chain chỉ kiểm chứng **những event đã được nhận/đóng dấu theo protocol**.

Vì vậy cần **đa nguồn quan sát**: application command audit, DB change logs/CDC, cloud IAM logs, object storage access logs, control-plane events và reconciliation với business state. Các nguồn cũng phải được bảo vệ bằng quyền/retention độc lập.

## 4. Những sự kiện nào bắt buộc phải audit?

Không phải mọi debug message đều có giá trị pháp lý hoặc điều tra tương đương. Hãy phân loại theo **hành động có thể ảnh hưởng bảo mật, quyền, dữ liệu hoặc trách nhiệm**.

### 4.1. Event catalog minh họa

| Nhóm | Event quan trọng | Vì sao cần |
| --- | --- | --- |
| Identity/AuthN | Login success/failure, session revoked, MFA change | Phân tích chiếm tài khoản |
| Authorization | Access DENY, permission grant/revoke, role change | Truy thay đổi đặc quyền |
| Data | Bulk export, delete, retention change, cross-tenant share | Quy kết truy cập/chia sẻ dữ liệu |
| Admin/Control plane | IAM policy change, service account role change | Phát hiện đường nâng quyền |
| Crypto/PKI | Key rotate/delete, trust anchor/CA policy change | Kiểm tra integrity/authenticity |
| Audit infrastructure | Audit config/retention change, verifier fail, access logs | Theo dõi người sửa chính bằng chứng |
| Deployment | Production release, rollback, feature flag/security rule change | Gắn sự cố với thay đổi hệ thống |
| Jobs/Providers | Request accepted, execution, final outcome, cancellation | Không nhầm retry với effect đã xảy ra |
| Break-glass | Emergency elevation, approval, use, revoke | Phát hiện và review đặc quyền khẩn |
| Resource limits | Quota override, costly job admission, policy disabled | Phân tích abuse availability |

### 4.2. Ưu tiên sự kiện có tác động cao

Một event `user.clickedButton` ở frontend không đủ chứng minh DB đã commit. Với `tenant.role.assign`, nên có thông tin:

- Actor đã được xác minh và **scope tenant**.
- Target user/membership và **role trước/sau** ở mức có thể audit an toàn.
- Permission/approval/policy version cho quyết định.
- Decision **ALLOW/DENY** trước side effect.
- Execution result **COMMITTED/FAILED/UNKNOWN**.
- Correlation với request, transaction và các downstream events.

Không cần ghi secret hay raw token để có bằng chứng. Nhiều trường quan trọng có thể là references tới nguồn bền vững có ACL thay vì bản sao dữ liệu nhạy cảm.

### 4.3. Đừng chỉ log thành công

Các lần truy cập bị **DENY** vào API quản trị, role assignment ngoài scope, sai tenant hoặc nghi replay cũng quan trọng. Nhưng nếu attacker có thể gửi vô hạn request DENY và mỗi request tạo audit record 1 MB, **audit logging tự trở thành mục tiêu resource exhaustion**.

Cần schema, size/rate controls, bounded ingestion và chính sách xử lý overload mà không tự cho phép mất các sự kiện bắt buộc.

## 5. Thiết kế audit event schema để truy trách nhiệm

### 5.1. Event mẫu

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7a18",
  "source": "identity-service-prod",
  "sourceSequence": 8713,
  "occurredAt": "2026-12-03T04:00:04.320Z",
  "receivedAt": "2026-12-03T04:00:04.384Z",
  "actor": {
    "type": "user",
    "id": "admin-12"
  },
  "executor": {
    "type": "workload",
    "id": "identity-service-prod"
  },
  "tenantId": "tenant-A",
  "action": "tenant.role.assign",
  "resource": {
    "type": "membership",
    "id": "membership-77"
  },
  "decision": "ALLOW",
  "outcome": "COMMITTED",
  "policyVersion": "authz-2026-12",
  "requestId": "req-901",
  "commandId": "cmd-421",
  "approvalRef": "approval-88",
  "reasonCode": "ROLE_ASSIGNMENT_APPROVED"
}
```

Các ID/timestamp là **dữ liệu minh họa**. JSON này là **logical event trước khi được seal**, không phải tự nó có integrity proof. Bên nhận phải xác minh producer identity, schema, kích thước và sequence, sau đó append/sign/hash theo protocol.

### 5.2. Trường và nguồn tin cậy

| Trường | Ý nghĩa | Nguồn nên sử dụng |
| --- | --- | --- |
| `eventId` | Nhận diện một logical event, hỗ trợ dedup | Producer/collector theo protocol được verify |
| `source` | Service phát event | mTLS/workload identity hoặc signature verifier |
| `sourceSequence` | Vị trí trong stream nguồn | Server-owned per-stream counter/transaction |
| `occurredAt` | Thời gian producer ghi nhận hành động | Clock được quản lý, có giới hạn tin cậy |
| `receivedAt` | Thời gian collector tiếp nhận | Clock/receipt của collector |
| `actor` | Chủ thể phát sinh intent | Verified session/token/approval context |
| `executor` | Workload làm tác động thực tế | Workload identity, job grant |
| `tenantId` | Boundary tài nguyên | Verified tenant/resource owner |
| `action` | Operation nghiệp vụ | Server-defined enum, không tin client |
| `resource` | Đối tượng chính | Scoped lookup đã được kiểm quyền |
| `decision` | Kết quả policy check | PEP/PDP theo policy version |
| `outcome` | Kết quả thực sự | DB transaction/worker/provider confirmation |
| `requestId` | Correlation kỹ thuật | Ingress trusted, chống spoof nếu dùng làm evidence |
| `commandId` | Một logical intent giữa retries | Job/command ledger |
| `approvalRef` | Phê duyệt bổ sung | Approval service có audit độc lập |

### 5.3. Actor, executor và delegated identity

Một worker xuất file từ job do user khởi tạo có ít nhất ba identity cần tách:

```text
initiator/actor  = user-17
approver         = admin-22 (nếu cần)
executor         = export-worker-prod
job              = job-901
resource         = tenant-A/document-91
```

Nếu chỉ ghi `actor="system"`, auditor không biết ai yêu cầu. Nếu chỉ ghi user, sẽ không biết workload nào thực thi, dùng grant nào và có vượt deadline không.

### 5.4. Decision khác outcome

Một request có thể được PEP cho phép nhưng DB transaction rollback, provider timeout hoặc worker crash:

```text
AUTHZ: ALLOW
COMMAND: ACCEPTED
JOB: STARTED
PROVIDER: UNKNOWN
RECONCILIATION: SUCCEEDED
```

Không gộp thành một dòng `success=true` khi chưa có bằng chứng. Với command bất đồng bộ, ghi những **chuyển trạng thái đáng tin** và liên kết bằng command/job ID.

### 5.5. Không ghi raw secrets, dữ liệu quá mức

Các trường nên tránh trong audit:

- Raw bearer/access/refresh token, session cookie hoặc password.
- Private key, API key, webhook signing secret, database credentials.
- Toàn bộ nội dung hợp đồng, file upload hoặc health/medical records.
- Signed download URL còn hiệu lực.
- Full request/response body nếu chỉ cần event action/resource/outcome.
- Headers và query parameters chứa PII ngoài nhu cầu điều tra.

**Audit log không phải nơi lưu hồ sơ dữ liệu thô.** Một hệ thống audit có integrity cao nhưng lộ credentials trong log có thể gây sự cố bảo mật nghiêm trọng hơn.

## 6. Append-only: bảo vệ đầu tiên ở đúng lớp

**Append-only** nghĩa là writer có thể thêm records nhưng không được tùy ý sửa hoặc xóa records đã commit trong phạm vi bảo đảm được thiết kế.

### 6.1. Quyền app và quyền quản trị phải tách

```text
application business service:
  - can send validated audit events
  - cannot UPDATE/DELETE audit records
  - cannot modify retention or signing keys

audit collector:
  - can append authenticated events
  - cannot alter sealed history after checkpoint
  - cannot change its own trust policy

audit verifier:
  - can read audit/checkpoints and report mismatches
  - cannot rewrite signed/anchored records

audit/security admin:
  - can review and approve policy/config changes
  - cannot unilaterally erase evidence
```

Điểm thiết kế then chốt: application runtime bị RCE không nên có quyền xóa audit, và một database admin nghiệp vụ không nên tự quản lý cả audit retention, KMS grants và external anchor.

### 6.2. Cần phân biệt append-only ở API và immutable ở storage

Một REST endpoint chỉ cung cấp `POST /audit/events` nhưng backend sử dụng DB role có `DELETE` không trở thành immutable. Ngược lại, DB role chỉ `INSERT` có thể bị bypass bởi người có quyền sửa schema/table, restore snapshot, xóa volume hoặc thay cấu hình storage.

Do đó:

- **Application-level append-only:** service chỉ có quyền append.
- **Storage-level enforcement:** write-once/retention/object lock theo sản phẩm cụ thể.
- **Cryptographic tamper evidence:** verifier phát hiện lịch sử không khớp commitment độc lập.
- **Administrative separation:** quyền sửa policy/khóa/retention không nằm trong một danh tính có thể kiểm soát mọi lớp.

### 6.3. Bất biến tối thiểu

1. Một record đã được xác nhận **committed/sealed** không bị sửa/xóa bằng API ứng dụng.
2. Event có nguồn đã xác minh; principal của producer không được tự khai quyền khác.
3. Không có transaction business nhạy cảm được khẳng định đã audit nếu commit audit chưa xảy ra theo contract.
4. Mọi thay đổi cấu hình audit pipeline/retention/keys phải có audit ở **đường độc lập** và review.
5. Mọi mất kết nối, drop, mismatch, sequence gap và verification failure phải có tín hiệu vận hành.

## 7. Tamper-resistant, tamper-evident và WORM

### 7.1. Các thuật ngữ rất dễ bị dùng lẫn

| Thuật ngữ | Điều nó bảo đảm trong phạm vi cấu hình | Điều KHÔNG tự bảo đảm |
| --- | --- | --- |
| **Tamper-resistant** | Khó sửa/xóa bằng những quyền/đường thao tác xác định | Kẻ có toàn quyền mọi lớp không thể tấn công |
| **Tamper-evident** | Thay đổi sau seal có thể phát hiện bằng verification | Bảo đảm không ai có thể thay đổi |
| **Append-only** | Writer thông thường chỉ thêm records | Không ai có thể truncate/restore storage |
| **WORM / immutable retention** | Giới hạn rewrite/delete của object/record trong thời hạn theo semantics sản phẩm | Producer luôn ghi đủ event, dữ liệu tự xác thực |
| **Object versioning** | Có các phiên bản object, giúp recovery/truy vết | Một privileged actor không thể xóa toàn bộ versions |
| **Digital signature** | Ràng buộc dữ liệu với key được verify | Mọi event bị bỏ trước signing đều được phát hiện |
| **Hash chain** | Phát hiện sửa dữ liệu đã nối chuỗi nếu có trusted anchor | Chống rollback cùng cả hash chain khi không có anchor |
| **Independent replication** | Hỗ trợ bảo toàn chứng cứ khi một nơi lỗi/chiếm | Replica không cùng blast radius nếu dùng cùng admin credentials |

### 7.2. WORM phải có retention và quyền cấu hình rõ

Một object-lock/retention feature được đặt tên “immutable” chưa đủ để kết luận:

- Nó áp dụng lên **từng object version hay một key logic**?
- Ai có quyền thay đổi/bypass retention hoặc legal hold?
- Chế độ governance và compliance (nếu nhà cung cấp hỗ trợ) khác nhau thế nào?
- Retention có áp dụng ngay từ lúc ghi hay chỉ sau khi policy cập nhật?
- Versioning, lifecycle, replication và backup có giữ bảo đảm như mong muốn?
- Khi expiry, ai có thể xóa và verification artifacts còn đủ không?

**Phải đối chiếu đúng tài liệu và cấu hình của sản phẩm lưu trữ thực dùng**. Một tên tính năng chung không chứng minh mọi principal, kể cả cloud account owner, đều không thể thay đổi dữ liệu trong mọi hoàn cảnh.

### 7.3. Tại sao versioning chưa đủ?

Versioning có thể lưu phiên bản cũ khi object được overwrite, nhưng nếu một principal có quyền xóa **toàn bộ object versions** hoặc đổi retention policy, vẫn có thể mất chứng cứ. Versioning giúp recovery; immutability cần thêm chính sách quyền, retention/WORM và kiểm chứng.

### 7.4. Append-only + WORM cũng không chứng minh completeness

Nếu Application Service bị attacker chỉnh để **không phát event `role.assign`**, WORM sẽ giữ trung thực tập log **thiếu event đó**. Cần giám sát producer, sequence/heartbeats, audit ở tầng DB/control plane, và đối chiếu trạng thái nghiệp vụ.

## 8. Hash chain: phát hiện thay đổi chuỗi sự kiện

Một hash chain liên kết mỗi event với hash của event trước. Nếu bất kỳ byte nào của một event đã seal bị thay đổi, việc tính lại sẽ tạo **giá trị khác** khi verifier sử dụng cùng quy tắc canonicalization và boundary.

### 8.1. Công thức khái niệm

Gọi:

- `E_i`: event thứ `i` đã được chuẩn hóa theo schema version.
- `H_i`: commitment/hash ở vị trí `i`.
- `H_0`: giá trị genesis được biết.
- `Hash`: hàm băm mật mã được phê duyệt.

```text
H_0 = Hash("audit-v1/genesis" || streamId || trustedGenesisNonce)
H_i = Hash(
  "audit-v1/event" ||
  streamId ||
  uint64_be(i) ||
  H_(i-1) ||
  encode_canonical(E_i)
)
```

Trong đó `||` biểu thị ghép byte theo **encoding có độ dài/ranh giới rõ**, không phải nối các chuỗi tùy ý có thể nhập nhằng. Tag `audit-v1/event` giúp tách mục đích (domain separation). `streamId` và `i` phải được bind để không chuyển một event từ stream này sang stream khác.

### 8.2. Minh họa thay đổi không hợp lệ

```mermaid
flowchart LR
    G["Genesis H0"] --> E1["E1: role.assign<br/>H1 = Hash(H0, E1)"]
    E1 --> E2["E2: bulk.export<br/>H2 = Hash(H1, E2)"]
    E2 --> E3["E3: key.rotate<br/>H3 = Hash(H2, E3)"]
    E3 --> CP["Checkpoint seq=3<br/>root/hash=H3"]
    A["Attacker sửa E2"] -. "H2/H3 phải đổi" .-> E2
    CP -. "Verifier so khớp anchor" .-> A
```

Nếu kẻ tấn công đổi `E2` thành event khác mà giữ `H2`, verifier tính lại sẽ phát hiện mismatch. Nếu attacker **tính lại toàn bộ H2/H3** nhưng không thể thay checkpoint độc lập, verifier cũng phát hiện không khớp với anchor.

### 8.3. Chỉ hash chain bên trong cùng database chưa đủ

Nếu attacker có quyền sửa cả events và hashes, họ có thể:

1. Sửa event cũ.
2. Tính lại tất cả hashes phía sau.
3. Ghi lại bảng với chuỗi hash tự nhất quán.

Một verifier chỉ đọc **cùng bảng DB bị chiếm** có thể xác nhận chuỗi giả hợp lệ. Cần một **checkpoint/anchor được giữ ngoài quyền kiểm soát của attacker** hoặc chữ ký với khóa không thể bị họ dùng để ký lại lịch sử.

### 8.4. Hash chain cũng cần bảo vệ vị trí cuối

Nếu attacker xóa **cả E9, E10 và hashes tương ứng**, chuỗi E1–E8 vẫn tự hợp lệ. Để phát hiện truncation cần công bố/neo **high-water mark** như `streamId, lastSequence, lastHash, checkpointTime` ở nơi độc lập.

Heartbeat hoặc expected checkpoint cadence giúp phát hiện một stream ngừng ghi; chúng **không chứng minh** mọi hành động đáng lẽ phải tạo event đều đã được ghi.

### 8.5. Per-source hay global chain?

**Per-source/per-partition chains** dễ cấp sequence và scale; mỗi producer hoặc partition có ordering riêng. **Global total-order chain** có thể tạo nút cổ chai hoặc dependency availability. Thiết kế cần nêu:

- Ai cấp `sourceSequence` và có thể reset nó không?
- Một producer có nhiều replicas thì ai xác định thứ tự?
- Events không đến theo thứ tự vì queue/retry được normalize ra sao?
- Có khóa partition/epoch và watermark nào?
- Có cross-partition checkpoint/root để verifier biết danh sách streams cần kiểm không?

Không tuyên bố có total ordering toàn hệ thống chỉ vì mỗi service đều có timestamp.

## 9. Chữ ký số, HMAC và thẩm quyền của key

### 9.1. Chữ ký số giúp gì?

Một **digital signature** trên event hoặc checkpoint ràng buộc bytes với public key mà verifier tin theo một chính sách issuer/key version. Nếu **signing key không nằm trong quyền kiểm soát của người có thể sửa storage**, attacker khó giả mạo commitment hợp lệ mà không làm lộ key hoặc phá cơ chế chữ ký.

Tuy nhiên:

- Chữ ký không chứng minh nội dung event là **sự thật nghiệp vụ**; signer có thể nhận dữ liệu giả.
- Chữ ký không chứng minh **không thiếu sự kiện** trước khi signer nhận.
- Nếu key bị chiếm, attacker có thể tạo bản ghi hoặc checkpoint giả trong phạm vi key.
- Nếu public key/trust history bị thay cùng lúc, verifier có thể bị dẫn tới khóa giả.
- Nếu log bị truncate, cần **checkpoint số thứ tự và bằng chứng thời gian** độc lập.

### 9.2. HMAC khác chữ ký bất đối xứng

| Công cụ | Kiểm chứng | Đánh đổi |
| --- | --- | --- |
| **SHA-256 hash** | Ai có dữ liệu đều có thể tính lại | Không xác thực người tạo nếu attacker cũng có thể sửa hash |
| **HMAC** | Bên giữ **cùng secret** có thể tính và verify | Người verify cũng có khả năng tạo MAC; khó dùng làm bằng chứng giữa các bên không tin nhau |
| **Digital signature** | Bên có public key verify; signer giữ private key | Cần quản lý signing key, rotation, trusted public-key history |
| **WORM storage** | Storage policy hạn chế rewrite/delete theo thời hạn | Không tự xác thực sự kiện hoặc ngăn bỏ log trước ingest |

Nếu mục tiêu là chứng minh với auditor bên thứ ba, **chữ ký bất đối xứng trên checkpoint** thường giúp tách quyền ký khỏi quyền verify tốt hơn HMAC dùng chung. Nhưng thuật toán, threat model và key custody quyết định phương án thực tế.

### 9.3. Ký event hay ký checkpoint?

Hai lựa chọn:

1. **Per-event signing**: tăng tính xác thực nguồn/khả năng kiểm từng event; overhead và vòng đời khóa lớn hơn.
2. **Signing periodic checkpoints**: seal batch/hash/Merkle root định kỳ; efficient hơn nhưng có **cửa sổ chưa được anchor** giữa các checkpoints.

Có thể kết hợp: service/workload xác thực event khi gửi; collector validate/canonicalize và hash chain; một security-owned signer ký checkpoint và publish ra independent store.

### 9.4. Phân tách khóa và kiểm phiên bản

Signing key cần:

- Thẩm quyền sử dụng chỉ cho ký đúng loại checkpoint/stream.
- Không thể tự sửa policy giữ log hoặc xóa key audit ngoài quy trình.
- KMS/HSM hoặc key protection tương ứng rủi ro; không mặc nhiên nói mọi KMS key là non-exportable.
- Lưu `keyId, algorithm, signer identity, key validity` theo checkpoint.
- Lưu **public keys/trust anchors lịch sử** đủ lâu để verify events cũ.
- Quy trình rotation/revocation và phản ứng khi nghi lộ key.

**Lưu ý:** Key bị revoke hôm nay không làm mọi chữ ký trước đó tự động sai hoặc tự động đáng tin. Cần xem thời điểm ký có bằng chứng và policy đánh giá chữ ký lịch sử sau compromise.

### 9.5. Hạn chế signer bị biến thành oracle

Nếu một writer có thể yêu cầu KMS ký **bất kỳ payload nào**, attacker chiếm writer có thể ký sự kiện giả; cryptographic validity vẫn đúng. Signer cần ràng buộc **principal, purpose, stream, sequence, policy/schema và quyền submit**, hoặc giữ signer ở một boundary có validator đáng tin hơn.

## 10. Merkle tree và checkpoints cho kiểm chứng quy mô lớn

**Merkle tree** tổng hợp nhiều record hashes thành một root. Nếu root được ký/anchor độc lập, có thể kiểm **inclusion proof** cho một event cụ thể hoặc so sánh batch root mà không cần truyền toàn bộ dữ liệu mỗi lần.

### 10.1. Mô hình khái niệm

```mermaid
flowchart BT
    E1["Hash(event 1)"] --> A["Hash(E1,E2)"]
    E2["Hash(event 2)"] --> A
    E3["Hash(event 3)"] --> B["Hash(E3,E4)"]
    E4["Hash(event 4)"] --> B
    A --> ROOT["Merkle root"]
    B --> ROOT
    ROOT --> C["Signed checkpoint + independent anchor"]
```

Hệ thống thực cần định nghĩa **leaf hash, internal hash domain separation, batch boundaries, leaf ordering, handling odd leaves và encoding**. Một root tự tính bên trong vùng bị chiếm không phải bằng chứng độc lập.

### 10.2. Inclusion không phải completeness

Một inclusion proof chỉ chứng minh event E là thành phần của tập đã commit vào root. Nó không chứng minh rằng **mọi event quan trọng từng xảy ra** đều nằm trong tập.

Muốn phát hiện **bỏ record** trong một stream đã xác định, cần sequence/ordering/size commitment và expected ranges; muốn phát hiện thiếu sự kiện nghiệp vụ trước khi logging, cần đối chiếu với nguồn độc lập.

### 10.3. Consistency proof và append-only history

Với một cấu trúc transparency log được thiết kế phù hợp, **consistency proof** có thể chứng minh checkpoint mới là phần mở rộng hợp lệ của checkpoint cũ thay vì một lịch sử hoàn toàn khác. Không nên khẳng định một Merkle tree batch đơn lẻ tự có consistency proofs; điều này phụ thuộc thuật toán **append-only log construction**.

### 10.4. Checkpoint cadence và detection latency

| Tần suất anchor | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| Per event | Cửa sổ không neo nhỏ | Chi phí ký/ghi và throughput |
| Mỗi 10 giây | Gần thời gian thực cho sự kiện nhạy cảm | Phụ thuộc key service/anchor availability |
| Mỗi 1 phút | Cân bằng phổ biến trong một số hệ thống | Cửa sổ sự kiện chưa anchor dài hơn |
| Mỗi 1 giờ | Ít thao tác, đơn giản | Attacker có nhiều thời gian trước khi khóa commitment |

Các chu kỳ chỉ **minh họa**. Chọn theo thời gian phát hiện mong muốn, mức rủi ro, khả năng xử lý và yêu cầu retention. Nếu anchor định kỳ mà hệ thống ngừng ghi ngay sau một sự kiện nhạy cảm, monitor phải phát hiện **missing expected checkpoint**.

## 11. External anchoring: chống lịch sử giả tự nhất quán

**Anchor** là bằng chứng commitment được đặt ở một domain mà adversary không thể âm thầm sửa cùng với primary logs.

### 11.1. Checkpoint record minh họa

```json
{
  "schemaVersion": 1,
  "streamId": "identity-prod/partition-7",
  "epoch": 4,
  "fromSequence": 8700,
  "toSequence": 8799,
  "eventCount": 100,
  "lastChainHash": "hex-digest-of-last-event",
  "merkleRoot": "hex-digest-of-batch-root",
  "checkpointId": "checkpoint-8799",
  "signedAt": "2026-12-03T04:05:00Z",
  "signerKeyId": "audit-checkpoint-key-v3",
  "signature": "signature-over-canonical-checkpoint-fields"
}
```

Đây là **schema khái niệm**, không chứa digest/signature mật mã thật. Trong triển khai, các bytes được ký phải được canonicalize theo protocol; `signature` không được nằm trong chính payload mà thuật toán ký trên đó trừ khi có định nghĩa tách rõ.

### 11.2. Nơi anchor có thể đặt

Một số khả năng tùy hệ thống:

- Object storage WORM trong **tài khoản/tenant bảo mật khác**, với IAM và retention độc lập.
- Một audit/transparency service do security organization quản lý, với keys và logs riêng.
- Một notarization/timestamping service được tin theo yêu cầu, có bằng chứng receipt.
- Một repository/ledger append-only khác với phân tách administrative authority.
- Một bản sao offline/air-gapped hoặc vault nhận checkpoints định kỳ, theo yêu cầu phục hồi.

Không phải cứ “khác bucket” là độc lập: hai buckets dùng cùng compromised IAM role/KMS policy có thể có cùng blast radius.

### 11.3. Cần giữ gì để verify lịch sử?

- Events/batches và canonical schema versions.
- Chain genesis/epoch/stream IDs.
- Checkpoints (sequence, root/hash, timestamp).
- Signatures và **public key/trust history**.
- Evidence receipt từ independent store/notary.
- Metadata về kiểm tra missing streams/heartbeats.
- Thuật toán hash/signature/serialization và công cụ verifier version phù hợp.

Nếu chỉ giữ một chuỗi hex hash trong email nhưng không biết nó được tính trên những bytes nào và signer nào, khả năng kiểm lại bị hạn chế.

### 11.4. Two-way verification

Verifier cần lấy **checkpoint ở trusted store trước**, rồi đọc event range từ primary log và tính lại. Nếu lấy cả log lẫn “trusted hash” từ cùng database bị chiếm, có thể xác minh nhầm lịch sử giả.

Với nhiều replicas, có thể so sánh roots/high-water marks và kiểm chứng signatures. Nếu phân kỳ, đừng tự chọn bản “mới nhất” làm đúng nếu chưa xác định bằng chứng external authority.

## 12. Timestamp và ordering: thời điểm nào đáng tin?

### 12.1. Ba thời điểm không giống nhau

```text
occurredAt   = application ghi nhận hành động
receivedAt   = collector nhận/validate event
anchoredAt   = independent service xác nhận checkpoint
```

**Application clock** có thể sai, bị chỉnh hoặc message đến chậm. **Collector clock** cũng không tuyệt đối chống giả mạo nếu collector bị chiếm. **Independent anchor receipt** giúp đặt **giới hạn thời gian tồn tại** của một commitment theo trust policy, nhưng không chứng minh tuyệt đối chính xác từng `occurredAt`.

### 12.2. Dùng sequence để bổ sung timestamp

Hai events có cùng millisecond timestamp hoặc đến lệch thứ tự. Per-source monotonic sequences/DB commit sequence giúp xác minh missing/duplicate/out-of-order events trong phạm vi stream.

Không suy ra global causality từ thời gian vật lý khi có nhiều regions/services. Dùng **requestId, commandId, parentEventId, transaction ID, causal links** khi cần tái dựng quan hệ.

### 12.3. NTP và clock drift

Thời gian hệ thống cần được đồng bộ/monitor. Nếu đồng hồ nhảy lùi, audit verifier cần phân biệt **clock anomaly** với event rewrite. Một policy “bỏ event nếu timestamp không tăng” có thể làm mất bằng chứng hợp lệ khi xảy ra skew; thay vì vậy nên lưu `receivedAt` và ghi anomaly riêng.

### 12.4. Không tự tạo timestamp đáng tin bằng cách ký nó

Chữ ký trên chuỗi thời gian do producer cung cấp chỉ chứng minh **signer đã ký thời gian đó**, không chứng minh đồng hồ producer đúng. Nếu cần timestamp có thể chứng minh bên ngoài, dùng receipt/timestamping trust boundary phù hợp.

## 13. Tính đầy đủ: chống mất sự kiện trước khi seal

Đây thường là phần khó nhất. **Một log không bị sửa vẫn có thể không chứa hành động đã xảy ra**.

### 13.1. Các trường hợp làm thiếu log

1. Code path không gọi `audit.emit()`.
2. Producer queue đầy và âm thầm drop sự kiện.
3. Worker crash giữa DB commit và audit send.
4. Broker trả ACK nhưng event thực tế chưa bền vững theo semantics.
5. Collector filter loại riêng `role.assign`.
6. Admin tắt audit agent hoặc đổi routing.
7. Attacker thao tác trực tiếp DB bằng quyền vượt service.
8. Rebuild log từ snapshot cũ không gồm đoạn mới.
9. Collector nhận event nhưng chưa seal/checkpoint và mất dữ liệu sau outage.
10. Event bị đánh duplicate sai vì `eventId` do caller điều khiển.

### 13.2. Bắt buộc audit ở điểm thực thi quyền

Với các actions nhạy cảm như cấp quyền, xuất bulk dữ liệu, xóa chứng cứ hoặc đổi IAM, log không nên chỉ phát từ UI/Gateway. **Use-case/command handler hoặc điểm transaction có thẩm quyền** phải tạo event về hành động thực; các tầng ngoài bổ sung request/denial logs.

### 13.3. Transactional outbox cho business + audit intent

Khi data change và audit event cần gắn chặt trong **cùng database transaction**, có thể:

```text
BEGIN TRANSACTION
  -> Verify principal/permission/tenant/approval
  -> Apply business update
  -> INSERT audit_outbox event with committed actor/action/outcome
  -> COMMIT
END

Background dispatcher:
  -> Read durable outbox
  -> Send to independent audit collector (at-least-once)
  -> Mark delivered on verified durable receipt
  -> Retry with same eventId on timeout
```

Điểm mạnh: tránh trường hợp business change commit mà audit intent **không được lưu trong cùng transaction**. Nhưng audit outbox cùng DB vẫn có thể bị admin DB sửa trước khi gửi; cần **publisher latency bounds, collector receipts, replica/checkpoint và control-plane audit**.

### 13.4. Không nhầm “outbox committed” với “immutable audit committed”

Nếu yêu cầu pháp lý/kiến trúc là **không thực hiện operation nếu chưa có audit evidence trong independent store**, transactional outbox riêng có thể chưa đáp ứng vì event vẫn đang chờ dispatch. Cần chính sách rõ:

- **Strict synchronous audit acknowledgement** trước khi effect?
- **Atomic business+outbox** với bounded propagation window?
- **Temporary blocking** of high-risk commands khi collector unavailable?
- **Control-plane parallel audit** cho những thao tác không thể thực hiện trong transaction chung?

Đừng khẳng định “outbox đảm bảo log không thể bị sửa”; nó đảm bảo **atomic intent** trong DB boundary và hỗ trợ delivery khi được thiết kế đúng.

### 13.5. Sequence gaps và heartbeats

Để phát hiện missing ranges:

```text
producer: identity-service-prod/epoch-4
received sequence: 201, 202, 204
expected:            203  -> GAP ALERT
```

Nhưng nếu source có quyền tự tăng sequence tùy ý hoặc ngừng phát toàn bộ events, gap detection có thể không đủ. Bổ sung **expected producer inventory, heartbeats, independent event volumes, high-water marks và đối chiếu DB/CI/control-plane events**.

### 13.6. Bảo vệ against replay và duplicate

At-least-once delivery có thể đưa cùng event đến nhiều lần. Collector cần xác minh producer/stream/epoch/sequence/event digest và xử lý duplicate idempotently. Một event ID trùng nhưng **digest khác** là conflict đáng điều tra, không được silently overwrite.

Nếu một attacker có thể tự chọn event ID/sequence và gửi trước một event thật, có thể gây **suppression/poisoning** nếu collector tin input. Provenance và namespace theo verified producer là bắt buộc.

## 14. Producer, collector và audit storage: ranh giới an toàn

### 14.1. Vì sao cần collector riêng?

Collector riêng có thể thực thi:

- Xác thực workload producer bằng mTLS/token đúng audience.
- Validation event schema/size, source và stream identity.
- Chống duplicate/replay và kiểm sequence.
- Gắn `receivedAt`, `collectorSequence` và receipt.
- Đóng batch/hash/checkpoint và gửi sang WORM/anchor.
- Tách quyền read/write/audit administration khỏi business workloads.

Tuy nhiên, collector chỉ **tăng mức bảo vệ** nếu IAM, secret keys, deployment controls và event sources thực sự tách. Collector cùng process/một root account với service bị audit dễ bị bypass.

### 14.2. Luồng xử lý mẫu

```mermaid
sequenceDiagram
    participant A as Business API
    participant DB as Business DB / Outbox
    participant P as Audit Publisher
    participant C as Audit Collector
    participant S as Protected Storage
    participant K as Independent Anchor

    A->>DB: Commit change + durable audit intent
    DB-->>A: Transaction committed
    P->>DB: Read pending audit event
    P->>C: Authenticated event + stable eventId
    C->>C: Validate source/schema/sequence
    C->>S: Append event/batch
    S-->>C: Durable receipt (per storage semantics)
    C-->>P: Accepted/durable event receipt
    C->>K: Signed checkpoint (periodic)
    K-->>C: Independent checkpoint receipt
    P->>DB: Mark delivered
```

Lược đồ này có **eventual audit sealing**: sự kiện có thể commit trong business DB trước khi được anchored. Phải định nghĩa **maximum acceptable gap**, alert khi publication chậm và hành vi nếu quá hạn hoặc collector down.

### 14.3. Ingestion có giới hạn nhưng không âm thầm drop

Audit pipeline có thể bị abuse bằng volume lớn. Cần:

- Validate max event size và schema.
- Có quota/rate cho các event không bắt buộc.
- Có reserved capacity/priority cho events nhạy cảm.
- Có bounded buffering với durable overflow handling.
- Không ghi raw PII/token để giảm kích thước và rủi ro.
- Alert và fail policy rõ nếu mandatory events không thể lưu.

Không để một actor spam debug/security-deny events khiến **role assignment events** bị drop âm thầm.

### 14.4. Khoảng cách giữa receipt và durable commitment

Một collector trả HTTP `202 Accepted` có thể mới đặt event vào RAM buffer. Nếu producer coi đó là “đã audit bền vững”, crash có thể làm mất sự kiện. Protocol phải nói rõ receipt ở cấp:

1. **Received**: đã nhận bytes.
2. **Validated**: đã kiểm schema/source.
3. **Persisted**: đã ghi bền vững theo storage contract.
4. **Sealed/anchored**: đã tạo integrity commitment có độc lập.

Không quảng cáo trạng thái cao hơn khi chỉ có bảo đảm ở mức thấp hơn.

## 15. PostgreSQL: role chỉ ghi nối thêm không thay bảo vệ admin

Với một bảng audit trong PostgreSQL, có thể giới hạn quyền ứng dụng để nó **chỉ INSERT**, không UPDATE/DELETE. Tuy vậy, một database owner/superuser có thể có quyền vượt giới hạn thông thường. Ví dụ dưới là **lớp bảo vệ tại DB**, không phải giải pháp chống mọi database administrator.

### 15.1. Schema minh họa

```sql
CREATE SCHEMA audit AUTHORIZATION audit_schema_owner;

CREATE TABLE audit.events (
    audit_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id          text NOT NULL,
    producer_id       text NOT NULL,
    producer_seq      bigint NOT NULL CHECK (producer_seq >= 0),
    schema_version    integer NOT NULL,
    occurred_at       timestamptz NOT NULL,
    received_at       timestamptz NOT NULL DEFAULT clock_timestamp(),
    tenant_id         text,
    action            text NOT NULL,
    actor_id          text,
    executor_id       text NOT NULL,
    resource_type     text,
    resource_id       text,
    decision          text,
    outcome           text,
    event_body        jsonb NOT NULL,
    UNIQUE (producer_id, event_id),
    UNIQUE (producer_id, producer_seq)
);

-- Vai trò writer thực tế không được là owner/superuser,
-- không có quyền tạo function/trigger/DDL trong audit schema.
REVOKE ALL ON SCHEMA audit FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA audit FROM PUBLIC;

GRANT USAGE ON SCHEMA audit TO audit_ingest_writer;
GRANT INSERT ON audit.events TO audit_ingest_writer;
GRANT USAGE, SELECT ON SEQUENCE audit.events_audit_id_seq
    TO audit_ingest_writer;

GRANT USAGE ON SCHEMA audit TO audit_verifier_reader;
GRANT SELECT ON audit.events TO audit_verifier_reader;
```

**Những lưu ý khi triển khai:**

- SQL giả định schema roles (`audit_schema_owner`, `audit_ingest_writer`, `audit_verifier_reader`) đã được tạo bởi quy trình IAM/DBA được duyệt. Đây là **ví dụ tối thiểu**, không phải migration tự chạy.
- IDENTITY sequence thực tế có thể khác theo tên schema/table/DDL; kiểm đúng sequence và quyền cần thiết trên version PostgreSQL sử dụng.
- Một writer chỉ INSERT vẫn có thể **chèn sự kiện sai/giả** nếu collector không xác thực nguồn/schema. Nó cũng có thể spam rất nhiều sự kiện, gây DoS.
- Các roles khác có quyền mặc định, role inheritance, object ownership, superuser hoặc SECURITY DEFINER functions có thể bypass. Cần review **effective privileges**, không chỉ nhìn hai lệnh GRANT.
- `UNIQUE (producer_id, producer_seq)` chỉ chặn duplicate key trong **một primary DB semantics phù hợp**; không tự chứng minh sequence đầy đủ hoặc ordered emission.
- JSONB thay đổi biểu diễn bytes so với raw JSON; nếu hash/sign event, phải định nghĩa **canonical representation** sau khi parse, không ký raw request rồi giả định JSONB serialization giữ nguyên bytes.
- Audit event body có thể chứa PII; cần schema allowlist/retention phù hợp.

### 15.2. Append-only trigger — lớp bổ sung, không tuyệt đối

Có thể thêm trigger chống UPDATE/DELETE từ các roles thông thường:

```sql
CREATE FUNCTION audit.reject_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  RAISE EXCEPTION 'audit event history is append only';
END;
$$;

CREATE TRIGGER audit_no_update_or_delete
BEFORE UPDATE OR DELETE ON audit.events
FOR EACH ROW EXECUTE FUNCTION audit.reject_mutation();
```

Một owner/superuser với quyền quản trị DB có thể vô hiệu hóa trigger, đổi function/DDL hoặc sửa storage bằng những con đường khác. **Trigger hữu ích chống lỗi ứng dụng và quyền thấp, không thay WORM + anchor độc lập + SoD.**

### 15.3. Không cho application runtime sở hữu bảng

Một thiết kế sai thường dùng `application_prod` làm table owner vì thuận tiện migration. Table owner có quyền DDL rộng hơn role insert-only; khi RCE, attacker có thể tìm đường sửa schema hoặc trigger. Nên tách **migration role**, **ingestion role**, **read/verifier role** và **DB admin**, có audit riêng khi chạy migration.

### 15.4. Row-Level Security và tenant isolation

Nếu audit phục vụ nhiều tenant, RLS hoặc API access policy có thể giới hạn quyền đọc records theo tenant/role. Nhưng RLS không tự cung cấp integrity/immutability và superuser/owner có thể có quyền bypass tùy cấu hình.

Một tenant admin thường **không nên** có quyền xem toàn bộ security audit của platform, kể cả khi họ được xem hoạt động của tenant mình. Mọi truy vấn audit cũng phải kiểm quyền và ghi audit access.

## 16. Ví dụ TypeScript: phát audit event sau quyết định nghiệp vụ

### 16.1. Tạo event từ context đã xác minh

```ts
type VerifiedActor = Readonly<{
  actorId: string;
  tenantId: string;
  sessionId: string;
}>;

type RoleAssignmentAudit = Readonly<{
  eventId: string;
  schemaVersion: 1;
  actorId: string;
  executorId: "identity-service-prod";
  tenantId: string;
  action: "tenant.role.assign";
  targetMembershipId: string;
  targetRoleId: string;
  decision: "ALLOW" | "DENY";
  outcome: "COMMITTED" | "REJECTED";
  requestId: string;
  policyVersion: string;
}>;

async function assignRoleWithAudit(
  principal: VerifiedActor,
  targetUserId: string,
  targetRoleId: string,
  requestId: string
): Promise<void> {
  // Scope và quyền không bao giờ lấy từ req.body.role/tenant tự khai.
  const membership = await memberships.findInTenant(
    principal.tenantId,
    targetUserId
  );
  if (!membership) throw new NotFoundError();

  const decision = await policy.evaluate({
    principal,
    action: "tenant.role.assign",
    resource: membership,
    context: { targetRoleId }
  });

  if (decision.effect !== "ALLOW") {
    // Deny log có thể được gửi qua một kênh bảo vệ riêng;
    // không được tạo side effect gán role.
    await securityAudit.recordDenyBounded({
      principal,
      action: "tenant.role.assign",
      membershipId: membership.id,
      requestId,
      reasonCode: decision.reasonCode
    });
    throw new ForbiddenError();
  }

  await database.transaction(async (tx) => {
    // Check lại invariants/role assignment policy trong boundary
    // nhất quán theo threat model, tránh TOCTOU.
    await membershipCommands.assignRoleWithConditions(tx, {
      principal,
      membership,
      targetRoleId
    });

    const event: RoleAssignmentAudit = {
      eventId: randomEventId(),
      schemaVersion: 1,
      actorId: principal.actorId,
      executorId: "identity-service-prod",
      tenantId: principal.tenantId,
      action: "tenant.role.assign",
      targetMembershipId: membership.id,
      targetRoleId,
      decision: "ALLOW",
      outcome: "COMMITTED",
      requestId,
      policyVersion: decision.policyVersion
    };

    // Lưu intent cùng transaction với business change.
    await auditOutbox.insert(tx, event);
  });
}
```

Đây là **pseudocode kiến trúc**, không phải chương trình chạy độc lập. Các service `database`, `securityAudit`, `auditOutbox`, `policy` và functions phải triển khai thật, bảo vệ quyền và xử lý exceptions. Đặc biệt `decision.effect=ALLOW` trước transaction cần **ràng buộc hợp lệ khi commit** nếu membership/role policy thay đổi giữa check và use.

### 16.2. Một transaction có thể rollback cả sự kiện

Nếu lệnh gán quyền thất bại, audit outbox `COMMITTED` trong transaction sẽ rollback. Điều đó **không đồng nghĩa phải bỏ mọi bằng chứng về attempt thất bại**. Có thể ghi `REQUEST_DENIED` hoặc `TRANSACTION_FAILED` trên kênh audit khác theo chính sách, không giả rằng event `COMMITTED` tồn tại.

### 16.3. Không tin event từ client

Phản ví dụ:

```ts
// KHÔNG AN TOÀN: client được lựa chọn nội dung bằng chứng.
await auditCollector.append(req.body.auditEvent);
```

Kẻ tấn công có thể gửi `{"actor":"admin","action":"role.assign","outcome":"approved"}` và tạo false evidence. Audit event cần được tạo từ **verified principal + server-side decision/result** và collector xác minh producer identity.

### 16.4. Audit emitter không được có quyền xóa lịch sử

`securityAudit.record()` nên dùng identity/token chỉ cho append theo approved schema. Nếu API có sẵn API key cho cả “append” lẫn “delete entire audit stream”, một RCE có thể sửa dấu vết.

## 17. Tạo hash chain và checkpoint đúng ranh giới mật mã

### 17.1. Pseudocode TypeScript của canonical hash

```ts
import { createHash } from "node:crypto";

type AuditEnvelope = Readonly<{
  streamId: string;
  epoch: number;
  sequence: number;
  previousHashHex: string;
  event: unknown;
}>;

function sha256Hex(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex");
}

function hashAuditEvent(envelope: AuditEnvelope): string {
  // Định nghĩa encodeCanonicalAuditV1: deterministic bytes,
  // no ambiguous fields, bounded schema and encoding.
  const canonical = encodeCanonicalAuditV1(envelope.event);
  const previous = Buffer.from(envelope.previousHashHex, "hex");

  if (!/^[a-f0-9]{64}$/i.test(envelope.previousHashHex)) {
    throw new Error("Invalid previous hash format");
  }
  if (!Number.isSafeInteger(envelope.sequence) ||
      envelope.sequence < 0) {
    throw new Error("Invalid sequence");
  }

  const header = encodeLengthPrefixedAuditHeaderV1({
    domain: "audit-chain-v1",
    streamId: envelope.streamId,
    epoch: envelope.epoch,
    sequence: envelope.sequence
  });

  return sha256Hex(Buffer.concat([header, previous, canonical]));
}
```

**Không dùng trực tiếp như code production.** Hai hàm `encodeCanonicalAuditV1` và `encodeLengthPrefixedAuditHeaderV1` là interfaces **chưa có hiện thực**; không được tự nối JSON stringify tùy tiện rồi tin hash chain an toàn. Cần kiểm `epoch`, stream identity, exact bytes, schema version, digest validation và replay/duplicate rules.

### 17.2. Checkpoint ký và seal

```text
checkpointBody = canonicalEncode({
  streamId,
  epoch,
  previousCheckpointId,
  fromSequence,
  toSequence,
  eventCount,
  lastChainHash,
  merkleRoot,
  algorithmId,
  signerKeyId
})

signature = authorizedSigner.sign(
  domain="audit-checkpoint-v1",
  checkpointBody
)

publish(checkpointBody, signature) to independent WORM/anchor
```

Signer phải được **phân quyền ký đúng namespace/policy**, và nơi publish không được tự lấy một signature giả làm có hiệu lực. Verifier cần lấy **trusted public key history**, xác minh signature, hash, sequence, retention receipt và status của anchor.

### 17.3. Không gọi hash chain là chữ ký

Một chuỗi SHA-256 không có secret key/public-key verification **không chứng minh ai tạo dữ liệu**. Nó giúp phát hiện thay đổi khi có commitment độc lập. Một chữ ký hợp lệ có thể được tạo bởi signer đã bị chiếm, vì vậy cần key custody, issuer policy, independent attestations và monitor.

### 17.4. Batching và ranh giới thời gian

Đóng checkpoint mỗi N records hoặc mỗi T phút cần chính sách xử lý:

- Batch có dưới N records thì có seal sau timeout không?
- Không có events thì tạo **heartbeat checkpoint** hay alert?
- Khi collector crash, events đã persist nhưng chưa anchor ở trạng thái nào?
- Nếu một batch gặp signature failure, có retry mà không dùng key/sequence khác tùy tiện?
- Nếu epoch reset hoặc chuyển region, checkpoint cuối epoch cũ được anchor như thế nào?

Không cho hệ thống “quên” khoảng sự kiện trước checkpoint mới để tránh fail alarm.

## 18. WORM storage, retention và bảo toàn chứng cứ

### 18.1. Một thiết kế lưu trữ minh họa

```text
Business account:
  application / production database / audit outbox
              |
              v
Security logging account:
  collector -> append-only event batches -> WORM retained objects
              |
              v
Independent evidence account:
  signer receipts, anchored roots, verifier reports

Different IAM administrators / KMS grants / policy approval where feasible
```

**Tách tài khoản cloud không tự tách người kiểm soát** nếu cùng một identity hoặc emergency role có quyền quản trị tất cả. Cần kiểm effective IAM, policy-change audit và offboarding.

### 18.2. Retention mode và bypass

Nếu cloud object storage có chế độ governance/compliance retention, hãy đánh giá **đúng semantics của chế độ được chọn**. Ví dụ, một chế độ có thể cho principal đặc biệt bypass, một chế độ khác có thể có ràng buộc mạnh hơn trong thời hạn; product-specific exceptions vẫn cần xem kỹ.

Không gắn `immutable=true` trong một object metadata do app tự khai rồi gọi đó là WORM. Phải kiểm **hành vi thực tế của API delete/overwrite**, quyền của lifecycle processes và administrators.

### 18.3. Legal hold không có nghĩa lưu mãi mọi thứ

Một sự cố/điều tra có thể cần giữ records lâu hơn thời gian thường lệ. **Legal hold** (nếu nền tảng hỗ trợ) cần có quy trình cấp/nhả quyền, lý do, case ID và audit độc lập. Không để người đang bị điều tra tự bỏ hold.

Ngược lại, không mặc định giữ mọi metadata vô thời hạn. Retention phải căn cứ **yêu cầu pháp lý, hợp đồng, nội bộ và quyền riêng tư** thực tế; yêu cầu nào áp dụng cần được đội có thẩm quyền xác định, tránh tự suy luật.

### 18.4. Encryption at rest khác log immutability

Một bucket mã hóa bằng KMS nhưng writer có quyền `DeleteObject` vẫn bị xóa dữ liệu. Encryption bảo vệ confidentiality khi lưu, không chứng minh record không thể bị sửa/xóa. Cần IAM, retention/WORM, cryptographic checkpoints và independent verification.

### 18.5. Replication và backup

Replication nên tới **nơi có blast radius độc lập**, được thử khôi phục và kiểm record completeness. Nếu sync replication tự động phản chiếu một deletion trái phép từ primary, nó có thể xóa cùng dữ liệu ở replica nếu policy cho phép.

Có thể kết hợp WORM retention ở destination, offsite archived checkpoints và backups có integrity verification. Backup không thay bằng chứng kiểm thay đổi giữa các lần snapshot.

## 19. Separation of duties và bảo vệ control plane

### 19.1. Bốn quyền không nên dồn vào một người

| Role | Cần làm | Không nên tự có |
| --- | --- | --- |
| **Business admin** | Quản lý user/data theo tenant | Xóa mọi audit evidence |
| **Audit producer** | Phát event theo schema | Sửa/xóa events đã seal |
| **Audit operator** | Vận hành collector và capacity | Xóa retention history hoặc đổi signer key tùy ý |
| **Security verifier** | Đọc, kiểm integrity, phát cảnh báo | Sửa cả log lẫn anchor |
| **KMS/key administrator** | Quản lý key lifecycle theo approval | Tự thay logs/anchor để che dấu |
| **Retention/policy administrator** | Đề xuất thay đổi retention | Tự phê duyệt giảm retention, xóa legal hold |
| **Incident responder** | Thu thập/bảo toàn chứng cứ | Mặc nhiên quyền xóa record hoặc bí mật mọi tenant |

**SoD không chỉ trên sơ đồ tổ chức**: phải được thể hiện thành IAM grants, workflow phê duyệt, MFA/JIT, review sessions, production break-glass và audit thực tế.

### 19.2. Không để một admin tắt hệ thống giám sát chính mình

Thao tác như thay audit sink, giảm retention, đổi IAM role cho collector, vô hiệu hóa verifier hoặc xóa signing key phải được **ghi bởi một kênh độc lập với hệ thống đang bị thay đổi**, ví dụ control-plane logs do security account quản lý.

Nếu audit control plane và audit data plane đều thuộc cùng compromised identity, một admin có thể che giấu thay đổi bằng cách tắt logging trước khi sửa chính sách.

### 19.3. Break-glass vẫn phải audit được

Emergency access có thể cần trong outage, nhưng phải:

- Có approval hoặc quy trình emergency có lý do/case.
- Scope, TTL, session identity và cảnh báo.
- Ghi truy cập tới management API bằng **nguồn giám sát độc lập**.
- Thu hồi và review hậu kiểm.
- Không có đường “tắt audit vĩnh viễn để sửa cho nhanh”.

Nếu cơ chế bảo vệ WORM có khả năng bypass dưới vai trò đặc biệt, cấp vai trò này phải được **giám sát nghiêm ngặt** và test thực tế, không chỉ dựa trên tên role.

### 19.4. Kiểm tra quyền hiệu lực

Đừng chỉ nhìn bảng permission “application role có INSERT”. Quyền có thể mở qua:

- Membership/role inheritance.
- Service account impersonation.
- IAM wildcard và resource policy.
- CI/CD deployment quyền sửa collector code.
- DB table ownership, migrations, SECURITY DEFINER.
- KMS grants, key policy administrator.
- Bucket lifecycle/delete/version administration.
- Log routing/agents và cross-account replication.

Thiết kế accountability cần kiểm **ai có thể thay đổi cơ chế ghi hoặc chứng minh log**, không chỉ ai đọc bảng.

## 20. Bảo mật khi đọc audit log

### 20.1. Audit không có nghĩa công khai

Audit events có thể lộ IP, email, hành vi nhân viên, tên tài liệu, tenant membership, security decisions hoặc metadata về sự cố. Vì vậy audit store cần:

- Encryption in transit/at rest phù hợp.
- Reader authorization theo nhu cầu (security, compliance, tenant audit viewer).
- Field-level projection/redaction khi chia sẻ.
- Audit chính những lần **search/export audit logs**.
- Rate/cost limits cho truy vấn lớn.
- Retention và access-review định kỳ.

### 20.2. Tenant audit viewer khác platform security analyst

Một tenant admin có thể xem lịch sử những thay đổi role trong tenant mình, nhưng không tự được xem:

- Những sự kiện IAM global hoặc tình báo security nhạy cảm của platform.
- Cross-tenant actor identities/objects không thuộc quyền.
- Internal security detection rules hoặc signing keys.
- Raw tokens/session IDs do event producer ghi nhầm.

**Resource-level authorization** vẫn áp dụng cho audit API; integrity không cấp quyền đọc.

### 20.3. Trả kết quả có cân nhắc

Một API `GET /audit/events?from=&to=` không nên trả vô hạn records trong một response. Cần pagination, query complexity/time limits, rate/quota và output data minimization, đồng thời bảo đảm search filters không cho bypass tenant scope.

### 20.4. Access to protected evidence

Phép xuất audit phục vụ điều tra có thể yêu cầu role riêng, MFA/approval, purpose/case ID, expiry của download link và provenance về **đúng tập records đã xuất**. Audit về việc xuất evidence cần tồn tại **ngoài hoặc nối vào log có integrity** để người truy cập không xóa dấu vết.

## 21. Privacy, redaction và quyền xóa dữ liệu

Một yêu cầu “log không thể bị sửa” có thể xung đột với chính sách **data minimization, retention và quyền liên quan dữ liệu cá nhân** nếu thiết kế không được cân nhắc ngay từ đầu.

### 21.1. Đừng giải quyết bằng cách log quá nhiều

Tối ưu ngay từ nguồn:

1. Log **event type, identity references, decision/outcome** thay vì raw payload.
2. Hạn chế PII fields, chỉ giữ những thuộc tính cần truy vết.
3. Tách audit event metadata khỏi dữ liệu nhạy cảm mà security readers không cần.
4. Dùng tokenization/pseudonymization khi phù hợp; quản trị re-identification map riêng.
5. Xác định retention theo data category và legal/compliance policy được phê duyệt.

### 21.2. Redaction sau seal cần giao thức riêng

Nếu một record bất biến chứa secret hoặc PII không được lưu, không được **âm thầm sửa record đã ký** rồi tiếp tục tuyên bố hash chain không thay đổi. Những lựa chọn tùy yêu cầu:

- Giữ raw record dưới legal hold và phát **redacted projection** cho người đọc hạn chế, không sửa bản sealed.
- Ghi **correction/annotation event** liên kết event gốc, bảo toàn lịch sử.
- Dùng **envelope encryption** với data keys riêng; khi được phê duyệt, crypto-shredding key có thể khiến nội dung không đọc được mà giữ metadata/commitment (cần hiểu giới hạn backups/copies).
- Với dữ liệu phải xóa theo yêu cầu có thẩm quyền, thiết kế **retention/erasure workflow** ngay từ đầu và ghi rõ hiệu quả thực tế của khóa/backup/replica.

Không tuyên bố crypto-shredding luôn đồng nghĩa xóa dữ liệu nếu còn plaintext copies, keys archived hoặc nội dung bị đưa sang nơi khác.

### 21.3. Correcting false audit events

Audit event có thể sai do bug, clock drift hoặc identity mapping lỗi. Không nên overwrite history để “sửa cho đẹp”. Có thể ghi event:

```json
{
  "action": "audit.event.annotation",
  "originalEventId": "evt-7a18",
  "annotationType": "CORRECTION",
  "reasonCode": "INCORRECT_EXECUTOR_MAPPING",
  "approvedBy": "security-review-case-991",
  "occurredAt": "2026-12-03T05:00:00Z"
}
```

Annotation cần approval/trust policy và trở thành **bằng chứng mới**, không thay đổi bytes của original sealed record.

### 21.4. Không có câu trả lời pháp lý mặc định cho mọi nơi

Yêu cầu retention, legal hold, quyền truy cập/xóa/sửa dữ liệu và lưu trữ xuyên biên giới thay đổi theo ngành, quốc gia và hợp đồng. Bài học cung cấp **nguyên tắc thiết kế**, không thay tư vấn pháp lý hoặc chính sách tổ chức. Kiến trúc phải đưa các ràng buộc thực tế thành retention classes và workflow có chủ sở hữu.

## 22. Fail securely: khi audit collector hoặc storage gặp lỗi

### 22.1. Audit là dependency bảo mật, nhưng không phải mọi event giống nhau

Một số action đặc biệt quan trọng, ví dụ `platform.iam.change`, `key.destroy`, `audit.retention.change` hoặc `tenant.role.assign`, có thể cần **durable audit acknowledgement** như điều kiện cho phép commit. Một số action khác như đọc public catalog có thể ghi ở chế độ bất đồng bộ và chịu một khoảng trễ nhất định.

Cần **phân loại bắt buộc/không bắt buộc**, thời gian tối đa chưa seal và hậu quả khi log pipeline unavailable. Không nên tùy tiện chọn “fail-open toàn bộ” để bảo vệ latency.

### 22.2. Failure matrix

| Sự cố | Hành vi phù hợp theo mức rủi ro | Anti-pattern |
| --- | --- | --- |
| Collector timeout trước durable ACK | Với action bắt buộc: từ chối/giữ pending theo contract; outbox có recovery | Coi HTTP request đã audit vì đã gửi socket |
| Audit database đầy | Bảo vệ reserved audit capacity, cảnh báo và shed workload tùy chọn | Drop log im lặng |
| WORM store unavailable | Chờ/retry bounded, đánh dấu unsealed, fail policy cho action nhạy cảm | Báo SEALED khi mới ghi RAM |
| Signing key unavailable | Không xác nhận checkpoint đã ký; backlog + alert | Dùng hash không khóa rồi gắn nhãn signed |
| Signature/hash mismatch | Không tin log bị ảnh hưởng, preserve evidence và điều tra | Tính lại chain để “sửa” mismatch |
| Anchor missing | Alert high-water mark/checkpoint delay | Coi chuỗi internal self-consistent là đủ |
| Producer sequence gap | Điều tra source/outbox/replication, không tự lấp giả | Tự tạo event trống cho đủ số |
| Clock drift | Ghi time anomaly, giữ sequence/receipt | Xóa event có timestamp lùi |
| DB transaction rollback | Không phát `COMMITTED`; có thể giữ attempt/denial riêng | Ghi thành công dù business update lỗi |
| Outbox publisher crash | Durable retry cùng event identity | Tạo event ID mới và ghi trùng vô hạn |
| Collector overloaded | Bounded queues, priority mandatory events, alarm | Disable authentication/schema checks để tăng throughput |
| Retention policy bị sửa | Independent alert, approval, freeze evidence nếu cần | Chỉ ghi warning trong chính store bị sửa |
| Quản trị cloud/KMS bị chiếm | Điều tra separate control-plane logs, revoke, snapshot evidence | Tin mọi chữ ký mới cùng key bị nghi lộ |

### 22.3. Sự khác biệt giữa “từ chối”, “giữ pending” và “commit rồi ghi sau”

Giả sử một transaction business cần audit:

- **Strict denial:** nếu không thể đảm bảo sự kiện audit theo yêu cầu trước action, trả lỗi và **không** thực hiện side effect.
- **Durable intent:** commit business update và audit outbox atomically, sau đó chuyển sang independent store trong thời hạn đã đặt; nếu publisher chậm phải có cảnh báo/hạn chế hành động tiếp theo khi vượt ngưỡng.
- **Pending external operation:** lưu yêu cầu trước, nhưng không gọi provider/xóa key cho tới khi đủ audit evidence theo policy.

Chọn phương án dựa trên **atomic boundaries thực tế**. Với side effects nằm ngoài database, không giả định có một transaction chung giữa DB, audit store và provider.

### 22.4. Dừng audit không được biến thành đường bypass

Không viết:

```ts
// PHẢN VÍ DỤ: lỗi audit lại cho phép hành động quản trị không dấu vết.
try {
  await auditCollector.record(roleAssignment);
} catch {
  logger.warn("audit unavailable; continue");
}
await identityService.assignPrivilegedRole(target);
```

Nếu policy yêu cầu **durable audit** trước cấp quyền nhạy cảm, phải kiểm receipt thật và chỉ thực thi trong giới hạn bảo đảm được chấp nhận. Một fallback riêng có thể được phép nếu là **durable bounded security-owned channel**, không phải ghi ra một file local có thể bị service xóa.

### 22.5. Nếu audit chính fail, vẫn cần ghi sự cố bằng kênh khác

Control plane, error monitoring và security-owned heartbeat stream có thể ghi các sự kiện collector down, replication failed, missing anchor. Nhưng chúng cũng có failure modes và quyền riêng; cần test rằng một lỗi chung không làm **mọi đường audit cùng biến mất**.

## 23. Audit hệ thống phân tán và event bất đồng bộ

### 23.1. Request, command, transaction và provider event khác nhau

Một chức năng xuất toàn bộ tài liệu có thể đi qua:

```text
User -> API: export requested
API -> AuthZ: allowed
API -> Job DB: accepted
Queue -> Worker: started
Worker -> Data API: read 1000 documents
Worker -> Object Store: upload encrypted report
Worker -> Job DB: completed
User -> Download API: download
```

Audit nên ghi những **transition thật sự liên quan accountability**. Một event `REPORT_REQUESTED` không thay `REPORT_COMPLETED`; một log `ALLOW` không chứng minh file đã được đọc/tải.

### 23.2. Thứ tự cục bộ, không phải thứ tự tuyệt đối

Nếu Worker X và API Y ở hai regions, timestamp của X có thể muộn hơn dù tác vụ bắt đầu trước. Dùng **causal references**:

```json
{
  "eventId": "evt-job-completed-91",
  "source": "export-worker-prod",
  "sourceSequence": 311,
  "parentEventId": "evt-job-accepted-90",
  "commandId": "cmd-export-71",
  "jobId": "job-71",
  "action": "report.export.completed",
  "outcome": "SUCCEEDED"
}
```

Các references phải được xác minh theo namespace và không tạo proof giả. Causal edges bổ sung ý nghĩa mà một timestamp đơn thuần không có.

### 23.3. At-least-once delivery và duplicate events

Outbox dispatcher có thể publish hai lần. Collector/inbox cần xử lý **idempotent** theo `verifiedProducer + stream + eventId` hoặc composite key theo protocol, và phát hiện **same ID/different digest**.

Không “dedup” mọi event có cùng `action/resource` vì hai thay đổi hợp lệ có thể xảy ra liên tiếp; mất một event sẽ làm giảm completeness.

### 23.4. Không tin webhook hoặc queue message tự khai actor

Một queue message:

```json
{
  "source": "identity-service-prod",
  "actorId": "platform-admin",
  "action": "iam.policy.changed",
  "outcome": "SUCCESS"
}
```

Chỉ là payload. Broker mTLS/ACL, producer signature/trust policy, event schema, business authority và correlating state cần được kiểm. “Đến từ topic internal” không tự là bằng chứng hợp lệ.

### 23.5. Rebuild projection không được làm giả audit mới

Event replay để rebuild search/read model không nên tự phát `role.assign COMMITTED` mới như thể hành động được làm hôm nay, cũng không được tái tạo các side effects. Nếu rebuild tạo derived audit index, phân biệt **original event ID/occurredAt/anchor** với **indexing timestamp**, tránh lẫn record cũ và hành động mới.

### 23.6. One stream per producer/partition và scale-out

Với nhiều producer replicas, thường dùng key `producer logical identity + partition + epoch` và sequence có thẩm quyền. Nếu mỗi replica tự tạo `sourceSequence=1,2,...` nhưng tất cả công bố cùng `source`, verifier có thể gặp trùng/nhầm.

Một số giải pháp:

- Collector cấp canonical ingest sequence per stream.
- Producer append tại một transactional log/partition có ordering.
- Per-instance epochs với checkpoint/transition events được verify.
- Batch Merkle roots có leaf IDs rõ và một global catalog của streams.

Quyết định **đảm bảo thứ tự trong phạm vi nào** cần được ghi vào ADR và kiểm thử failover.

## 24. Bằng chứng độc lập: đối chiếu audit với dữ liệu khác

Một hash chain tự nhất quán chỉ kiểm integrity của records đã seal. Để phát hiện hành vi không được log, có thể đối chiếu:

### 24.1. Cross-source reconciliation

| Nguồn A | Nguồn B | Điều có thể phát hiện |
| --- | --- | --- |
| Role membership change table/CDC | Audit `tenant.role.assign` | Thay role không có event tương ứng |
| KMS key usage/control-plane log | Application signature event | Key operation ngoài luồng ứng dụng |
| Object download/access log | Export/download audit | Dữ liệu bị tải không có request audit |
| Cloud IAM history | Security audit policy changes | IAM được nới nhưng local logs trống |
| Payment provider transaction | Billing audit/outbox | Charge/refund đã xảy ra nhưng app không ghi outcome |
| Deploy manifest/provenance | Security-config-change event | Thay đổi phiên bản/policy không được audit |
| DB WAL/change stream | Audit event stream | Update/Delete bypass service layer |
| Job state/outbox | Collector high-water mark | Outbox commit nhưng audit chưa nhận |

Mỗi nguồn có **độ trễ, trust và lỗi riêng**. Reconciliation không tự chứng minh nguồn B đầy đủ nếu cả hai cùng một key/control plane, nhưng cải thiện khả năng phát hiện so với một bảng log độc lập.

### 24.2. Kiểm mẫu hay kiểm đầy đủ?

Với events ảnh hưởng quyền/quản trị, có thể yêu cầu đối chiếu **toàn bộ** changes theo khoảng thời gian. Với events số lượng lớn, có thể dùng aggregate counts, sampling, hash of keyed sets và alerts dựa trên rủi ro.

Không tuyên bố “đảm bảo 100% completeness” chỉ từ sampling. Ghi coverage, lag và nguồn nào chưa được kiểm.

### 24.3. External attestation và trusted receipts

Một independent service có thể ký **high-water mark** hoặc nhận batch proof, giúp chứng minh **trước một thời điểm đã có commitment**. Không diễn giải thành “các sự kiện chắc chắn xảy ra đúng lúc `occurredAt`” nếu thời gian đó chỉ từ application.

### 24.4. Quan sát lỗ hổng hệ thống logging

Giám sát:

- Audit events emitted so với commands committed.
- Queue/outbox lag tới collector.
- Event bytes/sequence gaps và missing stream heartbeats.
- Last sealed/anchored checkpoint age.
- Verifier last successful full check.
- Number of mismatches, truncated/rolled-back ranges.
- Audit policy and key changes.
- Unusual privileged events without corresponding authorization/approval.

Một dashboard “zero verification errors” có thể là vì **verifier đã ngừng chạy**. Cần alert trên **tần suất kiểm chứng** và heartbeat của chính verifier.

## 25. Quy trình kiểm chứng integrity độc lập

Verifier nên chạy bằng identity có quyền **read-only**, ở trust boundary khác với producers và log writers. Nó không được tự đổi logs để cho kết quả “PASS”.

### 25.1. Quy trình verify theo stream

```text
INPUT:
  target stream, expected epoch, trusted checkpoint ID

1. Fetch checkpoint from independent anchor account/service.
2. Verify checkpoint signature, signer key version and trust policy.
3. Verify trusted receipt/high-water mark and checkpoint chain.
4. Fetch sealed event range from audit storage by stream/epoch/seq.
5. Validate exact count, no missing/duplicate seq, source namespace.
6. Validate schema and canonical bytes per version.
7. Recompute event hash chain and/or Merkle root.
8. Compare with checkpoint hashes/sequence/count.
9. Check continuity from previous checkpoint and expected streams.
10. Reconcile critical business/control-plane events with sources.
11. Produce an immutable verification report with status and gaps.
12. Alert/investigate any mismatch, missing checkpoint, unexpected
    epoch reset, stale verifier or out-of-policy configuration.
```

### 25.2. Verifier result nên phân loại

| Kết quả | Ý nghĩa |
| --- | --- |
| **VERIFIED** | Commitment và data range khớp các kiểm tra được yêu cầu |
| **HASH_MISMATCH** | Bytes/ordering không khớp hash root/chain đã anchor |
| **SIGNATURE_INVALID** | Checkpoint signature/key policy không đạt |
| **MISSING_RANGE** | Thiếu sequence/record đã cam kết |
| **UNEXPECTED_TRUNCATION** | Latest record thấp hơn high-water mark trusted |
| **UNTRUSTED_ANCHOR** | Không lấy/verify trusted checkpoint |
| **UNVERIFIED_WINDOW** | Events chưa seal/checkpoint trong khoảng cho phép |
| **SOURCE_COMPLETENESS_GAP** | Business/control-plane source có action thiếu event |
| **VERIFIER_STALE** | Không kiểm chứng được theo cadence chính sách |
| **CONFIG_DRIFT** | Retention/IAM/collector/signing policy lệch chuẩn |

**VERIFIED không đồng nghĩa “hệ thống không từng bị tấn công”.** Nó chỉ xác nhận những thuộc tính và phạm vi mà verifier thực sự đã kiểm.

### 25.3. Pseudocode verifier không tự lấy “trusted hash” từ log

```ts
async function verifyAuditRange(
  streamId: string,
  checkpointId: string
): Promise<VerificationReport> {
  const anchored = await independentAnchor.read(checkpointId);
  await signatureVerifier.requireTrustedCheckpoint(anchored);
  await anchorPolicy.requireApprovedStream(anchored, streamId);

  const rows = await auditReadOnlyStore.readRange({
    streamId,
    epoch: anchored.epoch,
    fromSequence: anchored.fromSequence,
    toSequence: anchored.toSequence
  });

  const result = await cryptographicVerifier.verifyCanonicalRange({
    rows,
    expectedCount: anchored.eventCount,
    expectedLastChainHash: anchored.lastChainHash,
    expectedMerkleRoot: anchored.merkleRoot,
    expectedPreviousCheckpoint: anchored.previousCheckpointId
  });

  const report = {
    streamId,
    checkpointId,
    decision: result.ok ? "VERIFIED" : "INTEGRITY_MISMATCH",
    verifiedAt: timeAuthority.now(),
    evidenceRefs: result.evidenceRefs
  } as const;

  await securityEvidenceSink.appendProtectedReport(report);
  if (!result.ok) await securityAlerts.raise(report);
  return report;
}
```

Đây là kiến trúc minh họa. `cryptographicVerifier` phải thật sự xử lý **signature, schema version, domain-separated hash, checkpoint continuity, sequence/range**. `signatureVerifier.requireTrustedCheckpoint` phải kiểm đúng thuật toán/key và receipt của anchor; **một boolean `valid=true` trong JSON không đủ**.

### 25.4. Chạy verifier trong sự cố

Khi nghi bị sửa log:

1. **Preserve current evidence**: copy/version snapshots theo quy trình pháp lý/bảo mật, không sửa records gốc.
2. Tải trusted checkpoints và signer-key history từ nơi độc lập.
3. Verify từng partition/range, ghi report và **raw evidence references** an toàn.
4. So sánh replicas/backup và control-plane logs, không tự chọn replica mới nhất làm đúng.
5. Cô lập credentials/roles có thể sửa log hoặc retention, không vô tình làm mất chứng cứ.
6. Ghi provenance của việc thu thập, công cụ/phiên bản, thời điểm và người truy cập.
7. Điều tra side effects thực tế, bao gồm role grants, exports, data deletion hoặc KMS operations.

Không “sửa hash để PASS” vì như vậy sẽ xóa dấu hiệu tampering. Nếu cần restore working copy, giữ nguyên **original evidence và verification report**.

## 26. Ma trận kiểm thử tính toàn vẹn và bất biến của audit

Chỉ kiểm rằng một event xuất hiện trong table sau khi gọi API là **không đủ**. Cần chứng minh actor không có quyền sửa/xóa, người có quyền cao cũng không thể âm thầm thay đổi bằng chứng đã neo, các event bắt buộc không mất sau crash, và verifier **bắt đúng tampering**.

### 26.1. Negative tests theo đường sửa dấu vết

| STT | Tình huống kiểm thử | Bất biến phải chứng minh |
| --- | --- | --- |
| 1 | Application role gọi `UPDATE audit.events` | DB từ chối, original record giữ nguyên |
| 2 | Application role gọi `DELETE audit.events` | DB từ chối |
| 3 | Ingest writer thử `TRUNCATE` hoặc đổi schema | Không có quyền theo effective privileges |
| 4 | App role cố xóa WORM object đã seal | Storage từ chối theo retention mode |
| 5 | Actor có cloud role thường thử giảm retention | Policy từ chối/đòi phê duyệt |
| 6 | Admin nghiệp vụ thử sửa audit signer key policy | Không có quyền; control-plane audit ghi nhận |
| 7 | Caller gửi audit event giả actor `platform-admin` | Collector không tin self-declared actor/source |
| 8 | Workload khác dùng token sai audience để append | Collector DENY |
| 9 | Workload staging dùng identity/cert production giả | Trust domain policy DENY |
| 10 | Event ID trùng, body/hash khác | Collector phát conflict; không overwrite |
| 11 | Event ID trùng, cùng digest qua queue retry | Idempotent accept, không nhân đôi logical event |
| 12 | Producer sequence thiếu một số | GAP alert, không tự sinh record giả |
| 13 | Producer reset sequence/epoch không được cấp phép | Verifier/collector cảnh báo |
| 14 | Attacker sửa action trong một sealed event | Hash/signature verification FAIL |
| 15 | Attacker sửa actor/tenant/outcome | Integrity verification FAIL |
| 16 | Attacker xóa event ở giữa chain | Missing sequence/hash verification FAIL |
| 17 | Attacker chèn event rồi tính lại internal hashes | External checkpoint không khớp |
| 18 | Attacker đảo thứ tự records | Sequence/hash/root không khớp |
| 19 | Attacker xóa toàn bộ tail sau checkpoint | High-water mark/truncation alert |
| 20 | Attacker thay toàn bộ primary logs + internal checkpoints | Independent trusted anchor ngăn silent forgery |
| 21 | Backup restore quay về snapshot cũ | Latest external checkpoint phát hiện rollback |
| 22 | Primary và replica bất đồng root | Verifier báo mismatch, không tự tin bản mới nhất |
| 23 | Ký checkpoint bằng untrusted/retired key | Signature/trust policy DENY theo thời điểm |
| 24 | Sửa keyId/algorithm/streamId trong checkpoint | Signature hoặc context validation FAIL |
| 25 | HMAC secret của verifier bị dùng làm signing oracle | SoD/key scope hoặc mô hình chữ ký phát hiện giới hạn |
| 26 | Collector ngừng chạy nhưng dashboard vẫn có 0 errors | Heartbeat/checkpoint age alert |
| 27 | Tắt audit producer ở một service | Missing stream heartbeat/commands reconciliation alert |
| 28 | Business transaction commit nhưng audit event không có | Atomic outbox/reconciliation test phát hiện |
| 29 | Outbox dispatcher crash sau collector accept | Retry stable eventId không tạo audit giả trùng |
| 30 | Collector trả 202 RAM-only rồi crash | Không coi event đã persisted/sealed |
| 31 | Mandatory audit store unavailable khi đổi IAM | Policy fail-safe: không có unlogged privileged effect |
| 32 | Log flood trên endpoint DENY | Bounded ingestion giữ mandatory events, alert overload |
| 33 | Verifier bị lỗi nhiều kỳ và không có warning | Health/cadence alarm phát hiện |
| 34 | Actor tự cập nhật status `SUCCESS` trước DB commit | Không tạo audit outcome sai |
| 35 | User xem audit thuộc tenant khác | Query/resource AuthZ DENY |
| 36 | User không có permission cố export audit | DENY và không cấp signed URL |
| 37 | App ghi raw Authorization/private key vào event | Schema/redaction/secret detection gate FAIL |
| 38 | Admin dùng một role để sửa cả WORM và anchors | Separation-of-duties/effective IAM test phát hiện |
| 39 | Retention job xóa record trước hạn | WORM/policy test từ chối |
| 40 | Legal hold bị bỏ bởi người không có approval | Access/approval gate từ chối và audit |
| 41 | Producer clock nhảy lùi | Event không bị xóa; anomaly ghi nhận |
| 42 | Source tự dùng `priority=security-critical` để vượt ingestion quota | Priority lấy từ trusted producer policy |
| 43 | Bản sao logs chứa ciphertext nhưng mất decryption key | Recovery test phát hiện mất khả năng đọc đúng thời hạn |
| 44 | Signing key rotation nhưng verifier không có public key history | Verification readiness test cảnh báo |
| 45 | Replay event cũ để rebuild index | Không tạo false new business audit/outcome |
| 46 | Event immutable nhưng action trực tiếp DB bypass producer | Cross-source reconciliation phát hiện thiếu |

### 26.2. Positive tests

1. Authorized producer gửi một event đúng schema → collector xác minh identity, append và trả **receipt ở mức được cam kết**.
2. DB transaction thành công và audit outbox commit cùng giao dịch → dispatcher chuyển sang collector, event được seal.
3. Event đã seal/anchor được verifier kiểm toàn bộ chain, chữ ký, checkpoint và sequence → `VERIFIED`.
4. Consumer retry cùng eventId/digest → không tạo record logical khác hoặc làm hỏng ordering.
5. Rotation signing key đúng quy trình → event cũ và event mới đều verify được qua **trusted key history**.
6. WORM retention chưa hết hạn → object vẫn có thể đọc/verify, không sửa/xóa bằng quyền thường.
7. Storage node lỗi → phục hồi từ replica/backup độc lập và verify với anchored root.
8. Audit reader được cấp permission và tenant scope phù hợp → truy vấn phân trang, nhận projection không lộ secrets.
9. Auditor có approval/case ID được phép xuất bằng chứng → audit export record được ghi ở kênh được bảo vệ.
10. Annotation sửa mô tả sai được bổ sung mà original event/hash vẫn nguyên vẹn.
11. Outbox retry sau collector outage → không mất event đã commit, backlog được xử lý trong giới hạn.
12. Security control-plane phát hiện thay đổi cấu hình retention/collector và gửi alert qua đường độc lập.

### 26.3. Tính đúng phải chứng minh bằng hành vi, không chỉ config

Một chính sách IAM trông nghiêm ngặt vẫn có thể bị bypass bằng:

- Role inheritance ngoài ý muốn.
- Overprivileged CI/CD pipeline.
- DB table owner khác dự kiến.
- Storage governance bypass permission.
- Replication account có quyền delete cả hai vùng.
- KMS key admin có thể cấp grant cho chính mình.
- Signer chạy trong cùng compromised process.

Vì vậy test nên dùng **actual principals/roles và storage behavior trong sandbox**, không chỉ mock `permissionDenied()`.

### 26.4. Mutation tests

Trong môi trường thử nghiệm có thẩm quyền, tạm:

1. Cho application role quyền `DELETE audit.events`.
2. Bỏ kiểm hostname/identity ở audit collector.
3. Không ghi event cho `tenant.role.assign`.
4. Cho receipt `PERSISTED` được trả trước khi durability được xác nhận.
5. Sửa verifier để bỏ kiểm last sequence/hash.
6. Lấy expected checkpoint từ cùng DB bị verify thay vì external anchor.
7. Tắt heartbeat/checkpoint freshness alert.
8. Cho signer dùng key bất kỳ do request cung cấp.
9. Giảm retention trong policy của test bucket.
10. Cho tenant audit reader truy vấn ngoài tenant.
11. Cho audit schema chấp nhận raw token fields.
12. Cho consumer chấp nhận event ID trùng nhưng payload khác bằng cách overwrite.

Bộ kiểm thử/policy gate phải phát hiện mỗi đột biến. Nếu test vẫn “PASS” khi bỏ external anchor, hệ thống chưa chứng minh được **chống rollback lịch sử** trong threat model đã nêu.

### 26.5. Fault injection tại các mốc

```text
T1: sau business UPDATE, trước audit outbox INSERT
T2: sau business + outbox INSERT, trước DB COMMIT
T3: sau DB COMMIT, trước API response
T4: sau outbox event publish, trước producer ACK
T5: collector nhận event, trước disk persistence
T6: collector đã persist, trước ký/anchor checkpoint
T7: signing key/KMS unavailable giữa batch
T8: anchor writes thành công nhưng response mất
T9: primary audit storage bị restore về snapshot cũ
T10: một producer ngừng phát events nhưng vẫn thay đổi business state
T11: signer key rotation đang diễn ra, event stream có nhiều versions
T12: retention/replication/control-plane admin bị đổi sai quyền
```

Mỗi mốc có state/recovery khác nhau. Không được ghi `AUDIT_COMPLETE` khi chỉ mới đến T4 hoặc T5 nếu hợp đồng đòi checkpoint ở T6.

## 27. Monitoring và cảnh báo khi log bị can thiệp

### 27.1. Các metrics đáng theo dõi

| Metric/tín hiệu | Mục đích |
| --- | --- |
| `audit_events_expected_vs_received` | Phát hiện producers thiếu events |
| Per-source high-water mark | Theo dõi stream progress |
| Sequence gaps/duplicate conflicts | Phát hiện bỏ/chèn/replay sự kiện |
| Outbox oldest age và pending count | Đo độ trễ chuyển audit ra khỏi business boundary |
| Collector accepted/persisted/sealed counts | Không nhầm nhận với đóng dấu |
| Last external checkpoint age | Phát hiện anchor trễ/ngừng |
| Signature/hash verification failures | Phát hiện tampering hoặc bug canonicalization |
| Verifier heartbeat/coverage | Không bỏ sót verifier đã chết |
| Storage retention/IAM changes | Phát hiện nới quyền xóa bằng chứng |
| KMS key usage/rotation/change | Phát hiện ký lạ hoặc mất key history |
| Audit reader/export activity | Phát hiện truy cập điều tra không đúng scope |
| Cross-source reconciliation mismatches | Phát hiện business changes không được audit |
| Unknown/rolled-back epochs | Phát hiện restore hoặc partition reset |
| WORM/backup restore drill result | Đo thực tế khả năng bảo toàn |

### 27.2. Đừng cho attacker dễ vô hiệu hóa alert

Nếu alert `audit_integrity_failed` chỉ được gửi vào cùng bảng audit đang bị xóa, attacker có thể xóa cả dấu hiệu. Cảnh báo phải đi qua **security operations channel độc lập** với quyền truy cập và retention được quản trị riêng.

### 27.3. Baseline và lỗ hổng quan sát

Thay đổi volume events có thể do deploy hoặc giảm traffic hợp lệ. Dựa trên event source inventory, expected heartbeats, committed commands, policy configurations và historical workload để phân biệt downtime thật với việc attacker tắt log có chủ đích. **Không kết luận không có tấn công vì không thấy log**.

### 27.4. Metrics không được làm lộ thông tin

Không dùng raw user email, token hoặc event IDs làm metric labels có cardinality rất lớn. Audit store bản thân chứa metadata có thể nhạy cảm, cần phân quyền truy vấn và thời gian lưu.

## 28. Ứng cứu sự cố: giữ evidence trước khi sửa

### 28.1. Dấu hiệu nghi can thiệp

- Checkpoint signature invalid.
- Hash chain/Merkle root khác external anchor.
- Mất đoạn sequence hoặc unexpected epoch reset.
- Retention object đột ngột không còn.
- Audit producer ngừng gửi trong khi business transactions vẫn phát sinh.
- IAM/Key/Storage policy thay đổi ngay trước khi security alert biến mất.
- Các bản sao audit tại những trust domains không còn đồng bộ.
- Một actor có quyền cao xuất dữ liệu nhưng audit stream trống.

### 28.2. Các bước xử lý

1. **Ghi nhận cảnh báo và phạm vi**: stream IDs, seq ranges, checkpoints, policy versions, source systems và thời điểm nghi ngờ.
2. **Preserve evidence trước khi thay đổi**: sealed objects, checkpoint receipts, key history, collector logs, IAM control-plane logs, DB/WAL/CDC và snapshots theo quy trình được duyệt.
3. **Hạn chế đường can thiệp**: revoke/suspend credentials bị nghi chiếm; không vội xóa người dùng/service account trước khi lưu dấu vết cần thiết.
4. **Đối chiếu độc lập**: verify từ external anchor, so replicas và business state; phân biệt lỗi hash algorithm/version với chỉnh sửa có chủ đích.
5. **Dựng timeline**: actor, executor, source, event ID/sequence, command ID và các approvals/transactions liên quan.
6. **Đánh giá hậu quả**: quyền đã cấp, dữ liệu bị xem/xuất/xóa, khóa bị dùng, configuration bị thay.
7. **Phục hồi có kiểm chứng**: cấu hình logging/keys/retention, restore từ nguồn đúng và verify trở lại, không sửa evidence gốc để xóa mismatch.
8. **Thông báo/escalation** theo policy và yêu cầu hợp đồng/pháp lý nếu áp dụng.
9. **Hậu kiểm**: thêm test cho đường bypass, cải thiện SoD, source completeness, monitoring và incident runbook.

### 28.3. Chain of custody

Trong điều tra chính thức, cần ghi ai thu thập evidence, thời điểm, nguồn, công cụ/phiên bản, hash/size và mọi lần chuyển giao/truy cập. Integrity ở storage **không tự thay thế** quy trình chain of custody khi cung cấp chứng cứ cho bên thứ ba.

### 28.4. Không dùng integrity mismatch như bằng chứng kết tội

Một mismatch có thể do bug serializer, key rotation lỗi, storage corruption hoặc attack. Nó là **tín hiệu cần điều tra**. Audit giúp xác định sự kiện kỹ thuật; trách nhiệm cá nhân/pháp lý cần quy trình, nguồn chứng cứ và tiêu chuẩn phù hợp. Tránh kết luận động cơ chỉ từ một event.

## 29. Migration: từ bảng log có UPDATE/DELETE sang bằng chứng được bảo vệ

Hệ thống cũ thường có bảng `logs` dùng chung để debug và audit, một service account toàn quyền, retention không rõ, không có external verifier. Chuyển đổi phải giảm rủi ro **ngay cả khi chưa thể thay toàn bộ database**.

### 29.1. Giai đoạn 1 — Xác định yêu cầu và evidence inventory

- Liệt kê **business operations** phải audit: role changes, export, deletion, IAM/key, break-glass và provider effects.
- Xác định hiện log ở đâu, ai có quyền sửa/xóa, key và retention do ai quản lý.
- Phân loại audit records theo sensitivity/retention classes.
- Mô tả threat model: app RCE, business admin, DB superuser, cloud control-plane admin, logging operator.
- Đánh giá **expected completeness**, source inventory và các đường bypass (CLI/DB/direct RPC).

### 29.2. Giai đoạn 2 — Cắt quyền ứng dụng trước

Tách credentials:

```text
legacy_business_app:
  - no direct UPDATE/DELETE/TRUNCATE on audit store
  - no audit-table ownership
  - no retention/signing key admin

audit_ingest_writer:
  - append-only interface

audit_verifier_reader:
  - scoped read/verify

separate security admin:
  - policy/change approval according to SoD
```

Đánh giá **role inheritance và CI/CD** để không tạo đường gián tiếp. Nếu business app vẫn là DB owner, đổi mỗi GRANT chưa thực sự cô lập.

### 29.3. Giai đoạn 3 — Chuẩn hóa schema và đường phát event

- Có stable event ID/stream ID/sequence, actor/executor/action/resource/tenant/decision/outcome.
- Viết event ở **use-case/business transaction** thay vì chỉ GUI.
- Dùng outbox hoặc protocol synchronous audit theo risk tier.
- Mỗi phiên bản schema có canonicalization và validation riêng.
- Không chuyển raw credentials/PII sang collector.

### 29.4. Giai đoạn 4 — Thêm immutable storage/anchor

- Dựng audit collector ở security trust domain riêng.
- Chỉ cấp append và protect retention theo actual storage semantics.
- Bật signatures/checkpoints hoặc hash chain/Merkle root phù hợp.
- Publish trusted checkpoints vào độc lập account/store.
- Lưu signer public-key history và verification tools.
- Chạy định kỳ verifier và alert trên **checkpoint freshness, expected streams, mismatch**.

### 29.5. Giai đoạn 5 — Dual-write và reconciliation

Trong quá trình chuyển tiếp, có thể ghi tới legacy log và protected audit sink:

```text
Business event
  -> durable outbox
  -> legacy analytics/debug index (query convenience)
  -> protected audit archive + trusted checkpoint
```

**Không để bản legacy trở thành source of truth** cho integrity. So sánh counts, event IDs, critical operations và timestamps; ghi nhận những gaps chưa khớp thay vì coi ingestion success là completeness.

### 29.6. Giai đoạn 6 — Chuyển quyền đọc và retire đường sửa

Audit reader có thể truy vấn một **search index/projection** được tạo từ protected archive, nhưng khi cần chứng cứ phải kiểm lại với original sealed data/checkpoints. Hạn chế quyền trực tiếp đọc mọi tenant; audit chính các lần export evidence.

Loại bỏ legacy delete API, tắt unprotected audit sinks cho events bắt buộc và review retention/backup lifecycle. Một route `/v1/admin/audit/delete` còn tồn tại có thể phá toàn bộ kết quả migration.

### 29.7. Giai đoạn 7 — Disaster recovery drill

Khôi phục một audit range từ bản sao độc lập, verify trusted checkpoint, truy được policy/key history và tái dựng search index. Kiểm:

- Có tồn tại **records cuối trước outage** theo high-water mark?
- Key/trust store để giải mã/verify còn hợp lệ?
- Có mất sequence hoặc event trong outbox khi restore snapshot không?
- Có nguồn đối chiếu business/iam changes cho khoảng bị ảnh hưởng?
- Retention và access policies sau restore còn giữ tính bảo vệ không?

### 29.8. Rollback không được mở lại quyền xóa

Khi collector mới lỗi, không rollback bằng cách cấp lại `DELETE audit_logs` cho application hoặc tắt retention. Có thể sử dụng **fallback bounded/durable** đã phê duyệt, giảm các actions nhạy cảm hoặc giữ pending, rồi đối chiếu lại khi pipeline phục hồi.

### 29.9. Đánh giá lịch sử cũ

Nếu logs cũ không có hash/checkpoint độc lập, việc ký lại hôm nay **không chứng minh chúng chưa từng bị sửa trước hôm nay**. Có thể migrate và bắt đầu seal từ một **mốc tin cậy mới**, ghi provenance/giới hạn xác minh của dữ liệu lịch sử.

## 30. Bài thực hành: xóa audit sau khi xuất dữ liệu và nâng quyền

### 30.1. Bối cảnh công ty SaaS

Một nền tảng quản lý hồ sơ phục vụ nhiều tenant:

```text
Employee/Admin Browser
     |
     v
Identity Service ------> Business DB
   |                          |
   | (audit writes)           +-- DB admin/maintenance CLI
   v
audit_events table
   |
   +-- Admin dashboard / export CSV
   +-- Backup snapshot mỗi ngày

Analytics Worker --------> Export API --------> Object Storage
CI/CD Pipeline ----------> Logging configuration + KMS
```

Hiện trạng:

1. Business Service dùng một DB account có quyền `INSERT/UPDATE/DELETE` audit.
2. Platform DB administrator cũng có toàn quyền sửa business data và audit.
3. `POST /admin/roles/assign` ghi `HTTP 200` nhưng không ghi outcome DB commit.
4. Bulk export job chỉ ghi `actor="system"`, không ghi initiator.
5. Audit log lưu cả raw `Authorization` và signed download URLs.
6. Collector nhận sự kiện từ mọi workload trong private subnet, không verify producer identity.
7. Audit object storage bật versioning nhưng **không** có WORM/retention enforcement.
8. Signing key và event storage cùng do CI service account sửa được.
9. Hash chain nằm trong cùng DB, không có external checkpoint.
10. Event ID do client tự gửi; duplicate key được xử lý bằng overwrite.
11. Admin được phép đặt `occurredAt`, không có collector `receivedAt`.
12. Khi audit service timeout, app bỏ qua lỗi và tiếp tục đổi role.
13. Một scheduled job tự xóa logs sau 7 ngày, không có owner/review.
14. Không có alert khi audit producer ngừng phát sự kiện.
15. Security analyst xem dashboard nhưng không có quyền truy original evidence.
16. Sau restore backup, events trong 24 giờ trước có thể biến mất.
17. Không có audit khi sửa IAM, WORM policy hoặc xóa KMS keys.
18. Audit export endpoint trả mọi tenant nếu user là tenant admin.

### 30.2. Nhiệm vụ

1. **Threat model:** Ai có thể sửa/xóa/bỏ event? Phân biệt Application RCE, DB owner, cloud admin, signing-key admin và tenant admin.
2. **Tách dữ liệu:** Những event nào cần audit mandatory, những dữ liệu nào chỉ nên nằm trong debug/index?
3. **Event schema:** Định nghĩa actor, approver, executor, action, tenant, resource, decision/outcome, request ID và job command ID.
4. **Tách quyền:** Thiết kế roles producer, collector writer, verifier, audit reader, key admin, retention admin và break-glass.
5. **Append-only:** Viết policy PostgreSQL role chỉ INSERT và giải thích tại sao không chống DB superuser.
6. **Tamper detection:** Đề xuất hash chain và external anchored checkpoint; mô tả cách phát hiện sửa E2 hoặc cắt E9–E10.
7. **WORM:** Đề xuất retention và kiểm actual delete/overwrite semantics; không tự coi versioning là WORM.
8. **Completeness:** Với `role.assign`, chọn transaction/outbox hoặc strict audit receipt; nêu failure window còn lại.
9. **Collector provenance:** Chặn event ID poisoning, fake source và schema cho raw token.
10. **Time/order:** Thiết kế per-source sequence, `occurredAt/receivedAt/anchoredAt` và cảnh báo clock drift.
11. **Recovery:** Nếu restore backup lùi 24 giờ, verifier dùng anchor/replica/control-plane logs ra sao?
12. **Privacy:** Khi original event chứa signed URL, làm sao hạn chế exposure và correction mà không âm thầm sửa sealed record?
13. **Audit access:** Tenant admin được xem những gì? Ai được phép export toàn nền tảng?
14. **Testing:** Ít nhất 12 negative tests, 6 positive tests, ba fault-injection checkpoints.
15. **Metrics/alerts:** Missing heartbeats, outbox lag, verifier stale, IAM/KMS/retention change, replication mismatch.
16. **ADR:** So sánh chỉ DB append-only, WORM-only và WORM + independent anchored cryptographic verification + cross-source reconciliation.

### 30.3. Hướng giải tham khảo

**Mô hình mục tiêu:**

```mermaid
flowchart LR
    I["Identity Service<br/>authz + business transaction"]
    O[("Audit Outbox<br/>same DB transaction")]
    P["Publisher<br/>verified workload"]
    C["Security Collector<br/>validate + append"]
    W[("WORM Archive<br/>security account")]
    A[("Signed Anchors<br/>independent account")]
    V["Read-only Verifier"]
    S["Security Team<br/>incident evidence"]

    I --> O
    O --> P
    P --> C
    C --> W
    C --> A
    V --> W
    V --> A
    V -. "Verification + gap alerts" .-> S
```

**Quyền:** Identity Service không có `UPDATE/DELETE` audit archive; collector chỉ append; verification identity read-only; IAM/retention/signing keys không nằm dưới một CI account duy nhất. Platform operations sửa cấu hình phải qua review/JIT và có control-plane audit ở nguồn độc lập.

**Schema:** Event `tenant.role.assign` được tạo từ verified actor và transaction result, ghi target role/tenant/approval reference, phân biệt `decision=ALLOW` với `outcome=COMMITTED`. Với Export Worker, ghi actor initiator và workload executor.

**Integrity:** Collector hash-chain/đóng batch, signer có key custody riêng ký checkpoint. Verifier so root/high-water mark với independent anchor. Attacker sửa event rồi tính lại internal chain **không tạo được checkpoint đã anchored trước đó** nếu trust boundary giữ nguyên.

**Completeness:** Cấp quyền và audit intent cùng DB transaction; publisher chuyển ra collector, monitor lag và đối chiếu business change/CDC. Những hành động cần chứng cứ trước effect phải dùng strict receipt hoặc giữ pending theo policy, không mặc định outbox là đủ.

**Retention/privacy:** WORM retention có owner và legal hold process; raw tokens không bao giờ nên được thêm vào event mới. Nếu record cũ chứa secret, hạn chế truy cập, bảo toàn forensic evidence, rotate credential và dùng redacted projection/controlled remediation theo chính sách.

**Kiểm thử:** DB app role bị từ chối xóa; WORM object chưa hết hạn không được delete bằng quyền thường; sửa một event làm verifier FAIL; tail truncation bị external high-water mark bắt; cloud policy-change phát alert; audit collector outage không tạo unlogged privileged action; legitimate events vẫn được record/verify.

**Giới hạn còn lại:** Một producer bị chiếm có thể **không phát sự kiện** cho đường bypass trước khi collector biết. Audit không thay least privilege, independent control-plane logs, source reconciliation hoặc incident response. Hệ thống cũng không thể tự chứng minh mọi hành vi từ một nguồn log duy nhất.

## 31. Architecture Decision Record (ADR) mẫu

```text
ADR-127: Bảo vệ audit log trước sửa/xóa và rollback lịch sử

Bối cảnh:
- Nền tảng SaaS nhiều tenant xử lý dữ liệu nhạy cảm, role grants,
  exports, secrets và cloud administrative operations.
- Một số business services có thể UPDATE/DELETE audit table;
  DB/storage admins và CI account có nhiều quyền chồng lấn.
- Các sự kiện bất đồng bộ có cửa sổ mất log giữa DB commit, queue,
  collector persistence và checkpoint anchoring.
- Audit records cần privacy/retention và bằng chứng có thể
  kiểm chứng độc lập khi bị nghi can thiệp.

Mục tiêu:
- Business writers không được sửa/xóa sealed audit history.
- Thay đổi records, reordering, truncation, rollback và unapproved
  retention/policy modifications phải bị ngăn hoặc phát hiện.
- Critical actions có provenance, actor/executor, scope, decision,
  outcome và correlation rõ; không log raw credentials/PII dư.
- Audit evidence vẫn có thể đọc/verify sau sự cố một node/account
  trong phạm vi resilience được chấp nhận.
- Verification có bản báo cáo, cadence và incident response.

Quyết định:
- Dùng audit event schema versioned, stable event ID, verified
  producer identity, per-source sequence/epoch, actor/executor,
  tenant/resource/action, policy decision, outcome và causal refs.
- Business services ghi mandatory audit intent ở use-case/transaction
  boundary; với DB side effects ghi audit outbox cùng transaction.
- Actions đòi durable independent receipt trước khi thực thi được
  phân loại riêng và fail/pend theo security policy.
- Audit Publisher dùng authenticated transport, durable retries và
  idempotent event ID; collector validate source/schema/sequence.
- Audit Collector ở security-controlled boundary append vào archive,
  không cấp UPDATE/DELETE cho business/service roles.
- Sealed event batches được bảo vệ bằng WORM/retention với actual
  storage semantics đã được kiểm thử, tách IAM/control plane.
- Hash chain per stream/partition với encoding/algorithm versioned;
  periodic signed checkpoints ghi high-water mark, event count,
  last chain hash, Merkle root và previous checkpoint reference.
- Checkpoints/signatures được publish tới independent evidence
  account/store, có signing key custody và public-key history riêng.
- Verifier read-only lấy trusted external anchor, kiểm signatures,
  canonical hashes, sequence/completeness phạm vi, checkpoint
  continuity, freshness và compare với business/control-plane logs.
- Producer/collector/verifier/retention/KMS/security-reader roles
  được tách; đổi chính policy/audit keys cần approval và audit
  từ một đường độc lập với thành phần bị sửa.
- Audit reader API dùng tenant/resource-level authorization,
  pagination, field minimization; security export cần purpose/case
  và tự phát audit về access to evidence.
- Retention, legal hold, redaction/projection, correction event
  và được phép xóa dữ liệu theo chính sách đã duyệt, không
  âm thầm rewrite sealed records.
- Collector/storage/key failures có runbook và fail-secure policy,
  bounded buffering, alert missing checkpoints/outbox lag.
- Không tuyên bố cryptographic completeness nếu event bị bỏ
  trước ingest; áp dụng source inventory, heartbeats, CDC/IAM/
  provider reconciliation và mutation tests.

Phương án không chọn:
- Chỉ dùng application console logs trong cùng database.
- Chỉ dùng trigger cấm UPDATE/DELETE rồi coi chống DB superuser.
- Chỉ bật object versioning/encryption at rest mà không có retention.
- Hash chain trong cùng DB, không có independent checkpoint.
- Sign tất cả sự kiện bằng private key do business app/CI sở hữu.
- Chấp nhận audit collector timeout và tiếp tục mọi admin effects.
- Lưu full request/response body để có "bằng chứng đầy đủ".

Đánh đổi:
- Tốn storage/retention/replication/verification và năng lực vận hành.
- Thêm độ trễ cho strict audit actions; async outbox có detection
  window trước khi archive/checkpoint.
- Quản lý canonical schema, stream epochs, key rotation và trust
  history phức tạp hơn simple database logs.
- WORM retention cần được cân nhắc với yêu cầu xóa/riêng tư;
  phải giảm dữ liệu nhạy cảm từ đầu và có correction workflows.
- Cross-region logs không có global order tuyệt đối chỉ nhờ timestamps.
- Một admin kiểm soát đồng thời nhiều accounts vẫn là rủi ro;
  cần kiểm effective SoD và break-glass.

Tiêu chí chấp nhận:
- Runtime business identity không sửa/xóa/truncate audit records.
- Invalid producer identity/token audience không được append event.
- Duplicate event ID khác hash bị đánh dấu conflict; replay cùng
  event được xử lý idempotently.
- DB commit role grant có audit intent cùng transaction; outbox
  dispatcher failure không làm quên mandatory events.
- Không có unlogged privileged side effect khi strict audit policy
  yêu cầu independent receipt và collector unavailable.
- WORM storage cưỡng chế delete/overwrite policy đúng thời hạn.
- Tamper bytes, delete middle/tail, reorder, rollback primary và
  forged internal checkpoints đều bị verifier/anchor phát hiện.
- Key rotation và restore vẫn verify được log lịch sử qua public
  keys, checkpoints và trusted receipts.
- Người đọc audit chỉ xem scope được cấp; không lộ raw token/PII dư.
- Audit control-plane config/key/retention changes được ghi/alert.
- Verifier stale/missing producer heartbeat/outbox lag được cảnh báo.
- Truy vấn điều tra có evidence chain of custody và immutable report.

Rủi ro còn lại:
- Producer bị kiểm soát trước khi emit có thể bỏ audit; hashing và
  WORM không tự khôi phục event chưa từng được ghi.
- Một compromise của issuer/anchor/signer control plane vẫn nguy
  hiểm nếu effective privileges chồng lấn.
- Key compromise có thể làm suy yếu chữ ký trong khoảng liên quan;
  cần incident/key history và independent timestamp evidence.
- Availability outage có thể khiến high-risk operations phải dừng.
- Retention/erasure rules cần đánh giá legal/compliance theo phạm
  vi cụ thể; không có chính sách áp dụng chung mọi hệ thống.
```

## 32. Checklist review audit log không thể bị sửa tùy tiện

### 32.1. Mục tiêu và nguồn bằng chứng

- [ ] Đã xác định những actions bắt buộc audit, gồm AuthN/AuthZ, role change, bulk export, delete, IAM, KMS, retention và break-glass.
- [ ] Đã phân biệt access/debug logs, audit events, business ledger và control-plane records.
- [ ] Mỗi loại mandatory event có owner, schema, criticality, expected source và retention class.
- [ ] Đã viết threat model với app RCE, DB owner/superuser, cloud admin, logging operator và signing key compromise.
- [ ] Yêu cầu phân biệt completeness, integrity, authenticity, ordering, durability, retention và confidentiality.
- [ ] Các tiêu chí “append-only”, “tamper-evident”, “WORM” có phạm vi xác minh rõ, không tuyên bố tuyệt đối.
- [ ] Đã kiểm những đường bypass qua admin CLI, queue, worker, direct DB, RPC, cloud control plane và legacy routes.

### 32.2. Schema và provenance

- [ ] Event có stable ID, source identity, source sequence/epoch và schema version.
- [ ] Actor, executor, approver/job grant được phân biệt khi có ủy nhiệm.
- [ ] Tenant/resource/action lấy từ verified context/resource owner, không tin client self-claims.
- [ ] Audit event ghi `decision` và `outcome` riêng, không đánh đồng request accepted với committed effect.
- [ ] OccurredAt, receivedAt, anchoredAt có semantics và nguồn tin cậy khác nhau được document.
- [ ] Có command/request/causal references cho distributed workflows và các attempts.
- [ ] Collector validate schema, size, identity, audience và không cho fake producer/actor.
- [ ] Duplicate same-ID/same-hash được xử lý idempotently; same-ID/different-hash tạo conflict.
- [ ] Canonical bytes, encoding, hash/signature algorithm và key version được định nghĩa chặt.
- [ ] Đã giới hạn raw PII, credentials, signed URLs và high-cardinality metadata từ lúc tạo event.

### 32.3. Ghi, bảo vệ và vòng đời

- [ ] Application writer chỉ có append privileges, không có UPDATE/DELETE/TRUNCATE/DDL hay audit table ownership.
- [ ] Đã kiểm effective roles, inheritance, DB owner, SECURITY DEFINER và CI/CD grants, không chỉ các GRANT hiển thị.
- [ ] Audit collector có identity/permissions riêng và được xác thực trên kênh producer→collector.
- [ ] Business change + audit intent có transaction/outbox hoặc strict receipt protocol theo risk tier.
- [ ] Outbox ACK/collector receipt phân biệt received, persisted, sealed và anchored.
- [ ] Mandatory event failures không bị drop im lặng; có queue/backpressure/alert và fail policy.
- [ ] Storage archive có WORM/retention enforced theo actual provider semantics, test delete/overwrite bằng roles thực.
- [ ] Versioning/at-rest encryption không bị hiểu nhầm là immutability.
- [ ] Replication/backup ở trust boundary phù hợp; restore drill vẫn kiểm được hash và checkpoint.
- [ ] Key history/trust anchors, schema và verifier tools được lưu đủ theo retention.
- [ ] Legal hold/retention changes có owner, approval, audit và xung đột privacy được xử lý theo policy.

### 32.4. Cryptographic tamper evidence

- [ ] Per-stream chain dùng stream/epoch/sequence và hash domain separation, canonicalization xác định.
- [ ] Một attacker sửa nội dung rồi tính lại internal chain không thể thay trusted anchor cùng lúc theo threat model.
- [ ] Có signed checkpoint/Merkle root và high-water mark/lastSequence để phát hiện truncation.
- [ ] External anchor được bảo vệ bằng identity/IAM/keys độc lập với primary log writer.
- [ ] Signer chỉ ký đúng loại checkpoint/stream, không là generic signing oracle cho request bất kỳ.
- [ ] HMAC vs digital signature được chọn theo verifier trust/custody, không nhầm hash với signature.
- [ ] Key rotation/revocation lưu lịch sử và có quy tắc đánh giá signatures trước/sau compromise.
- [ ] Verifier lấy checkpoint từ independent store, không lấy expected hash cùng database đang verify.
- [ ] Verifier kiểm sequence gaps, duplicates, consistency, signer trust và freshness/cadence.
- [ ] Có heartbeats/source inventories và cross-source reconciliation để phát hiện event chưa từng được ingest.
- [ ] Verification result và failure alerts được lưu ở security-controlled channel độc lập.

### 32.5. SoD, đọc dữ liệu và privacy

- [ ] Producer, collector writer, verifier reader, KMS/key admin và retention policy admin không bị gom toàn quyền vào một service role.
- [ ] Quyền sửa audit pipeline/sink, key, WORM policy và legal hold cần approval/JIT và có control-plane audit.
- [ ] Break-glass có scope, TTL, mục đích, monitoring và hậu kiểm.
- [ ] Tenant audit readers chỉ xem records trong tenant/data scope của họ và fields được phép.
- [ ] Audit search/export có authorization, pagination/cost controls và tự được audit.
- [ ] Original sealed records không bị âm thầm overwrite khi cần correction; dùng annotation/redacted projection theo policy.
- [ ] PII/secret retention và erasure workflow đã được team có thẩm quyền xem xét, không tuyên bố WORM hợp pháp cho mọi dữ liệu.
- [ ] Log storage/index/backup/DLQ đều được bảo vệ chống truy cập ngoài quyền.

### 32.6. Kiểm thử và vận hành

- [ ] Negative tests thực chứng minh app roles không UPDATE/DELETE/TRUNCATE được audit table và WORM archive.
- [ ] Tests thực chứng minh tamper một event, reorder, tail truncation và rollback bị phát hiện bằng anchor.
- [ ] Kiểm thử forged source, wrong audience, duplicate event ID conflicts, wrong epoch và clock drift.
- [ ] Có fault injection trước/sau DB COMMIT, collector persistence, checkpoint signing và anchor receipt.
- [ ] Có test mandatory audit outage không thực thi unlogged privileged action nếu policy cấm.
- [ ] Có test role hierarchy/CI/KMS policy không cấp đường rewrite/erase history.
- [ ] Có negative tests cho tenant audit query/export ngoài scope và logging raw tokens.
- [ ] Có positive tests legitimate write/verify/recovery/key rotation/read.
- [ ] Có scheduled verification/reconciliation, alert khi verifier stale hoặc checkpoint trễ.
- [ ] Metrics ghi observed completeness, sequence gaps, outbox lag và integrity mismatches mà không lộ raw secrets.
- [ ] Có runbook incident/forensic preservation, chain of custody, restore và re-verification.
- [ ] ADR ghi rõ threat model, trust boundary, control-plane admins, detection window, retention, privacy và residual risks.

## 33. Câu hỏi tự đánh giá

1. Audit log khác application debug log ở mục tiêu và bảo đảm nào?
2. Vì sao có một bảng `audit_logs` không đủ để chứng minh người dùng/admin không thể che giấu hành vi?
3. **Tamper-resistant** và **tamper-evident** khác nhau như thế nào?
4. Append-only API có tự ngăn DB owner/superuser xóa bảng không? Vì sao?
5. WORM retention cần được kiểm những quyền bypass và giới hạn nào?
6. Bật object versioning hoặc encryption at rest có tự bảo đảm bất biến audit không?
7. “Log không thể sửa” nên được chuyển thành những tiêu chí đo/kiểm chứng cụ thể nào?
8. Completeness khác integrity như thế nào? Một hash chain hợp lệ có thể thiếu events không?
9. Vì sao audit event nên tách **actor** khỏi **executor**, nhất là với async worker?
10. `ALLOW` trong log có chứng minh side effect đã commit hoặc provider thực hiện không?
11. Thời gian `occurredAt`, `receivedAt`, `anchoredAt` có nguồn tin cậy và ý nghĩa khác nhau ra sao?
12. Vì sao log toàn bộ raw request body, bearer token hoặc signed URL có thể gây sự cố mới?
13. Một application writer cần những permissions gì trên audit store và không cần những permissions gì?
14. DB trigger cấm UPDATE/DELETE giúp chống lỗi nào và không chống được ai?
15. Một chuỗi `H_i = Hash(H_(i-1), event_i)` phát hiện việc sửa records bằng cách nào?
16. Nếu attacker sửa event và tính lại toàn bộ hashes bên trong cùng database, điều gì phát hiện được?
17. Vì sao cần trusted high-water mark để phát hiện việc **cắt đuôi** hash chain?
18. Global hash chain và per-source/per-partition chains có những tradeoff nào?
19. SHA-256 hash, HMAC và digital signature khác nhau thế nào về người có thể tạo bằng chứng?
20. Chữ ký hợp lệ có tự chứng minh event thật sự đã xảy ra không? Khi nào signer vẫn có thể ký dữ liệu giả?
21. Vì sao signer phải bị giới hạn stream/purpose và không trở thành general signing oracle?
22. Merkle root giúp gì khi kiểm một batch rất lớn?
23. Inclusion proof có chứng minh mọi business action đều được log không?
24. Consistency proof có thể chứng minh điều gì, và tại sao không phải Merkle tree nào cũng hỗ trợ sẵn?
25. Một external checkpoint cần chứa những thông tin nào để phát hiện truncate/rollback?
26. Nếu audit store và checkpoint store dùng cùng compromised IAM administrator, sự “độc lập” còn đủ không?
27. Vì sao không nên lấy cả event và expected hash từ cùng database bị nghi xâm nhập?
28. Khi signing key rotate/revoke, verifier còn cần giữ những gì để kiểm chữ ký lịch sử?
29. Nếu private signing key bị lộ, có nên mặc định mọi chữ ký trước đó là sai hoặc đúng không?
30. Producer ngừng ghi event `role.assign` trước khi collector nhận: WORM/hash chain có tự phát hiện được không?
31. Transactional outbox bảo vệ sự thiếu audit intent kiểu nào? Nó còn để lại cửa sổ rủi ro nào?
32. Receipt `RECEIVED`, `PERSISTED`, `SEALED` và `ANCHORED` khác nhau thế nào?
33. Khi audit collector không khả dụng, một thao tác đổi IAM có thể xử lý thế nào để fail securely?
34. Vì sao không được trả “audit complete” nếu chỉ mới ghi event vào RAM buffer?
35. Một producer bị chiếm có thể gửi event trùng ID với payload khác để gây hiện tượng gì?
36. Heartbeat và per-source sequence giúp phát hiện những kiểu thiếu dữ liệu nào?
37. Chỉ dùng timestamp có đủ để tái dựng thứ tự toàn cầu giữa nhiều services/regions không?
38. Vì sao cần audit các lần thay đổi **retention, IAM, audit route và KMS keys** ở kênh độc lập?
39. SoD giữa audit writer, security verifier, retention admin và key admin nên thể hiện bằng cơ chế nào?
40. Một tenant admin có nên tự xem platform-wide security logs hoặc xuất audit của tenant khác không?
41. Nếu original sealed event có thông tin sai, có thể correction như thế nào mà không rewrite lịch sử?
42. Làm thế nào giảm rủi ro riêng tư khi giữ log lâu mà vẫn đáp ứng bằng chứng điều tra?
43. Một restored DB snapshot cũ tự nhất quán về hash chain có bị phát hiện rollback không? Dựa vào đâu?
44. Audit verification report nên phân biệt những trạng thái lỗi nào?
45. Vì sao phải giám sát **verifier heartbeat**, không chỉ `verification_failures=0`?
46. Bằng chứng từ CDC, provider, IAM hoặc KMS logs bổ sung gì cho application audit?
47. Một mismatched hash chắc chắn là hành vi tấn công có chủ đích không? Bạn cần điều tra những khả năng nào?
48. Chứng cứ chain of custody cần những thông tin gì khi đưa log ra điều tra?
49. Bộ negative tests tối thiểu để chứng minh app RCE không xóa được log gồm những phép thử nào?
50. Trong ADR, làm sao ghi rõ **threat model, detection window, retained history, độc lập key/admin và giới hạn completeness**?

**Ghi nhớ:** **Audit log không thể bị sửa tùy tiện** là một **mục tiêu kiến trúc có thể kiểm chứng**, không phải thuộc tính tự có của bảng log, TLS hoặc một chữ ký số. Hãy tạo sự kiện từ **verified actor và kết quả nghiệp vụ**, tách quyền ghi/đọc/quản trị, chỉ cấp **append** cho writer, dùng **WORM/retention** trong phạm vi đã kiểm chứng, rồi **hash chain/Merkle root + signed checkpoint + external anchor** để phát hiện sửa, xóa, đảo thứ tự hoặc rollback. Muốn biết log có **đầy đủ**, còn cần transactional outbox, nguồn đối chiếu độc lập, sequence/heartbeats và monitoring. Bảo vệ quyền riêng tư, xử lý outage theo rủi ro và luôn giữ khả năng bảo toàn, kiểm lại chứng cứ trước khi ra quyết định điều tra.
