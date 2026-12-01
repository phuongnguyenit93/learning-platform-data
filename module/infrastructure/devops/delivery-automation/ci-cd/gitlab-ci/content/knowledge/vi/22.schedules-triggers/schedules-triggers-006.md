# Phân biệt tạo pipeline với chạy lại một job đã tồn tại

Trong GitLab CI/CD, **tạo pipeline mới** và **retry một job** là hai thao tác khác nhau. Tạo pipeline mới bắt đầu một lần điều phối CI/CD mới cho một branch hoặc tag; GitLab nạp cấu hình tại thời điểm tạo, đánh giá lại workflow và rules, rồi tạo các job phù hợp. Retry một job tạo một instance mới của job trong pipeline đã tồn tại, giữ nguyên ngữ cảnh pipeline và cấu hình đã được resolve trước đó.

Phân biệt đúng hai thao tác giúp tránh chạy lại toàn bộ build khi chỉ một job gặp lỗi tạm thời, đồng thời tránh dùng retry khi cần áp dụng thay đổi mới trong `.gitlab-ci.yml`, biến đầu vào hoặc commit nguồn.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài này giải thích vòng đời của pipeline và job, cách tạo pipeline mới qua UI, schedule, trigger và API, cách retry một job, cách nhận diện lần chạy bằng CI/CD variables và cách chọn thao tác phù hợp.

## 1. Phân biệt pipeline và job

**Pipeline** là lần điều phối một tập job theo cấu hình CI/CD tại một ref và commit cụ thể. Pipeline chứa thông tin về project, source, ref, SHA, trạng thái và các job được tạo.

**Job** là một đơn vị công việc trong pipeline. Job có script, stage, runner requirements, variables, artifacts và trạng thái thực thi riêng. Một pipeline có thể có nhiều job chạy tuần tự hoặc song song.

Ví dụ:

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./gradlew assemble

unit_tests:
  stage: test
  script:
    - ./gradlew test

package_app:
  stage: package
  script:
    - ./gradlew jar
  artifacts:
    paths:
      - build/libs/
~~~

Khi một commit được push lên branch và tạo pipeline:

1. GitLab nạp và resolve cấu hình CI/CD.
2. GitLab đánh giá `workflow:rules` để quyết định có tạo pipeline hay không.
3. GitLab đánh giá `rules` của từng job để quyết định job nào được thêm vào pipeline.
4. Các job được đưa vào graph theo stage và `needs`.
5. Runner thực thi từng job khi đủ điều kiện.

Pipeline có ID riêng, ví dụ `CI_PIPELINE_ID=8124`. Mỗi job instance cũng có ID riêng, ví dụ `CI_JOB_ID=44120`.

## 2. Tạo pipeline mới nghĩa là gì?

Tạo pipeline mới tạo ra một pipeline record mới. Pipeline có pipeline ID mới, cấu hình được resolve tại thời điểm tạo, và các job được xác định lại theo ref, commit, source, inputs và variables của lần chạy mới.

Một pipeline mới có thể được tạo bởi:

- Push commit lên branch hoặc tag.
- Tạo merge request hoặc cập nhật nhánh nguồn của merge request.
- Chọn **Build > Pipelines > New pipeline** trong giao diện GitLab.
- Một pipeline schedule đến thời điểm chạy hoặc được chạy thủ công từ schedule.
- Trigger token hoặc Pipelines API.
- Một parent pipeline kích hoạt child pipeline.
- Các sự kiện khác được GitLab hỗ trợ.

Khi tạo pipeline mới, GitLab đánh giá lại cấu hình. Vì vậy, pipeline có thể có số job, rules, image, script hoặc stages khác với pipeline cũ nếu cấu hình hoặc đầu vào đã thay đổi.

Ví dụ: pipeline cũ được tạo khi `.gitlab-ci.yml` chỉ có ba job. Sau đó nhóm thêm job security scan và push thay đổi cấu hình. Nếu tạo pipeline mới trên commit chứa thay đổi, job security scan có thể xuất hiện. Retry một job trong pipeline cũ vẫn sử dụng cấu hình mà pipeline đó đã resolve khi được tạo.

## 3. Retry một job nghĩa là gì?

Retry job tạo một **job instance mới** cho cùng job đã có trong pipeline. Theo tài liệu GitLab, retry có thể thực hiện sau khi job hoàn tất, bất kể trạng thái cuối cùng là failed, success hay canceled, miễn job chưa bị archive và người dùng có quyền phù hợp.

Khi retry một job:

- Job instance mới có `CI_JOB_ID` mới.
- Job vẫn thuộc cùng pipeline, nên `CI_PIPELINE_ID` không đổi.
- Job chạy với cùng parameters và variables như lần chạy trước.
- Commit SHA, ref và cấu hình pipeline vẫn là ngữ cảnh của pipeline ban đầu.
- Nếu job tạo artifacts, artifacts mới được tạo và lưu.
- Lần retry được gắn với người thực hiện retry.

Ví dụ:

~~~text
Pipeline #8124
  Ref: main
  SHA: a1b2c3d4
  Config: .gitlab-ci.yml đã resolve lúc pipeline được tạo

  build_app       job #44120  success
  unit_tests      job #44121  failed
  package_app     job #44122  skipped

Retry unit_tests:

Pipeline #8124  (vẫn là pipeline cũ)
  build_app       job #44120  success
  unit_tests      job #44890  retry instance mới
  package_app     theo trạng thái và điều kiện hiện tại của pipeline
~~~

Job retry có ID mới, nhưng không tạo pipeline ID mới. Đây là dấu hiệu dễ kiểm tra nhất khi đối chiếu lịch sử pipeline.

## 4. So sánh tạo pipeline mới và retry job

| Tiêu chí | Tạo pipeline mới | Retry một job |
| --- | --- | --- |
| Pipeline ID | Mới | Giữ nguyên |
| Job ID | Các job instance mới được tạo theo cấu hình | Job được retry có job ID mới |
| Ref và commit SHA | Theo ref được chọn và trạng thái commit lúc tạo | Giữ ref và SHA của pipeline ban đầu |
| Cấu hình YAML | Resolve lại tại thời điểm tạo pipeline | Dùng cấu hình đã resolve của pipeline ban đầu |
| Workflow và job rules | Đánh giá lại | Không tạo lại pipeline để đánh giá toàn bộ workflow/rules |
| Variables và inputs | Có thể nhập giá trị mới theo cách tạo pipeline | Dùng parameters và variables ban đầu của job |
| Job thành công trước đó | Có thể được tạo và chạy lại nếu rules cho phép | Không tự chạy lại khi chỉ retry một job khác |
| Phù hợp khi | Cần chạy lại toàn bộ quy trình với config hoặc đầu vào mới | Một job gặp lỗi tạm thời hoặc cần thực thi lại có chủ đích |

Cần lưu ý một ngoại lệ: retry **trigger job** có thể tạo một downstream pipeline mới. Trường hợp này được giải thích riêng ở phần 10.

~~~mermaid
flowchart TD
  A[Push, schedule, UI, API hoặc trigger] --> B[Tạo pipeline ID mới]
  B --> C[Resolve cấu hình và đánh giá rules]
  C --> D[Tạo các job theo pipeline graph]
  D --> E[Job hoàn tất]
  E --> F[Retry job trong pipeline hiện tại]
  F --> G[Tạo job ID mới]
  G --> H[Giữ pipeline ID, SHA và cấu hình cũ]
  E --> I[Chọn tạo pipeline mới]
  I --> J[Pipeline ID mới, resolve cấu hình và rules lại]
~~~

## 5. Nhận diện pipeline và job bằng CI/CD variables

Các biến sau hữu ích khi đọc log và truy vết:

| Biến | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `CI_PIPELINE_ID` | Pipeline | ID duy nhất của pipeline trong GitLab instance. |
| `CI_PIPELINE_IID` | Pipeline | Số thứ tự pipeline trong project. |
| `CI_PIPELINE_SOURCE` | Pipeline | Sự kiện tạo pipeline, ví dụ `push`, `web`, `schedule`, `api` hoặc `trigger`. |
| `CI_COMMIT_SHA` | Pipeline | Commit SHA mà pipeline đang kiểm thử. |
| `CI_COMMIT_REF_NAME` | Pipeline | Tên branch hoặc tag của pipeline. |
| `CI_JOB_ID` | Job | ID của job instance hiện tại. |
| `CI_JOB_NAME` | Job | Tên job hiện tại. |
| `CI_JOB_RETRY_COUNT` | Job | Số lần job đã được retry trong pipeline; có từ GitLab 19.3. |
| `CI_JOB_URL` | Job | URL của job instance hiện tại. |
| `CI_PIPELINE_URL` | Pipeline | URL của pipeline hiện tại. |

`CI_JOB_RETRY_COUNT` có giá trị `0` ở lần chạy đầu tiên và tăng sau mỗi lần retry. Biến này được giới thiệu trong GitLab 19.3; nếu project dùng phiên bản GitLab cũ hơn, không dựa vào biến này trong script.

Ví dụ ghi thông tin chạy vào log:

~~~yaml
show_execution_context:
  stage: validate
  script:
    - echo "Pipeline ID: $CI_PIPELINE_ID"
    - echo "Pipeline IID: $CI_PIPELINE_IID"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Commit: $CI_COMMIT_SHA"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Job ID: $CI_JOB_ID"
    - echo "Job name: $CI_JOB_NAME"
    - echo "Retry count: ${CI_JOB_RETRY_COUNT:-not-available}"
    - echo "Pipeline URL: $CI_PIPELINE_URL"
    - echo "Job URL: $CI_JOB_URL"
~~~

Khi so sánh hai lần chạy:

- Cùng `CI_PIPELINE_ID`, khác `CI_JOB_ID`: thường là job retry trong cùng pipeline.
- Khác `CI_PIPELINE_ID`: đó là hai pipeline riêng.
- Khác `CI_COMMIT_SHA`: pipeline mới đang kiểm thử một commit khác.
- Cùng SHA nhưng khác pipeline ID: pipeline mới được tạo lại cho cùng commit, có thể với cấu hình hoặc variables khác.

Khi retry một job thường, `CI_PIPELINE_SOURCE` cũng giữ giá trị của pipeline ban đầu. Ví dụ, retry một job trong pipeline schedule vẫn có source là `schedule`; retry job trong pipeline tạo từ UI vẫn có source là `web`.

Không in toàn bộ môi trường bằng `env` hoặc `printenv` trong log CI vì có thể làm lộ token và secrets.

## 6. Tạo pipeline mới từ giao diện GitLab

Để tạo pipeline mới thủ công:

1. Mở project.
2. Chọn **Build > Pipelines**.
3. Chọn **New pipeline**.
4. Chọn branch hoặc tag trong trường **Run for branch name or tag**.
5. Nếu pipeline có inputs, nhập các giá trị cần thiết.
6. Nếu project cho phép pipeline variables, nhập giá trị cần dùng.
7. Chọn **New pipeline** để tạo pipeline.

Pipeline được tạo từ thao tác này có `CI_PIPELINE_SOURCE=web`.

Từ GitLab 17.7, tên giao diện được đổi từ **Run pipeline** thành **New pipeline**. Pipeline inputs được hỗ trợ rộng rãi từ GitLab 18.1. Inputs có kiểu dữ liệu và có thể khai báo default, options hoặc validation phù hợp; chúng thường là lựa chọn tốt hơn khi muốn cung cấp tham số có cấu trúc cho pipeline.

Ví dụ khai báo inputs:

~~~yaml
spec:
  inputs:
    deploy_environment:
      description: "Môi trường triển khai"
      options:
        - staging
        - production
      default: staging
---
deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$[[ inputs.deploy_environment ]]"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
      when: manual
~~~

Ví dụ minh họa cách nhận input; chính sách production thực tế cần bổ sung protected environment, approval và quyền triển khai phù hợp. Không đưa token hoặc password vào inputs hay variables có thể xuất hiện trong log.

Khi tạo pipeline mới, GitLab resolve cấu hình hiện có ở commit được chọn. Nếu branch đã có commit mới, pipeline có thể chạy trên SHA mới. Nếu branch chưa thay đổi, pipeline mới có thể dùng cùng SHA với pipeline trước nhưng vẫn có pipeline ID mới.

## 7. Tạo pipeline mới bằng schedule, trigger hoặc API

Các cách kích hoạt này đều tạo pipeline mới, không retry một job đã có.

| Cách tạo | `CI_PIPELINE_SOURCE` | Đặc điểm |
| --- | --- | --- |
| Push branch/tag | `push` | Tạo pipeline theo sự kiện Git push. |
| New pipeline trên UI | `web` | Người dùng chọn branch/tag và inputs hoặc variables. |
| Pipeline schedule | `schedule` | Mỗi lần schedule chạy tạo một pipeline mới theo ref đã cấu hình. |
| Pipelines API | `api` | Tạo pipeline mới qua endpoint tạo pipeline. |
| Trigger token | `trigger` | Tạo pipeline mới bằng trigger token. |
| Child pipeline | `parent_pipeline` | Pipeline con được tạo bởi trigger job của parent. |

### Tạo pipeline mới bằng Pipelines API

Endpoint tạo pipeline:

~~~text
POST /projects/:id/pipeline
~~~

Ví dụ dùng access token được lưu trong biến môi trường:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipeline"
~~~

Lệnh tạo pipeline mới trên ref `main`. GitLab trả về một pipeline record mới. `CI_PIPELINE_SOURCE` trong pipeline mới là `api`.

Trong hệ thống tự động, token cần được lưu trong CI/CD variables được bảo vệ hoặc secret manager. Không ghi token trực tiếp trong repository hoặc command log.

### Tạo pipeline bằng trigger token

~~~bash
curl --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/trigger/pipeline"
~~~

Pipeline được tạo bằng trigger token có `CI_PIPELINE_SOURCE=trigger`. Đây là pipeline mới với ID mới, không phải retry job trong pipeline trước.

### Pipeline schedule

Một schedule tạo pipeline mới ở mỗi lần chạy theo lịch. Nếu người vận hành chọn chạy schedule ngay, GitLab cũng tạo một pipeline mới với source `schedule`. Schedule có thể truyền variables riêng, nên pipeline có thể nhận giá trị khác với một pipeline push hoặc pipeline được tạo thủ công.

Nếu muốn chạy lại đúng một job trong pipeline do schedule tạo, mở pipeline đó và retry job tương ứng. Không cần chạy schedule lần nữa nếu mục tiêu chỉ là thực thi lại job.

## 8. Retry một job từ giao diện GitLab

Có thể retry một job đã hoàn tất từ nhiều nơi:

- Pipeline graph trong trang pipeline.
- Trang chi tiết của job.
- Pipeline tab của merge request.

Trên job, chọn **Run again** hoặc biểu tượng retry. GitLab tạo job instance mới với cùng parameters và variables như lần chạy trước.

Điều kiện thông thường:

- Người thực hiện có quyền Developer, Maintainer hoặc Owner trong project.
- Job chưa bị archive.
- Job đã hoàn tất và có thể retry.

Một job đã thành công cũng có thể được chạy lại riêng lẻ. Điều này hữu ích khi cần thực hiện lại một thao tác có chủ đích, ví dụ tạo lại báo cáo hoặc triển khai lại staging. Tuy nhiên, cần kiểm tra side effect trước khi retry job deploy hoặc publish.

Nếu một pipeline có nhiều job failed hoặc canceled, GitLab cung cấp thao tác **Retry all failed or canceled jobs**. Thao tác này chỉ retry các job failed/canceled; không tự chạy lại những job đã success.

### Phân biệt Play một manual job với retry job

Job khai báo `when: manual` đã được thêm vào pipeline graph nhưng chờ người dùng bắt đầu. Chọn **Play** hoặc **Run** để thực hiện manual job đó. Thao tác này không tạo pipeline mới; job vẫn thuộc pipeline đã có.

Sau khi manual job hoàn tất, chọn **Run again** là retry: GitLab tạo job instance mới trong cùng pipeline. Biến `CI_JOB_MANUAL` cho biết job hiện tại được bắt đầu bằng thao tác thủ công. Nếu job có inputs và phiên bản GitLab hỗ trợ, có thể dùng **Retry job with modified values** để thay đổi input của lần chạy lại; retry thông thường giữ input cũ.

## 9. Retry tự động bằng keyword retry

Keyword `retry` trong `.gitlab-ci.yml` cấu hình số lần GitLab tự động thử lại job khi job thất bại. Đây là cơ chế khác với người dùng chọn Run again trong UI.

Ví dụ đơn giản:

~~~yaml
download_dependencies:
  stage: prepare
  script:
    - ./scripts/download-dependencies.sh
  retry: 2
~~~

Job có thể được thử lại tối đa hai lần sau lần chạy đầu, cho đến khi thành công hoặc hết số lần retry. Nếu không khai báo, mặc định `retry: 0`.

Khi đã bật retry mà không giới hạn `when`, GitLab mặc định retry mọi loại lỗi. Với job kiểm thử hoặc triển khai, nên giới hạn failure type để tránh lặp lại lỗi logic hoặc side effect.

Có thể giới hạn retry vào lỗi Runner:

~~~yaml
integration_tests:
  stage: test
  script:
    - ./scripts/run-integration-tests.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - runner_external_dependency_failure
      - runner_interrupted
~~~

Chỉ tự động retry các lỗi có khả năng tạm thời như Runner bị gián đoạn hoặc không kết nối được dependency bên ngoài. Lỗi assertion, lỗi biên dịch hoặc lỗi cấu hình thường cần sửa nguyên nhân thay vì chạy lại liên tục.

Nếu cấu hình `retry: 2`, tối đa có ba lần thực thi tính cả lần đầu. `max` có thể là `0`, `1` hoặc `2`. Kiểm tra phiên bản GitLab khi dùng các failure type mới được bổ sung trong những bản gần đây.

### Khi nào không nên tự động retry?

Không tự động retry mọi job nếu script có side effect không idempotent, ví dụ:

- Tạo release hoặc publish package theo tên version cố định.
- Tạo database migration hoặc dữ liệu thử nghiệm không được dọn.
- Triển khai production.
- Gửi email, webhook hoặc thông báo có thể tạo hành động lặp.
- Tạo resource tính phí trên cloud.

Nếu thao tác có thể được lặp, hãy thiết kế script idempotent, dùng version bất biến, kiểm tra trạng thái trước khi tạo resource hoặc kiểm soát concurrency bằng `resource_group`.

## 10. Trường hợp đặc biệt: retry trigger job

Một trigger job dùng keyword `trigger` để tạo downstream pipeline. Khi retry trigger job, GitLab **tạo downstream pipeline mới**. Downstream pipeline mới được resolve cấu hình tại thời điểm retry trigger job; cấu hình này có thể khác với cấu hình của downstream pipeline trước đó nếu file YAML hoặc include đã thay đổi.

Ví dụ:

~~~yaml
run_service_pipeline:
  stage: test
  trigger:
    include:
      - local: '/services/api/.gitlab-ci.yml'
    strategy: mirror
~~~

Giả sử trigger job ban đầu tạo child pipeline #920. Sau đó file `services/api/.gitlab-ci.yml` được cập nhật. Khi chọn Run again trên trigger job, GitLab tạo một child pipeline mới và có thể dùng cấu hình mới nhất tại thời điểm retry.

Phân biệt ba thao tác:

| Thao tác | Kết quả |
| --- | --- |
| Retry job thường trong child pipeline | Tạo job instance mới trong child pipeline hiện có. |
| Retry trigger job ở parent | Tạo downstream pipeline mới. |
| Tạo parent pipeline mới | Tạo một parent pipeline mới, rồi trigger các downstream pipeline theo cấu hình mới. |

Nếu chỉ một job trong child pipeline lỗi, hãy retry job đó trong child pipeline. Nếu muốn tạo lại toàn bộ child pipeline, retry trigger job tương ứng. Nếu muốn đánh giá lại toàn bộ workflow của parent, tạo parent pipeline mới.

## 11. Cấu hình pipeline được giữ như thế nào khi retry?

GitLab chỉ fetch và resolve cấu hình pipeline khi pipeline được tạo. Các file include và cấu hình đã merge trở thành cấu hình của pipeline đó.

Do vậy:

- Retry job thường dùng cùng cấu hình đã resolve.
- Retry job thường không áp dụng thay đổi mới trong `.gitlab-ci.yml`.
- Thay đổi file include không tự làm pipeline hiện tại nhận cấu hình mới.
- Muốn dùng cấu hình mới, tạo pipeline mới trên ref chứa thay đổi.
- Retry trigger job là ngoại lệ vì downstream pipeline mới được tạo và resolve cấu hình tại thời điểm trigger được retry.

Ví dụ:

1. Commit A tạo pipeline #8124 với job `unit_tests`.
2. Nhóm sửa `.gitlab-ci.yml` ở commit B, thêm job `security_scan`.
3. Retry `unit_tests` trong pipeline #8124.
4. Job retry vẫn dùng cấu hình pipeline #8124; job `security_scan` không tự xuất hiện trong pipeline cũ.
5. Tạo pipeline mới trên commit B.
6. Pipeline mới resolve cấu hình có `security_scan` và tạo các job theo rules.

Đây là một trong những lý do quan trọng nhất để phân biệt retry job với tạo pipeline mới.

## 12. Tác động đến artifacts và các job phụ thuộc

Khi retry một job tạo artifact, GitLab tạo và lưu artifact mới cho job instance retry. Job retry có job ID khác, vì vậy hãy kiểm tra trang job mới và artifact được đính kèm với lần chạy đó.

Một số tình huống cần chú ý:

- Nếu build job được retry, binary mới có thể khác binary lần đầu nếu dependency bên ngoài hoặc môi trường build không cố định.
- Job downstream có thể đã chạy hoặc đã bị skip; retry một job upstream không đồng nghĩa tự chạy lại toàn bộ pipeline.
- Nếu downstream cần dùng artifact vừa được tạo, kiểm tra dependency và tải artifact từ đúng job instance.
- Nếu muốn build và test lại toàn bộ theo cùng một commit nhưng cần thực hiện lại cả chuỗi, tạo pipeline mới thường dễ truy vết hơn.
- Nếu job retry ghi ra external storage bằng cùng một tên, kết quả mới có thể ghi đè dữ liệu cũ ở hệ thống đích; hãy dùng version hoặc commit SHA để phân biệt.

Với artifact quan trọng, lưu metadata như commit SHA, pipeline ID, job ID và version. Không giả định hai lần build của cùng một commit luôn tạo binary giống hệt nhau nếu dependency, timestamp hoặc toolchain chưa được cố định.

## 13. Tác động đến variables, quyền thực hiện và lịch sử

Retry job dùng cùng parameters và variables của job ban đầu. Vì vậy, nếu lần đầu chạy với `DEPLOY_ENV=staging`, retry job sẽ tiếp tục dùng giá trị đó; không thể thay đổi biến pipeline ban đầu chỉ bằng thao tác retry thông thường.

Nếu cần giá trị input mới:

- Tạo pipeline mới và cung cấp input mới ở trang New pipeline.
- Với job có job inputs và GitLab phiên bản hỗ trợ, dùng thao tác **Retry job with modified values** nếu muốn retry job với input được sửa.
- Nếu dùng variables, cần hiểu precedence và quyền nhập pipeline variables của project.

Người retry job trở thành người khởi tạo của job instance mới. Điều này quan trọng với audit log và các job downstream có kiểm soát quyền.

Với thao tác retry hàng loạt qua Pipelines API, endpoint retry pipeline chỉ retry các job failed hoặc canceled. Nếu không có job nào ở hai trạng thái này, endpoint không có tác dụng. Nó không tạo pipeline ID mới.

## 14. API: retry job và retry các job lỗi trong pipeline

GitLab cung cấp API để tự động hóa retry.

### Retry các job failed hoặc canceled trong một pipeline

Endpoint:

~~~text
POST /projects/:id/pipelines/:pipeline_id/retry
~~~

Lệnh này yêu cầu GitLab retry các job failed hoặc canceled trong pipeline đã chỉ định. Nó không tạo một pipeline mới. Nếu pipeline không có job failed hoặc canceled, request không làm gì.

Ví dụ:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipelines/$PIPELINE_ID/retry"
~~~

### Tạo pipeline mới qua API

Endpoint:

~~~text
POST /projects/:id/pipeline
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --form "ref=main" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipeline"
~~~

Request này tạo pipeline mới cho ref `main`, có pipeline ID mới và source `api`.

Không nhầm endpoint retry pipeline với endpoint create pipeline. Một endpoint retry lại job failed/canceled trong pipeline có sẵn; endpoint còn lại tạo một pipeline record mới.

Đối với một job cụ thể, GitLab Jobs API có endpoint retry job theo job ID. Dùng endpoint đó khi chỉ muốn retry đúng một job; dùng endpoint pipeline retry khi muốn retry tất cả job failed/canceled trong pipeline.

Endpoint retry một job cụ thể:

~~~text
POST /projects/:id/jobs/:job_id/retry
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/jobs/$JOB_ID/retry"
~~~

## 15. Chọn thao tác theo tình huống

| Tình huống | Thao tác nên chọn | Lý do |
| --- | --- | --- |
| Job test lỗi do dịch vụ phụ thuộc tạm thời không truy cập được | Retry job | Giữ nguyên pipeline và commit, chỉ chạy lại job bị ảnh hưởng. |
| Job build lỗi do Runner bị gián đoạn | Retry job hoặc cấu hình `retry:when` phù hợp | Lỗi hạ tầng có thể hết khi chạy lại. |
| `.gitlab-ci.yml` đã thay đổi | Tạo pipeline mới | Retry job không nạp cấu hình mới. |
| Muốn chạy branch mới nhất | Tạo pipeline mới trên branch | Retry giữ SHA của pipeline cũ. |
| Cần chạy với variables hoặc inputs khác | Tạo pipeline mới | Retry job dùng parameters và variables ban đầu. |
| Nhiều job failed/canceled do sự cố hạ tầng chung | Retry all failed or canceled jobs | Thực hiện lại các job lỗi trong cùng pipeline. |
| Chỉ một job trong child pipeline thất bại | Retry job trong child pipeline | Không cần tạo lại toàn bộ child. |
| Cần tạo lại child pipeline từ cấu hình hiện tại | Retry trigger job | Trigger job retry tạo downstream pipeline mới. |
| Cần chạy lại toàn bộ workflow từ đầu | Tạo pipeline mới | Tạo pipeline graph mới và đánh giá lại rules. |
| Job deploy đã thành công nhưng cần deploy lại có chủ đích | Retry job hoặc manual job theo quy trình | Kiểm tra idempotency và audit trước khi thực hiện. |

## 16. Ví dụ thực hành: xử lý lỗi test và thay đổi cấu hình

Giả sử pipeline ban đầu có các job:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./gradlew assemble
  artifacts:
    paths:
      - build/libs/

unit_tests:
  stage: test
  script:
    - ./gradlew test

deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
  script:
    - ./scripts/deploy-staging.sh
~~~

### Trường hợp A: unit_tests lỗi do dịch vụ test tạm thời

- Mở pipeline đang có.
- Mở job `unit_tests`.
- Kiểm tra log cho thấy lỗi kết nối dịch vụ test, không phải lỗi code.
- Chọn Run again.
- Job mới có job ID mới nhưng vẫn ở pipeline cũ và cùng commit SHA.

Nếu lỗi lặp lại, sửa nguyên nhân dịch vụ test hoặc cấu hình retry có điều kiện cho loại lỗi tạm thời. Không retry liên tục khi test báo assertion fail.

### Trường hợp B: nhóm thêm job security scan vào YAML

- Commit thay đổi `.gitlab-ci.yml`.
- Tạo pipeline mới trên branch chứa commit.
- GitLab resolve cấu hình mới và đánh giá rules.
- Pipeline mới có pipeline ID mới và có thể tạo job `security_scan`.

Retry `unit_tests` trong pipeline cũ không thể làm job `security_scan` xuất hiện.

### Trường hợp C: muốn đổi môi trường deploy từ staging sang production

Nếu job lấy môi trường từ input hoặc pipeline variable, retry job thông thường giữ nguyên giá trị ban đầu. Hãy dùng quy trình tạo pipeline mới với input phù hợp hoặc manual job có inputs được hỗ trợ. Production cần protected environment và approval; không đổi giá trị bằng cách sửa script tạm thời trong lần retry.

## 17. Rủi ro khi retry job có side effect

Retry job không phải lúc nào cũng vô hại. Một số lệnh có thể đã thực hiện một phần công việc trước khi job báo lỗi. Khi retry, lệnh có thể chạy lại và tạo tác động trùng.

Ví dụ:

- Job upload package đã tải file lên registry nhưng lỗi khi gửi thông báo cuối cùng.
- Job deploy đã cập nhật một phần tài nguyên trước khi mất kết nối.
- Job migration đã áp dụng một số thay đổi database rồi timeout.
- Job gửi webhook đã gửi thành công nhưng không nhận được phản hồi.

Trước khi retry:

1. Xem log đến dòng cuối để xác định tác động đã xảy ra.
2. Kiểm tra trạng thái hệ thống đích.
3. Xác nhận script có thể chạy lại an toàn.
4. Dùng idempotency key, version bất biến hoặc trạng thái kiểm tra trước khi tạo resource nếu cần.
5. Với deploy, cân nhắc `resource_group` để tránh hai lần deploy cùng môi trường chạy đồng thời.
6. Ghi lại người retry, pipeline ID, job ID và lý do.

Không retry một job production chỉ vì nút Run again còn hiển thị. Hãy xác nhận thao tác phù hợp với trạng thái hệ thống đích và quy trình release.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Retry job nhưng job mới vẫn dùng script cũ | Pipeline giữ cấu hình đã resolve khi tạo | Tạo pipeline mới trên ref chứa cấu hình mới. |
| Retry job không thấy variables mới | Retry giữ variables và parameters ban đầu | Tạo pipeline mới hoặc dùng job inputs được sửa nếu tính năng hỗ trợ. |
| Pipeline ID không đổi sau retry | Đây là retry job trong pipeline cũ | Kiểm tra job ID mới và retry count. |
| Job ID thay đổi nhưng SHA giữ nguyên | Job retry tạo instance mới trong cùng pipeline | Đây là hành vi bình thường. |
| Retry all failed/canceled không làm gì | Không có job failed hoặc canceled | Mở pipeline graph và kiểm tra trạng thái job. |
| Job retry chạy nhưng downstream vẫn không chạy | Retry job không tự khởi tạo lại toàn bộ pipeline graph | Retry downstream cần thiết hoặc tạo pipeline mới nếu muốn chạy lại toàn chuỗi. |
| Artifact khác với lần chạy trước | Retry tạo artifact mới; môi trường hoặc dependency có thể thay đổi | Kiểm tra artifact của job instance mới, metadata và checksum. |
| Retry trigger job tạo thêm child pipeline | Đây là hành vi đặc biệt của trigger job | Kiểm tra downstream pipeline mới và cấu hình được resolve tại thời điểm retry. |
| Không thể retry job | Thiếu quyền hoặc job đã archive | Kiểm tra vai trò project và trạng thái archive. |
| Job tự động retry quá nhiều | `retry` không giới hạn failure type phù hợp | Giới hạn `retry:max` và `retry:when` vào lỗi tạm thời. |
| Retry deploy tạo tác động trùng | Script không idempotent hoặc hệ thống đích đã nhận lệnh lần trước | Kiểm tra trạng thái, dùng idempotency và resource_group. |

## 19. Checklist trước khi tạo pipeline mới hoặc retry job

- [ ] Xác định mục tiêu là chạy lại một job hay chạy lại toàn bộ workflow.
- [ ] Kiểm tra pipeline ID, ref, commit SHA và pipeline source.
- [ ] Kiểm tra job ID, trạng thái cuối cùng và log lỗi.
- [ ] Xác nhận retry job sẽ dùng variables và parameters ban đầu.
- [ ] Xác nhận retry job sẽ dùng cấu hình pipeline đã resolve trước đó.
- [ ] Tạo pipeline mới nếu cần áp dụng YAML, include, rules hoặc inputs mới.
- [ ] Dùng Retry all failed or canceled jobs chỉ khi muốn chạy lại các job ở hai trạng thái đó.
- [ ] Kiểm tra trường hợp trigger job vì retry trigger job tạo downstream pipeline mới.
- [ ] Kiểm tra artifact của job retry và xác minh metadata/checksum nếu artifact quan trọng.
- [ ] Xác nhận script an toàn khi chạy lặp và không tạo side effect trùng.
- [ ] Dùng retry tự động có giới hạn cho lỗi hạ tầng tạm thời.
- [ ] Không in secrets hoặc toàn bộ môi trường CI vào log.
- [ ] Ghi nhận người thực hiện retry và lý do trong quy trình vận hành.

## 20. Tài liệu tham khảo

- [CI/CD Jobs](https://docs.gitlab.com/ci/jobs/) — retry job, quyền cần thiết, job ID mới, variables và artifacts.
- [CI/CD Pipelines](https://docs.gitlab.com/ci/pipelines/) — tạo pipeline mới từ giao diện GitLab.
- [Pipelines API](https://docs.gitlab.com/api/pipelines/) — endpoint tạo pipeline mới và retry các job failed/canceled trong pipeline.
- [Jobs API](https://docs.gitlab.com/api/jobs/) — thao tác với job và retry theo job ID.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — pipeline ID, job ID, pipeline source và retry count.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — keyword `retry` và các failure type.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — variables khi tạo pipeline và precedence.
- [Troubleshooting jobs](https://docs.gitlab.com/ci/jobs/job_troubleshooting/) — cấu hình pipeline đã resolve và lý do retry không nhận YAML mới.
- [Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — retry trigger job và tạo lại downstream pipeline.

