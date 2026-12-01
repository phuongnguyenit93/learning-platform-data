# YAML anchor và phạm vi hiệu lực trong một tệp

Khi một repository có nhiều job dùng chung image, lệnh chuẩn bị môi trường hoặc biến cấu hình, việc chép lại cùng một đoạn YAML ở nhiều nơi dễ tạo ra sai khác. Một job được cập nhật nhưng job khác vẫn giữ cấu hình cũ có thể khiến pipeline chạy không nhất quán.

YAML cung cấp **anchor** và **alias** để đặt tên cho một nút dữ liệu rồi tham chiếu lại nút đó ở nơi khác trong cùng một tài liệu YAML. Với cấu hình GitLab CI/CD, bạn có thể dùng chúng để tái sử dụng mapping hoặc danh sách lệnh trong file **.gitlab-ci.yml**. Hiểu phạm vi của anchor giúp tránh lỗi khi tách cấu hình sang các file được **include**.

## 1. Anchor và alias là gì?

Anchor đánh dấu một giá trị YAML bằng tên bắt đầu với dấu **&**. Alias tham chiếu lại giá trị đó bằng dấu **\***.

~~~yaml
message: &build_message "Build completed"
summary: *build_message
~~~

Trong ví dụ, **&build_message** gắn tên **build_message** cho chuỗi **Build completed**. Dòng **summary** dùng **\*build_message** để nhận cùng giá trị. Sau khi YAML được phân tích, cả hai khóa đều có giá trị chuỗi như nhau; anchor và alias là cú pháp YAML, không phải biến môi trường hoặc tính năng thực thi của shell.

Anchor có thể gắn vào nhiều kiểu dữ liệu YAML như chuỗi, mapping hoặc sequence. Trong **.gitlab-ci.yml**, hai trường hợp hữu ích nhất là:

- Tái sử dụng một mapping chứa các thuộc tính job bằng anchor kết hợp merge key **<<**.
- Tái sử dụng một sequence như danh sách **script**, **before_script** hoặc **tags** bằng alias.

Anchor cần được khai báo trước khi alias tham chiếu đến nó. Tên anchor phân biệt chữ hoa và chữ thường; hãy dùng tên ngắn nhưng mô tả đúng mục đích để người đọc nhận ra nội dung đang được dùng chung.

## 2. Tái sử dụng mapping bằng merge key

Merge key **<<** đưa các cặp khóa và giá trị từ một mapping đã được gắn anchor vào mapping hiện tại. Cách này phù hợp để dùng chung image, thiết lập chuẩn bị môi trường hoặc các thuộc tính job.

~~~yaml
stages:
  - test

.node_defaults: &node_defaults
  image: node:22-alpine
  before_script:
    - npm ci

unit_tests:
  <<: *node_defaults
  stage: test
  script:
    - npm run test:unit

integration_tests:
  <<: *node_defaults
  stage: test
  script:
    - npm run test:integration
~~~

Đọc cấu hình theo thứ tự:

1. **.node_defaults** là hidden job vì tên bắt đầu bằng dấu chấm; GitLab không tạo job thực thi riêng cho cấu hình mẫu này.
2. **&node_defaults** gắn anchor vào mapping gồm **image** và **before_script**.
3. **unit_tests** dùng **<<: *node_defaults** để nhận các thuộc tính chung, sau đó khai báo **stage** và **script** riêng.
4. **integration_tests** dùng cùng mapping nhưng chạy lệnh kiểm thử tích hợp.

Khi thay image hoặc lệnh cài dependency trong anchor, các job tham chiếu đến mapping đó nhận thay đổi sau khi GitLab phân tích cấu hình. Mỗi job vẫn có thể ghi đè thuộc tính riêng khi cần.

## 3. Ghi đè giá trị được kế thừa

Các khóa được khai báo trực tiếp trong mapping nhận alias có độ ưu tiên cao hơn giá trị đến từ merge key. Điều này cho phép job thay đổi một vài thuộc tính mà vẫn giữ phần cấu hình còn lại.

~~~yaml
.base_job: &base_job
  image: node:22-alpine
  before_script:
    - npm ci
  variables:
    LOG_LEVEL: info
    APP_MODE: test

unit_tests:
  <<: *base_job
  stage: test
  variables:
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

Trong ví dụ, **unit_tests** dùng image và **before_script** từ anchor. Mapping **variables** được khai báo trực tiếp trong job ghi đè mapping **variables** được merge từ **.base_job**. Vì vậy, nếu chỉ ghi **LOG_LEVEL** trong mapping mới, **APP_MODE** từ mapping cũ không tự động được ghép sâu vào mapping mới.

Nếu muốn kế thừa các biến cũ rồi thay đổi một biến, hãy merge anchor ngay bên trong mapping **variables**:

~~~yaml
.base_job: &base_job
  image: node:22-alpine
  variables: &base_variables
    LOG_LEVEL: info
    APP_MODE: test

unit_tests:
  <<: *base_job
  stage: test
  variables:
    <<: *base_variables
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

Kết quả của mapping **variables** trong job có **LOG_LEVEL: debug** và vẫn giữ **APP_MODE: test**. Quy tắc này là merge mapping ở cấp YAML; không nên hiểu **<<** là phép hợp nhất sâu tự động cho mọi mapping lồng nhau.

## 4. Tái sử dụng danh sách lệnh bằng alias

Anchor cũng có thể gắn trực tiếp vào một sequence. Alias khi đó tham chiếu lại toàn bộ danh sách. Cách này hữu ích khi nhiều job cần chạy cùng một nhóm lệnh kiểm tra môi trường:

~~~yaml
stages:
  - test

check_node_runtime:
  stage: test
  image: node:22-alpine
  script: &runtime_check
    - node --version
    - npm --version

report_node_runtime:
  stage: test
  image: node:22-alpine
  script: *runtime_check
~~~

**&runtime_check** gắn anchor vào danh sách hai lệnh. **script: *runtime_check** dùng lại nguyên danh sách đó cho job thứ hai. GitLab nhận được một sequence lệnh bình thường sau khi YAML được phân tích.

Alias sequence thay thế toàn bộ giá trị tại vị trí được dùng. Nếu job cần chạy thêm lệnh riêng, bạn có thể khai báo một danh sách **script** đầy đủ cho job đó hoặc thiết kế lại nhóm lệnh dùng chung. Không đặt alias sequence vào một phần tử danh sách khác nếu bạn không chủ ý tạo sequence lồng nhau; cấu trúc lồng có thể không phù hợp với kiểu dữ liệu mà trường GitLab đang yêu cầu.

## 5. Anchor có hiệu lực trong phạm vi nào?

Anchor thuộc phạm vi của **một tài liệu YAML**. Trong thực tế cấu hình GitLab CI/CD, điều này có nghĩa bạn chỉ dùng alias để tham chiếu anchor đã khai báo trong cùng file cấu hình được phân tích.

Ví dụ, nếu **.gitlab-ci.yml** khai báo:

~~~yaml
.shared_job: &shared_job
  image: alpine:3.22
  before_script:
    - echo "Prepare environment"
~~~

thì các job phía dưới trong cùng file có thể dùng **<<: *shared_job**. Nhưng nếu bạn chuyển anchor sang **.gitlab/ci/common.yml** rồi viết alias **\*shared_job** trong **.gitlab-ci.yml**, GitLab không thể tìm anchor đó. Mỗi file được nạp bằng **include** là một nguồn cấu hình riêng; YAML không chia sẻ bảng anchor giữa các file.

Phân biệt hai trường hợp:

| Trường hợp | Anchor/alias có dùng được không? |
|---|---|
| Anchor khai báo ở đầu .gitlab-ci.yml, alias dùng ở job phía dưới cùng file | Có |
| Anchor khai báo trong một job, alias dùng ở job khác phía sau cùng file | Có |
| Anchor khai báo trong file được include, alias dùng trong .gitlab-ci.yml | Không |
| Anchor khai báo trong .gitlab-ci.yml, alias dùng trong file được include | Không |
| Anchor khai báo trong một file include, alias dùng trong một file include khác | Không |

Khi cần chia sẻ cấu hình giữa nhiều file, dùng cơ chế ở cấp GitLab như **include** kết hợp **extends**, hoặc **!reference** khi phù hợp. Anchor giải quyết việc tham chiếu dữ liệu YAML trong một file; nó không phải hệ thống kế thừa cấu hình xuyên file.

## 6. Anchor và hidden job không phải cùng một khái niệm

Hai khái niệm thường xuất hiện cạnh nhau nhưng có vai trò khác nhau:

- **Anchor** (**&name**) là cú pháp YAML để đặt tên một nút dữ liệu; alias (**\*name**) tham chiếu lại nút đó.
- **Hidden job** là một mục cấu hình GitLab có tên bắt đầu bằng dấu chấm, chẳng hạn **.node_defaults**. GitLab không đưa hidden job vào pipeline như một job thực thi độc lập.

Bạn có thể đặt anchor trên mapping của hidden job để tạo mẫu dùng chung, nhưng anchor không tự biến một job thành hidden job. Ngược lại, hidden job không bắt buộc phải có anchor; nó có thể được dùng làm mẫu thông qua **extends** hoặc cơ chế GitLab khác.

~~~yaml
.lint_template:
  image: node:22-alpine
  script:
    - npm run lint

lint_app:
  extends: .lint_template
  stage: test
~~~

Đoạn này dùng hidden job và **extends**, không dùng anchor. GitLab áp dụng quy tắc kế thừa cấu hình của chính nó. Khi cần lựa chọn giữa hai cách, hãy xem mục tiêu: anchor phù hợp với tái sử dụng nút YAML trong một file; **extends** phù hợp với kế thừa job theo mô hình cấu hình GitLab.

## 7. Các giới hạn và lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| GitLab báo alias không tồn tại | Alias tham chiếu anchor chưa được khai báo hoặc anchor nằm trong file khác. | Đưa anchor lên trước alias trong cùng file hoặc dùng cơ chế tái sử dụng xuyên file của GitLab. |
| Job nhận sai thuộc tính | Alias được gắn vào nhầm mapping hoặc job ghi đè một khóa ở cấp cao hơn. | Kiểm tra mapping được anchor đánh dấu và các khóa khai báo trực tiếp trong job. |
| Một biến biến mất sau khi ghi đè | Mapping lồng như variables bị thay toàn bộ thay vì merge sâu. | Dùng anchor cho mapping lồng và merge tại đúng cấp cần kế thừa. |
| Danh sách lệnh không có lệnh bổ sung mong muốn | Alias sequence thay thế toàn bộ danh sách tại vị trí sử dụng. | Khai báo sequence đầy đủ cho job hoặc tổ chức các nhóm lệnh phù hợp. |
| Cấu hình bị lỗi sau khi tách file | Alias được giữ lại nhưng anchor đã chuyển sang file include khác. | Không dùng anchor xuyên file; chuyển sang extends hoặc !reference theo cấu trúc phù hợp. |
| Job mẫu vô tình được thực thi | Tên mẫu không bắt đầu bằng dấu chấm hoặc cấu hình được khai báo như job bình thường. | Đặt tên hidden job với dấu chấm khi muốn GitLab không tạo job thực thi cho mẫu. |

Một lỗi khác là tạo quá nhiều tầng anchor hoặc dùng tên khó hiểu. Khi một job nhận cấu hình từ nhiều anchor, người đọc phải lần theo nhiều vị trí mới biết lệnh thực thi cuối cùng. Hãy giữ số lớp tham chiếu nhỏ và dùng tên mô tả mục đích như **node_defaults**, **docker_setup** hoặc **runtime_check**.

## 8. Quy trình kiểm tra cấu hình có anchor

Khi sửa anchor hoặc alias, hãy kiểm tra cả cú pháp YAML và cấu hình GitLab sau khi hợp nhất:

1. Xác nhận mỗi alias có anchor tương ứng được khai báo trước đó trong cùng file.
2. Kiểm tra mapping được merge có đúng cấp và không vô tình ghi đè mapping lồng.
3. Kiểm tra các sequence **script**, **before_script**, **after_script** và **tags** có đúng kiểu dữ liệu.
4. Dùng CI Lint hoặc CI/CD Editor để xác thực cấu hình GitLab.
5. Tạo pipeline thử và mở từng job để xác nhận image, biến, lệnh và artifact đúng như dự kiến.

CI Lint giúp phát hiện lỗi phân tích và cấu trúc cấu hình. Việc pipeline chạy thành công mới xác nhận các lệnh thực tế có thể thực thi trong môi trường Runner đã chọn.

## 9. Bài thực hành

Trong repository thử nghiệm, hãy thực hiện các nhiệm vụ sau:

1. Tạo hidden job **.node_defaults** có anchor chứa image Node.js và lệnh cài dependency.
2. Dùng merge key **<<** để tạo hai job kiểm thử đơn vị và tích hợp từ mapping chung.
3. Tạo anchor cho danh sách lệnh kiểm tra phiên bản Node.js và npm, sau đó dùng alias trong một job khác.
4. Thêm một biến riêng vào job và quan sát cách khóa khai báo trực tiếp ghi đè giá trị trong mapping được merge.
5. Tạo một file include riêng, chuyển anchor sang file đó rồi thử tham chiếu alias từ **.gitlab-ci.yml**. Dùng CI Lint để quan sát lỗi phạm vi, sau đó thay bằng **extends** hoặc **!reference** phù hợp.
6. Đọc cấu hình đã hợp nhất và giải thích job nào nhận image, before_script, variables và script từ nguồn nào.

## 10. Tự kiểm tra

- [ ] Tôi biết **&name** khai báo anchor và **\*name** tạo alias.
- [ ] Tôi phân biệt được alias của mapping và alias của sequence.
- [ ] Tôi biết **<<** dùng để merge mapping và khóa khai báo trực tiếp có thể ghi đè giá trị được merge.
- [ ] Tôi hiểu merge mapping không tự động merge sâu các mapping lồng nhau.
- [ ] Tôi biết anchor chỉ có hiệu lực trong cùng tài liệu YAML và không dùng xuyên các file include.
- [ ] Tôi phân biệt được anchor, alias, hidden job và **extends**.
- [ ] Tôi đã xác thực cấu hình bằng CI Lint và kiểm tra hành vi trong pipeline thử.
