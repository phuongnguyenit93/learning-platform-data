# inherit để kiểm soát kế thừa cấu hình mặc định

Trong một pipeline GitLab CI/CD, nhiều job thường dùng chung môi trường chạy, lệnh chuẩn bị hoặc một số biến cấu hình. Nếu lặp lại các thiết lập đó trong từng job, tệp .gitlab-ci.yml nhanh chóng dài và khó bảo trì. GitLab cung cấp `default` để khai báo một số cấu hình dùng chung và phần `variables` ở cấp cao nhất để khai báo biến toàn cục cho các job.

Tuy nhiên, không phải job nào cũng cần nhận toàn bộ cấu hình chung. Job triển khai production có thể cần một image riêng, không chạy lệnh chuẩn bị dành cho kiểm thử, hoặc chỉ cần một vài biến cấu hình. Từ khóa `inherit` cho phép từng job lựa chọn nội dung kế thừa từ `default` và từ phần `variables` toàn cục. Nhờ đó, pipeline có thể tái sử dụng cấu hình chung mà vẫn giữ được ranh giới rõ ràng giữa các loại công việc.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Người học sẽ tìm hiểu phạm vi của `inherit:default` và `inherit:variables`, cách chọn kế thừa toàn bộ hoặc một phần, cách kết hợp với cấu hình riêng của job và những nhầm lẫn thường gặp khi kiểm soát kế thừa.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích của `default`, biến toàn cục và từ khóa `inherit`.
- Phân biệt `inherit:default` với `inherit:variables`.
- Dùng `true`, `false` hoặc danh sách tên để lựa chọn nội dung kế thừa.
- Kết hợp cấu hình được kế thừa với cấu hình riêng của từng job.
- Phân biệt cơ chế `inherit` với `extends` và các nguồn biến CI/CD khác.
- Thiết kế quy tắc kế thừa phù hợp để pipeline dễ đọc, an toàn và dễ bảo trì.

## Vì sao cần kiểm soát kế thừa?

Hãy hình dung một dự án có các job kiểm tra mã nguồn, chạy unit test, đóng gói và triển khai. Hầu hết job dùng cùng container image, cùng lệnh chuẩn bị môi trường và cùng một số biến như `APP_ENV`. Nếu khai báo lặp lại các giá trị này ở mọi job, khi cần nâng phiên bản image hoặc thay đổi lệnh chuẩn bị, nhóm phải sửa nhiều vị trí. Việc bỏ sót một job có thể khiến các bước chạy trong môi trường khác nhau.

GitLab cho phép khai báo một số cấu hình chung trong `default` và biến toàn cục trong `variables`. Các job có thể nhận những cấu hình này theo hành vi mặc định. Nhưng một job triển khai đặc biệt có thể cần image công cụ phát hành, không cần lệnh cài đặt thư viện của ứng dụng và chỉ cần biến `DEPLOY_REGION`. Nếu không kiểm soát kế thừa, job có thể nhận những thiết lập không phù hợp hoặc có nguy cơ xung đột với môi trường riêng của nó.

`inherit` giải quyết vấn đề này bằng cách cho phép job quyết định:

- Nhận tất cả các từ khóa trong `default`, không nhận từ khóa nào, hoặc chỉ nhận một số từ khóa được chọn.
- Nhận tất cả biến YAML toàn cục, không nhận biến nào, hoặc chỉ nhận một số biến được chọn.

Điều này giúp cấu hình dùng chung được tái sử dụng có chủ đích. Mỗi job chỉ nhận những thiết lập phù hợp với nhiệm vụ của nó.

## Phân biệt default, variables và inherit

Ba thành phần có vai trò khác nhau:

| Thành phần | Phạm vi | Nội dung được kiểm soát |
|---|---|---|
| `default` | Cấp cao nhất của cấu hình | Các từ khóa mặc định được GitLab hỗ trợ, ví dụ `image`, `before_script`, `after_script`, `cache`, `retry`, `services`, `tags` |
| `variables` | Cấp cao nhất của cấu hình | Các biến CI/CD được định nghĩa trong YAML và có thể được các job sử dụng |
| `inherit` | Bên trong cấu hình của từng job | Job nhận toàn bộ, một phần hay không nhận cấu hình từ `default` và biến toàn cục |

Ví dụ, `default` cung cấp image và lệnh chuẩn bị dùng chung; phần `variables` khai báo `APP_ENV` và `LOG_LEVEL`; còn `inherit` nằm trong một job để điều chỉnh job đó sẽ nhận những phần nào.

`inherit` là cấu hình ở cấp job. Nó không được khai báo như một bộ lọc toàn cục bên trong `default`. Mỗi job có thể có chính sách kế thừa riêng, phù hợp với nhiệm vụ của job đó.

## Kiểm soát kế thừa từ default

`inherit:default` điều khiển việc job nhận các từ khóa được khai báo trong khối `default` ở cấp cao nhất.

### Kế thừa toàn bộ

Nếu không khai báo `inherit:default`, job mặc định nhận các từ khóa `default` theo quy tắc của GitLab. Có thể viết rõ `true` để thể hiện chủ ý:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare common environment"
  retry: 1

unit_test:
  stage: test
  inherit:
    default: true
  script:
    - echo "Run unit tests"
~~~

Trong ví dụ, job `unit_test` nhận `image`, `before_script` và `retry` từ `default`. Lệnh trong `before_script` chạy trước các lệnh trong `script` theo quy trình của job.

### Không kế thừa cấu hình mặc định

Đặt `inherit` với `default: false` để job không nhận các từ khóa từ khối `default`:

~~~yaml
release:
  stage: deploy
  inherit:
    default: false
  image: registry.example.com/release-tools:2.1
  script:
    - ./release.sh
~~~

Job `release` không nhận `image`, `before_script` hay `retry` được khai báo trong `default`. Nó sử dụng image do chính job chỉ định. Nếu cần một từ khóa như `retry` hoặc `before_script`, người viết phải khai báo lại trong job.

Khi `inherit` đặt `default: false`, job không nhận các từ khóa mặc định. Thiết lập này không xóa cấu hình riêng của job và cũng không tự động tắt các biến toàn cục YAML; phần biến được điều khiển riêng bằng `inherit:variables`.

### Chỉ kế thừa một số từ khóa

Có thể truyền danh sách tên từ khóa cho `inherit:default` để job chỉ nhận những phần cần thiết:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Install application dependencies"
  retry: 1
  interruptible: true

smoke_test:
  stage: test
  inherit:
    default:
      - image
      - retry
  script:
    - echo "Run smoke tests"
~~~

Job `smoke_test` nhận `image` và `retry`. Nó không nhận `before_script` và `interruptible` từ `default`. Cách này hữu ích khi một phần cấu hình chung có giá trị cho nhiều job, nhưng một số thiết lập khác chỉ phù hợp với một nhóm công việc.

Danh sách phải dùng tên từ khóa hợp lệ của `default`. Nếu thêm nhầm tên hoặc viết sai chính tả, cấu hình có thể bị CI Lint từ chối.

## Kiểm soát kế thừa biến toàn cục

Phần `variables` ở cấp cao nhất khai báo các biến YAML toàn cục. Theo mặc định, các job kế thừa những biến này. `inherit:variables` cho phép giới hạn biến nào được chuyển đến một job.

### Kế thừa toàn bộ biến

Khi không khai báo `inherit:variables`, job nhận các biến toàn cục theo mặc định. Có thể ghi rõ `true`:

~~~yaml
variables:
  APP_ENV: "test"
  LOG_LEVEL: "info"
  DEPLOY_REGION: "ap-southeast-1"

unit_test:
  stage: test
  inherit:
    variables: true
  script:
    - echo "Environment: $APP_ENV"
    - echo "Log level: $LOG_LEVEL"
~~~

Job `unit_test` có thể sử dụng các biến `APP_ENV`, `LOG_LEVEL` và `DEPLOY_REGION` đã khai báo ở cấp cao nhất, dù ví dụ chỉ in ra hai biến đầu.

### Không kế thừa biến toàn cục

Đặt `inherit` với `variables: false` để job không nhận các biến được khai báo trong phần `variables` toàn cục:

~~~yaml
variables:
  DEPLOY_REGION: "ap-southeast-1"
  LOG_LEVEL: "info"

publish:
  stage: deploy
  inherit:
    variables: false
  variables:
    RELEASE_CHANNEL: "stable"
  script:
    - echo "Channel: $RELEASE_CHANNEL"
    - ./publish.sh
~~~

Job `publish` không nhận `DEPLOY_REGION` và `LOG_LEVEL` từ phần `variables` cấp cao nhất. Biến `RELEASE_CHANNEL` được khai báo riêng bên trong job vẫn có thể được sử dụng. Đây là điểm quan trọng: tắt kế thừa biến toàn cục không đồng nghĩa cấm job có biến riêng.

Khi `inherit` đặt `variables: false`, job vẫn có thể nhận những biến mà GitLab cung cấp từ các nguồn khác. Các biến predefined và những biến được cấp từ project, group hoặc instance settings có cơ chế riêng. Thiết lập này điều khiển việc kế thừa các biến được khai báo trong phần `variables` toàn cục của tệp cấu hình.

### Chỉ kế thừa một số biến

Nếu job chỉ cần một vài biến toàn cục, hãy dùng danh sách tên biến:

~~~yaml
variables:
  APP_ENV: "production"
  DEPLOY_REGION: "ap-southeast-1"
  LOG_LEVEL: "info"
  LEGACY_MODE: "false"

deploy_app:
  stage: deploy
  inherit:
    variables:
      - APP_ENV
      - DEPLOY_REGION
  script:
    - echo "Deploy $APP_ENV to $DEPLOY_REGION"
    - ./deploy.sh
~~~

Job `deploy_app` nhận `APP_ENV` và `DEPLOY_REGION`; nó không kế thừa `LOG_LEVEL` hoặc `LEGACY_MODE` từ phần biến toàn cục. Cách này làm rõ dữ liệu cấu hình mà job thực sự cần.

## Kết hợp hai loại kế thừa

`inherit:default` và `inherit:variables` độc lập với nhau. Một job có thể kế thừa một số từ khóa mặc định nhưng không nhận biến toàn cục, hoặc nhận một số biến nhưng không nhận bất kỳ từ khóa mặc định nào.

Ví dụ sau mô tả một job kiểm tra bảo mật cần dùng image mặc định nhưng không cần các biến ứng dụng toàn cục:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Prepare shared tools"
  retry: 1

variables:
  APP_ENV: "test"
  DATABASE_URL: "postgres://test-db/app"
  LOG_LEVEL: "info"

security_scan:
  stage: test
  inherit:
    default:
      - image
      - retry
    variables: false
  script:
    - echo "Run security scan"
~~~

Job `security_scan` nhận image và retry, nhưng không nhận `before_script`. Nó cũng không nhận `APP_ENV`, `DATABASE_URL` hoặc `LOG_LEVEL` từ phần biến toàn cục. Vì `image` được kế thừa, Runner vẫn cần hỗ trợ executor tương ứng với image đó.

Một ví dụ khác là job phát hành cần image riêng, không dùng bất kỳ cấu hình mặc định nào, nhưng chỉ cần vùng triển khai từ biến toàn cục:

~~~yaml
variables:
  DEPLOY_REGION: "ap-southeast-1"
  APP_ENV: "production"
  LOG_LEVEL: "info"

publish:
  stage: deploy
  inherit:
    default: false
    variables:
      - DEPLOY_REGION
  image: registry.example.com/release-tools:2.1
  script:
    - echo "Publish to $DEPLOY_REGION"
    - ./publish.sh
~~~

Job `publish` sử dụng image riêng, không nhận từ khóa nào trong `default`, nhưng vẫn nhận biến `DEPLOY_REGION`. Nó không kế thừa `APP_ENV` và `LOG_LEVEL`. Hai lựa chọn được đặt trong cùng khối `inherit`, nhưng mỗi lựa chọn điều khiển một nguồn kế thừa khác nhau.

## Cấu hình riêng của job và quy tắc ghi đè

Kế thừa giúp cung cấp cấu hình chung, còn job vẫn có thể khai báo giá trị riêng. Với các từ khóa được đặt trong `default`, GitLab áp dụng quy tắc: từ khóa mặc định được sao chép vào job nếu job chưa tự định nghĩa từ khóa đó. Nếu job đã có cùng từ khóa, cấu hình của job được ưu tiên; GitLab không tự động ghép sâu hai cấu hình đó.

Ví dụ:

~~~yaml
default:
  image: alpine:3.20
  before_script:
    - echo "Common setup"

build:
  stage: build
  image: node:22
  script:
    - npm run build

test:
  stage: test
  script:
    - npm test
~~~

Job `build` sử dụng `node:22` do job tự khai báo, thay cho image `alpine:3.20` trong `default`. Job `test` không định nghĩa `image`, nên nhận image mặc định. Cả hai job đều nhận `before_script` nếu không tự khai báo từ khóa này.

Đối với biến, biến được khai báo trong `variables` của job có thể ghi đè biến YAML toàn cục cùng tên trong phạm vi job đó:

~~~yaml
variables:
  LOG_LEVEL: "info"

debug_test:
  stage: test
  variables:
    LOG_LEVEL: "debug"
  script:
    - echo "Log level: $LOG_LEVEL"
~~~

Job `debug_test` sử dụng giá trị `debug` cho `LOG_LEVEL` trong job này. Các job khác vẫn nhận giá trị toàn cục `info`, trừ khi chúng có cấu hình riêng hoặc chính sách kế thừa khác.

Khi cần kiểm soát kế thừa, nên xác định rõ ba câu hỏi: job cần nhận từ khóa mặc định nào, job cần nhận biến toàn cục nào, và job có cần định nghĩa giá trị riêng để thay thế hay không.

## inherit khác extends như thế nào?

`inherit` và `extends` đều liên quan đến việc sử dụng lại cấu hình, nhưng chúng giải quyết hai bài toán khác nhau:

| Cơ chế | Mục đích | Nguồn cấu hình |
|---|---|---|
| `inherit:default` | Chọn từ khóa mặc định mà job nhận | Khối `default` cấp cao nhất |
| `inherit:variables` | Chọn biến YAML toàn cục mà job nhận | Khối `variables` cấp cao nhất |
| `extends` | Kế thừa cấu hình từ một job hoặc hidden job khác | Job được tham chiếu, thường dùng làm template |

Ví dụ, `extends` phù hợp khi nhiều job cần chung một bộ thiết lập kiểm thử hoặc triển khai được gom vào hidden job. `inherit` phù hợp khi cần quyết định một job có nhận image, before_script hoặc biến toàn cục hay không.

Hai cơ chế có thể xuất hiện trong cùng một job vì chúng kiểm soát các nguồn cấu hình khác nhau. Tuy nhiên, cần đọc cấu hình sau khi GitLab xử lý các phần kế thừa để hiểu kết quả cuối cùng. Không nên xem `inherit` là cách thay thế `extends`, hoặc giả định rằng tắt `inherit:default` sẽ xóa mọi cấu hình được đưa vào qua `extends`.

## Quy trình thiết kế chính sách kế thừa

Khi tạo pipeline hoặc bổ sung job mới, có thể làm theo quy trình sau:

1. **Liệt kê cấu hình dùng chung.** Xác định image, before_script, cache, retry và những biến YAML mà phần lớn job cần dùng.
2. **Khai báo phần dùng chung ở đúng phạm vi.** Đặt các từ khóa hỗ trợ trong `default`, và đặt các biến cấu hình toàn cục trong `variables`.
3. **Phân loại job.** Nhóm job theo mục đích như kiểm tra, build, đóng gói và triển khai. Ghi nhận job nào cần toàn bộ cấu hình chung, job nào chỉ cần một phần.
4. **Chọn chính sách inherit.** Dùng mặc định hoặc `true` khi job cần tất cả; dùng `false` khi không cần; dùng danh sách khi chỉ cần một số từ khóa hoặc biến.
5. **Khai báo ngoại lệ tại job.** Nếu job cần image hoặc biến riêng, đặt rõ giá trị trong job và kiểm tra quy tắc ghi đè.
6. **Kiểm tra cấu hình.** Chạy CI Lint để phát hiện lỗi cú pháp hoặc cấu hình, sau đó kiểm tra pipeline được tạo và quan sát log khi chạy thực tế.
7. **Review thay đổi.** Trong merge request, giải thích vì sao một job bỏ kế thừa hoặc chỉ nhận một số giá trị, nhất là với job triển khai hoặc job có quyền truy cập nhạy cảm.

## Lỗi thường gặp và cách khắc phục

### Nhầm lẫn giữa default và variables

`default` chứa các từ khóa cấu hình mặc định được GitLab hỗ trợ. Biến toàn cục được khai báo trong khối `variables` riêng. `inherit:default` không phải cách lọc biến toàn cục; dùng `inherit:variables` cho mục đích đó.

### Tắt default nhưng vẫn mong nhận before_script

Khi `inherit` đặt `default: false`, job không nhận `before_script` từ `default`. Nếu job vẫn cần lệnh chuẩn bị, hãy khai báo `before_script` trực tiếp trong job hoặc chọn kế thừa từ khóa đó trong danh sách.

### Tắt variables nhưng vẫn tham chiếu biến YAML toàn cục

Khi `inherit` đặt `variables: false`, biến YAML toàn cục không được kế thừa vào job. Nếu script vẫn sử dụng một biến như `DEPLOY_REGION`, hãy khai báo biến đó trong job hoặc cho phép kế thừa tên biến cần thiết.

### Nghĩ rằng false sẽ tắt mọi biến môi trường

Chính sách `inherit` với `variables: false` chỉ kiểm soát biến YAML toàn cục. Biến predefined của GitLab và biến được cung cấp từ project, group hoặc instance settings có nguồn và quy tắc riêng. Khi kiểm tra một job, cần xác định biến đến từ đâu thay vì suy luận chỉ từ khối `variables` trong tệp.

### Danh sách kế thừa chứa tên sai

Danh sách `inherit:default` phải chứa tên từ khóa mặc định hợp lệ; danh sách `inherit:variables` phải chứa đúng tên biến đã khai báo. Hãy kiểm tra chính tả, chữ hoa chữ thường và chạy CI Lint sau khi sửa.

### Dùng inherit để thay thế extends

Nếu nhiều job cần kế thừa một nhóm cấu hình từ hidden job, `extends` là cơ chế phù hợp. `inherit` chỉ điều khiển hai nguồn: `default` và biến toàn cục. Khi một job sử dụng cả hai, hãy xem xét riêng từng nguồn để tránh bỏ sót cấu hình.

## Nguyên tắc sử dụng an toàn và dễ bảo trì

- Chỉ đưa vào `default` những thiết lập thực sự dùng chung và có ý nghĩa nhất quán cho nhiều job.
- Chọn danh sách kế thừa khi job chỉ cần một phần cấu hình; điều này giúp thể hiện rõ phụ thuộc của job.
- Không đặt bí mật như mật khẩu hoặc token trong biến YAML toàn cục. Dùng cơ chế quản lý CI/CD variables hoặc secrets phù hợp với quyền truy cập và môi trường.
- Với job triển khai, cân nhắc giới hạn biến được kế thừa để job chỉ nhận dữ liệu cần thiết.
- Đặt cấu hình riêng tại job khi có ngoại lệ rõ ràng, và giải thích lý do trong merge request nếu ngoại lệ ảnh hưởng đến cách vận hành.
- Kết hợp CI Lint với kiểm tra pipeline thực tế. Cấu hình được chấp nhận không đảm bảo image, Runner, script hay quyền truy cập dịch vụ hoạt động như mong đợi.

## Ghi nhớ

- `default` cung cấp các từ khóa cấu hình mặc định cho job; `variables` cấp cao nhất cung cấp biến YAML toàn cục.
- `inherit:default` kiểm soát việc nhận từ khóa từ `default`; `inherit:variables` kiểm soát việc nhận biến từ khối `variables` toàn cục.
- Với mỗi loại kế thừa, `true` cho phép nhận toàn bộ, `false` tắt kế thừa và danh sách cho phép chọn một phần.
- Tắt kế thừa mặc định không tắt kế thừa biến; hai chính sách được điều khiển độc lập.
- Job có thể khai báo cấu hình riêng. Với từ khóa `default`, cấu hình job được ưu tiên nếu job đã định nghĩa cùng từ khóa.
- `inherit` khác `extends`: một cơ chế lọc hai nguồn cấu hình chung, cơ chế còn lại kế thừa cấu hình từ job template.
- Sau khi thay đổi chính sách kế thừa, cần xác thực cấu hình và kiểm tra pipeline thực tế.

## Câu hỏi tự kiểm tra

1. Chính sách `inherit` với `default: false` có ảnh hưởng đến các biến được khai báo trong khối `variables` cấp cao nhất không? Giải thích.
2. Khi nào nên dùng danh sách trong `inherit:default` thay vì `true`?
3. Một job đặt `inherit` với `variables: false` nhưng khai báo `RELEASE_CHANNEL: stable` trong phần `variables` của chính job. Script của job có thể sử dụng biến nào?
4. Nếu job tự khai báo `image: node:22` trong khi `default` khai báo `image: alpine:3.20`, image nào được dùng và vì sao?
5. `inherit` và `extends` khác nhau như thế nào về nguồn cấu hình được kế thừa?

