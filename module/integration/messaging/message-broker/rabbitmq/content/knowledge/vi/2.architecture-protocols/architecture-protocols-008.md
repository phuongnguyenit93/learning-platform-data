# Đường đi của thông điệp khi queue nằm trên node khác

Trong một cụm RabbitMQ, ứng dụng có thể kết nối đến **node A**, trong khi queue cần ghi dữ liệu lại có **leader trên node B**. Consumer thậm chí có thể kết nối đến **node C**. Message vẫn được gửi và nhận vì các node trong cùng cluster phối hợp định tuyến và chuyển dữ liệu nội bộ.

Đây là một đặc điểm quan trọng của kiến trúc RabbitMQ: **node nhận kết nối AMQP không nhất thiết là node quản lý queue**. Hiểu đường đi này giúp thiết kế publisher, consumer, chính sách xác nhận, khả năng chịu lỗi và hiệu năng đúng với thực tế.

> **Phạm vi:** Bài học nói về các node thuộc **cùng một RabbitMQ cluster**, chủ yếu theo mô hình AMQP 0-9-1 thông dụng trong Java và Spring AMQP. Chuyển message giữa **hai cluster độc lập** là bài toán khác, có thể cần Federation, Shovel hoặc ứng dụng trung gian.

## 1. Ba vai trò cần phân biệt trong cluster

Giả sử cluster gồm ba node:

- **Node A – publisher connection node:** publisher mở TCP/AMQP connection đến A và gửi `basic.publish` qua channel trên A.
- **Node B – queue leader/hosting node:** queue `jobs.resize` có leader ở B; B điều phối thao tác trên queue theo loại queue tương ứng.
- **Node C – consumer connection node:** consumer mở connection đến C và đăng ký đọc `jobs.resize` dù leader của queue vẫn ở B.

Một node có thể kiêm nhiều vai trò. Các node trong cùng cluster chia sẻ **metadata topology** như exchange, queue và binding; điều đó **không có nghĩa mọi node đều chứa bản sao của tất cả message**.

| Khái niệm | Vai trò | Điều dễ nhầm |
| --- | --- | --- |
| Client connection node | Điểm kết thúc kết nối AMQP/TCP của publisher hoặc consumer | Kết nối vào A **không** làm mọi queue nằm trên A |
| Exchange | Áp dụng loại exchange, routing key và binding để chọn queue đích | Exchange **không phải nơi lưu backlog** như queue |
| Queue leader/hosting node | Điều phối tiếp nhận, lưu trữ và phân phối message của queue | Queue có leader B vẫn có thể được ứng dụng kết nối qua A/C truy cập |
| Queue replica/follower | Đối với quorum queue, giữ bản sao và tham gia đồng thuận | Replica không giống consumer nghiệp vụ nhận bản sao event |
| Consumer connection node | Giữ connection và channel của consumer | Consumer ở C không phải mở connection trực tiếp đến B |

**Mô hình tối giản, giả sử chỉ có một queue đích:**

```mermaid
flowchart LR
    P[Publisher] -->|AMQP basic.publish| A["Node A<br/>Publisher connection<br/>Exchange routing"]
    A -->|Chuyển message nội bộ cluster| B["Node B<br/>Queue leader<br/>jobs.resize"]
    B -->|Chuyển delivery nội bộ cluster| C["Node C<br/>Consumer connection"]
    C -->|AMQP basic.deliver| U[Consumer]
    U -.->|basic.ack| C
    C -.->|Chuyển acknowledgement nội bộ| B
```

Tuyến dữ liệu phổ biến ở ví dụ này là **publisher → A → B → C → consumer**. Các mũi tên giữa node là trao đổi nội bộ RabbitMQ cluster: publisher không tự tìm IP của leader B rồi mở thêm AMQP connection.

## 2. Đường đi từ publisher đến queue trên node khác

### Bước 1 – Publisher mở connection và channel trên node A

Ứng dụng Java hoặc Spring AMQP tạo connection đến địa chỉ RabbitMQ được cấu hình, ví dụ A hoặc load balancer phía trước cluster. Một connection có thể mang nhiều AMQP channel.

Publisher gửi lệnh minh họa:

```text
basic.publish(
    exchange    = "jobs.events",
    routing_key = "image.resize",
    body        = {"jobId":"job-42","objectKey":"images/a.jpg"}
)
```

Lệnh publish **không chỉ định node B**. Publisher biết exchange, routing key và payload; cụm RabbitMQ chịu trách nhiệm tìm queue đích.

### Bước 2 – Node A xử lý exchange và binding

Node A xử lý thao tác publish đối với exchange `jobs.events` theo định nghĩa topology của cluster:

- **Direct exchange:** routing key phải khớp binding key.
- **Topic exchange:** `*` khớp một từ, `#` khớp không hoặc nhiều từ phân cách bằng dấu chấm.
- **Fanout exchange:** định tuyến đến các queue được bind, không dựa trên routing key.

Ví dụ, binding `jobs.events --(image.resize)--> jobs.resize` khiến message được định tuyến đến queue `jobs.resize`.

Nếu exchange route tới **nhiều queue**, RabbitMQ đưa thông điệp đến **từng queue đích**; các queue có thể có leader trên những node khác nhau. Đừng nhầm một exchange gửi tới ba queue với ba consumer cùng đọc một queue: trường hợp đầu mỗi queue có bản sao message riêng, trường hợp sau các consumer chia nhau delivery.

Nếu **không có queue khớp**, message có thể không được lưu ở đâu cả. Khi `mandatory=false`, publisher confirm vẫn có thể xác nhận broker xử lý publish dù không định tuyến được. Với `mandatory=true`, ứng dụng cần xử lý **basic.return** (returned-message callback) để biết trường hợp unroutable; publisher confirm và returned message trả lời **hai câu hỏi khác nhau**.

### Bước 3 – Message được chuyển từ node A đến node B

Node A dùng cơ chế giao tiếp nội bộ của cluster để chuyển message đến thành phần điều phối queue trên B. Broker tự làm việc này; ứng dụng không cần viết HTTP request hoặc mở AMQP connection đến B.

Đường đi phụ thuộc vào **loại queue**:

| Loại queue | Điều xảy ra tại node B | Ý nghĩa |
| --- | --- | --- |
| **Classic queue** | Queue được lưu và xử lý trên node host; message không mặc nhiên được nhân bản tới mọi node | Node host lỗi có thể khiến queue không khả dụng cho đến khi khôi phục phù hợp |
| **Quorum queue** | Leader tiếp nhận và điều phối ghi message vào replicated log; follower tham gia đồng thuận Raft | Có thể chịu lỗi một số replica nếu vẫn có **đa số** và bầu được leader |
| **Stream** | Leader của stream tiếp nhận bản ghi theo mô hình log và retention riêng | Hỗ trợ lưu và đọc lại, nhưng cách tiêu thụ khác queue công việc thông thường |

Với **classic queue**, “node B giữ queue” thường có nghĩa dữ liệu queue gắn với B. Với **quorum queue**, chính xác hơn là “**B đang là leader**”; message còn được nhân bản ở các member khác theo cấu hình.

### Bước 4 – Queue chấp nhận message theo loại queue

Queue xử lý message theo tài nguyên, chế độ persistence, durability và chính sách tương ứng. Với quorum queue, leader phải tiến hành replication và commit theo Raft trước khi có thể xác nhận message đáp ứng mức bảo đảm của quorum queue. Với classic queue, chính sách lưu trữ, durability và thuộc tính persistent của message ảnh hưởng đến mức bảo đảm lưu bền vững.

**Không nên suy luận “message đi qua A thì đã được ghi bền vững ở A”.** A là node nhận lệnh; queue và cơ chế bảo đảm của nó mới quyết định khi nào message được coi là được tiếp nhận.

## 3. Publisher confirm quay về bằng đường nào?

Nếu publisher bật **publisher confirms**, broker có thể gửi `basic.ack` hoặc `basic.nack` dành cho **publish sequence number** trên **channel của publisher**.

Khi queue leader ở B, publisher confirm vẫn quay về **connection gốc trên A**. Publisher không cần hỏi trực tiếp B, tạo consumer hay polling để nhận confirm.

Đối với message route tới một hoặc nhiều queue, thời điểm broker phát confirm phụ thuộc loại queue và mức tiếp nhận/lưu trữ cần thiết tại các queue đích. Khi publish tới nhiều queue, broker phải xét việc tiếp nhận ở các queue đích trước khi xác nhận theo hợp đồng publisher confirm.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Node A (connection + exchange)
    participant B as Node B (queue leader)
    participant C as Node C (consumer connection)
    participant U as Consumer
    P->>A: basic.publish(exchange, routingKey, body)
    A->>A: Route theo binding
    A->>B: Chuyển message vào queue ở B
    B-->>A: Thông báo kết quả tiếp nhận
    A-->>P: Publisher confirm (basic.ack / basic.nack)
    U->>C: basic.consume(queue)
    C->>B: Đăng ký consumer qua cluster
    B-->>C: Chuyển delivery
    C-->>U: basic.deliver
    U->>C: Consumer basic.ack sau khi xử lý
    C-->>B: Chuyển acknowledgement đến queue
```

**Hai loại `basic.ack` không tương đương:**

1. **Publisher confirm:** broker xác nhận **việc publish** trên channel của publisher. Nó không có nghĩa consumer đã xử lý xong nghiệp vụ.
2. **Consumer acknowledgement:** consumer xác nhận **một delivery** trên channel của consumer. Delivery tag thuộc channel nhận và không được mang sang channel khác.

Kể cả khi cả hai cơ chế đều bật, ứng dụng vẫn có thể gặp **message trùng**: publisher gửi lại khi không nhận được confirm, hoặc consumer ghi DB xong nhưng mất kết nối trước khi ack. Nghiệp vụ quan trọng phải có **idempotency**.

## 4. Consumer kết nối C có đọc được queue ở B không?

**Có, miễn C và B thuộc cùng cluster, queue khả dụng và client có quyền.** Khi consumer gửi `basic.consume` trên channel ở C:

1. C xác định queue qua metadata và cơ chế nội bộ của cluster.
2. RabbitMQ phối hợp đăng ký consumer với queue do leader/host ở B điều phối.
3. Khi có message đủ điều kiện phân phối và consumer còn credit/prefetch, delivery đi từ B qua giao tiếp nội bộ đến C.
4. C phát delivery trên channel AMQP của consumer, rồi consumer xử lý payload.
5. Consumer ack/nack/reject qua **channel đang nhận** ở C; broker chuyển hiệu lực acknowledgement đến queue ở B.

Do đó, có thể phát sinh **hai chặng inter-node riêng**: A → B khi publish và B → C khi consume, chưa tính replication của quorum queue. Những chặng này dùng băng thông và thêm độ trễ nội bộ.

### Prefetch tác động như thế nào?

Ví dụ `prefetch=20`: RabbitMQ giới hạn số delivery chưa ack được cấp cho consumer theo phạm vi áp dụng của cấu hình AMQP/RabbitMQ. Nếu consumer ở C xử lý chậm, message chưa ack chiếm hạn mức; queue ở B không liên tục đẩy message vô giới hạn tới consumer đó.

Prefetch cần cân đối giữa thông lượng, lượng công việc đang xử lý dở và công bằng phân phối. Đây không phải giới hạn tổng độ dài queue hoặc tốc độ publisher.

### Khi consumer bị ngắt kết nối

Nếu consumer ở C mất channel hoặc connection trước khi ack, delivery chưa ack có thể được **requeue và redeliver** theo hành vi queue và chính sách. Consumer khác, có thể kết nối tại node khác, có khả năng nhận lại message. Cần idempotency và tránh retry vô hạn với message lỗi vĩnh viễn.

Trong Spring AMQP, khi listener container chạy `AcknowledgeMode.AUTO`, container thường ack khi phương thức listener hoàn thành bình thường; khi listener lỗi, hành vi reject, requeue và retry phụ thuộc cấu hình. `AUTO` **không** có nghĩa broker ack ngay khi phát message.

## 5. Với quorum queue, dữ liệu còn đi đến những node nào?

Giả sử queue `jobs.resize` là **quorum queue có ba member** trên A, B, C, với **leader hiện tại ở B**. Publisher kết nối A, consumer kết nối C. Như vậy, A và C đồng thời là điểm nhận kết nối **và** là follower của quorum queue.

```mermaid
flowchart TD
    P[Publisher] -->|AMQP| A["Node A<br/>Publisher ingress + follower"]
    A -->|Publish liên node| B["Node B<br/>Quorum queue leader"]
    B <-->|Raft replication| A
    B <-->|Raft replication| C["Node C<br/>Consumer ingress + follower"]
    B -->|Delivery qua cluster| C
    C -->|AMQP| U[Consumer]
```

Có **hai luồng nội bộ khác mục đích**:

- **Routing/delivery:** chuyển message đến leader để publish, rồi chuyển delivery đến node đang giữ connection consumer.
- **Raft replication:** leader B trao đổi bản ghi log với follower A/C để đạt sự đồng thuận. Đây là dữ liệu nội bộ đảm bảo độ bền, không phải ba consumer nghiệp vụ nhận cùng một sự kiện.

Với ba member A, B, C, **đa số là hai**. Đối với thao tác cần cam kết theo quorum, leader cần sự chấp nhận của đa số member theo giao thức. Nếu B lỗi nhưng A và C vẫn giao tiếp được, các member còn lại có thể bầu leader mới; các client kết nối đến B sẽ cần kết nối lại, còn client tại A/C có thể tiếp tục sau giai đoạn bầu leader và phục hồi.

Nếu chỉ còn **một trong ba member** khả dụng, quorum không còn đa số để cam kết thao tác mới. Có “bản sao message” trên node sống không đủ để suy ra queue có thể tiếp tục phục vụ bình thường.

Không áp dụng mô tả Raft này cho **classic queue**; cũng không nên giả định stream hoạt động hệt quorum queue. Mỗi loại có cơ chế ghi, replication, retention và tiêu thụ khác nhau.

## 6. Nếu node A, B hoặc C gặp sự cố?

| Sự cố | Điều gì có thể xảy ra? | Ứng dụng cần làm gì? |
| --- | --- | --- |
| **A ngừng hoạt động**, publisher kết nối A | TCP/AMQP connection mất; publish chưa nhận confirm trở nên **không rõ đã được broker nhận hay chưa** | Reconnect đến node khác, retry có kiểm soát, dùng `eventId` và idempotency |
| **B ngừng hoạt động**, queue là **classic queue** do B host | Queue có thể không khả dụng; node A/C còn sống không tự tạo bản sao dữ liệu ở B | Khôi phục node, đánh giá RPO/RTO; cân nhắc quorum queue nếu cần replication |
| **B ngừng hoạt động**, queue là **quorum queue** và vẫn còn đa số | Có thể bầu leader mới; có độ trễ gián đoạn chuyển leader | Retry và reconnect khi cần, quan sát leader, quorum, thời gian confirm |
| **Quorum không còn đa số** | Không thể giả định các thao tác ghi mới tiếp tục thành công | Khôi phục đủ member; không ép ghi thiếu đồng thuận |
| **C ngừng hoạt động**, consumer kết nối C | Consumer mất connection; delivery chưa ack có thể được giao lại | Reconnect, idempotency, theo dõi unacked và redelivery |
| **Mạng liên node gián đoạn** | Routing, delivery hoặc quorum replication có thể tắc; một phần cluster không sẵn sàng | Giám sát network partition, chuẩn bị phương án phục hồi phù hợp loại queue |
| **Một queue đích lỗi khi routing tới nhiều queue** | Publish confirm có thể bị trì hoãn hoặc báo lỗi tùy ngữ cảnh | Không suy diễn confirm là mọi consumer downstream đã thành công |

**Điểm cần nhớ:** vẫn kết nối TCP được tới A **không chứng minh queue ở B đang khả dụng**. Health check chỉ kiểm tra cổng AMQP của A có thể báo “healthy” khi leader hoặc quorum gặp sự cố. Cần kiểm tra các queue và luồng nghiệp vụ quan trọng, không chỉ trạng thái node ingress.

### Publisher confirm bị mất có nghĩa gì?

Giả sử queue ở B đã chấp nhận message nhưng A mất connection trước khi publisher nhận confirm. Ứng dụng **không thể biết chắc** message thành công hay thất bại chỉ dựa trên timeout. Gửi lại giảm nguy cơ mất sự kiện nhưng có thể sinh message trùng. Nên gắn `eventId` ổn định, kết hợp outbox khi có transaction nguồn và xử lý trùng tại consumer hoặc kho dữ liệu nghiệp vụ.

### Dead-letter có thể đi qua một node khác nữa

Nếu queue ở B dead-letter một message và dead-letter exchange định tuyến tới `jobs.resize.dlq` có leader ở A, message lại đi **B → A** trong cluster. DLX là cơ chế định tuyến tiếp, không phải bộ nhớ lỗi mặc định nằm cùng node B.

Với workload quan trọng, cần xem cấu hình và mức bảo đảm của **dead-lettering**, vì không phải cách cấu hình nào cũng bảo đảm chuyển tiếp giống nhau. Retry với TTL/DLX phải giới hạn số lần, nếu không có thể tạo vòng lặp nóng và tăng tải liên node.

## 7. Tác động hiệu năng khi queue không nằm trên node kết nối

Đặt leader ở B trong khi phần lớn publisher kết nối A và consumer kết nối C làm tăng traffic nội bộ. Đường đi gồm các chặng:

```text
Publisher --(client TCP)--> A --(cluster)--> B
                                          |
                          [Queue / persistence / leader]
                                          |
Consumer <--(client TCP)-- C <--(cluster)--+

Với quorum queue: B còn trao đổi replication với các follower.
```

Một message có thể được truyền qua mạng nhiều lần trước khi consumer xử lý. Thông lượng cuối cùng chịu giới hạn của CPU, RAM, đĩa, băng thông, độ trễ mạng giữa node, kích thước payload, số queue và khả năng xử lý của consumer.

**Những tình huống gây áp lực thêm:**

- **Payload lớn:** truyền liên node và replication tiêu tốn băng thông; nên đưa nội dung lớn vào object storage và chỉ gửi tham chiếu trong message.
- **Rất nhiều queue:** số thực thể cần điều phối, leader và tài nguyên quản lý tăng; chọn topology hợp lý và đo tải.
- **Publisher tập trung vào A, leader tập trung vào B:** node ingress có thể trở thành điểm dồn traffic, còn node leader chịu tải ghi.
- **Consumer kết nối khác leader:** mỗi delivery và acknowledgement có thể phát sinh trao đổi liên node.
- **Quorum replication:** thêm độ bền và chịu lỗi, nhưng sử dụng thêm mạng, đĩa, CPU và có thể làm tăng độ trễ confirm.

### Có nên buộc client kết nối thẳng vào queue leader?

**Không cần để hệ thống hoạt động đúng.** Lợi ích của cluster là client có thể kết nối đến node sẵn sàng, broker định tuyến tiếp đến queue đích.

Với workload đòi hỏi hiệu năng, có thể cân nhắc **vị trí leader**, phân bố connection, chính sách queue placement và mạng nội bộ. Tuy nhiên:

1. Leader của quorum queue có thể thay đổi sau failover.
2. Một publisher có thể gửi đến nhiều queue có leader tại nhiều node.
3. Ghim client vào leader hiện tại làm code ứng dụng phức tạp và dễ lỗi khi topology đổi.
4. Cần đo hiệu năng bằng workload thật, không mặc định queue local luôn tối ưu.

Các node trong một cluster nên có mạng nội bộ ổn định, độ trễ thấp và đủ băng thông. **Kéo dài một cluster qua WAN hoặc những vùng mạng có độ trễ cao** cần đánh giá kỹ; nếu hệ thống ở xa nhau, nhiều cluster kết nối qua cơ chế tích hợp phù hợp thường đáng cân nhắc hơn.

## 8. Thực hành với Java và Spring AMQP

Mục tiêu minh họa: publisher kết nối **node A**, quorum queue `jobs.resize` hiện có leader **node B**, consumer kết nối **node C**. Ứng dụng chỉ khai báo exchange, routing key và queue; broker đảm nhiệm chuyển tiếp nội bộ.

### 8.1. Khai báo exchange, quorum queue và binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("jobs.events", true, false);
    }

    @Bean
    Queue resizeQueue() {
        return QueueBuilder.durable("jobs.resize").quorum().build();
    }

    @Bean
    Binding resizeBinding(Queue resizeQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(resizeQueue)
                .to(jobsExchange)
                .with("image.resize");
    }
}
```

Khai báo `quorum()` xác định **loại queue**, **không chỉ định leader phải ở B**. Leader và replica placement phụ thuộc cấu hình broker, member và trạng thái cluster. Nếu queue đã tồn tại với loại khác, khai báo lại không tự chuyển kiểu queue và có thể bị broker từ chối vì thuộc tính không tương thích.

### 8.2. Publisher chỉ cần biết exchange và routing key

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

record ResizeRequested(String eventId, String objectKey) {}

@Component
public class ResizePublisher {
    private final RabbitTemplate template;

    public ResizePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(ResizeRequested event) {
        CorrelationData correlation = new CorrelationData(event.eventId());
        template.convertAndSend(
                "jobs.events", "image.resize", event, correlation);
    }
}
```

Ví dụ cấu hình phía publisher:

```yaml
spring:
  rabbitmq:
    host: node-a.internal
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đoạn mã chỉ **gửi message**; hệ thống thực cần xử lý kết quả publisher confirm và returned message bằng callback/future, retry có giới hạn, theo dõi publish chưa rõ kết quả và gắn với outbox khi cần bảo đảm không bỏ sót sự kiện từ transaction DB. `CorrelationData` không tự đảm bảo publisher đã nhận confirm.

Trong ứng dụng chạy thực tế, cần cấu hình message converter/schema phù hợp, ví dụ JSON converter tương thích cả publisher và consumer. Đừng giả định record Java tự động được serialize dưới dạng JSON với mọi cấu hình `RabbitTemplate`.

### 8.3. Consumer kết nối node C nhưng nhận queue do B quản lý

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ResizeConsumer {
    private final ImageResizeService service;

    public ResizeConsumer(ImageResizeService service) {
        this.service = service;
    }

    @RabbitListener(queues = "jobs.resize")
    public void onMessage(ResizeRequested event) {
        service.resizeOnce(event.eventId(), event.objectKey());
    }
}
```

```yaml
spring:
  rabbitmq:
    host: node-c.internal
    port: 5672
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

`ImageResizeService` là thành phần nghiệp vụ cần tự cài đặt; `resizeOnce` phải có chống xử lý trùng bền vững, không chỉ kiểm tra biến trong RAM. Ví dụ **không chứa mã tìm leader B**, vì publisher và consumer không cần biết leader hiện ở node nào.

Với production, nên cấu hình nhiều endpoint hoặc load balancer để reconnect khi node đang giữ connection ngừng hoạt động, bảo mật TLS và phân quyền tối thiểu. Chiến lược reconnect và xác nhận cần kiểm tra theo client, phiên bản Spring AMQP và cấu hình broker đang dùng.

### 8.4. Kiểm chứng bằng quan sát cluster

Có thể thử trong một cluster phát triển ba node, với quorum queue có đủ member:

1. Xác nhận A, B, C thuộc cùng cluster bằng công cụ quản trị; kiểm tra loại queue và **leader hiện tại**. Không đoán leader từ node đã kết nối để khai báo queue.
2. Cho publisher kết nối A, consumer kết nối C; phát message có `eventId` duy nhất và xác minh consumer nhận.
3. Quan sát `messages_ready`, `messages_unacknowledged`, publisher confirms, consumer deliveries/acks, thành viên quorum và mạng liên node.
4. Dừng consumer C: publisher vẫn có thể gửi, message tích lại nếu không có consumer khác.
5. Thử sự cố node leader ở môi trường kiểm thử: quan sát failover theo **loại queue**, số member sống và cách reconnect; chú ý redelivery.
6. Thử gián đoạn mạng liên node có kiểm soát; phân biệt “có thể kết nối một node” và “queue thực sự sẵn sàng”.

Lệnh tham khảo khi có quyền quản trị:

```bash
rabbitmqctl cluster_status
rabbitmqctl list_queues -p / name type leader
```

Tùy phiên bản RabbitMQ, các trường liệt kê và cách hiển thị member/leader có thể khác; đối chiếu Management UI hoặc CLI help trên broker đang chạy. Chỉ thử failover/partition ở môi trường kiểm thử, không chủ động ngắt cluster production.

## 9. Quan sát, bảo mật và vận hành khi có traffic liên node

Cần quan sát theo **hai lớp truyền thông** và các lớp dữ liệu/nghiệp vụ:

| Lớp | Chỉ số, câu hỏi cần quan sát |
| --- | --- |
| **Client ↔ node kết nối** | Connection/channel, TLS/authentication, timeout, publisher confirm latency, reconnect, consumer acknowledgement |
| **Node ↔ node nội bộ cluster** | Inter-node latency và bandwidth, network partition, queue leader/member, bầu leader, disk/RAM alarms, flow control |
| **Từng queue** | Publish/deliver/ack rate, `ready`, `unacked`, tuổi message, retry, dead-letter, số consumer và queue availability |
| **Ứng dụng** | Thời gian hoàn thành tác vụ, idempotency hits, job lỗi, độ trễ end-to-end và tỷ lệ hoàn tất theo SLO |

**Confirm latency** đo đoạn publish; **thời gian hoàn thành nghiệp vụ** còn gồm thời gian chờ queue và xử lý của consumer.

Mọi node cluster phải thiết lập giao tiếp nội bộ phù hợp với môi trường, gồm xác thực giữa node (Erlang cookie) và bảo vệ đường truyền liên node theo yêu cầu. Chỉ mở cổng nội bộ cần thiết cho thành viên cluster, kiểm soát truy cập Management UI, quản lý secret và chứng chỉ cẩn thận. Client có thể kết nối TCP tới một node nhưng các queue liên node vẫn tắc nếu mạng cluster bị chia cắt.

Thiết kế giới hạn tải ở producer và consumer: prefetch, concurrency, giới hạn queue length, rate limit và kích thước payload. Nếu message bắt buộc phải xử lý, không tự ý TTL/drop chỉ để giảm backlog; phải dựa trên quy tắc nghiệp vụ. Với lỗi tạm thời, retry có độ trễ và giới hạn; với lỗi không thể khắc phục, cách ly ở dead-letter queue và phát cảnh báo.

## 10. Những hiểu lầm cần tránh

**“Publisher kết nối node A nên message được lưu ở A.”** Không đúng. A có thể chỉ nhận connection rồi chuyển message đến queue leader B. Với quorum queue, các follower khác cũng tham gia lưu dữ liệu.

**“Consumer phải kết nối thẳng node giữ queue.”** Không đúng. Consumer kết nối C trong cùng cluster vẫn subscribe queue có leader B được. Broker tự định tuyến delivery.

**“Quorum queue có ba bản sao nên ba consumer cùng nhận một message.”** Không đúng. Raft replica là replication nội bộ; một message đến một hay nhiều consumer nghiệp vụ phụ thuộc topology và mô hình tiêu thụ.

**“Publisher nhận confirm nghĩa là consumer đã ack.”** Không đúng. Hai xác nhận thuộc hai channel và hai thời điểm khác nhau: publish và xử lý delivery.

**“Bất kỳ node nào còn sống thì toàn bộ queue còn hoạt động.”** Không đúng. Classic queue phụ thuộc node host; quorum queue cần đa số member và leader; mạng liên node cũng quyết định khả dụng.

**“Cluster tự route qua các datacenter hoặc hai cluster riêng.”** Không đúng. Định tuyến liên node trong bài là nội bộ **cùng cluster**. Những cluster độc lập cần cơ chế tích hợp rõ ràng.

## 11. Bài tập kiểm tra hiểu biết

**Bài 1 — Vẽ tuyến message:** Publisher kết nối A, topic exchange route tới queue Q1 có leader B và Q2 có leader C. Consumer Q1 kết nối C. Hãy vẽ các chặng publish và delivery. Q1 và Q2 có nhận hai bản sao message riêng không?

**Bài 2 — Phân biệt xác nhận:** Publisher đã nhận confirm, nhưng consumer chưa nhận được message vì backlog lớn. Có mâu thuẫn không? Consumer mất connection trước khi ack thì điều gì xảy ra?

**Bài 3 — Sự cố leader:** Quorum queue ba member A, B, C; B là leader. B ngừng hoạt động nhưng A và C vẫn kết nối nội bộ. Giải thích khi nào queue có thể hoạt động lại và vì sao chỉ một member sống thì chưa đủ.

**Bài 4 — Hiệu năng:** Producer kết nối A, queue leader B, consumer kết nối C. Payload lớn gấp 100 lần. Những luồng mạng và chỉ số nào cần xem trước khi tăng số consumer?

**Bài 5 — Tính nhất quán:** Consumer ghi DB thành công rồi mất kết nối trước khi ack. Hãy đề xuất cơ chế idempotency dùng `eventId` và transaction để tránh cộng/trừ dữ liệu hai lần khi message được giao lại.

## 12. Kết luận

Khi queue nằm trên node khác, **RabbitMQ cluster tự chuyển message nội bộ** từ node nhận publisher tới queue leader, rồi từ queue tới node kết nối consumer. Publisher và consumer vẫn làm việc qua exchange, routing key, queue và AMQP channel quen thuộc; không cần biết địa chỉ leader hiện thời.

Cần thiết kế kỹ **xác nhận ở từng chặng**, độ bền theo loại queue, replication/quorum, xử lý trùng, mạng liên node, giới hạn tải và khôi phục sau lỗi. Hiểu những phần đó mới đánh giá đúng lợi ích và chi phí của RabbitMQ khi mở rộng từ một broker thành cluster nhiều node.
