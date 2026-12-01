# Merge request pipeline và thông tin đặc trưng của nguồn này

Merge request pipeline cho phép nhóm kiểm tra thay đổi ngay trong quy trình review trước khi hợp nhất mã vào nhánh đích. Khi có commit mới trên nhánh nguồn của merge request, GitLab có thể tạo pipeline dành riêng cho merge request. Pipeline này mang ngữ cảnh của yêu cầu hợp nhất, cung cấp thông tin về nhánh nguồn, nhánh đích và merge request để job có thể chạy đúng bộ kiểm tra.

Bài học thuộc chương **Nguồn pipeline** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ nhận biết nguồn `merge_request_event`, cấu hình `rules` và `workflow: rules`, sử dụng các biến đặc trưng của merge request, phân biệt merge request pipeline với branch pipeline và merged results pipeline, đồng thời hiểu những yêu cầu bảo vệ khi xử lý merge request từ fork.

## 1. Merge request pipeline là gì?

Merge request pipeline là pipeline được tạo để kiểm tra các thay đổi được đề xuất trong một merge request. GitLab có thể tạo pipeline khi:

- Một merge request mới được tạo từ nhánh nguồn đã có commit.
- Có commit mới được push lên nhánh nguồn của merge request đang mở.
- Người dùng chọn **Run pipeline** trong tab **Pipelines** của merge request.

Pipeline xuất hiện với nhãn `merge request` trong danh sách pipeline. Nó giúp người review xem kết quả build, kiểm thử và các bước xác minh liên quan trực tiếp tới thay đổi đang được đề xuất.

Nguồn của pipeline được thể hiện bằng biến `CI_PIPELINE_SOURCE`. Với merge request pipeline, giá trị là:

```text
merge_request_event
```

Đây là điểm phân biệt quan trọng với branch pipeline được tạo bởi thao tác push, có `CI_PIPELINE_SOURCE` bằng `push`. Một lần push vào nhánh nguồn đang có merge request có thể dẫn tới cả branch pipeline và merge request pipeline nếu cấu hình cho phép cả hai. Vì vậy, nhóm cần chủ động xác định loại pipeline muốn chạy.

## 2. Cấu hình để GitLab tạo merge request pipeline

Để kích hoạt merge request pipeline, file `.gitlab-ci.yml` ở cấp gốc của project phải có job `rules` hoặc `workflow: rules` khớp với điều kiện:

```yaml
$CI_PIPELINE_SOURCE == "merge_request_event"
```

Có hai cách phổ biến.

### Cách 1: Dùng rules ở cấp job

Mỗi job cần chạy trong merge request pipeline khai báo điều kiện riêng:

```yaml
stages:
  - verify

lint_mr:
  stage: verify
  image: alpine:3.20
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Kiểm tra định dạng cho merge request"

unit_tests_mr:
  stage: verify
  image: alpine:3.20
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Chạy unit test cho merge request"
```

GitLab đánh giá `rules` khi tạo pipeline, theo thứ tự từ trên xuống. Khi một rule khớp, job được đưa vào hoặc bị loại khỏi pipeline tùy cấu hình của rule đó. Nếu không có rule nào khớp, job không được thêm vào pipeline.

Cách này phù hợp khi một project có nhiều loại pipeline và mỗi job có lịch chạy khác nhau. Ví dụ, job kiểm thử merge request chỉ chạy trong merge request pipeline, còn job build phát hành chỉ chạy trên nhánh mặc định hoặc tag.

### Cách 2: Dùng workflow: rules

Nếu muốn giới hạn toàn bộ pipeline chỉ được tạo cho merge request, có thể dùng `workflow: rules`:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify

mr_validation:
  stage: verify
  script:
    - echo "Xác minh thay đổi trong merge request"
```

`workflow: rules` được đánh giá trước khi GitLab tạo pipeline và trước khi đánh giá các job. Nếu không có rule nào khớp, pipeline không được tạo. Khi rule trên khớp, GitLab tạo merge request pipeline và các job phù hợp được đưa vào pipeline.

Cần đặt rule nhận diện `merge_request_event` trực tiếp trong `.gitlab-ci.yml` gốc. Chỉ khai báo rule đó bên trong một file được `include` không đáp ứng điều kiện kích hoạt merge request pipeline theo yêu cầu cấu hình của GitLab.

### Chọn cách nào?

| Nhu cầu | Cách phù hợp |
|---|---|
| Chỉ một số job chạy trong merge request pipeline | Job-level `rules` |
| Toàn bộ pipeline chỉ dành cho merge request | `workflow: rules` |
| Có cả branch pipeline và merge request pipeline | `workflow: rules` để phân chia nguồn, sau đó dùng `rules` theo từng job |
| Job chỉ chạy khi file liên quan thay đổi trong merge request | Kết hợp `rules:if` với `rules:changes` |

## 3. Sử dụng biến đặc trưng của merge request

GitLab cung cấp các predefined variables dành riêng cho merge request pipeline. Các biến này giúp script nhận diện merge request và truy cập thông tin liên quan mà không cần gọi API.

Một số biến thường dùng:

| Biến | Ý nghĩa |
|---|---|
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline; có giá trị `merge_request_event` |
| `CI_MERGE_REQUEST_IID` | Số thứ tự merge request trong project |
| `CI_MERGE_REQUEST_ID` | ID duy nhất của merge request trên GitLab instance |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Đường dẫn project chứa nhánh nguồn |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Loại merge request pipeline: `detached`, `merged_result` hoặc `merge_train` |
| `CI_MERGE_REQUEST_TITLE` | Tiêu đề merge request |
| `CI_MERGE_REQUEST_DRAFT` | Cho biết merge request có ở trạng thái draft hay không, trên phiên bản GitLab hỗ trợ biến này |

Ví dụ in thông tin ngữ cảnh:

```yaml
mr_context:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Merge request: !$CI_MERGE_REQUEST_IID"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Pipeline type: $CI_MERGE_REQUEST_EVENT_TYPE"
```

Các biến đặc trưng này chỉ có trong ngữ cảnh merge request pipeline tương ứng. Đừng giả định chúng luôn có giá trị trong branch pipeline, scheduled pipeline hoặc pipeline được tạo bằng API.

Một nhầm lẫn phổ biến là dùng `CI_COMMIT_BRANCH` để lấy nhánh nguồn trong merge request pipeline. Biến `CI_COMMIT_BRANCH` không có trong merge request pipeline. Hãy dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` và `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` khi cần hai tên nhánh.

Ngoài ra, `CI_COMMIT_SHA` cho biết commit mà pipeline đang chạy. Trong merge request pipeline dạng detached, đó là commit của nhánh nguồn. Với merged results pipeline hoặc merge train pipeline, commit chạy có thể là commit hợp nhất tạm thời. Không nên suy luận loại pipeline chỉ từ tên nhánh; hãy kiểm tra `CI_MERGE_REQUEST_EVENT_TYPE`.

## 4. Phân biệt branch pipeline, merge request pipeline và merged results pipeline

Các loại pipeline này phục vụ những câu hỏi kiểm tra khác nhau.

| Loại pipeline | Nguồn thường gặp | Nội dung được kiểm tra |
|---|---|---|
| Branch pipeline | Push commit lên nhánh; `CI_PIPELINE_SOURCE=push` | Nội dung commit của nhánh được push |
| Merge request pipeline dạng detached | Tạo hoặc cập nhật merge request; `CI_PIPELINE_SOURCE=merge_request_event` | Nội dung nhánh nguồn, không kết hợp nội dung nhánh đích |
| Merged results pipeline | Merge request với tính năng merged results được bật | Commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích |
| Merge train pipeline | Merge request tham gia hàng đợi merge train | Kết quả tích hợp theo thứ tự merge train |

### Detached merge request pipeline

Merge request pipeline thông thường chạy trên nội dung của nhánh nguồn và bỏ qua nội dung nhánh đích. Vì thế, pipeline xác nhận rằng thay đổi hiện tại của nhánh nguồn tự nó có thể build và kiểm thử trong ngữ cảnh đó.

Giả sử nhánh nguồn `feature/payment` được tạo từ `main`. Sau đó `main` nhận thêm commit mới. Detached pipeline vẫn kiểm tra nội dung nhánh nguồn của merge request, nên có thể chưa phát hiện xung đột tích hợp hoặc lỗi phát sinh từ những thay đổi mới trên `main`.

### Merged results pipeline

Merged results pipeline kiểm tra một commit hợp nhất tạm thời kết hợp nhánh nguồn và nhánh đích. Commit này không tồn tại trực tiếp trên hai nhánh, nhưng được GitLab tạo để kiểm tra kết quả hợp nhất dự kiến.

Cách này giúp phát hiện lỗi tích hợp trước khi merge, ví dụ thay đổi ở nhánh nguồn hoạt động độc lập nhưng không tương thích với API hoặc cấu trúc mới được cập nhật trên nhánh đích. Nếu hai nhánh có xung đột không thể tự động hợp nhất, GitLab không thể tạo merged result và có thể chạy merge request pipeline thông thường thay thế.

Merged results pipelines cần được bật trong cài đặt merge request của project và phụ thuộc gói dịch vụ GitLab đang sử dụng.

### Merge train pipeline

Merge train cho phép xếp nhiều merge request vào hàng đợi hợp nhất. GitLab kiểm tra kết quả tích hợp theo thứ tự dự kiến, bao gồm các thay đổi đang chờ trước đó. Mục đích là giảm nguy cơ một merge request vượt qua kiểm thử riêng nhưng làm hỏng nhánh đích khi được hợp nhất sau những thay đổi khác.

Biến `CI_MERGE_REQUEST_EVENT_TYPE` giúp nhận diện ngữ cảnh: `detached`, `merged_result` hoặc `merge_train`. Khi thiết kế job, hãy xác định kiểm thử cần chạy trên nhánh nguồn hay trên kết quả tích hợp với nhánh đích.

## 5. Chỉ chạy job khi merge request thay đổi file liên quan

Một project lớn có thể có nhiều nhóm mã nguồn. Không phải mọi thay đổi đều cần chạy mọi bộ kiểm thử. Có thể kết hợp `rules:if` và `rules:changes` để giới hạn job theo loại pipeline và các file được sửa.

Ví dụ:

```yaml
frontend_tests:
  stage: verify
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"
        - "package.json"
        - "package-lock.json"
  script:
    - cd frontend
    - npm ci
    - npm test
```

Trong ví dụ, cả hai điều kiện phải cùng khớp: pipeline phải là merge request pipeline và thay đổi phải chạm vào một trong các đường dẫn được khai báo. Với merge request pipeline, `rules:changes` so sánh thay đổi với nhánh đích của merge request.

Cách này giúp tiết kiệm runner cho những phần không bị ảnh hưởng. Tuy nhiên, phải xác định đúng phạm vi phụ thuộc. Ví dụ, nếu một file dùng chung ở thư mục `shared/` ảnh hưởng tới frontend, cần thêm đường dẫn đó vào danh sách. Nếu bỏ sót file phụ thuộc, job có thể không chạy dù thay đổi vẫn ảnh hưởng đến kết quả kiểm thử.

## 6. Tránh tạo hai pipeline cho cùng một lần push

Khi một nhánh có merge request đang mở, thao tác push có thể tạo branch pipeline và merge request pipeline. Nếu cả hai cùng chạy các job kiểm thử giống nhau, nhóm sẽ tiêu tốn runner và khó xác định pipeline nào là kết quả chính dùng cho review.

Có thể dùng `workflow: rules` để chuyển từ branch pipeline sang merge request pipeline khi nhánh có merge request đang mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - verify

verify:
  stage: verify
  script:
    - echo "Kiểm tra thay đổi"
```

Cấu hình này có ý nghĩa:

1. Nếu GitLab đang tạo merge request pipeline, cho phép pipeline chạy.
2. Nếu đang tạo branch pipeline cho nhánh có merge request mở, không tạo branch pipeline.
3. Nếu là branch pipeline và chưa có merge request mở, cho phép pipeline chạy.

Ví dụ trên chỉ mô tả nhánh và merge request pipeline. Nếu project cần pipeline cho tag, schedule hoặc nguồn khác, hãy bổ sung rule tương ứng trước khi áp dụng.

Ở lần push đầu tiên dùng để tạo merge request, branch pipeline vẫn có thể xuất hiện vì pipeline được khởi tạo trước khi merge request tồn tại. Những lần push tiếp theo có thể chuyển sang merge request pipeline theo workflow đã cấu hình.

Tránh thêm rule cuối dạng `when: always` một cách tùy tiện. Rule bao quát như vậy có thể khiến cả branch pipeline và merge request pipeline cùng chạy cho một lần push. Hãy liệt kê rõ nguồn pipeline được phép và dùng `workflow: rules` để kiểm soát ở cấp toàn pipeline.

## 7. Merge request từ fork và bảo vệ secrets

Fork là bản sao repository nằm trong project khác, thường được dùng khi cộng tác viên bên ngoài đề xuất thay đổi. Merge request từ fork có ranh giới quyền truy cập khác với merge request trong cùng project.

Theo mặc định, pipeline của merge request từ fork được tạo và chạy trong project fork. Pipeline sử dụng:

- File `.gitlab-ci.yml` từ nhánh nguồn trong fork.
- Runner, tài nguyên và cài đặt CI/CD của project fork.
- Các biến CI/CD thuộc project fork.

Pipeline trong fork không tự động có quyền truy cập các biến CI/CD của project cha.

Một thành viên có quyền phù hợp trong project cha có thể chủ động chạy merge request pipeline của fork trong project cha. Khi đó pipeline chạy trong project cha nhưng sử dụng cấu hình CI/CD từ nhánh nguồn của fork; nó có thể sử dụng tài nguyên, runner, cài đặt và biến CI/CD của project cha theo quyền của người kích hoạt.

Đây là tình huống cần kiểm tra kỹ. Mã trong merge request từ fork có thể chứa script độc hại nhằm đọc hoặc gửi secrets ra ngoài. Trước khi chạy pipeline của fork trong project cha, reviewer cần xem xét thay đổi trong `.gitlab-ci.yml`, script được gọi, dependency, cấu hình build và các file có thể thực thi trong job. Không nên kích hoạt pipeline với quyền và secrets nhạy cảm chỉ vì muốn kiểm tra nhanh.

GitLab cũng có điều kiện riêng đối với protected variables và protected runners trong merge request pipeline. Việc truy cập các tài nguyên được bảo vệ chỉ được cho phép khi đáp ứng những điều kiện như nhánh nguồn và nhánh đích đều protected, người kích hoạt có quyền push hoặc merge vào nhánh đích, và hai nhánh thuộc cùng một project. Merge request từ fork không đáp ứng điều kiện cùng project này.

Một số nguyên tắc vận hành:

- Lưu token, mật khẩu và khóa riêng trong CI/CD variables được quản lý phù hợp; không ghi secrets trực tiếp vào `.gitlab-ci.yml`.
- Chỉ cấp secrets cho job và môi trường thực sự cần chúng.
- Không để job kiểm thử mã chưa được tin cậy có quyền triển khai production.
- Ưu tiên chạy pipeline của fork trong project fork để giữ nguyên ranh giới tài nguyên.
- Nếu cần chạy trong project cha, review cấu hình và script của merge request trước khi xác nhận chạy.
- Dùng protected variables, protected runners và protected environments theo chính sách của project.

## 8. Thiết kế pipeline review trước khi merge

Một merge request pipeline thường tập trung vào xác minh thay đổi và cung cấp phản hồi cho người review. Các job có thể được tổ chức theo luồng:

```mermaid
flowchart TD
    A[Push commit lên nhánh nguồn] --> B[Merge request được tạo hoặc cập nhật]
    B --> C[GitLab kiểm tra workflow và rules]
    C --> D{Nguồn là merge_request_event?}
    D -- Không --> E[Không tạo MR pipeline]
    D -- Có --> F[Tạo merge request pipeline]
    F --> G[Lint và kiểm tra cấu hình]
    F --> H[Unit tests]
    F --> I[Kiểm tra bảo mật và dependency]
    G --> J[Tổng hợp trạng thái]
    H --> J
    I --> J
    J --> K[Kết quả hiển thị trong merge request]
    K --> L[Review và quyết định merge]
```

Ví dụ pipeline review cơ bản:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stages:
  - verify
  - test

lint:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Kiểm tra cấu trúc và định dạng"

unit_tests:
  stage: test
  image: alpine:3.20
  script:
    - echo "Chạy kiểm thử đơn vị"

dependency_review:
  stage: verify
  image: alpine:3.20
  script:
    - echo "Kiểm tra dependency"
```

Đây là ví dụ minh họa cách tổ chức job. Trong dự án thật, thay các lệnh `echo` bằng công cụ lint, test và kiểm tra dependency của ứng dụng. Các job xác minh bắt buộc nên làm pipeline thất bại khi phát hiện vấn đề. Các bước triển khai production thường được tách khỏi merge request pipeline và chỉ chạy khi mã đã được hợp nhất hoặc qua các điều kiện phát hành phù hợp.

## 9. Bài thực hành: tạo và quan sát merge request pipeline

Thực hiện trong project thử nghiệm hoặc repository mà bạn có quyền tạo nhánh và merge request.

**Bước 1 — Tạo nhánh nguồn.**

Tạo nhánh `feature/mr-validation`, chỉnh sửa một file trong repository và push commit lên GitLab.

**Bước 2 — Tạo merge request.**

Mở merge request từ `feature/mr-validation` vào nhánh đích, ví dụ `main`. Xác nhận project đã có cấu hình nhận diện `merge_request_event` trực tiếp trong `.gitlab-ci.yml`.

**Bước 3 — Quan sát pipeline.**

Mở tab **Pipelines** của merge request. Xác nhận pipeline được gắn nhãn merge request và các job có rule phù hợp được đưa vào pipeline.

**Bước 4 — Kiểm tra biến ngữ cảnh.**

Mở log job `mr_context` ở mục 3. Đối chiếu IID, nhánh nguồn, nhánh đích và loại pipeline với thông tin hiển thị trên merge request.

**Bước 5 — Push thêm commit.**

Sửa một file khác, commit và push lên nhánh nguồn. Quan sát GitLab tạo pipeline mới cho merge request. Kiểm tra xem branch pipeline có bị tạo trùng hay không.

**Bước 6 — Thử điều kiện file thay đổi.**

Thêm `rules:changes` cho một job. Chạy pipeline với thay đổi nằm trong đường dẫn được khai báo, sau đó thử thay đổi file ở đường dẫn khác. So sánh job nào xuất hiện.

**Bước 7 — Phân tích nội dung được kiểm tra.**

Xác định pipeline đang là detached hay merged result. Nếu project hỗ trợ merged results pipeline, so sánh commit được kiểm tra với commit của nhánh nguồn và kết quả hợp nhất tạm thời.

Khi hoàn thành, người học cần giải thích được:

1. Giá trị nào của `CI_PIPELINE_SOURCE` nhận diện merge request pipeline?
2. Vì sao phải khai báo rule trực tiếp trong `.gitlab-ci.yml` gốc?
3. Detached pipeline khác merged results pipeline ở nội dung commit được kiểm tra như thế nào?
4. Dùng biến nào để lấy tên nhánh nguồn và nhánh đích?
5. Vì sao push vào nhánh có merge request mở có thể tạo hai pipeline?
6. Vì sao phải review cấu hình và script trước khi chạy pipeline của fork trong project cha?

## 10. Kết luận

Merge request pipeline sử dụng nguồn `merge_request_event` để kiểm tra thay đổi trong quy trình review. GitLab cần rule phù hợp trong `.gitlab-ci.yml` gốc để tạo pipeline này. Các biến `CI_MERGE_REQUEST_*` cung cấp thông tin về merge request, nhánh nguồn, nhánh đích và loại sự kiện, giúp job thực hiện đúng bộ kiểm tra.

Detached pipeline kiểm tra nội dung nhánh nguồn; merged results pipeline kiểm tra commit hợp nhất tạm thời với nhánh đích. Khi thiết kế pipeline, hãy phân chia rõ job review, kiểm thử và phát hành, tránh tạo pipeline trùng lặp, đồng thời kiểm soát cẩn thận quyền truy cập secrets và runner khi xử lý merge request từ fork. Cấu hình đúng giúp nhóm phát hiện lỗi sớm và đưa ra quyết định merge dựa trên kết quả kiểm tra đáng tin cậy.

## Tài liệu tham khảo

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/)
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/)
- [GitLab Docs: CI/CD variables and fork projects](https://docs.gitlab.com/ci/variables/)

