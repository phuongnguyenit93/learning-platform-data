# Phân biệt branch pipeline, merge request pipeline và pipeline sau merge

Bài học thuộc chương **Nguồn pipeline** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab, pipeline có thể được tạo bởi nhiều sự kiện: push mã nguồn, tạo hoặc cập nhật merge request, lịch chạy, thao tác thủ công, API hoặc trigger token. Hiểu nguồn tạo pipeline giúp cấu hình đúng job cần chạy ở từng thời điểm, tránh chạy trùng kiểm thử và bảo đảm thay đổi được xác minh trước khi hợp nhất cũng như sau khi vào nhánh đích.

Bài này tập trung vào ba trường hợp thường gặp trong quy trình phát triển theo nhánh: branch pipeline, merge request pipeline và pipeline được tạo sau khi merge vào nhánh đích.

## 1. Branch pipeline: kiểm tra thay đổi khi push lên nhánh

Branch pipeline là pipeline chạy trên một nhánh khi có sự kiện phù hợp, thường là push commit lên nhánh. Với pipeline được tạo bởi push, biến predefined `CI_PIPELINE_SOURCE` có giá trị `push`; `CI_COMMIT_BRANCH` chứa tên nhánh được push.

Ví dụ, nhà phát triển tạo nhánh `feature/login`, đẩy commit lên GitLab và pipeline chạy lint, unit test hoặc build để phản hồi sớm về thay đổi đó.

```yaml
branch_checks:
  stage: test
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

Điều kiện trên chọn pipeline có nguồn là push và có tên nhánh. Nó cũng khớp với push lên nhánh mặc định. Nếu muốn giới hạn vào nhánh phát triển khác nhánh mặc định, có thể bổ sung điều kiện:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
```

Branch pipeline hữu ích khi nhóm muốn kiểm tra commit ngay sau khi push, kể cả khi chưa mở merge request. Nó cũng là loại pipeline thường chạy trên nhánh đích sau khi một merge request được hợp nhất.

Lưu ý rằng “branch pipeline” mô tả pipeline chạy theo ref nhánh; không phải mọi pipeline có ref là nhánh đều nhất thiết có nguồn `push`. Pipeline chạy theo lịch, API hoặc thao tác thủ công cũng có thể nhắm đến một nhánh, nhưng `CI_PIPELINE_SOURCE` sẽ phản ánh nguồn tạo thực tế như `schedule`, `api` hoặc `web`.

## 2. Merge request pipeline: kiểm tra thay đổi trong merge request

Merge request pipeline được tạo khi merge request được mở hoặc cập nhật, nếu cấu hình `.gitlab-ci.yml` cho phép loại pipeline này. Trong pipeline đó, `CI_PIPELINE_SOURCE` có giá trị `merge_request_event`.

Merge request pipeline giúp nhóm tự động chạy các kiểm tra gắn với yêu cầu hợp nhất: unit test, lint, kiểm tra bảo mật, phân tích chất lượng hoặc các bước cần thiết để người review đánh giá thay đổi. Kết quả được hiển thị ngay trong merge request để nhóm biết commit hiện tại có vượt qua các điều kiện đã đặt hay không.

Ví dụ một job chỉ chạy trong merge request pipeline:

```yaml
mr_checks:
  stage: test
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Để GitLab tạo merge request pipeline, cấu hình phải có ít nhất một job có rule khớp với `CI_PIPELINE_SOURCE == "merge_request_event"`, hoặc dùng cơ chế tương đương được hỗ trợ. Chỉ thêm tên job hay đặt stage `test` không tự động bật merge request pipeline.

Trong merge request pipeline, một số biến có ý nghĩa riêng:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Có giá trị `merge_request_event`. |
| `CI_MERGE_REQUEST_IID` | Số thứ tự nội bộ của merge request trong project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn của merge request. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích mà merge request muốn hợp nhất vào. |
| `CI_COMMIT_BRANCH` | Không được cung cấp trong merge request pipeline; không dùng biến này để xác định nhánh nguồn trong loại pipeline này. |

Do đó, khi viết rule hoặc script cho merge request pipeline, hãy dùng các biến `CI_MERGE_REQUEST_*` phù hợp để đọc thông tin nhánh nguồn và nhánh đích. Đừng dựa vào `CI_COMMIT_BRANCH` như khi xử lý branch push pipeline.

### Merge request pipeline kiểm tra commit nào?

Merge request pipeline thông thường (detached merge request pipeline) chạy trên nội dung của nhánh nguồn. Pipeline xác minh commit được đề xuất, nhưng không nhất thiết kiểm tra kết quả hợp nhất với trạng thái mới nhất của nhánh đích.

Nếu dự án bật *merged results pipelines*, GitLab tạo một commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích rồi chạy pipeline trên kết quả đó. Mục đích là phát hiện lỗi tích hợp có thể xuất hiện khi hai nhánh kết hợp. Đây vẫn là một dạng merge request pipeline; nó chạy trong thời gian merge request còn mở và không đồng nghĩa với pipeline sau khi merge thật sự.

## 3. Pipeline sau merge: kiểm tra thay đổi trên nhánh đích

Khi merge request được hợp nhất, nội dung mới được đưa vào nhánh đích, thường là `main` hoặc `master`. Sự thay đổi trên nhánh đích tạo ra push event và GitLab có thể khởi chạy branch pipeline cho commit mới đó.

Với pipeline được tạo bởi push lên nhánh mặc định:

- `CI_PIPELINE_SOURCE` có giá trị `push`.
- `CI_COMMIT_BRANCH` là tên nhánh mặc định, ví dụ `main`.
- `CI_MERGE_REQUEST_IID` không phải biến để nhận diện pipeline này như trong merge request pipeline.

Pipeline sau merge thường thực hiện các bước xác minh trên trạng thái đã được hợp nhất: build artifact phát hành, chạy integration test trên nhánh đích, triển khai staging hoặc chuẩn bị bản phát hành. Ví dụ:

```yaml
build_default_branch:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 14 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging_after_merge:
  stage: deploy
  needs:
    - job: build_default_branch
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Các job này chạy trên push vào nhánh mặc định. Nếu nhánh mặc định được cập nhật bằng merge request, pipeline đó là pipeline sau merge. Tuy nhiên, cùng điều kiện cũng khớp nếu có người push trực tiếp lên nhánh mặc định. GitLab không cung cấp một giá trị `CI_PIPELINE_SOURCE` riêng tên là `after_merge`; nếu muốn bảo đảm nhánh mặc định chỉ nhận thay đổi qua merge request, hãy dùng protected branch và chính sách merge phù hợp.

Pipeline sau merge có vai trò riêng dù merge request pipeline đã xanh. Trạng thái nhánh đích có thể thay đổi trong lúc review; các thay đổi khác cũng có thể đã được hợp nhất. Chạy kiểm tra trên commit thực tế của nhánh đích giúp xác minh trạng thái mà các nhóm downstream và quy trình phát hành sẽ sử dụng.

## 4. So sánh ba loại pipeline

| Khía cạnh | Branch pipeline | Merge request pipeline | Pipeline sau merge |
| --- | --- | --- | --- |
| Sự kiện thường gặp | Push lên nhánh | Mở hoặc cập nhật merge request | Merge cập nhật nhánh đích và tạo push event |
| `CI_PIPELINE_SOURCE` | `push` nếu được tạo bởi push | `merge_request_event` | `push` |
| Ref/nội dung được kiểm tra | Commit trên nhánh được push | Commit nhánh nguồn; hoặc commit hợp nhất tạm thời nếu dùng merged results pipelines | Commit mới trên nhánh đích |
| Biến nhận diện nhánh | `CI_COMMIT_BRANCH` | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | `CI_COMMIT_BRANCH` |
| Mục tiêu | Phản hồi nhanh cho commit trên nhánh | Kiểm tra thay đổi trước khi hợp nhất | Xác minh trạng thái sau khi đã vào nhánh đích |
| Công việc thường gặp | Lint, unit test, build thử | Test, kiểm tra chất lượng, bảo mật, review | Build artifact, integration test, deploy staging, phát hành |

Sơ đồ dưới đây mô tả một luồng làm việc phổ biến:

```mermaid
flowchart TD
    A[Push commit lên feature branch] --> B[Branch pipeline]
    B --> C[Mở hoặc cập nhật merge request]
    C --> D[Merge request pipeline]
    D --> E{Các kiểm tra đạt?}
    E -- Chưa --> F[Sửa code và push commit mới]
    F --> B
    E -- Đạt --> G[Review và merge vào main]
    G --> H[Push pipeline trên main]
    H --> I[Build artifact và integration test]
    I --> J[Deploy staging hoặc bước phát hành tiếp theo]
```

Sơ đồ cho thấy một thay đổi có thể đi qua nhiều pipeline ở các thời điểm khác nhau. Nhóm cần quyết định rõ kiểm tra nào nên chạy trên mỗi loại pipeline để cân bằng tốc độ phản hồi và độ tin cậy.

## 5. Cấu hình workflow để chọn nguồn pipeline và tránh chạy trùng

Nếu `.gitlab-ci.yml` cho phép cả branch pipeline và merge request pipeline, một lần push lên nhánh đang có merge request mở có thể tạo hai pipeline: một pipeline do push và một pipeline do merge request event. Điều này có thể khiến cùng bộ test chạy hai lần, tiêu tốn runner và làm người dùng khó biết kết quả nào là điều kiện chính để merge.

GitLab cung cấp biến `CI_OPEN_MERGE_REQUESTS` để nhận diện các merge request đang mở liên quan đến nhánh trong branch pipeline. Có thể dùng `workflow: rules` để ưu tiên merge request pipeline và bỏ branch push pipeline khi nhánh đã có merge request mở:

```yaml
workflow:
  rules:
    # Luôn cho phép pipeline được tạo từ merge request.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Bỏ pipeline do push lên nhánh đã có merge request mở.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Cho phép push pipeline trên nhánh chưa có merge request mở.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Không tạo pipeline cho các nguồn chưa được cho phép ở trên.
    - when: never
```

Kết quả của cấu hình:

- Push lên nhánh chưa có merge request mở: GitLab tạo branch pipeline.
- Mở merge request hoặc push commit mới lên nhánh đang có merge request: GitLab tạo merge request pipeline; branch push pipeline tương ứng bị bỏ qua.
- Merge vào nhánh mặc định: push pipeline trên nhánh mặc định được tạo, miễn là nhánh đó không bị loại bởi điều kiện khác.
- Nguồn pipeline không nằm trong các rule cho phép: GitLab không tạo pipeline.

`workflow: rules` quyết định có tạo pipeline hay không. `rules` ở từng job quyết định job nào xuất hiện trong pipeline đã được tạo. Hai lớp này giải quyết hai câu hỏi khác nhau; một job có rule đúng cũng không thể chạy nếu workflow đã loại toàn bộ pipeline.

## 6. Ví dụ kết hợp ba loại pipeline trong một `.gitlab-ci.yml`

Ví dụ dưới đây chạy bộ kiểm tra phù hợp với nguồn pipeline và chỉ build/deploy staging trên push của nhánh mặc định. `workflow: rules` ở phần trước được dùng để tránh branch pipeline trùng khi merge request đang mở.

```yaml
stages:
  - validate
  - build
  - deploy

mr_validation:
  stage: validate
  script:
    - npm ci
    - npm run lint
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

branch_validation:
  stage: validate
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

build_default:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 14 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: deploy
  needs:
    - job: build_default
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Khi đọc ví dụ, hãy lần theo điều kiện của từng job:

1. `mr_validation` chỉ xuất hiện trong merge request pipeline. Nó chạy lint và test trước khi người review chấp thuận thay đổi.
2. `branch_validation` xuất hiện trong branch push pipeline. Với workflow tránh pipeline trùng ở trên, job này chạy cho nhánh chưa có merge request mở.
3. `build_default` chỉ chạy khi có push lên nhánh mặc định. Sau khi merge, pipeline trên nhánh mặc định tạo thư mục `dist/` và lưu artifact.
4. `deploy_staging` nhận artifact từ `build_default` và triển khai phiên bản trên nhánh mặc định lên staging.

Trong ví dụ này, `branch_validation` cũng có thể xuất hiện trong push pipeline trên nhánh mặc định vì rule chỉ kiểm tra nguồn push và sự tồn tại của `CI_COMMIT_BRANCH`. Điều đó có thể hữu ích để kiểm tra lại commit sau merge. Nếu muốn tránh chạy test hai lần trong pipeline nhánh mặc định, hãy giới hạn job vào nhánh không phải mặc định bằng điều kiện `CI_COMMIT_BRANCH != CI_DEFAULT_BRANCH`, hoặc điều chỉnh các job để dùng chung một bộ kiểm tra phù hợp.

## 7. Các lỗi cấu hình thường gặp

**Dùng `CI_COMMIT_BRANCH` trong merge request pipeline.** Biến này không được cung cấp trong loại pipeline đó. Dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` và `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` khi cần tên nhánh.

**Cho rằng merge request tự động tạo merge request pipeline.** Cần có rule phù hợp cho `merge_request_event` hoặc cấu hình tương đương. Hãy kiểm tra `workflow: rules` và `rules` của job.

**Tạo branch pipeline và merge request pipeline cùng lúc mà không chủ đích.** Một push lên nhánh đang có MR có thể tạo hai pipeline nếu cấu hình cho phép cả hai. Dùng `CI_OPEN_MERGE_REQUESTS` trong `workflow: rules` nếu muốn ưu tiên MR pipeline.

**Coi pipeline sau merge là một nguồn riêng.** Sau khi merge, GitLab thường tạo push pipeline trên nhánh đích. Điều kiện nhận diện là `CI_PIPELINE_SOURCE == "push"` và `CI_COMMIT_BRANCH` bằng nhánh đích, thường là `CI_DEFAULT_BRANCH`.

**Nhầm merged results pipeline với pipeline sau merge.** Merged results pipeline kiểm tra một commit hợp nhất tạm thời khi MR còn mở; pipeline sau merge chạy trên commit đã được đưa vào nhánh đích.

**Dùng `when: always` thay cho `workflow: rules`.** `when: always` ở job quyết định job có chạy sau các trạng thái trước đó hay không; nó không quyết định nguồn nào được phép tạo pipeline. Chọn nguồn pipeline ở cấp workflow, sau đó chọn job ở cấp job.

**Không kiểm tra cấu hình trong CI Lint và giao diện pipeline.** YAML có thể hợp lệ nhưng rule không khớp như mong đợi. Hãy kiểm tra giá trị `CI_PIPELINE_SOURCE`, các biến liên quan và danh sách job thực tế trong từng loại pipeline.

## 8. Tình huống tự kiểm tra

**Tình huống 1:** Nhà phát triển push commit lên `feature/cart` khi chưa mở merge request. Pipeline có `CI_PIPELINE_SOURCE=push` và `CI_COMMIT_BRANCH=feature/cart`. Đây là loại pipeline nào?

**Trả lời:** Đây là branch pipeline được tạo bởi push lên nhánh `feature/cart`.

**Tình huống 2:** Một merge request được tạo từ `feature/cart` vào `main`. Job có điều kiện `if: '$CI_PIPELINE_SOURCE == "merge_request_event"'` được đưa vào pipeline. Đây là loại pipeline nào và nên dùng biến nào để lấy tên nhánh nguồn?

**Trả lời:** Đây là merge request pipeline. Dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` để lấy tên nhánh nguồn; `CI_COMMIT_BRANCH` không có trong loại pipeline này.

**Tình huống 3:** Merge request được hợp nhất vào `main`, sau đó GitLab chạy pipeline với `CI_PIPELINE_SOURCE=push` và `CI_COMMIT_BRANCH=main`. Đây là loại pipeline nào?

**Trả lời:** Đây là push branch pipeline trên nhánh đích sau merge. GitLab không có `CI_PIPELINE_SOURCE` riêng tên `after_merge`.

**Tình huống 4:** Một push lên nhánh có merge request mở tạo cả branch pipeline và merge request pipeline. Cần làm gì để tránh chạy trùng nếu nhóm muốn chỉ giữ MR pipeline?

**Trả lời:** Dùng `CI_OPEN_MERGE_REQUESTS` trong `workflow: rules` để bỏ branch pipeline do push khi nhánh đã có merge request mở, đồng thời giữ rule cho `merge_request_event`.

**Tình huống 5:** Nhóm bật merged results pipelines. Pipeline này chạy trước khi merge thật sự hay sau khi merge?

**Trả lời:** Nó chạy khi merge request còn mở trên một commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. Pipeline sau merge là push pipeline trên nhánh đích sau khi thay đổi đã được hợp nhất.

## Kết luận

Branch pipeline phản hồi cho commit trên nhánh, merge request pipeline kiểm tra thay đổi trong quá trình review, còn pipeline sau merge xác minh commit đã được đưa vào nhánh đích. Hãy phân biệt chúng bằng `CI_PIPELINE_SOURCE` cùng các biến ref phù hợp, cấu hình `workflow: rules` để kiểm soát việc tạo pipeline và dùng `rules` ở từng job để chọn công việc cần chạy. Cách phân lớp này giúp pipeline phản ánh đúng vòng đời thay đổi, giảm chạy trùng và bảo đảm trạng thái sau merge cũng được kiểm tra.
