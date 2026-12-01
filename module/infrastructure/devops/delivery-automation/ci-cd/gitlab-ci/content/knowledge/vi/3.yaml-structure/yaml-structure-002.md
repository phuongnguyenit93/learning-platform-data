# stages, default và variables trong cấu hình chung

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong một pipeline, nhiều job thường dùng chung thứ tự thực hiện, môi trường chạy và một số giá trị cấu hình. GitLab CI/CD cung cấp ba keyword cấp cao nhất để mô tả những phần dùng chung đó: `stages`, `default` và `variables`. `stages` xác định các chặng của pipeline; `default` cung cấp cấu hình mặc định cho từng job; `variables` khai báo các biến môi trường mặc định được truyền vào job. Hiểu rõ phạm vi của từng keyword giúp cấu hình ngắn gọn, nhất quán và dễ thay đổi khi pipeline phát triển.

Sau bài học, người học có thể thiết kế thứ tự stage, giải thích cách job nhận cấu hình từ `default`, khai báo và ghi đè biến ở cấp pipeline hoặc cấp job, đồng thời nhận diện các lỗi thường gặp khi phối hợp ba keyword này.

## 1. Ba keyword ở cấp cao nhất

Các keyword này được khai báo ở cấp gốc của file `.gitlab-ci.yml`, cùng cấp với các job:

```yaml
stages:
  - validate
  - build
  - test
  - deploy

default:
  image: alpine:3.21
  before_script:
    - echo "Bat dau job $CI_JOB_NAME"

variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"

check-config:
  stage: validate
  script:
    - echo "Kiem tra cau hinh"
```

Trong ví dụ, GitLab đọc `stages` để biết thứ tự các chặng; `default` cung cấp image và lệnh chuẩn bị dùng chung cho job; `variables` đặt hai biến môi trường ở phạm vi pipeline. Job `check-config` tham chiếu stage `validate` và nhận các giá trị mặc định phù hợp.

Có thể hình dung phạm vi như sau:

```mermaid
flowchart TD
    A[.gitlab-ci.yml] --> B[stages: thứ tự các chặng]
    A --> C[default: cấu hình mặc định cho job]
    A --> D[variables: biến môi trường dùng chung]
    B --> E[Job thuộc từng stage]
    C --> E
    D --> E
    E --> F[Runner thực thi job]
```

Ba keyword có mục đích khác nhau. `stages` điều khiển luồng pipeline; `default` đặt các giá trị cấu hình ở cấp job; `variables` cung cấp dữ liệu cấu hình cho tiến trình chạy bên trong job và cho những ngữ cảnh GitLab hỗ trợ biến.

## 2. Khai báo thứ tự bằng `stages`

`stages` nhận một danh sách tên stage. Thứ tự trong danh sách xác định thứ tự thực hiện thông thường của pipeline. Ví dụ:

```yaml
stages:
  - validate
  - build
  - test
  - package
  - deploy
```

Mỗi job có thể khai báo stage bằng keyword `stage`:

```yaml
lint:
  stage: validate
  script:
    - echo "Lint source code"

compile:
  stage: build
  script:
    - echo "Compile application"

unit-test:
  stage: test
  script:
    - echo "Run unit tests"
```

GitLab chạy các job thuộc cùng một stage song song nếu tài nguyên và runner cho phép. Theo luồng stage thông thường, stage tiếp theo bắt đầu khi các job của stage trước đã hoàn tất và không còn trạng thái thất bại chặn pipeline. Job có `allow_failure: true` có thể thất bại mà không chặn stage tiếp theo theo quy tắc của GitLab.

### Stage mặc định và stage đặc biệt

Nếu không khai báo `stages`, GitLab sử dụng thứ tự stage mặc định: `.pre`, `build`, `test`, `deploy`, `.post`. Job không khai báo `stage` được gán vào stage `test`. Vì vậy, khi tự định nghĩa danh sách stage, hãy bảo đảm các job có `stage` tương ứng với một tên đã khai báo; nếu muốn bỏ `stage` ở job thì danh sách tùy chỉnh cần có `test`.

`.pre` và `.post` là hai stage đặc biệt. Job ở `.pre` chạy trước các stage thông thường; job ở `.post` chạy sau các stage thông thường. Chúng được GitLab nhận diện sẵn, không cần thêm vào danh sách `stages` tùy chỉnh. Nếu pipeline chỉ có job thuộc `.pre` hoặc chỉ có job thuộc `.post`, GitLab không tạo pipeline để thực thi chúng.

Tên stage phải được dùng nhất quán. Ví dụ, `build` và `Build` là hai chuỗi khác nhau; nếu khai báo `stage: Build` nhưng danh sách chỉ có `build`, cấu hình không khớp. Một job tham chiếu stage không tồn tại sẽ khiến cấu hình pipeline không hợp lệ.

### Stage và `needs`

`stages` tạo thứ tự và ranh giới chờ giữa các chặng. Khi cần tối ưu thời gian, `needs` cho phép job khai báo phụ thuộc trực tiếp vào các job khác. Job có `needs` có thể bắt đầu ngay khi các phụ thuộc của nó hoàn tất, dù những job khác trong stage trước vẫn đang chạy. `needs: []` cho phép job bắt đầu ngay khi pipeline được tạo, không phải chờ stage trước.

Ví dụ, hai job kiểm thử độc lập có thể chạy sau khi build hoàn tất mà không cần chờ một job kiểm thử dài khác. Khi dùng `needs`, hãy mô tả đúng các phụ thuộc và dữ liệu artifact cần tải; đừng giả định thứ tự stage vẫn là rào chắn duy nhất cho mọi job.

```yaml
stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./test.sh
```

Trong ví dụ này, `test-app` khai báo rõ rằng nó cần `build-app` và cần artifact của job đó. Khi job build hoàn tất, job test có thể được đưa vào thực thi theo quan hệ phụ thuộc.

## 3. Cung cấp cấu hình dùng chung bằng `default`

`default` là một mapping chứa các keyword được phép dùng làm giá trị mặc định cho job. Nó giúp tránh lặp lại các thiết lập như image, `before_script`, cache, artifact, tags hoặc retry trong nhiều job.

Ví dụ:

```yaml
default:
  image: alpine:3.21
  before_script:
    - echo "Bat dau $CI_JOB_NAME"
  interruptible: true

stages:
  - validate
  - test

check-format:
  stage: validate
  script:
    - echo "Check format"

run-tests:
  stage: test
  script:
    - echo "Run tests"
```

Hai job nhận image, `before_script` và `interruptible` từ `default`, trừ khi job tự khai báo giá trị cho keyword tương ứng. Các keyword thường dùng trong `default` gồm `image`, `services`, `before_script`, `after_script`, `cache`, `artifacts`, `tags`, `retry` và `interruptible`. Chỉ đặt những keyword mà GitLab hỗ trợ trong `default`; các thuộc tính đặc thù của job như `stage` và `script` được khai báo trực tiếp trong từng job.

### Quy tắc ghi đè

Khi job khai báo cùng keyword với `default`, cấu hình ở job được ưu tiên. GitLab sao chép giá trị mặc định cho job nếu job chưa định nghĩa keyword đó. Cơ chế này không tự động ghép sâu các danh sách hoặc mapping.

Ví dụ:

```yaml
default:
  image: alpine:3.21
  before_script:
    - echo "Lenh dung chung"

job-a:
  script:
    - echo "Job A"

job-b:
  image: node:22-alpine
  before_script:
    - npm ci
  script:
    - npm test
```

`job-a` nhận image Alpine và lệnh `before_script` mặc định. `job-b` dùng image Node và danh sách `before_script` riêng; lệnh `echo` từ `default` không tự được nối vào danh sách `npm ci`. Nếu muốn job có cả hai lệnh, hãy khai báo cả hai trong `before_script` của job đó hoặc dùng một cấu trúc YAML dùng chung phù hợp.

`default` cũng không phải là cơ chế kế thừa mọi thuộc tính của pipeline. Chẳng hạn, `variables` là một keyword cấp cao nhất riêng, không được đặt bên trong `default` để tạo biến toàn cục. Hãy phân biệt cấu hình mặc định cho job với biến môi trường dùng chung.

### Kiểm soát kế thừa bằng `inherit`

Thông thường job nhận các giá trị trong `default` và các biến toàn cục. Khi một job đặc biệt không cần nhận chúng, dùng `inherit` để kiểm soát phần kế thừa:

```yaml
special-job:
  inherit:
    default: false
    variables: false
  image: alpine:3.21
  script:
    - echo "Job tu khai bao moi cau hinh can thiet"
```

`inherit: default: false` tắt việc nhận cấu hình từ `default`; `inherit: variables: false` tắt việc nhận các biến toàn cục khai báo trong `.gitlab-ci.yml`. Hai lựa chọn này độc lập. Có thể dùng danh sách thay cho `false` khi muốn chỉ nhận một số keyword mặc định hoặc một số biến nhất định. Việc tắt kế thừa không xóa cấu hình được khai báo trực tiếp trong job.

## 4. Khai báo biến dùng chung bằng `variables`

`variables` ở cấp cao nhất khai báo các biến mặc định cho job trong pipeline. GitLab đưa các giá trị này vào môi trường của job để script và những thành phần hỗ trợ biến có thể sử dụng.

```yaml
variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"
  ENABLE_REPORT: "true"

build-app:
  stage: build
  script:
    - echo "Environment: $APP_ENV"
    - echo "Output: ${OUTPUT_DIR}"
    - ./build.sh "$OUTPUT_DIR"
```

Trong shell của job, biến thường được tham chiếu bằng `$TEN_BIEN` hoặc `${TEN_BIEN}`. Cú pháp mở rộng cụ thể phụ thuộc nơi sử dụng: shell mở rộng biến trong lệnh script; một số keyword được GitLab hoặc Runner xử lý theo cơ chế riêng; không phải mọi giá trị trong `.gitlab-ci.yml` đều hỗ trợ mở rộng biến theo cùng một cách. Hãy kiểm tra quy tắc của keyword khi dùng biến trong cấu hình thay vì giả định mọi vị trí đều hoạt động như shell.

### Biến ở cấp job ghi đè biến toàn cục

Job có thể khai báo `variables` riêng. Nếu cùng tên với biến toàn cục, giá trị ở cấp job được ưu tiên trong job đó:

```yaml
variables:
  APP_ENV: "ci"
  LOG_LEVEL: "info"

deploy-staging:
  stage: deploy
  variables:
    APP_ENV: "staging"
  script:
    - echo "Deploy to $APP_ENV with log level $LOG_LEVEL"
```

Trong `deploy-staging`, `APP_ENV` có giá trị `staging`; `LOG_LEVEL` vẫn nhận giá trị `info` từ cấp pipeline. Các job khác tiếp tục nhận `APP_ENV=ci` nếu không ghi đè.

GitLab còn có biến được cấu hình trong project, group, instance, pipeline hoặc biến predefined. Khi nhiều nguồn cùng khai báo một tên, GitLab áp dụng thứ tự ưu tiên biến CI/CD. Do thứ tự này phụ thuộc loại biến và cách pipeline được khởi chạy, khi gặp giá trị không như mong đợi hãy kiểm tra nguồn biến và tài liệu về variable precedence của phiên bản GitLab đang dùng. Không nên giả định biến ở cấp cao nhất luôn thắng mọi nguồn khác.

### Kiểu dữ liệu và cách viết giá trị

Giá trị biến trong `.gitlab-ci.yml` nên được xem là chuỗi. Hãy đặt trong dấu nháy các giá trị có thể bị YAML hiểu thành boolean, số, chuỗi rỗng hoặc chứa ký tự đặc biệt:

```yaml
variables:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
  EMPTY_OPTION: ""
  API_BASE_URL: "https://example.invalid/api"
  MESSAGE: "build: release candidate"
```

Việc đặt dấu nháy giúp ý nghĩa giá trị rõ ràng và tránh YAML phân tích `false` thành boolean hoặc `3` thành số. Với chuỗi có dấu `:`, `#`, dấu nháy hoặc ký tự đặc biệt khác, hãy chọn kiểu trích dẫn YAML phù hợp. Khi dùng giá trị trong shell, vẫn cần đặt dấu nháy cho tham số để tránh tách từ hoặc diễn giải ký tự ngoài ý muốn.

### Biến cấu hình không phải kho lưu secrets

Các biến khai báo trực tiếp trong `.gitlab-ci.yml` phù hợp với giá trị cấu hình không nhạy cảm, ví dụ tên môi trường, thư mục đầu ra hoặc chế độ build. Không ghi mật khẩu, access token, private key hay thông tin xác thực vào repository. Với dữ liệu nhạy cảm, hãy dùng CI/CD variables được quản lý trong cài đặt GitLab hoặc cơ chế secrets phù hợp; thiết lập protected, masked và environment scope theo nhu cầu.

Masked variable giúp hạn chế giá trị xuất hiện nguyên dạng trong log, nhưng không ngăn script cố ý gửi dữ liệu ra ngoài hoặc biến đổi giá trị trước khi in. Protected variable chỉ được cung cấp trong những ngữ cảnh ref được bảo vệ theo quy tắc GitLab. Vì vậy, hãy giới hạn quyền sửa pipeline, kiểm soát pipeline từ fork/merge request và chỉ cấp secrets cho job thực sự cần chúng.

## 5. Kết hợp `stages`, `default` và `variables`

Ví dụ sau kết hợp cả ba keyword trong một pipeline nhỏ. Pipeline có bốn stage; các job dùng chung image và lệnh khởi đầu, ngoại trừ job build và test ghi đè image. Biến `APP_ENV` có giá trị mặc định `ci`, còn job deploy thay giá trị đó thành `production`.

```yaml
stages:
  - validate
  - build
  - test
  - deploy

default:
  image: alpine:3.21
  before_script:
    - echo "Starting $CI_JOB_NAME"

variables:
  APP_ENV: "ci"
  OUTPUT_DIR: "dist"

check-config:
  stage: validate
  script:
    - echo "Validate pipeline configuration"

build-app:
  stage: build
  image: node:22-alpine
  variables:
    NODE_ENV: "production"
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

deploy-app:
  stage: deploy
  variables:
    APP_ENV: "production"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Deploy to $APP_ENV"
```

Đọc cấu hình theo từng lớp:

1. `stages` xác định thứ tự `validate`, `build`, `test`, `deploy`.
2. `default` cung cấp Alpine và `before_script` cho job chưa ghi đè các keyword đó.
3. `variables` cung cấp `APP_ENV` và `OUTPUT_DIR` cho các job.
4. `build-app` và `test-app` thay image mặc định bằng Node. `build-app` cũng thay `before_script`, vì vậy chỉ chạy `npm ci` ở bước chuẩn bị.
5. `build-app` bổ sung `NODE_ENV` ở cấp job; `deploy-app` ghi đè `APP_ENV` thành `production` và chỉ được tạo khi điều kiện `rules` khớp.

Ví dụ tập trung minh họa cách ba keyword phối hợp. Khi áp dụng vào dự án thật, cần bảo đảm script, image, artifact, dependency và runner phù hợp với ứng dụng cũng như môi trường triển khai.

## 6. Lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Pipeline báo stage không hợp lệ | Job tham chiếu stage chưa được khai báo hoặc sai chữ hoa/thường | So sánh `stage` của từng job với danh sách `stages` |
| Job không khai báo `stage` chạy ở vị trí không mong đợi | Job được gán mặc định vào `test` | Khai báo stage rõ ràng hoặc thêm `test` vào danh sách tùy chỉnh |
| Job không nhận image hoặc `before_script` chung | Job đã khai báo cùng keyword và ghi đè giá trị mặc định | Kiểm tra cấu hình job; thêm các lệnh cần thiết vào giá trị job-level |
| Nghĩ rằng danh sách `before_script` được nối tự động | `default` không tự ghép sâu với cấu hình job | Khai báo đầy đủ danh sách cần chạy trong job hoặc dùng cấu trúc YAML dùng chung |
| Biến có giá trị khác dự kiến | Biến cùng tên đến từ cấp job, project, group, pipeline hoặc nguồn có ưu tiên cao hơn | Kiểm tra nguồn biến, phạm vi và thứ tự ưu tiên |
| Giá trị `false` hoặc `3` được hiểu sai | YAML phân tích giá trị thành boolean hoặc số | Viết giá trị biến dưới dạng chuỗi có dấu nháy |
| Secrets xuất hiện trong log hoặc repository | Dữ liệu nhạy cảm được ghi trực tiếp trong YAML hoặc script | Chuyển secrets sang CI/CD variables/secrets và giới hạn quyền truy cập |

Khi kiểm tra một pipeline, có thể lần lượt hỏi: stage nào đang chứa job và stage tiếp theo phụ thuộc vào điều gì; job nhận keyword nào từ `default` và keyword nào đã bị ghi đè; biến đang được lấy từ cấp pipeline, cấp job hay một nguồn CI/CD khác. Cách kiểm tra theo phạm vi giúp tìm ra nguyên nhân mà không phải đọc mọi dòng script ngay từ đầu.

## 7. Ghi nhớ khi thiết kế cấu hình chung

- Dùng `stages` để mô tả các chặng chính của quy trình giao phần mềm; đặt tên ngắn, rõ và nhất quán.
- Dùng `default` cho cấu hình thực thi có thể dùng chung, như image, lệnh chuẩn bị, cache hoặc tags; kiểm tra các job có ghi đè keyword hay không.
- Dùng `variables` cho tham số cấu hình không nhạy cảm cần dùng ở nhiều job; khai báo biến riêng ở job khi có khác biệt theo công việc.
- Dùng `inherit` khi một job cần giới hạn cấu hình hoặc biến được kế thừa.
- Dùng CI/CD variables hoặc cơ chế secrets phù hợp để quản lý thông tin xác thực; không lưu secrets trong repository.
- Kiểm tra file `.gitlab-ci.yml` bằng CI Lint hoặc công cụ kiểm tra cấu hình của GitLab trước khi dựa vào pipeline để phát hành.

Khi ba keyword được tổ chức đúng phạm vi, cấu hình pipeline sẽ thể hiện rõ ba quyết định: **job chạy theo thứ tự nào, job nhận môi trường mặc định ra sao và job sử dụng những giá trị cấu hình nào**. Đây là nền tảng để mở rộng pipeline sang build, kiểm thử, đóng gói và triển khai mà vẫn giữ được tính nhất quán giữa các job.
