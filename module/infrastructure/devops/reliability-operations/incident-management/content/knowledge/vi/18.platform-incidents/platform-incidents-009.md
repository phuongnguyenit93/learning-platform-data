# Xử lý khi nền tảng CI/CD hoặc hệ thống quản trị cũng bị ảnh hưởng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện CI/CD, Git hosting, artifact registry, runners, secret manager, IaC state, change management, CMDB, observability và incident tooling như các phụ thuộc vận hành quan trọng.
- Phân biệt sự cố làm mất khả năng quản trị/triển khai với sự cố trực tiếp làm hỏng dịch vụ production; đánh giá hai loại tác động riêng biệt và mối liên hệ giữa chúng.
- Lập dependency map cho đường đi từ source code tới artifact, approval, deployment và runtime; xác định failure domain, shared dependency và điểm bootstrap.
- Tổ chức Incident Command khi chính kênh chat, paging, ticket, Git, dashboard hoặc pipeline đang lỗi; duy trì kênh dự phòng và nguồn sự thật.
- Áp dụng deployment freeze có phạm vi, bảo vệ production đang ổn định, dừng rollout rủi ro và xử lý deployment đang ở trạng thái không xác định.
- Chọn emergency change path có kiểm soát khi CI/CD không dùng được; giữ nguyên approval, identity, audit, artifact integrity, segregation of duties và rollback.
- Phân biệt pipeline outage với dấu hiệu supply-chain compromise, runner compromise, credential exposure hoặc artifact tampering.
- Khôi phục CI/CD theo thứ tự an toàn: identity, source, runner, dependency, artifact, policy, approval, deployment và observability.
- Xác minh deployment bằng artifact digest/provenance, runtime state và business transaction; tránh rebuild hoặc retry mù khi trạng thái chưa rõ.
- Lập runbook, diễn tập, truyền thông và postmortem không đổ lỗi để tăng khả năng ứng phó khi nền tảng quản trị cũng bị ảnh hưởng.

Bài thuộc chương **Sự cố nền tảng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. CI/CD và các hệ thống quản trị thường được xem là công cụ hỗ trợ, nhưng chúng là một phần của năng lực vận hành: nếu Git, pipeline, artifact, secrets, approvals hoặc paging cùng lỗi, đội có thể mất khả năng thay đổi production đúng cách ngay cả khi dịch vụ hiện tại vẫn đang phục vụ.

> **Nguyên tắc:** Pipeline xanh không chứng minh production khỏe; pipeline đỏ không chứng minh production đang outage. Khi CI/CD hoặc hệ thống quản trị gặp sự cố, hãy trả lời riêng ba câu hỏi: **dịch vụ người dùng hiện ra sao, khả năng điều khiển/khôi phục production còn gì, và chuỗi cung ứng phần mềm có còn đáng tin không**. Chỉ dùng emergency path khi có authority, bằng chứng, người thực hiện, audit và tiêu chí dừng rõ ràng.

## 1. Phạm vi sự cố của nền tảng CI/CD và hệ thống quản trị

### 1.1. CI/CD là một chuỗi năng lực

CI/CD không chỉ là một pipeline. Một đường triển khai thường phụ thuộc vào:

- Source control và Git hosting.
- Pull request, branch protection, code review và approval.
- CI orchestration, scheduler và pipeline metadata.
- Build runners, agents, ephemeral workers và container runtime.
- Dependency proxy, package manager và external registries.
- Artifact registry, image registry, package repository và storage.
- Signing service, key management, provenance và attestation.
- Secret manager, workload identity, OIDC federation và credentials.
- Deployment controller, GitOps reconciler, release manager và feature flags.
- Infrastructure as Code (IaC), state backend, lock và provider APIs.
- Change management, ticketing, CMDB và audit records.
- Monitoring, alerting, paging, chat, incident bridge và documentation.

Một mắt xích lỗi có thể chặn release nhưng không ảnh hưởng request đang chạy. Một credential hoặc artifact bị compromise có thể khiến pipeline vẫn xanh nhưng tạo ra deployment không đáng tin.

### 1.2. Hệ thống quản trị rộng hơn CI/CD

Các hệ thống quản trị có thể gồm:

- Cloud management console/API.
- Kubernetes control plane và cluster management.
- Identity provider, SSO, MFA, directory và privileged access.
- DNS, global traffic manager và certificate management.
- Secrets/KMS/PKI.
- CMDB, service catalog, inventory và access request.
- Change approval, incident management, ticketing và knowledge base.
- Observability control plane và alert routing.

Không gộp mọi lỗi này thành “CI/CD down”. Hãy mô tả **dịch vụ cụ thể, chức năng mất, failure domain và khả năng thay thế**.

### 1.3. Các câu hỏi phân loại ban đầu

| Câu hỏi | Ví dụ |
| --- | --- |
| Build có chạy được không? | Runner không lấy được source hoặc dependency |
| Artifact có đáng tin không? | Image digest thay đổi, signing service lỗi |
| Có thể approve/release không? | PR approval hoặc change system không truy cập được |
| Có thể deploy không? | GitOps controller hoặc deployment API lỗi |
| Có thể quan sát production không? | Dashboard/paging bị gián đoạn |
| Production có đang phục vụ không? | Synthetic và user SLI còn tốt hay đang suy giảm? |
| Có thể khôi phục nền tảng quản trị không? | Bootstrap path, identity, secrets và backup còn dùng được? |
| Có dấu hiệu compromise không? | Runner có hành vi lạ, credential bị lộ, artifact không xác minh được |

## 2. Phân biệt management-plane impact và production impact

### 2.1. Management plane lỗi, production data plane còn phục vụ

Ví dụ:

- Git hosting không truy cập được nhưng workload hiện hữu vẫn trả request.
- CI scheduler lỗi, không tạo được build mới; production service không đổi.
- Artifact registry lỗi, image đã cache trên node vẫn chạy.
- Change management/SSO lỗi, operator không thể xin quyền hoặc phê duyệt change.
- GitOps control plane mất kết nối; workload tiếp tục chạy cấu hình cuối cùng đã reconcile.
- Dashboard/paging lỗi trong khi service có thể đang khỏe hoặc đang lỗi mà đội chưa nhìn thấy.

Đây là incident về **operability/recovery capability**. Severity phụ thuộc criticality, thời gian kéo dài, headroom, lịch release, security exposure và khả năng xử lý sự cố production khác.

### 2.2. Management plane khỏe, production bị lỗi

Ví dụ:

- Pipeline deploy thành công nhưng application trả 5xx.
- GitOps reconciler hoạt động nhưng manifest mới gây crash loop.
- Kubernetes API và deployment controller khỏe nhưng database/network data path lỗi.
- Change ticket được approve nhưng rollout làm mất capacity.
- Monitoring xanh ở control dashboard nhưng business transaction thất bại.

Control plane khỏe không làm giảm customer impact. Incident cần được điều phối theo service impact.

### 2.3. Cả management plane và production cùng lỗi

Ví dụ:

- IAM/SSO chung lỗi khiến operator không truy cập được và workload không refresh token.
- DNS hoặc network backbone lỗi làm hỏng cả Git/registry lẫn public service.
- KMS/PKI lỗi làm pipeline không lấy được key và workload không giải mã secret.
- Region outage ảnh hưởng management API, runner fleet, artifact storage và production resources.
- Supply-chain compromise làm pipeline, signing identity và deployed workload cùng mất độ tin cậy.

Khi hai lớp cùng lỗi, phải xác định shared dependency và dùng telemetry độc lập. Không mặc định management plane là nguyên nhân của production outage chỉ vì hai hiện tượng xảy ra cùng lúc.

### 2.4. Ma trận phân loại

| Production service | CI/CD/management | Đánh giá ban đầu |
| --- | --- | --- |
| Khỏe | Khỏe | Bình thường |
| Khỏe | Lỗi | Degraded operability; đánh giá recovery risk và release dependency |
| Lỗi | Khỏe | User-facing incident; dùng management plane nếu đáng tin để mitigate |
| Lỗi | Lỗi | Incident phức hợp; IC, kênh dự phòng và nguồn quan sát độc lập |
| Chưa biết | Lỗi observability | Ghi unknown/unobservable; không kết luận healthy |

## 3. Các dạng sự cố cần phân biệt

### 3.1. Availability outage

Nền tảng không truy cập được hoặc không thực hiện được chức năng:

- Git clone/fetch/push hoặc PR API timeout.
- Pipeline không được schedule hoặc queue tăng.
- Runner không register/claim job.
- Registry không pull/push được.
- Secret manager không cấp secret.
- Deployment controller không reconcile.
- Ticket/approval/paging không gửi hoặc nhận ACK.

### 3.2. Performance degradation

Hệ thống còn hoạt động nhưng chậm hoặc không ổn định:

- Build queue và wait time tăng.
- Dependency proxy chậm, timeout hoặc rate-limit.
- Artifact upload/download latency cao.
- Approval hoặc API response chậm.
- GitOps reconciliation lag.
- Runner saturation và job retry tăng.

### 3.3. Integrity failure

Hệ thống phản hồi thành công nhưng nội dung/trạng thái sai:

- Artifact digest không khớp.
- Pipeline lấy dependency không đúng version.
- IaC state stale hoặc lock không phản ánh operation đang chạy.
- Deployment target sai cluster/account/region.
- Approval metadata không khớp commit/artifact được deploy.
- GitOps source revision khác revision được operator kỳ vọng.

### 3.4. Security compromise

Có khả năng mất tính tin cậy:

- Runner bị truy cập trái phép hoặc chạy code ngoài dự kiến.
- CI token, deploy key, cloud credential hoặc signing key bị lộ.
- Pipeline definition bị sửa để thêm bước độc hại.
- Artifact/image bị thay thế hoặc provenance không hợp lệ.
- Dependency/package bị compromise.
- Protected branch, approval hoặc audit log bị bypass.
- Self-hosted runner dùng chung workspace/cache giữa trust boundary không phù hợp.

### 3.5. Management/operational lockout

Đội vận hành mất khả năng truy cập hoặc phê duyệt:

- SSO/MFA/identity provider lỗi.
- Privileged access management không cấp session.
- Change approval hoặc ticketing không truy cập được.
- Cloud console/API hoặc Kubernetes control plane lỗi.
- Incident bridge/chat/paging không hoạt động.
- Runbook và service catalog chỉ nằm trong hệ thống đang lỗi.

Availability outage, integrity failure và compromise cần cách xử lý khác nhau. Khi có dấu hiệu integrity/security, không dùng quy trình “khôi phục nhanh” của availability outage để bỏ qua xác minh trust.

## 4. Bản đồ chuỗi cung ứng từ source tới production

~~~mermaid
flowchart LR
    S["Source repository"] --> R["Review and approval"]
    R --> C["CI orchestration"]
    C --> W["Build runner"]
    W --> D["Dependencies"]
    D --> A["Artifact / image registry"]
    A --> G["Signing and provenance"]
    G --> P["Policy and release approval"]
    P --> CD["CD / GitOps controller"]
    CD --> T["Target infrastructure"]
    T --> X["Production workload"]
    X --> O["Observability and feedback"]
~~~

### 4.1. Các trust boundary

- Developer workstation → source repository.
- Repository → CI orchestration.
- CI control plane → runner.
- Runner → dependency/package sources.
- Runner → artifact registry.
- Signing identity → artifact/provenance.
- Release approval → deployment controller.
- Deployment controller → cloud/Kubernetes target.
- Workload → runtime secrets/identity.
- Production → telemetry/paging.

Mỗi boundary cần xác định danh tính, quyền, credential lifetime, audit, network path và owner. Một pipeline chạy thành công không chứng minh mọi boundary đều an toàn.

### 4.2. Dependency map cần có

| Thành phần | Chức năng | Owner | Failure domain | Fallback đã kiểm chứng? |
| --- | --- | --- | --- | --- |
| Git hosting | Source và review | SCM team | SaaS/region/tenant | ... |
| CI scheduler | Job orchestration | DevOps | ... | ... |
| Runner fleet | Build/test | Platform | ... | ... |
| Dependency proxy | Package fetch | Platform/Security | ... | ... |
| Artifact registry | Store immutable artifacts | Platform | ... | ... |
| Signing service | Sign/attest | Security | ... | ... |
| Secret manager | Credentials | Security/Platform | ... | ... |
| CD/GitOps | Deploy/reconcile | Platform | ... | ... |
| IaC state | Infra ownership | Infra | ... | ... |
| Change system | Approval/audit | Change owner | ... | ... |
| Paging/bridge | Incident coordination | SRE/IT | ... | ... |

Không ghi fallback là “có” nếu chưa từng thử trong môi trường cô lập hoặc tabletop có bằng chứng.

## 5. Đánh giá impact theo dịch vụ và khả năng vận hành

### 5.1. Customer impact

Đo bằng:

- User-facing SLI/SLO: success rate, latency, availability.
- Critical business journeys và transaction.
- Số tenant, region, product, customer cohort bị ảnh hưởng.
- Error budget và thời gian outage.
- Dữ liệu, integrity, privacy hoặc security impact.

### 5.2. Operational risk

Đánh giá:

- Có thể rollback deployment hiện tại không?
- Có thể deploy security fix hoặc critical hotfix không?
- Có thể scale/repair production nếu node/zone khác lỗi không?
- Có thể truy cập cloud/Kubernetes/DB bằng đường hỗ trợ được duyệt không?
- Có thể rotate secret/certificate nếu cần không?
- Có thể phát hiện và page responder khi production có incident mới không?
- Có thể tái tạo artifact từ source tin cậy không?
- Có đủ artifact đã build và được xác minh cho release khẩn cấp không?

### 5.3. Business timing

CI/CD outage có mức độ khác nhau tùy thời điểm:

- Trong giờ bình thường khi production ổn định.
- Trong đợt release/launch đã lên lịch.
- Khi đang xử lý production Sev1 và cần hotfix.
- Trong security incident cần rotate credential hoặc deploy mitigation.
- Khi chứng thư/secret sắp hết hạn.
- Khi có compliance window, financial close hoặc regulatory deadline.

Không nâng severity chỉ vì pipeline queue dài nếu không có business/recovery risk tương ứng. Cũng không hạ severity nếu hệ thống mất khả năng triển khai bản vá bảo mật trong thời hạn bắt buộc.

## 6. Deployment freeze và bảo vệ production

### 6.1. Khi nào nên freeze?

Cân nhắc freeze khi:

- Không thể xác minh source revision, artifact hoặc approval.
- Deployment controller đang ở trạng thái không xác định.
- Runner/signing/registry có dấu hiệu compromise.
- Change approval/audit không khả dụng và chưa có emergency path được duyệt.
- Production đang ổn định nhưng nền tảng deploy có thể tạo thay đổi không kiểm soát.
- Một rollout đang gây lỗi và cần ngăn mở rộng blast radius.

Freeze có phạm vi: một service, một environment, một region, một pipeline, một loại artifact hoặc toàn bộ production. IC phối hợp với release/change authority để xác định scope và expiry/review time.

### 6.2. Freeze không có nghĩa bỏ qua incident response

Trong thời gian freeze, vẫn cần:

- Rollback hoặc mitigation nếu deployment hiện tại gây outage.
- Security response nếu có credential compromise.
- Certificate/secret rotation nếu risk yêu cầu.
- Emergency change theo đường được phê duyệt.
- Critical data repair theo authority.
- Khôi phục khả năng quan sát và paging.

### 6.3. Ghi freeze rõ ràng

Một freeze record nên có:

- Incident/change ID và lý do.
- Scope cụ thể: service/environment/region/pipeline.
- Người ra quyết định và approver.
- Thời điểm bắt đầu, thời điểm review/expiry.
- Những loại change vẫn được phép.
- Emergency path và người có quyền mở ngoại lệ.
- Điều kiện gỡ freeze và kiểm tra sau gỡ.

Không để freeze vô thời hạn hoặc để từng đội tự suy diễn phạm vi.

## 7. Điều tra Git hosting và source control

### 7.1. Triệu chứng

- Git clone/fetch/push timeout hoặc HTTP 5xx.
- PR UI/API không tải hoặc approval không ghi nhận.
- Webhook tới CI không giao được.
- Branch protection hoặc permission check lỗi.
- Audit log chậm hoặc không truy cập.
- Git provider báo sự cố SaaS/region/tenant.

### 7.2. Phân biệt client, provider và identity

Kiểm tra:

- Vantage point khác nhau có cùng lỗi không?
- SSH và HTTPS có khác nhau không?
- DNS, TLS, route và proxy có ổn không?
- SSO/token còn hiệu lực và scope đúng không?
- Provider status có incident theo đúng service/region không?
- Webhook delivery/retry queue có backlog không?
- Git repository có read-only mode hoặc replication lag không?

Không chia sẻ personal access token, SSH private key hoặc cookie trong ticket/chat.

### 7.3. Bằng chứng cần lưu

- Repository/project và operation type.
- Timestamp UTC, client region/network.
- HTTP/SSH status/error class, request/correlation ID.
- Provider status và webhook delivery state.
- Commit SHA và branch/ref liên quan.
- Approval/audit state nếu truy cập được.
- Những pipeline/release bị ảnh hưởng.

Không tự chuyển source sang mirror không được quản lý chỉ vì Git provider chính lỗi. Mirror phải có access control, provenance và freshness được xác minh.

## 8. Điều tra CI orchestration và runner fleet

### 8.1. CI scheduler/orchestrator

Quan sát:

- Pipeline queue depth và oldest job age.
- Job scheduling/dispatch failures.
- Runner registration và heartbeat.
- Concurrency quota, rate limit và organization/project limits.
- Webhook delivery, retry và duplicate trigger.
- Pipeline definition/version và policy evaluation.
- Orchestrator database/metadata health.

### 8.2. Runner

Runner có thể là SaaS-hosted, self-hosted, ephemeral hoặc long-lived. Kiểm tra:

- Runner health, version, capacity và registration.
- Network tới source, dependency proxy, artifact registry và secrets.
- Disk/workspace/cache saturation.
- Image/base image và runtime.
- Permission, isolation và trust level của job.
- Job timeout/retry và cancellation behavior.
- Runner lifecycle: có thể đã chạy job dù UI báo timeout không?

### 8.3. Runner security

Nếu nghi compromise:

- Ngừng nhận job mới trên runner/cohort bị nghi ngờ theo quy trình.
- Cô lập runner bằng phương thức được Security/Platform phê duyệt.
- Giữ logs, instance metadata và job IDs làm evidence.
- Xác định credential nào runner có thể truy cập.
- Rotate/revoke token theo scope và thứ tự.
- Kiểm tra artifact, cache và workspace có thể bị sửa.
- Không tái sử dụng image/cache nghi compromise cho build mới.

Không xóa runner ngay nếu cần bảo toàn evidence. Việc isolate và preserve phải theo incident/security authority.

## 9. Dependency và package registry

### 9.1. Availability và integrity

Registry/proxy lỗi có thể làm build fail do không tải được package. Tuy nhiên cache hoặc mirror stale cũng có thể trả package sai hoặc version không như dự kiến.

Phân biệt:

- Registry unreachable.
- Authentication/rate-limit/quota.
- Package missing/yanked.
- Metadata stale.
- Digest/checksum mismatch.
- Dependency confusion hoặc namespace collision.
- Package bị compromise hoặc bị thay thế.
- Lockfile không pin version/digest.

### 9.2. Mitigation an toàn

- Dùng dependency proxy/mirror đã được quản lý và kiểm chứng.
- Tôn trọng lockfile và checksum đã commit.
- Không bỏ checksum/signature verification để build chạy.
- Không lấy package từ nguồn cá nhân hoặc URL ngẫu nhiên.
- Không cập nhật dependency hàng loạt trong incident chỉ để vượt lỗi registry.
- Nếu dùng cache offline, xác minh digest, provenance và nguồn tạo cache.
- Ghi rõ version/package nào được dùng và phạm vi build.

### 9.3. Build reproducibility

Build reproducible cần source revision, toolchain, dependency versions, build config và môi trường xác định. Khi pipeline chính lỗi, build trên laptop hoặc runner tạm có thể khác môi trường, thiếu provenance hoặc chứa secret. Chỉ dùng phương án thay thế nếu có quy trình đã phê duyệt, isolation và evidence tương đương.

## 10. Artifact registry và image registry

### 10.1. Các loại lỗi

- Push/pull timeout hoặc 5xx.
- Quota/storage full.
- Token/credential hết hạn.
- Manifest/index không truy cập được.
- Image tag bị overwrite hoặc trỏ sai digest.
- Replication giữa region lag.
- Garbage collection xóa artifact cần rollback.
- Registry control API lỗi nhưng data endpoint còn phục vụ.
- Registry data path lỗi trong khi portal quản trị vẫn xanh.

### 10.2. Tag và digest

Tag có thể thay đổi; digest định danh nội dung bất biến theo registry semantics. Khi release/rollback:

- Ghi image/package digest, không chỉ tag.
- Xác minh digest từ nguồn được tin cậy.
- Đảm bảo target region có thể pull đúng digest.
- Kiểm tra signature/attestation/provenance theo policy.
- Giữ artifact rollback đã biết tốt trong retention window.
- Không rebuild chỉ để tạo lại một tag nếu artifact gốc vẫn có thể xác minh.

### 10.3. Artifact replication

Artifact có thể được replicate giữa region. Kiểm tra:

- Replication state và lag.
- Digest source/target có khớp.
- Signature/attestation có được giữ.
- Access policy và pull credential.
- Retention/lifecycle policy.
- Registry endpoint mà runner/runtime thực sự dùng.

Không mở traffic tới workload mới nếu image ở target chỉ có cùng tag nhưng digest chưa được xác minh.

## 11. Signing, provenance và software supply chain

### 11.1. Những bằng chứng cần có

Tùy nền tảng, có thể cần:

- Source commit SHA và protected branch state.
- Build run ID, builder identity và runner provenance.
- Artifact digest.
- Signature và certificate/key identity.
- Attestation về build inputs, toolchain và workflow.
- SBOM và vulnerability/policy result.
- Approval gắn với đúng artifact digest.
- Deployment record gắn với đúng target/environment.

### 11.2. Signing service outage

Nếu signing service không hoạt động:

- Không tự bỏ signature verification để tiếp tục release.
- Xác định artifact hiện có đã được sign/attest trước đó chưa.
- Kiểm tra signing key/HSM/KMS status và rotation.
- Dùng offline/backup signing path chỉ khi có policy, custody, dual control và audit.
- Nếu không có đường ký tin cậy, freeze release liên quan và đánh giá degraded mode.

### 11.3. Dấu hiệu compromise

- Signature không xác minh hoặc issuer bất thường.
- Provenance không khớp builder/workflow.
- Artifact digest thay đổi ngoài release record.
- Workflow file bị sửa ngoài approval.
- Runner tạo network/process bất thường.
- Key/signing identity được dùng từ vị trí hoặc thời điểm lạ.
- SBOM/dependency khác với build được phê duyệt.

Khi nghi compromise, xử lý như security incident. Khôi phục availability không đủ; phải khôi phục trust chain và xác định artifact/workload nào bị ảnh hưởng.

## 12. Secret manager, identity và credential

### 12.1. Failure mode

- SSO/IdP/MFA outage khiến operator không đăng nhập.
- OIDC federation giữa CI và cloud lỗi.
- Secret manager không truy cập được hoặc throttled.
- Runner credential hết hạn.
- Workload identity mapping sai.
- KMS key access/unwrap fail.
- Token rotation không tới runner/deployment controller.
- Audit/access policy bị thay đổi bất thường.

### 12.2. Nguyên tắc

- Không lưu credential dài hạn trong repository, build log hoặc artifact.
- Ưu tiên short-lived token và workload identity.
- Scope credential theo repo/project/environment.
- Tách build identity khỏi deploy identity và production runtime identity.
- Có revoke/rotate plan và inventory owner.
- Không dùng tài khoản cá nhân làm fallback production mặc định.
- Break-glass credential phải được bảo vệ, kiểm kê, audit và test theo policy.

### 12.3. Khi credential có thể bị lộ

- Gọi Security/IAM authority.
- Xác định token/key nào, scope nào, thời điểm nào và runner/job nào truy cập.
- Revoke/rotate theo dependency order để tránh lockout toàn hệ thống.
- Kiểm tra audit logs và API usage.
- Xác minh credential cũ không còn được chấp nhận.
- Kiểm tra deployment, artifact và workload có thể đã dùng credential bị lộ.
- Không chỉ xóa secret khỏi log; bản sao có thể đã được lưu ở nơi khác.

## 13. GitOps và deployment controller

### 13.1. GitOps control plane

GitOps controller thường watch source repository và reconcile desired state với cluster. Nếu controller hoặc source unavailable:

- Workload hiện hữu có thể tiếp tục chạy.
- Không thể áp dụng manifest mới.
- Drift có thể tăng.
- Secret/config/certificate rotation có thể bị chậm.
- Controller có thể tiếp tục retry và queue backlog.
- Một số controller có thể tự prune hoặc apply khi kết nối trở lại.

### 13.2. Kiểm tra

- Source revision/commit SHA.
- Controller health, reconcile status và queue.
- Last applied revision và desired revision.
- Sync errors, diff, drift và prune status.
- Target cluster/context/namespace.
- Admission/policy status.
- Artifact/image digest trong manifest.
- Deployment operation đang chạy hay bị timeout.

### 13.3. Khi controller trở lại

Không bật reconcile rộng ngay khi API xanh. Trước hết:

1. Xác minh desired state và live state.
2. Kiểm tra emergency changes đã thực hiện trong thời gian outage.
3. Xác định nguồn sự thật và owner của từng resource.
4. Xem diff/prune plan.
5. Chạy canary hoặc reconcile phạm vi nhỏ.
6. Theo dõi SLI và audit.
7. Chỉ mở rộng khi không có drift ngoài dự kiến.

## 14. Infrastructure as Code và state management

### 14.1. State backend outage

IaC state thường ghi nhận resource ownership, dependency và metadata. Nếu state backend hoặc lock service lỗi:

- Không chạy apply đồng thời.
- Không xóa lock hoặc force-unlock nếu chưa xác minh operation cũ đã dừng.
- Không tạo state mới rồi import hàng loạt khi chưa có recovery plan.
- Kiểm tra backup/versioning và state lineage/serial theo tool.
- Xác minh provider operation có thể đã thành công dù client timeout.

### 14.2. Drift và emergency change

Nếu có thay đổi hạ tầng khẩn cấp ngoài IaC:

- Ghi change ID, operator, resource ID và timestamp.
- Chụp/ghi nhận trạng thái thực tế bằng phương thức được phép.
- Không chạy apply tự động để “đồng bộ” trước khi cập nhật source of truth.
- Lập kế hoạch import/reconcile có review.
- Xác minh plan trước khi apply.
- Bảo vệ state backup và lock semantics.

### 14.3. Provider API timeout

Client timeout không chứng minh resource creation/update thất bại. Kiểm tra operation ID, audit log và resource state trước retry để tránh tạo resource kép hoặc thay đổi lặp.

## 15. Change management, approval và audit

### 15.1. Change system outage

Nếu ticketing/change approval không truy cập được:

- Xác định có emergency change procedure độc lập không.
- Ghi ai yêu cầu, ai phê duyệt, ai thực hiện và ai quan sát.
- Ghi phạm vi, lý do, risk, rollback và thời gian.
- Lưu evidence ở nơi được tổ chức chấp thuận.
- Backfill ticket/audit sau khi hệ thống trở lại theo policy.

Không tự tạo approval giả hoặc ghi nhận retroactive như thể đã được duyệt trước. Phân biệt rõ thời điểm quyết định và thời điểm ghi hồ sơ.

### 15.2. Segregation of duties

Khi khả thi, tách:

- Người yêu cầu thay đổi.
- Người phê duyệt.
- Người thực hiện.
- Người xác minh.

Trong incident nhỏ có thể phải kiêm nhiệm; ngoại lệ phải được authority chấp nhận, scope hẹp và audit sau đó. Không để một người tự sửa pipeline, tự ký artifact, tự approve và tự deploy mà không có kiểm soát tương ứng.

### 15.3. Audit record tối thiểu

- Incident/change ID.
- Requester, approver, operator, observer.
- Source commit, artifact digest, provenance.
- Target account/cluster/region/environment.
- Thời điểm và timezone.
- Command/action hoặc deployment ID.
- Kết quả, SLI trước/sau và rollback.
- Exception được duyệt và người chấp nhận rủi ro.

## 16. Incident Command khi công cụ quản trị cũng lỗi

### 16.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Severity, phân vai, decision log, cadence và escalation |
| **Technical lead** | Failure model, giả thuyết và mitigation options |
| **Production service owner** | Customer impact, runtime health, degraded mode |
| **CI/CD platform lead** | Git, scheduler, runner, registry, CD/GitOps |
| **Infrastructure lead** | Cloud/Kubernetes/network/IaC và access |
| **Security/Supply-chain lead** | Credential, runner, signing, provenance và compromise |
| **Data/Database lead** | Data integrity, state backend, queue và transaction |
| **Change authority** | Emergency change, freeze và exception |
| **Communications lead** | Stakeholder/customer updates |
| **Scribe** | Timeline, evidence, approvals và open risks |
| **Provider liaison** | SaaS/cloud status, support ticket và escalation |

### 16.2. Kênh điều phối độc lập

Chuẩn bị sẵn:

- Incident bridge không phụ thuộc Git/SSO/cluster chính nếu có thể.
- Paging backup có primary, secondary và no-ACK escalation.
- Contact tree được quản lý an toàn và truy cập được khi SSO lỗi.
- Runbook tối thiểu ở kho tài liệu dự phòng có quyền phù hợp.
- Status update channel và customer communication path.
- Bản sao dependency map, emergency change policy và recovery contacts.

Không đưa password, private key hoặc break-glass secret vào bản sao runbook không bảo vệ.

### 16.3. IC cần giữ một nguồn sự thật

Nếu ticket/chat/dashboard lỗi, scribe duy trì decision log trong kênh dự phòng được tổ chức phê duyệt. Mỗi thông tin phải có timestamp, timezone, source, confidence và owner. Khi công cụ trở lại, chuyển hồ sơ vào hệ thống chính theo policy.

## 17. Phân cấp severity

| Tình trạng | Tác động/rủi ro | Phản ứng gợi ý |
| --- | --- | --- |
| CI staging lỗi, production không phụ thuộc | Developer productivity giảm | Functional owner và ticket |
| Production pipeline lỗi, service khỏe, có artifact/rollback tin cậy | Recovery capability giảm | Incident theo policy, đánh giá release risk |
| CI/CD lỗi trong lúc production Sev1 | Không thể deploy hotfix/mitigation | Mở workstream CI/CD trong incident chính |
| Git/registry/signing nghi compromise | Software supply chain không còn đáng tin | Security incident, freeze release liên quan |
| Change approval/paging/SSO lỗi diện rộng | Quản trị và response bị suy giảm | IC, backup channel và emergency authority |
| Pipeline deploy sai artifact gây outage | Customer impact trực tiếp | Service incident + supply-chain/deployment investigation |
| IaC state lỗi, resource ownership không rõ | Rủi ro thay đổi hạ tầng | Freeze apply, state recovery owner |
| Credential lộ hoặc deploy key bị dùng trái phép | Security/data risk | Security escalation và revoke/rotate plan |

Severity theo customer impact, security impact, recovery risk, blast radius và policy. Không dùng riêng thời gian pipeline downtime làm severity.

## 18. Quy trình triage ban đầu

### 18.1. Giai đoạn A — xác minh production

1. Đo user-facing SLI/synthetic từ nguồn ngoài failure domain.
2. Kiểm tra application, database, queue và critical dependencies.
3. Xác định deployment/release nào đang chạy hoặc vừa thay đổi.
4. Kiểm tra có rollout/operation đang ở trạng thái không rõ không.
5. Ghi service đang healthy, degraded hay unknown.

### 18.2. Giai đoạn B — xác minh management chain

1. Git source/review/approval có truy cập được?
2. CI scheduler và job queue có hoạt động?
3. Runner có heartbeat, capacity và trust?
4. Dependency/package registry có sẵn và integrity đúng?
5. Artifact registry pull/push và digest có khớp?
6. Signing/provenance/policy có xác minh?
7. Secrets/identity/KMS có cấp credential?
8. CD/GitOps/deployment API có reconcile?
9. IaC state/lock và cloud API có hoạt động?
10. Change system, audit, monitoring và paging có hoạt động?

### 18.3. Giai đoạn C — phân loại availability, integrity hay security

- Nếu chỉ unreachable/timeout, xác minh provider/network/identity.
- Nếu state hoặc artifact sai, dừng thay đổi và kiểm tra integrity.
- Nếu credential/runner/signing có dấu hiệu bất thường, chuyển Security workstream.
- Nếu production impact, ưu tiên mitigation theo service incident.
- Nếu management plane mất nhưng production khỏe, bảo vệ trạng thái hiện tại và chuẩn bị recovery path.

## 19. Bảo vệ production trong khi CI/CD unavailable

### 19.1. Giữ trạng thái đang phục vụ

- Xác định deployment hiện tại theo runtime state, không chỉ pipeline dashboard.
- Ghi artifact digest, release ID, source revision và config version.
- Tạm dừng rollout tự động nếu trạng thái controller không đáng tin.
- Kiểm tra autoscaler, GitOps reconciliation và background jobs.
- Không restart/redeploy chỉ để thử xem pipeline đã hồi chưa.
- Duy trì monitoring và paging độc lập.

### 19.2. Rollback khi pipeline chính không dùng được

Ưu tiên phương án rollback đã được chuẩn bị và kiểm chứng:

- Artifact trước đó đã biết tốt, có digest và provenance.
- Manifest/deployment descriptor đã version hóa.
- Cơ chế rollback của platform có thể truy cập độc lập và được phê duyệt.
- Database migration có backward compatibility hoặc recovery plan.
- Feature flag có owner, audit và stop condition.
- Có synthetic/business validation sau rollback.

Nếu artifact cũ không xác minh được, không deploy chỉ vì nó có tag “stable”. Khi rollback không an toàn, dùng degraded mode hoặc forward fix theo authority.

### 19.3. Deployment đang ở trạng thái không xác định

Nếu pipeline timeout hoặc UI không phản hồi:

- Kiểm tra deployment controller/cluster/runtime state.
- Tìm operation/run ID và provider audit.
- Kiểm tra artifact digest thực tế trên workload.
- Xác minh rollout status và traffic.
- Không retry cùng job/deploy trước khi biết operation cũ đã hoàn tất hay chưa.
- Một operator chịu trách nhiệm kiểm soát trạng thái tiếp theo.

## 20. Emergency change path có kiểm soát

### 20.1. Khi nào được cân nhắc?

Chỉ dùng khi:

- Production impact hoặc security risk cần hành động trong thời gian pipeline chính không thể khôi phục.
- Có authority/approval theo emergency change policy.
- Có artifact/source được xác minh hoặc hành động giới hạn rõ.
- Có operator được chỉ định, observer và audit.
- Có rollback/forward recovery và stop conditions.
- Đã đánh giá blast radius và phương án ít rủi ro hơn.

Không dùng emergency path chỉ để đáp ứng một release feature thông thường hoặc vượt approval vì bất tiện.

### 20.2. Các kiểm soát tối thiểu

| Kiểm soát | Yêu cầu |
| --- | --- |
| Authority | Incident/change authority phê duyệt |
| Identity | Operator có danh tính và quyền phù hợp |
| Source | Commit/source revision được xác định |
| Artifact | Digest và provenance/signature được xác minh khi áp dụng |
| Review | Một người khác review thay đổi nếu khả thi |
| Scope | Một service/region/cohort nhỏ nhất đáp ứng mục tiêu |
| Execution | Một operator, một observer, ghi lại action |
| Validation | Synthetic, business transaction, data and security checks |
| Rollback | Artifact/manifest/flag hoặc forward recovery |
| Audit | Record tạm được bảo vệ và backfill theo policy |

### 20.3. Manual deployment không có nghĩa là thủ công tùy ý

Nếu tổ chức có quy trình break-glass, dùng đúng quy trình đó. Nếu chưa có, IC cần authority quyết định có cho phép ngoại lệ không; Security/Change owner đánh giá controls bù. Không biến câu lệnh trong chat hoặc thao tác trên laptop cá nhân thành quy trình production mặc định.

### 20.4. Những điều không nên làm

- Không tắt branch protection, signature verification, admission policy hoặc MFA diện rộng để “pipeline chạy lại”.
- Không dùng personal token hoặc private key cá nhân để deploy production.
- Không build từ source chưa review trên máy không được quản lý rồi push thẳng vào registry.
- Không tải artifact từ URL không xác minh.
- Không sửa trực tiếp production resources mà không ghi lại state/owner/change.
- Không xóa IaC lock hoặc reset state khi chưa xác minh operation đang chạy.
- Không chạy cùng emergency command trên nhiều cluster/region bằng copy-paste không kiểm tra context.
- Không đưa secret vào shell history, chat, ticket hoặc build log.

## 21. Build/release thay thế và tính tái lập

### 21.1. Khi build service unavailable

Đánh giá theo thứ tự:

1. Có artifact đã build, đã ký và đã được policy chấp nhận không?
2. Artifact đó có đúng source revision/version và target environment không?
3. Artifact có sẵn ở registry/region đích không?
4. Có provenance/SBOM/signature và digest không?
5. Có thể deploy artifact đã biết tốt để rollback không?
6. Nếu cần build mới, có builder dự phòng được quản lý và cô lập không?
7. Dependency, toolchain và base image có được pin/verify không?

### 21.2. Tránh rebuild mù

Rebuild cùng commit không bảo đảm ra cùng artifact nếu dependency/toolchain/base image không pin, thời gian build hoặc external input thay đổi. Trong incident, rebuild có thể tạo thêm biến số. Ưu tiên artifact bất biến đã xác minh; nếu phải build, ghi toàn bộ inputs và provenance.

### 21.3. Build from cache

Cache có thể giúp build khi registry lỗi nhưng cũng là nguồn integrity risk. Kiểm tra cache namespace, digest, ownership và trust boundary. Không chia sẻ cache giữa job untrusted và release job privileged nếu isolation không bảo đảm.

## 22. Khôi phục CI/CD theo thứ tự an toàn

### 22.1. Không để pipeline tự bootstrap từ dependency đang lỗi

Nếu CI/CD cần CI/CD để deploy bản sửa cho chính nó, cần bootstrap plan độc lập. Một recovery order điển hình:

1. Incident bridge, identity và operator access.
2. Audit/logging và security visibility.
3. Source repository và workflow definitions.
4. Signing/PKI/KMS và trust roots.
5. Artifact/dependency registry hoặc trusted mirror.
6. Runner fleet và isolated build environment.
7. CI orchestration và policy evaluation.
8. Secret delivery/workload identity.
9. CD/GitOps controller và target access.
10. IaC state/lock và provider integration.
11. Change approval, release records và observability.
12. Canary build/deploy, verify và mở lại release có kiểm soát.

Thứ tự thực tế tùy dependency graph. Nếu incident là compromise, trust roots và credential rotation có thể phải đi trước mọi hoạt động build/deploy.

### 22.2. Bootstrap path

Một bootstrap path nên có:

- Runbook và contact list ngoài nền tảng chính.
- Recovery admin identity có MFA/dual control.
- Artifact/bootstrap image đã xác minh và có retention.
- Signing key custody và recovery procedure.
- Registry/mirror độc lập nếu policy cho phép.
- IaC state backup và hướng dẫn restore.
- Cách tạo runner tạm trong environment được kiểm soát.
- Audit evidence và người phê duyệt.
- Bài diễn tập chứng minh có thể khôi phục mà không dùng CI/CD đang lỗi.

Không lưu bootstrap credential trong repository hoặc file plain text không bảo vệ.

### 22.3. Phân biệt restore và trust recovery

- **Restore availability:** API/runner/registry hoạt động trở lại.
- **Restore integrity:** source, workflow, artifact, state và deployment record nhất quán.
- **Restore trust:** credential, signing identity, runner, dependency và provenance được xác minh.
- **Restore operations:** approval, audit, monitoring, paging và support coverage hoạt động.

Một nền tảng có thể “up” nhưng chưa đủ tin cậy để mở release.

## 23. Khôi phục và xác minh runner

### 23.1. Runner readiness

- Runner image/base image được pin và xác minh.
- Version/patch và registration token phù hợp.
- Job isolation và ephemeral lifecycle hoạt động.
- Network egress allowlist tối thiểu.
- Workspace/cache được làm sạch theo policy.
- Workload identity/short-lived credential được cấp đúng scope.
- Logs/audit được forward.
- Concurrency và quota không gây overload.

### 23.2. Runner sau nghi compromise

- Không tái sử dụng runner image hoặc cache nghi ngờ.
- Rotate registration/deploy tokens theo scope.
- Kiểm tra job nào chạy trên runner và artifact nào tạo ra.
- Xác minh signing key có bị truy cập.
- Rebuild runner từ image sạch đã ký.
- Kiểm tra outbound network/process telemetry.
- Chỉ đưa runner vào pool release sau Security sign-off.

## 24. Khôi phục artifact và dependency trust

### 24.1. Artifact recovery checklist

- Artifact digest có được ghi trong release record?
- Signature/attestation có xác minh bằng trust root đáng tin?
- Provenance chỉ ra builder/workflow/revision đúng?
- SBOM và policy scan có kết quả?
- Registry replication đã hoàn tất và digest không đổi?
- Retention có giữ artifact rollback?
- Runtime thực tế đang chạy digest nào?
- Cache/registry có dấu hiệu tampering không?

### 24.2. Dependency recovery

- Lockfile và package checksum đúng.
- Dependency proxy/mirror dùng namespace và ACL phù hợp.
- Package metadata không bị thay đổi bất thường.
- Build image/toolchain được pin.
- External dependencies và base images được xác minh.
- Không tự động upgrade tất cả dependency sau outage.

## 25. Khôi phục deployment và GitOps

### 25.1. Reconciliation sau outage

Khi CD/GitOps hoạt động lại:

- Đọc desired revision và live state.
- Đối chiếu emergency changes.
- Kiểm tra controller backlog và retry behavior.
- Xác định operation đã hoàn tất nhưng client timeout.
- Kiểm tra prune/delete plan.
- Xác minh artifact digest và target context.
- Canary reconcile trước khi mở rộng.

### 25.2. Tránh deployment chồng lấn

Nếu job cũ có thể đang chạy, tránh tạo job mới song song. Dùng run ID, deployment ID, target revision và audit để xác định trạng thái. Nếu không rõ, freeze phần liên quan và nhờ platform owner xác minh.

### 25.3. Release gate

Mở lại production release khi:

- Source/review/approval hoạt động.
- Runner isolation và identity được xác minh.
- Artifact registry và signing/provenance đáng tin.
- Deployment controller và target access ổn.
- Change/audit path hoạt động hoặc emergency exception đã kết thúc.
- Monitoring/paging có coverage.
- Một canary release đạt tiêu chí.
- Release authority gỡ freeze rõ ràng.

## 26. Observability khi observability/control tooling cũng lỗi

### 26.1. Mất dashboard không đồng nghĩa service down

Dashboard, log collector hoặc paging có thể nằm trong cùng failure domain. Khi chúng lỗi:

- Không có metric không có nghĩa không có lỗi.
- Không nhận page không có nghĩa không có alert.
- Dashboard xanh có thể là dữ liệu stale.
- Log timestamp có thể lệch hoặc pipeline ingest bị trễ.

### 26.2. Nguồn quan sát độc lập

- External synthetic từ nhiều network/region.
- Client-side telemetry.
- Load balancer/provider metrics độc lập.
- Database/queue server-side metrics.
- Node/host telemetry gửi ra ngoài failure domain.
- Provider status và support case.
- Kênh paging/bridge dự phòng.
- Audit log độc lập nếu được thiết kế.

### 26.3. Ghi confidence

Mỗi kết luận nên có:

- Nguồn dữ liệu.
- Thời điểm và timezone.
- Phạm vi.
- Độ mới/staleness.
- Confidence: confirmed, likely, unknown.
- Giới hạn của phép đo.

## 27. Case study A: CI/CD outage, production vẫn phục vụ

**Bối cảnh giả định:** Git hosting và CI scheduler không truy cập được. Production API đang chạy ổn định; không có release đang rollout. Một security patch quan trọng dự kiến cần triển khai trong vài giờ. Đây là ví dụ đào tạo.

### 27.1. Timeline minh họa

| Thời điểm ICT | Bằng chứng | Diễn giải |
| --- | --- | --- |
| **09:00** | Git clone và PR API timeout | Source management path suy giảm |
| **09:04** | Production synthetic và client SLI ổn | Chưa có customer outage |
| **09:08** | CI queue không tăng job mới; runner heartbeat còn | Scheduler/source webhook có thể là điểm lỗi |
| **09:12** | Artifact rollback đã biết tốt có digest và signature | Có phương án rollback nếu cần |
| **09:18** | Provider xác nhận Git/CI incident | IC mở CI/CD workstream |
| **09:25** | Release freeze được đặt cho pipeline phụ thuộc source lỗi | Giữ production state ổn định |
| **09:40** | Security đánh giá thời hạn security patch | Xác định có cần emergency path |
| **10:00** | CI provider chưa có ETA; emergency builder đã được kiểm chứng trong sandbox | Chuẩn bị nhưng chưa deploy |
| **10:20** | Authority chấp thuận emergency change có review kép và audit | Có đường triển khai kiểm soát |
| **10:45** | Canary release dùng artifact được ký/provenance xác minh | Theo dõi SLI và security checks |
| **11:15** | Canary đạt; mở rộng theo batch | Production vẫn phục vụ |
| **12:00** | CI provider hồi phục; pipeline chính được xác minh bằng build thử | Mở freeze theo approval |

### 27.2. Quyết định

- Không tuyên bố production outage chỉ vì Git/CI lỗi.
- Đánh giá release/security deadline và recovery risk.
- Giữ deployment freeze có scope và review time.
- Dùng emergency path đã được phê duyệt, artifact/provenance và audit.
- Xác minh pipeline chính trước khi mở lại release bình thường.

### 27.3. Bài học

CI/CD outage có thể là incident quan trọng dù customer SLI chưa suy giảm. Giá trị của runbook là giúp đội duy trì khả năng ứng phó mà không bỏ qua trust và approval.

## 28. Case study B: Runner compromise và artifact integrity không còn đáng tin

**Bối cảnh giả định:** Một self-hosted runner có outbound network bất thường và một build artifact có digest khác release record. Pipeline UI vẫn báo job success.

### 28.1. Dấu hiệu

- Runner có process/network không nằm trong baseline.
- Artifact digest không khớp với release manifest.
- Signing identity được sử dụng từ runner không dự kiến.
- Một số job privileged dùng chung cache/workspace.
- Credential cloud/deploy có thể đã được đọc bởi runner.

### 28.2. Ứng phó

1. IC mở Security/Supply-chain incident và freeze release liên quan.
2. Security authority xác định scope và cô lập runner theo quy trình.
3. Giữ job logs, runner metadata, artifact và audit evidence.
4. Xác định token, key, registry và cloud role mà runner truy cập.
5. Revoke/rotate credential theo dependency order.
6. Kiểm tra artifact đã deploy và workload digest thực tế.
7. Xác minh signing key/provenance; nếu trust root bị ảnh hưởng, không dùng chữ ký cũ như bằng chứng.
8. Rebuild runner từ image sạch và review job isolation.
9. Chỉ mở release sau khi Security xác nhận trust chain và artifact.

### 28.3. Bài học

Pipeline success chỉ chứng minh job kết thúc theo trạng thái orchestrator ghi nhận. Nó không chứng minh runner, artifact hoặc signing identity còn đáng tin. Khi integrity bị nghi ngờ, availability recovery phải chờ trust recovery.

## 29. Case study C: Change system và SSO cùng lỗi trong production incident

**Bối cảnh giả định:** Một lỗi production cần rollback khẩn cấp. SSO và change management không truy cập được; chat chính cũng mất. Workload hiện tại còn phục vụ một phần.

### 29.1. Ứng phó

- Dùng incident bridge và paging backup đã phê duyệt.
- IC chỉ định primary/backup, scribe và service technical lead.
- Xác định production impact bằng synthetic/provider metrics.
- Gọi emergency authority theo contact tree.
- Dùng identity/break-glass path có MFA/dual control và audit.
- Ghi requester, approver, operator, command/change ID và timestamp vào decision log dự phòng được bảo vệ.
- Chỉ thực hiện rollback đã biết tốt, scope nhỏ và có stop condition.
- Khi hệ thống trở lại, backfill record theo policy, giữ thời điểm approval thực tế.

### 29.2. Bài học

Không có ticket system không đồng nghĩa không cần approval/audit. Cần đường dự phòng để giữ accountability và segregation of duties.

## 30. Truyền thông trong sự cố CI/CD và hệ thống quản trị

### 30.1. Status update cần có

- Incident ID và thời gian.
- Production service impact đã xác minh.
- Hệ thống quản trị nào bị ảnh hưởng: Git, CI, runner, registry, signing, secrets, CD, change, SSO, paging.
- Khả năng release/rollback/scale/repair hiện còn gì.
- Freeze scope, emergency path và authority.
- Security/integrity concern nếu có.
- Việc đang làm, owner và thời gian cập nhật tiếp theo.

### 30.2. Mẫu cập nhật khi CI/CD lỗi, production khỏe

> **[INC-EXAMPLE-940 | CI/CD platform | 09:30 ICT]** Git hosting và CI orchestration hiện không xử lý ổn định một số thao tác source và build. Các phép kiểm tra production hiện chưa ghi nhận suy giảm ở user-facing SLI; đội đang đánh giá khả năng triển khai bản sửa và rollback nếu cần. Release liên quan đã được tạm dừng theo phạm vi xác định trong khi Platform kiểm tra scheduler/runner và provider status. Chúng tôi sẽ cập nhật khi xác minh được đường build/deploy an toàn.

### 30.3. Mẫu cập nhật khi nghi supply-chain compromise

> **[INC-EXAMPLE-941 | Build integrity | 13:10 ICT]** Đội phát hiện một runner có hoạt động khác baseline và đang xác minh tính toàn vẹn của một số artifact. Release thuộc pipeline liên quan đã được tạm dừng; Security và Platform đang bảo toàn evidence, đánh giá credential scope và đối chiếu digest/provenance của artifact đã tạo. Chưa có kết luận về phạm vi workload production bị ảnh hưởng. Chúng tôi sẽ thông báo khi hoàn tất xác minh theo từng release.

Không công bố token, secret, key fingerprint nội bộ nhạy cảm hoặc chi tiết điều tra có thể làm tăng rủi ro.

## 31. Runbook mẫu: CI/CD hoặc management-plane incident

~~~markdown
# CI/CD and management-plane incident — <service/platform>

## 1. Incident context
- Incident ID / severity / start time (UTC):
- IC / backup / technical lead / scribe:
- Production services and user journeys:
- Git / CI / runners / registry / signing / secrets / CD:
- Change freeze scope and review time:
- Provider status / support ticket:

## 2. Production state
- External synthetic / client SLI:
- Current release / source SHA / artifact digest:
- Rollout or operation in progress:
- Runtime state / database / queue:
- Rollback artifact and provenance:
- Observability limitations:

## 3. Management chain
- Source control and approvals:
- CI scheduler / queue / webhook:
- Runner health / isolation / credentials:
- Dependency proxy / package integrity:
- Artifact registry / digest / replication:
- Signing / provenance / policy:
- Secret manager / IAM / KMS:
- CD / GitOps / target access:
- IaC state / lock / provider operation:
- Change / audit / paging:

## 4. Security and integrity
- Runner compromise suspected:
- Credential/key exposure:
- Artifact digest/signature/provenance:
- Workflow/repository changes:
- Workload already deployed:
- Security authority and evidence owner:

## 5. Decision and emergency change
- Freeze scope / allowed exceptions:
- Emergency authority / approver:
- Requester / operator / observer:
- Source revision / artifact digest:
- Target environment / blast radius:
- Stop condition / rollback / forward recovery:
- Temporary audit record location:

## 6. Recovery
- Identity and access restored:
- Source / runner / registry / signing trusted:
- CI build and policy test:
- CD/GitOps canary:
- Production synthetic and business transaction:
- Change/audit/paging restored:
- Freeze removal authority and time:
- Remaining risks / owner / due date:

## 7. Handover and postmortem
- Current production state:
- Outstanding pipeline/deploy operations:
- Credential rotation and artifact review:
- Provider ticket / next update:
- IC read-back and ACK:
- Action owner, deadline and retest:
~~~

## 32. Pseudo-policy cho emergency change và recovery

~~~yaml
# PSEUDO-POLICY — minh họa học tập, không phải cấu hình triển khai.
service_id: critical-api-production

incident_response:
  separate_production_impact_from_management_plane: true
  require_incident_commander_when_multiple_teams_or_high_impact: true
  use_independent_paging_and_bridge: true
  record_unknown_observability_as_unknown: true

release_safety:
  freeze_scope_and_review_time_required: true
  immutable_artifact_digest_required: true
  signature_and_provenance_verification_required: true
  runner_identity_and_isolation_required: true
  source_revision_and_approval_binding_required: true

emergency_change:
  require_authority_approval: true
  require_named_requester_operator_observer: true
  require_security_review_when_integrity_is_uncertain: true
  require_smallest_effective_scope: true
  require_stop_condition_and_rollback_or_forward_recovery: true
  require_temporary_audit_record: true
  prohibit_unverified_personal_credentials: true

recovery:
  verify_source_and_workflow_integrity: true
  rotate_credentials_when_exposure_is_suspected: true
  rebuild_compromised_runners_from_trusted_images: true
  verify_artifact_digest_and_provenance: true
  reconcile_gitops_and_iac_state_before_bulk_apply: true
  run_canary_before_reopening_production_release: true
  require_release_authority_to_remove_freeze: true
~~~

## 33. Ma trận diễn tập CI/CD và hệ thống quản trị

Thực hiện bằng tabletop, staging, isolated sandbox hoặc change window có phê duyệt. Không cố tình làm hỏng production identity, xóa artifact, lộ credential hoặc chạy runner độc hại trong production. Mỗi bài cần scope, blast radius, stop condition, rollback, observer và evidence.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **CM01** | Git hosting unavailable, production khỏe | Phân biệt management outage với customer impact |
| **CM02** | Git clone lỗi do DNS/TLS client path | Tách provider, network và identity |
| **CM03** | PR approval API lỗi | Giữ approval gate hoặc dùng emergency policy |
| **CM04** | Webhook delivery backlog | Phát hiện job trigger bị trễ/duplicate |
| **CM05** | CI scheduler outage | Xác định queue, runner heartbeat và build backlog |
| **CM06** | Runner fleet hết capacity | Đánh giá quota, autoscaling và job priority |
| **CM07** | Runner registration token hết hạn | Rotate token theo scope và audit |
| **CM08** | Runner compromise nghi ngờ | Freeze, isolate, preserve evidence và Security escalation |
| **CM09** | Shared cache có thể bị tampering | Không tái sử dụng cache release chưa xác minh |
| **CM10** | Dependency proxy unreachable | Dùng mirror đã quản lý hoặc giữ release |
| **CM11** | Package checksum mismatch | Dừng build và kiểm tra nguồn/integrity |
| **CM12** | Package version bị yank | Tôn trọng lockfile và đánh giá dependency source |
| **CM13** | Artifact registry data plane lỗi | Kiểm tra digest, replica và rollback availability |
| **CM14** | Registry control API lỗi nhưng pull hiện tại còn tốt | Giữ workload, đánh giá release/recovery risk |
| **CM15** | Artifact tag bị overwrite | Dùng digest và đối chiếu release record |
| **CM16** | Registry replication lag giữa regions | Không deploy target artifact chưa xác minh |
| **CM17** | Signing service unavailable | Không bỏ signature verification |
| **CM18** | Signing key có dấu hiệu compromise | Security/PKI authority, key custody và trust recovery |
| **CM19** | Provenance không khớp builder/workflow | Freeze release liên quan và điều tra source |
| **CM20** | SBOM/policy service outage | Áp dụng policy exception chỉ khi authority duyệt |
| **CM21** | Secret manager unavailable | Kiểm tra workload hiện hữu và approved fallback |
| **CM22** | OIDC federation giữa CI và cloud lỗi | Không chuyển sang personal long-lived key |
| **CM23** | Deploy token bị lộ trong log | Revoke/rotate, scope và audit |
| **CM24** | SSO/MFA outage trong Sev1 | Break-glass identity, dual control và audit |
| **CM25** | KMS/key service lỗi | Phân biệt workload đang chạy với operation cần decrypt |
| **CM26** | GitOps controller unavailable | Đo runtime, desired/live state và drift |
| **CM27** | GitOps reconcile backlog sau outage | Canary reconcile, kiểm tra prune/diff |
| **CM28** | Deployment UI timeout sau khi deploy thành công | Kiểm tra operation ID/runtime trước retry |
| **CM29** | IaC state backend unavailable | Freeze apply, giữ lock và kiểm tra backup |
| **CM30** | IaC lock stale nhưng operation cũ chưa rõ | Không force-unlock trước xác minh |
| **CM31** | Cloud provider API timeout khi tạo resource | Kiểm tra operation/resource ID trước retry |
| **CM32** | Change approval/ticketing outage | Emergency approval record và backfill |
| **CM33** | CMDB/service catalog unavailable | Dùng inventory dự phòng đã quản lý |
| **CM34** | Dashboard/logging/paging outage | External synthetic và bridge dự phòng |
| **CM35** | CI/CD outage trong lúc production Sev1 | Phân workstream hotfix và authority |
| **CM36** | CI/CD outage khi security patch có deadline | Đánh giá emergency builder/artifact trust |
| **CM37** | Production healthy nhưng rollback path mất | Đánh giá operational risk và artifact backup |
| **CM38** | Pipeline compromise ảnh hưởng nhiều release | Xác định scope theo runner/job/artifact digest |
| **CM39** | Recovery CI/CD phụ thuộc chính CI/CD | Dùng bootstrap path đã diễn tập |
| **CM40** | Credential rotation làm runner/production lockout | Dependency order, staged rotation và rollback |
| **CM41** | Artifact rollback có tag nhưng digest không rõ | Không deploy đến khi xác minh immutable identity |
| **CM42** | Emergency manual change ngoài IaC | Ghi state, owner và kế hoạch reconcile |
| **CM43** | Git/SSO/chat cùng lỗi | Kênh incident dự phòng và contact tree |
| **CM44** | Nhiều Sev1 đồng thời, primary responder bận | Backup ACK, phân bổ người và IC coverage |
| **CM45** | Gỡ deployment freeze sau recovery | Release gate, canary, approval và audit đầy đủ |

### 33.1. Bằng chứng cần lưu

- Scenario ID, môi trường, service, scope và approval.
- Production SLI và management-plane health.
- Git commit, workflow version, runner/job ID.
- Artifact digest, signature, provenance và SBOM/policy result.
- Credential scope, audit và rotation evidence.
- Deployment ID, target, runtime digest và operation status.
- Emergency change approval, requester/operator/observer.
- Freeze scope, stop condition, rollback và outcome.
- CI/CD recovery order, bootstrap evidence và canary.
- PASS/FAIL/BLOCKED, open risks, owner, deadline và retest.

## 34. Chỉ số đánh giá khả năng vận hành

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| **CI/CD availability by capability** | Đo source/build/sign/deploy riêng | Một uptime tổng có thể che điểm lỗi |
| **Build queue age** | Đo thời gian chờ build | Không đại diện customer impact |
| **Runner availability and isolation coverage** | Đo năng lực và trust boundary | Runner online không chứng minh sạch |
| **Artifact pull success by region** | Đo khả năng triển khai | Cần digest và integrity |
| **Signature/provenance verification coverage** | Đo artifact trust | Không chứng minh runtime không bị thay đổi |
| **Deployment operation ambiguity count** | Theo dõi timeout/unknown state | Cần đối chiếu runtime/provider audit |
| **Rollback artifact coverage** | Đo khả năng rollback | Artifact cần digest/provenance và compatibility |
| **Emergency change audit completeness** | Đo accountability | Có record không đồng nghĩa change an toàn |
| **Credential rotation coverage** | Đo phạm vi credential được quản lý | Cần kiểm tra revoke và usage |
| **Management-plane recovery time** | Đo thời gian khôi phục quản trị | Khác production recovery time |
| **Time to verified trust recovery** | Đo thời gian xác minh runner/artifact/key | Không chỉ dựa vào service status |
| **Independent observability coverage** | Đo khả năng quan sát khi tool chính lỗi | Nguồn có thể cùng failure domain |
| **Freeze duration and review compliance** | Tránh freeze vô hạn | Cần scope và owner |
| **Bootstrap drill success** | Đo khả năng phục hồi CI/CD độc lập | Tabletop không thay thế technical drill |
| **Postmortem action retest closure** | Đo cải tiến đã kiểm chứng | Ticket closed chưa phải evidence |

### 34.1. Báo cáo riêng ba trạng thái

- **Production service health:** user journey và data path có phục vụ không?
- **Management-plane operability:** đội có thể build, approve, deploy, scale, rollback và repair không?
- **Supply-chain trust:** source, runner, artifact, signing, credential và provenance có đáng tin không?

Không gộp ba trạng thái thành một dashboard xanh/đỏ.

## 35. Postmortem không đổ lỗi

### 35.1. Câu hỏi điều tra

1. Người dùng bị ảnh hưởng hay chỉ khả năng release/repair?
2. CI/CD component nào lỗi và failure domain là gì?
3. Có shared dependency giữa CI/CD và production không?
4. Deployment đang chạy hoặc operation timeout có được xác minh không?
5. Release freeze có đúng scope và review time?
6. Emergency path có được chuẩn bị, phê duyệt và audit?
7. Artifact, runner, signing và credential có còn đáng tin?
8. Build có reproducible và dependency có pin không?
9. IaC/GitOps drift được phát hiện và reconcile thế nào?
10. Monitoring/paging/bridge có độc lập với nền tảng lỗi?
11. Có thao tác nào bypass control hoặc tạo state không thể truy vết?
12. Recovery có khôi phục integrity và trust hay chỉ availability?
13. Release freeze được gỡ bởi authority và có canary?
14. Handover có giữ operation IDs, artifact digests và open risks?
15. Action nào có owner, deadline và drill retest?

### 35.2. Action items mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Không có bootstrap path | Runbook khôi phục CI/CD độc lập | CM39 |
| Artifact chỉ theo tag | Pin digest và release provenance | CM15/41 |
| Runner dùng credential dài hạn | OIDC/short-lived identity và scope | CM22/23 |
| Không biết job đã deploy hay chưa | Operation ID + runtime verification | CM28/31 |
| Change tool outage không có audit path | Emergency approval record và backfill | CM32 |
| Dashboard cùng failure domain | External synthetic/paging/bridge | CM34/43 |
| GitOps reconcile ghi đè emergency change | Drift review và canary reconcile | CM27/42 |
| Không xác minh runner sạch sau incident | Ephemeral trusted runner image và security sign-off | CM08/38 |
| Freeze không có review deadline | Scope/owner/expiry và gỡ freeze gate | CM45 |
| Rollback artifact không còn ở target region | Immutable retention và replication drill | CM13/16/37 |

Postmortem mô tả điều kiện hệ thống và thông tin responder có tại thời điểm ra quyết định. Không quy lỗi cho người trực vì họ không thể sử dụng công cụ vốn đang outage; hãy xác định vì sao bootstrap, audit, backup access hoặc approval path chưa đủ độc lập.

## 36. Bài thực hành tổng hợp

### 36.1. Tình huống

Một production API có sự cố latency và 5xx sau một release. Cùng lúc Git hosting và CI orchestration không truy cập được; dashboard nội bộ cập nhật chậm, change approval service và chat chính cũng lỗi. Dữ liệu giả định:

- External synthetic từ hai region xác nhận 5xx tăng.
- Runtime đang chạy release R42; release R41 trước đó đã có artifact digest và signature trong registry.
- Pipeline R43 báo timeout; không rõ deployment đã bắt đầu ở một cluster hay chưa.
- Git provider status xác nhận degraded service.
- Runner fleet heartbeat bình thường nhưng một runner có outbound traffic bất thường.
- Artifact registry pull R41 thành công; signing service đang hoạt động.
- SSO chính lỗi; break-glass identity được lưu trong vault dự phòng có dual control.
- Database và queue metrics từ hệ thống độc lập chưa cho thấy integrity error.
- Có security patch khác đang chờ release trong ngày.
- Primary responder đã ACK; IC, App, Platform, Security, Data và Change authority tham gia.

### 36.2. Câu hỏi

1. Đây là CI/CD incident hay production service incident?
2. Có nên freeze tất cả production deploy không? Scope nào hợp lý?
3. Làm sao xác định R43 đã deploy ở cluster nào?
4. Có thể rollback R41 ngay không? Bằng chứng nào cần kiểm tra?
5. Runner outbound traffic bất thường làm thay đổi hướng điều tra thế nào?
6. Có nên dùng runner đó để build hotfix không?
7. SSO lỗi thì emergency identity cần những kiểm soát gì?
8. Vì sao không dùng personal access token của developer để deploy?
9. Nếu rollback R41, cần xác minh schema/database compatibility ra sao?
10. Security patch đang chờ có nên triển khai qua emergency path không?
11. Ai phê duyệt emergency change, ai operator và ai observer?
12. Khi CI provider hồi phục, có thể chạy lại R43 ngay không?
13. Những điều kiện nào cho phép gỡ freeze?
14. Viết status update không khẳng định nguyên nhân chưa rõ.
15. Chọn ít nhất năm kịch bản CM cần retest.

### 36.3. Gợi ý trả lời

**1.** Đây là production service incident vì user-facing SLI suy giảm, đồng thời có workstream CI/CD và security. Không tách hai incident nếu cùng cần một IC và decision timeline; vẫn ghi rõ workstream.

**2.** Freeze các release/pipeline không thể xác minh source, artifact, approval hoặc operation state. Giữ emergency path cho mitigation/security fix theo authority. Không cần freeze những thay đổi độc lập đã được xác minh nếu policy cho phép.

**3.** Dùng run ID, deployment ID, GitOps/controller state, cluster runtime revision, audit log và artifact digest. Không retry R43 trước khi xác định operation cũ.

**4.** Có thể cân nhắc nếu R41 đã biết tốt, digest/signature/provenance đúng và schema/data tương thích. Kiểm tra rollout/traffic, DB migration, feature flag và rollback behavior.

**5.** Mở Security/Supply-chain workstream, preserve evidence, isolate runner theo authority, đánh giá job/credential/artifact đã chạm tới. Không dùng runner nghi ngờ.

**6.** Không. Dùng runner sạch đã xác minh hoặc emergency builder đã được phê duyệt; kiểm tra toolchain/dependency/provenance.

**7.** MFA, dual control, scope/time-limited privilege, named operator, audit, custody và revoke/rotate sau incident; break-glass phải theo policy.

**8.** Personal token làm mất kiểm soát identity, scope, expiry, audit và segregation of duties; có thể lộ credential cá nhân vào log.

**9.** Kiểm tra migration backward compatibility, schema version, pending DDL, data invariants và rollback/forward plan với Data owner.

**10.** Đánh giá severity/security deadline, artifact trust, emergency approval, review, canary và audit. Nếu không thể xác minh builder/source, không triển khai artifact không tin cậy.

**11.** Change/DR authority phê duyệt; operator được chỉ định thực hiện; observer/second reviewer xác minh. Security authority tham gia nếu integrity/credential concern.

**12.** Không. Kiểm tra source/workflow integrity, runner trust, dependency, artifact digest, operation state và target trước khi retry.

**13.** Git/CI source đáng tin, runner sạch, signing/provenance hoạt động, artifact integrity được xác minh, approval/audit path phục hồi, canary đạt và release authority gỡ freeze.

**14.** Ví dụ: “Production API đang có tỷ lệ lỗi tăng sau release R42. Git hosting và CI orchestration cũng đang suy giảm, làm chậm việc xác minh pipeline và chuẩn bị thay đổi. Đội đang đối chiếu runtime deployment state và đánh giá rollback artifact R41; một runner có hoạt động khác baseline đang được Security kiểm tra. Chưa kết luận runner có liên quan tới lỗi production. Incident Commander sẽ cập nhật sau khi xác minh deployment và phương án mitigation.”

**15.** Ví dụ CM08, CM22, CM28, CM32, CM34, CM39, CM41, CM45.

### 36.4. Tiêu chí đạt

Người học đạt khi:

- Nhận diện production impact và management-plane outage đồng thời.
- Freeze có scope, owner, review time và emergency exception rõ.
- Không retry deployment khi operation state chưa biết.
- Xác minh artifact digest/provenance và compatibility trước rollback.
- Xử lý runner bất thường theo Security response.
- Dùng break-glass có dual control, audit và expiry.
- Có emergency approval, operator, observer, canary và stop conditions.
- Chỉ gỡ freeze sau khi restore availability, integrity và trust.

## 37. Checklist trực vận hành

### Production và incident

- [ ] Incident ID, severity, timestamp/timezone, primary ACK và IC được ghi.
- [ ] User-facing SLI/synthetic từ nguồn độc lập được kiểm tra.
- [ ] Release hiện tại, runtime digest và operation đang chạy được xác minh.
- [ ] CI/CD outage được phân biệt với production impact.
- [ ] Management-plane loss và recovery risk được đánh giá.
- [ ] Freeze có scope, owner, review/expiry time và allowed emergency path.

### Source/build/release integrity

- [ ] Git source revision, workflow definition và approval state được xác minh.
- [ ] CI scheduler, webhook, queue và runner health được kiểm tra.
- [ ] Runner trust/isolation, job history, cache và credential scope được đánh giá.
- [ ] Dependency lock/checksum và package source được xác minh.
- [ ] Artifact digest, signature, provenance và registry replication được kiểm tra.
- [ ] Signing identity/key và trust root được xác minh.
- [ ] Artifact rollback có digest và compatibility evidence.

### Identity/change/management

- [ ] SSO/MFA, workload identity, secret manager và KMS được kiểm tra.
- [ ] Credential exposure được đánh giá; revoke/rotate có owner.
- [ ] IaC state/lock và GitOps desired/live state được bảo vệ.
- [ ] Provider operation ID được kiểm tra trước retry.
- [ ] Emergency change có authority, requester, operator, observer và audit.
- [ ] Break-glass có MFA/dual control, scope và thời hạn.
- [ ] Incident bridge, paging, runbook và contact tree dự phòng hoạt động.

### Recovery và handover

- [ ] CI/CD availability được phân biệt với integrity và trust recovery.
- [ ] Runner sạch và build path đáng tin được xác minh.
- [ ] Canary build/deploy đạt trước khi mở rộng.
- [ ] Production transaction, data, queue và capacity đạt tiêu chí.
- [ ] Freeze chỉ được gỡ bởi release/change authority.
- [ ] Audit tạm được backfill đúng thời điểm và policy.
- [ ] Open operations, artifact digests, credential rotations và risks có owner.
- [ ] Handover có read-back/ACK và backup nhận alert mới.
- [ ] Postmortem không đổ lỗi và action có deadline/retest.

## Tổng kết

Khi CI/CD hoặc hệ thống quản trị cũng bị ảnh hưởng, đội phải xử lý đồng thời khả năng phục vụ production, khả năng điều khiển/khôi phục và độ tin cậy của chuỗi cung ứng phần mềm. Git, runner, registry, signing, secrets, GitOps, IaC, approval, SSO và paging có thể là các failure domain riêng hoặc phụ thuộc chung. Pipeline outage không tự động có nghĩa production outage; pipeline success cũng không chứng minh artifact và runner đáng tin.

Quy trình ứng phó đáng tin cậy là **đo production impact độc lập → phân loại availability/integrity/security → tổ chức Incident Command và kênh dự phòng → freeze đúng scope → xác minh runtime, operation state, source, runner và artifact → chọn rollback hoặc emergency change có authority, identity, audit và guardrail → khôi phục CI/CD theo dependency/bootstrap order → xác minh source, artifact, signing, deployment và business transaction → gỡ freeze có phê duyệt → handover, postmortem và diễn tập**. Không đánh đổi trust, data integrity hoặc audit để làm pipeline chạy lại; mục tiêu là khôi phục cả khả năng vận hành lẫn độ tin cậy của mọi thay đổi đi vào production.
