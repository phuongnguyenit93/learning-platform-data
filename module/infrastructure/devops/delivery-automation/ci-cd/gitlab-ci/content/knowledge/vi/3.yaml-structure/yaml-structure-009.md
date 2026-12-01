# Cấu hình sau hợp nhất và cách truy vết nguồn của một thiết lập

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi pipeline lớn dần, cấu hình thường được chia thành nhiều file `include`, dùng job mẫu với `extends`, khai báo giá trị chung qua `default` và biến ở nhiều phạm vi. Vì vậy, nội dung nhìn thấy trong một file YAML riêng lẻ có thể chưa cho biết đầy đủ cấu hình mà GitLab dùng để tạo job.

Bài học này giải thích cách GitLab hợp nhất cấu hình CI/CD và cách lần ngược nguồn của một thiết lập đang có hiệu lực. Sau bài học, người học có thể:

- Phân biệt file cấu hình gốc, file được include và cấu hình hiệu lực của job.
- Giải thích cách `include`, `default`, `extends`, YAML anchors và `!reference` tái sử dụng cấu hình.
- Xác định trường hợp giá trị được ghi đè, kế thừa hoặc thay thế trong quá trình hợp nhất.
- Dùng chế độ xem cấu hình đầy đủ và CI Lint để kiểm tra cấu hình đã hợp nhất.
- Truy vết một thiết lập từ job cuối cùng về file, template hoặc phạm vi biến đã cung cấp giá trị.
- Nhận diện những nguồn cấu hình không thể suy ra chỉ từ merged YAML, đặc biệt là CI/CD variables được khai báo trong giao diện GitLab.

## 1. Vì sao cần xem cấu hình sau hợp nhất?

Một repository nhỏ có thể chỉ dùng một file `.gitlab-ci.yml` với vài job. Khi số lượng ứng dụng, môi trường và nhóm phát triển tăng lên, việc lặp lại cấu hình làm file dài và khó bảo trì. Nhóm thường tách các phần dùng chung thành file riêng, chẳng hạn:

```text
repository/
├── .gitlab-ci.yml
└── ci/
    ├── defaults.yml
    ├── node-jobs.yml
    ├── security.yml
    └── deploy.yml
```

File `.gitlab-ci.yml` ở thư mục gốc có thể include các file trong `ci/`. Một job cũng có thể kế thừa cấu hình từ job mẫu ẩn, còn giá trị mặc định có thể được khai báo ở cấp pipeline. Vì vậy, một thiết lập như `image`, `before_script`, `tags`, `variables` hoặc `rules` có thể xuất phát từ nhiều nơi.

**Cấu hình sau hợp nhất** (merged configuration hoặc full configuration) là cách xem cấu hình tổng hợp mà GitLab xây dựng từ file gốc và các cấu hình được nạp vào pipeline. Nó giúp người vận hành trả lời câu hỏi: với pipeline này, GitLab đang nhìn thấy những khai báo nào sau khi ghép các file? Khi điều tra một job, cần xem cấu hình hiệu lực của job và lần ngược các lớp đã đóng góp giá trị.

Không nên nhầm ba khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| File nguồn | File YAML do nhóm viết và lưu trong repository hoặc tham chiếu từ nơi khác. |
| Cấu hình sau hợp nhất | Cấu hình tổng hợp sau khi GitLab xử lý các file được include và các cơ chế tái sử dụng cấu hình. |
| Giá trị tại thời điểm chạy | Giá trị job thực sự nhận khi pipeline chạy, có thể còn phụ thuộc biến trong giao diện GitLab, biến predefined, thông tin pipeline và môi trường. |

Merged YAML rất hữu ích để điều tra cấu hình được khai báo bằng YAML, nhưng không phải bản chụp toàn bộ mọi giá trị runtime. Ví dụ, một token lưu trong Settings → CI/CD → Variables không tự xuất hiện thành giá trị rõ trong file YAML đã hợp nhất.

## 2. GitLab ghép các file include như thế nào?

`include` cho phép nạp cấu hình từ file khác. Một số nguồn thường gặp là:

- `local`: file khác trong cùng repository.
- `project`: file từ repository GitLab khác, có thể chỉ định nhánh hoặc tag bằng `ref`.
- `remote`: file cấu hình được lấy từ một URL bên ngoài.
- `template`: template CI/CD do GitLab cung cấp.
- `component`: CI/CD component được tham chiếu theo địa chỉ và phiên bản.

Ví dụ file gốc:

```yaml
include:
  - local: '/ci/defaults.yml'
  - local: '/ci/node-jobs.yml'
  - project: 'platform/ci-library'
    ref: 'v2.4.0'
    file: '/templates/security.yml'

stages:
  - verify
  - test
  - package
```

GitLab nạp các cấu hình được tham chiếu và hợp nhất chúng theo thứ tự khai báo. Nếu cùng một khóa được khai báo ở nhiều file include, khai báo ở file được hợp nhất sau có thể ghi đè khai báo trước. Cấu hình trong file `.gitlab-ci.yml` gốc có ưu tiên cao hơn các file include khi cùng định nghĩa một khóa hoặc job. Vì vậy, khi điều tra một job trùng tên, cần kiểm tra cả file include và file gốc.

Ví dụ, file `/ci/node-jobs.yml` có job:

```yaml
unit_test:
  stage: test
  image: node:20-alpine
  script:
    - npm test
```

Nếu file gốc định nghĩa lại cùng job:

```yaml
unit_test:
  image: node:22-alpine
  variables:
    TEST_MODE: 'strict'
```

Hai định nghĩa được hợp nhất theo quy tắc cấu hình GitLab: `unit_test` trong file gốc bổ sung hoặc ghi đè các khóa tương ứng của job cùng tên. Job vẫn có `stage: test` và `script: npm test` từ file include; `image` chuyển thành `node:22-alpine` và job có thêm biến `TEST_MODE`. Đây là lý do chỉ đọc file include có thể khiến người điều tra kết luận sai về image đang dùng.

`include:rules` có thể khiến một file chỉ được nạp trong một số loại pipeline. Chẳng hạn, cấu hình quét bảo mật chỉ được include khi pipeline chạy trên nhánh mặc định. Khi so sánh hai pipeline, hãy xác minh nguồn tạo pipeline và điều kiện include trước khi kết luận rằng hai pipeline đang dùng cùng một tập cấu hình.

Với include từ project khác hoặc URL bên ngoài, nên ghim phiên bản bằng tag hoặc commit ref ổn định khi quy trình yêu cầu tính tái lập. Nếu trỏ tới nhánh thay đổi liên tục, pipeline được tạo vào thời điểm khác có thể nhận nội dung include khác dù file gốc trong repository không đổi.

## 3. Kế thừa với default và extends

`default` khai báo các giá trị mặc định có thể được áp dụng cho job, ví dụ `image`, `before_script`, `retry`, `interruptible` hoặc `tags`. GitLab sao chép một khóa trong `default` vào job khi job đó chưa khai báo khóa tương ứng. Giá trị mặc định không tự động nối thêm vào giá trị đã có của job.

Ví dụ:

```yaml
stages:
  - verify
  - test

default:
  image: alpine:3.20
  before_script:
    - echo 'Chuẩn bị môi trường chung'

check_yaml:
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

Trong ví dụ, `check_yaml` nhận `image: alpine:3.20` và `before_script` mặc định. `unit_test` có image và `before_script` riêng nên dùng các giá trị đó; danh sách lệnh của job không được tự động nối với danh sách trong `default`. Có thể dùng `inherit:default` để kiểm soát việc job có nhận các giá trị mặc định hay không.

`extends` cho phép một job kế thừa cấu hình từ job khác, thường là job ẩn có tên bắt đầu bằng dấu chấm. Cách này phù hợp khi nhiều job cần chung image, cache, tags hoặc bước chuẩn bị.

```yaml
stages:
  - test
  - package

.node_template:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

unit_test:
  extends: .node_template
  stage: test
  script:
    - npm test

build:
  extends: .node_template
  stage: package
  script:
    - npm run build
```

Hai job `unit_test` và `build` kế thừa các thiết lập từ `.node_template`, sau đó bổ sung trường riêng. Cơ chế `extends` dùng hợp nhất sâu ngược (reverse deep merge): cấu hình ở job con ghi đè khóa tương ứng của job cha; các map lồng nhau có thể được hợp nhất theo khóa. Các giá trị dạng mảng như `script`, `before_script`, `after_script`, `rules` và `tags` được thay thế theo khai báo ở cấp con, không tự nối các phần tử của mảng cha và con.

Ví dụ nếu job con khai báo:

```yaml
unit_test:
  extends: .node_template
  before_script:
    - npm ci --prefer-offline
```

thì danh sách `before_script` hiệu lực của `unit_test` chỉ có lệnh `npm ci --prefer-offline`. Lệnh `npm ci` từ template không được tự động giữ lại. Nếu cần cả hai lệnh, hãy khai báo cả hai trong danh sách ở job con hoặc dùng cơ chế tái sử dụng phù hợp.

Một job có thể kế thừa từ nhiều job cha. Khi đó cần xem toàn bộ danh sách `extends` và thứ tự các template để hiểu khóa nào cung cấp giá trị cuối cùng. Giữ chuỗi kế thừa ngắn, tên template rõ nghĩa và tránh nhiều lớp ghi đè khiến người đọc khó xác định nguồn. GitLab giới hạn độ sâu kế thừa để tránh cấu hình quá phức tạp.

`inherit` cũng có thể kiểm soát việc nhận `default` hoặc biến toàn cục. Khi một job không nhận được giá trị mà bạn kỳ vọng, hãy kiểm tra cả `inherit` thay vì chỉ tìm khóa trong `default`.

## 4. YAML anchors, aliases và !reference

YAML anchors và aliases là cơ chế của YAML để tái sử dụng một phần nội dung trong cùng tài liệu. Dấu `&` đặt tên anchor, còn `*` tham chiếu đến anchor đó. Ví dụ:

```yaml
.common_setup:
  before_script: &common_script
    - npm ci
    - npm run lint

lint_and_test:
  image: node:22-alpine
  before_script: *common_script
  script:
    - npm test
```

Khi dùng anchors, cần chú ý phạm vi: anchor chỉ có hiệu lực trong file YAML nơi nó được khai báo. Không thể khai báo anchor trong một file include rồi tham chiếu trực tiếp bằng alias từ file khác. Ngoài ra, cần hiểu cấu trúc mảng và map để tránh vô tình tạo mảng lồng nhau khi dùng alias.

GitLab hỗ trợ `!reference` để tham chiếu một phần cấu hình từ job hoặc section khác, kể cả cấu hình được include. Ví dụ:

```yaml
.setup:
  before_script:
    - npm ci
    - npm run prepare

unit_test:
  before_script: !reference [.setup, before_script]
  script:
    - npm test
```

`!reference` có thể giúp tái sử dụng một danh sách lệnh mà không cần chép lại. Khi truy vết, hãy lần theo đường dẫn trong `!reference` đến job hoặc section nguồn, rồi xem các phần tử được chèn vào khóa nào. Cần nhớ rằng `!reference` được xử lý trước khi CI/CD inputs được nội suy, vì vậy không thể dùng nó như một cơ chế thay thế mọi loại biến hoặc biểu thức động.

## 5. Thứ tự và phạm vi của các biến

Biến CI/CD là một nguồn gây nhầm lẫn phổ biến vì giá trị có thể đến từ YAML hoặc từ cấu hình bên ngoài repository.

Trong YAML, biến có thể được khai báo ở cấp toàn cục:

```yaml
variables:
  APP_ENV: 'test'
  LOG_LEVEL: 'info'
```

hoặc ở cấp job:

```yaml
deploy_staging:
  stage: deploy
  variables:
    APP_ENV: 'staging'
  script:
    - ./scripts/deploy.sh
```

Biến khai báo ở cấp job có thể ghi đè biến cùng tên ở cấp toàn cục trong cấu hình YAML. Tuy nhiên, giá trị cuối cùng của một biến khi job chạy còn chịu ảnh hưởng của hệ thống phân cấp biến CI/CD của GitLab. Nguồn bên ngoài có thể gồm biến ở cấp instance, group, project, pipeline, schedule, trigger, deployment, dotenv report và các biến predefined. Thứ tự ưu tiên phụ thuộc loại biến và cấu hình; không nên suy luận toàn bộ giá trị runtime chỉ từ vị trí khai báo trong YAML.

Khi truy vết biến, hãy kiểm tra theo trình tự:

1. Tìm tên biến trong merged YAML và xác định nó được khai báo ở cấp toàn cục, job hay template.
2. Lần theo `extends`, `include`, `default` và `inherit` để hiểu giá trị từ YAML được tạo ra như thế nào.
3. Kiểm tra Settings → CI/CD → Variables ở phạm vi project và group; nếu có quyền phù hợp, xem cả biến instance.
4. Xác minh pipeline có nhận biến từ thao tác chạy thủ công, API, trigger, schedule hoặc pipeline cha hay không.
5. Kiểm tra dotenv artifact hoặc biến được tạo từ job trước nếu pipeline dùng cơ chế này.
6. Đối chiếu log job và thông tin runtime một cách an toàn. Không in token, mật khẩu hoặc khóa bí mật ra log để kiểm tra.

Biến có cờ `protected` chỉ được cung cấp trong các ngữ cảnh ref được bảo vệ theo cấu hình GitLab. Biến có cờ `masked` giúp che giá trị trong log theo các điều kiện của GitLab, nhưng không thay thế việc tránh ghi secret ra output. Environment scope cũng có thể khiến cùng tên biến có giá trị khác nhau giữa `staging` và `production`.

## 6. Xem merged YAML và kiểm tra cấu hình

GitLab cung cấp các công cụ để xem cấu hình tổng hợp và phát hiện lỗi trước khi pipeline chạy. Tên và vị trí điều khiển có thể thay đổi theo phiên bản GitLab, nhưng luồng thao tác thường là:

1. Mở project chứa `.gitlab-ci.yml`.
2. Vào CI/CD → Editor hoặc Pipeline editor.
3. Dùng chế độ xem **Full configuration** hoặc **View merged YAML** để xem nội dung tổng hợp, bao gồm cấu hình được include.
4. Dùng **Validate** hoặc CI Lint để kiểm tra cú pháp, tham chiếu và khả năng tạo pipeline.
5. Chọn đúng loại pipeline hoặc ngữ cảnh ref khi công cụ hỗ trợ, vì `include:rules` và `workflow:rules` có thể làm cấu hình khác nhau giữa các sự kiện.

CI Lint giúp phát hiện YAML sai cú pháp, khóa không hợp lệ hoặc cấu hình không thể tạo pipeline. Nó cũng có thể hiển thị merged YAML để người dùng kiểm tra kết quả hợp nhất. Việc lint thành công không đảm bảo mọi job sẽ chạy thành công: runner có thể thiếu, image không truy cập được, lệnh script có thể lỗi hoặc quyền triển khai có thể không đủ.

Khi điều tra một pipeline đã chạy, hãy đối chiếu cấu hình với pipeline cụ thể. Cấu hình include từ một ref có thể thay đổi sau đó; biến pipeline và nguồn tạo pipeline cũng có thể khác. Một lần kiểm tra file ở nhánh hiện tại không nhất thiết tái hiện chính xác cấu hình đã dùng cho một pipeline cũ.

## 7. Quy trình truy vết nguồn của một thiết lập

Giả sử job `deploy_staging` đang dùng image `alpine:3.21`, nhưng người vận hành không tìm thấy giá trị đó trong phần khai báo job ở file gốc. Có thể lần theo nguồn bằng quy trình sau:

**Bước 1: Xác định job và giá trị cần điều tra.** Mở pipeline, chọn job `deploy_staging`, ghi lại khóa cần truy vết, chẳng hạn `image`, `tags`, `before_script`, `rules` hoặc tên biến.

**Bước 2: Xem cấu hình sau hợp nhất.** Tìm job trong Full configuration hoặc merged YAML. Xác nhận giá trị hiệu lực được thể hiện trong cấu hình tổng hợp và xem job có còn tham chiếu `extends` hoặc `!reference` hay không.

**Bước 3: Tìm nơi khai báo trực tiếp.** Tìm tên job trong file `.gitlab-ci.yml` gốc và các file được include. Nếu job xuất hiện nhiều lần, ghi lại thứ tự include và nơi định nghĩa cuối cùng có ưu tiên.

**Bước 4: Lần theo kế thừa.** Nếu job dùng `extends`, mở từng template cha và kiểm tra khóa tương ứng. Với map lồng nhau, xem khóa nào được hợp nhất; với mảng, xác định danh sách nào thay thế danh sách trước.

**Bước 5: Kiểm tra giá trị mặc định và inherit.** Nếu khóa không xuất hiện trực tiếp, xem `default` và `inherit:default`. Nếu đang truy vết biến, xem `variables` toàn cục, biến job và `inherit:variables`.

**Bước 6: Kiểm tra nguồn ngoài YAML.** Với biến, xem CI/CD Variables ở project, group, instance, pipeline và các nguồn runtime khác. Với runner, kiểm tra runner thực sự nhận job và các tag phù hợp. Với environment, kiểm tra scope và quyền được áp dụng.

**Bước 7: Ghi lại chuỗi nguồn.** Tạo một ghi chú ngắn theo dạng: giá trị hiệu lực → khóa trong job → template hoặc file include → nguồn gốc ban đầu. Nếu giá trị đến từ Settings hoặc runtime, ghi rõ phạm vi và loại nguồn.

Ví dụ ghi nhận kết quả:

| Thiết lập | Giá trị hiệu lực | Nguồn cần truy vết |
| --- | --- | --- |
| `image` | `node:22-alpine` | `.node_template` trong `ci/node-jobs.yml`, được job `unit_test` kế thừa bằng `extends`. |
| `before_script` | `npm ci --prefer-offline` | Khai báo trực tiếp trong job `unit_test`, thay thế danh sách từ template. |
| `cache.paths` | `.npm/` | Map `cache` trong `.node_template`; job con không ghi đè khóa `paths`. |
| `APP_ENV` | `staging` | Biến ở job deploy hoặc biến bên ngoài có mức ưu tiên cao hơn; cần kiểm tra cấu hình biến và environment scope. |

Ghi lại cả nguồn lẫn quy tắc ghi đè giúp người khác có thể xác minh kết luận và giảm thời gian điều tra khi template hoặc file include thay đổi.

## 8. Ví dụ tổng hợp: từ file nguồn đến job hiệu lực

Giả sử repository có file `ci/base.yml`:

```yaml
default:
  image: alpine:3.20
  before_script:
    - echo 'Thiết lập mặc định'

.node_template:
  image: node:22-alpine
  before_script:
    - npm ci
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

unit_test:
  extends: .node_template
  stage: test
  script:
    - npm test
```

File `.gitlab-ci.yml` ở thư mục gốc:

```yaml
include:
  - local: '/ci/base.yml'

stages:
  - test
  - package

unit_test:
  before_script:
    - npm ci --cache .npm --prefer-offline
  variables:
    TEST_MODE: 'strict'
```

Khi áp dụng include và kế thừa, job `unit_test` có cấu hình hiệu lực về mặt khái niệm như sau:

```yaml
unit_test:
  image: node:22-alpine
  stage: test
  before_script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm test
  variables:
    TEST_MODE: 'strict'
```

Có thể giải thích từng giá trị:

- `image` đến từ `.node_template`; vì job có image qua kế thừa, giá trị `default.image` không được dùng cho job này.
- `stage` và `script` đến từ định nghĩa `unit_test` trong file include.
- `before_script` được khai báo lại trong file gốc nên danh sách lệnh từ template bị thay thế. Nó cũng không được nối thêm với `default.before_script`.
- `cache` đến từ template và được giữ lại vì job gốc không ghi đè khóa này.
- `TEST_MODE` được bổ sung tại định nghĩa job trong file gốc.

Đây là cách đọc cấu hình hiệu lực để minh họa quy tắc hợp nhất. Khi kiểm tra một dự án thật, hãy dùng Full configuration hoặc CI Lint của chính project để xác nhận cấu hình mà phiên bản GitLab đang xử lý.

## 9. Những giới hạn và lỗi dễ gặp khi truy vết

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không tìm thấy job trong file gốc | Job được định nghĩa trong file include hoặc component. | Mở merged YAML và lần theo `include`. |
| Giá trị trong job khác giá trị template | Job con hoặc file gốc ghi đè khóa được kế thừa. | Kiểm tra định nghĩa job trùng tên và chuỗi `extends`. |
| Lệnh trong `before_script` bị thiếu | Mảng ở job con thay thế mảng ở template hoặc default. | So sánh toàn bộ danh sách ở từng cấp; không giả định mảng được nối. |
| Cấu hình thay đổi giữa hai pipeline | `include:rules`, ref include hoặc biến đầu vào khác nhau. | So sánh nguồn pipeline, ref và phiên bản file include. |
| Merged YAML không cho biết giá trị secret | Secret nằm trong CI/CD Variables hoặc secret manager. | Kiểm tra phạm vi biến với quyền phù hợp; không in giá trị secret ra log. |
| Biến có giá trị khác dự kiến | Có nguồn biến ưu tiên cao hơn hoặc environment scope khác. | Kiểm tra loại biến, phạm vi project/group/instance, pipeline source và dotenv. |
| Runner không giống cấu hình mong đợi | Job bị ràng buộc bởi tags hoặc runner được gán ở phạm vi khác. | Xem tags của job và runner thực sự nhận job trong trang chi tiết. |
| CI Lint thành công nhưng job vẫn thất bại | Lỗi xảy ra khi thực thi script, tải image, truy cập mạng hoặc cấp quyền. | Xem log job, runner, image và quyền truy cập. |

Một lỗi khác là sửa trực tiếp file template mà không xem các project đang dùng template đó. Thay đổi ở một file include dùng chung có thể ảnh hưởng nhiều pipeline. Hãy review tác động, ghim ref và kiểm tra các project tiêu biểu trước khi phát hành thay đổi cấu hình dùng chung.

## 10. Nguyên tắc tổ chức cấu hình dễ truy vết

- Đặt tên file include và job template theo mục đích, chẳng hạn `node-jobs.yml`, `.node_test_template` hoặc `.deploy_template`.
- Giữ một nguồn có thẩm quyền cho mỗi thiết lập dùng chung; hạn chế ghi đè cùng khóa qua nhiều tầng.
- Ghim ref cho cấu hình dùng chung khi cần tái lập pipeline.
- Tách biến cấu hình thông thường khỏi secrets; lưu secrets trong cơ chế quản lý biến bảo mật phù hợp.
- Giữ chuỗi `extends` ngắn và ghi rõ các trường hợp job con chủ ý thay thế mảng từ template.
- Dùng Full configuration và CI Lint khi review thay đổi `.gitlab-ci.yml` hoặc file include.
- Khi xử lý sự cố, đối chiếu đúng pipeline, ref và nguồn tạo pipeline; không mặc định cấu hình hiện tại giống cấu hình của lần chạy cũ.
- Ghi lại đường dẫn nguồn của thiết lập quan trọng để người vận hành có thể lần ngược và sửa đúng nơi.

Khi biết cách đọc cấu hình sau hợp nhất, người phát triển có thể giải thích vì sao một job nhận image, script, rule, cache hoặc biến cụ thể. Việc truy vết từ giá trị hiệu lực về file include, template, giá trị mặc định và nguồn biến giúp pipeline GitLab CI/CD dễ review, dễ điều tra và an toàn hơn khi được mở rộng cho nhiều nhóm và môi trường.
