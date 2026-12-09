# Đối chiếu cấu hình hiệu lực với các nguồn ghi đè

Trong hệ thống khai báo, cấu hình thường đến từ nhiều nơi: giá trị mặc định trong code, file cấu hình, profile theo môi trường, biến môi trường, tham số dòng lệnh, system property, secret store hoặc dịch vụ cấu hình từ xa. Mỗi nguồn có thể khai báo cùng một khóa với giá trị khác nhau. Ứng dụng cuối cùng chỉ sử dụng một giá trị hiệu lực sau khi hệ thống phân giải thứ tự ưu tiên và quy tắc hợp nhất.

Khi ứng dụng chạy sai cấu hình, việc chỉ mở file YAML hoặc properties thường không đủ. File đó có thể đã bị một nguồn ưu tiên cao hơn ghi đè. Muốn gỡ lỗi chính xác, cần trả lời được bốn câu hỏi:

1. Giá trị hiệu lực hiện tại là gì?
2. Giá trị đó đến từ nguồn nào?
3. Những nguồn nào đã khai báo cùng khóa và nguồn nào thắng?
4. Quy tắc merge, profile, placeholder hoặc chuyển kiểu nào đã tạo ra kết quả cuối?

Bài này trình bày cách lần theo cấu hình từ nguồn khai báo đến effective configuration, cách quan sát provenance (nguồn gốc giá trị), so sánh cấu hình giữa môi trường và kiểm thử thứ tự ghi đè mà không làm lộ bí mật.

## 1. Vì sao một khóa cấu hình có nhiều giá trị?

Giả sử dịch vụ xử lý đơn hàng có cấu hình timeout:

~~~yaml
service:
  timeout: 5s
~~~

Trong môi trường production, đội vận hành đặt biến môi trường:

~~~text
SERVICE_TIMEOUT=12s
~~~

Khi khởi động, ứng dụng có thể nhận giá trị 12 giây thay vì 5 giây. File cấu hình vẫn chứa 5 giây; biến môi trường đã thắng theo precedence của hệ thống.

Đây là hành vi có chủ đích. Nguồn cấu hình có vai trò khác nhau:

- Giá trị mặc định giúp ứng dụng chạy được trong môi trường đơn giản.
- File cấu hình lưu các thiết lập dùng chung và dễ review.
- Profile cung cấp giá trị theo môi trường hoặc vai trò triển khai.
- Environment variable phù hợp với cấu hình được inject khi deploy.
- Tham số dòng lệnh dùng cho lần chạy cụ thể hoặc tác vụ vận hành.
- Secret store cung cấp thông tin nhạy cảm và có thể xoay vòng độc lập.
- Remote configuration cho phép cập nhật tập trung mà không cần đóng gói lại ứng dụng.

Vấn đề bắt đầu khi người vận hành không biết nguồn nào thắng, hoặc khi hai nguồn được hợp nhất theo cách khác với kỳ vọng.

## 2. Phân biệt nguồn cấu hình, khóa và giá trị hiệu lực

Một configuration source là nơi cung cấp các cặp khóa-giá trị. Ví dụ:

| Nguồn | Ví dụ | Mục đích thường gặp |
|---|---|---|
| Code default | timeout = 5s | Giá trị mặc định an toàn |
| Base config file | application.yml | Cấu hình dùng chung |
| Profile config | application-prod.yml | Cấu hình theo môi trường |
| Environment | SERVICE_TIMEOUT=12s | Giá trị từ deployment |
| System property | -Dservice.timeout=15s | Điều khiển JVM |
| Command line | --service.timeout=20s | Override cho lần chạy |
| Remote config | Config service | Cấu hình tập trung |
| Secret provider | Secret manager | Password, token, key |

Một khóa có thể được khai báo ở nhiều nguồn:

~~~text
service.timeout
  code-default       = 5s
  application.yml    = 8s
  application-prod   = 10s
  environment        = 12s
  command-line       = 20s
~~~

Nếu thứ tự ưu tiên của hệ thống đặt command line cao nhất trong các nguồn trên, giá trị hiệu lực là 20 giây. Những giá trị còn lại vẫn tồn tại trong các nguồn đầu vào nhưng không được dùng cho khóa đó.

Effective configuration là kết quả sau khi hệ thống đã:

- Thu thập các nguồn đang hoạt động.
- Xác định thứ tự ưu tiên.
- Áp dụng profile và điều kiện kích hoạt.
- Chuẩn hóa tên khóa.
- Resolve placeholder và tham chiếu.
- Chuyển kiểu dữ liệu.
- Hợp nhất cấu trúc theo merge policy.
- Kiểm tra ràng buộc và tạo snapshot cấu hình mà ứng dụng sử dụng.

Không nên nhầm effective configuration với nội dung của một file đơn lẻ hoặc với toàn bộ danh sách giá trị đã khai báo.

## 3. Precedence: nguồn nào được quyền ghi đè?

Precedence là thứ tự ưu tiên khi nhiều nguồn cung cấp cùng một khóa. Nguồn có ưu tiên cao hơn sẽ thắng theo quy tắc của resolver.

Một thứ tự minh họa:

~~~text
Code defaults
    < Base configuration file
    < Environment-specific profile
    < Environment variables
    < JVM system properties
    < Command-line arguments
~~~

Đây chỉ là một ví dụ để giải thích. Không có một thứ tự phổ quát cho mọi framework. Thứ tự thực tế phụ thuộc framework, phiên bản, loại nguồn, profile, bootstrap phase và cách ứng dụng đăng ký custom property source. Phải kiểm tra tài liệu đúng phiên bản và cấu hình thực tế của ứng dụng trước khi kết luận nguồn nào thắng.

### Quy tắc cần xác định rõ

- Thứ tự nguồn được xét từ thấp lên cao hay cao xuống thấp?
- Nếu hai nguồn cùng mức ưu tiên, nguồn được đăng ký trước hay sau thắng?
- Nguồn có thể bị vô hiệu hóa theo profile hoặc điều kiện không?
- Giá trị rỗng có được coi là giá trị hợp lệ hay như không khai báo?
- Placeholder được resolve trước hay sau khi chọn nguồn?
- Một nguồn remote có thể được refresh khi ứng dụng đang chạy không?
- Cấu hình được snapshot lúc startup hay đọc động mỗi lần truy cập?

Nếu các câu hỏi này không có câu trả lời rõ ràng, việc gỡ lỗi sẽ dựa vào suy đoán.

## 4. Mô hình hóa resolver để dễ quan sát

Một resolver đơn giản có thể lưu mỗi giá trị cùng metadata về nguồn:

~~~java
record ConfigValue<T>(
    String key,
    T value,
    String source,
    int precedence,
    String version
) {}
~~~

Trong thực tế, cần thêm thông tin như thời điểm nạp, profile, vị trí file, line/column nếu có, trạng thái secret, trạng thái placeholder và kiểu dữ liệu gốc.

Kết quả phân giải nên giữ cả:

- Giá trị hiệu lực.
- Nguồn thắng.
- Danh sách nguồn khai báo cùng khóa.
- Các nguồn bị ghi đè.
- Quy tắc merge đã áp dụng.
- Lỗi hoặc cảnh báo trong quá trình resolve.

Ví dụ báo cáo provenance:

~~~text
key: service.timeout
effective: 20s
winner: command-line
overridden:
  - code-default: 5s
  - application.yml: 8s
  - application-prod.yml: 10s
  - environment: 12s
~~~

Báo cáo này giúp người vận hành hiểu vì sao ứng dụng dùng 20 giây mà không phải mở lần lượt mọi file.

## 5. Nguồn gốc giá trị: provenance

Provenance trả lời giá trị hiệu lực đến từ đâu và đã đi qua những bước biến đổi nào.

Một giá trị có thể không đến trực tiếp từ literal. Ví dụ:

Mô hình tham chiếu có thể được biểu diễn như sau:

~~~yaml
database:
  url:
    reference: DB_URL
  username:
    reference: DB_USER
  pool-size:
    reference: DB_POOL_SIZE
    default: 10
~~~

Đây là cấu trúc minh họa cho dependency, không phải cú pháp cấu hình của một framework cụ thể. Trong file thật, các trường này thường dùng placeholder syntax riêng của framework. Giá trị cuối của database.url phụ thuộc nguồn cung cấp DB_URL, còn database.pool-size có thể dùng fallback 10 nếu placeholder không có giá trị theo quy tắc của framework.

Provenance hữu ích cần thể hiện:

- Source gốc: file, environment, command line hay remote provider.
- Key gốc trước khi chuẩn hóa tên.
- Giá trị có được lấy từ default/fallback hay không.
- Placeholder tham chiếu tới key hoặc biến nào.
- Conversion từ String sang Duration, Integer, enum hoặc kiểu domain.
- Profile hoặc điều kiện làm nguồn được kích hoạt.
- Nguồn đã bị override và nguồn thắng.

Không phải framework nào cũng cung cấp đầy đủ provenance. Nếu framework chỉ trả giá trị cuối, có thể cần xây dựng một diagnostic view dựa trên API metadata công khai của nó.

## 6. Cấu hình phân cấp và quy tắc merge

Một khóa scalar như timeout thường có thể dùng quy tắc đơn giản: một nguồn thắng toàn bộ giá trị. Nhưng cấu hình thực tế thường là object, map hoặc list.

Ví dụ:

~~~yaml
service:
  timeout: 5s
  retry:
    max-attempts: 3
    backoff: 1s
  features:
    audit: true
    export: false
~~~

Profile production chỉ khai báo:

~~~yaml
service:
  retry:
    max-attempts: 5
  features:
    export: true
~~~

Nếu resolver dùng deep merge theo từng leaf, kết quả có thể là:

~~~yaml
service:
  timeout: 5s
  retry:
    max-attempts: 5
    backoff: 1s
  features:
    audit: true
    export: true
~~~

Nếu resolver thay thế toàn bộ object service khi gặp object cùng tên ở nguồn ưu tiên cao, các khóa không được khai báo trong profile có thể biến mất hoặc trở về default theo thiết kế khác.

Vì vậy, không thể nhìn hai file YAML rồi mặc định chúng được merge đệ quy. Merge policy là một phần của contract cấu hình.

### Các chiến lược merge phổ biến

| Kiểu dữ liệu | Chiến lược có thể gặp | Câu hỏi cần xác minh |
|---|---|---|
| Scalar | Thay thế bằng giá trị ưu tiên cao | Giá trị null/empty có được chấp nhận không? |
| Object | Deep merge hoặc replace toàn object | Merge theo leaf hay theo node? |
| Map | Merge theo key hoặc replace map | Key vắng mặt có bị giữ lại không? |
| List | Replace, append, prepend hoặc merge theo identity | Thứ tự và duplicate được xử lý thế nào? |
| Set | Union hoặc replace | Equality được xác định ra sao? |
| Secret reference | Thay thế reference hoặc resolve thành secret | Có giữ provenance mà không lộ giá trị không? |

### List là nguồn lỗi thường gặp

Base config:

~~~yaml
cors:
  allowed-origins:
    - https://app.example
    - https://admin.example
~~~

Profile:

~~~yaml
cors:
  allowed-origins:
    - https://preview.example
~~~

Nếu list dùng replace, kết quả chỉ có preview origin. Nếu dùng append, kết quả có cả ba origin. Hai cách có ý nghĩa bảo mật và vận hành khác nhau. Không suy luận merge policy của list từ hành vi merge object.

## 7. Null, empty và absent không phải một giá trị

Một nguồn có thể:

- Không khai báo khóa.
- Khai báo khóa với null.
- Khai báo chuỗi rỗng.
- Khai báo list rỗng.
- Khai báo giá trị mặc định tường minh.

Các trạng thái này có thể mang ý nghĩa khác nhau:

| Trạng thái | Diễn giải có thể có |
|---|---|
| Absent | Không tham gia override |
| Explicit null | Xóa giá trị, reset, hoặc bị từ chối |
| Empty string | Giá trị chuỗi rỗng hoặc lỗi validation |
| Empty list | Thay list bằng rỗng hoặc không thêm phần tử |
| Explicit default | Override các nguồn thấp bằng default được khai báo |

Ví dụ:

~~~yaml
features:
  allowed-origins: []
~~~

Nếu empty list có nghĩa là không cho phép origin nào, resolver phải giữ nó là list rỗng. Nếu hệ thống coi list rỗng như absent và giữ list từ nguồn thấp, kết quả sẽ khác hoàn toàn.

Tương tự, một biến môi trường được đặt thành chuỗi rỗng không nhất thiết giống như biến đó không tồn tại. Hãy test riêng cả hai trường hợp.

## 8. Chuẩn hóa tên khóa và mapping giữa các nguồn

Các nguồn có thể biểu diễn cùng một khóa theo nhiều cách:

~~~text
service.timeout
SERVICE_TIMEOUT
service-timeout
service_timeout
~~~

Framework có thể áp dụng quy tắc relaxed binding hoặc canonical naming. Quy tắc đó phải được hiểu đúng để tránh hai tên tưởng khác nhau nhưng cùng ghi vào một property, hoặc một tên hợp lệ không được bind.

Khi debug, cần biết:

- Canonical key sau chuẩn hóa.
- Tên key nguyên gốc ở từng source.
- Quy tắc đổi dấu chấm, gạch ngang, gạch dưới và chữ hoa.
- Quy tắc chuyển prefix hoặc namespace.
- Có collision giữa hai key sau chuẩn hóa không.

Ví dụ một environment variable có thể được ánh xạ thành service.timeout, nhưng tên chính xác phụ thuộc binding convention của framework. Không tự suy ra quy tắc từ một ứng dụng khác.

## 9. Profile, environment và điều kiện kích hoạt nguồn

Profile thường chọn một nhóm cấu hình phù hợp với môi trường:

~~~text
local
test
staging
production
~~~

Một file profile chỉ tham gia nếu profile đó thực sự được kích hoạt. Có thể xảy ra trường hợp:

- Ứng dụng dự kiến chạy production nhưng thực tế active profile là staging.
- Nhiều profile cùng được bật và thứ tự profile ảnh hưởng precedence.
- Một profile được kích hoạt qua environment variable hoặc command line.
- Profile-specific file được import hoặc include từ nguồn khác.
- Profile được chọn ở bootstrap phase trước khi remote config được nạp.

Khi giá trị sai, kiểm tra active profiles trước khi kết luận file profile bị bỏ qua hoặc resolver lỗi.

### Bảng đối chiếu profile

| Kiểm tra | Câu hỏi |
|---|---|
| Active profile | Những profile nào đang hoạt động? |
| Activation condition | Điều kiện nào làm profile được chọn? |
| Profile order | Nếu nhiều profile cùng khai báo key, thứ tự thắng là gì? |
| Imported config | File hoặc remote source nào được import? |
| Runtime profile | Profile trong log có khớp deployment mong muốn không? |

Không log toàn bộ environment variable để tìm profile; environment có thể chứa secret. Chỉ hiển thị các khóa profile cần thiết và đã được phân loại an toàn.

## 10. Placeholder, tham chiếu và chuỗi phụ thuộc

Một giá trị cấu hình có thể tham chiếu giá trị khác:

~~~yaml
server:
  port: 8080
  base-url:
    scheme-source: PUBLIC_SCHEME
    host-source: PUBLIC_HOST
    port-source: server.port
~~~

Đây là mô hình dependency minh họa; cú pháp placeholder thực tế phụ thuộc framework. Giá trị mặc định của port là 8080 nếu không có nguồn override theo contract.

Khi debug, không chỉ xem giá trị cuối mà cần lần theo dependency:

~~~text
server.base-url
  -> PUBLIC_SCHEME (fallback: http)
  -> PUBLIC_HOST (fallback: localhost)
  -> server.port
       -> HTTP_PORT (fallback: 8080)
~~~

Các lỗi thường gặp:

- Placeholder không có giá trị và không có fallback.
- Tham chiếu vòng lặp giữa các key.
- Key được chuẩn hóa khác với tên tham chiếu.
- Placeholder resolve ở thời điểm khác với thời điểm source được nạp.
- Giá trị tham chiếu có kiểu không tương thích.
- Một nguồn ưu tiên cao cung cấp chuỗi rỗng và làm placeholder không dùng fallback như mong đợi.

Diagnostic nên nêu key và dependency chain bị lỗi, không đưa giá trị secret vào thông báo.

## 11. Chuyển kiểu và validation sau khi ghi đè

Environment variable và command line thường truyền dữ liệu dưới dạng text. Resolver hoặc binder cần chuyển thành kiểu đích:

| Kiểu đích | Ví dụ text | Kiểm tra |
|---|---|---|
| Boolean | true | Từ vựng được hỗ trợ và xử lý chữ hoa/thường |
| Integer | 20 | Miền giá trị và overflow |
| Duration | 15s | Đơn vị và format |
| URI | https://api.example | Scheme, host và syntax |
| Enum | READ_ONLY | Tên enum hợp lệ |
| List | a,b,c | Quy tắc tách phần tử và escape |
| Secret reference | vault://path/key | Provider và quyền truy cập |

Một file có thể chứa giá trị đúng kiểu, nhưng environment override lại là chuỗi sai định dạng. Do đó, validation phải chạy trên giá trị hiệu lực sau precedence và conversion.

### Phân biệt parse error và validation error

- Parse/binding error: không thể chuyển nguồn text thành kiểu đích.
- Validation error: đã có giá trị kiểu đúng nhưng vi phạm ràng buộc nghiệp vụ.

Ví dụ pool-size = -2 parse được thành Integer nhưng vi phạm điều kiện phải lớn hơn 0. Ngược lại pool-size = many có thể lỗi chuyển kiểu trước khi kiểm tra min value.

## 12. Cách đọc báo cáo effective configuration

Một diagnostic view tốt có thể hiển thị theo khóa:

~~~text
service.pool-size
  effective: 24
  type: Integer
  winner:
    source: environment
    original-key: SERVICE_POOL_SIZE
  overridden:
    application.yml: 8
    application-prod.yml: 16
  validation: PASS
~~~

Với secret:

~~~text
database.password
  effective: [REDACTED]
  source: secret-provider
  reference: secret://production/database/password
  version: 42
  validation: PASS
~~~

Không nên hiển thị secret thật trong diagnostic endpoint, log startup, exception hoặc support bundle. Có thể hiển thị source, reference, version và trạng thái đã resolve mà không tiết lộ giá trị.

### Những thông tin nên có

- Canonical key.
- Kiểu dữ liệu đích.
- Giá trị hiệu lực đã mask nếu nhạy cảm.
- Source thắng và tên key nguyên gốc.
- Các source bị override.
- Profile và điều kiện kích hoạt.
- Thời điểm snapshot hoặc refresh.
- Validation status.
- Warning/error nếu có.

## 13. Spring Boot: kiểm tra PropertySource và Actuator

Trong Spring Boot, cấu hình có thể đến từ nhiều property source như config data, environment variables, system properties, command-line arguments và các nguồn khác. Actuator có endpoint env để xem property source và endpoint configprops để xem cấu hình đã bind vào ConfigurationProperties, tùy dependency và security policy.

Ví dụ endpoint chẩn đoán:

~~~text
/actuator/env
/actuator/configprops
~~~

Hai endpoint phục vụ mục đích khác nhau:

- env giúp lần theo property source và giá trị property được resolve.
- configprops giúp xem object cấu hình đã bind, thường hữu ích để xác nhận kiểu và cấu trúc cuối cùng.

Khi dùng, cần:

- Chỉ expose trên network/admin boundary phù hợp.
- Bảo vệ bằng authentication/authorization.
- Xác nhận sanitization/masking đang hoạt động cho password, token, secret và key nhạy cảm; cấu hình rõ các tên nhạy cảm của ứng dụng.
- Không mở endpoint quản trị công khai chỉ để tiện debug.
- Xác nhận endpoint và field có sẵn theo đúng Spring Boot version đang chạy.

Thứ tự precedence chi tiết của Spring Boot có thể thay đổi theo version và loại property source. Dùng tài liệu version tương ứng và metadata runtime để xác định nguồn thắng; không dựa vào một danh sách precedence nhớ từ dự án khác.

## 14. Kubernetes và cấu hình được inject vào container

Trong môi trường Kubernetes, cấu hình ứng dụng có thể đến từ:

- ConfigMap mount thành file.
- ConfigMap inject thành environment variable.
- Secret mount thành file.
- Secret inject thành environment variable.
- Container args/command.
- Image defaults hoặc file nằm trong image.
- Remote configuration được ứng dụng tự tải.

Kubernetes quản lý việc cung cấp một số nguồn, nhưng ứng dụng/framework vẫn quyết định cách bind và precedence giữa các nguồn sau khi chúng vào process.

### Mount file và environment variable khác nhau

ConfigMap được mount thành file có thể được cập nhật theo cơ chế của volume; tuy nhiên ứng dụng cần tự đọc lại hoặc framework phải hỗ trợ reload. Mount qua subPath có hành vi cập nhật khác và không nên giả định file trong container sẽ tự đổi. Environment variable của một container đang chạy không tự thay đổi chỉ vì ConfigMap được cập nhật. Muốn giá trị mới có hiệu lực, thường cần restart/recreate pod hoặc dùng cơ chế reload riêng.

Khi debug, kiểm tra:

- Pod đang chạy image/version nào.
- ConfigMap/Secret reference và resource version.
- File thực tế đã được mount hay chưa.
- Environment variable đã được inject lúc container start chưa.
- Command/args thực tế của container.
- Ứng dụng có reload config hay chỉ đọc lúc startup.
- Replica khác nhau có đang chạy config version khác nhau không.

Không dump toàn bộ env hoặc Secret vào terminal/log để so sánh. Chỉ lấy các khóa không nhạy cảm cần chẩn đoán.

## 15. Quy trình gỡ lỗi khi giá trị hiệu lực không như mong đợi

Đi theo một trình tự nhất quán:

~~~mermaid
flowchart TD
    A[Expected value differs from runtime] --> B[Identify canonical key and target type]
    B --> C[Inspect effective value and provenance]
    C --> D[Confirm active profiles and loaded sources]
    D --> E[Compare precedence and merge policy]
    E --> F[Trace placeholders and type conversion]
    F --> G[Check validation and runtime snapshot]
    G --> H[Correct intended source]
    H --> I[Restart or refresh if required]
    I --> J[Verify effective value and behavior]
~~~

### Bước 1: Xác định đúng key

Lấy canonical key mà component đang đọc. Đừng bắt đầu bằng tên biến môi trường đoán theo convention.

### Bước 2: Xác nhận giá trị mà component thực sự nhận

Có thể binder tạo object cấu hình lúc startup, còn code đang đọc object đó chứ không truy cập Environment mỗi lần. Cần xem cả effective property lẫn object đã bind.

### Bước 3: Kiểm tra nguồn thắng

Liệt kê các nguồn có khai báo key, active profile và precedence. Tìm source ưu tiên cao nhất đang chứa giá trị.

### Bước 4: Kiểm tra merge và placeholder

Nếu key thuộc object/list, xác minh merge policy. Nếu có placeholder, theo dependency chain đến nguồn cuối cùng.

### Bước 5: Kiểm tra conversion và validation

Xác nhận giá trị text được bind đúng kiểu, không bị fallback hoặc coercion ngoài ý muốn.

### Bước 6: Kiểm tra thời điểm hiệu lực

Ứng dụng có thể chỉ nạp cấu hình lúc startup, hoặc chỉ refresh một số bean. Thay đổi nguồn chưa chắc đã thay đổi object đang được sử dụng.

### Bước 7: Sửa đúng nguồn và xác minh lại

Sửa nguồn có ý định quản lý khóa đó, restart/refresh theo cơ chế được hỗ trợ, sau đó kiểm tra provenance và hành vi thật.

## 16. Phân biệt cấu hình khai báo với cấu hình hiệu lực tại runtime

Có ít nhất ba trạng thái cần phân biệt:

1. **Declared configuration:** những gì các nguồn đang khai báo.
2. **Resolved configuration:** kết quả sau precedence, merge, placeholder và conversion.
3. **Applied runtime configuration:** giá trị mà component thực sự đã áp dụng.

Ba trạng thái có thể lệch nhau:

- Remote source đã cập nhật nhưng ứng dụng chưa refresh.
- Environment đã thay đổi ở deployment mới nhưng pod cũ vẫn chạy.
- Binder tạo bean immutable lúc startup; property source mới không cập nhật bean.
- Một component cache giá trị riêng.
- Một phần cấu hình được reload, phần khác không hỗ trợ reload.

Vì vậy, dashboard cấu hình nên ghi nhận cả config version/snapshot và thời điểm áp dụng nếu hệ thống hỗ trợ.

### Ví dụ ba trạng thái

~~~text
Declared:
  remote-config.service.timeout = 8s

Resolved:
  service.timeout = 8s
  source = remote-config version 17

Applied:
  workerPool.timeout = 5s
  applied-config-version = 16
~~~

Ứng dụng đã resolve giá trị mới nhưng worker pool vẫn giữ snapshot cũ. Chỉ xem resolved configuration sẽ chưa giải thích được hành vi runtime.

## 17. Diff cấu hình giữa local, staging và production

So sánh hai file không đủ nếu mỗi môi trường có nguồn override khác nhau. Nên diff effective configuration đã chuẩn hóa:

| Key | Local | Staging | Production |
|---|---|---|---|
| service.timeout | 5s | 8s | 12s |
| service.pool-size | 4 | 12 | 24 |
| feature.audit | true | true | true |
| feature.export | false | true | false |

Diff nên hiển thị:

- Giá trị hiệu lực.
- Source thắng.
- Profile/version.
- Kiểu dữ liệu.
- Secret state đã mask.
- Thay đổi có tác động vận hành hay không.

Không so sánh raw secret. Có thể so sánh secret reference/version hoặc trạng thái presence mà không hiển thị giá trị.

### Phân loại khác biệt

- Khác biệt dự kiến theo môi trường: pool size hoặc endpoint.
- Khác biệt ngoài ý muốn: production đang dùng default vì thiếu env.
- Khác biệt nguy hiểm: authentication bị tắt hoặc authorization allow-list quá rộng.
- Khác biệt về version: pod đang chạy hai config revision.

Diff chỉ có ý nghĩa khi schema và canonical key tương thích. Nếu hai môi trường chạy version ứng dụng khác nhau, cần ghi rõ version trước khi so sánh.

## 18. Phát hiện cấu hình bị drift

Configuration drift xảy ra khi trạng thái cấu hình đang chạy lệch khỏi cấu hình chuẩn được phê duyệt.

Nguồn drift thường gặp:

- Một pod được khởi động với biến môi trường cũ.
- Một file cấu hình bị sửa thủ công trong image hoặc volume.
- Một remote config được thay đổi ngoài quy trình review.
- Một replica không nhận được refresh.
- Một secret reference đã xoay vòng nhưng một component vẫn giữ secret cũ.
- Một lần deploy thất bại giữa chừng tạo ra nhiều revision cùng tồn tại.

Để phát hiện drift, có thể:

- Gắn config revision vào startup log/metric.
- Thu thập effective config fingerprint đã loại secret.
- So sánh fingerprint giữa các replica cùng deployment.
- Cảnh báo khi config revision quá cũ.
- Đối chiếu runtime config với desired config đã phê duyệt.

Fingerprint không được tạo từ secret plaintext theo cách có thể bị dùng để đoán secret yếu. Với cấu hình nhạy cảm, chỉ fingerprint phần không bí mật hoặc dùng digest được quản lý an toàn và có cân nhắc rủi ro lộ thông tin.

## 19. Quan sát cấu hình mà không làm lộ bí mật

Configuration observability phải cân bằng giữa khả năng chẩn đoán và bảo vệ dữ liệu.

Không log:

- Password.
- Access token hoặc refresh token.
- Private key.
- Client secret.
- Connection string chứa credential.
- Secret literal hoặc nội dung file secret.

Nên log hoặc expose:

- Tên canonical key.
- Source/provider.
- Secret reference/path.
- Secret version hoặc rotation timestamp nếu an toàn.
- Trạng thái resolved/missing/invalid.
- Profile và config revision.
- Giá trị đã mask hoặc metadata không nhạy cảm.

### Masking phải dựa trên phân loại

Không chỉ dựa vào tên key có chứa chữ password. Secret có thể mang tên signing-material, privatePem, credential hoặc tên nghiệp vụ khác. Tốt nhất là schema cấu hình có metadata sensitivity:

~~~java
enum Sensitivity {
    PUBLIC,
    INTERNAL,
    SECRET
}
~~~

Diagnostic renderer phải mask mọi field có sensitivity SECRET bất kể tên key.

### Cẩn trọng với support bundle

File support bundle có thể được gửi ra ngoài nhóm vận hành. Trước khi tạo, cần:

- Loại bỏ secret value.
- Loại bỏ personal data không cần thiết.
- Ghi config source và version thay cho nội dung bí mật.
- Giới hạn quyền truy cập và thời gian lưu.
- Ghi rõ môi trường và thời điểm thu thập.

## 20. Kiểm thử precedence và merge policy

Không nên chỉ kiểm tra một nguồn đơn lẻ. Hãy tạo ma trận test có nhiều nguồn cùng khai báo một key.

Ví dụ:

| Test | Default | File | Env | CLI | Expected |
|---|---:|---:|---:|---:|---:|
| Chỉ default | 5 | absent | absent | absent | 5 |
| File override | 5 | 8 | absent | absent | 8 |
| Env override | 5 | 8 | 12 | absent | 12 |
| CLI override | 5 | 8 | 12 | 20 | 20 |
| Env rỗng | 5 | 8 | empty | absent | Theo empty policy |
| Env invalid | 5 | 8 | many | absent | Binding error; chỉ fallback nếu có policy tường minh |

### Test theo cặp nguồn

Với mỗi cặp source có thể đồng thời hoạt động, kiểm tra:

- Nguồn nào thắng?
- Khi nguồn thắng bị bỏ đi, nguồn nào trở thành winner?
- Giá trị rỗng có ghi đè giá trị thấp hơn không?
- Nguồn có cùng precedence thì tie-breaker là gì?

### Test merge theo cấu trúc

Tạo fixture cho:

- Hai object có key khác nhau.
- Cùng object có scalar conflict.
- Map có key trùng và key riêng.
- List có phần tử trùng.
- List rỗng.
- Null tại leaf và null tại object.

Xác minh kết quả theo merge policy được công bố. Không dùng test scalar để suy ra object/list merge. Nếu giá trị thắng không bind được kiểu đích, ưu tiên báo lỗi rõ ràng; chỉ bỏ qua nguồn lỗi và dùng giá trị thấp hơn khi resolver có chính sách fallback được công bố, quan sát được và đã được kiểm thử.

## 21. Kiểm thử reload và snapshot

Nếu hệ thống hỗ trợ dynamic refresh, test cần xác minh ranh giới cập nhật:

1. Khởi động ứng dụng với config revision A.
2. Xác nhận component áp dụng A.
3. Cập nhật source lên revision B.
4. Kích hoạt refresh theo cơ chế hỗ trợ.
5. Xác nhận property source đã resolve B.
6. Xác nhận component cần reload thực sự áp dụng B.
7. Xác nhận component không hỗ trợ reload vẫn được ghi nhận đang dùng A hoặc yêu cầu restart.

Một refresh event thành công không tự chứng minh mọi bean đã cập nhật. Cần kiểm tra trạng thái applied ở đúng component.

### Tránh trạng thái nửa cũ nửa mới

Nếu một nhóm cấu hình phải thay đổi cùng nhau, snapshot nên được áp dụng nguyên tử hoặc theo version. Nếu không, component A có thể dùng endpoint mới trong khi component B vẫn dùng credential cũ.

Test nên mô phỏng lỗi giữa lúc refresh và xác minh ứng dụng giữ snapshot hợp lệ trước đó hoặc báo trạng thái không sẵn sàng theo contract.

## 22. Kiểm tra tính hợp lệ và bất biến của cấu hình

Sau khi resolve, cấu hình cần được kiểm tra như một object domain:

- Timeout phải dương và nằm trong giới hạn.
- Pool size không vượt tài nguyên được cấp.
- Retry max không âm và backoff có giới hạn.
- URL phải dùng scheme được phép.
- TLS không được tắt trong môi trường bắt buộc.
- Allow-list không được rỗng nếu dịch vụ cần ít nhất một đích hợp lệ.
- Hai cổng không được trùng nếu cùng bind trên một interface.
- Secret reference phải tồn tại và principal có quyền đọc.

Ví dụ:

~~~java
record WorkerConfig(
    Duration timeout,
    int poolSize,
    int maxAttempts
) {
    WorkerConfig {
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                "timeout must be positive");
        }
        if (poolSize < 1 || poolSize > 128) {
            throw new IllegalArgumentException(
                "poolSize must be between 1 and 128");
        }
        if (maxAttempts < 0 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                "maxAttempts must be between 0 and 10");
        }
    }
}
~~~

Validation cần chạy sau binding để phát hiện cả giá trị bị override. Đừng chỉ validate file base rồi cho rằng mọi override đều hợp lệ.

## 23. Phân biệt override hợp lệ với lỗi cấu hình

Override là một khả năng có chủ đích. Không phải mọi khác biệt giữa nguồn đều là lỗi.

Ví dụ:

- Production tăng pool size theo năng lực máy.
- Staging trỏ tới endpoint sandbox.
- Command line tạm thời tăng log level để điều tra.

Một override đáng ngờ khi:

- Không có owner hoặc lý do.
- Không có trong deployment manifest được review.
- Chỉ một replica có giá trị khác.
- Ghi đè security setting bằng giá trị yếu hơn.
- Dùng default vì thiếu một biến bắt buộc.
- Secret version khác với rotation policy.

Có thể quản lý allow-list cho những key được phép override ở runtime và yêu cầu audit metadata cho thay đổi nhạy cảm.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| File cấu hình cho thấy giá trị ứng dụng đang dùng | Nguồn ưu tiên cao hơn có thể ghi đè |
| Biến môi trường luôn thắng mọi nguồn | Precedence phụ thuộc framework và phiên bản |
| Hai YAML được merge đệ quy mặc định | Object/list có thể có merge policy khác nhau |
| Empty và absent giống nhau | Chúng có thể mang ý nghĩa khác |
| Sửa ConfigMap là ứng dụng đổi ngay | Cần xem mount, env injection và reload behavior |
| Refresh property source nghĩa là mọi bean đã cập nhật | Component có thể giữ snapshot cũ |
| Config endpoint an toàn vì chỉ đọc | Giá trị trả về có thể chứa credential |
| Mask theo tên có chữ password là đủ | Secret cần metadata phân loại |
| Hash toàn bộ config luôn an toàn | Digest có thể làm lộ giá trị secret yếu |
| Diff hai file là đủ để so sánh môi trường | Cần diff effective config cùng schema/version |
| Validation file base là đủ | Phải validate giá trị sau override và conversion |
| Mọi override đều là drift | Một số override được thiết kế cho môi trường |

## 25. Liên hệ với lập trình khai báo

Cấu hình khai báo mô tả trạng thái hoặc hành vi mà ứng dụng cần có. Nhiều nguồn cho phép điều chỉnh mô tả đó theo môi trường và thời điểm triển khai. Resolver áp dụng precedence và merge policy để tạo effective configuration; binder chuyển nó thành kiểu domain; validator kiểm tra invariant; component áp dụng snapshot tương ứng.

| Lớp | Vai trò | Câu hỏi quan sát |
|---|---|---|
| Source | Lưu giá trị được khai báo | Ai khai báo key và ở đâu? |
| Precedence | Chọn nguồn thắng | Vì sao nguồn này ghi đè nguồn kia? |
| Merge | Kết hợp object/map/list | Node nào được thay thế hoặc giữ lại? |
| Binding | Chuyển sang kiểu domain | Giá trị text được diễn giải thế nào? |
| Validation | Kiểm tra invariant | Cấu hình hiệu lực có hợp lệ không? |
| Runtime application | Áp dụng vào component | Component đang dùng revision nào? |
| Observability | Giải thích và phát hiện drift | Giá trị đến từ đâu và đã được áp dụng chưa? |

Khi provenance, precedence và merge semantics được làm rõ, cấu hình hiệu lực có thể được giải thích và đối chiếu thay vì phải đoán từ một file. Điều đó giúp việc thay đổi nguồn cấu hình vẫn giữ được hành vi dự kiến và có thể kiểm chứng trong vận hành.

## 26. Câu hỏi tự kiểm tra

Một dịch vụ có timeout, retry policy, database credentials và danh sách origin được phép. Cấu hình đến từ code default, base YAML, profile production, environment variables, command line và secret provider.

Hãy thiết kế cách điều tra khi production dùng timeout 20 giây trong khi file YAML ghi 8 giây:

- Xác định canonical key và kiểu dữ liệu.
- Liệt kê nguồn nào đang hoạt động.
- Xác định precedence và source winner.
- Kiểm tra profile và biến môi trường.
- Theo dõi placeholder nếu timeout tham chiếu key khác.
- Xác minh giá trị đã bind và component đã áp dụng.
- Tạo diagnostic report có provenance nhưng không lộ secret.
- So sánh effective config giữa các replica.

Sau đó giải thích:

- Vì sao declared, resolved và applied configuration có thể khác nhau?
- Vì sao merge list cần được kiểm thử riêng?
- Khi nào null, empty và absent có ý nghĩa khác nhau?
- Làm thế nào phân biệt binding error với validation error?
- Vì sao không thể giả định một precedence order dùng chung cho mọi framework?
- Làm thế nào phát hiện một replica đang dùng config revision cũ?
- Cách kiểm thử reload khi nhiều component có vòng đời cấu hình khác nhau?
- Những thông tin nào nên có trong diagnostic view và những thông tin nào phải được mask?

Gỡ lỗi cấu hình hiệu lực là truy vết một quyết định của resolver: khóa nào được đọc, các nguồn nào tham gia, nguồn nào thắng, dữ liệu được hợp nhất và chuyển kiểu ra sao, rồi component nào đã áp dụng kết quả đó. Khi chuỗi này có thể quan sát được, sự khác biệt giữa cấu hình mong đợi và cấu hình đang chạy sẽ có lời giải cụ thể.
