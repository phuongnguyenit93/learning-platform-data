# Hidden job làm mẫu cấu hình dùng lại

Khi nhiều job trong một pipeline có chung image, runner tag, biến môi trường hoặc các bước chuẩn bị, việc sao chép cùng một đoạn YAML vào từng job khiến cấu hình khó bảo trì. GitLab CI/CD hỗ trợ **hidden job** để định nghĩa một mẫu cấu hình dùng lại. Các job thật có thể kế thừa mẫu đó bằng từ khóa `extends`, sau đó bổ sung hoặc ghi đè phần riêng của mình.

Bài học thuộc chương **Cấu trúc YAML** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**. Người học sẽ nhận biết hidden job, tạo template, sử dụng `extends`, hiểu quy tắc hợp nhất cấu hình và lựa chọn cách tái sử dụng phù hợp khi pipeline có nhiều job build, kiểm thử và đóng gói.

## 1. Hidden job là gì?

Trong GitLab CI/CD, một job có tên bắt đầu bằng dấu chấm (`.`) được gọi là hidden job. Hidden job không được đưa vào pipeline như một job thực thi độc lập. Nó thường dùng để chứa cấu hình chung cho các job khác kế thừa.

Ví dụ:

```yaml
.test_template:
  image: alpine:3.20
  before_script:
    - echo "Chuẩn bị môi trường kiểm thử"
  script:
    - echo "Chạy kiểm thử"

unit_tests:
  extends: .test_template

integration_tests:
  extends: .test_template
  script:
    - echo "Chạy kiểm thử tích hợp"
```

Trong ví dụ:

- `.test_template` là hidden job vì tên bắt đầu bằng dấu chấm.
- `unit_tests` và `integration_tests` là job thông thường, được GitLab đưa vào pipeline nếu các điều kiện cấu hình cho phép.
- Cả hai job kế thừa `image` và `before_script` từ template.
- `unit_tests` kế thừa cả `script`; `integration_tests` ghi đè `script` bằng lệnh riêng.

Hidden job có thể chứa nhiều từ khóa cấu hình job như `image`, `stage`, `tags`, `variables`, `before_script`, `script`, `artifacts`, `cache` và `rules`. Những giá trị này chỉ trở thành cấu hình của job thực thi khi được kế thừa hoặc được dùng theo cơ chế cấu hình tương ứng.

Cần phân biệt hidden job với job bị bỏ qua bởi `rules`. Hidden job là mẫu cấu hình và không được lên lịch thực thi. Một job bình thường bị `rules` loại khỏi pipeline là job có điều kiện xuất hiện; nó có thể được đưa vào pipeline ở một nhánh hoặc sự kiện khác.

## 2. Tạo một template dùng chung bằng extends

Từ khóa `extends` cho phép job kế thừa cấu hình từ một job khác, bao gồm hidden job. Cách làm phổ biến là đặt các thuộc tính chung trong hidden job rồi khai báo `extends` ở những job cần sử dụng.

Giả sử một dự án Node.js có hai job: kiểm tra định dạng và chạy unit test. Cả hai dùng cùng image, cùng cách cài dependency và cùng cache. Ta có thể khai báo template:

```yaml
stages:
  - verify

.node_template:
  image: node:22-alpine
  stage: verify
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_template
  script:
    - npm run lint

unit_tests:
  extends: .node_template
  script:
    - npm test
```

Khi GitLab tạo pipeline, cấu hình thực tế của `lint` và `unit_tests` được hình thành bằng cách kế thừa từ `.node_template`:

| Thuộc tính | `lint` | `unit_tests` |
|---|---|---|
| `image` | `node:22-alpine` kế thừa | `node:22-alpine` kế thừa |
| `stage` | `verify` kế thừa | `verify` kế thừa |
| `cache` | Kế thừa cache `.npm/` | Kế thừa cache `.npm/` |
| `before_script` | Chạy `npm ci` | Chạy `npm ci` |
| `script` | `npm run lint` do job khai báo | `npm test` do job khai báo |

Nhờ đó, khi cần nâng phiên bản Node.js hoặc thay đổi cách cài dependency, nhóm chỉ cần sửa template. Những job kế thừa sẽ nhận thay đổi mà không cần chỉnh từng đoạn cấu hình lặp lại.

Template không bắt buộc phải chứa `script`. Trong nhiều dự án, hidden job chỉ giữ image, tags, variables, cache hoặc bước chuẩn bị; mỗi job thật tự định nghĩa script riêng. Cách tổ chức này giúp phân biệt rõ phần dùng chung và phần mô tả công việc cụ thể.

## 3. GitLab hợp nhất cấu hình kế thừa như thế nào?

Khi một job dùng `extends`, GitLab hợp nhất cấu hình của template với cấu hình của job con. Có hai quy tắc quan trọng:

1. Với các cấu trúc dạng map như `variables`, các khóa có thể được hợp nhất sâu. Giá trị do job con khai báo sẽ ghi đè giá trị cùng khóa từ template; các khóa khác của template vẫn được giữ lại.
2. Với các giá trị dạng mảng như `script`, `before_script`, `after_script`, `tags`, `rules` và `services`, mảng của job con thay thế mảng kế thừa. GitLab không tự nối hai mảng lại với nhau.

### Ví dụ hợp nhất map variables

```yaml
.base_template:
  variables:
    APP_ENV: test
    LOG_LEVEL: info
    REGION: ap-southeast-1

api_tests:
  extends: .base_template
  variables:
    LOG_LEVEL: debug
    TEST_SUITE: api
  script:
    - ./ci/run-api-tests.sh
```

Cấu hình `variables` hiệu lực của `api_tests` gồm:

| Khóa | Giá trị hiệu lực | Nguồn |
|---|---|---|
| `APP_ENV` | `test` | Kế thừa từ template |
| `LOG_LEVEL` | `debug` | Job con ghi đè |
| `REGION` | `ap-southeast-1` | Kế thừa từ template |
| `TEST_SUITE` | `api` | Job con bổ sung |

### Ví dụ mảng bị thay thế

```yaml
.base_template:
  before_script:
    - echo "Bước chuẩn bị chung"
    - ./ci/check-environment.sh

frontend_tests:
  extends: .base_template
  before_script:
    - echo "Chuẩn bị riêng cho frontend"
  script:
    - npm test
```

Trong trường hợp này, `frontend_tests` chỉ chạy dòng `before_script` do chính nó khai báo. Hai dòng `before_script` của template không được tự động nối vào. Nếu muốn giữ bước chung và thêm bước riêng, hãy khai báo lại đầy đủ các bước cần chạy trong job con hoặc tổ chức một template phù hợp hơn.

Đây là nguyên nhân thường gặp khi một nhóm thêm `before_script` vào job con rồi bất ngờ mất bước đăng nhập registry hoặc cài công cụ vốn có trong template. Khi ghi đè một mảng, hãy kiểm tra xem có cần chép lại các bước kế thừa hay không.

## 4. Tổ chức nhiều template và kế thừa nhiều cấp

Một pipeline có thể có nhiều mẫu cấu hình phục vụ các mục đích khác nhau. Ví dụ, một template định nghĩa môi trường container, một template khác chứa biến dùng cho kiểm thử. Job có thể kế thừa từ nhiều parent:

```yaml
.container_template:
  image: alpine:3.20
  before_script:
    - echo "Chuẩn bị công cụ container"

.test_variables:
  variables:
    APP_ENV: test
    RETRY_COUNT: "2"

container_tests:
  extends:
    - .container_template
    - .test_variables
  script:
    - ./ci/run-container-tests.sh
```

Job `container_tests` kế thừa các khóa không xung đột từ hai template. Khi nhiều parent cùng định nghĩa một khóa, thứ tự trong danh sách `extends` ảnh hưởng đến giá trị được chọn; cấu hình của job con có độ ưu tiên cao hơn các parent. Để tránh kết quả khó đoán, hãy giới hạn số parent và tránh định nghĩa cùng một khóa ở nhiều nơi nếu không có lý do rõ ràng.

GitLab cho phép kế thừa nhiều cấp, nhưng không nên xây dựng chuỗi template quá sâu. Chuỗi kế thừa dài làm người đọc khó lần theo cấu hình cuối cùng và khó xác định một giá trị đến từ đâu. Hãy ưu tiên tên template mô tả rõ vai trò và giữ cấu trúc ngắn, trực tiếp.

Ví dụ cách đặt tên có thể giúp người đọc nhận diện mục đích:

- `.base_job`: các thuộc tính tối thiểu dùng chung.
- `.node_job`: image và bước chuẩn bị cho dự án Node.js.
- `.docker_job`: cấu hình cho job cần công cụ Docker.
- `.test_job`: thiết lập phục vụ kiểm thử.
- `.deploy_job`: các cấu hình chung cho job triển khai, cần kiểm soát quyền cẩn thận.

Không nên gom mọi thứ vào một template duy nhất. Một template quá rộng có thể khiến job nhận những biến, tags, rules hoặc quyền truy cập không phù hợp với công việc của nó.

## 5. Hidden job và các cách tái sử dụng cấu hình khác

Hidden job với `extends` là một cách tái sử dụng cấu hình, nhưng GitLab CI/CD còn có `default` và YAML anchors. Mỗi cơ chế phù hợp với một nhu cầu khác nhau.

| Cơ chế | Mục đích | Cách sử dụng |
|---|---|---|
| Hidden job và `extends` | Tạo template có tên, cho phép job kế thừa và ghi đè | Định nghĩa `.template`, sau đó dùng `extends: .template` |
| `default` | Đặt giá trị mặc định cho các job trong cấu hình | Khai báo các khóa dưới `default:` |
| YAML anchor và alias | Tái sử dụng một đoạn YAML ngay trong cùng tài liệu YAML | Định nghĩa `&anchor`, sử dụng lại bằng `*alias` hoặc `<<: *anchor` |

Ví dụ với `default`:

```yaml
default:
  interruptible: true
  retry: 1

unit_tests:
  script:
    - ./ci/test.sh

build:
  script:
    - ./ci/build.sh
```

Các job nhận các giá trị mặc định nếu không khai báo giá trị riêng cho khóa tương ứng. `default` không phải hidden job và không được tham chiếu bằng `extends`.

Ví dụ YAML anchor:

```yaml
.common_job: &common_job
  image: alpine:3.20
  before_script:
    - echo "Chuẩn bị chung"

api_tests:
  <<: *common_job
  script:
    - ./ci/run-api-tests.sh

integration_tests:
  <<: *common_job
  script:
    - ./ci/run-integration-tests.sh
```

Anchor và alias thuộc cơ chế YAML. Chúng hữu ích khi muốn tái sử dụng một phần cấu trúc ngay trong cùng tài liệu. Hidden job với `extends` thể hiện rõ hơn ý định kế thừa một bộ cấu hình job, cho phép GitLab hợp nhất cấu hình theo quy tắc của `extends`. Với các file được ghép qua `include`, cần lưu ý YAML anchors có phạm vi theo từng file; template job và `extends` thường phù hợp hơn khi cần kế thừa cấu hình giữa các file cấu hình được GitLab kết hợp.

Hãy chọn cơ chế dựa trên ý định:

- Dùng `default` cho giá trị mặc định phổ quát của job.
- Dùng hidden job và `extends` cho một nhóm job có chung vai trò hoặc quy trình.
- Dùng YAML anchor để tránh lặp một đoạn YAML nhỏ trong cùng file.

## 6. Tái sử dụng rules và tags có chủ đích

Hidden job có thể chứa `rules` và `tags`, nhưng đây là các thuộc tính ảnh hưởng trực tiếp tới việc job xuất hiện và runner nào có thể nhận job. Khi kế thừa chúng, cần hiểu rằng job con sẽ nhận các điều kiện đó trừ khi khai báo ghi đè.

Ví dụ template dành cho job kiểm tra trên merge request:

```yaml
.mr_verify_template:
  stage: verify
  image: alpine:3.20
  tags:
    - linux
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Chạy kiểm tra merge request"

lint_mr:
  extends: .mr_verify_template
  script:
    - ./ci/lint.sh

unit_tests_mr:
  extends: .mr_verify_template
  script:
    - ./ci/test.sh
```

Cả hai job con kế thừa stage, image, runner tag và rule. Chúng chỉ xuất hiện khi pipeline được tạo từ sự kiện merge request và cần runner có tag `linux` phù hợp. Nếu một job cần chạy cả trên nhánh mặc định, nhóm phải điều chỉnh rule cho job đó. Nếu một job dùng tag khác, việc ghi đè `tags` sẽ thay thế toàn bộ mảng tag được kế thừa.

Đặc biệt, không nên đặt điều kiện quá hẹp trong template chung nếu nhiều job con có lịch chạy khác nhau. Một template dùng cho mọi job nhưng chứa rule chỉ dành cho merge request có thể vô tình loại job build hoặc triển khai khỏi pipeline push. Hãy tách template theo mục đích, ví dụ `.mr_verify_template` và `.branch_build_template`, để điều kiện dễ hiểu.

## 7. Thực hành: chuyển cấu hình lặp thành hidden job

Giả sử ban đầu pipeline có hai job lặp lại cấu hình:

```yaml
stages:
  - verify

lint:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci
  script:
    - npm run lint

unit_tests:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci
  script:
    - npm test
```

Cả hai job dùng chung image, stage và bước cài dependency. Hãy refactor thành một hidden job:

```yaml
stages:
  - verify

.node_verify_template:
  image: node:22-alpine
  stage: verify
  before_script:
    - npm ci

lint:
  extends: .node_verify_template
  script:
    - npm run lint

unit_tests:
  extends: .node_verify_template
  script:
    - npm test
```

Thực hiện lần lượt:

1. Tạo hidden job `.node_verify_template` và chuyển các khóa chung vào đó.
2. Thêm `extends: .node_verify_template` cho từng job thực thi.
3. Giữ lại `script` riêng của mỗi job.
4. Kiểm tra lại cấu hình hợp nhất: mỗi job vẫn có image, stage, before_script và script đúng.
5. Chạy pipeline trên nhánh thử nghiệm và xác nhận cả `lint` lẫn `unit_tests` được thực thi.
6. Thử ghi đè `before_script` ở một job, quan sát rằng mảng của template bị thay thế; sau đó khôi phục cấu hình phù hợp.

Có thể kiểm tra cấu hình trong giao diện GitLab bằng CI/CD configuration validation hoặc CI Lint tùy phiên bản và quyền truy cập. Sau khi cấu hình hợp lệ, vẫn cần chạy pipeline thực tế để xác nhận runner có môi trường phù hợp và các lệnh thực thi thành công. Kiểm tra cú pháp không chứng minh script hoặc dependency của dự án hoạt động đúng.

## 8. Lỗi thường gặp khi sử dụng hidden job

- **Quên dấu chấm ở tên template.** Nếu khai báo `test_template` thay vì `.test_template`, GitLab xem đó là job thông thường. Job có thể được đưa vào pipeline và yêu cầu runner thực thi.
- **Quên `extends` ở job con.** Hidden job không tự áp dụng cấu hình cho các job khác. Job con phải tham chiếu template hoặc sử dụng cơ chế tái sử dụng khác.
- **Nghĩ rằng các mảng sẽ được nối.** Khi job con định nghĩa `script`, `before_script`, `tags` hoặc `rules`, mảng mới thay thế mảng kế thừa.
- **Template chứa rule không phù hợp.** Tất cả job kế thừa có thể bị giới hạn vào cùng một loại pipeline hoặc nhánh.
- **Kế thừa quá nhiều cấp.** Cấu hình cuối cùng trở nên khó lần theo, đặc biệt khi nhiều parent định nghĩa cùng khóa.
- **Dùng template quá rộng.** Một job kiểm thử có thể vô tình nhận tags hoặc biến chỉ phù hợp với job triển khai.
- **Nhầm hidden job với `default`.** Hidden job là template được tham chiếu bằng `extends`; `default` cung cấp giá trị mặc định cho job theo cơ chế riêng.

Khi một job có hành vi khác dự kiến, hãy lần lượt kiểm tra template được kế thừa, các parent (nếu có), cấu hình ghi đè ở job con và kết quả hợp nhất cuối cùng. Cần chú ý đặc biệt đến `rules`, `tags`, `variables` và các mảng script.

## 9. Nguyên tắc thiết kế template dễ bảo trì

Một template tốt giúp giảm lặp cấu hình và làm rõ ý định của pipeline. Để giữ template dễ hiểu:

- Đặt tên theo mục đích, ví dụ `.python_test_template`, `.container_build_template`.
- Chỉ đưa vào template các thuộc tính thực sự dùng chung giữa những job kế thừa.
- Giữ mỗi template tập trung vào một vai trò, tránh trộn cấu hình build, test và deploy nếu chúng có quyền hoặc điều kiện khác nhau.
- Hạn chế kế thừa nhiều cấp và nhiều parent; ưu tiên cấu trúc ngắn, dễ truy vết.
- Ghi rõ khi job con ghi đè mảng để tránh vô tình bỏ mất bước chuẩn bị.
- Rà soát `rules`, `tags`, variables và secrets theo từng loại job; không truyền quyền triển khai production cho mọi job chỉ vì chúng dùng chung template.
- Kiểm tra cấu hình bằng CI Lint và chạy pipeline thử sau khi refactor.

Hidden job là công cụ tổ chức cấu hình, không phải ranh giới bảo mật. Nếu một template chứa biến nhạy cảm, runner có quyền cao hoặc lệnh truy cập production, mọi job kế thừa có thể nhận cấu hình đó theo cách tương ứng. Vì vậy, hãy thiết kế quyền và phạm vi sử dụng template cẩn thận.

## 10. Kết luận

Hidden job là mẫu cấu hình có tên bắt đầu bằng dấu chấm và không chạy độc lập trong pipeline. Job thực thi sử dụng `extends` để kế thừa cấu hình từ hidden job, giúp tái sử dụng image, stage, tags, variables, cache và các bước chuẩn bị. GitLab hợp nhất sâu các map như `variables`, trong khi mảng như `script`, `before_script`, `tags` và `rules` của job con sẽ thay thế mảng kế thừa.

Khi tổ chức pipeline, hãy tạo template theo vai trò, giữ cấu trúc kế thừa ngắn và kiểm tra kỹ những khóa được ghi đè. Cấu hình dùng lại tốt giúp pipeline nhất quán, dễ sửa và dễ mở rộng khi số lượng job tăng lên.

