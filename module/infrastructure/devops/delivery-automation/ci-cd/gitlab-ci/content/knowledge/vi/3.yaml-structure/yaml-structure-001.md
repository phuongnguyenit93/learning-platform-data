# Cấu trúc `.gitlab-ci.yml` và các từ khóa cấp cao

GitLab CI/CD đọc file `.gitlab-ci.yml` trong repository để biết pipeline cần được tạo trong trường hợp nào, gồm những job nào và các job được tổ chức ra sao. File này sử dụng cú pháp YAML, một định dạng văn bản biểu diễn dữ liệu theo cấu trúc khóa–giá trị, danh sách và các nhóm lồng nhau.

Khi thiết kế pipeline, cần phân biệt hai lớp cấu hình. **Từ khóa cấp cao** đặt ở đầu file để định nghĩa cách tổ chức chung, chẳng hạn `stages`, `workflow`, `variables`, `default` và `include`. **Job** cũng được khai báo ở cấp đầu file, nhưng mỗi job có tên riêng và chứa các từ khóa mô tả công việc như `script`, `stage`, `rules`, `artifacts` hoặc `needs`. Phân biệt đúng hai lớp này giúp cấu hình dễ đọc, tránh đặt nhầm từ khóa và kiểm soát được luồng build, kiểm thử, đóng gói và triển khai.

## 1. Vị trí và cấu trúc tổng thể

Trong một project GitLab thông thường, file `.gitlab-ci.yml` nằm ở thư mục gốc của repository. File được quản lý bằng Git như mã nguồn ứng dụng, vì vậy thay đổi cấu hình được ghi nhận trong commit và có thể được xem xét qua merge request.

Một file CI/CD thường có cấu trúc như sau:

```yaml
# Các thiết lập áp dụng cho toàn pipeline hoặc nhiều job
include:
  - local: '/ci/shared-jobs.yml'

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - build
  - deploy

variables:
  APP_ENV: "test"

default:
  image: node:22-alpine
  before_script:
    - npm ci

# Các job cụ thể của pipeline
lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Đây là ví dụ minh họa các phần chính. Để chạy được nguyên trạng, repository cần có file `/ci/shared-jobs.yml`, `package-lock.json` và các script tương ứng trong `package.json`. Nếu chưa dùng cấu hình dùng chung, có thể bỏ phần `include` và giữ các phần còn lại.

Các mục ở đầu file đều là các nút của một YAML mapping cấp cao nhất. Một số tên như `stages`, `workflow` và `variables` được GitLab dành riêng để cấu hình pipeline. Những tên khác như `lint`, `unit_tests` và `build_app` là tên job do nhóm phát triển đặt. Tên job phải duy nhất trong cấu hình sau khi các file include được kết hợp.

## 2. Những quy tắc YAML cần nắm

YAML dựa vào khoảng trắng để thể hiện cấu trúc. Thụt lề nhất quán là điều bắt buộc để parser xác định khóa nào thuộc nhóm nào.

### Khóa và giá trị

Một khóa và giá trị thường được viết theo dạng `key: value`:

```yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
```

`variables` là khóa cấp cao; `APP_ENV` và `LOG_LEVEL` là các khóa con. Hai biến nằm cùng một mức thụt lề nên có cùng cấp trong mapping.

### Danh sách

Danh sách dùng dấu gạch ngang `-` cho từng phần tử:

```yaml
stages:
  - verify
  - build
  - deploy

script:
  - npm ci
  - npm run build
```

Các phần tử phải thẳng hàng. Trong ví dụ này, `script` là một danh sách gồm hai lệnh; runner thực thi chúng theo thứ tự.

### Chuỗi nhiều dòng và dấu nháy

Chuỗi có thể viết trên một dòng hoặc nhiều dòng. Dấu `|` giữ ký tự xuống dòng trong khối văn bản; dấu `>` gộp các dòng thành một chuỗi có khoảng trắng:

```yaml
script:
  - |
    echo "Bắt đầu kiểm tra"
    npm run lint
    echo "Hoàn tất"
```

Nên đặt chuỗi trong dấu nháy khi giá trị chứa ký tự có ý nghĩa đặc biệt với YAML, chẳng hạn dấu `:`, `#`, ký tự ngoặc hoặc biểu thức điều kiện. Ví dụ:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
```

Trong biểu thức `if`, dấu nháy đơn bên ngoài giúp YAML giữ nguyên biểu thức; dấu nháy kép bên trong là một phần của biểu thức so sánh.

### Thụt lề và lỗi cú pháp thường gặp

- Dùng dấu cách để thụt lề; không dùng tab.
- Các khóa cùng cấp phải có cùng mức thụt lề.
- Phần tử danh sách phải được đặt dưới đúng khóa chứa danh sách.
- Không đặt `script` ngang hàng với tên job nếu `script` là cấu hình của job đó.
- Tránh khai báo lặp cùng một khóa ở cùng cấp vì dễ gây nhầm lẫn và có thể làm cấu hình bị từ chối.
- Chú thích bắt đầu bằng `#` khi ký tự này nằm ngoài chuỗi được trích dẫn.

Ví dụ sai do `script` không nằm bên trong job:

```yaml
unit_tests:
stage: verify
script:
  - npm test
```

Ví dụ đúng:

```yaml
unit_tests:
  stage: verify
  script:
    - npm test
```

GitLab phải phân tích được YAML trước khi đánh giá ý nghĩa CI/CD. Vì vậy, một file có cấu trúc thụt lề sai có thể khiến pipeline không được tạo, dù các lệnh bên trong hoàn toàn hợp lệ.

## 3. Từ khóa cấp cao thường dùng

Các từ khóa sau thường xuất hiện ở cấp đầu file và định hình pipeline trước khi GitLab xét từng job.

| Từ khóa | Vai trò | Ghi nhớ |
|---|---|---|
| `include` | Nạp cấu hình từ file hoặc nguồn khác. | Dùng để chia cấu hình thành các phần có thể tái sử dụng. |
| `workflow` | Quyết định khi nào pipeline được tạo. | `workflow: rules` chạy ở cấp pipeline. |
| `stages` | Khai báo các giai đoạn và thứ tự mặc định của chúng. | Job thuộc một stage; các stage chạy theo thứ tự. |
| `variables` | Khai báo biến mặc định cho pipeline và các job. | Giá trị ở cấp job có thể ghi đè biến cùng tên ở cấp cao hơn theo quy tắc ưu tiên của GitLab. |
| `default` | Đặt cấu hình job dùng chung. | Một job chỉ nhận giá trị mặc định cho khóa mà job đó chưa tự khai báo. |
| `spec` | Khai báo đặc tả, chẳng hạn inputs cho CI/CD component. | Thường gặp khi xây dựng cấu hình dùng chung có tham số. |

### `include`: chia sẻ và tái sử dụng cấu hình

`include` cho phép nạp cấu hình CI/CD từ các nguồn khác để file chính gọn hơn và nhiều project có thể dùng chung mẫu. Các dạng thường gặp gồm:

- `local`: file khác trong cùng repository.
- `project`: file trong repository của một project GitLab khác.
- `remote`: file YAML qua URL.
- `template`: mẫu CI/CD do GitLab cung cấp.
- `component`: CI/CD component được tham chiếu theo địa chỉ component và phiên bản.

Ví dụ nạp một file dùng chung trong cùng repository:

```yaml
include:
  - local: '/ci/security-jobs.yml'
  - local: '/ci/container-build.yml'
```

Các file được include sẽ được kết hợp với cấu hình của project. Nếu một khóa được khai báo ở nhiều nơi, GitLab áp dụng quy tắc hợp nhất cấu hình; giá trị trong file cấu hình chính có thể ghi đè phần tương ứng từ file được include. Với các danh sách như `script` hoặc `rules`, không nên giả định rằng GitLab tự nối hai danh sách; khi trùng khóa, danh sách có thể được thay thế theo quy tắc merge. Hãy kiểm tra cấu hình đã hợp nhất khi cần hiểu chính xác kết quả.

Khi include từ project khác hoặc URL, nên cố định `ref` hoặc phiên bản cụ thể để thay đổi ở nguồn dùng chung không âm thầm làm thay đổi pipeline của project đang sử dụng.

### `workflow`: quyết định tạo pipeline

`workflow` nằm ở cấp pipeline. Nó cho phép xác định những sự kiện nào được phép tạo pipeline, thường thông qua `workflow: rules`.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never
```

GitLab xét các rule theo thứ tự và sử dụng rule đầu tiên khớp. Ví dụ trên cho phép pipeline merge request và pipeline gắn với branch; các trường hợp còn lại bị loại bởi rule cuối `when: never`.

`workflow: rules` khác với `rules` của job. Workflow quyết định có tạo pipeline hay không. Khi pipeline đã được tạo, `rules` của từng job quyết định job đó có được đưa vào pipeline và chạy trong điều kiện nào. Vì vậy, khi không thấy pipeline, hãy kiểm tra `workflow`; khi có pipeline nhưng thiếu một job, hãy kiểm tra `rules` của job tương ứng.

### `stages`: sắp xếp các giai đoạn

`stages` khai báo danh sách stage theo thứ tự thực thi. Một pipeline đơn giản có thể dùng:

```yaml
stages:
  - verify
  - build
  - package
  - deploy
```

Các job cùng stage có thể chạy song song nếu có runner phù hợp. Stage tiếp theo thường bắt đầu sau khi các job cần thiết ở stage trước thành công. GitLab cũng hỗ trợ hai stage đặc biệt `.pre` và `.post`: job thuộc `.pre` chạy ở đầu pipeline, còn job thuộc `.post` chạy ở cuối.

Nếu không khai báo `stages`, GitLab dùng các stage mặc định `build`, `test` và `deploy`, cùng hai stage đặc biệt `.pre` và `.post`. Tên stage trong thuộc tính `stage` của job phải khớp với tên đã khai báo hoặc một stage mặc định.

### `variables`: giá trị cấu hình dùng chung

`variables` ở cấp cao khai báo các biến môi trường mặc định được truyền cho job:

```yaml
variables:
  APP_ENV: "test"
  IMAGE_TAG: "$CI_COMMIT_SHORT_SHA"
```

Job có thể ghi đè biến cùng tên:

```yaml
build_app:
  stage: build
  variables:
    APP_ENV: "build"
  script:
    - echo "Building for $APP_ENV"
```

GitLab còn có biến được định nghĩa trong project, group, instance, biến predefined và biến truyền khi chạy pipeline. Khi cùng tên xuất hiện ở nhiều phạm vi, GitLab áp dụng thứ tự ưu tiên biến riêng. Vì vậy, không nên cho rằng giá trị trong file luôn là giá trị cuối cùng; hãy kiểm tra nguồn và phạm vi của biến khi kết quả khác dự kiến.

Thông tin nhạy cảm như token, mật khẩu và khóa truy cập cần được lưu trong CI/CD variables hoặc secret manager được tích hợp, với phạm vi, masking và protected phù hợp. Không ghi giá trị bí mật trực tiếp vào `.gitlab-ci.yml`, mã nguồn hay log. Có thể khai báo tên biến trong YAML, nhưng giá trị bí mật nên được cấp qua cơ chế quản lý bí mật.

### `default`: thiết lập chung cho job

`default` giúp tránh lặp lại những thiết lập giống nhau ở nhiều job. Ví dụ:

```yaml
default:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
```

Các job sẽ nhận `image`, `before_script` và `cache` mặc định nếu không tự khai báo khóa tương ứng. Nếu một job tự định nghĩa `before_script`, giá trị ở job thay cho giá trị mặc định của khóa đó; GitLab không tự nối hai danh sách lệnh. Quy tắc này cũng có nghĩa `default` không phải cơ chế merge mọi trường của job.

`default` thường dùng cho các thiết lập như `image`, `services`, `before_script`, `after_script`, `cache`, `artifacts`, `tags` và `retry`. Chỉ đưa vào `default` những thiết lập thật sự phù hợp với phần lớn job; các công việc đặc biệt có thể khai báo riêng.

### `spec`: đầu vào cho cấu hình tái sử dụng

`spec` được dùng trong các cấu hình có đặc tả, đặc biệt khi xây dựng CI/CD component có tham số đầu vào. Ví dụ đơn giản về một input:

```yaml
spec:
  inputs:
    job_stage:
      default: test
---
component_job:
  stage: $[[ inputs.job_stage ]]
  script:
    - echo "Run reusable component job"
```

Phần `---` phân tách phần khai báo spec với phần cấu hình CI/CD. Người dùng component có thể truyền giá trị input để tái sử dụng cấu hình trong các ngữ cảnh khác nhau. Với pipeline thông thường, người viết thường tập trung vào `workflow`, `stages`, `variables`, `default` và các job; `spec` sẽ cần thiết khi phát triển cấu hình dạng component.

## 4. Phân biệt từ khóa cấp cao và từ khóa của job

Một số từ khóa có thể xuất hiện ở nhiều cấp hoặc có tên gần giống nhau. Hãy dựa vào vị trí và chức năng để hiểu đúng.

| Từ khóa | Ở cấp cao | Bên trong job |
|---|---|---|
| `variables` | Giá trị mặc định dùng chung cho job trong pipeline. | Biến riêng cho job, có thể ghi đè biến cùng tên. |
| `image` | Cách cũ để đặt image chung; cấu hình mới nên dùng `default: image`. | Image dùng để tạo môi trường cho job với executor hỗ trợ. |
| `services` | Có thể dùng thiết lập service chung; cấu hình mới nên dùng `default: services`. | Các service phụ trợ như database mà job cần truy cập. |
| `before_script` | Có thể đặt lệnh chuẩn bị chung; cấu hình mới nên dùng `default: before_script`. | Các lệnh chạy trước phần `script` của job. |
| `cache` | Có thể đặt cache chung; cấu hình mới nên dùng `default: cache`. | Chính sách và đường dẫn cache riêng cho job. |
| `stages` | Khai báo danh sách stage của pipeline. | Không phải khóa cấu hình job; job dùng `stage` để chọn một stage. |
| `workflow` | Điều khiển việc tạo pipeline. | Không phải khóa job; job dùng `rules` để điều khiển điều kiện xuất hiện/chạy. |

Các cấu hình toàn cục kiểu cũ như `image`, `services`, `before_script` và `cache` vẫn có thể gặp trong repository hiện hữu. Với cấu hình mới, nên gom các thiết lập dùng chung vào `default` để thể hiện rõ đó là giá trị mặc định của job.

## 5. Các từ khóa thường gặp bên trong job

Job được khai báo bằng tên do nhóm phát triển chọn ở cấp cao nhất. Nội dung bên trong job xác định công việc cần làm, thời điểm chạy và kết quả cần giữ lại.

| Từ khóa | Ý nghĩa |
|---|---|
| `stage` | Stage mà job thuộc về. |
| `script` | Một hoặc nhiều lệnh runner thực thi. |
| `rules` | Điều kiện xác định job có được đưa vào pipeline và cách chạy. |
| `needs` | Khai báo phụ thuộc trực tiếp để điều phối job theo DAG và có thể tải artifact từ job phụ thuộc. |
| `artifacts` | Lưu đầu ra của job để tải xuống hoặc chuyển cho job khác. |
| `cache` | Tái sử dụng dữ liệu giữa các lần chạy nhằm giảm thời gian chuẩn bị. |
| `tags` | Chọn runner có đủ tag tương ứng để nhận job. |
| `services` | Khởi chạy dịch vụ phụ trợ cho job, ví dụ database hoặc Docker-in-Docker khi được cấu hình phù hợp. |
| `environment` | Gắn job với môi trường như staging hoặc production. |
| `when` | Điều khiển thời điểm job chạy, chẳng hạn `on_success`, `on_failure`, `always` hoặc `manual`. |

Một job tối thiểu thường cần có `script` hoặc cơ chế tương đương để xác định công việc. Ví dụ:

```yaml
unit_tests:
  stage: verify
  script:
    - npm test
```

Tên job `unit_tests` là khóa cấp cao nhất do người viết đặt. `stage` và `script` nằm thụt vào bên trong nên là cấu hình của job đó. Nếu thêm `rules`, `artifacts` hay `needs`, các khóa này cũng phải nằm trong cùng job.

## 6. Tái sử dụng cấu hình bằng hidden job, `extends` và YAML anchor

Khi nhiều job có cấu hình tương tự, có thể tạo mẫu để tránh sao chép lặp lại.

### Hidden job và `extends`

Tên job bắt đầu bằng dấu chấm, ví dụ `.node_base`, là hidden job. GitLab không đưa hidden job vào pipeline như một công việc độc lập. Job khác có thể kế thừa cấu hình bằng `extends`:

```yaml
.node_base:
  image: node:22-alpine
  before_script:
    - npm ci

lint:
  extends: .node_base
  stage: verify
  script:
    - npm run lint

unit_tests:
  extends: .node_base
  stage: verify
  script:
    - npm test
```

GitLab hợp nhất cấu hình từ job cha và job con theo quy tắc của `extends`. Các mapping có thể được hợp nhất, trong khi danh sách thường được thay thế bởi danh sách ở job con. Vì thế, nếu job con định nghĩa lại `before_script`, cần đưa vào danh sách mới mọi lệnh chuẩn bị mà job vẫn cần.

### YAML anchor và alias

YAML hỗ trợ anchor (`&`) và alias (`*`) để tái sử dụng một phần cấu trúc trong cùng tài liệu YAML:

```yaml
.common:
  script: &common_script
    - npm ci
    - npm run lint

lint:
  stage: verify
  script: *common_script
```

Anchor và alias được YAML xử lý khi phân tích file. Chúng hữu ích cho đoạn cấu hình ngắn, nhưng chỉ có phạm vi trong tài liệu YAML nơi chúng được định nghĩa; không thể tạo anchor ở một file rồi tham chiếu trực tiếp từ file include khác. Với cấu hình job phức tạp hoặc cần kế thừa nhiều thuộc tính, `extends` thường dễ đọc hơn.

## 7. Ví dụ tổng hợp một pipeline

Ví dụ dưới đây kết hợp các từ khóa cấp cao và job trong một pipeline Node.js. Ví dụ giả định repository có `package-lock.json`, các script `lint`, `test`, `build` trong `package.json`, và runner phù hợp với image `node:22-alpine`.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - when: never

stages:
  - verify
  - build
  - deploy

variables:
  APP_ENV: "test"
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm"

default:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

lint:
  stage: verify
  script:
    - npm run lint

unit_tests:
  stage: verify
  script:
    - npm test

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  script:
    - echo "Replace this line with the staging deployment command"
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: true
    - when: never
```

Luồng xử lý của ví dụ:

1. `workflow: rules` cho phép tạo pipeline khi có merge request hoặc khi có branch; các nguồn khác không khớp sẽ không tạo pipeline.
2. `stages` đặt thứ tự `verify`, `build`, rồi `deploy`.
3. `variables` khai báo môi trường ứng dụng và vị trí cache npm dùng chung.
4. `default` cung cấp image, lệnh chuẩn bị và cache mặc định cho các job.
5. `lint` và `unit_tests` chạy trong stage `verify`; khi các job cần thiết hoàn tất thành công, pipeline chuyển sang stage `build`.
6. `build_app` tạo thư mục `dist/` và lưu nó thành artifact trong một tuần.
7. `deploy_staging` chỉ xuất hiện như một job thủ công tùy chọn trên branch mặc định. Lệnh `echo` là chỗ giữ chỗ; cần thay bằng lệnh triển khai thực tế trước khi sử dụng.

Ví dụ tập trung vào cấu trúc và cách các từ khóa phối hợp. Một quy trình phát hành thực tế còn cần cấu hình runner, biến bí mật, quyền triển khai, môi trường bảo vệ và chiến lược xử lý artifact phù hợp.

## 8. Cách kiểm tra và đọc cấu hình

Khi xem một `.gitlab-ci.yml` mới hoặc xử lý lỗi, hãy đọc theo thứ tự sau:

1. **Kiểm tra YAML**: xem thụt lề, dấu `:`, danh sách và dấu nháy có đúng không.
2. **Xác định nguồn cấu hình**: tìm `include` để biết pipeline còn nhận cấu hình từ đâu.
3. **Kiểm tra điều kiện tạo pipeline**: đọc `workflow: rules` và xác định sự kiện hiện tại có khớp không.
4. **Đọc thứ tự stage**: xem `stages` và ghi nhận các giai đoạn mà job sẽ tham gia.
5. **Tìm thiết lập dùng chung**: kiểm tra `variables` và `default`, sau đó xem job nào ghi đè các giá trị đó.
6. **Đọc từng job**: xem `stage`, `script`, `rules`, `needs`, `tags`, `artifacts` và `environment`.
7. **Xem cấu hình sau khi hợp nhất**: nếu có nhiều file include hoặc kế thừa, kiểm tra kết quả hợp nhất để hiểu chính xác job cuối cùng.

GitLab cung cấp CI Lint để kiểm tra cú pháp và tính hợp lệ của cấu hình CI/CD; công cụ này cũng có thể hiển thị cấu hình đã được mở rộng từ include. Nên dùng CI Lint hoặc chức năng tương ứng trong giao diện GitLab trước khi merge thay đổi cấu hình quan trọng. Kiểm tra cú pháp không thay thế việc chạy thử pipeline, vì một file hợp lệ vẫn có thể tham chiếu sai runner, thiếu biến, thiếu dependency hoặc chạy lệnh thất bại.

## 9. Những nhầm lẫn thường gặp

- **Đặt `script` ở cấp cao nhất**: `script` là từ khóa của job, phải nằm bên trong một job có tên.
- **Nhầm `workflow: rules` với `rules` của job**: workflow quyết định có pipeline; rules của job quyết định job có xuất hiện trong pipeline.
- **Nhầm `stages` với `stage`**: `stages` là danh sách stage cấp pipeline; `stage` là một thuộc tính của job để chọn stage.
- **Cho rằng `default` hợp nhất mọi cấu hình**: giá trị mặc định chỉ được áp dụng khi job chưa khai báo khóa tương ứng.
- **Cho rằng `include` tự nối các danh sách trùng khóa**: cần hiểu quy tắc hợp nhất; danh sách có thể bị thay thế.
- **Đưa secret vào `variables` trong file**: file YAML được quản lý bằng Git; bí mật cần được cấp qua cơ chế CI/CD variables hoặc secret manager.
- **Cho rằng YAML hợp lệ nghĩa là pipeline chắc chắn thành công**: cú pháp đúng chỉ là bước đầu; job vẫn cần runner, quyền, biến và môi trường phù hợp.

## 10. Ghi nhớ

Hãy xem `.gitlab-ci.yml` như một bản mô tả có cấu trúc: các từ khóa cấp cao định hình pipeline và cấu hình dùng chung; các job ở cùng cấp khai báo công việc cụ thể; các từ khóa bên trong job quyết định lệnh, điều kiện, phụ thuộc và đầu ra. Khi đọc file, trước tiên hãy xác định `include`, `workflow`, `stages`, `variables` và `default`, sau đó lần lượt đọc từng job. Cách đọc này giúp tổ chức pipeline dễ bảo trì và tạo nền tảng để tự động hóa kiểm thử, build, đóng gói và triển khai an toàn.
