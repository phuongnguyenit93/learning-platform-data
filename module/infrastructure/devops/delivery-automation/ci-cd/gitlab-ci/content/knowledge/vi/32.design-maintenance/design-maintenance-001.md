# Giữ pipeline dễ đọc với trách nhiệm rõ cho từng job

Bài học này thuộc chương **Thiết kế và bảo trì** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một pipeline dễ bảo trì cho người đọc biết mỗi job làm nhiệm vụ gì, cần đầu vào nào, tạo ra đầu ra nào và phụ thuộc vào bước nào. Khi một job vừa cài dependency, build, test, publish package, deploy rồi gửi thông báo, lỗi ở một phần có thể kéo theo nhiều side effect và khó xác định cần chạy lại từ đâu. Chia pipeline thành các job có trách nhiệm rõ giúp giới hạn phạm vi lỗi, tận dụng chạy song song, kiểm soát quyền và review thay đổi dễ hơn.

Bài học này trình bày cách thiết kế job theo một trách nhiệm chính, đặt tên nhất quán, tổ chức stage và `needs`, chia sẻ script/template mà không tạo lớp trừu tượng khó hiểu, quản lý `rules`, artifact và cache, đồng thời giữ các bước publish/deploy thành ranh giới có kiểm soát.

## 1. Job nên có một trách nhiệm chính

Một job là đơn vị thực thi có trạng thái, log, runner, timeout, retry và artifact riêng. Vì vậy, nên thiết kế mỗi job để hoàn thành một mục tiêu có thể mô tả bằng một câu ngắn.

Ví dụ về trách nhiệm rõ:

| Job | Trách nhiệm chính | Đầu ra hoặc kết quả |
| --- | --- | --- |
| `lint` | Kiểm tra style và quy tắc tĩnh | Trạng thái lint, report nếu có |
| `compile` | Biên dịch source code | Binary/classes đã build |
| `unit-tests` | Chạy unit test | Test result/report |
| `integration-tests` | Kiểm tra tương tác giữa các thành phần | Test report và kết quả integration |
| `package` | Đóng gói sản phẩm từ đầu ra đã kiểm thử | Package/archive/image |
| `publish-package` | Đưa package lên registry | Package version và URL |
| `deploy-staging` | Triển khai package vào staging | Deployment record/environment |
| `deploy-production` | Triển khai release vào production sau gate | Deployment record và version đang chạy |

Một job không cần chỉ có một command. Nhiều command liên quan có thể cùng thuộc một trách nhiệm, ví dụ compile có thể resolve dependency, biên dịch và tạo metadata build. Ranh giới nên dựa trên mục tiêu vận hành, không phải số dòng shell.

### Dấu hiệu một job đang ôm quá nhiều trách nhiệm

- Tên job là `build-and-deploy-and-notify` hoặc `all-in-one`.
- Job có nhiều credential khác nhau cho registry, cloud và notification.
- Khi test fail, job đã publish hoặc deploy một phần.
- Người vận hành phải retry toàn bộ job dù chỉ một bước độc lập bị lỗi.
- Job có `rules`, `when`, `allow_failure` và `environment` phức tạp để phục vụ nhiều tình huống khác nhau.
- Log dài, khó nhận biết phase nào tạo ra artifact hoặc side effect.

### Đừng chia nhỏ tới mức mỗi command là một job

Một job riêng cho `mkdir`, `echo` hoặc mỗi lệnh compiler sẽ làm pipeline có quá nhiều node, artifact truyền qua lại và thời gian khởi tạo runner. Hãy tách khi công việc có một trong các đặc điểm: mục tiêu khác, quyền khác, runner khác, điều kiện chạy khác, có thể chạy song song, có thể retry độc lập hoặc cần audit riêng.

## 2. Đặt tên job để đọc được pipeline graph

Tên job xuất hiện trong pipeline graph, log, API và thông báo. Tên nên mô tả hành động và đối tượng, dùng một quy ước thống nhất trong toàn project.

Ví dụ:

| Tên khó hiểu | Tên rõ hơn | Lý do |
| --- | --- | --- |
| `job1` | `lint-api` | Nêu hành động và component |
| `build` | `build-web` hoặc `compile-api` | Phân biệt sản phẩm được tạo |
| `test` | `unit-tests-api` | Nêu loại test và phạm vi |
| `deploy` | `deploy-staging` | Nêu môi trường đích |
| `release` | `publish-container-image` | Nêu side effect chính |
| `check2` | `verify-release-signature` | Nêu điều kiện đang được kiểm tra |

Một mẫu tên dễ đọc:

```text
<action>-<component>-<target>
```

Ví dụ `build-api`, `test-web-e2e`, `publish-container`, `deploy-staging`. Không cần ép mọi tên theo đúng một mẫu nếu tên tự nhiên đã đủ rõ; điều quan trọng là người đọc hiểu job làm gì mà không cần mở script ngay.

### Tên job và stage có vai trò khác nhau

- Job name định danh một đơn vị công việc.
- Stage nhóm các job theo pha lớn của pipeline.
- `needs` mô tả quan hệ phụ thuộc cụ thể giữa các job.

Không đặt stage quá chi tiết theo từng job, ví dụ `stage: compile-api` chỉ có một job `compile-api`. Stage nên biểu thị pha chung như `validate`, `build`, `test`, `package`, `deploy`.

## 3. Tổ chức stage theo dòng công việc

Stages giúp người đọc nhận ra trình tự tổng thể. Theo mặc định, GitLab chạy các job ở stage sau khi các job bắt buộc ở stage trước hoàn tất, trừ khi quan hệ DAG với `needs` cho phép job bắt đầu sớm hơn.

Một cấu trúc phổ biến:

```yaml
stages:
  - validate
  - build
  - test
  - package
  - deploy
```

| Stage | Câu hỏi cần trả lời | Job thường gặp |
| --- | --- | --- |
| `validate` | Thay đổi có đáp ứng quy tắc cơ bản? | lint, format-check, config-validate |
| `build` | Source có tạo được sản phẩm? | compile, build-image |
| `test` | Sản phẩm có đáp ứng yêu cầu? | unit-tests, integration-tests, e2e-tests |
| `package` | Sản phẩm đã được đóng gói và định danh? | package, sign, generate-sbom |
| `deploy` | Sản phẩm được đưa tới môi trường nào? | deploy-review, deploy-staging, deploy-production |

Stage là lớp tổ chức, không phải hàng rào bảo mật. Nếu `publish` hoặc `deploy` là thao tác nhạy cảm, cần rules, protected refs, protected environments và quyền token riêng.

### Tránh quá nhiều stage

Pipeline có 15 stage nhưng mỗi stage chỉ chứa một job thường khó đọc hơn pipeline có 5 stage với job được đặt tên tốt. Tách stage mới khi nó tạo ra ranh giới thực sự: cần hoàn tất một nhóm kiểm tra trước nhóm tiếp theo, có approval gate, hoặc muốn thể hiện pha riêng trong graph.

## 4. Dùng `needs` để mô tả dependency thực tế

`needs` cho phép một job bắt đầu khi các job phụ thuộc trực tiếp hoàn tất, không cần đợi toàn bộ job ở stage trước. Nó tạo pipeline dạng DAG (directed acyclic graph), giúp chạy song song và giảm thời gian chờ.

Ví dụ:

```yaml
stages:
  - build
  - test
  - package

build-api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

unit-tests-api:
  stage: test
  script:
    - ./scripts/test-unit-api.sh

integration-tests-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./scripts/test-integration-api.sh dist/api/

package-api:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: unit-tests-api
      artifacts: false
    - job: integration-tests-api
      artifacts: false
  script:
    - ./scripts/package-api.sh dist/api/
```

`unit-tests-api` và `integration-tests-api` có thể chạy song song sau khi stage build hoàn tất. Unit test chạy trên source và không cần artifact build; integration test cần file từ `build-api`. `package-api` chỉ chạy sau khi build và cả hai nhóm test hoàn tất thành công. Artifact chỉ được tải từ `build-api` vào các job khai báo `artifacts: true`.

```mermaid
flowchart TD
    A[build-api] --> B[unit-tests-api]
    A --> C[integration-tests-api]
    A --> D[package-api]
    B --> D
    C --> D
```

### Chỉ khai báo dependency cần thiết

Nếu job chỉ cần đợi test hoàn tất nhưng không cần file của test job, đặt `artifacts: false`. Nếu job cần binary hoặc report, khai báo artifact cần tải. Dependency rõ giúp reviewer hiểu dữ liệu nào đi giữa các job và tránh tải artifact không cần thiết.

### Chú ý job có `rules` khác nhau

Nếu job A chỉ tồn tại trên tag nhưng job B luôn khai báo `needs: [A]`, pipeline branch có thể lỗi khi dependency không tồn tại. Hãy làm cho rules của các job liên quan tương thích, hoặc dùng `needs:optional` khi dependency thực sự có thể vắng mặt và pipeline vẫn hợp lệ nếu thiếu nó.

Ví dụ optional dependency:

```yaml
release-summary:
  stage: package
  needs:
    - job: publish-prerelease
      optional: true
  script:
    - ./scripts/create-release-summary.sh
```

Không dùng `optional: true` để che một dependency bắt buộc. Nếu job cần artifact hoặc kết quả của job khác để đúng đắn, dependency đó phải tồn tại và phải được kiểm tra.

## 5. Tách build, test, package và deploy

Một thiết kế dễ hiểu thường tạo sản phẩm một lần, test sản phẩm đó rồi chuyển tiếp cùng sản phẩm tới publish/deploy. Điều này giảm nguy cơ build lại tạo ra binary khác với binary đã được kiểm tra.

```mermaid
flowchart LR
    A[Source commit] --> B[Build]
    B --> C[Artifact]
    C --> D[Unit/Integration tests]
    D --> E[Package/Sign]
    E --> F[Publish]
    F --> G[Deploy staging]
    G --> H[Approval]
    H --> I[Deploy production]
```

Mỗi bước có trách nhiệm riêng:

- Build tạo output từ source commit.
- Test kiểm tra source hoặc artifact theo mục tiêu của bộ test.
- Package chuẩn hóa sản phẩm, checksum và metadata.
- Sign tạo bằng chứng cho đúng sản phẩm đã được test.
- Publish lưu sản phẩm vào registry.
- Deploy đưa đúng version/digest tới environment.
- Approval kiểm soát ai cho phép thay đổi môi trường nhạy cảm.

Không để job `test-and-publish` vừa chạy test vừa upload package ra registry nếu publish chỉ được phép sau approval. Nếu test fail, job có thể đã tạo side effect; tách job giúp thứ tự và quyền rõ hơn.

## 6. Ví dụ pipeline có trách nhiệm rõ cho từng job

Ví dụ sau minh họa một project có merge request, branch pipeline và tag pipeline. Các job kiểm tra/build/test/package dùng chung rules để dependency luôn hiện diện; staging chỉ deploy từ default branch; release chỉ publish từ protected stable tag.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH'

stages:
  - validate
  - build
  - test
  - package
  - publish
  - deploy

.ci_rules: &ci_rules
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  - if: '$CI_COMMIT_BRANCH'
  - if: '$CI_COMMIT_TAG'

lint:
  stage: validate
  rules: *ci_rules
  script:
    - ./scripts/lint.sh

build-app:
  stage: build
  rules: *ci_rules
  script:
    - ./scripts/build.sh
    - mkdir -p dist
    - cp build/app.jar dist/app.jar
  artifacts:
    paths:
      - dist/app.jar
    expire_in: 7 days

unit-tests:
  stage: test
  rules: *ci_rules
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/*.xml

integration-tests:
  stage: test
  rules: *ci_rules
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/app.jar
  artifacts:
    when: always
    reports:
      junit: reports/integration/*.xml

package-app:
  stage: package
  rules: *ci_rules
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - ./scripts/package-release.sh dist/app.jar
  artifacts:
    paths:
      - release/
    expire_in: 30 days

deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: package-app
      artifacts: true
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh release/ staging

publish-release:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  needs:
    - job: package-app
      artifacts: true
  script:
    - ./scripts/publish.sh release/ "$CI_COMMIT_TAG"
```

Trong ví dụ:

- `lint` chỉ kiểm tra quy tắc source.
- `build-app` tạo JAR và chuyển qua artifact.
- `unit-tests` chạy test độc lập trên source.
- `integration-tests` nhận JAR để test hành vi tích hợp.
- `package-app` đợi build và cả hai nhóm test rồi tạo release package.
- `deploy-staging` chỉ xuất hiện trên default branch và triển khai staging.
- `publish-release` chỉ xuất hiện trên protected stable tag.

Các job `lint`, `build-app`, `unit-tests`, `integration-tests` và `package-app` dùng cùng rules để các `needs` bắt buộc không trỏ tới job vắng mặt. Pipeline thật cần điều chỉnh đường dẫn artifact, công cụ build, tag policy và registry theo project.

## 7. Tái sử dụng script mà vẫn giữ trách nhiệm trong YAML

Khi nhiều job dùng chung thao tác, đưa logic vào script có tên rõ ràng trong repository:

```text
scripts/
  ci/
    lint.sh
    build.sh
    test-unit.sh
    test-integration.sh
    package-release.sh
  deploy/
    deploy-staging.sh
    deploy-production.sh
```

Job YAML nên cho thấy mục tiêu, điều kiện, dependency, runner, environment và artifact. Script chứa chi tiết thực thi dài. Cách chia này giúp:

- Review thay đổi shell script như source code bình thường.
- Chạy script cục bộ khi tái hiện lỗi.
- Dùng lại script trong job khác mà không copy/paste.
- Viết test cho logic phức tạp ở mức script/tool.
- Giữ YAML ngắn và thể hiện rõ orchestration.

Không chuyển mọi thứ vào một `ci.sh` duy nhất với hàng chục tham số boolean như `--build --test --publish --deploy`. Một script điều phối quá rộng chỉ di chuyển độ phức tạp từ YAML sang shell và làm mất ranh giới job. Tách script theo trách nhiệm tương ứng.

### Tham số hóa có giới hạn

Script có thể nhận các tham số như component, version hoặc environment. Validate giá trị theo allowlist trước khi dùng trong shell command, URL hoặc đường dẫn. Không nhận một chuỗi command tùy ý từ pipeline variable rồi chạy bằng `eval`.

## 8. Dùng `extends` và hidden jobs để chia sẻ cấu hình

Khi nhiều job có cấu hình chung như image, tags, retry hoặc before_script, có thể tạo hidden job bắt đầu bằng dấu chấm rồi dùng `extends`:

```yaml
.node-job:
  image: node:22-alpine
  tags:
    - linux
    - docker
  before_script:
    - npm ci
  interruptible: true

lint-web:
  extends: .node-job
  stage: validate
  script:
    - npm run lint

test-web:
  extends: .node-job
  stage: test
  script:
    - npm test -- --ci
```

Hidden job `.node-job` không được chạy trực tiếp; nó cung cấp cấu hình để job cụ thể kế thừa. Người đọc vẫn thấy rõ mỗi job làm gì qua `script`, stage và tên job.

### Hiểu cách merge của `extends`

GitLab thực hiện reverse deep merge cho các hash/map ở các lớp kế thừa. Tuy nhiên, các array như `script`, `before_script`, `rules`, `tags` không được nối tự động theo cách nhiều người thường kỳ vọng; giá trị ở job con có thể thay thế array của parent. Hãy kiểm tra cấu hình đã merge trong CI Lint/pipeline editor nếu job kế thừa phức tạp.

Ví dụ, nếu parent có:

```yaml
.base:
  before_script:
    - echo "prepare"
    - npm ci
```

và job con khai báo:

```yaml
lint-web:
  extends: .base
  before_script:
    - echo "lint setup"
  script:
    - npm run lint
```

`before_script` của job con thay thế danh sách ở parent; lệnh `npm ci` không tự được nối thêm. Nếu cần chạy cả hai, viết lại danh sách đầy đủ hoặc dùng YAML anchor phù hợp trong cùng file.

### Không tạo quá nhiều tầng kế thừa

Một chuỗi nhiều hidden job như `.base` → `.node` → `.frontend` → `.test` → `.test-linux` → `unit-tests` khiến người review phải mở nhiều định nghĩa để biết job thực sự chạy gì. Giữ số tầng kế thừa thấp và đặt tên theo cấu hình dùng chung, không theo tên một job cụ thể.

## 9. Dùng YAML anchors cho các đoạn lặp trong cùng file

YAML anchors/aliases có thể tái sử dụng một đoạn cấu hình:

```yaml
.common_rules: &common_rules
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  - if: '$CI_COMMIT_BRANCH'
  - if: '$CI_COMMIT_TAG'

lint:
  stage: validate
  rules: *common_rules
  script:
    - ./scripts/lint.sh

unit-tests:
  stage: test
  rules: *common_rules
  script:
    - ./scripts/test-unit.sh
```

Anchors phù hợp với đoạn YAML lặp nhỏ trong cùng file. Chúng không phải cơ chế chia sẻ qua nhiều file include; anchor được khai báo trong một file không nên được tham chiếu từ file khác. Khi cần tái sử dụng giữa file, dùng `include` và `extends` hoặc CI/CD component theo khả năng GitLab version/project.

### Khi nào nên dùng anchor, khi nào dùng `extends`?

| Tình huống | Cách phù hợp |
| --- | --- |
| Lặp một list `rules` hoặc một map nhỏ trong cùng file | YAML anchor |
| Nhiều job dùng chung image/tags/cache/before_script | Hidden job + `extends` |
| Nhiều project dùng chung template được version hóa | `include` hoặc CI/CD component |
| Chỉ có hai job với cấu hình rất ngắn | Có thể lặp lại để dễ đọc |

Đừng loại bỏ mọi dòng lặp bằng mọi giá. Một đoạn khai báo ngắn, rõ ràng có thể dễ bảo trì hơn một abstraction khiến người đọc phải tìm định nghĩa ở xa.

## 10. Chia pipeline thành file bằng `include`

Khi `.gitlab-ci.yml` quá dài, có thể tách theo domain hoặc nhóm job:

```yaml
include:
  - local: '.gitlab/ci/validate.yml'
  - local: '.gitlab/ci/build.yml'
  - local: '.gitlab/ci/test.yml'
  - local: '.gitlab/ci/release.yml'

stages:
  - validate
  - build
  - test
  - package
  - deploy
```

Cấu trúc thư mục ví dụ:

```text
.gitlab-ci.yml
.gitlab/
  ci/
    validate.yml
    build.yml
    test.yml
    release.yml
```

Mỗi file nên có một phạm vi dễ đoán. `build.yml` định nghĩa job build; `test.yml` định nghĩa test; `release.yml` định nghĩa publish/deploy. Tránh chia file theo số dòng hoặc tạo file riêng cho mỗi job nếu không có lợi ích về ownership/reuse.

### Quy tắc với include

- Ưu tiên `include:local` cho cấu hình thuộc cùng repository.
- Với include từ project khác, pin ref/tag đáng tin cậy thay vì trỏ vào branch thay đổi liên tục khi cần tính ổn định.
- Review template bên ngoài như code có thể thực thi.
- Ghi rõ file nào định nghĩa stage, workflow và default để tránh cấu hình bị phân tán.
- Tránh nhiều file cùng ghi đè `workflow`, `default` hoặc job cùng tên mà không có chủ đích.
- Dùng CI Lint/merged YAML để hiểu cấu hình cuối cùng sau include và extends.

`include` giúp tổ chức cấu hình; nó không tự tạo boundary bảo mật. File include có thể định nghĩa script và rules nên cần cùng mức review với `.gitlab-ci.yml`.

## 11. Dùng `default` cho cấu hình chung có ý nghĩa

`default` phù hợp với cấu hình áp dụng cho phần lớn job, ví dụ image, retry, interruptible hoặc cache chung:

```yaml
default:
  image: alpine:3.20
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

stages:
  - validate
  - test

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit-tests:
  stage: test
  image: registry.example.invalid/ci/test-tools:PINNED_VERSION
  script:
    - ./scripts/test.sh
```

`unit-tests` ghi đè image mặc định bằng image phù hợp. Chỉ dùng default cho giá trị thực sự phổ biến; nếu một nhóm job cần runner, image hoặc quyền khác, tạo template riêng hoặc khai báo tại job.

### Default không phải merge sâu mọi cấu hình

Các keyword được hỗ trợ trong `default` được áp dụng khi job không định nghĩa keyword tương ứng. Khi job khai báo keyword riêng, giá trị job có thể thay thế giá trị default thay vì tự merge từng phần. Hãy kiểm tra hành vi keyword cụ thể theo GitLab version và tránh đặt một cấu hình mặc định khiến job đặc biệt vô tình kế thừa quyền hoặc hành vi không mong muốn.

## 12. Giữ `rules` dễ đọc và nhất quán

`rules` quyết định job có được đưa vào pipeline, với thuộc tính như `if`, `changes`, `exists`, `when` và `allow_failure`. Khi rule quá dài hoặc trùng lặp giữa nhiều job, rất khó biết job nào xuất hiện trên branch, tag, merge request hay schedule.

Nguyên tắc:

- Dùng `workflow:rules` để quyết định loại pipeline được phép tạo.
- Dùng job `rules` để xác định job phù hợp với pipeline đã tạo.
- Đặt điều kiện cụ thể trước điều kiện tổng quát.
- Dùng `CI_COMMIT_TAG` cho tag pipeline và `CI_COMMIT_BRANCH` cho branch pipeline.
- Không chỉ dựa vào `CI_PIPELINE_SOURCE == "push"` nếu cần phân biệt branch push với tag push.
- Dùng protected ref check cho job phát hành, kết hợp điều kiện ref/source cụ thể.
- Tái sử dụng rules ngắn bằng anchor hoặc template nếu chúng thực sự giống nhau.

Ví dụ:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH'

unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/test-unit.sh

publish-release:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-release.sh "$CI_COMMIT_TAG"
```

`unit-tests` chạy trong các pipeline được chọn; `publish-release` chỉ xuất hiện trên protected stable tag. Khi nhiều job dùng cùng một rule, anchor/template có thể giúp chúng đồng bộ. Tuy nhiên, đừng dùng chung rule nếu một job cần chạy trên MR còn job khác chỉ được chạy trên protected ref.

### `rules:changes` và monorepo

Với monorepo, `rules:changes` có thể giúp chỉ chạy job của component bị ảnh hưởng. Khi job phụ thuộc vào job build có điều kiện, cần thiết kế rules tương thích hoặc dùng `needs:optional` đúng mục đích. Nếu dependency là bắt buộc để tạo package, không nên để job package xuất hiện khi build tương ứng bị loại.

## 13. Phân biệt artifact và cache trong thiết kế job

Artifact là đầu ra cần truyền giữa job hoặc lưu lại để tải/review. Cache chủ yếu tăng tốc bằng cách giữ dependency hoặc dữ liệu có thể tái tạo.

| Tiêu chí | Artifact | Cache |
| --- | --- | --- |
| Mục đích | Chuyển sản phẩm/report giữa job và lưu kết quả | Tăng tốc job bằng dữ liệu có thể tái tạo |
| Tính đúng đắn | Job downstream có thể cần chính xác artifact này | Cache miss phải vẫn chạy đúng |
| Ví dụ | JAR, binary, package, JUnit report, SBOM | npm cache, Maven repository cache, compiler cache |
| Quan hệ | Gắn với job/pipeline và retention | Có thể được chia sẻ theo cache key/scope |
| Bảo mật | Có thể chứa source, binary hoặc report nội bộ | Có thể chứa file được thực thi lại; cần trust boundary |

Ví dụ cache dependency:

```yaml
default:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit-tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Ví dụ artifact output:

```yaml
build-web:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Không dùng cache thay cho artifact cần thiết để deploy. Nếu package cần được kiểm tra và phát hành đúng binary đã build, lưu nó bằng artifact/package registry có retention phù hợp.

## 14. Đặt ranh giới quyền và side effect theo job

Job có thể được phân loại theo mức tác động:

| Nhóm job | Ví dụ | Quyền nên có |
| --- | --- | --- |
| Kiểm tra source | lint, unit test | Không cần production secrets |
| Build/package | compile, package | Chỉ quyền đọc dependency và ghi artifact cần thiết |
| Publish | upload package/image | Token registry có scope tối thiểu; chạy trên ref được phép |
| Deploy review/staging | provision app, deploy staging | Credential riêng cho môi trường tương ứng |
| Deploy production | deploy release | Protected environment, approval, token production và runner phù hợp |

Tách job giúp credential chỉ được cấp ở bước cần dùng. Ví dụ, không đưa `PRODUCTION_DEPLOY_TOKEN` vào job unit test chỉ vì một job tổng hợp đang làm cả test lẫn deploy.

### Không đặt side effect trước quality gate

Thứ tự dễ review:

1. Validate source và config.
2. Build sản phẩm.
3. Test sản phẩm.
4. Tạo package/signature/metadata.
5. Publish sau khi các gate cần thiết đạt.
6. Deploy theo môi trường và approval.

Nếu một job cần tạo resource tạm để test, ghi rõ resource owner, cleanup và TTL. Nếu job bị hủy, tài nguyên không nên tồn tại vô thời hạn.

## 15. Quản lý `allow_failure`, retry và timeout rõ ràng

Các thuộc tính điều khiển failure/retry ảnh hưởng trực tiếp cách đọc pipeline:

- `allow_failure: true` cho phép job thất bại mà pipeline vẫn có thể tiếp tục/thành công theo policy.
- `retry` chạy lại job khi lỗi thuộc điều kiện cấu hình; không nên retry mọi lỗi logic.
- `timeout` giới hạn thời gian tối đa cho job.
- `interruptible` cho biết job có thể bị auto-cancel theo chính sách khi pipeline mới xuất hiện hay không.

Ví dụ job lint không bắt buộc trong một nhánh thử nghiệm:

```yaml
experimental-lint:
  stage: validate
  allow_failure: true
  script:
    - ./scripts/lint-experimental.sh
```

Ví dụ retry lỗi runner hệ thống:

```yaml
build-app:
  stage: build
  retry:
    max: 1
    when:
      - runner_system_failure
  timeout: 20 minutes
  script:
    - ./scripts/build.sh
```

Không dùng `allow_failure: true` cho security scan, signature verification hoặc quality gate bắt buộc. Không retry job deploy có side effect nếu script chưa idempotent hoặc chưa xác định được lần chạy trước đã thay đổi môi trường đến đâu.

## 16. Dùng `parallel` và `parallel:matrix` khi trách nhiệm giống nhau

Nếu cùng một test suite cần chạy trên nhiều runtime/OS, không nên copy một job cho từng phiên bản. `parallel:matrix` biểu diễn cùng một trách nhiệm với nhiều bộ tham số:

```yaml
test-runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: [20, 22]
        OS_IMAGE: ["node:20-bookworm", "node:22-bookworm"]
  image: "$OS_IMAGE"
  script:
    - node --version
    - npm ci
    - npm test
```

Ví dụ trên chỉ minh họa ý tưởng; nếu cần đảm bảo mapping version-image chính xác, khai báo các cặp biến theo từng entry thay vì tạo tích Descartes không mong muốn. Một cách rõ ràng hơn:

```yaml
test-runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: "20"
        OS_IMAGE: "node:20-bookworm"
      - NODE_VERSION: "22"
        OS_IMAGE: "node:22-bookworm"
  image: "$OS_IMAGE"
  script:
    - test "$(node -p 'process.versions.node.split(".")[0]')" = "$NODE_VERSION"
    - npm ci
    - npm test
```

Mỗi matrix instance có job identity/log riêng. Tên job và variables cần giúp người đọc biết instance nào thất bại. Không dùng matrix để gom các công việc khác bản chất, ví dụ build, publish và deploy vào một job đa mục đích.

## 17. Tránh các mẫu thiết kế làm pipeline khó đọc

| Mẫu khó bảo trì | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Một job làm mọi thứ | Quyền, side effect và lỗi trộn lẫn | Tách validate/build/test/package/publish/deploy |
| Tên job chung chung | Khó hiểu graph khi có nhiều component | Đặt tên theo action và target |
| Stage cho từng job | Graph dài nhưng không thể hiện pha lớn | Nhóm job theo validate/build/test/deploy |
| Copy/paste cấu hình nhiều lần | Rules/image/tags drift giữa job | Dùng anchor/extends/include ở mức hợp lý |
| Abstraction quá sâu | Phải mở nhiều file để hiểu job | Giữ ít tầng kế thừa và script có tên rõ |
| Script điều phối khổng lồ | Mất trạng thái và retry độc lập của từng bước | Tách script theo trách nhiệm job |
| `needs` không rõ | Job tải artifact thừa hoặc chạy trước dependency cần thiết | Khai báo dependency và `artifacts` tường minh |
| `rules` quá rộng | Job nhạy cảm xuất hiện sai pipeline | Phân biệt MR/branch/tag/source/protected ref |
| Dùng cache làm sản phẩm | Deploy không chắc dùng đúng binary đã test | Dùng artifact/package registry |
| Job có quyền quá rộng | Test job có thể publish/deploy ngoài ý muốn | Tách credential và runner theo side effect |
| `allow_failure` tràn lan | Pipeline xanh dù gate quan trọng fail | Chỉ cho phép failure với kiểm tra không bắt buộc |

## 18. Review pipeline như review code

Trước khi merge thay đổi `.gitlab-ci.yml`, reviewer nên có thể trả lời nhanh:

1. Pipeline được tạo từ những nguồn nào?
2. Mỗi job có trách nhiệm chính gì?
3. Job cần input nào và tạo output nào?
4. Job nào có thể chạy song song?
5. `needs` có phản ánh dependency thực tế không?
6. Artifact nào được truyền và job nào cần tải chúng?
7. Cache có thể tái tạo và được tách theo trust boundary chưa?
8. Rules có tương thích với dependency và đúng loại pipeline không?
9. Job nào có side effect hoặc nhận secrets?
10. Ai được phép publish/deploy và điều kiện approval nằm ở đâu?
11. Retry/timeout/allow_failure có thể che lỗi hay lặp side effect không?
12. Người mới có thể tìm script và hiểu mục đích job mà không phải lần theo nhiều tầng abstraction không?

### Kiểm tra cấu hình đã hợp nhất

Khi dùng `include`, `extends`, anchors và `default`, YAML nguồn không luôn cho thấy toàn bộ cấu hình cuối cùng. Dùng CI Lint hoặc pipeline editor của GitLab để kiểm tra syntax và merged configuration. Kiểm tra đặc biệt:

- Job có đúng `stage`, `image`, `tags`, `rules` và `script` không?
- `extends` có làm mất array `before_script`, `rules` hoặc `tags` không?
- `needs` có trỏ tới job tồn tại trong mọi pipeline type không?
- `default` có bị job override theo ý muốn không?
- Include có lấy đúng ref/version không?
- Job nhạy cảm có xuất hiện trên branch/MR không được phép không?

CI Lint xác nhận cấu hình hợp lệ theo GitLab parser và một số logic pipeline; nó không chứng minh script an toàn, credential có quyền tối thiểu hay deployment đúng. Vẫn cần review nội dung script và policy project.

## 19. Quy trình cải thiện pipeline hiện có

Khi pipeline đã dài và khó hiểu, không nên đổi toàn bộ cấu trúc cùng lúc. Tiến hành theo các bước nhỏ:

1. Vẽ lại pipeline hiện tại: stage, job, `needs`, artifact và side effect.
2. Đánh dấu job có nhiều trách nhiệm hoặc tên không thể hiện mục tiêu.
3. Xác định input/output của từng job và job nào thực sự phụ thuộc nhau.
4. Tách một job đa mục đích thành các job nhỏ theo ranh giới quyền hoặc kết quả.
5. Đưa shell logic lặp vào script có tên rõ ràng.
6. Chia sẻ cấu hình lặp bằng anchor/extends/include khi giảm được duplication mà không che logic.
7. Rà rules và needs cùng lúc để tránh job dependency vắng mặt.
8. Kiểm tra artifact/cache và giới hạn quyền/secret theo job.
9. Chạy CI Lint, sau đó thử trên merge request hoặc branch thử nghiệm.
10. So sánh pipeline graph, thời gian, số job, artifact và khả năng điều tra lỗi trước/sau.

### Đo kết quả thay đổi

Không chỉ đo số dòng YAML giảm. Một pipeline tốt hơn khi:

- Tên job và graph cho thấy rõ công việc.
- Lỗi được khoanh vùng nhanh hơn.
- Job độc lập có thể chạy song song.
- Retry không lặp lại side effect không cần thiết.
- Artifact đúng được truyền tới bước sau.
- Secrets và quyền chỉ cấp cho job cần dùng.
- Rules dễ kiểm tra và không tạo job thiếu dependency.
- Thay đổi template có phạm vi ảnh hưởng dự đoán được.

## 20. Checklist giữ pipeline dễ đọc và dễ bảo trì

- Mỗi job có một trách nhiệm chính, diễn đạt được bằng một câu.
- Tên job nêu hành động và component/environment.
- Stage biểu thị pha lớn, không phải tên job.
- `needs` mô tả dependency thực tế và tránh dependency không cần thiết.
- `artifacts: true/false` được khai báo phù hợp với dữ liệu job cần.
- Job liên quan có rules tương thích; optional dependency chỉ dùng khi thực sự optional.
- Build/test/package/publish/deploy được tách theo mục tiêu và side effect.
- Script dài được đưa vào file có tên rõ trong repository.
- `extends`, anchors và includes giảm lặp nhưng không che logic.
- Số tầng kế thừa thấp; arrays bị override được hiểu rõ.
- `default` chỉ chứa cấu hình chung thực sự phù hợp.
- Rules phân biệt pipeline source, branch, tag và protected ref.
- Artifact dùng cho sản phẩm cần truy vết; cache chỉ dùng để tăng tốc.
- Credential và runner được giới hạn theo trách nhiệm job.
- Retry/timeout/allow_failure không che lỗi hoặc lặp side effect.
- Matrix chỉ dùng cho cùng một trách nhiệm với các biến thể đầu vào.
- CI Lint/merged configuration được kiểm tra trước khi merge.
- Pipeline được cải thiện theo từng bước và so sánh kết quả vận hành.

Pipeline dễ đọc là pipeline mà người khác có thể hiểu trách nhiệm của từng job, dữ liệu đi qua các bước và điều kiện cho phép side effect mà không phải đoán. Khi mỗi job có mục tiêu rõ, stage/needs phản ánh đúng dependency và cấu hình chung được tái sử dụng vừa đủ, pipeline sẽ dễ review, dễ điều tra lỗi và an toàn hơn khi tiếp tục mở rộng.
