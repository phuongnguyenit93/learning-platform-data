# Xây dựng luồng đọc lại lịch sử bằng RabbitMQ Streams

Giả sử dịch vụ đơn hàng ghi các sự kiện `CREATED → PAID → PACKED → SHIPPED`, sau đó nhóm phân tích muốn dựng lại trạng thái đơn hàng **từ đầu lịch sử** để sửa projection bị lỗi. Với work queue thông thường, consumer ACK thành công khiến message được loại khỏi queue; không còn lịch sử để đọc lại tùy ý. **RabbitMQ Streams** giải quyết một nhu cầu khác: ghi các sự kiện vào **append-only log** bền vững, cho nhiều consumer đọc độc lập và đọc lại từ một **offset** hoặc thời điểm trong phạm vi dữ liệu vẫn được giữ bởi retention.

Đây là bài **thực hành tổng hợp** thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ta sẽ dựng một stream, publish các business events qua RabbitMQ **Stream protocol**, đọc từ đầu, đọc theo offset/timestamp, theo dõi tail dữ liệu mới, lưu checkpoint để tiếp tục sau restart và xây **order-state projection** bằng Java. Bài cũng kết nối các khái niệm exchange/queue, publisher confirmations, ACK/offset tracking, retry, idempotency, retention, replication, security và vận hành cụm.

> **Điều phải nhớ:** Đọc một RabbitMQ Stream **không xóa message**. Tuy nhiên dữ liệu vẫn có thể biến mất vì **retention**, xóa stream hoặc hỏng storage/cluster. Offset lưu ở broker thể hiện **tiến độ đọc**, không thay thế transactional commit của business state. Replay cùng một event nhiều lần đòi hỏi **idempotent projection**.

## 1. Kết quả cần đạt và phạm vi bài lab

Sau khi hoàn thành, người học cần tự làm và kiểm chứng:

1. Chạy RabbitMQ có `rabbitmq_stream` và `rabbitmq_stream_management`, dùng đúng stream TCP port `5552`.
2. Tạo stream `history.orders.v1` với retention theo tuổi và dung lượng, đồng thời hiểu giới hạn của mỗi điều kiện.
3. Publish một dãy sự kiện có `eventId` ổn định, publishing ID tăng dần và **đợi broker xác nhận**.
4. Đọc lại cùng các event bằng hai lượt consumer độc lập mà không làm stream rỗng.
5. Giải thích `first`, `last`, `next`, `offset(n)` và `timestamp(t)`.
6. Dùng **named consumer + manual offset tracking** để tiếp tục sau khi chương trình dừng.
7. Phân biệt offset, publishing ID, business event ID và thời điểm do ứng dụng gắn vào payload.
8. Dựng projection `orderId → status` và xử lý replay/duplicate event mà không tạo double side effects.
9. Kiểm tra stream status, retained data, consumer progress, disk/connection, đồng thời nêu cách giám sát lag.
10. Có test cases, expected outputs, troubleshooting, cleanup, và tiêu chí đạt/không đạt rõ ràng.

**Phạm vi:** Một RabbitMQ node Docker để minh họa API/retention/replay; không giả làm bài kiểm thử HA ba node. Các điểm cần mở rộng production với quorum replicas, TLS, vhost, monitoring, super streams và database projection sẽ được chỉ rõ.

## 2. Từ work queue sang stream: khác nhau ở vòng đời message

```mermaid
flowchart LR
  P["Order service\nEvent publisher"] --> S["Stream history.orders.v1\nappend-only log"]
  S --> A["Consumer analytics\nfirst → replay toàn bộ"]
  S --> B["Consumer projection\ncheckpoint → resume"]
  S --> C["Audit consumer\ntimestamp → đọc khoảng thời gian"]
  S --> D["Live consumer\nnext → nhận bản ghi mới"]
  R["Retention age/size\nxóa các segment cũ"] -.-> S
```

| Khía cạnh | Classic/quorum **work queue** | RabbitMQ **stream** |
|---|---|---|
| Mục tiêu phổ biến | Phân công công việc, ACK để hoàn tất | Lưu lịch sử sự kiện, replay, event projection |
| Sau khi consumer xử lý | ACK làm delivery được settle và message rời queue | Đọc **không xóa** message |
| Vị trí đọc | Ready/Unacked, consumer prefetch | Offset trong append-only log |
| Nhiều nhóm consumer | Cạnh tranh trong một queue hoặc thêm queue riêng | Nhiều subscriptions độc lập trên cùng stream |
| Tiến độ riêng | Consumer ACK/delivery tag | Consumer name + stored offset hoặc external checkpoint |
| Xóa data | ACK/TTL/DLX/overflow/queue deletion | Retention theo tuổi/bytes/segment, stream deletion |
| Durability | Tùy queue/message type | Stream luôn là cấu trúc persistent |
| Replication | Quorum queue có majority, classic queue không replicate | Stream có leader/replicas khi cluster có nhiều nodes |
| Retry/DLQ | Work queue có NACK/DLX/requeue | Native stream **không có work-queue DLX/ACK semantics** |
| Ordering | Theo queue/delivery với một số điều kiện | Theo thứ tự offset **trên từng stream/partition** |

**RabbitMQ Streams không đơn thuần là RabbitMQ queue có TTL dài.** Mặc dù có thể khai báo AMQP queue với `x-queue-type=stream` và binding exchange, bài này chủ ý dùng **dedicated RabbitMQ Stream protocol** và Java Stream Client. Điều này cho phép offset tracking, named producer deduplication, replay và consumer flow control theo semantics streams.

## 3. Bốn loại số định danh không được trộn

```mermaid
flowchart TB
  B["Order event\nEVT-0007, ORD-100, SHIPPED"] --> ID["Business eventId\nđịnh danh sự kiện"]
  B --> PID["Publishing ID = 6\nchống publish duplicate theo producer"]
  B --> OFF["Stream offset ≈ 6\nvị trí trong log; không luôn liên tiếp"]
  OFF --> CK["Consumer checkpoint\nlần đọc cuối đã xử lý"]
```

| Giá trị | Ai cấp? | Phạm vi duy nhất | Dùng cho việc gì? |
|---|---|---|---|
| `eventId` | Ứng dụng nghiệp vụ | Toàn domain theo contract | Idempotent processing/reconciliation |
| `publishingId` | Stream producer | **Một named producer trên một stream** | Broker-side publisher dedup |
| `offset` | Stream broker | **Một stream/partition** | Đọc từ một vị trí cụ thể |
| Stored offset | Consumer application | `stream + consumer name` | Tiếp tục từ lần đọc trước |
| Event timestamp | Ứng dụng (hoặc broker arrival time) | UTC/mốc thời gian | Query window, audit, không phải exact offset |

**Quan trọng:** Stream offsets **không bảo đảm liên tiếp**, bởi log còn chứa offset tracking entries và các loại record khác. Không coi `offset + 1 = số thứ tự message nghiệp vụ kế tiếp`, không lấy `offset % 100` làm bộ đếm chính xác 100 messages. Client tự tìm vị trí hợp lệ khi subscribe theo offset.

## 4. Thiết kế luồng lịch sử đơn hàng

Ta mô phỏng một **stream duy nhất** cho mục đích học, chứa các event giả:

| publishing ID | eventId | orderId | action | amount |
|---:|---|---|---|---:|
| 0 | EVT-001 | ORD-100 | CREATED | 120 |
| 1 | EVT-002 | ORD-100 | PAID | 120 |
| 2 | EVT-003 | ORD-101 | CREATED | 80 |
| 3 | EVT-004 | ORD-101 | CANCELLED | 80 |
| 4 | EVT-005 | ORD-100 | PACKED | 120 |
| 5 | EVT-006 | ORD-102 | CREATED | 200 |
| 6 | EVT-007 | ORD-100 | SHIPPED | 120 |
| 7 | EVT-008 | ORD-102 | PAID | 200 |
| 8 | EVT-009 | ORD-102 | PACKED | 200 |
| 9 | EVT-010 | ORD-103 | CREATED | 50 |
| 10 | EVT-011 | ORD-103 | PAID | 50 |
| 11 | EVT-012 | ORD-102 | SHIPPED | 200 |

Sau đó có thể bổ sung bốn events ở publishing IDs 12–15:

| publishing ID | eventId | orderId | action | amount |
|---:|---|---|---|---:|
| 12 | EVT-013 | ORD-104 | CREATED | 30 |
| 13 | EVT-014 | ORD-104 | PAID | 30 |
| 14 | EVT-015 | ORD-105 | CREATED | 99 |
| 15 | EVT-016 | ORD-105 | CANCELLED | 99 |

**Message body** trong lab là UTF-8 với cấu trúc `eventId|orderId|action|amount`, dễ đọc từ CLI/Java. Đây **không** phải schema production: thực tế cần JSON/Avro/Protobuf, `schemaVersion`, correlation/causation IDs, producer timestamp, domain validation, retention/privacy policy và idempotency.

Kết quả rebuild từ 12 events đầu:

```text
ORD-100 => SHIPPED, amount 120
ORD-101 => CANCELLED, amount 80
ORD-102 => SHIPPED, amount 200
ORD-103 => PAID, amount 50
```

Projection chỉ lấy status cuối cho mỗi order, không tính inventory/payment side effects. Với domain thật, phải validate state transitions và tránh tạo charge/email lại khi replay.

## 5. Môi trường và điều kiện an toàn

| Thành phần | Khuyến nghị lab | Lý do |
|---|---|---|
| Docker | Docker Engine đang chạy, đủ 2Gi RAM trống | Một RabbitMQ broker disposable |
| RabbitMQ | Image `rabbitmq:4-management` | Có Management UI, bật plugin Streams |
| Java | JDK 21 (JDK 17 cũng được client hỗ trợ) | Stream Client ổn định |
| Maven | Maven 3.9+ hoặc wrapper do người học chuẩn bị | Build **ngoài repository bài học** |
| RabbitMQ Stream Java Client | `com.rabbitmq:stream-client:1.13.1` | Dependency theo tài liệu stable đã đối chiếu |
| Stream port | `127.0.0.1:5552` | Dedicated stream protocol |
| Management port | `127.0.0.1:15672` | Kiểm tra queues/streams, connections |
| AMQP 0-9-1 port | `127.0.0.1:5672` | Chỉ để so sánh/khai báo AMQP nếu muốn |
| Data | Docker named volume riêng `rmq-history-lab-data` | Thử restart mà giữ log |
| Credentials | `history_lab / history_lab_local_only` | Chỉ dành cho localhost |

**Không chạy thử trên RabbitMQ chung hoặc production.** Image tag không pin patch; với môi trường tổ chức, dùng image digest/phiên bản Java Client được review, TLS, secrets, RBAC và network isolation. Không dùng `guest/guest` để kết nối từ container/remote host vì RabbitMQ thường giới hạn user guest trên loopback.

### Chuỗi bước

```mermaid
flowchart TD
  A["Run RabbitMQ Docker\nbật stream plugin"] --> B["Create stream with retention"]
  B --> C["Seed 12 events\nđợi publish confirmations"]
  C --> D["Replay first → projection"]
  D --> E["Replay offset / last / timestamp"]
  E --> F["Tail next + append events"]
  F --> G["Named consumer checkpoint\nresume 5 + 7"]
  G --> H["Restart RabbitMQ, verify data"]
  H --> I["Diagnose retention/offset gaps\ncleanup lab"]
```

## 6. Khởi động RabbitMQ Docker đúng cách

Tài liệu chính thức của RabbitMQ nhấn mạnh **advertised host**. Stream Client kết nối cổng 5552, lấy metadata leader/replica từ broker và có thể mở kết nối tới host được broker quảng cáo. Nếu Docker container quảng cáo hostname nội bộ mà Java chạy trên host **không resolve** được, kết nối đầu thành công nhưng tạo Producer/Consumer thất bại.

### 6.1. Chạy broker và volume riêng

Trên POSIX shell (Linux/macOS/WSL):

```bash
docker volume create rmq-history-lab-data

docker run -d --rm \
  --name rmq-history-lab \
  --hostname rmq-history-lab \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_NODENAME=rabbit@rmq-history-lab \
  -e RABBITMQ_DEFAULT_USER=history_lab \
  -e RABBITMQ_DEFAULT_PASS=history_lab_local_only \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v rmq-history-lab-data:/var/lib/rabbitmq \
  rabbitmq:4-management
```

Các host ports chỉ mở trên **loopback 127.0.0.1**. Với Windows PowerShell, dùng mỗi command trên một dòng hoặc thay cú pháp line continuation theo PowerShell; không copy ký tự `\\` của bash làm continuation vào PowerShell.

**Đặc biệt:** Đã chọn `--hostname` và `RABBITMQ_NODENAME` ổn định để lần restart sau nhận lại data directory/Erlang node identity. Không được đổi node name rồi gắn lại volume chứa data cũ và giả định stream tự hoạt động như trước.

### 6.2. Bật plugin Streams và kiểm tra

```bash
docker exec rmq-history-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management

docker exec rmq-history-lab \
  rabbitmq-plugins list -e

docker exec rmq-history-lab \
  rabbitmq-diagnostics listeners

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

Kỳ vọng trong listeners có stream port `5552`, quản trị HTTP port `15672`. Trang quản trị: `http://127.0.0.1:15672` với credentials lab. Plugin `rabbitmq_stream_management` giúp có các stream-specific management API/metrics, còn `rabbitmq_stream` là điều kiện để stream protocol hoạt động.

**Không dùng** `com.rabbitmq.client.ConnectionFactory` (AMQP 0-9-1 Java Client) để thử API `Environment/Producer/Consumer` bên dưới: đây là **hai protocol/client libraries khác nhau**. Stream có thể được khai báo như queue type stream qua AMQP nhưng chương trình bài này làm việc trực tiếp với Stream protocol.

### 6.3. Kiểm tra user/vhost

```bash
docker exec rmq-history-lab rabbitmqctl list_users
docker exec rmq-history-lab rabbitmqctl list_vhosts
docker exec rmq-history-lab rabbitmqctl list_permissions -p /
```

Trong Docker **mới tinh**, các biến `RABBITMQ_DEFAULT_USER/PASS` tạo tài khoản lúc khởi tạo database. Khi tái dùng named volume, chúng **không reset credentials trên database đã có**. Nếu user/password không khớp vì từng dùng volume này, nên dùng volume **lab mới có tên khác** chứ không xóa volume lạ để “reset”.

## 7. Chuẩn bị dự án Java Stream Client bên ngoài repository bài học

Cấu trúc thư mục **người học tự tạo trong workspace lab riêng**, không phải thay đổi file của module `learning-platform-data`:

```text
rabbitmq-stream-history-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── streams/
                    └── HistoryStreamLab.java
```

### 7.1. Maven pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.streams</groupId>
  <artifactId>rabbitmq-stream-history-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>stream-client</artifactId>
      <version>1.13.1</version>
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
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Phiên bản `1.13.1` là **mốc tham chiếu cho bài lab**, không phải yêu cầu giữ mãi trên production. Khi làm thực tế, đối chiếu phiên bản mới nhất được hỗ trợ, pin Maven dependencies và kiểm tra security/advisory. Stream Java Client dùng API trong package `com.rabbitmq.stream`, **không** dùng `spring-boot-starter-amqp` như API Stream Client.

**JDK:** File POM hiện chọn `maven.compiler.release=21`; nếu máy chỉ có JDK 17, đổi release thành `17` trước khi biên dịch vì Stream Client 1.x vẫn hỗ trợ JDK 17. Không dùng Java 17 để biên dịch POM yêu cầu release 21 rồi coi lỗi `release version 21 not supported` là lỗi RabbitMQ.

### 7.2. Thiết lập môi trường Java

```bash
java --version
mvn --version

export RABBITMQ_STREAM_HOST=localhost
export RABBITMQ_STREAM_PORT=5552
export RABBITMQ_USERNAME=history_lab
export RABBITMQ_PASSWORD=history_lab_local_only
```

Đặt biến môi trường trong terminal/IDE riêng; không commit password. Bài lab mở port TCP không TLS chỉ trên loopback; production dùng TLS-enabled stream listener (thường port 5551), hostname verification và username/role với least privilege.

## 8. Chương trình Java hoàn chỉnh: HistoryStreamLab.java

Chương trình cung cấp sáu mode:

| Mode | Lệnh chạy | Tác dụng |
|---|---|---|
| `init` | `init` | Tạo stream với retention nếu chưa tồn tại |
| `seed` | `seed` | Append 12 events đầu với publishing IDs 0–11 |
| `append` | `append` | Append 4 events bổ sung, IDs 12–15 |
| `replay` | `replay first 12` | Đọc từ vị trí được chọn, không lưu checkpoint |
| `tail` | `tail 4` | Chỉ nhận các event publish **sau** lúc đăng ký |
| `resume` | `resume 5` | Named consumer, lưu processed offset để lần sau tiếp tục |

Mọi mode dùng cùng **stream name** `history.orders.v1`. Bài này dùng một producer name cố định và **publishing IDs tăng dần** để minh họa broker-side dedup. **Chỉ chạy một instance publisher dùng tên đó tại một thời điểm**; không nên chạy `append` trước `seed` vì publishing IDs 12–15 sẽ khiến IDs 0–11 về sau bị broker lọc như các giá trị cũ.

### Toàn bộ mã nguồn

Lưu đoạn sau thành `src/main/java/example/streams/HistoryStreamLab.java` **trong thư mục lab riêng**:

```java
package example.streams;

import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerBuilder;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/**
 * RabbitMQ Streams replay lab.
 * Java 21, com.rabbitmq:stream-client:1.13.1.
 * Synthetic events only; NOT a production outbox or projection store.
 */
public final class HistoryStreamLab {
    private static final String STREAM = "history.orders.v1";
    private static final String PRODUCER_NAME = "history-lab-publisher";
    private static final String CONSUMER_NAME = "history-lab-resumer";
    private static final Duration READ_TIMEOUT = Duration.ofSeconds(25);

    private record OrderEvent(
            String eventId, String orderId, String action, int amount) {
        String encode() {
            return eventId + "|" + orderId + "|" + action + "|" + amount;
        }

        static OrderEvent decode(byte[] bytes) {
            String line = new String(bytes, StandardCharsets.UTF_8);
            String[] parts = line.split("\\|", -1);
            if (parts.length != 4) {
                throw new IllegalArgumentException(
                        "Unexpected message schema: " + line);
            }
            return new OrderEvent(
                    parts[0], parts[1], parts[2],
                    Integer.parseInt(parts[3]));
        }
    }

    private static final List<OrderEvent> SEED = List.of(
            new OrderEvent("EVT-001", "ORD-100", "CREATED", 120),
            new OrderEvent("EVT-002", "ORD-100", "PAID", 120),
            new OrderEvent("EVT-003", "ORD-101", "CREATED", 80),
            new OrderEvent("EVT-004", "ORD-101", "CANCELLED", 80),
            new OrderEvent("EVT-005", "ORD-100", "PACKED", 120),
            new OrderEvent("EVT-006", "ORD-102", "CREATED", 200),
            new OrderEvent("EVT-007", "ORD-100", "SHIPPED", 120),
            new OrderEvent("EVT-008", "ORD-102", "PAID", 200),
            new OrderEvent("EVT-009", "ORD-102", "PACKED", 200),
            new OrderEvent("EVT-010", "ORD-103", "CREATED", 50),
            new OrderEvent("EVT-011", "ORD-103", "PAID", 50),
            new OrderEvent("EVT-012", "ORD-102", "SHIPPED", 200)
    );

    private static final List<OrderEvent> EXTRA = List.of(
            new OrderEvent("EVT-013", "ORD-104", "CREATED", 30),
            new OrderEvent("EVT-014", "ORD-104", "PAID", 30),
            new OrderEvent("EVT-015", "ORD-105", "CREATED", 99),
            new OrderEvent("EVT-016", "ORD-105", "CANCELLED", 99)
    );

    private static Environment environment() {
        String host = System.getenv().getOrDefault(
                "RABBITMQ_STREAM_HOST", "localhost");
        int port = Integer.parseInt(System.getenv().getOrDefault(
                "RABBITMQ_STREAM_PORT", "5552"));
        String user = System.getenv("RABBITMQ_USERNAME");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                    "Set RABBITMQ_USERNAME and RABBITMQ_PASSWORD");
        }
        return Environment.builder()
                .host(host)
                .port(port)
                .username(user)
                .password(pass)
                .build();
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }
        try (Environment env = environment()) {
            switch (args[0]) {
                case "init" -> init(env);
                case "seed" -> publish(env, SEED, 0);
                case "append" -> publish(env, EXTRA, 12);
                case "replay" -> {
                    if (args.length != 3) {
                        throw new IllegalArgumentException(
                                "replay requires <start> <count>");
                    }
                    OffsetSpecification start = parseStart(args[1]);
                    read(env, start, parseCount(args[2]), false);
                }
                case "tail" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                                "tail requires <count>");
                    }
                    read(env, OffsetSpecification.next(),
                            parseCount(args[1]), false);
                }
                case "resume" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                                "resume requires <count>");
                    }
                    read(env, OffsetSpecification.first(),
                            parseCount(args[1]), true);
                }
                default -> usage();
            }
        }
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  init");
        System.out.println("  seed | append");
        System.out.println("  replay first|last|next|offset:N|time:ISO_UTC N");
        System.out.println("  tail N");
        System.out.println("  resume N");
    }

    private static int parseCount(String arg) {
        int count = Integer.parseInt(arg);
        if (count < 1 || count > 100_000) {
            throw new IllegalArgumentException(
                    "count must be between 1 and 100000");
        }
        return count;
    }

    private static OffsetSpecification parseStart(String arg) {
        if ("first".equals(arg)) {
            return OffsetSpecification.first();
        }
        if ("last".equals(arg)) {
            return OffsetSpecification.last();
        }
        if ("next".equals(arg)) {
            return OffsetSpecification.next();
        }
        if (arg.startsWith("offset:")) {
            long value = Long.parseLong(arg.substring("offset:".length()));
            if (value < 0) {
                throw new IllegalArgumentException("offset >= 0 required");
            }
            return OffsetSpecification.offset(value);
        }
        if (arg.startsWith("time:")) {
            Instant time = Instant.parse(arg.substring("time:".length()));
            return OffsetSpecification.timestamp(time.toEpochMilli());
        }
        throw new IllegalArgumentException(
                "start = first|last|next|offset:N|time:ISO_UTC");
    }

    private static void init(Environment env) {
        if (env.streamExists(STREAM)) {
            System.out.println(
                    "Stream already exists: " + STREAM
                    + " (retention not overwritten)");
            return;
        }
        env.streamCreator()
                .stream(STREAM)
                .maxAge(Duration.ofDays(7))
                .maxLengthBytes(ByteCapacity.MB(128))
                .maxSegmentSizeBytes(ByteCapacity.MB(16))
                .create();
        System.out.println("Created " + STREAM);
        System.out.println(
                "Retention: 7d / 128MB; segment target: 16MB");
    }

    private static void publish(
            Environment env, List<OrderEvent> events, long firstId)
            throws InterruptedException {
        if (!env.streamExists(STREAM)) {
            throw new IllegalStateException("Run init first");
        }
        CountDownLatch confirmed = new CountDownLatch(events.size());
        AtomicInteger negatives = new AtomicInteger();

        // Stable named producer + strictly increasing publishing IDs.
        // Only ONE active instance with this name per stream.
        try (Producer producer = env.producerBuilder()
                .stream(STREAM)
                .name(PRODUCER_NAME)
                .maxUnconfirmedMessages(100)
                .confirmTimeout(Duration.ZERO)
                .build()) {
            System.out.println(
                    "Broker last publishing ID before run: "
                    + producer.getLastPublishingId());

            for (int i = 0; i < events.size(); i++) {
                OrderEvent event = events.get(i);
                long publishingId = firstId + i;
                producer.send(
                        producer.messageBuilder()
                                .publishingId(publishingId)
                                .addData(event.encode()
                                        .getBytes(StandardCharsets.UTF_8))
                                .build(),
                        status -> {
                            if (!status.isConfirmed()) {
                                negatives.incrementAndGet();
                                System.err.printf(
                                        "NOT CONFIRMED id=%s code=%d%n",
                                        event.eventId(), status.getCode());
                            }
                            confirmed.countDown();
                        });
            }

            if (!confirmed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Some publish confirms are UNKNOWN; "
                        + "do not assume messages were lost");
            }
            if (negatives.get() > 0) {
                throw new IllegalStateException(
                        "Negative confirmations: " + negatives.get());
            }
            System.out.printf(
                    "Confirmed %d publishing attempts, "
                    + "first publishing ID %d%n",
                    events.size(), firstId);
        }
    }

    private static void read(
            Environment env,
            OffsetSpecification start,
            int limit,
            boolean resume)
            throws InterruptedException {
        if (!env.streamExists(STREAM)) {
            throw new IllegalStateException("Run init first");
        }
        CountDownLatch done = new CountDownLatch(limit);
        AtomicInteger received = new AtomicInteger();
        AtomicLong lastProcessedOffset = new AtomicLong(-1);
        AtomicReference<Exception> failure = new AtomicReference<>();
        Set<String> seenIds = ConcurrentHashMap.newKeySet();
        Map<String, String> orderState = new ConcurrentHashMap<>();

        ConsumerBuilder builder = env.consumerBuilder()
                .stream(STREAM);
        if (resume) {
            // If the named consumer has a broker-stored offset,
            // it overrides first() on a later program invocation.
            builder = builder
                    .name(CONSUMER_NAME)
                    .offset(OffsetSpecification.first())
                    .manualTrackingStrategy()
                    .builder();
        } else {
            // An unnamed consumer has no server-side tracking state,
            // so the requested replay position is always applied.
            builder = builder.offset(start);
        }

        try (Consumer consumer = builder.messageHandler((ctx, message) -> {
            if (received.get() >= limit || failure.get() != null) {
                return;
            }
            try {
                OrderEvent event = OrderEvent.decode(
                        message.getBodyAsBinary());
                // In-memory idempotency is only for this LAB invocation.
                boolean uniqueHere = seenIds.add(event.eventId());
                if (uniqueHere) {
                    orderState.put(event.orderId(),
                            event.action() + ", amount " + event.amount());
                }
                int index = received.incrementAndGet();
                lastProcessedOffset.set(ctx.offset());
                System.out.printf(
                        "received=%d offset=%d eventId=%s order=%s"
                        + " action=%s newInThisRun=%s%n",
                        index, ctx.offset(), event.eventId(),
                        event.orderId(), event.action(), uniqueHere);

                if (resume) {
                    // Only request checkpoint AFTER processing succeeds.
                    ctx.storeOffset();
                }
                done.countDown();
            } catch (Exception error) {
                failure.compareAndSet(null, error);
                System.err.println(
                        "Processing failed, NOT checkpointing: " + error);
            }
        }).build()) {
            System.out.printf(
                    "Mode=%s limit=%d. Waiting for stream deliveries...%n",
                    resume ? "resume" : "replay/tail", limit);

            boolean reachedLimit = done.await(
                    READ_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
            if (failure.get() != null) {
                throw new IllegalStateException(
                        "Invalid message or projection failure",
                        failure.get());
            }

            // Explicit final offset store for this short tutorial run;
            // in production coordinate checkpoint with durable DB commit.
            if (resume && lastProcessedOffset.get() >= 0) {
                env.storeOffset(
                        CONSUMER_NAME, STREAM, lastProcessedOffset.get());
                System.out.println(
                        "Requested checkpoint offset="
                        + lastProcessedOffset.get());
            }

            if (!reachedLimit) {
                System.out.println(
                        "Read timed out: received " + received.get()
                        + " of " + limit + " events."
                        + " This is expected with next/last or retention.");
            }
        }

        Map<String, String> sorted = new TreeMap<>(orderState);
        System.out.println(
                "In-memory projection for THIS invocation:");
        sorted.forEach((orderId, state) ->
                System.out.println(orderId + " => " + state));
        System.out.println(
                "Final observed offset=" + lastProcessedOffset.get()
                + " ; events this run=" + received.get());
    }
}
```

### Giải thích các điểm quan trọng của chương trình

1. **`Environment` sống lâu:** Client quản lý connections, topology, metadata và recovery. Bài tạo một environment mỗi command vì đó là process CLI độc lập; ứng dụng service thực cần giữ lâu và đóng khi shutdown.
2. **`env.streamExists` trước khi tạo:** `init` không thay đổi retention của stream đã tồn tại. Muốn điều chỉnh retention, dùng RabbitMQ policies có kiểm soát; không xóa/tạo lại stream chứa dữ liệu.
3. **Named producer:** `history-lab-publisher` và publishing IDs 0–15 giúp broker lọc lần publish trùng theo **highest publishing ID**. Publisher ID **không phải** stream offset.
4. **Publisher confirmations:** `Producer.send(...)` dùng callback và `CountDownLatch` chờ; timeout là **UNKNOWN**, không kết luận event chưa vào stream. `confirmTimeout(Duration.ZERO)` tắt timeout callback nội bộ để hỗ trợ recovery/dedup; caller vẫn có hạn chờ riêng cho lab.
5. **Replay không tên:** `replay first ...` không cấu hình `name()` nên không có checkpoint ở broker; có thể lặp lại từ đầu độc lập.
6. **Resume có tên:** `history-lab-resumer` + `manualTrackingStrategy`, sau xử lý mới gọi `ctx.storeOffset()`. Lần sau, offset broker đã lưu được ưu tiên so với `first()` truyền trong mã.
7. **Timeout 25 giây:** Nếu đọc `next` mà không có messages mới hoặc chỉ còn ít dữ liệu retained, chương trình thoát và báo số đã đọc; không có nghĩa RabbitMQ lỗi.
8. **Projection là in-memory:** Chỉ hiển thị các events trong **lần chạy hiện tại**, không lưu DB giữa hai process. Mục tiêu là chứng minh replay/offset; production phải atomic update projection+checkpoint trong DB riêng.
9. **Không có consumer ACK như AMQP work queue:** Native Stream Client sử dụng offset tracking thay cho settlement để đánh dấu message đã xóa. Consumer vẫn có thể đọc lại message cũ ngay sau khi một consumer khác xử lý.
10. **Không dùng app event timestamp để suy offset:** Khi parse `time:...`, Java Client gửi Unix timestamp milliseconds để broker chọn chunk theo **broker arrival time**; không dựa trên thời điểm `createdAt` do producer tự ghi.

### Giới hạn chính xác của mã demo

Đây là chương trình học tập, không triển khai vào production: không có DB transaction, schema registry, external offset store, credential rotation, structured metrics/trace, DLQ/error stream, graceful partition rebalancing hoặc ownership lease. Với tên producer và consumer cố định, **không chạy hai instances cùng tên đồng thời**. Đặc biệt, nếu quá trình xử lý message gây lỗi mà callback tiếp tục nhận các messages sau đó, việc checkpoint cao hơn một bản ghi lỗi sẽ **bỏ qua event lỗi trong lần resume**; production phải dừng/cô lập partition và chỉ checkpoint contiguous processed offsets.

**Cảnh báo tính nhất quán:** Một consumer callback có thể được gọi song song với logic main; đoạn code dùng concurrent collections, atomic counters và CountDownLatch để demo. Khi cần per-key ordering hoặc DB side effects, phải thiết kế executor/partition ownership rõ và không tự commit checkpoint vượt qua message chưa xử lý thành công.

## 9. Bước 1 — Tạo stream và kiểm tra retention

Đứng trong thư mục `rabbitmq-stream-history-lab` đã có `pom.xml` và source Java, chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="init"
```

Kỳ vọng:

```text
Created history.orders.v1
Retention: 7d / 128MB; segment target: 16MB
```

Chạy lại `init`:

```text
Stream already exists: history.orders.v1 (retention not overwritten)
```

### Xem trạng thái broker

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / \
  name type durable messages

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

Trong Management UI, tìm queue/stream `history.orders.v1` thuộc vhost `/`, xác nhận type `stream`. Đừng nhầm nó với một classic queue cùng tên ở vhost khác.

### Retention là cam kết giữ dữ liệu tuyệt đối?

**Không.** Với `maxAge(7 ngày)` và `maxLengthBytes(128MB)`, broker có thể loại bỏ **các segment cũ** khi retention conditions đạt. Đây là giới hạn **độ tuổi/dung lượng dữ liệu còn được giữ**, không phải backup và cũng không phải điều kiện một consumer đã hoàn tất.

| Cấu hình demo | Ý nghĩa | Điều không bảo đảm |
|---|---|---|
| `maxAge(Duration.ofDays(7))` | Dữ liệu lịch sử quá tuổi có thể bị loại bỏ | Không phải tất cả messages được giữ đủ chính xác 168 giờ |
| `maxLengthBytes(ByteCapacity.MB(128))` | Nhắm giới hạn dung lượng của stream | Không phải hard exact byte cap |
| `maxSegmentSizeBytes(ByteCapacity.MB(16))` | Broker chia log thành segments, retention xóa nguyên segment | Không xóa từng message riêng |
| Named consumer checkpoint | Lưu tiến độ đọc | Không làm retention chờ consumer lag |
| Replication nếu có nhiều broker nodes | Chịu lỗi một số member theo quorum | Không phục hồi dữ liệu đã hết retention |

Retention được đánh giá ở **segment granularity** khi segments rollover. Với vài chục events nhỏ của lab, stream có thể chỉ có **một segment**, retention sẽ không tự xóa dữ liệu để chứng minh max age/size. Bài riêng về retention cần tạo đủ messages để có nhiều closed segments hoặc quan sát ở test cluster thời gian dài; **không làm đầy disk thật** để thử.

## 10. Bước 2 — Publish 12 sự kiện lịch sử

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="seed"
```

Kỳ vọng (số last publishing ID trước chạy tùy trạng thái lab):

```text
Broker last publishing ID before run: -1
Confirmed 12 publishing attempts, first publishing ID 0
```

Khi stream/producers mới, broker chưa có last publishing ID nên có thể trả một sentinel như `-1`; kiểm tra theo client version thay vì cứng hóa điều này thành requirement. Sau `seed`, highest publishing ID thường là `11`.

### Publisher confirm ở Stream Client

Code gửi các events bất đồng bộ bằng `Producer.send(message, confirmationHandler)`. Broker gọi callback khi publish được xác nhận hoặc thất bại. `CountDownLatch` chỉ cho phép CLI kết thúc sau khi **12 attempts có kết quả confirm**. Đó là **publisher acceptance**, không phải consumer đã xem hay ACK.

**Đừng sửa lab để bỏ callbacks và gọi đó là reliable publisher.** Nếu kết nối mất sau khi broker đã lưu message nhưng trước khi confirm đến, outcome ở producer là **UNKNOWN**; named producer + publishing ID có thể lọc duplicate khi retry phù hợp, còn application durable outbox vẫn cần ở kiến trúc production.

### Tại sao có tên producer?

```java
Producer producer = env.producerBuilder()
    .stream("history.orders.v1")
    .name("history-lab-publisher")
    .confirmTimeout(Duration.ZERO)
    .build();

producer.send(
    producer.messageBuilder()
        .publishingId(0L)
        .addData("EVT-001|ORD-100|CREATED|120".getBytes(
            StandardCharsets.UTF_8))
        .build(),
    status -> System.out.println(status.isConfirmed())
);
```

Broker duy trì **highest publishing ID** theo (producer name, stream). Nếu producer chạy lại với ID đã nhận trước đó, broker có thể **lọc bản gửi trùng nhưng vẫn confirm**. Cơ chế chỉ đúng khi **publishing IDs tăng nghiêm ngặt**, không có hai live producers dùng cùng tên đưa IDs xen kẽ. Nếu publish ID 20 trước rồi 13 sau, bản 13 có thể bị **drop như một duplicate**, dù event 13 chưa từng lưu.

### Lab chứng minh dedup

Chạy `seed` **lần thứ hai**, cùng named producer và publishing IDs 0–11:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="seed"
```

Nếu stream chưa bị xóa, producer name không đổi và highest ID đã là 11, broker **không append thêm 12 events**; nó có thể xác nhận các attempts là duplicates. Chứng minh bằng `replay first 12` và quan sát stream count/offset; **không chỉ dựa vào việc hai lần CLI đều in “Confirmed 12”**.

**Giới hạn dedup:** Publishing IDs là producer-specific và broker chỉ giữ **mức cao nhất**, không phải một bảng exact IDs vô hạn. Để chống nghiệp vụ trùng khi nhiều producers/streams, dùng business `eventId` và inbox/unique constraint ở consumer.

## 11. Bước 3 — Replay toàn bộ lịch sử từ đầu

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay first 12"
```

Với một stream lab mới đã publish đủ 12 events, kỳ vọng thấy các dòng có `EVT-001 ... EVT-012` (offset hiển thị thực tế do broker cấp), sau đó:

```text
In-memory projection for THIS invocation:
ORD-100 => SHIPPED, amount 120
ORD-101 => CANCELLED, amount 80
ORD-102 => SHIPPED, amount 200
ORD-103 => PAID, amount 50
Final observed offset=<real offset> ; events this run=12
```

**Kết quả projection chỉ đúng đầy đủ khi đọc từ lịch sử còn đủ và theo thứ tự**. Nếu retention đã xóa đầu log, `first` chỉ bắt đầu từ **offset đầu còn tồn tại**, không tái tạo được toàn bộ business state ban đầu.

### Thử đọc lại lần thứ hai

Chạy đúng lệnh trên **hai lần**, không cần publish lại. Bạn vẫn nhìn thấy 12 events vì **đọc stream không xóa message**. Đây là khác biệt quan trọng với AMQP work queue nhận message và ACK rồi xóa.

### Hai cách dùng replay

- **Analytics/audit:** đọc lại cùng dữ liệu vào một tính toán độc lập, không thay đổi business DB hoặc gọi external API.
- **Rebuild projection:** tạo bảng trạng thái mới từ một snapshot đã biết + các events sau snapshot, hoặc từ đầu retention đầy đủ; cần idempotency/version guards và cutover có kế hoạch.

**Không dùng replay để gọi lại payment API/email gửi ra ngoài**. Các event cũ có thể đã tạo side effects trong lần xử lý trước; replay phải là một pipeline có tác động được kiểm soát và đích dữ liệu tách biệt.

## 12. Bước 4 — Bắt đầu từ offset cụ thể

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay offset:5 5"
```

Bạn sẽ nhận **tối đa 5 events** bắt đầu tại hoặc sau offset 5, tùy dữ liệu còn retained và các offset tracking entries được ghi. Nếu chưa có checkpoint và stream mới, các offset của message thường bắt đầu gần 0; nhưng **không hard-code** event thứ 6 luôn có offset 5.

### Offset không phải business sequence

Một đoạn stream có thể có:

```text
Message EVT-005  stream offset=4
Tracking entry   occupies an offset internally
Message EVT-006  stream offset=6
Message EVT-007  stream offset=7
```

Sơ đồ **chỉ minh họa** offset gaps. Vì vậy, khi cần xây báo cáo “đọc từ EVT-006” chính xác, hệ thống phải duy trì một **event index → stream offset** hoặc filter theo eventId/business keys, không lấy publishing ID để truyền vào `OffsetSpecification.offset(...)`.

### Khi offset đã bị retention xóa

Client không “khôi phục” được data đã bị xóa. Broker có thể clamp một requested offset cũ về điểm đầu còn retained hoặc báo trạng thái tương ứng theo protocol/version. Quy tắc recovery: kiểm tra earliest available offset, xác định **gap** và dùng snapshot/backfill/DR; không giả định có thể rewind về offset 0 vĩnh viễn.

## 13. Bước 5 — Phân biệt first, last và next

| Offset specification | Kết quả trên stream đang có lịch sử | Tình huống dùng |
|---|---|---|
| `first()` | Bắt đầu từ **message đầu còn retained** | Rebuild/audit |
| `last()` | Bắt đầu tại **chunk cuối** hiện có, có thể gồm nhiều messages | Xem phần cuối gần nhất |
| `next()` | **Không giao lịch sử đã có**, chỉ đợi messages mới publish sau subscription | Live tail |
| `offset(n)` | Bắt đầu tại vị trí offset n hợp lệ/được điều chỉnh theo retention | Resume/reprocess từ checkpoint |
| `timestamp(t)` | Bắt đầu từ chunk xấp xỉ thời điểm broker ghi | Replay khoảng thời gian |

### last không tương đương “chỉ lấy message cuối”

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay last 5"
```

Stream messages được lưu trong **chunks**. `last()` trỏ đến **chunk cuối**, do đó có thể nhận **hơn một message**, thậm chí những message có timestamp sớm hơn bạn nghĩ. Khi yêu cầu đọc “5 events cuối” một cách chính xác, nên có index/offset query và logic lấy tail theo business key; `last()` chỉ là stream subscription start hint.

### next không tự đọc dữ liệu đã publish

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay next 4"
```

Nếu không có publisher hoạt động **sau khi subscription mở**, chương trình chờ rồi thoát với `Read timed out ... 0 of 4 events`. Đó là hành vi đúng. Một người mới học dễ nghĩ consumer “không hoạt động” vì default Java Stream Client cũng là `next()`, **không phải** `first()`.

## 14. Bước 6 — Tail lịch sử khi publisher tiếp tục ghi

Mở **hai terminal** trong cùng thư mục lab và cùng biến môi trường.

### Terminal A: khởi tạo subscription live

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="tail 4"
```

Đợi dòng `Waiting for stream deliveries...` cho biết consumer được tạo và đang nhận deliveries. Bài đặt read timeout 25 giây nên **chạy Terminal B khi Terminal A còn đang chờ**.

### Terminal B: publish 4 events mới

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="append"
```

Kỳ vọng Terminal A nhận events `EVT-013` đến `EVT-016` và Terminal B nhận xác nhận 4 publishing attempts. Các event `EVT-001 ... EVT-012` **không xuất hiện lại** ở Terminal A vì subscription bắt đầu tại `next()`.

Nếu `tail` đã timeout trước lúc append thì không có replay tự động; chạy `tail` lại và publish events **mới hơn publishing ID 15** hoặc dùng `replay first 16` để xem các events đã append. **Chạy lại `append` với cùng publishing IDs 12–15 sẽ bị broker dedup** và không sinh dữ liệu mới cho `tail`.

### Ranh giới đảm bảo trong chế độ live

`next()` không có checkpoint. Nếu chương trình dừng 10 phút, các sự kiện ghi trong 10 phút đó không tự được giao lại ở lần dùng `next()` sau. Nếu cần **không bỏ sót trong downtime**, dùng **named consumer + offset tracking** hoặc external checkpoint, không dùng live tail thuần túy cho pipeline nghiệp vụ quan trọng.

## 15. Bước 7 — Đọc lịch sử theo thời điểm

RabbitMQ chọn subscription start theo **broker message arrival timestamp**, được lưu ở **chunk granularity**. Đây **không phải** trường timestamp bên trong payload do ứng dụng tùy ý gán.

### Tạo một mốc quan sát

Trên shell POSIX, ghi thời điểm UTC **trước khi publish một lô mới**:

```bash
MARKER=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
echo "$MARKER"
```

Nếu bạn chưa publish `append`, chạy `append` sau mốc này rồi:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay time:$MARKER 4"
```

Nếu đã chạy `append` từ trước, dùng một timestamp tương ứng với khoảng thời gian đã ghi (hoặc tạo một stream lab mới) thay vì giả định lệnh trên có thể tìm ra events từ quá khứ theo mốc mới.

**Kết quả không nhất thiết chính xác bốn events:** Broker chọn **chunk** gần thời điểm được yêu cầu, có thể gửi messages được publish **trước** marker một chút. Khi cần báo cáo kiểu “mọi đơn phát sinh từ 14:00:00Z đến 14:15:00Z”, ứng dụng phải **lọc thêm eventTime** (và kiểm tra timezone/clock skew), không dựa riêng `OffsetSpecification.timestamp(...)` như một truy vấn SQL chính xác.

### Độ chính xác và thứ tự

- Broker arrival time phục vụ subscription start, không bảo đảm phản ánh time-of-business.
- Clock skew của producers khiến `createdAt` trong payload có thể khác timestamp broker.
- Streams giữ thứ tự log trong từng partition, nhưng dữ liệu từ nhiều producers có thể có **eventTime đảo chiều**.
- Muốn sự kiện theo business key giữ ordering xuyên shards, cần partition routing ổn định/super streams design.

## 16. Bước 8 — Named consumer lưu offset và tiếp tục sau khi dừng

Ở chế độ `replay`, lần nào cũng đọc lại theo vị trí chỉ định. Với một **projection worker chạy liên tục** cần ghi nhớ tiến độ qua restart, RabbitMQ Streams cung cấp **server-side offset tracking**. Để dùng, consumer phải có **name ổn định** và gọi lệnh store offset (tự động hoặc thủ công).

### 16.1. Lượt đầu: xử lý 5 events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 5"
```

Trong lab **mới hoàn toàn chưa có stored offset** của `history-lab-resumer`, `.offset(OffsetSpecification.first())` được áp dụng; chương trình nhận **5 events đầu tiên** và sau xử lý gọi `ctx.storeOffset()`. Lệnh `env.storeOffset(CONSUMER_NAME, STREAM, lastProcessedOffset)` ở cuối nhằm yêu cầu lưu checkpoint cuối trước khi CLI thoát.

Ví dụ:

```text
Mode=resume limit=5. Waiting for stream deliveries...
received=1 offset=0 eventId=EVT-001 order=ORD-100 action=CREATED ...
received=2 offset=1 eventId=EVT-002 order=ORD-100 action=PAID ...
...
received=5 offset=4 eventId=EVT-005 order=ORD-100 action=PACKED ...
Requested checkpoint offset=4
Final observed offset=4 ; events this run=5
```

**Offsets trên chỉ là ví dụ.** Đã có offset tracking entries thì các raw stream offsets có thể không liên tiếp/khác ví dụ; chỉ đối chiếu **eventId và số lượng unique business events**.

### 16.2. Lượt thứ hai: tiếp tục 7 events kế

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 7"
```

Nếu checkpoint đã được broker ghi thành công, named consumer sẽ nhận **EVT-006 ... EVT-012** thay vì bắt đầu lại từ EVT-001. Đây là điều đáng kiểm tra: trong source code vẫn có `first()`, nhưng broker-stored offset của **cùng stream+name** được dùng làm vị trí tiếp tục.

Nếu bạn đã từng chạy `resume` trên cùng Docker named volume, checkpoint sẽ có trạng thái cũ và expected output có thể khác. Để chạy lại từ đầu **mà không xóa dữ liệu sản xuất**, dùng một consumer name mới cho một workflow replay mới hoặc đọc với unnamed `replay first 12`; đừng sửa checkpoint của worker production đang chạy.

### 16.3. Lượt thứ ba: chỉ còn events chưa đọc

Nếu `append` đã ghi EVT-013...EVT-016, chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 4"
```

Kỳ vọng nhận bốn events bổ sung và lưu checkpoint mới. Nếu chưa append hoặc retention đã xóa dữ liệu, mode này có thể timeout/chỉ nhận ít hơn bốn; cần dựa vào stream state, không suy “consumer lỗi”.

### 16.4. Manual vs automatic tracking

| Cách theo dõi | API Java Stream Client | Ưu điểm | Giới hạn |
|---|---|---|---|
| Không tracking | Không có consumer `name()` | Replay từ first/offset/timestamp tự do | Không resume qua process restart |
| Auto tracking | `name("...").autoTrackingStrategy()...` | Tiện, lưu sau số message/interval | App có side effects khác có thể không atomic với checkpoint |
| Manual tracking | `name("...").manualTrackingStrategy()...` + `ctx.storeOffset()` | Chọn lúc **xử lý thành công** | Cần đảm bảo không checkpoint vượt event lỗi |
| External tracking | DB checkpoint + `subscriptionListener` | Atomic cùng business projection nếu thiết kế đúng | Phức tạp hơn, phải quản lý re-subscription và owner |

Ví dụ cấu hình tự động:

```java
Consumer consumer = environment.consumerBuilder()
    .stream("history.orders.v1")
    .name("analytics-worker")
    .autoTrackingStrategy()
        .messageCountBeforeStorage(1000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((ctx, msg) -> {
        // Chỉ dùng nếu business processing phù hợp auto tracking.
        inspect(msg);
    })
    .build();
```

Số 1.000 chỉ minh họa. Client default thường lưu offset sau **10.000 messages**, kiểm tra định kỳ khoảng **5 giây**. Không cần ghi checkpoint sau **từng** event trên production: broker stores offset tracking entries trong stream, ghi quá thường xuyên tạo write amplification. Lab chỉ có vài events nên ghi thường xuyên để dễ quan sát.

### 16.5. Một checkpoint không đồng nghĩa exactly-once processing

```mermaid
sequenceDiagram
  participant S as Stream
  participant W as Worker
  participant DB as Projection DB
  S->>W: EVT-007 offset=8
  W->>DB: UPDATE order status=SHIPPED
  DB-->>W: COMMIT
  Note over W,S: Worker crash trước khi storeOffset
  W--xS: No new checkpoint stored
  Note over S,W: Lần khởi động sau nhận lại EVT-007
  W->>DB: Idempotent upsert/dedup EVT-007
```

Nếu DB commit thành công nhưng broker chưa nhận checkpoint, event có thể được xử lý lại sau restart. Đây là **at-least-once projection processing**; phải thiết kế idempotency. Ngược lại, nếu checkpoint được lưu **trước** DB commit rồi DB transaction thất bại, lần resume có thể **bỏ qua event chưa apply**. Đây là lý do hướng dẫn manual tracking là **process/commit trước, checkpoint sau**.

## 17. Bước 9 — Restart broker nhưng vẫn giữ stream data

Mục tiêu: phân biệt **restart process** với **xóa dữ liệu**. Ta dùng named Docker volume cho RabbitMQ data path.

### 17.1. Snapshot trước restart

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / name type messages

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

Lưu eventIds/offsets đã đọc và last publishing ID ghi từ kết quả Java. Trong lab, nếu có ứng dụng publisher/consumer đang chạy, hãy kết thúc graceful để dễ đối chiếu state; production cần runbook drain/quorum/backup.

### 17.2. Dừng container, giữ named volume

```bash
# Container auto-removes vì --rm; volume vẫn được giữ.
docker stop rmq-history-lab

# Xác nhận named volume vẫn còn.
docker volume inspect rmq-history-lab-data
```

### 17.3. Khởi động lại với **cùng hostname, nodename, volume**

```bash
docker run -d --rm \
  --name rmq-history-lab \
  --hostname rmq-history-lab \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_NODENAME=rabbit@rmq-history-lab \
  -e RABBITMQ_DEFAULT_USER=history_lab \
  -e RABBITMQ_DEFAULT_PASS=history_lab_local_only \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v rmq-history-lab-data:/var/lib/rabbitmq \
  rabbitmq:4-management

# enabled_plugins có thể không nằm trên volume data ở một số images,
# nên luôn xác minh và bật lại plugin sau khi tạo container mới.
docker exec rmq-history-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

Docker container đầu có thể vẫn đang khởi động; nếu CLI báo broker not running, kiểm tra logs/readiness trước khi chạy tiếp. Không chạy nhiều containers **cùng gắn read-write vào một RabbitMQ data directory**.

### 17.4. Kiểm tra dữ liệu sau restart

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay first 12"

docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1
```

Kỳ vọng stream và 12 events vẫn còn trong retention. Chạy `resume 1` sẽ tiếp tục **sau checkpoint cuối** thay vì tự động reset về first, nếu stream còn message mới. Nếu checkpoint đã ở cuối, chương trình có thể timeout: đó là hành vi đúng.

**Không suy từ việc test một node Docker restart thành bằng chứng HA.** Dữ liệu có thể tồn tại qua process restart nhưng không chịu được mất disk/host nếu chưa backup/replication. Với cluster production cần ba RabbitMQ nodes ở các failure domains phù hợp và stream replicas/leader health.

## 18. Retention đối đầu với consumer lag: tại sao không thể replay mãi?

Stream retention được xác định bởi **tuổi segment và kích thước log**, không bởi việc mọi consumers đã đọc xong. Giả sử:

```text
Stream retention = 7 days / 128 MB
Analytics worker processed through offset 1,000,000
Audit worker paused for 10 days
Broker discarded old closed segments

Audit worker resumes at offset 100,000
→ Earliest retained offset might now be 800,000
→ Events 100,000..799,999 are no longer available in stream
```

Số offset chỉ là giả định; điều quan trọng là **checkpoint có thể tụt sau earliest retained offset**. Vì vậy cần giám sát:

| Đại lượng | Ý nghĩa | Alert khi |
|---|---|---|
| Last written offset | Điểm cuối đã ghi vào stream | Không có ingress khi dự kiến có |
| Last processed/stored offset | Tiến độ của consumer | Không tăng trong khi stream tiếp tục ghi |
| Offset lag | Khoảng cách offsets giữa stream head và consumer | Tăng không kiểm soát |
| Oldest unprocessed event age | SLO trễ theo thời gian nghiệp vụ | Gần retention window |
| Earliest retained offset | Lịch sử đầu còn khả dụng | Vượt quá consumer checkpoint |
| Stream disk bytes | Capacity consumed | Gần retention hoặc disk alarms |

**Không dùng offset difference làm số lượng message chính xác:** offsets có gaps và non-message records. Để lập SLO theo thời gian, sử dụng event timestamp/processed timestamps và số events thực. Với super streams có nhiều partitions, phải theo dõi lag theo **từng partition**, không cộng các offsets như một chuỗi liên tục.

### Cách phục hồi khi đã mất lịch sử cần thiết

1. **Ngừng cutover** sang projection mới và báo rõ có data gap.
2. Xác định earliest retained offset và timestamp, đối chiếu checkpoint/last complete snapshot.
3. Nếu có **durable snapshot + event archive/outbox/event store**: dựng lại từ snapshot, backfill các gaps, rồi replay phần còn retained.
4. Nếu không có nguồn bù dữ liệu, **không cam kết dựng lại trạng thái chính xác**; cần domain-specific reconciliation và chấp nhận mức thiếu lịch sử.
5. Tăng retention window/capacity theo RPO và thời gian tối đa consumers có thể nghỉ. Không hạ retention hay purge stream để “chạy lại nhanh”.

### Vì sao không có DLQ native kiểu work queue?

RabbitMQ Streams native không dùng `basic.ack/basic.nack(requeue)` để loại bỏ hoặc chuyển một bản ghi sang DLX sau xử lý. Một event lỗi vẫn nằm trong retained log, consumer có thể **dừng tại offset đó** hoặc đưa event lỗi sang một **error stream/quarantine topic** theo code ứng dụng với publish confirm, rồi mới checkpoint theo policy.

Nếu yêu cầu retry theo delay/DLQ kiểu AMQP work queue, cân nhắc tách pipeline: stream log lưu lịch sử, một worker lấy stream events và đưa công việc vào quorum work queue có retry/DLX, giữ business eventId để dedup. **Không tuyên bố RabbitMQ Streams có sẵn exactly-once retry chỉ vì có offset tracking.**

## 19. Từ demo in-memory sang projection đúng đắn trong database

Trong mã Java, `orderState` là Map rỗng mỗi lần chạy. Bởi vậy `resume 5` rồi `resume 7` **không tạo nên một projection hoàn chỉnh trên disk**: hai process không chia sẻ Map. Đây không phải bug RabbitMQ; đó là giới hạn của **state của ứng dụng**. Để xây hệ thống đọc lại lịch sử thật, cần tách **log input** và **projection store**.

### Kiến trúc projection có checkpoint ngoại vi

```mermaid
flowchart LR
  S["Stream history.orders.v1"] --> W["Projection worker\none logical owner"]
  W --> T["DB transaction\ninbox + projection + checkpoint"]
  T --> P["orders_projection"]
  T --> I["projection_inbox\nUNIQUE(eventId)"]
  T --> C["projection_checkpoint\nstream → lastOffset"]
  C -.-> W
  A["Analytics reader\nunnamed from first"] -.-> S
```

**Nguyên tắc atomicity:** Một DB transaction phải đưa cả **idempotent side effect** và **checkpoint external** vào cùng một commit. Nếu worker crash trước commit, sự kiện vẫn cần được đọc lại; nếu commit rồi crash trước khi Kafka/RabbitMQ được thông báo, lần đọc lại phải được nhận diện là duplicate mà không apply lại side effect.

### 19.1. SQL schema gợi ý (PostgreSQL)

```sql
CREATE TABLE orders_projection (
    order_id TEXT PRIMARY KEY,
    last_status TEXT NOT NULL,
    amount INTEGER NOT NULL,
    last_event_id TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE projection_inbox (
    projection_name TEXT NOT NULL,
    stream_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projection_name, stream_name, event_id)
);

CREATE TABLE projection_checkpoint (
    projection_name TEXT NOT NULL,
    stream_name TEXT NOT NULL,
    last_processed_offset BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projection_name, stream_name)
);
```

**Schema là hình mẫu, chưa phải migration production**: cần thiết kế timezone, schemaVersion, optimistic locking, row-level permissions, archive/retention, partition migration và backup/restore. Không lưu raw PII trong event history tùy tiện.

### 19.2. Transaction xử lý một message

Pseudocode minh họa, không phải stored procedure hoàn chỉnh:

```text
BEGIN DB TRANSACTION:
  1. Lock checkpoint row for (projectionName, streamName).
  2. Validate event schema and business transition rules.
  3. INSERT inbox(eventId) ON CONFLICT DO NOTHING.
  4. If inbox insert succeeded:
       UPSERT orders_projection(orderId, status, amount, eventId).
     Else:
       Skip duplicate business side effect.
  5. Advance projection_checkpoint to this event offset.
     Only if no unprocessed prior event is being skipped.
COMMIT TRANSACTION;

If COMMIT succeeds:
  application can acknowledge progress in its own orchestration.
If any step fails:
  ROLLBACK; do not store a higher checkpoint.
```

**Checkpoint không phải một cơ chế khóa phân tán**. Nếu hai workers cùng xử lý một logical projection, DB row locks/leases hoặc fencing token phải bảo vệ ownership và thứ tự. Không dùng cùng `consumer name` trên hai independent Stream Client instances cùng lúc rồi hy vọng broker tự phân phối độc quyền như competing consumers của work queue.

### 19.3. Đăng ký từ checkpoint nằm ở DB

Stream Java Client hỗ trợ `subscriptionListener` để cập nhật start position trước mỗi subscription, kể cả lúc reconnect. Ví dụ API định hướng:

```java
// db là projection store tự triển khai, hỗ trợ transaction.
Consumer projectionConsumer = environment.consumerBuilder()
    .stream("history.orders.v1")
    .subscriptionListener(ctx -> {
        Long lastProcessed = db.loadLastCommittedOffset(
            "orders-projection", "history.orders.v1");
        ctx.offsetSpecification(
            lastProcessed == null
                ? OffsetSpecification.first()
                : OffsetSpecification.offset(lastProcessed + 1));
    })
    .messageHandler((ctx, msg) -> {
        OrderEvent e = decodeAndValidate(msg);
        db.commitEventAndCheckpointAtomically(
            "orders-projection",
            "history.orders.v1",
            ctx.offset(),
            e);
        // No broker offset tracking: DB checkpoint is source of truth.
    })
    .build();
```

Đây là **mã định hướng, không biên dịch trực tiếp**: `db`, `OrderEvent` và `decodeAndValidate` là các thành phần cần người học tự viết. API `subscriptionListener` được tài liệu client mô tả là experimental; phải kiểm tra compatibility, re-subscription behavior và tests trên version được dùng. Khi dùng checkpoint DB, bỏ server-side offset tracking nếu đặt name và dùng `noTrackingStrategy()` phù hợp, hoặc không đặt consumer name khi không cần SAC.

**Vì sao `lastProcessed + 1`?** DB lưu offset message đã commit; lần sau bắt đầu sau message đó. RabbitMQ offsets có thể có gaps; broker/client sẽ chọn vị trí hợp lệ tiếp theo. Điều quan trọng là **không bỏ qua các messages chưa commit**, không phải tính offset như số dòng liên tiếp.

### 19.4. Full rebuild bằng blue-green projection

Thay vì xóa bảng projection đang phục vụ:

1. Tạo bảng `orders_projection_v2` hoặc schema mới độc lập.
2. Chụp snapshot/ghi lại high-watermark của stream nếu cần điểm kết thúc xác định.
3. Consumer **mới**, đọc từ `first()` hoặc snapshot anchor còn giữ.
4. Apply idempotent events vào V2, lưu checkpoint riêng cho V2.
5. Catch up tới current stream head, so business counts/hash/last status.
6. Kiểm thử query/read APIs trên V2, error rate và consistency.
7. Chuyển traffic đọc sang V2 **có kiểm soát** rồi giữ V1 làm rollback window.

Nếu earliest retained offset đã vượt snapshot anchor, không thể làm full rebuild chỉ từ stream; trước khi cutover cần backfill từ nguồn khác hoặc báo bất khả thi.

## 20. Stream, exchange và AMQP queue: chọn luồng tích hợp

RabbitMQ stream có thể được khai báo như queue type `stream` trong AMQP 0-9-1, và có thể bind exchange:

```java
// AMQP 0-9-1 Java Client, CHỈ minh họa topology tương đương.
Map<String, Object> args = Map.of(
    "x-queue-type", "stream",
    "x-max-age", "7D",
    "x-max-length-bytes", 134_217_728L);

channel.queueDeclare(
    "history.orders.v1",
    true,  // durable
    false, // non-exclusive
    false, // non-auto-delete
    args);
channel.exchangeDeclare("orders.events", "topic", true);
channel.queueBind(
    "history.orders.v1",
    "orders.events",
    "order.#");
```

**Không chạy đoạn khai báo AMQP này trên stream đã được tạo bởi lab nếu arguments không tương đương:** khai báo một queue cùng tên nhưng xung đột arguments có thể gây `406 PRECONDITION_FAILED` và đóng channel. Trong bài, **chỉ dùng StreamCreator** để tạo stream. Đoạn AMQP ở đây giúp hiểu một stream có thể tham gia routing từ exchange theo nhu cầu tích hợp publisher cũ.

### Khi dùng client nào?

| Nhu cầu | Gợi ý |
|---|---|
| Publish/consume work queue, ACK, retry/DLX | AMQP 0-9-1 Java Client hoặc Spring AMQP |
| Đọc lịch sử từ offset/time, consumer tracking, high-throughput append | Native RabbitMQ Stream Java Client |
| Ghi event từ hệ hiện hữu dùng exchange | Bind AMQP stream queue với exchange và publish theo routing |
| Tính toán projection từ lịch sử | Native Stream Client + external DB checkpoint/idempotency |
| Nhiều partitions với ordering per business key | Super Stream + partition routing có kiểm soát |
| Consumer cần exactly-once side effect | Không broker API nào tự tạo exactly-once end-to-end; cần transactional design |

### Spring Boot: tích hợp Stream Client như một service riêng

Một ứng dụng Spring Boot có thể tạo `Environment` làm singleton bean và `Producer/Consumer` theo lifecycle Spring, nhưng **`spring-boot-starter-amqp` và `RabbitTemplate` không tự cung cấp native Stream Client API**. Nếu dùng Spring RabbitMQ Stream support, cần kiểm tra module/API tương thích version cụ thể; tránh trộn `@RabbitListener` semantics với native Stream Client `MessageHandler.Context#offset`.

Ví dụ bean lifecycle:

```java
@Configuration
public class StreamClientConfig {
    @Bean(destroyMethod = "close")
    public Environment streamEnvironment(
            @Value("${app.stream.host:localhost}") String host,
            @Value("${app.stream.port:5552}") int port,
            @Value("${app.stream.username}") String username,
            @Value("${app.stream.password}") String password) {
        return Environment.builder()
            .host(host).port(port)
            .username(username).password(password)
            .build();
    }
}
```

Đây là **đoạn tích hợp bổ sung**: cần import `org.springframework.context.annotation.*`, `org.springframework.beans.factory.annotation.Value`, `com.rabbitmq.stream.Environment` và module dependency thích hợp. Không copy thêm vào class `HistoryStreamLab` độc lập nếu chưa thiết kế Spring context. Mọi credential đến từ secret manager/k8s secret, không hard-code.

## 21. Observability: đo stream replay đúng cách

### Lệnh RabbitMQ đọc-only

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmq-streams list_stream_connections conn_name user vhost

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / \
  name type consumers messages messages_ready

docker exec rmq-history-lab \
  rabbitmq-diagnostics status

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

**Lệnh stream_status** giúp xem trạng thái stream/leader/member, còn `list_stream_connections` ghi kết nối dùng stream protocol; nó **không giống** AMQP `rabbitmqctl list_connections`. Các cột/field có thể thay đổi theo broker version, vì vậy xem output thực tế và trợ giúp `rabbitmq-streams help` trước khi tự động parse.

### Stream Management HTTP API

Plugin `rabbitmq_stream_management` bổ sung stream-specific endpoints. Ví dụ read-only trên broker lab:

```bash
# Các stream-protocol connections trong vhost /.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  'http://127.0.0.1:15672/api/stream/connections/%2F'

# Queue/stream properties (default vhost URL encoded).
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  'http://127.0.0.1:15672/api/queues/%2F/history.orders.v1'
```

Trong production, dùng HTTPS/least privilege, pagination hoặc vhost scoping; không lấy toàn bộ connections không giới hạn nếu cluster có nhiều clients. API có thể chứa username/client metadata; tránh ghi raw output vào công khai.

### Bộ chỉ số cần thu

| SLI | Dùng để trả lời câu hỏi gì? |
|---|---|
| Stream publish confirmed/s, NACK/timeout | Broker chấp nhận sự kiện có ổn không? |
| Publisher last publishing ID | Producer có tiến lên hay bị retry/filtered? |
| Stream leader/follower health | Replica members có quorum không? |
| Earliest/latest stream offset | Log còn lưu từ đâu tới đâu? |
| Per-consumer last stored/processed offset | Ai đang bị lag? |
| Oldest unprocessed event age | SLO trễ theo business time |
| Stream disk bytes / free disk / IOPS | Dung lượng/IO có chịu được retention/replay không? |
| Consumer delivery/s vs projection committed/s | Callback nhanh nhưng DB chậm? |
| Duplicate eventId count | Có replay/redelivery không được dedup? |
| Checkpoint store failures | Vì sao sau restart đọc lại quá nhiều? |
| Error/quarantine stream size | Events sai schema/poison có được xử lý không? |

**Không dùng “queue messages count” trong Management UI làm số event chính xác:** Stream offset tracking entries có thể được tính trong một số thống kê, khiến count cao hơn số business messages thật. Đếm unique eventId và event processing outcomes ở tầng ứng dụng.

### Phân biệt độ trễ và lượng dữ liệu

Trong replay, consumer có thể đọc nhanh tới **offset cuối** nhưng projection DB commit chậm hơn. Đừng checkpoint theo **last delivered offset**; checkpoint phải phản ánh **last durably processed offset**. Có thể đo hai series riêng: received position và committed position. Khoảng cách lớn giữa chúng là in-flight processing backlog, cần memory/backpressure budgets.

## 22. Production HA: replica, leader và failure domains

Một RabbitMQ Stream có **primary writer (leader)** và zero hoặc nhiều replicas. Với cluster ba-node, cấu hình thành viên phù hợp có thể duy trì availability nếu một node/failure domain mất nhưng vẫn còn đủ members. Lab Docker một-node chỉ có một stream member nên **không có khả năng chịu lỗi node**.

```mermaid
flowchart TB
  APP["Java Stream Producer"] --> LEADER["Stream leader\nNode A / AZ-a"]
  LEADER <-->|"replicate / quorum"| F1["Follower Node B / AZ-b"]
  LEADER <-->|"replicate / quorum"| F2["Follower Node C / AZ-c"]
  REPLAY["Consumer replay"] -.->|"read from suitable replica"| F1
  TAIL["Consumer tail"] -.-> LEADER
```

Trong cluster ba members, majority là **2/3**. Khi một AZ mất, nếu còn hai members hợp lệ có thể elect/duy trì leader; sẽ có gián đoạn ngắn và clients cần tự recover. Không hứa **zero downtime** hoặc **zero duplicates**: một publish chưa confirm lúc connection mất là UNKNOWN và có thể retry, cần dedup.

### Kiểm tra cluster trước khi maintenance

```bash
# Chạy trên broker node tương ứng của cluster thật (read-only).
rabbitmqctl cluster_status
rabbitmq-streams stream_status --vhost / history.orders.v1
rabbitmq-diagnostics alarms
```

Khi deploy Kubernetes, lưu ý:

- RabbitMQ Cluster Operator/StatefulSet có stable identity và **PVC riêng mỗi node**.
- Pod anti-affinity/topology spread giúp đặt RabbitMQ Pods qua AZ/hosts, nhưng **chưa chứng minh stream members thực sự trải ba AZ**.
- Zonal PV gắn một AZ; không kỳ vọng Pod có disk ở AZ-a tự mount sang AZ-b.
- Trước rolling upgrade/node drain, kiểm tra stream member/quorum/lag và PDB/quorum-critical behavior.
- Không force-delete PVC hoặc reset node để “mở lại offset”.

### Streams khác quorum queues trong replication/retention

| Tiêu chí | Quorum work queue | RabbitMQ Stream |
|---|---|---|
| Replication | Raft majority | Replicated stream với leader/followers |
| Consumer progress | ACK/NACK, Ready/Unacked | Offset/consumer tracking |
| Khi consumer xử lý | Delivery được settle, data queue có thể bị xóa | Log còn tồn tại trong retention |
| Khi một follower lag | Quorum health có thể bị ảnh hưởng | Replication lag và available readers/writers cần theo dõi |
| Khi một stream member mất | Không phải chỉ tăng consumer count để khôi phục | Khôi phục members/leader theo runbook |

**Đừng tạo stream với replication factor thấp chỉ để lab throughput cao rồi áp cùng cấu hình cho lịch sử quan trọng.** Retention, disk IOPS, network và replica placement phải được sizing cùng yêu cầu RPO/RTO.

## 23. Super Streams khi một stream đơn không đủ throughput

Một stream đơn cung cấp thứ tự theo một append-only log, nhưng throughput có thể bị giới hạn bởi **một leader/hot path**. RabbitMQ **Super Streams** là cách chia log thành nhiều stream partitions, cùng một tên logical super stream và routing strategy.

```mermaid
flowchart LR
  P["Events keyed by orderId"] --> HASH["Partition routing\nstable key hash"]
  HASH --> S0["orders-history-0"]
  HASH --> S1["orders-history-1"]
  HASH --> S2["orders-history-2"]
  S0 --> C0["Consumer partition 0\noffset 0 independent"]
  S1 --> C1["Consumer partition 1\noffset 1 independent"]
  S2 --> C2["Consumer partition 2\noffset 2 independent"]
```

**Những điểm cần thay đổi nếu mở rộng:**

1. Partition theo `orderId` để events của một order đi đến **cùng partition** khi cấu hình route ổn định.
2. Các partitions có offsets/retention riêng; **không có offset toàn cục** cho cả super stream.
3. Producer dedup name/publishing ID cần hiểu theo stream partition; IDs phải tuân thủ tăng dần và client routing.
4. Projection checkpoint là mapping `partitionName → lastCommittedOffset`; không dùng một cột số duy nhất cho toàn bộ partitions.
5. Replay nhiều partitions có thể interleave, **không bảo đảm global chronological ordering** giữa các orders.
6. Consumer group coordination/SAC per-partition cho phép failover; phải kiểm thử rebalancing, re-subscription và checkpoint handoff.

API Stream Client có `producerBuilder().superStream(...)` và `consumerBuilder().superStream(...)`, nhưng **cấu hình partition topology/routing cần đối chiếu phiên bản** và không phải đổi một dòng trong lab single-stream là đủ. Khi có yêu cầu “mọi sự kiện toàn hệ thống theo một thứ tự duy nhất”, sharding sẽ thay semantics; cần thương lượng với domain owner.

## 24. Performance: replay lượng lớn có thể ảnh hưởng live traffic

Streams tối ưu I/O theo segment và thường dùng nhiều **kernel page cache** để đọc lại. Một replay job quét dữ liệu hàng trăm GB có thể tranh disk IOPS, network và page cache với live publisher/consumer; nếu không có rate limiting, replay analytics có thể làm tăng publish confirm p99 hoặc gây disk pressure.

| Thông số | Nếu quá thấp | Nếu quá cao |
|---|---|---|
| Consumer flow credits | Pipeline chờ chunks nhiều hơn, throughput thấp | Memory/in-flight có thể tăng |
| Number of replay workers | Catch-up chậm | Hot disk/network, DB connection pressure |
| Per-message DB commit | Khó đạt throughput | Batch quá lớn gây lock/cutover lag |
| Retention max-age | Audit/rebuild window thiếu | Disk capacity tăng |
| Segment size | Nhiều files/metadata overhead | Retention granularity thô |
| Number of stream replicas | HA yếu | Disk/network replication overhead |
| Payload size | Ít chi phí I/O | Large events gây storage pressure |

### Một phép tính capacity sơ bộ

Nếu stream nhận 3.000 events/s, payload trung bình 2 KiB, trong bảy ngày:

\[
3{,}000 \times 2\,048 \times 86{,}400 \times 7
\approx 3.38\ \text{TiB raw data per full copy}
\]

Với ba replicas, storage aggregate chỉ tính raw payload đã khoảng **10.14 TiB**, chưa gồm segment/index/metadata, offset tracking, internal overhead, retention granularity, snapshots và headroom. Phải lập benchmark theo **event size distribution, compression, append rates, fsync, cache và replica placement**. Lab 128MB/7 ngày chỉ là cấu hình dạy học, **không thích hợp** nếu tải như ví dụ.

### Ước lượng thời gian bắt kịp

Một consumer projection cần replay 200 triệu events; DB có thể commit 20.000 unique events/s, trong khi stream mới phát sinh 10.000 events/s. Net catch-up là 10.000 events/s nếu không có reprocessing/poison errors:

\[
T_\mathrm{catchup} \approx
\frac{200\,000\,000}{20\,000-10\,000}
= 20\,000\ \text{giây} \approx 5.56\ \text{giờ}
\]

Nếu useful throughput ≤ ingress thì không bao giờ bắt kịp. Đây chỉ là **heuristic** trong steady workload; không tính cache warm-up, DB batch overhead, rebalances, retention, retries. Phải đo **unique DB commits/s** chứ không lấy stream delivered/s làm business success.

### Admission control cho replay

Ở production nên có:

- Max consumers và flow credits theo resource budgets.
- Per-partition rate limit/backpressure khi DB/API slow.
- Replay isolation trên replicas hoặc hạ tầng riêng khi hỗ trợ.
- Oldest unprocessed age và earliest-retained watermark alerts.
- Abort/cutover checks để không vượt retention window trước khi catch up.
- Không bật queue purge/remove segment để “giải phóng dữ liệu đã replay” — retention do broker quản lý.

## 25. Bảo mật, quyền riêng tư và retention compliance

Event history là dữ liệu có giá trị cao nhưng cũng có thể chứa **PII hoặc business secrets**; giữ stream bảy ngày không có nghĩa dữ liệu tự đáp ứng quy định.

| Vấn đề | Yêu cầu vận hành |
|---|---|
| TLS | Stream protocol dùng TLS listener (thường 5551), xác minh CA/SAN/hostname |
| Vhost isolation | Mỗi môi trường/tenant có vhost và permissions phù hợp |
| Publisher permissions | Chỉ có quyền cần để declare/write stream theo pipeline |
| Consumer permissions | Read-only với stream cần audit, không cấp admin |
| Management API | Cấp quyền riêng, không expose Internet, phân quyền endpoint |
| Replay authorization | Không cho bất kỳ developer nào replay PII từ production |
| Data encryption | At-rest encryption cho PV, backups và logs |
| GDPR/privacy | Không giả định retention là cơ chế xóa theo từng record |
| Logs/traces | Không log raw payload, tokens, card data, customer identifiers nhạy cảm |
| Producer dedup | Name ổn định, không chia sẻ giữa live concurrent producers |
| Credential rotation | Cấu hình secret management và connection recovery |

### Retention không phải quyền “xóa một event bất kỳ”

Streams là immutable append-only segments. Khi phải xóa dữ liệu cá nhân theo yêu cầu, retention segment-based có thể không đủ mức chính xác cần thiết. Kiến trúc có thể cần lưu **reference/pseudonymous IDs**, mã hóa payload/key separation, giới hạn lịch sử nhạy cảm, data governance và cơ chế delete/tombstone xử lý ở read model. Đừng hứa rằng ứng dụng có thể xóa một message đơn lẻ trong stream mà không ảnh hưởng các messages khác.

### Spring/Java secrets

Trong lab credentials được truyền qua env vì mục tiêu học, nhưng môi trường thật cần:

- Kubernetes Secrets/external secret manager; hạn quyền read.
- Không bật debug AMQP/stream frames có raw payload khi có PII.
- Certificate verification (không `trustAll`).
- Rotate username/password/TLS cert với cơ chế reconnect/backoff.
- Giới hạn số connections/consumer subscriptions theo tenant.

## 26. Lỗi phổ biến và cách phân loại

| Triệu chứng | Nguyên nhân có khả năng | Nguồn kiểm chứng | Cách xử lý |
|---|---|---|---|
| Kết nối cổng 5552 bị refused | Stream plugin chưa enable hoặc port chưa publish | `rabbitmq-diagnostics listeners`, Docker ports | Bật plugin/mở đúng listener |
| Mở connection ban đầu được, tạo Producer lỗi hostname | `advertised_host` là hostname container không resolve từ host | Stream metadata/logs, DNS | Đặt advertised host mà client truy cập được |
| AUTH_FAILED | Sai user/pass/vhost hoặc account không có quyền | Broker auth logs, permissions | Sửa secrets và ACL |
| `init` báo đã tồn tại nhưng retention khác | Stream đã được tạo với config cũ | Stream args/UI/CLI | Thay policy có kiểm soát, không xóa data |
| `seed` timeout | Broker memory/disk alarm, network, no majority, publisher failure | Logs/alarms/producer callbacks | Giữ UNKNOWN, không bỏ event |
| `seed` lần hai không tăng số messages | Broker dedup theo publishing ID | Last publishing ID, replay eventIds | Đây là expected |
| `append` chạy trước `seed`, sau đó seed mất | Highest publishing ID đã lên 15 | Named producer dedup state | Dùng lab mới/producer mới theo runbook |
| `replay next` không nhận lịch sử | Next chỉ đợi data mới | Offset mode, publish timeline | Dùng first/offset/timestamp |
| `replay last` không chỉ nhận event cuối | Last lấy chunk cuối | Chunk/segment layout | Không coi last là SQL LIMIT 1 |
| `replay first` không còn EVT-001 | Retention xóa segments cũ | Earliest offset/retention metrics | Snapshot/backfill nếu cần |
| `resume 5` không bắt đầu từ EVT-001 | Named consumer đã có checkpoint | Name/stream/stored offset | Dùng name replay riêng, không reset worker live |
| `resume` đọc lặp event cuối | Checkpoint ghi trễ/crash giữa DB và store | App logs/DB commits | Idempotency, atomic external checkpoint |
| Projection lệch trạng thái | Replay từ giữa log vào DB rỗng; event order | History completeness/state transition | Rebuild từ snapshot/first đầy đủ |
| Hai named consumers cùng tên cạnh tranh checkpoint | Không có uniqueness enforcement/ownership | Consumer list, application instances | Lease/fencing hoặc SAC đúng semantics |
| Stream disk tiếp tục tăng | Retention segment chưa rollover hoặc không có policy | Stream status, disk, policies | Sizing và retention; không xóa files thủ công |
| Không có stream members/quorum | Node/PV/replica unavailable | `stream_status`, cluster_status | Khôi phục cluster/replica an toàn |
| Consumer đọc nhanh nhưng DB chậm | Callback > commit capacity | DB pool, projection lag | Rate limit, flow credits, batch commits |
| `rabbitmqctl list_connections` không thấy Java stream client | Đang xem AMQP connection list | `rabbitmq-streams list_stream_connections` | Dùng stream-specific CLI |
| `GET /api/stream/...` trả 404 | Stream management plugin chưa enable hoặc URL sai | Plugins/API docs | Enable plugin/verify endpoint |
| Out-of-order business events khi super stream | Partition keys khác/đa partition | Routing/partition-level offsets | Keyed routing, no global ordering assumption |

### Cây quyết định

```mermaid
flowchart TD
  A["Reader không nhận đúng lịch sử"] --> B{"Stream tồn tại và plugin/port OK?"}
  B -->|Không| INFRA["Bật plugin/check 5552,\nadvertised host, TLS, user/vhost"]
  B -->|Có| C{"Offset mode là next?"}
  C -->|Có| NEXT["Đợi message mới hoặc chọn first/offset"]
  C -->|Không| D{"Named consumer có stored checkpoint?"}
  D -->|Có| NAMED["Checkpoint override explicit offset\nUse separate replay identity"]
  D -->|Không| E{"Earliest retained offset > required?"}
  E -->|Có| GAP["Retention gap:\nrestore from snapshot/archive"]
  E -->|Không| APP["Check callback exceptions, filtering,\nflow credits and DB backpressure"]
```

### Điều tuyệt đối không làm khi gặp lỗi

Đừng xóa PVC, Erlang data directory, snapshot hoặc stream để chữa offset bị lệch. Không dùng `rabbitmq-streams restart_stream` như công cụ reset checkpoint: đó là tác vụ vận hành có thể ảnh hưởng availability của stream/replicas. Không đổi `RABBITMQ_NODENAME` khi đang tái sử dụng volume có dữ liệu. Không dùng offset tracking ở broker như một cách chứng minh DB đã commit.

## 27. Bộ kiểm thử thực hành: bảng kết quả mong đợi

Thực hiện theo thứ tự trên một **Docker volume sạch dành riêng cho bài**. Nếu volume đã có data/checkpoint từ lần trước, ghi rõ expected output phụ thuộc trạng thái; không xóa dữ liệu khác chỉ để giống bảng mẫu.

| ID | Test | Thao tác | Kỳ vọng |
|---|---|---|---|
| T01 | Plugin active | `rabbitmq-diagnostics listeners` | Stream TCP 5552 hoạt động |
| T02 | Stream exists | `init` | Tạo `history.orders.v1` type stream |
| T03 | Idempotent init | Chạy `init` lần hai | Không xóa/tạo lại data |
| T04 | Seed | `seed` | 12 publish attempts có confirmations |
| T05 | Publisher dedup | Chạy `seed` lần hai | Không tăng 12 unique stored events |
| T06 | Replay full #1 | `replay first 12` | EVT-001..EVT-012 và 4 order states đúng |
| T07 | Replay full #2 | `replay first 12` lần hai | Vẫn nhận cùng events; không destructive |
| T08 | Replay offset | `replay offset:5 5` | Tối đa 5 events bắt đầu từ offset tương ứng |
| T09 | Last semantics | `replay last 5` | Bắt đầu tại last chunk, không đòi chính xác last event |
| T10 | Next semantics | `replay next 4` không publish gì | Chờ rồi timeout 0/4, đúng thiết kế |
| T11 | Live tail | Terminal A `tail 4`, B `append` | Tail nhận EVT-013..EVT-016 (nếu kịp subscribe) |
| T12 | Replay all after append | `replay first 16` | Đủ 16 business events retained |
| T13 | Named consumer | `resume 5` trên lab chưa checkpoint | Nhận 5 events đầu, storeOffset sau process |
| T14 | Resume | `resume 7` sau T13 | Nhận EVT-006..EVT-012 nếu checkpoint persisted |
| T15 | Resume remaining | `resume 4` sau T14 và append | Nhận EVT-013..EVT-016 |
| T16 | Restart broker | Stop/re-run same volume; replay first | Data còn trong retention |
| T17 | Different consumer identity | Dùng reader không tên từ `first` | Đọc lịch sử không ảnh hưởng named checkpoint |
| T18 | Timestamp | `replay time:... 4` | Chọn chunk theo broker time; có thể chứa earlier events |
| T19 | No blind deletion | Không purge/DELETE stream trong tests | Không mất historical events ngoài retention |
| T20 | Negative test | Sai creds, wrong advertised host hoặc plugin disabled trong lab riêng | Báo lỗi tương ứng, không gọi đó là “không có lịch sử” |

### Tiêu chí bắt buộc để đánh dấu PASS

- **Dữ liệu không bị tiêu thụ mất:** T06/T07 lặp lại được 12 eventIds trong cùng retained log.
- **Correct routing/identities:** Seed và append có stable IDs, dedup không lặp business events ngoài ý muốn.
- **Đúng vị trí đọc:** `first/last/next/offset/timestamp` cho kết quả khớp semantics, không đoán offset theo chỉ số sự kiện.
- **Resume có checkpoint:** Named consumer tiếp tục sau last committed/stored offset trong các lượt chạy tiếp.
- **Retention được hiểu đúng:** Người học giải thích được tại sao consumer lag quá hạn không thể đọc lại dữ liệu đã bị xóa.
- **Business correctness:** Full replay có đúng bốn order states, không gọi lại payment/email API.
- **Safety:** Không thao tác trên production, không xóa PVC/stream, không leak credentials.

**Không bắt buộc mọi lệnh đều có chính xác byte-for-byte output như bảng ví dụ**. Raw offsets, chunk boundaries, leader status, log entries và timestamps tùy broker version và trạng thái stream. Chấm **hành vi** và business eventIds thay vì số offset giả định.

## 28. Diễn tập xử lý sự cố có kiểm soát

### Scenario A — Consumer chết sau DB commit nhưng trước checkpoint

**Thiết lập giả định:** một projection worker đã commit EVT-007 vào DB nhưng crash trước `storeOffset`. Khi restart, broker trả lại EVT-007 vì checkpoint còn cũ.

**Bạn cần chứng minh:** unique inbox key ngăn cập nhật business side effect hai lần, checkpoint chỉ tăng sau transaction hoàn tất. Nếu projection dùng external HTTP API, cần idempotency key ngoài DB để chống side effect trùng. Không sửa bằng cách bỏ qua mọi duplicate events một cách mù quáng nếu chúng còn cần reconciliation.

### Scenario B — Producer đã được broker accept nhưng confirm mất

**Thiết lập giả định:** publisher gửi EVT-011, broker persisted, connection ngắt trước confirmation callback. App giữ eventId trong durable outbox và gửi lại với **cùng producer name/publishing ID**.

**Kỳ vọng:** Broker lọc duplicate khi sequence đúng; callback vẫn có thể báo confirmed. Trong trường hợp producer name đổi hoặc IDs không giữ ổn định, broker-side dedup không giúp được, consumer inbox vẫn cần. Không coi callback timeout là chắc chắn chưa lưu.

### Scenario C — Một event sai schema ở giữa lịch sử

**Thiết lập giả định:** event ở offset thứ mười thiếu trường amount. Nếu worker continue và checkpoint offset cao hơn event lỗi, lần resume sẽ bỏ qua event đó.

**Cách xử lý an toàn:**

1. Fail validation và ghi metadata lỗi (không log PII).
2. **Không tăng last committed offset vượt event lỗi** khi projection yêu cầu mọi events đều phải xử lý tuần tự.
3. Dừng partition/worker, thông báo domain owner; sửa producer/schema hoặc quarantine có xác nhận.
4. Nếu policy cho phép skip, ghi quyết định và eventId vào durable quarantine/error stream, **đợi error-stream publish confirm** trước khi commit checkpoint vượt event.
5. Replay lại từ checkpoint trước lỗi và kiểm chứng trạng thái.

Không dùng ACK/NACK kiểu work queue để giả định RabbitMQ sẽ tự DLX một stream message. Error handling nằm ở pipeline ứng dụng.

### Scenario D — Consumer checkpoint ở sau thời điểm retention

**Thiết lập giả định:** source stream giữ 7 ngày, consumer dừng 14 ngày. Lần resume được đưa về earliest retained offset sau checkpoint cũ.

**Kỳ vọng:** Không cố coi replay từ earliest còn lại là full history. Ghi cảnh báo data gap, dùng backup/snapshot/archive nếu có và đối soát business outcomes trước cutover.

### Scenario E — Không thể resolve advertised host

**Triệu chứng:** Client tạo Environment được nhưng việc dựng Producer/Consumer treo hoặc báo hostname `rmq-history-lab` không resolve khi chạy từ host.

**Điều tra:** Docker logs, stream metadata, DNS/port mapping. Sửa `RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS` advertised host phù hợp network lab; không tắt TLS verification hoặc mở public AMQP port để giải quyết thiếu hostname.

### Scenario F — Replay làm chậm producers đang chạy

**Thiết lập test cluster riêng:** replay một lịch sử dài trong khi producer vẫn append. Đo confirm p99, disk IO, CPU/page cache, projection DB pool và consumer credits.

**Kỳ vọng:** Có thể phải rate-limit replay, chạy vào thời gian ít tải, phân bố đọc sang replicas phù hợp. Không giải quyết bằng cách tắt publisher confirms hoặc giảm số members xuống một; điều đó thay đổi durability và data safety.

## 29. Nghiệm thu, checklist vận hành và dọn lab

### 29.1. Biên bản lab điền sau khi học

```text
Lab ID:
Learner / reviewer:
RabbitMQ image exact digest:
Stream client version: 1.13.1 (hoặc phiên bản đã xác nhận)
Java version:
Stream name: history.orders.v1
Data volume: rmq-history-lab-data
Plugin stream listener: 5552 active?
Retention: 7d, 128MB, 16MB segment?
Seed: expected 12, actually confirmed:
Dedup second send: duplicate filtering observed?
Replay first #1 / #2: eventIds match?
Projection final states for ORD-100..103:
Replay offset & last observations:
Tail + append: 4 events observed?
Named consumer checkpoint after 5:
Named consumer second run first eventId:
Docker restart / persistent volume readback:
RabbitMQ alarms/quorum status:
Data gap or unsupported operations encountered:
Safety checks (non-prod, no PII, no destructive commands):
Reviewer decision: PASS / NEEDS FOLLOW-UP
```

### 29.2. Tiêu chí GO/NO-GO nếu đưa ý tưởng vào production

| Gate | GO khi | NO-GO khi |
|---|---|---|
| Data retention | Có sizing theo write rate, RPO, consumer downtime | Retention < thời gian cần rebuild |
| Replication | Stream members phân tán trên failure domains phù hợp | Một node/volume duy nhất chứa toàn bộ lịch sử |
| Schema contract | Có versioning, validation, idempotency keys | Producer đổi message format phá replayer |
| Producer safety | Confirms + named producer IDs hoặc outbox strategy | Publish success dựa vào method return |
| Projection correctness | Atomic DB state+checkpoint, unique eventId | Checkpoint trước DB commit |
| Replay isolation | Có resource budgets, throttle và staging projection | Replayer làm hot broker/DB quá tải |
| Security/privacy | TLS, least privilege, PII retention plan | Replay dữ liệu nhạy cảm cho user không quyền |
| Observability | Metrics log head/earliest/lag, alerts, restore drill | Chỉ thấy stream exists, không biết consumer lag |
| Rollback | Projection V1 giữ tới khi V2 verified | Xóa V1 trước khi V2 rebuild đầy đủ |

### 29.3. Dọn lab theo cách không xóa nhầm

Trước khi xóa, **xác minh Docker context và tên resource**; các lệnh sau chỉ dành riêng cho bài này:

```bash
docker context show
docker ps --filter name=rmq-history-lab
docker volume inspect rmq-history-lab-data

# Dừng container có --rm.
docker stop rmq-history-lab

# DESTRUCTIVE: chỉ xóa nếu chủ động bỏ hoàn toàn event history LAB.
# docker volume rm rmq-history-lab-data
```

**Mặc định hãy giữ volume** để có thể kiểm chứng restart/resume ở lần học khác. Không chạy `docker volume prune`, `docker system prune --volumes`, `rabbitmqctl reset`, `rabbitmq-streams restart_stream` hoặc xóa PVC trên môi trường chung chỉ để dọn lab.

## 30. Câu hỏi tự kiểm tra

1. Vì sao RabbitMQ Streams phù hợp cho một ứng dụng phải đọc lại sự kiện từ đầu?
2. Reading a stream có xóa message như consumer ACK trên work queue không?
3. Stream native Java Client dùng TCP port nào mặc định?
4. Vì sao Docker `advertised_host` cần trỏ tới hostname mà client resolve được?
5. `rabbitmq_stream` khác `rabbitmq_stream_management` ở vai trò nào?
6. `eventId`, `publishingId` và `offset` khác nhau về phạm vi duy nhất ra sao?
7. Tại sao publishing ID của named producer phải tăng nghiêm ngặt?
8. Điều gì xảy ra nếu cùng producer gửi ID 20 rồi ID 13?
9. Broker-side dedup có thay thế consumer business idempotency không?
10. Publish confirm ACK nghĩa gì? Có bảo đảm projection đã commit không?
11. Nếu publisher mất connection trước confirmation, outcome là gì?
12. Vì sao `first()` không nhất thiết luôn có offset 0?
13. `last()` chọn event cuối hay chunk cuối?
14. `next()` có trả lịch sử đã publish trước khi subscribe không?
15. Vì sao `timestamp(...)` có thể nhận message trước timestamp yêu cầu?
16. Broker timestamp có phải eventTime do producer nhập trong payload không?
17. Vì sao các stream offsets không luôn liên tiếp?
18. Có nên đo số messages bằng `latestOffset - earliestOffset` không?
19. Khi một named consumer đã lưu offset, tham số `first()` trong builder có còn được ưu tiên không?
20. `ctx.storeOffset()` nên được gọi trước hay sau DB transaction?
21. Vì sao named consumer checkpoint không bảo đảm exactly-once?
22. Auto tracking và manual tracking khác nhau điều gì?
23. Nếu consumer lưu checkpoint quá thường xuyên, broker chịu overhead gì?
24. Consumer resume từ offset sau retention bị xóa có thể lấy lại dữ liệu cũ không?
25. Một stream giữ 7 ngày có bảo đảm ứng dụng đọc lại toàn bộ 30 ngày lịch sử không?
26. Vì sao hai consumers trên cùng stream có thể đọc cùng event độc lập?
27. Tại sao Map projection trong demo không bền giữa hai lần `resume`?
28. Làm sao lưu projection và checkpoint atomically trong PostgreSQL?
29. Vì sao một eventId cần UNIQUE inbox constraint khi replay?
30. Full rebuild nên thay thế projection đang phục vụ hay tạo V2 bên cạnh?
31. Khi nào cần dùng Super Stream thay vì một stream đơn?
32. Với Super Stream, có một offset toàn cục cho mọi partitions không?
33. Điều gì đảm bảo các events của cùng một order vào cùng partition?
34. Vì sao không nên giả định global chronological order trên nhiều partitions?
35. Replay lớn có thể làm tăng publisher confirm latency bằng những cách nào?
36. Những metrics nào giúp phát hiện consumer checkpoint sắp vượt retention?
37. RabbitMQ Streams native có NACK/DLX kiểu quorum work queue không?
38. Nếu một event sai schema, worker có nên checkpoint qua event đó mà chưa có quyết định không?
39. Vì sao restart một Docker broker còn volume không chứng minh cluster HA?
40. Một triển khai replay lịch sử production nên được coi là hoàn thành khi có những bằng chứng gì?

**Đáp án gợi ý:** (1) append-only và non-destructive reads; (2) không; (3) 5552; (4) client dùng broker metadata để kết nối leader/replicas; (5) stream transport vs stream-specific UI/API; (6) domain ID, named-producer dedup ID, broker log offset; (7) broker giữ highest ID; (8) ID13 có thể bị drop dù chưa từng lưu; (9) không; (10) broker accepted, không phải DB commit; (11) UNKNOWN; (12) retention và offset records; (13) chunk cuối; (14) không; (15) chunk timestamp granularity; (16) không; (17) offset tracking entries/metadata; (18) không; (19) không, stored offset được ưu tiên; (20) sau successful DB commit; (21) DB commit và offset store không atomic; (22) tự lưu theo interval/message count vs application quyết định; (23) thêm tracking entries/write overhead; (24) không; (25) không; (26) đọc không xóa; (27) mỗi process có memory mới; (28) transaction inbox+projection+checkpoint; (29) redelivery/replay có thể trùng; (30) tạo V2 và cutover sau verify; (31) cần sharding throughput/parallelism; (32) không; (33) stable routing theo orderId; (34) partitions có offsets độc lập; (35) tranh disk/IOPS/page cache/network; (36) earliest retained, last committed, oldest age; (37) không, cần error stream/app retry policy; (38) không; (39) không có node/disk failure tolerance; (40) dữ liệu và checkpoints đúng, schema/idempotency/snapshot, retention+HA+privacy, observed catch-up, DR và business reconciliation.

## 31. Ghi nhớ

- **RabbitMQ Streams là append-only, persistent và có khả năng replay**; consumer đọc **không xóa** message. Hãy chọn streams khi cần lịch sử, rebuild projection và audit, không dùng thay work queue một cách máy móc.
- **Dedicated Stream protocol** dùng cổng `5552` và Stream Java Client `com.rabbitmq:stream-client`. Docker/container phải quảng cáo hostname mà client có thể kết nối lại tới leader/replica.
- `first()` đọc từ dữ liệu đầu **còn retained**; `last()` bắt đầu từ **chunk cuối**; `next()` chỉ nhận messages mới; `offset(n)` và `timestamp(t)` là start positions, không phải truy vấn SQL chính xác.
- **Publishing ID khác stream offset khác business eventId**. Named-producer dedup chỉ đúng với publishing IDs tăng nghiêm ngặt và một active publisher trên cùng (name, stream). Consumer vẫn phải idempotent.
- **Named consumer + offset tracking** giúp resume; broker-stored offset có thể ghi đè `first()` trong builder. Replay từ đầu để rebuild nên dùng consumer identity/checkpoint riêng.
- **Offset tracking không bảo đảm exactly-once DB processing**. Để xây projection bền vững, commit inbox + state + external checkpoint **trong cùng transaction**, rồi dùng checkpoint đó để subscribe lại.
- **Retention xóa theo segment**, không chờ consumer đọc hết và không giữ lịch sử mãi mãi. Khi dữ liệu đã mất, chỉ còn snapshot/archive/backfill/DR mới có thể lấp gap.
- **Một Docker broker** kiểm thử API/persistence qua restart, **không kiểm thử HA**. Production cần replication, member placement, monitoring, TLS, backup và capacity plan.
- **Super Streams** chia log thành nhiều partitions để tăng parallelism, nhưng offsets và ordering là **theo partition**, không có global sequential offset.
- Chỉ chấp nhận replay production khi đã chứng minh **events đầy đủ, projection idempotent, retention đủ, lỗi schema không bị bỏ qua, DB catch-up theo SLO và cutover an toàn**.

## Tài liệu tham khảo

- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): append-only semantics, AMQP stream queue, retention, offsets, producer dedup, constraints.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): port 5552, TLS listener/advertised host và protocol settings.
- [RabbitMQ — Tutorial 1: Java Stream Client](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): Docker setup, plugin enable và producer/consumer.
- [RabbitMQ — Tutorial 2: Java Stream Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): first/next/stored offset, name, manual checkpoint.
- [RabbitMQ Stream Java Client — Reference 1.x](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): Environment, Producer, Consumer, offset tracking, deduplication và flow control.
- [RabbitMQ Stream Java Client — API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/): Builder interfaces và return types, OffsetSpecification, consumer context.
- [RabbitMQ — Stream CLI](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8): stream_status, stream connections và broker operations.
- [RabbitMQ — HTTP API](https://www.rabbitmq.com/docs/http-api-reference): stream management endpoints và queue metadata.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): stream retention theo age/bytes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/connection/queue metrics.
- [RabbitMQ — Prometheus](https://www.rabbitmq.com/docs/prometheus): broker observability/alerting, stream metrics trong môi trường phù hợp.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): so sánh work queue majority và stream semantics.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster membership, node identity và metadata.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): phục hồi data, definitions vs message store, DR caveats.
- [RabbitMQ — Java Library Support](https://www.rabbitmq.com/client-libraries/java-versions): Java compatibility/branch lifecycle.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): publisher confirmations và data safety khi reconnect.
