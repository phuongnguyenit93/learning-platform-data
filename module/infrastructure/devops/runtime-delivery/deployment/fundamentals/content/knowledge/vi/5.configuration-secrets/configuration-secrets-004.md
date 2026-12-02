# Cấu hình bắt buộc, giá trị mặc định và kiểm tra trước khi khởi động

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một lần triển khai đưa artifact và cấu hình vào môi trường đích, khởi chạy ứng dụng rồi xác minh dịch vụ hoạt động đúng. Artifact có thể giống nhau giữa integration, staging và production, nhưng cấu hình runtime thường khác nhau: mỗi môi trường có endpoint, tài nguyên, quyền truy cập và chính sách riêng.

Ứng dụng chỉ khởi động đúng khi nhận được cấu hình hợp lệ. Một giá trị bắt buộc bị thiếu có thể khiến ứng dụng kết nối nhầm dịch vụ hoặc không thể phục vụ request. Một giá trị tùy chọn không được cung cấp có thể dùng mặc định nếu mặc định đó an toàn và phù hợp. Một giá trị có mặt nhưng sai kiểu, sai định dạng hoặc mâu thuẫn với giá trị khác cũng có thể làm dịch vụ hoạt động sai dù tiến trình vẫn chạy.

Bài học này giải thích cách phân loại cấu hình bắt buộc và tùy chọn, lựa chọn giá trị mặc định, xác định thứ tự ưu tiên nguồn cấu hình và kiểm tra toàn bộ cấu hình trước khi ứng dụng nhận traffic. Mục tiêu là phát hiện lỗi cấu hình sớm, cung cấp thông báo đủ rõ để xử lý và tránh làm lộ bí mật trong log.

Sau bài học này, người học có thể:

- Phân biệt cấu hình bắt buộc, tùy chọn và cấu hình có điều kiện.
- Thiết kế giá trị mặc định an toàn, có giới hạn và dễ hiểu.
- Xác định nguồn cấu hình và thứ tự ưu tiên khi nhiều nguồn cùng cung cấp một khóa.
- Kiểm tra kiểu dữ liệu, phạm vi, định dạng và quan hệ giữa các giá trị.
- Phân biệt kiểm tra cấu hình với kiểm tra sức khỏe của dịch vụ phụ thuộc.
- Tổ chức quy trình fail-fast trước khi ứng dụng nhận traffic, đồng thời bảo vệ secret và thông tin nhạy cảm.

## 1. Cấu hình quyết định ứng dụng chạy như thế nào

Cấu hình là tập hợp các giá trị điều khiển hành vi của ứng dụng trong một môi trường cụ thể. Các giá trị này có thể được cung cấp qua file cấu hình, biến môi trường, tham số dòng lệnh, hệ thống quản lý cấu hình, secret manager hoặc metadata do nền tảng triển khai inject vào workload.

Một cấu hình runtime thường có các nhóm sau:

| Nhóm | Ví dụ | Tác động |
|---|---|---|
| Nhận diện dịch vụ | Tên service, phiên bản, môi trường, region | Hỗ trợ log, metric, truy vết và chính sách theo môi trường |
| Kết nối | Database URL, broker endpoint, API base URL | Xác định các hệ thống mà ứng dụng giao tiếp |
| Bảo mật | Secret reference, certificate, audience, identity | Xác định cách xác thực và bảo vệ dữ liệu |
| Hành vi ứng dụng | Feature flag, chế độ xử lý, giới hạn nghiệp vụ | Điều khiển chức năng được bật và cách ứng dụng phản hồi |
| Hiệu năng | Timeout, connection pool, worker count, cache TTL | Ảnh hưởng đến độ trễ, thông lượng và tài nguyên |
| Tài nguyên | CPU, memory, số worker, kích thước batch | Quy định mức tài nguyên ứng dụng sử dụng |
| Quan sát | Log level, tracing sample rate, metrics endpoint | Hỗ trợ theo dõi và điều tra sự cố |

Cần phân biệt cấu hình với mã nguồn và artifact. Mã nguồn định nghĩa hành vi có thể thực hiện; artifact đóng gói phiên bản đã build; cấu hình chọn cách hành vi đó hoạt động trong môi trường hiện tại. Một thay đổi cấu hình có thể làm thay đổi đáng kể hành vi production dù không có commit mã nguồn mới.

Vì vậy, cấu hình cần có chủ sở hữu, quy tắc đặt tên, kiểm soát phiên bản và lịch sử thay đổi. Đội vận hành phải xác định được cấu hình nào đang áp dụng cho từng lần triển khai.

## 2. Phân loại cấu hình bắt buộc và tùy chọn

Không phải mọi khóa cấu hình đều cần được cung cấp tường minh. Mỗi khóa nên được phân loại theo vai trò và điều kiện sử dụng.

**Cấu hình bắt buộc (required)** là giá trị không có phương án thay thế an toàn khi ứng dụng thực hiện một chức năng cốt lõi. Ví dụ, một API cần biết endpoint database chính và danh tính dùng để xác thực với database. Nếu thiếu một trong hai, ứng dụng không thể hoàn thành nhiệm vụ của nó.

**Cấu hình tùy chọn (optional)** là giá trị có thể bỏ qua mà ứng dụng vẫn hoạt động đúng theo hành vi mặc định đã xác định. Ví dụ, mức log có thể mặc định là INFO hoặc thời gian cache có thể mặc định bằng một khoảng ngắn phù hợp.

**Cấu hình có điều kiện (conditional)** chỉ bắt buộc khi một tính năng hoặc chế độ được bật. Ví dụ, nếu bật tích hợp thanh toán qua nhà cung cấp bên ngoài thì endpoint và credential của nhà cung cấp trở thành bắt buộc. Khi tính năng tắt, các khóa đó có thể không cần tồn tại.

| Phân loại | Khi thiếu giá trị | Ví dụ | Cách xử lý |
|---|---|---|---|
| Bắt buộc | Không thể khởi động hoặc không thể phục vụ chức năng cốt lõi | Database endpoint, service identity | Báo lỗi rõ và dừng khởi động |
| Tùy chọn | Dùng được hành vi mặc định đã được xác định | Log level, cache TTL | Áp dụng default an toàn |
| Có điều kiện | Chỉ lỗi khi tính năng liên quan được bật | Payment provider key khi payment integration enabled | Kiểm tra điều kiện và yêu cầu giá trị tương ứng |
| Có thể suy ra | Có thể lấy từ môi trường hoặc metadata đáng tin cậy | Pod identity, region do platform inject | Suy ra theo quy tắc rõ ràng và ghi nhận nguồn |
| Nhạy cảm | Thiếu giá trị có thể làm mất khả năng xác thực hoặc mã hóa | Database password, signing key | Lấy từ secret manager hoặc workload identity; không dùng secret giả định trong production |

Một khóa không nên bị đánh dấu optional chỉ để làm ứng dụng khởi động được. Nếu chức năng cốt lõi cần giá trị đó, việc thay thế bằng chuỗi rỗng hoặc giá trị giả có thể chuyển lỗi cấu hình thành lỗi nghiệp vụ khó phát hiện hơn.

Ngược lại, không nên yêu cầu mọi khóa trong mọi môi trường. Cấu hình có điều kiện giúp ứng dụng chỉ đòi hỏi những giá trị cần cho tính năng đang bật. Điều kiện này phải được kiểm tra nhất quán: nếu PAYMENT_ENABLED=true thì PAYMENT_ENDPOINT và cơ chế xác thực tương ứng phải hợp lệ.

## 3. Chọn giá trị mặc định an toàn

Giá trị mặc định (default) là giá trị ứng dụng dùng khi không có nguồn cấu hình nào cung cấp khóa tương ứng. Default giúp giảm số giá trị cần khai báo, đơn giản hóa môi trường phát triển và tạo hành vi nhất quán khi cấu hình tùy chọn bị bỏ trống.

Một default tốt cần đáp ứng các tiêu chí:

- **An toàn:** không mở rộng quyền truy cập, không tắt kiểm soát bảo mật và không trỏ đến tài nguyên production ngoài ý muốn.
- **Có giới hạn:** timeout, retry, concurrency và batch size phải có ngưỡng hợp lý để tránh sử dụng tài nguyên vô hạn.
- **Dễ dự đoán:** người vận hành có thể hiểu hành vi khi không khai báo giá trị.
- **Phù hợp với môi trường:** default dành cho local development không tự động được dùng cho production nếu tạo rủi ro.
- **Có thể quan sát:** hệ thống có thể cho biết một khóa đang dùng default nào mà không tiết lộ secret.
- **Có chủ đích:** default được thiết kế và tài liệu hóa, không phải giá trị tạm thời còn sót lại.

Ví dụ về default thường hợp lý:

| Khóa | Default có thể dùng | Lý do |
|---|---|---|
| LOG_LEVEL | INFO | Cung cấp thông tin vận hành cơ bản mà không quá nhiều log |
| HTTP_PORT | 8080 | Cổng mặc định của ứng dụng trong container nếu nền tảng thống nhất |
| REQUEST_TIMEOUT_MS | 3000 | Giới hạn thời gian chờ; cần điều chỉnh theo SLO thực tế |
| CACHE_TTL_SECONDS | 60 | Cache ngắn hạn cho dữ liệu phù hợp |
| MAX_RETRIES | 2 | Giới hạn số lần thử lại và tránh retry vô hạn |
| METRICS_ENABLED | true hoặc false theo chính sách nền tảng | Bảo đảm khả năng quan sát theo tiêu chuẩn đã chọn |

Các ví dụ này không phải giá trị đúng cho mọi hệ thống. Timeout phải dựa trên thời gian xử lý nghiệp vụ và timeout của các dịch vụ phụ thuộc. Số lần retry phải tính đến idempotency, tải và thời gian tổng thể. Port mặc định cần khớp cấu hình container, service và health check.

Một số giá trị tuyệt đối không nên có default production:

- Password, API token, private key hoặc signing secret.
- Database endpoint hoặc tài nguyên production cụ thể nếu có nguy cơ trỏ nhầm môi trường.
- Danh tính quản trị hoặc quyền truy cập rộng.
- Khóa mã hóa cần bảo đảm tính duy nhất và bí mật.
- Chế độ bỏ qua xác thực hoặc xác minh chứng thư.

Nếu thiếu secret bắt buộc, ứng dụng nên báo rõ tên tham chiếu secret bị thiếu và dừng trước khi phục vụ request. Không dùng một chuỗi cố định như password mặc định để tránh lỗi khởi động.

## 4. Xác định thứ tự ưu tiên giữa các nguồn cấu hình

Một khóa có thể xuất hiện ở nhiều nguồn: default trong ứng dụng, file cấu hình, biến môi trường, tham số dòng lệnh hoặc hệ thống cấu hình runtime. Nếu không có quy tắc ưu tiên, cùng một workload có thể nhận giá trị khác nhau tùy cách khởi chạy.

Một thứ tự phổ biến có thể là:

1. Giá trị mặc định trong ứng dụng.
2. File cấu hình chung.
3. File cấu hình theo môi trường.
4. Biến môi trường do nền tảng inject.
5. Tham số dòng lệnh hoặc tham số triển khai có mức ưu tiên cao nhất.

Đây chỉ là một quy ước thiết kế; framework và nền tảng có thể dùng thứ tự khác. Điều quan trọng là hệ thống phải công bố và kiểm thử thứ tự thực tế. Secret có thể được resolve từ secret manager qua một provider riêng; không nên giả định secret luôn là một lớp override thông thường.

Ví dụ, LOG_LEVEL có default INFO, file cấu hình staging đặt DEBUG và biến môi trường LOG_LEVEL đặt WARN. Nếu quy tắc là environment variable ưu tiên cao hơn file, ứng dụng sẽ dùng WARN. Người vận hành cần biết giá trị hiệu lực đến từ đâu để điều tra khi cấu hình không như mong đợi.

Một cách tổ chức dễ hiểu là ghi lại cho mỗi khóa:

| Thuộc tính | Nội dung |
|---|---|
| Key | Tên khóa cấu hình |
| Type | String, integer, boolean, duration, URL hoặc danh sách |
| Required | Có bắt buộc hay không |
| Default | Giá trị mặc định nếu được phép |
| Source precedence | Thứ tự ưu tiên giữa các nguồn |
| Validation | Điều kiện hợp lệ |
| Sensitive | Có phải dữ liệu nhạy cảm không |
| Owner | Nhóm chịu trách nhiệm thay đổi |

Khi ứng dụng khởi động, có thể ghi log metadata như tên khóa, nguồn cung cấp và việc có dùng default hay không. Không ghi giá trị của secret hoặc toàn bộ chuỗi kết nối có chứa credential.

## 5. Kiểm tra kiểu dữ liệu, phạm vi và định dạng

Việc một khóa tồn tại không có nghĩa giá trị đó hợp lệ. Cấu hình phải được parse và validate theo schema.

Các loại kiểm tra cơ bản:

- **Kiểu dữ liệu:** port phải là số nguyên; feature flag phải là boolean; timeout phải được parse thành duration.
- **Phạm vi:** port nằm trong khoảng hợp lệ; replica count không âm; retry count có giới hạn.
- **Định dạng:** URL có scheme và hostname hợp lệ; email, CIDR hoặc cron expression phải đúng cú pháp nếu ứng dụng sử dụng.
- **Giá trị được phép:** log level chỉ nhận một trong DEBUG, INFO, WARN, ERROR.
- **Ràng buộc giữa các khóa:** min replicas không được lớn hơn max replicas; TLS enabled thì certificate reference phải có.
- **Ràng buộc theo môi trường:** production không được bật debug mode hoặc dùng endpoint local.
- **Ràng buộc tính năng:** bật payment provider thì endpoint và credential tương ứng phải có.

Ví dụ, một cấu hình có thể khai báo:

~~~yaml
server:
  port: 8080
  request_timeout: 3s

database:
  host: db.internal.example
  port: 5432
  name: orders
  connection_pool:
    min: 2
    max: 20

features:
  payment_enabled: true

payment:
  endpoint: https://payments.example/api
  credential_ref: secret://production/checkout/payment-token

logging:
  level: INFO
~~~

Schema của cấu hình cần xác định kiểu và giới hạn:

~~~text
server.port:
  type: integer
  required: true
  range: 1..65535

server.request_timeout:
  type: duration
  required: false
  default: 3s
  range: greater than 0 and at most 60s

database.host:
  type: hostname
  required: true

database.connection_pool.max:
  type: integer
  required: false
  default: 20
  range: 1..200

features.payment_enabled:
  type: boolean
  required: false
  default: false

payment.endpoint:
  type: URL
  required when payment_enabled is true

payment.credential_ref:
  type: secret reference
  required when payment_enabled is true
~~~

Các giá trị cụ thể cần được điều chỉnh theo tải, hạ tầng và yêu cầu nghiệp vụ. Mục tiêu của schema là biến kỳ vọng thành điều kiện có thể kiểm tra tự động, thay vì để từng thành phần tự suy đoán.

## 6. Kiểm tra quan hệ giữa các giá trị

Một số cấu hình chỉ hợp lệ khi xét cùng nhau. Đây là nhóm lỗi dễ bị bỏ qua nếu ứng dụng chỉ kiểm tra từng khóa riêng lẻ.

Ví dụ:

- DATABASE_TLS=true nhưng certificate reference bị thiếu.
- PAYMENT_ENABLED=true nhưng PAYMENT_ENDPOINT không có.
- HTTP_PORT và METRICS_PORT trùng nhau trong khi ứng dụng cần hai listener riêng.
- CONNECTION_POOL_MIN lớn hơn CONNECTION_POOL_MAX.
- REQUEST_TIMEOUT nhỏ hơn thời gian retry tối đa dự kiến.
- MAX_RETRIES cao nhưng không có giới hạn tổng thời gian xử lý.
- ENABLE_ADMIN_API=true trong production nhưng không có policy xác thực phù hợp.
- CACHE_ENABLED=true nhưng cache backend endpoint không được cấu hình.

Kiểm tra quan hệ nên được thực hiện sau khi các nguồn cấu hình đã được hợp nhất thành cấu hình hiệu lực. Khi đó ứng dụng mới có đủ thông tin để kiểm tra các điều kiện xuyên khóa.

Một thông báo lỗi tốt cần chỉ ra khóa hoặc nhóm khóa, điều kiện mong đợi và cách khắc phục. Ví dụ: “PAYMENT_ENABLED=true yêu cầu PAYMENT_ENDPOINT là URL HTTPS hợp lệ và PAYMENT_CREDENTIAL_REF trỏ đến secret tồn tại.” Thông báo không cần và không được in giá trị credential thực tế.

## 7. Kiểm tra cấu hình trước khi ứng dụng nhận traffic

Quy trình khởi động nên có một giai đoạn xác minh cấu hình trước khi mở cổng phục vụ request. Một luồng đơn giản gồm:

1. Nạp default và các nguồn cấu hình được cho phép.
2. Hợp nhất nguồn theo thứ tự ưu tiên đã công bố.
3. Parse kiểu dữ liệu.
4. Kiểm tra khóa bắt buộc.
5. Kiểm tra phạm vi và định dạng.
6. Kiểm tra ràng buộc giữa các khóa và theo môi trường.
7. Resolve secret reference bằng danh tính runtime phù hợp.
8. Khởi tạo các thành phần cốt lõi.
9. Chỉ đánh dấu readiness khi ứng dụng đủ điều kiện nhận traffic.

~~~mermaid
flowchart TD
    A["Bắt đầu tiến trình"] --> B["Nạp default và nguồn cấu hình"]
    B --> C["Hợp nhất theo precedence"]
    C --> D["Parse và validate schema"]
    D --> E{"Cấu hình hợp lệ?"}
    E -->|Không| F["Ghi lỗi an toàn và dừng khởi động"]
    E -->|Có| G["Resolve secret và khởi tạo thành phần"]
    G --> H{"Thành phần cốt lõi sẵn sàng?"}
    H -->|Không| I["Retry có giới hạn hoặc báo lỗi"]
    H -->|Có| J["Đánh dấu readiness"]
    J --> K["Nhận traffic"]
~~~

Kiểm tra cấu hình nên diễn ra sớm, trước khi ứng dụng nhận traffic. Nếu thiếu database endpoint hoặc port sai định dạng, dừng khởi động ngay giúp tránh tạo một instance trông có vẻ hoạt động nhưng không thể phục vụ đúng.

Tuy nhiên, không phải mọi lỗi kết nối tạm thời đều phải làm tiến trình thoát ngay lập tức. Ví dụ, database có thể đang khởi động sau khi workload mới được tạo. Ứng dụng có thể retry kết nối trong một khoảng thời gian hữu hạn, áp dụng backoff và vẫn chưa Ready. Nếu hết thời hạn hoặc lỗi không thể khắc phục bằng retry, ứng dụng cần báo trạng thái rõ ràng.

## 8. Phân biệt validation cấu hình, startup check và readiness

Ba khái niệm này liên quan nhưng có mục tiêu khác nhau.

| Kiểm tra | Câu hỏi | Ví dụ | Kết quả khi thất bại |
|---|---|---|---|
| Configuration validation | Giá trị cấu hình có đầy đủ và hợp lệ không? | Port là số hợp lệ, endpoint có URL đúng, secret reference được khai báo | Dừng khởi động hoặc từ chối cấu hình |
| Startup check | Ứng dụng đã hoàn tất quá trình khởi tạo chưa? | Load schema, warm cache, khởi tạo runtime | Chưa cho phép liveness/readiness đánh giá ứng dụng như đã khởi động xong |
| Readiness check | Instance hiện có thể nhận traffic không? | Kết nối cốt lõi sẵn sàng, listener hoạt động, trạng thái phục vụ cho phép | Rút instance khỏi endpoint nhận traffic |
| Liveness check | Tiến trình có còn hoạt động bình thường không? | Event loop hoặc worker không bị kẹt | Nền tảng có thể restart instance |

Configuration validation kiểm tra tính đúng của đầu vào. Readiness kiểm tra khả năng phục vụ tại thời điểm hiện tại. Một cấu hình có thể hợp lệ nhưng database đang tạm thời không truy cập được; khi đó ứng dụng chưa Ready. Ngược lại, một health endpoint trả 200 không chứng minh tất cả khóa cấu hình đều được đặt đúng nếu endpoint đó chỉ kiểm tra tiến trình.

Không nên đặt mọi kiểm tra phụ thuộc bên ngoài vào liveness. Nếu database tạm thời mất kết nối và liveness thất bại, nền tảng có thể liên tục restart tất cả instance, làm tăng tải và kéo dài sự cố. Readiness thường phù hợp hơn để tạm ngừng gửi traffic đến instance chưa thể phục vụ.

## 9. Fail-fast và thông báo lỗi có thể xử lý

Fail-fast nghĩa là phát hiện và báo lỗi sớm khi ứng dụng không thể hoạt động đúng với cấu hình hiện tại. Cách này đặc biệt hữu ích cho cấu hình bắt buộc, sai kiểu, thiếu secret hoặc vi phạm ràng buộc an toàn.

Một thông báo tốt nên có:

- Tên khóa hoặc đường dẫn cấu hình.
- Loại lỗi: missing, parse error, out of range, invalid format hoặc conflict.
- Điều kiện hợp lệ mong đợi.
- Gợi ý nguồn cần kiểm tra, như environment variable hoặc config revision.
- Mã lỗi ổn định để pipeline hoặc hệ thống giám sát có thể phân loại.

Ví dụ:

~~~text
CONFIG_VALIDATION_FAILED
- key: database.port
- error: out_of_range
- expected: integer between 1 and 65535
- source: environment variable DATABASE_PORT
- action: check deployment configuration and restart the workload
~~~

Thông báo này đủ để người vận hành biết cần sửa gì nhưng không in ra toàn bộ cấu hình hoặc secret.

Các lỗi cấu hình không nên bị bắt rồi bỏ qua. Một đoạn xử lý kiểu “nếu parse thất bại thì dùng 0” có thể khiến ứng dụng khởi động với hành vi không dự đoán được. Với khóa tùy chọn, dùng default đã định nghĩa; với khóa bắt buộc hoặc giá trị sai, báo lỗi và dừng.

## 10. Quản lý secret trong giai đoạn khởi động

Secret là dữ liệu nhạy cảm dùng để xác thực, ký, mã hóa hoặc truy cập tài nguyên. Ví dụ gồm database password, API token, private key, signing key và credential của dịch vụ bên ngoài.

Secret nên được quản lý riêng với cấu hình thông thường:

- Dùng secret manager, workload identity hoặc cơ chế cấp credential ngắn hạn khi có thể.
- Cấp quyền theo nguyên tắc tối thiểu cho từng service và môi trường.
- Lưu tham chiếu secret trong manifest thay vì lưu giá trị bí mật.
- Resolve secret bằng danh tính runtime sau khi ứng dụng khởi động theo quy trình được bảo vệ.
- Không ghi secret vào log, exception, command line, metric label hoặc trace attribute.
- Không đưa secret vào image layer, source repository, build argument hoặc artifact metadata.
- Có quy trình rotate và thu hồi credential.
- Khi secret không thể resolve hoặc không hợp lệ, báo lỗi có kiểm soát và không mở readiness.

Biến môi trường tiện lợi nhưng không tự động an toàn. Giá trị có thể bị lộ qua process inspection, crash dump, diagnostic bundle hoặc log nếu hệ thống ghi toàn bộ environment. Khi nền tảng hỗ trợ, file mount có quyền truy cập giới hạn hoặc secret provider chuyên dụng có thể phù hợp hơn.

Khi log trạng thái cấu hình, chỉ nên ghi tên secret reference, version hoặc việc resolve thành công/thất bại. Không ghi giá trị secret hay một phần chuỗi kết nối có chứa mật khẩu.

## 11. Cấu hình thay đổi sau khi ứng dụng đã khởi động

Một số cấu hình được đọc một lần khi startup; một số có thể thay đổi trong lúc chạy. Cần phân biệt rõ hai loại.

**Startup-only configuration** gồm các giá trị được dùng để khởi tạo listener, thread pool, database driver hoặc thành phần không hỗ trợ đổi nóng. Khi thay đổi, cần restart hoặc rollout instance mới.

**Dynamic configuration** gồm các giá trị có thể cập nhật khi ứng dụng đang chạy, như feature flag, log level hoặc một số ngưỡng nghiệp vụ. Việc cập nhật cần có version, kiểm tra hợp lệ và cách xử lý nếu giá trị mới không thể áp dụng.

Không nên giả định mọi biến môi trường đều được cập nhật tự động khi platform thay đổi cấu hình. Nhiều runtime chỉ đọc environment lúc tiến trình khởi động. Nếu cần cập nhật nóng, phải có cơ chế rõ ràng như config provider, watcher hoặc API có xác thực.

Một quy trình dynamic configuration an toàn nên:

1. Nhận bản cấu hình có revision.
2. Parse và validate toàn bộ bản mới trước khi áp dụng.
3. Kiểm tra ràng buộc và policy.
4. Áp dụng nguyên tử hoặc chuyển đổi theo cách không tạo trạng thái nửa cũ nửa mới.
5. Ghi nhận revision đã áp dụng.
6. Nếu thất bại, giữ cấu hình tốt gần nhất và phát cảnh báo.
7. Cho phép rollback về revision trước nếu cần.

## 12. Ví dụ: checkout API khởi động với cấu hình theo môi trường

Giả sử checkout API cần lắng nghe HTTP, kết nối database và tùy chọn tích hợp với nhà cung cấp thanh toán. Cùng một image được triển khai ở staging và production, nhưng endpoint và secret reference khác nhau.

Cấu hình staging:

~~~yaml
environment: staging

server:
  port: 8080
  request_timeout: 3s

database:
  host: postgres.staging.internal
  port: 5432
  name: checkout
  credential_ref: secret://staging/checkout/database

features:
  payment_enabled: true

payment:
  endpoint: https://sandbox-payments.example/api
  credential_ref: secret://staging/checkout/payment
~~~

Cấu hình production:

~~~yaml
environment: production

server:
  port: 8080
  request_timeout: 2s

database:
  host: postgres.production.internal
  port: 5432
  name: checkout
  credential_ref: secret://production/checkout/database

features:
  payment_enabled: true

payment:
  endpoint: https://payments.example/api
  credential_ref: secret://production/checkout/payment
~~~

Hai môi trường dùng cùng artifact nhưng cấu hình endpoint và secret reference riêng. Ứng dụng cần kiểm tra:

- SERVER_PORT là số nguyên trong phạm vi cho phép.
- DATABASE_HOST và DATABASE_NAME không rỗng.
- DATABASE_CREDENTIAL_REF có thể resolve bằng workload identity của môi trường hiện tại.
- PAYMENT_ENABLED=true nên PAYMENT_ENDPOINT phải là URL HTTPS hợp lệ.
- PAYMENT_CREDENTIAL_REF phải tồn tại và có quyền truy cập.
- REQUEST_TIMEOUT nằm trong giới hạn được dịch vụ chấp nhận.
- Môi trường production không bật debug mode và không dùng endpoint sandbox.

Nếu cấu hình hợp lệ nhưng database đang chưa sẵn sàng, ứng dụng có thể retry kết nối với backoff trong thời gian hữu hạn. Trong thời gian đó, readiness vẫn false để load balancer không gửi traffic. Khi database và các thành phần cốt lõi sẵn sàng, ứng dụng đánh dấu readiness true.

Nếu PAYMENT_ENABLED=false ở một môi trường thử nghiệm, các khóa payment endpoint và credential có thể không bắt buộc. Tuy nhiên, khi bật tính năng, validation phải yêu cầu đủ cả hai khóa trước khi nhận traffic.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng chuỗi rỗng làm default cho cấu hình bắt buộc | Ứng dụng chạy nhưng lỗi ở request đầu tiên | Kiểm tra required và fail-fast |
| Dùng secret mặc định trong production | Credential có thể bị đoán hoặc dùng chung giữa môi trường | Dùng secret manager hoặc workload identity |
| Không định nghĩa precedence | Giá trị hiệu lực khó giải thích và không nhất quán | Công bố thứ tự ưu tiên và kiểm thử |
| Chỉ kiểm tra khóa có tồn tại | Giá trị sai kiểu hoặc sai phạm vi vẫn lọt qua | Parse và validate schema |
| Kiểm tra từng khóa riêng lẻ | Bỏ sót mâu thuẫn giữa nhiều khóa | Thực hiện cross-field validation |
| Dùng default phát triển trong production | Có thể bật debug hoặc trỏ nhầm dịch vụ | Có policy riêng theo môi trường |
| Ghi toàn bộ cấu hình vào log | Làm lộ password, token hoặc private key | Redact và log metadata an toàn |
| Restart liên tục khi dependency tạm thời lỗi | Tăng tải và kéo dài sự cố | Phân biệt startup retry, readiness và liveness |
| Đưa tất cả dependency vào liveness | Một lỗi bên ngoài có thể khiến toàn bộ instance restart | Dùng readiness cho khả năng phục vụ |
| Thay đổi config nóng nhưng không validate | Ứng dụng có thể rơi vào trạng thái cấu hình nửa cũ nửa mới | Validate trước và áp dụng nguyên tử |
| Không ghi lại config revision | Khó truy vết khác biệt giữa các lần triển khai | Gắn revision vào release record |

## 14. Checklist cấu hình trước khi khởi động

### Thiết kế khóa cấu hình

- [ ] Mỗi khóa có tên, kiểu dữ liệu, mô tả và chủ sở hữu.
- [ ] Required, optional và conditional được phân loại rõ.
- [ ] Default có chủ đích, an toàn và có giới hạn.
- [ ] Secret không có giá trị mặc định trong production.
- [ ] Thứ tự ưu tiên giữa file, environment, CLI và provider được công bố.

### Validate trước khi chạy

- [ ] Tất cả khóa bắt buộc đã có.
- [ ] Giá trị được parse đúng kiểu và định dạng.
- [ ] Giá trị số và duration nằm trong phạm vi cho phép.
- [ ] Ràng buộc giữa các khóa được kiểm tra.
- [ ] Policy theo môi trường được áp dụng.
- [ ] Secret reference được resolve an toàn.
- [ ] Lỗi được báo với tên khóa và hướng xử lý, không chứa giá trị nhạy cảm.

### Xác minh khởi động và phục vụ

- [ ] Các thành phần cốt lõi được khởi tạo thành công.
- [ ] Retry dependency có backoff và giới hạn thời gian.
- [ ] Readiness chỉ đạt khi instance đủ điều kiện nhận traffic.
- [ ] Liveness không phụ thuộc không cần thiết vào dịch vụ bên ngoài.
- [ ] Log ghi nhận config revision và nguồn cấu hình mà không làm lộ secret.
- [ ] Có quy trình restart hoặc reload rõ ràng khi cấu hình thay đổi.

## 15. Kết luận

Cấu hình quyết định cách artifact hoạt động trong từng môi trường. Muốn triển khai đáng tin cậy, nhóm cần phân loại rõ giá trị bắt buộc, tùy chọn và có điều kiện; chọn default an toàn; xác định thứ tự ưu tiên nguồn cấu hình; kiểm tra kiểu, phạm vi và ràng buộc giữa các khóa trước khi ứng dụng nhận traffic.

Một ứng dụng không nên được coi là sẵn sàng chỉ vì tiến trình đã chạy. Cấu hình phải hợp lệ, secret phải được cấp an toàn, thành phần cốt lõi phải được khởi tạo và readiness phải phản ánh đúng khả năng phục vụ. Khi validation được thực hiện sớm, thông báo lỗi có thể xử lý và cấu hình có thể truy vết, đội ngũ giảm được lỗi triển khai do cấu hình sai và vận hành dịch vụ ổn định hơn.
