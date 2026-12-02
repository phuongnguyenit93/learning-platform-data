# Chọn cấu hình phù hợp với phiên bản Spring AMQP đang sử dụng

## Mục tiêu

Sau bài học, bạn có thể:

1. Xác định đúng phiên bản **Spring Boot**, **Spring AMQP**, Spring Framework, Java và RabbitMQ Java Client được chạy thực tế, thay vì suy luận theo tên dependency.
2. Chọn đúng starter và giao thức khi tích hợp RabbitMQ, đặc biệt thay đổi tên starter từ **Spring Boot 4.2**.
3. Chuyển cấu hình retry từ `max-attempts` sang `max-retries` mà không vô tình tăng hoặc giảm số lần xử lý.
4. Chọn đúng JSON converter cho Spring AMQP 3.x và 4.x; xử lý thay đổi Jackson 2 → Jackson 3 cùng quy tắc trusted packages.
5. Giữ được ý nghĩa của publisher confirms, mandatory returns, consumer ACK, DLX, quorum delivery limit và idempotency sau khi nâng cấp.
6. Xây dựng checklist migration và integration tests để xác minh cấu hình **thực sự hoạt động**, không chỉ compile thành công.

Chương **Độ tin cậy trong Spring** thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, nơi ứng dụng Java/Spring AMQP triển khai exchange, queue, binding, routing, xác nhận publish, consumer acknowledgement, retry, dead-letter và vận hành cụm RabbitMQ. Một thay đổi phiên bản có thể làm cấu hình cũ bị bỏ qua hoặc khiến ứng dụng chọn sai protocol, dù mã nghiệp vụ không thay đổi.

> **Thời điểm tham chiếu: 28/11/2026.** Spring Boot **4.2.0** và Spring AMQP **4.2.0** phát hành ngày 19/11/2026. Phiên bản mới nhất sẽ tiếp tục thay đổi: mọi cấu hình bên dưới phải được đối chiếu với **tài liệu ghim theo đúng release** trong dự án thực tế.

## 1. Spring Boot, Spring AMQP và RabbitMQ là ba phiên bản khác nhau

`Spring AMQP` là thư viện gồm API messaging, `RabbitTemplate`, `RabbitAdmin`, listener containers, message converters và các module tích hợp RabbitMQ. `Spring Boot` cung cấp starters, quản lý phiên bản phụ thuộc (BOM), auto-configuration và properties. `RabbitMQ broker` là server có version, protocol và chính sách queue riêng.

Một ứng dụng dùng Spring Boot 3.5 không có nghĩa đang chạy Spring AMQP 3.5. Khi giữ nguyên Spring Boot BOM, phiên bản `spring-rabbit` được chọn từ BOM; nếu override `spring-rabbit` lên một major khác, bạn có thể gây xung đột với Spring Framework hoặc Boot auto-configuration.

| Spring Boot | Spring AMQP thường được quản lý | Điểm cần chú ý |
| --- | --- | --- |
| 2.7.x | 2.4.x | Dòng di sản: phải kiểm tra hỗ trợ, Java, Spring Framework 5 và bản vá. |
| 3.0–3.3 | 3.0/3.1 | Spring Framework 6, Java 17+, namespace Jakarta ở API liên quan. |
| 3.4–3.5 | 3.2.x (điển hình ở 3.5) | `spring-boot-starter-amqp`; JSON converter dựa trên Jackson 2; retry `max-attempts`. |
| 4.0–4.1 | 4.0/4.1 | Spring Framework 7; đổi sang Spring Core Retry; trước 4.2 vẫn dùng `spring-boot-starter-amqp` cho RabbitMQ 0-9-1. |
| **4.2** | **4.2** | RabbitMQ **0-9-1** đổi sang `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` dùng cho AMQP 1.0 tổng quát. |

Bảng trên là định hướng **theo dòng**, không thay thế việc đọc BOM patch chính xác. Phiên bản broker 4.3/4.4 cũng không đồng nghĩa Spring AMQP 4.3/4.4. Để xác định tương thích, kiểm tra version ở cả hai phía và các tính năng cụ thể đang dùng.

~~~mermaid
flowchart TD
    A["Xác định Spring Boot BOM"] --> B{"Muốn RabbitMQ AMQP 0-9-1?"}
    B -->|"Không: AMQP 1.0"| X["Chọn starter và API AMQP 1.0"]
    B -->|Có| C{"Boot version"}
    C -->|"2.x / 3.x / 4.0 / 4.1"| D["spring-boot-starter-amqp"]
    C -->|"4.2+"| E["spring-boot-starter-rabbitmq"]
    D --> F["Xác định Spring AMQP thật"]
    E --> F
    F --> G{"AMQP version"}
    G -->|3.x| H["Jackson2JsonMessageConverter<br/>max-attempts ở Boot 3.x"]
    G -->|4.x| I["JacksonJsonMessageConverter<br/>max-retries ở Boot 4.x"]
    H --> T["Kiểm thử confirms, ACK, retry, DLQ"]
    I --> T
~~~

## 2. Thay đổi rất quan trọng ở Spring Boot 4.2: chọn đúng starter

Từ Boot 4.2, có ba lựa chọn khác nhau:

| Nhu cầu | Starter | Stack chính |
| --- | --- | --- |
| **RabbitMQ AMQP 0-9-1**, `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings | **`spring-boot-starter-rabbitmq`** | `spring-rabbit`, `spring.rabbitmq.*` |
| AMQP **1.0 chuyên biệt RabbitMQ** | `spring-boot-starter-amqp-rabbitmq` | `spring-rabbitmq-client`, `spring.amqp.rabbitmq.*` |
| AMQP **1.0 đa broker** | `spring-boot-starter-amqp` | `spring-amqp-client`, `AmqpClient`, `@AmqpListener`, `spring.amqp.*` |

**Nếu code đang sử dụng `RabbitTemplate` AMQP 0-9-1, không giữ nguyên `spring-boot-starter-amqp` khi đổi sang Boot 4.2.** Starter đó hiện dành cho generic AMQP 1.0; giữ nguyên có thể khiến mất auto-config/bean mà ứng dụng cần. Đây không phải hai protocol có thể hoán đổi API.

**Trước Boot 4.2 (Boot 3.x, 4.0 và 4.1):**

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

**Từ Boot 4.2, vẫn dùng RabbitMQ AMQP 0-9-1:**

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
~~~

Nếu dùng Gradle, thay `implementation 'org.springframework.boot:spring-boot-starter-amqp'` bằng `implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'` trên Boot 4.2. Để BOM quản lý version nếu không có yêu cầu cụ thể khác.

**Một thay đổi khác:** các class auto-configuration của **Boot** chuyển từ package `org.springframework.boot.amqp` sang `org.springframework.boot.rabbitmq` trong 4.2. Kiểm tra imports khi ứng dụng tự dùng `RabbitTemplateConfigurer`, `RabbitTemplateCustomizer` hoặc configurer trong module Boot. Các lớp của **Spring AMQP** như `org.springframework.amqp.rabbit.core.RabbitTemplate` thuộc thư viện riêng, không đổi package chỉ vì Boot đổi tên starter.

Đối với stack RabbitMQ 0-9-1, `spring.rabbitmq.*` **vẫn là namespace cấu hình** trong Boot 4.2. Namespace `spring.amqp.*` hoặc `spring.amqp.rabbitmq.*` phục vụ hai stack AMQP 1.0 khác, không nên copy nhầm.

## 3. Quy trình xác nhận phiên bản trước khi cấu hình

### 3.1. Kiểm tra cây dependency

Với Maven:

~~~bash
# Ví dụ để học viên chạy trong repo ứng dụng
mvn dependency:tree -Dincludes=org.springframework.boot,org.springframework.amqp,com.rabbitmq
mvn help:effective-pom
java -version
~~~

Với Gradle:

~~~bash
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew dependencyInsight --dependency amqp-client --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
java -version
~~~

Trên Windows, sử dụng `gradlew.bat` thay `./gradlew`. Những lệnh này là **hướng dẫn thực hành**, không cần chạy trong quá trình biên soạn tài liệu.

### 3.2. Đọc release từ JAR ở runtime nếu cần

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

String version = RabbitTemplate.class
    .getPackage()
    .getImplementationVersion();
System.out.println("spring-rabbit=" + version);
~~~

`getImplementationVersion()` có thể trả `null` khi quá trình đóng gói không giữ JAR manifest. Trong tình huống đó, dependency tree/effective BOM mới là nguồn đáng tin hơn.

### 3.3. Ghi lại bộ phiên bản dùng cho kiểm thử

| Thành phần | Ghi lại |
| --- | --- |
| Boot và BOM | Version chính xác, plugin/dependency management |
| Spring AMQP | Resolved version của `spring-amqp` và `spring-rabbit` |
| Spring Framework | Major/minor tương ứng |
| Java | Build và runtime JDK |
| RabbitMQ Java client | `com.rabbitmq:amqp-client` |
| RabbitMQ server | Node versions, quorum/classic/stream queue |
| Plugins | Management, stream, auth, TLS nếu liên quan |
| Serialization | Jackson 2/3, wire schema, type headers |

Không override một component lên major khác chỉ để sửa lỗi compile. Ví dụ Spring AMQP 4.0 yêu cầu Spring Framework 7; trộn Spring AMQP 4 với Framework 6 của Boot 3.x không phải lộ trình nâng cấp hợp lệ.

## 4. Cấu hình publisher confirms và returns qua các version

Với RabbitMQ **AMQP 0-9-1**, các properties sau tồn tại trong Boot 3.5 và Boot 4.x:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Tài khoản `guest` chỉ phù hợp cho lab local; trong production dùng secrets, TLS và permission tối thiểu.

| Thuộc tính | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| `publisher-confirm-type: correlated` | Cho phép publisher confirms tương quan theo `CorrelationData` | ACK không chứng minh consumer đã xử lý. |
| `publisher-returns: true` | Cho phép nhận message return | Phải bật mandatory mới yêu cầu return khi unroutable. |
| `template.mandatory: true` | Broker trả message không tới queue nào theo semantics mandatory | Không tự chuyển message lỗi sang DLQ. |

**Quan trọng:** một message `NO_ROUTE` vẫn có thể nhận `publisher ACK`, vì broker đã xử lý lần publish nhưng không có queue nhận. Return và ACK không thay thế nhau.

Ví dụ cấu hình callbacks trong ứng dụng chỉ dùng `RabbitTemplate` (stack 0-9-1):

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Autowired;

@Configuration(proxyBeanMethods = false)
class PublisherCallbacks {
    @Autowired
    void register(RabbitTemplate template) {
        template.setConfirmCallback((data, ack, cause) -> {
            String id = data == null ? "(unknown)" : data.getId();
            if (!ack) {
                System.err.println("NACK id=" + id + " cause=" + cause);
            } else {
                System.out.println("CONFIRM ACK id=" + id);
            }
        });

        template.setReturnsCallback(returned -> {
            System.err.println(
                "UNROUTABLE exchange=" + returned.getExchange()
                + " routingKey=" + returned.getRoutingKey()
                + " reason=" + returned.getReplyText()
            );
        });
    }
}
~~~

Một `RabbitTemplate` chỉ hỗ trợ một `ConfirmCallback` và một `ReturnsCallback` tại một thời điểm; tránh đăng ký từ nhiều nơi rồi đè nhau. Ví dụ mới chỉ log, còn production phải lưu trạng thái pending/confirmed/returned có event ID, timeout, retry idempotent và outbox khi cần.

Gửi với correlation:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

void publish(RabbitTemplate template, String eventId, String body) {
    CorrelationData data = new CorrelationData(eventId);
    template.convertAndSend("orders.events.x", "order.created", body, data);
}
~~~

`CorrelationData` liên hệ confirm với lần publish, không tự chống trùng nghiệp vụ. Khi connection mất trước confirm, trạng thái có thể **UNKNOWN** dù broker đã nhận message.

## 5. Spring Boot 3.x và 4.x: thay đổi rất dễ nhầm của retry

### Boot 3.5 / Spring AMQP 3.2: `max-attempts`

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
          stateless: true
~~~

`max-attempts: 4` đặt **tối đa bốn lần xử lý**, bao gồm lần đầu tiên và ba lần thử lại, nếu lỗi tiếp tục xảy ra. Spring AMQP 3.x dựa trên các API của **Spring Retry**.

### Boot 4.0–4.2 / Spring AMQP 4.x: `max-retries`

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-retries: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
          stateless: true
~~~

`max-retries: 3` là **tối đa ba lần thử lại sau lần đầu**, giữ mục tiêu tổng cộng bốn lần gọi listener như ví dụ 3.5. Spring AMQP 4.0 chuyển framework retry sang **Spring Core Retry** và bỏ dependency trực tiếp `org.springframework.retry:spring-retry` khỏi AMQP stack.

| Nội dung | Boot 3.x | Boot 4.x |
| --- | --- | --- |
| Property listener retry | `spring.rabbitmq.listener.simple.retry.max-attempts` | `spring.rabbitmq.listener.simple.retry.max-retries` |
| Ý nghĩa | Tổng lượt gọi gồm lần đầu | Số retry sau lần đầu |
| Giữ tối đa 4 lần gọi | `max-attempts: 4` | `max-retries: 3` |
| Retry API | Spring Retry | Spring Core Retry |
| Template retry | `spring.rabbitmq.template.retry.max-attempts` | `spring.rabbitmq.template.retry.max-retries` |

**Đừng copy nguyên giá trị `max-attempts: 4` sang `max-retries: 4`** nếu không muốn tăng số lần gọi. Đồng thời không dựa vào việc Spring có tự bỏ qua key lạ: cần xác minh property được bind từ configuration metadata và thực tế có bao nhiêu lượt retry.

### 5.1. Lưu ý khi custom retry bằng Java

Ở Spring AMQP 3.x, một ứng dụng có thể import `org.springframework.retry.*` và tạo `RetryTemplate`, `RetryOperationsInterceptor`. Sang AMQP 4.x, **các API này không còn là cấu trúc retry của Spring AMQP**; phải đọc Javadoc nhánh 4.x để chuyển sang các interceptor/các chính sách Spring Core Retry tương ứng. Đừng để lại hai cơ chế retry chồng nhau rồi tưởng `max-retries` đã kiểm soát toàn bộ số lần.

### 5.2. Khi hết retry

| Cơ chế | Kết quả sau exhausted | Cần làm rõ |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Yêu cầu reject không requeue | Broker chỉ đưa sang DLQ nếu có DLX và binding đúng. |
| `RepublishMessageRecoverer` | Ứng dụng publish lại sang exchange lỗi | Thông thường ACK message nguồn sau recoverer thành công; không phải broker tự dead-letter. |
| `RepublishMessageRecovererWithConfirms` | Republish có kiểm tra confirms/returns | Hữu ích để giảm rủi ro mất message lỗi, vẫn cần xử lý timeout. |
| `AmqpRejectAndDontRequeueException` | Yêu cầu không requeue message không thể xử lý | Cần phân loại exception để tránh retry payload vĩnh viễn nếu có retry advice. |

Không có DLX thì reject với `requeue=false` có thể **làm mất message khỏi queue chính**. Vận hành cần DLQ/parking, monitoring và quy trình replay có idempotency.

## 6. Converter JSON: Jackson 2 khác Jackson 3

Các class cần sử dụng:

| Dòng Spring AMQP | Converter | JSON mapper tương ứng |
| --- | --- | --- |
| 2.4/3.x | `Jackson2JsonMessageConverter` | Jackson 2: `com.fasterxml.jackson.databind.ObjectMapper` |
| 4.x | `JacksonJsonMessageConverter` | Jackson 3: `tools.jackson.databind.ObjectMapper` |

**Spring AMQP 4.0** giới thiệu Jackson 3 và deprecate API converter Jackson 2 for removal. Trong code mới của 4.x nên dùng converter tên mới, thay vì kéo thêm dependency Jackson 2 chỉ để giữ import cũ.

### Spring AMQP 3.x — bean JSON converter

~~~java
package com.example.orders;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class JsonConverterFor3x {
    @Bean
    MessageConverter messageConverter() {
        return new Jackson2JsonMessageConverter(
            "com.example.orders.events"
        );
    }
}
~~~

### Spring AMQP 4.1/4.2 — bean JSON converter

~~~java
package com.example.orders;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class JsonConverterFor4x {
    @Bean
    MessageConverter messageConverter() {
        return new JacksonJsonMessageConverter(
            "com.example.orders.events"
        );
    }
}
~~~

**Chỉ dùng một trong hai** theo Spring AMQP version. Tên package `com.example.orders.events` là **minh họa** cho các class sự kiện được ứng dụng cho phép deserialize; thay bằng package thực tế.

### 6.1. Thay đổi security: trusted packages

Từ **Spring AMQP 4.1**, JSON converter không còn mặc định tin mọi package khi deserialization từ type headers, nhằm giảm rủi ro. Nếu producer gửi `__TypeId__` trỏ tới class Java tùy ý, consumer mới có thể từ chối thay vì chấp nhận như trước.

**Không sửa bằng cách cho phép `"*"` trong production.** Chỉ cho phép package sự kiện thực sự cần và sử dụng schema/type mapping rõ ràng. Kiểm thử:

- Body JSON cũ đang nằm trong queue hoặc DLQ trước migration.
- `contentType`, charset và các type headers `__TypeId__`.
- Listener có tham số record/concrete class so với interface/class-level multi-method handler.
- Custom Jackson serializer/deserializer và Spring Boot ObjectMapper configuration.
- Producer cũ và consumer mới chạy **song song trong một giai đoạn rolling deploy**.

`SimpleMessageConverter` vẫn là mặc định ở nhiều đường code khi chưa cấu hình converter; nó không tự hiểu mọi POJO là JSON. Gửi nhận object đúng định dạng đòi hỏi cả publisher và listener dùng converter tương thích.

## 7. AcknowledgeMode: giữ ý nghĩa khi nâng phiên bản

Trong Spring AMQP dùng RabbitMQ 0-9-1, ba chế độ có ý nghĩa:

| Mode | Quy tắc ACK | Rủi ro |
| --- | --- | --- |
| `NONE` | AMQP consumer autoAck=true; broker coi message đã xác nhận khi giao | Process lỗi sau delivery có thể mất message. |
| `AUTO` | Container Spring ACK sau khi listener xử lý thành công | Handler nuốt exception có thể ACK dù nghiệp vụ lỗi. |
| `MANUAL` | Code gọi `basicAck/basicNack/basicReject` trên đúng channel/tag | Quên ACK làm unacked tăng; ACK trùng/sai channel gây lỗi. |

**Không nhầm** `AUTO` của Spring với `autoAck=true` của AMQP. Default thường là `AUTO`; dùng `@RabbitListener(ackMode="MANUAL")` chỉ khi cần điều khiển settlement rõ ràng.

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersConsumer {
    @RabbitListener(queues = "orders.process.q", ackMode = "AUTO")
    void consume(String body) {
        if (body.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Message cannot be processed"
            );
        }
        // Xử lý nghiệp vụ đồng bộ rồi return -> container ACK.
    }
}
~~~

Trong trường hợp lỗi DB **sau commit nhưng trước ACK**, RabbitMQ có thể giao lại message. Vì vậy dù chọn AUTO hay MANUAL, business handler vẫn cần idempotency dựa trên `eventId`/unique key hoặc transaction có kiểm soát.

### 7.1. Simple và Direct listener container

- `spring.rabbitmq.listener.simple.*` áp dụng cho `SimpleMessageListenerContainer`.
- `spring.rabbitmq.listener.direct.*` áp dụng cho `DirectMessageListenerContainer`.
- `spring.rabbitmq.listener.type: direct` sẽ đổi factory mặc định; chỉnh `simple.prefetch` không tác động listener đang dùng direct.
- Nếu `@RabbitListener(containerFactory="customFactory")` trỏ custom factory, Boot defaults có thể không tác động đầy đủ trừ khi factory được khởi tạo từ configurer phù hợp.

Kiểm tra loại container, concurrency, prefetch, ACK batching, retry advice, error handler và listener scope **theo runtime** trước khi kết luận hành vi đã thay đổi do Spring AMQP.

## 8. Broker version và những rủi ro không thể sửa chỉ bằng YAML

### 8.1. Quorum queue delivery limit

RabbitMQ quorum queue có delivery limit. RabbitMQ **4.3+** và Spring AMQP các bản vá có thay đổi liên quan cách individual/cumulative nack được tính vào delivery count. Từ Spring AMQP **4.0.6**, listener containers điều chỉnh cách reject failure theo từng delivery khi container chịu trách nhiệm ACK/NACK, giúp broker có thể đếm đúng trong những tình huống phổ biến.

Ngoại lệ cần chú ý: listener nhận `Channel` và tự settlement, `MANUAL`, hoặc một batch có nhiều outstanding deliveries. Không bảo đảm mọi tình huống được xử lý như nhau. Hãy test trên **cặp broker version + Spring AMQP patch** thực tế, quan sát `x-delivery-count` và `x-death`, thay vì suy luận từ số lần log exception.

### 8.2. Dead-letter exchange và quorum data safety

DLX tồn tại và được bind không tự bảo đảm at-least-once dead-lettering. Điều đó phụ thuộc queue type, policy, quorum dead-letter strategy và tình trạng đích. Nếu lỗi tạm thời bị reject `requeue=false` mà DLX cấu hình sai, message có thể bị loại.

Trong ứng dụng nghiêm ngặt về mất dữ liệu, kết hợp durable queues/quorum, producer confirms, consumer ACK, idempotency, DLQ monitoring và outbox/đối soát. Nâng Spring AMQP không biến classic queue đang tồn tại thành quorum queue; redeclare khác `x-queue-type` thường nhận `PRECONDITION_FAILED`.

### 8.3. Spring AMQP 4.2 và tính năng mới

Spring AMQP **4.2** có thêm API khai báo nhiều exchanges/queues/bindings trong một lần qua `AmqpAdmin`; cải tiến quan sát listener, hook `RetryListener` cho stateless retry và hỗ trợ native scheduled delay của **RabbitMQ 4.4+ quorum queues** qua header `x-opt-delivery-time`. Các tính năng này **phụ thuộc phiên bản broker** và không thay thế việc chọn đúng `RabbitTemplate`/`@RabbitListener` theo giao thức.

Không áp dụng ví dụ `x-opt-delivery-time` trên broker chưa hỗ trợ và không cho rằng delayed-message-exchange plugin có cùng semantics với native scheduled delivery.

## 9. Lab chung: topology và listener độc lập với version

Ví dụ sau dành cho **RabbitMQ AMQP 0-9-1**, sử dụng Spring AMQP 3.x hoặc 4.x khi đã chọn đúng starter. Nội dung là String để cô lập ảnh hưởng của retry và ACK khỏi JSON converter.

### 9.1. Cấu hình topology

Tạo `OrderTopology.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.process.q";
    public static final String DLX = "orders.errors.x";
    public static final String DLQ = "orders.failed.q";

    @Bean
    Declarables orderDeclarables() {
        DirectExchange exchange =
            new DirectExchange(EXCHANGE, true, false);
        DirectExchange errorExchange =
            new DirectExchange(DLX, true, false);
        Queue queue = QueueBuilder.durable(QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("order.failed")
            .build();
        Queue dlq = QueueBuilder.durable(DLQ).build();

        return new Declarables(
            exchange, errorExchange, queue, dlq,
            BindingBuilder.bind(queue)
                .to(exchange).with("order.created"),
            BindingBuilder.bind(dlq)
                .to(errorExchange).with("order.failed")
        );
    }
}
~~~

Đây là durable classic queue nhằm dễ thực hành trên một RabbitMQ lab. Nếu đã có queue cùng tên nhưng khác type/arguments, RabbitAdmin không “sửa” tài nguyên tại chỗ; cần dùng vhost trống hoặc kế hoạch migration hợp lệ.

### 9.2. Listener có lỗi vĩnh viễn và tạm thời

Tạo `OrderConsumer.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    @RabbitListener(queues = OrderTopology.QUEUE, ackMode = "AUTO")
    public void onMessage(String body) {
        if ("invalid".equals(body)) {
            throw new AmqpRejectAndDontRequeueException(
                "Permanent validation failure"
            );
        }
        if ("db-down".equals(body)) {
            throw new IllegalStateException(
                "Temporary dependency failure"
            );
        }
        System.out.println("Processed: " + body);
    }
}
~~~

Code trên minh họa lỗi vĩnh viễn và tạm thời. **Khi bật retry interceptor**, kể cả `AmqpRejectAndDontRequeueException` có thể bị retry advice xử lý nhiều lượt nếu không phân loại exclusion. Ở production, cấu hình exception classifier phù hợp; không dựa vào tên exception để khẳng định sẽ bỏ qua mọi retry.

### 9.3. Application và mẫu publish

Tạo `OrderApplication.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }

    @Bean
    CommandLineRunner publishExamples(RabbitTemplate template) {
        return args -> {
            for (String body : new String[]{"ok", "invalid", "db-down"}) {
                template.convertAndSend(
                    OrderTopology.EXCHANGE, "order.created", body
                );
            }
        };
    }
}
~~~

Mỗi lần startup sẽ publish thêm ba message; nên dùng vhost test sạch, tránh nhầm số lượng message cũ khi so sánh. Có thể bổ sung publish routing key `order.unknown` để kiểm tra mandatory return và publisher confirm.

### 9.4. So sánh theo nhánh version

| Lượt | Dependency | Retry config | Kỳ vọng |
| --- | --- | --- | --- |
| A: Boot 3.5 | `spring-boot-starter-amqp` | `max-attempts: 4` | `db-down` được thử tối đa 4 lượt, sau đó reject/đi DLQ nếu recoverer và DLX đúng. |
| B: Boot 4.2 | `spring-boot-starter-rabbitmq` | `max-retries: 3` | Giữ cùng mục tiêu tối đa 4 lượt. |

Các lượt nên chạy trên **vhost lab riêng biệt** hoặc dọn dữ liệu giữa các lượt. Không chạy cả hai instance song song trên cùng queue khi muốn đếm số lần xử lý mỗi consumer.

~~~mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener AUTO
    participant D as Dead-letter queue
    P->>B: basic.publish order.created
    B-->>P: confirm/return theo cấu hình
    B->>C: Delivery
    alt xử lý thành công
        C-->>B: ACK từ container
    else lỗi có thể retry
        C->>C: Retry hữu hạn theo version
        C-->>B: Reject requeue=false sau exhausted
        B->>D: Dead-letter nếu DLX hợp lệ
    end
~~~

## 10. Checklist nâng cấp Spring Boot 3.x → 4.2

1. **Đóng băng baseline:** lưu danh sách dependency resolved, Java, broker/plugin versions, topology, JSON schema, retry policy và ACK mode hiện hành.
2. **Đổi starter:** dùng `spring-boot-starter-rabbitmq` cho RabbitMQ 0-9-1 trên Boot 4.2; không dùng nhầm generic AMQP 1.0.
3. **Cập nhật Boot auto-config imports** nếu code đang tham chiếu `org.springframework.boot.amqp`; dùng `org.springframework.boot.rabbitmq` theo release 4.2.
4. **Chuyển retry:** `max-attempts=N` → `max-retries=N-1` khi giữ cùng tổng số lượt; migrate API Spring Retry custom sang Spring Core Retry.
5. **Chuyển converter:** `Jackson2JsonMessageConverter` → `JacksonJsonMessageConverter`; kiểm tra Jackson 3 mapper, allowlist package và message headers.
6. **Kiểm thử publisher:** correlated confirms, mandatory return, NO_ROUTE, mất connection trước ACK và outbox.
7. **Kiểm thử consumer:** AUTO/MANUAL, prefetch, throw exception, retry/backoff, DLX/DLQ, poison message và idempotency.
8. **Kiểm tra broker:** quorum delivery limit và `x-delivery-count` trên RabbitMQ version production; không chỉ test classic queue.
9. **Không migrate queue ngầm:** thay đổi type, durable, TTL, dead-letter arguments hoặc routing key cần quy trình bảo toàn dữ liệu/binding.
10. **Kiểm thử dữ liệu cũ:** đọc JSON từ queue/DLQ trước migration bằng consumer mới, bao gồm type headers được tạo từ Java class cũ.
11. **Quan sát khi canary:** confirm NACK, returns, số unacked, redeliveries, DLQ depth, listener exception, thời gian ACK và throughput.
12. **Bản vá bảo mật:** ưu tiên patch được hỗ trợ của nhánh sử dụng; kiểm tra CVE liên quan deserialization, TLS và AMQP header handling.

**Không** coi nâng cấp library là thay đổi thuần túy về dependency. Nó có thể thay đổi wire format, số lần retry và cách auto-configuration chọn giao thức; những thứ này ảnh hưởng trực tiếp đến độ tin cậy.

## 11. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Boot 4.2 không có `RabbitTemplate`/`@RabbitListener` auto-config | Giữ `spring-boot-starter-amqp` (AMQP 1.0 tổng quát ở 4.2) | Dùng `spring-boot-starter-rabbitmq`. |
| Listener retry không chạy dù YAML còn key `max-attempts` | Boot 4.x cần `max-retries` | Đổi tên property, kiểm tra metadata và đếm lượt. |
| Sau nâng cấp xử lý message lỗi nhiều hơn một lượt | Copy giá trị từ `max-attempts` sang `max-retries` không đổi số | Điều chỉnh lại tổng số attempts dự kiến. |
| Compile lỗi với `org.springframework.retry.*` | AMQP 4.x chuyển Spring Core Retry | Refactor custom interceptors/retry policies đúng API nhánh 4. |
| Không nhận được JSON vào record | Converter thiếu hoặc vẫn dùng Jackson 2 class trên nhánh 4 | Đổi `JacksonJsonMessageConverter` và kiểm tra listener factory. |
| Converter từ chối type header cũ | Spring AMQP 4.1+ hạn chế trusted packages | Allowlist package hợp lệ, kiểm tra schema; không trust `*`. |
| Có publisher ACK nhưng không có message trong queue | Không route được; publisher ACK khác routing | Bật mandatory và returns, kiểm tra binding. |
| Consumer AUTO requeue vô hạn | Chưa giới hạn retry/requeue; không có recoverer phù hợp | Thiết lập retry + backoff và DLX. |
| MANUAL listener bị `unknown delivery tag` | ACK trùng/sai channel hoặc giữ tag sau recovery | Settle đúng một lần, đúng channel. |
| `PRECONDITION_FAILED` khi deploy | Queue hiện có khác type/arguments | Migration topology, không redeclare trái thuộc tính. |
| Quorum delivery limit không đạt kỳ vọng | Patch Spring hoặc broker 4.3+ thay đổi cách count nack | Test individual nack, batch, `x-delivery-count` và DLX. |
| `simple.prefetch` không đổi behavior | Listener dùng direct container hoặc custom factory | Kiểm tra `listener.type` và factory runtime. |
| DLQ không nhận message bị reject | Thiếu DLX, binding, permission hoặc target lỗi | Kiểm tra topology, management UI và broker logs. |
| Sau đổi version mất metrics/traces | Observation chưa bật đúng template/container hoặc dependency thiếu | Kiểm tra Micrometer/Actuator và observation configuration. |

## 12. Bài thực hành và câu hỏi tự đánh giá

### Bài lab

1. Ghi lại phiên bản Boot, Spring AMQP, Framework, JDK, RabbitMQ Java Client và RabbitMQ broker của dự án thực hành.
2. Tạo nhánh Boot **3.5**, chạy `OrderApplication` với starter cũ và `max-attempts: 4`; đo số lần lỗi `db-down`, DLQ và unacked.
3. Tạo nhánh Boot **4.2**, đổi starter và dùng `max-retries: 3`; đối chiếu số lượt thực tế với nhánh cũ.
4. Đổi JSON converter theo phiên bản, publish JSON qua nhánh cũ và consume bằng nhánh mới trên queue test; thử cả chiều ngược lại và một message có type header cũ.
5. Gửi message có routing key không có binding: quan sát RETURN và publisher confirm; giải thích tại sao ACK không đồng nghĩa queue nhận message.
6. Ném `AmqpRejectAndDontRequeueException` trong `AUTO` và kiểm tra DLQ, rồi thử lỗi tạm thời có retry hữu hạn.
7. Nếu có quorum queue trên broker test đúng version, quan sát `x-delivery-count` khi negative ack từng message và khi batching.
8. Mô phỏng DB commit thành công nhưng ACK thất lạc, xác nhận consumer xử lý idempotent theo event ID.

### Câu hỏi kiểm tra

1. Tại sao `spring-boot-starter-amqp` có nghĩa khác nhau ở Boot 4.1 và Boot 4.2?
2. Boot 3.5 `max-attempts: 4` tương ứng Boot 4.2 `max-retries` bằng bao nhiêu?
3. `publisher-returns=true` đã đủ phát hiện unroutable message chưa? Cần thêm property nào?
4. `AUTO` trong Spring khác `autoAck=true` của RabbitMQ ra sao?
5. Vì sao converter JSON mới cần test trusted packages và dữ liệu cũ?
6. Nâng Spring AMQP có tự chuyển classic queue thành quorum queue không?
7. Vì sao không thể bỏ idempotency dù producer confirm và consumer ACK đều bật?

**Tiêu chí hoàn thành:** chọn được đúng starter/protocol cho nhánh Boot đang dùng, cấu hình retry tương đương về số lần xử lý, chọn converter JSON tương thích và chứng minh bằng integration test rằng publish, ACK, reject, retry và DLQ hoạt động theo hợp đồng.

## 13. Tài liệu tham khảo theo phiên bản

- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): retry `max-attempts` và các cấu hình AMQP 0-9-1.
- [Spring Boot 4.1 — AMQP](https://docs.spring.io/spring-boot/4.1/reference/messaging/amqp.html): starter RabbitMQ trước thay đổi 4.2.
- [Spring Boot 4.2 — AMQP](https://docs.spring.io/spring-boot/4.2/reference/messaging/amqp.html): lựa chọn ba starter, phân biệt RabbitMQ 0-9-1 với AMQP 1.0.
- [Spring Boot 4.2 — Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): mục **AMQP 0.9 Support Moved**, tên module và package auto-config.
- [Spring Boot 4.2 — Common Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/application-properties/index.html): `max-retries`, confirms, returns, listener properties.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter`.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): Spring Framework 7, Jackson 3, Spring Core Retry.
- [Spring AMQP 4.2 — What's New](https://docs.spring.io/spring-amqp/reference/4.2/whats-new.html): cải tiến phiên bản 4.2.
- [Spring AMQP 4.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.2/amqp/message-converters.html): `JacksonJsonMessageConverter` và type mapping.
- [Spring AMQP 4.2 — Resilience](https://docs.spring.io/spring-amqp/reference/4.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener retry, recovery, quorum delivery limit.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms); [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
- [Spring AMQP 4.2.0 — Release Announcement (19/11/2026)](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/) và [Spring Boot 4.2.0 — Release Announcement](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/).

> **Ghi nhớ:** Xác định **Boot BOM → protocol → starter → Spring AMQP → converter/retry/ACK** trước khi áp dụng cấu hình. Từ **Boot 4.2**, RabbitMQ **AMQP 0-9-1** dùng `spring-boot-starter-rabbitmq`; từ **Boot 4.x** retry dùng `max-retries` thay cho `max-attempts` của Boot 3.x. Sau khi đổi code, luôn kiểm thử **đường lỗi** với RabbitMQ thật trước khi đưa vào production.
