# Cấu hình theo môi trường và tái lập hành vi triển khai

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích cấu hình như dữ liệu khai báo mô tả cách một ứng dụng hoặc hệ thống cần hoạt động trong từng môi trường.
- Tách cấu hình dùng chung, cấu hình riêng theo môi trường và bí mật vận hành.
- Thiết kế quy tắc hợp nhất nhiều lớp cấu hình với thứ tự ưu tiên rõ ràng, có thể kiểm thử.
- Xác thực cấu hình bằng schema, kiểu dữ liệu, giá trị mặc định và ràng buộc liên trường.
- Hiểu cách tham chiếu cấu hình và secret được phân giải ở thời điểm triển khai hoặc lúc chạy.
- Tái lập một lần triển khai bằng cách ghi nhận phiên bản artifact, cấu hình, dependency và đầu vào môi trường.
- Phát hiện drift, quản lý thay đổi cấu hình và triển khai an toàn qua các môi trường.
- Kiểm thử để bảo đảm cùng một bộ đầu vào đã xác định tạo ra hành vi có thể dự đoán.

## 1. Cấu hình là dữ liệu mô tả hành vi mong muốn

Ứng dụng cần các giá trị để quyết định cách hoạt động: cổng mạng, mức log, giới hạn kết nối, số replica, endpoint dịch vụ, thời gian timeout, tính năng được bật và chính sách retry.

Nếu các giá trị này được rải trực tiếp trong mã nguồn, mỗi thay đổi nhỏ có thể buộc phải sửa mã, biên dịch và phát hành lại. Nếu chúng được mô tả thành dữ liệu cấu hình, ứng dụng có thể đọc cấu hình và áp dụng hành vi theo môi trường.

Ví dụ một ứng dụng có thể khai báo:

~~~yaml
server:
  port: 8080
  requestTimeoutSeconds: 15

logging:
  level: INFO

worker:
  concurrency: 4
  retryLimit: 3
~~~

Cấu hình mô tả các giá trị mà ứng dụng cần sử dụng. Mã nguồn hoặc runtime đọc các giá trị đó và thực thi theo hợp đồng đã định nghĩa.

Đây là một hình thức khai báo: người vận hành chỉ định trạng thái hoặc tham số cần có, còn thành phần thực thi chịu trách nhiệm diễn giải, kiểm tra và áp dụng.

Tuy nhiên, một tệp YAML tự nó không bảo đảm ứng dụng có tính khai báo. Tính khai báo đến từ ngữ nghĩa của cấu hình và engine xử lý nó: cùng một cấu trúc dữ liệu phải có ý nghĩa rõ, được xác thực và được áp dụng theo quy tắc ổn định.

## 2. Vì sao cần cấu hình theo môi trường?

Một hệ thống thường chạy ở nhiều môi trường:

| Môi trường | Mục đích | Đặc điểm cấu hình thường gặp |
|---|---|---|
| Development | Phát triển trên máy cá nhân hoặc môi trường dùng chung | Log chi tiết, dịch vụ giả lập, dữ liệu thử |
| Test / CI | Kiểm thử tự động | Dữ liệu cô lập, dependency có phiên bản, timeout ngắn |
| Staging | Kiểm tra trước production | Kiến trúc gần production, dữ liệu đã ẩn danh |
| Production | Phục vụ người dùng thật | Quyền hạn chặt, giám sát, khả năng phục hồi, tài nguyên có kiểm soát |

Các môi trường cần cùng một ứng dụng nhưng không nhất thiết dùng cùng giá trị cấu hình.

Ví dụ:

- Development có thể dùng một database cục bộ.
- Test có thể dùng database tạm thời được tạo riêng cho mỗi lần chạy.
- Staging có thể dùng dịch vụ gần giống production nhưng với quy mô nhỏ hơn.
- Production dùng endpoint, quota, secret và chính sách bảo mật riêng.

Cấu hình theo môi trường cho phép giữ chung hành vi cốt lõi của ứng dụng, đồng thời thay đổi các giá trị cần thiết cho từng nơi triển khai.

### 2.1. Điều gì nên khác nhau?

Các giá trị thường khác nhau theo môi trường:

- Endpoint và định danh tài nguyên bên ngoài.
- Kích thước pool kết nối và số replica.
- Mức log và sampling.
- Timeout, retry budget và giới hạn tài nguyên.
- Feature flag hoặc khả năng thử nghiệm.
- Thông tin tham chiếu tới secret.
- Chính sách truy cập, mạng và lưu trữ.

Những khác biệt này cần được xem xét có chủ đích. Nếu môi trường development có một cách xử lý dữ liệu hoàn toàn khác production, lỗi có thể chỉ xuất hiện sau khi phát hành.

### 2.2. Không nên biến môi trường thành các bản ứng dụng khác nhau

Nếu mỗi môi trường có một nhánh mã nguồn riêng hoặc một bản build riêng, việc so sánh và tái lập hành vi sẽ khó hơn.

Một cách tiếp cận ổn định là:

1. Build một artifact có định danh bất biến.
2. Kiểm thử artifact đó.
3. Phát hành cùng artifact qua các môi trường.
4. Cung cấp cấu hình phù hợp cho từng môi trường.
5. Ghi nhận chính xác cấu hình và dependency đã dùng.

Điều này giúp phân biệt lỗi do mã nguồn với lỗi do cấu hình hoặc môi trường.

## 3. Phân loại dữ liệu cấu hình

Không phải mọi giá trị được ứng dụng sử dụng đều nên được quản lý theo cùng một cách.

Có thể chia thành bốn nhóm.

### 3.1. Giá trị mặc định của ứng dụng

Đây là các giá trị hợp lý khi ứng dụng không được cung cấp ghi đè.

Ví dụ:

~~~yaml
http:
  connectTimeoutMs: 2000
  readTimeoutMs: 5000

logging:
  level: INFO
~~~

Giá trị mặc định nên an toàn và có tài liệu. Không nên đặt mặc định cho những thông tin bắt buộc như credential production hoặc khóa mã hóa.

### 3.2. Cấu hình triển khai

Đây là các giá trị gắn với môi trường hoặc lần triển khai:

~~~yaml
application:
  environment: staging

database:
  host: db-staging.internal
  port: 5432
  poolSize: 12

worker:
  replicas: 2
~~~

Các giá trị này có thể được lưu trong repository cấu hình, hệ thống quản lý triển khai hoặc manifest của nền tảng.

### 3.3. Bí mật vận hành

Secret gồm password, token, private key, certificate, API key và các dữ liệu cần bảo vệ.

Không nên ghi giá trị bí mật trực tiếp vào tệp cấu hình thông thường hoặc commit vào repository. Cấu hình có thể lưu tham chiếu:

~~~yaml
database:
  username: app_user
  passwordSecretRef: vault://production/orders/database-password
~~~

Runtime hoặc deployment controller phân giải tham chiếu bằng quyền phù hợp.

### 3.4. Dữ liệu trạng thái và dữ liệu đầu vào động

Một số giá trị không phải cấu hình tĩnh:

- ID do cloud provider cấp.
- Địa chỉ IP động.
- Số lượng message đang chờ.
- Trạng thái health của dịch vụ.
- Token ngắn hạn được cấp trong lúc chạy.

Không nên đóng băng các giá trị này thành cấu hình dài hạn nếu chúng có thể thay đổi. Hãy dùng service discovery, output của engine hoặc API runtime phù hợp.

## 4. Cấu hình nền và các lớp ghi đè

Một hệ thống có thể lấy cấu hình từ nhiều nguồn:

1. Giá trị mặc định trong ứng dụng.
2. Tệp cấu hình nền.
3. Tệp riêng cho môi trường.
4. Biến môi trường hoặc tham số triển khai.
5. Hệ thống quản lý cấu hình động.
6. Tham chiếu secret được phân giải riêng.

Để kết quả có thể dự đoán, thứ tự ưu tiên phải được định nghĩa rõ.

Ví dụ, một ứng dụng có thể chọn quy tắc:

~~~text
application defaults
    < shared configuration
    < environment overlay
    < deployment override
    < explicitly permitted runtime override
~~~

Dấu nhỏ hơn biểu thị lớp bên phải có quyền ghi đè lớp bên trái đối với cùng một khóa. Đây chỉ là một chính sách ví dụ; mỗi ứng dụng phải công bố thứ tự thực tế và không để thứ tự phụ thuộc vào cách thư viện tình cờ nạp tệp.

### 4.1. Ví dụ cấu hình nền

~~~yaml
application:
  name: order-service

server:
  port: 8080
  requestTimeoutSeconds: 15

logging:
  level: INFO

database:
  poolSize: 8
  connectTimeoutSeconds: 3

worker:
  replicas: 1
  concurrency: 2
~~~

### 4.2. Ví dụ cấu hình production

~~~yaml
server:
  requestTimeoutSeconds: 10

logging:
  level: WARN

database:
  poolSize: 24
  connectTimeoutSeconds: 5

worker:
  replicas: 4
  concurrency: 8
~~~

Nếu chính sách merge là merge map đệ quy và ghi đè scalar theo lớp, cấu hình kết quả sẽ giữ application.name và server.port từ nền, nhưng thay requestTimeoutSeconds, log level, pool size, replicas và concurrency theo production.

Kết quả đã phân giải có thể được hình dung:

~~~yaml
application:
  name: order-service

server:
  port: 8080
  requestTimeoutSeconds: 10

logging:
  level: WARN

database:
  poolSize: 24
  connectTimeoutSeconds: 5

worker:
  replicas: 4
  concurrency: 8
~~~

Ví dụ này minh họa ý nghĩa của merge. Cú pháp và hành vi thực tế phụ thuộc thư viện hoặc công cụ cấu hình.

### 4.3. Quy tắc ưu tiên phải kiểm thử được

Một quy tắc tốt trả lời được:

- Nguồn nào có quyền ghi đè nguồn nào?
- Một khóa bị khai báo hai lần thì kết quả là gì?
- Giá trị rỗng có nghĩa là xóa, đặt chuỗi rỗng hay không ghi đè?
- Giá trị null có được phép không?
- Khóa không được nhận diện sẽ bị bỏ qua hay gây lỗi?
- Cấu hình động có thể ghi đè cấu hình triển khai không?

Không nên để người vận hành phải đoán giá trị cuối cùng bằng cách đọc thứ tự import ở nhiều nơi.

## 5. Ngữ nghĩa merge: map, list và scalar

Hợp nhất cấu hình không đơn giản là nối hai tệp văn bản. Mỗi kiểu dữ liệu có thể cần quy tắc riêng.

### 5.1. Scalar

Scalar gồm chuỗi, số, Boolean hoặc giá trị đơn.

Ví dụ:

~~~yaml
logging:
  level: INFO
~~~

Nếu lớp production khai báo level là WARN, chính sách ghi đè có thể thay INFO bằng WARN.

### 5.2. Map hoặc object lồng nhau

Với map, có thể merge đệ quy theo từng khóa:

~~~yaml
database:
  host: db.internal
  poolSize: 8
~~~

Lớp khác chỉ khai báo:

~~~yaml
database:
  poolSize: 24
~~~

Kết quả có thể giữ host và thay poolSize. Nhưng một số công cụ thay toàn bộ map thay vì merge đệ quy. Phải xác định đúng ngữ nghĩa của công cụ đang dùng.

### 5.3. List hoặc array

List thường là nơi gây nhầm lẫn nhất.

Ví dụ:

~~~yaml
allowedOrigins:
  - https://app.example.test
  - https://admin.example.test
~~~

Một lớp production khai báo một origin khác có thể:

- Thay thế toàn bộ list.
- Nối thêm phần tử.
- Hợp nhất theo một khóa định danh.
- Loại trùng theo một quy tắc riêng.

Không có một quy tắc merge list phổ quát. Nếu list đại diện tập quyền, endpoint hoặc tài nguyên, nối thêm có thể vô tình giữ lại giá trị không còn được phép.

Hãy ghi rõ list dùng replace, append hay merge by key. Với dữ liệu có định danh, merge theo khóa thường dễ giải thích hơn nối theo vị trí.

### 5.4. Xóa một khóa hoặc kế thừa giá trị

Cần phân biệt:

- Không khai báo khóa: giữ giá trị từ lớp trước.
- Khai báo null: có thể xóa, đặt null hoặc gây lỗi tùy schema và merge engine.
- Chuỗi rỗng: là một giá trị chuỗi, không mặc nhiên có nghĩa xóa.
- Marker đặc biệt: một số công cụ có cú pháp riêng để xóa giá trị kế thừa.

Nếu không có quy ước rõ, một overlay có thể không thể xóa giá trị đã được khai báo ở lớp nền.

## 6. Schema và xác thực cấu hình

Cấu hình là dữ liệu đầu vào của ứng dụng, vì vậy cần được kiểm tra như dữ liệu API.

Một schema có thể quy định:

- Kiểu dữ liệu của mỗi khóa.
- Khóa bắt buộc và khóa tùy chọn.
- Giá trị mặc định.
- Miền giá trị hoặc enum.
- Giới hạn min/max.
- Cấu trúc lồng nhau.
- Quy tắc giữa nhiều trường.
- Chính sách đối với khóa không nhận diện.

Ví dụ schema khái niệm:

~~~text
server.port:
  type: integer
  required: true
  minimum: 1
  maximum: 65535

logging.level:
  type: enum
  values: [TRACE, DEBUG, INFO, WARN, ERROR]
  default: INFO

worker.replicas:
  type: integer
  minimum: 1
  maximum: 20
~~~

Nếu port là chuỗi "eighty" hoặc replicas là số âm, ứng dụng nên từ chối cấu hình trước khi bắt đầu phục vụ request.

### 6.1. Fail fast

Fail fast nghĩa là phát hiện cấu hình không hợp lệ sớm, thường trong giai đoạn load hoặc khởi động.

Ví dụ:

~~~text
Configuration validation failed:
- server.port must be between 1 and 65535
- database.host is required in production
- worker.replicas must be at least 1
~~~

Thông báo nên nêu tên khóa, giá trị hoặc nguồn lỗi khi an toàn, cùng quy tắc bị vi phạm. Không in password, token hoặc dữ liệu bí mật trong lỗi.

Một ứng dụng chạy với cấu hình sai có thể gây lỗi khó chẩn đoán hơn nhiều so với việc từ chối khởi động ngay.

### 6.2. Kiểm tra liên trường

Có những quy tắc không thể xác định chỉ bằng kiểu của từng trường.

Ví dụ:

- Nếu TLS bật thì certificateRef và privateKeyRef phải có.
- Nếu retryLimit lớn hơn 0 thì retryBackoff phải dương.
- Nếu database mode là managed thì endpoint phải được cung cấp bởi service discovery.
- Nếu môi trường là production thì debug endpoint phải tắt.
- Nếu worker replicas lớn hơn 1 thì storage phải hỗ trợ chia sẻ trạng thái theo thiết kế.

Đây là các invariant của cấu hình. Nên biểu diễn chúng bằng validator có tên và kiểm thử riêng.

### 6.3. Khóa không nhận diện

Nếu ứng dụng bỏ qua khóa lạ, lỗi chính tả có thể khiến một cấu hình quan trọng không có tác dụng:

~~~yaml
databse:
  poolSize: 24
~~~

Nếu khóa đúng là database, ứng dụng có thể âm thầm dùng mặc định. Trong nhiều hệ thống, nên từ chối khóa không nhận diện hoặc ít nhất cảnh báo rõ ràng. Một số hệ thống cần khả năng mở rộng schema thì có thể cho phép namespace mở có kiểm soát.

## 7. Giá trị mặc định và tính an toàn

Default giúp cấu hình ngắn gọn, nhưng default sai có thể gây hành vi không an toàn.

Một giá trị mặc định tốt cần:

- Hợp lý cho trường hợp phổ biến.
- Không vượt giới hạn tài nguyên.
- Không mở rộng quyền truy cập.
- Có thể giải thích và kiểm thử.
- Có phiên bản hoặc tài liệu khi thay đổi.

Không nên mặc định:

- Bật debug hoặc admin endpoint trong production.
- Cho phép truy cập từ mọi địa chỉ.
- Dùng credential mặc định.
- Tắt xác thực vì thiếu cấu hình.
- Retry vô hạn hoặc timeout vô hạn.
- Xóa dữ liệu khi thiếu một khóa cấu hình.

Với giá trị nhạy cảm hoặc bắt buộc, nên yêu cầu cấu hình tường minh và fail fast khi thiếu.

### 7.1. Phân biệt không khai báo và giá trị mặc định

Khi schema đặt default, cần xác định default được áp dụng ở đâu:

- Trong công cụ sinh cấu hình.
- Khi merge các lớp.
- Khi deserialize.
- Khi khởi động ứng dụng.
- Trong controller lúc reconcile.

Nếu các lớp áp dụng default ở những thời điểm khác nhau, kết quả có thể khác. Nên có một bước resolve cấu hình rõ ràng để xác định giá trị cuối trước khi dùng.

## 8. Secret và cấu hình không bí mật

Secret cần được quản lý riêng vì chúng có yêu cầu về bảo mật, quyền truy cập, xoay vòng và audit.

Một tệp cấu hình có thể chứa tham chiếu:

~~~yaml
database:
  username: order_service
  passwordSecretRef:
    provider: vault
    path: production/orders/database
    version: 12
~~~

Ứng dụng hoặc secret manager dùng danh tính được cấp quyền để lấy secret. Tệp cấu hình chỉ lưu định danh tham chiếu và phiên bản, không lưu giá trị bí mật.

### 8.1. Không đưa secret vào artifact hoặc log

Tránh:

- Commit password vào Git.
- Nhúng token vào Docker image.
- Ghi secret vào file log khi in toàn bộ cấu hình.
- Đưa secret vào command line có thể bị quan sát.
- Ghi secret vào exception hoặc telemetry.
- Đưa giá trị secret vào output của plan nếu không được bảo vệ.

Nên dùng secret manager hoặc cơ chế secret của nền tảng, phân quyền tối thiểu và audit việc truy cập.

### 8.2. Tham chiếu có phiên bản và xoay vòng

Nếu cấu hình chỉ tham chiếu alias luôn trỏ tới secret mới nhất, cùng một cấu hình có thể cho kết quả khác nhau ở hai lần triển khai.

Để tái lập, có thể tham chiếu phiên bản secret cụ thể hoặc ghi nhận version ID đã được phân giải. Khi xoay vòng, phát hành một phiên bản cấu hình mới có tham chiếu mới và kiểm tra khả năng tương thích.

Có trường hợp cần tự động lấy latest để bảo đảm bảo mật hoặc xoay vòng nhanh. Khi đó cần ghi nhận phiên bản thực tế được dùng trong deployment record mà không ghi giá trị bí mật.

### 8.3. Quyền truy cập secret

Secret nên được cấp cho đúng workload hoặc identity cần sử dụng. Không nên dùng một credential quản trị chung cho mọi môi trường.

Tách quyền theo môi trường giúp giảm phạm vi ảnh hưởng nếu một credential bị lộ và ngăn staging truy cập nhầm dữ liệu production.

## 9. Biến môi trường và cấu hình runtime

Biến môi trường là một cách truyền cấu hình phổ biến cho process:

~~~text
APP_ENV=production
SERVER_PORT=8080
LOGGING_LEVEL=WARN
DATABASE_HOST=db-prod.internal
~~~

Ứng dụng đọc biến môi trường và chuyển thành kiểu dữ liệu tương ứng. Ví dụ SERVER_PORT cần được parse thành integer và kiểm tra miền giá trị.

### 9.1. Ưu điểm

- Tách cấu hình khỏi mã nguồn và image.
- Dễ truyền qua container runtime hoặc nền tảng triển khai.
- Phù hợp với các giá trị đơn giản.
- Có thể tích hợp với secret injection của nền tảng.

### 9.2. Hạn chế

- Không có schema thống nhất nếu ứng dụng không tự xây dựng.
- Tên biến dài và dễ sai chính tả.
- Cấu trúc lồng nhau có thể khó biểu diễn.
- Nguồn và thứ tự ưu tiên có thể không rõ.
- Một số môi trường có thể lộ giá trị qua process inspection hoặc diagnostic dump.

Nên coi biến môi trường là một nguồn cấu hình có hợp đồng rõ, không phải nơi chứa mọi loại dữ liệu bất kể cấu trúc hoặc mức độ nhạy cảm.

### 9.3. Cấu hình lúc khởi động và cấu hình động

Cấu hình lúc khởi động thường được đọc khi process bắt đầu. Thay đổi nguồn cấu hình không nhất thiết làm ứng dụng tự cập nhật.

Cấu hình động có thể được refresh trong lúc chạy, ví dụ:

- Feature flag.
- Ngưỡng giới hạn.
- Danh sách chặn.
- Tỷ lệ sampling.
- Chính sách định tuyến.

Cấu hình động cần quy định:

- Cách phát hiện thay đổi.
- Cách xác thực phiên bản mới.
- Thời điểm áp dụng.
- Cách xử lý nếu refresh thất bại.
- Có cần cập nhật nguyên tử toàn bộ snapshot hay không.
- Cách rollback về phiên bản trước.

Không phải mọi cấu hình đều nên thay đổi nóng. Những giá trị ảnh hưởng đến schema, connection pool hoặc bảo mật có thể cần restart hoặc quy trình chuyển đổi riêng.

## 10. Tái lập hành vi triển khai

Một lần triển khai có thể được tái lập khi ta có đủ thông tin để tạo lại cùng một trạng thái hoặc ít nhất cùng hành vi theo hợp đồng đã xác định.

Chỉ lưu mã nguồn là chưa đủ. Hành vi còn phụ thuộc vào:

- Artifact hoặc image được triển khai.
- Phiên bản cấu hình đã resolve.
- Phiên bản dependency và provider.
- Tham số triển khai.
- Secret version hoặc danh tính tham chiếu đã phân giải.
- Dữ liệu và trạng thái bên ngoài.
- Feature flag.
- Runtime, platform và vùng triển khai.
- Thời điểm hoặc nguồn dữ liệu động nếu có ảnh hưởng.

### 10.1. Build once, promote the same artifact

Một thực hành phổ biến:

1. Build artifact một lần.
2. Gắn version hoặc digest bất biến.
3. Kiểm thử artifact đó.
4. Đưa cùng artifact qua staging và production.
5. Cung cấp cấu hình riêng theo môi trường.
6. Ghi nhận cấu hình đã resolve và kết quả triển khai.

Ví dụ, cùng một image digest được triển khai ở hai môi trường:

~~~text
Image: registry.example/order-service@sha256:abc123...

Staging:
  config revision: cfg-staging-42

Production:
  config revision: cfg-production-17
~~~

Image giống nhau, cấu hình khác nhau có chủ đích. Điều này giúp xác định một lỗi chỉ xuất hiện ở production có thể đến từ cấu hình, dữ liệu hoặc dịch vụ phụ thuộc.

### 10.2. Ghi nhận deployment manifest

Một bản ghi triển khai có thể lưu:

~~~yaml
deployment:
  application: order-service
  artifactDigest: sha256:abc123
  configRevision: cfg-production-17
  environment: production
  platformVersion: 1.30
  providerLockRevision: providers-8
  featureFlagRevision: flags-203
  secretReferences:
    databasePasswordVersion: "12"
~~~

Không ghi giá trị secret vào manifest. Bản ghi cần đủ thông tin để truy tìm phiên bản đã dùng và tái tạo cấu hình khi được phép.

### 10.3. Tính bất biến của artifact

Nếu một image tag như latest có thể trỏ sang nội dung khác, deployment record chỉ ghi tag sẽ không đủ tái lập.

Nên dùng digest hoặc version bất biến, đồng thời kiểm soát quyền ghi đè artifact. Một release đã được kiểm thử cần tham chiếu đúng nội dung đã kiểm thử.

## 11. Cấu hình và drift giữa các môi trường

Drift có thể xuất hiện khi cấu hình thực tế khác cấu hình đã khai báo hoặc khác phiên bản đã được phê duyệt.

Ví dụ:

- Một biến môi trường production bị sửa thủ công.
- Một replica count thay đổi trực tiếp trên cluster.
- Một feature flag được bật ngoài quy trình release.
- Secret alias trỏ sang phiên bản khác.
- Một tham số database được điều chỉnh trực tiếp trên console.

Desired-state controller hoặc công cụ triển khai có thể phát hiện khác biệt và đưa trạng thái về cấu hình mong muốn theo chính sách.

### 11.1. Drift không phải lúc nào cũng cần tự động ghi đè

Một thay đổi thủ công có thể là xử lý sự cố tạm thời. Nếu controller lập tức ghi đè, sự cố có thể nghiêm trọng hơn.

Cần quy định:

- Thành phần nào là nguồn chân lý cho từng trường.
- Thay đổi nào được phép thực hiện khẩn cấp.
- Khi nào cần adopt thay đổi vào cấu hình khai báo.
- Khi nào cần revert về trạng thái chuẩn.
- Ai phê duyệt và audit thay đổi.

### 11.2. So sánh cấu hình đã resolve

Khi so sánh hai môi trường, hãy so sánh cấu hình sau khi áp dụng tất cả lớp và default. Chỉ so sánh tệp nền có thể bỏ sót khác biệt do biến môi trường, secret reference hoặc runtime override.

Báo cáo diff nên phân loại:

- Khác biệt được mong đợi theo môi trường.
- Khác biệt chưa được giải thích.
- Khác biệt nhạy cảm hoặc ảnh hưởng bảo mật.
- Giá trị động không thể so sánh trực tiếp.

Không hiển thị secret trong diff. Chỉ so sánh định danh hoặc version reference khi được phép.

## 12. Cấu hình có phiên bản và quản lý thay đổi

Cấu hình cũng là một phần của release. Thay đổi một giá trị có thể làm thay đổi tải, bảo mật, hành vi retry hoặc chi phí.

Nên quản lý cấu hình có version hoặc revision:

~~~text
cfg-production-16
cfg-production-17
cfg-production-18
~~~

Mỗi revision cần có:

- Nội dung hoặc checksum cấu hình đã resolve, loại trừ secret value.
- Nguồn cấu hình và thứ tự merge.
- Người hoặc pipeline tạo thay đổi.
- Thời điểm và lý do.
- Kết quả validation.
- Artifact tương thích.
- Kết quả triển khai và rollback nếu có.

### 12.1. Thay đổi cấu hình có thể là breaking change

Ví dụ đổi tên khóa:

~~~yaml
database:
  poolSize: 20
~~~

thành:

~~~yaml
database:
  maxConnections: 20
~~~

Nếu ứng dụng cũ vẫn đọc poolSize, việc triển khai cấu hình mới trước khi cập nhật ứng dụng có thể làm ứng dụng dùng default hoặc khởi động thất bại.

Một quy trình chuyển đổi an toàn có thể là:

1. Phát hành ứng dụng hỗ trợ cả khóa cũ và mới.
2. Chuyển cấu hình sang khóa mới.
3. Xác minh mọi môi trường đã dùng khóa mới.
4. Loại bỏ hỗ trợ khóa cũ ở một release sau.

Cấu hình có schema và version giúp phát hiện thay đổi không tương thích trước khi triển khai.

### 12.2. Rollback cấu hình

Rollback có thể khôi phục revision trước, nhưng cần kiểm tra:

- Artifact hiện tại có tương thích với cấu hình cũ không?
- Secret version cũ còn tồn tại và được phép dùng không?
- Database migration có thể quay lui không?
- Feature flag có phụ thuộc trạng thái dữ liệu đã thay đổi không?
- Có tác dụng phụ bên ngoài đã xảy ra không thể hoàn tác không?

Rollback cấu hình không tự động đảo ngược mọi thay đổi dữ liệu hoặc side effect.

## 13. Triển khai an toàn qua các môi trường

Một quy trình promotion có thể dùng cùng artifact nhưng thay đổi cấu hình theo từng môi trường:

~~~text
Build artifact
      |
      v
Validate base configuration
      |
      v
Deploy to development
      |
      v
Run automated tests
      |
      v
Promote same artifact to staging
      |
      v
Validate production configuration
      |
      v
Approval / release policy
      |
      v
Deploy to production
      |
      v
Observe health and behavior
~~~

Mỗi bước nên xác minh:

- Schema cấu hình hợp lệ.
- Secret reference có thể phân giải bằng identity tương ứng.
- Artifact digest đúng với bản đã kiểm thử.
- Tài nguyên và dependency cần thiết đã sẵn sàng.
- Thay đổi cấu hình có nằm trong phạm vi được phê duyệt.
- Health check và chỉ số sau triển khai đạt ngưỡng.

### 13.1. Canary và gradual rollout

Với thay đổi có rủi ro, có thể áp dụng dần:

- Triển khai cho một phần nhỏ instance.
- Theo dõi lỗi, latency, saturation và business metric.
- Mở rộng nếu kết quả tốt.
- Dừng hoặc rollback nếu vượt ngưỡng.

Đối với cấu hình động, cần xác định cách các instance nhận cùng revision. Nếu một phần instance dùng cấu hình mới và phần còn lại dùng cấu hình cũ, hành vi toàn hệ thống có thể không nhất quán.

### 13.2. Cấu hình tương thích ngược

Khi triển khai theo từng bước, ứng dụng cũ và mới có thể cùng tồn tại. Cấu hình cần tương thích với cả hai phiên bản trong khoảng chuyển tiếp.

Có thể dùng:

- Schema version.
- Khóa mới với default tương thích.
- Dual-read trong giai đoạn chuyển đổi.
- Feature flag có thời hạn.
- Migration theo hai pha.

Không nên giữ nhiều khóa cũ vô thời hạn. Mỗi cơ chế tương thích cần có kế hoạch kết thúc.

## 14. Kiểm thử cấu hình để bảo đảm tái lập

Kiểm thử cấu hình cần xác minh cả dữ liệu đầu vào lẫn hành vi sau khi resolve.

### 14.1. Schema validation test

Kiểm tra:

- Thiếu khóa bắt buộc.
- Sai kiểu dữ liệu.
- Giá trị ngoài miền.
- Enum không hợp lệ.
- Khóa không nhận diện.
- Cấu trúc lồng nhau sai.
- Secret reference thiếu hoặc sai định dạng.

### 14.2. Merge precedence test

Tạo cấu hình nền và các lớp override có giá trị khác nhau. Xác nhận kết quả cuối đúng thứ tự ưu tiên.

Ví dụ:

| Nguồn | logging.level | worker.replicas |
|---|---|---:|
| Default | INFO | 1 |
| Base | DEBUG | 2 |
| Staging overlay | WARN | 3 |
| Deployment override | ERROR | Không khai báo |
| Kết quả | ERROR | 3 |

Kiểm thử riêng map, list, null, chuỗi rỗng và thao tác xóa khóa.

### 14.3. Golden configuration test

Với một bộ đầu vào đã xác định, lưu kết quả cấu hình đã resolve làm fixture kỳ vọng. Khi thay thư viện merge hoặc schema, so sánh kết quả mới với fixture.

Nếu kết quả thay đổi, cần xác định đó là thay đổi có chủ đích hay regression.

Không đưa secret value vào golden file. Có thể thay bằng placeholder ổn định hoặc secret reference giả lập.

### 14.4. Environment parity test

So sánh các môi trường để phát hiện khác biệt ngoài danh sách cho phép:

- Cùng artifact digest khi promotion.
- Cùng schema version.
- Cùng phiên bản dependency quan trọng.
- Endpoint và resource ID khác theo môi trường như dự kiến.
- Chính sách bảo mật không bị nới lỏng ngoài ý muốn.
- Feature flag có revision và phạm vi rõ.

Parity không có nghĩa mọi giá trị phải giống nhau. Nó có nghĩa các khác biệt phải được giải thích và kiểm soát.

### 14.5. Reproduction test

Lấy deployment record của một release đã chạy, dựng lại cấu hình từ cùng revision, artifact và dependency lock. So sánh:

- Cấu hình đã resolve.
- Phiên bản secret reference.
- Phiên bản provider/runtime.
- Giá trị tham số triển khai.
- Trạng thái và hành vi được quan sát trong môi trường thử nghiệm.

Nếu không thể tái tạo, hãy xác định đầu vào nào còn mutable hoặc chưa được ghi nhận.

## 15. Những hiểu lầm thường gặp

**“Tách file theo môi trường là đủ để cấu hình an toàn.”** Không đủ. Cần schema, quy tắc merge, quyền truy cập, secret management và kiểm thử.

**“Cùng mã nguồn nghĩa là cùng hành vi.”** Không đúng. Cấu hình, dependency, secret, feature flag và môi trường có thể làm hành vi khác nhau.

**“Thứ tự nạp tệp là quy tắc merge hiển nhiên.”** Không đúng. Cần định nghĩa precedence và semantics của map/list/null.

**“Biến môi trường không cần xác thực.”** Không đúng. Chúng vẫn là đầu vào có thể sai kiểu, thiếu hoặc vượt giới hạn.

**“Secret chỉ cần không commit vào Git.”** Chưa đủ. Secret còn cần phân quyền, xoay vòng, audit và tránh rò rỉ qua log hoặc diagnostic dump.

**“Tag latest đủ để tái lập deployment.”** Không bảo đảm. Tag có thể trỏ tới artifact khác; digest hoặc version bất biến đáng tin cậy hơn.

**“Rollback cấu hình sẽ đưa hệ thống về trạng thái cũ hoàn toàn.”** Không đúng. Database migration, dữ liệu và tác dụng phụ bên ngoài có thể không thể đảo ngược.

**“Mọi khác biệt giữa staging và production đều là lỗi.”** Không đúng. Endpoint, quota và secret thường phải khác. Cần phân biệt khác biệt có chủ đích với drift ngoài chính sách.

**“Cấu hình động luôn tốt hơn cấu hình lúc khởi động.”** Không đúng. Refresh động cần quản lý version, tính nhất quán, lỗi cập nhật và rollback.

**“Cấu hình hợp lệ theo schema nghĩa là triển khai chắc chắn thành công.”** Không đúng. Schema chỉ kiểm tra cấu trúc và các điều kiện đã mã hóa; provider, quyền, dependency và readiness vẫn có thể lỗi.

## 16. Quy trình thiết kế cấu hình có thể tái lập

Khi xây dựng hoặc thay đổi cấu hình cho một ứng dụng, hãy làm theo trình tự:

1. **Phân loại dữ liệu**: default, cấu hình môi trường, secret và dữ liệu runtime.
2. **Định nghĩa schema**: kiểu, required, default, miền giá trị và invariant liên trường.
3. **Định nghĩa lớp cấu hình**: base, environment overlay và deployment override.
4. **Công bố precedence**: xác định nguồn nào thắng khi cùng ghi một khóa.
5. **Công bố merge semantics**: map, list, null, empty và xóa khóa.
6. **Tách secret**: dùng secret manager, identity tối thiểu và version reference.
7. **Resolve và validate**: tạo snapshot cấu hình có thể kiểm tra trước khi triển khai.
8. **Build artifact bất biến**: dùng digest hoặc version không bị ghi đè.
9. **Ghi deployment record**: artifact, config revision, dependency, platform và secret reference.
10. **Promotion cùng artifact**: thay cấu hình theo môi trường có kiểm soát.
11. **Quan sát drift và health**: so sánh trạng thái thực tế với mong muốn, theo dõi rollout.
12. **Kiểm thử rollback và tái lập**: xác minh có thể dựng lại đầu vào và hiểu rõ giới hạn của việc hoàn tác.

## Kết luận

Cấu hình theo môi trường cho phép cùng một ứng dụng hoạt động trong development, test, staging và production với các giá trị phù hợp. Để kết quả có thể dự đoán, cấu hình cần có schema, default an toàn, quy tắc precedence và merge rõ ràng, cùng cơ chế quản lý secret riêng.

Tái lập hành vi triển khai đòi hỏi ghi nhận nhiều hơn mã nguồn: cần artifact bất biến, cấu hình đã resolve, dependency, platform, feature flag và phiên bản tham chiếu secret. Khi các đầu vào được quản lý và xác thực, cùng một release có thể được promotion qua môi trường với khác biệt có chủ đích, dễ so sánh và dễ điều tra.

Hãy coi cấu hình là một phần có phiên bản của release. Xác thực trước khi chạy, kiểm thử quy tắc hợp nhất, quan sát drift, quản lý thay đổi và ghi lại deployment manifest. Nhờ vậy, mô tả khai báo trở thành hợp đồng rõ ràng giữa mã ứng dụng, nền tảng triển khai và môi trường vận hành.
