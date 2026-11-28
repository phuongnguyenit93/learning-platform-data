# RabbitTemplate request-reply và AsyncRabbitTemplate

> **Chương:** RPC và mẫu tích hợp  
> **Phạm vi:** RabbitMQ AMQP 0-9-1 với Java, Spring Boot và Spring AMQP; request/reply đồng bộ bằng `RabbitTemplate`, bất đồng bộ bằng `AsyncRabbitTemplate`, `replyTo`/`correlationId`, Direct Reply-To, timeout, độ tin cậy, giới hạn tài nguyên và kiểm thử.

## 1. Bài toán: cần kết quả từ một dịch vụ khác

Giả sử dịch vụ checkout cần **báo giá giao hàng** từ dịch vụ shipping trước khi xác nhận đơn. Một cách tích hợp là gửi yêu cầu qua RabbitMQ rồi nhận thông điệp trả lời:

```text
Checkout Service                            Shipping Service
  requestQuote(sku, area)
       |                                           ^
       | publish request                           |
       v                                           |
  Exchange -> shipping.quote.requests.q -> @RabbitListener
       ^                                           |
       |               publish reply               |
       +------------ reply destination <-----------+
```

Một yêu cầu có thể trùng thời điểm với hàng trăm yêu cầu khác. Vì vậy client phải biết **reply nào tương ứng với request nào**, **chờ trong bao lâu** và **làm gì khi không có reply**. Spring AMQP hỗ trợ những việc đó qua `RabbitTemplate` và `AsyncRabbitTemplate`.

Trong phạm vi RabbitMQ, đây là **request/reply (RPC-style messaging)**: client gửi request tới một queue mà server lắng nghe, server xử lý rồi gửi response tới điểm nhận do client chỉ định. Cách giao tiếp này cần phân biệt với:

- **Work queue**: API thường trả `jobId` để tác vụ nền tiếp tục chạy; không bắt buộc có reply trực tiếp qua RabbitMQ.
- **Pub/sub**: một event có thể tới nhiều queue; không có quan hệ một request – một response.
- **HTTP synchronous call**: nhận kết quả qua kết nối HTTP; với RabbitMQ, phản hồi là **một message riêng** trên broker.
- **AsyncRabbitTemplate**: không chặn thread gọi trong khi chờ reply, nhưng **vẫn là mô hình request/reply**, không phải fire-and-forget hay job scheduling.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích được vai trò của request exchange/queue, `replyTo` và `correlationId`.
2. Viết ứng dụng Spring Boot dùng `@RabbitListener` để trả reply và `RabbitTemplate.convertSendAndReceive` để nhận kết quả đồng bộ.
3. Viết client `AsyncRabbitTemplate` xử lý `CompletableFuture`, timeout và lỗi định tuyến.
4. So sánh Direct Reply-To với reply queue có tên, giải thích giới hạn về độ bền và scale-out.
5. Thiết kế timeout, retry, idempotency, backpressure và quan sát RPC phù hợp khi dịch vụ bị lỗi hoặc chậm.

## 2. Luồng request/reply qua RabbitMQ

Một request thường mang ba thông tin cơ bản:

- **Địa chỉ request:** exchange và routing key mà client publish.
- **`replyTo`:** địa chỉ để responder gửi kết quả về.
- **`correlationId`:** khóa giúp client ghép response với request đang chờ.

```mermaid
sequenceDiagram
    participant C as Checkout / RPC Client
    participant R as RabbitMQ
    participant S as Shipping / @RabbitListener
    C->>R: publish request<br/>routingKey=shipping.quote<br/>replyTo=...<br/>correlationId=c-100
    R->>S: deliver request
    S->>S: Tính cước vận chuyển
    S->>R: publish reply đến replyTo<br/>correlationId=c-100
    R->>C: deliver reply
    C->>C: Ghép c-100 với request đang chờ
```

| Khái niệm | Ai tạo/quản lý? | Dùng để làm gì? |
| --- | --- | --- |
| **Request queue** | Broker/topology ứng dụng | Chứa request chờ responder xử lý |
| **`replyTo`** | Client hoặc Spring template | Chỉ địa chỉ client nhận reply |
| **`correlationId`** | Client/Spring template | Ghép một reply với đúng request |
| **`messageId`** | Publisher nếu muốn | Nhận dạng message/event; không tự thay `correlationId` |
| **`deliveryTag`** | Broker trên channel consumer | ACK/NACK delivery; không dùng làm ID RPC |
| **Publisher confirm** | Broker gửi cho publisher | Xác nhận broker nhận trách nhiệm với message publish |
| **Reply message** | Responder gửi | Kết quả nghiệp vụ từ dịch vụ được hỏi |

Một reply đúng tương quan **không tự chứng minh** mọi tác động nghiệp vụ có tính exactly-once. Khi reply thất lạc, client có thể không biết responder đã xử lý xong hay chưa.

### Ai quản lý `replyTo` và correlation?

Ở mức AMQP thấp, developer tự gắn `replyTo`/`correlationId` rồi tự duy trì map request đang chờ. Với `RabbitTemplate.sendAndReceive` hay `convertSendAndReceive` và `AsyncRabbitTemplate`, phần lớn công việc này được thư viện thực hiện. Responder viết bằng `@RabbitListener` có thể đơn giản **return một giá trị**; cơ chế reply của Spring AMQP chuyển giá trị thành reply message và gửi về `replyTo`, đồng thời duy trì correlation thích hợp.

Không cần tự tạo queue reply cho lựa chọn **Direct Reply-To** mặc định khi broker hỗ trợ. Tuy nhiên, cần hiểu giới hạn của cơ chế này ở phần 8.

## 3. Chọn cách gọi đồng bộ hay bất đồng bộ

| Tiêu chí | `RabbitTemplate` request/reply | `AsyncRabbitTemplate` |
| --- | --- | --- |
| API chính | `sendAndReceive` / `convertSendAndReceive` | Các phương thức tương ứng trả future |
| Luồng gọi | Chờ reply hoặc timeout | Trả về `CompletableFuture` ngay sau khi thiết lập request |
| Giá trị khi thành công | `Message` hoặc object đã convert | Future hoàn tất với `Message` hoặc object |
| Hết thời gian chờ reply | Thông thường trả `null` | Future hoàn tất lỗi với `AmqpReplyTimeoutException` |
| Timeout mặc định | Khoảng **5 giây** (`replyTimeout`) | Khoảng **30 giây** (`receiveTimeout`) |
| Correlation | Template quản lý | Template quản lý |
| Hợp khi | Ít RPC, thread chờ chấp nhận được, API đơn giản | Nhiều RPC in-flight, callback hoặc tích hợp bất đồng bộ |
| Không giải quyết | Responder crash, reply mất, duplicate side effect | Các rủi ro tương tự; future không phải job bền vững |

Các giá trị mặc định và API tương ứng được nêu trong tài liệu Spring AMQP; để kiểm soát SLO, **nên cấu hình timeout rõ ràng** thay vì phụ thuộc mặc định.

**Lựa chọn kiến trúc:** RPC thường hợp với truy vấn nhanh, ngắn và có giới hạn thời gian, chẳng hạn lấy cấu hình, tính giá, tra cứu tồn kho. Với xử lý kéo dài nhiều phút (xuất báo cáo, dựng video, xử lý lô), nên cân nhắc work queue + `jobId`/trạng thái riêng.

## 4. Chuẩn bị project Spring Boot

Thêm `spring-boot-starter-amqp` vào một ứng dụng Spring Boot đã cấu hình Java/Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Ví dụ `application.yml` dùng RabbitMQ local:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 5
        acknowledge-mode: auto
```

`guest/guest` thường chỉ được RabbitMQ cho kết nối từ localhost; trên production phải sử dụng tài khoản riêng, secrets, TLS theo yêu cầu và quyền trong vhost. Các thuộc tính publisher confirms/returns chỉ bật đường phản hồi ở tầng publish; **không thay thế reply nghiệp vụ**.

Để tiện học, phần triển khai đầu tiên dùng `String` làm request và reply, phù hợp với `SimpleMessageConverter`. Với DTO/JSON, cần cấu hình message converter phù hợp và kiểm tra type mapping giữa client/server (phần 11).

## 5. Khai báo request topology bằng Spring bean

Ở ví dụ này, checkout hỏi shipping qua queue `app.shipping.quote.requests.q`. Exchange là direct với key `shipping.quote`:

```java
package com.example.rpc.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteRpcTopology {

    public static final String REQUEST_EXCHANGE = "app.shipping.rpc";
    public static final String REQUEST_QUEUE = "app.shipping.quote.requests.q";
    public static final String REQUEST_KEY = "shipping.quote";

    @Bean
    public DirectExchange shippingRpcExchange() {
        return new DirectExchange(REQUEST_EXCHANGE, true, false);
    }

    @Bean
    public Queue shippingQuoteRequestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    public Binding shippingQuoteBinding(
            @Qualifier("shippingQuoteRequestQueue") Queue queue,
            @Qualifier("shippingRpcExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(REQUEST_KEY);
    }
}
```

Trong Spring Boot với `RabbitAdmin` hoạt động, các bean `Queue`, `Exchange`, `Binding` được khai báo với broker khi connection cần thiết được thiết lập.

**Cần phân biệt:** queue request tồn tại trên broker, còn cơ chế Direct Reply-To có thể **không tạo queue reply thật**. Không khai báo một queue tên `amq.rabbitmq.reply-to` theo cách khai báo queue nghiệp vụ.

Với ứng dụng phân tách thành client và server, chỉ những deployment được giao quản lý topology mới cần khai báo các bean này; client khác có thể chỉ cần biết exchange/routing key nếu hạ tầng đã tạo tài nguyên.

## 6. Responder: trả kết quả trực tiếp từ `@RabbitListener`

Một responder Spring AMQP có thể trả giá trị từ method được gắn `@RabbitListener`. Spring tạo reply message và sử dụng `replyTo` của request.

```java
package com.example.rpc.shipping;

import com.example.rpc.config.QuoteRpcTopology;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingQuoteResponder {

    @RabbitListener(queues = QuoteRpcTopology.REQUEST_QUEUE)
    public String calculateQuote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        // Ví dụ cố định để thử RPC; logic thật có thể truy vấn tariff.
        int fee = sku.startsWith("HEAVY") ? 95000 : 30000;
        return "sku=" + sku + ";feeVnd=" + fee;
    }
}
```

Khi client gửi `"SKU-1024"`, một reply minh họa là:

```text
sku=SKU-1024;feeVnd=30000
```

Cần lưu ý:

- `@RabbitListener` xử lý request **bất đồng bộ với producer**, nhưng **method có thể chạy đồng bộ trong consumer thread**.
- Việc trả về `String` giúp framework tạo và gửi reply. Không cần tự đọc `replyTo` và publish reply trong ví dụ này.
- Nếu method ném exception, **không mặc định client nhận được object lỗi**. Tùy container/error handler, request có thể bị reject/requeue/DLQ và client hết timeout.
- Nếu listener có một return value nhưng request không mang `replyTo` và không có cấu hình `@SendTo` thích hợp, việc gửi reply không có địa chỉ có thể thất bại.
- Nếu muốn responder **không** gửi reply, chọn listener trả `void`; không trông đợi client nhận được response.

### Server có thể xử lý nhiều request song song

Vì nhiều consumer có thể đọc cùng request queue, một instance hoặc nhiều pod responder có thể xử lý nhiều RPC đồng thời. Nhưng tăng `concurrency` làm tăng tải tới database/API bên dưới. Request/reply không làm biến mất giới hạn tài nguyên thực tế; luôn xác định quota và timeout cho cả phía client lẫn server.

## 7. Client đồng bộ bằng `RabbitTemplate.convertSendAndReceive`

Tạo một `RabbitTemplate` dành riêng cho RPC để cấu hình reply timeout. Nếu ứng dụng đã có bean `RabbitTemplate` do Spring Boot tạo và cấu hình phù hợp, có thể inject lại bean đó thay vì khai báo thêm.

```java
package com.example.rpc.config;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RpcClientConfig {

    @Bean("rpcRabbitTemplate")
    public RabbitTemplate rpcRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(4_000L); // 4 giây
        template.setMandatory(true);       // Phối hợp publisher-returns
        return template;
    }
}
```

Class client:

```java
package com.example.rpc.checkout;

import com.example.rpc.config.QuoteRpcTopology;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ShippingQuoteClient {

    private final RabbitTemplate rpcRabbitTemplate;

    public ShippingQuoteClient(
            @Qualifier("rpcRabbitTemplate") RabbitTemplate rpcRabbitTemplate) {
        this.rpcRabbitTemplate = rpcRabbitTemplate;
    }

    public String getQuote(String sku) {
        Object response = rpcRabbitTemplate.convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                sku);

        if (response == null) {
            throw new QuoteUnavailableException(
                    "Timed out waiting for shipping quote: " + sku);
        }
        if (!(response instanceof String quote)) {
            throw new IllegalStateException(
                    "Unexpected RPC response type: " + response.getClass());
        }
        return quote;
    }

    public static class QuoteUnavailableException extends RuntimeException {
        public QuoteUnavailableException(String message) {
            super(message);
        }
    }
}
```

**Khi gọi `getQuote`**, thread hiện tại **chờ** cho tới khi nhận response hoặc hết `replyTimeout`. Nếu hết thời gian, `convertSendAndReceive` thông thường trả `null`; ứng dụng phải diễn giải đó là trạng thái **chưa biết kết quả**, không tự kết luận server không xử lý request.

Với trường hợp request không định tuyến được, `mandatory=true` kết hợp với publisher returns và các điều kiện tương ứng có thể làm `RabbitTemplate` báo `AmqpMessageReturnedException` thay vì chờ hết timeout. Cần phân biệt lỗi route, lỗi kết nối và reply timeout để quyết định retry hoặc trả response cho HTTP client.

### Sự khác nhau giữa `sendAndReceive` và `convertSendAndReceive`

| API | Input | Output | Dùng khi |
| --- | --- | --- | --- |
| `sendAndReceive(exchange, key, Message)` | `Message` chứa body bytes + properties | `Message` reply nguyên dạng | Muốn toàn quyền body/properties |
| `convertSendAndReceive(exchange, key, Object)` | Java object được converter mã hóa | Object converter giải mã | Trường hợp thường gặp với String/DTO |
| `convertSendAndReceiveAsType(...)` | Java object và kiểu return cần thiết | Giá trị được giải mã theo type token | Reply generic như `List<Quote>` khi có `SmartMessageConverter` |

Đừng đặt `contentType=application/json` bằng tay trong khi converter đang gửi Java serialized object hoặc String không phải JSON. Hai phía phải có hợp đồng serialization tương thích.

## 8. `replyTo`, `correlationId` và Direct Reply-To

### 8.1. Cơ chế reply-to mặc định

Khi không thiết lập một reply queue có tên, `RabbitTemplate` thường **tự chọn Direct Reply-To nếu broker hỗ trợ**, hoặc fallback cơ chế reply queue phù hợp. Direct Reply-To là chức năng của RabbitMQ, dùng địa chỉ đặc biệt `amq.rabbitmq.reply-to`. Nó không cần tạo một queue vật lý riêng cho mỗi RPC.

```mermaid
flowchart LR
    A[Client RabbitTemplate] -->|request| E{shipping.rpc}
    E --> Q[(shipping.quote.requests.q)]
    Q --> B[Shipping Responder]
    B -->|replyTo=amq.rabbitmq.reply-to...| R{RabbitMQ direct reply routing}
    R -->|reply message| A
```

Spring AMQP quản lý listener/container nhận reply và ánh xạ correlation cho client. Trong chế độ Direct Reply-To thông thường, developer **không cần tạo thêm `@RabbitListener` nhận reply** hoặc một queue reply có tên.

Direct Reply-To giúp tránh chi phí tạo/hủy nhiều queue và phù hợp RPC ngắn. Nhưng nó có một hạn chế quan trọng: **reply có semantics at-most-once, không được broker buffer bền vững**. Nếu requester bị ngắt kết nối hoặc không nhận kịp, reply có thể mất. Vì vậy, RPC timeout không chứng minh responder chưa làm xong; cần thiết kế retry/idempotency cho request.

### 8.2. Correlation ID do template quản lý

Nếu có nhiều request in-flight:

```text
Request A: correlationId = c-100
Request B: correlationId = c-101
Reply B đến trước -> ghép c-101
Reply A đến sau   -> ghép c-100
```

`RabbitTemplate` thông thường tự tạo correlation ID để ghép reply. Mặc định template có thể ghi đè correlation ID do người gọi cung cấp. Nếu thật sự cần dùng ID do ứng dụng cung cấp, có thể cấu hình `setUserCorrelationId(true)` trên `RabbitTemplate` và **tự bảo đảm ID duy nhất**.

Với responder ngoài Spring, phải đọc `replyTo` và `correlationId` từ request, gửi reply đến địa chỉ phù hợp và sao chép correlation ID để client ghép chính xác. Nếu dùng `@RabbitListener` trả giá trị, Spring thường xử lý việc đó giúp.

### 8.3. Correlation ID khác publisher `CorrelationData`

Dù tên giống nhau, đây là hai vấn đề khác nhau:

- **AMQP `correlationId`**: nối response với RPC request.
- **Spring `CorrelationData`**: theo dõi publisher confirms/returns cho một lần publish.

Nhận **publisher ACK** chỉ chứng minh broker nhận trách nhiệm với request publish theo cơ chế confirm, **không phải server đã hoàn tất và gửi reply**. Ngược lại, một reply nhận thành công có thể cho thấy request đã đến responder nhưng không thay thế chính sách bảo đảm nghiệp vụ ở các thao tác khác.

## 9. Khi nào nên dùng fixed reply queue?

Một **reply queue có tên** là lựa chọn khi cần kiểm soát consumer, luồng trả lời hoặc muốn broker có nơi giữ reply qua gián đoạn ngắn. Khác Direct Reply-To, reply queue thực có thể được khai báo với các thuộc tính phù hợp và được listener container tiêu thụ.

```mermaid
flowchart LR
    C[RPC Client instance A] -->|request, replyTo=rpc.reply.a| E{Request exchange}
    E --> Q[(Request queue)]
    Q --> S[RPC Server]
    S -->|publish to default exchange<br/>routingKey=rpc.reply.a| RA[(Reply queue A)]
    RA --> C
```

Nếu dùng `RabbitTemplate` với **fixed reply queue**, phải nối một listener container nhận replies tới template và cấu hình địa chỉ trả lời chính xác; nếu không, client sẽ không nhận reply và cuối cùng timeout. Ví dụ cấu hình nguyên lý (áp dụng khi chủ động chuyển khỏi Direct Reply-To):

```java
package com.example.rpc.config;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FixedReplyQueueConfig {

    public static final String REPLY_QUEUE = "rpc.reply.checkout.instance-a";

    @Bean
    public Queue rpcReplyQueue() {
        return new Queue(REPLY_QUEUE, true);
    }

    @Bean
    public RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(5_000);
        return template;
    }

    @Bean
    public SimpleMessageListenerContainer rpcReplyListenerContainer(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate") RabbitTemplate fixedReplyRabbitTemplate) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(REPLY_QUEUE);
        container.setMessageListener(fixedReplyRabbitTemplate);
        return container;
    }
}
```

**Ví dụ này là lựa chọn thay thế** cho template Direct Reply-To trước đó; khi tích hợp thực tế cần đặt `@Qualifier` nếu có nhiều bean `RabbitTemplate`, tránh Spring inject nhầm. Không đăng ký cả hai cấu hình client trên cùng một ứng dụng rồi để bean injection mơ hồ.

Điểm cần nhớ khi scale:

1. **Mỗi client instance/template cần một reply queue riêng**, nếu không các instance cạnh tranh nhận replies và có thể nhận response của request không thuộc chính mình.
2. Reply queue durable không tự bảo đảm mọi reply không mất: cần kiểm tra message persistence, publisher confirms cho reply, consumer ACK và quy trình phục hồi tương ứng.
3. Cần dọn **orphan/late replies**, giới hạn TTL và theo dõi backlog để reply queue không tích tụ lâu.
4. Việc triển khai nhiều pod với tên reply queue cố định giống hệt nhau là một lỗi vận hành nghiêm trọng. Cần cơ chế cấp tên riêng/lifecycle nếu chọn kiểu này.
5. Direct Reply-To thường đơn giản hơn cho RPC nhỏ; fixed reply queue thích hợp khi yêu cầu bảo đảm giữ reply, quan sát và kiểm soát consumer vượt quá mô hình volatile reply.

## 10. `AsyncRabbitTemplate`: trả future thay vì chờ reply

`AsyncRabbitTemplate` cung cấp các phương thức `sendAndReceive` và `convertSendAndReceive` tương tự `RabbitTemplate`, nhưng kết quả được đưa vào `CompletableFuture`. Đây là cách tổ chức client bất đồng bộ: thread gọi có thể tiếp tục công việc khác, hoặc tích hợp future vào một endpoint HTTP hỗ trợ async.

Với Spring AMQP 3.x, các class chính:

| Đối tượng | Vai trò |
| --- | --- |
| `org.springframework.amqp.rabbit.AsyncRabbitTemplate` | Gửi request và quản lý replies bất đồng bộ |
| `org.springframework.amqp.rabbit.RabbitConverterFuture<T>` | Future của kết quả đã convert |
| `org.springframework.amqp.rabbit.RabbitMessageFuture` | Future của `Message` reply chưa convert |
| `CompletableFuture<T>` | API callback/composition chuẩn Java |
| `AmqpReplyTimeoutException` | Reply chưa đến đúng hạn, hoàn tất future theo hướng lỗi |
| `SmartLifecycle` | Quản lý start/stop template cùng lifecycle ứng dụng |

### Cấu hình bean

```java
package com.example.rpc.config;

import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncRpcConfig {

    @Bean
    public AsyncRabbitTemplate asyncRabbitTemplate(
            ConnectionFactory connectionFactory) {

        AsyncRabbitTemplate template = new AsyncRabbitTemplate(
                connectionFactory,
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY);

        template.setReceiveTimeout(8_000L); // 8 giây
        template.setMandatory(true);         // Phối hợp publisher-returns
        return template;
    }
}
```

Constructor ở ví dụ dùng **Direct Reply-To** và thiết lập sẵn exchange/routing key mặc định cho request. `AsyncRabbitTemplate` quản lý việc nhận reply qua cơ chế được cấu hình; bean Spring được quản lý theo `SmartLifecycle`, có thể start/stop cùng ApplicationContext. Không cần tạo một `@RabbitListener` riêng để đọc reply Direct Reply-To.

Với ứng dụng có nhiều cấu hình RabbitTemplate/connection factory, hãy bảo đảm quyền, converter, publisher returns và confirms dùng đúng instance. Không nên chia sẻ một `RabbitTemplate` đã có các callbacks returns/confirms với `AsyncRabbitTemplate` nếu API của phiên bản thư viện cần dùng chính callbacks đó cho request/reply: có thể tạo xung đột callback.

## 11. Client bất đồng bộ hoàn chỉnh

```java
package com.example.rpc.checkout;

import com.example.rpc.config.QuoteRpcTopology;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.RabbitConverterFuture;
import org.springframework.stereotype.Service;

@Service
public class AsyncShippingQuoteClient {

    private final AsyncRabbitTemplate asyncRabbitTemplate;

    public AsyncShippingQuoteClient(AsyncRabbitTemplate asyncRabbitTemplate) {
        this.asyncRabbitTemplate = asyncRabbitTemplate;
    }

    public CompletableFuture<String> getQuoteAsync(String sku) {
        RabbitConverterFuture<String> future =
                asyncRabbitTemplate.<String>convertSendAndReceive(
                        QuoteRpcTopology.REQUEST_EXCHANGE,
                        QuoteRpcTopology.REQUEST_KEY,
                        sku);

        return future.thenApply(reply -> {
            if (reply == null || reply.isBlank()) {
                throw new IllegalStateException("Empty shipping quote");
            }
            return reply;
        });
    }
}
```

Sử dụng:

```java
CompletableFuture<String> quoteFuture =
        asyncShippingQuoteClient.getQuoteAsync("SKU-1024");

// Thread gọi không cần chờ ở đây.
quoteFuture.whenComplete((quote, error) -> {
    if (error != null) {
        System.err.println("RPC failed: " + error.getMessage());
    } else {
        System.out.println("RPC reply: " + quote);
    }
});
```

`whenComplete` sẽ được gọi khi future hoàn tất; code gọi không cần `get()` hoặc `join()` ngay. Nếu một phần khác của chương trình gọi `get()`, nó vẫn có thể chặn thread tại thời điểm đó. **Dùng AsyncRabbitTemplate không làm responder xử lý nhanh hơn và không tự làm network call không bao giờ lỗi.**

### Phân biệt lỗi ngay lúc gửi và lỗi future

Một số lỗi có thể phát sinh **ngay khi gọi** (ví dụ connection/configuration không hợp lệ), trong khi reply timeout, returned message và một số vấn đề sau publish có thể làm **future hoàn tất lỗi**. Client nên xử lý cả:

- Ngoại lệ đồng bộ khi bắt đầu RPC.
- `future.whenComplete((result, error) -> ...)` cho lỗi phát sinh sau đó.
- Giới hạn số future đang chờ và cleanup khi request đã timeout.
- Không chặn/đưa xử lý nặng trực tiếp lên callback thread; chuyển sang executor có giới hạn nếu có công việc CPU/I/O đáng kể.

### Không chồng nhiều timeout khó kiểm soát

Nếu có HTTP request timeout 2 giây nhưng `AsyncRabbitTemplate.receiveTimeout=30 giây`, HTTP client đã bỏ cuộc trong khi RabbitMQ client vẫn giữ future pending. Nên định nghĩa **deadline chung** rồi phân bổ thời gian cho các tầng:

```text
HTTP client deadline:             5.0 s
Application overhead:             0.2 s
RabbitMQ request/reply timeout:   3.5 s
Dự phòng để trả HTTP response:    1.3 s
```

Đây chỉ là ví dụ ngân sách thời gian; điều chỉnh theo p95/p99 của request, thời gian chờ queue, tải responder và chính sách retry.

## 12. Timeout của hai template khác nhau ra sao?

### `RabbitTemplate`

`RabbitTemplate` có thuộc tính `replyTimeout`, mặc định khoảng **5.000 ms**. Khi không nhận reply trong thời gian đó, các phương thức `sendAndReceive` và `convertSendAndReceive` thường trả **`null`**.

```java
Object reply = rpcRabbitTemplate.convertSendAndReceive(
        QuoteRpcTopology.REQUEST_EXCHANGE,
        QuoteRpcTopology.REQUEST_KEY,
        "SKU-1024");

if (reply == null) {
    // Timed out. Không biết responder đã chạy xong hay chưa.
}
```

### `AsyncRabbitTemplate`

`AsyncRabbitTemplate` có `receiveTimeout`, mặc định khoảng **30.000 ms**. Khi hết hạn, future hoàn tất lỗi liên quan `AmqpReplyTimeoutException`, vì thế thường xử lý trong callback:

```java
RabbitConverterFuture<String> future =
        asyncRabbitTemplate.<String>convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                "SKU-1024");

future.whenComplete((reply, error) -> {
    if (error != null) {
        // Phân loại timeout, broker return, lỗi kết nối hay lỗi convert.
        // Log correlation/request ID; không kết luận server chưa xử lý.
    } else {
        // Sử dụng reply.
    }
});
```

**Không nhầm** `replyTimeout` của RabbitTemplate với `receiveTimeout` của AsyncRabbitTemplate. Một thuộc tính không tự cấu hình thuộc tính kia.

### Khi reply đến trễ

```mermaid
sequenceDiagram
    participant C as Client
    participant R as RabbitMQ
    participant S as Responder
    C->>R: RPC request c-100
    R->>S: Deliver c-100
    Note over C: Deadline 4 giây
    C->>C: Timeout, bỏ trạng thái chờ
    S->>S: Hoàn tất sau 6 giây
    S->>R: Reply c-100
    Note over R,C: Reply có thể không đến hoặc bị coi là late/unmatched
```

Spring template có logic correlation để tránh gắn reply trễ vào request khác. Tuy nhiên, phản hồi đến quá hạn không cứu được request HTTP đã kết thúc. Không nên coi timeout là lệnh **hủy** tác vụ ở responder: RPC timeout ở client không tự rollback transaction hoặc chấm dứt code đang chạy phía server.

## 13. Publisher confirm, returned request và reply là ba tín hiệu

Khi cần độ tin cậy, hãy phân biệt:

| Tín hiệu | Có nghĩa gì? | Không nói được điều gì? |
| --- | --- | --- |
| Publisher `basic.ack` | Broker chấp nhận trách nhiệm với request publish theo cơ chế confirm | Responder đã xử lý xong hay chưa |
| Publisher `basic.return` với `mandatory=true` | Request không route được tới queue theo điều kiện return | Không phải response nghiệp vụ |
| RPC reply | Responder đã gửi một kết quả | Những side effect khác của quy trình đều exactly-once hay không |
| Consumer ACK request | Broker được thông báo delivery đã xử lý | Client có nhận reply hay không |

`RabbitTemplate` có thể bật mandatory và publisher returns để phát hiện request không có queue đích thay vì chờ timeout. Điều kiện bao gồm `publisherReturns=true` trên connection factory và không chiếm dụng return callback theo cách gây xung đột với RPC template.

Với `AsyncRabbitTemplate`, có thể bật publisher confirms và nhận dữ liệu confirm riêng từ future:

```java
// Khi cấu hình AsyncRabbitTemplate:
template.setEnableConfirms(true);

// Ở bên gọi:
RabbitConverterFuture<String> future =
        asyncRabbitTemplate.<String>convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                "SKU-1024");

// Nếu enableConfirms và connection factory hỗ trợ publisher confirms:
CompletableFuture<Boolean> confirmFuture = future.getConfirm();
if (confirmFuture != null) {
    confirmFuture.whenComplete((ack, error) -> {
        if (error != null || Boolean.FALSE.equals(ack)) {
            // Publisher chưa có confirm ACK hợp lệ.
        }
    });
}
```

Các snippet trên thuộc **hai vị trí cấu hình khác nhau**, không phải cùng một method. Nếu reply đến trước publisher confirm, thư viện có thể bỏ qua confirm muộn vì reply đã cho thấy request đến responder; không nên dùng confirm future làm điều kiện bắt buộc để hoàn tất RPC khi đã có reply thành công.

**Lưu ý vận hành:** reply gửi qua Direct Reply-To có thể thất lạc ngay cả khi request đã được broker xác nhận; publisher confirm của request không làm reply trở thành durable.

## 14. Chọn contract cho lỗi nghiệp vụ

Một responder ném exception không đồng nghĩa client chắc chắn nhận một object mô tả lỗi. Khi lỗi xuất hiện trước khi server gửi reply, client có thể chỉ thấy **timeout**. Nếu muốn client phân biệt `NOT_FOUND`, `INVALID_REQUEST` hoặc `PRICING_UNAVAILABLE`, cần một hợp đồng response rõ ràng.

Ví dụ JSON envelope:

```json
{
  "requestId": "quote-219",
  "status": "ERROR",
  "errorCode": "INVALID_SKU",
  "message": "SKU is not supported",
  "data": null
}
```

Khi dùng envelope, có hai lựa chọn chính:

1. **Trả response nghiệp vụ** cho lỗi đã được phân loại và xử lý có kiểm soát; listener hoàn tất và framework gửi reply.
2. **Ném exception** cho lỗi infrastructure/transient; container áp dụng retry/NACK/DLQ theo chính sách, còn client có thể timeout.

Đừng làm mất dấu lỗi infrastructure bằng cách luôn trả `status=SUCCESS` dù không có kết quả. Đồng thời tránh truyền stack trace, token hoặc thông tin nhạy cảm trong reply đến client.

### Minh họa responder trả lỗi nghiệp vụ có kiểm soát

```java
@RabbitListener(queues = QuoteRpcTopology.REQUEST_QUEUE)
public String quote(String sku) {
    if (sku == null || sku.isBlank()) {
        return "ERROR:INVALID_SKU";
    }
    return "OK:" + sku + ":30000";
}
```

Đây chỉ là contract String để học; production nên dùng DTO/JSON envelope có version và schema validation. Nếu có nhiều responder instance cùng dùng một request queue, tất cả cần hiểu cùng một contract.

## 15. Idempotency: timeout có thể tạo request trùng

Xét chuỗi sự kiện:

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant R as RabbitMQ
    participant S as Inventory Service
    participant D as Database
    C->>R: reserveStock(requestId=reserve-42)
    R->>S: request
    S->>D: Giảm tồn kho, COMMIT
    Note over C,R: Reply bị mất hoặc đến quá deadline
    C->>C: RPC timeout
    C->>R: Retry reserveStock(requestId=reserve-42)
    R->>S: request được giao lần nữa
    S->>D: Kiểm tra requestId đã xử lý
    D-->>S: Đã commit lần trước
    S->>R: Trả kết quả cũ, không giảm tồn kho lại
```

Nếu RPC chỉ dùng để **tra cứu không gây side effect**, một lần retry có thể đơn giản hơn. Nhưng với `reserveStock`, `chargePayment`, `createOrder`, kết quả “client timeout” có thể xảy ra **sau khi database commit** ở server. Retry với ID mới sẽ làm tăng nguy cơ áp dụng side effect hai lần.

Giải pháp:

- Client tạo **`requestId` nghiệp vụ duy nhất** trước khi gửi và giữ nguyên khi retry **cùng yêu cầu logic**.
- Responder lưu lịch sử xử lý hoặc idempotency key bằng transaction bền vững cùng thay đổi nghiệp vụ.
- Nếu nhận lại cùng `requestId`, responder trả **cùng kết quả đã lưu** hoặc phản hồi trạng thái đã xử lý, không thực hiện lại side effect.
- Nếu hệ thống gọi API thứ ba, sử dụng idempotency key ở API đích hoặc workflow outbox/saga phù hợp; một unique record trong DB không tự đảm bảo hành động bên ngoài chỉ diễn ra một lần.

**`correlationId` dùng để ghép response của từng lần trao đổi request/reply; `requestId` dùng để khử trùng lặp nghiệp vụ qua nhiều lần thử.** Hai ID có thể khác nhau. `messageId` cũng có thể mang business ID nếu hợp đồng đã quy định, nhưng không nên mặc định mọi thư viện tự duy trì một ID bất biến qua producer retry.

### Idempotency table minh họa

```sql
CREATE TABLE processed_rpc_requests (
    operation VARCHAR(80) NOT NULL,
    request_id VARCHAR(120) NOT NULL,
    response_payload JSONB,
    status VARCHAR(20) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation, request_id)
);
```

Khi triển khai, phải xử lý claim và commit **nguyên tử** để hai worker không cùng thực hiện một `requestId`; cân nhắc trạng thái `PROCESSING` với lease hoặc row lock và cách phục hồi khi worker crash. Tránh giữ một transaction DB quá lâu trong lúc chờ API chậm. Với quy trình phức tạp, dùng state machine/saga để xử lý kết quả chưa chắc chắn.

## 16. Những lỗi thường gặp trong request/reply

| Tình huống | Client nhìn thấy | Ý nghĩa thực tế | Cách ứng xử |
| --- | --- | --- | --- |
| Không có queue/request route | Returned message (nếu bật mandatory/returns) hoặc timeout | Broker chưa đưa request tới queue mong muốn | Kiểm tra exchange, binding, vhost, quyền |
| Responder chưa khởi động | Timeout; request có thể nằm trong queue | Request có thể đang chờ | Kiểm tra consumer count, backlog |
| Responder chạy chậm | Timeout | Có thể vẫn đang thực thi | Deadline rõ và quyết định retry có idempotency |
| Responder hoàn tất, reply thất lạc | Timeout | Side effect có thể đã commit | Dùng `requestId` + idempotent responder |
| Client disconnect trong Direct Reply-To | Timeout/error | Reply volatile có thể mất | Reconnect, retry có kiểm soát |
| Reply correlation bị sai | Timeout hoặc reply bị bỏ qua | Không ghép được request/reply | Kiểm tra correlation ID và reply handler |
| Reply có content type/type mapping sai | Conversion exception | Message có thể đã tới nhưng không giải mã được | Đồng bộ serializer/DTO/schema |
| Responder ném exception | Tùy retry và timeout | Không có business reply mặc định | Error contract hoặc retry/DLQ |
| Fixed reply queue dùng chung cho nhiều pod | Một pod có thể nhận reply của pod khác | RPC timeout dù server trả lời | Unique reply queue mỗi instance |
| Quá nhiều RPC in-flight | Thread/future/channel/connection pool bị áp lực | Tăng latency, timeout dây chuyền | Bulkhead, admission control, timeout |

Một số lỗi có thể dẫn tới cùng triệu chứng “timeout”, vì thế phải ghi nhận **nguyên nhân theo tầng** và theo dõi broker lẫn responder.

## 17. Backpressure và thiết kế timeout trong production

RPC trên message broker vẫn chịu giới hạn:

```mermaid
flowchart LR
    C[RPC Client / HTTP endpoint] -->|bounded in-flight| B[(Request queue)]
    B -->|prefetch| R[Responder consumers]
    R --> D[(Database)]
    R --> E[External API]
    R -->|reply| C
    M[Metrics / Alerts] -.-> C
    M -.-> B
    M -.-> R
```

Nếu mỗi request mất trung bình 200 ms ở responder và cần xử lý 50 req/s, cần xấp xỉ **10 invocation đồng thời** ở trạng thái ổn định (`50 × 0,2 = 10`). Đây chỉ là ước lượng theo định luật Little, chưa tính p95/p99, burst, DB contention hoặc thời gian chờ queue. Nếu database chỉ cho tối đa 6 truy vấn đồng thời cho service này, tăng consumer lên 40 không tự làm RPC nhanh hơn.

Một chính sách thực tế cần đặt ở các lớp:

| Tầng | Biện pháp | Vì sao |
| --- | --- | --- |
| Client | Timeout/deadline, bounded in-flight RPC | Tránh tích tụ thread/future không giới hạn |
| Caller HTTP | Deadline nhỏ hơn hoặc tương thích với RPC timeout | Tránh client bỏ cuộc trong khi RPC vẫn treo |
| Request queue | Durable/quorum tùy mục tiêu, max-length policy có chủ đích | Quản lý tài nguyên broker |
| Responder listener | Concurrency, prefetch, ACK mode đúng | Điều tiết số request vào xử lý |
| DB/API | Semaphore, connection pool, rate limit, circuit breaker | Bảo vệ phụ thuộc |
| Retry | Backoff, max attempts và idempotency | Tránh retry storm và side effect trùng |
| Reply path | Direct Reply-To hoặc fixed queue phù hợp | Phù hợp yêu cầu volatile/durable |
| Operations | Metrics p95/p99 và DLQ | Chẩn đoán nguyên nhân timeout |

**AsyncRabbitTemplate vẫn cần giới hạn số future pending.** Nếu nhận 2.000 HTTP request/giây nhưng responder chỉ hoàn tất 200 RPC/giây, gọi async không chặn một số thread nhưng request queue, memory và pending futures vẫn tăng. Thiết kế bulkhead bằng bounded semaphore/queue ở client, giới hạn số request đang chờ và trả lỗi quá tải có kiểm soát khi vượt ngưỡng.

## 18. Metrics và tracing cho RPC

Nên mang theo:

- **`requestId`:** ổn định qua các lần retry logic.
- **`correlationId`:** ghép request/reply của một lần trao đổi, do template quản lý hoặc ứng dụng cấu hình rõ.
- **`traceId`:** liên kết trace giữa HTTP ingress, publish, consumer, reply.
- **`operation`:** ví dụ `shipping.quote`.
- **`schemaVersion`:** hỗ trợ tương thích contract.

Các metric hữu ích:

| Metric | Câu hỏi |
| --- | --- |
| `rpc_request_total` theo operation/status | Có bao nhiêu RPC được gửi và hoàn tất? |
| `rpc_round_trip_seconds` p50/p95/p99 | Caller chờ reply bao lâu? |
| `rpc_timeout_total` | Timeout xảy ra nhiều ở operation nào? |
| `rpc_pending_futures` | Có bao nhiêu request đang chờ? |
| `rpc_returned_total` | Có request không route được? |
| `rpc_publisher_nack_total` | Có lỗi broker nhận publish? |
| `rpc_late_reply_total` | Có reply đến sau timeout? |
| `request_queue_ready/unacked` | Responder có đang backlog? |
| `responder_processing_seconds` | Thời gian business ở server |
| `responder_error_total` / `dlq_depth` | Lỗi dữ liệu, sự cố downstream, poison request? |
| `idempotency_hit_total` | Số request trùng được bảo vệ? |

Tên metric là minh họa; có thể dùng RabbitMQ Management/Prometheus và Spring Boot Actuator/Micrometer, rồi tự instrument metric nghiệp vụ. Tránh log payload chứa dữ liệu nhạy cảm, tokens hoặc thông tin thanh toán; log các ID, operation, latency và mã lỗi hữu ích.

### Tracing không làm thay đổi correlation RPC

Có thể truyền W3C `traceparent` qua headers và tiếp tục tracing trong responder, nhưng **traceId không tự thay `correlationId`**. Một trace có thể chứa nhiều RPC khác nhau. Cũng không dùng `deliveryTag` làm khóa tracing lâu dài vì tag chỉ có nghĩa trên channel tương ứng.

## 19. Kịch bản kiểm thử đầu cuối

Trong môi trường lab, dùng RabbitMQ local cùng client và responder Spring Boot, tạo queue/binding theo phần 5. Có thể chạy client và responder trong hai process để kiểm tra lỗi mạng.

### Test A — synchronous happy path

1. Chạy RabbitMQ và responder `ShippingQuoteResponder`.
2. Client gọi `getQuote("SKU-1024")` với `replyTimeout=4s`.
3. Kiểm tra kết quả `sku=SKU-1024;feeVnd=30000`.
4. Gửi nhiều request đồng thời với SKU khác nhau; xác minh không trộn reply.

### Test B — asynchronous happy path

1. Tạo bean `AsyncRabbitTemplate` với `receiveTimeout=8s`.
2. Gọi `getQuoteAsync("SKU-1024")`, đăng ký `whenComplete`.
3. Quan sát method trả future trước khi reply được xử lý.
4. Kiểm tra future hoàn tất với đúng String và không cần gọi `get()` từ thread gửi.

### Test C — timeout và late reply

1. Cho responder ngủ 6 giây, nhưng client `RabbitTemplate.replyTimeout=2s`.
2. Xác minh client nhận `null` và xử lý thành trạng thái timeout.
3. Chạy lại bằng `AsyncRabbitTemplate.receiveTimeout=2s`; xác minh future hoàn tất lỗi.
4. Sau 6 giây, quan sát responder vẫn có thể hoàn tất; không coi timeout như hủy transaction.

### Test D — request không route được

1. Đổi routing key thành giá trị không có binding.
2. Bật `publisher-returns=true` và mandatory trên template.
3. Gửi request; kiểm tra lỗi returned message hoặc timeout tùy cấu hình thực tế.
4. Sửa binding rồi thử lại. Phân biệt lỗi route với responder chậm.

### Test E — mất reply với Direct Reply-To

1. Phát request rồi ngắt client connection trước khi responder gửi reply.
2. Quan sát reply không được broker giữ bền vững cho requester đã rời kết nối.
3. Khôi phục client, gửi lại **cùng business requestId**.
4. Nếu responder có side effect, xác minh cơ chế idempotency không thực thi hai lần.

### Test F — scale-out và fixed reply queue

1. Chạy hai client instances với hai request đang chờ.
2. Với Direct Reply-To, kiểm tra correlation và xử lý đúng instance.
3. Nếu chuyển sang fixed reply queue, cấu hình **reply queue riêng** cho từng instance và container riêng.
4. Cố ý dùng chung một reply queue trong lab để quan sát nguy cơ trả reply sai client/timeout; khôi phục cấu hình riêng.

### Test G — giới hạn tải

1. Gửi burst 100 RPC song song vào responder có 2 consumer.
2. Đo `rpc_pending_futures`, request queue ready, p95 latency và timeout.
3. Giới hạn maximum in-flight ở client; thử tăng responder concurrency khi DB/API còn capacity.
4. Chọn số liệu tối ưu dựa trên throughput thành công và thời gian đáp ứng, không chỉ số message đã publish.

### Tiêu chí đạt

Người học giải thích đúng mối quan hệ **request publish → request queue → responder → reply destination → correlation**, phân biệt timeout đồng bộ và bất đồng bộ, hiểu Direct Reply-To là volatile, xử lý duplicate bằng business ID ổn định và không nhầm publisher ACK với business reply.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ `convertSendAndReceive` chỉ cần queue name mà không quan tâm exchange/key | Request không tới responder | Kiểm tra đúng exchange/routing key/binding |
| Tự tạo queue `amq.rabbitmq.reply-to` | Hiểu sai Direct Reply-To pseudo-queue | Để Spring template quản lý Direct Reply-To |
| Nghĩ `AsyncRabbitTemplate` là fire-and-forget | Không xử lý timeout/error future | Luôn quan sát completion/exception |
| Gọi `future.join()` ngay sau khi gửi | Mất lợi ích không chặn caller | Compose/callback, chỉ block khi thực sự cần |
| Không cấu hình timeout | RPC chờ quá SLO, thread/future tích tụ | Đặt deadline cụ thể |
| Retry request thay đổi business ID | Duplicate side effect | Giữ requestId qua retry và idempotent responder |
| Dùng `correlationId` như mã xác nhận giao dịch business | Có thể khác mỗi lần RPC | Tách requestId và correlation |
| Nghĩ publisher confirm là reply | Trả kết quả sớm khi responder chưa xử lý | Phân biệt confirm và business response |
| Chia sẻ fixed reply queue giữa nhiều pod | Reply đến nhầm client, timeout | Mỗi instance/template có reply queue riêng |
| Tin Direct Reply-To lưu reply qua disconnect | Reply có thể mất | Đánh giá fixed queue và semantics phù hợp |
| Đưa stack trace vào business response | Rò rỉ thông tin hệ thống | Dùng error envelope đã kiểm soát |
| Không bảo vệ số in-flight | Memory/channel/queue backlog tăng | Bulkhead, rate limit, backpressure |
| Dùng RPC cho job kéo dài nhiều phút | Timeout và coupling cao | Work queue + jobId/status hoặc event callback |
| Đặt contentType JSON nhưng converter không tạo JSON | Deserialize lỗi | Chuẩn hóa converter và contract |
| Responder nuốt exception và trả success giả | Sai dữ liệu nghiệp vụ | Phân loại lỗi, error contract, retry/DLQ |

## 21. Câu hỏi tự kiểm tra

1. Một request và một reply dùng `replyTo` và `correlationId` vào việc gì?
2. `RabbitTemplate.convertSendAndReceive` trả gì khi hết `replyTimeout`?
3. `AsyncRabbitTemplate.convertSendAndReceive` khác điều gì về thread và kiểu dữ liệu trả về?
4. Vì sao Direct Reply-To giúp tránh tạo queue reply nhưng không phù hợp khi phải lưu reply bền vững?
5. Tại sao fixed reply queue không nên dùng chung tên giữa hai client pod?
6. Publisher confirm ACK có chứng minh responder đã xử lý xong không?
7. Nếu responder commit thành công nhưng client timeout, retry thế nào để không tính phí hai lần?
8. `messageId`, `correlationId`, `requestId` và `deliveryTag` khác nhau thế nào?
9. Vì sao gọi `get()` trên future ngay lập tức có thể làm ứng dụng chặn như RPC đồng bộ?
10. Khi nào RPC request/reply phù hợp hơn work queue trả `202 + jobId`?
11. Nếu client timeout 3 giây nhưng responder cần tối thiểu 6 giây, có thể tăng concurrency để giải quyết mọi vấn đề không?
12. Có thể đặt các timeout và quota nào để tránh tích tụ request khi một downstream service bị chậm?

## 22. Ghi nhớ

`RabbitTemplate` và `AsyncRabbitTemplate` đều giúp triển khai **request/reply qua RabbitMQ**, gồm gửi request, khai báo `replyTo` và ghép phản hồi theo correlation. `RabbitTemplate` chờ kết quả đồng bộ và thường trả `null` khi reply timeout; `AsyncRabbitTemplate` trả future để caller xử lý completion bất đồng bộ và báo lỗi timeout qua future.

Direct Reply-To giảm chi phí quản lý reply queue nhưng reply **không được lưu bền vững**, nên mất reply và timeout luôn phải được thiết kế như tình huống có thể xảy ra. RPC đáng tin cậy cần timeout/deadline rõ, xử lý returned message và publisher confirms, idempotent responder, giới hạn in-flight, phù hợp với capacity của server và lựa chọn work queue khi công việc vượt thời gian chờ hợp lý.

## Tài liệu tham khảo chính thức

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — AsyncRabbitTemplate Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/rabbit/AsyncRabbitTemplate.html)
- [Spring AMQP — RabbitTemplate and AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot — RabbitMQ AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — RPC Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
