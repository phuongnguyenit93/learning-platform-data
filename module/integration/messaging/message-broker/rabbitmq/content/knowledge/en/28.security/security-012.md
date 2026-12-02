# Giảm rủi ro giải tuần tự hóa dữ liệu không đáng tin trong Java

## Mục tiêu học tập

Một message từ RabbitMQ thường gồm **body dạng byte** và các thuộc tính như `contentType`, `messageId`, `headers`. Producer gửi message qua exchange; RabbitMQ định tuyến đến queue theo binding và routing key; Java Client hoặc Spring AMQP nhận message rồi chuyển byte thành đối tượng Java. Bước chuyển đổi đó là **ranh giới tin cậy**: một message đến được queue không có nghĩa nội dung và metadata của nó đáng tin.

Bài này thuộc chương **Bảo mật** của module RabbitMQ, tập trung vào nguy cơ **deserialization (giải tuần tự hóa)** khi Java xử lý message không đáng tin. Sau bài, bạn sẽ:

1. Hiểu vì sao `ObjectInputStream.readObject()` và Java native serialization gây rủi ro khi nhận byte từ nguồn không tin cậy.
2. Nhận diện việc `SimpleMessageConverter` hoặc `SerializerMessageConverter` của Spring AMQP có thể kích hoạt Java deserialization dựa trên `contentType`.
3. Thay message Java serialized bằng JSON/Protobuf/Avro có **schema và DTO cụ thể**, không tin tên class do producer gửi.
4. Cấu hình Spring AMQP JSON converter với **trusted packages** và phân biệt API Jackson 2 (Spring AMQP 3.x) với Jackson 3 (Spring AMQP 4.x).
5. Áp dụng allowlist và `ObjectInputFilter` để giảm rủi ro trong trường hợp legacy chưa thể bỏ Java serialization.
6. Kết hợp giới hạn kích thước/độ sâu, kiểm tra schema, quyền broker, retry/DLQ, quan sát và các ca kiểm thử âm.
7. Lập kế hoạch chuyển đổi format message mà không làm mất sự kiện, không kích hoạt vòng lặp poison message và không gây lỗi cho consumer cũ.

> **Phạm vi giao thức:** RabbitMQ AMQP 0-9-1 với Java hoặc Spring Boot/Spring AMQP. Trên Spring Boot 3.x và 4.0–4.1, starter AMQP 0-9-1 là `spring-boot-starter-amqp`; từ Boot 4.2, dùng `spring-boot-starter-rabbitmq`. Quy tắc bảo mật deserialization áp dụng cả ngoài RabbitMQ, nhưng ví dụ dưới đây tập trung vào message consumer.

## 1. Mô hình đe dọa: ai kiểm soát bytes và metadata?

Giả sử Order Service phát sự kiện `OrderCreated` cho Billing Service. Khi nhận message, Billing muốn chuyển payload thành `OrderCreatedV1` rồi lưu hóa đơn.

```mermaid
flowchart LR
    P["Order Publisher"] -->|"basic.publish"| E{{"orders.events"}}
    E --> Q[("billing.order-created.q")]
    Q --> G{"Ranh giới tin cậy<br/>kiểm tra envelope + body"}
    G -->|"Hợp lệ"| DTO["Parse vào DTO cụ thể"]
    DTO --> V["Validate schema và nghiệp vụ"]
    V --> B["Billing Service<br/>idempotent"]
    G -->|"Không hợp lệ"| DLQ[("Quarantine / DLQ")]
    U["Publisher bị xâm nhập<br/>hoặc account quyền rộng"] -. "byte và headers giả mạo" .-> E
```

Broker có thể xác thực user, kiểm tra resource/topic permissions và định tuyến chính xác, nhưng thường **không diễn giải JSON hay Java object graph để bảo đảm an toàn cho ứng dụng**. Message có thể xuất phát từ:

- Một producer hợp lệ nhưng chứa bug hoặc bị xâm nhập.
- Một publisher sử dụng chung tài khoản quá rộng.
- Một dịch vụ ở vhost hoặc exchange chia sẻ có quyền publish không phù hợp.
- Dữ liệu cũ được replay từ DLQ hoặc migration có contract khác.
- Một connector/bridge nhận dữ liệu bên ngoài rồi đưa vào RabbitMQ.

Đừng coi `localhost`, private network, queue durable hay TLS là lý do để bỏ validation. TLS bảo vệ đường truyền và danh tính kết nối; nó không biến **nội dung do producer cung cấp** thành một đối tượng Java an toàn.

### Các bề mặt tấn công thường bị bỏ sót

| Bề mặt | Giá trị do producer có thể cung cấp | Điều có thể xảy ra nếu consumer tin trực tiếp |
| --- | --- | --- |
| `body` | Byte Java serialization, JSON, text, nén, protobuf | Khởi tạo kiểu không mong muốn, lỗi parser, quá tải CPU/RAM |
| `contentType` | `application/x-java-serialized-object`, `application/json` | Message converter chọn **nhánh giải mã** không mong đợi |
| `__TypeId__` và các type headers | Tên class Java hoặc alias kiểu | Converter có thể cố resolve một kiểu khác contract |
| `schemaVersion` / `eventType` | Event không hỗ trợ hoặc version giả | Xử lý nhầm schema, sai business invariant |
| `messageId` / `eventId` | ID trùng, quá dài, không đúng format | Bỏ qua sự kiện hợp lệ hoặc ghi idempotency sai |
| Dữ liệu lồng sâu / mảng lớn | JSON object graph, chuỗi cực dài | Cạn bộ nhớ, parser DoS, tăng consumer latency |
| Replay qua DLQ | Bản tin cũ đã bị reject trước đó | Poison message lặp vô hạn nếu không có quy trình xử lý |

**Nguyên tắc trung tâm:** mọi byte và header từ message đều là **input**, không phải chỉ thị để ứng dụng tự tải class, gọi constructor hay thực hiện nghiệp vụ với quyền cao.

## 2. Java native serialization nguy hiểm ở điểm nào?

Java có cơ chế biến một đối tượng triển khai `java.io.Serializable` thành byte rồi dựng lại bằng `ObjectInputStream.readObject()`. Điểm nguy hiểm nằm ở việc **đọc object graph có thể kích hoạt code của các class trong classpath**, bao gồm các hook/logic phục hồi object. Với class và thư viện phù hợp, dữ liệu không đáng tin có thể gây hậu quả nghiêm trọng.

Mẫu nguy hiểm khi đọc trực tiếp message body:

```java
// KHÔNG dùng cho byte nhận từ publisher không đáng tin.
try (var stream = new java.io.ObjectInputStream(
        new java.io.ByteArrayInputStream(messageBody))) {
    Object value = stream.readObject();
    // Đến đây đã quá muộn để coi cast là lớp bảo vệ.
    OrderCreatedV1 event = (OrderCreatedV1) value;
}
```

**Kiểm tra kiểu bằng cast sau `readObject()` không ngăn quá trình deserialization nguy hiểm**, vì object đã được dựng trước khi cast chạy. Tương tự, một `instanceof` chạy sau deserialization không thay thế kiểm tra class **trước** khi giải mã.

Rủi ro phụ thuộc vào dữ liệu, code đang có trong classpath và phiên bản thư viện. Không phải mọi message Java-serialized đều thực thi mã tùy ý, nhưng **không có cơ sở để xem giải tuần tự hóa dữ liệu không tin cậy là an toàn theo mặc định**.

### Vì sao đây là vấn đề đặc biệt với message broker?

1. Message có thể tồn tại trong queue nhiều giờ và được replay sau khi consumer cập nhật thư viện/classpath.
2. Publisher và consumer thường có quyền, cấu hình, phiên bản Java khác nhau.
3. Người vận hành có thể đưa lại message từ DLQ mà không kiểm tra content type.
4. Consumer chạy với credential để truy cập database, API và secrets; hậu quả của việc dựng object lạ có thể vượt xa một lỗi parsing thông thường.
5. Nhiều consumer dùng chung một exchange nên message tới đúng queue chưa bảo đảm nguồn payload đúng contract.

**Khuyến nghị ưu tiên:** không dùng Java native serialization làm wire format giữa các dịch vụ. Nếu cần cấu trúc dữ liệu phong phú, hãy dùng **JSON, Protobuf hoặc Avro** với **schema, type cố định, validation và giới hạn tài nguyên**.

## 3. Spring AMQP: contentType có thể dẫn vào nhánh Java deserialization

`RabbitTemplate` và listener container dùng `MessageConverter` để chuyển giữa bytes và Java values. Hai họ converter cần đặc biệt lưu ý:

| Converter | Khi nhận message | Rủi ro và biện pháp |
| --- | --- | --- |
| `SimpleMessageConverter` | Chuyển text/plain thành String; `application/x-java-serialized-object` có thể kích hoạt deserialization; loại khác thường trả byte[] | Không cho message không đáng tin đi vào nhánh Java serialization; nếu legacy, đặt `allowedListPatterns` |
| `SerializerMessageConverter` | Có thể dùng Spring `Deserializer`/`DefaultDeserializer` với Java serialized bytes | Giới hạn kiểu được deserialize, không dùng với nguồn không tin |
| `Jackson2JsonMessageConverter` | JSON → Java theo Jackson 2 (Spring AMQP 3.x; API cũ) | Trusted packages, DTO cụ thể, không mở rộng type metadata |
| `JacksonJsonMessageConverter` | JSON → Java theo Jackson 3 (Spring AMQP 4.x) | Chỉ định trusted packages tường minh, kiểm soát schema/type headers |
| Raw `Message`/`byte[]` | Ứng dụng nhận bytes rồi quyết định parser | Có thể kiểm tra size, content type và event type **trước** khi parse |

Tài liệu Spring AMQP mô tả rõ: `SimpleMessageConverter` có thể thử giải tuần tự hóa khi nhận `content-type: application/x-java-serialized-object`. **Content type là metadata do publisher kiểm soát**; không nên xem một header là chứng chỉ an toàn. Nếu producer được gửi tùy ý, chỉ cần đặt sai content type cũng có thể làm consumer đi qua một converter path khác với mong muốn.

### Không đặt bộ chuyển đổi deserialization rộng làm mặc định

Một thiết kế không an toàn:

```text
RabbitMQ queue
  -> converter tự chọn kiểu theo header do producer gửi
  -> deserialize Object / Serializable
  -> handler(Object value)
  -> cast / gọi nghiệp vụ
```

Thiết kế ưu tiên:

```text
RabbitMQ queue theo event contract
  -> kiểm tra content type + body size + schemaVersion
  -> parser được chọn bởi code đáng tin
  -> DTO OrderCreatedV1 cụ thể
  -> bean validation / business validation
  -> xử lý idempotent và ACK
```

**Không** dùng `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true` hoặc `-Dspring.amqp.deserialization.trust.all=true` để “sửa nhanh” lỗi class bị từ chối. Hai tùy chọn này có thể làm vô hiệu hóa lớp bảo vệ allowlist cho Java deserialization. Trong môi trường production hoặc nhận message không đáng tin, phải giữ **trust all tắt**.

## 4. Hợp đồng JSON an toàn hơn: eventType và DTO do consumer chọn

Thay vì truyền một class Java đã serialize, producer phát một JSON event có cấu trúc rõ:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "eventId": "evt-7fe1",
  "orderId": "DH-1001",
  "occurredAtEpochMs": 1795000000000
}
```

**Các quy tắc:**

- Content type `application/json`, body UTF-8, không gửi Java serialized object.
- `eventType` là **tên sự kiện nghiệp vụ**, không phải tên class trong JVM.
- `schemaVersion` chỉ định schema do consumer hỗ trợ; version không biết phải được xử lý theo chính sách, không đoán.
- `eventId` định danh **một sự kiện logic** và giữ nguyên khi producer retry cùng event.
- `orderId` phải hợp lệ theo contract; dữ liệu không hợp lệ được reject hoặc đưa quarantine.
- Consumer định nghĩa **DTO concrete** tương ứng và chỉ giải mã vào DTO đó.

Ví dụ DTO bằng Java record:

```java
package com.example.orders.contract;

public record OrderCreatedV1(
        String eventType,
        int schemaVersion,
        String eventId,
        String orderId,
        long occurredAtEpochMs) {
}
```

Java record là DTO đơn giản, không cần `Serializable`. **Record không tự validate mọi field**: consumer vẫn phải kiểm tra độ dài chuỗi, ký tự hợp lệ, giới hạn số, event type, version và business rules.

### Schema và metadata không phải cơ chế thực thi class

Nên dùng schema registry/AsyncAPI/JSON Schema hoặc contract được version hóa để công bố:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| `eventType` | `order.created` | Thuộc allowlist tên sự kiện |
| `schemaVersion` | `1` | Version được consumer hỗ trợ |
| `eventId` | `evt-7fe1` | Không rỗng, độ dài giới hạn, ổn định khi retry |
| `orderId` | `DH-1001` | Khớp format nghiệp vụ, không tin input tự do |
| `occurredAtEpochMs` | Số epoch ms | Trong khoảng hợp lý theo clock/contract |
| `contentType` | `application/json` | Kiểm tra trước khi parse |
| Body size | Ví dụ tối đa `64 KiB` | Từ chối sớm nếu vượt giới hạn |

Nếu dùng header `__TypeId__` cho giao tiếp giữa ứng dụng Spring, hãy coi nó là **untrusted metadata**, giới hạn giá trị theo danh sách alias/type được cho phép. Không sử dụng một header FQCN tùy ý làm lệnh khởi tạo đối tượng trên classpath.

## 5. Spring Boot 4.2+: Jackson 3 với trusted packages tường minh

Trong Spring AMQP 4.x, converter JSON mới là `org.springframework.amqp.support.converter.JacksonJsonMessageConverter`, dựa trên Jackson 3. Một số constructor trong API có cấu hình trusted packages rộng; **không dựa vào mặc định không kiểm soát được**. Hãy chỉ định package của DTO cần thiết khi tạo converter.

### Dependency

```xml
<!-- Với Spring Boot 4.2+, RabbitMQ AMQP 0-9-1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Spring Boot parent/BOM nên quản lý version Spring AMQP/Jackson tương thích. Nếu dự án tách riêng Jackson JSON starter, kiểm tra dependency tree và tránh trộn Jackson 2/3 ngoài ý muốn.

### Cấu hình converter và listener container

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SafeRabbitJsonConfiguration {

    @Bean
    JacksonJsonMessageConverter safeJsonConverter() {
        // Chỉ package DTO thuộc contract đã được kiểm soát.
        // KHÔNG dùng "*" hoặc "com.example" quá rộng.
        return new JacksonJsonMessageConverter(
                "com.example.orders.contract");
    }

    @Bean("safeOrderListenerFactory")
    SimpleRabbitListenerContainerFactory safeOrderListenerFactory(
            ConnectionFactory connectionFactory,
            JacksonJsonMessageConverter safeJsonConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(safeJsonConverter);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Ví dụ này tạo factory tối thiểu để thấy rõ converter và chính sách reject. Trong một dự án Spring Boot đã có cấu hình custom retry/observation/concurrency, cần hợp nhất những thiết lập đó trong factory thật; đừng vô tình bỏ chúng khi tạo factory mới.

Listener khai báo **type cụ thể**:

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.created.v1.q",
            containerFactory = "safeOrderListenerFactory")
    public void onEvent(OrderCreatedV1 event) {
        if (!"order.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.eventId().length() > 128
                || event.orderId() == null
                || !event.orderId().matches("DH-[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid OrderCreatedV1 contract");
        }

        service.processOnce(event);
    }
}
```

`OrderService` là bean nghiệp vụ do ứng dụng cung cấp, phải hiện thực xử lý **idempotent** theo `eventId`. Trong project thật, dùng validation layer/Bean Validation cho DTO thay vì đặt mọi kiểm tra trong listener.

**Ý nghĩa bảo mật:** chữ ký `onEvent(OrderCreatedV1 event)` cung cấp loại dữ liệu mong đợi để Spring converter có thể suy luận kiểu đích. Trusted packages bổ sung rào chắn khi type metadata được sử dụng. **Không** đổi chữ ký thành `Object` hoặc `Serializable` rồi đặt type precedence thiên về `__TypeId__` chỉ để xử lý mọi message linh hoạt.

### Spring AMQP 3.x / Spring Boot 3.x

Ở Spring AMQP 3.x, JSON converter tương ứng là `Jackson2JsonMessageConverter` (Jackson 2):

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

@Bean
Jackson2JsonMessageConverter safeJsonConverter() {
    return new Jackson2JsonMessageConverter(
            "com.example.orders.contract");
}
```

Trên Spring AMQP 4.x, API Jackson 2 đã được đánh dấu deprecated for removal; khi nâng cấp cần đổi converter/type mapper tương ứng và kiểm tra cách map header type. Đừng copy import Jackson 2 sang nhánh 4.x rồi cố dùng class đã bị deprecated lâu dài.

## 6. Không tin header __TypeId__: ánh xạ alias và giới hạn kiểu

Spring AMQP JSON converter có thể dùng header kiểu như `__TypeId__` (và container type headers) để suy ra Java class khi cần. Nếu publisher gửi:

```text
contentType = application/json
__TypeId__  = com.some.package.UnexpectedType
body        = { ... }
```

thì ứng dụng **không nên** coi giá trị này là lựa chọn tự do loại class. Cách an toàn hơn là **chữ ký listener cụ thể** hoặc ánh xạ alias do code kiểm soát.

### Giới hạn alias bằng DefaultClassMapper

Nếu hệ thống phải dùng type ID header để phân biệt một danh sách event đã thống nhất, có thể map alias tới class được cho phép:

```java
import com.example.orders.contract.OrderCreatedV1;
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

@Bean
JacksonJsonMessageConverter contractJsonConverter() {
    var mapper = new DefaultClassMapper();
    mapper.setTrustedPackages("com.example.orders.contract");
    mapper.setIdClassMapping(Map.of(
            "order.created.v1", OrderCreatedV1.class));

    var converter = new JacksonJsonMessageConverter(
            "com.example.orders.contract");
    converter.setClassMapper(mapper);
    return converter;
}
```

Với ví dụ này, `__TypeId__=order.created.v1` có mapping rõ ràng. Cần phân biệt:

- `trustedPackages` là **giới hạn theo package**, không phải allowlist từng schema event.
- `idClassMapping` định nghĩa những alias mà code thừa nhận; **không mặc định cấm tuyệt đối mọi FQCN khác** nếu type mapper còn cơ chế fallback.
- Listener có **tham số concrete** và schema validation vẫn là tuyến phòng thủ chính.
- Nếu cần chính sách **chỉ một số alias hợp lệ**, kiểm tra `__TypeId__`/`eventType` với allowlist trước khi gọi converter, hoặc sử dụng một custom mapper không fallback theo tên class.

Đừng tin `@JsonTypeInfo` do dữ liệu không kiểm soát chỉ định class tùy ý, và đừng bật Jackson default typing/unsafe polymorphic deserialization cho `Object` hay interface rộng khi không có allowlist subtype. JSON **không miễn nhiễm** với lỗi deserialization nếu ứng dụng cho phép chọn class bằng input.

## 7. Kiểm tra envelope trước khi gọi JSON parser

Ngay cả với JSON và DTO cụ thể, một message body cực lớn hoặc cấu trúc quá sâu có thể làm consumer tốn tài nguyên. Khi cần chủ động từ chối **trước khi converter chạy**, nên nhận raw `org.springframework.amqp.core.Message` thay vì để `MessageConverter` dựng object trước khi listener được gọi.

### Lớp kiểm tra trước khi xử lý

Ví dụ listener manual ACK, phân tách **validation failure** với **business failure**:

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class GuardedRawOrderListener {
    private static final int MAX_BODY_BYTES = 64 * 1024;

    private final SafeOrderPayloadParser parser;
    private final OrderService service;

    public GuardedRawOrderListener(
            SafeOrderPayloadParser parser, OrderService service) {
        this.parser = parser;
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.created.v1.q",
            ackMode = "MANUAL")
    public void onRaw(Message raw, Channel channel) throws IOException {
        long tag = raw.getMessageProperties().getDeliveryTag();
        byte[] body = raw.getBody();
        String contentType =
                raw.getMessageProperties().getContentType();

        // Reject trước bất kỳ Java deserialization / JSON parsing nào.
        if (body == null
                || body.length == 0
                || body.length > MAX_BODY_BYTES
                || !"application/json".equals(contentType)) {
            channel.basicReject(tag, false);
            return;
        }

        OrderCreatedV1 event;
        try {
            // Parser giải mã vào kiểu concrete và validate schema.
            event = parser.parseAndValidate(body);
        }
        catch (InvalidOrderPayloadException invalid) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Hoàn tất giao dịch nghiệp vụ / inbox trước khi ACK.
            service.processOnce(event);
        }
        catch (Exception processingFailure) {
            // Giả định queue có DLX/retry policy phù hợp.
            channel.basicNack(tag, false, false);
            return;
        }

        // Tách khỏi catch nghiệp vụ để không NACK khi ACK bị lỗi.
        channel.basicAck(tag, false);
    }
}
```

Các kiểu `SafeOrderPayloadParser`, `OrderCreatedV1`, `InvalidOrderPayloadException` và `OrderService` là thành phần contract/business của ứng dụng; cần cung cấp bean hiện thực khi chạy trọn project. **Không dùng lại cả `GuardedRawOrderListener` và `OrderCreatedListener` ở mục 5 trên cùng queue trong một test**, vì chúng sẽ trở thành competing consumers.

### Hợp đồng parser tối thiểu

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;

public interface SafeOrderPayloadParser {
    // Chỉ parse JSON và tạo OrderCreatedV1.
    // Kiểm tra schemaVersion, eventType và giới hạn field.
    // Lỗi input: throw InvalidOrderPayloadException.
    OrderCreatedV1 parseAndValidate(byte[] body);
}
```

Ví dụ hai contract phụ trợ cho đoạn listener:

```java
package com.example.orders.consumer;

public class InvalidOrderPayloadException extends RuntimeException {
    public InvalidOrderPayloadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;

public interface OrderService {
    // Hiện thực phải dùng transaction và idempotency theo eventId.
    void processOnce(OrderCreatedV1 event);
}
```

Parser thực tế phải chọn loại đích `OrderCreatedV1.class` từ **code**, không từ `__TypeId__` của producer. Nếu dùng Jackson, cấu hình giới hạn **nesting depth, string length, number length, object properties**, phân biệt lỗi parser với lỗi nghiệp vụ và validate sau khi giải mã. Một parser JSON chỉ kiểm tra syntax chưa đảm bảo event hợp lệ. Parser nên chuyển lỗi cú pháp/schema sang `InvalidOrderPayloadException`; business service cần triển khai giao dịch và nhận diện `eventId` trùng trước khi tạo side effect.

**Lưu ý:** Spring listener conversion có thể lỗi **trước khi phương thức listener được gọi** nếu bạn dùng tham số DTO và converter không an toàn/không hỗ trợ format. Khi đó, `try/catch` trong listener không chạy; phải cấu hình container error handler/reject policy và thử nghiệm độc lập. Raw `Message` như trên giúp kiểm tra body trước trong chính handler.

### Giới hạn tài nguyên ở nhiều lớp

| Lớp | Bảo vệ cần thiết | Giới hạn |
| --- | --- | --- |
| Producer/Ingress | Contract, size limit trước publish | Không ngăn producer bị xâm nhập nếu broker cho quyền |
| RabbitMQ | Max message size/broker policies, quotas, vhost permissions | Không thay thế schema validation |
| Consumer trước parse | `body.length`, content type, allowlist eventType | Chưa kiểm tra object graph JSON |
| JSON parser | Max depth, string length, number length, token constraints | Không hiểu mọi invariant nghiệp vụ |
| DTO/business validation | Required fields, enum, timestamp, ID format, referential checks | Không thay thế idempotency |
| Runtime | CPU/memory limits, prefetch, concurrency và timeout | Không tự xác định message độc hại |

Không tin hoàn toàn vào `contentLength` header do producer tự gắn: **kiểm tra kích thước thực của `byte[]`** đã nhận. Nếu body được nén, phải giới hạn cả **kích thước sau giải nén** và tỷ lệ nén để tránh decompression bomb. Trong ứng dụng có giới hạn rất thấp, cân nhắc kiểm soát ở ingress/broker để không phải nhận một message quá lớn vào bộ nhớ trước khi kiểm tra `body.length`.

## 8. Legacy không thể bỏ Java serialization: allowlist trong Spring AMQP

Nếu hệ thống cũ đã chứa Java-serialized payload, ưu tiên **migration sang JSON/schema**. Trong giai đoạn chuyển tiếp, Spring AMQP cho phép đặt `allowedListPatterns` trên `SimpleMessageConverter` và `SerializerMessageConverter` để giới hạn các class được phép Java-deserialize.

Ví dụ **chỉ dành cho một legacy consumer đã cô lập**:

```java
package com.example.legacy.config;

import java.util.List;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class LegacyDeserializerConfiguration {

    @Bean("legacyRestrictedConverter")
    SimpleMessageConverter legacyRestrictedConverter() {
        var converter = new SimpleMessageConverter();
        converter.setAllowedListPatterns(List.of(
                "com.example.legacy.dto.ApprovedCommandV1",
                "com.example.legacy.dto.ApprovedResultV1"));
        return converter;
    }
}
```

**Lưu ý quan trọng về allowlist:**

1. Những pattern ở đây là **simple class name patterns của Spring**, không phải regex RabbitMQ topic permissions. Đừng trộn cú pháp.
2. Kiểm tra cả **nested object graph**, collection và những lớp mà legacy DTO cần. Một class bị chặn trong graph có thể làm deserialization thất bại.
3. Tránh pattern `*`, `com.example.*` quá rộng và đặc biệt tránh toàn bộ classpath.
4. **Không** bật `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true` hoặc `spring.amqp.deserialization.trust.all=true` để bỏ qua lỗi.
5. Allowed list giảm bề mặt tấn công nhưng **không bảo đảm class được phép là an toàn**, cũng không thay thế size/depth limits.
6. Nếu converter chỉ dùng trong một listener, tạo factory riêng; đừng đăng ký nó như converter mặc định cho mọi queue.

**Đặt kỳ vọng đúng:** Spring AMQP có danh sách cho phép mặc định rỗng đối với Java-deserialization class checking (một số kiểu đơn giản có xử lý đặc biệt). Việc nhét thêm một package rộng vào allowlist có thể làm chính sách mở rộng hơn dự kiến. Hãy kiểm tra phiên bản Spring AMQP đang chạy và test âm.

### Không dùng allowlist như lý do giữ wire format cũ mãi mãi

Một record DTO thay đổi tên package hoặc class khi deploy có thể làm những message Java serialized **đang nằm trong backlog** không deserialize được. Đó là coupling giữa publisher/consumer và version JDK/classpath. JSON/Protobuf/Avro có schema riêng giúp quản lý tương thích tốt hơn.

Nếu nhận queue hỗn hợp format, đừng để một converter tự chọn theo `contentType` không đáng tin. Cần **router contract rõ ràng**: queue tách riêng, vhost/permissions phù hợp hoặc adapter legacy nhận diện nguồn đã xác thực và kiểm tra format trước parse.

## 9. Java ObjectInputFilter: biện pháp phòng thủ bổ sung, không phải thay thế

JDK cung cấp `java.io.ObjectInputFilter` để kiểm tra **loại class** và **giới hạn graph** (độ sâu, số reference, array length, số byte được xử lý) trong quá trình Java deserialization. Oracle nhấn mạnh nên tránh deserialization untrusted; filter chỉ là lớp giảm rủi ro cho trường hợp không thể loại bỏ cơ chế này ngay.

### Ví dụ dùng filter riêng theo stream

```java
package com.example.legacy;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class RestrictedLegacyDecoder {
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public Object decode(byte[] bytes)
            throws IOException, ClassNotFoundException {
        if (bytes == null || bytes.length == 0
                || bytes.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Invalid body length");
        }

        // Giới hạn graph và cho phép đúng class cần thiết.
        // Danh sách này chỉ là ví dụ; test với object graph thực tế.
        ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
                "maxdepth=12;maxrefs=500;maxbytes=65536;"
                + "maxarray=1024;"
                + "com.example.legacy.dto.ApprovedCommandV1;"
                + "java.base/java.util.ArrayList;!*");

        try (var input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            input.setObjectInputFilter(filter);
            return input.readObject();
        }
    }
}
```

Ví dụ chỉ cho thấy cách gắn filter **trước** `readObject()`; cần review kỹ class graph thực tế, vì một số kiểu Java được dùng gián tiếp có thể bị chặn. **Không** đưa hàm này ra xử lý message không tin cậy như lựa chọn mặc định. Đặc biệt, nếu filter chỉ được áp dụng ở một code path nhưng thư viện khác vẫn tự mở `ObjectInputStream`, ứng dụng vẫn còn bề mặt tấn công.

JVM còn hỗ trợ cấu hình filter toàn cục:

```bash
java '-Djdk.serialFilter=maxdepth=12;maxrefs=500;maxbytes=65536;maxarray=1024;com.example.legacy.dto.*;!*' \
  -jar billing-service.jar
```

Các pattern có cú pháp riêng của JDK `ObjectInputFilter`, **không phải** pattern `allowedListPatterns` của Spring. Tham số `!*` ở cuối có nghĩa từ chối những class không match rule trước đó. Test kỹ các framework components cũng dùng Java serialization để tránh vô tình làm hỏng hệ thống.

### Những giới hạn cần nhớ

- Filter **không làm cho Java serialized input tự trở nên an toàn**; một class được allowlist vẫn có thể chứa logic nguy hiểm hoặc lỗi ứng dụng.
- Filter có thể được gọi trong những bước dựng graph, không phải một bộ semantic validator cho business events.
- Không thể dựa vào filter để bảo vệ parser JSON, XML, YAML hay các thư viện khác không dùng `ObjectInputStream`.
- Các thư viện khác có thể tự deserialize theo cách không đi qua stream/filter bạn cấu hình.
- Nếu có custom filter factory của JVM, cần xác minh cách phối hợp với per-stream filter và các giới hạn đang áp dụng.
- **Ưu tiên tách isolated legacy worker**, quyền broker hẹp, secret tối thiểu và kế hoạch loại bỏ serialization cũ.

## 10. JSON không tự động an toàn: type metadata và parser limits

Chuyển sang JSON làm giảm phụ thuộc vào Java native serialization, nhưng có thể vẫn có lỗ hổng khi ứng dụng:

- Bật polymorphic/default typing rộng cho `Object` hoặc interface chung.
- Dùng class name từ `__TypeId__`, `@class` hoặc trường JSON do bên gửi điều khiển.
- Tin mọi package bằng `trustedPackages("*")` rồi deserialize về loại không rõ.
- Bỏ qua kích thước, cấu trúc lồng sâu, giới hạn số phần tử và số chữ số.
- Cho JSON tự động bind tới entity có trường không được phép cập nhật (mass assignment).
- Dùng library/version có lỗ hổng đã biết và không cập nhật dependencies.

### Chọn parser theo contract thay vì class theo header

```text
KHÔNG:
  read header "__TypeId__" = "some.full.ClassName"
  -> Class.forName(header)
  -> deserialize JSON vào class được chọn từ input

NÊN:
  route/queue = orders.created.v1.q
  eventType = "order.created" (allowlisted)
  schemaVersion = 1
  -> parser đã gắn OrderCreatedV1.class trong code đáng tin
  -> validate fields và invariants
```

Nếu phải cho phép nhiều subtype, khai báo **danh sách subtype cụ thể** trong code/config đã review và kiểm thử từ chối type ngoài danh sách; không dùng package root rộng như `com.*` hay `*`.

### Những kiểm tra đặc biệt cho dữ liệu đầu vào

| Dữ liệu | Kiểm tra | Lý do |
| --- | --- | --- |
| UTF-8 text | Giải mã nghiêm ngặt khi contract yêu cầu | Tránh byte invalid được chuyển âm thầm thành ký tự thay thế |
| Số nguyên, timestamp | Min/max, kiểm tra overflow | Ngăn giá trị bất thường hoặc sai logic |
| String fields | Độ dài, ký tự cho phép, format | Ngăn log spam, sai dữ liệu |
| Arrays/collections | Số phần tử tối đa | Ngăn cấp phát tài nguyên quá lớn |
| Nested JSON | Độ sâu tối đa | Giảm nguy cơ parser/resource exhaustion |
| Event version | Allowlist version, migration rules | Tránh consumer cũ đọc nhầm payload mới |
| Arbitrary extra fields | Chính sách reject/ignore có chủ đích | Tránh tự động nhận dữ liệu ngoài contract |
| PII/secrets | Giới hạn log và retention | Ngăn lộ thông tin qua DLQ, log, dashboard |

Lưu ý converter có thể mặc định **bỏ qua unknown fields** tùy cấu hình Jackson; nếu contract yêu cầu nghiêm ngặt, hãy cấu hình parser/validator phù hợp thay vì chỉ tin giá trị mặc định.

## 11. Xử lý poison message: không requeue vô hạn

Một message không parse được hoặc mang type ID không được phép là **lỗi dữ liệu/contract**, không nhất thiết là lỗi broker tạm thời. Nếu consumer `nack(requeue=true)` liên tục, cùng message sẽ được giao lại ngay và tạo **redelivery loop**.

### Quy trình minh họa

```mermaid
flowchart TD
    R["RabbitMQ delivery"] --> C{"Content type / size<br/>và schema hợp lệ?"}
    C -->|"Không"| REJ["Reject, requeue=false"]
    REJ --> DLX{{"Dead Letter Exchange"}}
    DLX --> DLQ[("Quarantine/DLQ<br/>truy cập hạn chế")]
    C -->|"Có"| B["Business processing"]
    B -->|"Thành công"| ACK["basic.ack"]
    B -->|"Lỗi tạm thời"| RET["Retry có giới hạn/backoff<br/>hoặc DLQ theo policy"]
    RET --> DLX
```

Với listener Spring container-managed `AcknowledgeMode.AUTO`, lỗi conversion có thể xảy ra **trước lúc gọi phương thức `@RabbitListener`**. Cần kiểm tra error handler/retry advice và cấu hình dead-letter đúng cách. Với manual ack, code phải chịu trách nhiệm xác nhận đúng delivery tag/channel; không gọi ACK trong `finally`.

### DLQ/quarantine không tự động an toàn

- Phải provision DLX, DLQ và binding; thiếu tuyến đích có thể làm message mất.
- Hạn chế quyền đọc DLQ: nó có thể chứa dữ liệu nhạy cảm hoặc payload độc hại.
- Không đưa raw serialized bytes trực tiếp vào công cụ điều tra tự động có Java deserializer.
- Chỉ hiển thị metadata đã được escape/sanitized; giới hạn log body và header.
- Nếu vận hành muốn replay, chỉ replay **sau khi đã sửa nguyên nhân**, kiểm tra source/schema, giới hạn batch và duy trì event ID.
- Có cơ chế giữ mẫu bằng cách ly riêng (quarantine) và giới hạn retention/disk, không dùng DLQ để tích lũy vô hạn.

**Quan sát lỗi phải rõ loại:** `invalid_content_type`, `payload_too_large`, `unsupported_schema`, `untrusted_type_id`, `parser_exception`, `business_retryable`. Không dùng label chứa `eventId` hoặc raw payload trong metrics vì cardinality/lộ dữ liệu.

## 12. Bảo vệ đường vào RabbitMQ bằng least privilege

An toàn deserialization là **một lớp**. Nếu producer không đáng tin có thể tùy ý publish vào mọi exchange, hệ thống vẫn bị đưa payload xấu tới nhiều consumer.

| Lớp | Việc nên làm | Giới hạn |
| --- | --- | --- |
| TLS/mTLS | Mã hóa kênh, xác thực endpoint/cert | Không thay thế validation dữ liệu |
| Vhost isolation | Tách domain/tenant có độ tin cậy khác nhau | Không tự kiểm tra body |
| Resource permissions | Hạn chế `configure/write/read` trên exchange/queue | Không hiểu schema |
| Topic permissions | Giới hạn routing/binding keys trên **topic exchange** | Không lọc từng message đã nằm trong queue |
| Queue owner | Producer không khai báo/xóa queue consumer | Không bảo vệ consumer trước payload producer hợp lệ bị lỗi |
| Typed DTO + allowlist | Giới hạn kiểu dữ liệu được dựng | Chưa giải quyết mọi business validation |
| Inbox/idempotency | Bảo vệ side effect khi redelivery/retry | Không ngăn parser chạy với payload xấu |
| DLQ/retry/backoff | Cách ly poison message | Cần runbook, permissions và retention |

**Tránh dùng admin credential trong runtime producer/consumer.** Chia account theo dịch vụ, chỉ cấp quyền publish/consume/bind cần thiết, quay vòng secrets và dùng broker/queue names ổn định đã được review.

Trong một hệ thống đa tenant, hạn chế `routingKey` bằng topic permissions và kiểm tra event type/version trong body. Nhưng **consumer có quyền đọc queue vẫn có thể đọc mọi message đã được route vào queue đó**, kể cả do binding rộng được tạo bởi account khác.

## 13. Kiểm thử bảo mật ở Java và Spring Boot

Kiểm thử với RabbitMQ Testcontainers hoặc broker lab phải có cả dữ liệu hợp lệ và payload bị từ chối. **Không cần tạo gadget chain hay chạy mã độc** để chứng minh rào chắn; chỉ cần gửi class/type không nằm trong allowlist và kiểm tra consumer từ chối đúng cách.

### Ma trận kiểm thử

| Test input | Kết quả mong muốn | Bằng chứng |
| --- | --- | --- |
| JSON `OrderCreatedV1` hợp lệ | Parse đúng, xử lý một lần, ACK | Event ID trong inbox/DB |
| Body trống | Reject/quarantine | Không gọi business service |
| Body vượt 64 KiB | Reject trước JSON parsing | Metric `payload_too_large` |
| `contentType=application/x-java-serialized-object` | Không deserialize trong JSON-only pipeline | DLQ/quarantine, không vào service |
| `__TypeId__` từ package lạ | Từ chối nếu type header được sử dụng; không dựng class lạ | Conversion/error handler hoạt động |
| `schemaVersion` chưa hỗ trợ | Reject hoặc chuyển compatibility handler có chủ đích | Không xử lý sai version |
| JSON lỗi cú pháp | Reject/quarantine, không requeue nóng | Queue không bị poison loop |
| JSON lồng sâu/mảng quá lớn | Parser/validation báo lỗi có kiểm soát | Không vượt resource limit |
| `eventId` trùng sau redelivery | Chỉ một side effect | Unique constraint / inbox |
| Retry với cùng eventId nhưng payload khác | Conflict/alert, không ghi đè dữ liệu cũ | Fingerprint hoặc business validation |
| DLQ chứa payload không đáng tin | Tool điều tra **không** Java-deserialize tự động | Runbook và quyền DLQ |

### Ví dụ JUnit cho giới hạn body và content type

```java
package com.example.orders.consumer;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EnvelopeGuardTest {
    private static final int MAX_BYTES = 64 * 1024;

    static boolean isAccepted(
            byte[] body, String contentType) {
        return body != null
                && body.length > 0
                && body.length <= MAX_BYTES
                && "application/json".equals(contentType);
    }

    @Test
    void acceptsSmallJsonButRejectsJavaSerializationContentType() {
        byte[] json = "{}".getBytes(
                java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(isAccepted(json, "application/json"));
        assertFalse(isAccepted(
                json, "application/x-java-serialized-object"));
        assertFalse(isAccepted(
                new byte[MAX_BYTES + 1], "application/json"));
    }
}
```

Test này chỉ kiểm tra **envelope guard**; nó chưa chứng minh parser sẽ reject JSON không hợp lệ hoặc class ngoài allowlist. Cần thêm test converter/handler riêng, rồi integration test broker thật với một queue test để xác minh DLX và absence of infinite redelivery.

### Kiểm thử Java deserialization legacy

Không dùng payload khai thác. Có thể tạo một DTO thử nghiệm triển khai `Serializable` **không nằm trong allowlist**, serialize bằng `ObjectOutputStream` trong JUnit, rồi kiểm tra converter **từ chối** trước khi xử lý business. Các assertions cần theo behavior của phiên bản thư viện (`SecurityException` hoặc exception được bọc bởi converter); không cho phép test “sửa” bằng trust-all.

Đối với `ObjectInputFilter`, thử tối thiểu:

1. Một object graph hợp lệ trong danh sách cho phép.
2. Một class không được phép.
3. Array dài hơn `maxarray`.
4. Graph sâu hơn `maxdepth`.
5. Body dài hơn `MAX_MESSAGE_BYTES` trước khi mở `ObjectInputStream`.

Test trên môi trường tách biệt, không publish dữ liệu thử nghiệm vào shared production queue.

## 14. Kế hoạch migration khỏi Java serialized messages

Một hệ thống legacy có thể có backlog gồm Java serialized objects. Nếu đổi converter sang JSON và deploy trực tiếp, những message cũ còn trong queue sẽ không được hiểu; bật trust-all để xử lý tồn đọng lại tạo rủi ro mới.

### Chiến lược chuyển đổi có kiểm soát

1. **Khảo sát** những producer/consumer/queue còn sử dụng `application/x-java-serialized-object`, các class Java và chiều dài retention.
2. **Xác định contract mới** `eventType`, `schemaVersion`, DTO, JSON/Protobuf/Avro và quy tắc tương thích.
3. **Chặn phát sinh mới**: producer mới chỉ phát format an toàn; lưu event ID cố định và publisher confirm.
4. **Tách queue hoặc route theo version** nếu cần xử lý song song. Không để converter tự chọn class tùy ý từ header.
5. **Cô lập legacy consumer** trong worker/service riêng với account RabbitMQ hẹp, allowlist + ObjectInputFilter + resource limits.
6. **Drain/backfill backlog** với bounded batches, ghi trạng thái thành công; không ACK message cũ trước khi chuyển đổi được persist hoặc xử lý xong.
7. **Phục hồi từ outbox/source of truth** nếu cần bảo đảm các event đã commit có thể phát lại.
8. **Theo dõi** số message legacy còn lại, conversion failures, DLQ, tỷ lệ retry, thời gian xử lý và memory.
9. **Tắt hoàn toàn nhánh Java deserialization** sau khi không còn publisher và backlog legacy; xóa cấu hình/permissions không cần thiết.
10. **Kiểm thử negative cases và review bảo mật** sau migration, đặc biệt input type header và trust-all flags.

```mermaid
flowchart LR
    O["Legacy Java serialized queue"] --> L["Isolated legacy adapter<br/>allowlist + JDK filter"]
    L -->|"Validated business event"| N["Safe JSON exchange / queue"]
    N --> C["New consumer<br/>typed DTO"]
    P["New publishers"] -->|"application/json"| N
    L -. "Drain + disable" .-> END["Remove legacy deserializer"]
```

**Đừng gộp migration format và thay đổi toàn bộ nghiệp vụ trong một lần** nếu có thể tránh. Tách phạm vi thay đổi giúp tìm lỗi dễ hơn và giảm nguy cơ mất message; vẫn cần kiểm tra race và duplicate khi adapter và consumer chạy song song.

## 15. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Converter cố dựng object không mong đợi | Nhận `application/x-java-serialized-object` hoặc tin class từ headers | Chặn format này, dùng DTO typed JSON; allowlist nếu buộc legacy |
| `SecurityException: unauthorized class` từ legacy consumer | Class không nằm trong allowlist | Kiểm tra contract, chỉ thêm class đã review; **không bật trust-all** |
| JSON converter deserialize ra type lạ | Type metadata header được tin quá rộng | Trusted packages cụ thể, listener typed, alias allowlist |
| Message parse lỗi lặp vô hạn | Container requeue mọi exception | Reject không requeue cho invalid payload, DLQ/quarantine |
| Listener `try/catch` không bắt được lỗi converter | Exception xảy ra trước method invocation | Container error handler hoặc raw Message handler |
| JVM tốn RAM với JSON lớn | Thiếu body/parser constraints | Giới hạn bytes/depth/collections và prefetch |
| Có JSON đúng syntax nhưng hóa đơn sai | Thiếu schema/business validation | Validate eventType/version/orderId và invariants |
| DLQ bị tràn hoặc lộ dữ liệu | Cho phép xem body rộng, retention không giới hạn | Quyền DLQ hẹp, alert, retention, sanitize log |
| Cùng event tạo hai hóa đơn | Consumer redelivery sau DB commit | Inbox/unique constraint và ACK sau commit |
| Deploy version mới không đọc được backlog | DTO Java serialized phụ thuộc classpath cũ | Adapter legacy có kiểm soát, migration contract |
| Team “fix” lỗi bằng `trustedPackages("*")` | Mở trust vô điều kiện | Chỉ trust package/subtype được review, test header giả |
| Broker đã xác thực publisher nhưng body độc hại vẫn tới consumer | Authn/authz không kiểm tra schema | Defense in depth: broker ACL + parser/DTO validation |

## 16. Checklist triển khai production

- [ ] Không deserialize Java objects từ byte của publisher không đáng tin.
- [ ] Không bật `SPRING_AMQP_DESERIALIZATION_TRUST_ALL` hoặc cấu hình trust-all tương đương.
- [ ] Chọn wire format an toàn hơn với schema và `eventType/schemaVersion` do contract định nghĩa.
- [ ] Listener dùng DTO concrete hoặc raw `Message` để kiểm tra trước parse; không deserialize `Object` tự do.
- [ ] Cấu hình trusted packages/class aliases thật hẹp nếu dùng Jackson type mapping.
- [ ] Không dùng type name từ `__TypeId__` hoặc JSON để gọi `Class.forName`/instantiate tùy ý.
- [ ] Kiểm soát actual body bytes, parser nesting, string/number/array constraints.
- [ ] Validate các field và business invariants trước khi ghi DB hoặc gọi dịch vụ ngoài.
- [ ] Legacy `SimpleMessageConverter`/`SerializerMessageConverter` có allowed-list; `ObjectInputFilter` nếu cần.
- [ ] Phân loại lỗi dữ liệu không retry với lỗi tạm thời; có DLQ/quarantine và rate limit.
- [ ] Không để công cụ reprocess/DLQ viewer tự deserialize payload độc hại.
- [ ] Account RabbitMQ tách theo dịch vụ/vhost, quyền exchange/queue/routing key tối thiểu, TLS và secrets.
- [ ] Kiểm thử input hợp lệ, type header giả, content type giả, size limit, JSON sâu, schema không hỗ trợ.
- [ ] Có idempotency với event ID bền vững và ACK sau khi hoàn tất side effect.
- [ ] Có kế hoạch drain/migration để loại bỏ Java serialized wire format cũ.

## Câu hỏi tự kiểm tra

1. Vì sao `ObjectInputStream.readObject()` nguy hiểm nếu bytes đến từ nguồn không đáng tin? Cast sau `readObject()` có giúp ngăn dựng class lạ không?
2. `SimpleMessageConverter` sẽ làm gì khi nhận message với `contentType=application/x-java-serialized-object`?
3. Vì sao TLS và RabbitMQ resource permissions không thay thế validation payload?
4. Cần phân biệt `eventType` của contract và `__TypeId__` của Spring converter thế nào?
5. Vì sao không dùng `trustedPackages("*")` hoặc `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true`?
6. Spring AMQP 3.x và 4.x khác nhau thế nào về Jackson JSON converter?
7. Listener nhận `OrderCreatedV1` concrete đem lại lợi ích gì so với listener nhận `Object`?
8. Nếu JSON converter thất bại **trước khi gọi method `@RabbitListener`**, `try/catch` bên trong method có bắt được không?
9. Trong trường hợp legacy, `allowedListPatterns` và JDK `ObjectInputFilter` khác nhau về chức năng và phạm vi như thế nào?
10. Vì sao `ObjectInputFilter` cũng không phải biện pháp bảo vệ tuyệt đối?
11. Khi một message có content type giả hoặc JSON lồng sâu, nên phân loại lỗi và ACK/NACK ra sao để tránh poison loop?
12. Vì sao việc có message `eventId` trùng sau redelivery không được dẫn tới side effect lần thứ hai?
13. Khi đổi wire format từ Java serialized sang JSON, phải xử lý backlog cũ và quyền legacy worker như thế nào?
14. Tại sao JSON không tự an toàn nếu ứng dụng bật polymorphic typing trên `Object` và tin subtype từ input?

## Tài liệu tham khảo

- [Spring AMQP — Message Converters và Java Deserialization](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP — Receiving Messages với @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Exception Handling và Message Rejection](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP 4.x — JacksonJsonMessageConverter Java API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/converter/JacksonJsonMessageConverter.html)
- [Oracle Java — ObjectInputFilter API và Serial Filters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Oracle Java — Serialization Filtering](https://docs.oracle.com/en/java/javase/25/core/serialization-filtering1.html)
- [OWASP — Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Publisher Confirms và Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
