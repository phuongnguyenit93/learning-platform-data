# Bảo đảm giao nhận khi node, mạng hoặc ứng dụng gặp lỗi

Một publisher gửi sự kiện `payment.authorized` tới RabbitMQ. Broker đã ghi nhận thông điệp nhưng mạng đứt trước khi publisher nhận **publisher confirm**. Publisher gửi lại và tạo **hai bản sao**. Ở phía tiêu thụ, consumer ghi database thành công rồi bị dừng trước khi **ACK delivery**; RabbitMQ giao lại bản message chưa xác nhận. Trong khi đó, một node lưu queue bị mất đĩa hoặc cụm mất đa số node có thể khiến khả năng phục vụ và độ bền dữ liệu thay đổi.

Ba lỗi có thể xảy ra cùng một lúc nhưng **không có một cờ cấu hình đơn lẻ nào giải quyết tất cả**. Hệ thống đáng tin cậy phải hiểu rõ: *ai biết message đã đi đến đâu, bằng chứng nằm ở đâu và khôi phục thế nào khi một bước có kết quả chưa chắc chắn*.

Bài thuộc chương **Bảo đảm giao nhận** trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Phạm vi là hệ thống bất đồng bộ RabbitMQ **AMQP 0-9-1**, sử dụng exchange, queue, binding, routing và Java hoặc Spring AMQP; kết hợp **publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm**. Mục tiêu trực tiếp: **bảo đảm giao nhận khi node, mạng hoặc ứng dụng gặp lỗi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **at-most-once**, **at-least-once** và “**effectively-once** ở cấp nghiệp vụ” trước các lỗi thực tế.
2. Xác định nơi có thể mất message hoặc sinh duplicate khi **publisher, broker, consumer, database** gặp sự cố.
3. Giải thích vai trò và giới hạn của **durable exchange/queue, persistent messages, publisher confirms, quorum replication**.
4. Xử lý trạng thái **UNKNOWN** khi mất kết nối hoặc confirm/consumer ACK không được quan sát.
5. Thiết kế **transactional outbox + consumer idempotency + manual ACK** theo đúng thứ tự.
6. Phân biệt **mạng client–broker mất kết nối** với **mạng phân hoạch giữa các node RabbitMQ**.
7. Xây dựng ví dụ Java Client/Spring AMQP và một kế hoạch **thực hành fault injection an toàn trên lab**.
8. Đọc metrics, vận hành cluster và xây dựng checklist khôi phục/kiểm thử định kỳ.

## 2. Trước hết, “bảo đảm giao nhận” là bảo đảm ở chặng nào?

Một sự kiện đi qua nhiều chặng độc lập:

~~~mermaid
flowchart LR
    A["Order DB + Outbox"] -->|"Publisher"| P["AMQP Client"]
    P -->|"basic.publish"| E{"RabbitMQ Exchange"}
    E -->|"Binding / routing"| Q[("Durable / Quorum Queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"Transaction"| DB[("Business DB")]
    E -.->|"Publisher confirm<br/>ACK/NACK"| P
    C -.->|"Consumer ACK/NACK"| Q
~~~

Trong thực tế, publisher confirm và consumer acknowledgement là các frame giữa **client và broker**, không phải yêu cầu trao đổi trực tiếp với exchange/queue. Các mũi tên nét đứt biểu diễn ý nghĩa logic.

| Chặng | Tín hiệu thường dùng | Có thể kết luận | **Không thể kết luận** |
| --- | --- | --- | --- |
| Ứng dụng → thư viện client | `basicPublish` trả về | Lời gọi không báo lỗi đồng bộ | Broker đã nhận |
| Broker xác nhận lần publish | **Publisher confirm ACK** | Broker nhận trách nhiệm với lần publish theo ngữ nghĩa confirm | Consumer hoàn thành nghiệp vụ |
| Exchange → queue | Topology và `mandatory`/returns | Có hoặc không có đường route phù hợp | Mọi queue mong muốn đều nhận, nếu chỉ kiểm tra confirm |
| Queue → consumer | Delivery, `deliveryTag` | Đã có lần giao cho consumer | Consumer đã commit |
| Consumer → broker | **Consumer ACK** sau xử lý | Broker có thể kết thúc delivery khi nhận ACK | Không bao giờ có duplicate side effect |
| Consumer → database/API | DB commit, API receipt, reconciliation | Tác dụng nghiệp vụ theo hợp đồng đã đạt | RabbitMQ tự bảo đảm exactly-once |

**Bảo đảm end-to-end phải ghép từ nhiều cơ chế**. Chỉ thấy “ACK” mà không phân biệt nó từ publisher hay consumer là một lỗi thiết kế phổ biến.

## 3. At-most-once, at-least-once và exactly-once: chọn bằng ngữ nghĩa

| Mục tiêu | Ý nghĩa | Cách tiếp cận điển hình | Hệ quả |
| --- | --- | --- | --- |
| **At-most-once** | Một công việc được xử lý **không quá một lần**, nhưng có thể bị mất | Auto acknowledgement hoặc bỏ qua khi lỗi; không retry | Đơn giản, không phù hợp công việc quan trọng |
| **At-least-once** | Cố gắng bảo đảm công việc được giao/xử lý **ít nhất một lần** dưới các giả định khả dụng và lưu trữ | Lưu bền + confirms + retry + manual ack | **Duplicate có thể xảy ra** |
| **Effectively-once** | Nhiều delivery/attempt nhưng **tác dụng nghiệp vụ được áp dụng một lần** theo khóa/hợp đồng | At-least-once + consumer idempotency trong transaction | Phụ thuộc phạm vi side effect và khóa idempotency |
| **Exactly-once end-to-end** | Mọi tác dụng qua nhiều hệ thống xảy ra đúng một lần | Đòi hỏi giao thức/transaction/giới hạn chặt chẽ vượt khỏi ACK thông thường | **RabbitMQ AMQP ACK không tự cung cấp** |

Không được tuyên bố “RabbitMQ bảo đảm exactly-once” chỉ vì queue durable, bật confirms và manual ACK. Những cơ chế ấy giúp **biết và phục hồi** nhiều lỗi, nhưng chính chúng cũng để lại khoảng thời gian trạng thái không chắc chắn.

### Hai nguyên tắc kiến trúc

1. **Không mất sự kiện nguồn:** giao dịch nghiệp vụ + transactional outbox, cộng với khả năng retry/resume.
2. **Không lặp tác dụng nghiệp vụ:** ID sự kiện ổn định, unique constraint/transaction ở consumer, và idempotency key tại downstream khi được hỗ trợ.

Nếu toàn bộ cluster hoặc nguồn outbox mất vĩnh viễn, các cơ chế trên cũng không thể bảo đảm phục hồi; phải có backup/restore, replica, retention, DR và giả định RPO/RTO được công bố rõ.

## 4. Ma trận sự cố theo thành phần

| Thành phần gặp lỗi | Khoảnh khắc dễ mất chắc chắn | Broker/ứng dụng có thể làm gì? | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Publisher crash trước gửi** | DB commit rồi chưa publish | Outbox relay phát sau khi ứng dụng khởi động lại | Nếu không có outbox, sự kiện có thể không được phát |
| **Publisher crash sau gửi, trước confirm** | Broker có thể đã nhận | Retry từ outbox với cùng `eventId` | Hai bản message |
| **Mạng publisher–broker đứt** | Confirm bị thất lạc | Reconnect và retry có kiểm soát | Không phân biệt được ACK thất lạc với message chưa đến |
| **Broker node restart** | Queue tạm không sẵn sàng | Durable/persistent storage, recovery; replica/quorum nếu thiết kế đúng | Downtime; mất dữ liệu trong failure vượt bảo đảm |
| **Broker node mất hẳn/đĩa hỏng** | Bản queue đơn chỉ nằm trên node đó | Quorum queue với đa số replica còn hoạt động | Không phục hồi được nếu đa số/ổ lưu dữ liệu cần thiết mất |
| **Phân hoạch mạng giữa các node** | Không đạt quorum hoặc client nối tới vùng thiếu leader | Đa số replica tiếp tục phục vụ theo khả dụng; minority không nên xác nhận tùy tiện | Giảm availability, timeout, backlog |
| **Consumer crash trước xử lý** | Delivery chưa ACK | Broker có thể redeliver sau khi channel/connection đóng | Công việc bị trì hoãn |
| **Consumer crash sau DB commit trước ACK** | Broker không biết DB đã commit | Redelivery + dedup theo eventId | Duplicate side effect nếu thiếu idempotency |
| **Consumer ACK quá sớm** | Broker đã xóa trách nhiệm trước DB commit | Không có cơ chế RabbitMQ tự khôi phục message đã ACK | **Mất xử lý nghiệp vụ** |
| **Consumer xử lý lỗi vĩnh viễn** | Poison message gây requeue loop | Retry giới hạn + DLX/DLQ/cách ly | Mất nếu DLX không route hoặc policy làm drop |
| **Database của consumer tạm mất** | Không thể commit | Không ACK thành công; retry có backoff | Thời gian chờ lâu, queue tăng |

Đây là **ma trận rủi ro**, không phải cam kết rằng mọi loại lỗi đều tự động được RabbitMQ sửa. Mức bảo đảm phụ thuộc cấu hình, queue type, phiên bản, hạ tầng và quy trình vận hành.

## 5. Sự cố node RabbitMQ: durable không đồng nghĩa có replica

**Durable** và **replicated** giải quyết hai vấn đề khác nhau:

- **Durable exchange**: định nghĩa exchange được duy trì qua restart theo ngữ nghĩa RabbitMQ.
- **Durable queue**: định nghĩa queue được khôi phục khi broker/node restart, với các điều kiện lưu trữ phù hợp.
- **Persistent message** (`deliveryMode=2`): yêu cầu lưu message theo semantics bền trên queue hỗ trợ.
- **Publisher confirm ACK**: bằng chứng broker đã nhận trách nhiệm với lần publish theo queue/topology tương ứng.
- **Replication**: giúp chịu lỗi một hoặc nhiều node/ổ đĩa trong giới hạn cấu hình.

Một **classic queue đơn** trên một node có thể bền qua restart nếu volume còn nguyên nhưng **không vì thế chịu được mất hẳn ổ đĩa/node**. Một durable queue chỉ có một bản lưu vẫn có điểm thất bại đơn.

~~~mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange"}
    X --> Q[("Classic queue trên Node A")]
    Q --> D[("Volume A")]
    D -.->|"Volume mất hẳn"| L["Không có replica để khôi phục message"]
~~~

**Không nhầm “broker chạy cluster” với “mọi message đều được nhân bản trên mọi node”**. Cluster RabbitMQ có thể chia sẻ thông tin topology, nhưng **vị trí/kiểu lưu của queue** mới quyết định dữ liệu của queue chịu lỗi node thế nào.

### Một số giả định cần nêu khi định nghĩa SLA

| Điều kiện | Câu hỏi cần xác minh |
| --- | --- |
| Restart node | Volume có được giữ nguyên không? Durable queue/persistent messages có cấu hình đúng không? |
| Node chết và không trở lại | Queue có replica đủ để tiếp tục phục vụ không? |
| Mất một vùng khả dụng (AZ) | Majority của quorum queue có còn không? Các replica nằm ở đâu? |
| Restore từ backup | Backup chứa những gì, RPO/RTO bao nhiêu, replay outbox ra sao? |
| Tài nguyên đĩa | Queue có bị ảnh hưởng bởi TTL, max-length, overflow và disk alarm không? |
| Producer timeout | Outbox còn dữ liệu để retry hay không? Consumer có deduplicate không? |

## 6. Quorum queue và điều kiện đa số khi node lỗi

**Quorum queue** của RabbitMQ dùng cơ chế đồng thuận/replication theo **Raft**. Một quorum queue có leader và các thành viên replica; một lần publish được xác nhận theo ngữ nghĩa quorum queue khi các điều kiện commit/replication tương ứng được đáp ứng. Mục đích là chịu được sự cố một số thành viên **miễn còn đa số phù hợp và dữ liệu lưu trữ cần thiết**.

~~~mermaid
flowchart TB
    P["Publisher"] --> LB["Broker endpoint"]
    LB --> L[("Node A: quorum leader")]
    L <-.-> F1[("Node B: replica")]
    L <-.-> F2[("Node C: replica")]
    F1 --> MAJ["Còn đa số: có thể tiến hành election/commit"]
    F2 --> MAJ
~~~

Ví dụ **quorum queue ba thành viên**:

| Trạng thái | Đa số còn? | Ý nghĩa vận hành |
| --- | --- | --- |
| Cả 3 node khỏe | Có | Có thể nhận và xác nhận publish theo semantics queue |
| Một node hỏng, 2 node còn và liên lạc được | **Có** | Cụm thường vẫn có thể phục vụ sau failover/election nếu cần |
| Hai node hỏng, chỉ 1 node còn | **Không** | Không thể tiếp tục commit mới theo đa số; queue không đủ điều kiện phục vụ bình thường |
| Mạng tách thành nhóm 2 node và 1 node | Nhóm 2 có đa số | Nhóm minority không thể tự xác nhận commit như đa số |

**Không có “zero downtime” mặc định.** Khi leader lỗi, election, phát hiện lỗi, network route và application reconnect có thể làm publish/consume bị ngắt hoặc timeout tạm thời. Publisher phải xử lý kết quả **UNKNOWN**, không tự khẳng định message chắc chắn mất.

### Những giới hạn không thể bỏ qua

- **Majority không đồng nghĩa bất tử**: mất đa số hoặc thảm họa ảnh hưởng toàn bộ replica vẫn có thể làm queue không sẵn sàng hoặc mất dữ liệu.
- **Quorum queue không khử trùng `messageId` theo cách broker tự phát hiện mọi publisher retry**.
- **Publisher confirms không phải consumer ACK**; commit ở quorum không chứng minh side effect ở DB consumer.
- Đặt replica trên các node/AZ theo failure domain; không để ba thành viên trên ba VM dùng chung một ổ đĩa vật lý rồi coi là chịu thảm họa.
- Quorum queue có chi phí I/O, disk, mạng và có chính sách delivery limit/poison-message handling cần đánh giá theo phiên bản.

## 7. Khi node bị restart hoặc leader thay đổi, ứng dụng quan sát gì?

Một timeline có thể xảy ra khi leader queue đang phục vụ gặp sự cố:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant N as RabbitMQ Node / Queue Leader
    participant R as Quorum Replicas
    P->>N: basic.publish(E1)
    N->>R: Replicate / commit theo quorum
    Note over N,R: Node leader bị mất kết nối
    N--xP: Confirm có thể không đến
    Note over P: PENDING → UNKNOWN
    R->>R: Election nếu còn đa số
    P->>R: Reconnect + retry E1 từ outbox
    Note over R: E1 có thể đã được commit trước đó
~~~

Nếu E1 đã được commit mà ACK không tới client, publish lại sau failover **có thể thêm một bản E1**. Đây là lý do **queue replication và consumer idempotency cần được thiết kế cùng nhau**, không phải hai giải pháp thay thế nhau.

Nếu queue không sẵn sàng trong lúc mất quorum, publisher có thể thấy timeouts, lỗi channel hoặc phản hồi phụ thuộc giai đoạn. Không viết logic cứng rằng *mọi sự cố node luôn trả `basic.nack`*; **không có confirm** là trạng thái cần được xử lý riêng.

## 8. Mạng giữa publisher và broker: ACK bị mất khác message bị mất

Hãy phân tích trường hợp broker nhận một message rồi publisher mất connection **trước khi nhận confirm**:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: Publish E1 (attempt A)
    B->>Q: Chấp nhận E1
    B--xP: Publisher confirm ACK thất lạc
    Note over P: UNKNOWN, không chắc attempt A đã đến
    P->>B: Publish E1 (attempt B)
    B->>Q: Có thể chấp nhận thêm bản E1
~~~

**Timeout không chứng minh thất bại.** Nếu gửi lại để bảo đảm event không mất, bạn chấp nhận khả năng có hai message đại diện cho cùng một sự kiện.

### Những lỗi không nên đồng nhất

| Publisher thấy gì? | Kết luận an toàn |
| --- | --- |
| `basicPublish` trả về bình thường | Mới biết lời gọi client không lỗi đồng bộ |
| Confirm ACK | Broker đã confirm attempt |
| Confirm NACK | Broker không xác nhận attempt thành công |
| Không có confirm trước deadline | **UNKNOWN** |
| Socket exception, connection/channel bị đóng sau publish | **Có thể UNKNOWN**, phụ thuộc thời điểm |
| `basic.return` với `mandatory=true` | Không có queue đích cuối theo routing được hỗ trợ |
| `NOT_FOUND` do exchange không tồn tại | Lỗi topology/protocol, không phải một timeout thông thường |

RabbitMQ Java Client có **automatic connection recovery** nhưng chức năng này không tự tái phát đúng mọi publish đang chờ confirm. Cần nguồn dữ liệu bền và workflow **reconcile/retry** của ứng dụng.

### Retry phải giữ `eventId` ổn định

~~~text
eventId = E1                 (một sự kiện nghiệp vụ)

Attempt A:
  publishing channel #1, sequence=42, publishAttemptId=A
  result=UNKNOWN

Attempt B:
  publishing channel #2, sequence=1, publishAttemptId=B
  result=BROKER_CONFIRMED

Consumer có thể nhận cả A và B.
~~~

Không dùng **sequence number** hoặc **consumer delivery tag** làm `eventId`: các số này chỉ có ý nghĩa theo channel. `eventId` nên được tạo trước khi gửi, có thể là khóa unique của outbox record.

## 9. Phân hoạch mạng giữa các node broker khác mất kết nối client

Có ít nhất **hai loại lỗi mạng**:

1. **Client ↔ broker**: publisher/consumer không liên lạc được với một node; cluster có thể vẫn khỏe và queue vẫn có leader.
2. **Broker node ↔ broker node**: cluster bị phân hoạch, thành viên không nhìn thấy nhau, quorum queue có thể mất majority ở một vùng mạng.

| Kịch bản | Hệ quả điển hình | Điều ứng dụng cần làm |
| --- | --- | --- |
| Publisher mất đường tới node đang kết nối | Channel/connection lỗi, confirm thiếu | Reconnect tới endpoint khỏe; giữ outstanding UNKNOWN |
| Consumer mất đường tới broker | Delivery chưa ACK có thể được giao lại khi connection được xác định đóng | Xử lý idempotent theo eventId |
| Quorum queue có đa số còn trên một phía | Có thể phục vụ sau failover/election ở phía có majority | Client cần kết nối đúng endpoint/leader, chịu gián đoạn tạm thời |
| Quorum queue **mất majority** | Không thể tiếp tục commit theo đa số | Throttle/pause, backoff, cảnh báo, đợi phục hồi/DR |
| Load balancer chuyển node | Có thể mở channel mới, sequence confirm mới | Không mang tracker của channel cũ sang channel mới |

**Không tự “sửa” minority bằng cách cố ép hai phía cùng xác nhận một queue**. Quy tắc quorum dùng để tránh chia đôi trạng thái; ưu tiên khôi phục liên lạc và nguyên tắc consistency đã chọn.

### Heartbeat và detection không phải receipt

Heartbeat giúp phát hiện kết nối không còn sống, nhưng **không thay publisher confirm hoặc consumer acknowledgement**. Một socket có thể nhìn như còn kết nối trong một khoảng thời gian khi thực tế đường mạng đã mất; ngưỡng heartbeat/timeout ảnh hưởng tốc độ phát hiện, không xóa được cửa sổ kết quả UNKNOWN.

## 10. Consumer crash và khoảng giữa DB commit với ACK

Ở phía consumer, chuỗi lỗi đối xứng với publisher:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Consumer A
    participant DB as Business DB
    participant C2 as Consumer B
    B->>C1: Deliver E1, tag=7, redelivered=false
    C1->>DB: COMMIT business effect E1
    DB-->>C1: COMMIT OK
    Note over C1,B: Consumer A crash trước khi ACK tới broker
    B->>C2: Redeliver E1, tag=2, redelivered=true
    C2->>DB: Kiểm tra E1 đã hoàn tất
    DB-->>C2: E1 đã xử lý, bỏ qua tác dụng trùng
    C2->>B: basic.ack(tag=2)
~~~

Nếu broker chưa nhận consumer ACK, nó có thể đưa delivery chưa xác nhận trở lại hàng đợi sau khi channel/connection bị đóng và giao cho consumer khác. **DB đã commit không làm RabbitMQ tự biết message đã xử lý**.

### Bảng thứ tự thao tác

| Cách làm | Nguy cơ |
| --- | --- |
| **ACK trước DB commit** | Consumer crash sau ACK có thể **mất xử lý** vì broker không giao lại |
| **DB commit rồi ACK** | Có thể **xử lý trùng** nếu ACK thất lạc |
| **DB commit idempotent rồi ACK** | Redelivery vẫn có thể xảy ra, nhưng cùng eventId không tạo tác dụng trùng trong phạm vi transaction |
| **ACK trong `finally` bất kể lỗi** | Nuốt lỗi nghiệp vụ và làm mất cơ hội phục hồi |

**Consumer ACK là lệnh một chiều**, không có một “consumer-ack confirmation” độc lập cho từng lệnh theo AMQP 0-9-1. Nếu connection đứt ngay sau `basicAck`, client không luôn biết broker đã nhận frame hay chưa. Cách phòng vệ là **idempotency + chịu được redelivery**, không phải gửi bừa ACK trên channel mới.

## 11. Manual ack, auto ack, nack và redelivery

Một consumer dùng Java Client có thể đăng ký:

~~~java
// Manual acknowledgement:
channel.basicConsume(queue, false, deliverCallback, cancelCallback);

// Auto acknowledgement (bỏ qua bước consumer ack thủ công):
channel.basicConsume(queue, true, deliverCallback, cancelCallback);
~~~

| Chế độ | Ưu điểm | Nhược điểm khi ứng dụng lỗi |
| --- | --- | --- |
| `autoAck=true` | Ít logic hơn, latency thấp | Message có thể đã được coi là giao xong **trước khi nghiệp vụ hoàn tất** |
| `autoAck=false` + ACK sau commit | Có thể redeliver delivery chưa ACK | Cần quản lý ack/nack, retry và idempotency |

Các lệnh xử lý **thay thế nhau**, không được gọi liên tiếp cho cùng delivery:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// Khi xử lý thành công:
channel.basicAck(tag, false);

// Hoặc lỗi tạm thời: yêu cầu đưa về queue (dễ hot loop).
// channel.basicNack(tag, false, true);

// Hoặc lỗi không requeue: có thể dead-letter nếu DLX phù hợp.
// channel.basicNack(tag, false, false);
~~~

### Tag chỉ hợp lệ trên consuming channel

`deliveryTag` không phải ID toàn cục. `basicAck(tag,false)` phải gửi trên **đúng channel đã nhận** delivery. Ack lặp, sai channel hoặc `multiple=true` thiếu điều phối có thể dẫn tới **`PRECONDITION_FAILED - unknown delivery tag`**, đóng channel và gây redelivery những message còn chưa ack.

`redelivered=true` chỉ nói broker có dấu hiệu đã giao lại **delivery/message** trước đó; nó **không chứng minh** nghiệp vụ đã commit. Ngược lại, **hai bản publisher retry** có thể đều được giao lần đầu với `redelivered=false`.

## 12. Transactional outbox giữ sự kiện qua publisher crash

Nếu ứng dụng chỉ làm:

~~~text
COMMIT order vào database
basicPublish(order.created)
~~~

thì crash giữa hai dòng có thể khiến order được lưu mà **không phát event**. `Transactional outbox` ghi cả thay đổi nghiệp vụ và sự kiện cần gửi **trong một transaction database**:

~~~mermaid
flowchart LR
    API["Order API"] --> DB[("Orders + Outbox<br/>cùng DB transaction")]
    DB --> R["Outbox Relay"]
    R -->|"Publish + confirm"| E{"RabbitMQ Exchange"}
    E --> Q[("Quorum/Durable Queue")]
    Q --> C["Idempotent Consumer"]
~~~

Ví dụ schema **PostgreSQL**:

~~~sql
CREATE TABLE outbox_event (
    event_id           VARCHAR(128) PRIMARY KEY,
    event_type         VARCHAR(128) NOT NULL,
    routing_key        VARCHAR(255) NOT NULL,
    payload            JSONB NOT NULL,
    state              VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until        TIMESTAMPTZ,
    last_error         TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_due
    ON outbox_event(state, next_attempt_at);
~~~

Outbox relay cần:

1. **Claim** event đến hạn bằng khóa/lease nếu có nhiều worker; tránh hai relay cùng chủ động publish một bản ghi.
2. Tạo `publishAttemptId` mới nhưng giữ `eventId` ổn định.
3. Gửi với message persistent, publisher confirms và `mandatory`/returns nếu routing cần được phát hiện.
4. **Chỉ đánh dấu broker-confirmed** sau khi nhận confirm ACK **và** xử lý return/routing theo hợp đồng.
5. Ghi `NACK`, `UNROUTABLE` hoặc `UNKNOWN` riêng, không gộp vào một boolean `sent`.
6. Retry có backoff, jitter, giới hạn lượt và audit kết quả; khi lease hết hạn, relay khác có thể tiếp tục.

Outbox **không loại trừ duplicate**: relay có thể crash **sau broker ACK nhưng trước cập nhật bảng outbox**, khiến lần chạy sau publish lại. Vì vậy vẫn phải có consumer idempotency.

## 13. Consumer inbox/idempotency: chặn trùng trong cùng transaction

Publisher retry và consumer redelivery đều có thể đưa **cùng `eventId`** tới consumer nhiều lần. Một mẫu giải quyết là bảng `processed_message`:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Ví dụ transaction:

~~~text
BEGIN DB TRANSACTION
    INSERT processed_message(consumer_name, event_id)
        ON CONFLICT DO NOTHING
    IF bản ghi vừa được tạo:
        APPLY thay đổi nghiệp vụ trong CÙNG transaction
    ELSE:
        Bỏ qua tác dụng phụ vì eventId đã commit trước đó
COMMIT

Sau commit thành công hoặc đã xác nhận duplicate:
    Consumer ACK delivery trên đúng channel
~~~

**Vì sao cần cùng transaction?** Nếu lưu cờ “đã xử lý” ở transaction A nhưng cập nhật đơn hàng ở transaction B, crash giữa chúng có thể khiến event bị coi là duplicate **mặc dù nghiệp vụ chưa hoàn tất**.

### Khóa idempotency theo consumer

Nếu exchange route cùng một event đến **`billing.q`** và **`analytics.q`**, hai consumer đều phải xử lý một lần theo **vai trò riêng**. Không dùng duy nhất `eventId` toàn cục để chặn analytics vì billing đã xử lý; cân nhắc `(consumer_name,event_id)` hoặc khóa nghiệp vụ tương đương.

### Side effect bên ngoài DB

HTTP request, gửi email hay gọi cổng thanh toán **không tự nằm trong transaction DB của consumer**. Cần `idempotencyKey` phía downstream khi có hỗ trợ, outbox phát tiếp công việc, hoặc reconciliation/compensation. “Exactly once trong bảng `processed_message`” không tự biến cuộc gọi tới hệ thống khác thành exactly-once.

## 14. Java Client: publisher kiểm tra confirm và routing

Ví dụ Java 11+ với **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Giả sử vhost `guarantees-lab` đã tồn tại, broker ở `localhost:5672`, quyền phù hợp và các biến môi trường `RABBITMQ_USER`/`RABBITMQ_PASSWORD` được cung cấp.

Trong lab, ta dùng **durable direct exchange**, một **durable queue** và message **persistent**; thay thành quorum queue ở lab riêng khi cần thử failover đa node.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class ConfirmedPublisherLab {
    private static final String EXCHANGE = "guarantees.events";
    private static final String QUEUE = "guarantees.orders.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("guarantees-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            channel.addReturnListener(returned ->
                System.err.printf(
                    "RETURN exchange=%s key=%s messageId=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId()
                )
            );
            channel.confirmSelect();

            String eventId = "evt-order-1001";
            String json = "{\"eventId\":\"" + eventId + "\","
                + "\"orderId\":\"ORD-1001\"}";
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2)
                    .headers(Map.of("eventId", eventId))
                    .build();

            channel.basicPublish(
                EXCHANGE, "order.created", true, props,
                json.getBytes(StandardCharsets.UTF_8));
            System.out.println("Client publish returned");

            // Chỉ biết broker confirm khi phương thức kết thúc thành công.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish attempt");
        }
    }
}
~~~

**Phạm vi của ví dụ:** publisher confirm chứng minh RabbitMQ đã xác nhận attempt theo ngữ nghĩa queue/topology; nó **không chứng minh consumer đã cập nhật DB**. Return listener chỉ ghi log cho lab; ở production phải ghi trạng thái `UNROUTABLE` bền vững nếu return xảy ra. Đừng coi `waitForConfirmsOrDie` trả về là bằng chứng **route đúng queue**, vì publisher confirm ACK có thể xuất hiện với message unroutable.

Nếu timeout hoặc connection đóng khi đang publish, **không tự xóa outbox record hoặc tạo eventId mới**. Tạo một attempt mới với cùng eventId, biết rằng message cũ có thể đã vào queue.

## 15. Java Client: consumer manual ACK sau khi xử lý thành công

Mẫu lab dưới đây đọc từ đúng queue của publisher, dùng `autoAck=false`, `basicQos(5)` và ack từng delivery. Logic `processBusiness` chỉ minh họa, không phải một transaction idempotent thật:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class SafeConsumerLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("guarantees-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(5);

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                String messageId = delivery.getProperties().getMessageId();

                System.out.printf(
                    "tag=%d redelivered=%s messageId=%s%n",
                    tag,
                    delivery.getEnvelope().isRedeliver(),
                    messageId);

                try {
                    processBusiness(body); // Thay bằng DB transaction idempotent.
                } catch (IllegalArgumentException invalidEvent) {
                    // Chỉ dùng nếu lỗi vĩnh viễn đã được phân loại.
                    // Không có DLX, message có thể bị loại.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK một delivery, sau điều kiện nghiệp vụ thành công.
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                "guarantees.orders.q", false, handler, tag -> { });

            System.out.println("Consumer running; press Enter to stop...");
            System.in.read();
        }
    }

    private static void processBusiness(String jsonText) {
        if (jsonText.isBlank()) {
            throw new IllegalArgumentException("Empty body");
        }
        System.out.println("Lab handled: " + jsonText);
    }
}
~~~

Để đưa thành production:

- Parse và validate JSON/schema; không dùng `body.isBlank()` như kiểm tra nghiệp vụ đầy đủ.
- Dùng **eventId + DB transaction idempotent** trước khi ack, không chỉ in log.
- Có chính sách lỗi tạm thời và retry có backoff/DLX/DLQ; **không `nack(requeue=true)` vô hạn**.
- Nếu `basicAck` gặp lỗi transport sau commit, coi trạng thái ack không chắc chắn; broker có thể redeliver, consumer cần idempotency.
- Không chia sẻ `Channel` đồng thời giữa nhiều worker để ACK/NACK thiếu điều phối.
- Nếu queue chưa tồn tại, consumer sẽ gặp lỗi; chạy topology setup hoặc publisher lab trước.

## 16. Spring AMQP: confirm, routing và ACK sau commit

Trong Spring Boot, có thể bật publisher confirms và returns, đồng thời sử dụng listener container ở chế độ **`AUTO`** để framework ACK khi listener hoàn tất thành công theo cấu hình.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: guarantees-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Credentials chỉ lấy từ biến môi trường/secret. `publisher-confirm-type: correlated` dùng để gắn confirm vào `CorrelationData`, còn `publisher-returns: true` và `mandatory: true` giúp phát hiện trường hợp broker không route tới queue cuối.

### Spring publisher: đọc ACK/NACK và return riêng

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendOnce(String eventId, String json) throws Exception {
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "guarantees.events", "order.created", json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setContentType("application/json");
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("eventId", eventId);
                return message;
            },
            attempt
        );

        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " +
                attempt.getReturned().getReplyText());
        }
        System.out.println("Broker confirmed publish attempt");
    }
}
~~~

Đoạn code **minh họa tín hiệu**, chưa có outbox/retry thực tế. Nếu `Future.get` timeout hoặc mất connection, phải ghi attempt là **UNKNOWN**, không suy luận “broker chắc chắn chưa nhận”; không đồng nhất exception do quyền/topology với lỗi mạng tạm thời.

### Spring consumer: business service idempotent, listener ACK sau commit

Ví dụ dùng **Spring JDBC + PostgreSQL**. Để đơn giản, ta tách phần transaction và listener thành các lớp riêng.

~~~sql
CREATE TABLE IF NOT EXISTS processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(consumer_name, event_id)
);
CREATE TABLE IF NOT EXISTS order_projection (
    order_id VARCHAR(128) PRIMARY KEY,
    state VARCHAR(32) NOT NULL
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_message(consumer_name,event_id) "
            + "VALUES(?,?) ON CONFLICT DO NOTHING",
            "order-projection", eventId);
        if (inserted == 0) {
            return; // Cùng event đã được commit trước đó.
        }
        jdbc.update(
            "INSERT INTO order_projection(order_id,state) "
            + "VALUES(?, 'CREATED') "
            + "ON CONFLICT(order_id) DO UPDATE "
            + "SET state=EXCLUDED.state",
            orderId);
    }
}
~~~

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IdempotentOrderListener {
    private final OrderProjectionService service;
    private final ObjectMapper json = new ObjectMapper();

    public IdempotentOrderListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "guarantees.orders.q")
    public void receive(Message message) {
        var body = new String(
            message.getBody(), StandardCharsets.UTF_8);
        try {
            JsonNode event = json.readTree(body);
            if (event == null || !event.isObject()
                || !event.path("eventId").isTextual()
                || !event.path("orderId").isTextual()
                || event.path("eventId").asText().isBlank()
                || event.path("orderId").asText().isBlank()) {
                throw new AmqpRejectAndDontRequeueException(
                    "Invalid event schema");
            }
            service.processOnce(
                event.path("eventId").asText(),
                event.path("orderId").asText());
            // Spring AUTO ACK sau khi method thành công.
            // @Transactional service đã commit khi trở về.
        } catch (JsonProcessingException badJson) {
            throw new AmqpRejectAndDontRequeueException(
                "Malformed event JSON", badJson);
        }
    }
}
~~~

**Không nhầm Spring `AUTO` với AMQP `autoAck=true`**. Spring listener `AUTO` thông thường để container gửi ACK sau khi listener hoàn tất theo chính sách; AMQP autoAck của Java Client có nghĩa broker không chờ consumer ACK. Nếu dùng Spring `MANUAL`, phải tự ACK đúng delivery tag trên consuming channel **sau DB commit**.

Mẫu Spring còn cần cấu hình topology, dependency JDBC/Jackson, nguồn dữ liệu, phân loại lỗi retry, DLX/DLQ và monitoring theo hệ thống thực. `AmqpRejectAndDontRequeueException` cho payload hỏng không tự tạo DLQ: phải khai báo DLX và binding tương ứng nếu muốn lưu lỗi.

## 17. Retry và dead-letter: cứu lỗi mà không tạo vòng lặp vô hạn

Khi publisher có kết quả **UNKNOWN**, retry phải bắt đầu từ **outbox**, không phải đợi DLQ. DLX/DLQ dành cho message **đã vào queue** và gặp điều kiện dead-letter trong quá trình lưu/tiêu thụ.

| Vấn đề | Cơ chế nên cân nhắc |
| --- | --- |
| Publisher chưa biết broker nhận chưa | Outbox retry + confirms + eventId ổn định |
| Message không có queue đích | `mandatory`/returns; alternate exchange có fallback queue |
| Consumer lỗi tạm thời | Retry có backoff, giới hạn attempts, có thể qua queue delay/DLX |
| Consumer lỗi vĩnh viễn | Reject/nack không requeue + DLX/DLQ/cách ly |
| Quorum queue có poison message | Delivery limit theo phiên bản/policy, DLX phù hợp |
| Consumer crash giữa xử lý và ACK | Broker redelivery + idempotency |

~~~mermaid
flowchart TD
    Q[("orders.q")] --> C{"Consumer xử lý"}
    C -->|"Thành công"| ACK["ACK sau commit"]
    C -->|"Lỗi tạm"| RET["Retry có giới hạn / backoff"]
    C -->|"Lỗi vĩnh viễn"| DLX{"DLX"}
    RET -->|"Đến lượt"| Q
    RET -->|"Hết budget"| DLX
    DLX --> DLQ[("orders.failed.q")]
~~~

**Cảnh báo:** `basicNack(tag,false,true)` có thể khiến message được giao lại rất nhanh, tạo **hot requeue loop**. Retry với delay/backoff cần thiết kế topology/workflow phù hợp; không mặc định broker tự chờ một khoảng tăng dần khi requeue.

### Khi dead-lettering cũng cần độ bền

Không mặc định mỗi lần DLX đều được xác nhận lưu bền ở đích theo cách giống publisher confirm. Độ tin cậy của dead-lettering phụ thuộc cấu hình, queue type và chiến lược phù hợp (ví dụ cơ chế **at-least-once dead-lettering** được RabbitMQ hỗ trợ cho một số cấu hình quorum queue). Cần thử đường DLX, kiểm tra binding/queue đích và cảnh báo khi đường chuyển lỗi hỏng.

## 18. Backpressure và giới hạn tải khi broker gặp sự cố

Nếu cluster tạm không có quorum hoặc consumer DB chậm, hai đầu hệ thống cần **giảm tải thay vì retry liên tục**:

- **Publisher:** giới hạn số outstanding confirms; không để outbox relay mở connection/attempt vô hạn; dùng exponential backoff + jitter.
- **Consumer:** đặt `prefetch` phù hợp; không giữ quá nhiều delivery chưa ACK; giới hạn concurrency theo DB/CPU.
- **Queue:** giám sát `messages_ready`, `messages_unacknowledged`, message age và tốc độ tăng backlog.
- **Storage:** theo dõi memory/disk alarms, flow control, disk available và chính sách TTL/max-length/overflow.
- **DLQ/fallback:** tách đường lỗi, tránh biến DLQ thành nơi lưu vô hạn không có người kiểm tra.

### Ví dụ lịch retry có giới hạn

\[
\text{delay}_n=\min(D_{\max},\,D_0 \times 2^{n-1})
\]

Với `D0=1s`, `Dmax=30s`:

| Lần retry | Delay cơ sở | Điều kiện tiếp tục |
| --- | --- | --- |
| 1 | 1 giây | Lỗi có thể phục hồi |
| 2 | 2 giây | Chưa vượt maxAttempts |
| 3 | 4 giây | Còn nguồn outbox |
| 4 | 8 giây | Broker/DB chưa hồi phục |
| 5 | 16 giây | Cân nhắc cảnh báo |
| 6 trở đi | Tối đa 30 giây | Phải có deadline/budget, không retry mãi |

**Jitter** làm các publisher không đồng loạt retry đúng một thời điểm sau khi node phục hồi. Khi hết retry budget, giữ hồ sơ `EXHAUSTED` để vận hành xử lý; đừng lặng lẽ xóa sự kiện.

## 19. Lab A: durable queue khi broker restart và giới hạn của bài test

**Chỉ làm trên môi trường RabbitMQ lab riêng**, không dừng production. Cần một broker có volume ổn định và vhost `guarantees-lab`.

1. Dùng chương trình `ConfirmedPublisherLab` tạo durable exchange/queue và publish một message persistent.
2. Xác nhận publisher đã nhận confirm ACK. Không chạy consumer hoặc dừng consumer để message còn ready.
3. Kiểm tra message bằng Management UI hoặc `rabbitmqctl`.
4. **Khởi động lại ứng dụng RabbitMQ/node lab một cách có kiểm soát**, giữ nguyên storage volume.
5. Đợi broker sẵn sàng; kết nối lại và kiểm tra queue/message.

~~~bash
rabbitmqctl list_queues -p guarantees-lab name durable messages_ready messages_unacknowledged consumers
~~~

**Kỳ vọng:** Với persistent message, durable queue, storage còn nguyên và broker xác nhận publish thành công, message có thể được phục hồi sau restart theo semantics RabbitMQ. Đây **không phải phép thử mất hẳn volume** và **không chứng minh queue đơn chịu lỗi node vĩnh viễn**.

Không xóa queue/volume để thử độ bền trên môi trường có dữ liệu thật. Nếu queue có consumer chạy, message ready có thể bằng 0 vì đã được giao hoặc ACK; cần đối chiếu cả logs/metrics.

## 20. Lab B: failover quorum queue ba thành viên

**Yêu cầu:** cluster RabbitMQ lab ba node có storage độc lập; quorum queue được khai báo với replication phù hợp. Không thử trên cluster production. Quản trị viên cần xác nhận phiên bản, quorum queue placement, leader và các member trước khi làm.

### Bước 1 — Tạo queue thử nghiệm

Trên một channel lab, có thể khai báo **quorum queue** bằng `x-queue-type`:

~~~java
channel.queueDeclare(
    "lab.guarantees.quorum.q",
    true, false, false,
    java.util.Map.of("x-queue-type", "quorum")
);
~~~

Để kiểm thử khả năng chịu lỗi **một node**, phải kiểm tra queue thực sự có **ba member ở ba node** theo cấu hình cluster/policy. Chỉ ghi `x-queue-type=quorum` không đủ để kết luận replica placement đúng.

### Bước 2 — Publish và quan sát

1. Publish một số message persistent đến queue qua default exchange; bật confirms và lưu `eventId` của từng message.
2. Ghi số lượng ACK và trạng thái queue trước sự cố.
3. Ngắt **một node lab** theo quy trình được phép, giữ hai node còn sống và kết nối được với nhau.
4. Quan sát quorum status/leader election, tạm ngừng hoặc timeout của client, khả năng phục vụ sau failover.
5. Kết nối lại; đối chiếu các eventId đã được confirm trước đó và tình trạng queue.
6. Cho consumer idempotent xử lý; kiểm tra không bỏ sót event theo phạm vi thử nghiệm và không lặp side effect.

### Bước 3 — Thử mất majority (chỉ lab)

Trong môi trường lab tách biệt có khả năng phục hồi, mô phỏng trạng thái **chỉ một trong ba member còn hoạt động**. Kỳ vọng queue không thể commit mới theo majority. Đừng biến mục này thành “ép minority tiếp tục publish”; nhiệm vụ là **quan sát availability giảm, timeout và cách ứng dụng backoff**.

### Bước 4 — Phục hồi

Khôi phục các node, đợi cluster/queue trở lại trạng thái khỏe mạnh, đối chiếu backlog, publisher attempts UNKNOWN và consumer duplicates. Ghi lại thời gian khôi phục thực tế; không tuyên bố zero downtime nếu lab có gián đoạn.

**Không tạo hoặc chỉnh cluster ngoài phạm vi sở hữu worker; đây là hướng dẫn bài học, không phải lệnh đã thực thi.**

## 21. Lab C: mạng publisher bị ngắt khi chờ confirm

Mục tiêu là chứng minh **không biết kết quả** khác **broker không nhận**.

1. Publisher lưu một `eventId=E-2` trong outbox lab và chuẩn bị `publishAttemptId=A`.
2. Gửi attempt A với publisher confirms; mô phỏng mất kết nối/dừng client trước khi quan sát kết quả ACK.
3. Đánh dấu A là **UNKNOWN** nếu không có bằng chứng confirm.
4. Tạo connection/channel mới và publish attempt B **cùng eventId**, khác `publishAttemptId`.
5. Quan sát queue: có thể có **một hoặc hai bản** vì không biết trạng thái của attempt A.
6. Cho consumer idempotent xử lý; số delivery có thể khác số side effect nghiệp vụ.

~~~text
Attempt A:  eventId=E-2, confirm=UNKNOWN
Attempt B:  eventId=E-2, confirm=ACK

Khả năng 1: broker chưa nhận A -> queue có B.
Khả năng 2: broker đã nhận A -> queue có A và B.
~~~

**Không viết assertion cố định rằng chỉ cần cắt mạng là chắc chắn tạo hai bản**. Đặc điểm của lỗi này chính là không có đủ thông tin để biết điều gì xảy ra trước khi đứt kết nối.

## 22. Lab D: consumer crash sau commit nhưng trước ACK

Thực hành này cần **DB lab** để quan sát idempotency, không chỉ log stdout.

1. Dùng `processed_message` với khóa `(consumer_name,event_id)` và bảng nghiệp vụ như mục 13/16.
2. Publish event `E-3`; consumer manual ack nhận message và commit DB.
3. **Trong lần thử lab riêng**, dừng consumer sau commit nhưng trước `basicAck` (hoặc mô phỏng ACK thất lạc).
4. Để broker xác định channel/connection đã đóng và redeliver message cho consumer mới.
5. Consumer mới thử insert cùng `eventId`; unique constraint cho biết event đã xử lý, không áp dụng side effect nữa.
6. ACK delivery mới sau khi xác minh duplicate.

| Điều quan sát | Kỳ vọng |
| --- | --- |
| Message có thể được giao lại | Có, vì lần trước chưa được broker ACK |
| Delivery tag lần mới | Thuộc channel mới, có thể khác |
| `redelivered` | Thường là `true` cho broker redelivery |
| Số lần consumer callback chạy | Có thể lớn hơn 1 |
| Số side effect DB cho cùng eventId | **1** nếu transaction idempotency đúng |

Nếu thay bằng AMQP `autoAck=true` hoặc ACK trước commit, có nguy cơ công việc chưa hoàn tất mà broker đã kết thúc delivery. Đó là phép so sánh nên làm **chỉ trên dữ liệu lab**, không thử trên thanh toán/email thật.

## 23. Lab E: routing sai và message đã vào DLQ

Hai thất bại này khác hoàn toàn:

| Tình huống | Mục tiêu kiểm tra | Cơ chế quan sát |
| --- | --- | --- |
| Publish tới exchange hợp lệ nhưng không có binding khớp | Message **unroutable** | `mandatory=true` + publisher return; hoặc alternate exchange |
| Message đã vào queue nhưng consumer reject không requeue | Message **dead-lettered** | DLX/DLQ khi cấu hình hợp lệ |
| Broker confirm ACK nhưng queue nghiệp vụ không tăng | Có thể đã route tới fallback hoặc có consumer đã ACK | Quan sát topology, fallback queue, log và metric |
| Consumer `basicNack(tag,false,true)` liên tục | Requeue loop | Redelivery rate, CPU, backlog, prefetch |

Thử trên topology lab, tạo một binding sai để nhận publisher return, sau đó tạo DLX và queue lỗi phù hợp rồi đưa một poison message vào consumer. Ghi log khác nhau cho **publish failure** và **processing failure**; không gộp cả hai thành một status `FAILED` chung.

## 24. Giám sát end-to-end và chẩn đoán vận hành

Một dashboard chỉ nhìn **queue length** không đủ. Cần kết hợp publisher, broker và consumer:

| Metric / sự kiện | Giúp trả lời câu hỏi |
| --- | --- |
| Publish attempts, confirm ACK/NACK, confirm latency | Broker đang xác nhận publish với tốc độ nào? |
| Confirm timeout và trạng thái UNKNOWN trong outbox | Có bao nhiêu sự kiện cần reconciliation/retry? |
| Publisher returns và fallback-queue ingress | Có routing key/binding sai hoặc fallback không mong muốn không? |
| Outbox pending, leased/in-flight quá hạn, EXHAUSTED | Sự kiện có nguy cơ không được phát tiếp không? |
| `messages_ready`, `messages_unacknowledged` | Backlog ở queue hay consumer đang giữ delivery? |
| Consumer redelivery rate, processing latency, DB error rate | Consumer crash, retry loop, downstream chậm? |
| Số duplicate eventId bị chặn | Retry publisher/consumer đang xảy ra bao nhiêu? |
| DLQ ingress/age, poison-message count | Có message lỗi cần điều tra không? |
| Quorum member/leader health và network partitions | Có còn majority và replica khỏe mạnh? |
| Memory/disk alarms, flow control, storage free | Broker bị áp lực tài nguyên không? |

### Log có cấu trúc theo sự kiện và attempt

~~~json
{
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-B",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "publishConfirm": "ACK",
  "publisherReturn": "NOT_OBSERVED",
  "consumerQueue": "orders.created.q",
  "consumerResult": "DUPLICATE_SKIPPED",
  "consumerAck": "ACK_REQUESTED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Đây là **log ứng dụng minh họa**, không phải JSON RabbitMQ tự tạo. `ACK_REQUESTED` không chứng minh broker đã nhận consumer ACK trong lúc mạng lỗi; `NOT_OBSERVED` không tự bảo đảm tất cả queue đích đều nhận message.

**Không đưa `eventId`, `messageId` hoặc `deliveryTag` thành nhãn Prometheus cho từng message** vì cardinality tăng rất lớn. Dùng IDs trong log/trace, metrics tổng hợp theo service, queue, loại lỗi và môi trường.

## 25. Bảo mật, cấu hình và quy trình khôi phục

Một hệ thống có cơ chế retry mạnh nhưng cấu hình bảo mật yếu vẫn có rủi ro:

- **Vhost và ACL ít quyền:** publisher cần quyền `write` tới exchange, consumer cần `read` từ queue; tách tài khoản deploy có `configure` nếu vận hành cho phép.
- **TLS và secret manager:** bảo vệ đường mạng client–broker, không hardcode credential trong code/Markdown deploy.
- **Quyền replay/DLQ:** chỉ operator/workflow được phê duyệt mới republish sự kiện quan trọng, giữ audit ai replay, khi nào và vì sao.
- **Chống payload độc hại:** validate schema, size, content type và nguồn phát; không log toàn payload chứa PII/token/thông tin tài chính.
- **Retention và backup:** biết rõ TTL, max-length/overflow, queue lifecycle, storage volume, replication và RPO/RTO.
- **Recovery runbook:** trình tự khôi phục node, kiểm tra quorum, chờ leader ổn định, đối chiếu outstanding UNKNOWN, resume relay có rate limit, giám sát consumer duplicate và backlog.
- **Thử nghiệm trước production:** diễn tập restart, node failure, network partition có kiểm soát, consumer crash và DB outage trong lab/staging.

**Đừng tự động tăng số replica, thay queue type hay xóa volume đang chứa dữ liệu production để “sửa lỗi”**. Thay đổi topology và quorum membership cần quy trình migration, kiểm tra điều kiện chịu lỗi và backup phù hợp.

## 26. Những hiểu lầm thường gặp

| Khẳng định sai | Vì sao sai? | Cách nghĩ đúng |
| --- | --- | --- |
| “Durable queue nghĩa là có nhiều replica.” | Durable là tính tồn tại qua restart; replication phụ thuộc queue type | Đọc cấu hình queue và placement |
| “Cluster RabbitMQ bảo đảm mọi queue sống khi mất node bất kỳ.” | Queue có thể chỉ ở một node hoặc mất quorum | Thiết kế queue replication/failure domains |
| “Quorum queue không thể tạo duplicate.” | Confirm mất rồi retry vẫn có thể publish lại | Quorum + eventId + idempotency |
| “Publisher confirm ACK = consumer xử lý xong.” | Confirm chỉ nói broker xử lý publish | Theo dõi consumer và business state |
| “Timeout = broker chắc chắn chưa nhận.” | ACK có thể thất lạc | UNKNOWN + retry an toàn |
| “Connection tự phục hồi sẽ tự phát lại mọi message.” | Auto recovery không là outbox | Relay từ nguồn sự kiện bền |
| “Consumer ACK nghĩa là database đã commit.” | Broker không kiểm tra DB | Ack sau transaction/idempotency |
| “`redelivered=false` nghĩa là không trùng.” | Hai publisher attempts đều có thể là delivery đầu | Dedup theo eventId |
| “Có DLQ thì mọi message lỗi luôn được bảo toàn.” | DLX/routing/queue policy có thể hỏng | Test dead-letter flow và monitor |
| “Requeue=true tạo delay tự động.” | Requeue có thể giao lại ngay | Retry có backoff/budget |
| “Tăng prefetch tối đa giúp tránh backlog.” | Có thể làm nhiều message mắc ở unacked | Benchmark và quan sát |
| “Bật TLS là đủ bảo vệ.” | Còn ACL, secrets, payload, replay permissions | Defense in depth |

## 27. Checklist thiết kế trước production

- [ ] Xác định mức bảo đảm cần thiết theo từng luồng: at-most-once / at-least-once / effectively-once.
- [ ] Publisher có **confirm mode** và ghi kết quả ACK/NACK/UNKNOWN, không chỉ log `basicPublish` xong.
- [ ] Có `mandatory`/returns hoặc AE theo hợp đồng routing; không coi confirm ACK là chứng minh queue đích.
- [ ] Có **eventId** ổn định, outbox hoặc nguồn sự kiện bền để retry sau crash.
- [ ] Retry có **backoff, jitter, maxAttempts**, phân loại lỗi terminal vs lỗi tạm.
- [ ] Trạng thái UNKNOWN được giữ để retry/reconcile mà không tạo eventId mới.
- [ ] Durable exchange/queue, persistent message và queue type được chọn theo nhu cầu.
- [ ] Nếu yêu cầu chịu lỗi node, có quorum queue/replication và phân bố member trên failure domains phù hợp.
- [ ] Đã kiểm tra hành vi **mất leader** và **mất majority** trong lab/staging.
- [ ] Consumer không ACK sớm, có transaction/idempotency theo khóa nghiệp vụ.
- [ ] Biết phạm vi `deliveryTag` theo channel; không double-ack hoặc multi-ack sai.
- [ ] Consumer có chính sách lỗi tạm/vĩnh viễn, giới hạn retry và DLX/DLQ được kiểm thử.
- [ ] Có backpressure cho publisher outstanding confirms và consumer prefetch/concurrency.
- [ ] Có dashboard publish confirms, outbox, broker quorum health, ready/unacked, redelivery, DLQ và DB side effects.
- [ ] Có runbook RPO/RTO, khôi phục cluster, backup/storage, xử lý UNKNOWN và replay an toàn.
- [ ] Có ACL/vhost, TLS, bảo vệ credentials, kiểm soát quyền replay và payload.

## 28. Câu hỏi tự đánh giá

1. Vì sao durable classic queue trên một node vẫn có thể mất dữ liệu khi volume của node đó mất hẳn?
2. Với quorum queue ba thành viên, nếu chỉ còn một node hoạt động thì khả năng commit mới ra sao?
3. Một node leader của quorum queue chết sau khi broker commit E1 nhưng trước khi publisher nhận confirm. Retry có thể tạo điều gì?
4. Khi publisher timeout, tại sao không được đồng nhất UNKNOWN với NACK?
5. Phân biệt mất mạng **publisher–broker** và phân hoạch **node–node** trong cluster.
6. Khi connection recovery hoàn tất, publisher có được giả định toàn bộ publish đang chờ đã được phát lại không?
7. Vì sao consumer crash sau DB commit nhưng trước ACK có thể gây redelivery?
8. Consumer nên ACK trước hay sau DB commit? Nếu sau commit vẫn có rủi ro gì?
9. `redelivered=false` có bảo đảm `eventId` chưa từng được consumer khác xử lý không?
10. Trong hệ thống có billing và analytics queues độc lập, vì sao khóa idempotency thường cần tên consumer?
11. Transactional outbox giải quyết khoảng lỗi nào? Nó có tự loại publisher duplicates không?
12. Nếu consumer gọi HTTP payment API ngoài DB transaction, cần thêm biện pháp gì để tránh side effect lặp?
13. Khi publisher nhận `basic.return`, tại sao retry cùng routing key ngay lập tức có thể vô ích?
14. Tại sao `basicNack(tag,false,true)` lặp liên tục gây hot loop?
15. Hãy thiết kế bốn ca lab: broker restart, quorum leader failover, publisher lost-confirm, consumer crash sau DB commit. Mỗi ca cần quan sát chỉ số nào để đánh giá?

## 29. Tài liệu tham khảo

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi node, kết nối, phục hồi và các giới hạn.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): hai tầng xác nhận và kết quả không chắc chắn.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum, leader, replication và tính sẵn sàng.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): mô hình cluster, queue placement và hành vi node.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): phân hoạch mạng và các lựa chọn vận hành cluster.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, returns và publish reliability.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ack.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): luồng dead-letter và cấu hình.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel`, confirms, consume, acknowledgement.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, `@RabbitListener`, acknowledgement mode.

### Ghi nhớ

**Bảo đảm giao nhận khi node, mạng hoặc ứng dụng gặp lỗi là một thuộc tính end-to-end, không phải một tùy chọn RabbitMQ duy nhất.** Với broker, chọn **durable/persistent + publisher confirms** và **quorum replication** khi cần chịu lỗi node; hiểu rằng mất đa số làm giảm khả năng phục vụ. Với publisher, mất confirm dẫn đến **UNKNOWN**, cần **outbox + retry có giới hạn** và chấp nhận khả năng tạo duplicate. Với consumer, mất ACK sau DB commit gây **redelivery**, nên dùng **transaction idempotent + ACK sau commit**. Với các lỗi xử lý, cần **retry có backoff, DLX/DLQ**, monitoring và runbook khôi phục. Thiết kế tốt không hứa loại bỏ hoàn toàn mọi lỗi: nó làm rõ ranh giới bảo đảm, phát hiện trạng thái chưa chắc chắn và phục hồi **mà không làm sai tác dụng nghiệp vụ**.
