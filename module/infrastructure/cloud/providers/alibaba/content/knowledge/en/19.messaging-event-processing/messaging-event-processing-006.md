# Consumer offset, retry và dead-letter queue trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Một cửa hàng trực tuyến chạy ứng dụng **Spring Boot** trên **ECS hoặc ACK**. Khi người mua thanh toán thành công, hệ thống phát sinh sự kiện **OrderPaid**. Dịch vụ quản lý kho phải trừ tồn kho; dịch vụ thông báo gửi email; hệ thống dữ liệu ghi nhật ký bán hàng vào OSS hoặc MaxCompute. Các bước này có thể được tách ra bằng **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka**, **ApsaraMQ for RabbitMQ** hoặc một luồng EventBridge thích hợp.

Rủi ro không nằm chỉ ở việc producer gửi được thông điệp. Giả sử kho đã trừ tồn nhưng consumer chết trước khi báo đã xử lý. Broker có thể giao **lại cùng thông điệp**. Nếu ứng dụng trừ kho lần nữa, doanh nghiệp mất dữ liệu. Ngược lại, nếu consumer xác nhận thông điệp **trước** khi ghi dữ liệu và DB bị lỗi, nghiệp vụ có thể **mất sự kiện**. Khi một thông điệp bị sai schema hoặc không thể xử lý sau nhiều lần thử, việc retry vô hạn có thể gây tắc nghẽn; cần tuyến **dead-letter queue/topic (DLQ/DLT)**.

Bài **“Consumer offset, retry và dead-letter queue”** thuộc chương **Nhắn tin và xử lý sự kiện**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Bài liên hệ quy trình xây dựng và vận hành cloud application an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí. Trọng tâm là **ApsaraMQ for RocketMQ 5.x**, đồng thời so sánh **Kafka, RabbitMQ và Message Integration/EventBridge** để tránh nhầm cơ chế giữa các sản phẩm.

### 1.1. Mục tiêu cụ thể

Sau bài học, người học có thể:

1. Phân biệt **topic, queue/partition, consumer group, message offset, committed offset, ACK, retention, lag và inflight**.
2. Giải thích được thứ tự đúng **nhận → xử lý nghiệp vụ → xác nhận**, cũng như hai khoảng lỗi tạo **duplicate** hoặc **message loss**.
3. Mô tả cơ chế retry của RocketMQ 5.x **PushConsumer/SimpleConsumer**, giới hạn retry và việc giữ **dead-letter messages**.
4. Thiết kế **idempotent consumer** và phân loại lỗi transient/permanent; không dùng retry như rate limiter.
5. Thực hiện quy trình điều tra **consumer lag, poison message, DLQ growth**, backfill/replay và reset offset có kiểm soát.
6. Phân biệt **RocketMQ offset/ACK**, **Kafka commitSync/commitAsync và offset per partition**, **RabbitMQ basic.ack/basic.nack và DLX**.
7. Xây dựng code mẫu Java phù hợp với ApsaraMQ 5.x gRPC và Kafka, có guardrails cho network, timeouts, retries và dữ liệu nhạy cảm.
8. Theo dõi metrics/traces, tính tác động đến RPO/RTO, throughput/chi phí và bảo vệ nguồn dữ liệu RDS/OSS.
9. Thực hành trong sandbox với thông điệp hợp lệ, lỗi tạm thời, lỗi vĩnh viễn và DLQ, có bằng chứng và cleanup.

### 1.2. Phạm vi và cảnh báo

- **Offset khác ACK** về API và cách lưu; không lấy cách commit Kafka áp nguyên vào RocketMQ 5.x PushConsumer.
- **Dead-letter queue** không phải nơi lưu trữ bất biến vĩnh viễn; retention, quota và quyền truy cập vẫn áp dụng.
- **Exactly-once ở mức side effect nghiệp vụ** không tự được bảo đảm chỉ nhờ broker có cơ chế retry hay transaction message.
- Tên API, default, edition và cách tính phí thay đổi theo **instance series, protocol SDK, region và phiên bản**. Các con số cụ thể trong bài được đánh dấu theo tài liệu ApsaraMQ 5.x/2026; phải kiểm tra instance thực trước production.
- Không chạy reset offset, purge queue, replay hàng loạt hoặc gửi email/thu tiền thật trong bài lab.

## 2. Ba khái niệm cốt lõi: vị trí, xác nhận và đường xử lý lỗi

| Khái niệm | Nghĩa thực tế | Ví dụ |
|---|---|---|
| **Topic** | Đường logic phân loại sự kiện | shop.orders.paid |
| **Queue/partition** | Đơn vị lưu trữ, phân phối và thứ tự | partition 2 chứa các event OrderPaid |
| **Consumer group** | Tập consumer cùng phối hợp xử lý một subscription | inventory-worker-group |
| **Message offset** | Tọa độ của message trong queue/partition | queue 2, offset 104 |
| **Consumer/committed offset** | Tiến độ được hệ thống lưu để tiếp tục sau restart | đã xác nhận tới message 103; Kafka commit next=104 |
| **ACK/success result** | Xác nhận việc xử lý message đã thành công theo protocol | RocketMQ SimpleConsumer ack |
| **NACK/failure result** | Thông báo lỗi hoặc không ACK, để broker retry | RabbitMQ basic.nack, RocketMQ listener FAILURE |
| **Inflight** | Message đã giao tới consumer nhưng chưa xác nhận | worker đang cập nhật RDS |
| **Retry** | Giao/lấy lại khi xử lý thất bại hoặc timeout | Lần 2 sau thời gian chờ |
| **DLQ/DLT** | Destination cho message lỗi sau khi hết chính sách xử lý | shop.orders.paid.dlq |
| **Consumer lag/backlog** | Chênh lệch giữa lượng message sẵn có và tiến độ đã xác nhận | 100.000 message chưa hoàn tất |
| **Retention** | Khoảng thời gian broker giữ message trong storage | Theo topic/instance policy |

**Điểm quan trọng:** message được ACK thành công thường **không bị xóa tức thì khỏi storage** ở log-based systems như RocketMQ/Kafka. Broker giữ theo **retention**, và những consumer groups khác vẫn có tiến độ riêng. RabbitMQ queue semantics và DLX khác: khi basic.ack thành công, thông điệp được loại khỏi queue tương ứng.

### 2.1. Sơ đồ vòng đời nghiệp vụ

~~~mermaid
flowchart LR
    PRODUCE["Order service\nOrderPaid event"] --> BROKER["ApsaraMQ topic\nstored messages"]
    BROKER --> RECEIVE["Inventory consumer\nreceive"]
    RECEIVE --> PROCESS{"Validate + idempotent\nDB transaction"}
    PROCESS -->|Success| ACK["ACK / Commit\nadvance progress"]
    PROCESS -->|Transient failure| RETRY["Retry after backoff\nor visibility timeout"]
    RETRY --> RECEIVE
    PROCESS -->|Permanent or exhausted| DLQ["DLQ / dead-letter topic\nretain for investigation"]
    DLQ --> REVIEW["Quarantine / repair /\ncontrolled replay"]
~~~

**Không phải mọi lỗi được broker tự chuyển ngay sang DLQ.** Phải kiểm tra **retry policy**, giới hạn số lần và **DLQ retention switch**. Đặc biệt, RocketMQ 5.x có thể **discard sau hết retry nếu chưa bật retain dead-letter messages**.

### 2.2. Broker không biết transaction DB của ứng dụng

Giả sử consumer xử lý OrderPaid:

1. Đọc event OrderPaid có event_id = E-1001.
2. Kiểm tra event_id đã xử lý chưa.
3. Trừ số lượng tồn kho trong RDS.
4. Ghi lịch sử đã xử lý vào một bảng idempotency.
5. COMMIT transaction RDS.
6. ACK broker.

Broker chỉ nhìn thấy **bước 6**, không biết liệu bước 3–5 đã commit chính xác chưa. Khi ACK bị mất do network, broker có thể giao lại sự kiện; bảng idempotency giúp bỏ qua tác động lần thứ hai.

## 3. Consumer group và offset hoạt động thế nào?

### 3.1. Offset thuộc queue hoặc partition, không phải toàn bộ topic

Một topic có 3 queues/partitions, mỗi queue có dãy offset riêng. Tọa độ một thông điệp là **topic + queue/partition + offset**, không phải một con số toàn cục cho mọi consumer.

~~~text
Topic: shop.orders.paid
Queue 0:  offset 0 --- 1 --- 2 --- 3 --- 4
Queue 1:  offset 0 --- 1 --- 2 --- 3
Queue 2:  offset 0 --- 1 --- 2 --- 3 --- 4 --- 5

Group inventory-worker:  tiến độ riêng trên từng queue
Group email-worker:      tiến độ riêng trên từng queue
Group analytics-worker:  tiến độ riêng trên từng queue
~~~

Mỗi group có thể xử lý **cùng một message một cách độc lập**. Khi tăng số worker trong một group, broker/client phân phối queues/partitions cho các thành viên. Nếu tổng partitions ít hơn số consumer instances, thêm workers có thể không tăng throughput; phần capacity vượt có thể ngồi chờ.

### 3.2. Offset có ba mốc khác nhau

| Mốc | Ý nghĩa | Lỗi khi hiểu sai |
|---|---|---|
| **MinOffset** | Đầu đoạn lịch sử còn được retention giữ | Muốn replay cũ hơn MinOffset là bất khả thi từ topic đó |
| **MaxOffset/Log end** | Đầu cuối dữ liệu đã lưu, theo semantics của broker | Không phải tất cả đều đã xử lý |
| **Consumer offset/committed position** | Vị trí consumer group đã ghi tiến độ | Có thể sau side effect hoặc trước, tùy code |

**Lag** thường dựa vào chênh lệch progress và log end, nhưng **RocketMQ 5.x còn tách ready/inflight messages**. Không dùng một công thức cộng/trừ đơn giản áp vào tất cả dashboard và SDK. **Lag 0** cũng không chứng minh dữ liệu side effect đã đúng nếu consumer ACK sai.

### 3.3. Committed offset của Kafka là vị trí tiếp theo

Ở Kafka, nếu consumer xử lý xong message có offset **41** trong partition P, khi commit đúng theo API offset map, giá trị commit là **42** (next message to read), không phải 41. Sau restart, consumer sẽ tiếp tục tại vị trí commit. Nếu commit 43 trước khi xử lý xong message 42, một lần crash có thể **bỏ qua 42**.

Với RocketMQ 5.x **PushConsumer**, SDK tự quản tiến độ khi listener trả **ConsumeResult.SUCCESS**; với **SimpleConsumer**, app gọi **ack** sau khi xử lý xong. Không tự xây một bảng offset trong RDS để thay thế broker nếu không có yêu cầu đặc biệt và đã hiểu protocol.

### 3.4. Retention và offset là hai trục độc lập

Một group có thể tiêu thụ xong message nhưng broker vẫn giữ tới hết retention. Ngược lại, nếu consumer ngừng quá lâu và message cũ đã hết retention, **không thể replay chỉ bằng reset offset**. Cần nguồn phục hồi khác: outbox, database log, object archive hoặc event store độc lập.

## 4. Khi nào consumer nhận lại cùng một message?

### 4.1. Bốn cửa sổ lỗi kinh điển

| Thời điểm lỗi | Tình trạng DB | Tình trạng ACK/offset | Hệ quả |
|---|---|---|---|
| Trước khi bắt đầu xử lý | Chưa có side effect | Chưa ACK | Retry, thường an toàn |
| Trong transaction trước COMMIT | DB rollback/không có side effect | Chưa ACK | Retry, phải biết transaction thực đã rollback |
| **Sau DB COMMIT nhưng trước ACK** | Side effect đã có | Chưa ACK | **Duplicate processing attempt**, cần idempotency |
| **Sau ACK nhưng trước DB COMMIT** | Side effect chưa chắc thành công | Broker coi xong | **Message loss ở mức nghiệp vụ** |
| ACK timeout không rõ thành công | DB có thể đã COMMIT | ACK status không chắc | Truy vấn idempotency key khi bị giao lại |

### 4.2. At-most-once, at-least-once và exactly-once

| Mô hình | Đặc điểm | Ví dụ |
|---|---|---|
| **At-most-once** | Có thể mất message, thường không trùng | ACK/commit trước xử lý |
| **At-least-once** | Không bỏ message dễ dàng, nhưng có thể giao trùng | Xử lý DB rồi ACK, có retry |
| **Effectively-once business result** | At-least-once + idempotency/transaction bảo vệ side effect | Unique event_id và conditional updates |
| **Exactly-once processing trong phạm vi broker** | Có thể có chức năng transaction chuyên biệt tùy sản phẩm | Kafka transactions hoặc RocketMQ transactional messages có giới hạn |
| **Exactly-once xuyên DB + email + OSS** | Không tự có chỉ từ broker; cần phối hợp chặt business workflow | Transactional outbox, dedupe, reconciliation, saga |

Đối với đơn hàng và thanh toán, mục tiêu thường là **ít nhất một lần vận chuyển nhưng chỉ một lần tạo hiệu ứng nghiệp vụ** bằng khóa nghiệp vụ, transaction constraints, idempotency records và reconciliation.

## 5. RocketMQ 5.x: consumer progress và bản chất ACK

### 5.1. Thông tin được broker lưu

Theo tài liệu **ApsaraMQ for RocketMQ 5.x — Consumer progress management**, một group duy trì vị trí tiêu thụ **trên broker**, độc lập với client process cụ thể. Khi worker restart, có thể tiếp tục từ tiến độ group đã lưu. Ở một group mới trên 5.x, initial consumer offset thường lấy **maximum offset tại thời điểm bắt đầu tiêu thụ**. Vì vậy **tạo group mới rồi publish trước khi group được kích hoạt** có nguy cơ không thấy các message cũ như mong muốn.

Nếu cần xử lý lịch sử, hãy **thiết lập group và quan sát subscription trước khi publish**, hoặc dùng tính năng reset offset theo thời gian trong retention range sau khi kiểm tra điều kiện.

### 5.2. CLUSTERING và ORDERED delivery

- **Concurrent delivery:** broker phân phối theo group để tăng throughput, retry có thể không giữ thứ tự nghiệp vụ tuyệt đối.
- **Ordered delivery:** trật tự theo **MessageGroup/queue semantics**; lỗi hoặc retry của message trước có thể chặn message kế tiếp trong cùng phạm vi ordering.
- **Broadcasting mode:** là tính năng theo SDK/protocol (gRPC 5.x không hỗ trợ broadcasting theo SDK matrix). Không lấy behavior broadcast của bản Remoting cũ để suy ra retry 5.x gRPC.

**Group-level delivery order** trong 5.x được định nghĩa khi tạo group và **không đổi sau đó** theo tài liệu Consumer groups. Trước khi chọn ordered group, xác minh tất cả producer gắn cùng business aggregate vào đúng **MessageGroup**.

### 5.3. So sánh PushConsumer và SimpleConsumer

| Đặc điểm | PushConsumer (gRPC 5.x) | SimpleConsumer (gRPC 5.x) |
|---|---|---|
| Lấy message | SDK tự fetch/dispatch listener | Ứng dụng gọi receive |
| Xác nhận | Listener trả **ConsumeResult.SUCCESS/FAILURE** | App gọi **ack(messageView)** |
| Thời gian xử lý | Phù hợp công việc ngắn/dự đoán được | Phù hợp công việc dài/khó dự đoán |
| Retry interval | Group retry policy, step/fixed theo ordered mode | **InvisibleDuration** khi receive |
| Xử lý timeout | SDK coi không hoàn tất là failure | Message hiện lại khi invisibility hết |
| Gia hạn xử lý | Phải xử lý trong timeout phù hợp | **ChangeInvisibleDuration** trước expiry |
| Parallelism | SDK quản lý threading | App quản thread và batch |
| Trường hợp sử dụng | Cập nhật DB nhỏ, email state nhanh | Import file, gọi downstream lâu, batch logic |

**Cảnh báo PushConsumer:** không đẩy message sang background thread rồi trả SUCCESS **trước khi việc ghi RDS hoặc gửi downstream hoàn tất**. SDK coi message đã xử lý xong, và lỗi xảy ra sau đó sẽ **không tạo retry**.

**Cảnh báo SimpleConsumer:** nếu xử lý thực tế mất 90 giây nhưng InvisibleDuration chỉ 30 giây, broker có thể giao message lần nữa khi worker đầu vẫn đang chạy. Phải chọn thời hạn hợp lý hoặc gia hạn **trước expiry**, đồng thời luôn giữ idempotency.
## 6. RocketMQ 5.x Consumption Retry: trạng thái và cấu hình

### 6.1. Retry là đường phục hồi khi lỗi hiếm, không phải luồng điều khiển chính

Tài liệu ApsaraMQ for RocketMQ khuyến nghị retry cho trường hợp:

- Kết nối RDS/Redis/downstream tạm thời bị timeout và dự kiến phục hồi.
- Một external dependency đang chậm trong thời gian ngắn.
- Xử lý lỗi hiếm, không phải lỗi có tính hệ thống trên mọi message.

Không nên lạm dụng retry cho:

- Điều kiện nghiệp vụ dự kiến như “hết hàng, cần chờ khách xác nhận”.
- Điều phối công việc cần trì hoãn vài ngày; hãy dùng **scheduled/delayed message** hoặc trạng thái workflow rõ ràng.
- Rate limiting chủ động; dùng **concurrency limits/backpressure**, không cố tình throw exception để tạo retry.
- JSON sai schema, thiếu field bắt buộc hoặc signature không hợp lệ; phải **quarantine/DLQ** có kiểm soát.

### 6.2. State machine của PushConsumer

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Inflight: receive/deliver
    Inflight --> Commit: success
    Inflight --> WaitingRetry: failure or timeout
    WaitingRetry --> Ready: backoff elapsed
    Inflight --> DeadLetter: attempts exhausted and retention ON
    Inflight --> Discard: attempts exhausted and retention OFF
    Commit --> [*]
    DeadLetter --> [*]
    Discard --> [*]
~~~

- **Ready:** message chưa được giao/đang chờ consumer.
- **Inflight:** đã giao, consumer đang xử lý mà broker chưa có kết quả.
- **WaitingRetry:** đã thất bại hoặc timeout và đang đợi retry interval.
- **Commit:** listener báo success, kết thúc vòng đời tiêu thụ thông thường.
- **DeadLetter:** hết lượt retry và được lưu ở dead-letter topic **nếu bật retain**.
- **Discard:** không lưu DLQ khi chính sách retain bị tắt.

**Thứ tự “retry đến khi đủ số lần rồi chuyển DLQ” là theo count của group**, không phải cùng một message được gọi trong một Java thread duy nhất. Nếu message có **ordered delivery**, việc chờ/retry có thể ảnh hưởng các message sau trong cùng ordering scope.

### 6.3. Retry count và retry interval

Với **RocketMQ 5.x gRPC PushConsumer** trong tài liệu cập nhật 06/2026:

| Thuộc tính | Mô tả |
|---|---|
| Maximum Retry Count mặc định | **16**, cấu hình group |
| Maximum được nêu cho PushConsumer | **1.000**, tùy policy/instance |
| Concurrent/unordered | Retry theo **step interval** |
| Ordered | Retry theo **fixed interval** |
| gRPC SDK | Nhận chính sách retry qua **consumer group metadata** |
| Remoting SDK | Một số cấu hình/limit retry vẫn theo **client-side**, không bị group gRPC settings chi phối |

Lịch step-backoff ví dụ của gRPC PushConsumer unordered:

| Retry | Khoảng chờ | Retry | Khoảng chờ |
|---|---|---|---|
| 1 | 10 giây | 9 | 7 phút |
| 2 | 30 giây | 10 | 8 phút |
| 3 | 1 phút | 11 | 9 phút |
| 4 | 2 phút | 12 | 10 phút |
| 5 | 3 phút | 13 | 20 phút |
| 6 | 4 phút | 14 | 30 phút |
| 7 | 5 phút | 15 | 1 giờ |
| 8 | 6 phút | 16 | 2 giờ |

Nếu vượt 16, tài liệu mô tả chờ 2 giờ cho những lần retry tiếp theo trong lịch ví dụ. **Các con số này không phải cấu hình chung của SimpleConsumer, RocketMQ 4.x/ONS hoặc Kafka.** Trước khi ước tính thời gian message sẽ vào DLQ, xem retry policy của consumer group và SDK type.

### 6.4. SimpleConsumer dùng thời gian ẩn

Khi ứng dụng gọi **receive(maxMessages, invisibleDuration)**, broker đánh dấu message không hiển thị cho các lần receive khác trong khoảng InvisibleDuration. Consumer:

- **ACK thành công trước expiry:** message hoàn tất.
- **Không ACK/worker chết:** hết thời gian ẩn, message có thể được giao lại.
- **Xử lý mất nhiều thời gian:** gọi **ChangeInvisibleDuration** trước khi hết hạn (và trước khi message đã ACK).
- **Một lần receive không có message:** có thể xảy ra dù topic có dữ liệu; nên poll lại có backoff, không coi đó là mất event.

Thời gian ẩn là **hạn bảo vệ xử lý**, không phải giới hạn tuổi của message hay broker retention. Không đặt vô hạn hoặc cực dài: một consumer chết có thể khiến phục hồi quá chậm. Không đặt quá ngắn: tạo concurrent duplicate processing.

### 6.5. Thời gian chờ retry khác độ trễ end-to-end

Một message có thể mất **thời gian đợi sẵn + thời gian xử lý + retry delay** trong mỗi vòng. Nếu DB outage kéo dài 20 phút, retries chậm đến DLQ là bình thường; **độ trễ nghiệp vụ** lớn hơn tổng khoảng chờ retry vì còn queueing và processing overhead.

SLO nên đo **từ event published tới business side effect được xác nhận**, không chỉ đo thời gian listener được gọi.

## 7. Dead-letter queue/topic trong RocketMQ 5.x

### 7.1. Chính sách nguy hiểm nhất: retention mặc định tắt

Theo tài liệu **ApsaraMQ for RocketMQ 5.x — Dead-letter messages (06/2026)**:

- Message retry vượt giới hạn trở thành **dead-letter message**.
- Theo mặc định, **dead-letter messages không được giữ lại**; nếu không bật retain, message bị **discard**.
- Khi bật **Retain Dead-letter Messages**, message được lưu vào **một dead-letter topic được cấu hình**.
- Message trong dead-letter topic là **một message mới có message ID mới**.
- **Body và user-defined properties** được giữ, nhưng không dùng broker message ID mới để dedupe với bản gốc.
- **Retention của DLQ bắt đầu từ lúc chuyển vào dead-letter topic**, không phải thời điểm publish message gốc.
- **Dead-letter topic không được là original topic**, không được dùng transactional/scheduled topic làm dead-letter topic theo giới hạn sản phẩm.
- Có thể dùng một dead-letter topic chung cho nhiều original topics, nhưng phải ghi **originalTopic** vào property để phục hồi đúng.

**Hệ quả:** không thể chỉ nói “đã bật retry nên không mất message”. Nếu business yêu cầu truy cứu lỗi, phải **bật retention trước khi lỗi xảy ra**, kiểm chứng topic đích và tạo alert.

### 7.2. Kiến trúc DLQ vận hành an toàn

~~~mermaid
flowchart LR
    MAIN["Topic shop.orders.paid"] --> GROUP["Consumer group inventory"]
    GROUP -->|Success| DONE["RDS side effect + ACK"]
    GROUP -->|Retry exhausted and retain ON| DEAD["Dead-letter topic\nshop.orders.paid.dlq"]
    DEAD --> INSPECT["DLQ inspector\nmetadata/trace/security"]
    INSPECT --> CLASS{"Repair decision"}
    CLASS -->|Permanent invalid| ARCH["Quarantine & ticket\nno blind replay"]
    CLASS -->|Transient now fixed| REPLAY["Controlled replay\nnew attempt/event id"]
    REPLAY --> MAIN
~~~

**DLQ processor** cần group riêng, quyền riêng, giới hạn tốc độ và **không chạy cùng business logic production bằng cách tự động trả mọi message về main topic vô hạn**. Nếu lỗi schema chưa sửa, replay tạo vòng lặp DLQ mới làm đầy topic và tăng hóa đơn.

### 7.3. Message metadata phải giữ gì?

Ví dụ envelope được producer tạo:

~~~json
{
  "eventId": "evt-4f3a1b",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-10027",
  "occurredAt": "2026-11-29T03:15:00Z",
  "tenantId": "tenant-lab",
  "traceId": "trace-123-demo",
  "payload": {
    "orderId": "order-10027",
    "currency": "VND",
    "amount": 150000
  }
}
~~~

Các trường **eventId, originalTopic, schemaVersion, business key, traceId** hữu ích để phân tích. Đừng đưa mật khẩu, AccessKey, payment PAN, toàn bộ PII hoặc signed OSS URLs không cần thiết vào message body/property; DLQ và logs có thể giữ chúng trong thời gian dài.

### 7.4. DLQ có phải bảo đảm message không bao giờ mất?

Không. Những tình huống vẫn cần plan:

- Retain DLQ OFF → discard.
- Topic đã hết retention → message bị loại theo chính sách.
- Broker/client misconfiguration → message chưa vào đúng DLQ.
- Consumer lỗi trước khi producer publish thành công → không có event để cứu.
- DLQ được consume và ACK trước khi lưu audit → có thể mất khả năng xử lý lại.
- Region bị sự cố và chưa có DR/replication → phụ thuộc khả năng khôi phục của service/region.
- Replay không có idempotency → tạo side effects trùng.

Do đó với sự kiện tiền bạc, cần **transactional outbox/inbox, idempotency và reconciliation**; DLQ là một trong các cơ chế vận hành, không phải hệ thống lưu trữ chứng từ giao dịch.

## 8. RocketMQ 5.x: thiết lập consumer group và retry/DLQ trên Console

**Preflight:** instance RocketMQ **5.x**, topic hợp lệ, đúng region/account/VPC, gRPC SDK tương thích, RAM role tối thiểu và project owner chấp thuận. Với **consumer group mới**, xác định **Concurrent** hay **Ordered** trước vì delivery order không đổi sau khi tạo.

1. Mở **ApsaraMQ for RocketMQ Console → Instances → instance 5.x**.
2. Vào **Groups → Create Group**; nhập Group ID gợi nhớ service, ví dụ **inventory-consumer-lab**.
3. Chọn **Consumption Pattern/Delivery Order** phù hợp: **Concurrent** thường đủ nếu idempotent; **Ordered** khi cùng aggregate bắt buộc tuần tự.
4. Mở **Advanced Settings / Retry and Dead-Letter Rules**.
5. Đặt **Retry Policy** (ví dụ exponential/step theo concurrent), **Maximum Retries** phù hợp SLO, tính toán thời gian từ event tới DLQ.
6. **Bật Retain Dead-letter Messages** nếu yêu cầu bảo vệ message lỗi; chỉ định **dead-letter target topic** khác original topic theo màn hình sản phẩm.
7. Kiểm tra dead-letter topic là loại hỗ trợ (normal hoặc ordered), IAM permissions, retention và subscriber group riêng.
8. Ghi cấu hình **groupId, topic, ordered flag, retry count, retry interval, DLQ topic, retention** vào runbook/IaC.
9. Chạy thử một event lab gây lỗi để xác nhận message vào DLQ (chọn retry count nhỏ theo budget/quyền, không thử trên shared production group).
10. Đặt cảnh báo cho **DLQ inflow** và **backlog**; kiểm tra nơi lưu ticket/trace/replay approvals.

**Quan trọng:** tùy instance/SDK type, chính sách retry/advanced settings có thể nằm ở phần khác. Với **client dùng Remoting protocol trên 5.x broker**, thiết lập client-side có thể chi phối retry, không phải giá trị từ Console gRPC. Phải ghi rõ protocol và version client trong change record.

## 9. Kafka: offset commit không giống RocketMQ ACK

### 9.1. Kafka commit theo partition và group

ApsaraMQ for Kafka dùng giao thức Kafka. Client Java có hai lựa chọn:

- **Auto-commit** mặc định thường bật; thuộc tính **enable.auto.commit=true**, **auto.commit.interval.ms** trong tài liệu ApsaraMQ thường **1.000 ms**.
- **Manual commit**: đặt **enable.auto.commit=false**, sau khi side effect thành công mới gọi **commitSync()** hoặc **commitAsync()**.
- **auto.offset.reset=earliest/latest/none** áp dụng khi không có committed offset hợp lệ, **không phải cách di chuyển offset của group đang hoạt động về một vị trí bất kỳ**.

Một user mới dùng **group.id mới** và latest có thể không đọc được lịch sử cũ, trong khi group có committed offsets vẫn tiếp tục từ điểm đã commit dù đổi auto.offset.reset. Không thay group ID tùy tiện để “sửa lag” vì có thể tạo consumer mới xử lý song song toàn bộ event.

### 9.2. Thời điểm commit quyết định data loss hoặc duplicate

~~~mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer
    participant DB as RDS
    K->>C: poll offset=41
    C->>DB: Begin transaction
    DB-->>C: COMMIT successful
    C->>K: commit offset=42
    Note over C,K: Crash after DB COMMIT before offset commit?
    K->>C: Rebalance/restart -> offset=41 again
    C->>DB: Idempotency prevents double write
~~~

Không commit offset **42** khi message 41 còn xử lý async. Nếu nhiều partitions và nhiều workers, chỉ commit **liên tiếp các offsets đã hoàn tất** trong từng partition; đừng commit một offset cao nhất trong khi một message cũ hơn vẫn chưa hoàn tất.

### 9.3. Kafka không có DLQ broker tự động theo mặc định

Theo **ApsaraMQ for Kafka — Best practices for consumers (10/2026)**, Kafka **không cung cấp native dead-letter queue semantics** như RocketMQ retry/DLQ. Cần tự tạo **dead-letter topic** và producer publish message lỗi vào đó (hoặc dùng Kafka Connect/Stream processing framework có error handling riêng).

Luồng tối thiểu:

1. Xử lý message; nếu transient thì retry bounded/backoff có kiểm soát.
2. Nếu permanent hoặc retries cạn, publish vào **dead-letter topic** với headers original topic, partition, offset, event_id và error class.
3. Chờ **broker ACK** việc publish DLQ.
4. **Sau đó mới commit source offset**, nếu policy cho phép bỏ qua message gốc.
5. Nếu DLQ publish thất bại, **không commit source offset**; dừng/pause và alert.

**Cửa sổ lỗi vẫn tồn tại:** publish DLQ thành công rồi crash trước source commit → message có thể được publish vào DLQ **lần nữa**. Dedupe theo **original topic + partition + offset** hoặc business event_id, không theo message ID mới. Khi cần atomicity mạnh, xem các chức năng Kafka transactions trong đúng phạm vi Kafka topics/offsets; **DB RDS không tự trở thành một phần của Kafka transaction**.

### 9.4. Retry topic hay blocking retry?

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| Retry tại consumer cùng partition | Giữ thứ tự, đơn giản | Poison message chặn partition, tăng lag |
| Tạo retry topic riêng | Không chặn partition chính lâu | Mất thứ tự tương đối, cần delay scheduler/policy |
| DLQ sau hết lượt | Cô lập message lỗi, dễ điều tra | Cần quản lý retention, owner và replay |
| Fail-fast permanent validation | Tránh retry vô ích | Cần quyết định có quarantine/ack đúng contract |
| Tăng số consumer instances | Có thể giảm lag do throughput | Không chữa lỗi schema hoặc RDS outage |

**Không dùng retry topic như hàng đợi trì hoãn vô hạn**: nếu mỗi lỗi tạo một message mới rồi commit original ngay, phải có **attempt count, event lineage, max age và alert** để biết event chưa bao giờ được xử lý thành công.
## 10. RabbitMQ: ACK, NACK, DLX và không có consumer offset kiểu Kafka

### 10.1. RabbitMQ quản tiến độ bằng delivery acknowledgments

Với **ApsaraMQ for RabbitMQ**, dữ liệu đi qua **exchange → queue → consumer**. Client nhận **delivery tag** trong AMQP channel và phản hồi:

- **basic.ack:** xác nhận đã xử lý, broker loại message khỏi queue.
- **basic.nack / basic.reject với requeue=true:** trả lại queue để giao tiếp, có thể bị **redelivery rất nhanh**.
- **basic.nack / basic.reject với requeue=false:** reject, có thể **dead-letter** qua **Dead-Letter Exchange (DLX)** đã cấu hình.
- **Consumer đóng channel/crash khi message còn unacked:** message có thể được giao lại theo queue semantics.

Không có khái niệm **committed consumer offset per partition** để gọi reset về 15:00 như Kafka. Đừng cố tìm nút Kafka offset reset trong RabbitMQ.

### 10.2. Dead-letter Exchange và Dead-letter Queue

~~~mermaid
flowchart LR
    EX["orders.exchange"] --> Q["orders.work.queue"]
    Q --> CON["Consumer"]
    CON -->|basic.ack| DONE["Processed"]
    CON -->|basic.nack requeue=true| Q
    CON -->|basic.nack requeue=false| DLX["orders.dead.exchange"]
    Q -->|TTL expired / retry limit| DLX
    DLX --> DLQ["orders.dead.queue"]
    DLQ --> OPS["Review & replay workflow"]
~~~

Một queue **phải có DLX và binding** nếu muốn lưu dead letters. Nếu không cấu hình DLX, message reject hoặc vượt retry limit có thể bị **xóa**, không tự xuất hiện trong một queue thần kỳ.

Theo tài liệu ApsaraMQ for RabbitMQ cập nhật 2026:

- **x-dead-letter-exchange** và **x-dead-letter-routing-key** cấu hình tuyến dead-letter.
- DLX/queue ở **cùng vhost**; cross-vhost dead-letter không được hỗ trợ.
- DLX configuration khi tạo queue có thể **không thay đổi trực tiếp sau khi tạo**; cần chiến lược recreate/migrate có kiểm soát.
- Message dead-letter có headers như **x-death**, **x-first-death-reason**, **x-first-death-queue** giúp phân tích.
- Retry delivery attempts mặc định có thể là **16** theo instance policy; giới hạn khác nhau giữa Serverless/Subscription/Enterprise/Platinum. Không giả định mọi subscription cho phép 64 lần.
- Message TTL và queue retention có giới hạn theo sản phẩm (tài liệu FAQ nêu tối đa khoảng **3 ngày** ở các trường hợp tương ứng); phải kiểm tra account/instance cụ thể.

### 10.3. TTL và retry delay

Một pattern RabbitMQ phổ biến là:

1. Consumer thất bại.
2. Publish sang **retry queue** với TTL hoặc routing delay được hỗ trợ.
3. Khi TTL hết, message qua DLX để được route về work queue.
4. Sau quá N lần, chuyển vào dead queue.

Pattern này cần bảo vệ **loop không giới hạn**, cập nhật **attempt header**, đúng DLX bindings và hạn chế burst. Ở ApsaraMQ for RabbitMQ còn có **server-side consumption retry policy** theo loại instance; tránh tự tạo **hai cơ chế retry chồng lên nhau** mà không kiểm soát total attempts.

### 10.4. Prefetch và unacked messages

**basic.qos(prefetch)** giới hạn số messages chưa ACK gửi tới consumer, giúp giữ memory và giảm công việc đang treo. Với một worker chậm do RDS:

- Prefetch quá lớn làm nhiều message bị giữ ở **unacked**, không được worker khác xử lý.
- Prefetch quá nhỏ giới hạn throughput.
- NACK requeue=true liên tục tạo **hot-loop**, không phải exponential backoff.
- Consumer cần có **timeout, retry policy và DLQ** theo loại lỗi.

Theo tài liệu RabbitMQ của Alibaba Cloud, với tình trạng timeout/blocking có thể bắt đầu prefetch=1 rồi đo thực tế; đây là **mốc gợi ý** chứ không phải cấu hình tối ưu cho mọi workload.

## 11. Simple Message Queue (MNS) và EventBridge: không trộn các tầng retry

Alibaba Cloud còn có **Simple Message Queue (trước đây gọi MNS)** và **EventBridge**. Một hệ thống có thể dùng EventBridge gửi sự kiện tới RocketMQ, MNS hoặc HTTP target. Cần phân biệt **retry ở tầng nào**:

| Thành phần | Tiến độ/ACK | Retry/DLQ |
|---|---|---|
| ApsaraMQ for RocketMQ 5.x | Group offset + Push result/Simple ACK | Consumer group retry + DLQ retain setting |
| ApsaraMQ for Kafka | Committed offset theo group/partition | Application/framework retry topic và dead-letter topic |
| ApsaraMQ for RabbitMQ | AMQP delivery ACK/NACK trên queue | Queue retry policy + DLX/DLQ |
| Simple Message Queue | Receipt/visibility semantics theo API | Visibility timeout + DLQ policy theo queue |
| EventBridge EventBus/Rules | Event delivery result tới target | Retry policy và dead-letter target theo rule/delivery |
| **Message Integration tasks** | Task-level processing/delivery | **Backoff/exponential policy riêng**, DLQ có thể disabled mặc định |

Một tài liệu **ApsaraMQ Message Integration — Retry and dead-letter** (2026) mô tả retry **3 lần default backoff** hoặc chế độ **176 lần/ngày** và DLQ **disabled by default** cho **Message Integration task**. **Đây không phải default của RocketMQ gRPC PushConsumer** (thường 16 retries). Khi chẩn đoán event mất giữa các dịch vụ, phải biết nó lỗi ở **EventBridge route, Message Integration task, broker publish hay business consumer**.

## 12. Phân loại lỗi để chọn ACK, retry hay DLQ

### 12.1. Decision matrix cho OrderPaid

| Loại lỗi | Ví dụ | Hành động đề xuất |
|---|---|---|
| Thành công | RDS commit đã hoàn tất | ACK/SUCCESS/commit |
| Trùng event đã xử lý | event_id đã có trong inbox | ACK, không side effect lại |
| Transient network | RDS connection timeout | Retry bounded/backoff, không ACK |
| Throttling/overload | RDS connection pool cạn, rate limit | Backpressure, circuit breaker, retry có giới hạn |
| Dependency unavailable | Inventory API lỗi 503 | Retry hoặc delay queue tùy SLA |
| Permanent schema invalid | Thiếu orderId, sai JSON | Quarantine/DLQ; không lặp vô hạn |
| Unsupported schema version | Consumer chỉ hiểu v1 nhưng event v3 | DLQ + fix/upgrade schema |
| Business terminal | Đơn đã canceled; không được trừ kho | Ghi trạng thái terminal/compensation, ACK nếu hợp đồng xử lý như vậy |
| Ambiguous DB commit | Commit timeout, không biết thành công? | Đọc idempotency key/transaction state, retry an toàn |
| Security failure | Signature invalid, tenant mismatch | Reject/quarantine + security alert; không log raw secret |
| Non-deterministic bug | NPE chỉ xảy ra với một payload | DLQ sau bounded attempts, fix và replay |

**Không dùng DLQ làm nơi bỏ qua mọi lỗi kinh doanh:** xử lý “hết hàng” có thể là một business outcome được ghi nhận, không phải lỗi technical cần retry. Cần định nghĩa terminal states và hợp đồng xử lý độc lập.

### 12.2. Retry budget và backoff có jitter

Retry liên tục làm nặng một DB đã quá tải. Một hàm backoff tham khảo:

\[
delay_n=\min(delay_{\max},delay_{\mathrm{base}}\cdot 2^{n-1}) + jitter
\]

Ví dụ base=1s, max=30s, jitter ngẫu nhiên 0–20% (policy **ứng dụng tự thiết kế**):

| Attempt | Delay cơ sở |
|---|---:|
| 1 | 1s |
| 2 | 2s |
| 3 | 4s |
| 4 | 8s |
| 5 | 16s |
| 6 | 30s (cap) |

Nếu broker đã có retry/backoff, **không ngủ thêm vô hạn trong consumer thread**; điều này giữ slot inflight, có thể hết timeout và tạo duplicate. Chọn **broker retry, retry topic hoặc async orchestration** theo SLO. Với **RocketMQ 5.x PushConsumer**, hãy để group policy làm retry chính. Với **SimpleConsumer**, chọn InvisibleDuration và điều chỉnh nếu xử lý lâu.

### 12.3. Retry storm

Giả sử 5.000 consumer tasks cùng gọi RDS, DB bị lỗi 5 phút. Khi DB phục hồi, tất cả retry cùng lúc có thể tạo **connection storm**:

- Max connections bị vượt, tạo thêm lỗi.
- P95/p99 tăng, consumer timeout, broker redeliver.
- DLQ tăng dù lỗi gốc đã hết.
- Tăng instances ACK vô hạn càng làm DB quá tải.

Giải pháp: **bounded concurrency, exponential backoff+jitter, circuit breaker, per-service rate limits, RDS pool sizing, stop-the-bleeding policy**, rồi drain backlog có kiểm soát. Không reset offset tới latest để xóa backlog khi chứa sự kiện thanh toán hoặc đơn hàng quan trọng.

## 13. Idempotent consumer: bảo vệ giao dịch nghiệp vụ

### 13.1. Unique event_id là điều kiện quan trọng

Mỗi business event phải có ID ổn định qua mọi lần giao và retry. **RocketMQ broker message ID có thể đổi khi chuyển sang dead-letter topic**, nên dùng **business event_id** do producer tạo thay vì phụ thuộc message ID broker.

Một mô hình **inbox table** trong RDS MySQL:

~~~sql
-- Chỉ minh họa trên database thử nghiệm.
CREATE TABLE processed_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE inventory_balance (
  sku VARCHAR(64) NOT NULL PRIMARY KEY,
  quantity BIGINT NOT NULL
) ENGINE=InnoDB;
~~~

**Nội dung inbox là trạng thái giao dịch**, khác một Redis TTL cache dùng làm khóa chống trùng tạm thời. Redis SETNX có thể giúp giảm tải nhưng không bảo đảm atomicity với transaction RDS nếu Redis thành công còn RDS rollback.

### 13.2. Transactional inbox pattern

Pseudo-flow cho mỗi event **InventoryReserveRequested**:

~~~text
BEGIN RDS TRANSACTION
  INSERT (consumer_name,event_id) INTO processed_event
  IF duplicate key:
      ROLLBACK/END; treat as already processed
  ELSE:
      UPDATE inventory_balance
          SET quantity = quantity - requested_qty
          WHERE sku = ? AND quantity >= requested_qty
      IF affected_rows != 1:
          ROLLBACK; classify business outcome separately
      ELSE:
          COMMIT
ACK broker ONLY AFTER COMMIT SUCCESS
~~~

Trong thực tế, nếu không đủ tồn, có thể **ghi trạng thái rejection + inbox trong cùng transaction** rồi ACK và phát event InventoryRejected qua outbox, thay vì rollback và retry vô hạn.

### 13.3. Ví dụ Java JDBC: transaction + dedupe

Đoạn sau là lõi xử lý độc lập broker, sử dụng **prepared statements** và transaction RDS:

~~~java
import java.sql.*;
import javax.sql.DataSource;

public final class InventoryEventHandler {
    private final DataSource ds;
    public InventoryEventHandler(DataSource ds) { this.ds = ds; }

    public void reserve(String consumerName, String eventId,
                        String sku, long quantity) throws SQLException {
        if (quantity <= 0) throw new IllegalArgumentException("quantity");
        try (Connection c = ds.getConnection()) {
            c.setAutoCommit(false);
            try {
                // Dedupe row and business update share ONE RDS transaction.
                try (PreparedStatement mark = c.prepareStatement(
                     "INSERT INTO processed_event(consumer_name,event_id) VALUES(?,?)")) {
                    mark.setString(1, consumerName);
                    mark.setString(2, eventId);
                    try {
                        mark.executeUpdate();
                    } catch (SQLIntegrityConstraintViolationException duplicate) {
                        if (duplicate.getErrorCode() != 1062) throw duplicate;
                        c.rollback();
                        return; // MySQL duplicate key: already processed.
                    }
                }

                try (PreparedStatement update = c.prepareStatement(
                     "UPDATE inventory_balance SET quantity=quantity-? " +
                     "WHERE sku=? AND quantity>=?")) {
                    update.setLong(1, quantity);
                    update.setString(2, sku);
                    update.setLong(3, quantity);
                    if (update.executeUpdate() != 1) {
                        // Business decision: model rejection, not endless retries.
                        throw new IllegalStateException("Insufficient inventory");
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                c.setAutoCommit(true);
            }
        }
    }
}
~~~

**Giới hạn của snippet:** ví dụ xác định MySQL duplicate-key bằng **vendor error code 1062** và SQLIntegrityConstraintViolationException; driver khác có thể dùng exception hierarchy/SQLState khác, nên cần kiểm chứng thực nghiệm trước khi dùng. Một lỗi **insufficient inventory** không nên retry vô hạn; production phải lưu trạng thái từ chối nghiệp vụ và outbox/inbox nhất quán thay vì để riêng một RuntimeException lặp đi lặp lại. Ví dụ tập trung giải thích **ranh giới transaction**; bước tiếp theo cần hoàn thiện typed error classification, metrics và outbox trước production.

**Nếu DB COMMIT thành công nhưng ACK thất bại**, broker redeliver. Lần tới INSERT phát hiện duplicate và return, rồi ACK; tồn kho **không bị trừ hai lần**. Nếu DB rollback, inbox cũng rollback, nên lần retry có thể xử lý lại.

### 13.4. Idempotency không chỉ là tránh INSERT trùng

Một workflow có thể gửi email, upload OSS object hoặc gọi API thanh toán sau khi cập nhật RDS. Dedupe inbox bảo vệ **những side effects nằm trong cùng transaction RDS**, không bảo vệ tác vụ bên ngoài. Cần:

- Transactional outbox để phát command tiếp theo đáng tin cậy.
- Idempotency key khi gọi payment provider/email provider có hỗ trợ.
- Object key duy nhất, conditional write hoặc versioning khi ghi OSS.
- Reconciliation job so RDS trạng thái với bên thứ ba.
- Compensation workflow khi bước không thể rollback.

## 14. Transactional outbox: tránh mất event khi producer lỗi

### 14.1. Dual-write problem

Producer xử lý đơn hàng:

1. COMMIT RDS orders.payment_status = PAID.
2. Publish OrderPaid lên RocketMQ.
3. Network/broker lỗi trước publish.

DB đã xác nhận thanh toán nhưng event không bao giờ tới inventory service. Nếu đổi thứ tự publish trước rồi COMMIT RDS, consumer có thể nhận OrderPaid khi transaction DB thực tế rollback.

### 14.2. Outbox pattern

~~~mermaid
sequenceDiagram
    participant API as Order service
    participant DB as RDS MySQL
    participant REL as Outbox publisher/CDC
    participant MQ as ApsaraMQ RocketMQ
    participant C as Inventory consumer
    API->>DB: BEGIN; update orders + INSERT outbox_event
    DB-->>API: COMMIT
    REL->>DB: Read pending outbox rows / binlog CDC
    REL->>MQ: Publish OrderPaid with stable eventId
    MQ-->>REL: Broker send success
    REL->>DB: Mark published / advance CDC checkpoint
    MQ->>C: Deliver (possibly more than once)
    C->>DB: Inbox dedupe + inventory TX
    C-->>MQ: ACK after commit
~~~

DB transaction chứa **business state + outbox record** cùng lúc; publisher có thể retry khi broker lỗi. Publisher vẫn có thể publish trùng nếu broker ACK bị mất trước khi đánh dấu published, vì vậy **consumer phải idempotent**.

### 14.3. RocketMQ transactional messages khác outbox

ApsaraMQ for RocketMQ có **transactional messages** với half-message và transaction check mechanism để phối hợp một số điều kiện local transaction. Tuy nhiên:

- Không phải XA transaction tự động bao trùm RDS, Redis, OSS và bên thứ ba.
- Cần triển khai chính xác **local transaction listener/checkback** theo SDK/version.
- Broker có thể kiểm tra trạng thái transaction khi phản hồi không rõ; code phải dựa trên trạng thái bền vững.
- Với workload phức tạp, transactional outbox vẫn là phương án cần đánh giá, có thể đơn giản hóa reconciliation.

Không hứa exactly-once business effect chỉ vì chọn message type “Transaction”.
## 15. Ví dụ Java RocketMQ 5.x gRPC PushConsumer

Đây là ví dụ **lõi callback** dùng SDK **rocketmq-client-java 5.x**, phù hợp với nhóm consumer **Concurrent**. Tên class/API dựa trên tài liệu chính thức RocketMQ 5.x. Trước khi build thật phải thêm dependency/SDK version đúng instance và cấu hình authentication (RAM/STS/credentials) theo tài liệu; snippet không nhúng AccessKey.

### 15.1. Listener phải xử lý xong trước SUCCESS

~~~java
// Excerpt: ApsaraMQ for RocketMQ 5.x gRPC SDK.
// Các import cần có: org.apache.rocketmq.client.apis.*,
// org.apache.rocketmq.client.apis.consumer.*,
// org.apache.rocketmq.client.apis.message.*,
// java.util.Collections.
ClientServiceProvider provider = ClientServiceProvider.loadService();

String topic = System.getenv("ROCKETMQ_TOPIC");
String group = System.getenv("ROCKETMQ_CONSUMER_GROUP");
String endpoint = System.getenv("ROCKETMQ_ENDPOINT");

FilterExpression filter = new FilterExpression("*", FilterExpressionType.TAG);

PushConsumer consumer = provider.newPushConsumerBuilder()
    .setConsumerGroup(group)
    .setClientConfiguration(
        ClientConfiguration.newBuilder().setEndpoints(endpoint).build())
    .setSubscriptionExpressions(Collections.singletonMap(topic, filter))
    .setMessageListener(messageView -> {
        try {
            // 1. Decode và validate schemaVersion + eventId.
            // 2. Ghi RDS trong transaction với inbox dedupe.
            // 3. Chỉ sau DB COMMIT mới trả success.
            applyEventIdempotently(messageView); // Hàm ứng dụng tự hiện thực.
            return ConsumeResult.SUCCESS;
        } catch (IllegalArgumentException invalid) {
            // Nếu chưa lưu durable quarantine thì FAILURE để broker
            // retry theo chính sách rồi DLQ (nếu Retain DLQ ON).
            logErrorWithoutSensitivePayload(invalid);
            return ConsumeResult.FAILURE;
        } catch (Exception transientOrUnknown) {
            logErrorWithoutSensitivePayload(transientOrUnknown);
            return ConsumeResult.FAILURE;
        }
    })
    .build();

// Giữ process sống, theo dõi readiness và close() khi SIGTERM;
// không để callback return trước khi transaction hoàn tất.
~~~

**Chú thích:** Hai hàm **applyEventIdempotently** và **logErrorWithoutSensitivePayload** là phần do ứng dụng định nghĩa, không phải SDK methods. Ví dụ chưa trình bày dependency injection/credentials, exception hierarchy hay lifecycle đầy đủ; khi tích hợp Spring Boot, quản **consumer.close()** trong shutdown hook, không giữ AccessKey trong source.

### 15.2. Chọn SUCCESS/FAILURE đúng hợp đồng

- **Database COMMIT thành công** → SUCCESS.
- **Event đã có trong inbox và không cần side effect mới** → SUCCESS.
- **Transient error** → FAILURE, broker retry theo group.
- **Permanent invalid** → FAILURE để đến DLQ nếu policy đã được cấu hình và còn lượt retry, hoặc **ghi bền vững vào quarantine riêng rồi SUCCESS** nếu business contract cho phép bỏ qua. Không trả SUCCESS trước khi bản ghi lỗi được lưu có kiểm chứng.
- **Long-running async task** → không được trả SUCCESS ngay sau khi enqueue một Future không bền vững. Dùng SimpleConsumer hoặc durable handoff mà callback có thể xác nhận đã commit.

Với workload **Ordered**, nhận diện business MessageGroup và thử lỗi để xác nhận message sau không vượt qua message trước theo thiết kế.

## 16. Ví dụ Java RocketMQ 5.x SimpleConsumer: receive, ACK và invisibility

SimpleConsumer phù hợp khi cần tự giới hạn lượng message đang xử lý, ví dụ đọc file lớn từ OSS hoặc chạy xử lý vượt thời gian callback thông thường.

~~~java
// Excerpt: ApsaraMQ for RocketMQ 5.x gRPC SDK.
// Import theo tài liệu chính thức:
// ClientServiceProvider, ClientConfiguration,
// SimpleConsumer, FilterExpression, FilterExpressionType,
// MessageView, ClientException, Duration, List, Collections.

ClientServiceProvider provider = ClientServiceProvider.loadService();
String topic = System.getenv("ROCKETMQ_TOPIC");
String group = System.getenv("ROCKETMQ_CONSUMER_GROUP");
String endpoint = System.getenv("ROCKETMQ_ENDPOINT");

SimpleConsumer consumer = provider.newSimpleConsumerBuilder()
    .setConsumerGroup(group)
    .setClientConfiguration(
        ClientConfiguration.newBuilder().setEndpoints(endpoint).build())
    .setSubscriptionExpressions(Collections.singletonMap(
        topic, new FilterExpression("*", FilterExpressionType.TAG)))
    .build();

while (!Thread.currentThread().isInterrupted()) {
    try {
        // SDK receives a batch, with initial invisibility of 60 seconds.
        List<MessageView> batch = consumer.receive(10, Duration.ofSeconds(60));

        for (MessageView msg : batch) {
            try {
                applyEventIdempotently(msg); // Durable DB work, synchronous.
                consumer.ack(msg);            // ACK only AFTER COMMIT.
            } catch (BusinessValidationException permanent) {
                // Không ACK ngay trừ khi đã ghi durable quarantine.
                // Để retry -> DLQ khi chính sách Retain DLQ ON.
                logErrorWithoutSensitivePayload(permanent);
            } catch (Exception failed) {
                // Không ACK: sau invisibility message được thử lại.
                logErrorWithoutSensitivePayload(failed);
            }
        }
    } catch (ClientException brokerError) {
        // Log/error metrics; bounded backoff ở vòng receive.
        logErrorWithoutSensitivePayload(brokerError);
        Thread.sleep(1000L);
    }
}

consumer.close();
~~~

**Đây là excerpt minh họa, không phải một class compile-ready:** các hàm xử lý/báo lỗi, BusinessValidationException và import cần người học triển khai. **Thread.sleep** có checked InterruptedException; production cần catch và restore interrupt flag. Ngoài ra một batch 10 messages có thể **tốn hơn 60 giây** khi xử lý tuần tự. Nếu mỗi event là tác vụ dài, cần nhận ít message hơn hoặc gọi **ChangeInvisibleDuration** đúng API **trước expiry**; không ACK sau khi invisibility hết rồi tin chắc chỉ có một worker xử lý. Phải có **bounded concurrency** và graceful shutdown.

### 16.1. Không nên ACK message khi lỗi chưa được ghi nhận

Một số chương trình bắt tất cả Exception rồi ACK để “giữ lag bằng 0”. Đây là **mất message ở cấp nghiệp vụ**: message không còn cơ hội retry, cũng không vào DLQ. Chỉ ACK một message thất bại sau khi đã **persist durable error record** và đã xác nhận chính sách chấp nhận đưa nó ra khỏi primary path.

### 16.2. Không gia hạn visibility tùy tiện

- Gia hạn trước khi timeout.
- Tránh gia hạn mãi vì worker bị treo.
- Giới hạn số lần/total wall-clock, có metrics về job duration.
- Dùng idempotency để tránh worker cũ và mới cùng ghi khi network partition.
- Nếu cần xử lý 30 phút, cân nhắc chia job thành các bước nhỏ có checkpoint trong RDS/OSS và event mới; không dùng một message như một distributed lock dài vô hạn.
## 17. Ví dụ Java ApsaraMQ for Kafka: manual offset commit

Đây là pattern **synchronous one-record-at-a-time**, ưu tiên dễ hiểu hơn throughput. Không chạy nhiều KafkaConsumer threads cùng chia sẻ một object consumer vì KafkaConsumer không thread-safe; mỗi thread có consumer/group membership riêng theo chuẩn.

### 17.1. Cấu hình client

~~~properties
# Kafka client properties, placeholders, lấy endpoint/credentials từ môi trường.
bootstrap.servers=<KAFKA_BOOTSTRAP_SERVERS>
group.id=inventory-lab-v1
enable.auto.commit=false
auto.offset.reset=none
max.poll.records=20
# SASL_SSL/SASL_PLAINTEXT, security.protocol, sasl.mechanism,
# sasl.jaas.config phải theo instance, VPC và tài liệu auth.
~~~

**auto.offset.reset=none** giúp fail nếu chưa có committed offset hợp lệ. Nếu là **group mới trong lab**, chọn earliest/latest có chủ đích và ghi rõ phạm vi cần xử lý; nếu group đã có offset, auto.offset.reset không tự rewind. Với production, tham số **max.poll.interval.ms** phải đủ cho batch processing (hoặc pause + worker commit coordination); quá hạn có thể bị rebalance và duplicate.

### 17.2. Xử lý rồi commit next offset

~~~java
// Excerpt Java Kafka client, key/value String deserializer đã cấu hình.
// KafkaConsumer, ConsumerRecord, ConsumerRecords, TopicPartition,
// OffsetAndMetadata, KafkaProducer, ProducerRecord, Collections.

try (KafkaConsumer<String, String> consumer = createConsumer(props);
     KafkaProducer<String, String> dlqProducer = createDlqProducer(props)) {
    consumer.subscribe(Collections.singletonList("shop.orders.paid"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> polled =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> rec : polled) {
            TopicPartition tp = new TopicPartition(rec.topic(), rec.partition());

            try {
                processAndCommitBusinessDb(rec.value()); // RDS inbox TX.
            } catch (PermanentMessageException bad) {
                // Producer ACKs DLQ publish BEFORE source offset commit.
                // Attach original topic/partition/offset/eventId as headers.
                ProducerRecord<String, String> dead =
                    createDeadLetterRecord(rec, bad);
                dlqProducer.send(dead).get(); // Broker delivery ACK or throws.
            } catch (Exception transientError) {
                // No commit. Stop/pause and retry with bounded strategy;
                // do not silently process later records then commit past this one.
                throw new RuntimeException("Source message not handled", transientError);
            }

            // The NEXT offset is the current offset + 1.
            consumer.commitSync(Collections.singletonMap(
                tp, new OffsetAndMetadata(rec.offset() + 1)));
        }
    }
}
~~~

**Excerpt:** helper methods/errors are application-defined; imports, serializers, auth, **WakeupException**/interrupt handling, broker config and shutdown must be completed. **Publish DLQ + commit source offset are not atomic** unless a compatible Kafka transaction is explicitly used; a crash between them can duplicate dead-letter copies. Use stable **original topic + partition + offset + eventId** for dedupe, and retain DLQ records with limited PII.

### 17.3. Khi chạy song song nhiều partitions

Lời giải ví dụ commit per record có thể nhiều broker requests, không tối ưu throughput. Khi chuyển sang batch/parallelism:

- Đọc batches nhỏ, xử lý mỗi partition đúng thứ tự theo contract.
- Duy trì **last contiguous successful offset** của từng partition, không chỉ MAX offset đã thấy.
- Commit các offsets đã được xác nhận bền vững; tách source group khỏi DLQ group.
- Khi rebalance/revoke, dừng nhận tasks mới, hoàn thành hoặc hủy tasks có kiểm soát, commit vị trí an toàn, không để worker cũ tiếp tục ghi không có fencing.
- Giới hạn per-partition inflight và xử lý error path riêng.
- Nếu cần throughput cao với retry topic, đánh giá order guarantees đã bị mất khi chuyển message sang retry topics.

### 17.4. Consumer offset reset an toàn trong Kafka

Với ApsaraMQ for Kafka, có chức năng **Reset Consumer Offset** trong Console. Tài liệu yêu cầu **dừng tất cả consumers trong group trước reset** để tránh running consumer ghi offset mới đè lên giá trị vừa reset. Chọn:

- **To earliest/point-in-time:** sẽ xử lý lại dữ liệu trong retention, phải có idempotency và capacity.
- **To latest:** bỏ qua backlog; **có thể mất các business events chưa xử lý**.
- **Specific offset:** chỉ khi API/Console/SDK hỗ trợ và đã xác định đúng partition; có thể cần kiểm tra offset retention.

Không thao tác reset cho group xử lý thanh toán, inventory hay security audit nếu chưa có **approval, snapshot progress, reconciliation và rollback plan**.

## 18. Ví dụ RabbitMQ Java ACK/NACK/DLX

### 18.1. Cấu hình DLX cho queue lab

~~~java
// Java RabbitMQ client minh họa: exchange/queue phải nằm cùng vhost.
// Thực thi chỉ trên sandbox được cấp quyền.
channel.exchangeDeclare("orders.work.exchange", "direct", true);
channel.exchangeDeclare("orders.dead.exchange", "direct", true);

channel.queueDeclare("orders.dead.queue", true, false, false, null);
channel.queueBind("orders.dead.queue", "orders.dead.exchange", "dead");

Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "orders.dead.exchange");
args.put("x-dead-letter-routing-key", "dead");

channel.queueDeclare("orders.work.queue", true, false, false, args);
channel.queueBind("orders.work.queue", "orders.work.exchange", "paid");

channel.basicQos(5); // Bounded unacknowledged messages.
~~~

**Thực tế:** queue/exchange có thể đã được team platform tạo trong Console/IaC; không tự declare khác properties trên queue shared. ApsaraMQ for RabbitMQ có **server-side max delivery attempts** và giới hạn thay DLX bindings; xác minh edition/permissions trước khi đổi topology.

### 18.2. Handler trong callback

~~~java
// RabbitMQ Java client, autoAck=false.
// deliveryTag có scope theo channel.
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    try {
        processAndCommitBusinessDb(delivery.getBody());
        channel.basicAck(tag, false);           // Single message ACK.
    } catch (InvalidMessageException permanent) {
        // DLX configured: send to dead-letter path; no blind requeue.
        channel.basicNack(tag, false, false);
    } catch (Exception transientFailure) {
        // Ví dụ minh họa: cần retry delay có policy, tránh hot loop.
        channel.basicNack(tag, false, true);
    }
};

channel.basicConsume("orders.work.queue", false, callback, consumerTag -> {});
~~~

**Lưu ý:** requeue=true có thể tái giao tức thì và tạo hot-loop. Mẫu này chỉ phù hợp với **retry policy có độ trễ thực** đã được cấu hình và kiểm thử. Nếu không, dùng retry queue/TTL/DLX với bounded attempts. RabbitMQ Java Channel thường **không thread-safe cho concurrent publishes/acks**; callback concurrency, delivery tags và channel ownership phải được quản đúng. **AutoAck=false** là điều kiện để chỉ ACK sau side effect.

### 18.3. Vì sao không dùng kiểu reset offset như Kafka?

RabbitMQ queue loại thông điệp ra khỏi queue sau ACK, thay vì giữ consumer offsets để re-read lịch sử theo partition. Muốn replay phải có **DLQ/archive/source of truth** hoặc cơ chế queue re-publish; không thể quay tiến độ về 10:00 chỉ bằng “offset reset” cho message đã ACK.
## 19. Reset consumer offset và replay: thao tác khắc phục có thể gây mất dữ liệu

### 19.1. Ba mục đích khác nhau

| Mục đích | Thao tác | Rủi ro |
|---|---|---|
| **Reprocess** khi logic consumer sai | Chuyển group offset về quá khứ còn trong retention | Duplicate side effects, đọc lạnh, tăng tải RDS |
| **Skip backlog** khi message thực sự không cần nữa | Chuyển tới latest | **Bỏ qua tất cả messages chưa xử lý**, có thể mất dữ liệu |
| **Khởi tạo group mới đọc lịch sử** | Tạo group/subscription, chọn initial offset theo API | Group mới có thể mặc định latest, lỡ messages cũ |
| **DLQ replay** | Publish lại các message đã kiểm tra từ DLQ | Lặp lỗi/nhân bản nếu không có idempotency |
| **Disaster recovery region** | Đồng bộ/reconcile consumer progress giữa regions | Đồng bộ offset bất đồng bộ có thể replay trùng |

**Reset offset không phải một phép rollback database.** Nếu event đã gửi email, trừ kho, ghi RDS hay tạo object OSS, reset không đảo các side effects này. Chỉ thay **vị trí tiếp tục đọc** của consumer group.

### 19.2. Quy trình an toàn với RocketMQ 5.x

1. **Định danh chính xác instance, region, topic, group và protocol SDK**. Không sửa group của service khác.
2. **Chụp hiện trạng**: thời gian, group lag, consumer progress, message retention range, inflight/waiting retry, số message theo loại.
3. Xác định objective: phải **reprocess event cụ thể** hay muốn **skip một backlog** đã được owner xác nhận không còn giá trị?
4. Kiểm tra **idempotency** và downstream capacity; với 1 triệu events cũ, tính thời gian backfill và khả năng RDS connection pool.
5. Lập **change ticket**, business owner và on-call approval; ghi phương án rollback.
6. Giảm/dừng traffic consumer theo hướng dẫn của **5.x group/Console** để tránh các in-flight writes đè logic reset; lưu ý một số tài liệu 4.x nêu điều kiện online khác, không áp dụng máy móc.
7. Vào **ApsaraMQ → Instances → Groups → Group Details → Reset Consumer Offset** (hoặc API **ResetConsumeOffset**).
8. Chọn đúng topic và phương thức: **LATEST_OFFSET** hoặc **SPECIFIED_TIME** theo 5.x API thực; không tự gửi raw queue offset nếu API không hỗ trợ.
9. Xác nhận thời điểm nằm trong **message retention window**; không thể rewind dữ liệu đã bị dọn.
10. Sau reset, khởi chạy consumers theo tốc độ giới hạn, so **business invariants** trước/sau và theo dõi DLQ/lag.
11. Đối chiếu bất kỳ message nào không replay được, đặc biệt **scheduled/delayed** hoặc **WaitingRetry**; API 5.x chỉ reset **visible messages** theo tài liệu.
12. Ghi kết quả và chốt tác động; chỉ tuyên bố completed khi đã phục hồi nghiệp vụ thực chứ không chỉ khi lag về 0.

### 19.3. Sơ đồ reset và hậu quả

~~~mermaid
flowchart LR
    LOG["Queue offsets\n100 ... 199"] --> POS["Committed group offset 180"]
    POS --> BACK["Reset to time near offset 120"]
    BACK --> REPLAY["Replay ~60 retained events\nmay duplicate old side effects"]
    POS --> SKIP["Reset to latest 200"]
    SKIP --> LOST["Offsets 180..199 skipped\nbusiness loss unless approved"]
~~~

**Không coi reset về timestamp là chính xác tới từng transaction**: broker có thể chọn offset gần nhất theo timestamp và queue. Muốn replay riêng một business event, ưu tiên **message trace/query + dedicated replay topic/group hoặc DLQ inspector** nếu sản phẩm hỗ trợ; tránh lùi cả group cho một event.

### 19.4. Điều kiện version/retention

- **RocketMQ 5.x** có cơ chế group offset server-side, reset theo latest hoặc specified time; API ví dụ **ResetConsumeOffset**.
- **RocketMQ 4.x** có cách vận hành/SDK/protocol khác; tài liệu 4.x có hạn chế broadcasting, TCP/HTTP, retention tối đa 3 ngày trong hướng dẫn đó. Không dùng các hạn mức ấy cho mọi 5.x instance.
- **Kafka** reset theo Console/CLI/client APIs, yêu cầu stop consumers trước reset và quan tâm partition assignment.
- **RabbitMQ** không có Kafka-style retained offset reset sau ACK; cần DLQ/archive và republish.
- **Global Message Replication** của RocketMQ có thể đồng bộ consumer progress giữa regions bất đồng bộ, nên failover vẫn có duplicate; thiết kế theo idempotency.

## 20. DLQ runbook: inspect, classify, repair, replay

### 20.1. Đừng replay ngay mọi dead-letter message

Một DLQ entry có thể là:

- **Malformed payload:** producer gửi sai JSON và schemaVersion.
- **Unsupported event version:** consumer cũ không hiểu event mới.
- **Business invariant violation:** stock negative, wrong currency, tenant mismatch.
- **Transient outage dài:** RDS timeout kéo dài tới khi hết lượt retry.
- **Resource starvation:** thread pool hoặc connection pool quá tải.
- **Security incident:** signature invalid, message độc hại hoặc URL chứa credential.

Nhóm vận hành phải xác minh **nguyên nhân**, phạm vi event bị ảnh hưởng và giải pháp trước khi republish. Với invalid signature/security, có thể cần lưu chứng cứ rồi **không replay**.

### 20.2. Dữ liệu tối thiểu cho một DLQ case

| Trường | Mục đích |
|---|---|
| originalTopic, groupId, partition/queue | Phục hồi route và owner |
| eventId / businessKey | Dedupe và reconciliation |
| original broker message ID | Lookup trace ban đầu |
| dead-letter message ID | Lookup bản mới trong DLQ |
| schemaVersion | Chọn parser/handler |
| firstFailedAt / lastFailedAt | Tính độ trễ và incident window |
| attemptCount / errorClass | Phân biệt transient/permanent |
| checksum / payload pointer | Đối chiếu không lộ PII vào logs |
| traceId / correlationId | Liên kết producer/consumer/RDS |
| owner / ticket / decision | Audit và phê duyệt replay |
| replayedAt / replayVersion | Ngăn replay lặp vô hạn |

Message ID của RocketMQ **thay đổi khi vào dead-letter topic**; vì vậy **original eventId** phải là khóa chính cho dedupe, nếu không một message lỗi sau replay có thể xuất hiện như sự kiện hoàn toàn mới.

### 20.3. Quy trình DLQ replay bốn mắt

~~~mermaid
flowchart TD
    ALERT["DLQ count > 0\nor age exceeds SLO"] --> INSPECT["Inspect metadata and sanitized sample"]
    INSPECT --> CLASS{"Cause?"}
    CLASS -->|Bad schema/business invalid| QUAR["Quarantine + defect ticket"]
    CLASS -->|Dependency fixed| VALID["Validate new consumer version\nidempotency / replay scope"]
    VALID --> APPROVE["Business owner + operator approval"]
    APPROVE --> REPLAY["Rate-limited replay\nstable eventId, new attempt metadata"]
    REPLAY --> CHECK["RDS/business reconciliation\nconsumer success, DLQ not growing"]
    CHECK --> DEC{"Correct?"}
    DEC -->|No| STOP["Stop replay and investigate"]
    DEC -->|Yes| CLOSE["Close ticket and retain audit"]
~~~

1. Dùng **DLQ consumer group riêng** có quyền read-only hoặc controlled consume; không dùng worker production group.
2. Định danh loại lỗi, bảng RDS/OSS/consumer owner bị ảnh hưởng và sensitive fields.
3. Fix producer schema/consumer code hoặc dependency trước khi replay.
4. **Dry-run** một tập nhỏ trên sandbox hoặc shadow consumer không gây side effects.
5. Kiểm tra inbox dedupe và retry policy; chuẩn bị **batch size/rate limits**.
6. Được owner duyệt, chỉ replay **những event được chọn**, giữ stable eventId/business key và thêm **replayAttempt/replayedBy/ticket** vào metadata.
7. Publish vào **main topic hoặc dedicated repair topic** theo contract; broker send phải ACK.
8. Chờ business consumer xử lý và đối soát RDS/inventory/payment, theo dõi message traces.
9. Nếu có lỗi lặp, **stop**, không tiếp tục vòng retry→DLQ→replay.
10. Ghi closure: số message thành công/bị loại, time window, data correction, chi phí và action items.

### 20.4. Poison message và head-of-line blocking

Với **ordered messages** hoặc Kafka xử lý per partition, một message hỏng có thể chặn tất cả messages phía sau. Có ba lựa chọn nghiệp vụ:

- **Fail closed:** giữ thứ tự, tạm dừng partition/group đến khi fix/replay; phù hợp ledger/inventory sequence.
- **Quarantine + continue:** ghi lỗi bền vững vào DLQ rồi tiến tiếp; phù hợp log/telemetry khi cho phép gap tạm thời.
- **Compensation/rebuild:** đưa business aggregate sang trạng thái chờ sửa, tiếp tục các aggregates khác; yêu cầu schema và workflow rõ.

Không có lựa chọn duy nhất luôn đúng. Với tiền/stock, việc bỏ qua một event rồi xử lý event sau có thể làm state sai; **lưu được DLQ** không đồng nghĩa nghiệp vụ đạt tính nhất quán.

## 21. Monitoring: consumer lag, ready/inflight, DLQ và SLO

### 21.1. RocketMQ 5.x metrics chính thức

Theo tài liệu Dashboard 2026, **consumer lag** có thể được diễn giải bằng **ready + inflight messages** đối với consumer group/topic/queue ở bối cảnh tương ứng:

\[
\mathrm{ConsumerLag}=\mathrm{ReadyMessages}+\mathrm{InflightMessages}
\]

- **Ready:** message đã sẵn sàng để kéo nhưng chưa được client nhận.
- **Inflight:** đã được client nhận nhưng chưa xác nhận.
- **Consumer lag time:** tuổi của **message chưa ACK sớm nhất** so với thời điểm Ready; quan trọng cho SLO freshness.
- **Ready message queue time:** tuổi của message Ready sớm nhất.
- **WaitingRetry:** cần xem retry status riêng khi điều tra, không mặc định cộng vào công thức cho mọi dashboard/SDK.

Các metric tham khảo trong CloudMonitor:

| Metric | Tên được tài liệu nêu | Ý nghĩa |
|---|---|---|
| Consumer lag group | **ConsumerLag** | Số message chưa hoàn tất trong group |
| Consumer lag theo group/topic | **ConsumerLagPerGidTopic** | Localize topic |
| Consumer lag time group | **ConsumerLagLatencyPerGid** | Độ trễ lớn nhất theo group |
| Consumer lag time group/topic | **ConsumerLagLatencyPerGidTopic** | Độ trễ theo topic |
| Throttled receive group | **ThrottledReceiveRequestsPerGid** | Quota/throttling |
| Dead-letter inflow | **rocketmq_send_to_dlq_messages** (metrics metadata) | Số message rơi vào DLQ/min |
| Dead-letter lưu còn lại | Backlog của **DLQ topic group** | DLQ chưa xử lý |

**Đừng đặt ngưỡng cảnh báo chỉ theo số lượng lag tuyệt đối.** 1.000 message backlog có thể bình thường trong một phút flash sale, nhưng **10 events trễ 30 phút** có thể vi phạm SLA thanh toán. Kết hợp **count + age + business importance + consumer errors**.

### 21.2. Tham chiếu SLO cho cửa hàng trực tuyến

| Luồng | SLO nội bộ minh họa | Metric/kiểm tra |
|---|---|---|
| OrderPaid → InventoryReserved | 99,9% hoàn tất trong 30 giây | Event-to-side-effect latency |
| OrderPaid → Email notification | 99% hoàn tất trong 5 phút | Success count, email provider ACK |
| OrderPaid → Analytics | 99% trong 15 phút | Kafka/RocketMQ lag + warehouse watermark |
| DLQ critical | Mọi message phải có owner/ticket trong 15 phút | DLQ inflow, untriaged age |
| Consumer duplicates | 0 duplicate business effects | Inbox unique events, business reconciliation |
| Poison events | Không chặn toàn bộ service quá error budget | Ordered lag/partition metrics |

Đây là **SLO đề xuất** cho ví dụ, **không phải SLA do Alibaba Cloud bảo đảm**. Mục tiêu phải được chủ nghiệp vụ duyệt dựa trên yêu cầu thanh toán, quản kho và email.

### 21.3. Lag có thể giảm trong khi nghiệp vụ vẫn sai

Nếu code trả SUCCESS/ACK trước DB commit, broker báo backlog giảm rất nhanh nhưng inventory không cập nhật. Do đó cần **business acknowledgements**: số events đã nhận, số RDS transaction commits, số idempotent skips, số DLQ, số reconciliation mismatch. Một dashboard chỉ có consumer lag sẽ bỏ sót lỗi nghiêm trọng nhất.

### 21.4. Cảnh báo và trace

- **Ready backlog tăng bền vững:** throughput consumer thấp hơn producer, shard/partition bottleneck.
- **Inflight tăng:** consumer xử lý chậm, RDS pool chờ, thread pool bão hòa, timeout.
- **WaitingRetry nhiều:** dependency lỗi tạm thời hoặc poison pattern, cần inspect error class.
- **DLQ inflow > 0** ở event quan trọng: alert cho on-call sớm.
- **Oldest message age** vượt SLO: ưu tiên hơn count khi topic ít events nhưng business-critical.
- **Retry rate** tăng đột biến sau deploy: có thể là schema/callback regression.
- **Message trace** nối producer send → broker receive → delivery result → retry/DLQ nếu SDK/feature hỗ trợ.
- **Data source** RDS/OSS/MSE/DNS: đo latency/5xx để phân biệt lỗi consumer và downstream.

Tài liệu RocketMQ 5.x cho biết message trace hỗ trợ OpenTelemetry và có các trường delivery/response time, dead-letter time, invisibleDuration với SimpleConsumer; không phải mọi protocol/SDK cũ đều bật traces mặc định.

### 21.5. Observability theo 4 lớp

~~~mermaid
flowchart LR
    SLS["SLS / ARMS traces\nbusiness eventId"] --> DASH["Reliability dashboard"]
    RMQ["RocketMQ metrics\nlag, retries, DLQ"] --> DASH
    RDS["RDS / OSS / network\nlatency and errors"] --> DASH
    BIZ["Business reconciliation\norders vs inventory"] --> DASH
    DASH --> ONCALL["Runbook + on-call\nseverity and owner"]
~~~

Logs phải có **eventId, topic, group, consumer version, traceId, attempt count, duration, failure class** nhưng **không** chứa raw customer PII, auth tokens hay full payload khi không cần.
## 22. Bảo mật, quyền truy cập và chống lỗi dữ liệu trong DLQ

### 22.1. Tách RAM management với messaging ACL

ApsaraMQ for RocketMQ 5.x có ít nhất hai lớp bảo mật:

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| **RAM** | Ai được tạo/xóa instance, topic, group, reset offset và xem Console/OpenAPI | Platform operator có quyền quản topic lab |
| **Instance ACL: IP whitelist** | Máy/client IP nào được truy cập instance qua VPC/Internet | Chỉ dải IP ECS/ACK của service |
| **Instance ACL: user authentication** | Client user nào được publish/subscribe topic và group | inventory-worker chỉ được subscribe shop.orders.paid |
| **VPC/Security Group** | Network route và ingress/egress | Private endpoint và egress theo VPC |
| **TLS/connection security** | Bảo vệ thông điệp trên đường truyền theo endpoint/protocol | SDK kết nối TLS khi hỗ trợ |
| **Application authorization** | Tenant/event nào được phép tác động DB/OSS | Tenant ID + business entitlement |
| **RDS/OSS IAM** | Worker có quyền side effects tối thiểu | UPDATE inventory, PutObject vào prefix riêng |

**RAM có thể quản lý tài nguyên cloud mà không cấp client-level publish/subscribe.** Theo tài liệu Security 2026, ApsaraMQ for RocketMQ dùng **ACL riêng cho IP và user auth**. Một số instances có cơ chế intelligent auth mà người dùng mặc định truy cập rộng trên instance; để cô lập applications cần kiểm tra **ACL-based authentication** đã được enable và grant từng topic/group.

**Lưu ý quan trọng:** tài liệu nêu IP whitelist trong RocketMQ 5.x có thể mặc định **chưa giới hạn IP**, chỉ khi cấu hình mới lọc địa chỉ. Không giả định mọi instance đã private mặc định. Nếu tài nguyên ở VPC, dùng private endpoint và đặt whitelist theo network design; không mở 0.0.0.0/0 để chữa timeout.

### 22.2. Phân quyền người vận hành DLQ và reset offset

- **Developer:** xem message trace đã redacted ở dev/test, không reset prod offset.
- **Consumer service role:** subscribe đúng topic/group, không xóa topic, không đổi retry/DLQ group policy.
- **DLQ operator:** đọc dead-letter topic, ghi ticket, không tự publish hàng loạt nếu chưa có approval.
- **Replay service role:** publish vào repair topic với quota, audit và expiry.
- **Platform admin:** quản instance/resource, approvals, billing và rollback.
- **Security auditor:** xem audit/ACL/rotation mà không cần đọc raw payload.

Khi cấp quyền **ResetConsumeOffset**, coi đó là thao tác **data-affecting** vì có thể bỏ qua backlog hoặc replay tạo side effects trùng. Áp **least privilege, change approval và audit**.

### 22.3. Không đưa PII và secrets vào retry/DLQ logs

Retry/DLQ giữ message lâu hơn đường xử lý bình thường. Nếu OrderPaid body chứa customer_phone, address hoặc payment token:

- Một message trace/log có thể ghi nhầm raw payload.
- DLQ reader hoặc replay tool có thể cho người không được duyệt xem dữ liệu nhạy cảm.
- Retention/data residency có thể xung đột chính sách xóa PII.
- Dump DLQ vào OSS public bucket để điều tra là sự cố bảo mật.

Giữ payload tối thiểu: **eventId, orderId, tokenized references, schemaVersion**. Dữ liệu cần bí mật tra từ **RDS/OSS private** với quyền phù hợp, mã hóa at rest/in transit và audit truy vấn. Thiết kế riêng retention cho DLQ và quarantine evidence.

### 22.4. Schema evolution và replay compatibility

Message có thể tồn tại trong DLQ 7 ngày; trong lúc đó consumer đã nâng từ schema v1 lên v3. Khi replay, service cần:

1. Đọc **schemaVersion** rõ ràng.
2. Có backward-compatible deserializer hoặc migration adapter.
3. Không mặc định field mới required đối với event cũ.
4. Thống nhất enum, decimal/currency/timezone.
5. Kiểm tra dữ liệu nhạy cảm và invalid signature, tránh deserialization gadget/unsafe polymorphic typing.
6. Bảo vệ against **replay attacks** bằng event IDs, authorization và max-age policy.
7. Test trước trên sandbox với captured/sanitized payload.

**DLQ replay là một lần xử lý message mới**, không có quyền vượt qua validation/security chỉ vì nó xuất phát từ broker đáng tin cậy.

## 23. Chi phí và capacity planning cho retry và DLQ

### 23.1. Cấu trúc chi phí

| Hạng mục | Phát sinh từ đâu? | Cách kiểm soát |
|---|---|---|
| RocketMQ non-Serverless instance compute | Spec/TPS capacity, subscription/pay-as-you-go | Right-size, upgrade theo sustained load |
| RocketMQ Serverless | Theo model request/TPS, instance, reserved+elastic | Đọc đúng billing mode của instance |
| Message storage | Message size × retention, bao gồm history chưa hết TTL | Retention theo RPO/replay window |
| DLQ topic và storage | Dead-letter copies lưu như message mới | Bật có chủ đích, expiry/inspection policy |
| Retry traffic | Broker/API calls và consumer compute, tùy billing | Giảm lỗi permanent, bounded retries |
| Public network | Internet ingress/egress theo model | Private endpoint qua VPC |
| ACK/ECS consumers | CPU/RAM/Pod instances, autoscaling | HPA theo lag cùng guardrail |
| RDS/Redis/OSS downstream | Mỗi lần retry có thể sinh truy vấn/network/IO | Inbox dedupe, circuit breaker |
| SLS/ARMS/CloudMonitor | Logs, traces, retention và alert channels | Sampling và data minimization |
| Kafka capacity | Throughput/disk/partitions, broker instances | Sizing và retention đúng |
| RabbitMQ queue | Throughput/connection/queue storage theo gói | QoS/prefetch, DLX retention |

**Các khoản phí không giống nhau giữa sản phẩm**. RocketMQ 5.x có **Serverless** và **non-Serverless** billing; Kafka pay-as-you-go thường tính capacity/disk/partitions ngay cả khi không có message, nên **dừng consumer không dừng billing**.

### 23.2. Retention và storage

Theo tài liệu RocketMQ 5.x **usage limits**, message retention được cấu hình trong khoảng **24–720 giờ** ở các loại instance hỗ trợ. Giá storage có thể được tính theo **GB × thời gian**, và DLQ copies làm tăng usage; phải đối chiếu Storage Fees/Serverless Billing chính thức ở region.

Ví dụ lý thuyết:

- 1 triệu message/ngày, mỗi message trung bình 2 KiB → khoảng **1,95 GiB/ngày**, chưa tính metadata/replicas/index.
- Retention 7 ngày → khoảng **13,7 GiB** dữ liệu message gốc (trước overhead và compression).
- Nếu 1% vào DLQ, số message DLQ mới = **10.000/ngày**, cần cộng storage thêm theo retention.
- Một retry storm có thể làm tăng **network/consumer/RDS request load**, dù không làm dữ liệu gốc tăng theo tỉ lệ tương ứng.
- Giá thực dựa trên **billing item, instance series, region, traffic, storage cycle và topic count**.

**Đừng đặt retention 720 giờ chỉ vì có thể**: tăng cửa sổ replay nhưng tăng storage cost. Nếu business cần audit 7 năm, dùng RDS/outbox/OSS archive đúng compliance, không biến message broker thành kho lưu vĩnh viễn.

### 23.3. Backlog drain time

Một ước lượng:

\[
T_{\mathrm{drain}}\approx
\frac{B_{\mathrm{initial}}}{\mu_{\mathrm{consumer}}-\lambda_{\mathrm{producer}}}
\quad \text{khi }\mu_{\mathrm{consumer}}>\lambda_{\mathrm{producer}}
\]

Trong đó:

- **B_initial:** backlog đầu kỳ.
- **lambda_producer:** tốc độ incoming events/s.
- **mu_consumer:** tốc độ consumer **xử lý và ACK thành công** events/s.

Ví dụ backlog **120.000 messages**, incoming **500/s**, consumer xác nhận **800/s** → net drain **300/s**, cần khoảng **400 giây** (~6 phút 40 giây) nếu tốc độ ổn định, không có retry overhead. Nếu consumer chỉ đạt 400/s, backlog sẽ **tăng** 100 messages/s; mua thêm storage không giải quyết vấn đề.

Đo throughput thực tế bằng **business commit rate**, không chỉ broker receive TPS. Một RDS bị nghẽn có thể làm nhiều consumer nhận message mà không ACK, khiến inflight tăng và retry storm.

### 23.4. Partition/queue scaling và ordering

- Thêm consumer instances chỉ giúp khi topic có **đủ queues/partitions** và workload không bị giới hạn bởi một key ordering hot.
- Ordered messages theo một MessageGroup có thể bị **head-of-line blocking** khi một event lỗi.
- Tăng partition count của Kafka có thể **thay đổi key-to-partition mapping**, ảnh hưởng ordering theo key nếu producer không kiểm soát; cần rollout plan.
- Backoff và visibility windows phải phù hợp consumer concurrency; nhiều retries có thể đẩy throughput theo chiều ngược.
- Scale ACK HPA theo lag phải có **max replicas** để không tạo RDS connection storm.
- Đặt throttle/rate limiter cho replay tools và DLQ workers.

### 23.5. Dự báo theo chi phí/lợi ích nghiệp vụ

Nếu consumer error rate tăng từ 0,1% lên 10%, đừng chỉ hỏi hóa đơn RocketMQ tăng bao nhiêu. Hãy đo:

1. Số retry attempts và dead-letter inflow.
2. Thời gian từ publish tới business state hợp lệ.
3. CPU/network và DB connections từ retries.
4. Số requests bị trùng và idempotent skips.
5. Phí và nhân sự điều tra/replay.
6. Rủi ro mất đơn, sai tồn, trễ email và SLA penalties.

**Chi phí lớn nhất của retry sai có thể là sai dữ liệu**, không phải phí message broker.

## 24. Ma trận xử lý sự cố thường gặp

| Triệu chứng | Giả thuyết | Kiểm tra ưu tiên |
|---|---|---|
| Producer báo success, consumer không nhận | Group mới initial latest, sai topic/tag/group, endpoint | Message trace, subscription, initial offset |
| Consumer lag lớn | Consumer chậm, RDS pool cạn, partitions thiếu | Ready/inflight, throughput, RDS metrics |
| Lag giảm nhưng RDS không đổi | ACK/commit trước side effect, no-op handler | Message trace, inbox, DB transaction logs |
| Message xử lý hai lần | DB COMMIT trước ACK crash hoặc invisibility ngắn | Inbox eventId, trace, timeout |
| Consumer restart xử lý lại hàng loạt | Committed offset cũ, Kafka auto-commit không đúng | Consumer group offset, rebalance records |
| Một message chặn cả nhóm | Ordered head-of-line hoặc Kafka poison partition | MessageGroup/partition, errorClass |
| Retry quá nhanh | Rabbit requeue hot-loop hoặc client local retry | Retry config, client logs, QoS |
| Retry không diễn ra | ACK lỗi, broadcasting/SDK mode, retention hết | Listener result, protocol/version, policy |
| DLQ không có message sau max retry | RocketMQ 5.x retain OFF, DLX không cấu hình | Group advanced settings, DLQ topic, message trace |
| DLQ có message nhưng không tra được original | Broker ID thay ở DLQ, thiếu eventId/originalTopic | User properties, mapping, trace |
| DLQ tăng sau deploy | Schema version không tương thích, bad code | Compare release versions, payload samples |
| Message ở WaitingRetry vẫn nhận sau reset | Reset chỉ áp visible messages | Retry state, consumer trace |
| Kafka bị mất message sau DB failure | Auto-commit/commit trước process | Consumer config, offset timeline |
| Kafka DLQ duplicate | Publish DLQ thành công rồi crash trước commit | DLQ dedupe key original topic/partition/offset |
| RabbitMQ queue unacked tăng | Prefetch quá lớn hoặc worker treo | basic.qos, consumer connection, channel |
| HTTP/SASL/gRPC connection refused | VPC/whitelist/ACL/TLS/cert sai | Endpoint, network, credentials, SDK |
| Billing tăng khi không còn traffic | Instance/topic/storage vẫn được provisioned | Billing mode, resource inventory |
| Gửi email hai lần | Không idempotent external side effect | Provider idempotency, notification_outbox |
| Replayed events làm tồn kho âm | Không có inbox/dedupe hoặc event order sai | RDS constraints, event sequence, replay approvals |
| Không thể reset về tuần trước | Retention window không đủ | MinOffset/retention, event archive |
| Consumer group bỗng rebalance nhiều | Đổi replicas, poll quá chậm, heartbeat | Client logs, max.poll.interval, node health |

### 24.1. Incident response khi lag tăng

1. Xác nhận **instance/region/topic/group**, thay đổi release mới nhất và severity.
2. Xem **ready vs inflight vs retry** và **oldest message age**; tránh chỉ nhìn count.
3. Truy message trace cho một vài **business eventIds** đã redacted.
4. Xem logs/metrics Spring Boot, ACK Pods, JVM GC, thread pool, RDS/OSS latency và throttling.
5. Phân biệt **insufficient consumer capacity** với **bug/poison message**.
6. Nếu thiếu capacity và downstream khỏe, scale có giới hạn; nếu RDS nghẽn, **giảm concurrency** trước.
7. Nếu schema bug, rollback consumer version hoặc sửa handler, không xóa backlog.
8. Theo dõi retry/DLQ và business commit rate trong khi phục hồi.
9. Ước lượng drain time và cập nhật stakeholder theo SLO.
10. Ghi incident, time to detect/restore và guardrails mới.

### 24.2. Incident response khi DLQ bắt đầu tăng

1. Xác minh **Retain Dead-letter Messages** đã bật và DLQ target có retention/quota.
2. Phân nhóm errorClass/schemaVersion/producer version từ metadata, không log raw PII.
3. Tìm lỗi chung do deploy, dependency outage, thay đổi schema hoặc expired credentials.
4. Bảo vệ DLQ topic khỏi unauthorized readers/writers.
5. Fix nguyên nhân, test sandbox/small sample rồi replay có approval và rate limit.
6. Đối soát business side effects, ghi kết quả thay vì chỉ xóa DLQ count.
7. Kiểm tra DLQ worker ACK sau lưu evidence/processing, tránh mất item cần điều tra.

**Không xóa DLQ khi đang khắc phục chỉ để làm biểu đồ đẹp**. Nếu một hệ thống đã commit sai, việc mất messages sẽ ngăn reconciliation và làm sự cố nặng hơn.
## 25. Bài thực hành sandbox: retry, idempotency và DLQ của RocketMQ 5.x

**Mục tiêu:** trong một môi trường an toàn có chủ sở hữu, tạo và tiêu thụ các sự kiện tồn kho giả, quan sát retry, kiểm tra không trừ kho hai lần khi duplicate và xác minh dead-letter message được giữ để điều tra.

### 25.1. Quy tắc an toàn trước khi chạy

- Chỉ dùng **RocketMQ 5.x sandbox instance** và **RDS MySQL lab** hoặc một mock database in-memory có hỗ trợ transaction; không dùng production/shared groups.
- Người học có budget/quota/authorization của account, region, VPC và các topics/groups lab. Nếu chưa có tài nguyên, thực hiện **lab trên giấy**.
- Có **gRPC Java SDK** tương thích, TLS/ACL user và IP whitelist được cấp sẵn theo Console.
- Không dùng payment, email provider hoặc OSS production; event chỉ có **sku và quantity giả**.
- Đặt **consumer group mới** với **Concurrent delivery** và **Retain Dead-letter Messages ON** *trước khi* thử lỗi.
- Chỉ hạ **Maximum Retry Count xuống 1–2** khi đây là group lab riêng đã có phép, để không chờ lịch retry mặc định quá lâu.
- Ghi cost owner: RocketMQ instance, topic count, storage, ACK/ECS workers, RDS sandbox và monitoring.
- Không reset offset hoặc purge queue trên một topic/group có consumer khác đang dùng.

### 25.2. Tài nguyên và naming

| Resource | Tên gợi ý | Quyền/giới hạn |
|---|---|---|
| RocketMQ 5.x instance | instance sandbox đã được cấp | Pay-as-you-go theo ngân sách |
| Normal topic | **shop.lab.inventory.request** | Producer lab publish |
| Consumer group | **inventory-lab-006** | gRPC PushConsumer hoặc SimpleConsumer |
| Dead-letter topic | **shop.lab.inventory.dead** | Retain ON, không trùng original |
| DLQ inspector group | **inventory-lab-dlq-review** | Chỉ consumer DLQ/lab |
| RDS schema | **mq_lab** | Không có dữ liệu khách hàng |
| Consumer service | **inventory-worker-lab** | RDS narrow UPDATE + MQ subscribe |
| Dashboard/alerts | Lag, DLQ in, retry count | Không log raw body nhạy cảm |

**Thứ tự dựng:** tạo topics, consumer group và thiết lập retry/DLQ; khởi chạy consumer và xác minh subscription/initial progress; **sau đó** mới publish messages test, vì một group RocketMQ 5.x mới có thể bắt đầu ở **latest offset** và không nhìn thấy messages được publish quá sớm.

### Phần A — Chuẩn bị bảng RDS sandbox

~~~sql
-- Chỉ chạy trên database SANDBOX đã được cấp quyền.
CREATE DATABASE IF NOT EXISTS mq_lab;
USE mq_lab;

CREATE TABLE IF NOT EXISTS inventory_balance (
  sku VARCHAR(64) PRIMARY KEY,
  quantity BIGINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS processed_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY(consumer_name,event_id)
) ENGINE=InnoDB;

-- Chạy sau khi đã xác nhận các bảng lab trống và có quyền.
INSERT INTO inventory_balance(sku, quantity)
VALUES ('SKU-LAB-001',10);
~~~

Nếu chạy lại lab, không blind INSERT row trùng hoặc TRUNCATE shared table. Chọn một schema lab mới hoặc reset dữ liệu bằng change procedure được owner duyệt.

### Phần B — Tạo bốn messages mẫu

~~~json
[
  {
    "eventId": "evt-lab-001",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1
  },
  {
    "eventId": "evt-lab-002",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1,
    "testTransientFailureOnce": true
  },
  {
    "eventId": "evt-lab-003",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 999,
    "sku": "SKU-LAB-001",
    "quantity": 1
  },
  {
    "eventId": "evt-lab-001",
    "eventType": "InventoryReserveRequested",
    "schemaVersion": 1,
    "sku": "SKU-LAB-001",
    "quantity": 1
  }
]
~~~

Cách diễn giải:

- **evt-lab-001**: xử lý đúng một lần, giảm stock 10→9.
- **evt-lab-002**: lần thử đầu giả lập timeout tạm thời, sau retry xử lý, giảm 9→8.
- **evt-lab-003**: schemaVersion 999 unsupported, consumer không thể xử lý; hết retries sẽ vào DLQ nếu **Retain ON**.
- **evt-lab-001 gửi lần hai**: broker cung cấp một message mới nhưng cùng **business eventId**, inbox phát hiện duplicate, stock vẫn 8.

Property **testTransientFailureOnce** chỉ dành cho lab; trong production không cho client tự điều khiển xử lý bằng một field test không được bảo vệ.

### Phần C — Chạy consumer có inbox transaction

Cài đặt handler theo mục 13:

1. Parse JSON, kiểm tra eventType/schemaVersion/sku/quantity.
2. Xác nhận user/tenant/schema phù hợp; event không hợp lệ trả failure để retry/DLQ theo policy (hoặc durable quarantine).
3. Trên RDS transaction, INSERT inbox unique key **consumer_name + event_id**.
4. Nếu duplicate, **ACK** không thay đổi stock.
5. Nếu mới, UPDATE inventory với **quantity >= requested_qty**, COMMIT.
6. Chỉ sau COMMIT success mới ACK broker.
7. Với evt-lab-002, tạo một lỗi transient có giới hạn ở lần xử lý đầu; không gây RDS outage thực.
8. Log **eventId + result + attempt + commit status** và trace, không in toàn bộ message chứa secrets.

**Không giả lập bằng cách dừng RDS shared**, hoặc kill pod của group production. Thay vào đó dùng injected test exception trong một consumer riêng.

### Phần D — Quan sát kết quả mong đợi

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Tổng messages publish | **4** |
| Valid unique events đã áp dụng | **2**: evt-lab-001 và evt-lab-002 |
| Idempotent duplicate skip | **1** (bản evt-lab-001 thứ hai) |
| Permanent failure | **1** (evt-lab-003) |
| RDS stock cuối | **8**, không phải 7 |
| processed_event row count | **2**, ứng với hai event ID thành công |
| Retry transient event | evt-lab-002 được giao lại và thành công |
| DLQ inflow | **1** cho evt-lab-003 sau giới hạn retry, nếu retain ON |
| DLQ payload/eventId | Còn business eventId=evt-lab-003 |
| DLQ broker message ID | **Mới**, khác original broker message ID |
| Business side-effect duplicate | **0** |
| Group lag sau xử lý | Về gần 0 trong lab, kiểm tra thời gian ổn định |

SQL chỉ đọc để xác minh:

~~~sql
USE mq_lab;

SELECT sku, quantity
FROM inventory_balance
WHERE sku='SKU-LAB-001';

SELECT consumer_name, event_id, processed_at
FROM processed_event
ORDER BY event_id;
~~~

Nếu **DLQ vẫn trống**, kiểm tra **Retain Dead-letter Messages, max retry, group/instance/protocol SDK, dead-letter target topic**, message trace và thời gian retry. **Không bật/tắt DLQ retention trên production để thử**, vì có thể làm mất dữ liệu lỗi.

### Phần E — Bài tập offset reset trên giấy

Chọn một timeline lab:

~~~text
10:00 producer gửi các event offset x..x+3
10:01 consumer đã xử lý 3 messages và chờ retry 1 message
10:02 operator chọn Reset to Latest
10:03 consumer trở lại
~~~

Trả lời:

1. Message nào có thể **bị skip** khi reset latest?
2. Message đang **WaitingRetry** có chắc bị reset không?
3. Nếu quay về 10:00, event đã xử lý có thể được giao **lại** không?
4. Inbox processed_event xử lý duplicate khi replay thế nào?
5. Tại sao chỉ có business owner mới được quyết định skip?

**Không cần thực hiện reset thật** để học được rủi ro. Nếu instance lab cho phép thử, dùng dedicated group/topic không có traffic khác, ghi before/after progress và change approval.

### Phần F — Replay có kiểm soát

1. Kiểm tra **evt-lab-003** thực sự nằm ở dead-letter topic.
2. Ghi ticket lab và errorClass “unsupported schemaVersion”.
3. Tạo consumer version hỗ trợ schema 999 trong sandbox **hoặc** transform event theo contract đã duyệt.
4. Dry-run xử lý không gây side effects, kiểm tra event ID/sku/quantity.
5. Dùng replay tool với **stable eventId**, quota và permit chỉ một message.
6. Theo dõi inbox: nếu event mới hợp lệ thì stock giảm **8→7**; nếu event đã từng xử lý thì không giảm thêm.
7. Xác minh DLQ không tăng lại, traces/metrics có liên kết.
8. Đóng ticket, ghi log người duyệt và cleanup.

**Đây là phần tùy chọn, không được chạy nếu thiếu business approval**. Đừng sửa toàn bộ messages v3 thành v1 bằng string replace vì có thể mất thông tin/semantics.

### Phần G — Cleanup và chi phí

- Dừng producer/consumers lab; đợi traces/metrics và data reconciliation hoàn tất.
- Nếu dùng dedicated topics/groups, kiểm tra **DLQ retention** và hồ sơ audit trước khi xóa.
- Thu hồi riêng ACL user, temporary secrets và IP whitelist entries của lab.
- Chỉ xóa **lab RDS schema/tables** sau khi được owner duyệt, không chạm shared DB.
- Nếu tạo instance riêng pay-as-you-go, release tài nguyên do lab sở hữu sau khi kiểm tra dependencies.
- Kiểm tra topic/storage/instance fees, ECS/ACK Pods, SLS logs và dead-letter artifacts còn phát sinh.
- Nộp report gồm expected/actual stock, retry count, DLQ evidence, metrics, lỗi gặp và cải tiến runbook.

**Tiêu chí đạt:** consumer không gây double decrement, transient lỗi được retry, permanent lỗi đi vào DLQ có thể kiểm tra, còn người học phân biệt được ACK và reset offset và giải thích được tại sao cần retention + idempotency.
## 26. Tình huống vận hành và lựa chọn kỹ thuật

### 26.1. Flash sale: backlog tăng 500.000 messages

Một sự kiện giảm giá tạo lượng OrderPaid vượt khả năng update inventory. **Không reset offset về latest** vì backlog là đơn hàng đã thanh toán. Đọc **ConsumerLag, ready vs inflight, RDS pool**, throttle producers hoặc scale workers có giới hạn, tối ưu batch SQL và tăng partition/group capacity khi phù hợp. Đảm bảo idempotency trước khi replay hay scale.

### 26.2. Event sai JSON chặn FIFO kho

Ordered message stream theo SKU, nhưng một event sai schema bị retry mãi và chặn các event sau. Cần **sửa schema/producer**, gửi sang DLQ theo policy và quyết định **có được bỏ qua event trước không**. Nếu bỏ qua gây sai tồn kho, phải quarantine cả business aggregate và reconciliation trước khi tiếp tục.

### 26.3. DB COMMIT rồi worker chết: hàng bị trừ hai lần

Nếu consumer đã giảm inventory nhưng chết trước ACK, broker redeliver. Nếu handler trừ một lần nữa, có lỗi thiếu inbox. Sửa bằng **unique eventId + DB transaction**; chạy data reconciliation cho các đơn cũ, không chỉ fix code rồi cho tất cả events replay tự do.

### 26.4. DLQ trống nhưng người dùng báo mất sự kiện

Kiểm tra **Retain DLQ OFF**, retry exhaustion rồi discard, initial consumer group latest, producer publish failure, event retention và ACK sai. Không khẳng định “không có lỗi” dựa vào DLQ empty; phải kiểm tra **message traces, producer send result, business commit counters và outbox**.

### 26.5. Chuyển vùng DR và duplicate messages

Global Message Replication có thể đồng bộ consumer progress bất đồng bộ theo tài liệu 2026. Trong failover, consumer ở region B có thể thấy một số messages đã xử lý tại region A do offset sync lag. Cần **business-key dedupe**, đối soát state RDS/OSS cùng region, DNS/endpoint change plan và thử DR trước production.

### 26.6. Email provider timeout nhưng đã gửi thành công

Nếu consumer gọi email provider, request timeout dù provider đã gửi email, broker retry khiến khách nhận hai email. **RDS inbox** chỉ bảo vệ phần ghi trong DB; để đảm bảo không lặp, dùng **provider idempotency key**, lưu notification state/outbox và reconciliation, không chỉ ACK thất bại để broker tự quyết.

### 26.7. Kafka consumer đổi group.id sau deploy

Consumer mới đọc từ initial offset theo auto.offset.reset; có thể bỏ lịch sử (latest) hoặc reprocess toàn bộ retention (earliest). Dùng **group ID ổn định** theo ứng dụng, migration plan khi đổi group, xác nhận committed offsets và kiểm tra stream state trước khi chuyển traffic.

### 26.8. Tăng tối đa retry lên 1.000 để “không mất message”

Nếu mọi event lỗi do schemaVersion không tương thích, thêm retries không giúp. Broker và RDS nhận nhiều request vô ích; latency để message tới DLQ dài hơn. Hãy **fix contract**, giới hạn attempts, bật retain DLQ và tạo repair workflow. Chỉ tăng retry count khi lỗi transient thực sự thường kéo dài hơn thời gian phục hồi mong đợi, có SLO và cost budget.

### 26.9. Retry topic giải phóng partition nhưng làm sai thứ tự

Một Kafka consumer gửi event E2 lỗi sang retry topic rồi commit offset E2, sau đó xử lý E3. Nếu E3 phụ thuộc trạng thái E2, kết quả có thể sai. Chọn **fail-closed per business key** hoặc đưa aggregate vào quarantine tới khi E2 được sửa. Không mặc định retry topic phù hợp với mọi workflow.

### 26.10. Thêm nhiều consumer replicas nhưng lag không giảm

Nếu RocketMQ group có ít queues, Kafka topic ít partitions hoặc một MessageGroup hot, tăng replicas không cải thiện throughput tương ứng. Xem **partition/queue parallelism, hotspots, DB capacity, retry backlog và consumer handler duration** trước khi mua thêm compute.

## 27. Câu hỏi tự đánh giá

1. Consumer offset khác message offset ra sao?
2. Vì sao một topic có nhiều queues/partitions không có một offset toàn cục?
3. Vì sao hai consumer groups cùng topic có progress độc lập?
4. Kafka commit offset 42 có ý nghĩa gì với message offset 41?
5. Trường hợp nào tạo duplicate dù RDS transaction đã COMMIT thành công?
6. Trường hợp nào làm mất message ở cấp nghiệp vụ dù broker báo ACK thành công?
7. At-least-once và exactly-once business effect khác nhau thế nào?
8. Consumer group RocketMQ 5.x mới có thể bắt đầu từ vị trí nào?
9. RocketMQ PushConsumer xác nhận thành công bằng phương thức nào?
10. Tại sao không trả SUCCESS khi callback mới chỉ tạo background Future?
11. RocketMQ SimpleConsumer xử lý message bằng các API gì?
12. InvisibleDuration hết khi worker còn chạy gây ra rủi ro gì?
13. Khi nào nên gọi ChangeInvisibleDuration?
14. Concurrent/ordered retry có lịch chờ giống nhau không?
15. Maximum Retry Count gRPC RocketMQ 5.x mặc định thường là bao nhiêu?
16. Vì sao các thông số retry gRPC có thể không ảnh hưởng Remoting client?
17. DLQ RocketMQ 5.x có giữ messages mặc định không?
18. Khi chuyển vào dead-letter topic, broker message ID có giữ nguyên không?
19. Vì sao không dùng DLQ target là original topic?
20. DLQ retention được tính từ mốc nào?
21. Nên lưu metadata nào để điều tra và replay một DLQ event?
22. Kafka có DLQ native tự động giống RocketMQ không?
23. Nếu Kafka publish DLQ thành công nhưng crash trước commit source offset, điều gì xảy ra?
24. Tại sao Kafka commit per-partition phải là last contiguous successful offset?
25. RabbitMQ ACK/NACK khác Kafka offset ở đâu?
26. NACK requeue=true vô hạn gây rủi ro gì?
27. DLX và dead-letter queue cần cấu hình những gì?
28. RabbitMQ queue không có DLX và vượt retry limit có thể bị gì?
29. Retry ở Message Integration task có cùng default với RocketMQ consumer retry không?
30. Vì sao retry không nên dùng làm rate limiter?
31. Thế nào là lỗi transient và permanent?
32. Vì sao business outcome “insufficient stock” không nên retry vô hạn?
33. Vì sao dedupe bằng Redis SETNX ngoài RDS transaction chưa bảo đảm đúng một lần?
34. Inbox record và inventory UPDATE phải nằm trong cùng transaction vì sao?
35. Transactional outbox giải quyết dual-write problem nào?
36. RocketMQ transactional messages có tự tạo XA transaction với RDS/OSS không?
37. Reset offset về latest có thể mất dữ liệu gì?
38. Reset về thời điểm cũ có đảo side effects ở RDS không?
39. Vì sao reset không giải cứu được messages đã hết retention?
40. Với RocketMQ 5.x, offset reset có áp vào WaitingRetry messages không?
41. Kafka muốn reset group offset cần làm gì trước?
42. Consumer lag bằng 0 có chứng minh OrderPaid được xử lý đúng không?
43. Vì sao cần đo ready/inflight/oldest message age?
44. DLQ inflow tăng sau deploy báo hiệu những nguyên nhân nào?
45. Nếu DLQ retention OFF, làm sao nhận biết rủi ro từ metrics/trace?
46. Khi nào phải giữ ordered processing thay vì gửi retry topic?
47. Vì sao người replay phải giữ stable business eventId?
48. Khi nào tăng consumer instances không cải thiện lag?
49. Vì sao retry storm có thể làm RDS recovery thất bại?
50. Điều kiện nghiệm thu của bài lab inventory là gì?

**Gợi ý trả lời:** (1–4) offset thuộc queue/partition, group có checkpoint riêng; Kafka commit next offset. (5–7) COMMIT→crash→redelivery tạo duplicate; ACK→DB fail tạo mất nghiệp vụ; idempotency quan trọng. (8–13) group 5.x mới thường latest; Push SUCCESS/FAILURE, Simple receive/ack/visibility. (14–20) retry khác theo delivery type và SDK; RocketMQ gRPC mặc định 16; DLQ retention OFF mặc định, ID mới, retention tính từ DLQ arrival. (21–29) stable eventId/original topic/error; Kafka tự triển khai DLQ; RabbitMQ dùng AMQP ACK/NACK/DLX; Message Integration retry riêng. (30–36) transient/permanent, no endless retries, RDS inbox/outbox transaction; không tự có distributed XA. (37–41) latest bỏ backlog, rewind có duplicate, retention giới hạn, 5.x reset visible only, Kafka phải stop group. (42–50) metrics cần business reconciliation, DLQ monitoring, ordering/capacity, lab stock=8, one poison DLQ và duplicate effect=0.
## 28. Tài liệu chính thức Alibaba Cloud và tiêu chí tự kiểm tra

Các liên kết dưới đây được đối chiếu trong thời điểm soạn bài **29/11/2026**. Chúng tập trung vào **ApsaraMQ for RocketMQ 5.x** và những sản phẩm liên quan. Chính sách retry, DLQ, retention, SDK compatibility, security và billing có thể khác theo **gói dịch vụ/region/protocol phiên bản**, cần xác minh trên instance cụ thể trước triển khai production.

### 28.1. ApsaraMQ for RocketMQ 5.x: consumer, offset, retry, DLQ

- [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups) — group identity, concurrent/ordered, retry policy inheritance và initial configuration.
- [Consumer progress management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-progress-management) — MinOffset, MaxOffset, broker-side consumer offset, initial latest và reset.
- [Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — gRPC PushConsumer, SimpleConsumer, ReceiveMessage/AckMessage và invisibility.
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — state machine, retry triggers, default 16, step vs fixed intervals và SDK differences.
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — DLQ retain OFF mặc định, new message ID, retention và target restrictions.
- [Manage consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-groups) — Console retry policy, maximum retry count, DLQ retain switch, group management.
- [ResetConsumeOffset OpenAPI](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/api-rocketmq-2022-08-01-resetconsumeoffset) — Reset to latest/specified time, RAM authorization.
- [Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — message retention, replay limitations.
- [RocketMQ SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — gRPC/Remoting/ONS SDK differences và compatibility.
- [RocketMQ Java SDK samples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — producer/consumer sample projects và gRPC SDK.

### 28.2. Observability, security, quotas và billing

- [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — ready/inflight/lag và lag time theo group/topic.
- [RocketMQ monitoring and alerting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting) — CloudMonitor metric names, lag và throttling.
- [RocketMQ message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — delivery/ACK/retry/dead-letter trace metadata.
- [RocketMQ observability](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/observability/) — metrics, traces và logs.
- [RocketMQ access control](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/access-control-overview) — RAM management và ACL client user/IP whitelist.
- [RocketMQ custom RAM policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/policies-and-examples) — least privilege theo resource/action.
- [RocketMQ usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — TPS, quotas, retention 24–720 giờ.
- [RocketMQ billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/overview-2) — non-serverless và serverless pricing differences.
- [RocketMQ storage fees](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/storage-fees) — GB/time billing, storage policy.
- [RocketMQ Serverless billing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/serverless-instance-billing-description/) — serverless fees tùy mode.
- [Global Message Replication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/global-message-backup-1) — cross-region message replication.
- [Consumer progress synchronization](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/consumer-progress-synchronization) — asynchronous offset sync và duplicate sau failover.

### 28.3. Kafka và RabbitMQ

- [ApsaraMQ for Kafka consumer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers) — manual/auto offset commit, rebalance, retry topic/DLQ tự triển khai.
- [Kafka consumer parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters) — enable.auto.commit, auto.offset.reset và poll behavior.
- [Kafka reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console) — stop group trước reset và restart vị trí.
- [Kafka pay-as-you-go billing](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/pay-as-you-go-billing-rules) — throughput/disk/partitions và phí khi instance idle.
- [RabbitMQ dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange) — DLX, DLQ, same-vhost, x-death và dead-letter triggers.
- [RabbitMQ consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-timeout-and-retry) — timeout, max delivery attempts, x-delivery-limit.
- [RabbitMQ message TTL](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-ttl) — TTL với/không có DLX.
- [RabbitMQ FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq) — TTL, retry, prefetch và các giới hạn.
- [Message Integration retry and DLQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/retry-and-dead-letter) — **đây là task-level policy**, không phải consumer retry mặc định.

### 28.4. Bảy nguyên tắc vận hành phải nhớ

1. **ACK/commit sau khi side effect được xác nhận bền vững**, không trước.
2. **Consumer offset không đại diện cho đúng/sai dữ liệu nghiệp vụ**; luôn có business reconciliation.
3. **At-least-once + idempotent inbox/outbox** là cách thực tế để tránh duplicate effects.
4. **Retry có giới hạn, phân loại lỗi, backoff và khả năng phục hồi downstream**; không retry vô hạn.
5. **DLQ phải được bật/kiểm chứng theo đúng sản phẩm**, giữ stable eventId và có quy trình inspect/replay.
6. **Reset offset là thay đổi dữ liệu có rủi ro**, không làm trên group production khi chưa được owner duyệt.
7. **Đo lag age, DLQ, commit rate và business outcome cùng nhau**, không đánh giá chỉ bằng broker message count.

**Kết luận:** Trên Alibaba Cloud, xây dựng hệ thống xử lý sự kiện đáng tin cậy không dừng ở việc gửi message và khởi chạy consumer. Người vận hành phải hiểu **offset/progress, ACK semantics, retry policy và dead-letter retention**, sau đó bảo vệ nghiệp vụ bằng **idempotency, transactional outbox/inbox, monitoring, replay runbooks, least privilege và kế hoạch chi phí**. Với ApsaraMQ for RocketMQ 5.x, điểm đặc biệt quan trọng là **dead-letter retention mặc định không bật**: nếu business cần điều tra dữ liệu lỗi sau retry exhaustion, phải cấu hình từ đầu, kiểm thử và giám sát tuyến DLQ.
