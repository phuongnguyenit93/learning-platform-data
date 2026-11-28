# Cờ `mandatory` và tiếp nhận `basic.return` trong RabbitMQ

## 1. Bối cảnh: publisher gửi thành công nhưng message không vào queue

Giả sử Order Service cần gửi lệnh `ReserveInventory` qua RabbitMQ. Ứng dụng gọi `basicPublish(...)` mà không nhận exception, sau đó publisher confirm trả về **ACK**. Tuy nhiên Inventory Service không thấy message nào.

Một khả năng là **exchange tồn tại nhưng không có binding nào đưa message đến queue**:

~~~text
Publisher:
  exchange   = inventory.commands
  routingKey = inventory.reserve.v2

RabbitMQ:
  direct exchange inventory.commands
  queue inventory.work có binding key inventory.reserve

Kết quả:
  inventory.reserve.v2 != inventory.reserve
  => Không có queue nhận message từ lần publish này
~~~

Khi không bật cơ chế phát hiện message không định tuyến được, publisher có thể tưởng rằng mọi thứ đã hoàn thành. Trong AMQP 0-9-1, **cờ `mandatory`** và phản hồi **`basic.return`** giúp nhận biết trường hợp này.

Bài thuộc chương **Gửi thông điệp** trong module RabbitMQ, đặt trong luồng xây dựng hệ thống nhắn tin bất đồng bộ qua Java Client hoặc Spring AMQP. Sau khi học, bạn có thể:

1. Giải thích `mandatory=true` và `mandatory=false` làm gì đối với quá trình định tuyến.
2. Xác định trường hợp broker phát `basic.return`, cấu trúc dữ liệu trả về và mã `312 NO_ROUTE` thường gặp.
3. Phân biệt **publisher return**, **publisher confirm ACK/NACK** và **consumer acknowledgement**.
4. Cài đặt callback xử lý returned messages bằng RabbitMQ Java Client và Spring AMQP.
5. Thiết kế correlation, retry, idempotency và outbox khi một message không tìm được queue.
6. Phân tích ảnh hưởng của **alternate exchange**, queue đầy, routing sai, DLX và cluster.
7. Kiểm tra, quan sát và xử lý sự cố trong một môi trường RabbitMQ lab.

> **Quy tắc cốt lõi:** `mandatory=true` phát hiện một lớp lỗi **định tuyến**; nó **không** biến việc publish thành giao dịch nghiệp vụ end-to-end và **không** thay thế publisher confirm, consumer ack hay idempotency.

## 2. Nhắc lại vị trí `mandatory` trong đường đi của message

AMQP publish gồm **exchange name**, **routing key**, cờ publish và content của message. Exchange dùng loại exchange cùng các binding để quyết định queue đích.

~~~mermaid
flowchart TB
    P["Publisher<br/>basic.publish mandatory=true"] --> X["RabbitMQ exchange"]
    X --> R{"Có ít nhất một queue đích<br/>theo routing?"}
    R -->|"Có"| Q["Route tới queue phù hợp"]
    Q --> C["Consumer nhận delivery"]
    C --> ACK["Consumer xử lý và ACK/NACK"]
    R -->|"Không"| RET["basic.return<br/>thông báo unroutable"]
    Q --> PC["Publisher confirm<br/>ACK/NACK theo kết quả broker"]
    RET --> PC
~~~

Sơ đồ giả định **không có alternate exchange** và không xét các lỗi khác. `basic.return` diễn ra **trong đường xử lý publisher**, còn consumer ACK/NACK chỉ xuất hiện **sau khi queue giao message tới consumer**.

### 2.1. Cấu trúc lời gọi Java Client

~~~java
channel.basicPublish(
    "orders.events",         // Tên exchange
    "order.created",         // Routing key
    true,                    // mandatory
    properties,              // AMQP.BasicProperties
    body                     // byte[] payload
);
~~~

Cờ `mandatory` là một **tham số riêng** của lệnh publish, không phải một custom header và cũng không phải trường `deliveryMode` của message.

Nếu dùng overload không khai báo tham số mandatory:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    body
);
~~~

Thông thường thư viện gửi với `mandatory=false` theo overload đó. Vì vậy cùng một exchange/routing key nhưng cách xử lý **unroutable** có thể khác giữa hai lệnh.

### 2.2. Ba tầng cần phân biệt

| Tầng | Câu hỏi | Cơ chế |
| --- | --- | --- |
| **Routing** | Có queue nào nhận được publish này không? | Exchange + bindings + `mandatory`/`basic.return` |
| **Broker acceptance** | Broker đã xác nhận publish chưa? | **Publisher confirms** (`basic.ack`/`basic.nack` trên publisher channel) |
| **Business consumption** | Consumer đã xử lý message đúng chưa? | Consumer ACK/NACK, transaction, idempotency và quan sát ứng dụng |

Không có một callback duy nhất có thể chứng minh đồng thời cả ba điều trên.

## 3. `mandatory=false`: điều gì xảy ra khi không có queue đích?

Giả sử direct exchange `lab.orders.direct` có binding:

~~~text
lab.orders.direct --[order.created]--> lab.orders.created
~~~

Nếu publisher gửi `routingKey=order.unknown`:

1. Exchange tìm các queue được bind với key bằng `order.unknown`.
2. Không tìm thấy queue phù hợp.
3. Nếu không có alternate exchange và `mandatory=false`, broker có thể **bỏ message vì không route được**.
4. Publisher **không nhận `basic.return`** cho trường hợp này.
5. Nếu bật publisher confirms, broker **vẫn có thể xác nhận ACK** cho publish không route được: ACK này không phải bằng chứng message đã vào queue.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ Exchange
    P->>X: basic.publish mandatory=false<br/>routingKey=order.unknown
    Note over X: Không có binding khớp
    Note over X: Không đưa message vào queue
    X-->>P: basic.ack publisher confirm (nếu bật)
    Note over P: Không có basic.return
~~~

**Khi nào có thể chấp nhận?** Ví dụ event mang tính thông báo tùy chọn, không có subscriber là trạng thái hợp lệ của hệ thống. Tuy nhiên ứng dụng vẫn cần quyết định **có cần cảnh báo khi không có subscriber** hay không thay vì phó mặc cho mặc định.

## 4. `mandatory=true`: yêu cầu trả lại message không route được

Với `mandatory=true`, nếu message không thể được định tuyến đến queue theo quy tắc áp dụng và không có cơ chế routing thay thế làm thay đổi kết quả, RabbitMQ **trả lại message cho publisher** bằng phương thức AMQP `basic.return`.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ Exchange
    P->>X: basic.publish mandatory=true<br/>routingKey=order.unknown
    Note over X: Không có queue nào khớp binding
    X-->>P: basic.return replyCode=312 NO_ROUTE<br/>exchange, routingKey, properties, body
    X-->>P: basic.ack publisher confirm (nếu bật)
    Note over P: Publish được ACK nhưng message đã RETURN
~~~

### 4.1. Ý nghĩa của `basic.return`

Một message bị return cho biết **broker không đưa được publish đó đến queue đích theo đường routing** trong trường hợp phản hồi tương ứng.

Đây **không phải**:

- Exception đồng bộ từ lời gọi `basicPublish`.
- Publisher confirm NACK.
- Consumer gửi `basicReject`/`basicNack`.
- Message đã vào dead-letter queue.
- Bằng chứng publisher không kết nối được broker.
- Một cơ chế tự động retry hay buffer message.

`basic.return` là **phản hồi bất đồng bộ** gửi ngược **trên publisher channel**. Ứng dụng cần đăng ký callback phù hợp để thu nhận, ghi nhận, cảnh báo hoặc quyết định bước xử lý tiếp theo.

### 4.2. So sánh ngắn gọn

| Kết quả publish | `mandatory=false` | `mandatory=true` |
| --- | --- | --- |
| Exchange có queue phù hợp | Broker route theo binding | Broker route theo binding |
| Không có queue phù hợp, không có alternate exchange | Message có thể bị bỏ; **không có return** | Broker gửi **`basic.return`** |
| Queue có consumer không? | Không ảnh hưởng điều kiện “có route” | Không ảnh hưởng điều kiện “có route” |
| Publisher confirm ACK | Có thể xảy ra ở cả hai | Có thể xảy ra **ngay cả khi có return** |
| Consumer ACK | Phải có consumer và delivery riêng | Hoàn toàn độc lập với `mandatory` |

Vì vậy, một queue tồn tại và binding khớp nhưng **không có consumer** vẫn được tính là message đã **route tới queue**. Publisher sẽ không nhận `basic.return` chỉ vì không có consumer online.

## 5. Cấu trúc thông điệp `basic.return`

Theo AMQP 0-9-1, `basic.return` cung cấp thông tin lý do trả lại và nội dung message:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `reply-code` | `312` | Mã phản hồi, với trường hợp phổ biến là `NO_ROUTE` |
| `reply-text` | `NO_ROUTE` | Mô tả lý do |
| `exchange` | `lab.orders.direct` | Exchange được publish |
| `routing-key` | `order.unknown` | Routing key của publish |
| Content properties | `message_id`, `content_type`, `headers` | Properties của message được trả lại |
| Body | Mảng byte JSON hoặc binary | Payload của message được trả lại |

Ví dụ log **minh họa**:

~~~text
PUBLISH exchange=lab.orders.direct routingKey=order.unknown
RETURN  replyCode=312 replyText=NO_ROUTE
        exchange=lab.orders.direct routingKey=order.unknown
        messageId=evt-2026-0109 bodyBytes=68
CONFIRM ack=true messageId=evt-2026-0109
~~~

**`312 NO_ROUTE`** là mã thường gặp khi RabbitMQ trả message unroutable. Không nên dựa vào **duy nhất một chuỗi mô tả** trong log để xử lý tất cả lỗi; hãy dùng mã, loại tín hiệu và ngữ cảnh publish.

### 5.1. `basic.return` có mang ID để ghép publisher confirm không?

Thông báo return mang lại **properties/body của message**, nhưng **không chứa publisher confirm sequence number** như một trường correlation chung được RabbitMQ tự thêm.

Nếu publisher đồng thời gửi nhiều message trên một channel, đừng giả định return thứ nhất tương ứng publish đang chờ confirm đầu tiên. Thông thường ứng dụng cần:

- `message_id` hoặc correlation ID do chính ứng dụng tạo.
- Sổ theo dõi publish đang chờ confirm (outstanding publications).
- Cơ chế correlation đúng API Java Client/Spring AMQP.
- Xử lý trạng thái không chắc chắn khi connection bị mất.

RabbitMQ **không tự điền `message_id` duy nhất** cho mọi message nếu publisher không đặt.

### 5.2. Đừng log toàn bộ returned body

Broker trả lại **toàn bộ payload** của message cùng metadata; nếu message lớn, callback nhận return cũng phải xử lý dữ liệu lớn. Không nên đưa toàn bộ JSON, token, file hay dữ liệu cá nhân vào log.

Nên log có cấu trúc: exchange, routing key, reason, message ID, thời điểm, số byte, producer instance và số lần retry, sau đó đưa thông tin cần thiết đến hệ thống theo dõi có kiểm soát.

## 6. Phân biệt `basic.return` với các tín hiệu dễ nhầm

| Tín hiệu | Hướng gửi | Mục đích | Lỗi/điều kiện điển hình |
| --- | --- | --- | --- |
| `basic.return` | **Broker → publisher** | Trả message không route được khi publish mandatory | Không có queue đích, thường `312 NO_ROUTE` |
| Publisher `basic.ack` | **Broker → publisher** | Xác nhận publish trên channel có confirms | Publish được broker xác nhận |
| Publisher `basic.nack` | **Broker → publisher** | Broker không thể xác nhận publish | Lỗi nội bộ, queue overflow/rejection trong trường hợp hỗ trợ |
| Consumer `basic.ack` | **Consumer → broker** | Xác nhận delivery đã xử lý | Consumer hoàn tất công việc |
| Consumer `basic.nack` | **Consumer → broker** | Từ chối delivery, có cờ requeue | Nghiệp vụ lỗi, có thể retry/DLX |
| `channel.close` do broker | **Broker → client** | Đóng channel khi lỗi giao thức/quyền/tài nguyên | Publish tới exchange không tồn tại, ví dụ `404 NOT_FOUND` |
| Publisher timeout/mất connection | Ứng dụng hoặc socket | Trạng thái publish chưa chắc chắn | Đứt mạng, broker restart, blocked connection |

Một **publisher confirm ACK và một `basic.return` có thể cùng xuất hiện cho cùng một publish**. Điều này hoàn toàn hợp lý: broker đã nhận và xử lý publish nhưng không tìm được queue đích.

Ngược lại, **NACK không đồng nghĩa NO_ROUTE**; NACK liên quan đến việc broker không xác nhận publication theo cơ chế publisher confirms.

## 7. Điều kiện nào làm `basic.return` được phát?

### 7.1. Những tình huống cơ bản

| Trạng thái tại thời điểm broker xử lý publish | Return khi `mandatory=true`? | Giải thích |
| --- | --- | --- |
| Exchange direct có binding khớp queue | **Không** theo tiêu chí routing | Có đích hợp lệ |
| Exchange topic không có pattern nào khớp | **Có**, nếu không có đường thay thế | Message unroutable |
| Fanout exchange có queue được bind | **Không** theo tiêu chí routing | Message được phân phối tới queue |
| Fanout exchange không có queue nào bind | **Có**, nếu không có đường thay thế | Không có đích |
| Headers exchange không có binding arguments khớp | **Có**, nếu không có đường thay thế | Routing phụ thuộc headers |
| Queue được bind nhưng chưa có consumer | **Không** | Message vẫn được route tới queue |
| Exchange không tồn tại | **Không phải return thông thường** | Lỗi `404 NOT_FOUND` thường làm channel đóng |
| Queue tồn tại nhưng bị quá giới hạn tải/overflow | **Không thể chỉ dựa vào return** | Routing khớp; broker có thể NACK/reject theo policy |
| Đường routing được đưa qua alternate exchange | **Phụ thuộc topology thay thế** | Return không còn là dấu hiệu đủ về đích nghiệp vụ |

Trong mỗi trường hợp, cần xét **loại exchange** và trạng thái topology trên broker chứ không chỉ nhìn routing key.

### 7.2. Ví dụ topic exchange

~~~text
Exchange: billing.events (type=topic)
Bindings:
  billing.audit  <- order.#
  billing.errors <- #.failed

Publish key = order.created
  => billing.audit; không return

Publish key = payment.failed
  => billing.errors; không return

Publish key = inventory.stock.changed
  => Không queue khớp => return nếu mandatory=true
~~~

### 7.3. Default exchange cũng tuân theo nguyên tắc

Default exchange có tên `""`, là một direct exchange đặc biệt; mỗi queue có binding mặc định bằng **tên queue**.

~~~java
channel.basicPublish(
    "",                 // Default exchange
    "orders.commands",  // Queue name đồng thời là routing key
    true,               // mandatory
    properties,
    body
);
~~~

Nếu queue `orders.commands` tồn tại thì broker route tới queue đó. Nếu queue không tồn tại, message sẽ không có đích qua default exchange và có thể bị return khi `mandatory=true`.

**Không nhầm:** `mandatory` không kiểm tra queue có consumer hay đang xử lý nhanh hay chậm. Nó chỉ liên quan đến quá trình publish được route.

## 8. Alternate exchange: vì sao không thấy return dù binding chính không khớp?

RabbitMQ hỗ trợ **alternate exchange (AE)**: nếu exchange chính không thể định tuyến một message, broker có thể thử gửi qua một exchange khác theo cấu hình.

~~~mermaid
flowchart TD
    P["Publisher<br/>mandatory=true"] --> MAIN["Exchange chính<br/>commerce.events"]
    MAIN --> D{"Binding chính có khớp?"}
    D -->|"Có"| Q["Queue nghiệp vụ"]
    D -->|"Không"| AE["Alternate exchange<br/>commerce.unrouted"]
    AE --> U["Queue giám sát<br/>commerce.unrouted.q"]
    U --> MON["Monitor / điều tra"]
~~~

Trong topology này, publisher gửi key `inventory.unknown` có thể **không nhận `basic.return`** vì broker đã chuyển message đến **alternate exchange**, và AE có queue giám sát nhận được.

**Kết luận quan trọng:** `mandatory=true` không phải bằng chứng message **đã tới đúng queue nghiệp vụ**. Khi có AE, một message bị thiếu binding ở exchange chính có thể đã rơi vào **queue dự phòng**. Cần theo dõi AE/queue giám sát riêng.

### 8.1. Cấu hình AE bằng Java Client

~~~java
Map<String, Object> args = new HashMap<>();
args.put("alternate-exchange", "commerce.unrouted");

channel.exchangeDeclare(
    "commerce.unrouted",
    BuiltinExchangeType.FANOUT,
    true
);
channel.queueDeclare(
    "commerce.unrouted.q", true, false, false, null
);
channel.queueBind(
    "commerce.unrouted.q",
    "commerce.unrouted",
    ""
);
channel.exchangeDeclare(
    "commerce.events",
    BuiltinExchangeType.TOPIC,
    true,
    false,
    args
);
~~~

Đoạn trên cần import `java.util.Map`, `java.util.HashMap` và `com.rabbitmq.client.BuiltinExchangeType`. Nếu exchange đã tồn tại nhưng khai báo khác arguments/type, có thể gặp `PRECONDITION_FAILED`; với hệ thống thật, nên quản lý AE bằng policy khi phù hợp và xác nhận topology trước rollout.

AE không tự sửa routing key sai hay business contract: nó tạo **đường lưu/quan sát khác**. Từ đó hệ thống có thể cảnh báo và xử lý lại theo quy trình đã định.

### 8.2. AE khác DLX

| Alternate exchange | Dead-letter exchange |
| --- | --- |
| Thường được dùng khi **publish ban đầu không route được** từ exchange chính | Được dùng khi **message đã ở queue** nhưng bị dead-letter theo các nguyên nhân áp dụng |
| Cấu hình cho exchange | Cấu hình cho queue qua arguments/policy |
| Có thể nhận message trước khi consumer nào xử lý | Xuất hiện sau các điều kiện như reject, TTL, delivery limit, max-length |
| Hữu ích cho việc thu nhận unroutable messages | Hữu ích cho retry, quarantine, DLQ và phân tích lỗi |
| Không bảo đảm consumer xử lý thành công | Không bảo đảm xử lý lại thành công |

## 9. Publisher confirm và thứ tự return trước confirm

Khi publisher bật confirm mode, RabbitMQ có thể gửi **`basic.return` trước `basic.ack`** cho một message mandatory bị unroutable. Đây là hành vi quan trọng để ứng dụng không nhầm confirm ACK thành “route thành công”.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    P->>B: confirm.select
    B-->>P: confirm.select-ok
    P->>B: basic.publish(mandatory=true, key=missing)
    B-->>P: basic.return(NO_ROUTE, content)
    B-->>P: basic.ack(publisher confirm)
    Note over P: RETURNED + CONFIRMED<br/>không phải CONSUMED
~~~

**Phân biệt thứ tự trên đường truyền với callback trong chương trình:** Các callback Java/Spring được dispatch bất đồng bộ và có thể cần cơ chế đồng bộ/ghi trạng thái để ứng dụng kết luận đã xử lý return. Không nên đặt một `sleep(100)` ngẫu nhiên rồi coi kết quả là hoàn toàn chắc chắn.

### 9.1. Đặt trạng thái cho từng message

Một state machine hữu ích cho publisher:

~~~text
CREATED
  -> SUBMITTED
      -> RETURNED_UNROUTABLE
      -> CONFIRMED_ACK
      -> CONFIRMED_NACK
      -> UNKNOWN_CONNECTION_LOST
~~~

**Các trạng thái không loại trừ nhau theo kiểu một enum duy nhất**: một message có thể vừa **RETURNED** vừa **CONFIRMED_ACK**. Nên lưu ít nhất hai chiều:

- **brokerOutcome**: `ACK`, `NACK` hoặc `UNKNOWN`.
- **routingOutcome**: `RETURNED`, `NOT_RETURNED_YET` hoặc `EXPECTED_ROUTED` theo bằng chứng có được.

Khi có AE, trạng thái “không return” vẫn không chứng minh đã tới **queue nghiệp vụ**. Muốn kiểm chứng business destination, phải có ứng dụng/queue metrics hoặc một acknowledgement nghiệp vụ ở tầng cao hơn.

## 10. Java Client: ví dụ đầy đủ bắt `basic.return`

Ví dụ dưới đây dùng RabbitMQ Java Client qua Maven artifact `com.rabbitmq:amqp-client`, broker lab `localhost:5672` và một tài khoản có quyền declare/bind/publish trong vhost. Cấu hình user/password bằng biến môi trường `RABBITMQ_USER` và `RABBITMQ_PASSWORD`.

### 10.1. Kịch bản kiểm thử

- Exchange direct `lab.mandatory.events`.
- Queue durable `lab.mandatory.orders`.
- Binding key `order.created`.
- Message thứ nhất publish với routing key `order.created` ⇒ **được route**.
- Message thứ hai publish với routing key `order.unknown` ⇒ **được return**.
- Cả hai có thể được broker **publisher confirm ACK**; return không biến ACK thành NACK.

### 10.2. Chương trình Java

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class MandatoryReturnLab {

    private static final String EXCHANGE = "lab.mandatory.events";
    private static final String QUEUE = "lab.mandatory.orders";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("mandatory-return-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Broker khong tu cho biet return qua gia tri
            // tra ve cua basicPublish; can callback.
            CountDownLatch returnedUnknown = new CountDownLatch(1);

            channel.addReturnListener(returned -> {
                String messageId =
                    returned.getProperties().getMessageId();

                System.out.println(
                    "RETURN code=" + returned.getReplyCode()
                    + " reason=" + returned.getReplyText()
                    + " exchange=" + returned.getExchange()
                    + " routingKey=" + returned.getRoutingKey()
                    + " messageId=" + messageId
                    + " bodyBytes=" + returned.getBody().length
                );

                if ("evt-unknown".equals(messageId)) {
                    returnedUnknown.countDown();
                }
            });

            channel.confirmSelect();

            publish(channel, "order.created", "evt-good");
            publish(channel, "order.unknown", "evt-unknown");

            // Confirm ACK khong chung minh route thanh cong.
            channel.waitForConfirmsOrDie(5_000);

            // Chi lab nay BIET truoc co mot return mong doi.
            // Khong nen poll/await moi message theo cach nay trong
            // publisher throughput cao.
            boolean observed =
                returnedUnknown.await(5, TimeUnit.SECONDS);

            if (!observed) {
                throw new IllegalStateException(
                    "Expected basic.return for order.unknown");
            }

            System.out.println(
                "Confirm completed; mandatory return was observed");
        }
    }

    private static void publish(
            Channel channel, String key, String messageId)
            throws Exception {

        byte[] body =
            ("{\"eventId\":\"" + messageId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("utf-8")
                .messageId(messageId)
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            EXCHANGE,
            key,
            true,  // mandatory
            properties,
            body
        );
    }
}
~~~

**Giải thích kết quả:**

- Message `evt-good` có binding `order.created` nên vào queue; không tạo return từ việc thiếu consumer.
- Message `evt-unknown` không khớp binding nào trong topology lab ⇒ thường nhận `basic.return` với `replyCode=312`, `replyText=NO_ROUTE`.
- `waitForConfirmsOrDie` có thể hoàn thành cho cả hai publish; chương trình vẫn biết một message đã **RETURNED** nhờ callback riêng.
- `CountDownLatch` được dùng **chỉ vì lab biết trước cần quan sát một return**. Production không được chờ một return cho mỗi publish thành công; đa số message sẽ không return.
- Code dùng một channel tuần tự; tránh cho nhiều Java threads gọi `basicPublish` đồng thời trên một `Channel`.
- Nếu queue có sẵn message, chạy lại chương trình có thể làm backlog của message `evt-good` tăng; lab không tự purge hay xóa queue.

### 10.3. Trường hợp chênh lệch kỳ vọng

Nếu không thấy return trong lab, kiểm tra:

1. Có binding khác dẫn `order.unknown` tới queue không?
2. Exchange `lab.mandatory.events` có cấu hình AE không?
3. Publisher đang kết nối đúng virtual host không?
4. Return listener có đăng ký **trước** khi publish không?
5. Callback có đang ném exception hay bị chặn không?
6. Exchange/queue type và tên có đúng cấu hình đã định không?

Không mặc định kết luận RabbitMQ “không hỗ trợ mandatory” khi một bài lab dùng topology khác dự kiến.

## 11. Nhận return bất đồng bộ trong publisher nhiều message

Ví dụ console chỉ gửi hai message rồi chờ. Trong ứng dụng production, publisher có thể gửi hàng nghìn event/giây và giữ nhiều confirms đang chờ.

### 11.1. Vấn đề correlation

Một `basic.return` có:

~~~text
replyCode, replyText,
exchange, routingKey,
properties, body
~~~

Một publisher confirm có **delivery tag/sequence number trên publisher channel**. Return không tự mang cùng confirm sequence number. Khi dùng song song, cần thiết kế cách ghép:

- Đặt `message_id` hoặc correlation header ổn định trong properties.
- Theo dõi các publish đang chờ confirm qua sequence number theo cơ chế Java Client.
- Ghi nhận **return** bằng message ID, định tuyến và lý do.
- Ghi nhận **confirm** bằng confirm sequence number rồi liên kết với record publish tương ứng.
- Chuyển trạng thái record khi có ACK/NACK/RETURN/timeout/mất connection.
- Dùng outbox hoặc persistent journal khi cần khôi phục qua restart.

**Không giả định** “return tiếp theo tương ứng confirm tiếp theo” khi nhiều publish in-flight, nhiều channel hoặc callback khác thread.

### 11.2. Đừng xử lý nghiệp vụ nặng trực tiếp trong callback

Return callback có thể chạy trên đường xử lý dispatch của client. Tránh:

- Gọi network API chậm hoặc transaction database dài ngay trong callback.
- Chạy vòng retry vô hạn ngay trên channel callback.
- Log nguyên payload vài MiB của message bị return.
- Gọi `basicPublish` lặp vô hạn với chính exchange/key đang sai.

Thường tốt hơn là callback **ghi nhận sự kiện/correlation** và giao cho một worker/queue nội bộ có giới hạn. Nếu yêu cầu không mất returned message khi tiến trình crash, phải có **nguồn dữ liệu bền vững của bản publish gốc** như transactional outbox; một callback chỉ nằm trong RAM không tạo durability.

### 11.3. Dùng channel đúng cách

RabbitMQ Java Client không khuyến nghị share một đối tượng `Channel` cho nhiều thread publish đồng thời. Với nhiều publisher:

- Dùng channel riêng theo thread hoặc pool độc quyền.
- Mỗi channel theo dõi confirms của chính mình.
- Gắn return callback trên channel mà publisher sử dụng.
- Đảm bảo channel/connection sống đủ lâu để nhận callback và confirm.
- Khi shutdown, ngừng nhận publish mới, chờ confirms và xử lý trạng thái chưa chắc chắn.

## 12. Spring Boot: bật publisher returns và confirms

Trong Spring AMQP, ứng dụng thường gửi qua `RabbitTemplate`. Để tiếp nhận returned messages, phải cấu hình **cả broker connection factory và template** phù hợp.

Ví dụ `application.yml` cho môi trường lab:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me

    # Broker co the tra lai unroutable mandatory messages.
    publisher-returns: true

    # Theo doi broker ACK/NACK cua publish.
    publisher-confirm-type: correlated

    template:
      mandatory: true
~~~

**Các cấu hình có vai trò khác nhau:**

| Cấu hình | Tác dụng |
| --- | --- |
| `spring.rabbitmq.publisher-returns=true` | Bật hỗ trợ publisher returns tại Spring connection factory |
| `spring.rabbitmq.template.mandatory=true` | Gửi publish với cờ mandatory |
| `spring.rabbitmq.publisher-confirm-type=correlated` | Bật publisher confirms với correlation data |
| `RabbitTemplate.ReturnsCallback` | **Nhận** returned message và quyết định cách xử lý |
| `RabbitTemplate.ConfirmCallback` hoặc `CorrelationData` | **Nhận** publisher confirm và theo dõi kết quả publish |

**Bật các properties không tự tạo nghiệp vụ retry hoặc cảnh báo.** Nếu không đăng ký/đọc callback, ứng dụng có thể vẫn bỏ sót dấu hiệu returned message tại tầng nghiệp vụ.

Với thông tin xác thực production, hãy dùng environment variables, secret manager hoặc phương án quản lý cấu hình an toàn; không commit mật khẩu thật vào Git.

### 12.1. Spring `AUTO` acknowledgement không liên quan đến returns

Cấu hình `publisher-returns` áp dụng cho **publisher**. Còn `@RabbitListener` và `acknowledge-mode=AUTO` trong listener container liên quan đến **consumer ACK**. Đừng nhầm chúng chỉ vì đều được đặt trong `spring.rabbitmq`.

## 13. Spring AMQP: đăng ký `ReturnsCallback` và `ConfirmCallback`

Ví dụ dưới đây sử dụng một `RabbitTemplate` do Spring Boot quản lý. Callback được đăng ký **một lần khi khởi tạo bean**, không đặt trong mỗi HTTP request.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublisherFeedbackCallbacks {

    public PublisherFeedbackCallbacks(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setReturnsCallback(returned -> {
            String messageId =
                returned.getMessage()
                    .getMessageProperties()
                    .getMessageId();

            System.err.println(
                "RETURN messageId=" + messageId
                + ", code=" + returned.getReplyCode()
                + ", text=" + returned.getReplyText()
                + ", exchange=" + returned.getExchange()
                + ", routingKey=" + returned.getRoutingKey()
            );

            // Production: ghi nhan RETURN theo messageId,
            // khong retry vo han ngay trong callback.
        });

        rabbitTemplate.setConfirmCallback(
            (correlationData, ack, cause) -> {
                String correlationId = correlationData == null
                    ? "unknown"
                    : correlationData.getId();

                if (ack) {
                    System.out.println(
                        "CONFIRM ACK correlationId=" + correlationId);
                } else {
                    System.err.println(
                        "CONFIRM NACK correlationId=" + correlationId
                        + ", cause=" + cause);
                }

                // ACK o day la ACK publisher, khong phai ACK consumer.
            }
        );
    }
}
~~~

**Giới hạn API:** Một `RabbitTemplate` chỉ có một callback returns và một callback confirms theo cơ chế đăng ký trực tiếp; nếu nhiều component cùng gọi setter, component sau có thể ghi đè callback trước. Trong hệ thống thật, đặt việc ghi nhận publish feedback vào một thành phần tập trung.

Spring AMQP có cơ chế tích hợp với `CorrelationData` để giữ trạng thái return/confirm theo message. Khi thiết kế hệ thống cần độ tin cậy cao, ưu tiên dùng correlation-data future và trạng thái returned message theo **đúng phiên bản Spring AMQP đang triển khai**, thay vì chỉ dựa vào `System.out.println`.

### 13.1. Publish message có ID ổn định

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbit;

    public OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishCreated(String eventId, String json) {
        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8),
            props
        );

        rabbit.send(
            "lab.mandatory.events",
            "order.created",
            message,
            new CorrelationData(eventId)
        );
    }
}
~~~

Ở đây:

- `eventId` là ID của **logical event**, nên được giữ nguyên khi retry cùng event.
- `MessageProperties.messageId` giúp nhận diện returned message.
- `CorrelationData(eventId)` giúp theo dõi publisher confirm tương ứng ở Spring.
- `rabbit.send(...)` gửi message nhưng không đồng nghĩa handler consumer đã xử lý.

Để code chạy được, phải khai báo exchange/queue/binding phù hợp hoặc có RabbitAdmin quản lý topology. Nếu publish vào exchange chưa tồn tại, có thể gặp channel exception thay vì `basic.return`.

### 13.2. Spring `ReturnedMessage` có gì?

Đối tượng callback `returned` trong `ReturnsCallback` cung cấp:

- `returned.getReplyCode()`.
- `returned.getReplyText()`.
- `returned.getExchange()`.
- `returned.getRoutingKey()`.
- `returned.getMessage()` — gồm body và Spring `MessageProperties`.

Nhờ đó ứng dụng có thể ghi event ID, routing key, phiên bản schema hoặc nguyên nhân để báo động và đối soát. Không nên parse payload untrusted hoặc lưu trọn body ở mọi log chỉ vì callback có sẵn bytes.

## 14. Spring AMQP: khai báo topology và thử hai trường hợp

Tạo direct exchange với binding đúng `order.created`:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MandatoryLabTopology {

    @Bean
    DirectExchange mandatoryEventsExchange() {
        return new DirectExchange(
            "lab.mandatory.events", true, false);
    }

    @Bean
    Queue mandatoryOrdersQueue() {
        return new Queue("lab.mandatory.orders", true);
    }

    @Bean
    Binding mandatoryOrdersBinding(
            Queue mandatoryOrdersQueue,
            DirectExchange mandatoryEventsExchange) {
        return BindingBuilder.bind(mandatoryOrdersQueue)
            .to(mandatoryEventsExchange)
            .with("order.created");
    }
}
~~~

Sau đó thử hai lời gọi:

~~~java
publisher.publishCreated(
    "evt-good",
    "{\"eventId\":\"evt-good\"}"
);

// Dung RabbitTemplate voi routing key khong co binding.
rabbitTemplate.convertAndSend(
    "lab.mandatory.events",
    "order.unknown",
    "{\"eventId\":\"evt-unknown\"}"
);
~~~

**Kỳ vọng:**

- Lời gọi thứ nhất: message route vào `lab.mandatory.orders`, không phát return vì thiếu binding.
- Lời gọi thứ hai: callback return được gọi nếu `mandatory=true`, publisher returns được bật và topology không có binding/AE nào khác nhận key này.
- Hai lời gọi vẫn có thể nhận confirm ACK nếu broker xác nhận publish.
- Trong lời gọi `convertAndSend` đơn giản, nếu không đặt `messageId`/`CorrelationData`, callback có thể **không có ID ứng dụng như mong muốn**. Production nên gắn ID cho từng logical event.

Spring RabbitAdmin thường tự khai báo các bean topology trong Spring Boot khi cấu hình phù hợp và có đủ quyền. Nếu queue không xuất hiện, kiểm tra permissions, vhost, RabbitAdmin và thời điểm kết nối.

## 15. Return callback: nên retry thế nào?

Một returned message thường là **lỗi routing/configuration hoặc sai hợp đồng**, không phải chỉ là “mạng chậm một lát”. Retry y nguyên exchange + routing key khi không có binding thường tạo vòng lặp không có lợi.

### 15.1. Phân loại nguyên nhân

| Tình huống | Đánh giá | Hành động gợi ý |
| --- | --- | --- |
| Routing key bị typo | Lỗi hợp đồng publisher | Sửa code/config, cảnh báo, giữ bản publish gốc |
| Queue mới chưa được deploy/bind | Sai thứ tự rollout | Hoàn tất topology trước rồi retry có kiểm soát |
| Subscriber đã ngừng và queue auto-delete biến mất | Sai lifecycle cho nghiệp vụ cần backlog | Xem lại queue durable/ownership |
| Exchange có alternate exchange | Message có thể đang ở queue giám sát | Kiểm tra AE, không tự retry vô hạn |
| Event tùy chọn không có subscriber | Có thể là trạng thái hợp lệ | Chấp nhận theo chính sách; giảm báo động giả |
| Queue đầy và reject publish | Không nhất thiết có return | Xử lý NACK/backpressure, tăng khả năng tiêu thụ hoặc điều chỉnh policy |
| Connection mất trước khi nhận feedback | Kết quả chưa xác định | Retry an toàn nhờ event ID và outbox |
| Publish tới exchange không tồn tại | Channel exception | Tạo/kiểm tra exchange, không chờ return |

### 15.2. Quy tắc retry an toàn

1. Lưu **bản publish gốc** hoặc một reference bền vững nếu không thể mất event.
2. Giữ `eventId/messageId` ổn định qua các lần retry cùng logical event.
3. Phân loại lỗi **có thể tự hồi phục** (topology sắp được deploy) và lỗi **cấu hình vĩnh viễn** (key sai theo hợp đồng).
4. Chỉ retry khi có tín hiệu topology đã được sửa hoặc với backoff/giới hạn rõ.
5. Áp dụng idempotency phía consumer, vì retry sau timeout có thể tạo trùng.
6. Đo số returned messages và đưa sự cố liên tục đến người vận hành.
7. Với command quan trọng, cân nhắc **outbox** thay vì chỉ giữ dữ liệu trong bộ nhớ callback.

**Không nên** đẩy mọi return thẳng vào một DLQ bằng cách giả định RabbitMQ sẽ tự dead-letter chúng. Message chưa route vào queue nên **không có consumer delivery** để NACK; cơ chế DLX của queue không tự áp dụng. Nếu cần giữ message không route được, sử dụng AE hoặc cơ chế lưu/outbox do ứng dụng quản lý.

## 16. Khi nào `mandatory` không đủ?

### 16.1. Queue đích có nhưng consumer không hoạt động

~~~text
Publisher -> Exchange -> Queue A (binding khớp)
                              |
                              +-- consumers = 0
~~~

Publish đã route vào queue A, vì vậy không có `basic.return` chỉ vì không có consumer. Message có thể đang chờ rất lâu. Cần quan sát `messages_ready`, consumer count, message age và độ trễ xử lý.

### 16.2. Consumer lỗi rồi NACK

Message đã vào queue và được giao, sau đó consumer gặp exception và gửi `basic.nack`. Đây là lỗi **phía consumer**; publisher không nhận `basic.return` ngược lại cho cùng message do consumer fail.

### 16.3. Message có vào queue nhưng không bền vững

Một message non-persistent vào non-durable queue có thể mất khi broker restart. `mandatory=true` không đảm bảo durable storage. Cần thiết kế queue type, durable queue, persistent delivery, publisher confirms và HA phù hợp.

### 16.4. Quorum queue vẫn cần giám sát

Một message có thể được route vào quorum queue nhưng replication/leader hoặc resource limits ảnh hưởng publisher confirm latency, NACK và availability. `mandatory` không kiểm tra số replica khỏe, không thay thế quorum reliability và không đảm bảo exactly-once.

### 16.5. Queue đầy hoặc publisher bị chặn

RabbitMQ có memory/disk alarms và queue overflow policies. Khi queue đầy, broker có thể phản hồi **publisher NACK** hoặc ngăn publisher tiếp tục gửi theo tình huống. Return không phải tín hiệu tổng quát cho mọi kiểu từ chối vào queue.

Nếu broker bị block/flow, publisher có thể chậm hoặc timeout trước khi có confirm; cần ứng dụng có backpressure, timeout và retry có giới hạn.

### 16.6. Mất kết nối giữa publish và callback

Nếu connection đứt sau khi gửi `basic.publish` nhưng trước khi nhận return/confirm, ứng dụng không thể từ sự im lặng suy ra publish thành công hay thất bại. Kết quả là **UNKNOWN**, không phải mặc định là routed.

## 17. Vai trò của `mandatory` trong hệ thống nhiều queue

Khi exchange route message đến **nhiều queue**, cờ `mandatory` chỉ giúp xác định tình huống **không có đích nào nhận theo routing** (trong điều kiện áp dụng).

Ví dụ:

~~~text
Publisher: routingKey=order.payment.failed

Topic exchange:
  Queue billing.events <- order.payment.*
  Queue audit.events   <- order.#
  Queue alerts.events  <- #.failed
~~~

Cả ba queue khớp, nên không có return chỉ vì một queue không có consumer hoặc downstream của một service bị lỗi. Đây là **ba luồng delivery/ack độc lập**.

### 17.1. Khi một queue bị overflow

Giả sử `billing.events` đã đầy và có `overflow=reject-publish`, trong khi hai queue còn lại chấp nhận message. Broker có thể gửi publisher NACK khi một queue từ chối publish, dù các queue khác có thể đã nhận bản message.

**Không được coi NACK là bằng chứng chắc chắn mọi queue đều chưa nhận message**; retry không có idempotency có thể gây lặp xử lý ở những queue đã nhận. `mandatory` cũng không thay thế cơ chế giám sát **từng queue**.

### 17.2. Một lần publish, nhiều consumer

Hai consumer đọc **cùng queue** thường là competing consumers; việc queue có bao nhiêu consumer không làm tăng điều kiện routing của exchange. Ngược lại, mỗi service có queue riêng thì một publish có thể vào nhiều queue.

Phải hiểu topology thực để xác định mức độ tin cậy của publish và các loại lỗi có thể xảy ra.

## 18. Tương quan với dead-letter và retry

### 18.1. `basic.return` không phải dead-letter

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Exchange"]
    E -->|"Không queue đích,<br/>mandatory=true"| R["basic.return tới publisher"]
    E -->|"Có queue đích"| Q["Work Queue"]
    Q --> C["Consumer"]
    C -->|"ACK"| OK["Hoàn tất"]
    C -->|"NACK requeue=false"| DLX["Dead-letter exchange<br/>nếu có cấu hình"]
    DLX --> DQ["DLQ"]
~~~

Hai đường xử lý khác nhau:

- **Return:** xảy ra ở **bước publish/routing**, trước khi có queue consumer.
- **Dead-letter:** xảy ra khi **một message ở queue** đáp ứng điều kiện dead-letter, chẳng hạn bị reject, hết TTL, vượt delivery limit hoặc max-length theo cơ chế tương ứng.

Nếu muốn thu lại mọi event bị thiếu subscriber, có thể dùng AE; nếu muốn xử lý các message consumer không thể xử lý, dùng DLX/DLQ. Có thể cần cả hai.

### 18.2. Retry có thể thay đổi routing key

Một message từ work queue được dead-letter sang DLX có thể dùng routing key gốc hoặc key override qua `x-dead-letter-routing-key`. Khi topology thay đổi, cần kiểm tra binding ở từng chặng.

`mandatory` của **publish ban đầu** không thể bảo đảm rằng những lần dead-letter/republish nội bộ về sau sẽ vào đúng queue mong muốn. Hãy quan sát DLQ và tuyến retry riêng.

### 18.3. Consumer idempotency vẫn bắt buộc khi cần

Nếu publisher thấy return rồi sửa topology và gửi lại, consumer có thể nhận cùng logical event sau khi hệ thống khôi phục. Nếu publisher không nhận confirm do mạng đứt, gửi lại có thể gây trùng ngay cả khi **không có return**. Vì vậy dùng event ID ổn định và transaction/idempotency ở consumer khi side effect không được lặp.

## 19. Quan sát `basic.return` trong vận hành

### 19.1. Theo dõi phía ứng dụng

Một bộ log/metrics hợp lý:

| Số liệu | Ý nghĩa |
| --- | --- |
| `publisher_returns_total` theo exchange/key/reason | Tỷ lệ message không route được |
| `publisher_confirms_ack_total` | Broker xác nhận publish |
| `publisher_confirms_nack_total` | Broker từ chối xác nhận |
| `publisher_confirm_latency_ms` | Độ trễ xác nhận |
| `outstanding_publications` | Số publish còn chờ feedback |
| `routing_unknown_total` | Kết quả chưa xác định vì mất kết nối/timeout |
| `consumer_ack_total`, `consumer_error_total` | Kiểm chứng phía consumer |
| `queue_messages_ready`, `queue_messages_unacked` | Backlog và in-flight |
| `alternate_queue_depth` | Message bị chuyển tới AE/queue giám sát |

Đây là **tên metric ứng dụng gợi ý**, không phải toàn bộ tên metric mặc định của RabbitMQ hoặc Prometheus exporter. Tùy môi trường hãy ánh xạ vào hệ thống quan sát thực tế.

### 19.2. Tìm sai topology trong Management UI

Nếu RabbitMQ Management Plugin hoạt động tại `http://localhost:15672`:

1. Mở **Exchanges**, xác định exchange publisher thật sự dùng.
2. Kiểm tra **Type**: direct, topic, fanout, headers.
3. Xem các **Bindings** đi tới queue nào và binding key/arguments.
4. Kiểm tra exchange có **alternate exchange** không.
5. Mở **Queues and Streams**, xác nhận queue đích tồn tại, có Ready/Unacked/consumer count.
6. Publish message thử trong **lab**, đặt đúng routing key và quan sát kết quả tại queue.
7. Đối chiếu log ứng dụng: return, confirm, channel close, vhost và app instance.

Management UI không thay thế việc đăng ký return callback trong publisher thực tế. Nếu test bằng UI, hãy kiểm tra tùy chọn publish/mandatory của **đúng phiên bản UI/API** thay vì mặc định nó giống Java Client.

### 19.3. Kiểm tra bằng CLI

Với Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Nếu ứng dụng dùng virtual host khác `/`, chọn vhost phù hợp khi đọc topology. Những lệnh này chỉ quan sát cấu hình/trạng thái; chúng **không tự làm callback return phát sinh**. Cần publisher thật sự gửi message mandatory tới route không có queue đích.

## 20. Checklist xử lý sự cố “publisher không thấy message”

Một trình tự điều tra có thể dùng trong incident:

| Bước | Câu hỏi | Kiểm tra |
| --- | --- | --- |
| 1 | Publisher có kết nối broker/vhost đúng không? | Host, port, username, virtual host, TLS |
| 2 | Exchange có tồn tại không? | Exchange name/type, channel `404 NOT_FOUND` |
| 3 | Routing key có đúng hợp đồng không? | Case, dấu chấm, số đoạn, typo |
| 4 | Binding key/pattern có khớp không? | Direct exact, topic `*`/`#`, headers |
| 5 | Có alternate exchange không? | AE và queue giám sát |
| 6 | `mandatory` có thật sự được bật trên publish không? | Java overload hoặc Spring template setting |
| 7 | Có return callback trước lúc gửi không? | Java `addReturnListener`, Spring `ReturnsCallback` |
| 8 | Có publisher confirm và trạng thái ACK/NACK không? | Confirm listener/future, timeout |
| 9 | Queue đích có message nhưng consumer lấy ngay? | Ready, Unacked, consumer count, ACK rate |
| 10 | Queue có TTL, overflow, DLX hoặc resource alarm? | Policies, broker log, queue metrics |
| 11 | Có message trùng khi retry không? | Event ID, outbox, processed-event record |
| 12 | Đã tái cấu hình hoặc restart làm callback mất hiệu lực? | Connection/channel lifecycle và framework recovery |

Đừng kết luận rằng một publisher “không có return” đồng nghĩa message đã đến đích nghiệp vụ. Điều đó có thể do **mandatory bị tắt**, **AE đang nhận**, **callback chưa đăng ký** hoặc **connection đã mất**.

## 21. Bài thực hành có kiểm soát

Mục tiêu là tạo ba tình huống khác nhau: **routable**, **unroutable mandatory** và **unroutable non-mandatory** trên một broker lab.

### 21.1. Chuẩn bị

- RabbitMQ chạy bằng Docker/Compose, có AMQP port `5672` và Management UI `15672`.
- Java Client hoặc Spring Boot kết nối với user lab có quyền declare/bind/publish.
- Exchange `lab.mandatory.events` loại **direct**.
- Queue `lab.mandatory.orders`, durable.
- Binding `lab.mandatory.events --[order.created]--> lab.mandatory.orders`.
- Xác nhận **không có AE** và **không có binding `order.unknown`** ở exchange lab.

### 21.2. Bảng thử nghiệm

| Case | Routing key | `mandatory` | Dự đoán | Publisher confirm |
| --- | --- | :---: | --- | --- |
| A | `order.created` | `true` | Message vào queue, **không có return** | Có thể ACK |
| B | `order.unknown` | `true` | Message **return**, thường `312 NO_ROUTE` | Vẫn có thể ACK |
| C | `order.unknown` | `false` | Không route, **không có return** | Vẫn có thể ACK |
| D | `order.created` | `false` | Message vào queue | Có thể ACK |

Các dự đoán giả định broker ổn định, không có resource error, queue/binding tồn tại, confirm mode được bật và không có AE. Nếu có NACK hoặc exception, xác minh nguyên nhân riêng.

### 21.3. Các bước

1. Khởi chạy `MandatoryReturnLab`; ghi lại event ID, mã return và confirm feedback.
2. Quan sát `lab.mandatory.orders`: message `evt-good` vào queue; message `evt-unknown` không vào queue này.
3. Thay lời gọi publish cho key `order.unknown` thành `mandatory=false`; chạy lại trong lab và kiểm tra callback không nhận return cho lần publish đó.
4. Thêm một binding `order.unknown` tới **queue lab khác**; chạy lại với `mandatory=true` và xác nhận không có return khi key có đường đi.
5. Dùng topic exchange khác và pattern `order.#`; kiểm tra key `order.unknown` khớp nếu cùng exchange có binding này.
6. Thêm alternate exchange và queue giám sát trong môi trường lab; quan sát returned messages thay đổi và message vào alternate queue.
7. Thử consumer dừng hoạt động nhưng queue/binding vẫn còn: xác nhận publish **không return chỉ vì không có consumer**.
8. Xem metrics/CLI; ghi nhận sự khác nhau giữa return, confirm và consumer ACK.

**Không thực hành các bước thử mất message, purge, delete queue hoặc thay đổi binding trên broker production.** Khi muốn thử tính bền vững, dùng vhost/queue lab riêng và điều kiện được kiểm soát.

### 21.4. Phiếu ghi kết quả

| Test | Exchange | Routing key | Mandatory | Return code | Confirm | Queue nhận |
| --- | --- | --- | :---: | --- | --- | --- |
| A | `lab.mandatory.events` | `order.created` | true | … | … | … |
| B | `lab.mandatory.events` | `order.unknown` | true | … | … | … |
| C | `lab.mandatory.events` | `order.unknown` | false | … | … | … |
| D | `lab.mandatory.events` | `order.created` | false | … | … | … |

Hãy ghi **kết quả thật**, đặc biệt nếu có AE hoặc những binding khác làm kết quả không giống dự đoán.

## 22. Các tình huống thiết kế thực tế

### Tình huống A — Command quan trọng không được “biến mất”

Order Service phát `inventory.reserve` và Inventory Worker phải nhận. Nếu publisher dùng `mandatory=false`, một lỗi binding có thể làm message không đến queue.

**Thiết kế đề xuất:** queue bền vững có topology khai báo trước, `mandatory=true`, publisher returns, confirms, outbox, và consumer idempotency. Trả lỗi/cảnh báo hoặc đưa tác vụ vào trạng thái cần xử lý khi NO_ROUTE; không retry vô hạn cùng key sai.

### Tình huống B — Event thông báo không có subscriber

Một event `catalog.viewed` có thể không được service nào subscribe trong một vài môi trường thử nghiệm.

**Thiết kế đề xuất:** xác định rõ việc event không có subscriber là hợp lệ; có thể không cần bắt buộc return mỗi event hoặc có thể thu qua AE tùy yêu cầu quan sát. Không coi mọi NO_ROUTE là sự cố nghiêm trọng như mất command thanh toán.

### Tình huống C — Service vừa chuyển topology

Publisher đã đổi từ `order.created` sang `order.v2.created`, nhưng binding mới chưa được deploy. Những message mới bị return.

**Thiết kế đề xuất:** triển khai **consumer và binding mới trước**, chuyển publisher có kiểm soát, giữ đường cũ cho tới khi hết producer/retry cũ. Theo dõi returned message count ngay sau rollout và chuẩn bị rollback.

### Tình huống D — Quorum queue đang đầy

Event có route hợp lệ vào quorum queue, nhưng queue đang gặp tình trạng quá tải hoặc giới hạn chiều dài.

**Thiết kế đề xuất:** xem publisher NACK, queue overflow, disk/memory alarms và confirm latency. `mandatory` không cho biết mọi replica/consumer đều đã an toàn và không thay thế capacity planning.

### Tình huống E — Message lỗi consumer được dead-letter

Consumer nhận `order.payment.failed` rồi NACK với requeue=false. Message chuyển qua DLX/queue lỗi nếu được cấu hình.

**Thiết kế đề xuất:** quan sát DLQ, retry limits và consumer idempotency. Không chờ publisher nhận `basic.return` cho lỗi nghiệp vụ đã xảy ra sau delivery.

## 23. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`mandatory=true` bảo đảm message được consumer xử lý.” | Chỉ hỗ trợ phát hiện unroutable publish |
| “`basic.return` là exception từ `basicPublish`.” | Thường là **callback bất đồng bộ** |
| “Message return thì publisher confirm phải NACK.” | Broker vẫn có thể gửi **ACK** cho returned publish |
| “Không có return nghĩa là chắc chắn vào đúng queue.” | Có thể có AE, callback thiếu, connection mất hoặc chỉ route tới queue khác |
| “Queue có 0 consumer sẽ bị return.” | Queue vẫn là đích routing hợp lệ |
| “Exchange không tồn tại sẽ trả `312 NO_ROUTE`.” | Thường là lỗi channel `404 NOT_FOUND` |
| “`basic.return` là consumer NACK.” | Hai cơ chế ở hai phía hoàn toàn khác nhau |
| “Return tự đưa message vào DLQ.” | DLX của queue không tự áp dụng cho unroutable publish |
| “Chỉ cần bật `publisher-returns` trên Spring là đủ.” | Cần mandatory và callback/xử lý phù hợp |
| “Publisher confirm ACK nghĩa không cần theo dõi returns.” | ACK có thể đi kèm return |
| “Retry mọi return ngay là an toàn.” | Sai key/topology thường không tự hồi phục; dễ tạo vòng lặp |
| “Quorum queue đã replication thì không cần mandatory.” | Routing và queue durability là hai vấn đề khác |
| “NACK luôn nghĩa không queue nào nhận.” | Với fanout/overflow, một phần queue có thể đã nhận |
| “Return có sẵn sequence number của confirm.” | Return không trực tiếp mang publisher confirm sequence number |
| “Callback return log toàn body không có hại.” | Có rủi ro PII/secret, chi phí memory/log và payload lớn |

## 24. Câu hỏi tự kiểm tra và checklist

### 24.1. Câu hỏi

1. `mandatory` thuộc `AMQP.BasicProperties` hay tham số của `basic.publish`?
2. Khi nào RabbitMQ gửi `basic.return`? Tại sao consumer offline không phải điều kiện return?
3. Vì sao một message có thể nhận **RETURNED** và **publisher confirm ACK** cùng lúc?
4. `312 NO_ROUTE` khác `404 NOT_FOUND` như thế nào?
5. Nếu exchange có alternate exchange, vì sao không có return chưa chứng minh message vào queue nghiệp vụ?
6. Direct exchange với key `order.created` nhưng binding `order.*` có được xem là khớp wildcard không?
7. Trong Spring Boot, cần bật những cấu hình nào để nhận publisher returns?
8. Khi có nhiều message in-flight, bạn sẽ ghép return với record publish và confirm ra sao?
9. Nếu publisher bị timeout sau khi gửi, có thể xác nhận message không được route không?
10. Tại sao return không tự đi vào dead-letter queue của consumer?
11. Queue overflow `reject-publish` có thể ảnh hưởng confirm khác với return như thế nào?
12. Nếu command quan trọng bị return nhiều lần, hệ thống nên làm gì ngoài retry?
13. Khi rollout đổi routing key, thứ tự deploy publisher, binding và consumer nên ra sao?
14. Tại sao metadata trong returned message cần được log có chọn lọc?

### 24.2. Checklist production

- [ ] Đã phân loại event/command nào yêu cầu **phát hiện unroutable**.
- [ ] Exchange, queue, binding và virtual host được khai báo nhất quán.
- [ ] Với publish yêu cầu kiểm tra route, `mandatory=true` được bật.
- [ ] Java Client hoặc Spring AMQP đã đăng ký **return callback** trước khi gửi.
- [ ] Publisher confirms được bật khi cần biết kết quả broker acceptance.
- [ ] Có **messageId/correlationId** ổn định cho từng logical event.
- [ ] Có trạng thái riêng cho **returned**, **confirmed** và **unknown**.
- [ ] Đã xét trường hợp **alternate exchange** và queue giám sát.
- [ ] Có chính sách xử lý NO_ROUTE, NACK và timeout **khác nhau**.
- [ ] Publisher không tạo retry loop vô hạn trong callback.
- [ ] Consumer có ACK/NACK, idempotency và DLQ/retry phù hợp.
- [ ] Đã kiểm tra trường hợp **không consumer**, queue overflow và broker alarms.
- [ ] Có metrics returns/confirm latency/queue backlog/consumer failures.
- [ ] Không log body chứa dữ liệu bí mật hoặc PII.
- [ ] Đã thử cả routing success, NO_ROUTE, AE và kết nối gián đoạn trong lab.
- [ ] Có đường rollback nếu thay đổi binding/routing key gây returns tăng.

## 25. Kết luận

Trong RabbitMQ AMQP 0-9-1:

- **`mandatory=false`**: message không route được có thể bị broker loại bỏ mà publisher không nhận returned message.
- **`mandatory=true`**: broker có thể trả về message **không có queue đích** qua **`basic.return`**, thường với mã `312 NO_ROUTE`.
- **`basic.return`** là tín hiệu **routing** tới publisher, khác với publisher confirm và consumer acknowledgement.
- **Publisher confirm ACK** vẫn có thể đi cùng return; cần quan sát cả hai.
- **Alternate exchange** có thể nhận những message mà exchange chính không route được, vì vậy absence of return **không chứng minh** đã tới đúng queue nghiệp vụ.
- **Queue đầy, consumer lỗi, DLX, quorum replication và mất connection** là những vấn đề khác, đòi hỏi cơ chế theo dõi và phục hồi riêng.

Hệ thống publisher đáng tin cậy cần phối hợp **mandatory returns, publisher confirms, topology chính xác, correlation, outbox/idempotency và observability**. Dùng Java Client hay Spring AMQP, điều quan trọng không phải chỉ bật một cờ, mà là hiểu **phản hồi đó xác nhận điều gì và không xác nhận điều gì**.

### Tài liệu tham khảo

- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
