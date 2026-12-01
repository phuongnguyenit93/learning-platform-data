# `extends` và quy tắc kế thừa của job

Bài học thuộc chương **Tái sử dụng cấu hình** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi nhiều job có cùng image, tag runner, biến môi trường hoặc các bước chuẩn bị, việc sao chép cấu hình khiến `.gitlab-ci.yml` dài và khó bảo trì. GitLab cung cấp `extends` để một job kế thừa cấu hình từ job khác, thường là một hidden job đóng vai trò template. Muốn sử dụng `extends` chính xác, cần hiểu GitLab hợp nhất các map như thế nào, xử lý array ra sao và giá trị nào được ưu tiên khi có nhiều template.

## 1. `extends` dùng để làm gì?

`extends` cho phép job kế thừa cấu hình từ một hoặc nhiều job khác. Template thường được khai báo dưới dạng hidden job: tên bắt đầu bằng dấu chấm (`.`). Hidden job không được thực thi độc lập trong pipeline, nhưng có thể chứa các keyword mà job thật cần dùng.

Ví dụ, nhiều job trong project cùng dùng image Alpine, tag runner và lệnh chuẩn bị:

```yaml
.base_job:
  image: alpine:3.20
  tags:
    - docker
  before_script:
    - apk add --no-cache curl

unit_tests:
  extends: .base_job
  stage: test
  script:
    - ./scripts/unit-tests.sh

integration_tests:
  extends: .base_job
  stage: test
  script:
    - ./scripts/integration-tests.sh
```

`unit_tests` và `integration_tests` kế thừa `image`, `tags` và `before_script` từ `.base_job`, sau đó khai báo phần `stage` và `script` riêng. Nếu cần đổi image hoặc tag runner, nhóm chỉ phải sửa template dùng chung.

Tên bắt đầu bằng dấu chấm là quy ước để tạo hidden job. Một job không bắt đầu bằng dấu chấm vẫn có thể được dùng làm nguồn `extends`, nhưng nếu nó có cấu hình thực thi và được khai báo như job thông thường, nó cũng có thể xuất hiện trong pipeline như một job riêng. Vì vậy, template dùng chung thường được đặt tên với dấu chấm để tránh vô tình chạy.

## 2. Quy tắc hợp nhất cấu hình khi kế thừa

GitLab áp dụng cơ chế *reverse deep merge* khi hợp nhất cấu hình từ `extends`. Có thể hiểu theo các quy tắc chính sau:

1. Cấu hình của template được dùng làm nền.
2. Nếu job con khai báo cùng một khóa, giá trị của job con được ưu tiên.
3. Với nhiều template, template được liệt kê sau có ưu tiên cao hơn template đứng trước khi hai template khai báo cùng khóa.
4. Các map/hash được hợp nhất đệ quy theo khóa.
5. Các array không được nối phần tử; array ở cấu hình có ưu tiên cao hơn thay thế toàn bộ array ở cấu hình thấp hơn.

Ví dụ:

```yaml
.node_base:
  image: node:22-alpine
  variables:
    LOG_LEVEL: info
    RETRIES: "2"
  before_script:
    - npm ci
  script:
    - npm run build

unit_tests:
  extends: .node_base
  variables:
    LOG_LEVEL: debug
  script:
    - npm test
```

Kết quả kế thừa của `unit_tests` có thể đọc như sau:

| Khóa | Giá trị cuối cùng | Lý do |
| --- | --- | --- |
| `image` | `node:22-alpine` | Chỉ có trong template |
| `variables.LOG_LEVEL` | `debug` | Job con ghi đè khóa cùng tên |
| `variables.RETRIES` | `"2"` | Map `variables` được hợp nhất, khóa không bị ghi đè vẫn được giữ |
| `before_script` | `npm ci` | Job con không khai báo khóa này |
| `script` | `npm test` | Array của job con thay thế toàn bộ array trong template |

Điểm dễ nhầm nhất là `variables` và `script` được xử lý khác nhau. `variables` là map nên các khóa khác nhau có thể cùng tồn tại sau khi merge. `script` là array nên job con khai báo `script` riêng sẽ thay thế toàn bộ danh sách lệnh kế thừa, không tự thêm lệnh `npm run build` ở template.

## 3. Kế thừa từ nhiều template

`extends` có thể nhận một tên template hoặc một danh sách tên. Khi có nhiều template, thứ tự trong danh sách có ý nghĩa: cấu hình của template ở bên phải có ưu tiên hơn template ở bên trái; cấu hình job con có ưu tiên cao nhất.

```yaml
.base:
  image: alpine:3.20
  tags:
    - docker
  variables:
    REGION: ap-southeast-1
    RETRIES: "2"

.security:
  tags:
    - secure-runner
  variables:
    SECURITY_SCAN: "true"

package_app:
  extends:
    - .base
    - .security
  stage: package
  variables:
    RETRIES: "3"
  script:
    - ./scripts/package.sh
```

Kết quả của `package_app`:

- `image` là `alpine:3.20`, được kế thừa từ `.base`.
- `tags` là `[secure-runner]`, vì `.security` đứng sau `.base` và thay thế array `tags`.
- `variables` chứa `REGION`, `SECURITY_SCAN` và `RETRIES`.
- `RETRIES` có giá trị `"3"`, vì job con ghi đè giá trị từ template.
- `script` chỉ chứa `./scripts/package.sh`.

Khi sắp xếp danh sách template, hãy đặt template nền trước và template chuyên biệt sau. Cách này giúp thể hiện rõ thứ tự ưu tiên. Nếu hai template cùng đặt `image`, `tags`, `rules` hoặc `script`, cần xác định template nào phải thắng thay vì dựa vào thứ tự ngẫu nhiên.

## 4. Array bị thay thế, không tự nối

Các keyword có dạng danh sách thường gặp gồm `script`, `before_script`, `after_script`, `tags`, `rules`, `services` và một số cấu hình khác. Khi job con hoặc template có ưu tiên cao hơn khai báo lại array, GitLab thay thế toàn bộ danh sách kế thừa.

```yaml
.common_checks:
  before_script:
    - echo "Chuẩn bị môi trường"
    - ./scripts/check-tools.sh

lint:
  extends: .common_checks
  before_script:
    - echo "Chạy lint"
  script:
    - ./scripts/lint.sh
```

Trong `lint`, `before_script` cuối cùng chỉ còn `echo "Chạy lint"`. Hai lệnh trong `.common_checks.before_script` không được tự động nối vào. Nếu job vẫn cần kiểm tra công cụ, hãy khai báo lại đầy đủ danh sách:

```yaml
lint:
  extends: .common_checks
  before_script:
    - echo "Chuẩn bị môi trường"
    - ./scripts/check-tools.sh
    - echo "Chạy lint"
  script:
    - ./scripts/lint.sh
```

Điều này đặc biệt quan trọng với `rules`. Nếu template có rule để giới hạn pipeline nhưng job con khai báo `rules` riêng, array mới thay thế toàn bộ rule cũ. Một rule bảo vệ hoặc điều kiện loại pipeline có thể bị mất nếu không được đưa vào danh sách mới. Sau khi thay thế array, hãy đọc lại cấu hình cuối cùng và xác minh các trường hợp pipeline cần được cho phép hoặc loại bỏ.

## 5. Map được hợp nhất theo khóa

Khác với array, map có thể nhận thêm khóa từ template và job con. Ví dụ với `variables`:

```yaml
.test_defaults:
  variables:
    NODE_ENV: test
    LOG_LEVEL: info
    RETRIES: "2"

api_tests:
  extends: .test_defaults
  variables:
    LOG_LEVEL: debug
    API_BASE_PATH: /v1
  script:
    - ./scripts/api-tests.sh
```

Job `api_tests` nhận các biến:

| Biến | Giá trị cuối cùng |
| --- | --- |
| `NODE_ENV` | `test` |
| `LOG_LEVEL` | `debug` |
| `RETRIES` | `"2"` |
| `API_BASE_PATH` | `/v1` |

`variables` được merge theo tên khóa. Khóa mới ở job con được thêm vào, khóa trùng tên được job con ghi đè, còn khóa chỉ có trong template vẫn được giữ.

Quy tắc map cũng áp dụng cho các cấu trúc dạng map khác trong cấu hình CI/CD. Tuy vậy, không nên suy ra rằng mọi keyword đều được merge theo cách giống nhau: hãy xác định kiểu dữ liệu của keyword là map hay array và kiểm tra cấu hình cuối cùng bằng CI Lint hoặc pipeline thử nghiệm.

## 6. Dùng `null` để loại cấu hình kế thừa

Trong một số trường hợp, job không chỉ muốn ghi đè giá trị mà muốn bỏ hẳn một phần cấu hình kế thừa. Có thể đặt khóa tương ứng thành `null` trong cấu hình mở rộng để loại cấu hình đó khỏi kết quả merge.

```yaml
.with_defaults:
  variables:
    LOG_LEVEL: info
    RETRIES: "2"
  before_script:
    - ./scripts/prepare.sh

minimal_job:
  extends: .with_defaults
  variables: null
  before_script: null
  script:
    - ./scripts/minimal-check.sh
```

Trong ví dụ, `minimal_job` loại toàn bộ map `variables` và danh sách `before_script` được kế thừa từ `.with_defaults`. Chỉ dùng `null` khi thực sự muốn loại khóa đó; nếu chỉ muốn đổi một biến, hãy khai báo map `variables` với khóa cần ghi đè để giữ lại các khóa khác.

`null` không phải chuỗi rỗng. Không nhầm `variables: null` với `variables: {}` hoặc `variables: ""`; các giá trị này có kiểu dữ liệu và ý nghĩa cấu hình khác nhau. Sau khi dùng `null`, hãy kiểm tra cấu hình đã hợp nhất để chắc chắn không vô tình bỏ một bước chuẩn bị hoặc một chính sách cần thiết.

## 7. `extends` với hidden job và template từ file được include

Template có thể đặt trong cùng `.gitlab-ci.yml` hoặc trong file cấu hình được đưa vào qua `include`. Điều này giúp nhóm duy trì một bộ quy tắc dùng chung cho nhiều project, chẳng hạn template kiểm thử, build container hoặc deploy.

Ví dụ minh họa cấu trúc file:

```yaml
# .gitlab-ci.yml
include:
  - local: '/ci/templates/node-jobs.yml'

unit_tests:
  extends: .node_test_template
  script:
    - npm run test:unit
```

```yaml
# ci/templates/node-jobs.yml
.node_test_template:
  image: node:22-alpine
  stage: test
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm test
```

GitLab hợp nhất các cấu hình được include trước khi xử lý job. `unit_tests` có thể kế thừa `.node_test_template` nếu tên template được tham chiếu chính xác và file include được nạp thành công. `script` riêng của `unit_tests` thay thế `script` của template, còn `image`, `stage`, `before_script` và `cache` được kế thừa nếu không bị ghi đè.

Khi tái sử dụng template giữa nhiều project, cần quản lý phiên bản nguồn include, quyền truy cập file và thay đổi tương thích. Một thay đổi trong template dùng chung có thể ảnh hưởng nhiều pipeline; nên review và thử nghiệm thay đổi trước khi áp dụng rộng.

## 8. Phân biệt `extends`, `default` và `inherit`

Ba cơ chế đều liên quan đến cấu hình dùng chung nhưng có mục đích và quy tắc khác nhau:

| Cơ chế | Mục đích | Cách áp dụng |
| --- | --- | --- |
| `extends` | Kế thừa cấu hình từ một hoặc nhiều job/template | Merge cấu hình theo quy tắc reverse deep merge; map merge, array thay thế |
| `default` | Cung cấp giá trị mặc định cho keyword ở cấp job | Keyword ở job được định nghĩa riêng sẽ thay thế default tương ứng; không deep merge nội dung keyword |
| `inherit` | Kiểm soát job có nhận top-level `default` và biến toàn cục hay không | Có thể giới hạn keyword từ `default` hoặc tắt kế thừa top-level variables |

Ví dụ về `default`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Thiết lập chung"

unit_tests:
  before_script:
    - echo "Thiết lập riêng cho test"
  script:
    - ./scripts/test.sh
```

Trong trường hợp này, `unit_tests.before_script` thay thế `default.before_script`; hai danh sách không được nối lại. `default` chỉ cung cấp keyword mặc định khi job không định nghĩa keyword đó.

Ví dụ kiểm soát kế thừa:

```yaml
default:
  image: alpine:3.20
  retry: 1

variables:
  GLOBAL_MODE: ci

isolated_job:
  inherit:
    default: false
    variables: false
  script:
    - echo "Job tự khai báo môi trường"
```

`isolated_job` không nhận các keyword từ `default` và không nhận top-level variables theo cấu hình `inherit` trên. `inherit` kiểm soát các nguồn kế thừa cấp cao đó; nó không phải cách thay thế cho `extends` và không thay đổi quy tắc merge giữa template với job con.

## 9. Giới hạn độ sâu và cách tổ chức template

GitLab cho phép chuỗi `extends` nhiều tầng, tối đa 11 tầng kế thừa. Tuy nhiên, tài liệu GitLab khuyến nghị giữ cấu trúc đơn giản, thường không quá ba tầng, để người đọc dễ lần theo cấu hình cuối cùng.

Một cấu trúc dễ bảo trì thường gồm:

1. Template nền: image, tags và các biến mặc định an toàn.
2. Template theo loại công việc: Node test, container build, deploy staging hoặc deploy production.
3. Job cụ thể: stage, rules, script và artifact riêng của job.

Tránh tạo nhiều template chồng chéo mà cùng sửa `rules`, `tags`, `variables` hoặc `script`. Nếu cần nhiều parent, hãy ghi rõ mục đích của từng parent và thứ tự ưu tiên. Đặt tên template thể hiện vai trò như `.node_base`, `.container_build` hoặc `.deploy_protected` để người đọc hiểu vì sao job kế thừa cấu hình đó.

## 10. Ví dụ tổng hợp: template build và template deploy

Ví dụ sau minh họa template nền, template build, template deploy và job cụ thể. Các array trong job con được khai báo có chủ đích để không vô tình bỏ lệnh chuẩn bị cần thiết.

```yaml
stages:
  - test
  - build
  - deploy

.node_base:
  image: node:22-alpine
  before_script:
    - npm ci --cache .npm --prefer-offline
  variables:
    NODE_ENV: ci

.node_test:
  extends: .node_base
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

.node_build:
  extends: .node_base
  stage: build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

.protected_deploy:
  image: alpine:3.20
  stage: deploy
  tags:
    - protected-deploy
  before_script:
    - apk add --no-cache curl

unit_tests:
  extends: .node_test
  script:
    - npm test

build_app:
  extends: .node_build
  script:
    - npm run build

deploy_staging:
  extends: .protected_deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh staging
```

Trong cấu hình này:

- `unit_tests` nhận image, `before_script`, biến `NODE_ENV`, stage và cache từ `.node_test`/`.node_base`; job chỉ bổ sung `script` kiểm thử.
- `build_app` nhận image, `before_script`, biến và artifact từ `.node_build`/`.node_base`; `script` riêng thực hiện build.
- `deploy_staging` nhận image, stage, tag và `before_script` từ `.protected_deploy`; job bổ sung environment, rules và lệnh triển khai.
- `script` của từng job là array riêng nên không chạy script mặc định nào được đặt trong template cha nếu job đã khai báo script riêng.

Ví dụ chỉ minh họa cơ chế kế thừa. Trong project thực tế, cần bảo đảm runner có tag `protected-deploy`, quyền deploy được giới hạn đúng, secrets được cung cấp qua cơ chế an toàn và stage/rules phù hợp với quy trình phát hành.

## 11. Kiểm tra cấu hình kế thừa

Khi job chạy sai lệnh, dùng sai runner hoặc bị bỏ qua ngoài dự kiến, hãy kiểm tra cấu hình cuối cùng sau khi GitLab đã xử lý `extends`, `include`, `default` và `inherit`.

Các bước kiểm tra hữu ích:

1. Mở CI Lint trong GitLab và kiểm tra cú pháp `.gitlab-ci.yml`.
2. Xem merged YAML hoặc cấu hình pipeline đã được GitLab xử lý để xác định các giá trị cuối cùng của job.
3. Kiểm tra `image`, `tags`, `variables`, `before_script`, `script`, `rules`, `needs` và `artifacts` có đúng như mong đợi không.
4. Với nhiều parent, đổi thứ tự template trong một thử nghiệm nhỏ để xác nhận parent bên phải thắng khi trùng khóa.
5. Với array, kiểm tra toàn bộ danh sách sau merge; không giả định phần tử từ template cũ vẫn còn.
6. Chạy pipeline thử trên nhánh an toàn trước khi thay đổi template được nhiều project sử dụng.

Nếu job không xuất hiện, hãy kiểm tra `rules` và `workflow: rules` sau khi kế thừa. Nếu job chạy thiếu bước chuẩn bị, kiểm tra `before_script` có bị array của job con thay thế không. Nếu runner không nhận job, kiểm tra `tags` cuối cùng vì array tag có thể đã bị một parent hoặc job con thay thế.

## 12. Tình huống tự kiểm tra

**Tình huống 1:** Template khai báo `before_script` gồm hai lệnh. Job con khai báo `before_script` gồm một lệnh. Có bao nhiêu lệnh `before_script` trong cấu hình cuối?

**Trả lời:** Chỉ có một lệnh của job con, vì array ở job con thay thế toàn bộ array kế thừa. Muốn giữ lệnh cũ, phải khai báo lại chúng trong danh sách mới.

**Tình huống 2:** `.base` khai báo `variables: { REGION: ap-southeast-1, RETRIES: "2" }`. Job con chỉ khai báo `variables: { RETRIES: "3" }`. Job con nhận những biến nào?

**Trả lời:** Job nhận cả `REGION=ap-southeast-1` và `RETRIES=3`, vì map được hợp nhất theo khóa và giá trị trùng tên của job con được ưu tiên.

**Tình huống 3:** Job khai báo `extends: [.base, .security]`. Cả hai template đều khai báo `tags`. Template nào quyết định array `tags` cuối cùng?

**Trả lời:** `.security`, vì nó đứng sau `.base` trong danh sách và có ưu tiên cao hơn khi cùng khai báo một khóa. Nếu job con cũng khai báo `tags`, array của job con sẽ thắng.

**Tình huống 4:** Một job muốn bỏ toàn bộ `variables` kế thừa từ template. Có thể dùng cấu hình nào?

**Trả lời:** Khai báo `variables: null` trong job con để loại map `variables` được kế thừa. Nếu chỉ muốn đổi một biến, hãy dùng map và ghi đè khóa đó thay vì xóa toàn bộ.

**Tình huống 5:** `default.before_script` và `extends` template đều cung cấp `before_script`. Cần hiểu thế nào về hai cơ chế?

**Trả lời:** `default` cung cấp giá trị mặc định khi job không khai báo keyword tương ứng; `extends` hợp nhất cấu hình từ template theo quy tắc reverse deep merge. Cả hai không tự nối các array `before_script`; hãy kiểm tra cấu hình cuối cùng của job.

## Kết luận

`extends` giúp tái sử dụng cấu hình job bằng cách kế thừa từ một hoặc nhiều template. GitLab hợp nhất map theo khóa, thay thế array theo thứ tự ưu tiên và để cấu hình job con thắng template; khi có nhiều parent, template bên phải thắng parent bên trái ở khóa trùng nhau. Hidden job là cách phổ biến để định nghĩa template không chạy độc lập. Phân biệt `extends` với `default` và `inherit`, giữ chuỗi kế thừa ngắn và kiểm tra merged YAML giúp pipeline nhất quán, dễ đọc và ít lỗi hơn.
