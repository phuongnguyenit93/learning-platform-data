# Kết hợp if, changes và exists để giới hạn phạm vi chạy

Trong một repository có nhiều thành phần, không phải thay đổi nào cũng cần chạy tất cả job. Một chỉnh sửa tài liệu có thể không cần build backend; thay đổi trong thư mục frontend có thể không cần chạy kiểm thử database. Nếu mọi lần push đều kích hoạt toàn bộ pipeline, thời gian phản hồi tăng, Runner bị sử dụng cho những công việc không liên quan và nhóm khó nhận biết job nào thực sự cần thiết.

GitLab CI/CD cung cấp các điều kiện trong `rules` để chọn job theo ngữ cảnh và nội dung repository. `if` kiểm tra biểu thức hoặc biến của pipeline; `changes` kiểm tra những đường dẫn đã thay đổi; `exists` kiểm tra một đường dẫn có tồn tại trong repository hay không. Khi kết hợp các điều kiện trong cùng một rule, nhóm có thể giới hạn job vào đúng loại sự kiện, đúng phần mã được sửa và đúng thành phần có mặt trong dự án.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Nội dung tập trung vào cách kết hợp `if`, `changes` và `exists`, hiểu quy tắc AND/OR và thứ tự đánh giá, chọn ref so sánh phù hợp, rồi áp dụng vào pipeline monorepo.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của `if`, `changes` và `exists` trong `rules`.
- Phân biệt điều kiện AND trong cùng một rule với điều kiện OR giữa nhiều rule.
- Xác định cách GitLab chọn tập tin thay đổi để đánh giá `changes`.
- Dùng `compare_to` khi cần so sánh với một ref xác định.
- Kết hợp điều kiện nguồn pipeline, đường dẫn thay đổi và sự tồn tại của tệp thành phần.
- Tránh các lỗi thường gặp khiến job chạy quá nhiều, không chạy hoặc chạy trong sai ngữ cảnh.

## Ba loại điều kiện trong rules

`rules` là danh sách các quy tắc được GitLab xét theo thứ tự từ trên xuống. Mỗi rule có thể có một hoặc nhiều điều kiện. Nếu rule khớp, GitLab áp dụng thuộc tính của rule đó cho job; các rule phía sau không được xét tiếp. Nếu không có rule nào khớp, job không được thêm vào pipeline.

### if — kiểm tra ngữ cảnh và biểu thức

`if` đánh giá một biểu thức dựa trên biến CI/CD. Biểu thức thường so sánh nguồn pipeline, branch, tag, merge request hoặc biến tùy chỉnh.

~~~yaml
lint:
  stage: test
  script:
    - ./scripts/lint.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
~~~

Trong ví dụ, job chỉ được thêm vào merge request pipeline. Một số toán tử thường dùng trong biểu thức:

- `==` và `!=` để so sánh giá trị.
- `&&` và `||` để kết hợp điều kiện.
- `!` để phủ định biểu thức.
- `=~` và `!~` để kiểm tra biểu thức chính quy.
- Dấu ngoặc để làm rõ thứ tự kết hợp các biểu thức.

Ví dụ điều kiện cho branch chính hoặc tag phát hành:

~~~yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_TAG'
~~~

Điều kiện cần dùng đúng biến trong loại pipeline đang chạy. Chẳng hạn `CI_COMMIT_BRANCH` không được đặt trong tag pipeline và merge request pipeline; khi cần phân biệt nguồn sự kiện, kết hợp `CI_PIPELINE_SOURCE` với biến ref tương ứng.

### changes — kiểm tra đường dẫn đã thay đổi

`changes` khớp khi có ít nhất một đường dẫn được chỉ định thay đổi trong phạm vi so sánh mà GitLab sử dụng. Điều kiện này thường dùng để chạy job theo phần mã bị tác động.

~~~yaml
frontend_test:
  stage: test
  script:
    - npm --prefix frontend test
  rules:
    - changes:
        - frontend/**/*
    - when: never
~~~

Job trên được chọn khi có thay đổi trong `frontend`. Mẫu `**/*` giúp bao phủ các tệp ở nhiều cấp thư mục bên dưới. Đường dẫn trong `changes` được tính từ gốc repository.

Có thể khai báo nhiều đường dẫn. Chỉ cần một đường dẫn khớp thay đổi là điều kiện `changes` đạt:

~~~yaml
rules:
  - changes:
      - frontend/**/*
      - shared/ui/**/*
~~~

Điều này phù hợp khi frontend phụ thuộc vào thư viện giao diện dùng chung. Nếu thay đổi ở `shared/ui`, job frontend cũng cần chạy.

### exists — kiểm tra đường dẫn có tồn tại

`exists` khớp khi đường dẫn được chỉ định tồn tại trong repository ở ref mà GitLab dùng để đánh giá cấu hình. Điều kiện này hữu ích khi một job chỉ có ý nghĩa với thành phần hoặc công cụ có trong dự án.

~~~yaml
backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - exists:
        - backend/package.json
    - when: never
~~~

Job chỉ được chọn khi tệp `backend/package.json` tồn tại. Có thể kiểm tra nhiều đường dẫn hoặc dùng glob:

~~~yaml
rules:
  - exists:
      - backend/package.json
      - backend/pytest.ini
~~~

Trong một danh sách `exists`, chỉ cần một đường dẫn tồn tại là điều kiện này khớp. `exists` kiểm tra nội dung repository tại thời điểm tạo pipeline; nó không kiểm tra file được sinh ra trong workspace của Runner, artifact của job trước hoặc file được tải xuống trong lúc pipeline đang chạy.

## Kết hợp điều kiện: AND trong một rule, OR giữa các rule

Đây là quy tắc quan trọng nhất khi kết hợp `if`, `changes` và `exists`:

- Nhiều điều kiện đặt trong cùng một rule phải đồng thời đúng. Có thể hiểu là phép AND.
- Nhiều rule trong danh sách là các phương án thay thế. Chỉ cần một rule khớp; có thể hiểu là phép OR theo thứ tự.
- GitLab dừng ở rule đầu tiên khớp và áp dụng thuộc tính của rule đó.

Ví dụ một job backend chỉ chạy khi pipeline đến từ merge request, có thay đổi trong backend hoặc thư viện dùng chung, và repository có manifest backend:

~~~yaml
backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - backend/**/*
          - shared/**/*
      exists:
        - backend/package.json
    - when: never
~~~

Rule đầu tiên chỉ khớp khi cả ba điều kiện đều đạt:

1. Pipeline là merge request pipeline.
2. Có ít nhất một tệp trong `backend` hoặc `shared` thay đổi theo phạm vi so sánh.
3. `backend/package.json` tồn tại trong repository.

Nếu chỉ có thay đổi tài liệu, job không chạy. Nếu thay đổi nằm trong `backend` nhưng manifest backend không tồn tại, job cũng không chạy. Nếu pipeline là schedule hoặc push branch, rule đầu tiên không khớp vì điều kiện `if` sai.

Nếu muốn chạy job trong hai tình huống khác nhau, hãy viết hai rule riêng. Ví dụ: chạy khi merge request sửa backend, hoặc chạy theo lịch dù không có thay đổi:

~~~yaml
backend_check:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - backend/**/*
      exists:
        - backend/package.json
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      exists:
        - backend/package.json
    - when: never
~~~

Hai rule là hai nhánh OR. Rule thứ nhất yêu cầu đồng thời merge request, thay đổi backend và manifest tồn tại. Rule thứ hai yêu cầu schedule và manifest tồn tại; nó không yêu cầu thay đổi file.

## Hiểu đúng phạm vi so sánh của changes

`changes` không chỉ hỏi tệp có tồn tại hay không; nó cần một mốc để xác định những gì được xem là thay đổi. Mốc so sánh mặc định phụ thuộc loại pipeline.

| Ngữ cảnh pipeline | Cách so sánh thường dùng |
|---|---|
| Merge request pipeline | So sánh thay đổi của source branch với target branch của merge request |
| Branch pipeline được tạo bởi push | So sánh với commit trước đó trên branch |
| Pipeline không có push event để làm mốc, ví dụ schedule hoặc pipeline chạy từ giao diện | `changes` có thể khớp ngoài dự kiến vì không có push diff mặc định để so sánh |

Vì vậy, một job dùng `changes` có thể chạy đúng khi merge request được cập nhật nhưng lại luôn chạy trong schedule. Khi pipeline không có push event, hãy cân nhắc `compare_to` để chọn ref làm mốc so sánh.

Ví dụ so sánh branch hiện tại với branch mặc định:

~~~yaml
dependency_audit:
  stage: test
  script:
    - ./scripts/audit-dependencies.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - package-lock.json
          - services/**/package-lock.json
    - when: never
~~~

Trong ví dụ, job chỉ được chọn cho schedule khi có thay đổi so với `refs/heads/main` ở một trong các đường dẫn được liệt kê. Ref so sánh phải tồn tại và phù hợp với mục đích của pipeline. Nếu branch mặc định của dự án không phải `main`, cần thay bằng ref đúng.

Khi dùng `compare_to`, hãy cân nhắc branch mới chưa có commit chung hoặc tình huống ref được chọn không tồn tại. Xác thực cấu hình và thử với ref thực tế để chắc chắn phạm vi diff đúng như dự định.

## Dùng glob để giới hạn phạm vi tệp

`changes` và `exists` hỗ trợ mẫu glob, giúp bao phủ nhiều tệp mà không phải liệt kê từng tên. Một số mẫu thường dùng:

| Mẫu | Ý nghĩa sử dụng |
|---|---|
| `backend/*` | Các mục khớp ở ngay dưới thư mục backend |
| `backend/**/*` | Các tệp và thư mục con ở nhiều cấp bên dưới backend |
| `**/*.go` | Các tệp Go ở nhiều vị trí trong repository |
| `services/*/package.json` | Manifest ở cấp một thư mục con trực tiếp của services |
| `docs/**/*.md` | Tệp Markdown trong cây thư mục docs |

Hãy chọn mẫu đủ cụ thể để tránh chạy job ngoài phạm vi. Một mẫu quá rộng như `**/*` gần như khiến mọi thay đổi đều khớp; một mẫu quá hẹp có thể bỏ sót tệp cấu hình nằm ở thư mục con hoặc tệp dùng chung.

Tên đường dẫn và chữ hoa/chữ thường cần nhất quán với repository. Khi thay đổi cấu trúc thư mục, cập nhật các mẫu tương ứng và kiểm tra lại bằng CI Lint hoặc mô phỏng pipeline.

## Ví dụ monorepo: chạy job theo thành phần

Giả sử repository có cấu trúc:

~~~text
.
├── frontend/
│   ├── package.json
│   └── src/
├── backend/
│   ├── package.json
│   └── src/
├── shared/
│   └── contracts/
├── docs/
└── .gitlab-ci.yml
~~~

Nhóm muốn chạy kiểm thử frontend khi có thay đổi frontend hoặc hợp đồng dùng chung; kiểm thử backend khi có thay đổi backend hoặc hợp đồng dùng chung. Cả hai job chỉ phù hợp nếu manifest tương ứng tồn tại.

~~~yaml
stages:
  - test

frontend_test:
  stage: test
  script:
    - npm --prefix frontend ci
    - npm --prefix frontend test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - frontend/**/*
          - shared/contracts/**/*
      exists:
        - frontend/package.json
    - when: never

backend_test:
  stage: test
  script:
    - npm --prefix backend ci
    - npm --prefix backend test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - backend/**/*
          - shared/contracts/**/*
      exists:
        - backend/package.json
    - when: never
~~~

Kết quả mong đợi:

| Thay đổi | frontend_test | backend_test |
|---|---|---|
| Chỉ sửa `frontend/src/app.js` | Chạy nếu manifest frontend tồn tại | Không chạy |
| Chỉ sửa `backend/src/api.js` | Không chạy | Chạy nếu manifest backend tồn tại |
| Sửa `shared/contracts/schema.json` | Chạy nếu manifest frontend tồn tại | Chạy nếu manifest backend tồn tại |
| Chỉ sửa `docs/guide.md` | Không chạy | Không chạy |
| Xóa `backend/package.json` trong merge request | Không ảnh hưởng | Không chạy vì `exists` không khớp |

Ví dụ giới hạn job vào `push` và `merge_request_event`. Nếu nhóm muốn chạy theo lịch, cần thêm một rule riêng hoặc thay đổi điều kiện `if` và chọn `compare_to` phù hợp cho phần `changes`. Nếu chỉ dựa vào `changes` trong schedule, job có thể chạy ngay cả khi không có push diff.

## Kết hợp điều kiện với workflow:rules

`rules` ở cấp job quyết định job nào được đưa vào một pipeline. `workflow:rules` quyết định pipeline có được tạo hay không. Nếu `workflow:rules` loại sự kiện, các job rules không thể làm pipeline xuất hiện trở lại.

Có thể dùng điều kiện nguồn ở cấp workflow để loại các pipeline không cần thiết, rồi dùng `if`, `changes` và `exists` ở từng job để giới hạn công việc. Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

stages:
  - test

backend_test:
  stage: test
  script:
    - ./scripts/backend-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" || ($CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH)'
      changes:
        paths:
          - backend/**/*
      exists:
        - backend/package.json
    - when: never
~~~

Workflow cho phép merge request pipeline và branch push pipeline. Sau đó, job backend chỉ xuất hiện khi đúng nguồn, có thay đổi trong backend và manifest backend tồn tại. Job khác trong pipeline có thể có bộ điều kiện riêng.

Không cần lặp lại mọi điều kiện workflow trong từng job nếu pipeline đã giới hạn nguồn phù hợp. Tuy nhiên, một job có yêu cầu riêng về nguồn, thay đổi hoặc tệp tồn tại vẫn cần khai báo điều kiện tương ứng để tránh chạy sai ngữ cảnh.

## Quy tắc thứ tự và thuộc tính của rule

GitLab xét các rule từ trên xuống và dừng ở rule đầu tiên khớp. Vì vậy, các điều kiện loại trừ nên được đặt trước những điều kiện rộng hơn. Ví dụ, nếu một rule tổng quát khớp mọi push được đặt trước rule riêng cho tag, rule riêng có thể không bao giờ được xét.

`when` xác định cách job được lên lịch khi rule khớp, chẳng hạn `on_success`, `manual` hoặc `never`. `allow_failure` có thể cho phép pipeline tiếp tục khi một job tùy chọn thất bại. Các thuộc tính này thuộc về rule cụ thể đã khớp.

Một mẫu kết thúc bằng `when: never` giúp thể hiện rõ rằng job không chạy khi không có điều kiện nào trước đó phù hợp:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    changes:
      paths:
        - app/**/*
  - when: never
~~~

Ở đây, rule đầu tiên yêu cầu cả nguồn merge request và thay đổi trong app. Nếu một trong hai điều kiện không đạt, rule đầu tiên không khớp và rule cuối loại job khỏi pipeline.

## Lỗi thường gặp và cách khắc phục

### Đặt điều kiện trong các rule riêng nhưng mong chúng cùng đúng

Nếu `if`, `changes` và `exists` nằm trong ba rule riêng, GitLab xem chúng là các lựa chọn thay thế. Chỉ cần một rule khớp là job có thể được thêm vào pipeline. Nếu cần cả ba điều kiện đồng thời, đặt chúng trong cùng một rule.

### Hiểu nhầm danh sách paths là điều kiện phải khớp tất cả

Trong một khối `changes` hoặc `exists`, danh sách đường dẫn là tập lựa chọn: ít nhất một đường dẫn phù hợp là điều kiện khớp. Nếu cần nhiều tệp cụ thể cùng tồn tại, hãy dùng các rule hoặc script kiểm tra được thiết kế rõ ràng; không giả định danh sách `exists` là phép AND.

### changes luôn khớp trong schedule

Pipeline schedule không có push diff mặc định như pipeline branch. Nếu cần so sánh thay đổi, dùng `compare_to` với ref tồn tại và phù hợp, hoặc thiết kế rule theo mục đích của lịch chạy.

### exists kiểm tra nhầm file được sinh trong job

`exists` được đánh giá khi GitLab tạo pipeline, trước khi Runner thực thi job. Nó không thể kiểm tra file được tạo bởi `script`, artifact hoặc bước build trước đó. Nếu cần xác minh file sinh ra, hãy kiểm tra trong script hoặc dùng quan hệ artifact/needs phù hợp.

### Mẫu glob quá rộng hoặc quá hẹp

Mẫu quá rộng khiến job chạy khi thay đổi không liên quan; mẫu quá hẹp bỏ sót tệp. Hãy thử với các đường dẫn đại diện, bao gồm tệp ở thư mục gốc, thư mục con và cấu hình dùng chung.

### Job không chạy dù file đã thay đổi

Kiểm tra lần lượt: nguồn pipeline có khớp `if` không, ref so sánh của `changes` có đúng không, đường dẫn có đúng gốc repository không, tệp manifest có tồn tại trong ref đang xét không và có rule nào trước đó đã khớp với thuộc tính khác không.

### Job chạy trong pipeline không mong muốn

Kiểm tra các nguồn không có push event, quy tắc mặc định của `changes`, biểu thức `if` quá rộng và thứ tự rule. Nếu pipeline không nên được tạo từ nguồn đó, giới hạn bằng `workflow:rules`; nếu chỉ một job không phù hợp, giới hạn ở `rules` của job.

## Quy trình thiết kế và kiểm tra

Khi cần giới hạn một job theo nội dung thay đổi, hãy làm theo các bước:

1. Xác định thành phần hoặc công việc mà job phục vụ.
2. Chọn nguồn pipeline phù hợp bằng `if`, tránh để job chạy ở các ngữ cảnh không cần thiết.
3. Liệt kê đường dẫn ảnh hưởng đến job, bao gồm cả thư viện hoặc cấu hình dùng chung.
4. Dùng `changes` để chọn job khi có ít nhất một đường dẫn trong danh sách thay đổi.
5. Dùng `exists` nếu job chỉ có ý nghĩa khi manifest, cấu hình hoặc thành phần tương ứng tồn tại trong repository.
6. Đặt các điều kiện cần đồng thời đúng trong cùng một rule; dùng nhiều rule khi muốn mô tả các trường hợp thay thế.
7. Kiểm tra mốc so sánh của `changes`, nhất là với schedule, web, API, tag hoặc branch mới; dùng `compare_to` khi cần.
8. Đọc lại thứ tự rule và thuộc tính `when`, `allow_failure`.
9. Chạy CI Lint hoặc mô phỏng pipeline, sau đó thử các trường hợp đại diện: có thay đổi, không thay đổi, có manifest, thiếu manifest và từng nguồn pipeline.

Một bảng tình huống thử nghiệm đơn giản giúp tránh chỉ kiểm tra trường hợp thành công:

| Nguồn | Tệp liên quan thay đổi? | Manifest tồn tại? | Kết quả mong đợi |
|---|---|---|---|
| Merge request | Có | Có | Job được thêm |
| Merge request | Không | Có | Job bị bỏ qua |
| Merge request | Có | Không | Job bị bỏ qua |
| Schedule | Không có push diff | Có | Phụ thuộc `compare_to` và rule nguồn |
| Push tag | Có | Có | Chỉ chạy nếu `if` cho phép tag |

## Ghi nhớ

- `if` kiểm tra ngữ cảnh hoặc biểu thức; `changes` kiểm tra diff theo mốc so sánh; `exists` kiểm tra đường dẫn có trong repository.
- Nhiều điều kiện trong cùng một rule phải cùng đúng; nhiều rule là các lựa chọn thay thế và được xét theo thứ tự.
- Danh sách đường dẫn trong `changes` hoặc `exists` khớp khi ít nhất một mục phù hợp.
- `changes` phụ thuộc nguồn pipeline và ref so sánh. Với nguồn không có push diff mặc định, cân nhắc `compare_to`.
- `exists` được đánh giá khi tạo pipeline, không kiểm tra file do job sinh ra.
- Kết hợp `if`, `changes` và `exists` giúp giới hạn job theo nguồn, nội dung thay đổi và cấu trúc repository.
- Luôn thử cả trường hợp khớp và không khớp bằng CI Lint hoặc pipeline thực tế.

## Câu hỏi tự kiểm tra

1. Khi đặt `if`, `changes` và `exists` trong cùng một rule, GitLab kết hợp các điều kiện như thế nào?
2. Một job có hai rule: rule đầu chỉ có `changes`, rule thứ hai chỉ có `exists`. Điều gì xảy ra nếu chỉ một trong hai điều kiện khớp?
3. Vì sao `rules:changes` có thể khớp ngoài dự kiến trong pipeline schedule và khi nào nên dùng `compare_to`?
4. `rules:exists` có thể kiểm tra một file được tạo bởi job build trước đó không? Giải thích.
5. Trong monorepo, hãy đề xuất điều kiện để chỉ chạy backend tests khi backend có thay đổi, pipeline đến từ merge request và manifest backend tồn tại.

