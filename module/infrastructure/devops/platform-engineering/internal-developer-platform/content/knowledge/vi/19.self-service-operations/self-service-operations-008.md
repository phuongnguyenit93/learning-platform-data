# Chuyển chủ sở hữu và bàn giao quyền vận hành dịch vụ

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là một **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog, template, self-service API, policy, automation và công cụ vận hành tạo nên trải nghiệm xuyên suốt từ lúc tạo service đến khi service được bảo trì hoặc ngừng hoạt động.

Một dịch vụ không chỉ có source code và workload. Nó còn có người chịu trách nhiệm về mục tiêu nghiệp vụ, nhóm sở hữu kỹ thuật, on-call, quyền truy cập production, pipeline triển khai, secrets, dữ liệu, dependency, SLO, chi phí và runbook. Khi team giải thể, tái cấu trúc, chuyển sản phẩm, thuê ngoài hoặc một dịch vụ chuyển sang nhóm vận hành mới, việc đổi tên owner trong catalog **không tự động bàn giao toàn bộ trách nhiệm và quyền thực tế**.

Chủ đề **“Chuyển chủ sở hữu và bàn giao quyền vận hành dịch vụ”** thuộc chương **Vận hành tự phục vụ**. Bài học tập trung vào cách chuyển giao có kiểm soát để bên nhận có đủ năng lực vận hành, bên giao rời khỏi quyền cũ đúng thời điểm, service không mất coverage và mọi thay đổi có bằng chứng.

Sau bài học, bạn có thể:

1. Phân biệt business owner, technical owner, operational owner, data owner và platform owner.
2. Phân biệt metadata ownership trong service catalog với quyền thực ở IAM, cloud, cluster, repository và incident tooling.
3. Xây dựng transfer package mô tả service, dependency, SLO, runbook, data, security, cost và quyền cần bàn giao.
4. Thiết kế quy trình chuẩn bị, xác nhận bên nhận, shadowing, cutover, thu hồi quyền cũ và theo dõi sau bàn giao.
5. Áp dụng least privilege, group-based access, separation of duties và time-boxed overlap.
6. Chuyển giao on-call, incident ownership, alert routing, deployment pipeline, secrets, certificates và operational knowledge.
7. Xử lý dịch vụ dùng chung, dependency ngoài team, tài nguyên chưa đăng ký và quyền không rõ chủ sở hữu.
8. Xây workflow/API, state machine, audit evidence và cơ chế rollback/compensation.
9. Kiểm thử quyền thừa, orphan service, failed acceptance, access gaps và incident xảy ra giữa thời điểm chuyển giao.
10. Đo thời gian bàn giao, mức độ sẵn sàng của bên nhận, quyền cũ còn tồn tại và chất lượng vận hành sau cutover.

**Tình huống xuyên suốt:** service inventory-api chuyển từ team-inventory sang team-commerce sau khi tổ chức tái cấu trúc. Team mới cần nhận service catalog ownership, repository, pipeline, production access, alert/on-call, runbooks, database dependencies và trách nhiệm SLO. Trong thời gian chuyển tiếp, team cũ vẫn hỗ trợ nhưng quyền cũ phải có ngày kết thúc và được thu hồi có kiểm chứng.

Tên service, role, API, policy và thời gian trong bài là **ví dụ thiết kế**, cần điều chỉnh theo hệ thống IAM và quy trình thực tế.

## 1. Ownership của service gồm nhiều trách nhiệm

### 1.1. Không có một trường owner bao phủ mọi nghĩa vụ

Một service có nhiều loại ownership:

| Vai trò | Trách nhiệm | Ví dụ quyết định |
|---|---|---|
| **Business owner** | Giá trị nghiệp vụ, mức ưu tiên và ngân sách | Chấp nhận thay đổi SLO/capability |
| **Service/product owner** | Roadmap, consumers và lifecycle | Giữ, tách hoặc decommission service |
| **Technical owner** | Kiến trúc, code, quality và technical debt | Chọn migration hoặc release strategy |
| **Operational owner** | Availability, incident, capacity và runbook | Chịu trách nhiệm on-call/recovery |
| **Data owner** | Classification, retention, access và data lifecycle | Duyệt data export/restore/deletion |
| **Security/IAM owner** | Policy, privileged access và security posture | Duyệt role/capability nhạy cảm |
| **Platform owner** | Runtime, shared infrastructure và platform controls | Hỗ trợ cluster, broker, GitOps |
| **Cost owner** | Budget, quotas, chargeback và usage | Chấp nhận chi phí tài nguyên |

Một người hoặc một team có thể kiêm nhiều vai trò, nhưng phải ghi rõ ai **accountable** cho từng quyết định. Không suy rằng người có quyền merge code cũng là data owner hoặc người trực incident.

### 1.2. Owner metadata khác quyền vận hành thực tế

Service catalog có thể hiển thị:

~~~yaml
service:
  id: inventory-api
  ownerTeam: team-commerce
  technicalContact: commerce-platform-oncall
  lifecycle: production
~~~

Việc đổi ownerTeam không tự động:
- Thêm team-commerce vào repository permissions.
- Chuyển GitOps application, cloud project hoặc Kubernetes RBAC.
- Cập nhật alert routing và on-call schedule.
- Chuyển ownership của database, queue, secrets hoặc certificates.
- Thu hồi quyền của team-inventory.
- Chuyển budget, cost center hoặc approval policies.
- Cập nhật hợp đồng hỗ trợ với dependency teams.

Do đó, catalog là **chỉ mục ownership và điểm khởi đầu của workflow**. Quyền thực phải được chuyển tại hệ thống có thẩm quyền tương ứng và được xác minh.

### 1.3. Ownership phải có phạm vi

Không nên chỉ ghi owner theo service name. Cần biết phạm vi:

- Service và subcomponents nào thuộc team?
- Environment nào: development, staging, production?
- Region, tenant, account, cluster, namespace nào?
- Resource dùng chung thuộc team nào?
- Team có quyền deploy, đọc log, scale, rollback, rotate secret hay chỉ xem?
- Ai duyệt data access, security exception và destructive action?
- Trách nhiệm kết thúc ở đâu khi service gọi shared platform hoặc vendor?

Ownership rõ giúp tránh chuyển nhầm quyền trên tài nguyên dùng chung.

## 2. Phân biệt ownership, accountability và authorization

### 2.1. Ba câu hỏi khác nhau

- **Ownership:** nhóm nào chịu trách nhiệm duy trì service hoặc resource?
- **Accountability:** ai chịu trách nhiệm cuối cùng cho một kết quả/decision?
- **Authorization:** principal nào được phép thực hiện hành động nào trên target nào?

Một team được ghi là owner chưa chắc tất cả thành viên có production access. Ngược lại, một engineer có thể được cấp quyền break-glass trong incident mà không trở thành owner của service.

### 2.2. Bảng phân biệt

| Trường hợp | Ownership | Authorization | Cách xử lý |
|---|---|---|---|
| Team mới là owner, IAM chưa đổi | Đã chuyển metadata hoặc chưa đầy đủ | Team mới chưa có quyền cần thiết | Không đóng bàn giao; hoàn tất quyền và kiểm tra |
| Team cũ vẫn có admin sau cutover | Ownership đã chuyển | Quyền cũ còn hiệu lực | Thu hồi/review quyền cũ |
| Platform team vận hành cluster | Platform sở hữu runtime layer | Quyền cluster theo nhiệm vụ | Giữ platform boundary, không chuyển cluster admin cho service team |
| Vendor hỗ trợ theo hợp đồng | Service owner nội bộ vẫn accountable | Vendor có quyền hạn chế, có thời hạn | Delegated access và giám sát |
| Shared database có nhiều consumers | Data/platform owner có thể khác service owner | Quyền theo schema/role | Bàn giao consumer responsibility, không chuyển DB superuser |
| On-call hỗ trợ tạm thời | Ownership không đổi | Quyền tạm theo incident | JIT grant có TTL, không đổi owner |

### 2.3. Không dùng transfer để nâng quyền mặc định

Khi nhận service, team mới cần đủ capability để thực hiện nhiệm vụ. Điều đó không có nghĩa phải nhận mọi quyền của team cũ. Hãy xây **permission mapping** theo action:
- Read catalog/metadata.
- Read logs/metrics/traces.
- Deploy/rollback qua pipeline.
- Scale/restart theo action contract.
- Manage configuration trong scope.
- Access data theo classification.
- Rotate secrets/certificates theo quy trình.
- Approve high-risk operations.
- Manage IAM hoặc policy chỉ khi có mandate riêng.

## 3. Khi nào cần chuyển ownership?

### 3.1. Những trigger phổ biến

- Tái cấu trúc tổ chức hoặc đổi team.
- Sáp nhập/tách nhóm sản phẩm.
- Chuyển service từ product team sang operations/platform team.
- Vendor/contractor kết thúc nhiệm vụ.
- Chuyển service giữa business units hoặc regions.
- Tách monolith thành nhiều services.
- Một team giải thể hoặc không còn on-call capacity.
- Chuyển service sang managed platform hoặc managed service provider.
- Thay đổi data ownership, regulatory boundary hoặc cost center.
- Decommission service và chuyển dữ liệu/tài nguyên sang owner mới.

Không phải mọi thay đổi contact đều là ownership transfer. Thay một người trực tuần này có thể chỉ là schedule update; chuyển accountability và quyền vận hành là một workflow rộng hơn.

### 3.2. Trigger phải tạo hồ sơ bàn giao

Một request transfer nên ghi:

- Service ID và resource scope.
- Current owner và proposed owner.
- Lý do, effective date và deadline.
- Initiator, approver và người điều phối.
- Các môi trường/regions/dependencies bị ảnh hưởng.
- Có overlap period hay không và thời hạn.
- Dịch vụ có đang có incident/change/deployment nào không.
- Data/security constraints.
- Điều kiện acceptance và rollback/hold criteria.

Nếu current owner đã giải thể hoặc không thể phản hồi, cần một quy trình **orphan ownership escalation** với platform/business owner có thẩm quyền. Không tự động gán service cho team đầu tiên có quyền truy cập.

### 3.3. Chuyển một service, nhiều resource hay một portfolio?

Transfer có thể là:
- **Single service:** một service và các tài nguyên riêng.
- **Service family:** API, worker, database schema, queue và batch jobs cùng một domain.
- **Shared component:** resource có nhiều consumers và nhiều accountable owners.
- **Portfolio/team transfer:** nhiều services với dependencies và cutover waves.

Phạm vi phải được resolve từ catalog và inventory; không suy rằng mọi resource có prefix giống nhau thuộc cùng owner.

## 4. Service transfer package: những gì phải bàn giao

### 4.1. Package tối thiểu

| Nhóm | Nội dung cần bàn giao |
|---|---|
| Identity | Service ID, owner, contacts, escalation và team groups |
| Architecture | Context diagram, components, data flow, dependencies |
| Source | Repositories, branch protections, codeowners, release tags |
| Delivery | CI/CD pipelines, deploy permissions, artifacts, rollback |
| Runtime | Accounts, clusters, namespaces, resource IDs, scaling |
| Operations | SLO/SLI, dashboards, alerts, runbooks, on-call |
| Data | Databases, schemas, queues, ownership, classification, retention |
| Security | Threat model, IAM roles, secrets, certificates, policies |
| Reliability | Capacity, backup/restore, DR, failure modes, error budget |
| Dependencies | Upstream/downstream services, contracts, owners |
| Cost | Budgets, quotas, cost center, commitments |
| Lifecycle | Support window, maintenance, deprecation and roadmap |
| Evidence | Recent incidents, changes, known risks, open actions |

### 4.2. Bàn giao knowledge cần đủ để xử lý tình huống

Không chỉ gửi một thư mục tài liệu. Bên nhận cần thực hành:
- Tìm dashboard và xác định health.
- Xử lý alert thường gặp.
- Triển khai một release an toàn ở staging.
- Rollback một release trong sandbox.
- Tìm log/trace của một request.
- Xác định dependency đang lỗi.
- Thực hiện backup/restore drill nếu thuộc trách nhiệm.
- Mở incident và gọi đúng escalation.
- Kiểm tra quyền và thu hồi một JIT session.
- Xác định khi nào cần platform/security/data owner hỗ trợ.

**Acceptance phải dựa trên khả năng thực hiện**, không chỉ xác nhận đã nhận link.

### 4.3. Không chuyển secrets bằng tài liệu hoặc chat

Bàn giao secret cần:
- Xác định secret manager authoritative.
- Chuyển quyền truy cập qua group/role hoặc tạo credential mới.
- Rotate credential nếu có người rời tổ chức hoặc scope thay đổi.
- Xác minh consumers dùng secret mới.
- Thu hồi credential cũ và kiểm tra không còn session/replica dùng nó.
- Lưu reference/version/rotation evidence, không ghi plaintext vào transfer package.

## 5. Transfer readiness và điều kiện không thể đóng

### 5.1. Readiness của service

Trước khi cutover, đánh giá:
- Service đang healthy hoặc có incident/known degradation được ghi rõ.
- Có owner hiện tại và owner tiếp nhận đã xác nhận.
- Resource inventory và dependency graph đủ coverage cho scope.
- Runbook, dashboards, alert routes và on-call hoạt động.
- Pipeline và quyền deploy/rollback của team mới đã test.
- Backup/restore, data access và security controls đã kiểm tra.
- Secrets/certificates có owner và rotation path.
- Open incidents, changes, approvals và maintenance windows được chuyển tiếp.
- Có support boundary và escalation path sau cutover.

### 5.2. Hard blockers và accepted risks

| Điều kiện | Xử lý |
|---|---|
| Không có owner mới có thẩm quyền | BLOCK transfer |
| Team mới không thể truy cập pipeline cần thiết | BLOCK production cutover |
| Không có on-call coverage cho critical service | BLOCK hoặc giữ transition owner được duyệt |
| Database/data owner chưa chấp thuận | BLOCK data responsibility transfer |
| Secrets không xác định nguồn hoặc có credential bị lộ | SECURITY remediation trước/đồng thời theo incident |
| Dependency owner chưa đồng ý | Ghi rõ boundary, không chuyển trách nhiệm ngoài scope |
| Runbook thiếu một số bước ít rủi ro | Có thể acceptance có điều kiện và deadline |
| Known incident đang mở | Transfer có thể tiếp tục nếu incident commander xác nhận ownership handoff |
| Cost center chưa cập nhật | Có thể tách thành finance task nếu policy cho phép |

Không dùng một checklist checkbox để che giấu hard blocker. Nếu chấp nhận risk còn lại, phải có **người chấp nhận, phạm vi, thời hạn và kế hoạch xử lý**.

### 5.3. Acceptance của bên nhận

Bên nhận nên xác nhận:
- Hiểu service boundary và trách nhiệm.
- Có đủ quyền theo role/capability đã duyệt.
- Có thể triển khai/rollback và đọc telemetry.
- Có on-call schedule và escalation.
- Hiểu data/security obligations.
- Biết các known risks, technical debt và open incidents.
- Đồng ý effective date và support overlap.
- Có người accountable sau cutover.

Một email “đã nhận bàn giao” không chứng minh readiness nếu quyền hoặc runbook chưa hoạt động.

## 6. Thiết kế quyền mới theo least privilege

### 6.1. Permission mapping từ trách nhiệm sang capability

Không copy toàn bộ group memberships của team cũ. Xác định capability cần cho từng vai trò mới:

| Capability | Nhóm thường cần | Ghi chú |
|---|---|---|
| service.catalog.manage | Service owner/maintainer | Metadata, lifecycle và contacts |
| source.read | Developer/on-call | Đọc code/config theo scope |
| source.write | Maintainer/reviewer | Theo branch protection |
| pipeline.deploy.staging | Release engineer/service team | Deploy môi trường non-prod |
| pipeline.deploy.production | Authorized release/on-call | Theo approval và change policy |
| runtime.inspect | On-call/service team | Read-only runtime signals |
| logs.read | On-call/service team | Data masking và scope |
| service.restart | On-call được duyệt | Action contract và production gates |
| service.capacity.scale | Service operator | Quota, SLO và capacity constraints |
| data.read | Data-approved roles | Schema/tenant/field-level access |
| secrets.rotate | Security/service owner | Không đồng nghĩa đọc plaintext mọi secret |
| iam.manage | IAM/platform delegated admins | Tách khỏi service maintenance |

### 6.2. Group-based access ổn định hơn quyền gắn người

Ưu tiên group/role có owner và quy trình membership. Ví dụ:
- team-commerce-service-maintainers
- team-commerce-production-oncall
- team-commerce-data-readers
- platform-gitops-operators

Những tên này là ví dụ. Mỗi group cần:
- Owner có thẩm quyền.
- Purpose và scope.
- Membership review/expiry.
- Mapping sang IAM/RBAC/pipeline.
- Quy trình join/leave và emergency revoke.
- Audit các thay đổi membership.

Không tạo group mới mà không có owner, hoặc để quyền production phụ thuộc vào một cá nhân đã rời team.

### 6.3. Access mới phải được test trước khi thu hồi access cũ

Bên nhận phải thử:
- Đọc catalog/repository/pipeline.
- Chạy deploy/rollback trong môi trường test.
- Xem production telemetry theo policy.
- Mở incident/test escalation.
- Dùng self-service operation cần thiết.
- Xin JIT access và xác minh hết hạn/thu hồi.

**Không thu hồi quyền cũ trước khi team mới có đường vận hành được kiểm chứng**, trừ trường hợp security incident buộc phải revoke ngay. Khi đó cần transition owner/emergency responder có thẩm quyền để duy trì service.

### 6.4. Overlap có giới hạn và không đồng nghĩa chia sẻ admin

Một giai đoạn overlap giúp team mới shadow team cũ. Nhưng:
- Chỉ cấp quyền cần thiết cho mục đích transition.
- Có expiry cụ thể.
- Không tự động chuyển quyền owner-level hoặc IAM admin.
- Có thể dùng read-only/shadow access trước, write/deploy sau.
- Quyền cũ giảm dần và revoke sau acceptance.
- Tất cả quyền overlap có owner, justification và audit.

### 6.5. Human identity và workload identity

Service-to-service credentials, CI runners, deployment identities và cloud workload roles không nên được chuyển bằng cách đổi người sở hữu tài khoản. Cần xác định:
- Workload principal nào thực thi deploy/runtime.
- Ai được phép impersonate hoặc approve.
- Secret/certificate rotation và trust relationships.
- Owner của CI/CD connection và repository app installation.
- Cách revoke token cũ mà không làm gián đoạn workload.
- Evidence của principal mới thực sự được provider chấp nhận.

Một service account có thể tiếp tục chạy sau transfer; điều đó không có nghĩa team cũ vẫn được phép sử dụng nó.

## 7. Quy trình bàn giao theo giai đoạn

### 7.1. Luồng transfer chuẩn

~~~mermaid
flowchart TD
    Request["Transfer requested"] --> Resolve["Resolve service and resource scope"]
    Resolve --> Assess["Readiness, dependencies, risks"]
    Assess --> Accept{"Receiving owner accepts?"}
    Accept -- "No" --> Hold["Hold / remediate / escalate"]
    Accept -- "Yes" --> Grant["Grant scoped access to new owner"]
    Grant --> Test["Test access, deploy, on-call and recovery"]
    Test --> Shadow["Shadow and reverse-shadow"]
    Shadow --> Cutover["Cutover accountability and routing"]
    Cutover --> Revoke["Revoke old owner access by scope"]
    Revoke --> Verify["Verify permissions and operational health"]
    Verify --> Stabilize["Post-transfer observation"]
    Stabilize --> Close["Close transfer with evidence"]
~~~

Không nhất thiết mọi transfer cần cùng thời gian overlap. Một service nội bộ ít criticality có thể bàn giao nhanh; một service thanh toán hoặc data platform có thể cần nhiều vòng shadowing, restore drill và approvals.

### 7.2. Giai đoạn 1 — Initiate và resolve scope

- Xác nhận current owner, proposed owner và người có quyền khởi tạo.
- Resolve service IDs, resource UIDs, environments, regions và tenants.
- Xác định subservices, shared components và dependency edges.
- Tìm các hệ thống có ownership riêng: Git, cloud accounts, clusters, database, secrets, monitoring, paging, CI/CD.
- Gắn incident/change/project reference và effective date.
- Đánh dấu transfer type: team reorg, vendor exit, split, merge hoặc lifecycle move.

Nếu scope không rõ, tạo inventory gap và giao owner xử lý. Không dùng wildcard quyền truy cập để bù cho việc chưa biết resource nào cần chuyển.

### 7.3. Giai đoạn 2 — Prepare và readiness review

Current owner chuẩn bị transfer package; receiving owner review:
- Architecture, SLO, dependencies và operational risks.
- Open incidents, changes, known issues và technical debt.
- Pipeline, rollback, access, runbooks và escalation.
- Data classification, retention, backup/restore.
- Secrets/certificates và rotation.
- Cost/budget/quota.
- External/vendor contracts và support boundaries.

Các blocker phải có decision: remediate, accept có điều kiện, split scope hoặc postpone cutover. Không được im lặng chuyển responsibility trong khi thiếu on-call.

### 7.4. Giai đoạn 3 — Provision access cho bên nhận

- Tạo group/role mới theo permission mapping.
- Áp quyền qua các provider/IAM có thẩm quyền.
- Xác minh repository, pipeline, runtime, telemetry và data access.
- Test JIT production access và approval flow.
- Kiểm tra workload identities/CI credentials nếu chúng thay đổi owner.
- Ghi grant IDs, provider references và thời hạn overlap.

Cấp quyền mới trước cutover để bên nhận có thể shadow. Không chuyển quyền admin rộng hơn cần thiết chỉ để tránh lỗi permission trong ngày bàn giao.

### 7.5. Giai đoạn 4 — Shadow và reverse-shadow

**Shadowing:** team mới quan sát team cũ xử lý alert, release, incident, capacity và recovery. **Reverse-shadowing:** team mới chủ trì thao tác, team cũ quan sát và hỗ trợ.

Bằng chứng năng lực có thể gồm:
- Một deploy/rollback thử nghiệm.
- Một lần xử lý alert giả lập hoặc tabletop incident.
- Truy vấn logs/traces và tìm dependency.
- Kiểm tra backup/restore path.
- Diễn tập JIT access, expiry và revoke.
- Chạy runbook vận hành thường kỳ.
- Thực hiện escalation qua đúng kênh.

Không dùng thao tác destructive trên production chỉ để chứng minh năng lực. Dùng sandbox, staging, dry-run hoặc game day được phê duyệt.

### 7.6. Giai đoạn 5 — Cutover accountability

Tại thời điểm cutover:
- Receiving owner xác nhận sẵn sàng.
- Service catalog chuyển owner và effective timestamp.
- Alert routing, on-call schedule và incident escalation chuyển sang team mới.
- Pipeline approval/release ownership đổi theo policy.
- Ownership của resources và budgets được cập nhật.
- Open incidents/changes có người nhận cụ thể.
- Support overlap bắt đầu hoặc kết thúc theo kế hoạch.
- Bên nhận xác nhận trách nhiệm vận hành chính.

Cutover là một **mốc có timestamp và evidence**, không phải lúc ai đó sửa một ô owner.

### 7.7. Giai đoạn 6 — Revoke và stabilize

Sau khi bên nhận đã test thành công và cutover có hiệu lực:
- Gỡ membership cũ khỏi service-specific groups.
- Thu hồi role bindings, tokens, PATs, deploy keys và cloud grants không còn cần.
- Chuyển hoặc rotate secrets/certificates nếu có thay đổi trust boundary.
- Kết thúc JIT grants/sessions cũ và kiểm tra provider state.
- Gỡ vendor access theo hợp đồng.
- Xác minh không còn quyền qua inherited group hoặc nested membership.
- Theo dõi alerts, deployments và incident ownership trong observation window.
- Đóng transfer sau khi evidence và open actions được chấp nhận.

Không revoke platform-wide permissions của team cũ nếu họ vẫn cần cho services khác. Thu hồi theo **resource/capability scope**.

## 8. Bàn giao on-call, incident và operational knowledge

### 8.1. Chuyển alert routing và schedule có xác nhận

Một transfer có thể thất bại dù IAM đã đổi nếu pager vẫn gọi team cũ hoặc không gọi ai. Kiểm tra:
- On-call schedule và escalation policy.
- Service ownership trong incident management.
- Alert labels, routing rules và notification destinations.
- Runbook links và dashboard permissions.
- Paging integration/service account.
- Maintenance windows và suppression rules.
- Incident commander/delegate mapping.

Tại cutover, cần kiểm tra một alert test được ủy quyền để xác nhận team mới nhận đúng notification. Không tạo page thật không cần thiết hoặc đánh thức on-call chỉ để test.

### 8.2. Open incidents và changes phải có handoff rõ

Mỗi incident/change đang mở cần:
- Incident/change ID và severity/status.
- Current incident commander và action owner.
- Customer/business impact.
- Known timeline, hypotheses, mitigations và residual risks.
- Next action, deadline và người nhận.
- Communication channel và stakeholder.
- Điều kiện escalation/rollback.
- Evidence/runbook links.

Không chuyển một incident đang diễn ra bằng cách đổi service owner rồi mặc định team mới biết toàn bộ ngữ cảnh. Có thể giữ incident commander cũ tới khi mốc handoff cụ thể hoàn tất.

### 8.3. Runbook và knowledge phải có người duy trì

Tài liệu bàn giao cần version, owner, review date và link tới source. Đánh dấu rõ:
- Runbook nào đã diễn tập.
- Bước nào phụ thuộc quyền đặc biệt.
- Lệnh nào chỉ chạy trong incident.
- Các bước chưa được xác minh.
- Known failure modes và recovery limitations.
- Contact/escalation ngoài team.
- Các tài liệu obsolete cần loại bỏ.

Không sao chép secret, private data hoặc credential vào wiki/transfer package để giúp team mới “tiện dùng”.

### 8.4. On-call readiness không chỉ là có người trong lịch

Đánh giá:
- Có đủ số người đã được đào tạo.
- Có coverage ngoài giờ và timezone phù hợp.
- Người trực có quyền cần thiết qua JIT.
- Có escalation khi primary/secondary không phản hồi.
- Có người hỗ trợ platform/data/security.
- Có runbook cho các alert critical.
- Có capacity cho incident trùng nhau hoặc nghỉ phép.

Nếu team mới chưa thể nhận on-call, dùng transition coverage có thời hạn và accountable owner rõ. Không âm thầm chuyển alert trước khi team mới có năng lực đáp ứng.

## 9. Bàn giao repository, CI/CD và release authority

### 9.1. Repository access và ownership

Cần chuyển:
- Repository owner/admin group và CODEOWNERS.
- Branch protection, required reviewers và merge policies.
- CI secrets, deploy keys, webhooks và app installations.
- Artifact registry permissions và retention.
- Release tags, signing identities và provenance.
- Dependency update automation, security scanning.
- Repository rulesets và audit settings.

Chuyển repo ownership không nên làm mất audit history, commit provenance hoặc signed release artifacts. Không xóa team cũ khỏi mọi repository nếu họ còn maintainers cho các project khác.

### 9.2. Pipeline và deployment permissions

Kiểm tra:
- Pipeline definitions và runners/agents.
- Environment approvals và protected variables.
- Deployment service principals/workload identities.
- GitOps application ownership.
- Artifact promotion, signing và image registry.
- Rollback process và deployment locks.
- Change management links và release calendar.
- CI/CD audit logs.

Team mới phải chạy được một release kiểm thử và xác minh deploy identity thực sự hoạt động. Nếu deploy principal là shared identity, ghi rõ ai có quyền trigger và cách audit actor-to-principal mapping.

### 9.3. Release authority và separation of duties

Không mặc định team mới có thể tự approve mọi production release. Xác định:
- Ai có quyền tạo change.
- Ai review/approve.
- Ai trigger deployment.
- Ai có quyền emergency rollback.
- Khi nào cần security/data owner approval.
- Ai quản trị branch protection hoặc deployment policy.

Đối với service critical, có thể giữ platform/release engineering là policy owner trong khi service team nhận technical ownership. Ranh giới này cần ghi rõ trong catalog và runbook.

## 10. Data, dependency và shared-resource handoff

### 10.1. Service owner không mặc nhiên là data owner

Bàn giao service có thể kéo theo data responsibility, nhưng không phải lúc nào cũng chuyển data ownership. Cần phân biệt:
- Application service owner.
- Database/platform operator.
- Business data owner.
- Data steward/governance contact.
- Security/privacy owner.

Team mới có thể chịu trách nhiệm vận hành consumer mà không được tự quyết retention, export hoặc deletion. Các quyền đó phải theo data policy và approval.

### 10.2. Database và queue

Transfer package cần:
- Resource IDs, schemas, tables, queues và regions.
- Owners, consumers và access patterns.
- Data classification, encryption và key management.
- Backup/PITR, restore drills, RPO/RTO.
- Retention, archival và deletion policies.
- Replication, failover và maintenance windows.
- Connection credentials, rotation và pool behavior.
- Queue partitions, DLQ, retry and replay policies.
- Shared consumers và downstream contracts.

Không chuyển DB superuser chỉ vì team mới phải debug một schema. Cấp quyền theo role/schema và nhiệm vụ cụ thể.

### 10.3. Dependency graph và shared ownership

Một service có thể phụ thuộc:
- Shared database, cache, queue hoặc object storage.
- Identity provider, secrets manager, certificate authority.
- Service mesh, API gateway, DNS và network policies.
- Vendor API hoặc external SaaS.
- Shared libraries, build images và platform operators.

Bàn giao cần xác định owner của dependency và escalation path. Team mới nhận trách nhiệm service không tự động trở thành owner của shared database hay cluster.

### 10.4. Split hoặc merge services

Khi tách một service thành nhiều services:
- Xác định ranh giới data và API.
- Chuyển resource ownership theo từng component.
- Cập nhật catalog/dependency graph và CODEOWNERS.
- Chuyển alert, SLO, dashboards và cost allocation.
- Tách IAM groups và deployment environments.
- Có thời gian dual-running và data reconciliation nếu cần.

Khi merge, cần quyết định owner duy nhất cho shared resources và giữ history của service cũ. Không để một resource có hai owner ngang quyền nhưng không có decision path khi xảy ra incident.

### 10.5. Vendor và managed service handoff

Nếu vendor rời đi:
- Kiểm kê named accounts, service principals, API keys và support access.
- Kiểm tra remote access, VPN, bastion, certificates và session broker.
- Rotate credential có thể đã được vendor biết.
- Thu hồi delegated grants và xác minh provider-side.
- Chuyển runbooks, escalation contracts, support tickets và warranties.
- Xác minh quyền sở hữu dữ liệu/artifacts và khả năng tiếp tục vận hành.
- Ghi evidence của revoke, rotation và contract end date.

Không chỉ disable user login; vendor có thể còn token, key, automation identity hoặc nested group membership.

## 11. IAM cutover: chuyển quyền mà không tạo access gap

### 11.1. Grant mới, xác minh, rồi revoke cũ

Một trình tự thường phù hợp là:
1. Resolve receiving team group từ identity provider.
2. Tạo quyền mới ở repository, cloud, cluster, CI/CD, monitoring và runtime theo mapping.
3. Kiểm tra membership thực và effective permissions.
4. Test các hành động cần thiết bằng identity của bên nhận.
5. Cutover alert/on-call và accountability.
6. Gỡ quyền cũ theo service scope.
7. Xác minh provider đã thu hồi role/token/session cũ.
8. Reconcile các hệ thống có sync membership chậm.

Đây là **staged overlap** có kiểm soát. Có thể cần revoke cũ ngay lập tức nếu compromise hoặc nhân sự rời tổ chức; trong trường hợp đó phải có emergency operator đủ quyền duy trì service và kế hoạch cấp quyền cho bên nhận nhanh chóng.

### 11.2. Access matrix trước và sau

| Principal/group | Trước transfer | Trong overlap | Sau cutover |
|---|---|---|---|
| Team-inventory maintainers | Maintainer theo policy | Transition support có scope/expiry | Removed khỏi service-specific grants |
| Team-commerce maintainers | Chưa có hoặc read-only | Staged permissions đã test | Maintainer theo responsibility |
| Team-commerce on-call | Chưa có production JIT | JIT + shadowing | Primary on-call |
| Platform operators | Shared platform duties | Giữ boundary hiện tại | Giữ boundary hiện tại |
| Data owner | Data governance | Duyệt các thay đổi data | Giữ quyền data governance |
| Vendor support | Contract scope | Nếu còn hợp đồng thì time-box | Revoke sau contract end |

Không xóa membership team-inventory khỏi mọi hệ thống; chỉ gỡ quyền gắn với service transfer. Inherited group memberships cần được đánh giá riêng.

### 11.3. Effective permissions quan trọng hơn role name

Role name có thể giống nhau nhưng quyền thực khác do:
- Nested groups và inherited roles.
- Cloud organization/project hierarchy.
- Kubernetes ClusterRoleBinding.
- Repository organization/team permissions.
- CI/CD environment protection.
- Service account impersonation.
- IAM policies gắn ở resource parent.
- Break-glass hoặc temporary grants còn hiệu lực.

Nên truy vấn effective access từ từng provider hoặc công cụ entitlement review. Không chỉ nhìn danh sách group trong catalog.

### 11.4. Không để transfer tự cấp quyền cho mọi thành viên

Một group mới không đồng nghĩa mọi thành viên đều cần production access. Phân nhóm maintainer, deployer, on-call, data reader và approver; áp membership review và JIT theo capability. Những quyền nhạy cảm có thể yêu cầu MFA, approval độc lập hoặc time-bound elevation.

### 11.5. Credential và trust transition

Nếu team cũ quản lý deploy key, certificate hoặc service principal:
- Xác định credential nào dùng bởi workload và credential nào dùng bởi con người.
- Tạo identity/credential mới nếu trust boundary đổi.
- Cập nhật workload references theo rolling/overlap strategy.
- Xác minh traffic/requests dùng identity mới.
- Revoke credential cũ, sessions và tokens.
- Kiểm tra cache, connection pools và delayed consumers.
- Lưu fingerprint/reference, không lưu secret plaintext.

Đổi owner của service không nhất thiết cần rotate mọi credential. Quyết định dựa trên ai từng có thể truy cập, mức độ lộ secret và thay đổi trust boundary; nhưng phải inventory đầy đủ trước khi kết luận không cần rotate.

## 12. API và state machine cho service transfer

### 12.1. Transfer request có scope cụ thể

~~~json
{
  "transferId": "TRF-204",
  "serviceId": "inventory-api",
  "fromOwner": "team-inventory",
  "toOwner": "team-commerce",
  "effectiveAt": "2027-02-01T10:00:00Z",
  "scope": {
    "environments": ["staging", "production"],
    "regions": ["region-a"],
    "resources": [
      "deployment/dep-502",
      "database/schema-inventory",
      "queue/inventory-events"
    ]
  },
  "reason": "organization-realignment",
  "transition": {
    "overlapUntil": "2027-02-08T10:00:00Z",
    "supportOwner": "team-inventory"
  },
  "acceptance": {
    "required": [
      "repository-access-tested",
      "production-jit-tested",
      "oncall-route-tested",
      "rollback-drill-completed"
    ]
  }
}
~~~

Đây là JSON minh họa do IDP thiết kế. Backend phải resolve resource references từ catalog/inventory, xác minh current owner và quyền của initiator; không tin scope do client tự khai.

### 12.2. Transfer state machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> SCOPED: resource and owner resolution
    SCOPED --> ASSESSING: readiness and dependency review
    ASSESSING --> BLOCKED: hard blocker
    BLOCKED --> ASSESSING: remediation
    ASSESSING --> ACCEPTED: receiving owner accepts
    ACCEPTED --> PROVISIONING: new scoped access
    PROVISIONING --> TESTING: provider permissions confirmed
    TESTING --> SHADOWING: operational tests pass
    SHADOWING --> CUTOVER_READY: acceptance evidence complete
    CUTOVER_READY --> CUTOVER: effective ownership changes
    CUTOVER --> REVOKING_OLD: revoke old scoped access
    REVOKING_OLD --> STABILIZING: revoke verified
    REVOKING_OLD --> REVOCATION_PENDING: provider state unknown
    REVOCATION_PENDING --> STABILIZING: reconciliation confirms
    STABILIZING --> COMPLETED: observation and audit pass
    CUTOVER --> ROLLBACK_REQUIRED: service ownership handoff fails
    ROLLBACK_REQUIRED --> SHADOWING: restore previous accountable owner
    COMPLETED --> [*]
~~~

Các trạng thái **ownership changed**, **new access active** và **old access revoked** phải tách biệt. Có thể cutover accountability trước khi mọi quyền cũ bị thu hồi, nhưng lúc đó transfer vẫn ở trạng thái STABILIZING/REVOCATION_PENDING và có owner xử lý. Không báo COMPLETED khi quyền cũ chưa được kiểm chứng.

### 12.3. API tạo và theo dõi transfer

~~~http
POST /platform/v1/services/inventory-api/transfers
Content-Type: application/json

{
  "toOwner": "team-commerce",
  "reason": "organization-realignment",
  "effectiveAt": "2027-02-01T10:00:00Z",
  "overlapUntil": "2027-02-08T10:00:00Z"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/transfers/TRF-204
~~~

Theo dõi:

~~~http
GET /platform/v1/transfers/TRF-204
~~~

Response có thể gồm state, scope, blockers, acceptance evidence, provider grant status, on-call cutover status, revocation status, owners và deadlines. Không expose chi tiết role/policy của service khác cho requester không có quyền.

### 12.4. API không được thực hiện toàn bộ transfer như một transaction nguyên tử giả định

Một transfer tác động nhiều provider độc lập: catalog, IAM, Git, cloud, pager, database, secrets và finance. Không có một distributed transaction bao trùm chúng. Orchestrator cần:
- Durable workflow state và operation IDs.
- Idempotent provider adapters.
- Retry/reconcile actual state.
- Compensation khi một bước có thể đảo.
- Manual intervention khi side effect không thể đảo.
- Explicit owner/deadline cho từng blocker.
- Audit event cho mỗi transition.

Không retry tạo role binding mù quáng sau timeout. Truy vấn provider trước để biết grant đã được tạo hay chưa.

## 13. Audit evidence và ownership history

### 13.1. Lịch sử ownership phải có hiệu lực theo thời gian

Service catalog nên giữ:
- Previous owner và new owner.
- Effective start/end timestamps.
- Initiator, approver và receiving owner.
- Transfer ID và reason.
- Resource scope và environment.
- Acceptance decision/evidence.
- IAM/group changes và provider references.
- On-call/alert routing changes.
- Old access revocation result.
- Known risks và support overlap.

Không ghi đè owner cũ rồi mất lịch sử. Cần **ownership history** để trả lời ai chịu trách nhiệm tại một thời điểm trong quá khứ.

### 13.2. Event taxonomy

Các event minh họa:

| Event | Nội dung |
|---|---|
| ownership.transfer.requested | Ai yêu cầu chuyển, từ ai sang ai |
| ownership.scope.resolved | Resource và dependency scope đã xác minh |
| ownership.readiness.assessed | Blockers, risks và acceptance criteria |
| ownership.accepted | Bên nhận xác nhận trách nhiệm |
| access.provisioned | Quyền mới đã được tạo |
| access.verified | Effective permission được test |
| operational.shadow.completed | Shadow/reverse-shadow evidence |
| ownership.cutover | Accountability chuyển tại thời điểm cụ thể |
| alert.route.changed | On-call/alert routing đổi |
| access.revocation.requested | Yêu cầu gỡ quyền cũ |
| access.revoked | Provider xác minh quyền cũ đã mất |
| ownership.transfer.completed | Transfer đạt Definition of Done |
| ownership.transfer.blocked | Có blocker chưa giải quyết |
| ownership.transfer.rolled_back | Handoff được đảo theo quyết định |

### 13.3. Evidence record có cấu trúc

~~~json
{
  "eventId": "evt-trf-204-17",
  "eventType": "ownership.cutover",
  "schemaVersion": "1.0",
  "occurredAt": "2027-02-01T10:00:00Z",
  "transferId": "TRF-204",
  "serviceId": "inventory-api",
  "fromOwner": "team-inventory",
  "toOwner": "team-commerce",
  "effectiveScope": {
    "environments": ["staging", "production"],
    "resourceRefs": ["deployment/dep-502"]
  },
  "actor": "user:transfer-coordinator",
  "approver": "user:platform-owner",
  "acceptanceEvidenceRef": "evidence/acceptance-204",
  "accessStatus": {
    "newOwnerVerified": true,
    "oldOwnerRevocation": "PENDING"
  },
  "source": "idp-ownership-workflow"
}
~~~

Ví dụ này thể hiện ownership cutover đã xảy ra trong khi revoke cũ còn pending. Event không được đổi thành COMPLETED cho đến khi các điều kiện còn lại đạt.

### 13.4. Correlation và provenance

Liên kết transfer ID với:
- Service/resource UID và ownership graph revision.
- Identity provider change IDs.
- Repository/team permission changes.
- CI/CD environment approvals.
- Cloud/IAM/RBAC provider event IDs.
- Pager/on-call schedule change IDs.
- Secret/certificate rotation references.
- Incident/change/project IDs.
- Acceptance test/evidence references.

Không lưu plaintext secrets, private keys hoặc customer payload trong transfer audit. Event cần actor, effective principal, timestamp và provider provenance đủ để kiểm tra lại.

### 13.5. Ownership history là dữ liệu có kiểm soát

Ai cũng có thể cần xem team owner hiện tại, nhưng không phải ai cũng được xem lý do tổ chức, nhân sự, security exception hoặc danh sách quyền chi tiết. Phân quyền:
- Public/internal catalog view: current owner và contact.
- Service team view: operational handoff và scoped access status.
- Security/IAM audit: group/role changes, approvals và revoke evidence.
- Business/compliance view: accountable owner và effective history.
- Platform operator: technical state và provider references trong phạm vi nhiệm vụ.

## 14. Xử lý transfer bị gián đoạn và rollback

### 14.1. Không phải bước nào cũng có thể đảo ngược

| Bước | Khả năng compensation |
|---|---|
| Tạo group mới | Có thể disable/delete sau khi xác minh không dùng |
| Grant quyền mới | Có thể revoke |
| Cập nhật catalog owner | Có thể đổi lại, nhưng cần history |
| Chuyển alert routing | Có thể restore routing cũ nếu owner còn coverage |
| Chuyển repository admin | Có thể khôi phục group cũ theo policy |
| Rotate credential | Không thể luôn quay lại credential cũ; cần rotation tiếp |
| Thay data owner/legal responsibility | Cần approval và effective date, không chỉ revert metadata |
| Vendor account termination | Có thể không khôi phục contract/account |
| Xóa resource/data | Có thể không thể đảo |

Vì vậy rollback transfer phải được thiết kế theo **compensation cho từng subsystem**, không giả định một nút Undo.

### 14.2. Khi bên nhận không đạt acceptance

Có thể:
- Giữ current owner accountable.
- Gia hạn transition support có timebox và phê duyệt.
- Giảm scope transfer, chuyển từng component.
- Đào tạo/test lại capability còn thiếu.
- Chọn owner thay thế có thẩm quyền.
- Dừng transfer và giữ quyền hiện tại trong khi khắc phục.

Không cutover chỉ vì ngày dự kiến đã tới nếu không có on-call hoặc quyền vận hành tối thiểu.

### 14.3. Incident xảy ra giữa transfer

Khi incident mở trong lúc shadowing/cutover:
- Incident commander xác định ai đang lead.
- Ghi thời điểm và scope handoff.
- Bên nhận có thể shadow hoặc cùng xử lý theo role.
- Không đổi alert route hai lần trong khi incident đang hoạt động nếu chưa xác nhận.
- Quyền cần thêm cấp theo incident/JIT policy.
- Giữ current owner hoặc transition owner accountable cho đến khi handoff được chấp nhận.
- Sau incident, cập nhật acceptance evidence và transfer schedule.

Không để một incident giữa cutover tạo khoảng trống “team cũ nghĩ đã giao, team mới nghĩ chưa nhận”.

### 14.4. Orphan service hoặc owner không phản hồi

Nếu team cũ giải thể hoặc owner không còn:
- Escalate tới business owner/platform governance.
- Tìm evidence từ catalog, repository CODEOWNERS, IAM groups, on-call và incident history.
- Chọn interim accountable owner có mandate.
- Inventory resources và unknown dependencies.
- Cấp quyền tạm cần thiết cho responders.
- Không cấp quyền rộng cho một team chỉ vì team đó đang giữ resource.
- Ghi lý do, thời hạn interim ownership và kế hoạch xác nhận owner lâu dài.

## 15. Case study: chuyển inventory-api từ team-inventory sang team-commerce

### 15.1. Bối cảnh và scope

Tổ chức tái cấu trúc domain commerce. inventory-api hiện do team-inventory vận hành, nhưng roadmap, product accountability và on-call sẽ chuyển sang team-commerce. Service chạy staging/production ở region-a, dùng database schema inventory, queue inventory-events và gọi pricing-api.

Transfer package xác định:
- Repository và CODEOWNERS.
- GitOps application, Deployment, service account và artifact registry.
- Alert rules, dashboard, on-call schedule và incident history.
- Database schema, queue, backup/restore và data owner.
- Secrets/certificates, external integrations và rotation procedure.
- SLO, error budget, capacity/quota và cost center.
- Dependency owner của pricing-api, database platform và messaging platform.

Data owner của database vẫn thuộc data governance; team-commerce nhận trách nhiệm application consumer và schema migrations theo policy. Platform team vẫn sở hữu cluster/GitOps controller.

### 15.2. Permission mapping

| Hành động | Team-commerce sau transfer | Team-inventory sau transfer |
|---|---|---|
| Đọc source và catalog | Maintainer | Read-only trong overlap nếu cần |
| Merge code | Theo CODEOWNERS/review | Không còn quyền thường trực |
| Deploy staging | Được cấp và test | Transition support nếu được duyệt |
| Deploy production | Theo release policy | Thu hồi sau cutover |
| Read runtime/logs | On-call JIT theo scope | JIT chỉ khi hỗ trợ incident được duyệt |
| Rotate service secret | Qua secret manager workflow | Không còn quyền sau handoff |
| Manage cluster | Không | Platform team |
| Approve data export | Data owner policy | Data owner policy |

### 15.3. Timeline bàn giao minh họa

~~~text
D-10  Transfer requested; current/proposed owners resolved
D-8   Inventory, dependencies and risk assessment completed
D-6   New groups and repository/pipeline permissions provisioned
D-5   Receiving team tests staging deploy and runtime inspection
D-4   Shadowing: old team leads operational walkthrough
D-2   Reverse-shadowing: new team leads release and incident drill
D-1   On-call schedule, alert routing and open work reviewed
D0    Ownership cutover at approved effective time
D+1   Old service-specific access revoke and provider verification
D+7   Stabilization review; close overlap and remaining actions
~~~

Đây là lịch ví dụ. Transfer có thể cần lâu hơn nếu có data migration, vendor contract, regulated workloads hoặc open critical incident.

### 15.4. Definition of Done

- Team-commerce có quyền repository, pipeline, runtime và JIT đúng scope.
- Team mới đã chạy release/rollback test và biết cách escalation.
- Alert route và on-call schedule đã chuyển và được kiểm tra.
- Catalog ownership có effective timestamp.
- Database/data governance boundary được ghi rõ.
- Team-inventory đã mất quyền service-specific không còn cần.
- Workload identity/CI principal hoạt động và có audit.
- Open incidents/changes có owner mới hoặc transition owner cụ thể.
- SLO, dependency, cost và known risks đã được chấp nhận.
- Transfer history, provider references và acceptance evidence đầy đủ.

## 16. Kiểm thử transfer và quyền vận hành

### 16.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Catalog ownership | Current/new owner và effective date đúng | Chuyển metadata nhưng IAM không đổi |
| Resource scope | UID/region/env chính xác | Bỏ sót shared resources hoặc scope nhầm |
| Acceptance | New owner test đủ capability | Accept trước khi pipeline/on-call hoạt động |
| Group mapping | Membership đúng role | Nested group giữ quyền cũ |
| Repository | CODEOWNERS/branch protection cập nhật | Old team vẫn admin |
| CI/CD | New principal deploy test | Shared deploy key không rõ owner |
| Runtime | New on-call JIT access hoạt động | Cluster-wide admin bị cấp quá rộng |
| Pager | Alert đến đúng team | Schedule chuyển nhưng routing rule cũ |
| Data | Data owner và consumer scope rõ | Service owner nhận nhầm quyền DB admin |
| Secrets | Rotation/consumer verification đúng | Old credential/session vẫn dùng được |
| Vendor | Delegated access hết hạn | API token/VPN account còn hiệu lực |
| Open incidents | Action owner/commander rõ | Incident bị bỏ rơi ở cutover |
| Audit | Old/new permissions có evidence | Chỉ update owner metadata |
| Rollback | Compensation theo từng provider | Giả định một nút Undo cho mọi thứ |

### 16.2. Negative tests quan trọng

1. Proposed owner không thuộc tổ chức hoặc không có mandate → transfer bị chặn.
2. Receiving owner accept nhưng thiếu production on-call → không cho cutover critical service.
3. Catalog đổi owner nhưng provider IAM chưa cấp quyền mới → state vẫn PROVISIONING/TESTING.
4. Team mới có quyền deploy nhưng không đọc được secrets metadata cần thiết → acceptance fail hoặc ghi blocker.
5. Nested group khiến team cũ còn admin sau revoke → transfer không COMPLETED.
6. Team cũ bị gỡ khỏi group chung làm mất quyền trên services khác → scope review phải phát hiện.
7. Repository owner đổi nhưng CODEOWNERS vẫn yêu cầu reviewer cũ → báo mismatch.
8. Pager schedule đổi nhưng alert route vẫn trỏ team cũ → cutover gate fail.
9. Vendor user disable nhưng service token còn → revoke incomplete.
10. Service account owner đổi nhưng workload trust/permissions không đúng → provider verification fail.
11. Database consumer transfer bị nhầm thành data owner transfer → policy deny.
12. Open incident không có receiving action owner → giữ transition owner.
13. Credential rotation thành công ở secret manager nhưng consumer vẫn dùng credential cũ → chưa đóng.
14. Provider API timeout khi revoke → REVOCATION_PENDING và reconcile.
15. Incident xảy ra đúng lúc cutover → incident commander xác nhận accountable lead.
16. Transfer request chứa resource không thuộc current owner → scope conflict.
17. Hai transfer song song cùng một service → serialize hoặc conflict.
18. Owner team bị xóa trước khi resource chuyển → orphan ownership alert.
19. Rollback transfer sau khi credential đã rotate → compensation/rotation mới, không restore secret cũ.
20. Transfer hoàn tất nhưng dashboard/on-call thiếu coverage → post-cutover gate fail.

### 16.3. End-to-end transfer rehearsal

~~~text
1. Chọn service test với owner, resources và dependencies đã biết.
2. Tạo transfer request với scope và effective date.
3. Resolve catalog/resource/IAM/controller ownership.
4. Đánh giá readiness, open incidents và data/security boundaries.
5. Bên nhận accept transfer package và permission mapping.
6. Provision group/role/pipeline access cho team mới.
7. Test deploy, rollback, logs, JIT and revoke.
8. Thực hiện shadow và reverse-shadow exercise.
9. Cutover catalog, on-call, alert routing và accountable owner.
10. Revoke old service-specific grants và nested access.
11. Đối chiếu provider state, secrets, CI identities và pager.
12. Mô phỏng partial failure; chạy compensation hoặc escalation.
13. Lưu evidence, ownership history và post-transfer review.
~~~

Thực hiện trên sandbox hoặc service pilot được ủy quyền. Không revoke quyền production thật hoặc rotate credentials thật chỉ để diễn tập nếu chưa có kế hoạch duy trì service.

## 17. Đo lường chất lượng bàn giao

### 17.1. KPI chính

| Metric | Ý nghĩa |
|---|---|
| **Transfer lead time** | Từ request hợp lệ tới COMPLETED |
| **Acceptance readiness rate** | Transfer được accept sau khi đủ điều kiện |
| **Access provisioning latency** | Thời gian cấp và xác minh quyền mới |
| **Access revocation lag** | Từ cutover/revoke request tới provider-confirmed removal |
| **Residual old access** | Số quyền cũ còn hiệu lực sau thời hạn |
| **Orphan service count** | Service không có accountable owner/on-call |
| **Operational handoff coverage** | Tỷ lệ runbook, dashboard, alerts, DR được xác nhận |
| **Post-transfer incident rate** | Incident sau cutover có liên hệ với thiếu bàn giao |
| **Transfer rollback rate** | Tỷ lệ handoff phải đảo/hold |
| **Acceptance exercise pass rate** | Tỷ lệ test deploy/rollback/on-call đạt |
| **Dependency ownership completeness** | Tỷ lệ dependency có owner/escalation |
| **Evidence completeness** | Tỷ lệ transfer có đầy đủ approvals, grants, revoke và acceptance |

### 17.2. Định nghĩa mẫu số

~~~text
transfer_completion_rate =
  transfers_reaching_completed_state
  / transfers_approved_for_execution

old_access_residual_rate =
  transfers_with_old_service_access_after_deadline
  / transfers_with_old_access_requiring_revocation

handoff_coverage =
  required_operational_items_accepted_with_evidence
  / all_required_operational_items

post_transfer_incident_rate =
  transfers_with_handoff_related_incident_in_observation_window
  / completed_transfers_with_full_observation_window
~~~

Phân nhóm theo service criticality, transfer type, số provider systems, data sensitivity và độ phức tạp dependency. Không so sánh transfer một service nội bộ đơn giản với portfolio có hàng chục shared resources bằng cùng một SLA.

### 17.3. Ví dụ scorecard giả định

Trong 20 transfer đã được phê duyệt:
- 16 COMPLETED đúng kế hoạch.
- 2 đang BLOCKED do receiving team chưa có on-call coverage.
- 1 REVOCATION_PENDING vì nested IAM group.
- 1 bị rollback vì database dependency ownership chưa rõ.
- 3 transfer có một hoặc nhiều open actions sau cutover.

Không kết luận “80% transfer thành công” nếu chưa tính trạng thái pending, thời gian quan sát và độ phức tạp. Một revoke pending có thể là rủi ro bảo mật; một transfer blocked đúng policy có thể là quyết định bảo vệ tốt. Dashboard phải tách **completed, blocked, pending revocation, rolled back và post-cutover issues**.

### 17.4. Đo trải nghiệm của bên nhận

Hỏi team nhận:
- Họ có biết ai accountable và ai hỗ trợ không?
- Có thể tìm source, pipeline, dashboard và runbook nhanh không?
- Có đủ quyền để làm nhiệm vụ thường ngày không?
- Có biết cách xin production JIT và xử lý quyền hết hạn không?
- Có hiểu data/security obligations và dependency boundaries không?
- Có thể xử lý một incident giả lập mà không cần hỏi lại mọi thứ không?

Mục tiêu là giảm thời gian tìm thông tin và phụ thuộc vào người cũ, không phải chỉ rút ngắn thời gian đổi catalog owner.

## 18. Anti-pattern và nguyên tắc thiết kế

| Anti-pattern | Rủi ro | Cách tốt hơn |
|---|---|---|
| Chỉ đổi owner field trong catalog | Quyền, pager và pipeline vẫn thuộc team cũ | Orchestrate transfer across providers |
| Copy toàn bộ quyền team cũ | Over-privilege | Capability-based permission mapping |
| Revoke old access trước khi new access test | Access gap | Staged grant, verify, cutover, revoke |
| Giữ quyền cũ vô thời hạn để hỗ trợ | Residual privilege | Overlap có TTL/owner |
| Chuyển DB superuser vì team mới vận hành API | Data exposure | Role/schema-scoped access và data owner boundary |
| Chuyển on-call trước khi runbook sẵn sàng | Incident response failure | Shadow/reverse-shadow và readiness gate |
| Chuyển service đang có incident mà không handoff | Incident owner gap | Incident commander xác nhận lead/time |
| Gửi secrets qua chat/wiki | Credential leak | Secret manager, rotation và references |
| Đổi workload identity bằng shared account | Mất attribution | Principal rõ, provider audit và trust transition |
| Chỉ disable vendor login | Token/API key còn sống | Inventory và revoke toàn bộ delegated access |
| Không rà nested group | Quyền cũ vẫn còn | Effective access review |
| Gộp service owner với data owner | Sai accountability/data governance | Role boundary và approvals |
| Chuyển shared resource cho một team | Các consumer khác bị bỏ quên | Shared ownership/dependency contract |
| Transfer không có acceptance evidence | Bên nhận chưa sẵn sàng | Task-based acceptance tests |
| Hai transfer cùng chạy | Race condition/partial state | Lock hoặc serialize theo service |
| Đóng transfer khi revoke pending | Quyền cũ còn hiệu lực | REVOCATION_PENDING và owner |
| Giả định rollback là Undo toàn bộ | Credential/data/contract không đảo | Compensation per subsystem |
| Không lưu ownership history | Không truy được trách nhiệm quá khứ | Effective-dated audit history |
| Chỉ đo transfer lead time | Khuyến khích cutover vội | Readiness, residual access và post-transfer metrics |
| Không có orphan service process | Service mất owner khi team giải thể | Governance escalation và interim owner |

Nguyên tắc trung tâm: **chuyển trách nhiệm cùng năng lực thực hiện, thu hồi quyền cũ theo bằng chứng và giữ lịch sử ai chịu trách nhiệm trong từng giai đoạn**.

## 19. Lộ trình triển khai trong IDP

### Giai đoạn 1 — Chuẩn hóa ownership model

1. Định nghĩa business, service, technical, operational, data và platform ownership.
2. Chuẩn hóa catalog fields, owner groups, contact và effective dates.
3. Xác định resource/dependency scope cho từng service.
4. Inventory IAM, repository, cloud, cluster, CI/CD, pager và data systems.
5. Định nghĩa orphan ownership escalation và interim owner.
6. Chọn service pilot có boundary rõ.

**Đầu ra:** ownership graph và responsibility model được công bố.

### Giai đoạn 2 — Transfer package và readiness

1. Tạo checklist transfer package theo golden path/runtime.
2. Tích hợp runbooks, SLO, dashboards, alerts và incident history.
3. Kiểm kê secrets, workload identities, data và dependencies.
4. Xác định hard blockers và accepted risks.
5. Thiết kế acceptance tests và shadow/reverse-shadow.
6. Xác định effective date, overlap TTL và support boundary.

**Đầu ra:** transfer package có thể review và acceptance dựa trên bằng chứng.

### Giai đoạn 3 — Access orchestration

1. Mapping trách nhiệm sang IAM/group/capabilities.
2. Kết nối repository, CI/CD, cloud, Kubernetes, monitoring và data providers.
3. Provision quyền mới theo scope, test effective permissions.
4. Chuyển on-call/alert routing và release approvals.
5. Revoke quyền cũ và xác minh nested/inherited access.
6. Xử lý workload identities/secrets theo rotation policy.
7. Lưu audit events/provider references.

**Đầu ra:** staged grant/cutover/revoke có thể kiểm chứng.

### Giai đoạn 4 — Workflow và pilot

1. Xây API/state machine có durable state.
2. Thêm conflict detection, idempotency, retry/reconcile và compensation.
3. Pilot team transfer, vendor exit và service split/merge.
4. Mô phỏng incident trong lúc cutover.
5. Kiểm thử orphan service và provider outage.
6. Đo acceptance, revoke lag, evidence completeness và post-transfer incidents.

**Đầu ra:** transfer workflow có owner, runbook và support matrix.

### Giai đoạn 5 — Vận hành liên tục

1. Rà service không có owner/on-call và access dư.
2. Review group membership và privileged grants định kỳ.
3. Theo dõi transfer overdue, revocation pending và orphan resources.
4. Cập nhật catalog/dependency graph khi service thay đổi.
5. Rút kinh nghiệm từ post-transfer incidents.
6. Version transfer schema/API và provider adapters.
7. Tích hợp ownership transfer vào onboarding, reorg và decommission lifecycle.

**Đầu ra:** ownership là năng lực vận hành được duy trì, không chỉ là metadata trong catalog.

### 19.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Current owner | Transfer package, risks, knowledge và support transition |
| Receiving owner | Acceptance, capability tests và accountability sau cutover |
| Business owner | Quyết định ownership và priority |
| Platform owner | Workflow, catalog, runtime/resource mapping |
| IAM/security | Role mapping, privileged access, revoke và audit |
| Data owner | Data scope, retention, access và migration approvals |
| Incident commander | Quyết định lead khi incident trùng cutover |
| Finance/cost owner | Budget, quotas và cost center |
| Vendor manager | Contract, delegated access và termination |
| Transfer coordinator | Theo dõi state, blockers, deadlines và evidence |

## 20. Checklist và bài tập thực hành

### 20.1. Checklist trước cutover

**Ownership và scope**
- [ ] Current owner, receiving owner và accountable decision maker đã xác minh.
- [ ] Service/resource/environment/region/tenant scope được resolve.
- [ ] Shared resources và dependency owners được ghi rõ.
- [ ] Data owner, security owner, platform boundary và cost owner đã xác định.
- [ ] Effective date, overlap period và transition support có owner.

**Readiness và knowledge**
- [ ] Architecture, source, pipeline, runtime và dependency package đầy đủ.
- [ ] SLO/SLI, dashboards, alerts và runbooks được review.
- [ ] Open incidents/changes và known risks có người nhận.
- [ ] Backup/restore, DR, secrets/certificates và data obligations được bàn giao.
- [ ] Receiving team đã test deploy, rollback, runtime inspect và escalation.
- [ ] Shadow/reverse-shadow hoặc acceptance exercise đạt.

**Authorization và cutover**
- [ ] Permission mapping theo capability/least privilege.
- [ ] New group/role được provision và effective access đã test.
- [ ] On-call schedule và alert routing đã chuyển.
- [ ] Pipeline/repository approvals và workload identities có owner mới.
- [ ] Old access overlap có TTL và justification.
- [ ] Old service-specific grants, nested groups, tokens và vendor access được revoke.
- [ ] Provider-side revoke được xác minh.
- [ ] Transfer không đóng khi REVOCATION_PENDING còn chưa có owner.

**Evidence và aftercare**
- [ ] Ownership history có effective timestamp.
- [ ] Request, approvals, acceptance, access grants và provider changes được liên kết.
- [ ] Open actions và residual risks có owner/deadline.
- [ ] Observation window và post-transfer review được lên lịch.
- [ ] Không có secret plaintext hoặc dữ liệu nhạy cảm không cần trong package.
- [ ] Catalog, dependency graph và contact routing đã cập nhật.

### 20.2. Bài tập A — Chuyển ownership giữa hai team

Inventory-api chuyển từ team-inventory sang team-commerce. Team mới có ba developers nhưng chưa có on-call rotation; team cũ sẽ giải thể sau hai tuần.

Hãy:
1. Xác định accountable owner tạm thời và owner cuối cùng.
2. Lập transfer package và resource scope.
3. Chọn hard blockers trước cutover.
4. Thiết kế group/role mapping và overlap.
5. Xây acceptance test cho deploy, rollback, JIT, logs và incident.
6. Quyết định khi nào revoke team cũ và xử lý team giải thể.
7. Xác định evidence để đóng transfer.

**Tiêu chí đạt:** không có khoảng trống on-call hoặc quyền production; quyền cũ không tồn tại vô thời hạn.

### 20.3. Bài tập B — Vendor rời khỏi service

Vendor đang có VPN, repository admin, cloud role và API token để hỗ trợ service. Hợp đồng kết thúc cuối tuần; service vẫn cần chạy liên tục.

Hãy:
- Inventory human và non-human identities.
- Phân biệt quyền của vendor với workload identities.
- Thiết kế rotation/revoke theo dependency.
- Xác minh không còn nested group, token, certificate hoặc session.
- Chuyển runbooks/support contracts và service accountability.
- Định nghĩa cách duy trì service khi vendor access bị revoke.

### 20.4. Bài tập C — Incident trong lúc cutover

Một incident P1 xảy ra đúng thời điểm alert routing chuyển từ team cũ sang team mới. Team cũ nghĩ transfer đã xong; team mới chưa nhận alert.

Hãy:
1. Xác định incident commander và accountable lead.
2. Thiết kế fallback routing và transition owner.
3. Quyết định ai được phép dùng JIT access.
4. Ghi timeline và ownership effective time.
5. Điều kiện resume transfer sau incident.
6. Kiểm thử alert route và escalation trước khi đóng.

### 20.5. Bài tập D — Shared database và data owner

Team mới nhận inventory-api nhưng database dùng chung với reporting và pricing. Data owner vẫn là data governance.

Hãy:
- Vẽ ownership/dependency graph.
- Xác định quyền application/schema cần cho team mới.
- Xác định quyết định nào cần data owner approval.
- Thiết kế backup/restore và migration responsibility.
- Xác định điều gì không chuyển cùng service ownership.
- Ghi các support boundaries và escalation.

### 20.6. Bài tập E — Phân tích scorecard

Trong 20 transfer đã phê duyệt: 16 completed đúng kế hoạch, 2 blocked do thiếu on-call, 1 revocation pending vì nested IAM group, 1 rollback vì database dependency chưa rõ.

Hãy:
1. Phân nhóm completed, blocked, pending revoke và rolled back.
2. Giải thích vì sao không gọi 80% là transfer success rate duy nhất.
3. Đề xuất hai guardrails giảm residual old access.
4. Đề xuất một cải tiến acceptance test.
5. Chọn metric theo dõi orphan services và post-transfer incidents.

### Câu hỏi tự kiểm tra

1. Ownership khác authorization như thế nào?
2. Vì sao đổi owner trong catalog không tự chuyển quyền IAM?
3. Business owner và operational owner có thể khác nhau không?
4. Khi nào service owner không phải data owner?
5. Transfer package tối thiểu gồm những gì?
6. Vì sao acceptance cần task-based evidence?
7. Vì sao phải cấp và test quyền mới trước khi revoke quyền cũ?
8. Overlap access cần giới hạn như thế nào?
9. Nested groups có thể tạo residual access ra sao?
10. Workload identity khác human identity thế nào?
11. Alert routing và on-call cần chuyển ở thời điểm nào?
12. Xử lý incident đang mở trong lúc cutover ra sao?
13. Vì sao service owner không mặc nhiên nhận DB superuser?
14. Vendor access có thể còn tồn tại sau khi disable user login không?
15. Những bước nào trong transfer không thể rollback đơn giản?
16. Vì sao transfer API cần durable workflow và reconciliation?
17. Khi nào transfer nên ở REVOCATION_PENDING?
18. Ai là interim owner khi service bị orphan?
19. Metric nào cho thấy team cũ còn quyền sau cutover?
20. Definition of Done của transfer phải chứng minh điều gì?

**Tiêu chí hoàn thành:** nối được chuỗi **ownership decision → scope/resource resolution → readiness and acceptance → permission mapping → staged access → shadow/reverse-shadow → accountability cutover → old access revocation → provider verification → stabilization and audit**.

## Kết luận

**Chuyển chủ sở hữu và bàn giao quyền vận hành dịch vụ** là một workflow thay đổi trách nhiệm và quyền ở nhiều hệ thống. Service catalog chỉ phản ánh metadata; để transfer có hiệu lực, IDP phải phối hợp IAM, repository, CI/CD, runtime, monitoring, on-call, data, secrets, dependency và cost ownership. Bên nhận cần chứng minh khả năng vận hành trước cutover; bên giao có thể hỗ trợ trong một khoảng overlap được giới hạn, sau đó quyền cũ phải được thu hồi và xác minh ở provider thực tế.

Một transfer tốt có scope rõ, owner/accountability rõ, acceptance dựa trên bằng chứng, permission mapping theo least privilege, xử lý open incidents và shared dependencies, cùng durable state machine cho những bước không thể chạy nguyên tử. Nếu quyền cũ còn pending, service chưa có on-call hoặc data owner chưa chấp thuận, workflow phải thể hiện blocker và giao người xử lý. Lịch sử ownership cần giữ được ai chịu trách nhiệm tại từng thời điểm.

Mục tiêu không phải chỉ đổi một trường owner cho nhanh. Mục tiêu là **bên nhận có thể vận hành service an toàn, bên giao rời khỏi quyền không còn cần, người dùng production không gặp khoảng trống trách nhiệm và toàn bộ quá trình có thể kiểm chứng**.
