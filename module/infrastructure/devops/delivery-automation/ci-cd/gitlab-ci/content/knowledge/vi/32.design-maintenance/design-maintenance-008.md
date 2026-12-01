# Giảm cấu hình trùng mà không tạo tầng kế thừa khó truy vết

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, pipeline được mô tả bằng `.gitlab-ci.yml` với job, stage, rule và runner để tự động hóa build, kiểm thử, đóng gói và triển khai. Khi số lượng job tăng lên, nhiều đoạn cấu hình thường lặp lại: image, cache, tags, thiết lập dependency, quy tắc chạy hoặc các bước chuẩn bị môi trường. Sao chép các đoạn này khiến việc bảo trì tốn công và dễ lệch cấu hình giữa những job có cùng trách nhiệm.

GitLab CI/CD cung cấp nhiều cách tái sử dụng cấu hình như `default`, hidden job kết hợp `extends`, YAML anchors và `include`. Mỗi cách có phạm vi và quy tắc hợp nhất khác nhau. Nếu kết hợp chúng thiếu chủ đích, pipeline có thể có nhiều tầng kế thừa, giá trị bị ghi đè ở file khác hoặc một thay đổi nhỏ làm job mất `rules`, `script` hay `tags` mà người sửa không nhận ra.

Bài học này giúp nhận diện phần cấu hình thực sự nên dùng chung, chọn cơ chế đơn giản phù hợp, thiết kế ranh giới giữa các file và kiểm tra cấu hình sau khi tái cấu trúc.

## 1. Nhận diện cấu hình trùng trước khi tạo mẫu dùng chung

Không phải hai job có vài dòng giống nhau thì nhất thiết phải kế thừa từ cùng một template. Trước khi trừu tượng hóa, hãy xác định phần giống nhau có cùng ý nghĩa và cùng vòng đời hay không.

Ví dụ, nhiều job kiểm thử có thể cùng dùng image Node.js, cache thư mục npm và lệnh cài dependency. Đây là phần có thể dùng chung nếu các job thực sự dùng cùng phiên bản Node.js và cùng quy trình cài đặt. Nhưng hai job triển khai staging và production có thể cùng một vài dòng `script` trong khi khác nhau đáng kể về quyền, môi trường, điều kiện chạy và yêu cầu phê duyệt. Gom toàn bộ chúng vào một template lớn có thể che khuất những khác biệt quan trọng.

Hãy nhóm cấu hình trùng theo mục đích:

| Nhóm cấu hình | Ví dụ | Cách tái sử dụng thường phù hợp |
| --- | --- | --- |
| Thiết lập mặc định thật sự chung | `interruptible`, `retry`, `before_script` chung cho mọi job | `default` ở cấp pipeline |
| Bộ khung cho một loại job | image, cache, tags và thiết lập kiểm thử cho các job test | Hidden job và `extends` |
| Một đoạn YAML nhỏ dùng nhiều lần trong cùng file | Danh sách biến hoặc một đoạn cấu hình lặp ngắn | YAML anchors và merge key |
| Cấu hình dùng chung giữa nhiều file | Các template build/test hoặc quy tắc triển khai dùng ở nhiều pipeline | `include` cùng hidden job/`extends` |
| Quy trình chuẩn hóa dùng ở nhiều dự án | Một thành phần build, scan hoặc release có giao diện đầu vào rõ ràng | CI/CD components hoặc project include được quản lý phiên bản |

Nếu đoạn cấu hình chỉ xuất hiện hai lần và thay đổi rất hiếm, việc giữ nguyên có thể dễ hiểu hơn tạo thêm một lớp gián tiếp. Mục tiêu là giảm số nơi phải cập nhật mà vẫn giúp người đọc xác định được cấu hình hiệu lực của một job.

## 2. Chọn đúng cơ chế tái sử dụng

### `default`: giá trị mặc định cho toàn pipeline

`default` phù hợp với những thiết lập có thể áp dụng cho phần lớn hoặc toàn bộ job, chẳng hạn `image`, `retry`, `interruptible`, `before_script` hay `cache`. Các keyword hỗ trợ `default` được GitLab quy định; không thể đặt tùy ý mọi keyword vào khối này.

Ví dụ:

```yaml
default:
  image: alpine:3.21
  interruptible: true
  retry:
    max: 1
    when:
      - runner_system_failure

stages:
  - test

lint:
  stage: test
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh
```

Hai job trên nhận các giá trị mặc định mà chúng không tự khai báo. Nếu một job tự định nghĩa cùng keyword, giá trị của job thay thế giá trị mặc định cho keyword đó; GitLab không tự nối hai mảng `before_script` hoặc `cache` lại với nhau. Vì vậy, `default` nên chứa những giá trị thực sự phổ quát, không nên trở thành nơi tập trung mọi thiết lập của mọi loại job.

Job có thể kiểm soát việc nhận giá trị mặc định bằng `inherit:default`. Ví dụ:

```yaml
publish_docs:
  inherit:
    default: false
  script:
    - ./ci/publish-docs.sh
```

Trong ví dụ này, `publish_docs` không nhận các keyword từ `default`. Dùng tùy chọn này khi có lý do cụ thể và ghi rõ lý do trong cấu hình hoặc tài liệu của pipeline; nếu nhiều job phải tắt toàn bộ default, có thể thiết kế lại phạm vi mặc định cho hợp lý hơn.

### Hidden job và `extends`: bộ khung cho một nhóm job

Một job có tên bắt đầu bằng dấu chấm, chẳng hạn `.node_test`, là hidden job. GitLab không đưa hidden job vào danh sách job thực thi độc lập. Job khác có thể kế thừa cấu hình của nó bằng `extends`.

```yaml
.node_test:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_test
  script:
    - npm run lint

unit_test:
  extends: .node_test
  script:
    - npm test
```

Hai job thực thi có chung image, stage, cache và bước chuẩn bị dependency. Phần `script` riêng vẫn nằm ở từng job, nên mục đích của mỗi job dễ nhận biết. Nếu sau này cần đổi image hoặc cách cài dependency, chỉ cần cập nhật `.node_test`.

`extends` thực hiện hợp nhất ngược theo khóa: các map lồng nhau có thể được hợp nhất, trong khi các giá trị dạng mảng được thay thế bởi mảng ở cấu hình có độ ưu tiên cao hơn. Cấu hình của job con có thể ghi đè cấu hình cha. Điều này có nghĩa là khi job con khai báo `before_script`, `script`, `rules`, `tags` hoặc một mảng khác, không nên giả định các phần tử của mảng cha sẽ được giữ lại.

Ví dụ dưới đây minh họa việc ghi đè `before_script`:

```yaml
.base_job:
  before_script:
    - echo "Chuẩn bị chung"
    - ./ci/check-environment.sh

special_test:
  extends: .base_job
  before_script:
    - echo "Chuẩn bị riêng cho test đặc biệt"
  script:
    - ./ci/special-test.sh
```

Trong `special_test`, mảng `before_script` do job con khai báo thay thế mảng của `.base_job`; hai lệnh chuẩn bị từ cha không tự động được nối vào. Nếu cần giữ cả hai, hãy thiết kế một cấu hình dùng chung phù hợp, tham chiếu rõ phần cần tái sử dụng hoặc viết lại chuỗi bước theo cách dễ đọc và kiểm tra.

GitLab hỗ trợ nhiều parent trong `extends`, nhưng mỗi parent bổ sung thêm một nguồn cần lần theo. Các parent được hợp nhất theo thứ tự; cấu hình ở parent có độ ưu tiên cao hơn có thể ghi đè parent trước, và job con tiếp tục có thể ghi đè chúng. Tránh tạo chuỗi kế thừa dài hoặc nhiều parent chồng chéo. Một template chuyên biệt kế thừa từ một template nền thường dễ hiểu hơn một mạng lưới template mà mỗi job phải dò qua nhiều nơi.

### YAML anchors: tái sử dụng đoạn YAML trong cùng file

YAML anchor (`&`) đặt tên cho một node YAML; alias (`*`) sử dụng lại node đó. Merge key (`<<`) có thể đưa các trường từ map được neo vào map khác. Cách này hữu ích cho một đoạn nhỏ, cục bộ trong cùng file `.gitlab-ci.yml`.

```yaml
.linux_defaults: &linux_defaults
  image: alpine:3.21
  tags:
    - linux-small

lint:
  <<: *linux_defaults
  stage: test
  script:
    - ./ci/lint.sh

unit_test:
  <<: *linux_defaults
  stage: test
  script:
    - ./ci/unit-test.sh
```

Anchor được phân giải trong phạm vi tài liệu YAML nơi nó được khai báo; không thể khai báo anchor trong một file được include rồi tham chiếu alias đó trực tiếp từ file khác. Khi cần tái sử dụng giữa nhiều file, hãy dùng cơ chế cấu hình của GitLab như `include` và hidden job kết hợp `extends`.

Anchors phù hợp với đoạn ngắn, ít ngữ nghĩa kế thừa. Nếu một cấu hình cần có tên thể hiện vai trò, có nhiều job con hoặc cần ghi đè có chủ đích, hidden job với `extends` thường giúp người đọc hiểu ý định rõ hơn.

### `include`: chia cấu hình theo file và ranh giới trách nhiệm

`include` đưa cấu hình từ file khác vào cấu hình pipeline. Có thể include file trong repository, từ project khác, URL hoặc template được GitLab hỗ trợ. Ví dụ chia template kiểm thử và triển khai thành file riêng:

```yaml
# .gitlab-ci.yml
include:
  - local: '/.gitlab/ci/test-jobs.yml'
  - local: '/.gitlab/ci/deploy-jobs.yml'

stages:
  - test
  - deploy
```

Trong `.gitlab/ci/test-jobs.yml`:

```yaml
.python_test:
  image: python:3.12-slim
  before_script:
    - python --version
    - pip install -r requirements-dev.txt

unit_test:
  extends: .python_test
  stage: test
  script:
    - pytest tests/unit
```

File include giúp tách nhóm cấu hình theo trách nhiệm, nhưng việc chia file không tự làm pipeline dễ hiểu hơn. Nếu phải mở nhiều file chỉ để biết một job có `image`, `rules` và `script` nào, ranh giới file đang gây thêm chi phí truy vết.

GitLab hợp nhất các cấu hình được include theo thứ tự khai báo; các cấu hình trùng tên có thể được hợp nhất và giá trị ở phần có độ ưu tiên cao hơn ghi đè các khóa tương ứng. Cấu hình khai báo trực tiếp trong `.gitlab-ci.yml` có thể ghi đè phần được include. Do đó, khi một job có định nghĩa ở nhiều file, cần kiểm tra toàn bộ nguồn cấu hình và thứ tự include để hiểu kết quả cuối cùng.

Với `include:local`, đường dẫn được tính từ thư mục gốc repository. Với include từ project khác hoặc nguồn bên ngoài, hãy quản lý ref/phiên bản rõ ràng để thay đổi ở nguồn dùng chung không âm thầm làm thay đổi pipeline của dự án. Không nên phụ thuộc vào một nhánh di động cho cấu hình triển khai quan trọng nếu nhóm cần khả năng tái lập và kiểm toán.

### CI/CD components: tái sử dụng có giao diện giữa các dự án

Khi nhiều repository cần dùng cùng một quy trình chuẩn hóa, CI/CD component có thể cung cấp cấu hình được đóng gói và phiên bản hóa với các input được khai báo. Ví dụ, nhiều dự án có thể dùng một component kiểm tra bảo mật với input để chọn đường dẫn hoặc chế độ quét.

Component phù hợp khi có chủ sở hữu, phiên bản, tài liệu và giao diện đầu vào ổn định. Với một vài job chỉ dùng trong một repository, tạo component thường quá nặng; hidden job và `include:local` đơn giản hơn. Hãy xem component như một giao diện được quản lý giữa các dự án, không phải nơi chuyển mọi đoạn YAML nhỏ.

## 3. Hiểu quy tắc hợp nhất để tránh ghi đè ngoài ý muốn

Tái sử dụng cấu hình an toàn đòi hỏi biết rõ giá trị cuối cùng được tạo ra như thế nào. Có ba quy tắc thường gây nhầm lẫn:

1. `default` cung cấp giá trị cho job chưa định nghĩa keyword tương ứng. Job tự định nghĩa keyword đó sẽ thay thế giá trị default, không tự động ghép hai cấu hình.
2. `extends` hợp nhất các map theo khóa, nhưng mảng được thay thế. Một mảng `rules` hoặc `script` ở job con có thể làm mất toàn bộ mảng từ template cha.
3. `include` hợp nhất nhiều nguồn cấu hình theo thứ tự; cùng một job có thể được định nghĩa ở nhiều file và giá trị ưu tiên cao hơn có thể ghi đè khóa trước đó.

Bảng sau tóm tắt cách chọn và rủi ro chính:

| Cơ chế | Phạm vi | Điểm cần nhớ | Rủi ro khi lạm dụng |
| --- | --- | --- | --- |
| `default` | Toàn pipeline | Job nhận keyword mặc định khi không tự định nghĩa keyword đó | Mặc định quá rộng làm job đặc biệt khó hiểu hoặc phải tắt default liên tục |
| Hidden job + `extends` | Các job trong cấu hình đã hợp nhất | Map hợp nhất theo khóa; mảng bị thay thế | Chuỗi kế thừa sâu, nhiều parent hoặc ghi đè mảng ngoài ý muốn |
| YAML anchors | Một tài liệu YAML | Alias dùng lại node đã neo trong cùng file | Khó theo dõi khi alias nhiều, không dùng xuyên file |
| `include` | Nhiều file hoặc project | Các nguồn được hợp nhất theo thứ tự và có thể ghi đè nhau | Cấu hình phân tán, ref nguồn không ổn định, trùng tên job |
| CI/CD components | Nhiều dự án | Thành phần có phiên bản và input | Tạo lớp đóng gói không cần thiết hoặc giao diện quá rộng |

Đặc biệt chú ý đến các mảng như `script`, `before_script`, `after_script`, `rules`, `tags`, `needs` và `services`. Khi job con định nghĩa một mảng mới, hãy xem đó là một thay thế có chủ ý. Nếu yêu cầu thực sự là bổ sung phần tử vào mảng dùng chung, cần chọn cách kết hợp được GitLab hỗ trợ và làm kết quả cuối cùng đủ rõ cho người bảo trì; không dựa vào giả định rằng `extends` tự nối mảng.

## 4. Thiết kế template nông, rõ vai trò

Một cấu trúc dễ bảo trì thường có ba lớp trách nhiệm tối đa:

- `default`: các giá trị áp dụng rộng rãi cho pipeline.
- Template theo loại job: cấu hình chung cho build, test, scan hoặc deploy.
- Job thực thi: tên, stage, script và điều kiện riêng của công việc cụ thể.

Không nhất thiết phải tạo đủ cả ba lớp. Nếu một job chỉ cần vài giá trị mặc định, dùng `default`. Nếu nhiều job cùng loại có bộ khung rõ ràng, tạo một hidden job. Nếu cấu hình dùng chung giữa nhiều nhóm hoặc dự án, cân nhắc include hay component.

Ví dụ dưới đây có một template nền và một template kiểm thử chuyên biệt. Job thực thi chỉ kế thừa template kiểm thử:

```yaml
default:
  interruptible: true

.container_job:
  image: alpine:3.21
  tags:
    - linux-docker

.shell_check:
  extends: .container_job
  before_script:
    - apk add --no-cache bash shellcheck

shellcheck:
  extends: .shell_check
  stage: test
  script:
    - shellcheck ci/*.sh

shell_format_check:
  extends: .shell_check
  stage: test
  script:
    - ./ci/check-shell-format.sh
```

Ở đây, `.container_job` mô tả môi trường container chung, `.shell_check` bổ sung toolchain cho kiểm tra shell, còn hai job cuối mô tả hai hành động riêng. Người đọc có thể lần theo tối đa hai template để hiểu cấu hình. Nếu thêm nhiều lớp như `.base`, `.linux`, `.docker`, `.tooling`, `.quality`, `.test` mà mỗi lớp chỉ thay một thuộc tính, hãy xem xét gộp chúng.

Một template tốt có tên theo vai trò hoặc năng lực, chẳng hạn `.node_test`, `.docker_build` hay `.deploy_base`. Tránh tên mơ hồ như `.common2`, `.default_job` hoặc `.base_final`, vì tên không giải thích được job nhận những hành vi nào.

## 5. Ví dụ refactor từ cấu hình lặp

Giả sử ban đầu có ba job Node.js gần giống nhau:

```yaml
lint:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm run lint

unit_test:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm test

type_check:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline
  script:
    - npm run typecheck
```

Có thể đưa phần giống nhau vào một template:

```yaml
.node_quality:
  image: node:22.11.0-bookworm-slim
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  before_script:
    - npm ci --cache .npm --prefer-offline

lint:
  extends: .node_quality
  script:
    - npm run lint

unit_test:
  extends: .node_quality
  script:
    - npm test

type_check:
  extends: .node_quality
  script:
    - npm run typecheck
```

Sau refactor, thay đổi image, cache hoặc cách cài dependency được thực hiện tại một nơi. Các job vẫn giữ `script` riêng, nên pipeline cho thấy rõ từng bước kiểm tra.

Trước khi áp dụng, hãy xác nhận ba job thực sự cần cùng image, stage, cache và quy trình cài đặt. Nếu một job cần phiên bản Node.js khác hoặc chạy trên runner khác, có thể tạo template riêng hoặc ghi đè có chủ ý. Khi ghi đè `cache` hoặc `before_script`, nhớ rằng mảng và map có quy tắc hợp nhất khác nhau; kiểm tra cấu hình kết quả để chắc chắn các thiết lập cần thiết vẫn còn.

## 6. Những kiểu trừu tượng hóa làm pipeline khó truy vết

### Kế thừa nhiều tầng nhưng mỗi tầng không có trách nhiệm rõ

Một job kế thừa từ `.base`, `.linux`, `.docker`, `.node`, `.test`, rồi `.test_fast` buộc người bảo trì mở nhiều phần để hiểu một job. Nếu các lớp chỉ chuyển tiếp cấu hình hoặc thay một giá trị nhỏ, gộp chúng thành một template theo vai trò.

### Nhiều parent cùng sửa một keyword

Ví dụ một job kế thừa `.base_test` và `.secure_job`, trong đó cả hai cùng khai báo `before_script`, `rules` và `tags`. Kết quả phụ thuộc thứ tự parent và cấu hình con. Đây là nguồn gây bất ngờ khi thêm parent mới. Mỗi template nên sở hữu một nhóm trách nhiệm rõ ràng; tránh để nhiều parent cùng định nghĩa một keyword nếu không có quy ước ưu tiên được ghi nhận.

### Một template chứa mọi hành vi của mọi loại job

Template có nhiều biến điều khiển như `ENABLE_BUILD`, `RUN_SCAN`, `PUBLISH_IMAGE`, `DEPLOY_PRODUCTION` và nhiều nhánh `rules` sẽ khó hiểu hơn các job tách biệt. Khi template trở thành một pipeline mini với nhiều chế độ, hãy tách theo mục đích thực tế như build, test và deploy.

### Include quá nhiều file nhỏ

Chia một keyword hoặc một job đơn giản thành một file riêng làm người đọc phải chuyển qua lại giữa nhiều file. Chỉ tách file khi ranh giới đó có ý nghĩa: nhóm job, quy trình, đội sở hữu hoặc cấu hình dùng chung giữa dự án.

### Dựa vào nhánh di động cho cấu hình dùng chung

Nếu dự án include cấu hình từ một repository khác theo nhánh luôn thay đổi, cùng một commit của dự án có thể nhận cấu hình khác nhau theo thời gian. Với pipeline cần tái lập, hãy tham chiếu tag hoặc commit đã được kiểm soát và cập nhật phiên bản theo quy trình review.

### Dùng `default` để giấu khác biệt giữa các môi trường

Nếu một số job phải liên tục ghi đè `image`, `tags`, `cache` hoặc `before_script`, có thể các job đó không thuộc cùng một nhóm. Chia default theo phạm vi hợp lý hoặc chuyển cấu hình chuyên biệt vào template riêng.

## 7. Kiểm tra cấu hình sau khi refactor

Refactor YAML có thể làm pipeline vẫn hợp lệ về cú pháp nhưng hành vi thay đổi. Hãy kiểm tra cả cấu hình đã hợp nhất và kết quả thực thi.

1. **Dùng CI Lint:** kiểm tra cú pháp, include và tính hợp lệ của cấu hình theo phiên bản GitLab đang dùng. Khi có thể, dùng tính năng mô phỏng pipeline để xem job nào được tạo bởi các `rules`.
2. **Kiểm tra job hiệu lực:** xác nhận mỗi job có đúng `stage`, `image`, `tags`, `variables`, `cache`, `before_script`, `script`, `rules`, `needs` và `artifacts`.
3. **Kiểm tra các mảng:** xác nhận việc ghi đè `rules`, `script`, `before_script`, `tags` hoặc `needs` không vô tình loại bỏ phần tử bắt buộc.
4. **Kiểm tra thứ tự include:** xác nhận nguồn cấu hình và thứ tự hợp nhất đúng như dự kiến; tìm các job cùng tên được định nghĩa ở nhiều file.
5. **Chạy các tình huống đại diện:** kiểm tra branch chính, merge request, tag, pipeline theo lịch và pipeline triển khai nếu chúng có quy tắc khác nhau.
6. **So sánh trước và sau:** số job được tạo, điều kiện chạy, artifact, dependency và kết quả đầu ra phải giữ nguyên trừ thay đổi đã chủ đích.
7. **Cập nhật tài liệu:** mô tả template dùng chung, chủ sở hữu, phiên bản include/component và cách tạo job mới theo mẫu.

CI Lint xác nhận cấu hình có thể được phân tích; nó không tự chứng minh pipeline đáp ứng mọi yêu cầu nghiệp vụ. Một pipeline hợp lệ vẫn có thể bỏ sót job production, mất artifact hoặc chạy deploy ở nhánh sai nếu `rules` bị thay thế ngoài ý muốn.

## 8. Quy trình giảm trùng lặp an toàn

Khi bảo trì một pipeline đã phát triển lâu, hãy tiến hành theo từng nhóm job:

1. Liệt kê các đoạn cấu hình trùng và nhóm chúng theo mục đích, không chỉ theo số dòng giống nhau.
2. Xác định phạm vi sử dụng: một job, một nhóm job, một file, một repository hay nhiều dự án.
3. Chọn cơ chế đơn giản nhất phù hợp: `default`, hidden job + `extends`, YAML anchor, `include` hoặc component.
4. Tạo một template có tên thể hiện vai trò; giữ phần khác biệt của từng job ở ngay job thực thi.
5. Giữ số tầng kế thừa thấp và tránh nhiều parent cùng sở hữu một keyword.
6. Kiểm tra các quy tắc hợp nhất, đặc biệt với mảng và cấu hình trùng tên từ nhiều include.
7. Chạy CI Lint, kiểm tra cấu hình hiệu lực và thử các loại pipeline quan trọng.
8. Ghi nhận cách sử dụng và chủ sở hữu của cấu hình dùng chung để thay đổi sau này có thể được review đúng nơi.

## 9. Checklist thiết kế

- [ ] Mỗi phần cấu hình dùng chung có cùng mục đích và vòng đời.
- [ ] `default` chỉ chứa các giá trị thực sự phổ quát.
- [ ] Hidden job có tên mô tả vai trò và được dùng cho nhóm job tương đồng.
- [ ] Số tầng `extends` đủ nông để lần theo nhanh.
- [ ] Các parent không chồng chéo trách nhiệm hoặc cùng sửa một keyword mà thiếu quy ước.
- [ ] Đã hiểu rõ map được hợp nhất và mảng bị thay thế trong `extends`.
- [ ] YAML anchors chỉ được dùng trong phạm vi file nơi chúng được khai báo.
- [ ] Include được chia theo ranh giới có ý nghĩa và nguồn ngoài được khóa phiên bản phù hợp.
- [ ] Không có job trùng tên bị ghi đè ngoài ý muốn giữa các file.
- [ ] CI Lint và các tình huống pipeline đại diện đã được kiểm tra.
- [ ] Tài liệu chỉ rõ cách dùng template và nơi quản lý cấu hình chung.

Một pipeline dễ bảo trì cho phép người đọc bắt đầu từ tên job, lần theo một số ít template có tên rõ ràng và hiểu được cấu hình cuối cùng mà không phải đoán thứ tự ghi đè. Giảm cấu hình trùng có giá trị khi nó làm thay đổi một nơi và giữ hành vi nhất quán; nếu một lớp tái sử dụng khiến hành vi bị che khuất, hãy đơn giản hóa lớp đó.
