# Deployment pipeline: kiểm kê và bảo vệ bề mặt tấn công của quy trình triển khai

**Deployment pipeline** là chuỗi bước tự động đưa thay đổi từ mã nguồn đến môi trường chạy. Một pipeline điển hình nhận sự kiện từ source control, kiểm tra và build mã, chạy test/scanner, đóng gói artifact, đẩy artifact vào registry, phê duyệt release rồi triển khai lên staging hoặc production. Pipeline có thể được điều phối bởi CI/CD platform, GitOps controller, release orchestrator hoặc các script tự động.

Trong quản lý bề mặt tấn công, **deployment pipeline surface** gồm repository và trigger, workflow definition, runner/agent, build tool, dependency, secret, service identity, artifact, registry, approval gate, deployment controller, target environment và audit trail. Pipeline thường có quyền đọc mã riêng tư, truy cập secret, publish package và thay đổi production. Vì vậy, pipeline bị xâm phạm có thể biến một thay đổi nhỏ hoặc một dependency độc hại thành mã được phát hành với danh tính hợp lệ.

Không thể đánh giá an toàn chỉ bằng việc pipeline có chạy scanner hoặc yêu cầu một người approve. Cần kiểm soát toàn bộ chuỗi tin cậy: ai có thể kích hoạt workflow, ai sửa workflow, mã nào chạy trên runner, credential nào được cấp, artifact nào được tạo, cách artifact được xác minh và principal nào có quyền triển khai. Mục tiêu là bảo đảm production chỉ nhận đúng artifact đã được tạo từ nguồn và quy trình được phê duyệt, với bằng chứng có thể truy vết.

## 1. Deployment pipeline trong bề mặt tấn công CI/CD

Pipeline là một đường đi từ thay đổi trong source control đến hành vi runtime. Một commit có thể kích hoạt workflow; workflow chạy script và dependency trên runner; runner tạo artifact; artifact được lưu trong registry; deployment identity đưa artifact đến cluster, VM, serverless platform hoặc hệ thống khác.

Một pipeline có thể thực hiện các hành động nhạy cảm:

- Đọc repository, package registry và dữ liệu build.
- Lấy secret hoặc token để truy cập hệ thống bên ngoài.
- Chạy script, compiler, plugin, test và dependency do nhiều bên cung cấp.
- Đóng gói container image, binary, package, manifest hoặc static assets.
- Publish artifact vào registry hoặc object storage.
- Thay đổi infrastructure, database schema, Kubernetes workload hoặc cloud service.
- Tạo release, ký artifact, phát hành attestation và thay đổi traffic.
- Gửi thông báo hoặc kích hoạt workflow downstream.

Nếu một bước bị chiếm, attacker có thể sửa mã trước khi build, đánh cắp secret từ runner, thay dependency, chèn mã vào artifact, thay image tag, vượt approval hoặc dùng deployment credential để thay đổi production. Rủi ro cũng có thể đến từ cấu hình sai: runner dùng chung, token quyền rộng, artifact mutable, approval không gắn với digest hoặc rollback không được kiểm thử.

### 1.1. Phân biệt CI, artifact và CD

| Giai đoạn | Mục đích | Tài sản và rủi ro chính |
|---|---|---|
| Source control | Lưu mã, workflow và review | Branch protection, reviewer, token, workflow change |
| Continuous integration (CI) | Build, test, scan và đóng gói | Runner, dependency, script, secret, build environment |
| Artifact publication | Lưu và phân phối binary/image/package | Registry, tag/digest, signing key, provenance |
| Continuous delivery/deployment (CD) | Phê duyệt và triển khai artifact | Deployment identity, environment, approval, target API |
| Post-deployment | Kiểm tra, quan sát và rollback | Runtime identity, health check, traffic, release evidence |

CI tạo artifact và bằng chứng build. CD chọn artifact đã được chấp nhận và triển khai vào môi trường. Tách quyền hai giai đoạn giúp một workflow build thông thường không tự động có quyền sửa production. Với hệ thống GitOps, pipeline có thể chỉ cập nhật repository manifest còn controller trong cluster thực hiện deployment; khi đó cần kiểm soát cả quyền ghi Git và identity của GitOps controller.

## 2. Bản đồ luồng triển khai và trust boundary

Một luồng tham khảo:

```mermaid
flowchart LR
    A[Developer / reviewer] --> B[Source repository]
    B --> C[Protected CI trigger]
    C --> D[Isolated build runner]
    D --> E[Build, test and scan]
    E --> F[Immutable artifact]
    F --> G[Sign and attest]
    G --> H[Artifact registry]
    H --> I[Release approval / policy gate]
    I --> J[Deployment identity]
    J --> K[Staging / production control plane]
    K --> L[Runtime workload]
    L --> M[Health, security and release telemetry]
    M --> N[Promote / rollback decision]
    N --> I
```

Các trust boundary cần ghi rõ:

- Từ contributor hoặc pull request đến repository protected branch.
- Từ workflow definition đến runner thực thi script.
- Từ runner đến package registry, secret manager và cloud APIs.
- Từ build output đến artifact registry.
- Từ artifact đến chữ ký, provenance và SBOM.
- Từ release approver đến deployment principal.
- Từ CI/CD platform đến Kubernetes/cloud/on-prem deployment control plane.
- Từ môi trường build không tin cậy đến runner hoặc môi trường production.

Không để một identity có quyền đồng thời sửa source, build tùy ý, ký artifact và deploy production nếu không có lý do đặc biệt. Tách vai trò giúp giới hạn blast radius và làm rõ nơi cần approval.

## 3. Kiểm kê deployment pipeline surface

Mỗi pipeline cần có bản ghi riêng, liên kết với ứng dụng, repository, artifact, môi trường đích và owner. Pipeline dùng chung cho nhiều service phải ghi rõ phạm vi quyền và cách phân tách dữ liệu.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Pipeline ID, project, repository, application | Pipeline nào triển khai thành phần nào? |
| Trigger | Push, PR, tag, schedule, webhook, manual | Ai có thể kích hoạt? |
| Workflow | File/path, revision, reusable workflow, template | Ai có thể sửa logic pipeline? |
| Runner | Hosted/self-hosted, image, OS, labels, network | Mã chạy ở đâu và có trạng thái tồn dư không? |
| Build | Compiler, toolchain, plugin, container base image | Những thành phần nào tạo artifact? |
| Dependency | Package, action, module, lockfile, source | Dependency đến từ đâu và được pin thế nào? |
| Identity | User, service account, OIDC subject, token | Workflow hoạt động dưới principal nào? |
| Secret | Secret reference, scope, expiry, rotation | Bước nào có thể đọc secret nào? |
| Artifact | Type, name, digest, provenance, signature | Artifact nào được phát hành? |
| Registry | Repository, namespace, retention, ACL | Ai được pull/push/delete? |
| Approval | Environment, reviewer, policy, change reference | Ai phê duyệt và phê duyệt nội dung nào? |
| Deployment | Target, cluster/account, namespace, region | Pipeline có thể thay đổi tài nguyên nào? |
| Release | Version, commit, artifact digest, rollout | Có thể liên kết release với source không? |
| Recovery | Rollback artifact, migration, backup | Có thể quay lại trạng thái an toàn không? |
| Observability | Audit, logs, metrics, alerts | Có thể truy vết ai đã build/publish/deploy? |
| Ownership | Engineering owner, platform owner, approver | Ai chịu trách nhiệm và rà soát? |

### 3.1. Nguồn dữ liệu inventory

Kết hợp source control organization/project settings, CI/CD platform, runner fleet, workflow repository, package manager, artifact/container registry, secret manager, cloud IAM, Kubernetes RBAC, deployment controller, GitOps repository, audit log và service catalog. Đối chiếu workflow đang bật với pipeline thực sự được chạy, bao gồm schedule, webhook, manual dispatch và reusable workflow.

Không chỉ kiểm kê pipeline production đang chạy hàng ngày. Workflow thử nghiệm, release cũ, self-hosted runner không còn owner, deploy key không còn dùng và token tồn tại trong project cũ vẫn có thể mở đường truy cập. Ghi nhận cả pipeline dormant, pipeline tạm thời và workflow chạy từ repository fork.

## 4. Source control, branch protection và pull request

Source repository là đầu vào gốc của pipeline. Người có quyền sửa mã hoặc workflow có thể thay đổi artifact và hành vi triển khai. Cần bảo vệ cả application code lẫn workflow definition, build script, Dockerfile, IaC, deployment manifest và reusable workflow.

Các kiểm soát nên có:

- Bảo vệ branch chính và branch release; yêu cầu pull request và review độc lập.
- Bắt buộc status checks, test và policy checks trước merge.
- Dùng CODEOWNERS hoặc cơ chế ownership tương đương cho workflow, IaC và deployment policy.
- Hạn chế force push, branch deletion và bypass protection.
- Bảo vệ tag/release, tránh cho mọi contributor có thể tạo tag production.
- Yêu cầu MFA và quản lý quyền tổ chức qua nhóm có owner.
- Rà soát quyền app integration, deploy key, bot token và webhook.
- Bật audit log cho thay đổi branch rule, member, token và repository setting.
- Xác định chính sách commit signing/verified identity phù hợp với threat model.

Commit signature giúp xác minh chữ ký theo trust policy nhưng không chứng minh nội dung an toàn hoặc reviewer đã hiểu thay đổi. Review, test và provenance vẫn cần thiết.

### 4.1. Pull request từ fork và mã không tin cậy

Pull request từ fork hoặc contributor bên ngoài có thể chứa mã và workflow do người gửi kiểm soát. Không cấp production secret hoặc write token cho workflow chạy trên mã chưa tin cậy. Với nền tảng hỗ trợ, tách event chỉ đọc/kiểm tra mã khỏi event có quyền ghi hoặc deploy; không chuyển artifact chưa xác minh từ workflow untrusted sang workflow privileged mà không xác minh nguồn và digest.

Tránh workflow kiểu “run untrusted PR code rồi cấp quyền privileged sau đó” nếu event semantics có thể cho phép workflow definition của PR điều khiển bước có secret. Cần đọc kỹ cơ chế trigger, token permission, checkout ref và cách artifact được truyền giữa workflow.

### 4.2. Bảo vệ workflow definition

Workflow YAML, script build, Dockerfile và deployment manifest là code có thể thực thi hoặc thay đổi quyền. Bảo vệ bằng review bắt buộc, path ownership, lint/policy checks và pin reusable workflow. Không tải script từ URL mutable hoặc chạy nội dung lấy từ comment/PR label như lệnh shell.

## 5. Trigger, webhook và quyền khởi chạy pipeline

Pipeline có thể bắt đầu từ push, pull request, tag, release, schedule, webhook, manual dispatch hoặc event từ registry. Mỗi trigger cần có authentication, authorization và điều kiện lọc rõ ràng.

Kiểm tra:

- Ai được push branch/tag có thể kích hoạt release?
- Ai được chạy manual workflow và chọn input nào?
- Webhook có xác minh chữ ký, timestamp và chống replay không?
- Schedule có thể chạy với quyền nào và dùng revision nào?
- Tag có được tạo bởi principal được phép và có bảo vệ tag pattern không?
- Input từ issue/comment/PR title có được đưa vào shell hoặc expression không?
- Artifact event có được xác minh registry, repository và digest không?
- Reusable workflow được gọi từ revision cố định hay branch mutable?

Không tin một webhook chỉ vì nó đến từ IP quen thuộc. Dùng signature/token có scope, xác minh event type và repository identity; ghi event ID để chống replay. Manual dispatch cần giới hạn người dùng, input và target environment.

## 6. Runner và build environment isolation

Runner thực thi code từ repository, dependency và script. Nếu runner có quyền rộng hoặc giữ state giữa các job, mã của một pipeline có thể đánh cắp credential, đọc dữ liệu job khác hoặc thay đổi artifact tương lai.

### 6.1. Hosted và self-hosted runner

Hosted runner thường được nền tảng quản lý vòng đời; self-hosted runner cho phép kiểm soát network/tooling nhưng tạo thêm trách nhiệm vận hành. Không có mô hình nào tự động an toàn. Cần ghi rõ runner image, owner, patch level, network, identity, cache, workspace cleanup và cách phân phối job.

Với self-hosted runner:

- Dùng runner ephemeral hoặc tái tạo sạch sau mỗi job khi khả thi.
- Không chạy job từ fork/untrusted PR trên runner có quyền truy cập production network hoặc secret.
- Tách runner theo trust level và environment; không dùng chung runner cho build không tin cậy và deploy production.
- Hạn chế runner labels/queue để workflow không thể chọn runner đặc quyền tùy ý.
- Không chạy runner với local administrator/root nếu không cần.
- Giới hạn egress đến registry, source control và dịch vụ đã đăng ký.
- Vá OS, agent, container runtime và toolchain; giám sát thay đổi runner.
- Xóa workspace, temporary file, credential cache và container sau job.
- Không để runner có cloud instance role rộng hoặc quyền truy cập metadata không cần thiết.

### 6.2. Shared runner và cross-job contamination

Nếu nhiều project/tenant dùng chung runner, cache, workspace hoặc Docker daemon, một job có thể tác động job khác. Cần tách workspace, credential, cache key và runtime boundary; không coi việc mỗi job chạy trong một container là cô lập hoàn toàn nếu chúng chia sẻ host kernel, daemon hoặc volume. Với job có độ tin cậy khác nhau, dùng runner pool riêng.

### 6.3. Containerized build

Container build giúp đóng gói toolchain nhưng container không phải ranh giới tuyệt đối với host. Tránh `--privileged`, Docker socket mount hoặc hostPath không cần thiết. Pin base image bằng digest, chạy non-root khi có thể, giới hạn resource và network. Nếu cần build container image, chọn cơ chế build không cần quyền host rộng hoặc runner được cô lập riêng.

### 6.4. Cache và workspace

Cache package/build có thể bị poisoning nếu key không gắn với lockfile, toolchain và trust context. Không dùng chung cache ghi được giữa untrusted PR và protected release. Tránh cache thư mục chứa credential hoặc file sinh ra từ job đặc quyền. Xóa workspace và kiểm tra artifact/cache provenance khi restore.

## 7. Identity federation và quyền của pipeline

Pipeline thường cần quyền đọc source, publish artifact và deploy. Cần cấp identity theo từng bước và từng môi trường, không dùng một tài khoản admin chung.

Ưu tiên workload identity federation/OIDC khi nền tảng hỗ trợ, để pipeline nhận credential ngắn hạn từ cloud/registry thay vì giữ access key dài hạn. Federation cần ràng buộc issuer, audience, subject/repository, branch/tag, workflow identity và environment. Không chỉ tin rằng token đến từ CI provider; cần giới hạn token được phát hành cho đúng repository và workflow.

Tách vai trò tham khảo:

| Identity | Quyền cần thiết | Không nên có mặc định |
|---|---|---|
| CI read identity | Đọc source và dependency được phép | Production deploy, admin IAM |
| Build identity | Đọc dependency, ghi workspace/artifact tạm | Sửa repository protection hoặc production |
| Publish identity | Push artifact vào repository cụ thể | Xóa registry, sửa IAM hoặc deploy production |
| Signing identity | Ký artifact/attestation theo policy | Đọc mọi secret hoặc sửa source |
| Staging deploy identity | Deploy vào staging scope | Production cluster/account |
| Production deploy identity | Cập nhật resource được giao ở production | Organization admin hoặc quyền cloud toàn cục |
| Release approver | Approve release/change | Tự cấp quyền hoặc thay artifact sau approval |

### 7.1. Ràng buộc OIDC federation

Khi dùng OIDC, xác minh claim `iss`, `aud` và `sub` theo chính sách provider. Subject nên gắn với repository/project và branch/tag/environment/workflow cụ thể. Tránh trust wildcard cho mọi repository hoặc mọi branch trong organization nếu không cần. Token phải có thời hạn ngắn và chỉ được trao đổi trong job cần quyền.

### 7.2. Token và permission scope

Với token do CI platform cấp, đặt permission mặc định tối thiểu; chỉ cấp `write` hoặc `id-token` ở job cần. Không cấp quyền ghi repository cho toàn bộ workflow nếu bước test chỉ cần đọc. Tránh truyền token qua command-line argument hoặc output có thể bị log; dùng cơ chế secret masking và file/pipe được bảo vệ phù hợp.

## 8. Secret handling trong pipeline

Secret có thể là cloud credential, registry password, signing key, SSH key, database credential, webhook secret hoặc token của bên thứ ba. Runner có thể đọc secret trong lúc job chạy; vì vậy mã độc chạy trong cùng job có thể truy cập secret dù secret được lưu an toàn ở vault.

Nguyên tắc:

- Dùng secret manager hoặc OIDC federation thay cho static key khi có thể.
- Chỉ cấp secret cho job và step thực sự cần.
- Không cấp production secret cho pull request không tin cậy hoặc job test chung.
- Tách secret theo environment, repository, application và chức năng.
- Mask output, nhưng không xem masking là bảo vệ nếu script cố tình encode hoặc exfiltrate secret.
- Không in environment, process list, debug trace hoặc command chứa secret vào log.
- Không đưa secret vào build argument, image layer, artifact, cache hoặc source map.
- Rotation/revocation có owner và lịch; theo dõi secret không còn dùng.
- Signing key nên được bảo vệ trong KMS/HSM hoặc signing service, hạn chế export private key.
- Nếu secret bị lộ, thu hồi và đánh giá artifact/job/identity liên quan; xóa log không thay thế rotation.

### 8.1. Build-time secret và runtime secret

Build-time secret dùng để tải dependency riêng hoặc ký artifact. Runtime secret được ứng dụng dùng sau deploy. Không nhúng runtime secret vào image hoặc artifact để tiện triển khai. Tại runtime, ứng dụng nên lấy secret bằng workload identity trực tiếp từ secret manager với quyền tối thiểu.

### 8.2. Untrusted input trong log và script

Tên branch, commit message, PR title, issue comment và filename có thể chứa ký tự điều khiển hoặc biểu thức. Không ghép chúng trực tiếp vào shell command. Dùng input validation, argument list và quoting đúng; tránh expression injection trong CI workflow. Log phải giới hạn và sanitize nội dung do người dùng kiểm soát.

## 9. Dependency, build tool và supply chain

Artifact được tạo từ mã nguồn cùng dependency, compiler, plugin, action, base image và build tool. Một thành phần bị xâm phạm có thể chèn mã vào artifact dù source code của ứng dụng không đổi.

Kiểm soát cần có:

- Lock dependency và pin version; ưu tiên immutable digest hoặc commit SHA cho action/plugin nhạy cảm.
- Dùng package registry/mirror được quản lý và allowlist namespace/repository.
- Kiểm tra package typosquatting, dependency confusion và package mới bất thường.
- Xác minh chữ ký/provenance của dependency khi hệ sinh thái hỗ trợ.
- Quét SCA và license; theo dõi lỗ hổng trong dependency trực tiếp và bắc cầu.
- Pin compiler, build plugin, base image và toolchain.
- Không tải script/build tool từ URL mutable trong lúc build production.
- Bảo vệ lockfile và review thay đổi dependency.
- Dùng SBOM để ghi thành phần trong artifact và hỗ trợ điều tra.
- Xây dựng provenance/attestation gắn source revision, builder identity, build parameters và artifact digest.

### 9.1. Pin action và reusable workflow

Nếu CI platform hỗ trợ tham chiếu action/workflow theo commit SHA bất biến, ưu tiên cách đó cho pipeline nhạy cảm. Tag như `v1` có thể được di chuyển; commit SHA giúp cố định nội dung được gọi. Vẫn cần theo dõi cập nhật bảo mật và nâng version có review. Không pin một revision mãi mãi mà bỏ qua lỗ hổng mới.

### 9.2. Dependency confusion và package source

Nếu package nội bộ và công khai dùng tên gần nhau, package manager có thể tải nhầm package từ public registry. Cấu hình namespace scope, registry priority, private package source và lockfile rõ ràng. Không để token private registry xuất hiện trong log hoặc được cấp cho build không tin cậy.

### 9.3. Reproducible và hermetic build

Hermetic build giới hạn input ngoài khai báo; reproducible build cho phép tạo lại artifact giống nhau từ cùng input và toolchain trong điều kiện xác định. Đây là mục tiêu tăng khả năng xác minh, không phải bảo đảm tuyệt đối rằng mã an toàn. Ghi nhận build environment, dependency digest, toolchain và tham số để có thể tái lập hoặc điều tra.

## 10. Build integrity và artifact provenance

Artifact phải được liên kết với source revision và build process đã được chấp thuận. Không chỉ tin tag như `latest`, `stable` hoặc `production`; tag có thể bị ghi đè hoặc trỏ sang nội dung khác.

Các kiểm soát:

- Tạo artifact với tên/version và digest bất biến.
- Ghi source commit, repository, workflow revision, builder identity và dependency metadata.
- Tạo SBOM và provenance/attestation phù hợp.
- Ký artifact hoặc attestation bằng signing identity được bảo vệ.
- Lưu bằng chứng ký tách khỏi artifact và bảo vệ quyền sửa/xóa.
- Xác minh chữ ký, digest và provenance trước khi promote/deploy.
- Chỉ promote cùng artifact digest từ staging sang production; không build lại bằng source “tương đương”.
- Chặn artifact không có provenance, có nguồn không tin cậy hoặc bị thay sau approval.
- Lưu lại release manifest để truy vết image/package thực tế đã triển khai.

Hash xác minh nội dung có khớp digest đã biết; signature xác minh digest được ký bởi identity tin cậy; provenance mô tả cách artifact được tạo. Ba thứ có vai trò khác nhau. Một chữ ký hợp lệ không chứng minh source không có lỗ hổng; cần policy xác minh builder, source và workflow.

### 10.1. Không rebuild giữa các môi trường

Nếu staging và production được build riêng, hai artifact có thể khác nhau do dependency mutable, thời gian build, environment variable hoặc toolchain. Quy trình an toàn hơn là tạo một artifact, kiểm tra và promote chính artifact đó qua các môi trường, trong khi cấu hình môi trường được cấp riêng. Ghi digest được deploy ở từng environment.

## 11. Artifact registry và package repository

Registry là điểm phân phối artifact cho deployment. Người có quyền push/overwrite/delete có thể thay đổi nội dung được triển khai hoặc làm mất khả năng rollback.

Kiểm soát:

- Tách repository/namespace theo application, environment hoặc trust level.
- Tách quyền push, pull, delete, retention và admin.
- Dùng immutable tag hoặc digest pin; cấm overwrite release tag khi có thể.
- Hạn chế public access và anonymous pull theo chính sách.
- Bật audit cho push, pull, delete, tag mutation và permission change.
- Scan image/package khi publish và theo dõi lỗ hổng sau publish.
- Bảo vệ registry replication, mirror và cache khỏi nguồn không tin cậy.
- Retention đủ để rollback và điều tra; không xóa artifact đang được triển khai.
- Xác minh chữ ký/provenance ở admission/deploy stage, không chỉ ở build stage.

Với container image, pin theo digest trong deployment manifest. Với package/binary, lưu checksum/signature và release metadata. Không dùng tag mutable làm bằng chứng duy nhất về phiên bản production.

## 12. Test, scan và policy gate

Pipeline có thể chạy nhiều kiểm tra: unit/integration test, SAST, SCA, secret scanning, IaC scan, container scan, license check, DAST hoặc policy-as-code. Mỗi công cụ có phạm vi và giới hạn; không coi “scan passed” là bảo đảm artifact an toàn.

Một policy gate nên xác định:

- Công cụ và version nào được chạy.
- Artifact/source revision nào đã được scan.
- Finding severity nào chặn release và ai được phê duyệt ngoại lệ.
- Scan có bao phủ dependency bắc cầu, container base image và IaC không.
- Có kiểm tra secret trong source, history, artifact và log không.
- Có lưu kết quả và gắn với commit/artifact digest không.
- Có quy trình xử lý false positive, accepted risk và expiry không.
- Có kiểm tra license/provenance khi cần không.

### 12.1. Scan phải gắn với artifact được deploy

Kết quả scan trên commit A không tự động áp dụng cho artifact B. Gắn kết quả với source revision, build ID và artifact digest; nếu artifact thay đổi, cần scan lại hoặc chứng minh thay đổi không ảnh hưởng phạm vi kiểm tra theo policy. Lưu scanner version và database timestamp để hiểu giới hạn kết quả.

### 12.2. Security test và DAST

DAST hoặc integration test có thể tạo dữ liệu, gửi request hoặc thay đổi trạng thái. Chỉ chạy trên target thuộc scope, dùng account/test data, rate limit và cleanup. Không để job test tự động quét production ngoài phạm vi hoặc sử dụng credential người dùng thật.

## 13. Approval và separation of duties

Approval cần gắn với thay đổi cụ thể: source revision, artifact digest, environment, migration và phạm vi triển khai. Một nút approve chung không đủ nếu artifact có thể bị thay sau khi người dùng duyệt.

Các nguyên tắc:

- Người tạo thay đổi không tự phê duyệt release nhạy cảm nếu policy yêu cầu độc lập.
- Production environment có reviewer/approver được xác định.
- Approval ghi actor, timestamp, reason, change/ticket và artifact digest.
- Sau approval, chỉ artifact đã duyệt được deploy; thay digest phải yêu cầu phê duyệt lại.
- Emergency release có quy trình break-glass, thời hạn và hậu kiểm.
- Tách quyền approve khỏi quyền sửa policy hoặc quản trị thành viên.
- Approval không thay thế kiểm tra tự động về signature, provenance và policy.

### 13.1. Protected environment

Environment protection có thể yêu cầu reviewer, wait timer, branch/tag rule hoặc approval. Cần xác minh quyền bypass, người có thể thay environment rule và service identity có thể deploy trực tiếp ngoài pipeline hay không. Nếu cloud console cho phép sửa production trực tiếp, cần audit và quy trình break-glass tương ứng.

## 14. Deployment identity và quyền ở môi trường đích

Deployment principal thường có quyền tạo/sửa workload, update service, thay image, thay manifest hoặc chạy migration. Quyền này cần giới hạn theo application, namespace, cluster, account và loại tài nguyên.

Các nguyên tắc:

- Dùng deployment identity riêng theo application/environment.
- Ưu tiên OIDC federation và credential ngắn hạn.
- Chỉ cấp quyền update đúng workload/namespace/resource cần thiết.
- Không dùng cluster-admin hoặc cloud organization admin cho pipeline thông thường.
- Tách quyền deploy application khỏi quyền thay đổi IAM/network/cluster control plane.
- Với Kubernetes, giới hạn RBAC theo namespace/resource/verb và kiểm soát `pods/exec`, Secret, RoleBinding, admission policy.
- Với cloud, giới hạn IAM action/resource/condition; không dùng wildcard rộng nếu có thể.
- Tách migration identity khỏi runtime application identity và deployment identity.
- Ghi lại principal và release digest trong deployment event.

### 14.1. GitOps controller

Trong mô hình GitOps, CI có thể cập nhật manifest repository còn controller trong cluster đồng bộ trạng thái. Khi đó có hai đường quyền: CI ghi Git và controller ghi cluster. Bảo vệ branch/path, ký commit hoặc artifact khi phù hợp, giới hạn controller vào namespace/application cụ thể và audit sync. Không cho controller đọc mọi secret hoặc quản trị toàn cluster nếu chỉ triển khai một workload.

## 15. Infrastructure as Code và deployment configuration

Pipeline có thể triển khai Terraform, Helm, Kubernetes YAML, Ansible hoặc cloud template. Các file này có thể tạo IAM, network, storage, database và public endpoint; cần coi IaC là code nhạy cảm.

Kiểm soát:

- Review thay đổi quyền, network exposure, storage ACL, encryption và public access.
- Chạy policy-as-code và IaC scanner trước apply.
- Bảo vệ state file, plan artifact và backend credential.
- Không lưu secret plaintext trong state/plan nếu có thể; dùng secret reference và backend encryption/access control.
- Phân tách plan identity và apply identity khi phù hợp.
- Approval gắn với plan/version đã kiểm tra; phát hiện plan drift trước apply.
- Giới hạn workspace/account/project theo environment.
- Ghi lại state change và actor.
- Kiểm soát module/provider version và nguồn module.

Plan có thể chứa thông tin nhạy cảm dù CLI masking; giới hạn ai có thể tải và giữ artifact. Không gửi state hoặc plan vào log công khai.

## 16. Database migration và thay đổi không dễ rollback

Deployment pipeline có thể chạy schema migration, data migration hoặc job thay đổi dữ liệu. Rollback binary không tự đảo ngược migration. Một migration sai có thể gây mất dữ liệu, lock table hoặc làm phiên bản ứng dụng cũ không tương thích.

Trước khi triển khai:

- Review migration như code production có tác động dữ liệu.
- Tách migration identity với quyền cần thiết; không dùng database superuser mặc định.
- Kiểm tra backup/restore và khả năng phục hồi trước thay đổi lớn.
- Ưu tiên migration tương thích ngược theo giai đoạn expand/contract.
- Đặt timeout, lock strategy, batch size và maintenance window phù hợp.
- Có precondition, postcondition và kiểm tra data integrity.
- Ghi migration version, actor, release digest và kết quả.
- Xác định rollback/forward-fix hoặc compensating action trước khi chạy.
- Tránh chạy cùng migration song song từ nhiều replica nếu không có locking/idempotency.

Với data migration lớn, có thể cần job riêng, checkpoint và reconciliation thay vì chạy trong startup của mọi application instance.

## 17. Deployment strategy, rollout và rollback

Deployment strategy ảnh hưởng blast radius và khả năng phục hồi. Rolling, canary, blue/green hoặc progressive delivery có trade-off khác nhau. Cần xác định traffic shift, health signal, rollback condition và cách xử lý stateful component.

| Chiến lược | Cách hoạt động | Điểm cần bảo vệ |
|---|---|---|
| Rolling | Thay instance từng phần | Compatibility giữa phiên bản, readiness và giới hạn surge/unavailable |
| Canary | Mở traffic cho nhóm nhỏ trước | Cohort, metric, traffic routing và ngưỡng dừng |
| Blue/green | Duy trì hai môi trường rồi chuyển traffic | Đồng bộ dữ liệu, secret, network và switch authorization |
| Progressive delivery | Tăng dần theo policy/metric | Policy integrity, telemetry và automation identity |
| Recreate | Dừng bản cũ rồi tạo bản mới | Downtime, data safety và recovery window |

Rollback cần dùng artifact digest đã biết an toàn, manifest/config tương thích và migration plan phù hợp. Không rollback tự động chỉ dựa trên một metric có thể bị giả mạo; kết hợp health, error rate, latency, security alert và business signal. Ghi lại ai kích hoạt rollback và vì sao.

## 18. Logging, audit và release observability

Audit cần trả lời: commit nào đã build, workflow nào chạy, runner nào thực thi, artifact digest nào được tạo, ai phê duyệt, identity nào deploy và workload nào đang chạy digest đó.

Thông tin nên liên kết:

- Repository, branch/tag, commit SHA và pull request/change reference.
- Workflow file/revision, trigger event và actor.
- Runner ID/image/version và job execution ID.
- Build toolchain, dependency lockfile, SBOM và scan result.
- Artifact name, digest, signature, provenance/attestation.
- Registry repository, publish actor và thời gian.
- Approval actor, environment, policy decision và approved digest.
- Deployment principal, target cluster/account/namespace/resource.
- Release ID, rollout strategy, health result và rollback reference.
- Runtime image/package digest thực tế và config revision nếu có.

Không ghi secret, token, private key hoặc toàn bộ environment vào log. Bảo vệ log khỏi job có quyền cao sửa/xóa; chuyển audit sang hệ thống tập trung với retention và access control.

Các cảnh báo hữu ích:

- Workflow production chạy từ branch/tag không được bảo vệ.
- Runner mới hoặc runner image thay đổi ngoài quy trình.
- Job untrusted nhận secret hoặc OIDC token có quyền cao.
- Dependency/action/plugin hoặc base image thay đổi bất thường.
- Artifact được ghi đè, xóa hoặc digest không khớp provenance.
- Deployment dùng tag mutable hoặc digest chưa được approve.
- Production deploy principal được dùng ngoài pipeline.
- Approval bypass hoặc deploy ngoài change window.
- Pipeline thay đổi IAM, network, admission policy hoặc audit setting.
- Build/deploy failure tăng, rollback lặp hoặc health signal bất thường.

## 19. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Pull request không tin cậy | Workflow cấp secret hoặc chạy trên runner đặc quyền | Mã PR đọc token/credential → truy cập registry hoặc cloud |
| Workflow file bị sửa | Review/branch protection yếu | Thêm bước exfiltrate secret hoặc thay artifact |
| Self-hosted runner dùng chung | Workspace/cache/daemon tồn dư | Job độc hại tác động job sau hoặc đọc dữ liệu khác |
| Dependency/action bị xâm phạm | Version/tag mutable hoặc source không xác minh | Build chạy mã độc → artifact bị cài cắm |
| Build token quyền rộng | Credential dài hạn trong runner | Đọc repository, publish artifact hoặc sửa resource ngoài scope |
| Registry tag mutable | Deploy theo tag thay vì digest | Artifact bị thay sau scan/approval |
| Approval không gắn digest | Artifact có thể thay sau khi approve | Deploy nội dung khác với nội dung được duyệt |
| Deployment identity quá rộng | Cluster-admin/cloud admin | Một workflow bị chiếm có thể thay đổi nhiều workload/tài nguyên |
| GitOps repository không được bảo vệ | Controller tự sync mọi commit | Thay manifest → controller triển khai mã độc |
| Migration không có recovery | Migration phá dữ liệu hoặc không tương thích | Outage/mất dữ liệu dù binary rollback thành công |

Các đường này cần được xác minh theo pipeline thực tế. Một runner ephemeral vẫn có thể bị khai thác trong thời gian job chạy; một artifact có chữ ký vẫn có thể chứa mã độc nếu builder hoặc source bị xâm phạm. Cần kiểm soát cả nguồn, build, identity, artifact và deployment.

## 20. Kiểm thử deployment pipeline có phạm vi

Kiểm thử phải xác định repository, workflow, runner pool, registry, identity, environment và target thuộc phạm vi. Dùng test project, artifact và deployment target riêng; không chạy thử thay đổi có thể tác động production nếu chưa được phê duyệt.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với workflow, trigger, schedule, reusable workflow và manual dispatch.
2. Kiểm tra branch protection, CODEOWNERS, tag protection và quyền bypass.
3. Xác minh pull request/fork không nhận production secret hoặc deployment identity.
4. Kiểm tra runner isolation, cleanup, cache separation và network egress.
5. Xác minh token permission, OIDC claim, audience, subject và credential expiry.
6. Kiểm tra secret scope, masking, rotation và khả năng đọc từ job không cần secret.
7. Kiểm tra dependency pinning, lockfile, action/plugin revision và registry source.
8. Xác minh SAST/SCA/secret/IaC/container scan gắn với source và artifact digest.
9. Kiểm tra SBOM, provenance, signature và policy verify trước deploy.
10. Thử publish artifact vào test registry với identity chỉ có quyền trên repository thử nghiệm.
11. Xác minh production approval gắn với digest và thay đổi artifact yêu cầu approve lại.
12. Kiểm tra deployment identity chỉ sửa đúng resource/namespace/account.
13. Rà soát IaC state/plan, migration permission và rollback plan.
14. Kiểm tra runtime digest khớp release manifest và audit log.
15. Diễn tập rollback trong staging, bao gồm migration/data compatibility và traffic shift.

Không thử exfiltrate secret thật, sửa production IAM hoặc deploy artifact không được duyệt để chứng minh lỗ hổng. Dùng test identity, secret giả, repository fork riêng, runner cô lập và cluster/account thử nghiệm. Mọi test trigger cần tránh kích hoạt workflow production ngoài ý muốn.

## 21. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| PR/fork nhận production secret | Contributor không tin cậy có thể lấy credential | Tách workflow untrusted, bỏ secret và dùng token read-only |
| Runner dùng chung giữa untrusted và production | Cross-job contamination hoặc credential theft | Runner pool riêng, ephemeral runner và cleanup |
| Workflow/action tham chiếu tag mutable | Code build có thể đổi mà không đổi workflow | Pin SHA/revision, review update và provenance |
| Static cloud key dài hạn trong pipeline | Credential có thể bị lấy và tái sử dụng | OIDC federation, token ngắn hạn và scope hẹp |
| Build identity có quyền deploy production | CI job bị chiếm có thể bypass release gate | Tách build/publish/deploy identity |
| Artifact dùng tag mutable | Nội dung có thể bị thay sau scan/approval | Digest pin, immutable registry và verify signature |
| Approval không gắn artifact digest | Có thể deploy artifact khác nội dung đã duyệt | Approval gắn digest/revision và re-approve khi đổi |
| Không có provenance/SBOM | Khó chứng minh nguồn và thành phần artifact | Attestation, SBOM và policy verify |
| Registry cho overwrite/delete rộng | Thay artifact hoặc phá khả năng rollback | ACL tối thiểu, immutability, audit và retention |
| Deployment principal là cluster/cloud admin | Blast radius lớn nếu pipeline bị xâm phạm | Least privilege theo target/resource |
| IaC plan/state lộ | Lộ metadata/secret hoặc quyền thay đổi hạ tầng | Bảo vệ backend, artifact access và secret handling |
| Migration chạy bằng DB admin | Một lỗi có thể phá toàn bộ database | Migration identity hẹp, backup, staged migration và recovery |
| Deploy trực tiếp ngoài pipeline không audit | Bypass kiểm soát release | Break-glass có audit, alert và hậu kiểm |
| Rollback không kiểm thử | Không phục hồi được hoặc làm hỏng dữ liệu | Diễn tập staging, compatibility và recovery evidence |

Ưu tiên cao với runner đặc quyền, secret production, token có quyền cloud rộng, artifact không bất biến, deployment identity quá rộng và workflow có thể chạy từ mã không tin cậy. Đặc biệt xem xét pipeline có thể sửa chính các kiểm soát bảo vệ nó như branch rule, approval, audit hoặc registry policy hay không.

## 22. Ví dụ pipeline với quyền tách biệt

Ví dụ YAML dưới đây là cấu trúc minh họa cho CI/CD có hai job: build/test và deploy. Cú pháp permission, OIDC và artifact phụ thuộc nền tảng CI/CD cụ thể; các action reference cần được pin bằng revision bất biến đã được tổ chức phê duyệt.

```yaml
name: application-release

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ["release-*" ]

permissions:
  contents: read

jobs:
  build-test:
    # Run untrusted contribution checks without production credentials.
    runs-on: isolated-ephemeral-runner
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed revision
        uses: vendor/checkout@APPROVED_IMMUTABLE_REVISION

      - name: Validate and test
        run: ./ci/validate-and-test.sh

      - name: Build immutable artifact
        run: ./ci/build-artifact.sh

      - name: Calculate artifact digest and SBOM
        run: ./ci/create-release-metadata.sh

      - name: Publish to candidate repository
        if: github.event_name == 'push'
        run: ./ci/publish-candidate.sh

  deploy-production:
    needs: build-test
    if: startsWith(github.ref, 'refs/tags/release-')
    runs-on: isolated-release-runner
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/exchange-oidc-for-scoped-deploy-identity.sh

      - name: Verify approved artifact provenance and digest
        run: ./ci/verify-release-evidence.sh

      - name: Deploy the verified artifact digest
        run: ./ci/deploy-by-digest.sh

      - name: Record release evidence
        run: ./ci/record-release-metadata.sh
```

Đây không phải workflow có thể chạy trực tiếp: `APPROVED_IMMUTABLE_REVISION` và script là placeholder. Trong triển khai thật, cần bảo đảm pull request không thể tự thay nội dung job deploy hoặc cấp `id-token`; điều kiện tag phải được bảo vệ; environment production có approver; OIDC trust chỉ chấp nhận repository/ref/workflow cụ thể; artifact được truyền qua digest đã xác minh; deploy job không rebuild; và deployment identity chỉ có quyền trên target được giao. Cú pháp `if`/event context và cách chia workflow cần được điều chỉnh theo CI provider để không tạo đường privilege escalation giữa job.

## 23. Ví dụ inventory deployment pipeline

Ví dụ YAML sau mô tả một pipeline triển khai container service vào Kubernetes. Các giá trị chỉ minh họa cấu trúc hồ sơ:

```yaml
deployment_pipeline:
  id: orders-api-production-release
  application: orders-api
  owner_team: orders-platform
  source:
    repository: platform/orders-api
    protected_branch: main
    release_tag_pattern: release-*
    required_review: true
    workflow_owner_review: required
  triggers:
    pull_request: test-only
    protected_push: build-and-publish-candidate
    protected_release_tag: approval-gated-deploy
    manual_dispatch: restricted
  runner:
    build_pool: isolated-ephemeral-build
    deploy_pool: isolated-release
    untrusted_pr_separation: enforced
    workspace_cleanup: required
    production_network_access: deploy-job-only
  identities:
    build: source-read-only
    publish: candidate-registry-writer
    signing: protected-signing-service
    deploy: orders-production-namespace-deployer
    credential_type: short-lived-federated
  supply_chain:
    dependency_lock: required
    actions_pinned: immutable-revision
    sbom: required
    provenance: required
    artifact_signature: required
  artifact:
    registry: approved-container-registry
    repository: production/orders-api
    deploy_reference: immutable-digest
    overwrite_release: prohibited
  gates:
    tests: required
    security_scans: required
    provenance_verification: required
    production_approval: required
    approval_binds_digest: true
  target:
    platform: kubernetes
    cluster: production-cluster
    namespace: orders
    rbac_scope: application-resources-only
  recovery:
    previous_digest_retained: true
    rollback_tested_in_staging: true
    database_migration_plan: required
  audit:
    source_commit: required
    artifact_digest: required
    approver: required
    deployment_principal: required
    runtime_digest: verified
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

Các trường metadata không tự chứng minh kiểm soát đã bật. Cần xác minh runner pool, OIDC trust, registry ACL, signature verification, approval rule và Kubernetes RBAC từ cấu hình runtime cùng audit evidence.

## 24. Vòng đời và quản lý thay đổi

Deployment pipeline thay đổi khi thêm repository, runner, dependency, build tool, environment, registry hoặc target. Một thay đổi ở reusable workflow có thể ảnh hưởng nhiều ứng dụng; một thay đổi OIDC trust có thể cấp quyền mới cho nhiều repository.

Một vòng đời tham khảo:

1. **Đăng ký:** ghi pipeline, repository, application, owner và environment.
2. **Thiết kế trust boundary:** xác định trigger, runner, identity, artifact và target.
3. **Phân quyền:** tách build, publish, signing, approval và deploy identity.
4. **Bảo vệ source:** branch/tag protection, review và ownership cho workflow/IaC.
5. **Bảo vệ build:** runner isolation, dependency pinning, secret handling và scan.
6. **Bảo vệ artifact:** digest, registry ACL, SBOM, provenance và signature.
7. **Phê duyệt:** gắn approval với source revision, artifact digest và environment.
8. **Triển khai:** dùng identity ngắn hạn, target scope hẹp và rollout có giám sát.
9. **Xác minh:** đối chiếu runtime digest, health, audit và release metadata.
10. **Rà soát/ngừng:** thu hồi token, runner, registry permission, workflow và deployment identity không còn cần.

Các thay đổi cần kích hoạt rà soát gồm đổi CI provider, reusable workflow, runner image, dependency source, OIDC claim, secret scope, signing key, registry, deployment target, branch/tag protection, approval policy, migration hoặc rollback strategy. Ngoại lệ cần owner, lý do, phạm vi, kiểm soát bù và ngày hết hạn.

## 25. Checklist kiểm kê deployment pipeline

- [ ] Đã liệt kê pipeline, repository, application, owner, trigger và target environment.
- [ ] Branch, tag, release và workflow definition được bảo vệ bằng review/ownership policy.
- [ ] Pull request/fork không tin cậy không nhận production secret hoặc deploy identity.
- [ ] Webhook/manual/schedule trigger được xác thực và giới hạn quyền.
- [ ] Runner được phân loại theo trust level; build untrusted và deploy production tách biệt.
- [ ] Runner ephemeral/clean, workspace/cache được cô lập và cleanup.
- [ ] Self-hosted runner không có quyền host/cloud/network rộng ngoài nhu cầu.
- [ ] CI token permission mặc định tối thiểu; OIDC trust giới hạn issuer/audience/subject.
- [ ] Build, publish, signing, staging deploy và production deploy dùng identity tách biệt.
- [ ] Secret chỉ cấp cho job cần; không xuất hiện trong source, image, artifact, cache hoặc log.
- [ ] Dependency, action, plugin, base image và toolchain được pin/kiểm soát nguồn.
- [ ] Lockfile, SCA, secret scan, SAST, IaC và container scan được chạy theo policy.
- [ ] Scan result gắn với source revision và artifact digest.
- [ ] Artifact có digest bất biến, SBOM, provenance/attestation và signature theo yêu cầu.
- [ ] Registry tách quyền push/pull/delete/admin; release artifact không bị overwrite.
- [ ] Deployment xác minh chữ ký/provenance và dùng digest, không dùng tag mutable làm bằng chứng duy nhất.
- [ ] Staging và production promote cùng artifact đã xác minh; không rebuild giữa môi trường.
- [ ] Approval gắn với source revision, artifact digest, environment và change reference.
- [ ] Deployment identity có quyền tối thiểu theo cluster/account/namespace/resource.
- [ ] GitOps controller, IaC state/plan và deployment manifest được bảo vệ.
- [ ] Database migration có identity riêng, backup/recovery và compatibility plan.
- [ ] Rollout/rollback được kiểm thử và có release evidence.
- [ ] Audit liên kết commit, workflow, runner, artifact, approver, deploy principal và runtime digest.
- [ ] Deploy trực tiếp ngoài pipeline được hạn chế hoặc có break-glass audit/alert.
- [ ] Credential, runner, workflow và permission được thu hồi khi pipeline ngừng sử dụng.
- [ ] Kiểm thử chỉ chạy trên repository, runner, registry và target thuộc phạm vi được phê duyệt.

## Kết luận

Deployment pipeline là đường tin cậy nối source control với production và thường có quyền đọc mã, truy cập secret, tạo artifact và thay đổi runtime. Bề mặt tấn công trải từ trigger, workflow, runner, dependency, identity, secret đến registry, approval và deployment target. Bảo vệ pipeline cần phân tách môi trường và vai trò, cô lập runner, giới hạn token, dùng workload identity ngắn hạn, kiểm soát dependency, tạo artifact bất biến có provenance/SBOM/signature và xác minh bằng chứng trước khi deploy. Approval phải gắn với đúng artifact digest; deployment principal chỉ có quyền trên tài nguyên được giao; migration và rollback cần kế hoạch riêng. Khi có thể liên kết commit, build, artifact, approval và runtime bằng audit evidence, tổ chức có thể phát hiện thay đổi trái phép, giới hạn blast radius và chứng minh production đang chạy đúng artifact đã được phê duyệt.
