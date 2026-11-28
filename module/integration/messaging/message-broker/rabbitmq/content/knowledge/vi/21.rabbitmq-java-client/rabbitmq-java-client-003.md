# Tạo publisher với BasicProperties và dữ liệu UTF-8

## Mục tiêu bài học

Trong module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ bằng **RabbitMQ Java Client** (AMQP 0-9-1), publisher có nhiệm vụ biến một sự kiện nghiệp vụ thành dữ liệu nhị phân, gắn metadata và gửi đến **exchange** với **routing key**. Sau bài này, bạn có thể:

- Tạo kết nối, channel và publisher Java cho một exchange/queue/binding cụ thể.
- Chuyển chuỗi tiếng Việt hoặc JSON sang `byte[]` bằng `StandardCharsets.UTF_8`, và giải mã tương ứng tại consumer.
- Tạo `AMQP.BasicProperties` bằng `Builder` để khai báo `contentType`, `contentEncoding`, `deliveryMode`, `messageId` và những metadata khác.
- Phân biệt việc gọi `basicPublish` với bằng chứng broker đã nhận bản tin; áp dụng publisher confirm ở mức cơ bản.
- Phân biệt **độ bền bản tin**, **định tuyến thành công**, **xử lý thành công tại consumer** và **chống xử lý trùng**.

> Bài này dùng **RabbitMQ Java Client qua AMQP 0-9-1**, với `com.rabbitmq.client.Channel` và `AMQP.BasicProperties`. Đây là API khác với `Producer` trong RabbitMQ Stream Java Client. Ví dụ sử dụng các exchange và queue thông thường, không yêu cầu RabbitMQ Streams.

## 1. Publisher gửi những gì?

RabbitMQ nhận **body dạng mảng byte** cùng với các thuộc tính của message. Broker dùng **exchange + routing key + bindings** để định tuyến, còn consumer đọc body và thuộc tính để xử lý đúng định dạng.

```mermaid
flowchart LR
    A["Java String: JSON / tiếng Việt"] --> B["getBytes(UTF-8)"]
    C["AMQP.BasicProperties: contentType, contentEncoding, messageId, deliveryMode"] --> D["basicPublish"]
    B --> D
    D --> E["Exchange: orders.events"]
    E -->|"routing key: orders.created"| F["Queue: orders.created.q"]
    F --> G["Consumer: new String(body, UTF-8)"]
```

Giả sử dịch vụ checkout phát sự kiện khi đơn hàng được tạo:

```json
{
  "orderId": "DH-42",
  "description": "Đơn hàng đã được tạo",
  "eventType": "OrderCreated"
}
```

Java xử lý payload trên dưới dạng `String`. Nhưng `Channel.basicPublish(...)` nhận tham số cuối là `byte[]`, nên phải chọn mã hóa rõ ràng. `UTF-8` là lựa chọn phù hợp cho JSON, văn bản đa ngôn ngữ, ký tự có dấu và emoji.

## 2. Chuẩn bị môi trường

Điều kiện tối thiểu:

1. Có **JDK 11+** và project Java đã thêm dependency RabbitMQ Java Client `com.rabbitmq:amqp-client`. Ví dụ Maven dùng phiên bản 5.x tương thích với ứng dụng:

   ```xml
   <dependency>
       <groupId>com.rabbitmq</groupId>
       <artifactId>amqp-client</artifactId>
       <version>5.37.0</version>
   </dependency>
   ```

2. Broker RabbitMQ đang chạy trên máy phát triển, mặc định tại `localhost:5672`. Tài khoản `guest/guest` mặc định thường chỉ dùng được qua loopback; hãy dùng tài khoản riêng, vhost và TLS theo cấu hình môi trường triển khai.
3. Quyền của tài khoản cho phép tạo exchange/queue và publish vào exchange được sử dụng.

Các ví dụ đặt tên tài nguyên riêng cho bài học:

| Tài nguyên | Giá trị | Vai trò |
| --- | --- | --- |
| Exchange | `orders.events` | `direct` và `durable=true`; nhận message từ publisher |
| Routing key | `orders.created` | Khóa định tuyến của sự kiện |
| Queue | `orders.created.q` | `durable=true`; nơi consumer đọc message |
| Binding | `orders.events` → `orders.created.q` | Gắn queue với exchange qua routing key `orders.created` |

Khi dùng tên đang tồn tại, **kiểu exchange và các tham số khai báo** phải trùng cấu hình hiện tại; khai báo khác sẽ bị broker từ chối bằng lỗi tương đương `PRECONDITION_FAILED`.

## 3. Mã hóa đúng dữ liệu UTF-8

```java
import java.nio.charset.StandardCharsets;

String json = "{\"orderId\":\"DH-42\","
        + "\"description\":\"Đơn hàng đã được tạo\","
        + "\"eventType\":\"OrderCreated\"}";

byte[] payload = json.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);

System.out.println(decoded);
System.out.println("Số ký tự UTF-16 code unit: " + json.length());
System.out.println("Số byte UTF-8: " + payload.length);
```

**Tại sao phải viết `StandardCharsets.UTF_8`?** Vì `String` của Java là biểu diễn văn bản trong bộ nhớ, còn RabbitMQ truyền byte. Các cách gọi `getBytes()` và `new String(bytes)` không truyền charset sẽ sử dụng charset mặc định của môi trường Java, khiến hành vi phụ thuộc phiên bản và cấu hình runtime. Sử dụng UTF-8 tường minh giúp producer và consumer thống nhất, kể cả khi chạy trên máy khác nhau.

Một số lưu ý:

- Số byte UTF-8 **có thể khác** `String.length()`. Ví dụ chữ `Đ`, `ơ` hoặc emoji không nhất thiết chiếm một byte.
- Không được dùng `new String(payload)` khi consumer đang kỳ vọng UTF-8; cần `new String(payload, StandardCharsets.UTF_8)`.
- `contentEncoding("utf-8")` là **metadata** thông báo cho consumer cách hiểu body. Nó **không tự biến chuỗi thành byte UTF-8**. Việc mã hóa thật sự nằm ở `getBytes(StandardCharsets.UTF_8)`.
- Với JSON trong ứng dụng thực tế, nên dùng Jackson hoặc một thư viện JSON để serialize đối tượng, sau đó lấy byte theo UTF-8; ví dụ tự ghép chuỗi ở đây chỉ nhằm tập trung vào API publisher.

## 4. BasicProperties: metadata cho từng message

Đối tượng `AMQP.BasicProperties` chứa metadata được gửi kèm **mỗi message**. Dùng `new AMQP.BasicProperties.Builder()...build()` để xây dựng:

```java
import com.rabbitmq.client.AMQP;
import java.util.Date;
import java.util.Map;
import java.util.UUID;

String eventId = UUID.randomUUID().toString();

AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .contentType("application/json")
    .contentEncoding("utf-8")
    .deliveryMode(2)
    .messageId(eventId)
    .type("OrderCreated")
    .timestamp(new Date())
    .headers(Map.of(
        "schema-version", 1,
        "producer", "checkout-service"
    ))
    .build();
```

| Thuộc tính | Giá trị minh họa | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `contentType` | `application/json` | Khai báo kiểu dữ liệu để consumer chọn cách parse; broker không tự kiểm tra JSON hợp lệ. |
| `contentEncoding` | `utf-8` | Mô tả cách mã hóa body; consumer cần giải mã đúng charset. |
| `deliveryMode` | `2` | Message được đánh dấu **persistent**; `1` là transient. Chỉ là một điều kiện của lưu trữ bền vững. |
| `messageId` | UUID hoặc mã sự kiện bền vững | Giúp trace/deduplicate ở **mức ứng dụng**; RabbitMQ AMQP queue không tự lọc trùng theo trường này. |
| `type` | `OrderCreated` | Nhãn loại sự kiện; không thay đổi kiểu exchange hoặc routing. |
| `timestamp` | Thời điểm tạo message | Do producer gửi; không mặc nhiên là thời điểm broker tiếp nhận. |
| `headers` | `schema-version`, `producer` | Metadata kiểu bảng AMQP, có thể dùng để version schema, quan sát và định tuyến qua **headers exchange** nếu phù hợp. |
| `correlationId` | Một ID truy vết | Dùng để nối các bước của workflow/request-response. |
| `replyTo` | Tên queue phản hồi | Hữu ích trong RPC qua messaging, cần xử lý phản hồi và timeout riêng. |
| `expiration` | `"60000"` | TTL message (chuỗi biểu diễn mili giây); có thể phối hợp với chính sách TTL của queue. |

Với một message mới, nên cấp `messageId` mới. Khi retry **cùng một sự kiện logic** do mất confirm, nên giữ nguyên mã sự kiện nghiệp vụ hoặc idempotency key để consumer có thể nhận diện sự kiện trùng. Việc tự sinh UUID mới ở mỗi lần retry sẽ làm mất đặc tính đó.

**Phân biệt:** `BasicProperties.headers` là header của message AMQP. Nó không phải biến môi trường, không phải HTTP header, và không tự biến thành routing key trong `direct` hoặc `topic` exchange. Tránh đưa mật khẩu, access token hoặc dữ liệu cá nhân nhạy cảm vào metadata.

## 5. Ví dụ Java hoàn chỉnh: tạo publisher

Đoạn sau có thể đặt trong file `Utf8OrderPublisher.java`. Nó khai báo topology cho bài thực hành, tạo payload tiếng Việt, gắn BasicProperties và đợi publisher confirm sau khi gửi.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Map;
import java.util.UUID;

public final class Utf8OrderPublisher {

    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created.q";
    private static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        // Demo chạy trên localhost dùng thông tin đăng nhập mặc định của client.
        // Môi trường thực tế: đọc URI/credentials/TLS từ cấu hình bảo mật.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Khai báo topology; dùng cùng tham số khi tái khởi động.
            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // 1. Payload là chuỗi JSON chứa tiếng Việt.
            String json = "{\"orderId\":\"DH-42\","
                    + "\"description\":\"Đơn hàng đã được tạo\","
                    + "\"eventType\":\"OrderCreated\"}";

            // 2. Chủ động mã hóa body theo UTF-8.
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            // 3. Gắn thông tin kiểu dữ liệu và khả năng truy vết.
            String eventId = UUID.randomUUID().toString();
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .type("OrderCreated")
                    .timestamp(new Date())
                    .headers(Map.of(
                            "schema-version", 1,
                            "producer", "checkout-service"))
                    .build();

            // 4. Bật publisher confirms cho channel này.
            channel.confirmSelect();

            // 5. Publish: exchange + routing key + properties + byte[].
            // Binding đã được khai báo bên trên nên ví dụ dùng overload 4 tham số.
            channel.basicPublish(EXCHANGE, ROUTING_KEY, props, body);

            // 6. Đợi RabbitMQ xác nhận publish (timeout 5 giây).
            channel.waitForConfirmsOrDie(5_000);

            System.out.printf(
                    "Đã được broker confirm: messageId=%s, bytes=%d%n",
                    eventId, body.length);
        }
    }
}
```

### Giải thích từng khâu

**1. `ConnectionFactory` và `Connection`.** `ConnectionFactory` cấu hình địa chỉ/kết nối, `newConnection()` mở TCP/AMQP connection. `Connection` tương đối tốn tài nguyên nên ứng dụng thường tái sử dụng; ví dụ dùng `try-with-resources` để chương trình command-line đóng tài nguyên sau khi hoàn tất.

**2. `Channel`.** Channel là phiên AMQP logic để khai báo queue/exchange và gửi message. Không nên cho nhiều thread gọi `basicPublish` đồng thời trên **cùng một Channel**; dùng channel riêng cho mỗi luồng hoặc thiết kế publisher có thứ tự và quản lý confirm phù hợp.

**3. Exchange/queue/binding.** Exchange `direct` định tuyến theo routing key khớp chính xác. `durable=true` ở exchange và queue có nghĩa topology tồn tại qua restart; không đồng nghĩa mọi message sẽ tự tồn tại vĩnh viễn.

**4. `byte[]` + `BasicProperties`.** Body chứa byte UTF-8; metadata nói cho consumer biết đây là JSON mã hóa UTF-8, đồng thời đánh dấu message persistent. Mỗi sự kiện logic nên có `messageId` riêng.

**5. `basicPublish(...)`.** Lời gọi gửi một basic.publish đến exchange. Nó không chặn cho đến khi consumer nhận message, và việc phương thức trả về bình thường **không** đủ để kết luận broker đã lưu thành công.

**6. `confirmSelect()` + `waitForConfirmsOrDie(...)`.** Bật publisher confirms cho channel và chờ broker xác nhận. Nếu hết thời gian chờ, ném lỗi hoặc mất kết nối, trạng thái có thể **chưa xác định**: bản tin có thể đã đến broker. Cần thiết kế retry/idempotency phù hợp, không mặc định gửi lại với mã sự kiện mới.

## 6. Consumer giải mã payload như thế nào?

Để xác nhận đường truyền đúng, có thể dùng consumer đọc từ queue đã khai báo. Đoạn dưới minh họa xử lý **một** message; giả định đã tạo `Connection` và `Channel` cho consumer, và có queue `orders.created.q`:

```java
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

GetResponse response = channel.basicGet("orders.created.q", false);
if (response != null) {
    String encoding = response.getProps().getContentEncoding();
    String contentType = response.getProps().getContentType();

    if (!"utf-8".equalsIgnoreCase(encoding)) {
        throw new IllegalArgumentException(
            "Unsupported contentEncoding: " + encoding);
    }
    if (!"application/json".equalsIgnoreCase(contentType)) {
        throw new IllegalArgumentException(
            "Unsupported contentType: " + contentType);
    }

    String receivedJson =
        new String(response.getBody(), StandardCharsets.UTF_8);

    System.out.println("messageId = " + response.getProps().getMessageId());
    System.out.println("payload = " + receivedJson);

    // Demo: ack sau khi đọc và in thành công.
    // Production: ack sau khi xử lý nghiệp vụ thành công.
    channel.basicAck(response.getEnvelope().getDeliveryTag(), false);
}
```

Trong ứng dụng production, cần parse JSON bằng thư viện tin cậy, kiểm tra schema, xử lý lỗi nghiệp vụ và chỉ gửi consumer acknowledgement sau khi trạng thái cần thiết đã được ghi nhận an toàn. Nếu đọc sai charset, chữ tiếng Việt có thể biến thành ký tự lỗi như `�` hoặc chuỗi khó đọc. Trường `contentEncoding` giúp kiểm tra hợp đồng giữa hai bên nhưng không thay thế quy ước schema/serialization rõ ràng.

## 7. Những bảo đảm mà publisher cần hiểu đúng

| Cơ chế | Bảo đảm/ý nghĩa chính | Điều **không** được suy ra |
| --- | --- | --- |
| `deliveryMode(2)` | Đánh dấu message persistent. Với queue phù hợp, broker sử dụng cơ chế lưu trữ bền vững. | Không tự bảo đảm message đã lưu an toàn tại thời điểm `basicPublish` trả về. |
| Queue/exchange `durable=true` | Giữ cấu hình topology qua restart. | Không tự làm message transient trở thành persistent. |
| Publisher confirms | Broker gửi ACK/NACK cho lần publish theo cơ chế xác nhận của loại queue/đích. | Không bảo đảm consumer đã nhận/ack/hoàn tất nghiệp vụ. |
| `mandatory=true` và basic.return | Cho biết message **không được định tuyến** đến queue nếu không có đích phù hợp. | Publisher confirm ACK vẫn có thể xảy ra sau basic.return; ACK không thay cho kiểm tra routing. |
| `messageId` | Định danh message do ứng dụng gắn để trace hoặc chống trùng khi tự triển khai. | Không có deduplication tự động theo `messageId` trong RabbitMQ queue AMQP thông thường. |
| Consumer acknowledgements | Consumer thông báo đã xử lý delivery để broker có thể giải phóng message. | Không tự tạo exactly-once cho database hoặc API bên ngoài. |

### Nếu routing key không khớp thì sao?

Trong ví dụ chính, producer đã khai báo binding nên `orders.created` có đích nhận. Nhưng nếu ứng dụng gửi một routing key chưa được bind, và `mandatory=false` (mặc định của overload 4 tham số), message có thể bị bỏ khi không có queue đích.

Để phát hiện message **không có đường định tuyến**, có thể đặt `mandatory=true` và đăng ký **return listener**:

```java
channel.addReturnListener(returned -> {
    System.err.printf(
        "Không định tuyến được: replyCode=%d, replyText=%s, exchange=%s, key=%s%n",
        returned.getReplyCode(),
        returned.getReplyText(),
        returned.getExchange(),
        returned.getRoutingKey());
    // Đưa bản tin về nguồn retry/DLQ riêng theo thiết kế ứng dụng.
});

channel.confirmSelect();
channel.basicPublish(EXCHANGE, "orders.unknown", true, props, body);
channel.waitForConfirmsOrDie(5_000);
```

Ví dụ trên cố tình dùng `orders.unknown` để minh họa **basic.return**. Khi không có binding, RabbitMQ gửi return trước confirm ACK của message chưa được định tuyến. Ứng dụng phải xử lý return như một kết quả thất bại của việc định tuyến, **dù nhận confirm ACK**. Với publisher nhiều message song song, phải liên kết return/confirm và kết quả nghiệp vụ một cách an toàn; chỉ in callback ra log là đủ cho lab, chưa phải chiến lược retry production.

Không áp dụng `mandatory` như một biện pháp cho mọi tình huống mất dữ liệu: nó không phát hiện mọi lỗi của consumer hoặc downstream. Nếu publish đến **exchange không tồn tại**, broker sẽ đóng channel do lỗi giao thức; đây là trường hợp khác với gửi đến exchange có thật nhưng routing key không match.

## 8. Một vài lỗi thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Consumer hiển thị tiếng Việt sai | Producer gọi `getBytes()` không rõ charset, consumer dùng charset khác | Dùng `UTF_8` ở cả hai phía và ghi `contentEncoding="utf-8"` |
| Body là JSON nhưng consumer xử lý như text thuần hoặc ngược lại | `contentType` thiếu/sai | Đặt `application/json`, thống nhất schema và kiểm tra hợp đồng |
| Publish không báo lỗi nhưng queue không có message | Exchange/routing key/binding sai; `mandatory=false` | Kiểm tra topology và dùng mandatory + return listener khi cần |
| Restart làm mất message | Queue không durable, message không persistent hoặc không đợi confirms | Kiểm tra cả topology, `deliveryMode(2)` và publisher confirms |
| Sau retry, consumer xử lý hai lần | Confirm bị mất và producer publish lại; consumer thiếu idempotency | Tái dùng business event ID, triển khai xử lý idempotent tại consumer |
| `PRECONDITION_FAILED` khi declare | Khai báo queue/exchange cùng tên nhưng khác kiểu/tham số | Đồng bộ định nghĩa topology; không âm thầm đổi tham số của tài nguyên đã có |
| Publisher gặp lỗi không rõ lúc đóng connection | Gửi xong và đóng quá nhanh khi chưa xác nhận | Chờ confirm phù hợp, xử lý timeout và trạng thái chưa biết |
| Lỗi kết nối với `guest` từ máy khác | Tài khoản mặc định thường giới hạn loopback | Tạo người dùng/vhost có quyền và cấu hình TLS đúng môi trường |

### Không dùng metadata sai mục đích

- `messageId` thuộc nội dung message; nó **không phải** `deliveryTag` dùng để ack consumer, cũng không phải publish sequence number của publisher confirm.
- `timestamp` trong properties có thể do clock producer không chính xác. Nếu cần thời điểm nhận tin đáng tin cậy, phải xây cơ chế ghi nhận riêng ở nơi nhận.
- `headers` hỗ trợ kiểu dữ liệu AMQP field table, không nên chèn Java object tùy ý hoặc payload lớn.
- `contentType="application/json"` không kiểm tra payload; JSON bị lỗi cú pháp vẫn có thể được broker chuyển đi nguyên vẹn.
- Cấu hình `deliveryMode(2)` và publisher confirms tăng độ an toàn của publish, nhưng **không** thay thế mô hình outbox, retry có kiểm soát và idempotent consumer cho giao dịch nghiệp vụ quan trọng.

## 9. Bài thực hành và tiêu chí hoàn thành

**Bài 1 – UTF-8 cơ bản.** Đổi `description` thành `"Giao hàng đến Đà Nẵng – ưu tiên 🎁"`, gửi lại bằng `getBytes(StandardCharsets.UTF_8)` và đọc bằng consumer. Yêu cầu chuỗi được khôi phục đúng hoàn toàn.

**Bài 2 – Khảo sát BasicProperties.** Tạo hai message với `messageId` khác nhau và `headers["schema-version"]` lần lượt là 1 và 2. Consumer phải đọc được cả metadata lẫn body, và in rõ sự khác nhau.

**Bài 3 – Sai routing key.** Dùng overload `basicPublish(exchange, routingKey, true, properties, body)` với routing key không được bind. Đăng ký return listener; giải thích vì sao có thể nhận basic.return rồi vẫn nhận publisher ACK.

**Bài 4 – Mất confirm giả lập.** Giảm thời gian chờ confirm hoặc giả lập lỗi kết nối sau khi gửi. Giải thích tại sao ngoại lệ/timeout chưa đủ chứng minh message chưa vào queue; thử gửi lại với **cùng event ID** và quan sát consumer cần bảo vệ chống xử lý trùng.

**Bài 5 – Kiểm chứng persistent message.** So sánh `deliveryMode(1)` và `deliveryMode(2)` trên một queue durable ở môi trường thử nghiệm. Trình bày các điều kiện của độ bền và vai trò publisher confirms. Không thử nghiệm bằng cách khởi động lại broker production.

Bạn hoàn thành bài khi giải thích được bốn điều độc lập: **body được encode thế nào**, **metadata mô tả body ra sao**, **message được route đến đâu**, và **publisher biết gì khi nhận hoặc không nhận confirm**.

## Câu hỏi tự kiểm tra

1. Vì sao đặt `contentEncoding("utf-8")` nhưng dùng `getBytes()` vẫn có thể gây lỗi dữ liệu?
2. `contentType` và `type` trong `AMQP.BasicProperties` khác nhau về mục đích ra sao?
3. `deliveryMode(2)` có khiến queue không durable lưu message qua restart không? Vì sao?
4. Vì sao publisher vẫn cần confirms sau khi đã gọi `basicPublish` thành công?
5. Khi `mandatory=true`, trường hợp nào broker gửi `basic.return`? Có thể đồng thời nhận publisher ACK không?
6. Tại sao `messageId` của ứng dụng không bảo đảm một đơn hàng chỉ được xử lý một lần?
7. `new String(bytes, UTF_8)` và `new String(bytes)` khác nhau về điều kiện triển khai như thế nào?

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide (Publishing Messages, Channels)](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Work Queues (Java Tutorial 2): Message Persistence](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ Java Client Javadoc — AMQP.BasicProperties](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/AMQP.BasicProperties.html)
- [RabbitMQ Java Client Javadoc — Channel](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
