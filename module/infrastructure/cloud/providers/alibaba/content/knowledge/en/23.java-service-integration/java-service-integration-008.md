# Tích hợp RocketMQ producer và consumer trong ứng dụng Java trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: tài khoản/RAM, VPC, ECS, ACK, OSS, RDS/PolarDB, serverless và tích hợp sự kiện. Một hệ thống Java/Spring Boot bán hàng thường có các dịch vụ **order-service**, **inventory-service**, **payment-service**, **notification-service**, **analytics-service**. Nếu order-service gọi HTTP đồng bộ đến mọi dịch vụ khác, việc gửi email chậm hoặc hệ thống phân tích lỗi có thể làm một yêu cầu đặt hàng bị timeout dù đơn hàng đã ghi vào RDS.

**ApsaraMQ for RocketMQ** cung cấp hạ tầng message broker managed trên Alibaba Cloud. Producer gửi sự kiện đến một **topic**; consumer thuộc các **consumer groups** nhận và xử lý bất đồng bộ. Bài học tập trung vào việc **tích hợp producer và consumer trong ứng dụng Java**, bao gồm các bước chạy đúng giao thức, giao nhận, ACK/retry, tính nhất quán với database, bảo mật, theo dõi và chi phí.

### 1.1. Kết quả đầu ra

Sau bài, người học có thể:

1. Giải thích vai trò **producer, topic, message, consumer, consumer group và broker**.
2. Chọn giữa **RocketMQ 5.x gRPC SDK** và các SDK Remoting/4.x/ONS đang tồn tại.
3. Biết chuẩn bị instance, topic đúng **message type**, consumer group, endpoint và thông tin xác thực.
4. Tạo **Java Producer** gửi **normal message**, đọc SendReceipt/Message ID và quản lý lifecycle.
5. Triển khai **PushConsumer** với MessageListener và **ConsumeResult.SUCCESS/FAILURE**.
6. Triển khai **SimpleConsumer** dùng receive/invisibility/ack và điều khiển concurrency.
7. Đọc JSON body kiểu UTF-8 an toàn từ **MessageView ByteBuffer**.
8. Phân biệt **message ID, business event ID, message key, tag và message group**.
9. Thiết kế consumer **idempotent**, chỉ ACK sau khi transaction nghiệp vụ COMMIT.
10. Áp dụng **transactional outbox** cho RDS + publish; hiểu giới hạn RocketMQ transactional messages.
11. Dùng đúng **Normal/FIFO/Delay/Transaction** topics và các ràng buộc.
12. Chẩn đoán **delivery retries, DLQ, backlog, timeout, duplicate, auth/network và routing**.
13. Đóng gói Java client vào **Spring Boot lifecycle** và triển khai ECS/ACK/SAE.
14. Bảo vệ dữ liệu/credentials bằng **VPC, secret management, TLS** và phân quyền.
15. Đo throughput, latency, consumer lag, retries, DLQ và ước tính chi phí.
16. Thực hiện các bài lab lỗi có kiểm soát, canary/rollback và recovery.

**Phạm vi thời gian:** Tài liệu và bảng SDK được đối chiếu tới **29/11/2026**. Mã ví dụ chọn **ApsaraMQ for RocketMQ 5.x instance + Apache RocketMQ 5.x gRPC Java SDK**. Nếu bạn dùng 4.x instance, ONS SDK hoặc Spring Cloud Stream binder, phải chọn đường tương thích riêng; không thay mỗi hostname để sử dụng mã 5.x gRPC. Đầu vào, message và cấu hình trong bài là **sandbox/placeholder**, không phải bằng chứng đã chạy hệ thống thật. Vòng QA chuyên môn/biên dịch thực nghiệm thuộc công đoạn sau STEP 4.

## 2. Vì sao cần message broker giữa các Java microservices?

### 2.1. Gọi đồng bộ quá nhiều làm tăng coupling

Ví dụ đồng bộ:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as order-service
    participant R as RDS
    participant P as payment-service
    participant N as notification-service
    participant A as analytics-service
    U->>O: POST /orders
    O->>R: Insert order
    O->>P: Authorize payment
    P-->>O: Payment accepted
    O->>N: Send email
    N--xO: Timeout
    O->>A: Track conversion
    A--xO: 503
    O-->>U: Timeout despite saved order
~~~

Lỗi downstream không thuộc đường phản hồi bắt buộc có thể khiến trải nghiệm checkout xấu đi, tăng timeout và retry trùng đơn.

### 2.2. Thiết kế event-driven

~~~mermaid
flowchart LR
    U["Client"] --> O["order-service"]
    O --> DB["RDS orders + transactional outbox"]
    DB --> RELAY["Outbox relay"]
    RELAY --> MQ["ApsaraMQ RocketMQ: orders-created topic"]
    MQ --> IC["inventory consumer group"]
    MQ --> NC["notification consumer group"]
    MQ --> AC["analytics consumer group"]
    IC --> IDB["Inventory RDS"]
    NC --> EMAIL["Email provider"]
    AC --> WARE["Analytics sink"]
~~~

- Order API chỉ chờ những bước **thực sự bắt buộc** cho tính đúng của response.
- Các consumers riêng biệt có thể scale và retry theo năng lực downstream.
- Nếu email chậm, nó không bắt buộc chặn analytics.
- **Eventual consistency** cần hợp đồng rõ: “order created” không đồng nghĩa “payment captured”.
- Broker không thay thiết kế **idempotency, state machine, business reconciliation**.

### 2.3. Khi không nên dùng RocketMQ

Không nên tự thêm message broker khi:
- Một ứng dụng nhỏ có thể thực hiện thao tác bằng local transaction đơn giản.
- Caller bắt buộc cần kết quả chính xác ngay từ downstream và không có trạng thái pending hợp lệ.
- Không có owner cho poison messages, DLQ hoặc quy trình replay.
- Team chưa có log/metrics, schema versioning hay monitoring.
- Chi phí/độ phức tạp của managed broker vượt lợi ích.

Một hệ thống có thể kết hợp **HTTP/gRPC đồng bộ** cho truy vấn bắt buộc và **RocketMQ bất đồng bộ** cho những effects có thể hoàn tất sau.

## 3. Những khái niệm phải hiểu trước khi viết Java

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Instance** | Cụm RocketMQ managed và phạm vi tài nguyên | rmq-prod instance theo region |
| **Topic** | Đường phân loại message ở broker | orders-created |
| **Message** | Payload bytes và các thuộc tính metadata | JSON OrderCreated v1 |
| **Message type** | Normal/FIFO/Delay/Transaction | Normal cho event độc lập |
| **Producer** | Client tạo và gửi message | order-service outbox-relay |
| **Consumer** | Client nhận/xử lý message | inventory-service |
| **Consumer group** | Nhóm logical consumer cùng mục đích xử lý | inventory-reservation-group |
| **Message ID** | ID của message do broker/SDK cấp | Dùng truy vết message |
| **Message key(s)** | Chỉ số nghiệp vụ để tìm message | orderId/eventId |
| **Tag** | Thuộc tính lọc/subscription | OrderCreated |
| **Message group** | Khóa thứ tự của FIFO message | orderId |
| **ACK/commit** | Consumer báo xử lý thành công | Push SUCCESS hoặc Simple ack |
| **Retry** | Broker gửi lại sau failure/timeout | Inventory DB tạm lỗi |
| **DLQ** | Dead-letter state/topic cho message chưa xử lý được | Poison payload cần review |
| **Outbox** | Bảng DB ghi intent phát event trong cùng transaction | order + outbox rows |
| **Inbox/dedupe** | Bảng/constraint ghi đã xử lý business event | unique eventId+consumerName |

### 3.1. Broker Message ID khác business event ID

**Message ID** hữu ích để query message trace, nhưng producer retry có thể tạo một **message mới với Message ID khác** cho cùng business intent. Vì vậy dedupe nên dựa vào **eventId/business key** do application quản lý, không chỉ dựa broker Message ID.

### 3.2. Consumer group không phải topic

Hai consumer groups cùng subscribe **orders-created** có thể xử lý các tác vụ độc lập:
- inventory group cập nhật tồn kho.
- notification group gửi email.
- analytics group ghi dữ liệu.

Trong **cùng một group**, các instances phối hợp chia xử lý thay vì mặc định mỗi instance nhận và xử lý mọi message. Tùy SDK/consumption mode, cần hiểu clustering, rebalancing và retry semantics.

### 3.3. Normal message không có bảo đảm thứ tự toàn cục

Nếu order-service phát OrderCreated rồi PaymentCaptured, một **normal topic** không đảm bảo mọi consumers nhìn đúng thứ tự theo mọi điều kiện. Nếu thật sự cần FIFO **trong một orderId**, chọn FIFO topic/message group và xử lý tuần tự; không mở rộng thành bảo đảm global order giữa tất cả khách hàng.

## 4. Delivery semantics: “gửi thành công” và “xử lý thành công” khác nhau

Một message có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Initialized
    Initialized --> Ready: Producer publish accepted
    Ready --> Inflight: Consumer fetch
    Inflight --> Acked: Business effect committed + ACK
    Inflight --> WaitingRetry: Failure or timeout
    WaitingRetry --> Ready: Retry scheduled
    WaitingRetry --> DeadLetter: Retry limit reached and DLQ enabled
    DeadLetter --> Ready: Operator redrive after repair
    Acked --> Retained: Retention period
    Retained --> [*]: Expired/deleted
~~~

Sơ đồ tổng quát minh họa; trạng thái internal **PushConsumer và SimpleConsumer** không giống nhau hoàn toàn. **Acked không có nghĩa message bị xóa lập tức**: broker có retention và cơ chế cleanup, replay cần dựa phiên bản/gói/thời hạn thực tế.

### 4.1. SendReceipt không chứng minh downstream đã xử lý

Khi producer.send trả về **SendReceipt**:
- Broker chấp nhận request theo producer delivery contract.
- Consumer **có thể chưa nhận message**.
- RDS bên consumer **chưa chắc commit**.
- Email/PSP ở downstream **chưa chắc được gửi**.

Ứng dụng phải theo dõi **business status** và **consumer outcomes** độc lập với Message ID.

### 4.2. At-least-once có thể tạo duplicates

Ví dụ:
1. Consumer nhận OrderCreated.
2. DB transaction commit reservation.
3. Process crash trước ACK.
4. Broker không thấy ACK, giao lại message.
5. Consumer mới lại nhận cùng event.

Nếu không có unique constraint, reservation có thể bị ghi hai lần. **At-least-once delivery + idempotent business consumer** là lựa chọn thực tế, không dựa vào “broker đảm bảo exactly-once business effect trên RDS”.

### 4.3. Exactly-once cần xác định phạm vi

Ngay cả khi có transactional message/broker transaction:
- Nó có phạm vi broker và local transaction integration theo SDK/mode.
- Không tự biến HTTP PSP charge, email send, OSS upload và RDS transaction thành **một ACID transaction xuyên hệ**.
- Cần outbox/inbox, API idempotency keys, saga và reconcile khi có external effects.

## 5. Chọn SDK/protocol trước khi tạo Maven project

Theo **ApsaraMQ for RocketMQ Java SDK Version guide cập nhật 27/08/2026**:

| Kiểu Java SDK | Maven artifact | Protocol | Instance compatibility | Dùng khi |
| --- | --- | --- | --- | --- |
| **RocketMQ 5.x gRPC SDK** | **org.apache.rocketmq:rocketmq-client-java** | **gRPC v2** | RocketMQ **5.x** | **Khuyến nghị dự án mới** |
| **RocketMQ 5.x Remoting SDK** | **org.apache.rocketmq:rocketmq-client** và **rocketmq-acl** | Remoting | 5.x và 4.x theo product matrix | Existing Remoting apps hoặc thiếu gRPC feature |
| **Legacy RocketMQ 4.x/3.x SDK** | rocketmq-client đời cũ | Remoting | Tương thích theo version/instance | Bảo trì hệ cũ, không mặc định dự án mới |
| **ONS TCP SDK cũ** | ons-client | Protocol riêng tùy thế hệ | Theo gói và instance | Chỉ migration/compatibility có xác minh |

Spring Boot starters cũng khác:
- **rocketmq-v5-client-spring-boot-starter** tương ứng gRPC v2.
- **rocketmq-spring-boot-starter** tương ứng Remoting.
- **spring-cloud-starter-stream-rocketmq** là **Spring Cloud Alibaba/Spring Cloud Stream binder**; không đồng nhất với gRPC SDK.

### 5.1. Các phiên bản đã được Alibaba Cloud kiểm thử vào 2026

| Thành phần | Ví dụ version công bố | Ghi chú |
| --- | --- | --- |
| rocketmq-client-java | **5.2.2** | Java gRPC v2 SDK được guide khuyến nghị |
| rocketmq-v5-client-spring-boot-starter | **2.3.6** | Guide khuyến nghị, yêu cầu tối thiểu 2.2.2 |
| rocketmq-client và rocketmq-acl | **5.3.1** | Remoting path, khác gRPC |
| rocketmq-spring-boot-starter | **2.3.6** | Remoting starter |

**Không nhầm 5.3.1 của Remoting với version gRPC client.** Trong dự án mới có thể dùng gRPC 5.2.2 theo guide rồi kiểm security advisories/latest verified release trước phát hành. Các sản phẩm managed có giới hạn riêng theo region, instance, SDK feature.

### 5.2. Tại sao không trộn artifacts?

Nếu code dùng **org.apache.rocketmq.client.apis.ClientServiceProvider**, đây là API gRPC SDK và endpoint phải đúng gRPC connection method. **DefaultMQProducer**, **DefaultMQPushConsumer**, **NameServerAddr** của Remoting thuộc stack khác. Đưa cả hai vào một project mà không tách adapter dễ gây:
- Dependency confusion.
- Sai endpoint/protocol.
- Sai model xác thực.
- Không kết nối dù DNS hoạt động.
- Hiểu nhầm hành vi ACK/retry.

### 5.3. JDK và BOM

Guide gRPC SDK yêu cầu **JDK 8 trở lên**; các ứng dụng Spring Boot mới thường chạy JDK 17/21 tùy release train. Pin version qua Maven dependency management, kiểm conflict với gRPC/Netty/SLF4J của các SDK khác. Bài sử dụng **Java 17** cho ví dụ; không khẳng định cả bộ Spring Boot/driver đã được build/test ở đây.

## 6. Tạo tài nguyên ApsaraMQ cho môi trường sandbox

Trước khi viết producer và consumer:

1. Chọn **region** phù hợp với ECS/ACK/SAE workloads.
2. Tạo hoặc chọn **ApsaraMQ for RocketMQ 5.x instance** theo edition/capacity.
3. Xác định **VPC/vSwitch/security groups**, mạng riêng cho service.
4. Trong RocketMQ Console, tạo **topic** với **MessageType=Normal**.
5. Tạo **consumer group** cho inventory service.
6. Tạo một group khác cho notification service nếu cần độc lập.
7. Vào Instance Details, lấy **endpoint đúng protocol và network**; không tự đoán.
8. Chỉ bật public access nếu có yêu cầu và rủi ro đã được duyệt.
9. Chuẩn bị credentials nếu dùng public endpoint.
10. Xác minh Java runtime có thể resolve và kết nối endpoint.
11. Cấu hình monitoring/trace, retry, max retry, DLQ theo edition.
12. Gắn owner, môi trường và cost budget; dọn sau thực hành.

### 6.1. Topic type phải khớp message type

RocketMQ 5.x yêu cầu topic type phù hợp:
- **Normal**: message thông thường.
- **FIFO**: message có thứ tự trong message group.
- **Delay**: scheduled/delayed message.
- **Transaction**: transactional message.
- **Lite**: loại topic mới cho workloads tương thích (không phải mặc định).

Gửi FIFO message vào Normal topic hoặc Delay vào loại topic không phù hợp có thể lỗi hoặc tạo hành vi vận hành không mong muốn. **Không dùng một topic duy nhất cho mọi loại message chỉ vì cùng domain.**

### 6.2. Định danh tài nguyên theo môi trường

| Tài nguyên | Ví dụ sandbox | Quy tắc |
| --- | --- | --- |
| Instance | commerce-rmq-dev | Không dùng chung production broker để test |
| Topic | orders-created-test | MessageType Normal |
| Consumer group | inventory-consumer-test | Dành riêng cho inventory |
| Consumer group | notification-consumer-test | Dành riêng cho notification |
| Tag | OrderCreated | Giá trị filter chính xác |
| Business eventId | UUID/ULID ổn định | Không đổi khi producer retry |
| Message Key | eventId hoặc orderId | Cho tra cứu, không phải auth token |
| Endpoint | Copy từ Console | Đúng VPC/public, không thêm http:// tùy ý |

**Quan trọng:** Topics thuộc một instance; không truy cập chéo instance chỉ vì trùng topic name.

## 7. Endpoint, xác thực và đường mạng trên Alibaba Cloud

Tài liệu **ApsaraMQ 5.x Normal messages** phân biệt:

| Trường hợp | Kết nối | Authentication theo tài liệu |
| --- | --- | --- |
| ECS cùng VPC qua VPC endpoint | gRPC private endpoint | Theo cấu hình VPC, thường không phải truyền instance username/password |
| Serverless instance trên VPC | Private endpoint | Không cần credentials nếu **authentication-free in VPCs** được bật/hỗ trợ |
| Public endpoint (Internet enabled) | gRPC public endpoint | Dùng **instance username/password** qua StaticSessionCredentialsProvider |
| Legacy Remoting/ONS | Remoting-specific endpoint | Hình thức ACL/auth khác theo SDK và edition |

### 7.1. Không dùng Alibaba Cloud AK/SK làm gRPC instance password

Với public endpoint theo tài liệu 2026, **StaticSessionCredentialsProvider** nhận **instance username/password từ Intelligent Authentication**, không phải AccessKey ID/Secret của tài khoản Alibaba Cloud.

Với VPC path, doc cho phép không set provider khi tính năng identity dựa trên VPC được hỗ trợ. **Không suy rằng VPC tự thay cho mọi cơ chế auth của tất cả edition/SDK**; kiểm product control plane, resource ACL, security groups và account security.

### 7.2. Lựa chọn endpoint

- Endpoint dạng **host:port** do RocketMQ Console cấp.
- Không thêm **http://**/**https://** vào gRPC endpoint nếu SDK đòi chuỗi host:port.
- Không dùng resolved IP thay hostname vì TLS/certificate/routing có thể phụ thuộc domain.
- Tránh proxy đổi protocol, TLS hostname hoặc port.
- Trên ACK/SAE, kiểm NAT/VPC DNS, route, SG/NACL và Pod egress.
- Với cross-region/cross-VPC, kiểm kết nối được hỗ trợ và chi phí network.

### 7.3. TLS

ApsaraMQ 5.x gRPC SDK sử dụng **TLS theo cấu hình và version được hỗ trợ**; tài liệu so sánh 2026 mô tả TLS mặc định bật cho gRPC v2, khác Remoting. Không tắt TLS để “chữa” handshake failure; kiểm hostname, certificate trust, SDK và network trước.

### 7.4. Secrets trong Java

Nếu bắt buộc dùng instance username/password:
- Không đặt literal vào source hoặc Docker image.
- Lấy từ **Secrets Manager/Kubernetes Secret/SAE secret injection** theo chính sách.
- Không log biến môi trường, password hoặc full client config.
- Có rotation/restart strategy theo SDK.
- Dùng permission/account scope phù hợp.

## 8. Message envelope và hợp đồng dữ liệu

Một business event nên có cấu trúc rõ:

~~~json
{
  "eventId": "9d092fd0-3aca-4eb0-9b37-b6c8ea370205",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T04:00:00Z",
  "source": "order-service",
  "tenantId": "tenant-demo",
  "aggregateType": "Order",
  "aggregateId": "ORDER-DEMO-001",
  "payload": {
    "items": [
      {"sku": "COURSE-A", "quantity": 1}
    ],
    "currency": "VND"
  }
}
~~~

Đây là **payload giả định**, không chứa thông tin người mua hoặc số thẻ thật. Trong sản xuất:
- Event schema phải được version hóa.
- Type/field changes cần backward/forward compatibility.
- Consumer không tin payload là dữ liệu đã được xác thực chỉ vì qua broker.
- Tránh PII/secrets, hoặc bảo vệ payload/encryption/data retention theo chính sách.
- Có correlationId/traceparent nếu cần trace.
- Có **eventId** ổn định khi publish retry.

### 8.1. Message key, tag và body

Một mapping:
- **Topic:** orders-created-test.
- **Tag:** OrderCreated.
- **Key:** eventId hoặc orderId tùy mục đích tra cứu.
- **Body:** JSON UTF-8.
- **Properties:** schemaVersion, traceparent, source nếu SDK và policy cho phép.

**Không đặt AccessKey, JWT, password hoặc raw PII trong tag/key** vì metadata có thể xuất hiện trong console/traces.

### 8.2. Message key không là unique constraint ở RDS

Có thể hai messages cùng key tồn tại. Dedupe phải nằm ở **database/application state**, ví dụ unique index trên **consumer_name + event_id**; key trong broker không tự loại duplicated business events.

## 9. Maven dependency cho RocketMQ 5.x gRPC Java

Theo version guide cập nhật 27/08/2026:

~~~xml
<!-- pom.xml: chỉ phần dependency, pin trong project build thật. -->
<dependency>
    <groupId>org.apache.rocketmq</groupId>
    <artifactId>rocketmq-client-java</artifactId>
    <version>5.2.2</version>
</dependency>
~~~

- **artifact rocketmq-client-java** là gRPC v2 SDK.
- Không thêm **rocketmq-client** và **rocketmq-acl** của Remoting vào project gRPC nếu không thật sự cần hai adapters độc lập.
- Nếu dùng Spring Boot starter, chọn **rocketmq-v5-client-spring-boot-starter 2.3.6** theo guide; đừng nhầm với Remoting starter.
- Với BOM riêng của Spring Boot, kiểm dependency convergence và gRPC/Netty conflicts.
- Mỗi SDK upgrade cần integration test send/receive, auth/TLS, retry và shutdown.

### 9.1. Main classes trong gRPC SDK

| Java API | Vai trò |
| --- | --- |
| **ClientServiceProvider.loadService()** | Tạo factory/provider SDK |
| **ClientConfiguration.newBuilder()** | Endpoint và credential provider |
| **Producer** | Gửi message |
| **SendReceipt** | Kết quả broker chấp nhận |
| **MessageBuilder** | Topic, key, tag, body, messageGroup/delivery time |
| **PushConsumer** | Callback listener |
| **ConsumeResult.SUCCESS/FAILURE** | Acknowledge qua listener |
| **SimpleConsumer** | Receive/ack và điều khiển invisibility |
| **MessageView** | Read-only view của message nhận |
| **FilterExpression** | Tag filter ở consumer |

### 9.2. Không đưa toàn bộ SDK clients thành static global trong ứng dụng

Producer/consumer có connection pools, threads, callbacks và resources. Tạo chúng **một lần cho lifecycle của application**, tái sử dụng, có graceful shutdown; không tạo/close một Producer cho từng HTTP request. Nếu nhiều topics khác nhau, chọn builder theo **topics mà producer sẽ gửi** và cấu hình connection theo guide.

## 10. Producer gửi normal message bằng Java SDK 5.x

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class OrderEventProducerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        // Tạo một Producer cho lifecycle, tái sử dụng khi gửi nhiều events.
        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(clientConfig)
                .setTopics(topic)
                .build()) {

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"OrderCreated\","
                + "\"schemaVersion\":1,"
                + "\"aggregateId\":\"ORDER-DEMO-001\"}";

            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys(eventId)
                .setTag("OrderCreated")
                .setBody(json.getBytes(StandardCharsets.UTF_8))
                .build();

            SendReceipt receipt = producer.send(message);
            System.out.println("Broker accepted message ID: "
                + receipt.getMessageId());
        }
    }
}
~~~

**Phạm vi ví dụ:** Producer gRPC qua VPC endpoint, topic **Normal** đã tạo sẵn, JSON test không chứa thông tin khách hàng. Nên dùng JSON serializer (Jackson/ObjectMapper) thay nối chuỗi JSON khi chuyển thành ứng dụng thực. Nếu endpoint public, cần **StaticSessionCredentialsProvider(instance username, instance password)** đúng loại và secret injection; không đưa key vào code.

### 10.1. Vì sao gọi setTopics khi tạo producer?

SDK gRPC producer builder dùng danh sách topics để khởi tạo/đăng ký metadata; đặc biệt tài liệu transactional messages cảnh báo topic không được khai báo có thể làm transaction check trễ. Đối với ứng dụng phát nhiều topics, cấu hình chính xác các topics thực gửi thay vì gửi ngẫu nhiên vào unknown topic.

### 10.2. SendReceipt và Message ID

Sau **producer.send**:
- Có SendReceipt → request được broker chấp nhận theo gửi đồng bộ.
- Hãy log Message ID, topic, business eventId, latency.
- Nếu throw ClientException, chưa chắc broker **không** nhận message; khi network timeout cần coi outcome **UNKNOWN** và retry theo outbox/idempotency.
- Message ID không là confirmation email/DB consumer đã cập nhật.

### 10.3. Đóng producer

Try-with-resources bảo đảm **Producer.close()** khi scope kết thúc, phù hợp demo console. Trong Spring Boot service, tạo Producer bean một lần và close khi application dừng, **không mở một connection cho mỗi request**.

## 11. Đồng bộ, bất đồng bộ và giới hạn retry ở producer

| Phương án gửi | Dùng khi | Rủi ro/cân nhắc |
| --- | --- | --- |
| **producer.send(message)** | Cần biết broker đã chấp nhận trước khi trả xử lý | Latency, network timeout, backpressure |
| **Async send API** | Throughput cao, không muốn block caller | Callback/future failures, graceful shutdown, in-flight requests |
| **Transactional producer** | Phối hợp local state với broker transaction theo feature | Half message, transaction check/unknown outcomes |
| **Outbox relay** | Muốn bảo đảm intent đã ghi DB được publish về sau | Poller/claim/retry, duplicates, eventual consistency |

### 11.1. Chọn sync/async theo business contract

- HTTP API gửi một message test: synchronous send để đơn giản.
- Relay đọc outbox 1.000 events: batching/async có thể tăng throughput nhưng phải đo **outstanding sends**, memory và retry.
- Nếu vừa ghi order vừa publish mà không dùng outbox/transaction, **cả sync send lẫn async send đều có crash window**.

### 11.2. Không retry vô hạn khi broker không reachable

Các lỗi:
- DNS/endpoint sai.
- Mạng VPC/SG chặn.
- Credential public endpoint sai.
- Throttling/capacity.
- Topic type không khớp.
- Timeout lúc kết quả chưa biết.

Cần phân loại permanent/transient errors, exponential backoff có jitter, bounded attempts, circuit breaker và cảnh báo. Không tăng tốc retry ngay khi message broker đang quá tải.

### 11.3. Giữ eventId qua retries

Nếu publish một event nhiều lần do outcome UNKNOWN, **giữ cùng eventId trong JSON và message key**. Có thể broker tạo hai Message IDs, nhưng consumer xử lý một business event một lần qua inbox unique constraint.

## 12. Tích hợp Producer vào Spring Boot lifecycle

Demo main() tạo Producer rồi đóng ngay là phù hợp để học. Trong ứng dụng Spring Boot phục vụ liên tục, cần dùng **một Producer bean được quản lý lifecycle**, không tạo client cho từng HTTP request.

### 12.1. Các properties có tên rõ ràng

~~~yaml
# application.yml; endpoint là placeholder, không chạy nguyên xi.
app:
  rocketmq:
    endpoint: "REPLACE_WITH_5X_GRPC_VPC_ENDPOINT"
    order-events-topic: "orders-created-test"
    inventory-consumer-group: "inventory-consumer-test"
    notification-consumer-group: "notification-consumer-test"
server:
  port: 8080
~~~

Trên production, dùng environment overlays/Secrets Manager theo policy. Không đặt instance username/password plaintext trong Git. Nếu dùng nhiều environments, không gắn test topic vào production instance.

### 12.2. Tạo Producer bean

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.producer.Producer;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class RocketMqProducerConfig {
    @Bean(destroyMethod = "close")
    public Producer rocketMqOrderProducer(Environment env)
            throws Exception {
        String endpoint = env.getRequiredProperty("app.rocketmq.endpoint");
        String topic = env.getRequiredProperty(
            "app.rocketmq.order-events-topic");

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        return provider.newProducerBuilder()
            .setClientConfiguration(config)
            .setTopics(topic)
            .build();
    }
}
~~~

**Lưu ý:** Mẫu sử dụng VPC endpoint nơi broker cho phép truy cập theo VPC. Với public endpoint, thêm instance-specific **StaticSessionCredentialsProvider** lấy từ secret injection. Khi Spring context đóng, Spring gọi **close**. Cần integration test context init/shutdown vì starter khác hoặc SDK version có thể tạo beans khác.

### 12.3. Service phát message dùng chung bean

~~~java
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import org.springframework.stereotype.Service;
import org.springframework.core.env.Environment;
import java.nio.charset.StandardCharsets;

@Service
public class OrderEventPublisher {
    private final Producer producer;
    private final String topic;
    private final ClientServiceProvider provider =
        ClientServiceProvider.loadService();

    public OrderEventPublisher(Producer producer, Environment env) {
        this.producer = producer;
        this.topic = env.getRequiredProperty("app.rocketmq.order-events-topic");
    }

    public String send(String eventId, String jsonPayload) throws Exception {
        Message msg = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(eventId)
            .setTag("OrderCreated")
            .setBody(jsonPayload.getBytes(StandardCharsets.UTF_8))
            .build();

        SendReceipt result = producer.send(msg);
        return result.getMessageId().toString();
    }
}
~~~

**Đây mới là adapter gửi message**, chưa giải quyết atomicity giữa RDS transaction và broker. Không gọi thẳng **publisher.send** bên trong transaction insert order rồi cho rằng cả hai bên commit/rollback cùng lúc. Phần 19 mô tả transactional outbox.

### 12.4. Chọn readiness và shutdown

- Readiness HTTP service không nên fail liveness mỗi khi broker chập chờn: phụ thuộc business contract của endpoint.
- Khi Pod dừng, ngừng nhận HTTP requests/scheduled outbox claims mới.
- Đợi in-flight sends/consumption finish trong timeout đã quy định.
- **Close** Producer/Consumer, giải phóng threads/connections.
- Nếu send chưa được confirm, giữ outbox event ở trạng thái chưa published để retry.
- Không tự chuyển “in-flight unknown” thành “delivered exactly once”.

## 13. Consumer kiểu PushConsumer: callback và commit result

**PushConsumer** phù hợp khi thời gian xử lý mỗi message có thể dự đoán và không cần tự quản lý worker queue. SDK fetch và dispatch; application cung cấp **MessageListener** đồng bộ.

### 13.1. Code Java gRPC SDK 5.x

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;

import java.util.Collections;

public final class InventoryPushConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";
        String consumerGroup = "inventory-consumer-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression expression =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        try (PushConsumer consumer = provider.newPushConsumerBuilder()
                .setClientConfiguration(clientConfig)
                .setConsumerGroup(consumerGroup)
                .setSubscriptionExpressions(
                    Collections.singletonMap(topic, expression))
                .setMessageListener(message -> {
                    try {
                        // Trong code thật: decode, validate, @Transactional
                        // business handler; chỉ thành công sau COMMIT.
                        validateAndHandle(message);
                        return ConsumeResult.SUCCESS;
                    } catch (RuntimeException failed) {
                        // Không trả SUCCESS khi business effect chưa commit.
                        return ConsumeResult.FAILURE;
                    }
                })
                .build()) {

            // Chỉ để chạy lab console; không dùng sleep trong Spring bean.
            Thread.sleep(120_000);
        }
    }

    static void validateAndHandle(MessageView message) {
        // Pseudocode: tích hợp service và persistence riêng.
        if (message.getBody().remaining() == 0) {
            throw new IllegalArgumentException("Empty event");
        }
    }
}
~~~

Code minh họa wiring; business handler trong ví dụ chỉ kiểm body không rỗng. Trong ứng dụng thật, listener phải dùng **event schema validation, DB idempotent transaction và metrics**.

### 13.2. SUCCESS khác FAILURE

Theo tài liệu **Consumer types (07/08/2026)**:
- **ConsumeResult.SUCCESS**: SDK báo thành công để broker đánh dấu kết quả tiêu thụ.
- **ConsumeResult.FAILURE**: broker áp dụng retry policy.
- **Exception trong listener**: thường được xử lý như failure.
- **Timeout**: SDK có thể quyết định failure dù thread xử lý nghiệp vụ vẫn đang chạy.

Vì thế một listener có thể COMMIT muộn sau khi broker đã đánh dấu timeout, và message được redeliver cho consumer khác. Unique inbox constraint **vẫn cần thiết**.

### 13.3. Không dispatch async rồi trả SUCCESS

Anti-pattern:

~~~java
// SAI về delivery semantics: tác vụ chưa xong mà đã ACK.
.setMessageListener(message -> {
    backgroundExecutor.submit(() -> processPayment(message));
    return ConsumeResult.SUCCESS;
})
~~~

Nếu background thread lỗi, broker đã nhận success và không retry message đó. Nếu cần asynchronous workflows/batch/custom concurrency, cân nhắc **SimpleConsumer** hoặc thiết kế hand-off bằng durable local outbox/queue khác mà có recovery contract.

### 13.4. Khi xử lý lâu

Nếu business logic mất nhiều phút:
- PushConsumer timeout dễ tạo retries/duplicates.
- Không cố tăng timeout vô hạn để giữ processing thread.
- Dùng **SimpleConsumer** với invisibility duration được quản trị, hoặc tách tác vụ sang durable job workflow.
- Giới hạn processing threads và downstream DB/HTTP concurrency.
- Hủy/cancel/timeout công việc ở ứng dụng đúng cách, không giả định SDK có thể dừng thread đang bị block.

## 14. SimpleConsumer: receive, xử lý, ACK có kiểm soát

**SimpleConsumer** cho ứng dụng tự:
1. Gọi **receive(maxMessages, invisibilityDuration)**.
2. Xử lý từng MessageView.
3. Gọi **ack(messageView)** khi business transaction đã thành công.
4. Nếu thất bại, **không ACK**; message có thể được giao lại sau invisibility duration.
5. Nếu xử lý vượt duration, cần **ChangeInvisibleDuration** trước khi hết hạn.

### 14.1. Code Java với vòng lặp có điểm dừng

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.SimpleConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;

import java.time.Duration;
import java.util.Collections;
import java.util.List;

public final class InventorySimpleConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "REPLACE_WITH_ROCKETMQ_VPC_ENDPOINT";
        String topic = "orders-created-test";
        String group = "inventory-consumer-test";

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration cfg = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression filter =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        try (SimpleConsumer consumer = provider.newSimpleConsumerBuilder()
                .setClientConfiguration(cfg)
                .setConsumerGroup(group)
                .setAwaitDuration(Duration.ofSeconds(10))
                .setSubscriptionExpressions(
                    Collections.singletonMap(topic, filter))
                .build()) {

            // Demo 5 vòng poll. Production cần loop có shutdown signal.
            for (int poll = 0; poll < 5; poll++) {
                List<MessageView> batch =
                    consumer.receive(16, Duration.ofSeconds(30));

                for (MessageView message : batch) {
                    try {
                        // Xử lý đồng bộ, COMMIT business DB trước.
                        validateAndHandle(message);
                        consumer.ack(message);
                    } catch (Exception failure) {
                        // Không ACK: broker redeliver theo policy/invisibility.
                        // Log eventId, messageId và error code đã redact.
                    }
                }
            }
        }
    }

    static void validateAndHandle(MessageView message) {
        if (message.getBody().remaining() == 0) {
            throw new IllegalArgumentException("Empty message");
        }
    }
}
~~~

**Chú ý:** Mẫu dùng 30 giây làm invisibility duration chỉ để minh họa, không mặc định là threshold tốt. Nếu processing vượt duration, broker có thể giao lại **trong khi worker ban đầu vẫn đang chạy**. Đặt duration theo tail latency và dùng extension khi hợp lý.

### 14.2. SimpleConsumer khác PushConsumer

| Tiêu chí | PushConsumer | SimpleConsumer |
| --- | --- | --- |
| Cách nhận | SDK fetch/dispatch tới listener | App gọi receive |
| ACK | Trả SUCCESS/FAILURE | App gọi ack |
| Concurrency | SDK quản lý | App kiểm soát |
| Retry | Push retry policy/group | Invisibility duration, retry limits |
| Công việc có thời gian ổn định | Phù hợp | Có thể dùng nhưng nhiều code |
| Workflows dài/custom batching | Dễ timeout/đụng SDK thread model | Phù hợp hơn khi thiết kế kỹ |
| Flow control | Hạn chế/custom ít | App có thể điều tiết poll |
| Lite topics | LitePushConsumer riêng | SimpleConsumer không hỗ trợ Lite theo docs |

### 14.3. ChangeInvisibleDuration

Khi nhận một message cần xử lý lâu hơn dự kiến:
- Xác định **deadline thực** của invisibility hiện tại.
- Gọi API **ChangeInvisibleDuration** theo SDK trước khi deadline hết.
- Chỉ extend theo giới hạn product/SDK và điều kiện trạng thái.
- Tác vụ thực tế vẫn cần **idempotency**, vì network/ACK loss có thể tạo redelivery.
- Không extend vô hạn nếu workflow đang chết; dùng job orchestration và retry/DLQ.

### 14.4. Empty receive không có nghĩa topic rỗng

Tài liệu **Consumer types** nêu storage phân tán nên một lần **receive** có thể trả batch rỗng dù broker còn messages. Poll tiếp theo scheduling/backoff, không coi empty list là điều kiện “đã xử lý xong toàn bộ event backlog”.

## 15. Đọc JSON body đúng trong MessageView

MessageView trả **ByteBuffer read-only**. Không lấy **message.toString()** làm JSON body; toString thường chỉ chứa metadata.

### 15.1. Decode UTF-8 bytes

~~~java
import org.apache.rocketmq.client.apis.message.MessageView;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class RocketBodyDecoder {
    public static String bodyAsUtf8(MessageView view) {
        ByteBuffer buffer = view.getBody();
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

### 15.2. Validate event schema

Giả sử payload gồm eventId/eventType/schemaVersion/aggregateId:
- Check required fields, allowed eventType, schemaVersion hỗ trợ.
- Check message bytes size nhỏ hơn giới hạn cấu hình.
- Không đưa raw JSON không tin cậy thẳng vào SQL/SpEL/XML.
- Không deserialize arbitrary class từ payload.
- Check tenant/resource authorization theo source context.
- Check eventId format và dedupe/expiry horizon.
- Phân loại malformed permanent error (quarantine/DLQ) và transient DB/network error (retry).
- Không log plaintext PII hoặc access tokens.

### 15.3. Ví dụ typed record và Jackson

~~~java
public record OrderCreatedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String aggregateId
) {}

public final class EventParser {
    private final com.fasterxml.jackson.databind.ObjectMapper mapper =
        new com.fasterxml.jackson.databind.ObjectMapper();

    public OrderCreatedEvent read(String json) throws Exception {
        OrderCreatedEvent event = mapper.readValue(
            json, OrderCreatedEvent.class);
        if (event.eventId() == null || event.eventId().isBlank()
                || !"OrderCreated".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event");
        }
        return event;
    }
}
~~~

**Đây là record rút gọn để dạy deserialization**; không chứa payload items như schema ví dụ mục 8. Trong production cần validation đầy đủ, backward-compatible schema evolution, dead-letter strategy và explicit tenant check.

## 16. Tag filtering và consumer group: đừng thiết kế theo cảm tính

### 16.1. Tag

Một producer dùng:

~~~java
Message message = provider.newMessageBuilder()
    .setTopic("orders-created-test")
    .setTag("OrderCreated")
    .setKeys(eventId)
    .setBody(payloadBytes)
    .build();
~~~

Một consumer dùng:

~~~java
FilterExpression filter = new FilterExpression(
    "OrderCreated", FilterExpressionType.TAG);
~~~

**Tag filtering là lựa chọn subscription**, không phải quyền truy cập dữ liệu. Không đưa event nhạy cảm vào cùng topic rồi kỳ vọng một tag khác ngăn consumer trái quyền xem message. Cần topic/group access control và network/identity boundaries.

### 16.2. Khi hai loại event độc lập

Có thể:
- Một topic **order-domain-events**, tag OrderCreated/OrderCancelled.
- Hai groups hoặc cùng group theo scope nghiệp vụ.
- Hoặc tách topic **orders-created** và **orders-cancelled** nếu retention/ACL/routing/reliability khác.

Thiết kế theo:
- Ownership và domain contract.
- Fanout groups.
- Type-specific topics.
- Quotas/message sizes.
- Data classification và access permission.
- Retry/DLQ impact nếu một event type gây poison.

### 16.3. Consumer group và deployment replicas

Trong cùng consumer group:
- Nhiều Pods có thể chia tải.
- Khi Pods scale up/down xảy ra rebalance.
- Một sự kiện có thể bị xử lý lại do ACK loss/timeout.
- Một Pod chết không nên làm consumer group không còn ai xử lý (nếu còn replicas).
- Consumer groups **khác nhau** nhận independent processing theo subscription.

Không dùng một group chung cho inventory và notification nếu hai nghiệp vụ **đều phải xử lý** mỗi event: trong cùng group, delivery thường phân phối công việc chứ không fanout độc lập.

## 17. Retry và ACK: bốn cửa sổ lỗi phải kiểm thử

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as RDS
    B->>C: Deliver OrderCreated event E
    C->>D: BEGIN transaction
    C->>D: Insert inbox unique E + business effect
    alt DB commit succeeds
        D-->>C: COMMIT
        C-->>B: ACK / SUCCESS
        Note over C,B: ACK loss -> redelivery possible
    else DB commit fails
        D-->>C: ROLLBACK
        C-->>B: FAILURE or no ACK
        Note over C,B: Broker retries after delay
    end
~~~

### 17.1. Bảng crash windows

| Thời điểm crash | DB effect | Broker ACK | Kết quả cần thiết |
| --- | --- | --- | --- |
| Trước khi xử lý | Chưa ghi | Chưa có | Retry bình thường |
| Trong DB transaction | ROLLBACK | Chưa có | Retry tạo effect một lần |
| Sau COMMIT, trước ACK | Đã ghi | Chưa có | Retry thấy inbox duplicate → ACK |
| ACK đã đến broker, app crash | Đã ghi | Đã ACK | Không cần retry; effect vẫn đúng |
| Timeout nhưng thread DB vẫn chạy | Có thể chưa rõ | Broker đánh failure | Dedupe/concurrency guard |
| Redis dedupe OK nhưng DB fail | DB chưa ghi | Có thể app trả success nhầm | **Không dùng Redis marker đơn lẻ** |

### 17.2. ACK phải theo business effect, không theo “đã parse JSON”

Một listener return SUCCESS ngay sau parse JSON nhưng trước khi RDS commit có thể làm mất ý nghĩa nghiệp vụ: broker cho rằng message xử lý xong trong khi DB transaction fail.

**Mẫu:** Validate → start DB transaction → unique inbox/ledger write → commit → ACK. Nếu ACK gửi thất bại, idempotent handler xử lý retry.

### 17.3. Failure classification

| Loại lỗi | Xử lý |
| --- | --- |
| RDS deadlock/connection transient | Retry có giới hạn, jitter |
| External API 429/503 | Backoff/bulkhead, không retry storm |
| JSON malformed/schema unsupported | Quarantine/DLQ; không để poison chặn vô hạn |
| Wrong tenant/security policy | Từ chối, audit; không ghi data |
| Duplicate eventId đã commit | No-op và ACK |
| Same orderId nhưng eventId mới | Check **business uniqueness/aggregate version** |
| Payment provider timeout sau request | UNKNOWN → reconcile/idempotent provider key |
| Message expired retention | Recover qua source-of-truth/outbox/backup, không suy replay vô hạn |

## 18. Consumer idempotent trên RDS: inbox cùng transaction

Một cách an toàn cho nghiệp vụ **inventory reservation** là dùng một transaction RDS/PolarDB có:
- **processed_events** unique trên (consumer_name, event_id).
- Bảng inventory reservations unique trên business key phù hợp.
- Chỉ COMMIT sau khi cả marker và effect thành công.
- ACK sau COMMIT.

### 18.1. SQL schema mẫu (PostgreSQL-compatible)

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(128) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(128) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Các tên/schema là ví dụ học tập, không là migration cho production. Với multi-item orders, primary key sẽ phải bao gồm orderId và sku/lineId hoặc một reservation header riêng.

### 18.2. Spring Service đảm bảo atomicity

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryReservationService {
    private final JdbcTemplate jdbc;

    public InventoryReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(OrderCreatedEvent event) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "inventory-reservation", event.eventId());

        if (inserted == 0) {
            // Cùng consumer đã commit event trước đó: no-op.
            return;
        }

        jdbc.update(
            "INSERT INTO inventory_reservations (order_id, status) " +
            "VALUES (?, 'RESERVED') ON CONFLICT (order_id) DO NOTHING",
            event.aggregateId());

        // Trong nghiệp vụ thật cần kiểm stock availability,
        // row locks, stock decrement, SKU-level uniqueness và
        // invariant nếu order đã bị hủy. Transaction có thể throw.
    }
}
~~~

**Lưu ý:** Ví dụ minh họa dedupe và atomic marker/effect, **chưa** triển khai kiểm tồn kho thực. Không coi việc insert reservation thành công là đã reserve hàng. Trong production:
- Update stock availability bằng SQL có điều kiện.
- Đảm bảo không âm stock.
- Dùng locks/optimistic concurrency phù hợp.
- Nếu business update fail, transaction **ROLLBACK cả processed_events**.
- Xử lý same orderId + different eventId bằng business constraint/state machine.
- Không chuyển sang Redis marker mà bỏ RDS unique consistency.

### 18.3. Khi concurrent duplicates đến hai Pods

Cả A và B cùng insert (consumer,eventId):
- Database unique constraint serialize conflict.
- Một transaction có thể chờ transaction còn lại.
- Nếu A commit, B thấy conflict và no-op.
- Nếu A rollback, B có thể insert rồi xử lý thật.
- Ứng dụng trả ACK khi transaction của mình thành công/no-op.

Vì vậy DB unique constraint là **nguồn bảo đảm**, không chỉ **SELECT trước rồi INSERT** dễ race.

### 18.4. Inbox TTL/replay horizon

Không xóa processed_events quá sớm. Nếu broker hoặc DLQ redrive một event sau khi marker đã bị xóa, duplicate effect có thể xảy ra. Retention phải >= **max broker retention/replay horizon + business recovery window** theo chính sách. Với payment/ledger quan trọng, business uniqueness keys cần lưu lâu hơn hoặc vô thời hạn theo chính sách pháp lý.

## 19. Producer transactional outbox: tránh mất event giữa RDS và broker

Nếu order-service chạy:
1. COMMIT order vào RDS.
2. Gửi OrderCreated lên RocketMQ.

Có cửa sổ crash giữa bước 1 và 2. Order đã tạo nhưng event không được gửi. Nếu đổi thứ tự:
1. Publish event.
2. COMMIT RDS.

Thì consumer có thể nhìn thấy event trong khi order chưa tồn tại hoặc RDS rollback.

**Transactional outbox** giải quyết bằng cách ghi **orders + outbox** trong một local DB transaction; relay publish sau và đánh dấu trạng thái.

### 19.1. SQL minh họa

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(128) PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(128) NOT NULL,
    topic VARCHAR(128) NOT NULL,
    tag VARCHAR(128) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Trong cùng RDS transaction:

~~~text
BEGIN;
  INSERT INTO orders(order_id, status) VALUES(orderId, 'CREATED');
  INSERT INTO outbox_events(event_id, aggregate_id, topic, tag, payload)
  VALUES(eventId, orderId, 'orders-created-test', 'OrderCreated', json);
COMMIT;
~~~

### 19.2. Relay publish và cập nhật trạng thái

~~~mermaid
flowchart TD
    TX["RDS local transaction"] --> O["Orders + Outbox COMMIT"]
    O --> POLL["Outbox relay claim pending event"]
    POLL --> SEND["RocketMQ Producer.send"]
    SEND --> RESULT{"SendReceipt returned?"}
    RESULT -->|Yes| MARK["Mark event published in RDS"]
    RESULT -->|No/unknown| RETRY["Retain intent, bounded retry/backoff"]
    RETRY --> POLL
    MARK --> COMPLETE["Monitor consumer group progress"]
~~~

Cửa sổ khó:
- Broker nhận message và trả success.
- Relay crash **trước khi MARK published**.
- Relay khác retry → broker có thể lưu **hai messages**.

Điều này **không phá bảo đảm**, nếu consumer idempotent theo cùng eventId. **Outbox đảm bảo không mất intent; inbox chống effect trùng; không hứa broker chỉ nhận một lần.**

### 19.3. Relay nhiều replicas cần claim lock/lease

Không để hai relay instances cùng publish một outbox row không kiểm soát. Dùng:
- **SELECT ... FOR UPDATE SKIP LOCKED** trong transaction claim ngắn.
- Hoặc lease_owner/lease_until trên row, state PUBLISHING.
- Retry sau lease expiry nếu worker chết.
- Không giữ DB transaction mở trong suốt network call kéo dài.
- Theo dõi rows bị stuck, attempt_count và last_error redacted.

### 19.4. Outbox và RocketMQ transactional message khác gì?

| Mô hình | Nguồn bền vững | Cách xử lý lỗi | Điều kiện |
| --- | --- | --- | --- |
| **Outbox** | Local RDS transaction có outbox row | Relay retries; consumer idempotent | Dễ audit/independent broker API |
| **RocketMQ transaction message** | Broker half message + local transaction callback/check | Commit/Rollback half message dựa transaction result | Cần topic type Transaction, SDK checker và recovery contract |
| **Gửi trực tiếp sau COMMIT** | Chỉ RDS order | Crash có thể mất event | Không an toàn nếu event bắt buộc |
| **Publish trước COMMIT** | Chỉ broker | Consumers thấy event cho DB transaction có thể rollback | Không an toàn cho nhiều flows |

Outbox thường là phương án vững cho Java/Spring Boot + RDS trên Alibaba Cloud. Transactional message có thể có giá trị riêng nhưng cần hiểu broker handshake và transaction checks; không thay idempotent consumer.

## 20. RocketMQ Transactional messages và local transaction

Tài liệu ApsaraMQ 5.x hỗ trợ **transactional messages**, trong đó:
- Producer gửi **half message** đến broker.
- Local transaction thực hiện.
- Producer báo broker **commit** hoặc **rollback** theo kết quả local transaction.
- Nếu outcome chưa rõ, broker có thể **transaction check** từ producer.
- Consumer chỉ nhận business message khi giao dịch được commit đúng.

### 20.1. Rủi ro khi implement transaction checker sai

Nếu local RDS commit nhưng checker trả rollback do không tìm đúng business row:
- Có thể mất event.
Nếu local RDS rollback nhưng checker trả commit:
- Consumer có thể xử lý event không có source-of-truth.
Nếu checker dùng một biến memory không còn sau process crash:
- Không thể xác định trạng thái transaction bền vững.

**Checker phải truy vấn source-of-truth RDS** hoặc durable transaction state, với idempotent semantics.

### 20.2. Điều kiện 5.x gRPC cụ thể

Theo **ApsaraMQ Java sample code 2026**, khi dùng gRPC producer cho transactional message, **phải set topic lúc tạo producer**, nếu không transaction checks có thể bị trễ và half-message có khả năng bị bỏ sau thời hạn được tài liệu cảnh báo. Dùng transaction-specific topic và SDK example của release train đã pin.

### 20.3. Không suy rằng transaction message = distributed ACID

Ngay cả transactional message:
- Không bao phủ mọi remote HTTP service.
- Không tự rollback email/OSS.
- Không bảo đảm consumers exactly-once business effects.
- Không thay business reconciliation cho external payment.

## 21. FIFO messages: thứ tự theo MessageGroup

Khi một order phải nhận các trạng thái theo thứ tự **Created → Paid → Shipped**, có thể dùng **FIFO topic** và **MessageGroup = orderId**.

### 21.1. Builder minh họa

~~~java
// Yêu cầu topic được tạo đúng MessageType FIFO.
Message fifo = provider.newMessageBuilder()
    .setTopic("order-lifecycle-fifo-test")
    .setKeys(eventId)
    .setTag("OrderStateChanged")
    .setMessageGroup(orderId)
    .setBody(payloadBytes)
    .build();
~~~

### 21.2. Cần hiểu phạm vi bảo đảm

- Thứ tự áp dụng trong **cùng MessageGroup**, không global giữa mọi orders.
- Producer phát các events cùng group theo đúng thứ tự và không song song lộn xộn.
- Consumer ordered mode phải **process đồng bộ** và ACK theo order.
- Một event poison có thể block messages sau trong cùng group.
- Replay/duplicate vẫn có thể có; lưu **aggregateVersion** và state transitions hợp lệ.
- FIFO làm giảm mức song song trong hot message group, cần chọn key hợp lý.

### 21.3. Bảo vệ out-of-order ở database

Một event **OrderPaid** với version 3 và **OrderCreated** với version 1 có thể đến khác source, hoặc retry bản cũ. Dùng optimistic version/state guard:

~~~sql
UPDATE order_projections
SET status = 'PAID', version = 3
WHERE order_id = :orderId AND version = 2;
~~~

Nếu affected rows = 0, cần phân loại duplicate, missing prior event hoặc conflict. Không cứ ghi đè status vì thấy một message mới.

## 22. Scheduled/Delayed messages trong Java

Use cases:
- Nhắc thanh toán sau 15 phút.
- Kiểm đơn PENDING sau delay.
- Retry business process theo lịch.
- Hẹn gửi thông báo.

Cần tạo **MessageType Delay topic** đúng.

### 22.1. SetDeliveryTimestamp

~~~java
// Yêu cầu topic MessageType=Delay; timestamp milliseconds từ UTC epoch.
long deliverAtMillis = System.currentTimeMillis()
    + 15L * 60L * 1000L;

Message delayMessage = provider.newMessageBuilder()
    .setTopic("order-followup-delay-test")
    .setKeys(eventId)
    .setTag("OrderPaymentTimeoutCheck")
    .setDeliveryTimestamp(deliverAtMillis)
    .setBody(payloadBytes)
    .build();
~~~

**Không mặc định broker hỗ trợ mọi khoảng delay/đúng millisecond**; kiểm limit theo edition/topic/SDK. Hệ thống clock ECS/ACK lệch có thể lên lịch sai. Delay message không thay database timeouts hoặc durable scheduler khi nghiệp vụ cần strict time.

### 22.2. Delay event handler phải idempotent

Nếu OrderPaymentTimeoutCheck được gửi lại:
- Đọc order trạng thái hiện tại từ RDS.
- Nếu đã PAID → no-op.
- Nếu còn PENDING và deadline đạt → mark EXPIRED theo optimistic update.
- Không hủy đơn đã thanh toán chỉ vì một message cũ vừa được replay.

## 23. Producer và consumer không nên giữ transaction dài

Một thiết kế sai:
- Mở RDS transaction.
- Gọi broker send chờ 30 giây.
- Giữ locks.
- Timeout rồi retry.
- DB pool cạn và order service sụp.

Giải pháp:
- Outbox: DB transaction chỉ ghi order+intent, COMMIT nhanh.
- Relay: network send ngoài transaction nghiệp vụ; mark published trong transaction riêng.
- Consumer: DB transaction nhanh, ACK sau COMMIT.
- External slow effects: tách bước và có business state/lease/saga.
- Không block SDK PushConsumer worker quá lâu với external API nếu không kiểm timeout/invisibility.

### 23.1. Tổng latency theo async architecture

~~~text
End-to-end event latency =
  time to COMMIT outbox +
  relay scheduling delay +
  broker send latency +
  broker queue wait +
  consumer fetch wait +
  business processing latency +
  ACK latency
~~~

Mỗi thành phần có metrics khác nhau, và user-facing HTTP latency chỉ là một phần. Nếu relay polling 5 giây, đừng kỳ vọng notification event được nhận trong 100 ms.

## 24. Spring Cloud Alibaba RocketMQ binder và Spring Boot starter

Có ba mức API thường gặp:

| Tầng | Ví dụ | Khi nên chọn |
| --- | --- | --- |
| **gRPC client trực tiếp** | rocketmq-client-java, Producer/Push/SimpleConsumer | Dự án mới cần RocketMQ 5.x semantics rõ |
| **RocketMQ Spring Boot gRPC starter** | rocketmq-v5-client-spring-boot-starter | Spring DI/lifecycle/config theo SDK này |
| **Spring Cloud Alibaba Spring Cloud Stream binder** | spring-cloud-starter-stream-rocketmq | Muốn function/binding abstraction, phải kiểm compatibility |

### 24.1. Giao diện Spring Cloud Stream function

~~~java
// PSEUDOCODE theo Spring Cloud Function, không là RocketMQ gRPC API.
@Configuration
public class EventBindings {
    @Bean
    public java.util.function.Consumer<OrderCreatedEvent>
            inventoryEventConsumer(InventoryReservationService service) {
        return event -> service.reserve(event);
    }
}
~~~

~~~yaml
# PSEUDO config Spring Cloud Stream; không chạy nguyên xi với gRPC endpoint.
spring:
  cloud:
    function:
      definition: inventoryEventConsumer
    stream:
      bindings:
        inventoryEventConsumer-in-0:
          destination: "orders-created-test"
          group: "inventory-consumer-test"
~~~

**Cảnh báo:** Spring Cloud Alibaba RocketMQ binder có lịch sử tích hợp **Remoting/NameServer API**; không thể lấy **gRPC endpoint** gán vào **name-server** rồi hy vọng tự tương thích. Xác minh SCA release train, binder underlying client, product broker version, supported message types/ACK semantics. Nếu cần 5.x gRPC-specific feature chưa được binder hỗ trợ, dùng direct SDK/starter tương ứng.

### 24.2. Không thêm cả ba starters tùy tiện

Trộn Spring Cloud Stream binder, RocketMQ Remoting starter và gRPC starter trong cùng Boot app có thể:
- Auto-configure multiple clients.
- Duplicated consumers.
- Endpoint/auth protocol conflicts.
- Dependency convergence/Netty conflicts.
- Hard-to-debug retries.

Chọn **một integration strategy cho một topic/group path**, document rõ ở architecture record.

## 25. Quản lý PushConsumer như Spring Boot bean

Một service chỉ nên khởi tạo consumer sau khi những phụ thuộc nghiệp vụ (schema, DB connection, config) sẵn sàng.

### 25.1. Consumer bean dùng InventoryReservationService

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import java.util.Collections;

@Configuration
public class RocketMqConsumerConfig {
    @Bean(destroyMethod = "close")
    public PushConsumer inventoryPushConsumer(
            Environment env, InventoryMessageHandler handler)
            throws Exception {

        String endpoint = env.getRequiredProperty("app.rocketmq.endpoint");
        String topic = env.getRequiredProperty(
            "app.rocketmq.order-events-topic");
        String group = env.getRequiredProperty(
            "app.rocketmq.inventory-consumer-group");

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration client = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();

        FilterExpression filter =
            new FilterExpression("OrderCreated", FilterExpressionType.TAG);

        return provider.newPushConsumerBuilder()
            .setClientConfiguration(client)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(
                Collections.singletonMap(topic, filter))
            .setMessageListener(view -> {
                try {
                    // Handler thực hiện validate, transactional DB write
                    // và trả về chỉ sau COMMIT.
                    handler.process(view);
                    return ConsumeResult.SUCCESS;
                } catch (RuntimeException ex) {
                    return ConsumeResult.FAILURE;
                }
            })
            .build();
    }
}
~~~

**Cần thêm** class InventoryMessageHandler, database và Jackson wiring theo dự án. Đối với business errors/permanent malformed events, không cho exception bị bỏ qua rồi ACK nhầm. Cần đánh dấu **quarantine/audit** đúng quy trình.

### 25.2. Handler thực thi ngoài callback API nhưng trong cùng thread

~~~java
import org.apache.rocketmq.client.apis.message.MessageView;
import org.springframework.stereotype.Component;

@Component
public class InventoryMessageHandler {
    private final InventoryReservationService inventory;
    private final EventParser parser;

    public InventoryMessageHandler(
            InventoryReservationService inventory) {
        this.inventory = inventory;
        this.parser = new EventParser();
    }

    public void process(MessageView view) {
        try {
            String body = RocketBodyDecoder.bodyAsUtf8(view);
            OrderCreatedEvent event = parser.read(body);
            inventory.reserve(event); // Transaction COMMIT trước return
        } catch (Exception ex) {
            // Ánh xạ lỗi và ghi log đã redact ở nơi được quản trị.
            throw new IllegalStateException("Cannot process order event", ex);
        }
    }
}
~~~

**Ràng buộc Spring transaction:** @Transactional hoạt động khi gọi qua proxy Bean do Spring quản lý, không tự gọi self-invocation trong cùng object rồi mong transaction bắt đầu. Khi method inventory.reserve trả về thành công, Spring proxy đã hoàn tất COMMIT/rollback theo quy tắc transaction manager. Dù vậy với external effects phải dùng state machine/idempotency riêng.

### 25.3. Readiness và graceful shutdown

- Khởi động consumer sau khi Spring app context có datasource và config.
- Không tạo consumer duplicate do cả bean và một @PostConstruct khác.
- Khi ACK rolling deployment, ngừng nhận message và close consumer theo terminationGracePeriodSeconds.
- Nếu đang xử lý nhưng timeout shutdown, retry có thể xảy ra: idempotent handler bắt buộc.
- Không kéo dài termination vô hạn, đánh đổi với replica availability và cost.
- Lưu metrics in-flight, active threads, last successful consume time.
- Nếu broker mất kết nối, cân nhắc service-specific readiness thay vì ép mọi HTTP route unavailable.

## 26. Retry và Dead Letter Queue (DLQ) trên RocketMQ 5.x

Tài liệu **ApsaraMQ Consumption Retry (20/06/2026)** nêu retry là cơ chế phục hồi xử lý lỗi, **không phải công cụ rate limiting**.

### 26.1. PushConsumer retry

- Callback trả FAILURE, throw exception hoặc processing timeout.
- Broker/SDK chuyển message tới waiting/retry path.
- Khoảng retry và max retry count phụ thuộc consumer group/console và message type.
- Khi vượt giới hạn, có thể chuyển tới DLQ nếu dead-letter retention được bật, hoặc discard theo policy.
- Với FIFO, failure có thể ảnh hưởng messages tiếp theo trong cùng MessageGroup.

### 26.2. SimpleConsumer retry

- receive cấp message **InvisibleDuration**.
- Sau deadline, nếu chưa ACK, message được giao lại.
- Nếu cần xử lý lâu, **ChangeInvisibleDuration** trước khi deadline hết.
- Retry budget/max retry count và DLQ policy vẫn cần được cấu hình và xác minh trên instance/group.

**Lưu ý:** Không lấy retry mặc định của **Message Integration tasks** áp cho **ApsaraMQ broker consumer group**; đó là hai feature có policy riêng dù cùng tên sản phẩm.

### 26.3. Phân loại lỗi giúp giảm poison loops

| Lỗi | Có hồi phục khi retry? | Xử lý |
| --- | --- | --- |
| DB connection timeout ngắn | Có thể | Retry có backoff, circuit breaker |
| RDS unique duplicate đã commit | Không cần | No-op + ACK |
| Malformed JSON | Không nếu payload không đổi | Quarantine/DLQ, alert |
| Schema version chưa hỗ trợ | Cần deploy compatible code | DLQ giữ event và owner |
| Invalid tenant/authorization | Không tự retry | Audit/quarantine, không ghi dữ liệu |
| External HTTP 429/503 | Có thể | Retry budget, jitter, rate control |
| Wrong topic/group config | Không tự giải quyết bằng retry | Sửa deployment/config |
| Customer payment UNKNOWN | Không tự chuyển thành paid | Reconciliation/idempotency |
| FIFO missing predecessor | Cần policy theo state | Retry có giới hạn hoặc hold/reconcile |

### 26.4. DLQ phải có người xử lý

Một dead-letter event không phải đã được xử lý. Production cần:
- Dashboard DLQ count và age.
- Owner/service và alert thresholds.
- Retention/expiry theo edition và group.
- Kiểm root cause và fix code/schema/dependency.
- **Redrive idempotent** về đúng topic/group theo công cụ được hỗ trợ.
- Chống redrive vô hạn hoặc trigger gửi lại payment.
- Audit ai redrive, số events và outcome.

### 26.5. Quy trình DLQ redrive

1. Chụp incident context (RequestId/Message ID, eventId, reason).
2. Xác nhận source-of-truth RDS/state và bảo mật payload.
3. Phân loại permanent/transient error.
4. Deploy fix tương thích.
5. Chọn batch nhỏ trong sandbox/canary.
6. Reprocess idempotently, ACK nếu đã xử lý.
7. Đo duplicate effects, DB load, retry rate.
8. Nếu pass, mở rộng batches, không gây retry storm.
9. Xác minh DLQ giảm và consumer backlog về bình thường.
10. Lưu audit/reconciliation và cleanup.

## 27. Giám sát producer/consumer và message tracing

Một integration đáng tin cần quan sát ba lớp:
- **Producer:** tốc độ gửi, send latency, success/error, pending outbox.
- **Broker:** topic storage/throughput, queue backlog, retry, DLQ, quotas.
- **Consumer:** consume rate, handler time, success/failure, in-flight, business effect.

### 27.1. Metrics gợi ý

| Metric | Công dụng |
| --- | --- |
| producer_send_total{topic,result} | Số message gửi và lỗi |
| producer_send_latency_seconds | p50/p95/p99 thời gian send |
| outbox_pending_rows | Sự kiện đã COMMIT nhưng chưa publish |
| outbox_oldest_age_seconds | Độ trễ relay |
| consumer_received_total{group,topic} | Throughput nhận |
| consumer_committed_total{group} | Xử lý thành công |
| consumer_failure_total{reason} | Phân loại transient/permanent |
| consumer_processing_duration | Thời gian handler DB/HTTP |
| consumer_inflight | Số messages đang xử lý |
| consumer_backlog_age_seconds | Độ trễ message chưa xử lý |
| consumer_retry_total | Retry pressure |
| consumer_dlq_total | Dead letter count/age |
| business_duplicate_suppressed_total | Số duplicates inbox chặn |
| inventory_reservation_invariant_failures | Business correctness alerts |
| broker_connection_errors_total | Network/auth/TLS failures |

Đây là **tên metrics tự thiết kế**, không khẳng định tồn tại sẵn trong mọi edition/SDK. Sử dụng **ApsaraMQ Console message traces, CloudMonitor, ARMS/OpenTelemetry và SLS** theo khả năng sản phẩm.

### 27.2. Correlation chain

~~~mermaid
sequenceDiagram
    participant API as order-service
    participant DB as RDS + Outbox
    participant RELAY as Outbox relay
    participant MQ as RocketMQ
    participant CONS as inventory-consumer
    API->>DB: Save Order + eventId E
    RELAY->>DB: Claim E
    RELAY->>MQ: Publish E / broker messageId M
    MQ-->>RELAY: SendReceipt M
    MQ->>CONS: MessageId M + eventId E
    CONS->>DB: Commit inbox E and reservation
    CONS-->>MQ: ACK
~~~

Nên log **eventId, aggregateId, topic, group, Message ID, traceId, consumer attempt, application version** ở những nơi an toàn. Không đưa full payload/PII/secret vào log, và không đưa Message ID/Order ID với cardinality vô hạn vào Prometheus metric labels.

### 27.3. Message trace không thay application tracing

Broker trace giúp biết:
- Producer gửi lúc nào.
- Message vào Ready/Inflight/Retry/DLQ.
- Consumer nào nhận và báo kết quả.

Application distributed tracing giúp biết:
- RDS transaction mất bao lâu.
- External API nào chậm.
- Business validation fail ở đâu.
- Event nào bị dedupe.
- Khi nào business state được reconcile.

Cần kết hợp cả hai để chẩn đoán end-to-end.

### 27.4. Retention và dữ liệu nhạy cảm

Messages được lưu một thời gian theo edition/instance/billing. Message trace/console có thể hiển thị headers/keys/payload theo tính năng, vì vậy:
- Tránh PII và secrets trong key/tag/properties.
- Nếu cần payload nhạy cảm, encrypt at application layer theo policy và quản lý keys.
- Cấp quyền console/tracing tối thiểu.
- Có data retention/erasure approach cho dữ liệu được copy vào nhiều groups.

## 28. Bảo mật khi tích hợp ApsaraMQ trên Alibaba Cloud

### 28.1. Ba biên cần phân biệt

| Biên | Cơ chế |
| --- | --- |
| **Network** | VPC/private endpoint, SG/NACL, DNS, public access control |
| **Broker identity/auth** | Instance auth mode, username/password ở public path nếu yêu cầu, TLS |
| **Business authorization** | Consumer schema, tenant/source validation và downstream RDS/OSS permissions |

**Message đến từ broker không có nghĩa payload được phép cập nhật mọi order/tenant.** Consumer cần xác minh nguồn, schema, tenant và business state theo hợp đồng.

### 28.2. VPC authentication không đồng nghĩa không cần network security

Với VPC endpoint trong các cấu hình docs 2026, không cần explicit instance username/password. Tuy nhiên:
- Chỉ cho các workloads cần thiết có network path.
- VPC membership không thay business authorization.
- Với cross-account/network, xác minh IAM/network policy.
- Public endpoint nên hạn chế/không bật nếu không cần.
- TLS trust không được tắt tùy tiện.

### 28.3. Nếu dùng public endpoint

Mẫu cấu hình **minh họa**, không dùng literal password:

~~~java
// Dành cho public endpoint khi ApsaraMQ yêu cầu instance credentials.
// Import StaticSessionCredentialsProvider từ gRPC SDK theo version.
ClientConfiguration client = ClientConfiguration.newBuilder()
    .setEndpoints(publicEndpointFromConsole)
    .setCredentialProvider(
        new StaticSessionCredentialsProvider(
            secretStore.getInstanceUsername(),
            secretStore.getInstancePassword()))
    .build();
~~~

**Instance username/password** không phải Alibaba Cloud account root AK. Trên production, dùng secret provider có rotation và quyền giới hạn; không log hoặc hard-code secrets.

### 28.4. Producer và consumer permissions

Nếu identity model/edition có broker permissions:
- Producer chỉ gửi vào topics được phép.
- Consumer chỉ subscribe groups/topics cần thiết.
- CI/deploy không được phép xóa production topics nếu không cần.
- Operators đọc message trace/DLQ có audit trail.
- Tách sandbox/prod identities và endpoint configs.
- Không để API HTTP nội bộ gọi publish arbitrary topic/tag/tenant chưa được kiểm soát.

### 28.5. TLS và transport encryption

Với gRPC v2 SDK và 5.x broker, TLS thường được bật mặc định theo bảng 2026. Trước khi tắt TLS vì lỗi handshake:
- Kiểm endpoint host đúng region.
- Kiểm port/protocol.
- Kiểm proxy/certificate chain.
- Kiểm SDK version và TLS support.
- Kiểm ngày giờ OS nếu cert validation lỗi.
- Kiểm Security Groups và firewall.

## 29. Backpressure, concurrency và sizing

### 29.1. Không chỉ scale consumer theo CPU

Giả sử:
- Producer phát **3.000 messages/giây**.
- Mỗi consumer xử lý trung bình 20 ms.
- Một worker thread lý tưởng xử lý **50 messages/giây**.
- Có 20 effective worker threads → năng lực lý thuyết **1.000 messages/giây**.

Backlog tăng khoảng:

\[
\Delta Q/\Delta t \approx \lambda_{\mathrm{in}}-\mu_{\mathrm{out}}
=3000-1000=2000\ \text{messages/s}
\]

Đây là **mô hình ước lượng**, không phải benchmark thật. Concurrency phụ thuộc SDK scheduling, DB connections, broker queues, network, message type và downstream limits.

### 29.2. Thời gian cần để tiêu backlog

Nếu có backlog 600.000 messages và sau tăng worker năng lực xử lý ròng là **2.000 messages/s** lớn hơn input, thời gian xả backlog lý thuyết:

\[
T_{\mathrm{drain}}\approx
\frac{600000}{2000}=300\ \text{giây}
\]

Thực tế cần margin cho retries, poison events, RDS locks và throttling. Không tăng số Pods vô hạn khi bottleneck ở RDS/PSP.

### 29.3. Đặt giới hạn hợp lý

- Producer: giới hạn in-flight async sends, bounded queue và backoff.
- SimpleConsumer: max batch, poll concurrency, invisibility duration theo tail latency.
- PushConsumer: không block listener ngoài timeout/SDK thread model.
- DB: pool size/locks/transaction duration, admission control.
- External API: rate limit, circuit breaker, retry budget.
- ACK: HPA dựa CPU và lag/latency nếu có metrics adapter đáng tin.
- Broker: quotas/throughput/instance SKU theo Console.
- FIFO: phân tán theo MessageGroup, tránh một group quá nóng.

### 29.4. Little's Law cho in-flight processing

Với throughput **λ** và xử lý trung bình **W**:

\[
L\approx \lambda W
\]

Nếu một consumer xử lý 500 msg/s với W=0,2 giây, hệ thống có xấp xỉ **100 in-flight messages**. Đây là định luật ở điều kiện ổn định, không thay load test; nếu latency đuôi dài, cần thêm margin và health alerts.

## 30. Chi phí managed RocketMQ và cost control

Các thành phần có thể tạo chi phí:
- Instance Edition/SKU, reserved capacity hoặc serverless requests.
- Message throughput/messages/resources theo billing model.
- Data storage/retention và message traces theo khả năng.
- Public/cross-region transfer hoặc NAT/private connectivity.
- Compute producer/consumer ECS/ACK/SAE.
- RDS outbox/inbox, indexes và transaction workload.
- ARMS/SLS/CloudMonitor logs/traces/metrics.
- Retry/DLQ redrive, duplicate processing và prolonged backlog.
- Operations/on-call/DR testing.

### 30.1. Mô hình chi phí khái quát

\[
C_{\mathrm{month}}\approx
C_{\mathrm{broker}}+
C_{\mathrm{message\ volume}}+
C_{\mathrm{storage}}+
C_{\mathrm{compute}}+
C_{\mathrm{network}}+
C_{\mathrm{observability}}+
C_{\mathrm{operations}}
\]

**Không phải công thức hóa đơn chính thức.** Giá/units/retention khác theo 5.x instance type, region, edition và public access. Đọc Pricing/Billing Console thay vì suy từ số messages duy nhất.

### 30.2. Giảm chi phí mà không làm mất tính đúng

- Dùng async nơi hợp lý, nhưng không tạo event/consumer groups không có mục đích.
- Đặt retention đáp ứng recovery/legal policy, không giữ vô thời hạn khi không cần.
- Không gửi PII/payload lớn; nếu file lớn, lưu OSS và gửi **object reference** có quyền hạn phù hợp.
- Tránh retry storm do downstream DB không chịu được.
- Tối ưu consumer batch/connection pooling.
- Áp **idempotency** tránh duplicate side effects/chi phí external.
- Bật sampling/log retention hợp lý.
- Gắn owner/cost budget/alerts cho broker, database, network và monitoring.
- Dọn sandbox resources sau lab.

## 31. Triển khai trên ECS, ACK, SAE và serverless

| Môi trường | Producer/consumer lifecycle | Điểm cần chú ý |
| --- | --- | --- |
| **ECS Java process** | Systemd/service runner hoặc Docker | VPC endpoint, OS patch, daemon restart |
| **ACK Deployment** | Spring Beans trong container Pods | Pod termination, readiness, autoscale, node egress |
| **SAE** | Managed JAR/image deployment | Endpoint/connectivity/version hỗ trợ |
| **Function Compute/ECI** | Event-driven/ephemeral processes | Cold starts, lifecycle, long-lived consumer compatibility |
| **Local laptop** | Sandbox only | Public access/credentials/network cost, không dùng prod |

### 31.1. ACK Deployment: những điểm vận hành

- Producer/consumer cùng VPC hoặc route được phép tới 5.x instance endpoint.
- Spring Boot **close** Producer/Consumer khi Pod dừng.
- terminationGracePeriodSeconds đủ để hoàn tất current handler hoặc để broker retry.
- HPA scale consumers cần xét broker backlog và RDS pool/capacity.
- Liveness không nên chết vì broker temporary outage làm restart storm.
- Readiness đối với worker chỉ tiêu thụ messages có thể dựa vào consumer health/DB theo business policy.
- Gắn app/version/group/topic labels trong metrics, không gắn Message IDs.
- Không để tất cả Pods cùng tạo duplicate scheduler/outbox jobs không khóa.
- Nên tách Deployment **relay** và **consumer** theo khả năng scale/retry khác nhau.

### 31.2. Example Kubernetes env wiring

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-consumer
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-consumer
  template:
    metadata:
      labels:
        app: inventory-consumer
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: inventory-consumer
          image: REPLACE_WITH_APPROVED_IMAGE_DIGEST
          env:
            - name: APP_ROCKETMQ_ENDPOINT
              value: REPLACE_WITH_APPROVED_5X_GRPC_VPC_ENDPOINT
            - name: APP_ROCKETMQ_ORDER_EVENTS_TOPIC
              value: orders-created-test
            - name: APP_ROCKETMQ_INVENTORY_CONSUMER_GROUP
              value: inventory-consumer-test
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Kubernetes Spring relaxed binding cho các biến này phải được **kiểm thử với property names thực**; với ứng dụng nghiêm ngặt có thể dùng SPRING_APPLICATION_JSON hoặc structured config. YAML trên là minh họa thiếu production securityContext, liveness/readiness, secret injection, node placement và resource quotas; không apply nguyên xi.

### 31.3. Serverless không đồng nghĩa consumer luôn chạy

Long-lived Push/Simple consumers cần process sống để poll/receive liên tục. Function Compute event-triggered runtime có thể không thích hợp để đặt một vòng while(true) vô hạn; chọn trigger/connector được hỗ trợ hoặc managed container/SAE/ACK cho long-running workers.

## 32. Troubleshooting matrix

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| gRPC client không kết nối | Remoting endpoint hoặc port sai | SDK artifact và instance endpoint |
| Cannot resolve host | DNS/VPC/endpoint typo | Instance Console, DNS, routes |
| TLS handshake fail | Hostname/cert/proxy/version | TLS settings, SDK, endpoint |
| Public endpoint unauthorized | Thiếu instance username/password | StaticSessionCredentialsProvider |
| VPC vẫn unauthorized | Chưa bật/hỗ trợ VPC auth-free hoặc route sai | Instance edition/auth setting |
| Topic not found | Chưa tạo topic/khác instance/region | Console topic/instance |
| Message type mismatch | Normal publish tới FIFO/Delay/Transaction topic | MessageType và builder |
| Producer send timeout | Broker/network/throttling | Send latency, retries, quotas |
| Message send success nhưng consumer không nhận | Sai group/tag/consumer chưa chạy | Subscription, trace, group status |
| Consumer receive empty | Poll scheduling/storage hoặc filter | Retry receive, message trace |
| Push callback trả SUCCESS sớm | Dispatch background async rồi ACK | Remove async handoff |
| Consumer retry liên tục | Handler DB/network/permanent poison | Error reasons, retries, DLQ |
| DLQ tăng | Malformed schema/DB outage | DLQ inspection/redrive |
| Message xử lý hai lần | ACK loss/timeout/duplicate publish | Unique inbox/business constraints |
| FIFO messages out of order | MessageGroup sai hoặc async callback | FIFO topic, group key, version guard |
| Delay message không đến đúng giờ | Wrong type/timestamp/limits/clock | Delay topic, UTC clock, docs |
| Outbox rows stuck | Relay claim/lease/crash/publish failure | Outbox age, lease expiry |
| Read successful but write duplicate | Business key không unique | Domain invariants, RDS constraints |
| Spring Boot startup error | gRPC vs Remoting starters chồng nhau | Dependency tree/autoconfig |
| ACK consumer die during rollout | Graceful shutdown/timeout | Pod termination, retry |
| Costs suddenly increase | Retry storm/backlog/logging | Billing/metrics/quotas |

### 32.1. Trình tự điều tra khi producer gửi lỗi

1. Xác định SDK artifact/version, protocol gRPC hay Remoting.
2. Kiểm instance 5.x, region, endpoint chính xác.
3. Kiểm VPC/public path, DNS, port và TLS.
4. Kiểm auth mode: VPC exemption hay instance credentials trên public.
5. Kiểm topic tồn tại và **MessageType đúng**.
6. Kiểm payload bytes/message size/required fields.
7. Kiểm throttling/instance quota.
8. Xác định send outcome success/unknown từ exception.
9. Ghi eventId, RequestId/Message ID nếu có, latency.
10. Không retry vô hạn hoặc tạo eventId mới khi gặp timeout.

### 32.2. Trình tự điều tra khi consumer không nhận

1. Kiểm message đã được broker nhận qua **SendReceipt/trace**.
2. Kiểm đúng consumer group và subscription tag.
3. Kiểm consumer client connected/healthy.
4. Kiểm đã có messages ở Ready/Inflight/WaitingRetry/DLQ.
5. Kiểm shared group có consumer instance khác đang nhận.
6. Kiểm SimpleConsumer đang poll hay đã dừng vòng lặp.
7. Kiểm PushConsumer callback có throw/timeout.
8. Kiểm idempotency inbox có chặn event hợp lệ vì sai namespace/group.
9. Kiểm broker retention và DLQ.
10. Kiểm business effect RDS thật, không chỉ callback log.

## 33. Bài thực hành A: Producer Java và PushConsumer

**Mục tiêu:** Gửi một normal message qua 5.x gRPC SDK, thấy SendReceipt và PushConsumer trả SUCCESS sau khi xử lý.

### 33.1. Điều kiện

- Có ApsaraMQ for RocketMQ **5.x sandbox instance**.
- Tạo topic **orders-created-test** với MessageType **Normal**.
- Tạo consumer group **inventory-consumer-test**.
- Có endpoint **5.x gRPC** đúng network, JDK 17 và Maven.
- Thêm dependency **rocketmq-client-java:5.2.2** theo version guide 2026.
- VPC auth/public auth đã cấu hình đúng, không sử dụng production credentials.

### 33.2. Các bước

1. Xác minh topic, consumer group và endpoint trong Console.
2. Tạo Java Producer theo ví dụ mục 10.
3. Tạo PushConsumer theo mục 13, dùng Tag OrderCreated.
4. Chạy consumer trước, giữ tiến trình hoạt động.
5. Producer gửi event có **eventId duy nhất** trong JSON và message key.
6. Lưu Message ID từ SendReceipt.
7. Kiểm Message Trace trong Console và log consumer.
8. Consumer validate event và trả SUCCESS.
9. Đổi tag producer thành OtherEvent, kiểm filter không nhận.
10. Khôi phục tag, thử lại.
11. Tắt consumer rồi khởi động lại, xác minh kết nối/group.
12. Dọn sandbox resources và đóng clients.

### 33.3. Bảng nghiệm thu

| Hạng mục | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| SendReceipt | Có Message ID | ... | ... |
| Topic type | Normal | ... | ... |
| Consumer group | inventory-consumer-test | ... | ... |
| Tag đúng | Listener nhận | ... | ... |
| Tag khác | Không nhận ở listener này | ... | ... |
| SUCCESS | Consumption được ghi nhận | ... | ... |
| Security | Không lộ secrets | ... | ... |
| Cleanup | Không còn resources test thừa | ... | ... |

**Không điền Actual hoặc Message ID giả** nếu chưa thực hành thật.

## 34. Bài thực hành B: SimpleConsumer, crash window và ACK

**Mục tiêu:** Hiểu ACK sau COMMIT và duplicate delivery.

### 34.1. Bình thường

1. Producer phát eventId=E-01.
2. SimpleConsumer receive message.
3. Decode/validate body, xác minh schema/tenant.
4. RDS transaction ghi inbox và reservation.
5. COMMIT.
6. Consumer ack.
7. Xác minh một inbox marker và một business reservation.

### 34.2. Crash sau COMMIT trước ACK

1. Producer phát E-02.
2. Consumer COMMIT inbox + reservation.
3. Giả lập process crash **trước consumer.ack** trong sandbox.
4. Khởi động consumer mới, chờ redelivery sau InvisibleDuration.
5. Consumer thấy processed_events(E-02) đã tồn tại, no-op.
6. ACK redelivery.
7. Kiểm số reservation vẫn **1**, không phải 2.

### 34.3. Xử lý lâu hơn invisibility

1. Cấu hình InvisibleDuration ngắn trong sandbox.
2. Giả lập handler lâu hơn deadline.
3. Quan sát message có thể được redeliver khi worker đầu vẫn chạy.
4. Thực hành ChangeInvisibleDuration trước deadline theo SDK được hỗ trợ.
5. Dùng unique inbox và business constraint để bảo vệ race.
6. Đo handler p99 và chọn duration với margin hợp lý.

### 34.4. Ma trận kết quả

| Tình huống | Điều kiện đạt |
| --- | --- |
| Crash trước DB transaction | Retry hoàn tất một effect |
| Crash trong transaction | Rollback, retry |
| Crash sau COMMIT trước ACK | No-op khi redelivery |
| ACK bị mất | Handler không nhân đôi effect |
| Duplicate eventId concurrent | Unique constraint chặn |
| New eventId cùng orderId | Domain unique key chặn side effect sai |
| Handler timeout rồi vẫn chạy | Business state an toàn |
| DLQ redrive | Vẫn idempotent |

## 35. Bài thực hành C: Transactional outbox + idempotent inbox

**Mục tiêu:** Ngăn mất event giữa RDS và RocketMQ, đồng thời không nhân đôi nghiệp vụ khi relay retry.

### 35.1. Chuẩn bị

- Postgres/RDS sandbox với **orders**, **outbox_events**, **processed_events**, **inventory_reservations**.
- RocketMQ 5.x Normal topic.
- Outbox relay có claim/lease mechanism.
- Consumer gRPC Push hoặc Simple với transactional handler.
- Không dùng payment production hoặc secrets thật.

### 35.2. Các bước

1. Trong một RDS transaction, insert order + outbox event E-10.
2. Cố tình throw exception trước COMMIT, xác minh cả hai rows rollback.
3. Lặp và COMMIT, xác minh order/outbox cùng tồn tại.
4. Relay claim outbox event.
5. Publish E-10, nhận SendReceipt.
6. Relay mark published.
7. Consumer ghi inbox + reservation trong một transaction, rồi ACK.
8. Thử crash relay **sau SendReceipt trước update published**.
9. Relay khác gửi lại cùng E-10, có thể broker tạo Message ID mới.
10. Consumer no-op nhờ inbox unique E-10.
11. Thử crash consumer sau COMMIT trước ACK.
12. Kiểm không có lost events hay duplicate effects trong business DB.
13. Đo outbox age, retry count và consumer lag.
14. Dọn sandbox.

### 35.3. Kết luận lab

**Outbox** bảo vệ việc phát ý định từ DB, không yêu cầu chỉ gửi một lần lên broker. **Inbox/unique business constraints** bảo vệ kết quả nghiệp vụ; ACK chỉ gửi sau khi COMMIT.

## 36. Bài thực hành D: FIFO, delay và dead-letter

### 36.1. FIFO đúng hợp đồng

1. Tạo topic **MessageType FIFO** và consumer group có **ordered delivery**.
2. Chọn messageGroup=ORDER-DEMO-1.
3. Một producer gửi **tuần tự trên một thread** Created(v1), Paid(v2), Shipped(v3).
4. Consumer xử lý đồng bộ và ACK từng event.
5. Xác minh version và state transitions trong RDS.
6. Inject failure ở v2, xem v3 trong cùng group bị chờ.
7. Tạo ORDER-DEMO-2 ở messageGroup khác, chứng minh xử lý độc lập.
8. Thử parallel sending để thảo luận vì sao strict FIFO cần **single producer + serial send + same message group**.

### 36.2. Delay message

1. Tạo topic **MessageType Delay**.
2. Publish event với deliveryTimestamp = now + 60.000 ms.
3. Kiểm message chưa được consumer nhận trước thời gian dự kiến.
4. Sau delay, consumer kiểm status của order trong RDS.
5. Nếu PAID → no-op; nếu PENDING quá hạn → expire có điều kiện.
6. Thử replay event, xác minh không expire/cancel hai lần.
7. Không cố sửa timestamp sau khi publish: tài liệu 2026 nêu **không thể hủy hoặc reschedule** đã gửi.

Giới hạn maximum scheduling window trong tài liệu: **7 ngày** với Standard và Serverless Professional, **40 ngày** với Professional/Enterprise Platinum theo edition được nêu. Luôn đọc limits chính xác của instance trước test.

### 36.3. Poison event và DLQ

1. Bật **dead-letter message retention** theo consumer group/policy trong Console.
2. Chọn dead-letter topic loại **Normal/FIFO**, không dùng original topic.
3. Publish event schemaVersion=999 hoặc JSON malformed.
4. Consumer không ACK giả tạo; cho retry tới giới hạn.
5. Kiểm event vào DLQ khi policy có lưu.
6. Sửa consumer, chạy một bản test tốt.
7. Redrive batch nhỏ, kiểm unique inbox và không duplicate effects.
8. Theo dõi DLQ count/age, audit và cleanup.

**Ràng buộc:** RocketMQ 5.x docs 2026 nêu dead letters **bị discard mặc định** nếu chưa bật lưu; không xem “DLQ luôn có sẵn” là bảo đảm. Redrive vòng lặp vào original topic có thể tạo retry avalanche.

## 37. Case study: Checkout và loyalty points trên ACK

### 37.1. Đề bài giả định

Một cửa hàng số có:
- order-service Spring Boot trên ACK, 6 Pods.
- payment-service kết nối PSP bằng idempotency keys.
- RDS/PolarDB cho orders/payment/points ledgers.
- ApsaraMQ 5.x **Normal topic OrderPaid**.
- loyalty, notification, analytics là ba consumer groups.
- Tải bình thường 200 events/s, flash sale 2.000 events/s.
- SLO nội bộ: backlog age dưới 30 giây khi bình thường.
- Không được charge/cộng điểm lặp do message redelivery.

Các con số là **bài toán giả định**, không là benchmark Alibaba Cloud.

### 37.2. Sơ đồ

~~~mermaid
flowchart TD
    WEB["Web checkout"] --> ORDER["Order service on ACK"]
    ORDER --> PAY["Payment with PSP idempotency"]
    ORDER --> RDS["RDS orders/payment + outbox"]
    RDS --> RELAY["Outbox relay + lease"]
    RELAY --> MQ["RocketMQ 5.x OrderPaid Normal topic"]
    MQ --> L["Loyalty group"]
    MQ --> N["Notification group"]
    MQ --> A["Analytics group"]
    L --> LEDGER["RDS inbox + points ledger"]
    N --> EMAIL["Email adapter"]
    A --> DW["Analytics projection"]
    OBS["RocketMQ traces + ARMS/SLS"] -. "Latency, retries, DLQ" .-> MQ
    OBS -. "Business effects" .-> L
~~~

### 37.3. Thiết kế

1. Payment chỉ chuyển thành **PAID** sau khi có kết quả xác thực từ PSP/nguồn sự thật.
2. RDS transaction ghi **payment state + outbox OrderPaid** cùng lúc.
3. Outbox relay gửi OrderPaid có **stable eventId**.
4. Loyalty consumer group nhận và ghi **unique inbox + points ledger** cùng RDS transaction.
5. Notification group xử lý email với idempotent notification record.
6. Analytics group xử lý read model/schemaVersion riêng.
7. Consumers chỉ ACK sau business effect hoặc durable handoff được xác minh.
8. Broker retries xử lý transient errors, DLQ retention bật cho poison events.
9. RocketMQ message trace và ARMS giúp truy request/broker/DB.
10. Sau timeout/UNKNOWN, reconciliation lấy authoritative status, không gọi PSP charge lại tùy tiện.

### 37.4. Tình huống lỗi

| Lỗi | Cách xử lý |
| --- | --- |
| Relay publish rồi crash | Retry cùng eventId; inbox chặn duplicate |
| Loyalty DB tạm lỗi | Retry/backoff, backlog và alerts |
| Message ID khác nhưng eventId giống | Một business effect |
| Payment provider timeout | UNKNOWN → reconcile, không giả PAID |
| Notification send rồi crash trước ACK | Notification idempotency/outbound log |
| Poison schema event | DLQ retention, owner và controlled redrive |
| Consumer group scale up | Đo DB bottleneck, không chỉ CPU |
| ACK Pod bị kill trong callback | ACK loss/retry có thể xảy ra; inbox an toàn |
| FIFO cần cho order states | Dùng đúng MessageGroup, serial sends, ordered group và state guards |
| Chi phí tăng | Kiểm retries/throughput/logging/NAT |

### 37.5. Tiêu chí nghiệm thu

- Không mất event đã COMMIT outbox trong recovery window.
- Không có duplicate points ledger entries.
- Không có duplicate PSP charges.
- Consumer groups tách đúng nghiệp vụ.
- Message schema hỗ trợ version và tenant/source validation.
- DLQ retention và redrive đã test.
- p95/p99 và backlog age theo SLO nội bộ.
- Secrets/PII không xuất hiện trong key/tag/logs.
- Billing alerts và cleanup đã cấu hình.

## 38. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “SendReceipt = consumer hoàn tất” | Chỉ xác nhận broker accept ở producer |
| “RocketMQ bảo đảm exactly-once RDS effect” | ACK loss/redelivery cần inbox/idempotency |
| “Message ID là business idempotency key” | Stable eventId do producer tạo |
| “Một group cho mọi services là broadcast” | Groups riêng cho xử lý độc lập |
| “Tên topic giống nhau nghĩa cross-instance” | Mỗi topic thuộc một instance |
| “Normal/FIFO/Delay/Transaction dùng chung topic” | 5.x topic MessageType phải khớp |
| “Normal topic tự bảo đảm thứ tự” | Không; FIFO có hợp đồng riêng |
| “Set MessageGroup là đủ strict FIFO” | Cần serial producer, ordered consumer |
| “Delay message hủy được sau gửi” | Timestamp không sửa/hủy theo docs |
| “DLQ luôn giữ message mặc định” | 5.x có thể discard nếu chưa bật retention |
| “PushConsumer có thể ACK trước background task” | Sai, phải hoàn tất trước SUCCESS |
| “SimpleConsumer tự ACK” | Ứng dụng gọi ack |
| “InvisibleDuration càng dài càng tốt” | Kéo dài recovery khi worker chết |
| “Redis marker đủ cho RDS business exactly-once” | Cần atomic marker/effect và DB uniqueness |
| “@Transactional tự bao trùm RDS+MQ” | Không phải 1 ACID transaction |
| “Transaction message rollback PSP/OSS” | Không tự bao trùm external effects |
| “gRPC endpoint = Remoting NameServer” | Khác protocol/client |
| “Public gRPC dùng root AK” | Tài liệu 2026 dùng instance username/password theo auth mode |
| “Tăng consumer Pods luôn giảm backlog” | DB/hot FIFO group/rate limits là bottleneck |
| “Message trace đủ để điều tra RDS” | Cần application traces/business metrics |
| “Retry càng nhiều càng an toàn” | Dễ tạo avalanche, cost và duplicated effects |
| “Đổi SDK chỉ cần sửa pom.xml” | Cần test endpoint/auth/protocol/ACK semantics |

## 39. Checklist trước production

- [ ] Dịch vụ thật sự cần async/event-driven integration.
- [ ] Instance/region/edition đã chọn, topics và groups có owner.
- [ ] SDK gRPC/Remoting chọn đúng compatibility matrix.
- [ ] Maven SDK version pin, security/dependency scans.
- [ ] Topic MessageType đúng (Normal/FIFO/Delay/Transaction).
- [ ] Producer Message ID, eventId, key/tag schema có quy ước.
- [ ] Endpoint lấy từ Console và đúng VPC/public protocol.
- [ ] TLS/identity/private network/SG/NACL được xác minh.
- [ ] Public credentials ở Secret Manager, không root AK hoặc hard-coded.
- [ ] Producer reused, close và graceful shutdown được test.
- [ ] Send timeout outcome UNKNOWN được xử lý idempotently.
- [ ] Outbox RDS cùng transaction với nghiệp vụ, có claim/lease/retry.
- [ ] Consumer process + inbox DB transaction COMMIT trước ACK.
- [ ] Unique business constraints chặn duplicate eventId/order effects.
- [ ] PushConsumer không dispatch async rồi trả SUCCESS.
- [ ] SimpleConsumer ACK/invisibility/timeout có tests.
- [ ] Filter tag/topic/group đúng, không dùng tag làm authorization.
- [ ] FIFO: MessageGroup + serial producer send + ordered consumer.
- [ ] Delay: dùng Delay topic và kiểm maximum schedule window.
- [ ] Transaction message checker dựa vào durable local source-of-truth.
- [ ] Retry budget và DLQ retention bật theo policy, có owner.
- [ ] Poison events được quarantine/redrive có kiểm soát.
- [ ] Schema versioning, tenant validation và no secrets/PII trong metadata.
- [ ] Có message traces, business eventId correlation, SLO.
- [ ] Có outbox age, backlog age, failure/duplicate/DLQ dashboards.
- [ ] Node/Pod graceful shutdown được test trên ACK/SAE.
- [ ] Scale concurrency theo downstream RDS/broker capacity.
- [ ] Có cost/billing budgets, retention policy, cleanup sandbox.
- [ ] Có runbook cho network/TLS/auth, signature, topic, retries, DLQ.
- [ ] Có canary/rollback và fault-injection tests trước release.

## 40. Tài liệu chính thức và kết luận

### 40.1. SDK và Java integration

1. [ApsaraMQ 5.x — Java SDK version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — gRPC/Remoting artifacts, Spring Boot starters, tested versions; cập nhật 27/08/2026.
2. [ApsaraMQ 5.x — SDK reference overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — compatibility.
3. [ApsaraMQ 5.x — Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — producer/consumer examples.
4. [ApsaraMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — send, Push/Simple consume, endpoint/auth.
5. [ApsaraMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — callback/ACK, invisibility.
6. [ApsaraMQ 5.x — Topic management](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics) — MessageType và tạo topic.
7. [ApsaraMQ 5.x — Message model](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — ID/key/tag, message types, size limits.
8. [ApsaraMQ 5.x — SDK differences 4.x/5.x](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/differences-between-apsaramq-for-rocketmq-4-x-instances-and-apsaramq-for-rocketmq-5-x-instances) — protocol/features.

### 40.2. Reliability, DLQ, tracing, security

9. [ApsaraMQ 5.x — Consumption retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/Simple policies.
10. [ApsaraMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — dead-letter retention, topic rules.
11. [ApsaraMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — FIFO contract.
12. [ApsaraMQ 5.x — Scheduled/delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/scheduled-and-delayed-messages) — delivery time and limits.
13. [ApsaraMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half messages and transaction checks.
14. [ApsaraMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — broker trace.
15. [ApsaraMQ 5.x — TLS/encryption](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/message-storage-encryption) — gRPC vs Remoting TLS.
16. [Spring Cloud Alibaba — RocketMQ 2025.x Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/quick-start/) — binder/Stream path.
17. [Apache RocketMQ clients source](https://github.com/apache/rocketmq-clients) — gRPC SDK APIs/examples.
18. [Apache RocketMQ Spring](https://github.com/apache/rocketmq-spring) — Spring Boot starters.

**Cần xác minh theo deployment thật:** instance type, region, SDK protocol, endpoint, credentials, topic type, delivery mode, retention/quota/billing và message size. Các ví dụ là **STEP 4 teaching material**, chưa được biên dịch hoặc chạy trên broker thật; kiểm thử runtime và QA chuyên môn thuộc bước sau.

### 40.3. Kết luận

**Tích hợp producer/consumer RocketMQ trong Java không chỉ là gọi send và nhận message.** Với ApsaraMQ 5.x, một dự án mới nên cân nhắc **RocketMQ gRPC Java SDK**, dùng instance/endpoint/topic/group đúng loại. **Producer** phát event có ID nghiệp vụ ổn định, nhận SendReceipt và xử lý unknown outcomes; **PushConsumer** hoàn tất business logic trước khi trả SUCCESS; **SimpleConsumer** tự quản lý receive, invisibility và ACK. Các loại **Normal/FIFO/Delay/Transaction** có semantics và giới hạn khác nhau.

Để hệ thống tin cậy khi xảy ra lỗi, cần **transactional outbox** ở producer, **unique inbox và business constraints** ở consumer, **ACK sau COMMIT**, retry có giới hạn, DLQ retention có owner, schema validation, message tracing và reconciliation cho external effects. Trên Alibaba Cloud, còn phải thiết kế **VPC/TLS/auth, Spring Boot lifecycle, ACK/SAE graceful shutdown, backlog monitoring, sizing và cost controls**. Khi các tình huống duplicate delivery, crash windows, handler timeout, FIFO/delay và DLQ redrive đã được kiểm thử, tích hợp RocketMQ mới đủ cơ sở để vận hành production an toàn.
