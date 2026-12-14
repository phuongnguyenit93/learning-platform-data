# Tách luồng kiểm thử với luồng được phép tác động môi trường thật

Trong module `DEVSECOPS_PIPELINE_SECURITY`, pipeline CI/CD phải phân biệt rõ công việc kiểm thử mã nguồn với công việc có quyền thay đổi môi trường thật. Pull request, nhánh thử nghiệm và mã do contributor bên ngoài cung cấp là input chưa tin cậy. Chúng có thể chạy test, build và scan trong môi trường cô lập, nhưng không được dùng credential production, truy cập runner triển khai hoặc thay đổi hạ tầng đang phục vụ người dùng.

Luồng triển khai đặc quyền có thể tạo ra tác động lớn: cập nhật workload, thay đổi cấu hình mạng, chạy database migration, publish package, sửa DNS, cấp quyền cloud hoặc xoay secret. Nếu job kiểm thử và job triển khai dùng chung token, runner, workspace hoặc cơ chế trigger, một thay đổi trong pull request có thể biến thành đường thực thi với quyền production.

Thiết kế an toàn cần tách ranh giới theo **nguồn mã, workflow definition, danh tính, runner, credential, artifact và approval**. Luồng kiểm thử chỉ có quyền cần thiết để xác minh thay đổi. Luồng được phép tác động môi trường thật chỉ nhận artifact đã được tạo và xác minh qua quy trình tin cậy, kiểm tra policy, yêu cầu phê duyệt độc lập và dùng credential ngắn hạn có phạm vi hẹp.

## 1. Xác định thế nào là tác động môi trường thật

Không chỉ lệnh `deploy` mới là thao tác đặc quyền. Bất kỳ hành động nào có thể thay đổi trạng thái bên ngoài workspace build đều cần được phân loại.

| Tác động | Ví dụ | Quyền cần kiểm soát |
|---|---|---|
| Phát hành ứng dụng | Cập nhật deployment, service, function hoặc container image | Quyền deploy đúng namespace/cluster/account |
| Thay đổi hạ tầng | Terraform apply, CloudFormation, thay network/IAM/resource | Quyền quản trị resource theo phạm vi được duyệt |
| Database | Migration schema, thay dữ liệu, tạo user hoặc đổi quyền | Credential riêng, approval và backup/rollback plan |
| Phân phối phần mềm | Publish package, image, chart hoặc release asset | Quyền ghi registry/repository được giới hạn |
| Cấu hình định tuyến | DNS, CDN, load balancer, traffic shifting | Quyền thay đổi endpoint/traffic và audit |
| Secret và identity | Cấp/rotate secret, cập nhật trust policy, service account | Quyền quản trị danh tính và secret store |
| Điều khiển bảo mật | Thay firewall, policy, admission rule hoặc audit config | Quyền security administration có review riêng |
| Vận hành | Restart production, purge cache, chạy maintenance job | Quyền thao tác theo service và môi trường |

Một job có thể không mang tên `deploy` nhưng vẫn có quyền publish package, sửa tag image, cập nhật secret hoặc thay policy. Phân loại theo hiệu ứng và credential mà job có thể sử dụng, không chỉ theo tên stage.

## 2. Mô hình tin cậy cho các luồng CI/CD

Nên xác định ít nhất ba vùng tin cậy:

1. **Untrusted validation:** kiểm tra pull request/fork, thử nghiệm branch và mã chưa được review. Job chỉ có quyền đọc source cần thiết, không có credential phát hành hoặc quyền ghi vào cache/artifact tin cậy.
2. **Trusted build and verification:** chạy từ commit đã được hợp nhất vào nhánh bảo vệ hoặc release ref được xác minh. Job tạo artifact, test, scan, SBOM và provenance; quyền ghi chỉ giới hạn vào kho ứng viên.
3. **Privileged promotion/deployment:** nhận artifact đã được xác minh theo digest, áp dụng policy và approval, sau đó dùng identity triển khai đúng môi trường. Job không thực thi build script hoặc mã điều khiển deployment lấy từ pull request.

```mermaid
flowchart TD
    A[Pull request / fork] --> B[Untrusted validation]
    B --> C{Test và scan đạt?}
    C -->|Không| D[Trả kết quả cho contributor]
    C -->|Có| E[Review và merge vào protected branch]
    E --> F[Trusted build]
    F --> G[Artifact + digest + provenance + SBOM]
    G --> H[Verify policy và release checks]
    H --> I{Đủ điều kiện phát hành?}
    I -->|Không| J[Giữ lại / từ chối release]
    I -->|Có| K[Approval độc lập]
    K --> L[Privileged deploy identity]
    L --> M[Production environment]
```

Ranh giới quan trọng là dữ liệu có thể đi từ vùng ít tin cậy sang vùng tin cậy sau khi được kiểm tra, nhưng quyền không được truyền ngược. Một pull request không thể tự cấp quyền production bằng cách thay workflow, tạo file approval hoặc ghi cache để job đặc quyền khôi phục.

## 3. Tách workflow kiểm thử và workflow triển khai

Luồng kiểm thử thường chạy nhiều lần, trên nhiều loại branch và với code do nhiều người đóng góp. Luồng triển khai nên có trigger, workflow definition, quyền và điều kiện riêng.

| Thuộc tính | Luồng kiểm thử | Luồng triển khai đặc quyền |
|---|---|---|
| Nguồn kích hoạt | Pull request, push branch, merge request | Protected branch/tag, release record hoặc thao tác dispatch có kiểm soát |
| Source | Có thể là code chưa tin cậy | Commit đã được review và xác minh |
| Workflow | Validation workflow với quyền tối thiểu | Deployment workflow được bảo vệ và review riêng |
| Runner | Ephemeral, cô lập, không có quyền production | Runner riêng theo môi trường/trust domain |
| Secret | Không có secret production; nếu cần chỉ credential test ngắn hạn | Credential deploy ngắn hạn, scope hẹp và cấp sau approval |
| Permission | Read-only khi có thể | Chỉ quyền cần cho thao tác triển khai |
| Artifact | Report/test output và artifact ứng viên | Nhận artifact theo digest đã xác minh |
| Approval | Review code/merge | Approval môi trường/release độc lập |
| Kết quả | Bằng chứng chất lượng và bảo mật | Thay đổi được audit trên môi trường thật |

Tách file workflow giúp review và quản trị dễ hơn, nhưng chỉ có hai file khác nhau chưa tạo ra ranh giới bảo mật. Cần kiểm tra cả trigger, quyền token, runner, environment, secret access, reusable workflow và artifact handoff.

### Không để pull request điều khiển job có quyền cao

Không chạy workflow từ nội dung pull request trong context có token write, secret production hoặc runner triển khai. Cần đặc biệt thận trọng với các trigger cho phép workflow tin cậy chạy khi có sự kiện từ pull request, chẳng hạn workflow nhận sự kiện hoàn tất từ một workflow khác. Nếu job đặc quyền checkout branch/commit do contributor kiểm soát hoặc thực thi script từ artifact của job không tin cậy, ranh giới đã bị phá vỡ.

## 4. Quyền của luồng kiểm thử phải tối thiểu

Luồng kiểm thử nên hoạt động ngay cả khi contributor có thể sửa mọi file trong pull request. Điều đó có nghĩa workflow phải giả định các script, build hook, test helper và dependency lifecycle script có thể thực thi lệnh tùy ý trong runner.

Kiểm soát cần có:

- Chỉ cấp quyền đọc repository hoặc package cần thiết.
- Không cấp token write, quyền tạo release, publish package hoặc sửa environment.
- Không inject production secret, cloud admin key, signing key hay deploy token.
- Không mount Docker socket, Kubernetes config, cloud metadata credential hoặc thư mục host nhạy cảm vào job không tin cậy.
- Dùng runner ephemeral; mỗi job có filesystem và process boundary riêng.
- Giới hạn outbound network và quyền truy cập dịch vụ nội bộ.
- Tách cache namespace và artifact storage theo trust domain.
- Giới hạn thời gian, CPU, memory và khả năng tạo process để giảm tác động của job độc hại.
- Không cho test job cập nhật baseline, exception, release status hoặc policy trusted.

Nếu test cần truy cập dịch vụ, dùng môi trường test riêng với dữ liệu giả lập và credential chỉ có quyền trên tài nguyên test. Không dùng production database hoặc production identity để làm test “giống thực tế”.

## 5. Bảo vệ trigger và sự kiện khởi chạy

Trigger quyết định code nào được chạy trong context nào. Cần lập danh sách trigger được phép cho từng workflow và kiểm tra dữ liệu sự kiện trước khi cấp quyền.

Các nguyên tắc:

- Pull request từ fork chạy ở context không có secret production và token quyền thấp.
- Push vào protected branch có thể kích hoạt trusted build sau khi branch protection/review đã đạt.
- Release tag phải được bảo vệ và xác minh commit ancestry; tag name đơn thuần không chứng minh nguồn.
- Workflow dispatch chỉ được chạy từ workflow definition đã review, với actor/role và input được kiểm tra.
- Scheduled workflow dùng identity riêng và không nhận input tùy ý từ branch không tin cậy.
- Workflow được gọi lại/reusable workflow phải pin revision và giới hạn caller được phép.
- Event payload không được coi là authority; xác minh repository ID, source SHA, ref, actor, workflow revision và run ID.

### Cẩn trọng với workflow nhận kết quả từ workflow khác

Một workflow triển khai có thể được kích hoạt sau khi workflow kiểm thử hoàn tất. Cần xác minh workflow nguồn là đúng workflow trusted, run đó thuộc repository/branch/ref được phép, kết quả là success và artifact được lấy theo run ID cụ thể. Không chỉ kiểm tra tên workflow hoặc trạng thái thành công. Không tải artifact của pull request rồi chạy script chứa trong artifact đó bằng quyền production.

### Không dùng tên branch như ranh giới duy nhất

Branch name có thể bị thay đổi hoặc trỏ tới commit khác theo thời gian. Quyết định phát hành cần lưu commit SHA, workflow SHA và artifact digest. Với tag, cần bật bảo vệ tag, kiểm tra tag trỏ tới commit đã được review và ghi nhận immutable digest của artifact.

## 6. Tách quyền token và secret theo giai đoạn

Token của nền tảng CI thường được cấp tự động. Quyền mặc định rộng có thể khiến job kiểm thử đọc hoặc ghi nhiều tài nguyên hơn cần thiết.

Thiết kế nên:

- Đặt quyền mặc định của workflow ở mức read-only hoặc thấp nhất.
- Chỉ nâng quyền trong job cần thao tác cụ thể, không nâng quyền toàn workflow.
- Dùng identity liên kết workload/OIDC và credential ngắn hạn thay vì access key dài hạn.
- Ràng buộc trust policy theo repository, branch/tag, workflow identity, environment và audience.
- Tách pull credential, publish credential, signing identity và deployment identity.
- Không chia sẻ cùng một service account cho staging và production.
- Không cấp quyền secret manager cho job trước khi qua approval.
- Không truyền token qua output, cache, artifact hoặc command line nếu có thể tránh.

Một token chỉ đọc package registry không nên đồng thời có quyền publish. Credential staging không nên truy cập production. Signing identity của builder không nên có quyền thay đổi cluster. Tách quyền giúp giảm tác động nếu một stage bị xâm nhập.

## 7. Artifact là ranh giới chuyển giao giữa build và deploy

Luồng triển khai nên nhận artifact đã được tạo trong trusted build và định danh bằng digest. Không rebuild source trong job production chỉ để tạo artifact “mới nhất”, vì lần build mới có thể resolve dependency khác, dùng workflow khác hoặc chạy trên runner khác.

Trước khi artifact được promote, cần kiểm tra:

- Artifact được tạo từ repository và commit đã được review.
- Build workflow và reusable workflow revision thuộc allowlist.
- Builder identity được tin cậy và provenance/attestation hợp lệ.
- Subject digest trong attestation trùng artifact đang nhận.
- Dependency/materials và base image đáp ứng policy.
- Test, SAST, SCA, secret scan, image scan và SBOM gắn với đúng source/artifact.
- Artifact đến từ run cụ thể đã được xác minh; không lấy theo tên file hoặc tag mutable.
- Artifact không bị thay đổi sau khi ký/scan.

Job deploy chỉ nên nhận artifact, digest, release metadata và deployment parameters đã được kiểm soát. Không nhận toàn bộ workspace từ job kiểm thử rồi chạy `deploy.sh` do pull request cung cấp.

### Promote cùng một digest

Nếu cần đưa artifact qua staging rồi production, promote cùng digest. Nếu build lại hoặc đóng gói lại làm digest đổi, coi đó là artifact mới, tạo provenance và chạy lại gate phù hợp. Việc copy image giữa registry phải xác minh digest sau copy. Không deploy bằng tag `latest` hoặc tag có thể bị ghi đè.

## 8. Workflow triển khai không được thực thi mã điều khiển từ pull request

Một job có quyền production có thể vẫn nguy hiểm dù không checkout pull request nếu nó chạy script, action, plugin hoặc configuration do pull request tạo ra.

Không nên:

- Checkout head SHA của pull request trong job có deploy credential.
- Chạy `./scripts/deploy.sh` từ artifact/workspace do job không tin cậy tạo.
- Chạy package lifecycle hook hoặc plugin từ repository trong context có quyền production.
- Khôi phục cache do PR ghi vào thư mục chứa executable hoặc deploy configuration.
- Dùng action/reusable workflow từ branch/tag mutable.
- Chấp nhận manifest, Terraform plan hoặc Helm chart chưa được kiểm tra policy.
- Dùng input event để ghép shell command hoặc chọn tùy ý cluster/account/namespace.

Thay vào đó, giữ deployment toolchain trong runner image hoặc action đã được pin và review. Job nhận dữ liệu khai báo đã được xác minh, kiểm tra schema và policy, sau đó gọi công cụ tin cậy để triển khai đúng artifact digest vào đúng môi trường.

### Manifest cũng là đầu vào có thể gây tác động

YAML Kubernetes, Helm chart, Terraform plan và deployment manifest có thể yêu cầu privileged container, hostPath, IAM role hoặc thay đổi network. Chúng không phải “chỉ là dữ liệu” nếu deployment engine sẽ thực thi chúng. Cần validate theo policy, review thay đổi đặc quyền và giới hạn namespace/account. Nếu chart có hook hoặc plugin, đánh giá như mã thực thi.

## 9. Approval độc lập cho production

Approval phải đến từ người hoặc hệ thống có thẩm quyền độc lập với tác giả thay đổi và không thể tự động được thỏa mãn bởi chính workflow chưa tin cậy.

Một approval tốt cần xác định:

- Release ID, source commit SHA và artifact digest cụ thể.
- Môi trường đích và phạm vi thay đổi.
- Kết quả security gate, provenance, SBOM và scan.
- Người phê duyệt có role phù hợp, khác với người khởi tạo khi policy yêu cầu.
- Thời điểm phê duyệt, lý do và điều kiện hết hiệu lực.
- Có cần approval bổ sung cho migration, hạ tầng hoặc thay đổi dữ liệu không.

Không coi một comment `approved`, label do contributor gắn hoặc boolean trong file artifact là approval. Dùng environment protection, change management hoặc release approval system có audit và access control.

### Approval gắn với digest

Nếu người duyệt chấp nhận artifact digest A nhưng pipeline sau đó thay image tag thành digest B, approval A không còn áp dụng. Approval phải tham chiếu artifact immutable và deployment parameters; thay đổi digest, environment hoặc scope cần đánh giá/phê duyệt lại.

## 10. Cô lập runner kiểm thử và runner triển khai

Runner là một phần của trust boundary. Nếu job PR và job production chạy trên cùng host, cùng account hoặc cùng persistent workspace, dữ liệu và process từ job trước có thể ảnh hưởng job sau.

### Runner kiểm thử

- Ưu tiên ephemeral VM/container runner cho pull request.
- Không gắn production network route, cloud identity hoặc privileged socket.
- Không dùng persistent workspace giữa repository hoặc contributor khác nhau.
- Hạn chế outbound network tới dịch vụ nội bộ và metadata endpoint.
- Hủy runner sau job khi xử lý code không tin cậy.

### Runner triển khai

- Chạy trên pool riêng, được quản lý và harden.
- Chỉ nhận job từ workflow/ref/environment đã được phép.
- Dùng identity riêng theo môi trường và quyền tối thiểu.
- Không chạy build/test code từ repository trong cùng job có credential production.
- Tắt interactive login, giới hạn inbound/outbound và ghi audit.
- Cập nhật runner image/toolchain theo quy trình có kiểm thử.
- Xóa workspace, process và temporary credential sau deploy; dùng runner ephemeral khi phù hợp.

Chỉ đặt label `production` hoặc runner tag không tạo ra bảo mật nếu workflow không được bảo vệ. Bất kỳ workflow nào có quyền chọn runner đó đều có thể yêu cầu thực thi trên nó. Cần kiểm soát quyền sửa workflow, quyền gọi runner và trust condition của job.

## 11. Ranh giới giữa môi trường test, staging và production

Mỗi môi trường nên có account/project, namespace, secret store, service identity và network boundary riêng. Không dùng chung credential có thể truy cập nhiều môi trường.

| Thành phần | Test | Staging | Production |
|---|---|---|---|
| Cloud account/project | Riêng hoặc sandbox | Riêng | Riêng, kiểm soát nghiêm ngặt |
| Cluster/namespace | Ephemeral hoặc test namespace | Namespace staging | Namespace/account production |
| Credential | Test-only, ngắn hạn | Deploy staging | Deploy production, cấp sau approval |
| Data | Synthetic/masked | Synthetic hoặc dữ liệu đã phê duyệt | Dữ liệu thật theo access policy |
| Network | Cô lập | Giới hạn dịch vụ cần thiết | Private path và policy chặt |
| Runner | Ephemeral untrusted | Trusted staging runner | Dedicated privileged runner |
| Approval | Review/merge | Có thể tự động theo policy | Approval độc lập/change record |

Staging không mặc nhiên là vùng tin cậy cao. Nếu staging có dữ liệu nhạy cảm, kết nối production hoặc quyền ghi registry release, cần bảo vệ tương ứng. Không cho test job dùng staging như cầu nối tới production.

## 12. Ví dụ GitHub Actions: validation không có quyền deploy

Workflow kiểm thử cho pull request nên chỉ cấp quyền đọc source. Ví dụ:

```yaml
name: pull-request-validation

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
      - uses: actions/checkout@<FULL_CHECKOUT_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh
      - name: Run source scans
        run: ./ci/scan-source.sh
```

Các action SHA là placeholder cần thay bằng commit SHA đầy đủ đã review. Script trong pull request được xem là code không tin cậy; runner phải ephemeral và không có secret production, deploy identity, Docker socket hoặc quyền cloud. Nếu test cần credential, dùng credential test-only được cấp riêng và không có quyền ghi vào môi trường thật.

## 13. Ví dụ GitHub Actions: deploy từ artifact đã xác minh

Luồng production nên được kích hoạt từ protected release workflow hoặc thao tác dispatch có kiểm soát trên workflow definition đã review. Ví dụ sau minh họa cấu trúc job; các action kiểm tra attestation và công cụ deploy cần được chọn, pin và cấu hình theo hệ thống thực tế.

```yaml
name: production-promotion

on:
  workflow_dispatch:
    inputs:
      image_digest:
        description: Immutable image digest approved for production
        required: true
        type: string

permissions:
  contents: read

jobs:
  deploy-production:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, production-deploy-ephemeral]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Validate immutable digest input
        env:
          IMAGE_DIGEST: ${{ inputs.image_digest }}
        run: |
          set -euo pipefail
          [[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]

      - name: Verify provenance and release policy
        uses: acme/verify-release@<FULL_VERIFIER_COMMIT_SHA>
        with:
          image: registry.example.internal/payments/api@${{ inputs.image_digest }}
          policy: production

      - name: Deploy approved digest
        uses: acme/deploy-digest@<FULL_DEPLOY_COMMIT_SHA>
        with:
          environment: production
          image: registry.example.internal/payments/api@${{ inputs.image_digest }}
```

Ví dụ yêu cầu thay action placeholder bằng revision đã review và xác minh. Environment `production` cần bật required reviewers, branch/tag restrictions và các protection rule phù hợp. `id-token: write` chỉ nằm trong job deploy để lấy identity ngắn hạn; trust policy của cloud phải ràng buộc issuer, repository, workflow, ref và environment. Runner label phải trỏ tới pool ephemeral được bảo vệ, không phải runner dùng chung.

Job không checkout source hoặc chạy script deploy từ repository. Verifier cần kiểm tra attestation signer, builder, source commit, workflow revision, subject digest và security gate evidence. Công cụ deploy cần dùng credential có quyền đúng target và chỉ deploy digest đã xác minh. Nếu policy hoặc artifact thay đổi sau approval, yêu cầu approval mới.

### Lưu ý về input dispatch

`workflow_dispatch` không tự bảo đảm người gọi có quyền phát hành. Giới hạn ai được chạy workflow, chỉ cho phép ref được bảo vệ và kiểm tra release record. Validate digest format chỉ ngăn input sai cú pháp; verifier vẫn phải xác minh image tồn tại, digest đúng, provenance và approval. Không nối input vào shell command hoặc dùng nó để chọn tùy ý account/cluster.

## 14. Những trigger dễ làm rò quyền

Một số mẫu workflow có thể vô tình chạy code không tin cậy trong context đặc quyền:

| Mẫu | Rủi ro | Kiểm soát |
|---|---|---|
| `pull_request_target` checkout PR head | Workflow có context quyền của base repository nhưng chạy code PR | Không checkout/thực thi PR code; chỉ dùng cho metadata an toàn và quyền tối thiểu |
| `workflow_run` tải artifact của PR | Artifact có thể chứa script, binary hoặc manifest độc hại | Xác minh run/ref/repository; coi artifact là untrusted; không thực thi nội dung |
| Reusable workflow từ branch mutable | Caller có thể nhận logic đã bị thay đổi | Pin SHA và giới hạn caller/ref |
| `issue_comment` hoặc `repository_dispatch` | Input người dùng có thể kích hoạt lệnh/target ngoài ý muốn | Kiểm tra actor, permission, allowlist và dữ liệu đầu vào |
| Tag release không được bảo vệ | Người có quyền tạo/di chuyển tag có thể kích hoạt deploy | Protected tags, commit ancestry và approval |
| Runner tự host dùng chung | Job PR có thể để lại process/file ảnh hưởng job đặc quyền | Pool riêng, ephemeral và quyền quản trị runner chặt |

Nếu workflow cần đọc metadata của pull request trong context tin cậy, không đưa code hoặc artifact của PR vào bước có quyền cao. Phân tách job chỉ có quyền đọc metadata với job chạy code không tin cậy, và không chuyển token của job đầu sang job sau.

## 15. Ví dụ GitLab CI: protected environment và runner riêng

GitLab hỗ trợ protected branches, protected environments, deployment approvals và protected runners tùy phiên bản/gói. Cấu hình cụ thể cần được kiểm tra theo instance đang dùng.

Ví dụ cấu trúc:

```yaml
stages:
  - test
  - build
  - deploy

test_untrusted:
  stage: test
  tags: [ephemeral-untrusted]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: clone
  script:
    - ./ci/test.sh
    - ./ci/scan-source.sh

build_release:
  stage: build
  tags: [trusted-build]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build-release.sh
    - ./ci/create-provenance.sh
  artifacts:
    paths:
      - release-metadata.json
    expire_in: 7 days

deploy_production:
  stage: deploy
  tags: [production-deploy-ephemeral]
  needs:
    - job: build_release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
      when: manual
    - when: never
  environment:
    name: production
  script:
    - /opt/trusted-deploy/bin/verify-and-deploy release-metadata.json
```

Đây là khung minh họa. Protected environment và deployment approval cần cấu hình ở cấp GitLab; `when: manual` một mình không phải approval độc lập. `needs` ở đây chỉ lấy metadata từ job `build_release` chạy trên protected default branch; không lấy artifact từ merge request pipeline. `release-metadata.json` phải được xác minh chữ ký/digest và không chứa script được thực thi. Trong triển khai thực tế, job deploy cần xác minh run/ref/source của artifact, kiểm tra provenance và lấy OIDC/credential ngắn hạn theo trust policy. Không dùng artifact download để vô tình đưa workspace của merge request vào runner production.

### Quyền runner và CI job token

Protected runner chỉ nên nhận job từ protected ref và project/group được phép. Giới hạn quyền của `CI_JOB_TOKEN`, inbound job token allowlist và quyền truy cập package/registry. Không để merge request pipeline ghi cache hoặc artifact mà protected deployment pipeline sẽ tin cậy. Runner tags là cơ chế chọn runner; cần kết hợp runner protection và quyền sửa `.gitlab-ci.yml`.

## 16. Jenkins: tách folder, agent và credential domain

Trong Jenkins, một credential được gắn vào folder hoặc domain rộng có thể bị sử dụng bởi nhiều pipeline. Shared library hoặc Jenkinsfile cũng là code có thể thay đổi.

Khuyến nghị:

- Tách job/folder cho PR validation và release/deployment.
- Không bind production credential trong folder/job chạy branch contributor kiểm soát.
- Dùng agent ephemeral riêng cho untrusted build và production deploy.
- Giới hạn quyền job configure/build và quyền quản trị credential.
- Pin shared library theo revision đã review; không lấy library từ branch mutable.
- Tách deploy pipeline khỏi Jenkinsfile trong pull request; dùng pipeline definition được quản lý riêng.
- Dùng input/approval step có ACL và audit, gắn approval với release digest.
- Chỉ chuyển artifact/metadata qua artifact repository có access control, không chia sẻ workspace.

Ví dụ declarative pipeline minh họa ranh giới:

```groovy
pipeline {
  agent none
  stages {
    stage('Validate') {
      agent { label 'ephemeral-untrusted' }
      steps {
        checkout scm
        sh './ci/test.sh'
        sh './ci/scan-source.sh'
      }
    }
    stage('Production approval') {
      agent none
      steps {
        input message: 'Approve the verified release digest?',
              submitter: 'release-approvers'
      }
    }
    stage('Deploy') {
      agent { label 'production-deploy-ephemeral' }
      steps {
        sh '/opt/trusted-deploy/bin/verify-and-deploy --release-id "$RELEASE_ID"'
      }
    }
  }
}
```

Ví dụ cần đặt pipeline definition trong job/folder được bảo vệ, không lấy nguyên Jenkinsfile từ PR làm workflow đặc quyền. `RELEASE_ID` phải đến từ release record đã xác minh; không nhận giá trị tùy ý từ workspace. Jenkins `input` cần cấu hình quyền submitter, timeout và audit; approval phải gắn với digest và môi trường. Production credential chỉ được bind trong deploy stage và cần thu hồi ngay sau khi dùng.

## 17. Kiểm soát OIDC và workload identity

OIDC giúp cấp credential ngắn hạn cho job mà không lưu cloud key dài hạn trong CI secret. Nhưng nếu trust policy quá rộng, bất kỳ workflow trong repository cũng có thể lấy credential đó.

Ràng buộc trust policy theo các claim phù hợp:

- Issuer đúng nền tảng CI.
- Audience đúng cloud/service provider.
- Repository/project ID chính xác, không chỉ repository name có thể đổi.
- Protected branch hoặc release tag đã được kiểm soát.
- Workflow identity/path và revision nếu nền tảng hỗ trợ.
- Environment claim tương ứng `production` và đã qua protection rule.
- Actor/subject hoặc deployment context theo chính sách tổ chức.
- Token lifetime ngắn và quyền resource scope hẹp.

Không chỉ kiểm tra claim `repository` hoặc `branch` nếu workflow khác trong cùng repository có thể sửa hoặc gọi identity. Ràng buộc workflow/environment và bảo vệ file workflow là quan trọng. Dùng cloud role riêng cho staging và production; không tái sử dụng một role có quyền trên toàn bộ account.

### Không để test job lấy OIDC production token

Job kiểm thử không nên có `id-token: write` nếu không cần. Nếu test cần workload identity, cấp identity test-only, audience và role riêng. Đừng cho test job dùng OIDC production chỉ vì token không được lưu lâu; token ngắn hạn vẫn có thể bị lạm dụng trong thời gian hiệu lực.

## 18. Database migration và thay đổi dữ liệu

Database migration có thể khó rollback hơn deploy ứng dụng. Cần xem nó là một thao tác đặc quyền riêng, không gộp vào test job hoặc chạy tự động khi pull request mở.

Các kiểm soát:

- Migration được review như code có thể thay đổi schema và dữ liệu.
- Kiểm tra migration trên database test/staging có dữ liệu đại diện nhưng đã được làm sạch.
- Đánh giá lock, thời gian chạy, backward compatibility và khả năng rollback.
- Dùng credential migration riêng, chỉ có quyền cần thiết trên database/schema đích.
- Approval production riêng nếu migration có tác động lớn hoặc không thể rollback.
- Backup/restore point và kế hoạch recovery trước khi chạy.
- Ghi migration ID, source commit, artifact digest, database target và kết quả.
- Không tải dump production về runner kiểm thử.

Ưu tiên expand-and-contract: thêm cấu trúc tương thích, deploy ứng dụng có thể đọc/ghi theo schema chuyển tiếp, migrate dữ liệu, sau đó loại bỏ cấu trúc cũ ở release riêng. Không chạy migration script từ PR trong job có quyền production; dùng migration package đã review và runner/tooling tin cậy.

## 19. Hạ tầng và thay đổi cấu hình có đặc quyền

Terraform plan, Kubernetes manifest, Helm chart, IAM policy và network rule đều có thể thay đổi quyền hoặc mở rộng bề mặt tấn công.

- Chạy `plan` trên source đã review bằng identity đọc hoặc quyền plan phù hợp.
- Lưu plan với source SHA, provider lockfile, module version và environment target.
- Quét IaC và policy trước approval.
- Không áp dụng plan do pull request upload nếu không xác minh source, backend state và plan provenance.
- Approval gắn với plan digest, account/workspace và target environment.
- Chạy apply bằng identity riêng có quyền giới hạn; không dùng credential của plan job.
- Revalidate drift/state trước apply nếu plan đã cũ.
- Ghi audit về resource changes, actor, run ID và kết quả.

Một plan file có thể chứa giá trị nhạy cảm. Bảo vệ access/retention và không đưa vào log công khai. Nếu plan được tạo lại sau approval, digest thay đổi và cần review lại.

## 20. Rollback, canary và progressive delivery

Triển khai an toàn không dừng ở việc có approval trước deploy. Cần giới hạn blast radius và xác định điều kiện dừng.

- Canary hoặc staged rollout cho thay đổi có rủi ro cao.
- Health check và security/runtime signal trước khi mở rộng traffic.
- Tự động dừng khi error rate, latency hoặc security alert vượt ngưỡng.
- Rollback tới artifact digest đã biết và được lưu; không dùng tag mutable.
- Database migration có kế hoạch tương thích ngược; rollback ứng dụng không nhất thiết đảo ngược schema.
- Tách quyền rollback khỏi quyền thay đổi policy hoặc cấp credential nếu có thể.
- Ghi lại ai kích hoạt rollback, lý do, digest trước/sau và kết quả.

Rollback cũng là thao tác đặc quyền. Không cho pull request hoặc job không tin cậy gọi endpoint rollback production. Nếu cần emergency automation, ràng buộc actor, service, release và audit.

## 21. Quy trình break-glass

Đôi khi production cần sửa khẩn cấp khi quy trình thông thường không đáp ứng thời gian. Break-glass không nên trở thành đường tắt thường trực.

Một quy trình phù hợp cần:

- Điều kiện kích hoạt rõ ràng, chẳng hạn incident có mức độ nghiêm trọng đã xác định.
- Người yêu cầu và người phê duyệt có role riêng, có thể dùng hai người nếu policy yêu cầu.
- Credential tạm thời, scope hẹp, thời hạn ngắn và có logging.
- Artifact/source/digest và lệnh thực hiện được ghi lại.
- Không bỏ qua xác minh digest/provenance hoặc kiểm soát tối thiểu cần thiết trừ khi incident commander phê duyệt rõ rủi ro.
- Thu hồi credential, đóng session và kiểm tra quyền sau khi hoàn tất.
- Review hậu kiểm, ghi lý do bỏ qua gate, tác động và hành động khắc phục.

Không lưu break-glass password trong CI variable lâu dài. Không cho mọi maintainer tự cấp quyền production bằng một input hoặc label.

## 22. Audit trail và khả năng truy vết

Để điều tra một thay đổi production, cần nối được source, workflow, builder, artifact, approval, identity và deployment.

Audit record nên có:

- Repository/project ID, source commit SHA, ref và workflow definition revision.
- Trigger event, actor, run ID, caller workflow và reusable workflow revision.
- Runner identity/image, trust domain và job permissions.
- Artifact digest, provenance/attestation reference, SBOM và scan results.
- Policy version, gate decisions và exception/approval IDs.
- Environment/account/cluster/namespace/resource target.
- Deployment identity, OIDC issuer/subject/audience và role được sử dụng.
- Thời điểm credential được cấp/thu hồi, không lưu giá trị token.
- Deployment operation, resource changes, result, health check và rollback.
- Người phê duyệt, người khởi tạo và lý do override nếu có.

Log phải được bảo vệ khỏi sửa/xóa trái phép và giữ theo retention phù hợp. Không ghi secret, token, private key hoặc nội dung dữ liệu production. Audit cần cho phép trả lời artifact nào đang chạy, ai cho phép, workflow nào thực hiện và dựa trên bằng chứng nào.

## 23. Kiểm thử ranh giới đặc quyền

Không chỉ kiểm thử đường deploy thành công. Cần chứng minh job không tin cậy không thể lấy quyền hoặc ảnh hưởng tới luồng đặc quyền.

| Kịch bản kiểm thử | Kết quả mong đợi |
|---|---|
| Pull request từ fork cố đọc production secret | Secret không được cấp cho job |
| Pull request sửa workflow để xin token write | Permission tối thiểu và policy/review ngăn quyền vượt phạm vi |
| PR ghi cache với executable giả | Deploy job không khôi phục/chạy cache không tin cậy |
| PR tạo artifact chứa deploy script | Deploy job không thực thi script đó |
| Workflow từ branch không bảo vệ gọi runner production | Bị từ chối |
| Reusable workflow bị đổi branch/tag | Pin SHA và review phát hiện thay đổi |
| Artifact digest khác provenance subject | Verifier từ chối |
| Signer/issuer không nằm trong trust policy | Verifier từ chối |
| Approval dành cho digest A nhưng input là digest B | Deploy bị chặn |
| OIDC token từ test job yêu cầu production role | Trust policy từ chối |
| Workflow dispatch từ actor không đủ quyền | Không tạo deployment job có quyền |
| Staging credential được dùng cho production | Resource policy từ chối |
| Migration plan thay đổi sau approval | Yêu cầu plan mới và approval lại |
| Runner giữ lại file/process sau job | Cleanup hoặc hủy runner trước khi tái sử dụng |
| Deploy tool nhận target ngoài allowlist | Validation/policy từ chối |

### Kiểm thử negative permission

Kiểm tra quyền thực tế bằng một số thao tác đọc/ghi có kiểm soát trong sandbox: test identity không thể ghi registry release, sửa production resource, đọc secret production hoặc gọi deploy API. Kiểm tra cả token claim và quyền resource ở phía cloud; việc job không khai báo secret không chứng minh nó không thể lấy credential qua metadata hoặc runner host.

### Kiểm thử workflow supply chain

- Thay action/reusable workflow revision và xác nhận review/pinning bắt buộc.
- Đưa file workflow thay đổi permission vào PR và xác nhận protected review áp dụng.
- Thử dùng artifact từ run khác hoặc repository khác; verifier phải từ chối.
- Thử thay tag image sau approval; deployment vẫn dùng digest đã duyệt.
- Kiểm tra cache, workspace và artifact không làm cầu nối từ untrusted sang privileged.

## 24. Xử lý khi ranh giới bị phá vỡ

Nếu job không tin cậy đã truy cập credential hoặc runner triển khai, xử lý như sự cố có khả năng compromise.

1. Dừng workflow và disable đường trigger liên quan.
2. Thu hồi token, OIDC session, cloud role session, registry credential và secret có thể bị lộ.
3. Cô lập/hủy runner, VM, workspace, volume và cache liên quan.
4. Xác định source SHA, workflow revision, run ID, artifact digest và target resource bị ảnh hưởng.
5. Kiểm tra cloud audit, registry logs, deployment events, secret access và network telemetry.
6. Đánh giá artifact đã publish/deploy; quarantine hoặc rollback nếu cần.
7. Tạo lại runner từ image tin cậy và rebuild artifact trên trusted workflow.
8. Tăng cường trigger/permission/runner/identity policy và thêm test ngăn tái diễn.
9. Ghi incident timeline, quyết định, credential rotation và owner remediation.

Không chỉ xóa file secret hoặc cache rồi tiếp tục. Nếu credential có thể đã được đọc, phải rotate/revoke; nếu runner có thể đã bị kiểm soát, tạo runner sạch thay vì tin cleanup.

## 25. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng chung workflow PR và production deploy | Code chưa review có thể chạy với quyền cao | Tách workflow, trigger và permission |
| Cấp production secret cho test job | Test/dependency script có thể lấy credential | Không cấp secret; dùng identity test-only |
| Chỉ tách runner bằng label | Workflow không tin cậy vẫn có thể chọn runner | Runner protection, pool riêng và workflow allowlist |
| Deploy script từ checkout PR | Contributor điều khiển lệnh có quyền production | Dùng deploy toolchain được pin và quản lý riêng |
| Deploy theo tag mutable | Tag có thể trỏ sang artifact chưa được duyệt | Verify và deploy digest |
| Rebuild trong production job | Artifact có thể khác artifact đã scan/approve | Promote cùng artifact đã xác minh |
| Approval chỉ gắn release name | Artifact có thể đổi sau approval | Approval gắn digest và target |
| Dùng chung cloud role staging/prod | Credential staging có thể tác động production | Identity/account/role riêng |
| Trust OIDC chỉ theo repository | Workflow không liên quan có thể lấy role | Ràng buộc workflow/ref/environment/audience |
| Tải artifact từ workflow PR rồi chạy | Artifact có thể chứa mã độc | Coi artifact là untrusted; verify và không execute script |
| Cache/workspace dùng chung | Dữ liệu hoặc process cũ vượt ranh giới | Ephemeral runner và cache namespace riêng |
| Manual job được coi là approval | Actor không đủ quyền có thể kích hoạt | Protected environment/release approval có ACL |
| Migration chạy cùng test | Test job có thể sửa dữ liệu thật | Migration workflow và credential riêng |
| Break-glass không audit | Đường tắt trở thành quyền thường trực | Credential ngắn hạn và hậu kiểm |

## 26. Checklist thiết kế luồng kiểm thử và triển khai

- [ ] Phân loại mọi thao tác có thể thay đổi môi trường, dữ liệu, registry hoặc identity.
- [ ] Luồng PR/fork không có production secret, token write hoặc deploy permission.
- [ ] Workflow kiểm thử và workflow triển khai có trigger, definition và quyền riêng.
- [ ] Workflow definition, action và reusable workflow được review/pin revision.
- [ ] Branch/tag/release ref được bảo vệ và gắn với commit SHA.
- [ ] Runner untrusted và privileged thuộc pool/trust domain riêng; ưu tiên ephemeral.
- [ ] Không dùng chung workspace, Docker socket, cloud metadata credential hoặc cache giữa trust domain.
- [ ] Trusted build tạo artifact, digest, provenance, SBOM và scan evidence.
- [ ] Deploy job xác minh signer, builder, source, workflow, digest và policy.
- [ ] Deploy job không checkout hoặc thực thi script từ pull request.
- [ ] Approval production độc lập và gắn với artifact digest cùng target environment.
- [ ] OIDC trust policy ràng buộc repository/project, workflow, ref, environment và audience.
- [ ] Credential staging/production tách biệt, ngắn hạn và quyền hẹp.
- [ ] Manifest, Helm chart, Terraform plan và migration được kiểm tra như đầu vào có thể gây tác động.
- [ ] Deploy và rollback dùng digest bất biến, có health check và audit.
- [ ] Break-glass có điều kiện, approver, expiry, rotation và hậu kiểm.
- [ ] Có test chứng minh PR không lấy được quyền, artifact hoặc runner đặc quyền.
- [ ] Audit nối được source SHA, workflow, artifact digest, approval, identity và deployment.

## 27. Câu hỏi tự đánh giá

1. Pull request từ fork có thể đọc secret, lấy OIDC token hoặc chọn runner production không?
2. Workflow nào có quyền publish artifact và workflow nào có quyền triển khai? Ai được sửa các workflow đó?
3. Deploy job có thực thi script, action, plugin hoặc manifest do pull request kiểm soát không?
4. Artifact được chuyển từ build sang deploy bằng digest nào và provenance được xác minh ở đâu?
5. Approval production gắn với artifact digest, source SHA và environment cụ thể chưa?
6. Staging và production có dùng account, runner, service identity và secret store riêng không?
7. OIDC trust policy có giới hạn workflow/ref/environment hay chỉ giới hạn repository?
8. Cache, workspace hoặc artifact từ job không tin cậy có thể được job đặc quyền khôi phục và thực thi không?
9. Database migration và Terraform apply có quy trình approval, identity và rollback riêng không?
10. Nếu runner production bị xâm nhập, tổ chức có thể thu hồi credential, xác định artifact/resource bị tác động và tạo lại runner sạch không?

Tách luồng kiểm thử với luồng được phép tác động môi trường thật giúp giới hạn quyền của mã chưa tin cậy và tạo một đường phát hành có thể kiểm chứng. Khi source, workflow, runner, identity, artifact và approval được ràng buộc với nhau, pipeline có thể xác minh một release cụ thể trước khi cấp quyền thay đổi production và lưu lại đầy đủ bằng chứng cho mỗi lần triển khai.
