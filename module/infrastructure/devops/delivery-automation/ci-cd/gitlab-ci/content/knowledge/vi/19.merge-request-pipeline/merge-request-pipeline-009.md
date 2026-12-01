# Xử lý cập nhật nhánh đích, pipeline cũ và trạng thái không còn phù hợp

## Mục tiêu

Sau bài này, bạn có thể xác định một merge request pipeline đang kiểm tra commit nào và trạng thái đó còn phù hợp với thay đổi hiện tại hay không. Bạn sẽ biết điều gì xảy ra khi source branch hoặc target branch thay đổi, cách tạo lại kết quả kiểm tra trên nội dung mới nhất và cách dùng merged results pipelines hoặc merge trains để giảm rủi ro tích hợp.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Merge request là một đối tượng thay đổi theo thời gian: commit mới có thể được push lên source branch, target branch có thể nhận commit từ merge request khác và cấu hình pipeline cũng có thể thay đổi. Một pipeline từng thành công chỉ chứng minh nội dung mà pipeline đó đã chạy; cần xác nhận nó vẫn tương ứng với trạng thái merge request hiện tại.

## Vì sao trạng thái pipeline cũ có thể không còn phù hợp?

Pipeline gắn với một revision và một ngữ cảnh cụ thể. Khi source branch hoặc target branch thay đổi, nội dung cần kiểm tra có thể khác với nội dung đã được pipeline trước đó xác nhận.

Ví dụ:

1. Merge request `feature/search` được mở từ source branch vào `main`.
2. Pipeline chạy trên commit `A` của source branch và thành công.
3. Developer push commit `B` lên `feature/search`, sửa tiếp logic tìm kiếm.
4. Pipeline của commit `A` vẫn là một bản ghi thành công trong lịch sử, nhưng nó chưa kiểm tra commit `B`.

Tương tự, nếu `main` nhận commit mới từ một merge request khác, kết quả kiểm thử chỉ chạy trên source branch cũ không chứng minh rằng source branch hiện tại kết hợp an toàn với `main` mới.

Vì vậy, khi đọc trạng thái pipeline, luôn đối chiếu:

- Pipeline thuộc merge request nào.
- Commit SHA mà pipeline đã kiểm tra.
- Source branch hiện tại đang ở commit nào.
- Target branch đã thay đổi kể từ lúc pipeline chạy hay chưa.
- Pipeline là detached MR pipeline, merged results pipeline hay merge train pipeline.
- Các required jobs có thực sự chạy và thành công trong pipeline tương ứng với trạng thái hiện tại không.

## Detached merge request pipeline kiểm tra điều gì?

Merge request pipeline thông thường, còn gọi là detached merge request pipeline, chạy trên nội dung của source branch. Nó kiểm tra thay đổi trong merge request theo ngữ cảnh source branch và không tự tạo một commit kết hợp source branch với phiên bản mới nhất của target branch.

Ví dụ, source branch `feature/search` có commit `A`, target branch `main` có commit `M1`. Detached pipeline kiểm tra source branch tại `A`. Nếu `main` tiến lên `M2`, pipeline cũ vẫn chỉ kiểm tra `A`; nó không tự biến thành kết quả kiểm tra của `A` kết hợp với `M2`.

```mermaid
flowchart TD
    A[Source branch: commit A] --> B[Detached MR pipeline]
    C[Target branch: commit M1] --> B
    B --> D[Kiểm tra source branch]
    C --> E[Target branch tiến lên M2]
    D --> F[Pipeline cũ vẫn gắn với commit A]
    E --> G[Cần kiểm tra lại trạng thái tích hợp]
```

Detached pipeline hữu ích để kiểm tra thay đổi do contributor đề xuất. Tuy nhiên, nếu target branch thay đổi, cần có một cơ chế kiểm tra kết quả tích hợp mới nhất trước khi merge.

## Điều gì xảy ra khi source branch thay đổi?

Khi developer push commit mới lên source branch, GitLab có thể tạo pipeline mới theo cấu hình merge request. Pipeline mới gắn với commit mới và là kết quả cần xem xét cho nội dung vừa cập nhật.

Pipeline của commit cũ vẫn có thể tồn tại trong lịch sử. Nó có giá trị truy vết nhưng không chứng minh commit mới đã qua kiểm tra. Nếu pipeline cũ vẫn đang chạy, nó cũng có thể tiếp tục tiêu tốn runner cho một revision đã bị thay thế.

Quy trình xử lý khi source branch được cập nhật:

1. Xác nhận push đã hoàn tất và source branch trỏ tới commit mới.
2. Xác nhận GitLab tạo pipeline cho merge request sau lần push đó.
3. Kiểm tra commit SHA của pipeline mới khớp với source revision mong muốn.
4. Kiểm tra tất cả required jobs đã chạy, không bị skipped hoặc đánh dấu optional ngoài ý muốn.
5. Chỉ dùng kết quả của pipeline mới khi đánh giá merge request hiện tại.

Nếu không thấy pipeline mới, kiểm tra `workflow:rules`, `rules` của job, trạng thái pipeline creation và quyền runner. Đừng lấy trạng thái xanh của pipeline cũ làm bằng chứng thay cho pipeline của commit mới.

### Tránh pipeline trùng khi branch có merge request

Một lần push có thể tạo branch pipeline và merge request pipeline nếu `workflow:rules` không kiểm soát nguồn. Điều này làm tăng tải runner và gây khó hiểu khi hai pipeline có tập job hoặc ngữ cảnh khác nhau.

Mẫu sau ưu tiên tạo MR pipeline khi branch có merge request mở và tránh branch push pipeline trùng cho cùng branch:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test

unit_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - npm test
```

Đây là một mẫu phổ biến cho branch và merge request pipeline. Nếu project cần pipeline schedule, tag, web hoặc API, hãy bổ sung các rule tương ứng và kiểm tra các nguồn đó vẫn được phép tạo pipeline.

## Điều gì xảy ra khi target branch thay đổi?

Khi target branch nhận commit mới, detached MR pipeline đã chạy trước đó không kiểm tra nội dung kết hợp mới. Nếu chỉ nhìn trạng thái pipeline cũ, bạn có thể bỏ qua xung đột hoặc lỗi tích hợp xuất hiện khi merge source branch vào target branch mới nhất.

Có hai cách xử lý thường dùng:

- **Cập nhật source branch:** merge hoặc rebase target branch mới nhất vào source branch, sau đó push để tạo pipeline mới trên source revision đã cập nhật.
- **Dùng merged results pipelines:** để GitLab tạo một merge commit tạm thời giữa source branch và target branch rồi chạy pipeline trên kết quả hợp nhất.

Với nhánh có lịch sử tuyến tính hoặc chính sách yêu cầu rebase, làm theo quy trình cập nhật branch của nhóm. Nếu dùng merge commit, hãy bảo đảm chính sách repository cho phép và kiểm tra lại nội dung hợp nhất.

## Merged results pipeline kiểm tra nội dung nào?

Merged results pipeline chạy trên một merge commit tạm thời được GitLab tạo từ source branch và target branch hiện tại. Nó giúp phát hiện lỗi chỉ xuất hiện khi hai nhánh kết hợp, ví dụ API thay đổi ở target branch làm code mới trong source branch không còn tương thích.

```mermaid
flowchart TD
    A[Source branch: commit A] --> C[GitLab tạo merge commit tạm]
    B[Target branch: commit M2] --> C
    C --> D[Merged results pipeline]
    D --> E{Required checks thành công?}
    E -->|Không| F[Điều tra lỗi tích hợp]
    E -->|Có| G[Đủ điều kiện pipeline cho trạng thái đã kiểm tra]
```

Khi bật merged results pipelines và cấu hình phù hợp, GitLab tạo pipeline cho kết quả kết hợp khi source hoặc target branch được cập nhật. Pipeline này khác detached pipeline; commit mà job nhìn thấy có thể là merge commit tạm thời, không phải SHA của source branch thuần túy.

Trong job MR, có thể ghi lại ngữ cảnh để điều tra:

```yaml
show_mr_context:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline commit: $CI_COMMIT_SHA"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
```

Trong các MR pipeline, `CI_MERGE_REQUEST_EVENT_TYPE` có thể giúp phân biệt `detached`, `merged_result` và `merge_train` khi loại pipeline tương ứng được sử dụng. Hãy dùng biến này cùng commit SHA và thông tin merge request để xác định nội dung đã được kiểm tra.

Không nên giả định `CI_COMMIT_SHA` trong merged results pipeline chính là SHA source branch. Đó có thể là SHA của merge commit tạm. Hãy đọc cả source branch, target branch và event type khi đối chiếu kết quả.

## Merge trains giữ kết quả kiểm tra sát với thứ tự merge

Ngay cả khi merged results pipeline thành công, target branch có thể tiếp tục thay đổi trước khi merge request được merge. Nếu nhiều merge request cùng chờ vào một nhánh, mỗi merge request riêng lẻ có thể thành công nhưng tổ hợp theo thứ tự merge lại phát sinh xung đột.

Merge trains giải quyết vấn đề này bằng cách xếp các merge request vào một hàng đợi và chạy pipeline trên kết quả tích hợp dự kiến theo thứ tự. Pipeline của một merge request trong train có thể bao gồm những thay đổi đã được xếp trước nó.

Merge train hữu ích khi:

- Nhiều merge request thường xuyên được merge vào cùng target branch.
- Nhóm muốn kiểm tra trạng thái kết hợp với các merge request đang chờ trước đó.
- Thay đổi target branch thường xuyên khiến kết quả kiểm tra nhanh chóng lỗi thời.
- Project cần giảm rủi ro một merge request làm hỏng pipeline của nhánh chính ngay sau khi merge.

Merge trains cần được bật và cấu hình trong project, cùng các điều kiện phù hợp như merged results pipelines và merge check. Nếu target branch thay đổi hoặc merge request trước đó bị loại khỏi train, GitLab có thể tạo lại pipeline train cho trạng thái mới.

## Pipeline cũ, retry và chạy lại

Cần phân biệt ba thao tác:

| Thao tác | Ý nghĩa | Có kiểm tra target branch mới không? |
| --- | --- | --- |
| Retry một job trong pipeline cũ | Chạy lại job thuộc pipeline và revision cũ. | Không tự cập nhật target branch. |
| Run pipeline lại trên cùng source commit | Tạo lần chạy mới cho revision được chọn. | Không mặc nhiên kết hợp target branch mới nếu đó vẫn là detached pipeline. |
| Cập nhật source branch hoặc dùng merged results/merge train | Tạo ngữ cảnh kiểm tra mới theo source/target state. | Có, nếu pipeline chạy trên merge result hoặc source đã được cập nhật với target. |

Retry job cũ có thể hữu ích khi runner gặp lỗi tạm thời, nhưng không làm cho pipeline cũ trở thành kiểm tra của commit mới hoặc target branch mới. Nếu ngữ cảnh merge request đã thay đổi, cần pipeline mới trên nội dung tương ứng.

### Auto-cancel redundant pipelines

GitLab có thể được cấu hình để tự hủy pipeline cũ khi có pipeline mới hơn trên cùng ref. Cơ chế này giúp tiết kiệm runner khi developer push liên tục, nhưng không thay thế việc xác định pipeline nào phù hợp với trạng thái merge request.

Có thể đánh dấu job kiểm thử có thể bị hủy khi pipeline trở nên dư thừa:

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - npm ci
    - npm test
```

Chỉ đánh dấu `interruptible: true` cho job an toàn khi bị dừng giữa chừng. Không tùy tiện áp dụng cho job có side effect như deploy, publish package hoặc migration. Hành vi auto-cancel phụ thuộc cài đặt project và chế độ hủy pipeline; kiểm tra cấu hình thực tế của GitLab instance.

Việc một pipeline cũ bị cancel không chứng minh pipeline mới đã thành công. Merge check vẫn cần trạng thái thành công của pipeline phù hợp với thay đổi hiện tại.

## Giữ merge check gắn với trạng thái mới nhất

Trong project GitLab, bật merge check **Pipelines must succeed** để yêu cầu pipeline thành công trước khi merge. Sau đó bảo đảm pipeline thực sự kiểm tra nội dung mới nhất:

- `workflow:rules` cho phép tạo MR pipeline.
- Required jobs xuất hiện trong pipeline tương ứng và có `allow_failure: false`.
- Test và script trả mã thoát chính xác; không dùng `|| true` để che lỗi.
- Nếu cần kiểm tra nội dung kết hợp với target branch mới, bật merged results pipelines hoặc dùng quy trình cập nhật source branch.
- Với luồng merge liên tục, cân nhắc merge trains.
- Xác nhận pipeline mới nhất gắn với merge request đang thành công; không dựa vào pipeline xanh của commit cũ.

Project có thể bật thêm **Reset approvals on push** hoặc chính sách tương đương để yêu cầu xem xét lại khi source branch nhận commit mới. Cấu hình này giúp approval không tiếp tục được giữ sau khi nội dung được review đã thay đổi. Hành vi và tên tùy chọn phụ thuộc phiên bản GitLab và chính sách project.

## Kiểm tra pipeline còn phù hợp hay không

Khi review merge request, dùng checklist sau:

1. **Source revision:** pipeline có kiểm tra commit mới nhất của source branch không?
2. **Target revision:** target branch có commit mới kể từ pipeline hay không?
3. **Pipeline type:** đây là detached, merged result hay merge train pipeline?
4. **Required jobs:** tất cả kiểm tra bắt buộc đã xuất hiện và thành công chưa?
5. **Pipeline status:** có pipeline mới hơn đang chạy, failed hoặc bị cancel không?
6. **Merge requirements:** `Pipelines must succeed`, approvals và protected branch rules có còn đạt không?
7. **Artifacts:** artifact được deploy có đến từ pipeline đã xác minh cho revision phù hợp không?

Đối với job deploy, không tải một artifact chung chung từ pipeline cũ hoặc một branch artifact không rõ revision. Hãy liên kết artifact với pipeline/job và commit đã qua kiểm tra; ghi nhận checksum hoặc digest nếu cần truy vết sản phẩm phát hành.

## Chẩn đoán các trường hợp thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| MR vẫn hiển thị pipeline xanh nhưng source branch vừa có commit mới | Pipeline xanh thuộc commit trước đó hoặc pipeline mới chưa được tạo. | Đối chiếu SHA của source branch với SHA pipeline; kiểm tra `workflow:rules` và tạo pipeline cho commit mới. |
| Target branch đã tiến lên nhưng pipeline vẫn xanh | Detached pipeline chỉ kiểm tra source branch, không kiểm tra merge result mới. | Cập nhật source branch hoặc bật merged results pipelines/merge trains. |
| Pipeline mới bị skip | `workflow:rules` hoặc job `rules` không khớp nguồn MR. | Kiểm tra `CI_PIPELINE_SOURCE`, event type và rule của từng required job. |
| Pipeline cũ vẫn chạy sau khi push commit mới | Auto-cancel chưa bật, job không interruptible hoặc chính sách hủy không áp dụng. | Kiểm tra auto-cancel redundant pipelines và đánh giá job nào an toàn để interrupt. |
| Retry job nhưng merge vẫn không cập nhật trạng thái kiểm tra mới | Retry thuộc pipeline/revision cũ. | Tạo pipeline mới theo source/target state hiện tại. |
| Merged results pipeline không xuất hiện | Tính năng chưa bật, source/target không thể tạo merge result hoặc cấu hình pipeline không cho phép. | Kiểm tra cài đặt project, khả năng merge branch và pipeline creation errors. |
| Merge train bị dừng hoặc tạo pipeline mới | Target branch hoặc các merge request đứng trước thay đổi. | Kiểm tra train status và đọc pipeline gắn với vị trí hiện tại trong train. |
| Approval còn nguyên sau khi source branch thay đổi | Project chưa bật reset approvals on push hoặc chính sách approval không yêu cầu reset. | Kiểm tra merge request approval settings và yêu cầu review lại khi cần. |

Khi điều tra, không chỉ nhìn màu xanh/đỏ. Đối chiếu SHA, source/target branch, event type và pipeline creation time để hiểu chính xác trạng thái nào đã được kiểm tra.

## Bài thực hành

1. Tạo merge request từ `feature/search` vào `main` và xác nhận detached MR pipeline được tạo.
2. Ghi lại `CI_COMMIT_SHA`, source branch, target branch và `CI_MERGE_REQUEST_EVENT_TYPE` từ job log.
3. Push commit mới lên source branch; xác nhận pipeline mới xuất hiện và pipeline trước đó vẫn chỉ đại diện cho commit cũ.
4. Cập nhật target branch trong môi trường thử nghiệm; quan sát detached pipeline không tự kiểm tra nội dung merge mới.
5. Bật merged results pipelines nếu GitLab instance hỗ trợ; xác nhận pipeline mới chạy trên merge result và event type phản ánh đúng loại pipeline.
6. Bật `Pipelines must succeed`; thử để required job thất bại và xác nhận merge bị chặn.
7. Nếu project dùng merge trains, xếp hai merge request thử nghiệm vào train và quan sát pipeline được tạo theo thứ tự tích hợp.
8. Thử retry một job thuộc pipeline cũ và giải thích vì sao thao tác đó không cập nhật target branch hoặc commit đã kiểm tra.

Khi hoàn thành, bạn có thể nhận biết pipeline nào còn phù hợp với trạng thái merge request hiện tại. Việc đối chiếu commit, target branch và loại pipeline giúp nhóm tránh dựa vào kết quả cũ, đồng thời dùng merged results pipelines hoặc merge trains để kiểm tra nội dung thực sự sẽ được đưa vào nhánh đích.
