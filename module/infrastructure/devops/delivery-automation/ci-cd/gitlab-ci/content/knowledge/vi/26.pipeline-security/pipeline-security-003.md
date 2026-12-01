# Protected branch, protected tag và quyền khởi chạy công việc nhạy cảm

Bài học này thuộc chương **Bảo mật pipeline** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Pipeline CI/CD có thể làm nhiều việc vượt ra ngoài kiểm tra mã nguồn: publish package, push container image, truy cập cloud, chạy database migration hoặc triển khai production. Những job này cần được thực thi từ ref đáng tin cậy và bởi người có quyền phù hợp. GitLab cung cấp protected branches, protected tags, protected environments và các cơ chế phân quyền token để tạo ranh giới đó.

Một nguyên tắc quan trọng là tách ba câu hỏi: ai được thay đổi mã sẽ chạy trong pipeline; ref nào được xem là đã bảo vệ; và ai được phép khởi chạy hoặc phê duyệt thao tác nhạy cảm. Chỉ kiểm tra tên branch hoặc đặt job thành manual chưa đủ để bảo vệ tài nguyên production.

Sau bài học, người học có thể cấu hình protected branch/tag, viết `rules` cho job nhạy cảm, giới hạn người deploy qua protected environments, quản lý secrets và trigger tokens, đồng thời kiểm soát các nguồn pipeline có thể khởi chạy công việc.

## 1. Xác định ranh giới tin cậy trước khi cấu hình pipeline

Hãy xét một repository có các loại pipeline sau:

| Nguồn pipeline | Ai có thể kiểm soát mã hoặc đầu vào? | Mức tin cậy mặc định nên áp dụng |
| --- | --- | --- |
| Push lên feature branch | Người có quyền push branch đó | Chưa đủ điều kiện để nhận secrets hoặc quyền production |
| Merge request từ cùng project | Người đóng góp có thể thay đổi source và `.gitlab-ci.yml` trong branch | Cần review; không cấp quyền phát hành chỉ vì cùng project |
| Merge request từ fork | Chủ fork có thể kiểm soát source và pipeline config | Xem là mã không tin cậy cho tới khi được review/merge |
| Push lên protected branch | Người được phép cập nhật branch theo chính sách project | Có thể chạy kiểm tra và bước phát hành theo policy |
| Push protected tag | Người được phép tạo tag theo pattern bảo vệ | Có thể dùng làm tín hiệu release nếu tag được xác minh |
| Pipeline chạy bằng API/trigger token | Người hoặc hệ thống sở hữu token có thể khởi chạy pipeline | Phải giới hạn token, ref, biến đầu vào và job được phép chạy |
| Schedule hoặc manual/web pipeline | Người tạo/cấu hình lịch hoặc người có quyền chạy pipeline | Phải kiểm tra source và ref trước khi cấp quyền nhạy cảm |

Mã trong `.gitlab-ci.yml`, file được `include`, script build và script deploy đều có thể thực thi lệnh. Vì vậy, quyền sửa các file này cũng là quyền ảnh hưởng đến pipeline. Một merge request có thể thay đổi job script, rules hoặc include để cố gắng đọc biến môi trường hay sử dụng runner có quyền cao.

```mermaid
flowchart TD
    A[Thay đổi source và CI config] --> B{Ref có được bảo vệ?}
    B -- Không --> C[Pipeline untrusted hoặc cần review]
    B -- Có --> D{Nguồn pipeline được policy cho phép?}
    D -- Không --> E[Không tạo job nhạy cảm]
    D -- Có --> F{Người chạy có quyền?}
    F -- Không --> G[Chờ người được phép hoặc từ chối]
    F -- Có --> H{Environment được bảo vệ/được duyệt?}
    H -- Không --> I[Không deploy]
    H -- Có --> J[Thực hiện job nhạy cảm]
```

Ref được bảo vệ là một tín hiệu quan trọng, nhưng cần kết hợp với nguồn pipeline, quyền người dùng, environment và loại credential. Các lớp này bảo vệ những phần khác nhau của quy trình.

## 2. Protected branch: kiểm soát ai được cập nhật nhánh

Protected branch là branch được áp dụng quy tắc truy cập đặc biệt. Project có thể quy định ai được merge, ai được push trực tiếp và có cho phép force push hay không. Thông thường, branch chính như `main` hoặc branch phát hành được bảo vệ để thay đổi phải đi qua review và quality gate.

Trong GitLab, cấu hình branch protection nằm trong phần Repository/Protected branches hoặc giao diện tương ứng theo phiên bản. Khi tạo rule, cần xác định:

- **Branch name hoặc pattern:** ví dụ `main`, `release/*`.
- **Allowed to merge:** vai trò/nhóm được phép merge vào branch.
- **Allowed to push and merge:** vai trò/nhóm được phép push trực tiếp hoặc push và merge theo lựa chọn.
- **Allow force push:** có cho phép cập nhật lịch sử branch bằng force push hay không; với branch phát hành thường nên tắt.
- **Code owner approval:** có yêu cầu người sở hữu code phê duyệt thay đổi theo CODEOWNERS hay không, nếu tính năng được cấu hình.

Ví dụ policy cho branch chính:

| Thiết lập | Giá trị gợi ý | Mục đích |
| --- | --- | --- |
| Branch | `main` | Bảo vệ nhánh tích hợp chính |
| Allowed to merge | Maintainers hoặc nhóm reviewer được chỉ định | Kiểm soát người hoàn tất merge |
| Allowed to push and merge | No one hoặc nhóm rất hạn chế | Buộc thay đổi đi qua merge request |
| Allow force push | Tắt | Giữ lịch sử ổn định và tránh ghi đè commit đã review |
| Required approvals | Theo policy nhóm/project | Bảo đảm thay đổi được review |
| Pipeline must succeed | Bật nếu quy trình yêu cầu | Chặn merge khi quality gate thất bại |

Các tên vai trò và lựa chọn cụ thể có thể khác theo phiên bản GitLab, loại project và quyền hiện có. Hãy kiểm tra cấu hình project đang dùng, đặc biệt khi có nhiều protected branch rules chồng lấn.

### Branch protection không tự làm mọi job an toàn

Protected branch hạn chế ai được cập nhật branch. Nó không tự giới hạn người nào được bấm manual job, không tự bảo vệ production environment và không đảm bảo script trong pipeline không có lỗi. Job nhạy cảm vẫn cần rules, quyền deploy và secrets được giới hạn riêng.

### Bảo vệ file CI configuration

Các file sau có thể quyết định lệnh được thực thi và credential được sử dụng:

- `.gitlab-ci.yml`.
- `.gitlab/ci/**`.
- Script build/test/deploy được pipeline gọi.
- Dockerfile và script entrypoint của CI image.
- Các file include hoặc template dùng chung.

Hãy yêu cầu review của nhóm DevOps/platform/security cho thay đổi pipeline nhạy cảm. Có thể dùng CODEOWNERS để gán người review cho các đường dẫn này, kết hợp protected branch và approval rules. Không để một merge request tự thay đổi rules rồi tự phê duyệt thay đổi đó mà không có review độc lập.

## 3. Protected tag: kiểm soát ai được tạo tag phát hành

Protected tag áp dụng quyền tạo tag theo tên hoặc pattern. Ví dụ, project có thể bảo vệ `v*` để chỉ maintainer hoặc nhóm release được tạo tag phiên bản. Tag thường là tín hiệu chạy pipeline phát hành, do đó quyền tạo tag có thể tương đương quyền yêu cầu hệ thống publish một sản phẩm mới.

Ví dụ policy:

| Pattern | Người được phép tạo | Mục đích |
| --- | --- | --- |
| `v*` | Release Maintainers | Tag stable/prerelease theo quy ước dự án |
| `release/*` | Maintainers | Tag hoặc ref phục vụ release nội bộ nếu dự án dùng quy ước này |
| `test-*` | Developer hoặc nhóm QA theo nhu cầu | Tag kiểm thử không có quyền publish production |

Không nên cấp quyền tạo `v*` cho mọi contributor nếu tag đó kích hoạt publish package hoặc deploy. Nếu cần tag thử nghiệm, dùng pattern riêng và bảo đảm job rules không cấp quyền phát hành cho pattern thử nghiệm.

### Tag đã phát hành cần được quản lý như một định danh

Tag Git trỏ đến một commit. Nếu tag phát hành bị di chuyển hoặc bị xóa rồi tạo lại, cùng tên version có thể trỏ đến nội dung khác. Protected tags giúp giới hạn ai được tạo tag khớp pattern, nhưng không thay thế mọi kiểm soát bất biến ở package registry hoặc quy trình audit.

Với release đã công bố:

- Không di chuyển tag sang commit khác để thay binary đã phát hành.
- Không xóa và tạo lại tag cùng tên để che giấu một release sai.
- Tạo version sửa lỗi mới nếu cần thay sản phẩm.
- Ghi nhận tag, commit SHA, pipeline ID, package version và checksum/digest.
- Kiểm tra quyền xóa tag và quyền quản lý protected tag theo vai trò thực tế.

## 4. Nhận diện protected ref trong `.gitlab-ci.yml`

GitLab cung cấp predefined variable `CI_COMMIT_REF_PROTECTED`. Biến có giá trị chuỗi `"true"` khi ref của pipeline là protected; ngược lại thường là `"false"`. Ref có thể là branch hoặc tag.

Các biến liên quan:

| Biến | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `CI_COMMIT_REF_PROTECTED` | Ref hiện tại có được bảo vệ hay không | Không cho biết ai là người chạy pipeline |
| `CI_COMMIT_BRANCH` | Tên branch trong branch pipeline | Không có giá trị trong tag pipeline |
| `CI_COMMIT_TAG` | Tên tag trong tag pipeline | Dùng để nhận diện tag release |
| `CI_COMMIT_REF_NAME` | Tên ref hiện tại | Có thể là branch hoặc tag |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline | Ví dụ `push`, `web`, `api`, `trigger`, `schedule`, `merge_request_event`, `parent_pipeline` |
| `CI_COMMIT_SHA` | Commit đang được pipeline kiểm tra | Ghi lại để truy vết artifact và release |

Job kiểm tra trạng thái protected ref có thể in metadata không nhạy cảm:

```yaml
inspect-ref:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Commit: $CI_COMMIT_SHA"
```

Không dump toàn bộ environment bằng `env` hoặc `printenv` vì job có thể nhận CI/CD variables chứa secrets.

### `CI_COMMIT_REF_PROTECTED` không phải danh tính người dùng

Biến này chỉ trả lời ref có được bảo vệ hay không. Nó không chứng minh người tạo pipeline là release manager, không chứng minh manual job đã được phê duyệt và không xác nhận tag trỏ đến commit đã qua review. Hãy kết hợp với `CI_PIPELINE_SOURCE`, điều kiện tag/branch, protected environment và quyền người thực hiện.

## 5. Chỉ cho phép job nhạy cảm trên protected branch hoặc tag

Job có side effect như publish package, push image hoặc deploy cần có rules rõ ràng. Tránh chỉ kiểm tra `CI_PIPELINE_SOURCE == "push"`, vì cả branch push và tag push đều có thể có nguồn `push`.

### Job chỉ chạy trên protected branch mặc định

```yaml
publish-from-main:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-snapshot.sh
```

Điều kiện này giới hạn job vào push pipeline trên default branch đã được bảo vệ. Nếu quy trình cho phép chạy bằng web/API sau approval, cần thêm các source được phép một cách tường minh và kiểm soát ai có quyền khởi chạy.

### Job chỉ chạy trên protected release tag

```yaml
publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

Điều kiện này yêu cầu tag có dạng stable SemVer ví dụ `v2.4.1` và ref là protected. Hãy điều chỉnh regex theo quy ước tag thực tế, bao gồm prerelease nếu được phép. Regex xác nhận hình dạng tên; nó không thay thế quyền protected tag hoặc kiểm tra version trong manifest.

### Không dùng một rule quá rộng cho mọi nguồn pipeline

```yaml
# Chỉ minh họa điều kiện chưa đủ chặt cho publish production.
publish:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
```

Rule trên có thể cho phép job xuất hiện trong nhiều loại pipeline chạy trên protected ref, tùy cách project tạo pipeline. Nếu job chỉ được phép chạy trong tag release, hãy kiểm tra `CI_COMMIT_TAG`; nếu chỉ chạy sau push lên main, hãy kiểm tra `CI_COMMIT_BRANCH`, default branch và nguồn pipeline. Chọn chính xác điều kiện thay vì giả định mọi protected ref đều có cùng ý nghĩa.

## 6. Kết hợp `workflow:rules` và job `rules`

`workflow:rules` quyết định pipeline có được tạo hay không. Job `rules` quyết định job có được thêm vào pipeline đã được tạo hay không. Cả hai cần thống nhất với chính sách bảo mật.

Ví dụ cho phép MR, branch push và tag pipeline, đồng thời chặn branch pipeline trùng khi branch đã có MR mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test
  - publish

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test-unit.sh

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

Unit test có thể chạy ở nhiều pipeline type. Publish chỉ xuất hiện trên protected stable tag. Nếu project có schedule, API hoặc trigger pipeline cần dùng cho release, hãy bổ sung điều kiện riêng sau khi xác định quyền của actor/token và ref được phép.

**Quan trọng:** `rules` là logic lựa chọn job, không phải cơ chế xác thực người dùng. Người có quyền sửa `.gitlab-ci.yml` trên ref được chạy có thể thay đổi rule. Hãy bảo vệ CI config bằng branch protection, review và CODEOWNERS; dùng protected environment và quyền token để kiểm soát hành động thật.

## 7. `when: manual` không thay thế quyền deploy

Manual job yêu cầu một người bấm nút để chạy job. Nhưng manual không tự giới hạn người nào được bấm. Nếu mọi thành viên có quyền chạy pipeline đều có thể kích hoạt job, thao tác production vẫn có thể bị thực hiện bởi người không thuộc nhóm release.

Ví dụ job manual:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

Job chỉ xuất hiện trên protected tag và cần thao tác manual. `allow_failure: false` làm cho job manual này là bước cần hoàn tất để pipeline đạt trạng thái thành công theo luồng đã thiết kế. Tuy nhiên, ai được thực hiện deploy còn phải được kiểm soát bằng protected environment hoặc quyền project phù hợp.

Khi `when: manual` được khai báo trong `rules`, mặc định `allow_failure` có thể khác so với khai báo manual job ngoài rules. Hãy đặt rõ `allow_failure` để trạng thái pipeline không phụ thuộc vào mặc định mà reviewer khó nhận ra.

## 8. Protected environments: kiểm soát ai được deploy

Protected environment giới hạn vai trò hoặc nhóm người dùng được phép triển khai tới một environment. Đây là lớp bảo vệ trực tiếp cho staging/production deployment.

Ví dụ policy:

| Environment | Người được phép deploy | Kiểm soát bổ sung |
| --- | --- | --- |
| `review/*` | Developer/QA theo nhu cầu | Credential chỉ dùng cho review, tài nguyên tự hết hạn |
| `staging` | Developer hoặc QA được chỉ định | Smoke test và resource group |
| `production` | Release Managers/Maintainers được chỉ định | Protected tag, manual gate, approval và audit |

Để protected environment có hiệu lực, job phải khai báo đúng `environment:name`. Nếu job deploy `production` nhưng cấu hình bảo vệ áp dụng cho một tên khác, policy có thể không bảo vệ job như mong muốn.

Ví dụ job deploy production:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  resource_group: production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  script:
    - ./scripts/verify-release.sh "$CI_COMMIT_TAG"
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

Ngoài job YAML, cần cấu hình `production` là protected environment trong GitLab và chỉ định nhóm/role được phép deploy. Nếu project hỗ trợ deployment approvals, có thể yêu cầu approval trước khi job được thực thi. Approval policy và protected environment là cấu hình project, không được tạo ra chỉ bằng `when: manual`.

### Protected environment và protected branch khác nhau

- Protected branch kiểm soát ai được cập nhật mã trên branch.
- Protected tag kiểm soát ai được tạo tag khớp pattern.
- Protected environment kiểm soát ai được triển khai vào môi trường.

Một người có quyền push branch không nhất thiết có quyền deploy production. Tách các quyền này giúp reviewer có thể đóng góp code mà không tự cấp cho mình quyền phát hành.

## 9. Protected variables và secrets

Protected CI/CD variables được thiết kế để chỉ cung cấp cho pipeline chạy trên protected refs theo chính sách GitLab. Ví dụ:

| Variable | Loại | Mục đích |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | Protected, masked/hidden nếu phù hợp | Deploy staging |
| `PRODUCTION_DEPLOY_TOKEN` | Protected, masked/hidden nếu phù hợp | Deploy production |
| `REGISTRY_PUBLISH_TOKEN` | Protected, scope tối thiểu | Publish package/image |
| `CLOUD_ROLE_ARN` | Không phải secret nhưng nhạy cảm về quyền | Xác định role được assume |

Không đưa credential vào YAML, Dockerfile, artifact, cache hoặc repository. Dùng CI/CD variables, secret manager hoặc cơ chế OIDC/ID token được tổ chức cấu hình nếu có. Ưu tiên token ngắn hạn và quyền tối thiểu thay cho credential lâu dài có quyền rộng.

### Protected variables trong merge request pipeline

Không giả định protected variables luôn có sẵn trong mọi MR pipeline. Khả năng truy cập phụ thuộc phiên bản GitLab, cấu hình project và điều kiện tin cậy của source/target branch, project nguồn và người khởi chạy. MR từ fork hoặc source branch không được bảo vệ thường không nên nhận secrets production.

Khi cần kiểm tra MR, dùng credential riêng có quyền nhỏ và dữ liệu test. Chỉ cấp protected secrets trong các điều kiện GitLab cho phép và khi tổ chức đã xác nhận source code, ref và người khởi chạy đủ tin cậy. Hãy kiểm tra tài liệu của đúng phiên bản GitLab đang vận hành trước khi bật tùy chọn cho phép protected variables/runners trong MR pipelines.

### Environment-scoped variables

Có thể giới hạn variable theo environment scope, ví dụ `production` hoặc `staging`. Job phải khai báo environment tương ứng để nhận biến đúng scope. Environment scope giúp thu hẹp nơi sử dụng, nhưng không thay thế protected variables, protected environment hay quyền sửa pipeline config.

### Không log secrets

- Không dùng `set -x` quanh lệnh chứa token/password.
- Không `echo` giá trị secret hoặc dump toàn bộ environment.
- Không lưu file credential vào artifacts/cache.
- Không truyền secrets qua dotenv report hoặc job output.
- Xóa file tạm sau khi dùng; ưu tiên secret file hoặc secret manager khi phù hợp.
- Rotate credential nếu có khả năng bị lộ trong log hoặc artifact.

## 10. Quyền của trigger token, API và CI_JOB_TOKEN

Pipeline có thể được khởi chạy bởi người dùng, schedule, API, trigger token hoặc job khác. Các credential này là chìa khóa để tạo pipeline và có thể làm job nhạy cảm chạy nếu rules cho phép.

| Cơ chế | Mục đích | Kiểm soát cần có |
| --- | --- | --- |
| Người dùng chạy pipeline trên giao diện | Khởi chạy pipeline thủ công | Role, quyền project, ref và quyền deploy environment |
| Pipeline schedule | Chạy pipeline theo lịch | Chủ sở hữu schedule, ref được chọn và quyền token khi schedule chạy |
| Pipeline trigger token | Cho hệ thống bên ngoài tạo pipeline | Lưu như secret, giới hạn project/ref, rotate và không đưa vào log |
| Pipeline API token | Tạo/quản lý pipeline qua API | Token scope tối thiểu, role của chủ token và ref/variables được phép |
| `CI_JOB_TOKEN` | Job hiện tại truy cập một số API/registry/project được cho phép | Job-token permissions, allowlist/cross-project access và quyền project |

### Trigger token không phải bằng chứng phê duyệt release

Một trigger token có thể khởi chạy pipeline, nhưng việc token tồn tại không có nghĩa release đã được phê duyệt. Nếu pipeline nhận `CI_PIPELINE_SOURCE=trigger`, job nhạy cảm cần rule riêng và phải xác minh ref/tag được bảo vệ cùng các kiểm soát approval phù hợp.

Không đưa trigger token vào URL được ghi log hoặc tham số command line hiển thị rộng. Lưu token trong secret store, giới hạn người truy cập và rotate khi thay đổi owner hoặc nghi ngờ lộ.

Ví dụ nếu tổ chức chủ động cho phép hệ thống release bên ngoài trigger publish job:

```yaml
publish-from-release-trigger:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger" && $CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/verify-release-request.sh "$CI_COMMIT_TAG"
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

Rule này chỉ cho job xuất hiện khi pipeline được tạo bằng trigger token trên protected tag có tên theo stable SemVer. `verify-release-request.sh` vẫn cần kiểm tra yêu cầu phát hành theo nguồn dữ liệu tin cậy. Nếu hệ thống bên ngoài không cần khởi chạy publish trực tiếp, không thêm nguồn `trigger` vào rule; để release pipeline chạy theo tag push đã được kiểm soát.

Với pipeline tạo qua API, nguồn thường được nhận diện bằng `CI_PIPELINE_SOURCE == "api"`; với pipeline chạy từ giao diện là `web`; với lịch là `schedule`. Chỉ cho phép các nguồn thực sự cần thiết. `CI_PIPELINE_SOURCE` cho biết cơ chế khởi chạy, không thay thế việc xác minh quyền của token hoặc người dùng đứng sau nó.

### `CI_JOB_TOKEN` và quyền truy cập liên project

`CI_JOB_TOKEN` được cấp riêng cho job đang chạy và có thời hạn theo vòng đời job. Token chỉ truy cập được những API/tài nguyên mà GitLab cho phép đối với job token, project và quyền của người dùng liên quan. Khi job cần đọc package hoặc artifact ở project khác, kiểm tra job-token permissions/allowlist và quyền của project nguồn/đích. Không coi `CI_JOB_TOKEN` là token có quyền truy cập mọi project.

Nếu một job dùng token để trigger pipeline khác, hãy kiểm tra endpoint và quyền được hỗ trợ trên phiên bản GitLab hiện tại. Hạn chế project/ref đích và tránh chuyển tiếp pipeline variables không cần thiết. Khi có thể, dùng cơ chế trigger/downstream có phạm vi rõ ràng thay vì một personal access token có quyền rộng.

### Hạn chế pipeline variables

Pipeline variables có thể override các biến cấu hình và ảnh hưởng script nếu job dùng biến không an toàn. Chỉ cho phép vai trò cần thiết truyền pipeline variables; dùng inputs/parameters có kiểu và validation nếu GitLab version hỗ trợ; validate giá trị trước khi đưa vào shell hoặc URL.

Không để người dùng truyền tùy ý `DEPLOY_ENV=production`, `SKIP_TESTS=true` hoặc package version không kiểm chứng rồi cho phép job thực hiện phát hành. Giá trị đầu vào phải được kiểm tra theo allowlist và policy project.

## 11. Bảo vệ CI config và các file include

Pipeline config là một phần của chuỗi cung ứng phần mềm. Nếu contributor có thể thay đổi `.gitlab-ci.yml` mà không qua review phù hợp, họ có thể thêm lệnh đọc biến, gửi dữ liệu ra ngoài hoặc đổi runner/job rules.

Các biện pháp nên áp dụng:

1. Bảo vệ default branch và release branches.
2. Dùng CODEOWNERS hoặc approval rules cho `.gitlab-ci.yml`, `.gitlab/ci/**`, Dockerfile CI và script deploy.
3. Review mọi thay đổi `include`, đặc biệt include từ project/URL bên ngoài.
4. Pin template include theo ref/version đáng tin cậy thay vì dùng nhánh mutable nếu policy yêu cầu tính lặp lại.
5. Không chạy pipeline config từ fork với production secrets hoặc runner privileged.
6. Tách runner untrusted và runner release/deploy.
7. Kiểm tra image CI, script và dependency có thể thực thi trong job.
8. Giữ log, artifact và cache không chứa credential.

Ví dụ CODEOWNERS minh họa:

```text
/.gitlab-ci.yml          @platform-team
/.gitlab/ci/             @platform-team
/scripts/deploy/         @release-managers
/Dockerfile.ci           @platform-team
```

Tên nhóm cần thay bằng team hoặc user thực tế trong project. CODEOWNERS chỉ tạo yêu cầu review theo cấu hình; hãy bảo đảm project có approval rule phù hợp và protected branch không cho bypass ngoài ý muốn.

## 12. Tách job nhạy cảm thành bước riêng

Không nên để một job duy nhất vừa chạy test từ mã chưa review, vừa nhận production secret, vừa deploy. Tách pipeline thành các vùng quyền:

```mermaid
flowchart LR
    A[MR pipeline] --> B[Lint và unit test]
    B --> C[Build artifact không có secret production]
    C --> D[Merge vào protected branch]
    D --> E[Release tag protected]
    E --> F[Build/test release]
    F --> G[Manual approval và protected environment]
    G --> H[Deploy production]
```

MR pipeline chỉ cần quyền đọc dependency và chạy test. Sau khi code được merge vào protected branch và tag release được tạo theo quy trình, pipeline release mới có thể publish hoặc deploy. Production secret chỉ được cấp cho job deploy tương ứng.

### Ví dụ tách test và deploy

```yaml
stages:
  - test
  - publish
  - deploy

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test.sh

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"

deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_TAG"
```

Job deploy cần được bảo vệ thêm bằng protected environment, protected variables và approval policy. YAML chỉ mô tả điều kiện xuất hiện job; quyền người thực hiện được cấu hình trong GitLab project/environment settings.

## 13. Quyền chạy manual job và approval

Một manual job có thể được bấm bởi người có quyền phù hợp trong project và environment. Với job không gắn protected environment, quyền chạy manual thường theo quyền truy cập pipeline/project; vì vậy không nên xem nút Play là cổng phân quyền production.

Để bảo vệ thao tác nhạy cảm:

- Gắn job với environment chính xác, ví dụ `production`.
- Đặt environment là protected và chỉ định nhóm được phép deploy.
- Dùng deployment approvals nếu project/phiên bản hỗ trợ và quy trình yêu cầu.
- Giới hạn ai được tạo protected tag.
- Dùng manual job như bước vận hành sau khi các quyền đã được cấu hình.
- Ghi nhận người deploy, tag, commit và package digest.

Nếu dùng nhiều approval, xác định rõ ai có thể approve và ai có thể deploy. Không để cùng một người tự thay đổi code, tạo tag, phê duyệt và deploy production nếu chính sách phân tách nhiệm vụ yêu cầu nhiều người.

## 14. Chẩn đoán khi job nhạy cảm xuất hiện sai hoặc thiếu

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Publish job xuất hiện trên feature branch | Rule chỉ kiểm tra `CI_COMMIT_REF_PROTECTED` hoặc branch pattern quá rộng | Kiểm tra `CI_COMMIT_TAG`, `CI_COMMIT_BRANCH` và `CI_PIPELINE_SOURCE` |
| Tag release không có publish job | Tag chưa protected, regex không khớp hoặc `workflow:rules` chặn tag pipeline | Kiểm tra protected tag pattern và pipeline graph |
| Protected variable không có trong job | Ref không protected, MR không đủ điều kiện hoặc environment scope không khớp | Kiểm tra ref, source/target project, user, project setting và scope |
| Manual deploy được người không mong muốn chạy | Chưa bảo vệ environment hoặc role được phép quá rộng | Kiểm tra protected environment và deployment permissions |
| Trigger token tạo pipeline không mong muốn | Token bị lộ hoặc rules cho phép ref/source quá rộng | Rotate token, kiểm tra audit và giới hạn job rules |
| Job chạy từ API nhưng không nên publish | Không phân biệt `CI_PIPELINE_SOURCE` hoặc không validate ref | Thêm điều kiện source/ref được phép và kiểm soát token |
| MR pipeline có thể đọc secret | Protected variables được bật trong ngữ cảnh MR không đủ tin cậy hoặc secret được khai báo không protected | Rà soát project setting, variable flags, runner và source fork |
| Thay đổi CI config bỏ qua approval | CODEOWNERS/approval rules không áp dụng hoặc protected branch cho phép bypass | Kiểm tra rule ownership, approval và quyền push trực tiếp |
| Hai deployment chạy đồng thời | Thiếu resource group hoặc tên resource group không thống nhất | Dùng `resource_group` chung theo environment |

Quy trình điều tra:

1. Xác định pipeline source, ref name, protected status và commit SHA.
2. Kiểm tra `workflow:rules` có tạo pipeline đúng loại không.
3. Kiểm tra job `rules` có giới hạn branch/tag/source theo policy không.
4. Xác minh branch/tag thật sự được bảo vệ trong project settings.
5. Kiểm tra quyền người chạy, trigger token hoặc API token.
6. Kiểm tra environment có protected và job khai báo đúng tên không.
7. Xác minh secrets có protected, đúng scope và không bị log/artifact lộ.
8. Kiểm tra audit/release metadata để biết side effect nào đã xảy ra.

## 15. Checklist bảo vệ job nhạy cảm

- Branch chính và branch phát hành được protected với quyền push/merge rõ ràng.
- Force push bị tắt trên branch cần giữ lịch sử ổn định.
- Tag phát hành có protected pattern và chỉ nhóm release được tạo.
- `.gitlab-ci.yml`, include và script deploy được review bởi owner phù hợp.
- `CI_COMMIT_REF_PROTECTED` được kết hợp với tag/branch và `CI_PIPELINE_SOURCE` cụ thể.
- Không dùng `when: manual` như cơ chế phân quyền duy nhất.
- Production environment được protected và giới hạn người deploy.
- Approval gate được cấu hình ở project/environment nếu quy trình yêu cầu.
- Protected variables/secrets có scope nhỏ, không cấp cho MR/fork không tin cậy.
- Trigger/API token được lưu kín, giới hạn quyền và rotate định kỳ/khi nghi ngờ lộ.
- `CI_JOB_TOKEN` được giới hạn theo job-token permissions và allowlist cần thiết.
- Pipeline variables được giới hạn role và validate trước khi dùng.
- Job test không nhận production secret; job deploy riêng nhận credential cần thiết.
- `resource_group` ngăn deployment đồng thời vào cùng môi trường.
- Release metadata lưu tag, commit, pipeline, package version và digest.

Protected branch bảo vệ nguồn mã; protected tag kiểm soát tín hiệu phát hành; protected environment giới hạn người triển khai. Khi kết hợp ba lớp này với rules theo nguồn pipeline, secrets có phạm vi nhỏ và quyền token được quản lý, các job nhạy cảm chỉ có thể chạy trong ngữ cảnh đã được project cho phép.
