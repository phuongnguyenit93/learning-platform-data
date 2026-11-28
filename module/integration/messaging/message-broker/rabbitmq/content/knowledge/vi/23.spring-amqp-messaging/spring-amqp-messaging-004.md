# MessagePostProcessor và quản lý properties, headers

> **Chương:** Gửi nhận với Spring AMQP  
> **Phạm vi:** RabbitMQ với Java/Spring Boot, xử lý metadata của message trước khi publish bằng `MessagePostProcessor`, đọc properties và headers ở consumer, lựa chọn thuộc tính AMQP và kiểm thử quá trình truyền metadata.

## 1. Bài toán: một thông điệp cần nhiều hơn payload

Giả sử ứng dụng đặt hàng gửi sự kiện `orders.created` sang RabbitMQ. Payload biểu diễn dữ liệu nghiệp vụ:

```json
{
  "eventId": "evt-1024",
  "orderId": "ORD-1024",
  "totalAmount": 125000
}
```

Ngoài payload, hệ thống còn cần biết ai phát sự kiện, sự kiện thuộc tenant nào, schema đang ở phiên bản mấy, nên lưu message theo chế độ nào và request nào liên quan tới message này.

Ví dụ metadata đi kèm:

| Dữ liệu | Nơi đặt phù hợp | Mục đích |
| --- | --- | --- |
| `eventId` | Payload và/hoặc AMQP `messageId` | Nhận dạng sự kiện, chống xử lý trùng |
| `tenantId` | Custom header có kiểm soát | Truyền ngữ cảnh phân vùng dữ liệu |
| `schemaVersion` | Payload hoặc custom header | Chọn cách giải mã schema |
| `contentType` | Standard message property | Biết body mang JSON, text hay binary |
| `deliveryMode` | Standard message property | Yêu cầu chế độ persistent khi phù hợp |
| `correlationId` | Standard message property | Liên kết message với một luồng xử lý/request |
| `retryAttempt` | Custom header do ứng dụng quản lý | Theo dõi số lần publish lại theo chính sách nghiệp vụ |

Spring AMQP cung cấp **`MessagePostProcessor`**, một điểm mở rộng cho phép can thiệp vào đối tượng `Message` (gồm body bytes và `MessageProperties`) sau giai đoạn chuyển đổi message, trước khi publish trong các đường gọi tương ứng.

Trong bài này cần phân biệt rõ:

- **Body/payload**: dữ liệu nghiệp vụ được chuyển thành bytes.
- **Standard properties**: các thuộc tính cấp AMQP như content type, delivery mode, message ID, correlation ID, expiration.
- **Custom headers**: map key-value do ứng dụng hoặc framework gắn thêm để trao đổi metadata.
- **Thông tin nhận do broker bổ sung**: received exchange, received routing key, redelivery và delivery tag. Đây không phải các giá trị producer có thể giả lập bằng cách đặt header trùng tên.

### Mục tiêu học tập

Sau bài này, người học có thể khai báo `MessagePostProcessor`, sử dụng nó trong `RabbitTemplate.convertAndSend`, đọc metadata trong `@RabbitListener`, phân biệt property và header, hiểu các trường hợp đặc biệt như TTL/priority/delivery mode, và kiểm tra metadata qua đường đi producer → RabbitMQ → consumer.

## 2. Message trong Spring AMQP có cấu trúc thế nào?

`org.springframework.amqp.core.Message` gồm hai phần chính:

```java
byte[] body = message.getBody();
MessageProperties properties = message.getMessageProperties();
```

`MessageProperties` chứa các trường chuẩn, các header tùy biến và một số metadata riêng của phía nhận. Khi gửi qua RabbitMQ, Spring AMQP ánh xạ các trường phù hợp sang AMQP 0-9-1 content header / BasicProperties.

```mermaid
flowchart LR
    A[Java object / DTO] --> C[MessageConverter]
    C --> M[Spring AMQP Message]
    M --> B[Body bytes]
    M --> P[MessageProperties]
    P --> S[Standard AMQP properties]
    P --> H[Custom headers]
    M --> PP[MessagePostProcessor]
    PP --> R[RabbitTemplate publish]
    R --> X[RabbitMQ exchange]
    X --> Q[(Queue)]
    Q --> L[Consumer / @RabbitListener]
```

Với phương thức `RabbitTemplate.convertAndSend(...)`, chuỗi thao tác điển hình là:

1. Nhận một Java object (hoặc `String`, `byte[]`).
2. Dùng `MessageConverter` tạo `Message` gồm body bytes và thông tin content type/type metadata tương ứng.
3. Chạy `MessagePostProcessor` truyền ở lần gửi (nếu có), cho phép sửa các properties và headers trước khi message được gửi.
4. Publish tới exchange/routing key chỉ định.
5. Broker định tuyến và phân phối message tới queue/consumer.

**MessagePostProcessor không thay thế MessageConverter.** Converter quyết định cách mã hóa hoặc giải mã dữ liệu; processor chủ yếu phù hợp cho việc bổ sung hoặc điều chỉnh message metadata. Processor có thể sửa body, nhưng nếu sửa bytes thì phải bảo đảm `contentType`, `contentEncoding` và định dạng body vẫn đúng.

### Standard properties và custom headers khác nhau thế nào?

| Ví dụ | API Spring AMQP | Ý nghĩa |
| --- | --- | --- |
| Content type | `setContentType(...)` | Định dạng payload |
| Encoding | `setContentEncoding(...)` | Bộ mã ký tự hoặc cách biểu diễn nội dung khi áp dụng |
| Persistence | `setDeliveryMode(...)` | Chế độ delivery non-persistent/persistent |
| Message ID | `setMessageId(...)` | Định danh message do publisher quy định |
| Correlation ID | `setCorrelationId(...)` | Liên kết chuỗi xử lý hoặc request/reply |
| Expiration | `setExpiration(...)` | TTL từng message tính bằng mili giây dưới dạng chuỗi số |
| Priority | `setPriority(...)` | Mức ưu tiên khi queue hỗ trợ |
| Custom event type | `setHeader("eventType", ...)` | Dữ liệu do ứng dụng tự định nghĩa |
| Custom tenant | `setHeader("tenantId", ...)` | Metadata phân vùng nghiệp vụ |

Headers và properties đều đi cùng message, nhưng thuộc các trường AMQP khác nhau. Đừng dùng header tự đặt tên `deliveryMode` hay `contentType` thay cho các setter chuẩn rồi kỳ vọng RabbitMQ tự hiểu chúng.

## 3. MessagePostProcessor hoạt động như thế nào?

Interface cốt lõi:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;

MessagePostProcessor addMetadata = (Message message) -> {
    MessageProperties props = message.getMessageProperties();
    props.setHeader("sourceService", "orders-service");
    return message;
};
```

Khi dùng ví dụ trên trong một file Java thực tế, thêm import `org.springframework.amqp.core.MessageProperties`. Tác vụ chính là nhận `Message`, xử lý và **trả lại `Message`**. Trong ví dụ, body không bị thay đổi và chỉ có header mới được thêm.

Đặc tính quan trọng:

- Processor chạy trên đối tượng `Message` mà Spring AMQP chuẩn bị để gửi; nếu dùng `convertAndSend`, thông thường conversion đã xảy ra trước.
- Processor được gọi **cho mỗi lần gửi có sử dụng nó**. Không lưu thông tin về event hiện tại trong field dùng chung nếu bean được gọi đồng thời.
- Có thể tái sử dụng processor chung, hoặc tạo lambda riêng tại mỗi lời gọi để truyền metadata động.
- Một processor được gọi lại khi ứng dụng publish lại; nó **không tự lưu message, không tự retry**, không thay cho publisher confirms.
- Không cần can thiệp vào `Channel.basicPublish` của RabbitMQ Java Client nếu mục tiêu chỉ là chỉnh sửa properties/headers ở tầng Spring AMQP.

### Cách đơn giản nhất: dùng lambda tại `convertAndSend`

```java
rabbitTemplate.convertAndSend(
        "app.orders.events",
        "orders.created",
        jsonBody,
        message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId("evt-1024");
            props.setHeader("eventType", "orders.created");
            props.setHeader("schemaVersion", 1);
            return message;
        });
```

Đây là overload của `convertAndSend(exchange, routingKey, object, messagePostProcessor)`. Nó chỉ thêm metadata cho **lần publish cụ thể**, không áp dụng cho tất cả những lần gửi của `RabbitTemplate`.

## 4. Ví dụ ứng dụng Spring Boot: gửi message có metadata đầy đủ

Giả định ứng dụng đã có `spring-boot-starter-amqp`, kết nối RabbitMQ hợp lệ và đã khai báo:

- Topic exchange `app.orders.events`.
- Queue `app.orders.created.q`.
- Binding từ exchange tới queue theo key `orders.created`.

Có thể khai báo chúng bằng Spring bean `Queue`, `TopicExchange`, `Binding` cùng `RabbitAdmin` như phần topology của module RabbitMQ.

Dịch vụ producer dưới đây dùng một `String` chứa JSON hợp lệ để tập trung vào metadata; với JSON phức tạp, dùng DTO và một JSON message converter phù hợp.

```java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private static final String EXCHANGE = "app.orders.events";
    private static final String ROUTING_KEY = "orders.created";

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreatedEvent(
            String jsonBody,
            String eventId,
            String correlationId,
            String tenantId) {

        rabbitTemplate.convertAndSend(
                EXCHANGE,
                ROUTING_KEY,
                jsonBody,
                message -> {
                    MessageProperties props = message.getMessageProperties();

                    // Mô tả nội dung body: jsonBody phải thực sự là JSON UTF-8.
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setContentEncoding(StandardCharsets.UTF_8.name());

                    // ID nghiệp vụ bất biến qua các lần gửi lại cùng sự kiện.
                    props.setMessageId(eventId);
                    props.setCorrelationId(correlationId);

                    // Yêu cầu message persistent khi phù hợp với queue durable.
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

                    // Custom headers do hệ thống tự quản lý.
                    props.setHeader("eventType", "orders.created");
                    props.setHeader("schemaVersion", 1);
                    props.setHeader("sourceService", "order-service");
                    props.setHeader("tenantId", tenantId);

                    return message;
                });
    }
}
```

Ví dụ sử dụng:

```java
orderEventPublisher.publishCreatedEvent(
        "{\"eventId\":\"evt-1024\",\"orderId\":\"ORD-1024\"}",
        "evt-1024",
        "req-778",
        "tenant-a");
```

Ở đây:

- `messageId=evt-1024`: giữ nguyên cho cùng sự kiện trong mọi lần gửi lại để hỗ trợ idempotency phía consumer.
- `correlationId=req-778`: đại diện cho luồng xử lý liên quan, có thể trùng hoặc khác event ID tùy thiết kế.
- `contentType=application/json` và `contentEncoding=UTF-8`: mô tả cách consumer đọc body bytes.
- `deliveryMode=PERSISTENT`: đặt cờ persistence ở mức message; không bảo đảm end-to-end delivery chỉ nhờ một setter.
- `schemaVersion=1`: giúp consumer chọn cách diễn giải payload khi schema thay đổi.
- `tenantId=tenant-a`: ví dụ metadata; consumer vẫn cần kiểm tra quyền và tính hợp lệ, không tin vô điều kiện.

**Lưu ý về JSON:** `convertAndSend` có thể dùng `SimpleMessageConverter` mặc định để mã hóa `String` thành body text; ở đây ta cố ý bảo đảm chuỗi thực sự là JSON rồi đặt content type là JSON. Đối với object Java, hãy cấu hình JSON converter (ví dụ converter Jackson phù hợp phiên bản Spring AMQP) để tạo body, content type và type metadata nhất quán. Không đơn thuần đặt `application/json` cho một object đã được mã hóa theo cơ chế khác.

## 5. Định nghĩa MessagePostProcessor thành bean dùng lại

Khi nhiều publisher cần thêm cùng loại metadata, có thể định nghĩa một Spring bean:

```java
package com.example.orders.config;

import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessageProcessingConfig {

    @Bean
    public MessagePostProcessor sourceServiceHeaderProcessor() {
        return message -> {
            message.getMessageProperties()
                    .setHeader("sourceService", "order-service");
            return message;
        };
    }
}
```

Sử dụng ở lớp producer:

```java
@Service
public class SimpleEventPublisher {

    private final RabbitTemplate template;
    private final MessagePostProcessor sourceServiceHeaderProcessor;

    public SimpleEventPublisher(
            RabbitTemplate template,
            @Qualifier("sourceServiceHeaderProcessor")
            MessagePostProcessor sourceServiceHeaderProcessor) {

        this.template = template;
        this.sourceServiceHeaderProcessor = sourceServiceHeaderProcessor;
    }

    public void publish(String jsonBody) {
        template.convertAndSend(
                "app.orders.events",
                "orders.created",
                jsonBody,
                sourceServiceHeaderProcessor);
    }
}
```

Đoạn sử dụng trên cần import `RabbitTemplate`, `MessagePostProcessor`, `Qualifier` và `Service`. Bean processor chung giúp thống nhất một số trường tĩnh, ví dụ `sourceService` hoặc version của giao thức. Các giá trị **động** theo request, như event ID, tenant ID, trace ID, không nên giữ trong một biến instance có thể bị nhiều thread dùng chung; truyền chúng vào lambda của từng lần gửi hoặc cung cấp qua một ngữ cảnh được quản lý rõ ràng.

### Processor theo từng lần gửi hay processor toàn cục?

| Lựa chọn | Phạm vi | Phù hợp khi |
| --- | --- | --- |
| Lambda trong `convertAndSend` | Chỉ một lần gửi | Event ID, correlation ID, tenant, TTL riêng |
| `MessagePostProcessor` bean được truyền vào lời gọi | Những lần gửi chọn dùng bean đó | Header nguồn, phiên bản giao thức dùng chung |
| Before-publish post-processor cấu hình trên `RabbitTemplate` | Các message được template đó gửi qua đường publish áp dụng | Chuẩn hóa metadata chung, nén, xử lý theo chính sách toàn template |

`RabbitTemplate` có cơ chế cấu hình before-publish post-processors; đó là lựa chọn khi thật sự muốn chạy logic cho nhiều lần gửi qua cùng template. Phải kiểm tra version thư viện, thứ tự processors và tương tác với MessageConverter; đặc biệt tránh ghi đè `contentType`, `messageId` hoặc header quan trọng do từng producer đã chủ động đặt.

Nếu ứng dụng có nhiều loại sự kiện, **processor toàn cục** chỉ nên làm những việc đúng cho mọi message. Một chính sách chỉ đúng cho `orders.created` không nên đặt vào một processor tác động cả message RPC hay message binary.

## 6. Các standard properties quan trọng

### 6.1. Content type và content encoding

```java
MessageProperties props = message.getMessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
```

`contentType` có thể là `application/json`, `text/plain`, `application/octet-stream` hoặc một media type thích hợp. `contentEncoding` mô tả cách đọc bytes khi cần. Consumer, message converter hoặc bên tích hợp có thể dựa vào các thuộc tính đó để giải mã payload.

Không đặt content type bằng cách đoán; nếu body là bytes của một giao thức khác mà ta gắn nhãn JSON, consumer sẽ lỗi hoặc diễn giải sai. Nếu dùng processor để **nén** body, consumer phải hiểu encoding và có bước giải nén tương ứng; đặt header đơn lẻ không làm RabbitMQ tự giải nén.

### 6.2. Delivery mode: persistent và non-persistent

```java
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
// Hoặc khi dữ liệu có thể mất theo chính sách nghiệp vụ:
// props.setDeliveryMode(MessageDeliveryMode.NON_PERSISTENT);
```

Trong Spring AMQP, message properties thường mặc định `PERSISTENT` cho các message mới; vẫn nên kiểm tra converter và yêu cầu nghiệp vụ trước khi dựa vào mặc định.

Để tăng độ tin cậy, cần phối hợp:

1. Exchange và queue được khai báo đúng, đặc biệt queue phù hợp với yêu cầu durable.
2. Message có delivery mode persistent khi cần.
3. Publisher sử dụng confirms để nhận bằng chứng broker đã chấp nhận trách nhiệm.
4. Consumer xác nhận delivery sau khi xử lý, có idempotency nếu message có thể được gửi lại.

Persistent **không có nghĩa** producer tuyệt đối không thể mất message trong mọi tình huống; một message vừa được đặt cờ persistent vẫn có thể chưa đến broker hoặc chưa được broker xác nhận.

### 6.3. Message ID và correlation ID

```java
props.setMessageId("evt-1024");
props.setCorrelationId("req-778");
```

- `messageId` thường nhận dạng message/event và hỗ trợ chống duplicate.
- `correlationId` giúp liên kết các bước xử lý hoặc ghép response với request trong request/reply.

RabbitMQ **không tự loại bỏ message trùng** chỉ vì `messageId` giống nhau. Consumer phải có cơ chế idempotency thực sự, ví dụ bảng `processed_events` với unique key. Nếu gửi lại một event, giữ nguyên `messageId`; không tạo ID mới sau mỗi retry.

### 6.4. Priority

```java
props.setPriority(5);
```

Priority chỉ có ý nghĩa khi **queue hỗ trợ priority** và được cấu hình tương ứng, thường qua `x-max-priority` đối với classic queue. Không thể thêm priority lên message rồi kỳ vọng queue bất kỳ tự ưu tiên. Thứ tự giao hàng còn chịu ảnh hưởng của lượng message đang chờ, prefetch, số consumer và loại queue.

### 6.5. Expiration/TTL từng message

```java
props.setExpiration("30000"); // 30.000 ms = 30 giây
```

`expiration` là giá trị **chuỗi số biểu diễn mili giây**, không phải timestamp ISO hay số giây. Khi message hết hạn, broker có thể loại bỏ hoặc dead-letter theo cấu hình queue. Per-message TTL chịu quy tắc TTL của broker, có thể kết hợp với TTL cấp queue.

TTL **không phải một lịch hẹn giao message chính xác** và không tự tạo cơ chế retry hoàn chỉnh. Một số hệ thống dùng TTL + DLX cho retry nhưng phải thiết kế riêng topology và chính sách để tránh vòng lặp gửi lại vô hạn.

### 6.6. Type, app ID, reply-to và timestamp

```java
props.setType("orders.created");
props.setAppId("order-service");
props.setReplyTo("app.orders.responses.q");
props.setTimestamp(new java.util.Date());
```

Các trường này là metadata chuẩn. `replyTo` thường dùng cho request/reply; trong event một chiều không cần khai báo nếu không có người chờ phản hồi. Timestamp do ứng dụng đặt không mặc nhiên là thời gian broker nhận message hoặc thời gian nghiệp vụ thực sự xảy ra, nên xác định rõ ý nghĩa khi phân tích log và dữ liệu.

## 7. Thiết kế custom headers an toàn, nhất quán

Headers là key-value và được quản lý qua `MessageProperties`:

```java
props.setHeader("eventType", "orders.created");
props.setHeader("schemaVersion", 2);
props.setHeader("sourceService", "order-service");
props.setHeader("tenantId", "tenant-a");
```

Đọc header:

```java
Object rawVersion = props.getHeaders().get("schemaVersion");
Object rawTenant = props.getHeaders().get("tenantId");

if (rawVersion instanceof Integer version) {
    // Chọn schema reader tương thích.
}
```

`MessageProperties.getHeaders()` là map chứa metadata có thể có các loại giá trị khác nhau. Không mặc định mọi header đều là `String`. Khi qua các client/ngôn ngữ khác nhau, giá trị có thể được biểu diễn khác nhau (ví dụ kiểu số, `byte[]`, giá trị kiểu bảng AMQP hoặc kiểu string đặc thù client), nên ứng dụng cần quy ước kiểu dữ liệu và kiểm tra trước khi ép kiểu.

### Quy ước header đề xuất

| Header | Kiểu | Quy ước |
| --- | --- | --- |
| `eventType` | String | Tên sự kiện ổn định, ví dụ `orders.created` |
| `schemaVersion` | Integer | Số nguyên dương; tăng khi có thay đổi không tương thích |
| `sourceService` | String | Tên ứng dụng phát sự kiện |
| `tenantId` | String | Chỉ dùng sau khi xác thực/kiểm tra ngữ cảnh phù hợp |
| `traceId` | String | Liên kết log/tracing, không thay thế message ID |
| `retryAttempt` | Integer | Số lần publish lại do ứng dụng quản lý |

Những nguyên tắc quan trọng:

- Header names cần **ổn định và phân biệt chữ hoa/thường**; tránh trường hợp producer dùng `tenantId` nhưng consumer đọc `tenantID`.
- Ưu tiên giá trị đơn giản và tương thích AMQP 0-9-1: string, number, boolean, bytes hoặc cấu trúc được xác thực. Không nhét arbitrary Java object rồi trông đợi consumer ngoại ngữ tự giải mã.
- Không đưa bí mật, token, mật khẩu hay dữ liệu nhạy cảm không cần thiết vào headers; metadata có thể xuất hiện trong log, tracing và các dịch vụ trung gian.
- Tránh header quá lớn: nó tiêu tốn tài nguyên, tăng kích thước message và có thể vượt giới hạn được broker cấu hình.
- Không cho dữ liệu không tin cậy tự ghi đè những header liên quan đến bảo mật, routing hay quyền truy cập.
- Không tự ghi đè header nội bộ của framework/message converter, ví dụ `__TypeId__` nếu đang dùng cơ chế type mapping của Jackson, trừ khi hiểu rõ rủi ro compatibility/security.
- Một số header như `x-death` được broker gắn khi message dead-letter; không nên giả mạo để điều khiển retry. Với lần publish lại do **ứng dụng** thực hiện, dùng một header riêng như `retryAttempt` nếu cần và quản lý tăng giá trị một cách nhất quán.

### Headers không phải nguồn sự thật duy nhất

Ví dụ `tenantId` trong message có thể giúp consumer tìm đúng phân vùng dữ liệu, nhưng consumer phải quyết định có tin publisher và đường kết nối đó hay không. Trong môi trường nhiều tenant, kiểm tra định danh ở boundary nghiệp vụ, quyền publish, vhost và user permissions; đừng coi việc có header `tenantId` là bằng chứng người gửi được phép thao tác trên tenant đó.

## 8. Nhận và đọc metadata ở consumer

Một cách trực tiếp là nhận `org.springframework.amqp.core.Message` trong `@RabbitListener`:

```java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "app.orders.created.q")
    public void handle(Message message) {
        MessageProperties props = message.getMessageProperties();

        String eventId = props.getMessageId();
        String correlationId = props.getCorrelationId();

        Object eventType = props.getHeaders().get("eventType");
        Object schemaVersion = props.getHeaders().get("schemaVersion");
        Object tenantId = props.getHeaders().get("tenantId");

        String body = new String(message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "event=%s correlation=%s type=%s schema=%s tenant=%s body=%s%n",
                eventId, correlationId, eventType, schemaVersion, tenantId, body);
    }
}
```

Đoạn trên minh họa cách đọc, **không phải xử lý production**: cần xác thực schema/tenant, tránh log PII, xử lý idempotency và lỗi nghiệp vụ. Chỉ decode UTF-8 khi đã xác nhận content type/encoding phù hợp; nếu body là binary hoặc compressed, phải dùng cách giải mã tương ứng.

Trong nhiều trường hợp, dùng `@Payload` và `@Header` giúp code nhận message gọn hơn:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "app.orders.created.q")
public void onCreated(
        @Payload String body,
        @Header("eventType") String eventType,
        @Header("schemaVersion") Integer schemaVersion) {

    System.out.printf("type=%s schema=%d payload=%s%n",
            eventType, schemaVersion, body);
}
```

Nếu header bắt buộc vắng mặt hoặc không chuyển được kiểu, framework có thể báo lỗi khi gọi listener. Với producer cũ chưa có header, nên thiết kế versioning/chính sách mặc định rõ ràng hoặc khai báo header tùy chọn khi phù hợp, tránh giả định mọi sự kiện lịch sử có metadata mới.

### Standard properties và thông tin nhận thực tế

Khi nhận message, Spring AMQP có thể đưa thêm metadata do broker cung cấp vào `MessageProperties`:

```java
String exchange = props.getReceivedExchange();
String routingKey = props.getReceivedRoutingKey();
long deliveryTag = props.getDeliveryTag();
```

Các trường `receivedExchange` và `receivedRoutingKey` phản ánh đường message được nhận, còn `deliveryTag` dùng trong phạm vi channel cho cơ chế acknowledgement phù hợp. Chúng **không phải custom header** được producer đặt bằng `setHeader(...)`. Không sử dụng `deliveryTag` làm ID nghiệp vụ toàn hệ thống: nó chỉ có ý nghĩa đối với delivery trên một channel, không ổn định qua các lần nhận lại.

## 9. Phân biệt publish properties với những lựa chọn của RabbitTemplate/broker

Một số tính năng dễ bị nhầm là thứ `MessagePostProcessor` có thể giải quyết, nhưng chúng thuộc thành phần khác.

| Nhu cầu | Thiết lập đúng nơi | Vì sao |
| --- | --- | --- |
| Gắn `messageId`, `contentType`, custom headers | `MessagePostProcessor` / `MessageProperties` | Đây là metadata thuộc message |
| Chọn exchange/routing key khi publish | Tham số `RabbitTemplate.convertAndSend(...)` | Đây là địa chỉ định tuyến |
| Phát hiện message không định tuyến được | `mandatory` và publisher returns | Return là phản hồi từ broker, không phải header |
| Biết broker đã chấp nhận publish | Publisher confirms | Confirm do broker phát về, không suy ra từ delivery mode |
| Đặt queue durable/quorum, DLX, prefetch | Queue/binding/policy, listener container | Đây là cấu hình tài nguyên hoặc consumer |
| Gửi lại message sau mất kết nối/crash | Outbox/queue bền vững phía ứng dụng, retry | Processor không duy trì lịch sử publish |
| Chống xử lý event hai lần | Consumer idempotency | Message ID chỉ là định danh, broker không deduplicate tự động |

Ví dụ cấu hình hỗ trợ publish đáng tin cậy trong Spring Boot:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Cấu hình này chỉ **bật khả năng** nhận confirms/returns theo đường tương ứng. Ứng dụng vẫn cần xử lý confirm callback/returned message, lưu lại message chưa xác nhận và tổ chức retry phù hợp.

### Không nhầm `expiration` với retry tự động

Nếu processor đặt:

```java
props.setExpiration("60000");
props.setHeader("retryAttempt", 1);
```

điều đó **không tự tạo retry sau 60 giây**. TTL khiến message đủ điều kiện hết hạn theo quy tắc broker; retry thực sự cần DLX + routing phù hợp, delayed mechanism phù hợp hoặc ứng dụng chủ động lên lịch và publish lại.

## 10. MessagePostProcessor trong quy trình retry và idempotency

Với một sự kiện quan trọng, quy trình hợp lý là:

```mermaid
flowchart TD
    A[Business transaction] --> O[Outbox lưu eventId, payload và metadata]
    O --> P[Publisher lấy sự kiện chưa gửi]
    P --> M[MessagePostProcessor gắn metadata]
    M --> R[RabbitTemplate publish]
    R --> C{Publisher confirm + routing hợp lệ?}
    C -->|Có| S[Đánh dấu outbox SENT]
    C -->|Không / chưa biết| T[Giữ event và lên lịch retry]
    T --> P
    S --> U[Consumer nhận message]
    U --> D{eventId đã xử lý?}
    D -->|Có| K[Không lặp side effect]
    D -->|Chưa| B[Xử lý và ghi nhận eventId nguyên tử]
```

Sự kiện phải có `eventId` ổn định được tạo **một lần trước khi lưu outbox**. Ví dụ, processor gọi `UUID.randomUUID()` ngay trong mỗi lần publish sẽ gắn một ID mới khi retry, làm yếu cơ chế phát hiện duplicate.

`retryAttempt` là thông tin về chính sách vận hành, không phải định danh mới. Nếu cùng một outbox event được publish lại, có thể tăng attempt ở bản ghi outbox và truyền vào custom header, nhưng consumer vẫn nhận cùng `messageId`.

Ví dụ processor nhận metadata từ bản ghi đã lưu:

```java
public MessagePostProcessor metadataFor(OutboxEvent event) {
    return message -> {
        MessageProperties p = message.getMessageProperties();
        p.setMessageId(event.eventId());
        p.setCorrelationId(event.correlationId());
        p.setHeader("eventType", event.eventType());
        p.setHeader("schemaVersion", event.schemaVersion());
        p.setHeader("retryAttempt", event.attemptCount());
        return message;
    };
}
```

`OutboxEvent` trong ví dụ là kiểu dữ liệu do ứng dụng tự định nghĩa; đoạn này minh họa API chứ không phải một lớp chạy độc lập. Event ID và payload đã lưu phải không đổi qua các lần publish lại; nếu chính sách cho phép cập nhật metadata attempt, cần làm rõ giá trị nào được giữ nguyên và giá trị nào đổi khi retry.

**Ranh giới bảo đảm:** MessagePostProcessor bổ sung metadata; nó không làm publish trở thành nguyên tử cùng giao dịch database. Nếu publisher mất kết nối đúng lúc broker đã nhận nhưng confirm bị thất lạc, việc gửi lại có thể tạo bản sao và consumer cần idempotency.

## 11. Kiểm thử processor và đường truyền metadata

### Kiểm thử processor đơn vị

Chỉ cần tạo một `Message` cục bộ là có thể kiểm tra processor có đặt đúng properties/headers hay không:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.core.MessageProperties;

class MessageMetadataTest {

    @Test
    void addsMetadataWithoutChangingBody() {
        byte[] body = "{\"orderId\":\"ORD-1024\"}"
                .getBytes(StandardCharsets.UTF_8);

        Message original = new Message(body, new MessageProperties());

        MessagePostProcessor processor = message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId("evt-1024");
            props.setHeader("schemaVersion", 2);
            props.setHeader("sourceService", "order-service");
            return message;
        };

        Message processed = processor.postProcessMessage(original);

        assertEquals("evt-1024",
                processed.getMessageProperties().getMessageId());
        assertEquals(2,
                processed.getMessageProperties()
                        .getHeaders().get("schemaVersion"));
        assertEquals("order-service",
                processed.getMessageProperties()
                        .getHeaders().get("sourceService"));
        assertEquals(
                new String(body, StandardCharsets.UTF_8),
                new String(processed.getBody(), StandardCharsets.UTF_8));
    }
}
```

Đây là test logic xử lý metadata; nó **không xác minh** sự tương thích của type conversion hoặc khả năng gửi và nhận qua RabbitMQ thật. Nó có thể dùng JUnit 5 theo bộ dependency kiểm thử của dự án.

### Kiểm thử tích hợp qua RabbitMQ

Khi có broker kiểm thử và queue riêng, chạy các bước:

1. Tạo exchange/queue/binding và chạy ứng dụng Spring Boot.
2. Producer publish `orders.created` kèm `eventId=evt-1024`, `schemaVersion=2`, `sourceService=order-service` và content type JSON.
3. Consumer nhận bằng `@RabbitListener(Message message)` rồi kiểm tra `messageId`, `contentType`, `getHeaders()` và body.
4. Publish thêm một message khác với `schemaVersion=3`; xác minh processor không giữ nhầm dữ liệu từ message trước.
5. Tạo message thiếu header bắt buộc, kiểm tra consumer báo lỗi/đưa ra quyết định tương thích với schema cũ như chính sách đã chọn.
6. Gửi lại một event với cùng `messageId`, kiểm tra consumer chỉ áp dụng side effect một lần khi đã có cơ chế idempotency.
7. Nếu dùng `expiration`, quan sát hành vi hết hạn với cấu hình queue phù hợp; đừng coi việc chờ đúng số mili giây là bằng chứng broker giao message theo lịch.

Có thể mở RabbitMQ Management UI để kiểm tra queues và counters. Muốn kiểm tra chính xác message headers/properties, nên ghi log kiểm soát ở consumer hoặc dùng công cụ lấy message trong **queue test**; tránh thao tác lấy message từ queue production có thể ảnh hưởng tiêu thụ.

### Bảng kết quả mong đợi

| Kiểm tra | Kết quả đúng |
| --- | --- |
| Body JSON | Giữ đúng bytes/định dạng mà producer gửi |
| `messageId` | Bằng event ID đã cấp trước publish |
| `correlationId` | Giữ ngữ cảnh request tương ứng |
| `contentType` | Phản ánh đúng định dạng body |
| `schemaVersion` | Có kiểu giá trị thống nhất và đọc được |
| `sourceService` | Không bị ghi đè sai bởi producer khác |
| Retry cùng event | Giữ nguyên event ID |
| Duplicate | Không tạo trùng hiệu ứng nghiệp vụ ở consumer |

## 12. Những lỗi thường gặp

| Sai lầm | Tác động | Cách xử lý |
| --- | --- | --- |
| Đặt `contentType=application/json` nhưng body không phải JSON | Consumer giải mã lỗi | Dùng converter đúng và bảo đảm metadata khớp body |
| Gắn header `deliveryMode` thay vì property | Broker không hiểu ý định persistence | Gọi `setDeliveryMode(...)` |
| Đặt `priority` nhưng queue không hỗ trợ | Không thấy ưu tiên như kỳ vọng | Kiểm tra cấu hình queue và giới hạn priority |
| Dùng `expiration` như lịch chạy job chính xác | Message không được giao ở thời điểm mong muốn | Chọn cơ chế scheduler/delayed delivery thích hợp |
| Sinh `messageId` mới trong mỗi retry | Consumer khó nhận diện duplicate | Tạo event ID khi lập sự kiện và giữ nguyên |
| Ép mọi header sang `String` | Lỗi kiểu ở consumer | Quy ước AMQP types và xác thực khi đọc |
| Ghi `tenantId` từ request chưa xác thực | Có thể xử lý sai phân vùng dữ liệu | Gắn header từ identity đã xác thực |
| Ghi đè header do converter quản lý | Phá type mapping/deserialization | Tôn trọng metadata framework và cấu hình converter |
| Dùng shared mutable field trong processor singleton | Header của các request bị lẫn | Processor stateless hoặc nhận dữ liệu riêng theo lần gửi |
| Nghĩ processor sẽ retry sau mất mạng | Mất message nếu không có cơ chế lưu/confirm | Outbox + publisher confirms + retry |
| Xem delivery tag là message ID | ID không ổn định giữa các lần nhận | Dùng event ID/message ID riêng |
| Thêm nhiều metadata lớn vào headers | Tăng chi phí và có thể vượt giới hạn broker | Chỉ giữ metadata cần thiết, đưa dữ liệu lớn vào payload/storage |

## 13. Bài tập vận dụng

**Tình huống:** Dịch vụ `inventory-service` cần nhận sự kiện `orders.created` từ `order-service`. Mỗi message có schema version, tenant, event ID và correlation ID. Khi dịch vụ đặt hàng bị gián đoạn kết nối RabbitMQ, publisher phải có thể gửi lại event cũ; consumer không được trừ tồn kho hai lần.

**Yêu cầu thực hiện:**

1. Viết `MessagePostProcessor` để gắn `messageId`, `correlationId`, `contentType`, `schemaVersion` và `tenantId` vào message JSON.
2. Định nghĩa một phương thức producer dùng `RabbitTemplate.convertAndSend(exchange, routingKey, payload, processor)`.
3. Viết `@RabbitListener` nhận `Message`, đọc headers và kiểm tra sự kiện có trường bắt buộc.
4. Đảm bảo `messageId` được sinh từ nguồn dữ liệu nghiệp vụ/outbox trước khi gửi, giữ nguyên khi retry.
5. Viết test đơn vị xác minh processor không sửa body và test tích hợp xác minh consumer thấy đủ metadata.
6. Thử gửi cùng `messageId` hai lần, kiểm tra cơ chế idempotency ngăn việc trừ tồn kho hai lần.

**Câu hỏi tự kiểm tra:**

1. Sự khác biệt giữa `MessageConverter` và `MessagePostProcessor` là gì?
2. Khi nào nên dùng lambda của từng lần `convertAndSend` và khi nào nên dùng processor bean dùng chung?
3. `messageId` và `correlationId` có cần giống nhau không? Chúng phục vụ hai mục tiêu gì?
4. Vì sao `deliveryMode=PERSISTENT` không tự bảo đảm không mất message?
5. Đặt `retryAttempt=3` trong header có làm broker tự retry message ba lần không?
6. Consumer có thể phân biệt standard properties với custom headers bằng API nào?
7. Điều gì sẽ xảy ra nếu consumer kỳ vọng `Integer schemaVersion` nhưng publisher gửi một String không chuyển đổi được?
8. Metadata như `x-death` và `__TypeId__` nên được xử lý thế nào để không phá hợp đồng giữa broker, converter và application?

## 14. Ghi nhớ

`MessagePostProcessor` là cơ chế của Spring AMQP để **điều chỉnh message sau conversion và trước khi publish** trong các đường gọi sử dụng nó. Các standard properties như `contentType`, `messageId`, `correlationId`, `deliveryMode`, `expiration` cần được đặt bằng API riêng; custom metadata đặt qua `setHeader(...)`.

Một thiết kế tốt có **hợp đồng metadata rõ ràng** giữa producer và consumer, hạn chế kiểu dữ liệu phức tạp, tách phần động theo từng lần gửi khỏi processor dùng chung, giữ event ID ổn định khi retry và không nhầm việc gắn properties với bảo đảm delivery. Trong ứng dụng dùng RabbitMQ thực tế, kết hợp những kỹ thuật này với topology đúng, publisher confirms, consumer acknowledgements, dead-letter, retry và bảo mật theo yêu cầu nghiệp vụ.

## Tài liệu tham khảo

- [Spring AMQP Reference — Message](https://docs.spring.io/spring-amqp/reference/amqp/message.html)
- [Spring AMQP Reference — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
