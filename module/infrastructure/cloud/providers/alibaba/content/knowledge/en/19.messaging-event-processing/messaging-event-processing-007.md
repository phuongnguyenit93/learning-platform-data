# Thứ tự xử lý và phạm vi bảo đảm ordering trên Alibaba Cloud

Trong ứng dụng thương mại điện tử, một đơn hàng có thể phát ra các sự kiện **ORDER_CREATED → PAYMENT_CONFIRMED → SHIPPED → DELIVERED**. Nếu hệ thống nhận **SHIPPED** trước **PAYMENT_CONFIRMED**, trạng thái đơn hàng, email và tồn kho có thể sai. Tuy nhiên, việc dùng một message broker không tự động tạo ra một thứ tự toàn cục đúng với thời điểm các sự kiện xảy ra. Broker phân tán được thiết kế để **nhận tải cao, dự phòng và phục hồi lỗi**; thứ tự chỉ được bảo đảm trong **phạm vi và điều kiện** mà từng dịch vụ công bố.

Bài thuộc chương **Nhắn tin và xử lý sự kiện** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Bối cảnh là triển khai Spring Boot trên ECS/ACK/Function Compute với **ApsaraMQ for RocketMQ, ApsaraMQ for Kafka, Simple Message Queue (formerly MNS), ApsaraMQ for RabbitMQ, EventBridge**, kết nối RDS/PolarDB, OSS và các nền tảng phân tích. Mục tiêu là thiết kế **ordering đủ đúng cho nghiệp vụ nhưng không hy sinh vô ích khả năng mở rộng, quan sát, bảo mật và chi phí**.

> **Phạm vi đến tháng 11/2026:** tài liệu phân biệt rõ **RocketMQ 5.x và 4.x**, **Alibaba Cloud Kafka Cloud Storage và Local Storage**, **SMQ FIFO giới hạn region**, **RabbitMQ Single Active Consumer** và **EventBridge event bus/event stream**. Khả năng cung cấp, edition, API/SDK, region, message types, limits và phí có thể khác theo thời điểm. Tên topic, queue, order ID, thông số tải và credentials trong ví dụ đều là **minh họa**; chỉ thao tác với tài nguyên lab được phê duyệt.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thứ tự phát sinh nghiệp vụ, thứ tự publish, thứ tự broker lưu, thứ tự delivery, thứ tự xử lý và thứ tự commit side effects**.
2. Giải thích tại sao **FIFO toàn topic** khác **FIFO theo MessageGroup, Kafka partition hoặc SMQ MessageGroupId**, và tại sao EventBridge fan-out không tự có total order.
3. Xác định điều kiện của **RocketMQ 5.x FIFO**: FIFO topic, stable message group, single/serialized producer, ordered consumer group, xử lý/ACK tuần tự.
4. Phân biệt **RocketMQ 4.x sharding key** với cơ chế **MessageGroupHash của 5.x**; biết rủi ro nâng cấp và phối hợp retry.
5. Thiết kế producer **Kafka key/partition** và chọn **Local Storage Partitionally Ordered Message** nếu thực sự cần strict broker-failure ordering trên Alibaba Cloud Kafka.
6. Nhận biết **SMQ FIFO queue/topic**, phạm vi region hỗ trợ và visibility timeout; biết RabbitMQ cần **Single Active Consumer** để bảo đảm trật tự delivery.
7. Xây dựng **event sequence/version, transactional outbox, idempotent consumer, state machine và optimistic concurrency** để bảo vệ tính đúng nghiệp vụ khi bị duplicate, retry, replay hoặc out-of-order.
8. Lập kế hoạch **poison message, head-of-line blocking, DLQ, backlog, hot key, partition scaling** và khả năng phục hồi.
9. Kiểm thử các invariant bằng **fault injection**, đo p95/p99, per-group lag, replay correctness, dropped/skipped events và TCO.

## 2. Thứ tự nào đang được bảo đảm?

Một thông điệp đi qua nhiều mốc:

~~~text
Business transaction commit
  → Producer tạo event
  → Producer gửi request đến broker
  → Broker nhận và lưu message
  → Broker phân phối tới consumer
  → Handler bắt đầu xử lý
  → Side effect được commit trong DB/dịch vụ ngoài
  → Consumer ACK/commit offset
~~~

**Cùng thứ tự ở một mốc không suy ra cùng thứ tự ở tất cả các mốc khác.**

| Tầng ordering | Ví dụ | Tại sao có thể khác tầng bên cạnh? |
| --- | --- | --- |
| **Business/causal order** | Đơn hàng phải được tạo trước khi có thể giao | Event time của nhiều máy không đáng tin nếu clock skew |
| **Source DB commit order** | RDS commit transaction A trước B | Hai instance dịch vụ có thể đọc outbox/CDC không cùng thời điểm |
| **Producer send order** | Producer gửi E1 rồi E2 tuần tự | Multiple producers/multiple threads có thể tranh đua |
| **Broker append/store order** | Broker lưu E2 vào partition trước E1 | Network, producer retries, routing, broker failover |
| **Delivery order** | Consumer thấy E1 trước E2 | Batching, rebalance, retry, multiple consumers |
| **Processing start order** | Handler bắt đầu E1 trước E2 | Async workers có thể chạy xen kẽ |
| **Side-effect commit order** | SQL UPDATE E2 commit trước E1 | E1 gọi dịch vụ chậm, transaction bị lock/retry |
| **ACK/offset order** | E2 ACK trước E1 | Auto-commit/parallel handler khiến crash và replay sai |

### 2.1 Một lỗi thường xảy ra

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant MQ as Message Broker
    participant C as Consumer
    participant DB as Order DB
    P->>MQ: E1 PAYMENT_CONFIRMED
    P->>MQ: E2 SHIPPED
    MQ->>C: Deliver E1
    MQ->>C: Deliver E2
    C-->>DB: Async task E1 (slow)
    C->>DB: Async task E2 (fast)
    DB-->>C: E2 committed first
    DB-->>C: E1 committed later
~~~

Broker đã **deliver đúng** nhưng ứng dụng **xử lý/commit sai**. Vì vậy “ordered delivery” chỉ là một điều kiện của **end-to-end ordered effects**.

### 2.2 Ba khái niệm khác nhau

- **FIFO:** các message thuộc một phạm vi được phục vụ theo thứ tự broker/producer đã xác định.
- **At-least-once delivery:** một message có thể được gửi lại sau lỗi, nên có thể xử lý **hơn một lần**.
- **Exactly-once business effect:** một thay đổi nghiệp vụ chỉ được áp dụng hiệu quả đúng một lần, thường phải kết hợp **idempotency, transaction, unique key hoặc version guard**; không thể suy ra từ FIFO một mình.

Một broker có thể bảo đảm **FIFO per group nhưng vẫn có duplicate**. Ví dụ message version=2 được deliver đúng sau version=1 nhưng được redeliver lần hai vì ACK mất; consumer vẫn phải phát hiện version=2 đã áp dụng.

## 3. Phạm vi ordering: toàn cục, partition, group hay entity?

Thứ tự cần được mô tả cùng **scope** và **failure assumptions**.

| Scope | Ý nghĩa | Trường hợp phù hợp | Nhược điểm |
| --- | --- | --- | --- |
| **Global total order** | Tất cả message trên một stream tuân thủ một thứ tự | Matching engine chuyên biệt, audit sequencer | Thường cần serialization/bottleneck trung tâm |
| **Topic/queue FIFO toàn phần** | Delivery theo thứ tự lưu trong một queue | RabbitMQ Single Active Consumer trong giới hạn phù hợp | Consumer concurrency thấp |
| **Partition order** | Mọi record trong một partition có log order | Kafka key → partition | Không có thứ tự giữa các partitions |
| **MessageGroup/MessageGroupId** | Mỗi nhóm tuần tự; nhóm khác có thể chạy song song | RocketMQ 5.x, SMQ FIFO | Hot group bị chặn bởi một message lỗi |
| **Business entity version** | Version trên cùng order/account tăng đơn điệu | Order status, CDC projection | Phải có source version và nơi kiểm tra |
| **Causal partial order** | Chỉ yêu cầu một số dependency đi trước | Microservices phát event nhiều topic | Cần correlation/dependency và state machine |
| **No order** | Mọi event độc lập | Gửi email/metrics không phụ thuộc trước sau | Tối ưu throughput và tính đàn hồi |

**Không mặc định thứ tự giữa hai đơn hàng A và B.** Nếu mỗi order độc lập, đặt group theo **order ID** cho phép đơn A xử lý tuần tự nhưng đơn B vẫn chạy song song.

### 3.1 Ma trận sản phẩm Alibaba Cloud

| Sản phẩm/mode | Scope được công bố | Điều kiện đặc biệt | Không nên kỳ vọng |
| --- | --- | --- | --- |
| **RocketMQ 5.x FIFO** | **MessageGroup** | FIFO topic + producer gửi tuần tự + consumer group ordered | Total order trên mọi message của topic |
| **RocketMQ 4.x ordered** | Sharding key/queue | Chọn queue theo cùng sharding key, ordered listener | Tự động giống API MessageGroupHash 5.x |
| **ApsaraMQ for Kafka Normal** | Key vào partition, thông thường theo append order | Cloud Storage, failover có thể gây reordering nhỏ | Strict ordering qua mọi broker failure |
| **Kafka Partitionally Ordered** | **Partition**, kể cả broker failure | Local Storage (Professional Edition), ordering vs availability trade-off | Strict total order qua partitions |
| **SMQ FIFO** | **MessageGroupId** | FIFO queue/topic, FIFO DLQ; hỗ trợ region bị giới hạn | FIFO với Standard Queue/Topic |
| **ApsaraMQ RabbitMQ ordered** | **Queue** được tiêu thụ bởi một active consumer | x-single-active-consumer=true, edition hỗ trợ | Parallel handlers vẫn commit theo thứ tự |
| **EventBridge event bus** | Event routing/fan-out không có total order được mặc định công bố | Rules + targets + retries | Một thứ tự nhất quán xuyên nhiều target |
| **EventBridge event stream** | High-throughput 1:1 ordered-data pipeline | Đánh giá source/target và connector-specific semantics | Broker/source/handler nào cũng cùng guarantee |

Trong **SMQ FIFO**, tài liệu 09/2026 liệt kê **China (Hangzhou), China (Shanghai), China (Shenzhen)** là các region đang hỗ trợ; muốn dùng region khác cần yêu cầu mở tính năng. **Không mặc định FIFO đã có ở Singapore.** Với lab Singapore hãy chọn dịch vụ/edition hỗ trợ tại region thật. [SMQ Ordered Message](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message).

## 4. Chọn ordering key theo bất biến nghiệp vụ

**Ordering key** quyết định entity nào phải xử lý tuần tự. Chọn sai tạo **đơn vị khóa quá rộng**, hot partitions hoặc sai trật tự vì một entity bị chia làm nhiều groups.

| Nghiệp vụ | Key hợp lý | Key thường không tốt | Lý do |
| --- | --- | --- | --- |
| Order state | **orderId** | constant='all-orders' | Mọi trạng thái một order phải nối tiếp |
| Wallet/account balance | **accountId** hoặc ledger key | transactionId | Nhiều giao dịch cùng account cần serialize/atomic ledger |
| Device sequence | **deviceId** | eventType | Cùng device không được tách theo loại telemetry |
| User profile CDC | **userId** | region duy nhất | Các update của một user cần version order |
| Per-product stock | **skuId** | toàn bộ storeId | Hot SKU cần guard, nhưng khóa toàn store quá rộng |
| Notification độc lập | Có thể **không cần order** | Một global lock | Không mua FIFO khi không có business invariant |

**Đừng thay orderId bằng userId chỉ vì dễ lấy:** một user có thể có hàng trăm orders độc lập; group theo userId làm một order chậm chặn các order khác.

### 4.1 Phân tích độ hạt

~~~text
order-1001:
  E1 CREATED
  E2 PAID
  E3 SHIPPED
  E4 DELIVERED

order-1002:
  E1 CREATED
  E2 CANCELLED

Desired:
  order-1001: E1 → E2 → E3 → E4
  order-1002: E1 → E2
  Không yêu cầu order-1001 E2 trước order-1002 E1.
~~~

**Throughput tổng** có thể tăng khi có nhiều groups độc lập, nhưng **một group đơn lẻ vẫn được xử lý tuần tự**. Số lượng group/partition và độ lệch tải quan trọng hơn chỉ có bao nhiêu consumer Pods.

### 4.2 Ordering key khác message ID và tracing key

- **MessageGroup/MessageGroupId/partition key:** ràng buộc đường đi và phạm vi ordering.
- **Event ID:** danh tính của một logical business event để dedup/idempotence.
- **Broker message ID:** danh tính record do broker gán, hữu ích tracing nhưng **không luôn là business idempotency key** khi producer retry/publish lại.
- **Correlation/trace ID:** nối chuỗi request qua microservices, không xác định order.
- **Entity version/sequence:** số thứ tự nghiệp vụ để phát hiện thiếu, trùng, đảo thứ tự.

Không dùng **random UUID cho mỗi message** làm ordering key nếu mục tiêu là giữ **mọi sự kiện của cùng một order** cùng nhóm.

## 5. Cần tạo thứ tự từ nguồn, không chỉ từ broker

Tài liệu RocketMQ 5.x nêu ba điều kiện cho production order: **same MessageGroup, single producer, serial sending**. Nếu hai producer ở hai AZ cùng publish một orderId, network latency có thể làm event thứ hai đến broker trước event thứ nhất. Broker không biết sự kiện nào đáng lẽ đứng trước.

~~~mermaid
sequenceDiagram
  participant A as Producer A
  participant B as Producer B
  participant MQ as FIFO Broker
  A->>A: Commit CREATED version=1
  B->>B: Commit PAID version=2
  B->>MQ: Send PAID v2 (arrives first)
  A->>MQ: Send CREATED v1 (arrives later)
  Note over MQ: Có group=order-1001 cũng không khôi phục causal order
~~~

**Giải pháp:** xác định **một nguồn thứ tự có thẩm quyền**: DB transaction/version, transactional outbox, CDC commit positions, leader/single writer hoặc một sequencer. Consumer phải kiểm tra **expected version**, không tin duy nhất vào timestamp hay thứ tự broker.

### 5.1 Event envelope gợi ý

~~~json
{
  "eventId": "evt-1001-v3",
  "aggregateType": "Order",
  "aggregateId": "order-1001",
  "aggregateVersion": 3,
  "eventType": "ORDER_SHIPPED",
  "occurredAt": "2026-11-29T05:30:00Z",
  "schemaVersion": 1,
  "traceId": "trace-demo-001",
  "payload": {
    "shippingRef": "demo-shipment",
    "region": "ap-southeast-1"
  }
}
~~~

**aggregateVersion** nên được cấp **atomically cùng với thay đổi state trong canonical DB**, không tự tính bằng System.currentTimeMillis trên từng replica.

### 5.2 Version và time không cùng ý nghĩa

| Trường | Sử dụng | Rủi ro |
| --- | --- | --- |
| **event-time** | BI, event window, thời gian nghiệp vụ | Clock skew, late events |
| **ingest-time** | Broker latency/monitoring | Network delay và retries |
| **broker offset** | Vị trí trong queue/partition | Không so được giữa 2 partitions |
| **aggregateVersion** | Thứ tự biến đổi của 1 entity | Cần cấp ở source có transaction |
| **global sequence** | Thứ tự toàn hệ thống nếu thực sự bắt buộc | Sequencer bottleneck, SPOF, throughput/cost |

Nếu chưa có business sequence, đừng dùng **event timestamp** như một phương án tương đương total order: hai sự kiện có thể cùng timestamp, clock lệch hoặc event được backfill sau.

## 6. ApsaraMQ for RocketMQ 5.x: FIFO theo MessageGroup

**ApsaraMQ for RocketMQ 5.x** là lựa chọn tự nhiên cho **đơn hàng, ví, CDC projection hoặc workflow** cần bảo toàn thứ tự của một business entity nhưng vẫn xử lý nhiều entities song song. Cơ chế chính là **FIFO topic + MessageGroup**.

### 6.1 Hai điều kiện đồng thời

**Production order:**

1. Topic phải có **MessageType=FIFO**.
2. Mọi message của một order dùng **cùng MessageGroup**, ví dụ order-1001; không dùng message key riêng cho trace làm thay thế.
3. Các message của một group phải được publish qua **single logical producer với send tuần tự**. Nhiều thread/producers gửi song song làm thứ tự arrival không còn xác định.

**Consumption order:**

1. **Consumer group** phải được cấu hình **ordered delivery** trong RocketMQ 5.x Console.
2. Handler nhận E1, **xử lý và commit thành công** rồi trả success/ACK trước khi bắt đầu E2 trong cùng group.
3. Không hand off E1 và E2 sang thread pool rồi ACK sớm khi các side effects chưa commit.
4. Nếu dùng **SimpleConsumer**, cần kiểm soát thứ tự trong batch, **ACK từng message** và không receive thêm group đó khi message trước chưa hoàn thành.

Đây là hai phần tách biệt: **FIFO topic không tự ép một consumer group concurrent trở thành ordered**, và một consumer listener tuần tự không tự sửa lỗi producer publish sai thứ tự. [RocketMQ 5.x ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

### 6.2 MessageGroupHash

RocketMQ 5.x sử dụng **MessageGroupHash** để ánh xạ các messages cùng group vào cùng queue; tài liệu cho biết thuật toán hash dựa trên **SipHash**. Các groups khác nhau có thể chia sẻ một queue nhưng vẫn được xử lý độc lập theo group trong điều kiện SDK được hỗ trợ.

~~~mermaid
flowchart LR
  A["order-1001 v1,v2,v3"] --> H["MessageGroupHash"]
  B["order-1002 v1,v2"] --> H
  C["order-1003 v1,v2,v3"] --> H
  H --> Q1["Queue 1: groups 1001,1003"]
  H --> Q2["Queue 2: group 1002"]
  Q1 --> G1["Serial effects order-1001"]
  Q1 --> G3["Serial effects order-1003"]
  Q2 --> G2["Serial effects order-1002"]
~~~

**Không phải một queue vật lý cho mỗi MessageGroup.** Nhiều groups có thể hash tới một queue; số queues, phân bố keys, bản SDK và throughput tạo giới hạn thực tế. **Hot group** không thể tăng processing rate vô hạn chỉ bằng thêm consumer Pods.

### 6.3 RocketMQ 5.x Java producer minh họa

Ví dụ dùng **RocketMQ 5.x gRPC SDK** tương thích; giả sử đã tạo **FIFO topic** và cấp quyền cho producer từ **ECS/ACK trong VPC**. Chưa có build dependency, endpoint, credentials thật trong bài.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public final class FifoOrderProducerDemo {
    public static void main(String[] args) throws Exception {
        // Lấy endpoint thực từ RocketMQ 5.x Console, không hardcode secrets.
        String endpoint = "<ROCKETMQ_VPC_ENDPOINT>";
        String topic = "orders-events-fifo-lab";
        String orderId = "order-1001";

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();
        Producer producer = provider.newProducerBuilder()
            .setTopics(topic)
            .setClientConfiguration(config)
            .build();

        // Một producer/thread gửi đồng bộ theo thứ tự nghiệp vụ.
        for (int version = 1; version <= 3; version++) {
            String eventId = orderId + "-v" + version;
            String body = "{\"eventId\":\"" + eventId
                + "\",\"aggregateId\":\"" + orderId
                + "\",\"aggregateVersion\":" + version + "}";
            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys(eventId)
                .setTag("ORDER_STATE")
                .setMessageGroup(orderId)
                .setBody(body.getBytes(StandardCharsets.UTF_8))
                .build();

            SendReceipt receipt = producer.send(message);
            System.out.println("Published " + eventId
                + ", brokerId=" + receipt.getMessageId());
        }
        producer.close();
    }
}
~~~

**Lưu ý thực hành:** đối với kết nối công cộng hoặc edition yêu cầu authentication, cấu hình **CredentialProvider** đúng tài liệu sản phẩm; không gửi credential thật trong source. Ví dụ cố ý dùng **send đồng bộ**, không phải thiết kế throughput tối ưu cho hàng triệu orders. Production lấy events có thứ tự từ **outbox/CDC**, không tự sinh version bằng for-loop trên nhiều replicas như một business sequence.

### 6.4 RocketMQ 5.x PushConsumer minh họa

~~~java
import java.util.Collections;
import org.apache.rocketmq.client.apis.*;
import org.apache.rocketmq.client.apis.consumer.*;

public final class FifoOrderConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "<ROCKETMQ_VPC_ENDPOINT>";
        String topic = "orders-events-fifo-lab";
        String group = "orders-projection-ordered-lab";

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();
        FilterExpression filter =
            new FilterExpression("*", FilterExpressionType.TAG);

        PushConsumer consumer = provider.newPushConsumerBuilder()
            .setClientConfiguration(config)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(Collections.singletonMap(topic, filter))
            .setMessageListener(message -> {
                try {
                    // 1. Transaction + idempotency + version guard.
                    // 2. Commit DB transaction TRƯỚC return SUCCESS.
                    // 3. Không dispatch async rồi ACK sớm.
                    applyIdempotentStateChange(message);
                    return ConsumeResult.SUCCESS;
                } catch (Exception e) {
                    // Broker/client retry theo policy; không giấu lỗi.
                    return ConsumeResult.FAILURE;
                }
            })
            .build();

        // Giữ consumer sống trong lab. Khi kết thúc cần graceful shutdown.
        new java.util.concurrent.CountDownLatch(1).await();
        // Trong ứng dụng thật: lifecycle shutdown hook đóng consumer.
    }

    private static void applyIdempotentStateChange(
        org.apache.rocketmq.client.apis.message.MessageView message) {
        // Pseudocode cần triển khai RDS transaction, unique eventId và version.
        // Không có SQL connection thật trong bài.
    }
}
~~~

**Đây là skeleton minh họa, không phải ứng dụng production hoàn chỉnh.** Người học phải cấu hình ordered consumer group tại Console, SDK dependency/version, permissions, logging, shutdown lifecycle và một handler RDS thật. Với RocketMQ 5.x, **PushConsumer** có khả năng xử lý **những MessageGroups khác nhau trên các threads khác nhau ngay trong một MessageQueue** khi SDK hỗ trợ (Java **5.0.8+**, C++ **5.0.3+**); không suy rằng toàn queue bị khóa vào một thread. [RocketMQ ordered messages – concurrency](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

### 6.5 Giới hạn kỹ thuật quan trọng

- **MessageGroup** dài **1–64 bytes**, theo quota RocketMQ 5.x tại thời điểm tài liệu; phải giữ stable ID và kiểm tra UTF-8 bytes, không chỉ số ký tự.
- Topic được tạo với **MessageType FIFO**; không gửi FIFO message vào topic Normal/Delay/Transaction tùy ý.
- FIFO là **logical order của messages cùng group**, không có thứ tự giữa groups.
- **Retry cùng group chặn messages phía sau** cho đến khi message hiện tại thành công hoặc hết số lần retry.
- Nếu hết retries, message có thể đi **DLQ/bị skip** tùy chính sách; tiếp tục v2 khi v1 đã bị skip **không đồng nghĩa state v2 an toàn**.
- Tối ưu ordering có thể tăng latency/cost; RocketMQ 5.x Consumer Group cấu hình ordered có thể được tính phí ordered messages theo docs.

## 7. RocketMQ 4.x và 5.x không có cùng API/scope tự động

**RocketMQ 4.x** có tính năng **partitionally ordered messages** dựa trên **sharding key**. SDK/provider/edition và callback nhận ordered messages khác 5.x. Không copy code **setMessageGroup** của RocketMQ 5.x sang SDK 4.x mà kỳ vọng compile và dùng cùng routing.

| Khía cạnh | RocketMQ 4.x | RocketMQ 5.x |
| --- | --- | --- |
| Routing key | **Sharding key** | **MessageGroup** |
| Phạm vi | Queue/partition gắn sharding key | Group-scoped FIFO; groups khác nhau có thể cùng queue |
| Mã SDK | ONS/TCP theo phiên bản | RocketMQ 5.x gRPC client |
| Điều kiện publish | Same sharding key + serial sends | Same MessageGroup + single/serial producer |
| Điều kiện consume | Ordered listener + queue semantics | FIFO topic + ordered ConsumerGroup + serial effects |
| Concurrency | Phụ thuộc queue/consumer mode | Có parallelism per distinct group trong các SDK mới |
| Retry config | Ordered retry có thể khác Normal | 5.x retry policy/MessageGroup blocking |
| Upgrade | Cần đánh giá draining old messages | Mapping MessageGroupHash và consumer mode mới |

Tài liệu 2026 nhấn mạnh **MessageGroupHash chỉ hỗ trợ 5.x**, không có ở 3.x/4.x. Khi nâng 4.x → 5.x, việc chuyển cơ chế mapping có thể gây đảo thứ tự nếu vẫn còn message cũ chưa tiêu thụ; cần **drain old topic/queue theo hướng dẫn trước khi chuyển producer/consumer**. [RocketMQ producer load balancing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/load-balancing-for-producers).

### 7.1 FIFO, delay và transactional messages

**Không giả định một message vừa có FIFO vừa có tùy chọn scheduled/transactional**. Các message types được phân biệt theo topic/SDK; với RocketMQ 4.x, tài liệu nêu ordered, scheduled và transactional messages là các loại **mutually exclusive**. Với 5.x, kiểm tra compatibility matrix của message type/edition cụ thể; nếu cần **đặt lịch hủy đơn**, có thể dùng delayed event riêng và kiểm tra **aggregate version/state** khi event đến, thay vì kỳ vọng delay message nằm giữa FIFO group với cùng semantics.

### 7.2 Retry config theo phiên bản

RocketMQ 4.x ordered messages có retry interval kiểu **suspendTimeMillis** với giới hạn khác Normal message; tài liệu 4.x mô tả ordered có default maximum retries rất cao. RocketMQ 5.x giới hạn qua retry policy/quota; đừng dùng **các tham số ONS 4.x** cho gRPC 5.x. Với ordering, **số retry quá lớn có thể khiến một group bị chặn rất lâu**, trong khi retry quá ít có thể đẩy event cần thiết vào DLQ khiến invariant thiếu bước.

## 8. ApsaraMQ for Kafka: ordering theo partition

Kafka lưu messages dưới dạng **append-only log** chia thành **partitions**. Mỗi record có **topic, partition và offset**. Offset tăng theo thứ tự ghi trong một partition; offset của Partition 0 và Partition 1 **không tạo một trục thời gian chung**.

~~~mermaid
flowchart LR
  P["Producer: key=orderId"] --> HASH["Key-based partitioner"]
  HASH --> P0["Partition 0: order-1001 v1,v2,v3"]
  HASH --> P1["Partition 1: order-1002 v1,v2"]
  HASH --> P2["Partition 2: order-1003 v1,v2"]
  P0 --> C0["Consumer: xử lý tuần tự offset 0..."]
  P1 --> C1["Consumer: xử lý tuần tự offset 0..."]
  P2 --> C2["Consumer: xử lý tuần tự offset 0..."]
~~~

**Trong một consumer group**, các partitions được gán cho members; một partition tại một thời điểm không được hai consumer group members tiêu thụ đồng thời theo ownership bình thường. Tuy nhiên **ứng dụng vẫn có thể tự tạo bất đồng bộ vượt trật tự** nếu dispatch records của một partition tới executor pool không khóa tuần tự.

### 8.1 Kafka key phải ổn định

~~~text
topic = "orders-events"
record.key = "order-1001"
record.value = { eventId:"evt-1", aggregateVersion:1, ... }

record.key = "order-1001"
record.value = { eventId:"evt-2", aggregateVersion:2, ... }

record.key = "order-1002"
record.value = { eventId:"evt-3", aggregateVersion:1, ... }
~~~

- Cùng key **thường map vào cùng partition** theo partitioner hiện tại, với điều kiện **partition count và partitioner không đổi**.
- Record **không có key** có thể đi sticky/round-robin partitions tùy client version, không có per-order grouping.
- Kafka **record key dùng để phân vùng**, không nhất thiết duy nhất mỗi event. Event ID cần là trường riêng.
- Nhiều producer gửi cùng key **không có cơ chế tự biết thứ tự business event**; vẫn cần một nguồn sequence.

### 8.2 Đặc thù quan trọng của ApsaraMQ for Kafka 2026

Tài liệu chính thức của Alibaba Cloud phân biệt **hai storage engines** và message types:

| Tiêu chí | **Cloud Storage** | **Local Storage** |
| --- | --- | --- |
| Loại message gắn với storage | **Normal Message** | **Partitionally Ordered Message** |
| Cùng key | Lưu cùng partition, thông thường theo thứ tự send | Lưu cùng partition, theo thứ tự send |
| Khi broker upgrade/failover | **Một số message có thể out-of-order** do rerouting | Giữ strict order **trong partition**, nhưng partition bị ảnh hưởng có thể tạm ngừng ghi tới khi broker hồi phục |
| Edition | Standard và các loại theo default | Lựa chọn của **Professional Edition non-serverless** trong điều kiện docs |
| Idempotence, transactions, log compaction | Kiểm tra hạn chế; không mặc định hỗ trợ mọi Kafka feature | Docs khuyến nghị Local Storage cho các tính năng này |
| Trade-off | Availability/elasticity/latency tốt cho workload thường | Ưu tiên strict partition order khi failure; hy sinh một phần availability |

Đây là **đặc điểm sản phẩm managed Alibaba Cloud**, không thể thay bằng một câu chung “Kafka luôn strict FIFO trong partition kể cả failover”. Xem [Kafka storage engine comparison](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines) và [Create Kafka topics](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources).

**Khi yêu cầu cứng** là per-partition strict broker-failure ordering, hãy PoC **Local Storage/Partitionally Ordered Message** và vùng/edition hỗ trợ. Ngược lại nếu ưu tiên sẵn sàng cao và một lượng nhỏ out-of-order được consumer xử lý bằng version guard, **Cloud Storage/Normal Message** có thể kinh tế và đàn hồi hơn.

### 8.3 Producer configuration cho bài lab

Một Kafka Java producer:

~~~java
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.producer.*;
import org.apache.kafka.common.serialization.StringSerializer;

public final class KafkaKeyedOrderProducer {
    public static void main(String[] args) throws Exception {
        Properties cfg = new Properties();
        cfg.put("bootstrap.servers", "<KAFKA_VPC_BOOTSTRAP>");
        cfg.put("key.serializer", StringSerializer.class.getName());
        cfg.put("value.serializer", StringSerializer.class.getName());
        cfg.put("acks", "all");
        cfg.put("retries", "3");
        cfg.put("max.in.flight.requests.per.connection", "1");
        // Idempotent producer: chỉ bật khi topic/storage/engine hỗ trợ;
        // cần xác minh Local Storage và Kafka client version.
        // cfg.put("enable.idempotence", "true");

        String topic = "orders-events-lab";
        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(cfg)) {
            for (int v = 1; v <= 3; v++) {
                String eventId = "order-1001-v" + v;
                String payload = "{\"eventId\":\"" + eventId
                    + "\",\"aggregateVersion\":" + v + "}";
                ProducerRecord<String, String> rec =
                    new ProducerRecord<>(topic, "order-1001", payload);
                RecordMetadata result = producer
                    .send(rec).get(10, TimeUnit.SECONDS);
                System.out.println(eventId + " p=" + result.partition()
                    + " offset=" + result.offset());
            }
        }
    }
}
~~~

**Mẫu trên ưu tiên minh họa thứ tự**, không benchmark throughput. Thông số **max.in.flight=1** và **send().get()** làm producer chỉ chờ một request/batch đang xử lý, giảm rủi ro application-level inversion nhưng tăng latency. Trên client Kafka mới có idempotent producer và các cấu hình in-flight cho phép giữ thứ tự hiệu quả hơn, **khi storage engine thực sự hỗ trợ**; không copy cấu hình generic Apache Kafka sang Cloud Storage mà bỏ qua capability matrix.

Đo **ACK latency, retries, record metadata partition/offset** cùng entity version; một message vừa retry publish thành công vẫn có thể được gửi hai lần bởi upstream nếu ACK bị mất, nên consumer phải idempotent.

### 8.4 Consumer: offset commit sau side effect

~~~text
poll records assigned partition 3:
  offset 41: order-1001 version=1
  offset 42: order-1001 version=2
  offset 43: order-1002 version=1

Safe consumer:
  process 41 → commit business state → mark/commit Kafka offset
  process 42 → commit business state → mark/commit Kafka offset
  process 43 → commit business state → mark/commit Kafka offset

Unsafe consumer:
  start worker threads 41,42,43 in parallel
  commit offset 44 immediately
  thread 42 commits while thread 41 is still running
~~~

Trong một Kafka consumer, offset commit thường đại diện **vị trí tiếp theo sẽ đọc**, không phải last business event version. **Auto-commit** hoặc commit offset trước khi DB transaction hoàn thành có thể làm mất processing sau crash; commit business effect rồi commit offset có thể gây replay nếu offset commit thất bại. Vì vậy **idempotent RDS transaction** là bắt buộc nếu tác vụ có side effects quan trọng.

### 8.5 Rebalance và parallelism

- Consumer group có nhiều Pods hơn số partitions thì **một số Pods không được gán partition**, không giúp tăng throughput.
- Khi Pod scale, rebalance có thể thay **partition ownership**, nhưng ứng dụng phải hoàn tất/huỷ công việc in-flight và chuyển offset đúng.
- Một consumer nhận nhiều partitions có thể xử lý **các partitions song song** theo thiết kế, nhưng records cùng partition phải xử lý/commit đúng thứ tự.
- Spring Kafka listener container concurrency có thể tăng số consumers được gán partitions; nếu listener tạo CompletableFuture không bảo toàn partition affinity, **ordering không còn được application bảo đảm**.
- Một partition hot vẫn là bottleneck, không tự được chia nhỏ bằng thêm consumers.

### 8.6 Thêm partitions có thể thay key routing

Theo [Kafka why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic) (07/2026), tăng partition count có thể thay kết quả mapping của keyed records. Khi key order-1001 trước đây ở Partition 2 nhưng sau khi tăng partitions đi Partition 7, các consumer trên hai partitions **không còn một lịch sử tuần tự duy nhất** cho cùng key trong giai đoạn chuyển tiếp.

**Biện pháp:** lên số partitions từ đầu dựa trên peak throughput/consumer capacity, hoặc dùng **topic mới + cutover có drain/replay/version fence**, giữ stable key-to-shard routing bằng một lớp riêng nếu yêu cầu. Không thay partition count ngay giữa migration tiền/đơn hàng mà không có kế hoạch.

### 8.7 Kafka log compaction không giữ mọi sự kiện lịch sử

Topic với **cleanup policy compact** chỉ giữ gần như trạng thái mới nhất theo key (cùng các điều kiện retention), thích hợp rebuild state, không phải audit event log giữ mọi thay đổi. Nếu compliance yêu cầu biết tất cả transitions, dùng **delete/retention đủ dài, OSS archive hoặc immutable event store** theo kiến trúc. Compaction không được coi là duplicate prevention của business transactions.

## 9. Simple Message Queue (SMQ, formerly MNS): FIFO theo MessageGroupId

Tài liệu **Simple Message Queue Ordered Message** (21/09/2026) mô tả **FIFO Queue và FIFO Topic** mới, khác **Standard Queue/Topic**. Trong FIFO, messages có cùng **MessageGroupId** được xử lý tuần tự; các groups khác có thể đồng thời.

### 9.1 Quy trình FIFO Queue

1. Xem danh sách region hỗ trợ. Tại 09/2026, tài liệu nêu **China (Hangzhou), China (Shanghai), China (Shenzhen)**; nếu dự án ở **Singapore** thì cần **xác nhận bằng Console/ticket**, không giả định chức năng khả dụng.
2. Tạo queue với **Queue Type = FIFO Queue**.
3. Producer gọi **SendMessage** và đặt **MessageGroupId** là stable business key, ví dụ order-1001.
4. Consumer **ReceiveMessage**, xử lý và commit DB transaction.
5. Chỉ khi success mới gọi **DeleteMessage** bằng receipt handle, sau đó messages tiếp theo cùng group được mở khóa.
6. Khi không ACK/delete trước **Visibility Timeout**, message có thể xuất hiện lại; consumer phải có dedup/idempotency.

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant Q as SMQ FIFO Queue
  participant C as Consumer
  participant DB as RDS
  P->>Q: Send E1 group=order-1001
  P->>Q: Send E2 group=order-1001
  P->>Q: Send F1 group=order-1002
  Q->>C: Receive E1
  C->>DB: Apply E1 + dedup
  DB-->>C: Commit
  C->>Q: Delete E1 receipt
  Q->>C: E2 now eligible
  Note over Q,C: F1 can be handled independently
~~~

### 9.2 Những điều kiện đặc thù

| Thuộc tính | FIFO | Standard |
| --- | --- | --- |
| Queue/Topic type | Phải khai báo FIFO | Normal |
| MessageGroupId | **Bắt buộc** | Không dùng cho bảo đảm FIFO |
| Trong một group | Chỉ message đầu chưa ACK/delete được xử lý | Có thể out-of-order |
| Song song giữa groups | Có | Có |
| Visibility timeout | E1 có thể retry; group bị chặn khi E1 inflight | Mỗi message độc lập |
| DLQ | FIFO chỉ liên kết FIFO DLQ theo docs | Normal chỉ liên kết Normal DLQ |
| FIFO topic subscription | FIFO Topic → FIFO Queue | Normal Topic → Normal Queue |
| Region | Hạn chế theo docs, phải xác nhận | Phạm vi sản phẩm rộng hơn |

**FIFO không đồng nghĩa exactly once.** Nếu DB commit rồi consumer crash trước DeleteMessage, E1 được giao lại; logic phải nhận biết đã xử lý. SMQ docs có cả hướng dẫn cũ về **best-effort ordering của standard MNS queue** và tài liệu mới về **FIFO queue/topic**: phải phân biệt đúng loại tài nguyên, không xem đây là mâu thuẫn về một queue duy nhất.

### 9.3 Visibility timeout và xử lý dài

Nếu p99 handler latency = 20s nhưng Visibility Timeout chỉ 5s, cùng E1 có thể được redeliver khi lần đầu đang chạy. Tăng timeout đúng cách hoặc gia hạn invisibility theo API/SDK hỗ trợ, giảm thời gian transaction và dùng idempotency/fencing. Không cố giữ group lock vô hạn bằng timeout quá dài nếu có worker chết; cần tính **recovery latency**.

## 10. ApsaraMQ for RabbitMQ: Single Active Consumer

**RabbitMQ** có queue/consumer semantics riêng và dùng **AMQP**. Với ApsaraMQ for RabbitMQ, tài liệu 03/2026 cho biết ordered consumption hoạt động qua **Single Active Consumer** kết hợp **merge sort** các messages từ distributed storage partitions.

### 10.1 Điều kiện cấu hình

- Edition hỗ trợ: **Enterprise, Platinum hoặc Serverless** theo tài liệu 2026.
- Khi **khai báo queue**, đặt argument **x-single-active-consumer = true**.
- Chỉ **một active consumer** trên queue tại một thời điểm, consumers dự phòng standby/failover.
- Để giữ **business commit order**, dùng **manual ACK**, xử lý lần lượt; **prefetch=1** là lựa chọn an toàn cho lab cần tuần tự tuyệt đối.
- Producer gửi đúng exchange/routing key để vào cùng queue; nhiều publisher đồng thời vẫn không tự có **business causal order**.

~~~java
// Minh họa đoạn khai báo AMQP trong RabbitMQ Java client.
// Chỉ chạy trên instance/edition hỗ trợ và account lab.
java.util.Map<String, Object> args = new java.util.HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
    "orders-ordered-lab", true, false, false, args);
channel.basicQos(1); // Giới hạn outstanding unacked messages.

// Business handler phải COMMIT trước basicAck.
// On failure: quyết định basicNack / requeue / DLX theo policy.
~~~

**Không thay đổi x-single-active-consumer trên một queue đang tồn tại với declarations không tương thích.** Cần version queue/config migration và review downtime; đồng thời kiểm tra điều kiện queue type/edition tại Console. [RabbitMQ Ordered Consumption](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/ordered-consumption).

### 10.2 Failover, nack và duplicate

Khi active consumer/compute node mất kết nối, những messages đang cache hoặc chưa ACK có thể bị **requeue/redeliver**. Điều đó không bảo đảm mỗi business effect chỉ chạy một lần. Nếu dùng basicNack(requeue=true) và nhiều consumers, thứ tự xử lý hiệu quả có thể bị ảnh hưởng; trong mode ordered, phải thử queue behavior, prefetch và retry under failure. Với ứng dụng yêu cầu **per-order isolation và throughput cao**, RabbitMQ single active queue có thể là bottleneck; cân nhắc chia queues theo shard có quản trị hoặc chuyển sang RocketMQ/SMQ FIFO per group.

### 10.3 Ordering và AMQP exchange

Exchange **direct/topic/fanout** xác định routing tới queues; không tự cấp **total ordering giữa nhiều queues**. Nếu một order event được fan-out tới inventory queue và email queue, thời điểm handler inventory/notification commit **không được đồng bộ chỉ vì cùng publish time**. Cần Saga/dependency events nếu email phải đợi kết quả inventory.

## 11. EventBridge: định tuyến sự kiện khác FIFO broker

**Alibaba Cloud EventBridge** có **Event Bus**, **Event Stream** và **Event House**:

- **Event Bus:** lọc/biến đổi/fan-out sự kiện tới **nhiều targets**; mỗi target có lịch retry và latency riêng.
- **Event Stream:** pipeline **1:1 high-throughput**, được tài liệu giới thiệu là tối ưu cho **ordered high-volume data** (logs/CDC/monitoring), song ordering thực tế còn phụ thuộc source connector, partitions, transforms và sink.
- **Event House:** lưu trữ/truy vấn sự kiện lịch sử; không phải bộ điều phối tuần tự các side effects ở các services.

**Không suy “CloudEvents timestamp” hoặc EventBridge rule tạo FIFO toàn hệ thống.** Khi Event Bus chuyển một event tới Function Compute, RocketMQ và webhook cùng lúc, retry từng target có thể làm các handlers commit ở thời điểm khác nhau. [EventBridge product overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge).

### 11.1 Routing và ordering boundary

~~~mermaid
flowchart TB
  ORD["Order service / outbox"] --> BUS["EventBridge Event Bus"]
  BUS --> FC["Function Compute: notification"]
  BUS --> MQ["RocketMQ FIFO: order projection"]
  BUS --> WEB["Webhook: partner"]
  MQ --> PRJ["RDS projection per orderId"]
  FC --> EMAIL["Email"]
  WEB --> ERP["External ERP"]
  LIMIT["No cross-target global order"] -.-> BUS
~~~

Nếu **ORDER_CREATED** và **ORDER_CANCELLED** đi qua Event Bus rồi tới cùng một Function Compute target, không thể tự tuyên bố luôn nhận đúng thứ tự chỉ vì có rule duy nhất. Đặt **version guard** ở target hoặc đưa vào FIFO broker với stable key nếu nghiệp vụ thật sự yêu cầu; tính năng transform/retry của EventBridge phải được xác nhận cho target.

### 11.2 Từ EventBridge tới RocketMQ FIFO

Cần kiểm tra **target connector** có hỗ trợ truyền **MessageGroup** từ event payload sang RocketMQ message không. Nếu một connector bỏ field này, hoặc dùng hằng số như "all", ordering sẽ sai scope hoặc thành bottleneck. Đừng viết một kiến trúc chắc chắn FIFO chỉ vì sơ đồ có EventBridge → RocketMQ.

Trong thiết kế cần kiểm thử:

1. Source events có **aggregateId + version**.
2. EventBridge routing/transform **giữ nguyên các trường đó**.
3. Target connector/API gắn **MessageGroup=aggregateId** theo tính năng thực được hỗ trợ.
4. Consumer group sử dụng ordered delivery và DB version guard.
5. Retry/fan-out không làm mất metadata, không bypass ordering bằng đường xử lý phụ.

Nếu connector không hỗ trợ group mapping, dùng **Function Compute adapter** có mã publish FIFO với permission giới hạn, hoặc publish trực tiếp từ outbox relay; adapter phải xử lý **nhiều producer cùng key** bằng sequencer/dedup, không chỉ map field.

## 12. Transactional Outbox: giữ thứ tự từ database commit đến publish

Một lỗi kinh điển của microservices:

~~~text
BEGIN
  UPDATE orders SET status='PAID' WHERE id=1001;
COMMIT;

publish RocketMQ(OrderPaid)  <-- lỗi mạng

Result:
  Database đã commit PAID
  Message không xuất hiện ở queue
  Inventory / shipping không biết đơn đã thanh toán
~~~

Nếu đảo thứ tự publish trước commit thì cũng có thể sinh event **đã publish nhưng transaction rollback**. **Transactional outbox** giải quyết bằng cách ghi business state và event intent trong **cùng một transaction RDS**.

### 12.1 Outbox schema minh họa

~~~sql
-- MySQL lab only; không chạy trên bảng production không có migration plan.
CREATE TABLE orders_demo (
    order_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_outbox_demo (
    event_id VARCHAR(128) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload_json JSON NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at TIMESTAMP(6) NULL,
    UNIQUE KEY uq_order_version (order_id, aggregate_version),
    KEY idx_pending (published_at, order_id, aggregate_version)
);
~~~

**UNIQUE(order_id, aggregate_version)** tránh ghi hai logical transitions cùng version trong outbox. Một ứng dụng thực còn cần policy cho event schema evolution, retries, retention, dead letters và monotonic version.

### 12.2 Atomic state update + event

~~~sql
-- Pseudocode transaction MySQL: values/params phải bind qua PreparedStatement.
START TRANSACTION;

-- Khóa aggregate trước khi cấp version, serialize writes cho cùng order.
SELECT state, version
FROM orders_demo
WHERE order_id = 'order-1001'
FOR UPDATE;

-- Application validates legal transition, computes next_version = version + 1.
UPDATE orders_demo
SET state = 'PAID', version = version + 1
WHERE order_id = 'order-1001';

INSERT INTO order_outbox_demo (
  event_id, order_id, aggregate_version, event_type, payload_json
) VALUES (
  'evt-order-1001-v2', 'order-1001', 2,
  'PAYMENT_CONFIRMED',
  '{"orderId":"order-1001","version":2,"status":"PAID"}'
);

COMMIT;
~~~

**Số version=2 trong ví dụ chỉ đúng nếu trước transaction là 1**. Trong ứng dụng thật lấy next_version từ row đã lock (hoặc optimistic update có điều kiện), bind cùng giá trị vào event, không hardcode. Để xử lý nhiều aggregate events trong cùng transaction, cần thiết kế **sequence boundary** cụ thể.

### 12.3 Outbox relay vẫn có thể publish sai thứ tự

Outbox không tự bảo đảm serial publish nếu nhiều workers cùng đọc:

~~~text
Outbox rows:
  order-1001 v2, created_at=10:00:00.001
  order-1001 v3, created_at=10:00:00.005

Worker A claim v2, chậm 2 giây
Worker B claim v3, publish ngay
Broker nhận v3 trước v2
~~~

Phương án:

- **Một relay worker/ordering lane cho cùng key**, với shard hashing ổn định theo orderId.
- Mỗi worker chỉ publish **version tiếp theo** sau khi version trước đã broker-ACK; checkpoint/lease/fencing được lưu an toàn.
- Nếu dùng **SELECT FOR UPDATE SKIP LOCKED**, không được để worker B skip v2 rồi publish v3 mà vẫn tuyên bố per-order FIFO; phải bổ sung per-key fence.
- Dùng **CDC** theo commit sequence, nhưng kiểm tra Debezium/DTS/Kafka Connect event routing/partition settings; commit order nguồn chưa đủ nếu nhiều sinks/producers publish song song.
- Giữ **consumer version guard** như lớp bảo vệ cuối cùng ngay cả khi relay thiết kế tốt.

### 12.4 Producer retry không được thay event identity

Nếu broker lưu event nhưng response ACK bị mất, producer có thể gửi lại cùng logical event. Khi retry:

1. Giữ **eventId** cũ, **aggregateVersion** cũ và group key cũ.
2. Không tạo “PaymentConfirmed v3” thay vì retry “v2”.
3. Ghi attempt ID/log riêng để phân biệt số lần thử với **business event ID**.
4. Chỉ đánh dấu **published_at** khi broker receipt được xác minh; nếu lưu thất bại có thể publish lại — consumer phải idempotent.
5. Theo dõi outbox pending age và số lần retry, alert khi một key bị chặn quá lâu.

**Outbox + broker receipt không tạo distributed atomic transaction** giữa RDS và RocketMQ. Chính vì vậy idempotent consumer là thành phần không được bỏ.

## 13. Idempotent consumer và version guard ở RDS

Ngay cả với FIFO, một lần commit DB thành công nhưng ACK broker thất bại khiến event được deliver lại. Cách giải quyết là một **transaction RDS** vừa kiểm tra **eventId**, vừa kiểm tra **aggregateVersion**, vừa áp dụng state.

### 13.1 State machine cho orders

~~~mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> PAID: payment confirmed
  CREATED --> CANCELLED: cancel before payment
  PAID --> SHIPPED: handoff courier
  PAID --> REFUNDED: refund/void by policy
  SHIPPED --> DELIVERED: proof of delivery
  SHIPPED --> RETURNED: return workflow
  DELIVERED --> RETURNED: after-sale return
~~~

Không được chuyển tùy ý từ CANCELLED sang SHIPPED, trừ khi business thật có rule đặc biệt. **Ordering không thay business state validation.**

### 13.2 Bảng projection + event dedup

~~~sql
-- MySQL LAB; riêng với target read model, không sửa canonical orders table.
CREATE TABLE order_projection_demo (
  order_id VARCHAR(64) PRIMARY KEY,
  last_version BIGINT NOT NULL,
  state VARCHAR(32) NOT NULL
);

CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  order_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id),
  UNIQUE KEY uq_consumer_order_version
    (consumer_name, order_id, aggregate_version)
);
~~~

**Hai constraints bảo vệ hai điều:** một event không được áp dụng lần hai, và hai event khác nhau không cùng chiếm một version của một order. Nếu cùng version nhưng payload khác nhau, đưa vào **conflict/quarantine** thay vì lặng lẽ bỏ qua.

### 13.3 Handler pseudocode

~~~text
handle(event):
  require(event.aggregateId == routingKey)
  require(validSchema(event) and authorizedSource(event))

  BEGIN TRANSACTION
    ensure projection row exists with last_version=0, state=INITIAL
    SELECT projection FOR UPDATE by aggregateId

    if (consumerName, eventId) already exists:
        COMMIT
        ACK  // redelivery exact event, no second effect
        return

    if event.version <= projection.last_version:
        if same version/event identity was already applied:
            COMMIT; ACK; return
        else:
            ROLLBACK; quarantine(conflicting_duplicate); return FAILURE

    if event.version > projection.last_version + 1:
        ROLLBACK
        report GAP expected=last_version+1 got=event.version
        RETRY/WAIT   // do not ACK and silently skip predecessor

    checkBusinessTransition(projection.state, event.type)
    UPDATE projection state and last_version = event.version
    INSERT consumed_events(consumerName, eventId, ...)
  COMMIT

  ACK  // only after successful durable DB commit
~~~

**ensure row exists** cần thao tác atomic (ví dụ insert-if-absent với unique PK) trước **SELECT ... FOR UPDATE** để tránh race giữa hai consumers tạo projection. Trong production phải dùng transaction isolation/locking đúng engine, retry khi deadlock và thêm **outbox cho các side effects tiếp theo** nếu handler còn gửi email/đặt hàng với đối tác.

### 13.4 Ví dụ cập nhật có điều kiện thay vì tin order

~~~sql
-- Một bước update optimistic cho projection đã tồn tại:
UPDATE order_projection_demo
SET state = 'PAID', last_version = 2
WHERE order_id = 'order-1001'
  AND last_version = 1
  AND state = 'CREATED';

-- Application kiểm tra affected_rows = 1 trước khi ACK.
-- Nếu 0: đọc lại state/version, phân biệt duplicate, gap, illegal transition.
~~~

Một lệnh UPDATE có điều kiện có thể là lớp phòng thủ ngay cả khi consumer đang nhận qua ordered broker. **Không bỏ qua kiểm tra affected_rows** rồi ACK vì “broker đã bảo đảm FIFO”.

### 13.5 Trường hợp gap không thể tự giải bằng retry

Giả sử consumer nhận **v3** trong khi projection đang ở **v1**, mà v2 đã bị đưa DLQ sau retry exhaustion. Nếu cứ retry v3 vô hạn, group không tiến; nếu ACK v3, state không đúng. Cách xử lý là:

1. Dừng áp dụng v3 cho entity đó, ghi **gap incident**.
2. Tìm v2 trong outbox/broker trace/DLQ/OSS archive.
3. Sửa nguyên nhân v2 fail, **replay v2 có kiểm soát** qua cùng ordered path.
4. Khi projection=2, xử lý v3 và chạy reconciliation.
5. Chỉ cho tiếp tục nếu invariants được xác minh; nếu phải skip có chủ đích, ghi **compensation/override event version mới** và business approval.

## 14. ACK, offset, visibility và crash: xử lý theo từng broker

| Broker/consumer | Xác nhận hoàn tất | Nếu crash sau DB commit, trước ACK | Điều tránh |
| --- | --- | --- | --- |
| RocketMQ 5.x PushConsumer | Listener trả **ConsumeResult.SUCCESS** | Retry/redelivery có thể xảy ra | Return SUCCESS khi async future chưa commit |
| RocketMQ 5.x SimpleConsumer | **consumer.ack(messageView)** | Message có thể lại được nhận sau invisible timeout | Receive tiếp group trước khi ACK |
| Kafka | Commit **offset** sau xử lý record thành công | Offset cũ replay record, cần idempotency | Auto commit trước side effect/async processing |
| SMQ FIFO | **DeleteMessage** với receipt handle | Message lại visible, chặn group khi chưa delete | Delete trước khi DB commit |
| RabbitMQ | **basicAck** sau DB commit | Unacked message có thể requeue | autoAck=true cho giao dịch quan trọng |
| EventBridge → Function Compute | Completion theo target/invocation semantics | Event có thể được giao lại theo retry policy | Giả định function invocation hoàn tất là chính xác một lần |

### 14.1 Phân biệt ACK đúng trật tự và đúng thời điểm

~~~text
Case A — Good:
  DB transaction commit for E1
  Broker ACK E1
  Handler E2 starts

Case B — Duplicate but safe:
  DB commit E1
  Crash before ACK
  E1 redelivery → consumed_events says already done
  ACK E1, then process E2

Case C — Data loss risk:
  ACK E1
  DB transaction rollback
  Broker advances to E2, E1 effect missing

Case D — Wrong business order:
  Dispatch E1/E2 to two threads
  DB commit E2 first
  ACK or offset progresses beyond E1
~~~

**At-least-once** là lý do thiết kế **idempotency durable**, không phải lỗi của broker. Nếu workflow gồm RDS transaction và gọi một API thanh toán bên ngoài, cần **payment idempotency key, outbox/Saga và reconciliation**: DB transaction không bao phủ remote API call.

### 14.2 Không ACK đồng loạt khi trong batch có lỗi

Với Kafka batch/SMQ batch/RocketMQ SimpleConsumer batch, nếu E1 success, E2 fail, E3 success bất đồng bộ, ACK toàn batch là sai. Cần giới hạn offset/receipt được commit chỉ với các messages thực sự xử lý hoàn tất theo **scope ordering**. Đừng gộp nhiều MessageGroups rồi khóa cả cluster vì một group fail, cũng không chia một group thành nhiều workers khi chưa có version gate.

## 15. Retry, DLQ và head-of-line blocking trong ordered processing

Trong hệ thống FIFO, một message lỗi là vấn đề **độ đúng lẫn khả năng sẵn sàng**. **Head-of-line blocking (HOL)** nghĩa là message đầu nhóm bị kẹt, các message sau cùng nhóm không được tiến.

~~~mermaid
flowchart TD
  E1["order-1001 v1 — success"] --> E2["order-1001 v2 — DB timeout"]
  E2 --> RETRY{"Retry budget còn?"}
  RETRY -->|Có| WAIT["Đợi backoff, retry v2"]
  WAIT --> E2
  RETRY -->|Hết| DLQ["DLQ hoặc discard theo policy"]
  DLQ --> GAP["Group được mở; v3 có thể xuất hiện nhưng thiếu v2"]
  E1 --> OTHER["order-1002 v1/v2 vẫn chạy độc lập"]
~~~

### 15.1 Hai lựa chọn không thể cùng tối ưu

| Chính sách | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Chặn group tới khi E2 thành công** | Không cố áp dụng v3 thiếu v2 | HOL latency cao, có thể block lâu |
| **Retry hữu hạn rồi DLQ/skip E2** | Group không bị kẹt mãi | v3 đến khi business version đang thiếu |
| **ACK bỏ qua một event “không cần”** | Giảm load | Phải có business invariant chứng minh bỏ qua an toàn |
| **Quarantine entity, xử lý entity khác** | Cô lập lỗi, bảo vệ state | Cần state/replay pipeline và alerts |

**Quan trọng:** khi một message bị chuyển tới DLQ, **broker delivery order** có thể vẫn tuân thủ quy tắc retry của nó, nhưng **business state sequence có thể có gap**. Không trả ACK cho v3 chỉ để dashboard lag về 0.

### 15.2 RocketMQ 5.x DLQ retention

Theo tài liệu [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) (06/2026):

- Message vượt maximum retry attempts trở thành **dead-letter**.
- **Theo mặc định, dead-letter messages không được giữ lại và có thể bị discard** nếu chưa bật tính năng retain.
- Bật **Retain Dead-letter Messages** và chọn **DLQ topic** thích hợp trên consumer group trước khi production.
- DLQ event có thể có **broker Message ID mới**; phải dùng **business eventId/version** để nhận dạng logical message.
- Không cấu hình DLQ topic **trùng source topic**, tránh vòng lặp; không tự replay mọi DLQ vào source mà chưa sửa lỗi.
- Tạo monitor/alert cho DLQ ingress; xác nhận retention, API permissions và quyền đọc của nhóm xử lý incident.

Một consumer group ordered có thể **bỏ qua message khi hết retries** để unblock group; điều này có thể hợp lý với notification độc lập, nhưng **không phù hợp nếu message chứa bước cần thiết trong ledger hoặc state machine** nếu chưa có compensation/recovery.

### 15.3 Kafka retry topic phá thứ tự như thế nào?

~~~text
Source partition P0:
  offset 100: order-1001 v1
  offset 101: order-1001 v2 [fails]
  offset 102: order-1001 v3

Anti-pattern:
  send v2 to retry-topic with delay
  commit offset 102 on P0
  consume v3 and update state
  retry-topic later delivers v2

Result: Business effects v3 before v2.
~~~

**Ba chiến lược:**

1. **Block/pause chính partition** khi cần strict order; retry v2 tại chỗ rồi resume. Đánh đổi: các keys khác cùng partition cũng bị chặn.
2. **Cho pipeline tiếp tục nhưng dùng per-entity version guard/quarantine**; v3 không được commit nếu v2 thiếu. Đánh đổi: cần buffer/replay storage và xử lý gap.
3. **Chuyển keys sang các ordered lanes** có serialization/fencing riêng, nhưng việc tái phân bố messages phải được thiết kế cẩn thận, không chia cùng key tùy tiện.

Kafka **DLQ là một error-handling pattern** của application/connector, không tự động duy trì thứ tự giữa **original topic** và **retry/DLQ topics**. Chọn theo business SLO và failure isolation.

### 15.4 RabbitMQ và SMQ retry

- **SMQ FIFO:** E1 inflight chặn messages sau trong group; nếu **Visibility Timeout hết**, E1 có thể được deliver lại; DeleteMessage chỉ sau DB commit.
- **RabbitMQ:** basicNack hoặc consumer timeout có thể dẫn tới requeue, redelivery và thay đổi thứ tự xử lý hiệu quả, nhất là nếu nhiều consumers/prefetch; với strict queue ordering hãy dùng **Single Active Consumer + prefetch thấp + manual ACK**, và thử failover.
- **EventBridge:** target retry policy thuộc luồng routing, **không đồng nhất** với retry policy của downstream FIFO broker; mô tả rõ hop nào giữ/block ordering, hop nào fan-out hoặc requeue.

### 15.5 Những lỗi cần phân loại

| Lỗi | Có nên retry? | Chính sách |
| --- | --- | --- |
| DB connection timeout tạm | Có, bounded | Backoff + jitter, quan sát DB/SLO |
| Quota/throttling 429 | Có, bounded | Respect retry-after/backpressure |
| Message schema không parse | Không blind retry vô hạn | Quarantine/DLQ, sửa schema |
| Entity version gap | Chờ predecessor/replay | Giữ gap incident, không ACK như success |
| Unauthorized topic/DB | Không retry dồn dập | Tạm dừng, sửa RAM/ACL/secret có phê duyệt |
| Business state transition không hợp lệ | Không auto skip nếu ảnh hưởng tiền | Audit/compensation/manual review |
| Duplicate event đã xử lý | Không cần gọi side effect nữa | ACK an toàn sau dedup durable |
| External payment API ambiguous result | Không retry không idempotency | Tra cứu payment status/idempotency token |

## 16. Giới hạn song song: throughput, hot group và độ trễ

FIFO thường làm giảm **độ song song trong một ordering scope**. Với N groups phân bố đều, nhiều groups có thể được xử lý đồng thời; với một group rất nóng, throughput của group đó bị giới hạn bởi **thời gian một event hoàn tất**.

### 16.1 Ví dụ tính capacity

Giả sử mỗi event mất **80 ms** để transaction và ACK:

~~~text
Capacity sơ bộ của một serial group:
  1 / 0,08 giây ≈ 12,5 messages/giây

Nếu 1 order cần 4 sequential transitions:
  service time lý thuyết ≈ 4 × 80 ms = 320 ms
  chưa kể queueing/retry/network.

Nếu có 500 groups độc lập đang hoạt động:
  theoretical ceiling ~500 × 12,5 = 6.250 messages/s
  nhưng thực tế bị giới hạn bởi broker queues, DB pool, CPU,
  RTT, imbalanced hot keys, MQ/TPS quotas và rate limits.
~~~

**Không dùng công thức trên làm cam kết throughput sản phẩm**. Nó chỉ cho thấy vì sao phân tách ordering scope theo entity quan trọng. Nếu dùng một group toàn hệ thống với 80 ms/event, thêm 100 Pods không làm group đó xử lý được 10.000 events/s.

### 16.2 Hot group và hot partition

Một platform có **99.000 orders ít traffic** và một order/tenant nhận hàng triệu changes có thể làm shard bị nóng. Cần đo:

- Group cardinality và distribution của messages/bytes per group.
- Top-N hot groups, p95/p99 handler latency, retry count.
- Kafka per-partition lag, RocketMQ per-group indicators bằng app metrics.
- Số concurrent active groups, queue count/partition count và consumer capacity.
- DB lock wait, IOPS, connection pool, downstream API throttling.

**Chia một hot orderId thành nhiều groups là phá bảo đảm ordering** nếu vẫn cần thứ tự trên toàn entity. Chỉ tách khi invariant được định nghĩa lại thành **các sub-entities độc lập** hoặc có sequencer/version reconciliation.

### 16.3 Một bảng trade-off

| Cách scale | Tác động | Điều kiện |
| --- | --- | --- |
| Thêm consumer replicas | Nhiều groups/partitions có thể chạy hơn | Không vượt số đơn vị work độc lập |
| Tăng partitions/queues | Thêm capacity, nhưng key routing có thể thay | Plan cutover và replay |
| Dùng key granular hơn | Giảm HOL trên entity không phụ thuộc | Không phá invariant |
| Dùng local cache/batching DB | Giảm thời gian mỗi event | Không ACK trước commit; không batch cùng group sai |
| Tune ordered handler | Giảm SQL lock wait/IO/RTT | Profile và benchmark |
| Loại bỏ FIFO ở nhánh không cần | Tăng throughput/giảm phí | Business thật không yêu cầu order |

### 16.4 Khi nào dùng một global sequencer?

Một số hệ thật sự cần **tổng thứ tự giao dịch**, như matching engine một instrument hoặc hệ thống ledger chuẩn. Khi đó phải xây hoặc chọn **single-writer log/sequencer** có persistence/leader election/fencing và khôi phục thứ tự sau failover. Đừng nói “một RocketMQ topic có 10 queues = global FIFO” hay “tất cả events dùng cùng timestamp = total order”. Với hệ tài chính, invariant cuối cùng phải nằm trong **transactional ledger/consensus protocol**, MQ chỉ là một phần luồng truyền.

## 17. Ordering xuyên topic, service, region và fan-out

### 17.1 Hai topics không có cùng một trục offset

~~~text
orders-events:
  order-1001 v1 CREATED
  order-1001 v3 SHIPPED

payments-events:
  order-1001 v2 PAYMENT_CONFIRMED

Consumer đọc hai topics từ hai groups/processes khác nhau.
Không có global broker offset để biết v2 bắt buộc đến trước v3.
~~~

Nếu invariant yêu cầu một **state machine chung**, hoặc publish tất cả transitions vào **một ordered aggregate stream**, hoặc consumer giữ **per-aggregate version/dependency gate** và chỉ apply khi predecessor đã có. Các dịch vụ có thể xuất **domain events khác nhau** nhưng không tự tạo một thứ tự xuyên topic bằng message key giống nhau.

### 17.2 Fan-out và Saga

~~~mermaid
flowchart TB
  ORDER["OrderCreated v1"] --> BR["EventBridge / Event Bus"]
  BR --> INVENT["Inventory service"]
  BR --> PAYMENT["Payment service"]
  BR --> NOTI["Notification service"]
  INVENT --> RES["InventoryReserved event"]
  PAYMENT --> PAID["PaymentConfirmed event"]
  RES --> ORCH["Saga orchestrator / aggregate state machine"]
  PAID --> ORCH
  ORCH --> SHIP["Issue ShippingRequested after guards"]
~~~

**Không gửi ShippingRequested chỉ vì timestamp của PaymentConfirmed trước timestamp InventoryReserved**. Saga orchestrator/DB aggregate phải xác minh đủ dependencies trước khi phát transition tiếp.

### 17.3 Cross-region và disaster recovery

- Cross-region replication/failover có thể làm **producer leader thay đổi**, duplicate/replay hoặc nguồn order bị phân tách; cần fencing để không có **hai writers cùng cấp sequence**.
- Nếu publish vào 2 regions active-active, **same orderId** ở 2 brokers không bảo đảm total order giữa regions trừ khi có shared sequencer/consensus.
- Kafka partition offsets/MessageGroup ordering scope **không tự chuyển thành một global offset giữa hai cluster**.
- Khi failover, cần xác định **last durable aggregateVersion**, replay missing events và chạy business reconciliation.
- Với active-passive DR, phải có runbook fencing old writer và chuyển consumer group/offset position an toàn.

### 17.4 Event time/window không thay causal order

Flink/Spark Structured Streaming có **event-time window và watermark** để xử lý late-arriving data, nhưng watermark giúp tính aggregates theo thời gian **không tự đảm bảo tuần tự state transitions của một order**. Nếu doanh nghiệp cần state machine, phải xây keyed state/version guard; nếu chỉ tính lượt xem theo phút, event-time reorder có thể được xử lý qua window/allowed lateness mà không cần FIFO broker.

## 18. Quan sát ordering: metrics, tracing và alerts

### 18.1 Nhóm metric tối thiểu

| Mục tiêu | Metric | Cần theo dõi |
| --- | --- | --- |
| **Consumer backlog** | RocketMQ ready/inflight/lag, Kafka partition lag | Queue có đang tích tụ không? |
| **Latency** | Broker receive-to-ACK, event-to-business-commit | p95/p99 và queueing time |
| **Group HOL** | Oldest unacked message age per group (app custom nếu cần) | Một group bị chặn lâu? |
| **Ordering violation** | out_of_order_applied_total | **Phải bằng 0**, alert ngay |
| **Version gap** | event_version_gap_total, oldest_gap_age | Có thiếu predecessor? |
| **Duplicate** | duplicate_event_total | Mức retry/redelivery có bất thường? |
| **Failed/retried** | retry_attempts, handler_failure_total | DB/SDK lỗi hay bad schema? |
| **DLQ/discard** | dlq_events_total, discarded_events_total | Có business events biến mất khỏi stream chính? |
| **Hot groups** | top-group message rate, p99 service time | Có một group chiếm tải? |
| **Consumer health** | rebalance count, ownership changes, OOM, shutdown | Có race/offset replay không? |
| **Cost** | MQ requests/ordered messages, retries, message storage | FIFO/tối ưu throughput có hiệu quả? |

### 18.2 Alibaba Cloud metrics đã được công bố

**RocketMQ 5.x** có các dashboard metrics như **consumer lag, ready/inflight messages, consumer lag latency**, và **rocketmq_send_to_dlq_messages** theo tính năng/edition, kèm message trace cho **Ordered delivery, MessageGroup, delivery/response times và retry result**. Theo tài liệu, **consumer lag = ready + inflight** ở metric logic. [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards).

**ApsaraMQ for Kafka** có **latest offset – consumer offset** theo partition, tính tổng thành accumulated messages. Dashboard aggregate không thay khả năng phát hiện **một partition hot**. [Kafka message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking).

**RabbitMQ** theo dõi Ready/Unack, consumer connections, ACK latency, DLQ và active consumer status; **SMQ FIFO** theo dõi visible/inflight, visibility timeout, receive/deletion failures và group retry; metric names phụ thuộc service/edition. **Không tự đặt metric giả rồi coi là CloudMonitor built-in**: các metric business như event_version_gap_total cần **instrument trong app**.

### 18.3 Log envelope phục vụ truy vết

~~~json
{
  "service": "orders-projection",
  "topic": "orders-events-fifo-lab",
  "consumerGroup": "orders-projection-ordered-lab",
  "aggregateId": "order-1001",
  "eventId": "evt-order-1001-v3",
  "aggregateVersion": 3,
  "lastAppliedVersionBefore": 2,
  "deliveryAttempt": 2,
  "result": "APPLIED",
  "dbCommitMs": 21,
  "ackAfterCommit": true,
  "traceId": "trace-demo-003"
}
~~~

Không log payload PII, access token hoặc payment card data để tiện debug. Ghi **business IDs đã được phân loại**, hash/mask nơi cần, retention và quyền truy cập logs. Nếu dùng RocketMQ broker message ID để trace, vẫn cần eventId riêng để phân biệt redelivery/republication.

### 18.4 Mẫu alert policy

~~~yaml
# Tài liệu requirements nội bộ, không phải OpenAPI payload.
pipeline: orders-projection
ordering_scope: aggregateId
slo:
  out_of_order_business_commits: 0
  max_version_gap_age_seconds: 120
  max_p99_event_to_commit_ms: 5000
alerts:
  - event_version_gap_total_increasing
  - out_of_order_applied_total_positive
  - dlq_events_total_positive
  - consumer_lag_latency_above_slo
  - consumer_rebalances_spiking
  - hot_group_processing_age_above_slo
owner: order-platform
~~~

Đây là ngưỡng **minh họa**, không phải SLA broker. Một group ít traffic với no-op mới vẫn có thể hiển thị lag 0, trong khi event trước đã bị discard; vì vậy phải kết hợp **source outbox count, lastAppliedVersion, DLQ và reconciliation**.

## 19. Bảo mật và vận hành trên ECS, ACK, Function Compute

**Ordering không thay security.** Một attacker có quyền publish với cùng group key có thể thêm event giả “ORDER_PAID” hoặc replay event cũ vào pipeline dù broker giao rất đúng thứ tự. Phải xác thực **ai được publish/consume**, dữ liệu được phép và tính hợp lệ của transition.

### 19.1 Quyền quản trị so với data-plane access

| Dịch vụ | Quản trị cloud | Quyền producer/consumer | Đừng nhầm |
| --- | --- | --- | --- |
| RocketMQ 5.x | RAM/operator để tạo topic, group, instances | Instance credentials/auth mode theo endpoint/edition và topic/group privileges | RAM FullAccess không tự tạo đúng DB user hoặc idempotency |
| ApsaraMQ for Kafka | RAM control plane, vSwitch/SG | Kafka protocol authentication (SASL/SSL theo edition/config) và topic/group ACL | Kafka key không phải user credential |
| SMQ FIFO | RAM/STS policies cho Queue/Topic APIs | Role có SendMessage/ReceiveMessage/DeleteMessage đúng resource | MessageGroupId không phải security boundary |
| RabbitMQ | RAM instance management | AMQP user/vhost/permissions, TLS | Single Active Consumer không chứng minh publisher đáng tin |
| EventBridge | RAM/event-bus policies | Event source permissions, target execution permissions | Event Bus rule không tự hạn chế dữ liệu trong payload |
| Function Compute | RAM function/execution role | Permissions gọi đúng MQ topic/queue và secret store | Không dùng root AccessKey trong function |

**Tên exact policies/API permissions** khác theo dịch vụ và edition. Đừng tạo một role có AdministratorAccess để khắc phục bất kỳ lỗi kết nối nào; trước tiên phân biệt **VPC/SG, endpoint, TLS, authentication, authorization và message type**.

### 19.2 Network architecture

~~~mermaid
flowchart TB
  CLIENT["Client HTTPS"] --> ALB["ALB / API Gateway"]
  ALB --> APP["Spring Boot orders-api"]
  subgraph VPC["Application VPC"]
    APP --> RDS["RDS canonical + Outbox"]
    APP --> MQ["RocketMQ 5.x VPC endpoint / Kafka private endpoint"]
    MQ --> ACK["ACK Consumers"]
    MQ --> FC["FC trigger/adapter nếu supported"]
    ACK --> PROJ["RDS projection"]
  end
  APP --> SEC["Secrets Manager / KMS via approved role"]
  MQ --> AUDIT["CloudMonitor / message trace / application metrics"]
~~~

Nguyên tắc:

1. Ưu tiên **VPC/private endpoints**, network rules chỉ mở đúng producer/consumer source CIDRs và ports.
2. Không bật **public endpoints/whitelist 0.0.0.0/0** chỉ vì consumer timeout khi gửi hoặc nhận.
3. Dùng **TLS** khi cần và được service/edition hỗ trợ; xác minh server certificates, không tắt verify.
4. Producer và consumer không dùng chung toàn bộ quyền: producer chỉ publish topic cho phép, consumer chỉ subscribe đúng group/topic.
5. Tạo **consumer group riêng cho mỗi logical projection/subscriber** cần tiến độ đọc độc lập; tránh dùng một group chung cho inventory và notification nếu chúng phải nhận đầy đủ events.
6. Cấu hình **RDS least-privilege account** cho consumer state updates, không dùng DBA privileged.
7. Bảo vệ **DLQ** vì message body có thể chứa dữ liệu nhạy cảm; chỉ đội incident có quyền replay, có audit.

### 19.3 Security và ordering có liên quan nhau

- Nếu **source được phép publish message với aggregateVersion giả**, broker FIFO sẽ giao message giả đúng thứ tự. Cần validate publisher identity, schema, state transitions và version từ trusted source.
- Nếu một consumer đọc **toàn bộ topic** nhưng không áp dụng tenant authorization, dữ liệu của tenant khác có thể bị lộ dù GroupId là tenantId.
- Nếu DLQ có thể được sửa tùy ý, replay event sai version có thể làm hỏng projection; cần change approval và immutable audit.
- Nếu producer/consumer log **payload PII/secret** vào trace, nguy cơ lộ dữ liệu tăng; nên log eventId/group/version và redacted metadata.
- Với **cross-region replication**, xem data residency/cross-border requirements và mã hóa; không coi một topic mirror là failover tự bảo toàn causal order.

### 19.4 Spring Boot và ACK configuration

**Producer:**

- Gắn business event envelope có **aggregateId, eventId, aggregateVersion, schemaVersion, traceId**.
- Gửi từ **transactional outbox relay** có per-key ordering.
- Đặt broker endpoint/credentials qua runtime secret injection, không commit vào application.yml hoặc Dockerfile.
- Quan sát client send retries/ACK latency và không dùng fire-and-forget cho transaction critical.

**Consumer:**

- Đảm bảo consumer group **ordered** và đúng queue/topic type.
- **Synchronous handler** cho một group hoặc keyed executor có fencing; không ACK trước business commit.
- Dùng DB idempotency và version guard, giới hạn transaction timeout, connection pool theo replicas.
- Khi Pod shutdown, stop pulling, drain inflight work, ACK/commit những message đã hoàn tất rồi release consumer; không kill vội khiến retry storm.
- Đặt readiness/liveness probes hợp lý: MQ outage có thể ảnh hưởng readiness, nhưng không nên restart mọi Pods liên tục do dependency tạm lỗi.

**Function Compute/EventBridge adapters:** concurrency có thể tăng rất nhanh; nhiều invocations cùng aggregateId không tự có single producer. Dùng **keyed sequencing/lease hoặc version guard**, hoặc gửi vào đúng FIFO broker và kiểm thử source order.

## 20. Chi phí ordering và bài toán tính sẵn sàng

### 20.1 Các hạng mục chính

| Giải pháp | Phí/đánh đổi cần xét | Điều dễ bỏ sót |
| --- | --- | --- |
| RocketMQ 5.x FIFO | Ordered message billing, instance/topic/throughput/storage theo edition | Group retry, DLQ storage, traces |
| RocketMQ ordered consumer group | Ordered delivery có thể tính phí ordered cho các messages nhận | Không bật ordered cho nhóm notifications không cần |
| Kafka Cloud Storage | Storage/requests/instance/partitions theo edition | Reconciliation/version guard nếu failover reorders |
| Kafka Local Storage/Professional | Capacity/edition phí khác, strict partition order có availability trade-off | Broker failure làm partition ghi tạm unavailable |
| SMQ FIFO | Queue/topic requests/storage theo loại và region | FIFO region support, retries/visibility/DLQ |
| RabbitMQ Single Active Consumer | Subscription/edition và chi phí instance | Thấp parallelism một queue, standby consumers |
| EventBridge Event Bus/Stream | Event API/routing/transforms/targets/attempts | Fan-out và destination charges |
| RDS outbox/projection | DB write/index/row locks, dedup storage | Retention, cleanup, purging processed events |
| Monitoring/DR | SLS, traces, CloudMonitor, OSS archive, backup | Incident replays và data quality checks |

**Không khẳng định một mô hình luôn rẻ nhất.** Cần cùng throughput, business correctness, p99 SLO, HA, retention, data size và region. Các tariff/limits cập nhật theo edition; xem [RocketMQ ordered messages billing note](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) và pricing của service tại thời điểm triển khai.

### 20.2 Công thức TCO minh họa

~~~text
Monthly event processing TCO ≈
    MQ instance/capacity charges
  + billed messages / requests / ordered-delivery surcharge (if any)
  + retry / DLQ / storage retention
  + network egress / cross-region
  + consumer ECS/ACK/FC CPU and memory
  + RDS outbox + dedup + projection writes
  + traces / log storage / monitoring
  + operational recovery and replay cost

Cost per 1M business-verified events =
    Total monthly TCO
  / Number of events whose business invariant verification PASS
    × 1,000,000
~~~

Nếu có 1 triệu **broker attempts** nhưng 10% là duplicate/retry và 2% vào DLQ chưa giải quyết, số **business-verified events** nhỏ hơn 1 triệu. Không tối ưu chỉ bằng cost per API call mà bỏ qua pipeline correctness.

### 20.3 Availability vs strict order

Trên Alibaba Cloud Kafka, **Local Storage Partitionally Ordered Message** giữ trật tự trong partition khi broker failure nhưng có thể **tạm từ chối ghi trên partition bị ảnh hưởng**. Cloud Storage/Normal có thể tiếp tục phục vụ linh hoạt hơn nhưng chấp nhận tình huống một số messages out-of-order khi failover. Quyết định là business trade-off: hệ thống inventory projection có version guards có thể chọn availability; hệ thống giao dịch yêu cầu trình tự nghiêm ngặt có thể ưu tiên strict partition order và chịu tạm dừng.

**Tối ưu độ sẵn sàng bằng cách bỏ ordering** chỉ hợp lý khi business đã được thiết kế để chịu reordering hoặc có **version guard/compensation**.

## 21. Runbook troubleshooting ordering

| Triệu chứng | Nguyên nhân khả dĩ | Điều tra ưu tiên |
| --- | --- | --- |
| RocketMQ FIFO message bị từ chối | Topic không phải FIFO, thiếu MessageGroup | MessageType, SDK/client, topic Console |
| RocketMQ nhận v2 trước v1 | Nhiều producers/threads cùng group | Outbox relay ownership, send sequence/ACK |
| RocketMQ group bị kẹt | Poison event/retry nhiều, handler DB deadlock | Client logs, message trace, retry policy |
| RocketMQ v3 chạy sau khi v2 vào DLQ | Hết retries group được unblock | Version gap, DLQ retain, reconciliation |
| RocketMQ 5.x group xử lý concurrent ngoài ý muốn | Consumer group đang Concurrent | Delivery mode trong Console |
| RocketMQ 4.x → 5.x bị đảo thứ tự | Chưa drain messages cũ khi đổi routing | Migration protocol, queues, MessageGroupHash |
| Kafka cùng orderId ở 2 partitions | Đổi partitions/partitioner hoặc key khác | Partition metadata, key values, routing version |
| Kafka Normal đảo thứ tự sau failover | Cloud Storage semantics | Chọn Local Storage hoặc version guard |
| Kafka DB commit sai dù offsets tăng | Async handler / commit trước DB | Executor/threads, offset commit policy |
| Kafka lag chỉ ở một partition | Hot key, slow DB, rebalance | Per-partition lag, top keys, consumer logs |
| SMQ FIFO báo FifoMissingMessageGroupId | Producer không gửi MessageGroupId | SDK request, FIFO queue/topic type |
| SMQ FIFO không hiện ở Singapore | Region chưa hỗ trợ FIFO | Feature region support, Alibaba support |
| SMQ E1 bị redeliver | Visibility timeout hết hoặc DeleteMessage fail | Handler duration, receipt handle, dedup |
| RabbitMQ queue có multiple active consumers | Chưa bật x-single-active-consumer | Queue args, edition, create/redeclare |
| RabbitMQ single active mà DB state sai | Prefetch/async handlers/ACK timing | Manual ACK, handler seriality |
| EventBridge fan-out xử lý khác thứ tự | Target retries/latency độc lập | Per-target trace, version/dependency gates |
| Business total sai khi retry | Thiếu idempotent DB update | EventId unique, version guard, transactions |
| Replayed old event ghi đè state mới | Dùng timestamp/overwrite không có version | Optimistic conditional UPDATE |
| DLQ tăng đột biến | Schema change, auth, DB outage | DLQ retention, first failing event, alert |

### 21.1 Trình tự điều tra thực tế

~~~text
1. Tên service + region + instance/edition + message type + SDK version
          ↓
2. Xác định ordering scope: group / partition / queue / no order
          ↓
3. Kiểm tra production:
   publisher count, outbox/version, keyed routing, send ACKs
          ↓
4. Kiểm tra broker:
   FIFO topic, ordered group, storage engine, partitions,
   offsets/queue mapping, retry/DLQ
          ↓
5. Kiểm tra consumer:
   concurrency, async work, DB commit vs ACK/offset,
   visibility timeout, rebalance
          ↓
6. Kiểm tra business:
   lastAppliedVersion, duplicate/gap/conflict, state transition
          ↓
7. Recovery:
   fix root cause, replay missing event, reconcile canonical data,
   run fault test and review cost/security
~~~

### 21.2 Sự cố mất ordering: containment trước

Nếu phát hiện **out_of_order_applied_total** tăng:

1. **Tạm dừng consumer apply** tại scope bị ảnh hưởng hoặc bật safe mode; không tiếp tục ghi sai.
2. Ghi lại **topic, partition/group, offsets/message IDs, eventIds, version, consumer group, broker incident timeline**.
3. Chặn producer/relay bị lỗi và sửa routing/async handler.
4. Đối chiếu DB canonical với projection, phục hồi từ checkpoint/snapshot hoặc replay có phiên bản.
5. Chỉ mở lại throughput khi các invariants trọng yếu đạt PASS và có owner xác nhận.

Đừng xóa hàng loạt messages hoặc reset Kafka offsets thẳng về **latest** để “xóa lag”: thao tác này có thể **bỏ qua sự kiện chưa được xử lý** và làm mất khả năng khôi phục trạng thái.

## 22. Bài lab: kiểm thử ordering và phạm vi bảo đảm

**Mục tiêu chung:** chứng minh chính xác **phạm vi ordering** bằng thí nghiệm dương/âm, thay vì chỉ gửi một chuỗi messages rồi kết luận broker “FIFO toàn topic”. Sử dụng dữ liệu giả, **tài khoản lab** và budget được phê duyệt. Không gây broker failure, reset offsets hoặc xóa queues trên hạ tầng dùng chung/production.

### 22.1 Lab A — RocketMQ 5.x FIFO theo orderId

**Chuẩn bị:**

| Resource | Giá trị minh họa | Kiểm soát |
| --- | --- | --- |
| Region | ap-southeast-1, nếu edition có hỗ trợ | Kiểm tra Console trước |
| Instance | RocketMQ 5.x lab | Private/VPC endpoint |
| Topic | orders-events-fifo-lab | **MessageType FIFO** |
| ConsumerGroup | orders-projection-ordered-lab | **Ordered delivery mode** |
| Source | Spring Boot/ECS producer lab | Serial send cùng group |
| Destination | RDS projection DB lab | Event ID dedup + version guard |
| Observability | Message trace, CloudMonitor | Lag/retries/DLQ |

**Các bước:**

1. Tạo topic FIFO và consumer group ordered theo hướng dẫn Console/version; kiểm tra role/endpoint/TLS.
2. Dùng producer Java mục 6 gửi cho **order-1001** các event v1/v2/v3, mỗi event giữ cùng MessageGroup=order-1001.
3. Tạo các events xen kẽ cho **order-1002** v1/v2; cho chúng group=order-1002.
4. Trong consumer RDS projection, ghi **eventId, group, version, broker ID, startTime, DB commitTime và ACKTime**.
5. Chạy 2–4 consumer instances (trong quota). Kiểm tra **per-order appliedVersion** vẫn liên tục và **khác order có thể interleave**.
6. Cố tình xử lý v2 chậm trong **order-1001** (delay 2–3 giây), đo v3 có bị chặn còn order-1002 vẫn tiến.
7. Gây lỗi lab có kiểm soát cho v2 (throw/return FAILURE) và đo retry; không vượt DLQ retention chưa được bật.
8. Bật **Retain Dead-letter Messages**, chạy case poison v2 vượt retry budget theo chính sách ngắn của lab; kiểm tra message xuất hiện DLQ, v3 không được làm hỏng projection nhờ version gap.
9. Dùng lại eventId v1 để publish duplicate; DB dedup phải bảo vệ side effects.
10. Dọn consumer group/topic/RDS lab và DLQ theo chính sách, không xóa data gốc/nguồn khác.

**Kết quả kỳ vọng:**

~~~text
order-1001 applied versions: [1, 2, 3]
order-1002 applied versions: [1, 2]

Cross-order processing:
  B1 có thể commit giữa A1 và A2 — hợp lệ.

While A2 fails:
  A3 must NOT commit before A2 is repaired/replayed.
  B2 may continue without waiting for A2.

Duplicate A1:
  One durable business effect; duplicate event acknowledged safely.
~~~

### 22.2 Lab B — Kafka partition ordering

1. Nếu budget và edition cho phép, tạo **ApsaraMQ for Kafka Professional Local Storage** topic **Partitionally Ordered Message**; so sánh với topic **Cloud Storage Normal** nếu có môi trường lab riêng.
2. Đặt partitions=4 hoặc một con số ít dễ quan sát, **không đổi partitions sau khi gửi những records có state continuity**.
3. Publish key order-1001 với version 1,2,3; key order-1002 với version 1,2; log **partition/offset từ SendReceipt/RecordMetadata**.
4. Tạo consumer group có 2 consumers; theo dõi partition assignments và offsets.
5. Tăng số consumers lên 6; quan sát **không có throughput tăng tương ứng vì chỉ có 4 partitions**.
6. Mô phỏng handler E1 chậm và E2 nhanh bằng một executor pool; chứng minh nếu async commit không có fencing, **DB effects có thể đảo thứ tự** dù poll records theo offsets đúng.
7. Sửa consumer sang xử lý tuần tự per partition và commit offsets **sau DB transaction**; bật version guard.
8. Simulate crash **sau DB commit nhưng trước offset commit**, khởi động lại consumer, xác minh duplicate được bỏ qua.
9. Lập kế hoạch thay partition count bằng **topic mới/drain+cutover** thay vì sửa tại chỗ trên stream nghiệp vụ có thứ tự.

**Không tự ép broker failover ở dịch vụ managed production** để chứng minh Cloud/Local Storage. Dùng hướng dẫn chính thức cộng fault tests trên môi trường chuyên dụng có đủ quyền/budget, hoặc thiết kế version guard để chịu failover của Cloud Storage.

### 22.3 Lab C — SMQ FIFO hay RabbitMQ SAC?

**SMQ FIFO:**

- Nếu ở **China (Hangzhou/Shanghai/Shenzhen)** hoặc region đã được bật FIFO qua support, tạo FIFO Queue/Topic và SendMessage có MessageGroupId.
- Nếu dùng **Singapore** mà FIFO chưa có trong Console, **không chọn Standard Queue rồi gắn MessageGroupId và tuyên bố FIFO**.
- Gửi A1/A2, B1/B2; Receive A1 rồi giữ chưa Delete; quan sát A2 bị chặn, B có thể tiếp tục.
- Để visibility timeout hết trên dữ liệu lab; quan sát redelivery A1, xác nhận dedup/version guard.
- Kiểm tra FIFO topic chỉ subscribe FIFO queue, FIFO DLQ type tương thích.

**RabbitMQ SAC:**

- Nếu edition hỗ trợ, tạo queue mới với **x-single-active-consumer=true**.
- Tạo 3 consumer connections; chỉ **một active** tại một thời điểm.
- Bật **manual ACK/prefetch=1**; ghi thứ tự delivery và business commit.
- Ngắt active consumer trong lab, đo failover và redelivery; test một event được xử lý trước crash nhưng chưa ACK.
- Không khẳng định có per-order parallelism trên cùng SAC queue nếu chỉ có một active handler.

### 22.4 Lab D — Version guard chống message đến sai thứ tự

Không cần tạo cloud resource nếu muốn thử logic tại application layer. Input:

~~~json
[
  {"eventId":"e1","orderId":"order-1001","version":1,"type":"CREATED"},
  {"eventId":"e3","orderId":"order-1001","version":3,"type":"SHIPPED"},
  {"eventId":"e2","orderId":"order-1001","version":2,"type":"PAID"},
  {"eventId":"e2","orderId":"order-1001","version":2,"type":"PAID"},
  {"eventId":"e4","orderId":"order-1001","version":4,"type":"DELIVERED"}
]
~~~

**Bộ kiểm thử:**

| Input | Projection trước | Kết quả đúng |
| --- | --- | --- |
| e1 v1 | Version 0 | CREATED, version 1 |
| e3 v3 | Version 1 | Gap expected v2, chưa commit |
| e2 v2 | Version 1 | PAID, version 2 |
| e2 v2 duplicate | Version 2 | Không có side effect thêm |
| Replay e3 v3 | Version 2 | SHIPPED, version 3 |
| e4 v4 | Version 3 | DELIVERED, version 4 |
| e2 v2 với payload khác | Version 4 | Quarantine/conflict, không ghi đè |

Thử chạy **10 threads gửi lặp** và kiểm tra unique DB constraints + optimistic guard bảo vệ state. Không dùng map trong memory của một Pod làm nguồn dedup duy nhất: Pod khác hoặc restart sẽ không có dữ liệu đó.

### 22.5 Bảng bằng chứng lab

| Bằng chứng | Vì sao cần? |
| --- | --- |
| Console topic MessageType và group delivery mode | Xác minh topology, tránh sai cấu hình |
| MessageGroup/key và broker partition/offset | Chứng minh scope |
| Producer send timestamps và receipts | Điều tra concurrent producer/retries |
| RDS consumed_events và lastAppliedVersion | Chứng minh business commit order |
| Message trace/lag/retry/DLQ | Chứng minh failure recovery |
| Test negative: group khác xen kẽ hợp lệ | Không ngộ nhận global order |
| Test duplicate/crash/poison | Chứng minh idempotency và gap handling |
| Cost/TPS/latency measurements | Đánh giá đánh đổi FIFO |

**PASS của bài lab** là business state đúng sau failure, không chỉ danh sách log có vẻ sắp xếp tăng.

## 23. Tình huống thiết kế và đáp án gợi ý

### A. Sự kiện đơn hàng phát từ ba microservices

Order service phát CREATED, Payment service phát PAID, Shipping service phát SHIPPED. Cả ba publish cùng RocketMQ MessageGroup=order-1001 nhưng chạy trên ba ECS instances khác nhau.

1. Broker có tự biết PAID phải trước SHIPPED không?
2. Điều kiện **single/serialized producer** của RocketMQ 5.x bị ảnh hưởng ra sao?
3. Thiết kế Aggregate Order State + outbox như thế nào?
4. Có cần dùng group toàn bộ "orders" để giữ business order?
5. Nếu PAID event bị delay, consumer xử lý SHIPPED nên làm gì?

**Định hướng:** cùng group chỉ giữ broker arrival order; cần source sequencing/aggregate version/state machine. Không dùng một global group toàn bộ đơn hàng nếu các đơn độc lập.

### B. Kafka mở rộng từ 8 lên 24 partitions

Một hệ thống CDC đang publish theo customerId vào topic Kafka, và nhóm vận hành muốn tăng partitions để giảm lag.

1. Tại sao records cũ và mới cùng customerId có thể nằm trên partitions khác nhau?
2. Tăng consumer count trước có giải quyết được hot partition không?
3. Làm sao triển khai topic mới với routing/partition version mà không mất per-customer order?
4. Vì sao Cloud Storage Normal không giống Local Storage Partitionally Ordered trong broker failure?
5. Cần dùng DB version guard nào?

**Định hướng:** partition expansion làm đổi key-to-partition mapping; cần cutover/drain/canonical version và partition-aware consumer. Local Storage strict partition order đổi lấy khả năng tạm ngừng writes trên affected partition.

### C. Một message thanh toán bị vào DLQ

RocketMQ FIFO group order-123 nhận v1 CREATED, v2 PAID lỗi do DB permission, v3 SHIPPED đang chờ. Sau maximum retries, v2 vào DLQ và broker tiếp tục mở v3.

1. Vì sao broker không còn chặn group nhưng business vẫn sai?
2. Nếu dead-letter retention chưa bật, event v2 có thể ra sao?
3. Có nên ACK v3 rồi đợi người vận hành giải quyết sau không?
4. Phải chạy recovery/replay/repair ra sao?
5. Alert nào phải nổ?

**Định hướng:** DLQ retention phải bật; version gap chặn v3 commit, replay v2 sau khi sửa quyền và đối soát DB. DLQ ingress, gap age và business invariant alerts.

### D. Chạy RabbitMQ với 10 consumers và yêu cầu total FIFO

Một queue có 10 competing consumers và prefetch=50, mỗi message gọi API mất thời gian khác nhau.

1. Vì sao publish order không bảo đảm commit order?
2. Single Active Consumer thay đổi chuyện gì?
3. Vì sao prefetch=1/manual ACK là baseline lab an toàn?
4. Nếu queue active consumer chết, duplicate có thể xuất hiện ở đâu?
5. Trade-off throughput và HA là gì?

**Định hướng:** dùng SAC queue với ordered storage/delivery và synchronous business handler; failover requeue/unacked vẫn cần idempotency, throughput queue có giới hạn.

### E. EventBridge gửi cùng event tới ba targets

EventBridge bus đưa OrderCreated tới Function Compute, RocketMQ, webhook ERP. Sau đó OrderCancelled đi theo cùng các rules. Webhook ERP chậm, FC rất nhanh.

1. Có thể cam kết cùng một trật tự commit xuyên ba targets không?
2. Có nên dùng timestamp làm global sequence?
3. Nếu ERP phải thấy CREATED trước CANCELLED, nên thiết kế gì?
4. Khi nối EventBridge → RocketMQ FIFO, cần xác nhận trường nào được preserve/map?
5. Fan-out retry của EventBridge có thể tạo duplicate không?

**Định hướng:** Event Bus là routing, không phải total-order sequencer; dùng per-target aggregateVersion/idempotency hoặc FIFO adapter có group mapping, và xác nhận connector support.

### F. SMQ FIFO ở Singapore

Một kiến trúc sư dự định dùng SMQ FIFO Queue tại Singapore vì giao diện SMQ có chức năng Queue Model.

1. Theo tài liệu 09/2026, những region nào được liệt kê cho FIFO?
2. Có thể dùng Standard Queue thay thế mà vẫn bảo đảm order không?
3. Phương án Alibaba Cloud nào có thể PoC thay thế?
4. Nếu xin bật FIFO ở region khác, kiểm tra API/quota và DLQ thế nào?
5. Nếu yêu cầu global order, MessageGroupId per order có đáp ứng không?

**Định hướng:** xác nhận region trước; Standard Queue không FIFO. Thử RocketMQ 5.x FIFO hoặc Kafka Professional Local Storage (nếu được cung cấp); mỗi nhóm không tạo total order.

### G. Ví điện tử cần quyết định số dư

Các event DEPOSIT/WITHDRAW được publish trên RocketMQ FIFO group accountId, consumer cập nhật số dư.

1. Có thể dựa hoàn toàn vào FIFO để tránh double withdraw không?
2. Khi consumer crash sau RDS commit trước ACK, cần xử lý gì?
3. Nếu có hai account cùng tham gia một transfer, per-account ordering có đủ cho atomic transfer không?
4. Ledger cần những constraints/transaction boundaries gì?
5. Vì sao phải có idempotency/payment reference và reconciliation?

**Định hướng:** FIFO hữu ích để serialize per-account notifications, nhưng monetary correctness cần **ACID ledger, unique transaction IDs, atomic debit/credit hoặc Saga có compensation rõ**, kiểm soát funds invariant và replay-safe handler.

## 24. Những ngộ nhận thường gặp về ordering

| Ngộ nhận | Phân biệt đúng |
| --- | --- |
| “MQ luôn bảo đảm FIFO toàn topic.” | Phải xác định per queue/partition/group và message type |
| “Cùng MessageGroup là đủ, producer nào cũng được.” | RocketMQ 5.x yêu cầu **single/serial send** để bảo đảm production order |
| “Broker giao đúng thì RDS sẽ commit đúng.” | Async handlers, locks, retries có thể đảo side effects |
| “FIFO đồng nghĩa exactly once.” | Duplicate/redelivery vẫn có thể xảy ra; cần durable dedup |
| “eventId và MessageGroup là một.” | Event ID xác định logical event, Group xác định ordering scope |
| “Lấy System.currentTimeMillis làm sequence là đủ.” | Clock skew, equal timestamps, retry/backfill phá assumptions |
| “Dùng group hằng số cho toàn topic cho chắc.” | Tạo bottleneck/head-of-line blocking không cần thiết |
| “RocketMQ 4.x sharding key giống hệt MessageGroupHash 5.x.” | APIs và producer routing/upgrade behavior khác |
| “RocketMQ FIFO retry sẽ tự bảo đảm không mất bất biến nghiệp vụ.” | Hết retries có thể skip/DLQ; version gap cần xử lý |
| “DLQ chắc chắn giữ message mãi.” | RocketMQ 5.x dead-letter retention **không bật mặc định** theo tài liệu |
| “Kafka mọi edition strict order khi broker failure.” | Alibaba Cloud phân biệt Normal/Cloud Storage và Partitionally Ordered/Local Storage |
| “Thêm Kafka partitions chỉ tăng capacity, không đổi order.” | Key routing có thể đổi và chia cùng entity vào nhiều partitions |
| “Kafka offset là global sequence.” | Offset chỉ có ý nghĩa trong cùng topic-partition |
| “Kafka auto-commit trước DB để giảm lag.” | Crash sau commit offset trước DB có thể làm mất business effect |
| “SMQ Standard Queue chỉ cần thêm MessageGroupId là FIFO.” | Phải tạo **FIFO Queue/Topic**, có giới hạn region/type |
| “SMQ FIFO hỗ trợ Singapore vì SMQ Standard có ở đó.” | Kiểm tra FIFO regional availability riêng; docs 09/2026 giới hạn China |
| “RabbitMQ có nhiều consumers thì vẫn strict commit order.” | Ordered consumption cần Single Active Consumer và serial handler/ACK |
| “EventBridge Bus fan-out giữ global order giữa targets.” | Mỗi target có processing/retry độc lập |
| “Event Stream ordered nghĩa downstream sink luôn commit đúng.” | Phải kiểm chứng source partition, connector và target semantics |
| “Outbox tự bảo đảm FIFO dù nhiều workers đọc cùng key.” | Relay cần per-key serialized publish/fencing |
| “ACK sau khi spawn Future là ACK sau xử lý.” | Future có thể fail/commit sau ACK; phải đợi durable commit |
| “Poison event chuyển DLQ thì mọi thứ đã ổn.” | Group unblocked nhưng projection có thể thiếu version |
| “Chỉ cần consumer lag=0 là dữ liệu đúng.” | Event bị skip/discard và version gap vẫn có thể tồn tại |
| “FIFO là lựa chọn luôn an toàn và rẻ nhất.” | Có latency/HOL/availability và billing trade-offs |

## 25. Checklist thiết kế ordering trước production

**Nghiệp vụ và source order**

- [ ] Đã nêu rõ **business invariant** nào thực sự cần trật tự, không áp FIFO cho mọi event.
- [ ] Đã xác định scope: **global, topic/queue, partition, group hoặc aggregateId**.
- [ ] Ordering key ổn định qua retries, deployments, schema versions và consumers.
- [ ] Mỗi logical event có **eventId riêng**, aggregateVersion nguồn và traceId.
- [ ] Business version được cấp **atomically** trong canonical transaction hoặc nguồn sequencer có fencing.
- [ ] Đã xem xét **multiple producers**, concurrent sends, CDC/outbox relay và source-of-truth commit ordering.
- [ ] Outbox relay có **per-key serialization**, không dùng SKIP LOCKED sai dẫn tới v3 publish trước v2.
- [ ] Có kế hoạch **backfill/replay** không thay event IDs/aggregate versions tùy tiện.

**Broker và delivery semantics**

- [ ] RocketMQ 5.x topic **MessageType FIFO** và consumer group **ordered delivery**; producer send tuần tự per MessageGroup.
- [ ] Nếu RocketMQ 4.x, đã dùng sharding key/ordered listener tương ứng và biết khác biệt migration 5.x.
- [ ] Đã phân biệt **RocketMQ MessageGroupHash và physical queues**, tránh group hotspot.
- [ ] Với Kafka, key và partitioner ổn định, planned partitions và consumer count/offset commit đúng.
- [ ] Với Alibaba Cloud Kafka strict broker-failure order, đã xác nhận **Local Storage/Professional/Partitionally Ordered** và availability trade-off.
- [ ] Nếu dùng Kafka Normal Cloud Storage, consumer có version guard cho trường hợp failover/reorder.
- [ ] Với SMQ FIFO, đã xác nhận **region availability, FIFO Queue/Topic, MessageGroupId, FIFO DLQ**.
- [ ] Với RabbitMQ, edition hỗ trợ **Single Active Consumer**, queue declaration và manual ACK đúng.
- [ ] Với EventBridge fan-out, không hứa total order xuyên targets; xác minh message group mapping của connector nếu dùng FIFO sink.
- [ ] Delayed/scheduled/transactional message types chỉ dùng theo compatibility của đúng broker version.

**Consumer correctness**

- [ ] Handler giữ **per-group/partition serial processing**, không dispatch bất đồng bộ rồi ACK sớm.
- [ ] ACK/Delete/offset commit **sau DB business transaction commit**.
- [ ] Có durable unique constraint cho **eventId** và **(aggregateId, aggregateVersion)**.
- [ ] Có version guard cho duplicate, stale, gap và conflicting events.
- [ ] Business state machine từ chối **illegal transitions** ngay cả khi FIFO delivery hợp lệ.
- [ ] Crash sau DB commit trước ACK đã được test, không nhân đôi side effects.
- [ ] Retry policy bounded, có jitter/backoff và không tạo thác tải lên RDS.
- [ ] **Retain DLQ** đã được bật nếu broker yêu cầu; có owner/retention/replay approval.
- [ ] Poison message/HOL có runbook; không ACK skip vô điều kiện cho money/order critical events.
- [ ] Khi consumer rebalance/shutdown, có drain/fence in-flight workers và commit offsets đúng.

**Availability, performance và chi phí**

- [ ] Đã đo throughput và latency theo **hot groups/partitions**, không chỉ QPS tổng.
- [ ] Có capacity kế hoạch cho MQ queues/partitions, consumer replicas và RDS connection pools.
- [ ] Việc tăng partitions/shards có **cutover/transition plan** để không phá key order.
- [ ] Có các metric/alert **event version gap, out-of-order applied, duplicate, retry/DLQ, lag latency, group HOL**.
- [ ] Log/trace chứa eventId, group, version, partition/offset, commit/ACK nhưng không rò rỉ secrets/PII.
- [ ] Đã thử failover, duplicate, replay, broker unavailable, consumer crash, scaling/rebalance trên lab.
- [ ] Đã xác nhận **private VPC, TLS/auth, RAM/ACL, consumer DB least privilege**.
- [ ] Có backup/restore/reconciliation cho canonical DB và các read projections.
- [ ] Chi phí ordered messages, retries, DLQ, Kafka storage edition, consumer compute, RDS outbox được dự toán.
- [ ] Có chủ sở hữu incident, SLO business correctness và test kế hoạch release/rollback.

## 26. Tài liệu Alibaba Cloud chính thức

Tất cả liên kết tham khảo được đối chiếu với tài liệu Alibaba Cloud công bố đến **tháng 11/2026**. Khi triển khai cần kiểm tra thêm **region, instance edition, message type, topic storage engine, SDK version, ACL và pricing** trong account thật.

### RocketMQ 5.x FIFO và retry

- [RocketMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — production/consumption order, MessageGroup, FIFO topic, Push/SimpleConsumer và retry blocking.
- [RocketMQ 5.x — Producer load balancing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/load-balancing-for-producers) — MessageGroupHash, hash routing, hot groups, migration 4.x→5.x.
- [RocketMQ 5.x — Message types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — FIFO/Normal/Delay/Transaction và message attributes.
- [RocketMQ 5.x — Message queues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues) — queue log, offsets và storage ordering.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/SimpleConsumer retry state machines.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — dead-letter retention mặc định, DLQ policies và replay.
- [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — MessageGroup length, message limits và retry quotas.
- [RocketMQ 5.x — Dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — lag, inflight/ready, retries và DLQ metrics.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — MessageGroup, ordered delivery, attempt times và result.
- [RocketMQ 4.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/ordered-messages) — sharding key, partition scope, legacy SDK.
- [RocketMQ 4.x — Retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/message-retry) — ordered vs normal retry configuration.

### Kafka partition order và managed storage semantics

- [Kafka — Terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms) — partition offset, consumer group, Normal vs Partitionally Ordered Message.
- [Kafka — Create topics and groups](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources) — Cloud/Local Storage và message type.
- [Kafka — Compare storage engines](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines) — failover ordering, local Professional capability.
- [Kafka — Producer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers) — keyed routing, ACK/retry, partition/batching.
- [Kafka — Why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic) — partition expansion và key mapping.
- [Kafka — Message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking) — per-partition/consumer lag.

### SMQ FIFO, RabbitMQ và EventBridge

- [Simple Message Queue — Ordered messages](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message) — FIFO Queue/Topic, MessageGroupId, group locking, visibility, region limits.
- [Simple Message Queue — FIFO support FAQ](https://www.alibabacloud.com/help/en/mns/support/does-mns-support-the-fifo-method-across-queues) — phân biệt ordered và Standard queues.
- [Simple Message Queue — Best-effort standard queue ordering](https://www.alibabacloud.com/help/en/mns/fifo-queue) — vì sao standard queues không có strict FIFO.
- [RabbitMQ — Ordered consumption](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/ordered-consumption) — Single Active Consumer/merge sort và edition support.
- [RabbitMQ — Reject and requeue](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/how-do-i-reject-and-requeue-a-message-for-a-consumer) — basicReject/basicNack, DLX và retry.
- [RabbitMQ — Message duplication](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/possible-causes-and-solutions-for-message-duplication) — redelivery, timeout/ACK failure và idempotency.
- [EventBridge — What is EventBridge](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge) — Event Bus, Event Stream, Event House, routing/fan-out.
- [EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview) — Function Compute, RocketMQ, RabbitMQ và SMQ.
