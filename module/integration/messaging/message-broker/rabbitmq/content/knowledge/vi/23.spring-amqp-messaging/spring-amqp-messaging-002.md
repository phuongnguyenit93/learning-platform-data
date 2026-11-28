# convertAndSend khác send về chuyển đổi dữ liệu

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt `RabbitTemplate.send(...)` và `RabbitTemplate.convertAndSend(...)` dựa trên **đối tượng đầu vào**, **bước chuyển đổi payload** và **trách nhiệm thiết lập metadata**.
2. Hiểu vai trò `org.springframework.amqp.support.converter.MessageConverter` cùng `MessageProperties` trong việc biến Java object thành message AMQP và chuyển ngược khi nhận.
3. Dùng `SimpleMessageConverter` mặc định cho `String`/`byte[]`, và cấu hình JSON converter cho sự kiện nghiệp vụ.
4. Viết hai cách gửi **cùng một sự kiện OrderCreated**: `send` với JSON bytes đã chuẩn bị và `convertAndSend` với một Java record.
5. Chọn cách gửi phù hợp với hợp đồng dữ liệu, xử lý lỗi chuyển đổi, kiểm tra content type, encoding, headers và publisher confirms.

Trong chương **Gửi nhận với Spring AMQP** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, chúng ta sử dụng Spring Boot để xây dựng messaging bất đồng bộ trên RabbitMQ: publisher gửi tới exchange, broker dùng routing key/binding để chuyển vào queue và consumer xử lý theo cơ chế acknowledgement. Câu hỏi của bài này nằm ngay **trước bước publish**: Spring sẽ lấy bytes để gửi đi từ đâu, và ai quyết định định dạng dữ liệu?

## 1. Khác nhau cốt lõi

`RabbitTemplate` hỗ trợ cả hai API:

~~~java
// 1. Bạn đã chuẩn bị một AMQP Message (body là byte[]).
rabbitTemplate.send(exchange, routingKey, amqpMessage);

// 2. Bạn có một Java object; Spring chuyển nó thành AMQP Message.
rabbitTemplate.convertAndSend(exchange, routingKey, javaObject);
~~~

Trong cả hai trường hợp, đầu ra đi qua cùng đường publish AMQP 0-9-1 của `RabbitTemplate` để gửi tới RabbitMQ. Khác biệt nằm ở bước **tạo Spring AMQP Message**.

~~~mermaid
flowchart TD
    A["Java object<br/>OrderCreated"] --> B["convertAndSend"]
    B --> C["MessageConverter.toMessage(object, props)"]
    C --> D["Spring AMQP Message<br/>byte[] body + MessageProperties"]
    E["Application tự tạo<br/>Message(byte[], props)"] --> F["send"]
    F --> D
    D --> G["RabbitTemplate publish pipeline"]
    G --> H["RabbitMQ exchange"]
    H --> I["Binding / routing key"]
    I --> J[("Queue")]
~~~

| Tiêu chí | `send(...)` | `convertAndSend(...)` |
| --- | --- | --- |
| Đầu vào | `org.springframework.amqp.core.Message` | `Object`: có thể là `String`, `byte[]`, POJO/record... |
| Ai tạo `byte[] body`? | Ứng dụng hoặc thư viện serializer do ứng dụng gọi trước | `MessageConverter.toMessage(...)` do `RabbitTemplate` sử dụng |
| Ai gán `contentType`/`contentEncoding`? | Người tạo `MessageProperties` | Converter thiết lập theo định dạng, có thể chỉnh thêm bằng `MessagePostProcessor` |
| Có gọi converter trước khi publish? | **Không**, vì đã nhận `Message` | **Có** |
| Cần tự serialize JSON? | Có, nếu muốn gửi JSON bytes | Không, nếu đã cấu hình JSON converter phù hợp |
| Có dùng chung exchange và routing key? | Có | Có |
| Có hỗ trợ publisher confirms/mandatory returns? | Có, nếu cấu hình | Có, nếu cấu hình |
| Điểm mạnh | Kiểm soát chính xác body bytes và metadata | Code nghiệp vụ ngắn, nhất quán định dạng qua converter |

**Hai lưu ý:**

- Gọi `send` **không loại bỏ** mọi bước xử lý message. Các `beforePublishPostProcessors` do `RabbitTemplate` cấu hình vẫn có thể áp dụng trong pipeline publish chung. Điều `send` bỏ qua là bước `MessageConverter.toMessage(...)`.
- Chọn `convertAndSend` **không tự làm payload thành JSON**. Định dạng phụ thuộc converter đang cấu hình; converter mặc định của `RabbitTemplate` là `SimpleMessageConverter`.

## 2. Spring AMQP Message gồm những gì?

Đừng nhầm `org.springframework.amqp.core.Message` với POJO nghiệp vụ hoặc `org.springframework.messaging.Message<?>`. Spring AMQP message chứa:

~~~text
org.springframework.amqp.core.Message
├── byte[] body
└── MessageProperties
    ├── contentType       (text/plain, application/json, ...)
    ├── contentEncoding   (UTF-8, ...)
    ├── messageId
    ├── correlationId
    ├── deliveryMode      (PERSISTENT / NON_PERSISTENT)
    ├── headers           (schemaVersion, eventType, ...)
    └── các thuộc tính AMQP khác
~~~

RabbitMQ **không biết** Java record `OrderCreated` là gì. Broker nhận body bytes và metadata, sau đó định tuyến theo **exchange + routing key + binding**. Việc giải mã bytes thành `OrderCreated` xảy ra ở **consumer** với converter tương ứng.

Với `send`, bạn có thể viết:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

byte[] body = "{\"orderId\":\"ORD-42\"}"
    .getBytes(StandardCharsets.UTF_8);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding(StandardCharsets.UTF_8.name());
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
props.setMessageId("evt-42");
props.setHeader("schemaVersion", 1);

Message message = new Message(body, props);
rabbitTemplate.send("shop.orders.x", "order.created", message);
~~~

Nếu đặt `contentType=application/json` nhưng body lại là Java serialized bytes hoặc chuỗi không đúng JSON, broker vẫn có thể lưu message; consumer JSON converter mới phát hiện lỗi giải mã. **Metadata phải phản ánh nội dung thực**.

## 3. Converter mặc định: SimpleMessageConverter

`RabbitTemplate` mặc định sử dụng `SimpleMessageConverter` nếu không cấu hình converter khác. Nó hỗ trợ ba nhóm dữ liệu chính:

| Giá trị truyền cho `convertAndSend` | Hành vi thường gặp của `SimpleMessageConverter` | Điều cần chú ý |
| --- | --- | --- |
| `String` | Encode ký tự thành bytes và gắn text content type | Consumer cần charset tương thích; mặc định thường dùng UTF-8. |
| `byte[]` | Dùng bytes làm body, gắn loại nội dung binary | Không tự hiểu bytes là JSON hay XML. |
| `Serializable` | Có thể dùng **Java native serialization** | Gắn chặt Java producer/consumer; không phù hợp hợp đồng đa ngôn ngữ, tiềm ẩn rủi ro deserialization. |
| POJO không thuộc nhóm được hỗ trợ | Không có chuyển đổi nghiệp vụ phù hợp | Không dựa vào hành vi fallback; định nghĩa converter đúng và kiểm tra đầu ra. |

Ví dụ:

~~~java
// Với SimpleMessageConverter mặc định:
rabbitTemplate.convertAndSend(
    "shop.orders.x", "order.created", "ORD-42"
);
// Thông điệp mang body dạng chuỗi UTF-8.

// Không đồng nghĩa tạo JSON từ POJO:
rabbitTemplate.convertAndSend(
    "shop.orders.x", "order.created", new OrderCreated("evt-1", "ORD-42", "CREATED")
);
// Muốn hợp đồng JSON rõ ràng, hãy cấu hình JSON MessageConverter.
~~~

Ở ví dụ `OrderCreated` là record không khai báo `implements Serializable`. Đừng mặc định `SimpleMessageConverter` sẽ serialize record này thành JSON. Với các đối tượng `Serializable`, sử dụng Java serialization cũng không phải lựa chọn tốt cho hệ thống trao đổi dữ liệu lâu dài. Trong tích hợp giữa nhiều service, **JSON, Avro hoặc Protobuf có schema** thường dễ bảo trì hơn.

### Chiều nhận cũng dùng converter

`RabbitTemplate` có cặp API:

~~~java
Message raw = rabbitTemplate.receive("shop.orders.q");
Object converted = rabbitTemplate.receiveAndConvert("shop.orders.q");
~~~

- `receive(...)` trả về `Message` (body bytes và metadata) hoặc `null` nếu không có message theo timeout cấu hình.
- `receiveAndConvert(...)` gọi `MessageConverter.fromMessage(...)` trước khi trả về object. Kiểu Java nhận được phụ thuộc converter, content type và thông tin kiểu; **không** bảo đảm luôn là `OrderCreated` nếu chưa cấu hình converter/type mapping phù hợp.
- `@RabbitListener` cũng sử dụng cơ chế conversion khi ánh xạ message đến tham số method. Framework có thêm bước chuyển đổi tham số method riêng; vì vậy lỗi bind listener đôi khi xuất phát từ converter của listener container chứ không phải từ publisher.

**Lưu ý khi thực hành:** hai lệnh `receive` bên trên, nếu chạy liên tiếp trên cùng một queue, là **hai lần lấy message khác nhau**. Chúng không cùng đọc lại một message đã bị lấy khỏi queue.

## 4. Ví dụ Spring Boot: hai cách gửi cùng một sự kiện

Phần này dùng **Spring Boot 3.x / Spring AMQP 3.x** và `Jackson2JsonMessageConverter`. Với Spring AMQP 4.x, converter JSON dùng Jackson 3 và tên mới là `JacksonJsonMessageConverter`; không copy nguyên import giữa hai dòng phiên bản.

Giả sử có sự kiện:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "status": "CREATED"
}
~~~

Ứng dụng khai báo một direct exchange và một queue để quan sát cả hai cách gửi. Chạy RabbitMQ trên `localhost:5672` với vhost test; dùng tài khoản `guest/guest` chỉ cho bài lab local.

### 4.1. Dependencies

Trong một dự án Spring Boot 3.x có quản lý phiên bản dependency bằng BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
~~~

File `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
~~~

Với production, truyền credentials qua secrets/environment và cấp quyền `configure/read/write` phù hợp trên vhost.

### 4.2. Record nghiệp vụ

File `src/main/java/com/example/rabbitlab/OrderCreated.java`:

~~~java
package com.example.rabbitlab;

public record OrderCreated(
    String eventId,
    String orderId,
    String status
) {}
~~~

Đây là dữ liệu Java có type. Khi lên AMQP, nó vẫn phải trở thành `byte[]`. Tránh dùng một class Java nội bộ làm “schema mạng” duy nhất khi các ứng dụng ở khác phiên bản; nên định nghĩa tên sự kiện và phiên bản schema trong hợp đồng tích hợp.

### 4.3. Khai báo topology và JSON converter

File `src/main/java/com/example/rabbitlab/MessagingConfig.java`:

~~~java
package com.example.rabbitlab;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingConfig {
    public static final String EXCHANGE = "shop.lab.orders.x";
    public static final String QUEUE = "shop.lab.orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    Declarables orderTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        Binding binding = BindingBuilder
            .bind(queue).to(exchange).with(ROUTING_KEY);
        return new Declarables(exchange, queue, binding);
    }

    @Bean
    MessageConverter jsonConverter(ObjectMapper objectMapper) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            MessageConverter jsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(jsonConverter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            MessageConverter jsonConverter) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonConverter);
        return factory;
    }
}
~~~

Ở đây `Jackson2JsonMessageConverter` được dùng rõ ràng cho cả **publisher** và **listener container**. Khi chuyển đổi đi, converter tạo JSON bytes và metadata tương ứng, có thể bổ sung type headers. Khi nhận, converter dùng content type và thông tin kiểu của listener để ánh xạ dữ liệu thành `OrderCreated`.

Ví dụ sử dụng `ObjectMapper` bean do Spring Boot/Jackson auto-configuration tạo khi Jackson 2 có trong classpath. Nếu project đã có cấu hình JSON riêng (modules, naming strategy, custom serializers), dùng chung cấu hình đó để tránh publisher và consumer giải mã khác nhau.

### 4.4. Publisher: cả send và convertAndSend

File `src/main/java/com/example/rabbitlab/OrderPublisher.java`:

~~~java
package com.example.rabbitlab;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    // Cách A: chuẩn bị Message thủ công, rồi gọi send().
    public void publishWithSend(OrderCreated event)
            throws JsonProcessingException {
        byte[] jsonBody = objectMapper.writeValueAsBytes(event);

        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(event.eventId());
        props.setHeader("schemaVersion", 1);
        props.setHeader("eventType", "OrderCreated");

        Message message = new Message(jsonBody, props);
        rabbitTemplate.send(
            MessagingConfig.EXCHANGE,
            MessagingConfig.ROUTING_KEY,
            message
        );
    }

    // Cách B: đưa Java object, converter lo serialization.
    public void publishWithConvertAndSend(OrderCreated event) {
        rabbitTemplate.convertAndSend(
            MessagingConfig.EXCHANGE,
            MessagingConfig.ROUTING_KEY,
            event,
            message -> {
                // MessagePostProcessor chạy SAU khi object được convert.
                MessageProperties props = message.getMessageProperties();
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setMessageId(event.eventId());
                props.setHeader("schemaVersion", 1);
                props.setHeader("eventType", "OrderCreated");
                return message;
            }
        );
    }
}
~~~

**Hai phương thức đều gửi JSON** vì `send()` tự serialize bằng Jackson `ObjectMapper`, còn `convertAndSend()` đi qua `Jackson2JsonMessageConverter`. Kết quả **tương đương về dữ liệu nghiệp vụ** nhưng không nhất thiết giống hệt từng byte/header: JSON converter có thể thêm type headers như `__TypeId__`, trong khi `Message` tạo thủ công không có các headers đó.

Hai phương thức sẽ gửi **hai message độc lập** nếu bạn gọi cả hai; Spring không tự “gộp trùng” message chỉ vì `eventId` giống nhau.

### 4.5. Consumer: đọc hai message bằng một kiểu Java

File `src/main/java/com/example/rabbitlab/OrderListener.java`:

~~~java
package com.example.rabbitlab;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @RabbitListener(queues = MessagingConfig.QUEUE)
    public void onOrderCreated(OrderCreated event, Message rawMessage) {
        System.out.printf(
            "eventId=%s orderId=%s contentType=%s%n",
            event.eventId(),
            event.orderId(),
            rawMessage.getMessageProperties().getContentType()
        );
        // Khi phương thức trả về bình thường, container AUTO ACK.
    }
}
~~~

Tham số `OrderCreated` được convert từ body theo converter ở listener factory; tham số `Message` giữ bản gốc để quan sát metadata. Với `@RabbitListener` ở **mức method**, Spring có thể suy luận kiểu đích `OrderCreated` ngay cả khi message do `send` tạo không có type headers. Nếu sử dụng class-level multi-method listener, interface/abstract type hoặc ứng dụng ngoài Spring, cần quản lý type metadata/schema rõ ràng hơn.

### 4.6. Chạy demo

File `src/main/java/com/example/rabbitlab/RabbitLabApplication.java`:

~~~java
package com.example.rabbitlab;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RabbitLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitLabApplication.class, args);
    }

    @Bean
    CommandLineRunner demo(OrderPublisher publisher) {
        return args -> {
            publisher.publishWithSend(
                new OrderCreated("evt-send-1", "ORD-1001", "CREATED")
            );
            publisher.publishWithConvertAndSend(
                new OrderCreated("evt-convert-1", "ORD-1002", "CREATED")
            );
        };
    }
}
~~~

Sau khi ứng dụng tạo connection, `RabbitAdmin` sẽ khai báo exchange, queue và binding từ `Declarables`. Console listener dự kiến nhận được hai sự kiện:

~~~text
eventId=evt-send-1 orderId=ORD-1001 contentType=application/json
eventId=evt-convert-1 orderId=ORD-1002 contentType=application/json
~~~

Thứ tự log có thể phụ thuộc scheduling của container. Khi chạy lại với cùng `eventId`, message mới **vẫn được publish**; xử lý trùng phải được thiết kế ở tầng nghiệp vụ. Nếu broker, binding hoặc listener chưa sẵn sàng, xử lý lỗi dựa trên tình trạng thực tế thay vì coi ví dụ là phép kiểm tra tính sẵn sàng đầy đủ.

## 5. Vai trò MessageConverter và MessagePostProcessor

### 5.1. MessageConverter hoạt động hai chiều

Interface chính:

~~~java
public interface MessageConverter {
    Message toMessage(Object object, MessageProperties props)
        throws MessageConversionException;

    Object fromMessage(Message message)
        throws MessageConversionException;
}
~~~

Các tên trên biểu diễn API Spring AMQP (bỏ qua package/import và các overload hỗ trợ trong bản cụ thể). `toMessage` dùng khi gọi `convertAndSend`; `fromMessage` dùng khi gọi `receiveAndConvert` hoặc khi listener container giải mã.

Ví dụ một sự kiện:

~~~text
Java record OrderCreated
    -- toMessage(Jackson2JsonMessageConverter) -->
AMQP Message(body = UTF-8 JSON, contentType = application/json)
    -- RabbitMQ routes via exchange/binding -->
AMQP Message(byte[] body + properties)
    -- fromMessage(Jackson2JsonMessageConverter) -->
OrderCreated (hoặc kiểu đích được cấu hình)
~~~

Nếu bên gửi dùng JSON converter còn bên nhận dùng `SimpleMessageConverter`, consumer có thể nhận `byte[]` thay vì object. Để tránh lỗi này, thống nhất **wire format** (`application/json`), schema/version và converter hoặc parser tương ứng ở consumer.

### 5.2. MessagePostProcessor chỉnh message sau chuyển đổi

`convertAndSend(..., MessagePostProcessor)` gọi post-processor **sau `toMessage`, trước khi gửi**. Vì vậy nó phù hợp để bổ sung metadata không nằm trong payload:

~~~java
rabbitTemplate.convertAndSend(
    "shop.orders.x",
    "order.created",
    event,
    message -> {
        message.getMessageProperties().setMessageId(event.eventId());
        message.getMessageProperties().setHeader("traceId", traceId);
        message.getMessageProperties().setHeader("schemaVersion", 1);
        return message;
    }
);
~~~

`MessagePostProcessor` có thể sửa `body` hoặc `contentType`, nhưng nếu làm vậy phải giữ metadata phù hợp với dữ liệu. Không nên tự biến body JSON thành một định dạng khác và vẫn để `contentType=application/json`.

`RabbitTemplate.setBeforePublishPostProcessors(...)` là cơ chế xử lý chung trước publish, có thể tác động cả `send` lẫn `convertAndSend`; thích hợp cho logging, nén hoặc xử lý chung khi đã thiết kế đúng hợp đồng với consumer.

### 5.3. Khi nào cần truyền trực tiếp Message?

Chọn `send` khi bạn **đã có wire bytes chính xác** hoặc một serializer riêng, chẳng hạn:

- Payload Avro/Protobuf đã encode ở tầng domain integration, kèm schema ID/content type theo hợp đồng.
- Tài liệu nhị phân (PDF, ảnh) không cần biến thành POJO.
- Message chuyển tiếp từ hệ thống khác và cần giữ phần lớn raw body/properties, sau khi kiểm tra an toàn và cập nhật metadata cần thiết.
- Integration test muốn kiểm soát chính xác bytes và header để thử xử lý lỗi converter.

Chọn `convertAndSend` khi logic ứng dụng có `OrderCreated`/`InvoicePaid` dưới dạng Java object và đã chuẩn hóa converter phù hợp. Cách này thường giúp code producer đơn giản, tránh mỗi service tự viết logic JSON khác nhau.

## 6. Các nhầm lẫn phổ biến

| Nhận định sai | Điều đúng |
| --- | --- |
| “`convertAndSend` luôn gửi JSON.” | Converter quyết định; mặc định là `SimpleMessageConverter`, cần cấu hình JSON converter. |
| “`send` gửi thẳng Java object xuống RabbitMQ.” | `send` nhận Spring AMQP `Message` chứa `byte[]`, không nhận tùy ý domain POJO. |
| “Chỉ cần đặt `contentType=application/json` là body thành JSON.” | `contentType` là metadata; bytes phải do serializer phù hợp tạo ra. |
| “`convertAndSend` tự convert message khi consumer nhận.” | Chiều gửi dùng `toMessage`; consumer phải có `fromMessage` hoặc parser phù hợp. |
| “Đổi `send` thành `convertAndSend` sẽ sửa lỗi NO_ROUTE.” | Lỗi NO_ROUTE là vấn đề exchange, routing key và binding; converter không tạo queue/binding. |
| “`send` bỏ qua mọi post-processor.” | Nó bỏ qua bước object-to-message converter, nhưng vẫn đi qua publish pipeline được cấu hình. |
| “`convertAndSend` trả về nghĩa là consumer đã xử lý.” | Method hoàn tất lời gọi gửi; broker confirms, mandatory return và consumer ack là cơ chế riêng. |
| “Producer và consumer Java chia sẻ class là đủ để tương thích.” | Cần thống nhất wire format, content type, encoding, schema và tiến hóa dữ liệu. |

### MessageProperties không phải header nghiệp vụ

Metadata có hai lớp:

- **AMQP properties chuyên dụng:** `contentType`, `contentEncoding`, `messageId`, `correlationId`, `deliveryMode`, `expiration`...
- **Application headers:** `schemaVersion`, `eventType`, `tenantId`, `traceId`... do ứng dụng định nghĩa.

Không lạm dụng application headers để chứa dữ liệu nghiệp vụ lớn hoặc bí mật. Cũng không dùng `messageId` làm bảo đảm chống duplicate ở broker: đó chỉ là một thuộc tính; tính idempotent thường phải thực hiện tại consumer hoặc hệ thống nghiệp vụ.

## 7. Ảnh hưởng tới độ tin cậy: routing, confirms và acknowledge

Việc Spring chuyển object thành JSON **không thay đổi bảo đảm giao nhận** của RabbitMQ. Dù gọi `send` hay `convertAndSend`, bạn vẫn phải thiết kế riêng:

1. **Exchange/binding:** destination tồn tại và routing key khớp.
2. **Mandatory returns:** phát hiện message không được route tới queue nào (nếu đặt mandatory và xử lý callback).
3. **Publisher confirms:** biết broker xác nhận hay từ chối lần publish; timeout/mất connection vẫn có thể để trạng thái không xác định.
4. **Consumer acknowledgement:** báo cho broker biết consumer xử lý delivery; không liên quan đến cách producer serialize.
5. **Retry/DLX/idempotency:** phản ứng với lỗi xử lý, chuyển message lỗi và phòng trường hợp giao lại.

~~~mermaid
sequenceDiagram
    participant Service as Producer Service
    participant Converter as MessageConverter
    participant Broker as RabbitMQ
    participant Listener as Consumer
    Service->>Converter: convertAndSend(OrderCreated)
    Converter-->>Service: Message(JSON bytes + properties)
    Service->>Broker: basic.publish(exchange, routingKey, Message)
    Broker-->>Service: publisher confirm (nếu bật)
    Broker->>Listener: delivery
    Listener->>Listener: fromMessage + xử lý nghiệp vụ
    Listener-->>Broker: consumer ACK/NACK theo cấu hình
~~~

**Tình huống lỗi chuyển đổi:** nếu converter ném `MessageConversionException`/lỗi serialization **trước bước publish**, RabbitMQ có thể chưa nhận message nào cho lần gọi đó. Đây là lỗi ở phía producer, nên ghi log thông tin sự kiện, kiểm tra schema và quyết định xử lý phù hợp; **không** đánh đồng nó với broker NACK. Ngược lại, khi gọi publish đã bắt đầu mà xảy ra lỗi I/O, kết quả có thể không xác định và retry cần idempotent.

### Độ bền dữ liệu và content type

`deliveryMode=PERSISTENT` có tác dụng cùng với cấu hình queue bền vững và cơ chế xác nhận phù hợp, nhưng không làm mọi lỗi vận hành biến mất. Để kiểm tra message không mất khi broker restart hoặc xử lý lỗi, phải xem lại queue type, producer confirm, retry và cơ chế lưu dữ liệu.

Không nên dùng Java native deserialization cho message từ nguồn không đáng tin. Với JSON, hạn chế type mapping và cấu hình các package được phép tin cậy; ưu tiên hợp đồng schema riêng thay vì để header kiểu Java nội bộ trở thành API công khai giữa các service.

## 8. Bài thực hành

1. Chạy RabbitMQ local và ứng dụng Spring Boot 3.x ở phần 4. Kiểm tra queue nhận hai message khác nhau, `contentType` đều là `application/json`.
2. Quan sát raw payload bằng RabbitMQ Management UI hoặc `rabbitTemplate.receive(...)` trong **một consumer lab riêng**. Xác nhận body thực sự là JSON UTF-8, không chỉ dựa trên metadata.
3. Xem headers của message gửi qua `send` và `convertAndSend`. So sánh `messageId`, `schemaVersion`, `eventType` và type headers do JSON converter thêm.
4. Đổi Java converter trên publisher về `SimpleMessageConverter` trong một vhost test và thử gửi `OrderCreated`. Quan sát hành vi không mong muốn/ngoại lệ/fallback, từ đó giải thích tại sao POJO không tự biến thành JSON.
5. Gửi JSON bằng `send` nhưng cố tình đặt `contentType=text/plain` trong lab; quan sát consumer nhận chuỗi/bytes hoặc lỗi chuyển đổi tùy converter và cách listener được cấu hình. Sửa lại metadata rồi thử lại.
6. Xóa/đổi binding của lab trong môi trường test và thử cả hai API. Giải thích vì sao cả hai đều chịu lỗi routing giống nhau, bất kể cách chuyển đổi dữ liệu.
7. Thêm `MessagePostProcessor` vào `convertAndSend` để bổ sung `traceId`. Thêm before-publish post-processor chung và xác nhận nó cũng nhìn thấy message tạo bởi `send`.

**Tiêu chí hoàn thành:** xác định được ai tạo bytes trong mỗi API, nêu đúng ảnh hưởng của `MessageConverter` và `MessagePostProcessor`, mô tả cách consumer giải mã thông điệp, và giải thích vì sao độ tin cậy của publish không phụ thuộc việc gọi `send` hay `convertAndSend`.

## 9. Chẩn đoán nhanh

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer nhận `byte[]` thay vì `OrderCreated` | Listener dùng `SimpleMessageConverter` hoặc thiếu type mapping | Cấu hình JSON converter cho listener, kiểm tra content type và kiểu đích. |
| `MessageConversionException` trước khi gửi | POJO không tương thích converter hoặc JSON serializer lỗi | Kiểm tra converter, model và serializer custom; không retry vô hạn cùng payload lỗi. |
| Consumer không parse được JSON gửi bằng `send` | Body không đúng JSON hoặc `contentType` sai | So sánh raw bytes với metadata và schema. |
| Consumer nhận object sai kiểu | Type headers không khớp, message converter tin metadata không phù hợp hoặc inference khác | Cấu hình type mapping/inferred type rõ ràng; tránh tin type headers tùy tiện. |
| Có publisher ACK nhưng không có consumer log | Message có thể không được route, consumer chưa chạy, TTL/requeue hoặc backlog | Kiểm tra exchange, binding, queue và trạng thái consumer; dùng mandatory return khi cần. |
| Gửi cùng sự kiện hai lần, DB ghi trùng | Hai lần gọi publish là hai message, hoặc retry khi confirm không rõ | Thêm event ID ổn định, consumer idempotent và kiểm soát retry. |
| Đổi converter xong lỗi chỉ ở một chiều | Publisher dùng converter mới, listener factory vẫn dùng converter cũ | Cấu hình đúng cả RabbitTemplate lẫn listener container/adapter. |
| Chỉ lỗi khi nâng Spring AMQP lên 4.x | Tên API JSON converter thay đổi theo dòng Jackson 3 | Dùng `JacksonJsonMessageConverter` của Spring AMQP 4.x và cập nhật dependencies/imports. |

## 10. Tài liệu tham khảo

- [Spring AMQP – Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): các overload `send`, `RabbitTemplate`, `Message` và publish metadata.
- [Spring AMQP – Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `convertAndSend`, `SimpleMessageConverter` và converter JSON.
- [Spring AMQP 3.2 – Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter` với Jackson 2.
- [Spring AMQP 4.x – Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): `JacksonJsonMessageConverter` dùng Jackson 3.
- [Spring AMQP – Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): chuyển đổi tại `@RabbitListener` và suy luận kiểu method.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): routing, mandatory và publisher reliability.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phạm vi ACK/NACK của publisher và consumer.

> **Ghi nhớ:** `send` nhận **Spring AMQP `Message` đã có bytes và properties**; `convertAndSend` nhận **Java object**, gọi `MessageConverter` để tạo message rồi đi vào cùng đường publish. Chọn API theo nơi bạn muốn đặt trách nhiệm serialization, đồng thời giữ nhất quán content type, schema và converter ở cả hai đầu.
