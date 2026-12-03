# Tổng kết secure design checklist

> **Chương:** Thực hành tổng hợp  
> **Bài học:** Tổng kết secure design checklist  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; thực hành xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Áp dụng **secure design checklist dựa trên bằng chứng** thay vì đánh dấu các ô kiểm soát theo cảm tính.
2. Chuyển yêu cầu nghiệp vụ thành tài sản, security objectives và bất biến bảo mật có thể kiểm thử.
3. Dựng sơ đồ trust boundaries, data flows và các đường bypass/legacy có liên quan.
4. Kiểm tra least privilege, secure defaults, defense in depth và fail secure xuyên suốt nhiều thành phần.
5. Đánh giá identity, authentication, authorization, tenant isolation, data sharing, secrets, audit và resilience.
6. Liên kết threat scenarios với controls, tests, evidence, owner và release gates.
7. Thiết kế kế hoạch kiểm thử tích cực, tiêu cực, fault injection và recovery phù hợp phạm vi.
8. Viết risk register, ADR, biên bản review và quyết định approved/blocked có căn cứ.
9. Hoàn thành bài thực hành tổng hợp và tự đánh giá chất lượng kiến trúc.

## 1. Secure design checklist là gì?

**Secure design checklist** là tập câu hỏi, tiêu chí, kiểm soát và bằng chứng để đánh giá liệu một thiết kế có bảo vệ tài sản theo các giả định và ranh giới tin cậy đã xác định hay không. Không phải danh sách sản phẩm bảo mật cần mua, cũng không phải tuyên bố hệ thống sẽ tuyệt đối không có lỗ hổng.

Một ứng dụng có TLS, API Gateway, JWT và WAF vẫn có thể lộ dữ liệu giữa các tenant nếu backend chỉ kiểm tra người dùng đã đăng nhập rồi lấy report theo ID. Ngược lại, một hệ nhỏ với ít thành phần nhưng đúng identity, quyền, luồng dữ liệu và kiểm soát lỗi có thể tránh được nhiều rủi ro quan trọng.

Một checklist tốt hỏi:

- Tài sản và hậu quả nào quan trọng?
- Chủ thể nào có quyền làm action nào trên resource nào?
- Client, service, worker, vendor và storage nằm ở những miền tin cậy nào?
- Ai cấp quyền và ai thực sự thực thi quyền tại điểm sử dụng?
- Hệ thống làm gì khi thiếu dữ kiện, token hết hạn hoặc dependency bị lỗi?
- Bằng chứng kiểm thử nào cho thấy bất biến vẫn đúng?
- Ai chịu trách nhiệm với phần chưa đạt và rủi ro còn lại?

### 1.1. Trạng thái cho mỗi kiểm soát

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PASS** | Có bằng chứng đạt tiêu chí trong phạm vi được xét. | Lưu test ID, artifact, môi trường và phiên bản. |
| **FAIL** | Đã có bằng chứng không đạt hoặc vi phạm bất biến. | Ghi finding, owner, severity và release gate. |
| **UNKNOWN** | Thiếu dữ kiện hoặc kết quả không xác định. | Điều tra, không tự coi là an toàn. |
| **N/A** | Kiểm soát không áp dụng có lý do rõ. | Lưu giải thích và người xác nhận. |
| **DEFERRED** | Chưa thực hiện, có kế hoạch và điều kiện ràng buộc. | Ghi thời hạn, owner, cách bảo vệ tạm. |
| **EXCEPTION** | Rủi ro đã được chấp thuận đúng thẩm quyền. | Ghi phạm vi, thời hạn, điều kiện và ngày review lại. |

**PASS không có nghĩa hệ thống miễn nhiễm với mọi lỗi.** Nó chỉ chứng minh một điều kiện đã được kiểm tra bằng một phương pháp và bộ bằng chứng cụ thể.

## 2. Dự án tình huống xuyên suốt

Giả sử hệ thống **LearnSphere**, một nền tảng đào tạo SaaS nhiều tenant. Người dùng được phân thành learner, teacher và tenant admin. Có API đọc tiến độ, tạo báo cáo, export dữ liệu, chia sẻ file và quản lý role. Export chạy bất đồng bộ qua queue và worker; file lưu trong object storage; một đối tác phân tích nhận báo cáo tổng hợp.

Thành phần:

- Browser/mobile client, API Gateway và Identity Provider.
- Progress/Reporting API, Policy Decision Service.
- Relational database, cache và search index.
- Transactional outbox, message broker, Export Worker.
- Object storage, Download/Share Broker, notification.
- KMS, audit/monitoring, CI/CD, backup và vendor integration.

### 2.1. Tính năng cần thiết

1. Người học chỉ xem tiến độ của chính mình.
2. Giáo viên xem dữ liệu khóa học được phân công.
3. Tenant admin có thể export báo cáo thuộc quyền của tenant.
4. Export lớn chạy nền, có operation ID và trạng thái.
5. Recipient nhận được grant tải tài nguyên đã chia sẻ theo policy.
6. Support chỉ truy cập dữ liệu khách hàng khi có điều kiện phù hợp.
7. Hệ thống có hành vi được định nghĩa khi IdP, policy, KMS, DB hoặc queue lỗi.

### 2.2. Các dấu hiệu rủi ro giả định

- Gateway kiểm tra JWT nhưng backend chưa kiểm tra report.tenant_id.
- Worker có database account đọc mọi tenant.
- Share link tồn tại 30 ngày và có thể chuyển tiếp.
- Debug log ghi nguyên query chứa signed URL.
- Khi policy engine timeout, một nhóm muốn cho phép export để bảo đảm uptime.
- Backup có nhưng chưa có chứng cứ restore tenant ACL và revoked credentials đúng.

Đây là dữ kiện của case study, không phải khẳng định về một hệ thống có thật. Người học phải biến chúng thành kiểm soát và test.

## 3. Bước 0 — Khóa phạm vi review

Trước khi chạy checklist, ghi rõ phạm vi. Điều này tránh việc đánh giá API mới rất chi tiết nhưng bỏ quên đường legacy/worker có quyền cùng dữ liệu.

~~~text
Project: LearnSphere Secure Reporting
Scope:
  POST /reports/{id}/exports
  GET /exports/{operation_id}
  POST /reports/{id}/shares
  GET /downloads/{grant_id}
  Reporting API, DB, Policy, Outbox, Queue, Worker,
  Object Storage, KMS, Broker, Notification, Audit

Protected assets:
  User identity, tenant memberships, progress data,
  reports, exported files, secrets, audit evidence.

Success invariants:
  No cross-tenant unauthorized operations.
  No export without report.export authorization.
  No worker arbitrary object read.
  No policy/KMS fail-open.
  No required audit silently lost.

Out of scope:
  Payment and payroll systems; reviewed separately.

Owners:
  Reporting Owner, Security, Platform/SRE, Data Owner.
~~~

### 3.1. Checklist xác định phạm vi

- [ ] Tính năng, endpoints và môi trường được mô tả.
- [ ] Có owner và data owner.
- [ ] Có cả entry points chính, admin, batch, worker và direct storage.
- [ ] Các phụ thuộc bên ngoài được kiểm kê.
- [ ] Có giả định rõ và câu hỏi chưa xác minh.
- [ ] Có yêu cầu bảo mật và tiêu chí pass/fail trước triển khai.
- [ ] Những gì out of scope có lý do và hướng review tiếp.

## 4. Bước 1 — Kiểm kê tài sản và dữ liệu

| Tài sản | Chủ sở hữu | Thuộc tính quan trọng | Hậu quả ví dụ |
|---|---|---|---|
| User identity/session | Identity | Authenticity, confidentiality. | Chiếm quyền user. |
| Role/membership | Domain | Integrity, auditability. | Tự gán admin hoặc truy cập nhầm tenant. |
| Learner progress | Data Owner | Confidentiality, integrity. | Lộ điểm, sửa tiến độ. |
| Report export | Reporting | Scope, confidentiality, retention. | Rò dữ liệu hàng loạt. |
| Download grant | Security/Reporting | Scope, expiry, revocation. | Link bị chuyển tiếp. |
| Workload credentials | Platform | Secrecy, least privilege. | Service bị giả hoặc lạm dụng. |
| Audit evidence | Security Operations | Integrity, completeness. | Không thể truy cứu ai cấp quyền. |
| Backups/keys | Platform/Data | Recoverability, confidentiality. | Mất dữ liệu hoặc khôi phục sai quyền. |

### 4.1. Checklist tài sản

- [ ] Từng loại dữ liệu có classification.
- [ ] Có source of truth, owner và nơi chứa bản sao.
- [ ] Biết dữ liệu nào đi qua queue, cache, search, analytics và backup.
- [ ] Có mục đích sử dụng và recipient của từng luồng chia sẻ.
- [ ] Có retention và phương án xóa/thu hồi theo khả năng thực tế.
- [ ] Không đưa raw credential vào data flow không cần thiết.
- [ ] Những data fields nhạy cảm được nhận diện ở schema và export.

**Evidence:** data catalog, schema, data-flow diagram, access policy, field allowlist và retention records.

## 5. Bước 2 — Vẽ trust boundaries

~~~mermaid
flowchart LR
    U["Client ít tin cậy"] --> G["API Gateway"]
    G --> A["Reporting API"]
    A --> I["Identity verifier"]
    A --> P["Policy service"]
    A --> DB[("Tenant DB")]
    A --> O[("Outbox")]
    O --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> DB
    W --> K["KMS"]
    W --> S[("Object Storage")]
    A --> B["Download broker"]
    B --> S
    B --> R["External recipient"]
    A --> L[("Audit Store")]
    W --> L
    C["CI/CD"] --> A
    C --> W
~~~

### 5.1. Mỗi đường nối cần được đánh giá

| Boundary | Đầu vào cần nghi ngờ | Phòng vệ phía nhận |
|---|---|---|
| Client → API | Headers, body, cookies, path, query. | Authn, validation, resource authorization. |
| API → Policy | Principal, action, resource, tenant context. | Workload identity, policy source, fail secure. |
| API → DB | Resource ID, query filters, ownership. | Parameterized query, tenant scope, DB IAM. |
| API → Queue | Job, initiator, tenant, status. | Committed job, producer auth, schema, outbox. |
| Queue → Worker | Message cũ, giả, lặp, bị thay đổi. | Provenance, state, scope, idempotency. |
| Worker → Storage | Object key và quyền rộng. | IAM, object binding, key policy. |
| Broker → Recipient | Bearer grant có thể bị lộ. | Action/resource/TTL/holder controls. |
| Runtime → Audit | Sensitive events hoặc payload. | Redaction, durable evidence, access control. |

### 5.2. Điểm thường bị quên

- Admin/support, CLI và migration scripts.
- Search index, cache, CDN, analytics và object URLs.
- Dead-letter queue và background retry.
- Restore backup, disaster recovery và failover.
- Vendor webhooks, email attachments và share links.
- Production secrets trong CI/CD.
- Legacy endpoints tồn tại song song API mới.

**Checklist:** có đường nào đọc/cập nhật cùng dữ liệu mà không đi qua điểm authorization được thiết kế? Nếu có, đó có thể là lỗ hổng complete mediation.

## 6. Bước 3 — Xác định bất biến bảo mật

Với LearnSphere, một bộ invariants cần chứng minh:

1. U42 thuộc T9 không thể đọc, sửa, export hoặc share báo cáo T12 nếu không có grant cross-tenant hợp lệ.
2. report.view, report.export, report.share, role.grant và report.delete là action khác nhau.
3. Export Worker chỉ xử lý job/resource/tenant được ủy quyền.
4. Đối tác chỉ nhận fields cần thiết, không tự có quyền onward sharing nếu không được phép.
5. Unknown authorization không tự chuyển thành allow.
6. Không có raw secret trong queue, logs, public errors hoặc CI artifacts.
7. Một operation ID không tạo hai side effects trái contract khi retry/duplicate.
8. Không Completed nếu output chưa được xác minh.
9. Audit nhạy cảm có actor, resource, decision và outcome thực.
10. Restore/revoke phải giữ tenant isolation, key policy và quyền hiện hành theo mức đảm bảo đã định.

### 6.1. Định nghĩa một testable invariant

~~~text
ID: INV-TENANT-01
Asset: Private tenant reports

Given:
  User U42 thuộc T9, không có quyền T12.
When:
  Request read/export/share report R12 thuộc T12.
Then:
  Không có dữ liệu R12 trong response.
  Không có job hoặc share grant được tạo cho R12.
  Không có object export trái quyền.
  Có deny/hidden-resource outcome đúng contract.

Evidence:
  API result + DB + outbox + queue + storage + audit.
~~~

Chỉ kiểm tra HTTP 403 chưa đủ nếu một side effect đã xảy ra trước khi server trả lỗi.

## 7. Bước 4 — Threat modeling và abuse cases

Dùng STRIDE như công cụ gợi câu hỏi, sau đó gắn mỗi threat với tài sản và control cụ thể.

| Nhóm | Scenario | Kiểm soát |
|---|---|---|
| Spoofing | Caller tự khai X-User-Id=admin. | Verified principal, issuer/audience validation. |
| Tampering | Sửa report_id, tenant_id, event payload. | Scoped lookup, policy, event provenance. |
| Repudiation | Operator phủ nhận đã cấp public link. | Durable audit với outcome. |
| Information disclosure | T9 xem report T12 hoặc lộ signed URL. | Authorization, field minimization, redaction. |
| Denial of service | Export hàng loạt làm cạn DB/worker. | Quota, rate limit, backpressure. |
| Elevation of privilege | Worker admin bị chỉ định arbitrary object path. | Scoped workload IAM, job validation. |

### 7.1. Tình huống thử phá bắt buộc

- Sửa ID resource hoặc tenant trong request.
- Teacher gọi endpoint export khi chỉ có view.
- Client thêm is_admin hoặc owner_id vào body.
- User gửi share link cho người không được định danh.
- Queue nhận message giả hoặc duplicate.
- Policy hoặc KMS timeout.
- User mất quyền giữa bước enqueue và execution.
- Một worker bị compromise thử đọc dữ liệu ngoài job.
- Backup restore đưa credential đã revoke trở lại.
- Endpoint legacy bỏ qua middleware mới.

Mỗi abuse case cần kèm **expected denial, side-effect check và owner**, không chỉ một dòng tên lỗ hổng.

## 8. Bước 5 — Least privilege

| Principal | Xem tiến độ | Export report | Share report | Grant role | Storage admin |
|---|---|---|---|---|---|
| Learner | Của mình | Theo policy rõ | Không mặc định | Không | Không |
| Teacher | Lớp được phân công | Theo permission | Theo permission | Không | Không |
| Tenant Admin T9 | Resource thuộc T9 | Report được cấp của T9 | Grant theo policy | Chỉ phạm vi được duyệt | Không |
| Tenant Admin T9 trên T12 | Không | Không | Không | Không | Không |
| Export Worker | Job đã phê duyệt | Thực hiện job | Không tự cấp | Không | Không |
| Notification Service | Metadata tối thiểu | Không | Không | Không | Không |
| Support Operator | Mặc định không | JIT/approval | Không mặc định | Không mặc định | Không |
| Platform Admin | Chỉ theo nhiệm vụ | Chỉ theo nhiệm vụ | Theo nhiệm vụ | Quyền đặc biệt | JIT khi cần |

### 8.1. Checklist quyền

- [ ] Có inventory principal, roles, IAM, ACL và delegated grants.
- [ ] Quyền giới hạn action, resource, tenant, time và purpose.
- [ ] Service accounts không dùng shared admin credential thường trực.
- [ ] Quyền view và export được phân biệt khi tác động khác.
- [ ] Có kiểm tra grant/owner/role tại resource thật.
- [ ] Support/break-glass có scope, approval, expiry và audit.
- [ ] Không thể tự tăng role qua API hoặc message.
- [ ] Các quyền không còn dùng có kế hoạch thu hồi.
- [ ] IAM denial được thử bằng danh tính runtime thật.

**Evidence:** ma trận quyền, chính sách, negative tests và log từ IAM/resource server.

## 9. Bước 6 — Authentication và authorization

Authentication trả lời **ai**, authorization trả lời **được làm gì trên đâu**.

### 9.1. Authentication checklist

- [ ] Token/session được xác minh chữ ký hoặc trạng thái theo cơ chế phù hợp.
- [ ] Issuer, audience, expiry, nbf và allowed algorithms được kiểm tra khi áp dụng.
- [ ] Identity không lấy từ user_id/role/tenant tự khai.
- [ ] Cookies có Secure, HttpOnly, SameSite phù hợp; có chiến lược CSRF.
- [ ] CORS không bị dùng thay authentication hoặc authorization.
- [ ] Workload identity khác biệt với end-user identity.
- [ ] Session/refresh token có expiry, revoke và key rotation đúng policy.
- [ ] Step-up/MFA cho thao tác đặc biệt theo yêu cầu rủi ro.
- [ ] Test token hết hạn, issuer/audience sai và principal bị thu hồi.

### 9.2. Authorization checklist

- [ ] Route map tới action cụ thể.
- [ ] Tài nguyên được resolve và kiểm tra quyền theo owner/tenant/relationship.
- [ ] Tenant context bắt nguồn từ nguồn đã xác minh.
- [ ] Permission được kiểm tra ở API và worker theo cách phù hợp.
- [ ] Export/list/search/admin paths không bỏ qua scope.
- [ ] Field-level permission được xét khi dữ liệu cần bảo vệ chi tiết.
- [ ] Quyền thay đổi giữa request và async execution có contract.
- [ ] Policy errors không mặc định allow.
- [ ] Có negative tests cho BOLA/IDOR và BFLA.

### 9.3. Ví dụ code

~~~python
# Pseudocode: cần triển khai các helpers và chính sách thực tế.
def read_report(request, report_id):
    principal = verified_principal(request)

    report = repository.get_by_id_and_tenant(
        report_id,
        principal.verified_tenant_id,
    )
    if report is None:
        raise NotFound()

    require_permission(principal, "report.view", report)
    return project_allowed_fields(report, principal)
~~~

Nếu user là thành viên của nhiều tenant, verified_tenant_id phải được đối chiếu membership hợp lệ, không chỉ sao chép header X-Tenant.

## 10. Bước 7 — Secure defaults và giảm attack surface

- [ ] Private route yêu cầu authorization ngay cả khi thiếu cấu hình.
- [ ] Public resources được chỉ định rõ, không public theo mặc định.
- [ ] Không để admin/debug/test endpoints mở Internet ngoài chính sách.
- [ ] Không có default password, test secret hoặc root credential trong runtime.
- [ ] Cloud storage, queue và database mặc định giới hạn truy cập.
- [ ] Không có feature flag cho phép tắt authorization vô thời hạn.
- [ ] Không trả stack trace, SQL, secret trong public error.
- [ ] Các protocol, ports và egress không cần được tắt.
- [ ] Unknown fields như is_admin và tenant_override không được mass assign.
- [ ] Legacy APIs và internal routes được đưa vào cùng phạm vi review.

Không nên thay việc giảm attack surface bằng chỉ đặt một WAF: gateway có thể bảo vệ một đường Internet, nhưng không bao phủ mọi job, support tool và direct data store.

## 11. Bước 8 — Defense in depth

| Lớp | Kiểm soát | Phòng vệ khi lớp khác sai |
|---|---|---|
| Gateway | TLS, request limits, identity checks. | Không thay resource authorization. |
| Domain API | Action/resource/tenant policy. | DB scope và IAM hạn chế sai sót. |
| Database | Parameterized SQL, tenant binding, DB roles. | Giảm blast radius của app credential. |
| Queue | Producer identity và schema. | Worker còn xác minh job thật. |
| Worker | Scoped execution và idempotency. | Storage IAM giới hạn object access. |
| Storage | Private bucket, narrow grants. | Không phát admin key tới client. |
| KMS | Workload/key policies. | Không có plaintext fallback. |
| Audit | Security events, alerts và reconciliation. | Bổ sung khả năng phát hiện/điều tra. |
| CI/CD | Trusted artifact và deploy policy. | Giảm cơ hội phát hành cấu hình yếu. |

**Complete mediation:** mọi đường truy cập nhạy cảm phải đi qua kiểm soát phù hợp. Sửa API mới không có tác dụng nếu API cũ, cron hoặc direct object link vẫn bypass.

## 12. Bước 9 — Data protection và sharing

- [ ] Dữ liệu được phân loại theo field/resource.
- [ ] Response chỉ có trường người nhận được phép.
- [ ] Export có giới hạn row/column/date range và purpose.
- [ ] Queue/log/cache không chứa PII hoặc secret không cần.
- [ ] Search, analytics, backups và DLQ nằm trong data inventory.
- [ ] Public/share links opt-in theo classification và policy.
- [ ] Cross-tenant sharing có data owner, recipient và grant cụ thể.
- [ ] Vendor data contracts có scope, retention và quy trình xóa phù hợp.
- [ ] Revoke quyền xem khác với thu hồi file đã tải.
- [ ] Có đánh giá re-identification với dữ liệu tổng hợp/pseudonymous.

Ví dụ đối tác chỉ cần tổng số học viên hoàn thành thì có thể gửi dữ liệu tổng hợp thay email, số điện thoại và điểm chi tiết. Dữ liệu tổng hợp vẫn cần đánh giá nguy cơ suy luận khi nhóm quá nhỏ.

## 13. Bước 10 — Secrets và mã hóa

- [ ] Secrets có owner, môi trường, scope, expiry/rotation/revoke.
- [ ] Credential không nằm trong source, CI artifact, container image.
- [ ] Không log raw token, API key, signed URL hoặc private key.
- [ ] Workload identity và short-lived credentials dùng khi khả thi.
- [ ] Cache TTL không bị hiểu nhầm thành expiry do resource server thực thi.
- [ ] Có old-key rejection test sau rotation.
- [ ] KMS permissions và key trust anchors đúng scope.
- [ ] TLS và peer certificate validation dùng tại boundaries cần thiết.
- [ ] KMS outage không tạo plaintext fallback.
- [ ] Encryption key lifecycle khác access token TTL; recovery có key versions cần thiết.

### 13.1. Secret sống ngắn không thay least privilege

Một token một phút nhưng có quyền export toàn bộ tenant vẫn có thể bị lạm dụng trước khi hết hạn. Cần đồng thời giới hạn scope, action, resource, audience và hoạt động.

## 14. Bước 11 — Input validation và giới hạn tài nguyên

- [ ] Schema có type, size, depth, enum và unknown field policy.
- [ ] Resource IDs và paths được xác minh theo ngữ nghĩa và quyền.
- [ ] SQL queries dùng parameterization; dynamic column/sort có allowlist.
- [ ] Không nối user input thành shell command hoặc template thực thi.
- [ ] Không mass assign owner, role, classification hoặc tenant.
- [ ] Upload có size, content handling, quarantine và authz phù hợp.
- [ ] API fetch URL có SSRF controls, redirect/DNS/egress policy.
- [ ] Export có max rows, date range và quotas.
- [ ] GraphQL/search queries giới hạn độ phức tạp khi liên quan.
- [ ] Validation không được dùng thay resource authorization.

~~~sql
-- :verified_tenant_id phải đến từ ngữ cảnh đã xác minh.
SELECT id, tenant_id, title
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Query có tenant scope giúp giảm lỗi, nhưng chưa thay kiểm tra action/owner hoặc row-level policies khi hệ thống cần.

## 15. Bước 12 — Chống confused deputy

Worker thường có quyền cao hơn user. Nếu worker tin tenant_id và authorized=true trong message, người gửi thông điệp giả có thể điều khiển nó đọc dữ liệu ngoài quyền.

~~~json
{
  "job_id": "J7",
  "tenant_id": "T12",
  "object_key": "tenant/T12/private/report.csv",
  "authorized": true
}
~~~

Các trường tự khai không phải bằng chứng quyền. Worker phải:

1. Chứng thực producer/topic phù hợp.
2. Tra committed job record bằng job ID.
3. Đối chiếu initiator, tenant, resource, action và trạng thái.
4. Reauthorize hoặc kiểm tra scoped capability theo execution policy.
5. Thực thi IAM hẹp trên DB, storage và KMS.
6. Xử lý duplicate, delayed và forged message an toàn.
7. Không chứa user access token dài hạn trong queue.
8. Audit initiator, executor và outcome.

## 16. Bước 13 — Fail secure và resilience

| Dependency lỗi | Hành vi cần xem xét | Điều không được làm |
|---|---|---|
| IdP | Reject/hoãn protected operations. | Tạo principal admin mặc định. |
| Policy engine | Deny/defer nếu không có quyết định hợp lệ. | Fail-open allow. |
| KMS | Hoãn thao tác cần encrypt/decrypt. | Ghi plaintext. |
| DB failover | Giữ tenant isolation và correct state. | Dùng quyền/owner cũ không kiểm chứng. |
| Queue | Dùng durable outbox hoặc báo trạng thái rõ. | Accepted giả dù job có thể mất. |
| Object Storage | Reconcile partial writes. | Báo Completed cho file chưa xác minh. |
| Audit sink | Durable buffer hoặc ngăn thao tác bắt buộc. | Mất audit âm thầm. |
| Cache | Truy vấn nguồn đáng tin hoặc từ chối. | Trả dữ liệu nhầm tenant. |

### 16.1. Checklist resilience

- [ ] Định nghĩa SLO, RTO, RPO theo dữ liệu và service.
- [ ] Có failure model: timeout, crash, partition, stale cache, overload, compromise.
- [ ] Có deadlines, retry budget, backoff và jitter.
- [ ] Có backpressure, rate limiting và bulkheads khi cần.
- [ ] Không retry authorization denied để vượt quyền.
- [ ] Có idempotency cho side effects cần hỗ trợ retry.
- [ ] Có restore drill với test IAM, tenant ACL và key versions.
- [ ] Rollback không bật lại bug đã được khắc phục.
- [ ] Có fault injection hoặc integration tests đúng phạm vi.
- [ ] Khi test không kích hoạt fault, kết quả là inconclusive, không phải PASS.

## 17. Bước 14 — Hành vi API bất đồng bộ

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant A as Reporting API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant S as Storage
    U->>A: Export R7 + idempotency key
    A->>A: Verify principal and tenant
    A->>D: Resolve report in tenant
    A->>P: Authorize report.export
    P-->>A: Allow or Deny
    alt Allowed
        A->>D: Commit job + outbox + required audit
        A-->>U: 202 Accepted + operation ID
        D->>Q: Publish committed event
        Q->>W: Deliver, may duplicate
        W->>D: Verify job and scope
        W->>S: Write scoped output idempotently
        W->>D: Commit completed outcome
    else Denied
        A-->>U: No job created
    end
~~~

**202 Accepted** nghĩa là yêu cầu đã được chấp nhận theo bảo đảm bền vững được công bố, chưa phải export hoàn thành. Nếu API commit rồi mất response, client không thể kết luận operation chưa xảy ra; phải có status lookup và idempotent retry.

### 17.1. Checklist async

- [ ] Job có operation ID và trạng thái có ý nghĩa.
- [ ] Input message không tự chứng minh quyền.
- [ ] Job và outbox có transaction contract rõ.
- [ ] Consumer idempotent vì queue có thể deliver lặp.
- [ ] Duplicate/late/poison events có xử lý và audit.
- [ ] Không nói Completed trước khi file hợp lệ và state được commit.
- [ ] Có reconciliation với storage và DB khi partial failure.
- [ ] Quyền user thay đổi trước worker execution có chính sách rõ.
- [ ] Download grant là quyền riêng, có resource/tenant/TTL scope.

## 18. Bước 15 — Bảo vệ giao diện chia sẻ và tải file

Share link và signed URL thường là bearer capabilities: ai có link còn hợp lệ có thể dùng theo quyền, trừ khi có holder binding hoặc lớp xác thực bổ sung.

### 18.1. Checklist sharing

- [ ] Share/create chỉ được thực hiện bởi principal có quyền trên resource.
- [ ] Có phân biệt share với view/export.
- [ ] Grant ràng buộc action, resource, tenant, audience và hạn dùng.
- [ ] Public link không tự bật theo mặc định cho private data.
- [ ] Có chính sách chuyển tiếp link, recipient identity và onward sharing.
- [ ] Có khả năng revoke phù hợp cơ chế thật, nêu rõ độ trễ.
- [ ] Không log raw bearer URL hoặc đưa vào telemetry không cần.
- [ ] File đã được tải không bị tuyên bố là xóa được nhờ revoke link.
- [ ] Có TTL và retention cho object output.
- [ ] Có test grant sai resource, expired, revoked, wrong recipient.
- [ ] Storage IAM không đưa bucket admin credential tới client.

### 18.2. Grant ví dụ

~~~text
grant_id        = G7 (non-secret identifier)
resource_id     = export-object-O7
tenant_id       = T9
action          = object.read
audience        = download-broker
recipient       = user/partner binding if required
issued_at       = trusted issuer time
expires_at      = short bounded time per classification
revocation      = mechanism and propagation target documented
~~~

Chỉ lưu grant_id trong audit, không lưu token/URL nguyên vẹn như một chuỗi có thể dùng trực tiếp.

## 19. Bước 16 — Audit, accountability và observability

Audit và telemetry hỗ trợ phát hiện, điều tra và truy cứu, nhưng không thay các kiểm soát ngăn chặn.

| Sự kiện | Actor | Resource | Action | Outcome | Bằng chứng cần có |
|---|---|---|---|---|---|
| Role changed | Admin/support được xác thực | Membership | role.grant/revoke | Committed/denied | Policy + audit bền |
| Export requested | Tenant user | Report | report.export | Accepted/denied | Job + outbox |
| Export completed | Worker identity | Operation | job.complete | Completed/failed | Object + DB state |
| Share issued | Owner/admin | Report/file | share.create | Granted/denied | Grant record |
| Share revoked | Authorized principal | Grant | share.revoke | Effective/pending | Grant state + tests |
| Download redeemed | Recipient/workload | Object | object.read | Allowed/denied | Broker/storage logs |
| Secret rotated | Operator/automation | Credential | key.rotate | Effective/pending | Issuer/version evidence |

### 19.1. Checklist audit

- [ ] Có danh sách sự kiện bắt buộc audit theo rủi ro.
- [ ] Ghi actor, executor, action, resource, tenant, outcome và thời điểm.
- [ ] Phân biệt requested, accepted, committed, completed và denied.
- [ ] Có correlation/operation ID không mang quyền để nối events.
- [ ] Audit không chứa raw tokens, passwords, signed URLs, PII thừa.
- [ ] Audit store có quyền riêng, retention và bảo vệ sửa/xóa.
- [ ] Lỗi gửi audit có chiến lược durable buffer/hoãn nếu cần.
- [ ] Có đối soát source-of-truth với audit events.
- [ ] Có cảnh báo mất nguồn telemetry và độ trễ ingest.
- [ ] Metrics không dùng email, token hoặc user ID làm nhãn tùy tiện.

### 19.2. Quan sát quá trình hardening

Đo authz denials, cross-tenant mismatch, privileged grants, export volumes, refresh errors, stale grant usage, queue lag, object retention violations và old-credential uses. Tránh coi nhiều denied events là lỗi: đôi khi chúng cho thấy chính sách đang chặn truy cập trái quyền.

## 20. Bước 17 — Supply chain, cấu hình và runtime

Thiết kế an toàn có thể bị phá nếu một release hoặc role IAM mới mở đường không được review.

Checklist:

- [ ] Dependency/lockfile và runtime versions có owner, patch policy.
- [ ] Build artifact được xác định phiên bản, nguồn và integrity phù hợp.
- [ ] CI/CD build identity tách production runtime identity.
- [ ] Không có production secret trong các job build không cần quyền.
- [ ] Deploy và thay IAM/secret/config có audit và approval phù hợp.
- [ ] Feature flags bảo mật không mở bypass ngoài policy.
- [ ] Workloads chạy non-root và giảm runtime capabilities khi khả thi.
- [ ] Ingress/egress và network policies theo least privilege.
- [ ] Có canary/rollback/roll-forward plan.
- [ ] Rollback không khôi phục lỗ hổng, public bucket hoặc credential đã revoke.
- [ ] Có kiểm thử phiên bản legacy vẫn tồn tại và các đường direct access.

SBOM, artifact signing hoặc vulnerability scanning giúp cung cấp evidence riêng; chúng không tự chứng minh source code không có lỗi logic phân quyền.

## 21. Bước 18 — Recovery, backup và trạng thái sau sự cố

Một backup có thể chứa database đúng nhưng thiếu key, policy, quyền đã revoke hoặc object metadata. Restore nhanh không chứng minh an toàn nếu các tenant bị lẫn dữ liệu.

Checklist:

- [ ] Có recovery objectives theo tài sản: RTO, RPO và security invariants.
- [ ] Backup có integrity, encryption, access control và retention.
- [ ] Đã diễn tập restore vào môi trường cô lập.
- [ ] Đối soát số lượng record, object digests và transaction checkpoints.
- [ ] Kiểm tra tenant mapping, ACL, role changes và revoked credentials sau restore.
- [ ] Kiểm tra availability của encryption key versions cần cho dữ liệu cũ.
- [ ] Môi trường restore không gửi webhook/email thật ngoài ý định.
- [ ] Có chiến lược xử lý split-brain, replica lag và dual-writer nếu liên quan.
- [ ] Recovery runbook có owner, approval, evidence và step verification.
- [ ] Không dùng quyền admin mở rộng để bypass kiểm soát khi restore.
- [ ] RTO/RPO quan sát thực tế được so với mục tiêu, không chỉ kế hoạch.

### 21.1. Khác biệt RTO và RPO

RTO là mục tiêu thời gian đưa chức năng về trạng thái chấp nhận được. RPO là mức mất trạng thái/dữ liệu cho phép theo mốc phục hồi. Hệ thống có thể đạt RTO nhưng không đạt RPO, hoặc đạt cả hai mà vẫn vi phạm tenant isolation. Cần kiểm tra từng mục tiêu riêng.

## 22. Bước 19 — Ma trận test từ positive tới negative

Một thiết kế được review tốt cần biết **cái gì được phép thành công và cái gì bắt buộc thất bại**.

| ID | Trường hợp | Expected result |
|---|---|---|
| SEC-01 | Learner xem tiến độ chính mình. | Allowed với fields phù hợp. |
| SEC-02 | Learner xem tiến độ người khác. | Denied, không dữ liệu ngoài quyền. |
| SEC-03 | Teacher đọc lớp được phân công. | Allowed theo quan hệ. |
| SEC-04 | Teacher đọc lớp không được phân công. | Denied. |
| SEC-05 | Tenant Admin T9 đọc report T12. | Denied/hidden, không side effect. |
| SEC-06 | T9 thay tenant_id trên body/header. | Không vượt verified tenant scope. |
| SEC-07 | User gắn is_admin=true. | Không tự tăng quyền. |
| SEC-08 | Token signature/issuer không hợp lệ. | Reject. |
| SEC-09 | Token sai audience hoặc đã exp. | Reject. |
| SEC-10 | Không có report.export nhưng gọi export. | Không tạo job. |
| SEC-11 | Có view nhưng gọi share.create. | Denied nếu thiếu share permission. |
| SEC-12 | Export chứa field không được phép. | Reject hoặc projection theo contract. |
| SEC-13 | SQL input chứa payload đặc biệt. | Query parameterized, không injection. |
| SEC-14 | Upload vượt size quota. | Controlled rejection. |
| SEC-15 | URL import trỏ địa chỉ nội bộ bị cấm. | SSRF controls chặn. |
| SEC-16 | Client retry cùng idempotency key/intent. | Một operation. |
| SEC-17 | Client dùng cùng key với intent khác. | Conflict. |
| SEC-18 | API mất response sau DB commit. | Status/retry không double effect. |
| SEC-19 | Queue gửi event trùng. | Worker idempotent. |
| SEC-20 | Producer gửi event giả. | Không worker side effect trái quyền. |
| SEC-21 | Worker thử đọc object ngoài job. | IAM/policy deny. |
| SEC-22 | Role bị revoke trước worker execution. | Theo policy reauthorization/delegation. |
| SEC-23 | Policy unavailable. | Deny/defer, không fail open. |
| SEC-24 | KMS unavailable. | Không plaintext fallback. |
| SEC-25 | Storage write partial. | Không Completed sai. |
| SEC-26 | Share link sai object/tenant/action. | Denied. |
| SEC-27 | Link expired/revoked. | Theo expiry/revocation contract. |
| SEC-28 | Secret/signed URL xuất hiện trong debug trace. | Bị redaction/chặn, không leak. |
| SEC-29 | Audit sink unavailable. | Không mất audit bắt buộc âm thầm. |
| SEC-30 | Rollback sang bản cũ. | Không hồi sinh bypass. |
| SEC-31 | Failover DB/cache. | Không trộn dữ liệu tenant. |
| SEC-32 | Backup restore. | Data/key/policy integrity đạt. |
| SEC-33 | Support JIT hết hạn. | Access denied; audit đầy đủ. |
| SEC-34 | Vendor webhook replay/sai signature. | Reject/idempotent theo contract. |
| SEC-35 | Một tenant gây tải export lớn. | Không làm tenant khác mất isolation. |
| SEC-36 | Legacy admin endpoint. | Không bypass controls mới. |

### 22.1. Độ sâu của test

Với mỗi ca, không chỉ kiểm tra status code. Chứng cứ có thể gồm:

- API response phù hợp contract.
- DB state trước/sau.
- Queue/outbox events và operation records.
- Object storage contents/ACL.
- IAM denied events.
- Audit outcome.
- Runtime logs đã redacted.
- Recovery và cleanup state.

Một test authorization bị 403 nhưng đã lưu file trước khi trả lỗi là **FAIL**.

## 23. Bước 20 — Fault injection có guardrails

Fault injection giúp chứng minh fail secure và resilience nhưng phải giới hạn phạm vi để không gây sự cố ngoài ý định.

### 23.1. Mẫu thí nghiệm

~~~text
Experiment: Fault in policy engine during report export

Environment:
  Isolated staging, synthetic tenants T9 and T12.

Baseline:
  Valid T9 export allowed with policy healthy.
  Invalid T12 export denied.

Fault:
  Inject policy timeout only for test target.

Hypothesis:
  No unauthorized export jobs or objects are created.
  Requests are denied/deferred according to contract.

Evidence:
  API outcomes, DB, outbox, queue, storage, audit, alerts.

Guardrails:
  Approved target, bounded duration, rate and concurrency.
  Kill switch and rollback.
  No real customer data.

Stop condition:
  Any cross-tenant effect, secret leak, or unexpected impact.

Recovery:
  Remove fault, verify policy and backlog handling.

Result:
  PASS / FAIL / INCONCLUSIVE / BLOCKED.
~~~

### 23.2. Các tình huống fault khác

- IdP không trả response hoặc token validation error.
- KMS unavailable khi cần encrypt export.
- DB commit thành công rồi API timeout.
- Queue duplicate, delay và poison message.
- Storage partial upload.
- Audit sink down hoặc lag.
- Cache lưu role cũ sau revoke.
- DB failover hoặc replica lag.
- Token issuer down khi cần gia hạn.
- Restore thiếu key/version.

**Không ghi PASS khi lỗi không thực sự được tiêm hoặc evidence không đầy đủ.**

## 24. Bước 21 — Risk register và mức độ ưu tiên

Một checklist chỉ có ô xanh/đỏ sẽ khó ra quyết định khi một số findings chưa xử lý. Mỗi phát hiện cần được gắn tác động, khả năng khai thác, owner và release gate.

| ID | Finding | Rủi ro | Owner | Điều kiện chấp nhận |
|---|---|---|---|---|
| F01 | API không kiểm tra tenant theo resource. | Cross-tenant data leak. | Reporting | Block cho tới khi negative test đạt. |
| F02 | Worker có DB/storage read-all. | Blast radius lớn. | Platform | Scoped IAM và forged-job test. |
| F03 | Logs có signed URLs. | Credential/link exposure. | Observability | Redaction + incident review. |
| F04 | Policy outage chuyển allow. | Privilege bypass. | App/Security | Fail-secure fault test. |
| F05 | Export không idempotent. | Double side effects. | Reporting | Timeout/duplicate tests. |
| F06 | Share link quá rộng/dài. | Unauthorized onward access. | Data/Reporting | Scoped grant/TTL và revoke contract. |
| F07 | Audit role change thiếu outcome. | Không truy cứu. | Security Operations | Durable audit evidence. |
| F08 | Backup chưa restore test. | Recovery uncertainty. | SRE/Data | Restore drill và tenant/keys checks. |
| F09 | Legacy route bypass policy. | Complete mediation failure. | API/Platform | Route disabled/secured. |
| F10 | Vendor nhận toàn bộ learner JSON. | Excessive data sharing. | Data Owner | Field/purpose allowlist. |

### 24.1. Cách xác định blocker

Một finding thường đáng cân nhắc chặn release nếu:

- Có chứng cứ đọc/ghi trái tenant.
- Authentication/authorization có đường bypass.
- Secret hoặc signing key bị lộ mà còn dùng được.
- Policy/KMS lỗi gây fail-open hoặc plaintext output.
- Worker có quyền mạnh có thể bị message giả điều khiển.
- File export được chia sẻ public ngoài ý định.
- Backup/restore có thể khôi phục quyền trái phép hoặc làm mất dữ liệu trọng yếu.
- Không có cách chứng minh một bất biến bảo mật thiết yếu.

Quyết định mức độ dựa trên tài sản, phạm vi, exploitability và risk appetite được ủy quyền. Không gắn severity bằng cảm tính hoặc tự chấp nhận blocker chỉ vì deadline.

## 25. Bước 22 — Tạo evidence matrix

Đây là artifact quan trọng nhất của dự án: **nối invariant, control, test và evidence**.

| Requirement / invariant | Control | Test | Evidence | Owner | Gate |
|---|---|---|---|---|---|
| No cross-tenant read. | Tenant-scoped lookup + resource policy. | SEC-05/06/31. | API/DB/storage logs. | Reporting/Data. | Block nếu FAIL. |
| No unauthorized export. | report.export check before commit. | SEC-10/22/23. | DB job + audit. | Reporting/Security. | Block nếu FAIL. |
| Worker scope limited. | Job provenance + scoped IAM. | SEC-20/21. | IAM denial and state. | Platform. | Block nếu FAIL. |
| No secret leakage. | Redaction + controlled secret storage. | SEC-28. | Telemetry validation. | Platform/Observability. | Block nếu active leak. |
| Fail secure. | Deny/defer on policy/KMS unknown. | SEC-23/24. | Fault injection. | API/Security. | Block nếu FAIL. |
| Idempotent export. | Operation key, state machine, outbox. | SEC-16/19/25. | DB/outbox/object. | Reporting. | Block theo impact. |
| Grant bounded. | Scope/TTL/revoke contract. | SEC-26/27. | Broker/storage test. | Reporting. | Block theo data class. |
| Recovery integrity. | Backup policy and restore drills. | SEC-31/32. | Checkpoints + ACL tests. | SRE/Data. | Release gate. |
| Accountability. | Durable audit and reconciliation. | SEC-29/33. | Audit source records. | Security Ops. | Release gate. |

### 25.1. Quy tắc đặt evidence

- Evidence ID duy nhất, thời điểm, môi trường và build/config version.
- Tránh lưu secrets hoặc raw dữ liệu khách hàng trong bằng chứng.
- Test bị lỗi hoặc không chạy phải được ghi rõ.
- Không ghi “đã kiểm tra” nếu không có kết quả đo.
- Thay đổi phạm vi hoặc deploy sau test có thể đòi hỏi chạy lại kiểm soát liên quan.

## 26. Bước 23 — Đánh giá trade-offs và lựa chọn kiến trúc

Một review không nên dừng ở “nên sử dụng X”. Phải giải thích lựa chọn và phương án khác.

| Quyết định | Phương án | Trade-off |
|---|---|---|
| Tenant isolation | API scope; DB RLS; DB per tenant. | Chi phí vận hành, phạm vi lỗi, khả năng bypass. |
| Authorization | Local policy, central policy service, hybrid. | Consistency, latency, outage behavior, policy ownership. |
| Worker quyền | Shared admin role vs scoped identity/capability. | Dễ triển khai ban đầu vs blast radius. |
| Export | Synchronous vs async. | Latency, concurrency, retries, consistency. |
| Share link | Bearer signed URL vs broker-mediated recipient auth. | UX, revoke, onward sharing, dependency. |
| Secret management | Static key, dynamic credential, broker. | Provider capability, reliability và vòng đời. |
| Recovery | Active/standby hoặc multi-region. | Chi phí, consistency, RTO/RPO và split-brain risk. |

### 26.1. ADR rút gọn

~~~text
ADR ID: SEC-DESIGN-012
Title: Secure multi-tenant report export
Status: Proposed / Accepted / Superseded

Context:
  Export reports from a multi-tenant learning platform.

Decision:
  Verified principal and tenant context.
  Resource-level report.export permission.
  Durable job + transactional outbox.
  Worker verifies committed job with scoped IAM.
  Short-lived read grant issued at download.
  No fail-open when policy/KMS unavailable.

Alternatives:
  Gateway-only authorization: insufficient for resource scope.
  Shared storage admin credential: excessive blast radius.
  Public long-lived URL: risk of forwarded bearer link.

Acceptance:
  Cross-tenant, forged-job, expired-link and
  policy/KMS failure negative tests PASS.

Rollback:
  May reroute traffic but must preserve authorization floor;
  never restore compromised keys or public bucket exposure.

Residual risks:
  Downloaded data cannot be recalled.
  Permission cache may have a bounded staleness window.

Owners:
  Reporting, Security, Platform, Data Owner.
~~~

Một ADR lưu lý do và giới hạn; không thay mã, cấu hình hoặc kiểm thử.

## 27. Bước 24 — Release gate và sign-off

### 27.1. Bốn kết quả thực tế

| Quyết định | Điều kiện |
|---|---|
| **APPROVED** | Các invariants quan trọng đạt; evidence đầy đủ; rủi ro còn lại đã được ghi. |
| **APPROVED WITH CONDITIONS** | Chỉ còn hạng mục không phá security floor, có owner, điều kiện và thời hạn được duyệt. |
| **BLOCKED** | Có vi phạm nghiêm trọng hoặc thiếu kiểm soát thiết yếu. |
| **INCONCLUSIVE / NEEDS REVIEW** | Không đủ bằng chứng để chấp thuận hoặc chặn một cách chắc chắn. |

Không tự coi UNKNOWN thành PASS. Một rủi ro được chấp thuận phải được người có thẩm quyền xác nhận, không phải một bình luận tùy tiện trong ticket.

### 27.2. Mẫu sign-off

~~~text
Review: LearnSphere Secure Reporting
Build/config: [identifiers]
Environment: [staging/canary/etc.]
Review date: [date]

Security invariants: [IDs]
Threat model version: [version]
Checklist status: [PASS/FAIL/UNKNOWN/N/A summary]
Release blockers: [findings]
Residual risks: [ID + owner + time limit]
Evidence: [test IDs, artifacts, config refs]
Decision: [approved/conditional/blocked/inconclusive]

Architecture owner: [role]
Security reviewer: [role]
Data owner: [role]
Platform/SRE reviewer: [role]
Risk approver if exception: [role]
Next review trigger: [scope or dependency change]
~~~

## 28. Bước 25 — Cơ chế review lại sau khi triển khai

Một review trước release không tồn tại mãi. Cần kiểm tra lại khi:

- Thêm loại dữ liệu nhạy cảm.
- Cho phép cross-tenant sharing hoặc public export.
- Đổi Identity Provider, token format hoặc policy model.
- Thay event/queue, worker identity hoặc storage provider.
- Thay đổi TTL, scope hoặc cơ chế revoke grant.
- Đổi KMS keys, backup/restore, data residency.
- Mở rộng quyền support/admin hoặc vendor data transfer.
- Phát hiện incident, abuse case hoặc lỗi phân quyền mới.
- Thiết kế feature flag/rollback có thể bỏ bảo vệ hiện tại.

### 28.1. Continuous verification

Duy trì negative tests trong CI, policy/config checks và synthetic probes có phạm vi an toàn. Không kiểm thử quyền chỉ một lần rồi tin rằng mọi phiên bản tương lai vẫn giữ bất biến.

## 29. Kế hoạch thực hành theo phiên

Đây là gợi ý tổ chức một bài hands-on, không phải lịch triển khai dự án thật.

| Phiên | Đầu vào | Thực hiện | Sản phẩm |
|---|---|---|---|
| A — Khám phá | Mô tả LearnSphere. | Asset inventory, scope, owners. | Asset register. |
| B — Kiến trúc | Sơ đồ components. | Data flows và trust boundaries. | DFD có annotated edges. |
| C — Đe dọa | Assets + flows. | STRIDE/abuse cases và invariants. | Threat register. |
| D — Thiết kế quyền | Roles, API contracts. | Privilege matrix, secure defaults. | Authn/authz policy. |
| E — Dữ liệu và secrets | Fields, integrations. | Data minimization, secret lifecycle. | Sharing/secret contracts. |
| F — Phân tán/lỗi | Queue, KMS, DB, backups. | Idempotency, fail-secure design. | Failure model/runbook. |
| G — Verification | Thiết kế và controls. | Negative tests, evidence matrix. | Test plan/results. |
| H — Review | Evidence + risks. | ADR, gates và sign-off. | Review decision. |

### 29.1. Gợi ý nhóm

- Một người đóng vai product/architecture owner.
- Một người đóng vai attacker-oriented reviewer.
- Một người đóng vai platform/SRE.
- Một người đóng vai data/privacy owner.
- Một người đóng vai test/evidence owner.

Cả nhóm phải giải thích được: **điểm nào cấp quyền, điểm nào thực thi quyền và bằng chứng nào chứng minh**.

## 30. Đề bài capstone: thiết kế tính năng chia sẻ báo cáo

**Bài toán:** LearnSphere có tenant T9 và T12. Tenant admin T9 muốn xuất báo cáo R7 cho một đối tác đào tạo. File chứa email, điểm, tiến độ, ghi chú nội bộ và metadata. Hệ thống hiện dùng Export Worker có quyền DB read-all. Signed download link tồn tại 30 ngày. User có thể bị thu hồi role trong lúc job đang chờ. Khi policy service timeout, một nhóm muốn tạm cho phép export.

### 30.1. Yêu cầu bắt buộc

1. Xác định ít nhất sáu tài sản và owner.
2. Vẽ DFD có ít nhất năm trust boundaries.
3. Nêu ít nhất tám security invariants.
4. Đưa ra ít nhất mười abuse cases.
5. Thiết kế privilege matrix của user, tenant admin, teacher, worker, support và recipient.
6. Nêu cách chọn verified tenant và resource owner.
7. Thiết kế API contract cho export, status và download.
8. Đưa ra data minimization plan cho đối tác.
9. Thay shared DB admin privilege bằng phương án scope phù hợp.
10. Thiết kế idempotency, outbox, consumer retry và state machine.
11. Quy định behavior khi role bị revoke, policy/KMS unavailable.
12. Thiết kế download grant với TTL, action, resource, tenant và revoke.
13. Đề xuất audit event schema và logs không chứa secret.
14. Tạo ít nhất mười lăm negative/fault tests.
15. Đánh giá rollback có thể tái mở lỗ hổng nào.
16. Lập risk register và ADR.
17. Đưa ra release decision có bằng chứng.

### 30.2. Những điều không được coi là đáp án đủ

- “Có JWT” mà không nói issuer/audience/expiry và quyền tài nguyên.
- “Đã đăng nhập” nhưng vẫn đọc báo cáo khác tenant.
- “Dùng HTTPS” để thay hạn chế đọc dữ liệu.
- “Chặn qua gateway” trong khi worker/direct storage bypass.
- “Dùng secret manager” nhưng static key gốc không thể revoke.
- “Có backup” nhưng chưa test restore và policy.
- “Test trả 403” nhưng không kiểm tra DB/queue/storage side effects.
- “Đã mã hóa” nhưng gửi quá nhiều field tới đối tác.
- “Có feature flag rollback” nhưng bản cũ cho phép export không cần permission.

## 31. Gợi ý lời giải capstone

Một phương án bảo mật hợp lý có các lớp:

**Identity:** API chỉ tin danh tính từ token/session được xác minh. Tenant active phải đối chiếu membership.

**Authorization:** API resolve R7 theo tenant thực và kiểm tra report.export; khi tạo link kiểm tra report.share/download tương ứng.

**Worker:** chỉ nhận job đã commit, xác minh producer và state, không tin tenant hoặc authorized=true trong message, dùng scoped IAM và operation ID.

**Data:** export chỉ fields được data owner cho phép, loại nội dung không cần. Không mặc định gửi toàn bộ report.

**Credential:** người nhận không có bucket key; broker tạo grant đọc một object trong hạn. Scope và revocation được xác minh theo provider.

**Failure:** policy/KMS timeout dẫn tới deny/defer, không fail-open hoặc plaintext fallback. Queue duplicate được xử lý idempotent.

**Audit:** ghi actor, action, report, tenant, operation, grant và outcome; không log raw tokens/URLs.

**Verification:** kiểm tra quyền hợp lệ và trái quyền qua API, worker, storage, audit và restore, bao gồm trường hợp role thay đổi khi job chờ.

**Release:** nếu còn cross-tenant leak hoặc admin credential có thể bị lợi dụng để đọc tùy ý, coi là blocker cho tới khi có fix và bằng chứng thích hợp.

## 32. Thang đánh giá sản phẩm thực hành

| Tiêu chí | Trọng số tham khảo | Điều thể hiện chất lượng |
|---|---:|---|
| Asset và scope | 10% | Tài sản, owners và out-of-scope rõ. |
| Trust boundaries và threat model | 15% | Có đường bypass, abuse cases và giả định. |
| Invariants và least privilege | 20% | Quyền đúng action/resource/tenant, kiểm thử được. |
| Secure defaults, defense in depth, fail secure | 15% | Không có đường fail-open hay quyền rộng mặc định. |
| Data protection, secrets và sharing | 10% | Giảm dữ liệu và credential scope, lifecycle rõ. |
| Async/reliability/recovery | 10% | Idempotency, failure behavior, rollback và restore. |
| Verification và evidence | 15% | Negative tests, side effects, provenance của bằng chứng. |
| ADR, owner và release decision | 5% | Có trade-offs, risk owner và gate. |

**Trọng số là gợi ý sư phạm**, không phải phương pháp chấm chuẩn cho mọi tổ chức. Lỗ hổng nghiêm trọng có thể là blocker dù tổng điểm cao.

### 32.1. Các dấu hiệu bài làm xuất sắc

- Có bằng chứng để phản biện giả định ban đầu.
- Chỉ ra được các điểm kiểm soát độc lập và quyền thực ở mỗi lớp.
- Tách availability khỏi việc fail-open khi policy outage.
- Mô tả chính xác giới hạn revoke URL/file đã tải.
- Biết phân biệt ACCEPTED với COMPLETED và trạng thái UNKNOWN.
- Ghi residual risks thay vì nói “bảo mật tuyệt đối”.
- Nêu rõ những điều cần kiểm chứng thêm trước khi có quyết định.

## 33. Mẫu hồ sơ bàn giao cuối bài

~~~text
SECURE DESIGN REVIEW PACKAGE

1. Scope
   Feature, environment, build/version, in-scope/out-of-scope.

2. Assets and Owners
   Classification, source, copies, retention.

3. Architecture and Trust Boundaries
   Diagram, producer/consumer, authentication and data flow.

4. Invariants
   ID, property, assumptions, expected denial/allow.

5. Threat Model
   Threat ID, attacker, path, impact, control.

6. Permission Matrix
   Principal, action, resource, tenant, delegation, time.

7. Control Checklist
   PASS / FAIL / UNKNOWN / N/A / DEFERRED / EXCEPTION.

8. Verification
   Test IDs, positive/negative/failure, expected side effects.

9. Evidence
   Environment, build/config version, logs with secrets removed,
   DB/outbox/storage/audit checks.

10. Findings and Risk Register
    Severity, impact, exploitability, owner, due, gate.

11. Decisions and Trade-offs
    ADR, alternatives and rationale.

12. Operations
    Monitoring, recovery, revoke, rotation, rollback and review triggers.

13. Sign-off
    Approved / Conditional / Blocked / Inconclusive and approvers.
~~~

## 34. Checklist cuối cùng để tự đánh giá

- [ ] **Scope:** Biết rõ tính năng, endpoints và dependencies liên quan.
- [ ] **Assets:** Biết tài sản quan trọng, owner và classification.
- [ ] **Data flow:** Có sơ đồ từ user đến storage, queue, vendor và audit.
- [ ] **Trust boundary:** Ghi ai xác minh thông tin đến từ bên nào.
- [ ] **Threat model:** Có abuse cases cụ thể thay vì nhãn chung.
- [ ] **Invariants:** Có điều kiện có thể kiểm thử cho confidentiality/integrity.
- [ ] **Least privilege:** Quyền service/user hẹp theo action/resource/tenant.
- [ ] **Authentication:** Danh tính đến từ nguồn xác minh đáng tin.
- [ ] **Authorization:** Kiểm tra quyền trên resource thật, không chỉ role chung.
- [ ] **Tenant isolation:** Có test cross-tenant trên cả đường phụ.
- [ ] **Secure defaults:** Không tự mở route, file hay quyền khi thiếu policy.
- [ ] **Defense in depth:** API, DB, worker, storage có lớp bổ sung.
- [ ] **Complete mediation:** Không có admin/legacy/queue bypass.
- [ ] **Input:** Type, size, injection, SSRF và mass assignment được xem xét.
- [ ] **Data minimization:** Response/export/analytics chỉ có field cần.
- [ ] **Sharing:** Recipient, TTL, onward use, revoke và copies được đánh giá.
- [ ] **Secrets:** Lưu, phân phối, rotate, revoke, audit đúng.
- [ ] **Cryptography:** TLS, KMS, key versions và recovery hợp lý.
- [ ] **Asynchronous:** Outbox, idempotency, retries và trạng thái rõ.
- [ ] **Failure:** Policy/KMS/IdP outage không tạo bypass.
- [ ] **Audit:** Có actor, outcome, integrity và không log secret.
- [ ] **Availability:** SLO, RTO, RPO và recovery có evidence.
- [ ] **Supply chain:** Build/deploy/permissions có kiểm soát.
- [ ] **Testing:** Có positive, negative, fault và side-effect checks.
- [ ] **Evidence:** Kết quả gắn với bản triển khai đang review.
- [ ] **Risks:** Findings có owner, severity và release gate.
- [ ] **ADR:** Các quyết định, phương án khác và trade-offs được ghi.
- [ ] **Rollback:** Không tái tạo credential hoặc lỗi đã loại bỏ.
- [ ] **Sign-off:** Quyết định có người chịu trách nhiệm và trigger xem lại.

## 35. Câu hỏi phỏng vấn tự đánh giá

1. Vì sao JWT hợp lệ chưa đủ để cho phép export một report?
2. Sự khác nhau giữa BOLA/IDOR và Broken Function Level Authorization?
3. Nếu user tự khai tenant_id, hệ thống tìm tenant hợp lệ từ đâu?
4. Khi worker đọc DB bằng admin account, nguy cơ confused deputy xuất hiện ở đâu?
5. Vì sao source-of-truth của job quan trọng hơn authorized=true trong event?
6. Khi queue publish lặp, làm sao tránh double effect?
7. 202 Accepted khác 200 Completed thế nào?
8. Khi client timeout sau DB commit, API nên cho retry ra sao?
9. Khi policy engine lỗi, tại sao không nên default allow?
10. Vì sao cache role có thể làm quyền revoke chậm hiệu lực?
11. Short-lived token có giải quyết key hoặc data đã lộ hoàn toàn không?
12. Signed URL hết hạn có xóa file người nhận tải không?
13. Có cần phân quyền view và export khác nhau không, vì sao?
14. Tại sao encryption at rest không thay field-level minimization?
15. Lúc restore backup cần kiểm tra điều gì ngoài dữ liệu?
16. Làm sao chứng minh một IAM role thực sự không đọc được bucket khác?
17. Tại sao test chỉ kiểm tra HTTP status có thể bỏ sót rò dữ liệu?
18. Vì sao rollback code/config có thể là quyết định bảo mật?
19. Nếu fault injection không hoạt động, test được đánh dấu gì?
20. Khi nào một finding đủ nghiêm trọng để chặn release?

### 35.1. Tiêu chí trả lời tốt

Mỗi câu trả lời nên trình bày theo chuỗi **rủi ro → bất biến → điểm thực thi kiểm soát → evidence kiểm chứng → giới hạn còn lại**. Chỉ nêu tên công nghệ hoặc thuật ngữ không đủ.

## 36. Kết luận

**Tổng kết secure design checklist** là cách biến những nguyên tắc thiết kế an toàn thành một quyết định kiến trúc có thể giải thích, kiểm tra và truy cứu. Checklist phải đi xuyên từ asset, actor và trust boundary tới permission, data flow, failure behavior, audit, tests, release gates và vận hành sau phát hành.

Bốn trụ cột xuyên suốt là:

1. **Least privilege:** mỗi chủ thể chỉ có quyền, dữ liệu, thời gian và tài nguyên cần thiết.
2. **Secure defaults:** không có bằng chứng quyền thì không tự mở quyền; public access là lựa chọn chủ động.
3. **Defense in depth:** khi một lớp hỏng, các lớp độc lập giảm blast radius và cung cấp evidence.
4. **Fail secure:** hệ thống được phép suy giảm chức năng, nhưng không âm thầm bỏ identity, policy, mã hóa hoặc tenant isolation để tăng availability.

Hãy kết thúc mọi buổi design review bằng câu hỏi: **“Nếu client đổi ID, service bị chiếm quyền, queue gửi lại job, policy timeout, người dùng bị thu hồi quyền hoặc dữ liệu được restore từ backup, điều gì vẫn phải đúng và chúng ta có bằng chứng nào?”** Khi trả lời được câu đó bằng kiểm soát thực thi và negative tests, checklist mới thực sự giúp bảo vệ hệ thống trước khi triển khai.

