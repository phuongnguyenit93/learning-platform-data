# `workflow:rules` quyết định có tạo pipeline hay không

Trong GitLab CI/CD, một sự kiện như push commit, tạo merge request hoặc đến giờ chạy lịch có thể yêu cầu GitLab tạo pipeline. Từ khóa cấp cao `workflow` trong file `.gitlab-ci.yml` cho phép kiểm soát những sự kiện nào được phép tạo pipeline. Phần `workflow: rules` đánh giá ngữ cảnh của sự kiện và quyết định pipeline có được tạo hay không.

Đây là lớp quyết định ở cấp toàn pipeline. Nó giúp nhóm giới hạn pipeline theo branch, tag, merge request hoặc nguồn kích hoạt; tránh chạy pipeline không cần thiết; và tránh tạo đồng thời branch pipeline cùng merge request pipeline cho một thay đổi. Để cấu hình chính xác, cần hiểu `CI_PIPELINE_SOURCE`, thứ tự đánh giá rule và sự khác nhau giữa điều kiện tạo pipeline với điều kiện đưa một job vào pipeline.

## 1. `workflow` nằm ở đâu trong cấu hình?

`workflow` là từ khóa cấp cao nhất của `.gitlab-ci.yml`, cùng cấp với `stages`, `variables` và các định nghĩa job. Cấu hình thường dùng `workflow: rules`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

Ví dụ này cho phép pipeline khi sự kiện là merge request hoặc khi có push lên branch mặc định. Các trường hợp còn lại không tạo pipeline do rule cuối có `when: never`.

`workflow:rules` được đánh giá trước khi GitLab tạo pipeline và trước khi đánh giá `rules` của từng job. Nếu workflow từ chối sự kiện, GitLab không tạo pipeline cho sự kiện đó; các job không có cơ hội chạy. Nếu workflow cho phép tạo pipeline, GitLab tiếp tục đánh giá các job và xác định job nào được đưa vào pipeline.

```mermaid
flowchart TD
    A["Sự kiện: push, merge request, schedule..."] --> B["GitLab xác định ngữ cảnh và biến pipeline"]
    B --> C["Đánh giá workflow:rules từ trên xuống"]
    C -->|Không có rule phù hợp hoặc when: never| D["Không tạo pipeline"]
    C -->|Rule đầu tiên phù hợp cho phép| E["Tạo pipeline"]
    E --> F["Đánh giá rules của từng job"]
    F --> G["Lập lịch các job được chọn"]
```

## 2. Cách GitLab đánh giá `workflow:rules`

GitLab đọc các rule theo thứ tự từ trên xuống. **Rule đầu tiên khớp sẽ quyết định kết quả**; GitLab không tiếp tục xét các rule bên dưới sau khi đã tìm thấy một rule phù hợp.

| Thành phần | Ý nghĩa |
|---|---|
| `if` | Điều kiện biểu thức, thường kiểm tra biến predefined như nguồn pipeline, branch hoặc tag. |
| `when: always` | Cho phép tạo pipeline khi rule này khớp. Đây là hành vi mặc định của rule workflow nếu không ghi `when`. |
| `when: never` | Không tạo pipeline khi rule này khớp. |
| `variables` | Đặt biến mặc định cho pipeline khi rule khớp; job có thể ghi đè biến cùng tên ở cấp job. |

Ví dụ:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
      when: always
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
```

Thứ tự có ý nghĩa rõ ràng: tag được xét trước; tiếp theo là branch mặc định; mọi trường hợp còn lại bị từ chối. Nếu đảo thứ tự hoặc thêm một rule rộng ở đầu danh sách, rule rộng đó có thể khớp trước và làm các rule cụ thể phía dưới không bao giờ được xét.

Nếu không có rule nào khớp, GitLab không tạo pipeline. Vì vậy, khi muốn có chính sách allowlist rõ ràng, nên kết thúc bằng `- when: never`. Nếu muốn cho phép các sự kiện khác, cần có rule phù hợp trước rule cuối.

Ở cấp `workflow:rules`, các giá trị `when` được hỗ trợ là `always` và `never`. Những giá trị như `manual` hoặc `on_failure` thuộc cách điều khiển job, không dùng để quyết định tạo pipeline.

## 3. Nhận biết nguồn tạo pipeline bằng `CI_PIPELINE_SOURCE`

Biến predefined `CI_PIPELINE_SOURCE` cho biết pipeline được khởi tạo từ đâu. Đây thường là biến đầu tiên cần kiểm tra khi viết `workflow:rules`.

| Giá trị `CI_PIPELINE_SOURCE` | Nguồn kích hoạt | Ví dụ |
|---|---|---|
| `push` | Push commit lên branch hoặc tag. | Developer push một commit lên `feature/login` hoặc tạo tag `v1.2.0`. |
| `merge_request_event` | Sự kiện merge request. | Tạo hoặc cập nhật merge request và chạy merge request pipeline. |
| `schedule` | Lịch chạy pipeline. | Pipeline chạy mỗi đêm để kiểm tra dependency. |
| `web` | Người dùng chạy pipeline từ giao diện GitLab. | Chọn Run pipeline trong trang CI/CD. |
| `api` | Gọi Pipelines API. | Hệ thống bên ngoài yêu cầu tạo pipeline qua API. |
| `trigger` | Trigger token. | Một hệ thống khác gọi pipeline bằng trigger token. |
| `pipeline` | Multi-project downstream pipeline. | Pipeline của project khác kích hoạt pipeline trong project này. |
| `parent_pipeline` | Child pipeline. | Một job trigger tạo child pipeline trong cùng project. |
| `external_pull_request_event` | Sự kiện external pull request được tích hợp. | Pull request từ một nền tảng bên ngoài GitLab. |

Một số nguồn khác có thể xuất hiện trong các luồng đặc thù. Khi cần kiểm soát một loại pipeline, hãy xác nhận giá trị `CI_PIPELINE_SOURCE` thực tế trong ngữ cảnh GitLab đang sử dụng.

`push` bao gồm cả push branch và push tag. Có thể phân biệt hai trường hợp bằng các biến bổ sung:

- `CI_COMMIT_BRANCH` có giá trị trong branch pipeline; biến này không được đặt trong merge request pipeline.
- `CI_COMMIT_TAG` có giá trị trong tag pipeline.
- `CI_DEFAULT_BRANCH` cho biết tên branch mặc định của project.
- `CI_MERGE_REQUEST_IID` và các biến `CI_MERGE_REQUEST_*` cung cấp thông tin merge request trong ngữ cảnh MR pipeline.
- `CI_OPEN_MERGE_REQUESTS` cho biết các merge request đang mở liên quan đến branch trong những ngữ cảnh branch pipeline được hỗ trợ.

Ví dụ chỉ cho phép pipeline từ push branch mặc định:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

Ví dụ chỉ cho phép pipeline từ lịch chạy:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
```

## 4. Viết biểu thức điều kiện trong `if`

Biểu thức `if` so sánh biến và giá trị để xác định rule có khớp hay không. Các toán tử thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `==` | Bằng nhau. | `$CI_PIPELINE_SOURCE == "push"` |
| `!=` | Khác nhau. | `$CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH` |
| `&&` | Và logic. | `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` |
| `||` | Hoặc logic. | `$CI_COMMIT_TAG || $CI_COMMIT_BRANCH` |
| `=~` | Khớp biểu thức chính quy. | `$CI_COMMIT_BRANCH =~ /^release\/.+/` |
| `!~` | Không khớp biểu thức chính quy. | `$CI_COMMIT_BRANCH !~ /^draft\/.+/` |

Có thể kết hợp điều kiện bằng ngoặc để làm rõ thứ tự đánh giá:

```yaml
workflow:
  rules:
    - if: '($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH) || $CI_COMMIT_TAG'
    - when: never
```

Trong YAML, nên đặt biểu thức `if` trong dấu nháy để tránh ký tự như `:`, `#`, `&` hoặc các ký tự điều khiển bị parser hiểu theo cú pháp YAML. Các dấu nháy kép bên trong biểu thức vẫn có thể dùng để bao chuỗi so sánh.

Không phải mọi biến đều có sẵn ở thời điểm workflow được đánh giá. `workflow:rules` chạy trước khi job được lập lịch, nên không thể dựa vào biến chỉ tồn tại trong job như `CI_JOB_ID`, `CI_JOB_STATUS` hoặc biến được tạo bên trong `script`. Hãy sử dụng biến pre-pipeline hoặc pipeline phù hợp với ngữ cảnh.

## 5. Ví dụ: cho phép branch, tag và merge request

Một chính sách phổ biến là chạy pipeline cho:

- Merge request để kiểm tra thay đổi trước khi merge.
- Push lên branch để kiểm tra quá trình phát triển.
- Push tag để chuẩn bị phát hành.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Rule đầu tiên cho phép MR pipeline. Rule thứ hai cho phép tag pipeline. Rule thứ ba cho phép branch pipeline. Các nguồn như schedule, web, API hoặc trigger token bị từ chối vì không có rule nào khớp.

Nếu project cũng cần pipeline theo lịch hoặc do người dùng chủ động chạy, hãy thêm rule riêng trước `when: never`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
```

Danh sách allowlist nên phản ánh chính sách vận hành thật của project. Không nên thêm mọi nguồn chỉ vì muốn pipeline “luôn chạy”, bởi các nguồn khác nhau có thể có mục đích, quyền và dữ liệu đầu vào khác nhau.

## 6. Tránh tạo đồng thời branch pipeline và merge request pipeline

Khi một branch có merge request đang mở, một lần push có thể làm GitLab tạo cả branch pipeline lẫn merge request pipeline nếu cấu hình cho phép cả hai. Điều này gây chạy kiểm thử trùng lặp, tiêu tốn runner và làm kết quả khó theo dõi.

Có thể ưu tiên MR pipeline khi branch đã có merge request mở, đồng thời vẫn cho phép branch pipeline khi chưa có MR:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Thứ tự rule rất quan trọng:

1. MR pipeline được cho phép trước.
2. Tag pipeline được cho phép riêng.
3. Branch push có merge request mở bị từ chối, tránh tạo branch pipeline trùng với MR pipeline.
4. Branch push không có MR được cho phép.
5. Các nguồn khác bị từ chối.

Điều kiện `CI_PIPELINE_SOURCE == "push"` trong rule từ chối giúp giới hạn tác động vào push pipeline. Nếu một schedule, API hoặc trigger pipeline chạy trên branch có MR mở, các nguồn đó không bị rule này từ chối và vẫn được xét theo các rule cho phép tương ứng nếu có.

Để mô hình này hoạt động như mong muốn, project cần có cấu hình job phù hợp với merge request pipeline. `workflow:rules` chỉ cho phép hoặc từ chối pipeline ở cấp tổng thể; các job cần được cấu hình để xuất hiện trong MR pipeline khi `CI_PIPELINE_SOURCE == "merge_request_event"`.

## 7. Phân biệt `workflow:rules` với `rules` của job

Hai loại rule có cú pháp gần giống nhau nhưng trả lời hai câu hỏi khác nhau:

| Tiêu chí | `workflow:rules` | `job.rules` |
|---|---|---|
| Phạm vi | Toàn pipeline. | Một job cụ thể. |
| Thời điểm | Trước khi pipeline được tạo. | Sau khi workflow cho phép pipeline, khi GitLab xác định các job. |
| Câu hỏi | Sự kiện này có được tạo pipeline không? | Job này có xuất hiện và chạy trong pipeline không? |
| `when` | `always` hoặc `never`. | Có thể dùng các hành vi job như `on_success`, `on_failure`, `always`, `manual` và `delayed` theo hỗ trợ của job. |
| Không có rule phù hợp | Pipeline không được tạo. | Job không được đưa vào pipeline. |

Ví dụ kết hợp hai cấp:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - deploy

unit_tests:
  stage: verify
  script:
    - npm test

deploy_production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  script:
    - ./ci/deploy-production.sh
```

Workflow cho phép tạo pipeline từ MR hoặc branch push. Sau đó, `unit_tests` xuất hiện theo cấu hình mặc định của job; `deploy_production` chỉ xuất hiện như job manual trên branch mặc định. Pipeline có thể tồn tại mà không có job triển khai nếu điều kiện job không khớp.

## 8. Một số giới hạn và lỗi thường gặp

### Rule rộng đặt trước rule cụ thể

Ví dụ sau khiến rule thứ hai không có tác dụng với branch pipeline:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

Rule đầu đã khớp với mọi branch pipeline, nên rule dành riêng cho branch mặc định không bao giờ được xét. Hãy đặt điều kiện cụ thể trước điều kiện rộng.

### Dùng sai biến cho ngữ cảnh

`CI_COMMIT_BRANCH` không được đặt trong MR pipeline. Nếu muốn nhận diện MR, hãy dùng `CI_PIPELINE_SOURCE == "merge_request_event"` hoặc các biến `CI_MERGE_REQUEST_*` thích hợp.

### Cho rằng `workflow` quyết định job nào chạy

Workflow chỉ quyết định pipeline có được tạo. Muốn một job chỉ chạy trên tag hoặc branch cụ thể, hãy dùng `rules` trong chính job đó.

### Quên các nguồn pipeline không nằm trong allowlist

Một cấu hình chỉ cho phép `push` sẽ chặn schedule, Run pipeline từ giao diện, API và trigger token. Khi một pipeline “không chạy”, hãy kiểm tra nguồn kích hoạt và rule cuối cùng có thể đang từ chối nó.

### Dùng biến chỉ có trong job

Không dùng biến như `CI_JOB_ID` hoặc biến do script tạo trong `workflow:rules`, vì chúng chưa tồn tại ở thời điểm quyết định tạo pipeline.

### Không kiểm tra merge request pipeline

Cho phép `merge_request_event` ở workflow chưa đủ để bảo đảm mọi job mong muốn xuất hiện trong MR pipeline. Hãy kiểm tra cấu hình `rules` của job và xác nhận project đang chạy đúng loại pipeline.

## 9. Cách kiểm tra khi pipeline không được tạo

Khi push hoặc tạo merge request nhưng không thấy pipeline, hãy kiểm tra theo thứ tự:

1. Xác định sự kiện thực tế: push branch, push tag, MR, schedule, web, API hay trigger.
2. Kiểm tra giá trị `CI_PIPELINE_SOURCE` và các biến ngữ cảnh như `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_DEFAULT_BRANCH` hoặc `CI_OPEN_MERGE_REQUESTS`.
3. Đọc `workflow:rules` từ trên xuống và tìm rule đầu tiên khớp.
4. Kiểm tra rule khớp có `when: never` hay không.
5. Nếu không có rule nào khớp, xác nhận rule cuối có đang từ chối sự kiện đó không.
6. Nếu pipeline đã được tạo nhưng thiếu job, chuyển sang kiểm tra `rules` của job tương ứng.
7. Dùng CI Lint trong GitLab để kiểm tra cú pháp và xem cấu hình đã được mở rộng từ các file include.

CI Lint giúp phát hiện lỗi cú pháp và lỗi cấu hình, nhưng không thay thế việc kiểm tra ngữ cảnh thực tế của từng nguồn pipeline. Một biểu thức có thể hợp lệ về cú pháp nhưng không bao giờ khớp với sự kiện mà nhóm dự định cho phép.

## 10. Ghi nhớ

`workflow:rules` là cổng quyết định ở cấp pipeline: GitLab đánh giá rule từ trên xuống và dùng rule đầu tiên khớp để quyết định tạo hoặc từ chối pipeline. Hãy dùng `CI_PIPELINE_SOURCE` cùng các biến branch, tag và merge request để mô tả rõ nguồn được phép; đặt rule cụ thể trước rule rộng; và thêm `when: never` cuối danh sách khi dùng allowlist. Sau khi pipeline được tạo, `rules` của từng job tiếp tục quyết định job nào xuất hiện. Phân biệt hai cấp này giúp kiểm soát chi phí chạy CI, tránh pipeline trùng lặp và giữ luồng kiểm thử, build, phát hành đúng với chính sách của project.
