# Áp dụng thời hạn truy cập tạm và ghi nhận bằng chứng thao tác

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai qua golden paths và vận hành bằng service catalog, template, self-service API cùng chính sách bảo vệ. Khi developer hoặc on-call cần truy cập production để điều tra hay thực hiện thao tác day-2, nền tảng phải trả lời hai câu hỏi: **quyền này tồn tại trong bao lâu và bằng chứng nào cho thấy ai đã làm gì trên tài nguyên nào?**

Chủ đề **“Áp dụng thời hạn truy cập tạm và ghi nhận bằng chứng thao tác”** thuộc chương **Vận hành tự phục vụ**. Bài tập trung vào hai năng lực liên kết:

- **Temporary access / Just-in-time (JIT) access:** cấp quyền theo nhu cầu, danh tính, mục tiêu, capability và thời hạn; tự hết hiệu lực hoặc được thu hồi có kiểm chứng.
- **Operation evidence / audit evidence:** ghi nhận có cấu trúc việc yêu cầu, xét duyệt, cấp quyền, sử dụng, thay đổi, xác minh và thu hồi; bảo đảm bằng chứng có nguồn gốc, toàn vẹn, truy xuất được và được bảo vệ theo chính sách dữ liệu.

Một quyền có TTL không tự động an toàn nếu phiên đang hoạt động vẫn sống sau khi grant hết hạn, credential được copy ra ngoài, hoặc role binding không được thu hồi. Ngược lại, có log ghi “đã cấp quyền” cũng không chứng minh quyền thực đã được áp đúng scope hoặc thao tác đã thành công. **Thời hạn, enforcement và bằng chứng phải khớp nhau ở từng lớp.**

Sau bài học, bạn có thể:

1. Phân biệt thời hạn request, approval, grant/lease, credential, session và operation.
2. Thiết kế JIT grant theo actor, service, environment, resource, capability, purpose và TTL.
3. Đặt giới hạn tối đa, idle timeout, renewal/reapproval, expiration và revocation propagation.
4. Xây luồng cấp quyền, mở phiên, thực thi action, thu hồi và xác minh quyền đã mất hiệu lực.
5. Thiết kế event schema có actor, target, action, policy version, correlation, thời gian và kết quả.
6. Bảo vệ audit evidence bằng phân quyền, append-only/tamper-evident storage, time synchronization và kiểm soát truy cập.
7. Phân biệt control-plane events, runtime/provider events, session records và business outcome.
8. Xử lý audit gaps, event duplication, ordering, late arrival, partial failure và clock skew.
9. Áp dụng retention, privacy, redaction và legal hold cho audit/recording.
10. Kiểm thử quyền hết hạn, session mồ côi, credential bị copy, thay đổi scope và bằng chứng thiếu.

**Tình huống xuyên suốt:** Developer thuộc **team-inventory** cần truy cập tạm vào môi trường production của **inventory-api** để điều tra incident. Người này được duyệt quyền service.runtime.inspect trong một khoảng thời gian ngắn. Hệ thống cần ghi nhận ai yêu cầu, ai duyệt, policy nào áp dụng, grant có hiệu lực ở đâu, session nào được mở, operation nào được thực thi, kết quả ra sao và quyền đã được thu hồi thực tế hay chưa. Tình huống khác dùng **notification-worker** để minh họa quyền tạm và bằng chứng cho thao tác scale/restart có thể ảnh hưởng message processing.

Tên dịch vụ, action ID, endpoint, event và timestamp trong bài là **ví dụ thiết kế**, không phải cấu hình thực tế của tổ chức.

## 1. Vì sao cần kết hợp thời hạn truy cập và bằng chứng thao tác?

### 1.1. Quyền có thời hạn giảm cửa sổ rủi ro

Quyền production thường được dùng để giải quyết một nhiệm vụ cụ thể: đọc trạng thái runtime, chạy diagnostic, mở phiên điều tra hoặc thực hiện recovery action. Nếu cấp quyền dài hạn, các rủi ro tăng lên:

- Credential bị lộ vẫn có thể được sử dụng trong thời gian dài.
- Nhân sự chuyển team hoặc thay đổi nhiệm vụ nhưng quyền cũ còn tồn tại.
- Quyền được cấp cho một incident có thể bị dùng lại trong mục đích khác.
- Không biết quyền nào đã được cấp nhưng không còn cần.
- Khó xác định ai có khả năng truy cập tại một thời điểm trong quá khứ.

JIT giúp quyền chỉ tồn tại trong cửa sổ công việc đã được cho phép. Tuy nhiên, **TTL chỉ giảm thời gian phơi nhiễm**; nó không thay thế least privilege, identity verification, approval hay kiểm soát hành động.

### 1.2. Bằng chứng giúp trả lời điều gì đã thực sự xảy ra?

Một workflow self-service có nhiều bước:

| Giai đoạn | Câu hỏi bằng chứng |
|---|---|
| Request | Ai yêu cầu, lý do gì, target và capability nào? |
| Policy evaluation | Quy tắc/version nào cho phép hoặc từ chối? |
| Approval | Ai duyệt, duyệt phạm vi nào, khi nào hết hạn? |
| Grant | Quyền thực nào được cấp, ở lớp IAM/runtime nào? |
| Session | Ai mở kết nối tới resource nào và trong khoảng nào? |
| Operation | Action nào được gọi, tham số nào, có side effect gì? |
| Verification | Trạng thái sau thao tác được xác minh ra sao? |
| Revocation | Credential/binding/session đã mất hiệu lực chưa? |
| Aftercare | Có drift, residual impact, incident hoặc follow-up nào? |

Chỉ ghi **“access granted”** không đủ để chứng minh người dùng đã mở session; chỉ ghi **“operation succeeded”** không chứng minh quyền đã được thu hồi.

### 1.3. Hai năng lực tạo thành một chuỗi kiểm soát

~~~mermaid
flowchart LR
    Need["Nhu cầu có mục đích"] --> Policy["Identity + scope + approval"]
    Policy --> Grant["JIT grant có TTL"]
    Grant --> Use["Session / operation"]
    Use --> Evidence["Bằng chứng thao tác có nguồn"]
    Evidence --> Verify["Xác minh kết quả"]
    Verify --> Revoke["Đóng session + thu hồi quyền"]
    Revoke --> Proof["Bằng chứng thu hồi"]
    Proof --> Review["Audit / aftercare"]
~~~

Nếu grant hết hạn nhưng phiên vẫn hoạt động, kiểm soát thời hạn chưa hoàn chỉnh. Nếu session kết thúc nhưng audit bị mất, khả năng điều tra và chứng minh tuân thủ chưa hoàn chỉnh. **Mỗi chuyển trạng thái cần được thực thi và có bằng chứng phù hợp.**

## 2. Phân biệt các loại thời hạn

### 2.1. Một request có nhiều đồng hồ

Không nên dùng một trường expiresAt chung cho toàn workflow. Có nhiều loại thời hạn:

| Loại thời hạn | Ý nghĩa | Khi hết hạn |
|---|---|---|
| **Request TTL** | Thời gian yêu cầu chờ xét duyệt/được sử dụng | Request pending đóng hoặc cần tạo lại |
| **Approval TTL** | Thời gian quyết định phê duyệt còn giá trị | Phải xin phê duyệt lại nếu chưa cấp grant |
| **Grant/lease TTL** | Khoảng thời gian quyền được phép tồn tại | Chặn phiên mới, thu hồi quyền thực theo contract |
| **Credential expiry** | Token/cert/key bị control plane từ chối | Credential không được chấp nhận sau expiry |
| **Session maximum duration** | Thời lượng tối đa của kết nối đã mở | Terminate active session theo policy |
| **Idle timeout** | Khoảng không hoạt động cho phép | Ngắt phiên nếu transport phát hiện được |
| **Operation deadline** | Hạn hoàn tất workflow/action | Pause, cancel hoặc chuyển remediation |
| **Evidence retention** | Thời gian lưu audit/evidence | Xóa/ẩn theo retention policy, trừ legal hold |

Các đồng hồ có thể liên quan nhưng không nhất thiết bằng nhau. Ví dụ approval tồn tại 10 phút để người dùng mở session; grant có hiệu lực 15 phút; session tối đa 12 phút; credential được cấp có expiry 15 phút. Khi session hết hạn, hệ thống phải **ngắt session**, không chỉ chờ credential hết hạn vì kết nối đã xác thực có thể vẫn sống.

### 2.2. Mô hình thời gian minh họa

~~~text
09:00:00  Access request created
09:02:00  Approval granted; approval valid until 09:12
09:03:00  JIT grant issued; grant valid until 09:18
09:04:00  Credential issued; expires at 09:18
09:05:00  Session opened; max duration 10 minutes
09:10:00  Idle timeout reached (if policy/transport supports it)
09:10:03  Session termination requested
09:10:05  Runtime connection closed
09:10:06  Grant revocation confirmed
09:10:07  Audit event records verified revocation
~~~

Các timestamp là ví dụ. Một session có thể kết thúc sớm khi user đóng, incident kết thúc hoặc policy thu hồi. **Hạn grant không phải thời gian khuyến nghị sử dụng tối đa**; nó là ranh giới mà enforcement phải tôn trọng.

### 2.3. Thời gian tuyệt đối và đồng hồ đơn điệu

- Dùng **UTC timestamps** với timezone rõ ràng để audit xuyên hệ thống.
- Đồng bộ clock bằng nguồn thời gian đáng tin, theo dõi drift và ghi nhận khi nguồn timestamp không chắc chắn.
- Trong một process/session, dùng **monotonic clock** cho đo duration/timeout, vì wall clock có thể nhảy khi đồng bộ.
- Lưu issuedAt, notBefore, expiresAt, observedAt và ingestedAt đúng ngữ nghĩa.
- Không suy thứ tự nhân quả chỉ từ timestamp giữa các hệ thống có clock skew; dùng sequence, correlation, causal IDs hoặc workflow state.

Một event đến muộn ở audit pipeline không có nghĩa hành động xảy ra muộn. Cần phân biệt **thời điểm event xảy ra** với **thời điểm hệ thống ghi nhận/ingest**.

### 2.4. Giới hạn tối đa và thời hạn mặc định

Mỗi capability nên có policy rõ:

- Maximum grant TTL theo action/risk/environment.
- Maximum session duration và idle timeout.
- Số lần gia hạn tối đa hoặc yêu cầu reapproval.
- Hạn request pending và approval.
- Thời gian chờ trước khi một grant chưa dùng bị tự hủy.
- Các điều kiện kết thúc sớm: user revoke, incident close, owner revoke, role change, risk signal hoặc resource decommission.

Không nên cho client tự đặt ttl=24h nếu policy chỉ cho tối đa 15 phút. Backend phải tính **effective TTL** theo mức nhỏ nhất giữa requested TTL, policy maximum, approval validity và context deadline; hoặc từ chối khi không thể đáp ứng contract.

## 3. Thiết kế JIT grant và quyền tối thiểu

### 3.1. Quyền gắn với actor, target và capability

Một access grant nên ràng buộc ít nhất:

- **Actor:** subject identity, team/role đã xác minh, authentication assurance.
- **Purpose:** incident/change/ticket hoặc lý do có cấu trúc.
- **Target:** service ID, environment, resource UID/revision, region/tenant.
- **Capability:** action ID cụ thể như service.runtime.inspect, service.logs.read, service.process.exec.constrained.
- **Data scope:** loại dữ liệu được đọc/xuất và các field bị hạn chế.
- **Network/runtime scope:** target, port, namespace, API/resource và execution profile nếu liên quan.
- **Approval:** approver, policy decision, request fingerprint và điều kiện.
- **Time:** issued/not-before/expiry, max session duration, renewal rules.
- **Evidence policy:** event types, audit destination, retention class và recording rules.

Một grant ghi production-access=true là quá rộng. Nó không cho biết người dùng được đọc log, exec, attach, port-forward, thay config hay quản trị database.

### 3.2. Phân tách quyền theo hành động

| Permission minh họa | Quyền được cấp | Không được suy ra |
|---|---|---|
| service.logs.read | Đọc log trong scope được duyệt | Export mọi log, đọc secret |
| service.runtime.inspect | Xem metadata/health/process summary đã giới hạn | Exec vào process |
| service.diagnostic.run | Chạy diagnostic action có schema | Arbitrary shell/URL/SQL |
| service.process.exec.constrained | Thực thi công cụ được chứng nhận | Mở full interactive shell |
| service.process.shell.interactive | Shell theo policy và target cụ thể | Cluster admin hoặc host access |
| service.config.update | Thay config qua contract | Sửa file tùy ý trong container |
| service.capacity.scale | Scale theo range/guardrails | Thay resource khác hoặc bỏ quota |
| database.restore | Chạy restore workflow được phê duyệt | Query hoặc admin tùy ý |

Quyền được tách ở policy và runtime. Một UI ghi “constrained exec” nhưng thực tế cấp Kubernetes pods/exec full shell mà không có enforcement khác là **mô tả sai quyền**.

### 3.3. JIT không thay least privilege

Cấp cluster-admin trong 10 phút vẫn có blast radius lớn. Nên chọn capability nhỏ nhất đủ hoàn thành job, target chính xác và data scope tối thiểu. **Thời gian ngắn không làm quyền rộng trở thành quyền an toàn.**

### 3.4. Ví dụ policy JIT

~~~yaml
# Policy minh họa cho IDP; không phải schema IAM/Kubernetes chuẩn.
accessPolicy:
  id: inventory-production-runtime-inspect
  version: "3"
  match:
    serviceId: inventory-api
    environment: production
    capability: service.runtime.inspect
    actorRole: authorized-oncall
  conditions:
    requireMfa: true
    requireIncidentReference: true
    requireServiceOwnershipOrOncall: true
    requireAuditPipelineHealthy: true
  grant:
    maxTtlMinutes: 15
    maxSessionMinutes: 10
    idleTimeoutMinutes: 5
    maxRenewals: 0
    targetBinding: resolved-resource-uid
  evidence:
    requiredEvents:
      - access.requested
      - access.approved
      - access.granted
      - session.opened
      - session.closed
      - access.revoked
    retentionClass: privileged-access
~~~

Các field chỉ minh họa ý tưởng. Policy thực phải được enforce tại IAM/PAM/broker/runtime và event pipeline, không chỉ lưu trong file cấu hình.

## 4. Vòng đời grant: issue, use, expire, renew, revoke

### 4.1. State machine cho access grant

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: policy denied
    REQUESTED --> AWAITING_APPROVAL: review required
    REQUESTED --> APPROVED: policy auto-approval
    AWAITING_APPROVAL --> APPROVED: authorized approval
    AWAITING_APPROVAL --> EXPIRED: approval window ended
    APPROVED --> ISSUING: issue short-lived entitlement
    ISSUING --> ACTIVE: grant confirmed
    ISSUING --> ISSUE_FAILED: IAM/broker failure
    ACTIVE --> EXPIRED: grant TTL reached
    ACTIVE --> REVOKING: user/owner/policy revoke
    ACTIVE --> RENEWAL_PENDING: renewal requested
    RENEWAL_PENDING --> ACTIVE: revalidated and renewed
    RENEWAL_PENDING --> REVOKING: denied/expired
    EXPIRED --> REVOKING: cleanup/revoke actual binding
    REVOKING --> REVOKED: entitlement invalidated
    REVOKING --> REVOCATION_PENDING: cannot verify
    REVOCATION_PENDING --> REVOKED: reconciliation confirmed
    DENIED --> [*]
    ISSUE_FAILED --> [*]
    REVOKED --> [*]
~~~

**EXPIRED và REVOKED không nhất thiết là cùng trạng thái.** Expired là thời điểm policy nói grant không còn được dùng; revoked là hệ thống xác nhận entitlement/binding thực đã bị vô hiệu hóa. Nếu role binding còn tồn tại sau expiry, state phải phản ánh **REVOCATION_PENDING** cho tới khi reconciliation thành công.

### 4.2. Cấp quyền không phải chỉ ghi database

Một flow cấp quyền có thể gồm:

1. Xác minh actor, target, approval và policy version.
2. Tạo grant ID và effective scope.
3. Gọi IAM/PAM/runtime adapter để tạo credential/role/binding có TTL.
4. Đọc lại entitlement hoặc xác minh provider trả binding đã tạo.
5. Ghi access.granted với reference và expiry.
6. Chỉ thông báo grant ACTIVE sau khi có bằng chứng phù hợp.

Nếu ghi audit “granted” trước khi provider tạo quyền rồi provider thất bại, evidence sẽ sai. Nếu provider tạo quyền nhưng API timeout trước khi nhận kết quả, cần **reconcile actual provider state** thay vì retry tạo thêm binding một cách mù quáng.

### 4.3. Hết hạn và thu hồi là workflow

Khi tới expiry:

- Chặn tạo session mới bằng grant cũ.
- Thu hồi role/binding hoặc credential ở hệ thực thi.
- Kết thúc session đang mở theo policy và khả năng adapter.
- Xác minh token/cert/binding không còn được chấp nhận.
- Ghi sự kiện expiry và revocation riêng biệt.
- Nếu chưa thể xác minh, alert owner và đặt REVOCATION_PENDING.

Đóng portal/browser không chứng minh session hoặc credential đã hết hiệu lực. Một kết nối đã xác thực có thể vẫn tồn tại dù token dùng lúc handshake đã hết hạn.

### 4.4. Renewal phải là một quyết định mới

Gia hạn không nên mặc định kéo dài grant vô hạn. Quy trình nên:

1. Người dùng nêu lý do và thời gian bổ sung.
2. Xác minh incident/task còn hoạt động và actor còn đủ quyền.
3. Re-resolve target/owner/revision và policy hiện tại.
4. Kiểm tra risk signal, session state và evidence đã thu.
5. Reapprove nếu capability/risk/TTL vượt ngưỡng.
6. Cấp một lease mới hoặc gia hạn theo provider contract; ghi event riêng.
7. Cập nhật thời hạn session/credential phù hợp và kiểm chứng thực tế.

Không sửa expiresAt trong bản ghi audit cũ để giả vờ grant ban đầu luôn kéo dài. **Renewal là một quyết định và sự kiện mới**, giữ được lịch sử quyền cũ.

### 4.5. Thu hồi sớm khi context đổi

Những trigger có thể thu hồi trước expiry:

- Incident đã đóng hoặc task hoàn tất.
- Actor rời team, đổi role, bị disable hoặc authentication assurance không còn.
- Owner/service thay đổi hoặc target được decommission.
- Policy version mới thu hẹp quyền.
- Phát hiện credential compromise hoặc hành vi bất thường.
- Approver thu hồi approval theo chính sách.
- Session vượt duration hoặc idle limits.

Việc thu hồi phải ghi **trigger, actor/system initiator, thời điểm, target và kết quả**. Với sự cố credential bị lộ, có thể cần rotate/revoke downstream credentials theo workflow riêng, vì đóng JIT grant không tự thu hồi secret đã đọc được trong phiên.

## 5. Enforce thời hạn ở nơi quyền thực sự có hiệu lực

### 5.1. Portal không phải enforcement point

Ghi một trường expiresAt trong database của portal không làm IAM, Kubernetes, SSH hay cloud provider tự động hết quyền. IDP phải biết **grant được thực thi ở đâu và cơ chế nào có thể hết hạn/thu hồi**:

| Lớp thực thi | Cách có thể giới hạn thời gian | Điều cần kiểm chứng |
|---|---|---|
| IAM/PAM role assignment | Temporary role binding hoặc time-bound entitlement | Provider đã áp đúng subject/resource và tự hết hạn chưa |
| Short-lived token | Access token/certificate có expiry | Resource server thực sự từ chối sau expiry |
| Kubernetes RBAC | RoleBinding/credential được quản lý và cleanup | RBAC binding còn tồn tại hay đã bị gỡ; token có scope đúng |
| SSH | Short-lived certificate/authorized principal | SSH server có trust/validity policy và session termination |
| Cloud console/session | Federation/session duration | Session đang mở có thể tiếp tục sau token expiry không |
| Database/queue | Temporary principal/grant nếu provider hỗ trợ | Connection pool/session cũ còn hoạt động không |
| Session broker | Lease và max session duration | Active data channel bị ngắt khi tới hạn |
| Application API | Scoped token hoặc server-side grant check | Request đang xử lý có reauthorize hay chỉ kiểm tra lúc đầu |

Không phải provider nào cũng có native temporary grants. Khi phải tạo binding rồi cleanup, cần **lease controller/reconciler** theo dõi, retry thu hồi và phát cảnh báo. Không được tuyên bố quyền tự hết hạn nếu chỉ có scheduled job nhưng không có bằng chứng nó chạy thành công.

### 5.2. Mô hình lease và adapter

~~~yaml
# Ví dụ data model; không phải schema provider chuẩn.
grant:
  grantId: grant-781
  subject: user:developer-42
  capability: service.runtime.inspect
  target:
    serviceId: inventory-api
    environment: production
    resourceUid: runtime-resource-502
  issuedAt: "2027-02-01T09:03:00Z"
  expiresAt: "2027-02-01T09:18:00Z"
  providerBindingRef: iam-binding/bind-781
  state: ACTIVE
  policyVersion: "3"
  revokeRequired: true
~~~

Adapter nên có các thao tác idempotent như **ensureGrant**, **inspectGrant**, **revokeGrant** và **verifyDenied**. Nếu provider timeout sau khi đã tạo binding, lần reconcile sau phải phát hiện binding đó thay vì tạo thêm grant trùng. Nếu revoke trả timeout, không giả định revoke thất bại hay thành công; truy vấn lại trạng thái thực.

### 5.3. TTL ở nhiều lớp phải nhất quán

Giả sử grant có hạn 15 phút nhưng credential sống 60 phút, quyền có thể tiếp tục được sử dụng nếu provider chỉ dựa vào credential. Ngược lại, credential hết hạn sau 5 phút trong khi session dự kiến kéo dài 10 phút có thể làm thao tác giữa phiên thất bại. Cần thiết kế **effective expiry** sao cho:

- Credential không có thời hạn dài hơn giới hạn cho phép của grant nếu nó đại diện quyền đó.
- Session max duration không vượt grant/session policy.
- Backend chặn tạo session mới ngay khi grant hết hạn hoặc bị revoke.
- Active session được terminate theo policy; không trông chờ credential expiry cắt một kênh đã mở.
- Provider binding được thu hồi hoặc có cơ chế tự hết hạn đã kiểm chứng.
- Event evidence ghi các thời hạn thực tế, không chỉ requested TTL.

Một số hệ thống có clock/propagation delay. Cần **safety margin** phù hợp, theo dõi revoke latency và từ chối gia hạn nếu không thể giữ giới hạn thực tế.

### 5.4. Reconciler cho grant mồ côi

Một quy trình định kỳ hoặc event-driven có thể tìm:

- Grant đã hết hạn nhưng provider binding còn.
- Session hết hạn nhưng connection vẫn active.
- Credential đã bị revoke nhưng record nội bộ vẫn ACTIVE.
- Request timeout sau provider apply và không có trạng thái kết luận.
- Binding không còn owner/target hợp lệ.
- Session record không có event closed/revoked sau một khoảng hợp lý.

Reconciler phải **đối chiếu actual provider state**, cleanup an toàn và ghi evidence. Các trường hợp không thể tự khôi phục cần alert và owner rõ. Không xóa grant record chỉ để làm sạch bảng; giữ lịch sử theo retention.

## 6. Session và operation có vòng đời riêng

### 6.1. Một grant có thể tạo nhiều session?

Policy có thể cho phép một grant mở một session hoặc nhiều session đồng thời. Mặc định an toàn là giới hạn **maxSessions**; nếu grant phục vụ một task đơn lẻ, có thể chỉ cho một phiên. Nếu hỗ trợ reconnect, phải xác minh lại actor, grant, target và expiry; không để connectionRef cũ mở lại phiên sau revoke.

Mô hình quan hệ:

~~~text
AccessRequest
   └── ApprovalDecision(s)
         └── AccessGrant
               ├── Credential(s)
               ├── Session(s)
               │     └── SessionEvents
               └── Operation(s)
                     └── OperationEvidence(s)
~~~

Một operation có thể chạy bất đồng bộ sau khi người dùng gửi request. Cần quyết định rõ nó **được phép tiếp tục sau khi session kết thúc hay không**. Ví dụ workflow scale có thể tiếp tục qua orchestrator sau khi UI đóng; shell tương tác thì phải chấm dứt khi session hết hạn. Đừng gắn mọi operation vào cùng một lifetime mà không xét semantics.

### 6.2. Session end khác operation completion

| Sự kiện | Có nghĩa gì | Không chứng minh |
|---|---|---|
| Session closed | Kênh tương tác đã kết thúc | Action đã hoàn tất hoặc rollback |
| Grant revoked | Quyền mới không còn được cấp qua binding đó | Credential khác không còn tồn tại |
| Operation completed | Workflow kết thúc theo state machine | Business outcome đã tốt |
| Verification passed | Các checks được định nghĩa đạt | Không có mọi side effects ngoài checks |
| Incident closed | Người chịu trách nhiệm kết thúc incident | Audit/evidence đã đầy đủ |
| Evidence archived | Evidence đã chuyển kho/retention | Nội dung đúng nếu nguồn đầu vào sai |

Ví dụ người dùng chạy diagnostic async, đóng browser và grant hết hạn. Workflow diagnostic có thể tiếp tục trong executor với service identity riêng nếu contract cho phép; nhưng session interactive phải đóng. Evidence phải chỉ ra **actor khởi chạy, service principal thực thi, operation ID và quyền đã ủy quyền**.

### 6.3. Quyền của service principal không phải quyền của người dùng

Một orchestrator thường thực thi action bằng workload identity/service account. Audit cần phân biệt:

- **Initiating actor:** người yêu cầu hoặc người xác nhận.
- **Approver:** người duyệt nếu có.
- **Executing principal:** identity mà adapter/provider thực sự dùng.
- **Target owner:** service/team chịu trách nhiệm resource.
- **System actor:** scheduler, expiry controller, reconciler hoặc automation.

Nếu chỉ log service account, không truy được người khởi xướng. Nếu chỉ log username, không biết provider đã thấy principal nào. **Ghi cả hai và quan hệ ủy quyền**.

### 6.4. Reconnect, retry và concurrent sessions

Một phiên mất kết nối có thể tạo trạng thái không chắc chắn: browser đã disconnect nhưng server-side process còn; retry tạo session thứ hai; grant đã revoke nhưng adapter chưa nhận event. Cần:

- Session ID duy nhất, connection generation/attempt ID.
- Max concurrent sessions và reconnect grace window.
- Idempotency key cho thao tác mở/đóng session khi phù hợp.
- Heartbeat/lease renewal do server quản lý, không để client tự kéo dài vô hạn.
- Revalidate quyền ở reconnect.
- Cleanup orphan session và ghi **UNKNOWN/RECONCILIATION_REQUIRED** nếu chưa xác minh.

Không suy user offline chỉ vì browser đóng; phải dựa vào broker/runtime signal.

## 7. Phân loại operation evidence và audit events

### 7.1. Event taxonomy

| Nhóm | Event ví dụ | Mục đích |
|---|---|---|
| Request | access.requested, access.cancelled, access.expired | Ai muốn gì và khi nào |
| Authorization | policy.evaluated, access.denied | Vì sao được/không được |
| Approval | access.approved, access.rejected, approval.expired | Ai quyết định trong phạm vi nào |
| Grant | access.granted, credential.issued, grant.renewed | Quyền nào được tạo |
| Session | session.opened, session.heartbeat, session.closed, session.terminated | Phiên thực tế |
| Operation | operation.accepted, operation.started, operation.step.completed | Hành động được yêu cầu/thực thi |
| Change | resource.changed, config.applied, deployment.updated | Thay đổi quan sát từ provider/runtime |
| Verification | health.checked, operation.verified, verification.failed | Kết quả checks |
| Revocation | grant.expired, access.revocation.requested, access.revoked | Quyền được đóng/thu hồi |
| Evidence | evidence.created, evidence.redacted, evidence.archived | Vòng đời bằng chứng |
| Security | policy.override, breakglass.used, suspicious.access | Ngoại lệ và phát hiện rủi ro |

Tên event là ví dụ. Cần taxonomy version và schema compatibility; không để mỗi service tự đặt tên event không có quy ước.

### 7.2. Event record có cấu trúc

Một event evidence nên có tối thiểu:

- **eventId:** duy nhất, dùng chống trùng.
- **eventType/schemaVersion:** tên và version schema.
- **occurredAt / observedAt / ingestedAt:** thời điểm xảy ra, được nguồn quan sát, được audit pipeline nhận.
- **actor:** subject, team/role và authentication context nếu phù hợp.
- **effectivePrincipal:** identity được dùng ở lớp provider/runtime.
- **target:** service/env/resource UID/region/tenant theo quyền dữ liệu.
- **action/capability:** action ID/version và operation ID.
- **authorization:** policy decision/version, approval reference, grant ID.
- **correlation:** request, incident, change, session và trace IDs.
- **result:** state, status/error code, provider response reference.
- **provenance:** source system, adapter, provider event ID, signature/sequence nếu có.
- **data classification:** sensitivity/retention label và redaction metadata.

Không nhét toàn bộ stdout, payload, credential hay raw database response vào event chung. Event nên trỏ tới evidence object đã được bảo vệ nếu cần nội dung chi tiết.

### 7.3. Ví dụ event access.granted

~~~json
{
  "eventId": "evt-acc-781-03",
  "eventType": "access.granted",
  "schemaVersion": "1.0",
  "occurredAt": "2027-02-01T09:03:00Z",
  "observedAt": "2027-02-01T09:03:01Z",
  "ingestedAt": "2027-02-01T09:03:02Z",
  "actor": {
    "subjectId": "user-42",
    "teamId": "team-inventory",
    "authnContext": "mfa"
  },
  "effectivePrincipal": "jit-role/inventory-runtime-inspect",
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "runtime-resource-502"
  },
  "capability": "service.runtime.inspect",
  "grantId": "grant-781",
  "approvalRef": "approval-309",
  "policyVersion": "3",
  "expiresAt": "2027-02-01T09:18:00Z",
  "correlation": {
    "requestId": "access-req-309",
    "incidentId": "INC-321"
  },
  "source": {
    "system": "idp-access-broker",
    "providerBindingRef": "binding-781"
  },
  "result": "CONFIRMED"
}
~~~

Đây là JSON minh họa. Subject ID và resource identifiers trong audit cần được bảo vệ theo policy; không hiển thị toàn bộ cho mọi developer.

### 7.4. Schema versioning và event evolution

Khi thêm trường hoặc thay semantics, cần:

- Version schema hoặc áp quy tắc backward-compatible đã công bố.
- Consumer chấp nhận field không biết mà vẫn bảo toàn raw event theo policy.
- Không đổi nghĩa eventType cũ để biểu diễn trạng thái khác.
- Có migration/replay strategy cho event đã lưu.
- Kiểm thử producer và audit query/report.
- Lưu schema version cùng event để diễn giải bằng chứng nhiều năm sau.

Một event access.revoked của schema v1 có thể khác schema v2 nếu v2 thêm provider verification. Không đọc event cũ rồi suy rằng đã có verification field khi thời điểm đó chưa ghi.

## 8. Nguồn gốc, toàn vẹn và tính chống sửa của bằng chứng

### 8.1. Append-only và tamper-evident

Audit evidence có giá trị khi người có quyền production không thể dễ dàng sửa hoặc xóa dấu vết của chính mình. Có thể kết hợp:

- **Append-only event ingestion:** service phát event mới, không sửa event cũ.
- **Restricted write/read roles:** producer chỉ ghi phạm vi của mình; auditor có quyền đọc riêng.
- **Immutable/WORM retention** nếu yêu cầu pháp lý/kiểm soát phù hợp.
- **Hash chaining hoặc signed batches** để phát hiện event bị thay đổi sau khi ghi.
- **Provider-native audit logs** làm nguồn độc lập với portal/broker.
- **Separation of duties:** người vận hành resource không tự quản trị/xóa kho audit.
- **Access audit cho chính audit store:** ai đọc/export/retention-delete evidence?

Không phải mọi tổ chức cần blockchain hay cryptographic ledger. Điều quan trọng là **threat model, khả năng phát hiện sửa/xóa và người quản trị độc lập**. Hash chain không bảo vệ event giả được tạo ngay từ nguồn; cần xác minh identity/provenance của producer.

### 8.2. Ví dụ hash chain khái niệm

~~~text
event_1_hash = H(canonical(event_1))
event_2_hash = H(event_1_hash || canonical(event_2))
event_3_hash = H(event_2_hash || canonical(event_3))

signed_checkpoint = Sign(audit_key, {
  sequence_range,
  final_hash,
  checkpoint_time,
  schema_set
})
~~~

Đây là pseudocode minh họa. Cần định nghĩa canonical serialization, key management, rotation, checkpoint cadence và cách kiểm tra khi có event thiếu. Hash chain có thể phát hiện sửa đổi trong chuỗi được bảo vệ, nhưng **không tự chứng minh tính đầy đủ nếu attacker có thể bỏ event trước khi chuỗi được tạo**. Đối chiếu thêm provider logs và expected event transitions.

### 8.3. Provenance từ provider/runtime

Khi action thay đổi resource, bằng chứng mạnh hơn thường gồm:

- ID operation nội bộ và provider request/operation ID.
- Identity principal mà provider thực sự xác thực.
- Resource UID, revision và thời gian provider ghi nhận.
- Provider-native audit event/change record.
- Desired state trước/sau và effective state sau khi reconcile.
- Verification result từ health/SLI/data checks.
- Adapter version và policy decision.

Một event nội bộ ghi “restart requested” chỉ chứng minh platform đã nhận request. Nó không chứng minh Kubernetes đã rollout, cloud API đã thay đổi hoặc ứng dụng đã hồi phục.

### 8.4. Nguồn có thể sai hoặc không đáng tin

Application logs, stdout/stderr và dữ liệu do workload ghi ra có thể bị giả mạo hoặc chứa chuỗi độc hại. Cần phân biệt **system-generated metadata** với **untrusted application payload**. Không dùng log message làm nguồn duy nhất xác nhận actor, target hay policy decision. Không để nội dung event điều khiển automation hoặc ghi đè bằng chứng tin cậy.

## 9. Tương quan sự kiện và timeline điều tra

### 9.1. Những ID cần liên kết

| Entity | ID nên có | Mục đích |
|---|---|---|
| Access request | requestId | Theo dõi yêu cầu và approval |
| Approval | approvalId | Quyết định của người duyệt |
| Grant | grantId | Quyền thực được cấp |
| Credential | credentialRef/fingerprint | Xác định credential mà không lưu secret |
| Session | sessionId + connectionAttemptId | Phiên và reconnect |
| Operation | operationId | Workflow/action được thực hiện |
| Runtime resource | UID/revision | Đối tượng thực sự bị tác động |
| Provider event | providerEventId/requestId | Bằng chứng độc lập |
| Incident/change | incidentId/changeId | Ngữ cảnh nghiệp vụ |
| Evidence object | evidenceId/hash | Nội dung đã lưu và kiểm tra integrity |

Correlation ID giúp nối các record, nhưng **không phải authorization token**. Biết một sessionId không được phép xem recording hoặc evidence nếu actor không có quyền.

### 9.2. Ví dụ timeline

~~~text
Inventory API / production / INC-321

09:00:00  access.requested       request=access-req-309 actor=user-42
09:02:00  access.approved        approval=approval-309 approver=oncall-lead
09:03:00  access.granted         grant=grant-781 expires=09:18
09:05:00  session.opened         session=sess-781 target=runtime-502
09:06:20  operation.started      operation=op-441 action=runtime.inspect
09:06:21  operation.completed    evidence=evidence-441
09:10:03  session.terminated     reason=idle-timeout
09:10:05  runtime.connection.closed
09:10:06  access.revocation.requested
09:10:07  access.revoked         providerBinding=confirmed-absent
09:10:08  evidence.archived      auditBatch=batch-91
~~~

Timeline giả định này cần được tạo từ event thực có provenance. Event có thể đến lệch thứ tự do pipeline; UI nên sắp theo occurredAt/causal relation và hiển thị late-arrival nếu ảnh hưởng diễn giải.

### 9.3. Trạng thái không được suy từ một event

- access.approved không chứng minh access.granted.
- access.granted không chứng minh session.opened.
- session.closed không chứng minh grant revoked.
- operation.accepted không chứng minh provider applied.
- provider applied không chứng minh verification passed.
- evidence.archived không chứng minh nội dung đúng.
- Không có event không chứng minh hành động không xảy ra nếu nguồn audit có gap.

Bằng chứng nên mô tả **trạng thái đã quan sát** và nguồn quan sát. Khi thiếu một mắt xích, đánh dấu unknown/gap thay vì tự nối bằng giả định.

## 10. Ghi nhận bằng chứng thao tác có ý nghĩa

### 10.1. Phân biệt intent, request, provider change và outcome

| Evidence | Điều chứng minh | Điều không chứng minh |
|---|---|---|
| Request body đã lưu | Actor gửi ý định/parameters | Action đã chạy |
| Approval record | Người có thẩm quyền chấp thuận phạm vi | Runtime state còn hợp lệ lúc apply |
| Grant provider record | Entitlement đã tạo | User thực sự dùng quyền |
| Session log | Phiên mở/đóng theo broker signal | Mọi lệnh/side effect được ghi đầy đủ |
| Provider audit event | Provider nhận/áp API action | Business service khỏe |
| Config diff | Desired state thay đổi | Runtime đã reconcile |
| Runtime observation | Resource state tại thời điểm | Không có tác động gián tiếp |
| SLI/business verification | Tín hiệu/outcome theo DoD | Không có mọi side effects chưa đo |

Một operation evidence bundle tốt liên kết **request, approval, grant, session, provider operation, state before/after, verification và revocation**.

### 10.2. Ghi lại parameters và diff mà không lộ secret

Evidence cần đủ chi tiết để tái dựng quyết định nhưng không sao chép secret:

- Lưu normalized action parameters và phiên bản schema.
- Lưu resource IDs/revisions và effective values được phép.
- Mask secret fields, access tokens, session cookies và private keys.
- Lưu fingerprint/reference của credential, không lưu plaintext.
- Ghi rõ field nào đã redacted và policy version.
- Với dữ liệu nhạy cảm, lưu evidence object riêng với access controls/retention phù hợp.
- Không lưu toàn bộ request body nếu có payload customer/business không cần cho audit.

Một diff có thể chứa hostname, tenant ID hoặc customer metadata; **redaction không chỉ là xóa password**.

### 10.3. Evidence cho thao tác cấu hình

Khi developer dùng config action:

1. Ghi desired config revision trước và sau.
2. Ghi actor, approval, target, operation ID và policy.
3. Ghi validation result và schema version.
4. Ghi provider/GitOps reconciliation event.
5. Ghi effective runtime config nếu được phép đọc.
6. Ghi verification/health gate và residual drift.
7. Ghi rollback/compensation nếu có.

Không đánh đồng commit Git thành runtime config đã áp. Nếu reconciliation thất bại, evidence phải phản ánh **desired/effective drift**.

### 10.4. Evidence cho restart/scale/restore

Với restart/scale, ghi resource/replica count trước và sau, rollout events, readiness, actual disruption và verification. Với restore, ghi backup reference, recovery point, data owner approval, source/target DB identity, RPO/RTO expectation, operation ID, verification/reconciliation và điểm dữ liệu không thể khôi phục. **Không lưu bản dump/database payload vào audit event**; evidence phải được bảo vệ riêng theo data policy.

## 11. Bảo vệ audit evidence: privacy, redaction và retention

### 11.1. Audit data cũng là dữ liệu nhạy cảm

Audit trail có thể chứa danh tính nhân viên, team, lịch làm việc, tên service, topology, IP, thông tin incident, command metadata, resource IDs và nội dung recording. Vì vậy audit store không phải nơi “ai cũng đọc được vì đó chỉ là log”.

Cần phân loại ít nhất:

- **Access metadata:** ai yêu cầu, ai duyệt, thời hạn, policy decision.
- **Security events:** denied access, suspicious activity, privilege escalation, break-glass.
- **Operation metadata:** action, target, normalized parameters, state transitions.
- **Runtime/provider evidence:** resource IDs, configuration diffs, provider operation references.
- **Session recording/transcript:** có thể chứa code, secrets, customer data và dữ liệu cá nhân.
- **Business verification:** outcome metrics hoặc evidence có thể tiết lộ giao dịch/khách hàng.

Mỗi loại có thể có retention, residency, encryption và quyền truy cập khác nhau. Không nên gom tất cả vào một bucket với cùng thời hạn.

### 11.2. Redaction từ nguồn và theo schema

Ưu tiên **không thu thập secret/payload không cần thiết**. Sau đó mới áp dụng các lớp:

1. Schema chỉ cho phép trường cần thiết; reject hoặc quarantine field ngoài hợp đồng nếu có nguy cơ.
2. Credential chỉ lưu reference/fingerprint, không lưu plaintext token/key.
3. Redaction theo field classification, không chỉ regex trên message.
4. Mask customer identifiers hoặc chuyển sang pseudonymous IDs khi mục tiêu audit không cần danh tính gốc.
5. Tách raw evidence có độ nhạy cao khỏi event index phục vụ tìm kiếm.
6. Ghi redaction policy/version và trường nào đã bị che.
7. Kiểm thử structured logs, multiline, encoding và payload edge cases.

Regex có thể bỏ sót secret mới hoặc nhầm dữ liệu hợp lệ. **Redaction không thay thế data minimization**.

### 11.3. Ai được đọc audit?

| Vai trò | Quyền thường cần |
|---|---|
| Developer/service owner | Xem lịch sử operation của service mình trong scope |
| Requester | Xem request/grant/session của chính mình và evidence được phép |
| On-call/incident responder | Xem timeline cần cho incident theo quyền |
| Security/IAM auditor | Truy vấn access/policy/revocation evidence theo mandate |
| Platform operator | Xem health/operation events của platform; không mặc định đọc payload nhạy cảm |
| Compliance/privacy owner | Xem bằng chứng theo yêu cầu và policy |
| Audit store administrator | Quản trị storage nhưng không tự mặc nhiên được đọc mọi nội dung |

Quyền **đọc audit** phải độc lập với quyền **tạo access grant**. Người quản trị hệ thống có thể vận hành pipeline nhưng không nên có khả năng sửa/xóa evidence mà không để lại dấu vết.

### 11.4. Retention, deletion và legal hold

Retention policy cần xác định:

- Thời hạn theo loại event/evidence và mục đích.
- Data residency/region, encryption và backup.
- Ai có quyền yêu cầu export, deletion hoặc legal hold.
- Cách xóa evidence ở primary store, replicas, backups và derived indexes theo policy.
- Cách lưu bằng chứng tối thiểu để chứng minh deletion/retention action.
- Quy tắc khi session recording có dữ liệu nhạy cảm ngoài dự kiến.
- Khi nào legal hold ngăn việc xóa và ai có thẩm quyền.

Không giữ recording vô thời hạn “phòng khi cần audit”. Ngược lại, không xóa audit evidence sớm hơn yêu cầu bắt buộc. **Retention phải là một phần của contract và data governance**, không phải quyết định tùy tiện của người viết connector.

### 11.5. Integrity và confidentiality cùng quan trọng

Một audit record không bị sửa nhưng ai cũng đọc được vẫn có thể gây rò rỉ; một record mã hóa nhưng admin có thể xóa không để lại dấu vết vẫn không đủ tin cậy. Thiết kế phải cân bằng:

- Encryption at rest/in transit.
- Key separation và rotation.
- Restricted access, short-lived credentials cho auditor khi phù hợp.
- Immutable checkpoints và independent monitoring.
- Audit việc đọc/export/retention-delete chính evidence.
- Backup/restore của audit system và kiểm tra tính toàn vẹn sau phục hồi.

## 12. Event delivery: duplication, ordering, late arrival và missing events

### 12.1. Event pipeline thường là at-least-once

Một producer có thể gửi event thành công nhưng mất response; retry tạo duplicate. Một event có thể đến sau event khác vì queue partition, provider callback hoặc mạng chậm. Vì vậy consumer nên:

- Dùng **eventId** để deduplicate trong phạm vi nguồn/schema phù hợp.
- Giữ **occurredAt**, **observedAt**, **ingestedAt** riêng.
- Dùng sequence/version của nguồn nếu có.
- Gắn causal/correlation IDs để nối state transitions.
- Không xóa event chỉ vì timestamp đến muộn.
- Xác định cửa sổ late-arrival và quy tắc cập nhật timeline.
- Giữ raw immutable record và tạo materialized view riêng cho UI/report.

Exactly-once end-to-end thường không nên được hứa chỉ vì broker hỗ trợ transaction ở một đoạn pipeline. Provider, adapter, storage và consumer đều có failure modes riêng.

### 12.2. Idempotency và event deduplication

Một event duplicate không nên tạo hai lần grant, hai lần revoke hoặc hai operation outcome. Dùng eventId và source identity; với side-effecting consumer, cần idempotency key và reconciliation actual state. **Deduplicate evidence không có nghĩa bỏ qua event khác nhau cùng nội dung**: hai lần user thực sự thử thao tác vẫn cần hai records.

### 12.3. Event order không phải causal order

Ví dụ event provider operation.completed có thể đến trước operation.started từ audit broker do hai pipeline khác nhau. UI không nên sắp thứ tự nhân quả chỉ bằng wall-clock. Có thể dùng:

- Sequence numbers từ một nguồn.
- Operation step index/version.
- Causal reference/parent event.
- Provider request ID và correlation ID.
- Workflow state transitions có version.
- Source-specific ordering guarantees được ghi rõ.

Nếu không đủ bằng chứng để xếp thứ tự, hiển thị **ordering uncertain** hoặc grouped timeline, không bịa chuỗi chính xác.

### 12.4. Missing events và audit gaps

Một khoảng trống có thể do producer crash, queue backlog, schema reject, clock skew, provider không phát event hoặc retention/indexing lỗi. Cần phát hiện bằng:

- Heartbeat/checkpoint từ từng producer.
- Sequence gap detection nếu nguồn có sequence.
- Expected event transition monitoring.
- Dead-letter/quarantine queue và schema rejection metrics.
- Reconciliation với provider-native audit.
- Audit pipeline lag và ingestion completeness.
- Alerts khi nguồn critical không gửi event trong cửa sổ dự kiến.

**Không có event access.revoked không chứng minh quyền còn hoạt động; cũng không chứng minh đã bị thu hồi.** Hệ thống phải truy vấn entitlement thực và biểu thị state chưa xác minh.

### 12.5. Quarantine và sửa schema

Event không hợp lệ không nên âm thầm bị drop. Cần quarantine có giới hạn truy cập, error code, producer/source và thời điểm. Khi sửa consumer/schema, replay phải giữ original event ID và provenance, ghi rõ replay/reprocessing event. Không sửa nội dung gốc để phù hợp parser mới.

## 13. Khi audit, IAM hoặc broker gặp sự cố

### 13.1. Fail closed ở đâu?

Không phải mọi lỗi audit đều giống nhau. Chính sách cần phân loại:

- **Access grant mới:** nếu audit bắt buộc và không ghi được evidence, thường phải từ chối cấp quyền mới.
- **Interactive session đang hoạt động:** nếu recording/audit mất, quyết định terminate, pause hoặc chuyển emergency path phải được định nghĩa trước theo risk.
- **Operation có side effect:** không bắt đầu nếu không ghi được request/approval/provider references bắt buộc.
- **Read-only diagnostics ít rủi ro:** có thể có policy riêng nếu evidence fallback vẫn đủ.
- **Expiry/revocation:** không được bỏ qua chỉ vì audit pipeline đang lỗi; phải thực hiện revoke và ghi durable local/outbox evidence để gửi lại.

**Không được fail open toàn bộ hệ thống** để giữ UX khi audit store lỗi. Nhưng cũng không được để expiry controller ngừng thu hồi quyền vì event bus không hoạt động.

### 13.2. Outbox pattern và durable evidence

Một service có thể ghi state transition và audit intent vào **transactional outbox** cùng transaction nghiệp vụ; publisher chuyển event sang audit pipeline, retry và deduplicate. Điều này giảm rủi ro state đã đổi nhưng event chưa được gửi. Tuy nhiên, provider side effect ở hệ ngoài database vẫn cần provider reference và reconciliation; outbox không tự tạo distributed transaction với IAM/Kubernetes.

### 13.3. Tách trạng thái thực thi khỏi trạng thái evidence

Một operation có thể thành công ở provider nhưng audit event chưa được ingest. Cần state thể hiện:

- **EXECUTION_SUCCEEDED / EVIDENCE_PENDING**
- **EXECUTION_UNKNOWN / RECONCILIATION_REQUIRED**
- **EXECUTION_FAILED / EVIDENCE_RECORDED**
- **REVOKE_CONFIRMED / AUDIT_DELIVERY_PENDING**

Không gộp thành FAILED chung rồi retry side effect. Cũng không báo SUCCEEDED toàn phần nếu evidence bắt buộc còn thiếu. Có thể cho user biết **hành động đã được xác minh nhưng audit đang đồng bộ**, kèm owner và deadline khắc phục.

### 13.4. Audit store outage và emergency operations

Nếu sự cố chính là IAM/audit/broker, có thể cần emergency access. Cần quy trình được thiết kế trước:

- Incident commander hoặc authorized responder kích hoạt.
- Dùng identity cá nhân hoặc emergency credential được kiểm soát, không shared account vô danh.
- Ghi evidence dự phòng có timestamp/sequence, scope và người chứng kiến theo policy.
- Giới hạn target/capability/TTL.
- Khi hệ thống hồi phục, reconcile provider logs và evidence dự phòng.
- Ghi gap, nguyên nhân và hậu kiểm; không âm thầm chèn event như thể nó đã được ghi trực tuyến.

## 14. Case study A — JIT access cho inventory-api production

### 14.1. Bối cảnh

Developer thuộc team-inventory đang trực incident INC-321. Họ cần xem runtime health của inventory-api production để xác minh connection pool và trạng thái process. Policy cho phép capability **service.runtime.inspect** trong tối đa 15 phút, session tối đa 10 phút và không cho arbitrary shell.

### 14.2. Request và approval

~~~json
{
  "requestId": "access-req-309",
  "actor": {
    "subjectId": "user-42",
    "teamId": "team-inventory"
  },
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "runtime-resource-502"
  },
  "capability": "service.runtime.inspect",
  "purpose": {
    "category": "incident-investigation",
    "incidentId": "INC-321"
  },
  "requestedTtlMinutes": 15,
  "requestedSessionMinutes": 10
}
~~~

Backend xác minh actor/team/incident/target, policy version và approver. Nếu approval cần người trực độc lập, người yêu cầu không tự duyệt. Grant được gắn với resource UID đã resolve, không chỉ tên service.

### 14.3. Grant và session evidence

Khi provider binding được tạo và xác minh, hệ thống ghi event access.granted cùng provider reference, issuedAt/expiresAt. Khi broker mở phiên, ghi session.opened với actual target, session ID và effective principal. Một diagnostic operation trong phiên ghi operation.started/completed cùng evidenceRef. Không lưu token hay raw output có secret vào event chung.

### 14.4. Hết hạn và xác minh

Khi tới giới hạn session:

1. Broker gửi terminate và ngắt data channel.
2. Grant controller chặn session mới.
3. IAM/runtime adapter thu hồi binding/credential.
4. Adapter kiểm tra provider state hoặc xác minh request bị deny.
5. Event session.closed, access.revocation.requested và access.revoked được ghi riêng.
6. Nếu provider timeout, state chuyển **REVOCATION_PENDING**, alert platform owner và reconciler thử lại.

Không coi event access.granted hết TTL là bằng chứng đã revoke. Chỉ khi provider binding/credential/session được xác minh mới đánh dấu trạng thái phù hợp.

### 14.5. Sau incident

Evidence bundle liên kết request, approval, policy, grant, session, diagnostic operation, provider events, verification và revocation. Developer/incident responder chỉ xem phần evidence thuộc quyền. Security auditor có thể truy cập event đầy đủ theo mandate. Session recording nếu có được giữ theo retention class riêng.

## 15. Case study B — Quyền tạm cho notification-worker scale action

### 15.1. Nhu cầu

On-call của notification-worker cần giảm consumer concurrency để xử lý tình trạng downstream provider rate-limit, sau đó phục hồi khi backlog ổn định. Đây là **operation có state**, không phải chỉ mở shell. Quyền cần gắn với action cụ thể như **service.capacity.scale** và target worker production.

### 15.2. Quyền theo operation contract

Grant có thể cho phép scale trong một range đã được policy duyệt, ví dụ từ 8 xuống không thấp hơn 4 consumers; nhưng backend vẫn cần đánh giá queue lag, in-flight messages, SLO và owner. Nếu muốn scale dưới ngưỡng, phải xin approval mới. Grant không tự cấp quyền purge/replay queue hoặc thay cấu hình broker.

### 15.3. Evidence theo vòng đời

- access.requested: actor, service, target, desired capacity, incident.
- policy.evaluated: range, current capacity, queue lag gate và policy version.
- access.approved: approver và parameters đã duyệt.
- access.granted: capability/target/TTL được cấp.
- operation.started: executor principal và operation ID.
- resource.changed: provider/runtime capacity trước/sau.
- verification: queue lag, processing rate, retry/DLQ và freshness.
- access.revoked: entitlement thực đã mất hiệu lực.
- aftercare: kết quả và các message effects còn tồn tại.

Operation orchestrator có thể tiếp tục verification sau khi interactive session của on-call đóng; audit cần phân biệt **người khởi xướng** với **service identity tiếp tục thực thi**.

## 16. Kiểm thử thời hạn, bằng chứng và tính toàn vẹn

### 16.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Request/approval | Đúng actor/target/TTL | Approval expired, reused, wrong approver |
| Grant | Provider binding đúng scope | Binding tồn tại sau expiry |
| Credential | Token/cert bị từ chối sau expiry | Credential copy dùng sau revoke |
| Session | Terminate đúng duration | Session còn sống sau grant expiry |
| Renewal | Revalidate và issue lease mới | Client tự kéo dài TTL |
| Revocation | Provider xác nhận absent/denied | Revoke timeout nhưng UI báo thành công |
| Actor attribution | User + effective principal được ghi | Chỉ có service account hoặc username chung |
| Event schema | Producer hợp lệ | Unknown field/schema incompatible |
| Deduplication | Duplicate event được xử lý một lần | Hai operation thật bị gộp nhầm |
| Ordering | Sequence/correlation được giữ | Late event làm timeline sai |
| Integrity | Tamper detection pass | Sửa/xóa event/checkpoint |
| Completeness | Heartbeat/checkpoint đầy đủ | Producer ngừng gửi mà không alert |
| Privacy | Secret được loại/mask | Token trong output/recording/export |
| Retention | Evidence hết hạn đúng policy | Xóa sớm hoặc giữ vô hạn |
| Audit outage | Durable fallback/revoke vẫn chạy | Fail-open cấp quyền mới |
| Reconciliation | Orphan grants được phát hiện | Provider timeout gây binding trùng |

### 16.2. Negative tests quan trọng

1. Requester yêu cầu TTL 8 giờ trong khi policy tối đa 15 phút → backend từ chối hoặc clamp theo contract, không tin client.
2. Approval hết hạn trước lúc cấp grant → yêu cầu approval mới.
3. Actor rời team sau approval nhưng trước issue → revalidate và deny.
4. Provider tạo binding nhưng response timeout → reconcile, không tạo grant trùng.
5. Grant hết hạn trong khi session vẫn mở → broker terminate, không chỉ chặn session mới.
6. Session đóng nhưng role binding còn → REVOCATION_PENDING, alert và retry.
7. Credential bị copy và dùng sau expiry → resource server từ chối.
8. User yêu cầu renewal sau khi incident đóng → policy từ chối hoặc yêu cầu context mới.
9. Renewal đổi target/capability → không sửa grant cũ; tạo request/approval mới.
10. User đóng browser nhưng server process còn → phát hiện orphan session.
11. Event access.revoked gửi hai lần → deduplicate bằng event identity.
12. Hai operation khác nhau có payload giống nhau → vẫn giữ hai audit records.
13. Provider event đến trước broker event → timeline thể hiện late arrival, không giả causal order.
14. Producer ngừng heartbeat → audit completeness alert.
15. Event schema sai bị quarantine và không bị drop im lặng.
16. Hash chain bị sửa → integrity verification phát hiện.
17. Raw token xuất hiện trong event payload → redaction/quarantine và incident handling.
18. Audit store lỗi trong lúc expiry → quyền vẫn được thu hồi, evidence vào durable fallback.
19. Reconciler mất quyền đọc provider → không đánh dấu REVOKED khi chưa xác minh.
20. Retention job chạy khi evidence đang legal hold → dữ liệu được giữ theo policy.

### 16.3. Kiểm thử end-to-end

~~~text
1. Tạo access request từ identity đã xác minh.
2. Chạy policy và ghi approval hoặc denial.
3. Cấp provider entitlement có TTL ngắn.
4. Xác minh binding thực tại provider/runtime.
5. Mở session với actor/target đúng và ghi session ID.
6. Thực hiện operation có operation ID và evidence reference.
7. Đóng session trước expiry; xác minh connection đã đóng.
8. Revoke grant và kiểm tra provider từ chối quyền cũ.
9. Đối chiếu event timeline, correlation IDs và source provenance.
10. Mô phỏng provider timeout, duplicate event và late arrival.
11. Kiểm tra audit integrity, access permissions và retention.
12. Xác nhận không còn orphan session/binding/credential.
~~~

Test phải dùng sandbox, synthetic identity và target được ủy quyền. Không copy production credentials hoặc cố truy cập dữ liệu thật để chứng minh revoke.

## 17. Đo chất lượng JIT và operation evidence

### 17.1. Chỉ số quyền và thời hạn

| Metric | Định nghĩa gợi ý | Giá trị |
|---|---|---|
| **JIT coverage** | Tỷ lệ privileged access được cấp qua time-bound grants | Nhận biết standing access còn lại |
| **Standing privilege inventory** | Số/quy mô quyền dài hạn có owner và review | Tìm quyền thừa |
| **Grant issuance latency** | Từ request hợp lệ tới provider grant confirmed | DX của access flow |
| **Expired grant cleanup lag** | Từ expiry tới provider revoke confirmed | Đo cửa sổ quyền mồ côi |
| **Revocation success rate** | Grant tới hạn được xác minh thu hồi / grant tới hạn | Đo enforcement thật |
| **Orphan session rate** | Phiên còn sống sau expected termination | Tìm lỗi broker/runtime |
| **Renewal rate** | Tỷ lệ grant cần gia hạn | Có thể chỉ ra TTL quá ngắn hoặc job scope mơ hồ |
| **Unauthorized attempts blocked** | Truy cập bị từ chối đúng policy | Theo dõi security guardrail |

Không tối ưu bằng cách giảm TTL đến mức mọi công việc phải renew liên tục. Chọn TTL theo **job duration, risk, capability và provider propagation**.

### 17.2. Chỉ số evidence quality

| Metric | Ý nghĩa |
|---|---|
| **Evidence completeness** | Tỷ lệ workflow có đủ các event bắt buộc theo contract |
| **Provider correlation coverage** | Tỷ lệ change/action có provider operation reference |
| **Audit ingestion lag** | Thời gian từ occurredAt tới ingestedAt |
| **Event duplicate rate** | Số duplicate trên tổng event, theo producer |
| **Sequence/gap detection** | Số khoảng trống chưa giải quyết |
| **Integrity verification failures** | Hash/signature/checkpoint không hợp lệ |
| **Audit retrieval time** | Thời gian tìm evidence cho incident/audit request |
| **Sensitive data findings** | Số sự kiện secret/payload bị phát hiện trong evidence |
| **Retention compliance** | Evidence được lưu/xóa đúng policy và legal hold |
| **Attribution coverage** | Tỷ lệ operation có initiating actor và executing principal |

Một event đầy đủ field nhưng sai nguồn không phải evidence quality tốt. Nên phân biệt **schema completeness, provenance confidence và outcome verification**.

### 17.3. Ví dụ scorecard giả định

Trong một tháng có 200 privileged access grants:

| Kết quả | Số lượng |
|---|---:|
| Grant provider-confirmed | 196 |
| Issue chưa xác minh sau timeout | 4 |
| Đến hạn trong kỳ | 180 |
| Revoke được provider xác minh | 176 |
| Revocation pending | 4 |
| Workflow có đủ event bắt buộc | 188 / 200 |
| Workflow có provider correlation | 184 / 200 |

Không thể nói “98% access an toàn” chỉ vì 196/200 grants được tạo. Bốn issue chưa rõ cần reconcile; bốn revoke pending là **quyền có nguy cơ còn tồn tại**; 12 workflow thiếu event bắt buộc cần xem producer/audit pipeline. Mẫu số phải phân biệt grant đang active hợp lệ với grant đã đến hạn.

### 17.4. Đo DX và giảm ma sát

Theo dõi time-to-access, approval wait, số lần renew, tỷ lệ bị deny vì metadata sai, tỷ lệ operation phải nhờ platform engineer và thời gian truy xuất evidence cho incident. Phân tích theo capability/environment/cohort, không dùng recording để đánh giá năng suất cá nhân ngoài mục đích công bố.

**Mục tiêu sản phẩm:** đúng người có thể hoàn thành nhiệm vụ trong cửa sổ phù hợp, quyền tự đóng đúng hạn, và khi cần có thể dựng lại chuỗi sự kiện đáng tin cậy mà không cần lưu quá nhiều dữ liệu nhạy cảm.

## 18. Anti-pattern và cách khắc phục

| Anti-pattern | Rủi ro | Thay thế |
|---|---|---|
| Chỉ lưu expiresAt ở portal | Provider quyền vẫn còn | Enforce TTL ở IAM/runtime/credential/broker |
| Một TTL chung cho request/grant/session | Session/credential vượt hạn | Tách clocks và lifecycle |
| Grant 15 phút nhưng token 1 giờ | Credential dùng sau grant | Short-lived token và resource-side expiry |
| Token hết hạn nhưng session vẫn sống | Access tiếp tục qua connection | Active-session termination |
| Đóng browser được coi là revoke | Server process/role binding còn | Provider verification và reconciler |
| Renewal chỉ sửa expiry cũ | Mất lịch sử quyết định | Event/request renewal mới |
| Cấp cluster-admin vì ngắn hạn | Blast radius vẫn rất lớn | Least privilege + short TTL |
| Log chỉ username | Không biết principal thực thi | Initiating actor + effective principal |
| Log chỉ service account | Không truy người khởi xướng | Correlation với actor/approval |
| Event ghi trước provider apply | Bằng chứng sai | Provider-confirmed state và reconciliation |
| Audit event chứa raw credential | Kho evidence thành secret store | Data minimization/fingerprint |
| Event thiếu schema version | Không diễn giải được lâu dài | Versioned schema |
| Exactly-once được hứa toàn hệ | Duplicate/lost events vẫn xảy ra | Idempotency, dedupe và reconciliation |
| Timestamp dùng để suy causal order | Timeline sai do clock skew | Sequence/causal IDs/source semantics |
| Không có heartbeat/gap detection | Audit bị thiếu im lặng | Completeness monitoring |
| Hash chain được coi là đủ | Không phát hiện event giả trước ingestion | Provider-native evidence và source authentication |
| Ghi recording vô hạn | Tích lũy dữ liệu nhạy cảm | Retention, access controls và purpose |
| Audit admin có thể xóa dấu vết | Mất tính độc lập | Separation of duties, immutable checkpoints |
| Revoke fail bị coi là thành công | Orphaned privilege | REVOCATION_PENDING + alert/retry |
| Audit outage làm dừng expiry | Quyền vẫn còn vì event bus lỗi | Durable revoke path/outbox |
| Operation success bị suy từ session closed | Không biết business outcome | State riêng cho session, operation, verification |
| Không phân biệt requester và executor | Không truy được ủy quyền | Record cả human actor và service principal |

## 19. Lộ trình triển khai JIT và operation evidence

### Giai đoạn 1 — Kiểm kê quyền và workflow

1. Inventory privileged roles, tokens, SSH keys, bindings và session types.
2. Xác định owner, target, environment, capability và nguồn cấp quyền.
3. Liệt kê các request/approval/grant/session/operation states hiện tại.
4. Phân loại data sensitivity và retention cho audit/session recording.
5. Chọn một use case nhỏ như runtime inspect của inventory-api production.
6. Định nghĩa maximum TTL, session duration, renewal và revocation SLA theo policy.

**Đầu ra:** quyền dài hạn cần xử lý, JIT scope và lifecycle contract có owner.

### Giai đoạn 2 — Xây enforcement và lease lifecycle

1. Tích hợp SSO/MFA và identity/team ownership.
2. Tạo access request/approval/grant records có scope.
3. Xây provider adapters cho issue/inspect/revoke/verify.
4. Tích hợp credential/session expiry và active-session termination.
5. Xây reconciler cho grants/sessions mồ côi.
6. Xác minh provider thực sự từ chối quyền sau expiry/revoke.
7. Tách operation lifetime khỏi interactive session lifetime.

**Đầu ra:** JIT grant được enforce và thu hồi có bằng chứng trên sandbox.

### Giai đoạn 3 — Event schema và audit evidence

1. Định nghĩa event taxonomy/schema version.
2. Gắn actor, effective principal, target, policy, approval, grant, session và operation IDs.
3. Kết nối provider-native audit events.
4. Xây append-only pipeline, outbox/retry/deduplication và gap detection.
5. Tạo correlation timeline và evidence bundle.
6. Phân quyền audit store, mã hóa, retention, redaction và legal hold.
7. Thiết kế audit outage/recovery và reconciliation.

**Đầu ra:** chuỗi bằng chứng có provenance, integrity và privacy controls.

### Giai đoạn 4 — Kiểm thử và pilot

1. Test expiry, renew, revoke, copied credentials và orphan sessions.
2. Test provider timeout, duplicate/late events, clock skew và schema mismatch.
3. Test audit outage không làm ngừng revoke.
4. Test quyền đọc/export evidence và retention deletion.
5. Pilot với một nhóm on-call/service owner.
6. Đo access latency, revocation lag, completeness và developer feedback.
7. Sửa các lỗ hổng trước khi mở rộng capabilities.

**Đầu ra:** JIT/evidence capability có support owner, runbook và kết quả kiểm chứng.

### Giai đoạn 5 — Mở rộng và vận hành liên tục

1. Mở rộng adapters theo workload và provider.
2. Rà standing privileges và các exception/break-glass.
3. Theo dõi orphan grants, audit gaps và provider drift.
4. Review TTL/renewal dựa trên job duration và risk, không nới mặc định.
5. Version schema/policy và công bố migration.
6. Kiểm tra phục hồi audit store và integrity checkpoints.
7. Loại bỏ event/recording không cần thiết theo retention.

**Đầu ra:** quyền tạm và bằng chứng thao tác là năng lực vận hành được duy trì như một sản phẩm.

## 20. Checklist và bài tập thực hành

### 20.1. Checklist thiết kế

**Access scope và thời hạn**

- [ ] Grant gắn actor, team, purpose, service, environment, resource và capability.
- [ ] Requested TTL không thể vượt maximum policy.
- [ ] Request, approval, grant, credential, session, operation và retention có clocks riêng.
- [ ] Credential expiry và active session termination được thực thi ở lớp phù hợp.
- [ ] Renewal là quyết định mới có revalidation/reapproval.
- [ ] Có early revoke trigger và provider verification.
- [ ] Có reconciler cho orphan binding/session/credential.
- [ ] JIT không cấp quyền rộng chỉ vì TTL ngắn.

**Evidence và audit**

- [ ] Event taxonomy/schema version được công bố.
- [ ] Ghi initiating actor và effective principal.
- [ ] Ghi target UID/revision, action/version, policy/approval, grant/session/operation IDs.
- [ ] Phân biệt occurredAt, observedAt và ingestedAt.
- [ ] Có provider-native references khi action thay resource.
- [ ] Evidence phân biệt request, grant, session, operation, verification và revoke.
- [ ] Event IDs/idempotency xử lý duplicate mà không gộp hai thao tác thật.
- [ ] Có sequence/causal correlation và gap/late-arrival monitoring.
- [ ] Append-only/tamper-evident controls và independent access audit.
- [ ] Audit store có encryption, access control, retention, redaction và legal hold.

**Failure handling và vận hành**

- [ ] Provider timeout được reconcile trước retry.
- [ ] Audit outage không làm fail-open grant mới hoặc dừng expiry/revoke.
- [ ] Có durable fallback/outbox cho evidence quan trọng.
- [ ] Revocation chưa xác minh có state/owner/alert.
- [ ] Session closed không bị suy thành operation completed.
- [ ] Operation completed không bị suy thành business outcome passed.
- [ ] Có runbook cho orphan grants, session leak và audit gaps.
- [ ] Có test credential reuse, cross-scope, clock skew và schema evolution.
- [ ] Có KPI cho JIT coverage, revoke lag, evidence completeness và data exposure.

### 20.2. Bài tập A — Thiết kế JIT grant

Developer thuộc team-inventory cần xem runtime của inventory-api production trong một incident. Hãy định nghĩa:

1. Actor/team/role và authentication assurance.
2. Service/environment/resource UID và capability.
3. Incident reference và approval policy.
4. Maximum grant TTL, credential expiry, session duration và idle timeout.
5. Trigger revoke sớm và renewal rule.
6. Provider binding cần tạo/kiểm tra/thu hồi.
7. Bằng chứng cần có trước khi grant được coi là ACTIVE.
8. Điều gì xảy ra nếu provider tạo quyền nhưng API timeout?

**Tiêu chí đạt:** grant không rộng hơn mục đích, và trạng thái ACTIVE chỉ được dùng khi entitlement thực đã xác minh.

### 20.3. Bài tập B — Dựng event timeline

Một request có các event sau: access.requested, access.approved, access.granted, session.opened, operation.started, operation.completed, session.closed. Không có access.revoked event; provider API trả timeout khi revoke.

Hãy:

- Xác định điều gì đã biết và chưa biết.
- Phân biệt session end với grant revocation.
- Chọn state cuối và người chịu trách nhiệm.
- Thiết kế query/reconciliation để kiểm tra binding thực.
- Quyết định có cần ngắt credential/active session theo emergency policy không.
- Ghi evidence của retry/revoke result mà không sửa event gốc.

### 20.4. Bài tập C — Xử lý audit event đến muộn và trùng

Một provider gửi hai bản event giống nhau với cùng providerEventId; một event access.revoked được ingest trước session.closed do clock lệch.

Hãy thiết kế:

1. Quy tắc dedupe và giữ raw event.
2. Cách sắp timeline mà không bịa causal order.
3. Cách thể hiện occurredAt/ingestedAt.
4. Cách phát hiện producer gap.
5. Cách đối chiếu provider audit với broker events.
6. Cách xử lý nếu schema mới thêm trường verification mà event cũ không có.

### 20.5. Bài tập D — Bảo vệ evidence

Audit recording có thể chứa một token test và customer identifier. Hãy đề xuất:

- Data classification cho event metadata và recording.
- Field-level redaction/data minimization.
- Ai được đọc/export evidence và audit việc truy cập.
- Retention, backup, legal hold và deletion verification.
- Cách xử lý nếu phát hiện secret đã được ghi vào recording.
- Vì sao hash chain không đủ chứng minh event đầy đủ hoặc nguồn không giả mạo?

### 20.6. Bài tập E — Đánh giá số liệu

Trong 200 privileged access grants: 196 provider-confirmed, 4 issue chưa rõ sau timeout. Có 180 grant tới hạn; 176 revoke được provider xác minh, 4 đang REVOCATION_PENDING. Có 188 workflow đủ event bắt buộc và 184 workflow có provider correlation.

Hãy:

1. Tính grant confirmation rate.
2. Tính confirmed revocation rate trên các grant tới hạn.
3. Xác định các nhóm cần reconcile và vì sao không thể gọi toàn bộ là an toàn.
4. Phân biệt evidence completeness với provider correlation coverage.
5. Đề xuất ba alert/runbook ưu tiên.
6. Nêu một cải tiến DX không làm nới quyền hoặc giảm retention bắt buộc.

### Câu hỏi tự kiểm tra

1. TTL của grant khác TTL của session và credential thế nào?
2. Vì sao portal expiresAt không tự thu hồi provider permission?
3. Khi nào một grant được coi là ACTIVE?
4. Vì sao EXPIRED khác REVOKED?
5. Renewal cần kiểm tra những gì và tại sao phải tạo evidence mới?
6. Đóng browser có chứng minh session đã kết thúc không?
7. Vì sao audit phải ghi cả initiating actor và executing principal?
8. Event nào chứng minh provider đã thực thi thay đổi?
9. occurredAt, observedAt và ingestedAt khác nhau thế nào?
10. Vì sao event đến muộn không được drop?
11. Idempotency xử lý duplicate khác việc gộp hai thao tác thật ra sao?
12. Hash chain có thể phát hiện điều gì và không chứng minh điều gì?
13. Vì sao provider-native audit log là nguồn bổ sung quan trọng?
14. Tại sao audit store cần kiểm soát người đọc và người xóa?
15. Redaction khác data minimization thế nào?
16. Legal hold ảnh hưởng retention ra sao?
17. Khi audit pipeline lỗi, vì sao expiry/revoke vẫn phải tiếp tục?
18. Operation completed có đồng nghĩa business outcome thành công không?
19. Làm sao phát hiện orphan grant/session?
20. Những chỉ số nào cho thấy JIT thực sự giảm standing privilege?

**Tiêu chí hoàn thành:** thiết kế phải nối được **actor → request → approval → grant/credential → session/operation → provider/runtime evidence → verification → expiry/revocation confirmation → retention/aftercare**.

## Kết luận

**Áp dụng thời hạn truy cập tạm và ghi nhận bằng chứng thao tác** là một năng lực nền tảng để IDP vận hành production có trách nhiệm. JIT giới hạn cửa sổ sử dụng quyền, nhưng chỉ hiệu quả khi TTL được thực thi ở IAM/runtime/credential/session; grant hết hạn phải dẫn tới ngăn phiên mới, kết thúc phiên đang mở và xác minh entitlement thực đã bị thu hồi. Renewal cần revalidation và sự kiện mới, không kéo dài âm thầm quyền cũ.

Bằng chứng cần nối được người khởi xướng, người duyệt, principal thực thi, target, policy, grant, session, operation, provider change, verification và revocation. Audit pipeline phải xử lý event trùng/đến muộn/mất, bảo vệ provenance và integrity, đồng thời áp dụng data minimization, redaction, access control và retention đúng mục đích. Khi thiếu bằng chứng hoặc chưa xác minh được thu hồi, hệ thống phải nói rõ **UNKNOWN/REVOCATION_PENDING** và giao owner xử lý.

Giá trị sản phẩm không nằm ở việc có thật nhiều audit events hay cấp quyền nhanh bằng mọi giá. Nó nằm ở khả năng **cấp đúng quyền trong đúng thời gian, kết thúc quyền có kiểm chứng và tái dựng đáng tin cậy điều đã xảy ra**, để developer tự phục vụ mà vẫn bảo vệ dữ liệu, production và trách nhiệm vận hành của toàn nền tảng.

