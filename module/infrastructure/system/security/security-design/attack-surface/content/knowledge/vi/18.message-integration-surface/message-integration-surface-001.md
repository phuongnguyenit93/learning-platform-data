# Nhà sản xuất thông điệp (Message producer)

Message producer là thành phần tạo và gửi thông điệp vào một hệ thống tích hợp như message broker, queue, topic, event bus hoặc nền tảng streaming. Producer có thể là API service, ứng dụng web, worker, thiết bị IoT, hệ thống thanh toán, batch job hoặc connector đồng bộ dữ liệu. Thông điệp mà producer phát ra có thể kích hoạt nhiều dịch vụ khác, cập nhật trạng thái nghiệp vụ, gửi thông báo hoặc khởi chạy quy trình tự động.

Vì vậy, quyền publish là một quyền có tác động. Một producer bị xâm nhập hoặc cấu hình sai có thể gửi sự kiện giả, làm sai lệch dữ liệu downstream, kích hoạt thao tác ngoài dự kiến, phát tán thông tin nhạy cảm hoặc làm cạn tài nguyên broker và consumer. Rủi ro không chỉ nằm ở broker; nó bắt đầu từ nơi dữ liệu được thu nhận, cách producer xác định loại sự kiện, cách tạo payload, danh tính dùng để publish và chính sách retry.

Rà soát message producer cần lần theo đường đi từ nguồn dữ liệu tới broker: ai hoặc hệ thống nào tạo sự kiện, dữ liệu nào được đưa vào payload, producer được phép publish tới đâu, thông điệp có được xác thực và kiểm tra schema không, lỗi được xử lý thế nào và ai giám sát hành vi publish. Bài học này tập trung vào bề mặt tấn công của thành phần phát thông điệp, từ thiết kế hợp đồng sự kiện đến vận hành, kiểm thử và ứng phó sự cố.

## 1. Message producer là gì?

Producer là ứng dụng hoặc workload tạo thông điệp và gửi chúng tới đích đã cấu hình. Đích có thể là queue, topic, stream, exchange, event grid hoặc endpoint tích hợp.

Ví dụ:

- Dịch vụ đơn hàng phát sự kiện `OrderCreated` sau khi tạo đơn.
- Dịch vụ thanh toán phát `PaymentAuthorized` hoặc `PaymentFailed`.
- Ứng dụng gửi email đưa yêu cầu gửi thư vào queue.
- Hệ thống IoT gửi telemetry tới event stream.
- Hệ thống nhân sự phát sự kiện thay đổi hồ sơ tới các dịch vụ liên quan.
- Batch job phát kết quả xử lý theo từng bản ghi.
- API gateway chuyển sự kiện đã xác thực tới broker.
- Connector đồng bộ dữ liệu từ hệ thống đối tác.

Producer có thể gửi trực tiếp tới broker hoặc đi qua một gateway/service trung gian. Dù mô hình nào, cần xác định danh tính thực sự thực hiện publish và nơi áp dụng policy.

### 1.1. Phân biệt producer, broker và consumer

| Thành phần | Trách nhiệm | Câu hỏi bảo mật |
|---|---|---|
| Producer | Tạo và publish message | Ai được phát sự kiện nào, payload có đáng tin không? |
| Broker | Nhận, định tuyến, lưu và phân phối message | Ai được kết nối, publish, subscribe và quản trị? |
| Consumer | Nhận và xử lý message | Message có được xác minh và xử lý an toàn không? |
| Schema registry | Quản lý cấu trúc và phiên bản event | Ai được đăng ký hoặc thay đổi schema? |
| Gateway / connector | Chuyển tiếp hoặc chuẩn hóa message | Danh tính và nguồn gốc có được giữ đúng không? |

Bài này tập trung vào producer và đường publish. Các vấn đề về xử lý message phía consumer có liên quan khi đánh giá tác động, nhưng không thay thế việc kiểm soát nguồn phát.

## 2. Producer trong bề mặt tấn công tích hợp

Producer thường nằm ở ranh giới giữa một nguồn dữ liệu và hệ thống phân phối message. Nó có thể nhận dữ liệu từ người dùng, API đối tác, database, file import, webhook hoặc một dịch vụ khác.

Các tình huống rủi ro:

- Người dùng có thể khiến producer phát event mà họ không có quyền tạo.
- Producer tin payload do client gửi và dùng trực tiếp làm event nghiệp vụ.
- Một credential publish có quyền ghi vào mọi topic.
- Destination/topic được chọn từ input hoặc cấu hình không được kiểm soát.
- Event có thể bị gửi lặp lại do retry hoặc timeout.
- Producer phát message chứa token, password, dữ liệu cá nhân hoặc payment data.
- Một client bị xâm nhập có thể flood broker bằng message hợp lệ về cú pháp.
- Schema thay đổi nhưng producer vẫn phát cấu trúc cũ hoặc không tương thích.
- Broker chấp nhận message nhưng không có bằng chứng rõ ràng về nguồn tạo.
- Log ghi nguyên payload và vô tình tạo thêm bản sao dữ liệu nhạy cảm.

Một producer hợp lệ về network vẫn có thể phát dữ liệu không hợp lệ về nghiệp vụ. TLS bảo vệ kênh truyền; nó không chứng minh người gửi có quyền tạo loại event đó.

## 3. Luồng publish và ranh giới tin cậy

Một luồng điển hình:

~~~mermaid
flowchart LR
    U[User / partner / upstream service] --> I[Input API or event source]
    I --> A[Authentication and authorization]
    A --> V[Business validation]
    V --> E[Event construction]
    E --> S[Schema and data policy]
    S --> P[Producer client]
    P --> T[TLS and broker authentication]
    T --> B[Broker topic or queue]
    P --> O[Publish result and audit]
    O --> M[Monitoring]
~~~

Cần phân tích ranh giới ở từng bước:

1. Nguồn nào có thể kích hoạt producer?
2. Identity nào xác thực nguồn và phân quyền hành động?
3. Producer lấy dữ liệu từ đâu và có kiểm tra ownership không?
4. Ai quyết định event type, topic, routing key và tenant?
5. Schema và data classification được áp dụng ở đâu?
6. Producer dùng credential nào để kết nối broker?
7. Broker ACL giới hạn publish tới destination nào?
8. Kết quả publish, retry và lỗi được ghi nhận ra sao?
9. Message có được downstream tin cậy như một sự kiện nghiệp vụ không?

Không coi một message đã được broker nhận là sự kiện đã được xác thực về mặt nghiệp vụ. Broker có thể xác nhận việc nhận dữ liệu mà không biết nguồn dữ liệu ban đầu có quyền thực hiện hành động đó hay không.

## 4. Kiểm kê producer và nguồn phát sự kiện

Tổ chức cần biết tất cả workload có khả năng publish, kể cả producer tạm thời, job theo lịch, connector và thiết bị.

Nguồn phát hiện:

- Service catalog và CMDB.
- Application repository và deployment manifest.
- Broker client configuration.
- CI/CD pipeline và scheduled job.
- Kubernetes Deployment, Job, CronJob và DaemonSet.
- Serverless function và cloud event integration.
- IoT device registry và gateway.
- Integration platform, ETL và data pipeline.
- Broker audit log và publish metrics.
- Network flow và egress inventory.
- Schema registry và event catalog.

Trường inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Producer ID | Mã định danh duy nhất |
| Workload / service | Tên ứng dụng hoặc job |
| Environment | Production, staging, development hoặc sandbox |
| Owner | Nhóm kỹ thuật và owner nghiệp vụ |
| Source | API, database, partner, file, device hoặc upstream service |
| Trigger | Sự kiện hoặc điều kiện kích hoạt publish |
| Identity | Principal hoặc workload identity |
| Broker | Cluster, namespace hoặc endpoint |
| Destination | Topic, queue, exchange hoặc stream |
| Event types | Loại message producer được phép phát |
| Schema | Tên schema và version |
| Data classification | Loại dữ liệu trong payload |
| Rate / volume | Lưu lượng dự kiến và giới hạn |
| Retry policy | Retry, timeout và idempotency strategy |
| Network path | Egress, proxy và TLS |
| Credential reference | Tham chiếu secret, không lưu plaintext |
| Review / expiry | Ngày rà soát hoặc thời hạn producer |

Không lưu broker password, token hoặc private key trong inventory. Ghi secret reference và owner chịu trách nhiệm.

## 5. Xác định quyền publish và phạm vi destination

Quyền publish cần được giới hạn theo producer, destination và loại event. Một producer chỉ gửi sự kiện đơn hàng không nên có quyền publish sang topic quản trị danh tính hoặc topic thanh toán nếu không có nhu cầu.

Nguyên tắc:

- Cấp quyền cho principal cụ thể, không dùng credential dùng chung cho nhiều service.
- Giới hạn quyền write/publish tới topic, queue hoặc exchange cần thiết.
- Tách quyền publish khỏi quyền subscribe, read, delete và administer.
- Không cấp quyền tạo topic hoặc sửa ACL cho producer runtime thông thường.
- Dùng namespace hoặc tenant boundary để phân tách destination.
- Ràng buộc routing key hoặc event type theo policy khi nền tảng hỗ trợ.
- Review ACL và trust relationship định kỳ.
- Thu hồi quyền khi service, pipeline hoặc integration ngừng hoạt động.

Cần kiểm tra quyền hiệu lực ở cả broker và lớp cloud/IAM. Một principal có thể được phép kết nối ở network layer nhưng vẫn bị broker ACL từ chối; ngược lại, ACL rộng có thể cho phép publish tới destination ngoài mục đích.

### 5.1. Tránh wildcard publish

Quyền publish kiểu wildcard hoặc quyền ghi vào toàn bộ namespace làm tăng blast radius. Nếu producer bị xâm nhập, attacker có thể giả mạo nhiều loại sự kiện hoặc gửi dữ liệu vào luồng nhạy cảm.

Nếu broker cần wildcard cho một integration platform, hãy giới hạn namespace, tách principal theo tenant và bổ sung policy ở gateway để xác minh event type và destination.

## 6. Danh tính producer và xác thực với broker

Producer cần xác thực bằng danh tính gắn với workload hoặc ứng dụng. Tránh sử dụng tài khoản cá nhân hoặc một credential dùng chung giữa nhiều môi trường.

Các phương thức thường gặp:

- Workload identity hoặc managed identity.
- OAuth 2.0 client credentials hoặc token exchange.
- SASL/SCRAM hoặc cơ chế xác thực của broker.
- Mutual TLS với certificate client.
- IAM-based authentication của cloud messaging service.
- Credential ngắn hạn do secret manager cấp.

Rà soát:

- Principal nào được broker nhận diện?
- Credential có gắn với một workload cụ thể không?
- Token có audience, issuer và expiry phù hợp không?
- Certificate có được xác minh chain, hostname và trạng thái thu hồi không?
- Có thể dùng credential ở môi trường khác không?
- Khi workload bị xóa, identity và credential có bị thu hồi không?
- Audit log có liên kết principal với producer inventory không?

Xác thực chỉ chứng minh producer sở hữu credential hợp lệ. Producer vẫn cần kiểm tra quyền nghiệp vụ trước khi tạo event.

## 7. Bảo vệ credential và vòng đời certificate

Broker credential và client certificate là tài sản nhạy cảm. Nếu bị lộ, attacker có thể kết nối như producer hợp lệ.

Kiểm soát:

- Lưu credential trong secret manager hoặc vault được phê duyệt.
- Dùng workload identity hoặc token ngắn hạn khi có thể.
- Tách credential theo producer và môi trường.
- Không nhúng credential vào source code, image, build argument hoặc log.
- Giới hạn principal có thể đọc secret.
- Xoay vòng credential và kiểm tra consumer đã chuyển sang bản mới.
- Thu hồi credential cũ tại broker hoặc identity provider.
- Quản lý private key trong vùng bảo vệ phù hợp.
- Theo dõi certificate expiry, renewal và revocation.
- Không dùng cùng client certificate cho nhiều service không liên quan.

Masking log chỉ là biện pháp bổ sung. Không ghi secret vào log ngay từ đầu. Khi phát hiện credential đã xuất hiện trong repository hoặc artifact, phải xem nó có thể đã bị sao chép và xử lý rotation/revocation.

## 8. TLS, network egress và broker endpoint

Producer thường tạo kết nối outbound tới broker. Bề mặt tấn công gồm DNS, endpoint, port, proxy, egress rule và TLS configuration.

Cần:

- Chỉ cho phép kết nối tới broker endpoint đã đăng ký.
- Dùng TLS với phiên bản và cấu hình được hỗ trợ.
- Xác minh certificate chain và hostname.
- Không tắt certificate verification để xử lý lỗi môi trường.
- Bảo vệ private key của client certificate.
- Giới hạn egress theo hostname, IP range hoặc service identity phù hợp.
- Kiểm soát DNS resolution và thay đổi endpoint.
- Không cho producer nhận broker URL tùy ý từ request.
- Xem xét proxy, service mesh và TLS termination.
- Theo dõi kết nối tới broker ngoài inventory.

Nếu producer gửi message qua proxy hoặc gateway, cần xác định nơi TLS kết thúc và đoạn tiếp theo có được bảo vệ không. TLS không thay thế ACL hoặc message-level validation.

## 9. Topic, queue, exchange và routing key

Destination xác định message được phân phối tới đâu. Sai destination có thể làm dữ liệu tới nhầm consumer hoặc kích hoạt workflow không mong muốn.

Rà soát:

- Topic/queue/exchange có được tạo theo quy trình không?
- Naming convention có phân biệt môi trường và tenant không?
- Producer có thể tự chọn destination không?
- Routing key có được tạo từ input không tin cậy không?
- Có default topic hoặc fallback destination quá rộng không?
- Có alias, wildcard binding hoặc route cũ không?
- Destination có owner và data classification không?
- Có policy ngăn publish cross-environment không?
- Khi đổi tên hoặc xóa destination, producer cũ có còn gửi không?

Destination nên được cấu hình rõ ràng và quản lý bằng deployment configuration có kiểm soát. Không để client tùy ý chọn topic bằng query parameter hoặc header bên ngoài nếu không có allowlist và authorization.

## 10. Hợp đồng sự kiện và schema

Schema mô tả cấu trúc và ý nghĩa của message. Producer cần tạo payload phù hợp với schema đã được phê duyệt, đồng thời bảo đảm giá trị phù hợp với quy tắc nghiệp vụ.

Một event envelope thường có:

~~~json
{
  "event_id": "evt-unique-id",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "source": "orders-service",
  "occurred_at": "2026-11-28T10:15:00Z",
  "tenant_id": "tenant-reference",
  "correlation_id": "request-reference",
  "data": {
    "order_id": "order-reference",
    "status": "created"
  }
}
~~~

Đây là ví dụ minh họa. Không đưa thông tin bí mật vào các trường metadata. Schema nên định nghĩa:

- Field bắt buộc và tùy chọn.
- Kiểu dữ liệu, format và giới hạn độ dài.
- Enum và giá trị hợp lệ.
- Quy tắc tương thích giữa version.
- Data classification và field nhạy cảm.
- Semantics của timestamp, tenant và event ID.
- Quy tắc xử lý field chưa biết.
- Quyền đăng ký và thay đổi schema.

Schema validation giúp phát hiện payload sai cấu trúc, nhưng không thay thế kiểm tra quyền và logic nghiệp vụ. Một event có schema hợp lệ vẫn có thể chứa `tenant_id` hoặc `amount` không đúng với chủ thể gửi.

## 11. Xác thực dữ liệu nguồn và quyền nghiệp vụ

Producer thường nhận dữ liệu từ API hoặc upstream service rồi chuyển thành message. Cần xác minh nguồn và quyền tạo event trước khi publish.

Ví dụ, client không nên được tự gửi một event `PaymentSettled` chỉ bằng cách gọi endpoint có thể publish message. Trạng thái thanh toán phải được xác minh từ hệ thống có thẩm quyền hoặc kết quả xử lý đã được xác thực.

Kiểm soát:

- Xác thực actor hoặc upstream service tại điểm nhận.
- Kiểm tra authorization trên object và tenant.
- Dùng trạng thái từ nguồn dữ liệu có thẩm quyền.
- Không tin trường `role`, `tenant_id`, `owner` hoặc `status` do client tự khai báo.
- Kiểm tra transition nghiệp vụ hợp lệ trước khi phát event.
- Gắn source identity từ context đã xác thực.
- Phân biệt event do user request với event đã được hệ thống xác nhận.
- Không cho phép caller chỉ định tùy ý event type có đặc quyền.

Producer là nơi chuyển dữ liệu thành tín hiệu cho hệ thống khác. Nếu validation không đủ, message bus có thể phân phối một khẳng định sai tới nhiều dịch vụ.

## 12. Event provenance và tính toàn vẹn

Provenance giúp xác định ai tạo event, bằng workload nào và trong ngữ cảnh nào. Broker authentication thường xác định principal kết nối, nhưng không phải lúc nào cũng chứng minh nguồn dữ liệu ban đầu hoặc actor nghiệp vụ.

Thông tin hữu ích:

- Producer/service identity.
- Event ID duy nhất.
- Event type và schema version.
- Thời điểm xảy ra và thời điểm publish.
- Tenant hoặc account context đã xác minh.
- Correlation ID và causation ID.
- Source system hoặc integration ID.
- Processing version hoặc deployment reference.

Với luồng có yêu cầu bảo đảm cao, có thể dùng chữ ký số hoặc message authentication code trên canonical event envelope. Cần xác định rõ dữ liệu được ký, cách quản lý key, cách xác minh, rotation và replay protection. Không tự thiết kế thuật toán chữ ký hoặc MAC.

Không cho client tự đặt `source` hoặc `producer_id` nếu giá trị đó dùng để quyết định trust. Gán các trường này từ identity đã xác thực hoặc gateway đáng tin cậy.

## 13. Replay, duplicate và idempotency

Message có thể được gửi lại khi producer timeout, broker acknowledgement bị mất hoặc client retry. Vì vậy, cùng một nghiệp vụ có thể tạo nhiều lần publish.

Cần phân biệt:

- **Duplicate publish:** cùng event được gửi nhiều lần.
- **Replay:** message cũ được gửi lại có chủ đích hoặc do credential bị lạm dụng.
- **Retry:** producer thử lại sau lỗi tạm thời.
- **Redelivery:** broker giao lại message cho consumer; việc này thuộc hành vi phân phối phía broker.

Producer nên:

- Tạo event ID ổn định cho cùng một sự kiện nghiệp vụ.
- Không tạo event ID mới mỗi lần retry cho cùng một event.
- Dùng outbox pattern hoặc transaction phù hợp khi cần đồng bộ database và publish.
- Xác định retryable error và non-retryable error.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và tổng thời gian.
- Không retry vô hạn message không hợp lệ.
- Ghi nhận publish attempt và kết quả theo event ID.

Idempotency ở producer giúp kiểm soát việc tạo và gửi lặp; consumer vẫn cần cơ chế xử lý duplicate phù hợp với semantics của hệ thống. Không giả định broker tự bảo đảm mọi event chỉ được publish hoặc xử lý đúng một lần trong mọi tình huống.

## 14. Transactional outbox và tính nhất quán dữ liệu

Một lỗi phổ biến xảy ra khi ứng dụng cập nhật database thành công nhưng publish message thất bại, hoặc publish thành công nhưng transaction database rollback.

Transactional outbox là một mẫu thiết kế: ứng dụng ghi thay đổi nghiệp vụ và bản ghi event vào cùng transaction database; một publisher riêng đọc outbox và gửi message tới broker.

~~~mermaid
flowchart TD
    R[Business request] --> T[Database transaction]
    T --> D[(Business tables)]
    T --> O[(Outbox table)]
    O --> W[Outbox publisher]
    W --> B[Message broker]
    W --> U[Mark published / retry]
~~~

Cần bảo vệ outbox:

- Chỉ service sở hữu dữ liệu được ghi event tương ứng.
- Không cho caller ghi tùy ý event đã xác nhận.
- Outbox row có event ID và schema version.
- Publisher chỉ đọc đúng partition hoặc table cần thiết.
- Retry có giới hạn và idempotency.
- Outbox không chứa secret hoặc payload thừa.
- Có retention và cleanup policy.
- Audit được trạng thái pending, published và failed.
- Kiểm tra quyền database và quyền publish của publisher.

Outbox cải thiện tính nhất quán nhưng không tự giải quyết xác thực dữ liệu nguồn, quyền publish hay tính toàn vẹn của payload.

## 15. Payload validation, serialization và injection

Producer cần validate payload trước khi serialize và publish. Dữ liệu có thể chứa chuỗi không tin cậy, ký tự điều khiển, cấu trúc lồng sâu hoặc giá trị vượt giới hạn.

Rủi ro gồm:

- JSON/XML/Avro/Protobuf payload sai định dạng.
- Field quá dài hoặc nested object quá sâu.
- Chuỗi chứa dữ liệu điều khiển log.
- Giá trị được downstream dùng trong SQL, shell, template hoặc URL.
- Schema mismatch gây lỗi xử lý.
- Serialization bug hoặc parser incompatibility.
- Message chứa binary hoặc object không được dự kiến.
- Event metadata bị giả mạo.

Kiểm soát:

- Dùng serializer và schema library được duy trì.
- Validate type, length, enum, range và required field.
- Giới hạn nesting depth, collection size và payload bytes.
- Chuẩn hóa encoding theo contract.
- Không serialize object runtime tùy ý hoặc class có thể kích hoạt behavior khi deserialize.
- Không nối chuỗi để tạo payload hoặc destination.
- Tách dữ liệu và metadata.
- Encode hoặc escape theo ngữ cảnh khi message được chuyển tới hệ thống khác.
- Ghi lỗi theo reason code, không ghi plaintext nhạy cảm.

Producer không thể bảo đảm mọi consumer xử lý an toàn, nhưng có thể giảm dữ liệu bất thường và cung cấp contract rõ ràng.

## 16. Giới hạn kích thước, tốc độ và tài nguyên

Producer bị lỗi hoặc bị lạm dụng có thể gửi lượng lớn message, message quá lớn hoặc event có chi phí xử lý cao. Điều này có thể làm tăng chi phí, lấp đầy broker storage, gây backlog và ảnh hưởng consumer.

Cần đặt:

- Payload size limit.
- Publish rate limit theo producer và tenant.
- Connection limit và in-flight request limit.
- Batch size và batch time window.
- Compression policy và giới hạn sau giải nén.
- Queue/topic quota và retention.
- Retry budget và timeout.
- Circuit breaker khi broker hoặc downstream không khỏe.
- Backpressure khi producer vượt tốc độ cho phép.
- Budget và alert theo volume/cost.

Rate limit chỉ theo IP có thể không đủ khi nhiều workload dùng chung NAT. Ưu tiên giới hạn theo authenticated principal, producer ID, tenant và loại event. Với batch, cần giới hạn cả số message và tổng byte.

## 17. Retry, timeout và backpressure

Retry giúp vượt qua lỗi tạm thời nhưng có thể khuếch đại sự cố nếu tất cả producer retry cùng lúc hoặc retry message không thể xử lý.

Thiết kế cần:

- Phân loại lỗi: authentication, authorization, schema, quota, network và broker unavailable.
- Không retry lỗi quyền hoặc schema vô thời hạn.
- Dùng exponential backoff với jitter.
- Đặt timeout kết nối, publish và acknowledgement.
- Giới hạn số message đang chờ xác nhận.
- Có bounded queue trong process.
- Dùng circuit breaker hoặc pause publishing khi broker lỗi kéo dài.
- Theo dõi publish latency, retry count và queue depth.
- Có chính sách xử lý khi bộ đệm đầy: reject, persist hoặc shed load theo nghiệp vụ.

Không bỏ message âm thầm khi vượt quota. Nếu phải từ chối, trả lỗi rõ ràng và ghi audit/metric. Nếu phải buffer, giới hạn dung lượng và bảo vệ dữ liệu buffer như dữ liệu nhạy cảm.

## 18. Ordering, partition key và tenant isolation

Một số hệ thống yêu cầu thứ tự message theo entity, ví dụ đơn hàng hoặc tài khoản. Producer thường chọn partition key, message key hoặc routing key để broker phân phối message.

Rủi ro:

- Dùng key từ input không tin cậy để điều khiển partition hoặc route.
- Một key cố định làm dồn tải vào một partition.
- Key chứa dữ liệu cá nhân hoặc secret bị lộ qua metric.
- Tenant ID không được xác minh khiến message đi vào partition hoặc topic sai.
- Thay đổi partition key làm thay đổi thứ tự quan sát.
- Producer phát message cho tenant khác do lỗi mapping.

Nguyên tắc:

- Chọn key từ dữ liệu đã xác thực và có semantics rõ ràng.
- Không dùng secret hoặc dữ liệu cá nhân làm key.
- Giới hạn độ dài và charset của key.
- Đánh giá phân phối tải và hot partition.
- Xác minh tenant ownership trước publish.
- Tách destination hoặc principal giữa tenant khi yêu cầu isolation cao.
- Kiểm tra route và partition sau thay đổi schema hoặc key strategy.

Ordering của broker thường có phạm vi nhất định, không phải bảo đảm thứ tự toàn cục. Producer cần mô tả rõ thứ tự được bảo đảm trong event contract.

## 19. Dữ liệu nhạy cảm và data minimization

Message thường được lưu, sao chép, replicate và giữ theo retention policy. Một payload nhạy cảm có thể tồn tại lâu hơn bản ghi trong ứng dụng nguồn.

Không publish:

- Password, API key, refresh token hoặc session cookie.
- Private key hoặc secret bootstrap.
- Full payment card data nếu không có thiết kế và yêu cầu được phê duyệt.
- Dữ liệu cá nhân không cần cho consumer.
- Toàn bộ object hoặc database row khi chỉ cần event thay đổi.
- Stack trace có connection string hoặc credential.
- File nhị phân lớn không có cơ chế quản lý riêng.

Ưu tiên event chứa reference tới dữ liệu và consumer lấy dữ liệu qua API có authorization nếu phù hợp. Nếu phải gửi dữ liệu nhạy cảm, xác định classification, encryption, access policy, retention, residency và audit.

Mã hóa broker storage không thay thế data minimization. Consumer có quyền đọc topic có thể vẫn nhìn thấy payload sau khi giải mã.

## 20. Multi-tenant và phân tách dữ liệu

Trong nền tảng multi-tenant, producer cần bảo đảm message được gắn đúng tenant và không cho caller chọn tenant tùy ý.

Kiểm soát:

- Lấy tenant context từ identity hoặc authorization context đã xác minh.
- Kiểm tra object thuộc tenant trước khi tạo event.
- Không tin `tenant_id` từ payload bên ngoài.
- Giới hạn producer credential theo namespace hoặc destination khi có thể.
- Không dùng chung topic nếu policy yêu cầu tách biệt mạnh.
- Không đưa dữ liệu tenant A vào event của tenant B.
- Giới hạn metric và log để tránh lộ thông tin tenant.
- Kiểm thử cross-tenant publish bằng principal thử nghiệm.
- Có quy trình xử lý event đã publish nhầm tenant.

Nếu dùng shared topic, schema và event envelope cần có tenant reference đáng tin cậy; broker ACL và consumer authorization phải hỗ trợ isolation. Producer là lớp đầu tiên phải ngăn dữ liệu sai tenant đi vào luồng.

## 21. Broker acknowledgement và publish semantics

Producer cần hiểu broker xác nhận điều gì khi trả acknowledgement. Việc broker nhận message không nhất thiết đồng nghĩa message đã được consumer xử lý hoặc nghiệp vụ đã hoàn tất.

Cần xác định:

- Acknowledgement nghĩa là broker đã nhận, đã lưu bền vững hay đã replicate?
- Producer có bật durability hoặc confirmation phù hợp không?
- Message có thể mất khi broker failover không?
- Timeout có thể xảy ra sau khi broker đã nhận message không?
- Client library có retry tự động không?
- Transactional publish được hỗ trợ và cấu hình ra sao?
- Producer có thể xác định message đã được nhận khi response bị mất không?

Chọn durability và acknowledgement theo yêu cầu nghiệp vụ. Với event quan trọng, ghi nhận event ID và trạng thái publish để có thể đối soát. Không tuyên bố exactly-once nếu cơ chế thực tế chỉ cung cấp retry hoặc deduplication trong một phạm vi nhất định.

## 22. Client library, cấu hình và supply chain

Producer phụ thuộc vào SDK, broker client, serializer, compression library và runtime. Một dependency lỗi hoặc bị thay thế có thể ảnh hưởng tất cả message được phát.

Rà soát:

- Phiên bản client library và lịch vá.
- Nguồn package và lockfile.
- TLS defaults và certificate validation.
- Authentication plugin và token refresh.
- Serializer/deserializer và schema integration.
- Compression codec và giới hạn decompression.
- Retry mặc định và timeout.
- Logging/debug mode có lộ payload hoặc credential không?
- DNS, proxy và endpoint override.
- Image provenance, SBOM và signature của artifact.

Không bật debug logging payload trên production nếu chưa đánh giá dữ liệu. Cập nhật client library cần kiểm thử tương thích, retry semantics, acknowledgement và TLS.

## 23. Logging, audit và observability

Producer cần tạo đủ telemetry để xác định ai publish gì, tới đâu và kết quả ra sao, nhưng không được tạo thêm bản sao plaintext nhạy cảm.

Trường log/metric nên gồm:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm phát sinh và publish |
| Producer ID | Workload phát message |
| Principal | Identity được broker xác thực |
| Destination | Topic, queue hoặc exchange |
| Event type / schema version | Loại và phiên bản event |
| Event ID | Đối soát và idempotency |
| Tenant reference | Phân tách tenant, nếu được phép |
| Correlation ID | Truy vết luồng nghiệp vụ |
| Payload size | Giám sát giới hạn |
| Publish result | Accepted, denied, timeout hoặc failed |
| Retry count | Theo dõi retry |
| Latency | Độ trễ publish |
| Broker request ID | Tương quan với broker log |

Không ghi full payload, token, password hoặc private data. Với dữ liệu cần debug, dùng payload đã redacted hoặc synthetic fixture. Hạn chế quyền truy cập log và áp dụng retention theo classification.

Cảnh báo nên phát hiện:

- Producer mới hoặc principal mới publish.
- Destination ngoài inventory.
- Event type hoặc schema version bất thường.
- Tăng đột biến publish rate hoặc payload size.
- Nhiều authorization failure.
- Retry/timeout tăng kéo dài.
- Producer gửi event cho tenant không khớp.
- Credential hoặc certificate sắp hết hạn.
- Thay đổi ACL, endpoint hoặc TLS config.
- Secret hoặc dữ liệu nhạy cảm xuất hiện trong scan/log finding.

## 24. Kiểm thử message producer có phạm vi

Kiểm thử cần xác minh nguồn, quyền publish, schema, data policy và hành vi lỗi bằng broker/test namespace do tổ chức kiểm soát.

### 24.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Producer identity | Kết nối bằng workload identity dự kiến | Broker nhận đúng principal |
| Unauthorized publish | Principal test publish destination ngoài scope | Bị từ chối |
| Destination selection | Input cố đổi topic/routing key | Không vượt allowlist |
| Event authorization | Actor không có quyền tạo event | Producer không publish |
| Schema validation | Payload thiếu field hoặc sai type | Bị reject trước publish |
| Size limit | Payload vượt ngưỡng | Bị từ chối có kiểm soát |
| Sensitive data | Fixture chứa marker bí mật giả | Không xuất hiện trong log hoặc event không cần thiết |
| Duplicate retry | Mô phỏng acknowledgement timeout | Event ID ổn định, hành vi được ghi nhận |
| Rate limit | Tăng publish theo profile test | Quota/backpressure hoạt động |
| Tenant isolation | Principal test gửi tenant khác | Bị từ chối |
| TLS | Kiểm tra certificate và hostname | Xác minh hợp lệ, không fallback plaintext |
| Credential rotation | Đổi credential test | Credential cũ bị thu hồi |
| Broker unavailable | Mô phỏng lỗi trong môi trường test | Buffer/retry bounded, không mất im lặng |
| Audit | Publish allow/deny event | Có principal, destination và request ID |
| Schema evolution | Kiểm tra version tương thích | Producer tuân thủ compatibility policy |

### 24.2. Phương pháp

- Dùng test broker, namespace hoặc topic riêng.
- Dùng principal và secret giả lập.
- Dùng event fixture không chứa dữ liệu khách hàng.
- Ưu tiên policy simulator và kiểm tra read-only trước.
- Giới hạn tốc độ, dung lượng và thời gian test.
- Ghi event ID, request ID, schema version và kết quả.
- Xác minh log không chứa plaintext.
- Dọn topic, credential và fixture sau kiểm thử.

### 24.3. Giới hạn an toàn

- Không flood broker production.
- Không publish event giả vào topic có thể kích hoạt thanh toán, provisioning hoặc hành động thực.
- Không thử credential thật ngoài phạm vi.
- Không thay đổi ACL hoặc schema production chỉ để chứng minh kiểm soát.
- Không gửi dữ liệu cá nhân hoặc secret thật vào test topic.
- Dừng khi event đã đi tới consumer ngoài phạm vi hoặc có tác động nghiệp vụ ngoài dự kiến.

## 25. Ứng phó khi producer bị lạm dụng hoặc credential bị lộ

Khi phát hiện producer phát message trái phép, sai destination hoặc có credential bị compromise:

1. Xác định producer ID, principal, broker, destination và khoảng thời gian.
2. Tạm dừng hoặc giới hạn producer theo playbook nếu cần containment.
3. Thu hồi credential hoặc certificate bị lộ tại broker/identity provider.
4. Kiểm tra ACL, role, topic permission và thay đổi cấu hình gần đây.
5. Xác định event ID, event type, tenant và volume bị ảnh hưởng.
6. Tìm consumer và hệ thống downstream đã nhận message.
7. Phân loại message đã gây side effect hay chỉ được lưu trong broker.
8. Dùng quy trình nghiệp vụ để vô hiệu hóa hoặc bù trừ hành động đã kích hoạt.
9. Giữ audit log và broker evidence; tránh xóa dấu vết.
10. Tìm secret trong source, image, CI log, memory dump và configuration.
11. Cập nhật credential, policy và producer deployment.
12. Bổ sung test cho nguồn dữ liệu, destination và rate limit.
13. Theo dõi producer sau khôi phục và xác minh publish behavior bình thường.

Nếu event có thể kích hoạt thao tác tài chính hoặc thay đổi dữ liệu, cần phối hợp owner nghiệp vụ để xác định cách đối soát và bù trừ. Xóa message khỏi queue không tự động hoàn tác side effect đã xảy ra.

## 26. Sai lầm thường gặp

**Coi TLS là bằng chứng message đáng tin.** TLS bảo vệ kênh, không xác minh quyền nghiệp vụ hoặc nguồn dữ liệu. Kiểm tra identity, authorization và event provenance.

**Dùng một credential cho nhiều producer.** Không thể quy trách nhiệm và thu hồi riêng. Tạo identity theo workload.

**Cho producer publish wildcard.** Một lỗi có thể ảnh hưởng nhiều luồng. Giới hạn destination và event type.

**Tin tenant ID do client gửi.** Caller có thể giả mạo tenant. Lấy context từ identity và authorization đã xác minh.

**Để caller chọn topic hoặc routing key.** Có thể chuyển dữ liệu tới luồng nhạy cảm. Dùng allowlist và mapping phía server.

**Không validate payload vì broker đã có schema.** Schema không kiểm tra mọi quy tắc nghiệp vụ hoặc quyền object. Validate trước khi publish.

**Retry vô hạn.** Có thể làm tăng tải và phát lại event không hợp lệ. Dùng retry budget, backoff và dead-letter/error handling phù hợp.

**Tạo event ID mới mỗi lần retry.** Duplicate trở nên khó nhận biết. Giữ event ID ổn định cho cùng nghiệp vụ.

**Ghi full payload vào log.** Log trở thành bản sao dữ liệu nhạy cảm. Ghi metadata và reason code.

**Đưa secret vào event để consumer tiện dùng.** Message có thể được lưu và phân phối rộng. Dùng reference và access-controlled retrieval.

**Coi acknowledgement là xử lý nghiệp vụ hoàn tất.** Broker nhận message không đồng nghĩa consumer đã xử lý. Theo dõi publish và downstream processing riêng.

**Không quản lý schema evolution.** Producer mới có thể phá consumer cũ. Dùng compatibility policy và contract test.

**Chỉ kiểm tra producer trong unit test.** Unit test không xác minh ACL, TLS, broker policy và runtime identity. Bổ sung integration test trong môi trường được kiểm soát.

## 27. Checklist rà soát message producer

- [ ] Đã kiểm kê mọi producer, source, owner và destination.
- [ ] Mỗi producer có identity riêng và credential được quản lý.
- [ ] Quyền publish giới hạn theo topic/queue và event type.
- [ ] Producer không có quyền subscribe, administer hoặc tạo destination nếu không cần.
- [ ] Broker endpoint nằm trong allowlist và kết nối dùng TLS.
- [ ] Certificate và token được xác minh, có expiry và rotation.
- [ ] Nguồn dữ liệu và quyền nghiệp vụ được xác minh trước publish.
- [ ] Event type, tenant và source identity không lấy mù quáng từ input.
- [ ] Schema, version, field, type và payload size được validate.
- [ ] Payload không chứa secret hoặc dữ liệu nhạy cảm thừa.
- [ ] Event ID và idempotency được thiết kế cho retry.
- [ ] Retry, timeout, backoff và backpressure có giới hạn.
- [ ] Rate limit áp dụng theo producer, tenant và event type.
- [ ] Destination và routing key được kiểm soát.
- [ ] Cross-tenant publish được ngăn chặn và kiểm thử.
- [ ] Transaction/outbox được dùng khi cần tính nhất quán.
- [ ] Client library, serializer và artifact được cập nhật.
- [ ] Log không chứa plaintext payload hoặc credential.
- [ ] Audit liên kết producer, principal, destination và event ID.
- [ ] Có cảnh báo cho volume, destination, schema và principal bất thường.
- [ ] Có playbook revoke credential, dừng producer và đối soát downstream.
- [ ] Có contract test và integration test trong broker test environment.

## 28. Đầu ra cần có

Một hoạt động rà soát message producer nên tạo ra:

1. **Producer inventory:** workload, owner, source, identity, environment và destination.
2. **Publish data-flow map:** nguồn kích hoạt, validation, event construction, broker client và broker.
3. **Destination permission matrix:** principal, topic/queue, action, event type và điều kiện.
4. **Event contract catalog:** schema, version, required fields, semantics và compatibility.
5. **Source authorization policy:** actor, tenant, object ownership và điều kiện tạo event.
6. **Credential register:** secret reference, certificate, expiry, rotation và revocation.
7. **Network/TLS standard:** broker endpoint, egress allowlist, certificate validation và proxy path.
8. **Payload data policy:** classification, minimization, encryption và retention.
9. **Reliability policy:** event ID, retry budget, timeout, backpressure và outbox strategy.
10. **Rate and quota profile:** message rate, batch size, payload size và alert threshold.
11. **Audit and monitoring plan:** publish event, principal, destination, volume và anomaly.
12. **Test evidence:** test principal, destination, schema, event ID, request ID và kết quả.
13. **Incident playbook:** credential revoke, producer containment, downstream impact và reconciliation.
14. **Exception register:** wildcard permission, legacy producer, schema exception và deadline khắc phục.

Các đầu ra cần liên kết producer với nguồn dữ liệu, danh tính, destination, event contract và owner. Khi thêm một producer mới hoặc đổi topic, nhóm có thể xác định ai được phép phát loại event nào, dữ liệu nào được gửi, đường mạng nào được sử dụng và bằng chứng cần có để xác minh.

Message producer là điểm khởi đầu của nhiều luồng xử lý tự động. Khi nguồn phát được xác thực, quyền publish được giới hạn, payload tuân thủ schema và data policy, credential được quản lý, retry có kiểm soát và hành vi publish được giám sát, tổ chức có thể giảm nguy cơ giả mạo sự kiện, rò rỉ dữ liệu và lạm dụng hệ thống tích hợp.

