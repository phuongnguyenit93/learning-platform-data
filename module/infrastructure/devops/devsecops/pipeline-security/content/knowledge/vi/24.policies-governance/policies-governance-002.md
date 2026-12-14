# Thiết lập mức bảo vệ tối thiểu cho các nhóm pipeline

Trong module `DEVSECOPS_PIPELINE_SECURITY`, các pipeline có mục đích và mức độ rủi ro khác nhau. Job kiểm tra pull request chạy mã chưa được tin cậy; pipeline build tạo artifact; pipeline release ký và publish package; pipeline triển khai có thể thay đổi production; pipeline hạ tầng có thể cấp quyền cloud hoặc thay đổi mạng. Áp dụng một cấu hình duy nhất cho mọi pipeline thường dẫn tới hai vấn đề: luồng ít rủi ro bị cấp quyền quá rộng, còn luồng đặc quyền không có đủ kiểm soát cần thiết.

Quản trị pipeline cần xác định các nhóm pipeline, đặt một mức bảo vệ tối thiểu cho từng nhóm và kiểm tra việc tuân thủ liên tục. Mức tối thiểu là ngưỡng bắt buộc để một pipeline được phép chạy trong trust domain tương ứng. Chủ sở hữu có thể bổ sung kiểm soát theo rủi ro, nhưng không tự ý bỏ các yêu cầu nền tảng. Mọi ngoại lệ phải có phạm vi, người phê duyệt, lý do, biện pháp giảm thiểu và thời hạn.

Nguyên tắc cốt lõi là **phân loại pipeline theo nguồn mã, quyền có thể sử dụng và tác động của đầu ra; sau đó áp dụng baseline kiểm soát phù hợp và xác minh bằng policy có thể kiểm tra được**. Tên stage hoặc label runner không đủ để quyết định mức tin cậy. Một job được gọi là `test` vẫn cần kiểm soát đặc quyền nếu nó có thể đọc secret production hoặc ghi vào registry phát hành.

## 1. Mục tiêu của baseline bảo vệ

Baseline là tập yêu cầu bảo mật tối thiểu được tổ chức phê duyệt cho một nhóm pipeline. Nó tạo ra ngưỡng chung để các nhóm phát triển, nền tảng, security và vận hành hiểu rõ điều kiện được phép chạy, phát hành và triển khai.

Baseline cần giúp trả lời:

- Pipeline thuộc nhóm nào và vì sao?
- Source, workflow definition và người kích hoạt có mức tin cậy nào?
- Job chạy trên runner nào, với identity và permission nào?
- Secret nào có thể được truy cập và theo cơ chế nào?
- Artifact có được định danh bằng digest và kiểm chứng provenance không?
- Security gate nào là bắt buộc, kết quả được gắn với đối tượng nào?
- Hành động nào cần approval độc lập?
- Log/evidence nào phải được lưu và ai có thể thay đổi chúng?
- Ai chịu trách nhiệm duy trì baseline và xử lý drift?

Baseline không phải danh sách khuyến nghị tùy chọn. Các kiểm soát được đánh dấu bắt buộc phải được thực thi trước khi pipeline nhận quyền tương ứng. Ví dụ, pipeline không có quyền deploy production không cần credential production, nhưng vẫn phải chứng minh không thể lấy credential đó từ runner, metadata service hoặc job khác.

## 2. Phân loại pipeline theo trust và tác động

Phân loại phải dựa trên cả nguồn đầu vào lẫn quyền hiệu lực. Một pipeline có thể thuộc nhiều nhóm; khi đó áp dụng baseline nghiêm ngặt nhất cho từng hành động hoặc tách pipeline thành các phần có ranh giới rõ ràng.

| Nhóm pipeline | Mục đích | Nguồn đầu vào điển hình | Tác động/quyền cần xem xét |
|---|---|---|---|
| Validation không tin cậy | Kiểm tra PR, fork và branch thử nghiệm | Source chưa được merge/review | Chạy code tùy ý trong sandbox; không có quyền production |
| Trusted CI/build | Build từ protected branch hoặc commit đã review | Source và workflow được bảo vệ | Đọc dependency, tạo artifact ứng viên và evidence |
| Release/publish | Ký, đóng gói và phát hành artifact | Artifact đã build và release metadata | Ghi registry/package repository, tạo release record |
| Deployment | Đưa artifact vào staging/production | Digest và release record đã xác minh | Thay đổi workload, traffic, config hoặc dữ liệu |
| Infrastructure/IaC | Provision và thay đổi hạ tầng | Terraform/manifest/module đã review | IAM, network, cluster, secret store và resource cloud |
| Scheduled/maintenance | Scan định kỳ, cleanup, rotation, inventory | Schedule và cấu hình quản trị | Có thể đọc nhiều resource hoặc thực hiện thao tác nền |
| Shared/reusable workflow | Cung cấp logic pipeline dùng chung | Caller từ nhiều repository/project | Có thể kế thừa input, secret và quyền từ caller |
| Emergency/break-glass | Xử lý sự cố khẩn cấp | Incident/change request được phê duyệt | Quyền tạm thời, tác động cao và yêu cầu hậu kiểm |

### Phân loại theo hành động thực tế

Một pipeline validation có thể được xếp vào nhóm đặc quyền nếu runner của nó có cloud instance role hoặc quyền ghi registry. Một pipeline build có thể cần mức bảo vệ cao hơn nếu ký artifact hoặc cấp provenance được dùng để deploy. Phân loại theo khả năng thực tế của identity và tài nguyên, không dựa vào tên workflow, thư mục hay stage.

### Không gộp trust domain khác nhau

Nếu một workflow chứa job untrusted, job publish và job deploy, hãy tách chúng thành workflow hoặc execution boundary riêng. Nếu chưa thể tách, phải chứng minh permission, runner, secret và artifact handoff giữa các job được cô lập. Không để job có quyền cao thực thi script do job untrusted tạo ra.

## 3. Mô hình các mức bảo vệ

Có thể sử dụng các mức sau để quản trị tập trung. Tên mức là quy ước tổ chức; cần ánh xạ vào control thực tế của nền tảng.

| Mức | Mô tả | Ví dụ nhóm |
|---|---|---|
| P0 — Sandbox | Mã chưa tin cậy, không có secret hoặc quyền tác động môi trường thật | PR/fork validation |
| P1 — Trusted build | Workflow/source được bảo vệ, tạo artifact và bằng chứng có thể truy vết | Main branch CI/build |
| P2 — Release authority | Có quyền ký hoặc publish artifact, tạo release metadata | Package/image release |
| P3 — Environment change | Có thể thay đổi staging/production hoặc dữ liệu/hạ tầng | Deployment, IaC apply |
| P4 — Platform control | Quản trị runner, CI platform, IAM, secret policy hoặc shared control plane | Runner fleet/admin automation |

Mức cao hơn bổ sung yêu cầu về identity, approval, separation of duties, audit và khả năng khôi phục. Mức P0 không có nghĩa là không cần bảo mật; nó yêu cầu cô lập mạnh vì source có thể do attacker kiểm soát. Mức P4 không mặc nhiên đáng tin hơn; nó có quyền rộng nên cần kiểm soát chặt nhất.

### Áp dụng mức cao nhất cho capability

Nếu một pipeline vừa build vừa publish, nó phải đáp ứng baseline P2 cho bước publish. Nếu job publish chỉ nhận artifact từ job build khác, có thể tách thành pipeline P1 và P2 để giảm quyền trong từng execution context. Nếu pipeline có thể thay đổi IAM hoặc runner fleet, áp dụng P4 cho các bước đó.

## 4. Các lớp kiểm soát chung cho mọi nhóm

Một số yêu cầu áp dụng cho tất cả pipeline, dù mức P0 hay P4:

- Mỗi pipeline có owner, mục đích, nhóm phân loại và environment scope.
- Workflow definition và dependency quan trọng có nguồn rõ ràng, được review và version hóa.
- Permission mặc định tối thiểu; không cấp secret hoặc token nếu job không cần.
- Runner có inventory, patching, isolation và lifecycle được quản lý.
- Artifact, report và cache có scope, retention và access policy xác định.
- Security gate có kết quả rõ ràng; lỗi scanner hoặc thiếu evidence không tự chuyển thành pass.
- Log/audit có thể truy vết actor, source revision, workflow, runner, artifact và deployment.
- Thay đổi baseline, policy hoặc ngoại lệ có review và audit.
- Có quy trình xử lý sự cố, thu hồi credential và cô lập runner.

Các yêu cầu này là nền. Những pipeline có quyền publish, deploy hoặc quản trị cần bổ sung các kiểm soát theo nhóm bên dưới.

## 5. Baseline P0 cho validation không tin cậy

Pipeline P0 chạy pull request, fork hoặc source chưa được review. Giả định contributor có thể sửa mọi file trong repository, bao gồm build script, test, dependency manifest và workflow file trong phạm vi trigger cho phép.

**P0 — Untrusted code**

Yêu cầu tối thiểu:

- Chạy trên runner ephemeral hoặc sandbox có ranh giới filesystem/process/network rõ ràng.
- Không cấp production secret, signing key, publish token, cloud admin identity hoặc deploy role.
- Token CI chỉ có quyền đọc source cần thiết; không cấp write mặc định.
- Không mount Docker socket, host credential, cloud metadata identity hoặc kubeconfig đặc quyền.
- Giới hạn network egress; chỉ mở endpoint cần thiết cho dependency/test.
- Tách cache và artifact namespace khỏi pipeline trusted/release.
- Không cho P0 ghi baseline security, release metadata, policy hoặc artifact trusted.
- Không dùng output, dotenv hoặc artifact P0 làm lệnh/approval cho pipeline đặc quyền.
- Hủy runner sau job hoặc xác minh cleanup trước khi tái sử dụng.
- Log run ID, source repository/ref/SHA, actor và runner identity.

Nếu test cần dịch vụ bên ngoài, dùng tài khoản test và dữ liệu giả lập. Nếu cần package registry credential để tải dependency, cấp read-only credential có thời hạn ngắn, chỉ cho registry/package cụ thể và không để credential nằm trong cache hoặc artifact.

### Những điều kiện phải chặn

- Job yêu cầu secret production hoặc identity có thể truy cập production.
- Job chạy trên runner được bảo vệ nhưng workflow/ref không nằm allowlist.
- Job có thể ghi cache mà release job sẽ restore.
- Job có thể thay đổi security gate, baseline hoặc approval record.
- Runner cleanup thất bại nhưng máy vẫn được đưa vào pool tin cậy.

## 6. Baseline P1 cho trusted CI/build

P1 build từ protected branch hoặc source revision đã được review. Mục tiêu là tạo artifact ứng viên và evidence đáng tin để bước release có thể xác minh.

**P1 — Trusted build**

Yêu cầu tối thiểu:

- Trigger chỉ nhận protected ref hoặc release candidate đã xác minh.
- Workflow, reusable workflow, action/plugin và runner image được pin hoặc quản lý qua version đã review.
- Build environment có inventory toolchain, OS image và dependency resolution.
- Dependency được khóa bằng lockfile/checksum; base image được định danh bằng digest.
- Chạy test và security scan bắt buộc trên source/artifact hiện tại.
- Kết quả scan gắn với source SHA, artifact digest, scanner version và policy version.
- Tạo SBOM và provenance theo schema được tổ chức chấp nhận.
- Artifact lưu trong repository có access control; digest được ghi nhận.
- Chỉ cấp credential đọc dependency cần thiết; không cấp publish/deploy credential trong build job nếu không cần.
- Log run/job/runner identity, source revision, artifact digest và gate decision.

P1 không được coi tag hoặc branch name là định danh bất biến. Ghi commit SHA và workflow revision thực tế. Nếu build được tạo lại hoặc dependency resolve khác, artifact mới phải có digest và evidence mới.

### Cache trong P1

Chỉ cache dependency hoặc build intermediate có thể tái tạo và đã xác minh nội dung. Cache key phải bao gồm các input ảnh hưởng đến kết quả; cache hit không được bỏ qua security gate. Cache writer/reader phải cùng trust domain hoặc có xác minh integrity và policy riêng.

## 7. Baseline P2 cho release và publish

P2 có quyền ký hoặc publish package, container image, chart hay release asset. Đây là quyền có thể đưa phần mềm tới người dùng hoặc làm nguồn đầu vào cho deploy.

**P2 — Release authority**

Yêu cầu tối thiểu:

- Chỉ nhận artifact từ P1 trusted build hoặc nguồn build được allowlist.
- Xác minh provenance, builder identity, source commit và subject digest trước khi ký/publish.
- Kiểm tra security gate, SBOM, license policy và release policy hiện hành.
- Tách pull credential khỏi publish credential; publish credential chỉ cấp trong job phát hành.
- Dùng signing service/KMS hoặc workload identity; tránh private key dài hạn trên runner.
- Ghi nhận signer identity, key ID, artifact digest, release ID và thời điểm ký.
- Không publish nếu digest thay đổi sau khi evidence được tạo.
- Bảo vệ tag/release version khỏi ghi đè; bật immutability nếu registry hỗ trợ.
- Có approval hoặc release authorization theo mức rủi ro.
- Lưu audit event cho push, tag mutation, delete, signing và release creation.

Pipeline P2 không được rebuild source tùy ý trong lúc publish nếu release policy yêu cầu promote artifact đã build. Nếu buộc phải đóng gói lại, coi kết quả là artifact mới và chạy lại kiểm tra/provenance phù hợp.

## 8. Baseline P3 cho deployment và thay đổi môi trường

P3 có thể thay đổi workload, cấu hình, traffic, dữ liệu hoặc hạ tầng ứng dụng. Quyền triển khai cần gắn với artifact cụ thể và target cụ thể.

**P3 — Environment change**

Yêu cầu tối thiểu:

- Chỉ deploy artifact digest đã được P2 hoặc release authority xác minh.
- Xác minh provenance, scan evidence, SBOM, policy và release record trước khi cấp quyền.
- Approval độc lập cho production; approval phải gắn với digest, environment và phạm vi thay đổi.
- Dùng runner/pool riêng, ưu tiên ephemeral; không chạy build/test source chưa tin cậy trong job deploy.
- Dùng OIDC/workload identity hoặc credential ngắn hạn; role chỉ có quyền trên service/namespace/account cần thiết.
- Tách identity staging và production.
- Không checkout hoặc thực thi deployment script do pull request kiểm soát.
- Validate manifest, chart, parameter và target theo allowlist/policy.
- Có health check, rollout strategy, rollback plan và audit deployment.
- Ghi source SHA, artifact digest, approval ID, actor, deployment identity và resource target.

Database migration, DNS, traffic routing và thay đổi secret cần được phân loại riêng theo blast radius. Có thể yêu cầu approval bổ sung hoặc quy trình change management độc lập.

## 9. Baseline P4 cho platform control và runner administration

P4 quản lý nền tảng có thể ảnh hưởng nhiều repository hoặc pipeline: runner fleet, CI organization, IAM, secret manager, shared workflow, policy engine và log backend.

Yêu cầu tối thiểu:

- Tách tài khoản quản trị và workload identity; không dùng chung identity admin cho job build/deploy.
- Quản trị cấu hình qua code đã review, có approval và audit trail.
- MFA và access review cho người quản trị; quyền admin có thời hạn khi phù hợp.
- Thay đổi runner image, registration token, network, service account và labels phải có change record.
- Thay đổi secret policy, OIDC trust và signing policy cần review độc lập.
- Log được gửi ra kho ngoài quyền quản trị runner/CI; bảo vệ integrity và retention.
- Có backup/restore, rollback và quy trình break-glass được kiểm toán.
- Phân tách duties giữa người sửa policy, người approve và người vận hành hệ thống.
- Kiểm tra drift định kỳ và cảnh báo khi control bị giảm hoặc audit source bị ngắt.
- Thử nghiệm phục hồi runner/control plane trong môi trường riêng.

Không chạy pipeline tự động với quyền admin rộng chỉ vì pipeline thuộc nhóm platform. Nếu một tác vụ cần quyền quản trị, tách bước có quyền đó, xác định target và giới hạn thời gian.

## 10. Baseline cho scheduled và maintenance pipeline

Pipeline chạy theo lịch thường không có người quan sát trực tiếp. Nó có thể đọc nhiều repository, quét nhiều account hoặc rotate credential, nên cần identity và scope rõ ràng.

- Schedule được quản lý bởi owner; thay đổi lịch/trigger có audit.
- Identity chỉ có quyền với tập resource được khai báo.
- Job có concurrency/idempotency control để tránh chạy trùng hoặc xung đột.
- Secret được cấp ngắn hạn và chỉ trong step cần thiết.
- Scan/report ghi timestamp, data snapshot và policy version.
- Job có timeout, retry limit và xử lý lỗi rõ ràng.
- Không tự động sửa baseline hoặc policy khi chỉ phát hiện drift.
- Hành động ghi/xóa/rotate cần approval hoặc policy automation đã được phê duyệt.
- Có alert khi schedule bị tắt, job không chạy, log mất hoặc kết quả bất thường.

Một scheduled scan chỉ có giá trị nếu coverage và dữ liệu đầu vào được ghi nhận. Một cleanup job có thể xóa artifact hoặc cache; cần retention policy và allowlist resource trước khi bật quyền delete.

## 11. Baseline cho reusable/shared pipeline

Reusable workflow hoặc shared library có thể được gọi từ nhiều project. Một thay đổi nhỏ có thể ảnh hưởng toàn tổ chức.

- Có owner và repository nguồn được bảo vệ.
- Caller được allowlist; input contract có schema/version.
- Action/library được pin revision hoặc digest đã review.
- Không kế thừa toàn bộ secret/permission nếu không cần.
- Không cho caller ít tin cậy yêu cầu identity hoặc target vượt quyền policy.
- Có test compatibility và security regression trước khi phát hành version mới.
- Thay đổi quyền, trigger, artifact handoff và default behavior cần review security.
- Version release có changelog, migration plan và rollback path.
- Theo dõi consumer đang dùng version nào và cảnh báo version không còn hỗ trợ.

Reusable workflow không được trở thành confused deputy: nó phải xác minh caller, source, artifact và quyền target thay vì dùng quyền cao của chính nó để thực hiện mọi yêu cầu caller gửi tới.

## 12. Ma trận kiểm soát tối thiểu theo nhóm

Ma trận sau là điểm bắt đầu để xây policy. `Bắt buộc` nghĩa là gate phải từ chối khi thiếu kiểm soát; `Theo ngữ cảnh` cần được quyết định bằng risk assessment và ghi rõ lý do.

| Kiểm soát | P0 Validation | P1 Build | P2 Release | P3 Deploy | P4 Platform |
|---|---|---|---|---|---|
| Owner và inventory | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Source/ref protection | Theo ngữ cảnh | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Workflow/action pinning | Bắt buộc với action bên ngoài | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Permission tối thiểu | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Không có production secret | Bắt buộc | Bắt buộc trừ nhu cầu được duyệt | Bắt buộc scope hẹp | Cấp sau policy/approval | Không dùng trong workload thường |
| Runner isolation | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| Dependency integrity | Bắt buộc | Bắt buộc | Xác minh | Xác minh artifact | Bắt buộc cho toolchain |
| Test và security scan | Theo scope | Bắt buộc | Xác minh evidence | Xác minh evidence | Scan control/config |
| SBOM/provenance | Theo policy | Tạo | Xác minh | Xác minh | Bảo vệ trust root |
| Artifact digest | Theo artifact | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc cho change |
| Approval độc lập | Không | Theo ngữ cảnh | Theo release risk | Bắt buộc cho production | Bắt buộc cho control change |
| Audit trail | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc, retention cao hơn |
| Rollback/recovery | Hủy runner | Rebuild | Revoke/purge release | Rollback/mitigate | Restore control plane |

Ma trận phải được chuyển thành policy cụ thể cho nền tảng. Không để các ô “theo ngữ cảnh” trở thành mặc định bỏ qua; owner cần ghi decision, risk rationale và ngày review.

## 13. Định nghĩa policy dưới dạng dữ liệu

Policy nên mô tả nhóm pipeline, yêu cầu, mức bắt buộc, nguồn bằng chứng, owner và hành vi khi vi phạm. Giữ policy tách khỏi workflow để thay đổi baseline có review và có thể áp dụng đồng nhất.

Ví dụ policy YAML:

```yaml
apiVersion: security.example.internal/v1
kind: PipelineBaseline
metadata:
  name: pipeline-protection-baseline
  version: 3
spec:
  groups:
    validation-untrusted:
      level: P0
      required:
        isolated_runner: true
        ephemeral_runner: true
        token_permissions: read_only
        production_secrets: forbidden
        trusted_cache_write: forbidden
        trusted_baseline_write: forbidden

    trusted-build:
      level: P1
      required:
        protected_source: true
        pinned_workflows: true
        dependency_integrity: true
        tests_and_scans: true
        artifact_digest: true
        provenance: true
        sbom: true

    release:
      level: P2
      required:
        verify_provenance: true
        verify_security_evidence: true
        short_lived_publish_identity: true
        immutable_artifact_reference: true
        signing_audit: true

    production-deploy:
      level: P3
      required:
        approved_release: true
        digest_bound_approval: true
        dedicated_runner: true
        workload_identity: true
        protected_environment: true
        rollback_plan: true

    platform-control:
      level: P4
      required:
        separation_of_duties: true
        privileged_change_review: true
        immutable_audit: true
        configuration_drift_detection: true
        recovery_test: true
```

Đây là schema minh họa, không phải định dạng chuẩn của một policy engine cụ thể. Cần định nghĩa JSON Schema hoặc equivalent, versioning, default behavior và cách map evidence. Với policy không nhận diện được group hoặc thiếu field bắt buộc, kết quả phải là `UNKNOWN/REVIEW` hoặc `DENY` theo rủi ro; không tự động gán P0 để giảm yêu cầu.

### Policy phải có owner và version

Mỗi policy document cần có owner, approver, version, ngày hiệu lực, phạm vi áp dụng, lịch review và reference tới test. Không sửa policy production trực tiếp bằng tay mà không có change record. Lưu digest/version policy đã áp dụng trong mỗi run để có thể tái hiện quyết định.

## 14. Enforcement ở đâu?

Policy hiệu quả cần được thực thi ở nhiều lớp. Chỉ kiểm tra YAML trong repository có thể bị vô hiệu hóa nếu người sửa workflow cũng có thể sửa bước kiểm tra.

Các lớp enforcement:

1. **Source control:** branch/tag protection, CODEOWNERS, required review và status check.
2. **CI admission:** xác định pipeline group, kiểm tra workflow/permission/runner/trigger trước khi chạy.
3. **Runner control plane:** chỉ cho job đủ trust chạy trên pool tương ứng; kiểm soát registration và image.
4. **Identity provider/IAM:** giới hạn OIDC subject/audience và quyền resource ở phía hệ thống đích.
5. **Artifact registry:** access control, immutable digest/tag policy, signature/provenance verification.
6. **Security gate:** scan/test/policy evaluation và freshness check trước release.
7. **Environment/release controller:** approval độc lập, target allowlist và digest-bound deployment.
8. **Audit/SIEM:** phát hiện drift, privilege escalation và việc mất telemetry.

### Không để pipeline tự kiểm tra rồi tự miễn trừ

Nếu workflow có thể sửa policy checker, bỏ required status hoặc ghi exception cho chính nó, enforcement không độc lập. Giữ policy ở repository/service được bảo vệ, dùng required check do hệ thống tin cậy quản lý và kiểm tra quyền thay đổi cấu hình từ control plane.

## 15. Xác định trạng thái tuân thủ

Mỗi pipeline cần có trạng thái rõ ràng:

- `COMPLIANT`: tất cả kiểm soát bắt buộc được xác minh.
- `NON_COMPLIANT`: có kiểm soát bắt buộc thất bại.
- `EXCEPTION`: có ngoại lệ hợp lệ, còn hiệu lực và đúng phạm vi.
- `UNKNOWN`: thiếu dữ liệu, chưa phân loại hoặc không xác minh được evidence.
- `NOT_APPLICABLE`: kiểm soát không liên quan và có lý do được phê duyệt.

Không coi `UNKNOWN` là `COMPLIANT`. Không dùng `NOT_APPLICABLE` nếu chỉ vì pipeline chưa triển khai control. `EXCEPTION` phải được hiển thị riêng và có expiry. Báo cáo tổng hợp cần cho biết số pipeline không tuân thủ, unknown, exception sắp hết hạn và pipeline chưa được inventory.

### Gate theo hành động

Một pipeline có thể được phép chạy test nhưng không được publish hoặc deploy. Vì vậy, trạng thái tuân thủ nên gắn với capability/action. Ví dụ P1 có thể build artifact ứng viên nhưng P2 release gate từ chối nếu provenance thiếu. P3 deploy gate kiểm tra lại digest và approval tại thời điểm deploy.

## 16. Quản trị ngoại lệ

Ngoại lệ chỉ được dùng khi có lý do cụ thể và rủi ro còn lại được chấp nhận bởi người có thẩm quyền. Không tạo exception chung cho cả repository nếu vấn đề chỉ áp dụng một job hoặc một môi trường.

Một exception cần:

- Control bị miễn trừ và pipeline/job/resource cụ thể.
- Lý do kỹ thuật hoặc nghiệp vụ, cùng bằng chứng hỗ trợ.
- Risk assessment: likelihood, impact, exposure và compensating control.
- Owner chịu trách nhiệm khắc phục.
- Approver độc lập, phù hợp mức rủi ro.
- Ngày bắt đầu, expiry và lịch review.
- Điều kiện thu hồi sớm, ví dụ threat mới hoặc quyền tăng.
- Audit reference và cách áp dụng trong policy engine.

Không cho người gửi pull request tự phê duyệt exception cho thay đổi của mình. Exception cho secret access không nên tự động miễn trừ runner isolation; mỗi control có rủi ro riêng.

### Hết hạn và gia hạn

Khi exception hết hạn, policy quay về trạng thái không tuân thủ cho đến khi control được khôi phục hoặc exception mới được phê duyệt. Không tự động gia hạn vì owner chưa hoàn tất công việc. Gia hạn cần đánh giá lại threat, compensating controls và tiến độ remediation.

## 17. Quản trị thay đổi baseline

Baseline có thể cần thay đổi khi nền tảng, threat landscape hoặc yêu cầu tuân thủ thay đổi. Thay đổi phải có quy trình versioned.

1. Đề xuất thay đổi với lý do, scope và threat/control mapping.
2. Phân tích tác động tới từng pipeline group và consumer.
3. Xác định migration path, thời hạn và hành vi với pipeline chưa tuân thủ.
4. Viết test cho policy mới và negative cases.
5. Review bởi owner nền tảng và security; yêu cầu separation of duties cho thay đổi đặc quyền.
6. Phát hành policy version mới và thông báo consumer.
7. Áp dụng theo rollout plan; ghi nhận policy version từng run.
8. Theo dõi drift, false positive và exception phát sinh.
9. Thu hồi version cũ sau thời gian chuyển tiếp được phê duyệt.

Không thay đổi ngưỡng security gate hoặc permission default trực tiếp để làm giảm số pipeline fail. Nếu thay đổi có thể làm giảm bảo vệ, cần risk acceptance rõ ràng và approval phù hợp.

## 18. Đánh giá tuân thủ và phát hiện drift

Đánh giá một lần khi tạo pipeline là chưa đủ. Cấu hình có thể thay đổi qua UI, API, template update, runner registration hoặc secret manager.

Các hoạt động liên tục:

- Quét inventory pipeline và đối chiếu với registry/owner.
- Đọc workflow definition, include/reusable workflow và effective permission.
- Kiểm tra runner pool, image digest, labels và trust scope.
- Đối chiếu secret access policy và OIDC trust conditions.
- Kiểm tra action/plugin pinning và dependency integrity.
- Xác minh security gate, scan evidence, provenance và artifact policy.
- So sánh branch protection, environment approval và release settings với baseline.
- Kiểm tra audit source còn hoạt động và log đủ correlation.
- Phát hiện exception hết hạn và pipeline không còn owner.

Drift cần được phân loại: thay đổi đã phê duyệt, thay đổi chưa được phê duyệt, thay đổi do platform update, hoặc sai lệch do inventory/policy mapping. Không tự động chấp nhận drift chỉ vì pipeline vẫn chạy thành công.

### Drift có thể xuất hiện ngoài source control

Ví dụ: admin thêm runner label qua UI, cloud role được mở rộng trực tiếp, secret scope bị đổi trong console hoặc environment reviewer bị xóa. Git diff không thấy những thay đổi này. Cần lấy trạng thái từ control plane và so sánh với baseline đã phê duyệt.

## 19. Rollout baseline mà không tạo khoảng trống kiểm soát

Triển khai baseline trên nhiều repository cần có thứ tự và trạng thái rõ ràng.

- Inventory toàn bộ pipeline và owner; phân loại theo capability.
- Xác định baseline hiện tại và khoảng trống theo nhóm.
- Ưu tiên pipeline có quyền production, publish, signing, IAM hoặc runner administration.
- Chạy assessment/report-only trong thời gian giới hạn để phát hiện lỗi mapping.
- Sửa các vi phạm có rủi ro cao trước khi bật required enforcement.
- Bật enforcement theo nhóm và theo capability, không nới quyền mặc định.
- Theo dõi false positive, exception và tác động vận hành.
- Đặt deadline cho pipeline còn thiếu control; escalate khi quá hạn.
- Kiểm tra lại sau khi đổi runner, workflow template hoặc policy engine.

Report-only không được cấp quyền mới hoặc cho phép pipeline đặc quyền chạy mà không có kiểm soát hiện hữu. Với production deploy, giữ các gate đang hoạt động trong thời gian chuyển đổi. Có thể triển khai policy mới song song để đánh giá, nhưng không tắt control cũ trước khi control mới được xác minh.

## 20. Ownership và trách nhiệm

Baseline chỉ có hiệu lực khi biết ai chịu trách nhiệm thiết kế, triển khai, phê duyệt và vận hành.

| Vai trò | Trách nhiệm |
|---|---|
| Platform engineering | Xây control plane, runner isolation, workflow template và policy enforcement |
| Product/service owner | Khai báo pipeline, dữ liệu, target và risk context; khắc phục vi phạm |
| Security engineering | Định nghĩa baseline, threat model, security gate và review exception |
| IAM/cloud owner | Quản lý OIDC trust, role, secret policy và resource permission |
| Release manager | Kiểm tra release record, approval và artifact identity |
| Audit/compliance | Kiểm tra evidence, retention, separation of duties và exception history |
| Incident response | Điều tra drift, credential exposure và pipeline compromise |

Mỗi pipeline cần owner cá nhân/nhóm và escalation contact. Shared workflow, runner pool và policy engine cần owner cấp nền tảng. Không để một team vừa sửa policy, tự phê duyệt ngoại lệ và tự kiểm toán việc tuân thủ của chính mình.

## 21. Ví dụ GitHub Actions: áp dụng permission baseline

Ví dụ dưới đây minh họa workflow validation P0 với quyền read-only. Action SHA là placeholder phải thay bằng commit SHA đầy đủ đã review.

```yaml
name: pr-validation

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Test untrusted change
        run: ./ci/test.sh
      - name: Scan source
        run: ./ci/scan-source.sh
```

Runner phải ephemeral và không có production secret, deploy role, Docker socket hoặc cloud instance credential. `ubuntu-latest` chỉ là runner label; nếu dùng self-hosted runner, cần pool P0 được bảo vệ và không chia sẻ host với job đặc quyền. Workflow file trong PR là input có thể bị sửa, do đó permission mặc định và repository/environment policy phải được kiểm soát ngoài PR.

## 22. Ví dụ GitHub Actions: tách release và deploy

Release job nên nhận artifact đã được build, kiểm tra provenance rồi mới cấp publish identity. Deploy job cần environment protection và identity riêng.

```yaml
name: protected-release

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-release:
    runs-on: [self-hosted, trusted-build-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify source and artifact evidence
        run: /opt/pipeline/bin/verify-build-evidence

  publish:
    needs: verify-release
    runs-on: [self-hosted, release-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify digest and publish
        run: /opt/pipeline/bin/verify-and-publish

  deploy-production:
    needs: publish
    environment: production
    runs-on: [self-hosted, production-deploy-ephemeral]
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release and deploy same digest
        run: /opt/pipeline/bin/verify-and-deploy
```

Đây là cấu trúc minh họa, không phải workflow có thể triển khai nguyên trạng. Các executable phải nằm trong runner image/tooling được quản lý và không lấy từ source chưa tin cậy. Mỗi pool cần được giới hạn repository/ref và có image digest/inventory. Environment `production` cần required reviewers và branch/tag restrictions. OIDC trust policy phải ràng buộc workflow/ref/environment/audience; `id-token: write` chỉ cấp trong job cần dùng. Thực tế nên chuyển artifact/digest/provenance qua release store có xác minh thay vì dựa vào workspace chung giữa job.

## 23. Ví dụ GitLab CI: phân nhóm runner và protected environment

GitLab hỗ trợ runner tags, protected branches/environments và deployment approvals tùy phiên bản/gói. Ví dụ cấu trúc:

```yaml
stages:
  - validate
  - build
  - deploy

validate_pr:
  stage: validate
  tags: [ephemeral-untrusted]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan-source.sh

trusted_build:
  stage: build
  tags: [trusted-build]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build-and-attest.sh

production_deploy:
  stage: deploy
  tags: [production-deploy-ephemeral]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: manual
    - when: never
  environment:
    name: production
  script:
    - /opt/trusted-deploy/bin/verify-and-deploy
```

Ví dụ cần cấu hình protected runner và environment ở cấp GitLab; `when: manual` không tự tạo approval độc lập. Kiểm tra semantics `rules`, protected variables, job token và runner theo version đang dùng. Job deploy phải xác minh artifact digest/provenance và lấy identity ngắn hạn sau approval; không dùng workspace hoặc artifact từ merge request pipeline.

## 24. Ví dụ policy check trước khi cho phép deploy

Pseudocode sau mô tả logic admission cho P3:

```python
def allow_production_deploy(pipeline, release, policy):
    return all([
        pipeline.group == "production-deploy",
        pipeline.source_ref_is_protected,
        pipeline.workflow_revision in policy.allowed_workflows,
        pipeline.runner_pool in policy.production_runner_pools,
        release.provenance_verified,
        release.subject_digest == release.requested_digest,
        release.security_evidence_current,
        release.approval.matches(
            digest=release.requested_digest,
            environment="production",
        ),
        release.deployment_identity_scope == policy.allowed_resource_scope,
    ])
```

Đây là pseudocode. Hệ thống thật phải xác minh chữ ký/claim từ nguồn tin cậy, không tin các boolean do caller gửi. `source_ref_is_protected`, `provenance_verified` và `approval.matches` phải được tính bởi control plane/verifier độc lập. Nếu thiếu dữ liệu hoặc không xác minh được, không cho deploy.

## 25. Kiểm thử baseline và policy enforcement

Policy cần test cả trường hợp hợp lệ và các cách vượt ranh giới.

| Kịch bản | Kết quả mong đợi |
|---|---|
| PR/fork yêu cầu production secret | P0 bị từ chối hoặc secret không được cấp |
| P0 cố ghi trusted cache/baseline | Bị chặn bởi access control |
| P1 chạy từ branch không bảo vệ | Không được xếp trusted build |
| Action/reusable workflow dùng mutable ref | Policy cảnh báo hoặc từ chối theo baseline |
| Dependency checksum không khớp | Build/gate thất bại |
| Scan report thiếu source SHA hoặc digest | Không đủ evidence để release |
| P2 publish bằng token dài hạn | Policy từ chối hoặc yêu cầu chuyển sang short-lived identity |
| Artifact digest thay đổi sau signing | Phải tạo evidence/ký lại và đánh giá lại |
| P3 không có approval cho đúng digest | Deploy bị chặn |
| P3 dùng staging role cho production | IAM/resource policy từ chối |
| P4 thay runner image ngoài change process | Drift alert và runner bị quarantine theo policy |
| Exception hết hạn | Trạng thái chuyển NON_COMPLIANT |
| Policy engine không truy cập được | Hành động đặc quyền fail closed |
| Audit source mất heartbeat | Telemetry alert và không coi là compliance pass |
| Reusable workflow caller không allowlist | Request bị từ chối |

### Kiểm thử effective permission

Đọc cấu hình YAML chưa đủ. Chạy thử trong sandbox để xác nhận token thực tế, OIDC claim, runner identity và quyền trên registry/cloud. Kiểm tra cả quyền kế thừa từ project/group, instance role, mounted credential và network path. Một job không khai báo secret vẫn có thể lấy credential từ host nếu runner cấu hình sai.

### Kiểm thử policy regression

Mỗi lần thay policy cần chạy test fixtures đại diện cho P0–P4. Bao gồm unknown group, missing evidence, stale report, expired exception, untrusted artifact, mutable action reference và drift. Giữ test kết quả trước/sau để phát hiện policy thay đổi ngoài dự kiến.

## 26. Metrics và báo cáo quản trị

Đo cả độ bao phủ lẫn chất lượng enforcement:

- Tỷ lệ pipeline được inventory và có owner.
- Tỷ lệ pipeline được phân loại theo capability/trust group.
- Tỷ lệ P0 không có production secret/privileged identity.
- Tỷ lệ P1 có source SHA, artifact digest, SBOM và provenance.
- Tỷ lệ P2 dùng short-lived publish identity và artifact immutable.
- Tỷ lệ P3 có approval digest-bound, runner riêng và audit đầy đủ.
- Tỷ lệ P4 có separation of duties, drift detection và recovery test.
- Số pipeline `NON_COMPLIANT`, `UNKNOWN` và `EXCEPTION` theo group.
- Số exception sắp hết hạn/quá hạn và thời gian remediation trung bình.
- Số lần policy engine fail-open/fail-closed hoặc mất telemetry.
- Số deployment bị chặn do provenance, digest, approval hoặc identity mismatch.
- Thời gian từ phát hiện drift tới containment/remediation.

Không tối ưu số pipeline compliant bằng cách hạ mức phân loại hoặc tạo exception rộng. Theo dõi cả số lượng pipeline chưa được inventory; pipeline không có owner là rủi ro quản trị.

## 27. Các lỗi quản trị thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Một baseline cho mọi pipeline | Thiếu kiểm soát ở deploy hoặc cấp quyền thừa cho PR | Phân loại theo trust và capability |
| Phân loại theo tên stage | Job có quyền thật bị xếp sai mức | Đánh giá identity và tác động thực tế |
| P0 dùng runner persistent chung | Code PR ảnh hưởng job sau | Ephemeral isolation và teardown |
| P1 build nhưng không ghi provenance | Release không chứng minh được nguồn | Tạo attestation gắn digest/source/workflow |
| P2 dùng publish key dài hạn | Credential dễ bị đánh cắp và tái sử dụng | OIDC/signing service và scope hẹp |
| P3 approval chỉ theo release name | Artifact có thể đổi sau approval | Approval gắn digest và target |
| P4 tự sửa policy và tự duyệt | Không có separation of duties | Review độc lập và audit ngoài control plane |
| Ngoại lệ không có expiry | Tạm thời trở thành vĩnh viễn | Owner, approver, scope và hạn bắt buộc |
| Chỉ đánh giá lúc onboarding | Drift ngoài source control không được phát hiện | Continuous assessment và control-plane audit |
| Policy engine lỗi nhưng pipeline vẫn pass | Enforcement fail-open | Fail closed cho hành động đặc quyền |
| Report-only kéo dài vô hạn | Baseline không bao giờ được áp dụng | Deadline, owner và escalation |
| Dashboard chỉ đếm compliant | Unknown/exception bị che khuất | Báo cáo đầy đủ trạng thái và coverage |

## 28. Checklist triển khai baseline

- [ ] Inventory mọi pipeline, workflow, runner pool, shared workflow và owner.
- [ ] Phân loại theo source trust, effective permission, artifact authority và environment impact.
- [ ] Định nghĩa mức P0–P4 hoặc taxonomy tương đương và mapping rõ ràng.
- [ ] Có control baseline bắt buộc cho từng nhóm.
- [ ] P0 không có production secret/identity, trusted cache write hoặc quyền thay baseline.
- [ ] P1 dùng protected source, dependency integrity, test/scan, artifact digest, SBOM và provenance.
- [ ] P2 xác minh evidence, dùng publish identity ngắn hạn và artifact immutability.
- [ ] P3 dùng runner riêng, approval gắn digest, identity scope hẹp và rollback plan.
- [ ] P4 có separation of duties, audit integrity, drift detection và recovery test.
- [ ] Scheduled/shared pipeline có owner, scope, contract và quyền rõ ràng.
- [ ] Policy có schema/version, owner, approver, effective date và test suite.
- [ ] Enforcement nằm ở control plane/registry/IAM/environment phù hợp, không chỉ trong workflow tự kiểm tra.
- [ ] Trạng thái COMPLIANT/NON_COMPLIANT/EXCEPTION/UNKNOWN/NOT_APPLICABLE được định nghĩa.
- [ ] Exception có risk rationale, compensating control, owner, approver và expiry.
- [ ] Có continuous drift assessment, telemetry gap detection và incident process.
- [ ] Rollout có deadline, migration plan, escalation và không tắt control hiện hữu quá sớm.

## 29. Câu hỏi tự đánh giá

1. Tổ chức đang có những nhóm pipeline nào và phân loại dựa trên quyền hiệu lực hay tên workflow?
2. Pipeline P0 có thể truy cập secret, runner hoặc cache của pipeline trusted không?
3. P1 có thể chứng minh artifact được tạo từ source/workflow nào và đã qua gate nào không?
4. P2 có thể publish hoặc ký artifact chưa được xác minh không?
5. P3 approval có ràng buộc với digest, environment và deployment parameters cụ thể không?
6. P4 có tách người thay đổi policy, người phê duyệt và người kiểm toán không?
7. Policy enforcement có nằm ngoài quyền sửa của workflow đang được đánh giá không?
8. Khi policy engine hoặc audit source lỗi, pipeline đặc quyền xử lý thế nào?
9. Ngoại lệ nào đang tồn tại, ai sở hữu và khi nào hết hạn?
10. Có thể chứng minh trạng thái tuân thủ hiện tại bằng evidence từ control plane và hệ thống đích không?

Thiết lập mức bảo vệ tối thiểu cho các nhóm pipeline giúp tổ chức áp dụng quyền và kiểm soát phù hợp với rủi ro của từng luồng. Khi taxonomy dựa trên trust và capability, baseline được thực thi độc lập, ngoại lệ có thời hạn và drift được theo dõi liên tục, mọi pipeline đều có một ngưỡng bảo vệ rõ ràng trước khi được phép tạo artifact, phát hành hoặc thay đổi môi trường.
