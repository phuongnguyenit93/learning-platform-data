# Xây dựng chuỗi retry có giới hạn, DLQ và công cụ phát lại với RabbitMQ

Trong hệ thống xử lý đơn hàng, dịch vụ thanh toán nhận `orders.created` qua RabbitMQ. Nếu database tạm thời mất kết nối, message nên **chờ rồi thử lại**, không bị mất hoặc quay vòng liên tục. Nếu payload không hợp lệ, hoặc đã thử đủ số lần, message phải được đưa vào **dead-letter queue (DLQ)** để điều tra. Sau khi sửa nguyên nhân, người vận hành cần **phát lại có kiểm soát**, không vô tình gây gửi trùng hoặc xóa những message chưa xử lý.

Bài **thực hành tổng hợp** này xây một pipeline hoàn chỉnh bằng **RabbitMQ AMQP 0-9-1 + Java 17**, kết hợp exchange, queue, binding, routing, publisher confirms, consumer manual acknowledgement, TTL, dead-letter exchange (DLX), retry budget và công cụ replay. Phần mở rộng chỉ ra cách tích hợp Spring AMQP và kiểm thử bằng Testcontainers. Tất cả ví dụ chạy trong **vhost lab riêng**; không dùng lệnh purge/xóa dữ liệu sản xuất.

## 1. Kết quả cần bàn giao

Kết thúc bài, người học phải có:

1. RabbitMQ topology gồm **main queue**, hai **retry queues**, exchange nhận retry, DLX và **DLQ cuối**.
2. Consumer xử lý **tối đa ba lần** cho một logical event: lần đầu + hai lần retry cách nhau khoảng **5 giây và 30 giây**.
3. Lỗi tạm thời được republish tới đúng retry stage, chỉ ACK bản nguồn **sau khi** broker xác nhận publish tới stage mới.
4. Lỗi vĩnh viễn hoặc hết retry budget bị `basicReject/basicNack(requeue=false)`, đi vào DLQ theo chính sách broker.
5. Chương trình **replay DLQ** có chế độ quan sát mặc định, chế độ thực thi rõ ràng, giới hạn batch và số lần phát lại.
6. Bộ kịch bản chứng minh success, retry một lần, retry hai lần, hết budget, lỗi vĩnh viễn, DLQ replay, routing error và consumer restart.
7. Bằng chứng dùng **stable event ID**, publisher confirm, `x-retry-count`, `x-replay-count`, `x-death` và logs/metrics.
8. Checklist phân biệt **at-least-once processing** với **exactly-once business effect**; không hứa điều RabbitMQ không cung cấp.

**Điều kiện đạt:** Message không bị ACK trước khi có đường chuyển tiếp được xác nhận, số lần thử hữu hạn, DLQ có thể điều tra bằng ID, thao tác replay có giới hạn và vẫn chống trùng khi lỗi xảy ra giữa publish-confirm và consumer ACK.

## 2. Kiến trúc và trách nhiệm của từng thành phần

```mermaid
flowchart LR
    PUB["Producer<br/>persistent + confirms"] -->|orders.created| EX{{"orders.events<br/>direct"}}
    EX --> MAIN[("orders.work<br/>main queue")]
    MAIN --> WORKER["Java Worker<br/>attempt 0,1,2"]
    WORKER -->|"success: basicAck"| DB[("Business DB<br/>idempotent inbox")]
    WORKER -->|"transient attempt=0<br/>confirm then ACK"| REX{{"orders.retry<br/>direct"}}
    WORKER -->|"transient attempt=1<br/>confirm then ACK"| REX
    REX -->|"retry.5s"| R1[("orders.retry.5s<br/>TTL 5s")]
    REX -->|"retry.30s"| R2[("orders.retry.30s<br/>TTL 30s")]
    R1 -->|"expired / DLX"| EX
    R2 -->|"expired / DLX"| EX
    WORKER -->|"permanent OR attempt=2<br/>basicNack false"| DLX{{"orders.dlx<br/>direct"}}
    MAIN -. "broker dead-letter" .-> DLX
    DLX -->|"dead.orders"| DLQ[("orders.dlq<br/>quarantine")]
    DLQ --> REPLAY["Replay CLI<br/>dry-run / bounded execute"]
    REPLAY -->|"publish confirm then ACK DLQ"| EX
```

**Làm rõ hai tuyến chuyển message:**

- **Retry tạm thời:** ứng dụng Java **chủ động republish** message sang `orders.retry`, đặt `x-retry-count` tăng thêm 1; broker ACK publish xong ứng dụng mới ACK delivery nguồn. Retry queue có TTL cố định rồi broker **dead-letter vì hết hạn** về `orders.events`/`orders.work`. Đây là chuyển tiếp qua ứng dụng cộng TTL/DLX.
- **DLQ cuối:** ứng dụng **không republish** sang DLQ. Khi không còn retry hoặc lỗi vĩnh viễn, nó `basicNack(tag,false,false)` trên `orders.work`; broker dùng DLX của main queue để route vào `orders.dlq`. Header `x-death.reason=rejected` chứng minh cơ chế broker dead-letter.

Như vậy **không có vòng main → retry → main vô hạn**: code chọn stage theo bộ đếm riêng và dừng khi hết budget. `x-death` của các lần TTL không phải nguồn tính số lần business attempt.

### 2.1. Bảng routing contract

| Resource | Loại | Binding hoặc cấu hình | Vai trò |
| --- | --- | --- | --- |
| `orders.events` | Direct exchange, durable | `orders.created → orders.work` | Đầu vào và điểm quay về sau TTL |
| `orders.work` | Classic queue, durable | DLX `orders.dlx`, key `dead.orders` | Consumer xử lý nghiệp vụ |
| `orders.retry` | Direct exchange, durable | Hai binding phía dưới | Nơi ứng dụng chọn retry stage |
| `orders.retry.5s` | Classic queue, durable | Binding `retry.5s`; TTL 5.000 ms; DLX `orders.events`, key `orders.created` | Lần retry thứ nhất |
| `orders.retry.30s` | Classic queue, durable | Binding `retry.30s`; TTL 30.000 ms; DLX `orders.events`, key `orders.created` | Lần retry thứ hai |
| `orders.dlx` | Direct exchange, durable | `dead.orders → orders.dlq` | Dead lettering cuối |
| `orders.dlq` | Classic queue, durable | Không auto-delete, không consumer tự động trong lab | Quarantine và replay thủ công |

**Tại sao dùng direct exchange?** Vì ta cần routing key chính xác và dễ kiểm. Với topic exchange, `retry.*` là binding pattern khác với tên routing key thực. Khi chuyển topology sang production, cân nhắc policies thay vì hardcode x-arguments, định nghĩa quyền user riêng và HA/quorum phù hợp.

### 2.2. Retry budget không nhập nhằng

Quy ước cho bài:

| Attempt xử lý | `x-retry-count` khi nhận | Nếu lỗi tạm thời | Chờ trước lần xử lý sau |
| --- | ---: | --- | ---: |
| Lần đầu | 0 | Publish `retry.5s` với count 1 | 5 giây |
| Lần thứ hai | 1 | Publish `retry.30s` với count 2 | 30 giây |
| Lần thứ ba | 2 | **Reject không requeue** tới DLQ | Không còn retry |

`MAX_ATTEMPTS=3` **bao gồm lần đầu**, không phải “thử lại ba lần sau lần đầu”. Một event có `failUntilAttempt=2` sẽ lỗi lần 0 và 1 rồi thành công ở lần 2; `failUntilAttempt=3` sẽ đi DLQ. Không dùng `basicNack(requeue=true)` làm “retry”: thao tác đó có thể redeliver ngay, không tạo delay, không tăng bộ đếm ứng dụng và gây retry storm.

## 3. Điều kiện chạy, giới hạn môi trường và kiểm tra an toàn

Yêu cầu: **Java 17+**, **Maven 3.9+**, Docker + Compose, RabbitMQ 4.x có Management UI để dễ quan sát, Maven dependencies `com.rabbitmq:amqp-client` và Jackson. Máy lab có thể chỉ dùng một node classic queue; **không coi đó là high-availability production**.

**Quy tắc tránh mất dữ liệu:**

- Tạo một **vhost `retry_lab`** và resources đúng tên bài; không test trên vhost `/` đang phục vụ ứng dụng khác.
- Sử dụng fake event IDs; không đưa payload chứa PII, thẻ thanh toán hoặc secret vào DLQ.
- Không `docker compose down -v`/`queue.purge`/`queue.delete` khi còn message cần đối soát.
- Công cụ replay phải **mặc định không lấy message ra khỏi DLQ**, chỉ đếm; khi thực thi phải có flag và giới hạn.
- Publisher confirm ACK **không** là bằng chứng business DB đã commit; consumer phải có cơ chế idempotency.
- Lab dùng classic queues để đơn giản hóa; với workload critical, phân tích quorum queues/at-least-once dead lettering riêng ở phần mở rộng.

### 3.1. Docker Compose cho broker lab

Đặt cấu hình sau vào `compose.yaml` **trong project thử nghiệm của người học**:

```yaml
name: rabbitmq-retry-lab
services:
  rabbitmq:
    image: rabbitmq:4.1.0-management
    hostname: rabbitmq-retry-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set_lab_password}"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    stop_grace_period: 90s
volumes:
  rabbitmq_data:
```

Image tag `4.1.0-management` dùng làm **ví dụ pinned lab version**, không phải khuyến nghị nâng cấp production hay lựa chọn phiên bản mới nhất. Có thể thay bằng bản 4.x được môi trường phê duyệt, nhưng phải test lại semantics của queue arguments/confirm. Với production, pin digest, dùng TLS/secret store và user least-privilege.

```bash
# Khai báo mật khẩu LAB qua môi trường/kho secret của máy học:
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_LAB_ONLY_SECRET'
docker compose up -d

# Tạo vhost riêng, rồi cấp quyền cho lab_admin chỉ tại vhost đó:
docker compose exec rabbitmq rabbitmqctl add_vhost retry_lab
docker compose exec rabbitmq rabbitmqctl set_permissions -p retry_lab \
  lab_admin '.*' '.*' '.*'

docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl list_vhosts
```

Đây là cách tạo môi trường thí nghiệm, **không** sao chép chính sách quyền `.* .* .*` cho runtime accounts sản xuất. `RABBITMQ_DEFAULT_PASS` là credential bootstrap khi database mới được tạo; với volume đã có user, đổi giá trị Compose và restart **không mặc nhiên xoay password** của user cũ.

### 3.2. Sơ đồ project Maven

```text
retry-pipeline-lab/
├── compose.yaml
├── pom.xml
└── src/main/java/example/rabbitmq/practice/
    └── RetryPipelineLab.java
```

Trong bài này, toàn bộ mã chính nằm ở **một Java class** để dễ copy/chạy. Đây là một scaffold học tập; production nên tách các thành phần topology, worker, publisher, DLQ inspector/replayer, API và integration tests thành modules có quyền truy cập riêng.

## 4. Maven build để chạy Java Client

Ví dụ `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.rabbitmq</groupId>
  <artifactId>retry-pipeline-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.21.0</version>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.5.2</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <createDependencyReducedPom>false</createDependencyReducedPom>
              <transformers>
                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>example.rabbitmq.practice.RetryPipelineLab</mainClass>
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

Phiên bản dependency được **pin để bài có tính tái lập**, không phải phiên bản mới nhất hay khẳng định đã kiểm thử build trong môi trường bài này. Trước khi dùng thật, kiểm CVE/compatibility với bản RabbitMQ và Java đang vận hành.

## 5. Quyết định thiết kế để không phát lại vô hạn

### 5.1. Headers ứng dụng phải độc lập với `x-death`

| Trường | Ai đặt | Quy tắc |
| --- | --- | --- |
| `eventId` trong JSON và AMQP `messageId` | Producer; giữ nguyên khi retry/replay | Dùng đối soát/dedup |
| `failUntilAttempt` | Fixture lab | Mô phỏng dependency lỗi tới attempt nào |
| `permanent` | Fixture lab | Mô phỏng invalid data: vào DLQ ngay |
| `x-retry-count` | Worker khi **republish** | Khởi tạo 0, tăng 1 cho mỗi lỗi transient |
| `x-replay-count` | Replay tool | Giới hạn số chu kỳ operator replay |
| `x-death` | RabbitMQ khi **dead-letter** | Chỉ dùng diagnostics, không dùng làm app retry budget |
| `x-first-death-*` | RabbitMQ | Nguồn/lý do death đầu tiên |
| `x-delivery-count` | Quorum queue (nếu dùng) | Redelivery count, **khác** x-retry-count |

**Vì sao không chuyển tiếp toàn bộ headers khi republish?** `x-death` là metadata do broker tạo. Worker cố ý chỉ copy một **allowlist application headers**, tạo message properties mới và giữ `messageId`. Bộ đếm retry phải kiểm soát được khi event đã đi qua TTL/dead-letter ở nhiều queues.

### 5.2. Không có atomic transaction giữa publish và ACK

```text
Worker nhận E1 từ orders.work:
   1. publish E1 -> orders.retry (mandatory=true)
   2. await publisher confirm ACK + no basic.return
   3. basicAck delivery gốc ở orders.work
```

Nếu crash **trước bước 2**, source delivery sẽ redeliver khi channel đóng. Nếu broker đã chấp nhận publish nhưng worker crash **trước bước 3**, có thể đồng thời tồn tại **bản ở retry queue và bản nguồn được redeliver**. Đây là semantics **at-least-once transfer**, **không phải exactly-once**.

Vì vậy:

- **ID bất biến** qua retry/replay và database **inbox uniqueness** bảo vệ business side effects.
- Không ACK trước khi broker trả confirm và không có `basic.return`.
- Timeout/connection lost ở bước confirm là **UNKNOWN**; không kết luận message chắc chắn chưa publish.
- Không dùng `basicNack(requeue=true)` sau khi publish outcome UNKNOWN trên cùng channel để “chữa nhanh”; kết quả có thể nhân bản. Đóng/recover channel theo runbook và để dedup xử lý.

### 5.3. DLQ broker default và hạn chế đảm bảo

Khi hết retry budget, worker gọi `basicNack(tag,false,false)`, broker tự chuyển qua DLX. Trong cấu hình **classic queue lab**, dead lettering mặc định là **at-most-once**, không có confirm end-to-end giống app publish retry. Nếu DLX exchange mất/binding sai/target unavailable đúng lúc, dead letter **có thể bị mất**.

Cho yêu cầu an toàn cao hơn, cân nhắc **quorum source** với `dead-letter-strategy=at-least-once` và `overflow=reject-publish`, quorum target còn majority, monitoring pending dead letters. **Chỉ đổi queue type bằng migration**, không redeclare một classic queue có sẵn thành quorum ngay trong code.

## 6. Chương trình Java: topology, publisher, bounded worker và DLQ replayer

Đặt mã sau vào `src/main/java/example/rabbitmq/practice/RetryPipelineLab.java`. Một class có năm lệnh:

- `setup`: khai báo exchanges, queues, DLXs và bindings của vhost lab.
- `send EVENT_ID FAIL_UNTIL PERMANENT`: publish JSON event với stable ID và publisher confirm.
- `work SECONDS`: polling consumer trong khoảng thời gian giới hạn, xử lý retry/DLQ.
- `inspect`: **chỉ đọc queue counts**; không lấy payload từ DLQ.
- `replay --execute LIMIT`: chủ động chuyển tối đa LIMIT messages từ DLQ về main, chỉ ACK DLQ sau publisher confirm.

Lưu ý code là **một chương trình thực hành có chủ ý đơn giản** (một worker/channel, một publish outstanding mỗi lần). Nó không tự cấp TLS, không có DB nghiệp vụ thật và không cung cấp HA như một dịch vụ production. Những chỗ cần bổ sung cho production được giải thích ở cuối bài.

### 6.1. Import, constants và CLI

```java
package example.rabbitmq.practice;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.util.Map;
import java.util.HashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class RetryPipelineLab {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static final String MAIN_EX = "orders.events";
    private static final String MAIN_KEY = "orders.created";
    private static final String MAIN_Q = "orders.work";
    private static final String RETRY_EX = "orders.retry";
    private static final String RETRY_5_KEY = "retry.5s";
    private static final String RETRY_30_KEY = "retry.30s";
    private static final String RETRY_5_Q = "orders.retry.5s";
    private static final String RETRY_30_Q = "orders.retry.30s";
    private static final String DLX_EX = "orders.dlx";
    private static final String DEAD_KEY = "dead.orders";
    private static final String DLQ = "orders.dlq";
    private static final int MAX_ATTEMPTS = 3;
    private static final int MAX_REPLAYS = 1;

    public record Event(
            String eventId, int failUntilAttempt, boolean permanent) {}

    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }

    private static String envOr(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory connectionFactory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(envOr("RABBITMQ_HOST", "127.0.0.1"));
        f.setPort(5672);
        f.setVirtualHost(envOr("RABBITMQ_VHOST", "retry_lab"));
        f.setUsername(env("RABBITMQ_USER"));
        f.setPassword(env("RABBITMQ_PASSWORD"));
        f.setConnectionTimeout(5_000);
        return f;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Usage: setup | send ID FAIL_UNTIL PERMANENT"
                + " | work SECONDS | inspect | replay --execute LIMIT");
        }
        String command = args[0];

        try (Connection conn = connectionFactory()
                    .newConnection("retry-lab-" + command);
             Channel ch = conn.createChannel()) {

            // Mỗi lần chỉ publish một message outstanding trên channel.
            ch.confirmSelect();
            AtomicReference<String> returned = new AtomicReference<>();
            ch.addReturnListener((code, reply, exchange, key, props, body) ->
                    returned.set("return " + code + " " + reply
                            + " exchange=" + exchange + " key=" + key));

            switch (command) {
                case "setup" -> {
                    requireArgs(args, 1);
                    setup(ch);
                }
                case "send" -> {
                    requireArgs(args, 4);
                    send(ch, returned, args[1],
                            Integer.parseInt(args[2]),
                            Boolean.parseBoolean(args[3]));
                }
                case "work" -> {
                    requireArgs(args, 2);
                    int seconds = Integer.parseInt(args[1]);
                    if (seconds < 1 || seconds > 600) {
                        throw new IllegalArgumentException(
                                "Use 1..600 seconds per lab run");
                    }
                    runWorker(ch, returned, seconds);
                }
                case "inspect" -> {
                    requireArgs(args, 1);
                    inspect(ch);
                }
                case "replay" -> {
                    requireArgs(args, 3);
                    if (!"--execute".equals(args[1])) {
                        throw new IllegalArgumentException(
                            "Replay requires explicit --execute flag");
                    }
                    int limit = Integer.parseInt(args[2]);
                    if (limit < 1 || limit > 20) {
                        throw new IllegalArgumentException(
                            "Replay limit must be 1..20");
                    }
                    replay(ch, returned, limit);
                }
                default -> throw new IllegalArgumentException(
                        "Unknown command: " + command);
            }
        }
    }

    private static void requireArgs(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                    "Wrong number of arguments for " + args[0]);
        }
    }
```

**Để có một file Java hợp lệ:** Các phần 6.1–6.5 là **những đoạn liên tiếp bên trong cùng class**. Chỉ phần 6.1 có `package`, `imports`, khai báo `class` và `main`; hãy **chèn phần 6.2–6.5 ngay trước dấu `}` đóng class cuối cùng ở phần 6.1**, giữ đúng indentation, và cuối cùng đóng class bằng một dấu `}`. Không tạo năm classes tách rời hoặc lặp lại package/imports.

### 6.2. Khai báo exchange, queues và hai vòng TTL

```java
    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN_EX, "direct", true);
        ch.exchangeDeclare(RETRY_EX, "direct", true);
        ch.exchangeDeclare(DLX_EX, "direct", true);

        // DLQ cuối: không auto-delete và không TTL trong lab.
        ch.queueDeclare(DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DLQ, DLX_EX, DEAD_KEY);

        // MAIN: reject(requeue=false) do broker chuyển tới DLQ.
        ch.queueDeclare(MAIN_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-dead-letter-exchange", DLX_EX,
                       "x-dead-letter-routing-key", DEAD_KEY));
        ch.queueBind(MAIN_Q, MAIN_EX, MAIN_KEY);

        // RETRY stage 1: sau 5s broker dead-letter về main exchange.
        ch.queueDeclare(RETRY_5_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-message-ttl", 5_000,
                       "x-dead-letter-exchange", MAIN_EX,
                       "x-dead-letter-routing-key", MAIN_KEY));
        ch.queueBind(RETRY_5_Q, RETRY_EX, RETRY_5_KEY);

        // RETRY stage 2: sau 30s broker dead-letter về main exchange.
        ch.queueDeclare(RETRY_30_Q, true, false, false,
                Map.of("x-queue-type", "classic",
                       "x-message-ttl", 30_000,
                       "x-dead-letter-exchange", MAIN_EX,
                       "x-dead-letter-routing-key", MAIN_KEY));
        ch.queueBind(RETRY_30_Q, RETRY_EX, RETRY_30_KEY);

        System.out.println("SETUP_OK main=" + MAIN_Q
                + " retry=[" + RETRY_5_Q + "," + RETRY_30_Q
                + "] dlq=" + DLQ);
    }
```

**Lý do khai báo DLX trước queue:** Khi queue declare mang `x-dead-letter-exchange`, RabbitMQ có thể kiểm quyền `configure` trên queue, `read` source và `write` trên DLX ngay lúc declaration. Dùng **user topology** với đủ quyền trong production. Queue đã tồn tại mà arguments khác sẽ gây `406 PRECONDITION_FAILED`; **không xóa queue để né lỗi** nếu còn dữ liệu.

### 6.3. Helper properties, mandatory publish và publisher confirm

```java
    private static AMQP.BasicProperties properties(
            String eventId, int retryCount, int replayCount) {
        Map<String, Object> headers = new HashMap<>();
        headers.put("x-retry-count", retryCount);
        headers.put("x-replay-count", replayCount);

        return new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2) // persistent
                .contentType("application/json")
                .contentEncoding("utf-8")
                .headers(headers)
                .build();
    }

    private static int countHeader(
            AMQP.BasicProperties props, String name) {
        Object raw = props.getHeaders() == null
                ? null : props.getHeaders().get(name);
        if (raw == null) {
            return 0;
        }
        try {
            int value = Integer.parseInt(String.valueOf(raw));
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException("Out-of-range " + name);
            }
            return value;
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Invalid header " + name, ex);
        }
    }

    private static void publishConfirmed(
            Channel ch, AtomicReference<String> returned,
            String exchange, String key,
            AMQP.BasicProperties props, byte[] body) throws Exception {
        // Một outstanding publish trên channel tại mỗi thời điểm.
        returned.set(null);
        ch.basicPublish(exchange, key, true, props, body);
        ch.waitForConfirmsOrDie(5_000);
        if (returned.get() != null) {
            throw new IllegalStateException(
                "Unroutable publish: " + returned.get());
        }
    }

    private static void send(
            Channel ch, AtomicReference<String> returned,
            String eventId, int failUntilAttempt,
            boolean permanent) throws Exception {
        if (!eventId.matches("[A-Za-z0-9._-]{1,80}")
                || failUntilAttempt < 0 || failUntilAttempt > 99) {
            throw new IllegalArgumentException("Invalid lab event");
        }
        Event event = new Event(eventId, failUntilAttempt, permanent);
        publishConfirmed(ch, returned, MAIN_EX, MAIN_KEY,
                properties(eventId, 0, 0), JSON.writeValueAsBytes(event));
        System.out.println("PUBLISHED_CONFIRMED id=" + eventId);
    }
```

**Hai tín hiệu phải đi cùng nhau:**

- `publisher confirm ACK`: broker đã chấp nhận publish theo queue/exchange semantics.
- Không có `basic.return` khi `mandatory=true`: message được route tới ít nhất một queue tại thời điểm publish.

Vì `basic.return` được broker gửi trước confirm trên cùng channel đối với unroutable mandatory publish, helper chờ confirm rồi kiểm cờ returned. Dùng **một outstanding publish mỗi lần** để đơn giản; production throughput cao cần correlation/confirm callbacks và xử lý returns đúng message ID. Với timeout hoặc kết nối mất, trạng thái có thể **UNKNOWN**; không ACK delivery nguồn.

### 6.4. Worker xử lý bounded retry bằng manual acknowledgement

```java
    private static void runWorker(
            Channel ch, AtomicReference<String> returned, int seconds)
            throws Exception {
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(seconds);
        int deliveries = 0;

        // Polling có giới hạn thời gian để demo dễ tái lập và dừng sạch.
        // Production nên dùng basicConsume + prefetch + lifecycle quản lý.
        while (System.nanoTime() < deadline) {
            GetResponse delivery = ch.basicGet(MAIN_Q, false);
            if (delivery == null) {
                Thread.sleep(200);
                continue;
            }
            deliveries++;
            processOne(ch, returned, delivery);
        }
        System.out.println("WORKER_STOP deliveries=" + deliveries);
    }

    private static void processOne(
            Channel ch, AtomicReference<String> returned, GetResponse d)
            throws Exception {
        long tag = d.getEnvelope().getDeliveryTag();
        String messageId = d.getProps().getMessageId();

        Event event;
        int retryCount;
        int replayCount;
        try {
            event = JSON.readValue(d.getBody(), Event.class);
            retryCount = countHeader(d.getProps(), "x-retry-count");
            replayCount = countHeader(d.getProps(), "x-replay-count");

            if (event == null || event.eventId() == null
                    || !event.eventId().matches("[A-Za-z0-9._-]{1,80}")
                    || !event.eventId().equals(messageId)
                    || event.failUntilAttempt() < 0
                    || event.failUntilAttempt() > 99
                    || retryCount >= MAX_ATTEMPTS) {
                throw new IllegalArgumentException("Invalid event/metadata");
            }
        } catch (com.fasterxml.jackson.core.JsonProcessingException
                 | IllegalArgumentException invalid) {
            // Payload sai format: lỗi vĩnh viễn, không retry vô hạn.
            ch.basicNack(tag, false, false);
            System.err.println("REJECT_INVALID id=" + messageId
                    + " reason=" + invalid.getClass().getSimpleName());
            return;
        }

        System.out.println("RECEIVED id=" + messageId
                + " attempt=" + retryCount
                + " replayCount=" + replayCount);

        if (event.permanent()) {
            ch.basicNack(tag, false, false);
            System.out.println("REJECT_PERMANENT id=" + messageId);
            return;
        }

        // Chỉ là công tắc GIẢ LẬP dependency đã được sửa cho bài lab.
        // Production KHÔNG bỏ qua nghiệp vụ dựa vào một biến môi trường.
        boolean dependencyFixed =
                Boolean.parseBoolean(
                    envOr("LAB_DEPENDENCY_FIXED", "false"))
                && event.failUntilAttempt() >= MAX_ATTEMPTS;
        boolean simulateFailure =
                !dependencyFixed
                && retryCount < event.failUntilAttempt();

        if (!simulateFailure) {
            // LAB ONLY: thay bằng transaction + inbox unique(event_id)
            // trong production; console log KHÔNG phải durable commit.
            System.out.println("BUSINESS_COMMIT_SIMULATED id="
                    + messageId + " attempt=" + retryCount);
            ch.basicAck(tag, false);
            return;
        }

        if (retryCount >= MAX_ATTEMPTS - 1) {
            // Lần thứ ba thất bại -> broker DLX của MAIN vào DLQ.
            ch.basicNack(tag, false, false);
            System.out.println("RETRY_EXHAUSTED_TO_DLX id=" + messageId
                    + " attempts=" + MAX_ATTEMPTS);
            return;
        }

        int nextRetryCount = retryCount + 1;
        String targetKey =
                nextRetryCount == 1 ? RETRY_5_KEY : RETRY_30_KEY;

        try {
            publishConfirmed(ch, returned, RETRY_EX, targetKey,
                    properties(messageId, nextRetryCount, replayCount),
                    d.getBody());
        } catch (Exception transferFailure) {
            // KHÔNG ACK bản gốc. Khi channel đóng, broker redeliver.
            // Publish có thể đã thành công: phải deduplicate theo eventId.
            System.err.println("TRANSFER_UNKNOWN_DO_NOT_ACK id="
                    + messageId + " target=" + targetKey);
            throw transferFailure;
        }

        ch.basicAck(tag, false);
        System.out.println("RETRY_SCHEDULED_CONFIRMED id=" + messageId
                + " nextRetryCount=" + nextRetryCount
                + " stage=" + targetKey);
    }
```

**Điểm kiểm chứng cốt lõi:** Khi message tạm thời lỗi, worker **không** gọi `basicNack(requeue=true)`. Nó tự publish sang retry queue và **chờ publisher confirm rồi mới ACK source**; message được TTL queue giữ trong khoảng thời gian tương ứng, sau đó RabbitMQ đưa về main queue.

**Không sao chép `x-death` thủ công:** Helper `properties()` tạo headers mới, chỉ mang `x-retry-count` và `x-replay-count`. TTL queue sẽ bổ sung `x-death.reason=expired` khi đưa message về main; ở lần app republish tiếp theo, mã lab cố ý không giữ header do broker sinh. **Retry budget là application count**, không phải cộng số `x-death`.

**Giới hạn thực hành:** `BUSINESS_COMMIT_SIMULATED` chỉ là log. Để đảm bảo không tạo hai payment/order side effects trong production, thay bằng database transaction/inbox idempotency có unique constraint như phần 11, sau đó ACK. Nếu DB commit thành công nhưng ACK bị mất, redelivery vẫn có thể xảy ra.

### 6.5. Quan sát không tiêu thụ DLQ và replay có giới hạn

```java
    private static void inspect(Channel ch) throws Exception {
        for (String queue : new String[] {
                MAIN_Q, RETRY_5_Q, RETRY_30_Q, DLQ }) {
            AMQP.Queue.DeclareOk state = ch.queueDeclarePassive(queue);
            System.out.println("QUEUE=" + queue
                    + " ready=" + state.getMessageCount()
                    + " consumers=" + state.getConsumerCount());
        }
        System.out.println("INSPECT_READ_ONLY; DLQ content not consumed");
    }

    private static void replay(
            Channel ch, AtomicReference<String> returned, int limit)
            throws Exception {
        int published = 0;
        for (int i = 0; i < limit; i++) {
            GetResponse dead = ch.basicGet(DLQ, false);
            if (dead == null) {
                System.out.println("DLQ_EMPTY");
                break;
            }

            long tag = dead.getEnvelope().getDeliveryTag();
            String messageId = dead.getProps().getMessageId();
            int replayCount;
            Event event;
            try {
                replayCount = countHeader(
                        dead.getProps(), "x-replay-count");
                event = JSON.readValue(dead.getBody(), Event.class);
                if (event == null || event.eventId() == null
                        || !event.eventId().equals(messageId)
                        || !messageId.matches("[A-Za-z0-9._-]{1,80}")) {
                    throw new IllegalArgumentException(
                            "Event ID mismatch or absent");
                }
            } catch (com.fasterxml.jackson.core.JsonProcessingException
                     | IllegalArgumentException invalid) {
                // Giữ bản gốc DLQ để điều tra, không drop.
                ch.basicNack(tag, false, true);
                System.err.println("REPLAY_BLOCKED_INVALID id="
                        + messageId);
                break;
            }

            if (replayCount >= MAX_REPLAYS) {
                // Giữ message ở DLQ; không tạo vòng replay vô hạn.
                ch.basicNack(tag, false, true);
                System.err.println("REPLAY_BLOCKED_LIMIT id="
                        + messageId + " replayCount=" + replayCount);
                break;
            }

            // Reset budget xử lý cho một lần operator-approved replay;
            // GIỮ NGUYÊN stable eventId và body, bỏ broker x-death headers.
            try {
                publishConfirmed(ch, returned, MAIN_EX, MAIN_KEY,
                        properties(messageId, 0, replayCount + 1),
                        dead.getBody());
            } catch (Exception failure) {
                System.err.println("REPLAY_UNKNOWN_DO_NOT_ACK_DLQ id="
                        + messageId);
                // Không ACK: channel bị đóng khi exception thoát ra.
                // Nếu publish đã success trước khi mất confirm, có duplicate.
                throw failure;
            }

            ch.basicAck(tag, false);
            published++;
            System.out.println("REPLAYED_CONFIRMED id=" + messageId
                    + " replayCount=" + (replayCount + 1));
        }
        System.out.println("REPLAY_COMPLETE moved=" + published);
    }
} // Kết thúc class RetryPipelineLab
```

**Cách ghép mã:** Để biên dịch, bỏ dấu `}` kết thúc class ở **cuối code block 6.1**, ghép liên tiếp nội dung các block **6.2, 6.3, 6.4, 6.5**; dấu `}` cuối phần 6.5 đóng class. Không copy những dòng Markdown xen giữa vào `.java`.

**Tại sao `inspect` không xem body và không thay đổi DLQ?** AMQP 0-9-1 không có thao tác “peek message” thông thường mà hoàn toàn không giao message. Gọi `basicGet(...,false)` rồi `basicNack(requeue=true)` để xem body **vẫn là một delivery**, có thể ảnh hưởng order/redelivery count. Vì vậy dry-run chỉ kiểm `queueDeclarePassive` và counts. Nếu cần review payload trước replay, xây một quy trình inspect/quarantine riêng trên hệ thống kiểm toán hoặc clone DR.

**Giới hạn của `replay`:** Nó không phân loại lại payload, không sửa schema và không loại duplicate business side effects. Sau một lần replay, nếu event vẫn lỗi, nó quay vào DLQ với `x-replay-count=1` và CLI **không phát lại lần nữa** cho đến khi có quyết định khắc phục khác. Đừng “giải quyết” bằng cách xóa header đếm để chạy vô hạn.

### 6.6. Một bất biến cần nhớ khi đọc code

```text
Transient retry:
  source delivery → retry exchange confirmed → ACK source

Final reject:
  source delivery → NACK(requeue=false) → broker DLX (at-most-once lab)

Operator replay:
  DLQ delivery → main exchange confirmed → ACK DLQ
```

Nếu bước publish sang retry/main thất bại hoặc không rõ kết quả, **KHÔNG ACK source/DLQ**. Khi channel đóng, unacked delivery thường được requeue. Có thể phát sinh duplicate nếu publish đã thành công nhưng confirm không về; cần **idempotent consumer**. Không được nhầm đây với một giao dịch exactly-once giữa hai queue.

## 7. Chạy pipeline từ đầu đến cuối

Mở một terminal tại project `retry-pipeline-lab` và khởi động RabbitMQ bằng Compose theo phần 3. Sau đó đặt môi trường Java Client:

```bash
export RABBITMQ_HOST='127.0.0.1'
export RABBITMQ_VHOST='retry_lab'
export RABBITMQ_USER='lab_admin'
export RABBITMQ_PASSWORD="$RABBITMQ_LAB_PASSWORD"

# Thực hiện khi đã lưu pom.xml + RetryPipelineLab.java theo phần 4–6:
mvn -q -DskipTests package

# Mọi lệnh chạy trong cùng project, dùng shaded JAR Maven sinh ra:
java -jar target/retry-pipeline-lab-1.0.0.jar setup
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

**Các lệnh là hướng dẫn cho người học**, chưa được thực thi trong quá trình soạn nội dung bài. Nếu Maven báo class/file chưa hợp lệ, kiểm đã ghép các phương thức 6.2–6.5 **bên trong** class đúng theo chỉ dẫn, chỉ có một class-opening/closing. Nếu broker yêu cầu TLS, thay ConnectionFactory theo security profile của môi trường; không tắt SSL verification chỉ để test.

### 7.1. Chặng A — ba event xử lý thành công ở các attempt khác nhau

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-ok-001 0 false
java -jar target/retry-pipeline-lab-1.0.0.jar send E-5s-001 1 false
java -jar target/retry-pipeline-lab-1.0.0.jar send E-35s-001 2 false

# Poll main queue trong tối đa 45 giây để quan sát cả 5s + 30s:
java -jar target/retry-pipeline-lab-1.0.0.jar work 45
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Kết quả logic cần có:

| Event | Lần xử lý đầu | Sau 5s | Sau 30s | Kết quả cuối |
| --- | --- | --- | --- | --- |
| `E-ok-001` | Thành công | Không | Không | `BUSINESS_COMMIT_SIMULATED attempt=0` |
| `E-5s-001` | Transient fail, count=1 | Thành công | Không | `BUSINESS_COMMIT_SIMULATED attempt=1` |
| `E-35s-001` | Transient fail, count=1 | Transient fail, count=2 | Thành công | `BUSINESS_COMMIT_SIMULATED attempt=2` |

**Không yêu cầu đúng đến từng mili-giây:** TTL là **giới hạn tồn tại trong queue**, không phải job scheduler bảo đảm consumer nhận chính xác tại giây thứ 5/35. Queue backlog, node load, network và polling 200ms khiến thời điểm giao thực tế dao động.

### 7.2. Chặng B — hết budget đi vào DLQ

Chỉ sau khi Chặng A xong và các queues lab đang không còn dữ liệu cũ:

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-exhaust-001 3 false
java -jar target/retry-pipeline-lab-1.0.0.jar work 45
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Log phải cho thấy:

```text
RECEIVED id=E-exhaust-001 attempt=0
RETRY_SCHEDULED_CONFIRMED id=E-exhaust-001 nextRetryCount=1 stage=retry.5s
RECEIVED id=E-exhaust-001 attempt=1
RETRY_SCHEDULED_CONFIRMED id=E-exhaust-001 nextRetryCount=2 stage=retry.30s
RECEIVED id=E-exhaust-001 attempt=2
RETRY_EXHAUSTED_TO_DLX id=E-exhaust-001 attempts=3
```

Lệnh `inspect` nên cho thấy `orders.dlq ready=1` nếu không có consumer DLQ và không có event khác. Đây **không phải** kết luận message đã được nghiệp vụ xử lý; nó đã được **cách ly**.

### 7.3. Chặng C — replay sau khi sửa dependency (mô phỏng)

**Trước khi chạy**, xem vhost/queue lab và bảo đảm **chỉ có event muốn phát lại** trong DLQ:

```bash
# Không chạm vào DLQ payload:
java -jar target/retry-pipeline-lab-1.0.0.jar inspect

# Hành động có tác dụng CHUYỂN message, cần operator chủ động:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1

# Chỉ trong bài lab: mô phỏng downstream dependency đã được sửa.
export LAB_DEPENDENCY_FIXED=true
java -jar target/retry-pipeline-lab-1.0.0.jar work 10
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
unset LAB_DEPENDENCY_FIXED
```

Kỳ vọng `REPLAYED_CONFIRMED id=E-exhaust-001 replayCount=1`, rồi worker ghi `BUSINESS_COMMIT_SIMULATED` ở attempt=0 trong điều kiện dependency được mô phỏng đã hoạt động. Công tắc `LAB_DEPENDENCY_FIXED` **không phải cơ chế xử lý lỗi production**; trong hệ thống thực, dependency đã được phục hồi, payload/schema đã được sửa bằng quy trình có audit, hoặc code nghiệp vụ đã được deploy trước khi replay.

### 7.4. Chặng D — poison message không được replay vô hạn

```bash
java -jar target/retry-pipeline-lab-1.0.0.jar send E-poison-001 0 true
java -jar target/retry-pipeline-lab-1.0.0.jar work 8
java -jar target/retry-pipeline-lab-1.0.0.jar inspect

# Lab operator thử replay đúng một lần:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1
java -jar target/retry-pipeline-lab-1.0.0.jar work 8

# Lần replay thứ hai phải bị chặn và giữ message ở DLQ:
java -jar target/retry-pipeline-lab-1.0.0.jar replay --execute 1
java -jar target/retry-pipeline-lab-1.0.0.jar inspect
```

Kỳ vọng lần cuối thấy `REPLAY_BLOCKED_LIMIT` và message **vẫn ở DLQ**. Đây là intentional safety gate; không nên “khắc phục” bằng cách sửa `MAX_REPLAYS` sang 999. Với message có dữ liệu invalid, cần **quy trình sửa/kiểm schema** hoặc đánh dấu bỏ qua có phê duyệt, không replay tự động.

### 7.5. Các đầu ra cần ghi vào báo cáo

| Thời điểm | Cần chụp/log | Tại sao |
| --- | --- | --- |
| Sau `setup` | Exchanges, queues, arguments, bindings | Chứng minh topology đã đúng |
| Sau `send` | Event ID, publisher confirm/return | Đã nhận trách nhiệm publish |
| Sau lỗi đầu | Retry key + x-retry-count=1 | Chuyển stage đúng |
| Sau lỗi hai | Retry key + x-retry-count=2 | Không vô hạn |
| Sau lỗi ba | DLQ ID, x-death.reason=rejected | Final broker DLX |
| Trước replay | DLQ ready count, run ID, approval | Scope replay |
| Sau replay | Confirm ACK + DLQ ACK log, replayCount=1 | Chuyển data đã được xác nhận |
| Sau worker mới | Business ID receipt, backlog | Luồng thực sự hồi phục |
| Sau poison replay | Blocked limit, DLQ giữ message | Stop condition hoạt động |

## 8. Xác minh topology và header trực tiếp trên RabbitMQ

### 8.1. Lệnh read-only dùng trong lab

```bash
docker compose exec rabbitmq rabbitmqctl list_exchanges \
  -p retry_lab name type durable

docker compose exec rabbitmq rabbitmqctl list_queues \
  -p retry_lab name type durable arguments \
  messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings \
  -p retry_lab source_name destination_name \
  destination_kind routing_key arguments

docker compose exec rabbitmq rabbitmqctl list_policies -p retry_lab
```

Nếu một queue có tên đúng nhưng arguments khác, `setup` có thể thất bại `406 PRECONDITION_FAILED`. Đừng xóa queue trong vhost dùng chung. Trong lab cô lập, chọn một vhost mới hoặc dọn từng resource bằng quy trình đã xác định không còn dữ liệu cần giữ.

### 8.2. Đọc `x-death` mà không dùng replay CLI

Khi message đã tới DLQ, broker thêm `x-death` (AMQP 0-9-1), ghi lịch sử dead-letter **theo cặp source queue/reason**. Có thể dùng consumer thử trong **vhost lab** với manual ACK, đọc headers và NACK requeue=true để bảo toàn nếu chưa quyết định xử lý. Nhưng việc này **vẫn tạo delivery và có thể ảnh hưởng thứ tự/headers**; không gọi là read-only peek.

Các trường quan trọng:

| Header | Khi nào xuất hiện | Ý nghĩa |
| --- | --- | --- |
| `x-death.queue` | Khi broker dead-letter | Queue nơi message bị dead-letter |
| `x-death.reason=rejected` | Worker final NACK false | Không requeue vì lỗi vĩnh viễn/hết attempts |
| `x-death.reason=expired` | Retry queue TTL hết hạn | Broker trả từ retry queue về main |
| `x-death.count` | Nhiều lần death cùng queue/reason | Không phải tổng số business attempts |
| `x-first-death-queue` | Lần death đầu | Source đầu tiên |
| `x-last-death-queue` | Lần death mới nhất | Source gần nhất |
| `x-retry-count` | Do code khi republish | Bộ đếm attempt ứng dụng dùng |
| `x-replay-count` | Do replayer | Bộ đếm operator replay, không sửa x-death |

**Lưu ý với code bài:** Khi worker **republish** sang retry exchange, nó tạo BasicProperties mới nên không chuyển tiếp `x-death` của TTL trước đó. Vì vậy DLQ message cuối có thể chỉ cho thấy broker reject ở `orders.work`; **log event ID và `x-retry-count`** là nguồn xác định chuỗi ba attempts.

### 8.3. Khi source queue empty nhưng DLQ empty

Đừng lập tức kết luận “không có lỗi”:

1. Publisher ban đầu có `basic.return` hoặc chưa được confirm?
2. Worker có `ACK` sau success, chứ không fail?
3. Worker có republish retry thành công? Message đang ở `orders.retry.5s`/`30s`?
4. Đã đến thời hạn TTL và được route về main chưa?
5. Main `basicNack(requeue=false)` đã được broker nhận chưa?
6. DLX `orders.dlx`, binding `dead.orders` và DLQ có tồn tại/khả dụng không?
7. DLQ có consumer nào đang ACK quá nhanh hoặc TTL/purge không?
8. Queue arguments có bị policy/x-args khác override không?

Luôn so từng **messageId** và logs, đừng chỉ xem một con số `messages_ready`.

## 9. Kiểm thử thuộc tính retry budget bằng ma trận

| Case | Input | Đường đi cần chứng minh | Kết quả |
| --- | --- | --- | --- |
| T1 | `E-ok-001 0 false` | Main attempt 0 | ACK, DLQ không tăng |
| T2 | `E-5s-001 1 false` | Main → 5s retry → Main | ACK ở attempt 1 |
| T3 | `E-35s-001 2 false` | Main → 5s → Main → 30s → Main | ACK ở attempt 2 |
| T4 | `E-exhaust-001 3 false` | Main → 5s → Main → 30s → Main → DLX | DLQ, retry count=2 |
| T5 | `E-poison-001 0 true` | Main → DLX ngay | DLQ, reason rejected |
| T6 | Replay E-exhaust sau dependency fixed | DLQ → Main | Confirm và ACK DLQ, business success |
| T7 | Replay E-poison hai lần | DLQ → Main → DLQ, rồi bị chặn | Không tạo loop vô hạn |
| T8 | Bỏ binding `retry.5s` trong lab rồi transient fail | Main→retry publish mandatory returned | Không ACK nguồn khi unroutable |
| T9 | Tắt broker trước publish confirm | Kết quả UNKNOWN | Original không được ACK, có thể redeliver |
| T10 | Restart worker sau khi nhận nhưng trước ACK | Source redelivery | Cần inbox idempotency |
| T11 | DLQ target unavailable khi final reject | Classic DLX at-most-once risk | Phải giải thích nguy cơ mất |
| T12 | Queue đã tồn tại với x-args khác | `setup` lỗi 406 | Không xóa queue có dữ liệu |

Các hàng T8–T12 là **kịch bản mở rộng** cần mô phỏng trong **vhost hoặc cluster thử nghiệm riêng**. Không dừng broker/xóa binding đang dùng thật để chứng minh một tình huống.

### 9.1. Assertion quan trọng nhất cho chuỗi retry

Một event có `failUntilAttempt=2` phải có tối đa ba business attempts:

```text
received(E-35s-001, attempt=0)
retryScheduled(E-35s-001, nextRetryCount=1, retry.5s)
received(E-35s-001, attempt=1)
retryScheduled(E-35s-001, nextRetryCount=2, retry.30s)
received(E-35s-001, attempt=2)
businessCommitted(E-35s-001)
```

Điểm cần kiểm là **không có attempt=3**, không có infinite requeue và sau success **không tự vào DLQ**. Khi có duplicate do network/confirm ambiguity, số lần **physical delivery** có thể nhiều hơn, nhưng **idempotency** phải đảm bảo side effect nghiệp vụ tối đa một lần.

### 9.2. Sai thời gian chờ không có nghĩa thuật toán sai

RabbitMQ TTL/dead-letter **không phải cơ chế deadline scheduler chính xác**: 5 giây là thời gian tối thiểu message chờ trong retry queue trước khi eligible expiry; load, scan, queue ordering và consumer availability có thể làm delivery muộn hơn. Với per-message TTL, head-of-line blocking còn đáng chú ý hơn; bài chọn **fixed per-queue TTL** để giảm sai lệch do nhiều TTL khác nhau trong cùng một queue.

## 10. Công cụ replay: từ thao tác lab sang runbook vận hành

**Replay khác retry tự động.** Retry là phản ứng định trước của worker khi gặp lỗi tạm thời; replay là **quyết định của operator** sau khi đã phân tích nguyên nhân, tác động, mức an toàn và event IDs. Replay có thể kích hoạt lại thanh toán/email/inventory; một công cụ không có guardrails dễ gây sự cố mới.

### 10.1. Luồng thao tác an toàn

```mermaid
flowchart TD
    A["DLQ có message cần xem xét"] --> B["Kiểm queue counts, incident ID,<br/>payload audit không có PII"]
    B --> C{"Nguyên nhân đã được sửa?<br/>Downstream healthy?"}
    C -->|"Không"| HOLD["Giữ DLQ, không replay"]
    C -->|"Có"| D{"Business owner phê duyệt<br/>scope/batch/rate?"}
    D -->|"Không"| HOLD
    D -->|"Có"| E["Lấy một delivery từ DLQ<br/>manual ACK mode"]
    E --> F{"Schema, eventId,<br/>replayCount hợp lệ?"}
    F -->|"Không"| G["NACK requeue=true và dừng<br/>điều tra data"]
    F -->|"Có"| H["Publish về main<br/>mandatory + confirm"]
    H --> I{"ACK confirm và<br/>không bị basic.return?"}
    I -->|"Không / UNKNOWN"| J["KHÔNG ACK DLQ<br/>đóng/recover channel; đối soát"]
    I -->|"Có"| K["ACK bản DLQ<br/>ghi audit messageId"]
    K --> L{"Còn trong batch limit?"}
    L -->|"Có"| E
    L -->|"Không"| END["Kết thúc, đối soát inbox/DLQ"]
```

**Điểm chưa có ở CLI lab:** Không lọc theo individual event IDs hoặc diễn giải schema business nâng cao. Nó xử lý **các messages sẵn có theo thứ tự DLQ**, tối đa 20 mỗi lệnh. Production replayer thường cần **review/approval ticket, allowlist event IDs hoặc incident ID, rate limiter, idempotency lookup, max age, audit database, RBAC và emergency stop**. Không sử dụng nguyên xi CLI này để replay một DLQ đang chứa dữ liệu khách hàng.

### 10.2. Ba lớp giới hạn

| Giới hạn | Ở đâu | Chặn được gì? | Không thay thế |
| --- | --- | --- | --- |
| `MAX_ATTEMPTS=3` | Worker/main queue | Retry tạm thời vô hạn | DLQ replay loop |
| `MAX_REPLAYS=1` | Replay metadata | Requeue lại DLQ rồi replay mãi | Business dedup |
| `--execute LIMIT=1..20` | CLI operator | Batch quá lớn trong một lần chạy | Phê duyệt, event ID filtering |

Một message lỗi vĩnh viễn có thể bị replay **một lần**, sau đó quay về DLQ với count=1 và bị giữ lại. Nếu producer/replayer gửi message với **eventId khác cho cùng business operation**, cả ba bộ giới hạn trên đều không thể phát hiện đó là **side effect trùng**; vì vậy cần khóa idempotency ở business layer.

### 10.3. Replay không sửa dữ liệu sai một cách âm thầm

Nếu payload sai schema, **không** cho replayer tự đổi field, làm rỗng dữ liệu nhạy cảm hoặc sửa `orderId` để “cho qua”. Quy trình chuẩn:

1. Phân loại lỗi: schema/contract, thiếu reference data, bug handler hay dịch vụ hạ nguồn tạm mất.
2. Nếu sửa **consumer code**, triển khai bản fix và regression test trước khi replay.
3. Nếu cần **sửa dữ liệu**, tạo **corrected event mới** có audit/reference tới original event ID, business approval và contract version rõ ràng.
4. Nếu message không được phép xử lý, đánh dấu **quarantine/dismissed** trong hệ thống audit, không purge âm thầm.
5. So sánh số **được replay**, **đã business commit**, **vẫn lỗi**, **duplicate** và **bị giữ lại**.

### 10.4. Không trộn lẫn audit của broker và business

`REPLAYED_CONFIRMED id=E1` chỉ nói RabbitMQ đã nhận bản publish mới và không return trong cấu hình bài. Nó **không** nói business đã cập nhật database. Ghi thêm **business receipt ID**, transaction ID hoặc inbox record để kiểm chứng luồng sau replay.

## 11. Đạt đúng một side effect nghiệp vụ bằng inbox idempotency

RabbitMQ với manual ACK và publisher confirms cho khả năng **at-least-once delivery** trong các điều kiện phù hợp, nhưng **không hứa exactly-once business execution**. Kể cả pipeline được thiết kế tốt, có thể xảy ra:

```text
1. Consumer nhận E42.
2. Database COMMIT order/payment thành công.
3. Process chết trước basicAck.
4. RabbitMQ redeliver E42.
5. Consumer nhận E42 một lần nữa.
```

Nếu handler luôn thực hiện side effect, business bị xử lý hai lần. Cách phổ biến là **transactional inbox**:

### 11.1. Schema ví dụ PostgreSQL

```sql
CREATE TABLE consumer_inbox (
  consumer_name TEXT NOT NULL,
  event_id      TEXT NOT NULL,
  processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
```

Để xử lý một message trong cùng transaction với business update:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id)
VALUES ('billing-worker', 'E42')
ON CONFLICT DO NOTHING
RETURNING event_id;

-- Nếu không có row được INSERT: event đã xử lý -> COMMIT và ACK.
-- Nếu có row mới: thực hiện UPDATE/INSERT business cùng transaction.
-- Ví dụ minh họa; câu lệnh business thực phụ thuộc schema của hệ thống.

COMMIT;
-- Chỉ sau COMMIT thành công mới basicAck delivery.
```

**Quan trọng:** Nếu business update lỗi, transaction rollback cả inbox insert. Nếu inbox row đã tồn tại, không thực hiện side effect lần nữa. Khi hệ thống gọi API ngoài transaction (payment gateway), phải dùng **idempotency key** ở API đó hoặc outbox/saga/compensation, vì inbox database đơn lẻ không khiến side effect ngoài DB thành nguyên tử.

### 11.2. Hai loại duplicate cần theo dõi

| Loại | Nguyên nhân | Điều cần đảm bảo |
| --- | --- | --- |
| **Physical message duplicate** | Publish confirm/ACK ambiguity, redelivery, replay | Không làm tăng side effect |
| **Logical event duplicate** | Producer gửi lại cùng order với eventId mới | Dedup theo business key/transaction contract |

Nếu producer sử dụng `UUID.randomUUID()` mỗi lần retry một event không thành công, nó có thể biến một sự kiện logic thành nhiều IDs khác nhau. **Event ID phải được tạo tại nguồn một lần**, lưu trong outbox và giữ nguyên qua retry/replay.

### 11.3. Transactional outbox ở publisher

Producer nhận yêu cầu tạo order và ghi **orders row + outbox event** trong một database transaction. Một relay publish event sang RabbitMQ, dùng confirms rồi đánh dấu outbox đã được gửi. Relay crash giữa confirm và mark-sent có thể publish duplicate, nhưng **inbox consumer dedup** giúp giữ đúng một business effect.

```mermaid
flowchart LR
    API["Create order API"] --> TX[("Orders DB transaction<br/>order + outbox E42")]
    TX --> RELAY["Outbox relay<br/>confirm + retry"]
    RELAY --> RMQ[("RabbitMQ pipeline")]
    RMQ --> INBOX[("Consumer inbox<br/>UNIQUE(event_id)")]
    INBOX --> BIZ["Business DB commit"]
```

Với pipeline retry/DLQ, outbox cũng giúp **khôi phục logical events** nếu một bước broker at-most-once DLX hoặc mất volume làm mất message vật lý. Điều này cần **retention của outbox và nguồn dữ liệu** đáp ứng RPO thực tế, không chỉ thêm một table rồi coi là RPO=0.

## 12. Mở rộng Spring AMQP mà không làm mất invariant

Với Spring Boot, topology nên do **deployment/IaC/RabbitAdmin với user riêng** tạo. Runtime worker dùng `@RabbitListener`, manual acknowledgement và `RabbitTemplate` có **correlated publisher confirms + mandatory returns**. Tránh tình huống framework tự ACK trước khi retry publish được broker confirm.

### 12.1. Cấu hình minh họa Spring Boot 3.x

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: retry_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    # Khi topology do hạ tầng quản lý, không auto-create AmqpAdmin.
    dynamic: false
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        default-requeue-rejected: false
```

`acknowledge-mode: manual` nghĩa là listener phải **tự ACK/NACK**. Nó khác với Spring `AUTO` (container ACK sau listener thành công) và Java Client `autoAck=true` (broker coi delivery đã ACK ngay khi giao). Nếu dùng manual ACK, đừng giả định một ngoại lệ Java tự làm message đi DLX; phải hiểu error handler và quyết định nack cụ thể.

### 12.2. Mẫu republish trong listener dùng CorrelationData

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import java.util.concurrent.TimeUnit;

@Component
public class RetryDispatchListener {
    private final RabbitTemplate template;

    public RetryDispatchListener(RabbitTemplate template) {
        this.template = template;
    }

    @RabbitListener(queues = "orders.work", ackMode = "MANUAL")
    public void onMessage(Message inbound, Channel channel)
            throws Exception {
        long tag = inbound.getMessageProperties().getDeliveryTag();
        String id = inbound.getMessageProperties().getMessageId();

        // Mẫu riêng lẻ cho trường hợp worker đã xác định:
        // đây là transient failure ở attempt 0, cần retry 5s.
        MessageProperties p = new MessageProperties();
        p.setContentType("application/json");
        p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        p.setMessageId(id);
        p.setHeader("x-retry-count", 1);
        p.setHeader("x-replay-count", 0);
        Message outgoing = new Message(inbound.getBody(), p);

        CorrelationData correlation = new CorrelationData(id);
        try {
            template.send(
                    "orders.retry", "retry.5s", outgoing, correlation);
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Retry publish not safely confirmed");
            }
            channel.basicAck(tag, false);
        } catch (Exception publishUnknown) {
            // KHÔNG ACK source khi outcome chưa rõ.
            // Ở production: đóng/recover consumer channel có kiểm soát,
            // theo dõi UNKNOWN và dựa vào inbox idempotency.
            throw publishUnknown;
        }
    }
}
```

**Đây là đoạn minh họa một nhánh, không phải worker production hoàn chỉnh.** Nó cố định stage `retry.5s` và headers, không đọc current `x-retry-count`, không phân loại permanent/transient, không có database idempotency và không quản lý recovery của listener container khi outcome UNKNOWN. Khi triển khai thật, chuyển logic của `processOne` sang một service được kiểm thử, dùng **publisher connection/channel được cấu hình độc lập phù hợp**, và bảo đảm hệ thống không ACK/NACK hai lần.

Spring `CorrelationData.getFuture()` báo publisher confirm, `getReturned()` dùng khi publisher returns/mandatory được cấu hình đúng. Với phiên bản Spring AMQP cụ thể, kiểm cách framework phân phối returned message và completion ordering. Nếu publish timeout, **không ACK delivery gốc**, không gọi `basicNack(requeue=true)` rồi tiếp tục dùng cùng channel có state không rõ một cách tùy tiện.

### 12.3. Tại sao không chỉ dùng Spring RetryInterceptor?

Spring AMQP hỗ trợ **stateless/stateful retry interceptor + backoff + recoverer**, có thể đáp ứng một phần bài toán. Tuy nhiên:

| Cách làm | Retry chờ ở đâu? | Giới hạn |
| --- | --- | --- |
| Retry interceptor trong listener | Trong process/JVM/container listener | Process restart làm thay đổi state; dễ giữ thread/consumer slot |
| TTL retry queues | Messages nằm trong RabbitMQ durable queues | Broker TTL không bảo đảm lịch chính xác; DLX hop có failure modes |
| Spring `RepublishMessageRecoverer` | Ứng dụng publish error event | Cần publisher confirms và ý nghĩa ACK/metadata riêng |
| Broker `basicNack(requeue=false)` vào DLX | Broker republish tới DLX | Classic/default at-most-once DLX |
| Quorum native delayed retries | Broker quản lý trì hoãn theo version/config | Phải hiểu quorum queue semantics và điều kiện triển khai |

Bài chọn **TTL retry queues** vì chúng thể hiện exchange/binding/DLX/TTL trực quan và message chờ nằm ngoài process ứng dụng. Với workload thực, chọn **một owner rõ ràng cho mỗi retry decision**; không bật cả nhiều RetryInterceptor, manual republish và auto requeue không kiểm soát, vì một lỗi có thể bị nhân số attempts hoặc tạo loop.

## 13. Fault-injection: thử các đoạn chuyển tiếp dễ mất/trùng

Trong production, “một message chưa tới DLQ” có thể xuất phát từ publish không route được, queue TTL chưa hết, source delivery chưa ACK, DLX at-most-once drop hoặc DLQ consumer đã ACK ngay. Bài thực hành hoàn chỉnh phải có **negative tests**, không chỉ luồng thuận.

### 13.1. Lỗi binding trên retry exchange

Chạy trong **một vhost lab khác** hoặc sau khi đã giữ lại dữ liệu cần thiết:

1. Deploy topology như phần 6.
2. Cố ý bỏ một binding `orders.retry --retry.5s--> orders.retry.5s` trong **lab mới**.
3. Publish `E-routefail-001 1 false`.
4. Worker thử publish tới `orders.retry` key `retry.5s` với `mandatory=true`.
5. Broker có thể gửi `basic.return NO_ROUTE` rồi confirm ACK của exchange publish; helper phát hiện **unroutable** và ném exception.
6. Worker **không basicAck** delivery nguồn; sau channel/connection đóng, RabbitMQ redeliver.
7. Khôi phục binding, khởi động worker lại và xác minh event đi tiếp.

**Đạt khi:** Không ACK/delete source trong lúc retry publish không route được. **Chú ý:** Broker confirm ACK và `basic.return` **không mâu thuẫn**; confirm là publish đã được xử lý, returned nói route không tới queue phù hợp.

### 13.2. Crash sau confirm nhưng trước ACK nguồn

Với một **bản sao lab** của class `RetryPipelineLab`, thêm một failpoint ngay **trước** `ch.basicAck(tag, false)` trong nhánh retry sau khi `publishConfirmed` trả về:

```java
// LAB FAULT INJECTION ONLY - không giữ đoạn này trong production!
if (Boolean.parseBoolean(
        System.getenv().getOrDefault("LAB_CRASH_BEFORE_ACK", "false"))) {
    System.err.println("SIMULATED_CRASH_AFTER_CONFIRM");
    Runtime.getRuntime().halt(42);
}
// ch.basicAck(tag, false) chỉ chạy nếu không có failpoint.
```

Sau khi dừng đột ngột, **bản retry đã được broker xác nhận**, nhưng bản source ban đầu chưa ACK. Khi broker phát hiện connection đã mất, nó có thể redeliver source; do đó một event ID có **nhiều copies vật lý**. Mở lại worker với flag đã tắt, chờ các queues drain và kiểm **inbox business unique ID** không tạo side effect trùng.

**Đạt khi:** Không gọi đây là bug RabbitMQ; chỉ ra đúng cửa sổ **dual-write without distributed transaction** và nêu biện pháp idempotency.

### 13.3. Crash sau business DB commit nhưng trước ACK

Nếu đã xây inbox thật:

1. Consumer nhận `E-commit-001`.
2. Thực hiện transaction inbox+business và COMMIT thành công.
3. Dừng process ngay trước khi `basicAck`.
4. Cho broker redeliver sau khi connection chết.
5. Consumer thấy `inbox(consumer,eventId)` đã tồn tại và **không làm business effect lần nữa**; ACK delivery.

**Đạt khi:** Business side effect count=1 dù physical delivery count lớn hơn 1. Không dùng `System.out.println` làm bằng chứng đã commit transaction.

### 13.4. DLX missing hoặc target không có quorum

Với classic main queue lab, tạo một kịch bản tách biệt có DLX missing/sai binding, rồi final NACK. Kỳ vọng message có nguy cơ **bị discard** vì broker dead-letter mặc định at-most-once. **Không xóa DLX đang giữ dữ liệu thật để tái hiện.**

Với source quorum và `at-least-once dead-lettering`, nếu target không thể confirm, message có thể **được giữ ở source** để retry nội bộ; nhưng phải có cấu hình `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, topology và tính tương thích đúng. Không đánh đồng việc main queue là quorum với toàn bộ pipeline được đảm bảo at-least-once.

### 13.5. Consumer chạy nhiều bản và không giữ FIFO toàn cục

Khi có nhiều consumers trên main queue, message mới có thể được xử lý trước một message cũ đang ở `orders.retry.30s`. Retry delay **phá vỡ thứ tự xử lý nghiêm ngặt** dù original publish order đúng.

Nếu nghiệp vụ cần thứ tự theo `orderId`, áp dụng sequencing/aggregateVersion, per-key partitioning, single-active-consumer cho queue phù hợp hoặc transactional conflict controls. Không hứa một pipeline retry queues luôn giữ FIFO business processing; một event cũ hồi lại sau 30s có thể ghi đè state mới nếu handler không kiểm version.

## 14. Bộ tiêu chí kiểm thử: function, safety, operations

### 14.1. Functional assertions

| Nhóm | Tiêu chí PASS | Bằng chứng |
| --- | --- | --- |
| Topology | Đủ 3 exchanges, 4 queues, bindings và DLX đúng | `list_exchanges/list_queues/list_bindings` |
| Producer | Message persistent, stable messageId, confirmed và không return | `PUBLISHED_CONFIRMED` + broker metrics |
| Retry stage 1 | Failure ở attempt 0 route đúng `retry.5s` | `RETRY_SCHEDULED_CONFIRMED count=1` |
| Retry stage 2 | Failure ở attempt 1 route đúng `retry.30s` | `... count=2` |
| Retry budget | Không có application attempt >=3 | Logs/ID audit |
| Success | Business commit rồi ACK; không vào DLQ | Inbox/business state |
| Final reject | DLQ nhận với `x-death.reason=rejected` | DLQ receipt + headers |
| Replay | Confirm trước khi ACK DLQ | Replay audit |
| Replay max | Second replay bị chặn và DLQ giữ message | `REPLAY_BLOCKED_LIMIT` |
| Missing binding | Không ACK nguồn khi retry publish bị return | Fault injection |

### 14.2. Safety assertions

- Không mất event khi worker chết giữa **retry publish và source ACK**, giả định broker source queue/volume còn dữ liệu; chấp nhận **duplicates** và xử lý bằng inbox.
- Không dùng listener `autoAck=true` trong Java Client; trong Spring Manual ACK đúng protocol.
- Khi publish timeout/UNKNOWN, **không tự ACK** bản nguồn hay bản DLQ.
- Không purge/delete queues chỉ vì test không đạt.
- Không replay message ngoài scope/approval; trong lab CLI chỉ có batch cap, production phải tăng guardrails.
- Không cấp quyền admin cho mọi application runtime.
- Khi DLQ chứa invalid/poison message, biết **giữ lại có kiểm soát** thay vì loop.
- Không coi classic queue single-node hoặc DLX at-most-once là data-safe qua broker/host loss.

### 14.3. Operational assertions

```text
Metric/Signal                    Healthy expectation for controlled lab
----------------------------------------------------------------------
Retry queue ready                grows briefly, drains after TTL
Main unacked                     near zero after worker finishes
Main/Retry/DLQ binding errors    zero
DLQ ready                        increases only for exhausted/permanent
Replayed confirmations           <= approved batch limit
Replay count on second attempt   blocked
Consumer business duplicate      zero (when DB inbox implemented)
Publisher confirms UNKNOWN      investigated, never silently ACKed
```

Không dùng `message count = 0` làm bằng chứng duy nhất: message có thể đã bị DLX drop, DLQ consumer ACK hoặc source không nhận publish. Đối soát bằng event IDs và business receipts.

## 15. Một production topology có thể dùng policy thay vì x-arguments

Trong lab, `setup()` hardcode `x-message-ttl` và `x-dead-letter-exchange` để minh họa. Với production, RabbitMQ khuyến nghị **policies** khi cần cập nhật TTL/DLX mà không recreate queue. Các queue đã tạo với x-arguments cố định có thể **ưu tiên hơn policy cùng key**, do đó việc thêm một policy mới **không mặc định thay đổi effective configuration**.

### 15.1. Policies ví dụ cho retry queues

```bash
# Chỉ trong vhost thử nghiệm có queue KHÔNG hardcode x-args tương ứng.
rabbitmqctl set_policy -p retry_lab RETRY_5_TTL \
  '^orders[.]retry[.]5s$' \
  '{"message-ttl":5000,"dead-letter-exchange":"orders.events",
    "dead-letter-routing-key":"orders.created"}' \
  --apply-to queues --priority 20

rabbitmqctl set_policy -p retry_lab RETRY_30_TTL \
  '^orders[.]retry[.]30s$' \
  '{"message-ttl":30000,"dead-letter-exchange":"orders.events",
    "dead-letter-routing-key":"orders.created"}' \
  --apply-to queues --priority 20

rabbitmqctl list_policies -p retry_lab
rabbitmqctl list_queues -p retry_lab name arguments policy
```

Đây là **ví dụ giải thích policy**, không phải bước bổ sung phải chạy lên các queues lab đã hardcode cùng keys. Trong RabbitMQ, một queue có thể match nhiều policies nhưng policy có **priority cao nhất** được chọn; đừng tạo một policy priority cao hơn chỉ chứa DLX rồi vô tình bỏ mất TTL/max-length keys của policy cũ.

### 15.2. DLX cuối cho main

```bash
rabbitmqctl set_policy -p retry_lab MAIN_DLX \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 20
```

Trong lab hiện tại `orders.work` đã khai báo `x-dead-letter-exchange` và `x-dead-letter-routing-key` qua Java; **policy này không dùng để override x-args đang tồn tại**. Nếu muốn thử thực sự, tạo topology **policy-managed ngay từ đầu trong một vhost lab mới**, không xóa queue còn dữ liệu để thay đổi kiểu khai báo.

### 15.3. Khi dùng quorum source và final DLQ cần data safety hơn

Một cấu hình tham khảo cho **quorum main source** (chỉ khi đã migrate, bảo đảm mọi queue type/replica):

```bash
rabbitmqctl set_policy -p retry_lab MAIN_QUORUM_SAFE_DLX \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 30
```

Quorum at-least-once giữ dead letters ở source đến khi targets confirm, nhưng **không tự bảo vệ hai retry TTL queues** nếu chúng vẫn là classic. Muốn pipeline đạt bảo đảm cao hơn qua **mọi hop**, xem xét quorum retry queues + at-least-once DLX cho từng TTL hop, target availability và source retention/disk headroom. Đừng đổi `at-least-once → at-most-once` hoặc `reject-publish → drop-head` khi còn pending dead letters vì có thể mất messages.

**Quan trọng:** Chính sách quorum source không giải quyết business duplicates do app republish giữa publish confirm và ACK; vẫn cần inbox/outbox. Quorum replication và at-least-once DLX không tự biến workflow thành exactly-once.

## 16. Tài khoản và permission model cho ba vai trò

Ví dụ code dùng `lab_admin` để tạo topology và chạy mọi thao tác. **Không triển khai cách này lên production**: publisher/consumer/replayer không cần quyền xóa queue hoặc đổi DLX policy.

| Vai trò | Vhost | `configure` | `write` | `read` |
| --- | --- | --- | --- | --- |
| `topology_deployer` | `retry_lab` | Exchanges/queues do deployer sở hữu | Queues đích khi bind + DLX cần khai báo | Exchanges nguồn khi bind + queues có DLX |
| `orders_producer` | `retry_lab` | `^$` | `^orders[.]events$` | `^$` |
| `orders_worker` | `retry_lab` | `^$` | `^orders[.]retry$` | `^orders[.]work$` |
| `orders_replayer` | `retry_lab` | `^$` | `^orders[.]events$` | `^orders[.]dlq$` |
| `dlq_auditor` | `retry_lab` | `^$` | `^$` | Theo công cụ audit; không mặc định consume DLQ |

**Kiểm tra route đặc biệt:** Worker không publish trực tiếp vào DLX khi final reject; đó là operation broker dead-letter, còn DLX permissions khi queue declaration cần được xử lý bởi topology deployer. Replayer phải **read DLQ + write main exchange**. Nếu operator chỉ có quyền Management UI nhưng không có AMQP read/write phù hợp, CLI Java replayer **không** tự được phép lấy/publish message.

### 16.1. CLI cấp quyền minh họa trên lab

```bash
# User này phải đã được tạo bởi người quản trị lab.
# Lệnh dưới là THAY ĐỔI ACL, không dùng trong incident production
# nếu chưa có approval và permission baseline.

rabbitmqctl set_permissions -p retry_lab orders_producer \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p retry_lab orders_worker \
  '^$' '^orders[.]retry$' '^orders[.]work$'

rabbitmqctl set_permissions -p retry_lab orders_replayer \
  '^$' '^orders[.]events$' '^orders[.]dlq$'

rabbitmqctl list_permissions -p retry_lab
```

Đây là những regex **cho đường runtime của lab** sau khi topology đã tồn tại. Để khai báo queue có `x-dead-letter-exchange`, deployer còn cần **configure** trên queue, **read** trên queue và **write** trên DLX exchange vào thời điểm declare, cộng quyền bind `write` destination queue và `read` source exchange. Nếu framework runtime tự `queue.declare`, dễ bị `403 ACCESS_REFUSED`; tách hạ tầng khai báo khỏi runtime.

### 16.2. Nguyên tắc bảo vệ DLQ

DLQ có thể chứa thông tin nhạy cảm từ requests bị lỗi. Hạn chế:

- Ai được phép nhìn payload/batch metadata, ai được phép replay, ai được phép xóa/purge.
- Retention, masking/encryption, audit events và cảnh báo khi gần đầy.
- Replayer chạy với identity riêng, giới hạn rate và allowlist source/destination queues.
- Không đưa message bodies, full AMQP URI có password, OAuth token hay raw exception stacktrace vào log công khai.
- Nếu một operation cần “bỏ qua vĩnh viễn” một message, lưu quyết định có phê duyệt trong audit, không tự xóa dữ liệu để queue depth đẹp.

## 17. Chẩn đoán khi retry hoặc DLQ không hoạt động

| Triệu chứng | Nguyên nhân có thể | Bằng chứng | Hướng sửa |
| --- | --- | --- | --- |
| `setup` lỗi 406 | Queue hiện có x-args khác | Broker `PRECONDITION_FAILED` | Sử dụng vhost mới/migration, không xóa queue |
| `send` bị return | Source exchange/binding thiếu | Returned exchange/key | Kiểm `orders.events → orders.work` |
| Worker retry bị return | Thiếu binding stage hoặc sai key | `return NO_ROUTE` | Kiểm `orders.retry → orders.retry.5s/30s` |
| Worker liên tục nhận attempt=0 | Header không được cập nhật hoặc NACK requeue=true | `x-retry-count` logs | Kiểm đúng helper republish, ACK ordering |
| Message ở retry queue quá lâu | TTL/queue head, broker load, policy khác | Effective queue arguments/oldest age | Kiểm TTL, DLX của retry queue |
| Retry TTL đã hết nhưng không quay main | DLX/routing key của retry queue sai | Exchange/bindings + x-death | Kiểm `orders.events` và `orders.created` |
| Worker commit rồi vẫn thấy same ID | Redelivery sau mất ACK, producer retry | Inbox/event audit | Dedup, không tự purge |
| Hết attempt nhưng DLQ trống | Main DLX missing, binding sai, target unavailable | Main queue args/DLX binding | Sửa topology, đối soát loss |
| DLQ ready=0 dù message đã vào | Recovery worker tiêu thụ nhanh | DLQ consumers + ACK/ingress metrics | Kiểm receipts, không suy mất |
| Replay tool dừng ngay | Invalid ID/JSON hoặc replayCount đạt limit | `REPLAY_BLOCKED_*` | Review data/approval, không bỏ guard |
| Replay lặp lại nhưng vẫn lỗi | Root cause chưa sửa hoặc event thật sự permanent | Exception + business logs | Đưa về quarantine/patch consumer |
| Publisher confirm timeout | Broker/network backpressure, target down | Channel/connection state, alarms | Không ACK nguồn, đánh dấu UNKNOWN |
| Permission 403 | Runtime tự declare hoặc thiếu đúng quyền | Broker method/resource | Least privilege, tách topology |
| Spring listener không DLX | `requeue=true`, error handler xử lý exception | Listener container logs | Xác định ACK/NACK/recoverer thực |
| Queue full, publisher bị NACK | Overflow `reject-publish`/resource alarm | Queue policies, disk alarm | Backpressure/retry outbox, không ignore |
| Message retry bị mất lúc node crash | Classic queue/DLX at-most-once | Queue type, logs, PV status | HA/quorum + source journal theo RPO |
| Thứ tự sự kiện sai sau retry | Delay/replay làm out-of-order | Aggregate version/IDs | Sequencing/idempotent state machine |

### 17.1. Lỗi đầu tiên thường quan trọng hơn lỗi cuối

Một `basicPublish` không route được có thể làm helper throw; sau đó Java code thấy `ShutdownSignalException`/`AlreadyClosedException` khi dừng channel. Hãy đọc **lỗi đầu tiên có exchange/routing key** thay vì chỉ đọc hàng trăm dòng retry storm cuối cùng.

### 17.2. Không đổi flags an toàn để “cho qua”

Không sửa `basicAck` lên trước `publishConfirmed`, không tắt `mandatory`, không tắt publisher confirms, không chuyển `MAX_ATTEMPTS` thành vô hạn và không tăng `MAX_REPLAYS` chỉ để thấy DLQ vơi đi. Những cách này làm mất **bằng chứng và safety invariant**.

### 17.3. DLQ không được dùng làm backlog vô hạn

Một DLQ có 500.000 messages với không có consumer/retention/runbook chỉ là **nơi dời nợ kỹ thuật**. Cần xác định:

- Tuổi message lâu nhất, deadline nghiệp vụ, TTL/retention phù hợp.
- Dung lượng disk khi source/target quorum phải nhân bản.
- Tốc độ phát sinh errors/DLQ ingress so với tốc độ triage/replay.
- Số messages không còn đủ business context để replay (ví dụ order đã bị hoàn tiền).
- Trường hợp DLQ cần archive xuống durable object storage hoặc event journal có schema và encryption thay vì giữ vô hạn ở broker.

## 18. Monitoring và alerting cho retry pipeline

Những metrics cần quan sát **đồng thời**:

| Lớp | Ví dụ metric | Mục đích |
| --- | --- | --- |
| Producer | Publisher confirms ACK/NACK/UNKNOWN, returns | Mất routing hay broker unavailable |
| Main queue | Ready/unacked, consume/ack/redeliver rate | Worker stuck hoặc duplicate burst |
| Retry queues | Ready, ingress/out, oldest message age | Các stage có được drain sau TTL không |
| DLX | Dead-letter routed/unroutable, broker logs | Final reject có tới DLQ không |
| DLQ | Ready/unacked, ingress, consumer ACKs | Lỗi mới và tồn chưa được xử lý |
| Replay | Approved count, confirmed count, blocked count | Phát lại đúng scope/giới hạn |
| Business DB | Inbox duplicate rejects, business commit successes/failures | Dedupe thực sự |
| Broker | Disk/memory alarms, partitions, quorum health | Backpressure, loss risk |

### 18.1. Labels không nên có cardinality vô hạn

Nếu dùng Prometheus/Micrometer, có thể label theo `cluster`, `vhost`, `flow`, `retry_stage`, `result`. **Không label theo từng `eventId`/payload hash**: mỗi event tạo một time series mới sẽ làm chi phí và độ phức tạp monitoring tăng rất nhanh. Lưu event IDs trong **structured audit logs hoặc database** có retention riêng.

### 18.2. Alert ví dụ (không phải built-in metric names)

```text
APP_retry_scheduled_total{stage="5s"}
APP_retry_scheduled_total{stage="30s"}
APP_retry_exhausted_total
APP_retry_transfer_unknown_total
APP_dlq_replay_confirmed_total
APP_dlq_replay_blocked_total{reason="limit"}
APP_business_duplicate_suppressed_total
```

Đây là **tên logic đề xuất để ứng dụng tự instrument**, không khẳng định RabbitMQ exporter mặc định có các metric này. Ngưỡng alert phải dựa traffic baseline và SLO, ví dụ DLQ growth sau deploy, oldest retry event age vượt deadline, hoặc publisher confirms UNKNOWN tăng.

### 18.3. Đo throughput và backlog drain

Giả sử sau lỗi downstream có 18.000 events cần xử lý lại; hệ thống nhận 400 events/s mới và consumer xử lý 700 events/s:

```text
Net drain rate (lý tưởng) = 700 - 400 = 300 events/s
Backlog drain time        = 18.000 / 300 = 60 giây
```

Đây là **ước lượng lý tưởng**, chưa tính retry delays, DB rate limits, dead-letter fan-out, ack latency và những messages không thể xử lý. Không tăng concurrency vô hạn để đẩy backlog nếu downstream đang overload; cần rate limiting, backpressure và autoscaling có giới hạn.

## 19. Runbook operator: khi nào replay và khi nào dừng

### Phase A — Đánh giá trước replay

1. Ghi incident ID, vhost, DLQ name, số messages, oldest age, nguồn lỗi.
2. Kiểm lỗi đã sửa chưa (DB phục hồi, schema handler được deploy, permission/connection có hiệu lực).
3. Xác định business event IDs, cần sửa data hay chỉ retry; review duplicate/side-effect risk.
4. Đối chiếu source outbox và consumer inbox; không replay events đã có business commit trừ khi có hành động bù trừ rõ ràng.
5. Chọn allowlist hoặc batch prefix/range cho **công cụ production**; với CLI bài học chỉ làm trong lab có DLQ đã cô lập.
6. Xác định rate, batch size, owner và tiêu chí dừng khi lỗi quay lại.

### Phase B — Thực thi và đối soát

1. Chạy `inspect` (không consume).
2. Yêu cầu approval cho replay batch.
3. Gọi `replay --execute N` với batch nhỏ được duyệt.
4. Kiểm từng `REPLAYED_CONFIRMED id=...`; không ACK DLQ nếu outcome unknown.
5. Cho consumer chạy, theo dõi business commit/inbox và DLQ growth.
6. Nếu nhiều messages quay về DLQ hoặc lỗi permanent, **dừng batch kế tiếp**.
7. Tạo report: requested IDs, attempted IDs, confirmed/returned/unknown, business committed, duplicates, still-in-DLQ.

### Phase C — Dừng an toàn

**Stop conditions:**

- Không rõ event ID/schema, không có dữ liệu audit để đối soát.
- Downstream vẫn lỗi hoặc capacity chưa đủ; replay sẽ tạo overload.
- Có payment/email/inventory side effects không idempotent.
- Confirms timeout/UNKNOWN hoặc routing return tăng.
- DLQ message vượt `MAX_REPLAYS`, không được bypass policy.
- Broker resource alarms, mất quorum hoặc source/target queue unavailable.
- Phát hiện hai tool/operator đang replay cùng một batch không có distributed coordination.
- Batch chưa được phê duyệt hoặc phạm vi events không rõ.

**Không purge DLQ sau replay theo cảm tính.** Bản gốc chỉ được ACK khi publish đích đã được xác nhận; business recovery cần đối soát độc lập và retention/audit cho trường hợp cần forensic.

## 20. Tự động hóa kiểm thử thay vì chỉ xem logs bằng mắt

Sau khi hiểu đường đi bằng một worker thủ công, bước tiếp theo là chuyển mỗi invariant thành **integration test** chạy trên broker thật trong môi trường CI cô lập.

### 20.1. Ma trận test cho Testcontainers hoặc Docker Compose CI

| Test | Chuẩn bị | Assertion có thể tự động |
| --- | --- | --- |
| `success_once` | Event `failUntilAttempt=0` | Inbox count cho ID = 1; DLQ count không tăng |
| `first_retry` | Event `failUntilAttempt=1` | Retry header chuyển 0→1; event không cần stage 30s |
| `second_retry` | Event `failUntilAttempt=2` | Các attempts 0,1,2; không có attempt=3 |
| `exhaustion_to_dlq` | Event `failUntilAttempt=3` | DLQ cùng ID, `x-death.reason=rejected` |
| `permanent_to_dlq` | `permanent=true` | Không vào retry stage; DLQ ngay |
| `missing_retry_binding` | Tách một lab với binding thiếu | Publisher return, không ACK original |
| `transient_publish_unknown` | Đứt connection quanh confirm | Original còn recoverable hoặc được redeliver; duplicate được khử |
| `replay_bounded` | DLQ có poison event | Chỉ replay một lần; lần sau giữ lại |
| `replay_success_after_fix` | Event từng thất bại, dependency đã khỏe | Giữ same ID; business effect duy nhất |
| `no_dlq_loss_claim_without_evidence` | DLX target unreachable | Test nhận diện RPO/risk, không đánh dấu loss-free nếu classic at-most-once |

### 20.2. Testcontainers cần cô lập những gì?

Testcontainers `RabbitMQContainer` giúp tạo một RabbitMQ broker thật, port mapping ngẫu nhiên và clean-up sau suite; không tự chứng minh backup/quorum cross-node. Với bài này:

1. Tạo container RabbitMQ riêng cho test suite, vhost/user test riêng.
2. Inject `getHost()`, mapped AMQP port, username/password vào factory (đừng hardcode `127.0.0.1:5672` trong test harness).
3. Khai báo topology với tên **test-run prefix** hoặc mới hoàn toàn.
4. Dùng **event ID unique** và một inbox database giả/embedded hoặc fixture audit có thể xác minh.
5. Sử dụng **eventual assertions với timeout rõ ràng**, không chỉ `Thread.sleep(5000)` rồi kiểm đúng một lần.
6. Không cho các tests chạy song song trên cùng một queue trừ khi test cố ý kiểm concurrency.
7. Sau test, đối soát messages ready/unacked và mọi route; đừng chỉ assert một console log.

Một bộ CI chỉ test JVM unit mà không có RabbitMQ broker sẽ không phát hiện được **routing key sai, policy không match, TTL không route, permission lỗi hoặc channel close**. Ngược lại, integration test broker không thay thế được tests **business database transaction**.

### 20.3. Property-based reasoning: retry phải có hàm tiến tới điểm dừng

Với `MAX_ATTEMPTS=3` và một event có state:

```text
state = (eventId, retryCount, replayCount)

if permanent:
   dead-letter immediately
else if business succeeded:
   commit and ack
else if retryCount < 2:
   retryCount = retryCount + 1
   delay = [5s,30s][retryCount - 1]
else:
   dead-letter
```

Với mỗi lần **business attempt fail**, retryCount hoặc tiến lên đúng 1, hoặc terminal state DLQ; không có nhánh giữ nguyên retryCount rồi tự gửi lại main vô hạn. Tính chất này có thể được unit-test trên hàm quyết định thuần:

```text
decide(0, transient) = Retry(stage5s, nextCount=1)
decide(1, transient) = Retry(stage30s, nextCount=2)
decide(2, transient) = DeadLetter
decide(any, permanent) = DeadLetter
decide(any, success)   = Ack
```

**Nhưng không nên suy ra tổng physical deliveries luôn ≤ 3**: nếu worker crash/ACK lost, message có thể bị giao lại ở cùng retryCount. Dựng **idempotency** để bảo vệ nghiệp vụ và dùng metrics để phát hiện retry amplification.

## 21. Tiêu chí hoàn thành và rubric chấm bài

Người học có thể tự đánh giá theo bảng sau (tổng 100 điểm); nếu không triển khai inbox database thật, ghi rõ đó là **mô phỏng**, không tự đánh dấu đạt safety production.

| Hạng mục | Điểm tối đa | Minh chứng |
| --- | ---: | --- |
| Exchange/queue/binding/DLX/TTL topology đúng | 15 | CLI screenshots/output vhost test |
| Publisher mandatory + confirm + persistent | 10 | Event IDs và confirm audit |
| Retry stage 5s rồi 30s, không tight loop | 15 | Attempt logs và queue transitions |
| Retry budget tối đa ba attempts | 10 | T1–T5, không có attempt=3 trong luồng bình thường |
| ACK sau successful retry publish | 10 | Code review + missing-binding test |
| Final broker DLX và `x-death` | 10 | ID matched, reason rejected |
| Replay dry-run/execute/limit/replayCount | 10 | T6/T7 cùng event IDs |
| Crash/unknown outcome và business idempotency | 10 | Fault test + inbox proof hoặc phân tích rõ hạn chế |
| Monitoring, security và runbook | 5 | Checklist/alerts/roles |
| Báo cáo kết quả chính xác, không giả định đã chạy | 5 | Expected/actual/evidence, blockers |
| **Tổng** | **100** | |

**Điều kiện bắt buộc dù điểm cao:** Không dùng credential production, không xóa message chưa xử lý, không ACK trước publisher confirms, không replay vô hạn, không tuyên bố exactly-once chỉ từ broker confirms. Một lỗi vi phạm dữ liệu/safety cần làm lại phần tương ứng trước khi đưa vào môi trường thật.

### 21.1. Mẫu biên bản thực hành

```text
Exercise: RabbitMQ bounded retry + DLQ + replay
Run ID: retry-YYYYMMDD-NN
RabbitMQ image/version: ...
Java version / Maven build: ...
Vhost: retry_lab

Topology:
  main exchange/queue: ...
  retry exchanges/queues/TTLs: ...
  DLX/DLQ: ...

Case E-ok-001:
  physical attempts observed: ...
  business committed: ...
  DLQ state: ...

Case E-5s-001:
  retry stages visited: ...
  time from first failure to success: ...

Case E-35s-001:
  retry stages visited: ...
  time from first failure to success: ...

Case E-exhaust-001:
  attempts: ...
  DLQ x-death reason: ...
  replay confirmation: ...
  business receipt after fix: ...

Case E-poison-001:
  final DLQ receipt: ...
  replayCount after one replay: ...
  second replay blocked: ...

Fault injection:
  missing binding -> original ACK? ...
  crash after confirm -> duplicate deliveries? ...
  inbox unique eventId -> duplicate effects? ...

Safety checks:
  no destructive queue operations: ...
  access limited to lab: ...
  no secrets in logs: ...

Result: PASS | FAIL | INCONCLUSIVE
Evidence: ...
Open issues: ...
```

Biên bản có chỗ `...` để **điền kết quả sau khi tự chạy**. Không chép các expected outputs trong bài thành “actual” nếu chưa có broker logs/metrics thực.

## 22. Những hiểu lầm cần tránh

### 22.1. “Có x-retry-count là tự giới hạn retries”

Header chỉ là metadata. **Code phải đọc, tăng, và dừng khi vượt budget**. Nếu ở mỗi lần deliver lại đặt `x-retry-count=0`, message có thể quay vòng vô hạn.

### 22.2. “NACK requeue=true là delayed retry”

`requeue=true` đưa message lại queue nguồn, thường có thể redeliver ngay. Delay 5/30 giây trong bài đến từ **retry queues có x-message-ttl**.

### 22.3. “Đã publish retry thành công nên có thể xóa nguồn luôn”

Chỉ sau **publisher confirm + không basic.return** mới ACK nguồn. Publish có thể thất bại hoặc trả kết quả UNKNOWN; ACK sớm tạo mất message.

### 22.4. “Có publisher confirms là không bao giờ xử lý trùng”

Confirms không tạo atomic transaction giữa hai queues, giữa broker và DB, hoặc giữa broker và external API. Cần stable ID và inbox/idempotency.

### 22.5. “Đưa vào DLQ bằng NACK sẽ được target lưu chắc chắn”

DLX mặc định ở classic/at-most-once có thể mất message khi DLX/target không khả dụng. Quorum `at-least-once` có điều kiện cấu hình và capacity riêng.

### 22.6. “DLQ ready=0 chứng minh không có lỗi”

Message có thể đang ở retry queue, main unacked, bị DLX drop hoặc đã được DLQ worker ACK. Kiểm toàn đường đi và IDs.

### 22.7. “Replay là gửi lại mọi thứ trong DLQ”

Một replay không kiểm scope/age/schema/duplicate business effects có thể tệ hơn lỗi ban đầu. Cần phê duyệt, giới hạn, audit và khả năng dừng.

### 22.8. “Event đã vào retry queue sẽ được giao lại đúng giờ tuyệt đối”

TTL không bảo đảm precise scheduling hoặc thứ tự business. Không gắn hạn thanh toán pháp lý chỉ dựa trên thời điểm TTL queue trả message.

### 22.9. “Hardcode x-DLX trong queue thì policy có thể ghi đè”

Client x-arguments thường ưu tiên hơn cùng key trong user policy. Khi queue arguments khác, active redeclare có thể lỗi `406 PRECONDITION_FAILED`.

### 22.10. “Spring RetryInterceptor và TTL retries có thể bật đồng thời tùy ý”

Hai cơ chế có thể nhân số lần thử/giữ thread và làm khó phân tích outcome. Chỉ bật theo **một policy retry rõ ràng**, có bounded attempts tổng, phân loại lỗi và final DLQ ownership.

## 23. Câu hỏi tự kiểm tra

1. Retry budget “ba attempts” trong bài bao gồm những lần nào?
2. Vì sao `basicNack(requeue=true)` không phải delayed retry?
3. Tại sao dùng hai queues TTL cố định thay vì một retry queue với nhiều TTL per message?
4. Exchange `orders.retry` có vai trò gì khác `orders.dlx`?
5. Source main queue cấu hình DLX để làm gì?
6. Retry queue dead-letter về exchange nào sau TTL, với routing key gì?
7. Vì sao retryCount phải tăng **trước khi** republish vào stage kế tiếp?
8. Header `x-death.count` có thể thay thế `x-retry-count` không? Vì sao?
9. Sau lần xử lý attempt=2 thất bại, message đi đâu?
10. Tại sao publisher confirmations cần kết hợp `mandatory=true` và basic returns?
11. Broker có thể confirm ACK đồng thời trả `basic.return` không?
12. Nếu retry publish result UNKNOWN, có được ACK message nguồn không?
13. Khi crash giữa confirm và source ACK, có thể có hai copies vật lý cùng ID ở đâu?
14. Idempotent inbox phải có unique constraint trên khóa nào?
15. Tại sao commit inbox và business side effects nên nằm trong cùng DB transaction?
16. Khi business đã COMMIT nhưng consumer chưa ACK, điều gì có thể xảy ra?
17. Vì sao console log `BUSINESS_COMMIT_SIMULATED` không đủ chứng minh exactly-once?
18. Với lỗi vĩnh viễn, tại sao không tiêu tốn cả hai retry delays?
19. Tại sao DLQ không tự an toàn chỉ vì main queue durable?
20. Quorum `at-least-once` dead lettering đòi hỏi `overflow` nào?
21. Nếu chỉ main queue là quorum mà retry queues còn classic, toàn pipeline đã an toàn trước mất node chưa?
22. Default DLX routing thất bại có thể gây mất message ở chế độ nào?
23. Tại sao một replay phải giữ nguyên stable eventId?
24. `x-replay-count` khác gì `x-retry-count`?
25. Một message đã đạt `MAX_REPLAYS` phải được xử lý thế nào?
26. Vì sao `inspect` không dùng `basicGet` để “peek read-only”?
27. Replay CLI bài học còn thiếu những tính năng gì trước khi dùng production?
28. Tại sao sau replay confirmed vẫn cần kiểm business inbox/receipt?
29. Khi retry queue đã có x-arguments, policy mới có thể không ghi đè các keys nào?
30. Queue declaration mismatch có thể trả lỗi AMQP code nào?
31. Vì sao runtime worker không nên cần quyền `configure` trên mọi queues?
32. Quyền nào cần cho một replayer đọc DLQ và publish về main exchange?
33. Điều gì xảy ra nếu producer tạo eventId mới mỗi khi retry logical event?
34. Tại sao cần bảo vệ cả **outbox nguồn** khi thiết kế RPO?
35. Một pipeline 5s/30s có bảo toàn thứ tự event theo `orderId` tuyệt đối không?
36. Khi DLQ trống và main trống, cần kiểm những nơi nào trước khi kết luận event không tồn tại?
37. Test negative “thiếu binding retry” cần chứng minh điều gì về ACK nguồn?
38. Tại sao fault injection sau confirm nhưng trước ACK lại hữu ích?
39. Những metric nào nên cảnh báo trước khi retry queue hoặc DLQ vượt disk budget?
40. Có thể tuyên bố một bài lab đã chạy PASS nếu chỉ đọc expected outputs trong Markdown không? Vì sao?

## Tài liệu tham khảo

- [RabbitMQ — Work Queues / Java Tutorial Two](https://www.rabbitmq.com/tutorials/tutorial-two-java): durable queue, persistent message, manual acknowledgement.
- [RabbitMQ — Routing / Java Tutorial Four](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchanges, routing keys, bindings.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker dead-letter triggers, x-death, policies/x-args và routing.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message expiration và delayed dead lettering.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): confirm, ACK/NACK và failure scenarios.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): overflow, reject-publish, DLX và backpressure.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead lettering, delivery-limit, member majority và data safety.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy priority, x-argument precedence, operator policies.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): data safety, duplicates, channel/network failures, recovery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacked deliveries, throughput và load control.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): configure/write/read permissions và DLX declaration ACL.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/consumer/node health và alarms.
- [RabbitMQ Java Client — API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `queueDeclare`, `basicGet`, `basicAck`, `basicNack`, confirms.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): listener lifecycle và manual acknowledgements.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): correlated confirms, mandatory returns, connection behavior.
- [Spring AMQP — Error Handling and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry/recoverers, reject/requeue semantics.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): khởi tạo RabbitMQ broker cho integration tests Java.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): inbox uniqueness và idempotent business processing.

**Tổng kết:** Một chuỗi retry tốt không chỉ có `retry queue` và `DLQ`, mà còn cần **retry budget hữu hạn, delay có kiểm soát, ACK sau xác nhận chuyển tiếp, stable event ID, chống trùng ở database, replay thủ công có phê duyệt và quan sát được mọi hop**. Với bài này, ba lần xử lý và một lần operator replay là những giới hạn rõ ràng; khi chuyển sang production, bổ sung HA/quorum, bảo vệ toàn bộ các lần dead-letter, security, audit, batching và RPO/RTO phù hợp nghiệp vụ. **Không coi publisher confirm hoặc DLQ alone là chứng minh exactly-once.**
