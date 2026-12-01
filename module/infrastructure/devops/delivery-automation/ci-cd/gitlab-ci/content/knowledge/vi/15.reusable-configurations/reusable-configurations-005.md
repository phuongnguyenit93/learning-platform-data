# Thứ tự hợp nhất và cách ghi đè map hoặc danh sách

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi cấu hình được chia thành nhiều file `include`, dùng job mẫu với `extends` hoặc tái sử dụng YAML anchors, GitLab phải kết hợp nhiều khai báo để tạo cấu hình cuối cùng. Hiểu thứ tự hợp nhất và sự khác nhau giữa map với danh sách giúp dự đoán chính xác giá trị nào được giữ, bổ sung hoặc thay thế.

Bài học này giải thích cách GitLab hợp nhất cấu hình include, cách `extends` xử lý nhiều lớp kế thừa, và cách map hoặc array được ghi đè. Sau bài học, người học có thể:

- Xác định thứ tự ưu tiên giữa các file include và file `.gitlab-ci.yml` gốc.
- Phân biệt deep merge của map với việc thay thế toàn bộ danh sách.
- Dự đoán cấu hình hiệu lực khi một job được định nghĩa ở nhiều file.
- Giải thích thứ tự ưu tiên khi một job kế thừa từ nhiều parent bằng `extends`.
- Phân biệt `default`, `inherit`, `extends`, YAML anchors và `!reference`.
- Truy vết giá trị cuối cùng của `script`, `rules`, `variables`, `cache` và `artifacts`.
- Kiểm tra cấu hình sau hợp nhất bằng CI Lint hoặc Full configuration.

## 1. Vì sao cần hiểu thứ tự hợp nhất?

Một pipeline lớn thường chia cấu hình thành các file chuyên biệt:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── build.yml
    ├── test.yml
    └── deploy.yml
```

File gốc có thể include nhiều file. Một job có thể được định nghĩa trong file `build.yml`, được mở rộng bởi template trong `defaults.yml`, rồi được điều chỉnh thêm tại `.gitlab-ci.yml`. Cùng một khóa như `image`, `variables`, `before_script`, `rules` hoặc `artifacts` có thể xuất hiện ở nhiều vị trí.

GitLab không đơn giản nối tất cả nội dung YAML lại thành một file. Nó áp dụng quy tắc hợp nhất theo loại dữ liệu:

- Map (cấu trúc khóa/giá trị) được hợp nhất sâu theo khóa.
- Danh sách (array) được thay thế bằng danh sách ở lớp có ưu tiên cao hơn; GitLab không tự nối phần tử của hai danh sách.
- Giá trị đơn như chuỗi, số hoặc Boolean được thay bằng giá trị ở lớp có ưu tiên cao hơn.
- Một số cấu trúc có quy tắc riêng, chẳng hạn `default` được sao chép vào job khi job chưa khai báo khóa đó.

Nếu không nắm các quy tắc này, người viết có thể tưởng rằng một lệnh trong `before_script` vẫn được giữ, trong khi job con đã thay thế toàn bộ danh sách; hoặc nghĩ rằng `variables` bị ghi đè hết, trong khi các khóa khác trong map vẫn được giữ lại.

## 2. Thứ tự hợp nhất các file include

GitLab xử lý các file được khai báo trong `include` theo thứ tự xuất hiện. Nếu cùng một khóa hoặc job được định nghĩa ở nhiều file include, file được xử lý sau có thể ghi đè hoặc bổ sung cấu hình trước theo quy tắc hợp nhất. Sau khi các file include được hợp nhất, nội dung trong `.gitlab-ci.yml` gốc được hợp nhất sau cùng và có ưu tiên cao hơn các file include.

Ví dụ file gốc:

```yaml
include:
  - local: '/ci/defaults.yml'
  - local: '/ci/build.yml'
  - local: '/ci/security.yml'

stages:
  - verify
  - package
  - deploy
```

Thứ tự xử lý là:

```mermaid
flowchart LR
    A[ci/defaults.yml] --> B[ci/build.yml]
    B --> C[ci/security.yml]
    C --> D[.gitlab-ci.yml gốc]
    D --> E[Cấu hình sau hợp nhất]
```

Nếu `defaults.yml` khai báo `variables.LOG_LEVEL`, `build.yml` bổ sung `variables.BUILD_MODE`, `security.yml` thay `variables.LOG_LEVEL`, rồi file gốc khai báo lại `variables.BUILD_MODE`, kết quả sẽ chứa cả hai khóa với giá trị cuối cùng theo thứ tự ưu tiên. Các map được hợp nhất theo khóa; việc khai báo lại một map không nhất thiết xóa các khóa khác trong map đó.

Với danh sách, quy tắc khác. Nếu `defaults.yml` khai báo `stages: [verify, package]` và file gốc khai báo `stages: [verify, package, deploy]`, danh sách cuối cùng là danh sách trong file gốc. GitLab không nối tự động các phần tử của hai danh sách.

Thứ tự include là yếu tố quan trọng khi điều tra job trùng tên. Nếu job `build` được định nghĩa trong nhiều file, hãy xem toàn bộ thứ tự include và phần khai báo trong file gốc để xác định giá trị hiệu lực.

## 3. Map được deep merge theo khóa

Map là cấu trúc chứa các cặp khóa/giá trị. Khi GitLab hợp nhất các map tương ứng, những khóa không xung đột có thể được giữ lại, còn khóa trùng tên được lấy theo lớp có ưu tiên cao hơn. Với map lồng nhau, quy tắc tiếp tục được áp dụng sâu hơn.

Ví dụ file `ci/base.yml`:

```yaml
build:
  image: node:20-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: development
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

File `ci/project-overrides.yml`:

```yaml
build:
  variables:
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  artifacts:
    expire_in: 1 week
```

Nếu file thứ hai được hợp nhất sau file thứ nhất, map hiệu lực của job `build` về mặt khái niệm là:

```yaml
build:
  image: node:20-alpine
  variables:
    LOG_LEVEL: info
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Giải thích:

- `image` chỉ có trong cấu hình đầu nên được giữ.
- `variables` là map; `BUILD_MODE` bị ghi đè, `LOG_LEVEL` được giữ và `SOURCE_MAPS` được bổ sung.
- `artifacts` là map lồng nhau; `expire_in` được thay bằng giá trị mới, còn `paths` được giữ vì không có khai báo mới.

Điểm quan trọng là khóa cha được hợp nhất sâu, nhưng giá trị của một khóa bên trong vẫn tuân theo kiểu dữ liệu của chính nó. Trong ví dụ trên, `artifacts.paths` là danh sách nên nếu được khai báo lại, danh sách cũ sẽ bị thay thế.

## 4. Danh sách bị thay thế, không tự nối

Các trường như `script`, `before_script`, `after_script`, `rules`, `tags`, `needs`, `services`, `stages`, `artifacts.paths` và `cache.paths` là những ví dụ thường gặp của danh sách. Khi lớp có ưu tiên cao hơn khai báo danh sách cùng khóa, danh sách trước bị thay thế toàn bộ.

Ví dụ file `ci/base.yml`:

```yaml
unit_test:
  before_script:
    - npm ci
    - npm run prepare
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

File gốc:

```yaml
unit_test:
  before_script:
    - npm ci --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Kết quả là `before_script` chỉ còn lệnh `npm ci --prefer-offline`; `rules` chỉ còn một điều kiện cho nhánh mặc định. Hai phần tử từ danh sách cũ không tự động được nối vào danh sách mới. `script` vẫn được giữ vì file gốc không khai báo lại khóa đó.

Đây là nguồn lỗi phổ biến: người viết thêm một rule hoặc một lệnh vào job con nhưng vô tình xóa các rule hoặc lệnh đã có trong template. Khi muốn giữ các phần tử cũ và thêm phần tử mới, cần khai báo lại đầy đủ danh sách hoặc dùng cơ chế tái sử dụng phù hợp như `!reference`.

## 5. Kết hợp nhiều file qua một ví dụ hoàn chỉnh

Giả sử `ci/build.yml` khai báo:

```yaml
build:
  stage: package
  image: node:20-alpine
  variables:
    BUILD_MODE: development
    LOG_LEVEL: info
  before_script:
    - npm ci
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

`ci/release.yml` khai báo cùng job:

```yaml
build:
  variables:
    BUILD_MODE: production
    SOURCE_MAPS: 'false'
  before_script:
    - npm ci --prefer-offline
    - npm run verify-env
  artifacts:
    expire_in: 1 week
```

File `.gitlab-ci.yml` gốc:

```yaml
include:
  - local: '/ci/build.yml'
  - local: '/ci/release.yml'

stages:
  - verify
  - package
  - deploy

build:
  variables:
    LOG_LEVEL: warn
  script:
    - npm run build:release
```

Cấu hình hiệu lực của `build` là:

```yaml
build:
  stage: package
  image: node:20-alpine
  variables:
    BUILD_MODE: production
    LOG_LEVEL: warn
    SOURCE_MAPS: 'false'
  before_script:
    - npm ci --prefer-offline
    - npm run verify-env
  script:
    - npm run build:release
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Có thể lần theo từng giá trị:

| Khóa | Giá trị cuối | Nguồn quyết định |
| --- | --- | --- |
| `stage` | `package` | Chỉ được khai báo trong `ci/build.yml`. |
| `image` | `node:20-alpine` | Chỉ được khai báo trong `ci/build.yml`. |
| `variables.BUILD_MODE` | `production` | `ci/release.yml` ghi đè `ci/build.yml`. |
| `variables.LOG_LEVEL` | `warn` | File gốc ghi đè `ci/build.yml`. |
| `variables.SOURCE_MAPS` | `'false'` | Chỉ có trong `ci/release.yml`. |
| `before_script` | Hai lệnh từ `ci/release.yml` | Danh sách ở file sau thay thế danh sách trước. |
| `script` | `npm run build:release` | Danh sách ở file gốc thay thế `script` trong include. |
| `artifacts.paths` | `dist/` | Không bị khai báo lại nên được giữ. |
| `artifacts.expire_in` | `1 week` | Giá trị ở `ci/release.yml` thay thế `1 day`. |

Ví dụ này cho thấy map `variables` và `artifacts` được hợp nhất theo khóa, trong khi `before_script` và `script` được thay thế như danh sách.

## 6. Thứ tự ưu tiên khi dùng extends

`extends` cho phép job kế thừa cấu hình từ một hoặc nhiều job khác, thường là job ẩn có tên bắt đầu bằng dấu chấm. GitLab dùng reverse deep merge theo khóa: cấu hình của job con ưu tiên hơn parent; nếu có nhiều parent, parent được liệt kê sau có ưu tiên hơn parent trước khi cùng khai báo một khóa.

Ví dụ:

```yaml
.base:
  image: alpine:3.20
  variables:
    LOG_LEVEL: info
    RETRIES: '2'
  before_script:
    - echo 'Chuẩn bị chung'
  script:
    - echo 'Lệnh mặc định'

.node:
  image: node:22-alpine
  variables:
    RUNTIME: node
  before_script:
    - npm ci

unit_test:
  extends:
    - .base
    - .node
  stage: test
  variables:
    LOG_LEVEL: warn
  script:
    - npm test
```

Kết quả của job `unit_test`:

```yaml
unit_test:
  image: node:22-alpine
  stage: test
  variables:
    LOG_LEVEL: warn
    RETRIES: '2'
    RUNTIME: node
  before_script:
    - npm ci
  script:
    - npm test
```

Giải thích:

- `.node` đứng sau `.base`, nên `image` của `.node` thắng `image` của `.base`.
- Map `variables` được hợp nhất sâu: `RETRIES` từ `.base` và `RUNTIME` từ `.node` đều được giữ; `LOG_LEVEL` của job con ghi đè giá trị từ `.base`.
- `before_script` là danh sách; danh sách từ `.node` thay thế danh sách của `.base`.
- `script` được khai báo ở job con nên thay thế danh sách script của các parent.
- `stage` chỉ được khai báo ở job con nên được bổ sung vào job cuối.

Nên giữ danh sách parent ngắn và có thứ tự dễ hiểu. Nếu nhiều parent cùng khai báo một khóa quan trọng, người review cần kiểm tra thứ tự trong `extends` để biết nguồn thắng cuối cùng.

## 7. Map lồng nhau và danh sách lồng trong extends

Quy tắc deep merge tiếp tục áp dụng trong các map lồng nhau. Tuy nhiên, một map có thể chứa danh sách; khi danh sách đó được khai báo lại, nó bị thay thế.

Ví dụ:

```yaml
.base_job:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

build:
  extends: .base_job
  cache:
    paths:
      - .npm-cache/
    policy: pull
  artifacts:
    expire_in: 2 days
```

Job hiệu lực có cấu trúc:

```yaml
build:
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm-cache/
    policy: pull
  artifacts:
    paths:
      - dist/
    expire_in: 2 days
```

Trong `cache`, map `key` được giữ lại, `policy` được ghi đè, còn danh sách `paths` bị thay thế. Trong `artifacts`, `paths` được giữ vì job con không khai báo lại; `expire_in` được ghi đè. Đây là cách đọc đúng khi map lồng nhau chứa cả map và list.

## 8. default không giống extends

`default` khai báo các khóa mặc định có thể được sao chép vào job. GitLab chỉ áp dụng một khóa trong `default` khi job chưa định nghĩa khóa tương ứng. Nó không deep merge danh sách hoặc map của khóa đó với nội dung job.

Ví dụ:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo 'Thiết lập chung'

lint:
  stage: verify
  script:
    - yamllint .gitlab-ci.yml

unit_test:
  stage: test
  image: node:22-alpine
  before_script:
    - npm ci
  script:
    - npm test
```

`lint` nhận `image` và `before_script` từ `default`. `unit_test` đã có cả hai khóa nên dùng giá trị của chính nó; `before_script` mặc định không được nối thêm. Có thể dùng `inherit:default` để chọn hoặc loại trừ các khóa default ở từng job.

`variables` ở cấp toàn cục có cơ chế kế thừa riêng và có thể được kiểm soát bằng `inherit:variables`. Không nên đánh đồng biến toàn cục với các khóa trong `default`; khi điều tra biến hiệu lực, cần xem cả phạm vi biến và quy tắc ưu tiên CI/CD variables.

## 9. YAML anchors và merge key

YAML anchors (`&`) và aliases (`*`) cho phép tái sử dụng nội dung trong cùng một file YAML. Merge key `<<` có thể hợp nhất các map YAML trước khi GitLab xử lý cấu hình CI/CD.

Ví dụ:

```yaml
.common_variables: &common_variables
  LOG_LEVEL: info
  RETRIES: '2'

lint:
  stage: verify
  variables: *common_variables
  script:
    - npm run lint

unit_test:
  stage: test
  variables:
    <<: *common_variables
    LOG_LEVEL: warn
  script:
    - npm test
```

Anchor giúp tránh lặp lại map trong cùng file. Ở `unit_test`, merge key `<<` được đặt bên trong map `variables`, vì vậy `RETRIES` được giữ và `LOG_LEVEL` được ghi đè thành `warn`. Nếu đặt `<<: *common_variables` ở cấp job nhưng khai báo lại cả khóa `variables` ở job, map `variables` từ anchor có thể bị thay thế ở cấp YAML trước khi GitLab hợp nhất cấu hình. Hãy đặt anchor ở đúng cấp map cần kết hợp hoặc dùng `extends` để tận dụng quy tắc deep merge của GitLab.

Anchor chỉ có hiệu lực trong file YAML nơi nó được khai báo. Không thể khai báo anchor trong `ci/base.yml` rồi dùng alias trực tiếp từ `.gitlab-ci.yml` hoặc file include khác. Khi cần tái sử dụng cấu hình giữa nhiều file, dùng `extends` hoặc `!reference`.

## 10. Dùng !reference khi cần tái sử dụng danh sách

Vì danh sách không tự nối khi hợp nhất, có thể dùng `!reference` để chèn rõ ràng các phần tử từ một job hoặc section khác. Cơ chế này hữu ích khi muốn giữ các lệnh chuẩn và bổ sung lệnh riêng.

```yaml
.node_setup:
  before_script:
    - npm ci
    - npm run generate-config

unit_test:
  before_script:
    - !reference [.node_setup, before_script]
    - npm run prepare-test
  script:
    - npm test
```

Ở đây job `unit_test` khai báo danh sách `before_script` của riêng nó, nhưng phần tử đầu tiên tham chiếu danh sách từ `.node_setup`. Kết quả bao gồm hai lệnh chuẩn và lệnh `npm run prepare-test`. Đây là cách nối danh sách có chủ đích thay vì mong GitLab tự nối hai danh sách khi merge.

`!reference` có thể tham chiếu cấu hình trong file được include, phù hợp khi tái sử dụng giữa nhiều file. Hãy kiểm tra đường dẫn tham chiếu và cấu hình sau hợp nhất khi đổi tên job hoặc section. Với `rules`, cần chú ý thứ tự rule vì rule phù hợp đầu tiên quyết định hành vi job.

## 11. Cách truy vết giá trị hiệu lực

Khi một job có giá trị khác dự kiến, hãy truy vết từ cấu hình cuối về nguồn theo trình tự:

1. **Xác định job và khóa cần kiểm tra.** Ví dụ `build.image`, `unit_test.before_script`, `deploy.rules` hoặc `test.cache.paths`.
2. **Mở cấu hình sau hợp nhất.** Dùng Full configuration hoặc View merged YAML trong GitLab để xem kết quả tổng hợp.
3. **Tìm tất cả định nghĩa của job.** Kiểm tra file gốc và các file include theo đúng thứ tự khai báo.
4. **Xác định kiểu dữ liệu.** Khóa đang kiểm tra là map, list hay giá trị đơn? Điều này quyết định hợp nhất hay thay thế.
5. **Lần theo extends.** Xem các parent theo thứ tự, sau đó xem khai báo của job con.
6. **Kiểm tra default và inherit.** Nếu khóa không xuất hiện trực tiếp, xác định job có nhận giá trị mặc định hay không.
7. **Kiểm tra anchor hoặc !reference.** Lần theo alias hoặc đường dẫn tham chiếu để biết phần nội dung được chèn vào.
8. **Ghi lại nguồn thắng cuối cùng.** Nêu file, job/template và quy tắc khiến giá trị đó được chọn.

Ví dụ ghi nhận:

| Giá trị cần truy vết | Giá trị cuối | Nguồn quyết định | Quy tắc |
| --- | --- | --- | --- |
| `build.variables.BUILD_MODE` | `production` | `ci/release.yml` | Map merge theo khóa; giá trị sau ghi đè giá trị trước. |
| `build.before_script` | Hai lệnh release | `ci/release.yml` | List bị thay thế toàn bộ. |
| `unit_test.image` | `node:22-alpine` | Parent `.node` | Parent sau trong `extends` ưu tiên hơn parent trước. |
| `unit_test.rules` | Một rule | Job con | List ở job con thay thế list parent. |
| `lint.image` | `alpine:3.20` | `default.image` | Job chưa khai báo khóa nên nhận default. |

## 12. Kiểm tra cấu hình sau hợp nhất bằng GitLab

GitLab cung cấp CI Lint và chế độ xem Full configuration/Merged YAML để kiểm tra cấu hình sau khi xử lý include. Quy trình thường dùng:

1. Mở project và vào CI/CD → Editor hoặc Pipeline editor.
2. Chọn chế độ xem cấu hình đầy đủ (Full configuration hoặc View merged YAML).
3. Tìm job và khóa cần điều tra.
4. So sánh kết quả với file include, parent template và file gốc.
5. Dùng Validate/CI Lint để kiểm tra cú pháp và cấu hình có thể tạo pipeline.
6. Chạy thử pipeline trên các nguồn liên quan như merge request, push nhánh mặc định và tag.

CI Lint giúp phát hiện lỗi cú pháp hoặc cấu hình không hợp lệ, nhưng không bảo đảm mọi job thực thi thành công. Runner có thể thiếu, image không tải được hoặc script có thể lỗi. Nếu `include:rules` hoặc `workflow:rules` tạo cấu hình khác nhau theo nguồn pipeline, hãy kiểm tra đúng ngữ cảnh cần xác minh.

## 13. Những lỗi thường gặp khi hợp nhất cấu hình

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Job mất lệnh `before_script` | Danh sách ở file sau hoặc job con thay thế danh sách cũ. | Khai báo lại đầy đủ lệnh hoặc dùng `!reference`. |
| Job chỉ còn một số `rules` | Danh sách `rules` mới thay thế toàn bộ danh sách trước. | Kiểm tra thứ tự và nội dung toàn bộ rule sau merge. |
| Biến không còn giá trị cũ | Map bị ghi đè ở cùng khóa cụ thể hoặc `inherit:variables` giới hạn kế thừa. | Xem từng khóa biến và quy tắc inherit. |
| `artifacts.paths` bị mất thư mục | Danh sách paths ở lớp sau thay thế danh sách trước. | Khai báo lại mọi đường dẫn cần giữ. |
| Image không như template | Job con hoặc parent được liệt kê sau ghi đè image. | Kiểm tra chuỗi `extends` và thứ tự parent. |
| Anchor không được nhận diện | Alias tham chiếu anchor ở file khác. | Dùng anchor trong cùng file hoặc chuyển sang `extends`/`!reference`. |
| Cấu hình trong file gốc không có tác dụng như mong đợi | Sai tên job, sai cấu trúc hoặc khóa có quy tắc riêng. | Kiểm tra merged YAML và CI Lint. |
| Pipeline khác nhau giữa MR và push | Include hoặc rules có điều kiện theo nguồn pipeline. | So sánh cấu hình theo đúng nguồn và ref. |

## 14. Nguyên tắc tổ chức cấu hình dễ dự đoán

- Chia include theo trách nhiệm và giữ thứ tự include rõ ràng.
- Định nghĩa mỗi job ở một nơi chính khi có thể; chỉ ghi đè ở file gốc khi có lý do cụ thể.
- Dùng map cho các thiết lập có thể bổ sung theo khóa, chẳng hạn `variables` hoặc các trường con của `artifacts`.
- Khi thay thế danh sách `script`, `before_script`, `rules`, `needs` hoặc `paths`, khai báo đầy đủ phần tử cần giữ.
- Giữ chuỗi `extends` ngắn và thống nhất thứ tự parent.
- Dùng `default` cho giá trị mặc định được sao chép khi job chưa khai báo khóa.
- Dùng YAML anchors trong phạm vi một file; dùng `extends` hoặc `!reference` khi tái sử dụng giữa các file.
- Xem Full configuration và CI Lint khi review thay đổi cấu hình dùng chung.
- Kiểm tra pipeline theo từng nguồn sự kiện nếu include hoặc rules có điều kiện.

Khi hiểu thứ tự hợp nhất và cách map/list được xử lý, người phát triển có thể dự đoán cấu hình hiệu lực thay vì suy luận từ một file riêng lẻ. Điều này giúp tái sử dụng `.gitlab-ci.yml` có kiểm soát, tránh vô tình xóa lệnh hoặc rule quan trọng, và làm cho pipeline dễ review, bảo trì và mở rộng.

## Tài liệu tham khảo

- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/)
- [GitLab Docs: CI/CD YAML syntax reference — `extends`](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Pipeline editor and full configuration](https://docs.gitlab.com/ci/pipeline_editor/)
