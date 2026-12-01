# `rules:if` với biến, biểu thức logic và biểu thức chính quy

Trong GitLab CI/CD, `rules:if` cho phép quyết định một job có được thêm vào pipeline hay không dựa trên giá trị biến và biểu thức điều kiện. Nhờ đó, cùng một file `.gitlab-ci.yml` có thể áp dụng những luồng kiểm thử, build và triển khai khác nhau cho branch, tag, merge request hoặc các nguồn pipeline khác nhau.

Biểu thức `if` được GitLab đánh giá khi tạo pipeline, trước khi GitLab Runner thực thi `script`. Vì vậy, cú pháp của nó là ngôn ngữ biểu thức CI/CD, không phải cú pháp shell. Bài học này trình bày cách kiểm tra biến, kết hợp điều kiện logic và dùng biểu thức chính quy để chọn đúng job.

## 1. Cấu trúc cơ bản của `rules:if`

Một job có thể khai báo danh sách `rules`. Mỗi rule có thể chứa `if` để kiểm tra một biểu thức:

~~~yaml
unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run unit tests for merge requests"
~~~

GitLab duyệt các rule từ trên xuống và sử dụng rule đầu tiên khớp. Nếu biểu thức `if` đúng, job được thêm vào pipeline, trừ khi rule đó đặt `when: never`. Nếu không có rule nào khớp, job không được thêm vào pipeline.

Khi rule khớp nhưng không khai báo `when`, GitLab dùng `when` của job; nếu job cũng không khai báo thì mặc định là `on_success`. Thuộc tính `when` trong rule có ưu tiên cao hơn `when` ở cấp job.

Biểu thức thường được đặt trong dấu nháy đơn YAML và dùng dấu nháy kép cho chuỗi cần so sánh. Cách viết này giữ toàn bộ biểu thức thành một scalar và tránh YAML hiểu nhầm dấu `:` hoặc các ký tự đặc biệt:

~~~yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
~~~

## 2. Kiểm tra biến được định nghĩa và giá trị của biến

Trong biểu thức `rules:if`, biến được tham chiếu bằng cú pháp `$VARIABLE`. Có thể kiểm tra biến có tồn tại, có rỗng hay có một giá trị cụ thể.

| Biểu thức | Ý nghĩa |
| --- | --- |
| `$VARIABLE == null` | Biến chưa được định nghĩa. |
| `$VARIABLE != null` | Biến đã được định nghĩa, kể cả khi giá trị rỗng. |
| `$VARIABLE == ""` | Biến được định nghĩa nhưng có giá trị rỗng. |
| `$VARIABLE != ""` | Biến có giá trị khác chuỗi rỗng. |
| `$VARIABLE` | Biến được định nghĩa và không rỗng. |

Ví dụ, chỉ thêm job triển khai khi có biến `DEPLOY_ENV`:

~~~yaml
deploy:
  stage: deploy
  rules:
    - if: '$DEPLOY_ENV != null && $DEPLOY_ENV != ""'
  script:
    - echo "Deploy to configured environment"
~~~

Có thể dùng biểu thức rút gọn `$DEPLOY_ENV` nếu chỉ cần kiểm tra biến có giá trị khác rỗng. Tuy nhiên, khi cần phân biệt biến chưa được khai báo với biến đã khai báo nhưng rỗng, hãy dùng `null` và `""` riêng biệt.

Một chuỗi không rỗng như `"false"` hoặc `"0"` vẫn được xem là có giá trị khi dùng riêng tên biến trong biểu thức. Nếu cần kiểm tra Boolean theo quy ước của dự án, hãy so sánh chính xác với chuỗi đã thống nhất:

~~~yaml
publish-image:
  stage: package
  rules:
    - if: '$PUBLISH_IMAGE == "true"'
  script:
    - echo "Publish image"
~~~

So sánh bằng `==` và khác `!=` phân biệt chữ hoa chữ thường. Ví dụ `"Production"` khác `"production"`. Nếu cần so sánh không phân biệt hoa thường, có thể dùng regex với cờ `i`.

## 3. So sánh hai biến và kết hợp điều kiện

Có thể so sánh giá trị của hai biến trực tiếp. Biến phải nằm ở vế trái của phép so sánh:

~~~yaml
deploy-default-branch:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Deploy default branch"
~~~

Trong ví dụ, job chỉ được thêm khi branch hiện tại trùng với branch mặc định của dự án. Biến ở vế phải cũng có thể là biến CI/CD; không cần chuyển giá trị sang shell để so sánh.

Hai toán tử logic cơ bản là:

- `&&`: AND, biểu thức đúng khi cả hai vế đều đúng.
- `||`: OR, biểu thức đúng khi ít nhất một vế đúng.

Ví dụ, chỉ chạy kiểm thử tích hợp khi pipeline là merge request hoặc push lên branch mặc định, đồng thời biến `RUN_INTEGRATION` phải bằng `true`:

~~~yaml
integration-tests:
  stage: test
  rules:
    - if: '($CI_PIPELINE_SOURCE == "merge_request_event" || $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH) && $RUN_INTEGRATION == "true"'
  script:
    - echo "Run integration tests"
~~~

Dấu ngoặc đơn giúp nhóm điều kiện OR trước khi kết hợp với điều kiện AND. GitLab đánh giá biểu thức trong ngoặc trước; `&&` có độ ưu tiên cao hơn `||`. Nên dùng ngoặc khi biểu thức có nhiều toán tử để thể hiện rõ ý định và tránh đọc sai thứ tự đánh giá.

Ví dụ sau tương đương với điều kiện: branch mặc định, hoặc branch `release`, nhưng trong cả hai trường hợp đều cần biến `DEPLOY_ALLOWED` có giá trị khác rỗng:

~~~yaml
deploy:
  stage: deploy
  rules:
    - if: '($CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_BRANCH == "release") && $DEPLOY_ALLOWED'
  script:
    - echo "Deployment is allowed"
~~~

Không đặt dấu nháy chỉ quanh một phần của biểu thức đã ghép. Nếu cần dùng dấu nháy cho YAML, hãy để dấu nháy đơn bao quanh toàn bộ biểu thức, còn chuỗi literal bên trong dùng dấu nháy kép.

## 4. Phủ định điều kiện

Có thể dùng `!=` để kiểm tra hai giá trị khác nhau và `!~` để kiểm tra một chuỗi không khớp regex. Ví dụ, bỏ qua job triển khai trên branch `main`:

~~~yaml
deploy-feature:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH != "main"'
  script:
    - echo "Deploy non-main branch"
~~~

Hoặc chỉ thêm job khi tên branch không bắt đầu bằng `draft/`:

~~~yaml
review-deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH !~ /^draft\//'
  script:
    - echo "Deploy review environment"
~~~

Ở GitLab 18.11 trở lên, biểu thức còn hỗ trợ toán tử phủ định `!` để phủ định một biểu thức hoặc nhóm biểu thức, ví dụ `!$VARIABLE` hoặc `!($VARIABLE == "main")`. Khi cần tương thích với phiên bản cũ hơn, có thể dùng `!=`, `!~` hoặc sắp xếp rule với `when: never` thay cho toán tử mới này.

Lưu ý: phủ định tên biến kiểm tra biến rỗng hoặc chưa được định nghĩa, không kiểm tra chuỗi Boolean `"false"` hay số `"0"`. Để kiểm tra một giá trị cụ thể, hãy dùng phép so sánh rõ ràng, ví dụ `$FEATURE_ENABLED != "true"`.

## 5. So khớp bằng biểu thức chính quy

Toán tử `=~` kiểm tra một giá trị có khớp biểu thức chính quy hay không; `!~` kiểm tra không khớp. Mẫu regex phải được bao quanh bởi dấu gạch chéo `/.../` và được xử lý bằng cú pháp RE2.

Ví dụ chỉ chạy job trên branch có tiền tố `feature/`:

~~~yaml
feature-tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^feature\//'
  script:
    - echo "Run feature branch tests"
~~~

Regex mặc định phân biệt chữ hoa chữ thường. Có thể thêm cờ `i` ở cuối mẫu để không phân biệt hoa thường:

~~~yaml
release-check:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^release\//i'
  script:
    - echo "Run release checks"
~~~

Regex thường khớp một phần chuỗi. Nếu chỉ muốn chấp nhận toàn bộ tên branch theo một mẫu, dùng `^` ở đầu và `$` ở cuối. Ví dụ `/^release-v[0-9]+\.[0-9]+$/` khớp `release-v2.4` nhưng không khớp `test-release-v2.4-extra`.

Một số ký hiệu thường dùng trong RE2:

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `^` | Đầu chuỗi | `/^feature/` |
| `$` | Cuối chuỗi | `/hotfix$/` |
| `.` | Một ký tự bất kỳ | `/v1.0/` |
| `[abc]` | Một ký tự trong tập | `/^v[123]$/` |
| `[0-9]` | Một chữ số | `/^release-[0-9]+$/` |
| `+` | Một hoặc nhiều lần | `/^feature-.+$/` |
| `*` | Không hoặc nhiều lần | `/^hotfix-.*$/` |
| `?` | Không hoặc một lần | `/^colou?r$/` |
| `(...)` | Nhóm biểu thức | `/^(feature|bugfix)\//` |
| `\.` | Dấu chấm literal | `/^v[0-9]+\.[0-9]+$/` |

RE2 không hỗ trợ một số tính năng của các engine regex khác, trong đó có lookahead, lookbehind và backreference. Nếu mẫu cần những tính năng đó, hãy viết lại thành các nhóm và phép so khớp đơn giản được RE2 hỗ trợ.

## 6. Đưa mẫu regex vào biến CI/CD

Vế phải của `=~` hoặc `!~` có thể là một biến CI/CD chứa mẫu regex. Giá trị của biến phải bao gồm dấu `/` ở đầu và cuối:

~~~yaml
variables:
  RELEASE_BRANCH_PATTERN: '/^release-v[0-9]+\.[0-9]+$/'

release-tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ $RELEASE_BRANCH_PATTERN'
  script:
    - echo "Run release branch tests"
~~~

Trong ví dụ, `RELEASE_BRANCH_PATTERN` chứa toàn bộ regex. GitLab sử dụng giá trị đó làm mẫu để so khớp với `CI_COMMIT_BRANCH`.

Các biến nằm bên trong nội dung regex không được mở rộng thêm. Ví dụ, nếu biến `PATTERN` có giá trị `'/^$PREFIX-/'`, GitLab không thay `$PREFIX` bên trong mẫu bằng giá trị của biến `PREFIX`. Hãy lưu trọn mẫu cuối cùng trong một biến hoặc viết trực tiếp mẫu trong biểu thức.

Không dùng biến lồng nhau để tạo tên biến động trong `rules:if`. Biểu thức nên tham chiếu trực tiếp các biến CI/CD đã biết, giúp kết quả dễ dự đoán và dễ kiểm tra.

## 7. Phạm vi so khớp và các lưu ý về ref

Khi dùng regex để so khớp tên ref, GitLab chỉ so khớp phần tên branch hoặc tag. Nếu ref được hiển thị kèm đường dẫn repository, phần đường dẫn repository được so khớp theo nghĩa literal, không phải theo regex. Ký tự `@` có ý nghĩa phân tách ref với đường dẫn repository; nếu cần khớp ký tự `@` trong tên ref, dùng mã hex `\x40` trong mẫu.

Ví dụ, kiểm tra branch hoặc tag theo mẫu version:

~~~yaml
version-check:
  stage: test
  rules:
    - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
  script:
    - echo "Validate version ref"
~~~

`CI_COMMIT_REF_NAME` có thể đại diện tên branch hoặc tag. Nếu công việc chỉ dành cho tag, hãy kết hợp với `CI_COMMIT_TAG`; nếu chỉ dành cho branch, hãy kết hợp với `CI_COMMIT_BRANCH`:

~~~yaml
tag-release:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
  script:
    - echo "Release a semantic version tag"
~~~

## 8. Kết hợp `if` với các rule khác

Một rule có thể kết hợp `if` với các điều kiện như `changes` hoặc `exists`. Khi nhiều điều kiện xuất hiện trong cùng một rule, tất cả phải đúng để rule khớp. Ví dụ, chỉ chạy kiểm thử backend trong merge request khi có thay đổi trong thư mục backend:

~~~yaml
backend-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - backend/**/*
        - shared/**/*
  script:
    - echo "Run backend tests"
~~~

Ở ví dụ này, điều kiện nguồn pipeline và điều kiện thay đổi file được đánh giá cùng nhau. Nếu pipeline là merge request nhưng không có file phù hợp thay đổi, job không được thêm vào.

Hãy chú ý `rules:changes` khi dùng với pipeline không có sự kiện push tương ứng, chẳng hạn schedule hoặc pipeline chạy thủ công. Trong những trường hợp đó, cần xem xét `compare_to` để xác định ref dùng làm mốc so sánh; nếu không, `changes` có thể luôn được đánh giá là đúng.

## 9. Lỗi thường gặp và cách kiểm tra

- **Đặt biến ở vế phải của phép so sánh thông thường:** viết `$VARIABLE == $OTHER_VARIABLE`, không đảo thành `$OTHER_VARIABLE == $VARIABLE`.
- **Nhầm biến chưa định nghĩa với biến rỗng:** dùng `null` để kiểm tra chưa được định nghĩa và `""` để kiểm tra giá trị rỗng.
- **Cho rằng `"false"` là false:** đây vẫn là chuỗi không rỗng; hãy so sánh rõ với `"true"` hoặc `"false"`.
- **Thiếu dấu `/` quanh regex:** `=~` và `!~` yêu cầu mẫu regex được bao bởi dấu gạch chéo.
- **Quên neo đầu/cuối:** `/release/` có thể khớp cả `pre-release-test`; dùng `^` và `$` nếu cần khớp toàn chuỗi.
- **Dùng tính năng regex ngoài RE2:** lookaround và backreference không được hỗ trợ trong biểu thức này.
- **Mong đợi biến lồng nhau được mở rộng:** biến nằm trong nội dung regex không được mở rộng thêm; không tạo tên biến động trong biểu thức.
- **Đặt rule tổng quát trước rule cụ thể:** rule đầu tiên khớp sẽ kết thúc quá trình đánh giá; hãy sắp xếp rule theo ý định.
- **Quên rằng biểu thức chạy trước Runner:** kiểm tra kết quả rule trong CI Lint và danh sách job của pipeline, không tìm lỗi biểu thức trong shell log khi job chưa được tạo.

CI Lint giúp phát hiện lỗi cú pháp và đánh giá cấu hình trong một số ngữ cảnh. Khi kiểm tra điều kiện dựa trên biến, hãy thử các giá trị đại diện cho cả trường hợp đúng và sai, chẳng hạn branch mặc định, branch feature, tag hợp lệ, tag sai định dạng, biến rỗng và biến chưa được khai báo.

## 10. Thực hành

Tạo ba job `branch-build`, `tag-release` và `merge-request-check`. Dùng `rules:if` để job thứ nhất chỉ chạy trên branch push, job thứ hai chỉ chạy với tag theo mẫu phiên bản `vX.Y.Z`, và job thứ ba chỉ chạy trong merge request. Quan sát danh sách job khi push branch, push tag và tạo merge request.

Tiếp theo, tạo biến `DEPLOY_ALLOWED` và chỉ thêm job `deploy` khi biến có giá trị `"true"` đồng thời branch hiện tại là branch mặc định hoặc branch `release`. Thử các giá trị `true`, `false`, chuỗi rỗng và biến chưa khai báo để phân biệt các phép kiểm tra.

Cuối cùng, chuyển mẫu regex version vào biến `RELEASE_BRANCH_PATTERN`, thử bỏ dấu `/`, thêm một tiền tố không mong muốn và bật cờ `i`. Dùng CI Lint để kiểm tra cấu hình và giải thích vì sao regex cần delimiter, vì sao anchor thay đổi kết quả và vì sao GitLab dùng RE2 cho `rules:if`.

## Tài liệu tham khảo

- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
