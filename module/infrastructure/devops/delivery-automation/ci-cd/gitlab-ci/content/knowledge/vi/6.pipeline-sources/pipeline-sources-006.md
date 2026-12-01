# Biến `CI_PIPELINE_SOURCE` và cách dùng trong điều kiện

GitLab có thể tạo pipeline từ nhiều sự kiện: push mã nguồn, tạo merge request, lịch chạy định kỳ, thao tác thủ công trên giao diện hoặc lời gọi API. Mỗi nguồn tạo pipeline có mục đích và ngữ cảnh khác nhau. Biến predefined `CI_PIPELINE_SOURCE` cho biết pipeline hiện tại được khởi tạo từ nguồn nào, nhờ đó cấu hình `.gitlab-ci.yml` có thể chọn đúng công việc cho từng tình huống.

Trong module GitLab CI/CD, việc hiểu nguồn pipeline giúp tổ chức kiểm thử, kiểm tra bảo mật, phát hành và các tác vụ định kỳ phù hợp với từng sự kiện. Bài học này giải thích các giá trị thường gặp của biến, cách sử dụng trong `rules` và `workflow:rules`, cũng như cách tránh tạo pipeline trùng lặp.

## 1. `CI_PIPELINE_SOURCE` là gì?

`CI_PIPELINE_SOURCE` là biến predefined do GitLab cung cấp cho pipeline. Giá trị của nó là một chuỗi mô tả sự kiện hoặc cơ chế đã tạo pipeline. Ví dụ:

- `push`: pipeline được tạo bởi thao tác push lên branch hoặc tag.
- `merge_request_event`: pipeline được tạo cho sự kiện merge request.
- `schedule`: pipeline được tạo bởi lịch chạy đã cấu hình.
- `web`: pipeline được khởi chạy từ trang **Build > Pipelines** bằng thao tác chạy pipeline trên giao diện.
- `api`: pipeline được tạo thông qua Pipelines API.
- `trigger`: pipeline được khởi chạy bằng trigger token.

GitLab cũng hỗ trợ các nguồn khác tùy tính năng và phiên bản, chẳng hạn `parent_pipeline` cho child pipeline, `pipeline` cho multi-project pipeline, `chat` cho ChatOps, `webide` cho thao tác từ Web IDE, `external_pull_request_event` cho external pull request và các nguồn liên quan đến bảo mật. Khi cần dùng một giá trị ít phổ biến, hãy đối chiếu tài liệu của phiên bản GitLab đang chạy.

Một số nguồn thường gặp và cách nhận diện:

| Giá trị `CI_PIPELINE_SOURCE` | Sự kiện tạo pipeline | Tình huống sử dụng thường gặp |
| --- | --- | --- |
| `push` | Push branch hoặc tag | Kiểm tra mã nguồn sau khi có commit mới. |
| `merge_request_event` | Sự kiện merge request | Chạy kiểm thử và review trước khi merge. |
| `schedule` | Lịch pipeline | Quét định kỳ, đồng bộ dữ liệu hoặc kiểm tra ban đêm. |
| `web` | Người dùng chạy pipeline trên giao diện GitLab | Chạy tác vụ theo yêu cầu hoặc thử nghiệm thủ công. |
| `api` | Pipelines API | Tích hợp pipeline với hệ thống bên ngoài. |
| `trigger` | Trigger token | Khởi chạy pipeline từ webhook hoặc hệ thống tự động hóa khác. |
| `parent_pipeline` | Child pipeline | Chạy cấu hình pipeline con được gọi từ pipeline cha. |
| `pipeline` | Multi-project pipeline | Một dự án kích hoạt pipeline ở dự án khác. |
| `chat` | ChatOps | Khởi chạy công việc qua lệnh chat được tích hợp. |
| `webide` | Thao tác từ Web IDE | Chạy pipeline gắn với quy trình Web IDE. |

`CI_PIPELINE_SOURCE` mô tả nguồn tạo pipeline, không phải tên branch, tag hoặc trạng thái của job. Ví dụ, pipeline do push lên tag vẫn có source là `push`; để phân biệt tag với branch, cần kiểm tra thêm `CI_COMMIT_TAG` và `CI_COMMIT_BRANCH`.

## 2. Dùng biến trong `rules:if`

`rules` cho phép quyết định một job có được thêm vào pipeline hay không và có thể đặt thuộc tính như `when` hoặc `allow_failure`. Mỗi rule được đánh giá theo thứ tự từ trên xuống; GitLab dùng rule đầu tiên khớp. Nếu không có rule nào khớp, job không được thêm vào pipeline khi job được cấu hình bằng `rules`.

Ví dụ chỉ chạy kiểm tra merge request:

```yaml
review-check:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run merge request checks"
```

Job `review-check` chỉ được tạo trong pipeline có source `merge_request_event`. Pipeline push thông thường sẽ không có job này. Biểu thức trong `if` được GitLab đánh giá khi tạo pipeline; nó không phải lệnh shell chạy bên trong Runner.

Có thể kết hợp source với các biến predefined khác để giới hạn điều kiện:

```yaml
branch-build:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - echo "Build branch commit"

tag-release:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - echo "Prepare tag release"
```

Hai job đều kiểm tra source là `push`, sau đó phân biệt branch và tag bằng biến tương ứng. `CI_COMMIT_BRANCH` có giá trị trong pipeline branch; `CI_COMMIT_TAG` có giá trị trong pipeline tag. Không nên dựa vào `CI_COMMIT_BRANCH` để nhận diện tag pipeline.

Một rule có thể kết hợp nhiều điều kiện bằng `&&` (AND) hoặc `||` (OR). Ví dụ sau chỉ chạy kiểm thử tích hợp trong pipeline schedule hoặc pipeline web, nhưng chỉ khi biến `RUN_INTEGRATION` được đặt thành `true`:

```yaml
integration-tests:
  stage: test
  rules:
    - if: '($CI_PIPELINE_SOURCE == "schedule" || $CI_PIPELINE_SOURCE == "web") && $RUN_INTEGRATION == "true"'
  script:
    - echo "Run integration tests"
```

Hãy dùng dấu nháy quanh biểu thức YAML để tránh việc ký tự đặc biệt làm thay đổi cách YAML phân tích chuỗi. Giá trị của biến được so sánh phải đúng với giá trị thực tế; ví dụ `true`, `True` và `1` là những chuỗi khác nhau.

## 3. Phân biệt `workflow:rules` và job `rules`

`workflow:rules` quyết định pipeline có được tạo hay không. `rules` ở bên trong một job quyết định job đó có được thêm vào một pipeline đã được phép tạo hay không. Hai cấp này giải quyết hai câu hỏi khác nhau:

- `workflow:rules`: Có tạo pipeline cho sự kiện hiện tại không?
- Job `rules`: Nếu pipeline được tạo, job này có xuất hiện trong pipeline không?

Ví dụ, cấu hình dưới đây chỉ cho phép tạo pipeline cho push branch, push tag, merge request và schedule:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - test

quick-check:
  stage: test
  script:
    - echo "Run basic checks"
```

Rule cuối `when: never` loại các nguồn không được liệt kê. Nếu muốn cho phép pipeline tạo từ API, giao diện hoặc trigger token, cần bổ sung các điều kiện tương ứng trước rule cuối.

Trong thực tế, không nhất thiết phải lọc tất cả nguồn ở cấp workflow. Hãy chỉ đặt `workflow:rules` khi muốn kiểm soát tập pipeline được phép tồn tại; dùng job `rules` khi chỉ muốn thay đổi tập công việc theo từng nguồn.

## 4. Tránh pipeline branch và merge request bị trùng

Khi một branch có merge request đang mở, một lần push có thể tạo branch pipeline và merge request pipeline nếu cấu hình cho phép cả hai. Điều này đôi khi làm cùng một bộ kiểm thử chạy hai lần, tiêu tốn Runner và gây khó hiểu khi xem kết quả.

Một cách phổ biến là ưu tiên merge request pipeline và bỏ branch pipeline được tạo bởi push khi branch đó đã có merge request mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

Thứ tự rule có ý nghĩa:

1. Pipeline merge request được cho phép.
2. Pipeline push branch bị loại nếu branch đang có merge request mở.
3. Pipeline push branch không có merge request được cho phép.
4. Pipeline push tag được cho phép.
5. Những nguồn khác bị loại bởi rule cuối.

Nếu dự án cần schedule, API hoặc trigger pipeline, hãy thêm rule tương ứng trước `when: never`. Ví dụ trên là một chính sách cụ thể, không phải cấu hình bắt buộc cho mọi repository. Dự án có thể cần giữ cả branch pipeline lẫn merge request pipeline vì mục đích kiểm tra khác nhau.

## 5. Ví dụ chọn job theo nguồn pipeline

Một repository có thể dùng cùng file `.gitlab-ci.yml` cho nhiều luồng công việc. Ví dụ sau chạy lint trên push và merge request, chạy kiểm thử bảo mật trong merge request, chạy tác vụ định kỳ theo schedule và cung cấp job đóng gói thủ công từ giao diện:

```yaml
stages:
  - verify
  - package

lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run lint"

security-scan:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

nightly-check:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Run scheduled checks"

manual-package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
      when: manual
  script:
    - echo "Create package on demand"
```

`manual-package` trong ví dụ chỉ được thêm vào pipeline có source `web`. Điều này khác với `when: manual`: `web` là nguồn tạo pipeline từ giao diện, còn `when: manual` là cách cấu hình một job để người dùng bấm chạy thủ công sau khi pipeline đã được tạo. Một job có thể xuất hiện trong pipeline push nhưng mang `when: manual`; khi đó source vẫn là `push`.

## 6. Phân biệt các nguồn dễ nhầm lẫn

Một số giá trị có tên gần nhau nhưng đại diện cho cơ chế khác nhau:

| Giá trị | Ý nghĩa | Điểm cần phân biệt |
| --- | --- | --- |
| `web` | Người dùng chạy pipeline từ giao diện GitLab | Không đồng nghĩa với job `when: manual`. |
| `trigger` | Pipeline chạy bằng trigger token | Khác với gọi Pipelines API. |
| `api` | Pipeline được tạo qua API | Khác với trigger token và thao tác trên giao diện. |
| `pipeline` | Multi-project pipeline được kích hoạt từ dự án khác | Không phải child pipeline trong cùng dự án. |
| `parent_pipeline` | Child pipeline được kích hoạt từ pipeline cha | Thường dùng để lọc job trong cấu hình pipeline con. |
| `push` | Push branch hoặc tag | Dùng thêm `CI_COMMIT_BRANCH` hoặc `CI_COMMIT_TAG` để phân biệt. |
| `merge_request_event` | Pipeline gắn với sự kiện merge request | Có ngữ cảnh merge request riêng; không suy ra chỉ từ tên branch. |

Ví dụ, trong child pipeline, điều kiện kiểm tra `CI_PIPELINE_SOURCE == "parent_pipeline"` thường phù hợp để chọn công việc của pipeline con. Trong multi-project pipeline, source ở dự án được kích hoạt là `pipeline`. Không nên dùng nhầm `trigger` cho cả hai trường hợp.

## 7. Quan sát giá trị source khi debug

Khi chưa chắc pipeline được tạo từ nguồn nào, có thể thêm một job chẩn đoán tạm thời để in các biến không nhạy cảm:

```yaml
show-pipeline-context:
  stage: test
  script:
    - echo "CI_PIPELINE_SOURCE=$CI_PIPELINE_SOURCE"
    - echo "CI_COMMIT_BRANCH=$CI_COMMIT_BRANCH"
    - echo "CI_COMMIT_TAG=$CI_COMMIT_TAG"
    - echo "CI_PIPELINE_ID=$CI_PIPELINE_ID"
```

Mở job log để xem giá trị được GitLab cung cấp. Không in access token, password hoặc các biến bí mật trong log. Sau khi xác nhận nguồn, có thể xóa job chẩn đoán hoặc giữ lại nếu nó có ích cho việc hỗ trợ pipeline.

Khi job không xuất hiện, kiểm tra theo thứ tự:

1. Pipeline có được tạo không? Nếu không, kiểm tra `workflow:rules`.
2. Giá trị `CI_PIPELINE_SOURCE` có khớp biểu thức `if` không?
3. Rule nào khớp đầu tiên? Các rule phía sau sẽ không được xét sau khi đã có kết quả khớp.
4. Các biến bổ sung như `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG` hoặc biến tùy chỉnh có giá trị như dự kiến không?
5. Có `when: never` hoặc rule khác loại trừ job không?
6. Nếu pipeline được nạp từ nhiều file qua `include`, kiểm tra cấu hình hợp nhất và điều kiện áp dụng cho từng nguồn.

CI Lint hỗ trợ kiểm tra cú pháp và mô phỏng một số ngữ cảnh pipeline. Hãy kết hợp lint với việc tạo pipeline thực tế từ những nguồn đại diện như push, merge request, schedule và web để xác nhận kết quả.

## 8. Thực hành

Tạo một pipeline có job `lint` chạy cho cả push và merge request, job `security-scan` chỉ chạy cho merge request và job `nightly-check` chỉ chạy cho schedule. Tạo lịch pipeline trong GitLab để quan sát source `schedule`; tạo một merge request để kiểm tra source `merge_request_event`; push commit để kiểm tra source `push`.

Tiếp theo, thêm `workflow:rules` để chỉ cho phép push branch, push tag, merge request và schedule. Thử chạy pipeline từ giao diện và quan sát rằng source `web` bị loại khi chưa được cho phép. Bổ sung rule cho `web`, sau đó chạy lại để xác nhận pipeline xuất hiện.

Cuối cùng, mở merge request từ một branch, push thêm commit và quan sát số pipeline được tạo. Thêm quy tắc bỏ branch pipeline khi có merge request đang mở, rồi so sánh kết quả. Ghi lại vì sao `CI_PIPELINE_SOURCE` phải kết hợp với `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG` và `CI_OPEN_MERGE_REQUESTS` để thể hiện đúng chính sách của repository.
