# Xác minh dependency và dịch vụ phụ trợ đã sẵn sàng

Một ứng dụng có thể khởi động thành công nhưng vẫn chưa đủ điều kiện để kiểm thử. API chính có thể trả về HTTP 200 trong khi cơ sở dữ liệu chưa nhận kết nối, hàng đợi chưa hoạt động, dịch vụ định danh không cấp token hoặc kho lưu trữ tệp không ghi được dữ liệu. Nếu bắt đầu chạy test trong trạng thái đó, nhóm dễ nhận được hàng loạt lỗi dây chuyền và nhầm sự cố môi trường thành defect của sản phẩm.

Xác minh dependency và dịch vụ phụ trợ là bước kiểm tra có chủ đích để chứng minh những thành phần mà phạm vi kiểm thử cần dùng đang hoạt động đúng mức cần thiết. Công việc này bao gồm lập danh sách phụ thuộc, xác định điều kiện sẵn sàng, kiểm tra kết nối và hợp đồng, xác minh dữ liệu cùng quyền truy cập, quan sát khả năng xử lý yêu cầu, rồi lưu bằng chứng cho quyết định bắt đầu hoặc tạm dừng đợt kiểm thử.

Trong module vận hành kiểm thử, kết quả xác minh dependency là một phần của readiness gate. Nó giúp bảo đảm môi trường, dữ liệu và cấu hình đã sẵn sàng trước khi thực thi; đồng thời cung cấp thông tin để phân loại thất bại, điều tra flaky test và duy trì pipeline CI/CD có thể tái lập.

## 1. Dependency là gì trong một môi trường kiểm thử?

Dependency là thành phần mà ứng dụng hoặc kịch bản kiểm thử cần tương tác để hoàn thành một hành vi. Dependency có thể nằm trong cùng hệ thống, được triển khai riêng, do nền tảng cung cấp hoặc thuộc một nhà cung cấp bên ngoài.

Các nhóm thường gặp gồm:

| Nhóm | Ví dụ | Điều cần xác minh |
|---|---|---|
| Lưu trữ dữ liệu | PostgreSQL, MySQL, MongoDB | Kết nối, xác thực, schema, migration, quyền đọc/ghi và dữ liệu nền |
| Bộ nhớ đệm | Redis, Memcached | Kết nối, xác thực, namespace, TTL và khả năng đọc/ghi |
| Nhắn tin và xử lý nền | Kafka, RabbitMQ, SQS, worker | Broker, topic/queue, quyền publish/consume, consumer và xử lý message |
| Định danh và truy cập | OAuth/OIDC provider, LDAP, identity service | Khả năng cấp token, discovery/JWKS, client, role và thời hạn token |
| Dịch vụ nội bộ | Pricing, inventory, notification, search | Endpoint, hợp đồng API, phiên bản, trạng thái và dữ liệu phụ thuộc |
| Dịch vụ bên ngoài | Payment gateway, SMS, email, bản đồ | Sandbox hoặc mock, credential, quota, callback và giới hạn môi trường |
| Lưu trữ tệp | S3-compatible object storage, file server | Bucket/container, quyền, dung lượng, thao tác upload/download và cleanup |
| Nền tảng hạ tầng | DNS, ingress, service discovery, secrets manager | Phân giải tên, định tuyến, TLS, phân phối cấu hình và bí mật |
| Quan sát hệ thống | Logging, metrics, tracing | Khả năng gửi và truy vấn log, metric, trace để điều tra kết quả |

Không phải mọi thành phần trong danh sách đều cần kiểm tra cho mọi đợt chạy. Phạm vi phải dựa trên luồng nghiệp vụ, test suite và môi trường thực tế. Ví dụ, một đợt kiểm thử API tính giá có thể cần database, pricing service và cache, nhưng không cần email provider. Nếu nhóm kiểm thử luồng đăng ký tài khoản, identity provider và dịch vụ gửi email có thể trở thành phụ thuộc quan trọng.

### 1.1. Phân biệt dependency bắt buộc và tùy chọn

Hãy phân loại từng dependency theo vai trò đối với phạm vi kiểm thử:

- **Bắt buộc (required):** thiếu thành phần này thì hành vi đang kiểm thử không thể hoàn thành hoặc kết quả không có ý nghĩa. Ví dụ: database cần thiết để lưu đơn hàng.
- **Có điều kiện (conditional):** chỉ cần khi chạy một nhóm test hoặc bật một tính năng cụ thể. Ví dụ: object storage chỉ cần cho test upload tài liệu.
- **Tùy chọn (optional):** có thể không có mà luồng chính vẫn hoạt động theo thiết kế. Ví dụ: dịch vụ gửi email có thể được thay bằng stub khi chỉ kiểm tra tính toán đơn hàng.
- **Được thay thế (substituted):** dependency thật được thay bằng mock, stub, fake hoặc simulator có kiểm soát. Việc thay thế phải được ghi trong phạm vi để người đọc hiểu test đã xác minh điều gì.

Phân loại này giúp quyết định mức độ nghiêm ngặt của readiness gate. Không nên chặn toàn bộ bộ test chỉ vì một dịch vụ tùy chọn không hoạt động. Ngược lại, không nên bỏ qua một dependency bắt buộc rồi tiếp tục chạy các test phụ thuộc vào nó.

## 2. Lập bản đồ dependency và luồng phụ thuộc

Trước khi kiểm tra trạng thái, cần biết thành phần nào gọi thành phần nào và test nào sử dụng chúng. Danh sách tên dịch vụ đơn lẻ thường không đủ vì một dependency có thể chỉ được dùng trong một nhánh nghiệp vụ hoặc một tác vụ nền.

### 2.1. Thu thập nguồn thông tin

Có thể xây dựng bản đồ dependency từ:

- Sơ đồ kiến trúc, tài liệu triển khai và cấu hình môi trường.
- Service manifest, deployment manifest, Helm values hoặc cấu hình container.
- API client, connection string, queue/topic name và feature flag trong cấu hình ứng dụng.
- Log, distributed trace và service map của môi trường tích hợp.
- Test case, fixture, setup hook và pipeline job.
- Trao đổi với người sở hữu dịch vụ khi tài liệu chưa phản ánh trạng thái hiện tại.

Không đưa giá trị bí mật như mật khẩu, token hoặc private key vào bản đồ. Chỉ ghi tên tham chiếu đến secret, hệ thống quản lý secret và phiên bản cấu hình nếu cần truy vết.

### 2.2. Mô tả dependency theo luồng nghiệp vụ

Với mỗi luồng kiểm thử, hãy ghi thành phần gọi, thành phần được gọi, giao thức, điều kiện cần và cách quan sát. Ví dụ một luồng tạo đơn hàng có thể như sau:

```mermaid
flowchart TD
    T[Test runner] --> A[Order API]
    A --> I[Identity provider]
    A --> D[(Order database)]
    A --> P[Pricing service]
    A --> C[(Cache)]
    A --> Q[Message broker]
    Q --> W[Order worker]
    W --> S[(Object storage)]
    W --> N[Notification service]
```

Sơ đồ này cho thấy một test tạo đơn đồng bộ có thể phụ thuộc vào identity, pricing, database và cache. Nếu test xác minh việc phát sự kiện sau khi tạo đơn, broker và worker cũng trở thành một phần của đường đi cần kiểm tra. Nếu test chỉ kiểm tra phản hồi API trước khi worker xử lý, có thể xác minh broker đã nhận message mà không cần đợi toàn bộ tác vụ notification hoàn tất.

Đối với mỗi dependency, ghi các trường sau:

| Trường | Ý nghĩa |
|---|---|
| Tên và chủ sở hữu | Tên logic của dịch vụ, nhóm chịu trách nhiệm |
| Vai trò | Dependency phục vụ bước nghiệp vụ hoặc nhóm test nào |
| Mức bắt buộc | Required, conditional, optional hoặc substituted |
| Định danh phiên bản | Build, image tag, API version hoặc cấu hình đang dùng |
| Điểm kết nối | DNS name, endpoint, port, topic, queue, bucket hoặc database name; không chứa secret |
| Giao thức và bảo mật | HTTP/gRPC, TLS, cơ chế xác thực và danh tính client |
| Điều kiện readiness | Các phép kiểm tra chứng minh thành phần sẵn sàng |
| Dữ liệu ban đầu | Schema, seed, topic, bucket hoặc fixture cần có |
| Cách quan sát | Health endpoint, log, metric, trace hoặc lệnh kiểm tra |
| Cách thay thế | Mock/stub/simulator nếu được phép và giới hạn của cách thay thế |

### 2.3. Xác định chuỗi phụ thuộc và điểm nghẽn

Dependency thường có quan hệ bắc cầu. Ví dụ, Order API gọi Pricing service, còn Pricing service cần database riêng và cache. Chỉ kiểm tra endpoint của Pricing service có thể chưa đủ nếu endpoint đó chỉ xác nhận tiến trình đang chạy.

Với mỗi đường đi quan trọng, xác định:

1. Thành phần đầu vào mà test runner trực tiếp gọi.
2. Các dependency đồng bộ cần phản hồi trước khi API hoàn tất.
3. Các dependency bất đồng bộ nhận message hoặc event sau phản hồi.
4. Các thành phần nền như DNS, secrets, chứng thư TLS và network policy hỗ trợ kết nối.
5. Thành phần quan sát cần thiết để chứng minh kết quả.

Ưu tiên kiểm tra các điểm mà một lỗi có thể ảnh hưởng nhiều nhóm test. Một broker dùng chung cho nhiều service, chẳng hạn, có thể là điểm nghẽn rộng hơn một simulator chỉ phục vụ một test case.

## 3. Hiểu đúng trạng thái health và readiness

Các endpoint health thường có ý nghĩa khác nhau. Dùng sai loại kiểm tra có thể khiến pipeline bắt đầu quá sớm hoặc liên tục khởi động lại một dịch vụ vẫn có thể phục hồi.

| Loại kiểm tra | Câu hỏi | Cách sử dụng |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động ban đầu chưa? | Tránh đánh giá liveness/readiness quá sớm khi ứng dụng còn khởi tạo |
| Liveness | Tiến trình còn sống và có khả năng tiếp tục chạy không? | Phát hiện tiến trình bị treo hoặc không thể phục hồi nội bộ |
| Readiness | Thành phần có thể nhận và xử lý loại yêu cầu cần thiết lúc này không? | Quyết định có đưa thành phần vào luồng phục vụ hoặc bắt đầu test phụ thuộc hay không |
| Dependency probe | Một dependency cụ thể có đáp ứng điều kiện mà test cần không? | Xác minh kết nối, quyền, hợp đồng và khả năng thao tác thực tế |

Liveness không đồng nghĩa với readiness. Một tiến trình có thể còn sống nhưng database đang mất kết nối. Nếu liveness probe kiểm tra tất cả dependency bên ngoài và thất bại mỗi khi một dịch vụ tạm thời chậm, nền tảng có thể liên tục khởi động lại ứng dụng, làm sự cố lan rộng. Liveness nên tập trung vào khả năng sống của tiến trình; readiness mới phản ánh khả năng nhận công việc trong điều kiện hiện tại.

Tương tự, một endpoint `/health` trả về 200 chưa chắc chứng minh được mọi dependency cần thiết. Cần biết endpoint đó kiểm tra điều gì, có truy cập thực tế đến dependency hay chỉ trả trạng thái tĩnh. Hãy đọc hợp đồng health check và bổ sung phép kiểm tra phù hợp ở lớp test harness hoặc readiness job khi cần.

### 3.1. Tránh kiểm tra quá nông hoặc quá sâu

Một probe quá nông có thể chỉ xác nhận TCP port đang mở, trong khi xác thực hoặc quyền truy cập vẫn sai. Một probe quá sâu có thể tạo ghi dữ liệu thật, tiêu tốn quota, phát email hoặc gây tác dụng phụ ngoài dự kiến.

Chọn phép kiểm tra theo mức độ cần thiết:

- **Network/connectivity:** DNS phân giải đúng, port có thể truy cập, TLS handshake hợp lệ.
- **Authentication:** thông tin xác thực được chấp nhận và token còn hiệu lực.
- **Authorization:** danh tính test có đúng quyền cần thiết trên resource cụ thể.
- **Protocol/contract:** endpoint, phiên bản API, schema request/response và mã trạng thái phù hợp.
- **Operation:** thao tác đại diện như đọc bản ghi kiểm tra, publish vào queue thử nghiệm hoặc ghi/xóa object trong namespace riêng.
- **Business readiness:** điều kiện nghiệp vụ cần cho test đã được đáp ứng, chẳng hạn sản phẩm có tồn kho hoặc tài khoản ở trạng thái cho phép giao dịch.

Không phải dependency nào cũng cần kiểm tra tới mức business operation. Một phép ghi thử chỉ nên được dùng khi có thể cô lập dữ liệu và cleanup an toàn. Nếu không, hãy xác minh quyền bằng một thao tác đọc hoặc kiểm tra cấu hình có phạm vi giới hạn.

## 4. Xác minh từng nhóm dependency

### 4.1. Cơ sở dữ liệu

Một database được coi là sẵn sàng cho một nhóm test khi ứng dụng có thể kết nối bằng đúng danh tính, truy cập đúng database/schema, sử dụng đúng phiên bản cấu trúc và thực hiện các thao tác mà test cần.

Các điểm cần kiểm tra:

- Hostname, port, database name và TLS configuration khớp với môi trường.
- DNS và network route từ nơi chạy test đến database hoạt động.
- Credential còn hiệu lực; role có quyền tối thiểu cần thiết.
- Migration đã hoàn tất và schema version phù hợp với build ứng dụng.
- Connection pool còn khả năng cấp kết nối; không vượt giới hạn connection.
- Seed data, fixture và trạng thái ban đầu đã sẵn sàng.
- Transaction, lock hoặc dữ liệu tồn đọng từ lần chạy trước không làm sai kết quả.

Một truy vấn `SELECT 1` chỉ chứng minh kết nối và truy vấn cơ bản hoạt động. Nó không chứng minh ứng dụng có quyền ghi bảng cần thiết, migration đã đúng hoặc dữ liệu nghiệp vụ đã được nạp. Với test cần ghi, hãy xác minh quyền và thao tác trong schema hoặc namespace riêng. Không chạy lệnh phá hủy dữ liệu để thử quyền.

### 4.2. Cache

Với cache, kiểm tra kết nối, xác thực, namespace và thao tác cần dùng. Nếu test phụ thuộc vào cache hit, hãy chuẩn bị cache theo cách có thể tái lập. Nếu test cần xác minh cache miss hoặc invalidation, trạng thái cache phải được reset có kiểm soát.

Ghi nhận TTL, eviction policy và cách xóa key của test. Tránh dùng key chung giữa nhiều worker hoặc xóa toàn bộ cache của môi trường dùng chung. Một lệnh ping thành công chỉ chứng minh cache server phản hồi; không chứng minh ứng dụng đang trỏ đúng database index, namespace hoặc cấu hình serialization.

### 4.3. Message broker và worker

Với broker, cần xác minh:

- Broker endpoint và cluster đang dùng đúng môi trường.
- Topic, queue, exchange hoặc subscription đã tồn tại theo cấu hình.
- Client có quyền publish, consume và truy cập đúng resource.
- Consumer/worker đã đăng ký hoặc có khả năng nhận message.
- Retention, dead-letter queue, retry policy và consumer group phù hợp với test.
- Message có thể được tương quan với Run ID hoặc correlation ID.

Một broker trả lời health check không chứng minh consumer đang hoạt động. Nếu test cần xử lý bất đồng bộ, hãy xác minh cả đường đi từ publish đến consumer bằng một message kiểm tra có định danh riêng, hoặc dùng cơ chế quan sát trạng thái offset/queue phù hợp. Message kiểm tra phải được đánh dấu và dọn dẹp để không bị xử lý như nghiệp vụ thật.

Với hệ thống event-driven, cần xác định điều kiện hoàn tất. API có thể trả thành công sau khi enqueue, trong khi worker chỉ xử lý sau đó. Test nên chờ theo điều kiện có thể quan sát như trạng thái event hoặc kết quả nghiệp vụ, có timeout rõ ràng; tránh sleep cố định rồi giả định tác vụ đã xong.

### 4.4. Dịch vụ định danh và dịch vụ nội bộ

Đối với identity provider, kiểm tra discovery endpoint, khả năng cấp token cho client test, audience/issuer, thời hạn token, role và scope. Token có thể được cấp thành công nhưng vẫn bị API từ chối nếu audience, issuer hoặc quyền không khớp. Không lưu token thô trong log hoặc artifact.

Đối với dịch vụ nội bộ, xác minh endpoint, phiên bản hợp đồng, schema và các mã phản hồi quan trọng. Kiểm tra tương thích giữa phiên bản client và server. Nếu service dùng circuit breaker, cần xác định trạng thái ban đầu và cách reset giữa các lần chạy để trạng thái mở từ lần trước không làm test mới thất bại.

Một endpoint status đơn giản có thể xác nhận service đã khởi động. Với test tích hợp, nên có ít nhất một phép gọi nhẹ qua đúng API mà ứng dụng sẽ sử dụng, bằng danh tính và cấu hình tương ứng.

### 4.5. Dịch vụ bên ngoài và simulator

Khi kiểm thử tích hợp với nhà cung cấp bên ngoài, ưu tiên sandbox hoặc simulator do dự án kiểm soát. Xác minh endpoint sandbox, credential, quota, giới hạn tốc độ, callback URL và quy tắc dữ liệu thử nghiệm. Không để test tự động gọi môi trường production hoặc tạo giao dịch có hậu quả thật.

Nếu dùng mock hoặc stub, ghi rõ hành vi được mô phỏng: phản hồi thành công, từ chối, timeout, lỗi mạng, phản hồi chậm hay callback bất đồng bộ. Mock chỉ chứng minh ứng dụng xử lý phản hồi mô phỏng như thế nào; nó không chứng minh tích hợp thật với nhà cung cấp đang hoạt động. Những kiểm tra hợp đồng hoặc sandbox cần được bố trí riêng theo phạm vi.

### 4.6. Object storage và dịch vụ tệp

Kiểm tra bucket/container, region hoặc endpoint, quyền upload/download/delete, mã hóa và giới hạn kích thước. Nếu test chỉ cần đọc file mẫu, xác minh file và metadata đã có sẵn. Nếu test upload, dùng tên object có namespace theo Run ID để tránh ghi đè dữ liệu của nhóm khác.

Sau khi kiểm tra ghi/đọc, cleanup đúng object đã tạo. Không xóa bucket hoặc thư mục dùng chung. Nếu hệ thống sử dụng URL ký sẵn, cần kiểm tra thời hạn hiệu lực và quyền truy cập theo đúng danh tính của test.

### 4.7. DNS, network, TLS và secrets

Đây là các dependency nền tảng thường bị bỏ sót vì chúng không xuất hiện như một service trong sơ đồ nghiệp vụ.

- DNS phải phân giải đúng hostname trong namespace của runner và trong container/pod của ứng dụng.
- Network policy, firewall, route và proxy phải cho phép đúng luồng kết nối cần thiết.
- TLS certificate phải còn hiệu lực, đúng hostname và có chuỗi tin cậy phù hợp.
- Secrets manager phải cung cấp đúng secret version cho workload; quyền đọc secret cần đúng phạm vi.
- Đồng hồ hệ thống phải đủ đồng bộ nếu test phụ thuộc vào token expiry, chữ ký, timestamp hoặc cửa sổ thời gian.

Không khắc phục lỗi TLS bằng cách tắt kiểm tra chứng thư trên diện rộng. Hãy xác minh CA, hostname, certificate chain và cấu hình trust store trong môi trường kiểm thử.

## 5. Thiết kế readiness check có thể lặp lại

Một readiness check tốt cần có đầu vào xác định, kết quả rõ ràng, thời gian chờ giới hạn và khả năng lưu bằng chứng. Nó phải có thể chạy lại mà không tạo dữ liệu rác hoặc thay đổi trạng thái dùng chung ngoài dự kiến.

### 5.1. Xây dựng ma trận kiểm tra

Ma trận dưới đây là mẫu để điều chỉnh theo dependency thực tế:

| Dependency | Kiểm tra cơ bản | Kiểm tra theo phạm vi | Bằng chứng |
|---|---|---|---|
| Database | DNS, port, TLS, login | Schema version, quyền đọc/ghi, fixture | Query result đã lọc, migration version, log kết nối |
| Cache | Kết nối và xác thực | Namespace, set/get/delete key thử | Kết quả thao tác và key test |
| Broker | Cluster và quyền truy cập | Publish/consume message kiểm tra | Message ID, correlation ID, trạng thái consumer |
| Identity | Discovery và token endpoint | Token có audience/scope phù hợp | Issuer, audience đã lọc và kết quả xác minh; không lưu token |
| Internal API | Endpoint và phiên bản | Request nhẹ qua hợp đồng cần dùng | HTTP/gRPC status, trace ID, response đã lọc |
| External sandbox | Endpoint và credential | Giao dịch giả lập hoặc callback test | Sandbox transaction ID và trạng thái |
| Object storage | Bucket và quyền truy cập | Upload/read/delete trong namespace riêng | Object key, checksum, cleanup result |
| Observability | Collector và dashboard truy cập được | Log/metric/trace của request thử xuất hiện | Correlation ID và liên kết truy vấn |

### 5.2. Dùng timeout và retry có kiểm soát

Dependency có thể cần thời gian khởi động, nạp schema hoặc đăng ký consumer. Readiness check nên polling theo khoảng thời gian hợp lý cho đến khi đạt hoặc hết deadline tổng. Timeout phải phản ánh đặc tính của dependency và giới hạn của pipeline.

Nguyên tắc thực hiện:

- Đặt deadline tổng cho từng dependency và cho toàn bộ readiness gate.
- Dùng khoảng chờ tăng dần hoặc backoff có giới hạn khi kiểm tra một dịch vụ đang khởi động.
- Chỉ retry lỗi có khả năng tạm thời, như connection refused trong giai đoạn khởi động.
- Không retry liên tục lỗi cấu hình, sai credential, sai schema hoặc thiếu quyền; các lỗi này cần được báo sớm.
- Giới hạn số lần retry và ghi lại số attempt, thời gian phản hồi cùng nguyên nhân thất bại.
- Không để retry làm vượt thời gian pipeline đã cam kết.

Ví dụ, database chưa mở port trong vài giây đầu có thể là trạng thái khởi động bình thường. Nhưng lỗi authentication kéo dài thường là cấu hình sai; chờ thêm không giải quyết được. Phân loại lỗi giúp tiết kiệm thời gian và làm báo cáo chính xác hơn.

### 5.3. Đảm bảo phép kiểm tra không gây tác dụng phụ

Probe cần idempotent hoặc có cơ chế cleanup. Nếu phải ghi dữ liệu, hãy dùng bản ghi có định danh duy nhất, transaction có thể rollback hoặc namespace riêng. Với message broker, dùng topic/queue kiểm tra hoặc message có marker riêng. Với object storage, dùng prefix riêng theo Run ID.

Trước khi thêm một probe vào pipeline, trả lời các câu hỏi:

1. Probe tạo hoặc thay đổi dữ liệu gì?
2. Ai có thể nhìn thấy dữ liệu đó?
3. Cách dọn dẹp là gì và có an toàn khi probe bị ngắt giữa chừng không?
4. Probe có ảnh hưởng quota, rate limit hoặc chi phí không?
5. Có thể chạy song song trên nhiều worker mà không xung đột không?

Nếu không thể bảo đảm cleanup, cân nhắc một phép đọc an toàn, một simulator hoặc một namespace dùng riêng có chính sách tự hết hạn.

## 6. Quy trình thực hiện readiness trước đợt kiểm thử

Có thể tổ chức công việc thành các bước sau:

### Bước 1: Chốt phạm vi và build

Xác định build, commit, môi trường, nhóm test và các luồng nghiệp vụ cần chạy. Chốt danh sách dependency theo từng nhóm test. Nếu build hoặc cấu hình thay đổi sau khi xác minh, đánh giá lại những dependency có thể bị ảnh hưởng.

### Bước 2: Kiểm tra cấu hình và kết nối nền tảng

Đối chiếu endpoint, DNS, port, TLS, proxy, secret reference, feature flag và phiên bản cấu hình. Thực hiện từ đúng nơi sẽ chạy test hoặc từ workload có cùng network context. Kiểm tra trên máy cá nhân không đủ để chứng minh runner trong CI có thể kết nối.

### Bước 3: Kiểm tra từng dependency bắt buộc

Chạy probe theo ma trận. Kiểm tra trạng thái, quyền, hợp đồng và thao tác tối thiểu cần cho phạm vi. Ghi rõ dependency nào đạt, chưa đạt, bị thay thế hoặc không áp dụng.

### Bước 4: Xác minh dữ liệu và tác vụ nền

Kiểm tra migration, seed data, fixture, topic/queue, consumer, bucket và tài khoản. Nếu test phụ thuộc vào xử lý bất đồng bộ, xác nhận consumer sẵn sàng và có cách quan sát trạng thái hoàn tất.

### Bước 5: Kiểm tra đường đi đầu cuối ở mức nhẹ

Chạy một smoke check có phạm vi hẹp qua API hoặc luồng đại diện. Dùng dữ liệu tổng hợp và không tạo giao dịch thật. Mục tiêu là xác minh các dependency hoạt động cùng nhau theo đường đi mà test sắp sử dụng.

### Bước 6: Ghi kết quả và quyết định

Tổng hợp kết quả thành READY, READY WITH RISK hoặc BLOCKED. Ghi build, môi trường, thời gian, danh sách dependency, lỗi, bằng chứng và người chấp nhận rủi ro. Chỉ khởi chạy nhóm test phụ thuộc khi các điều kiện bắt buộc đã đạt.

### Bước 7: Theo dõi trong suốt đợt chạy

Readiness không phải cam kết rằng dependency sẽ luôn ổn định. Theo dõi log, metric, trace, queue depth, connection pool, error rate và latency trong lúc chạy. Nếu một dependency suy giảm, xác định khoảng thời gian và nhóm test bị ảnh hưởng; tạm dừng hoặc đánh dấu blocked khi kết quả không còn đáng tin.

## 7. Quyết định READY, READY WITH RISK và BLOCKED

Định nghĩa trạng thái cần nhất quán trong tài liệu vận hành và pipeline:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| READY | Tất cả dependency bắt buộc cho phạm vi đã đạt; cấu hình và dữ liệu phù hợp | Cho phép bắt đầu nhóm test tương ứng |
| READY WITH RISK | Có sai khác đã biết nhưng được đánh giá không ảnh hưởng đến phạm vi hoặc đã có biện pháp thay thế được chấp nhận | Ghi rõ rủi ro, người chấp nhận, test bị giới hạn và điều kiện dừng |
| BLOCKED | Một dependency bắt buộc không sẵn sàng, sai cấu hình hoặc không thể thu thập bằng chứng cần thiết | Không bắt đầu nhóm test bị ảnh hưởng; tạo blocker và xử lý trước |
| NOT APPLICABLE | Dependency không thuộc phạm vi hoặc được thay thế theo kế hoạch | Ghi lý do và cách thay thế để tránh hiểu nhầm là đã kiểm tra thật |

READY WITH RISK cần được sử dụng thận trọng. Ví dụ, notification provider không hoạt động có thể không ảnh hưởng đến test tính giá nếu test không đi qua notification và đã dùng stub theo thiết kế. Nhưng nếu mục tiêu là xác minh email xác nhận đơn hàng, cùng trạng thái đó phải được xem là BLOCKED.

Khi có dependency BLOCKED, hãy xác định phạm vi tác động. Không nhất thiết phải dừng toàn bộ đợt kiểm thử nếu các nhóm test độc lập vẫn có thể chạy an toàn. Có thể tách test suite theo dependency và ghi rõ phần nào bị chặn. Cách phân nhóm phải được xác định trước hoặc được người phụ trách chấp thuận, tránh tự ý bỏ test sau khi thấy lỗi.

## 8. Phân tích sự cố dependency và tránh kết luận sai

Khi test thất bại, hãy đối chiếu thời điểm thất bại với trạng thái dependency. Phân biệt lỗi sản phẩm, lỗi hạ tầng, lỗi cấu hình, lỗi dữ liệu và lỗi test. Một API timeout có thể do service xử lý chậm, database hết connection, DNS lỗi, broker nghẽn hoặc test harness đặt timeout quá ngắn.

### 8.1. Các dấu hiệu và hướng điều tra

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng nên kiểm tra |
|---|---|---|
| Connection refused | Service chưa khởi động, sai port hoặc không có listener | Service status, port, deployment event, log startup |
| DNS resolution failed | Sai hostname, DNS record hoặc namespace | DNS lookup từ runner/pod, cấu hình service discovery |
| TLS handshake failed | Certificate hết hạn, hostname không khớp hoặc CA thiếu | Certificate chain, SAN, trust store và thời gian hệ thống |
| Authentication failed | Secret sai/hết hạn, client hoặc credential không đúng | Secret version/reference, auth log đã lọc, client configuration |
| Permission denied | Role, scope hoặc policy không đủ | IAM policy, database grants, topic/bucket permissions |
| HTTP 5xx hoặc gRPC unavailable | Dependency lỗi, quá tải hoặc lỗi nội bộ | Service log, trace, error rate, resource metrics |
| Timeout tăng bất thường | Queue backlog, lock, pool cạn hoặc latency dependency | Queue depth, DB lock, pool metrics, trace spans |
| Dữ liệu không nhất quán | Seed thiếu, migration sai, consumer chưa xử lý hoặc cache cũ | Schema version, fixture, event status, cache key và timestamp |
| Lúc đạt lúc không | Startup race, tải biến động, test dùng chung trạng thái | Lịch sử attempt, thời điểm readiness, concurrency và correlation ID |

### 8.2. Giữ bằng chứng và khoanh vùng

Khi phát hiện dependency không sẵn sàng:

1. Giữ Run ID, build, môi trường và thời điểm xảy ra.
2. Ghi dependency liên quan, phép probe thất bại và thông báo lỗi nguyên bản đã loại bỏ bí mật.
3. Thu thập log, metric, trace, deployment event và trạng thái queue/database trong cùng khoảng thời gian.
4. Xác định các test gọi trực tiếp hoặc gián tiếp dependency đó.
5. Kiểm tra có thay đổi cấu hình, secret, deployment hoặc dữ liệu gần thời điểm lỗi hay không.
6. Sau khi khôi phục, chạy lại readiness trước khi tiếp tục các test bị ảnh hưởng.

Không xóa lịch sử thất bại sau khi một lần retry thành công. Kết quả đầu tiên có thể phản ánh sự cố khởi động hoặc độ không ổn định thực sự. Ghi cả lần chạy ban đầu và lần chạy sau khôi phục để người đọc phân biệt hai trạng thái.

### 8.3. Khi nào tạo defect?

Tạo defect sản phẩm khi bằng chứng cho thấy hành vi của ứng dụng hoặc cách tích hợp dependency vi phạm yêu cầu trong điều kiện môi trường hợp lệ. Nếu lỗi do môi trường, tạo incident hoặc ticket vận hành theo quy trình của nhóm. Nếu lỗi nằm ở test setup, sửa fixture hoặc readiness check. Trường hợp chưa xác định được nguyên nhân nên được ghi là inconclusive hoặc investigation pending, kèm bằng chứng và người phụ trách.

Ví dụ: database không thể kết nối vì secret của môi trường đã hết hạn là sự cố cấu hình/vận hành. Nếu secret hợp lệ, quyền đúng, database sẵn sàng nhưng ứng dụng tạo connection string sai do bug, đó có thể là defect sản phẩm. Việc phân loại phải dựa trên dữ kiện kiểm tra được.

## 9. Mock, stub, fake và dịch vụ thật

Không phải mọi bài kiểm thử đều cần kết nối tới dependency thật. Lựa chọn phù hợp phụ thuộc vào mục tiêu của test và loại bằng chứng cần thu thập.

| Cách tiếp cận | Đặc điểm | Phù hợp khi | Giới hạn |
|---|---|---|---|
| Mock | Mô phỏng lời gọi và phản hồi, thường kiểm tra tương tác | Unit test, xác minh ứng dụng gọi đúng collaborator | Không chứng minh giao thức hoặc service thật hoạt động |
| Stub | Trả phản hồi đã định trước cho một lời gọi | Kiểm tra nhánh xử lý thành công/lỗi/timeout | Phản hồi có thể không phản ánh đầy đủ hành vi thật |
| Fake | Triển khai thay thế có hành vi đơn giản nhưng thực thi được | Kiểm thử tích hợp nhanh, lưu trữ hoặc queue nhẹ trong test | Có thể khác biệt về semantics, concurrency và hiệu năng |
| Simulator/emulator | Mô phỏng giao thức hoặc dịch vụ có nhiều hành vi | Tích hợp có kiểm soát, thử lỗi và callback | Cần quản lý độ tương thích với phiên bản dịch vụ thật |
| Dependency thật trong môi trường test | Kết nối tới service được triển khai thực | Contract, integration, end-to-end và readiness thực tế | Tốn tài nguyên, dễ chịu ảnh hưởng của dữ liệu và trạng thái dùng chung |

Một chiến lược thường dùng là kiểm tra nhiều lớp: unit test dùng mock/stub để kiểm soát nhánh; integration test dùng database hoặc broker thật trong môi trường cô lập; contract test xác minh giao kèo API; end-to-end test chạy trên một tập dependency đại diện. Kết quả của các lớp này bổ sung cho nhau.

Nếu thay dependency thật bằng simulator trong CI để tăng tốc, báo cáo phải nêu rõ điều đó. Đừng gọi kết quả là xác minh tích hợp thật khi test chưa đi qua hệ thống thật hoặc sandbox tương ứng.

## 10. Tự động hóa kiểm tra dependency trong CI/CD

Readiness check nên được tích hợp vào pipeline ở vị trí phù hợp với vòng đời triển khai. Một pipeline có thể có các bước:

```mermaid
flowchart TD
    A[Deploy test environment] --> B[Wait for startup]
    B --> C[Check network, DNS and TLS]
    C --> D[Probe required dependencies]
    D --> E[Verify config, permissions and test data]
    E --> F[Run focused smoke check]
    F --> G{Readiness result}
    G -->|READY| H[Run dependent test suites]
    G -->|READY WITH RISK| I[Run approved scope and record risk]
    G -->|BLOCKED| J[Stop affected suites and report blocker]
    H --> K[Collect evidence and summarize]
    I --> K
    J --> K
```

### 10.1. Tổ chức probe thành các job rõ ràng

Mỗi job nên có đầu vào và đầu ra ổn định. Ví dụ:

- `environment-info`: ghi build, deployment, cấu hình không nhạy cảm và định danh runner.
- `network-check`: kiểm tra DNS, route và TLS từ đúng execution context.
- `dependency-probe`: chạy probe cho database, broker, cache, identity và service liên quan.
- `test-data-check`: xác minh schema, fixture, quyền và namespace dữ liệu.
- `smoke-check`: chạy một số luồng đại diện có tác dụng phụ được kiểm soát.
- `readiness-report`: tổng hợp trạng thái và quyết định cho từng test suite.

Không nên gom mọi lỗi vào một thông báo “environment not ready”. Báo cáo cần nêu dependency, bước probe, thời gian chờ, số lần thử và nguyên nhân cuối cùng để người vận hành có thể hành động.

### 10.2. Ánh xạ dependency với test suite

Khi test suite được gắn metadata về dependency, pipeline có thể chỉ chặn nhóm test thực sự bị ảnh hưởng. Ví dụ:

| Test suite | Dependency bắt buộc | Dependency thay thế hoặc tùy chọn |
|---|---|---|
| Unit pricing | Không cần service ngoài; dùng fixture | Mock inventory client |
| Order API integration | Database, pricing API, cache | Notification stub |
| Event processing | Broker, worker, database | Notification simulator |
| File upload | Object storage, identity | Malware scan stub nếu phạm vi không bao gồm scan |
| Email notification | Notification service hoặc sandbox provider, broker | Không có nếu mục tiêu là kiểm tra gửi thật trong sandbox |

Metadata này giúp tránh chờ một dependency không liên quan và làm rõ mức bao phủ thực tế. Khi dependency thay thế thay đổi, pipeline vẫn cần ghi lại phiên bản simulator và cấu hình của nó.

### 10.3. Bảo vệ pipeline khỏi retry che giấu lỗi

Readiness job có thể retry trong giai đoạn khởi động, nhưng cần giữ lại mọi attempt. Nếu chỉ attempt cuối cùng được báo cáo, nhóm sẽ bỏ lỡ tình trạng startup chậm hoặc dependency chập chờn.

Các nguyên tắc nên áp dụng:

- Có deadline cho từng job và cho toàn pipeline.
- Phân loại lỗi tạm thời và lỗi cấu hình để chọn retry phù hợp.
- Không retry vô hạn hoặc chuyển fail thành pass mà không lưu lịch sử.
- Dùng concurrency limit để tránh nhiều pipeline cùng khởi tạo tải lớn lên dependency dùng chung.
- Cấp dữ liệu và namespace riêng cho từng pipeline/run.
- Xuất artifact readiness kể cả khi job thất bại.
- Gắn kết quả probe với build, commit, environment ID và Run ID của test suite.

## 11. Ví dụ thực tế: xác minh dependency cho luồng tạo đơn hàng

Giả sử nhóm kiểm thử API tạo đơn hàng sau khi thay đổi cách tính giá. Test suite gồm tạo đơn, kiểm tra tồn kho, ghi đơn vào database và phát event để worker xử lý. Notification được thay bằng simulator vì mục tiêu đợt này không phải kiểm tra gửi email thật.

**Xác định phạm vi:** dependency bắt buộc là Order API, identity provider, database đơn hàng, Pricing service, Inventory service và broker. Worker phải sẵn sàng cho nhóm test event processing. Notification simulator được ghi là dependency thay thế.

**Kiểm tra nền tảng:** runner phân giải được hostname của các service, TLS hợp lệ và secret reference trỏ đến credential của môi trường test. Không có endpoint production trong cấu hình. Build ID của API và các service tương thích với kế hoạch.

**Kiểm tra từng dependency:** identity cấp token với audience và scope đúng; database kết nối được, migration đạt phiên bản yêu cầu và role có quyền thao tác trên schema test; Pricing và Inventory trả lời qua đúng API; broker có topic cần thiết và client được quyền publish; worker đã đăng ký consumer. Mỗi probe lưu timestamp, kết quả và correlation ID.

**Kiểm tra dữ liệu:** fixture có khách hàng hợp lệ, sản phẩm đang bán và tồn kho đủ. Dữ liệu được gắn namespace theo Run ID. Cache của sản phẩm được khởi tạo theo kịch bản, không dùng key chung với pipeline khác.

**Smoke check:** tạo một đơn thử với dữ liệu tổng hợp, xác nhận API trả về mã đơn, database có trạng thái tương ứng và broker nhận event có correlation ID. Worker xử lý event và cập nhật trạng thái cuối trong thời gian cho phép. Sau đó cleanup đơn thử hoặc reset namespace theo quy trình.

**Quyết định:** nếu tất cả dependency bắt buộc đạt, đợt chạy được đánh dấu READY. Nếu notification simulator không hoạt động nhưng các test đã loại trừ notification theo phạm vi, nhóm có thể ghi NOT APPLICABLE hoặc BLOCKED riêng cho nhóm notification; không được kết luận đã xác minh gửi email thật. Nếu broker không nhận event, nhóm test đồng bộ tạo đơn có thể vẫn chạy nếu phạm vi và người phụ trách chấp thuận, còn test event processing phải BLOCKED.

**Trong lúc chạy:** nếu API bắt đầu timeout và trace cho thấy thời gian chờ tập trung ở Inventory service, nhóm đối chiếu metric và log của Inventory, kiểm tra pool và error rate. Khi dependency được khôi phục, nhóm chạy lại readiness cho đường đi liên quan rồi chạy lại các test bị ảnh hưởng với Run ID/attempt mới. Lần thất bại ban đầu vẫn được giữ để truy vết.

## 12. Mẫu báo cáo readiness

Có thể dùng cấu trúc sau trong ticket, báo cáo đợt chạy hoặc artifact CI:

```text
READINESS REPORT
Run ID:
Build / Commit:
Environment ID:
Test suites in scope:
Checked at (timestamp and timezone):
Checked from (runner / namespace):

Dependency:
  Role and test suites:
  Required / Conditional / Optional / Substituted:
  Version or configuration reference:
  Probe performed:
  Attempts and total wait:
  Result: READY / BLOCKED / NOT APPLICABLE
  Evidence links or correlation IDs:
  Known limitation or risk:

Overall decision: READY / READY WITH RISK / BLOCKED
Accepted risk and approver:
Blocked test suites:
Follow-up owner and next action:
```

Không đưa password, token, private key, connection string có chứa credential hoặc dữ liệu cá nhân vào báo cáo. Khi chia sẻ log, hãy lọc secret và giới hạn quyền truy cập artifact theo chính sách dự án.

## 13. Danh sách kiểm tra nhanh

### Trước khi chạy

- [ ] Đã xác định build, commit, môi trường và test suite trong phạm vi.
- [ ] Đã lập danh sách dependency trực tiếp và gián tiếp theo từng luồng.
- [ ] Mỗi dependency đã được phân loại required, conditional, optional hoặc substituted.
- [ ] Đã xác minh DNS, network, TLS và secret reference từ đúng nơi chạy test.
- [ ] Database, cache, broker, identity, API và storage cần thiết đã đạt probe phù hợp.
- [ ] Migration, schema, topic/queue, consumer, bucket và fixture đã sẵn sàng.
- [ ] Quyền đọc/ghi và namespace dữ liệu phù hợp với test.
- [ ] Readiness check có timeout, retry hữu hạn và cleanup an toàn.
- [ ] Có thể thu thập log, metric, trace và artifact để điều tra.
- [ ] Quyết định READY/READY WITH RISK/BLOCKED được ghi cùng bằng chứng và người chấp nhận rủi ro.

### Trong khi chạy

- [ ] Theo dõi health, latency, error rate, queue depth và connection pool của dependency quan trọng.
- [ ] Mỗi lỗi có timestamp, Run ID, test ID và correlation ID khi có thể.
- [ ] Khi dependency suy giảm, xác định test suite bị ảnh hưởng và đánh dấu trạng thái phù hợp.
- [ ] Giữ lịch sử attempt và kết quả thất bại đầu tiên khi retry.
- [ ] Không để probe hoặc test tạo dữ liệu, message hay giao dịch ngoài phạm vi.

### Sau khi chạy

- [ ] Dependency lỗi đã được phân loại là sản phẩm, hạ tầng, cấu hình, dữ liệu hay test setup.
- [ ] Bằng chứng readiness và sự cố được lưu cùng build và environment ID.
- [ ] Sau khi khôi phục, readiness đã được kiểm tra lại trước khi chạy tiếp.
- [ ] Test bị chặn hoặc dùng dependency thay thế được ghi rõ trong báo cáo bao phủ.
- [ ] Dữ liệu, object, message và namespace tạm đã được cleanup hoặc có thời hạn tự hết hạn.
- [ ] Các dependency chậm, không ổn định hoặc thiếu khả năng quan sát đã có hành động cải thiện.

Xác minh dependency tốt tạo ra một kết luận có căn cứ về việc môi trường có thể phục vụ đúng nhóm test hay chưa. Khi bản đồ phụ thuộc rõ ràng, probe phản ánh đúng thao tác cần thiết và kết quả gắn với build cùng bằng chứng, nhóm có thể bắt đầu kiểm thử đúng lúc, khoanh vùng lỗi nhanh hơn và giữ cho pipeline CI/CD đáng tin cậy qua nhiều lần chạy.
