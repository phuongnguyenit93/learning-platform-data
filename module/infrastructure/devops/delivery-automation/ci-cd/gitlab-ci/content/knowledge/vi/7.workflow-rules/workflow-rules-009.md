# Ngăn tạo trùng branch pipeline và merge request pipeline

Khi một nhánh đã có merge request đang mở, mỗi lần push commit mới có thể khiến GitLab tạo hai pipeline cho cùng một thay đổi: branch pipeline từ sự kiện push và merge request pipeline dành cho merge request. Nếu cả hai chạy cùng bộ kiểm thử, nhóm tiêu tốn runner, thời gian và khó xác định kết quả nào là cổng kiểm tra chính trước khi merge.

Có thể kiểm soát việc tạo pipeline ở cấp toàn cục bằng `workflow: rules`. Bài học thuộc chương **workflow và rules** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ nhận diện nguyên nhân tạo pipeline trùng, sử dụng `CI_OPEN_MERGE_REQUESTS`, sắp xếp các rule theo thứ tự ưu tiên, bảo toàn những nguồn pipeline khác và kiểm tra kết quả sau khi cấu hình.

## 1. Vì sao xuất hiện hai pipeline?

GitLab có thể tạo pipeline từ nhiều sự kiện. Hai nguồn thường gặp trong tình huống này là:

- **Branch pipeline:** được tạo khi có push lên nhánh. Giá trị `CI_PIPELINE_SOURCE` là `push`.
- **Merge request pipeline:** được tạo cho merge request mới hoặc khi nhánh nguồn được cập nhật. Giá trị `CI_PIPELINE_SOURCE` là `merge_request_event`.

Giả sử nhánh `feature/payment` được push lần đầu và sau đó mở merge request vào `main`. Khi merge request đã mở, người phát triển tiếp tục sửa mã và push commit mới. Nếu cấu hình cho phép cả hai loại pipeline, GitLab có thể tạo:

1. Branch pipeline kiểm tra commit được push lên `feature/payment`.
2. Merge request pipeline kiểm tra thay đổi trong ngữ cảnh merge request.

Hai pipeline có thể chạy các job lint, unit test hoặc kiểm tra dependency giống nhau. Đây là pipeline trùng về mục đích kiểm tra, dù mỗi pipeline có nguồn và ngữ cảnh riêng.

### Phân biệt hai pipeline

| Đặc điểm | Branch pipeline | Merge request pipeline |
|---|---|---|
| Sự kiện tạo thường gặp | Push commit lên nhánh | Tạo hoặc cập nhật merge request |
| `CI_PIPELINE_SOURCE` | `push` | `merge_request_event` |
| Ngữ cảnh | Nhánh được push | Merge request và nhánh nguồn/đích |
| Mục tiêu phổ biến | Kiểm tra thay đổi trên nhánh | Cung cấp kết quả kiểm tra cho review và quyết định merge |

Một merge request pipeline dạng detached kiểm tra nội dung nhánh nguồn. Nếu project bật merged results pipeline, nội dung được kiểm tra có thể là commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. Dù là loại nào, nguồn pipeline vẫn được nhận diện bằng `merge_request_event`.

## 2. workflow: rules quyết định pipeline có được tạo hay không

GitLab có hai cấp điều kiện thường được dùng:

- `workflow: rules` quyết định **có tạo pipeline hay không**.
- `rules` bên trong job quyết định **job nào được đưa vào pipeline đã được tạo**.

`workflow: rules` được đánh giá trước khi GitLab tạo pipeline và trước khi đánh giá rule của từng job. GitLab duyệt các rule từ trên xuống; rule đầu tiên khớp sẽ quyết định hành vi. Nếu rule khớp có `when: never`, pipeline không được tạo. Nếu không có rule nào khớp, pipeline cũng không được tạo.

Để GitLab tạo merge request pipeline, cấu hình ở file `.gitlab-ci.yml` gốc phải có rule khớp với `CI_PIPELINE_SOURCE == "merge_request_event"`, trực tiếp trong `workflow: rules` hoặc trong `rules` của một job. Nếu dùng `workflow: rules`, hãy đặt rule cho merge request trước rule từ chối branch pipeline trùng.

Vì vậy, khi cần loại bỏ branch pipeline trùng với merge request pipeline, nên xử lý tại `workflow: rules`. Chỉ loại một số job ở cấp job không ngăn GitLab tạo branch pipeline; pipeline đó vẫn tồn tại và có thể chạy những job khác.

## 3. Nhận diện nhánh đang có merge request bằng CI_OPEN_MERGE_REQUESTS

Trong branch pipeline, GitLab cung cấp biến `CI_OPEN_MERGE_REQUESTS` để cho biết nhánh hiện tại đang được dùng làm nhánh nguồn của những merge request nào đang mở. Biến này chứa danh sách đường dẫn project và IID của tối đa bốn merge request liên quan tới nhánh.

Một số biến quan trọng:

| Biến | Ý nghĩa và cách dùng |
|---|---|
| `CI_PIPELINE_SOURCE` | Nhận diện nguồn tạo pipeline, ví dụ `push`, `merge_request_event`, `schedule`, `web`, `api` |
| `CI_COMMIT_BRANCH` | Tên nhánh được build trong branch pipeline; không có trong merge request pipeline và tag pipeline |
| `CI_COMMIT_TAG` | Tên tag được build trong tag pipeline; không có trong branch pipeline thông thường |
| `CI_OPEN_MERGE_REQUESTS` | Danh sách merge request đang mở có nhánh nguồn là nhánh hiện tại; thường được dùng để phát hiện branch pipeline trùng |
| `CI_MERGE_REQUEST_IID` | IID của merge request trong merge request pipeline |

Điều kiện thường dùng để phát hiện branch pipeline trùng là:

```yaml
'$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
```

Điều kiện này cho biết pipeline đang gắn với một nhánh và nhánh đó có merge request đang mở. Tuy nhiên, nếu mục tiêu chỉ là loại branch pipeline do push, nên kiểm tra thêm `CI_PIPELINE_SOURCE == "push"`. Việc giới hạn nguồn giúp tránh vô tình chặn pipeline được tạo bởi API, trigger hoặc lịch chạy chỉ vì chúng cũng gắn với một nhánh có merge request mở.

## 4. Cấu hình workflow để giữ merge request pipeline và bỏ branch pipeline trùng

Mẫu sau giữ merge request pipeline, bỏ branch pipeline được tạo bởi push khi nhánh đã có merge request mở, đồng thời cho phép branch pipeline khi chưa có merge request:

```yaml
workflow:
  rules:
    # Luôn cho phép tạo merge request pipeline.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Bỏ branch pipeline do push nếu nhánh đã có merge request mở.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Cho phép push lên nhánh chưa có merge request mở.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Cho phép push tag.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Cho phép lịch chạy và pipeline chạy thủ công trên giao diện.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "web"'

    # Cho phép các nguồn khác nếu project đang sử dụng.
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'

    # Từ chối những nguồn chưa được liệt kê.
    - when: never

stages:
  - verify

lint:
  stage: verify
  script:
    - echo "Kiểm tra mã nguồn"

unit_tests:
  stage: verify
  script:
    - echo "Chạy kiểm thử đơn vị"
```

Cách GitLab đánh giá ví dụ trên:

1. Nếu nguồn là `merge_request_event`, rule đầu tiên khớp và GitLab tạo merge request pipeline.
2. Nếu nguồn là `push`, có tên nhánh và `CI_OPEN_MERGE_REQUESTS` có giá trị, rule thứ hai khớp với `when: never`; branch pipeline bị loại.
3. Nếu push lên nhánh chưa có merge request mở, rule thứ ba cho phép tạo branch pipeline.
4. Nếu push tag, rule thứ tư cho phép tạo tag pipeline.
5. Các nguồn schedule, web, API, trigger và pipeline cha/con chỉ được tạo nếu có rule cho phép tương ứng.
6. Nguồn không được cho phép sẽ bị rule cuối từ chối.

Các rule cho `api`, `trigger`, `pipeline` và `parent_pipeline` trong ví dụ chỉ cần giữ nếu project thực sự dùng những nguồn đó. Nếu tổ chức sử dụng nguồn khác, hãy bổ sung điều kiện rõ ràng. Không nên thêm `when: always` như một rule cuối để mở tất cả nguồn một cách vô tình.

### Vì sao cần giới hạn điều kiện bằng push?

Có thể gặp một pipeline được tạo từ API hoặc trigger cho nhánh đang có merge request mở. Nếu rule loại bỏ chỉ kiểm tra `CI_COMMIT_BRANCH` và `CI_OPEN_MERGE_REQUESTS`, pipeline đó cũng có thể bị chặn dù nó không phải branch pipeline trùng do push.

Điều kiện:

```yaml
- if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
  when: never
```

chỉ từ chối pipeline có nguồn push, có nhánh và nhánh đó có merge request đang mở. Schedule hoặc API không bị rule này loại bỏ; chúng vẫn cần khớp một rule cho phép ở phía dưới.

## 5. Vì sao thứ tự rule quan trọng?

GitLab dừng tại rule đầu tiên khớp. Do đó, rule cho merge request pipeline phải đứng trước rule loại branch pipeline trùng.

Ví dụ đúng:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

Nếu rule loại branch pipeline được viết quá rộng hoặc đặt trước rule cho merge request, cấu hình có thể làm mất pipeline cần giữ. Đặc biệt, đừng dùng điều kiện chung như `$CI_COMMIT_BRANCH` với `when: never` khi chưa xác định rõ nguồn pipeline, vì branch pipeline không phải lúc nào cũng được tạo bởi push.

Cũng cần phân biệt thứ tự rule ở cấp workflow với thứ tự rule ở cấp job. Cả hai đều dùng cơ chế first-match, nhưng có tác động khác nhau:

- Workflow rule khớp `when: never` ngăn toàn bộ pipeline được tạo.
- Job rule khớp `when: never` chỉ loại job đó khỏi pipeline; các job khác vẫn có thể chạy.

## 6. Kết hợp workflow và rules ở cấp job

Sau khi workflow quyết định nguồn pipeline được phép, từng job vẫn có thể dùng `rules` để chọn loại pipeline mà nó phục vụ.

Ví dụ, lint và unit test chạy cho cả branch pipeline hợp lệ lẫn merge request pipeline; job đóng gói chỉ chạy trên nhánh mặc định:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never

stages:
  - verify
  - package

lint:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/lint.sh

unit_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./ci/test.sh

package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./ci/package.sh
```

Trong ví dụ, workflow đảm bảo không tạo branch pipeline do push khi nhánh đã có merge request mở. Hai job kiểm tra chạy trong cả merge request pipeline và branch pipeline được cho phép. Job đóng gói chỉ xuất hiện trên nhánh mặc định hoặc tag.

Cấu hình thực tế cần điều chỉnh theo chiến lược release của project. Nếu job đóng gói cần chạy trong merge request để kiểm tra artifact thử nghiệm, hãy thêm rule phù hợp. Nếu job có quyền phát hành, cần kiểm soát thêm môi trường và quyền truy cập.

## 7. Những tình huống cần lưu ý

### Merge request vừa được tạo

Khi người phát triển push commit đầu tiên, tại thời điểm GitLab tạo branch pipeline có thể chưa tồn tại merge request. Khi đó `CI_OPEN_MERGE_REQUESTS` chưa có giá trị và branch pipeline vẫn được tạo. Sau khi merge request được mở, các lần push tiếp theo có thể chỉ tạo merge request pipeline.

Workflow không thể xóa ngược một pipeline đã được tạo trước khi merge request tồn tại. Vì vậy, lần đầu xuất hiện hai pipeline có thể là hành vi bình thường theo trình tự sự kiện.

### Nhánh có nhiều merge request đang mở

Một nhánh có thể là nguồn của nhiều merge request. `CI_OPEN_MERGE_REQUESTS` có thể chứa nhiều mục. Điều kiện chỉ cần kiểm tra biến có giá trị là đủ để xác định có merge request đang mở; không cần so sánh với một IID cố định.

### Pipeline schedule hoặc API

Một schedule chạy trên nhánh đang có merge request vẫn có thể cần thực thi. Nếu rule loại pipeline chỉ dựa trên nhánh và `CI_OPEN_MERGE_REQUESTS`, schedule có thể bị chặn ngoài ý muốn. Giới hạn rule loại trùng bằng `CI_PIPELINE_SOURCE == "push"` và cho phép rõ nguồn schedule/API nếu project cần.

### Tag pipeline

Tag pipeline cũng có nguồn `push`, nhưng `CI_COMMIT_TAG` có giá trị và `CI_COMMIT_BRANCH` không có. Vì vậy, điều kiện chặn branch pipeline ở ví dụ không loại tag pipeline. Tuy nhiên, workflow phải có rule cho tag nếu project cần pipeline khi push tag.

### Merge request từ fork

Merge request từ fork vẫn dùng nguồn `merge_request_event` khi pipeline chạy trong ngữ cảnh merge request. Việc giữ merge request pipeline không đồng nghĩa cấp quyền truy cập secrets của project cha. Hãy tiếp tục áp dụng chính sách runner, biến được bảo vệ và review mã nguồn chưa được tin cậy.

## 8. Kiểm tra cấu hình sau khi thay đổi

Sau khi cập nhật `workflow: rules`, hãy xác minh các trường hợp sau trên project thử nghiệm hoặc nhánh phù hợp:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Push lên nhánh chưa có merge request | Có branch pipeline |
| Mở merge request từ nhánh đó | Có merge request pipeline |
| Push commit mới khi merge request đang mở | Có merge request pipeline; không tạo branch pipeline trùng do push |
| Push tag | Có tag pipeline nếu workflow cho phép |
| Schedule trên nhánh có merge request | Vẫn chạy nếu nguồn schedule được cho phép |
| Tạo pipeline bằng API hoặc trigger | Chạy hoặc bị từ chối đúng theo chính sách nguồn đã khai báo |

Quy trình kiểm tra:

1. Mở **Build > Pipelines** và ghi nhận nguồn cùng loại pipeline trước khi sửa cấu hình.
2. Dùng CI Lint hoặc chức năng kiểm tra cấu hình tương ứng trong GitLab để phát hiện lỗi cú pháp.
3. Push commit lên một nhánh chưa có merge request và xác nhận branch pipeline được tạo.
4. Mở merge request từ nhánh đó và xác nhận merge request pipeline xuất hiện.
5. Push thêm commit lên nhánh đang có merge request; kiểm tra chỉ còn merge request pipeline cho lần cập nhật đó.
6. Thử tag hoặc schedule nếu project sử dụng các nguồn này để xác nhận workflow không chặn nhầm.
7. Xem lại `CI_PIPELINE_SOURCE` trong log job chẩn đoán nếu kết quả không như dự kiến.

Có thể thêm một job chẩn đoán tạm thời:

```yaml
show_pipeline_source:
  stage: verify
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Branch: $CI_COMMIT_BRANCH"
    - echo "Tag: $CI_COMMIT_TAG"
    - echo "Open merge requests: $CI_OPEN_MERGE_REQUESTS"
```

Job này giúp quan sát các biến theo từng loại pipeline. Không in secrets hoặc biến môi trường nhạy cảm vào log. Sau khi kiểm tra xong, có thể bỏ job chẩn đoán nếu project không cần giữ nó.

## 9. Lỗi thường gặp khi ngăn pipeline trùng

- **Chỉ dùng job-level `rules`.** Job có thể bị loại nhưng branch pipeline vẫn được tạo, dẫn đến pipeline rỗng hoặc chạy những job khác.
- **Đặt rule `merge_request_event` sau rule từ chối quá rộng.** Merge request pipeline có thể bị chặn trước khi tới rule cho phép.
- **Không kiểm tra `CI_PIPELINE_SOURCE`.** Rule có thể chặn cả schedule, API hoặc trigger trên nhánh đang có merge request.
- **Quên cho phép tag pipeline.** Tag không có `CI_COMMIT_BRANCH`; nếu workflow chỉ cho phép branch và merge request, pipeline tag có thể không được tạo.
- **Thêm `when: always` ở cuối.** Rule này có thể cho phép các nguồn không dự kiến và làm xuất hiện pipeline trùng.
- **Cho rằng pipeline đầu tiên sau khi tạo merge request sẽ bị loại ngược.** Pipeline đã tạo trước thời điểm merge request mở vẫn tồn tại.
- **Không kiểm tra rule của từng job.** Workflow có thể tạo đúng một pipeline nhưng job cần thiết không xuất hiện vì rule cấp job không khớp.

Khi điều tra, hãy kiểm tra theo thứ tự: pipeline source, rule workflow đầu tiên khớp, rule của job và cuối cùng là trạng thái runner. Cách này giúp phân biệt lỗi không tạo pipeline với lỗi job không được chọn hoặc job đang chờ runner.

## 10. Kết luận

Branch pipeline và merge request pipeline có thể cùng được tạo khi push vào nhánh đã có merge request mở. Dùng `workflow: rules` để cho phép `merge_request_event`, từ chối branch pipeline có nguồn `push` khi `CI_OPEN_MERGE_REQUESTS` có giá trị, rồi cho phép các nguồn branch, tag, schedule hoặc API mà project thực sự cần.

Hãy giới hạn điều kiện loại trùng theo nguồn pipeline, đặt rule theo thứ tự first-match và kiểm tra cả job-level `rules`. Một workflow rõ ràng giúp tiết kiệm runner, tránh chạy lặp kiểm thử và vẫn giữ các pipeline hợp lệ phục vụ review, lịch chạy và phát hành.

