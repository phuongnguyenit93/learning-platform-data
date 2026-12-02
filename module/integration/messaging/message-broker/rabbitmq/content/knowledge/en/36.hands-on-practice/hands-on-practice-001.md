# Xây dựng ứng dụng Java gửi nhận và quan sát đầy đủ vòng đời thông điệp

> **Chương:** Thực hành tổng hợp  
> **Phạm vi:** RabbitMQ 4.4, AMQP 0-9-1, RabbitMQ Java Client, Maven, Docker Compose, Management UI/HTTP API và tư duy tích hợp Java/Spring AMQP.  
> **Mục tiêu chính:** Tự tạo một ứng dụng Java **chạy được trong môi trường lab**, vừa xuất bản vừa tiêu thụ thông điệp; theo dõi từ lúc publisher gửi tới khi exchange định tuyến, queue lưu giữ, consumer nhận, ACK hoặc NACK, rồi quan sát DLQ và các trạng thái thất bại.

**Lưu ý an toàn:** Toàn bộ ví dụ chỉ dành cho Docker/lab chạy cục bộ với tài khoản minh họa. Không dùng password, cấu hình không TLS, `docker compose down -v`, purge/delete queue hoặc thao tác lấy message bằng Management UI trên broker production/shared. Các bảo đảm at-least-once, publisher confirm, quorum hay dead-letter phải được đánh giá theo cluster và queue type thật; lab **một node không phải hệ thống HA**.

## 1. Sản phẩm cuối cùng: chúng ta sẽ xây dựng gì?

Một ứng dụng Java có bốn lệnh:

- `setup`: Khai báo topic exchange, work queue, dead-letter exchange, dead-letter queue và bindings.
- `publish <mode> [eventId]`: Publish một event có ID và metadata, bật mandatory returns và publisher confirms.
- `worker`: Nhận thông điệp bằng manual acknowledgements, log các trạng thái, ACK khi thành công hoặc NACK không requeue khi gặp lỗi mô phỏng.
- `status`: Kiểm tra nhanh số message Ready và consumer count qua AMQP passive queue declare.

Các mode cần kiểm thử:

| Mode | Routing key | Worker làm gì? | Trạng thái mong đợi |
| --- | --- | --- | --- |
| `ok` | `orders.created` | Mô phỏng xử lý thành công | Consumer ACK, main queue giảm |
| `slow` | `orders.created` | Chờ 12 giây rồi xử lý thành công | Có thể quan sát Unacked trong lúc chờ, sau đó ACK |
| `fail` | `orders.created` | Mô phỏng lỗi nghiệp vụ vĩnh viễn | NACK `requeue=false`, broker dead-letter sang DLQ |
| `unroutable` | `orders.unknown` | Không có binding khớp | Broker `basic.return` nếu `mandatory=true`; publisher vẫn có thể nhận confirm ACK |
| `ok` với `eventId` trùng | `orders.created` | Mô phỏng nhận trùng với in-memory inbox | Log duplicate và ACK mà không áp lại side effect mô phỏng |

**Điểm cốt lõi:** Một lời gọi `basicPublish` trả về thành công **không đủ** chứng minh message đã tới queue. Publisher confirm báo broker đã xử lý publish, mandatory return báo trường hợp không route được, consumer ACK xác nhận lượt giao đã xử lý, còn **business success** cần đo ở ứng dụng/DB.

### 1.1. Sơ đồ kiến trúc

```mermaid
flowchart LR
    PUB["Java Publisher"] -->|"basic.publish mandatory + confirms"| EX{{"lab.orders.events (topic)"}}
    EX -->|"binding: orders.created"| WORK[("lab.orders.work (quorum)")]
    EX -. "unroutable: basic.return" .-> PUB
    WORK -->|"basic.deliver autoAck=false"| CON["Java Worker"]
    CON -->|"basic.ack after success"| WORK
    CON -->|"basic.nack requeue=false on fail"| WORK
    WORK -->|"dead letter"| DLX{{"lab.orders.dlx (direct)"}}
    DLX -->|"orders.failed"| DLQ[("lab.orders.failed (quorum)")]
    MGMT["Management UI / HTTP API"] -. "Ready, Unacked, ACK, DLQ" .-> WORK
    MGMT -. "Failed queue depth" .-> DLQ
```

Toàn bộ topology chạy trong **vhost `/` của một RabbitMQ node lab**. Quorum queue một node vẫn có semantics quorum queue nhưng **không có chịu lỗi node**; muốn đánh giá replicated quorum phải dựng cụm từ ba node trở lên trong một bài mở rộng riêng.

### 1.2. Các checkpoint quan sát

| Checkpoint | Nơi quan sát | Bằng chứng |
| --- | --- | --- |
| Publisher chuẩn bị event | Java stdout | `eventId`, `kind`, routing key, thời gian |
| Publish tới exchange | Java stdout / RabbitMQ exchange stats | Publish attempt và `messageId` |
| Exchange định tuyến | Bindings trong Management UI | `orders.created` khớp work queue |
| Message ở queue Ready | Management UI/API | `messages_ready` tăng khi worker chưa chạy |
| Worker nhận delivery | Java stdout / queue Deliver rate | Delivery tag, redelivered flag, event ID |
| Worker đang xử lý | Management UI/API | `messages_unacknowledged` có thể tăng |
| Worker ACK | Java stdout / ACK rate | Ready/Unacked giảm sau xử lý |
| Worker NACK | Java stdout / redelivery/DLX stats | Main queue giảm và DLQ tăng |
| Publish không route | Return callback + confirm | Có `basic.return`, dù confirm ACK |
| Consumer bị gián đoạn | Connection/queue state | Unacked chưa ACK được requeue, có thể redeliver |

## 2. Kiến thức tối thiểu cần nhớ trước khi viết mã

RabbitMQ là message broker. Producer gửi message **tới exchange**, exchange dùng bindings và routing key để quyết định **queue nào** nhận. Consumer subscribe queue và nhận deliveries qua một channel.

```mermaid
sequenceDiagram
    participant P as Publisher Java
    participant E as Exchange
    participant Q as Work queue
    participant C as Consumer Java
    participant DLX as Dead-letter exchange
    participant D as Dead-letter queue
    P->>E: basic.publish(order.created, messageId)
    E->>Q: Route theo binding
    Q-->>P: Publisher confirm ACK (qua broker)
    Q->>C: basic.deliver(tag, autoAck=false)
    alt Nghiệp vụ thành công
        C->>C: Commit business state
        C->>Q: basic.ack(tag, false)
    else Lỗi vĩnh viễn
        C->>Q: basic.nack(tag, false, false)
        Q->>DLX: Republish dead-letter
        DLX->>D: Route orders.failed
    end
```

**Các khái niệm dễ nhầm:**

| Thuật ngữ | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| `durable queue` | Khai báo queue được lưu qua broker restart | Message luôn an toàn nếu client chưa nhận confirm |
| `persistent message` | Message có delivery mode 2 | Đã được consumer xử lý |
| `publisher confirm ACK` | Broker xác nhận publish theo route/queue type | Message chắc chắn đã route nếu không kiểm tra mandatory return |
| `basic.return` | Message có mandatory và không route được tới queue nào | Broker đang NACK publish |
| `messages_ready` | Message đang chờ delivery | Tổng message chưa xử lý xong |
| `messages_unacknowledged` | Delivery đã giao, đang chờ consumer ACK | Consumer chắc chắn đang chạy CPU |
| `consumer basic.ack` | Consumer xác nhận một delivery | DB transaction tự động đã commit |
| `basic.nack(requeue=false)` | Không trả delivery về queue nguồn | DLQ chắc chắn nhận được khi DLX sai/thiếu |
| `redelivered=true` | Delivery có dấu hiệu đã được giao trước đó | Message ID duy nhất đã tạo business effect hai lần |

Một hệ thống sản xuất phải kết hợp publisher confirms, manual consumer ACK, idempotent business processing, retry có giới hạn và DLQ để đạt mức tin cậy cần thiết. **Exactly-once end-to-end không tự xuất hiện** khi dùng RabbitMQ.

## 3. Điều kiện môi trường và phiên bản đã cố định

Bài lab sử dụng các phiên bản minh họa đã xác minh trong hệ sinh thái hiện hành ngày **28/11/2026**:

| Thành phần | Phiên bản/dải | Mục đích |
| --- | --- | --- |
| Java | JDK 17 trở lên | Biên dịch và chạy mã |
| Apache Maven | Maven 3.9+ (hoặc tương thích Java 17) | Dependency/build |
| Docker Engine + Compose | Bản hỗ trợ `docker compose` | Chạy RabbitMQ trên máy cá nhân |
| RabbitMQ Server | `rabbitmq:4.4.1-management` | AMQP, Management UI và CLI trong container |
| RabbitMQ Java Client | `com.rabbitmq:amqp-client:5.38.0` | `Connection`, `Channel`, publish/consume/ACK |
| SLF4J Simple | `org.slf4j:slf4j-simple:2.0.17` | Hiển thị logging cho Java client |
| Browser/curl | Bất kỳ client HTTP phù hợp | Quan sát Management UI / HTTP API |

Phiên bản được **pin trong lab để tái hiện**, không phải khuyến nghị chọn bản mới nhất cho mọi production. Khi áp dụng ở doanh nghiệp, kiểm tra Java Client security updates, RabbitMQ/Erlang compatibility, plugin và Docker image digest theo chính sách thay đổi.

### 3.1. Cần biết gì khi môi trường khác đi?

- Nếu Docker chạy trên máy từ xa, `127.0.0.1` trong Compose là loopback **của máy chứa Docker**, không phải máy của bạn. Dùng SSH tunnel/VPN có kiểm soát thay vì phơi password lab ra Internet.
- Nếu RabbitMQ đã chạy sẵn trên máy, hai port `5672` và `15672` có thể bị chiếm; hãy thay **host port mapping** hoặc dừng đúng container lab.
- Nếu sử dụng Windows PowerShell, lệnh có `\` nối dòng trong phần Bash có thể cần viết thành một dòng; ví dụ Maven/Java bản thân không phụ thuộc Bash.
- Nếu môi trường chỉ cho phép CI với Podman/Kubernetes, vẫn có thể áp dụng mô hình AMQP, nhưng cần tự chuẩn bị endpoint/credentials riêng.
- Không chạy các bài lỗi giả lập trên cluster nội bộ chia sẻ.

## 4. Tạo cấu trúc dự án

Tạo **thư mục riêng** ở máy lab; trong nhiệm vụ biên soạn này, các đoạn sau là nội dung tài liệu, **không phải file dự án được tạo tự động**.

```text
rabbitmq-lifecycle-lab/
├── compose.yaml
├── pom.xml
└── src/
    └── main/
        └── java/
            └── edu/
                └── lab/
                    └── rabbitmq/
                        └── LifecycleLab.java
```

Ví dụ khởi tạo bằng Bash:

```bash
mkdir -p rabbitmq-lifecycle-lab/src/main/java/edu/lab/rabbitmq
cd rabbitmq-lifecycle-lab
```

Trên Windows PowerShell có thể dùng `New-Item -ItemType Directory -Force` rồi tạo các file trong IDE; không cần cài WSL để chạy Java/Docker Desktop.

## 5. Chạy RabbitMQ bằng Docker Compose

Tạo file `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-lifecycle-lab
    hostname: rabbitmq-lifecycle-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_lab_data:
```

**Vì sao chọn cấu hình này?**

- Port 5672 là AMQP không TLS **chỉ trong lab trên loopback**.
- Port 15672 là RabbitMQ Management UI/HTTP API; 15692 dành cho Prometheus plugin khi bật ở phần mở rộng.
- Tài khoản `lab/labpass` chỉ được dùng trong lab; **không đưa production credentials vào Docker Compose/Git**.
- Named volume giúp minh họa restart container mà không xóa queue/message store.
- Healthcheck `ping` xác nhận Erlang node có thể phản hồi kiểm tra, **không** chứng minh từng queue/consumer hay business SLO khỏe.

### 5.1. Khởi chạy và xác minh

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-lifecycle-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lifecycle-lab rabbitmqctl status
```

Mở Management UI tại `http://127.0.0.1:15672` và đăng nhập tài khoản lab. Tab **Queues and Streams**, **Exchanges** và **Connections** sẽ được dùng trong các bài sau.

Khi broker chưa `healthy`, xem:

```bash
docker compose logs --tail=120 rabbitmq
docker compose ps
```

Không tiếp tục triển khai topology khi container còn crash/restart liên tục.

### 5.2. Bảo đảm namespace và quyền

Lab dùng default vhost `/`. Trong RabbitMQ, **vhost không phải Kubernetes namespace** và không phải prefix của tên queue. User `lab` được Docker image tạo cho vhost đó. Khi chuyển sang môi trường khác, app cần được cấp `configure/write/read` tối thiểu hoặc để admin/operator quản lý topology riêng.

### 5.3. Điều kiện sạch trước mỗi lần tái hiện

Quorum queue type và các optional arguments gắn với queue lúc declare có thể không thay tại chỗ. Nếu đã tự sửa queue `lab.orders.work` trên lab, chạy `setup` lần nữa có thể bị `PRECONDITION_FAILED` do thuộc tính khác. Không xóa queue chung để “sửa” mà không hỏi owner; trong lab disposable, xem phần cleanup cuối bài.

## 6. Cấu hình Maven để đóng gói ứng dụng chạy bằng `java -jar`

Tạo `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>edu.lab.rabbitmq</groupId>
  <artifactId>rabbitmq-lifecycle-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.38.0</version>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>2.0.17</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.6.1</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals>
              <goal>shade</goal>
            </goals>
            <configuration>
              <transformers>
                <transformer implementation=
                    "org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>edu.lab.rabbitmq.LifecycleLab</mainClass>
                </transformer>
              </transformers>
            </configuration>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

`maven-shade-plugin` tạo executable JAR mang dependencies để có thể chạy bằng `java -jar`. Nếu tổ chức quản lý dependencies qua BOM/Maven Enforcer, dùng phiên bản được bảo mật và kiểm chứng trong môi trường đó.

**Lưu ý:** Cấu hình dùng release Java 17. RabbitMQ Java Client có thể hoạt động với JDK khác theo version, nhưng ví dụ dùng `switch` và API tiêu chuẩn Java 17 để thống nhất bài lab. Không cần Spring Boot cho bài cơ sở; phần cuối sẽ mô tả cách chuyển sang Spring AMQP.

## 7. Viết ứng dụng Java hoàn chỉnh

Tạo file `src/main/java/edu/lab/rabbitmq/LifecycleLab.java` với toàn bộ nội dung sau. Mục đích là có **một executable JAR** chạy nhiều lệnh trong nhiều terminal, không cần framework hoặc IDE đặc biệt.

```java
package edu.lab.rabbitmq;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class LifecycleLab {
    private static final String EVENTS_EXCHANGE = "lab.orders.events";
    private static final String WORK_QUEUE = "lab.orders.work";
    private static final String WORK_KEY = "orders.created";
    private static final String DLX_EXCHANGE = "lab.orders.dlx";
    private static final String FAILED_QUEUE = "lab.orders.failed";
    private static final String FAILED_KEY = "orders.failed";

    private LifecycleLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String command = args[0];
        ConnectionFactory factory = new ConnectionFactory();
        String uri = System.getenv().getOrDefault(
                "AMQP_URI", "amqp://lab:labpass@localhost:5672/%2F");
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        // Java client thuần; Spring AMQP có recovery riêng.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("lifecycle-lab-" + command);
             Channel channel = connection.createChannel()) {

            switch (command) {
                case "setup" -> setup(channel);
                case "publish" -> {
                    if (args.length < 2) {
                        usage();
                        return;
                    }
                    String eventId = args.length >= 3
                            ? args[2] : UUID.randomUUID().toString();
                    publish(channel, args[1], eventId);
                }
                case "worker" -> worker(channel);
                case "status" -> status(channel);
                default -> usage();
            }
        }
    }

    private static void setup(Channel channel) throws Exception {
        // Phần topology này thuộc mã lab. Trong production nên có
        // chủ sở hữu riêng: IaC/Topology Operator/admin.
        channel.exchangeDeclare(
                EVENTS_EXCHANGE, BuiltinExchangeType.TOPIC, true);
        channel.exchangeDeclare(
                DLX_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        Map<String, Object> workArgs = new HashMap<>();
        workArgs.put("x-queue-type", "quorum");
        workArgs.put("x-dead-letter-exchange", DLX_EXCHANGE);
        workArgs.put("x-dead-letter-routing-key", FAILED_KEY);

        channel.queueDeclare(
                WORK_QUEUE, true, false, false, workArgs);

        Map<String, Object> failedArgs = new HashMap<>();
        failedArgs.put("x-queue-type", "quorum");
        channel.queueDeclare(
                FAILED_QUEUE, true, false, false, failedArgs);

        channel.queueBind(WORK_QUEUE, EVENTS_EXCHANGE, WORK_KEY);
        channel.queueBind(FAILED_QUEUE, DLX_EXCHANGE, FAILED_KEY);

        log("TOPOLOGY_READY", "-",
                EVENTS_EXCHANGE + " -> " + WORK_QUEUE
                + "; " + DLX_EXCHANGE + " -> " + FAILED_QUEUE);
        log("TOPOLOGY_NOTE", "-",
                "quorum queues on one lab node have NO node-level HA");
    }

    private static void publish(
            Channel channel, String mode, String eventId)
            throws Exception {
        if (!Set.of("ok", "slow", "fail", "unroutable")
                .contains(mode)) {
            throw new IllegalArgumentException(
                    "mode must be ok|slow|fail|unroutable");
        }
        if (!eventId.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException(
                    "eventId may only contain letters, digits, ._-");
        }

        // Publisher confirm bật một lần trên mỗi channel.
        channel.confirmSelect();
        CountDownLatch returnLatch = new CountDownLatch(1);

        // Callback được dispatch bất đồng bộ. Mã lab publish đúng
        // một event cho mỗi channel/process, nên latch đủ dùng.
        channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey,
                 properties, body) -> {
                    log("BASIC_RETURN", properties.getMessageId(),
                            "replyCode=" + replyCode
                            + " replyText=" + replyText
                            + " routingKey=" + routingKey);
                    returnLatch.countDown();
                });

        String routingKey = "unroutable".equals(mode)
                ? "orders.unmatched" : WORK_KEY;

        String body = "{\"eventId\":\"" + eventId + "\","
                + "\"kind\":\"" + mode + "\","
                + "\"occurredAt\":\"" + Instant.now() + "\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .type(mode)
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)  // Persistent message.
                    .timestamp(new Date())
                    .headers(Map.of(
                        "traceId", eventId,
                        "schemaVersion", 1,
                        "producer", "lifecycle-lab"))
                    .build();

        log("PUBLISH_ATTEMPT", eventId,
                "key=" + routingKey + " body=" + body);

        // mandatory=true: nếu không có queue khớp sẽ basic.return.
        channel.basicPublish(
                EVENTS_EXCHANGE, routingKey, true, properties,
                body.getBytes(StandardCharsets.UTF_8));

        try {
            channel.waitForConfirmsOrDie(10_000);
            log("PUBLISH_CONFIRM_ACK", eventId,
                    "broker confirmed the publish");
        } catch (Exception uncertain) {
            // NACK hoặc timeout/connection failure; vẫn có thể
            // đã publish thành công. Production cần durable outbox.
            log("PUBLISH_NOT_CONFIRMED", eventId,
                    uncertain.getClass().getSimpleName()
                    + " - investigate before retrying");
            throw uncertain;
        }

        // Return callback có thể chạy trên executor khác.
        // Với unroutable, đợi callback để xem kết quả dễ quan sát.
        long waitMillis = "unroutable".equals(mode) ? 3_000 : 200;
        boolean returned = returnLatch.await(
                waitMillis, TimeUnit.MILLISECONDS);

        if (returned) {
            log("ROUTE_RESULT", eventId, "UNROUTABLE");
        } else {
            log("ROUTE_RESULT", eventId,
                    "NO_RETURN_OBSERVED (inspect queue/bindings)");
        }
    }

    private static void worker(Channel channel) throws Exception {
        // Mỗi consumer tối đa 5 deliveries chưa ACK trong lab.
        channel.basicQos(5);

        // CHỈ DEMO! Bộ nhớ này mất khi process restart.
        // Production phải dùng inbox với unique(eventId) trong DB.
        Set<String> processedIds =
                ConcurrentHashMap.newKeySet();

        DeliverCallback onDelivery =
                (consumerTag, delivery) ->
                        handleDelivery(channel, processedIds, delivery);

        CancelCallback onCancel = consumerTag ->
                log("CONSUMER_CANCELLED", "-",
                        "consumerTag=" + consumerTag);

        String consumerTag = channel.basicConsume(
                WORK_QUEUE, false, onDelivery, onCancel);

        log("CONSUMER_STARTED", "-",
                "queue=" + WORK_QUEUE
                + " prefetch=5 autoAck=false"
                + " consumerTag=" + consumerTag);
        System.out.println(
                "Press ENTER in this terminal to stop the worker.");
        System.in.read();

        channel.basicCancel(consumerTag);
        log("CONSUMER_STOPPED", "-", "cancel requested");
    }

    private static void handleDelivery(
            Channel channel,
            Set<String> processedIds,
            Delivery delivery) throws java.io.IOException {

        long deliveryTag =
                delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties properties =
                delivery.getProperties();

        String eventId = properties.getMessageId();
        String kind = properties.getType();
        String payload = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        log("BASIC_DELIVER", eventId,
                "deliveryTag=" + deliveryTag
                + " redelivered="
                + delivery.getEnvelope().isRedeliver()
                + " type=" + kind
                + " payload=" + payload);

        boolean success = false;
        try {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "missing eventId");
            }
            if ("fail".equals(kind)) {
                throw new IllegalStateException(
                        "simulated permanent business failure");
            }
            if ("slow".equals(kind)) {
                log("WORK_IN_PROGRESS", eventId,
                        "sleeping 12 seconds for Unacked demo");
                Thread.sleep(12_000);
            }

            if (processedIds.add(eventId)) {
                // GIẢ LẬP business commit thành công.
                // KHÔNG phải một transaction DB thật.
                log("BUSINESS_COMMIT_SIMULATED", eventId,
                        "kind=" + kind);
            } else {
                log("DUPLICATE_SKIPPED_IN_MEMORY", eventId,
                        "already processed in this JVM");
            }
            success = true;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            log("BUSINESS_INTERRUPTED", eventId,
                    "lab task was interrupted");
        } catch (RuntimeException businessFailure) {
            log("BUSINESS_FAILED", eventId,
                    businessFailure.getMessage());
        }

        // ACK/NACK nằm NGOÀI catch business, tránh double-ACK
        // nếu chính basicAck ném IOException.
        if (success) {
            channel.basicAck(deliveryTag, false);
            log("CONSUMER_BASIC_ACK", eventId,
                    "deliveryTag=" + deliveryTag);
        } else {
            // requeue=false => DLX nếu work queue có DLX đúng.
            channel.basicNack(deliveryTag, false, false);
            log("CONSUMER_BASIC_NACK", eventId,
                    "requeue=false; inspect failed queue");
        }
    }

    private static void status(Channel channel)
            throws Exception {
        AMQP.Queue.DeclareOk work =
                channel.queueDeclarePassive(WORK_QUEUE);
        AMQP.Queue.DeclareOk failed =
                channel.queueDeclarePassive(FAILED_QUEUE);

        log("STATUS", "-",
                WORK_QUEUE + " ready="
                + work.getMessageCount()
                + " consumers=" + work.getConsumerCount());

        log("STATUS", "-",
                FAILED_QUEUE + " ready="
                + failed.getMessageCount()
                + " consumers=" + failed.getConsumerCount());

        log("STATUS_NOTE", "-",
                "AMQP passive declare counts READY only;"
                + " inspect Management UI/API for Unacked");
    }

    private static void log(
            String stage, String eventId, String detail) {
        System.out.printf(
                "%s | %-32s | eventId=%s | %s%n",
                Instant.now(), stage, eventId, detail);
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar setup
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish slow
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish fail
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish unroutable
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok EVENT_ID
                  java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
                """);
    }
}
```

**Điều kiện mã chạy:** Sử dụng Java 17+ và RabbitMQ Java Client đã khai báo trong `pom.xml`. Mọi `Exchange/Queue` đều được tạo **chỉ khi chạy `setup`**; mode `publish` và `worker` không tự declare topology, nhờ vậy có thể quan sát lỗi cấu hình/route.

### 7.1. Vì sao không viết tất cả trong một lần chạy Java?

Bài thực hành cố ý tạo **nhiều process** để:

- Publisher kết thúc sau khi đã chờ confirm; worker vẫn chạy và dùng connection khác.
- Có thể publish trước khi worker online để thấy `Ready` tăng.
- Có thể mở UI trong lúc worker đang xử lý `slow` để thấy `Unacked`.
- Có thể làm lỗi giả lập `fail` và quan sát dead-letter queue.
- Có thể dừng/restart worker trong lab để quan sát redelivery.

Production thường là các microservices riêng, hoặc application sử dụng `RabbitTemplate` / `@RabbitListener` với connection pooling. Mô hình nhiều command trong một JAR chỉ để dễ nhìn rõ lifecycle.

### 7.2. Các giới hạn có chủ đích của ví dụ

1. **Không có business database thật:** `BUSINESS_COMMIT_SIMULATED` chỉ ghi log, và `processedIds` là Set trong RAM.
2. **Không có transactional outbox:** publisher có confirm timeout vẫn chưa lưu event bền vững ở DB trước khi gửi.
3. **Không có bounded retry cho transient error:** mọi lỗi trong demo đều NACK không requeue vào DLQ; không thích hợp với lỗi API/DB tạm thời nếu chưa bổ sung workflow retry.
4. **Không có TLS ở broker lab:** AMQP URI không mã hóa trên loopback, mặc dù app hỗ trợ URI cấu hình.
5. **Không có HA:** quorum queue chạy một node; node chết làm dịch vụ tạm ngừng.
6. **Không tự phục hồi business state khi mất connection:** automatic recovery của Java client không replay an toàn những publish chưa confirmed.
7. **Không giữ lại log hoặc message audit tập trung:** cần bổ sung OpenTelemetry, Micrometer/Prometheus và redaction ở production.

Đây là **mã tham khảo có thể chạy** để học hành vi AMQP, không phải thư viện production-ready.

## 8. Đóng gói và khởi tạo topology

Chạy trong thư mục `rabbitmq-lifecycle-lab`, sau khi RabbitMQ đã healthy:

```bash
mvn -q -DskipTests package

java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar setup
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Đầu ra mẫu (thời gian/ID thực sẽ khác):

```text
2026-11-28T08:00:00Z | TOPOLOGY_READY | eventId=- | lab.orders.events -> lab.orders.work; lab.orders.dlx -> lab.orders.failed
2026-11-28T08:00:00Z | TOPOLOGY_NOTE  | eventId=- | quorum queues on one lab node have NO node-level HA
2026-11-28T08:00:01Z | STATUS         | eventId=- | lab.orders.work ready=0 consumers=0
2026-11-28T08:00:01Z | STATUS         | eventId=- | lab.orders.failed ready=0 consumers=0
```

**Khi chạy trong PowerShell:** Maven dùng cú pháp `-DskipTests` như trên. Nếu `mvn` hoặc `java` không có trong PATH, kiểm tra `mvn -version` và `java -version` trước khi đổi code.

### 8.1. Kiểm tra topology trực tiếp qua RabbitMQ CLI

```bash
docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_exchanges -p / name type durable

docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-lifecycle-lab \
  rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

Tên trường CLI phải khớp với version RabbitMQ trong container; xem `rabbitmqctl help` khi dùng phiên bản khác. Chỉ đọc trạng thái, không tạo hoặc xóa messages.

### 8.2. Đặt câu hỏi xác minh trước khi publish

- Exchange `lab.orders.events` là `topic` và `durable` chưa?
- Queue `lab.orders.work` và `lab.orders.failed` là `quorum` hay default queue type?
- Binding `orders.created` có từ exchange tới work queue không?
- Binding `orders.failed` có từ DLX tới failed queue không?
- Work queue có `x-dead-letter-exchange` và `x-dead-letter-routing-key` đúng không?
- Vhost có phải `/` trên cả publisher và worker không?

**Nếu một câu trả lời sai, không bắt đầu test.** Trường `x-queue-type` và queue argument mismatch có thể khiến `PRECONDITION_FAILED`; đừng xóa queue quan trọng để “khỏi báo lỗi”.

## 9. Vòng đời bình thường: publish → Ready → deliver → ACK

Để nhìn thấy message ở Ready, **chưa mở worker**.

**Terminal A — Publish một event:**

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Đầu ra minh họa:

```text
... | PUBLISH_ATTEMPT     | eventId=8fa... | key=orders.created body={...}
... | PUBLISH_CONFIRM_ACK | eventId=8fa... | broker confirmed the publish
... | ROUTE_RESULT        | eventId=8fa... | NO_RETURN_OBSERVED (inspect queue/bindings)
... | STATUS              | eventId=-      | lab.orders.work ready=1 consumers=0
```

**Terminal B — Mở worker:**

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
```

Kỳ vọng:

```text
... | CONSUMER_STARTED            | eventId=-      | queue=lab.orders.work prefetch=5 autoAck=false...
... | BASIC_DELIVER               | eventId=8fa... | deliveryTag=1 redelivered=false type=ok ...
... | BUSINESS_COMMIT_SIMULATED   | eventId=8fa... | kind=ok
... | CONSUMER_BASIC_ACK          | eventId=8fa... | deliveryTag=1
```

**Giải thích chuỗi trạng thái:**

1. `basicPublish` gửi frame tới exchange với `routingKey=orders.created`.
2. Topic binding khớp, message vào work queue. Trước khi worker chạy, queue ở trạng thái `Ready`.
3. Broker xác nhận publisher bằng `basic.ack` theo confirm protocol; callback consumer chưa liên quan.
4. Khi worker chạy, RabbitMQ gửi `basic.deliver` với `deliveryTag` thuộc channel của worker.
5. Vì `autoAck=false`, message chuyển sang `Unacknowledged` cho tới khi worker ACK.
6. Code ghi log `BUSINESS_COMMIT_SIMULATED`, sau đó gửi `basicAck(tag,false)`.
7. RabbitMQ ghi nhận ACK, giảm Unacked và không phát lại delivery này trừ khi trước đó ACK bị mất/connection lỗi.

**Thực hành thêm:** Publish ba event `ok` khác nhau khi worker đang chạy. Mỗi event có `messageId` riêng và các delivery tags 1, 2, 3… chỉ trong **channel hiện tại**, không bảo đảm giống giữa các lần khởi động.

## 10. Vòng đời xử lý chậm: quan sát Ready và Unacknowledged

Giữ **Terminal B** chạy worker. Ở **Terminal A**, gửi một message loại `slow`:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish slow
```

Worker sẽ log:

```text
... | BASIC_DELIVER     | eventId=... | deliveryTag=... redelivered=false type=slow ...
... | WORK_IN_PROGRESS  | eventId=... | sleeping 12 seconds for Unacked demo

[Trong khoảng 12 giây, message vẫn chờ ACK]

... | BUSINESS_COMMIT_SIMULATED | eventId=... | kind=slow
... | CONSUMER_BASIC_ACK        | eventId=... | deliveryTag=...
```

Trong lúc worker ngủ, mở Management UI → **Queues and Streams** → `lab.orders.work`. Kỳ vọng `messages_unacknowledged` tăng tạm thời, còn `messages_ready` có thể bằng 0. Sau ACK, Unacked giảm.

**Điều gì xảy ra nếu publish 10 messages slow?**

- Consumer dùng `prefetch=5`; có thể giữ tối đa gần 5 delivery trong một thời điểm (theo scope QoS và queue type).
- Callback lab xử lý tuần tự nên những delivery đã giao nhưng chưa xử lý vẫn được giữ in-flight.
- Sau mỗi ACK, broker lại có credit để giao thêm, Ready có thể giảm dần.
- Vì callback chạy tuần tự, consumer **không có 5 workers song song** dù prefetch=5.

Một bài lab có thể yêu cầu người học ghi lại Ready, Unacked, ACK/s mỗi 2–3 giây trong 30 giây. Không dùng điều kiện `Ready=0` để tuyên bố tất cả đơn hàng đã xử lý xong.

### 10.1. Phân biệt throughput với concurrency

Giả sử một task mất 12 giây và chỉ có một consumer callback tuần tự, throughput gần nhất chỉ khoảng một event/12 giây. Tăng prefetch từ 5 lên 100 **không khiến code chạy 100 tasks song song**. Muốn tăng concurrency phải tạo thêm consumers/channels/workers phù hợp và kiểm soát downstream DB/API capacity.

### 10.2. Quan sát consumer ACK là tín hiệu khác publisher confirm

Bài này đặt chênh lệch thời gian rõ ràng:

- `PUBLISH_CONFIRM_ACK` xuất hiện trước khi worker chạy xong.
- `WORK_IN_PROGRESS` có thể kéo dài 12 giây.
- `CONSUMER_BASIC_ACK` chỉ xuất hiện sau khi mô phỏng hoàn tất.

Điều đó chứng minh publisher confirm **không** phải bằng chứng consumer xử lý nghiệp vụ thành công.

## 11. Vòng đời thất bại: NACK, dead-letter exchange và DLQ

Giữ worker đang chạy, từ terminal publisher gửi:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish fail
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
```

Worker sẽ in ra ví dụ:

```text
... | BASIC_DELIVER        | eventId=evt-... | ... type=fail
... | BUSINESS_FAILED      | eventId=evt-... | simulated permanent business failure
... | CONSUMER_BASIC_NACK  | eventId=evt-... | requeue=false; inspect failed queue
```

Nếu cả topology và DLX target sẵn sàng, `lab.orders.failed` tăng `messages_ready`. Mở UI → **Queues and Streams** → `lab.orders.failed` để thấy số message.

### 11.1. Broker xử lý NACK như thế nào?

1. `basic.nack(deliveryTag, multiple=false, requeue=false)` báo delivery hiện tại **không cần được giao lại từ queue nguồn**.
2. Work queue có optional arguments `x-dead-letter-exchange=lab.orders.dlx` và `x-dead-letter-routing-key=orders.failed`.
3. RabbitMQ dead-letter message tới exchange `lab.orders.dlx`.
4. Direct binding `orders.failed` route message vào queue `lab.orders.failed`.
5. Message được ghi ở DLQ để phân tích/khôi phục có kiểm soát; chương trình demo **không tự consume** hay tự xóa DLQ.

```mermaid
sequenceDiagram
    participant W as Java Worker
    participant Q as lab.orders.work
    participant X as lab.orders.dlx
    participant D as lab.orders.failed
    Q->>W: basic.deliver(eventId=evt-23)
    W->>W: Business failure
    W->>Q: basic.nack(tag,false,false)
    Q->>X: Dead-letter with key orders.failed
    X->>D: Route and enqueue
    Note over D: DLQ Ready tăng; cần operator/replay policy
```

**Tại sao chọn NACK không requeue?** Mode `fail` mô phỏng *permanent failure* (ví dụ schema không hợp lệ). Nếu cứ `basicNack(tag,false,true)` mà consumer vẫn lỗi trên từng lượt giao, có thể tạo **hot requeue loop**, làm CPU và redelivery tăng mà không có business success.

### 11.2. DLX không tự bảo đảm tuyệt đối không mất message

Dead-lettering là một bước publish nội bộ ở broker. Theo tài liệu RabbitMQ, cơ chế mặc định có thể là **at-most-once** khi chuyển vào DLX target; nếu queue đích không sẵn sàng/định tuyến sai, có thể có mất mát. Quorum queues có chế độ **at-least-once dead-lettering** với điều kiện cấu hình riêng (ví dụ dead-letter strategy và overflow phù hợp), không được bật tự động chỉ vì work queue là quorum.

Trong production:

- Ưu tiên cấu hình DLX bằng **policy** để điều chỉnh mà không phải redeclare queue; lab hardcode `x-dead-letter-*` cho ngắn gọn.
- Theo dõi DLX target exchange/queue và quyền của user khai báo.
- Kiểm soát backlog, disk, retention và quy trình duyệt replay.
- Xem `x-death` và các headers liên quan; không sửa `x-death` tùy ý ở client để giả mạo lịch sử retry.
- Với message quan trọng, thử kịch bản target DLQ mất quorum/disk alarm thay vì mặc định DLX luôn thành công.

### 11.3. Xem `x-death` trên lab mà không làm mất message

Trong UI, queue detail có thể hiển thị message properties/headers nếu dùng công cụ **Get messages**. **Cảnh báo:** Đây là thao tác **consume**, không phải GET read-only. Nếu bạn thực hiện trên lab:

1. Chỉ chọn `lab.orders.failed` ở vhost `/`.
2. Chỉ lấy **một** message test và dùng chế độ requeue để giữ lại (nếu UI hỗ trợ, ví dụ `ack_requeue_true`).
3. Đọc `messageId`, `x-death` và `x-first-death-*`.
4. Xác minh message đã trở lại DLQ và số Ready không bị mất.
5. Không đưa nội dung payload nhạy cảm vào báo cáo.

`x-death` là danh sách lịch sử dead-letter theo queue/reason; cùng một event có thể có nhiều entries hoặc compressed counts. Không dùng x-death đơn độc làm số business attempts, đặc biệt với retry được ứng dụng tự publish lại.

### 11.4. Không nhầm DLQ với retry queue

| Thành phần | Đích đến | Chính sách đi tiếp |
| --- | --- | --- |
| Work queue | Consumer xử lý bình thường | ACK hoặc outcome lỗi |
| Retry queue | Message tạm thất bại cần thử lại có delay/backoff | Sau timeout/trigger mới quay lại work queue |
| DLQ | Message không xử lý được hoặc vượt retry budget | Cần điều tra, sửa lỗi/replay có kiểm soát |
| Outbox | Business events cần publish/retry khi chưa confirm | Publisher worker phát lại cùng eventId |

Trong lab này **chưa có retry queue**. Mọi mode `fail` được đưa vào DLQ ngay. Chương trình demo làm vậy để thấy một đường đi rõ ràng; đây không phải một chính sách retry hoàn chỉnh cho transient failures.

## 12. Vòng đời không định tuyến được: mandatory return vẫn có confirm ACK

Chạy:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish unroutable
```

Message được gửi tới **exchange có tồn tại** `lab.orders.events`, nhưng sử dụng routing key `orders.unmatched`. Topic exchange chỉ có binding `orders.created` tới work queue, vì vậy không có queue đích phù hợp.

Publisher log kỳ vọng:

```text
... | PUBLISH_ATTEMPT     | eventId=evt-... | key=orders.unmatched ...
... | BASIC_RETURN        | eventId=evt-... | replyCode=312 replyText=NO_ROUTE ...
... | PUBLISH_CONFIRM_ACK | eventId=evt-... | broker confirmed the publish
... | ROUTE_RESULT        | eventId=evt-... | UNROUTABLE
```

**Thứ tự những dòng do callback chạy bất đồng bộ có thể khác**, nhưng ở cấp protocol RabbitMQ phát basic.return trước publisher confirm của mandatory unroutable publish. Mã demo đợi return callback riêng để dễ quan sát.

### 12.1. Vì sao publisher confirm ACK có thể đi cùng `basic.return`?

Publisher confirms xác nhận broker đã xử lý publish theo semantics exchange/queue type. Broker có thể xác định **không có queue nhận** rồi vẫn gửi confirm ACK; nếu `mandatory=true`, nó đồng thời báo `basic.return` để publisher biết event không route được.

```text
Publisher basic.publish(exchange tồn tại, mandatory=true)
        │
        ▼
    Topic exchange
        │
        ├── Có binding? Có -> route tới queue -> confirm ACK
        │
        └── Có binding? Không -> basic.return -> confirm ACK
```

Điều này khác với:

- **Exchange không tồn tại:** publish tới tên exchange không có có thể khiến **channel bị đóng** với `NOT_FOUND`; không phải `basic.return NO_ROUTE` thông thường.
- **Publisher NACK:** broker có lỗi nội bộ ngăn publish được chấp nhận; khác `basic.return`.
- **Consumer NACK:** worker từ chối delivery đã nhận; hoàn toàn độc lập với publish-time return.

### 12.2. Nếu tắt mandatory thì sao?

Theo AMQP, khi publish đến exchange tồn tại nhưng không có route, nếu không có alternate exchange và `mandatory=false`, message có thể bị **drop** mà producer không nhận return. Publisher confirm vẫn không chứng minh tồn tại queue nhận.

Bởi vậy, với event không được phép mất do sai routing:

1. Bật `mandatory=true`.
2. Đăng ký return listener; tương quan `messageId` hoặc correlation data với publish.
3. Theo dõi publisher confirms, returns và exceptions.
4. Ghi outbox/unroutable review nếu business yêu cầu.
5. Kiểm tra exchange, routing key và bindings trước khi replay.

### 12.3. Chỉ có một publish in-flight trong demo

Mã lab chỉ publish **một message per process/channel** nên một `CountDownLatch` đủ cho minh họa. Producer throughput cao trong production **không được** dùng một biến `returned=true` toàn cục để gán lỗi cho mọi publish. Cần correlation map/`CorrelationData`, confirm sequence numbers, bounded outstanding publishes, timeouts và thread-safe callback processing.

### 12.4. Vì sao `NO_RETURN_OBSERVED` chưa đủ chứng minh delivered?

Trong nhánh `ok`, demo log `NO_RETURN_OBSERVED` sau một thời gian đợi ngắn. Điều đó chỉ nói rằng **callback return không được quan sát trong cửa sổ**; không phải bằng chứng toán học về routing thành công. Kết hợp publisher confirm, topology bindings, queue ingress metrics, tracing và end-to-end business receipt để kết luận.

## 13. Event ID, trace ID, delivery tag và idempotency

Các ID sau nhìn giống nhau nhưng có ý nghĩa khác:

| Tên | Ai tạo? | Scope | Dùng để |
| --- | --- | --- | --- |
| `eventId` | Ứng dụng producer | Một business event, ổn định qua retries | Dedup, outbox/inbox, audit |
| `messageId` | AMQP property do publisher gắn | Trong message metadata | Tương quan log hoặc business event |
| `traceId` | Tracing layer hoặc demo publisher | Một distributed trace | Nối producer→broker→consumer |
| `deliveryTag` | Broker cấp trên consumer channel | **Chỉ channel đó** | ACK/NACK đúng delivery |
| `consumerTag` | Consumer registration | Subscription/channel | Nhận diện consumer |
| `publisher confirm sequence` | Publisher channel | Publish order trên channel | Tương quan ACK/NACK async |
| `x-death` | RabbitMQ khi dead-letter | Lịch sử chuyển DLX | Quan sát reason/queue/count |

**Không dùng deliveryTag làm business ID.** Khi reconnect hoặc dùng channel khác, tag có thể bắt đầu lại từ 1. `eventId` không do RabbitMQ tự đảm bảo unique: nếu bạn publish hai lần cùng eventId, broker có thể nhận cả hai messages.

### 13.1. Thử publish trùng ID một cách có chủ đích

Mở worker và giữ worker process chạy liên tục:

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok demo-dup-001
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok demo-dup-001
```

Kỳ vọng:

```text
... | BASIC_DELIVER             | eventId=demo-dup-001 | ...
... | BUSINESS_COMMIT_SIMULATED | eventId=demo-dup-001 | ...
... | CONSUMER_BASIC_ACK        | eventId=demo-dup-001 | ...

... | BASIC_DELIVER             | eventId=demo-dup-001 | ...
... | DUPLICATE_SKIPPED_IN_MEMORY | eventId=demo-dup-001 | ...
... | CONSUMER_BASIC_ACK        | eventId=demo-dup-001 | ...
```

Mỗi delivery được ACK riêng trên **deliveryTag của chính nó**, nhưng business side effect mô phỏng chỉ xảy ra lần đầu trong **cùng JVM**.

**Giới hạn bắt buộc:** `ConcurrentHashMap.newKeySet()` mất dữ liệu khi app restart và không chia sẻ qua nhiều consumer instances. Nó **không** bảo đảm idempotency production. Muốn điều đó, dùng unique constraint trong DB và giao dịch gắn với business update.

### 13.2. Một cấu trúc inbox/outbox bền vững

Ví dụ schema SQL ý tưởng (điều chỉnh theo PostgreSQL/MySQL thật):

```sql
CREATE TABLE consumer_inbox (
    event_id VARCHAR(80) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE publisher_outbox (
    event_id VARCHAR(80) PRIMARY KEY,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Trong một DB transaction nghiệp vụ:

1. Đọc/validate event ID từ message.
2. `INSERT` vào inbox với unique key, **bắt lỗi duplicate theo cách của DB** (hoặc dùng `ON CONFLICT DO NOTHING` ở PostgreSQL).
3. Chỉ khi insert mới thành công mới áp thay đổi business state **trong cùng transaction**.
4. Commit DB rồi consumer mới ACK delivery.
5. Nếu connection mất sau commit nhưng trước ACK, message có thể được giao lại; inbox giúp skip side effect lặp.
6. Nếu ACK tới broker nhưng business transaction chưa commit, **có nguy cơ mất tác dụng nghiệp vụ**, nên không ACK sớm.

Với external API bên ngoài transaction DB, cần idempotency key/compensation hoặc lưu workflow state. Chỉ có unique inbox record không tự tạo atomicity cho hai hệ thống DB và remote payment API.

### 13.3. Trạng thái publisher không chắc chắn

Nếu `waitForConfirmsOrDie` timeout hoặc connection rơi trước khi ACK, bạn **không biết chắc** message đã được broker chấp nhận chưa. Không tự generate eventId mới cho retry. Trong production:

- Business transaction ghi outbox trước.
- Outbox publisher gửi message với ID cố định.
- Confirm ACK và không có return → đánh dấu confirmed.
- NACK/timeout/connection loss → giữ pending, retry có backoff và bounded outstanding.
- Consumer idempotent vì có thể phát trùng event.

## 14. Restart và redelivery: kiểm tra giới hạn at-least-once

**Chỉ chạy trên broker local lab.** Không giả lập mất kết nối trên RabbitMQ cluster chia sẻ.

### 14.1. Khởi động lại broker khi có message Ready

1. Bảo đảm worker đã dừng hoặc chưa chạy.
2. Publish một message `ok`.
3. Xem `status`: Ready=1.
4. Restart **đúng container lab**.
5. Chờ broker healthy, chạy `status` lần nữa.
6. Mở worker, xác nhận message được deliver/ACK.

```bash
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar publish ok persist-demo-001
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status

docker compose restart rabbitmq
docker exec rabbitmq-lifecycle-lab rabbitmq-diagnostics -q ping

java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar status
java -jar target/rabbitmq-lifecycle-lab-1.0.0.jar worker
```

Vì work queue durable, message persistent và named volume giữ dữ liệu, bài lab dự kiến message vẫn còn sau một restart **graceful**. Điều này **không chứng minh** hệ thống chống mọi kiểu crash/disk loss; single-node quorum vẫn không có HA.

### 14.2. Mất connection khi đang xử lý, redelivery và ACK

Để thấy redelivery:

1. Publish một message `slow` khi worker đang chạy.
2. Trong khoảng 12 giây xử lý, ngắt **worker process lab** trước khi ACK (chỉ ở môi trường disposable).
3. Kiểm tra connection đóng; broker có thể trả delivery chưa ACK về Ready.
4. Chạy worker process mới, quan sát `redelivered=true` có thể xuất hiện (semantics của redelivery flag không phải cam kết toàn diện về business duplicates).
5. So eventId với log trước đó và giải thích tình huống “business đã commit nhưng ACK chưa đến broker”.

**Cảnh báo thử nghiệm:** Dừng process trước ACK có thể dẫn tới duplicate deliveries. Trên code demo, `processedIds` sẽ mất qua restart, vì vậy việc business commit mô phỏng có thể xuất hiện **hai lần**. Đây chính là lý do phần production cần inbox bền vững, không phải lỗi cần “ẩn” bằng no-ack.

### 14.3. Tại sao không thử ACK tag cũ sau recovery?

Delivery tags chỉ hợp lệ trên channel đã nhận delivery. Nếu consumer mới tạo channel khác, dùng deliveryTag cũ có thể bị RabbitMQ từ chối và đóng channel `PRECONDITION_FAILED - unknown delivery tag`. Mọi ACK/NACK phải gắn với **delivery của channel hiện tại**.

### 14.4. Những trường hợp bài lab chưa chứng minh

- Quorum replication qua nhiều node.
- Publisher confirm guarantee khi network partition.
- At-least-once dead-lettering và DLQ target outage.
- Rollback khi thay queue type.
- Exactly-once business side effects khi có DB và payment API.
- Bounded reconnect/backoff, poison-message delivery limit ở phiên bản mới.
- Dữ liệu còn nguyên nếu mất toàn bộ ổ đĩa/hỏng volume.

Các nội dung này cần cluster test/chaos engineering chuyên biệt có owner, backup và SLO riêng.

## 15. Quan sát bằng RabbitMQ Management HTTP API

Management UI tiện cho con người; HTTP API giúp thu số liệu và đưa vào script. Các ví dụ sau **chỉ đọc trạng thái**, khác với API `/get` hoặc `/contents` có tác dụng lên message.

### 15.1. Kiểm tra Overview

```bash
# Mật khẩu lab hiện rõ trong CLI; production dùng credential helper.
curl --fail --silent --show-error \
  --user lab:labpass \
  http://127.0.0.1:15672/api/overview
```

Kết quả JSON có thể có các trường version, queue totals, message rates và object counts. Đừng dùng `GET /api/overview` thay cho việc kiểm tra tình trạng từng queue/consumer.

### 15.2. Lấy đúng queue trên vhost `/`

Default vhost `/` phải URL-encode thành `%2F`:

```bash
curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'

curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.failed'
```

Các trường nên đối chiếu:

| JSON field | Ý nghĩa | Dùng trong bước |
| --- | --- | --- |
| `messages` | Ready + Unacked | Tất cả |
| `messages_ready` | Message chưa giao | Trước khi mở worker |
| `messages_unacknowledged` | Delivery đang chờ ACK | `slow` |
| `consumers` | Số consumer subscriptions | Sau khi mở worker |
| `message_stats.publish` | Số publish được ghi nhận ở scope đó | `ok` và `fail` |
| `message_stats.deliver_get` | Số lượt giao/nhận | Khi worker chạy |
| `message_stats.ack` | Consumer ACK | `ok`, `slow` |
| `message_stats.redeliver` | Giao lại message | Sau worker interruption |
| `arguments` | Queue type, DLX args | Sau `setup` |
| `type` | Queue type | Quorum kiểm chứng |

**Giới hạn:** RabbitMQ Management API statistics có thể thiếu trường khi chưa có sự kiện tương ứng và rates phụ thuộc sample interval. Không suy một field vắng mặt bằng “dữ liệu = 0 tuyệt đối” mà chưa xem scope và version.

### 15.3. Cấm nhầm thao tác GET với destructive actions

| Endpoint | Tác động |
| --- | --- |
| `GET /api/queues/{vhost}/{name}` | Đọc metadata/metrics |
| `GET /api/exchanges/{vhost}/{name}` | Đọc exchange |
| `GET /api/bindings/{vhost}` | Đọc bindings |
| `POST /api/queues/{vhost}/{name}/get` | **Lấy message** khỏi queue theo ackmode; không thuần read-only |
| `DELETE /api/queues/{vhost}/{name}/contents` | **Purge Ready messages**, phá dữ liệu |
| `DELETE /api/queues/{vhost}/{name}` | Xóa queue và dữ liệu liên quan |

Không “kiểm tra trạng thái” trên production bằng `POST .../get` hoặc xóa/đọc payload cá nhân trừ khi có playbook được phê duyệt. Với lab, đọc một message trong DLQ có requeue vẫn có thể thay đổi thứ tự giao/trạng thái trong chốc lát.

### 15.4. Tạo bảng quan sát thủ công

Trong báo cáo lab, ghi ít nhất:

| Thời điểm | Hành động | Work Ready | Work Unacked | Failed Ready | ACK/s | Return/Confirm |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T0 | Sau `setup` | 0 | 0 | 0 | 0 | – |
| T1 | `publish ok`, chưa worker | 1 | 0 | 0 | 0 | Confirm ACK |
| T2 | `worker` xử lý `ok` | 0 | 0 | 0 | >0 trong cửa sổ | ACK |
| T3 | `publish slow`, đang ngủ | 0 | 1 | 0 | Có thể 0 | Confirm ACK |
| T4 | `slow` hoàn tất | 0 | 0 | 0 | >0 | ACK |
| T5 | `publish fail` | 0 | 0 | 1 | 0 cho delivery fail | Confirm ACK; consumer NACK |
| T6 | `publish unroutable` | 0 | 0 | 1 | 0 | Basic.return + confirm ACK |

Bảng là **mức kỳ vọng lý tưởng** khi test chạy tuần tự, không có message khác; metrics thực có thể lag theo sampling. Ghi thời điểm thật và đặt các mốc rõ để người khác tái hiện.

## 16. Mở rộng observability bằng Prometheus

Management HTTP API phù hợp khi điều tra thủ công một queue. Khi nhiều queue và workers chạy liên tục, Prometheus/Grafana giúp đo xu hướng, tốc độ ACK, redelivery và alerting.

### 16.1. Bật RabbitMQ Prometheus plugin trong lab

RabbitMQ official image có thể bật `rabbitmq_prometheus`. Port 15692 đã map ở `compose.yaml`, chỉ trên loopback:

```bash
docker exec rabbitmq-lifecycle-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

Nếu không có metric, kiểm tra plugin enabled, log broker, listener và port mapping. Không mặc định mở port 15692 ra mạng công khai: đây là endpoint quan sát hoạt động/hạ tầng, có thể tiết lộ metadata.

### 16.2. Dùng `/metrics/detailed` để tránh thu quá nhiều objects

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics&vhost=%2F'
```

Theo tài liệu RabbitMQ, endpoint `/metrics/detailed` chỉ trả các metric families được yêu cầu; phù hợp hơn việc scrape toàn bộ per-object metrics ở cluster lớn. Có thể lọc thêm `queue` bằng regex URL-encoded nếu cần.

Một số series cần xem:

| Metric | Loại | Vai trò trong bài |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Ready tăng trước khi worker chạy |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Có thể tăng trong lúc `slow` |
| `rabbitmq_detailed_queue_messages` | Gauge | Tổng Ready + Unacked |
| `rabbitmq_detailed_queue_consumers` | Gauge | Worker đã subscribe chưa |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Lượt delivery với manual ACK |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Số delivery đã ACK |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Số lượt giao lại |

Một số counter mới có thể bằng 0 hoặc chưa xuất trong cửa sổ quá ngắn. Điều chỉnh scrape interval và chạy vài lần publish/consume nếu cần.

### 16.3. PromQL theo đúng queue

**Ready:**

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.work"
}
```

**Unacknowledged:**

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.orders.work"
}
```

**Consumer ACK mỗi giây:**

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

**Redelivery mỗi giây:**

```promql
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

**DLQ depth:**

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.failed"
}
```

Nếu scrape nhiều nodes trên cluster thật, kiểm tra tính **node-local và queue leader/replica reporting** để tránh cộng trùng. Trong bài một node, việc đối chiếu với CLI/Management API đơn giản hơn.

**Phân biệt gauge/counter:**

- `messages_ready` và `messages_unacked` là **gauge**, dùng giá trị hiện tại.
- `messages_acked_total` và `messages_redelivered_total` là **counter**, dùng `rate()` hoặc `increase()` theo khoảng.
- `rate(messages_ready[5m])` **không phải ACK/s** vì Ready thay đổi cả do publish, deliver, requeue.
- Event ID/trace ID **không đưa vào Prometheus labels**; để trong logs/traces có retention/redaction.

### 16.4. Một dashboard đơn giản có thể trả lời gì?

Đặt cạnh nhau:

1. Publish confirmed/s do app ghi nhận.
2. Queue `Ready` và `Unacked`.
3. Consumer count và `ACK/s`.
4. Redelivery/s, DLQ Ready.
5. Application business success/s và processing p95/p99.
6. Broker disk/memory alarms, node health.
7. Publisher returns và NACK/confirm timeout.

Nếu publisher confirms ổn nhưng `ACK/s` giảm, backlog tăng, nghi ngờ consumer/DB. Nếu `ACK/s` ổn nhưng business success giảm, nghi ngờ consumer ACK quá sớm hoặc metric nghiệp vụ sai. Nếu `DLQ` tăng, xem lỗi xử lý/permanent failures và DLX policy.

## 17. Chuyển mô hình Java Client sang Spring AMQP

Bài cơ sở dùng RabbitMQ Java Client để thấy rõ frame operations. Khi chuyển thành Spring Boot microservice, các vai trò được ánh xạ:

| Java Client trong bài | Spring AMQP tương ứng |
| --- | --- |
| `ConnectionFactory` và `Channel` | `CachingConnectionFactory` và listener infrastructure |
| `channel.basicPublish` | `RabbitTemplate.convertAndSend` |
| `channel.confirmSelect` / `waitForConfirmsOrDie` | Correlated publisher confirms với `CorrelationData` |
| `addReturnListener` | Publisher returns + `mandatory=true` |
| `basicConsume(autoAck=false)` | `@RabbitListener` dùng container ACK modes |
| `basicAck` sau work | Spring `AcknowledgeMode.AUTO` khi listener đồng bộ trả thành công |
| `basicNack(requeue=false)` | Listener exception/error handler hoặc MANUAL ACK/NACK |
| `queueDeclare/exchangeDeclare/queueBind` | `RabbitAdmin`, bean `Declarables`, Topology Operator hoặc IaC |

Đoạn cấu hình minh họa cho **một ứng dụng Spring Boot lab riêng**, **không** nằm trong Maven executable JAR của phần 7:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab
    password: LAB_PASSWORD_FROM_SECRET
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        concurrency: 1
        default-requeue-rejected: false
```

- `spring.rabbitmq.dynamic=false` hữu ích nếu topology đã được tạo riêng và ứng dụng không nên khai báo đè. Cần bảo đảm code cũng không tự gọi `RabbitAdmin`.
- `AUTO` của Spring là container ACK **sau listener thành công**, **không phải** AMQP autoAck/no-ack.
- `default-requeue-rejected=false` yêu cầu DLX/DLQ được cấu hình và kiểm thử; nếu không có DLX, exception có thể làm mất message.
- Dùng credentials/TLS thực tế khi production; lab password không đưa vào Git.

### 17.1. Publisher Spring AMQP

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData publish(String payload) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(
            "lab.orders.events",
            "orders.created",
            payload,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                return message;
            },
            correlation);
        return correlation;
    }
}
```

Đây chỉ là producer mẫu. Caller phải quan sát `correlation.getFuture()`, check ACK/NACK và `correlation.getReturned()` khi mandatory returns được bật, xử lý timeout và outbox. **Gọi `convertAndSend` thành công không đồng nghĩa broker confirmed**.

### 17.2. Listener Spring AMQP

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SpringOrderWorker {
    private final OrdersService ordersService;

    public SpringOrderWorker(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @RabbitListener(queues = "lab.orders.work")
    public void onMessage(String payload) {
        ordersService.processAndCommitIdempotently(payload);
        // Với AUTO: container ACK sau khi method kết thúc thành công.
    }
}
```

`OrdersService` do ứng dụng tự cài đặt; business transaction/inbox phải commit trước khi method return. Nếu exception xảy ra, container quyết định NACK/reject/requeue theo retry configuration. Không mặc định mọi lỗi sẽ vào DLQ mà không cấu hình.

**Không bật chồng hai cơ chế recovery:** Spring AMQP quản lý connection/channel recovery; RabbitMQ Java client automatic recovery là lựa chọn của ứng dụng dùng client **trực tiếp**. Không ép auto-recovery Java client bên dưới Spring khi chưa xác minh framework lifecycle.

### 17.3. Khi nào nên dùng Java Client thuần hoặc Spring?

- **Java Client thuần:** học protocol, công cụ batch nhỏ, control channel/callback chi tiết, tích hợp không dùng Spring.
- **Spring AMQP:** ứng dụng Spring Boot cần dependency injection, listener factories, retry/error handlers, metrics, transaction integration và convention.
- **RabbitMQ Streams client/protocol:** khi bài toán là log/offset/replay/retention streaming, không nhầm AMQP queue semantics với streams.

Dù chọn client nào, exchange/queue/binding, confirms, ACK, idempotency, bounded retries, DLQ và data safety vẫn cần có chủ sở hữu rõ.

## 18. Bảng xử lý lỗi khi thực hành

| Hiện tượng | Khả năng gây ra | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Docker `port is already allocated` | Port 5672/15672 bị service khác sử dụng | `docker compose ps`, kiểm tra host port, không dừng nhầm production |
| `java: command not found` | JDK chưa cài hoặc PATH sai | `java -version`, JDK 17+ |
| `mvn: command not found` | Maven chưa cài/PATH sai | `mvn -version` |
| `Unable to access jarfile` | Chưa chạy Maven package hoặc sai thư mục | `mvn package` và đường dẫn `target` |
| `no main manifest attribute` | Shade plugin chưa chạy/không đúng POM | Kiểm tra `pom.xml`, build lại |
| `Connection refused` | RabbitMQ container chưa healthy, sai port | `docker compose ps/logs`, `rabbitmq-diagnostics ping` |
| `ACCESS_REFUSED` | Sai user/password/vhost | Xem `AMQP_URI`, login management, permissions |
| `NOT_FOUND - no exchange` | Chưa chạy `setup` hoặc dùng sai vhost | Tạo topology, kiểm tra exchanges |
| `NOT_FOUND - no queue` | Work/DLQ chưa được declare | `setup` và kiểm tra `list_queues` |
| `PRECONDITION_FAILED inequivalent arg` | Queue cùng tên tồn tại với type/arguments khác | Xem arguments thật; với lab disposable chọn tên mới hoặc clean có kiểm soát |
| `unknown delivery tag` | ACK trùng hoặc ACK sai channel | ACK đúng tag hiện tại, `multiple=false` |
| Publisher có confirm ACK nhưng queue Ready=0 | Worker đã consume nhanh, hoặc unroutable | Xem `BASIC_RETURN` và ACK/delivery metrics |
| `unroutable` không có return | Mandatory/return listener chưa đúng hoặc routing đang khớp | So exchange/binding, code callback |
| `fail` không vào DLQ | DLX exchange/queue/binding sai, thiếu quyền, target unavailable | Kiểm tra queue args, DLX route, broker logs |
| Queue Ready=0, Unacked=1 lâu | Worker đang sleep/treo hoặc thiếu ACK | Xem log `WORK_IN_PROGRESS`, consumer channel |
| `redelivered=true` sau restart | Delivery chưa ACK được giao lại | Check eventId/idempotency; không phải tự động hỏng queue |
| `processedIds` không nhớ ID sau restart | Dedup lưu trong RAM | Triển khai inbox DB unique key |
| Prometheus trả 404 ở 15692 | Plugin chưa bật/port chưa mở | `rabbitmq-plugins list`, compose port |
| PromQL không có dữ liệu | Sai metric family, scrape, labels, scope | Kiểm tra `/metrics/detailed` raw |
| Management API 401 | Tài khoản lab sai hoặc không có management permission | Kiểm tra riêng account/API |
| Quorum queue không khả dụng sau mất broker | Lab chỉ có 1 member, không HA | Khởi động lại broker, bài mở rộng 3-node HA |
| Message bị drop khi NACK false | DLX/route không tồn tại hoặc DLX safety chưa đạt | Kiểm tra DLX/target trước khi sử dụng |

### 18.1. Những lỗi không nên “sửa” bằng cách mất dữ liệu

Không dùng `rabbitmqctl reset`, `docker compose down -v`, `purge_queue`, xóa volume hoặc đổi `x-queue-type` tại chỗ để khắc phục lỗi runtime trên broker production. Trong lab, cleanup destructive chỉ phù hợp khi **toàn bộ message đều là dữ liệu thử**, được kiểm kê và chấp thuận.

### 18.2. Nếu code bị kẹt do pending confirm

`waitForConfirmsOrDie(10_000)` có timeout hữu hạn. Khi nó ném exception:

- Đừng tự suy message chắc chắn chưa tồn tại trên broker.
- Đừng tự tăng timeout vô hạn để che disk/network/congestion.
- Kiểm tra broker alarms và queue durability.
- Trong production, giữ outbox pending với event ID ổn định để retry có kiểm soát.
- Đối soát consumer inbox vì publish có thể đã được broker lưu trước khi connection mất.

### 18.3. Nếu worker không thể ACK

Có thể channel đã đóng, consumer đã cancel hoặc broker connection mất. Không giữ deliveryTag từ channel cũ rồi gửi ACK lại trên channel mới. Hãy để client recovery/consumer subscription khôi phục, xử lý redelivery bằng idempotency và ghi lỗi ACK đúng mức độ.

## 19. Tám bài thực hành tổng hợp theo mức độ tăng dần

> **Quy định:** Những bài này chỉ sử dụng `rabbitmq-lifecycle-lab` và message test. Không thử NACK loop, node failure, mất network hoặc xóa DLQ trên môi trường có dữ liệu nghiệp vụ. Mỗi bài ghi **bằng chứng đầu vào, thao tác, kết quả mong đợi và kết quả thực tế**.

### Bài A — Bản đồ topology và routing

1. Khởi động RabbitMQ local bằng Compose, kiểm tra container healthy.
2. Chạy `mvn package` và `java -jar ... setup`.
3. Mở Management UI, ghi lại exchange type, queue type, vhost và bindings.
4. Vẽ lại luồng `lab.orders.events` → `lab.orders.work` và đường DLX/DLQ.
5. Giải thích vì sao routing key `orders.created` khớp một binding topic chính xác.
6. Chỉ ra sự khác biệt giữa `durable`, `persistent` và `quorum replication` trong lab một node.

**Đạt:** Có sơ đồ hợp lệ, thấy hai exchanges và hai queues trong vhost `/`, biết rằng một quorum queue trên một node **không HA**.

### Bài B — Publish trước khi consumer tồn tại

1. Không mở worker.
2. Publish một event `ok` có ID do bạn tự đặt.
3. Chờ publisher confirm.
4. Chạy `status` và đọc Management API.
5. Ghi `Ready=1` và `consumers=0`.
6. Sau đó mở worker, quan sát `BASIC_DELIVER` và `CONSUMER_BASIC_ACK`.
7. Xác nhận `Ready=0` sau ACK.

**Đạt:** Có một event ID duy nhất xuất hiện xuyên suốt publish/deliver/ACK logs và queue metrics.

### Bài C — Unacked trong xử lý chậm

1. Mở worker.
2. Gửi `slow`.
3. Trong 12 giây xử lý, dùng UI/API quan sát `Unacked`.
4. Ghi timestamp của `WORK_IN_PROGRESS` và `CONSUMER_BASIC_ACK`.
5. So `ACK/s`, `Ready` và `Unacked` trước/sau.
6. Giải thích vì sao tăng prefetch không tự rút ngắn `Thread.sleep`.

**Đạt:** Phân biệt Ready với Unacked và producer confirm với consumer ACK.

### Bài D — Poison message đi vào DLQ

1. Đảm bảo topology/queue arguments đúng.
2. Gửi event `fail`.
3. Xem worker log `BUSINESS_FAILED` và `CONSUMER_BASIC_NACK`.
4. Xem work queue giảm và failed queue tăng.
5. Dùng Management UI lab quan sát `x-death` mà không dùng ACK xóa message.
6. Nêu ít nhất hai tình huống DLX có thể không bảo toàn message như kỳ vọng.

**Đạt:** Có route đúng tới DLQ, hiểu `requeue=false`, không nhầm DLQ với retry queue.

### Bài E — Mandatory publish không route được

1. Gửi mode `unroutable`.
2. Quan sát `BASIC_RETURN` và `PUBLISH_CONFIRM_ACK` trên cùng event ID.
3. Ghi code trả về `NO_ROUTE` và routing key không khớp.
4. Kiểm tra work queue không tăng vì event đó.
5. Giải thích tại sao `confirm ACK` không phải “đã có consumer”.
6. Nêu phương án publisher outbox khi event thực không được phép mất.

**Đạt:** Phân biệt returns với confirms và consumer ACK. Có bản ghi correlation bằng event ID.

### Bài F — Duplicate delivery và idempotent business

1. Mở worker và giữ nguyên một JVM.
2. Publish hai lần cùng `eventId=demo-dup-001`.
3. Quan sát hai `BASIC_DELIVER` và hai consumer ACK.
4. Xác minh chỉ có một `BUSINESS_COMMIT_SIMULATED` trong cùng JVM.
5. Restart worker rồi gửi lại ID đó.
6. Nhận diện việc in-memory inbox đã bị mất, thiết kế lại bằng DB unique key.
7. Vẽ ranh giới commit DB → ACK.

**Đạt:** Hiểu RabbitMQ không tự dedup theo messageId và in-memory Set không phải production inbox.

### Bài G — Restart và recovery có điều kiện

1. Khi worker chưa chạy, publish một event persistent.
2. Restart Docker container lab, giữ named volume.
3. Chạy lại `status`, mở worker, ACK event.
4. Ở lượt khác, dùng `slow` và dừng worker lab trước ACK để xem redelivery.
5. Theo dõi `redelivered` và sự khác biệt giữa event ID và delivery tag.
6. Nêu vì sao mất connection trước confirm làm trạng thái publish không chắc chắn.
7. Ghi rõ những thứ chưa được chứng minh: cluster quorum, host disk loss, exactly-once.

**Đạt:** Hiểu hạn chế của single-node durable storage, manual ACK và client automatic recovery.

### Bài H — Dashboard và báo cáo end-to-end

1. Bật `rabbitmq_prometheus` trong container lab.
2. Thu `Ready`, `Unacked`, `ACK/s`, `redelivery/s` và DLQ depth.
3. Chạy một chuỗi sự kiện: `ok` → `slow` → `fail` → `unroutable`.
4. Ghi lại log có cùng eventId từ producer và consumer ở các bước có delivery.
5. So sánh dashboard với Management API và AMQP `status`.
6. Nêu các vùng quan sát còn thiếu: business DB commit, outbox, confirm p99, external API latency.
7. Thiết kế một alert có điều kiện **Unacked cao + ACK/s thấp** thay vì chỉ `Unacked>0`.
8. Viết báo cáo cuối chứa kết quả PASS/FAIL, ảnh chụp hoặc metrics xuất file trong lab.

**Đạt:** Có báo cáo quan sát toàn vòng đời message với các trạng thái OK, failed, returned và redelivered.

## 20. Tiêu chí nghiệm thu và mẫu báo cáo

### 20.1. Bảng kiểm thử chức năng

| ID | Tình huống | Điều kiện PASS | Trạng thái người học điền |
| --- | --- | --- | --- |
| TC-01 | Docker RabbitMQ healthy | `rabbitmq-diagnostics -q ping` exit code 0 | PENDING |
| TC-02 | Khởi tạo topology | Hai exchanges, hai queues, đúng bindings | PENDING |
| TC-03 | Quorum work queue | `type=quorum`, vhost `/` | PENDING |
| TC-04 | Publish `ok` chưa có worker | Publisher confirm ACK; Work Ready tăng | PENDING |
| TC-05 | Start worker | Delivery có cùng eventId, ACK thành công | PENDING |
| TC-06 | Publish `slow` | Unacked tăng trong xử lý, giảm sau ACK | PENDING |
| TC-07 | Publish `fail` | Worker NACK không requeue; DLQ Ready tăng | PENDING |
| TC-08 | Publish `unroutable` | `BASIC_RETURN` và confirm ACK; Work không nhận event | PENDING |
| TC-09 | Publish trùng ID | Hai delivery, một simulated side effect trong JVM | PENDING |
| TC-10 | Restart broker giữ volume | Persistent Ready event còn sau restart graceful | PENDING |
| TC-11 | Worker mất connection trước ACK | Event có thể redeliver; nhận diện bằng eventId | PENDING |
| TC-12 | Management HTTP API | Đọc đúng Ready/Unacked/arguments không consume | PENDING |
| TC-13 | Prometheus detailed | Thu được queue metrics và biết gauge/counter | PENDING |
| TC-14 | Cleanup lab | Không tác động container/volume không thuộc lab | PENDING |

**PENDING không phải PASS.** Các kết quả phụ thuộc môi trường, cấu hình, timing và dữ liệu thử; người học phải chạy test thực sự, chụp bằng chứng và ghi log nhận được.

### 20.2. Form báo cáo ngắn có thể copy

```text
LAB REPORT — RabbitMQ Java Full Message Lifecycle

Người thực hiện:
Ngày/giờ / timezone:
Java version:
Maven version:
RabbitMQ image/digest:
RabbitMQ Java client version:
Target vhost / queue:

TC-01..TC-14 PASS/FAIL/PENDING:
Số event IDs đã gửi:
Số consumer ACK (xác minh ở logs + broker):
Số event vào DLQ:
Số mandatory returns:
Có phát sinh redelivery không:
Có event ID trùng không:
Trạng thái business simulated và giới hạn:

Evidence:
  - Publish / consume log
  - Queue Ready / Unacked / DLQ snapshots
  - Topology, bindings, queue arguments
  - Prometheus/HTTP API metrics

Rủi ro chưa giải quyết:
  - In-memory idempotency chưa bền vững
  - Không có transactional outbox thật
  - DLQ strategy trên cluster thật chưa kiểm thử
  - Lab một node không HA

Kết luận:
Các việc phải làm trước production:
```

### 20.3. Phân biệt PASS về code với PASS về data safety

**Bài lab PASS** nếu người học tái hiện được các dòng trạng thái và hiểu nghĩa của chúng. Điều đó **không** đồng nghĩa ứng dụng đạt SLA production. Để đi production cần:

- Kết nối AMQPS, xác minh certificate hostname/CA và secret rotation.
- User/vhost least privilege, không dùng tài khoản administrator cho publisher/consumer.
- RabbitMQ cluster có quorum/capacity phù hợp; đo fault/failover.
- Queue type, DLX, retry policy và retention có ownership, không tự khai báo từ mọi replica.
- Bounded publishes và publisher confirm callbacks có correlation/timeout/retry.
- Transactional outbox/inbox bền vững, idempotency qua nhiều workers.
- Metrics/trace IDs, data redaction, audit và incident runbook.
- Kiểm thử tự động trên isolated broker/container thay vì thao tác thủ công mọi lần.

## 21. Dọn dẹp lab đúng cách và phòng ngừa sự cố

### 21.1. Đóng worker và container nhưng giữ dữ liệu

Trong terminal chạy worker, nhấn **Enter** để container worker `basicCancel` và close channel/connection. Sau đó:

```bash
docker compose down
```

Lệnh này dừng/xóa container và network Compose nhưng **mặc định giữ named volume**, nên khi chạy `docker compose up -d` lại, dữ liệu RabbitMQ thường còn trên volume.

### 21.2. Xóa hẳn dữ liệu lab — chỉ khi chắc chắn

Nếu muốn reset hoàn toàn vì các messages đều là **dữ liệu thử trong container này**:

```bash
# DESTRUCTIVE: chỉ dành cho project rabbitmq-lifecycle-lab
# khi owner đã xác nhận không có dữ liệu cần giữ.
docker compose down -v
```

`down -v` xóa named volume gắn với Compose project, bao gồm persisted message store/topology. Không chạy lệnh này trong thư mục chứa Compose của hệ thống khác hoặc khi lab có message quan trọng. Nếu chưa rõ, chỉ chạy `docker compose down`.

### 21.3. Vì sao không có lệnh `purge_queue` trong flow bình thường?

`purge_queue` xóa **Ready** messages và không thay thế việc xử lý các Unacked in-flight. Một quy trình học an toàn nên tạo tên lab riêng, ACK hoặc giữ DLQ để phân tích, rồi xóa volume **lab disposable** một lần khi kết thúc. Không đưa lệnh purge vào một script dễ bị chạy nhầm trên môi trường chung.

### 21.4. Checklist vận hành trước khi đóng bài

- [ ] Sử dụng đúng RabbitMQ container/vhost lab, không kết nối nhầm cluster chung.
- [ ] Không có credentials production trong `compose.yaml` hoặc stdout.
- [ ] Đã phân biệt exchange routing với consumer delivery.
- [ ] Đã xác minh publisher confirms và mandatory returns là hai cơ chế khác nhau.
- [ ] Đã thấy message đi qua Ready và Unacked.
- [ ] Consumer ACK sau xử lý và đúng channel/delivery tag.
- [ ] Lỗi `fail` được NACK không requeue, DLQ giữ message để xem xét.
- [ ] Không thử infinite `requeue=true` loop.
- [ ] Hiểu `messageId` và `eventId` không đồng nghĩa broker dedup.
- [ ] Hiểu `processedIds` trong RAM sẽ mất sau worker restart.
- [ ] Đã kiểm tra các message persistent còn qua restart graceful.
- [ ] Đã quan sát redelivery khi worker mất connection trước ACK.
- [ ] Không coi publisher confirm là bằng chứng DB đã commit.
- [ ] Không đọc message production bằng Management API `/get`.
- [ ] Metrics được lọc theo đúng queue/vhost, không nhầm counter và gauge.
- [ ] Có báo cáo TC-01..TC-14 cùng bằng chứng và kết quả thực tế.
- [ ] Chỉ xóa named volume khi nó thuộc lab disposable và đã được xác minh.

### 21.5. Gợi ý bài nâng cao sau khi hoàn thành

1. **Retry có giới hạn:** Thêm retry queue/backoff hoặc khả năng delayed retry được RabbitMQ version hỗ trợ, có attempt budget và DLQ.
2. **HA thật:** Dựng cluster ba nodes, quorum queue ba replicas, kiểm thử leader election và publisher confirm p99 khi mất một node.
3. **Spring Boot:** Tách publisher và consumer services, tích hợp Micrometer, `RabbitTemplate` returns/confirms, `@RabbitListener`, Testcontainers.
4. **DB inbox/outbox:** Dùng PostgreSQL, unique(eventId), transaction boundary và outbox worker.
5. **Topology-as-code:** Dùng RabbitMQ Messaging Topology Operator hoặc IaC, chỉ cho runtime users read/write tối thiểu.
6. **Security:** Bật TLS/AMQPS, secret injection, permissions per-vhost và network policy.
7. **Load tests:** Dùng PerfTest và application benchmark để phân biệt bottleneck broker CPU/disk/network và consumer DB.

## 22. Câu hỏi tự kiểm tra và tài liệu chính thức

### 22.1. Câu hỏi lý thuyết và đọc log

1. Producer gửi trực tiếp vào queue hay exchange? Khi nào có ngoại lệ default exchange?
2. Topic exchange dùng binding và routing key theo nguyên tắc nào?
3. `queueDeclare` gồm những thành phần durability/exclusive/autoDelete/arguments nào?
4. `x-queue-type: quorum` có nghĩa cluster một node có HA không?
5. `deliveryMode=2` khác với queue durable ở đâu?
6. Khi nào `basicPublish` trả về mà message vẫn chưa được broker xác nhận?
7. `confirmSelect` được bật ở channel scope hay mỗi message?
8. `waitForConfirmsOrDie` đảm bảo điều gì và **không** đảm bảo điều gì?
9. Vì sao publisher confirm ACK có thể đi cùng `basic.return`?
10. `mandatory=true` giúp phát hiện trường hợp nào?
11. Exchange không tồn tại khác exchange tồn tại nhưng không có binding ở đâu?
12. Khi nào `messages_ready` tăng?
13. `messages_unacknowledged` khác `messages_ready` thế nào?
14. `basicConsume(autoAck=false)` có tác động gì đến Unacked?
15. Khi nào consumer nên `basicAck(tag,false)`?
16. Vì sao deliveryTag không được tái sử dụng sau reconnect?
17. `basicNack(tag,false,false)` tác động thế nào đến source queue?
18. Vì sao cần DLX exchange và DLQ binding đều tồn tại?
19. `x-death` diễn tả điều gì, có tự là business retry count không?
20. Nếu DLX target không nhận được message, có bảo đảm không mất data không?
21. Khác biệt giữa retry queue và DLQ là gì?
22. Vì sao `requeue=true` vô hạn dễ tạo hot loop?
23. `messageId`, `eventId` và `traceId` nên được dùng vào đâu?
24. RabbitMQ có tự dedup hai message cùng `messageId` không?
25. Vì sao `processedIds` trong RAM không phải idempotency production?
26. DB unique inbox phải được commit ở thời điểm nào so với consumer ACK?
27. Nếu DB commit rồi ACK bị mất, chuyện gì có thể xảy ra?
28. Nếu ACK trước DB commit, có nguy cơ gì?
29. `publish unroutable` làm work queue Ready tăng không? Vì sao?
30. Vì sao `NO_RETURN_OBSERVED` trong lab không phải bảo đảm 100% routed?
31. Sự khác nhau giữa AMQP `basic.return` và consumer `basic.nack` là gì?
32. Khi worker bị dừng trước ACK, message có thể redeliver với event ID nào?
33. Khi nào `redelivered=true` là dấu hiệu cần investigation?
34. `queueDeclarePassive` trả số message nào và không trả số nào?
35. `GET /api/queues/{vhost}/{name}` khác `POST /get` ở tác động dữ liệu ra sao?
36. Vì sao `%2F` xuất hiện trong URL cho vhost mặc định?
37. Những chỉ số nào là gauge, chỉ số nào là counter trong dashboard?
38. Tại sao không dùng `rate(messages_ready[5m])` thay ACK/s?
39. Vì sao callback `basic.return` có thể hiển thị log lệch thứ tự với confirm?
40. Cách chuyển Java Client sang `RabbitTemplate` và `@RabbitListener` như thế nào?
41. Spring `AcknowledgeMode.AUTO` có giống AMQP autoAck=true không?
42. Vì sao không nên vừa dùng Spring recovery vừa ép Java Client recovery?
43. Những gì cần bổ sung để producer trở thành production-ready outbox publisher?
44. Một queue có Ready=0 và Unacked=5 có nghĩa đã xử lý hết message chưa?
45. Khi nào mới được chạy `docker compose down -v`?

### 22.2. Tài liệu chính thức và tham khảo phiên bản

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Tutorial 1: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java)
- [RabbitMQ — Java Tutorial 2: Work Queues](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ — Java Tutorial 4: Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java)
- [RabbitMQ — Java Tutorial 5: Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Java Client Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [RabbitMQ — Server Downloads and Docker Instructions](https://www.rabbitmq.com/docs/download)
- [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq)
- [Maven Central — RabbitMQ amqp-client](https://central.sonatype.com/artifact/com.rabbitmq/amqp-client)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Asynchronous Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Kubernetes — Stateful Applications and Configuration](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)

**Kết luận:** Hoàn thành bài học nghĩa là bạn chứng minh được **cùng một event ID** có thể được theo dõi qua publisher attempt → exchange routing → queue Ready → consumer delivery/Unacked → consumer ACK, hoặc qua nhánh lỗi tới DLQ hay nhánh unroutable tới publisher return. Vòng đời thông điệp chỉ được coi là “thành công nghiệp vụ” khi có bằng chứng consumer/DB thực sự hoàn tất, **không chỉ** một publisher confirm ACK.
