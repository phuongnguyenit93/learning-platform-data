# Định nghĩa job và đặt tên tránh xung đột từ khóa

Trong GitLab CI/CD, mỗi job là một đơn vị công việc được mô tả bằng một khóa ở cấp cao nhất của file `.gitlab-ci.yml` và một nhóm thuộc tính YAML nằm bên dưới khóa đó. Tên job giúp GitLab nhận diện công việc, hiển thị trạng thái và log trong giao diện, đồng thời cho phép các job khác tham chiếu đến nó khi cần thiết.

Khi viết cấu hình, cần phân biệt tên job với các từ khóa cấu hình cấp cao nhất mà GitLab đã dành riêng. Nếu dùng một từ khóa dành riêng làm tên job, GitLab có thể hiểu mục đó là cấu hình pipeline thay vì một công việc cần thực thi. Bài học này giải thích cấu trúc một job, cách chọn tên rõ nghĩa và cách tránh các xung đột thường gặp.

## 1. Cấu trúc YAML của một job

File `.gitlab-ci.yml` là một tài liệu YAML. Ở cấp cao nhất, file chứa các mục cấu hình pipeline và các định nghĩa job. Một job thông thường có dạng:

```yaml
job-name:
  stage: build
  script:
    - echo "Bat dau build"
    - echo "Build hoan tat"
```

Trong ví dụ này:

- `job-name` là tên job, được khai báo như một khóa YAML ở cấp cao nhất.
- `stage` là thuộc tính của job, xác định job thuộc giai đoạn nào.
- `script` là thuộc tính của job, chứa các lệnh mà GitLab Runner sẽ thực thi.
- Các dòng `stage` và `script` được thụt vào bên dưới tên job để thể hiện chúng thuộc cấu hình của job đó.

Tên job và các thuộc tính của job nằm ở hai cấp khác nhau. Đây là điểm quan trọng khi đọc hoặc sửa YAML: thụt lề sai có thể biến một thuộc tính thành một mục cấp cao nhất, khiến GitLab diễn giải cấu hình khác với dự định.

Ví dụ hoàn chỉnh với hai job:

```yaml
stages:
  - build
  - test

compile-app:
  stage: build
  script:
    - echo "Compile application"

unit-tests:
  stage: test
  script:
    - echo "Run unit tests"
```

Ở đây, `stages` là cấu hình cấp cao nhất khai báo thứ tự giai đoạn. `compile-app` và `unit-tests` cũng ở cấp cao nhất, nhưng chúng là tên hai job. Các thuộc tính của từng job được thụt vào bên dưới tên tương ứng. GitLab chạy job thuộc stage `build` trước stage `test` theo thứ tự đã khai báo.

## 2. Phân biệt từ khóa cấu hình và tên job

GitLab CI/CD có các từ khóa cấu hình cấp cao nhất để điều khiển cách tạo và thực thi pipeline. Một số từ khóa thường gặp là:

| Từ khóa | Vai trò ở cấp cao nhất |
| --- | --- |
| `stages` | Khai báo danh sách và thứ tự các stage. |
| `variables` | Khai báo biến môi trường mặc định cho pipeline. |
| `workflow` | Quy định điều kiện tạo pipeline. |
| `include` | Nạp cấu hình từ file hoặc dự án khác. |
| `default` | Khai báo các thiết lập mặc định cho job. |
| `image` | Khai báo image mặc định cho môi trường job. |
| `services` | Khai báo các service mặc định đi kèm job. |
| `before_script` | Khai báo các lệnh chạy trước `script` của job. |
| `after_script` | Khai báo các lệnh chạy sau `script` của job. |
| `cache` | Khai báo thiết lập cache mặc định. |

Các mục này có ý nghĩa riêng trong cấu hình GitLab. Chẳng hạn, `image` ở cấp cao nhất thiết lập môi trường container mặc định; `variables` ở cấp cao nhất khai báo các biến cho pipeline. Chúng không phải tên job.

Ví dụ sau có một cấu hình `image` và một job tên `build-container`:

```yaml
image: alpine:3.20

build-container:
  script:
    - echo "Build trong Alpine"
```

GitLab hiểu `image` là từ khóa cấu hình mặc định và `build-container` là job. Nếu mục tiêu là tạo một job để kiểm tra image, hãy đặt tên như `check-container-image` hoặc `build-container-image` thay vì đặt tên job là `image`.

Danh sách từ khóa dành riêng có thể thay đổi theo phiên bản GitLab và bao gồm nhiều mục hơn các ví dụ trên. Khi chọn tên, hãy kiểm tra tài liệu từ khóa CI/CD của phiên bản GitLab đang sử dụng và tránh dùng nguyên tên từ khóa cấp cao nhất làm tên job.

## 3. Chọn tên job rõ nghĩa và ổn định

Tên job xuất hiện trong danh sách pipeline, trang chi tiết job và log. Các cấu hình khác cũng có thể tham chiếu tên job, ví dụ `needs` dùng để khai báo quan hệ phụ thuộc. Vì vậy, tên nên mô tả được hành động và phạm vi công việc.

Một số quy ước hữu ích:

- Dùng tên thể hiện hành động và đối tượng, chẳng hạn `compile-app`, `lint-source`, `unit-tests` hoặc `publish-image`.
- Dùng một quy ước nhất quán trong toàn bộ repository, ví dụ chữ thường và dấu gạch nối `-` để phân tách từ.
- Thêm ngữ cảnh khi có nhiều biến thể, chẳng hạn `test-linux`, `test-windows`, `deploy-staging` và `deploy-production`.
- Giữ tên đủ ngắn để dễ đọc trong giao diện, nhưng đủ cụ thể để phân biệt các công việc.
- Tránh tên quá chung như `job1`, `step2`, `run` hoặc tên không phản ánh công việc thực tế.
- Tránh dùng tên của các từ khóa cấu hình cấp cao nhất như `image`, `stages`, `variables` hoặc `workflow`.

Ví dụ về cách cải thiện tên:

| Tên khó hiểu | Tên rõ nghĩa hơn |
| --- | --- |
| `job1` | `compile-backend` |
| `test` | `unit-tests-api` |
| `deploy` | `deploy-staging` |
| `cache` | `warm-dependency-cache` |
| `image` | `build-container-image` |

`build`, `test` hoặc `deploy` vẫn có thể là tên job trong trường hợp chúng không trùng từ khóa dành riêng; đây cũng là các tên stage thường dùng. Tuy nhiên, để người đọc không nhầm tên job với tên stage, nên dùng tên mô tả rõ hành động hơn khi pipeline có nhiều công việc.

## 4. Tránh xung đột giữa tên job và từ khóa dành riêng

Không dùng nguyên từ khóa cấu hình cấp cao nhất làm tên job. Ví dụ, `variables` được GitLab dùng để khai báo biến; nếu muốn có một job kiểm tra biến, hãy đặt tên `validate-variables`:

```yaml
variables:
  APP_ENV: "test"

validate-variables:
  script:
    - echo "APP_ENV is configured"
```

Trong cấu hình này, `variables` là phần khai báo biến pipeline. `validate-variables` là job thực thi lệnh. Việc đặt hai mục ở cấp cao nhất là đúng vì chúng có hai tên và hai mục đích riêng.

Một số cách đặt tên an toàn theo mục đích:

| Từ khóa cấu hình | Tên job có thể dùng |
| --- | --- |
| `image` | `check-container-image` |
| `services` | `test-with-database-service` |
| `stages` | `validate-stage-order` |
| `variables` | `validate-variables` |
| `include` | `check-included-config` |
| `workflow` | `verify-pipeline-workflow` |
| `cache` | `warm-dependency-cache` |

Không cần đổi tên từ khóa cấu hình chuẩn. Hãy giữ nguyên từ khóa GitLab định nghĩa và chỉ chọn tên khác cho job do dự án tạo ra.

## 5. Quy tắc YAML khi đặt tên

Tên job là một khóa trong tài liệu YAML, vì vậy cú pháp YAML cũng ảnh hưởng đến cách tên được đọc. Với tên đơn giản như `compile-app`, có thể viết trực tiếp. Nếu tên chứa dấu cách hoặc ký tự có ý nghĩa cú pháp trong YAML, hãy đặt tên trong dấu nháy để YAML hiểu toàn bộ nội dung là một chuỗi.

Ví dụ:

```yaml
"release:production":
  stage: deploy
  script:
    - echo "Deploy production release"
```

Tên `release:production` được đặt trong dấu nháy để dấu hai chấm thuộc về tên job, không bị YAML hiểu là dấu phân tách khóa và giá trị. Dù có thể đặt tên theo cách này, quy ước chữ thường và dấu gạch nối thường dễ đọc và ít gây nhầm lẫn hơn.

Ngoài ra, cần chú ý các điểm sau:

- Dùng dấu cách để thụt lề YAML, không dùng tab.
- Các thuộc tính như `stage`, `script`, `rules` và `artifacts` phải nằm bên trong job nếu chúng mô tả cấu hình riêng của job.
- Không khai báo lặp cùng một khóa job trong cùng tài liệu YAML. Hai job độc lập phải có hai tên khác nhau.
- Tránh dùng các giá trị YAML đặc biệt như `true`, `false`, `null` hoặc `nil` làm tên job không có dấu nháy, vì YAML có thể diễn giải chúng thành giá trị Boolean hoặc null thay vì chuỗi.
- Không đặt dấu `#` trong tên không có dấu nháy nếu phần sau có thể bị YAML hiểu là chú thích.

Ví dụ cấu hình sai do thụt lề:

```yaml
compile-app:
stage: build
script:
  - echo "Compile application"
```

Trong ví dụ này, `stage` và `script` không được thụt vào bên dưới `compile-app`, nên cấu trúc không còn thể hiện đúng một job có hai thuộc tính. Cấu hình đúng là:

```yaml
compile-app:
  stage: build
  script:
    - echo "Compile application"
```

## 6. Job ẩn dùng làm mẫu cấu hình

GitLab hỗ trợ mục cấu hình có tên bắt đầu bằng dấu chấm (`.`). Đây là **hidden job**: GitLab không đưa mục này vào pipeline như một job thực thi độc lập. Hidden job thường được dùng làm mẫu để các job khác kế thừa cấu hình thông qua `extends`.

Ví dụ:

```yaml
.test-template:
  image: alpine:3.20
  before_script:
    - echo "Prepare test environment"

unit-tests:
  extends: .test-template
  stage: test
  script:
    - echo "Run unit tests"
```

`.test-template` là cấu hình mẫu ẩn. `unit-tests` là job được thực thi và kế thừa thiết lập từ mẫu. Tên bắt đầu bằng dấu chấm có chủ đích khác với tên job thông thường; không dùng dấu chấm chỉ để trang trí tên nếu muốn job xuất hiện và chạy trong pipeline.

Khi dùng `extends`, nên đặt tên mẫu thể hiện vai trò như `.node-job-template`, `.docker-build-template` hoặc `.test-template`. Job thực thi nên có tên riêng, mô tả công việc cụ thể.

## 7. Kiểm tra cấu trúc và tên job

Trước khi commit, hãy rà soát các điểm sau:

1. Mỗi job thực thi có một tên riêng, mô tả được công việc.
2. Tên job không trùng với từ khóa cấu hình cấp cao nhất của GitLab.
3. Tên job nằm ở cấp cao nhất; các thuộc tính của job được thụt vào đúng cấp.
4. Giá trị `stage` của job khớp với một stage đã khai báo hoặc với stage mặc định của GitLab.
5. Job thông thường có `script` chứa lệnh hợp lệ với môi trường Runner.
6. Các tham chiếu đến tên job ở cấu hình khác, chẳng hạn `needs`, được cập nhật nếu tên job thay đổi.

Có thể dùng CI Lint trong GitLab để kiểm tra cú pháp và tính hợp lệ của cấu hình. CI Lint giúp phát hiện nhiều lỗi cấu trúc và từ khóa, nhưng không thay thế việc chạy pipeline trên Runner để xác nhận lệnh trong `script` hoạt động đúng.

## 8. Thực hành

Tạo file `.gitlab-ci.yml` với hai job `compile-app` và `unit-tests`, lần lượt thuộc stage `build` và `test`. Thêm từ khóa `variables` ở cấp cao nhất để khai báo `APP_ENV`, sau đó tạo job `validate-variables` để in thông báo kiểm tra biến. Quan sát cách các mục cấp cao nhất và các job cùng tồn tại trong một tài liệu YAML.

Tiếp theo, thử đổi tên `validate-variables` thành `variables` và dùng CI Lint để quan sát xung đột với từ khóa cấu hình. Khôi phục tên `validate-variables`, rồi đổi `compile-app` thành một tên có dấu hai chấm được đặt trong dấu nháy, ví dụ `"build:backend"`. Kiểm tra cấu hình lần nữa và xác nhận tên job được GitLab nhận diện như một chuỗi.

Cuối cùng, tạo hidden job `.test-template` chứa một `image` hoặc `before_script`, sau đó cho `unit-tests` kế thừa bằng `extends`. Chạy pipeline và xác nhận hidden job không xuất hiện như một job thực thi riêng, còn `unit-tests` vẫn được chạy với cấu hình kế thừa.
