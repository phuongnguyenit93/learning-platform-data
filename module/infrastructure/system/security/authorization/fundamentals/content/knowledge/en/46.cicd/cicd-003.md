# Environment approval: phê duyệt môi trường trong CI/CD an toàn

## 1. Mục tiêu bài học

Trong CI/CD, một thay đổi có thể vượt qua build và test nhưng vẫn chưa được phép triển khai vào staging, production hoặc môi trường chứa dữ liệu nhạy cảm. **Environment approval** là cổng kiểm soát yêu cầu người hoặc nhóm có thẩm quyền xem xét và chấp thuận một lần triển khai vào môi trường được bảo vệ trước khi pipeline tiếp tục.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phê duyệt môi trường là một dạng kiểm soát authorization cho **hành động triển khai và thay đổi hệ thống**. Nó liên hệ với mô hình **subject – action – resource – context**:

- **Subject:** người phê duyệt, người yêu cầu triển khai, service account hoặc pipeline identity.
- **Action:** triển khai release, áp dụng migration, thay đổi IAM policy, phát hành cấu hình hoặc rollback.
- **Resource:** môi trường đích, ứng dụng, cluster, subscription/project/account hoặc tập tài nguyên được thay đổi.
- **Context:** commit, artifact digest, kết quả kiểm thử, thời điểm, mức rủi ro, ticket, người thực hiện và trạng thái môi trường.

Sau bài học, người học có thể:

- Giải thích approval gate khác gì với build/test pass, authentication và quyền IAM của cloud.
- Thiết kế protected environment, approver group, separation of duties và quy tắc phê duyệt theo mức rủi ro.
- Ràng buộc quyết định phê duyệt với đúng commit, artifact, cấu hình, môi trường và thời hạn.
- Bảo vệ workflow/pipeline khỏi việc tự sửa hoặc bỏ qua gate, kể cả từ pull request không đáng tin.
- Kết hợp approval với policy-as-code, workload identity federation, quyền triển khai tối thiểu và audit.
- Kiểm thử các trường hợp tự phê duyệt, thay artifact sau approval, approval hết hạn, bypass và deploy sai môi trường.

**Nguyên tắc cốt lõi:** chỉ cho pipeline thực hiện hành động triển khai khi đúng principal, đúng action, đúng môi trường và đúng bản phát hành đã được kiểm tra/phê duyệt. Approval là một phần của authorization cho thay đổi; nó không thay thế authorization ở runtime của ứng dụng.

## 2. Approval nằm ở đâu trong luồng CI/CD?

Một pipeline thường có các bước:

1. Nhận thay đổi từ repository hoặc nguồn artifact.
2. Build và kiểm thử.
3. Scan dependency, image, IaC và policy.
4. Đóng gói artifact bất biến và tạo bằng chứng provenance.
5. Đưa bản phát hành tới environment gate.
6. Người có thẩm quyền xem xét và phê duyệt hoặc từ chối.
7. Pipeline nhận credential triển khai có scope phù hợp và phát hành đúng artifact.
8. Xác minh sau triển khai, ghi audit và theo dõi.

~~~mermaid
flowchart TD
    C[Commit / release request] --> B[Build + unit/integration tests]
    B --> S[Security scan + policy checks]
    S --> A[Artifact bất biến + digest]
    A --> G{Environment approval}
    G -->|Reject / expired| X[Dừng pipeline]
    G -->|Approve đúng release| I[Nhận deployment identity]
    I --> D[Deploy đúng environment]
    D --> V[Smoke test / verify]
    V --> L[Audit + monitoring]
~~~

Approval nằm **sau khi có đủ thông tin để đánh giá release** và **trước khi cấp khả năng triển khai vào môi trường đích**. Nếu phê duyệt diễn ra trước khi build xong, người duyệt có thể chưa biết artifact thực tế, kết quả scan hoặc thay đổi cuối cùng. Nếu credential production được cấp cho job trước approval, một job khác có thể dùng credential đó để bỏ qua cổng.

### 2.1. Approval không phải là build pass

| Cơ chế | Điều nó chứng minh | Điều nó không tự chứng minh |
| --- | --- | --- |
| Build thành công | Mã có thể biên dịch/đóng gói theo pipeline | Release được phép vào production |
| Automated tests pass | Các test đã chạy đạt kỳ vọng | Không còn rủi ro hoặc đã được chủ sở hữu chấp thuận |
| Security/policy scan pass | Không phát hiện vi phạm theo bộ quy tắc đã chạy | Mọi thay đổi đều phù hợp nghiệp vụ và có người chịu trách nhiệm |
| Environment approval | Principal có thẩm quyền đã chấp thuận release trong phạm vi được mô tả | Artifact không bị thay đổi sau phê duyệt hoặc quyền runtime đã đúng |
| Cloud IAM permission | Deployment identity được phép gọi các cloud API nhất định | Người yêu cầu đã được phê duyệt cho release cụ thể |
| Runtime authorization | Người dùng/service được thao tác trên dữ liệu theo policy ứng dụng | Pipeline được phép thay đổi production |

Các cơ chế này bổ sung cho nhau. Một release production cần cả kiểm tra tự động, phê duyệt phù hợp, credential triển khai có giới hạn và xác minh sau triển khai.

### 2.2. Approval là một quyết định có ngữ cảnh

Một yêu cầu phê duyệt nên thể hiện tối thiểu:

| Thuộc tính | Ví dụ |
| --- | --- |
| Người yêu cầu | `alice@example.internal` |
| Hành động | `deploy` hoặc `apply_database_migration` |
| Môi trường đích | `production` |
| Ứng dụng/dịch vụ | `documents-api` |
| Commit | SHA đầy đủ của source đã build |
| Artifact | Digest của image/package |
| Cấu hình | Digest hoặc version của manifest/IaC |
| Bằng chứng | Link tới test, scan, SBOM, provenance và change ticket |
| Rủi ro | Thay đổi IAM, schema, dữ liệu hoặc downtime |
| Thời hạn | Approval chỉ có hiệu lực trong cửa sổ triển khai xác định |

Nếu nội dung request chỉ ghi “Deploy now?” mà không xác định artifact và môi trường, người duyệt khó biết chính xác họ đang cấp phép cho việc gì.

## 3. Subject, action, resource và context của approval

| Thành phần authorization | Áp dụng trong CI/CD |
| --- | --- |
| **Subject** | Người gửi release, approver group, pipeline/job identity, service account triển khai |
| **Action** | `deploy`, `promote`, `rollback`, `apply_migration`, `change_iam_policy` |
| **Resource** | Environment `staging`/`production`, ứng dụng, cluster, project, subscription, account hoặc resource scope |
| **Context** | Commit SHA, artifact digest, branch/tag, scan status, ticket, thời điểm, người tạo/người duyệt, risk level |

**RBAC:** chỉ nhóm `production-approvers` hoặc `security-reviewers` được phê duyệt một số loại thay đổi. Role cần gắn với môi trường và action cụ thể; thành viên nhóm developer không mặc nhiên được phê duyệt production.

**ABAC:** có thể yêu cầu approver thuộc nhóm vận hành, release gắn ticket đã được duyệt, branch thuộc protected branch, scan không có finding vượt ngưỡng, artifact được build từ commit đã review và thời điểm triển khai nằm trong maintenance window.

**Separation of duties:** người tạo thay đổi không tự phê duyệt chính thay đổi của mình khi chính sách yêu cầu độc lập. Với thay đổi IAM, secrets, encryption hoặc kiểm soát bảo mật, có thể cần thêm security/platform reviewer.

**Least privilege:** approver chỉ được chấp thuận release vào môi trường được giao; pipeline identity chỉ được triển khai loại tài nguyên cần thiết. Người phê duyệt không nhất thiết phải có credential quản trị cloud, và deployment identity không cần quyền quản lý thành viên approver.

### 3.1. Ma trận phê duyệt theo rủi ro

Đây là chính sách minh họa; tổ chức cần điều chỉnh theo mức độ quan trọng và quy trình thay đổi:

| Loại thay đổi | Kiểm tra tự động | Người/nhóm phê duyệt | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Deploy staging thông thường | Unit, integration, scan cơ bản | Có thể tự động theo policy | Artifact được tạo từ branch được bảo vệ |
| Deploy production ứng dụng | Test, scan, provenance, smoke plan | Release approver độc lập | Commit và digest cố định |
| Database migration có rủi ro | Migration test, backup/rollback plan | Owner dịch vụ + DBA/Platform | Xác nhận cửa sổ và tương thích |
| Thay đổi IAM hoặc trust policy | Policy lint, privilege escalation analysis | Security/IAM reviewer | Diff effective permission và thời hạn |
| Thay secrets/encryption | Secret/config validation | Security/platform approver | Rotation và rollback plan |
| Emergency rollback | Artifact đã biết tốt, kiểm tra health | Incident commander hoặc emergency approver | Ghi lý do, thời hạn và review hậu kiểm |

Không phải mọi thay đổi đều cần cùng số người duyệt. Mục tiêu là gắn độ độc lập và bằng chứng với rủi ro thực tế, không biến approval thành thao tác hình thức.

## 4. Bảo vệ environment và approver

### 4.1. Protected environment

Một environment được bảo vệ nên có:

- Danh sách approver hoặc group được phép chấp thuận.
- Quy tắc số lượng người duyệt tối thiểu và separation of duties nếu cần.
- Thời gian chờ hoặc cửa sổ triển khai khi phù hợp.
- Required checks: build, test, security scan, policy check, artifact provenance.
- Secrets và deployment credentials chỉ khả dụng cho job đã qua gate.
- Quy tắc từ chối, hủy hoặc hết hạn approval.
- Audit cho ai yêu cầu, ai duyệt/từ chối, duyệt lúc nào và release nào.

Tên gọi và mức hỗ trợ khác nhau giữa GitHub Environments, GitLab protected environments, Azure DevOps approvals/checks và các hệ thống CI/CD khác. Cần kiểm tra khả năng thật của nền tảng, quyền quản trị cấu hình gate và các trường hợp bypass; không giả định một tùy chọn UI đồng nghĩa mọi workflow đều bị bảo vệ.

### 4.2. Ai có thể thay đổi gate?

Một rủi ro thường bị bỏ quên là người phát triển không được tự phê duyệt production nhưng lại có thể sửa workflow để bỏ bước approval. Vì vậy cần bảo vệ cả **pipeline definition và môi trường**:

1. Bảo vệ branch chứa workflow, pipeline template, IaC và policy.
2. Yêu cầu review độc lập cho thay đổi vào các file kiểm soát release, role và environment.
3. Không cho pull request không đáng tin chạy job có quyền truy cập production secrets.
4. Quản trị environment/approver list bằng nhóm quản trị hẹp, audit thay đổi và kiểm tra định kỳ.
5. Nếu nền tảng cho phép bypass, giới hạn người có thể bypass và yêu cầu lý do/audit; không để bypass trở thành đường phát hành bình thường.

### 4.3. Approval phải gắn với artifact bất biến

Giả sử người duyệt xem image `documents-api:release-42`, nhưng tag đó bị ghi đè sau khi approval. Pipeline có thể triển khai image khác với image đã được duyệt.

Do đó:

- Build artifact một lần và promote cùng artifact qua các môi trường.
- Dùng digest bất biến (ví dụ image digest), không chỉ dựa vào tag có thể thay đổi.
- Gắn approval với commit SHA, artifact digest, cấu hình và environment đích.
- Nếu artifact, config, migration hoặc target environment thay đổi sau approval, yêu cầu đánh giá/phê duyệt lại theo policy.
- Kiểm tra chữ ký/provenance và nguồn build; bảo vệ registry và quyền ghi artifact.

~~~mermaid
flowchart LR
    SRC[Protected commit] --> BUILD[Build once]
    BUILD --> DIGEST[Image/package digest]
    DIGEST --> TEST[Tests + scans + provenance]
    TEST --> STAGE[Promote digest to staging]
    STAGE --> VERIFY[Staging verification]
    VERIFY --> APPROVE[Production approval binds digest + environment]
    APPROVE --> PROD[Promote same digest to production]
~~~

Approval chỉ có ý nghĩa nếu hệ thống bảo đảm job thực thi đúng artifact và cấu hình đã được chấp thuận. Nếu có thay đổi quan trọng sau khi duyệt, approval cũ không còn đại diện cho nội dung mới.

## 5. Cấp deployment identity sau approval

Pipeline cần credential để triển khai, nhưng credential production không nên xuất hiện trong mọi job. Một mô hình tốt là **job kiểm thử không có quyền production**, còn deployment job chỉ nhận identity sau khi gate được thông qua.

~~~mermaid
sequenceDiagram
    participant P as Pipeline
    participant G as Environment gate
    participant H as Human approver
    participant ID as Identity provider / STS
    participant C as Cloud API
    P->>P: Build, test, scan, tạo artifact digest
    P->>G: Yêu cầu deploy digest vào production
    G->>H: Hiển thị release, diff, evidence
    H-->>G: Approve hoặc reject
    alt Approved và còn hiệu lực
        G-->>P: Cho phép deployment job tiếp tục
        P->>ID: Exchange identity theo trust đã giới hạn
        ID-->>P: Credential tạm thời, scope hẹp
        P->>C: Deploy đúng artifact và resource
        C-->>P: Kết quả
    else Rejected hoặc expired
        G-->>P: Dừng pipeline
    end
~~~

**Workload identity federation** giúp pipeline đổi identity token của CI provider lấy credential cloud tạm thời, tránh lưu access key dài hạn. Trust policy cần ràng buộc issuer, audience, repository/project, branch, workflow/environment và subject claim theo cơ chế provider hỗ trợ.

Approval không nên được biểu diễn bằng một boolean client có thể gửi (`approved=true`) rồi backend tin ngay. Gate phải được xác minh bởi hệ thống CI/CD hoặc một service đáng tin; deployment job chỉ tiếp tục khi nhận trạng thái approval hợp lệ gắn với release cụ thể.

### 5.1. Phân biệt người duyệt với deployment principal

| Principal | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| Release requester | Đề xuất phát hành | Tạo yêu cầu; không tự cấp credential production |
| Human approver | Xem xét và chấp thuận/từ chối | Quyền quyết định trong phạm vi environment được giao |
| CI orchestration identity | Điều phối job | Đọc trạng thái gate và khởi chạy job theo policy |
| Deployment workload identity | Gọi cloud API triển khai | Chỉ quyền cần cho ứng dụng/resource/environment tương ứng |
| Runtime application identity | Phục vụ request production | Quyền runtime riêng; không có quyền deploy |

Không dùng deployment identity làm runtime identity nếu chúng cần quyền khác nhau. Runtime API có thể cần đọc object/secret; deployment job có thể cần cập nhật service, image hoặc cấu hình. Gộp hai identity sẽ tăng blast radius khi một credential bị lộ.

## 6. Quy trình phê duyệt an toàn

### 6.1. Trước khi gửi yêu cầu

Pipeline tự động thu thập:

- Commit SHA và branch/tag nguồn.
- Artifact digest, chữ ký và provenance.
- Kết quả test, security scan, dependency/SBOM và IaC policy.
- Danh sách thay đổi, migration, IAM diff và tác động dự kiến.
- Environment đích, cửa sổ triển khai và kế hoạch rollback.
- Ticket/change record và chủ sở hữu chịu trách nhiệm.

Các bằng chứng phải được lưu ở vị trí có kiểm soát, có thể truy xuất và gắn đúng với release. Không chỉ đưa một link tới trang build chung có thể trỏ sang lần chạy khác.

### 6.2. Khi approver xem xét

Người duyệt cần trả lời:

1. Tôi có đúng vai trò và phạm vi để phê duyệt môi trường này không?
2. Commit, artifact digest và cấu hình có đúng bản đã review/test không?
3. Các required checks có hoàn tất và finding có được xử lý theo policy không?
4. Thay đổi có ảnh hưởng IAM, secret, network, encryption, database hoặc tenant boundary không?
5. Có kế hoạch rollback/backup và người chịu trách nhiệm khi triển khai lỗi không?
6. Thời điểm triển khai có phù hợp maintenance window và trạng thái dịch vụ không?

Nếu thiếu bằng chứng, người duyệt từ chối hoặc yêu cầu bổ sung; không phê duyệt dựa trên tên release hay lời nhắn “đã test”.

### 6.3. Sau khi approve

- Gate ghi quyết định, approver, thời điểm, release identity và lý do.
- Pipeline kiểm tra approval còn hiệu lực, đúng environment và digest.
- Job lấy credential tạm thời sau gate; credential chỉ có quyền triển khai cần thiết.
- Job xác minh target resource trước khi thay đổi.
- Sau deploy, chạy smoke/health checks và ghi kết quả.
- Nếu cần rollback, rollback cũng là một action có policy; có thể dùng luồng khẩn cấp riêng với audit và hậu kiểm.

### 6.4. Approval có thời hạn và có thể hết hiệu lực

Approval cần được ràng buộc vào **cửa sổ triển khai**. Một phê duyệt từ tuần trước không nên tự động còn hiệu lực nếu artifact, cấu hình, trạng thái incident hoặc policy đã đổi.

Hãy xác định:

- TTL/cửa sổ sử dụng của approval.
- Điều kiện làm approval mất hiệu lực: digest/config thay đổi, branch bị thu hồi, scan mới phát hiện finding, environment đang incident hoặc ticket đóng.
- Có được dùng một approval cho nhiều lần retry deploy hay không.
- Khi rollback, có thể dùng artifact đã biết tốt nào và ai được chấp thuận.
- Quy trình phê duyệt lại khi pipeline bị tạm dừng quá lâu.

## 7. Ví dụ cấu hình pipeline ở mức khái niệm

Đoạn YAML sau mô tả **logic tổng quát**, không phải cú pháp có thể chạy nguyên xi trên mọi CI provider. Mỗi nền tảng có cách khai báo protected environment, required reviewers, approval checks, secret scope và identity federation riêng.

~~~yaml
pipeline:
  build:
    permissions:
      repository: read
    steps:
      - checkout_protected_commit
      - build_artifact
      - run_tests
      - scan_dependencies_and_iac
      - publish_immutable_artifact
      - record_digest_and_provenance

  deploy_staging:
    needs: [build]
    environment: staging
    identity: staging-deployer
    steps:
      - verify_artifact_digest
      - deploy
      - smoke_test

  deploy_production:
    needs: [build, deploy_staging]
    environment:
      name: production
      required_approval: production-approvers
      approval_ttl: 2h
      bind_to:
        - commit_sha
        - artifact_digest
        - config_digest
        - environment
    identity: production-deployer
    steps:
      - verify_approval_is_current
      - verify_artifact_provenance
      - obtain_short_lived_deployment_identity
      - deploy_same_digest
      - verify_health
~~~

Điểm quan trọng là **job build/test không có quyền production**, staging và production có identity tách biệt, production job phụ thuộc vào approval, và trước deploy phải kiểm tra lại digest/provenance. Nếu provider không hỗ trợ ràng buộc approval với digest theo cách khai báo trên, cần thiết kế một gate/service có thẩm quyền hoặc cơ chế promotion tương đương; không giả định `environment: production` tự bảo vệ mọi workflow.

## 8. Những lỗi approval thường gặp

| Lỗi | Vì sao nguy hiểm | Cách phòng tránh |
| --- | --- | --- |
| Người tạo tự approve thay đổi | Thiếu separation of duties | Quy định approver độc lập cho môi trường/rủi ro phù hợp |
| Approval chỉ gắn tên tag | Tag có thể bị ghi đè | Gắn digest và provenance bất biến |
| Có thể sửa workflow để bỏ gate | Người viết pipeline tự bỏ kiểm soát | Protected branch, review cho pipeline, quyền quản trị gate riêng |
| Secret production có sẵn trong build job | Job chưa duyệt có thể triển khai | Chỉ cấp secret/identity sau gate |
| Approver group quá rộng | Người không có trách nhiệm có thể cấp quyền | Group theo environment và action, review thành viên định kỳ |
| Approval không hết hạn | Release cũ có thể được phát hành trong bối cảnh khác | TTL và điều kiện invalidation |
| Bypass không audit | Không biết ai bỏ qua và vì sao | Giới hạn bypass, lý do bắt buộc, log và hậu kiểm |
| Một approval dùng cho mọi môi trường | Dễ triển khai nhầm staging/production | Approval gắn environment cụ thể |
| Pipeline identity có quyền admin | Workflow bị chiếm quyền gây ảnh hưởng toàn cloud | Least privilege, tách deploy/runtime, scope resource |
| Tin boolean `approved` do client gửi | Có thể giả mạo trạng thái phê duyệt | Kiểm tra trạng thái gate từ nguồn đáng tin |
| Pull request không tin cậy đọc secret | Mã do attacker kiểm soát lấy credential | Không cấp secret/privileged runner cho job untrusted |
| Chỉ test approval UI | Không chứng minh job thật bị chặn | Test pipeline execution và cloud API bằng principal thật trong sandbox |

**Bypass khẩn cấp:** đôi khi rollback hoặc hotfix cần bỏ qua một bước bình thường. Đường khẩn cấp phải có principal được chỉ định, action/resource giới hạn, lý do bắt buộc, audit không thể sửa tùy tiện và hậu kiểm trong thời hạn quy định. Không dùng tài khoản admin dùng chung hoặc một biến pipeline để vô hiệu hóa toàn bộ approval.

## 9. Kiểm thử authorization cho environment approval

Kiểm thử không chỉ xác nhận màn hình có nút Approve. Cần chứng minh một pipeline/job **không thể thực hiện hành động triển khai** khi chưa được duyệt hoặc approval không còn hợp lệ.

### 9.1. Ma trận test

| Trường hợp | Kỳ vọng |
| --- | --- |
| Release hợp lệ, checks pass, approver đúng nhóm duyệt | Pipeline tiếp tục tới deployment |
| Không có approval | Production job không chạy, không có production credential |
| Approver không thuộc group/scope | Không chấp nhận approval |
| Người yêu cầu tự phê duyệt khi policy cấm | Bị từ chối |
| Approval cho staging được dùng cho production | Bị từ chối |
| Artifact digest thay đổi sau approval | Approval mất hiệu lực hoặc yêu cầu duyệt lại |
| Config/IaC digest thay đổi | Yêu cầu đánh giá/phê duyệt lại theo policy |
| Approval hết TTL | Job không được triển khai |
| Security scan hoặc required check thất bại | Gate không cho tiếp tục |
| Pull request sửa workflow để bỏ gate | Protected pipeline review/chính sách chặn thay đổi |
| Job build cố lấy production secret | Không có quyền/secret trong job |
| Workload identity dùng sai repository/audience | Federation/trust từ chối |
| Deployment identity thử gán role admin | Cloud IAM từ chối |
| Bypass khẩn cấp hợp lệ | Chỉ action được giới hạn; có lý do và audit |
| Deploy đúng digest vào đúng environment | Thành công; audit gắn release và actor |

### 9.2. Kiểm thử ba lớp

**Lớp 1 – Policy/configuration:** kiểm tra branch protection, environment approver list, workflow permissions, secret scope, IaC policy và trust federation. Phát hiện thay đổi gate ngoài quy trình.

**Lớp 2 – Pipeline integration:** chạy pipeline thử nghiệm với principal requester/approver khác nhau; xác minh job bị chặn hoặc tiếp tục đúng trạng thái. Thay artifact/config sau approval để kiểm tra gate có phát hiện hay không.

**Lớp 3 – Cloud enforcement:** dùng deployment identity thật trong sandbox để thử action cần thiết và action ngoài phạm vi. Kiểm tra role assignment/policy không cho pipeline tự nâng quyền, và job không thể triển khai vào environment khác.

### 9.3. Test không có side effect

Khi approval bị từ chối hoặc hết hạn, assert:

- Không có deployment mới hoặc migration chạy.
- Không tạo/change resource ngoài dự kiến.
- Không phát hành production credential cho job không được duyệt.
- Không tạo release record thành công.
- Có audit DENY/REJECT/EXPIRED và correlation ID phù hợp.

Với test ALLOW, xác minh đúng digest, đúng environment, đúng principal và đúng tài nguyên đã được thay đổi. Chỉ assert pipeline màu xanh là chưa đủ.

## 10. Audit và bằng chứng phê duyệt

Một approval event nên lưu tối thiểu:

| Trường | Mục đích |
| --- | --- |
| Approval ID | Định danh quyết định |
| Requester / approver identity | Ai đề xuất và ai quyết định |
| Action / environment | Hành động và phạm vi được duyệt |
| Commit SHA / artifact digest / config digest | Bản phát hành được chấp thuận |
| Required checks và kết quả | Bằng chứng trước approval |
| Decision / reason | Approve, reject, expire hoặc bypass kèm lý do |
| Timestamp / expiry | Thời điểm và hiệu lực |
| Pipeline run / deployment ID | Liên kết đến thao tác thực tế |
| Policy/gate version | Quy tắc phê duyệt đã áp dụng |

Audit phải có kiểm soát truy cập, thời gian lưu, khả năng truy xuất và cơ chế bảo vệ khỏi sửa/xóa trái phép. Không ghi access token, private key, secret value hoặc dữ liệu nhạy cảm không cần thiết vào approval description/log.

Khi điều tra, nối chuỗi bằng chứng:

~~~text
Commit SHA
  -> Build run + test/scan
  -> Artifact digest + provenance
  -> Approval ID + approver + environment
  -> Deployment job + workload identity
  -> Cloud audit events + resource changes
  -> Post-deploy health result
~~~

Nhờ vậy, có thể trả lời không chỉ “ai bấm approve?” mà còn “người đó đã duyệt bản nào, job nào triển khai, identity nào gọi cloud API và resource nào thực sự thay đổi?”.

## 11. Bài thực hành: thiết kế approval cho production

**Bối cảnh:** một API quản lý tài liệu được build từ repository, đóng gói thành container image và deploy lên staging/production. Pipeline có quyền cập nhật service và một số resource cloud. Thay đổi IAM policy và database migration được xem là rủi ro cao.

Thực hiện:

1. Định nghĩa requester, approver, pipeline identity và deployment identity; tách role của người duyệt khỏi quyền gọi cloud API.
2. Thiết kế protected environment `production`: approver group, separation of duties, required checks, expiry và bypass khẩn cấp.
3. Bảo vệ workflow definition, IaC, policy và branch; xác định ai được thay đổi approver list.
4. Build artifact một lần, lưu digest/provenance và promote cùng digest qua staging rồi production.
5. Chỉ cấp workload identity production sau khi approval hợp lệ; ràng buộc trust vào repository/project, branch, environment và audience phù hợp.
6. Viết ma trận ít nhất 12 test, bao gồm self-approval, wrong approver, expired approval, changed digest, changed environment, bypass và privilege escalation.
7. Chạy pipeline trong sandbox; xác minh request bị từ chối không có credential/deployment side effect và approval hợp lệ chỉ deploy đúng artifact.
8. Thu thập audit event từ request tới cloud resource change; thử truy vết một release bằng Approval ID và digest.

**Tiêu chí đạt:** approval ràng buộc với đúng người, action, environment và artifact; job chưa duyệt không thể lấy credential production; pipeline không tự bỏ gate; thay đổi artifact/config buộc đánh giá lại; bypass được giới hạn và audit; cloud IAM của deployment identity không vượt nhu cầu triển khai.

### Câu hỏi tự kiểm tra

**1. Build và security scan đều pass, có thể tự động deploy production không?** Chỉ khi policy của tổ chức cho phép luồng đó. Nếu environment yêu cầu human approval, các check pass không thay thế quyết định của approver.

**2. Vì sao phải gắn approval với artifact digest thay vì tag?** Tag có thể bị thay nội dung; digest giúp xác định chính xác artifact được xem xét và triển khai.

**3. Approver có cần quyền admin cloud không?** Không. Họ cần quyền quyết định release trong phạm vi được giao; deployment identity riêng mới thực hiện cloud action với quyền tối thiểu.

**4. Có thể dùng approval staging cho production không?** Không nếu policy yêu cầu approval theo môi trường; scope của quyết định phải khớp target.

**5. Vì sao cần bảo vệ file workflow?** Vì người có thể sửa pipeline để bỏ gate, cấp secret hoặc đổi deployment identity có thể vượt qua chính quy trình approval.

**6. Approval hết hạn nhưng pipeline còn đang chờ thì sao?** Gate phải kiểm tra lại hiệu lực trước khi cấp credential/deploy; không dựa vào trạng thái đã approve trong quá khứ.

## 12. Ghi nhớ

**Environment approval** là một quyết định authorization cho hành động phát hành vào môi trường cụ thể. Quyết định đó phải có subject đủ thẩm quyền, action và resource rõ ràng, context đầy đủ, bằng chứng kiểm thử, hiệu lực có giới hạn và audit. Bảo vệ environment thôi chưa đủ nếu workflow có thể sửa để bỏ gate hoặc credential production đã có trước approval. Hãy kết hợp protected pipeline, separation of duties, artifact bất biến, workload identity ngắn hạn, least privilege và kiểm thử thực thi thật. Khi release hoặc ngữ cảnh thay đổi, phải đánh giá lại quyết định phê duyệt.

### Tài liệu tham khảo

- [GitHub Actions — Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [GitLab — Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [Azure DevOps — Approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals)
- [SLSA — Provenance](https://slsa.dev/spec/v1.0/provenance)
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
