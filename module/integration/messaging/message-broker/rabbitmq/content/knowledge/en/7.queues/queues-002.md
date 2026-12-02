# Classic queue, quorum queue và stream: các mô hình lưu trữ khác nhau trong RabbitMQ

## 1. Vì sao RabbitMQ có nhiều mô hình lưu trữ?

RabbitMQ thường được biết đến qua luồng **publisher → exchange → binding → queue → consumer**. Tuy nhiên, không phải mọi dữ liệu đều có cùng cách sử dụng. Một tác vụ gửi email cần được xử lý rồi kết thúc; một sự kiện thanh toán quan trọng cần chịu lỗi node; còn luồng sự kiện phục vụ phân tích có thể cần **đọc lại lịch sử nhiều lần**.

Ba kiểu tài nguyên phổ biến giải quyết những nhu cầu khác nhau:

- **Classic queue:** hàng đợi truyền thống cho công việc được giao và xác nhận hoàn tất; lưu trữ chủ yếu tại một node, hỗ trợ nhiều tính năng queue.
- **Quorum queue:** hàng đợi có dữ liệu được nhân bản và đồng thuận theo **Raft**, thích hợp với công việc quan trọng cần chịu lỗi node trong cụm.
- **Stream:** nhật ký sự kiện **append-only**, lưu theo offset, cho phép nhiều nhóm consumer đọc lại cùng một dữ liệu mà không xóa message sau khi đã đọc.

Khác biệt quan trọng nhất không phải kiểu exchange mà là **mô hình lưu trữ và cách tiêu thụ message**. Cùng một direct/topic exchange có thể định tuyến tới các tài nguyên đích thích hợp, nhưng cách lưu, ack, replay và retention phụ thuộc loại queue/stream đã tạo.

### Mục tiêu học tập

Sau bài này, bạn sẽ biết cách:

1. Phân biệt semantics của classic queue, quorum queue và stream.
2. Dự đoán chuyện gì xảy ra sau consume/ack, restart broker và mất một node.
3. Hiểu **durable/persistent**, **quorum/majority** và **offset/retention** không đồng nghĩa.
4. Khai báo các loại tài nguyên bằng Java AMQP Client hoặc Spring AMQP.
5. Chọn mô hình phù hợp cho work queue, business event và event log, kèm giới hạn tải, retry, dead-letter, bảo mật và giám sát.

## 2. So sánh nhanh trước khi đi sâu

| Tiêu chí | Classic queue | Quorum queue | Stream |
|---|---|---|---|
| Bản chất | Queue giao việc, message được lấy khỏi queue sau khi hoàn tất | Queue giao việc có replication/consensus | Log append-only, đọc theo vị trí/offset |
| Thường chọn khi | Tác vụ đơn giản, tương thích nhiều tính năng queue | Tác vụ/sự kiện nghiệp vụ quan trọng, cần chịu lỗi node | Lượng sự kiện lớn, nhiều nhóm đọc, cần replay |
| Lưu trữ | Một bản queue hoạt động ở một node; có thể lưu trên đĩa | Nhật ký/định trạng được nhân bản giữa thành viên theo Raft | Các segment dữ liệu append-only; có thể nhân bản giữa các node |
| Cách hoàn tất | Consumer ack, broker loại message khỏi queue | Consumer ack, trạng thái queue được duy trì theo cơ chế quorum | Đọc **không xóa** record; tiêu thụ dựa trên offset |
| Đọc lại dữ liệu đã xử lý | Không, trừ khi đã được lưu ở nơi khác | Không, trừ khi đã được lưu ở nơi khác | Có, nếu record vẫn còn theo retention |
| Khi một node lỗi | Queue nằm trên node lỗi có thể không khả dụng | Có thể tiếp tục nếu quorum còn đủ và bầu được leader | Khả năng đọc/ghi tùy trạng thái leader/replicas và cấu hình replication |
| Durability | Queue durable + message persistent + confirm theo yêu cầu | Queue luôn có định hướng durable và xác nhận theo quorum | Log lưu bền theo cơ chế stream và chính sách retention |
| Tính năng nổi bật | TTL, priority, DLX, exclusive/auto-delete khi phù hợp | Raft replication, poison-message handling/delivery-limit, DLX | Offset, replay, independent readers, retention theo tuổi/dung lượng |
| Chi phí cần tính | Disk/RAM/CPU node giữ queue | Disk, network và consensus của nhiều replica | Disk theo retention, replica, throughput và số consumer đọc |

Đây là bảng định hướng, **không phải** cam kết về hiệu năng. Tính năng chính xác còn phụ thuộc phiên bản RabbitMQ, policy và giao thức/SDK sử dụng. Ví dụ quorum queue không đơn giản là classic queue có thêm một vài bản sao; stream cũng không phải queue truyền thống được đặt TTL lâu hơn.

## 3. Những khái niệm chung cần phân biệt

### 3.1. Exchange vẫn làm nhiệm vụ định tuyến

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange<br/>direct / topic / fanout"}
    X -->|"Binding A"| C[("Classic queue<br/>jobs.classic.q")]
    X -->|"Binding B"| Q[("Quorum queue<br/>payments.quorum.q")]
    X -->|"Binding C"| S[("Stream<br/>events.stream")]
    C --> CW["Worker: consume + ack"]
    Q --> QW["Worker: consume + ack"]
    S --> SW["Readers: offsets + replay"]
```

Publisher gửi message vào exchange với **routing key**; exchange so với **binding** để chọn đích. Đích thuộc loại nào không thay đổi quy tắc exact-match của direct exchange hay wildcard của topic exchange. Song **sau khi message vào đích**, semantics của queue hoặc stream mới quyết định cách lưu và đọc.

### 3.2. Ba nghĩa khác nhau của từ “bền vững”

**Durable topology** nghĩa là định nghĩa tài nguyên được duy trì sau restart theo quy tắc RabbitMQ. **Message persistence** là tính chất liên quan đến lưu message, chẳng hạn `deliveryMode=2` với classic queue durable. **High availability** là khả năng tiếp tục phục vụ khi một node bị lỗi, đòi hỏi replication/quorum và hạ tầng phù hợp.

Một durable classic queue có persistent messages có thể phục hồi qua restart nếu dữ liệu lưu trữ vẫn còn, nhưng **không tự có khả năng tiếp tục phục vụ khi máy giữ queue mất hoàn toàn**. Quorum queue và stream có thể nhân bản dữ liệu; tuy nhiên không mô hình nào bảo đảm an toàn tuyệt đối trước việc mất cả tập replica hoặc mất dữ liệu do vận hành sai.

### 3.3. Consumer ack khác offset

- **Queue:** consumer nhận delivery, xử lý và gửi `basic.ack` (hoặc framework ack tương đương). Broker có thể xóa message khỏi queue sau ack. Message chưa ack có thể được giao lại.
- **Stream:** reader theo dõi **offset** của record trong log. Đọc xong không làm record biến mất; nhóm khác hoặc cùng nhóm có thể đọc lại nếu chưa vượt retention. Cách quản lý/commit offset tùy API và ứng dụng.

**Publisher confirm** là mốc broker xác nhận trách nhiệm nhận publish, không thay thế consumer ack hoặc stream offset. Dù dùng loại nào, message có thể được gửi lặp khi publisher mất mạng trước khi nhận confirm; hệ thống cần định danh sự kiện và xử lý idempotent.

## 4. Classic queue: hàng đợi công việc truyền thống

### 4.1. Cách lưu trữ và tiêu thụ

Classic queue phù hợp với mô hình **một công việc được giao cho một worker tại một thời điểm**. Khi nhiều worker cùng consume một classic queue, chúng cạnh tranh nhận message. Sau khi worker xử lý thành công và ack, message không còn trong queue như một record lịch sử để đọc lại.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Classic queue
    participant W as Worker
    P->>X: publish(job)
    X->>Q: route
    Q->>W: deliver(job, deliveryTag)
    W->>W: xử lý công việc
    W-->>Q: basic.ack(deliveryTag)
    Note over Q: Message được loại khỏi queue
```

Classic queue dùng cấu trúc lưu trữ của RabbitMQ để quản lý message trên node lưu queue. Broker có thể sử dụng cả RAM và đĩa để tối ưu hoạt động; không suy từ chỉ số RAM rằng message có hoặc không được lưu bền.

### 4.2. Durability và giới hạn chịu lỗi

Một cấu hình quan trọng thường gồm:

```text
Exchange:    jobs.events       durable=true
Queue:       jobs.classic.q    durable=true, x-queue-type=classic
Message:     deliveryMode=2    (persistent)
Publisher:   confirm mode      (xử lý ack/nack/timeout)
Consumer:    manual ack sau xử lý
```

**Durable queue** giữ định nghĩa queue; **persistent message** hỗ trợ phục hồi nội dung sau restart; **publisher confirms** giúp nhận biết message đã được broker chấp nhận theo cơ chế xác nhận. Không một yếu tố riêng lẻ nào bảo đảm end-to-end exactly-once.

Ở các bản RabbitMQ hiện đại, **classic queue không còn mô hình classic mirrored queues cũ**; không nên dùng hướng dẫn “mirror classic queue bằng policy ha-mode” của các bản cũ để thiết kế HA hiện nay. Nếu cần dữ liệu queue được nhân bản chịu lỗi node, thường xem xét quorum queue.

### 4.3. Khi nào chọn classic?

Classic hợp lý khi:

- Job đơn giản, có thể tạo lại nếu cần, hoặc chấp nhận giới hạn HA của queue.
- Ứng dụng cần các tính năng cổ điển như **message priority**, **exclusive queue**, **auto-delete** trong ngữ cảnh phù hợp.
- Có workload nhỏ hoặc yêu cầu tương thích mà quorum queue/stream chưa đáp ứng.
- Muốn kiểm thử nhanh cơ chế exchange, binding, consumer, ack, TTL và dead-letter.

Classic không nên là lựa chọn chỉ vì “nhẹ hơn” mà bỏ qua yêu cầu phục hồi khi node giữ queue hỏng. Cần benchmark với message size, confirmation mode, số consumer và mức tồn đọng thật của ứng dụng.

## 5. Quorum queue: replication và tính sẵn sàng dựa trên Raft

### 5.1. Cơ chế leader, follower và majority

Quorum queue được thiết kế như một nhóm replica vận hành theo thuật toán **Raft**. Một replica là **leader** xử lý hoạt động logic của queue, các replica còn lại theo dõi và lưu dữ liệu theo cơ chế đồng thuận. Để duy trì hoạt động cần **đa số thành viên có thể phối hợp** (quorum).

```mermaid
flowchart TB
    P["Publisher"] --> L["Node A<br/>Quorum leader"]
    L <-->|"Raft replication"| F1["Node B<br/>Follower"]
    L <-->|"Raft replication"| F2["Node C<br/>Follower"]
    L --> ACK["Publisher confirm<br/>sau khi đủ điều kiện ghi nhận"]
    L --> C["Consumer delivery"]
```

Ví dụ một nhóm 3 replica:

\[
\text{majority}(3)=\lfloor 3/2 \rfloor + 1 = 2.
\]

Nếu một node trong nhóm ba replica lỗi, còn **hai thành viên** hoạt động và giao tiếp được thì quorum có thể tiếp tục (sau bầu leader nếu cần). Nếu chỉ còn **một** thành viên, queue không đủ quorum để tiếp tục các hoạt động yêu cầu đồng thuận. **Một RabbitMQ node còn sống không đồng nghĩa quorum queue đang sẵn sàng.**

Đừng nhầm danh sách broker addresses cho Java Client với membership của quorum queue: nhiều địa chỉ chỉ giúp **mở TCP connection** tới node còn sống; nó không quyết định số replica của queue.

### 5.2. Durability và đặc tính sử dụng

Quorum queue là loại queue hướng đến **durable, replicated storage**. Không khai báo quorum queue transient hoặc exclusive như một classic queue tạm thời. Đối với quorum queue, broker lưu message theo cơ chế bền vững của loại queue; **đặt `deliveryMode=1` không biến quorum queue thành queue chỉ dùng RAM**. Publisher confirmations nên được dùng để biết broker đã nhận trách nhiệm theo semantics quorum.

Consumer vẫn dùng cơ chế **deliver → xử lý → acknowledgement** và message được loại khỏi tập công việc còn chờ khi ack. Quorum queue **không trở thành replayable event log** chỉ vì có nhiều replica.

Đặc điểm cần cân nhắc:

- Ghi và nhân bản qua mạng/đĩa khiến chi phí thường cao hơn một queue chỉ có một bản lưu; đổi lại tăng khả năng chịu lỗi node khi có đủ replica.
- Tình trạng **leader, followers, quorum** và khả năng node giao tiếp là yếu tố quan trọng; mất leader có thể dẫn tới giai đoạn bầu leader và gián đoạn ngắn.
- Quorum queue có cơ chế xử lý delivery thất bại lặp lại và **delivery limit/poison-message**; chính sách mặc định và các chi tiết thay đổi theo phiên bản RabbitMQ (ví dụ thế hệ 4.x có default delivery-limit trên quorum queues). Cần kiểm tra cấu hình phiên bản thực tế, DLX và đường dead-letter.
- Một số tính năng classic như message priority và exclusive/auto-delete queue không tương đương trên quorum queue. Không assume cùng tập tính năng giữa các loại.

### 5.3. Khi nào chọn quorum?

Phù hợp với queue xử lý thanh toán, ghi nhận đơn hàng, điều phối nghiệp vụ quan trọng hoặc job không được mất chỉ vì lỗi một node, **nếu hạ tầng có đủ node và vị trí replica phù hợp**. Một quorum queue tạo trên **broker chỉ có một node** vẫn có thể dùng cơ chế quorum với một replica, nhưng **không có khả năng chịu lỗi node** như nhóm 3 replica.

Không chọn quorum chỉ dựa trên một nhãn “HA”. Cần xác định mức chịu lỗi, chi phí replica, mục tiêu throughput/latency, dung lượng đĩa, khả năng mất quorum và cách ứng dụng retry/idempotent khi publish/ack bị gián đoạn.

## 6. Stream: nhật ký append-only và đọc lại theo offset

### 6.1. Lưu message khác queue như thế nào?

Một RabbitMQ stream là **log có thứ tự theo offset**, trong đó record mới được **append** vào cuối. Reader có thể bắt đầu từ một offset cụ thể, từ đầu, từ cuối hoặc theo một vị trí mà API hỗ trợ. **Đọc một record không xóa record đó khỏi stream**.

```mermaid
flowchart LR
    P["Event publishers"] --> S[("Stream: orders.events.stream<br/>offset 0,1,2,...N")]
    S --> A["Analytics reader<br/>đọc offset riêng"]
    S --> U["Audit reader<br/>đọc offset riêng"]
    S --> R["Replay reader<br/>đọc lại từ offset cũ"]
```

Ví dụ stream `orders.events.stream` có các record:

```text
Offset 101: OrderCreated(ORD-1)
Offset 102: OrderPaid(ORD-1)
Offset 103: OrderCreated(ORD-2)
Offset 104: OrderCancelled(ORD-2)
```

Nhóm phân tích có thể đang đọc ở offset 104; nhóm kiểm toán có thể chỉ đọc tới 102. Một nhóm mới muốn tạo lại báo cáo có thể bắt đầu từ offset 101 **nếu dữ liệu đó vẫn được giữ**. Không cần publisher phát lại tất cả message khi log vẫn còn.

### 6.2. Retention khác acknowledgement

Classic/quorum queue thường giải phóng message sau ack. Stream giữ record theo **retention policy**, ví dụ theo thời gian (`x-max-age`) hoặc dung lượng (`x-max-length-bytes`) khi được hỗ trợ. Vì vậy:

- Consumer đã đọc hết stream **không khiến log rỗng**.
- Nhiều consumer/nhóm reader có thể đọc cùng record mà không cạnh tranh theo semantics queue truyền thống.
- Một consumer nghỉ lâu hơn retention có thể **không đọc lại được các record quá cũ**; offset đã lưu có thể trỏ tới vùng dữ liệu bị xóa do retention.
- Dung lượng lưu trữ của stream tăng theo **tốc độ ghi × thời gian lưu giữ** (và hệ số replica/overhead), không giảm ngay chỉ vì consumer xử lý nhanh.

RabbitMQ stream thường được chia thành các **segment** để phục vụ ghi tuần tự và xóa theo chính sách giữ dữ liệu. Retention theo thời gian/kích thước không nên được diễn giải như message TTL hoặc DLX của classic queue: mục đích và hành vi khác nhau.

### 6.3. Các cách truy cập stream

RabbitMQ có thể cho phép thao tác stream qua **AMQP 0-9-1** với giới hạn riêng; ứng dụng muốn khai thác tốt stream nên xem xét **RabbitMQ Stream Protocol** và client chuyên dụng (thường qua cổng `5552` khi được bật/cấu hình) hoặc framework hỗ trợ streams.

Native stream client thường cho phép xây dựng producer/consumer, tracking offset và xử lý replay rõ ràng. Stream có thể hỗ trợ các mô hình mở rộng như **super streams/partitioning** khi dùng giao thức/cơ chế phù hợp, nhưng không tự bảo đảm thứ tự tuyệt đối giữa các partition.

**Không xem `basic.ack` là cách xóa record khỏi stream.** Khi dùng AMQP 0-9-1, cách consume stream khác queue thường và có yêu cầu riêng về chế độ ack/offset; kiểm tra tài liệu/API đúng phiên bản. Cần thiết kế việc lưu offset, tiến trình đọc và idempotency theo chính sách của ứng dụng.

### 6.4. Khi nào chọn stream?

Stream phù hợp với event sourcing ở mức lưu event log, audit trail có replay, phân tích luồng, tích hợp nhiều nhóm đọc và xử lý lịch sử. Nó **không tự thay thế cơ sở dữ liệu nguồn sự thật** hoặc bảo đảm lưu dữ liệu vô hạn: retention, backup, phân quyền và cơ chế phục hồi phải được thiết kế.

Nếu workload chỉ cần “một job được xử lý một lần rồi biến mất”, dùng stream có thể làm phức tạp offset và lifecycle không cần thiết. Nếu yêu cầu nhiều người đọc lại event, classic/quorum queue đơn thuần không cung cấp cùng semantics replay.

## 7. So sánh vòng đời một message trên ba mô hình

Hãy xem cùng sự kiện `OrderCreated(eventId=evt-1001)` được đưa vào ba loại đích độc lập.

### 7.1. Sau khi publisher gửi

1. **Classic:** broker giữ message trong classic queue, có thể lưu persistent nếu queue durable và message yêu cầu persistent.
2. **Quorum:** message được ghi nhận theo semantics queue Raft/replicas; publisher confirm là tín hiệu broker đã chấp nhận theo cơ chế đó.
3. **Stream:** record mới được append vào cuối log, nhận offset; consumer có thể dùng offset để biết mình đã đọc tới đâu.

### 7.2. Sau khi consumer xử lý

| Trạng thái | Classic | Quorum | Stream |
|---|---|---|---|
| Mới nhận, chưa xử lý | Message chờ giao/đang unacked | Message chờ giao/đang unacked | Record sẵn sàng để reader đọc theo offset |
| Consumer xử lý thành công | Gửi acknowledgement | Gửi acknowledgement | Reader tiến offset và có thể ghi checkpoint |
| Sau khi hoàn tất | Message được loại khỏi queue | Message được loại khỏi tập công việc queue | Record vẫn tồn tại cho tới khi bị retention loại |
| Consumer khác đến muộn | Không thể đọc message đã ack | Không thể đọc message đã ack | Có thể đọc record cũ nếu retention còn giữ |
| Consumer crash khi đang xử lý | Có thể redeliver delivery chưa ack | Có thể redeliver delivery chưa ack; có cơ chế delivery-limit | Reader thường đọc lại từ vị trí được chọn/đã checkpoint |
| Muốn xóa dữ liệu lịch sử | Message đã ack không còn; có thể purge queue chưa xử lý | Tương tự, nhưng phải xét vận hành quorum | Điều chỉnh retention/xóa stream có kiểm soát |

**Không nhầm “đã đọc” với “đã xóa”.** Trong queue, ack ảnh hưởng đến lifecycle của message. Trong stream, record được giữ theo retention, nên cùng một event có thể phục vụ nhiều use case phân tích hoặc replay.

### 7.3. Về thứ tự message

Một queue có thể giao message theo thứ tự vào queue trong điều kiện đơn giản, nhưng **nhiều consumer, requeue, priority, retry và sự cố** có thể làm thứ tự xử lý nghiệp vụ khác thứ tự publish. Quorum queue cũng không biến việc xử lý song song thành exactly-ordered business processing.

Stream có thứ tự **theo offset trong từng stream/partition**. Nếu dùng nhiều partition/super stream, không suy ra có một total order tuyệt đối giữa tất cả partition. Khi cần thứ tự theo `orderId`, phải thiết kế khóa phân vùng, consumer assignment và xử lý tuần tự theo khóa thích hợp.

## 8. Java AMQP Client: khai báo classic, quorum và stream

RabbitMQ Java Client cho phép khai báo queue bằng `queueDeclare` và truyền `x-queue-type` trong queue arguments. Mỗi queue nên có **tên riêng**, vì **không thể chuyển đổi một queue đã tồn tại từ classic sang quorum/stream chỉ bằng cách khai báo lại cùng tên**.

### 8.1. Tạo ba tài nguyên trong lab

Ví dụ dưới đây dùng Java 17+, RabbitMQ Java Client (AMQP 0-9-1) và biến môi trường `RABBITMQ_URI`. Broker/vhost phải có quyền khai báo và hỗ trợ loại queue tương ứng. Stream protocol plugin không nhất thiết được dùng trong đoạn khai báo AMQP này; để tiêu thụ stream bằng native client, môi trường cần bật và mở listener của giao thức stream riêng.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareStorageModels {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.storage.x", BuiltinExchangeType.DIRECT, true
            );

            channel.queueDeclare(
                "lab.jobs.classic.q",
                true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueDeclare(
                "lab.jobs.quorum.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
            );
            channel.queueDeclare(
                "lab.audit.events.stream",
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-length-bytes", 100_000_000L,
                    "x-max-age", "1D"
                )
            );

            channel.queueBind(
                "lab.jobs.classic.q", "lab.storage.x", "jobs.classic"
            );
            channel.queueBind(
                "lab.jobs.quorum.q", "lab.storage.x", "jobs.quorum"
            );
            channel.queueBind(
                "lab.audit.events.stream", "lab.storage.x", "events.stream"
            );
            System.out.println("Đã khai báo ba loại tài nguyên");
        }
    }
}
```

**Giải thích code:**

- Mỗi lệnh `queueDeclare` tạo/xác minh một tài nguyên với queue type khác nhau trong **cùng vhost**.
- `durable=true` là điều kiện phù hợp cho quorum queue và stream; chúng không được sử dụng theo mô hình exclusive/auto-delete tạm thời như classic queue.
- `x-max-length-bytes` và `x-max-age` là ví dụ **retention của stream**, không phải `x-message-ttl` và cũng không phải lời hứa rằng mọi record tồn tại đúng 24 giờ trong mọi thời điểm.
- Vhost, phiên bản broker và policies có thể tác động đến giá trị mặc định/tính hợp lệ của arguments. Thay đổi immutable arguments trên queue đã tồn tại có thể dẫn đến `PRECONDITION_FAILED`.

Trên một node lab, các loại queue có thể khai báo để tìm hiểu API, nhưng **không thể đánh giá khả năng failover quorum** khi chưa có cụm đủ node và replica.

### 8.2. Publish một message cho từng đích

Đoạn sau có thể đặt bên trong `try` với `Channel` đã tạo, sau khi khai báo topology:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

channel.confirmSelect();
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .messageId("evt-1001")
    .contentType("application/json")
    .deliveryMode(2)
    .build();
byte[] payload = """
    {"eventId":"evt-1001","eventType":"OrderCreated",
     "orderId":"ORD-1001"}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.storage.x", "jobs.classic", true, properties, payload
);
channel.basicPublish(
    "lab.storage.x", "jobs.quorum", true, properties, payload
);
channel.basicPublish(
    "lab.storage.x", "events.stream", true, properties, payload
);
channel.waitForConfirmsOrDie(10_000);
```

Trong ví dụ, cả ba message có cùng body để **so sánh semantics lưu trữ**, nhưng về mặt logic chúng là ba lượt publish khác nhau. Để phát hiện unroutable khi dùng `mandatory=true`, ứng dụng cần thêm `ReturnListener` và ghép kết quả return với confirm/correlation; confirm thành công **không khẳng định** có queue đích nếu routing sai.

Với classic queue, `deliveryMode(2)` hỗ trợ persistent message khi queue durable; với quorum và stream, lưu trữ được quyết định bởi cơ chế của chính loại tài nguyên. Đừng dựa vào việc thay `deliveryMode` thành 1 để bỏ qua lưu bền của quorum/stream.

### 8.3. Classic/quorum consumer: xử lý rồi ack

```java
import java.nio.charset.StandardCharsets;

channel.basicQos(10);
channel.basicConsume(
    "lab.jobs.quorum.q",
    false, // manual acknowledgement
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // DEMO: trong thực tế phải validate, khử trùng,
            // commit nghiệp vụ thành công rồi mới ack.
            System.out.println("Processed: " + json);
            channel.basicAck(tag, false);
        } catch (Exception exception) {
            // Cần thiết kế DLX/DLQ và retry phù hợp trước khi dùng.
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> { }
);
```

Đổi tên queue thành `lab.jobs.classic.q` để thử trên classic queue. Đoạn code giả định `channel` thuộc một connection đang sống lâu dài; **không đóng connection ngay sau `basicConsume`** khi muốn nhận message. Nếu không có DLX, `basicNack(requeue=false)` có thể khiến message bị loại. Đối với quorum queue, giới hạn redelivery và DLX cũng cần được cấu hình/quan sát để tránh poison-message loop.

### 8.4. Stream consumer qua AMQP 0-9-1: đọc từ offset

RabbitMQ hỗ trợ thao tác stream qua AMQP 0-9-1 với những giới hạn của giao thức. Ví dụ một consumer chọn đọc từ **đầu stream** bằng consumer argument `x-stream-offset`:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

channel.basicConsume(
    "lab.audit.events.stream",
    true, // stream AMQP consume dùng no-ack, không xóa record
    Map.of("x-stream-offset", "first"),
    (consumerTag, delivery) -> {
        Object offset = delivery.getProperties().getHeaders()
            .get("x-stream-offset");
        System.out.println(
            "offset=" + offset + ", body=" +
            new String(delivery.getBody(), StandardCharsets.UTF_8)
        );
    },
    consumerTag -> { }
);
```

Đây là **minh họa riêng** cho stream, không chạy đồng thời cùng consumer queue ở đoạn trước trên một `Channel` nếu không thiết kế quản lý channel/thread phù hợp. Để đọc lại, có thể tạo consumer mới ở offset `first` hoặc offset cụ thể mà API hỗ trợ, **miễn record còn trong retention**. Không dùng `basicAck` để “xóa” record stream; cơ chế tiêu thụ và offset khác với queue truyền thống.

Với workload stream thực tế, nên sử dụng **RabbitMQ Stream Java Client** hoặc tích hợp stream được hỗ trợ phù hợp để quản lý offset/checkpoint, kết nối stream protocol, batching và throughput. Các lời gọi ở trên minh họa semantics AMQP, không phải mẫu ứng dụng stream throughput cao.

## 9. Spring AMQP: biểu diễn queue type bằng bean

Spring AMQP có `QueueBuilder` cho queue topology. Một cấu hình minh họa các loại:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StorageModelsConfig {
    @Bean
    public Declarables storageTopology() {
        DirectExchange exchange =
            new DirectExchange("lab.storage.x", true, false);
        Queue classic = QueueBuilder
            .durable("lab.jobs.classic.q")
            .withArgument("x-queue-type", "classic")
            .build();
        Queue quorum = QueueBuilder
            .durable("lab.jobs.quorum.q")
            .quorum()
            .build();
        Queue stream = QueueBuilder
            .durable("lab.audit.events.stream")
            .stream()
            .withArgument("x-max-age", "1D")
            .withArgument("x-max-length-bytes", 100_000_000L)
            .build();

        return new Declarables(
            exchange, classic, quorum, stream,
            BindingBuilder.bind(classic).to(exchange)
                .with("jobs.classic"),
            BindingBuilder.bind(quorum).to(exchange)
                .with("jobs.quorum"),
            BindingBuilder.bind(stream).to(exchange)
                .with("events.stream")
        );
    }
}
```

**Phiên bản thư viện lưu ý:** API `QueueBuilder.stream()` và các thành phần stream đòi hỏi Spring AMQP phiên bản hỗ trợ. Nếu dự án chưa hỗ trợ method tiện ích này, có thể khai báo trực tiếp `x-queue-type=stream` qua arguments thay vì giả định một API mới đã tồn tại. Tránh trộn quyền quản lý topology của ứng dụng với công cụ hạ tầng nếu tổ chức muốn quản lý tập trung.

Với classic/quorum, listener có thể dùng `@RabbitListener(queues="lab.jobs.quorum.q")` và `RabbitTemplate` publish theo routing key đã bind. **Spring AMQP stream integration** có container/template dành cho streams; không nên giả định listener queue truyền thống với manual ack có cùng cách hoạt động trên stream. Phải chọn container/consumer protocol đúng mục tiêu và kiểm tra hỗ trợ của phiên bản framework.

### Đưa queue type vào cấu hình deployment

Không nên đổi `x-queue-type` của một queue đã có dữ liệu mà không có kế hoạch di chuyển. Kiểu lưu trữ là một quyết định topology, không phải tham số message có thể đổi trong `RabbitTemplate.convertAndSend`.

Nếu dùng Spring Boot, hãy cấu hình rõ vhost, credentials, TLS và publisher confirms; message converter/schema có vai trò độc lập. Spring AMQP `AcknowledgeMode.AUTO` có nghĩa container thường ack sau khi listener xử lý thành công, **không phải** AMQP `autoAck=true` ngay khi broker giao message.

## 10. Bài thực hành: cùng một event, ba kết quả khác nhau

### 10.1. Chuẩn bị môi trường

Sử dụng RabbitMQ **lab riêng** có Management UI và vhost tài khoản được phép cấu hình/publish/consume. Với lab local, Management UI thường ở `http://localhost:15672`, còn AMQP client thường dùng port `5672`; stream-native protocol có listener/port riêng khi được bật.

Tạo ba tài nguyên khác tên theo phần 8. Nếu Management UI cho chọn **Type**, chọn `classic`, `quorum`, `stream` tương ứng; với stream, đặt retention có giới hạn. Một số phiên bản hoặc chính sách của broker có thể hạn chế những lựa chọn này; khi đó dùng Java API hoặc môi trường lab hỗ trợ thay vì cố ép đổi loại queue đang có.

**Tuyệt đối không thực hiện purge, delete, restart hoặc failover thử nghiệm trên broker production/cluster dùng chung.**

### 10.2. Thử nghiệm A — classic queue

1. Publish 3 message khác `eventId` với routing key `jobs.classic` vào `lab.storage.x`.
2. Xem số `Ready` ở `lab.jobs.classic.q`. Nếu không có consumer, dự kiến tăng 3.
3. Chạy consumer manual ack hoặc **Get messages** có chế độ Ack trên UI lab.
4. Sau khi ba message được ack thành công, `Ready` về 0 nếu không có message khác.
5. Tạo consumer mới: không thể đọc lại ba message đã ack bằng thao tác subscribe thông thường.

**Giải thích:** dữ liệu đã xử lý không còn là record lịch sử của queue, nên muốn replay phải có nơi lưu sự kiện khác (stream, DB, object storage...).

### 10.3. Thử nghiệm B — quorum queue

1. Publish 3 message với routing key `jobs.quorum`.
2. Consumer manual ack và quan sát `Ready`/`Unacked` giảm khi hoàn tất; kết quả cuối cùng cũng không replay được message đã ack như stream.
3. Quan sát **queue type = quorum**, leader và danh sách replica/thành viên nếu Management UI của phiên bản lab cung cấp.
4. Nếu có **cluster lab từ ba node** với queue thực sự được nhân bản trên ba thành viên, có thể kiểm thử **một** node mất kết nối theo kịch bản được phê duyệt và xác minh còn quorum. Ghi nhận giai đoạn leader election và khả năng publish/consume tiếp tục.
5. Không suy từ thí nghiệm trên **một node** rằng quorum queue đã chịu lỗi được một node.

**Giải thích:** điểm mạnh của quorum là **durable replicated work queue**, không phải khả năng lưu vết sự kiện đã ack để truy vấn lịch sử.

### 10.4. Thử nghiệm C — stream và replay

1. Publish 3 record với routing key `events.stream` vào `lab.audit.events.stream`.
2. Mở stream consumer chọn offset `first` để đọc cả ba record; ghi nhận `x-stream-offset` hoặc offset do client cung cấp.
3. Đóng consumer này, rồi mở một consumer mới cũng bắt đầu từ `first`.
4. Nếu dữ liệu vẫn còn trong retention, consumer thứ hai có thể **đọc lại cùng ba record** dù consumer thứ nhất đã đọc xong.
5. Đặt retention ngắn trong **lab riêng** rồi quan sát khi record cũ bị loại theo chính sách. Không suy từ việc consumer đọc xong mà record đã bị xóa.

**Giải thích:** stream phục vụ nhiều người đọc và replay; cần quan sát retention/disk vì record được giữ độc lập với việc đọc.

### 10.5. Bảng ghi kết quả

| Phép kiểm | Classic | Quorum | Stream |
|---|---|---|---|
| Publish vào tài nguyên mới, có message | Có | Có | Có |
| Sau khi worker đã hoàn tất | Message được ack và loại khỏi queue | Message được ack và loại khỏi queue | Reader tiến offset; record chưa bị xóa |
| Reader mới có thể đọc lại bản đã xử lý | Không | Không | Có, nếu retention còn |
| Tự có khả năng chịu lỗi node trên broker 1 node | Không | Không | Không |
| Có thể phân tích HA khi có đủ replica/node | Classic không có mirrored queue kiểu cũ | Có, dựa trên majority | Có, tùy thiết kế replication và leader |
| Tài nguyên lưu trữ sau khi đã đọc hết | Giảm theo message ack/cleanup | Giảm theo message ack/cleanup và vận hành log nội bộ | Vẫn giữ log theo retention |

## 11. Các tình huống lỗi cần thiết kế trước

| Sự cố | Classic | Quorum | Stream |
|---|---|---|---|
| Broker restart có lưu dữ liệu | Durable queue + persistent message có thể phục hồi | Dữ liệu phục hồi theo semantics quorum và trạng thái replica | Record được giữ theo lưu trữ stream và retention |
| Node đang giữ queue bị mất | Queue có thể không sẵn sàng | Có thể phục hồi nếu còn quorum | Tùy leader/replica và điều kiện cluster |
| Consumer xử lý thành công nhưng ack mất | Có thể redelivery | Có thể redelivery và chịu delivery limit | Reader có thể đọc lại từ checkpoint/offset cũ |
| Publisher confirm bị mất | Retry có thể tạo message trùng | Retry có thể tạo message trùng | Retry có thể tạo record trùng, trừ cơ chế dedup được sử dụng đúng |
| Consumer quá chậm | Ready/unacked tăng | Ready/unacked tăng, replication/limits ảnh hưởng | Lag tăng; retention có thể khiến reader mất vùng offset cũ |
| Message bị lỗi vĩnh viễn | Cần nack/DLX/DLQ và chiến lược retry | Cần DLX/delivery-limit và retry rõ ràng | Cần xử lý lỗi record, skip/side output/dead-letter ở cấp ứng dụng hoặc cơ chế tích hợp phù hợp |
| Đĩa gần đầy | Có thể kích hoạt resource alarm | Replica ghi dữ liệu chịu áp lực đĩa/mạng | Segment retention và replica chiếm dung lượng; cần cảnh báo |

**Không đồng nhất độ bền với không có bản trùng.** Dù queue replicated hoặc stream persistent, các thời điểm mất confirm và mất ack/checkpoint vẫn có thể tạo tình huống ứng dụng không biết kết quả cuối cùng. `eventId`, unique constraint, transactional outbox/inbox và phương án replay/retry an toàn vẫn là những kỹ thuật quan trọng.

## 12. Sizing, backpressure và bảo mật

### 12.1. Chọn kích thước theo workload thay vì theo nhãn “nhanh”

Một ước lượng thô cho lưu trữ stream có thể dùng:

\[
\text{bytes logic} \approx
\text{events/giây} \times \text{bytes/event} \times \text{số giây retention}.
\]

Nếu stream được nhân bản nhiều replica, tổng dung lượng vật lý có thể cao hơn nhiều lần, cộng overhead index, segment và cơ chế broker. Đo thực tế mới cho biết con số cần cấp phát.

Với classic/quorum queue, tốc độ tăng backlog phụ thuộc:

\[
\Delta \text{backlog}
\approx \text{publish rate} - \text{successful processing rate}.
\]

Khi publisher nhanh hơn consumer đủ lâu, queue có thể tích tụ message, tiêu thụ disk và gây áp lực bộ nhớ/đĩa. Cần theo dõi `Ready`, `Unacked`, prefetch, số consumer, độ trễ xử lý, publisher confirm latency và giới hạn queue.

### 12.2. Cơ chế bảo vệ

- **Classic:** cân nhắc `x-message-ttl`, `x-max-length`, overflow policy, DLX, prefetch và consumer concurrency.
- **Quorum:** thêm chi phí Raft replication, quorum health, delivery limit, dead lettering và cấu hình giới hạn phù hợp với hỗ trợ của phiên bản.
- **Stream:** quản lý retention `x-max-age`/`x-max-length-bytes`, disk/segment, số replica, số producer/consumer, lag và tần suất replay.

Không ép mọi loại tài nguyên dùng chung một tập tham số: per-message TTL, priority, ack và dead-letter của queue không tương đương offset/retention của stream.

### 12.3. Bảo mật và vận hành cụm

Tài khoản ứng dụng chỉ nên được cấp quyền `configure`/`write`/`read` cần thiết trên đúng vhost; tách quyền khai báo topology khỏi quyền publish/consume nếu quy trình tổ chức yêu cầu. Dùng TLS cho AMQP hoặc Stream Protocol, quản lý password/certificates qua secrets, tránh ghi nội dung nghiệp vụ nhạy cảm ra log.

Trong cluster, quan sát tình trạng **leader, replicas, quorum, disk free, memory alarms, connection churn** và network partitions. Nhiều node RabbitMQ không có nghĩa mọi queue tự động được sao chép; xem đúng queue type và số replica của **từng tài nguyên**.

## 13. Hướng dẫn lựa chọn và chuyển đổi mô hình

### 13.1. Chọn theo yêu cầu nghiệp vụ

```mermaid
flowchart TD
    A["Workload cần RabbitMQ"] --> R{"Phải đọc lại lịch sử<br/>sau khi consumer đã xử lý?"}
    R -->|Có| S["Xem xét Stream<br/>offset + retention + replay"]
    R -->|Không| H{"Phải chịu lỗi một node<br/>và có đủ replica/quorum?"}
    H -->|Có| Q["Xem xét Quorum queue<br/>durable + replicated work queue"]
    H -->|Không| C["Xem xét Classic queue<br/>work queue đơn giản/feature phù hợp"]
    S --> O["Kiểm chứng bằng benchmark và failure tests"]
    Q --> O
    C --> O
```

Một số ví dụ:

| Workload | Lựa chọn ban đầu | Cần xem thêm |
|---|---|---|
| Gửi email thông báo có thể tạo lại | Classic queue | Durable/persistent có cần không, retry/DLQ, consumer concurrency |
| Xử lý lệnh thanh toán quan trọng | Quorum queue | 3+ node hợp lý, quorum availability, idempotency, confirms, outbox |
| Audit trail phải đọc lại được | Stream | Retention, backup, quyền truy cập, replay và offset storage |
| Phân tích sự kiện với nhiều nhóm consumer | Stream | Stream protocol, partitioning, throughput, consumer lag |
| Queue reply tạm thời gắn với connection | Classic queue | Exclusive/auto-delete và lifecycle |
| Công việc cần message priority thực sự | Classic queue (nếu phù hợp) | Priority behavior, fairness và giới hạn của loại queue |

Không có một loại duy nhất tối ưu cho mọi hệ thống. Trong một module RabbitMQ thực tế, **có thể dùng đồng thời cả ba**: quorum cho command quan trọng, classic cho task tạm và stream cho lịch sử sự kiện.

### 13.2. Migration không phải đổi một argument

Nếu queue `orders.jobs.q` đã tồn tại với type `classic`, thay `x-queue-type` thành `quorum` trong Java/Spring rồi khai báo lại **không tự di chuyển message**. Thay đổi loại queue có thể tạo `PRECONDITION_FAILED`; cách chuyển cần được thiết kế như một quá trình migration:

1. Xác định message tồn đọng, consumer, binding và chiến lược cutover.
2. Tạo **tài nguyên mới với tên mới** và đúng queue type/retention/replication.
3. Triển khai consumer tương thích với kiểu lưu trữ mới và payload/schema.
4. Chuyển luồng publisher hoặc thêm binding theo kế hoạch; nếu có dual-write/bridge, phải kiểm soát message trùng và thứ tự.
5. Đối soát backlog, message missing/duplicate và error rate, rồi mới ngừng dùng tài nguyên cũ.
6. Chỉ xóa queue/stream cũ sau khi đã thỏa chính sách lưu trữ và phục hồi.

**Chuyển từ queue sang stream** còn là thay đổi semantics của consumer: từ ack/xóa message sang offset/replay và retention. Không nên sửa mỗi thuộc tính `x-queue-type` rồi giữ nguyên toàn bộ logic manual ack.

## 14. Tự đánh giá và tổng kết

### Câu hỏi kiểm tra

1. Tại sao durable classic queue có thể sống sót qua restart nhưng vẫn không tự chịu được việc node giữ queue bị mất hoàn toàn?
2. Với quorum queue có 3 replica, mất 1 replica có thể tiếp tục hoạt động không? Còn khi chỉ còn 1 replica?
3. Consumer stream đọc xong record offset 120 có làm record đó biến mất không?
4. Tại sao hai consumer đọc một queue khác với hai nhóm consumer đọc cùng một stream?
5. `deliveryMode=1` có biến quorum queue thành bộ nhớ tạm RAM-only không?
6. Muốn chuyển queue đang có từ classic sang quorum, có thể chỉ đổi argument và deploy lại không?
7. Tại sao publisher confirms và idempotency vẫn cần thiết ngay cả khi dữ liệu được nhân bản?

**Đáp án ngắn:**

1. Durability hỗ trợ phục hồi khi dữ liệu lưu trữ còn; classic queue không có replication quorum tự động.
2. Có thể tiếp tục khi còn 2/3 replica khỏe và giao tiếp được; chỉ 1/3 thì mất majority.
3. Không. Record được giữ tới khi retention loại, nên có thể replay.
4. Queue chia nhau delivery và ack xóa công việc; stream reader có offset độc lập, đọc không xóa record.
5. Không. Quorum queue lưu bền theo cơ chế của loại queue.
6. Không. Cần migration có kiểm soát, tài nguyên mới và kế hoạch cutover.
7. Confirm/ack có thể thất lạc khi mất kết nối; ứng dụng có thể retry và tạo bản trùng, nên cần `eventId` và xử lý idempotent.

**Kết luận:** **Classic queue** là hàng đợi công việc truyền thống; **quorum queue** giữ semantics hàng đợi nhưng bổ sung replication/consensus để chịu lỗi node khi còn majority; **stream** là log append-only cho nhiều người đọc và replay theo offset với retention. Lựa chọn đúng bắt đầu từ câu hỏi *sự kiện cần được xử lý một lần rồi rời queue, cần HA của hàng đợi, hay cần giữ lịch sử để đọc lại?* Sau đó mới điều chỉnh durable/persistence, publisher confirms, consumer acknowledgements, retry/DLQ, backpressure, TLS, sizing và vận hành cluster cho phù hợp.
