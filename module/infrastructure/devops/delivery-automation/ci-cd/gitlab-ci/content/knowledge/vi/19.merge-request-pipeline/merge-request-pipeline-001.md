# Thiết kế kiểm tra dành riêng cho merge request

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Merge request (MR) là điểm nhóm xem xét thay đổi trước khi hợp nhất vào nhánh đích. Pipeline dành riêng cho MR giúp kiểm tra thay đổi trong đúng ngữ cảnh review, cung cấp kết quả cho người review và phát hiện lỗi trước khi mã được merge.

Bài học này hướng dẫn cách tạo MR pipeline, chọn job phù hợp bằng `workflow:rules` và `rules`, tránh chạy pipeline trùng lặp, kiểm tra file thay đổi, và bảo vệ secrets khi xử lý mã nguồn từ fork. Sau bài học, người học có thể:

- Phân biệt MR pipeline với branch pipeline và merged results pipeline.
- Tạo pipeline chỉ chạy hoặc ưu tiên chạy cho sự kiện merge request.
- Dùng `CI_PIPELINE_SOURCE` và các biến `CI_MERGE_REQUEST_*` để xác định ngữ cảnh MR.
- Thiết kế `rules` cho lint, unit test, security scan và kiểm tra theo file thay đổi.
- Tránh tạo đồng thời branch pipeline và MR pipeline cho cùng một lần push.
- Đồng bộ điều kiện tạo job với `needs` và các job downstream.
- Bảo vệ runner, variables và secrets khi kiểm tra MR từ fork.
- Dùng kết quả pipeline làm điều kiện kiểm soát trước khi merge.

## 1. Merge request pipeline là gì?

Khi một nhánh nguồn tạo hoặc cập nhật merge request, GitLab có thể tạo pipeline với nguồn sự kiện `merge_request_event`. Pipeline này được gọi là merge request pipeline. Nó chạy theo cấu hình CI/CD của nhánh nguồn và kiểm tra nội dung nhánh nguồn trong ngữ cảnh MR.

MR pipeline hữu ích cho các kiểm tra cần thực hiện trước khi hợp nhất:

- Lint và định dạng mã nguồn.
- Unit test và integration test.
- Kiểm tra build, dependency và chất lượng mã.
- Phân tích bảo mật hoặc license.
- Kiểm tra tài liệu, cấu hình và migration.
- Tạo review app để người review kiểm tra ứng dụng đang chạy.

Không phải mọi pipeline được chạy khi có MR đều là MR pipeline. Một push vào nhánh nguồn có thể tạo branch pipeline; sự kiện MR có thể tạo thêm MR pipeline nếu cấu hình cho phép. Vì vậy, cần xác định pipeline dựa trên `CI_PIPELINE_SOURCE`, không chỉ dựa vào tên nhánh.

## 2. Phân biệt branch pipeline, MR pipeline và merged results pipeline

| Loại pipeline | Khi nào chạy | Nội dung được kiểm tra |
| --- | --- | --- |
| Branch pipeline | Khi có push vào branch và cấu hình cho phép. | Commit trên nhánh đó. |
| Merge request pipeline | Khi MR được tạo hoặc cập nhật và cấu hình cho phép MR pipeline. | Nội dung nhánh nguồn của MR; pipeline thông thường không tự tạo merge commit với nhánh đích. |
| Merged results pipeline | Khi tính năng merged results được bật và điều kiện dự án đáp ứng. | Một commit kết quả hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. |
| Merge train pipeline | Khi MR tham gia merge train được cấu hình. | Kết quả hợp nhất theo thứ tự hàng đợi, tính đến các thay đổi đứng trước trong train. |

Điểm khác biệt quan trọng là MR pipeline thông thường kiểm tra source branch. Nếu nhánh đích thay đổi sau lần kiểm tra, kết quả đó chưa chứng minh rằng source branch sẽ hợp nhất sạch và chạy đúng với trạng thái đích mới nhất. Merged results pipeline kiểm tra kết quả hợp nhất tạm thời; merge train mở rộng kiểm tra này theo thứ tự merge dự kiến.

Hãy chọn loại pipeline theo yêu cầu:

- Dùng MR pipeline cho phản hồi nhanh về thay đổi của tác giả.
- Dùng merged results pipeline khi cần xác minh source branch tương thích với nhánh đích hiện tại.
- Dùng merge train khi nhóm cần kiểm tra các MR theo thứ tự dự kiến hợp nhất, giảm rủi ro một MR làm hỏng trạng thái sau khi MR trước được merge.

Các tính năng merged results và merge trains phụ thuộc cấu hình GitLab, tier và điều kiện project. Không nên giả định chúng đã bật chỉ vì MR pipeline đang chạy.

## 3. Bật MR pipeline bằng workflow và rules

GitLab cần nhận biết cấu hình có hỗ trợ sự kiện MR. Có thể khai báo `workflow:rules` ở cấp pipeline và `rules` ở cấp job:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify
  - test

mr_lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm run lint

mr_unit_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm test
```

`workflow:rules` quyết định pipeline có được tạo hay không. `rules` của từng job quyết định job đó có được đưa vào pipeline đã tạo hay không. Hai lớp này giải quyết hai câu hỏi khác nhau:

- Nếu `workflow:rules` không có rule phù hợp, GitLab không tạo pipeline.
- Nếu pipeline được tạo nhưng không có job nào phù hợp với `rules`, pipeline có thể không có job để thực thi.
- Khi `workflow:rules` cho phép tạo MR pipeline, job không có `rules` có thể được đưa vào pipeline theo mặc định. Nếu chỉ một số job có rule dành cho MR, đừng giả định job không có `rules` sẽ được chọn đúng mục đích; hãy khai báo điều kiện rõ ràng cho job branch, release hoặc deploy.

Một MR pipeline cần có cấu hình job phù hợp với `merge_request_event`. Chỉ thêm `rules` ở một job nhưng để `workflow:rules` loại sự kiện MR sẽ không tạo được MR pipeline. Ví dụ trên chỉ cho phép MR pipeline; nếu project cần cả branch pipeline, hãy thêm rule cho branch và các job tương ứng như ví dụ tránh pipeline trùng lặp ở phần sau.

Điều kiện nhận diện MR phải được khai báo trực tiếp trong file `.gitlab-ci.yml` gốc. Một rule chỉ xuất hiện trong file được nạp bằng `include` không đáp ứng điều kiện bật MR pipeline của GitLab; hãy giữ ít nhất một `rules` phù hợp hoặc `workflow:rules` phù hợp ngay trong file gốc.

## 4. Dùng biến predefined để nhận diện ngữ cảnh MR

GitLab cung cấp các biến predefined giúp job hiểu MR đang được kiểm tra:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline; với MR pipeline là `merge_request_event`. |
| `CI_MERGE_REQUEST_IID` | IID của merge request trong project. |
| `CI_MERGE_REQUEST_ID` | ID toàn cục của merge request. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA của nhánh đích; chỉ có giá trị trong merged results pipeline và rỗng trong MR pipeline thông thường. |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Đường dẫn project nguồn. |
| `CI_MERGE_REQUEST_PROJECT_PATH` | Đường dẫn project chứa merge request. |
| `CI_MERGE_REQUEST_LABELS` | Danh sách label của MR, nếu có. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Loại MR pipeline: `detached`, `merged_result` hoặc `merge_train`. |

Ví dụ log thông tin không nhạy cảm để hỗ trợ điều tra:

```yaml
show_mr_context:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Source project: $CI_MERGE_REQUEST_SOURCE_PROJECT_PATH"
```

Các biến `CI_MERGE_REQUEST_*` chỉ có trong những ngữ cảnh pipeline liên quan đến merge request theo tài liệu GitLab. Đặc biệt, `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` và `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` rỗng trong MR pipeline thông thường; chúng chỉ có giá trị trong merged results pipeline. Không dùng chúng để xác định diff trong detached MR pipeline. Không dùng các biến MR trong branch pipeline mà không kiểm tra giá trị có tồn tại. Nếu job cần chạy cả branch và MR, hãy xử lý trường hợp biến MR không được định nghĩa.

## 5. Tránh tạo branch pipeline và MR pipeline trùng lặp

Một lỗi cấu hình thường gặp là cùng một lần push vào nhánh có MR mở tạo cả branch pipeline và MR pipeline. Ví dụ:

```yaml
job:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Rule đầu tiên khớp với branch pipeline có `CI_COMMIT_BRANCH`; rule thứ hai cũng cho phép MR pipeline. Kết quả là có thể xuất hiện hai pipeline cho cùng thay đổi. Điều này làm tốn runner và gây khó hiểu khi MR hiển thị nhiều trạng thái pipeline.

Có thể dùng `workflow:rules` để ưu tiên MR pipeline và chặn branch push pipeline khi nhánh đã có MR mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
```

Ý nghĩa:

- MR pipeline được phép tạo trước tiên.
- Branch pipeline do push bị chặn nếu nhánh đang có MR mở.
- Branch pipeline vẫn chạy cho nhánh chưa có MR.
- Pipeline do push tag vẫn được phép.

Nếu project cần schedule, web, trigger hoặc pipeline từ API, hãy thêm rule riêng cho các nguồn đó. Dùng điều kiện `CI_PIPELINE_SOURCE == "push"` giúp không vô tình chặn scheduled hoặc triggered pipeline chỉ vì nhánh có MR mở.

`workflow:rules` được đánh giá theo thứ tự; rule đầu tiên phù hợp quyết định kết quả. Đặt rule chặn quá rộng ở phía trên có thể loại bỏ cả pipeline mà nhóm muốn giữ.

## 6. Chọn job MR bằng rules

Một pipeline MR thường có nhóm job riêng để phản hồi nhanh và kiểm tra chất lượng thay đổi:

```yaml
stages:
  - validate
  - test
  - security

mr_validate:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/validate-config.sh

mr_unit_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh

mr_dependency_scan:
  stage: security
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/dependency-scan.sh
```

Với mỗi job, GitLab duyệt `rules` từ trên xuống. Rule đầu tiên khớp quyết định thuộc tính như `when`, `allow_failure` và việc đưa job vào pipeline. Nếu không có rule nào khớp, job không được thêm vào pipeline.

Không nên dùng `only/except` mới cùng với `rules` trong cùng một cấu hình job. `only/except` là cơ chế cũ; với cấu hình mới, hãy dùng `rules` để diễn đạt điều kiện rõ ràng và nhất quán.

## 7. Chỉ chạy kiểm tra khi file liên quan thay đổi

`rules:changes` giúp tránh chạy những job không cần thiết. Với MR pipeline, GitLab so sánh thay đổi với nhánh đích của MR để xác định file nào đã đổi.

Ví dụ chỉ chạy kiểm tra tài liệu khi có thay đổi trong `docs/`:

```yaml
docs_check:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - docs/**/*
        - README.md
  script:
    - ./ci/check-docs.sh
```

Trong cùng một rule, `if` và `changes` phải cùng thỏa mãn. Như vậy job chỉ chạy trong MR pipeline và khi file tài liệu được thay đổi.

Ví dụ kiểm tra migration database:

```yaml
migration_check:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - db/migrations/**/*
        - src/main/resources/db/**/*
  script:
    - ./ci/validate-migrations.sh
```

Một số lưu ý:

- Trong MR pipeline, `rules:changes` so sánh với target branch; trong pipeline push, mặc định so sánh với commit trước đó.
- Với pipeline không có push event như schedule hoặc pipeline chạy thủ công, `rules:changes` có thể luôn đánh giá là đúng nếu không chỉ định `compare_to`.
- Với branch mới chưa có commit trước đó, `changes` có thể khớp vì GitLab không có baseline thông thường để so sánh.
- Dùng `compare_to` khi cần so sánh với một ref cụ thể, nhưng hãy bảo đảm ref tồn tại và phù hợp với mục tiêu kiểm tra.

Không dùng `rules:changes` để bỏ qua một kiểm tra bắt buộc nếu file thay đổi gián tiếp vẫn có thể ảnh hưởng đến nó. Ví dụ, thay đổi file build chung có thể ảnh hưởng mọi module dù file test cụ thể không đổi.

## 8. Đồng bộ rules với needs và job downstream

Khi một job MR dùng `needs`, các job mà nó phụ thuộc cũng phải tồn tại trong pipeline tương ứng. Nếu consumer được tạo cho MR nhưng producer chỉ chạy ở branch pipeline, GitLab có thể báo dependency không tồn tại và không tạo được pipeline.

Ví dụ không nhất quán:

```yaml
build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./ci/build.sh

mr_test:
  stage: test
  needs: [build]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/test.sh
```

`mr_test` được tạo trong MR pipeline nhưng `build` không được tạo ở pipeline đó. Dependency bắt buộc không tồn tại.

Hãy đồng bộ điều kiện:

```yaml
build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/build.sh

mr_test:
  stage: test
  needs: [build]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/test.sh
```

Chỉ dùng `needs:optional` khi producer thật sự có thể vắng mặt mà consumer vẫn đúng. Không dùng optional để che giấu một bước build, test hoặc security scan bắt buộc.

Nếu dùng `rules:changes` ở producer, hãy xem xét mọi consumer phụ thuộc vào producer đó. Một job build chỉ được tạo khi source thay đổi có thể không tồn tại trong một MR chỉ thay đổi tài liệu; job consumer cần có điều kiện tương thích hoặc được thiết kế không phụ thuộc vào job đó.

## 9. Ví dụ MR pipeline cho dự án Java

Với dự án Java dùng Maven, MR pipeline có thể chạy validate, unit test và kiểm tra dependency. Pipeline này không triển khai production:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - validate
  - test
  - security

mr_validate:
  stage: validate
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./mvnw --batch-mode --no-transfer-progress validate

mr_unit_test:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./mvnw --batch-mode --no-transfer-progress test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml

mr_dependency_scan:
  stage: security
  image: maven:3.9-eclipse-temurin-21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/dependency-scan.sh
```

Pipeline này:

- Chạy MR pipeline khi sự kiện MR được tạo hoặc cập nhật.
- Chỉ tạo pipeline cho sự kiện merge request trong ví dụ này.
- Chạy Maven validate và unit test trên cùng toolchain.
- Gửi JUnit XML để GitLab hiển thị kết quả kể cả khi job test thất bại.
- Không chứa job deploy production trong luồng kiểm tra MR.

Các script và dependency scan là ví dụ của repository; cần bảo đảm wrapper có quyền thực thi, plugin scan đã được cấu hình và report path khớp output thật.

## 10. Review app dành cho merge request

Review app là môi trường tạm thời cho phép người review mở ứng dụng của một MR. Job deploy tạo môi trường theo MR IID hoặc branch slug; GitLab hiển thị URL trong merge request nếu cấu hình environment phù hợp.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://review-$CI_MERGE_REQUEST_IID.example.test
    on_stop: stop_review
    auto_stop_in: 3 days

stop_review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
```

Đây là ví dụ khái niệm; cần cấu hình hạ tầng để mỗi MR có namespace hoặc tài nguyên riêng, và cần kiểm tra điều kiện chạy stop job khi MR đóng. `auto_stop_in` giúp đặt thời gian tự dừng environment theo khả năng GitLab và cấu hình project.

Review app không nên dùng chung database hoặc credentials production. Tạo dữ liệu thử riêng, giới hạn quyền truy cập và xóa tài nguyên khi MR kết thúc để tránh tích lũy môi trường không còn dùng.

## 11. Bảo mật khi chạy pipeline từ fork

MR từ fork là trường hợp cần đặc biệt thận trọng. Mã nguồn của fork có thể do người ngoài tổ chức kiểm soát. Script trong `.gitlab-ci.yml`, build plugin hoặc test code có thể đọc biến môi trường và truy cập tài nguyên mà runner được cấp.

Các nguyên tắc:

- Không cấp production token, cloud key, deploy key hoặc secret dùng chung cho job chạy mã không tin cậy.
- Dùng runner cô lập, không có quyền truy cập mạng nội bộ hoặc dữ liệu nhạy cảm nếu không cần.
- Giới hạn quyền job và tắt privileged mode nếu không có yêu cầu thực sự.
- Không chạy pipeline fork trong ngữ cảnh project cha với secrets có quyền cao nếu chưa đánh giá mã nguồn và quyền người kích hoạt.
- Bảo vệ branch, environment và biến nhạy cảm bằng chính sách phù hợp; không giả định biến protected luôn được cấp cho mọi MR.
- Chỉ cấp quyền review app và dữ liệu thử nghiệm cần thiết.
- Kiểm tra artifact, log và report để tránh ghi dữ liệu nhạy cảm ra nơi người review có thể tải.

GitLab có các thiết lập cho phép MR pipeline truy cập protected variables hoặc protected runners trong những điều kiện nhất định, phụ thuộc phiên bản và cấu hình project. Hãy xem lại chính sách bảo vệ branch, source/target branch, cùng thiết lập cho phép MR pipeline dùng protected resources trước khi bật. Cách an toàn mặc định là coi mã từ fork là không tin cậy và không cấp secrets sản xuất.

Theo cơ chế bảo vệ hiện hành, MR pipeline chỉ có thể truy cập protected variables và protected runners khi cả source branch lẫn target branch đều được bảo vệ, người kích hoạt có quyền push hoặc merge vào target branch, và hai branch thuộc cùng project. MR từ fork không đáp ứng điều kiện cùng project. Tuy nhiên, cần lưu ý một rủi ro khác: mặc định pipeline chạy trong fork không truy cập được CI/CD variables của project cha, nhưng nếu người có quyền chạy MR pipeline của fork trong project cha, pipeline đó có thể nhận toàn bộ variables của project cha. Vì script và cấu hình CI của fork có thể do tác giả fork kiểm soát, chỉ thực hiện thao tác này sau khi đã đánh giá mã nguồn và chấp nhận quyền truy cập mà job sẽ có.

## 12. Bắt buộc pipeline thành công trước khi merge

Chỉ tạo MR pipeline chưa có nghĩa GitLab sẽ ngăn merge khi pipeline thất bại. Project cần bật các điều kiện kiểm soát merge phù hợp, chẳng hạn yêu cầu pipeline thành công trước khi merge và cấu hình approvals theo chính sách nhóm.

Khi thiết kế gate:

- Xác định job nào là bắt buộc và job nào chỉ cung cấp thông tin bổ sung.
- Tránh để job kiểm tra bắt buộc có `allow_failure: true` nếu kết quả thất bại phải chặn merge.
- Kiểm tra job manual có đang làm pipeline chờ hay được xem là optional.
- Bảo đảm MR pipeline thực sự được tạo cho mọi loại MR mà project chấp nhận.
- Kiểm tra trạng thái pipeline mới nhất gắn với MR trước khi merge.
- Kết hợp approval và code owner review cho thay đổi nhạy cảm.

Nếu dùng merged results pipeline hoặc merge trains, hãy cấu hình các gate tương ứng để trạng thái kiểm tra đúng với loại pipeline mà nhóm muốn yêu cầu.

## 13. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| MR không tạo pipeline | `workflow:rules` không cho phép `merge_request_event` hoặc không có job phù hợp. | Kiểm tra cả workflow-level và job-level rules. |
| Cùng một push tạo hai pipeline | Branch pipeline và MR pipeline cùng được cho phép. | Dùng workflow rules chặn branch push khi có MR mở. |
| Job MR không được đưa vào pipeline | Không có rule nào khớp hoặc `changes` không khớp file. | Kiểm tra `CI_PIPELINE_SOURCE`, rule order và đường dẫn changes. |
| Pipeline báo needs job không tồn tại | Consumer được tạo nhưng producer bị loại bởi rules. | Đồng bộ rules hoặc dùng `needs:optional` khi phù hợp. |
| MR pipeline không kiểm tra kết quả merge với target | Đang dùng detached MR pipeline thông thường. | Bật merged results pipeline nếu project cần kiểm tra merge result. |
| Job không có biến MR | Job đang chạy trong branch/schedule/child pipeline hoặc biến không có trong ngữ cảnh đó. | Kiểm tra `CI_PIPELINE_SOURCE` và điều kiện sử dụng biến. |
| MR từ fork không chạy hoặc pending | Runner không được phép nhận job, tag không khớp hoặc chính sách fork. | Kiểm tra runner scope, tags và thiết lập bảo mật của project. |
| MR pipeline đọc được secret ngoài dự kiến | Job chạy trong ngữ cảnh có quyền truy cập variables hoặc runner đặc quyền. | Thu hồi/rotate secret nếu cần, giới hạn quyền và cô lập runner. |
| Review app còn tồn tại sau khi MR đóng | Stop job hoặc auto-stop chưa được cấu hình đúng. | Kiểm tra `on_stop`, environment name và TTL. |

## 14. Quy trình thiết kế và kiểm tra MR pipeline

Khi thêm MR pipeline vào repository, thực hiện theo thứ tự:

1. **Xác định sự kiện cần hỗ trợ.** Ví dụ MR event, push branch, tag, schedule hoặc web pipeline.
2. **Thiết kế `workflow:rules`.** Quyết định pipeline nào được tạo và loại bỏ branch/MR duplicate nếu không cần.
3. **Phân loại job.** Xác định job chỉ dành cho MR, job dùng chung cho branch và job chỉ dành cho release.
4. **Viết `rules` theo mục tiêu.** Dùng `if`, `changes` hoặc các điều kiện khác; nhớ rule đầu tiên khớp quyết định.
5. **Kiểm tra dependency.** Mọi job trong `needs` phải tồn tại trong cùng pipeline trừ khi dependency được khai báo optional đúng nghĩa.
6. **Kiểm tra dữ liệu MR.** Dùng biến `CI_MERGE_REQUEST_*` và xử lý trường hợp biến không có.
7. **Đánh giá bảo mật.** Xem runner, secrets, artifacts, fork và quyền deploy.
8. **Kiểm tra gate merge.** Xác định pipeline nào phải thành công trước khi merge.
9. **Thử các kịch bản.** Tạo MR, push thêm commit, mở MR từ fork, push vào branch không có MR và push tag.
10. **Đọc pipeline thực tế.** Xác nhận nguồn pipeline, danh sách job, thời gian chạy, artifacts và trạng thái MR.

## 15. Nguyên tắc thiết kế MR pipeline

- Dùng `CI_PIPELINE_SOURCE == "merge_request_event"` để nhận diện MR pipeline.
- Phân biệt branch pipeline, MR pipeline và merged results pipeline.
- Dùng `workflow:rules` để kiểm soát pipeline creation và tránh duplicate pipelines.
- Dùng job-level `rules` để chọn các bước lint, test, scan và review app.
- Dùng `rules:changes` cho kiểm tra theo file, nhưng không bỏ qua dependency gián tiếp.
- Đồng bộ `rules` của producer và consumer có `needs`.
- Không đưa deploy production vào pipeline MR thông thường.
- Coi MR từ fork là mã không tin cậy; không cấp secrets sản xuất.
- Bảo vệ runner và review app bằng quyền tối thiểu, dữ liệu riêng và TTL.
- Bật merge checks phù hợp để kết quả pipeline trở thành gate có hiệu lực.
- Kiểm tra từng nguồn pipeline thay vì chỉ thử một lần push.

MR pipeline cung cấp phản hồi tự động ngay trong quy trình review. Khi job được chọn đúng theo nguồn sự kiện, pipeline không bị nhân đôi, dependencies nhất quán và runner/secrets được bảo vệ, nhóm có thể dùng kết quả kiểm tra làm căn cứ rõ ràng trước khi hợp nhất thay đổi.

## Tài liệu tham khảo

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: `workflow`](https://docs.gitlab.com/ci/yaml/workflow/)
- [GitLab Docs: Job rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/)
- [GitLab Docs: Review apps](https://docs.gitlab.com/ci/review_apps/)
- [GitLab Docs: Predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
