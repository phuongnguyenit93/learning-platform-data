# Phân biệt quy tắc hiện hành với cấu hình `only/except` cũ

Trong GitLab CI/CD, mỗi job có thể được giới hạn theo branch, tag, merge request, loại sự kiện hoặc những file thay đổi. Trước đây, `.gitlab-ci.yml` thường dùng hai từ khóa `only` và `except` để mô tả các điều kiện này. GitLab hiện đánh dấu `only/except` là cú pháp cũ (deprecated) và khuyến nghị dùng `rules` cho cấu hình mới.

`rules` giúp mô tả điều kiện linh hoạt hơn, kết hợp điều kiện với hành vi của job và kiểm soát thứ tự đánh giá trong một danh sách thống nhất. Khi bảo trì repository cũ, người học vẫn cần hiểu `only/except` để đọc đúng pipeline hiện có và chuyển đổi sang `rules` mà không vô tình thay đổi loại pipeline được chạy.

## 1. `only` và `except` dùng để làm gì?

Hai từ khóa cũ được khai báo bên trong một job:

- `only` xác định những ref hoặc điều kiện mà job được phép chạy.
- `except` xác định những ref hoặc điều kiện mà job không được chạy.

Ví dụ, job kiểm thử chỉ chạy trên branch `main` và các branch phát hành, đồng thời loại trừ pipeline theo lịch:

```yaml
unit_tests:
  stage: test
  script:
    - npm test
  only:
    - main
    - /^release\/.+$/
  except:
    - schedules
```

Trong ví dụ, `only` là danh sách cho phép. `except` loại bỏ những trường hợp khớp với danh sách từ chối. Nếu một ref thỏa mãn `only` nhưng nguồn pipeline thuộc `schedules`, job vẫn không chạy.

`only/except` là điều kiện ở cấp job. Chúng không phải cổng quyết định tạo pipeline cho toàn project. Nếu mục tiêu là quyết định sự kiện nào được phép tạo pipeline, hãy dùng `workflow: rules` ở cấp cao nhất.

## 2. Những dạng điều kiện thường gặp trong cấu hình cũ

`only/except` có thể kiểm tra ref, nguồn pipeline, biến hoặc thay đổi file. Các dạng thường gặp gồm:

| Dạng legacy | Ý nghĩa | Cách biểu đạt hiện nay |
|---|---|---|
| `only: [main]` | Chỉ chạy trên ref `main`. | `rules:if` kiểm tra branch hoặc ref tương ứng với ý định ban đầu. |
| `only: [branches]` | Chỉ chọn branch refs. | `rules:if` kiểm tra biến branch và nguồn pipeline theo mục tiêu. |
| `only: [tags]` | Chỉ chọn tag refs. | `rules:if` kiểm tra `CI_COMMIT_TAG`. |
| `only: [merge_requests]` | Chỉ chạy trong merge request pipeline. | `rules:if` kiểm tra `CI_PIPELINE_SOURCE`. |
| `only: [schedules]` | Chỉ chạy trong pipeline theo lịch. | `rules:if` kiểm tra nguồn `schedule`. |
| `except: [schedules]` | Loại trừ pipeline theo lịch. | Rule khớp `schedule` với `when: never`. |
| `only:variables` | Chạy khi biểu thức biến khớp. | `rules:if`. |
| `only:changes` | Chạy khi file được chỉ định thay đổi. | `rules:changes`. |

Ngoài tên branch và tag, cú pháp legacy có các selector đặc biệt như `api`, `external`, `pipelines`, `pushes`, `triggers` và `web`. Khi chuyển đổi, cần xác định selector đang mô tả ref hay nguồn pipeline để chọn đúng biến tương ứng; không nên thay mọi selector bằng một điều kiện branch chung.

### Regex trong ref

`only/except` có thể nhận biểu thức chính quy để chọn tên ref. Ví dụ:

```yaml
deploy_release:
  script:
    - ./ci/deploy.sh
  only:
    - /^release\/.+$/
```

Trong `rules`, có thể biểu đạt điều kiện branch bằng toán tử regex `=~`:

```yaml
deploy_release:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_REF_NAME =~ /^release\/.+$/'
```

`CI_COMMIT_REF_NAME` cho biết tên branch hoặc tag ref. Nếu cấu hình cũ chỉ nhắm đến branch, dùng `CI_COMMIT_BRANCH` để giới hạn đúng branch; biến này không có giá trị trong merge request pipeline. Nếu job cần chạy trong ngữ cảnh MR, hãy bổ sung điều kiện phù hợp với MR thay vì giả định biến branch luôn tồn tại.

## 3. Hành vi mặc định dễ gây nhầm lẫn

Trong cấu hình legacy, nếu một job không khai báo `only` hoặc `except`, GitLab áp dụng mặc định tương đương:

```yaml
only:
  - branches
  - tags
except:
  - merge_requests
```

Điều này có nghĩa job cũ không tự động xuất hiện trong merge request pipeline chỉ vì không có bộ lọc. Đây là một nguyên nhân phổ biến khiến nhóm thấy job chạy khi push branch nhưng lại không thấy job trong MR pipeline.

Khi một job dùng `rules`, cách xử lý khác: GitLab đánh giá danh sách rule từ trên xuống; nếu không có rule nào khớp, job không được thêm vào pipeline. Không có bộ lọc `rules` ngầm tương đương với mặc định `only: branches, tags` và `except: merge_requests`.

Khi chuyển một job legacy không có selector tường minh sang `rules`, cần quyết định rõ job nên chạy trên branch, tag, merge request hay các nguồn khác. Đừng sao chép một điều kiện đơn lẻ mà quên hành vi mặc định của cấu hình cũ.

## 4. `rules` hiện hành hoạt động như thế nào?

`rules` là danh sách điều kiện đặt trong từng job. GitLab đánh giá theo thứ tự và sử dụng rule đầu tiên khớp. Một rule có thể chứa `if`, `changes`, `exists` và các thuộc tính điều khiển job.

```yaml
unit_tests:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
```

Trong ví dụ:

1. Pipeline theo lịch bị loại trước.
2. Branch mặc định được phép chạy job.
3. Merge request pipeline cũng được phép chạy job.
4. Các trường hợp còn lại không đưa job vào pipeline.

Trong một rule, nếu có nhiều điều kiện như `if` và `changes`, tất cả điều kiện đó phải cùng khớp. Giữa các rule, GitLab xét lần lượt và dừng ở rule đầu tiên khớp.

Một số thuộc tính thường dùng:

| Thuộc tính | Vai trò |
|---|---|
| `if` | Kiểm tra biểu thức biến, branch, tag hoặc nguồn pipeline. |
| `changes` | Kiểm tra các đường dẫn file thay đổi. |
| `exists` | Kiểm tra file hoặc đường dẫn có tồn tại trong repository hay không. |
| `when` | Chọn cách chạy job như `on_success`, `on_failure`, `always`, `manual`, `delayed` hoặc `never` theo ngữ cảnh được hỗ trợ. |
| `allow_failure` | Xác định thất bại của job có được phép mà không chặn pipeline hay không. |
| `variables` | Gán biến cho job khi rule khớp. |
| `needs` | Điều chỉnh dependency của job khi rule khớp. |

Nếu không rule nào khớp, job bị bỏ qua khỏi pipeline. Vì vậy, một danh sách allowlist thường kết thúc bằng `- when: never` để thể hiện rõ các trường hợp còn lại bị loại.

## 5. Chuyển đổi từ `only/except` sang `rules`

Chuyển đổi đúng cần giữ nguyên ý nghĩa nghiệp vụ của job. Trước tiên, ghi lại job đang chạy trên ref nào, nguồn pipeline nào được cho phép, điều kiện nào bị loại và hành vi mặc định nào đang được áp dụng. Sau đó mới chuyển từng điều kiện thành rule.

### Chỉ chạy trên branch `main`

Cấu hình cũ:

```yaml
deploy_main:
  script:
    - ./ci/deploy.sh
  only:
    - main
```

Cấu hình dùng `rules`:

```yaml
deploy_main:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

Điều kiện này chọn branch `main`. Nếu chỉ muốn push pipeline, có thể bổ sung `CI_PIPELINE_SOURCE == "push"`; nếu muốn hỗ trợ pipeline web hoặc schedule trên branch đó, cần giữ các nguồn đó trong chính sách.

### Chỉ chạy trong merge request pipeline

Cấu hình cũ:

```yaml
review_app:
  script:
    - ./ci/deploy-review.sh
  only:
    - merge_requests
```

Cấu hình dùng `rules`:

```yaml
review_app:
  script:
    - ./ci/deploy-review.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Điều kiện `merge_request_event` nhận diện MR pipeline. Không thay bằng `CI_COMMIT_BRANCH`, vì biến đó không được đặt trong MR pipeline.

### Loại trừ pipeline theo lịch

Cấu hình cũ:

```yaml
run_checks:
  script:
    - ./ci/check.sh
  only:
    - branches
    - tags
  except:
    - schedules
    - merge_requests
```

Cấu hình cũ này cho phép branch và tag refs, đồng thời loại schedule và merge request. Cấu hình `rules` tương đương về ý định:

```yaml
run_checks:
  script:
    - ./ci/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH || $CI_COMMIT_TAG'
```

Rule đầu loại schedule; rule thứ hai chọn branch và tag refs. MR pipeline không khớp điều kiện branch/tag này. Nếu cấu hình cũ có thêm `only` hoặc các điều kiện khác, phải chuyển chúng thành rule riêng thay vì dùng một rule cho phép quá rộng.

### Kết hợp `only` và `except`

Cấu hình cũ:

```yaml
unit_tests:
  script:
    - npm test
  only:
    - main
    - /^release\/.+$/
  except:
    - schedules
```

Cấu hình dùng `rules`:

```yaml
unit_tests:
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == "main"'
    - if: '$CI_COMMIT_BRANCH =~ /^release\/.+$/'
    - when: never
```

Các rule từ chối phải đặt trước rule cho phép có phạm vi rộng. Ví dụ trên giả định `main` và `release/*` là tên branch, chọn các branch đó và loại lịch chạy. Nếu cấu hình legacy dùng regex ref để khớp cả branch lẫn tag, hãy dùng `CI_COMMIT_REF_NAME` thay cho `CI_COMMIT_BRANCH`. Nếu project còn cần tag pipeline hoặc MR pipeline, hãy thêm điều kiện tương ứng sau khi xác định chính sách mong muốn.

### Chuyển `only:variables` sang `rules:if`

Cấu hình cũ:

```yaml
publish_preview:
  script:
    - ./ci/publish-preview.sh
  only:
    variables:
      - $PUBLISH_PREVIEW == "true"
```

Cấu hình dùng `rules`:

```yaml
publish_preview:
  script:
    - ./ci/publish-preview.sh
  rules:
    - if: '$PUBLISH_PREVIEW == "true"'
```

Biến cần tồn tại ở thời điểm GitLab đánh giá rule. Biến được tạo trong `script` của job không thể dùng để quyết định job có được đưa vào pipeline hay không.

### Chuyển `only:changes` sang `rules:changes`

Cấu hình cũ:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  only:
    changes:
      - frontend/**/*
      - package.json
```

Cấu hình dùng `rules`:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  rules:
    - changes:
        - frontend/**/*
        - package.json
```

`rules:changes` phụ thuộc vào ngữ cảnh so sánh diff. Với pipeline không được kích hoạt bởi push, chẳng hạn pipeline theo lịch, pipeline web hoặc một số pipeline tag, điều kiện `changes` có thể được đánh giá là đúng do không có push diff thông thường để so sánh. Khi cần so sánh với một ref cụ thể, dùng `compare_to`:

```yaml
frontend_tests:
  script:
    - npm run test:frontend
  rules:
    - changes:
        paths:
          - frontend/**/*
          - package.json
        compare_to: 'refs/heads/main'
```

Chọn `compare_to` theo nhánh nền của quy trình. Sau khi chuyển đổi, cần thử với push, merge request, schedule và tag để xác nhận kết quả đúng với mục tiêu.

## 6. Không trộn `only/except` với `rules` trong cùng một job

Không khai báo đồng thời `only/except` và `rules` trong cùng một job. GitLab không cho phép kết hợp hai cơ chế này trong một job; hãy chuyển toàn bộ điều kiện của job sang một kiểu thống nhất.

Ví dụ không nên dùng:

```yaml
unit_tests:
  script:
    - npm test
  only:
    - main
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Hãy chọn một cơ chế cho mỗi job và chuyển toàn bộ điều kiện của job đó sang `rules` khi hiện đại hóa. Trong giai đoạn chuyển đổi nhiều job, tránh để một số job dùng `only/except` còn các job khác dùng `rules` nếu chúng phải phối hợp trên cùng loại pipeline. Các kiểu lọc khác nhau có thể khiến branch pipeline và merge request pipeline chứa tập job khác nhau, gây chạy trùng hoặc thiếu kiểm tra.

## 7. Phân biệt điều kiện job với điều kiện tạo pipeline

`only/except` và `rules` là các bộ lọc ở cấp job. `workflow:rules` hoạt động ở cấp pipeline:

| Cấu hình | Phạm vi | Câu hỏi được trả lời |
|---|---|---|
| `only/except` | Một job, cú pháp legacy. | Job có được chạy theo ref/điều kiện cũ không? |
| `rules` | Một job, cú pháp hiện hành. | Job có được đưa vào pipeline và chạy theo điều kiện nào? |
| `workflow:rules` | Toàn pipeline. | Sự kiện hiện tại có được phép tạo pipeline không? |

Ví dụ:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

unit_tests:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
```

Workflow cho phép tạo pipeline từ MR hoặc push branch. Sau đó `unit_tests` được chọn theo rule của chính job. Nếu workflow từ chối sự kiện, các rule của job không được xét vì pipeline không được tạo.

## 8. Tránh tạo pipeline trùng lặp khi chuyển đổi

Một cấu hình legacy có thể vô tình tạo branch pipeline và merge request pipeline cho cùng một thay đổi. Khi chuyển sang `rules`, hãy xem lại chính sách ở cấp pipeline thay vì chỉ chuyển từng job một cách máy móc.

Ví dụ ưu tiên MR pipeline khi branch đã có merge request mở, đồng thời giữ branch pipeline cho branch chưa có MR:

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

Rule MR được xét trước để cho phép MR pipeline. Push branch có MR mở bị loại khỏi branch pipeline; push branch chưa có MR vẫn được phép. Tag pipeline được xử lý riêng. Đây là chính sách cấp pipeline nên dùng `workflow:rules`, không dùng `only/except` trong từng job để cố điều khiển toàn bộ project.

## 9. Quy trình hiện đại hóa cấu hình cũ

Khi gặp `.gitlab-ci.yml` sử dụng `only/except`, hãy thực hiện theo trình tự:

1. Liệt kê từng job dùng `only` hoặc `except`.
2. Ghi lại ref, nguồn pipeline, biến và đường dẫn thay đổi mà job đang kiểm tra.
3. Xác định job có đang phụ thuộc vào mặc định `branches`, `tags` và loại trừ `merge_requests` hay không.
4. Viết các điều kiện tương đương bằng `rules:if`, `rules:changes` hoặc `rules:exists`.
5. Sắp xếp rule từ điều kiện từ chối cụ thể đến điều kiện cho phép; nhớ rằng rule đầu tiên khớp quyết định kết quả.
6. Nếu cần kiểm soát pipeline ở cấp project, bổ sung hoặc điều chỉnh `workflow:rules` riêng.
7. Kiểm tra cấu hình bằng CI Lint và thử các loại pipeline thực tế.

Ma trận thử nghiệm nên bao gồm các trường hợp phù hợp với project:

| Tình huống | Điều cần xác nhận |
|---|---|
| Push branch thông thường | Job có xuất hiện đúng branch và đúng điều kiện không? |
| Push branch mặc định | Job build hoặc deploy có tuân theo chính sách không? |
| Push tag | Job phát hành có được chọn, job kiểm thử branch có bị chọn nhầm không? |
| Tạo/cập nhật merge request | Các job cần thiết có xuất hiện trong MR pipeline không? |
| Schedule | Các job định kỳ có được cho phép hoặc loại trừ đúng không? |
| Run pipeline qua giao diện/API | Các nguồn thủ công có nằm trong chính sách không? |
| Thay đổi file thuộc và không thuộc phạm vi | `changes` có chọn job chính xác không? |

CI Lint kiểm tra cú pháp và cấu hình đã mở rộng, nhưng không thay thế việc chạy thử từng nguồn pipeline. Một biểu thức có thể hợp lệ nhưng chọn sai job do biến không tồn tại trong ngữ cảnh đó hoặc do thứ tự rule chưa đúng.

## 10. Những nhầm lẫn thường gặp

- **Cho rằng `only/except` đã bị xóa khỏi GitLab**: đây là cú pháp legacy bị đánh dấu deprecated; repository cũ vẫn có thể gặp và cần được đọc đúng.
- **Cho rằng `only` và `except` kiểm soát toàn pipeline**: chúng lọc từng job; `workflow:rules` mới quyết định sự kiện có tạo pipeline.
- **Quên mặc định loại trừ MR**: job legacy không có bộ lọc thường mặc định chạy trên branch và tag, ngoại trừ merge request pipeline.
- **Chuyển `only: main` thành điều kiện push-only mà không kiểm tra nguồn cũ**: có thể vô tình loại các pipeline web hoặc nguồn khác từng được phép trên ref đó.
- **Dùng `CI_COMMIT_BRANCH` để nhận diện MR**: biến này không được đặt trong MR pipeline; hãy dùng `CI_PIPELINE_SOURCE`.
- **Đặt rule cho phép rộng trước rule từ chối**: rule rộng có thể khớp trước và làm điều kiện phía dưới không được xét.
- **Trộn `only/except` và `rules` trong một job**: hãy chuyển toàn bộ job sang một cơ chế thống nhất.
- **Chuyển `only:changes` mà không xét nguồn pipeline**: `rules:changes` có thể cần `compare_to` khi không có push diff thông thường.

## 11. Ghi nhớ

`only/except` là cách lọc job cũ theo ref và điều kiện; GitLab hiện khuyến nghị dùng `rules`. Khi chuyển đổi, hãy giữ nguyên ý nghĩa của branch, tag, MR, nguồn pipeline, biến và file thay đổi; đặc biệt kiểm tra mặc định legacy loại trừ merge request pipeline. `rules` đánh giá từ trên xuống và dùng rule đầu tiên khớp, còn `workflow:rules` kiểm soát việc tạo pipeline ở cấp tổng thể. Chuyển đổi có kiểm tra từng nguồn pipeline sẽ giúp cấu hình dễ bảo trì và tránh thay đổi ngoài ý muốn trong quy trình kiểm thử, build và phát hành.
