# Thiết lập rules cho push, merge request và tag mà không chạy trùng

Một lần push commit lên branch đang có merge request có thể làm GitLab tạo hai pipeline: branch pipeline và merge request pipeline. Nếu cả hai đều chạy build, test, scan và deploy, nhóm sẽ tốn Runner, tạo báo cáo trùng và có thể thực hiện một số thao tác hai lần. Ngược lại, nếu rule loại nhầm pipeline, thay đổi có thể không được kiểm thử hoặc release.

Cách kiểm soát nằm ở hai cấp:

- `workflow: rules` quyết định **pipeline có được tạo hay không**.
- `rules` trong từng job quyết định **job có được đưa vào pipeline đã tạo hay không**.

Để không chạy trùng, cần thiết kế workflow cho các nguồn push, merge request và tag trước, sau đó mới thiết kế rules riêng cho build, test, package và release.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài này thuộc chương **Thực hành tổng hợp**, sử dụng một cấu hình thống nhất để branch pipeline, merge request pipeline và tag pipeline chạy đúng mục đích mà không tạo hai pipeline cho cùng một lần push.

## 1. Vì sao một lần push có thể tạo hai pipeline?

Giả sử branch `feature/payment` đã mở merge request tới `main`. Khi developer push commit mới lên branch này, GitLab có thể tạo:

1. **Branch pipeline:** được kích hoạt bởi sự kiện push.
2. **Merge request pipeline:** được kích hoạt vì source branch của merge request vừa thay đổi.

Nếu cấu hình job có rules cho cả hai loại pipeline mà không giới hạn việc tạo pipeline, cả hai pipeline có thể cùng chạy.

~~~text
Push commit lên feature/payment
              |
              +------------------------------+
              |                              |
              v                              v
     Branch pipeline                Merge request pipeline
     CI_PIPELINE_SOURCE=push        CI_PIPELINE_SOURCE=merge_request_event
              |                              |
              v                              v
         build/test                       build/test
              |                              |
              +---------------+--------------+
                              |
                       Tài nguyên bị dùng
                       hai lần cho một push
~~~

Hậu quả có thể gồm:

- Runner thực thi cùng bộ test hai lần.
- Hai lần build image hoặc upload artifact.
- Dashboard đếm pipeline trùng và sai tỷ lệ thành công.
- Hai job deploy preview cùng cập nhật một môi trường.
- Thời gian chờ Runner tăng khi nhiều branch có merge request.
- Chi phí CI/CD tăng mà không tạo thêm giá trị kiểm thử.

Mục tiêu không phải loại bỏ branch pipeline hoặc merge request pipeline hoàn toàn. Cần chọn một loại pipeline phù hợp trong từng trạng thái của branch.

## 2. Phân biệt các loại pipeline bằng CI_PIPELINE_SOURCE

Biến `CI_PIPELINE_SOURCE` cho biết pipeline được tạo bởi sự kiện nào. Đây là biến quan trọng nhất khi viết rules cho nhiều nguồn pipeline.

| Giá trị | Ý nghĩa |
| --- | --- |
| `push` | Pipeline được tạo bởi Git push, bao gồm push branch và push tag |
| `merge_request_event` | Pipeline được tạo hoặc cập nhật bởi sự kiện merge request |
| `schedule` | Pipeline được tạo bởi schedule |
| `web` | Người dùng chọn New pipeline trong giao diện GitLab |
| `api` | Pipeline được tạo bằng Pipelines API |
| `trigger` | Pipeline được tạo bằng trigger token |
| `pipeline` | Multi-project downstream pipeline |
| `parent_pipeline` | Child pipeline được tạo từ parent pipeline |
| `chat` | Pipeline được tạo bằng GitLab ChatOps |
| `external` | Pipeline được kích hoạt bởi dịch vụ CI bên ngoài |
| `webide` | Pipeline được tạo từ Web IDE |
| `external_pull_request_event` | Pipeline cho external pull request từ GitHub |
| `security_orchestration_policy` | Pipeline do security orchestration policy tạo |
| `ondemand_dast_scan` | Pipeline quét DAST theo yêu cầu |
| `ondemand_dast_validation` | Pipeline xác thực DAST theo yêu cầu |

Một điểm dễ nhầm: `push` không chỉ đại diện cho branch. Pipeline chạy khi push tag cũng có `CI_PIPELINE_SOURCE=push`. Muốn phân biệt hai trường hợp, cần kiểm tra thêm `CI_COMMIT_BRANCH` hoặc `CI_COMMIT_TAG`.

Các biến ref quan trọng:

| Biến | Khi có giá trị | Dùng để |
| --- | --- | --- |
| `CI_COMMIT_BRANCH` | Pipeline của branch; không có trong tag pipeline | Nhận diện branch |
| `CI_COMMIT_TAG` | Pipeline của tag | Nhận diện tag phát hành |
| `CI_COMMIT_REF_NAME` | Branch hoặc tag | Hiển thị tên ref |
| `CI_COMMIT_REF_PROTECTED` | Ref hiện tại có được bảo vệ hay không | Điều kiện phát hành |
| `CI_OPEN_MERGE_REQUESTS` | Branch/MR pipeline khi branch có MR liên quan | Nhận biết branch có merge request đang mở |
| `CI_DEFAULT_BRANCH` | Project có default branch | Phân biệt branch mặc định |
| `CI_PIPELINE_SOURCE` | Tất cả pipeline | Phân biệt nguồn tạo pipeline |

`CI_OPEN_MERGE_REQUESTS` là danh sách tối đa bốn merge request đang sử dụng branch hiện tại làm source. Khi biến có giá trị, branch đang liên kết với ít nhất một merge request.

## 3. Phân biệt workflow:rules và job rules

Hai loại rules có nhiệm vụ khác nhau và được đánh giá ở hai thời điểm khác nhau.

| Cấu hình | Phạm vi | Câu hỏi được trả lời |
| --- | --- | --- |
| `workflow: rules` | Toàn pipeline | GitLab có tạo pipeline này không? |
| `job.rules` | Một job | Job này có được đưa vào pipeline không? |

`workflow: rules` được đánh giá trước khi GitLab tạo các job. Nếu workflow loại pipeline, không job nào trong file được đưa vào pipeline đó, dù job có rule cho phép chạy.

`rules` của job được đánh giá sau khi pipeline được chấp nhận. Job chỉ xuất hiện khi có một rule phù hợp.

Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

unit_tests:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Cấu hình trên chỉ tạo merge request pipeline và thêm job `unit_tests` vào pipeline đó. Branch push, tag push, schedule và API pipeline đều không được tạo vì không có workflow rule phù hợp.

Khi cần nhiều loại pipeline, hãy mở rộng workflow thay vì thêm một rule chung `when: always` vào từng job.

## 4. Quy tắc tránh branch pipeline trùng với merge request pipeline

Mẫu cốt lõi để tránh pipeline trùng:

~~~yaml
workflow:
  rules:
    # Cho phép merge request pipeline.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Nếu branch có MR, bỏ branch pipeline do push tạo ra.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Cho phép push branch chưa có MR.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Cho phép push tag.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Các nguồn chạy độc lập với push branch.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'

    # Mọi nguồn khác không tạo pipeline.
    - when: never
~~~

Thứ tự của các rule là quan trọng:

1. Cho phép merge request pipeline trước.
2. Loại branch pipeline do push nếu branch có merge request đang mở.
3. Cho phép branch push bình thường khi chưa có merge request.
4. Cho phép tag push.
5. Cho phép các nguồn độc lập mà project thực sự sử dụng.
6. Loại các nguồn còn lại.

Điều kiện loại trùng được giới hạn vào `CI_PIPELINE_SOURCE == "push"`. Nhờ đó, schedule, API, trigger hoặc pipeline downstream vẫn có thể chạy trên branch đang có merge request nếu workflow đã cho phép chúng.

Không bỏ điều kiện nguồn nếu project cần schedule trên branch có merge request. Một rule chỉ kiểm tra `CI_COMMIT_BRANCH && CI_OPEN_MERGE_REQUESTS` có thể chặn cả pipeline không phải push trên branch đó.

Workflow ở ví dụ này hoạt động như allowlist: nguồn không được liệt kê sẽ bị rule cuối `when: never` loại bỏ. Nếu project dùng ChatOps, external pull request, Web IDE, security orchestration hoặc DAST scan theo yêu cầu, hãy thêm rule tương ứng trước rule cuối. Chỉ giữ những nguồn mà project thực sự cần.

## 5. Bảng kết quả sau khi áp dụng workflow

Với cấu hình ở phần trước, kết quả mong đợi:

| Hành động | Pipeline source | Ref variables | Kết quả |
| --- | --- | --- | --- |
| Push branch chưa có MR | `push` | `CI_COMMIT_BRANCH` có giá trị, `CI_OPEN_MERGE_REQUESTS` rỗng | Tạo branch pipeline |
| Push branch đã có MR | `push` | Branch và `CI_OPEN_MERGE_REQUESTS` có giá trị | Không tạo branch pipeline |
| Tạo hoặc cập nhật MR | `merge_request_event` | Có thông tin MR | Tạo MR pipeline |
| Push tag | `push` | `CI_COMMIT_TAG` có giá trị, `CI_COMMIT_BRANCH` rỗng | Tạo tag pipeline |
| Schedule trên branch | `schedule` | Có thể có `CI_COMMIT_BRANCH` | Tạo scheduled pipeline |
| New pipeline từ UI | `web` | Có thể là branch hoặc tag | Tạo pipeline |
| Tạo pipeline qua API | `api` | Tùy ref được chọn | Tạo pipeline |
| Trigger bằng token | `trigger` | Tùy ref được chọn | Tạo pipeline |
| Child pipeline | `parent_pipeline` | Theo cấu hình child pipeline | Tạo child pipeline |

Sơ đồ quyết định:

~~~mermaid
flowchart TD
  A["Sự kiện tạo pipeline"] --> B{"CI_PIPELINE_SOURCE"}
  B -->|"merge_request_event"| M["Cho phép MR pipeline"]
  B -->|"push + branch"| C{"CI_OPEN_MERGE_REQUESTS có giá trị?"}
  C -->|"Có"| X["Bỏ branch pipeline"]
  C -->|"Không"| P["Cho phép branch pipeline"]
  B -->|"push + tag"| T["Cho phép tag pipeline"]
  B -->|"schedule / web / api / trigger / downstream"| O["Cho phép theo policy"]
  B -->|"Nguồn khác"| N["Không tạo pipeline"]
~~~

Nếu muốn giữ branch pipeline ngay cả khi có MR, hãy bỏ rule chặn branch push và chấp nhận hai pipeline cho một lần push. Cần có lý do rõ ràng, ví dụ branch pipeline chạy integration đặc biệt mà MR pipeline không chạy.

## 6. Tại sao không nên dùng when: always làm rule cuối?

Cấu hình sau dễ tạo pipeline trùng:

~~~yaml
test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
    - when: always
~~~

Rule cuối thêm job vào mọi pipeline còn lại. Khi một push xảy ra trên branch đang có MR, cả branch pipeline và MR pipeline đều có thể nhận job này.

Cấu hình tương tự ở nhiều job khiến hai pipeline gần như giống nhau.

Cách tốt hơn là nêu rõ các loại pipeline được phép:

~~~yaml
test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && !$CI_OPEN_MERGE_REQUESTS'
~~~

Ở ví dụ này, job chạy trong MR pipeline hoặc branch push không có MR. Không có rule bắt tất cả các nguồn khác.

Nếu cần một job chạy trong mọi pipeline được workflow chấp nhận, có thể dùng rule chung, nhưng phải hiểu rằng job sẽ chạy trong từng pipeline được tạo. Rule đó không tự ngăn pipeline trùng.

## 7. Hiểu thứ tự và điều kiện của rules

GitLab đánh giá danh sách rules từ trên xuống. Rule đầu tiên khớp sẽ quyết định job được thêm hay bị loại và các thuộc tính như `when`, `allow_failure`, `variables` được áp dụng.

Ví dụ:

~~~yaml
security_scan:
  script:
    - ./scripts/security-scan.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: on_success
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
    - when: never
~~~

Ý nghĩa:

- Tag pipeline không chạy security scan.
- MR pipeline chạy security scan.
- Pipeline trên default branch chạy security scan.
- Các trường hợp còn lại không có job.

Trong cùng một rule, nhiều điều kiện được kết hợp theo logic AND. Các rule trong danh sách là những lựa chọn thay thế cho nhau; GitLab dừng tại rule đầu tiên khớp và dùng các thuộc tính của rule đó. Ví dụ:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    changes:
      - "src/**/*.java"
      - "build.gradle"
~~~

Rule chỉ khớp nếu pipeline là MR **và** có file thuộc các pattern thay đổi. Nhiều rule trong cùng danh sách hoạt động như các lựa chọn OR: chỉ cần một rule khớp là job được quyết định tại rule đó.

Không thể dùng dotenv variable được tạo trong script để điều khiển rules vì rules được đánh giá trước khi job chạy.

## 8. Tách job dùng chung và job chỉ dành cho merge request

Sau khi workflow quyết định loại pipeline, job rules nên phản ánh vai trò của từng job.

Ví dụ:

~~~yaml
lint:
  stage: validate
  script:
    - ./gradlew spotlessCheck
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

integration_tests:
  stage: test
  script:
    - ./gradlew integrationTest
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "src/**"
          - "integration-test/**"
          - "build.gradle"
          - "settings.gradle"
~~~

Job lint và unit test có mặt trong MR pipeline và branch pipeline được workflow cho phép. Integration test chỉ được thêm khi MR thay đổi khu vực liên quan.

Nếu project chỉ muốn chạy kiểm thử trên MR và default branch, có thể thu hẹp rules:

~~~yaml
unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Không cần lặp lại mọi rule workflow trong từng job. Workflow quyết định loại pipeline; job rules quyết định công việc cần chạy trong loại pipeline đó.

## 9. Thiết lập tag pipeline cho release

Tag thường đại diện cho phiên bản phát hành. Pipeline tag nên chạy các công việc package, ký artifact, tạo release hoặc deploy production theo policy.

Ví dụ:

~~~yaml
package_release:
  stage: package
  script:
    - ./gradlew clean build
    - ./scripts/package-release.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

Tag pipeline có `CI_COMMIT_TAG`; không dùng `CI_COMMIT_BRANCH` để nhận diện tag. Nếu tag phải theo mẫu phiên bản:

~~~yaml
release:
  script:
    - ./scripts/release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
~~~

Regex chỉ kiểm tra định dạng tên tag. Nó không bảo đảm tag được bảo vệ hoặc người tạo tag có quyền release. Hãy kết hợp protected tags, protected environments và quyền deploy.

## 10. Kết hợp branch, MR và tag trong một cấu hình hoàn chỉnh

Ví dụ sau minh họa một chính sách phổ biến:

- MR pipeline: lint, unit test, security scan.
- Branch pipeline: lint và unit test trên branch chưa có MR; default branch có thêm package.
- Tag pipeline: package release và chờ thao tác deploy production.
- Schedule: chạy kiểm thử định kỳ.
- Pipeline khác: chỉ tạo khi được workflow cho phép.

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - ./gradlew spotlessCheck
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

unit_tests:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

security_scan:
  stage: test
  script:
    - ./scripts/security-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

package_default_branch:
  stage: package
  script:
    - ./gradlew clean assemble
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

package_release:
  stage: package
  script:
    - ./gradlew clean build
    - ./scripts/package-release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

nightly_integration:
  stage: test
  script:
    - ./gradlew integrationTest
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production "$CI_COMMIT_TAG"
  environment:
    name: production
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  allow_failure: false
~~~

Trong cấu hình này, schedule không bị rule chống trùng chặn vì rule đó chỉ áp dụng cho nguồn `push`. Nếu schedule được cấu hình chạy trên branch có MR, scheduled pipeline vẫn được tạo và job `nightly_integration` được thêm.

Job deploy production chỉ xuất hiện trên protected tag. Nếu tổ chức cần deploy production qua một approval flow riêng, hãy cấu hình protected environment và deployment approvals ở project.

## 11. Chú ý rules:changes trong branch, tag và schedule

`rules:changes` giúp chỉ thêm job khi file liên quan thay đổi. Tuy nhiên, cách GitLab tính diff phụ thuộc loại pipeline.

| Loại pipeline | Cách đánh giá changes |
| --- | --- |
| Merge request pipeline | So sánh thay đổi của merge request |
| Push branch đã có commit trước | So sánh với commit trước đó |
| Push branch mới | Có thể luôn khớp vì không có SHA trước đó để so sánh |
| Tag pipeline | Có thể luôn khớp vì không có push diff thông thường |
| Scheduled pipeline | Luôn được xem là có thay đổi nếu không dùng compare_to |
| Pipeline API/web | Không nên mặc định có cùng diff semantics như MR |

Ví dụ:

~~~yaml
docs_check:
  stage: test
  script:
    - ./scripts/check-docs.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "docs/**/*"
        - "*.md"
~~~

Với MR, job chỉ chạy khi file tài liệu thay đổi. Nếu thêm rule `changes` cho scheduled pipeline, cần nhớ schedule không có push diff; điều kiện changes có thể luôn đúng.

Khi cần so sánh branch với một ref cố định, dùng `compare_to`:

~~~yaml
branch_delta_check:
  script:
    - ./scripts/check-delta.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "src/**/*"
          - "build.gradle"
~~~

`compare_to` so sánh branch với ref được chỉ định. Hãy xác nhận ref tồn tại và phù hợp với mô hình branch của project. Hỗ trợ dùng biến trong `compare_to` được bổ sung từ GitLab 17.2; nếu cần chạy trên GitLab phiên bản cũ, kiểm tra khả năng tương thích.

## 12. Dùng rules:exists để kiểm tra cấu trúc repository

`rules:exists` thêm job khi file hoặc pattern tồn tại trong repository theo ngữ cảnh GitLab đánh giá.

Ví dụ chỉ chạy job kiểm tra Helm khi repository có chart:

~~~yaml
validate_helm:
  stage: validate
  script:
    - helm lint deploy/chart
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      exists:
        - "deploy/chart/Chart.yaml"
~~~

Có thể kết hợp `if`, `changes` và `exists` trong cùng một rule. Khi đó tất cả điều kiện phải cùng đúng.

Không dùng `exists` để kiểm tra file được tạo bởi job trước trong cùng pipeline. Rules được đánh giá trước khi job chạy, nên không thể nhìn thấy artifact được tạo sau đó.

## 13. Tách job release và job kiểm thử

Một nguyên tắc thiết kế hữu ích là job kiểm thử chạy trên MR, trong khi job release chỉ chạy trên tag đã được bảo vệ.

Ví dụ:

~~~yaml
test:
  stage: test
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

publish:
  stage: package
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Không đưa credential publish vào job test nếu test không cần. Dùng protected variables và protected environments để giới hạn quyền phát hành.

Đừng chỉ kiểm tra tên tag để quyết định có quyền deploy. Một tag có tên `v1.2.3` có thể chưa được bảo vệ. Kiểm tra `CI_COMMIT_REF_PROTECTED` và cấu hình quyền ở GitLab.

## 14. Dùng chung rules với !reference

Nếu nhiều job cần cùng chính sách, có thể khai báo rules dùng chung rồi tái sử dụng bằng `!reference`.

~~~yaml
.default_branch_and_mr_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

lint:
  stage: validate
  rules:
    - !reference [.default_branch_and_mr_rules, rules]
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  rules:
    - !reference [.default_branch_and_mr_rules, rules]
  script:
    - ./scripts/test.sh
~~~

Đây là cách tái sử dụng job rules. Nó không thay thế workflow chống pipeline trùng. Nếu workflow cho phép cả branch và MR pipeline cho cùng một push, tái sử dụng rules vẫn có thể làm job chạy trong cả hai pipeline.

Không đặt `rules` của workflow vào hidden job rồi kỳ vọng `!reference` có thể tái sử dụng như job rules. `workflow` là keyword cấp cao nhất, có cấu trúc riêng.

## 15. Đảm bảo merge request pipeline thực sự được kích hoạt

Để GitLab tạo merge request pipeline, cấu hình `.gitlab-ci.yml` ở cấp gốc phải có job rules hoặc workflow rules khớp:

~~~yaml
if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Một rule chỉ xuất hiện trong file include không đủ để đáp ứng yêu cầu kích hoạt MR pipeline. Hãy khai báo điều kiện MR trực tiếp trong file `.gitlab-ci.yml` gốc.

Ví dụ:

~~~yaml
include:
  - local: ".gitlab/ci/common-jobs.yml"

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Nếu workflow không có rule MR, hoặc một rule `when: never` khớp trước, MR pipeline có thể không được tạo dù file include có job dành cho MR.

Với merged results pipelines và merge trains, GitLab cũng dùng `CI_PIPELINE_SOURCE == "merge_request_event"`. Khác biệt nằm ở commit/ref được kiểm thử, không phải giá trị source.

## 16. Tránh trộn only/except với rules

`only` và `except` là cú pháp cũ. GitLab khuyến nghị dùng `rules` cho cấu hình mới.

Không nên trộn job dùng `only/except` với job dùng `rules` trong cùng pipeline vì default behavior khác nhau. Job không khai báo rules mặc định thường không chạy trong MR pipeline, trong khi job có rules có thể chạy trong MR pipeline.

Ví dụ gây pipeline có job khác nhau:

~~~yaml
legacy_build:
  script:
    - ./gradlew assemble

mr_test:
  script:
    - ./gradlew test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Push lên branch có MR có thể tạo branch pipeline với `legacy_build` và MR pipeline với `mr_test`. Hai pipeline được tạo vì mỗi job có chính sách riêng.

Hãy chuyển các job về cùng một mô hình rules và đặt chính sách tạo pipeline tại `workflow: rules`.

## 17. Phân biệt branch pipeline, merged results và merge train

Ba khái niệm này liên quan đến MR nhưng kiểm thử các nội dung khác nhau:

| Loại | Nội dung được kiểm thử | Nguồn pipeline |
| --- | --- | --- |
| Branch pipeline | Commit hiện tại trên branch | `push` |
| Merge request pipeline | Nội dung source branch; bỏ qua thay đổi target branch | `merge_request_event` |
| Merged results pipeline | Kết quả giả lập khi merge source vào target | `merge_request_event` |
| Merge train pipeline | Kết quả khi xếp commit vào hàng đợi merge train | `merge_request_event` |

Nếu nhóm cần kiểm tra tương thích với target branch, branch pipeline hoặc MR pipeline cơ bản có thể chưa đủ. Dùng merged results pipelines hoặc merge trains theo cấu hình project.

Dù kiểm thử nội dung khác nhau, các pipeline MR vẫn có cùng `CI_PIPELINE_SOURCE`. Không cố phân biệt loại pipeline chỉ bằng source; dùng các biến MR và thông tin pipeline phù hợp với nhu cầu.

## 18. Kiểm tra rules trước khi đưa vào production

Nên kiểm tra ít nhất các trường hợp sau:

| Kịch bản | Pipeline mong đợi | Job mong đợi |
| --- | --- | --- |
| Push feature branch chưa có MR | Branch pipeline | Lint, unit test |
| Mở MR từ branch đó | MR pipeline | Lint, unit test, scan |
| Push thêm commit lên branch có MR | Chỉ MR pipeline | Không có branch pipeline thứ hai |
| Push tag release | Tag pipeline | Package release |
| Push tag không protected | Tag pipeline có thể tạo | Không có production deploy |
| Schedule trên branch có MR | Scheduled pipeline | Job schedule |
| Chạy New pipeline từ UI | Web pipeline nếu workflow cho phép | Theo job rules |
| API tạo pipeline | API pipeline nếu workflow cho phép | Theo job rules |
| Child pipeline | Parent pipeline source | Các job child có rule phù hợp |

Trong project thử nghiệm, quan sát `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG` và `CI_OPEN_MERGE_REQUESTS` để hiểu điều kiện thực tế. Không in token hoặc secret khi debug variables.

Dùng CI Lint để kiểm tra cú pháp và cấu trúc YAML. Sau đó tạo branch/MR/tag thử nghiệm để xác minh hành vi pipeline thực tế. CI Lint không thay thế việc kiểm tra các tình huống trigger thực.

## 19. Chẩn đoán pipeline bị trùng hoặc không chạy

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Mỗi push lên branch có MR tạo hai pipeline | Workflow chưa chặn branch push khi MR đang mở | Thêm rule kiểm tra `CI_OPEN_MERGE_REQUESTS` chỉ cho nguồn push |
| Không có MR pipeline | Thiếu rule MR ở root `.gitlab-ci.yml` hoặc workflow loại MR | Cho phép `merge_request_event` trước rule chặn |
| Tag pipeline không chạy | Workflow chỉ kiểm tra `CI_COMMIT_BRANCH` | Thêm rule `CI_COMMIT_TAG` |
| Job tag không chạy | Job chỉ kiểm tra branch | Viết rule riêng cho tag |
| Schedule bị chặn khi branch có MR | Rule chặn branch không giới hạn `CI_PIPELINE_SOURCE == "push"` | Thêm điều kiện source để chỉ loại push branch |
| Job chạy ở mọi pipeline | Có rule cuối `when: always` hoặc `when: on_success` quá rộng | Viết rõ loại pipeline được phép |
| Job không chạy dù file đã thay đổi | `rules:changes` không khớp pattern hoặc source khác dự kiến | Kiểm tra path và semantics diff của pipeline |
| Job chạy luôn trong schedule | `rules:changes` không có `compare_to` | Dùng compare_to hoặc điều kiện source riêng |
| Job cũ dùng only/except tạo hành vi khác | Trộn cú pháp legacy với rules | Chuẩn hóa job về rules |
| Deploy production xuất hiện trên tag không bảo vệ | Chỉ kiểm tra `CI_COMMIT_TAG` | Thêm `CI_COMMIT_REF_PROTECTED == "true"` và protected environment |

### Cách kiểm tra có hệ thống

1. Xác định số pipeline được tạo cho một lần push.
2. Mở từng pipeline và kiểm tra source, ref và SHA.
3. Kiểm tra giá trị `CI_OPEN_MERGE_REQUESTS` trên branch liên quan.
4. Kiểm tra rule đầu tiên khớp ở workflow.
5. Nếu pipeline được tạo nhưng thiếu job, kiểm tra job rules.
6. Kiểm tra include và file cấu hình gốc.
7. Chạy lại các kịch bản branch, MR, tag và schedule sau khi sửa.

Không sửa bằng cách thêm một rule cuối `when: always` để “cho job chạy lại”; cách đó có thể tái tạo pipeline trùng.

## 20. Checklist trước khi áp dụng chính sách pipeline

- [ ] Đã xác định pipeline sources project cần hỗ trợ.
- [ ] Đã phân biệt branch push và tag push dù cùng có source `push`.
- [ ] Workflow cho phép MR pipeline.
- [ ] Rule chặn branch pipeline chỉ áp dụng cho push branch có MR đang mở.
- [ ] Branch push không có MR vẫn tạo pipeline.
- [ ] Tag push vẫn tạo tag pipeline.
- [ ] Schedule, API, web, trigger và downstream pipelines được cho phép có chủ đích.
- [ ] Không dùng catch-all `when: always` khiến cả branch và MR pipeline cùng chạy.
- [ ] Job rules có điều kiện cụ thể và thứ tự dễ hiểu.
- [ ] Không trộn `only/except` với `rules`.
- [ ] `rules:changes` đã tính đến branch mới, tag và schedule.
- [ ] MR rule được khai báo trực tiếp trong root `.gitlab-ci.yml`.
- [ ] Production deploy chỉ xuất hiện trên ref được bảo vệ và có approval phù hợp.
- [ ] CI Lint và các kịch bản branch/MR/tag đã được kiểm tra.
- [ ] Dashboard không đếm một lần push thành hai pipeline ngoài chủ đích.

## 21. Tài liệu tham khảo

- [GitLab workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — điều khiển việc tạo pipeline và ví dụ tránh pipeline trùng.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — thứ tự rules, `CI_PIPELINE_SOURCE`, rules:if, changes và exists.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_OPEN_MERGE_REQUESTS` và pipeline source.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — yêu cầu cấu hình MR pipeline, merged results và merge trains.
- [Troubleshooting jobs](https://docs.gitlab.com/ci/jobs/job_troubleshooting/) — chẩn đoán job/pipeline chạy ngoài dự kiến do rules và changes.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp workflow, rules, only/except và các keyword liên quan.

