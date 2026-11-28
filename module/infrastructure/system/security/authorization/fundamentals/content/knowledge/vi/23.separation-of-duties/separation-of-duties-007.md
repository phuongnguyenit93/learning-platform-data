# Admin và auditor tách nhau — Separation of duties trong hệ thống phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **separation of duties (SoD)** và lý do phải **tách quyền quản trị hệ thống** khỏi **quyền kiểm toán độc lập**, không coi một role `admin` là quyền vượt mọi policy.
2. Phân biệt **static SoD** (ngăn tổ hợp role xung đột ngay khi cấp) và **dynamic SoD** (ngăn một actor thực hiện các bước xung đột trong cùng giao dịch/quy trình).
3. Xây dựng ma trận **admin – auditor – approver – role steward**, thiết kế quyền đọc audit, ghi nhận phát hiện và thay đổi cấu hình theo nguyên tắc **least privilege**, đúng tenant và đối tượng.
4. Enforce SoD tại **PEP/PDP/PIP trên server**, chống tự cấp role, giả danh auditor, sửa/xóa audit trail, tự phê duyệt thay đổi và dùng đặc quyền hạ tầng vượt chính sách.
5. Triển khai kiểm soát ở API, database, audit pipeline, approval workflow, break-glass; xây dựng code TypeScript/SQL, audit và kiểm thử fail closed, TOCTOU, multi-tenant.

## 1. Vì sao admin và auditor nên tách nhau?

Trong một hệ thống đa tenant, **admin** thường cấu hình hệ thống, quản lý tài khoản, gán một số quyền và vận hành dịch vụ. **Auditor** kiểm tra những thay đổi đó có đúng chính sách hay không, theo dõi log, đánh giá bằng chứng và ghi phát hiện độc lập.

Nếu một người hoặc cùng một tập credential vừa **thực hiện thay đổi**, vừa **kiểm soát toàn bộ bằng chứng về thay đổi**, khả năng phát hiện lỗi và lạm dụng sẽ giảm. Người có quyền sai có thể cố tình chỉnh sửa cấu hình rồi xóa hoặc che log liên quan.

**Separation of duties** phân chia những chức năng có xung đột lợi ích để một chủ thể không thể **tự thực hiện, tự phê duyệt và tự kiểm toán** một hoạt động nhạy cảm khi chính sách yêu cầu kiểm soát độc lập.

### Ví dụ ngắn

Giả sử tenant `T-A` có:

- Minh: `tenant_admin`, phụ trách cấu hình và quyền thành viên.
- Lan: `auditor`, được xem log đã phân quyền và ghi báo cáo kiểm toán.
- Hà: `change_approver`, độc lập phê duyệt thay đổi nhạy cảm.

Minh đề xuất vô hiệu hóa một rule bảo vệ dữ liệu. Policy yêu cầu Hà phê duyệt trước khi API thực hiện, và log có độ tin cậy được gửi tới vùng lưu trữ mà Minh **không thể sửa/xóa**. Lan có thể kiểm tra ai đề xuất, ai phê duyệt, những gì thật sự được cập nhật và có phát sinh lỗi hay không.

**Điểm mấu chốt:** Auditor không nhất thiết là người phê duyệt mọi thay đổi. Trong mô hình này, approver là vai trò riêng để vừa bảo toàn **tính độc lập của kiểm toán**, vừa tránh để auditor có quyền thay đổi hệ thống họ đang kiểm tra.

### SoD là một lớp authorization, không chỉ là biểu đồ nhân sự

~~~text
Subject:  Minh, tenant_admin tại T-A
Action:   tenant.securitySetting.update
Resource: cấu hình bảo mật C-1 của T-A
Context:  change request CR-18, approval còn hiệu lực

PERMIT khi:
  Minh có quyền update ở T-A
  AND C-1 thật sự thuộc T-A
  AND CR-18 áp đúng phiên bản/nội dung thay đổi
  AND approver là người khác và có quyền phê duyệt
  AND audit obligation có thể được thực hiện đáng tin
  AND các ràng buộc khác đều đạt

Minh không được dùng quyền admin để giả mình là auditor,
tự xác nhận CR-18 hay xóa audit event.
~~~

SoD gắn với **subject – action – resource – context**, RBAC/ABAC, tenant, đối tượng và vòng đời giao dịch. Đăng nhập thành công chỉ giúp biết **ai đang gọi**; nó không tự cấp quyền thực hiện các hành động có xung đột.

## 2. Phân biệt vai trò và nhiệm vụ

Một thiết kế tối thiểu có thể gồm:

| Role | Nhiệm vụ chính | Quyền thường được xem xét cấp | Không nên mặc nhiên có |
| --- | --- | --- | --- |
| `tenant_admin` | Vận hành tenant và cấu hình được ủy quyền | `tenant.settings.read`, `tenant.settings.update`, `membership.invite` | Sửa/xóa audit gốc, tự cấp mọi role, tự duyệt thay đổi nhạy cảm |
| `auditor` | Đánh giá độc lập, tra cứu bằng chứng, lập phát hiện | `audit.events.read`, `audit.finding.create` | Sửa security settings, sửa/xóa audit events, tự thay đổi policy đang được kiểm toán |
| `change_approver` | Phê duyệt các change request phù hợp hạn mức/phạm vi | `change.approve` | Trở thành người yêu cầu và tự phê duyệt cùng change |
| `security_role_steward` | Quản trị quy trình cấp role nhạy cảm được ủy quyền | `privilegedRole.request` hoặc `privilegedRole.grant` theo kiểm soát riêng | Vượt SoD, tự cấp quyền không được phép, sửa log |
| `viewer` | Đọc dữ liệu thông thường trong phạm vi được cấp | `tenant.settings.read` hoặc quyền đọc phù hợp | Admin write, audit investigation, role grant |

Đây là một **ma trận minh họa**, không có role “chuẩn” áp dụng cho mọi doanh nghiệp. Trong môi trường nhỏ, một người có thể mang nhiều nhiệm vụ vào các thời điểm khác nhau, nhưng phải có **quy tắc xung đột, điều kiện kích hoạt, phê duyệt và audit** tương ứng.

### Auditor đọc audit log, không phải sở hữu log

Hệ thống nên phân biệt:

~~~text
audit.events.read       -> đọc sự kiện trong scope được phép
audit.finding.create    -> tạo nhận xét/phát hiện độc lập
audit.report.publish    -> công bố báo cáo theo quy trình

audit.events.append     -> chỉ audit ingestion service đáng tin
audit.events.update     -> không mở qua API thông thường
audit.events.delete     -> không mở qua API thông thường
audit.retention.change  -> quy trình chuyên biệt, hai bên kiểm soát
~~~

Một auditor có thể sửa **bản nháp báo cáo của chính mình** theo policy, nhưng không được **sửa bằng chứng gốc**. Admin có thể truy cập một số metadata vận hành để khắc phục sự cố, song **không đồng nghĩa được đọc tất cả nội dung điều tra hoặc xóa dấu vết**.

## 3. SoD khác least privilege và deny by default thế nào?

Ba nguyên tắc hỗ trợ nhau:

| Nguyên tắc | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Least privilege** | Mỗi role chỉ có permission cần thiết | Admin tenant không có `audit.events.delete` |
| **Separation of duties** | Ngăn một actor kiểm soát các bước xung đột | Người đề xuất change không được tự approve change đó |
| **Deny by default** | Thiếu Permit cuối cùng thì không thực thi | Function `audit.events.update` không có rule Allow nên bị chặn |

SoD không giải quyết toàn bộ authorization. Một auditor hợp lệ ở `T-A` vẫn không được truy cập log `T-B` nếu chưa có phạm vi ủy quyền phù hợp. Một admin được phép sửa cấu hình không được sửa mọi field trong tài liệu nhạy cảm hoặc tự chuyển ownership của khách hàng khác.

## 4. Static SoD: tách tổ hợp role xung đột

**Static SoD (SSoD)** được kiểm tra **khi gán/duy trì role**. Một chính sách có thể cấm user giữ đồng thời `tenant_admin` và `auditor` **trong cùng tenant và phạm vi kiểm toán**.

~~~text
SSoD ví dụ:
  NOT (
    activeRole(user, T-A, tenant_admin)
    AND activeRole(user, T-A, auditor)
  )
~~~

Nếu Minh đang là `tenant_admin` active tại `T-A`, một yêu cầu gán `auditor` cho Minh tại chính `T-A` phải bị từ chối hoặc đi qua quy trình chuyển nhiệm vụ **thu hồi role cũ, vô hiệu hóa session cũ, hoàn tất điều kiện thời gian chờ nếu cần, rồi mới cấp role mới**.

### Phạm vi xung đột quan trọng

Giả sử Minh là admin `T-A` nhưng được đề xuất làm auditor `T-B`:

- Với chính sách **SoD chỉ theo tenant**, việc có hai role ở hai tenant có thể hợp lệ.
- Nếu Minh có quyền **hạ tầng toàn hệ thống** cho phép sửa dữ liệu/log của `T-B`, việc làm auditor `T-B` vẫn có thể không độc lập, dù role ứng dụng không trùng.
- Nếu kiểm toán cần độc lập ở **cấp toàn công ty hoặc platform**, policy có thể cấm một tổ hợp role rộng hơn phạm vi tenant.

Do đó, phải xác định **xung đột tại mức tenant, tổ chức, tài nguyên, nhóm dịch vụ hay platform**, thay vì chỉ so hai chuỗi role.

### Role hierarchy và group assignment

Nếu `platform_admin` kế thừa permission của `tenant_admin`, hoặc group `operations` cấp ngầm `audit.events.admin`, SoD phải đánh giá **quyền hiệu lực** sau role hierarchy/group membership. Chỉ kiểm tra hai role được gán trực tiếp có thể bỏ sót quyền tương đương xuất phát từ role khác.

### Role theo thời gian

Role bị suspended hoặc hết hạn không còn là assignment active. Tuy nhiên, **chỉ xóa role trong database chưa chắc chặn được session/token cũ** nếu token đang mang claim quyền lâu hạn. Quy trình chuyển nhiệm vụ cần thu hồi session, cache hoặc token theo cơ chế phù hợp.

## 5. Dynamic SoD: tách người thực hiện các bước của cùng giao dịch

**Dynamic SoD (DSoD)** xét **ai đã làm những bước nào trong một giao dịch**, thường khi chạy action thực tế.

Ví dụ workflow nhạy cảm:

~~~mermaid
flowchart TD
    A["Minh tạo change request CR-18"] --> B["Pending independent approval"]
    B --> C{"Approver khác người yêu cầu và đủ quyền?"}
    C -->|Không| X["Deny / không thực thi"]
    C -->|Có| D["Hà phê duyệt đúng change/version"]
    D --> E["Admin PEP kiểm lại role + approval + status"]
    E --> F{"Final Permit?"}
    F -->|Không| X
    F -->|Có| G["Commit thay đổi + audit/outbox"]
    G --> H["Lan (auditor) xem bằng chứng và ghi finding"]
~~~

Một actor có thể đồng thời có **permission đề xuất và permission phê duyệt** trong các quy trình khác nhau, nhưng policy **cấm người đó tự phê duyệt change của mình**. Đây là DSoD, ngay cả khi không áp dụng SSoD ở cấp role.

~~~text
PERMIT change.approve IF
  actor authenticated
  AND activeMembership(actor, change.tenantId)
  AND hasPermission(actor, change.tenantId, change.approve)
  AND change.status == pending
  AND change.requestedBy != actor.id
  AND change content/hash/version đúng bản cần phê duyệt
  AND actor không bị loại vì xung đột lợi ích bổ sung

ELSE: không phê duyệt.
~~~

**Không so `displayName` hay email thay cho ID bất biến** để xác định hai người độc lập. Khi có impersonation, delegation hoặc service account, phải kiểm tra **actor thực**, **effective subject**, người ủy quyền và những ràng buộc liên quan; nếu không một admin có thể hành động hai lần dưới hai danh tính biểu kiến.

### Maker–checker khác auditor độc lập

Người **checker/approver** có thể là Hà, chịu trách nhiệm cho phép thực thi thay đổi. Người **auditor** là Lan, đánh giá sau đó bằng chứng và chất lượng kiểm soát. Có thể cần tách cả ba: **maker – checker – auditor**.

Một công ty có thể cho auditor tham gia phê duyệt trong trường hợp đặc biệt, nhưng nếu vậy cần đánh giá lại **tính độc lập của người kiểm toán chính hoạt động họ đã phê duyệt**. Không mặc định auditor phải ký duyệt mọi thao tác admin.

## 6. Các xung đột cụ thể giữa admin và auditor

| Hành động nhạy cảm | Nguy cơ nếu cùng actor kiểm soát | Quy tắc đề xuất |
| --- | --- | --- |
| Thay đổi security policy | Tự mở quyền rồi hợp thức hóa bằng báo cáo | Admin triển khai theo approval độc lập, auditor chỉ kiểm bằng chứng |
| Cấp role `auditor` | Admin tự nhận danh tính auditor để che giấu hành vi | Role steward/approval riêng, kiểm SSoD |
| Cấp role `tenant_admin` | Auditor tự mở quyền thay đổi hệ thống mình kiểm toán | Kiểm conflict cả role trực tiếp và thừa kế |
| Xóa/sửa audit log | Che dấu thao tác trái quyền | Không cấp update/delete; lưu bất biến và phân quyền storage |
| Đổi retention audit | Rút ngắn thời gian giữ bằng chứng | Policy thay đổi retention riêng, review độc lập, audit |
| Đổi đồng hồ hệ thống | Làm sai timestamp hoặc trật tự sự kiện | Nguồn thời gian đáng tin, phát hiện lệch, hạn chế quyền |
| Thay log pipeline | Có thể tạm ngừng ghi log trước hành động nhạy cảm | Phân quyền triển khai, health/alert, kiểm soát phá hủy |
| Tự approve change | Vô hiệu hóa kiểm soát hai người | DSoD: requester khác approver |
| Sửa finding/report sau khi công bố | Che bỏ kết luận | Version/append-only publication, quyền sửa theo workflow |
| Impersonate auditor | Dùng quyền read investigation hoặc tạo finding giả | Impersonation có scope, actor thật, audit, thường cấm cho admin |
| Quản trị KMS của audit | Đọc/sửa/giả mạo chuỗi sự kiện qua quyền kỹ thuật | Tách key/storage operator và audit reader, least privilege |

**Tách role trong database ứng dụng là chưa đủ** nếu admin vẫn nắm credential trực tiếp để `DELETE FROM audit_events`, quản lý toàn bộ bucket log hoặc thay khóa ký mà không có kiểm soát độc lập.

## 7. Tách quyền ở ứng dụng **và** hạ tầng

Một thiết kế thực tế phải xét nhiều tầng:

| Tầng | Admin có thể cần | Auditor có thể cần | Tách quyền ra sao? |
| --- | --- | --- | --- |
| Application API | Quản lý cấu hình/tenant member trong scope | Tra cứu audit events, tạo finding | Tách action, PEP theo tenant |
| Identity/IAM | Đề xuất gán role thông thường | Không tự gán admin/auditor | Role steward và cấp quyền nhạy cảm độc lập |
| Database | Sửa bảng cấu hình cần thiết | Read-only view log được phân quyền | Không cấp DB owner/superuser chung cho vai trò này |
| Audit collector | Gửi sự kiện hoặc kiểm pipeline health | Tra cứu bằng chứng đã xác minh | Ingestion append-only, reader riêng |
| Object storage | Khả năng vận hành bucket app | Đọc log theo quyền | Retention lock/WORM theo yêu cầu, không để admin xóa |
| KMS/key management | Key ứng dụng trong scope | Không tự có quyền giải mã mọi secret | Tách quyền dùng/đổi/xóa khóa audit và approval |
| Monitoring | Sửa một phần alert vận hành theo policy | Xem alert, xác nhận phát hiện | Audit mọi thay đổi rule cảnh báo |
| Incident response | Break-glass hạn chế khi sự cố | Independent review hậu sự cố | TTL, giám sát và không làm mất bằng chứng |

Không phải công nghệ nào cũng có khả năng bất biến mạnh. **WORM/retention lock, object versioning, append-only APIs và remote replication** đều có giới hạn/tham số khác nhau. Phải thiết kế theo đối thủ có thể có quyền gì: application admin, database owner, cloud storage admin hay quản trị viên gốc toàn hạ tầng.

### Tại sao “admin không có nút Delete Log” vẫn chưa đủ?

Nếu admin có quyền database superuser hoặc quyền sửa cấu hình collector, họ có thể:

1. Vô hiệu hóa ghi audit.
2. Thực hiện change trái quyền.
3. Xóa hoặc chỉnh dòng log.
4. Bật lại audit và quan sát UI như không có sự cố.

Vì vậy, ranh giới độc lập nên nằm ở **credential và quyền hạ tầng**, không chỉ UI. Các cơ chế phát hiện gián đoạn logging và kiểm tra tính toàn vẹn phải ngoài quyền đơn phương của người bị kiểm toán.

## 8. Audit trail đáng tin không đồng nghĩa “không ai có thể gian lận”

Một audit trail hữu ích nên trả lời:

- **Ai** thực hiện request: actor thực, effective subject nếu có?
- **Làm gì**: action/permission chuẩn, resource, tenant, field?
- **Theo policy nào**: version, rule, effect, reason code?
- **Được ai phê duyệt**: change request, approver, thời hạn?
- **Thực thi ra sao**: ghi DB thành công, conflict hay hoàn toàn không chạy?
- **Bằng chứng có thể bị sửa không**: ai có quyền append, read, change retention, delete?

### Mô hình dữ liệu sự kiện

~~~json
{
  "eventId": "evt-301",
  "requestId": "req-301",
  "actorId": "user-minh",
  "effectiveSubjectId": "user-minh",
  "action": "tenant.securitySetting.update",
  "resourceId": "C-1",
  "tenantId": "T-A",
  "policyId": "security-setting-update.v2",
  "decision": "Permit",
  "approvalId": "CR-18",
  "approvedBy": "user-ha",
  "executionOutcome": "Succeeded",
  "resourceVersionBefore": 4,
  "resourceVersionAfter": 5,
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Sự kiện này là ví dụ. Không ghi token, password, private key hoặc toàn bộ giá trị secret vào log. Nếu cần chứng minh chính xác thay đổi, có thể ghi **hash/digest của diff đã chuẩn hóa**, version hoặc đường dẫn tới bản ghi change được lưu có kiểm soát; digest không nên được xem là cách bảo mật nội dung có độ entropy thấp.

### Decision và execution outcome khác nhau

~~~text
Authorization decision: Permit
Execution outcome:    Conflict (không commit)

Authorization decision: Deny
Execution outcome:    NotExecuted

Authorization decision: Permit
Execution outcome:    Succeeded
~~~

Một log chỉ ghi “đã Permit” **không chứng minh thay đổi đã commit**. Auditor phải đối chiếu kết quả thực thi, version dữ liệu và event pipeline để đánh giá bằng chứng.

### Append-only, WORM và hash-chain

- **Append-only interface:** collector cho ghi thêm, không expose API sửa/xóa event đã nhận.
- **WORM/retention lock:** hạn chế thay đổi/xóa bản ghi trong thời gian được đặt theo năng lực storage, quyền và cấu hình.
- **Hash chain/signature:** giúp *phát hiện* chỉnh sửa hoặc thay thứ tự các event nếu khóa/điểm kiểm chứng được quản lý độc lập.
- **Independent replication/anchoring:** đưa hash root hoặc bản sao tới vùng nằm ngoài quyền admin bị kiểm toán.
- **Monitoring:** cảnh báo log ingestion bị tắt, thay đổi retention, mất chuỗi sequence hoặc lệch đồng hồ.

**Hash chain riêng lẻ không bảo đảm không thể xóa log**: nếu một actor có quyền sửa cả log, hash root và khóa thì họ có thể dựng lại chuỗi giả. Đảm bảo phụ thuộc vào **phân tách quyền quản trị, khóa, nguồn kiểm chứng và cơ chế lưu trữ**.

## 9. Kiến trúc quản trị và kiểm toán độc lập

~~~mermaid
flowchart LR
    A["Tenant Admin"] -->|Change request| C["Admin API / PEP"]
    P["Independent Approver"] -->|Approve theo scope| W["Change Workflow"]
    C --> D["PDP: RBAC + SoD + tenant + approval"]
    W --> D
    D -->|Permit cuối cùng| S["Config Service + DB"]
    S -->|Trusted events/outbox| I["Audit Ingestion Service"]
    I --> L["Protected Audit Store"]
    U["Auditor"] -->|audit.events.read| E["Audit Reader API / PEP"]
    E -->|Read-only scoped| L
    U -->|audit.finding.create| F["Separate Findings Store"]
    C -->|Denied attempt metadata| I
~~~

**Admin API** và **Audit Reader API** có thể chạy trên cùng nền tảng nhưng phải dùng **policy/action riêng và credential/storage privileges riêng**. Reviewer/auditor không có đường ghi vào original audit event. Bản ghi finding là **nhận định kiểm toán**, không làm thay đổi event gốc.

### Request lifecycle mẫu

~~~mermaid
sequenceDiagram
    participant M as Minh / Admin
    participant E as Admin API / PEP
    participant I as Role + Approval PIP
    participant D as PDP
    participant B as Config DB
    participant L as Protected Audit
    participant U as Lan / Auditor
    M->>E: PATCH setting C-1 / CR-18
    E->>E: Authenticate actor + resolve tenant/resource
    E->>I: Active role, SoD, approval + version
    I-->>E: Verified data
    E->>D: subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate
    alt Permit cuối cùng
        E->>B: Transaction conditional update + outbox
        B-->>E: Commit hoặc Conflict
        B-->>L: Audit ingestion/reconciliation
        E-->>M: Kết quả
    else Không có Permit
        E-->>M: Không thực thi
    end
    U->>L: Read-only qua Audit PEP
    L-->>U: Scoped immutable events
~~~

Mũi tên database → audit store trong sơ đồ biểu diễn **pipeline được thiết kế**, không khẳng định hai hệ thống tự commit nguyên tử. Cần xử lý **event delivery, độ bền, retry, ordering, idempotency và phát hiện gap**. Nếu policy đòi bằng chứng audit bền vững **trước khi thay đổi có hiệu lực**, chỉ dùng consumer bất đồng bộ không có biện pháp bảo đảm bổ sung có thể chưa đủ.

## 10. Policy cho admin và auditor

Một policy có thể định nghĩa theo các nhóm action sau:

~~~text
tenant.settings.read
tenant.settings.update
membership.invite
membership.grantRole
change.approve
audit.events.read
audit.finding.create
audit.report.publish
privilegedRole.grant
audit.retention.change
~~~

### Admin thay đổi cài đặt nhạy cảm

~~~text
PERMIT tenant.settings.update IF
  authenticated(actor)
  AND activeMembership(actor, setting.tenantId)
  AND roleGrants(actor, setting.tenantId, tenant.settings.update)
  AND actor không có conflict SoD trong phạm vi áp dụng
  AND verifiedTenantContext == setting.tenantId
  AND approvedChange.tenantId == setting.tenantId
  AND approvedChange.resourceId == setting.id
  AND approvedChange.action == tenant.settings.update
  AND approvedChange.requestedBy == actor.id
  AND approvedChange.approvedBy != actor.id
  AND approver có thẩm quyền hợp lệ tại thời điểm xét
  AND approvedChange còn hiệu lực và khớp proposed diff/version
  AND mandatory audit obligation khả dụng

ELSE: không cập nhật.
~~~

Không phải **mọi** cài đặt đều bắt buộc hai người duyệt: sản phẩm có thể chia `normal setting` và `security-critical setting`. Với action nhạy cảm, hãy mô tả rõ bước approval và trường cần match; không mở nhánh “admin có quyền nên bỏ qua approval”.

### Auditor đọc audit events

~~~text
PERMIT audit.events.read IF
  authenticated(actor)
  AND activeMembership(actor, auditRecord.tenantId)
  AND roleGrants(actor, auditRecord.tenantId, audit.events.read)
  AND actor không có conflict SoD áp dụng
  AND verifiedTenantContext == auditRecord.tenantId
  AND validAuditCase(actor, auditRecord.tenantId, scope)
  AND field-level projection phù hợp

ELSE: không tiết lộ auditRecord.
~~~

Một auditor có thể cần quyền xem audit của nhiều tenant; đó phải là **scope rõ trong assignment/case**, không phải “có role auditor ở một tenant thì xem mọi tenant”. Audit có thể chứa dữ liệu nhạy cảm về user, địa chỉ IP và request; cần masking, retention và mục đích hợp lệ.

### Auditor tạo finding

~~~text
PERMIT audit.finding.create IF
  authenticated(actor)
  AND validAuditCase(actor, tenant, scope)
  AND roleGrants(actor, tenant, audit.finding.create)
  AND immutableEventReference thuộc scope được phép
  AND không thay đổi source audit event

ELSE: không tạo finding.
~~~

Finding là **tài nguyên riêng** với owner, trạng thái và permission riêng (draft/published, comment, retract). Không được chỉnh sửa event gốc chỉ để “sửa kết luận”.

### Grant role

~~~text
PERMIT membership.grantRole IF
  authenticated(actor)
  AND roleGrants(actor, targetTenant, membership.grantRole)
  AND activeMembership(actor, targetTenant)
  AND targetUser hợp lệ trong targetTenant
  AND requestedRole thuộc grantableRoles(actor, targetTenant)
  AND tổ hợp role hiệu lực mới không vi phạm SSoD
  AND không self-escalation hoặc bypass approval
  AND step-up/independent approval đạt nếu role nhạy cảm

ELSE: không gán role.
~~~

**Quyền thực hiện function grantRole không đồng nghĩa được cấp mọi role.** `tenant_admin` thông thường có thể chỉ được cấp `viewer`, `editor`; việc cấp `auditor` hoặc `tenant_admin` mới cần role steward/phê duyệt độc lập.

## 11. Trusted attributes và ranh giới dữ liệu

| Thuộc tính | Nguồn đáng tin | Không được suy từ |
| --- | --- | --- |
| `actor.id` | Authentication/session đã xác minh | JSON `userId`, header impersonation |
| `roleAssignments` | Tenant IAM/PIP theo scope và hiệu lực | `roles=["auditor"]` từ client |
| `setting.tenantId` | Config DB/source of truth | `tenantId` do browser tự khai |
| `change.requestedBy` | Workflow service đã ghi khi tạo request | Trường submittedBy tự sửa |
| `change.approvedBy` | Approval service sau xác thực approver | Checkbox “approved” hoặc email header |
| `change.contentHash/version` | Diff canonically hashed/bound bởi workflow | Nội dung request mới không khớp approval cũ |
| `auditCase.scope` | Case service/assignment đã được phê duyệt | `caseId` bất kỳ |
| `SoD conflicts` | Role policy và assignment hiệu lực, kể cả inherited roles | So sánh trực tiếp một role string duy nhất |
| `auditStoreHealth` | Dịch vụ giám sát/ingestion đáng tin | `logging=true` từ frontend |

Nếu actor có session impersonation hợp lệ, phải xét cả **identity thực** lẫn **identity được đại diện**. Không được dùng user giả danh là một auditor độc lập để thực hiện bước kiểm toán hành động của chính actor.

## 12. Lược đồ SQL minh họa cho role, SoD và workflow

Đây là mô hình PostgreSQL đơn giản. Các bảng chưa bao gồm mọi audit/approval/identity constraint của hệ thống sản xuất.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    granted_by TEXT NOT NULL,
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE sod_role_conflicts (
    role_a TEXT NOT NULL REFERENCES roles(role_id),
    role_b TEXT NOT NULL REFERENCES roles(role_id),
    scope_kind TEXT NOT NULL
      CHECK (scope_kind IN ('tenant', 'platform')),
    PRIMARY KEY (role_a, role_b, scope_kind),
    CHECK (role_a <> role_b)
);

CREATE TABLE change_requests (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    proposed_content_hash TEXT NOT NULL,
    expected_resource_version BIGINT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('pending', 'approved', 'rejected', 'used')),
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    CHECK (approved_by IS NULL OR approved_by <> requested_by)
);
~~~

**Đừng nhầm schema với enforcement hoàn chỉnh.**

- Bảng `sod_role_conflicts` mô tả cặp xung đột, nhưng **không tự ngăn** hai row role assignment cùng tồn tại. Cần kiểm trong transaction được serialize/khóa theo user–scope hoặc cơ chế constraint an toàn phù hợp.
- Một role có thể **kế thừa** quyền của role khác; bảng xung đột cần được áp lên tập role/quyền **hiệu lực**, không chỉ role thô.
- `approved_by <> requested_by` là rào chắn ở DB, nhưng không kiểm approver có quyền, còn active hay đang impersonate requester.
- Trường `proposed_content_hash` chỉ hữu ích nếu giá trị được tính theo một quy ước canonical, bound với resource/tenant/action/version và nguồn đáng tin.
- Các khóa ngoại, row-level security và audit hoạt động cùng với policy chứ không thay thế policy.

### Truy vấn role/permission trong tenant

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND a.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_action
LIMIT 1;
~~~

Một row trả về chỉ xác nhận actor có **permission hành động** tại tenant. Với `tenant.settings.update` vẫn cần approval, resource version, static/dynamic SoD và audit obligation.

### Kiểm tra conflict trước khi cấp auditor

~~~sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_role_assignments AS a
  WHERE a.user_id = :target_user_id
    AND a.tenant_id = :target_tenant_id
    AND a.status = 'active'
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND a.role_id = 'tenant_admin'
) AS target_is_active_admin;
~~~

Nếu `target_is_active_admin=true` và chính sách SSoD cấm admin+auditor ở một tenant, **không gán auditor**. Tuy nhiên, check này phải nằm trong quy trình **atomically serialized**; nếu hai request grant chạy song song, cả hai có thể cùng thấy “chưa có role xung đột” rồi cùng insert.

### Pattern transaction ngăn grant role đồng thời

~~~sql
BEGIN;

-- Lấy lock trên bản ghi membership cố định của target trong tenant.
-- Cả hai đường grant admin và grant auditor phải khóa cùng hàng này.
SELECT 1
FROM tenant_memberships
WHERE user_id = :target_user_id
  AND tenant_id = :verified_target_tenant_id
  AND status = 'active'
FOR UPDATE;

-- Application kiểm đã khóa được đúng 1 row, rồi kiểm lại:
-- 1) actor có quyền cấp role và role nằm trong grantable set;
-- 2) target không có role hiệu lực xung đột;
-- 3) tất cả approval/step-up yêu cầu đều hợp lệ.
-- Chỉ sau đó mới INSERT/UPDATE assignment và audit/outbox.

COMMIT;
~~~

**Quan trọng:** Đây là **khung transaction**, chưa có `INSERT` hoặc truy vấn conflict đầy đủ và **không tự bảo đảm SoD nếu các code path khác bỏ qua lock**. Mọi luồng grant/revoke role xung đột phải thống nhất cơ chế, bảo vệ cả thay đổi role hierarchy/group và xử lý isolation phù hợp. Không cấp permission cho client gọi SQL này trực tiếp.

## 13. Tách quyền đọc và ghi audit ở tầng dữ liệu

Hệ thống có thể dùng audit event store riêng. Ví dụ PostgreSQL minh họa:

~~~sql
CREATE TABLE audit_events (
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    actor_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    execution_outcome TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);

-- Chỉ là một lớp phòng vệ quyền DB của ứng dụng.
REVOKE ALL ON audit_events FROM PUBLIC;

-- Các role DB được tạo và kiểm soát bởi hạ tầng;
-- quyền reader, writer phải tách khỏi quyền ứng dụng.
GRANT SELECT ON audit_events TO audit_reader_db_role;
GRANT INSERT ON audit_events TO audit_ingestion_db_role;
~~~

Trong cấu hình thực, phải kiểm tra quyền mặc định/schema, sequence, function, trigger, quyền owner của bảng và các role privilege cao. **DB owner/superuser/BYPASSRLS hoặc storage administrator có thể vượt những GRANT đơn giản**. Do đó, **độc lập thực tế** yêu cầu phân tách ownership của database/audit storage và cơ chế bất biến/giám sát ngoài phạm vi admin bị kiểm toán.

### Audit reader có scope theo tenant và case

Ví dụ query read-only:

~~~sql
SELECT event_id, occurred_at, actor_id,
       action_name, resource_id,
       decision, execution_outcome
FROM audit_events
WHERE tenant_id = :verified_audit_case_tenant_id
  AND occurred_at >= :verified_case_from
  AND occurred_at < :verified_case_until
ORDER BY occurred_at, event_id
LIMIT :page_size;
~~~

Query này **chưa đủ** nếu chưa kiểm auditor có case hợp lệ và event có field cần mask. Client không được tự chọn tenant/time range ngoài scope case rồi dùng `audit_reader_db_role` rộng quyền để lấy dữ liệu.

### RLS khi cần

Có thể dùng RLS cho `audit_events`, nhưng phải:

- Thiết lập tenant context từ server đã xác minh, không từ header chưa kiểm.
- Cô lập connection/transaction để không rò tenant context qua pool.
- Kiểm database role nào có thể bypass RLS.
- Không cho auditor dùng API với raw SQL tùy ý hoặc SELECT payload chưa được mask.
- Xác nhận log dùng cho audit pháp lý/forensics không bị mất khi user rời tenant.

RLS hạn chế hàng, **không tự bảo đảm integrity, non-repudiation hoặc SoD toàn hạ tầng**.

## 14. TypeScript: quyết định admin–auditor và SoD

Ví dụ policy dưới đây phân biệt `tenant_admin`, `auditor` và `change_approver`; không mở `audit.events.update`. Actor, role và approval giả định đã được PIP xác minh.

~~~ts
type Role = "tenant_admin" | "auditor" | "change_approver" | "viewer";

type Action =
  | "tenant.settings.read"
  | "tenant.settings.update"
  | "audit.events.read"
  | "audit.finding.create"
  | "change.approve";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Resource =
  | {
      kind: "tenant-setting";
      id: string;
      tenantId: string;
      version: number;
      sensitive: boolean;
    }
  | {
      kind: "audit-event";
      id: string;
      tenantId: string;
    }
  | {
      kind: "audit-finding";
      id: string;
      tenantId: string;
      auditEventId: string;
    }
  | {
      kind: "change-request";
      id: string;
      tenantId: string;
      requestedBy: string;
      status: "pending" | "approved" | "rejected" | "used";
    };

type VerifiedApproval = {
  id: string;
  tenantId: string;
  resourceId: string;
  requestedBy: string;
  approvedBy: string;
  approved: boolean;
  expectedResourceVersion: number;
  expiresAtMs: number;
  changeDigestMatches: boolean;
  approverWasAuthorized: boolean;
};

type Context = {
  activeTenantId: string;
  nowMs: number;
  stepUpVerified: boolean;
  auditCaseAuthorized: boolean;
  mandatoryAuditReady: boolean;
  approvedChange: VerifiedApproval | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  tenant_admin: ["tenant.settings.read", "tenant.settings.update"],
  auditor: ["audit.events.read", "audit.finding.create"],
  change_approver: ["change.approve"],
  viewer: ["tenant.settings.read"]
};

function violatesStaticSoD(roles: readonly Role[]): boolean {
  return roles.includes("tenant_admin") && roles.includes("auditor");
}

function roleCanRequest(
  roles: readonly Role[],
  action: Action
): boolean {
  return roles.some(role =>
    ROLE_ACTIONS[role]?.includes(action) === true
  );
}

function decideAccess(input: {
  actor: Actor;
  action: string;
  resource: Resource;
  membership: Membership | null;
  context: Context;
}): Decision {
  const { actor, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership || membership.userId !== actor.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active" ||
      context.activeTenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Policy ví dụ: cấm cặp role này cùng hiệu lực trong một tenant.
  if (violatesStaticSoD(membership.roles)) {
    return deny("CONFLICTING_ADMIN_AUDITOR_ROLES");
  }

  if (action !== "tenant.settings.read" &&
      action !== "tenant.settings.update" &&
      action !== "audit.events.read" &&
      action !== "audit.finding.create" &&
      action !== "change.approve") {
    return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
  }

  if (!roleCanRequest(membership.roles, action)) {
    return deny("MISSING_FUNCTION_PERMISSION");
  }

  if (action === "tenant.settings.read") {
    if (resource.kind !== "tenant-setting") return deny("WRONG_RESOURCE");
    return { effect: "Permit", ruleId: "tenant-setting-read.v1" };
  }

  if (action === "tenant.settings.update") {
    if (resource.kind !== "tenant-setting") return deny("WRONG_RESOURCE");
    if (!context.mandatoryAuditReady) return deny("AUDIT_UNAVAILABLE");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");

    // Policy ví dụ: chỉ settings nhạy cảm yêu cầu approval độc lập.
    if (resource.sensitive) {
      const a = context.approvedChange;
      if (!a || !a.approved || !a.approverWasAuthorized ||
          !a.changeDigestMatches ||
          a.tenantId !== resource.tenantId ||
          a.resourceId !== resource.id ||
          a.requestedBy !== actor.id ||
          a.approvedBy === actor.id ||
          a.expectedResourceVersion !== resource.version ||
          !Number.isSafeInteger(context.nowMs) ||
          !Number.isSafeInteger(a.expiresAtMs) ||
          a.expiresAtMs <= context.nowMs) {
        return deny("INDEPENDENT_APPROVAL_REQUIRED");
      }
    }
    return { effect: "Permit", ruleId: "tenant-setting-update.v1" };
  }

  if (action === "audit.events.read") {
    if (resource.kind !== "audit-event") return deny("WRONG_RESOURCE");
    if (!context.auditCaseAuthorized) {
      return deny("AUDIT_CASE_REQUIRED");
    }
    return { effect: "Permit", ruleId: "audit-event-read.v1" };
  }

  if (action === "audit.finding.create") {
    if (resource.kind !== "audit-finding") return deny("WRONG_RESOURCE");
    if (!context.auditCaseAuthorized) {
      return deny("AUDIT_CASE_REQUIRED");
    }
    return { effect: "Permit", ruleId: "audit-finding-create.v1" };
  }

  if (action === "change.approve") {
    if (resource.kind !== "change-request") return deny("WRONG_RESOURCE");
    if (resource.status !== "pending") return deny("NOT_PENDING");
    if (resource.requestedBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    return { effect: "Permit", ruleId: "change-approve-independent.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Những giới hạn cần hiểu đúng:**

1. Role trong `membership.roles` được nạp từ tenant IAM/PIP, **không lấy từ client**. Nếu role hierarchy/group cấp quyền admin/auditor tương đương, adapter phải tính conflict trên quyền hiệu lực.
2. `auditCaseAuthorized` phải có ràng buộc **đúng actor + tenant + event/finding scope + thời hạn**, không phải một boolean request tùy ý.
3. `mandatoryAuditReady` là tín hiệu tin cậy về khả năng đáp ứng obligation, **không chứng minh audit đã được ghi bền vững**. Handler và pipeline vẫn phải hoàn thành yêu cầu ghi audit trước khi cam kết thành công.
4. `approvedChange` phải được xác minh từ workflow đáng tin, và `changeDigestMatches` phải ràng buộc **đúng diff, action, tenant, resource và version**, không được tin dữ liệu client.
5. Policy ở đây chỉ diễn tả một **cặp xung đột tenant admin–auditor**; platform-wide SoD, quyền hạ tầng, delegation, acting roles và just-in-time access cần kiểm riêng.

### SoD không chỉ là kiểm tra role string

Nếu Minh không có role `auditor` nhưng có credential `audit_db_owner` hoặc permission quản trị log tương đương, code `violatesStaticSoD` vẫn trả `false`. Điều đó **không có nghĩa Minh độc lập với auditor**. Cần kiểm quyền hiệu lực trong hệ identity và hạ tầng, không chỉ một mảng role ứng dụng.

## 15. TypeScript: ngăn self-escalation khi cấp role

Đây là hàm **kiểm điều kiện bổ sung** cho action `membership.grantRole`. Nó không thay thế việc xác minh actor có permission grant trong tenant và workflow cấp role.

~~~ts
type GrantRoleInput = {
  actorId: string;
  targetUserId: string;
  tenantId: string;
  requestedRole: Role;
  // Tập role còn hiệu lực sau khi expand hierarchy/group.
  targetEffectiveRoles: readonly Role[];
  grantableRoles: readonly Role[];
  independentApprovalValid: boolean;
};

function canGrantRole(input: GrantRoleInput): boolean {
  // Role nhạy cảm phải đi qua steward + approval,
  // không cho admin thông thường tự cấp/đổi role này.
  const sensitiveRole = input.requestedRole === "tenant_admin" ||
    input.requestedRole === "auditor" ||
    input.requestedRole === "change_approver";

  if (!input.grantableRoles.includes(input.requestedRole)) return false;
  if (input.actorId === input.targetUserId && sensitiveRole) return false;
  if (sensitiveRole && !input.independentApprovalValid) return false;

  const resultingRoles = [
    ...input.targetEffectiveRoles,
    input.requestedRole
  ];
  if (violatesStaticSoD(resultingRoles)) return false;

  return true;
}
~~~

**Không dùng hàm thuần này một mình ở endpoint.** Với request thật, `tenantId`, target ID, grantable roles, existing roles và approval phải được load từ nguồn có thẩm quyền, sau đó ghi role assignment bằng transaction chống race. Cần kiểm cả target membership, tenant scope và trạng thái role. Nếu admin có thể sửa trực tiếp bảng role assignment, mọi kiểm tra trên API này đều có thể bị bypass.

### Trường hợp đặc biệt: chuyển từ admin sang auditor

Một người muốn chuyển vai trò từ admin sang auditor không nên:

~~~text
INSERT auditor;
DELETE tenant_admin;   // Ở giữa có khoảng quyền xung đột.
~~~

Quy trình cần xác định **thu hồi role cũ trước hoặc thay đổi nguyên tử trong transaction**, vô hiệu hóa session/credential đặc quyền và cache, kiểm tra conflict sau khi tính effective roles; đôi khi yêu cầu thời gian chờ hoặc người kiểm toán độc lập khác đối với hành động admin trước đây.

## 16. PEP tại server cho thay đổi cấu hình nhạy cảm

Đoạn dưới đây mô tả handler có role/approval/SoD và ý tưởng kiểm lại trước commit.

~~~ts
async function updateSensitiveTenantSetting(
  request: Request,
  settingId: string
) {
  // auth, db, pip, audit, response: interface minh họa.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let setting: {
    id: string; tenantId: string; version: number;
    sensitive: boolean;
  } | null;
  let membership: Membership | null;
  let approval: VerifiedApproval | null;

  try {
    setting = await db.findSettingInTenant(settingId, tenantId);
    if (!setting) return notFound();
    membership = await pip.loadVerifiedMembership(actor.id, tenantId);
    // Nội dung thay đổi được validate/normalize trước.
    const change = await parseCanonicalSettingChange(request);
    approval = await pip.loadVerifiedApprovalForChange({
      actorId: actor.id,
      tenantId,
      settingId: setting.id,
      proposedChangeDigest: change.digest,
      expectedVersion: setting.version
    });

    const nowMs = Date.now();
    const ctx: Context = {
      activeTenantId: tenantId,
      nowMs,
      stepUpVerified: actor.stepUpVerified,
      auditCaseAuthorized: false,
      mandatoryAuditReady: await audit.isMandatorySinkReady(),
      approvedChange: approval
    };

    const decision = decideAccess({
      actor: { id: actor.id, authenticated: true },
      action: "tenant.settings.update",
      resource: {
        kind: "tenant-setting",
        ...setting
      },
      membership,
      context: ctx
    });

    if (decision.effect !== "Permit") {
      await audit.recordDeniedAttemptBestEffort({
        actorId: actor.id, tenantId,
        action: "tenant.settings.update",
        resourceId: setting.id
      });
      return forbidden();
    }

    return await db.transaction(async tx => {
      // Khi transaction bắt đầu, lock và nạp lại membership,
      // approval, setting version cùng các conflict SoD.
      const fresh = await tx.loadAndLockAuthorizationFacts({
        actorId: actor.id,
        tenantId,
        settingId
      });

      const freshDecision = decideAccess({
        actor: { id: actor.id, authenticated: true },
        action: "tenant.settings.update",
        resource: fresh.setting,
        membership: fresh.membership,
        context: {
          ...ctx,
          nowMs: Date.now(),
          approvedChange: fresh.approval
        }
      });
      if (freshDecision.effect !== "Permit") {
        return forbidden();
      }

      const updated = await tx.updateSettingConditionally({
        settingId,
        tenantId,
        expectedVersion: fresh.setting.version,
        canonicalChange: change
      });
      if (!updated) return conflict();

      await tx.markApprovalUsed(fresh.approval.id);
      await tx.appendProtectedOutbox({
        eventType: "tenant.setting.updated",
        actorId: actor.id,
        tenantId,
        settingId,
        approvalId: fresh.approval.id,
        resourceVersionAfter: updated.version
      });
      return ok({ id: settingId, version: updated.version });
    });
  } catch {
    // Lỗi policy/PIP/DB không tự biến thành Permit.
    return serviceUnavailable();
  }
}
~~~

Đây là **pseudocode TypeScript có cấu trúc**, không phải thư viện có sẵn. Implementation production cần bảo đảm:

- `loadAndLockAuthorizationFacts` dùng locking/isolation phù hợp với mọi thao tác sửa setting, assignment và approval liên quan.
- `updateSettingConditionally` ràng buộc **tenant, resource, version, action và approval hợp lệ** theo hợp đồng, không chỉ `WHERE id=?`.
- `markApprovalUsed` và update phải **nguyên tử** để không reuse một phê duyệt cho hai thay đổi.
- `appendProtectedOutbox` chỉ là bước khởi đầu: pipeline cần delivery/retry/independent durable audit với nghĩa vụ và mức độ bảo đảm đã định.
- Nếu xử lý thất bại sau commit nhưng trước response, không kết luận từ HTTP `503` rằng chưa đổi; cần idempotency/reconciliation.
- Không để exception text chứa credential, nội dung cài đặt nhạy cảm hoặc diff bí mật vào response.

**Vấn đề thời điểm:** nếu `change.approvedBy` bị thu hồi quyền sau khi approve nhưng trước lúc commit, policy phải quyết định approval lịch sử còn hợp lệ hay phải tái xác minh approver. Quyết định phải được ghi rõ, không để handler mặc định sử dụng bất cứ approval cũ nào.

## 17. TOCTOU, concurrency và approval reuse

### Race 1 — Hai người cấp role cùng lúc

~~~text
T1: Request A muốn cấp tenant_admin cho Minh.
T2: Request B muốn cấp auditor cho Minh.
T3: A và B cùng kiểm: Minh chưa có role xung đột.
T4: A insert admin, B insert auditor.
=> Vi phạm SSoD nếu không serialize theo user/tenant.
~~~

Biện pháp: transaction lock chung hoặc constraint/procedure an toàn, kiểm lại **effective roles** trước commit. Nếu dùng JIT activation, phải kiểm role đang active trong session ngay cả khi assignment được lưu ở trạng thái “eligible”.

### Race 2 — Phê duyệt thay đổi A nhưng thực thi thay đổi B

~~~text
ApprovedChange CR-18:
  setting C-1, tenant T-A, version 4,
  changeDigest = hash("MFA required = true")

Request admin gửi:
  setting C-1, version 4,
  changeDigest = hash("MFA required = false")
~~~

Không được Permit chỉ vì `CR-18.status=approved`. Approval phải **gắn với nội dung, resource, action, tenant và version**. Một phê duyệt đã dùng hoặc hết hạn không được tái sử dụng tùy ý.

### Race 3 — Admin đổi vai trò sau khi auditor bắt đầu xem

Nếu Lan đang đọc audit theo một case hợp lệ nhưng membership auditor bị revoked, API pagination/streaming không được dùng Permit vô hạn. Xác định chính sách độ mới, token scope, cursor TTL và thời điểm cần tái đánh giá. Kết quả cached cho auditor không được phục vụ cho viewer.

### Race 4 — Tạo log nhưng không có giao dịch tương ứng

Một audit service có thể ghi “change succeeded” trước khi database commit. Nếu DB rollback, log sẽ sai. Hãy phân biệt `Attempted`, `Authorized`, `Committed`, `RolledBack`, và thiết kế transaction/outbox/consumer reconciliation. Độ mạnh bằng chứng kiểm toán phụ thuộc vào việc giải thích chính xác trạng thái này.

## 18. Workflow duyệt hai người (*four-eyes principle*)

Với hành động security-critical, một luồng thường là:

1. **Maker/admin** nêu yêu cầu và diff.
2. Hệ thống xác minh maker có quyền đề xuất trong tenant.
3. **Checker độc lập** xác minh nội dung, scope, hạn mức và phê duyệt.
4. Approval được ràng buộc với **resource/action/tenant/diff/version/expiry**.
5. **Executor/admin API** kiểm lại quyền và sử dụng approval một lần.
6. Thay đổi được commit với audit/outbox đáng tin.
7. **Auditor** kiểm log và tạo finding/báo cáo sau đó nếu có sai lệch.

### Ai được xem là “người khác”?

Không chỉ so hai user ID nhìn thấy trong UI:

- Cấm actor tự approve bằng alias, service account hoặc impersonation nếu quy tắc SoD coi đó là cùng chủ thể kiểm soát.
- Kiểm approver không có lợi ích xung đột theo nghiệp vụ nếu policy yêu cầu.
- Ghi actor thực, effective subject, account origin và cơ chế delegation.
- Với ủy quyền duyệt thay người khác, chính sách cần quy định cách xử lý conflict giữa delegator/delegate.

### Reviewer cũng không được tự sửa evidence

Một checker có thể quyết định Approve/Reject một change request, nhưng không nên được sửa nội dung đã được maker gửi **sau khi approval** mà không tạo version mới. Nếu checker muốn điều chỉnh diff, workflow nên quay lại maker hoặc tạo một proposal version khác.

## 19. Break-glass và vận hành khi không đủ nhân sự

Trong sự cố nghiêm trọng, chính sách có thể cho phép một admin sử dụng **break-glass** để sửa cấu hình khi approver thông thường không sẵn sàng. Đây là **quy trình ngoại lệ rõ ràng**, không phải cách bỏ qua vĩnh viễn SoD.

Một break-glass được kiểm soát nên có:

| Kiểm soát | Ví dụ |
| --- | --- |
| Eligibility | Chỉ nhóm on-call đủ điều kiện |
| Authentication | Step-up mạnh, credential/JIT session riêng |
| Scope | Chỉ action/resource/tenant phục hồi sự cố |
| Time-bound | Tự hết hiệu lực nhanh, không lưu role rộng vô hạn |
| Justification | Incident ID và lý do cụ thể |
| Monitoring | Alert độc lập khi kích hoạt và khi thực hiện |
| Evidence | Audit pipeline độc lập, không tắt hoặc sửa log gốc |
| Review | Hậu kiểm bởi auditor hoặc reviewer không tham gia thay đổi |
| Revocation | Tắt quyền khẩn cấp, thu hồi token/cache, xác minh lại cấu hình |

**Không nên ép auditor phải tham gia sửa hệ thống chỉ để lấp vị trí admin.** Trong tổ chức nhỏ, có thể phân tách bằng external reviewer, thời gian chờ, JIT privilege và kiểm toán hậu sự cố, nhưng phải ghi nhận residual risk. Trường hợp một người nắm toàn bộ cloud root credentials và khóa audit không thể giải quyết hoàn toàn chỉ bằng role trong ứng dụng.

## 20. Tenant isolation và scope kiểm toán

Một user có thể:

- Là admin của `T-A`.
- Là auditor của `T-B`.
- Là viewer trong một tenant thứ ba.

Policy phải kiểm từng assignment và **tenant thật của resource**. Auditor `T-B` không tự có quyền đọc log `T-A`; admin `T-A` không thể dùng tenant context `T-B` để sửa cấu hình.

### Trường hợp platform auditor

Auditor cấp nền tảng có thể được giao kiểm một tập tenant nhưng vẫn cần **scope của engagement/case**, thời gian, loại sự kiện và quyền dữ liệu nhạy cảm. Không nên dùng điều kiện “role auditor ⇒ SELECT mọi audit log toàn hệ thống” trong một hệ nhiều khách hàng.

### Tài nguyên audit chứa subject từ tenant khác

Một sự kiện có thể ghi nhận hành động chia sẻ xuyên tenant. Khi audit event liên quan `sourceTenantId=T-A` và `recipientTenantId=T-B`, hệ thống phải định nghĩa:

- Ai được đọc phần nào của event?
- Tenant nào là nguồn sở hữu event?
- Field nào của actor/recipient cần mask?
- Có cần tạo bản ghi audit tách biệt cho mỗi tenant không?

Không tự dùng một trong hai tenant ID từ body để cấp toàn bộ event. Cần policy scope và field-level projection.

## 21. Auditor độc lập cũng phải được kiểm soát

Tách quyền không có nghĩa auditor được miễn bảo mật:

- Auditor có thể thấy IP, user ID, tên resource, hành vi bất thường và dữ liệu cá nhân trong log.
- Case audit cần purpose/scope/time range được phê duyệt.
- Export audit events nên là action riêng với giới hạn số lượng và field.
- Auditor không được sửa audit event gốc, nhưng quyền tạo finding/report phải có chống spam, giả mạo và quy trình publish.
- Auditor không nên được xem private key, token, password hoặc payload secret chỉ vì làm kiểm toán.
- Dữ liệu điều tra cần retention, audit access to audit, kiểm tra tải xuống và quản lý chia sẻ.

**Audit của auditor:** chính việc auditor truy vấn dữ liệu nhạy cảm cũng cần một event được ghi nhận ở kênh đáng tin, để người có thẩm quyền khác phát hiện sử dụng quá scope.

## 22. Ma trận kiểm thử Admin–Auditor SoD

Giả sử:

- Minh là `tenant_admin` active tại `T-A`.
- Lan là `auditor` active tại `T-A`, có case `AC-10`.
- Hà là `change_approver` active tại `T-A`.
- Phúc là `tenant_admin` active tại `T-B`.
- Cấu hình `C-1` thuộc `T-A`, sensitive=true, version 4.
- CR-18 do Minh tạo, đã được Hà phê duyệt, khớp action/resource/tenant/diff/version và còn hạn.
- Event `EV-11` thuộc `T-A`, event `EV-21` thuộc `T-B`.

| Request / tình huống | Kỳ vọng | Lý do |
| --- | --- | --- |
| Minh update `C-1` với CR-18 hợp lệ, step-up và audit sẵn sàng | **Permit** | Admin, approval độc lập, scope đúng |
| Minh update `C-1` không có approval | **Deny** | Sensitive change cần checker |
| Minh tự phê duyệt CR-18 | **Deny** | Dynamic SoD cấm tự duyệt |
| Minh thay diff nhưng giữ CR-18 | **Deny** | Approval không khớp nội dung |
| Minh dùng approval cho resource `C-2` | **Deny** | Approval sai resource |
| Minh dùng approval đã hết hạn/đã dùng | **Deny** | Không reuse chứng nhận cũ |
| Minh dùng role admin để gọi `audit.events.read` | **Deny** nếu không có permission riêng | Admin không tự có quyền auditor |
| Minh gọi `audit.events.delete` | **Deny / không có endpoint** | Không có explicit allow |
| Lan đọc `EV-11` trong case `AC-10` | **Permit** | Auditor có case và scope |
| Lan đọc `EV-11` khi case hết hạn | **Deny** | Thiếu context hợp lệ |
| Lan update `C-1` | **Deny** | Auditor không có permission admin |
| Lan sửa event `EV-11` hoặc đổi actor trong log | **Deny** | Bằng chứng gốc không được sửa |
| Lan tạo finding dẫn chứng `EV-11` hợp lệ | **Permit** | Finding là resource riêng |
| Lan đọc `EV-21` thuộc `T-B` | **Deny** | Tenant/case scope khác |
| Phúc update `C-1` bằng admin role `T-B` | **Deny** | Role không vượt tenant |
| Gán thêm role auditor cho Minh ở `T-A` | **Deny** | Static SoD xung đột |
| Minh có auditor ở `T-B` nhưng vẫn nắm quyền hạ tầng log `T-B` | **Cần kiểm soát bổ sung** | Cross-scope independence không bảo đảm bởi role ứng dụng |
| Audit pipeline bắt buộc bị down | **Không commit action nhạy cảm** theo policy | Obligation chưa đáp ứng |
| Role admin bị revoke giữa PDP và commit | **Không commit trái quyền** | Transaction/freshness |
| Hai request đồng thời cấp admin và auditor cho user mới | **Không cho cả hai cùng active** | Atomic/serialized grant |
| Admin dùng impersonation auditor để xem case | **Deny** nếu không có ủy quyền tường minh phù hợp | Actor thực vẫn chịu SoD |
| Break-glass hợp lệ cho sự cố | Theo policy ngoại lệ, **audit độc lập** | Không biến ngoại lệ thành wildcard admin |

### Unit test với `node:test`

Giả định các kiểu, `decideAccess` và `canGrantRole` ở mục 14–15 được import hợp lệ:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Actor = { id: "minh", authenticated: true };
const admin: Membership = {
  userId: "minh", tenantId: "T-A",
  status: "active", roles: ["tenant_admin"]
};
const setting: Resource = {
  kind: "tenant-setting", id: "C-1",
  tenantId: "T-A", version: 4, sensitive: true
};
const approval: VerifiedApproval = {
  id: "CR-18", tenantId: "T-A", resourceId: "C-1",
  requestedBy: "minh", approvedBy: "ha",
  approved: true, expectedResourceVersion: 4,
  expiresAtMs: now + 50_000,
  changeDigestMatches: true,
  approverWasAuthorized: true
};
const context: Context = {
  activeTenantId: "T-A", nowMs: now,
  stepUpVerified: true, auditCaseAuthorized: false,
  mandatoryAuditReady: true, approvedChange: approval
};

function effect(input: {
  actor?: Actor;
  action?: string;
  resource?: Resource;
  membership?: Membership | null;
  context?: Context;
} = {}): Decision["effect"] {
  return decideAccess({
    actor: input.actor ?? actor,
    action: input.action ?? "tenant.settings.update",
    resource: input.resource ?? setting,
    membership: input.membership === undefined
      ? admin : input.membership,
    context: input.context ?? context
  }).effect;
}

test("admin có independent approval mới update sensitive setting", () => {
  assert.equal(effect(), "Permit");
  assert.equal(effect({
    context: { ...context, approvedChange: null }
  }), "Deny");
});

test("không được tự approve, dùng sai version hoặc sai diff", () => {
  for (const bad of [
    { ...approval, approvedBy: "minh" },
    { ...approval, expectedResourceVersion: 3 },
    { ...approval, changeDigestMatches: false },
    { ...approval, expiresAtMs: now - 1 }
  ]) {
    assert.equal(effect({
      context: { ...context, approvedChange: bad }
    }), "Deny");
  }
});

test("admin không thể gọi function audit reader", () => {
  const ev: Resource = {
    kind: "audit-event", id: "EV-11", tenantId: "T-A"
  };
  assert.equal(effect({
    action: "audit.events.read", resource: ev
  }), "Deny");
  assert.equal(effect({
    action: "audit.events.delete", resource: ev
  }), "Deny");
});

test("auditor có case thì xem log, không cập nhật setting", () => {
  const auditor: Actor = { id: "lan", authenticated: true };
  const auditorMembership: Membership = {
    userId: "lan", tenantId: "T-A",
    status: "active", roles: ["auditor"]
  };
  const ev: Resource = {
    kind: "audit-event", id: "EV-11", tenantId: "T-A"
  };
  assert.equal(effect({
    actor: auditor,
    action: "audit.events.read",
    resource: ev,
    membership: auditorMembership,
    context: { ...context, auditCaseAuthorized: true }
  }), "Permit");
  assert.equal(effect({
    actor: auditor,
    action: "tenant.settings.update",
    resource: setting,
    membership: auditorMembership
  }), "Deny");
});

test("không cho đồng thời admin và auditor ở cùng tenant", () => {
  assert.equal(effect({
    membership: { ...admin, roles: ["tenant_admin", "auditor"] }
  }), "Deny");
  assert.equal(canGrantRole({
    actorId: "steward", targetUserId: "minh", tenantId: "T-A",
    requestedRole: "auditor",
    targetEffectiveRoles: ["tenant_admin"],
    grantableRoles: ["auditor"],
    independentApprovalValid: true
  }), false);
});

test("auditor T-A không được đọc event T-B", () => {
  assert.equal(effect({
    actor: { id: "lan", authenticated: true },
    action: "audit.events.read",
    resource: {
      kind: "audit-event", id: "EV-21", tenantId: "T-B"
    },
    membership: {
      userId: "lan", tenantId: "T-A",
      status: "active", roles: ["auditor"]
    },
    context: { ...context, auditCaseAuthorized: true }
  }), "Deny");
});

test("audit obligation không khả dụng => không update", () => {
  assert.equal(effect({
    context: { ...context, mandatoryAuditReady: false }
  }), "Deny");
});

test("approver không được tự duyệt change mình đề xuất", () => {
  const approver: Actor = { id: "ha", authenticated: true };
  const change: Resource = {
    kind: "change-request", id: "CR-18", tenantId: "T-A",
    requestedBy: "ha", status: "pending"
  };
  const membership: Membership = {
    userId: "ha", tenantId: "T-A",
    status: "active", roles: ["change_approver"]
  };
  assert.equal(effect({
    actor: approver,
    action: "change.approve",
    resource: change,
    membership
  }), "Deny");
});
~~~

Unit test chỉ xác minh **hàm chính sách với dữ liệu giả định đã được xác minh**. Nó không chứng minh token không bị giả mạo, database grants không bị bypass, audit store thật sự bất biến hoặc transaction xử lý concurrency đúng. Cần test qua các entry point và hạ tầng thực.

## 23. Integration test và fault injection

| Kịch bản | Quan sát bắt buộc |
| --- | --- |
| Admin gọi API `audit.events.update/delete` trực tiếp | Không có API Permit và event gốc không thay đổi |
| Auditor sửa security settings | Không update, không phát event “Succeeded” |
| Admin dùng body `roles=["auditor"]` | Server bỏ qua/từ chối role tự khai |
| Admin cấp auditor cho chính mình | Không tạo assignment có hiệu lực |
| Hai luồng grant admin/auditor chạy đồng thời | Không tồn tại cặp role xung đột sau commit |
| Role inheritance/group tạo quyền admin gián tiếp | SoD vẫn phát hiện quyền hiệu lực |
| Auditor ở tenant khác gọi audit record `T-A` | Không trả nội dung, count hoặc metadata trái quyền |
| Admin thay setting khác với diff đã approve | Không commit |
| Approval được dùng hai lần song song | Tối đa một execution hợp lệ theo workflow |
| Requester và approver cùng actor qua impersonation | Không tự phê duyệt bằng alias/effective subject |
| PDP/PIP/approval service timeout | Không tự suy Permit, không side effect |
| Audit sink bắt buộc không sẵn sàng | Action bị chặn theo policy và giám sát cảnh báo |
| DB transaction rollback sau Permit | Audit phân biệt Permit/Conflict với Succeeded |
| Cache có role/approval cũ sau revoke | Không reuse vượt freshness/scope |
| Admin có quyền database hạ tầng cố xóa audit | Cơ chế độc lập phát hiện/chặn theo threat model đã chọn |
| Break-glass sau khi hết TTL | Không tiếp tục dùng quyền khẩn cấp |
| Admin đổi retention rule rồi xóa log | Retention change cần policy/approval/immutable evidence riêng |
| Auditor export log chứa dữ liệu nhạy cảm | Field/time/tenant/case scope chính xác |

### Test “không có side effect” chứ không chỉ HTTP

Sau khi một yêu cầu bị từ chối, cần kiểm:

~~~text
HTTP:              Không trả field hoặc resource ngoài quyền.
Config DB:         Không thay đổi setting, version, permission.
IAM/Role DB:       Không sinh assignment xung đột.
Approval DB:       Không sử dụng hoặc giả mạo approval.
Audit source:      Event gốc không bị sửa/xóa.
Outbox/Queue:      Không có event giả "Succeeded".
Storage/KMS:       Không giảm retention hoặc thay khóa trái quyền.
Finding store:     Không có báo cáo giả được tạo bởi actor trái quyền.
~~~

Test một HTTP `403` là chưa đủ: handler có thể cập nhật database hoặc phát webhook rồi mới trả lỗi.

### Test có kiểm soát race condition

~~~text
1. Tạo CR-18 và setting C-1 version 4.
2. R1 của Minh đánh giá -> Permit.
3. Tạm dừng R1 tại barrier trước UPDATE.
4. R2 revoke role admin hoặc thu hồi approval, commit.
5. Tiếp tục R1.
6. Xác minh R1 không commit trái policy hoặc phạm vi
   consistency/revocation đã quy định.
7. Đối chiếu audit decision, execution outcome và version.
~~~

Nếu policy yêu cầu thu hồi có hiệu lực ngay tại commit, cần locking/isolation hoặc kiểm version của assignment/approval phù hợp. Chỉ nạp role trước transaction rồi dùng mãi là không đủ.

## 24. Bài tập tình huống: cấu hình bảo mật và báo cáo kiểm toán

Hệ thống SaaS có:

~~~text
Tenant T-A:
  Minh: tenant_admin
  Lan: auditor
  Hà: change_approver
  Phúc: viewer

Tenant T-B:
  Bình: tenant_admin
  Hoa: auditor

Tài nguyên:
  T-A: security setting S-1, audit EV-101, change CR-18
  T-B: security setting S-9, audit EV-901
~~~

Minh muốn tắt yêu cầu xác thực bổ sung đối với chức năng export của `T-A`. CR-18 đề xuất thay đổi từ `requireStepUp=true` thành `false`, đúng `S-1` version 7. Hà được ủy quyền review CR-18. Lan có case kiểm toán đánh giá thay đổi chính sách xuất dữ liệu. Minh đồng thời có quyền triển khai application code, nhưng **không được trực tiếp sửa audit storage**.

### Câu hỏi

1. Vì sao Minh không nên tự approve CR-18, dù là admin của tenant?
2. Nếu Lan là auditor, Lan có nên trực tiếp cập nhật `S-1` để “sửa lại” cấu hình nguy hiểm không?
3. Nếu Minh bị gán thêm auditor `T-A` qua API grantRole, hệ thống nên xử lý thế nào?
4. Nếu Minh là auditor `T-B` nhưng có cloud credential đủ xóa audit log của `T-B`, role application có đủ chứng minh độc lập không?
5. Nếu Hà approve version 7 nhưng S-1 đã lên version 8, request triển khai có được dùng CR-18 không?
6. Nếu Minh đổi diff sau khi Hà phê duyệt, kiểm tra nào phát hiện?
7. Nếu pipeline audit bị lỗi sau khi PDP Permit nhưng trước khi commit, policy cần làm gì?
8. Nếu trong sự cố không có Hà để phê duyệt, break-glass nên được giới hạn ra sao?
9. Khi Lan xem audit của `T-A`, tại sao vẫn cần phân quyền theo case/field và audit hành vi xem log?
10. Làm thế nào kiểm tra hai request grant role đồng thời không tạo xung đột admin+auditor?

### Gợi ý giải

1. **Dynamic SoD:** maker không tự là checker, giảm rủi ro sửa chính sách và hợp thức hóa hành động.
2. **Không thông qua quyền auditor.** Lan có thể phát finding, đề nghị xử lý hoặc gửi yêu cầu cho admin/incident process; không dùng quyền kiểm toán để bypass change policy.
3. **Deny theo static SoD** khi hai role active ở cùng scope; quy trình chuyển vai trò phải revoke quyền cũ và session tương ứng.
4. **Không.** Quyền cloud/storage thực tế phá vỡ độc lập, cần tách privilege hạ tầng, khóa và log store.
5. **Không tự động.** Approval phải match expected version hoặc được tái thẩm định theo chính sách.
6. Hash/digest canonical của diff gắn resource/action/tenant/version sẽ khác; PDP/PEP từ chối.
7. Nếu durable audit là obligation bắt buộc, **không commit khi không đáp ứng**, ghi trạng thái lỗi và có cơ chế retry/reconciliation.
8. Quyền JIT, mục đích incident, TTL ngắn, step-up, giám sát ngoài quyền của admin và hậu kiểm độc lập.
9. Audit là dữ liệu nhạy cảm; auditor chỉ được xem đúng tenant/case/time range và trường được cấp, việc đọc audit cũng cần truy vết.
10. Dùng transaction/lock chung, kiểm conflict sau khi tính effective roles, test concurrency và kiểm DB state sau commit.

### Thực hành thiết kế

Hãy thiết kế một endpoint `POST /tenants/:tenantId/privileged-roles/grant` có các yêu cầu:

- Chỉ role steward có quyền tại tenant mới được đề xuất cấp role nhạy cảm.
- Target membership phải active; role nằm trong danh mục được cấp.
- `tenant_admin` và `auditor` không cùng active ở một tenant.
- Không self-grant role nhạy cảm.
- Independent approval phải gắn đúng người nhận, tenant, role, thời gian.
- Ghi audit và thu hồi/invalidate role cache khi thay đổi.

Hãy viết ít nhất mười test âm, gồm actor tự khai role, cross-tenant, hai request concurrent, approval dùng lại, target suspended, role thừa kế xung đột, PDP timeout, audit sink lỗi, stale token và impersonation.

## 25. Checklist triển khai admin–auditor separation

- [ ] Định nghĩa chức năng admin, auditor, independent approver và role steward theo nghiệp vụ.
- [ ] Tách permission cấu hình hệ thống, quản lý role, xem audit, tạo finding, đổi retention và ghi audit gốc.
- [ ] Phân biệt static SoD (xung đột role) và dynamic SoD (xung đột giữa các bước giao dịch).
- [ ] Xác định scope xung đột theo tenant, tổ chức và platform; xét quyền hạ tầng thực tế.
- [ ] Role hierarchy, group và JIT activation được tính vào **effective permissions**.
- [ ] Admin không có đường sửa/xóa audit event gốc; auditor đọc qua view/API có kiểm soát.
- [ ] Audit ingestion có identity/credential riêng; storage, key và retention nằm ngoài quyền đơn phương của admin bị kiểm toán.
- [ ] Hash chain/WORM/retention/independent replication được cấu hình theo threat model và kiểm chứng tính toàn vẹn.
- [ ] Thay đổi nhạy cảm có maker–checker rõ ràng, approval bound tới diff, action, resource, tenant và version.
- [ ] Người đề xuất không thể tự approve qua alias, impersonation hoặc delegation trái policy.
- [ ] Role grant là action riêng, kiểm grantableRoles, self-escalation và static SoD.
- [ ] API cấp role dùng transaction chống concurrent grant tạo cặp xung đột.
- [ ] PEP áp policy tại server, không dựa vào ẩn nút UI hay role tự khai trong body.
- [ ] Tenant của resource và case audit đến từ nguồn tin cậy, không tin URL/header làm bằng chứng quyền.
- [ ] Auditor không được đọc log tenant khác hoặc field nhạy cảm ngoài case/permission.
- [ ] Permission của auditor truy cập log cũng được audit độc lập.
- [ ] Không có Permit, audit obligation chưa đạt hoặc PDP/PIP lỗi thì **không thực thi**.
- [ ] Có phương án transaction/outbox/ingestion bảo đảm log phản ánh đúng decision và execution.
- [ ] Có cơ chế revoke/cache invalidation/TTL khi role, approver, case hoặc policy thay đổi.
- [ ] Break-glass có lý do, TTL, hạn mức, giám sát và hậu kiểm độc lập.
- [ ] Test static/dynamic SoD, cross-tenant, role hierarchy, approval reuse, concurrent grant và TOCTOU.
- [ ] Test DB, queue, log, cache, storage và audit outcome, không chỉ HTTP status.
- [ ] Không log token/secret, không tiết lộ thông tin kiểm toán trái quyền ra response.

## 26. Ghi nhớ

**Admin và auditor cần được tách quyền để người vận hành không đồng thời kiểm soát độc lập bằng chứng về chính hành động mình thực hiện.** Admin có thể thay đổi cấu hình theo permission và approval được cấp; auditor có thể xem bằng chứng, lập finding nhưng **không được tự sửa/xóa audit event gốc hoặc thay đổi hệ thống chỉ nhờ role auditor**. Static SoD ngăn tổ hợp role xung đột; dynamic SoD ngăn tự phê duyệt hoặc kiểm soát hai bước xung đột trong cùng giao dịch. Để có Permit, hệ thống phải xét **subject – action – resource – context**, tenant, permission hiệu lực, approval, SoD và các obligations tại **PEP server-side**. Sự độc lập chỉ thật sự có ý nghĩa khi **audit storage, IAM, credential, key và quyền hạ tầng** cũng được phân tách, có cơ chế kiểm chứng và giám sát. Không có Permit cuối cùng hoặc thiếu bằng chứng đáng tin, hệ thống phải **deny by default / fail closed**, đồng thời kiểm thử bảo đảm **không có role xung đột, dữ liệu kiểm toán bị chỉnh sửa hoặc side effect trái quyền**.
