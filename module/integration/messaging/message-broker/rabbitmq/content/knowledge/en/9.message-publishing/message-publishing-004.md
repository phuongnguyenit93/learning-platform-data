# Thông điệp không khớp binding sẽ được xử lý ra sao trong RabbitMQ?

## 1. Mục tiêu bài học

Một publisher gọi `basicPublish(...)` thành công **không có nghĩa message đã tới một queue**. RabbitMQ nhận thông điệp tại **exchange** trước, sau đó đối chiếu **routing key** hoặc **headers** với các **binding** để quyết định queue nào nhận. Nếu exchange không tìm được bất kỳ đích nhận phù hợp, thông điệp được gọi là **unroutable message** — thông điệp không định tuyến được.

Bài thuộc chương **Gửi thông điệp**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Bạn sẽ áp dụng kiến thức khi xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing bằng Java hoặc Spring AMQP, đồng thời biết cách phối hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải và giám sát.

Sau bài học, bạn có thể:

1. Nhận diện chính xác khi nào một publish **không khớp binding** và phân biệt với “queue chưa có consumer”.
2. Giải thích các kết quả khi `mandatory=false` và `mandatory=true`.
3. Chỉ ra vì sao **publisher confirm ACK không đồng nghĩa message đã vào queue**.
4. Bắt `basic.return` từ RabbitMQ Java client và publisher returns trong Spring AMQP.
5. Thiết kế **alternate exchange (AE)** để xử lý message không có tuyến thay vì loại bỏ.
6. Phân biệt **alternate exchange**, **dead-letter exchange (DLX)** và **retry**.
7. Lập quy trình chẩn đoán routing sai, triển khai topology an toàn và lựa chọn phản ứng theo yêu cầu nghiệp vụ.

**Tình huống xuyên suốt:** Order Service công bố event với exchange `orders.events`, loại `topic` và routing key `orders.created`. Billing Service có queue `billing.orders.q` nhưng binding bị cấu hình nhầm `orders.paid`. Publisher vẫn gửi được một message qua kết nối AMQP; điều gì xảy ra?

> **Phạm vi:** Bài dùng RabbitMQ với AMQP 0-9-1. Các cụm `basic.publish`, `basic.return`, `mandatory` và publisher confirms được hiểu theo giao thức này; AMQP 1.0, MQTT và RabbitMQ Stream Protocol có API và ngữ nghĩa riêng.

## 2. Điểm quyết định nằm ở exchange và binding

### 2.1. Luồng publish cơ bản

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>exchange=orders.events<br/>routingKey=orders.created"| X{"orders.events<br/>topic exchange"}
    X -->|"binding phù hợp"| Q["billing.orders.q"]
    Q --> C["Billing consumer"]
    X -->|"không có binding phù hợp"| U["Unroutable"]
    U --> D{"mandatory? /<br/>alternate exchange?"}
    D -->|"Không có phương án cứu"| DROP["Message bị loại bỏ"]
    D -->|"mandatory=true và không route được"| RET["basic.return → publisher"]
    D -->|"Có alternate exchange định tuyến được"| AE["Alternate exchange → queue khác"]
```

Publisher không gửi trực tiếp vào một consumer. Nó **publish vào exchange** trong một **vhost**; exchange dùng bindings để tìm tập queue đích. Nếu một message được route tới nhiều queue, mỗi queue có bản delivery để consumer của nó xử lý độc lập.

**Không khớp binding** xảy ra khi sau bước định tuyến không có queue đích hợp lệ nhận message. Nguyên nhân không nhất thiết là “binding bị thiếu”; có thể routing key sai, exchange sai loại, queue đã bị xóa, vhost sai hoặc topology chưa cấp phát xong.

### 2.2. Kết quả phụ thuộc loại exchange

| Exchange | Cách chọn đích | Ví dụ không khớp |
| --- | --- | --- |
| **Direct** | Routing key bằng **chính xác** binding key | Publish `orders.created` nhưng chỉ bind `orders.paid` |
| **Topic** | So khớp các từ phân tách bằng dấu chấm với pattern, `*` và `#` | Publish `orders.created` nhưng chỉ bind `payments.*` |
| **Fanout** | Không xét routing key; gửi tới mọi binding đích | Exchange chưa có binding |
| **Headers** | So thuộc tính trong message headers với điều kiện binding | Thiếu header bắt buộc hoặc giá trị không khớp |
| **Default exchange** `""` | Direct exchange đặc biệt: queue được tự động bind bằng **chính tên queue** | Publish key `billing.orders` trong khi queue tên `billing.orders.q` |

Ví dụ topic exchange:

```text
Exchange: orders.events (topic)

Queue billing.orders.q:
    binding key: orders.created

Publish 1: routingKey = orders.created
    → match → billing.orders.q

Publish 2: routingKey = orders.paid
    → không match binding trên (nếu không có binding khác)

Publish 3: routingKey = orders.created.eu
    → không match binding orders.created
    → chỉ match nếu có pattern như orders.created.#
```

Với topic exchange, `*` khớp **một từ**, `#` khớp **không hoặc nhiều từ**. Với direct exchange hoặc default exchange, dấu sao trong routing key **không phải wildcard**.

### 2.3. Phân biệt những trường hợp dễ nhầm

| Hiện tượng | Có phải unroutable không? | Diễn giải |
| --- | --- | --- |
| Không queue nào khớp binding | **Có** | Exchange không tìm được đích |
| Queue có binding đúng nhưng **không có consumer** | **Không** | Queue vẫn nhận và giữ message theo khả năng/chính sách lưu trữ |
| Queue có consumer, message đang `Unacked` | **Không** | Message đã được deliver, đang chờ ack |
| Consumer xử lý lỗi rồi `basic.nack` với requeue | **Không phải lỗi routing khi publish ban đầu** | Message đã vào queue; broker xử lý failure delivery |
| Message bị TTL hoặc giới hạn queue loại bỏ sau khi vào queue | **Không** | Lỗi/vòng đời ở queue, không phải binding của publish ban đầu |
| Publish vào **exchange không tồn tại** | **Không phải publish hợp lệ tới exchange có 0 binding** | Broker trả lỗi protocol, thường đóng channel |
| Publish bị chặn do thiếu quyền `write` trên exchange | **Không** | Lỗi access control |
| Broker nhận publish, xác nhận, nhưng consumer chưa hoàn thành nghiệp vụ | **Không kết luận được chỉ từ confirm** | Phải quan sát queue/delivery/ack riêng |

Điểm thứ hai đặc biệt quan trọng: **queue không có consumer không làm message trở thành unroutable**. Trong hệ thống bất đồng bộ, queue được thiết kế để lưu công việc trong khi consumer tạm ngừng, miễn các giới hạn lưu trữ/TTL không loại message.

## 3. Khi không khớp binding và `mandatory=false`

AMQP 0-9-1 có cờ `mandatory` trong `basic.publish`. Nếu không yêu cầu mandatory, broker có thể **loại bỏ** message mà exchange không định tuyến được (khi không có alternate exchange giải quyết được).

```java
channel.basicPublish(
        "orders.events",
        "orders.unknown",
        false,       // mandatory=false
        properties,
        body
);
```

Khi `orders.events` tồn tại nhưng không có binding nào khớp `orders.unknown`:

1. Broker nhận publish tới exchange.
2. Exchange tìm binding/queue phù hợp, không thấy.
3. Nếu không có tuyến thay thế, RabbitMQ **drop message**.
4. Publisher **không nhận `basic.return`** cho publish này, vì `mandatory=false`.
5. Nếu publisher confirms được bật, broker vẫn có thể gửi **publisher confirm ACK** cho lần publish đã được xử lý.

**Sai lầm phổ biến:** “Có confirm ACK thì chắc chắn một queue đã nhận.” Điều này **không đúng**. Confirm báo trạng thái xử lý publish ở broker; routing tới queue là một khía cạnh khác.

Một event bị drop vì sai routing key có thể **không để lại bản sao trong queue nào** để consumer retry. Muốn giảm rủi ro này, hãy kiểm tra topology trước khi mở traffic, bật mandatory/returns hoặc cấu hình alternate exchange phù hợp.

## 4. Khi `mandatory=true`: broker trả lại `basic.return`

Khi client publish với `mandatory=true` và message không thể được định tuyến tới bất cứ queue nào, RabbitMQ phát **`basic.return`** về publisher (theo quy tắc routing, bao gồm tác động của alternate exchange nếu được cấu hình).

```java
channel.basicPublish(
        "orders.events",
        "orders.unknown",
        true,        // mandatory=true
        properties,
        body
);
```

Một return điển hình chứa:

- **`replyCode`:** ví dụ `312`, mã `NO_ROUTE`.
- **`replyText`:** thường là `NO_ROUTE`.
- **`exchange`:** exchange của publish.
- **`routingKey`:** routing key gửi đi.
- **`properties`:** thuộc tính message.
- **`body`:** nội dung message bị trả lại.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ: orders.events
    participant Q as billing.orders.q
    P->>X: basic.publish(orders.unknown, mandatory=true)
    X--xQ: Không có binding khớp
    X-->>P: basic.return(312, NO_ROUTE, body, properties)
    X-->>P: basic.ack (publisher confirm)
    Note over P: Return = không route được<br/>Confirm ACK = broker đã xử lý publish
```

**RabbitMQ gửi return trước confirm** đối với một publish không định tuyến được khi dùng mandatory và publisher confirms. Ở client, callback có thể được xử lý bất đồng bộ; ứng dụng nên thiết kế theo correlation ID/trạng thái in-flight thay vì suy diễn dựa vào thứ tự dòng log từ nhiều thread.

### 4.1. `basic.return` không phải consumer NACK

| Tín hiệu | Do ai phát? | Khi nào? | Ý nghĩa |
| --- | --- | --- | --- |
| **`basic.return`** | Broker → publisher | Mandatory publish không route tới queue | Message không có tuyến giao |
| **Publisher confirm ACK (`basic.ack` ở confirm mode)** | Broker → publisher | Broker xử lý publish theo cơ chế confirms | Không bảo đảm consumer đã xử lý |
| **Publisher confirm NACK (`basic.nack` ở confirm mode)** | Broker → publisher | Broker không thể nhận trách nhiệm xử lý publish theo confirms | Cần xử lý lỗi gửi và trạng thái không chắc chắn |
| **Consumer ACK (`basic.ack` trên channel consume)** | Consumer → broker | Consumer xác nhận delivery xử lý thành công | Broker có thể loại message khỏi queue |
| **Consumer NACK (`basic.nack` trên channel consume)** | Consumer → broker | Consumer từ chối delivery, có/không requeue | Xử lý failure delivery sau khi message vào queue |

**Cùng tên `basic.ack` nhưng ngược hướng:** publisher confirm ACK là broker gửi về publisher; consumer acknowledgement là consumer gửi về broker. Cả hai khác hoàn toàn với `basic.return`.

### 4.2. Return không đồng nghĩa message được lưu an toàn ở publisher

`basic.return` gửi bản message trở lại **qua connection đang hoạt động**; broker không tự tạo queue lưu mọi message return cho client đọc sau reconnect. Nếu ứng dụng không đăng ký callback, bỏ qua lỗi hoặc connection mất trước khi xử lý callback, bạn có thể không còn một bản message để phục hồi.

Nếu sự kiện quan trọng, thiết kế nguồn phát có khả năng **ghi trạng thái gửi** (ví dụ transactional outbox, hệ thống lưu event, retry queue được quản lý) và kiểm tra xử lý returns/confirms. Không dựa vào log console của callback làm kho phục hồi.

## 5. Bảng kết quả của `mandatory`, publisher confirms và routing

Giả sử exchange tồn tại và **không có alternate exchange**:

| Có queue khớp? | `mandatory` | Publisher return | Publisher confirm sau xử lý | Kết quả thường gặp |
| --- | --- | --- | --- | --- |
| **Có** | `false` | Không | ACK nếu publish được broker chấp nhận | Message route vào queue phù hợp |
| **Có** | `true` | Không | ACK nếu publish được broker chấp nhận | Message route vào queue phù hợp |
| **Không** | `false` | Không | Có thể ACK | Message bị drop |
| **Không** | `true` | `basic.return(NO_ROUTE)` | Có thể ACK, sau return | Publisher biết message không route được |

**Đây là bảng hành vi logic**, không phải cam kết mọi publish luôn nhận confirm ACK. Nếu broker gặp lỗi lưu trữ, kết nối đứt hoặc node mất, publisher có thể nhận NACK, timeout hoặc không xác định được trạng thái.

Quan trọng: **Kết quả confirm ACK + không thấy return chỉ là tín hiệu hữu ích khi bạn đã cấu hình mandatory, returns, quan sát đúng luồng callback và hiểu alternate exchange.** Nó vẫn không chứng minh consumer đã commit nghiệp vụ; để xác nhận nghiệp vụ phải có phương án application-level acknowledgement hoặc kết quả tương ứng.

### Mọi lỗi định tuyến đều có `basic.return`?

Không. `basic.return` chỉ áp dụng cho những publish đủ điều kiện **mandatory**, exchange nhận hợp lệ nhưng message không route được theo đường xử lý tương ứng. Ví dụ:

- Exchange không tồn tại: thường lỗi **`NOT_FOUND`**, channel bị đóng.
- Client không có quyền publish: lỗi **`ACCESS_REFUSED`**.
- Queue có message nhưng consumer chưa ack: không liên quan publisher return.
- Message bị DLX sau đó: sự kiện tại queue, không phải return của publish ban đầu.

## 6. Alternate exchange (AE): hướng xử lý message không có tuyến

RabbitMQ có cơ chế **alternate exchange**: nếu exchange chính không tìm được route, broker chuyển message tới exchange dự phòng mà bạn đã cấu hình. Đây là khả năng đặc thù của RabbitMQ, cho phép giữ message không khớp binding trong một queue quan sát/điều tra thay vì drop ngay.

### 6.1. Cách đi qua AE

Ví dụ:

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.unknown"| X["orders.events<br/>direct/topic"]
    X -->|"không có binding phù hợp"| AE["orders.unroutable<br/>fanout alternate exchange"]
    AE --> Q["orders.unroutable.q<br/>durable queue"]
    Q --> OPS["Điều tra routing/headers<br/>cảnh báo và xử lý lại"]
```

Giả sử AE là fanout exchange có binding tới queue `orders.unroutable.q`. Khi một message không khớp binding của `orders.events`, RabbitMQ có thể route nó qua `orders.unroutable` vào queue dự phòng, **kể cả khi publish ban đầu đặt `mandatory=false`**.

Khi AE đã định tuyến được message tới queue dự phòng, publish không bị coi là thiếu tuyến nhận theo nghĩa phải trả về vì `mandatory`. Vì thế **chỉ bật returns không đủ để phân biệt “vào queue nghiệp vụ” và “đã chuyển qua AE”**. Nếu cần theo dõi, đo cả queue dự phòng và thiết kế cơ chế cảnh báo.

### 6.2. Khai báo bằng argument `alternate-exchange`

Ở cấp exchange, RabbitMQ cho phép đặt optional argument tên **`alternate-exchange`** khi gọi `exchange.declare`. Đoạn ví dụ sau sử dụng tên exchange riêng trong lab:

```java
// 1. Chuẩn bị exchange/queue dự phòng trước.
channel.exchangeDeclare(
        "lab.unroutable.ae", "fanout", true);
channel.queueDeclare(
        "lab.unroutable.q", true, false, false, null);
channel.queueBind(
        "lab.unroutable.q", "lab.unroutable.ae", "");

// 2. Exchange chính có alternate exchange.
Map<String, Object> arguments = new HashMap<>();
arguments.put("alternate-exchange", "lab.unroutable.ae");
channel.exchangeDeclare(
        "lab.unroutable.main", "direct",
        true, false, arguments);
```

Đây là mảnh mã giả định đã có `channel`, `Map` và `HashMap`. Cả **exchange declaration argument** và **policy definition** đều dùng khóa `alternate-exchange`. Đừng nhầm với tên cờ `mandatory` của lần publish. Nếu exchange chính đã được khai báo với arguments không tương thích, việc khai báo lại có thể tạo lỗi `PRECONDITION_FAILED`.

Trong production, cách dùng **policy** ở mục tiếp theo thường linh hoạt hơn hardcode optional arguments trong code.

### 6.3. Ưu tiên policy để dễ thay đổi

RabbitMQ khuyến nghị dùng **policy** để cấu hình alternate exchange thay vì hardcode arguments trên exchange lâu dài, giúp vận hành có thể đổi destination mà không phải sửa code, và tránh xung đột khi redeclare.

Ví dụ được chạy bởi quản trị viên:

```bash
rabbitmqctl set_policy -p / \
  AE_ORDERS '^orders\.events$' \
  '{"alternate-exchange":"orders.unroutable"}' \
  --apply-to exchanges
```

Điều kiện tiên quyết:

1. Exchange `orders.events` đã tồn tại hoặc sẽ được tạo với tên phù hợp regex.
2. Exchange `orders.unroutable` đã tồn tại và có binding dẫn tới queue đích.
3. App và hạ tầng có quyền phù hợp để khai báo/bind.
4. Queue dự phòng có độ bền, TTL, giới hạn tải và owner rõ ràng.
5. Không có client-provided arguments cùng key ưu tiên khác làm policy mất hiệu lực.

> **Thứ tự cấu hình:** Tạo AE, queue dự phòng và binding **trước** khi bật policy/traffic. Nếu AE cũng không tìm được đích, không nên mặc định rằng một queue sẽ lưu message: phải kiểm tra đường xử lý cuối cùng và giới hạn của hệ thống.

### 6.4. AE khác DLX thế nào?

| Tiêu chí | Alternate exchange (AE) | Dead-letter exchange (DLX) |
| --- | --- | --- |
| Kích hoạt | **Exchange** không route được message khi publish | **Queue** dead-letter message vì reject/nack không requeue, TTL, max-length hoặc điều kiện khác |
| Nơi đặt cấu hình | Exchange arguments/policy | Queue arguments/policy |
| Thời điểm | **Trước khi message vào queue nghiệp vụ** | **Sau khi message đã tới queue** và bị loại/chuyển |
| Lỗi giải quyết | Sai routing key, thiếu binding, chưa có queue đích | Consumer xử lý lỗi, message hết hạn, bị giới hạn hoặc delivery-limit |
| Queue quan sát riêng | Có thể cấu hình | Có thể cấu hình |
| Có thay retry không? | Không | Không tự có backoff/retry; cần thiết kế riêng |

**Ví dụ:** `orders.unknown` không khớp binding trên `orders.events` → AE. Ngược lại, `orders.created` vào `billing.orders.q` rồi Billing `basicNack(requeue=false)` → DLX của queue nếu cấu hình. Hai tuyến có thể dẫn tới hai queue giám sát khác nhau, phục vụ hai đội xử lý khác nhau.

### 6.5. AE không miễn phí

Một AE có thể làm số message **được giữ lại** tăng rất nhanh nếu producer liên tục gửi routing key sai. Queue dự phòng cần:

- Giám sát tốc độ message, Ready/Unacked, dung lượng đĩa, memory/disk alarms.
- Owner kiểm tra lỗi topology và schema/routing key.
- TTL/max-length/policy phù hợp với yêu cầu giữ bằng chứng và khả năng phục hồi; không đặt giới hạn chỉ để âm thầm làm mất dữ liệu quan trọng.
- Kiểm tra quyền, tách vhost và bảo mật payload/headers.
- Quy trình replay có kiểm soát: không tự động publish lại vô hạn cùng routing key sai.

## 7. Java client: lab tái hiện match, drop và return

Thực hành gồm **ba lần publish** trên một direct exchange **không có AE**, để dễ quan sát khác biệt. Để chạy, cần RabbitMQ ở `localhost:5672` và dependency Maven `com.rabbitmq:amqp-client` (ví dụ phiên bản 5.x tương thích). Trong lab local, user `guest` có thể dùng qua loopback nếu broker cho phép.

Topology:

```text
Direct exchange: lab.unroutable.direct

Queue:           lab.unroutable.matched.q
Binding key:     orders.created

Publish A: orders.created, mandatory=true  → queue
Publish B: orders.unknown, mandatory=false → drop
Publish C: orders.unknown, mandatory=true  → basic.return
```

### 7.1. Ví dụ Java hoàn chỉnh

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class UnroutablePublishDemo {
    private static final String EXCHANGE = "lab.unroutable.direct";
    private static final String QUEUE = "lab.unroutable.matched.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("route-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            channel.confirmSelect();

            AtomicInteger returnCount = new AtomicInteger();
            CountDownLatch oneReturn = new CountDownLatch(1);

            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        System.out.println("BASIC.RETURN: code=" + replyCode
                                + ", reason=" + replyText
                                + ", exchange=" + exchange
                                + ", routingKey=" + routingKey
                                + ", body=" + new String(
                                    body, StandardCharsets.UTF_8));
                        returnCount.incrementAndGet();
                        oneReturn.countDown();
                    });

            // A: MATCH → queue.
            channel.basicPublish(
                    EXCHANGE, "orders.created", true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "A-matched".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("A: publish confirmed");

            // B: NO MATCH + mandatory=false → drop, không return.
            channel.basicPublish(
                    EXCHANGE, "orders.unknown", false,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "B-dropped".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("B: publish confirmed (not routed)");

            // C: NO MATCH + mandatory=true → basic.return(NO_ROUTE).
            channel.basicPublish(
                    EXCHANGE, "orders.unknown", true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "C-returned".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            if (!oneReturn.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Expected a basic.return for C");
            }
            System.out.println("C: publish confirmed; returns="
                    + returnCount.get());

            // Nhận message A từ queue để kiểm chứng routing.
            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException("Expected a routed message");
            }

            try {
                System.out.println("Queue received: " + new String(
                        delivery.getBody(), StandardCharsets.UTF_8));
                channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
            } catch (Exception ex) {
                channel.basicNack(
                        delivery.getEnvelope().getDeliveryTag(), false, true);
                throw ex;
            }
        }
    }
}
```

**Kết quả mong đợi** (dòng callback có thể xuất hiện ở vị trí khác trong log):

```text
A: publish confirmed
B: publish confirmed (not routed)
BASIC.RETURN: code=312, reason=NO_ROUTE, exchange=lab.unroutable.direct,
    routingKey=orders.unknown, body=C-returned
C: publish confirmed; returns=1
Queue received: A-matched
```

**Điều kiện kiểm thử:** Chạy trên vhost lab có queue `lab.unroutable.matched.q` **chưa có message cũ**, chưa có consumer cạnh tranh và exchange `lab.unroutable.direct` **không có policy/argument alternate exchange**. Nếu queue có dữ liệu từ lần chạy trước, `basicGet` có thể nhận message cũ. Không tự purge/xóa queue production chỉ để làm ví dụ chạy đúng.

### 7.2. Đọc kết quả từng lần publish

- **A:** Routing key khớp binding, message vào queue. Khi publisher nhận confirm, điều này không chứng minh message đã được consumer xử lý.
- **B:** Routing key không khớp, `mandatory=false`, broker xử lý rồi drop; **không có return**. Publisher vẫn có thể nhận confirm ACK.
- **C:** Routing key không khớp, `mandatory=true`, broker gửi `basic.return(NO_ROUTE)` chứa payload; publisher vẫn có thể nhận confirm ACK.

Mã dùng `waitForConfirmsOrDie` để chờ confirms của channel. Trong ứng dụng có hàng nghìn publish đang chờ, nên dùng **asynchronous confirm listeners, return listeners và bảng theo dõi in-flight** thay vì block cho từng message; điều này vừa giúp thông lượng tốt hơn, vừa yêu cầu ghép kết quả chính xác.

### 7.3. Ghép `basic.return` với đúng publish

`basic.return` không mang **delivery tag** của consumer hay số thứ tự publisher-confirm một cách trực tiếp. Với nhiều publish đồng thời trên một channel, nên:

1. Gắn `messageId` hoặc correlation ID riêng trong `BasicProperties` của từng event; dùng mã này trong return listener để biết event nào bị return.
2. Theo dõi publish sequence number cho publisher confirms khi cần; Java client có `Channel#getNextPublishSeqNo()` trong confirm mode.
3. Giữ trạng thái **routed/returned, acked/nacked, timed out** riêng và chỉ đánh dấu thành công khi hợp đồng đảm bảo được.
4. Tránh chia sẻ tùy ý một Java `Channel` cho nhiều thread publish đồng thời; dùng channel riêng hoặc cơ chế tuần tự/đồng bộ phù hợp.

Việc `basicPublish` không ném exception **không đồng nghĩa** có thể xóa bản ghi outbox hay xem giao dịch đã hoàn tất.

## 8. Thử nghiệm alternate exchange riêng

Để tránh thay đổi thuộc tính của exchange `lab.unroutable.direct` đã tạo, dùng tên exchange **mới**. Ví dụ:

```java
String mainExchange = "lab.unroutable.with-ae";
String backupExchange = "lab.unroutable.backup";
String backupQueue = "lab.unroutable.backup.q";

channel.exchangeDeclare(
        backupExchange, BuiltinExchangeType.FANOUT, true);
channel.queueDeclare(backupQueue, true, false, false, null);
channel.queueBind(backupQueue, backupExchange, "");

// Khi dùng AMQP exchange declaration arguments,
// RabbitMQ hỗ trợ alternate-exchange qua argument "alternate-exchange".
Map<String, Object> args = new HashMap<>();
args.put("alternate-exchange", backupExchange);

channel.exchangeDeclare(
        mainExchange,
        BuiltinExchangeType.DIRECT,
        true,   // durable
        false,  // autoDelete
        args
);

// Không bind key orders.unknown trên mainExchange.
channel.confirmSelect();
channel.basicPublish(
        mainExchange, "orders.unknown", true,
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        "event-no-primary-route".getBytes(StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
```

Đây là **mảnh mã** giả định đã có `channel`, `BuiltinExchangeType`, `MessageProperties`, `Map` và `HashMap`. Exchange backup là fanout, có binding tới backup queue, nên message không có đường đi ở exchange chính vẫn có thể được giữ tại `lab.unroutable.backup.q`.

**Vấn đề cần hiểu:** Nếu bạn **đã khai báo** một exchange cùng tên mà trước đó không có argument alternate-exchange hoặc có giá trị khác, redeclare có thể gặp `PRECONDITION_FAILED (406)`. Không dùng code lab này để sửa trực tiếp exchange production; với tài nguyên lâu dài nên cân nhắc **policy** và quy trình quản trị topology.

### Làm sao chứng minh AE đã hoạt động?

1. Xác nhận queue backup có binding đúng.
2. Publish `orders.unknown` tới exchange chính.
3. Kiểm tra `messages_ready` trên `lab.unroutable.backup.q` hoặc consume một message từ queue backup.
4. Đối chiếu routing key và headers/payload.
5. Đăng ký return callback và ghi nhận **không có return khi AE route thành công**; không dùng riêng sự vắng mặt của return làm bằng chứng vì callback có thể chưa được cấu hình hoặc client đã disconnect.

Nếu cần hệ thống còn dữ liệu sau restart, ngoài exchange/queue durable phải dùng **persistent message**, publisher confirms, storage thích hợp và vận hành broker đúng; AE không tự biến message transient thành persistent.

## 9. Spring AMQP: publisher returns và confirms

Trong Spring Boot dùng `spring-boot-starter-amqp`, có thể bật cấu hình:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ý nghĩa:

- `publisher-confirm-type: correlated`: bật correlated publisher confirms, gắn trạng thái confirm với `CorrelationData`.
- `publisher-returns: true`: cho phép nhận thông tin message không route được.
- `template.mandatory: true`: yêu cầu broker return message không định tuyến được.

Sau đó cấu hình callback trên `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.stereotype.Component;

import jakarta.annotation.PostConstruct;
import java.util.UUID;

@Component
public class PublishingObserver {

    private final RabbitTemplate rabbitTemplate;

    public PublishingObserver(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    public void configureCallbacks() {
        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.println("UNROUTABLE: code=" + returned.getReplyCode()
                    + ", reason=" + returned.getReplyText()
                    + ", exchange=" + returned.getExchange()
                    + ", routingKey=" + returned.getRoutingKey());

            // Production: báo lỗi theo message/event ID,
            // không chỉ in log rồi bỏ dữ liệu.
        });

        rabbitTemplate.setConfirmCallback(
                (correlation, ack, cause) -> {
                    String id = correlation == null
                            ? "<no-correlation>"
                            : correlation.getId();

                    if (ack) {
                        System.out.println(
                                "Broker confirmed publish id=" + id);
                    } else {
                        System.err.println("Broker NACK id=" + id
                                + ", cause=" + cause);
                    }
                });
    }

    public void send(String body) {
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.unknown",
                body,
                correlation);
    }
}
```

**Phạm vi của ví dụ:** Giả định `orders.events` đã tồn tại và có topology thích hợp để kiểm thử. Đoạn code cho thấy callbacks nhưng **chưa có kho trạng thái gửi** hoặc cơ chế retry production. `RabbitTemplate` chỉ có một bộ callback returns/confirm theo cấu hình; nếu nhiều component cùng chỉnh callback của một template, cần tập trung xử lý tại một nơi hoặc dùng template riêng.

### Spring callback đến theo thứ tự nào?

RabbitMQ gửi return trước confirm khi một mandatory publish không route được. Spring AMQP có cơ chế phối hợp returned message với `CorrelationData`, giúp consumer của callback confirm có thể xem thông tin returned khi cấu hình phù hợp. Tuy nhiên:

- Không dùng confirm ACK **một mình** làm tín hiệu route thành công.
- Với nhiều message đồng thời, dùng `CorrelationData`, event/message ID và lưu trạng thái in-flight.
- Nếu callback return đã báo lỗi, không xóa sự kiện chưa route khỏi nguồn phát chỉ vì confirm ACK tới sau.
- Nếu timeout hoặc connection bị ngắt, trạng thái publish có thể **không xác định**. Retry an toàn cần ID ổn định và consumer idempotent.

### Spring listener không thay thế publisher returns

`@RabbitListener` chỉ đọc được message **đã vào queue**. Nếu message bị drop ở exchange vì không match binding, sẽ không có consumer exception, không có retry từ listener và không có DLQ theo cấu hình của consumer.

Đây là lý do pipeline cần bảo vệ **trước queue** bằng mandatory/returns hoặc alternate exchange, đồng thời bảo vệ **sau queue** bằng consumer acks, retry và dead-letter.

## 10. Quy trình chẩn đoán publish không đến consumer

### Bước 1 — Kiểm tra exchange thực sự đã nhận publish

- Publisher đang dùng đúng **vhost** và **exchange name**?
- Exchange có tồn tại không? Dùng tên `""` nghĩa là **default exchange**, không phải `"amq.direct"`.
- Producer có quyền `write` trên exchange không?
- Có exception đóng channel hoặc connection do `NOT_FOUND`/`ACCESS_REFUSED` không?

Nếu exchange không tồn tại, đây không phải lỗi “không khớp binding”. Broker thường đóng channel bằng lỗi protocol; cần sửa topology hoặc tên exchange trước.

### Bước 2 — Kiểm tra routing key và binding theo loại exchange

- Direct: routing key có **bằng** binding key?
- Topic: pattern `*`/`#` có khớp đúng số từ?
- Fanout: exchange có binding tới queue không?
- Headers: các header bắt buộc và `x-match` có chính xác?
- Default exchange: routing key có bằng **tên queue trong cùng vhost**?

Một typo nhỏ thường đủ để biến event quan trọng thành unroutable.

### Bước 3 — Kiểm tra queue và binding

Tại node/container có RabbitMQ CLI:

```bash
# Trạng thái exchanges.
rabbitmqctl list_exchanges -p / name type durable

# Exchange → queue bindings.
rabbitmqctl list_bindings -p / source_name destination_name \
  destination_kind routing_key

# Queue và trạng thái delivery.
rabbitmqctl list_queues -p / name durable messages_ready \
  messages_unacknowledged consumers
```

Khi dùng Docker Compose có service `rabbitmq`, thêm `docker compose exec rabbitmq` trước lệnh `rabbitmqctl`.

Kiểm tra queue có tồn tại không, có bị auto-delete/exclusive xóa không, có đúng vhost không. Nếu queue đã tồn tại và binding đúng, message có thể đã vào queue nhưng được consumer khác ack, đang unacked, hết TTL, bị policy loại bỏ hoặc qua DLX.

### Bước 4 — Kiểm tra return, confirm và AE

- `mandatory=true` chưa? Return listener có đang đăng ký **trước** publish không?
- Publisher confirms có bật và được xử lý NACK/timeout chưa?
- Exchange có `alternate-exchange` theo policy/arguments không? Message có thể nằm ở queue dự phòng.
- Có hệ thống lưu outbox/event state để truy vết message đã gửi nhưng chưa route?
- Có metrics unroutable drops/returns, số message trong AE queue, confirm latencies và channel errors?

Nếu có AE, đừng kết luận routing chính thành công chỉ vì không có return.

### Bước 5 — Tái hiện trong môi trường có kiểm soát

Dùng một exchange lab riêng và hai routing keys:

```text
orders.created → có binding
orders.missing → không có binding
```

Publish cùng payload với mandatory=false và mandatory=true, quan sát callbacks/queue. Sau đó cấu hình AE để xác nhận đường dự phòng. Không thay đổi/xóa binding của hệ thống production chỉ để tạo tình huống lỗi thử nghiệm.

## 11. Thiết kế phản ứng phù hợp theo tầm quan trọng của message

| Loại thông điệp | Khả năng chấp nhận mất | Phản ứng đề xuất khi unroutable |
| --- | --- | --- |
| Telemetry có thể lấy lại hoặc không quan trọng | Có giới hạn | Theo dõi metrics, sampling, alert mức thấp |
| Notification có thể gửi lại từ database | Tùy SLA | Mandatory/returns, trạng thái gửi, retry có giới hạn |
| Event nghiệp vụ `order.created` | Thường không thể tự ý mất | Outbox/nguồn sự kiện bền, mandatory/returns, AE nếu phù hợp, quy trình xử lý |
| Request command cần có consumer | Thường cần bảo đảm nhận trách nhiệm | Provision queue/binding trước, publisher confirm + returns, quản lý retry |
| Message retry/DLQ được republish | Không nên mất bằng chứng lỗi | Confirm publish đích mới, sau đó mới ack/xóa nguồn, idempotency |

### 11.1. Đừng retry vô hạn một routing key không khớp

Nếu không có binding, lặp lại 10.000 lần với cùng exchange và routing key **không làm broker tự tạo binding**. Thay vì retry nóng:

1. Đánh dấu sự kiện ở trạng thái `ROUTING_FAILED`, ghi exchange/routing key/ID.
2. Cảnh báo đội sở hữu topology.
3. Kiểm tra quyền, queue, binding và phiên bản contract.
4. Khắc phục topology trước.
5. Replay có kiểm soát từ nguồn phát/outbox hoặc queue dự phòng, có chống trùng.

### 11.2. Outbox và publisher confirms bổ sung cho nhau

Một luồng an toàn hơn:

```mermaid
sequenceDiagram
    participant A as Order Service
    participant DB as Database / Outbox
    participant R as RabbitMQ
    participant Q as Billing queue
    A->>DB: Commit đơn hàng + outbox event
    A->>R: Publish event với ID ổn định, mandatory=true
    alt Có route
        R->>Q: Enqueue event
        R-->>A: Publisher confirm ACK
        A->>DB: Mark sent theo chính sách
    else Không route
        R-->>A: basic.return(NO_ROUTE)
        R-->>A: Publisher confirm ACK
        A->>DB: Mark routing failed / retry later
    end
```

Ngay cả với outbox, nếu publisher nhận ACK nhưng mất kết nối trước khi ghi trạng thái `sent`, nó có thể publish lại cùng event. Vì vậy consumer vẫn cần **idempotency**, ví dụ dùng `eventId` ổn định và unique constraint trong database.

### 11.3. Vấn đề bảo mật và vận hành

- Đừng mở quyền `configure=.*` cho mọi publisher để “tự sửa binding”; topology nên do owner/provisioner quản lý.
- Hạn chế quyền `write` theo exchange và vhost; queue dự phòng/AE có thể chứa payload nhạy cảm cần quản trị truy cập chặt.
- Chú ý disk/memory alarms khi AE queue bị backlog lớn; hệ thống cần quota, TTL/length policy được cân nhắc và runbook.
- Với **quorum queue**, năng lực lưu trữ/replication ảnh hưởng xác nhận độ bền sau khi route; AE không thay quorum availability.
- Kiểm tra publisher return/NACK/timeout trong giám sát của cụm, đồng thời theo dõi Ready/Unacked, retry/DLQ và consumer throughput.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `basicPublish` không báo lỗi nhưng queue trống | Không khớp binding, `mandatory=false`, hoặc consumer đã xử lý | Bật mandatory/returns; kiểm tra Ready/Unacked và binding |
| Confirm ACK nhưng event không tới queue | Publish đã được xử lý nhưng có thể unroutable | Phân biệt returns với confirms |
| `basic.return(312, NO_ROUTE)` | Không có đích phù hợp theo đường định tuyến | Xem routing key, binding, vhost, queue tồn tại |
| Không nhận return dù key sai | `mandatory=false`, callback chưa đăng ký hoặc AE đã route | Kiểm tra cấu hình bắt returns và AE |
| `NOT_FOUND` khi publish | Exchange tên sai/không tồn tại | Khai báo exchange theo owner hoặc sửa tên |
| `PRECONDITION_FAILED` khi thêm AE | Redeclare exchange cùng tên với arguments khác | Dùng policy/migration; không đổi x-args tùy ý |
| Queue đúng tên nhưng consumer không có message | Sai vhost, message unacked/acked, TTL/DLX hoặc queue khác nhận | Kiểm tra delivery và queue metrics |
| AE queue đầy nhanh | Lỗi routing hàng loạt hoặc publisher liên tục gửi sai | Alert, dừng nguồn lỗi, sửa topology, kiểm soát backlog |
| Dùng DLX nhưng không bắt được message ban đầu unroutable | DLX chỉ kích hoạt sau khi message vào queue rồi bị dead-letter | Thêm returns/AE ở exchange |
| Retry liên tục không hết lỗi `NO_ROUTE` | Binding không tồn tại, không phải lỗi mạng tạm | Cắt retry nóng, sửa topology và replay có kiểm soát |
| Spring returns callback không chạy | Thiếu `publisher-returns`/`mandatory` hoặc template đang dùng khác | Kiểm tra RabbitTemplate, cấu hình và callback |
| Publisher không phân biệt confirm của nhiều message | Không theo dõi sequence/CorrelationData | Dùng ID ổn định, in-flight state và handlers an toàn |

## 13. Câu hỏi ôn tập và đáp án

**Câu 1.** Exchange `orders.events` (direct) chỉ có binding key `orders.created`. Publisher gửi key `orders.paid` với `mandatory=false` và nhận confirm ACK. Billing queue có chắc nhận event không?

**Đáp án:** Không. Nếu không có binding khác hoặc alternate exchange, event không có tuyến và bị drop. Confirm ACK không chứng minh message đã tới queue.

**Câu 2.** Giữ nguyên topology câu 1 nhưng dùng `mandatory=true`. Publisher nhận tín hiệu gì?

**Đáp án:** Broker gửi `basic.return` với `NO_ROUTE` (thường code 312); khi confirms bật, broker vẫn có thể ACK publish đã xử lý, sau return.

**Câu 3.** Queue đã được bind đúng nhưng tất cả consumers đang offline. Message có phải unroutable không?

**Đáp án:** Không. Message có thể vẫn được enqueue; việc chưa có consumer là vấn đề giao nhận/processing sau routing, không phải thiếu binding.

**Câu 4.** Tại sao bật publisher confirms vẫn cần mandatory/returns?

**Đáp án:** Confirms trả lời broker đã xử lý publish thế nào; returns cho biết mandatory message **không tìm được queue nhận**. Hai tín hiệu giải quyết hai câu hỏi khác nhau.

**Câu 5.** Một alternate exchange fanout có queue backup. Publisher gửi key không match binding chính với `mandatory=true`, nhưng không thấy return. Đây có thể là thành công không?

**Đáp án:** Có thể AE đã nhận và route event vào queue backup. Cần kiểm tra chính queue backup; không suy ra message đã tới queue nghiệp vụ.

**Câu 6.** Message vào Billing queue rồi consumer `basicNack(requeue=false)`. Đây là tình huống sử dụng AE hay DLX?

**Đáp án:** **DLX** của queue (nếu cấu hình) vì đây là failure **sau khi enqueue**, không phải unroutable ở exchange ban đầu.

**Câu 7.** Với topic exchange, binding `orders.*` có match routing key `orders.created.eu` không?

**Đáp án:** Không. `*` khớp đúng **một từ**, trong khi `orders.created.eu` có thêm một từ. Pattern như `orders.#` có thể khớp nếu phù hợp thiết kế.

**Câu 8.** Producer đã nhận `basic.return(NO_ROUTE)`. Có thể retry ngay vô hạn cùng routing key để “chờ broker tự cân bằng” không?

**Đáp án:** Không nên. Nếu do topology sai/missing binding, retry nóng không khắc phục. Cần cảnh báo, sửa route và replay có kiểm soát.

**Câu 9.** Producer publish vào exchange không tồn tại. Có phải RabbitMQ sẽ gửi `basic.return(NO_ROUTE)` không?

**Đáp án:** Không. Publish tới exchange không tồn tại thường gây lỗi kênh `NOT_FOUND`, khác với exchange tồn tại nhưng không có binding phù hợp.

**Câu 10.** Có thể đánh dấu event outbox là gửi thành công chỉ khi nhận confirm ACK, dù trước đó đã nhận `basic.return` không?

**Đáp án:** Không, nếu yêu cầu business là sự kiện phải vào queue nghiệp vụ. Return cho biết định tuyến thất bại; phải giữ trạng thái lỗi/chờ khắc phục và replay.

## 14. Checklist thiết kế publisher đáng tin cậy

- **Tên vhost, exchange và routing key** đã được xác minh với nguồn sự thật topology?
- **Loại exchange/bindings** phù hợp (direct/topic/fanout/headers), queue nhận tồn tại trước khi mở traffic?
- **Phân biệt unroutable và no consumers** bằng metrics Ready/Unacked và returns?
- Với event bắt buộc có đích, **`mandatory=true` và return handling** đã được cấu hình?
- **Publisher confirms** bật, có xử lý ACK/NACK, timeout và mất kết nối?
- **Correlation/event ID** ổn định để ghép các callback và xử lý retry?
- Có **alternate exchange** khi cần giữ thông điệp sai tuyến, và queue backup được giám sát?
- **AE và DLX** được phân vai rõ; không nhầm lỗi trước queue với lỗi consumer sau queue?
- Có **outbox/retry có giới hạn** cho message quan trọng và có consumer idempotency?
- Quyền AMQP, TLS, secrets, vhost và **chủ sở hữu topology** rõ ràng?
- Queue backup, retry và DLQ được giới hạn tải/retention hợp lý, có cảnh báo?
- Có kiểm thử tích hợp cho **match**, **unmatched + mandatory=false**, **unmatched + mandatory=true**, **AE**, **reconnect** và **migration binding**?

## 15. Tổng kết

**Message không khớp binding trên exchange là unroutable.** Nếu không có đường thay thế:

- Với **`mandatory=false`**, broker thường **drop** message và không gửi `basic.return`.
- Với **`mandatory=true`**, broker trả lại thông tin và payload bằng **`basic.return(NO_ROUTE)`**.
- **Publisher confirm ACK vẫn có thể xuất hiện** trong cả hai trường hợp vì confirm không đồng nghĩa đã có queue nhận.
- **Alternate exchange** có thể route message sang queue dự phòng; **dead-letter exchange** xử lý message đã vào queue rồi gặp điều kiện dead-letter.
- Queue có binding nhưng chưa có consumer **không phải** trường hợp unroutable.

Trong hệ thống RabbitMQ có nghiệp vụ quan trọng, hãy thiết kế **topology đúng + mandatory/returns + publisher confirms + lưu trạng thái gửi + consumer acknowledgements/idempotency + retry/DLQ + quan sát**. Mỗi lớp giải quyết một kiểu thất bại khác nhau; không có một cờ đơn lẻ bảo đảm message được xử lý chính xác một lần từ đầu đến cuối.

### Tài liệu tham khảo

- [RabbitMQ — Publishers: Message Routing and Unroutable Messages](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
