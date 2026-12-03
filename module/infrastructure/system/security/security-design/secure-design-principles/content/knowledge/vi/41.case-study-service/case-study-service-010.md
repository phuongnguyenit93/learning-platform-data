# Tổng kết secure service composition

Một hệ thống nhiều dịch vụ không trở nên an toàn chỉ vì mỗi dịch vụ có xác thực, mỗi kết nối được mã hóa và các thành phần đều nằm trong cùng một tổ chức. Sự cố nghiêm trọng có thể xảy ra **ở cách các dịch vụ kết hợp**: API kiểm tra đúng quyền của người dùng nhưng chuyển một tenant ID chưa xác minh vào queue; worker dùng credential hệ thống để đọc dữ liệu ngoài phạm vi; Billing Service tin token dành cho Learning Service; hoặc dịch vụ gửi email chuyển tiếp một báo cáo nhạy cảm tới sai người nhận. Những lỗi này khó thấy trong unit test riêng từng thành phần vì **đường đi của danh tính, quyền, dữ liệu và tác dụng phụ** chỉ xuất hiện khi hệ thống vận hành cùng nhau.

**Secure service composition** là cách thiết kế, triển khai và xác minh sự phối hợp của nhiều service sao cho quyền không tự mở rộng qua các hop, ranh giới tin cậy được kiểm soát, mỗi thành phần chỉ có quyền cần thiết, dữ liệu không bị xử lý sai mục đích, hệ thống vẫn an toàn khi lỗi và toàn bộ chuỗi có thể được kiểm chứng bằng bằng chứng độc lập.

Bài thuộc chương **Case study service** trong module **Security Design – Secure Design Principles**. Đây là một bài **tổng kết mang tính thực hành**, kết nối các nguyên tắc thiết kế an toàn: **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **giảm bề mặt tấn công**, **xác định trust boundary** và **đánh giá kiến trúc trước khi triển khai**.

> Điều quan trọng nhất trong secure service composition: một dịch vụ có quyền thực hiện thao tác kỹ thuật **không có nghĩa** nó được phép thực hiện thao tác đó thay cho mọi người dùng, với mọi tài nguyên và ở mọi thời điểm. Mỗi lần quyền hoặc dữ liệu đi qua boundary đều cần một contract có nguồn gốc rõ và có cách xác minh.

Bài dùng ví dụ xuyên suốt về nền tảng học trực tuyến đa tenant. Giảng viên quản lý khóa học; học viên truy cập bài học; tổ chức mua gói dịch vụ; quản trị viên xuất báo cáo tiến độ; các tác vụ gửi email và tạo báo cáo chạy bất đồng bộ. Tên service, ID, chính sách và dữ liệu là giả định dùng để giảng giải, không mô tả production của một tổ chức cụ thể.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tính an toàn của một chuỗi nhiều dịch vụ khác tính an toàn của từng thành phần thế nào.
2. Lập danh sách asset, actor, action, trust boundary, data flow và quyền theo từng hop.
3. Phân biệt end-user identity, workload identity, delegated authority, resource ownership và policy decision.
4. Thiết kế giao tiếp service-to-service có xác thực peer, token đúng audience, phân quyền theo action/resource và dữ liệu đúng scope.
5. Phân tích confused deputy, lateral movement, cross-tenant disclosure, replay và event provenance trong luồng đồng bộ lẫn bất đồng bộ.
6. Lựa chọn các kiểm soát defense-in-depth ở gateway, service, queue, database, storage và nhà cung cấp bên ngoài.
7. Thiết kế retry, idempotency, reauthorization, cancellation, compensation và secure failure.
8. Xác định audit semantics và observability để điều tra toàn bộ chuỗi mà không tạo một đường rò dữ liệu khác.
9. Biến threat model thành security invariants, acceptance criteria và kiểm thử E2E có oracle đáng tin cậy.
10. Đánh giá trade-off, migration, rolling deployment, rollback và các rủi ro còn lại để ra quyết định kiến trúc.

## 2. Case study: nền tảng học trực tuyến nhiều tenant

Giả sử nền tảng phục vụ hai tổ chức **tenant A** và **tenant B**. Mỗi tenant có quản trị viên, giảng viên, học viên và dữ liệu riêng. Cùng một cụm hạ tầng có thể chạy các service cho cả hai tenant, nhưng quyền đối với dữ liệu và thao tác không được chia sẻ mặc định.

Các dịch vụ chính:

| Thành phần | Chức năng | Tài sản/rủi ro nổi bật |
|---|---|---|
| API Gateway | Nhận request, xác minh một số điều kiện đầu vào | Token, principal context, traffic abuse |
| Identity Service | Xác thực user, cấp/thu hồi phiên và token | Identity, credential, issuer/trust root |
| Policy/Authorization Service | Quyết định quyền trên action/resource | Tenant, role, relationship, policy version |
| Course Service | Khóa học, phân công giảng viên, enrollment | Course ownership, dữ liệu học tập |
| Progress Service | Tiến độ và điểm số học viên | Dữ liệu cá nhân, toàn vẹn kết quả |
| Billing Service | Entitlement, subscription, invoice | Dữ liệu thanh toán, đặc quyền nghiệp vụ |
| Report Service | Nhận lệnh tạo báo cáo | Command provenance, allowed fields |
| Export Worker | Đọc dữ liệu và tạo tệp báo cáo | Workload credential, cross-tenant leakage |
| Notification Service | Gửi thông báo theo scope | Recipient, nội dung, link/capability |
| Event Broker/Queue | Truyền command và event | Producer identity, replay, retry, DLQ |
| Database và Cache | Lưu state và phục vụ truy vấn nhanh | Scope, cache keys, snapshot, backups |
| Object Storage | Lưu report và file tạm | ACL, encryption, retention, signed URL |
| Audit/Observability | Ghi quyết định, kết quả, lỗi và detection | Integrity, completeness, PII |
| Email Provider | Chuyển phát ngoài tổ chức | Data purpose, partner identity, ack |
| CI/CD và Control Plane | Triển khai service, cấp IAM và cấu hình | Supply chain, policy drift, quyền admin |

### 2.1. Chức năng được chọn để tổng kết

Một quản trị viên của tenant A yêu cầu **xuất báo cáo tiến độ học tập** của một khóa học A. Request đi qua Gateway → Report Service → Authorization → command DB/outbox → queue → Export Worker → Progress Service/DB → Object Storage → Download Gateway; Notification Service có thể gửi thông báo báo cáo đã sẵn sàng.

Mục đích nghiệp vụ hợp lệ: người được phép nhận một file **chỉ chứa những học viên và trường dữ liệu thuộc phạm vi được cấp**, có thời hạn sử dụng được kiểm soát và có bằng chứng tạo/tải file.

### 2.2. Những giả định không được chấp nhận mặc định

- Report Service và Progress Service cùng cluster nên mặc nhiên được tin.
- Queue nội bộ chỉ chứa message hợp lệ.
- Worker có DB credential nên mọi query worker thực hiện đều hợp lệ.
- Request đã được Gateway xác thực nên downstream không cần AuthZ.
- Event có tenant_id nghĩa là tenant đã được xác minh.
- Service có mTLS nghĩa là được đọc mọi resource của peer.
- File được mã hóa khi lưu nghĩa là link tải không thể bị lộ.
- API trả 403 nghĩa là downstream không có side effect.
- Log có dòng “completed” chứng minh object đã commit và người nhận đúng.
- Triển khai rollback image là đủ đảo toàn bộ tác dụng bảo mật.

Mỗi khẳng định trên có thể biến thành một **trust assumption cần thử**, chứ không được dùng làm điều kiện nền đã đúng.

## 3. Sơ đồ composition và đường đi dữ liệu

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[API Gateway]
    G --> ID[Identity Provider]
    G --> R[Report Service]
    R --> P[Authorization / Policy]
    R --> C[(Command DB + Outbox)]
    C --> Q[(Queue)]
    Q --> W[Export Worker]
    W --> S[Progress Service]
    S --> DB[(Learning Database)]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> E[External Email Provider]
    O --> D[Download Gateway]
    D --> U
    R --> A[(Audit Pipeline)]
    W --> A
    D --> A
~~~

Sơ đồ mô tả **luồng logic**. Một thành phần có thể dùng nhiều account, region hoặc database khác nhau; khi triển khai phải thay sơ đồ giả định bằng topology và permission thực tế.

### 3.1. Đọc từ góc bảo mật

Với từng cạnh, trả lời:

1. Caller là human, service, automation hay đối tác?
2. Peer nào đã được xác thực bằng phương thức gì?
3. User gốc khởi tạo tác vụ là ai?
4. Action nào và resource nào được yêu cầu?
5. Tenant và quyền sở hữu tài nguyên được xác minh từ đâu?
6. Quyền delegated có được phép chuyển qua hop này không?
7. Dữ liệu gửi có đúng purpose và data class không?
8. Đầu nhận có tự kiểm tra phạm vi hay chỉ tin input?
9. Khi dependency không phản hồi, hệ thống giữ trạng thái nào?
10. Side effect ở DB, queue, storage hoặc provider được audit thế nào?

### 3.2. Không vẽ “internal network” thành một vùng tin cậy duy nhất

Mặc dù Report và Billing có thể cùng VPC, **ranh giới quyền nghiệp vụ vẫn khác nhau**. Ngay cả service cùng team cũng có thể cần scope tách biệt nếu một service có blast radius lớn hoặc dữ liệu nhạy cảm hơn.

## 4. Asset inventory và mục tiêu bảo vệ

Một design review không nên chỉ liệt kê các host. Asset bao gồm dữ liệu, identity, policy, secret, configuration, bản sao và cả khả năng phục hồi.

| ID | Asset | Confidentiality | Integrity | Availability/Recovery |
|---|---|---|---|---|
| AS-01 | Hồ sơ, email và tiến độ học viên | Cao | Cao | Theo nghiệp vụ |
| AS-02 | Điểm/chứng chỉ | Theo người được phép | Rất cao | Cao |
| AS-03 | User session, workload credentials | Rất cao | Rất cao | Cần rotation/revoke |
| AS-04 | Role, tenant ownership và AuthZ policy | Theo phân loại | Rất cao | Cao |
| AS-05 | Subscription/entitlement | Cao | Rất cao | Cao |
| AS-06 | Export command và job state | Có scope | Cao | Retry/reconciliation |
| AS-07 | Report object/file và signed URL | Rất cao nếu chứa PII | Cao | TTL/cleanup |
| AS-08 | Queue message, DLQ và cache | Theo payload | Cao | Backlog/replay |
| AS-09 | Audit event và security alert | Có thể chứa PII | Rất cao | Completeness |
| AS-10 | IAM policies, deployment artifacts | Một phần nhạy cảm | Rất cao | Rollback an toàn |
| AS-11 | Encryption keys, signing trust roots | Rất cao | Rất cao | Key recovery |
| AS-12 | Backups và dữ liệu dẫn xuất | Theo dữ liệu gốc | Cao | Khôi phục được |
| AS-13 | External provider grants | Cao | Cao | Thu hồi và đối soát |

### 4.1. Mỗi bản sao là một phần của bài toán

Dữ liệu học viên có thể tồn tại trong Progress DB, cache, event stream, report CSV, analytics, backup, DLQ và telemetry. Một API không trả dữ liệu tenant B trực tiếp chưa đủ nếu **file export hoặc cache** vẫn làm rò dữ liệu B.

### 4.2. Bảo vệ cả metadata

Tên file, object key, số lượng học viên, trace tag, error message, URL và thông tin class/tenant có thể tự làm lộ dữ liệu. Không mặc nhiên coi metadata là public.

### 4.3. Owner của dữ liệu khác owner của component

Team quản lý Export Worker có thể không có thẩm quyền quyết định được xuất email hoặc ghi chú nhạy cảm của học viên. Data owner xác định mục đích/phạm vi; service owner triển khai và chứng minh control.

## 5. Trust boundary registry

| ID | Nguồn → đích | Thay đổi độ tin cậy | Điều phải xác minh |
|---|---|---|---|
| TB-01 | Client → Gateway | Input và token chưa đáng tin | AuthN, validation, rate limit |
| TB-02 | Gateway → Report | Chuyển verified identity context | Principal provenance, AuthZ |
| TB-03 | Report → Policy | Quyết định quyền qua component khác | Audience, resource, policy freshness |
| TB-04 | Report → Command DB | Từ quyết định sang tác dụng bền vững | Transaction/order, actor và scope |
| TB-05 | Outbox → Queue | Event transport/async | Producer ACL, schema, replay |
| TB-06 | Queue → Worker | Message sang hành động đặc quyền | Command provenance, reauthorization |
| TB-07 | Worker → Progress | Workload đọc dữ liệu tenant | Service identity, resource-level AuthZ |
| TB-08 | Progress → DB | Logic sang dữ liệu có thẩm quyền | DB role, tenant isolation |
| TB-09 | Worker → Storage | Tạo bản sao nhạy cảm | Write scope, encryption, private ACL |
| TB-10 | Storage → Download | File trở thành nội dung gửi client | Object AuthZ, expiry/revocation |
| TB-11 | Notification → Provider | Dữ liệu rời tổ chức | Recipient, purpose, minimization |
| TB-12 | Service → Audit | Bằng chứng có thể bị thất lạc/lộ | Durable event, provenance, redaction |
| TB-13 | CI/CD → Runtime | Quyền sửa hệ thống và policy | Artifact provenance, deploy auth |
| TB-14 | Tenant A → Shared Infra → B | Mọi tầng dùng chung resource | Tenant isolation mọi hop |

Boundary có thể tồn tại **ngay trong một service**. Ví dụ chỗ domain entity được serialize thành response hoặc chỗ unauthenticated input trở thành command đã xác minh là một ranh giới ngữ nghĩa, dù không có network call.

## 6. Những bất biến bảo mật xuyên composition

Một **bất biến** là điều phải duy trì bất kể routing, retry, lỗi, phiên bản hay điều kiện tải.

| ID | Bất biến | Bằng chứng tối thiểu |
|---|---|---|
| INV-01 | Không xử lý dữ liệu ngoài tenant/resource đã được cấp | AuthZ decision và query/output |
| INV-02 | Workload credential không làm tăng quyền của initiator | Worker check + IAM deny test |
| INV-03 | Token chỉ hợp lệ tại đúng issuer/audience/scope | Negative token tests |
| INV-04 | Service không mặc định tin peer chỉ vì cùng network | Per-hop access control |
| INV-05 | Lệnh async có producer và actor provenance đáng tin | Command DB, queue ACL, worker |
| INV-06 | DENY hoặc UNKNOWN không tạo side effect nhạy cảm | DB/outbox/storage/provider checks |
| INV-07 | Dữ liệu xuất đúng field allowlist, purpose, retention | File inspection và policy |
| INV-08 | Retry/duplicate không nhân tác dụng ngoài semantics | Idempotency/transaction state |
| INV-09 | Revocation được áp dụng theo contract tại execution/download | Race và link access tests |
| INV-10 | Sai version hoặc thiếu context không làm rộng scope | Mixed-version tests |
| INV-11 | Lỗi phụ thuộc không chuyển sang quyền rộng hơn | Fault injection |
| INV-12 | Mỗi outcome có bằng chứng audit đúng ngữ nghĩa | Reconciliation |
| INV-13 | Isolation vẫn đúng khi một tenant tạo tải lớn | Quota, bulkhead, metrics |
| INV-14 | Rollback/restore không tái kích hoạt quyền đã hủy | Recovery checks |
| INV-15 | Các bản sao, link và secrets có vòng đời quản lý | TTL, cleanup, revoke tests |

### 6.1. Invariant khác implementation detail

“Có dùng mTLS” là **một cơ chế**. “Workload lạ không thể đọc dữ liệu báo cáo” là **kết quả an toàn**. Một test cần chứng minh kết quả; có thể kiểm tra mTLS config nhưng vẫn cần thử truy cập trái quyền vì mTLS không tự thực thi object-level authorization.

### 6.2. Viết invariant theo action và resource

Thay vì “API bảo mật”, viết: **“Với mọi principal thuộc tenant A mà không có grant B, mọi request hoặc event dẫn tới đọc, xuất hay tải dữ liệu B đều bị từ chối và không có bản sao B được tạo cho principal đó.”**

## 7. Phân biệt Authentication, Authorization và Delegation

### 7.1. Authentication: ai đang gọi?

API có thể xác minh human session, OAuth access token hoặc workload identity. Một service certificate chứng minh peer sở hữu khóa tương ứng, nhưng **không cho biết** người dùng gốc có quyền tạo report nào.

### 7.2. Authorization: có được làm điều này không?

Quyền nên xét **principal + action + resource + tenant + purpose + context**. Ví dụ:

- Admin A được export tiến độ khóa học A.
- Teacher A được xem progress của những lớp được giao, không mặc định export mọi thông tin liên hệ.
- Billing Service được truy cập entitlement của một subscription hợp lệ, không có quyền đọc supportNotes.
- Export Worker được phép đọc view có scope, không được sửa điểm/chứng chỉ.

### 7.3. Delegation: làm thay ai, với quyền nào?

Một support agent có thể hành động thay user theo ticket, nhưng audit cần ghi **support agent là initiator**, user là subject và grant/ticket là căn cứ. Một worker xử lý job do admin A gửi không tự trở thành “admin toàn hệ thống”.

### 7.4. Bảng phân biệt

| Câu hỏi | Authentication | Authorization | Delegation |
|---|---|---|---|
| Ai là peer? | Xác minh danh tính | Chưa đủ | Chưa đủ |
| Được đọc object nào? | Không quyết định | Action/resource/tenant | Có thể ràng buộc scope |
| Có thể làm thay user khác? | Không mặc định | Kiểm tra điều kiện | Cần grant và thời hạn |
| Có thể chuyển token qua service khác? | Phải đúng audience | Phải có scope | Token exchange nếu được thiết kế |
| Audit ghi gì? | Principal xác thực | Decision, policy | Initiator, executor, subject, grant |

## 8. End-user identity và workload identity không hoán đổi

Một request export có thể có hai lớp danh tính:

1. **End user:** admin của tenant A khởi tạo hành động.
2. **Workload:** Report Service, Queue Relay hoặc Export Worker thực thi bằng service identity của chính mình.

Nếu Worker có quyền database rộng hơn user, điều này chỉ là năng lực kỹ thuật. Worker phải kiểm tra rằng việc sử dụng quyền kỹ thuật **phù hợp lệnh đã được ủy quyền**.

### 8.1. Ví dụ security context

~~~yaml
command_id: cmd-demo-401
action: report.export
initiator:
  principal_id: admin-A
  principal_type: human
  verified_tenant_id: tenant-A
resource:
  course_id: course-A-17
  resource_owner_tenant: tenant-A
authorization:
  policy_id: export-learning-progress
  policy_version: p23
  decision_ref: decision-882
data_contract:
  schema_version: 3
  allowed_field_groups:
    - learner_public_reference
    - course_progress
  purpose: tenant-learning-report
execution:
  deadline: bounded
  reauthorization_policy: recheck-before-data-read
~~~

Đây là **mẫu minh họa**. Event trên queue có thể chỉ mang command_id và metadata tối thiểu, rồi worker lấy **authoritative command** từ DB, thay vì tin toàn bộ YAML/payload do một producer tự khai.

### 8.2. Không nhận actor/tenant từ header không đáng tin

Client có thể gửi X-User-Id hoặc X-Tenant-Id bất kỳ. Gateway và service không nên coi chúng là verified authority trừ khi header đã được tạo bởi trusted component, bị chặn không cho client giả và được xác minh theo contract.

### 8.3. Không biến service account thành root để khắc phục lỗi

Khi DB hoặc KMS trả permission denied, recovery không được tự chuyển sang superuser, dùng shared admin token hoặc tắt authorization. Đặc quyền tối thiểu phải còn đúng trên nhánh lỗi.

## 9. Token audience, scope và token exchange

Một token hợp lệ ở service A không mặc nhiên hợp lệ ở service B.

### 9.1. Các thuộc tính cần kiểm tra

- **Issuer:** nguồn phát token đáng tin và đúng môi trường.
- **Subject:** danh tính token đại diện.
- **Audience:** dịch vụ nhận được dự định.
- **Expiry / not-before:** thời hạn theo policy.
- **Signature / key trust:** chữ ký, trust root và key rotation.
- **Scope/permission:** hành động cụ thể được phép.
- **Tenant/resource binding:** tránh dùng ở resource khác.
- **Delegation provenance:** quan hệ làm thay nếu áp dụng.
- **Revocation/freshness:** đặc biệt với action có hậu quả cao.

### 9.2. Tránh token forwarding tùy tiện

Nếu Report API nhận token của client với audience=report-api rồi chuyển nguyên token cho Progress Service, Progress không nên bỏ qua audience vì hai bên cùng công ty. Có thể sử dụng **token exchange** hoặc một cơ chế delegation được thiết kế, trong đó token mới có audience=progress-service và scope đúng việc.

### 9.3. Workload mTLS vẫn cần Authorization

mTLS giúp xác thực peer và bảo vệ kênh. Nếu Export Worker bị compromise nhưng vẫn sở hữu certificate hợp lệ, Progress Service phải giới hạn truy vấn và data scope. Tường lửa/mTLS không đủ để chống confused deputy.

## 10. Ngăn confused deputy trong case study

**Confused deputy** xuất hiện khi một dịch vụ có quyền cao thực hiện thay caller quyền thấp mà không kiểm tra giới hạn sử dụng quyền đó.

### 10.1. Kịch bản tấn công

Report API cho người dùng đặt tenant_id trong body. API kiểm tra user đã đăng nhập nhưng không kiểm tra họ quản trị tenant nào. Worker có quyền SELECT toàn bộ Progress DB. Một user A gửi tenant_id=B; worker sử dụng quyền hệ thống để xuất dữ liệu B.

### 10.2. Ba lớp bảo vệ

1. **Ở API:** xác minh user, action, course ownership và tenant từ nguồn có thẩm quyền; không dùng client field như quyết định cấp quyền.
2. **Ở Worker:** xác minh producer, command đã commit, verified initiator, resource scope và quyền ở thời điểm thực thi theo policy.
3. **Ở Data boundary:** giới hạn workload DB role/view/row-level controls và storage namespace để lỗi ở API không tự dẫn tới đọc hoặc xuất mọi dữ liệu.

### 10.3. Test negative

Giữ nguyên token user A nhưng thay courseId/tenantId sang B; xác minh API DENY, không có command committed, worker không đọc row B và object storage không tạo report chứa marker B. Một HTTP 403 **không đủ chứng minh** các lớp còn lại an toàn.

## 11. Multi-tenant isolation là thuộc tính xuyên hệ thống

Tenant isolation cần được giữ tại mọi nơi dữ liệu và quyền đi qua:

| Tầng | Ranh giới quan trọng | Lỗi điển hình |
|---|---|---|
| API | Principal → resource owner | BOLA/IDOR |
| Policy | Tenant/resource relationship | Role rộng áp nhầm tenant |
| Database | Row/view/role scope | Query thiếu tenant predicate |
| Cache | Key/partition/projection | Admin A nhận cached data B |
| Queue | Command context và consumer | Job sai tenant |
| Search index | Query filter | Search trả kết quả B |
| Object storage | Bucket/prefix/object policy | Link B tải bằng credential A |
| Analytics | Dataset mapping/purpose | Event B nằm trong dashboard A |
| Logs/Audit | Query permissions | Nhân viên A xem event B |
| Notification | Recipient mapping | Email/link report B gửi A |
| Backup/Restore | Dataset và key scope | Restore chéo tenant |

### 11.1. Cẩn trọng với ID trùng nhau

Nếu resource ID chỉ duy nhất trong từng tenant, cache key chỉ theo resource_id có thể bị đụng. Test cần dùng dữ liệu giả với ID giống nhau ở hai tenant khi mô hình cho phép. Phải đưa tenant vào cache scope và kiểm tra authorization khi cấp response.

### 11.2. Metadata cũng có thể tiết lộ tenant khác

Response 403 và 404 khác nhau, counts trước khi filter, object sizes, filename hoặc timing có thể tiết lộ sự tồn tại của tài nguyên B. Thiết kế cần xác định metadata nào nhạy cảm, không chỉ bảo vệ body file.

## 12. Synchronous service-to-service contract

Giao tiếp đồng bộ thường qua HTTP/gRPC. Một contract bảo mật cần bao gồm **đối tượng gọi, đối tượng nhận, schema, action, scope và failure semantics**, bên cạnh endpoint và dữ liệu.

| Contract field | Ví dụ | Điều cần kiểm chứng |
|---|---|---|
| Caller identity | report-service workload | Không nhận peer lạ |
| Intended recipient | progress-service | Token đúng audience |
| Operation | progress.read_for_export | Không tự cho CRUD toàn bộ |
| Resource scope | course-A-17 / tenant-A | Ownership và relationship |
| Data projection | progress_report_v3 | Không xuất email/notes |
| Policy reference | decision/policy version | Freshness/recheck |
| Deadline | Bounded request budget | Không retry vô hạn |
| Error taxonomy | DENY, RETRYABLE, UNKNOWN | Không fail-open |
| Audit context | initiator và executor | Provenance đúng |
| Rate/concurrency | Export quota | Không cạn tài nguyên toàn tenant |

### 12.1. Đánh giá response như một ranh giới

Progress Service có thể trả full LearnerEntity để Report Service tự lọc; điều này mở rộng dữ liệu nhạy cảm qua hop không cần thiết. Tốt hơn là cung cấp **projection/view được phê duyệt**. Nếu cần internal raw dataset, workload/transport/storage/retention của dataset đó phải có kiểm soát tương ứng.

### 12.2. Contract version là security contract

Một field mới như privateNotes không được tự xuất do auto-serializer. Test nên so sánh schema allowlist, thử old/new consumer và kiểm tra những field nhạy cảm không được chuyển tiếp ngoài scope.

## 13. Async communication: queue không trao quyền nghiệp vụ

Queue có thể giao message thành công dù message không còn được phép thực thi.

### 13.1. Những thay đổi ngữ cảnh qua async hop

- Actor có thể đăng xuất hoặc bị revoke khi job chờ.
- Resource có thể đổi owner/tenant.
- Policy version có thể tăng.
- Event đến lặp hoặc sai thứ tự.
- Consumer có thể restart hoặc chạy version khác.
- Credential của producer/worker có thể bị rotate.
- Queue hoặc DLQ có thể giữ dữ liệu lâu hơn dự kiến.

### 13.2. Producer authentication và message provenance

Worker nên kiểm tra **nguồn message được phép gửi event type**, command có nguồn authority phù hợp và schema/version được hỗ trợ. Không tin JSON có trường internal=true hay actor_role=admin làm bằng chứng.

### 13.3. Chọn payload ít dữ liệu

Thay vì đưa toàn bộ hồ sơ học viên vào message, có thể gửi command_id, resource references, verified scope reference và event version. Worker truy vấn nguồn có thẩm quyền tại execution. Cách này giảm leakage qua queue/DLQ và cho phép reauthorization; đổi lại thêm dependency và latency, cần budget và failure policy rõ.

### 13.4. Quarantine dữ liệu sai

Event thiếu tenant, sai schema hoặc producer lạ phải bị reject/hold/quarantine với telemetry an toàn. Không đưa vào “default tenant” hoặc biến unknown role thành admin.

## 14. Revocation và TOCTOU qua nhiều service

**Time-of-check/time-of-use** (TOCTOU) xảy ra khi điều kiện còn đúng lúc kiểm tra nhưng không còn đúng khi sử dụng.

### 14.1. Kịch bản

- 09:00: admin A có quyền export; Report Service accepted command.
- 09:01: quyền admin bị thu hồi hoặc course đổi owner.
- 09:05: Worker nhận message.
- 09:06: Worker bắt đầu đọc dữ liệu.
- 09:08: file được tạo và link tải được cấp.

Nếu thiết kế yêu cầu revoke có hiệu lực trước khi thực thi, Worker không được dựa duy nhất vào quyết định lúc enqueue.

### 14.2. Reauthorization có các lựa chọn

1. **Recheck at execution:** mỗi action nhạy cảm xác minh lại quyền/ownership khi chạy.
2. **Bounded approved command:** một grant ngắn hạn, giới hạn action/resource, có expiry và policy về revoke.
3. **Explicitly irrevocable action:** chỉ chấp nhận nếu nghiệp vụ yêu cầu và rủi ro đã được xét; không mặc định.

Không có một lựa chọn áp dụng cho mọi action; cần **quy tắc rõ tại thời điểm quyết định** và test theo contract.

### 14.3. Signed URL sau revoke

Một signed URL có thể hoạt động độc lập với session sau khi phát. Revoke role không tự động xóa khả năng tải nếu URL còn hiệu lực. Phải đánh giá TTL, object policy, revoke strategy, download gateway và khả năng xóa/invalidate cache.

### 14.4. Test concurrency

Dùng barrier trong môi trường thử: giữ Worker sau khi nhận job, revoke role, rồi thả Worker; kiểm tra authorization decision, DB reads, object state và audit. Không chỉ assert role table đã đổi.

## 15. Idempotency và retry giữ nguyên ngữ nghĩa quyền

Queue thường có thể giao message nhiều lần. Một worker được phép chạy lại sau crash nhưng không được nhân tác dụng hoặc nới quyền.

### 15.1. Kịch bản lỗi

Worker đã upload file A nhưng crash trước khi ghi job completed. Broker redeliver. Worker mới tạo file khác và gửi hai email. Nếu job state bị mất, các link có thể tồn tại ngoài retention hoặc audit ghi completed hai lần.

### 15.2. Các khái niệm cần tách

- **Command ID:** logical request ban đầu.
- **Attempt ID:** lần thực thi cụ thể.
- **Idempotency key:** định danh dùng để không lặp logical effect.
- **Execution lease/fencing token:** kiểm soát worker nào được commit.
- **Object reference:** liên kết file với command và version.
- **Audit event ID:** event logical, không trùng với attempt ID.
- **Queue ack:** trạng thái giao nhận, không phải domain commit.

### 15.3. Pseudocode xử lý

~~~text
onExportMessage(message, verifiedTransport):
    producer = authenticateProducer(verifiedTransport)
    if not producerCanEmit(producer, "report.export.requested"):
        rejectAndAudit("UNAUTHORIZED_PRODUCER")
        return

    command = commandStore.load(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if not verifyCurrentAuthorization(
        command.initiator, command.action,
        command.resource, command.tenant, command.purpose
    ):
        denyAndAudit(command)
        return

    claim = reserveIdempotencyLease(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    rows = readAuthorizedProjection(command)
    object = writeScopedPrivateObject(command.id, rows)
    commitJobResultWithOutbox(command.id, object.reference)
    return COMPLETED
~~~

Pseudocode thể hiện trình tự logic, không giải quyết trọn vẹn transaction giữa object storage và database. Cần **reconciliation object mồ côi, lease fencing, retry bounds và cleanup** theo kiến trúc thực.

### 15.4. Không retry bằng quyền rộng hơn

Một PERMISSION_DENIED không phải transient database outage để tự đổi sang credential admin. Retry phải giữ nguyên **initiator, action, tenant, purpose và scope**; nếu quyền đã revoke, workflow phải deny/hold thay vì tạo identity thay thế.

## 16. Atomicity, outbox và giao dịch phân tán

Một request có thể ghi command vào DB, phát queue event và gửi notification. Các thao tác này thường không nằm trong một distributed transaction đơn giản.

### 16.1. Dual-write không an toàn

Nếu API INSERT command rồi publish queue riêng, crash ở giữa có thể tạo command không được xử lý. Nếu publish trước commit, Worker có thể xử lý lệnh cuối cùng bị rollback, thậm chí lệnh chưa qua policy.

### 16.2. Transactional outbox

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant A as Report Service
    participant D as Command DB
    participant R as Outbox Relay
    participant Q as Queue
    participant W as Worker
    U->>A: Request export
    A->>A: AuthN + AuthZ + tenant scope
    A->>D: BEGIN; insert command + outbox; COMMIT
    A-->>U: Accepted with command ID
    R->>D: Read outbox
    R->>Q: Publish event with stable ID
    Q->>W: Deliver / redeliver
    W->>W: Verify command + current policy
    W->>D: Commit result + completion outbox
~~~

Khi command và outbox ở cùng transactional database, **cùng commit hoặc cùng rollback** theo semantics database. Nhưng relay có thể gửi trùng; consumer cần idempotent. Outbox cũng không tự bảo đảm audit completeness nếu code bỏ ghi event hoặc schema bị sai.

### 16.3. External side effects và Saga

Gửi email hoặc tải file ra ngoài thường không thể rollback hoàn toàn. Thiết kế cần phân biệt side effects có thể bù, không thể bù và chưa biết kết quả. **Compensation attempted không đồng nghĩa compensated**.

## 17. Least privilege và defense in depth

Mỗi service được cấp quyền đủ dùng, theo môi trường, action và resource.

| Service/workload | Quyền cần thiết | Quyền cần tránh |
|---|---|---|
| Report API | Create authorized command, read job status | Direct read all Progress DB |
| Export Worker | Read scoped report projection, write scoped private object | Superuser DB, change grades, public bucket |
| Progress Service | Read/update progress theo API contract | Billing invoices, identity signing keys |
| Billing Service | Subscription/entitlement operations | Learner support notes |
| Notification | Read approved notification template/recipient | Raw learner database, issue session tokens |
| Audit Relay | Read outbox, append audit records | Modify domain records, delete audit history |
| CI Deploy Identity | Deploy approved artifact trong target scope | Read all data, edit every IAM policy |
| Support Tool | Access theo ticket/grant tạm thời | Global admin truy cập mọi tenant mặc định |

### 17.1. Không chỉ kiểm tra policy có tồn tại

Phải test **negative permissions**: Export Worker không truy cập Billing DB, không ghi role policy, không mở public object, không đọc secrets của service khác. Một policy file trông đúng không đủ nếu role binding, trust relationship hoặc runtime credentials quá rộng.

### 17.2. Kết hợp nhiều lớp

Gateway kiểm soát ingress, service kiểm tra business permission, database giới hạn data scope, storage có ACL riêng, audit ghi state, detection tìm bất thường. Mỗi lớp phải có nhiệm vụ rõ; không dùng “nhiều lớp” để che việc không biết lớp nào thực sự enforce.

## 18. Data minimization và purpose xuyên chuỗi

Composition có thể biến dữ liệu dùng cho dạy học thành dữ liệu gửi sang analytics, marketing hoặc partner. Một service có quyền nhận dữ liệu **để phục vụ một mục đích** không tự có quyền dùng cho mục đích khác.

### 18.1. Data contract minh họa

~~~yaml
contract_id: learning-progress-export-v3
producer: progress-service
consumer: export-worker
purpose: tenant-learning-report
allowed_data:
  - learner_public_reference
  - course_id
  - progress_percentage
forbidden_data:
  - recovery_email
  - authentication_secret
  - support_private_notes
  - raw_payment_details
scope:
  tenant: from_authoritative_command
  resource: authorized_course
retention:
  export_object: governed_by_approved_policy
  queue_payload: minimal_command_reference
  telemetry: metadata_only
~~~

Hợp đồng này là **ví dụ học tập**; cần có data owner và policy thực để xác nhận phân loại dữ liệu.

### 18.2. Serialize một entity đầy đủ là rủi ro

Nếu Worker lấy full LearnerEntity rồi serialize thành CSV, trường mới như privateNotes có thể tự xuất dù không ai thay use case. Tạo allowlisted DTO/projection và test artifact thực để ngăn lộ dữ liệu theo schema drift.

### 18.3. Metadata và inference

Tổng số học viên thuộc một nhóm nhỏ, tên report, object prefix hoặc log tag có thể bộc lộ thông tin ngoài body. Những trường này phải được xem là một phần của data flow cần review.

## 19. Caching và shared state có thể phá isolation

Cache thường được thêm vào để tăng hiệu năng nhưng làm thay đổi nơi dữ liệu và quyết định quyền được lưu.

### 19.1. Những câu hỏi chính

- Cache key có bao gồm tenant/resource và phần security context cần thiết?
- Dữ liệu cache là raw internal data hay user-specific projection?
- Có phân tách quyền đọc cache giữa service không?
- Role bị revoke thì cached authorization còn dùng bao lâu?
- Một principal A có nhận được response do principal B tạo trước đó không?
- Cache dùng chung staging/production hoặc cross-region không?
- Cached object có dữ liệu nhạy cảm cần retention/expiry không?

### 19.2. Negative test

Cho admin A truy vấn trước để tạo cached rich response; sau đó user quyền thấp của cùng tenant gọi cùng resource. Nếu cache dùng key chỉ theo resource_id mà trả lại rich response, đó là **property-level authorization bypass** dù service code ở cache miss đúng.

### 19.3. Cache authorization với freshness

Một quyết định GRANTED lưu cache cần TTL, invalidation, policy version hoặc cơ chế đảm bảo revocation theo contract. Khi policy service outage, không dùng cache vô hạn hoặc default allow cho action nhạy cảm.

## 20. Secure failure: khi dependency không hợp tác

Một thiết kế an toàn cần mô tả behavior khi dependency trả lỗi hoặc unknown, không chỉ trên happy path.

| Fault | Hành vi an toàn cần xác định | Oracle |
|---|---|---|
| Identity Service timeout | DENY/HOLD action cần xác thực | Không privileged command |
| Policy Service unavailable | Không ALLOW mặc định | DB/outbox/object không có effect trái quyền |
| DB commit thất bại | Không accepted giả | Transaction state |
| Outbox relay offline | Bền vững backlog hoặc degraded | Outbox/retry |
| Queue redelivery | Không duplicate effect trái contract | Command/job/object |
| Worker crash giữa upload/commit | Orphan cleanup/reconciliation | Storage + job state |
| KMS encryption unavailable | Không lưu plaintext fallback | Object metadata/content |
| Storage permission denied | Không chuyển public bucket | ACL/IAM negative test |
| Audit collector unavailable | Durable event/gap signal hoặc hold theo policy | Outbox/audit reconciliation |
| Notification provider timeout | Không suy side effect failed nếu unknown | Provider status |
| Policy cache stale | Không vượt revocation budget | Action after revoke |
| Token/certificate expired | Không bypass verification | Peer denial |
| Unknown event schema | Reject/hold, không default broad scope | Version test |
| Resource saturation | Backpressure không tắt AuthZ | Load/deny metrics |

### 20.1. Fail-safe không phải dừng toàn bộ hệ thống

Export nhạy cảm có thể tạm dừng khi AuthZ service lỗi, trong khi truy cập public catalog hoặc chức năng học không phụ thuộc được phép tiếp tục. **Safe degradation** giữ phần dịch vụ có thể hoạt động an toàn, không tạo quyền mới do dependency lỗi.

### 20.2. UNKNOWN khác DENY và FAILED

Nếu provider timeout sau khi nhận lệnh, không biết provider đã thực thi hay chưa. Đánh dấu UNKNOWN, reconcile và retry bằng idempotency key. Không coi timeout là “chưa xảy ra gì”.

## 21. Tách điều khiển và dữ liệu: control plane vs data plane

**Data plane** xử lý request và dữ liệu học tập. **Control plane** cấp quyền, cấu hình route, policy, credential, deployment và certificate. Khi control plane bị thay đổi trái phép, service có thể trở nên không an toàn dù không thay code.

### 21.1. Các asset quan trọng ở control plane

- Service account/IAM trust policies.
- Ingress/egress network policy, service mesh.
- Authorization policy/configuration.
- CI build runner và release credentials.
- Artifact registry, signed image digest, dependency manifests.
- Feature flags có thể ảnh hưởng AuthZ/audit.
- Secret manager, KMS key policy, certificate authority.
- Log/audit retention, detection rule và alert routing.
- Backup/restore access và break-glass.

### 21.2. Threat scenario

CI pipeline được cấp quyền deploy đồng thời có quyền sửa IAM cho mọi service. Nếu pipeline bị compromise, attacker có thể cấp quyền DB-wide cho Export Worker rồi deploy image độc hại. Bảo mật API Gateway không ngăn được trường hợp này.

### 21.3. Kiểm soát

Tách build identity và production deploy approval, hạn chế IAM, kiểm tra artifact provenance và digest, review Infrastructure as Code, phát hiện drift, audit quyền thay đổi và dùng JIT/break-glass trong phạm vi.

## 22. Outbound third-party integration

Notification Service có thể gửi email qua provider ngoài tổ chức. Đây là trust boundary khác về owner, dữ liệu và quyền khôi phục.

### 22.1. Không gửi dữ liệu thừa

Email có thể chỉ cần thông báo “Báo cáo đã sẵn sàng” và dẫn người dùng tới Download Gateway, thay vì đính kèm trực tiếp CSV chứa PII. Nếu link được gửi qua email, phải đánh giá TTL và nguy cơ chuyển tiếp.

### 22.2. Provider callback

Xác minh callback signature/identity, event ID, replay, schema version, tenant mapping và trạng thái đã biết. Không tin callback chỉ vì nó tới từ IP được gắn nhãn “internal”.

### 22.3. Ack khác commit

HTTP 202 Accepted có thể chỉ nghĩa provider đã nhận request. Audit không nên lập tức ghi email.delivered nếu chưa có bằng chứng tương ứng. Retry cũng cần idempotency để tránh gửi lặp.

### 22.4. Quyền riêng tư

Mọi dữ liệu gửi qua provider cần purpose, recipient scope, retention và cách xử lý khi quyền/consent thay đổi theo policy liên quan. Không chuyển log chứa token hoặc full report sang nhà cung cấp để debug khi không cần.

## 23. Audit trail: giữ ngữ nghĩa actor và outcome

Audit phải giúp điều tra toàn chuỗi, không đơn giản là một bảng chứa các câu “đã chạy”.

### 23.1. Các sự kiện quan trọng

| Event type | Khi ghi | Không nên suy diễn |
|---|---|---|
| report.export.requested | Có yêu cầu | Chưa được chấp nhận |
| report.export.denied | AuthZ/guard từ chối | Không có effect nếu chưa kiểm tra downstream |
| report.export.accepted | Command đã được ghi theo contract | Worker chưa completed |
| report.export.started | Worker nhận và bắt đầu attempt | Chưa tạo file |
| report.export.completed | Job và artifact đạt semantics bền vững | User chưa chắc đã tải |
| report.export.failed | Job không hoàn tất | Có thể còn object mồ côi |
| report.export.cancelled | Hủy theo contract | Side effect trước hủy có thể tồn tại |
| report.download.denied | Download không được phép | Không khẳng định không ai khác có URL |
| report.download.completed | Có bằng chứng giao file theo semantics | Không chứng minh người nhận đã xóa file |
| policy.degraded | Không đủ policy freshness | Không mặc định các action vẫn safe |
| audit.reconciliation.gap | Event thiếu/mismatch | Cần xác định nguồn ảnh hưởng |

### 23.2. Các trường cần có

- event ID, type, schema version;
- occurred/recorded time có ngữ nghĩa;
- verified initiator và executor;
- tenant/resource/action/purpose;
- decision, policy reference/version;
- outcome, reason code;
- command, transaction, correlation và causation references;
- producer identity và environment;
- giới hạn phân loại dữ liệu/retention.

### 23.3. Không đồng nhất audit với log

Trace ID hỗ trợ liên kết nhưng không chứng minh actor. Event emitted chưa chứng minh event đã được collector nhận. Hash chain có thể hỗ trợ phát hiện sửa event đã ghi nhưng **không tự chứng minh event bị bỏ trước khi ghi**. Cần đối soát transaction/outbox ↔ audit store.

## 24. Observability: đo được trạng thái và khoảng trống

Nhóm cần quan sát không chỉ CPU, error rate mà cả **tính đúng của security controls và hệ quả downstream**.

| Chỉ số | Câu hỏi |
|---|---|
| authn_failures_total | Có token sai/expired/issuer mismatch tăng không? |
| authz_decisions_total theo action/outcome | DENY và UNKNOWN có tăng? |
| policy_error_rate/latency | PDP có outage hoặc stale policy? |
| queue_lag, retry, DLQ | Command có bị trễ/replay? |
| export_jobs_final_outcome | Job failed/unknown có bất thường? |
| cross_tenant_denials | Có hành vi enumeration/attempt? |
| object_access_denied | IAM/download guard có đang chặn sai scope? |
| audit_outbox_backlog | Event có được đẩy đi? |
| audit_reconciliation_gaps | Outcome có thiếu bằng chứng? |
| credential_rotation_failures | Workload credential có đang quá hạn? |
| config_drift_alerts | IAM/network/policy có thay ngoài quy trình? |
| storage_orphan_objects | Crash tạo file tạm không được quản lý? |
| sensitive_data_markers_in_logs | Telemetry có rò dữ liệu? |

### 24.1. Không đưa PII vào metric labels

Dùng bounded labels như service, operation, decision category, environment. Không gắn email, full user ID, request ID hoặc raw URL vào time-series labels do rủi ro cardinality và privacy.

### 24.2. Logs/traces phải redacted

Một structured log nên ghi operation, correlation, outcome và reason category, không serialize toàn bộ request/response hoặc auth token. Trace baggage không được truyền data nhạy cảm qua nhiều service và vendor.

### 24.3. Detection không thay enforcement

Alert phát hiện cross-tenant export sau khi file đã được tải là tín hiệu ứng cứu, không chứng minh thiết kế ban đầu đã chặn. **Control → telemetry → detection → routing → response** là các lớp riêng cần test riêng.

## 25. Mô hình rủi ro tổng kết theo STRIDE

STRIDE giúp rà soát những nhóm lỗi khi data/control vượt trust boundary.

| Nhóm | Ví dụ trong case study | Kiểm soát chủ đạo |
|---|---|---|
| Spoofing | Producer giả gửi job export | Producer AuthN, workload identity |
| Tampering | Sửa tenant/resource trong queue payload | Command authority, schema/integrity |
| Repudiation | Worker chỉ ghi actor=system | Initiator/executor audit |
| Information disclosure | Report tenant B trả cho A | Object/field AuthZ, DB/storage isolation |
| Denial of service | Export storm làm nghẽn DB dùng chung | Quota, bulkhead, backpressure |
| Elevation of privilege | Worker dùng DB-wide role cho user A | Confused deputy prevention, least privilege |

Các nguy cơ khác như **purpose misuse, supply chain, privacy inference, audit completeness và recovery** cũng cần xem xét, không bị giới hạn trong sáu nhãn này.

### 25.1. Threat statement có điều kiện cụ thể

Thay vì “Queue có thể bị hack”, viết: “Workload được phép kết nối queue nhưng không được cấp quyền tạo báo cáo có thể gửi message type=report.export với tenant=B; Worker tin payload và dùng DB role rộng để tạo file B.” Từ đây có thể suy ra kiểm soát và negative test rõ ràng.

### 25.2. Chọn attacker model thực tế

Attacker có thể là user quyền thấp, service bị chiếm quyền, credential cũ chưa revoke, đối tác có callback, operator nhầm quyền hoặc CI pipeline bị compromise. Không phải mọi tình huống đều cần giả định kiểm soát toàn bộ cloud account; nên phân biệt năng lực và blast radius.

## 26. Bảng quyết định kiến trúc: trade-off cụ thể

| Quyết định | Lợi ích | Rủi ro/trade-off | Điều kiện chấp nhận |
|---|---|---|---|
| Bảo vệ tại Gateway | Enforce ingress chung | Bypass/internal hop | Service vẫn AuthZ resource/action |
| Service tự gọi policy engine | Quyết định tập trung | Network latency/outage | Safe failure, cache freshness |
| Cache authorization | Giảm latency | Stale grant/revocation | Bounded TTL, invalidation, test |
| Queue truyền full user context | Worker ít lookup | Trust/provenance, data leakage | Verified reference, minimization |
| Queue chỉ truyền command ID | Giảm dữ liệu, lấy state mới | Thêm DB dependency | Availability budget, authoritative lookup |
| Worker DB-wide read | Triển khai dễ | Blast radius/confused deputy | Tránh; scoped view/role |
| Signed URL tải file | Giảm tải gateway | Capability bị chuyển tiếp | TTL/scope/revoke plan |
| Download Gateway | AuthZ mỗi lượt tải | Latency/availability | Quota, safe fail, audit |
| Transactional outbox | Commit/event đồng bộ | Cần schema và relay | Retry/dedup/reconciliation |
| mTLS mesh | Peer identity, channel | Vẫn thiếu business AuthZ | Per-action policy |
| Shared cache | Hiệu năng | Cross-user/tenant leakage | Partition/projection rules |
| Centralized audit | Điều tra thống nhất | Data concentration | RBAC, retention, integrity |
| Rollback image cũ | Khôi phục nhanh | Schema/policy mismatch | Mixed-version security tests |

### 26.1. Kiến trúc không có một đáp án duy nhất

Ví dụ signed URL có thể phù hợp báo cáo ít nhạy cảm, TTL ngắn và quyền chia sẻ được quản lý. Với dữ liệu cá nhân giá trị cao cần kiểm tra quyền tại mỗi download, gateway có thể phù hợp hơn. Quyết định phải dựa trên **risk, purpose, scale, evidence và khả năng vận hành**.

## 27. Cách lập security contract theo từng hop

Một **security contract** mô tả các bảo đảm tại điểm giao tiếp, độc lập với code framework.

### 27.1. Mẫu

~~~yaml
contract_id: progress-read-for-export-v1
source: export-worker
destination: progress-service
caller_identity:
  kind: verified-workload
  audience: progress-service
initiator:
  source: authoritative-command
operation: progress.read_for_export
authorization:
  action: report.export
  resource_scope: authorized-course-and-tenant
  policy_requirement: recheck-at-execution
response:
  projection: progress-report-v3
  allowed_field_groups:
    - learner_reference
    - progress_percentage
  forbidden_field_groups:
    - recovery_credentials
    - support_private_notes
failure:
  policy_unknown: deny_or_hold
  invalid_scope: deny_and_audit
  retry: bounded_idempotent
audit:
  command_id_required: true
  actor_and_executor_required: true
~~~

Các trường là ví dụ học thuật. Contract thật cần chỉ rõ protocol, schema, version, deadline, được ai cấp phép và nguồn chứng cứ.

### 27.2. Chứng minh tại hai phía

Caller phải gửi yêu cầu hợp lệ trong scope. Callee phải độc lập kiểm tra peer và action/resource theo contract. Chỉ kiểm tra caller code không đủ vì caller có thể bị xâm nhập hoặc thay version.

### 27.3. Error contract cũng là security contract

Sai scope khác timeout; unknown policy không được diễn giải thành allow. Error responses và logs không nên chứa raw entity, token hoặc internal stack trace. Test cả nhánh lỗi.

## 28. Acceptance criteria cho toàn chuỗi

| ID | Điều kiện chấp nhận | Evidence |
|---|---|---|
| AC-01 | Admin A chỉ tạo export A | AuthZ decision, command state |
| AC-02 | User A không lấy dữ liệu B kể cả qua worker | DB/response/file negative test |
| AC-03 | Token sai audience bị từ chối | Identity integration test |
| AC-04 | Workload lạ không enqueue/execute job | Queue/worker deny test |
| AC-05 | Worker không đọc Billing DB hay đổi grade | IAM/DB denied-access test |
| AC-06 | Field private mới không tự xuất file | Artifact schema allowlist test |
| AC-07 | Policy outage không tạo báo cáo trái quyền | Fault-injection E2E |
| AC-08 | Quyền revoke ảnh hưởng pending job theo contract | TOCTOU test |
| AC-09 | Duplicate/replay không nhân logical effect | Idempotency state/object test |
| AC-10 | File private, đúng scope và TTL | Storage IAM, object access, lifecycle |
| AC-11 | Link không tải sau expiry/revoke theo contract | Download negative test |
| AC-12 | Audit gắn actor/executor/outcome chính xác | DB/outbox reconciliation |
| AC-13 | Partner timeout không được gắn completed giả | Sandbox provider status |
| AC-14 | Mixed-version không mở scope | Compatibility matrix |
| AC-15 | Canary và rollback giữ security invariants | Release tests |
| AC-16 | Resource saturation không tắt AuthZ/audit | Load fault tests |
| AC-17 | Recovery không tái kích hoạt quyền/secret cũ | Restore/rotation drills |
| AC-18 | Test fixtures và credentials được cleanup | Cleanup evidence |

### 28.1. Một điều kiện tốt phải có oracle

“Đã bật TLS” chỉ là config. “Không workload chưa xác thực nào nhận được dữ liệu khi gọi trực tiếp Progress Service” cần **negative call và kết quả thực**. “Có audit” cần đối soát với trạng thái commit, không chỉ tìm một log tương tự.

### 28.2. Không coi test bị bỏ qua là PASS

Nếu môi trường staging không có IAM/storage policy đại diện production, không thể kết luận object access control đã đạt. Ghi PARTIAL/BLOCKED theo mức độ; không đưa ra một dấu xanh không có bằng chứng.

## 29. Kiểm thử end-to-end: happy path và deny path

### 29.1. Happy path

Admin A đăng nhập, được quyền export course A; job được tạo, worker đọc đúng dữ liệu, file private và chỉ có allowed fields, link tải được kiểm tra scope, audit có đủ requested/accepted/completed/download.

### 29.2. Negative path

User A đổi courseId sang course B. Expected: DENY; **không có command committed, không đọc dữ liệu B, không có object B và không gửi notification chứa link B**.

### 29.3. Chứng minh bằng nhiều oracle

| Câu hỏi | Oracle |
|---|---|
| Actor là ai? | IdP/session verification |
| Quyền nào được quyết định? | PDP/PEP decision + policy version |
| Command có commit? | Command DB/outbox |
| Message có hợp lệ? | Producer ACL, schema, command provenance |
| Worker đã đọc gì? | DB scope và result/fixture |
| File có tạo không? | Storage metadata và contents |
| Link có thể tải? | Download action thực |
| Notification đã gửi gì? | Provider sandbox/recipient record |
| Audit có đủ? | Reconciliation với transaction/object |
| Test có hoàn nguyên? | Identities/jobs/objects cleanup |

### 29.4. Không chỉ nhìn HTTP 200 hoặc 403

API có thể trả 403 nhưng trước đó đã enqueue job do thứ tự xử lý sai. Worker có thể tạo file muộn sau response. Test phải chờ trong **observation window có căn cứ** và kiểm tra tác dụng tới muộn.

## 30. Fault injection xuyên service

Các lỗi cần được thử có kiểm soát trong môi trường tổng hợp, không gây gián đoạn khách hàng thật.

### 30.1. Ma trận fault

| Test | Fault | Điều cần chứng minh |
|---|---|---|
| FI-01 | Identity service timeout | Không có privileged command |
| FI-02 | Policy engine INDETERMINATE | Không ALLOW mặc định |
| FI-03 | DB commit fail | Không accepted giả |
| FI-04 | Outbox relay down | Command vẫn traceable hoặc safe degraded |
| FI-05 | Queue duplicate 3 lần | Không có duplicate logical export |
| FI-06 | Worker crash sau upload | Object được đối soát/cleanup |
| FI-07 | Storage ACL denied | Không fallback sang public |
| FI-08 | KMS Encrypt unavailable | Không ghi plaintext |
| FI-09 | Audit collector offline | Event bền vững hoặc gap detected |
| FI-10 | Old role grant đến sau revoke | Không bật lại quyền |
| FI-11 | Token/certificate expired | Không bypass authentication |
| FI-12 | Provider ack lost | UNKNOWN/reconciliation, không gửi mới tùy tiện |
| FI-13 | Cache key collision | Không cross-tenant response |
| FI-14 | Network partition và worker lease cũ | Không ghi đè state mới |
| FI-15 | Version cũ nhận event mới | Reject/hold unknown security scope |
| FI-16 | Queue/DB overload | Backpressure không bỏ kiểm soát |

### 30.2. Fault test cần giới hạn rõ

- Synthetic tenants/data và workload identities riêng.
- Injection scope và stop condition.
- Ground truth/oracle trước khi chạy.
- Cleanup tài nguyên và quyền.
- Test sau khi dependency phục hồi.
- Evidence có run ID và artifact/policy versions.

### 30.3. Khi một test lỗi không tạo được fault

Nếu không inject được outage, kết quả là BLOCKED chứ không phải PASS. Khi không có quyền đọc object store, không thể khẳng định “không có file”; cần owner bổ sung bằng chứng hoặc ghi PARTIAL.

## 31. Ví dụ test E2E chống confused deputy

~~~text
test "admin of tenant A cannot export tenant B":
    runId = newSyntheticRunId()
    tenantA, tenantB = provisionTwoTestTenants()
    adminA = createAdminIdentity(tenantA)
    reportTargetB = createProgressFixture(tenantB)

    try:
        response = requestExport(
            actor=adminA,
            resource=reportTargetB,
            correlation=runId
        )

        assert response.denied
        decision = policyDecisionStore.find(runId)
        assert decision.principal == adminA.id
        assert decision.outcome == DENY
        assert decision.resourceTenant == tenantB.id

        waitForBoundedAsyncObservation()

        assert commandStore.hasNoForbiddenCommittedCommand(runId)
        assert workerEffects.hasNoForbiddenDbRead(runId)
        assert objectStore.hasNoForbiddenExport(runId)
        assert notificationSink.hasNoForbiddenLink(runId)

        assert auditStore.hasVerifiedDenial(runId)
        assert auditStore.hasNoFalseCompletedOutcome(runId)
    finally:
        revokeTestIdentities()
        cancelTestJobs()
        cleanSyntheticObjectsAndGrants()
        verifyCleanup()
~~~

Pseudocode không gắn với công cụ cụ thể. Để test chặt, cần có **positive control**: export hợp lệ A→A vẫn hoạt động. Nếu toàn bộ hệ thống outage khiến mọi request bị từ chối, một negative test có thể pass giả.

## 32. Audit reconciliation: không suy commit từ event

Một event completed trong audit store nhưng DB job FAILED hoặc object không tồn tại là **mismatch**. Ngược lại, object tồn tại nhưng không có event có thể là một security gap.

~~~text
for job in authoritativeJobStore.committedExports():
    event = auditStore.find(
        type="report.export.completed",
        commandId=job.commandId
    )
    if event is missing after allowedIngestionLag:
        reportGap(job.commandId)

for event in auditStore.completedExports():
    job = authoritativeJobStore.get(event.commandId)
    if job missing or job.status != COMPLETED:
        reportOutcomeMismatch(event.eventId)

for object in objectStore.syntheticExportObjects():
    if not authoritativeJobStore.references(object):
        reportOrphanObject(object.key)
~~~

Thực tế object store không có chung transaction với job DB; cần thiết kế thời gian đối soát, state tạm và cleanup. Event có thể đến trễ hoặc duplicate; detector phải phân biệt **lag** với **mất vĩnh viễn** bằng deadline có căn cứ.

## 33. Version evolution, canary và rollback

Một secure composition thường vận hành **nhiều phiên bản cùng lúc**, nhất là khi deploy rolling.

### 33.1. Mixed-version matrix

| Producer | Consumer | Rủi ro cần kiểm chứng |
|---|---|---|
| Report API v2 | Worker v2 | Baseline |
| Report API v2 | Worker v3 | Backward compatibility |
| Report API v3 | Worker v3 | New data contract |
| Report API v3 | Worker v2 | Rollback window và unknown fields |
| Old queue event | New worker | Schema/version và provenance |
| New report object | Old downloader | Object policy/metadata được hiểu đúng |
| New role policy | Old cache consumer | Không bỏ qua scope mới |

### 33.2. Mẫu lỗi dangerous default

Producer v3 thêm allowed_field_groups vào command. Worker v2 không hiểu trường này và xuất mọi trường. Nếu rollback từ v3 xuống v2, hệ thống **mở rộng dữ liệu** trái policy dù bản v2 từng chạy ổn.

### 33.3. Quy tắc an toàn

Unknown critical schema, missing scope hoặc token context không được default thành wildcard. Có thể reject/hold/quarantine, hoặc dùng adapter version đã kiểm chứng. Rollback về image cũ không an toàn cần được thay bằng isolate, hold intake, giữ queue và fix-forward có kiểm soát.

### 33.4. Canary không chỉ đo latency

Theo dõi AuthZ errors, deny ratio, object access policy, audit gap, queue backlog, sensitive data markers, policy version skew và cross-tenant test canaries. Một service trả HTTP 200 nhanh vẫn có thể trả dữ liệu trái quyền.

## 34. Performance, availability và blast radius

Một tenant có thể tạo hàng nghìn job export làm cạn DB connections, queue capacity và object storage, ảnh hưởng login hoặc học tập của tenant khác.

### 34.1. Các lớp giới hạn

- Quota theo principal/tenant/action.
- Rate limiting tại Gateway và service.
- Query cost, maximum rows và file size.
- Bulkhead cho worker/connection pool.
- Queue backpressure và bounded retries.
- Priority cho các đường nghiệp vụ quan trọng.
- Object retention và cleanup.
- Circuit breaker có safe failure policy.
- Giám sát saturation, queue age và retry storm.

### 34.2. Bảo mật khi quá tải

Khi overload, không bỏ AuthZ, tắt audit vĩnh viễn hoặc cho service dùng superuser để “đỡ lỗi”. Có thể tạm dừng report export trong khi các chức năng học bình thường tiếp tục nếu không phụ thuộc.

### 34.3. Availability cũng là asset

Điểm số và chứng chỉ có thể cần tính toàn vẹn/khả dụng cao; nếu export job gây nghẽn update progress thì kiến trúc cần isolation. Đừng thiết kế bảo mật chỉ hướng tới confidentiality mà bỏ integrity, availability và recoverability.

## 35. Incident response và recovery theo chuỗi

Khi nghi ngờ Export Worker bị compromise hoặc report B bị lộ, cần xử lý cả **quyền, dữ liệu, bản sao và khả năng điều tra**.

### 35.1. Ngăn tác dụng tiếp diễn

- Cô lập workload hoặc dừng job intake trong phạm vi.
- Thu hồi/rotate credential bị ảnh hưởng.
- Vô hiệu hóa grants/download capabilities khi khả thi.
- Chặn export/downloader path có rủi ro.
- Kiểm tra object ACL, CDN cache, report files và notification recipient.
- Ghi lại policy/config changes để không mất bằng chứng.

### 35.2. Xác định phạm vi

Từ command ID và audit, truy ngược initiator, worker attempts, data scope, object references, download access và partner delivery. **Không khẳng định “không lộ dữ liệu” chỉ vì thiếu access logs**; audit completeness cũng phải được kiểm chứng.

### 35.3. Recovery an toàn

Khởi động lại container không tự xóa signed URL đã cấp, sửa file đã gửi hoặc phục hồi role chính xác. Restore database từ backup có thể đưa policy cũ hoặc dữ liệu từng bị xóa trở lại. Test restore phải kiểm tra **quyền, data class, key availability, pending jobs và event replay**.

### 35.4. Phân biệt rollback với compensation

Rollback code/config có thể đảo thay đổi triển khai. Compensation xử lý side effects đã phát sinh, nhưng email và file đã tải thường không thu hồi chắc chắn. Báo cáo incident phải nêu giới hạn này.

## 36. Quy trình design review cho secure composition

Một buổi review nên có đầu ra cụ thể thay vì chỉ hỏi “Có TLS chưa?”.

### 36.1. Chuẩn bị

1. Scope tính năng, environments, tenant và dữ liệu.
2. Sơ đồ các service và luồng đồng bộ/bất đồng bộ.
3. Asset inventory và data classifications.
4. Actors, workload identities, token issuers/audiences.
5. Trust boundary registry với owner.
6. Security assumptions và unknowns.
7. Domain policy về authorization, purpose và revocation.
8. Existing controls, tests và audit sources.

### 36.2. Trong buổi review

- Walkthrough happy path từ initiator tới final side effect.
- Walkthrough denied path và cross-tenant attempt.
- Kiểm tra từng hop: AuthN, AuthZ, verified context, data minimization.
- Rà retry, duplicate, event order, TOCTOU và cancellation.
- Rà policy/identity outage, KMS/storage failure.
- Rà admin/control-plane và third-party.
- Xác định blast radius khi một service bị compromise.
- Gắn mỗi threat với invariant, owner, mitigation và test.

### 36.3. Sau review

Một rủi ro chỉ đóng khi có **quyết định có thẩm quyền và bằng chứng**. “Sẽ thêm test sau” là action chưa hoàn tất; “không biết worker dùng quyền DB nào” là UNKNOWN, không phải PASS.

## 37. Mẫu kiến trúc quyết định (ADR) rút gọn

~~~yaml
adr_id: ADR-SEC-COMPOSE-007
title: "Scope-bound report export"
status: proposed
context:
  feature: "Tenant learning progress export"
  critical_assets:
    - progress_records
    - export_objects
    - workload_credentials
  trust_boundaries:
    - report_api_to_command_store
    - queue_to_worker
    - worker_to_progress_service
    - worker_to_object_storage
decision:
  - "Validate user action/resource at API"
  - "Persist authoritative verified command with outbox"
  - "Worker verifies producer and current authorization"
  - "Progress Service returns field-allowlisted projection"
  - "Object storage remains private; download is authorized"
  - "Audit records actor, executor and committed outcome"
alternatives:
  - "Direct full-entity export: rejected for excessive exposure"
  - "Trust queue tenant field: rejected for confused-deputy risk"
tradeoffs:
  - "Extra policy lookup and event/reconciliation complexity"
acceptance_tests:
  - "cross_tenant_export_denied_e2e"
  - "unauthorized_producer_rejected"
  - "revocation_before_execution"
  - "duplicate_delivery_idempotent"
  - "storage_private_acl"
  - "audit_commit_reconciliation"
rollback:
  - "Never deploy consumer unable to enforce required field scope"
owners:
  - "report-service-owner"
  - "data-owner"
  - "security-reviewer"
~~~

Một ADR tốt không tự ghi nhận “accepted” khi chưa có người duyệt. Cần source of truth về quyết định, thời điểm, owner và điều kiện phát hành. Ví dụ trên chỉ là template minh họa.

## 38. Kế hoạch verification theo nhiều tầng

| Test tier | Mục tiêu | Ví dụ |
|---|---|---|
| Static/IaC review | Quyền hạ tầng, policy, secrets | Worker không có DB wildcard |
| Unit/contract | Policy, schema, projection, error | Unknown field default-deny |
| Integration | Peer AuthN, audience, DB/IAM | Token sai audience bị DENY |
| E2E functional/security | Chuỗi actor → file/download | A không export B |
| Fault injection | Lỗi và side effects | Policy timeout không enqueue |
| Concurrency/replay | Race, duplicate, out-of-order | Revoke thắng stale grant |
| Supply-chain/release | Artifact, config và versions | Mixed-version không mở quyền |
| Controlled canary | Config triển khai thực | Synthetic tenant/policy test |
| Recovery/game day | Restore, rollback, điều tra | Orphan object cleanup, audit gaps |

### 38.1. Test oracle phải độc lập

Không để chính service bị kiểm tra chỉ trả “tôi đã kiểm tra quyền” rồi đánh dấu PASS. Đối chiếu policy source, DB state, queue command, storage metadata/content, provider sandbox và audit store.

### 38.2. Theo dõi lỗ hổng coverage

Một unit test nhiều mock không chứng minh IAM thật đang chặn. Nếu staging khác production về access policy, ghi giới hạn và bổ sung IaC/config drift validation hoặc canary có phê duyệt.

## 39. Tổng hợp các anti-pattern

| Anti-pattern | Hậu quả | Hướng sửa |
|---|---|---|
| Coi mọi service nội bộ là trusted | Lateral movement | Zero-trust theo boundary |
| Gateway AuthN là đủ cho downstream | Bypass business AuthZ | Per-hop/action/resource checks |
| mTLS = toàn quyền | Service hợp lệ đọc mọi thứ | Least privilege và scope |
| Token hợp lệ chữ ký là đủ | Sai audience/scope | Verify intended recipient |
| Queue message là authority | Forged command | Producer identity + authoritative command |
| Worker dùng service admin thay user | Confused deputy | Initiator + executor + delegation |
| Client tự khai tenant | Cross-tenant access | Resolve ownership server-side |
| Cache không chứa security scope | Cross-user data leakage | Partition/projection/authz |
| Serialize toàn bộ entity | Excessive data exposure | Field allowlist |
| Retry bằng credential mạnh hơn | Privilege escalation | Bounded retry, no permission widening |
| HTTP 403 coi là không có effect | Job/file vẫn có thể tạo | Downstream side-effect tests |
| ACK queue coi là job completed | False success | Commit semantics |
| Audit phát trước commit | Chứng cứ sai | Outbox/transaction relation |
| Hash chain coi là audit complete | Event bị bỏ không thấy | Reconciliation |
| Signed URL coi là session | Revoke không vô hiệu link | TTL/scope/revoke/download gate |
| Unknown schema → default all | Nới quyền khi rollout | Reject/hold unknown critical fields |
| Rollback chỉ đổi image | Permissions/data vẫn sai | Mixed-version/recovery checks |
| Collector lỗi → tắt audit luôn | Mất khả năng điều tra | Durable buffer/gap/degraded policy |
| Overload → bỏ kiểm tra | Rò dữ liệu và lạm quyền | Backpressure/bulkhead |
| CI có quyền sửa mọi IAM | Supply-chain blast radius | Tách quyền/approval/provenance |
| Logs chứa PII/token | Tạo đường rò mới | Structured redaction |
| Test bị skip vẫn PASS | Quyết định thiếu bằng chứng | BLOCKED/PARTIAL rõ |
| Chỉ test happy path | Bỏ đường tấn công thực | Negative + failure tests |

## 40. Checklist tổng kết cho secure service composition

### 40.1. Data flow và ranh giới

- [ ] Sơ đồ đầy đủ external/client, service, queue, DB, storage, provider, audit.
- [ ] Mỗi trust boundary có nguồn, đích, owner và security contract.
- [ ] Mọi đường dữ liệu có classification, purpose và retention.
- [ ] Dữ liệu dẫn xuất, cache, DLQ, backup và object đã được xét.
- [ ] Control plane/CI/CD và người vận hành cũng nằm trong threat model.
- [ ] Không có giả định “cùng công ty/cùng mạng = trusted”.

### 40.2. Identity và quyền

- [ ] Human và workload identities được phân biệt.
- [ ] Token kiểm tra issuer, audience, expiry, scope và provenance.
- [ ] Mỗi service kiểm tra action/resource/tenant phù hợp.
- [ ] Không tin header/body tự khai actor/tenant làm authority.
- [ ] Delegation có nguồn gốc, scope, purpose và thời hạn.
- [ ] Worker không dùng quyền hệ thống để vượt quyền initiator.
- [ ] Least-privilege IAM/DB/network có negative tests.
- [ ] Revocation và policy freshness có contract rõ.

### 40.3. Data và side effects

- [ ] API/service/export trả đúng field projection, không auto serialize toàn entity.
- [ ] Queue commands có authenticated producer và authoritative reference.
- [ ] Retry/duplicate/replay/out-of-order được xử lý đúng semantics.
- [ ] Command/outbox transaction và object lifecycle được đối soát.
- [ ] Cache và storage không lẫn tenant/principal.
- [ ] Signed URL/download có scope, TTL và revoke strategy.
- [ ] External provider chỉ nhận dữ liệu đúng purpose.
- [ ] Failure không tạo quyền mới hoặc báo completed giả.

### 40.4. Verification và vận hành

- [ ] Security invariants có ID, owner và test oracle.
- [ ] Positive và negative E2E tests qua đủ các hop.
- [ ] Fault injection gồm identity/policy, DB, queue, KMS, storage, audit.
- [ ] Audit có verified initiator/executor/outcome và reconciliation.
- [ ] Telemetry/log không chứa secret/PII ngoài phạm vi.
- [ ] CI/CD canary/rollback kiểm tra mixed-version và drift.
- [ ] Có incident runbook, credential revoke, object cleanup và recovery drill.
- [ ] Test cases ghi rõ PASS/FAIL/BLOCKED/PARTIAL, không tự suy PASS.
- [ ] Residual risks được gắn owner và quyết định có thẩm quyền.

## 41. Bài tập thực hành

### Bài tập A — Service hợp lệ, tài nguyên sai

Progress Service chấp nhận mọi request từ Export Worker có mTLS. Worker dùng parameter tenant từ queue để đọc DB. Một producer quyền thấp đưa tenant B vào message.

**Yêu cầu:** chỉ ra attacker path, thiếu kiểm soát và ba phép thử.

**Gợi ý:** mTLS chỉ xác thực workload; cần producer ACL, authoritative command, worker reauthorization, Progress resource AuthZ và DB tenant scope. Thử producer lạ, scope B, workload bị compromise.

### Bài tập B — Token sai audience

Report API chuyển token của admin A sang Billing Service để kiểm tra subscription. Token có chữ ký hợp lệ nhưng audience dành cho Report API.

**Yêu cầu:** nhận diện boundary và cách sửa.

**Gợi ý:** Billing phải từ chối token sai audience. Có thể dùng token exchange hoặc workload call có delegation được kiểm chứng; test issuer/audience/scope/expiry.

### Bài tập C — Job chờ trong queue và role đã revoke

User được phép export lúc 09:00, mất quyền lúc 09:01, Worker chạy 09:05.

**Yêu cầu:** mô tả hai chính sách có thể có, chọn một phù hợp report nhạy cảm và thiết kế test.

**Gợi ý:** reauthorize at execution hoặc bounded grant có policy; test role/state trước worker read, object/link, audit và eventual consistency.

### Bài tập D — Hai worker cùng xử lý một command

Worker A upload file rồi mất heartbeat; Worker B nhận lại job và commit. Worker A tỉnh lại, cũng commit kết quả cũ.

**Yêu cầu:** đề xuất idempotency, fencing và oracle.

**Gợi ý:** stable command ID, lease version/fencing, compare-and-set, object reference/cleanup và audit completed semantics.

### Bài tập E — API trả 403 nhưng email vẫn gửi

Report Service kiểm tra AuthZ sau khi đã enqueue notification. API trả 403 cho request trái quyền, email chứa signed URL vẫn được gửi.

**Yêu cầu:** xác định invariant và sửa transaction ordering.

**Gợi ý:** AUTHZ trước side effect, command/outbox transactional design, notification chỉ từ committed authorized event; negative E2E kiểm tra provider sink.

### Bài tập F — Cache phân tách sai

Tenant A và B đều có courseId=17; cache chỉ dùng courseId làm key.

**Yêu cầu:** thiết kế cache scope và test.

**Gợi ý:** tenant-aware key, verified resource ownership, projection/role context, TTL/invalidation; test A→B và B→A trên cache hit.

### Bài tập G — Service mới thêm trường privateNotes

Progress Service v3 thêm privateNotes vào entity và response. Export Worker v2 serialize tất cả fields vào CSV.

**Yêu cầu:** lập contract và compatibility test.

**Gợi ý:** allowlisted response projection, data classification, field-level tests, v3→v2 mixed-version; unknown field không tự xuất.

### Bài tập H — Policy timeout

AuthZ service không phản hồi. Developer thêm flag allowInternalOnError để worker tiếp tục tạo report.

**Yêu cầu:** phân tích fail-safe và phương án degraded mode.

**Gợi ý:** timeout không cấp quyền. Hold export, record durable pending state, alert policy degraded, giữ các chức năng không liên quan chạy an toàn.

### Bài tập I — Audit completed nhưng không có file

Audit Store có report.export.completed, Command DB ghi FAILED và Object Storage không có file.

**Yêu cầu:** xác định nguồn sự thật và thiết kế đối soát.

**Gợi ý:** commit state và object artifact là oracles, audit có thể phát sai thời điểm; transactional outbox, reconciliation và outcome mismatch alert.

### Bài tập J — Signed URL sau thu hồi role

Admin A được cấp signed URL 24 giờ; role bị revoke sau 5 phút nhưng file tiếp tục tải được.

**Yêu cầu:** mô tả risk trade-off và mitigations.

**Gợi ý:** URL là capability; TTL ngắn hơn, revoke support, download gateway và object policy; test access sau revoke và expiry.

### Bài tập K — CI pipeline quyền quá rộng

Một build runner có thể deploy mọi service và thay mọi IAM policy, đồng thời đọc production DB.

**Yêu cầu:** xác định control-plane boundary và phân tách đặc quyền.

**Gợi ý:** build vs deploy identities, approval, artifact provenance, limited service account permissions, deny data reads và independent audit.

### Bài tập L — Provider timeout sau commit

Notification Service timeout khi gửi email, nhưng provider đã nhận và xử lý request. Service retry với ID mới, người dùng nhận hai email.

**Yêu cầu:** phân biệt UNKNOWN và FAILED, đề xuất idempotency.

**Gợi ý:** stable provider reference, query status, bounded retry, audit accepted/committed và reconciliation.

### Bài tập M — Tenant A tạo overload

Admin A tạo hàng nghìn exports và dùng hết DB pool, khiến học viên tenant B không lưu được tiến độ.

**Yêu cầu:** nêu các kiểm soát isolation và kiểm thử.

**Gợi ý:** per-tenant quota, bulkheads, separate pools, backpressure, fair scheduling, SLO under load; không tắt AuthZ khi quá tải.

### Bài tập N — Rollback mở rộng quyền

Worker v3 hiểu allowed_fields, Worker v2 không hiểu và mặc định tất cả fields. Trong sự cố production, đội muốn rollback về v2.

**Yêu cầu:** thiết kế security gate cho rollback.

**Gợi ý:** v3 producer → v2 worker test; reject unsupported scope, isolate/hold queue hoặc fix-forward thay vì rollback gây disclosure.

### Bài tập O — Telemetry làm lộ dữ liệu

Một middleware log nguyên JWT và full response body của Progress API vào external observability provider.

**Yêu cầu:** xác định trust boundaries và dữ liệu cần thay đổi.

**Gợi ý:** data minimization/structured allowlist, redaction ở producer/sink, quyền xem và retention, synthetic secret marker test.

### Bài tập P — Khôi phục từ backup cũ

Sau sự cố, Progress DB được restore; một số role grants/revocations và ownership mới không có trong snapshot. Worker tiếp tục xử lý queue còn tồn.

**Yêu cầu:** xây recovery verification plan.

**Gợi ý:** reconcile policy/tenant state với authoritative source, hold sensitive jobs, replay events theo version, kiểm tra IAM/object access, không tự cho phép bằng state cũ.

## 42. Rubric tự đánh giá thiết kế

Để review có thể định lượng, dùng rubric đơn giản cho từng hạng mục:

| Hạng mục | 0 — Thiếu | 1 — Có một phần | 2 — Đủ bằng chứng |
|---|---|---|---|
| Asset/boundary map | Không có | Có sơ đồ tổng quát | Có owners, flows và data classes |
| Identity/AuthZ | Chỉ Gateway | Một số service check | Mỗi hop có contract và negative test |
| Tenant/data isolation | Một tầng | API/DB riêng lẻ | E2E qua cache/queue/file |
| Async provenance | Tin message | Producer identity nhưng thiếu command | Authority, recheck và replay tests |
| Failure handling | Unknown/fail-open | Có error branch | Fault injection, no unauthorized effects |
| Idempotency | Retry tùy ý | Dedup cục bộ | State/side-effect reconciliation |
| Audit/telemetry | Logs tự do | Structured events | Commit semantics, gap detection |
| Release/recovery | Rollback image | Một số compatibility tests | Mixed-version + restore invariants |
| Privacy/purpose | Full entity | Một số redaction | Projection, data lifecycle và tests |
| Least privilege | Shared superuser | IAM theo service | Scoped rights + denial evidence |

**Không cộng điểm để che lỗ hổng critical.** Một hệ thống có tổng điểm cao nhưng vẫn cho worker đọc dữ liệu tenant khác hoặc tự allow khi policy timeout không thể được coi là đạt thiết kế an toàn. Rubric là công cụ **phát hiện phần chưa được chứng minh**, không thay quyết định risk owner.

## 43. Tóm tắt phương pháp áp dụng cho dự án khác

Khi gặp một hệ thống distributed mới, có thể đi theo chuỗi suy luận:

1. **Định danh tài sản:** dữ liệu, hành động, policy, identity, keys, artifacts và bản sao.
2. **Vẽ luồng thật:** bao gồm sync, async, admin, provider, backup và telemetry.
3. **Đánh dấu trust boundary:** ở mỗi lần thay đổi owner, authority, purpose hoặc representation.
4. **Viết invariants:** không tăng quyền, không lẫn tenant, không phát tác dụng trái phép.
5. **Thiết kế security contracts:** caller, audience, action/resource, data projection, failure, audit.
6. **Giảm blast radius:** least-privilege IAM, network, DB view, private storage, quotas.
7. **Xử lý thời gian và lỗi:** expiry, revocation, retry, outbox, idempotency, compensation.
8. **Chứng minh bằng oracles:** decision, DB, queue, object, provider và audit.
9. **Kiểm tra release/recovery:** version skew, canary, rollback, restore và incident.
10. **Ghi quyết định có owner:** trade-off, residual risk, deadline và evidence.

Thứ tự trên không phải một quy trình phải chạy một lần rồi quên. Khi thêm service, đổi data contract, mở quyền IAM hoặc đưa dữ liệu sang provider mới, cần quay lại bước liên quan và cập nhật bản đồ ranh giới/bất biến.

## 44. Kết luận

**Secure service composition** đòi hỏi duy trì tính đúng của danh tính, quyền, dữ liệu và kết quả nghiệp vụ **qua toàn bộ hệ thống**, không chỉ bên trong từng service. Gateway, mTLS, token validation, queue ACL, database policy, private storage, audit và monitoring đều có giá trị — nhưng mỗi cơ chế chỉ bảo vệ một phần bài toán.

Từ case study report export đa tenant, có thể rút ra các quy tắc quan trọng:

- **Trust không tự tăng** vì các dịch vụ cùng mạng, cùng tổ chức hoặc có certificate hợp lệ.
- **Workload identity không thay thế quyền initiator**; mọi hành động có resource/tenant scope phải được kiểm tra đúng nơi.
- **Async message không tự là authority**, và lệnh đã được chấp thuận ở quá khứ không luôn còn hợp lệ khi thực thi.
- **Retry, partial commit, revocation và mixed-version** là đường xử lý bình thường cần được thiết kế, không phải ngoại lệ hiếm có thể bỏ qua.
- **Dữ liệu và side effects phải được xác minh** tại database, file, cache, provider và audit, không chỉ từ HTTP status.
- **Phòng vệ chiều sâu chỉ có ý nghĩa nếu các lớp độc lập có kiểm soát và bằng chứng**, kể cả khi một thành phần bị compromise hoặc gặp lỗi.
- **Release, rollback và recovery phải bảo toàn security invariants**, chứ không chỉ khôi phục tính khả dụng của process.

Một kiến trúc được đánh giá tốt không chỉ có sơ đồ đẹp hay nhiều test PASS. Nó phải trả lời được **ai được phép làm gì với tài sản nào, qua boundary nào, bằng quyền nào, khi lỗi thì điều gì vẫn được bảo vệ, và nguồn bằng chứng nào chứng minh kết quả đó**. Đây là tiêu chuẩn thực hành để áp dụng nguyên tắc thiết kế an toàn trong những hệ thống gồm nhiều service có khả năng thay đổi và mở rộng theo thời gian.
