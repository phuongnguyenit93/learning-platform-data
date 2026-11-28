# Topic permissions và kiểm soát routing key

## Mục tiêu học tập

Trong một hệ thống nhắn tin bất đồng bộ với **RabbitMQ**, nhiều ứng dụng có thể dùng cùng một topic exchange để phát và đăng ký sự kiện. Exchange, queue, binding và routing key giúp định tuyến linh hoạt, nhưng **khả năng định tuyến không đồng nghĩa quyền truy cập**. Nếu publisher có thể tùy ý đặt routing key, ứng dụng có thể phát sự kiện sang domain khác. Nếu consumer có thể bind mọi topic, nó có thể nhận dữ liệu không thuộc quyền sử dụng.

Bài thuộc chương **Bảo mật**, tập trung vào **topic authorisation** của RabbitMQ và cách kết hợp với quyền tài nguyên trên virtual host, Java Client hoặc Spring AMQP. Sau bài, bạn sẽ:

1. Phân biệt authentication, virtual host, `configure/write/read` trên resource và **topic permissions** trên routing key.
2. Hiểu chính xác kiểm tra quyền khi `basic.publish` tới **topic exchange**, `queue.bind` và `basic.consume` trên queue.
3. Tạo quyền bằng `rabbitmqctl set_permissions` và `set_topic_permissions` với regex **ít quyền nhất**.
4. Phân biệt regex quyền với wildcard `*` và `#` của **topic routing/binding**.
5. Cấu hình publisher chỉ phát được các routing key đã cấp, consumer chỉ bind được key hợp lệ và chỉ đọc queue của mình.
6. Thực hành kiểm thử ca **cho phép/từ chối**, xử lý `ACCESS_REFUSED`, cập nhật quyền và kiểm tra kết nối cũ.
7. Biết giới hạn của topic permissions: đây **không phải bộ lọc per-message trên queue**, không thay thế vhost isolation, TLS, schema validation, publisher confirms hay idempotency.

> **Phạm vi:** RabbitMQ **AMQP 0-9-1** với topic exchange, Java Client và Spring AMQP. Trên Spring Boot 3.x hoặc 4.0–4.1, dependency thường là `spring-boot-starter-amqp`; với Boot 4.2+, dùng `spring-boot-starter-rabbitmq` để tiếp tục dùng `RabbitTemplate` và `@RabbitListener`. Topic permissions cũng có ý nghĩa với MQTT/STOMP nhưng những protocol đó có quy tắc subscribe/authorization riêng.

## 1. Bối cảnh: nhiều ứng dụng trên một topic exchange

Giả sử có ba dịch vụ:

- **Orders Service** publish `order.created.v1` và `order.cancelled.v1`.
- **Billing Service** chỉ được đăng ký `order.created.v1` để phát hành hóa đơn.
- **Audit Service** được quyền xem nhiều loại sự kiện theo quy định nội bộ.

Các message đi qua topic exchange `commerce.events.topic` trên vhost `/commerce`. Billing sở hữu queue `billing.order-created.q` và chỉ được bind routing key `order.created.v1`.

```mermaid
flowchart LR
    P["Orders publisher<br/>orders_pub"] -->|"basic.publish<br/>order.created.v1"| X{{"commerce.events.topic<br/>type=topic"}}
    X -->|"binding: order.created.v1"| Q[("billing.order-created.q")]
    Q --> C["Billing consumer<br/>billing_consumer"]
    X -->|"binding có chủ đích"| A[("audit.events.q")]
    A --> U["Audit consumer"]
    TW["Topic WRITE regex<br/>trên exchange"] -.-> P
    TR["Topic READ regex<br/>trên binding key"] -.-> C
    RP["Resource permissions<br/>vhost/queue/exchange"] -.-> Q
```

**Mục tiêu phân quyền:**

| Tài khoản | Thao tác được phép | Thao tác phải bị từ chối |
| --- | --- | --- |
| `orders_pub` | Publish vào `commerce.events.topic` với key `order.created.v1` hoặc `order.cancelled.v1` | Publish `billing.admin.v1`, `payment.refund.v1`; tạo/xóa queue hoặc exchange |
| `billing_consumer` | Tạo queue `billing.order-created.q`, bind với key `order.created.v1`, consume queue đó | Bind `order.#`, `payment.#`; consume `audit.events.q`; publish sự kiện |
| `platform_admin` | Provision vhost/exchange/queue và quản trị permissions theo quy trình | Không dùng cho publisher/consumer runtime |

Các account ứng dụng phải có danh tính riêng, không chia sẻ `guest` hay tài khoản administrator. Cần xác định **chủ sở hữu của exchange và queue** trước khi phân quyền.

## 2. Ba lớp kiểm soát: vhost, resource và topic

```mermaid
flowchart TD
    A["Client kết nối với username/password hoặc cơ chế authn"] --> B{"Được phép vào vhost?"}
    B -->|"Không"| X["Đóng kết nối / ACCESS_REFUSED"]
    B -->|"Có"| C{"Resource permission<br/>configure / write / read?"}
    C -->|"Không"| Y["Từ chối thao tác AMQP"]
    C -->|"Có, topic exchange"| D{"Topic permission<br/>routing key / binding key?"}
    D -->|"Không"| Z["Từ chối publish/bind"]
    D -->|"Có"| E["Thao tác được phép"]
    C -->|"Không phải tình huống kiểm tra topic"| E
```

### 2.1. Authentication và virtual host

Authentication xác định **ai đang kết nối**; virtual host (`vhost`) tạo namespace logic cho exchanges, queues, bindings và quyền. Một user có thể được cấp quyền khác nhau trên các vhost khác nhau.

Ví dụ:

```text
vhost: /commerce
  commerce.events.topic
  billing.order-created.q
  audit.events.q

vhost: /finance
  payments.events.topic
  ledger.events.q
```

User có quyền trên `/commerce` **không tự động** có quyền trên `/finance`. Với dữ liệu nhạy cảm hoặc tenant cần cô lập mạnh hơn, tách vhost hoặc cluster và account thường dễ chứng minh hơn việc chỉ dựa vào routing key.

### 2.2. Resource permissions: configure, write, read

RabbitMQ dùng **ba regex trên tên tài nguyên** ở từng vhost:

| AMQP 0-9-1 operation | Quyền cần thiết | Tài nguyên |
| --- | --- | --- |
| `exchange.declare` / `exchange.delete` | `configure` | Exchange |
| `queue.declare` / `queue.delete` | `configure` | Queue |
| `basic.publish` | `write` | Exchange |
| `basic.consume` / `basic.get` | `read` | Queue |
| `queue.bind` / `queue.unbind` | `write` trên **queue đích**, `read` trên **exchange nguồn** | Hai tài nguyên |
| `exchange.bind` / `exchange.unbind` | `write` trên exchange đích, `read` trên exchange nguồn | Hai exchange |

Khi khai báo queue có dead-letter exchange, RabbitMQ có thể yêu cầu thêm `read` trên queue và `write` trên DLX. Khi dùng alternate exchange cũng có thêm kiểm tra tương ứng. Vì vậy cần xem **tất cả thao tác thực tế** mà ứng dụng và `RabbitAdmin` thực hiện khi cấp quyền.

**Ví dụ:** Billing cần bind queue `billing.order-created.q` tới `commerce.events.topic`. Nó phải có:

1. `write` resource permission trên `billing.order-created.q`;
2. `read` resource permission trên `commerce.events.topic`;
3. nếu topic permission được khai báo cho exchange, `read` **topic permission** match binding key `order.created.v1`.

`basic.consume` không đọc trực tiếp từ exchange: consumer chỉ cần `read` trên queue để nhận delivery.

### 2.3. Topic permissions: giới hạn routing key bổ sung

**Topic authorisation** được RabbitMQ kiểm tra **bổ sung** cho các thao tác với topic exchange:

- **Publish:** cần `write` resource permission trên exchange **và** `write` topic permission match **routing key của message**.
- **Bind queue/exchange:** cần resource permissions của `queue.bind`/`exchange.bind` **và** `read` topic permission match **binding routing key**, nếu topic authorization áp dụng.
- **Consume queue:** kiểm tra `read` resource permission trên queue; **không lọc lại từng message bằng topic regex** khi giao từ queue cho consumer AMQP 0-9-1.

Tài liệu RabbitMQ mô tả topic authorisation cho topic exchanges, không phải một ACL chung áp dụng trên mọi direct/fanout/headers exchange. **Đừng giả định** topic permission vẫn giới hạn publisher nếu ứng dụng được publish bằng một đường khác (default exchange, direct exchange, alternate route do kiến trúc khác).

### Các checks độc lập nhau

| Trường hợp | Resource permission | Topic permission | Kết quả |
| --- | --- | --- | --- |
| Publish vào exchange bị chặn | Không đủ `write` | Key dù được phép | **Từ chối** ngay ở resource check |
| Publish vào exchange được phép, key bị cấm | Đủ `write` | Không match `write` regex | **Từ chối** bởi topic check |
| Bind queue không có quyền | Không đủ `write` queue hoặc `read` exchange | Binding key hợp lệ | **Từ chối** bởi resource check |
| Bind queue có quyền, key bị cấm | Đủ resource permissions | Không match `read` regex | **Từ chối** bởi topic check |
| Consume queue được cấp quyền | Đủ `read` queue | Không có per-delivery topic filtering | Có thể đọc các message **đã được route vào queue** |

## 3. Đặc điểm rất quan trọng: topic permissions là cơ chế opt-in

Với **RabbitMQ internal/default authorization backend**, topic permissions là lớp kiểm soát **tùy chọn**. Khi **không có topic permissions được định nghĩa** cho trường hợp kiểm tra, broker có thể cho phép thao tác topic nếu resource permission đã cho phép. Vì vậy **không có record topic permission không đồng nghĩa mặc định từ chối**.

Điều này dễ gây lỗi cấu hình bảo mật: platform chỉ đặt resource `write` trên exchange và nghĩ rằng mọi routing key chưa có ACL sẽ bị chặn. Nếu topic-level policy chưa được định nghĩa đúng, user có thể publish những key khác cùng exchange.

**Quy trình triển khai an toàn:**

1. Xác định toàn bộ exchange loại `topic` và tất cả user có `write` hoặc `read` resource permission tương ứng.
2. Tạo **topic permission rõ ràng cho từng principal/exchange cần hạn chế** trước khi dựa vào lớp kiểm soát này.
3. Kiểm thử bằng chính tài khoản runtime, gồm cả **key phải bị cấm**; chỉ chạy một happy-path không chứng minh an toàn.
4. Sau thay đổi, xác minh broker đã áp dụng quyền cho **connection mới**; các access checks có thể được cache trên connection/channel cũ.
5. Không mở quyền resource rộng trên các exchange khác: một alternate path có thể bỏ qua kỳ vọng về topic authorization trên exchange được bảo vệ.

**Cảnh báo:** cách diễn giải trên dành cho authorization backend nội bộ. Với LDAP, OAuth 2.0, HTTP custom backend hoặc cơ chế phối hợp backends, phải đọc quy tắc của backend đang hoạt động; đừng sao chép nguyên regex nội bộ sang token scope mà không kiểm tra semantics.

## 4. Routing key và regex: hai ngôn ngữ khác nhau

RabbitMQ **topic exchange** định tuyến bằng các **segment phân tách bởi dấu chấm**:

- `*` trong **binding key** khớp **đúng một segment**.
- `#` trong **binding key** khớp **không đến nhiều segment**.
- `order.*.v1` có thể match `order.created.v1` nhưng không match `order.created.mobile.v1`.
- `order.#` rất rộng: có thể match `order.created.v1`, `order.cancelled.v1` hoặc các key khác bắt đầu bằng `order`.

Ngược lại, `rabbitmqctl set_topic_permissions` nhận **regular expression** (regex) trên chuỗi routing/binding key. Regex dùng cú pháp khác:

| Mục đích | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Topic binding chính xác | `order.created.v1` | Định tuyến message có key đúng |
| Topic binding wildcard | `order.*.v1` | Một segment giữa `order` và `v1` |
| Topic binding rộng | `order.#` | Mọi nhánh dưới `order` |
| Regex quyền key chính xác | `^order\.created\.v1$` | Chỉ chuỗi `order.created.v1` |
| Regex quyền hai key | `^order\.(created|cancelled)\.v1$` | Chỉ hai loại sự kiện v1 |
| Regex quyền theo tenant | `^tenant42\.order\.[a-z]+\.v1$` | Key kiểu `tenant42.order.created.v1` |

Ví dụ cuối minh họa việc escape dấu chấm trước `v1`: phải viết `\.v1`, không viết `\v1` (escape đặc biệt, không phải dấu chấm). Regex có thể trình bày như sau:

```regex
^tenant42\.order\.[a-z]+\.v1$
```

**Luôn anchor** cả đầu (`^`) và cuối (`$`) nếu muốn chỉ một key hoặc một danh sách key xác định. Nếu chỉ dùng `order.created` trong regex, dấu chấm có thể match ký tự bất kỳ và regex có thể match một chuỗi chứa thêm prefix/suffix không mong muốn.

### Regex quyền read có match binding key dạng wildcard không?

Có một điểm rất dễ nhầm trong AMQP 0-9-1: khi **tạo binding tới topic exchange**, broker kiểm tra topic permission trên **chuỗi binding key được yêu cầu**.

Ví dụ consumer có topic `read`:

```text
^order\.created\.v1$
```

| Binding key consumer muốn thêm | Match regex quyền? | Kết luận |
| --- | --- | --- |
| `order.created.v1` | Có | Được phép nếu resource permissions cũng đủ |
| `order.cancelled.v1` | Không | Bị từ chối |
| `order.*.v1` | Không | Bị từ chối, dù wildcard có thể match `order.created.v1` khi route |
| `order.#` | Không | Bị từ chối |
| `payment.refund.v1` | Không | Bị từ chối |

Đây là hai bước khác nhau: **authorization khi khai báo binding** dùng regex; **routing khi message đi qua exchange** dùng topic wildcard. Nếu chỉ muốn subscriber nhận một event, đừng cấp quyền cho `order.#` rồi hy vọng server sẽ lọc lại những message ngoài phạm vi bằng regex trên delivery.

### Phân biệt deny regex với key rỗng

`^$` là regex không match **tên tài nguyên bình thường** vì resource names không rỗng, nên được dùng để không cấp quyền trên resource. Nhưng **routing key rỗng có thể hợp lệ** trong AMQP; khi cần từ chối **mọi topic key**, dùng một regex **không thể match**, ví dụ `a^` (ký tự `a` không thể đứng trước mốc bắt đầu chuỗi), thay vì vô tình cấp quyền cho empty routing key bằng `^$`.

Trong bài này:

- `^$` chỉ dùng ở resource permission để không cấp configure/write/read trên tài nguyên nào.
- `a^` dùng cho **topic write/read** khi muốn không cho phép bất kỳ routing key nào.

## 5. Bài lab: phân quyền publisher và consumer

### 5.1. Chuẩn bị bằng tài khoản quản trị

Giả sử người vận hành đã tạo:

```text
vhost: /commerce
topic exchange: commerce.events.topic (durable, type=topic)
publisher user: orders_pub
consumer user: billing_consumer
queue do consumer sở hữu: billing.order-created.q
```

Các tên ở đây chỉ để minh họa; chỉ chạy trên **RabbitMQ lab**, không sửa quyền production tùy tiện. Nếu chưa có tài khoản/vhost, tạo chúng bằng quy trình IAM/secrets của tổ chức và lưu credential trong secret store. Tránh đưa password trực tiếp vào shell history hoặc tài liệu source control.

Tạo vhost bằng CLI nếu phù hợp môi trường lab:

```bash
rabbitmqctl add_vhost /commerce
```

Lệnh này chỉ cần chạy khi vhost chưa tồn tại. Tài khoản quản trị hoặc một bước provisioning riêng phải khai báo exchange `commerce.events.topic` trước khi publisher chạy. Trên RabbitMQ có tên vhost bắt đầu bằng `/`, khi dùng HTTP Management API cần **URL-encode** vhost (`/commerce` thành `%2Fcommerce`).

### 5.2. Resource permissions cho publisher

Publisher chỉ cần quyền `write` trên exchange. Không cấp quyền `configure` exchange hoặc queue, và không cấp `read` queue:

```bash
rabbitmqctl set_permissions -p /commerce orders_pub \
  '^$' \
  '^commerce\.events\.topic$' \
  '^$'
```

Thứ tự tham số của `set_permissions` là **configure → write → read**. Nếu nhầm thứ tự, bạn có thể vô tình cho phép publish/consume hoặc không cho ứng dụng chạy.

### 5.3. Topic write permissions cho publisher

Cho phép chỉ hai routing key của domain Orders:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  orders_pub commerce.events.topic \
  '^order\.(created|cancelled)\.v1$' \
  'a^'
```

Thứ tự tham số `set_topic_permissions` là **user → exchange → write regex → read regex** (sau tùy chọn vhost). Lệnh không có một tham số `configure` ở tầng topic. Quyền `configure` luôn thuộc tầng resource.

Kết quả mong muốn:

| Publish | Resource `write` exchange | Topic `write` | Kết quả |
| --- | --- | --- | --- |
| `order.created.v1` | Có | Match | Cho phép |
| `order.cancelled.v1` | Có | Match | Cho phép |
| `order.updated.v1` | Có | Không match | Từ chối |
| `payment.refund.v1` | Có | Không match | Từ chối |
| Cùng key vào một exchange khác | Exchange khác không match resource `write` | Không quan trọng | Từ chối |

### 5.4. Resource permissions cho consumer

Billing cần:

- `configure` queue của mình để khai báo khi triển khai;
- `write` queue của mình để `queue.bind`;
- `read` queue của mình để `basic.consume`;
- `read` shared exchange để `queue.bind`.

```bash
rabbitmqctl set_permissions -p /commerce billing_consumer \
  '^billing\.order-created\.q$' \
  '^billing\.order-created\.q$' \
  '^(billing\.order-created\.q|commerce\.events\.topic)$'
```

Nếu đội platform/IaC quản lý luôn việc declare/bind topology, consumer runtime có thể được cấp quyền hẹp hơn; khi đó **đừng để `RabbitAdmin` tiếp tục tự declare/bind bằng account chỉ có quyền consume**, nếu không startup có thể bị `ACCESS_REFUSED`.

### 5.5. Topic read permissions cho consumer

Billing chỉ được bind `order.created.v1`, không được bind pattern rộng:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  billing_consumer commerce.events.topic \
  'a^' \
  '^order\.created\.v1$'
```

Quyền topic `read` trên exchange ở đây là điều kiện để **đăng ký binding key**, không phải quyền consume từ exchange. Quyền `read` resource **trên queue** vẫn cần cho thao tác consume.

### 5.6. Xem lại quyền đã cấp

```bash
# Resource permissions trong vhost /commerce:
rabbitmqctl list_permissions -p /commerce

# Topic permissions trong vhost /commerce:
rabbitmqctl list_topic_permissions -p /commerce

# Tổng hợp quyền của từng user trên các vhost:
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_user_topic_permissions orders_pub
rabbitmqctl list_user_permissions billing_consumer
rabbitmqctl list_user_topic_permissions billing_consumer
```

**Không chỉ xem kết quả lệnh:** cần thực hiện cả **positive tests** và **negative tests** bằng chính credentials của application, tốt nhất trên kết nối mới sau khi thay đổi permissions.

## 6. Java Client: kiểm tra publish được phép hoặc bị từ chối

Java Client dùng `com.rabbitmq.client.ConnectionFactory` và `Channel.basicPublish`. Ví dụ publisher gửi event hợp lệ:

```java
package com.example.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public final class AllowedTopicPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/commerce");
        factory.setUsername("orders_pub");
        factory.setPassword(
                System.getenv("RABBITMQ_ORDERS_PUB_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Exchange do platform provision; publisher không declare.
            String exchange = "commerce.events.topic";
            String routingKey = "order.created.v1";
            byte[] body = "OrderCreated:DH-42"
                    .getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    routingKey,
                    true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Publish accepted by broker");
        }
    }
}
```

Đây là **ví dụ tích cực**. Dùng `RABBITMQ_ORDERS_PUB_PASSWORD` từ môi trường lab/secret injection, không hardcode mật khẩu; production phải bổ sung TLS và hạn chế exposure credential. Trên cluster, dùng hostname thật, cấu hình certificate và vhost phù hợp.

**Kiểm thử âm:** thay routing key thành `payment.refund.v1` trên một **channel lab riêng**.

```java
// Chỉ dùng trong kiểm thử quyền, không trong producer production.
channel.basicPublish(
        "commerce.events.topic",
        "payment.refund.v1",
        true,
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        "test-deny".getBytes(StandardCharsets.UTF_8));
```

RabbitMQ có thể trả lỗi `ACCESS_REFUSED` và **đóng channel** khi topic write permission bị vi phạm. Vì AMQP publish là thao tác bất đồng bộ, `basicPublish(...)` **không bắt buộc ném exception ngay trong chính lời gọi**; lỗi có thể xuất hiện khi chờ confirm, qua shutdown listener hoặc ở thao tác channel kế tiếp.

Khi test negative case:

1. Tạo **connection/channel riêng** chỉ cho ca bị cấm.
2. Gắn `ShutdownListener`/quan sát `ShutdownSignalException` hoặc đợi channel đóng với deadline.
3. Kiểm tra broker log có `access_refused` cho user/vhost/exchange/routing key.
4. Xác minh queue đích **không nhận** message từ publish bị cấm.
5. **Không tái sử dụng** channel đã bị broker đóng cho các assertion tiếp theo.

Đừng chỉ assert `basicPublish(...)` không ném exception rồi kết luận quyền đã hoạt động.

## 7. Spring Boot: tách cấu hình publisher và consumer

### 7.1. Dependency theo phiên bản

Trên Spring Boot **3.x hoặc 4.0–4.1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Trên Spring Boot **4.2+**, với RabbitMQ classic **AMQP 0-9-1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Để Spring Boot parent/BOM quản lý phiên bản Spring AMQP, RabbitMQ Java Client và dependencies liên quan. Topic authorization hoạt động **ở broker**, không phải annotation để Spring tự động phân quyền thay RabbitMQ.

### 7.2. Cấu hình publisher

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: /commerce
    username: ${RABBITMQ_USERNAME:orders_pub}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Lưu ý: `spring.rabbitmq.*` chỉ cấu hình kết nối và publisher confirms/returns. **Không có property Java client `allowed-routing-keys` nào thay thế broker topic permissions**. Nếu ứng dụng tự validate routing key trước khi publish, đó chỉ là một lớp kiểm tra bổ sung.

### 7.3. Publisher chỉ biết exchange và routing key

```java
package com.example.security;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private static final String EXCHANGE =
            "commerce.events.topic";
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String payload) {
        rabbitTemplate.convertAndSend(
                EXCHANGE,
                "order.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Không có bean `TopicExchange` hoặc `Queue` trong publisher vì tài khoản `orders_pub` không có `configure`. Nếu code có `@Configuration` tự động declare exchange, `RabbitAdmin` có thể gặp `ACCESS_REFUSED` khi startup, cho dù lệnh publish của user hợp lệ.

`RabbitTemplate.convertAndSend(...)` trả về bình thường không chứng minh broker đã ACK hoặc message đã route; khi cần delivery đáng tin cậy, kiểm tra **correlated confirms + mandatory returns** và lưu business event trong outbox. Vi phạm topic permission thường làm channel lỗi, không phải một `basic.return(NO_ROUTE)` thông thường.

### 7.4. Cấu hình consumer và queue riêng

Consumer Spring Boot dùng **account khác**:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: /commerce
    username: ${RABBITMQ_USERNAME:billing_consumer}
    password: ${RABBITMQ_PASSWORD}
```

Queue và binding của Billing:

```java
package com.example.security;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    public static final String QUEUE =
            "billing.order-created.q";
    public static final String EXCHANGE =
            "commerce.events.topic";

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding() {
        // Tạo binding theo tên exchange, không tạo bean TopicExchange
        // trong service không sở hữu tài nguyên dùng chung.
        return new Binding(
                QUEUE,
                Binding.DestinationType.QUEUE,
                EXCHANGE,
                "order.created.v1",
                null);
    }
}
```

Listener:

```java
package com.example.security;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    @RabbitListener(queues = BillingTopology.QUEUE)
    public void onCreated(String payload) {
        // Validate payload; xử lý idempotent theo business event ID.
        System.out.println("Billing received: " + payload);
    }
}
```

Với `RabbitAdmin` mặc định bật dynamic declaration, Billing có thể khai báo queue và binding do nó sở hữu. Exchange phải tồn tại trước; nếu không, khai báo binding sẽ thất bại. **Không import cấu hình bean tạo lại exchange chung** sang Billing, vì user không có quyền `configure` exchange.

Nếu đội platform tạo luôn queue và binding bằng IaC, runtime Billing có thể chỉ cần `read` queue và không cần thêm quyền declare/bind; khi đó phải tắt hoặc hạn chế auto-declaration đúng cách để ứng dụng không tự phát lệnh bị từ chối.

## 8. Kiểm thử positive và negative cases

Một cấu hình quyền chỉ đáng tin khi có **kiểm thử âm**. Chỉ gửi `order.created.v1` thành công không chứng minh user không thể gửi `payment.refund.v1`.

### Ma trận kiểm thử ứng dụng

| Tài khoản | Thử nghiệm | Kết quả mong muốn | Loại quyền liên quan |
| --- | --- | --- | --- |
| `orders_pub` | Publish `order.created.v1` vào `commerce.events.topic` | **Cho phép** | Resource `write` + topic `write` |
| `orders_pub` | Publish `order.cancelled.v1` | **Cho phép** | Topic `write` |
| `orders_pub` | Publish `order.updated.v1` | **Từ chối** | Topic `write` |
| `orders_pub` | Publish `payment.refund.v1` | **Từ chối** | Topic `write` |
| `orders_pub` | Declare `commerce.events.topic` | **Từ chối** | Resource `configure` |
| `orders_pub` | Basic.consume `billing.order-created.q` | **Từ chối** | Resource `read` queue |
| `billing_consumer` | Declare queue `billing.order-created.q` | **Cho phép** | Resource `configure` queue |
| `billing_consumer` | Bind key `order.created.v1` | **Cho phép** | Resource `write` queue + `read` exchange + topic `read` |
| `billing_consumer` | Bind `order.#` hoặc `order.*.v1` | **Từ chối** | Topic `read` regex |
| `billing_consumer` | Bind `payment.refund.v1` | **Từ chối** | Topic `read` regex |
| `billing_consumer` | Consume `billing.order-created.q` | **Cho phép** | Resource `read` queue |
| `billing_consumer` | Consume `audit.events.q` | **Từ chối** | Resource `read` queue |
| `billing_consumer` | Publish vào `commerce.events.topic` | **Từ chối** | Resource `write` exchange |

### Test binding bị cấm bằng Java Client

Với tài khoản `billing_consumer`, dùng channel **tách biệt** cho từng case:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;

ConnectionFactory cf = new ConnectionFactory();
cf.setHost("localhost");
cf.setVirtualHost("/commerce");
cf.setUsername("billing_consumer");
cf.setPassword(System.getenv("RABBITMQ_BILLING_PASSWORD"));

try (Connection conn = cf.newConnection();
     Channel channel = conn.createChannel()) {

    // Queue và exchange đã được platform/Billing provision phù hợp.
    channel.queueBind(
            "billing.order-created.q",
            "commerce.events.topic",
            "order.created.v1"); // expected: allowed
}

try (Connection conn = cf.newConnection();
     Channel forbidden = conn.createChannel()) {

    // Expected: channel-level ACCESS_REFUSED.
    // Không sử dụng connection/channel này cho positive assertions.
    forbidden.queueBind(
            "billing.order-created.q",
            "commerce.events.topic",
            "order.#");
}
catch (IOException expectedDenial) {
    System.out.println("Binding denied: " + expectedDenial);
}
```

Đoạn trên minh họa test sequence, không phải class Java hoàn chỉnh độc lập. Trong JUnit, hãy assert exception/ShutdownSignal theo loại client và phiên bản; kiểm tra broker logs để xác minh **ACCESS_REFUSED** thực sự đến từ topic permission, không phải lỗi queue hoặc exchange chưa tồn tại.

Với topic regex hiện tại, `order.created.v1` được phép, còn `order.#` bị từ chối dù routing wildcard này có thể match nhiều key. **Không dùng một binding rộng có sẵn từ trước** để “lách” xác minh: hãy kiểm tra danh sách binding thực tế trong broker lab.

### Lưu ý về trạng thái broker sau negative tests

AMQP protocol errors thường **đóng channel**, đôi khi làm Spring listener container hoặc `RabbitAdmin` thử reconnect/redeclare liên tục. Nếu test âm nằm trong cùng application context với test bình thường, một channel đóng có thể ảnh hưởng kết quả không mong muốn.

- Test permission deny trên **connection/channel riêng** hoặc test application instance riêng.
- Không gọi tiếp `basicAck`, `queueBind` hoặc `basicPublish` trên channel đã đóng.
- Dùng bounded wait khi phát hiện lỗi bất đồng bộ; không khẳng định denial chắc chắn được ném ngay ở dòng `basicPublish`.
- Không retry nóng một lỗi **ACCESS_REFUSED**; đó là lỗi quyền hoặc cấu hình, không phải network failure tạm thời.

## 9. Topic permission không phải bộ lọc từng delivery

Giả sử platform vô tình tạo sẵn queue `billing.order-created.q` với binding **quá rộng** `order.#` bằng tài khoản admin, sau đó chỉ cấp Billing topic `read` là `^order\.created\.v1$`. Billing vẫn có **resource `read` trên queue**, nên nó có thể consume **mọi message đã được route vào queue** bởi binding quá rộng.

```mermaid
flowchart LR
    A["Publisher order.cancelled.v1"] --> X{{"commerce.events.topic"}}
    X -->|"Binding order.#<br/>tạo sẵn bởi admin"| Q[("billing.order-created.q")]
    Q -->|"basic.consume dựa trên read queue"| C["Billing consumer"]
    ACL["Topic read regex<br/>^order\\.created\\.v1$"] -.->|"Không lọc delivery"| C
```

**Bài học:** topic permission hạn chế **user tạo mới binding**, nhưng không tự bảo đảm queue không có binding được tạo bởi một user khác. Sau khi cấp quyền:

1. Liệt kê tất cả binding hiện hữu của queue.
2. Xóa/sửa những binding không thuộc contract bằng tài khoản có quyền và quy trình thay đổi được phê duyệt.
3. Không chia sẻ một queue giữa các domain tin cậy khác nhau; consumer nào có quyền đọc queue sẽ nhận được nội dung đã được route vào queue.
4. Đặt owner cho queue và hạn chế `configure/write` trên queue để user khác không thể bind thêm.
5. Kết hợp schema/data classification và vhost isolation cho dữ liệu cần phân vùng chặt.

Không suy diễn `read topic permission` là một **per-message authorization filter** của `@RabbitListener`.

### Topic permissions chỉ áp dụng đúng đường đi của topic exchange

Một publisher được cấp `write` trên **default/direct exchange** có thể đưa message vào queue qua routing riêng của exchange đó nếu resource permission cho phép. Topic ACL trên `commerce.events.topic` không tự phủ lên mọi đường khác.

Vì thế cần:

- Kiểm tra mọi exchange mà user có quyền publish.
- Kiểm tra những bindings khác đang dẫn vào queue.
- Không cấp `write=.*` toàn vhost rồi kỳ vọng topic ACL ở một exchange là đủ.
- Giới hạn quyền theo **vhost, resource, topic key và danh tính runtime** đồng thời.

## 10. Topic permissions khác với policies và broker topology

| Cơ chế | Áp dụng trên | Mục đích |
| --- | --- | --- |
| User/vhost authentication | Kết nối | Xác định danh tính và namespace |
| Resource permissions | Tên exchange/queue | Cho phép tạo, ghi, đọc tài nguyên |
| Topic permissions | Routing/binding key trên topic exchange | Giới hạn miền key user được publish/bind |
| Queue policy | Queue match regex | TTL, DLX, max-length, overflow, retry-related behavior |
| Publisher confirms/returns | Publish attempt | Phát hiện broker ACK/NACK, routing failure |
| Consumer ACK/NACK | Delivery | Kết thúc, requeue hoặc dead-letter message |
| Schema validation | Nội dung payload | Kiểm tra cấu trúc, phiên bản và dữ liệu nghiệp vụ |
| Idempotency/outbox | Business event/DB | Tránh side effect trùng và mất event khi retry |

**Không nhầm** `rabbitmqctl set_topic_permissions` với `rabbitmqctl set_policy`: một bên là **authorization**, một bên là **behavior/resource policy**. Queue policy không hạn chế user được publish routing key nào; topic permission không điều khiển message TTL hay DLX.

## 11. Quyền topic trong Management UI và HTTP API

RabbitMQ Management HTTP API có endpoints cho resource và topic permissions. Ví dụ:

```text
GET /api/permissions
GET /api/permissions/{vhost}/{user}
GET /api/topic-permissions
GET /api/topic-permissions/{vhost}/{user}
GET /api/users/{user}/topic-permissions
```

Với vhost `/commerce`, đường dẫn API phải dùng URL encoding:

```bash
# Chỉ là ví dụ read-only trên broker lab có Management API.
# Auth dùng account quản trị có quyền xem permissions.
curl -u "$RABBITMQ_MGMT_USER:$RABBITMQ_MGMT_PASSWORD" \
  'http://localhost:15672/api/topic-permissions/%2Fcommerce/orders_pub'
```

API `PUT /api/topic-permissions/{vhost}/{user}` có schema JSON riêng; ở một số phiên bản tài liệu API yêu cầu trường `exchange`, `write`, `read` và `configure`. CLI `set_topic_permissions` **chỉ yêu cầu `write` và `read` regex**, không có `configure` trên topic. **Không tự ánh xạ nhầm** giữa payload HTTP API và thứ tự tham số CLI; dùng tài liệu đúng version và xác minh lại bằng `list_topic_permissions`.

**Quản lý quyền bằng IaC** là lựa chọn phù hợp để version và review các thay đổi. Khi triển khai quyền từ definitions hoặc automation, lưu cả resource permissions và topic permissions; kiểm tra drift và negative test sau rollout.

## 12. Thay đổi và thu hồi quyền khi ứng dụng đang chạy

RabbitMQ có thể **cache kết quả authorization** theo connection hoặc channel. Vì vậy thay đổi `set_permissions` hoặc `set_topic_permissions` **không nhất thiết tác động ngay đến mọi channel hiện hữu**.

Một quy trình an toàn khi thu hồi quyền:

1. Thống kê các connection của user và tác vụ đang in-flight; đánh giá nhu cầu không gián đoạn.
2. Sửa ACL trong môi trường staging, chạy positive/negative tests bằng **connection mới**.
3. Cập nhật production permissions theo kế hoạch; ghi audit log của người thực hiện và thay đổi regex.
4. **Chủ động yêu cầu ứng dụng reconnect** hoặc đóng connection của user nếu phải cưỡng chế ngay, theo runbook vận hành.
5. Sau reconnect, thử publish/bind vào key được phép và key bị cấm; xác minh logs/metrics.
6. Thu hồi quyền hoặc xóa user đã không còn sử dụng; không để account cũ tồn tại với password dùng chung.

RabbitMQ khuyến nghị **xóa user** khi cần thu hồi toàn bộ quyền ngay, vì connection thuộc user bị xóa sẽ đóng. Nếu chỉ sửa permission record, cache có thể khiến hiệu lực trễ. Khi ứng dụng đang chạy publisher/consumer quan trọng, cần phối hợp kế hoạch rollback và kết nối lại để không gây mất message.

### Thu hồi topic permission

```bash
# Xóa topic permissions cho exchange này trên vhost /commerce.
# CHỈ dùng trong lab hoặc theo runbook đã phê duyệt.
rabbitmqctl clear_topic_permissions -p /commerce \
  orders_pub commerce.events.topic

# Kiểm tra lại mọi topic permission trong vhost.
rabbitmqctl list_topic_permissions -p /commerce
```

**Cực kỳ quan trọng:** trên internal/default auth backend, **xóa topic permission entry có thể đưa exchange trở về trạng thái không áp topic authorization cho user**, thay vì tạo “deny all”. Nếu cần **cấm toàn bộ topic keys** nhưng vẫn giữ account/resource permission, đặt **explicit non-matching regex** như `a^` cho `write/read` và kiểm thử âm trên connection mới; không dùng `clear_topic_permissions` như biện pháp “deny”.

Nếu cần cắt quyền hoàn toàn, thu hồi `write` resource permission trên exchange hoặc xóa user theo quy trình phù hợp. Cả hai thao tác cần xét authorization cache và ảnh hưởng tới connection hiện hành.

## 13. Biến trong topic permission và multi-tenant

RabbitMQ internal authorization backend hỗ trợ **variable expansion** trong regex topic permissions:

- `{username}` — username đang kết nối;
- `{vhost}` — tên virtual host;
- `{client_id}` — chỉ áp dụng trong trường hợp **MQTT**.

Ví dụ tenant-specific topic key có tiền tố username:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  tenant42 commerce.events.topic \
  '^{username}\.order\.(created|cancelled)\.v1$' \
  '^{username}\.order\.created\.v1$'
```

Khi user `tenant42` kết nối, pattern được mở rộng thành các key có tiền tố `tenant42`. Đây là cách giảm số cấu hình lặp lại cho nhiều tài khoản **khi schema topic được chuẩn hóa từ đầu**.

Những giới hạn cần nhớ:

1. Biến không tự cấp vhost/resource permissions; vẫn phải cấp đúng tên exchange và queue.
2. Pattern trên là regex, nên phải escape `\.` nếu dấu chấm là separator thật.
3. Không dùng `{client_id}` như claim mặc định của AMQP 0-9-1.
4. Nếu tenant có dữ liệu nhạy cảm, chỉ dựa vào prefix username vẫn chưa thay thế vhost separation và kiểm tra tất cả bindings của queue.
5. Với backend OAuth 2.0/LDAP/HTTP, quy tắc token scope và variable expansion có thể khác; cần kiểm tra tài liệu backend.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| User publish key ngoài danh sách mà không bị từ chối | Chưa đặt topic permission hoặc đi qua exchange khác | Kiểm tra `list_topic_permissions`, resource `write` và exchange type |
| Có resource `write` nhưng publish đúng exchange bị `ACCESS_REFUSED` | Topic `write` regex không match key | So sánh key thực tế, regex anchors, escaping và vhost |
| Billing không bind được dù có `configure` queue | `queue.bind` cần `write` queue, `read` exchange và topic `read` | Cấp đúng ba điều kiện, không mở `.*` |
| Binding `order.created.v1` được, `order.#` bị từ chối | Topic regex read match **binding key literal** | Đây là hành vi bảo mật mong muốn |
| Consumer vẫn đọc `order.cancelled.v1` | Queue có binding khác quá rộng tạo bởi admin | Audit `list_bindings`, xóa binding dư, bảo vệ ownership queue |
| `set_topic_permissions` không có hiệu lực ngay | Connection/channel còn cache kết quả cũ | Reconnect có kiểm soát và test âm lại |
| Clear topic permission lại làm user có quyền rộng hơn | Internal backend topic auth là opt-in | Dùng explicit deny regex hoặc thu hồi resource permission |
| Regex `order.created` match quá rộng | Dấu `.` không được escape, thiếu `^`/`$` | Dùng `^order\.created$` |
| User có quyền `read` queue nhưng không vào được vhost | Không có quyền vhost/đăng nhập sai | Kiểm tra authn, vhost và credentials |
| Spring Boot startup lỗi declare exchange | Service import bean `TopicExchange` nhưng user thiếu `configure` | Tách shared topology provisioning khỏi runtime |
| `RabbitTemplate` không báo lỗi ngay dù publish bị cấm | Publish bất đồng bộ, channel đóng sau lệnh | Theo dõi shutdown/confirm và broker logs |
| Đăng nhập Management UI được nhưng AMQP publish bị cấm | UI tags không thay thế resource/topic permissions | Kiểm tra cả UI tags, vhost ACL và protocol permissions |
| Topic key hợp lệ nhưng message không tới queue | Binding/queue vắng, consumer không chạy, return routing | Kiểm tra topology và publisher returns; đừng nhầm ACL với routing |

## 15. Bài thực hành

**Bài 1 — Tạo least-privilege publisher.** Tạo user `orders_pub` trên vhost lab, cấp resource `write` đúng `commerce.events.topic` và topic `write` đúng hai key Orders v1. Publish ba event, trong đó có một key bị cấm; xác nhận chỉ hai event được phép.

**Bài 2 — Resource deny trước topic check.** Tạm bỏ `write` resource trên exchange của user trong lab nhưng giữ topic regex. Publish một key hợp lệ và xác định request bị từ chối tại tầng resource.

**Bài 3 — Binding wildcard bị cấm.** Với `billing_consumer`, bind `order.created.v1` rồi thử `order.*.v1` và `order.#` trên channel riêng. Giải thích khác biệt giữa topic wildcard và regex ACL.

**Bài 4 — Queue binding có sẵn do admin.** Admin bind `order.#` vào queue Billing trong môi trường lab. Billing được phép consume queue nhưng topic read regex chỉ là `order.created.v1`. Gửi `order.cancelled.v1` và quan sát rằng **topic permission không lọc delivery đã route vào queue**. Gỡ binding rộng sau bài tập.

**Bài 5 — Không có topic entry.** Trong lab, xóa topic permission của `orders_pub` nhưng vẫn giữ resource `write` exchange. Kiểm chứng rằng internal backend có thể cho phép key khác; sau đó phục hồi explicit ACL. Không chạy thử điều này trên production.

**Bài 6 — Biến username.** Dùng user `tenant42` và regex `^{username}\.order\.created\.v1$`. Thử publish key `tenant42.order.created.v1` và `tenant99.order.created.v1` để kiểm tra cách expand biến.

**Bài 7 — Reconnect sau khi sửa quyền.** Dùng một AMQP connection giữ lâu trong lab. Sửa topic permissions, so sánh hành vi trước và sau khi reconnect, ghi nhận lý do không được dựa vào thay ACL như cơ chế ngắt quyền lập tức.

**Bài 8 — Spring Boot producer/consumer độc lập.** Chạy hai ứng dụng dùng hai credentials. Producer chỉ publish, consumer chỉ declare/bind queue của mình. Đảm bảo `RabbitAdmin` không cố tạo exchange chung trong runtime bị giới hạn.

**Bài 9 — Kiểm tra đường publish khác.** Liệt kê mọi exchange mà publisher có resource `write`. Thử một route hợp lệ trên exchange khác được cố ý cấu hình trong lab, và giải thích vì sao ACL của một topic exchange không bảo vệ toàn vhost.

**Bài 10 — Audit và CI.** Thiết kế bảng test matrix có cả positive/negative operations chạy bằng credentials runtime. Mỗi lỗi ACL dùng channel riêng; thu broker log, tránh leak password và khôi phục quyền sau test.

### Checklist hoàn thành

- [ ] Có vhost và account riêng cho publisher, consumer, platform.
- [ ] Resource `configure/write/read` được cấp đúng **tài nguyên và thao tác**, không dùng `.*` không có lý do.
- [ ] Topic `write` giới hạn key publish; topic `read` giới hạn key binding.
- [ ] Kiểm thử cả **key được phép** lẫn **key bị cấm** bằng connection mới.
- [ ] Phân biệt regex ACL và wildcard routing `*`/`#`.
- [ ] Không dựa vào topic ACL làm per-message filter của queue.
- [ ] Audit tất cả binding hiện hữu, không chỉ các binding do runtime user vừa tạo.
- [ ] Kiểm soát quyền publish trên **mọi exchange có thể đi tới queue nhạy cảm**.
- [ ] Xử lý `ACCESS_REFUSED` và channel shutdown đúng cách, không retry nóng.
- [ ] Lưu cấu hình ACL trong IaC, kiểm tra drift và kế hoạch thu hồi/reconnect.
- [ ] Bảo vệ credentials/TLS, không ghi secret vào code/log.
- [ ] Kết hợp routing checks với schema validation, confirms, retry/DLQ và idempotency.

## Câu hỏi tự kiểm tra

1. Vì sao resource `write` trên một topic exchange chưa đủ để giới hạn routing key được publish?
2. RabbitMQ kiểm tra những quyền nào khi `queue.bind` từ topic exchange sang queue Billing?
3. Với AMQP 0-9-1, vì sao topic `read` không ngăn consumer đọc message đã được route vào queue bởi binding của admin?
4. `order.#` trong binding khác `^order\..*$` trong regex permission như thế nào?
5. Nếu publisher chỉ được `^order\.created\.v1$`, publish `order.cancelled.v1` có được phép không?
6. Vì sao không nên dùng `clear_topic_permissions` như một lệnh “deny everything” ở internal backend?
7. Vì sao `^$` là cách chặn tên tài nguyên nhưng có thể không an toàn nếu định dùng để chặn mọi routing key?
8. Điều gì xảy ra nếu Spring Boot tự declare shared exchange bằng runtime user không có quyền `configure`?
9. Publisher bị `ACCESS_REFUSED` khi `basicPublish`. Vì sao exception có thể đến bất đồng bộ?
10. Vì sao cần reconnect/cắt connection khi thu hồi quyền cần hiệu lực ngay?
11. Có thể dùng `{client_id}` như biến xác thực định danh tenant trong AMQP 0-9-1 không?
12. Những lớp bảo vệ nào bổ sung cho topic permissions khi queue chứa dữ liệu nhạy cảm?

## Tài liệu tham khảo

- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — rabbitmqctl: set_permissions, set_topic_permissions và các lệnh liệt kê](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Management HTTP API: topic-permissions](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Exchanges, topic routing và bindings](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — OAuth 2.0 Authorization Examples](https://www.rabbitmq.com/docs/oauth2-examples)
- [Spring AMQP — Configuring the Broker: RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
