# Giữ thứ tự theo khóa nghiệp vụ bằng phân luồng queue

Trong một hệ thống dùng RabbitMQ, số lượng message tăng lên thường kéo theo nhu cầu tăng số consumer. Tuy nhiên, không phải message nào cũng có thể xử lý tùy ý. Ví dụ cùng một đơn hàng `order-125` có các sự kiện:

```text
V1: OrderCreated
V2: PaymentAuthorized
V3: OrderPacked
V4: OrderShipped
```

Nếu `OrderShipped` được xử lý trước `PaymentAuthorized`, hệ thống có thể cập nhật trạng thái sai, gửi thông báo không đúng hoặc tạo các giao dịch bù phức tạp. Mặt khác, không cần bắt **tất cả đơn hàng của mọi khách hàng** chạy trên một worker duy nhất: sự kiện của `order-125` và `order-900` có thể xử lý song song nếu không có ràng buộc nghiệp vụ chung.

Giải pháp thường dùng là **phân luồng queue theo khóa nghiệp vụ** (*key-based partitioning* hoặc *sharding*): cùng một khóa như `orderId`, `accountId`, `tenantId` hay `aggregateId` được đưa đến **cùng một partition queue** bằng một hàm định tuyến xác định. Mỗi partition được xử lý tuần tự theo hợp đồng, trong khi các partition khác hoạt động song song.

Bài thuộc chương **Thứ tự và ưu tiên**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, với mục tiêu xây dựng hệ thống nhắn tin bất đồng bộ sử dụng exchange, queue, binding, routing và Java/Spring AMQP; đồng thời vận dụng publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Trọng tâm của bài là **giữ thứ tự theo *khóa nghiệp vụ***, không phải giữ một thứ tự toàn cục cho mọi event trên toàn hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thứ tự publish**, **thứ tự vào queue**, **thứ tự delivery**, **thứ tự bắt đầu xử lý** và **thứ tự commit nghiệp vụ**.
2. Xác định khóa tuần tự hóa đúng: `orderId`, `accountId`, `aggregateId` hoặc khóa quan hệ khác.
3. Dùng **direct exchange**, binding và một hàm băm ổn định để route cùng khóa vào cùng queue.
4. Chạy **một consumer xử lý tuần tự trên mỗi partition**, hoặc dùng Single Active Consumer (SAC) với standby để tiếp quản khi lỗi.
5. Bảo toàn thứ tự ở producer bằng **aggregate version/sequence** và transactional outbox, không chỉ nhờ hash.
6. Xử lý **publisher retry, ACK mất, redelivery, retry queue, DLX, poison message** mà không âm thầm phá hợp đồng thứ tự.
7. Viết ví dụ RabbitMQ Java Client và Spring AMQP, đồng thời áp dụng khóa phiên bản tại database để chống cập nhật ngược.
8. Tính toán số partition, phát hiện hot keys, lập kế hoạch mở rộng/migration và giám sát thứ tự end-to-end.

## 2. Trước hết, hãy định nghĩa chính xác “giữ thứ tự”

Sáu sự kiện có thể nằm trên những đơn hàng độc lập:

```text
Order A:  A1 -> A2 -> A3
Order B:  B1 -> B2 -> B3
```

Nghiệp vụ có thể chỉ yêu cầu:

\[
\operatorname{commit}(A_1) \prec \operatorname{commit}(A_2) \prec \operatorname{commit}(A_3)
\]

và

\[
\operatorname{commit}(B_1) \prec \operatorname{commit}(B_2) \prec \operatorname{commit}(B_3)
\]

nhưng **không yêu cầu A1 phải commit trước B1**. Khi đó một cơ chế *per-key ordering* là phù hợp. Ngược lại, nếu mọi sự kiện trên toàn hệ thống phải có thứ tự tuyệt đối, phân nhiều queue và nhiều consumer **không** tạo được cam kết ấy một cách tự động.

### Các tầng thứ tự không giống nhau

| Tầng | “Đúng thứ tự” nghĩa là gì? | Nguy cơ đảo thứ tự |
| --- | --- | --- |
| **Business creation** | Các thay đổi cùng aggregate có số `version` tăng tuần tự | Nhiều transaction cạnh tranh, không khóa/version |
| **Outbox dispatch** | Event V1 được gửi/được xác nhận phù hợp trước V2 | Nhiều worker lấy outbox song song; retry V1 bị chậm |
| **Exchange routing** | V1, V2 cùng khóa tới cùng partition queue | Hash/key normalization sai; đổi số partition |
| **Queue order** | Queue có một thứ tự enqueue/delivery theo semantics của nó | Nhiều publisher, priority, requeue, replay, failover |
| **Consumer execution** | Các callback của cùng partition không chạy song song | Nhiều competing consumers, prefetch lớn, thread pool |
| **Business commit** | DB chỉ áp dụng version kế tiếp hợp lệ | V2 commit trước V1; ACK trước commit; redelivery trùng |

**Điểm quan trọng nhất:** route đúng queue **không tự bảo đảm commit đúng thứ tự**. Hợp đồng mạnh hơn cần **nguồn phát có thứ tự + xử lý tuần tự + kiểm tra version trong system of record**.

## 3. Tại sao “nhiều consumer chung queue” có thể làm đảo thứ tự?

Giả sử một queue nhận M1 (version 1) rồi M2 (version 2). Nếu có hai competing consumers:

```mermaid
sequenceDiagram
    participant Q as orders.queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Order DB
    Q->>C1: deliver M1, version=1
    Q->>C2: deliver M2, version=2
    C2->>DB: Commit V2 nhanh
    DB-->>C2: COMMIT OK
    C2-->>Q: basic.ack M2
    C1->>DB: Commit V1 chậm
    DB-->>C1: COMMIT sau V2
    C1-->>Q: basic.ack M1
```

RabbitMQ có thể giao message theo thứ tự queue, nhưng hai consumer xử lý **đồng thời** khiến **thứ tự hoàn tất** không còn như thứ tự nhận. Prefetch lớn hoặc consumer callback chuyển việc sang thread pool còn có thể đảo thứ tự ngay cả khi broker chỉ đăng ký một consumer.

### Một queue, một consumer có giải quyết hết không?

**Chưa đủ.** Một consumer xử lý tuần tự với `prefetch=1` giúp giảm khả năng đảo thứ tự tại receiver, nhưng:

- V2 có thể **đã vào queue trước V1** vì publisher khác nhau, outbox dispatcher cạnh tranh hoặc network/retry.
- V1 có thể bị dead-letter, còn V2 được tiếp tục xử lý.
- V1 đã commit rồi ACK mất; V1 được redeliver, nên consumer phải nhận diện trùng.
- Priority queue có thể ưu tiên message cao hơn thay vì FIFO chặt.
- Một process mất connection có thể **tiếp tục side effect** ở DB dù broker đã chọn consumer mới.

Vì vậy, một consumer tuần tự là **một lớp bảo vệ**, không phải bằng chứng đầy đủ về đúng thứ tự nghiệp vụ.

## 4. Kiến trúc phân luồng theo `aggregateId`

Giả sử có **8 partition queues**:

```mermaid
flowchart LR
    P["Order event publisher"] --> H["Stable hash(orderId) mod 8"]
    H --> E["orders.by-key / direct exchange"]
    E -->|"orders.p00"| Q0[("orders.partition.00")]
    E -->|"orders.p01"| Q1[("orders.partition.01")]
    E -->|"orders.p02"| Q2[("orders.partition.02")]
    E -->|"..."| QX[("orders.partition.03..07")]
    Q0 --> C0["Worker / partition 00"]
    Q1 --> C1["Worker / partition 01"]
    Q2 --> C2["Worker / partition 02"]
    QX --> CX["Các worker partition khác"]
```

Publisher không route trực tiếp vào queue bằng cách gọi queue API; nó dùng **exchange và routing key**. Trên direct exchange, mỗi routing key như `orders.p03` được bind tới **một queue partition cụ thể**. App tính routing key dựa trên `orderId`.

Ví dụ ánh xạ:

| Khóa nghiệp vụ | Kết quả shard minh họa | Queue | Yêu cầu |
| --- | --- | --- | --- |
| `order-125` | 3 | `orders.partition.03` | V1, V2, V3 của order-125 đều tới đây |
| `order-900` | 5 | `orders.partition.05` | Có thể xử lý đồng thời với order-125 |
| `order-126` | 3 | `orders.partition.03` | Chia sẻ worker với order-125, nhưng không có phụ thuộc giữa chúng |
| `order-901` | 0 | `orders.partition.00` | Độc lập với những queue khác |

Các shard số trong bảng chỉ là **minh họa**, không phải kết quả băm thực tế. Khi chạy code, số partition sẽ được tính từ **hàm băm đã chọn**.

### Ba điều kiện tối thiểu

1. **Cùng khóa phải cho cùng routing key** trong suốt giai đoạn topology đang hoạt động.
2. **Một partition không được xử lý nhiều delivery nghiệp vụ đồng thời** nếu đang dựa vào tính tuần tự để giữ thứ tự.
3. **Version/sequence ở DB phải được kiểm tra**, bởi retry và concurrency trước queue vẫn có thể gây đảo thứ tự.

Khi một partition chứa nhiều khóa, một job chậm của `order-A` có thể làm những message của `order-B` trong cùng partition chậm theo. Đây gọi là **head-of-line blocking**; số partition và cách cân bằng tải cần được lựa chọn có chủ đích.

## 5. Chọn khóa nghiệp vụ đúng quan trọng hơn chọn hàm hash

Ví dụ:

| Quy tắc nghiệp vụ | Khóa phù hợp | Khóa dễ gây sai |
| --- | --- | --- |
| Mọi thay đổi trạng thái **một đơn hàng** theo thứ tự | `orderId` | `eventId` mới cho từng event |
| Số dư của một **tài khoản** phải cập nhật tuần tự | `accountId` | `transactionId` |
| Xử lý cho từng **khách hàng** theo phiên bản hồ sơ | `customerId` | Timestamp hoặc random UUID |
| Duy trì thứ tự sự kiện **một thiết bị** | `deviceId` | `messageId` |
| Một saga cần tuần tự theo instance | `sagaId` | Loại event |

**Sai phổ biến:** hash theo `eventId` thay vì `orderId`. Khi mỗi event của cùng order có event ID khác nhau, chúng có thể rơi vào **những queue khác nhau**, phá mục đích phân luồng.

### Chuẩn hóa khóa trước khi hash

Hàm hash chỉ ổn định khi byte đầu vào ổn định. Cần hợp đồng rõ ràng:

- `"ORDER-125"` và `"order-125"` có phải cùng khóa không?
- Có giữ/loại khoảng trắng đầu-cuối không?
- Có dùng Unicode normalization cho khóa do người dùng nhập không?
- Cùng một `orderId` trên hai tenant có trùng nghĩa không? Nếu không, dùng khóa kết hợp `tenantId + separator + orderId` với encoding không mơ hồ.
- Có phiên bản của hàm băm, số partition và cách encode khóa không?

Nên dùng ID nội bộ bất biến do hệ thống cấp; tránh dùng email hoặc tên khách hàng làm routing key. Không ghi dữ liệu nhạy cảm vào routing key/log chỉ để điều khiển thứ tự.

## 6. Hàm định tuyến phải xác định và có phiên bản

Một cách đơn giản là:

\[
\operatorname{partition}(k) =
\operatorname{floorMod}(\operatorname{stableHash}(k), N)
\]

với `N` là số partition hiện hành. **Không dùng `String.hashCode()` nếu muốn một hợp đồng hash độc lập ngôn ngữ** mà không định nghĩa kỹ thuật toán/encoding: Java hashCode có quy tắc xác định, nhưng service viết bằng Go/Python/JavaScript không mặc nhiên dùng cùng quy tắc.

### Java: SHA-256, lấy 32 bit đầu và floorMod

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

public final class OrderPartitionRouter {
    private final int partitionCount;

    public OrderPartitionRouter(int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be > 0");
        }
        this.partitionCount = partitionCount;
    }

    public int partitionOf(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        try {
            // Contract: UTF-8, raw canonical order ID,
            // SHA-256, first 4 bytes, signed big-endian int, floorMod.
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            int hash = ByteBuffer.wrap(digest).getInt();
            return Math.floorMod(hash, partitionCount);
        } catch (NoSuchAlgorithmException impossibleOnStandardJdk) {
            throw new IllegalStateException("SHA-256 unavailable",
                    impossibleOnStandardJdk);
        }
    }

    public String routingKey(String orderId) {
        return String.format(
                Locale.ROOT, "orders.p%02d", partitionOf(orderId));
    }

    public String queueName(int partition) {
        if (partition < 0 || partition >= partitionCount) {
            throw new IllegalArgumentException("invalid partition");
        }
        return String.format(
                Locale.ROOT, "orders.partition.%02d", partition);
    }
}
```

Đây là ví dụ cho **Java 11+** vì dùng `String.isBlank()`. Nó tạo một hợp đồng định tuyến **ổn định cho cùng chuỗi và cùng `N`**, không có nghĩa hashing sẽ cho phân phối tuyệt đối đồng đều với tập khóa cụ thể. Nếu đa ngôn ngữ, cần viết test vectors (khóa → partition) và kiểm tra kết quả giống nhau ở mọi service.

**Lưu ý:** đổi `N=8` sang `N=16` sẽ khiến nhiều khóa chuyển shard vì `hash mod N` thay đổi. Điều này là **thay đổi topology có ảnh hưởng thứ tự**, không nên chỉ sửa biến cấu hình rồi rolling restart các publisher.

## 7. Khai báo direct exchange và các partition queues

Ví dụ Java Client tạo **8 queue durable** bind vào direct exchange. Chúng có thể là **quorum queue** khi yêu cầu replication và RabbitMQ release hỗ trợ cấu hình. Ở đây dùng **Single Active Consumer (SAC)** để mỗi partition có thể có nhiều consumer đăng ký nhưng chỉ một consumer active nhận delivery mới.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.HashMap;
import java.util.Map;

public final class OrderPartitionTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        final int partitions = 8;
        OrderPartitionRouter router = new OrderPartitionRouter(partitions);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.by-key", BuiltinExchangeType.DIRECT,
                    true);

            for (int p = 0; p < partitions; p++) {
                String queue = router.queueName(p);
                String routingKey = String.format(
                        java.util.Locale.ROOT, "orders.p%02d", p);

                Map<String, Object> arguments = new HashMap<>();
                arguments.put("x-queue-type", "quorum");
                arguments.put("x-single-active-consumer", true);

                channel.queueDeclare(
                        queue, true, false, false, arguments);
                channel.queueBind(queue, "orders.by-key", routingKey);
            }
        }
    }
}
```

**Các điều kiện triển khai:**

- Chạy topology setup **trong vhost lab riêng** hoặc theo quy trình quản trị topology. Tên queue mẫu có thể đã tồn tại với arguments khác; redeclare không tương đương có thể trả `406 PRECONDITION_FAILED`.
- `x-queue-type=quorum` không phải phép biến classic queue đang có dữ liệu thành quorum; cần kế hoạch migration.
- Quorum queue cần cụm và số thành viên/placement thích hợp nếu muốn chịu lỗi node. Một-node lab không được xem là minh chứng HA.
- `x-single-active-consumer=true` được khai báo **trên queue**, không phải chuyển thành thuộc tính bằng policy của một queue cũ.
- Mỗi `routingKey` phải dẫn đến **một partition queue đúng thiết kế**. Nếu vô tình bind hai queue cho cùng key, cùng event có thể được sao chép tới hai nơi và xử lý trùng.

### Tại sao chọn direct exchange?

Direct exchange route bằng **khớp routing key chính xác**, dễ kiểm tra số partition và hạn chế ảnh hưởng không mong muốn từ wildcard. Topic exchange cũng có thể dùng với binding cụ thể, nhưng ở bài toán shard ổn định, direct exchange giúp contract rõ hơn.

RabbitMQ có các plugin/cơ chế định tuyến khác có thể giúp hashing phía broker, nhưng phải kiểm tra **plugin có được cài đặt, queue type/version hỗ trợ, thuật toán phân phối và migration contract**. Đừng để một thay đổi plugin âm thầm làm cùng khóa chuyển queue khi hệ thống đang xử lý.

## 8. Publisher Java Client: route theo khóa, không theo event ID

Một event nên có cả **`eventId`** để chống trùng và **`aggregateVersion`** để giữ thứ tự:

```json
{
  "eventId": "evt-o125-v3",
  "aggregateType": "Order",
  "aggregateId": "order-125",
  "aggregateVersion": 3,
  "type": "OrderPacked",
  "schemaVersion": 1
}
```

**`aggregateVersion` phải được cấp atomically theo quy tắc của business aggregate**, ví dụ optimistic locking với row version trong cùng DB transaction. Đừng dùng thời gian client hoặc timestamp milliseconds làm thứ tự tuyệt đối nếu có nhiều writer; đồng hồ có thể lệch, nhiều event trùng timestamp và transaction commit theo thứ tự khác thời điểm tạo object.

Ví dụ publish với publisher confirms:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public final class PartitionedOrderPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        OrderPartitionRouter router = new OrderPartitionRouter(8);
        String eventId = "evt-o125-v3";
        String orderId = "order-125";
        String routingKey = router.routingKey(orderId);
        String json = "{\"eventId\":\"" + eventId
                + "\",\"aggregateId\":\"" + orderId
                + "\",\"aggregateVersion\":3,\"type\":\"OrderPacked\"}";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // orders.by-key và binding của mọi partition đã được provision.
            channel.confirmSelect();

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .build();

            channel.basicPublish(
                    "orders.by-key",
                    routingKey,
                    true, // mandatory: phát hiện unroutable
                    props,
                    json.getBytes(StandardCharsets.UTF_8));

            // Demo một attempt; production cần return callback + outbox.
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("confirmed attempt, route key=" + routingKey);
        }
    }
}
```

Đoạn code cố ý **không tự khai báo queue**; hãy chạy `OrderPartitionTopology` trước. `mandatory=true` nhưng chưa có return listener nên **publisher confirm ACK không tự chứng minh message đã route đến queue đúng**. Production phải xử lý `basic.return` hoặc correlated returns, lưu attempt/outbox và phân biệt `ACK, NACK, RETURNED, UNKNOWN`.

### Publisher confirm không bảo đảm thứ tự nghiệp vụ

Giả sử cùng `orderId` có V1 rồi V2, nhưng hai publisher threads dùng hai channel:

```text
Publisher A giữ V1, network chậm / chưa được confirm.
Publisher B publish V2 ngay, broker route được vào partition queue.
Một lúc sau Publisher A retry V1.

Queue có thể quan sát thứ tự: V2, V1.
Hash theo orderId vẫn đúng, nhưng thứ tự vào queue đã sai.
```

Vì thế **phân luồng queue chưa đủ**; phần tiếp theo giải quyết thứ tự phát.

## 9. Producer phải tuần tự hóa sự kiện của cùng aggregate

Hãy bắt đầu từ **transaction tạo sự kiện**. Một Order aggregate nên tăng version atomically:

```text
Transaction T1:
  Read Order(version=0)
  Apply OrderCreated
  Persist Order(version=1)
  Insert outbox(orderId=125, version=1, eventId=evt-1)
  COMMIT

Transaction T2:
  Read Order(version=1)
  Apply PaymentAuthorized
  Persist Order(version=2)
  Insert outbox(orderId=125, version=2, eventId=evt-2)
  COMMIT
```

Nếu hai business transactions cạnh tranh, DB phải dùng optimistic version check, pessimistic lock hoặc cơ chế tuần tự hóa tương đương. **Version và outbox event phải commit trong cùng transaction**, nếu không có thể có trạng thái DB V2 nhưng outbox chỉ lưu V1.

### Không dùng `ORDER BY aggregateVersion` là đủ khi có nhiều dispatcher

Một query `SELECT ... ORDER BY aggregate_version` có thể sắp thứ tự dòng trong một batch, nhưng nếu **hai outbox workers claim cùng partition/key độc lập**, worker B có thể publish V2 trước khi worker A publish thành công V1. `FOR UPDATE SKIP LOCKED` cũng không tự bảo đảm thứ tự từng aggregate nếu workers xử lý song song và cạnh tranh lock.

Các lựa chọn:

| Cách điều phối producer | Bảo đảm mong đợi | Đánh đổi |
| --- | --- | --- |
| Một dispatcher cho **mỗi partition**, đọc và gửi tuần tự | Dễ kiểm soát thứ tự entry trên partition | Head-of-line blocking giữa các keys cùng shard |
| Per-aggregate sequencer/lease | Chỉ có một in-flight event cho một `aggregateId` tại một thời điểm | Quản lý nhiều khóa/lease và recovery phức tạp |
| Transactional outbox + ordered log/CDC với key partition | Có thể giữ thứ tự theo một đường phát được cấu hình phù hợp | Cần hiểu ordering của từng công cụ và failover |
| Nhiều publisher không điều phối, chỉ hash cùng queue | **Không đủ** nếu cần bảo đảm V1 trước V2 | Có thể đảo thứ tự khi retry/connection race |

Một quy tắc thực dụng cho per-key strict order:

> Với cùng `aggregateId`, **chưa gửi version k+1 trước khi version k đã có bằng chứng publish phù hợp** (broker confirm ACK và routing được kiểm tra), hoặc phải có **sequence gate ở consumer** ngăn áp dụng version k+1 cho tới khi k có trạng thái rõ ràng.

Có thể cho các aggregate **khác nhau** gửi song song. Nếu dùng một dispatcher cho cả partition, giữ batch/window vừa đủ và xác định rõ thứ tự commit của các event cùng khóa.

### Tại sao phải tính trường hợp publish UNKNOWN?

Publisher gửi V1, broker nhận và lưu, nhưng confirm mất trên mạng. Nếu dispatcher chờ confirm mãi, V2 bị kẹt; nếu tiếp tục gửi V2 rồi retry V1 một cách tùy tiện, có thể đảo thứ tự hoặc tạo duplicate. Cách đúng là giữ trạng thái V1 **UNKNOWN**, dùng outbox, retry với **eventId không đổi** và yêu cầu consumer idempotent/version-aware.

Một producer không thể dùng publisher confirms để chứng minh **consumer đã áp dụng version**. Nếu contract thật sự yêu cầu hiệu ứng nghiệp vụ tuần tự, **consumer sequence/version gate** vẫn phải kiểm soát ranh giới cuối.

## 10. Consumer: một active và xử lý tuần tự trên mỗi partition

Với mỗi `orders.partition.NN`, hãy cấu hình **chỉ một luồng business processing có quyền áp dụng message mới tại một thời điểm**. Có hai mô hình:

1. **Một consumer duy nhất đăng ký trên partition:** dễ hiểu, nhưng khi instance chết cần cơ chế restart/reconnect phù hợp.
2. **Nhiều consumer đăng ký nhưng bật Single Active Consumer:** RabbitMQ chọn một active; các consumer còn lại chờ và có thể tiếp quản khi active không còn khả dụng. **SAC là thuộc tính của queue**, được khai báo bằng `x-single-active-consumer=true`.

```mermaid
flowchart TD
    E["orders.by-key / direct exchange"] --> Q3[("orders.partition.03 / SAC")]
    Q3 -->|"Delivery mới"| A["Worker A / ACTIVE"]
    Q3 -.->|"Standby"| B["Worker B / WAITING"]
    Q3 -.->|"Standby"| C["Worker C / WAITING"]
    A --> DB[("Projection DB / version gate")]
    B -.->|"Khi A không khả dụng"| DB
    C -.->|"Khi được chọn active"| DB
```

SAC giới hạn **consumer nhận delivery mới từ một queue**, không phải khóa phân tán cho mọi side effect. Nếu Worker A mất AMQP connection nhưng thread cũ còn chạy transaction DB, broker có thể chuyển quyền cho B; **hai tiến trình có thể tạm thời cùng chạy code nghiệp vụ**. Cần transaction version check/fencing để chỉ một kết quả hợp lệ được commit.

### Prefetch và concurrency

| Cấu hình | Kết quả thực tế | Có đủ cho strict ordering không? |
| --- | --- | --- |
| Một consumer, `prefetch=1`, xử lý đồng bộ | Một delivery chưa ACK trên consumer; xử lý tuần tự dễ suy luận | **Cần** thêm nguồn phát đúng thứ tự/version gate |
| Một consumer, `prefetch=20`, xử lý tuần tự | Nhiều delivery có thể chờ trong client | Có thể làm, nhưng tăng rủi ro xử lý kẹt và redelivery |
| Một consumer, `prefetch=20`, callback đẩy thread pool | Nhiều job chạy đồng thời | **Không đủ** vì thứ tự commit có thể đảo |
| Nhiều competing consumers cùng queue | Broker phân phối delivery cho nhiều instance | **Không đủ** dù mỗi consumer có prefetch=1 |
| SAC, prefetch=1, một execution thread | Chỉ một active nhận delivery mới; standby dự phòng | Cần version gate cho retry/producer race |
| SAC + nhiều task async phía active | Một active nhưng nhiều side effect cùng lúc | **Không đủ** nếu không có ordered executor/version gate |

**Consumer prefetch không phải publisher confirm window.** `basic.qos(1)` quản lý số delivery chưa ACK ở phía nhận; publisher confirms giải quyết trách nhiệm ở phía gửi.

### Một lưu ý về ordering và ACK

Nếu xử lý V1 xong nhưng chưa ACK rồi connection mất, RabbitMQ có thể giao lại V1 trước khi những message kế tiếp được xử lý. Để biến redelivery thành **không tạo hiệu ứng trùng**, consumer cần lưu `eventId` cùng `lastAppliedVersion` trong DB, rồi ACK delivery trùng sau khi xác minh rằng business effect tương ứng đã commit.

Nếu V2 đến trước V1, consumer **không được âm thầm ACK V2 như đã xử lý**. Phải giữ trạng thái gap và phục hồi V1 hoặc áp dụng chính sách skip có kiểm soát.

## 11. Database sequence gate: lớp bảo vệ cuối cùng

Giả sử mỗi order có một projection tại Billing:

```sql
CREATE TABLE order_projection (
    order_id            VARCHAR(100) PRIMARY KEY,
    last_applied_version BIGINT NOT NULL,
    status              VARCHAR(40) NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE processed_order_events (
    subscriber_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    order_id        VARCHAR(100) NOT NULL,
    event_version   BIGINT NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id),
    UNIQUE (subscriber_name, order_id, event_version)
);
```

Các constraints minh họa áp dụng với một hợp đồng **mỗi order/version chỉ có một event thay đổi trạng thái tại subscriber**. Nếu mô hình nghiệp vụ phát nhiều event hợp lệ cùng một version, cần dùng `per-aggregate event sequence` khác hoặc thay unique key phù hợp. Không sao chép schema này vào mọi domain mà không xác định ý nghĩa version.

### Thuật toán xử lý trong **một transaction**

```text
onEvent(eventId, orderId, incomingVersion, body):
    BEGIN DB TRANSACTION

    LOCK projection row for orderId
    read lastAppliedVersion

    if processed_order_events contains same eventId:
        verify payload/type/version compatibility
        COMMIT without repeating side effect
        return DUPLICATE_ALREADY_APPLIED

    if incomingVersion == lastAppliedVersion + 1:
        apply valid state transition
        update lastAppliedVersion = incomingVersion
        insert processed_order_events(eventId, orderId, version, hash)
        COMMIT
        return APPLIED

    if incomingVersion <= lastAppliedVersion:
        ROLLBACK
        raise CONFLICT_OR_UNKNOWN_OLD_EVENT
        // Không mặc định ACK một event lạ với version cũ.

    if incomingVersion > lastAppliedVersion + 1:
        ROLLBACK
        raise VERSION_GAP(expected=lastAppliedVersion+1)
        // Không áp dụng V3 khi còn thiếu V2.

Consumer ACK only after APPLIED or verified DUPLICATE_ALREADY_APPLIED.
```

**Phải khóa/compare-and-set row version atomically**. Hai worker cùng đọc `lastVersion=1` rồi cả hai cố cập nhật V2 không được cùng thành công. DB transaction, unique constraints và optimistic/pessimistic concurrency control phải đảm bảo điều này.

### Vì sao không bỏ qua mọi event cũ theo version?

Nếu event có `incomingVersion=2` trong khi DB đã có V5, có hai khả năng:

- Đây là **bản giao lại** của event V2 đã xử lý, có cùng `eventId`/payload hợp lệ → có thể ACK an toàn.
- Đây là **một event khác chưa hề xử lý** nhưng mang version 2 do producer bug hoặc replay sai → không được tự xóa bằng cách nói “version cũ hơn thì bỏ qua”.

Phải đối chiếu **event ID + version + trạng thái đã xử lý**. Nếu đã xóa lịch sử dedup vì retention, cần chính sách snapshot/reconciliation và bằng chứng đầy đủ trước khi coi message là duplicate.

### Cập nhật trạng thái không phải phép gán tùy ý

Một order có các chuyển đổi hợp lệ:

```text
CREATED -> PAID -> PACKED -> SHIPPED
                     |
                     -> CANCELLED (nếu hợp đồng cho phép)
```

Kiểm tra số version tăng đúng một đơn vị **không thay thế** state machine nghiệp vụ. Ví dụ V3 có type `OrderCancelled` sau khi order đã ship vẫn có thể không hợp lệ dù version liên tục. Sequence gate và validation nghiệp vụ cần hoạt động cùng nhau.

## 12. Java Client: consumer nhận đúng một partition và ACK sau commit

Ví dụ dưới đây chỉ minh họa consumer cho `orders.partition.03`. Ở production, mỗi queue partition có worker tương ứng, và cùng chương trình có thể nhận partition từ cấu hình deployment. `OrderProjectionService` phải thực hiện transaction/version gate ở mục 11.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.CountDownLatch;

public final class OrderedPartitionWorker {
    public record OrderEvent(
            String eventId,
            String aggregateId,
            long aggregateVersion,
            String type) {}

    public static void main(String[] args) throws Exception {
        String partitionQueue = args.length == 0
                ? "orders.partition.03" : args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        ObjectMapper mapper = new ObjectMapper();
        OrderProjectionService service = new OrderProjectionService();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    OrderEvent event = mapper.readValue(
                            delivery.getBody(), OrderEvent.class);
                    // Đồng bộ: chỉ return sau khi transaction hoàn tất;
                    // APPLIED hoặc verified duplicate => an toàn để ACK.
                    service.applyIfNextVersion(event);
                    channel.basicAck(tag, false);
                } catch (Exception failure) {
                    // Strict order: không ACK rồi bỏ qua version bị lỗi,
                    // không NACK requeue liên tục tạo hot loop.
                    System.err.println(
                            "Partition requires intervention: " +
                            partitionQueue + " / " +
                            failure.getClass().getSimpleName());

                    // Trong demo, ngừng channel để delivery chưa ACK có
                    // thể được giao lại sau recovery. Không ACK tag cũ.
                    channel.abort();
                }
            };

            channel.basicConsume(
                    partitionQueue, false, callback,
                    tag -> System.out.println("Cancelled: " + tag));

            System.out.println("Listening partition " + partitionQueue);
            new CountDownLatch(1).await();
        }
    }
}
```

Đây là **ví dụ cấu trúc**, cần thư viện Jackson và lớp nghiệp vụ `OrderProjectionService` do ứng dụng tự triển khai (gồm DB transaction và các exception về version/conflict). Mã dùng Java 17+ để khai báo `record`. Phần `channel.abort()` mô phỏng **fail-fast một consumer/channel**, không phải chính sách production hoàn chỉnh: nếu standby SAC tiếp quản ngay và cũng nhận cùng gap, có thể xuất hiện churn. Production cần **control plane tạm dừng toàn bộ partition**, cảnh báo và đối soát thiếu version trước khi cho consumer khác tiếp tục.

**Cách giải thích đúng cho bài:** khi gặp V3 mà DB mới ở V1, không được ghi V3 và ACK “thành công”. Hãy dừng xử lý partition, truy tìm V2 từ producer outbox/retry/DLQ hoặc nguồn dữ liệu gốc, xác minh đường phát và quyết định replay/skip có kiểm soát. Mọi lần redelivery sau đó phải kiểm tra version.

### Graceful shutdown và consumer failover

Khi deploy, nên ngừng nhận delivery mới, cho giao dịch đang xử lý hoàn tất trong thời hạn dừng hợp lý, ACK sau commit rồi đóng channel. Với process crash hoặc mất TCP bất ngờ, broker phát hiện connection đóng theo TCP/heartbeat và requeue các delivery chưa ACK theo queue semantics. **Không hứa failover ngay lập tức hoặc exactly-once.**

Với quorum queue, nếu mất quorum majority thì consumer standby cũng không tự giải quyết được queue unavailable. SAC chọn consumer active; quorum replication bảo vệ lớp dữ liệu của queue. Hai mục tiêu cần được thiết kế và giám sát riêng.

## 13. Spring AMQP: một listener tuần tự trên mỗi partition

Spring AMQP có thể sử dụng `QueueBuilder` khai báo queue durable SAC:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PartitionThreeTopology {
    @Bean
    DirectExchange ordersByKeyExchange() {
        return new DirectExchange("orders.by-key", true, false);
    }

    @Bean
    Queue ordersPartitionThree() {
        return QueueBuilder.durable("orders.partition.03")
                .quorum()
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding partitionThreeBinding(
            DirectExchange ordersByKeyExchange, Queue ordersPartitionThree) {
        return BindingBuilder.bind(ordersPartitionThree)
                .to(ordersByKeyExchange)
                .with("orders.p03");
    }
}
```

Ví dụ chỉ khai báo **một partition** để dễ đọc. Với 8 partition, topology management cần tạo 8 queue/binding tương ứng **từ một cấu hình nhất quán**, không cho nhiều service khai báo lệch queue type hoặc arguments. RabbitAdmin có thể tự provision beans khi được cấu hình, nhưng khai báo lại queue đã tồn tại không tương đương có thể đóng channel với `406 PRECONDITION_FAILED`.

### Spring listener xử lý đồng bộ

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 1
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class PartitionThreeListener {
    private final OrderProjectionService service;

    public PartitionThreeListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.partition.03",
            concurrency = "1",
            ackMode = "AUTO")
    public void handle(OrderEvent event) {
        // Không submit fire-and-forget vào thread pool.
        // Transaction service commit trước khi method return.
        service.applyIfNextVersion(event);
    }
}
```

`OrderEvent` và `OrderProjectionService` là kiểu/lớp nghiệp vụ phải được khai báo trong dự án, và cần cấu hình message converter JSON/schema phù hợp. **Spring acknowledge mode AUTO** thường khiến container gửi ACK sau khi listener return thành công; **khác hoàn toàn AMQP autoAck=true** (no-ack), vốn coi delivery hoàn tất ngay khi broker gửi.

**Lỗi cần tránh:** nếu listener ném `VersionGapException` mà error handler mặc định requeue liên tục, sẽ sinh hot retry loop; nếu `defaultRequeueRejected=false` chuyển message sang DLQ rồi tiếp tục V4, thứ tự có thể bị phá. Với yêu cầu strict order, cần error strategy **pause partition + alert + reconcile**, không dùng một thiết lập retry chung rồi giả định đã giữ thứ tự.

### Nhiều Spring pods có giữ một active consumer không?

Nếu chạy ba pod cùng `@RabbitListener(queues="orders.partition.03")` nhưng queue **không bật SAC**, có thể có ba competing consumers cùng queue và xử lý đồng thời. Với **SAC**, chỉ một consumer active nhận delivery mới từ queue ấy (các consumer còn lại standby), nhưng phải lưu ý error handling, channel restart và database version gate.

Tăng `concurrency` trên cùng queue SAC **không tăng số active consumers** của queue theo mong đợi của competing-consumer mode. Muốn tăng throughput mà vẫn giữ per-key ordering, **tăng số partition** bằng kế hoạch migration đúng, hoặc tối ưu thời gian xử lý và cân bằng keys; không chỉ tăng concurrency trên cùng queue.

## 14. Tính chất FIFO của RabbitMQ và những ngoại lệ thực tế

RabbitMQ thường enqueue/deliver message theo thứ tự xác định trong queue khi các điều kiện bình thường được đáp ứng. Tuy nhiên, một giải pháp đảm bảo **business ordering** phải tách những khái niệm:

| Trường hợp | Ảnh hưởng tới thứ tự quan sát |
| --- | --- |
| Một publisher, một channel, publish tuần tự | Dễ giữ publish order trên đường gửi đó |
| Hai publisher/channels phát cùng aggregate | Broker có thể nhận V2 trước V1 nếu không điều phối |
| Nhiều consumers cùng queue | Delivery có thể được xử lý/ACK khác thứ tự |
| Consumer prefetch >1 và xử lý async | Có thể commit V2 trước V1 |
| Message priority | Message ưu tiên có thể vượt message chờ, không phải FIFO thuần |
| NACK/requeue/connection close | Message có thể được giao lại và vị trí/thứ tự quan sát thay đổi |
| Retry qua TTL/DLX queue riêng | Event quay lại sau khi những version sau đã được giao |
| Publisher retry UNKNOWN | Có thể xuất hiện cùng event nhiều lần hoặc phiên bản cũ đến muộn |
| Quorum leader failover | Có thể gián đoạn giao/confirm và cần replay, không bảo đảm business commit exactly-once |
| Queue purge/delete/TTL/overflow | Một version có thể biến mất, tạo gap vĩnh viễn nếu không có nguồn replay |

**Không áp dụng message priority để sắp thứ tự theo version.** Header/property `priority` biểu diễn mức ưu tiên phân phối theo cơ chế queue, không phải `aggregateVersion`. Một V5 có priority cao hơn V4 **không thể được xem là đúng thứ tự nghiệp vụ** chỉ vì nó được broker giao trước.

### Nếu phải dùng retry queue

Một mô hình phổ biến là:

```mermaid
flowchart LR
    E["orders.by-key"] --> Q[("orders.partition.03")]
    Q -->|"V2 lỗi"| R[("Retry / delayed queue")]
    R -->|"Sau delay"| E
    Q -->|"Trong lúc V2 chờ"| NEXT["V3, V4 vẫn có thể đến"]
```

Nếu consumer ACK/NACK V2 ra khỏi queue chính rồi tiếp tục V3, strict ordering đã bị đe dọa. **Delay queue không giữ một “vị trí chờ” trong queue gốc cho V2.**

Các cách xử lý tùy hợp đồng:

- **Strict:** dừng partition cho đến khi V2 được xử lý hoặc được đánh dấu skip bằng một quyết định bền vững; không áp dụng V3.
- **Version gate:** cho phép delivery V3 đến nhưng từ chối commit khi DB thiếu V2, chuyển sang cơ chế giữ/reconcile không hot loop.
- **Relaxed:** nếu event commutative hoặc có snapshot/version merge an toàn, cho phép xử lý lệch thứ tự theo quy tắc được chứng minh; không gọi đó là strict FIFO.

Nếu một message V2 bị đưa vào DLQ vì schema hỏng, **không coi chuyện “V2 đã được DLQ” là sự kiện V2 đã áp dụng thành công**. Cần có quy trình quyết định replay, bù/sửa dữ liệu hoặc chấp nhận skip với audit trail và chuyển trạng thái version phù hợp.

## 15. Mô hình state machine và xử lý gap an toàn

Các trạng thái điển hình cho một aggregate subscription:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> APPLIED: Nhận expectedVersion
    APPLIED --> READY: COMMIT + ACK
    READY --> DUPLICATE: eventId đã xử lý
    DUPLICATE --> READY: ACK không làm side effect
    READY --> BLOCKED: Nhận version lớn hơn expected
    READY --> BLOCKED: Dữ liệu sai / version conflict
    BLOCKED --> RECONCILE: Tra outbox / DLQ / nguồn gốc
    RECONCILE --> READY: Replay/correction có kiểm soát
    RECONCILE --> BLOCKED: Chưa khôi phục được
```

Điểm bất biến (*invariant*) tại database:

```text
Với mỗi (subscriber, aggregateId):
    lastAppliedVersion chỉ tăng theo version hợp lệ.
    Không có hai commit khác nhau với cùng eventId.
    Không cho version k+1 áp dụng khi version k bắt buộc còn thiếu,
    trừ khi hợp đồng có quy tắc skip/merge được kiểm soát rõ.
```

Thường không cần giữ một distributed lock vô hạn cho một aggregate. DB row version, unique event key và transaction đã cung cấp lớp bảo vệ mạnh nếu side effect ở trong cùng DB. Nếu side effect đi tới HTTP/payment service, cần idempotency key hoặc fencing token hợp đồng đích chấp nhận; **RabbitMQ SAC không tự dừng request của process cũ**.

## 16. Chọn số partition và cân bằng tải

Số partition quyết định mức độ song song **tối đa theo queue** trong mô hình một active worker/partition. Nếu có 8 partition và mỗi worker xử lý tuần tự, về mặt kiến trúc có thể có tối đa **8 luồng consumer áp dụng business event đồng thời**, không phải 8 luồng cho **một order**.

Một ước lượng ban đầu:

\[
N_{\text{cần}} \gtrsim
\left\lceil \frac{\lambda_{\text{input}}\times T_{\text{avg processing}}}
{\rho_{\text{target}}} \right\rceil
\]

trong đó:

- `\lambda_{\text{input}}`: event/giây.
- `T_{\text{avg processing}}`: giây/event khi xử lý tuần tự trên một partition.
- `\rho_{\text{target}}`: mức sử dụng mục tiêu của một worker, ví dụ `0,70` để còn dư địa khi tải tăng.
- `N`: số partition/worker active cần cân nhắc.

Ví dụ workload **160 event/s**, mỗi event mất trung bình **20 ms = 0,020 s**, target utilization `0,70`:

\[
\frac{160\times 0,020}{0,70}
\approx 4,57
\]

Có thể bắt đầu thử **8 partition**, rồi benchmark p95/p99 latency, mức lệch tải giữa các partition, queue depth và bottleneck của DB. Công thức chỉ giúp ước lượng thông lượng trung bình; nó **không tính độ lệch phân phối khóa, message size, retry, quorum replication hoặc hot keys**.

### Một partition đông không làm tổng input trung bình thay đổi

Nếu 80% message thuộc đúng một `accountId` và dùng đúng một partition tuần tự cho khóa đó, tăng từ 8 lên 64 partition **không làm workload của account ấy tự chia thành 64 luồng**. Nó vẫn phải được xử lý tuần tự theo hợp đồng.

| Hiện tượng | Tác động | Cách ứng phó |
| --- | --- | --- |
| **Hot key**: một account phát quá nhiều event | Một partition/aggregate trở thành nút nghẽn | Tối ưu nghiệp vụ, batching an toàn, thay đổi mô hình khóa nếu contract cho phép |
| **Hash skew**: nhiều keys đông cùng vào một partition | Một số queue backlog cao, queue khác rỗng | Tăng partition có migration, đo phân phối thực tế |
| **Head-of-line blocking** | Một message chậm giữ cả partition, các key khác đợi | Timeout downstream, xử lý bước nhỏ, tách nhóm workload |
| **Queue quorum replication chậm** | Publisher confirm và consume latency tăng | Đo disk/network/leader, kiểm tra cluster sizing |
| **DB hot row** | Mọi message cùng khóa tranh lock DB | Tối ưu transaction, chuyển sang mô hình cộng dồn/snapshot nếu phù hợp |
| **Poison message** | Tất cả event sau gap cùng key bị dừng; strict queue có thể chặn cả shard | Quarantine/reconciliation theo key, kế hoạch pause/resume rõ |

### Cân nhắc số queue

Không nên tạo một queue **cho mỗi order** nếu hệ thống có hàng triệu order: số queue, binding, consumer, metadata và chi phí vận hành có thể bùng nổ. **Hash vào một tập queue hữu hạn** thường hợp lý hơn. Đổi lại, nhiều keys sẽ chia sẻ một worker và chia sẻ nguy cơ head-of-line blocking.

Nếu xử lý độc lập thật sự theo account/order, số partition có thể là bội số của số worker đang chạy để có dư địa phân bổ. Nhưng **số queue không phải cứ càng nhiều càng tốt**: quorum replication, binding count, channel/consumer management và monitoring đều tốn tài nguyên.

## 17. Mở rộng từ 8 lên 16 partition: thay đổi hash là migration

Giả sử:

```text
Trước migration:
  partition = hash(orderId) mod 8

Sau migration:
  partition = hash(orderId) mod 16
```

Nhiều order sẽ được route tới queue khác. Khi hai phiên bản publisher cùng tồn tại trong rolling deployment, có thể xảy ra:

```text
Publisher cũ: Order-125 V10 -> orders.partition.03
Publisher mới: Order-125 V11 -> orders.partition.11

Hai queue có active consumer riêng.
Nếu V11 commit trước V10 => phá thứ tự theo orderId.
```

**Không chỉ sửa `PARTITION_COUNT=16` rồi rolling restart tất cả pods.** Một migration bảo đảm thứ tự cần một ranh giới chuyển quyền có kiểm soát.

### Phương án migration dừng ngắn có thể chấp nhận

1. **Chuẩn bị topology mới** `orders.v2.by-key` và `orders.v2.partition.00..15`, không đụng queue đang có message; kiểm tra binding, permissions, queue type và resource capacity.
2. **Đóng băng hoặc tạm dừng phát publish mới có thứ tự** (event vẫn được lưu vào outbox) và ghi watermark/epoch chuyển phiên.
3. **Chờ hệ thống v1 drain** những event đã publish tới điểm nhất quán, gồm in-flight confirms, consumer ACK/business commit, retry/DLQ và những event gap cần đối soát. Queue ready=0 **chưa đủ** nếu vẫn còn unacked hoặc outbox UNKNOWN.
4. **Đối soát phiên bản cuối** của các aggregate đang hoạt động với source of truth; xử lý gap/quarantine còn tồn.
5. **Chuyển atomically cấu hình dispatch** sang `routingVersion=2`, cùng số partition và hash contract mới; publisher không được đồng thời phát cùng aggregate trên v1 và v2.
6. **Mở lại dispatch** từ outbox tại checkpoint đã chốt. Consumer v2 tiếp tục từ lastAppliedVersion đã lưu ở DB.
7. **Theo dõi các chỉ số post-cutover**: gaps, late duplicates, queue backlog, outbox lag và phần mềm cũ còn kết nối.

Phương án này có thể gây gián đoạn ngắn đối với đường gửi nhưng dễ kiểm chứng. Nó không yêu cầu xóa dữ liệu queue cũ hay cố tình bỏ message.

### Migration không downtime: cần thêm giao thức ownership/fencing

Đối với hệ thống không cho phép dừng, có thể lập kế hoạch per-key migration bằng một bảng mapping/routingVersion và **lease/epoch**:

```text
aggregate_partition_ownership:
  aggregateId
  routingVersion
  targetPartition
  epoch
  lastDispatchedVersion
  lastCommittedVersion
  migrationState
```

Chỉ một dispatcher có **epoch hợp lệ** được phát event của aggregate; consumer kiểm tra version/epoch khi áp dụng; cutover cho từng aggregate chỉ được thực hiện sau khi đã khóa hoặc fence đường cũ. **Đây là bài toán điều phối phân tán**, đòi hỏi thiết kế/test riêng chứ không được đảm bảo chỉ bằng direct exchange hoặc SAC.

### Consistent hashing có giải quyết hoàn toàn rebalancing không?

Consistent hashing/rendezvous hashing có thể **giảm tỷ lệ keys phải chuyển shard** khi thay đổi tập partition so với `hash mod N`, nhưng không làm migration trở nên “vô hình”. Một key được chuyển shard vẫn có nguy cơ có message ở **cả queue cũ và mới** nếu không thực hiện drain/fencing. Cũng cần đối chiếu thuật toán, số partition thực tế, weights và phiên bản ở tất cả publisher.

## 18. Đường gửi đáng tin cậy để tránh gap do mất event

Nếu event V2 bị mất trước khi vào queue, consumer nhận V3 sẽ phát hiện gap và dừng. Để giảm xác suất tình huống này, phải bảo vệ nhiều chặng:

| Ranh giới | Cơ chế | Điều chưa được bảo đảm |
| --- | --- | --- |
| DB Order → outbox | **Transactional outbox** cùng DB commit | Không đảm bảo event đã tới RabbitMQ ngay |
| Outbox → exchange | **Publisher confirms**, trạng thái UNKNOWN và retry | Confirm ACK không bằng consumer commit |
| Exchange → queue partition | Direct binding, `mandatory=true` và return callback | Mandatory chỉ chứng minh có ít nhất một queue đích, không nhất thiết đúng queue nếu topology sai |
| Queue storage | Durable queue/persistent message; quorum khi cần replication | Không cứu dữ liệu bị purge, expire hoặc ACK sai |
| Queue → consumer | Manual/container-managed ACK, prefetch giới hạn, SAC khi cần failover | Redelivery có thể xảy ra |
| Consumer → DB | Transaction version gate, processed-event unique key | Không tự bảo vệ external API side effects |
| Lỗi cố định | DLQ/quarantine + pause/reconcile | DLQ không đồng nghĩa version đã được áp dụng |

**Publisher confirmations không phải công cụ kiểm soát thứ tự của nhiều producer đồng thời.** Nó cho biết broker đã xác nhận publish attempt. Nếu một outbox dispatcher cho cùng aggregate có nhiều event outstanding, code vẫn phải kiểm soát thứ tự phát và consumer phải bảo vệ version.

### Ví dụ một publish V2 có confirm UNKNOWN

```mermaid
sequenceDiagram
    participant O as Outbox
    participant P as Publisher
    participant Q as Partition queue
    participant C as Ordered consumer
    participant DB as Projection DB
    O->>P: Event V2, eventId=evt-v2
    P->>Q: basic.publish(V2)
    Q--xP: Confirm mất do connection lỗi
    Note over P: UNKNOWN không có nghĩa chưa gửi
    P->>Q: Retry V2 cùng eventId
    Q->>C: Delivery V2 (attempt đầu)
    C->>DB: COMMIT version 2 + processed(evt-v2)
    C-->>Q: basic.ack
    Q->>C: Delivery V2 (attempt retry)
    C->>DB: Thấy evt-v2 đã xử lý
    C-->>Q: basic.ack không tạo effect mới
```

Khi một version được publish lại, message duplicate có thể xuất hiện trước hoặc sau các version kế tiếp trong queue. **Đảm bảo ứng dụng không apply lại** là nhiệm vụ của consumer idempotency/version gate.

## 19. Tác vụ kéo dài và nguy cơ chặn cả partition

Nếu consumer xử lý một video render mất 30 phút trên `orders.partition.03`, mọi message của các order khác cũng cùng partition có thể chờ. Nếu acknowledgement timeout được bật cho queue type/version đang sử dụng, delivery lâu chưa ACK còn có thể bị thu hồi; một worker khác nhận lại message trong khi worker cũ chưa dừng side effect.

Giải pháp không phải luôn tăng prefetch từ 1 lên 100, bởi điều đó có thể khiến commit order bị đảo. Cân nhắc:

- **Tách command khởi tạo job và tác vụ nền**: ghi job vào durable job store rồi ACK sau khi commit, worker riêng xử lý với checkpoint/lease/fencing.
- **Bước nhỏ**: mỗi sự kiện mô tả một bước có transaction và state transition rõ, ACK sau khi bước được lưu.
- **Chọn khóa tuần tự hóa hẹp hơn nếu được nghiệp vụ cho phép**: ví dụ từng `documentId` thay vì toàn bộ `tenantId`, nhưng cần rà lại phụ thuộc chéo.
- **Timeout downstream rõ ràng**: tránh một HTTP call vô hạn giữ cả partition.
- **Các queue riêng cho workload nặng**: không trộn batch xử lý giờ với cập nhật trạng thái cần latency thấp nếu cùng ordering domain không thực sự bắt buộc.

Nếu bắt buộc một aggregate có thứ tự tuyệt đối và một job mất nhiều giờ, không có mẹo RabbitMQ nào vừa cho chạy song song tùy ý vừa giữ nguyên thứ tự commit mà không có sự phối hợp ở tầng nghiệp vụ.

## 20. Quan sát thứ tự: đừng chỉ nhìn queue depth

Các metrics và chứng cứ nên có:

| Metric/tín hiệu | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| `partition_queue_ready{partition}` | Backlog chưa được giao | Thông lượng consumer thấp hoặc hot shard |
| `partition_queue_unacked{partition}` | Delivery đang chờ ACK | Prefetch/worker chậm; ACK bị kẹt |
| `partition_active_consumer{partition}` | Partition có active theo SAC | Lỗi standby/failover, queue unavailable |
| `aggregate_version_gap_total` | Số lần nhận version > expected | Producer disorder, mất event, replay sai |
| `aggregate_version_conflict_total` | Event/version không khớp lịch sử | Duplicate không hợp lệ hoặc bug producer |
| `aggregate_duplicate_delivery_total` | Event ID đã xử lý được giao lại | ACK mất, publisher retry, failover |
| `aggregate_out_of_order_commit_total` | Số commit vi phạm version rule | **Phải bằng 0** nếu contract strict và gate hoạt động |
| `partition_processing_seconds` p95/p99 | Thời gian xử lý message ở shard | Nút nghẽn DB/API, head-of-line |
| `partition_oldest_message_age` | Tuổi backlog của shard | Một partition bị chặn lâu |
| `producer_outbox_oldest_age` | Event nguồn chưa được phát/confirm | Ordering dispatcher kẹt hoặc broker lỗi |
| `partition_mapping_version` | Routing version đang dùng trên publisher | Rolling migration lệch cấu hình |
| `retry_or_dlq_pending_by_partition` | Event lỗi đang chờ khôi phục | Gap V2 làm V3/V4 không thể tiếp tục |

Các tên metrics là **đề xuất cho ứng dụng**, không phải tất cả có sẵn trên RabbitMQ. RabbitMQ Management/Prometheus có thể cung cấp queue depth, publish/consume rates, consumer/connection state và tài nguyên broker; **thứ tự commit theo aggregateId phải đo bằng trạng thái nghiệp vụ**.

### Hai SLI mẫu

**Tỷ lệ xử lý đúng thứ tự ở system of record:**

\[
\operatorname{orderingCompliance}
= 1 - \frac{\#\text{invalid version commits}}
{\#\text{all business commits for ordered aggregates}}
\]

Với hợp đồng strict, số `invalid version commits` phải bằng 0 trong phạm vi transaction gate được kiểm soát. Nếu hệ thống không có log audit hoặc kiểm tra version, metric 0 chỉ vì **không đo được** không phải bằng chứng thành công.

**Tuổi gap còn mở:**

```text
order-125: lastAppliedVersion=7
receivedVersion=9
expectedVersion=8
gapDetectedAt=10:00:00Z
currentTime=10:05:00Z
gapAge=5 phút
```

Gap age giúp phát hiện **một partition đang bị chặn** ngay cả khi broker vẫn hoạt động và một số queue khác đang có throughput bình thường.

### Không đưa aggregateId làm metric label

Nếu có hàng triệu `orderId`, không dùng mỗi ID làm label Prometheus/metrics backend; cardinality tăng cực lớn và có thể lộ dữ liệu nhạy cảm. Ghi `eventId`/`aggregateId` trong log/tracing/DB đối soát đã kiểm soát quyền, còn metrics gắn nhãn hữu hạn: `partition`, `service`, `eventType`, `result`, `routingVersion`.

## 21. Runbook: nhận V5 khi database mới ở V3

Giả sử listener của `orders.partition.03` đọc event `order-125 V5` nhưng DB mới lưu V3:

1. **Tạm dừng áp dụng** V5 cho aggregate/partition theo policy strict; không ACK V5 như một thành công nghiệp vụ.
2. **Lấy bằng chứng từ DB**: lastAppliedVersion, danh sách processed-event IDs, transaction logs/version.
3. **Tìm V4 tại producer**: Order DB có commit V4 không? Có outbox event V4? Trạng thái publish confirm/return/UNKNOWN nào?
4. **Kiểm tra routing**: hàm hash, chuẩn hóa khóa, routing version, exchange, binding, vhost. V4 có thể bị route sang queue khác do config drift.
5. **Kiểm tra queue và retry**: `messages_ready`, `messages_unacknowledged`, consumer status, DLQ/retry queues và TTL/delivery limits. V4 có thể đang bị chờ hoặc bị dead-letter.
6. **Kiểm tra producer ordering**: nhiều outbox dispatchers/channels có gửi V5 trước V4 không? Có retry V4 sau V5 không?
7. **Xem tác động lỗi**: queue có SAC không? Có consumer khác vẫn tiếp tục nhận V6/V7 và tạo gap lớn hơn không?
8. **Khôi phục V4 có kiểm soát** từ nguồn hợp lệ, cùng event ID và version, chỉ sau khi đã xác minh idempotency và thứ tự replay.
9. **Xác minh DB ở V4 rồi V5**, không chỉ thấy queue ready giảm. Nếu không thể phục hồi V4, cần quyết định skip/correction có audit và quy tắc nghiệp vụ rõ.
10. **Mở lại partition**, theo dõi gap age, duplicate attempts, backlog drain và kết quả người dùng.

### Lệnh quan sát broker

```bash
# Vhost / chỉ là ví dụ; thay bằng vhost thật.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Kiểm tra 8 queue và số consumer, ready, unacked.
rabbitmqctl list_queues -p / name type arguments consumers messages_ready messages_unacknowledged

# Xem consumer registrations, connections và trạng thái cluster.
rabbitmqctl list_consumers -p /
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột và cú pháp CLI có thể khác theo RabbitMQ release; kiểm tra tài liệu lệnh đang chạy. Không `purge` hoặc xóa queue có backlog production chỉ vì muốn “giải quyết” gap.

## 22. Bảng lựa chọn kiến trúc theo yêu cầu

| Yêu cầu | Cách tiếp cận | Lưu ý |
| --- | --- | --- |
| Mỗi job độc lập, cần throughput cao | Competing consumers thông thường | Không cam kết thứ tự commit |
| Cần giữ thứ tự theo `orderId` | Stable hash → partition queues → 1 active/partition → DB version gate | Mỗi order chỉ vào một shard tại một thời điểm |
| Cần 1 active consumer và standby | Queue SAC | Cần idempotency khi failover |
| Cần queue chịu lỗi node | Quorum queue khi phù hợp | Không thay thế version gate; quorum availability phụ thuộc majority |
| Cần audit và billing cùng nhận event | Hai **nhóm queue** bind từ exchange, mỗi nhóm shard riêng | Mỗi subscriber có ordering/dedup riêng |
| Một account cực nóng | Tối ưu aggregate processing hoặc đổi domain partitioning contract | Không thể bẻ cùng một invariant rồi vẫn tuyên bố strict |
| Cần retry V2 nhưng không cho V3 vượt | Pause/gap reconciliation hoặc workflow sequencing | DLX/delay không tự giữ vị trí queue |
| Đổi 8 → 16 partition | Versioned routing + drain/fence + đối soát | Rolling đổi `N` trực tiếp có thể đảo thứ tự |
| Tác vụ hàng giờ nhưng event cập nhật nhanh | Durable job handoff + ordered state machine | Không giữ một delivery unacked vô hạn |
| Cần thứ tự tuyệt đối trên toàn hệ thống | Xem lại transaction/log sequencing toàn cục | Nhiều queue độc lập không tạo một global order |

## 23. Bài thực hành

### Lab A — So sánh competing consumers với một active

1. Trên vhost lab, tạo queue `ordering.lab` và publish các event V1..V20 cho cùng một key.
2. Chạy hai consumers độc lập, mỗi consumer có tốc độ xử lý khác nhau.
3. Ghi lại thứ tự **delivery** và thứ tự **DB commit**, không chỉ thứ tự in log.
4. Bật cơ chế một active (tạo queue SAC mới nếu cần), `prefetch=1` và xử lý đồng bộ.
5. So sánh kết quả; giải thích vì sao ngay cả SAC vẫn cần version gate sau retry/failover.

### Lab B — Kiểm thử hàm băm

1. Cài `OrderPartitionRouter` với `partitionCount=8`.
2. Tạo ít nhất 1.000 order IDs synthetic.
3. Chạy cùng bộ test vector nhiều lần và trong nhiều service/language nếu có.
4. Chứng minh **cùng key luôn cho cùng queue**; kiểm tra ký tự hoa/thường, UTF-8, khoảng trắng và tenant key.
5. Đo sự phân bố khóa giữa 8 partition; không suy chắc phân phối đồng đều nếu workload lệch.

### Lab C — Producer hai channel tạo V2 trước V1

1. Đưa V1 và V2 của một order vào outbox, có event ID và version riêng.
2. Dùng hai publisher workers; cố ý trì hoãn V1 trong lab để V2 publish trước.
3. Xác minh cả hai event route vào **cùng partition queue**.
4. Quan sát consumer sequence gate **không commit V2 trước V1**.
5. Bổ sung per-key dispatcher để V1 được xử lý đúng trước V2.

### Lab D — ACK mất và event được giao lại

1. Consumer nhận V3 rồi commit DB cùng processed-event marker.
2. Ngắt channel/connection **trước khi broker nhận ACK** trên môi trường thử nghiệm.
3. Cho consumer khác hoặc standby SAC nhận redelivery.
4. Xác minh không tạo thêm effect, `lastAppliedVersion` vẫn đúng.
5. Ghi nhận duplicate delivery không đồng nghĩa duplicate business effect.

### Lab E — Retry V2 và V3 đang chờ

1. Tạo V1,V2,V3; khiến V2 tạm thời lỗi.
2. Đưa V2 vào retry queue có delay, trong khi V3 vẫn có thể tới consumer.
3. Kiểm tra version gate **từ chối áp dụng V3** khi V2 chưa commit.
4. Thiết kế pause/reconcile phù hợp, khôi phục V2 rồi mới tiếp tục V3.
5. So sánh với cách ACK V2 rồi tiếp tục V3 không kiểm tra version; ghi rõ rủi ro.

### Lab F — Quorum + SAC failover

1. Tạo partition quorum queue mới bật SAC trên cluster lab thích hợp.
2. Đăng ký hai consumers cho cùng một partition, kiểm tra chỉ một active.
3. Publish các event của hai order IDs; quan sát concurrency giữa các partition khác nhau.
4. Dừng active connection khi còn delivery chưa ACK; xem redelivery và version gate.
5. Kiểm thử queue availability khi một node lỗi trong phạm vi cluster lab được phép; không gây failover production.

### Lab G — Hot key và head-of-line

1. Tạo 1.000 event cho một `orderId` và 1.000 event rải trên nhiều orders.
2. Cố ý làm sự kiện của hot key xử lý chậm.
3. Đo p95/p99 processing, backlog theo partition và thời gian hoàn thành của những keys khác chung shard.
4. Tăng partition ở một môi trường thử nghiệm **bằng topology mới**; so sánh kết quả mà không làm hỏng thứ tự theo key.

### Lab H — Migration routing version

1. Dùng N=4 để ghi 100 events theo nhiều aggregates.
2. Thiết kế version 2 với N=8 và exchange/queue names khác nhau.
3. Tạm dừng outbox dispatcher, drain và đối soát v1 rồi chuyển sang v2.
4. Publish thêm events cùng aggregate ID, xác nhận lastAppliedVersion không bị đảo/gap.
5. Mô phỏng rolling migration **sai** trong lab để minh họa rủi ro cùng key đi cả hai queue.

### Lab I — Mandatory returns và routing drift

1. Bỏ một binding trong topology lab.
2. Publish với `mandatory=true` và publisher confirms.
3. Quan sát `basic.return` cùng khả năng nhận confirm ACK.
4. Sửa binding và retry **cùng event ID**, không tạo event mới không nhận diện được.
5. Kiểm tra consumer version gate để bảo đảm thứ tự được khôi phục.

### Lab J — Snapshot/correction khi thiếu sự kiện

1. Giả lập thiếu V4 và producer đã hết retention của outbox V4.
2. Xác định liệu system of record có thể cung cấp snapshot/version đáng tin cậy không.
3. Thiết kế một **sự kiện correction/snapshot có hợp đồng riêng** thay vì ngụy tạo V4 không có bằng chứng.
4. Chỉ cập nhật lastAppliedVersion sau transaction kiểm chứng và audit.
5. Đánh dấu các event tới sau có thể tiếp tục hợp lệ; ghi đầy đủ nguyên nhân skip và tác động.

## 24. Câu hỏi tự kiểm tra

1. “Thứ tự đúng” trong RabbitMQ khác “thứ tự commit đúng” như thế nào?
2. Vì sao nhiều competing consumers cùng queue có thể commit V2 trước V1 dù delivery M1 trước M2?
3. Một consumer với `prefetch=10` đẩy việc sang thread pool có bảo đảm thứ tự commit không?
4. Nếu mọi event của cùng order cần tuần tự, nên hash `orderId` hay `eventId`?
5. Direct exchange cùng routing key có tự bảo đảm V1 được publish trước V2 không?
6. Tại sao cần chuẩn hóa khóa và định nghĩa stable hash cross-language?
7. Điều gì xảy ra nếu thay `hash(key) mod 8` bằng `hash(key) mod 16` trong khi nhiều publishers cũ/mới đang chạy?
8. Tại sao `x-single-active-consumer` là thuộc tính queue, không phải distributed lock nghiệp vụ?
9. Khi active consumer mất connection sau DB commit nhưng trước ACK, message có thể được giao lại không?
10. Sequence gate nên làm gì nếu nhận V5 nhưng lastAppliedVersion mới bằng 3?
11. Có được tự ACK event version cũ nếu chưa xác minh event ID đã từng xử lý không?
12. Vì sao processed-event marker phải commit trong cùng transaction với thay đổi nghiệp vụ?
13. Làm thế nào optimistic locking và unique constraints ngăn hai workers cùng commit version 2?
14. Nếu V2 bị đưa vào retry queue có TTL, V3 có thể vượt lên không?
15. Message priority có đại diện cho aggregate version không?
16. Publisher confirm ACK có chứng minh consumer đã commit đúng thứ tự không?
17. Nhiều orders cùng shard có thể gây head-of-line blocking thế nào?
18. Tăng partition có luôn giải quyết một hot key chiếm 80% traffic không?
19. Mất quorum majority khác việc active consumer SAC rời queue thế nào?
20. Khi migrating partition count, cần drain/đối soát những trạng thái nào ngoài `messages_ready`?
21. Vì sao cần giữ `eventId` ổn định khi publisher retry một attempt UNKNOWN?
22. Nếu một external API không hỗ trợ transaction chung với DB, cần cơ chế gì để tránh side effect trùng sau failover?
23. Những metrics nào mới chứng minh **business commit** không đảo thứ tự, thay vì chỉ queue depth?
24. Khi nào có thể chấp nhận xử lý lệch thứ tự bằng cơ chế merge/commutative operations?

## 25. Tài liệu tham khảo

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): thứ tự trong queue, vòng đời queue và các đặc điểm định tuyến/giao message.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, failover và giới hạn của lựa chọn active.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, manual ACK, redelivery và publisher confirms.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout exchange, bindings và routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication/consensus, single-active consumers, delivery/retry và giới hạn bảo đảm.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): chuyển dead-letter, routing và các nguy cơ khi retry message.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi mạng, phục hồi publisher/consumer và mô hình at-least-once.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, threading, automatic recovery và consumer code.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, container, concurrency và acknowledgement.

## 26. Ghi nhớ

**Giữ thứ tự theo khóa nghiệp vụ bằng phân luồng queue nghĩa là cùng một `aggregateId` phải đi qua một đường xử lý tuần tự, trong khi các aggregate khác được phép chạy song song trên các partition khác.** Bước đầu là route theo **stable hash(key) → direct exchange → một partition queue**, sau đó dùng **một active consumer + xử lý đồng bộ + prefetch nhỏ** cho mỗi partition.

Nhưng **hash đúng chỉ là điều kiện cần**. Producer phải lưu và phát event cùng aggregate theo `version` hợp lệ, còn consumer phải **kiểm tra version và eventId trong cùng transaction với business effect**. Publisher confirms, quorum queue, SAC và consumer ACK cải thiện độ tin cậy theo từng tầng nhưng **không tự mang lại exactly-once hoặc thứ tự commit tuyệt đối** khi retry/redelivery/failover xảy ra.

Khi V3 đến trước V2, đừng âm thầm xử lý hoặc ACK rồi bỏ qua: cần **sequence gate, pause/reconciliation và nguồn replay đáng tin cậy**. Khi thay số partition, hãy coi đó là **migration có drain/epoch/fencing**, không phải thay một hằng số. Cùng với metrics về version gaps, duplicate effects, backlog theo shard và hot keys, đây là nền tảng để xây dựng hệ thống RabbitMQ vừa mở rộng được throughput, vừa bảo vệ đúng thứ tự những thay đổi nghiệp vụ quan trọng.
