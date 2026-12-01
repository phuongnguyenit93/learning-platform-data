# rules:changes và phạm vi so sánh thay đổi

## Mục tiêu

Sau bài này, bạn có thể dùng `rules:changes` để chỉ đưa một job vào pipeline khi những tệp liên quan đã thay đổi. Bạn sẽ xác định được GitLab so sánh thay đổi với mốc nào trong từng loại pipeline, khi nào cần đặt `compare_to` và cách tránh việc job chạy ngoài dự kiến.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Trong repository có nhiều thành phần, `rules:changes` giúp chạy kiểm thử, build hoặc đóng gói đúng phần chịu ảnh hưởng, giảm thời gian pipeline và tài nguyên runner.

## `rules:changes` kiểm tra điều gì?

`rules:changes` kiểm tra danh sách đường dẫn có thay đổi trong phạm vi so sánh mà GitLab sử dụng hay không. Nếu có ít nhất một đường dẫn khớp, điều kiện `changes` được xem là đúng. Nếu không có đường dẫn nào khớp, rule đó không khớp.

Ví dụ, job kiểm thử API chỉ cần chạy khi mã của API hoặc thư viện dùng chung thay đổi:

```yaml
api_tests:
  stage: test
  rules:
    - changes:
        - services/api/**/*
        - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Trong danh sách trên, các đường dẫn được kết hợp theo logic OR: chỉ cần một đường dẫn khớp là `changes` đúng. `when: never` là rule cuối để loại job nếu không có thay đổi phù hợp. Các rule được xét theo thứ tự; GitLab dùng rule đầu tiên khớp.

Ví dụ tối giản này cần được giới hạn nguồn nếu job cũng có thể xuất hiện trong schedule, pipeline chạy thủ công hoặc pipeline của tag. Ở các ngữ cảnh không có push diff mặc định, `changes` có thể được đánh giá là đúng dù không có tệp liên quan vừa thay đổi. Các phần sau sẽ chỉ rõ cách dùng `if` và `compare_to` để xử lý những trường hợp đó.

Đường dẫn được tính từ thư mục gốc repository. Một số mẫu thường dùng:

| Mẫu | Phạm vi khớp |
| --- | --- |
| `README.md` | Tệp README ở thư mục gốc. |
| `services/api/*` | Các mục trực tiếp trong `services/api/`. |
| `services/api/**/*` | Tệp trong `services/api/` và các thư mục con. |
| `*.md` | Tệp Markdown ở thư mục gốc. |
| `**/*.md` | Tệp Markdown ở nhiều cấp thư mục. |

Bạn có thể kết hợp `if` và `changes` trong cùng một rule. Khi đó, tất cả điều kiện trong rule phải đúng. Ví dụ sau chỉ chạy job nếu pipeline là merge request và có thay đổi trong API:

```yaml
api_mr_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Ở đây, `if` và `changes` kết hợp theo AND. Một merge request không sửa các đường dẫn trên sẽ không thêm job `api_mr_tests` vào pipeline, dù điều kiện nguồn pipeline đúng.

## GitLab so sánh thay đổi với mốc nào?

Điều quan trọng nhất khi dùng `rules:changes` là hiểu phạm vi diff mặc định. Mốc so sánh phụ thuộc loại pipeline:

| Loại pipeline | Phạm vi so sánh mặc định của `changes` |
| --- | --- |
| Merge request pipeline | So sánh các thay đổi của source branch với target branch của merge request. |
| Branch pipeline do push | So sánh commit hiện tại với commit trước đó trên branch. |
| Pipeline của branch mới | Không có commit trước đó trên branch để so sánh; `changes` mặc định được đánh giá là đúng. |
| Pipeline không gắn với sự kiện push như schedule, web, API hoặc tag | Không có push diff mặc định tương ứng; `changes` mặc định được đánh giá là đúng. |

```mermaid
flowchart TD
    A[GitLab đánh giá rules:changes] --> B{Loại pipeline?}
    B -->|Merge request| C[Diff source branch với target branch]
    B -->|Push trên branch đã có| D[Diff commit hiện tại với commit trước]
    B -->|Branch mới hoặc không có push diff| E[Đánh giá changes là true]
    C --> F[So khớp paths]
    D --> F
    E --> G[Job có thể được thêm vào pipeline]
    F --> H{Có path khớp?}
    H -->|Có| G
    H -->|Không| I[Rule không khớp]
```

Vì vậy, cùng một khai báo `changes` có thể cho kết quả khác nhau giữa merge request, push branch và schedule. Nếu bạn chỉ kiểm tra tên tệp mà bỏ qua mốc so sánh, job có thể chạy trong những pipeline không có thay đổi liên quan.

### Merge request pipeline

Trong merge request pipeline, GitLab mặc định kiểm tra thay đổi giữa source branch và target branch. Đây thường là hành vi phù hợp khi muốn kiểm thử phần thay đổi mà merge request đưa vào nhánh đích.

Ví dụ, merge request từ `feature/api-pagination` vào `main` chỉ thêm job kiểm thử API nếu diff của merge request có tệp trong `services/api/` hoặc `libs/shared/`:

```yaml
api_mr_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Không cần khai báo `compare_to` trong trường hợp thông thường này nếu bạn muốn dùng target branch của merge request làm mốc so sánh mặc định.

### Branch pipeline do push

Trong pipeline được tạo sau một lần push lên branch đã tồn tại, GitLab so sánh commit mới với commit trước đó trên cùng branch. Job chỉ được thêm nếu một đường dẫn trong danh sách đã thay đổi trong lần push đó.

```yaml
api_branch_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - services/api/**/*
        - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Quy tắc này có một trường hợp cần chú ý: pipeline của branch mới không có commit trước đó trên branch để làm mốc. Khi đó, `changes` mặc định được đánh giá là đúng và job có thể chạy ngay cả khi commit đầu tiên không sửa các đường dẫn trong danh sách.

## Dùng `compare_to` để chọn mốc so sánh

Thuộc tính `compare_to` cho phép bạn chỉ định ref dùng làm mốc so sánh thay cho mốc mặc định. Ref có thể là branch, tag hoặc commit SHA. Khi dùng `compare_to`, GitLab kiểm tra thay đổi giữa ref đang chạy pipeline và ref được chỉ định.

Cú pháp đầy đủ:

```yaml
rules:
  - changes:
      compare_to: 'refs/heads/main'
      paths:
        - services/api/**/*
        - libs/shared/**/*
```

Ví dụ, một pipeline chạy trên branch `feature/api-v2` cần kiểm tra xem branch hiện có thay đổi API nào so với `main` hay không. Bạn có thể dùng:

```yaml
feature_api_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Với cấu hình này, job chỉ được thêm khi pipeline là push trên branch không phải default branch và diff giữa branch hiện tại với `main` có tệp khớp. Nếu branch không có thay đổi trong phạm vi đó so với `main`, job bị bỏ qua.

`compare_to` cũng hữu ích cho schedule hoặc pipeline chạy thủ công. Ví dụ, schedule được cấu hình chạy trên branch `nightly` và muốn kiểm tra xem branch này có thay đổi liên quan đến API so với `main` hay không:

```yaml
nightly_api_audit:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/shared/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm run audit
```

Schedule phải nhắm tới branch `nightly` trong ví dụ này. Nếu schedule chạy trực tiếp trên `main` và cũng so sánh với `refs/heads/main`, hai ref có thể trỏ cùng nội dung nên không có thay đổi để khớp. Hãy chọn baseline phản ánh đúng câu hỏi mà job cần trả lời.

### Khi nào nên đặt `compare_to`?

- Dùng mặc định trong merge request khi muốn kiểm tra phần chênh lệch giữa source branch và target branch.
- Dùng mặc định trong branch push đã tồn tại khi muốn chạy job theo các tệp thay đổi trong commit mới.
- Dùng `compare_to` cho branch mới nếu không muốn `changes` tự động đúng chỉ vì chưa có commit trước đó.
- Dùng `compare_to` cho schedule, web, API hoặc các pipeline không có push diff mặc định khi cần so sánh với một baseline cụ thể.
- Dùng `compare_to` trong monorepo khi muốn biết một branch còn khác baseline ở thành phần nào, thay vì chỉ xét commit push gần nhất.

Đặt baseline rõ ràng và ổn định. Nếu ref baseline bị xóa hoặc không tồn tại trong project, phép so sánh có thể không hoạt động như mong đợi.

## Phạm vi `changes` và thứ tự `rules`

`rules` được GitLab đánh giá từ trên xuống dưới. Rule đầu tiên thỏa tất cả điều kiện sẽ quyết định job được thêm vào pipeline cùng thuộc tính `when` và các thiết lập liên quan. Vì vậy, thứ tự rule có thể làm thay đổi kết quả.

Ví dụ dưới đây cho phép job chạy trong merge request nếu API thay đổi, hoặc trong push branch nếu API thay đổi; các nguồn khác bị loại:

```yaml
api_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - services/api/**/*
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - services/api/**/*
    - when: never
  script:
    - cd services/api
    - npm ci
    - npm test
```

Trong mỗi rule, `if` và `changes` phải cùng đúng. Giữa các rule là lựa chọn theo thứ tự: chỉ cần một rule khớp thì GitLab dừng đánh giá các rule tiếp theo.

Đối với một monorepo, hãy liệt kê cả thành phần trực tiếp và thư viện dùng chung mà job phụ thuộc. Ví dụ, thay đổi trong `libs/shared/` có thể ảnh hưởng API, web và worker; nếu bỏ thư viện dùng chung khỏi danh sách, job kiểm thử có thể bị bỏ qua dù mã của nó chịu ảnh hưởng.

GitLab giới hạn số pattern trong một phần `rules:changes` là 50. Việc so khớp đường dẫn cũng có giới hạn kiểm tra để bảo vệ hiệu năng; khi số lần kiểm tra vượt ngưỡng 50.000, các pattern có glob được xem là khớp. Với diff rất lớn, không nên dựa vào glob để tạo một bộ lọc tuyệt đối chính xác.

## `rules:changes` quyết định job, `workflow:rules` quyết định pipeline

`rules:changes` trong job quyết định job đó có được thêm vào pipeline hay không. `workflow:rules` được đánh giá ở cấp pipeline, quyết định GitLab có tạo pipeline cho nguồn kích hoạt hiện tại hay không.

Ví dụ, nếu `workflow:rules` loại nguồn `merge_request_event`, job có `rules:changes` dành cho merge request cũng không thể xuất hiện vì pipeline merge request chưa được tạo. Khi điều tra job bị thiếu, hãy kiểm tra cả điều kiện tạo pipeline và điều kiện của job.

## Chẩn đoán các trường hợp thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| Job chạy trong schedule dù không có tệp liên quan thay đổi | Schedule không có push diff mặc định nên `changes` được đánh giá là đúng. | Đặt `compare_to` với branch, tag hoặc SHA làm baseline phù hợp. |
| Job chạy ở lần push đầu tiên của branch mới | Branch mới không có commit trước đó để so sánh. | Dùng `compare_to` nếu muốn so sánh branch mới với default branch. |
| Job không chạy trong merge request | Diff source-target không chứa path đã khai báo, hoặc `if`/`workflow:rules` không khớp. | Kiểm tra target branch, paths và các điều kiện rule. |
| Job không chạy dù có sửa mã | Path glob không bao phủ tệp, thư viện dùng chung bị bỏ sót hoặc baseline không đúng. | Kiểm tra đường dẫn từ root repository và ref trong `compare_to`. |
| Job chạy cho nhiều thành phần hơn dự kiến | Pattern quá rộng hoặc phạm vi so sánh chứa nhiều thay đổi. | Thu hẹp paths và xác định lại baseline. |
| Không thấy pipeline hoặc nhiều job bị bỏ qua | Điều kiện cấp pipeline và điều kiện cấp job đang loại nguồn hiện tại. | Kiểm tra `workflow:rules`, sau đó kiểm tra `rules` của từng job. |

Khi debug, hãy ghi lại bốn thông tin: `CI_PIPELINE_SOURCE`, branch hoặc tag đang chạy, baseline được dùng để so sánh và danh sách đường dẫn thực tế thay đổi. Bốn thông tin này giúp xác định vấn đề nằm ở nguồn pipeline, phạm vi diff hay pattern đường dẫn.

## Bài thực hành

1. Tạo hai thư mục `services/api/` và `services/web/`, mỗi thư mục có một tệp README hoặc mã nguồn thử nghiệm.
2. Tạo hai job `api_tests` và `web_tests`; dùng `rules:changes` để mỗi job chỉ chạy khi thư mục tương ứng thay đổi.
3. Tạo merge request từ branch thử nghiệm vào `main`; sửa riêng một thành phần và quan sát job nào được thêm vào pipeline.
4. Push một commit thứ hai lên branch; xác nhận phạm vi so sánh mặc định chỉ xét thay đổi của commit mới so với commit trước.
5. Tạo branch mới và quan sát `changes` mặc định; sau đó thêm `compare_to: 'refs/heads/main'` để kiểm soát baseline.
6. Tạo schedule trên branch thử nghiệm và thêm `compare_to`; xác nhận job chỉ chạy khi diff so với baseline có đường dẫn phù hợp.
7. Thay đổi một tệp trong `libs/shared/` rồi bổ sung đường dẫn này vào các job phụ thuộc để kiểm tra tác động của mã dùng chung.

Khi hoàn thành, bạn có thể thiết kế điều kiện chạy job dựa trên đúng phạm vi thay đổi. Việc chọn baseline phù hợp quan trọng ngang với việc viết glob: một pattern đúng nhưng so sánh sai ref vẫn có thể tạo ra pipeline chạy thừa hoặc bỏ sót kiểm thử cần thiết.
