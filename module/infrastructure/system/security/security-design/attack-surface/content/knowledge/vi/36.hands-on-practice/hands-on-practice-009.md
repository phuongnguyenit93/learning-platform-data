# Đánh giá supply chain surface: bài thực hành kiểm kê, phân tích và giảm rủi ro chuỗi cung ứng

## 1. Mục tiêu thực hành

Sau bài học, bạn có thể:

- Xác định phạm vi chuỗi cung ứng phần mềm từ source code tới artifact, triển khai và vận hành.
- Kiểm kê các tài sản, danh tính, công cụ, nhà cung cấp và trust relationship tham gia vào quá trình tạo phần mềm.
- Thu thập bằng chứng an toàn từ repository, dependency manifest, pipeline, registry, cloud và hệ thống triển khai.
- Vẽ sơ đồ luồng source, package, artifact, credential và quyền giữa các thành phần.
- Nhận diện entry point và attack path có thể dẫn tới thay đổi mã, thay thế artifact hoặc triển khai trái phép.
- Đánh giá rủi ro theo exposure, quyền, khả năng khai thác, phạm vi ảnh hưởng và khả năng phát hiện.
- Chọn control phù hợp ở từng giai đoạn của chuỗi cung ứng.
- Xây dựng kế hoạch khắc phục, tiêu chí kiểm chứng và hồ sơ bằng chứng.

## 2. Bối cảnh bài thực hành

### 2.1. Hệ thống giả định

Công ty Orchid Commerce phát triển nền tảng quản lý đơn hàng và thanh toán. Hệ thống được xây dựng từ nhiều repository, sử dụng thư viện bên ngoài, container image và pipeline tự động. Artifact được lưu trong registry riêng rồi triển khai lên Kubernetes production.

Chuỗi cung ứng hiện tại gồm:

- Git repository lưu source code và cấu hình.
- Tài khoản developer, maintainer và bot thực hiện commit, review và merge.
- CI runner thực thi test, build và package.
- Package registry công khai và registry nội bộ cung cấp dependency.
- Base image và build action được lấy từ nhà cung cấp bên ngoài.
- Container registry lưu image đã build.
- Hệ thống ký artifact và lưu metadata build.
- Deployment pipeline sử dụng cloud identity để triển khai.
- Kubernetes cluster chạy workload.
- Vendor cung cấp payment gateway, monitoring agent và thư viện tích hợp.
- Secret manager lưu token, API key và thông tin xác thực của workload.

Nhóm bảo mật nhận được ba tín hiệu:

1. Một package trong dependency graph có advisory mới.
2. Một pipeline dùng token có quyền đọc registry và triển khai nhiều namespace.
3. Một container image production không có SBOM gắn với digest được triển khai.

Mục tiêu là đánh giá bề mặt tấn công chuỗi cung ứng, xác định các đường có thể dẫn tới production và đề xuất control theo mức rủi ro.

### 2.2. Phạm vi đánh giá

Phạm vi bao gồm:

- Source repository, branch protection, pull request và quyền maintainer.
- Dependency trực tiếp, dependency bắc cầu, package registry và base image.
- CI workflow, runner, plugin, action và build environment.
- Secret, token, signing key và workload identity.
- Artifact, image registry, SBOM, signature và provenance.
- Deployment pipeline, cloud role và Kubernetes permission.
- Nhà cung cấp, dịch vụ SaaS và tích hợp có quyền truy cập dữ liệu hoặc môi trường.
- Monitoring, audit log và quy trình xử lý khi phát hiện compromise.

Không tự ý thay đổi repository, pipeline, quyền cloud hoặc production trong bài thực hành. Các bước kiểm kê và xác minh được thực hiện theo quyền đọc đã cấp; thử nghiệm kiểm soát chỉ diễn ra trong môi trường được phê duyệt.

### 2.3. Kết quả cần tạo

Cuối bài thực hành, nhóm cần có:

1. Supply chain asset inventory.
2. Sơ đồ trust relationship và luồng artifact.
3. Danh sách entry point và attack path.
4. Risk register có owner và mức ưu tiên.
5. Ma trận control hiện có, control còn thiếu và bằng chứng.
6. Kế hoạch khắc phục theo giai đoạn.
7. Kết quả xác minh và các rủi ro còn lại.

## 3. Bước 1 — Xác định tài sản trong chuỗi cung ứng

### 3.1. Chia chuỗi thành các giai đoạn

| Giai đoạn | Tài sản và hoạt động | Rủi ro điển hình |
|---|---|---|
| Plan | Yêu cầu, thiết kế, backlog, vendor selection | Yêu cầu hoặc nguồn cung không được đánh giá |
| Source | Repository, branch, commit, developer identity | Chiếm tài khoản, sửa source, bypass review |
| Dependency | Manifest, lockfile, package registry, base image | Package độc hại, dependency confusion, version bị ảnh hưởng |
| Build | CI runner, action, plugin, compiler, secret | Runner compromise, token lộ, build bị sửa |
| Package | Binary, container image, package archive | Artifact bị thay thế hoặc đóng gói thành phần không mong muốn |
| Verify | SBOM, signature, provenance, test report | Thiếu bằng chứng nguồn gốc hoặc xác minh sai |
| Release | Release approval, deployment identity, registry | Deploy nhầm digest hoặc dùng quyền quá rộng |
| Operate | Runtime, cluster, vendor integration, update channel | Runtime compromise, vendor access bị lạm dụng |
| Respond | Audit, incident process, revocation, rebuild | Không truy xuất được artifact và phạm vi ảnh hưởng |

Một chuỗi cung ứng có thể có nhiều nhánh. Ví dụ, frontend và backend dùng repository khác nhau nhưng cùng chia sẻ runner, package registry hoặc cloud deployment role. Cần nhận diện các thành phần dùng chung vì chúng có thể tạo blast radius lớn.

### 3.2. Lập inventory tài sản

Ghi các thuộc tính tối thiểu:

| Trường | Nội dung |
|---|---|
| Asset ID | Định danh nội bộ duy nhất |
| Asset name | Repository, runner, registry, image, service hoặc vendor |
| Stage | Source, dependency, build, package, release hoặc runtime |
| Owner | Nhóm chịu trách nhiệm |
| Environment | Development, staging, production |
| Identity | User, bot, service principal hoặc workload |
| Privileges | Quyền đọc, ghi, ký, phát hành hoặc triển khai |
| Trust source | Nguồn code, package, action, image hoặc vendor |
| Exposure | Public, internal, restricted hoặc isolated |
| Criticality | Tác động nếu tài sản bị chiếm |
| Evidence | Nguồn và thời điểm kiểm kê |
| Review date | Ngày cần xác minh lại |

### 3.3. Ví dụ inventory ban đầu

| Asset ID | Tài sản | Owner | Quyền hoặc vai trò | Mức quan trọng |
|---|---|---|---|---|
| SC-01 | Repository orders-api | Orders team | Source và release definition | Cao |
| SC-02 | Shared CI runner | DevOps | Build nhiều repository | Cao |
| SC-03 | Internal package registry | Platform team | Read/write package | Cao |
| SC-04 | Public package registry | External provider | Dependency source | Cao |
| SC-05 | Container registry | Platform team | Store và distribute image | Cao |
| SC-06 | Signing service | Security platform | Ký artifact | Rất cao |
| SC-07 | Deployment identity | SRE | Deploy vào production | Rất cao |
| SC-08 | Kubernetes production | Platform team | Runtime workload | Rất cao |
| SC-09 | Payment provider | Vendor owner | Xử lý giao dịch | Cao |
| SC-10 | Secret manager | Security platform | Cấp credential | Rất cao |

Bảng này là dữ liệu giả định. Khi đánh giá thật, cần thay bằng asset ID, owner và quyền được xác minh từ hệ thống quản lý tương ứng.

### 3.4. Tìm tài sản bị bỏ sót

Kiểm tra các nhóm sau:

- Repository archive, fork và mirror.
- Personal access token, deploy key và bot account.
- Runner tạm thời hoặc runner tự quản lý.
- Pipeline action, plugin và reusable workflow.
- Package được kéo qua dependency bắc cầu.
- Base image và image được tham chiếu bằng tag có thể thay đổi.
- Registry cache, artifact retention và release mirror.
- Signing key, certificate và key management service.
- Deployment credential, cloud role và Kubernetes service account.
- Vendor account, support access và integration token.
- Backup của source, artifact và secret configuration.

Một tài sản chỉ được đánh dấu retired khi owner xác nhận và các trust relationship liên quan đã được gỡ hoặc chuyển giao.

## 4. Bước 2 — Thu thập bằng chứng theo từng giai đoạn

### 4.1. Source repository

Kiểm tra bằng chứng:

- Repository owner và danh sách collaborator.
- Quyền admin, write, maintain và read.
- Branch protection và yêu cầu review.
- Commit signing hoặc cơ chế xác minh danh tính commit nếu áp dụng.
- Quyền tạo tag, release và sửa workflow.
- Bot account, deploy key và token.
- Audit log của thay đổi quyền và repository setting.
- Quy trình xử lý tài khoản nhân sự rời tổ chức.

Câu hỏi cần trả lời:

- Ai có thể thay đổi source và pipeline?
- Có thể merge code mà không cần review không?
- Ai có thể tạo release hoặc thay tag?
- Có token nào dùng chung hoặc không có owner?
- Thay đổi nhạy cảm có audit và cảnh báo không?

### 4.2. Dependency và package registry

Kiểm tra:

- Manifest và lockfile của từng module.
- Dependency trực tiếp và bắc cầu.
- Package name, namespace, version và nguồn tải.
- Registry priority, proxy và mirror.
- Package publish permission.
- Lifecycle script hoặc build hook.
- Version pinning và checksum verification.
- SBOM và advisory scan.

Cần phân biệt package được khai báo với package thực sự được đóng gói. Source scan có thể bỏ sót package hệ điều hành hoặc dependency được thêm trong build stage; vì vậy cần đối chiếu artifact và image cuối.

### 4.3. CI/CD và build environment

Kiểm tra:

- Workflow definition và quyền sửa workflow.
- Runner image, version, patch level và isolation.
- Action, plugin và reusable workflow.
- Token permission mặc định và permission theo job.
- Secret injection và thời gian tồn tại.
- Cache, artifact transfer và workspace cleanup.
- Approval gate cho production.
- Network egress từ runner.
- Log, audit và build provenance.

Câu hỏi cần trả lời:

- Job build có quyền deploy production không?
- Runner có dùng chung giữa code tin cậy và code chưa tin cậy không?
- Token có thể đọc secret ngoài phạm vi job không?
- Workflow có tải script hoặc action không pin version?
- Artifact có thể bị thay thế sau khi kiểm thử không?

### 4.4. Artifact và release

Kiểm tra:

- Artifact name, version và immutable digest.
- Registry permission và retention.
- SBOM gắn với đúng digest.
- Signature và verification policy.
- Provenance có liên kết source commit, workflow và builder không?
- Release approval và deployment record.
- Image tag có thể bị ghi đè hay không?
- Artifact được promote giữa môi trường theo cách nào?

Một chữ ký hợp lệ chỉ chứng minh artifact được ký bởi một key được chấp nhận. Cần xác minh key đó có thuộc builder được tin cậy, quy trình build có được bảo vệ và chữ ký gắn với đúng digest.

### 4.5. Vendor và dịch vụ bên ngoài

Kiểm kê:

- Dịch vụ và chức năng vendor cung cấp.
- Dữ liệu tổ chức gửi hoặc nhận.
- API key, OAuth grant, certificate và account được cấp.
- Quyền truy cập support hoặc remote administration.
- Cơ chế cập nhật agent, SDK và package.
- Thông báo security advisory và incident.
- SLA, retention, deletion và notification obligation.
- Subprocessor hoặc nhà cung cấp phụ thuộc.

Không mặc định vendor có chứng chỉ hoặc báo cáo kiểm toán là không có rủi ro. Cần xác định quyền truy cập thực tế, dữ liệu chia sẻ, cơ chế xác thực và khả năng thu hồi tích hợp.

## 5. Bước 3 — Vẽ trust relationship và luồng cung ứng

### 5.1. Sơ đồ chuỗi cung ứng

~~~mermaid
flowchart LR
    D[Developer identity] --> R[Source repository]
    R --> P[Pull request and review]
    P --> C[CI runner]
    C --> N[Package registry]
    N --> C
    C --> B[Build artifact]
    B --> S[SBOM and provenance]
    B --> K[Signing service]
    K --> V[Artifact verification]
    V --> G[Container registry]
    G --> L[Release pipeline]
    L --> I[Deployment identity]
    I --> Q[Kubernetes production]
    Q --> M[Runtime monitoring]
    X[External vendor] --> N
    X --> Q
~~~

Sơ đồ cần được mở rộng bằng các luồng credential và quyền. Ví dụ, runner có thể đọc secret manager, signing service chỉ được gọi từ job đã xác minh, còn deployment identity chỉ được phép triển khai artifact đã qua policy check.

### 5.2. Ghi trust relationship

| Trust relationship | Nguồn tin cậy | Quyền được cấp | Bằng chứng cần có |
|---|---|---|---|
| Developer → Repository | Danh tính nhân viên | Read, review, merge hoặc admin | Access list, MFA, audit |
| Repository → Runner | Workflow được phê duyệt | Kích hoạt build | Workflow policy, branch protection |
| Runner → Registry | Build identity | Pull dependency, push artifact | Token scope, registry audit |
| Runner → Signing service | Builder identity | Yêu cầu ký artifact | Signing policy, provenance |
| Registry → Deployment | Artifact identity | Pull image theo digest | Signature verification, digest record |
| Deployment → Cluster | Deployment identity | Cập nhật namespace | IAM/RBAC policy, audit |
| Vendor → Service | Vendor identity | API hoặc support access | Contract, token scope, access log |

Mỗi trust relationship cần có owner, mục đích, quyền tối thiểu, thời hạn và cách thu hồi.

### 5.3. Tìm trust boundary có rủi ro cao

Ưu tiên xem xét nơi:

- Dữ liệu hoặc artifact đi từ Internet vào hệ thống nội bộ.
- Code không tin cậy được thực thi trên runner có secret.
- Token có quyền vượt qua nhiều môi trường.
- Artifact được chuyển giữa registry mà không xác minh digest.
- Một service identity có thể tạo hoặc cấp credential khác.
- Vendor có quyền truy cập production hoặc dữ liệu nhạy cảm.
- Signing key có thể được gọi từ pipeline không được cô lập.

## 6. Bước 4 — Xác định entry point và attack path

### 6.1. Attack path A: dependency độc hại

1. Attacker kiểm soát hoặc phát hành package có tên gần giống dependency nội bộ.
2. Package manager chọn nguồn public do registry configuration không chặt.
3. Pipeline tải package trong lúc build.
4. Script cài đặt hoặc mã trong package chạy trong build environment.
5. Runner có quyền đọc secret hoặc ghi artifact.
6. Credential hoặc artifact có thể bị lạm dụng để tác động tới release.

Câu hỏi đánh giá:

- Package name và namespace có được xác định rõ không?
- Registry source có được ưu tiên và giới hạn không?
- Dependency có được pin và lock không?
- Lifecycle script có được review hoặc giới hạn không?
- Runner có secret và quyền vượt quá nhu cầu build không?

### 6.2. Attack path B: chiếm quyền repository

1. Tài khoản maintainer bị phishing hoặc token bị lộ.
2. Attacker thay đổi workflow hoặc dependency manifest.
3. Review gate bị bypass hoặc reviewer không nhận ra thay đổi nhạy cảm.
4. Pipeline build source đã bị thay đổi.
5. Artifact được phát hành với metadata hợp lệ về mặt kỹ thuật.
6. Release được triển khai nếu không có kiểm tra provenance và approval độc lập.

Cần kiểm tra branch protection, quyền workflow, review policy, token, audit log và cơ chế xác minh source commit.

### 6.3. Attack path C: runner compromise

1. Runner dùng chung thực thi job từ nhiều repository.
2. Một job không tin cậy khai thác quyền hoặc cấu hình runner.
3. Attacker truy cập workspace, cache hoặc secret được cấp cho job khác.
4. Token có thể được dùng để push package hoặc artifact.
5. Artifact bị thay đổi hoặc deployment identity bị lạm dụng.

Cần đánh giá isolation, ephemeral runner, job permission, cache boundary, secret injection và network egress.

### 6.4. Attack path D: artifact substitution

1. Artifact được build và kiểm thử.
2. Image được push lên registry bằng tag có thể thay đổi.
3. Một principal khác có quyền ghi đè tag hoặc manifest.
4. Deployment pipeline tham chiếu tag thay vì immutable digest.
5. Production tải image khác với image đã kiểm thử.

Control cần liên kết test result, SBOM, signature và deployment với cùng digest. Không chỉ kiểm tra tên tag hoặc version string.

### 6.5. Attack path E: lạm dụng vendor integration

1. Vendor account hoặc token bị compromise.
2. Token có scope rộng và thời hạn dài.
3. Attacker gọi API hoặc sử dụng support access.
4. Dữ liệu được truy cập hoặc cấu hình tích hợp bị thay đổi.
5. Tổ chức không phát hiện vì log vendor không được kết nối hoặc owner không rõ.

Cần giới hạn scope, dùng credential riêng, theo dõi hoạt động, định kỳ review quyền và có quy trình revoke.

## 7. Bước 5 — Đánh giá rủi ro chuỗi cung ứng

### 7.1. Các yếu tố đánh giá

Với mỗi attack path, đánh giá:

- **Exposure:** điểm vào có public, partner-facing hay chỉ nội bộ?
- **Trust:** nguồn hoặc danh tính được tin cậy dựa trên cơ chế nào?
- **Privilege:** quyền có thể đọc secret, ghi artifact hoặc deploy tới đâu?
- **Reachability:** thành phần dễ bị ảnh hưởng có được build hoặc triển khai không?
- **Integrity:** source, package và artifact có thể bị sửa hoặc thay thế không?
- **Traceability:** có thể xác định artifact đến từ commit, builder và workflow nào không?
- **Detection:** hành vi bất thường có được ghi log và cảnh báo không?
- **Recovery:** có thể revoke, rebuild, re-sign và redeploy nhanh không?

### 7.2. Risk register mẫu

| ID | Finding | Attack path | Tác động | Ưu tiên |
|---|---|---|---|---|
| SC-R01 | Shared runner có quyền đọc nhiều secret | Runner compromise | Lộ credential và mở rộng sang service khác | Cao |
| SC-R02 | Image deploy theo mutable tag | Artifact substitution | Production chạy artifact chưa được xác minh | Cao |
| SC-R03 | Thiếu SBOM gắn với image digest | Advisory mới không xác định được phạm vi | Chậm đánh giá và khắc phục | Trung bình / Cao |
| SC-R04 | Package registry source chưa pin | Dependency confusion | Mã không tin cậy vào build | Cao |
| SC-R05 | Vendor token scope rộng | Vendor credential compromise | Truy cập dữ liệu hoặc API ngoài nhu cầu | Cao |
| SC-R06 | Branch protection chưa bắt buộc review | Repository compromise | Thay đổi source hoặc workflow trái phép | Cao |

Mức ưu tiên là giả định ban đầu. Khi đánh giá thật, cần gắn finding với asset criticality, bằng chứng, exploitability và khả năng kiểm soát bù đắp.

### 7.3. Xác định blast radius

Đối với mỗi principal hoặc thành phần bị compromise, xác định:

- Repository, package và artifact có thể bị thay đổi.
- Secret, token và key có thể được đọc.
- Registry và namespace có thể ghi.
- Cluster hoặc môi trường có thể deploy.
- Tenant, dữ liệu và dịch vụ có thể bị tác động.
- Credential mới có thể được tạo.
- Các vendor hoặc đối tác có thể bị ảnh hưởng.

Một runner dùng chung có thể là rủi ro lớn hơn một package riêng lẻ vì runner kết nối tới nhiều nguồn tin cậy và giữ quyền thực thi trong pipeline.

## 8. Bước 6 — Chọn control theo từng lớp chuỗi cung ứng

### 8.1. Source và danh tính developer

- Bật MFA chống phishing cho tài khoản có quyền ghi hoặc quản trị.
- Bảo vệ branch và yêu cầu review cho thay đổi nhạy cảm.
- Tách quyền repository admin khỏi quyền merge thông thường.
- Hạn chế token và deploy key theo repository, scope và thời hạn.
- Yêu cầu review riêng cho workflow, dependency manifest và pipeline permission.
- Ghi audit và cảnh báo thay đổi quyền hoặc branch protection.

### 8.2. Dependency và package

- Dùng registry nội bộ hoặc proxy có kiểm soát.
- Khóa package source, namespace và version.
- Duy trì lockfile và kiểm tra thay đổi dependency.
- Quét CVE, package malware và license.
- Review package mới, maintainer và lifecycle script theo rủi ro.
- Kiểm tra checksum hoặc signature khi có hỗ trợ.
- Loại bỏ dependency không còn dùng và package không có owner.

### 8.3. CI/CD và runner

- Dùng ephemeral runner cho job có mức tin cậy khác nhau.
- Tách runner development, pull request không tin cậy và production release.
- Giới hạn token permission theo từng job.
- Không cấp secret production cho job build hoặc test không cần.
- Dùng workload identity hoặc token ngắn hạn.
- Giới hạn egress của runner theo nhu cầu.
- Bảo vệ cache và artifact transfer giữa job.
- Review workflow và action version trước khi chạy.

### 8.4. Artifact và provenance

- Tạo SBOM cho artifact quan trọng.
- Gắn SBOM với immutable digest.
- Tạo provenance mô tả source commit, builder và workflow.
- Ký artifact bằng signing service được kiểm soát.
- Xác minh signature và provenance trước khi promote hoặc deploy.
- Giới hạn quyền ghi registry.
- Dùng digest trong deployment manifest thay vì mutable tag.
- Lưu build log và release approval có thể truy xuất.

### 8.5. Deployment và runtime

- Dùng deployment identity riêng cho từng môi trường.
- Giới hạn quyền theo namespace và loại thao tác.
- Tách build permission khỏi deploy permission.
- Chỉ cho phép deploy artifact đã qua policy verification.
- Theo dõi image digest đang chạy.
- Kiểm tra workload identity và secret access.
- Áp dụng network policy và runtime monitoring.
- Có quy trình rollback hoặc redeploy artifact sạch khi phát hiện compromise.

### 8.6. Vendor và dịch vụ bên ngoài

- Lập inventory vendor, service, data flow và owner.
- Dùng credential riêng cho từng integration.
- Giới hạn scope, audience, thời hạn và nguồn truy cập.
- Bật audit log và alert cho quyền hoặc token nhạy cảm.
- Yêu cầu thông báo sự cố và quy trình phối hợp.
- Review subprocessor, update channel và remote support.
- Thu hồi quyền khi hợp đồng hoặc integration kết thúc.
- Đánh giá lại vendor khi phạm vi dữ liệu hoặc quyền thay đổi.

## 9. Bước 7 — Thực hành kiểm tra repository và pipeline

### 9.1. Chuẩn bị phạm vi

Chọn một repository và một pipeline đại diện. Ghi:

- Repository ID và owner.
- Branch chính và branch release.
- Build workflow và runner.
- Package registry và base image.
- Artifact name, digest và deployment target.
- Vendor hoặc dịch vụ ngoài có liên quan.

Chỉ sử dụng quyền đọc và môi trường được phê duyệt. Không thử lấy secret, bypass approval hoặc thay đổi pipeline trong bài thực hành.

### 9.2. Kiểm tra source

Thu thập:

- Branch protection.
- Pull request review requirement.
- CODEOWNERS hoặc cơ chế review tương đương.
- Danh sách collaborator và bot.
- Quyền sửa workflow.
- Audit log thay đổi repository.
- Secret scanning status.

Ghi lại các câu hỏi chưa có bằng chứng. Ví dụ, một setting hiển thị enabled chưa chứng minh mọi branch release đều được bảo vệ; cần xác định đúng branch và phạm vi áp dụng.

### 9.3. Kiểm tra dependency

Đọc manifest và lockfile trong phạm vi được cấp:

- Xác định package trực tiếp và bắc cầu.
- Ghi package source và version.
- Kiểm tra lockfile có được commit không.
- Xác định package nào chỉ dùng trong build hoặc development.
- Liên kết finding với artifact nếu có SBOM.
- Kiểm tra registry policy và namespace resolution.

Không kết luận package không tồn tại chỉ vì không thấy trong manifest chính. Package có thể được kéo qua plugin, build script, image layer hoặc vendored source.

### 9.4. Kiểm tra workflow

Đánh giá:

- Trigger nào có thể chạy workflow.
- Ai có quyền sửa workflow.
- Job nào nhận token hoặc secret.
- Permission có được khai báo rõ theo job không.
- Runner có được cô lập không.
- Action và plugin có version hoặc immutable reference không.
- Artifact được truyền giữa job ra sao.
- Approval có áp dụng cho production không.

Tập trung vào quyền hiệu lực. Một workflow có thể có permission mặc định rộng hơn quyền mà job thực sự cần.

### 9.5. Kiểm tra artifact

Đối chiếu các trường:

| Trường | Câu hỏi |
|---|---|
| Source commit | Artifact được tạo từ commit nào? |
| Builder identity | Builder nào thực hiện build? |
| Workflow | Workflow và revision nào đã chạy? |
| Artifact digest | Digest có cố định và được ghi nhận không? |
| SBOM | SBOM có gắn với cùng digest không? |
| Signature | Ai hoặc dịch vụ nào ký? |
| Provenance | Có thể xác minh nguồn và quy trình build không? |
| Deployment | Production đang chạy digest nào? |

Nếu một trường chưa có, ghi nhận là khoảng trống bằng chứng. Không tự suy luận artifact đã được xác minh chỉ vì registry có tag release.

## 10. Bước 8 — Thực hành xây dựng attack path và control plan

### 10.1. Worksheet attack path

Với mỗi đường tấn công, ghi:

| Trường | Nội dung |
|---|---|
| Attack path ID | Mã đường tấn công |
| Entry point | Repository, package, runner, registry, vendor hoặc deployment |
| Initial trust | Danh tính hoặc nguồn được tin cậy |
| Weakness | Quyền, cấu hình hoặc kiểm soát còn thiếu |
| Pivot | Thành phần hoặc quyền tiếp theo có thể bị lạm dụng |
| Target | Artifact, production, secret hoặc dữ liệu |
| Evidence | Log, config, inventory hoặc test result |
| Existing controls | Kiểm soát hiện có |
| Proposed control | Kiểm soát cần bổ sung |
| Owner | Nhóm chịu trách nhiệm |
| Validation | Cách kiểm chứng hiệu quả |

### 10.2. Ví dụ attack path được ghi nhận

**SC-AP-01: runner dùng chung dẫn tới production**

- Entry point: CI runner dùng chung.
- Initial trust: workflow được phép chạy trên runner.
- Weakness: runner có quyền đọc secret và deploy nhiều namespace.
- Pivot: lấy token hoặc thay đổi artifact.
- Target: container registry và Kubernetes production.
- Impact: phát hành artifact trái phép hoặc truy cập dữ liệu.
- Proposed controls: runner isolation, token ngắn hạn, scope theo namespace, artifact verification.
- Validation: build job không thể deploy production; deploy job chỉ cập nhật namespace được giao; image digest phải qua verification.

### 10.3. Chọn control theo nguyên nhân

Không chọn control chỉ vì nó phổ biến. Hãy liên kết control với nguyên nhân:

| Nguyên nhân | Control phù hợp | Bằng chứng xác minh |
|---|---|---|
| Tài khoản developer có quyền quá rộng | Least privilege, MFA, review quyền | Access list và audit |
| Dependency source không rõ | Registry policy, lockfile, provenance | Resolved dependency và source metadata |
| Runner dùng chung | Ephemeral runner và isolation | Runner config, job permission, test boundary |
| Token có scope rộng | Short-lived identity và scope hạn chế | Token policy và audit |
| Artifact có thể bị thay tag | Immutable digest và signature verification | Digest, signature và deployment record |
| Vendor access không có owner | Vendor inventory và access review | Contract, owner, token scope, review record |

## 11. Bước 9 — Lập kế hoạch remediation

### 11.1. Xếp hạng theo rủi ro và phụ thuộc

Ưu tiên xử lý:

1. Credential hoặc signing key có bằng chứng bị lộ hoặc bị lạm dụng.
2. Đường có thể triển khai artifact trái phép vào production.
3. Runner hoặc identity có quyền rộng và kết nối nhiều môi trường.
4. Dependency hoặc package source có nguy cơ bị thay thế.
5. Thiếu khả năng truy xuất artifact, SBOM và provenance.
6. Vendor access không rõ owner hoặc không có thời hạn.
7. Khoảng trống inventory và monitoring.

Thứ tự có thể thay đổi theo bằng chứng incident. Nếu phát hiện compromise đang diễn ra, chuyển sang quy trình ứng phó sự cố và containment trước khi triển khai kế hoạch cải tiến dài hạn.

### 11.2. Mẫu remediation plan

~~~yaml
supply_chain_remediation:
  scope: orchid-commerce
  actions:
    - id: SC-FIX-01
      finding: shared-runner-overprivileged
      owner: devsecops
      priority: high
      control:
        - isolate-production-runner
        - scope-token-per-job
        - use-short-lived-deployment-identity
      validation:
        - build-job-cannot-deploy-production
        - deploy-token-limited-to-assigned-namespace
    - id: SC-FIX-02
      finding: mutable-image-reference
      owner: platform-team
      priority: high
      control:
        - deploy-by-immutable-digest
        - verify-signature-and-provenance
      validation:
        - deployed-digest-matches-approved-artifact
    - id: SC-FIX-03
      finding: missing-artifact-sbom
      owner: application-team
      priority: medium
      control:
        - generate-sbom-at-build
        - attach-sbom-to-artifact-digest
      validation:
        - sbom-digest-matches-release-digest
~~~

Đây là mẫu kế hoạch minh họa. Trong môi trường thật, bổ sung deadline, change ID, dependencies, approver, rollback và bằng chứng từ công cụ đang sử dụng.

### 11.3. Chia giai đoạn triển khai

**Giai đoạn A — Containment và kiểm soát quyền**

- Thu hồi token bị lộ.
- Tách runner có mức tin cậy khác nhau.
- Giới hạn quyền registry và deployment.
- Bảo vệ signing service.
- Kiểm tra artifact và release có dấu hiệu bị thay đổi.

**Giai đoạn B — Tăng tính toàn vẹn và truy xuất**

- Pin dependency và action.
- Tạo SBOM.
- Liên kết provenance với source và builder.
- Ký và xác minh artifact.
- Deploy bằng immutable digest.

**Giai đoạn C — Quản trị liên tục**

- Theo dõi advisory và package.
- Review quyền định kỳ.
- Giám sát vendor access.
- Phát hiện drift trong pipeline và registry.
- Diễn tập quy trình revoke, rebuild và redeploy.

## 12. Bước 10 — Kiểm chứng hiệu quả control

### 12.1. Test cho source và identity

- Người không có quyền không thể merge hoặc tạo release.
- Thay đổi workflow nhạy cảm yêu cầu review phù hợp.
- Token không thể truy cập repository ngoài phạm vi.
- Thay đổi quyền được audit và cảnh báo.
- Tài khoản rời tổ chức bị thu hồi đúng quy trình.

### 12.2. Test cho dependency

- Package manager dùng đúng registry và namespace đã cấu hình.
- Lockfile phản ánh dependency được resolve.
- Package ngoài policy bị phát hiện hoặc chặn theo quy tắc.
- Advisory mới có thể liên kết tới component trong SBOM.
- Package không rõ nguồn được chuyển sang trạng thái review.

### 12.3. Test cho CI/CD

- Job build không thể truy cập production secret nếu không cần.
- Runner của pull request không tin cậy không chia sẻ credential với release runner.
- Token chỉ có permission theo job.
- Runner bị hủy sau job nếu kiến trúc yêu cầu ephemeral.
- Egress ngoài allowlist bị chặn và ghi nhận.

### 12.4. Test cho artifact và deployment

- Artifact có digest bất biến.
- SBOM và provenance tham chiếu cùng digest.
- Signature verification thất bại khi artifact bị thay đổi trong môi trường kiểm thử.
- Deployment từ tag không được chấp nhận nếu policy yêu cầu digest.
- Production record trùng với digest đã được phê duyệt.
- Có thể truy xuất source commit, builder, workflow và approval.

### 12.5. Test cho vendor

- Credential của integration có scope tối thiểu.
- Token hết hạn hoặc bị revoke không còn được chấp nhận.
- Quyền support được cấp theo thời hạn và có audit.
- Có owner và quy trình thông báo sự cố.
- Khi kết thúc hợp đồng, quyền và credential được thu hồi.

## 13. Bước 11 — Đo lường và báo cáo

### 13.1. Chỉ số bao phủ

- Tỷ lệ repository có owner và branch protection.
- Tỷ lệ pipeline có runner identity riêng.
- Tỷ lệ artifact production có SBOM.
- Tỷ lệ artifact được xác minh signature và provenance.
- Tỷ lệ deployment tham chiếu immutable digest.
- Tỷ lệ vendor integration có owner và access review.
- Tỷ lệ secret có inventory và thời hạn.

### 13.2. Chỉ số rủi ro và remediation

| Chỉ số | Ý nghĩa |
|---|---|
| Unowned supply chain assets | Tài sản chuỗi cung ứng chưa có owner |
| Overprivileged identities | Danh tính có quyền vượt nhu cầu |
| Unverified production artifacts | Artifact production thiếu bằng chứng xác minh |
| Dependency findings | Lỗ hổng hoặc package risk chưa xử lý |
| Runner isolation coverage | Tỷ lệ runner đáp ứng ranh giới tin cậy |
| Token revocation time | Thời gian thu hồi credential khi có sự cố |
| Remediation SLA compliance | Tỷ lệ finding xử lý đúng hạn |
| Provenance coverage | Tỷ lệ artifact truy xuất được source và builder |
| Vendor access review coverage | Tỷ lệ tích hợp vendor đã review quyền |

Không chỉ đo số lượng finding. Một chuỗi cung ứng có ít finding nhưng thiếu inventory, provenance và audit vẫn có thể có rủi ro cao.

### 13.3. Báo cáo cho các nhóm

- **Development:** dependency, source, review và hướng sửa.
- **DevOps / Platform:** runner, registry, artifact, deployment identity và policy.
- **Security / SOC:** attack path, dấu hiệu compromise, token và audit.
- **Vendor owner:** quyền truy cập, dữ liệu chia sẻ và nghĩa vụ thông báo.
- **Management:** rủi ro trọng yếu, owner, thời hạn và quyết định cần phê duyệt.

## 14. Kết quả thực hành và hồ sơ bàn giao

Một đánh giá hoàn chỉnh cần bàn giao:

- Inventory tài sản và danh tính.
- Sơ đồ luồng source, dependency, artifact và deployment.
- Danh sách trust relationship và quyền được cấp.
- Attack path có bằng chứng và tác động.
- Risk register có mức ưu tiên và owner.
- Ma trận control hiện có và khoảng trống.
- Remediation plan có deadline và validation criteria.
- Bằng chứng test, audit và trạng thái ngoại lệ.

### 14.1. Tiêu chí hoàn tất

Đánh giá được coi là hoàn tất khi:

- Phạm vi và nguồn dữ liệu đã được ghi.
- Tài sản trọng yếu có owner.
- Các luồng artifact và credential chính được mô tả.
- Attack path có thể dẫn tới production được phân tích.
- Finding có bằng chứng và mức ưu tiên.
- Control đề xuất có liên hệ với nguyên nhân.
- Kế hoạch có owner, thời hạn và cách kiểm chứng.
- Rủi ro còn lại và ngoại lệ được ghi nhận.

## 15. Checklist đánh giá supply chain surface

- [ ] Đã xác định repository, developer identity và quyền maintainer.
- [ ] Đã kiểm tra branch protection và review policy.
- [ ] Đã kiểm kê dependency trực tiếp, bắc cầu và nguồn package.
- [ ] Đã kiểm tra base image, action, plugin và build tool.
- [ ] Đã đánh giá runner isolation, token permission và egress.
- [ ] Đã kiểm kê secret, signing key và deployment identity.
- [ ] Đã liên kết artifact với source commit và builder.
- [ ] SBOM và provenance gắn với immutable digest.
- [ ] Artifact được ký và xác minh trước deploy theo policy.
- [ ] Production deploy chỉ dùng identity có quyền tối thiểu.
- [ ] Vendor access có owner, scope, audit và quy trình revoke.
- [ ] Attack path và blast radius được ghi bằng bằng chứng.
- [ ] Remediation có owner, deadline và validation.
- [ ] Có monitoring cho thay đổi source, runner, registry và deployment.
- [ ] Có quy trình ứng phó khi package, key, builder hoặc vendor bị compromise.

## 16. Bài tập tự kiểm tra

**Bài tập 1 — Runner dùng chung**

Một runner chạy cả pull request từ nhánh chưa tin cậy và release production. Runner có thể đọc secret deploy. Hãy mô tả attack path và chọn ít nhất ba control để giảm blast radius.

**Gợi ý:** xem xét runner isolation, ephemeral runner, token theo job, secret chỉ cấp cho release workflow và tách build khỏi deploy. Xác minh bằng test permission và audit log.

**Bài tập 2 — Artifact không có provenance**

Một image đang chạy production có chữ ký hợp lệ nhưng không có provenance gắn với source commit. Hãy xác định những gì chữ ký chứng minh và những bằng chứng còn thiếu.

**Gợi ý:** chữ ký gắn với digest và key ký. Cần xác minh key, builder identity, workflow, source commit, approval và artifact digest trước khi kết luận nguồn gốc đáng tin cậy.

**Bài tập 3 — Vendor access**

Một vendor có API token không thời hạn và quyền đọc dữ liệu nhiều tenant. Hãy xây dựng kế hoạch giảm quyền mà không làm gián đoạn tích hợp.

**Gợi ý:** xác định API và dữ liệu thực sự cần, tạo credential mới có scope giới hạn, chuyển consumer, kiểm thử, revoke token cũ, giám sát và cập nhật hợp đồng hoặc access review.

**Bài tập 4 — Lỗ hổng dependency**

Một package bắc cầu có advisory nghiêm trọng nhưng chưa rõ có nằm trong artifact production hay không. Hãy xác định bằng chứng cần thu thập trước khi đóng hoặc ưu tiên finding.

**Gợi ý:** đối chiếu lockfile, dependency graph, SBOM, image digest, runtime inventory, dải phiên bản bị ảnh hưởng và đường thực thi. Không đóng finding chỉ vì package không được khai báo trực tiếp.

## 17. Kết luận

Đánh giá supply chain surface cần nhìn toàn bộ đường đi từ danh tính developer, source, dependency và build tới artifact, deployment, runtime và vendor. Inventory giúp xác định tài sản và owner; sơ đồ trust relationship cho thấy nơi quyền và dữ liệu đi qua; attack path giúp đánh giá blast radius; còn control phải được chọn theo nguyên nhân và kiểm chứng bằng bằng chứng. Việc kết hợp least privilege, runner isolation, dependency governance, SBOM, provenance, signature verification và vendor access review giúp giảm khả năng chuỗi cung ứng trở thành đường vào production và cải thiện khả năng ứng phó khi một mắt xích bị compromise.
