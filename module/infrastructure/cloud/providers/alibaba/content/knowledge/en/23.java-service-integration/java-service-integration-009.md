# Kết nối Kafka hoặc RabbitMQ từ dịch vụ Java

## 1. Bối cảnh và mục tiêu

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, ứng dụng được triển khai trên Alibaba Cloud cùng các thành phần mạng VPC, ECS/ACK, cơ sở dữ liệu, IAM/RAM và hệ thống quan sát. Chương **Tích hợp dịch vụ trong Java** hướng dẫn kết nối ứng dụng với các dịch vụ hạ tầng thực tế. Bài này tập trung vào **ApsaraMQ for Kafka** và **ApsaraMQ for RabbitMQ** từ Java, đặc biệt qua **Spring Boot**.

Giả sử dịch vụ `Order Service` lưu một đơn hàng vào RDS hoặc PolarDB rồi phát sự kiện `OrderCreated`. Dịch vụ `Notification Service` nhận sự kiện và gửi thông báo; một tác vụ khác có thể cập nhật báo cáo. Hàng đợi thông điệp giúp các dịch vụ xử lý bất đồng bộ, nhưng cần lựa chọn broker, cấu hình kết nối và xử lý trùng lặp đúng cách.

Sau bài học, người học có thể:

- Chọn Kafka hay RabbitMQ theo cách phát/nhận thông điệp và yêu cầu nghiệp vụ.
- Chuẩn bị endpoint, VPC, quyền, topic/consumer group hoặc vhost/exchange/queue/binding.
- Kết nối Spring Boot với ApsaraMQ bằng thư viện Kafka hoặc Spring AMQP.
- Viết producer/consumer, xác nhận gửi và xử lý, phân biệt Kafka offset với RabbitMQ acknowledgment.
- Thiết kế retry, dead-letter, idempotency, timeout và khôi phục sau sự cố mạng.
- Kiểm tra bảo mật, độ trễ, backlog, lưu trữ và chi phí trước khi vận hành.

Ví dụ dùng **Spring Boot 3.x** với các starter tương ứng. Nếu dự án dùng Boot 2.x hoặc phiên bản khác, đối chiếu API và thuộc tính cấu hình với BOM đang dùng; một số phương thức bất đồng bộ có kiểu trả về khác nhau giữa các phiên bản.

## 2. Chọn Kafka hay RabbitMQ

Hai dịch vụ đều truyền thông điệp nhưng có mô hình lưu trữ và phân phối khác nhau:

| Khía cạnh | ApsaraMQ for Kafka | ApsaraMQ for RabbitMQ |
| --- | --- | --- |
| Mô hình | Log sự kiện phân vùng theo `topic`; consumer đọc từ `offset`. | Message được gửi đến `exchange`, định tuyến qua `binding` vào `queue`. |
| Phân phối | Các consumer group độc lập có thể cùng đọc một topic; thành viên trong cùng group chia partition. | Một queue phân phối message cho các consumer; muốn fan-out, bind nhiều queue đến exchange. |
| Tiến độ xử lý | Theo offset của consumer group; một record có thể đọc lại trong thời gian retention. | Theo `ack/nack` trên delivery; sau ack thông điệp được coi là đã xử lý khỏi queue. |
| Thứ tự | Bảo toàn thứ tự **trong một partition**, không bảo toàn tổng thể toàn topic. | Thứ tự nhận chịu ảnh hưởng bởi số consumer, prefetch, requeue và mức song song. |
| Kịch bản phù hợp | Event streaming, analytics, CDC, phát lại dữ liệu, nhiều consumer group. | Job/command bất đồng bộ, work queue, routing linh hoạt qua exchange, retry/DLX. |
| Tái xử lý | Replay offset khi record còn trong retention; cần kiểm soát side effect. | Cần retry/DLQ hoặc chủ động lưu lại message; thông điệp đã ack không tự phát lại từ queue. |
| Thư viện Java | `org.apache.kafka:kafka-clients`, `spring-kafka`. | `com.rabbitmq:amqp-client`, `spring-boot-starter-amqp`/Spring AMQP. |

Không lựa chọn chỉ vì cần “gửi message”: một event cần nhiều nhóm xử lý độc lập và khả năng replay thường hợp với Kafka; một công việc cần phân phối vào queue có route theo routing key thường hợp với RabbitMQ. Cả hai đều đòi hỏi idempotency và giám sát; lựa chọn cuối còn phụ thuộc giới hạn, edition và giá của instance.

```mermaid
flowchart TB
    A["Order Service<br/>Java/Spring Boot"] -->|"OrderCreated"| K["Kafka topic: orders.events"]
    K --> G1["Consumer group: notifications"]
    K --> G2["Consumer group: analytics"]
    A -->|"Job gửi email"| X["RabbitMQ exchange: jobs.exchange"]
    X -->|"routing key: email.send"| Q["Queue: email.jobs"]
    Q --> C1["Email Worker A"]
    Q --> C2["Email Worker B"]
```

Hai sơ đồ là hai lựa chọn tích hợp, không yêu cầu cùng một hệ thống phải triển khai cả hai. Nếu dùng song song, cần một hợp đồng dữ liệu và quy tắc tránh phát trùng rõ ràng.

## 3. Chuẩn bị mạng, tài nguyên và thông tin xác thực

Trước khi chạy Java:

1. Tạo instance ApsaraMQ ở **region** thích hợp, chọn edition và VPC/vSwitch theo kiến trúc của ECS/ACK. Ưu tiên endpoint **nội bộ VPC**; từ mạng khác cần route/peering/CEN/VPN tương ứng, không mặc nhiên truy cập được private hostname.
2. Thiết lập security group, ACL/whitelist IP nguồn và outbound rule cho đúng port. Kiểm tra DNS từ **pod/host chạy ứng dụng**. Không mở quyền rộng như `0.0.0.0/0` để khắc phục nhanh lỗi kết nối.
3. Tạo resources trước khi chạy consumer: **Kafka:** topic và consumer group, SASL user/ACL nếu bật; **RabbitMQ:** vhost, exchange, queue, binding và username/password kết nối.
4. Lưu thông tin nhạy cảm bằng Secrets Manager hoặc giải pháp secret của nền tảng; inject vào runtime qua secret mount/biến môi trường có kiểm soát. Không commit username/password, JAAS config hay URL chứa credential vào repository.
5. Chọn endpoint hỗ trợ **mã hóa TLS** khi chính sách yêu cầu; xác minh chứng chỉ máy chủ và hostname thay vì bỏ qua validation.

### 3.1. Kafka: endpoint và protocol phải đi thành cặp

Theo tài liệu ApsaraMQ for Kafka, các endpoint thường gặp:

| Kiểu endpoint | Mạng | Port điển hình | `security.protocol` | Đặc điểm |
| --- | --- | --- | --- | --- |
| Default | VPC | `9092` | `PLAINTEXT` | Không mã hóa, không SASL authentication. |
| SASL | VPC | `9094` | `SASL_PLAINTEXT` | Có SASL authentication, nhưng payload đi qua kết nối không mã hóa. |
| SSL (Internet) | Internet | `9093` | `SASL_SSL` | SASL và TLS; phải kiểm soát IP, tài khoản và chứng chỉ. |
| SSL (VPC) | VPC | `9095` | `SASL_SSL` | TLS và SASL nội bộ; tính khả dụng tùy edition, ACL và cấu hình instance. |

**Lấy `bootstrap.servers` chính xác từ trang instance, bao gồm `host:port`**, thay vì tự suy port từ bảng. Endpoint hiển thị còn phụ thuộc VPC, edition và ACL. Dùng hostname có trong console để thích ứng thay đổi broker sau bảo trì.

Kafka client dùng `bootstrap.servers` để lấy **metadata broker**; sau đó nó kết nối tới các broker được quảng bá trong metadata, không chỉ host bootstrap ban đầu. Vì vậy mở TCP tới một endpoint thành công vẫn có thể thất bại khi DNS/route đến các broker còn lại không thông. Đối chiếu cả endpoint được quảng bá, firewall và mạng container.

Với SASL, chọn mechanism tương ứng tài khoản được cấu hình: `PLAIN` hoặc `SCRAM-SHA-256` ở những edition hỗ trợ; một số edition/serverless có khác biệt mechanism nên cần xem chính xác tài khoản SASL trong console. Bật ACL và cấp quyền tối thiểu cho topic và consumer group, không dùng tài khoản mặc định toàn quyền trong mọi ứng dụng.

### 3.2. RabbitMQ: endpoint AMQP, vhost và credential riêng

ApsaraMQ for RabbitMQ hỗ trợ **AMQP 0-9-1** và tương thích client Java RabbitMQ phổ biến. Hai port thường gặp:

- `5672`: kết nối AMQP không TLS.
- `5671`: AMQP qua TLS, khi tính năng mã hóa đường truyền được hỗ trợ/bật trên instance. Khả năng TLS phụ thuộc edition.

Lấy **VPC endpoint** hoặc public endpoint từ console; nhập **vhost** đúng tên đã tạo. Khác với Kafka SASL, ApsaraMQ for RabbitMQ với tài khoản RAM thông thường yêu cầu tạo **static AMQP username/password** tại trang **Users and Permissions** từ AccessKey tương ứng. **Không dùng trực tiếp AccessKey ID và AccessKey Secret làm username/password kết nối AMQP**; cách đó có thể bị từ chối xác thực. Đối với tình huống liên tài khoản dùng RAM role, nhà cung cấp có thư viện xác thực riêng.

**Lưu ý với Serverless:** theo hướng dẫn hiện hành, thông tin static username/password tạo từ AccessKey có thể có thời hạn ngắn (ví dụ shared 5 phút, dedicated 30 phút); cần chọn đúng phương thức xác thực và cơ chế cấp mới trước khi hết hạn. Không coi thông tin static đã tạo một lần là vô thời hạn cho mọi edition. Với instance không phải Serverless, quy tắc hết hạn có thể khác.

Tài nguyên RabbitMQ nên được tạo/kiểm tra theo thứ tự:

```text
Instance
└── Vhost: orders-vhost
    ├── Exchange: jobs.exchange (type=direct)
    ├── Queue: email.jobs (durable)
    ├── Binding: jobs.exchange --[email.send]--> email.jobs
    └── (khuyến nghị) DLX + dead-letter queue cho message lỗi
```

Đặc biệt, nếu Spring AMQP dùng `spring.rabbitmq.cache.connection.mode=connection` theo khuyến nghị tối ưu phân phối kết nối của Alibaba Cloud, cơ chế **RabbitAdmin auto-declaration** không tự tạo exchange/queue/binding như trong một số demo. Hãy tạo topology trước trong console/IaC hoặc có bước khai báo chủ động được kiểm chứng; ví dụ bài này dùng tài nguyên đã tạo sẵn.

## 4. Kết nối Kafka bằng Spring Kafka

### 4.1. Dependency

Với ứng dụng Spring Boot có dependency management:

```xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

Spring Kafka tự sử dụng Apache Kafka Java Client bên dưới. Không cần thêm một phiên bản `kafka-clients` khác nếu BOM của Spring Boot đã chọn phiên bản tương thích; chỉ override khi kiểm chứng rõ nhu cầu.

### 4.2. Cấu hình `application.yml` cho endpoint `SASL_SSL`

Đây là ví dụ Spring Boot **cho endpoint SSL** ở port được console cung cấp (9093 public hoặc 9095 VPC, nếu hỗ trợ):

```yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: ${KAFKA_SASL_MECHANISM:PLAIN}
      sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
      ssl.endpoint.identification.algorithm: https
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 120000
    consumer:
      group-id: orders-notification
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      ack-mode: manual_immediate
```

Các giá trị môi trường:

- `KAFKA_BOOTSTRAP_SERVERS`: chuỗi `hostname:port` lấy từ console, có thể gồm nhiều broker nếu dịch vụ cung cấp.
- `KAFKA_SASL_MECHANISM`: `PLAIN` hoặc `SCRAM-SHA-256` đúng với user/edition.
- `KAFKA_SASL_JAAS_CONFIG`: chuỗi JAAS đúng module xác thực, được **cấp qua secret**, ví dụ mẫu với user giả:

```properties
org.apache.kafka.common.security.plain.PlainLoginModule required username="demo-user" password="demo-password";
```

Nếu dùng SCRAM-SHA-256, đổi module thành `org.apache.kafka.common.security.scram.ScramLoginModule` cùng cơ chế được server hỗ trợ. **Không in biến JAAS này** khi khởi động hoặc trong log cấu hình. Nếu CA của dịch vụ chưa có trong JVM truststore, triển khai truststore tin cậy và khai báo các thuộc tính `ssl.truststore.location` / `ssl.truststore.password` từ secret/cấu hình an toàn; không đặt `ssl.endpoint.identification.algorithm` rỗng để bỏ xác minh hostname.

Trong lab thuần VPC dùng **default endpoint** không xác thực, cấu hình `security.protocol: PLAINTEXT` và **bỏ hoàn toàn** `sasl.*`, TLS settings của mẫu trên. Với SASL endpoint không mã hóa, dùng `SASL_PLAINTEXT` và đúng cơ chế SASL; cấu hình TLS phải khớp endpoint. Các mẫu bảo mật này là **những lựa chọn khác nhau**, không trộn vào một file cấu hình.

Lưu ý `auto-offset-reset: earliest` chỉ có tác dụng khi consumer group chưa có committed offset (hoặc offset hiện tại đã không còn hợp lệ theo cơ chế của Kafka); nó không làm group đang chạy tự đọc lại toàn bộ dữ liệu cũ.

### 4.3. Producer: gửi bất đồng bộ và theo dõi kết quả

Giả sử topic `orders.events` đã tồn tại. Spring Kafka 3.x cung cấp `KafkaTemplate.send(...)` trả về `CompletableFuture<SendResult<...>>`:

```java
import java.util.concurrent.CompletableFuture;

import org.apache.kafka.clients.producer.RecordMetadata;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

@Service
public class KafkaOrderPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(KafkaOrderPublisher.class);
    private final KafkaTemplate<String, String> kafka;

    public KafkaOrderPublisher(KafkaTemplate<String, String> kafka) {
        this.kafka = kafka;
    }

    public CompletableFuture<SendResult<String, String>> publish(
            String orderId, String jsonEvent) {
        return kafka.send("orders.events", orderId, jsonEvent)
                .whenComplete((result, failure) -> {
                    if (failure != null) {
                        log.warn("kafka publish failed; topic=orders.events orderId={}",
                                orderId);
                        return;
                    }
                    RecordMetadata meta = result.getRecordMetadata();
                    log.info("kafka sent topic={} partition={} offset={}",
                            meta.topic(), meta.partition(), meta.offset());
                });
    }
}
```

Trong ví dụ, `orderId` là **message key** nhằm định tuyến cùng một đơn vào cùng partition trong phạm vi cấu hình phân vùng ổn định. Chỉ log `orderId` nếu chính sách dữ liệu cho phép; log metadata (topic/partition/offset) thường an toàn hơn log JSON payload.

**Kết quả gửi là bất đồng bộ.** Việc gọi `send()` thành công chưa đủ để tuyên bố message đã được broker xác nhận; cần quan sát `future` và luồng xử lý thất bại. `acks=all` tăng độ bền so với `acks=0`, nhưng vẫn phụ thuộc cấu hình replica/ISR của broker. `enable.idempotence=true` ngăn một số trường hợp producer retry tạo bản ghi trùng trong cùng producer session; **không** giải quyết trường hợp ứng dụng gửi lại một event nghiệp vụ sau crash.

### 4.4. Consumer: xử lý xong mới commit offset

Với `enable-auto-commit=false` và `ack-mode=manual_immediate`, listener chỉ xác nhận offset khi đã xử lý thành công:

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class KafkaOrderConsumer {
    private final OrderEventHandler handler;

    public KafkaOrderConsumer(OrderEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "orders.events")
    public void receive(ConsumerRecord<String, String> record,
                        Acknowledgment acknowledgment) {
        // Handler cần tự xác thực schema và xử lý idempotent;
        // nếu ghi DB, phương thức @Transactional trong bean riêng
        // phải hoàn tất/commit trước khi acknowledge.
        handler.handle(record.value());
        acknowledgment.acknowledge();
    }
}
```

`OrderEventHandler` là service nghiệp vụ do ứng dụng tự triển khai, ví dụ kiểm tra `eventId` đã xử lý trong database trước khi tạo thông báo. Nếu `handler.handle()` ném exception, offset chưa được ack; Spring Kafka error handler quyết định retry/seek hoặc chuyển DLT tùy cấu hình. Phải **cấu hình error handler và DLT có giới hạn** trong môi trường thật, tránh một poison message chặn partition mãi mãi.

Một transaction DB thành công sau đó ack offset thất bại vẫn có thể khiến event được nhận lại. Vì vậy thao tác ghi DB cần **unique key/idempotency table**; Kafka offset commit không gộp nguyên tử với transaction của RDS/PolarDB theo mặc định.

## 5. Kết nối RabbitMQ bằng Spring AMQP

### 5.1. Dependency

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Starter dùng `RabbitTemplate` để gửi và `@RabbitListener` để nhận. Spring Boot quản lý connection factory, cache và listener container.

### 5.2. Cấu hình `application.yml` cho AMQP/TLS

Mẫu dưới áp dụng khi instance **hỗ trợ TLS** và đã cung cấp endpoint/port tương ứng:

```yaml
spring:
  rabbitmq:
    host: ${RABBIT_HOST}
    port: ${RABBIT_PORT:5671}
    username: ${RABBIT_USERNAME}
    password: ${RABBIT_PASSWORD}
    virtual-host: ${RABBIT_VHOST}
    connection-timeout: 10000
    requested-heartbeat: 30
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
    cache:
      connection:
        mode: connection
        size: 8
      channel:
        size: 2
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

Ý nghĩa:

- `RABBIT_HOST` chỉ chứa hostname endpoint, **không** chứa `amqp://`; port `5671` dùng với TLS, `5672` không TLS. Chọn theo endpoint hiện có trong console.
- `RABBIT_USERNAME` và `RABBIT_PASSWORD` là cặp **static AMQP credentials** đã tạo trong ApsaraMQ, **không phải** AccessKey gốc.
- `RABBIT_VHOST` là vhost đã tạo; đúng quyền và path mới có thể truy cập queue.
- `publisher-confirm-type=correlated` nhận xác nhận từ broker; `publisher-returns=true` cùng `mandatory=true` giúp phát hiện trường hợp không định tuyến được vào queue.
- `acknowledge-mode=manual` đòi hỏi listener `basicAck/basicNack` có chủ đích.
- `prefetch=20` giới hạn lượng message giao chưa ack mỗi consumer, điều chỉnh theo thời gian xử lý; một số cấu hình ApsaraMQ áp mức giới hạn prefetch phía server.
- `cache.connection.mode=connection` giúp phân tán kết nối qua nhiều node của ApsaraMQ; trong chế độ này topology **phải được tạo trước** và `dynamic: false` vô hiệu RabbitAdmin auto-declare. Số kết nối/cache/concurrency ở trên chỉ là mức thử nghiệm; đo trước khi thay đổi cho production.

Trong môi trường TLS yêu cầu custom CA, cấu hình truststore phù hợp với Spring AMQP/Java trust manager; không tắt xác minh CA/hostname khi gặp lỗi handshake. Nếu edition không hỗ trợ TLS, chỉ dùng `5672` trên mạng VPC được phân quyền chặt và có đánh giá rủi ro phù hợp.

### 5.3. Producer: gửi tới exchange với routing key

Giả sử tài nguyên `jobs.exchange` (direct) và binding `email.send → email.jobs` đã được tạo. Ví dụ gửi chuỗi JSON, message ID và yêu cầu broker xác nhận:

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RabbitEmailPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RabbitEmailPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CorrelationData enqueue(String eventId, String jsonEvent) {
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                "jobs.exchange", "email.send", jsonEvent,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    return message;
                },
                correlation
        );
        return correlation;
    }
}
```

Người gọi có thể theo dõi `correlation.getFuture()` (với Spring AMQP tương ứng) để biết publisher confirm **ack/nack**; đồng thời cấu hình `ReturnsCallback` để xử lý message **unroutable**. **Broker confirm không đồng nghĩa consumer đã xử lý xong.** Một message persistent còn cần queue durable và chính sách lưu trữ tương ứng; không nên hiểu flag `PERSISTENT` như bảo đảm bất khả mất dữ liệu trong mọi sự cố.

### 5.4. Consumer: ack sau xử lý và dead-letter khi lỗi

Ví dụ listener dưới đây dùng manual ack; `EmailJobHandler` là service nghiệp vụ tự triển khai và phải chống xử lý trùng. Trước khi dùng `basicNack(..., false)`, queue **phải có dead-letter exchange (DLX)** và routing phù hợp để tránh mất message:

```java
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import com.rabbitmq.client.Channel;

@Component
public class RabbitEmailConsumer {
    private final EmailJobHandler handler;

    public RabbitEmailConsumer(EmailJobHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "email.jobs")
    public void receive(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            handler.handle(message.getBody());
        } catch (RuntimeException processingFailure) {
            // Chuyển sang DLX nếu queue đã được cấu hình DLX.
            // Hệ thống thật cần phân biệt transient/permanent failure.
            channel.basicNack(tag, false, false);
            return;
        }
        // Chỉ ack sau khi side effect đã hoàn tất.
        channel.basicAck(tag, false);
    }
}
```

Trong sản phẩm thật, không mặc định “mọi lỗi là permanent”. Nên kết hợp retry **có giới hạn**, exponential backoff và DLX/DLQ; lỗi tạm thời như HTTP 503 có thể thử lại, còn schema sai/cấu trúc không hợp lệ nên đưa đến nơi kiểm tra. `basicNack(tag, false, true)` requeue ngay có thể tạo vòng lặp nóng; nếu `false` mà không có DLX tương ứng, message có thể bị loại bỏ. Với ApsaraMQ, cơ chế retry và giới hạn lần thử còn phụ thuộc tính năng của dịch vụ/edition; xem tài liệu hiện hành của instance.

## 6. Ack, offset, retry và dead-letter: khác nhau thế nào?

```mermaid
flowchart LR
    P["Producer"] --> B["Broker"]
    B --> C["Consumer"]
    C --> D{"Xử lý thành công?"}
    D -->|Có| A["Kafka: commit offset<br/>RabbitMQ: basicAck"]
    D -->|Không| R["Retry có giới hạn<br/>Backoff / lỗi tạm"]
    R -->|Lỗi kéo dài| DL["Kafka: DLT topic<br/>RabbitMQ: DLX/DLQ"]
    R -->|Thử lại| C
```

| Tình huống | Kafka | RabbitMQ |
| --- | --- | --- |
| Producer gửi thất bại | Future/callback từ client báo lỗi; quản lý retry và idempotency của producer. | Publisher confirm nack hoặc lỗi kết nối; returns xác định unroutable khi mandatory. |
| Consumer thành công | Commit/ack offset theo group sau xử lý. | `basicAck(deliveryTag, false)`. |
| Consumer lỗi tạm thời | `DefaultErrorHandler` với `BackOff`; cần chính sách giới hạn lần thử. | Nack/requeue hoặc Spring retry với khoảng nghỉ phù hợp. |
| Consumer lỗi không phục hồi | `DeadLetterPublishingRecoverer` tới DLT, bảo đảm DLT được tạo và có quyền publish. | `basicNack(..., false)` / reject cùng DLX đã cấu hình. |
| Trùng lặp | Có thể xảy ra khi replay, retry, crash trước khi commit offset. | Có thể xảy ra khi mất connection trước ack, redelivery hoặc retry. |
| Thứ tự xử lý | Trong từng partition nếu tuần tự; DLT/retry có thể ảnh hưởng thứ tự. | Nhiều consumer/prefetch/requeue có thể làm thứ tự thực tế thay đổi. |

**Không mặc định exactly-once end-to-end.** Kafka transactions/exactly-once processing hỗ trợ một số luồng Kafka-to-Kafka đúng điều kiện, nhưng không tự bảo đảm transaction với MySQL/PostgreSQL hoặc API bên ngoài; RabbitMQ acknowledgment cũng không tạo transaction phân tán với database.

### 6.1. Chống trùng lặp bằng event ID

Một event JSON nên có ít nhất:

```json
{
  "eventId": "2db34009-196a-44f2-80d3-705a77990ef8",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "order-1042",
  "occurredAt": "2026-11-29T07:00:00Z",
  "data": {
    "orderId": "order-1042"
  }
}
```

Ở consumer, dùng `eventId` như khóa unique trong bảng `processed_events`, cập nhật nghiệp vụ và ghi dấu đã xử lý **trong cùng database transaction**. Nếu insert gặp unique constraint do event đã xử lý, coi là duplicate hợp lệ và ack tương ứng. Không chỉ kiểm tra `SELECT` rồi ghi độc lập vì hai consumer có thể cùng vượt qua kiểm tra khi chạy đồng thời.

### 6.2. Phát sự kiện cùng lúc ghi cơ sở dữ liệu: transactional outbox

Giả sử xử lý HTTP cần lưu order vào RDS rồi gửi message. Nếu commit DB xong nhưng tiến trình chết trước khi publish, event sẽ bị mất. Nếu publish trước nhưng DB rollback, consumer lại thấy sự kiện cho đơn chưa tồn tại.

Mẫu **transactional outbox** giải quyết khoảng trống này:

1. Trong **cùng một transaction DB**, ghi `orders` và thêm dòng `outbox_events` với `eventId`, payload đã phiên bản hóa, trạng thái `NEW`.
2. Một relay/job đọc outbox, gửi tới Kafka/RabbitMQ và chờ broker xác nhận, rồi cập nhật trạng thái đã gửi.
3. Nếu relay chết sau khi broker nhận nhưng trước khi cập nhật outbox, message có thể bị gửi lại. Consumer phải idempotent theo `eventId`.
4. Đặt retry, backoff, cảnh báo backlog và dọn dữ liệu outbox đã xử lý theo thời gian lưu giữ.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as RDS/PolarDB
    participant Relay as Outbox relay
    participant MQ as ApsaraMQ
    participant Worker as Consumer
    API->>DB: Transaction: lưu order + outbox event
    DB-->>API: Commit thành công
    Relay->>DB: Đọc event chưa gửi
    Relay->>MQ: Publish eventId
    MQ-->>Relay: Broker confirm
    Relay->>DB: Đánh dấu đã gửi
    MQ->>Worker: Phát event (có thể trùng)
    Worker->>Worker: Dedupe + side effect
    Worker-->>MQ: Offset commit / ack
```

Không đưa mật khẩu, số thẻ, token hoặc thông tin cá nhân không cần thiết vào event; broker có cơ chế lưu trữ, replay, DLQ và người vận hành có thể có quyền đọc các payload này.

## 7. Kết nối bền vững, tối ưu tài nguyên và bảo mật

### 7.1. Vòng đời client và timeout

- **Kafka:** tái sử dụng `KafkaProducer`/`KafkaTemplate` theo vòng đời ứng dụng; không tạo producer mới mỗi HTTP request. Dùng consumer group với số partition và số consumer phù hợp; tăng consumer vượt partition không tăng số partition được xử lý song song trong cùng group.
- **RabbitMQ:** kết nối TCP là tài nguyên tương đối tốn kém, nên tái sử dụng; channel nhẹ hơn nhưng **không an toàn khi chia sẻ tự do giữa các thread**. Spring AMQP container/cache quản lý giúp; tách producer và consumer connection khi tải lớn để tránh publisher flow control ảnh hưởng ack từ consumer.
- **Timeout:** Kafka có `request.timeout.ms`, `delivery.timeout.ms`, metadata timeout; RabbitMQ có connection/handshake timeout, heartbeat. Không để request HTTP chờ không giới hạn vì broker bị nghẽn.
- **Backpressure:** giới hạn concurrency/prefetch, tốc độ produce và khả năng xử lý của worker. Theo dõi consumer lag (Kafka) hoặc ready/unacked messages (RabbitMQ); tăng worker chỉ khi database hoặc downstream còn sức chứa.
- **Failover:** DNS/endpoint có thể thay đổi; client cần reconnect theo chính sách. Retry gửi có thể sinh duplicate, vì vậy key/eventId phải độc lập với lần thử gửi.

### 7.2. Quy tắc bảo mật

- Dùng VPC endpoint và firewall/whitelist tối thiểu. Với Kafka TLS dùng `SASL_SSL`, RabbitMQ TLS dùng AMQPS/port `5671` khi instance hỗ trợ.
- Lấy SASL credentials, static AMQP credentials từ nơi quản lý secret; nếu dùng RAM role cần theo đúng cơ chế SDK được nhà cung cấp hỗ trợ. Không gán trực tiếp AccessKey vào biến AMQP username/password.
- Cấp quyền publish/consume theo đúng topic, group, vhost/queue; môi trường dev/test/prod dùng tài khoản và tài nguyên tách biệt.
- Tránh log `sasl.jaas.config`, password, payload gốc, header chứa token và đường dẫn đến secret. Cần log các trường có thể đối chiếu như `correlationId`, `eventId` (nếu cho phép), topic/partition/offset hoặc exchange/queue và loại lỗi đã chuẩn hóa.
- Xác minh CA/hostname. Không vô hiệu hóa TLS verification để sửa nhanh lỗi kết nối; kiểm tra certificate, truststore và đồng bộ thời gian.
- Đặt giới hạn message size, kiểm soát schema/version và payload không đáng tin cậy ở consumer; deserialization không an toàn có thể mở thêm bề mặt tấn công.

## 8. Giám sát và xử lý sự cố

| Dấu hiệu | Hướng kiểm tra với Kafka | Hướng kiểm tra với RabbitMQ |
| --- | --- | --- |
| Timeout khi kết nối | `bootstrap.servers`, DNS, VPC, whitelist, advertised broker endpoints, port/protocol. | Endpoint, port `5671/5672`, vhost, whitelist, TLS và heartbeat. |
| Lỗi authentication | `SaslAuthenticationException`, mechanism, SASL user/password, JAAS, ACL. | Static AMQP credentials, thời hạn của Serverless, vhost và quyền tài khoản. |
| Gửi message nhưng không nhận | Topic/group/partition assignment, offset, producer callback, lag, retention. | Exchange, routing key, binding, queue, publisher confirm và return. |
| Consumer bị lặp message | Offset commit, ack sau DB commit, replay, retry handler; dedupe event ID. | Redelivery do nack/mất ack, retry/DLX; dedupe event ID. |
| Hàng đợi tăng | Consumer lag, throughput, partition skew, processing latency. | Queue ready/unacked, prefetch, worker quá ít hoặc downstream chậm. |
| Gửi chậm/timeout | `acks`, broker throttle/quota, batch, network, replication, message size. | Channel/connection reuse, broker flow control, confirms, quota/TPS. |
| SSL handshake thất bại | CA/truststore, hostname, `SASL_SSL` và đúng SSL endpoint. | TLS feature/edition, cổng `5671`, truststore, chứng chỉ và hostname. |

### Logging và metric tối thiểu

Nên thu thập:

- **Producer:** số message gửi, lỗi, độ trễ xác nhận broker, số lần retry; log metadata không kèm bí mật hoặc payload.
- **Kafka consumer:** lag theo consumer group/topic/partition, số record xử lý/giây, lỗi deserialization, retry, DLT và thời gian xử lý.
- **RabbitMQ:** ready/unacked/total queue depth, connection/channel, consumer count, nack/redelivery, DLQ size, publisher returns/confirms.
- **Nghiệp vụ:** tỷ lệ eventId trùng, tuổi sự kiện từ `occurredAt` đến xử lý thành công, độ trễ end-to-end và số outbox chưa phát.

Phân biệt **message broker đã nhận** với **nghiệp vụ đã hoàn tất**. Log xác nhận publish không thể thay thế trace và đo kết quả ở consumer. Không đưa `eventId`, offset hoặc ID đơn hàng có cardinality cao vào nhãn Prometheus metric; dùng các trường đó trong log/tracing kiểm soát quyền.

## 9. Thực hành theo hai lựa chọn

### Bài A — Kafka: publish và consume

1. Tạo ApsaraMQ for Kafka, topic `orders.events`, group `orders-notification`, SASL user có quyền phù hợp. Lấy endpoint SSL VPC nếu edition hỗ trợ; nếu lab dùng default endpoint trong VPC, đổi protocol tương ứng.
2. Từ ECS/ACK, kiểm tra DNS và port. Chạy Spring Boot với `spring-kafka`, nạp biến môi trường từ secret.
3. Gửi hai JSON `OrderCreated` khác `eventId`, cùng `aggregateId`. Quan sát producer callback có topic/partition/offset.
4. Xác minh consumer nhận được event, xử lý và ack offset. Gửi lại cùng `eventId`; hệ thống xử lý idempotent và không tạo thêm tác động nghiệp vụ.
5. Giả lập lỗi trong handler trước ack. Quan sát retry theo error handler đã cấu hình và chuyển DLT sau số lần thử giới hạn.
6. Ghi nhận lag và độ trễ trước/sau tăng số consumer; lý giải giới hạn theo partition.

### Bài B — RabbitMQ: route, ack và DLX

1. Tạo ApsaraMQ for RabbitMQ, vhost `orders-vhost`, direct exchange `jobs.exchange`, durable queue `email.jobs`, binding key `email.send` và DLX/DLQ.
2. Tạo username/password AMQP tại **Users and Permissions**, kiểm tra hạn dùng với edition của bạn; dùng endpoint và port TLS được hỗ trợ.
3. Khởi động Spring Boot với `spring-boot-starter-amqp`; tạo topology trước, do ví dụ cấu hình `cache.connection.mode=connection` và `dynamic=false`.
4. Gửi message với key `email.send`, xác nhận producer confirm và listener chạy; gửi với routing key không có binding để quan sát callback returns khi mandatory bật.
5. Giả lập một message lỗi, quan sát `basicNack(..., false)` đưa sang DLX/DLQ; kiểm tra nguyên nhân và thử reprocess có kiểm soát.
6. Gửi lại cùng `eventId`, xác minh side effect chỉ thực hiện một lần.

### Bài C — Kiểm tra khôi phục

Trong **môi trường test**, chặn TCP ngắn hạn hoặc thay endpoint thành giá trị sai rồi khôi phục. Phân loại lỗi mạng và lỗi xác thực; đo thời gian reconnect, số message chưa xử lý và duplicate sau khi ổn định. Không thử làm gián đoạn instance sản xuất hay dùng credential thật trong log/chụp màn hình.

### Tiêu chí nghiệm thu

- [ ] Dịch vụ Java kết nối đúng endpoint/port và VPC; cơ chế TLS/authentication khớp loại endpoint.
- [ ] Kafka: topic/group/ACL đã chuẩn bị, producer xác nhận bất đồng bộ, consumer commit sau xử lý.
- [ ] RabbitMQ: vhost/exchange/queue/binding sẵn sàng, producer confirm/return được quan sát, consumer ack/nack có kiểm soát.
- [ ] Message có `eventId` và `schemaVersion`; consumer idempotent với side effect.
- [ ] Retry có giới hạn, có DLT hoặc DLQ và cơ chế theo dõi message lỗi.
- [ ] Không log credentials, JAAS config và payload nhạy cảm; có metric lag/backlog, failure và latency.
- [ ] Đã tính đến replay/redelivery, failover, giới hạn instance và chi phí message/retention/egress.

## 10. Câu hỏi tự kiểm tra

1. Một event cần ba nhóm consumer độc lập và khả năng phát lại sau bảy ngày: Kafka hay RabbitMQ phù hợp hơn, và vì sao?
2. Vì sao `bootstrap.servers` Kafka kết nối được nhưng client vẫn báo timeout khi publish?
3. Điểm khác nhau giữa Kafka offset commit và RabbitMQ `basicAck` là gì?
4. Với RabbitMQ, broker xác nhận publish thành công nhưng không có queue nhận message: cần bật/tìm tín hiệu nào?
5. Vì sao retry nguyên một lệnh tạo đơn sau timeout có thể tạo duplicate ngay cả khi bật Kafka idempotent producer?
6. Khi một worker bị lỗi sau DB commit nhưng trước ack, cần đảm bảo điều gì để xử lý lại an toàn?
7. Chọn đúng port và `security.protocol` cho Kafka VPC SSL endpoint; đâu là rủi ro nếu chọn `SASL_PLAINTEXT`?
8. Vì sao không nên dùng AccessKey gốc trực tiếp làm AMQP username/password cho ApsaraMQ for RabbitMQ?
9. Khi chọn `cache.connection.mode=connection` ở RabbitMQ Spring AMQP, việc khai báo exchange/queue tự động có hạn chế nào?

## 11. Tài liệu tham khảo

Ưu tiên đối chiếu các thông số với **edition, loại endpoint và phiên bản SDK** đang dùng:

1. [Alibaba Cloud — ApsaraMQ for Kafka: View endpoints](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-endpoints) — endpoint cho VPC/Internet.
2. [Alibaba Cloud — ApsaraMQ for Kafka: Endpoints and protocols](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-among-endpoints) — port, `PLAINTEXT`, `SASL_PLAINTEXT`, `SASL_SSL` và mechanism.
3. [Alibaba Cloud — ApsaraMQ for Kafka: Java SDK demo](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/use-the-sdk-for-java-to-connect-to-the-default-endpoint-to-send-and-receive-messages) — cấu hình producer và consumer Java.
4. [Alibaba Cloud — ApsaraMQ for Kafka: Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters) — thiết lập độ bền và throughput.
5. [Alibaba Cloud — ApsaraMQ for RabbitMQ: SDKs and sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/supported-sdks) — AMQP 0-9-1 và SDK.
6. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Connecting with RAM users](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/open-source-rabbitmq-sdks-for-the-alibaba-cloud-account-or-ram-user-scenario) — endpoint, static credentials và lưu ý Serverless.
7. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Spring integration](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/best-practice-for-using-a-spring-boot-client) — Spring AMQP, connection cache và manual ack.
8. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange) — DLX/DLQ và `basicNack`.
9. [Alibaba Cloud — ApsaraMQ for RabbitMQ: Connections and channels](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/connection-and-channel) — lifecycle, concurrency và flow control.
10. [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/) — KafkaTemplate, listener, ack mode, error handler và DLT.
11. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/) — RabbitTemplate, publisher confirms và listener containers.
