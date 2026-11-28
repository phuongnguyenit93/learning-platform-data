# Durable, auto-delete và internal ở cấp exchange trong RabbitMQ

## 1. Vì sao cần hiểu ba thuộc tính này?

Trong mô hình nhắn tin bất đồng bộ, **publisher** phát thông điệp tới **exchange**; RabbitMQ dựa trên các **binding** để định tuyến thông điệp tới queue; **consumer** nhận và xử lý từ queue. Khi khai báo một exchange, ngoài tên và loại (direct, topic, fanout, headers), ứng dụng còn quyết định ba thuộc tính:

- **`durable`:** Định nghĩa exchange có được giữ lại khi broker khởi động lại hay không?
- **`auto-delete`:** Broker có tự xóa exchange sau khi không còn binding ở phía nguồn hay không?
- **`internal`:** Client có được publish trực tiếp tới exchange này hay phải đưa thông điệp vào qua một exchange khác?

Ba thuộc tính này là **ba chiều độc lập**: một exchange có thể đồng thời `durable=true` và `autoDelete=true`; một exchange `internal=true` vẫn có thể `durable=true`.

Bài thuộc chương **Exchange** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Sau bài này, bạn sẽ có thể:

1. Đọc đúng các tham số khi khai báo exchange bằng RabbitMQ Java client hoặc Spring AMQP.
2. Phân biệt độ bền của **exchange**, **binding**, **queue** và **message**.
3. Dự đoán chính xác thời điểm một exchange `auto-delete` biến mất.
4. Thiết kế tuyến `public exchange → internal exchange → queue` và xử lý lỗi publish sai đích.
5. Quan sát, kiểm tra vòng đời exchange trước/sau restart, unbind, xóa queue.
6. Liên hệ việc tổ chức exchange với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, quyền truy cập và vận hành cụm.

> **Phạm vi giao thức:** Các ví dụ dùng AMQP 0-9-1, RabbitMQ Java client và Spring AMQP. Exchange-to-exchange binding là phần mở rộng do RabbitMQ hỗ trợ. Không áp dụng nguyên xi cách khai báo này cho AMQP 1.0, MQTT, STOMP hoặc RabbitMQ Streams.

## 2. Exchange làm gì, lưu trữ ở đâu?

Exchange là thành phần **định tuyến**, còn queue là thành phần **giữ và phân phối message**. Một exchange có thể chuyển một publish tới không, một hoặc nhiều queue, phụ thuộc loại exchange, routing key, headers và các binding hiện có.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"exchange=orders.events<br/>routingKey=orders.created"| E["Exchange<br/>orders.events"]
    E -->|"binding orders.created"| B["billing.orders.q"]
    E -->|"binding orders.created"| A["audit.orders.q"]
    B --> C["Billing Consumer"]
    A --> D["Audit Consumer"]
```

Khi message đã được route vào một queue, exchange **không giữ một bản message riêng để consumer đọc lại**. Vì vậy:

- `durable=true` trên exchange chỉ nói về việc giữ **định nghĩa exchange** qua restart; không làm message tự động bền vững.
- Binding là quy tắc kết nối exchange và queue hoặc exchange khác. Tính bền vững của binding phụ thuộc độ bền của **nguồn và đích**.
- Để giữ message qua restart thường còn cần **queue bền vững**, **message persistent**, **publisher confirms** và cấu hình lưu trữ phù hợp.
- `internal=true` chỉ chặn một cách **publish trực tiếp** vào exchange; không biến exchange thành kho lưu message hay thành quyền bảo mật riêng.
- `autoDelete=true` điều khiển **vòng đời exchange** dựa trên binding, không theo số message Ready/Unacked.

### Bảng so sánh nhanh

| Thuộc tính | `true` nghĩa là | `false` nghĩa là | Không đồng nghĩa với |
| --- | --- | --- | --- |
| `durable` | Exchange được giữ qua broker restart trong điều kiện lưu trữ metadata hoạt động bình thường | Exchange là transient, không có cam kết tồn tại sau restart | Message persistent, durable queue hoặc quorum queue |
| `autoDelete` | Exchange bị xóa khi binding **cuối cùng mà nó làm source** được gỡ, sau khi đã từng có binding | Không tự xóa theo điều kiện này | Đóng connection, hết consumer, queue rỗng |
| `internal` | Client không được `basic.publish` trực tiếp tới exchange này | Client có thể publish trực tiếp nếu có quyền | Xác thực, ACL, TLS hoặc giới hạn quyền publish trên toàn vhost |

Cả ba thuộc tính áp dụng **ở cấp exchange**. Các thuộc tính tên tương tự của queue có cơ chế khác; không thể suy ra vòng đời exchange bằng cách áp nguyên quy tắc auto-delete của queue.

## 3. `durable`: giữ định nghĩa exchange qua restart

Một exchange được khai báo với `durable=true` được RabbitMQ lưu như **topology bền vững**, nên định nghĩa có thể được khôi phục sau khi broker khởi động lại. Exchange transient (`durable=false`) không có cam kết đó.

Ví dụ RabbitMQ Java client:

```java
channel.exchangeDeclare(
    "orders.events",
    BuiltinExchangeType.TOPIC,
    true,  // durable
    false, // autoDelete
    false, // internal
    null   // arguments
);
```

Sau khi khai báo, broker biết có exchange `orders.events` thuộc vhost hiện tại, loại `topic`, với ba cờ nói trên.

### Tách bốn lớp độ bền

| Lớp | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Exchange | `orders.events`, `durable=true` | Khôi phục định nghĩa thành phần định tuyến |
| Binding | `orders.events --orders.created--> billing.orders.q` | Khôi phục đường định tuyến khi nguồn và đích đủ điều kiện bền vững |
| Queue | `billing.orders.q`, `durable=true` | Giữ định nghĩa queue; cách dữ liệu được lưu còn phụ thuộc loại queue và thiết lập |
| Message | `deliveryMode=2` (persistent) | Đề nghị broker giữ message bền vững theo ngữ nghĩa lưu trữ của queue |

Giả sử exchange durable nhưng queue là transient và biến mất sau restart. Exchange có thể còn mà **đích nhận không còn**. Publisher gửi lại vào exchange đó có nguy cơ tạo message **unroutable**. Vì vậy cấu hình độ bền của một exchange không đủ để kết luận hệ thống không mất message.

RabbitMQ mô tả các binding theo độ bền của source/destination:

- **Fully durable:** exchange nguồn và đích là các thực thể durable.
- **Semi-durable:** exchange nguồn durable, đích transient.
- **Fully transient:** cả hai phía transient.

Các binding liên quan queue transient có thể biến mất khi node dừng. Trong thiết kế hiện đại, RabbitMQ khuyến nghị ưu tiên queue và binding durable cho topology nghiệp vụ lâu dài. Cũng cần lưu ý trong dòng RabbitMQ 4.x, hỗ trợ đối tượng transient sẽ tiếp tục bị thu hẹp theo hướng phát triển metadata store; tránh thiết kế mới phụ thuộc rộng rãi vào transient exchanges.

### Durable có chống được mọi sự cố?

Không. Khi ổ đĩa mất, metadata hỏng hoặc toàn bộ node không thể phục hồi, `durable=true` không thay thế backup và chiến lược vận hành. Exchange chỉ là quy tắc định tuyến; dữ liệu thông điệp còn cần cơ chế persistence, quorum queue/nhân bản phù hợp và quy trình backup/restore được thử nghiệm.

**Ví dụ đánh giá đúng:**

> “Sau restart, exchange `orders.events` vẫn tồn tại” là kết quả kiểm chứng độ bền **topology**.  
> “Message `order-123` vẫn còn và consumer xử lý được” cần kiểm tra thêm **queue, message persistence, confirms và acks**.

## 4. `auto-delete`: xóa exchange khi không còn binding nguồn

Đây là thuộc tính dễ bị hiểu sai nhất.

Với RabbitMQ, exchange `autoDelete=true` được **tự xóa sau khi binding cuối cùng của nó được gỡ**, nhưng **phải từng có ít nhất một binding**. Exchange vừa khai báo rồi **chưa từng bind** sẽ không tự biến mất chỉ vì đang trống.

Một binding có thể hướng tới:

- **Queue/stream**: `source exchange → destination queue/stream`.
- **Exchange khác**: `source exchange → destination exchange` bằng RabbitMQ exchange-to-exchange binding.

### 4.1. Vòng đời của exchange auto-delete

```mermaid
stateDiagram-v2
    [*] --> Created: exchange.declare(autoDelete=true)
    Created --> Bound: tạo binding đầu tiên ở phía source
    Bound --> Bound: còn ít nhất 1 binding source
    Bound --> Deleted: binding source cuối cùng được gỡ
    Created --> Created: chưa từng có binding
    Deleted --> [*]
```

**Điều kiện quan trọng:** Một exchange `autoDelete=true` **không tự xóa chỉ vì**:

- Không có consumer đang kết nối.
- Số message trong các queue bằng 0.
- Publisher đóng channel hoặc connection.
- Ứng dụng không publish trong một khoảng thời gian.
- Exchange được khai báo nhưng chưa từng có binding nào.

Nếu exchange đang có binding tới một **queue lâu dài**, exchange có thể tiếp tục tồn tại dù publisher/consumer đều tắt. Khi queue đích bị xóa, binding tới queue đó bị loại bỏ; nếu đó là binding nguồn cuối cùng, exchange auto-delete sẽ bị xóa theo.

### 4.2. Phân biệt auto-delete của exchange và queue

| Chủ thể | Điều kiện tự xóa | Không phụ thuộc trực tiếp vào |
| --- | --- | --- |
| **Exchange** `autoDelete=true` | Binding **source** cuối cùng bị gỡ, sau khi ít nhất một binding đã tồn tại | Consumer count, message count |
| **Queue** `autoDelete=true` | Queue đã từng có consumer và consumer cuối cùng bị hủy/ngắt theo ngữ nghĩa queue | Exchange có còn publisher hay không |
| **Queue** `exclusive=true` | Queue thuộc connection khai báo; khi connection chủ sở hữu đóng/mất, queue thường bị xóa | Cờ `autoDelete` của exchange |

Vì queue exclusive/auto-delete thường bị xóa khi client kết thúc, một exchange auto-delete **chỉ bind** vào queue đó cũng sẽ mất binding cuối và bị xóa. Cảm giác “exchange bị xóa khi connection đóng” trong trường hợp này là **hệ quả gián tiếp qua queue/binding**, không phải điều kiện trực tiếp của exchange.

### 4.3. Binding nguồn và binding đích khác nhau khi có E2E

Giả sử:

```text
X (source)  --binding-->  Y (destination exchange)
Y (source) --binding-->  queue Z
```

Đối với exchange **Y**:

- Binding `X → Y` coi Y là **destination**.
- Binding `Y → Z` coi Y là **source**.

RabbitMQ xác định auto-delete dựa trên **binding nơi Y là source**. Gỡ binding `X → Y` đơn thuần **không kích hoạt auto-delete Y**, dù Y không còn được X cấp thông điệp. Nhưng nếu `Y → Z` là binding source cuối cùng và bị gỡ, Y auto-delete sẽ bị xóa.

Quy tắc này đặc biệt quan trọng khi tái cấu hình hệ thống dùng internal exchange hoặc nhiều tầng định tuyến.

### 4.4. `durable=true` cùng `autoDelete=true` có mâu thuẫn?

**Không.** Hai thuộc tính trả lời hai câu hỏi khác nhau:

- `durable=true`: Có thể khôi phục exchange khi broker restart và topology vẫn tồn tại theo điều kiện bền vững?
- `autoDelete=true`: Nếu binding source cuối cùng đã bị gỡ, có cần broker xóa exchange ngay trong vòng đời hoạt động?

Một exchange durable vẫn có thể được auto-delete nếu hết binding nguồn. Cờ durable không bảo vệ exchange khỏi hành động xóa hợp lệ (tự động hoặc quản trị).

### 4.5. Trường hợp nên dùng và nên tránh

**Phù hợp:** topology tạm thời cho một đợt chạy/test/tenant có vòng đời được quản lý, nơi binding được xóa chủ động khi kết thúc.

**Nên tránh cho exchange nghiệp vụ chung:** `orders.events` phục vụ nhiều ứng dụng và được mong đợi tồn tại lâu dài. Xóa một binding do deploy hoặc thay queue có thể làm exchange tự biến mất giữa lúc publisher vẫn hoạt động, gây lỗi publish hoặc thiếu tuyến.

Đối với exchange nghiệp vụ lõi, cấu hình mặc định thực dụng thường là **`durable=true`, `autoDelete=false`**.

## 5. `internal`: chỉ định tuyến nội bộ, không cho client publish trực tiếp

Exchange `internal=true` được dùng **bên trong topology**: client không được thực hiện `basic.publish` trực tiếp vào exchange đó. Thông điệp vẫn có thể được đưa tới nó thông qua một exchange khác, ví dụ bằng **exchange-to-exchange binding** được RabbitMQ hỗ trợ.

Sơ đồ:

```mermaid
flowchart LR
    P["Publisher Java<br/>basic.publish"] -->|"orders.created"| EXT["lab.ingress<br/>topic, internal=false"]
    EXT -->|"E2E binding: orders.#"| INT["lab.internal<br/>direct, internal=true"]
    INT -->|"binding key: orders.created"| Q["lab.billing.q"]
    Q --> C["Billing consumer"]
    P -. "basic.publish trực tiếp: bị từ chối" .-> INT
```

Ở đây:

1. Publisher gửi đến **`lab.ingress`** bình thường.
2. Broker áp dụng binding từ `lab.ingress` tới `lab.internal`.
3. Exchange `lab.internal` áp dụng binding của nó để route tiếp tới queue `lab.billing.q`.
4. Consumer đọc từ queue như bình thường.

Thuộc tính `internal=true` **không ngăn broker route thông điệp thông qua exchange này**. Nó chỉ từ chối trường hợp client cố publish trực tiếp tới exchange internal.

### 5.1. Internal exchange giải quyết nhu cầu gì?

Một hệ thống lớn có thể dùng internal exchange để:

- Chia topology thành nhiều lớp: entry point công khai và các nhánh routing nội bộ.
- Hạn chế client bên ngoài publish trực tiếp vào tuyến trung gian mà các thành phần khác quản lý.
- Gom các quy tắc định tuyến thứ cấp về một exchange có nhiệm vụ riêng.
- Dùng làm đích của exchange-to-exchange binding trong hệ thống cần composition.

**Không nhầm `internal` với bảo mật hoàn chỉnh.** Broker vẫn cần xác thực user, phân quyền theo vhost/exchange/queue, TLS, quản lý secrets và chính sách vận hành. Cờ internal là hạn chế hành vi publish ở giao thức, không chứng thực nội dung message hay ngăn người có quyền cấu hình sửa topology.

### 5.2. Nếu client publish trực tiếp vào internal exchange thì sao?

Ví dụ sai:

```java
// lab.internal đã được khai báo internal=true.
channel.basicPublish(
        "lab.internal", "orders.created", null, body);
```

Broker sẽ từ chối thao tác publish trực tiếp bằng **channel-level protocol exception** (thường là `ACCESS_REFUSED`), khiến channel đó bị đóng. Không tiếp tục tái sử dụng channel đã đóng; tạo channel mới sau khi sửa tên exchange đích thành exchange ingress hợp lệ.

**Lưu ý về lỗi bất đồng bộ:** `basicPublish` không buộc phải báo lỗi ngay trong cùng lời gọi; lỗi có thể xuất hiện trong shutdown listener, khi chờ confirms, hoặc ở thao tác kế tiếp. Vì vậy cần giám sát channel shutdown và log broker.

### 5.3. Internal exchange và dead-letter/alternate exchanges

RabbitMQ có các cơ chế broker định tuyến lại như **alternate exchange** (khi không tìm thấy tuyến nhận) và **dead-letter exchange** (khi message rời queue do điều kiện dead-letter). Đừng mặc định rằng mọi tuyến broker đều cần client có quyền publish trực tiếp. Cần kiểm tra cấu hình cụ thể và bảo đảm đích tồn tại, binding phù hợp, quyền truy cập và đường đi của message được quan sát rõ.

Đối với một luồng nghiệp vụ, thường dễ quản trị hơn khi có ingress exchange rõ ràng cho publisher, exchange/queue xử lý lỗi riêng, callback phát hiện unroutable và hướng xử lý retry/DLQ có giới hạn.

## 6. Ba thuộc tính kết hợp thế nào?

| Cấu hình exchange | Điều gì xảy ra? | Ví dụ ứng dụng |
| --- | --- | --- |
| `durable=true, autoDelete=false, internal=false` | Exchange lâu dài, client được publish trực tiếp nếu có quyền | Ingress exchange nghiệp vụ |
| `durable=true, autoDelete=false, internal=true` | Tuyến nội bộ lâu dài, không nhận publish trực tiếp từ client | Tầng định tuyến trung gian |
| `durable=false, autoDelete=true, internal=false` | Exchange transient; sau khi từng có binding và mất binding nguồn cuối sẽ tự xóa | Demo hoặc topology tạm |
| `durable=true, autoDelete=true, internal=false` | Giữ qua restart khi còn đáp ứng điều kiện, nhưng có thể bị xóa do hết binding nguồn | Topology có vòng đời gắn binding |
| `durable=true, autoDelete=true, internal=true` | Tuyến internal có metadata bền vững nhưng tự mất khi hết binding nguồn | Topology nội bộ tạm có ràng buộc rõ |

Không có quy tắc “durable thì không được auto-delete” hoặc “internal thì luôn durable”. Các trường được khai báo riêng biệt; cần chọn tổ hợp theo vòng đời và quyền publish mong muốn.

### Phân biệt cờ exchange với những cơ chế khác

- `alternate-exchange`: argument/policy định tuyến dự phòng khi publish không có queue phù hợp, **không phải** cờ `autoDelete`.
- `mandatory=true`: yêu cầu trả lại message không có tuyến, **không phải** cờ `internal`.
- `message persistence` và `publisher confirm`: giảm rủi ro mất message, **không phải** cờ `durable` của exchange.
- `consumer acknowledgement`: do consumer quyết định sau khi xử lý delivery, **không ảnh hưởng trực tiếp** việc auto-delete exchange.
- `queue TTL/max-length/quorum queue`: điều khiển vòng đời, tải và độ tin cậy của **queue/message**, không quyết định exchange auto-delete trực tiếp.

## 7. Ví dụ Java: khai báo exchange với đủ ba cờ

RabbitMQ Java client cung cấp overload khai báo:

```java
channel.exchangeDeclare(
        String exchange,
        BuiltinExchangeType type,
        boolean durable,
        boolean autoDelete,
        boolean internal,
        Map<String, Object> arguments);
```

Đây là chữ ký giải thích tham số, không phải lệnh Java đầy đủ. Ứng dụng cần import `com.rabbitmq.client.BuiltinExchangeType`, `Channel` và có connection đã mở.

### 7.1. Đường đi production cơ bản: exchange durable, không tự xóa

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class DurableExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                    "lab.orders.events",
                    BuiltinExchangeType.DIRECT,
                    true,  // durable
                    false, // autoDelete
                    false, // internal
                    null
            );

            channel.queueDeclare(
                    "lab.orders.billing.q",
                    true,  // durable queue
                    false, false, null
            );

            channel.queueBind(
                    "lab.orders.billing.q",
                    "lab.orders.events",
                    "orders.created"
            );

            // Publisher confirm là cơ chế độc lập với durable exchange.
            channel.confirmSelect();

            channel.basicPublish(
                    "lab.orders.events",
                    "orders.created",
                    true, // mandatory: yêu cầu return nếu không có tuyến
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-1001".getBytes(StandardCharsets.UTF_8)
            );

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Published and confirmed");
        }
    }
}
```

Mục đích: giữ exchange, queue, binding và persistent message qua lần khởi động lại bình thường theo cấu hình lưu trữ thích hợp. **Đừng kết luận message đã được consumer xử lý** chỉ vì publisher confirm thành công.

> Để xử lý đầy đủ tình huống unroutable khi dùng `mandatory=true`, ứng dụng production phải đăng ký return listener và phối hợp kết quả `basic.return` với publisher confirms. Bài code chỉ nhấn mạnh cách khai báo exchange.

### 7.2. Auto-delete: thực nghiệm binding cuối bị gỡ

Tạo exchange tạm, queue tạm và một binding:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class AutoDeleteExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                    "lab.temp.notifications",
                    BuiltinExchangeType.FANOUT,
                    false, // transient: phù hợp demo, không khuyên cho nghiệp vụ
                    true,  // autoDelete
                    false, // client được publish trực tiếp
                    null
            );

            channel.queueDeclare(
                    "lab.temp.notifications.q",
                    false, false, false, null
            );
            channel.queueBind(
                    "lab.temp.notifications.q",
                    "lab.temp.notifications",
                    ""
            );

            System.out.println("Exchange and binding exist");

            // Gỡ binding cuối: exchange auto-delete sẽ bị xóa.
            channel.queueUnbind(
                    "lab.temp.notifications.q",
                    "lab.temp.notifications",
                    ""
            );

            System.out.println("Last binding removed");
        }
    }
}
```

Trước dòng `queueUnbind`, exchange tồn tại và có một binding làm nguồn. Sau khi gỡ binding đó, exchange auto-delete bị RabbitMQ xóa. Queue riêng `lab.temp.notifications.q` vẫn có thể tồn tại vì **gỡ binding không tự xóa queue**.

Với bài lab chạy lại nhiều lần, cần lưu ý queue tạm tên cố định có thể còn. Nếu người học muốn xóa queue demo, dùng công cụ quản trị sau khi đã xác nhận đúng tên, vhost và không có dữ liệu cần giữ.

**Bài kiểm tra tương phản:** Khai báo một exchange mới khác với `autoDelete=true` nhưng **không tạo binding nào**. Exchange đó có thể vẫn tồn tại: auto-delete không kích hoạt cho exchange chưa từng được bind. Đây là hành vi đúng theo RabbitMQ, không phải lỗi cleanup.

### 7.3. Internal: exchange-to-exchange binding

Ví dụ gồm một exchange nhận publish công khai và một exchange trung gian internal. Publisher chỉ gửi vào ingress exchange; RabbitMQ tự định tuyến tới internal exchange nhờ E2E binding.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class InternalExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {

            ch.exchangeDeclare(
                    "lab.public.topic",
                    BuiltinExchangeType.TOPIC,
                    true, false, false, null
            );
            ch.exchangeDeclare(
                    "lab.internal.direct",
                    BuiltinExchangeType.DIRECT,
                    true, false, true, null // internal=true
            );
            ch.queueDeclare(
                    "lab.billing.internal.q",
                    true, false, false, null
            );

            // RabbitMQ E2E extension:
            // exchangeBind(destination, source, routingKey)
            ch.exchangeBind(
                    "lab.internal.direct",
                    "lab.public.topic",
                    "orders.#"
            );

            // Từ internal direct exchange tới queue theo exact key.
            ch.queueBind(
                    "lab.billing.internal.q",
                    "lab.internal.direct",
                    "orders.created"
            );

            ch.confirmSelect();
            ch.basicPublish(
                    "lab.public.topic", // Không publish vào internal exchange
                    "orders.created",
                    true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "order-1002".getBytes(StandardCharsets.UTF_8)
            );
            ch.waitForConfirmsOrDie(5_000);

            System.out.println("Published via ingress; routed by internal");
        }
    }
}
```

Các điểm cần quan sát:

1. `lab.public.topic` dùng topic binding `orders.#` để chọn exchange trung gian.
2. `lab.internal.direct` là **destination** của binding E2E, nhưng là **source** của binding tới `lab.billing.internal.q`.
3. `internal=true` không cấm exchange trung gian nhận thông điệp qua E2E.
4. Java API `exchangeBind(destination, source, key)` đặt **destination trước source**; đảo hai tham số sẽ tạo tuyến khác hoặc lỗi.
5. Nếu publisher cố publish trực tiếp tới `lab.internal.direct`, broker từ chối và channel có thể bị đóng.
6. Các binding và queue nên có độ bền phù hợp nếu cần khôi phục topology sau restart.

## 8. Spring AMQP: khai báo cờ và binding bằng bean

Với `spring-boot-starter-amqp`, có thể dùng `ExchangeBuilder`. Ví dụ dưới đây tạo topology giống mục 7.3:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExchangeTopology {

    @Bean
    TopicExchange publicIngress() {
        return ExchangeBuilder.topicExchange("lab.public.topic")
                .durable(true)
                .build();
    }

    @Bean
    DirectExchange internalRouter() {
        return ExchangeBuilder.directExchange("lab.internal.direct")
                .durable(true)
                .internal()
                .build();
    }

    @Bean
    Queue billingQueue() {
        return new Queue("lab.billing.internal.q", true);
    }

    @Bean
    Binding ingressToInternal() {
        // Binding destination is an exchange, source is lab.public.topic.
        return new Binding(
                "lab.internal.direct",
                Binding.DestinationType.EXCHANGE,
                "lab.public.topic",
                "orders.#",
                null
        );
    }

    @Bean
    Binding internalToQueue(Queue billingQueue,
                            DirectExchange internalRouter) {
        return BindingBuilder.bind(billingQueue)
                .to(internalRouter)
                .with("orders.created");
    }
}
```

Với cấu hình RabbitAdmin/auto-declaration phù hợp, Spring khai báo exchanges, queue và bindings khi connection được tạo. Điều kiện cần là user có quyền cấu hình tương ứng trên vhost.

Để khai báo exchange tạm:

```java
@Bean
org.springframework.amqp.core.FanoutExchange temporaryExchange() {
    return ExchangeBuilder.fanoutExchange("lab.temp.notifications")
            .durable(false)
            .autoDelete()
            .build();
}
```

**Lưu ý về phiên bản Spring AMQP:** `ExchangeBuilder` mặc định tạo exchange **durable** từ các phiên bản hiện đại. Khi muốn transient cần ghi rõ `.durable(false)`; không suy đoán rằng `autoDelete()` mặc nhiên làm exchange transient.

Với `RabbitTemplate`, luôn publish vào exchange ingress:

```java
rabbitTemplate.convertAndSend(
        "lab.public.topic",
        "orders.created",
        "order-1002"
);
```

Không publish trực tiếp vào `lab.internal.direct`; Spring không “bỏ qua” được quy tắc `internal` của RabbitMQ.

### Auto-declaration có thể che giấu việc exchange đã bị xóa

Khi kết nối lại, Spring `RabbitAdmin` có thể **khai báo lại** các exchange/queue/binding là bean theo cấu hình. Vì vậy nếu bạn quan sát thấy một exchange vừa auto-delete rồi lại xuất hiện, cần phân biệt **RabbitMQ tự xóa** với **framework chủ động khai báo lại**.

Khi cần đo vòng đời chính xác ở lab, hãy dùng Java client đơn giản, dừng những ứng dụng tự khai báo topology và xem log/Management UI để biết exchange tồn tại tại thời điểm nào.

## 9. Kiểm chứng exchange trên broker

Khi có công cụ quản trị RabbitMQ (local, trong container hoặc trên node), có thể xem các cờ khai báo:

```bash
# Liệt kê exchange trong vhost "/" và các thuộc tính vòng đời.
rabbitmqctl list_exchanges -p / name type durable auto_delete internal

# Xem các binding theo source và destination.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Xem queue để biết việc gỡ binding có xóa queue hay không.
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged
```

Nếu RabbitMQ chạy trong Docker Compose với service `rabbitmq`:

```bash
docker compose exec rabbitmq rabbitmqctl list_exchanges -p / name type durable auto_delete internal
```

Trong Management UI, vào **Exchanges** để xem type, durable, auto-delete, internal và bindings. Nhãn cụ thể phụ thuộc phiên bản giao diện. Nếu dùng RabbitMQ Management HTTP API, dữ liệu khai báo exchange cũng biểu diễn ba cờ `durable`, `auto_delete` và `internal`.

### Thí nghiệm A: durable exchange sau restart

1. Khai báo `lab.orders.events` `durable=true`, `autoDelete=false`, queue durable và binding.
2. Chạy `rabbitmqctl list_exchanges`, ghi nhận exchange và cờ.
3. Restart **broker có kiểm soát**, không xóa dữ liệu node/volume.
4. Sau khi broker sẵn sàng, chạy lại lệnh kiểm tra.
5. **PASS** nếu exchange và binding/queue bền vững được khôi phục đúng.

Không chạy thử nghiệm này trên môi trường đang phục vụ người dùng khi chưa có lịch bảo trì thích hợp. Kiểm chứng message persistence là phép thử riêng, cần message persistent và publisher confirm.

### Thí nghiệm B: auto-delete sau unbind

1. Khai báo `lab.temp.notifications` `autoDelete=true`.
2. Bind một queue vào exchange, kiểm tra có binding.
3. Unbind queue, kiểm tra exchange đã biến mất.
4. Kiểm tra queue có thể vẫn còn.
5. Khai báo một exchange auto-delete **mới nhưng không bind**, kiểm tra nó chưa tự biến mất.

**PASS** nếu exchange có binding cuối bị gỡ tự xóa, còn exchange chưa từng bind không bị xóa vì điều kiện đó.

### Thí nghiệm C: internal và E2E

1. Khai báo `lab.public.topic` bình thường và `lab.internal.direct` với `internal=true`.
2. Tạo E2E binding và binding từ internal exchange tới queue.
3. Publish tới `lab.public.topic` với routing key `orders.created`.
4. Xác nhận queue đích có message; consumer có thể đọc bình thường.
5. Chỉ trong lab riêng, thử publish trực tiếp vào exchange internal bằng **channel khác**, quan sát lỗi channel; không chạy lệnh này trong publisher đang phục vụ message quan trọng.

**PASS** khi tuyến qua ingress hoạt động và broker không cho client publish trực tiếp vào internal exchange.

## 10. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `PRECONDITION_FAILED` khi chạy lại `exchangeDeclare` | Exchange đã tồn tại với type/durable/autoDelete/internal hoặc arguments khác với khai báo mới | So sánh cấu hình hai bên; không cố khai báo đè để đổi thuộc tính |
| Publish tới exchange tạm đột ngột lỗi | Exchange `autoDelete` mất binding cuối và bị xóa | Kiểm tra binding lifecycle, dừng dùng auto-delete cho entry point lâu dài |
| Exchange auto-delete “không tự xóa” | Exchange chưa từng có binding; hoặc vẫn còn binding nơi exchange là source | Xem `list_bindings`; chỉ gỡ đúng binding do lab sở hữu |
| Gỡ binding inbound vào exchange internal nhưng internal vẫn còn | Auto-delete xét **outbound/source** bindings của internal | Kiểm tra hướng source/destination của E2E |
| Publish trực tiếp vào internal exchange bị `ACCESS_REFUSED` | `internal=true` chặn client publish trực tiếp | Publish tới ingress exchange đúng tuyến; dùng channel mới sau lỗi |
| Exchange durable tồn tại nhưng consumer không nhận message | Queue/binding không tồn tại, routing key sai, message đã ack hoặc queue lỗi | Xem topology, binding và queue; theo dõi mandatory returns/confirms |
| Exchange biến mất rồi “tự mọc lại” sau reconnect | Spring `RabbitAdmin` auto-declare lại bean | Kiểm tra ứng dụng nào đang khai báo topology |
| Chuyển cờ `durable` bằng cách redeclare làm lỗi | Thuộc tính exchange đã khai báo không thể đổi tùy ý bằng khai báo không tương thích | Lập kế hoạch tạo exchange mới, chuyển binding/publisher, rồi cleanup |
| Queue vẫn có message nhưng exchange đã bị xóa | Message đã route vào queue, exchange không phải kho lưu message | Không suy ra queue mất theo exchange; xem message, ack và queue state |
| Dừng/khởi động lại broker khiến transient exchange biến mất | `durable=false` | Dùng durable exchange cho topology dài hạn |
| Một số queue lỗi retry hoặc DLQ | DLX/alternate exchange bị xóa, routing/binding sai hoặc queue đích không còn | Giữ topology xử lý lỗi bền vững, kiểm tra monitoring và chính sách |

### Không thể đổi cờ bằng cách redeclare tùy ý

Với AMQP 0-9-1, `exchangeDeclare` cùng tên và thuộc tính **tương thích** thường là thao tác lặp lại an toàn. Nhưng khai báo cùng tên mà thay `durable`, `autoDelete`, `internal` hoặc type có thể gây `PRECONDITION_FAILED` và broker đóng channel. Cần tạo topology mới, chuyển publisher/binding theo kế hoạch và chỉ xóa topology cũ khi đã an toàn.

Ví dụ chiến lược chuyển đổi:

1. Khai báo `orders.events.v2` với cờ mong muốn.
2. Bind các queue mục tiêu theo routing key rõ ràng.
3. Kiểm tra đường đi, publisher returns/confirms và số message ở queue.
4. Chuyển publisher sang exchange mới, theo dõi.
5. Chỉ sau khi không còn phụ thuộc, xóa exchange/binding cũ theo quyền sở hữu và quy trình vận hành.

## 11. Quy tắc thiết kế cho hệ thống nhắn tin bất đồng bộ

Đối với **ingress exchange** phục vụ event nghiệp vụ như `order.created`, điểm bắt đầu thường hợp lý là:

```text
durable    = true
autoDelete = false
internal   = false
```

Với **exchange trung gian** chỉ được broker định tuyến từ ingress:

```text
durable    = true
autoDelete = false
internal   = true
```

Với **exchange tạm** có vòng đời ràng buộc rõ:

```text
durable    = false   (chỉ khi chấp nhận mất exchange khi restart)
autoDelete = true
internal   = false hoặc true theo mục tiêu topology
```

Những cấu hình trên là gợi ý khởi đầu, không phải quy tắc bắt buộc. Quyết định dựa vào cách quản lý topology, số subscriber, nhu cầu khôi phục, lịch deploy và loại lưu trữ.

Hãy kiểm tra thêm:

- **Publisher confirms và mandatory returns:** để phát hiện kết quả publish và unroutable khi exchange/binding/queue bị thay đổi.
- **Consumer acknowledgements:** ack sau khi nghiệp vụ hoàn thành an toàn; xử lý lại delivery khi broker redeliver.
- **Retry và dead-letter:** tránh tự xóa nhầm exchange DLX đang được queue tham chiếu; theo dõi message không có tuyến.
- **Quorum queue, backup và cụm:** bảo vệ dữ liệu và khả năng phục hồi, không dựa vào `durable` của exchange như sự bảo đảm duy nhất.
- **Giới hạn tải:** prefetch, concurrency, backlog, tài nguyên memory/disk; các cờ exchange không làm consumer mạnh hơn.
- **Bảo mật:** vhost, configure/write/read permissions, TLS và secrets; `internal` không thay thế phân quyền.
- **Giám sát:** số exchange/binding, lỗi channel, unroutable drops/returns, publisher confirm latency và queue metrics.

## 12. Bài tập kiểm tra hiểu biết

**Câu 1.** Một exchange có `durable=true, autoDelete=true` và còn một binding tới queue durable. Restart broker có nhất thiết xóa exchange vì autoDelete=true không?

**Đáp án:** Không. Auto-delete dựa vào việc **binding cuối cùng bị gỡ**, không phải tự xóa ngay sau restart. Khi định nghĩa/binding đủ điều kiện phục hồi, exchange vẫn có thể còn.

**Câu 2.** Exchange vừa được khai báo với `autoDelete=true` nhưng chưa từng có binding, không publisher và không consumer. Nó có bị xóa ngay không?

**Đáp án:** Không vì điều kiện auto-delete chưa được kích hoạt. RabbitMQ yêu cầu exchange đã từng có ít nhất một binding.

**Câu 3.** Exchange nội bộ Y có một binding inbound `X → Y` và một binding outbound `Y → Q`, trong đó `autoDelete(Y)=true`. Nếu xóa `X → Y`, Y bị auto-delete không?

**Đáp án:** Không vì Y vẫn còn binding nguồn `Y → Q`. Nếu `Y → Q` là binding nguồn cuối cùng và bị gỡ, Y sẽ tự xóa.

**Câu 4.** Publisher gọi `basicPublish("lab.internal.direct", "orders.created", ...)` dù exchange đó có `internal=true`. Broker có tự đổi tên exchange thành ingress không?

**Đáp án:** Không. Broker từ chối publish trực tiếp, thường đóng channel bằng lỗi truy cập; publisher phải chọn exchange ingress hợp lệ.

**Câu 5.** Exchange `orders.events` durable, nhưng queue đích transient và đã mất sau restart. Có thể khẳng định publisher confirm ACK đồng nghĩa consumer nhận được sự kiện không?

**Đáp án:** Không. Publisher confirms và điều kiện unroutable là hai vấn đề riêng. Cần xem binding/queue thực tế, mandatory returns và consumer acknowledgements.

**Câu 6.** Bạn đổi `autoDelete=false` sang `true` trong code và redeclare cùng tên exchange. Vì sao có `PRECONDITION_FAILED`?

**Đáp án:** Vì metadata khai báo exchange tồn tại không tương thích; RabbitMQ không coi redeclare là thao tác thay cờ hợp lệ. Cần kế hoạch di chuyển topology.

**Câu 7.** Spring AMQP tự khai báo lại exchange sau khi reconnect. Điều đó có chứng minh RabbitMQ không hề auto-delete exchange trước đó không?

**Đáp án:** Không. Framework có thể tạo mới exchange; cần tách biệt sự kiện xóa tại broker và việc ứng dụng khai báo lại.

## 13. Tổng kết

**`durable` quyết định khả năng giữ định nghĩa exchange qua restart; `auto-delete` quyết định khi nào RabbitMQ tự xóa exchange sau khi binding nguồn cuối bị gỡ; `internal` quyết định client có được publish trực tiếp vào exchange đó hay không.** Chúng có thể kết hợp độc lập và không thay thế đặc tính của queue, message hoặc quyền truy cập.

Trong thực tế, một exchange nghiệp vụ thường nên **durable, không auto-delete và cho phép publisher hợp lệ gửi trực tiếp**; tầng định tuyến trung gian có thể đánh dấu internal để giữ ranh giới publish. Khi thay đổi cấu hình, luôn kiểm tra đường đi message từ **publisher → exchange → binding → queue → consumer** và phân biệt rõ tín hiệu publisher confirms, consumer ack và dữ liệu bền vững trên queue.

### Tài liệu tham khảo

- [RabbitMQ — Exchanges: Exchange Properties, Durability, Auto-Deletion](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
