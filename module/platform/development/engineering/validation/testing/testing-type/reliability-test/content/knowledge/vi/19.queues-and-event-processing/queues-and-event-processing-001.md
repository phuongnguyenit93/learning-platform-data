# Broker dừng, mất kết nối và kết nối lại

Broker là điểm trung gian tiếp nhận, lưu trữ hoặc phân phối message giữa producer và consumer. Khi broker dừng hoặc đường mạng đến broker bị gián đoạn, ứng dụng có thể mất kết nối dù process của ứng dụng vẫn khỏe. Producer có thể giữ message đang chờ xác nhận, consumer có thể mất session hoặc quyền sở hữu partition, và các message chưa được xác nhận có thể được giao lại sau khi kết nối phục hồi.

Kiểm thử độ tin cậy cần xác minh toàn bộ vòng đời lỗi: phát hiện broker không còn phục vụ, ngừng hoặc giới hạn công việc mới, giữ trạng thái message an toàn, thử kết nối lại có kiểm soát, khôi phục topology và subscription, tiếp tục xử lý, rồi đối soát dữ liệu. Một socket kết nối lại thành công chưa đủ để kết luận hệ thống đã phục hồi. Ứng dụng chỉ thực sự sẵn sàng khi đã xác thực, lấy được metadata cần thiết, khôi phục queue/topic/partition và có thể gửi hoặc nhận message đúng hợp đồng.

## 1. Những dạng broker outage cần phân biệt

“Broker down” có thể chỉ nhiều tình huống khác nhau. Mỗi tình huống tạo ra cách phát hiện, thời gian phục hồi và nguy cơ dữ liệu riêng:

| Dạng sự cố | Dấu hiệu phía client | Rủi ro chính |
| --- | --- | --- |
| Broker process dừng | Connection reset/refused, heartbeat timeout | Mất kết nối, request đang xử lý có kết quả chưa xác định |
| Broker khởi động lại | Connection đóng rồi endpoint hoạt động lại | Client reconnect đồng loạt, session/channel cũ không còn |
| Network partition | TCP timeout, heartbeat mất, kết nối treo | Client không biết broker đã nhận hoặc commit message chưa |
| DNS/service discovery lỗi | Không phân giải hoặc trả endpoint cũ | Reconnect liên tục vào địa chỉ không còn hợp lệ |
| Listener/port không sẵn sàng | Connect refused hoặc handshake lỗi | Process có thể sống nhưng broker chưa nhận traffic |
| TLS/certificate lỗi | Handshake thất bại | Retry không sửa được lỗi cấu hình hoặc chứng thư |
| Authentication/authorization lỗi | Kết nối TCP thành công nhưng bị từ chối | Không thể publish/consume dù socket đã mở |
| Broker quá tải | Connection limit, throttling, request timeout | Backlog, retry storm và cạn tài nguyên |
| Leader/controller thay đổi | Metadata hoặc route cũ không còn đúng | Producer/consumer phải cập nhật topology |
| Một node trong cụm mất | Client chuyển sang node khác hoặc tái cân bằng | Có thể mất capacity, partition hoặc quorum |

Không nên gom mọi lỗi thành một trạng thái “disconnected”. Network timeout có thể là lỗi tạm thời; certificate hết hạn hoặc credential sai thường cần sửa cấu hình. Nếu ứng dụng retry mọi lỗi với cùng một nhịp, nó có thể tạo tải vô ích và che khuất nguyên nhân thật.

## 2. Mô hình trạng thái kết nối

Một client broker thường có nhiều trạng thái hơn connected/disconnected. Mô hình khái niệm:

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: retry allowed
    CONNECTING --> AUTHENTICATING: TCP/TLS established
    CONNECTING --> BACKOFF: connect failure
    AUTHENTICATING --> RESTORING: credentials accepted
    AUTHENTICATING --> BLOCKED: permanent auth/config error
    RESTORING --> READY: metadata and subscriptions restored
    RESTORING --> BACKOFF: restore failure
    READY --> DISCONNECTED: broker/network failure
    READY --> DRAINING: application shutdown
    BACKOFF --> CONNECTING: delay elapsed
    BACKOFF --> BLOCKED: retry budget exhausted
    BLOCKED --> CONNECTING: operator/config change
    DRAINING --> DISCONNECTED: client closed
```

Các trạng thái có ý nghĩa:

- **DISCONNECTED:** client chưa có kết nối dùng được.
- **CONNECTING:** đang phân giải endpoint, mở socket và thực hiện TLS nếu có.
- **AUTHENTICATING:** broker đã nhận kết nối nhưng client đang xác thực.
- **RESTORING:** client đang lấy metadata, mở channel/session, khai báo topology hoặc đăng ký subscription.
- **READY:** publish/consume có thể tiếp tục theo hợp đồng.
- **BACKOFF:** đang chờ trước lần reconnect tiếp theo.
- **BLOCKED:** lỗi cấu hình hoặc retry budget khiến client không tự tiếp tục.
- **DRAINING:** ứng dụng chủ động ngừng nhận công việc và đóng client.

Không chuyển sang READY chỉ vì TCP handshake thành công. Với một số broker, client còn cần metadata cluster, partition leader, queue declaration, consumer group assignment hoặc xác nhận subscription. Chỉ sau các bước này mới nên báo trạng thái sẵn sàng cho luồng nghiệp vụ.

## 3. Phát hiện mất kết nối

Client có thể phát hiện broker outage qua:

- Socket bị đóng hoặc reset.
- Connect attempt bị từ chối.
- Request publish/fetch vượt timeout.
- Heartbeat hoặc keepalive không nhận được phản hồi.
- Consumer session hết hạn.
- Broker trả lỗi unavailable, leader change hoặc throttling.
- DNS hoặc service discovery không tìm được endpoint.

Các cơ chế có độ trễ phát hiện khác nhau. Socket reset thường được nhận biết nhanh; network partition có thể chỉ được phát hiện sau heartbeat/session timeout. Timeout quá dài làm tăng thời gian ở trạng thái chưa rõ; timeout quá ngắn có thể tạo false positive khi mạng chậm.

Test nên đo từ lúc fault thực sự bắt đầu đến lúc client chuyển khỏi READY. Không dùng thời điểm người chạy bấm nút fault làm mốc duy nhất nếu fault controller áp dụng chậm. Cần ghi cả:

- Timestamp fault được yêu cầu.
- Timestamp fault có hiệu lực ở network/broker.
- Timestamp client phát hiện lỗi.
- Timestamp lần reconnect đầu tiên.
- Timestamp client trở lại READY.
- Timestamp message đầu tiên được publish/consume thành công.

Mốc cuối cùng thường quan trọng hơn việc socket đã mở lại. Nó thể hiện luồng nghiệp vụ thực sự hoạt động.

## 4. Phân biệt broker phục hồi với ứng dụng phục hồi

Broker có thể đã khỏe nhưng ứng dụng vẫn chưa kết nối lại vì:

- Client đang chờ backoff dài.
- DNS cache vẫn giữ endpoint cũ.
- Connection pool không loại bỏ connection hỏng.
- Credential hoặc certificate không còn hợp lệ.
- Metadata cache chưa được làm mới.
- Channel/session cũ được tái sử dụng sai.
- Queue/topic chưa được khai báo hoặc subscription chưa được đăng ký lại.
- Consumer group đang rebalance.
- Producer buffer đầy hoặc transaction chưa được khôi phục.
- Circuit breaker hoặc retry budget vẫn đang chặn request.

Do đó, đo hai khoảng thời gian riêng:

1. **Broker recovery time:** từ khi fault bắt đầu đến khi broker có thể nhận traffic theo health/cluster criteria.
2. **Application recovery time:** từ khi fault bắt đầu đến khi producer/consumer hoàn tất một thao tác kiểm chứng được.

Nếu broker khỏe trong 5 giây nhưng consumer chỉ xử lý lại message sau 45 giây, thời gian phục hồi đầu cuối là 45 giây. Báo cáo chỉ có broker health sẽ đánh giá quá lạc quan.

## 5. Trình tự reconnect an toàn

Một quy trình reconnect thường cần:

1. Đánh dấu connection/session cũ không còn dùng được.
2. Dừng gửi request mới qua connection lỗi.
3. Ghi nhận các publish/ack đang có kết quả chưa xác định.
4. Chờ backoff theo retry policy.
5. Phân giải endpoint hoặc lấy broker metadata mới.
6. Mở TCP/TLS connection và xác thực.
7. Tạo lại channel/session hoặc cập nhật topology.
8. Khôi phục queue/topic declaration, subscription, consumer group hoặc partition assignment theo semantics của broker.
9. Thiết lập prefetch, flow control, heartbeat và transaction state cần thiết.
10. Chuyển client sang READY sau khi kiểm tra thao tác publish/consume thực tế.

Không phải mọi client đều tự động khôi phục tất cả trạng thái. Cần đọc và kiểm tra hành vi của thư viện đang dùng. Một số client tự khôi phục connection nhưng yêu cầu ứng dụng tạo lại channel hoặc consumer. Một số client tự cập nhật metadata nhưng không tự phục hồi transaction đang mở.

### Sequence reconnect

```mermaid
sequenceDiagram
    participant App as Application
    participant Client as Broker client
    participant Broker as Broker/cluster
    participant Store as Source of truth
    App->>Client: Publish/consume
    Client--xBroker: Connection lost
    Client->>App: Connection state = unavailable
    App->>App: Pause or buffer within limits
    Client->>Client: Backoff with jitter
    Client->>Broker: Resolve, connect and authenticate
    Broker-->>Client: Connection accepted
    Client->>Broker: Restore metadata/session/subscription
    Broker-->>Client: Ready assignment
    Client->>App: Recovery confirmed
    App->>Client: Resume traffic
    Client->>Broker: Publish/consume probe
    Broker-->>Client: Acknowledgement/message
    App->>Store: Reconcile uncertain operations
```

Ứng dụng nên có một điểm điều phối rõ ràng cho trạng thái sẵn sàng. Nếu nhiều callback cùng khởi tạo consumer hoặc đăng ký subscription, reconnect có thể tạo consumer trùng hoặc listener bị đăng ký nhiều lần.

## 6. Backoff, jitter và tránh reconnect storm

Khi broker dừng rồi hoạt động lại, hàng trăm hoặc hàng nghìn client có thể cùng reconnect. Nếu tất cả retry ngay lập tức, broker vừa khởi động có thể bị quá tải trước khi ổn định.

Các chính sách thường dùng:

- Exponential backoff: tăng khoảng chờ theo số lần thất bại.
- Maximum delay: giới hạn thời gian chờ tối đa.
- Jitter: phân tán thời điểm reconnect giữa các client.
- Retry budget: giới hạn số hoặc tỷ lệ reconnect trong một cửa sổ.
- Connection ramp-up: giới hạn tốc độ khôi phục lưu lượng sau khi broker sẵn sàng.

Một công thức backoff có giới hạn:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

Jitter nên được chọn có chủ đích. Nếu mọi client dùng cùng một seed hoặc cùng chu kỳ cố định, các lần retry vẫn có thể đồng bộ. Với test nhiều client, quan sát phân bố reconnect time và peak connection rate thay vì chỉ xem trung bình.

Backoff không nên áp dụng giống nhau cho mọi lỗi. Lỗi DNS tạm thời hoặc broker unavailable có thể retry; certificate invalid, permission denied hoặc cấu hình sai cần cảnh báo và chờ can thiệp. Retry vô hạn với lỗi không thể tự phục hồi chỉ tạo log và tải.

## 7. Producer: message đang gửi và kết quả chưa xác định

Producer có thể gặp lỗi ở nhiều thời điểm:

- Trước khi request rời process.
- Sau khi gửi nhưng trước khi broker nhận.
- Broker nhận nhưng chưa ghi bền vững.
- Broker ghi message nhưng acknowledgement bị mất.
- Broker đã xác nhận nhưng client không xử lý được response.

Trong các trường hợp cuối, producer có thể không biết message đã được lưu hay chưa. Retry có thể tạo duplicate nếu broker không deduplicate theo producer identity/sequence hoặc ứng dụng không dùng idempotency key.

Test producer cần kiểm tra:

- Message chưa gửi được giữ trong buffer hay bị trả lỗi theo chính sách.
- Buffer có giới hạn byte/message và hành vi khi đầy.
- Message có deadline/TTL không bị gửi sau khi đã hết hạn nếu hợp đồng yêu cầu.
- Ack timeout không bị hiểu nhầm là chắc chắn broker chưa lưu message.
- Retry giữ nguyên message ID hoặc idempotency key.
- Message được xác nhận chỉ sau durability guarantee đã định.
- Khi broker phục hồi, message được gửi theo đúng thứ tự nếu ordering là yêu cầu.
- Producer không tạo reconnect hoặc publish loop vô hạn.

Không nên buffer vô hạn trong memory khi broker down. Buffer phải có giới hạn, backpressure và chính sách overflow rõ ràng: reject, spill-to-disk, pause caller hoặc lưu vào outbox bền vững.

## 8. Consumer: session, in-flight message và redelivery

Consumer thường có message đã nhận nhưng chưa ack/commit khi connection bị mất. Broker có thể giao lại những message này cho cùng consumer sau reconnect hoặc cho consumer khác. Điều này là bình thường trong at-least-once delivery.

Test cần xác minh:

- Message chưa được xác nhận không bị mất.
- Message đã xử lý nhưng ack chưa đến broker có thể được giao lại.
- Consumer xử lý duplicate an toàn bằng idempotency/deduplication.
- Offset hoặc ack không vượt qua message chưa xử lý khi semantics yêu cầu thứ tự.
- Consumer không xử lý message trước khi subscription/partition assignment sẵn sàng.
- Prefetch/in-flight limit được áp dụng lại sau reconnect.
- Consumer mới không cùng lúc xử lý một message theo cách vi phạm invariant.

Đối với consumer group, mất kết nối có thể dẫn đến session timeout và rebalance. Khi partition được gán cho consumer khác, consumer cũ cần dừng xử lý partition đã mất quyền sở hữu. Nếu consumer cũ vẫn commit offset sau khi ownership thay đổi, dữ liệu có thể bị bỏ qua hoặc trạng thái offset không nhất quán.

## 9. Acknowledgement, offset và delivery semantics

Broker khác nhau có mô hình xác nhận khác nhau:

- Queue broker thường dùng ack/nack/requeue hoặc visibility timeout.
- Log broker như Kafka thường dùng offset commit theo partition.
- Một số hệ thống có transaction để phối hợp publish, consume và offset.

Không áp dụng máy móc quy tắc của broker này cho broker khác. Gói test cần ghi semantics thực tế của hệ thống.

Các mức delivery thường được nhắc đến:

- **At-most-once:** có thể mất message nhưng tránh giao lại theo chính sách.
- **At-least-once:** message không được xác nhận có thể được giao lại; consumer phải xử lý duplicate.
- **Exactly-once semantics:** chỉ có ý nghĩa trong phạm vi cơ chế và transaction được hỗ trợ; không tự động bảo đảm side effect ở database hoặc API bên ngoài chỉ xảy ra đúng một lần.

Để xác minh tính đúng dữ liệu, đếm cả message ID và business effect. Số lần message được giao có thể lớn hơn một trong at-least-once, nhưng kết quả nghiệp vụ cuối vẫn phải đúng theo idempotency contract.

## 10. Durability, RPO và dữ liệu được xác nhận

RPO của queue/event flow cần dựa trên điều gì đã được xác nhận và mức durability mà hệ thống cam kết. Một producer nhận acknowledgement không nhất thiết đồng nghĩa message đã được replicate bền vững trên mọi failure domain; điều đó phụ thuộc cấu hình broker, replication factor, quorum và ack policy.

Khi thiết kế test, ghi rõ:

- Khi nào producer xem message là acknowledged.
- Ack có nghĩa là ghi vào memory, local disk hay quorum/replica theo cấu hình.
- Replication factor, minimum in-sync replicas hoặc quorum policy.
- Durability mode của queue/topic.
- Retention, TTL và cleanup policy.
- Điều kiện failover có thể làm mất dữ liệu nào.

RPO nên được đo bằng cách so sánh tập message đã được xác nhận trước fault với tập message có thể đọc/đối soát sau recovery. Gắn ID duy nhất cho mỗi message và ghi nhận producer acknowledgement để tạo tập chuẩn.

Không lấy số message trong consumer output làm bằng chứng duy nhất về RPO. Consumer có thể chưa đọc hết backlog dù dữ liệu vẫn còn trong broker. Ngược lại, producer có thể nhận ack nhưng message biến mất sau failover nếu durability configuration không đáp ứng yêu cầu.

## 11. Ordering và partition ownership sau reconnect

Ordering có thể bị ảnh hưởng khi producer retry, nhiều producer cùng gửi, consumer rebalance hoặc partition leader thay đổi.

Các câu hỏi cần kiểm tra:

- Ordering được bảo đảm trong phạm vi queue, partition, key hay toàn topic?
- Retry có thể làm message mới vượt qua message cũ không?
- Producer sequence/idempotence có giữ thứ tự qua reconnect không?
- Consumer có commit offset sau khi xử lý song song vượt qua message trước chưa hoàn tất không?
- Khi partition được chuyển giao, consumer cũ có dừng commit và xử lý không?
- Rebalance có làm tăng duplicate hoặc kéo dài thời gian ngừng xử lý không?

Nếu chỉ yêu cầu ordering theo key, test cần tạo nhiều key và xác minh thứ tự trong từng key. Không kết luận toàn topic mất ordering chỉ vì hai partition được xử lý song song theo thứ tự khác nhau.

## 12. Consumer lag, queue depth và backpressure

Trong thời gian broker down, producer có thể bị chặn hoặc message được tích lũy ở upstream. Khi broker phục hồi, backlog cần được xử lý mà không làm dependency phía sau quá tải.

Theo dõi:

- Queue depth hoặc log end offset.
- Consumer lag theo partition/group.
- Tuổi của message cũ nhất.
- Producer buffer size và số message đang chờ ack.
- Publish/consume rate.
- Redelivery, retry và dead-letter rate.
- Consumer processing latency và downstream dependency latency.

Không chỉ kiểm tra queue depth cuối cùng. Đo tốc độ drain và thời gian backlog trở về vùng bình thường. Nếu consumer phục hồi nhưng downstream database không chịu được tốc độ drain, hệ thống có thể chuyển outage broker thành outage database.

Backpressure nên giới hạn tốc độ nhận message hoặc publish mới khi capacity không đủ. Sau reconnect, ramp-up có thể cần tăng dần concurrency thay vì giải phóng toàn bộ backlog cùng lúc.

## 13. Connection, channel và resource lifecycle

Nhiều client broker có phân biệt connection vật lý và channel/session logic. Một connection có thể chứa nhiều channel. Khi connection chết, channel cũ thường không còn hợp lệ và phải được tạo lại.

Kiểm thử cần xác minh:

- Connection cũ được đánh dấu invalid và giải phóng.
- Channel/session cũ không được tái sử dụng.
- Reconnect không tạo connection/channel tăng vô hạn.
- Listener/callback không bị đăng ký lặp sau mỗi lần reconnect.
- Heartbeat, prefetch, QoS và flow control được khôi phục.
- Connection pool không trả connection hỏng cho caller.
- Close/reconnect race không làm tạo hai client hoạt động cùng lúc.

Một bài soak test có thể lặp nhiều chu kỳ broker stop/start để phát hiện leak. Theo dõi connection count, channel count, thread, file descriptor, timer và listener count qua từng chu kỳ. Số lượng cần trở về giới hạn dự kiến sau khi ổn định.

## 14. Readiness và health check của ứng dụng

Ứng dụng có thể vẫn trả health endpoint thành công trong khi broker connection đã mất. Điều đó có thể đúng nếu service vẫn phục vụ chức năng không phụ thuộc broker; nhưng sai nếu endpoint nghiệp vụ yêu cầu publish/consume ngay lập tức.

Phân biệt:

- **Liveness:** process còn sống và không cần restart chỉ vì broker tạm thời down.
- **Readiness:** instance có đủ dependency để nhận loại traffic được định nghĩa.
- **Dependency health:** trạng thái broker connection, publish/consume capability và metadata.
- **Business readiness:** thao tác nghiệp vụ quan trọng có thể hoàn tất theo hợp đồng.

Không nhất thiết phải đánh dấu toàn bộ ứng dụng not ready khi broker down nếu service có thể phục vụ read-only hoặc lưu outbox. Nhưng phải thể hiện chức năng bị degraded và ngăn request tạo dữ liệu mà không có đường lưu an toàn.

Sau reconnect, chỉ bật readiness của chức năng phụ thuộc broker khi subscription, metadata và publish/consume probe đã hoạt động. Tránh health check chủ động publish message nghiệp vụ thật hoặc tạo side effect; dùng probe chuyên biệt và có thể đối soát.

## 15. Khác biệt cần chú ý giữa queue broker và log broker

Các nguyên tắc chung về reconnect giống nhau, nhưng chi tiết recovery phụ thuộc broker:

| Chủ đề | Queue broker (ví dụ RabbitMQ) | Log broker (ví dụ Kafka) |
| --- | --- | --- |
| Consumer state | Queue subscription, channel, ack và prefetch | Consumer group, partition assignment và offset |
| Reconnect | Tạo lại connection/channel và consumer subscription | Refresh metadata, coordinator và partition leaders |
| Redelivery | Message chưa ack có thể requeue/redeliver | Consumer có thể đọc lại từ committed offset |
| Ordering | Phụ thuộc queue, consumer concurrency và priority | Ordering trong một partition |
| Producer durability | Publisher confirm và queue/message durability | Producer ack, replication và in-sync replica policy |
| Recovery coordination | Queue/consumer declaration và broker topology | Group rebalance, metadata refresh và leader election |

Tên cơ chế và chi tiết cấu hình có thể thay đổi theo phiên bản. Bài test phải dùng tài liệu và cấu hình của broker đang triển khai; bảng này chỉ giúp xác định những điểm cần hỏi, không phải cấu hình chuẩn cho mọi hệ thống.

## 16. Thiết kế fault injection cho broker outage

Tạo fault có kiểm soát trong môi trường được phép. Chọn từng loại riêng để xác định nguyên nhân:

1. Dừng một broker process.
2. Restart broker và đo thời gian listener sẵn sàng.
3. Chặn traffic giữa client và broker nhưng giữ broker hoạt động.
4. Tạo packet loss/latency có giới hạn.
5. Làm DNS/service discovery trả endpoint cũ hoặc tạm thời không phân giải.
6. Mất một node trong cụm hoặc kích hoạt leader/partition reassignment.
7. Tạo connection saturation hoặc broker throttling trong ngưỡng an toàn.
8. Thay đổi credential/certificate trong một test riêng để xác minh lỗi cấu hình được phân loại đúng.

Với mỗi fault, ghi target, cường độ, thời điểm bắt đầu/kết thúc, cách xác minh fault có hiệu lực và cách gỡ. Không đồng thời dừng nhiều node hoặc chặn mọi đường mạng nếu mục tiêu chỉ là kiểm tra reconnect của một client.

Điều kiện dừng cần có: queue/disk vượt ngưỡng, consumer lag vượt giới hạn, ảnh hưởng đến dịch vụ dùng chung, lỗi dữ liệu hoặc fault không được gỡ đúng hạn. Người chạy phải có cách ngắt fault và khôi phục broker.

## 17. Quy trình kiểm thử từ outage đến recovery

### Chuẩn bị

1. Xác định broker, phiên bản, topology và durability configuration.
2. Ghi producer/consumer client version, connection settings và retry policy.
3. Tạo tập message có ID duy nhất và lưu số lượng ban đầu.
4. Bật metric/log/trace cho connection, publish, ack, consumer lag và recovery.
5. Xác định RTO, RPO, delivery semantics, ordering và tiêu chí integrity.
6. Kiểm tra đường dừng fault và giới hạn an toàn.

### Thực hiện

1. Chạy producer và consumer ở tải ổn định.
2. Xác minh baseline: publish rate, ack rate, consume rate, queue depth và lag.
3. Ghi tập message đã được producer xác nhận.
4. Kích hoạt một fault profile và xác minh broker/network thực sự bị ảnh hưởng.
5. Quan sát client phát hiện disconnect, dừng publish/consume và áp dụng backoff.
6. Khôi phục broker hoặc network.
7. Đo thời gian từ fault đến broker healthy, client READY và message đầu tiên được xử lý.
8. Xác minh metadata, channel/session, subscription và partition assignment đã được khôi phục.
9. Quan sát backlog drain, redelivery, duplicate và downstream load.
10. Đối soát message đã xác nhận, message đã xử lý và business effect.
11. Lưu log, trace, metric, fault timeline và cấu hình.
12. Chạy teardown/reset và xác nhận không còn fault hoặc resource bị bỏ lại.

Lặp lại đủ số chu kỳ để kiểm tra reconnect ổn định. Một lần reconnect thành công không phát hiện được listener leak, connection leak hoặc lỗi chỉ xuất hiện sau lần restart thứ hai.

## 18. Ma trận tình huống và kết quả mong đợi

| Tình huống | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Broker process dừng | Stop một node trong môi trường test | Client phát hiện disconnect; không dùng connection hỏng |
| Broker restart | Restart node rồi chờ listener | Client reconnect và khôi phục session/topology |
| Network partition | Chặn đường client-broker | Kết quả in-flight được phân loại; không giả định chắc chắn đã gửi/chưa gửi |
| DNS lỗi tạm thời | Làm resolver không trả endpoint trong thời gian ngắn | Backoff có giới hạn; phân giải lại endpoint mới |
| Endpoint cũ | Discovery trả địa chỉ node đã thay | Client refresh metadata hoặc endpoint |
| Authentication sai | Dùng credential test không hợp lệ | Không retry vô hạn; trạng thái/config error rõ |
| Leader thay đổi | Kích hoạt failover/reassignment | Client refresh metadata và tiếp tục đúng partition |
| Producer ack bị mất | Làm mất response sau khi broker nhận message | Idempotency/dedup ngăn business effect trùng |
| Consumer mất kết nối trước ack | Ngắt connection khi message in-flight | Message được redeliver và xử lý an toàn |
| Rebalance | Restart consumer hoặc thay đổi membership | Consumer cũ dừng partition đã mất; offset đúng |
| Broker quá tải | Tăng tải trong ngưỡng test | Throttling/backpressure hoạt động; không retry storm |
| Broker phục hồi chậm | Kéo dài thời gian unavailable | Retry budget và deadline được tôn trọng |
| Nhiều client reconnect | Ngắt rồi phục hồi một nhóm client | Jitter phân tán connection ramp-up |
| Outage lặp lại | Stop/start qua nhiều chu kỳ | Không leak connection/channel/thread/listener |

Mỗi hàng cần gắn với một Run ID, fault ID, tiêu chí pass/fail và tập message có thể đối soát.

## 19. Đo RTO và RPO của luồng queue/event

**RTO** cần đo đến thời điểm luồng nghiệp vụ có thể tiếp tục, không chỉ đến khi port broker mở. Có thể định nghĩa các mốc:

- Broker listener healthy.
- Cluster metadata/quorum ổn định.
- Producer publish được message kiểm chứng và nhận ack theo durability contract.
- Consumer nhận và xử lý được message kiểm chứng.
- Backlog được drain về ngưỡng mục tiêu.

Chọn mốc RTO theo yêu cầu nghiệp vụ và ghi rõ. Nếu yêu cầu là “consumer xử lý lại”, mốc broker healthy không đủ.

**RPO** được kiểm tra bằng tập message đã được xác nhận trước fault và tập message còn tồn tại sau recovery:

- Ghi message ID, producer timestamp và acknowledgement state.
- Phân biệt message gửi nhưng chưa ack với message đã ack.
- Đọc lại từ broker hoặc source of truth sau failover.
- Đối chiếu message mất, trùng và sai thứ tự theo semantics.
- Kiểm tra business effect đã commit và message offset/ack tương ứng.

Không tính mọi message đang buffer ở producer là dữ liệu đã được broker bảo đảm. Cũng không coi mọi duplicate là data loss; at-least-once có thể redeliver hợp lệ. Báo cáo cần tách lost, duplicated, redelivered và not-yet-consumed.

## 20. Observability và bằng chứng

Metric nên giúp xác định client đang ở giai đoạn nào:

- Connection state và số lần disconnect/reconnect.
- Connect/auth/metadata restore duration.
- Reconnect attempts, backoff duration và retry budget exhaustion.
- Active connection/channel/session count.
- Producer send rate, ack rate, pending buffer và delivery timeout.
- Consumer processing rate, in-flight count, ack/commit rate.
- Queue depth, oldest message age, consumer lag và redelivery.
- Rebalance count/duration, partition assignment và leader change.
- Duplicate business key, reconciliation pending và data loss count.
- Broker disk, memory, file descriptor, replication lag và quorum health.

Log/trace nên có broker cluster, node, client ID, connection generation, operation ID, message ID, partition/queue, offset/delivery tag và fault ID khi có. Không đưa message payload nhạy cảm hoặc credential vào log.

Timeline cần nối được fault controller, broker event, client callback, producer acknowledgement, consumer processing và source-of-truth reconciliation. Dùng timestamp có timezone và đồng bộ clock; duration trong một process nên đo bằng monotonic clock.

## 21. Tiêu chí pass/fail

Một kịch bản có thể PASS khi:

- Client phát hiện outage trong giới hạn đã định.
- Không gửi tiếp qua connection đã mất hoặc dùng session cũ không hợp lệ.
- Reconnect có backoff/jitter và không vượt retry budget.
- Authentication, metadata, topology và subscription được khôi phục trước khi báo READY.
- Producer/consumer tiếp tục hoạt động trong RTO đã định.
- Message đã acknowledged được bảo toàn theo durability contract.
- Message chưa ack được redeliver hoặc xử lý theo semantics đã định.
- Duplicate không tạo business effect ngoài hợp đồng.
- Ordering, offset/ack và partition ownership được giữ đúng.
- Backlog drain mà không làm dependency phía sau quá tải.
- Không có connection/channel/thread/listener leak sau nhiều chu kỳ.

FAIL nếu message đã ack bị mất ngoài RPO, consumer commit vượt message chưa xử lý, duplicate tạo tác dụng nghiệp vụ trùng, reconnect storm làm broker quá tải hoặc client báo READY trước khi có thể publish/consume. INCONCLUSIVE nếu telemetry hoặc tập message chuẩn không đủ để đối soát.

## 22. Những lỗi thường gặp

- Coi TCP connected là ứng dụng đã READY.
- Chỉ đo broker restart time mà không đo application recovery time.
- Retry ngay lập tức từ mọi client, tạo reconnect storm.
- Không phân biệt lỗi tạm thời với credential/certificate/config error.
- Tái sử dụng channel/session cũ sau khi connection đã mất.
- Đăng ký consumer/listener nhiều lần sau reconnect.
- Không ghi nhận publish đang in-flight và ack bị mất.
- Coi timeout là bằng chứng message chưa được broker lưu.
- Commit offset hoặc ack trước khi business effect an toàn.
- Không xử lý redelivery và duplicate.
- Không kiểm tra partition ownership sau rebalance.
- Buffer producer vô hạn trong memory.
- Drain backlog quá nhanh làm dependency downstream quá tải.
- Chỉ xem queue depth mà bỏ qua tuổi message và consumer lag.
- Không lặp outage để phát hiện resource leak.
- Đánh giá RPO từ message chưa ack hoặc chưa phân biệt durability level.

## 23. Checklist nghiệm thu broker outage và reconnect

- [ ] Loại outage và failure domain được xác định rõ.
- [ ] Timeout, heartbeat/session detection và false-positive behavior được kiểm tra.
- [ ] Client state phân biệt disconnected, connecting, restoring, ready và blocked.
- [ ] READY chỉ được báo sau khi metadata/topology/subscription phục hồi.
- [ ] Reconnect dùng backoff, jitter, retry budget và phân loại lỗi.
- [ ] Producer buffer có giới hạn, backpressure và overflow policy.
- [ ] In-flight publish và acknowledgement không rõ được đối soát.
- [ ] Consumer xử lý ack/offset, redelivery, rebalance và duplicate đúng semantics.
- [ ] Idempotency bảo vệ business effect qua reconnect.
- [ ] Durability và tập message đã acknowledged được xác minh.
- [ ] Ordering và partition/queue ownership được kiểm tra.
- [ ] Queue depth, consumer lag và backlog drain nằm trong giới hạn.
- [ ] Readiness phản ánh khả năng nghiệp vụ sau reconnect.
- [ ] RTO được đo đến mốc publish/consume thực tế; RPO được đối soát bằng message ID.
- [ ] Metric, log, trace và fault timeline đủ để truy nguyên.
- [ ] Nhiều chu kỳ outage không tạo resource leak hoặc reconnect storm.
- [ ] Có điều kiện dừng, gỡ fault và khôi phục môi trường an toàn.

Kiểm thử broker outage chỉ hoàn tất khi chứng minh được cả kết nối lẫn luồng message đã phục hồi. Hãy đo riêng thời điểm broker khỏe, client READY và message đầu tiên được xử lý; giữ nguyên danh sách message đã acknowledged; xác minh ack/offset, redelivery, duplicate và ordering; đồng thời kiểm soát reconnect rate và backlog drain. Những bằng chứng này cho biết hệ thống có thể tiếp tục trao đổi sự kiện an toàn sau khi broker hoặc mạng gặp sự cố, thay vì chỉ mở lại được một socket.
