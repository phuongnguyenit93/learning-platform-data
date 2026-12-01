# Hủy pipeline lỗi thời và tránh dựng trùng cùng thay đổi

Trong một repository có nhiều commit liên tiếp, pipeline của commit cũ có thể vẫn đang build hoặc test khi commit mới đã được push. Nếu tiếp tục chạy tất cả pipeline, runner phải xử lý nhiều công việc không còn cần thiết, thời gian chờ tăng và chi phí CI/CD bị lãng phí. Một push lên branch đang có merge request còn có thể tạo đồng thời branch pipeline và merge request pipeline cho cùng một commit.

GitLab cung cấp hai nhóm cơ chế để xử lý vấn đề này: **tự hủy pipeline/job không còn cần thiết** và **kiểm soát nguồn tạo pipeline để tránh pipeline trùng**. `workflow:auto_cancel` cùng `interruptible` giúp dừng công việc cũ an toàn; `workflow:rules` giúp chọn đúng loại pipeline cần tạo. Với các yêu cầu từ API hoặc hệ thống ngoài, cần thêm cơ chế idempotency ở phía caller. Các cơ chế này có mục đích khác nhau và nên được thiết kế cùng nhau.

## 1. Pipeline lỗi thời và pipeline trùng là hai vấn đề khác nhau

| Tình huống | Ví dụ | Cơ chế xử lý chính |
|---|---|---|
| Pipeline lỗi thời | Commit `A` đang test, commit `B` mới hơn được push lên cùng branch. | Auto-cancel redundant pipelines và `interruptible`. |
| Pipeline trùng nguồn | Push lên branch có MR tạo cả branch pipeline và MR pipeline cho cùng commit. | `workflow:rules` và `CI_OPEN_MERGE_REQUESTS`. |
| Request tạo pipeline bị gửi lặp | Webhook/API caller timeout rồi gửi lại POST, tạo hai pipeline cùng yêu cầu nghiệp vụ. | Idempotency/deduplication ở caller, correlation ID và lưu pipeline ID. |
| Deployment job chạy đồng thời | Hai pipeline cùng deploy vào `production`. | `resource_group`, lock ở hệ thống đích và kiểm tra phiên bản cần deploy. |

Hủy pipeline cũ không tự ngăn pipeline mới bị tạo hai lần. Ngược lại, loại branch pipeline trùng MR pipeline không tự dừng pipeline cũ khi có commit mới. Cần chọn đúng cơ chế cho từng nguyên nhân.

## 2. Bật tự hủy pipeline lỗi thời

GitLab có tùy chọn **Auto-cancel redundant pipelines** ở phần cấu hình CI/CD của project. Khi pipeline mới được tạo cho cùng branch, GitLab có thể tự hủy pipeline cũ đang chạy mà không còn cần thiết.

Có thể cấu hình hành vi ở cấp pipeline bằng `workflow:auto_cancel`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
```

`on_new_commit` điều khiển cách xử lý pipeline cũ khi có commit mới. Các chế độ thường dùng:

| Giá trị | Hành vi |
|---|---|
| `conservative` | Chỉ tự hủy pipeline cũ nếu chưa có job không thể ngắt bắt đầu chạy. Đây là hành vi mặc định trong các cấu hình GitLab hỗ trợ tùy chọn này. |
| `interruptible` | Hủy các job đang chạy được đánh dấu `interruptible: true`, kể cả khi một job không thể ngắt đã bắt đầu; job không thể ngắt tiếp tục chạy. |
| `none` | Không tự hủy pipeline cũ khi có commit mới. |

Thiết lập này áp dụng cho pipeline được tạo theo workflow. Tên và vị trí cài đặt ở giao diện có thể thay đổi theo phiên bản GitLab; cần kiểm tra phiên bản instance và trạng thái Auto-cancel redundant pipelines của project.

Các thuộc tính `workflow:auto_cancel` được hỗ trợ theo phiên bản GitLab. Nếu instance không nhận cấu hình này hoặc CI Lint báo lỗi, kiểm tra tài liệu đúng phiên bản và cài đặt project trước khi triển khai rộng; không giả định một cấu hình mới sẽ hoạt động trên mọi GitLab Self-Managed cũ.

## 3. Đánh dấu job có thể ngắt bằng `interruptible`

`interruptible` xác định job có thể bị hủy khi GitLab tự hủy pipeline lỗi thời hay không. Mặc định là `false`, nghĩa là job không được xem là có thể ngắt.

Ví dụ:

```yaml
lint:
  stage: test
  interruptible: true
  script:
    - ./ci/lint.sh

unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/unit-test.sh

publish_release:
  stage: release
  interruptible: false
  script:
    - ./ci/publish-release.sh
```

Lint và unit test có thể chạy lại từ đầu trên commit mới, nên thường phù hợp với `interruptible: true`. Publish release có side effect và có thể đã ghi dữ liệu vào registry, nên cần được thiết kế như job không thể ngắt hoặc chỉ chạy trên protected tag theo quy trình phát hành riêng.

Không đánh dấu tất cả job là interruptible một cách máy móc. Trước khi cho phép hủy một job, hãy hỏi: nếu job dừng giữa chừng, nó có để lại trạng thái dở dang, tài nguyên bị khóa, migration một phần hoặc một release không nhất quán hay không?

### Chọn giá trị theo loại công việc

| Loại job | Giá trị thường phù hợp | Lý do |
|---|---|---|
| Lint, unit test, static analysis | `true` | Có thể chạy lại trên commit mới; thường không tạo side effect lâu dài. |
| Build artifact tạm | `true` nếu workspace/artifact có thể bỏ và tạo lại | Pipeline mới có thể build lại từ source mới. |
| Integration test dùng môi trường tạm | `true` nếu teardown an toàn | Cần bảo đảm job bị hủy vẫn dọn được tài nguyên hoặc tài nguyên tự hết hạn. |
| Deploy staging có thể lặp an toàn | Tùy thiết kế; thường `true` nếu deploy idempotent và có guard | Hủy giữa chừng phải có cách xác định trạng thái và phục hồi. |
| Database migration, publish release, ký artifact | Thường `false` | Có side effect cần hoàn tất hoặc xử lý có kiểm soát. |
| Deploy production | Thường `false`, đi cùng protected environment và quy trình release | Không để commit mới vô tình cắt ngang thao tác production. |

`interruptible: false` không phải khóa chống deploy cũ. Khi chọn `on_new_commit: interruptible`, job không thể ngắt vẫn có thể tiếp tục chạy trong pipeline cũ. Vì vậy, job deploy cần thêm kiểm tra tính mới của commit, release ref được bảo vệ hoặc cơ chế điều phối ở hệ thống đích.

## 4. Hành vi `conservative` và `interruptible` trong thực tế

Giả sử pipeline có ba job theo thứ tự: `lint`, `deploy_preview`, `integration_test`.

```yaml
stages:
  - lint
  - deploy
  - test

lint:
  stage: lint
  interruptible: true
  script:
    - ./ci/lint.sh

deploy_preview:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-preview.sh

integration_test:
  stage: test
  interruptible: true
  script:
    - ./ci/integration-test.sh
```

Nếu pipeline cũ đã bắt đầu `deploy_preview` rồi commit mới xuất hiện:

- Với `on_new_commit: conservative`, pipeline cũ không bị tự hủy vì một job `interruptible: false` đã bắt đầu.
- Với `on_new_commit: interruptible`, các job interruptible đang chạy có thể bị hủy; `deploy_preview` vẫn tiếp tục vì được đánh dấu `false`.
- Với `on_new_commit: none`, GitLab không tự hủy pipeline cũ do commit mới.

Điều này cho thấy `interruptible` là chính sách an toàn cho từng job, không phải công cụ đảm bảo chỉ có một pipeline tồn tại. Nếu cần dừng pipeline cũ hoàn toàn, phải thiết kế job side effect có thể ngắt an toàn hoặc xử lý cancellation ở tầng deploy/orchestrator.

## 5. Hủy các job còn lại khi pipeline đã thất bại

GitLab có thể tự hủy các job khác khi một job làm pipeline thất bại thông qua `workflow:auto_cancel:on_job_failure`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
    on_job_failure: all
```

`on_job_failure: all` yêu cầu GitLab hủy các job còn lại khi pipeline có job thất bại theo điều kiện của tính năng. Điều này hữu ích khi một kiểm tra bắt buộc đã thất bại và các job tốn tài nguyên phía sau không còn giá trị. `none` tắt hành vi tự hủy theo lỗi.

Không bật hủy toàn bộ nếu pipeline cần tiếp tục các job thu thập log, báo cáo hoặc cleanup sau lỗi. Có thể dùng `when: always` cho job tổng hợp report/cleanup phù hợp, nhưng cần kiểm tra hành vi trong phiên bản GitLab và thiết kế dependency để job cleanup không bị loại bỏ ngoài ý muốn.

`on_job_failure` không thay thế `allow_failure`. Job được đánh dấu `allow_failure: true` có thể không làm pipeline chuyển sang trạng thái failed theo cách mà policy gate mong đợi. Với kiểm tra bắt buộc, cần giữ `allow_failure: false`.

## 6. Tránh tạo đồng thời branch pipeline và merge request pipeline

Một thay đổi được push lên branch có merge request mở có thể tạo hai pipeline:

1. Branch pipeline với `CI_PIPELINE_SOURCE == "push"`.
2. Merge request pipeline với `CI_PIPELINE_SOURCE == "merge_request_event"`.

Hai pipeline có thể chạy cùng bộ lint/test trên cùng commit, làm tăng thời gian và chi phí. Nếu nhóm muốn dùng MR pipeline làm pipeline kiểm tra chính khi branch đã có MR, hãy dùng `workflow:rules` để loại branch pipeline trùng.

Ví dụ cấu hình:

```yaml
workflow:
  rules:
    # Cho phép pipeline của merge request.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Khi branch đã có MR, bỏ pipeline push của branch đó.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Cho phép branch pipeline khi chưa có MR.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Cho phép pipeline release từ tag.
    - if: '$CI_COMMIT_TAG'

    - when: never
```

Thứ tự rule rất quan trọng. Rule `merge_request_event` phải được xét trước rule loại branch pipeline. Điều kiện loại pipeline có thêm `CI_PIPELINE_SOURCE == "push"` để chỉ bỏ branch pipeline do push; schedule, API hoặc trigger pipeline trên branch có MR vẫn được đánh giá theo rule riêng. `CI_OPEN_MERGE_REQUESTS` cho biết branch có MR liên quan; điều kiện `CI_COMMIT_BRANCH` giới hạn trường hợp branch pipeline.

Để GitLab tạo MR pipeline, cấu hình ở file `.gitlab-ci.yml` gốc phải có rule phù hợp với `CI_PIPELINE_SOURCE == "merge_request_event"`. Sau khi thêm workflow rules, hãy kiểm tra cả MR pipeline, branch push pipeline, tag pipeline và các nguồn khác mà project đang sử dụng.

## 7. Chọn rõ loại pipeline cho từng nguồn

`workflow:rules` quyết định pipeline có được tạo hay không; `job rules` quyết định job nào xuất hiện trong pipeline đã được tạo. Có thể định nghĩa nguồn được phép như sau:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && !$CI_OPEN_MERGE_REQUESTS'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - when: never
```

Ví dụ này cho phép MR pipeline, branch push không có MR, tag push, schedule và downstream multi-project pipeline. Nếu project dùng web/API/trigger pipeline, cần thêm nguồn tương ứng có chủ đích. Không thêm `when: always` rộng ở cuối vì có thể tạo pipeline cho các nguồn không dự kiến.

| `CI_PIPELINE_SOURCE` | Nguồn | Quyết định thường gặp |
|---|---|---|
| `push` | Push branch hoặc tag | Chọn branch/tag theo điều kiện cụ thể. |
| `merge_request_event` | Merge request pipeline hoặc merge train | Cho phép nếu MR pipeline là luồng kiểm tra chính. |
| `schedule` | Pipeline schedule | Chỉ cho job bảo trì/scan định kỳ cần thiết. |
| `web` | Người dùng chạy pipeline từ giao diện | Cho phép khi có nhu cầu vận hành rõ. |
| `api` | Pipelines API | Kiểm tra quyền caller và tham số. |
| `trigger` | Pipeline trigger token | Chỉ cho phép tích hợp đã định nghĩa. |
| `pipeline` | Multi-project downstream pipeline | Dùng khi project khác chủ động kích hoạt. |
| `parent_pipeline` | Child pipeline trong cùng project | Cho phép nếu có cấu hình parent-child. |

Không nên bỏ qua schedule, API hoặc downstream pipeline chỉ vì mục tiêu trước mắt là giảm pipeline trùng. Hãy xác định rõ nguồn nào hợp lệ với project.

## 8. Cẩn thận với `rules` ở cấp job

`workflow:rules` chỉ kiểm soát pipeline. Một pipeline hợp lệ vẫn có thể chứa job trùng lặp hoặc không cần thiết nếu job-level rules không nhất quán.

Ví dụ job chạy cho cả push và MR:

```yaml
unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/unit-test.sh
```

Nếu workflow đã loại branch pipeline khi có MR, job này chỉ chạy trong pipeline được chọn. Tuy nhiên, nếu một job khác dùng `when: always` hoặc rule rộng, job đó vẫn có thể xuất hiện ở nhiều loại pipeline mà nhóm không mong muốn.

Các nguyên tắc:

- Dùng `workflow:rules` làm chính sách tập trung cho nguồn pipeline.
- Dùng `rules` ở job để chọn đúng điều kiện thực thi theo source, ref, path hoặc biến.
- Các rule được xét từ trên xuống; GitLab dùng rule đầu tiên khớp.
- Tránh trộn `only/except` kiểu cũ với `rules` trong cùng pipeline nếu chưa hiểu rõ hành vi tương tác.
- Tránh rule cuối `when: always` nếu không muốn job chạy trên mọi nguồn pipeline.
- Dùng cùng một quy ước source cho các job lint/test/build để tránh mỗi job chọn một pipeline khác nhau.

## 9. Tránh tạo pipeline trùng từ API, webhook hoặc hệ thống ngoài

`workflow:rules` không thể bảo đảm một hệ thống ngoài chỉ gửi một yêu cầu tạo pipeline. Ví dụ, webhook có thể được retry sau timeout; một scheduler có thể gửi lại POST vì không nhận response dù GitLab đã tạo pipeline.

Thiết kế caller theo hướng idempotent:

1. Tạo một `correlation_id` duy nhất cho mỗi yêu cầu nghiệp vụ.
2. Lưu trạng thái request trước khi gọi GitLab.
3. Truyền correlation ID vào pipeline dưới dạng input/variable không nhạy cảm.
4. Khi nhận HTTP 201, lưu pipeline ID và URL.
5. Nếu request timeout, tra cứu request/correlation ID trước khi gửi POST lần nữa.
6. Dùng lock hoặc unique constraint ở hệ thống điều phối để không tạo hai pipeline cho cùng một request.
7. Khi retry là cần thiết, giới hạn số lần và dùng backoff.

Không giả định endpoint tạo pipeline tự cung cấp idempotency key cho mọi phiên bản. Nếu caller không nhận response, có thể pipeline đã được tạo; gửi lại POST ngay có thể tạo pipeline thứ hai.

Không deduplicate chỉ theo commit SHA trong mọi trường hợp. Cùng một commit có thể cần cả MR validation, release tag, schedule security scan hoặc downstream pipeline cho mục đích khác nhau. Khóa deduplication nên gồm các thuộc tính nghiệp vụ như project, ref, SHA, source, pipeline purpose và correlation ID.

## 10. Dùng `resource_group` để tránh deployment chạy đồng thời

`resource_group` giới hạn các job dùng cùng tên resource group chạy đồng thời trong cùng project. Ví dụ:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  script:
    - ./ci/deploy.sh staging

deploy_production:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy.sh production
```

Hai job deploy production từ các pipeline khác nhau sẽ được xếp hàng theo resource group thay vì chạy song song. Tuy nhiên, `resource_group` **không ngăn pipeline được tạo**, không gộp hai pipeline và không bảo đảm job mới nhất luôn chạy trước.

GitLab hỗ trợ các process mode cho thứ tự job trong resource group, ví dụ `unordered`, `oldest_first`, `newest_first` và `newest_ready_first`. Process mode được cấu hình ở resource group qua API, không phải bằng cách chỉ đặt `resource_group` trong YAML. Khi chọn `newest_first` hoặc `newest_ready_first`, deploy script cần idempotent và phải kiểm tra version/commit để job cũ không ghi đè trạng thái mới hơn.

Nếu deployment có nhiều nguồn ngoài GitLab, cần thêm lock hoặc concurrency control ở hệ thống đích; resource group chỉ điều phối job GitLab trong phạm vi được hỗ trợ.

## 11. Không để pipeline cũ deploy sau pipeline mới

Một trường hợp nguy hiểm là pipeline cũ có job deploy `interruptible: false`, vì vậy vẫn chạy khi commit mới được push. Nếu pipeline mới deploy trước hoặc sau đó, phiên bản cũ có thể ghi đè phiên bản mới.

Một số biện pháp:

- Chỉ deploy production từ protected tag/release, không deploy production tự động từ mọi branch push.
- Dùng `resource_group` để tuần tự hóa deploy cùng môi trường.
- Trước khi áp dụng release, kiểm tra ref/commit hiện tại vẫn là version được phép deploy.
- Dùng manifest/image digest bất biến và ghi nhận release sequence/version.
- Làm deploy script idempotent; từ chối deploy nếu release sequence cũ hơn phiên bản đang chạy.
- Nếu job bị hủy giữa chừng, có bước reconcile trạng thái ở lần chạy kế tiếp.

Ví dụ kiểm tra guard ở mức script (API endpoint và auth phụ thuộc instance):

```bash
CURRENT_SHA="$(./ci/get-deployed-source-sha.sh production)"
if ./ci/is-release-older.sh "$CI_COMMIT_SHA" "$CURRENT_SHA"; then
  echo "Refusing to deploy an older commit"
  exit 1
fi

./ci/deploy-by-digest.sh "$IMAGE_REF"
```

Script `is-release-older.sh` cần so sánh theo release sequence hoặc quan hệ commit đã định nghĩa; không thể so sánh SHA bằng thứ tự từ điển. Với branch đang thay đổi, có thể truy vấn commit hiện tại của branch qua GitLab API và xác nhận nó vẫn bằng `CI_COMMIT_SHA` ngay trước deploy. Đối với production, protected release tag và quy trình approval thường dễ kiểm soát hơn.

## 12. Ví dụ cấu hình tổng hợp

Ví dụ sau cho phép MR pipeline, chỉ giữ branch pipeline khi chưa có MR, tự hủy công việc kiểm tra lỗi thời và giữ deploy production trong quy trình release có kiểm soát:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
    on_job_failure: all
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never

stages:
  - verify
  - build
  - deploy

lint:
  stage: verify
  interruptible: true
  script:
    - ./ci/lint.sh

unit_tests:
  stage: verify
  interruptible: true
  script:
    - ./ci/unit-test.sh

build:
  stage: build
  interruptible: true
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

deploy_preview:
  stage: deploy
  interruptible: true
  resource_group: preview
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/deploy-preview.sh dist/

deploy_production:
  stage: deploy
  interruptible: false
  resource_group: production
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy-production.sh dist/
```

Đây là cấu hình minh họa. Trong project thật, cần kiểm tra:

- Root `.gitlab-ci.yml` có rule MR để tạo merge request pipeline.
- `on_new_commit: interruptible` phù hợp với phiên bản GitLab instance.
- Các job được đánh dấu interruptible không để lại side effect không thể phục hồi.
- `deploy_preview` có thể hủy an toàn hoặc có cleanup/reconcile.
- Production chỉ chạy trên protected tag và protected environment; job không thể ngắt không bị nhầm là cơ chế chống deploy cũ.
- Artifact được tạo bởi job build và được truyền đúng qua `needs` nếu cần; ví dụ có thể bổ sung `needs` theo DAG thực tế.
- `on_job_failure: all` không làm mất report/cleanup bắt buộc của project.

## 13. Kiểm thử hành vi cancel và duplicate trước khi áp dụng

Không nên chỉ đọc YAML rồi giả định GitLab sẽ tạo đúng một pipeline. Hãy thử các tình huống đại diện trên project test hoặc branch không có production side effect.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Push commit A, khi test đang chạy push tiếp commit B | Job interruptible của pipeline A bị hủy theo policy; pipeline B chạy. |
| Push commit B sau khi job non-interruptible đã bắt đầu với `conservative` | Pipeline A không bị tự hủy toàn bộ. |
| Push commit B với `on_new_commit: interruptible` | Job interruptible của A bị hủy; job non-interruptible tiếp tục. |
| Push lên branch đã có MR | Chỉ MR pipeline chạy nếu workflow được cấu hình như ví dụ. |
| Push lên branch chưa có MR | Branch pipeline chạy. |
| Push Git tag được bảo vệ | Tag pipeline chạy và có thể tạo release job. |
| Chạy schedule | Chỉ chạy nếu workflow cho phép nguồn `schedule`. |
| Webhook gửi lại cùng correlation ID | Caller tìm request đã xử lý và không tạo pipeline trùng. |
| Hai pipeline cùng deploy production | Resource group xếp hàng job; deploy script kiểm tra release version trước khi thay đổi. |
| Job bắt buộc thất bại | Các job còn lại bị hủy nếu `on_job_failure: all` áp dụng; report/cleanup được thiết kế phù hợp vẫn được lưu. |

Kiểm tra pipeline graph, job status, `CI_PIPELINE_SOURCE`, commit SHA, lý do canceled và deployment history. Đừng đánh giá thành công chỉ dựa vào số pipeline giảm; các MR pipeline, schedule scan hoặc release pipeline cần thiết vẫn phải tồn tại.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Pipeline cũ vẫn chạy sau push mới | Auto-cancel chưa bật, `on_new_commit: none` hoặc job không thể ngắt đã bắt đầu với conservative. | Kiểm tra project setting, workflow config và `interruptible`. |
| Job test bị hủy giữa chừng | Job bị đánh dấu interruptible và pipeline mới được tạo. | Chỉ dùng cho job có thể chạy lại; bảo đảm test environment được cleanup. |
| Deploy cũ vẫn tiếp tục sau commit mới | Deploy job `interruptible: false` không bị hủy. | Dùng protected release flow, resource group và guard kiểm tra release version. |
| Mỗi push tạo hai pipeline | Branch pipeline và MR pipeline cùng được phép. | Dùng `workflow:rules` với `CI_OPEN_MERGE_REQUESTS`. |
| MR pipeline không xuất hiện sau khi thêm workflow | Rule `merge_request_event` thiếu hoặc bị rule trước đó chặn. | Kiểm tra thứ tự workflow rules và root `.gitlab-ci.yml`. |
| Tag/schedule/API pipeline biến mất | Workflow chỉ cho phép branch/MR. | Thêm rule riêng cho nguồn hợp lệ. |
| Webhook retry tạo pipeline trùng | Caller gửi lại POST sau timeout mà không tra cứu request cũ. | Dùng correlation ID, lock và deduplication phía caller. |
| Resource group vẫn tạo nhiều pipeline | Resource group chỉ tuần tự hóa job, không chặn pipeline creation. | Kết hợp workflow rules hoặc caller-side idempotency. |
| Job cleanup không chạy sau lỗi | `on_job_failure: all` hủy các job còn lại. | Thiết kế cleanup riêng và xác minh hành vi phiên bản GitLab; dùng cơ chế cleanup bên ngoài nếu cần. |

## 15. Ghi nhớ

Hủy pipeline lỗi thời và tránh pipeline trùng cần hai lớp cấu hình. `workflow:auto_cancel:on_new_commit` cùng `interruptible` dừng những job cũ có thể chạy lại an toàn; `workflow:rules` chọn một loại pipeline phù hợp, thường ưu tiên MR pipeline khi branch đã có merge request và bỏ branch pipeline trùng. Với request từ API/webhook, dùng correlation ID và idempotency ở caller vì POST retry có thể tạo pipeline thứ hai. `resource_group` giúp tuần tự hóa deployment nhưng không ngăn pipeline được tạo. Các job có side effect như publish, migration và deploy production cần quy tắc riêng, kiểm tra release version và cơ chế phục hồi để commit cũ không ghi đè phiên bản mới.
