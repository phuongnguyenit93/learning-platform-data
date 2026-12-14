# Kiểm kê pipeline, tài khoản máy, tích hợp và máy chạy

Pipeline CI/CD là một hệ thống gồm nhiều thành phần và identity phối hợp để biến source code thành artifact rồi triển khai vào môi trường đích. Một service có thể dùng nhiều repository, workflow, reusable action, runner pool, service account, workload identity, secret broker, registry, scanner và deployment controller. Nếu tổ chức chỉ kiểm kê repository hoặc pipeline chính, các đường phát hành phụ, tài khoản máy cũ và runner ít được sử dụng có thể nằm ngoài phạm vi kiểm soát.

Inventory bảo mật phải trả lời được những câu hỏi thực tế: pipeline nào có thể phát hành; job nào có thể nhận credential; machine identity nào có quyền đọc secret hoặc ghi artifact; integration nào có thể truy cập repository hay môi trường; runner nào thực thi mã chưa tin cậy; thành phần nào dùng chung giữa nhiều service; ai sở hữu từng tài sản; và bằng chứng nào xác nhận cấu hình hiện tại.

Một danh sách tĩnh nhanh chóng lỗi thời. Inventory hữu ích cần kết hợp nguồn dữ liệu tự động, khai báo của owner, quan hệ giữa các thành phần, quyền hiệu lực và quy trình xác minh. Nó phải có khả năng phát hiện tài sản không có owner, identity không còn dùng nhưng vẫn có quyền, integration được cấp quá rộng, runner không được vá hoặc pipeline có đường deploy ngoài luồng.

Bài học này hướng dẫn xây dựng và duy trì inventory cho pipeline CI/CD, machine account, integration và runner. Nội dung bao gồm phạm vi kiểm kê, nguồn phát hiện, schema dữ liệu, quan hệ phụ thuộc, phân loại rủi ro, quyền hiệu lực, vòng đời identity, runner isolation, shared responsibility, phát hiện drift, audit và kiểm thử độ đầy đủ của inventory.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định phạm vi tài sản cần kiểm kê trong toàn bộ vòng đời CI/CD.
- Phân biệt pipeline, workflow, job, machine identity, integration, runner và execution environment.
- Thu thập dữ liệu từ source control, CI control plane, IAM, secret manager, registry, cloud và deployment platform.
- Chuẩn hóa inventory với ID ổn định, owner, purpose, scope, permission, lifecycle và evidence.
- Lập quan hệ giữa repository, workflow, identity, runner, integration, artifact và environment.
- Phát hiện quyền dư, credential không owner, runner không quản lý và integration không còn cần thiết.
- Đánh giá rủi ro theo privilege, trust tier, exposure, blast radius và criticality.
- Thiết kế continuous discovery, reconciliation và drift alert.
- Quản lý ngoại lệ, shared service và vendor integration.
- Đo coverage, freshness, ownership và hiệu quả remediation của inventory.

## 1. Mục đích và phạm vi inventory

### Inventory là nền tảng của kiểm soát

Không thể bảo vệ thứ mà tổ chức không biết đang tồn tại. Inventory hỗ trợ:

- Xác định mọi đường tạo, ký, publish, promote và deploy artifact.
- Biết principal nào có thể thực hiện từng hành động.
- Xác định runner và môi trường nào thực thi source hoặc script.
- Theo dõi integration nào có quyền đọc/ghi repository, registry, cloud hoặc ticket system.
- Liên kết owner với tài sản và trách nhiệm remediation.
- Đánh giá blast radius khi identity, runner hoặc integration bị compromise.
- Thu hồi quyền khi service, repository hoặc vendor integration ngừng hoạt động.
- Đối chiếu cấu hình thực tế với policy baseline.
- Hỗ trợ incident response, audit và access review.

Inventory không chỉ là tài liệu tham khảo. Nó là đầu vào cho policy engine, access review, threat model, incident response và change governance.

### Kiểm kê theo đường đi của artifact

Bắt đầu từ luồng phần mềm:

1. Source repository và branch/ref.
2. Workflow definition và reusable workflow/action.
3. CI orchestrator và job scheduler.
4. Runner pool, runner image và execution workspace.
5. Machine identity và secret access.
6. Dependency proxy, package registry và cache.
7. Build output, SBOM, provenance và signature.
8. Scanner, verifier và security gate.
9. Approval service và promotion identity.
10. Artifact registry/repository đích.
11. Deployment controller, GitOps agent và target environment.
12. Runtime workload và post-deployment monitor.

Mỗi bước có thể chứa nhiều thành phần và identity. Ví dụ, một workflow có thể gọi reusable workflow ở repository khác, dùng runner group riêng, lấy token OIDC, đọc dependency từ proxy và publish artifact vào registry. Tất cả quan hệ đó cần được thể hiện.

### Những gì cần đưa vào inventory

| Nhóm | Đối tượng cần kiểm kê | Ví dụ |
|---|---|---|
| Source | Repository, branch, workflow file | Application repo, deployment repo |
| Pipeline | Pipeline, workflow, job, trigger | Build, release, scheduled scan |
| Automation | Reusable workflow, action, plugin | Shared release action |
| Machine identity | Service account, bot, workload identity | CI publisher, GitOps controller |
| Credential | Token, key reference, secret binding | OIDC role, registry token |
| Integration | App installation, webhook, connector | SCM-to-CI app |
| Runner | Pool, group, instance, image | Ephemeral Linux runner |
| Dependency service | Proxy, mirror, cache | Package proxy |
| Artifact service | Registry, namespace, repository | Candidate and release registry |
| Security service | Scanner, signer, verifier, policy engine | SCA, provenance verifier |
| Deployment | Controller, agent, target | GitOps agent, cluster |
| External provider | SaaS/vendor service | Hosted runner or scanner |

Không lưu secret value trong inventory. Lưu reference, secret manager path hoặc credential identifier cùng metadata cần thiết.

## 2. Phân biệt các đối tượng cần kiểm kê

### Pipeline, workflow và job

- **Pipeline:** luồng công việc tổng thể tạo hoặc triển khai phần mềm.
- **Workflow:** định nghĩa các trigger, job và điều kiện điều phối.
- **Job:** đơn vị thực thi có permission, runner và environment cụ thể.
- **Step/task:** thao tác được chạy trong job.
- **Trigger:** sự kiện khởi chạy, như push, pull request, tag, schedule hoặc manual dispatch.
- **Reusable workflow/action:** logic thực thi được chia sẻ giữa repository hoặc team.

Một workflow có thể chứa nhiều job với trust level khác nhau. Không gán một permission profile chung cho toàn workflow nếu các job có quyền khác nhau.

### Machine identity và credential

Machine identity là principal không phải con người được dùng bởi automation hoặc workload. Các loại thường gặp:

- Service account trong CI platform.
- Repository/project bot.
- Organization-level bot.
- OIDC workload identity.
- Cloud service principal hoặc role.
- Kubernetes service account.
- Registry publisher/puller identity.
- Signing service identity.
- GitOps/deployment controller identity.
- Vendor integration identity.

Credential là phương tiện xác thực hoặc ủy quyền cho identity, ví dụ token, certificate, private key hoặc secret reference. Một identity có thể có nhiều credential; một credential có thể được dùng sai cách bởi nhiều job nếu bị chia sẻ.

### Integration và application installation

Integration cho phép một hệ thống truy cập hệ thống khác. Ví dụ:

- SCM app kết nối CI platform.
- CI app truy cập cloud account.
- Scanner app đọc repository và ghi status.
- ChatOps bot kích hoạt workflow.
- Ticket integration tạo change request.
- Registry integration kéo dependency.
- Observability integration đọc deployment event.

Kiểm kê integration ở cấp app installation, tenant, organization, repository scope và permission. Chỉ ghi tên vendor là không đủ.

### Runner và execution environment

Phân biệt:

- Runner pool/group: tập hợp runner theo trust tier hoặc workload.
- Runner instance: máy/VM/container cụ thể đang hoặc đã thực thi job.
- Runner image: image/template và version dùng để khởi tạo.
- Execution environment: OS, runtime, toolchain, container, network và workspace.
- Hosted runner: runner do nhà cung cấp quản lý.
- Self-hosted runner: runner do tổ chức quản lý.
- Ephemeral runner: runner bị hủy sau job hoặc sau một phiên làm việc giới hạn.
- Persistent runner: runner tồn tại qua nhiều job và cần quản lý residue.

Inventory cần biết job nào được phép chạy trên loại runner nào, không chỉ biết runner tồn tại.

## 3. Xác định nguồn dữ liệu cho discovery

### Source control

Thu thập:

- Repository ID, URL nội bộ và owner.
- Visibility, archived state và default branch.
- Workflow files và workflow revision.
- Branch protection, required review và CODEOWNERS.
- Deploy key, bot và app installation.
- Webhook, runner label và environment protection.
- Reusable workflow/action dependency.
- Recent activity và last-used timestamp.

Không chỉ tìm file workflow trong branch mặc định. Kiểm tra workflow được gọi qua reusable reference, tag, commit và các nhánh release.

### CI control plane

Thu thập:

- Pipeline/workflow/job catalog.
- Trigger, schedule và manual dispatch.
- Run history, actor và repository/ref.
- Runner group, label và instance assignment.
- Job permission và token issuance.
- Environment/secret binding.
- Reusable workflow/action reference.
- Pipeline variables và protected settings.
- Status check, approval gate và bypass event.

API hoặc export của CI platform thường là nguồn authoritative cho trạng thái job và runner assignment. Không chỉ dựa vào YAML repository vì cấu hình có thể được đặt trong UI hoặc organization policy.

### IAM và identity provider

Thu thập:

- Principal ID và identity type.
- Owner/team và purpose.
- Issuer, subject, audience và trust condition.
- Role/group membership và effective permission.
- Credential identifier, creation/expiry và last-used.
- Token TTL, key age và rotation status.
- Federation relationship và application registration.
- Disabled, suspended hoặc orphaned state.
- Privileged permission và scope.

Đối chiếu declared permission với effective permission. Một role có thể kế thừa quyền từ group, policy attachment hoặc organization binding mà file cấu hình cục bộ không thể hiện.

### Secret manager và credential broker

Thu thập metadata, không lấy giá trị:

- Secret ID/path và owner.
- Consumer identity/workflow.
- Environment và scope.
- Version/rotation metadata.
- Last access và access principal.
- Expiry/lease duration.
- Dynamic secret role.
- Policy và audit reference.
- Credential broker audience/claim.

Nếu secret không có owner hoặc consumer, đánh dấu orphan để xác minh và thu hồi theo quy trình.

### Registry, dependency proxy và cache

Thu thập:

- Registry/repository/namespace.
- Publisher, puller và admin identities.
- Package coordinate và digest.
- Immutable/overwrite policy.
- Retention, quarantine và replication.
- Cache namespace/key policy và owner.
- Dependency source allowlist.
- Access audit và last-used.
- Signature/provenance enforcement.

### Cloud, Kubernetes và deployment platform

Thu thập:

- Account/subscription/project và environment.
- Cluster, namespace và service account.
- Workload identity binding.
- Deployment controller và GitOps agent.
- IAM role/role binding và admission policy.
- Network route, egress và secret binding.
- Deployment history, runtime image digest và target resource.
- Break-glass principal và privileged role.

### Vendor và SaaS integration

Thu thập:

- Vendor/service và tenant.
- Integration/app ID.
- Owner nội bộ và business purpose.
- Data categories được truy cập.
- Permission scope và installation target.
- Token/certificate reference và expiry.
- Contract/security assurance và incident contact.
- Log availability, retention và export capability.
- Renewal/termination date và offboarding plan.

Vendor inventory cần liên kết với procurement, security review và service owner để tránh integration còn hoạt động sau khi hợp đồng hoặc nhu cầu kết thúc.

## 4. Xây dựng schema inventory chuẩn hóa

### Trường dữ liệu tối thiểu

Mỗi record cần có:

- Stable ID: định danh duy nhất không phụ thuộc display name.
- Type: pipeline, workflow, identity, integration, runner, registry hoặc service.
- Name và description.
- Owner team và accountable owner.
- Environment và scope.
- Purpose/business service.
- Source of truth và discovery method.
- Created/updated/last-seen/last-used timestamps.
- Lifecycle state.
- Trust tier và criticality.
- Effective permissions và credential reference.
- Dependencies/relationships.
- Evidence references.
- Review date và exception reference.

Không dùng tên hiển thị làm khóa chính vì tên có thể đổi hoặc trùng.

### Ví dụ schema record

~~~yaml
inventory_item:
  id: "runner-pool-prod-release"
  type: "runner_pool"
  name: "production-release-runners"
  description: "Ephemeral runners for trusted release workflows"
  owner:
    team: "ci-platform"
    accountable: "platform-owner-role"
    backup: "platform-oncall"
  scope:
    organization: "example-org"
    repositories:
      - "service-a"
      - "service-b"
    environments:
      - "production"
  classification:
    trust_tier: "trusted-release"
    criticality: "high"
    data_sensitivity: "internal"
  configuration:
    image_digest: "sha256:..."
    ephemeral: true
    network_profile: "release-egress"
  lifecycle:
    state: "active"
    created_at: "2026-01-01T00:00:00Z"
    last_seen_at: "2026-12-14T00:00:00Z"
    review_due_at: "2027-01-01T00:00:00Z"
  evidence_refs:
    - "runner-config-snapshot"
    - "access-review-2026-Q4"
~~~

Schema minh họa cần được điều chỉnh theo công cụ. Không đưa token, private key, password hoặc secret value vào record.

### Chuẩn hóa enum và timestamp

Định nghĩa các giá trị dùng chung:

- Lifecycle: planned, active, suspended, deprecated, retired, unknown.
- Trust tier: untrusted, standard, trusted-build, trusted-release, production-control.
- Criticality: low, medium, high, critical.
- Ownership: owned, shared, vendor-managed, orphaned.
- Discovery status: confirmed, inferred, stale, unknown.
- Permission: read, write, publish, sign, deploy, admin, delete.
- Timestamp: UTC ISO 8601.

Giữ cả raw value từ nguồn và normalized value để truy vết. Không ép một permission đặc thù thành nhãn chung nếu việc đó làm mất ý nghĩa.

## 5. Lập quan hệ giữa các thành phần

### Inventory cần mô tả graph

Một record riêng lẻ không thể cho biết blast radius. Cần thể hiện quan hệ:

- Repository triggers workflow.
- Workflow invokes reusable workflow/action.
- Job schedules on runner pool.
- Job assumes machine identity.
- Identity reads secret or accesses registry.
- Build job produces artifact digest.
- Scanner evaluates artifact.
- Gate decision permits promotion.
- Promotion identity writes release repository.
- Deployment controller pulls digest and applies config.
- Runtime workload assumes service identity.

Quan hệ có thể có direction, scope, permission và evidence.

### Ví dụ graph logic

~~~text
Repository
  -> Workflow
      -> Job
          -> Runner pool
          -> Workload identity
              -> Secret reference
              -> Dependency registry
          -> Build artifact
              -> Artifact registry
              -> Scanner and verifier
                  -> Gate decision
                      -> Promotion identity
                          -> Release registry
                              -> Deployment controller
                                  -> Production environment
~~~

Graph giúp trả lời: nếu runner pool bị compromise, repository và identity nào bị ảnh hưởng? Nếu một bot bị thu hồi, pipeline nào sẽ ngừng chạy? Nếu integration có quyền write vào nhiều repository, blast radius là bao nhiêu?

### Không nhầm dependency với ownership

Một pipeline có thể phụ thuộc registry do platform quản lý, nhưng service owner vẫn chịu trách nhiệm bảo đảm service không dùng artifact chưa xác minh. Ghi riêng:

- Provider/owner của dependency.
- Consumer của dependency.
- Permission mà consumer sử dụng.
- SLA và failure behavior.
- Control/evidence thuộc provider.
- Control/evidence thuộc consumer.

## 6. Kiểm kê machine identity và service account

### Mỗi identity cần có owner và purpose

Inventory của machine identity tối thiểu gồm:

- Principal ID và identity provider.
- Identity type: bot, service account, workload identity, service principal.
- Owner team và backup.
- Business purpose.
- Repository/workflow/job được phép sử dụng.
- Issuer, subject và audience nếu dùng federation.
- Role, permission và resource scope.
- Credential reference, TTL và expiry.
- Created, last-used và last-reviewed.
- Rotation/revocation process.
- Incident contact và dependency.

Identity không có owner hoặc purpose cần được đánh dấu để điều tra; không tự động xóa nếu chưa xác minh dependency.

### Ưu tiên workload identity ngắn hạn

Với OIDC/workload federation, kiểm kê:

- Issuer URL.
- Subject claim và repository/ref/environment binding.
- Audience.
- Trust policy version.
- Role được assume.
- Session duration.
- Token issuance/assumption audit.
- Allowed workflow event và branch.
- Negative test cho fork, branch hoặc repository ngoài scope.

Với credential dài hạn, ghi:

- Credential ID/reference, không ghi secret value.
- Loại credential và nơi lưu.
- Owner và consumer.
- Ngày tạo, expiry và last rotation.
- Last-used và access log.
- Quy trình revoke khi compromise.

### Phát hiện identity mồ côi

Các dấu hiệu:

- Owner team không còn tồn tại.
- Repository đã archive nhưng bot vẫn có quyền.
- Credential không có last-used trong thời gian dài.
- Service account không có purpose hoặc consumer.
- Token không có expiry.
- Role được gán cho principal đã disabled.
- Vendor integration đã chấm dứt nhưng app vẫn installed.
- Machine account có quyền admin rộng hơn nhu cầu.

Xác minh với owner và dependency trước khi thu hồi. Với identity có quyền cao, ưu tiên disable có kiểm soát, quan sát tác động rồi xóa theo lifecycle.

## 7. Kiểm kê integration và ứng dụng kết nối

### Phạm vi quyền phải được ghi cụ thể

Mỗi integration cần có:

- Integration ID và app installation ID.
- Vendor/product và tenant.
- Internal owner và business purpose.
- Permission scopes.
- Repository/project/organization được truy cập.
- Read/write/admin/delete capability.
- Webhook/event subscriptions.
- Credential type và expiry reference.
- Data accessed/transferred.
- Last-used và audit source.
- Contract/review/renewal date.
- Offboarding owner.

Một app có thể được cài ở organization nhưng chỉ cần một số repository. Nếu nền tảng hỗ trợ, giới hạn installation theo repository thay vì cấp toàn organization.

### Kiểm tra quyền hiệu lực

Không chỉ đọc permission scope khai báo. Xác minh:

- App installation target.
- Organization/repository grants.
- Group inheritance.
- Token permissions thực tế.
- Webhook secret/config.
- API endpoints mà integration gọi.
- Quyền tạo workflow run hoặc thay đổi status.
- Khả năng đọc secret hoặc environment metadata.
- Quyền quản lý runner, branch rule hoặc deployment.

Nếu app có quyền write nhưng chỉ cần read/status, lập remediation để thu hẹp scope.

### Tích hợp không còn sử dụng

Kiểm tra last-used, event history, owner confirmation và dependency. Trước khi gỡ:

1. Xác định consumer và workflow.
2. Kiểm tra scheduled job hoặc webhook ít chạy.
3. Xác nhận owner.
4. Tạo change/communication.
5. Thu hồi permission hoặc disable installation.
6. Theo dõi lỗi downstream.
7. Xóa credential/webhook secret theo policy.
8. Cập nhật inventory và audit.

Không xóa integration chỉ vì không có event trong một khoảng ngắn nếu nó phục vụ disaster recovery hoặc tác vụ định kỳ.

## 8. Kiểm kê runner pool và runner instance

### Runner pool

Ghi:

- Pool/group ID và owner.
- Trust tier và allowed repository/workflow.
- Hosted/self-hosted status.
- OS/architecture và image digest.
- Ephemeral/persistent lifecycle.
- Network profile và egress.
- Host mount, privileged mode và runtime access.
- Identity/secret access.
- Cache/workspace policy.
- Concurrency, capacity và patch baseline.
- Last health check và last review.

### Runner instance

Ghi metadata theo từng instance:

- Runner ID/hostname hoặc cloud resource ID.
- Pool/group và image version.
- Job/run ID và repository/ref.
- Provisioned/start/end time.
- Principal/workload identity.
- Network profile.
- Patch/agent version.
- Ephemeral cleanup result.
- Incident/quarantine state.

Không cần giữ dữ liệu cá nhân hoặc nội dung workspace vượt nhu cầu. Inventory instance nên lưu metadata cần điều tra và lifecycle, không sao chép secret hoặc source nhạy cảm.

### Hosted và self-hosted runner

Hosted runner vẫn cần inventory về trust assumptions, image family, region, isolation, token scope và vendor assurance. Self-hosted runner cần thêm host owner, patching, network, admin access, hardening và destruction lifecycle.

Không mặc định hosted runner an toàn tuyệt đối hoặc self-hosted runner nguy hiểm tuyệt đối. Phân loại theo trust boundary, quyền, isolation và evidence.

### Ephemeral và persistent runner

Ephemeral runner giảm nguy cơ state residue giữa job nhưng cần xác minh:

- Instance thực sự bị hủy.
- Disk/workspace không được tái sử dụng.
- Credential hết hạn hoặc bị revoke.
- Cache external được quản lý riêng.
- Image provisioning được xác minh.
- Instance không còn registered sau job.

Persistent runner cần kiểm soát chặt hơn về cleanup, workspace isolation, patch, user access và job scheduling. Không đặt job chưa tin cậy và release job trên cùng runner state nếu không có isolation mạnh.

## 9. Kiểm kê cache, workspace và dependency path

### Cache là tài sản có trust context

Inventory cache gồm:

- Cache service/namespace.
- Owner và consumer workflow.
- Key format và restore prefix.
- Trust tier của producer/consumer.
- TTL và retention.
- Write/read permission.
- Integrity/provenance control.
- Last-used và access audit.

Cache được tạo bởi job chưa tin cậy không nên được tiêu thụ như dữ liệu đáng tin trong release build nếu không có kiểm tra integrity và namespace tách biệt.

### Workspace và persistent volume

Ghi:

- Workspace path/type và lifetime.
- Shared volume/mount.
- Job isolation.
- Cleanup policy.
- Access identity.
- Snapshot/backup.
- Data classification.
- Runner reuse condition.

Nếu workspace được tái sử dụng, cần test xác nhận job sau không đọc được file, socket, credential hoặc metadata của job trước.

### Dependency path

Inventory nguồn dependency:

- Public registry.
- Internal proxy/mirror.
- Git dependency.
- Container base image.
- Package cache.
- Vendor download endpoint.
- Build tool/plugin repository.

Ghi allowlist, TLS/trust configuration, checksum/signature policy, proxy identity, fallback source và audit. Một dependency proxy có thể trở thành trust anchor nếu mọi build tin tưởng nội dung nó trả về.

## 10. Đánh giá quyền và trust tier

### Tạo permission inventory

Với mỗi principal hoặc integration, lập ma trận:

| Principal | Subject/scope | Permission | Environment | Trust tier |
|---|---|---|---|---|
| Build identity | Candidate namespace | write candidate | Build | Trusted-build |
| Scan identity | Artifact digest | read artifact/write report | CI | Standard |
| Promotion identity | Approved digest | copy to release | Release | Trusted-release |
| Deploy identity | Approved resource set | apply update | Production | Production-control |
| GitOps identity | Declared namespace | reconcile | Production | Production-control |

Thay ví dụ bằng permission thực tế từ IAM/registry/deployment platform.

### Đánh giá quyền hiệu lực

Tổng hợp:

- Direct grant.
- Group/role inheritance.
- Organization policy.
- Resource policy.
- Token claims và audience.
- Environment protection.
- Conditional access.
- Temporary grant.
- Break-glass membership.

Permission inventory phải phản ánh effective access, không chỉ khai báo tại một file.

### Xếp hạng criticality

Có thể đánh giá theo:

- Privilege level.
- Resource scope.
- Cross-repository/tenant reach.
- Access to secret/signing/production.
- Ability to modify policy or audit.
- Runner trust tier.
- External exposure.
- Artifact integrity impact.
- Availability impact.
- Dependency centrality.

Một integration có quyền write vào hàng trăm repository hoặc một runner pool dùng chung có thể có criticality cao dù không trực tiếp deploy production.

## 11. Ownership, lifecycle và review

### Owner rõ ràng cho từng record

Mỗi item cần:

- Accountable owner.
- Technical/operator owner.
- Backup contact/role.
- Business purpose.
- Consumer.
- Review frequency.
- Remediation route.

Nếu item là shared service, ghi provider owner và consumer owner. Nếu vendor-managed, ghi internal service owner chịu trách nhiệm vendor relationship và evidence.

### Lifecycle state

Quy định trạng thái:

- Planned: đã được duyệt nhưng chưa triển khai.
- Active: đang được sử dụng.
- Suspended: tạm ngưng nhưng có thể phục hồi.
- Deprecated: không dùng cho workload mới.
- Retired: đã ngừng và quyền đã thu hồi.
- Unknown: trạng thái chưa xác minh.

Không chuyển sang retired chỉ vì owner nói không còn dùng; cần kiểm tra credential, integration, runner registration và downstream dependency.

### Review theo rủi ro

Gợi ý chu kỳ, tùy policy tổ chức:

- Critical identity, signing, production runner và deployment integration: review thường xuyên hơn.
- High privilege service account và organization app: ít nhất theo chu kỳ access review đã định.
- Standard runner/integration: review định kỳ theo owner.
- Low-risk metadata: kiểm tra khi có change hoặc discovery update.

Đặt chu kỳ theo risk, không dùng cùng một lịch cho mọi tài sản.

### Offboarding

Khi service, repository hoặc vendor integration ngừng hoạt động:

1. Xác nhận owner và consumer.
2. Inventory downstream dependency.
3. Dừng trigger hoặc workflow liên quan.
4. Thu hồi machine identity và credential.
5. Gỡ integration/webhook.
6. Xóa runner registration và resource theo policy.
7. Xóa hoặc archive cache/artifact theo retention.
8. Cập nhật registry/secret/IAM permission.
9. Xác minh không còn access path.
10. Đánh dấu retired và lưu evidence.

## 12. Continuous discovery và reconciliation

### Kết hợp discovery tự động với xác nhận của owner

Nguồn tự động có thể phát hiện repository, workflow, app installation, identity, runner, registry và cloud role. Owner xác nhận purpose, criticality, dependency và trạng thái nghiệp vụ.

Tách các field:

- Auto-discovered: ID, permissions, timestamps, resource links.
- Owner-attested: purpose, service owner, expected consumer.
- Derived: risk score, trust tier, blast radius.
- Verified: evidence đã được reviewer xác nhận.

Không cho owner ghi đè raw discovery evidence để che giấu cấu hình thực tế.

### Reconciliation giữa nhiều nguồn

Ví dụ:

- Repository khai báo workflow nhưng CI control plane không có run.
- CI control plane có runner group nhưng inventory không có owner.
- IAM có service account nhưng không có pipeline consumer.
- Secret manager có path được truy cập bởi principal không inventory.
- Registry có publisher nhưng không có build workflow liên kết.
- Deployment controller có permission production nhưng không có release path.
- Vendor app installation tồn tại nhưng contract/service owner đã kết thúc.

Mỗi mismatch cần trạng thái và owner xử lý. Không tự động xóa item chỉ vì một nguồn không trả về dữ liệu.

### Freshness và last-seen

Ghi timestamp cho:

- Last discovered.
- Last owner attestation.
- Last access review.
- Last used.
- Last configuration change.
- Last successful reconciliation.

Đặt freshness SLA theo criticality. Item quá hạn cần cảnh báo và có thể bị hạn chế quyền nếu policy quy định.

## 13. Phát hiện drift và tài sản ngoài inventory

### Drift là khác biệt giữa expected và actual

Các ví dụ:

- Workflow mới xuất hiện nhưng chưa có owner.
- Runner pool được tạo ngoài IaC/control plane.
- Service account nhận thêm role.
- Integration được cài ở organization mới.
- Registry ACL mở write cho group rộng.
- OIDC trust condition thêm wildcard.
- Runner chuyển từ ephemeral sang persistent.
- Job bắt đầu dùng secret chưa khai báo.
- Deployment path mới không qua gate.
- Audit retention bị giảm.

### Xử lý drift

1. Phát hiện và ghi source/evidence.
2. Xác định item và owner liên quan.
3. Đánh giá privilege, scope và blast radius.
4. Nếu nguy cơ cao, tạm ngừng hoặc thu hồi theo incident/change policy.
5. Xác minh drift là approved change hay unauthorized change.
6. Khôi phục baseline hoặc tạo change request hợp lệ.
7. Kiểm thử effective permission.
8. Cập nhật inventory và audit.
9. Thêm detection rule nếu drift chưa được phát hiện trước đó.

Không tự động revert mọi thay đổi vì có thể làm gián đoạn production. Với thay đổi đặc quyền không rõ nguồn, containment cần theo runbook và incident authority.

### Shadow pipeline

Shadow pipeline là workflow hoặc đường triển khai ngoài catalog chính, ví dụ script thủ công, scheduled job, GitOps repo phụ hoặc bot dùng API trực tiếp. Tìm bằng:

- Registry publisher activity không có build run.
- Cloud deployment event không có approval reference.
- New app installation/webhook.
- Service account mới hoặc token usage ngoài expected subject.
- Runner job không liên kết repository đã biết.
- Artifact mới không có provenance.
- Production change không có deployment record.

Mọi đường thực thi có thể thay đổi artifact hoặc production state cần được đưa vào inventory hoặc bị chặn.

## 14. Inventory trong incident response

### Dùng graph để xác định blast radius

Khi machine identity bị compromise, truy vấn:

- Repository/workflow/job đã sử dụng identity.
- Secret và resource identity có thể truy cập.
- Runner instance và network profile.
- Artifact được publish hoặc đọc.
- Registry namespace và consumer.
- Deployment environment và runtime workload.
- Các identity khác có cùng credential hoặc permission.

Khi runner bị compromise, tìm mọi job chạy trên instance/pool, cache/workspace dùng chung và token được cấp trong time window.

### Evidence và containment

Inventory nên cung cấp reference đến:

- Identity audit và token issuance.
- Runner lifecycle và job assignment.
- Integration permission snapshot.
- Registry activity và digest.
- Deployment history và runtime inventory.
- Owner/on-call và revocation runbook.

Không coi inventory là bằng chứng sự kiện đã xảy ra. Nó cho biết khả năng truy cập và quan hệ; log/audit xác định hoạt động thực tế.

### Sau incident

- Cập nhật trust tier và criticality nếu giả định cũ sai.
- Thêm asset/identity/integration bị bỏ sót.
- Ghi credential đã revoke/rotate.
- Đánh dấu runner/image bị quarantine.
- Cập nhật consumer và dependency.
- Thêm detection cho shadow pipeline.
- Giao owner và due date cho remediation.

## 15. Quản lý vendor và shared responsibility

### Vendor-managed runner hoặc integration

Ghi rõ:

- Vendor/operator chịu trách nhiệm phần nào.
- Tổ chức chịu trách nhiệm cấu hình và permission nào.
- Data flow và data residency.
- Tenant isolation và runner isolation.
- Identity/credential boundary.
- Log/evidence access.
- Patch/vulnerability response.
- Incident notification và escalation.
- Retention/deletion.
- Exit/offboarding process.

Không giả định rằng vendor quản lý runner thì tổ chức không cần biết runner nào chạy workflow hoặc identity nào được cấp.

### Assurance và evidence

Thu thập bằng chứng phù hợp:

- Security assessment/attestation.
- Configuration documentation.
- Access and audit reports.
- Incident notification commitment.
- Vulnerability/patch SLA.
- Subprocessor list.
- Data deletion/retention terms.
- Integration permission snapshot.

Đánh giá cả cấu hình nội bộ. Một dịch vụ có assurance tốt vẫn có thể bị cấp quyền quá rộng trong tenant.

### Offboarding vendor

Khi chấm dứt integration:

- Revoke app installation và OAuth grant.
- Rotate/revoke credential.
- Xóa webhook và trust relationship.
- Thu hồi runner registration.
- Export evidence cần retention.
- Xác minh dữ liệu được xóa theo thỏa thuận.
- Cập nhật inventory và owner.
- Kiểm tra không còn route/API access.

## 16. Governance, audit và metrics

### Audit record cho inventory

Lưu:

- Discovery source và collection time.
- Item ID/type và raw source reference.
- Owner attestation.
- Permission snapshot và scope.
- Configuration version/digest.
- Change/approval reference.
- Reconciliation result.
- Exception/risk acceptance.
- Reviewer và review date.
- Lifecycle transition và revocation evidence.

Audit phải cho biết item xuất hiện từ đâu, ai xác nhận, ai thay đổi và khi nào.

### Metrics về coverage và quality

Theo dõi:

- Tỷ lệ repository có owner và workflow inventory.
- Tỷ lệ machine identity có owner, purpose và expiry.
- Tỷ lệ integration có scope và last-used.
- Tỷ lệ runner pool có trust tier, image digest và owner.
- Tỷ lệ privileged identity được access review.
- Số orphaned/unknown assets.
- Số quyền dư và credential không expiry.
- Tỷ lệ item quá hạn freshness.
- Số shadow pipeline được phát hiện.
- Thời gian từ discovery đến owner assignment.
- Thời gian từ drift alert đến remediation.
- Tỷ lệ retired item đã revoke toàn bộ access.

Không chỉ đo số lượng item đã thu thập. Đo cả độ chính xác, freshness, relationship coverage và bằng chứng quyền hiệu lực.

### Review governance

Review inventory khi:

- Thêm repository, workflow hoặc runner pool.
- Thêm integration hoặc vendor.
- Thay đổi identity federation hoặc role.
- Thay đổi registry, cache hoặc signing service.
- Mở deployment path mới.
- Có incident hoặc near miss.
- Reorganization hoặc service ownership change.
- Access review phát hiện principal không rõ owner.

## 17. Ví dụ: kiểm kê một đường phát hành service

Giả sử service A có source repository, workflow build, reusable release workflow, hosted runner cho test và self-hosted ephemeral runner cho release. Build job dùng workload identity đọc dependency proxy; publisher ghi candidate; scanner và verifier đánh giá digest; promotion service chuyển artifact vào release registry; GitOps controller triển khai vào production.

Inventory nên có các record:

| Record | Owner | Scope/permission | Evidence |
|---|---|---|---|
| Source repository | Service owner | Source, workflow và branch policy | Repository settings snapshot |
| Build workflow | Development | Read source, create candidate | Workflow revision/run history |
| Reusable release workflow | Platform | Trusted release orchestration | Pinned revision and review |
| Test runner pool | Platform | Untrusted/test workloads | Image and isolation report |
| Release runner pool | Platform | Trusted release job only | Runner config and assignment |
| Build identity | Platform/IAM owner | Read dependency, write candidate | Effective permission snapshot |
| Scanner identity | Security/platform owner | Read artifact, write report | Scan service audit |
| Promotion identity | Release platform owner | Copy approved digest | Registry policy and audit |
| GitOps identity | Operations/platform owner | Reconcile scoped production resources | Role binding and sync history |
| Registry integration | Platform owner | Scoped package access | App installation and ACL |
| Production deployment | Operations owner | Apply approved manifest | Approval and deployment record |

Quan hệ cần thể hiện rằng build identity không thể deploy production; scanner identity không thể sửa artifact; promotion identity không thể thay registry ACL; GitOps identity chỉ reconcile namespace được phép. Nếu một quyền vượt scope, inventory tạo finding để owner xử lý.

### Kiểm tra coverage

- Mỗi workflow có repository owner và trigger.
- Mỗi job có runner class và identity.
- Mỗi machine identity có purpose, owner và effective permission.
- Mỗi integration có permission scope và last-used.
- Mỗi artifact có producer, digest và consumer.
- Mỗi deployment path có controller, target và approval/gate.
- Mỗi runner pool có trust tier, image digest và lifecycle.
- Mỗi shared service có provider owner và consumer list.

## 18. Mẫu inventory và relationship register

### Mẫu machine identity

~~~yaml
machine_identity:
  id: "ci-service-a-build"
  provider: "workload-identity"
  type: "oidc"
  owner_team: "service-a"
  platform_owner: "identity-platform"
  purpose: "Build candidate artifact"
  trust:
    issuer: "https://issuer.example"
    subject: "repo:org/service-a:ref:refs/heads/main"
    audience: "artifact-registry"
  permissions:
    - resource: "candidate/service-a"
      actions: ["read", "write"]
  consumers:
    - "workflow/service-a/build"
  credential:
    mode: "short-lived"
    max_ttl: "15m"
  lifecycle:
    state: "active"
    last_used_at: "2026-12-14T10:00:00Z"
    review_due_at: "2027-01-14T00:00:00Z"
  evidence_refs:
    - "iam-effective-access"
    - "token-issuance-audit"
~~~

### Mẫu integration

~~~yaml
integration:
  id: "scm-ci-app-service-a"
  vendor: "ci-platform"
  app_installation_id: "installation-ref"
  owner_team: "ci-platform"
  business_purpose: "Trigger and report CI workflows"
  scope:
    organization: "example-org"
    repositories:
      - "service-a"
  permissions:
    - "repository:read"
    - "checks:write"
  credential_ref: "secret-manager://integration/scm-ci"
  lifecycle:
    state: "active"
    last_used_at: "2026-12-14T10:00:00Z"
    review_due_at: "2027-01-14T00:00:00Z"
  evidence_refs:
    - "app-installation-snapshot"
    - "permission-review"
~~~

### Mẫu runner pool

~~~yaml
runner_pool:
  id: "runner-prod-release"
  owner_team: "ci-platform"
  trust_tier: "trusted-release"
  execution:
    hosted: false
    ephemeral: true
    image_digest: "sha256:..."
    os_arch: "linux-amd64"
    network_profile: "release-egress"
  allowed_workloads:
    repositories:
      - "service-a"
    workflows:
      - "release"
  permissions:
    secrets: "brokered-short-lived"
    registry: ["candidate:read", "release:write"]
    production: "none"
  lifecycle:
    state: "active"
    last_patch_at: "2026-12-01T00:00:00Z"
    last_review_at: "2026-12-10T00:00:00Z"
  evidence_refs:
    - "runner-hardening-report"
    - "ephemeral-cleanup-test"
~~~

### Mẫu relationship

~~~yaml
relationship:
  from_id: "workflow-service-a-release"
  relation: "runs_on"
  to_id: "runner-prod-release"
  scope:
    repository: "service-a"
    environment: "release"
  permissions_used:
    - "candidate:read"
    - "release:write"
  evidence_ref: "ci-run-assignment"
  observed_at: "2026-12-14T10:00:00Z"
~~~

Các mẫu là cấu trúc minh họa. Tổ chức cần chuẩn hóa schema, validate reference và kiểm soát quyền đọc inventory. Không lưu secret value, token hoặc private key.

## 19. Kiểm thử độ đầy đủ và chính xác của inventory

### Kiểm thử discovery

| Tình huống | Kết quả mong đợi |
|---|---|
| Tạo repository mới có workflow | Inventory phát hiện repository/workflow và owner còn thiếu |
| Tạo scheduled workflow không có run gần đây | Vẫn được phát hiện từ control plane |
| Thêm reusable workflow reference | Quan hệ dependency được cập nhật |
| Cấp role mới cho machine identity | Effective permission snapshot thay đổi |
| Cài integration ở repository mới | Scope và owner được cập nhật |
| Tạo runner instance ngoài pool chuẩn | Drift alert được phát ra |
| Runner ephemeral không bị hủy | Lifecycle finding được mở |
| Secret được truy cập bởi principal lạ | Access event liên kết với inventory |
| Registry có publisher không liên kết build | Orphan publisher finding |
| Deployment event không có approval reference | Shadow deployment finding |
| Owner team bị xóa/đổi tên | Ownership record chuyển sang cần xác minh |
| Credential hết hạn nhưng integration vẫn hoạt động | Lifecycle mismatch được cảnh báo |
| Integration không còn dùng nhưng vẫn có write | Review/revoke action được mở |
| Runner chuyển sang persistent | Trust tier và risk assessment được đánh giá lại |
| Cache được dùng chéo trust tier | Policy/test phát hiện consumer không hợp lệ |

### Kiểm tra quan hệ và blast radius

- Truy vấn repository có thể dùng một machine identity.
- Truy vấn tất cả job có thể chạy trên runner pool.
- Truy vấn integration có quyền write/delete.
- Truy vấn artifact không có producer/provenance.
- Truy vấn deployment không có gate/approval.
- Truy vấn identity có thể truy cập secret hoặc signing.
- Truy vấn service dùng chung runner/cache/registry.
- Truy vấn tài sản critical không có owner hoặc backup.

### Tiêu chí chấp nhận

- Pipeline, workflow và job được inventory từ source control và CI control plane.
- Machine identity có owner, purpose, scope và effective permission.
- Integration có installation scope, permission, last-used và offboarding owner.
- Runner pool/instance có trust tier, image, lifecycle, network và job relation.
- Artifact và deployment được liên kết với producer, digest, gate và consumer.
- Secret chỉ được ghi bằng reference/metadata, không có value.
- Relationship graph cho phép truy vấn blast radius.
- Discovery có timestamp, source và confidence.
- Drift và shadow pipeline được phát hiện, gán owner và theo dõi.
- Access review và lifecycle review có evidence.
- Retired item đã thu hồi identity, integration và permission.
- Negative tests chứng minh inventory phát hiện item mới, quyền mới và đường deploy ngoài catalog.

## 20. Checklist vận hành inventory

- [ ] Phạm vi bao gồm source, pipeline, workflow, job và trigger.
- [ ] Reusable workflow, action, plugin và external integration được ghi nhận.
- [ ] Machine identity có ID, owner, purpose, issuer/subject/audience và permission.
- [ ] Credential chỉ có reference, TTL, expiry và last-used metadata.
- [ ] Integration có app installation ID, permission scope, consumer và vendor owner.
- [ ] Runner pool và instance có trust tier, image digest, network và lifecycle.
- [ ] Hosted/self-hosted và ephemeral/persistent được phân loại.
- [ ] Cache, workspace và dependency source có owner và trust context.
- [ ] Registry có publisher/puller/admin scope và immutability policy.
- [ ] Signing, scanner, verifier, policy engine và deployment controller được inventory.
- [ ] Effective permission được đối chiếu từ IAM và resource policy.
- [ ] Quan hệ producer-consumer và dependency được lưu thành graph.
- [ ] Mỗi record có source of truth, last-seen và review date.
- [ ] Owner attestation không ghi đè raw discovery evidence.
- [ ] Orphan identity, integration và runner được phát hiện.
- [ ] Drift và shadow pipeline có alert, owner và remediation.
- [ ] Offboarding thu hồi credential, app grant, runner registration và access.
- [ ] Vendor/shared responsibility có evidence và exit plan.
- [ ] Incident response có thể dùng inventory để xác định blast radius.
- [ ] Metrics đo coverage, freshness, ownership và remediation.
- [ ] Đã chạy test discovery, permission drift, orphan và alternate deploy path.

Kiểm kê pipeline, tài khoản máy, tích hợp và máy chạy tạo ra bức tranh có thể kiểm chứng về cách phần mềm được build và triển khai. Inventory cần liên kết tài sản với owner, purpose, effective permission, trust tier, lifecycle và quan hệ phụ thuộc; discovery tự động cần được đối chiếu với xác nhận của owner và evidence từ control plane. Khi dữ liệu được cập nhật liên tục, drift được phát hiện, identity/integration không còn cần thiết được thu hồi và mọi đường phát hành đều có mặt trong catalog, tổ chức có thể đánh giá blast radius, thực thi least privilege và phản ứng sự cố chính xác hơn.
