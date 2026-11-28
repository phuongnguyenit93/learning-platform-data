# MessageConverter cho JSON và thống nhất hợp đồng dữ liệu trong Spring AMQP

Trong hệ thống RabbitMQ, producer có thể được viết bằng Java/Spring Boot còn consumer chạy bằng Java, Python hoặc một ngôn ngữ khác. Producer biết cách tạo đối tượng `OrderCreated` trong bộ nhớ, nhưng RabbitMQ **chỉ vận chuyển bytes và metadata**; broker không hiểu Java class, không kiểm tra JSON có đủ trường và không tự chuyển đối tượng thành một hợp đồng dữ liệu chung.

**`MessageConverter` của Spring AMQP** giúp chuyển đối tượng Java thành message gửi lên RabbitMQ và chuyển message nhận được thành đối tượng cho `@RabbitListener`. Để hai dịch vụ tương tác lâu dài, ngoài cấu hình converter còn phải thống nhất **cấu trúc JSON, tên sự kiện, version, kiểu dữ liệu, encoding, quy tắc tương thích và cách xử lý message không hợp lệ**.

Bài học thuộc chương **Gửi nhận với Spring AMQP** của module RabbitMQ, sử dụng Spring Boot, `RabbitTemplate` và `@RabbitListener` trên giao thức **AMQP 0-9-1**. Đây là cách xử lý message body của Spring AMQP, khác với Java serialization thuần và không phải API riêng của RabbitMQ Streams.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt message body, message properties, application headers và Java DTO.
- Hiểu `SimpleMessageConverter` mặc định và cách sử dụng JSON `MessageConverter`.
- Cấu hình JSON converter cho `RabbitTemplate` và `@RabbitListener` trong Spring Boot.
- Thiết kế một hợp đồng `orders.created` tự mô tả, có `eventId`, `schemaVersion` và payload rõ ràng.
- Phân biệt `contentType`, `__TypeId__` và kiểu được suy ra từ tham số listener.
- Xử lý message JSON đến từ dịch vụ không dùng Spring, kiểm soát mapping kiểu và hạn chế rủi ro deserialization.
- Thay đổi schema mà vẫn hỗ trợ consumer cũ, phân loại lỗi chuyển đổi và tránh vòng lặp requeue vô hạn.

## 2. Vì sao không nên gửi trực tiếp Java object như một định dạng liên dịch vụ?

Một cách làm dễ gặp là để Spring dùng converter mặc định, gửi một đối tượng `Serializable` và mong dịch vụ khác giải mã đúng. Cách đó có những hạn chế:

1. Consumer phải biết Java class, package, version class và cơ chế Java serialization tương thích.
2. Dịch vụ Python/Node.js không thể dùng trực tiếp Java serialized bytes như JSON.
3. Đổi tên class hoặc refactor package có thể làm hỏng việc đọc dữ liệu cũ.
4. Java deserialization trên dữ liệu không đáng tin cậy có rủi ro bảo mật; không nên coi serialized Java object là chuẩn giao tiếp giữa các service.

JSON là một lựa chọn phổ biến vì nội dung có thể kiểm tra bằng mắt, hỗ trợ nhiều ngôn ngữ và dễ xây dựng schema/contract test. Tuy nhiên **JSON chỉ giải quyết cách biểu diễn**, không tự xác định ngữ nghĩa nghiệp vụ hoặc bảo đảm tương thích ngược.

```mermaid
flowchart LR
    JAVA["Order service<br/>OrderCreatedV1 DTO"] --> CONV1["JSON MessageConverter"]
    CONV1 --> AMQP["AMQP message<br/>body: UTF-8 JSON<br/>properties + headers"]
    AMQP --> EX["Exchange<br/>orders.events"]
    EX --> Q["Queue<br/>billing.orders.created.v1"]
    Q --> CONV2["JSON MessageConverter"]
    CONV2 --> LISTEN["Billing @RabbitListener<br/>OrderCreatedV1 DTO"]
```

**RabbitMQ không chạy MessageConverter.** Chuyển đổi chỉ diễn ra ở producer/consumer. Broker route message theo exchange, routing key và binding, độc lập với việc body có JSON hợp lệ hay không.

## 3. Những thành phần của một message cần phân biệt

Một AMQP message thường có **body** và **properties**, trong đó có thể chứa **headers**. Khi Spring chuyển đổi message, các phần này phục vụ mục đích khác nhau:

| Thành phần | Nội dung ví dụ | Công dụng |
| --- | --- | --- |
| Body | `{"eventId":"e-001","eventType":"orders.created",...}` | Dữ liệu nghiệp vụ theo schema JSON |
| `contentType` | `application/json` | Gợi ý định dạng của body cho consumer |
| `contentEncoding` | `UTF-8` nếu được chỉ định | Hỗ trợ giải mã bytes thành ký tự; phải thống nhất encoding |
| Routing key | `orders.created` | Định tuyến qua exchange; **không nằm trong JSON body** |
| `messageId` | `e-001` | Định danh message cho quan sát, dedup; không tự tạo exactly-once |
| Header ứng dụng | `event-type=orders.created`, `schema-version=1` | Metadata ổn định, không phụ thuộc Java package |
| Header Spring | `__TypeId__` và các header kiểu liên quan | Trợ giúp Spring converter khi chọn Java class để deserialize |

Đừng coi `__TypeId__` chứa tên đầy đủ của Java class (ví dụ `com.example.orders.OrderCreatedV1`) là hợp đồng liên dịch vụ. Producer Java có thể thay package, trong khi dịch vụ khác không biết class đó. **Hợp đồng công khai nên dựa trên JSON schema và tên sự kiện/version ổn định.**

## 4. Spring AMQP xử lý message qua hai lớp chuyển đổi

Với `RabbitTemplate.convertAndSend(...)`, converter biến một đối tượng Java thành `org.springframework.amqp.core.Message`; khi nhận, converter thực hiện chiều ngược lại.

Với một `@RabbitListener`, có thể có **hai giai đoạn**:

1. **AMQP message conversion:** từ bytes cùng AMQP properties sang đối tượng Java hay payload mà Spring Messaging hiểu. Giai đoạn này do `org.springframework.amqp.support.converter.MessageConverter` đảm nhiệm.
2. **Method argument conversion:** từ payload đã chuyển đổi sang kiểu tham số của method listener nếu còn cần chuyển đổi. Đây là cơ chế của Spring Messaging/`ConversionService`.

Hai interface tên gần giống nhau nhưng thuộc những package khác nhau; cần dùng đúng loại converter ở đúng giai đoạn.

| Converter | Hành vi phổ biến | Khi nên dùng |
| --- | --- | --- |
| `SimpleMessageConverter` | Nhận/gửi `String`, `byte[]`; hỗ trợ Java serialization trong những điều kiện nhất định | Payload text/bytes đơn giản, không yêu cầu chuyển DTO JSON |
| `JacksonJsonMessageConverter` | Jackson 3 chuyển object ↔ JSON; Spring AMQP 4.x | Dự án Spring AMQP 4.x / Spring Boot tương ứng |
| `Jackson2JsonMessageConverter` | Jackson 2 chuyển object ↔ JSON; thường gặp ở Spring AMQP 3.x | Dự án Spring AMQP 3.x |
| `ContentTypeDelegatingMessageConverter` | Chọn converter theo `contentType` | Một hệ thống cần nhận nhiều định dạng khác nhau |

**Lưu ý về phiên bản:** Spring AMQP 4.x giới thiệu `JacksonJsonMessageConverter` dựa trên Jackson 3; các API `Jackson2JsonMessageConverter` và `AbstractJackson2MessageConverter` từ thời Jackson 2 được đánh dấu deprecated for removal trong nhánh 4.x. Không sao chép import `JacksonJsonMessageConverter` vào dự án Spring AMQP 3.x chưa có class này. Hãy dùng phiên bản starter và thư viện do Spring Boot BOM tương ứng quản lý.

## 5. Thiết kế hợp đồng JSON: sự kiện đơn hàng được tạo

Giả sử `order-service` publish sự kiện `orders.created` để `billing-service` lập hóa đơn. Ta thống nhất một **event envelope** với trường nhận dạng, version và phần dữ liệu cụ thể.

```json
{
  "eventId": "f722e1a7-831b-4aae-bc3d-6f21c1900010",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T06:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

| Trường | Kiểu JSON | Ý nghĩa/quy tắc |
| --- | --- | --- |
| `eventId` | string | ID duy nhất, ổn định khi retry, để idempotency |
| `eventType` | string | Tên sự kiện ổn định: `orders.created` |
| `schemaVersion` | integer | Version của contract JSON; bắt đầu từ `1` |
| `occurredAt` | string | Thời gian xảy ra theo ISO 8601/RFC 3339, UTC (ký hiệu `Z`) |
| `data.orderId` | string | Khóa đơn hàng của hệ thống phát sự kiện |
| `data.amountMinor` | integer | Số tiền ở đơn vị nhỏ nhất của đồng tiền; tránh float cho tiền tệ |
| `data.currency` | string | Mã tiền tệ ISO 4217, ví dụ `VND` |

Với `VND`, đơn vị nhỏ nhất thường có 0 chữ số thập phân, nên `129900` ở ví dụ là 129.900 VND. Với `USD`, giá trị `1299` sẽ biểu thị 12,99 USD nếu dùng cents. **Cách hiểu `amountMinor` phải được ghi trong contract**; không để consumer tự đoán.

### 5.1. Hợp đồng cần mô tả cả ngoài JSON

Những thông tin sau cũng thuộc hợp đồng giao tiếp:

- Exchange: `orders.events`; routing key: `orders.created`.
- `contentType=application/json`; body được mã hóa UTF-8.
- `eventType` và `schemaVersion` là thông tin **trong body**; header chỉ là bản sao thuận tiện nếu hai phía đồng ý duy trì.
- Thứ tự message giữa các queue/consumer không được mặc định bảo đảm trên toàn hệ thống.
- Một `eventId` có thể được giao lại sau lỗi ack/connection hoặc được producer retry; consumer phải idempotent.
- Các trường bắt buộc/không bắt buộc, giá trị mặc định, giới hạn độ dài, dạng thời gian và chính sách thay đổi schema.

**Quan trọng:** DTO Java là một cách triển khai contract, không phải nguồn chân lý duy nhất. Nên version hóa một schema/đặc tả độc lập với cấu trúc package Java khi nhiều team hay nhiều ngôn ngữ cùng trao đổi message.

## 6. Cấu hình Spring Boot dùng JSON MessageConverter

Trong một dự án Spring Boot dùng `spring-boot-starter-amqp`, khai báo một bean Spring AMQP `MessageConverter`. Spring Boot sẽ gắn bean này vào `RabbitTemplate` được auto-configure và listener container factory mặc định khi phù hợp điều kiện tự cấu hình.

### 6.1. Ví dụ với Spring AMQP 4.x

```java
package com.example.orders.config;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitJsonConfig {

    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

`JacksonJsonMessageConverter` sử dụng Jackson 3. Thông thường Spring Boot quản lý phiên bản dependency theo starter; nếu tự chọn version Spring AMQP/Jackson, phải bảo đảm chúng tương thích.

### 6.2. Dự án Spring AMQP 3.x

Trong Spring AMQP 3.x, thay phần bean ở trên bằng:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
MessageConverter jsonMessageConverter() {
    return new Jackson2JsonMessageConverter();
}
```

Đây là **lựa chọn theo phiên bản**, không đăng ký cả hai converter JSON và mong framework tự quyết định thứ tự. Cả hai ví dụ đều dùng interface Spring AMQP `org.springframework.amqp.support.converter.MessageConverter`.

### 6.3. Khi tạo `RabbitTemplate` hoặc listener factory riêng

Nếu bạn tự khởi tạo `RabbitTemplate` không thông qua Spring Boot auto-configuration, hãy truyền converter vào template:

```java
RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setMessageConverter(jsonMessageConverter);
```

Với `SimpleRabbitListenerContainerFactory` tự tạo, cũng cần gọi `factory.setMessageConverter(jsonMessageConverter)`. Ngược lại, nếu dùng auto-configured template và container factory mặc định, bean `MessageConverter` thường được áp dụng tự động; đừng tạo bean thứ hai với cùng trách nhiệm mà không kiểm soát cấu hình.

**Lỗi rất phổ biến:** Producer dùng JSON converter nhưng consumer lại đang sử dụng `SimpleMessageConverter` mặc định. Khi đó `@RabbitListener` mong một DTO có thể nhận `byte[]` hoặc chuyển đổi thất bại. Cần kiểm tra **converter đang được gắn vào cả hai phía**, không chỉ kiểm tra class có nằm trong classpath hay không.

## 7. Ví dụ hoàn chỉnh: publish DTO và nhận DTO

Các đoạn mã dưới đây mô tả các file Java trong cùng dự án Spring Boot AMQP 0-9-1. Dùng cấu hình converter Spring AMQP 4.x ở phần 6.1; với Spring AMQP 3.x, thay bean như phần 6.2. Ví dụ dùng các string thời gian ISO 8601 để thể hiện trực tiếp contract, tránh phụ thuộc cấu hình bổ sung cho kiểu ngày giờ trong JSON mapper.

### 7.1. Java records biểu diễn contract

**`OrderCreatedData.java`**

```java
package com.example.orders.contract;

public record OrderCreatedData(
        String orderId,
        long amountMinor,
        String currency) {
}
```

**`OrderCreatedV1.java`**

```java
package com.example.orders.contract;

public record OrderCreatedV1(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderCreatedData data) {
}
```

Java `record` phù hợp làm DTO bất biến trong ví dụ này. JSON mapper của Spring AMQP sẽ ánh xạ tên các record component sang các property JSON theo cấu hình mặc định. Nếu cần tùy biến đặt tên, ví dụ từ `orderId` sang `order_id`, hai team phải thống nhất naming strategy hoặc sử dụng annotation JSON tương ứng; không được đổi tùy tiện chỉ ở một phía.

### 7.2. Khai báo exchange, queue và binding

**`RabbitTopologyConfig.java`**

```java
package com.example.orders.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopologyConfig {

    @Bean
    TopicExchange orderEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrderCreatedQueue() {
        return QueueBuilder.durable("billing.orders.created.v1")
                .quorum()
                .build();
    }

    @Bean
    Binding orderCreatedBinding(
            Queue billingOrderCreatedQueue,
            TopicExchange orderEventsExchange) {
        return BindingBuilder.bind(billingOrderCreatedQueue)
                .to(orderEventsExchange)
                .with("orders.created");
    }
}
```

Spring Boot cấu hình `RabbitAdmin`/`AmqpAdmin` để có thể khai báo topology từ các bean `Queue`, `Exchange` và `Binding` khi kết nối được thiết lập. Việc queue tồn tại hay chưa, quyền trong vhost và tính tương thích của thuộc tính vẫn phải được kiểm tra riêng.

Đây là queue **quorum** vì ví dụ nhắm tới dữ liệu nghiệp vụ quan trọng. Nếu bạn đã có queue cùng tên kiểu `classic`, khai báo lại có thể gây lỗi `406 PRECONDITION_FAILED`. Hãy dùng vhost test riêng; đổi kiểu queue cần migration có chủ đích.

### 7.3. Publisher dùng `convertAndSend`

**`OrderCreatedPublisher.java`**

```java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreatedData;
import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderCreatedPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderCreatedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId, long amountMinor,
                               String currency) {

        OrderCreatedV1 event = new OrderCreatedV1(
                UUID.randomUUID().toString(),
                "orders.created",
                1,
                Instant.now().toString(),
                new OrderCreatedData(orderId, amountMinor, currency));

        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                event,
                message -> {
                    // Metadata độc lập với Java FQCN, được các service cùng hiểu.
                    var properties = message.getMessageProperties();
                    properties.setMessageId(event.eventId());
                    properties.setHeader("event-type", event.eventType());
                    properties.setHeader("schema-version", event.schemaVersion());
                    return message;
                });
    }
}
```

`RabbitTemplate.convertAndSend` gọi JSON converter để tạo body là JSON bytes; converter cũng thiết lập `contentType` phù hợp. Đoạn `MessagePostProcessor` bổ sung `messageId` và header nghiệp vụ. Spring converter có thể thêm các header `__TypeId__` phục vụ ánh xạ Java type, nhưng **không dùng chúng như phần bắt buộc của contract giữa nhiều ngôn ngữ**.

**Chú ý về idempotency:** `eventId` trong ví dụ được tạo khi tạo sự kiện. Trong ứng dụng thực tế, nếu publish thất bại và cần retry **cùng một sự kiện**, phải giữ nguyên event object và `eventId` (ví dụ lưu bằng outbox) thay vì gọi lại method này để sinh một UUID khác. Nếu không, consumer sẽ không nhận ra hai lần gửi là cùng sự kiện.

### 7.4. Consumer nhận trực tiếp DTO

**`BillingOrderCreatedListener.java`**

```java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderCreatedListener {

    @RabbitListener(queues = "billing.orders.created.v1")
    public void handle(OrderCreatedV1 event) {
        if (event == null
                || !"orders.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null || event.eventId().isBlank()
                || event.data() == null
                || event.data().orderId() == null
                || event.data().orderId().isBlank()
                || event.data().amountMinor() < 0) {

            // Bản ghi không đáp ứng contract, cần cách ly để điều tra.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid orders.created v1 event");
        }

        // Trong production: xử lý idempotent theo event.eventId(),
        // ghi nghiệp vụ trong transaction rồi mới cho phép container ack.
        System.out.println("Create billing record for order "
                + event.data().orderId());
    }
}
```

Với `@RabbitListener` đặt trên **method** có một tham số payload DTO cụ thể, Spring AMQP có thể suy ra kiểu `OrderCreatedV1` từ chữ ký listener. Vì vậy, ngay cả khi một publisher ngoài Spring không thêm `__TypeId__` nhưng có JSON phù hợp, consumer vẫn có cơ hội deserialize trực tiếp sang DTO.

Đoạn code chỉ minh họa luồng chuyển đổi và validation cơ bản, chưa triển khai database, transaction và idempotency. `AmqpRejectAndDontRequeueException` yêu cầu container từ chối message mà không requeue; message được đưa tới **dead-letter exchange** nếu queue có cấu hình DLX phù hợp, nếu không có thể bị loại bỏ. Phải chuẩn bị DLX/DLQ thực tế trước khi muốn cách ly message lỗi.

## 8. Header kiểu `__TypeId__` và loại được suy ra từ listener

Spring JSON converter có thể dùng header chứa thông tin kiểu, đặc biệt khi không biết class đích. Ví dụ mặc định ở một số cách dùng:

```text
contentType: application/json
__TypeId__: com.example.orders.contract.OrderCreatedV1
```

Nếu consumer thuộc package khác, class name trong `__TypeId__` của producer không còn đúng ở phía consumer. Với listener có một payload tham số **concrete**, Spring AMQP mặc định ưu tiên **inferred type** từ method trước header `__TypeId__` trong những điều kiện được hỗ trợ.

| Bối cảnh consumer | Nguồn xác định kiểu | Lưu ý |
| --- | --- | --- |
| `@RabbitListener` trên method có một tham số `OrderCreatedV1` | Thường suy ra `OrderCreatedV1` | Ít phụ thuộc Java FQCN từ producer |
| Consumer gọi `RabbitTemplate.receiveAndConvert()` mà không chỉ rõ kiểu | Có thể cần `__TypeId__` hoặc mapper/default type | Thiếu metadata có thể chỉ nhận `Map` |
| Listener nhận interface/abstract class | Có thể cần type header, custom mapper hoặc custom deserializer | Không mặc định đoán subtype chính xác |
| `@RabbitListener` trên class, nhiều `@RabbitHandler` | Chọn handler dựa trên payload đã chuyển đổi | Không áp dụng kiểu suy ra như một method listener đơn |
| Publisher không dùng Spring | Thường chỉ có JSON + `contentType` | Chuẩn hóa contract trước, không yêu cầu bên ngoài gửi Java class name |

Không được tin tưởng mù quáng vào class name do một publisher không đáng tin gửi trong header. Nếu ứng dụng dùng header-driven type mapping, hãy giới hạn các loại/package được phép hoặc khai báo mapping tên type ổn định. Tránh bật chế độ tin tất cả package (như `*`) khi không kiểm soát được nguồn gửi.

### Mapping tên type ổn định (tùy chọn)

Khi cần nhiều loại sự kiện trong cùng một luồng và muốn dựa vào type header, có thể map alias nghiệp vụ sang DTO:

```java
import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import java.util.Map;

DefaultClassMapper classMapper = new DefaultClassMapper();
classMapper.setIdClassMapping(
        Map.of("orders.created.v1", OrderCreatedV1.class));
classMapper.setTrustedPackages("com.example.orders.contract");

JacksonJsonMessageConverter converter = new JacksonJsonMessageConverter();
converter.setClassMapper(classMapper);
```

Đây là minh họa cho **Spring AMQP 4.x**, không phải đoạn bổ sung bắt buộc vào ví dụ đã dùng method listener có kiểu cụ thể. Nếu producer dùng alias này, nó phải cấu hình mapper tương thích để header type thực sự chứa `orders.created.v1`. Contract version trong body vẫn giữ vai trò chính, còn sự lựa chọn dùng type headers cần được cả hai bên thống nhất rõ.

## 9. Producer không dùng Spring AMQP vẫn phải gửi đúng metadata

Một service Python, Node.js hoặc Java Client thuần có thể publish cùng JSON ở phần 5 mà không biết DTO Java. Cần gửi:

```text
exchange: orders.events
routingKey: orders.created
properties.contentType: application/json
properties.contentEncoding: UTF-8 (nếu gửi thuộc tính này)
properties.messageId: f722e1a7-831b-4aae-bc3d-6f21c1900010
headers.event-type: orders.created
headers.schema-version: 1
body: UTF-8 bytes của JSON hợp đồng
```

Theo tài liệu Spring AMQP, Jackson converter có hành vi tương thích nhất định với `contentType` bị bỏ trống hoặc mặc định `application/octet-stream`, nhưng **không nên dựa vào fallback** khi giao tiếp liên ngôn ngữ. Đặt `contentType=application/json` rõ ràng để người vận hành và mọi consumer hiểu đúng body.

Nếu `contentType` không được converter coi là JSON, nó có thể trả raw `byte[]` và listener mong DTO sẽ gặp lỗi chuyển đổi. Nếu có charset trong `contentType`, converter có thể sử dụng charset đó; khi không có, cơ chế fallback phụ thuộc version/cấu hình. Hợp đồng nên dùng UTF-8 nhất quán, tránh gửi JSON UTF-16 bất ngờ chỉ vì một service đang dùng charset mặc định của hệ điều hành.

### Test tại tầng message trước khi test RabbitMQ

Có thể tạo một DTO, gọi `jsonMessageConverter.toMessage(event, new MessageProperties())`, rồi kiểm tra:

1. `getBody()` giải mã UTF-8 ra JSON với các field đúng.
2. `getMessageProperties().getContentType()` là `application/json` hoặc một media type JSON tương thích.
3. `fromMessage(...)` tạo đối tượng thích hợp khi type header/target type được cấu hình đúng.
4. Giá trị kiểu tiền, thời gian và version không bị thay đổi ngoài ý muốn.

Đây là kiểm tra codec; nó không thay kiểm thử routing, broker persistence, retry và ack của một ứng dụng thật.

## 10. Thống nhất schema và phát triển hợp đồng theo thời gian

Việc hai ứng dụng cùng dùng JSON **không** bảo đảm hai ứng dụng cùng hiểu một sự kiện. Hãy xem ví dụ trước khi thay đổi:

```json
{
  "eventId": "e-1001",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T06:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

Consumer cũ có thể còn đọc message **v1** từ queue khi producer mới đã triển khai. Vì thế phải đánh giá tương thích ở cả hai hướng:

- **Backward compatibility:** Consumer mới đọc được message do producer cũ phát ra.
- **Forward compatibility:** Consumer cũ đọc được message do producer mới phát ra, trong giới hạn schema mà consumer hỗ trợ.

| Thay đổi đề xuất | Nguy cơ | Cách quản lý |
| --- | --- | --- |
| Thêm field tùy chọn `couponCode` | Consumer cũ có thể từ chối unknown property nếu cấu hình mapper nghiêm ngặt | Kiểm thử old consumer; cho phép bỏ qua field mới có chủ đích |
| Thêm field bắt buộc `customerId` | Message cũ thiếu field, consumer mới không thể tự suy ra | Có default rõ ràng hoặc tạo schema version mới |
| Đổi `amountMinor` từ integer sang string | Consumer parse sai hoặc không xử lý được | Xem là thay đổi phá vỡ contract, cần version hóa |
| Đổi `orderId` thành `id` | Consumer cũ không tìm thấy `orderId` | Dùng giai đoạn song song hoặc phát version mới |
| Đổi ý nghĩa `orders.created` thành “đã thanh toán” | Sai ngữ nghĩa nghiệp vụ dù JSON vẫn parse được | Tạo sự kiện khác như `orders.paid` |
| Thay `currency` từ `VND` thành giá trị không chuẩn | Xử lý tiền tệ sai | Validate ISO 4217 và quy ước đơn vị |
| Đổi định dạng `occurredAt` | Parse sai timezone | Giữ ISO 8601 UTC hoặc version hóa rõ |

### 10.1. Chiến lược version hóa

Có nhiều cách nhưng **chọn một cách và công bố rõ trong contract**:

1. Đặt `schemaVersion` trong body, luôn kiểm tra trước khi xử lý nghiệp vụ; có thể sao chép ra header để lọc/routing.
2. Nếu thay đổi phá vỡ ngữ nghĩa, dùng eventType/version mới như `orders.created.v2` hoặc tạo queue/binding/handler riêng.
3. Triển khai consumer có thể đọc version cũ và mới trước, rồi mới cho producer chuyển sang version mới.
4. Duy trì khả năng xử lý message cũ tồn đọng và message trong DLQ đủ lâu trước khi loại bỏ handler cũ.

Không đổi tên Java class rồi tự cho rằng đã phát hành schema version mới. Cũng không nên chỉ nâng version header trong khi body vẫn mang cấu trúc khác.

### 10.2. JSON Schema và contract test

Với nhiều đội phát triển, có thể quản lý **JSON Schema** trong repository hoặc schema registry, kèm ví dụ JSON chuẩn. Một contract test hữu ích cần:

- Khẳng định producer thực sự sinh JSON đúng schema đã công bố.
- Kiểm tra consumer hiện tại đọc được message từ version trước.
- Kiểm tra unknown field, missing required field, `null`, empty string và giá trị vượt giới hạn.
- Chứng minh message lỗi được cách ly, tránh retry vô hạn.
- Chứng minh cùng `eventId` được giao lại không làm ghi dữ liệu nghiệp vụ lần thứ hai.

Trong hệ thống có nhiều ngôn ngữ, contract test bằng **raw JSON bytes** giúp phát hiện phụ thuộc ngầm vào metadata Spring `__TypeId__`.

## 11. Validation không phải chức năng tự động của JSON converter

Converter chỉ có nhiệm vụ chuyển đổi representation; một payload JSON hợp lệ như sau vẫn có thể **sai nghiệp vụ**:

```json
{
  "eventId": "",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "not-a-time",
  "data": {
    "orderId": "",
    "amountMinor": -500,
    "currency": "???"
  }
}
```

Do đó, consumer cần tách:

- **Lỗi cú pháp/codec**: JSON không parse được, content type sai, kiểu trường không phù hợp.
- **Lỗi contract**: thiếu `eventId`, version không hỗ trợ, eventType không đúng, dữ liệu bắt buộc rỗng.
- **Lỗi nghiệp vụ có thể retry**: database tạm mất kết nối, downstream 503, lock timeout.
- **Lỗi nghiệp vụ vĩnh viễn**: dữ liệu không hợp lệ dù retry lại, có thể phải đưa vào DLQ để điều tra.

Bạn có thể dùng Bean Validation (thêm `spring-boot-starter-validation`, annotate DTO và `@Valid` tùy phiên bản) hoặc validate trong code như phần 7. **Deserialize thành công không có nghĩa dữ liệu đủ điều kiện để commit nghiệp vụ.**

Đừng ném chung mọi exception vào retry vô hạn. Hãy phân loại lỗi theo khả năng hồi phục và cách xử lý, nhất là với sự kiện thanh toán và hóa đơn.

## 12. Xử lý message hỏng, retry và dead-letter

Một message JSON sai cấu trúc có thể khiến converter ném exception **trước khi method `@RabbitListener` được gọi**, nên `try/catch` ở trong listener sẽ không bắt được trường hợp này. Spring AMQP có `ConditionalRejectingErrorHandler` mặc định để nhận diện một số lỗi fatal, trong đó có `MessageConversionException`, và reject mà không requeue theo chiến lược mặc định.

```mermaid
flowchart TD
    IN["Broker giao AMQP message"] --> C{"Chuyển JSON sang DTO?"}
    C -->|"Lỗi converter / dữ liệu hỏng"| F["Fatal conversion error<br/>Container error handler"]
    C -->|"Thành công"| V{"Validate contract?"}
    V -->|"Sai version / field"| R["Reject without requeue"]
    V -->|"Hợp lệ"| B{"Xử lý nghiệp vụ?"}
    B -->|"Thành công"| A["Ack theo container"]
    B -->|"Lỗi tạm thời"| RETRY["Retry có giới hạn"]
    F --> DLX{"Queue có DLX?"}
    R --> DLX
    RETRY -->|"Hết retry"| DLX
    DLX -->|"Có"| DLQ["DLQ để kiểm tra/replay"]
    DLX -->|"Không"| DROP["Message có thể bị loại bỏ"]
```

**Dead-letter không tự xuất hiện vì bạn đã khai báo JSON converter.** Muốn giữ message bị từ chối, cấu hình DLX/DLQ trong broker theo policy và đảm bảo đường route hợp lệ. Nếu không có dead lettering, một message bị reject không requeue có thể bị loại bỏ.

Phân biệt:

- JSON sai syntax là lỗi cần xác minh từ producer, không nên thử lại hàng nghìn lần cùng bytes.
- Database tạm không sẵn sàng là lỗi có thể retry; dùng backoff, giới hạn lần và chính sách xử lý khi hết lần.
- Nếu listener đã ghi thành công rồi lỗi trước ack, message có thể được giao lại; xử lý theo `eventId` phải idempotent.

Publisher confirms, consumer acknowledgements, quorum queues và DLQ là những cơ chế **bổ sung độ tin cậy**; chúng không sửa một schema JSON bị thay đổi phá vỡ tương thích.

## 13. Cấu hình bảo mật và tính tương tác

Với những message đến từ nguồn bên ngoài, nên:

1. Kiểm soát ai được publish tới exchange và vhost, dùng TLS khi thích hợp.
2. Giới hạn kích thước body; kiểm tra đầu vào, giới hạn chuỗi và cấu trúc lồng nhau.
3. Không thực hiện Java native deserialization của dữ liệu không đáng tin nếu không có biện pháp kiểm soát phù hợp.
4. Không tin header `__TypeId__` tùy ý để nạp bất kỳ Java class nào; ưu tiên listener DTO cụ thể hoặc allowlist type mapping.
5. Không đưa mật khẩu, dữ liệu cá nhân hay payload chứa thông tin nhạy cảm vào log lỗi converter.
6. Thiết lập `contentType`, encoding và schema version chính xác; kiểm thử với producer/consumer khác ngôn ngữ.

**Dữ liệu nhạy cảm** trong sự kiện nên được tối thiểu hóa theo mục đích. Chỉ gửi trường mà consumer thực sự cần để thực hiện nghiệp vụ.

## 14. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| `@RabbitListener(OrderCreatedV1)` nhận lỗi conversion | Template và listener dùng converter khác nhau, content type sai | Kiểm tra bean `MessageConverter` và container factory |
| Consumer nhận `byte[]` thay vì DTO | Body/content type không được xử lý như JSON | Đặt `application/json` và cấu hình Jackson converter |
| Có lỗi `ClassNotFoundException` theo package của producer | Converter cố dùng `__TypeId__` chứa FQCN không tồn tại | Suy luận kiểu từ listener concrete hoặc dùng alias mapping |
| Không chọn được `@RabbitHandler` mong muốn | Class-level multi-method listener cần type đã deserialize trước | Dùng mapping type rõ ràng và kiểm tra payload sau conversion |
| Một số message hỏng bị redeliver mãi | Retry/requeue chưa phân loại lỗi hoặc error handler bị thay | Kiểm tra `ConditionalRejectingErrorHandler` và DLX/DLQ |
| Deserialize thành công nhưng dữ liệu trống hoặc sai | Thiếu validation / schema khác nhau | Validate contract trước khi xử lý nghiệp vụ |
| Producer đổi tên field và consumer cũ lỗi | Schema change thiếu kiểm thử tương thích | Tạo version mới hoặc rollout tương thích |
| Consumer ghi dữ liệu trùng | Replay/redelivery cùng eventId | Áp dụng idempotency bằng unique constraint/transaction |
| JSON là string nhưng consumer nhận object map | Thiếu target type cụ thể hoặc type metadata | Kiểm tra inferred type và chữ ký `@RabbitListener` |

## 15. Bài thực hành: kiểm chứng converter và hợp đồng dữ liệu

**Chuẩn bị:** Spring Boot có `spring-boot-starter-amqp`, RabbitMQ chạy trong vhost test, Java phù hợp Spring Boot version, Jackson converter tương ứng và Management UI (không bắt buộc). Nếu dùng Spring AMQP 4.x, áp dụng `JacksonJsonMessageConverter`; Spring AMQP 3.x dùng `Jackson2JsonMessageConverter`.

### Thực hành A — Luồng JSON thành công

1. Tạo hai record `OrderCreatedData` và `OrderCreatedV1`.
2. Khai báo bean JSON converter, topic exchange `orders.events`, queue `billing.orders.created.v1` và binding `orders.created`.
3. Gửi sự kiện bằng `OrderCreatedPublisher.publishCreated("ORD-1001", 129900, "VND")`.
4. Quan sát `BillingOrderCreatedListener.handle(OrderCreatedV1)` nhận DTO với `eventId`, `schemaVersion=1`, `orderId` và `amountMinor` chính xác.
5. Kiểm tra raw message/body trong môi trường test: JSON UTF-8 và `contentType=application/json`.

### Thực hành B — Tương tác với publisher không dùng Spring

1. Dùng RabbitMQ Management UI hoặc Java Client thuần publish **raw JSON** giống phần 5 tới exchange `orders.events`, routing key `orders.created`, `contentType=application/json`.
2. Không thêm header `__TypeId__` của Spring.
3. Xác nhận listener method với tham số `OrderCreatedV1` vẫn nhận được khi Spring JSON converter và chữ ký inferred type được cấu hình đúng.
4. Thử thay `contentType` bằng `text/plain` và ghi nhận hành vi chuyển đổi/lỗi, sau đó sửa về định dạng hợp đồng.

### Thực hành C — Đổi version và schema

1. Thêm field tùy chọn `couponCode` trong một message mới; kiểm tra consumer cũ có bỏ qua field hay báo lỗi với cấu hình mapper thực tế.
2. Đổi `schemaVersion` từ 1 thành 2 nhưng chưa cập nhật listener; xác nhận chính sách reject/điều hướng DLQ.
3. Bỏ `orderId` hoặc đổi `amountMinor` sang chuỗi chữ; đối chiếu lỗi mapping và lỗi validation.
4. Gửi hai lần cùng `eventId`, rồi bổ sung bảng idempotency hoặc unique constraint để chứng minh không tạo bản ghi nghiệp vụ trùng.
5. Thiết lập DLX/DLQ trong vhost test và xác nhận message hỏng được lưu để điều tra, thay vì lặp requeue vô hạn.

**Tiêu chí hoàn thành:** Bạn giải thích được converter xử lý phần nào của message, Spring chọn kiểu DTO như thế nào, vì sao consumer ngoài Spring không cần Java class name, và cách nâng schema mà vẫn không làm mất dữ liệu hoặc xử lý sai sự kiện.

## 16. Câu hỏi tự kiểm tra

1. RabbitMQ có tự parse JSON và ánh xạ nó thành `OrderCreatedV1` không?
2. Vì sao `SimpleMessageConverter` không phải lựa chọn tốt để trao đổi POJO Java giữa các ngôn ngữ?
3. Spring AMQP 4.x và 3.x dùng JSON converter nào? Vì sao không hoán đổi import tùy ý?
4. Sự khác biệt giữa `contentType`, routing key, `eventType` trong body và `__TypeId__` là gì?
5. Vì sao một `@RabbitListener` có tham số DTO concrete vẫn có thể xử lý JSON không mang `__TypeId__`?
6. Khi nào phải cấu hình type mapper/alias thay vì chỉ dựa vào kiểu suy luận từ method?
7. Vì sao `eventId` cần giữ nguyên khi producer retry cùng một sự kiện?
8. Thêm field tùy chọn có luôn tương thích với mọi consumer cũ không?
9. Nếu một message sai JSON ngay từ bytes, `try/catch` nằm trong handler có bắt được lỗi conversion đó không?
10. Reject không requeue có bảo đảm message được giữ trong DLQ không?
11. Vì sao converter không thay thế schema validation, publisher confirm và consumer ack?

## Tài liệu tham khảo

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter`, `JacksonJsonMessageConverter`, `contentType`, type mapper và cách xử lý charset.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): converter Jackson 2 trong các dự án Spring AMQP 3.x.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): hai giai đoạn chuyển đổi và suy luận kiểu trong `@RabbitListener`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html): tự cấu hình `RabbitTemplate`, listener factory và việc sử dụng bean `MessageConverter`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): xử lý lỗi chuyển đổi, `ConditionalRejectingErrorHandler` và dead-letter.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): giao message và acknowledgements.

**Ghi nhớ:** `MessageConverter` biến đối tượng Java thành JSON bytes và ngược lại, còn **hợp đồng dữ liệu** quy định những bytes ấy có ý nghĩa gì. Hai dịch vụ tương tác bền vững khi thống nhất `contentType`, schema, event/version, encoding, quy tắc nâng cấp, idempotency và cách xử lý message sai; không phụ thuộc vào tên class của producer.
