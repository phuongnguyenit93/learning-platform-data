# Đồng bộ thay đổi thành viên và thu hồi quyền khi rời tổ chức

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và các golden paths. Vì IDP kết nối danh tính nhân viên, team, service ownership, workload, cloud và CI/CD, thay đổi nhân sự phải được đồng bộ kịp thời để quyền không tồn tại lâu hơn nhu cầu.

## 1. Bài toán: nhân viên đã rời tổ chức nhưng vẫn còn quyền trong nền tảng

Một kỹ sư thuộc team billing nghỉ việc. HR đã cập nhật trạng thái nhân viên, hệ thống SSO đã vô hiệu hóa tài khoản và email công ty không còn đăng nhập được. Tuy nhiên, người này vẫn có thể còn:

- Membership trong group của Git hosting, Kubernetes hoặc cloud account.
- Role maintainer trên service catalog và quyền deploy production.
- Personal access token, SSH key, API key hoặc session chưa hết hạn.
- Approval đang chờ hoặc operation đã enqueue trong IDP.
- Quyền truy cập database, secret store, artifact registry và dashboard.
- Quyền sở hữu service, repository, alert routing hoặc tài nguyên dùng chung.
- Quyền quản trị bot, automation identity hoặc webhook do cá nhân tạo.
- Credential trong máy local, runner hoặc pipeline đã cấu hình từ trước.

**Offboarding không kết thúc ở việc khóa tài khoản SSO.** Quyền đã được đồng bộ tới nhiều hệ thống, token có vòng đời riêng, tài nguyên có owner và các workflow bất đồng bộ có thể tiếp tục sau khi người dùng bị vô hiệu hóa.

IDP cần quy trình quản lý vòng đời thành viên gồm joiner, mover và leaver; nguồn sự thật rõ ràng; đồng bộ membership có thể retry; thu hồi phiên và credential; chuyển ownership; xử lý job đang chạy; và audit chứng minh từng bước đã hoàn tất.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nguồn sự thật về nhân sự, danh tính đăng nhập, team membership và service ownership.
2. Thiết kế luồng joiner/mover/leaver giữa HRIS, IdP, directory, IDP và hệ thống downstream.
3. Đồng bộ group/role qua SCIM, webhook, event bus hoặc reconciliation job.
4. Thu hồi access token, refresh token, sessions, SSH/PAT/API keys và cloud sessions theo khả năng từng hệ thống.
5. Xử lý quyền tồn tại trong Git, Kubernetes, cloud, secrets, CI/CD và service catalog.
6. Chuyển service/resource ownership trước hoặc trong khi offboarding mà không xóa tài nguyên ngoài ý muốn.
7. Xử lý operation, approval và worker job đang chạy khi principal mất quyền.
8. Thiết kế retry, idempotency, out-of-order event handling và trạng thái hoàn tất có bằng chứng.
9. Xây dựng kiểm thử và metrics cho tốc độ thu hồi, quyền mồ côi và chất lượng trải nghiệm.

## 2. Joiner, mover, leaver: ba loại thay đổi cần xử lý khác nhau

Vòng đời nhân sự thường có ba nhóm sự kiện:

| Loại | Thay đổi | Mục tiêu IDP |
|---|---|---|
| **Joiner** | Nhân viên/nhà thầu bắt đầu làm việc | Tạo principal, gán team và baseline access theo vai trò |
| **Mover** | Chuyển team, chức danh, dự án, vùng hoặc trách nhiệm | Thêm quyền mới và thu hồi quyền cũ theo thứ tự có kiểm soát |
| **Leaver** | Rời tổ chức, hợp đồng kết thúc hoặc bị chấm dứt | Chặn đăng nhập, thu hồi quyền, chuyển ownership và đóng các access paths |

### Joiner: cấp quyền theo vai trò và nhu cầu công việc

Một nhân viên mới vào team platform có thể cần quyền xem catalog, tạo service trong sandbox và đọc tài liệu nội bộ. Không nên tự động cấp production deploy, cloud console admin hoặc quyền đọc secrets chỉ vì người đó thuộc team platform.

Joiner flow nên xác minh trạng thái active, manager/team, employment type, start date và các điều kiện onboarding. Quyền baseline được gán từ role/capability catalog có owner, review date và scope.

### Mover: thay đổi quyền là một giao dịch có thứ tự

Kỹ sư chuyển từ billing sang analytics có thể cần quyền trên service analytics nhưng phải mất quyền maintainer của billing. Nếu chỉ thêm group mới, quyền cũ sẽ tích lũy. Nếu thu hồi quyền cũ quá sớm, công việc đang bàn giao có thể bị gián đoạn.

Mover flow cần tính cả:
- Quyền mới cần cấp và thời điểm hiệu lực.
- Quyền cũ cần thu hồi và các ngoại lệ tạm thời.
- Service ownership, approval authority và on-call responsibilities.
- Pending deployment, incident, migration hoặc resource lifecycle operation.
- Tài nguyên cá nhân cần chuyển cho team.

### Leaver: disable nhanh, cleanup có kiểm soát

Khi nhân viên rời tổ chức, khả năng đăng nhập và tạo hành động mới cần bị chặn theo chính sách ngay tại thời điểm hiệu lực. Sau đó hệ thống thu hồi downstream memberships, sessions, tokens, keys, grants và chuyển ownership. Một số bước cleanup có thể cần thời gian, nhưng chúng không được để leaver tiếp tục khởi tạo thay đổi mới.

## 3. Nguồn sự thật: HRIS, IdP, directory và service catalog không cùng vai trò

Một hệ thống offboarding dễ sai khi nhiều hệ thống đều có thể ghi trạng thái “active”, “owner” hoặc “member”. Hãy xác định authority cho từng loại dữ liệu.

| Nguồn | Dữ liệu authoritative điển hình | Không nên tự suy ra |
|---|---|---|
| **HRIS/Workforce system** | Employment status, start/end date, worker type, manager, organization | Quyền truy cập cloud resource cụ thể |
| **Identity Provider (IdP)** | Account state, authentication methods, sessions, group claims theo cấu hình | Service ownership nếu không được đồng bộ |
| **Directory/team registry** | Membership, team hierarchy, role assignment | Trạng thái hợp đồng nếu không phải HR authority |
| **Service catalog** | Service owner, lifecycle owner, dependencies, on-call metadata | Employment status của người đó |
| **Authorization service** | Quyết định quyền hiện hành trên action/resource | Sự kiện HR gốc |
| **Downstream provider** | Effective role bindings, token/session, actual access | Ý định business của team |
| **IDP lifecycle orchestrator** | Tiến độ workflow, retry, evidence, reconciliation | Nguồn nhân sự gốc |

### Một người có thể có nhiều loại quan hệ

- Nhân viên thuộc team billing.
- Người đó là maintainer của invoice-api.
- Người đó là approver của database production.
- Người đó là on-call primary.
- Người đó tạo một personal token cho Git.
- Người đó là owner của một automation hoặc dashboard.

Các quan hệ này có vòng đời và authority khác nhau. Khi employment kết thúc, quyền cá nhân phải bị thu hồi; service ownership và on-call coverage cần chuyển cho người/nhóm khác; tài nguyên production vẫn tồn tại theo lifecycle của nó.

### Không dùng email làm định danh duy nhất

Email có thể đổi, alias có thể bị tái sử dụng và account có thể được rename. Hãy dùng stable subject/principal ID gắn với issuer/tenant làm khóa liên kết. Khi một nhân viên rời tổ chức, không chuyển quyền bằng cách gán email cũ cho người mới.

## 4. Kiến trúc đồng bộ membership và quyền

Một mô hình phổ biến:

~~~mermaid
flowchart TD
    HR["HRIS / Workforce system"] --> EVT["Lifecycle event / SCIM provisioning"]
    EVT --> ORCH["Identity lifecycle orchestrator"]
    ORCH --> DIR["Directory / Team registry"]
    ORCH --> IDP["Identity Provider"]
    ORCH --> AUTHZ["Authorization service"]
    ORCH --> CAT["Service catalog ownership"]
    ORCH --> GIT["Git / Source control"]
    ORCH --> K8S["Kubernetes / Cloud IAM"]
    ORCH --> SEC["Secret store / API credentials"]
    ORCH --> CI["CI/CD / Artifact registry"]
    ORCH --> AUDIT["Lifecycle audit + evidence"]
    GIT --> RECON["Reconciliation"]
    K8S --> RECON
    SEC --> RECON
    CI --> RECON
    RECON --> ORCH
~~~

Sơ đồ là mô hình logic; không bắt buộc mỗi thành phần là một microservice. Có thể dùng IdP lifecycle workflow, SCIM connector, event bus, scheduled reconciler hoặc kết hợp.

### Nguyên tắc kiến trúc

1. **Một authority cho mỗi dữ liệu:** HRIS quyết định employment; directory quyết định membership; catalog/ownership registry quản lý service owner.
2. **Event để nhanh, reconciliation để chắc:** webhook/SCIM có thể đến trễ hoặc mất; periodic sync phát hiện drift.
3. **Desired state và observed state tách biệt:** hệ thống biết cần revoke gì và downstream đã thực sự revoke chưa.
4. **Idempotent operations:** cùng một event xử lý nhiều lần không gây hỏng trạng thái.
5. **Fail closed với access mới:** khi không xác minh được principal active hoặc membership, không cấp quyền mới có rủi ro cao.
6. **Evidence per target:** một leaver workflow chỉ hoàn tất khi các hệ thống trong scope có trạng thái và bằng chứng tương ứng.

## 5. SCIM, event bus và reconciliation: kết hợp để đồng bộ đáng tin cậy

SCIM (System for Cross-domain Identity Management) cung cấp giao thức chuẩn để quản lý user và group qua hệ thống hỗ trợ. Trong thực tế, không phải mọi provider đều hỗ trợ đầy đủ các resource/operation hoặc xử lý disable giống nhau.

| Cơ chế | Điểm mạnh | Giới hạn |
|---|---|---|
| **SCIM push** | IdP đẩy create/update/deactivate/group changes tới app | Provider có thể không hỗ trợ mọi thuộc tính hoặc group semantics |
| **HRIS webhook/event** | Phát hiện thay đổi nhân sự gần thời gian thực | Event có thể duplicate, trễ, sai thứ tự hoặc mất |
| **Directory sync** | Đồng bộ membership/group tập trung | Có thể eventual consistency và mapping không đầy đủ |
| **Scheduled reconciliation** | Phát hiện drift và event bị bỏ lỡ | Không tức thời; cần quản lý API quota |
| **Manual break-glass** | Xử lý trường hợp provider lỗi hoặc khẩn cấp | Dễ bỏ sót audit nếu không được kiểm soát |

### Mô hình kết hợp

- HRIS phát lifecycle event.
- Orchestrator xác thực event, ghi lifecycle case và enqueue downstream tasks.
- IdP/SCIM cập nhật account/group.
- Connector áp membership tới các provider hỗ trợ.
- Reconciler định kỳ đọc trạng thái thực tế và so với desired state.
- Mọi mismatch tạo task/alert có owner và SLA.

### SCIM deactivate và delete không giống nhau

Deprovisioning thường cần vô hiệu hóa user hoặc bỏ group membership để chặn access, nhưng xóa user object có thể làm mất lịch sử, ownership hoặc khả năng audit. Cần hiểu semantics của từng provider: deactivate, suspend, remove membership, hard delete, revoke sessions và token revocation là những thao tác riêng.

## 6. Lifecycle event: version, idempotency và thứ tự

Event có thể được phát nhiều lần hoặc đến sai thứ tự. Ví dụ, event “moved to analytics” đến sau event “terminated” do queue delay. Nếu chỉ áp event theo thời điểm nhận, tài khoản đã rời tổ chức có thể bị kích hoạt lại.

### Event envelope minh họa

~~~json
{
  "eventId": "evt-2026-0091",
  "eventType": "WorkerEmploymentEnded",
  "subjectRef": "person://workforce/worker-73",
  "effectiveAt": "2026-12-01T17:00:00Z",
  "sourceRevision": 1842,
  "source": "workforce-system",
  "correlationId": "lifecycle-271"
}
~~~

Đây là dữ liệu minh họa. Event consumer cần xác minh issuer/signature hoặc trust channel, schema/version, tenant và source authority. Không tin `subjectRef`, status hoặc group do webhook công khai tự gửi.

### Idempotency

- Dùng event ID hoặc source revision làm deduplication key.
- Lưu event đã xử lý và task đã phát sinh.
- Downstream operation có idempotency key riêng.
- Repeated deactivate không gây lỗi hoặc khởi động lại account.
- Retry không nhân đôi ticket, notification hoặc ownership transfer.

### Out-of-order protection

Với mỗi subject, lưu source revision hoặc monotonic sequence nếu nguồn hỗ trợ. Từ chối áp một event có revision cũ hơn trạng thái đã ghi nhận. Nếu không có sequence đáng tin, fetch trạng thái hiện hành từ source of truth trước khi thực hiện hành động có thể re-enable hoặc restore quyền.

**Không dùng timestamp nhận event làm thứ tự duy nhất.** Đồng hồ hệ thống, retry và queue delivery không bảo đảm thứ tự nghiệp vụ.

## 7. Membership mapping: group không đồng nghĩa role ở mọi hệ thống

Một group như `team-billing-developers` có thể được ánh xạ tới nhiều provider groups, nhưng các group không nhất thiết có cùng semantics.

| Nguồn membership | Downstream mapping | Quyền cần kiểm tra |
|---|---|---|
| HRIS organization/team | Directory team group | Membership có hiệu lực và worker active |
| Directory engineering group | Git organization/team | Repo access và branch protection role |
| Service catalog ownership | IDP service maintainer | Action/resource scope của service |
| Production approver group | Approval service role | Environment, risk tier, separation of duties |
| Cloud access group | Cloud IAM role binding | Account/project/resource conditions |
| Kubernetes team group | RBAC subject | Namespace, verbs, resource kinds |
| On-call rotation | Incident tooling | Lịch trực, escalation, incident role |

### Tránh group nesting không kiểm soát

Group lồng nhau có thể làm membership downstream khó dự đoán. Một người bị remove khỏi team trực tiếp nhưng vẫn kế thừa role từ group cha. Cần xác định provider có expand nested groups không, cách tính effective membership và cách audit đường kế thừa.

### Role mapping có version

Khi thay đổi mapping từ group sang permission, ghi version và owner. Nếu role mapping thay đổi, reconciler cần tính desired access mới cho tất cả principal bị ảnh hưởng, không chỉ người vừa được thêm vào group.

## 8. Joiner: cấp quyền tối thiểu và có thể mở rộng

Một joiner workflow không nên đồng bộ tất cả quyền của team cho người mới. Nó nên bắt đầu từ baseline và cấp quyền theo nhiệm vụ.

### Các bước joiner

1. Nhận event từ workforce source và xác minh worker active.
2. Tạo/mở principal trong IdP theo stable identifier.
3. Gán organization, team và employment type đã được phê duyệt.
4. Áp baseline access như portal, documentation và catalog read.
5. Resolve service/team responsibilities và request access cụ thể.
6. Cấp role theo capability và environment, không dùng blanket developer-admin.
7. Thiết lập MFA/device posture/session policies theo tiêu chuẩn tổ chức.
8. Đồng bộ downstream groups và kiểm tra effective membership.
9. Ghi evidence, owner và thời gian hoàn tất.

### Access package theo công việc

| Vai trò công việc | Baseline có thể phù hợp | Cần request/approval riêng |
|---|---|---|
| Developer | Catalog read, sandbox create, source repo team | Production deploy, secret value read |
| Service maintainer | Quản lý service metadata, staging operations | Production destructive action |
| On-call engineer | Incident dashboard, scoped operational actions | Organization IAM administration |
| Platform operator | Adapter operations theo capability | Global cloud admin/break-glass |
| Contractor | Project-specific repo/tool access, expiry | Long-lived broad organization membership |

Bảng là ví dụ, phải điều chỉnh theo chính sách tổ chức và dữ liệu thực tế. Employment type có thể ảnh hưởng expiry và access scope nhưng không tự động xác định mọi quyền.

## 9. Mover: cấp quyền mới và thu hồi quyền cũ có thứ tự

Mover là nguồn phổ biến gây **privilege accumulation**. Nhân viên được thêm vào team mới nhưng membership cũ vẫn tồn tại; họ có thể giữ quyền trên service, repository, production approver group hoặc cloud account mà không còn trách nhiệm.

### Quy trình mover

1. Xác minh thay đổi team/manager/role và effective date.
2. Tính desired access mới từ policy.
3. Lập danh sách quyền cũ cần remove, quyền mới cần add và quyền cần review.
4. Xác định service ownership, approval authority, on-call và resource responsibility.
5. Chuyển ownership/backup contacts trước khi bỏ quyền duy trì cần thiết.
6. Cấp quyền mới theo least privilege.
7. Thu hồi quyền cũ theo thứ tự đã định.
8. Reconcile provider effective membership và báo lỗi.
9. Lưu before/after snapshot và approval cho exception.

### Overlap window có giới hạn

Có thể cần overlap ngắn để bàn giao, nhưng phải có owner, lý do, scope và expiry. Không để quyền cũ tồn tại “cho tiện”. Với production privilege, có thể yêu cầu manager/service owner phê duyệt và tạo access grant tạm thời có ngày hết hạn.

### Mover không phải lúc nào cũng là leaver

Nếu nhân viên vẫn active nhưng chuyển team, không nên disable toàn bộ principal. Chỉ thay membership và quyền liên quan; quyền baseline của organization có thể giữ nguyên theo policy. Tuy nhiên, nếu source event cho biết employment đã ended, event cũ không được phép re-enable account chỉ vì một mover event đến trễ.

## 10. Leaver: trình tự offboarding và thứ tự ưu tiên

Offboarding cần bắt đầu từ **ngăn tạo access mới**, sau đó thu hồi các đường truy cập hiện có và xử lý trách nhiệm/tài sản. Thứ tự cụ thể phụ thuộc rủi ro và yêu cầu pháp lý, nhưng cần tránh để principal tiếp tục hoạt động trong lúc cleanup kéo dài hoặc xóa dữ liệu/tài nguyên trước khi chuyển ownership.

### Trình tự khuyến nghị

1. Xác nhận lifecycle event, subject, effective time và authority từ workforce source.
2. Tạo lifecycle case có correlation ID, scope và SLA.
3. Disable/lock principal tại IdP; chặn đăng nhập mới và token issuance.
4. Revoke sessions/refresh tokens và authentication factors có thể thu hồi.
5. Ngừng cấp credential mới, disable personal API tokens và automation do cá nhân kiểm soát.
6. Thu hồi downstream groups/roles, access grants và privileged memberships.
7. Dừng hoặc vô hiệu hóa SSH/PAT/webhook/app passwords theo provider.
8. Thu hồi quyền cloud/Kubernetes/secret store và kiểm tra effective access.
9. Chuyển service ownership, approval responsibilities, on-call và tài nguyên cá nhân.
10. Xử lý pending operations, approvals và active worker leases theo policy.
11. Reconcile downstream targets, thu thập evidence và báo lỗi chưa xử lý.
12. Đóng lifecycle case khi các control bắt buộc đạt; lưu exception còn hiệu lực với owner/expiry.

### Disable nhanh, cleanup có kiểm soát

Đối với leaver rủi ro cao hoặc chấm dứt ngay, disable IdP và thu hồi quyền đặc quyền là ưu tiên. Ownership transfer, retention và resource cleanup cần phối hợp nhưng không được trì hoãn disable. Một số provider không hỗ trợ revoke session tức thì; cần ghi rõ residual access window và biện pháp giảm thiểu.

### Không hard-delete danh tính quá sớm

Hard-delete user object có thể phá liên kết audit, issue ownership, attribution và khả năng điều tra. Ưu tiên deactivate/disable theo semantics của hệ thống, giữ immutable principal reference và lịch sử theo retention policy. Xóa dữ liệu cá nhân hoặc account object phải tuân thủ chính sách lưu trữ và quyền riêng tư.

## 11. Thu hồi theo từng lớp: account disable không tự thu hồi mọi credential

Mỗi access path có lifecycle riêng. Orchestrator cần biết thao tác nào do IdP thực hiện, thao tác nào phải gọi provider riêng và thao tác nào chỉ có thể hết hạn tự nhiên.

| Access path | Hành động thu hồi | Điều cần xác minh |
|---|---|---|
| IdP account | Disable/suspend | Không thể đăng nhập hoặc lấy token mới |
| Browser/SSO session | Revoke sessions nếu hỗ trợ | Session hiện tại bị vô hiệu hóa theo semantics provider |
| Refresh token | Revoke token/family/grant | Không thể đổi lấy access token mới |
| Access token | Revocation/introspection/short TTL | Resource server từ chối theo khả năng hỗ trợ |
| PAT/API token | List, revoke, rotate hoặc disable | Token cá nhân và token cũ không còn hoạt động |
| SSH key/certificate | Remove key, revoke certificate/CA mapping | Không thể xác thực bằng key đã thu hồi |
| Git deploy key/webhook | Rotate/revoke credential, disable integration | Không còn quyền ghi hoặc trigger |
| Cloud IAM | Remove group/role binding, revoke sessions khi hỗ trợ | Effective permission và active session |
| Kubernetes | Remove RBAC binding, revoke token/credential | Không còn access qua group, service account hay exec credential |
| Secret store | Revoke access, rotate secret nếu đã lộ | Workload hợp lệ vẫn truy cập được, leaver không |
| Database | Remove human role, rotate personal credential | Không còn direct login hoặc shared account |
| CI/CD | Remove environment approvals, runner access, PAT | Job mới không thể dùng quyền của leaver |
| SaaS/third-party app | SCIM deactivate/remove membership | App-specific sessions/tokens được xử lý |

### Token revocation có giới hạn

Một JWT access token đã phát có thể được resource server xác thực offline tới khi hết hạn nếu không có introspection/denylist hoặc revocation mechanism. Disable IdP account không đảm bảo mọi JWT đang tồn tại bị vô hiệu hóa ngay.

Biện pháp cần cân nhắc:
- Access token TTL ngắn cho privileged APIs.
- Introspection hoặc revocation checks cho tài nguyên nhạy cảm.
- Denylist/session version theo khả năng resource server.
- Rotate signing/credential material khi incident yêu cầu, không làm điều này cho mọi leaver nếu blast radius quá lớn.
- Worker và broker kiểm tra principal status ở thời điểm cấp grant/credential.
- Theo dõi expiry window còn lại của token không thể revoke tức thì.

**Không báo “đã thu hồi toàn bộ” khi chỉ mới disable SSO.** Báo cáo phải phân biệt revoked, disabled, expired, pending provider support và residual access.

## 12. Sessions, refresh tokens và credential cá nhân

### Session revocation

Một người có thể đang đăng nhập ở nhiều browser, CLI, mobile, IDE hoặc device. IdP có thể hỗ trợ global sign-out, session revoke, refresh token family revoke hoặc device session revoke; semantics khác nhau.

Offboarding workflow nên:
1. Disable account trước hoặc đồng thời với revoke session.
2. Revoke refresh token families và persistent grants.
3. Revoke device/remembered sessions nếu IdP hỗ trợ.
4. Kiểm tra app session độc lập có thể tồn tại sau SSO.
5. Yêu cầu downstream resource server xác thực lại theo chính sách.
6. Ghi nhận thời điểm request và xác nhận thực tế của IdP.

### Personal access tokens

PAT thường không bị thu hồi chỉ vì SSO session bị logout. Git hosting, package registry, cloud CLI và SaaS app có thể quản lý PAT riêng. Cần inventory hoặc policy giới hạn PAT, expiry bắt buộc, owner metadata và endpoint revoke.

Nếu provider không cho liệt kê token theo principal, cần giảm khả năng phát sinh từ đầu: cấm PAT lâu dài, dùng short-lived app installation/workload tokens, quản lý qua secret broker và có periodic audit.

### SSH keys và certificates

- Remove public key khỏi account và authorized key stores.
- Revoke SSH certificates/short-lived certs nếu có CA.
- Rotate shared host keys hoặc deploy keys nếu credential có thể đã bị chia sẻ.
- Kiểm tra authorized_keys nằm trong repository, runner image, bastion hoặc VM configuration.
- Thu hồi quyền của key cá nhân, nhưng không xóa key host/service của hệ thống mà leaver không sở hữu.

### Credential đã được sao chép

Không thể đảm bảo mọi bản sao secret trên máy cá nhân hoặc log đã biến mất. Nếu leaver có quyền đọc secret value, đánh giá secret nào họ đã có thể truy cập và rotate theo risk, không chỉ xóa identity. Với credential dùng chung, rotate có thể ảnh hưởng workload; cần phối hợp overlap/consumer verification.

## 13. Downstream deprovisioning: Git, cloud, Kubernetes, secrets và CI/CD

Một IDP cần connector inventory cho các hệ thống mà nó đã cấp quyền. Mỗi connector nên có deprovision contract: resolve subject, list effective bindings, revoke exact grants, verify và trả structured result.

### Git/source control

- Remove organization/team membership và repo collaborators.
- Revoke PAT, OAuth app grants, SSH keys và personal deploy credentials.
- Chuyển ownership của repository, package, project, webhook và environment.
- Remove production environment approver/deployer role.
- Kiểm tra team nesting, outside collaborators và bot accounts.
- Giữ commit attribution và audit history; không rewrite lịch sử chỉ vì author đã rời công ty.

### Cloud/IAM

- Remove group/role bindings và direct user grants.
- Revoke active sessions nếu provider hỗ trợ.
- Remove access keys, certificates, CLI credentials và federation grants do cá nhân sở hữu.
- Kiểm tra policy inheritance, resource-based policies và cross-account trust.
- Chuyển owner của billing alerts, support plans, account contacts và automation.
- Xác minh effective access sau khi propagation hoàn tất.

### Kubernetes

- Remove IdP group subjects khỏi RoleBinding/ClusterRoleBinding.
- Revoke client certificates hoặc user credentials nếu quản lý riêng.
- Kiểm tra kubeconfig, exec plugins, cached tokens và cluster access proxy.
- Không xóa ServiceAccount của workload chỉ vì leaver là người từng deploy nó.
- Kiểm tra quyền impersonate, bind, escalate và cluster-admin grants.

### Secrets, CI/CD và registry

- Remove secret store ACL và personal credentials.
- Revoke deployment approvals, environment reviewers và runner administration.
- Remove PAT/registry tokens và personal package publishing rights.
- Chuyển ownership của pipelines, schedules, webhooks, artifacts và release environments.
- Rotate secrets nếu leaver có thể đã biết hoặc export value.
- Verify job mới không còn chạy dưới identity cá nhân.

### Provider connector contract

~~~text
deprovision(subjectRef, lifecycleCase):
    assert lifecycleCase.sourceAuthorityVerified
    bindings = inventory.listEffectiveBindings(subjectRef)

    for binding in bindings:
        result = provider.revokeExactBinding(binding)
        evidence = provider.verifyBindingAbsent(binding)
        record(binding, result, evidence)

    tokens = credentialInventory.listOwnedCredentials(subjectRef)
    for token in tokens:
        record(provider.revokeOrExpire(token))

    return summarizeByTarget()
~~~

Đây là pseudocode. Hàm `listEffectiveBindings` có thể không được provider hỗ trợ đầy đủ; khi đó connector cần inventory nội bộ và reconciliation bổ sung, không tự tuyên bố mọi quyền đã được tìm thấy.

## 14. Cloud và Kubernetes: group removal, direct grants và active sessions

Một nhân viên có thể được cấp quyền qua group, direct assignment, resource policy hoặc federation trust. Chỉ remove group membership chưa đủ nếu direct grants còn tồn tại.

### Cloud effective access

Kiểm tra ít nhất:
- Group membership và nested groups.
- Direct role assignment trên subscription/project/account.
- Resource-level policy và bucket/database ACL.
- Cross-account assume-role trust hoặc workload impersonation.
- Access keys, certificates và session credentials.
- Support/admin contacts, billing owners và break-glass groups.
- Active sessions và propagation delay của provider.

### Kubernetes effective access

Kiểm tra:
- RoleBinding và ClusterRoleBinding có subject là user hoặc group.
- Group claim từ IdP và mapping của authenticator.
- Client certificates, kubeconfig và exec plugin cache.
- Proxy/gateway role mapping và impersonation.
- Cloud IAM integration cấp quyền vào cluster.
- ServiceAccount/token của workload do leaver sở hữu hoặc quản trị.

### Reconciliation theo effective permissions

Không chỉ đọc desired group membership. Cần truy vấn hoặc đánh giá policy thực tế để tìm direct grants, inherited roles và resource policies. Nếu provider API không cung cấp effective permission view, dùng policy analyzer/export hoặc inventory cập nhật liên tục, đồng thời ghi rõ coverage limitation.

## 15. Quyền trong IDP: service catalog, approval và platform admin

Leaver có thể có quyền nội bộ không xuất hiện trong IdP group thông thường:

- Service maintainer/owner.
- Template publisher hoặc catalog processor admin.
- Production approver.
- Capability/policy editor.
- Adapter configuration owner.
- Credential broker administrator.
- Audit reader hoặc incident responder.
- Organization/platform administrator.

Authorization service cần đánh giá lại membership và role grants khi principal bị disable. Cache quyền hoặc JWT claim cũ không nên cho phép tạo operation mới sau effective time.

### Approval đang chờ

Một approval được leaver đưa ra trước khi rời tổ chức có thể cần được đánh giá lại theo policy:
- Approval đã hoàn tất và immutable có thể giữ như evidence lịch sử.
- Approval chưa hoàn tất có thể hết hiệu lực hoặc yêu cầu reviewer khác.
- Nếu approver bị disable trước khi operation apply, policy cần xác định approval có còn hợp lệ.
- Không xóa audit event cũ; thêm event revoke/supersede nếu cần.

### Policy editor và admin roles

Nếu leaver là người duy nhất quản trị policy hoặc broker, cần chuyển ownership và đảm bảo có nhiều administrator được kiểm soát. Không tự động cấp global admin cho người thay thế; dùng privileged access workflow, dual control và emergency access được audit.

## 16. Service ownership và tài nguyên mồ côi

Offboarding không được làm mất trách nhiệm vận hành của service. Một service có thể tiếp tục chạy sau khi maintainer nghỉ việc; resource owner cần là team hoặc nhóm chịu trách nhiệm, không phụ thuộc một email cá nhân.

### Trước khi thu hồi quyền owner

1. Liệt kê service, repository, package, dashboards, alerts và infrastructure mà người đó sở hữu.
2. Xác định primary/secondary owner và team có quyền nhận.
3. Chuyển service catalog ownership qua workflow xác minh.
4. Chuyển repo admin, CODEOWNERS/branch protection owners và release approvals.
5. Chuyển on-call/escalation, incident schedules và notification destinations.
6. Chuyển billing/cost ownership, support contacts và automation.
7. Xác minh owner mới nhận quyền và có thể thực hiện trách nhiệm.
8. Thu hồi quyền cá nhân cũ sau khi ownership transfer đạt.

### Orphaned resource không đồng nghĩa resource cần xóa

Nếu service không còn maintainer, resource có thể vẫn phục vụ traffic hoặc giữ dữ liệu quan trọng. Hãy chuyển về team/platform lifecycle owner hoặc đưa vào quy trình service retirement. Không xóa bucket/database chỉ vì owner account đã bị disable.

### Shared resource

Một resource có nhiều consumer; leaver có thể chỉ là một consumer/maintainer. Cần xác định resource owner, consumer list, dependency graph và policy. Remove access của cá nhân không được làm gián đoạn workload của team khác.

### Ownership transfer record

~~~yaml
apiVersion: platform.example.org/v1
kind: OwnershipTransfer
metadata:
  transferId: transfer://lifecycle-271/service-invoice
spec:
  previousOwner: user://org/u-73
  newOwner: team://billing-platform
  resourceRefs:
    - service://billing/invoice-api
    - repository://billing/invoice-api
  initiatedBy: lifecycle-orchestrator
  approvedBy: user://org/team-manager-9
  effectiveAt: "2026-12-01T17:00:00Z"
status:
  phase: Verified
~~~

Đây là ví dụ contract. Hai trường `previousOwner` và `newOwner` phải được resolve từ registry có thẩm quyền. Không tin field owner do leaver hoặc người nhận tự khai; cần acceptance/evidence và audit.

## 17. Pending operations, worker jobs và approval khi principal rời tổ chức

Một operation có thể được tạo khi requester còn active nhưng thực thi sau effective offboarding time. Không có hành vi mặc định phù hợp mọi operation; cần policy theo risk và ownership.

| Trạng thái | Hướng xử lý |
|---|---|
| Draft/Preview, chưa side effect | Expire hoặc yêu cầu requester mới |
| Awaiting approval | Hủy hoặc chuyển reviewer hợp lệ |
| Approved, chưa claim | Revalidate grant/owner/policy trước khi execute |
| Claimed, chưa apply | Stop ở checkpoint hoặc chuyển owner có audit |
| Đang apply | Dừng an toàn nếu provider cho phép; ghi partial state |
| Provider accepted, chưa verify | Observe/reconcile; không giả định thất bại |
| Ready/completed | Giữ kết quả và audit; ownership vận hành chuyển cho team |
| RecoveryRequired | Gán recovery owner mới, giữ evidence và grant riêng |

### Requester rời tổ chức không tự động hủy mọi công việc

Một deployment đã được release owner phê duyệt có thể là trách nhiệm của team, không còn phụ thuộc nhân viên khởi tạo. Ngược lại, deletion chưa duyệt hoặc thay đổi quyền production có thể cần hủy ngay. Quy tắc phải được ghi trong operation policy theo loại action, không tùy ý worker.

### Revalidate delegation

- Principal không còn active.
- Grantor/approver và ownership còn hiệu lực hay không.
- Operation có owner team thay thế.
- Target/resource vẫn thuộc đúng service/tenant.
- Plan digest, approval và policy còn khớp.
- Credential chưa được cấp hoặc cần revoke.
- Worker lease và provider state có thể tiếp tục an toàn không.

**Không chuyển requester identity sang người khác bằng cách sửa trường requestedBy.** Nếu team tiếp nhận operation, ghi event transfer/assumption mới với actor và authority rõ; giữ requester gốc trong audit.

## 18. Human identity và workload identity: thu hồi đúng đối tượng

Leaver là human principal; workload của service không tự động phải bị tắt vì người tạo workload đã rời công ty. Nhưng workload identity có thể do cá nhân sở hữu hoặc có trust policy quá rộng, cần review.

| Identity | Ví dụ | Hành động khi người tạo rời tổ chức |
|---|---|---|
| Human principal | SSO account user-73 | Disable, revoke sessions/tokens |
| Personal credential | PAT/SSH/API key của user | Revoke/rotate |
| Workload identity | invoice-api runtime principal | Giữ nếu service còn hoạt động và owner mới nhận |
| CI automation principal | GitOps deployment identity | Chuyển owner, review scope và rotate nếu cần |
| Bot/service account | Catalog sync bot | Kiểm tra owner/team và credentials |
| Ephemeral runner identity | Job-specific federated identity | Hết TTL, revoke active session khi cần |
| Shared integration | Webhook/connector | Chuyển owner và rotate secret nếu leaver biết |

### Không dùng tài khoản cá nhân cho automation quan trọng

Nếu production deploy dựa vào PAT của một kỹ sư, offboarding sẽ làm pipeline dừng hoặc để lại token khó kiểm soát. Chuyển sang workload federation, app installation hoặc service principal có owner team, credential lifecycle và audit độc lập.

### Workload owner là team, không phải người tạo ban đầu

Catalog cần ghi service owner/team, technical contacts và operational owner. Creator có thể được lưu như provenance, nhưng không là authority vĩnh viễn. Khi nhân viên rời công ty, team vẫn có thể vận hành service với workload identity được kiểm soát.

## 19. Idempotency, retry và partial failure của offboarding

Offboarding đi qua nhiều provider, nên không thể giả định toàn bộ thay đổi là một transaction nguyên tử. IdP có thể disable thành công trong khi Git connector timeout; cloud role đã bị remove nhưng Kubernetes group sync vẫn pending.

### Mỗi target có trạng thái riêng

| Trạng thái | Ý nghĩa |
|---|---|
| Pending | Chưa gửi yêu cầu tới provider |
| Requested | Provider đã nhận request |
| Revoked | Provider xác nhận thao tác thu hồi |
| VerifiedAbsent | Đã quan sát quyền không còn hiệu lực |
| Expired | Credential tự hết hạn, đã xác minh |
| Unsupported | Provider không hỗ trợ thao tác cụ thể |
| FailedRetryable | Lỗi tạm thời, có thể retry |
| FailedPermanent | Cần can thiệp hoặc thay đổi cấu hình |
| ExceptionAccepted | Có ngoại lệ được chấp thuận, có owner và expiry |

### Retry an toàn

- Mỗi task có idempotency key gắn lifecycle case, subject và target.
- Revoke membership nhiều lần không làm hỏng connector.
- Trước retry, đọc trạng thái provider để biết thao tác đã thành công nhưng response bị mất hay chưa.
- Không tạo account/session mới khi xử lý event duplicate.
- Giới hạn retry và exponential backoff; có dead-letter/quarantine.
- Ghi nguyên nhân, provider request ID, attempt count và next retry.
- Khi task fail permanent, gán owner và escalation deadline.

### Không đánh đồng “API trả 200” với “quyền đã biến mất”

Provider có thể trả accepted/queued; propagation có thể chậm. Connector cần poll hoặc query effective binding. Nếu không có endpoint xác minh, ghi trạng thái Requested hoặc Unknown thay vì VerifiedAbsent.

## 20. Reconciliation: phát hiện quyền mồ côi và drift định kỳ

Event-driven sync giúp phản ứng nhanh nhưng không đủ để bảo đảm consistency. Reconciler cần so sánh desired membership/access với observed provider state.

### Desired state

Từ HRIS, directory, authorization registry và lifecycle case:
- Principal nào active?
- Principal thuộc team/group nào?
- Role nào còn được phép?
- Ownership/approver/on-call responsibility thuộc ai?
- Credential nào còn hiệu lực hoặc phải revoke?
- Exception nào đã được phê duyệt và chưa hết hạn?

### Observed state

Từ provider APIs/inventory:
- Account active/disabled.
- Effective group membership.
- Direct role assignments.
- Active sessions/keys nếu provider cung cấp.
- Service/repository ownership.
- Pending approvals và automation owners.
- Cloud/Kubernetes/secret access bindings.

### Drift classification

| Drift | Ví dụ | Hướng xử lý |
|---|---|---|
| Extra access | Leaver vẫn là Git team member | Revoke và verify |
| Missing access | Joiner thiếu group baseline | Reconcile sau khi xác minh active |
| Stale ownership | Service vẫn do leaver sở hữu | Transfer owner |
| Unknown credential | PAT không có owner metadata | Quarantine/rotate và điều tra |
| Inherited membership | Group cha vẫn cấp quyền | Sửa nguồn group và reconcile |
| Unsupported revocation | Provider không có session revoke | Theo dõi TTL, tăng kiểm soát |
| Stale approval | Approver đã rời tổ chức | Re-evaluate pending operation |
| Orphan automation | Pipeline dùng PAT cá nhân | Chuyển sang workload identity |

### Reconciliation không được tự cấp quyền mới một cách mù quáng

Nếu observed state thiếu một quyền, reconciler chỉ thêm lại khi desired state và principal active đã được xác minh. Nếu có mâu thuẫn source hoặc event stale, đưa vào review. Đặc biệt, không để event mover cũ thêm lại group sau khi leaver event mới hơn đã được ghi nhận.

## 21. Exception và access tạm thời sau ngày rời tổ chức

Có trường hợp cần hỗ trợ bàn giao, điều tra hoặc chuyển giao tài sản sau effective end date. Đây là ngoại lệ nhạy cảm và cần authority riêng.

### Một exception có kiểm soát

- Business reason và ticket/incident reference.
- Principal được phép truy cập và người chịu trách nhiệm.
- Exact resource, action, tenant/environment và data scope.
- Thời điểm bắt đầu/kết thúc, không tự gia hạn.
- Step-up authentication, monitored session hoặc supervised access nếu cần.
- Independent approval theo risk tier.
- Audit mọi lần truy cập/thay đổi.
- Revocation tự động và evidence khi hết hạn.

### Ưu tiên chuyển giao qua owner mới

Nếu cần lấy source code, runbook hoặc thông tin vận hành, thường có thể chuyển quyền cho manager/team owner và để họ truy cập theo quy trình. Không giữ tài khoản leaver active chỉ để bàn giao. Nếu cần forensic access vào account/device, dùng quy trình điều tra có kiểm soát riêng.

### Không dùng exception để khôi phục quyền toàn diện

Một grant chỉ cho phép đọc repository cụ thể trong một khoảng thời gian không được biến thành membership toàn organization. Exception phải attenuate quyền, có scope và expiry, và không thể cấp tiếp quyền nếu policy không cho phép.

## 22. Break-glass khi IdP hoặc lifecycle connector gặp sự cố

Nếu IdP không hoạt động hoặc connector revoke bị lỗi, tổ chức có thể cần thao tác thủ công để chặn access. Break-glass phải có đường riêng, không phụ thuộc hoàn toàn vào hệ thống đang lỗi.

### Quy trình emergency disable

1. Xác định incident và authority của người trực.
2. Xác minh principal bằng stable ID và nguồn workforce đáng tin.
3. Dùng emergency admin path có MFA/dual control theo policy.
4. Disable principal hoặc remove critical role ở provider đích.
5. Revoke session/token/credential mà provider hỗ trợ.
6. Ghi evidence, operator, target, command/result và timestamp.
7. Reconcile sau khi hệ thống phục hồi.
8. Thu hồi emergency access và thực hiện post-incident review.

### Giới hạn

Break-glass không được dùng để xóa audit, chuyển owner tùy ý hoặc xóa tài nguyên của leaver. Nếu không thể xác minh trạng thái nguồn, chặn access mới có rủi ro cao và escalate để xác minh; không tự tạo trạng thái nhân sự.

### Manual change phải được hấp thụ vào desired state

Nếu admin trực tiếp remove một role trên cloud console, lifecycle orchestrator cần ghi nhận và cập nhật evidence. Nếu không, lần reconciliation sau có thể thêm role trở lại theo stale desired state. Mọi thao tác manual phải liên kết với lifecycle case/incident.

## 23. Audit trail và bằng chứng hoàn tất offboarding

Một lifecycle case cần chứng minh cả **ai ra quyết định**, **hệ thống nào nhận lệnh** và **quyền thực tế đã bị thu hồi**.

~~~text
workforceEventRef + sourceRevision
  -> subjectPrincipalRef + effectiveAt
  -> lifecycleCaseId + policyVersion
  -> IdP disable + session/token revocation evidence
  -> directory/group membership changes
  -> downstream provider target + revoke request IDs
  -> effective access verification result
  -> ownership transfer + acceptance evidence
  -> pending operation disposition
  -> exceptions + expiry + responsible owner
  -> final completion decision + residual access report
~~~

### Evidence theo từng target

| Trường | Ý nghĩa |
|---|---|
| Subject principal | Người có quyền bị thu hồi |
| Source event/revision | Sự kiện workforce làm căn cứ |
| Lifecycle case | Correlation ID xuyên suốt |
| Target system | Git, cloud, Kubernetes, secrets, CI/CD |
| Binding/token reference | Quyền hoặc credential cụ thể |
| Action/result | Disable, revoke, remove, expire, transfer |
| Verification | Quan sát effective access đã biến mất |
| Residual risk | Token còn TTL, provider unsupported, propagation pending |
| Owner/exception | Người chịu trách nhiệm xử lý tiếp |
| Timestamp/provider request ID | Bằng chứng điều tra |

### Báo cáo completion có trạng thái rõ

- COMPLETED: mọi control bắt buộc đã được verify.
- COMPLETED_WITH_EXCEPTIONS: còn residual access được chấp thuận, có owner và expiry.
- PENDING: provider propagation/retry chưa xong.
- BLOCKED: thiếu source authority, owner acceptance hoặc approval.
- FAILED: lỗi permanent cần can thiệp.

Không dùng một boolean `offboarded=true` để che các target chưa được xử lý.

### Bảo vệ audit và quyền riêng tư

Không lưu raw tokens, password, private keys hoặc secret values. Giữ dữ liệu HR tối thiểu cần thiết cho lifecycle và audit; giới hạn người được xem lý do chấm dứt hoặc thông tin nhân sự nhạy cảm. Retention và xóa dữ liệu phải theo policy/luật áp dụng.

## 24. Threat model: các đường quyền còn sót sau khi leaver

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **SSO-only offboarding** | IdP disabled nhưng PAT vẫn hoạt động | Token inventory và provider revoke |
| **Stale group** | SCIM update bị mất | Reconciliation |
| **Nested group** | Remove direct membership nhưng group cha vẫn cấp role | Effective membership evaluation |
| **Direct grant** | Cloud role gán trực tiếp không qua group | Inventory direct assignments |
| **JWT residual** | Offline token còn hạn | Short TTL/introspection/revocation |
| **Active cloud session** | Role binding đã remove nhưng session cũ còn | Provider session revoke/TTL monitoring |
| **Personal automation** | CI dùng PAT của leaver | Workload identity và owner transfer |
| **Orphan ownership** | Service/repo chỉ có một owner đã rời | Transfer/backup owner |
| **Stale approval** | Leaver đã approve job chờ apply | Revalidate approver/policy |
| **Queue replay** | Mover event cũ thêm group sau leaver | Source revision/state machine |
| **Resource deletion** | Cleanup nhầm service vì owner account disabled | Separate identity lifecycle/resource lifecycle |
| **Secret exposure** | Leaver từng đọc secret dùng chung | Access history/risk-based rotation |
| **Manual drift** | Admin thay đổi trực tiếp rồi reconciler đảo ngược | Record manual action into desired state |
| **Unsupported provider** | Không có API revoke token/session | Exception, TTL, compensating controls |
| **Break-glass misuse** | Emergency admin grant không hết hạn | TTL, dual control, audit, revoke |
| **Audit gap** | Không biết connector nào đã xử lý | Per-target evidence and completion gate |

### Những bất biến cần chứng minh

- Leaver không thể đăng nhập hoặc tạo access mới sau effective disable theo policy.
- Không có group/direct/resource grants ngoài exception còn hiệu lực.
- Token/session không revoke được có residual TTL và owner theo dõi.
- Service/workload vẫn hoạt động dưới team owner, không cần human credential của leaver.
- Pending operations có disposition rõ và không dùng stale requester/approval để vượt quyền.
- Event cũ không thể re-enable hoặc restore membership.
- Lifecycle case chỉ hoàn tất khi evidence theo target đạt hoặc exception được phê duyệt.

## 25. Kiểm thử: joiner, mover và leaver

Kiểm thử cần bao phủ source events, mapping, downstream provider và effective access. Dùng sandbox principals/provider fixtures; không thử revoke tài khoản sản xuất để kiểm tra.

### Ma trận lifecycle event

| Case | Tình huống | Kết quả mong đợi |
|---|---|---|
| L01 | Joiner active với team hợp lệ | Tạo principal và baseline access đúng |
| L02 | Joiner chưa tới start date | Chưa cấp quyền sớm trái policy |
| L03 | Joiner source event sai issuer | Reject, không provision |
| L04 | Duplicate joiner event | Idempotent, không tạo account/group trùng |
| L05 | Mover team A sang B | Thêm B, review/remove A theo transfer policy |
| L06 | Mover có overlap grant | Grant có owner và expiry |
| L07 | Mover event revision cũ đến trễ | Không ghi đè state mới |
| L08 | Leaver event có revision mới hơn mover | Disable, không re-enable bởi event cũ |
| L09 | Duplicate leaver event | Không gây lỗi hoặc lặp side effects |
| L10 | HRIS unavailable | Không tự suy ra active; giữ case pending/blocked |
| L11 | Leaver không có email nhưng có stable ID | Resolve đúng principal |
| L12 | Email được tái sử dụng cho người mới | Không chuyển nhầm quyền/audit |

### Ma trận revoke và ownership

| Case | Tình huống | Kết quả mong đợi |
|---|---|---|
| R01 | IdP account disable thành công | Không thể đăng nhập mới |
| R02 | Refresh token family revoke | Không cấp access token mới |
| R03 | PAT còn hoạt động | Connector revoke hoặc tạo exception theo dõi |
| R04 | Git nested group còn membership | Effective access vẫn bị phát hiện |
| R05 | Cloud direct role grant | Remove và verify |
| R06 | Cloud active session không revoke được | Ghi residual TTL/owner |
| R07 | Kubernetes ClusterRoleBinding trực tiếp | Remove subject và verify |
| R08 | Secret value leaver đã đọc | Risk-based rotate, không chỉ ACL remove |
| R09 | Service chỉ có leaver làm owner | Transfer sang team/backup owner |
| R10 | Leaver sở hữu bot/CI pipeline | Chuyển owner và workload identity |
| R11 | Pending production approval | Re-evaluate/reassign theo policy |
| R12 | Approved job chưa apply | Revalidate delegation và ownership |
| R13 | Job đang apply | Checkpoint/partial-state recovery |
| R14 | Resource dùng chung nhiều consumer | Không xóa resource hoặc gián đoạn workload |
| R15 | Provider revoke timeout sau khi đã thành công | Query state, retry idempotent |
| R16 | Provider không hỗ trợ revoke | Exception có owner, expiry và compensating controls |
| R17 | Manual revoke qua console | Reconciler không tự thêm quyền lại |
| R18 | Exception hết hạn | Revoke và verify tự động |
| R19 | Break-glass được dùng | Audit, alert, expiry và post-incident review |
| R20 | Lifecycle case đóng khi còn target pending | Completion gate phải từ chối |

### Kiểm thử không có side effect sai

- Leaver event không xóa repository/database/service.
- Mover event không thêm lại quyền của leaver đã bị disable.
- Remove user khỏi team không xóa workload ServiceAccount.
- Retry không tạo ownership transfer trùng hoặc gửi notification lặp.
- Chỉ owner mới có acceptance hợp lệ mới nhận service ownership.
- Không lưu token/secret vào audit.
- Lifecycle case không hiển thị Completed nếu còn target bắt buộc chưa verify.

## 26. Lộ trình triển khai đồng bộ membership

### Giai đoạn A — Inventory và ownership

- Liệt kê nguồn HRIS/IdP/directory và downstream providers.
- Thu thập group mappings, direct grants, token types và service ownership.
- Xác định owner connector, API coverage và revocation semantics.
- Định nghĩa stable principal IDs và lifecycle event schema.
- Phân loại target theo criticality và revoke SLA.

**Đầu ra:** Identity/access inventory và ma trận coverage.

### Giai đoạn B — Lifecycle orchestration

- Tạo joiner/mover/leaver workflows và state machine.
- Xác thực event source, revision, effective date và deduplication.
- Ghi lifecycle case và per-target task.
- Tích hợp SCIM/webhook cho provider hỗ trợ.
- Thiết kế retry, dead-letter, alert và manual exception.

**Đầu ra:** Event processing có thể audit và retry.

### Giai đoạn C — Revoke, transfer và verification

- Thực hiện IdP disable/session revocation.
- Revoke downstream groups, direct grants, tokens và credentials.
- Chuyển service ownership, approval và on-call.
- Xử lý pending operations và workload identities.
- Reconcile effective access, evidence và residual risk.

**Đầu ra:** Offboarding có completion gate theo target.

### Giai đoạn D — Vận hành và cải tiến

- Diễn tập leaver khẩn cấp và provider outage.
- Rà soát quyền mồ côi, PAT dài hạn, shared admin và personal automation.
- Đo revoke latency, stale access và case completion.
- Review exceptions và connector coverage định kỳ.
- Cập nhật hướng dẫn onboarding, mover và offboarding cho team.

**Đầu ra:** Lifecycle access được quản lý liên tục thay vì xử lý thủ công từng sự cố.

## 27. Developer experience: quyền được cấp và thu hồi phải dễ hiểu

IDP không nên hiển thị lý do nhân sự nhạy cảm cho đồng nghiệp, nhưng cần thông báo rõ khi quyền thay đổi ảnh hưởng đến workflow.

### Thông tin hữu ích cho người dùng/manager

- Team membership và access package hiện tại.
- Quyền nào sẽ thay đổi và thời điểm có hiệu lực.
- Service/resource ownership cần chuyển.
- Pending approvals/operations cần reassignment.
- Access exception còn lại và ngày hết hạn.
- Contact/owner nhận bàn giao.

### Mã trạng thái gợi ý

| Mã | Ý nghĩa |
|---|---|
| LIFECYCLE_EVENT_PENDING | Đang xác minh sự kiện nguồn |
| IDENTITY_DISABLED | Đăng nhập mới đã bị chặn |
| SESSION_REVOCATION_PENDING | Đang thu hồi session/token |
| DOWNSTREAM_REVOKE_PENDING | Một số provider chưa xác nhận thu hồi |
| OWNERSHIP_TRANSFER_REQUIRED | Cần chuyển service/resource owner |
| OPERATION_REVIEW_REQUIRED | Pending operation cần revalidation |
| RESIDUAL_ACCESS_TRACKED | Còn access path có TTL/exception được theo dõi |
| COMPLETED_WITH_EXCEPTIONS | Đã đóng control bắt buộc, còn ngoại lệ có owner/expiry |

### Tránh tạo cảm giác mất quyền không có lý do

Khi mover chuyển team, portal có thể giải thích một role cũ đã hết hiệu lực và cung cấp access request path cho service mới. Với leaver, thông tin nhân sự chỉ gửi tới các bên có trách nhiệm; không phát tán reason hoặc dữ liệu cá nhân trong audit/dashboard chung.

## 28. Đo chất lượng membership sync và offboarding

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| **Disable latency** | Từ effective time tới IdP disable | Đánh giá phản ứng ban đầu |
| **Downstream revoke latency p95** | Tới khi quyền provider được verify absent | Tìm connector chậm |
| **Residual token lifetime** | Thời gian access token/session còn hiệu lực | Giảm TTL hoặc tăng revocation |
| **Offboarding completion time** | Tới khi lifecycle case đạt completion | Đo vận hành end-to-end |
| **Stale membership count** | Group membership không còn trong desired state | Ưu tiên remediation |
| **Direct grant coverage** | Tỷ lệ provider có inventory direct assignments | Đánh giá khả năng phát hiện quyền sót |
| **Orphaned ownership count** | Service/repo/resource không có owner active | Chuyển ownership |
| **Personal automation count** | Pipeline/bot còn phụ thuộc credential cá nhân | Thay workload identity |
| **Event lag/out-of-order rate** | Event chậm hoặc sai thứ tự | Cải thiện source/queue |
| **Reconciliation drift rate** | Desired và observed access khác nhau | Tìm lỗi connector/mapping |
| **Exception age** | Thời gian access exception tồn tại | Thu hồi hoặc tái phê duyệt |
| **False reactivation incidents** | Leaver bị cấp lại quyền bởi event stale | Cải thiện revision guard |
| **Pending operation disposition time** | Thời gian xử lý job của leaver | Giảm orphaned execution |
| **Connector verification coverage** | Tỷ lệ target có evidence thực tế | Công bố residual risk |

Không tối ưu chỉ số completion bằng cách đánh dấu target chưa xác minh là revoked. Hãy phân biệt tốc độ disable, revoke request, effective absence và exception được chấp thuận.

## 29. Tình huống thực hành: kỹ sư chuyển team rồi rời tổ chức

Một kỹ sư tên Lan ban đầu thuộc team billing, là maintainer của `invoice-api`, approver cho một số staging changes và owner của một GitOps pipeline dùng PAT cá nhân. Lan chuyển sang analytics vào ngày 1; ba tuần sau hợp đồng kết thúc. Trong lúc đó, một production deployment đang AwaitingApproval và một database migration đã được worker claim.

### Tình trạng cần xử lý

- HRIS phát mover event rồi leaver event.
- Directory đã thêm Lan vào analytics nhưng Git team billing chưa remove.
- Service catalog vẫn ghi Lan là owner invoice-api.
- GitOps pipeline dùng PAT của Lan.
- Cloud role có direct grant và group grant.
- Kubernetes có ClusterRoleBinding theo group billing.
- Production approval chưa hoàn tất.
- Migration worker đã claim operation nhưng chưa apply.

### Cách xử lý

1. Dùng source revision để xác định leaver event mới hơn và không cho mover event cũ re-enable principal.
2. Disable IdP, revoke sessions/refresh tokens và ngừng token issuance.
3. Remove group/direct grants trong Git, cloud và Kubernetes; query effective access sau propagation.
4. Revoke PAT và chuyển pipeline sang workload identity có owner team.
5. Chuyển service ownership, repo admin, on-call và billing contacts cho team billing/platform owner.
6. Production approval đang chờ được reassigned cho approver active theo policy; không giả Lan đã duyệt.
7. Migration đã claim nhưng chưa apply: revalidate requester/grant/owner; team owner có thể tiếp nhận bằng event transfer có audit nếu policy cho phép, nếu không thì cancel/replan.
8. Reconcile mọi target, theo dõi token/provider sessions chưa revoke được và tạo exception có owner/expiry.
9. Chỉ đóng lifecycle case khi các control bắt buộc đã verify.

### Kết quả mong đợi

Lan không còn đăng nhập hoặc tạo operation mới. invoice-api và GitOps pipeline vẫn hoạt động dưới team/workload identity. Production deployment có approver hợp lệ. Migration không tiếp tục dựa trên requester/grant cũ mà chưa được revalidate. Audit giữ lịch sử Lan từng yêu cầu/duyệt công việc mà không ghi sai actor hoặc xóa dấu vết.

## 30. Checklist nghiệm thu: membership đồng bộ và quyền được thu hồi

- [ ] HRIS, IdP, directory, service catalog và authorization service có authority được xác định cho từng loại dữ liệu.
- [ ] Principal dùng stable ID gắn issuer/tenant; email không phải khóa duy nhất.
- [ ] Joiner, mover và leaver có workflow, effective time và policy riêng.
- [ ] Lifecycle event có source authentication, schema/version, event ID và revision/sequence.
- [ ] Duplicate/out-of-order events không thể re-enable principal đã terminated.
- [ ] SCIM/provider semantics về deactivate, delete, group removal và token revocation đã được kiểm chứng.
- [ ] Event-driven sync kết hợp periodic reconciliation.
- [ ] Desired state và observed provider state được lưu riêng.
- [ ] Leaver disable chặn login/token issuance trước cleanup dài hạn.
- [ ] Sessions, refresh tokens, PAT, SSH keys, API keys và app grants có inventory/owner/expiry.
- [ ] Token không revoke được có residual TTL, risk owner và compensating controls.
- [ ] Direct grants, nested groups, resource policies và active cloud sessions được kiểm tra.
- [ ] Git, cloud, Kubernetes, secret store, CI/CD và SaaS connectors có revoke/verify contract.
- [ ] Service/repository/resource ownership được chuyển trước khi xóa quyền owner cá nhân.
- [ ] Orphaned resources không bị xóa chỉ vì owner account đã disable.
- [ ] Workload identities được phân biệt với human identities và giữ/chuyển theo owner team.
- [ ] Personal automation/PAT được thay bằng workload identity có owner và lifecycle.
- [ ] Pending approvals/operations được revalidate, cancel hoặc transfer theo risk policy.
- [ ] Không sửa requestedBy hoặc audit history để thay người khởi tạo cũ.
- [ ] Revoke/retry idempotent, có backoff, dead-letter và provider verification.
- [ ] Manual break-glass changes được ghi vào lifecycle case và desired state.
- [ ] Exception có reason, grantor, scope, owner, TTL, approval và auto-revoke.
- [ ] Audit có source event, subject, lifecycle case, target, revoke result, verification và residual risk.
- [ ] Không ghi raw token, password, private key hoặc secret vào audit.
- [ ] Completion gate phân biệt Completed, CompletedWithExceptions, Pending, Blocked và Failed.
- [ ] Tests bao gồm joiner/mover/leaver, duplicate/out-of-order, direct grants, token residual và ownership transfer.
- [ ] Tests chứng minh không xóa resource/workload hợp lệ và không có access mới sau disable.
- [ ] Metrics theo dõi disable/revoke latency, stale access, orphan ownership, exceptions và connector coverage.
- [ ] Manager/service owner có quy trình bàn giao và access request rõ ràng.

### Kết luận

**Đồng bộ thay đổi thành viên và thu hồi quyền khi rời tổ chức** là quy trình lifecycle xuyên suốt HRIS, IdP, directory, IDP và các provider downstream. Disable SSO chỉ chặn một phần đường truy cập; quyền còn có thể tồn tại trong group lồng nhau, direct grants, token, session, SSH key, CI pipeline và ownership metadata.

Một IDP đáng tin cậy cần **nguồn sự thật rõ, joiner/mover/leaver workflow, event có version, SCIM/connector idempotent, reconciliation theo effective access, session/token revocation, ownership transfer, pending-operation review, exception có expiry và audit theo từng target**. Nhờ vậy tổ chức có thể thu hồi quyền cá nhân đúng lúc, giữ service/workload tiếp tục hoạt động dưới owner phù hợp và chứng minh được access nào đã bị thu hồi, access nào còn residual risk và ai chịu trách nhiệm xử lý.




