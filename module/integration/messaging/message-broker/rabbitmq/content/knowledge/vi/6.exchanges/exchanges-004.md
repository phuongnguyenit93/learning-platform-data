# Fanout exchange và phát bản sao tới các queue đã liên kết

> **Chương:** Exchange  
> **Chủ đề:** Fanout exchange và phát bản sao tới các queue đã liên kết  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và gửi/nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích fanout exchange trong mô hình AMQP 0-9-1 và tại sao fanout **không xét routing key** để chọn queue.
2. Tạo fanout exchange, khai báo nhiều queue và dùng binding để một publish tới được từng queue.
3. Phân biệt **một bản sao cho mỗi queue** với **mỗi consumer nhận một bản sao**, tránh nhầm lẫn giữa pub/sub và competing consumers.
4. Thực hành gửi một sự kiện bằng RabbitMQ Java Client hoặc Spring AMQP, xác minh payload và số lượng message trên từng queue.
5. Dự đoán hành vi khi chưa có queue được bind, khi queue không có consumer hoặc khi thêm/bớt binding.
6. Thiết kế fanout có kiểm soát về độ bền, publisher confirm, consumer acknowledgement, idempotency, retry/dead-letter và giới hạn tải.

## 2. Fanout exchange là gì?

Trong RabbitMQ, **exchange** nhận message từ publisher và định tuyến tới các queue theo loại exchange cùng cấu hình binding. **Fanout exchange** áp dụng quy tắc rất đơn giản:

> Mỗi lần publisher gửi message vào fanout exchange, RabbitMQ định tuyến **một bản sao của message tới mỗi queue đang được bind hợp lệ với exchange đó**, không dùng routing key để lọc.

Fanout vì thế phù hợp khi **nhiều nhóm chức năng khác nhau cùng phải biết một sự kiện**: cache invalidation, audit log, cập nhật chỉ mục tìm kiếm hoặc phát thông báo tới những dịch vụ độc lập.

Ví dụ, dịch vụ Catalog phát sự kiện `catalog.product.updated` khi thông tin sản phẩm thay đổi. Hai dịch vụ cùng cần sự kiện:

- **Cache Service** xóa dữ liệu cache của sản phẩm.
- **Search Index Service** cập nhật bản ghi chỉ mục tìm kiếm.

Hai dịch vụ có queue riêng. Fanout giúp cùng một lần publish đi đến cả hai queue, sau đó mỗi nhóm xử lý độc lập.

```mermaid
flowchart LR
    P["Catalog Publisher"] -->|"basic.publish(exchange='lab.catalog.broadcast')"| X{"Fanout Exchange\nlab.catalog.broadcast"}
    X -->|"Binding 1"| QA[("lab.fanout.cache.q")]
    X -->|"Binding 2"| QB[("lab.fanout.search.q")]
    QA --> CA["Cache Consumer"]
    QB --> CB["Search Consumer"]
```

**Điểm cốt lõi:** message không được gửi thẳng từ publisher đến từng consumer. Exchange định tuyến đến queue; consumer nhận từ queue. Nếu một consumer tạm ngừng nhưng queue vẫn tồn tại và được cấu hình lưu trữ phù hợp, message có thể tiếp tục chờ trong queue đó.

### 2.1 Fanout so với các loại exchange khác

| Loại exchange | Điều kiện định tuyến | Phù hợp với |
|---|---|---|
| `direct` | Routing key phải **khớp chính xác** binding key. | Gửi tác vụ hoặc sự kiện đến nhóm queue có khóa cụ thể. |
| `topic` | Routing key khớp mẫu binding key với `*` và `#`. | Chọn một nhóm loại sự kiện theo chủ đề. |
| **`fanout`** | **Bỏ qua routing key**; định tuyến tới mọi queue đã bind. | Broadcast một sự kiện cho các nhóm subscriber độc lập. |
| `headers` | Kiểm tra message headers theo binding arguments. | Routing theo metadata nhiều thuộc tính. |

Fanout **không hiểu cú pháp** `orders.*` hay `orders.#`: đó là wildcard của **topic exchange**. Đưa chuỗi `orders.*` vào binding của fanout không tạo bộ lọc. Nếu chỉ một số queue cần sự kiện về đơn hàng nhưng không cần sự kiện khác, nên cân nhắc **topic exchange** thay vì broadcast mọi sự kiện tới tất cả queue.

### 2.2 Publish, binding, queue và consumer giữ vai trò gì?

| Khái niệm | Vai trò trong fanout |
|---|---|
| **Publisher** | Gửi một message tới exchange; không phải gọi publish riêng cho từng queue. |
| **Fanout exchange** | Đọc các binding và định tuyến đến tất cả queue đích. |
| **Binding** | Tạo đường nối giữa exchange với queue. Binding key có thể truyền chuỗi rỗng vì fanout không xét key. |
| **Queue** | Giữ bản sao của message được định tuyến cho nhóm xử lý tương ứng. |
| **Consumer** | Nhận và xử lý các delivery từ một queue. Nhiều consumer cùng một queue thường chia nhau công việc. |
| **Routing key** | Publisher vẫn có thể truyền một string trong `basic.publish`, nhưng fanout bỏ qua giá trị đó khi định tuyến. |

**Exchange không phải queue.** Fanout exchange tự nó không phải nơi tích lũy message chờ consumer; backlog thuộc về các queue đã được định tuyến đến.

## 3. Chính xác thì “phát bản sao” nghĩa là gì?

Giả sử ba queue sau cùng được bind tới `broadcast.events`:

```text
Publisher
  │ publish: message M, routingKey="anything"
  ▼
Fanout exchange: broadcast.events
  ├── queue A  ← bản sao M dành cho A
  ├── queue B  ← bản sao M dành cho B
  └── queue C  ← bản sao M dành cho C
```

Publisher chỉ gửi **một lần**. RabbitMQ định tuyến đến **ba queue**. Mỗi queue nhận một message độc lập ở mức hàng đợi, vì vậy:

- Consumer của queue A ACK message **không xóa** message trong queue B hoặc C.
- Nếu queue B xử lý chậm, số message chờ của B có thể tăng dù A và C đã tiêu thụ xong.
- Retry/dead-letter của một queue được quyết định bởi cơ chế và chính sách áp cho queue đó, không tự điều khiển các queue còn lại.
- Mỗi queue có thể có nhiều consumer để chia tải. **Không phải mỗi consumer trong cùng queue đều được nhận cùng message.**

### 3.1 Hai consumer trên cùng queue có cùng nhận một message không?

**Không, trong kiểu competing consumers thông thường.** Ví dụ:

```mermaid
flowchart LR
    P["Publisher"] --> X{"Fanout"}
    X --> QA[("audit.q")]
    X --> QB[("cache.q")]
    QA -->|"Mỗi delivery tới một consumer"| A1["Audit Worker 1"]
    QA -.->|"Các delivery khác"| A2["Audit Worker 2"]
    QB --> C["Cache Worker"]
```

Nếu có 2 worker cùng subscribe `audit.q`, RabbitMQ phân phối message giữa các worker theo khả năng nhận và giới hạn prefetch; **một bản sao cho queue Audit** được giao cho một worker ở một thời điểm. Khi worker thất bại trước ACK, message có thể được giao lại, đôi khi cho worker còn lại. Đây là **redelivery**, không phải fanout tạo thêm bản sao cho mỗi worker.

Nếu **Audit** và **Cache** đều cần *mọi* sự kiện, hãy tạo **hai queue**, mỗi nhóm một queue. Sau đó, nếu Audit cần mở rộng xử lý, có thể tăng số worker trên chính `audit.q`.

### 3.2 Một queue bind nhiều lần có nhận nhiều bản sao không?

Thông thường **một lần publish tạo tối đa một bản sao cho mỗi queue đích**, ngay cả khi có nhiều binding cùng dẫn đến queue đó. Fanout bỏ qua binding key; việc đăng ký hai binding trùng hoặc khác key **không** biến một queue thành hai subscription độc lập.

Muốn mỗi nhóm xử lý nhận một bản sao riêng: **tạo queue riêng cho từng nhóm**, không nhân số binding của cùng queue.

### 3.3 Khi nào queue nhận được message?

RabbitMQ áp dụng topology **tại thời điểm publish**:

- Queue đã tồn tại và đã bind → được xem xét làm đích định tuyến.
- Queue đã tồn tại nhưng chưa bind → không nhận message của lần publish đó.
- Queue được tạo/bind **sau** khi message đã được publish → không được fanout “phát lại lịch sử”.
- Không có queue nào được bind và không có cơ chế định tuyến thay thế → message không được giữ trong fanout exchange để chờ queue xuất hiện sau này.

Fanout không phải event log có khả năng tự replay. Nếu cần lịch sử hoặc replay cho subscriber tham gia muộn, phải thiết kế thêm lưu trữ/stream/replay phù hợp.

## 4. Thiết kế topology thực tế

Để thực hành, dùng topology riêng:

| Tài nguyên | Tên | Thuộc tính demo | Ý nghĩa |
|---|---|---|---|
| Exchange | `lab.catalog.broadcast` | `fanout`, `durable=true` | Đầu vào của mọi event sản phẩm. |
| Queue 1 | `lab.fanout.cache.q` | `durable=true`, non-exclusive | Nhận bản sao dành cho Cache Service. |
| Queue 2 | `lab.fanout.search.q` | `durable=true`, non-exclusive | Nhận bản sao dành cho Search Index Service. |
| Binding 1 | Exchange → Cache queue | Binding key `""` | Liên kết queue cache. |
| Binding 2 | Exchange → Search queue | Binding key `""` | Liên kết queue search. |

Payload minh họa:

```json
{
  "eventId": "a835a49e-a067-4e89-aef9-41ae7872b274",
  "eventType": "catalog.product.updated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "productId": "sku-1001"
}
```

**Tách message contract và routing:** RabbitMQ fanout không đọc trường `eventType` trong JSON để lọc; nó định tuyến theo exchange type và binding. Nội dung JSON là hợp đồng nghiệp vụ để consumer hiểu cách xử lý.

**Bảo vệ tính ổn định:** để queue và exchange tồn tại qua broker restart, khai báo `durable=true`; gửi message persistent (`deliveryMode=2`) và sử dụng publisher confirms để kiểm tra broker đã chấp nhận publish. Đây là những thành phần quan trọng của độ tin cậy, nhưng không mặc nhiên biến một classic queue đơn lẻ thành queue được nhân bản giữa các node.

### 4.1 Trình tự khai báo topology

```mermaid
sequenceDiagram
    participant A as Lab Setup
    participant R as RabbitMQ
    participant P as Publisher
    A->>R: exchange.declare(fanout, durable=true)
    A->>R: queue.declare(cache.q, durable=true)
    A->>R: queue.declare(search.q, durable=true)
    A->>R: queue.bind(cache.q, exchange, "")
    A->>R: queue.bind(search.q, exchange, "")
    P->>R: basic.publish(exchange, "", M)
    Note over R: Định tuyến M đến hai queue
```

Để kiểm chứng việc phát bản sao, tạo cả hai queue và binding **trước khi publish**. Nếu ứng dụng tự khai báo topology, thuộc tính khai báo phải tương thích với tài nguyên đã tồn tại; thay đổi type của exchange cùng tên hoặc thuộc tính queue không tương đương có thể gây `PRECONDITION_FAILED` và đóng channel.

## 5. Thực hành nhanh bằng Management UI

Điều kiện: RabbitMQ đang chạy, Management Plugin đã bật, và bạn có tài khoản với quyền tạo exchange/queue/binding trong vhost lab. Mặc định UI có thể truy cập ở `http://127.0.0.1:15672`. Các tên nút có thể thay đổi đôi chút theo phiên bản UI.

### Bước 1 — Tạo fanout exchange

1. Vào **Exchanges** → **Add a new exchange**.
2. Chọn vhost (ví dụ `/`).
3. Đặt tên `lab.catalog.broadcast`; chọn **Type: fanout**.
4. Đặt **Durable: true**, **Auto delete: false**.
5. Tạo exchange và mở trang chi tiết để xác nhận đúng loại `fanout`.

Đừng dùng default exchange `""` cho bài này: default exchange là `direct` và có quy tắc routing khác.

### Bước 2 — Tạo hai queue riêng

Trong **Queues and Streams** (hoặc **Queues**), tạo:

- `lab.fanout.cache.q`
- `lab.fanout.search.q`

Đặt cùng vhost với exchange, chọn classic queue cho lab đơn giản, durable, không auto-delete. Nếu queue cùng tên đã có dữ liệu từ buổi lab trước, **không purge hoặc xóa tự động**; dùng tên lab mới và thay đồng bộ các bước.

### Bước 3 — Bind từng queue vào fanout exchange

Từ trang chi tiết exchange, tìm mục **Bindings** → **Add binding** (hoặc thao tác bind từ trang queue):

- **To queue:** `lab.fanout.cache.q`, routing/binding key để rỗng.
- **To queue:** `lab.fanout.search.q`, routing/binding key để rỗng.

Kiểm tra danh sách binding có **hai queue đích khác nhau**.

### Bước 4 — Publish đúng một message

Tại trang exchange, mục **Publish message**:

| Trường | Giá trị |
|---|---|
| Exchange | `lab.catalog.broadcast` |
| Routing key | Rỗng hoặc chuỗi bất kỳ (fanout bỏ qua) |
| Payload | JSON `catalog.product.updated` ở mục 4 |
| Content type | `application/json` nếu UI cho phép thiết lập properties |
| Delivery mode | Persistent nếu có tùy chọn |
| Số lần nhấn Publish | **1** |

Đảm bảo chưa có consumer nào chạy trên hai queue. Sau khi publish và chờ số liệu cập nhật, kỳ vọng:

| Queue | Ready | Unacked | Total |
|---|---:|---:|---:|
| `lab.fanout.cache.q` | 1 | 0 | 1 |
| `lab.fanout.search.q` | 1 | 0 | 1 |

Tổng hai queue là **2 message đang chờ** từ **1 lần publish**. Đây là hai bản sao ở hai queue; exchange không cần gửi một message khác tới mỗi queue.

### Bước 5 — Lấy message trên từng queue

Trong trang chi tiết `lab.fanout.cache.q`, dùng **Get messages** lấy một message với chế độ **ACK**. Quan sát payload và trạng thái cache queue giảm về `0`, trong khi search queue vẫn còn `Ready=1`.

Tiếp tục lấy message từ `lab.fanout.search.q` rồi ACK. Cả hai queue về `0` (nếu không có message khác).

**Kết luận thực nghiệm:** ACK ở queue Cache không ảnh hưởng dữ liệu đang chờ trong queue Search.

> Management UI phù hợp cho lab và chẩn đoán. Để tiêu thụ liên tục trong hệ thống thật, dùng RabbitMQ Java Client `basicConsume` hoặc Spring AMQP `@RabbitListener` thay vì dùng nút Get messages hay polling HTTP API.

## 6. Ví dụ Java Client: publish một lần, hai queue nhận bản sao

Sử dụng RabbitMQ Java Client (`com.rabbitmq:amqp-client`) với Java 17+. Ví dụ dưới đây chạy bằng Maven ở môi trường lab và mặc định kết nối `127.0.0.1:5672`, vhost `/`.

### 6.1 Dự án Maven tối thiểu

Tạo dự án Maven với hai lớp Java ở `src/main/java/demo/FanoutPublisher.java` và `src/main/java/demo/FanoutConsumer.java`. Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-fanout-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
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

Ví dụ dùng phiên bản 5.x của RabbitMQ Java Client và biên dịch bằng JDK 17; Maven 3.9+ là lựa chọn thích hợp. Khi đưa vào dự án thực tế, dùng version dependency/plugin được quản lý tập trung và kiểm tra tương thích với broker.

### 6.2 Publisher: khai báo topology rồi phát một sự kiện

Lưu thành `src/main/java/demo/FanoutPublisher.java`:

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class FanoutPublisher {
    private static final String EXCHANGE = "lab.catalog.broadcast";
    private static final String CACHE_QUEUE = "lab.fanout.cache.q";
    private static final String SEARCH_QUEUE = "lab.fanout.search.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Cấu hình giống nhau ở mọi lần khai báo tài nguyên.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.FANOUT, true);

            channel.queueDeclare(CACHE_QUEUE, true, false, false, null);
            channel.queueDeclare(SEARCH_QUEUE, true, false, false, null);

            // Fanout không kiểm tra binding key.
            channel.queueBind(CACHE_QUEUE, EXCHANGE, "");
            channel.queueBind(SEARCH_QUEUE, EXCHANGE, "");

            String eventId = UUID.randomUUID().toString();
            String json = """
                    {
                      "eventId": "%s",
                      "eventType": "catalog.product.updated",
                      "schemaVersion": 1,
                      "occurredAt": "%s",
                      "productId": "sku-1001"
                    }
                    """.formatted(eventId, Instant.now());

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // persistent message
                            .messageId(eventId)
                            .type("catalog.product.updated")
                            .build();

            // Confirm cho biết broker xử lý publish; return báo unroutable.
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unroutable: "
                        + message.getReplyText());
            });

            channel.basicPublish(
                    EXCHANGE,
                    "",      // Fanout bỏ qua routing key.
                    true,    // mandatory: return nếu không định tuyến được.
                    properties,
                    json.getBytes(StandardCharsets.UTF_8)
            );

            channel.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publish confirmed but no destination queue accepted it");
            }

            System.out.println("Published one eventId=" + eventId);
            System.out.println("Exchange=" + EXCHANGE);
            System.out.println("Bound queues: "
                    + CACHE_QUEUE + ", " + SEARCH_QUEUE);
        }
    }
}
```

**Cách chạy:** cấu hình `RABBITMQ_HOST`, `RABBITMQ_USER`, `RABBITMQ_PASS` nếu không dùng broker mặc định ở loopback. Với Maven có `exec-maven-plugin`, chạy:

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutPublisher
```

PowerShell có thể đặt tham số Maven trong dấu nháy kép:

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutPublisher"
```

Nếu dùng image Docker lab có user riêng, sử dụng chính user/password đó. Đừng dùng `guest/guest` trên kết nối từ xa; tài khoản `guest` thường bị giới hạn ở loopback. Dùng secrets/TLS phù hợp khi triển khai thật.

**Tại sao cấu hình topology trước khi publish?** Hai queue phải đã bind để lần publish hiện tại tạo bản sao trong cả hai queue. Trong hệ thống production, phần tạo topology thường được quản lý tập trung, còn publisher chỉ cần biết exchange và contract.

**Tại sao dùng `mandatory=true` và publisher confirms?** Nếu không còn queue nào được bind (và không có alternate exchange), RabbitMQ có thể trả message qua `basic.return`. Publisher confirm ACK vẫn có thể được gửi sau khi xử lý publish không định tuyến; vì vậy cần theo dõi **cả return lẫn confirm**. Callback minh họa phù hợp một lần publish tuần tự; publisher tốc độ cao nên quản lý kết quả theo sequence number và cơ chế correlation, thay vì dựa trên một biến chung.

### 6.3 Consumer: mỗi nhóm xử lý đọc một queue riêng

Lưu thành `src/main/java/demo/FanoutConsumer.java`:

```java
package demo;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class FanoutConsumer {
    private static final String CACHE_QUEUE = "lab.fanout.cache.q";
    private static final String SEARCH_QUEUE = "lab.fanout.search.q";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!CACHE_QUEUE.equals(args[0])
                && !SEARCH_QUEUE.equals(args[0]))) {
            System.err.println(
                    "Usage: FanoutConsumer lab.fanout.cache.q"
                            + " | lab.fanout.search.q");
            return;
        }

        String queue = args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Tránh để quá nhiều delivery chưa ACK ở một consumer.
            channel.basicQos(10);

            channel.basicConsume(
                    queue,
                    false, // manual ACK
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String body = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        try {
                            // Demo: in JSON. Production: validate schema,
                            // idempotency theo eventId và commit nghiệp vụ.
                            System.out.println(
                                    "[" + queue + "] Received: " + body);
                            channel.basicAck(tag, false);
                        } catch (Exception processingError) {
                            System.err.println(processingError.getMessage());
                            // Không requeue vô hạn message lỗi.
                            // Nếu không có DLX, reject này có thể loại bỏ message.
                            channel.basicNack(tag, false, false);
                        }
                    },
                    consumerTag -> System.out.println(
                            "[" + queue + "] Consumer cancelled: "
                                    + consumerTag)
            );

            System.out.println("Consuming " + queue
                    + ". Press Enter to stop.");
            System.in.read();
        }
    }
}
```

Mở hai terminal để chạy consumer:

**Terminal Cache:**

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutConsumer -Dexec.args=lab.fanout.cache.q
```

**Terminal Search:**

```bash
mvn compile exec:java -Dexec.mainClass=demo.FanoutConsumer -Dexec.args=lab.fanout.search.q
```

Với PowerShell:

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutConsumer" "-Dexec.args=lab.fanout.cache.q"
```

```powershell
mvn compile exec:java "-Dexec.mainClass=demo.FanoutConsumer" "-Dexec.args=lab.fanout.search.q"
```

Bây giờ publish thêm **một** sự kiện bằng `FanoutPublisher`. Cả terminal Cache và Search đều nhận JSON có **cùng `eventId`** cho lần publish đó. Hai consumer ACK trên hai queue khác nhau; ACK của một bên không xóa bản sao bên kia.

**Lưu ý:** lệnh `FanoutPublisher` có tạo `eventId` mới ở mỗi lần chạy, nên hai lần chạy riêng biệt tạo **hai sự kiện** khác nhau. Để minh họa một publish đến hai queue, đối chiếu cùng `eventId` xuất hiện ở hai terminal sau **một lần chạy** publisher.

## 7. Kiểm chứng queue bằng CLI và HTTP API

Management UI thường hiển thị các trường **Ready**, **Unacked**, **Total**. Khi không có consumer và chỉ publish một lần vào hai queue trống, mỗi queue phải có `Ready=1`. Nếu đang có consumer, message có thể chuyển rất nhanh từ Ready → Unacked → ACK nên tổng có thể về `0` trước khi UI cập nhật.

### 7.1 CLI trên broker

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Nếu chạy RabbitMQ trong container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Ví dụ khi hai queue đều có một message và chưa có consumer:

```text
name                   messages_ready  messages_unacknowledged  messages  consumers
lab.fanout.cache.q     1               0                        1         0
lab.fanout.search.q    1               0                        1         0
```

Nếu một consumer Cache đã nhận message với manual acknowledgement nhưng chưa ACK, có thể thấy Cache `Ready=0, Unacked=1` còn Search `Ready=1, Unacked=0`. Điều này chứng minh hai queue có trạng thái delivery độc lập.

### 7.2 HTTP API

Với Management Plugin và tài khoản có quyền đọc trong vhost `/`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.fanout.cache.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.fanout.search.q"
```

`%2F` là mã hóa URL của vhost `/`. Thay `lab-admin` bằng tài khoản đã tạo cho lab. Những trường quan tâm trong JSON phản hồi là `messages_ready`, `messages_unacknowledged` và `messages`; đây là số lượng message của **từng queue**, không phải của exchange.

**Không lẫn số lượng tồn đọng và tốc độ:** publish rate hay delivery rate có thể hiện `0/s` sau khi message được gửi một lúc, trong khi `messages_ready=1` vẫn đúng nếu chưa có consumer.

## 8. Những tình huống thay đổi topology

### 8.1 Có một queue chưa bind

Giả sử Cache queue đã bind nhưng Search queue chưa bind, rồi publisher gửi sự kiện M:

| Queue | Có binding trước publish? | Nhận M? |
|---|---|---|
| Cache queue | Có | Có |
| Search queue | Không | Không |

Bind Search sau khi publish sẽ chỉ ảnh hưởng **những publish tiếp theo**. Fanout không lưu lại M để tự đẩy vào Search sau đó.

### 8.2 Có ba queue và một queue không có consumer

Nếu queue A, B, C đã bind, exchange vẫn gửi bản sao đến cả ba queue. Queue C không có consumer không khiến RabbitMQ bỏ qua C. Nếu C là durable queue và message được đánh dấu persistent, bản sao có thể chờ để được xử lý sau theo cơ chế lưu trữ và chính sách queue.

Đừng nhầm “service offline” với “queue bị xóa”: queue tồn tại giúp lưu backlog; queue không tồn tại/không bind thì không có nơi chứa bản sao đó.

### 8.3 Xóa binding trước lần publish kế tiếp

Nếu bỏ binding từ exchange tới Search queue, những publish **sau** thao tác unbind không còn được định tuyến vào Search. Các message đã nằm sẵn trong Search trước khi unbind **không bị xóa** chỉ vì binding bị bỏ. Việc xóa queue hay purge là thao tác khác và có tác động tới dữ liệu.

### 8.4 Exchange không có queue đích

Không có binding phù hợp, không có alternate exchange:

- Khi `mandatory=false`, message có thể bị broker loại bỏ như một publish không định tuyến được.
- Khi `mandatory=true`, broker trả message bằng `basic.return` để publisher biết không có queue nhận.
- Publisher có thể vẫn nhận **confirm ACK** cho lần publish không định tuyến được; confirm nói broker xử lý lần publish, không nói consumer đã nhận.

RabbitMQ hỗ trợ **alternate exchange** để định tuyến tiếp message không có queue phù hợp, khi đã cấu hình. Với alternate exchange, kết quả return còn phụ thuộc việc có đích định tuyến cuối cùng hay không.

### 8.5 Nhiều bản sao và nhiều lần gửi

| Tình huống | Kết quả bình thường |
|---|---|
| Một publish, hai queue khác nhau cùng bind | Hai queue nhận mỗi queue một bản sao. |
| Hai publish giống payload và cùng `eventId`, hai queue bind | Mỗi queue có thể nhận **hai delivery**; fanout không tự deduplicate các lần publish riêng biệt. |
| Một publish, hai binding cùng dẫn đến **một queue** | Queue không vì vậy nhận hai bản sao độc lập của một publish. |
| Một publish, hai consumer cùng subscribe **một queue** | Thường chỉ một consumer nhận delivery; có thể redeliver nếu chưa ACK rồi gặp lỗi. |
| Một publish khi queue chưa bind, sau đó mới bind | Queue không được phát lại message trước thời điểm bind. |

## 9. Spring AMQP: tạo fanout exchange và binding

Trong ứng dụng Spring Boot dùng `spring-boot-starter-amqp`, có thể khai báo topology bằng bean và gửi JSON đến fanout exchange với `RabbitTemplate`.

### 9.1 Bean cấu hình topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FanoutTopologyConfig {

    @Bean
    public FanoutExchange catalogBroadcastExchange() {
        return new FanoutExchange("lab.catalog.broadcast", true, false);
    }

    @Bean("cacheQueue")
    public Queue cacheQueue() {
        return QueueBuilder.durable("lab.fanout.cache.q").build();
    }

    @Bean("searchQueue")
    public Queue searchQueue() {
        return QueueBuilder.durable("lab.fanout.search.q").build();
    }

    @Bean
    public Binding cacheBinding(
            @Qualifier("cacheQueue") Queue queue,
            FanoutExchange catalogBroadcastExchange) {
        return BindingBuilder.bind(queue).to(catalogBroadcastExchange);
    }

    @Bean
    public Binding searchBinding(
            @Qualifier("searchQueue") Queue queue,
            FanoutExchange catalogBroadcastExchange) {
        return BindingBuilder.bind(queue).to(catalogBroadcastExchange);
    }
}
```

Một `RabbitAdmin` được cấu hình phù hợp có thể khai báo các bean topology khi ứng dụng kết nối broker. Trong hệ thống nhiều service, hãy xác định **ai sở hữu việc khai báo topology**; tránh để mỗi service tự đổi cấu hình cùng một exchange/queue một cách không nhất quán.

### 9.2 Publisher gửi JSON

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// rabbitTemplate là bean do Spring quản lý.
String json = """
        {"eventId":"evt-3001","eventType":"catalog.product.updated",
         "schemaVersion":1,"productId":"sku-1001"}
        """;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setDeliveryMode(
        org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
props.setMessageId("evt-3001");

rabbitTemplate.send(
        "lab.catalog.broadcast",
        "", // Fanout bỏ qua routing key.
        new Message(json.getBytes(StandardCharsets.UTF_8), props)
);
```

Đoạn mã minh họa phần thân phương thức trong bean Spring. Ở ứng dụng thật, sinh `eventId` theo sự kiện, validate JSON contract, cấu hình publisher confirm và returns theo yêu cầu. Không mặc định `RabbitTemplate.send` trả về thành công nghĩa consumer đã xử lý.

### 9.3 Hai listener độc lập

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class CatalogSubscribers {

    @RabbitListener(queues = "lab.fanout.cache.q")
    public void invalidateCache(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("[CACHE] " + json);
        // Parse/validate event, invalidate cache, idempotency nếu cần.
    }

    @RabbitListener(queues = "lab.fanout.search.q")
    public void updateSearchIndex(Message message) {
        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("[SEARCH] " + json);
        // Parse/validate event và cập nhật chỉ mục tìm kiếm.
    }
}
```

Spring listener container quản lý delivery/ack theo `acknowledge-mode` và error handler đã cấu hình. Mặc định kiểu `AUTO` thường ACK khi callback hoàn tất thành công; nếu callback lỗi, hành vi requeue/reject phụ thuộc container/retry/error handler. Trong production cần tránh ACK trước khi nghiệp vụ thực sự thành công và kiểm soát poison message.

**Hai listener cùng ứng dụng demo** vẫn có thể chứng minh hai queue nhận cùng một event. Trong kiến trúc microservices, Cache và Search thường là **hai ứng dụng riêng** với queue riêng; mỗi ứng dụng tự quản lý vòng đời và giới hạn tải.

## 10. Độ tin cậy, trùng lặp và vận hành fanout

Fanout rất tiện cho broadcast, nhưng một lần publish có thể khiến dữ liệu được lưu và xử lý ở **nhiều queue**. Thiết kế phải xét tổng số bản sao, thời gian giữ message và hiệu ứng khi một consumer chậm.

### 10.1 Durable exchange, durable queue và persistent message

- **Durable exchange:** định nghĩa exchange sống qua broker restart; exchange không phải chỗ lưu backlog.
- **Durable queue:** tên/định nghĩa queue sống qua restart theo cơ chế queue tương ứng.
- **Persistent message:** yêu cầu broker lưu message theo semantics của queue/transport.
- **Publisher confirm:** publisher biết broker đã chấp nhận trách nhiệm publish; không bảo đảm một consumer cụ thể đã xử lý xong.
- **Consumer manual acknowledgement:** mỗi nhóm consumer ACK bản sao của **queue mình**, thường sau khi commit nghiệp vụ.

Ngay cả khi cấu hình đủ các cơ chế trên, các lỗi mạng có thể khiến publisher không biết publish đã tới broker hay chưa; retry có thể gửi **trùng sự kiện**. Consumer nên xử lý idempotent theo `eventId`. Nếu sự kiện nghiệp vụ phải tồn tại cùng transaction DB của publisher, cân nhắc transactional outbox.

### 10.2 Một queue lỗi không làm queue khác tự rollback

Khi Cache đã ACK nhưng Search xử lý thất bại:

- Bản sao Cache đã được xử lý và rời khỏi Cache queue.
- Bản sao Search vẫn thuộc vòng xử lý của Search queue: có thể retry, requeue hoặc đi DLX theo cấu hình của Search.
- RabbitMQ không tự “undo” thao tác cache hay bắt buộc cả hai consumer phải thành công mới coi publish hợp lệ.

Nếu nghiệp vụ đòi hỏi tính nhất quán chặt giữa hai dịch vụ, cần thiết kế cơ chế điều phối, đối soát hoặc saga thích hợp; fanout chỉ là cơ chế phân phối message.

### 10.3 Retry và dead-letter theo từng queue

Với manual ack, consumer có thể `basicNack(deliveryTag, false, false)` để từ chối message không requeue. Nếu queue có DLX phù hợp, bản sao lỗi được dead-letter; nếu không, message có thể bị loại bỏ.

Các nguyên tắc:

1. Phân biệt lỗi tạm thời (cần retry có backoff) với lỗi vĩnh viễn (schema sai, loại event không hỗ trợ).
2. Đặt giới hạn số lần thử và quan sát DLQ; đừng tạo vòng requeue ngay vô hạn.
3. Dùng **chính sách retry/DLX của từng queue**; không giả định tất cả nhóm subscriber có cùng SLA hay cùng thời gian xử lý.
4. Xử lý **redelivery** có idempotency, vì message có thể giao lại khi connection/channel bị đóng trước ACK.

### 10.4 Quorum queue và cluster

Fanout có thể định tuyến tới classic queue hoặc quorum queue nếu topology được cấu hình hợp lệ. Quorum queue dùng cơ chế replication theo Raft để tăng khả năng chịu lỗi node, thường có chi phí lưu trữ/độ trễ khác với classic queue.

**Không suy luận:** cluster có ba node hoặc exchange durable không tự biến mọi queue thành replicated queue. Độ bền và HA phải xét **từng queue**, topology thực tế, số replica, quorum và tình trạng node. Một queue ở trạng thái không thể phục vụ có thể ảnh hưởng publish confirm hoặc luồng xử lý, tùy loại queue và điều kiện lỗi.

### 10.5 Chi phí nhân bản và giới hạn tải

Nếu một fanout exchange có \(N\) queue đích, một publish có thể tạo \(N\) bản sao được queue giữ và tiêu thụ. Với \(R\) message/s và payload trung bình \(S\) bytes, lưu lượng payload đi vào các queue có thể tăng gần theo \(R \times N \times S\), chưa tính metadata, replication, network và overhead nội bộ.

Ví dụ với 100 message/s, 20 queue và payload 10 KiB, lượng dữ liệu payload tới các queue xấp xỉ **20.000 KiB/s** trước overhead và replication. Đây là ước lượng mức độ khuếch đại để thiết kế capacity, không phải số byte mạng/đĩa chính xác trong một phiên bản RabbitMQ cụ thể.

Giải pháp:

- Chỉ bind queue của những nhóm **thực sự** cần toàn bộ sự kiện.
- Nếu cần lọc theo loại sự kiện, dùng topic/direct exchange hoặc thiết kế exchange phân tầng.
- Giới hạn prefetch và concurrency cho consumer; theo dõi `messages_ready`, `messages_unacknowledged`, consumer count và processing latency từng queue.
- Đặt policy về queue length, TTL, dead-letter và retention theo nhu cầu; hiểu rõ tác động loại bỏ/dead-letter khi vượt giới hạn.
- Quan sát memory/disk alarms, publisher blocked notifications và tốc độ confirm khi hệ thống tăng tải.

### 10.6 Bảo mật

Publisher cần quyền `write` trên exchange; thành phần tạo binding/topology cần quyền phù hợp với exchange/queue; consumer cần quyền `read` đối với queue trong vhost. Cấp quyền tối thiểu theo dịch vụ, sử dụng TLS khi kết nối từ xa và tránh cho mọi dịch vụ quyền tạo/xóa exchange hay queue của toàn hệ thống.

Fanout làm dữ liệu đến **mọi queue đã bind**. Vì thế trước khi broadcast payload có thông tin nhạy cảm, phải xác định chính xác nhóm nhận, chính sách phân quyền, DLQ/log/retention và nguyên tắc tối thiểu hóa dữ liệu.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể gặp | Cách kiểm tra và xử lý |
|---|---|---|
| Publish thành công nhưng chỉ một queue nhận được | Queue khác chưa bind, sai vhost, binding tạo sau khi publish hoặc consumer đã xử lý quá nhanh. | Kiểm tra exchange/queue/binding cùng vhost, Ready/Unacked/Total và consumer activity. |
| Đặt routing key khác mà số queue nhận không đổi | Đây là hành vi **đúng** của fanout. | Nếu cần lọc routing key, chuyển sang direct/topic exchange và thiết kế binding thích hợp. |
| Hai consumer cùng một queue không cùng thấy một event | Competing consumers chia delivery của queue. | Tạo queue riêng nếu cả hai nhóm phải nhận đủ mọi event. |
| Fanout có 2 binding tới cùng một queue nhưng queue chỉ có 1 message | Binding không tạo hai bản sao độc lập cho một queue đích. | Dùng queue khác nhau khi cần các subscription độc lập. |
| Queue B không có consumer nên Ready tăng | Queue vẫn nhận bản sao, nhưng chưa có ai tiêu thụ. | Kiểm tra consumer B, health, tốc độ xử lý và TTL/retention. |
| Queue A đã về 0, Queue B còn message | ACK ở từng queue độc lập. | Theo dõi SLA và lỗi nghiệp vụ của mỗi nhóm subscriber. |
| Không có queue nào được bind, confirm ACK nhưng không thấy message | Publish có thể đã được broker xử lý nhưng unroutable. | Bật `mandatory=true` và callback `basic.return`; kiểm tra alternate exchange nếu có. |
| Khai báo `fanout` cho exchange cũ vốn là `topic` bị lỗi | Exchange cùng tên khác type/thuộc tính → channel-level precondition failure. | Đổi tên hoặc migrate topology có chủ đích; không retry trên channel đã đóng. |
| Sau lỗi mạng thấy xử lý sự kiện hai lần | Publish được retry hoặc consumer nhận redelivery trước ACK. | Idempotency theo eventId; quản lý confirm, retry và transaction. |
| Broadcast làm broker tăng RAM/disk nhanh | Nhiều queue được bind, một hoặc nhiều consumer chậm, retention quá dài. | Đo backlog từng queue, giảm binding không cần, quản lý prefetch/limits/DLX. |
| Consumer nhận JSON nhưng không hiểu message | Fanout không lọc eventType hoặc schemaVersion. | Chỉ dùng fanout cho luồng mà mọi subscriber hiểu; validate schema hoặc tách loại sự kiện. |

## 12. Bài tập áp dụng và nghiệm thu

### Bài tập A — Chứng minh mỗi queue nhận một bản sao

1. Tạo exchange `lab.catalog.broadcast` kiểu fanout, queue Cache và Search theo mục 4.
2. Đảm bảo hai queue trống và không có consumer nào đang nhận.
3. Publish một JSON có `eventId` duy nhất.
4. Chụp số liệu `Ready=1` ở từng queue.
5. ACK message của Cache; xác minh Search vẫn còn bản sao với cùng `eventId`.
6. ACK message của Search; đối chiếu cả hai queue đã về `0`.

**Kết quả đạt:** một publish, hai queue độc lập chứa cùng event; ACK của một queue không xóa bản sao của queue kia.

### Bài tập B — Kiểm tra fanout bỏ qua routing key

1. Tạo topology như bài A.
2. Publish ba message có `eventId` khác nhau, routing key lần lượt là `""`, `catalog.updated` và `completely.unrelated`.
3. Không chạy consumer trong lúc publish.
4. Quan sát **mỗi queue có thêm ba message** so với trước khi thử (trừ khi TTL/limit có tác động).

Giải thích vì sao `catalog.updated` không được ưu tiên và `completely.unrelated` cũng vẫn được định tuyến. Nếu muốn phân biệt theo key, cần exchange type nào?

### Bài tập C — Hai worker cạnh tranh trên một queue

1. Chạy hai instance `FanoutConsumer` cùng nhận `lab.fanout.cache.q`.
2. Chạy một instance nhận `lab.fanout.search.q`.
3. Publish nhiều event liên tiếp với `eventId` khác nhau.
4. Quan sát tổng số event mà hai Cache worker xử lý tương đương số publish vào Cache queue (khi không có redelivery), trong khi Search cũng nhận đủ mỗi event một lần ở queue riêng.

Giải thích vì sao không kỳ vọng cả hai Cache worker đều nhận từng event.

### Bài tập D — Một subscriber tạm ngừng

1. Dừng Search consumer nhưng giữ nguyên queue và binding Search.
2. Giữ Cache consumer hoạt động.
3. Publish một vài event.
4. Kiểm tra Cache vẫn xử lý, Search `Ready` tăng.
5. Khởi động Search consumer để xử lý backlog; quan sát số lượng giảm về 0 sau ACK.

Giải thích cách thiết kế retention/giám sát để một subscriber chậm không tạo backlog không giới hạn.

### Mẫu biên bản

```text
Ngày thực hiện:
RabbitMQ node / vhost:
Exchange và loại:
Queue Cache:
Queue Search:
Số binding hợp lệ:
Publisher eventId:
Số lần publish:
Trước publish:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
Sau publish, trước consume:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
Sau ACK của Cache:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
Sau ACK của Search:
  Cache Ready / Unacked / Total:
  Search Ready / Unacked / Total:
Kết luận PASS / FAIL:
Vấn đề và cách xử lý:
```

**Tiêu chí nghiệm thu:** mô tả chính xác một publish tới nhiều queue đã bind; đưa ra được số liệu từ UI/CLI; phân biệt queue và consumer; giải thích được fanout bỏ qua routing key, không phát lại lịch sử, và nhắc đến publisher confirms/consumer ACK khi bàn về độ tin cậy.

## 13. Câu hỏi tự kiểm tra

1. Fanout exchange quyết định queue đích theo routing key hay theo danh sách binding?
2. Một publisher gửi một message vào fanout có 4 queue đích. Có bao nhiêu bản sao được định tuyến ở mức queue?
3. Nếu 3 consumer cùng subscribe một queue, cả 3 có đều nhận cùng message không?
4. Queue chưa bind lúc publish, rồi mới bind sau: có nhận lại message cũ không?
5. Đổi routing key từ `""` sang `orders.created` có ảnh hưởng fanout như thế nào?
6. Nếu Cache đã ACK nhưng Search vẫn chưa xử lý, message ở Search có biến mất không?
7. Publisher nhận confirm ACK có chứng minh mọi consumer đã xử lý thành công không?
8. Nếu fanout không có queue nào nhận, cần bật cờ gì để publisher được thông báo unroutable?
9. Tạo hai binding khác key vào cùng một queue có làm queue nhận hai bản sao của mỗi publish không?
10. Vì sao fanout không phải lựa chọn tối ưu nếu mỗi subscriber chỉ muốn một phần nhỏ các loại sự kiện?
11. Một queue không có consumer nhưng vẫn tồn tại và được bind có thể giữ backlog không?
12. Khi publisher retry sau mất connection, vì sao consumer cần xử lý idempotent?
13. Quorum queue, manual ACK và DLX có thay đổi nguyên tắc fanout định tuyến theo binding không?
14. Những chỉ số nào nên theo dõi để phát hiện một subscriber chậm khiến backlog tăng?

**Đáp án gợi ý:** (1) Binding. (2) Bốn queue nhận mỗi queue một bản sao. (3) Không, các consumer thường cạnh tranh delivery. (4) Không. (5) Không đổi danh sách queue nhận. (6) Không, ACK độc lập. (7) Không. (8) `mandatory=true` cùng return callback. (9) Không. (10) Gây lọc/thải phía consumer và tốn tải; dùng topic/direct. (11) Có, tùy durability/TTL/limits. (12) Retry/redelivery có thể làm xuất hiện bản sao xử lý trùng. (13) Không, nhưng thay đổi semantics lưu giữ/ACK/retry. (14) Ready, Unacked, consumer count, publish/deliver/ack rates, processing latency, memory/disk alarms.

## 14. Tài liệu tham khảo

- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — fanout, exchange, binding, queue, routing.
- [RabbitMQ Java Tutorial — Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-java) — broadcast bằng fanout và các queue độc lập.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — kết nối, channel, publish, consume và listeners.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACK và publisher confirm.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — xử lý bản sao không được consumer xử lý thành công.
- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, durability, consumers và limits.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — metrics backlog, alarms và vận hành.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — FanoutExchange, BindingBuilder, RabbitTemplate và @RabbitListener.

> **Ghi nhớ:** fanout là cơ chế **phân phối một lần publish tới tất cả queue đang bind**, không phải phát trực tiếp một bản cho từng consumer. Mỗi queue sở hữu backlog, ACK, retry và chính sách xử lý của riêng mình. Hiểu đúng ranh giới này giúp thiết kế hệ thống nhắn tin bất đồng bộ bằng RabbitMQ có thể mở rộng, quan sát và vận hành đáng tin cậy.

