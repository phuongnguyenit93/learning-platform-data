# Single Active Consumer và chuyển quyền khi consumer ngừng hoạt động

Khi nhiều instance của một ứng dụng cùng tiêu thụ một hàng đợi RabbitMQ, broker thường phân phối delivery cho nhiều consumer để **chia tải**. Nhưng không phải nghiệp vụ nào cũng thích hợp với cách xử lý song song: một số tác vụ cần giảm tranh chấp trạng thái, giữ thứ tự xử lý dễ dự đoán hơn, hoặc chỉ muốn một consumer nhận message trong khi các consumer khác luôn sẵn sàng tiếp quản. RabbitMQ hỗ trợ **Single Active Consumer (SAC)** cho trường hợp này.

Trong SAC, **một queue có thể có nhiều consumer đăng ký, nhưng tại một thời điểm broker chỉ chọn một consumer active để nhận các delivery mới từ queue đó**. Những consumer còn lại ở trạng thái chờ (*standby*). Khi active consumer không còn khả dụng theo các điều kiện broker nhận biết được, RabbitMQ có thể chọn một consumer khác làm active mà ứng dụng không phải tự lập cơ chế leader election cho việc nhận message.

Bài thuộc chương **Nhận thông điệp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ việc xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding và Java/Spring AMQP. Chúng ta sẽ học cách khai báo SAC, theo dõi chuyển quyền, xử lý ACK/NACK, prefetch, redelivery, retry/dead-letter, quorum queue, bảo mật và cluster. Điều quan trọng là hiểu rõ **SAC bảo đảm điều gì, không bảo đảm điều gì**.

## 1. SAC giải quyết bài toán gì?

Giả sử Order Service publish sự kiện `orders.created` vào exchange `orders.events`, với binding tới queue `billing.ordered`. Billing Service có ba instance và muốn giữ nhiều instance online nhưng **chỉ một instance nhận message tại một thời điểm**.

**Không dùng SAC — competing consumers thông thường:**

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / exchange"]
    E --> Q["billing.ordered / queue"]
    Q --> C1["Billing-1 nhận M1, M4"]
    Q --> C2["Billing-2 nhận M2, M5"]
    Q --> C3["Billing-3 nhận M3, M6"]
```

Hình minh họa một lịch giao khả dĩ, không phải bảo đảm round-robin. Nhiều consumer có thể nhận và xử lý message đồng thời; M2 có thể xử lý xong trước M1 nếu worker thứ hai nhanh hơn.

**Có SAC — một consumer active, những consumer khác standby:**

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / exchange"]
    E --> Q["billing.ordered / queue (SAC)"]
    Q -->|"Delivery mới"| A["Billing-1 / ACTIVE"]
    Q -.->|"Standby: chưa nhận delivery"| B["Billing-2 / WAITING"]
    Q -.->|"Standby: chưa nhận delivery"| C["Billing-3 / WAITING"]
```

Nếu `Billing-1` rời đi hoặc connection/channel của nó bị đóng, RabbitMQ có thể chọn `Billing-2` hoặc `Billing-3` làm active. Queue và các message chưa hoàn tất không biến thành queue khác chỉ vì consumer nhận quyền thay đổi.

### Bốn khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | SAC có làm việc đó không? |
| --- | --- | --- |
| **Single active delivery target** | Broker chỉ gửi delivery mới từ một queue SAC tới một consumer active tại một thời điểm | **Có** |
| **High availability của consumer** | Consumer standby có thể tiếp quản khi active không khả dụng | **Có**, nếu còn standby khỏe và queue khả dụng |
| **Mutual exclusion cho mọi side effect** | Không thể có hai tiến trình nào đồng thời thao tác cùng dữ liệu nghiệp vụ | **Không**; tiến trình cũ có thể còn chạy bên ngoài broker khi quyền đã chuyển |
| **Exactly-once và thứ tự commit tuyệt đối** | Mỗi event được xử lý đúng một lần, mọi DB commit luôn theo FIFO | **Không**; cần ACK đúng thời điểm, idempotency và kiểm soát concurrency |

**Phạm vi của SAC là từng queue.** Hai queue SAC khác nhau vẫn có thể có hai active consumer, và cùng một exchange có thể route cùng một event vào cả hai queue. Nếu cần một nhiệm vụ được xử lý bởi đúng một nhóm worker, cần thiết kế **một queue** phù hợp với trách nhiệm đó.

## 2. SAC được bật như thế nào?

Trong RabbitMQ AMQP 0-9-1, SAC được cấu hình bằng **optional queue argument**:

```text
x-single-active-consumer = true
```

Argument này được cung cấp **khi khai báo queue**. Trong những phiên bản RabbitMQ hỗ trợ SAC cho classic/quorum queue, broker chọn một consumer active và đưa các consumer khác vào trạng thái chờ.

Ví dụ khai báo một durable classic queue bằng Java Client:

```java
Map<String, Object> arguments = Map.of(
        "x-single-active-consumer", true
);

channel.queueDeclare(
        "billing.ordered", // queue name
        true,              // durable
        false,             // exclusive
        false,             // autoDelete
        arguments
);
```

### Các điều kiện quan trọng

1. **Khai báo ngay từ đầu.** SAC là thuộc tính topology của queue, không phải tham số truyền vào `basic.consume`. Không mong broker bật/tắt SAC bằng cách đăng ký consumer theo một tên đặc biệt.
2. **Không thể thay đổi tùy ý trên queue đang tồn tại.** Nếu `billing.ordered` được tạo không có SAC, khai báo lại cùng tên với `x-single-active-consumer=true` không phải một bước migration hợp lệ; broker có thể trả `406 PRECONDITION_FAILED` vì arguments không tương đương.
3. **Không dùng policy để bật SAC.** RabbitMQ yêu cầu argument này được khai báo ở queue; không thiết kế rollout dựa vào ý tưởng thêm policy là có thể chuyển mọi queue đang tồn tại sang SAC.
4. **Tạo đủ consumer dự phòng.** Nếu chỉ có một consumer đăng ký, SAC không tạo ra khả năng failover sang consumer khác. Có nhiều pod nhưng chỉ một consumer kết nối thành công cũng không tạo ra dự phòng.
5. **Queue phải còn hoạt động.** SAC xử lý việc chọn consumer, **không thay thế replication, quorum, network recovery hoặc quyền truy cập broker**.

Với queue đã có dữ liệu production, thay đổi chế độ SAC thường đòi hỏi **queue mới và kế hoạch migration có đối soát**. Không xóa queue cũ có message chưa ACK chỉ để sửa lỗi declaration.

## 3. Active, standby và vòng đời chuyển quyền

Một mô hình trạng thái đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Registered: basic.consume
    Registered --> Waiting: Không được chọn
    Registered --> Active: Được chọn
    Waiting --> Active: Broker chuyển quyền
    Active --> Unavailable: Cancel / channel-close / connection loss
    Unavailable --> [*]: Không còn consumer
    Active --> Waiting: Chuyển quyền theo cơ chế hỗ trợ
    Waiting --> [*]: Consumer hủy đăng ký hoặc mất kết nối
```

Sơ đồ mô tả trạng thái **đăng ký/nhận delivery ở phía broker**, không phải một state machine có API riêng bắt buộc mỗi client phải implement. Ở từng queue SAC, broker quản lý consumer nào đang active; ứng dụng không nên giả định consumer đầu tiên đăng ký chắc chắn được chọn.

### Những sự kiện có thể dẫn đến chuyển quyền

| Sự kiện | Hành vi mong đợi | Điều cần lưu ý |
| --- | --- | --- |
| Active consumer bị hủy đăng ký với `basic.cancel` | Broker có thể chọn standby còn đăng ký | Chọn một consumer khác theo queue type/version; xử lý delivery chưa ACK đúng cách |
| Channel chứa active consumer bị đóng | Consumer không còn hoạt động; standby có thể tiếp quản | Delivery chưa ACK trên channel bị đóng có thể được requeue/redeliver |
| TCP/AMQP connection của active consumer mất | Broker phát hiện consumer không còn khả dụng và chuyển quyền nếu có standby | Thời gian phát hiện phụ thuộc network/heartbeat; kết quả xử lý cuối có thể chưa rõ |
| Active consumer process dừng hoặc container bị kill | Sau khi broker nhận biết mất connection, consumer khác có thể thành active | Process cũ có thể đã commit DB nhưng chưa ACK |
| Broker node/quorum queue leader gặp sự cố | Queue cần hồi phục khả năng phục vụ trước khi giao tiếp | Không bảo đảm chuyển quyền tức thời nếu queue không khả dụng |
| Active consumer **xử lý rất chậm nhưng vẫn kết nối** | Thường **không** tự chuyển quyền chỉ vì worker chậm | Broker không biết chắc business logic đã “treo” nếu consumer vẫn đang hợp lệ |
| Active consumer đã hết prefetch credit vì nhiều unacked | Consumer không nhận thêm message cho đến khi có credit | Standby không mặc nhiên lấy việc từ active chỉ vì active đang đủ prefetch |

**SAC không phải watchdog đo tiến độ nghiệp vụ.** Nếu active consumer vẫn giữ connection/channel nhưng dừng ACK hoặc bị nghẽn database, hệ thống có thể tạm ngừng giao message mới dù có nhiều standby. Cần giám sát thời gian xử lý, unacked count, consumer health và cơ chế chủ động ngắt/cancel consumer bị lỗi, chứ không trông chờ SAC tự phát hiện mọi dạng treo.

### RabbitMQ biết active đã chết khi nào?

Trong trường hợp dừng process đúng quy trình, client có thể cancel consumer hoặc đóng channel/connection; broker biết ngay khi xử lý thao tác đó. Với **mất mạng không sạch**, broker dựa trên TCP shutdown, socket errors, AMQP heartbeat và logic broker để phát hiện connection không còn hoạt động. Do đó **failover không có một thời gian cố định** và không được bảo đảm luôn “ngay lập tức”.

Khi thiết kế Kubernetes deployment, một pod bị kill cưỡng bức và một pod chủ động drain/cancel trước khi thoát có thể cho trải nghiệm failover khác nhau. Cần kiểm thử cả shutdown có chủ đích, network partition và node failover, không chỉ thao tác `kubectl delete pod`.

## 4. SAC khác exclusive consumer, consumer priority và single active consumer ở queue khác

### 4.1. SAC so với exclusive consumer

RabbitMQ AMQP 0-9-1 cho phép một consumer đăng ký với `exclusive=true`. Exclusive consumer **ngăn những consumer khác cùng đăng ký trên queue đó** trong khi độc quyền còn hiệu lực. Điều này khác SAC, nơi nhiều consumer có thể đăng ký để chờ chuyển quyền.

| Đặc điểm | SAC (`x-single-active-consumer=true`) | Exclusive consumer (`basic.consume exclusive=true`) |
| --- | --- | --- |
| Phạm vi cấu hình | Thuộc tính queue khi khai báo | Tham số của consumer khi đăng ký |
| Có cho nhiều consumer cùng đăng ký không? | **Có**, một active, còn lại standby | Thông thường **không**; đăng ký khác bị từ chối |
| Broker tự chọn standby khi active mất không? | **Có**, nếu còn consumer đã đăng ký và queue khả dụng | Không có standby đã được đăng ký theo cùng cơ chế |
| Trọng tâm | Một consumer nhận delivery mới, có consumer dự phòng | Độc quyền tiêu thụ cho một consumer |
| Quorum queue | Có hỗ trợ SAC | Không dựa vào exclusive consumer như cơ chế dự phòng quorum |

SAC cũng khác **exclusive queue**: exclusive queue thuộc về một AMQP connection theo lifecycle của nó; dùng exclusive queue để giữ dữ liệu cần tồn tại khi connection dừng thường không phù hợp. Cùng một từ “exclusive” nhưng **exclusive queue** và **exclusive consumer** là hai khái niệm riêng.

### 4.2. Consumer priority có còn ý nghĩa?

RabbitMQ cho phép consumer dùng priority trong một số tình huống. Với SAC, cách chọn active có thể phụ thuộc **loại queue và phiên bản broker**:

- Với **classic queue**, không nên dựa vào priority như cam kết consumer có priority cao nhất chắc chắn là active; việc lựa chọn active có thể không theo mong đợi.
- Với **quorum queue** trên các phiên bản có cơ chế ưu tiên consumer SAC, broker có thể ưu tiên consumer priority cao hơn, kể cả preempt active theo quy tắc tương ứng. Khi đổi active theo priority, cần tính đến delivery chưa ACK và redelivery.
- Nếu mục tiêu chỉ là **failover** mà không cần primary cố định, không nên tạo giả định rằng “pod A luôn active vì chạy trước”. Hãy quan sát trạng thái active thực tế và thiết kế mọi consumer có khả năng tiếp nhận an toàn.

Vì hành vi priority có chi tiết phụ thuộc queue type/release, hãy kiểm thử trên **RabbitMQ release và loại queue production đang dùng** trước khi triển khai điều phối primary/backup có thứ tự cứng.

### 4.3. SAC không phải distributed lock

Giả sử Billing-1 nhận event M1, bắt đầu gọi API thanh toán và **mất kết nối RabbitMQ**. Broker chuyển active sang Billing-2, gửi lại M1 khi thấy delivery chưa ACK. Trong lúc đó, Billing-1 có thể **vẫn đang gọi API thanh toán** dù connection RabbitMQ đã mất.

Hai process có thể **đồng thời thực hiện side effect**, dù broker chỉ duy trì một consumer active cho các **delivery mới**. Với tác vụ thật sự yêu cầu một writer ở cấp hệ thống, cần thêm một cơ chế phù hợp như **fencing token/lease của tài nguyên nghiệp vụ**, transaction DB với optimistic locking, idempotency key của downstream API hoặc cơ chế ownership ở tầng business. SAC không tự mang fencing token cho database/HTTP.

## 5. Prefetch, ACK và thứ tự xử lý khi có SAC

### Prefetch vẫn có tác dụng

SAC không vô hiệu hóa `basic.qos`. Nếu active consumer có `prefetch=10`, broker có thể giao tối đa số delivery chưa ACK tương ứng theo semantics của RabbitMQ, trong khi consumer standby chưa nhận delivery mới. Nếu ứng dụng active **xử lý nhiều delivery song song**, có thể xảy ra M2 commit DB trước M1 dù chỉ có một consumer active.

| Cấu hình | Ý nghĩa thực hành | Đánh đổi |
| --- | --- | --- |
| SAC + prefetch 1 + xử lý tuần tự | Giảm số message đang xử lý, dễ giữ thứ tự hoàn tất | Throughput thấp nếu tác vụ chậm, chi phí round-trip |
| SAC + prefetch 10 + xử lý tuần tự | Có thể có nhiều delivery chờ trên client dù business logic làm lần lượt | Khi active mất, nhiều message chưa ACK phải redeliver |
| SAC + prefetch 10 + xử lý nhiều thread | Một consumer active nhưng nhiều thao tác nghiệp vụ song song | Không bảo đảm thứ tự commit |
| Không SAC + nhiều consumer | Tận dụng nhiều worker song song | Phân phối và thứ tự xử lý phức tạp hơn |

**Single active** nghĩa là **một consumer nhận message**, không phải **một thread duy nhất đang xử lý mãi mãi**. Callback có thể chuyển công việc sang thread pool; Spring listener có thể điều phối thêm logic bất đồng bộ. Nếu cần một thứ tự commit nghiêm ngặt, phải kiểm soát cả prefetch, concurrency nội bộ, transaction và cách retry.

### Consumer acknowledgement

Ở chế độ **manual acknowledgement**, consumer gọi:

```java
channel.basicAck(deliveryTag, false);   // Xác nhận một delivery
channel.basicNack(deliveryTag, false, true);  // Từ chối và yêu cầu requeue
channel.basicNack(deliveryTag, false, false); // Từ chối, không requeue
```

Ba dòng là **ba lựa chọn thay thế nhau**, **không được chạy liên tiếp trên cùng delivery tag**. Delivery tag có phạm vi **channel**; không ack từ một channel khác hoặc ack trùng. Dùng `basic.nack(requeue=false)` có thể đưa message đến dead-letter exchange nếu queue được cấu hình phù hợp; nếu không có đích dead-letter, message có thể bị loại bỏ.

Trong SAC, khi active bị đóng channel/connection mà vẫn còn delivery chưa ACK, RabbitMQ có thể **requeue/redeliver** chúng cho active consumer mới. Giá trị `redelivered` ở envelope hỗ trợ quan sát khả năng giao lại nhưng **không phải bằng chứng chính xác toàn bộ lịch sử xử lý nghiệp vụ**.

### Có đảm bảo FIFO tuyệt đối không?

SAC giúp hạn chế giao song song từ một queue sang nhiều consumer, nhưng **không là lời hứa exactly-once hoặc thứ tự commit tuyệt đối**. Các tình huống làm lệch thứ tự quan sát gồm:

- Consumer active nhận nhiều delivery khi prefetch lớn rồi xử lý bằng nhiều thread.
- Active commit M1 nhưng chưa ACK, sau failover M1 được redeliver và có thể xử lý lặp.
- Requeue, retry queue, dead-letter và replay đưa message vào một vòng xử lý mới.
- Priority queue hoặc nhiều publisher tạo thứ tự publish/route không đơn giản như một chuỗi đơn.
- Thay đổi active/quorum leader khiến client phải reconnect và phục hồi subscription.

Với yêu cầu “mọi update của cùng account phải theo sequence”, nên dùng **sequence/version kiểm chứng tại DB**, idempotency và có thể phân vùng message theo `accountId` vào các queue thích hợp. SAC hoạt động **trên một queue**, không phối hợp thứ tự giữa nhiều queue.

## 6. Java Client: khai báo queue SAC và chạy các worker dự phòng

Ví dụ sau có thể chạy **nhiều process cùng chương trình**, mỗi process là một consumer với connection/channel riêng. Các process cùng đăng ký queue `billing.ordered.demo`. RabbitMQ chọn một active; những process khác chờ. Code này dùng manual ACK, `prefetch=1` để dễ quan sát.

### 6.1. Chuẩn bị topology

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public class SacTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Cấu hình vhost/user/TLS theo môi trường.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events.demo", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                    "billing.ordered.demo",
                    true, false, false,
                    Map.of("x-single-active-consumer", true));

            channel.queueBind(
                    "billing.ordered.demo", "orders.events.demo", "orders.created");
        }
    }
}
```

Queue nên được tạo **một lần theo trách nhiệm topology owner**. Nhiều client cùng khai báo lại với cùng thuộc tính có thể thành công, nhưng nếu một client dùng cấu hình khác, broker có thể đóng channel với `406 PRECONDITION_FAILED`. Trong production, hãy đối soát loại queue và arguments trước khi triển khai, không đổi tên/thuộc tính một cách tùy tiện.

### 6.2. Worker Java tiêu thụ queue SAC

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class SacWorker {
    public static void main(String[] args) throws Exception {
        String workerId = args.length == 0 ? "worker-1" : args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection(workerId);
             Channel channel = connection.createChannel()) {

            // Một delivery chưa ACK trên mỗi consumer để demo dễ quan sát.
            channel.basicQos(1);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                try {
                    // Demo: chỉ in payload synthetic và giả lập thời gian xử lý.
                    // Production: validate schema, idempotency, commit trước ACK.
                    System.out.printf("[%s] received tag=%d body=%s%n",
                            workerId, tag, payload);
                    Thread.sleep(1000L);
                    channel.basicAck(tag, false);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    // Đừng ACK nếu chưa thực sự hoàn tất nghiệp vụ.
                    // Đóng channel/connection để broker có thể redeliver.
                    try { channel.close(); } catch (Exception ignored) { }
                }
            };

            CancelCallback onCancel = consumerTag ->
                    System.out.println(workerId + " cancelled: " + consumerTag);

            String consumerTag = channel.basicConsume(
                    "billing.ordered.demo",
                    false,    // autoAck=false
                    onDelivery,
                    onCancel);

            System.out.println(workerId + " registered: " + consumerTag);
            System.out.println("A registered consumer may be ACTIVE or WAITING.");
            new CountDownLatch(1).await();
        }
    }
}
```

Mỗi lần chạy chương trình là **một worker riêng**. Ví dụ:

```text
Process 1: java SacWorker billing-1
Process 2: java SacWorker billing-2
Process 3: java SacWorker billing-3
```

Lưu ý khi chuyển từ demo sang production:

- **Không log body thật** nếu chứa dữ liệu cá nhân hoặc bí mật; ví dụ chỉ sử dụng message synthetic.
- Đoạn xử lý bằng `Thread.sleep` không phải giao dịch nghiệp vụ; thay bằng logic kiểm tra event ID và commit kết quả trước ACK.
- Callback Java Client được gọi trên executor/thành phần client. Đừng chia sẻ một `Channel` cho nhiều thread phát publish/ACK tùy tiện; ACK phải dùng **channel chứa delivery tag tương ứng**.
- Với lỗi nghiệp vụ tạm thời, cần quy trình retry có backoff/DLX thay vì liên tục requeue ngay; với lỗi cố định, có thể reject vào DLQ/quarantine theo policy.
- `new CountDownLatch(1).await()` chỉ giữ chương trình demo chạy để quan sát; production cần shutdown hook, graceful drain và cơ chế recovery của client/framework.

### 6.3. Publisher gửi message thử nghiệm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class SacDemoPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            for (int n = 1; n <= 10; n++) {
                String json = "{\"eventId\":\"sac-demo-" + n
                        + "\",\"orderId\":\"O-" + n + "\"}";
                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId("sac-demo-" + n)
                        .build();
                channel.basicPublish(
                        "orders.events.demo", "orders.created",
                        true, props, json.getBytes(StandardCharsets.UTF_8));
            }
            channel.waitForConfirmsOrDie(5000L);
        }
    }
}
```

Đây là mẫu **lab tối giản**: code publisher dùng `mandatory=true` nhưng **chưa đăng ký return listener**, nên **publisher confirm thành công không tự chứng minh mọi message đã được route vào queue**. Trong ứng dụng thực, phải xử lý `basic.return`/mandatory returns, publisher confirms, trạng thái thiếu confirm và outbox/retry. Chuẩn bị exchange/binding đúng như phần 6.1 trước khi chạy, và chỉ dùng tên demo trong vhost test.

### 6.4. Kiểm thử chuyển quyền

1. Chạy `SacTopology` để tạo queue SAC và binding.
2. Chạy hai hoặc ba `SacWorker`, mỗi worker ở một terminal/process.
3. Chạy `SacDemoPublisher` và quan sát **chỉ một worker** nhận delivery mới tại một thời điểm.
4. Dừng **process đang active**, ưu tiên graceful shutdown/cancel trước; sau đó thử tình huống kill connection trong môi trường test.
5. Publish thêm event có ID mới và quan sát worker còn sống tiếp quản.
6. Khi cần kiểm thử redelivery, cho active giữ một delivery chưa ACK rồi đóng **channel/connection**. Quan sát message được giao lại khi queue sẵn sàng.
7. Kiểm tra logic nghiệp vụ không xử lý trùng bằng event ID; không chỉ nhìn dòng console đã in.

Chỉ kiểm thử trên broker/vhost thử nghiệm. Không chủ động kill consumer production nếu quy trình vận hành chưa chấp thuận, và không dùng payload chứa dữ liệu nhạy cảm để minh họa log.

## 7. Spring AMQP: `QueueBuilder` và `@RabbitListener`

Trong Spring Boot/Spring AMQP, có thể khai báo queue với `x-single-active-consumer=true` rồi chạy nhiều instance listener trên cùng queue. RabbitMQ quyết định ai active; Spring không phải tự bầu leader cho loại delivery này.

### 7.1. Khai báo topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SacQueueConfiguration {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue orderedBillingQueue() {
        return QueueBuilder.durable("billing.ordered")
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding orderedBillingBinding(Queue orderedBillingQueue,
                                  TopicExchange ordersExchange) {
        return BindingBuilder.bind(orderedBillingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

Với `RabbitAdmin` và tự khai báo được cấu hình phù hợp, các bean trên có thể provision topology. Nếu broker đã có queue cùng tên **không SAC**, redeclare với argument khác có thể gây `406 PRECONDITION_FAILED` và đóng channel. Đây là **xung đột cấu hình**, không phải sự cố có thể khắc phục triệt để bằng restart pod.

### 7.2. Listener nhận và ACK trên đúng channel

Ví dụ manual acknowledgement:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedBillingListener {
    private final BillingService billingService;

    public OrderedBillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.ordered", ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // parse/validate payload + event ID; xử lý và commit idempotently.
        billingService.processIdempotently(message.getBody());

        // ACK sau khi nghiệp vụ đã được commit thành công.
        channel.basicAck(tag, false);
    }
}
```

`BillingService` là thành phần nghiệp vụ tự định nghĩa. Ví dụ này giả định **lỗi xử lý sẽ được phân loại bởi error handling phù hợp**; trong chế độ MANUAL, ứng dụng không thể chỉ ném mọi exception rồi tin rằng container chắc chắn sẽ NACK/requeue theo đúng ý. Production cần xử lý lỗi cố định/tạm thời, `basicNack`/`basicReject` khi thích hợp, tránh giữ delivery unacked vô hạn; nếu channel/connection đã đóng thì **không ACK/NACK lại trên channel đó**.

Nếu ứng dụng dùng `AcknowledgeMode.AUTO` của Spring, container thường ACK sau khi listener hoàn thành thành công. Chế độ này **không đồng nghĩa AMQP autoAck=true**. Cả hai cách đều phải tuân theo nguyên tắc **không xác nhận đã hoàn tất trước khi transaction nghiệp vụ cần thiết commit**.

### 7.3. Nhiều pod và `concurrency`

Ví dụ ba pod cùng chạy listener `billing.ordered`. Mỗi pod có thể đăng ký một consumer; RabbitMQ chọn **một consumer active trên queue SAC**, còn những consumer kia chờ.

Nếu cấu hình listener `concurrency="3"` trên **mỗi** pod rồi chạy ba pod, có thể có **chín consumer được đăng ký**, nhưng SAC vẫn chỉ chọn **một active consumer của queue** để nhận các delivery mới. Tăng `concurrency` không làm SAC cho phép đồng thời chín consumer cùng queue nhận delivery như competing consumers thông thường.

**Không dùng SAC chỉ để giảm throughput rồi lại tăng concurrency vô hạn.** Mục tiêu của SAC là giới hạn số consumer nhận delivery ở thời điểm đó. Nếu workload cần mở rộng xử lý nhiều job song song, cân nhắc competing consumers thông thường hoặc **chia tải theo nhiều queue/partition**, mỗi queue có SAC riêng nếu cần active/standby độc lập.

### 7.4. Spring connection recovery và failover

Spring AMQP listener container có cơ chế quản lý lại consumer khi connection/channel mất, phụ thuộc container factory và phiên bản đang chạy. Khi pod restart, cần phân biệt:

- **Broker-side SAC failover:** RabbitMQ chọn consumer còn đăng ký làm active khi active cũ không khả dụng.
- **Client-side reconnection:** Pod bị mất connection phải tái kết nối, khai báo/đăng ký lại consumer theo Spring và quyền hạ tầng.
- **Queue failover:** Nếu node giữ queue/quorum leader lỗi, queue cần phục hồi availability trước khi tiếp tục phát delivery.

Đây là ba lớp khác nhau. Không cấu hình hai cơ chế automatic recovery (RabbitMQ Java Client và Spring) xung đột chỉ vì muốn SAC failover “nhanh hơn”. Chú ý timeout/heartbeat, recovery delay, liveness/readiness probes và graceful shutdown.

## 8. Classic queue, quorum queue và trạng thái active khi node lỗi

SAC được hỗ trợ trên **classic** và **quorum** queue trong các RabbitMQ release phù hợp, nhưng không nên suy diễn mọi chi tiết selection/failover giống nhau.

| Tiêu chí | SAC trên classic queue | SAC trên quorum queue |
| --- | --- | --- |
| Một active consumer tại một thời điểm | Có | Có |
| Standby consumer chờ quyền | Có | Có |
| Cơ chế lưu trữ | Classic queue theo triển khai và cấu hình tương ứng | Replication/consensus dựa trên Raft |
| Chịu lỗi khi node lưu queue hỏng | Phụ thuộc queue placement và khả năng khôi phục; không tự có replica ở mọi node | Cần đa số thành viên quorum khả dụng để tiến triển |
| Chọn consumer active | Không mặc nhiên chọn consumer đăng ký đầu tiên hoặc có priority cao nhất | Có thể áp dụng priority SAC theo ngữ nghĩa của release/queue type |
| Message chưa ACK khi active mất | Có thể redeliver | Có thể redeliver, chịu các chính sách delivery-limit nếu cấu hình/phiên bản áp dụng |
| Tự bảo đảm exactly-once nghiệp vụ | Không | Không |

Ví dụ khai báo **quorum queue SAC mới** bằng Java Client:

```java
Map<String, Object> arguments = Map.of(
        "x-queue-type", "quorum",
        "x-single-active-consumer", true
);
channel.queueDeclare(
        "billing.ordered.quorum", true, false, false, arguments);
```

Đối với quorum queue, tên queue mới và đủ thành viên/khả năng lưu trữ là yêu cầu triển khai. Không đổi classic queue đang có dữ liệu sang quorum queue chỉ bằng cách khai báo lại cùng tên khác `x-queue-type`. Những chính sách như delivery limit, poison-message handling và default queue type cần đối chiếu tài liệu **RabbitMQ release đang vận hành**.

### SAC không phải HA cho cả cluster

Nếu RabbitMQ có ba node nhưng queue là classic queue đặt tại một node hỏng, consumer standby kết nối đến node khác **không tự tạo bản sao nội dung queue**. Trạng thái SAC active vẫn phải chờ queue trở lại khả dụng. Với quorum queue, leader có thể chuyển node khi còn đa số thành viên, nhưng trong thời gian bầu chọn/hồi phục vẫn có thể có gián đoạn delivery, reconnect hoặc confirm delay.

**SAC chọn consumer**, còn **quorum queue bảo vệ đường lưu trữ/khả dụng của queue theo cơ chế consensus**. Cần cả hai khi nghiệp vụ yêu cầu một active consumer và khả năng chịu lỗi dữ liệu.

## 9. Thứ tự, retry, dead-letter và idempotency

Giả sử Billing-1 là active và nhận `orders.created (eventId=evt-1001)`. Nó ghi DB xong nhưng mất connection trước khi RabbitMQ ghi nhận `basic.ack`. RabbitMQ chuyển active sang Billing-2, rồi có thể giao lại cùng event.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ SAC queue
    participant A as Billing-1 active
    participant DB as Billing database
    participant B as Billing-2 standby
    Q->>A: basic.deliver(evt-1001)
    A->>DB: Commit hóa đơn + dấu đã xử lý
    DB-->>A: COMMIT OK
    Note over A,Q: Connection mất trước khi ACK được broker ghi nhận
    Q--xA: Connection/channel không còn
    Q->>B: Chọn B active
    Q->>B: Redeliver evt-1001 (có thể)
    B->>DB: Kiểm tra eventId đã xử lý
    DB-->>B: Đã xử lý: không tạo hóa đơn lần hai
    B-->>Q: basic.ack
```

Tình huống này cho thấy:

- **Broker-side active consumer duy nhất không loại bỏ redelivery.**
- **Thời điểm DB commit và thời điểm broker nhận ACK không phải một transaction phân tán duy nhất.**
- **Chống trùng ở consumer** mới ngăn hiệu ứng nghiệp vụ bị thực hiện lại.

Một cách thiết kế là lưu `processed_events(consumer_name, event_id)` có unique key trong **cùng transaction** với thao tác tạo hóa đơn. Khi event đã được ghi nhận, consumer mới có thể bỏ qua side effect và ACK delivery. Với API bên ngoài, cần idempotency key do downstream hỗ trợ hoặc giải pháp tương đương.

### Retry/DLQ trên SAC

SAC không tự biến queue thành retry queue và không tự phát hiện poison message.

| Loại lỗi | Hành động thường phù hợp | Rủi ro khi làm sai |
| --- | --- | --- |
| JSON/schema sai cố định | Reject không requeue; DLQ/quarantine đã cấu hình | Requeue nóng chặn toàn bộ xử lý |
| Database/API tạm thời không khả dụng | Retry có backoff, giới hạn attempt, idempotency | Một active consumer bị kẹt, standby không được giao việc |
| Channel/connection active đóng đột ngột | Để broker redeliver phần chưa ACK; consumer mới idempotent | Xử lý trùng hoặc ACK sai channel |
| Quorum queue có poison delivery quá nhiều | Áp dụng delivery limit/chính sách hỗ trợ theo version | Message bị dead-letter/drop ngoài ý muốn nếu cấu hình sai |
| Message hết hạn (TTL) | Xử lý expire/dead-letter theo queue policy | Nhầm TTL với cam kết giao đúng thời điểm hoặc chính sách hủy side effect |

Với `basic.nack(requeue=true)` lập tức, message lỗi có thể quay trở lại và được **active consumer hiện tại** nhận lại nhiều lần, làm nghẽn luồng. Nếu muốn trì hoãn, nên thiết kế retry queue/DLX hoặc scheduler phù hợp, giới hạn số attempt và có khả năng quan sát.

## 10. Vận hành: nhìn thấy active/standby bằng cách nào?

Trong thực tế, cần quan sát cả **consumer registration** lẫn **khả năng xử lý message**. Một queue có `consumers=3` không chứng minh ba consumer đang nhận việc đồng thời; với SAC, một active và hai standby là tình huống bình thường.

### Lệnh quan sát cơ bản

```bash
# Queue và arguments: xác nhận x-single-active-consumer=true.
rabbitmqctl list_queues -p / name type durable arguments consumers messages_ready messages_unacknowledged

# Danh sách consumer theo quyền và hỗ trợ của đúng RabbitMQ release.
rabbitmqctl list_consumers -p /

# Số connection/channel để phát hiện consumer bị disconnect.
rabbitmqctl list_connections name state channels

# Tình trạng node/cluster khi failover bất thường.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Các cột `type`, trạng thái consumer active hoặc tên tùy chọn CLI có thể khác giữa các release. Nếu command không hỗ trợ cột/tùy chọn nào, tra cứu trợ giúp của **đúng phiên bản đang chạy**. RabbitMQ Management UI/API (nếu bật) và hệ thống metrics có thể cung cấp thông tin consumer, active state, delivery/ack rate và queue depth. Không nên chỉ đọc số `consumers` rồi kết luận có nhiều active.

### Các tín hiệu nên giám sát

| Tín hiệu | Ý nghĩa khi có SAC |
| --- | --- |
| Consumer count và active consumer state | Có standby đủ để tiếp quản không; active đang là ai |
| `messages_ready` | Queue có backlog chưa được giao |
| `messages_unacknowledged` | Active có giữ nhiều delivery nhưng chưa ACK không |
| Deliver/ack rate | Có tiến độ thực tế hay active đang treo |
| Redelivered rate | Có failover, reconnect hoặc ACK thất bại dẫn tới giao lại không |
| Lỗi listener và thời gian xử lý p95/p99 | Có nguy cơ active bị kẹt bởi nghiệp vụ chậm |
| Channel/connection shutdown và heartbeats | Broker có phát hiện active mất connection không |
| Memory/disk alarms, queue leader/quorum health | Queue và broker có đủ khả năng giao tiếp/lưu message không |

### Runbook: standby không được chuyển lên active

1. **Xác nhận queue thực sự bật SAC:** xem `arguments` hoặc definitions. Nếu queue vốn không có `x-single-active-consumer=true`, việc consumer chờ không chứng minh SAC đang hoạt động.
2. **Xác nhận standby đã đăng ký:** xem consumer count và thông tin consumer; khác vhost hoặc queue name sẽ không cùng nhóm SAC.
3. **Kiểm tra active hiện tại:** nó còn connection/channel hoạt động không? Có đang bị nghẽn với quá nhiều unacked hay không?
4. **Kiểm tra sự kiện chuyển quyền:** active đã `basic.cancel` hoặc channel/connection thật sự đóng chưa? Một worker chỉ “dừng xử lý DB” nhưng vẫn giữ connection có thể vẫn được xem là active.
5. **Kiểm tra broker/queue:** queue có available không; quorum queue còn đa số thành viên không; có alarm/flow control hoặc network partition không?
6. **Kiểm tra consumer sau failover:** subscription có còn tồn tại, permission có hợp lệ, converter/schema có lỗi, ACK có đúng channel không?
7. **Kiểm tra redelivery và idempotency:** message có được giao lại nhưng consumer tự bỏ qua vì đã xử lý không? Đừng coi queue ready bằng 0 là bằng chứng không có delivery.
8. **Xác minh recovery:** dùng message synthetic với event ID mới để kiểm thử end-to-end; không reset/xóa queue có dữ liệu production.

### Runbook: active vẫn online nhưng không còn throughput

Kiểm tra `unacknowledged`, prefetch, thời gian xử lý và trạng thái downstream. SAC **không tự chuyển active** chỉ vì một callback chậm. Nếu health-check xác định active bị kẹt, triển khai cơ chế có kiểm soát để cancel consumer/đóng connection sau khi xử lý an toàn phần in-flight; consumer standby mới được tiếp quản.

Đặc biệt trong Kubernetes, **readiness=false không mặc nhiên làm RabbitMQ cancel consumer đã đăng ký**. Readiness có thể khiến pod ngừng nhận HTTP traffic, nhưng connection AMQP vẫn có thể sống; cần logic riêng để ngừng listener hoặc đóng kết nối khi sức khỏe không đạt yêu cầu.

## 11. Chọn SAC hay competing consumers thông thường?

| Yêu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Nhiều worker xử lý job độc lập càng nhanh càng tốt | **Competing consumers** không SAC | Phân phối song song cho nhiều worker |
| Một consumer tại một thời điểm nhận các event cần hạn chế song song | **SAC** | Standby sẵn sàng tiếp quản mà không nhận delivery cùng lúc |
| Bảo đảm thứ tự commit theo account trên toàn hệ thống | **SAC chưa đủ**; partition, version/fencing, transaction | Thứ tự hoàn tất vẫn có thể thay đổi do xử lý song song/failover |
| Chỉ một tiến trình được phép ghi vào external resource | Cơ chế **lease/fencing hoặc lock đúng tầng nghiệp vụ** | SAC chỉ chọn consumer nhận message, không cấm tiến trình cũ tiếp tục side effect |
| Scale từ 1 lên 10 worker để tăng throughput của cùng queue | Cân nhắc **bỏ SAC** hoặc partition thành nhiều queue | SAC giữ một active nên số consumer standby không làm tăng song song delivery |
| Cần queue chịu lỗi node | **Quorum queue** phù hợp với yêu cầu | SAC không nhân bản dữ liệu queue |
| Cần nhiều service khác nhau nhận cùng event | **Nhiều queue** bind cùng exchange | SAC trên một queue không biến event thành fan-out cho các service |
| Consumer xử lý sai dữ liệu cố định | DLQ/quarantine và schema validation | SAC không tự sửa poison message |

### Một mô hình kết hợp: nhiều queue SAC theo phân vùng

Nếu yêu cầu mỗi `accountId` chỉ có một consumer active nhưng toàn hệ thống vẫn cần throughput, có thể dùng **nhiều queue partition**:

```mermaid
flowchart LR
    P["Publisher: định tuyến theo accountId"] --> R["Exchange / router"]
    R --> Q0["billing.partition.0 / SAC"]
    R --> Q1["billing.partition.1 / SAC"]
    R --> Q2["billing.partition.2 / SAC"]
    Q0 --> C0["Active 0 + standby"]
    Q1 --> C1["Active 1 + standby"]
    Q2 --> C2["Active 2 + standby"]
```

Ứng dụng cần bảo đảm cùng khóa nghiệp vụ đi tới **cùng partition** theo thuật toán định tuyến ổn định. Khi đổi số partition, cần kế hoạch migration vì cùng account có thể bị route sang queue khác nếu không kiểm soát. Ba queue SAC cho phép **ba active consumer** (mỗi queue một active); vì vậy không phải “một active duy nhất trên toàn cluster”.

## 12. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Có 3 pod và SAC thì RabbitMQ tự chia 3 phần message.” | SAC chỉ giao delivery mới cho **một active consumer của queue**, các pod khác chờ. |
| “Active bị chậm nên standby sẽ tự lấy message sau 5 giây.” | Không có ngưỡng failover theo thời gian xử lý nghiệp vụ mặc định như vậy. |
| “SAC bảo đảm mỗi event được xử lý exactly-once.” | Failover và ACK mất vẫn có thể gây redelivery; cần idempotency. |
| “SAC là distributed lock nên tiến trình cũ không còn xử lý API bên ngoài.” | Broker không điều khiển side effect trong ứng dụng đã mất connection. |
| “SAC luôn giữ FIFO dù prefetch=100 và xử lý 10 thread.” | Thứ tự commit có thể đổi do concurrency nội bộ. |
| “Thêm x-single-active-consumer vào bean là bật được trên queue cũ.” | Thuộc tính queue phải nhất quán từ lúc khai báo; cần migration nếu khác. |
| “SAC tương đương exclusive consumer.” | Exclusive consumer thường không cho standby cùng đăng ký, SAC thì có. |
| “SAC thay thế quorum queue.” | Chọn active consumer khác với khả năng sao chép/chịu lỗi dữ liệu queue. |
| “Publisher confirm thành công nghĩa là consumer active đã ACK.” | Confirm phía publisher không phải consumer ACK. |
| “Readiness probe thất bại đồng nghĩa consumer đã cancel.” | Connection AMQP có thể vẫn sống nếu app không chủ động dừng listener. |

## 13. Tình huống thực hành

**Tình huống A — Active bị kill trước ACK:** Billing-1 nhận `evt-101`, ghi dữ liệu vào DB rồi crash trước khi broker nhận ACK. Billing-2 được chọn active và nhận lại `evt-101`. Thiết kế gì để Billing-2 không ghi trùng?

**Tình huống B — Đủ standby nhưng queue vẫn đứng:** Billing-1 giữ `prefetch=1`, nhận một message và treo trong call HTTP. Connection còn sống, không ACK. Billing-2/3 vẫn chờ. Vì sao SAC không tự chuyển quyền? Bạn sẽ giám sát và kết thúc consumer lỗi an toàn ra sao?

**Tình huống C — Ba pod, mỗi pod ba consumer:** Mỗi pod có listener `concurrency=3`. Khi triển khai ba pod trên một queue SAC, có bao nhiêu consumer đăng ký và bao nhiêu consumer **active** để nhận message từ queue tại cùng thời điểm?

**Tình huống D — Chuyển queue đang dùng sang SAC:** Queue `billing.jobs` hiện tại không bật SAC và còn 80.000 message. Deploy Spring bean khai báo lại tên queue đó với `x-single-active-consumer=true` có phù hợp không? Hãy lập kế hoạch tạo queue mới, xử lý backlog và chuyển routing mà không làm mất dữ liệu.

**Tình huống E — Classic queue trên một node hỏng:** Standby consumer kết nối tới node khác còn khỏe nhưng queue classic không có bản sao sẵn sàng. Vì sao việc có standby không giúp message tiếp tục được phục vụ ngay? Quorum queue thay đổi những rủi ro nào?

**Tình huống F — Thứ tự theo tài khoản:** Hệ thống muốn xử lý M1 và M2 của cùng account theo thứ tự commit. SAC bật nhưng active dùng prefetch 20 và thread pool 8 thread. Điều gì có thể làm M2 commit trước M1? Bạn thay đổi concurrency/partition/DB version check thế nào?

**Tình huống G — Consumer ưu tiên cao xuất hiện:** Nhóm muốn consumer chính (`primary`) trở thành active bất kể đã có standby active trước đó. Bạn cần kiểm tra những khác biệt gì giữa queue classic/quorum và RabbitMQ release trước khi dựa vào consumer priority?

**Tình huống H — Cùng event tới hai queue:** Exchange route `orders.created` vào `billing.ordered` (SAC) và `audit.events` (SAC). Có bao nhiêu active consumer trong toàn hệ thống? Billing ACK có làm Audit ACK không?

## 14. Câu hỏi tự kiểm tra

1. `x-single-active-consumer=true` được đặt trên queue hay trên từng `basic.consume`?
2. SAC có cho phép nhiều consumer đăng ký cùng một queue không? Consumer standby làm gì?
3. Trường hợp active consumer còn sống nhưng đầy prefetch và không ACK, có bảo đảm standby tự tiếp quản không?
4. SAC khác consumer `exclusive=true` và exclusive queue ở những điểm nào?
5. Khi active channel/connection đóng, message chưa ACK có thể trải qua những bước gì?
6. Vì sao SAC không thay thế consumer idempotency và transaction DB?
7. Chỉ có một active consumer nhưng callback xử lý song song nhiều thread, thứ tự commit có chắc FIFO không?
8. SAC có giúp queue classic chịu lỗi node giống quorum queue không?
9. Trong Spring AMQP, `ackMode=MANUAL` khác `AcknowledgeMode.AUTO` ra sao?
10. Khi Spring pod gặp readiness failure nhưng AMQP connection vẫn mở, SAC có tự chuyển active không?
11. Nếu muốn tăng throughput trong khi vẫn giữ thứ tự theo khóa nghiệp vụ, nhiều queue SAC theo partition cần ràng buộc gì?
12. Vì sao không dùng policy hoặc redeclare tùy tiện để bật SAC trên queue cũ đã có dữ liệu?
13. Publisher confirm, consumer ACK, DLX và quorum queue giúp giải quyết các giai đoạn khác nhau như thế nào?
14. Khi failover xảy ra trên queue quorum, làm sao phân biệt consumer selection với leader election của queue?

## 15. Ghi nhớ

**Single Active Consumer là thuộc tính của một queue RabbitMQ cho phép nhiều consumer đăng ký nhưng chỉ một consumer active nhận các delivery mới tại một thời điểm.** Những consumer còn lại làm dự phòng và có thể tiếp quản khi active không còn khả dụng; broker quản lý việc chọn active mà không cần ứng dụng tự bầu leader cho delivery. SAC phù hợp với workload cần hạn chế song song giữa các consumer cùng queue và muốn standby sẵn sàng, nhưng **không tự xử lý một worker treo, không bảo đảm exactly-once, không làm thứ tự commit bất biến và không là distributed lock**.

Hãy khai báo `x-single-active-consumer=true` ngay khi tạo queue, kiểm soát prefetch và ACK, phân biệt failover của consumer với failover của queue/cluster, và kiểm thử cả graceful shutdown lẫn mất connection đột ngột. Đối với dữ liệu quan trọng, kết hợp publisher confirms, consumer idempotency, retry/dead-letter có giới hạn, quyền truy cập, monitoring và loại queue thích hợp (như quorum khi yêu cầu replication) để đạt độ tin cậy end-to-end.
