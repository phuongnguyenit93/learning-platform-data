# Xây dựng request-reply với timeout và xử lý phản hồi đến muộn

> **Chương:** Thực hành tổng hợp  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, Java Client, Docker Compose, Maven, request–reply/RPC, `correlationId`, `replyTo`, timeout và phản hồi đến muộn; mở rộng sang Direct Reply-To và Spring AMQP.  
> **Mục tiêu:** Chạy một lab requester–responder độc lập, theo dõi **yêu cầu hợp lệ, phản hồi thành công, lỗi nghiệp vụ, timeout và late reply** mà không gán nhầm phản hồi cho yêu cầu khác hoặc xử lý kết quả quá hạn như thành công.

**Phạm vi an toàn:** Ví dụ dành cho RabbitMQ trên máy cá nhân. Không dùng tài khoản `lab`, mật khẩu hiện rõ, AMQP không TLS, lệnh xóa queue hoặc `docker compose down -v` trên broker production/shared. Các lệnh tác động dữ liệu chỉ được thử trên queue có tiền tố `lab.rpc.` thuộc môi trường disposable.

## 1. Vì sao cần request–reply và giới hạn của nó?

RabbitMQ được thiết kế cho trao đổi message bất đồng bộ. Tuy nhiên, đôi khi ứng dụng cần gửi một yêu cầu tới worker khác và đợi **một kết quả có liên hệ**:

- Checkout gửi yêu cầu tính phí vận chuyển và cần giá trước khi hiển thị tổng tiền.
- API gửi yêu cầu tra cứu trạng thái đơn hàng tới service chỉ có endpoint AMQP.
- Backoffice gửi tác vụ tính toán ngắn, cần kết quả để hiển thị một trang.
- Một service hỗ trợ legacy RPC thông qua message broker, chưa thể chuyển ngay sang HTTP/gRPC.

Request–reply không làm RabbitMQ trở thành hệ thống gọi hàm đồng bộ “miễn phí”. Một request có thể đã **được thực hiện thành công** trong responder dù requester đã hết thời gian chờ, mất connection hoặc đóng callback queue. Nếu requester retry bằng một request ID khác, responder có thể tạo **tác dụng phụ trùng**.

Do đó bài lab phải xử lý rõ ít nhất năm kết quả:

| Trạng thái phía requester | Điều đã biết | Điều **chưa** biết |
| --- | --- | --- |
| `REPLY_OK` | Đã nhận reply đúng `correlationId` trước deadline | Điều gì đã xảy ra ở DB nếu responder chỉ trả lời trước commit |
| `REPLY_ERROR` | Responder báo lỗi nghiệp vụ bằng reply | Không phải RabbitMQ publisher NACK |
| `TIMEOUT` | Không thấy reply hợp lệ trước deadline | Responder có thể chưa nhận, đang xử lý hoặc **đã commit** |
| `LATE_REPLY` | Reply đến sau deadline và được nhận diện là quá hạn | Không được đổi kết quả timeout đã báo cho caller thành success |
| `UNKNOWN_REPLY` | Reply có `correlationId` không thuộc yêu cầu đang theo dõi | Có thể là reply rác, yêu cầu cũ hoặc sai cấu hình |

**Nguyên tắc quan trọng:** Timeout kết thúc **thời gian chờ của caller**, không tự hủy yêu cầu đã gửi vào queue. ACK request của responder cũng **không** đồng nghĩa requester đã nhận được reply.

### 1.1. Kiến trúc bài lab

```mermaid
flowchart LR
    C["Java Requester"] -->|"requestId / correlationId"| Q[("lab.rpc.requests (quorum)")]
    Q -->|"basic.deliver"| W["Java Responder"]
    W -->|"replyTo + correlationId"| R[("Callback queue (exclusive, auto-delete)")]
    R -->|"basic.deliver"| C
    W -->|"publish failure/poison request"| X{{"lab.rpc.dlx"}}
    X --> F[("lab.rpc.failed")]
    C -. "deadline / pending states" .-> T["Timeout scheduler"]
    T -. "TIMEOUT; late reply bị bỏ qua" .-> C
```

Mỗi requester process tạo **một callback queue dùng lại** cho nhiều requests đang chờ; không tạo một queue cho mỗi request. Worker gửi reply vào **default exchange** `""` với routing key là giá trị `replyTo` do requester cấp.

### 1.2. Giao thức request–reply gồm những trường nào?

| Trường | Request | Reply | Ý nghĩa |
| --- | --- | --- | --- |
| `messageId` | ID ổn định của event/yêu cầu | Có thể có ID riêng | Phục vụ audit/idempotency |
| `correlationId` | ID duy nhất cho **mỗi lượt yêu cầu RPC** | **Sao chép nguyên vẹn** từ request | Ghép reply với đúng future/caller |
| `replyTo` | Tên callback queue của requester | Thường không cần | Địa chỉ worker publish phản hồi |
| `type` | Ví dụ `rpc.request` | `OK` hoặc `ERROR` | Phân loại kết quả nghiệp vụ |
| `contentType` | `text/plain` trong lab | `text/plain` | Giải mã payload |
| `deliveryMode` | Persistent trên request queue durable | Reply trong queue tạm không bền vững | Không nhầm durability request và reply |
| `expiration`/TTL | Có thể dùng theo chính sách | Không dùng để thay thế caller deadline | Broker TTL không tự cancel work đang chạy |

**Mỗi request phải có `correlationId` riêng.** Nếu dùng chung ID cho hai requests đồng thời, requester có thể ghép sai response, ngay cả khi broker hoạt động chính xác.

### 1.3. Ba luồng cần chứng minh

```mermaid
sequenceDiagram
    participant C as Requester
    participant Q as Request queue
    participant W as Responder
    participant R as Reply queue
    C->>Q: publish(fast, correlationId=A, replyTo=R)
    Q->>W: basic.deliver(A)
    W->>R: publish OK(A)
    W->>Q: basic.ack(A)
    R->>C: reply(A)
    C->>C: PENDING→REPLIED(A)
    C->>Q: publish(slow, correlationId=B, replyTo=R)
    Q->>W: basic.deliver(B)
    C->>C: Deadline: PENDING→TIMED_OUT(B)
    W->>W: Xử lý vẫn tiếp tục
    W->>R: publish OK(B) sau deadline
    R->>C: reply(B) late
    C->>C: TIMED_OUT→giữ nguyên; ghi LATE_REPLY(B)
```

Trong sơ đồ, ACK của responder là ACK **delivery request**, không phải ACK của reply. Callback queue còn sống trong khoảng quan sát, nên reply tới trễ có thể được nhìn thấy và loại bỏ một cách chủ động.

## 2. Phân biệt đồng hồ ở caller với trạng thái ở broker

Có ít nhất bốn loại thời gian:

1. **Send deadline:** Bao gồm thời gian tới broker, chờ publisher confirm và connection failures.
2. **Reply deadline:** Tính từ thời điểm caller phát yêu cầu; lab dùng `1.500 ms`.
3. **Business processing deadline:** Responder phải hoàn thành công việc, ví dụ 100 ms hoặc 4 giây.
4. **Queue TTL / message expiration:** Chính sách broker loại request **đang ở queue** khi quá tuổi; không thể ngăn worker đang xử lý một request đã được giao.

Một yêu cầu timeout sau 1,5 giây có thể đã được worker nhận ngay lúc 0,2 giây, rồi hoàn thành lúc 4 giây. RabbitMQ không “thu hồi” tác vụ đó chỉ vì caller hết chờ.

### 2.1. Bảng thời gian mẫu

| Mốc | `fast` | `error` | `slow` |
| --- | --- | --- | --- |
| T0 | Requester publish | Requester publish | Requester publish |
| T0 + vài ms | Worker xử lý | Worker tạo error reply | Worker bắt đầu delay ~4 s |
| Trước T0+1,5 s | `REPLY_OK` | `REPLY_ERROR` | Chưa có reply |
| T0+1,5 s | Đã xong | Đã xong | `TIMEOUT` |
| Khoảng T0+4 s | – | – | `LATE_REPLY` nếu requester còn sống |
| Caller-visible final state | REPLIED | REPLIED (business error) | TIMED_OUT, **không đổi thành REPLIED** |

Dữ liệu này là **kỳ vọng khi không có queue backlog**. Nếu responder bị chậm ngay từ đầu, thậm chí yêu cầu `fast` cũng có thể timeout. Trong báo cáo thực tế phải ghi timestamps thật.

## 3. Lựa chọn callback queue: classic, Direct Reply-To hay durable?

RabbitMQ hỗ trợ ba hướng chính:

| Phương án | Bản chất | Khi nên chọn |
| --- | --- | --- |
| **Server-named, exclusive, auto-delete callback queue** | Queue tạm được tạo một lần mỗi requester, có thể dùng lại cho nhiều calls, nhận reply bằng manual ACK | Bài lab cần **quan sát late reply**, có thể đọc queue metrics khi requester còn sống |
| **Direct Reply-To** | Pseudo queue `amq.rabbitmq.reply-to`, không buffer/persist; at-most-once | Rất nhiều RPC clients ngắn hạn, chấp nhận mất reply và retry ở client |
| **Named durable reply queue** | Queue thật, có thể sống qua restart requester nếu không exclusive/auto-delete | Muốn giữ reply lâu hơn, cần correlation state bền vững và consumer khôi phục |

Bài chính chọn **callback queue tạm** để thấy `LATE_REPLY` dễ dàng. Đây không phải kênh reply bền vững: khi requester disconnect, exclusive queue bị xóa; responder gửi muộn có thể bị mandatory return.

### 3.1. Direct Reply-To có những ràng buộc dễ bỏ sót

Theo tài liệu RabbitMQ Direct Reply-To cho AMQP 0-9-1:

- Requester consume `amq.rabbitmq.reply-to` bằng `autoAck=true`/no-ack.
- Requester publish request **trên chính connection và channel** đã dùng để consume pseudo queue đó.
- Đặt request `replyTo="amq.rabbitmq.reply-to"`; broker rewrite thành địa chỉ opaque để responder dùng.
- Responder gửi reply tới **default exchange** với routing key là `replyTo` đã nhận.
- Chỉ một Direct Reply-To consumer cho mỗi channel.
- Reply có semantics **at-most-once**, không lưu/buffer; requester ngắt kết nối thì reply có thể mất.
- Không thấy pseudo queue trong `rabbitmqctl list_queues`/Management UI, khác callback queue thật.
- Với Direct Reply-To, `mandatory=true` ở responder **không** chứng minh requester còn online: broker có thể coi reply là routed mà sau đó vẫn drop.

**Tuyệt đối không thay tên callback queue trong mã mẫu bằng `amq.rabbitmq.reply-to` rồi giữ `autoAck=false`**, vì đó là protocol vi phạm yêu cầu Direct Reply-To. Mã lab dùng **queue thật** với hai channels riêng.

### 3.2. Request–reply có phù hợp với công việc dài không?

Nếu tác vụ mất hàng phút, trong khi HTTP/RPC caller chỉ chờ vài giây, thường thích hợp hơn:

1. Producer publish command với `jobId` và nhận xác nhận đã tiếp nhận (nếu cần).
2. Worker thực hiện job bất đồng bộ, ghi trạng thái bền vững vào database.
3. Client polling endpoint hoặc subscribe event hoàn thành.
4. Dùng workflow/cancellation/idempotency cho job dài, không giữ RPC caller chờ vô hạn.

Bài này cố ý tạo `slow` ~4 giây và timeout 1,5 giây để **thấy một giới hạn của RPC**, không phải khuyến nghị đặt deadline 1,5 giây cho mọi ứng dụng.

## 4. Chuẩn bị môi trường lab

Sử dụng Java 17+, Maven 3.9+ hoặc tương thích, Docker Engine với Compose, và một terminal/IDE. Dùng ảnh Docker RabbitMQ có Management plugin; ví dụ cố định để tái hiện:

- RabbitMQ image `rabbitmq:4.4.1-management`.
- Java AMQP client `com.rabbitmq:amqp-client:5.38.0`.
- SLF4J Simple `org.slf4j:slf4j-simple:2.0.17`.
- Maven Compiler plugin `3.14.1` và Shade plugin `3.6.1`.

Đây là phiên bản **minh họa lab**, không phải khẳng định mọi production nên dùng đúng các bản đó. Nếu repository/plugin cache không có version đó, dùng phiên bản được tổ chức phê duyệt và kiểm thử Java API tương thích.

### 4.1. Cấu trúc dự án mẫu

```text
rabbitmq-rpc-timeout-lab/
├── compose.yaml
├── pom.xml
└── src/main/java/edu/lab/rabbitmq/RpcLab.java
```

Trên Linux/macOS có thể tạo folder bằng:

```bash
mkdir -p rabbitmq-rpc-timeout-lab/src/main/java/edu/lab/rabbitmq
cd rabbitmq-rpc-timeout-lab
```

PowerShell có thể tạo cùng cấu trúc bằng `New-Item`. Toàn bộ mã bên dưới là **nội dung hướng dẫn để người học copy**, nhiệm vụ soạn bài **không tạo thêm file dự án** ngoài Markdown/YAML đã được giao.

## 5. Docker Compose: broker cục bộ không phơi ra Internet

Tạo `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-rpc-timeout-lab
    hostname: rabbitmq-rpc-timeout-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rpc_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rpc_lab_data:
```

Đây là **lab một node**: queue quorum trên một node không có node-level high availability. Port 5672 là AMQP không TLS, chỉ bind loopback. Tài khoản `lab/labpass` không dùng bên ngoài lab; production cần AMQPS, Secret và user least privilege.

Khởi động:

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-rpc-timeout-lab rabbitmq-diagnostics -q ping
```

Mở `http://127.0.0.1:15672`, đăng nhập `lab / labpass`. Nếu container chưa healthy, đọc `docker compose logs --tail=100 rabbitmq`. Không tạo topology khi broker khởi động lỗi hoặc khi port mapping trùng với instance quan trọng khác.

## 6. Cấu hình Maven

Tạo `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>edu.lab.rabbitmq</groupId>
  <artifactId>rabbitmq-rpc-timeout-lab</artifactId>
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
            <goals><goal>shade</goal></goals>
            <configuration>
              <transformers>
                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>edu.lab.rabbitmq.RpcLab</mainClass>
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

`maven-shade-plugin` tạo executable JAR chạy với `java -jar`. Người học có thể chọn version khác nếu cần tương thích security policy, nhưng nên giữ **một bộ version cố định trong từng lần lab** để log và kết quả so sánh có ý nghĩa.

## 7. Viết mã Java: một ứng dụng, ba chế độ

Tạo file `src/main/java/edu/lab/rabbitmq/RpcLab.java`. Đây là **một class Java đầy đủ**, không cần Spring, hỗ trợ:

- `setup`: tạo request quorum queue, direct DLX và DLQ của lab.
- `server`: chạy responder, xử lý `fast`, `error` hoặc `slow`, copy `correlationId` vào reply, rồi ACK request.
- `client`: tạo exclusive callback queue, gửi **ba request có ID khác nhau**; timeout bằng scheduler, nhận diện late reply bằng state machine atomically.
- `status`: đọc số Ready và consumers qua AMQP passive queue declare.

### 7.1. Mã nguồn đầy đủ

```java
package edu.lab.rabbitmq;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class RpcLab {
    private static final String REQUESTS = "lab.rpc.requests";
    private static final String DLX = "lab.rpc.dlx";
    private static final String FAILED = "lab.rpc.failed";
    private static final String FAILED_KEY = "rpc.failed";
    private static final long REPLY_TIMEOUT_MS = 1_500L;

    private RpcLab() {}

    private enum Phase {
        PENDING, REPLIED, TIMED_OUT, UNROUTABLE, SEND_UNCERTAIN
    }

    private record Reply(String type, String text) {}

    private static final class CallState {
        final String correlationId;
        final AtomicReference<Phase> phase =
                new AtomicReference<>(Phase.PENDING);
        final CompletableFuture<Reply> result =
                new CompletableFuture<>();

        CallState(String correlationId) {
            this.correlationId = correlationId;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            usage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        // Dùng secret/TLS trên production; URI này chỉ dành cho localhost.
        factory.setUri(System.getenv().getOrDefault(
                "AMQP_URI", "amqp://lab:labpass@127.0.0.1:5672/%2F"));
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        // Java Client thuần. Không bật song song với recovery của Spring.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        switch (args[0]) {
            case "setup" -> {
                try (Connection c = factory.newConnection("rpc-setup");
                     Channel ch = c.createChannel()) {
                    setup(ch);
                }
            }
            case "server" -> runServer(factory);
            case "client" -> runClient(factory);
            case "status" -> {
                try (Connection c = factory.newConnection("rpc-status");
                     Channel ch = c.createChannel()) {
                    status(ch);
                }
            }
            default -> usage();
        }
    }

    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
                FAILED, true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueBind(FAILED, DLX, FAILED_KEY);

        ch.queueDeclare(
                REQUESTS, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", FAILED_KEY));

        log("SETUP_OK", "-",
                "request queue=" + REQUESTS
                + ", failed queue=" + FAILED);
        log("NOTICE", "-",
                "single-node quorum in this lab does NOT provide HA");
    }

    private static void runServer(ConnectionFactory factory)
            throws Exception {
        try (Connection connection =
                     factory.newConnection("rpc-responder");
             Channel ch = connection.createChannel()) {

            ch.basicQos(1); // Tuần tự, dễ thấy head-of-line blocking.
            ch.confirmSelect();

            // Phản hồi gửi tới callback queue đã biến mất có thể
            // bị mandatory return; server vẫn phải log và đối soát.
            ch.addReturnListener(
                (code, reason, exchange, routingKey, props, body) ->
                    log("REPLY_RETURNED",
                        props.getCorrelationId(),
                        "code=" + code + " reason=" + reason
                        + " callback=" + routingKey));

            DeliverCallback responder = (consumerTag, delivery) ->
                    handleRequest(ch, delivery);

            ch.basicConsume(
                REQUESTS, false,
                responder,
                consumerTag ->
                    log("SERVER_CANCELLED", "-",
                        "consumerTag=" + consumerTag));

            log("SERVER_STARTED", "-",
                    "prefetch=1; Ctrl+C to stop server");
            // Chạy trong terminal tương tác; Ctrl+C kết thúc.
            new CountDownLatch(1).await();
        }
    }

    private static void handleRequest(
            Channel ch, Delivery delivery)
            throws java.io.IOException {
        long tag = delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties request = delivery.getProperties();
        String cid = request.getCorrelationId();
        String replyTo = request.getReplyTo();
        String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        log("REQUEST_RECEIVED", cid,
                "payload=" + body
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        // Lab chỉ dùng queue do broker đặt tên "amq.gen-...".
        // Đừng publish đến replyTo tùy ý từ nguồn không tin cậy.
        if (cid == null || cid.isBlank()
                || replyTo == null
                || !replyTo.startsWith("amq.gen-")) {
            log("INVALID_REQUEST", cid,
                    "missing/unsafe correlationId or replyTo");
            ch.basicNack(tag, false, false);
            return;
        }

        String type;
        String response;
        try {
            if ("slow".equals(body)) {
                log("BUSINESS_STARTED", cid, "sleeping 4000ms");
                Thread.sleep(4_000);
                type = "OK";
                response = "SLOW_COMPLETED";
            } else if ("error".equals(body)) {
                type = "ERROR";
                response = "INVALID_INPUT_SIMULATED";
            } else if ("fast".equals(body)) {
                type = "OK";
                response = "FAST_COMPLETED";
            } else {
                type = "ERROR";
                response = "UNKNOWN_COMMAND";
            }
            log("BUSINESS_FINISHED", cid, "result=" + response);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            ch.basicNack(tag, false, false); // DLQ lab.
            return;
        }

        AMQP.BasicProperties replyProps =
                new AMQP.BasicProperties.Builder()
                    .correlationId(cid)
                    .type(type)
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .deliveryMode(1) // Callback queue không durable.
                    .build();

        // Publish và chờ confirm trước khi ACK request.
        // Confirm không chứng minh requester đã consume reply.
        try {
            ch.basicPublish(
                "", replyTo, true,
                replyProps,
                response.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(5_000);
            log("REPLY_PUBLISH_CONFIRMED", cid,
                    "target=" + replyTo
                    + " (NOT proof of client reception)");
        } catch (Exception publishFailure) {
            log("REPLY_PUBLISH_FAILED", cid,
                    publishFailure.getClass().getSimpleName());
            // Có thể gây redelivery/duplicate request. Chỉ lab.
            // Không requeue ngay vô hạn; đẩy DLQ để điều tra.
            ch.basicNack(tag, false, false);
            return;
        }

        // Lưu ý: callback queue có thể đã biến mất,
        // nhưng request được ACK vẫn có thể là lựa chọn
        // hợp lệ với work thực sự đã hoàn tất trong lab.
        ch.basicAck(tag, false);
        log("REQUEST_ACKED", cid, "tag=" + tag);
    }

    private static void runClient(ConnectionFactory factory)
            throws Exception {

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor(r -> {
                    Thread t = new Thread(r, "rpc-timeout-scheduler");
                    t.setDaemon(true);
                    return t;
                });

        ConcurrentMap<String, CallState> calls =
                new ConcurrentHashMap<>();

        try (Connection connection =
                     factory.newConnection("rpc-requester");
             Channel publishCh = connection.createChannel();
             Channel replyCh = connection.createChannel()) {

            // Một callback queue thật per requester process:
            // server-named, non-durable, exclusive, auto-delete.
            String callbackQueue = replyCh.queueDeclare(
                "", false, true, true, null).getQueue();
            log("CALLBACK_CREATED", "-",
                    "queue=" + callbackQueue);

            // Reply consumer trên channel riêng, manual ACK cho
            // cả response hợp lệ, late và unknown.
            replyCh.basicConsume(
                callbackQueue, false,
                (consumerTag, delivery) ->
                    onReply(replyCh, calls, delivery),
                consumerTag ->
                    log("REPLY_CONSUMER_CANCELLED", "-",
                        "tag=" + consumerTag));

            publishCh.confirmSelect();
            publishCh.addReturnListener(
                (code, reason, exchange, routingKey, props, body) -> {
                    String cid = props.getCorrelationId();
                    CallState state = calls.get(cid);
                    if (state != null &&
                            state.phase.compareAndSet(
                                Phase.PENDING, Phase.UNROUTABLE)) {
                        state.result.completeExceptionally(
                            new IllegalStateException(
                                "request could not be routed"));
                    }
                    log("REQUEST_RETURNED", cid,
                        "code=" + code + " reason=" + reason);
                });

            // Mỗi call có correlationId và timeout độc lập.
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "fast");
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "error");
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "slow");

            // QUAN TRỌNG: giữ requester sống sau deadline của slow
            // để late reply có thể tới callback queue và được log.
            log("CLIENT_OBSERVING", "-",
                "keeping reply consumer open for 7 seconds");
            Thread.sleep(7_000);

            for (CallState state : calls.values()) {
                log("FINAL_STATE", state.correlationId,
                    state.phase.get().name());
            }
            log("CLIENT_EXIT", "-",
                "callback queue will disappear on disconnect");
        } finally {
            scheduler.shutdownNow();
        }
    }

    private static void sendCall(
            Channel publishCh,
            ScheduledExecutorService scheduler,
            ConcurrentMap<String, CallState> calls,
            String callbackQueue,
            String payload) throws Exception {

        String cid = UUID.randomUUID().toString();
        CallState state = new CallState(cid);
        calls.put(cid, state);

        state.result.whenComplete((reply, error) -> {
            if (error != null) {
                log("CALL_TERMINATED_WITH_ERROR", cid,
                    error.getClass().getSimpleName());
            } else {
                log("ERROR".equals(reply.type())
                        ? "REPLY_ERROR" : "REPLY_OK",
                    cid, "payload=" + reply.text());
            }
        });

        // Timeout và reply xử lý đua bằng CAS PENDING -> final.
        scheduler.schedule(() -> {
            if (state.phase.compareAndSet(
                    Phase.PENDING, Phase.TIMED_OUT)) {
                log("TIMEOUT", cid,
                    "deadline=" + REPLY_TIMEOUT_MS + "ms");
                state.result.completeExceptionally(
                    new TimeoutException("reply deadline exceeded"));
            }
        }, REPLY_TIMEOUT_MS, TimeUnit.MILLISECONDS);

        AMQP.BasicProperties requestProps =
                new AMQP.BasicProperties.Builder()
                    .correlationId(cid)
                    .messageId(cid)
                    .replyTo(callbackQueue)
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .deliveryMode(2) // Request vào durable quorum queue.
                    .build();

        log("REQUEST_SENT", cid,
            "payload=" + payload + " replyTo=" + callbackQueue);

        // Default exchange route trực tiếp theo tên request queue.
        publishCh.basicPublish(
            "", REQUESTS, true, requestProps,
            payload.getBytes(StandardCharsets.UTF_8));

        try {
            publishCh.waitForConfirmsOrDie(5_000);
            log("REQUEST_CONFIRM_ACK", cid,
                "broker confirmed publish");
        } catch (Exception ex) {
            if (state.phase.compareAndSet(
                    Phase.PENDING, Phase.SEND_UNCERTAIN)) {
                state.result.completeExceptionally(ex);
            }
            log("REQUEST_PUBLISH_UNCERTAIN", cid,
                "retry requires stable business ID and outbox");
        }
    }

    private static void onReply(
            Channel replyCh,
            ConcurrentMap<String, CallState> calls,
            Delivery delivery) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        String cid = delivery.getProperties().getCorrelationId();
        String type = delivery.getProperties().getType();
        String payload = new String(
            delivery.getBody(), StandardCharsets.UTF_8);

        CallState state = calls.get(cid);
        if (state == null) {
            log("UNKNOWN_REPLY", cid, "payload=" + payload);
        } else if (state.phase.compareAndSet(
                Phase.PENDING, Phase.REPLIED)) {
            log("REPLY_MATCHED", cid, "type=" + type);
            state.result.complete(new Reply(type, payload));
        } else if (state.phase.get() == Phase.TIMED_OUT) {
            // KHÔNG complete future lần nữa, KHÔNG phục hồi caller.
            log("LATE_REPLY", cid,
                "ignored after timeout; payload=" + payload);
        } else {
            log("DUPLICATE_OR_UNEXPECTED_REPLY", cid,
                "phase=" + state.phase.get());
        }

        // ACK late/unknown reply để không tích tụ callback queue.
        // Không ảnh hưởng kết quả request hoặc ACK của responder.
        replyCh.basicAck(tag, false);
    }

    private static void status(Channel ch) throws Exception {
        AMQP.Queue.DeclareOk request =
                ch.queueDeclarePassive(REQUESTS);
        AMQP.Queue.DeclareOk failed =
                ch.queueDeclarePassive(FAILED);
        log("REQUEST_QUEUE", "-",
            "ready=" + request.getMessageCount()
            + ", consumers=" + request.getConsumerCount());
        log("FAILED_QUEUE", "-",
            "ready=" + failed.getMessageCount());
        log("STATUS_NOTE", "-",
            "passive declare shows ready, not Unacked");
    }

    private static void log(
            String stage, String cid, String detail) {
        System.out.printf("%s | %-30s | cid=%s | %s%n",
            Instant.now(), stage, cid, detail);
    }

    private static void usage() {
        System.out.println("""
            Usage:
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar setup
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
            """);
    }
}
```

### 7.2. Cách lớp Java tách rõ trách nhiệm

**`setup`** chỉ tạo topology ở lab; `server` và `client` không tự redeclare queue, giúp nhìn rõ lỗi khi chưa khởi tạo. Queue `lab.rpc.requests` là quorum queue durable cho requests, còn callback queue là **exclusive classic queue tạm** được tạo khi client chạy.

**`server`** consume requests với `autoAck=false`, xử lý payload, publish reply và đợi confirm rồi mới ACK request. Với business error dự kiến (`error`), responder **trả một reply type ERROR rồi ACK request**, không NACK vô hạn. Với request metadata sai hoặc publish reply thất bại, ví dụ gửi request vào DLQ để điều tra; production phải phân loại transient/permanent và bounded retry cụ thể.

**`client`** có hai channels trên cùng connection: một cho publish requests và một cho consume callback queue. Các callbacks ACK reply đúng channel của chúng; không dùng `deliveryTag` giữa hai channels. State của từng call nằm trong `ConcurrentHashMap` và dùng `AtomicReference.compareAndSet`, nên timeout và reply không thể đồng thời giành quyền chuyển `PENDING` thành hai kết quả khác nhau.

### 7.3. Vì sao giữ CallState sau TIMEOUT?

Nếu ngay sau timeout ta xóa `correlationId` khỏi mọi map, reply tới trễ sẽ chỉ có vẻ như “không biết gửi từ đâu”. Trong lab, trạng thái `TIMED_OUT` được giữ cho đến khi client kết thúc sau bảy giây; khi reply đến, callback ghi `LATE_REPLY` và ACK reply mà **không làm thay đổi future đã timeout**.

Trong production, **không giữ CallState vô hạn**: cần TTL cleanup, giới hạn số pending calls, metrics late/unknown, và một state/tombstone bounded theo thời gian. Nếu caller restart thì bảng RAM biến mất; muộn hơn nữa reply có thể bị loại như unknown hoặc mất cùng callback queue.

### 7.4. Hai điểm không nên hiểu sai trong mã lab

- `waitForConfirmsOrDie(5_000)` xác nhận broker đã xử lý publish, **không** có nghĩa đối tác RPC đã xử lý xong. Callback queue biến mất giữa publish và delivery vẫn có thể mất reply.
- Có cửa sổ race hẹp quanh publish confirm/timeout: nếu confirm đến sau caller deadline, người dùng có thể nhận `TIMEOUT` trước khi thấy log `REQUEST_CONFIRM_ACK`. Đây là hành vi phù hợp với deadline; không cố sửa bằng cách gọi RPC success sau timeout.

**Giới hạn quan trọng:** Để dễ đọc, mã lab không có database/outbox, cancel task đang chạy, metric registry, TTL job state, schema validation nâng cao hay HA thật. Nó là chương trình giáo dục để minh họa protocol và deadline, không phải production-ready RPC gateway.

## 8. Build, chạy topology và mở responder

Mở ba terminal trong thư mục `rabbitmq-rpc-timeout-lab`. Trước tiên build executable JAR và tạo topology:

```bash
mvn -q -DskipTests package

java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar setup
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
```

Kỳ vọng:

```text
... | SETUP_OK       | cid=- | request queue=lab.rpc.requests, failed queue=lab.rpc.failed
... | NOTICE         | cid=- | single-node quorum in this lab does NOT provide HA
... | REQUEST_QUEUE  | cid=- | ready=0, consumers=0
... | FAILED_QUEUE   | cid=- | ready=0
```

Trên Management UI, kiểm tra:

- `lab.rpc.requests` và `lab.rpc.failed` đều là quorum queue.
- `lab.rpc.dlx` là direct exchange, binding `rpc.failed` tới `lab.rpc.failed`.
- Request queue có `x-dead-letter-exchange` và `x-dead-letter-routing-key` phù hợp.
- Cả hai nằm trong vhost `/`.
- Không có request cũ chưa xử lý trước khi bắt đầu bài đo.

**Terminal A:** Khởi động responder và giữ terminal này chạy:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
```

Ví dụ:

```text
... | SERVER_STARTED | cid=- | prefetch=1; Ctrl+C to stop server
```

Tại thời điểm này, `status` có thể cho thấy `consumers=1` trên request queue. Callback queue **chưa tồn tại**, vì requester chưa chạy.

### 8.1. Điều kiện “server chạy” không chỉ là có process Java

Xác minh responder có đăng ký consumer thật trong UI/CLI, và không bị exception vì sai vhost hoặc `ACCESS_REFUSED`. Chỉ có một responder subscription, `prefetch=1`; mỗi request được xử lý tuần tự để kết quả ở phần kế tiếp dễ đối chiếu.

### 8.2. Tránh áp dụng lại topology khác argument

Nếu `setup` báo `PRECONDITION_FAILED - inequivalent arg`, có thể queue cùng tên đã được declare với type khác. Trên broker lab disposable, kiểm kê queue rồi tái tạo môi trường theo phần cleanup; trên broker dùng chung, **không xóa queue để tránh lỗi**. Queue type và một số optional arguments là bất biến khi queue đã tồn tại.

## 9. Requester demo: OK, ERROR, TIMEOUT và LATE_REPLY

**Terminal B:** Sau khi responder đã chạy và không có backlog:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
```

Chương trình gửi ba requests `fast`, `error`, `slow` có các `correlationId` khác nhau, tất cả cùng một callback queue. Client giữ connection thêm bảy giây để bắt được reply đến muộn.

### 9.1. Log phía requester (rút gọn)

```text
... | CALLBACK_CREATED             | cid=-     | queue=amq.gen-...
... | REQUEST_SENT                 | cid=id-A  | payload=fast ...
... | REQUEST_CONFIRM_ACK          | cid=id-A  | broker confirmed publish
... | REQUEST_SENT                 | cid=id-B  | payload=error ...
... | REQUEST_CONFIRM_ACK          | cid=id-B  | broker confirmed publish
... | REQUEST_SENT                 | cid=id-C  | payload=slow ...
... | REQUEST_CONFIRM_ACK          | cid=id-C  | broker confirmed publish
... | REPLY_MATCHED                | cid=id-A  | type=OK
... | REPLY_OK                     | cid=id-A  | payload=FAST_COMPLETED
... | REPLY_MATCHED                | cid=id-B  | type=ERROR
... | REPLY_ERROR                  | cid=id-B  | payload=INVALID_INPUT_SIMULATED
... | TIMEOUT                      | cid=id-C  | deadline=1500ms
... | CALL_TERMINATED_WITH_ERROR   | cid=id-C  | TimeoutException
... | LATE_REPLY                   | cid=id-C  | ignored after timeout; payload=SLOW_COMPLETED
... | FINAL_STATE                  | cid=id-A  | REPLIED
... | FINAL_STATE                  | cid=id-B  | REPLIED
... | FINAL_STATE                  | cid=id-C  | TIMED_OUT
```

Các log dòng có thể đan xen do callback thread và timeout scheduler chạy riêng. `id-A/B/C` là **nhãn giải thích**, ID thực là UUID khác nhau. Nếu hệ thống quá chậm, `fast` và `error` cũng có thể timeout; khi đó dùng log timestamps và queue depth để điều tra, không cố sửa expected output cho khớp.

**Terminal A** sẽ có các dòng đại diện:

```text
... | REQUEST_RECEIVED          | cid=id-A | payload=fast ...
... | BUSINESS_FINISHED         | cid=id-A | result=FAST_COMPLETED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-A | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-A | tag=1

... | REQUEST_RECEIVED          | cid=id-B | payload=error ...
... | BUSINESS_FINISHED         | cid=id-B | result=INVALID_INPUT_SIMULATED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-B | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-B | tag=2

... | REQUEST_RECEIVED          | cid=id-C | payload=slow ...
... | BUSINESS_STARTED          | cid=id-C | sleeping 4000ms
... | BUSINESS_FINISHED         | cid=id-C | result=SLOW_COMPLETED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-C | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-C | tag=3
```

### 9.2. Tại sao `ERROR` vẫn có `FINAL_STATE=REPLIED`?

`REPLIED` là **trạng thái vận chuyển RPC**: requester đã nhận một reply đúng `correlationId`, đúng hạn. Body và `type=ERROR` cho biết **kết quả nghiệp vụ thất bại**. Trong ứng dụng thật nên tách ít nhất:

- `transportStatus = REPLIED / TIMED_OUT / PUBLISH_UNCERTAIN / UNROUTABLE`.
- `businessStatus = OK / VALIDATION_ERROR / NOT_FOUND / RETRYABLE_ERROR`.
- `businessRequestId` hoặc `operationId` để kiểm tra idempotency.

Đừng NACK request vô hạn chỉ vì nghiệp vụ trả lỗi validation dự kiến. Responder trong lab trả error reply và ACK request, tránh poison loop.

### 9.3. Timeout không tự xóa request khỏi RabbitMQ

Khi client log `TIMEOUT` cho `slow`:

1. Timeout scheduler đổi state `PENDING → TIMED_OUT`.
2. `CompletableFuture` được complete exceptionally.
3. Responder vẫn đang ngủ/xử lý `slow`.
4. Responder hoàn tất, publish `SLOW_COMPLETED` và ACK request.
5. Callback queue còn sống nên requester có thể nhận và log `LATE_REPLY`.
6. State đã là `TIMED_OUT`; callback **không** sửa thành `REPLIED`.

Đây là mục tiêu quan trọng nhất của bài: không để thread callback “lén” phục hồi một yêu cầu mà caller đã xử lý theo nhánh timeout, nhất là khi caller có thể đã retry hoặc hiển thị lỗi cho người dùng.

### 9.4. Publisher confirm không phải RPC reply

Khi requester nhận `REQUEST_CONFIRM_ACK`, RabbitMQ đã xử lý publish vào queue theo semantics xác nhận của broker. Nó không chứng minh server đã nhận hay tính xong. Câu trả lời chỉ xuất hiện khi reply callback khớp `correlationId`, và business success phải được hiểu từ nội dung reply/nguồn dữ liệu nghiệp vụ.

## 10. Race condition: reply tới đúng sát timeout

Hai threads có thể chạy gần như đồng thời:

```mermaid
flowchart TD
    P["State=PENDING"] --> R{"Ai CAS trước?"}
    R -->|"Reply callback"| OK["CAS PENDING→REPLIED"]
    R -->|"Timeout scheduler"| TO["CAS PENDING→TIMED_OUT"]
    OK --> U["Future complete(reply); timer không đổi state"]
    TO --> L["Future completeExceptionally(timeout); reply sau đó chỉ LATE_REPLY"]
```

**CAS** (`compareAndSet`) là cơ chế chuyển trạng thái nguyên tử. Với một `CallState`, chỉ **một bên** thắng trong việc chuyển khỏi `PENDING`. Bên thua không được hoàn tất future theo một kết quả trái ngược.

| Thứ tự thực tế | State cuối | Caller nhìn thấy |
| --- | --- | --- |
| Reply CAS trước timeout CAS | `REPLIED` | Reply hợp lệ |
| Timeout CAS trước reply CAS | `TIMED_OUT` | Timeout; late reply bị bỏ qua |
| Reply có CID không có trong map | Không có state | Log unknown; ACK để bỏ |
| Reply cùng CID tới lần thứ hai | `REPLIED` vẫn giữ | Log duplicate/unexpected |
| Request bị mandatory return | `UNROUTABLE` nếu CAS thắng | Lỗi route, không chờ vô hạn |
| Request confirm thất bại | `SEND_UNCERTAIN` nếu CAS thắng | Cần outbox/idempotency trước retry |

**Quan trọng:** “Reply đến trước thời điểm wall-clock deadline” và “reply callback được scheduler xử lý trước” không phải luôn đồng nghĩa vì thread scheduling/GC pauses. Lab dùng **first successful CAS** để tạo quyết định nhất quán trong một process. Production có thể dùng monotonic deadline (`System.nanoTime`) và policy nhận reply khi kiểm tra deadline, thay vì phụ thuộc thuần thứ tự scheduler.

### 10.1. Không giữ khóa quanh lệnh blocking trong callback

Response callback không nên:

- Chờ thêm một `CompletableFuture.get()` đang cần chính callback thread để hoàn thành.
- Chạy DB transaction nặng khi reply consumer còn nhiều messages.
- Khóa một map toàn cục trong lúc chờ RabbitMQ publish confirm.
- Gọi `basicAck` trên channel khác hoặc dùng stale delivery tags sau reconnect.

Trong mẫu, callback chỉ tìm state, CAS, log và ACK đúng reply channel. Các bước nghiệp vụ tiếp theo nên chạy trong executor riêng có giới hạn/tương quan trace phù hợp.

### 10.2. Vì sao xóa pending map ngay sau TIMEOUT có thể sai về observability?

Nếu chỉ gọi `pending.remove(cid)`, reply tới trễ bị log là unknown; ta mất dữ kiện phân biệt:

- Worker xử lý **xong sau deadline**, thường do dependency chậm.
- Một reply độc hại/sai metadata với ID chưa từng tồn tại.
- Một reply trùng từ redelivery/retry.
- Callback queue cũ còn message chưa ACK.

Lab giữ tombstone `TIMED_OUT` trong một khoảng ngắn. Production nên lưu **bounded tombstone** theo TTL/size, không lưu vô thời hạn và không đưa CID làm Prometheus label.

## 11. Kịch bản không có responder: timeout và reply sau khi client biến mất

Dừng responder ở Terminal A bằng `Ctrl+C` **trước khi chạy client**. Kiểm tra `status` cho thấy `consumers=0`:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
```

Client publish ba requests tới quorum queue, nhận publisher confirms, nhưng **không có worker** xử lý nên tất cả có thể `TIMEOUT` sau deadline. Sau bảy giây client đóng connection; exclusive callback queue bị xóa.

Giờ mới khởi động responder:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
```

Responder có thể nhận các requests còn Ready, xử lý và publish replies tới tên callback queue **đã biến mất**. Vì reply publish đặt `mandatory=true`, broker có thể gửi `basic.return NO_ROUTE`; log `REPLY_RETURNED` của server là bằng chứng callback queue không còn được route.

**Điều gì được chứng minh?**

- Timeout không lấy request đã durable khỏi request queue.
- Request vẫn có thể chạy **sau khi client đã trả lỗi/thoát**.
- Exclusive reply queue không giữ messages qua client disconnect.
- Publisher confirm ACK trên reply publish **không chứng minh** requester đã nhận (đặc biệt với Direct Reply-To).
- Nếu request có side effects, server phải có dedup/status ledger; không dựa vào việc reply gửi được hay không để quyết định chạy lại.

**Lưu ý thực hành:** Bài này để lại requests trong queue để responder xử lý sau. Khi muốn chạy lại thử nghiệm `fast/error/slow` với thời gian chính xác, đợi queue drain xong và kiểm tra `status`, hoặc reset **chỉ lab disposable** ở mục cleanup.

## 12. Late reply, duplicate reply, unknown reply: xử lý khác nhau

Cả ba loại đều có thể mang `correlationId`, nhưng ý nghĩa vận hành không giống nhau.

### 12.1. Late reply đã biết request

`CallState.phase=TIMED_OUT` và reply đến với cùng ID:

- Ghi log `LATE_REPLY` với thời gian quá hạn, requestId, responder name, latency (không chứa PII payload).
- ACK reply nếu dùng callback queue thật với manual ACK, tránh giữ Unacked vô hạn.
- **Không complete future lần nữa**, không gọi callback nghiệp vụ vốn đã timeout.
- Nếu business effect đã được commit bên server, đưa event tới reconciliation workflow.
- Không coi việc ACK reply là bằng chứng RPC có “thành công đúng hạn”.

### 12.2. Duplicate reply sau khi call đã thành công

`CallState.phase=REPLIED` nhưng có reply cùng `correlationId`:

- Log `DUPLICATE_OR_UNEXPECTED_REPLY`, ACK/discard ở callback queue.
- Không gọi business handler hai lần.
- Tìm nguyên nhân: server publish reply rồi crash **trước ACK request**, request redeliver và server reply lần nữa; hoặc client/retry bug.
- Giữ một kết quả đã chấp nhận theo business requestId/operationId, không dựa duy nhất vào reply count.

### 12.3. Unknown reply

Không tìm thấy ID trong state map:

- Có thể là response cho call quá cũ đã cleanup tombstone.
- Có thể là message injected, correlationId mất/đổi, hoặc responder sai routing.
- Không “đoán” caller dựa vào body, routingKey, thứ tự request hay timestamp.
- ACK/discard trên **callback queue lab**, nhưng tăng metric unknown rate và điều tra khi bất thường.
- Đừng log toàn bộ payload nhạy cảm ra stdout/Prometheus.

### 12.4. Cửa sổ rủi ro nếu response tới rất muộn

Với callback queue exclusive, khi client exit, queue biến mất, nên **không còn nơi nhận late reply**. Nếu dùng **named durable reply queue**, late replies có thể tích tụ qua nhiều giờ và phải có:

- Consumer idempotent + dedup theo ID.
- TTL và dead-letter/retention phù hợp.
- Correlation state lưu bền vững, hoặc orphan-review workflow.
- ACL ngăn service khác publish replies giả.
- Replay/cutover semantics cho consumer mới.

Không chuyển từ callback queue tạm sang durable chỉ để “chữa timeout” khi chưa thiết kế lưu trạng thái caller và garbage collection.

## 13. ACK request, publisher confirms và hậu quả retry

Request–reply có **nhiều lần ACK** độc lập:

| Bước | Bên phát | Ý nghĩa |
| --- | --- | --- |
| Publisher confirm request | Broker → Requester | Broker xác nhận publish request |
| Consumer ACK request | Responder → Broker | Request đã được responder xác nhận delivery |
| Publisher confirm reply | Broker → Responder | Broker xác nhận publish reply |
| Consumer ACK reply (queue thật) | Requester → Broker | Reply delivery đã được requester xác nhận |
| Business completion | Service DB/ledger | Side effect đã commit theo hợp đồng nghiệp vụ |

**Không dùng một ACK để suy luận các ACK còn lại.** Mã responder cố ý chờ confirm khi publish reply trước khi ACK request, nhưng vẫn tồn tại cửa sổ crash:

```mermaid
sequenceDiagram
    participant Q as Request queue
    participant W as Responder
    participant R as Reply queue
    Q->>W: deliver(req-101)
    W->>W: Commit business side effect
    W->>R: publish reply(req-101)
    R-->>W: Publisher confirm ACK
    Note over W,Q: Responder crash trước ACK request
    Q->>W: Redeliver req-101 sau restart
    W->>R: Có thể publish reply lần hai
    Note over R: Requester cần nhận diện duplicate
```

Nếu business side effect là **tính phí thẻ**, không được charge lại khi request redeliver. Dùng `businessRequestId` bất biến và idempotency key ở DB/payment API. Reply correlationId có thể mới trên lần retry của requester, trong khi **businessRequestId phải giữ nguyên**.

### 13.1. Retry cần hai loại ID khác nhau

Ví dụ:

```text
Business operation: businessRequestId = order-2026-0007
RPC attempt 1:      correlationId = rpc-a1  -> TIMEOUT
RPC attempt 2:      correlationId = rpc-a2  -> REPLY_OK

Responder có thể nhận CẢ HAI attempts.
Idempotency ledger phải xử lý businessRequestId chỉ một lần.
Reply của attempt 1 không được đánh dấu thành success của attempt 2.
```

`correlationId` để **ghép reply với một attempt**, không phải thay thế idempotency key nghiệp vụ. Code lab dùng `correlationId` làm cả `messageId` vì mỗi call chỉ là phép biến đổi chuỗi không có side effect. Khi chuyển production cần tách hai trường.

### 13.2. Request TTL không phải cancel token

Có thể cấu hình expiration/TTL để loại request chưa được giao quá hạn ở queue. Nhưng một request đã được responder nhận và đang xử lý sẽ **không** tự bị hủy chỉ vì TTL elapsed. Broker `consumer acknowledgement timeout` cũng không phải công cụ an toàn để rollback DB transaction.

Nếu cần cancel, hãy xây dựng **cancellation protocol** độc lập:

1. Requester gửi cancel command với `businessRequestId` và revision/epoch.
2. Responder kiểm tra cancellation/lease trước các side effects.
3. Xử lý race giữa commit/cancel bằng transaction hoặc state machine.
4. Requester nhận trạng thái `CANCELLED` chỉ khi có bằng chứng thực sự, không vì đã phát cancel.

Trong workflow dài, job ID + status endpoint thường phù hợp hơn RPC blocking.

## 14. So sánh bằng thực nghiệm với Direct Reply-To

Bài lab chính dùng callback queue thật vì cần quan sát reply đến muộn. Với workload có rất nhiều RPC clients, RabbitMQ còn cung cấp **Direct Reply-To**.

### 14.1. Luồng AMQP 0-9-1 tối giản

Trong Direct Reply-To, requester phải consume pseudo queue bằng **no-ack** và publish request trên **cùng channel/connection**:

```java
// PSEUDOCODE minh họa ràng buộc protocol, không phải lệnh
// thay thế nguyên file RpcLab.java ở mục 7.
try (Connection conn = factory.newConnection();
     Channel channel = conn.createChannel()) {

    String cid = java.util.UUID.randomUUID().toString();

    // Direct Reply-To yêu cầu autoAck=true trên pseudo queue.
    channel.basicConsume(
        "amq.rabbitmq.reply-to",
        true,
        (tag, delivery) -> {
            String replyCid =
                delivery.getProperties().getCorrelationId();
            if (cid.equals(replyCid)) {
                System.out.println("Reply matched: " + replyCid);
            }
        },
        tag -> {});

    AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
            .replyTo("amq.rabbitmq.reply-to")
            .correlationId(cid)
            .build();

    // PHẢI publish request trên cùng channel như basicConsume.
    channel.basicPublish(
        "", "lab.rpc.requests", props,
        "fast".getBytes(java.nio.charset.StandardCharsets.UTF_8));

    Thread.sleep(1_000); // Chỉ để demo, không xử lý deadline thật.
}
```

Đoạn trên không tự triển khai timeout hoặc retry; nó minh họa **sự khác biệt về protocol**. Phải sử dụng callback/lifecycle trong ứng dụng thật. Với Direct Reply-To, không tạo callback queue thật tên `amq.rabbitmq.reply-to`; đó là pseudo queue do RabbitMQ triển khai.

### 14.2. Direct Reply-To xử lý late reply thế nào?

- Nếu requester vẫn nối mạng và chưa hủy consumer, một reply muộn có thể đến; ứng dụng vẫn phải đối chiếu `correlationId` và deadline.
- Nếu requester disconnect hoặc không thể nhận, reply có thể **bị drop** vì Direct Reply-To **không buffer/persist**.
- `mandatory=true` trong publish reply tới địa chỉ opaque `amq.rabbitmq.reply-to.*` **không bảo đảm phát hiện requester đã đi**; broker coi địa chỉ pseudo queue là routed ở bước routing.
- Không có queue thật để kiểm tra `Ready`/`Unacked` trong UI.
- Khi mất reply, requester phải quyết định retry an toàn dựa trên business operation ID, không suy server chưa làm việc.

### 14.3. Vì sao không dùng Direct Reply-To cho mọi trường hợp?

| Yêu cầu | Direct Reply-To | Named callback queue thật |
| --- | --- | --- |
| Không tạo queue metadata cho từng requester | Tốt | Cần queue thật |
| Nhiều clients tạo/ngắt kết nối nhanh | Phù hợp | Tốn queue metadata hơn |
| Reply phải được buffer qua disconnect | **Không** | Có thể, nếu queue durable/non-exclusive và có thiết kế phù hợp |
| Đo reply backlog bằng Management UI | **Không** | Có thể |
| Consumer manual ACK reply | **Không**; phải no-ack | Có thể |
| Reply at-least-once | **Không** | Có thể thiết kế trên durable queue, nhưng còn cần confirms/ACK/recovery |
| RPC throughput rất cao tới một requester | Có thể bị drop nếu không đủ năng lực nhận | Real queue có buffer, capacity phải đo |
| Quan sát late reply khi client còn sống | Có, nếu requester còn kết nối | Có |

**Kết luận:** Direct Reply-To là một **lựa chọn hiệu suất/chi phí metadata** với semantics at-most-once, không phải phép thay thế an toàn cho durable reply queue trong workload không được phép mất reply.

## 15. Xây request–reply bằng Spring AMQP

Spring AMQP tích hợp sẵn `RabbitTemplate.convertSendAndReceive(...)` và `@RabbitListener`. Framework thường dùng **Direct Reply-To theo mặc định** nếu RabbitMQ hỗ trợ và bạn không cấu hình reply queue cố định.

### 15.1. Ví dụ cấu hình Spring Boot

Phần này là **một ứng dụng Spring Boot riêng**, không nằm trong JAR Java thuần phía trên. Cần `spring-boot-starter-amqp` và một Application class/Spring context do dự án cung cấp.

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab
    password: LAB_ONLY_FROM_SECRET
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 1
        concurrency: 1
```

Mật khẩu minh họa không phải giá trị production. Trong deployment thật, dùng TLS, secrets và account chỉ có quyền cần thiết; không sử dụng `lab` trên broker dùng chung.

Định cấu hình timeout cho `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RpcConfiguration {
    @Bean
    RabbitTemplate rpcTemplate(ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setReplyTimeout(1_500); // ms, ví dụ lab.
        template.setMandatory(true);
        return template;
    }
}
```

**Lưu ý phiên bản:** Với `RabbitTemplate` đồng bộ, mặc định `replyTimeout` theo tài liệu Spring AMQP hiện hành là **5 giây**, phương thức `convertSendAndReceive` sẽ trả `null` khi hết hạn. Với `AsyncRabbitTemplate`, timeout có thể hoàn tất future bằng `AmqpReplyTimeoutException`; đó là **API khác** và không nên nhầm hành vi.

### 15.2. Requester đồng bộ bằng RabbitTemplate

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShippingRpcClient {
    private final RabbitTemplate rpcTemplate;

    public ShippingRpcClient(RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String ask(String command) {
        Object reply = rpcTemplate.convertSendAndReceive(
            "", "lab.rpc.requests", command);

        if (reply == null) {
            // UNKNOWN outcome: server có thể đã xử lý xong.
            throw new IllegalStateException(
                "RPC timed out; investigate/reconcile business request");
        }

        return reply.toString();
    }
}
```

Trong Spring, template xử lý `replyTo`/correlation của call. Nếu không cấu hình reply queue cố định và broker hỗ trợ, Direct Reply-To thường được dùng; không tự khai báo `amq.rabbitmq.reply-to`.

**Một return `null` không phải cơ sở để tạo phí vận chuyển/lệnh thanh toán mới bằng ID khác.** Caller phải giữ business operation ID ổn định nếu retry hoặc chuyển sang status-query workflow.

### 15.3. Responder Spring AMQP tự reply

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingRpcResponder {
    @RabbitListener(queues = "lab.rpc.requests")
    public String reply(String command) {
        return switch (command) {
            case "fast" -> "FAST_COMPLETED";
            case "slow" -> {
                try {
                    Thread.sleep(4_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Interrupted", e);
                }
                yield "SLOW_COMPLETED";
            }
            case "error" -> "INVALID_INPUT_SIMULATED";
            default -> "UNKNOWN_COMMAND";
        };
    }
}
```

Khi listener trả một giá trị, Spring AMQP dùng reply metadata trong request để gửi response theo cơ chế request–reply. Nếu request không có `replyTo` và responder cần reply, framework có thể báo lỗi tương ứng; cần validate contract.

**Spring `AcknowledgeMode.AUTO` không phải AMQP `autoAck=true`.** Nó là cơ chế container ACK request khi listener xử lý thành công theo configuration; reply thực tế, transaction boundary và exception handling cần kiểm thử trên version được sử dụng.

### 15.4. Late reply trong Spring AMQP

Theo tài liệu Spring AMQP:

- `RabbitTemplate` quản lý correlation và timeout cho các synchronous `sendAndReceive`/`convertSendAndReceive` calls.
- Với Direct Reply-To, Spring dùng `DirectReplyToMessageListenerContainer` (các bản mới) để tái sử dụng consumers thay vì tạo một consumer mới cho từng call.
- Reply đến muộn sau timeout không được ghép sang **một caller khác**; framework có xử lý/logging cho unmatched hoặc late replies.
- Có thể cấu hình `replyErrorHandler` để quan sát failed reply deliveries như late replies hoặc missing correlation header trong cấu hình phù hợp; exception chứa failed message.
- Khi dùng **fixed reply queue** có DLX, Spring có thể reject late reply và đưa vào dead-letter nếu topology đúng.
- Không tự tạo thêm reply listener container cho Direct Reply-To nếu framework đang quản lý nó.

**Điểm phân biệt:** Trong mã Java thuần của mục 7, ta tự viết `CallState` và deadline. Với Spring AMQP, framework giúp correlation/timeout, nhưng **không tạo business idempotency**, cũng không hủy task ở responder khi caller timeout.

### 15.5. Khi nào AsyncRabbitTemplate phù hợp?

`AsyncRabbitTemplate` trả future để ứng dụng không block thread chờ reply; thích hợp nếu nhiều RPC đang pending hoặc yêu cầu parallel composition. Tuy nhiên:

- Cần bounded in-flight count và backpressure.
- Timeout phải được xử lý rõ, không giữ futures mãi.
- Mất connection/Direct Reply-To vẫn có thể làm mất reply.
- Khi future timeout, responder có thể tiếp tục làm việc.
- Caller cần idempotency/reconciliation để retry nghiệp vụ.

Không sử dụng `CompletableFuture.orTimeout` trên một lời gọi mà không hiểu callback/framework có còn nhận late reply không; timeout của future **không phải** cancel transaction downstream.

## 16. Durable reply, idempotency và những việc cần thêm cho production

Nếu kết quả RPC bắt buộc phải truy vấn được sau requester restart, mô hình `exclusive+autoDelete` không đủ. Một giải pháp bền vững thường cần:

### 16.1. Server-side operation ledger

Ví dụ schema khái niệm:

```sql
CREATE TABLE rpc_operations (
    business_request_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(24) NOT NULL,
    result_payload TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE requester_outbox (
    business_request_id VARCHAR(100) NOT NULL,
    attempt_id VARCHAR(100) NOT NULL PRIMARY KEY,
    payload TEXT NOT NULL,
    status VARCHAR(24) NOT NULL
);
```

Khi một request đến:

1. Validate schema, auth và `businessRequestId`.
2. Transactionally claim operation key. Nếu đã `COMPLETED`, **trả lại kết quả đã lưu** cho attempt hiện tại mà không lặp side effect.
3. Nếu operation còn `RUNNING`, trả trạng thái in-progress hoặc hướng dẫn query status; không tự chạy hai workers.
4. Khi commit business effect, cập nhật ledger/result trong cùng transaction phù hợp.
5. Publish reply với **correlationId của attempt hiện tại**.
6. Nếu reply mất, requester có thể gửi attempt mới với **businessRequestId cũ** hoặc query status.
7. Không loại result store chỉ vì RPC caller đã timeout.

Điều này bảo vệ khỏi kiểu failure: worker hoàn tất việc nhưng crash trước khi gửi/ACK reply; RabbitMQ redeliver request và ứng dụng xử lý lặp.

### 16.2. Yêu cầu đối với reply queue bền vững

| Vấn đề | Thiết kế cần |
| --- | --- |
| Restart requester | Named durable reply queue và consumer khôi phục |
| Reply tồn lâu không còn caller | Retention/TTL, orphan review hoặc DLQ phù hợp |
| Duplicate reply | Dedup theo attempt ID/business ID và terminal state |
| Thứ tự nhiều phản hồi | Định nghĩa ordering riêng nếu business cần; RPC không mặc nhiên global order |
| Cross-team security | Vhost permissions, reply routing allowlist, TLS, không tin `replyTo` tùy ý |
| Broker/cluster mất node | Quorum/durability, publisher confirms, capacity N-1 |
| End-to-end exactly-once | Idempotency/DB transaction/ledger, không chỉ broker ACK |
| Timeout và retry | Exponential backoff, jitter, retry budget, circuit breaker |
| Sự cố reply publish | Outbox/retry hoặc retained result + status query |
| Theo dõi | Pending, timeout, late, unknown, duplicate, p95/p99 và business success |

Không dùng `replyTo` do người dùng gửi qua API công khai mà không kiểm tra. Một responder có quyền publish rộng có thể bị biến thành **confused deputy**, gửi dữ liệu nhạy cảm tới queue do kẻ khác chọn. Mã lab chỉ chấp nhận callback queue có prefix `amq.gen-`; production nên thiết kế auth/vhost policy và địa chỉ reply hợp lệ chặt chẽ hơn, không coi prefix là cơ chế bảo mật đầy đủ.

### 16.3. Khi nào từ bỏ đồng bộ request–reply?

Nếu tác vụ xử lý kéo dài hoặc phải điều phối nhiều dịch vụ, hãy cân nhắc **asynchronous command + event notification**:

```mermaid
flowchart LR
    API["API nhận yêu cầu"] --> DB[("DB operation ledger")]
    DB --> OUT[("Outbox")]
    OUT --> Q[("RabbitMQ command queue")]
    Q --> W["Worker"]
    W --> DB
    W --> EVT[("Completion event")]
    EVT --> UI["UI poll/subscribe trạng thái job"]
```

Caller được trả `202 Accepted` và `operationId` (nếu giao thức HTTP) rồi chủ động xem trạng thái. Đây thường là hợp đồng đáng tin cậy hơn giữ RPC thread chờ một task dài, đặc biệt khi cần cancel/replay và RPO/RTO rõ ràng.

## 17. Quan sát RPC đúng chỉ số

Đối với request–reply, chỉ đo `queue Ready` là chưa đủ: call có thể timeout khi queue đã trống vì worker đang xử lý hoặc callback queue biến mất.

### 17.1. Các metric cần thiết

| Metric gợi ý | Loại | Ý nghĩa |
| --- | --- | --- |
| `rpc_calls_started_total{service,method}` | Counter | Số calls mới |
| `rpc_calls_replied_total{result}` | Counter | Replies đúng hạn, phân biệt OK/ERROR |
| `rpc_calls_timeout_total` | Counter | Số caller deadlines đã hết |
| `rpc_replies_late_total` | Counter | Replies đến sau deadline |
| `rpc_replies_unknown_total` | Counter | CID không có state/tombstone |
| `rpc_replies_duplicate_total` | Counter | Reply trùng cho call đã terminal |
| `rpc_requests_returned_total` | Counter | Mandatory requests không route |
| `rpc_reply_publish_returned_total` | Counter | Responder gửi vào callback queue đã biến mất |
| `rpc_calls_inflight` | Gauge | Calls chưa terminal, không gồm tombstones |
| `rpc_pending_tombstones` | Gauge | CID terminal được giữ ngắn hạn để nhận diện late |
| `rpc_reply_latency_seconds` | Histogram | Thời gian request → reply đúng hạn |
| `rpc_responder_processing_seconds` | Histogram | Thời gian worker xử lý |
| `rpc_business_completed_total` | Counter | Business operation thực sự hoàn tất |

**Không dùng `correlationId`, `messageId` hoặc `businessRequestId` làm Prometheus labels** vì tạo cardinality rất lớn. Đưa IDs vào logs/traces có sampling và redaction phù hợp.

### 17.2. Read-only RabbitMQ CLI và Management API

```bash
docker exec rabbitmq-rpc-timeout-lab \
  rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-rpc-timeout-lab \
  rabbitmqctl list_connections name user vhost state peer_host
```

Hoặc Management HTTP API (chỉ trên loopback lab):

```bash
curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.rpc.requests'

curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.rpc.failed'
```

Default vhost `/` trong URL được encode thành `%2F`. `GET` queue metadata là thao tác read-only; **POST `/api/queues/.../get` là consume message**, không dùng để “chỉ xem” dữ liệu production.

Các field hữu ích: `messages_ready`, `messages_unacknowledged`, `consumers`, `message_stats.publish`, `deliver_get`, `ack`, `redeliver` và `arguments`. Statistics có thể chậm theo sampling, hoặc thiếu field khi chưa có dữ liệu.

### 17.3. Prometheus nếu bật plugin

```bash
docker exec rabbitmq-rpc-timeout-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F'
```

Ví dụ PromQL:

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.rpc.requests"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.rpc.requests"
}
```

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.rpc.requests"
  }[5m]
)
```

Đây là **queue-level** metrics, không thể nói riêng requester nhận đủ replies. Phải bổ sung application metrics cho `TIMEOUT`, `LATE_REPLY`, `UNKNOWN_REPLY` và `businessCompleted`.

Direct Reply-To còn có broker metrics cho `rabbit_volatile_queue` như `rabbitmq_global_messages_delivered_total`; nó **không** xuất như một queue thường trong Management UI. Kiểm tra đúng release/metric family và labels trước khi xây dashboard.

### 17.4. Alerting dựa trên hành vi

Ví dụ điều kiện điều tra (ngưỡng phải chọn theo SLO thực):

- Tỷ lệ `rpc_calls_timeout_total` trên tổng calls vượt 2% trong 5 phút.
- P99 responder processing vượt reply deadline.
- `rpc_calls_inflight` tiếp tục tăng còn response throughput giảm.
- `rpc_replies_late_total` tăng đột biến, chứng tỏ worker thường hoàn thành sau deadline.
- `rpc_requests_returned_total` > 0 đối với queue không được phép thiếu.
- `rpc_reply_publish_returned_total` tăng sau deployment hoặc reconnect storm.
- Request queue `Unacked` cao, DB/API downstream saturate hoặc GC pause dài.

**Một timeout đơn lẻ không chứng minh queue quá tải.** Cần đối chiếu queue ingress, consumer count, processing latency, callback state và network.

## 18. Bảng xử lý lỗi request–reply

| Hiện tượng | Nguyên nhân khả dĩ | Điều tra và xử lý |
| --- | --- | --- |
| `java -jar` báo no main manifest | Maven Shade chưa đóng gói | Kiểm tra `pom.xml`, chạy `mvn -q -DskipTests package` |
| `Connection refused` tới 5672 | RabbitMQ container chưa chạy hoặc sai host port | `docker compose ps`, container logs, port mapping |
| `ACCESS_REFUSED` | Sai user, vhost hoặc permissions | Xem `AMQP_URI`, login Management, ACL |
| `NOT_FOUND - no queue` | Chưa `setup`, sai vhost hoặc queue bị xóa | `list_queues`, kiểm tra đúng container lab |
| `PRECONDITION_FAILED inequivalent arg` | Queue có type/arguments khác lần declare | Không xóa tùy tiện; kiểm tra queue type và arguments |
| Request có confirm ACK nhưng tất cả timeout | Responder chưa subscribe hoặc processing quá chậm | `status` consumers, request queue Ready/Unacked, server logs |
| `fast` cũng timeout | Server đang giữ một `slow` phía trước hoặc broker chậm | Prefetch=1, head-of-line blocking, processing latency |
| `REQUEST_RETURNED` | Request queue không tồn tại/không route | Setup queue và verify vhost, mandatory flag |
| `REPLY_RETURNED` | Callback queue đã auto-delete hoặc replyTo không còn route | So requester lifetime, callback queue name, server delay |
| `REPLY_PUBLISH_CONFIRMED` nhưng requester không nhận | Confirm chỉ xác nhận broker publish; requester có thể disconnect | Caller state, callback consumer, timeout, returned messages |
| `LATE_REPLY` | Responder xử lý xong sau deadline | Không complete future lần nữa; xem SLO/worker p99 |
| `UNKNOWN_REPLY` | CID sai/thiếu, tombstone đã cleanup hoặc injected message | Tracing theo IDs, auth và reply routing |
| `DUPLICATE_OR_UNEXPECTED_REPLY` | Redelivered request dẫn đến reply lặp hoặc retry bug | Idempotency, request ACK/confirm timing |
| `REPLY_ERROR` | Server trả kết quả validation/logic error | Phân biệt business error với publisher NACK |
| `SEND_UNCERTAIN` | Confirm timeout, connection rớt hoặc broker NACK | Outbox, stable business ID, bounded retries |
| `lab.rpc.failed` Ready tăng | Invalid request hoặc reply publish lỗi bị NACK | Xem dead-letter reason, DLX/binding, runbook replay |
| Callback queue không thấy sau client exit | Exclusive/auto-delete bị xóa đúng thiết kế | Giữ client sống để quan sát hoặc dùng durable reply strategy |
| Direct Reply-To không có queue trong UI | Pseudo queue không lưu metadata | Dùng application metrics + RabbitMQ volatile queue metrics |
| Direct Reply-To consumer không hoạt động | Dùng manual ACK, channel khác hoặc chưa subscribe | Tuân thủ no-ack và same-channel requirements |
| Callback queue có `Unacked` kéo dài | Reply callback chưa ACK hoặc channel exception | Kiểm tra callback thread, ACK đúng reply channel |
| RAM của client tăng theo thời gian | `CallState`/tombstones không cleanup, pending quá nhiều | TTL bounded cache, concurrency limit, metrics |
| `rabbitmqctl list_queues` không hiển thị vhost | Đang truy vấn vhost khác | `-p /` và Management URL `%2F` |
| RPC lỗi sau restart client | In-memory correlation state và callback queue đã mất | Durable operation ledger hoặc status query |
| Retry làm hai khoản phí | Dùng request ID mới thay business idempotency key | Giữ business ID cố định, dedup trong DB/payment API |
| DLX target không có message | Dead-letter topology/policy sai, target unavailable | Kiểm tra route, queue args, broker logs và DLX guarantees |

### 18.1. Những cách “sửa nhanh” làm sự cố tệ hơn

Không bật `autoAck=true` cho request consumer để “hết Unacked” nếu việc xử lý cần at-least-once; không đặt `replyTimeout=0` hoặc vô hạn mà không có external deadline; không tăng prefetch khi responder bị DB deadlock; không retry không giới hạn mỗi khi timeout; không bỏ qua late replies bằng cách gán chúng vào future gần nhất.

Khi reply routing sai, **không sử dụng `rabbitmqctl reset`, purge queue hoặc xóa PVC**. Các lệnh này không sửa root cause `replyTo/correlationId` và có thể làm mất message.

### 18.2. Phân loại lỗi broker so với lỗi nghiệp vụ

| Nguồn | Ví dụ | Cách caller xử lý |
| --- | --- | --- |
| Business response | `type=ERROR, INVALID_INPUT` | Hiển thị lỗi, không retry tự động nếu permanent |
| Request publish return | `NO_ROUTE` | Sửa topology/config, có thể retry sau khi route đúng |
| Publisher confirm timeout | Không rõ broker đã nhận request chưa | Retry có business ID bất biến |
| Reply timeout | Có thể request đang chạy hoặc đã commit | Query operation status, reconcile, bounded retry |
| Reply publisher return | Callback queue biến mất | Lưu result ở responder, không kết luận business thất bại |
| Consumer ACK/NACK request | Broker biết request delivery outcome | Không tự chứng minh reply đã nhận hoặc business DB đúng |
| Network partition | Queue/connection/reply bị gián đoạn | Quorum checks, client recovery, idempotency |

Không dùng một exception `TimeoutException` để suy ngay root cause: timeout là **triệu chứng phía caller**, thường cần phân tích queue Ready/Unacked, responder latency, connection và reply queue.

## 19. Tám bài thực hành tổng hợp

> **Giới hạn:** Chỉ làm trên Docker/RabbitMQ lab tách biệt do bạn sở hữu. Không xóa queue/volume, làm broker mất quorum hay phát sinh request có side effects thật để kiểm thử timeout/duplicate. Mỗi bài phải có log, trạng thái và cách xác minh cụ thể.

### Bài A — Tạo topology và chứng minh callback queue chỉ tồn tại khi client sống

1. Chạy `docker compose up -d`, xác minh container healthy.
2. Build Maven và chạy `setup`.
3. Mở Management UI, ghi request queue type, DLX, failed queue và vhost.
4. Chạy responder và requester, tìm callback queue tên `amq.gen-...` khi requester còn sống.
5. Sau khi requester kết thúc, xác minh exclusive callback queue không còn.
6. Giải thích vì sao callback queue không nằm trong topology `setup`.

**Đạt:** Có ảnh/log về vòng đời callback queue và phân biệt queue tạm với queue durable.

### Bài B — Ghép ba phản hồi đúng correlationId

1. Mở responder trước.
2. Chạy `client`, ghi ba `correlationId` từ `REQUEST_SENT`.
3. Theo dõi `REPLY_MATCHED` hoặc `TIMEOUT` theo từng ID.
4. Kiểm tra reply `FAST_COMPLETED` thuộc ID của `fast`, không phải ID của `error`.
5. Kiểm tra `type=ERROR` cho `error` không bị hiểu nhầm RabbitMQ publisher NACK.
6. Giải thích vì sao không dựa vào thứ tự replies để ghép.

**Đạt:** Mỗi reply được ghép theo ID, không có response A bị gán cho request B.

### Bài C — Chứng minh late reply không đổi trạng thái timeout

1. Giữ `REPLY_TIMEOUT_MS=1_500` và `slow` delay 4.000 ms.
2. Chạy `client` khi server đang sẵn sàng và queue trống.
3. Ghi timestamp `TIMEOUT` của request `slow`.
4. Ghi timestamp `LATE_REPLY` cùng CID sau khoảng 4 giây.
5. Ghi `FINAL_STATE=TIMED_OUT`, dù có payload `SLOW_COMPLETED`.
6. Nêu side effect business nào có thể đã xảy ra sau caller timeout.

**Đạt:** Có bằng chứng trạng thái terminal không bị đảo bởi reply tới muộn.

### Bài D — Responder không có mặt, requester thoát, reply không thể quay về

1. Đảm bảo queue lab trống, dừng responder.
2. Chạy `client`: quan sát request confirms và timeouts.
3. Đợi requester thoát và callback queue tự xóa.
4. Khởi động responder sau đó.
5. Quan sát `REQUEST_RECEIVED` và `REPLY_RETURNED` nếu mandatory routing vào callback cũ không thành.
6. Kiểm tra request queue drain/ACK dù không requester nào nhận reply.
7. Giải thích vì sao old callback queue không phải durable result store.

**Đạt:** Thấy rõ timeout không cancel work và reply queue ephemeral không bảo đảm delivery.

### Bài E — Thử race ở deadline

1. Trên **bản copy lab**, thay độ trễ `slow` thành các giá trị gần deadline, ví dụ 1.400 ms, 1.500 ms và 1.600 ms.
2. Chạy mỗi trường hợp nhiều lần, lưu logs.
3. Quan sát có lần reply CAS thắng, có lần timeout CAS thắng.
4. Xác minh mỗi CID chỉ có **một terminal phase**, không vừa `REPLIED` vừa `TIMED_OUT`.
5. Nêu giới hạn của scheduler khi có GC pauses và sự khác nhau giữa CAS ordering với wall-clock deadline.
6. Không dùng `Thread.sleep` trong production RPC để mô phỏng thời gian nghiệp vụ.

**Đạt:** Giải thích được atomic transition và không có double-completion caller.

### Bài F — Reply trùng hoặc CID sai

1. Trên **mã thử nghiệm cô lập**, thêm một reply thứ hai cho cùng CID sau khi server publish reply đầu.
2. Kiểm tra requester log `DUPLICATE_OR_UNEXPECTED_REPLY`, không gọi nghiệp vụ hai lần.
3. Thử một reply chứa CID mới không nằm trong map và quan sát `UNKNOWN_REPLY`.
4. Xác minh cả hai replies đều được ACK trong callback queue lab để không tích Unacked.
5. Đánh giá vì sao injected replies phải được chặn bằng auth/ACL ở production.

**Đạt:** Không bao giờ ghép unknown reply cho request gần nhất.

### Bài G — So sánh callback queue với Direct Reply-To

1. Đọc các điều kiện của Direct Reply-To AMQP 0-9-1: `autoAck=true`, same channel/connection, pseudo queue.
2. Chạy mã minh họa đã điều chỉnh cho lab, **không tái sử dụng manual ACK reply queue handler**.
3. Kiểm tra `amq.rabbitmq.reply-to` không xuất hiện như queue thực trong UI.
4. Ngắt requester trước khi responder trả lời; nhận xét reply có thể mất.
5. So sánh mandatory return của callback queue thật với hạn chế kiểm tra requester presence ở Direct Reply-To.
6. Nêu trường hợp nào cần durable reply queue hoặc status-query hơn.

**Đạt:** Không tuyên bố Direct Reply-To bảo đảm at-least-once replies.

### Bài H — Xây dashboard và đưa ra thiết kế production

1. Ghi `rpc_calls_started`, `REPLY_OK`, `REPLY_ERROR`, `TIMEOUT`, `LATE_REPLY` và `REQUEST_RETURNED` từ log.
2. Xem request queue Ready/Unacked/consumers bằng Management UI/CLI.
3. Lập bảng p95/p99 latency của responder và reply, dù chỉ có vài samples là minh họa chứ không đủ thống kê.
4. Chọn một SLO thực tế và đề xuất timeout/retry budget.
5. Vẽ bảng `businessRequestId` cố định, `correlationId` khác nhau qua retries.
6. Thiết kế inbox/operation ledger, outbox, idempotency, DLQ, secret/TLS và cancellation protocol.
7. Đề xuất khi nào nên đổi RPC sang `jobId`/async event.

**Đạt:** Báo cáo phân biệt rõ protocol success, caller success và business success.

## 20. Tiêu chí nghiệm thu và mẫu báo cáo

### 20.1. Bảng kiểm thử

| Mã | Tình huống | Bằng chứng PASS | Trạng thái khi chưa chạy |
| --- | --- | --- | --- |
| TC-01 | Docker RabbitMQ healthy | `rabbitmq-diagnostics -q ping` PASS | PENDING |
| TC-02 | `setup` | Có request queue, DLX, failed queue đúng | PENDING |
| TC-03 | Server ready | Queue `consumers=1`, no channel errors | PENDING |
| TC-04 | Callback queue | `amq.gen-...` xuất hiện khi client sống, mất khi client đóng | PENDING |
| TC-05 | `fast` | Đúng CID, `REPLY_OK` trước deadline | PENDING |
| TC-06 | `error` | Đúng CID, `REPLY_ERROR` không phải timeout | PENDING |
| TC-07 | `slow` | `TIMEOUT` rồi `LATE_REPLY` cùng CID | PENDING |
| TC-08 | Terminal CAS | `FINAL_STATE=TIMED_OUT` cho late reply | PENDING |
| TC-09 | Confirm request | `REQUEST_CONFIRM_ACK` khác reply result | PENDING |
| TC-10 | Responder ACK | `REQUEST_ACKED` sau reply publish confirm | PENDING |
| TC-11 | Không responder | Requests vẫn Ready, client timeout | PENDING |
| TC-12 | Callback queue biến mất | Responder log `REPLY_RETURNED` khi xử lý sau | PENDING |
| TC-13 | Duplicate reply | Không complete lại caller; log duplicate | PENDING |
| TC-14 | Unknown CID | Log unknown, không gán nhầm reply | PENDING |
| TC-15 | Direct Reply-To | Nắm chính xác no-ack/same-channel/at-most-once | PENDING |
| TC-16 | Cleanup | Không đụng container/volume ngoài lab | PENDING |

**PENDING không phải PASS.** Code và output trong bài chưa được chạy ở môi trường của người học. Phải ghi log thật và trạng thái trước/sau, không tự điền PASS chỉ vì ví dụ mô tả kỳ vọng.

### 20.2. Mẫu báo cáo thực hành

```text
LAB REPORT — RabbitMQ Request/Reply, Timeout & Late Reply

Ngày/giờ/timezone:
Người thực hiện:
Java / Maven / RabbitMQ / AMQP Client versions:
Docker image digest:
Vhost / request queue / callback queue:
Reply deadline:
Responder delays:

TC-01..TC-16:
  PASS / FAIL / PENDING + evidence ID

CorrelationIds:
  fast:   ...
  error:  ...
  slow:   ...

Timeline:
  request.sent timestamp / confirm timestamp
  reply matched timestamp / timeout timestamp
  late reply timestamp / final state

Counters:
  started:
  replied OK:
  replied ERROR:
  timed out:
  late replies:
  unknown:
  duplicate:
  returned requests:
  returned replies:

Business result:
  Side effects recorded?
  Idempotency tested?
  Uncertain outcomes reconciled?

Notes:
  Queue Ready / Unacked / Consumers
  Evidence screenshots/logs
  Cleanup completed safely
  Production gaps and owner
```

### 20.3. Định nghĩa “đã hiểu bài”

Một học viên đạt yêu cầu khi có thể chứng minh **trên cùng một CID**:

- Requester đã publish và broker xác nhận nhận request.
- Responder có thể xử lý yêu cầu và ACK request.
- Reply có thể đến trước hoặc sau caller deadline.
- Nếu reply đúng hạn, caller chỉ nhận **một** kết quả hợp lệ.
- Nếu timeout thắng, late reply **không** sửa trạng thái caller đã báo.
- Nếu callback queue biến mất, responder có thể vẫn xử lý xong nhưng không chuyển được kết quả.
- Nếu retry, phải giữ **businessRequestId** và dùng **correlationId mới cho attempt mới**, không tạo tác dụng phụ trùng.

## 21. Checklist vận hành và cleanup an toàn

### 21.1. Checklist triển khai request–reply đáng tin cậy

- [ ] Request queue durable và message persistent nếu business cần survive restart.
- [ ] Có chủ sở hữu rõ cho queue/exchange/binding, không nhiều service tự declare mâu thuẫn.
- [ ] Mỗi request attempt có correlation ID duy nhất.
- [ ] Responder copy correlation ID và reply đúng `replyTo` hợp lệ.
- [ ] Không tin replyTo do bên không đáng tin gửi mà thiếu validation/ACL.
- [ ] Có timeout hữu hạn và bounded in-flight pending calls.
- [ ] Timeout và reply chuyển trạng thái atomically; terminal outcome không đổi.
- [ ] Late/unknown/duplicate replies được phát hiện, log và xử lý theo chính sách.
- [ ] Reply queue ephemeral/durable được chọn dựa trên mức chấp nhận mất reply.
- [ ] Direct Reply-To nếu dùng tuân thủ no-ack và same-channel/connection; hiểu at-most-once.
- [ ] Publisher confirms/returns được xử lý riêng với consumer ACK.
- [ ] Không dùng một publish confirm làm bằng chứng responder đã commit.
- [ ] Business request ID ổn định khi retry; server idempotent theo ID này.
- [ ] Có result/status ledger khi business side effect quan trọng.
- [ ] Có bounded retries, backoff, jitter, circuit breaker và DLQ phù hợp.
- [ ] Không bật autoAck trên **request consumer** nếu mất unprocessed requests không được phép.
- [ ] Không retry đồng loạt khi dependency chậm, có backpressure.
- [ ] Có metrics caller timeout, late, unknown, reply publish returns và SLO p95/p99.
- [ ] Có AMQPS/TLS, vhost permissions, secrets và data redaction ở production.
- [ ] Có cân nhắc chuyển thành async job/status flow nếu task quá dài.
- [ ] Tài liệu rollback, incident/DR và cleanup queue rõ ràng.

### 21.2. Dừng lab mà giữ volume

Đóng Java requester/responder bằng cơ chế terminal tương ứng, rồi:

```bash
docker compose down
```

Lệnh trên xóa container/network Compose nhưng **mặc định giữ named volume**. Khi chạy `docker compose up -d` lại, request queue/messages persistent từ lần trước có thể vẫn còn. Đây là lý do nên kiểm tra `status` trước mỗi lần demo.

### 21.3. Reset toàn bộ dữ liệu lab disposable

Chỉ khi chắc chắn thư mục Compose hiện tại trỏ đúng `rabbitmq-rpc-timeout-lab` và không chứa dữ liệu quan trọng:

```bash
# DESTRUCTIVE — chỉ trong project lab disposable được kiểm kê.
docker compose down -v
```

`-v` xóa named volume chứa RabbitMQ message store và topology của Compose project này. **Không** dùng lệnh trên project Docker Compose chung hay production. Không chạy `rabbitmqctl reset` hoặc `purge_queue` như một thao tác dọn log bình thường.

### 21.4. Những việc chưa được chứng minh bởi lab một node

Lab không tự kiểm thử:

- HA của cluster ba nodes, quorum replica synchronization hoặc node failover.
- TLS/AMQPS, permission per-vhost và secret rotation.
- Durable cross-restart reply retention với named non-exclusive queue.
- Đảm bảo exactly-once business effects khi có real DB/payment API.
- Transactional outbox/operation ledger, result retention và replay.
- Hiệu năng production ở hàng nghìn requesters/correlations.
- Network partitions, publisher confirms trong lỗi disk, memory alarms.
- Queue/stream delivery semantics ngoài AMQP 0-9-1.
- Cancel protocol có tính nhất quán giữa nhiều services.

Đây là các bài nâng cao riêng, không nên suy chắc chắn từ ba requests `fast/error/slow`.

## 22. Câu hỏi tự kiểm tra và tài liệu tham khảo

### 22.1. Câu hỏi

1. Request–reply trong RabbitMQ gồm những vai trò nào?
2. Vì sao RPC qua message broker vẫn là bất đồng bộ ở tầng transport?
3. `replyTo` được đặt ở request hay reply?
4. `correlationId` dùng để ghép thông tin gì?
5. Vì sao không thể ghép reply chỉ bằng thứ tự message?
6. Có cần tạo một callback queue mới cho **mỗi** request không?
7. `exclusive` và `autoDelete` ảnh hưởng callback queue ra sao?
8. Sau requester disconnect, callback queue lab còn dữ liệu reply không?
9. Tại sao responder có thể tiếp tục chạy sau caller timeout?
10. `TIMEOUT` chứng minh responder chưa hoàn tất business transaction không?
11. Vì sao slow reply phải bị bỏ qua sau deadline đã thắng?
12. CAS `PENDING→REPLIED` và `PENDING→TIMED_OUT` bảo vệ race nào?
13. Nếu timeout thắng trước reply, future cần có trạng thái nào?
14. Nếu reply thắng trước timer, timer có được đổi state thành timeout không?
15. Vì sao giữ tombstones `TIMED_OUT` trong thời gian có giới hạn?
16. Vì sao không lưu tombstones/pending calls vô hạn trong RAM?
17. Reply chứa CID chưa từng gửi nên được xử lý thế nào?
18. Reply thứ hai cùng CID sau success nghĩa là gì?
19. `REPLY_ERROR` là business error hay RabbitMQ basic.nack?
20. `REQUEST_CONFIRM_ACK` có nghĩa responder đã xử lý xong không?
21. Responder ACK request có nghĩa requester đã nhận reply không?
22. Reply publish confirm ACK có chứng minh callback đã consume không?
23. Vì sao responder publish reply trước khi ACK request trong mã lab?
24. Nếu responder crash sau reply publish nhưng trước ACK request, điều gì xảy ra?
25. Nếu requester timeout rồi retry, vì sao phải giữ businessRequestId?
26. Vì sao attempt mới nên dùng correlationId mới?
27. Khi nào Direct Reply-To tốt hơn callback queue thật?
28. Với Direct Reply-To, requester phải dùng ack mode nào?
29. Với Direct Reply-To AMQP 0-9-1, request phải publish qua channel nào?
30. Vì sao Direct Reply-To không xuất hiện như queue thật trong Management UI?
31. Direct Reply-To có giữ reply khi requester disconnect không?
32. Vì sao mandatory return không đủ chứng minh requester online với Direct Reply-To?
33. Khi nào cần durable reply queue?
34. Spring `RabbitTemplate.convertSendAndReceive` xử lý timeout thế nào?
35. `RabbitTemplate` và `AsyncRabbitTemplate` khác nhau ở kiểu kết quả timeout ra sao?
36. Late reply trong Spring có thể được theo dõi bằng thành phần cấu hình nào?
37. `@RabbitListener` trả String dùng replyTo như thế nào?
38. Vì sao Spring `AUTO` khác AMQP no-ack?
39. Khi nào request TTL không thể cancel tác vụ?
40. Khi nào nên chuyển RPC thành async job ID/status endpoint?
41. Vì sao ACK reply trễ trong callback queue không làm caller thành công?
42. Những metric nào giúp phát hiện responder p99 vượt reply deadline?
43. Vì sao không đưa correlationId làm label Prometheus?
44. Request queue Ready=0 có chứng minh các RPC hoàn tất không?
45. Khi nào mới được chạy `docker compose down -v`?

### 22.2. Tài liệu chính thức

- [RabbitMQ — RPC Tutorial, Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges and Default Exchange](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — RabbitMQ CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Docker Images](https://hub.docker.com/_/rabbitmq)
- [RabbitMQ — AMQP Java Client API Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Listener and Reply Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Apache Maven — Getting Started](https://maven.apache.org/guides/getting-started/)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)

**Kết luận:** Request–reply đáng tin cậy không chỉ là gửi request rồi đợi response. Nó cần ghép đúng `correlationId`, deadline hữu hạn, một trạng thái kết thúc duy nhất, chính sách rõ cho late/duplicate/unknown reply và business idempotency khi retry. **Timeout không phải cancel; publisher confirm không phải business receipt; Direct Reply-To không phải durable reply queue.**
