# Thực nghiệm direct, fanout, topic và kiểm chứng các binding trong RabbitMQ

## Mục tiêu và sản phẩm thực hành

Bài thực hành tổng hợp này đưa bạn đi từ **khai báo exchange, queue và binding** đến **publish, nhận và xác minh message** trên RabbitMQ. Ta không chỉ đọc định nghĩa: một chương trình Java sẽ dựng ba mô hình định tuyến trong cùng vhost lab, gửi dữ liệu thử, kiểm tra **chính xác queue nào nhận message nào**, rồi đối chiếu bằng CLI và Management UI.

Bài nằm trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chương **Thực hành tổng hợp**. Nó vận dụng kiến thức xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ: exchange/queue/binding/routing, RabbitMQ Java Client, publisher confirms, consumer acknowledgement và cách vận hành an toàn. Phần Spring AMQP ở cuối chỉ ra cách chuyển từ lab sang ứng dụng thực tế.

**Sau khi hoàn thành, bạn sẽ:**

1. Dựng được RabbitMQ lab cô lập bằng Docker hoặc sử dụng một vhost staging riêng.
2. Thực hiện ba thí nghiệm: `direct` khớp routing key chính xác; `fanout` nhân bản sang mọi queue đã bind; `topic` khớp mẫu `*` và `#`.
3. Tự chứng minh **routing key khác binding key** và **nhiều bindings tới cùng queue không làm queue nhận nhiều bản sao của cùng một publish**.
4. Biết dùng `rabbitmqctl list_exchanges`, `list_queues`, `list_bindings`, Management UI và HTTP API để xác nhận topology.
5. Phân biệt message **không route** (`basic.return` khi `mandatory=true`) với message được **publisher confirm ACK**.
6. Hiểu vì sao chương trình dùng `basicGet(autoAck=false)` và `basicAck` **chỉ để kiểm thử**, còn ứng dụng production nên dùng consumer subscription và idempotency.

> **Ranh giới an toàn:** Chỉ thực hiện trên **container/vhost lab riêng**, không dùng vhost production. Ví dụ cố ý tạo exchange, queue, bindings và gửi messages. Không có thao tác purge/delete queue trong code để tránh xóa nhầm dữ liệu; nên dùng container cô lập không có volume dữ liệu production.

## 1. Kiến thức cần nhớ trước khi chạy

Mô hình AMQP 0-9-1:

```mermaid
flowchart LR
    P["Publisher Java / Spring AMQP"] -->|"exchange + routing key"| X["Exchange"]
    X -->|"binding key A"| QA["Queue A"]
    X -->|"binding key B"| QB["Queue B"]
    QA --> CA["Consumer A"]
    QB --> CB["Consumer B"]
```

Exchange nhận publication và tra cứu **binding rules** để xác định các queue nhận message. Publisher **không** gọi thẳng queue khi dùng custom exchange.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Exchange | `hp002.direct` | Điểm nhận publication, thực hiện routing theo exchange type |
| Queue | `hp002.d.error` | Giữ message cho consumer |
| Binding | `(hp002.direct, hp002.d.error, "error")` | Quan hệ exchange → queue và điều kiện match |
| Routing key | `"error"` | Giá trị publisher gắn cho **một lần** `basic.publish` |
| Binding key | `"error"` hoặc `"orders.*"` | Giá trị được đăng ký khi gọi `queueBind` |
| Vhost | `routing_lab` | Namespace: exchange và queue thuộc vhost này |
| Consumer ACK | `basicAck(deliveryTag, false)` | Xác nhận **delivery đã nhận**; khác publisher confirm |

### 1.1. Ba exchange type cần kiểm chứng

| Type | Điều kiện route | Ví dụ key khi bind | Kết quả với publish key `orders.created` |
| --- | --- | --- | --- |
| **direct** | Routing key **bằng chính xác** binding key | `orders.created` | Match |
| **fanout** | Không xét routing key/binding key | `""` hoặc `ignored` | Mọi queue đã bind đều nhận |
| **topic** | So khớp theo **các từ ngăn cách bằng dấu chấm** | `orders.*` | Match vì `*` là một từ |
| **topic** | `#` là **0 hoặc nhiều** từ | `orders.#` | Match; còn match cả `orders` và `orders.eu.created` |

Cần đặc biệt nhớ:

- `*` (dấu sao) trong topic binding **khớp đúng một** từ: `orders.*` match `orders.created` nhưng **không match** `orders` hoặc `orders.eu.created`.
- `#` (dấu thăng) trong topic binding **khớp từ 0 từ trở lên**: `orders.#` match cả `orders`, `orders.created`, `orders.eu.created`.
- Các wildcard trên chỉ có ý nghĩa **đặc biệt ở topic binding key**, không phải cú pháp wildcard chung cho direct exchange.
- Fanout bỏ qua routing key **và** binding key; nhưng queue phải **có binding** với fanout exchange mới nhận.
- Một publication có thể route tới **nhiều queue**, nhưng nếu **một queue có hai bindings cùng khớp** thì queue đó chỉ nhận **một** bản của publication đó.
- Exchange **không có queue/binding phù hợp** có thể xử lý một publication mà **không đưa message vào queue nào**; phải kiểm tra `mandatory/basic.return` khi cần bảo đảm route.

### 1.2. Default exchange không thay thế direct exchange tự tạo

RabbitMQ luôn có **default exchange**, tên AMQP là chuỗi rỗng `""`. Mỗi queue được tự động bind với default exchange bằng routing key bằng chính tên queue:

```java
channel.basicPublish("", "hp002.d.error", null, body);
```

Đây là trường hợp đặc biệt. Trong lab này ta dùng **custom direct exchange** `hp002.direct` với binding key `"error"`, vì muốn quan sát mối quan hệ giữa exchange, binding và routing key. Đừng nhầm `queue name` với `exchange name`, hoặc dùng tên chuỗi `"amq.default"` thay `""` khi publish.

## 2. Chuẩn bị môi trường lab

### 2.1. Yêu cầu tối thiểu

- Docker Desktop hoặc Docker Engine chạy được lệnh `docker run`.
- JDK 17 trở lên và Maven 3.9+ hoặc công cụ build tương đương.
- Trình duyệt để xem RabbitMQ Management UI tại `http://localhost:15672`.
- Một máy có quyền bind cổng 5672/15672; nếu cổng đã sử dụng, chọn port host khác rồi chỉnh `RABBITMQ_HOST`/client port cho phù hợp.
- Không kết nối tới queue production, không dùng mật khẩu thật trong bài lab.

Bài sử dụng RabbitMQ Docker image `rabbitmq:4-management`, có Management UI. Không dùng mount volume nên dữ liệu lab bị mất khi container bị loại bỏ; đó là hành vi **chủ ý** để cô lập.

### 2.2. Tạo container RabbitMQ

Lệnh một dòng phù hợp terminal có Docker:

```bash
docker run --rm -d --name rmq-routing-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=routing_lab rabbitmq:4-management
```

**Lưu ý:** `lab_only_123` là mật khẩu demo **chỉ cho container lab cục bộ** và được đưa vào dòng lệnh để bài có thể tái lập; không dùng ở production, container mở ra mạng công cộng hoặc repository có secrets. Các cổng đã bind vào `127.0.0.1` để tránh public exposure từ host.

Đợi container khởi động rồi kiểm tra:

```bash
docker ps --filter name=rmq-routing-lab

# Nếu trả lỗi do broker chưa start xong, kiểm tra logs và thử lại.
docker exec rmq-routing-lab rabbitmq-diagnostics -q ping

# Kiểm tra vhost được tạo
docker exec rmq-routing-lab rabbitmqctl list_vhosts
```

Kỳ vọng có vhost `routing_lab`. Đăng nhập UI:

```text
URL:      http://localhost:15672
Username: lab_user
Password: lab_only_123
Vhost:    routing_lab
```

**Không dùng `guest/guest`** trong bài; chúng ta đã tạo user và vhost riêng.

### 2.3. Nếu cổng host đã bị chiếm

Ví dụ AMQP host port 5673 và UI host port 15673:

```bash
docker run --rm -d --name rmq-routing-lab -p 127.0.0.1:5673:5672 -p 127.0.0.1:15673:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=routing_lab rabbitmq:4-management
```

Lúc này phải dùng `RABBITMQ_PORT=5673` trong Java và mở UI `http://localhost:15673`. Không chạy đồng thời hai lệnh Docker có cùng tên container. Nếu không dùng Docker, cần broker lab tương đương với vhost, user permissions và credentials được cung cấp riêng.

## 3. Thiết kế topology và bảng kết quả dự kiến

Trong cùng vhost `routing_lab`, dựng **3 exchanges** và **7 queues** với tên rõ ràng.

### 3.1. Direct: match chính xác và nhiều queue cùng binding key

```mermaid
flowchart LR
    P["Publisher"] -->|"error / warn / info"| X["hp002.direct"]
    X -->|"error"| E["hp002.d.error"]
    X -->|"error"| A["hp002.d.audit"]
    X -->|"warn"| A
```

| Message ID | Routing key | Queue `d.error` | Queue `d.audit` | Có return không? |
| --- | --- | --- | --- | --- |
| **D-01** | `error` | 1 bản | 1 bản | Không |
| **D-02** | `warn` | 0 | 1 bản | Không |
| **D-03** | `info` | 0 | 0 | **Có**, `NO_ROUTE` nếu mandatory |

**Kết quả tổng:** `d.error = 1`, `d.audit = 2`. Binding key `error` của hai queues khác nhau khiến **cùng một** publish đi vào cả hai. Đây **không phải** round-robin giữa queues.

### 3.2. Fanout: mọi queue đều nhận, bất kể key

```mermaid
flowchart LR
    P["Publisher"] -->|"anything / chuỗi rỗng"| X["hp002.fanout"]
    X -->|"binding key rỗng"| A["hp002.f.app"]
    X -->|"binding key ignored"| B["hp002.f.ops"]
```

| Message ID | Routing key khi publish | `f.app` | `f.ops` |
| --- | --- | --- | --- |
| **F-01** | `anything` | 1 bản | 1 bản |
| **F-02** | `""` | 1 bản | 1 bản |

**Kết quả tổng:** mỗi queue có `2` messages. Fanout **không cần** match binding key; tuy nhiên thiếu `queueBind` sẽ khiến queue đó không nhận gì.

### 3.3. Topic: `*`, `#` và bindings chồng lấn

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.created / ... "| X["hp002.topic"]
    X -->|"orders.*"| S["hp002.t.one"]
    X -->|"orders.#"| H["hp002.t.all"]
    X -->|"orders.*"| A["hp002.t.audit"]
    X -->|"orders.created"| A
```

Trong giai đoạn đầu, các patterns:

- `t.one`: `orders.*`, chỉ một từ sau `orders`.
- `t.all`: `orders.#`, không hoặc nhiều từ phía sau `orders`.
- `t.audit`: **hai bindings** `orders.*` và `orders.created`. Với message `orders.created`, **cả hai bindings cùng match nhưng t.audit chỉ nhận một bản**.

| Message ID | Routing key | `t.one` | `t.all` | `t.audit` |
| --- | --- | --- | --- | --- |
| **T-01** | `orders.created` | 1 | 1 | **1** (dù 2 bindings match) |
| **T-02** | `orders.cancelled` | 1 | 1 | 1 |
| **T-03** | `orders.eu.created` | 0 | 1 | 0 |
| **T-04** | `orders` | 0 | 1 | 0 |
| **T-05** | `payments.created` | 0 | 0 | 0, **NO_ROUTE** |

Sau đó ta **unbind** `orders.*` khỏi `t.audit` và gửi:

| Message ID | Routing key | `t.one` | `t.all` | `t.audit` |
| --- | --- | --- | --- | --- |
| **T-06** | `orders.cancelled` | 1 | 1 | 0 |
| **T-07** | `orders.created` | 1 | 1 | 1 (nhờ binding còn lại) |

**Tổng cuối thí nghiệm:** `t.one = 4`, `t.all = 6`, `t.audit = 3`. Số bản sao là tính **trên từng queue**, không phải số bindings match.

## 4. Khởi tạo dự án Maven Java

Bài sẽ dùng một project tối giản:

```text
rabbitmq-routing-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/
                └── example/
                    └── RoutingLab.java
```

Có thể dùng IDE để tạo các file và nhập nội dung bên dưới. Đây là **ví dụ mã để tự thực hành**; worker bài học chỉ ghi file Markdown này, không tự tạo các file Maven trong workspace của bạn.

### 4.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-routing-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.37.0</version>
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
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Phiên bản Java Client ở đây là ví dụ đã được công bố; khi triển khai ứng dụng thật cần xem dependency BOM, security advisories và compatibility với runtime. **Không** sao chép dependency version của bài học vào production mà không kiểm tra.

### 4.2. Cách chạy từ terminal

Bash:

```bash
export RABBITMQ_PASSWORD=lab_only_123
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672

mvn -q compile exec:java -Dexec.mainClass=vn.example.RoutingLab
```

Windows PowerShell:

```powershell
$env:RABBITMQ_PASSWORD = "lab_only_123"
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
mvn -q compile exec:java -Dexec.mainClass=vn.example.RoutingLab
```

Chương trình có hai chế độ:

- **Mặc định:** publish, xác minh message body ở đúng queues, **manual ACK** để các queue về rỗng.
- **`--keep`:** publish và xác minh **số message trong mỗi queue**, **không consume**, để bạn quan sát messages qua UI hoặc CLI sau khi chương trình thoát.

**Chỉ chạy mỗi chế độ trên vhost lab đang trống**, vì program **không purge**. Nếu chạy lại trên cùng các queue chưa rỗng, kiểm tra sẽ báo sai số để tránh âm thầm xóa dữ liệu cũ.

## 5. Mã Java: tạo topology, publish và kiểm chứng tất cả bindings

Tạo `src/main/java/vn/example/RoutingLab.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

public final class RoutingLab {
    private static final String D = "hp002.direct";
    private static final String F = "hp002.fanout";
    private static final String T = "hp002.topic";

    private static final String D_ERROR = "hp002.d.error";
    private static final String D_AUDIT = "hp002.d.audit";
    private static final String F_APP = "hp002.f.app";
    private static final String F_OPS = "hp002.f.ops";
    private static final String T_ONE = "hp002.t.one";
    private static final String T_ALL = "hp002.t.all";
    private static final String T_AUDIT = "hp002.t.audit";

    private RoutingLab() {}

    public static void main(String[] args) throws Exception {
        boolean keep = Arrays.asList(args).contains("--keep");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException(
                "Thiếu RABBITMQ_PASSWORD cho vhost lab");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost("routing_lab");
        factory.setUsername("lab_user");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("hp002-routing-lab");
             Channel channel = connection.createChannel()) {
            // Chỉ một thread chạy tuần tự trên channel này.
            channel.confirmSelect();

            ArrayBlockingQueue<String> returns = new ArrayBlockingQueue<>(10);
            channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey, props, body) -> {
                    String id = new String(body, StandardCharsets.UTF_8);
                    String summary = id + ":" + replyCode + ":" + replyText;
                    returns.offer(summary);
                    System.out.println("RETURN " + summary);
                });

            declareTopology(channel);

            // --- A. Direct: chính xác theo binding key ---
            publish(channel, D, "error", "D-01");
            publish(channel, D, "warn", "D-02");
            publish(channel, D, "info", "D-03");
            expectReturn(returns, "D-03");

            // --- B. Fanout: không xét routing key ---
            publish(channel, F, "anything", "F-01");
            publish(channel, F, "", "F-02");

            // --- C. Topic: wildcard, binding chồng lấn ---
            publish(channel, T, "orders.created", "T-01");
            publish(channel, T, "orders.cancelled", "T-02");
            publish(channel, T, "orders.eu.created", "T-03");
            publish(channel, T, "orders", "T-04");
            publish(channel, T, "payments.created", "T-05");
            expectReturn(returns, "T-05");

            // T-01 match 2 bindings của T_AUDIT, chỉ có 1 bản.
            require(count(channel, T_AUDIT) == 2,
                "Topic audit có 2 messages trước khi unbind");

            // Gỡ chính xác một binding, không xóa queue.
            channel.queueUnbind(T_AUDIT, T, "orders.*");
            publish(channel, T, "orders.cancelled", "T-06");
            publish(channel, T, "orders.created", "T-07");

            // Kiểm tra tất cả các tập messages theo bảng kỳ vọng.
            verify(channel, D_ERROR, keep, "D-01");
            verify(channel, D_AUDIT, keep, "D-01", "D-02");

            verify(channel, F_APP, keep, "F-01", "F-02");
            verify(channel, F_OPS, keep, "F-01", "F-02");

            verify(channel, T_ONE, keep,
                "T-01", "T-02", "T-06", "T-07");
            verify(channel, T_ALL, keep,
                "T-01", "T-02", "T-03", "T-04", "T-06", "T-07");
            verify(channel, T_AUDIT, keep,
                "T-01", "T-02", "T-07");

            require(returns.isEmpty(),
                "Không có basic.return ngoài D-03 và T-05");

            System.out.println();
            System.out.println("PASS: 7 queues, 3 exchanges, 2 NO_ROUTE.");
            System.out.println(keep
                ? "Đã giữ messages để xem bằng Management UI."
                : "Đã basicAck hết messages kiểm thử.");
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void declareTopology(Channel channel) throws Exception {
        channel.exchangeDeclare(D, BuiltinExchangeType.DIRECT, false);
        channel.exchangeDeclare(F, BuiltinExchangeType.FANOUT, false);
        channel.exchangeDeclare(T, BuiltinExchangeType.TOPIC, false);

        for (String queue : List.of(
                D_ERROR, D_AUDIT, F_APP, F_OPS,
                T_ONE, T_ALL, T_AUDIT)) {
            // Queue không bền; KHÔNG xóa dữ liệu có sẵn bằng purge.
            channel.queueDeclare(queue, false, false, false, null);
            require(count(channel, queue) == 0,
                queue + " phải rỗng trước khi chạy");
        }

        // Direct: nhiều queues có thể cùng nhận routing key "error".
        channel.queueBind(D_ERROR, D, "error");
        channel.queueBind(D_AUDIT, D, "error");
        channel.queueBind(D_AUDIT, D, "warn");

        // Fanout: binding keys khác nhau đều được bỏ qua.
        channel.queueBind(F_APP, F, "");
        channel.queueBind(F_OPS, F, "ignored");

        // Topic: * là 1 từ, # là 0 hoặc nhiều từ.
        channel.queueBind(T_ONE, T, "orders.*");
        channel.queueBind(T_ALL, T, "orders.#");
        channel.queueBind(T_AUDIT, T, "orders.*");
        channel.queueBind(T_AUDIT, T, "orders.created");
    }

    private static void publish(
            Channel channel, String exchange, String key, String id)
            throws Exception {

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .contentType("text/plain")
            .deliveryMode(1)  // transient, chỉ để lab định tuyến
            .messageId(id)
            .build();

        // mandatory=true => unroutable được trả qua basic.return.
        channel.basicPublish(
            exchange, key, true, props,
            id.getBytes(StandardCharsets.UTF_8));

        // Broker xử lý publication; không có nghĩa queue nào đó nhận.
        channel.waitForConfirmsOrDie(10_000);
    }

    private static void expectReturn(
            ArrayBlockingQueue<String> returns, String id)
            throws InterruptedException {
        String returned = returns.poll(5, TimeUnit.SECONDS);
        require(returned != null
                && returned.startsWith(id + ":312:"),
            "Đợi basic.return 312 NO_ROUTE cho " + id
                + ", nhận: " + returned);
    }

    private static int count(Channel channel, String queue)
            throws Exception {
        // Đây là count READY, không gồm unacknowledged.
        return channel.queueDeclarePassive(queue).getMessageCount();
    }

    private static void verify(
            Channel channel, String queue, boolean keep, String... expected)
            throws Exception {
        require(count(channel, queue) == expected.length,
            queue + " count READY phải là " + expected.length
                + ", thực tế=" + count(channel, queue));

        if (!keep) {
            List<String> actual = new ArrayList<>();
            for (int i = 0; i < expected.length; i++) {
                GetResponse response = channel.basicGet(queue, false);
                require(response != null,
                    queue + " thiếu message thứ " + (i + 1));

                actual.add(new String(
                    response.getBody(), StandardCharsets.UTF_8));

                // Đúng channel, đúng deliveryTag; acknowledge từng message.
                channel.basicAck(
                    response.getEnvelope().getDeliveryTag(), false);
            }

            require(Objects.equals(actual, List.of(expected)),
                queue + " expected=" + List.of(expected)
                    + ", actual=" + actual);
            require(count(channel, queue) == 0,
                queue + " phải rỗng sau khi basicAck");
        }

        System.out.printf("PASS %-17s count=%d%s%n",
            queue, expected.length, keep ? " (kept)" : " (acked)");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException("ASSERT FAILED: " + message);
        }
    }
}
```

### 5.1. Tại sao ví dụ chọn cách viết này?

- **Một connection/channel cho một lần chạy:** tránh mở connection/channel per message; không có concurrent publish trên shared channel.
- **Ba loại exchange đặt tên riêng:** tránh lỗi `406 PRECONDITION_FAILED` vì redeclare cùng tên với type khác.
- **Không purge queue:** nếu lab đã có message, bài báo lỗi thay vì xóa dữ liệu không rõ nguồn.
- **Không dùng `basicConsume` vô hạn:** `basicGet` ở đây dùng để kiểm tra **các giá trị xác định**; không phải khuyến nghị polling trong service production.
- **Manual consumer ACK:** `basicGet(queue, false)` trả delivery chưa ack, `basicAck` đánh dấu đã xử lý.
- **Publisher confirms:** `waitForConfirmsOrDie` cho biết broker đã xử lý publication; không chứng minh message có matching queue. Vì vậy còn cần `mandatory + basic.return`.
- **`ArrayBlockingQueue` cho returns:** callback từ client có thể chạy bất đồng bộ; chờ return theo message ID có timeout 5 giây thay vì đọc một biến đồng bộ không an toàn.
- **Các số lượng được kiểm tra đúng queue:** một message với 2 bindings match **vẫn là một** message trong queue đó.

**Giới hạn lab:** Code giả định không có publisher/consumer khác chạm vào cùng queues trong lúc chạy và vhost lab chưa có dữ liệu cũ. Thời gian chờ 5/10 giây chỉ là timeout kiểm thử. Nếu broker quá tải hoặc có lỗi mạng, cần phân biệt timeout với sai routing thay vì coi mọi timeout là bằng chứng routing sai.

### 5.2. Kỳ vọng console output

Ví dụ trong chế độ mặc định:

```text
RETURN D-03:312:NO_ROUTE
RETURN T-05:312:NO_ROUTE
PASS hp002.d.error     count=1 (acked)
PASS hp002.d.audit     count=2 (acked)
PASS hp002.f.app       count=2 (acked)
PASS hp002.f.ops       count=2 (acked)
PASS hp002.t.one       count=4 (acked)
PASS hp002.t.all       count=6 (acked)
PASS hp002.t.audit     count=3 (acked)

PASS: 7 queues, 3 exchanges, 2 NO_ROUTE.
Đã basicAck hết messages kiểm thử.
```

Các dòng `RETURN` có thể xen vào thứ tự log khác vì callback chạy bất đồng bộ, nhưng **hai message ID và reply code 312** phải đúng. Nếu kiểm tra `count` thất bại, hãy kiểm tra lại queue cũ có tồn tại hoặc còn messages từ một lần `--keep` trước không.

## 6. Đối chiếu kết quả bằng RabbitMQ CLI

Để inspect resources của lab:

```bash
# Ba exchanges của bài
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_exchanges name type durable

# Bảy queue và số lượng message ready/unacked
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_queues name type messages_ready messages_unacknowledged consumers

# Toàn bộ bindings: source exchange, target queue và binding key
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_bindings source_name destination_name destination_kind routing_key
```

Nếu chạy CLI trên Windows PowerShell, dùng **mỗi lệnh một dòng**, không dùng ký tự xuống dòng `\` của Bash:

```powershell
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_exchanges name type durable
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_queues name type messages_ready messages_unacknowledged consumers
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_bindings source_name destination_name destination_kind routing_key
```

### 6.1. Những điều cần tìm trong output

**Exchange inventory:**

```text
hp002.direct     direct     false
hp002.fanout     fanout     false
hp002.topic      topic      false
```

Ngoài ba exchange này sẽ có các exchange built-in `amq.*` và default exchange (tên rỗng). Không xóa exchanges hệ thống.

**Binding inventory sau khi program chạy:**

| Source exchange | Destination queue | Routing/binding key |
| --- | --- | --- |
| `hp002.direct` | `hp002.d.error` | `error` |
| `hp002.direct` | `hp002.d.audit` | `error` |
| `hp002.direct` | `hp002.d.audit` | `warn` |
| `hp002.fanout` | `hp002.f.app` | `""` |
| `hp002.fanout` | `hp002.f.ops` | `ignored` |
| `hp002.topic` | `hp002.t.one` | `orders.*` |
| `hp002.topic` | `hp002.t.all` | `orders.#` |
| `hp002.topic` | `hp002.t.audit` | `orders.created` |

**Quan trọng:** Binding `(hp002.topic, hp002.t.audit, orders.*)` **đã bị unbind** trong code; đó là kết quả **mong đợi**. Ngoài các binding trên, mỗi queue còn có implicit binding tới default exchange (RabbitMQ có thể trình bày chúng trong danh sách).

### 6.2. READY count khác UNACKED count

Sau chế độ **mặc định**, tất cả các queue của bài có `messages_ready=0` vì code đã `basicGet` + `basicAck`.

Sau chế độ **`--keep` trên lab trống**, kỳ vọng:

| Queue | Ready | Unacked |
| --- | ---: | ---: |
| `hp002.d.error` | 1 | 0 |
| `hp002.d.audit` | 2 | 0 |
| `hp002.f.app` | 2 | 0 |
| `hp002.f.ops` | 2 | 0 |
| `hp002.t.one` | 4 | 0 |
| `hp002.t.all` | 6 | 0 |
| `hp002.t.audit` | 3 | 0 |

Tổng `20` queue-message copies được giữ sau các publishes đã route; khác với **10 event IDs đã gửi**? Chúng ta thực tế publish **3 direct + 2 fanout + 7 topic = 12 messages**, trong đó **2 unroutable**, **10 routed publications**, tạo **20 queue-message copies** trên 7 queues. Đây là minh họa rõ **exchange publish rate khác tổng queue ingress** khi fanout và multi-bind.

### 6.3. Tính đúng số copies

```text
Direct: D-01 -> 2 queues; D-02 -> 1; D-03 -> 0  => 3 copies
Fanout: F-01 -> 2; F-02 -> 2                     => 4 copies
Topic : T-01 -> 3; T-02 -> 3; T-03 -> 1
        T-04 -> 1; T-05 -> 0; T-06 -> 2
        T-07 -> 3                                => 13 copies

Tổng queue-message copies = 3 + 4 + 13 = 20
```

**Cẩn thận:** Topic `T-02` được gửi **trước** khi unbind, nên `t.audit` có một bản. `T-06` gửi **sau** khi unbind nên `t.audit` không nhận. Một số ví dụ trên mạng chỉ phân tích wildcard mà bỏ qua yếu tố **thời điểm binding thay đổi**.

## 7. Quan sát trong Management UI và HTTP API

Mở `http://localhost:15672` và chọn vhost `routing_lab`.

**Exchanges tab:** tìm `hp002.direct`, `hp002.fanout`, `hp002.topic`. Mở từng exchange để xem type và bindings đi tới queue nào.

**Queues and Streams tab:** tìm bảy queues bắt đầu `hp002. ...`. Nếu chạy `--keep`, chọn một queue và xem số ready messages. Dùng thao tác **Get messages** trên UI có thể làm thay đổi trạng thái message; chỉ thực hiện trên lab và chọn requeue mode nếu muốn giữ message để kiểm tra tiếp.

**Connections/Channels tab:** trong lúc Java đang chạy có thể nhìn connection tên `hp002-routing-lab` ở client metadata. Sau khi chương trình kết thúc, connection được đóng theo `try-with-resources`; không coi việc không thấy connection sau khi chạy là lỗi.

### 7.1. API read-only để xem bindings

RabbitMQ Management API mặc định ở `http://localhost:15672` trong lab. Ví dụ:

```http
GET /api/exchanges/routing_lab/hp002.direct
GET /api/exchanges/routing_lab/hp002.direct/bindings/source
GET /api/exchanges/routing_lab/hp002.fanout/bindings/source
GET /api/exchanges/routing_lab/hp002.topic/bindings/source
GET /api/queues/routing_lab/hp002.t.audit
```

Các endpoint trên trả thông tin resources/bindings, không publish hay xóa message. Cần auth phù hợp; truy cập qua UI hoặc công cụ API riêng, không chép credentials lab sang scripts production.

### 7.2. Nếu muốn quan sát từng bước thay đổi binding

Bản Java bên trên chạy nhanh, nên UI thường chỉ thấy **topology cuối**. Để tự kiểm tra trạng thái **trước và sau unbind**:

1. Đặt breakpoint Java ngay trước dòng `channel.queueUnbind(T_AUDIT, T, "orders.*")`.
2. Mở Management UI → Exchanges → `hp002.topic` → Bindings; xác nhận `t.audit` có **hai** binding keys.
3. Kiểm tra queue `hp002.t.audit` đang có **2** messages (T-01 và T-02).
4. Step over `queueUnbind(...)` rồi refresh UI: binding `orders.*` biến mất, `orders.created` vẫn còn.
5. Resume để T-06/T-07 được publish; sau cùng queue có thêm đúng T-07, không nhận T-06.

Đây là cách quan sát **thay đổi topology có tính thời gian**, thay vì chỉ kiểm tra kết quả cuối.

## 8. Thực nghiệm mở rộng: thay binding và dự đoán trước kết quả

Trước khi chỉnh code, hãy tự điền bảng kết quả cho các tình huống sau.

### 8.1. Direct: thêm một queue vào routing key

Nếu thêm:

```java
channel.queueBind(D_ERROR, D, "warn");
```

sau khi setup và **trước** khi publish D-02, lúc đó D-02 tới đâu?

> **Đáp án:** Cả `hp002.d.error` và `hp002.d.audit` vì hai queues đều bound với `warn`. Direct không giới hạn "một routing key chỉ được vào một queue".

### 8.2. Fanout: bỏ binding của một queue

Giả sử trước khi gửi F-02, bạn gọi:

```java
channel.queueUnbind(F_OPS, F, "ignored");
```

F-02 đi tới đâu?

> **Đáp án:** Chỉ `hp002.f.app`. Fanout bỏ qua routing key nhưng **vẫn cần binding tồn tại**. Không có binding nghĩa là queue đó không tham gia fanout.

### 8.3. Topic: `*` khác `#`

Cho queue A binding `orders.*` và queue B binding `orders.#`:

| Routing key | Queue A | Queue B |
| --- | --- | --- |
| `orders` | Không | Có |
| `orders.created` | Có | Có |
| `orders.eu.created` | Không | Có |
| `orders.created.eu` | Không | Có |
| `orders..created` | Không theo quy ước key hợp lệ | Cần tránh key có segment rỗng và test theo semantics/version |
| `payments.created` | Không | Không |

Không sử dụng routing keys chứa segment rỗng/không tuân theo naming contract để suy luận wildcard, vì ứng dụng có thể xử lý khác với mong đợi. Nên thiết kế schema key rõ, ví dụ `domain.action` hoặc `domain.region.action`.

### 8.4. Topic: một queue có hai binding cùng match

```java
channel.queueBind(T_AUDIT, T, "orders.created");
channel.queueBind(T_AUDIT, T, "orders.*");
```

Publish một lần với key `orders.created`, body `"E-1"`. Số bản trong `T_AUDIT` là bao nhiêu?

> **Đáp án:** **Một bản**. RabbitMQ bảo đảm một publication **không được giao nhiều lần vào cùng một queue chỉ vì nhiều binding khác nhau cùng match**. Nhưng nếu publisher thực hiện hai `basicPublish` độc lập cùng payload thì đó là **hai** publications, có thể là duplicate business event và cần consumer idempotency.

### 8.5. Nếu dùng một queue thay vì nhiều queue?

Khi hai consumers cùng gọi `basicConsume` trên **cùng một queue**, chúng **cạnh tranh nhận deliveries**; mỗi message thường chỉ được giao cho một consumer tại một thời điểm (có thể redeliver khi NACK/mất ACK). Đây là **competing consumers**, khác với fanout nhiều queues.

```text
Fanout -> Queue A -> Consumer A
       -> Queue B -> Consumer B
  => Mỗi queue có một bản.

Direct -> Queue A -> Consumer A1
                  -> Consumer A2
  => Các consumers cùng chia delivery của Queue A.
```

**Nhớ:** exchange quyết định **queue đích**; broker/queue và consumer concurrency quyết định **delivery tới consumer nào**.

## 9. Từ Java Client sang Spring AMQP

Trong Spring Boot, bạn có thể định nghĩa exchange/queue/binding bằng `@Bean` để `RabbitAdmin` quản lý topology lúc khởi động; publisher dùng `RabbitTemplate`, consumer dùng `@RabbitListener`. Không nên declare queue/exchange/binding cho từng HTTP request.

### 9.1. Ví dụ ba loại exchange như Spring beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTopologyConfig {
    @Bean
    DirectExchange directExchange() {
        return new DirectExchange("hp002.direct", false, false);
    }

    @Bean
    FanoutExchange fanoutExchange() {
        return new FanoutExchange("hp002.fanout", false, false);
    }

    @Bean
    TopicExchange topicExchange() {
        return new TopicExchange("hp002.topic", false, false);
    }

    @Bean
    Queue directErrorQueue() {
        return new Queue("hp002.d.error", false);
    }

    @Bean
    Queue directAuditQueue() {
        return new Queue("hp002.d.audit", false);
    }

    @Bean
    Binding bindDirectError(
            DirectExchange directExchange, Queue directErrorQueue) {
        return BindingBuilder.bind(directErrorQueue)
            .to(directExchange).with("error");
    }

    @Bean
    Binding bindDirectAudit(
            DirectExchange directExchange, Queue directAuditQueue) {
        return BindingBuilder.bind(directAuditQueue)
            .to(directExchange).with("error");
    }

    @Bean
    Binding bindDirectWarn(
            DirectExchange directExchange, Queue directAuditQueue) {
        return BindingBuilder.bind(directAuditQueue)
            .to(directExchange).with("warn");
    }

    // Tương tự: tạo f.app/f.ops và t.one/t.all/t.audit,
    // khai báo bindings theo bảng ở phần 3.
}
```

Đây là **fragment** minh họa cách Spring biểu diễn topology, **chưa đủ cả bảy queue**. Nếu muốn chạy tương đương Java lab, phải bổ sung các beans còn lại, đặt đúng bean names/qualifiers khi có nhiều Queue/Exchange, và tránh hai ứng dụng cùng auto-declare topology với arguments không tương đương.

### 9.2. Publish với `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class LabPublisher {
    private final RabbitTemplate template;

    LabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void sendDirectError(String id) {
        template.convertAndSend("hp002.direct", "error", id);
    }

    void sendFanout(String id) {
        template.convertAndSend("hp002.fanout", "ignored.key", id);
    }

    void sendTopic(String id) {
        template.convertAndSend("hp002.topic", "orders.created", id);
    }
}
```

**Lưu ý overload:** `convertAndSend(exchange, routingKey, message)` có **ba đối số**, đối số đầu là exchange. Overload hai đối số `convertAndSend(routingKey, message)` dùng default exchange, không phải custom exchange đang thử.

Trong ứng dụng tin cậy cao: bật publisher confirms, mandatory returns, manual ACK và idempotency. `RabbitTemplate.convertAndSend` trả về bình thường không tự chứng minh message đã đến đúng queue.

### 9.3. Ví dụ consumer manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class LabConsumer {
    @RabbitListener(queues = "hp002.d.error")
    public void receive(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Lab: chỉ ghi log. Production: transaction + eventId dedup.
        System.out.println(new String(message.getBody()));
        channel.basicAck(tag, false);
    }
}
```

Listener cần được tạo trong Spring context và container đặt `acknowledge-mode: manual`. Với thực tế, dùng `StandardCharsets.UTF_8` và chỉ ACK sau khi business transaction đã thành công. Nếu xử lý lỗi, chọn NACK/DLX/retry phù hợp; không requeue vô hạn khi poison message.

## 10. Publisher confirm, mandatory return và phạm vi độ tin cậy

Bài thực hành **không chỉ** gửi rồi đếm queue; nó còn kiểm tra **hai tín hiệu khác nhau**.

### 10.1. Publisher confirm

```text
Publisher -- basic.publish --> Exchange --> Queues
Publisher <-- basic.ack (confirm) -- Broker
```

Khi bật `channel.confirmSelect()`, RabbitMQ phát confirm ACK/NACK cho publication. Confirm không phải consumer ACK. Với message transient trong non-durable queue ở lab, confirm cho biết broker xử lý publication theo semantics tương ứng, **không** là cam kết message sống qua broker restart.

### 10.2. Mandatory return

```text
Publisher -- basic.publish(mandatory=true) --> Exchange
            (không có queue nào match)
Publisher <-- basic.return(312 NO_ROUTE) ----- Broker
Publisher <-- publisher confirm ACK ---------- Broker
```

Với publication **unroutable**, broker có thể confirm ACK sau khi xác định không có destination; vì vậy **confirm ACK một mình không chứng minh queue đã nhận message**. Callback `basic.return` là cách phân biệt, nếu `mandatory=true`. RabbitMQ gửi return trước confirm của publication đó trên protocol; ví dụ Java dùng queue chờ callback cho dễ kiểm chứng.

### 10.3. Khi exchange không tồn tại

Đây **không phải NO_ROUTE**:

```text
Publish exchange = hp002.missing
Broker: 404 NOT_FOUND - no exchange in vhost routing_lab
Broker: channel.close
```

Không nên thêm case này trực tiếp vào hàm `publish` chính vì channel bị đóng sẽ làm các assertion còn lại không chạy. Hãy thử riêng trên **channel thăm dò mới** ở lab sau khi đã hoàn thành ba thí nghiệm chính.

### 10.4. So sánh các mức bảo đảm

| Tình huống | Tín hiệu | Điều biết chắc |
| --- | --- | --- |
| `basic.publish` return bình thường | API call hoàn tất phía client | Chưa chứng minh broker đã nhận |
| Confirm ACK + không bị return | Broker đã nhận trách nhiệm publish theo queue semantics | Chưa chứng minh consumer business commit |
| `basic.return NO_ROUTE` | Không có destination route theo điều kiện mandatory | Không thể coi event là delivered vào queue |
| Consumer `basicAck` sau xử lý | Broker xóa delivery khỏi trạng thái chưa ACK | Cần DB transaction/idempotency nếu có side effect |
| Mất confirm khi network lỗi | Kết quả có thể **UNKNOWN** | Replay có thể tạo duplicate, nên dùng event ID ổn định |

Ở production nên dùng **durable exchange/queue, persistent messages, publisher confirms, consumer manual ACK, outbox và idempotent handler** khi yêu cầu dữ liệu bền vững. Thí nghiệm routing này cố ý dùng **non-durable/transient** để đơn giản hóa.

## 11. Lỗi hay gặp và runbook chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| `ACCESS_REFUSED` khi khai báo | User không có `configure`/`write`/`read` trong vhost | Kiểm tra permissions; dùng đúng vhost/user lab |
| `404 NOT_FOUND - no exchange` | Publisher gõ sai exchange name hoặc chưa declare | `list_exchanges`, sửa tên; channel lỗi phải tạo mới |
| `406 PRECONDITION_FAILED` | Redeclare exchange cũ với type khác hoặc queue flags khác | Không redeclare cùng tên type khác; reset lab hoặc tạo versioned name |
| `NO_ROUTE` bất ngờ | Không có binding match, sai routing key hoặc vhost | `list_bindings`, so sánh exact/pattern |
| Fanout chỉ đến một queue | Queue thứ hai chưa bind hoặc binding đã bị gỡ | `list_bindings`, thêm binding đúng |
| Topic `orders` không tới `orders.*` | `*` cần đúng một từ | Dùng `orders.#` nếu muốn match không hoặc nhiều từ |
| Topic queue nhận một bản dù hai binding match | Đây là hành vi **đúng** | Một publication → tối đa một bản mỗi queue |
| `--keep` lần hai báo đếm sai | Message cũ còn trong queue; code không purge | Dùng container lab mới/queue prefix mới, không xóa dữ liệu tùy tiện |
| Java nhận `Connection refused` | Docker chưa sẵn sàng hoặc sai port host | `docker ps`, `rabbitmq-diagnostics ping`, port map |
| UI không kết nối | Cổng 15672 chưa mở hoặc credentials/vhost sai | `docker logs`, port mapping, user tags |
| Confirm timeout | Broker/IO/network chậm hoặc connection lỗi | Kiểm tra logs/alarms; không suy ngay là routing key sai |
| Sau mặc định queue `ready=0` | Program đã `basicAck` messages | Chạy `--keep` trên vhost lab trống để inspect |
| Spring không tạo được binding | RabbitAdmin chưa chạy hoặc Queue/Exchange beans thiếu | Verify bean graph và startup logs |
| Cùng message tới hai **queues** | Exchange route theo cả hai bindings | Đây là pub/sub fan-out ở mức queue, không phải duplicate trong một queue |

### 11.1. Checklist khi assertions fail

1. **Dừng thử gửi thêm**; ghi rõ queue nào và expected vs actual.
2. Kiểm tra chương trình chạy `--keep` hay mặc định; nếu đã chạy trước đó có backlog.
3. Đối chiếu `list_exchanges` và `list_bindings` ở **đúng vhost routing_lab**.
4. Kiểm tra queue ready/unacked; nếu có consumer khác lấy message, giả định lab cô lập bị phá.
5. Kiểm tra `basic.return`: có đúng D-03 và T-05 không?
6. So sánh thời điểm `queueUnbind` với thời điểm publish T-06/T-07.
7. Nếu có `404/406`, **channel đã đóng**, không tiếp tục trên cùng object.
8. Nếu timeout network, thu logs trước khi rerun; không dùng loop retry vô hạn để làm sạch cảnh báo.

## 12. Bài tập biến đổi có kiểm chứng

### Bài 1 — Direct hai routing keys, ba queues

Tạo thêm queue `hp002.d.critical` và hai bindings `error`, `fatal` vào `hp002.direct`. Gửi:

```text
D-10 / error
D-11 / fatal
D-12 / info
```

**Yêu cầu:** Lập bảng queue nào nhận event nào; bật `mandatory` để kiểm chứng D-12. Hỏi: D-10 có vào cả `d.error` và `d.critical` không?

**Đáp án gợi ý:** Có; `d.error` bound `error` và `d.critical` cũng bound `error`. D-11 vào `d.critical`; D-12 trả `NO_ROUTE` nếu không queue nào bound `info`. Nếu `d.audit` từ bài chính còn bound `error`, nó cũng nhận D-10.

### Bài 2 — Fanout và người đăng ký muộn

Gửi F-10 vào `hp002.fanout` khi chỉ `f.app` đã bind. Sau đó bind `f.ops`, rồi gửi F-11.

**Đáp án:** `f.app` nhận F-10/F-11; `f.ops` chỉ nhận F-11. Fanout **không replay** message đã phát trước khi binding được tạo.

### Bài 3 — Topic với routing key nhiều cấp

Bindings:

```text
Q1: orders.*
Q2: orders.#
Q3: *.created
Q4: #
```

Các routing key:

```text
orders.created
orders.eu.created
payments.created
orders
```

| Key | Q1 | Q2 | Q3 | Q4 |
| --- | --- | --- | --- | --- |
| `orders.created` | Có | Có | Có | Có |
| `orders.eu.created` | Không | Có | Không | Có |
| `payments.created` | Không | Không | Có | Có |
| `orders` | Không | Có | Không | Có |

**Yêu cầu mở rộng:** Tạo một queue có cả bindings `orders.*` và `orders.created`, publish một lần `orders.created`, đo queue chỉ tăng 1.

### Bài 4 — Binding thay đổi giữa một batch

Một publisher gửi:

```text
10 message key=orders.created
unbind "orders.*" khỏi queue Q
10 message key=orders.cancelled
```

Q còn binding `orders.created`. Có thể dự kiến Q nhận bao nhiêu message?

**Đáp án:** Q nhận 10 message đầu, không nhận 10 message sau, nếu thao tác unbind đã được broker xác nhận **trước** khi publish batch sau và không có other matching bindings. Khi thay binding trong production, các publishers đồng thời có thể tạo race; cần cutover protocol thay vì chỉ nhìn kết quả trong một channel lab tuần tự.

### Bài 5 — Phân biệt duplicate event với multiple binding matches

Publisher gọi hai lần `basicPublish` với **cùng event ID** tới `hp002.topic`, key `orders.created`. Queue `t.audit` có hai bindings cùng match.

**Đáp án:** `t.audit` nhận **2 messages** do **hai publications** độc lập, không phải 4. Nếu consumer làm business side effect, cần idempotency theo event ID. Không suy RabbitMQ tự deduplicate hai lần publish có cùng body.

## 13. Hoàn tất lab và dọn tài nguyên

Với chương trình mặc định, queues đã không còn messages nhưng **exchanges/queues/bindings** vẫn tồn tại vì khai báo `autoDelete=false`. Chế độ `--keep` cố ý giữ messages để inspect.

Nếu cần trả lab về trạng thái ban đầu, với **container chuyên dụng này** và đã xác minh không có dữ liệu/volume quan trọng:

```bash
# Chỉ xóa container lab không mount volume.
docker rm -f rmq-routing-lab
```

**Lệnh này xóa toàn bộ broker container lab, không phải chỉ ba exchanges của bài.** Kiểm tra tên container, volume và dữ liệu trước khi chạy; không áp dụng nguyên xi cho RabbitMQ production hoặc container đang được người khác dùng.

Nếu muốn giữ container và tạo lại sạch các resources `hp002.*`:

- Dùng Management UI theo **đúng vhost routing_lab** để inspect rồi xóa từng resource với owner approval.
- Không xóa hàng loạt bằng một regex rộng hoặc xóa vhost đang có queue khác.
- Không dùng `purge` để che nguyên nhân test fail khi không biết messages thuộc ai.
- Sau khi đã xác minh không cần messages, có thể chủ động tạo **vhost lab mới** để test lại.

## 14. Câu hỏi tự kiểm tra cuối bài

**Câu 1.** Direct exchange có thể gửi một publication vào hai queues không?

> **Có.** Nếu cả hai queues có binding keys bằng routing key của publication.

**Câu 2.** Fanout exchange có quan tâm routing key `"error"` hay `"info"` không?

> **Không.** Nó gửi một bản tới mỗi destination queue đã bind, bất kể routing key.

**Câu 3.** Với topic, `orders.*` có match `orders.eu.created` không?

> **Không.** `*` chỉ match đúng một từ; cần `orders.#` để match số từ biến thiên sau `orders`.

**Câu 4.** `orders.#` có match chính key `orders` không?

> **Có.** `#` match từ không đến nhiều từ.

**Câu 5.** Một queue có hai bindings match cùng một publication. Nhận mấy bản?

> **Một bản**. Hai lần publish cùng body lại là hai publications khác nhau.

**Câu 6.** Vì sao D-03 và T-05 có publisher confirm ACK nhưng không có message trong queue?

> Vì exchange đã xử lý publication nhưng không có destination match. `mandatory=true` giúp nhận `basic.return(312 NO_ROUTE)`.

**Câu 7.** `basicGet(queue, false)` yêu cầu điều gì?

> Consumer phải gửi `basicAck`/`basicNack` sau khi nhận delivery; nếu channel đóng mà chưa ACK, RabbitMQ có thể requeue message.

**Câu 8.** Sau `queueUnbind(T_AUDIT, T, "orders.*")`, key `orders.created` còn tới `t.audit` không?

> **Có**, nhờ binding `orders.created` vẫn tồn tại.

**Câu 9.** Có nên gọi `queueDeclare` hoặc `exchangeDeclare` trên mỗi `basicPublish` ở production không?

> **Không.** Quản lý topology tại startup/provisioning; data-plane hot path chỉ publish/confirm.

**Câu 10.** Vì sao phải chạy lab trong vhost riêng?

> Để tránh đụng exchange/queue thật, lỗi declare equivalence, retry/DLX hoặc xóa nhầm dữ liệu production.

## Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct, fanout, topic, default exchange và bindings.
- [RabbitMQ — Java Tutorial 3: Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-java): fanout exchange, server-named queues và broadcast.
- [RabbitMQ — Java Tutorial 4: Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchange, multiple bindings và routing keys.
- [RabbitMQ — Java Tutorial 5: Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java): `*`, `#` và nhiều bindings cùng match.
- [RabbitMQ — AMQP 0-9-1 Conformance](https://www.rabbitmq.com/docs/specification): không giao cùng publication nhiều lần vào cùng queue do nhiều bindings.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `exchangeDeclare`, `queueBind`, `queueUnbind`, `basicGet`, manual ACK và thread safety.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns trước confirm, consumer acknowledgements.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher confirms, routing safety, duplicates và retry.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI, API 15672 và kiểm tra queues/exchanges.
- [RabbitMQ — Download](https://www.rabbitmq.com/docs/download): Docker image `rabbitmq:4-management` để thực hành.
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarable exchanges, queues, bindings và RabbitAdmin.

**Ghi nhớ:** **direct so khớp chính xác**, **fanout gửi đến mọi queue đã bind**, **topic dùng `*` cho một từ và `#` cho từ không tới nhiều từ**. Exchange có thể route một publication đến nhiều queues; nhiều bindings cùng match **không làm cùng queue nhận hai bản**. Kết hợp **topology inspection + kiểm thử message body/count + publisher confirm + mandatory return** để chứng minh định tuyến đúng thay vì chỉ nhìn một log “sent”.
