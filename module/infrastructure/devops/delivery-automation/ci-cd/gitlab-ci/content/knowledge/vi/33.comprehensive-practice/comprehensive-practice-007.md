# Thêm bước production có kiểm soát quyền và tài nguyên dùng chung

Một pipeline có thể build và kiểm thử thành công nhưng vẫn chưa đủ điều kiện để triển khai production. Môi trường production thường chứa dữ liệu thật, phục vụ nhiều người dùng và dùng chung tài nguyên như database, cluster, load balancer hoặc registry. Nếu mọi developer đều có thể kích hoạt deploy, nếu job dùng credential dài hạn hoặc nếu hai pipeline thay đổi cùng một tài nguyên đồng thời, một thay đổi hợp lệ ở nhánh phát triển vẫn có thể gây gián đoạn production.

Bài học thuộc chương **Thực hành tổng hợp** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**. Người học sẽ bổ sung một bước production vào pipeline hiện có, bảo đảm chỉ release đã được kiểm thử trên ref được bảo vệ mới có thể yêu cầu deploy; giới hạn người được phép triển khai và phê duyệt; cấp credential ngắn hạn theo danh tính job; tuần tự hóa thao tác trên tài nguyên dùng chung; xác minh kết quả và giữ đường rollback có kiểm soát.

Bài thực hành sử dụng một ứng dụng có hai môi trường: staging được triển khai tự động từ nhánh mặc định, production được triển khai từ release tag. Tên image, URL, script và endpoint trong ví dụ là placeholder của project; cần thay bằng tài nguyên thực tế và kiểm thử trên môi trường thử nghiệm trước khi dùng production.

## 1. Mục tiêu và các ranh giới kiểm soát

Một production deployment cần kiểm soát đồng thời bốn ranh giới:

| Ranh giới | Câu hỏi cần trả lời | Cơ chế GitLab hoặc hệ thống triển khai |
|---|---|---|
| Mã và phiên bản | Commit nào được phép lên production? | Protected branch, protected tag, pipeline rules, artifact provenance |
| Người và quyền | Ai được yêu cầu, phê duyệt và thực thi deploy? | Protected environment, approval rules, blocking manual job |
| Danh tính và bí mật | Job lấy quyền truy cập production bằng cách nào? | Protected variables, external secrets, OIDC ID token, least privilege |
| Tài nguyên dùng chung | Làm sao tránh hai job thay đổi cùng tài nguyên cùng lúc? | `resource_group`, lock của hệ thống ngoài, idempotent deployment |

Các cơ chế này bổ sung cho nhau. `rules` quyết định job có xuất hiện trong pipeline; protected tag/branch giới hạn ai có thể tạo ref đáng tin cậy; protected environment giới hạn ai được triển khai; approval rules tạo bước xem xét; OIDC cấp danh tính cho job; `resource_group` tuần tự hóa deployment job trong cùng project.

Không nên xem một điều kiện trong `.gitlab-ci.yml` là ranh giới bảo mật duy nhất. Người có quyền sửa pipeline cũng có thể sửa điều kiện. Quyền deploy phải được cấu hình ở GitLab settings và ở hệ thống đích.

~~~mermaid
flowchart TD
    A[Commit được review] --> B[Protected release tag]
    B --> C[Pipeline build và test]
    C --> D[Artifact và manifest bất biến]
    D --> E[Production job bị khóa]
    E --> F[Approval trên protected environment]
    F --> G[Operator chạy manual job]
    G --> H[OIDC cấp danh tính job]
    H --> I[Resource group giữ khóa production]
    I --> J[Deploy và smoke test]
    J --> K{Health check đạt?}
    K -- Có --> L[Ghi deployment record]
    K -- Không --> M[Rollback có kiểm soát]
~~~

## 2. Xác định luồng phát hành trước khi viết YAML

Trong bài thực hành, pipeline có luồng sau:

- Merge request chạy lint và unit test.
- Pipeline trên nhánh mặc định build artifact và triển khai staging sau khi integration test thành công.
- Release manager tạo tag theo dạng `vMAJOR.MINOR.PATCH` từ commit đã được review.
- Pipeline của release tag chạy lại kiểm tra, build artifact và integration test.
- Production job xuất hiện ở trạng thái manual và bị chặn bởi protected environment/approval policy.
- Operator đủ quyền chạy job sau khi approvals hoàn tất.
- Job lấy quyền production bằng OIDC, kiểm tra artifact, giữ resource lock, triển khai và chạy smoke test.
- Deployment record lưu commit, tag, pipeline ID, artifact digest, người kích hoạt và kết quả.

Không build lại source ở bước production. Build một lần, kiểm thử artifact đó và promote chính artifact đó qua các môi trường. Nếu production build lại, binary có thể khác với binary đã kiểm thử do dependency, toolchain hoặc dữ liệu bên ngoài thay đổi.

### Artifact và provenance

Artifact cần gắn với một commit cụ thể. Ít nhất nên ghi nhận:

- `CI_COMMIT_SHA`: commit nguồn.
- `CI_COMMIT_TAG`: release tag, nếu pipeline chạy từ tag.
- `CI_PIPELINE_ID`: pipeline đã tạo artifact.
- SHA-256 của các file đầu ra hoặc image digest.
- Version toolchain và build image đã dùng.
- Kết quả lint, unit test và integration test.

Artifact pipeline phù hợp để truyền file giữa job trong cùng pipeline. Nếu cần giữ release lâu hơn thời hạn artifact, hãy publish package hoặc container image có version/digest bất biến vào registry. Không dùng tag di động như `latest` làm định danh release.

## 3. Bảo vệ branch, tag và production environment

### Protected branch và protected tag

Trước khi cấu hình production job:

1. Bảo vệ nhánh mặc định, ví dụ `main`.
2. Yêu cầu merge request review và pipeline thành công trước khi merge.
3. Bảo vệ tag release theo pattern `v*`.
4. Chỉ Release Manager hoặc nhóm phát hành được tạo tag release.
5. Không cho phép pipeline từ fork hoặc nhánh chưa được bảo vệ nhận production credential.

Tag chỉ đáng tin cậy khi quyền tạo tag được kiểm soát. Nếu mọi developer đều có thể tạo tag `v1.2.3`, điều kiện `CI_COMMIT_TAG` không tạo ra bảo đảm bảo mật.

Quy trình release nên xác minh tag trỏ đúng commit đã được merge vào nhánh phát hành. Có thể yêu cầu tag được ký và kiểm tra chữ ký trong bước verify nếu tổ chức dùng signed tags.

### Protected environment

Tạo environment tên `production` và bảo vệ environment này trong **Settings > CI/CD > Protected environments**.

Cấu hình đề xuất:

| Thiết lập | Giá trị đề xuất |
|---|---|
| Environment | `production` |
| Allowed to deploy | Nhóm Release Operators hoặc người chịu trách nhiệm vận hành |
| Approvers | Nhóm Security/QA/Operations theo chính sách |
| Required approvals | Ví dụ 2 người thuộc các nhóm được chỉ định |
| Self-approval | Giữ mặc định không cho người kích hoạt pipeline tự phê duyệt |
| Deployment tier | `production` trong YAML |

Chỉ thêm người thực sự cần triển khai. Người có quyền tạo release tag không mặc nhiên phải có quyền deploy production. Nếu một nhóm chỉ cần phê duyệt, không cần cấp quyền thay đổi code hoặc runner.

Protected environments và deployment approvals hiện thuộc tier Premium/Ultimate. Resource groups và OIDC ID tokens có sẵn ở Free, Premium và Ultimate. Nếu project dùng tier không hỗ trợ protected environment/approval rules, phải thiết kế quyền tương đương ở hệ thống triển khai hoặc nâng tier trước khi coi bước phê duyệt trong GitLab là enforcement.

### Deployment approval khác manual job

`when: manual` yêu cầu người có quyền bấm chạy job. Approval rule là lớp phê duyệt bổ sung trên protected environment. Khi dùng cả hai:

1. Production deployment bị chặn và chờ đủ approval rules.
2. Người được phép phê duyệt xem chi tiết deployment và cấp approval.
3. Sau khi được phê duyệt, job vẫn cần operator bấm **Run**.
4. GitLab kiểm tra quyền deploy trên protected environment trước khi job chạy.

Vì vậy, approval không tự động triển khai ứng dụng. Hãy bảo đảm số approvals yêu cầu nhỏ hơn số người có thể triển khai theo cấu hình, nếu không deployment có thể bị khóa vĩnh viễn.

## 4. Thiết kế quyền tối thiểu cho job production

Một job production chỉ cần một số quyền cụ thể: đọc artifact, lấy credential triển khai, cập nhật đúng service/namespace và kiểm tra health. Không nên cấp quyền quản trị toàn bộ cloud account hoặc cluster nếu deploy chỉ cần cập nhật một ứng dụng.

### Dùng protected variables đúng phạm vi

Nếu buộc phải dùng CI/CD variables:

- Đánh dấu variable là **Protected** để chỉ ref được bảo vệ mới nhận giá trị.
- Dùng **Masked/Hidden** để hạn chế lộ giá trị trong log và UI theo khả năng GitLab.
- Đặt environment scope là `production` nếu chỉ job production cần variable.
- Không lưu secret trong YAML, repository, dotenv artifact hoặc job output.
- Xoay vòng credential và đặt expiry.
- Không dùng một credential chung cho staging và production.

Masking chỉ giúp che một số giá trị trong job log. Nó không ngăn code độc hại đọc hoặc gửi secret ra ngoài. Người có quyền sửa pipeline trên protected ref vẫn có thể thay script để sử dụng biến. Bảo vệ branch/tag và review thay đổi là điều kiện quan trọng.

### Ưu tiên OIDC thay cho secret dài hạn

GitLab có thể cấp ID token cho từng job. Job dùng token này để xác thực với cloud provider hoặc secrets manager. Hệ thống bên ngoài kiểm tra chữ ký, audience và claims trước khi cấp credential ngắn hạn.

Ví dụ job production khai báo:

~~~yaml
id_tokens:
  PROD_OIDC_TOKEN:
    aud: https://vault.example.com
~~~

Trong script, công cụ deploy đọc biến môi trường `PROD_OIDC_TOKEN` để xác thực với Vault hoặc cloud identity provider. Không in token, ghi token vào file log hoặc truyền token qua command-line argument.

Trust policy ở hệ thống đích nên giới hạn tối thiểu theo các claim mà provider hỗ trợ:

- Project ID hoặc namespace ID đúng.
- Ref được bảo vệ (`ref_protected` là `true`).
- Ref là release tag hoặc ref path được cho phép.
- Environment được bảo vệ (`environment_protected` là `true`).
- Deployment tier là `production`.
- Audience khớp chính xác với dịch vụ xác thực.

Không chỉ kiểm tra `sub` theo project path nếu có thể dùng thêm ID ổn định như `project_id`; project path có thể đổi khi nhóm hoặc project được rename. Không tái sử dụng cùng một audience cho nhiều hệ thống không liên quan.

~~~mermaid
sequenceDiagram
    participant G as GitLab CI
    participant R as Runner job
    participant V as Vault / Cloud IAM
    participant P as Production
    G->>R: Cấp ID token theo job
    R->>V: Gửi token với audience xác định
    V->>V: Kiểm tra chữ ký, claims và policy
    V-->>R: Cấp credential ngắn hạn
    R->>P: Deploy bằng quyền tối thiểu
    P-->>R: Trả trạng thái và health
    R->>G: Ghi kết quả deployment
~~~

OIDC không tự giới hạn quyền. Trust policy của Vault/cloud phải giới hạn claim và policy phải cấp đúng role, namespace, resource hoặc API cần thiết.

## 5. Khóa tài nguyên dùng chung bằng resource_group

Nhiều pipeline có thể build và test đồng thời, nhưng không phải mọi deployment đều được chạy song song. Hai job cùng lúc cập nhật production có thể ghi đè cấu hình, chạy migration xung đột hoặc khiến deployment mới bị phiên bản cũ thay thế.

Dùng `resource_group` trên job thao tác tài nguyên đó:

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy-production.sh
~~~

Các job cùng resource group trong cùng project được thực thi lần lượt. Các job build/test khác vẫn có thể chạy song song; chỉ bước deploy tranh chấp resource mới phải chờ.

Một project có thể dùng các resource group riêng:

| Resource group | Tài nguyên được bảo vệ |
|---|---|
| `production` | Deployment production của ứng dụng |
| `production-db` | Database migration hoặc thao tác schema |
| `staging` | Deployment staging |
| `terraform-state-prod` | Thay đổi state/hạ tầng production |

Nếu migration và deploy cùng thay đổi một hệ thống production, hãy cân nhắc dùng chung một resource group hoặc tạo chuỗi dependency rõ ràng để tránh migration và deploy chạy chồng lấn.

### Chọn process mode

Resource group có bốn process mode:

| Mode | Thứ tự | Khi phù hợp |
|---|---|---|
| `unordered` | Job nào sẵn sàng có thể được chạy trước | Thứ tự không quan trọng |
| `oldest_first` | Pipeline ID nhỏ hơn được ưu tiên | Cần phát hành tuần tự theo thứ tự tạo pipeline |
| `newest_first` | Pipeline ID lớn hơn được ưu tiên | Muốn ưu tiên pipeline mới; mọi deploy job phải idempotent |
| `newest_ready_first` | Pipeline ID lớn hơn trong các job đã sẵn sàng được ưu tiên | Muốn ưu tiên release mới mà không chờ pipeline mới hơn chưa sẵn sàng |

`resource_group` mặc định dùng `unordered`. Process mode được cấu hình qua Resource Groups API, không khai báo trong `.gitlab-ci.yml`.

Ví dụ đổi process mode bằng API từ một môi trường quản trị được bảo vệ:

~~~bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --data "process_mode=newest_ready_first" \
  "$CI_API_V4_URL/projects/$PROJECT_ID/resource_groups/production"
~~~

Lệnh trên là mẫu quản trị. Không đưa token quản trị vào pipeline ứng dụng. Hãy chạy bằng tài khoản quản trị có quyền phù hợp và xác minh resource group đã được cập nhật.

`newest_ready_first` chỉ thay đổi thứ tự lấy job đang chờ. Nó không tự xóa các deployment job cũ. Một job cũ vẫn có thể chạy sau khi job mới hoàn tất nếu nó còn trong hàng đợi. Vì vậy, nếu release cũ không còn được phép deploy, script cần kiểm tra freshness trước khi thay đổi production và từ chối phiên bản thấp hơn phiên bản hiện tại.

### Giới hạn của resource_group

Resource group có phạm vi trong project. Nếu ba project khác nhau cùng deploy vào một database hoặc cluster, mỗi project có resource group tên `production` riêng; chúng không tự khóa lẫn nhau.

Với tài nguyên dùng chung giữa nhiều project, dùng một trong các cách:

- Một deployment project trung tâm sở hữu toàn bộ production lock.
- Một hệ thống điều phối triển khai duy nhất nhận yêu cầu từ các project.
- Distributed lock ở hệ thống đích, có lease, owner và timeout.
- API compare-and-swap hoặc cơ chế version check của nền tảng triển khai.

Không giả định resource group trong một project đã bảo vệ database dùng chung của cả tổ chức.

## 6. Pipeline mẫu end-to-end

Ví dụ sau dùng pipeline branch để triển khai staging và pipeline release tag để triển khai production. Thay image, script và URL bằng tài nguyên của project.

~~~yaml
stages:
  - verify
  - build
  - test
  - deploy

lint:
  stage: verify
  image: registry.example.com/ci/node-toolchain:22.12
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  image: registry.example.com/ci/node-toolchain:22.12
  script:
    - npm ci
    - npm test

build_release:
  stage: build
  image: registry.example.com/ci/node-toolchain:22.12
  needs:
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - npm ci
    - npm run build
    - find dist -type f -print0 | sort -z | xargs -0 sha256sum > release.sha256
    - printf '{"commit":"%s","pipeline":"%s","tag":"%s"}\n' "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" "$CI_COMMIT_TAG" > release-manifest.json
  artifacts:
    name: "release-$CI_COMMIT_SHA"
    paths:
      - dist/
      - release.sha256
      - release-manifest.json
    expire_in: 30 days

integration_tests:
  stage: test
  image: registry.example.com/ci/node-toolchain:22.12
  needs:
    - job: build_release
      artifacts: true
  script:
    - ./ci/integration-tests.sh dist/
    - ./ci/verify-checksums.sh release.sha256

deploy_staging:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: build_release
      artifacts: true
    - job: integration_tests
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: staging
    url: $STAGING_URL
    deployment_tier: staging
  resource_group: staging
  script:
    - ./ci/verify-release-manifest.sh release-manifest.json "$CI_COMMIT_SHA"
    - ./ci/deploy-staging.sh dist/
    - ./ci/smoke-test.sh "$STAGING_URL"

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: build_release
      artifacts: true
    - job: integration_tests
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
    url: $PRODUCTION_URL
    deployment_tier: production
  resource_group: production
  interruptible: false
  retry: 0
  id_tokens:
    PROD_OIDC_TOKEN:
      aud: https://vault.example.com
  script:
    - ./ci/verify-release-manifest.sh release-manifest.json "$CI_COMMIT_SHA"
    - ./ci/assert-release-not-stale.sh "$CI_COMMIT_SHA"
    - ./ci/deploy-production.sh dist/
    - ./ci/smoke-test.sh "$PRODUCTION_URL"
    - ./ci/record-deployment.sh release-manifest.json
~~~

### Cách đọc pipeline

- `lint` và `unit_tests` chạy ở stage verify.
- `build_release` chỉ bắt đầu sau khi hai job verify thành công.
- `integration_tests` nhận artifact build và kiểm thử đúng output sắp được phát hành.
- `deploy_staging` chỉ xuất hiện ở pipeline nhánh mặc định; nó nhận lại artifact đã build.
- `deploy_production` chỉ xuất hiện với tag đúng định dạng release. Job là manual và blocking.
- `environment.name: production` liên kết job với protected environment đã cấu hình trong GitLab.
- `resource_group: production` ngăn hai job production của project chạy đồng thời.
- `interruptible: false` tránh tự động hủy job khi deploy đang chạy.
- `id_tokens` cấp ID token có audience dành riêng cho Vault.
- Script kiểm tra manifest và freshness trước khi thay đổi production.

Các file `ci/*.sh` trong ví dụ là script của project, cần được triển khai và review riêng. Script deploy nên đọc token OIDC từ environment, lấy credential ngắn hạn từ Vault/cloud và không ghi token ra log. `assert-release-not-stale.sh` cần so sánh release candidate với revision đang chạy trong hệ thống đích; khi cập nhật trạng thái, dùng API có điều kiện hoặc compare-and-swap để tránh hai thao tác cùng vượt qua kiểm tra freshness.

### Vì sao production job nhận artifact trực tiếp từ build?

Job deploy cần dùng chính output đã kiểm thử. Vì vậy, `needs` khai báo `build_release` với `artifacts: true`. Job integration test chỉ là gate trạng thái, nên dùng `artifacts: false`.

Không dựa vào file còn lại trên runner từ job trước. Mỗi job có workspace riêng và artifact là cơ chế truyền output được GitLab quản lý. Nếu artifact hết hạn trước khi operator phê duyệt, production job có thể không tải được file. Hãy chọn thời hạn phù hợp với cửa sổ phê duyệt hoặc publish artifact vào package/registry bất biến nếu release cần được giữ lâu.

## 7. Cấu hình production environment và approval trong GitLab

Sau khi pipeline tạo được environment `production`, cấu hình quyền ở project:

1. Mở **Settings > CI/CD > Protected environments**.
2. Chọn **Protect an environment** và chọn `production`.
3. Trong **Allowed to deploy**, chỉ chọn Release Operators hoặc nhóm chịu trách nhiệm production.
4. Trong **Approvers**, chọn nhóm phê duyệt độc lập, ví dụ Security và Operations.
5. Tạo approval rule với số lượng người cần thiết.
6. Không bật tùy chọn cho pipeline triggerer tự phê duyệt nếu chính sách yêu cầu separation of duties.
7. Kiểm tra danh sách thành viên thực tế có đủ số approver và deployer.
8. Lưu cấu hình rồi kiểm thử bằng tài khoản không có quyền deploy để xác nhận bị từ chối.

Người phê duyệt nên xem:

- Commit SHA và release tag.
- Kết quả lint, unit test và integration test.
- Manifest và checksum artifact.
- Nội dung thay đổi database/schema.
- Change ticket hoặc lý do phát hành.
- Kế hoạch rollback và health check.
- Thời điểm triển khai và người chịu trách nhiệm.

Không phê duyệt chỉ dựa trên tên tag. Tag có thể bị gắn sai commit nếu quyền tạo tag không được bảo vệ.

## 8. Quy trình triển khai production

Một deployment có kiểm soát nên thực hiện các bước sau:

**Bước 1 — Xác nhận release ref.**

Kiểm tra tag được bảo vệ, tag trỏ đúng commit đã review và pipeline được tạo từ release tag hợp lệ. Không nhận deploy production từ merge request pipeline hoặc nhánh tùy ý.

**Bước 2 — Kiểm tra artifact.**

Tải artifact từ job build trong cùng pipeline. Xác minh manifest, commit SHA và checksum trước khi deploy. Nếu sử dụng container image, triển khai theo digest đã build/test thay vì tag di động.

**Bước 3 — Chờ approvals.**

GitLab chặn deployment job cho đến khi đủ approval rules trên protected environment. Operator xác nhận nội dung change và phê duyệt.

**Bước 4 — Operator chạy manual job.**

Sau khi được phê duyệt, người có quyền deploy bấm Run. Không truyền secret qua trường variable thủ công. Nếu cần tham số có thể thay đổi, dùng job inputs đã được validate hoặc release metadata được kiểm soát.

**Bước 5 — Xác thực danh tính job.**

Job nhận OIDC ID token với audience chính xác. Vault/cloud kiểm tra claims và chỉ cấp credential ngắn hạn có quyền cập nhật đúng application/environment.

**Bước 6 — Giành resource lock.**

Job chờ `resource_group: production`. Khi lock được cấp, script kiểm tra release candidate có còn hợp lệ và chưa bị một phiên bản mới hơn thay thế.

**Bước 7 — Deploy theo chiến lược an toàn.**

Dùng rolling, canary hoặc blue/green tùy kiến trúc. Không cập nhật tất cả instance cùng lúc nếu cần giữ capacity phục vụ. Migration database phải tương thích ngược với phiên bản ứng dụng đang chạy trong giai đoạn rollout.

**Bước 8 — Kiểm tra sau deploy.**

Chạy health check, smoke test và kiểm tra metric/error rate. Nếu thất bại, đánh dấu deployment không thành công và chuyển sang runbook rollback.

**Bước 9 — Ghi deployment record.**

Lưu commit, tag, pipeline ID, artifact/image digest, thời gian, operator, approval và kết quả health check. Không lưu credential hoặc token trong record.

**Bước 10 — Nhả lock.**

Khi job kết thúc, resource group được giải phóng để deployment job kế tiếp có thể chạy. Nếu script tạo lock bên ngoài GitLab, phải giải phóng lock trong cả trường hợp lỗi và có TTL/lease để thu hồi lock mồ côi.

## 9. Rollback có kiểm soát

Rollback cũng thay đổi production nên cần protected environment, quyền deploy, resource lock và audit tương tự deployment bình thường.

Nguyên tắc rollback:

- Dùng artifact hoặc image digest của release đã biết là tốt.
- Không build lại source cũ bằng toolchain hiện tại rồi coi đó là cùng binary.
- Xác minh release trước còn tương thích với schema/database hiện tại.
- Dùng cùng resource group `production` để rollback không chạy đồng thời với deploy.
- Ghi lại lý do, người kích hoạt, target version và kết quả.
- Sau rollback, chạy health check và xác nhận traffic đã phục hồi.

Nếu cần một job rollback riêng, job đó phải khai báo cùng environment và resource group:

~~~yaml
rollback_production:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: deploy_production
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: true
    - when: never
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  interruptible: false
  id_tokens:
    PROD_OIDC_TOKEN:
      aud: https://vault.example.com
  script:
    - ./ci/validate-rollback-target.sh
    - ./ci/rollback-production.sh
    - ./ci/smoke-test.sh "$PRODUCTION_URL"
~~~

Job này là tùy chọn, do đó `allow_failure: true` không chặn pipeline khi operator không cần rollback. Protected environment vẫn kiểm tra quyền deploy và approval policy của môi trường. Script phải lấy rollback target từ release record đã xác minh; không tin một giá trị tùy ý do người chạy manual job nhập.

`needs: deploy_production` trong ví dụ chỉ mở job rollback sau khi deployment job hoàn tất thành công. Nếu deployment thất bại giữa chừng và cần phục hồi ngay, dùng incident runbook hoặc rollback pipeline riêng có cùng protected environment, approvals, OIDC và resource lock; không bỏ qua các kiểm soát để chạy một script khẩn cấp không được audit.

Rollback ứng dụng không tự đảo ngược database migration. Ưu tiên migration theo mô hình expand/contract: thêm schema tương thích trước, triển khai code mới, chuyển traffic, rồi mới loại bỏ schema cũ sau thời gian ổn định. Nếu migration phá hủy dữ liệu, cần kế hoạch phục hồi riêng và backup đã được kiểm tra.

## 10. Kiểm soát tài nguyên dùng chung ngoài GitLab

Resource group chỉ khóa job trong một project. Nếu production được cập nhật từ nhiều project hoặc nhiều hệ thống CI, phải có lock ở cấp hệ thống đích.

Ví dụ, ba ứng dụng dùng chung database `customer-prod`. Mỗi project có resource group `production-db` riêng nên ba job migration vẫn có thể chạy đồng thời. Một deployment controller hoặc migration service trung tâm có thể nhận yêu cầu, cấp lock theo database và ghi revision schema hiện tại.

Với tài nguyên dùng chung, hãy xác định:

| Tài nguyên | Rủi ro đồng thời | Kiểm soát nên dùng |
|---|---|---|
| Database schema | Hai migration xung đột | Lock cấp database, migration ledger |
| Kubernetes namespace | Hai release thay manifest cùng lúc | Central deployment controller hoặc lock namespace |
| Terraform state | Hai apply ghi state cạnh tranh | Backend state locking |
| Shared load balancer | Hai job ghi đè routing | Lock hoặc API cập nhật có version |
| Package/release channel | Tag mutable bị ghi đè | Version bất biến, digest và registry policy |
| Production config | Thay đổi ngoài pipeline | Change controller, audit và compare-and-swap |

Không giữ lock trong thời gian build/test. Chỉ lấy lock ngay trước thao tác thay đổi tài nguyên và giữ trong thời gian cần thiết. Lock nên có owner, lease/TTL và thông tin pipeline/job để quản trị viên xử lý khi runner bị mất kết nối.

## 11. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Production job không xuất hiện | Tag không khớp `rules` hoặc job bị `when: never` | Kiểm tra tag, pipeline source và rules evaluation |
| Job xuất hiện nhưng không thể chạy | Job manual đang blocked hoặc user không có quyền | Kiểm tra protected environment và quyền deploy |
| Đã approve nhưng job vẫn chờ | Approval không tự chạy manual job | Operator có quyền bấm Run sau approval |
| Deployment bị chặn mãi | Số approval yêu cầu lớn hơn số approver khả dụng | Sửa approval rules và kiểm tra membership |
| Job không nhận protected variable | Ref không được bảo vệ hoặc environment scope không khớp | Kiểm tra protected tag/branch và environment scope |
| OIDC bị từ chối | `aud`, `sub`, project/ref/environment claims không khớp | Đối chiếu token claims và trust policy |
| Job chờ resource group lâu | Deployment khác đang giữ lock | Kiểm tra job đang giữ lock và process mode |
| Release cũ deploy sau release mới | Queue vẫn còn job cũ; resource group chỉ tuần tự hóa | Dùng freshness guard, idempotent deploy và chính sách hủy job cũ |
| Hai project cùng migration database | Resource group không dùng chung giữa project | Dùng central lock hoặc migration controller |
| Job không tải được artifact | Artifact hết hạn hoặc `needs` không tải artifact | Kiểm tra `expire_in`, `needs:artifacts` và quyền truy cập |
| Smoke test thất bại | Deploy không hoàn tất hoặc dịch vụ chưa healthy | Dừng rollout, thu thập log/metric và rollback theo runbook |
| Rollback lỗi | Artifact cũ không còn hoặc schema đã thay đổi không tương thích | Duy trì release store bất biến và kế hoạch database recovery |

## 12. Bài thực hành: thêm production gate vào project thử nghiệm

Thực hiện trên project thử nghiệm hoặc ứng dụng không phục vụ người dùng thật. Dùng credential thử nghiệm và environment riêng.

**Bước 1 — Chuẩn bị pipeline hiện có.**

Xác định job lint, unit test, build, integration test và staging deploy. Xác nhận artifact build có thể được tải lại từ job khác.

**Bước 2 — Tạo release manifest.**

Ghi commit SHA, pipeline ID, release tag và checksum artifact. Kiểm tra manifest được tạo trong cùng job build và được upload cùng artifact.

**Bước 3 — Tạo release tag thử nghiệm.**

Bảo vệ pattern tag `v*` và chỉ cho nhóm release tạo tag. Tạo một tag thử nghiệm từ commit đã merge và xác nhận pipeline chạy đúng.

**Bước 4 — Thêm production job.**

Khai báo `environment: production`, `deployment_tier: production`, `when: manual` trong `rules`, `allow_failure: false`, `needs` lấy artifact từ build và `resource_group: production`.

**Bước 5 — Bảo vệ environment.**

Tạo protected environment `production`, giới hạn Allowed to deploy và thiết lập approval rule. Kiểm tra người tạo tag, người phê duyệt và operator có đúng quyền theo chính sách.

**Bước 6 — Cấu hình OIDC.**

Khai báo `id_tokens` với audience của Vault/cloud thử nghiệm. Cấu hình trust policy giới hạn project ID, protected ref, tag pattern và environment tier. Không tạo static cloud key trong project variable nếu có thể dùng OIDC.

**Bước 7 — Cấu hình resource group.**

Kiểm tra resource group `production` tồn tại và chọn process mode phù hợp. Nếu chọn `newest_ready_first`, bảo đảm deploy idempotent và có freshness guard. Ghi nhận rằng resource group không khóa project khác.

**Bước 8 — Chạy pipeline với tài khoản không có quyền.**

Xác nhận user không được phép deploy không thể chạy production job. Xác nhận pipeline từ nhánh thường hoặc tag không được bảo vệ không nhận production credential.

**Bước 9 — Chạy approval và deploy.**

Dùng approver được chỉ định phê duyệt deployment. Sau đó operator chạy manual job. Xác minh OIDC cấp credential ngắn hạn và script không in token.

**Bước 10 — Kiểm tra concurrency.**

Tạo hai release pipeline thử nghiệm gần nhau. Xác nhận hai deployment job không chạy đồng thời. Kiểm tra thứ tự theo process mode và freshness guard từ chối release cũ nếu cần.

**Bước 11 — Thử rollback.**

Triển khai một bản thử nghiệm, sau đó rollback về digest trước đó. Xác nhận rollback dùng cùng protected environment và resource group, đồng thời ghi deployment record.

**Bước 12 — Ghi runbook.**

Ghi rõ người có quyền tạo release tag, approver, operator, audience OIDC, claims trust policy, resource group, lock ngoài GitLab (nếu có), health check và quy trình rollback.

### Tiêu chí hoàn thành

- Pipeline MR/branch vẫn chạy lint, test và build như trước.
- Staging chỉ deploy từ nhánh mặc định.
- Production job chỉ xuất hiện cho release tag đúng pattern.
- Protected environment giới hạn người được deploy.
- Approval rule chặn deploy cho đến khi đủ approval.
- Sau approval, operator vẫn phải chạy manual job.
- Job dùng artifact đã build/test, có manifest và checksum.
- OIDC cấp credential ngắn hạn đúng audience và claims.
- Hai deployment trong cùng project không chạy đồng thời.
- Job cũ không thể ghi đè release mới hơn.
- Smoke test và deployment record hoàn tất.
- Rollback dùng artifact/digest đã biết là tốt và có audit.

## 13. Câu hỏi tự kiểm tra

1. Vì sao điều kiện `rules` không thay thế protected tag và protected environment?
2. Protected environment kiểm soát hành động nào của người dùng?
3. Deployment approval khác manual job như thế nào?
4. Vì sao sau khi đủ approval vẫn cần operator bấm Run?
5. Vì sao protected variable không nên là cơ chế duy nhất để cấp cloud permission?
6. OIDC `aud` và các claims về project/ref/environment giúp giới hạn trust ra sao?
7. Vì sao production job cần nhận artifact trực tiếp từ build job?
8. `resource_group` giải quyết vấn đề nào khi hai pipeline cùng deploy?
9. Vì sao resource group trong hai project không khóa được cùng một database?
10. Vì sao `newest_ready_first` cần idempotent deployment và freshness guard?
11. Khi nào nên dùng package/image digest thay cho job artifact?
12. Vì sao rollback ứng dụng không đồng nghĩa rollback database schema?

## 14. Nguyên tắc vận hành

Chỉ release từ ref được bảo vệ và artifact đã được kiểm thử. Tách người tạo release, người phê duyệt và người triển khai theo chính sách. Dùng protected environment để enforcement quyền deploy, approval rules cho separation of duties và manual job làm điểm kích hoạt có chủ đích.

Cấp credential ngắn hạn theo danh tính job bằng OIDC; giới hạn audience, project, ref và environment claims. Không để secret dài hạn hoặc token quản trị trong YAML và không ghi token ra log.

Dùng resource group để tuần tự hóa deployment trong project; dùng lock bên ngoài hoặc deployment controller khi nhiều project cùng sửa một tài nguyên. Kiểm tra freshness, giữ artifact/image bất biến, ghi audit record và duy trì rollback tương thích với schema. Mỗi bước cần có người chịu trách nhiệm và bằng chứng xác minh.

## 15. Kết luận

Production deployment cần kiểm soát mã nguồn, quyền con người, danh tính job và tài nguyên được thay đổi. Protected refs xác định release đáng tin cậy; protected environment và approvals giới hạn ai được phê duyệt/triển khai; OIDC cấp credential ngắn hạn; `resource_group` tuần tự hóa deployment trong project. Freshness guard và lock cấp hệ thống xử lý các trường hợp release cũ hoặc nhiều project cùng dùng một tài nguyên.

Khi pipeline triển khai đúng artifact đã kiểm thử, xác minh health và ghi lại provenance, production step có thể được vận hành lặp lại, kiểm toán và rollback có kiểm soát.

## Tài liệu tham khảo

- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: OIDC ID token authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
- [GitLab Docs: Connect to cloud services](https://docs.gitlab.com/ci/cloud_services/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
