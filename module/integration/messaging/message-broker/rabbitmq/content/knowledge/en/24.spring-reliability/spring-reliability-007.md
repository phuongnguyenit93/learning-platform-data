# Retry có trạng thái, không trạng thái và vai trò messageId

> **Chương:** Độ tin cậy trong Spring  
> **Phạm vi:** Spring Boot và Spring AMQP với RabbitMQ AMQP 0-9-1; thiết kế retry khi `@RabbitListener` xử lý message thất bại, phân biệt stateless/stateful retry, quản lý định danh message, giao dịch, recovery, dead-letter và idempotency.

## 1. Bài toán: lỗi một lần hay lỗi vĩnh viễn?

Giả sử một dịch vụ thanh toán nhận message `payment.requested` từ RabbitMQ. Listener gọi một API thanh toán và cập nhật trạng thái trong cơ sở dữ liệu. Có ít nhất ba nhóm tình huống:

1. **Lỗi tạm thời:** API trả `503`, network timeout hoặc database bị chậm. Sau một khoảng ngắn, thao tác có thể thành công.
2. **Lỗi dữ liệu:** payload thiếu `paymentId` hoặc vi phạm schema. Gửi lại nguyên message có thể tiếp tục thất bại.
3. **Kết quả chưa biết:** API đã nhận yêu cầu nhưng phản hồi bị mất. Gửi lại có thể gây xử lý hai lần nếu downstream không hỗ trợ idempotency key.

Nếu chỉ cấu hình consumer ném exception và để broker requeue liên tục, một message lỗi vĩnh viễn có thể làm queue bị **redelivery loop**. Nếu ACK trước khi hoàn tất nghiệp vụ, lỗi có thể làm message bị mất cơ hội xử lý. Nếu retry thiếu kiểm soát, hệ thống có thể gây quá tải cho API đích.

Spring AMQP kết hợp với Spring Retry cung cấp **retry không trạng thái (stateless)** và **retry có trạng thái (stateful)** để kiểm soát số lần thử xử lý một message. Sự khác nhau quan trọng nằm ở **ranh giới giữa các lần thử**, cách transaction được rollback và cách nhận diện message khi broker giao lại.

### Mục tiêu học tập

Sau bài, người học có thể:

- Giải thích chính xác retry trong cùng một lần delivery và retry qua redelivery từ broker.
- Lựa chọn stateless/stateful theo phạm vi transaction và tình huống lỗi.
- Cấu hình Spring Boot hoặc `RetryInterceptorBuilder` cho `@RabbitListener`.
- Hiểu vì sao stateful retry cần `messageId` ổn định hoặc `MessageKeyGenerator` tương đương.
- Phân biệt `messageId`, `deliveryTag`, cờ `redelivered` và business event ID.
- Thiết kế `MessageRecoverer`, DLX/DLQ, giới hạn retry và consumer idempotent.
- Kiểm tra các tình huống mất `messageId`, crash, nhiều consumer/pod và hết ngân sách retry.

## 2. Retry nằm ở đâu trong đường đi của message?

```mermaid
flowchart TD
    P[Publisher phát event] --> E{RabbitMQ exchange}
    E --> Q[(Business queue)]
    Q --> C[Listener container]
    C --> R[Retry interceptor]
    R --> L["@RabbitListener / Business service"]
    L -->|Thành công| ACK[ACK delivery]
    L -->|Exception| R
    R -->|Thử lại theo retry policy| L
    R -->|Hết số lần, recover| M{MessageRecoverer}
    M -->|Reject, requeue=false| D[DLX / DLQ nếu cấu hình]
    M -->|Republish| X[Error exchange / error queue]
```

Trong Spring AMQP, một `RabbitListenerContainerFactory` tạo listener container. Retry interceptor được đặt trong **advice chain** trước khi gọi listener. Khi listener phát sinh exception, interceptor dùng một `RetryPolicy` để quyết định còn được thử không; `BackOffPolicy` điều chỉnh khoảng nghỉ; `MessageRecoverer` quyết định kết cục khi đã hết số lần thử.

Cần phân biệt **ba cơ chế đều có chữ retry**:

| Cơ chế | Nơi thực thi | Khi nào dùng |
| --- | --- | --- |
| **Consumer retry interceptor** | Spring AMQP container, bao quanh `@RabbitListener` | Thử lại khi **xử lý message** thất bại |
| **Publisher/`RabbitTemplate` retry** | Phía gửi message | Thử lại khi **publish** hoặc kết nối broker gặp lỗi |
| **Broker redelivery / DLX retry** | Broker và topology | Giao lại message chưa ACK hoặc chuyển sang queue retry/dead-letter |

Bài này chủ yếu nói về **consumer retry interceptor**. Publisher retry không tự biết message đã được broker nhận chưa; còn DLX retry là một thiết kế topology khác. Không nên coi ba cơ chế này là một tính năng duy nhất.

### Một lưu ý về Spring `AUTO` acknowledgement

`AcknowledgeMode.AUTO` trong Spring AMQP có nghĩa container ACK khi listener xử lý thành công, xử lý reject khi listener báo lỗi; **không giống** AMQP `autoAck=true` hay `AcknowledgeMode.NONE`. Retry interceptor tương tác với xử lý exception và thời điểm ACK/NACK của container, nên phải thiết kế cả hai cùng nhau.

## 3. Stateless retry là gì?

**Stateless retry** thử lại lời gọi xử lý ngay **trong cùng một chuỗi invocation**, giữ message trong phạm vi lời gọi hiện tại. Interceptor không cần ghép các lần broker giao lại thành một lịch sử retry chung.

Ví dụ listener thất bại hai lần vì API tạm quá tải, thành công ở lần thứ ba:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring Listener Container
    participant R as Stateless Retry Interceptor
    participant S as Business Service
    B->>C: delivery event=evt-42
    C->>R: invoke listener
    R->>S: attempt 1
    S-->>R: 503 / exception
    Note over R: backoff
    R->>S: attempt 2
    S-->>R: timeout / exception
    Note over R: backoff
    R->>S: attempt 3
    S-->>R: success
    R-->>C: return
    C-->>B: ACK
```

Trong điều kiện thông thường, broker chỉ thấy **một delivery** trong quá trình các lần retry nội bộ; message ở trạng thái **unacked** cho đến khi listener hoàn tất và container gửi ACK hoặc đưa ra quyết định lỗi cuối cùng.

Stateless retry phù hợp khi:

- Không có transaction bao ngoài interceptor bắt buộc rollback sau lỗi.
- Transaction được tạo **bên trong từng lần gọi listener/service** nên lần thử tiếp theo có transaction mới.
- Lỗi tạm thời xử lý được bằng vài lần retry ngắn, ví dụ timeout mạng nhẹ hoặc optimistic lock có chiến lược phù hợp.
- Ưu tiên thiết lập đơn giản, số lần xử lý có thể đo và giới hạn rõ.

Stateless retry có thể **không phù hợp** nếu listener đang nằm trong một transaction được bắt đầu ở tầng cao hơn interceptor. Sau một lần lỗi, transaction có thể đã bị đánh dấu rollback-only; thử lại trong cùng transaction không biến nó thành giao dịch hợp lệ.

### Thứ tự thử và ranh giới ACK

```text
broker delivery
  -> retry interceptor
       -> listener attempt 1 (fail)
       -> delay
       -> listener attempt 2 (fail)
       -> delay
       -> listener attempt 3 (success)
  -> listener returns
  -> container ACK
```

Nếu tất cả lần thử đều thất bại, interceptor gọi `MessageRecoverer` nếu đã cấu hình; kết quả là ACK/REJECT/republish phụ thuộc recoverer và container. Một recoverer ghi log rồi **trả về bình thường** có thể dẫn đến việc message bị coi là đã xử lý, do đó không được mặc định broker sẽ gửi vào DLQ.

### Chi phí của stateless retry

Trong thời gian backoff nội bộ, một consumer thread và một delivery chưa ACK thường vẫn bị giữ. Nếu mỗi listener retry 5 lần, mỗi lần chờ hàng chục giây, số consumer hữu dụng có thể giảm mạnh. Với lỗi downstream kéo dài vài phút/giờ, thường nên đẩy sang retry queue hoặc scheduler bền vững thay vì sleep lâu trong consumer.

## 4. Stateful retry là gì?

**Stateful retry** lưu ngữ cảnh retry **theo định danh message**, cho phép nhận ra cùng một message khi nó được giao lại qua lần xử lý tiếp theo. Khi một attempt thất bại, exception có thể thoát khỏi interceptor để container và transaction manager thực hiện rollback hoặc reject/requeue theo chính sách. Broker sau đó có thể redeliver message; interceptor dựa vào khóa nhận dạng để tiếp tục theo dõi lần thử.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Container / Transaction
    participant R as Stateful Retry
    participant S as Business Service
    B->>C: delivery eventId=evt-42, messageId=evt-42
    C->>R: messageId=evt-42
    R->>S: attempt 1
    S-->>R: exception
    R-->>C: throw to rollback
    C-->>B: reject / rollback / requeue theo policy
    B->>C: redelivery same messageId
    C->>R: messageId=evt-42
    R->>S: attempt 2
    S-->>R: success
    R-->>C: return
    C-->>B: ACK
```

Cách hoạt động điển hình:

1. Lần delivery đầu mang khóa nhận diện `messageId=evt-42`.
2. Spring Retry ghi nhận thất bại trong **retry context cache** phía ứng dụng với khóa tương ứng.
3. Exception thoát qua ranh giới xử lý để tầng giao dịch có thể rollback.
4. Nếu message được RabbitMQ giao lại, interceptor lấy lại retry context theo `messageId` thay vì coi là message hoàn toàn mới.
5. Khi thành công, context được dọn và container ACK. Nếu vượt ngân sách, recoverer được gọi để xử lý message không thể hoàn tất.

Stateful retry thích hợp khi một **transaction bao ngoài** lời gọi cần được rollback trước khi thử lại, ví dụ một transaction được quản lý ở listener container hoặc advice phía trên, chứ không thể retry hợp lệ bên trong cùng transaction đã lỗi.

### Không hiểu sai chữ “stateful”

Trạng thái của Spring Retry thông thường được giữ **trong bộ nhớ của instance ứng dụng** (retry context cache), không phải một bảng trạng thái retry bền vững được RabbitMQ chia sẻ giữa tất cả consumer. Do đó:

- Restart process hoặc deploy lại có thể làm mất số lần đã thử được ghi trong cache.
- Nếu message được giao lại cho một instance/pod khác, cache ở pod mới có thể **không biết** những attempt đã xảy ra.
- Thay đổi khóa, message ID hoặc eviction của cache có thể khiến logic xem một message cũ thành message mới.
- Stateful retry **không** tự bảo đảm giới hạn retry toàn cụm hoặc giới hạn tổng số lần thử qua mọi crash.

Nếu nghiệp vụ bắt buộc “tối đa N lần retry tính trên tất cả instance trong 7 ngày”, cần lưu attempt bền vững hoặc triển khai retry/DLQ theo dữ liệu broker/ứng dụng phù hợp. Một interceptor stateful trong RAM không đủ.

## 5. So sánh trực tiếp stateless và stateful retry

| Tiêu chí | Stateless retry | Stateful retry |
| --- | --- | --- |
| Phạm vi theo dõi | Trong một invocation của retry interceptor | Qua nhiều lần xử lý/redelivery được nhận ra bởi message key |
| Cần `messageId` duy nhất? | Không để theo dõi retry nội bộ | **Có** hoặc cần `MessageKeyGenerator` thay thế |
| Exception giữa các lần thử | Được interceptor bắt và thử lại ngay | Có thể được đẩy ra để rollback và broker redeliver |
| Ranh giới transaction thích hợp | Không có transaction ngoài, hoặc transaction mới ở **bên trong mỗi attempt** | Transaction ở tầng cao hơn cần rollback sau từng lỗi |
| Broker thấy redelivery giữa các attempt | Thông thường **không** | Thường **có** khi reject/rollback/requeue |
| Consumer thread bị giữ lúc backoff | Có thể bị giữ trong các attempt liên tiếp | Phụ thuộc cấu hình/lifecycle từng attempt; không tự tạo retry dài hạn miễn phí |
| Số attempt tồn tại sau restart/pod switch | Không có lịch sử xuyên process | Cache mặc định cũng **không bền vững/xuyên pod** |
| Độ phức tạp | Thấp hơn | Cao hơn: message identity, cache, rollback, recoverer |
| Nguy cơ lớn nhất | Retry trong transaction đã rollback-only; giữ thread quá lâu | Mất/đổi message ID; requeue loop hoặc state bị reset |

### Cách chọn

- **Listener xử lý nhanh, giao dịch bắt đầu trong service ở mỗi lần thử:** cân nhắc stateless với backoff ngắn.
- **Transaction được bắt đầu bên ngoài phần retry và cần rollback trước khi nhận lại:** cân nhắc stateful.
- **Lỗi kéo dài hoặc retry xuyên nhiều lần restart:** thiết kế retry queue, outbox hoặc retry state bền vững; không kỳ vọng hai interceptor tự giải quyết.
- **Side effect bên ngoài có kết quả chưa biết:** bất kể chọn kiểu nào, dùng idempotency key tại đích và consumer idempotent.

## 6. Cấu hình stateless retry bằng Spring Boot

Với **Spring Boot 3.x / Spring AMQP 3.x** và listener container loại `simple`, cấu hình một cơ chế retry ngắn:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 5
        default-requeue-rejected: false
        retry:
          enabled: true
          stateless: true
          max-attempts: 4
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
```

Ý nghĩa:

- `enabled=true`: Spring Boot gắn retry advice phù hợp với listener container.
- `stateless=true`: interceptor retry không trạng thái.
- `max-attempts=4`: **tổng tối đa bốn lần gọi listener**, gồm lần đầu và các lần thử lại theo chính sách.
- `initial-interval=500ms`, `multiplier=2.0`, `max-interval=5s`: backoff tăng dần với mức trần.
- `acknowledge-mode=auto`: Spring ACK sau xử lý thành công.
- `default-requeue-rejected=false`: lỗi không được xử lý đặc biệt sẽ bị reject và không requeue; nếu broker đã cấu hình DLX thì có thể chuyển sang dead-letter queue.

**Kiểm tra phiên bản trước khi copy cấu hình:** từ Spring Boot 4.x, tài liệu cấu hình có tên `max-retries` thay cho `max-attempts` trong các property retry liên quan. Đây là hai tên property thuộc **các dòng phiên bản khác nhau**; không dùng đồng thời. Với một dự án, mở phần metadata cấu hình của đúng phiên bản Boot và kiểm tra nghĩa “max retries/attempts” của cấu hình đó. Các ví dụ Java dùng `RetryInterceptorBuilder.maxAttempts(...)` ở phần sau giúp thể hiện số lần gọi rõ hơn.

Spring Boot thông thường **không bật listener retry mặc định**. Vì vậy, việc thấy `@RabbitListener` redeliver liên tục không chứng minh đã kích hoạt Spring Retry: nhiều trường hợp đó chỉ là broker requeue sau exception.

### Ví dụ listener

```java
package com.example.payment.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {

    private final PaymentApplicationService service;

    public PaymentListener(PaymentApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = "app.payment.requested.q")
    public void onPaymentRequested(String payload) {
        service.handlePaymentRequested(payload);
    }
}
```

`PaymentApplicationService` là lớp nghiệp vụ do ứng dụng định nghĩa. Đoạn code này cho phép exception đi ra ngoài nếu xử lý thất bại để retry interceptor nhìn thấy; **không được nuốt exception rồi return thành công**, vì container có thể ACK delivery.

## 7. Cấu hình stateful retry bằng Spring Boot

Thay `stateless: true` thành `stateless: false` để chọn cơ chế stateful trong cùng nhóm property tương ứng của Spring Boot 3.x:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 5
        retry:
          enabled: true
          stateless: false
          max-attempts: 4
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
```

Với stateful retry, cần bảo đảm **mỗi message có định danh ổn định** từ producer trước khi publish. Với message thiếu ID, Spring AMQP có hành vi nghiêm ngặt được giải thích ở phần sau. Nếu ứng dụng dùng transaction ở cấp container, cần cấu hình transaction manager, chính sách requeue/recovery cùng ranh giới nhất quán; chỉ bật `stateless=false` chưa tự sinh transaction đúng.

### Nếu custom listener factory bằng Java

Ví dụ tạo một factory độc lập với retry advice trong Spring AMQP (các import thuộc Spring AMQP 3.x và Spring Retry):

```java
package com.example.payment.config;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

@Configuration
public class StatefulRetryConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory paymentStatefulFactory(
            ConnectionFactory connectionFactory) {

        StatefulRetryOperationsInterceptor advice =
                RetryInterceptorBuilder.stateful()
                        .maxAttempts(4)
                        .backOffOptions(500, 2.0, 5_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build();

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setAdviceChain(advice);
        return factory;
    }
}
```

Listener dùng factory riêng:

```java
@RabbitListener(
        queues = "app.payment.requested.q",
        containerFactory = "paymentStatefulFactory")
public void onPaymentRequested(String payload) {
    service.handlePaymentRequested(payload);
}
```

Các import trong mảnh listener cần có `RabbitListener` và kiểu `PaymentApplicationService` hoặc biến `service` đã được inject. Khác với các property Boot, factory viết thủ công như trên **không nhất thiết kế thừa mọi cấu hình** `spring.rabbitmq.listener.simple.*`; có thể dùng factory configurer của đúng phiên bản Spring Boot hoặc khai báo các lựa chọn rõ ràng trong factory.

**Đừng cấu hình retry hai lần** (vừa retry tự động của Boot, vừa một advice tùy chỉnh đặt vào cùng container) mà không kiểm soát thứ tự và số attempt thực tế.

### Đường đi stateful khi broker requeue

Stateful retry dựa trên khả năng cùng message quay lại qua listener và được nhận diện bởi ID. Khi thử lại qua broker, cần xem transaction rollback, `defaultRequeueRejected`, loại exception cuối cùng và recoverer. Một cấu hình làm message bị reject ngay trong attempt đầu có thể ngăn việc tiếp tục stateful retry. Trong ví dụ, `RejectAndDontRequeueRecoverer` sẽ quyết định từ chối requeue sau khi hết số attempt; để message hết retry đi vào DLQ, broker phải có dead-letter topology phù hợp.

## 8. Vai trò thực sự của `messageId`

`messageId` là **standard AMQP message property**, được producer đặt khi gửi. RabbitMQ không bắt buộc mọi publisher phải đặt trường này; broker cũng **không tự cấp một messageId toàn cục đáng tin cậy cho mọi message**.

Đối với **stateful retry**, interceptor mặc định dùng message ID để liên kết nhiều delivery của **cùng một message** với một retry context. Nếu ID bị thiếu hoặc thay đổi giữa các lần gửi, cơ chế đếm attempt có thể sai hoặc không thể hoạt động theo cấu hình mong muốn.

### Producer nên đặt ID một lần

Ví dụ producer Spring AMQP:

```java
package com.example.payment.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PaymentPublisher {

    private final RabbitTemplate rabbitTemplate;

    public PaymentPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishPaymentRequested(
            String jsonBody,
            String eventId) {

        rabbitTemplate.convertAndSend(
                "app.payment.events",
                "payment.requested",
                jsonBody,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    return message;
                });
    }
}
```

Ở đây `eventId` nên được cấp trước khi publish, tốt nhất được lưu cùng bản ghi nghiệp vụ/outbox. Nếu ứng dụng phải publish lại cùng **logical event**, dùng lại `eventId`, không tạo UUID mới mỗi lần retry. Đối với serialized JSON, bảo đảm body thật sự là JSON; một converter được cấu hình đúng cũng cần truyền content type và metadata nhất quán.

Khi không thể sửa producer, Spring AMQP có các message converter hỗ trợ tùy chọn tạo message IDs ở phía gửi. Tuy nhiên nếu việc sinh ID diễn ra **mới mỗi lần publish**, nó không bảo đảm ID bền vững cho cùng sự kiện qua các lần retry phía producer. Cần biết rõ mục tiêu: **định danh từng message vật lý** hay **định danh cùng một sự kiện nghiệp vụ**.

### So sánh bốn loại “ID”

| Giá trị | Nguồn | Có nên dùng làm key stateful retry? | Có nên dùng làm business idempotency key? |
| --- | --- | --- | --- |
| AMQP `messageId` | Producer/message converter | **Có**, khi duy nhất và ổn định | Có, nếu quy ước nó đại diện logical event |
| `eventId` trong payload | Hệ thống nghiệp vụ | Có thể qua `MessageKeyGenerator` | **Có**, khi duy nhất và được lưu bền vững |
| AMQP `deliveryTag` | Broker trên một channel | **Không**: có thể đổi giữa redelivery, phạm vi channel | **Không** |
| Cờ `redelivered` | Broker | **Không**: chỉ là boolean | **Không** |

Cờ `redelivered=true` không mang số lần thử hoặc ID duy nhất. Hai lần publish độc lập có cùng payload vẫn có thể có `redelivered=false` ở lần nhận đầu của từng bản; vì vậy cờ này không giúp nhận biết duplicate nghiệp vụ.

### Thiếu `messageId` sẽ xảy ra điều gì?

Trong stateful retry, hành vi mặc định của Spring AMQP đối với message thiếu ID là **coi đó là lỗi nghiêm trọng đối với consumer và dừng consumer**, sau một lượt xử lý theo hành vi tương thích cũ. Lý do: interceptor không có khóa nhận dạng tin cậy để theo dõi lịch sử retry.

Spring AMQP cung cấp thuộc tính listener container `statefulRetryFatalWithNullMessageId`:

- `true` (mặc định thông dụng): message thiếu ID là fatal với consumer.
- `false`: message thiếu ID bị từ chối sau một retry theo cơ chế này, consumer tiếp tục hoạt động; message có thể bị bỏ hoặc vào DLQ nếu broker cấu hình dead-letter.

Tùy phiên bản, cấu hình này có thể được đặt trực tiếp trên listener container hoặc qua customizer của factory. **Đừng tự đoán một key YAML không được phiên bản Boot hỗ trợ.** Nếu phải tiếp nhận legacy producer thiếu ID, giải pháp ưu tiên là bổ sung ID tại nguồn; việc hạ fatal policy chỉ là lựa chọn xử lý lỗi đầu vào.

## 9. Tự xác định key với `MessageKeyGenerator`

Nếu producer chưa cung cấp AMQP `messageId` nhưng có một business ID **ổn định và duy nhất** trong một header hoặc payload, có thể tùy chỉnh khóa cho stateful retry.

Ví dụ producer dùng header `eventId` có quy ước đảm bảo duy nhất:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

StatefulRetryOperationsInterceptor interceptor =
        RetryInterceptorBuilder.stateful()
                .messageKeyGenerator((Message message) -> {
                    Object eventId = message.getMessageProperties()
                            .getHeaders().get("eventId");

                    if (!(eventId instanceof String id) || id.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing stable eventId for stateful retry");
                    }
                    return id;
                })
                .maxAttempts(4)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
```

`MessageKeyGenerator` nhận một Spring AMQP `Message` và tạo khóa cho retry context. Mảnh code trên là một ví dụ cấu hình interceptor; cần đặt trong `@Configuration` / factory phù hợp, bổ sung version Java hỗ trợ pattern matching `instanceof` và xử lý chính sách message thiếu ID một cách có chủ đích.

**Điều kiện của key generator:**

1. **Duy nhất giữa các logical message khác nhau**; dùng riêng `orderId` là chưa đủ nếu một đơn có nhiều sự kiện.
2. **Ổn định giữa các lần redelivery**; không dùng timestamp hiện tại, `deliveryTag` hoặc random UUID mới.
3. **Cùng một quy ước** giữa producer, consumer và các instance.
4. **Không phụ thuộc vào nội dung có thể thay đổi** qua retry (ví dụ header `retryAttempt`).
5. **Xử lý dữ liệu thiếu/không hợp lệ** bằng một luồng lỗi rõ ràng, không tự cấp key tùy tiện.

Nếu khóa bị trùng cho hai message nghiệp vụ, retry context có thể bị gộp nhầm, làm mất tính đúng đắn của quyết định còn lần thử hay không. Nếu key thay đổi giữa các lần redelivery, nó không còn “stateful” theo đúng thông điệp mong muốn.

## 10. Transaction và lý do stateful retry tồn tại

Xem một service cập nhật database trong transaction. Nếu retry interceptor nằm **ngoài transaction của service**, mỗi lần gọi service tạo một transaction mới:

```text
Stateless interceptor
    attempt 1 -> @Transactional service -> rollback
    attempt 2 -> @Transactional service -> rollback
    attempt 3 -> @Transactional service -> commit
Container -> ACK
```

Cách này thường có thể phù hợp: mỗi attempt có transaction mới, không cố gắng tiếp tục transaction đã thất bại.

Ngược lại, nếu transaction bao ngoài interceptor:

```text
Container / outer transaction BEGIN
    Stateless interceptor
        attempt 1 -> exception, transaction marked rollback-only
        attempt 2 -> thử lại trong transaction đã không còn hợp lệ
Container / outer transaction ROLLBACK
```

Lúc này **stateful retry** có thể giúp exception đi ra ngoài, để transaction cấp cao rollback, sau đó thực hiện attempt tiếp theo khi delivery được broker đưa lại với một transaction mới.

### Một transaction database và ACK RabbitMQ không tự nguyên tử

Ngay cả khi `@Transactional` ở listener xử lý database thành công, vẫn có cửa sổ lỗi:

1. Database commit hoàn tất.
2. Process chết hoặc connection broker đứt trước khi ACK tới RabbitMQ.
3. RabbitMQ redeliver message.
4. Nếu không có idempotency, consumer có thể áp dụng nghiệp vụ thêm lần nữa.

Vì vậy, **stateful retry và transaction không đồng nghĩa exactly-once processing**. Cần thiết kế idempotency riêng, ví dụ bảng lưu event ID đã xử lý với ràng buộc unique trong cùng transaction database.

Ngoài ra, transaction manager có thể là JDBC/JPA hay AMQP channel transaction; các ranh giới này cần được cấu hình rõ. Không giả định `@Transactional` một mình làm transaction xuyên RabbitMQ và database trở nên nguyên tử. Một distributed transaction hoặc cơ chế khác phải được chọn có chủ đích nếu yêu cầu đặc biệt.

## 11. Hết retry: RejectAndDontRequeueRecoverer, DLQ và RepublishMessageRecoverer

Chính sách retry cần định nghĩa **message sẽ đi đâu khi thất bại vĩnh viễn**. Nếu không, thông điệp có thể mất im lặng hoặc lặp vô tận.

### 11.1. RejectAndDontRequeueRecoverer

```java
RetryInterceptorBuilder.stateless()
        .maxAttempts(4)
        .backOffOptions(500, 2.0, 5_000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Sau khi đạt giới hạn, `RejectAndDontRequeueRecoverer` làm cho message bị từ chối với chính sách **không requeue**. Nếu queue có DLX và binding hợp lệ, RabbitMQ có thể đưa message tới DLQ. Nếu không có DLX hay chính sách giữ lỗi, message có thể bị loại bỏ.

Cần phân biệt **reject cuối cùng** với **requeue trong các attempt của stateful retry**: stateful retry cần delivery quay lại cho đến khi hết ngân sách; recoverer quyết định kết quả sau khi đã hết. Không thể chỉ đặt `defaultRequeueRejected=false` ở mọi tầng rồi kỳ vọng còn redelivery.

### 11.2. DLX/DLQ do broker xử lý

Một topology quen thuộc:

```mermaid
flowchart LR
    E{business.events} --> Q[(business.queue)]
    Q -->|reject / nack requeue=false| D{business.dlx}
    D -->|binding: business.failed| L[(business.dlq)]
```

Khi cấu hình DLX tại queue (qua policy hoặc các queue arguments), broker chịu trách nhiệm định tuyến message bị dead-letter theo điều kiện tương ứng. DLQ cần được giám sát và có quy trình xử lý: sửa lỗi dữ liệu, kiểm tra hệ thống phụ thuộc, kiểm soát phát lại và tránh gây lại vòng lặp.

DLQ **không tự khôi phục nghiệp vụ**: message vào DLQ chỉ giúp bảo toàn và tách message lỗi cho việc điều tra khi điều kiện lưu trữ/định tuyến được thiết lập đúng.

### 11.3. RepublishMessageRecoverer

`RepublishMessageRecoverer` **chủ động publish** một message lỗi sang exchange/routing key khác và có thể thêm thông tin lỗi vào headers:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

RetryOperationsInterceptor advice =
        RetryInterceptorBuilder.stateless()
                .maxAttempts(4)
                .recoverer(
                        new RepublishMessageRecoverer(
                                rabbitTemplate,
                                "app.payment.error.exchange",
                                "payment.failed"))
                .build();
```

`rabbitTemplate` trong ví dụ là instance đã inject; exchange và binding lỗi phải tồn tại. Khi recoverer publish thành công và **trả về bình thường**, delivery gốc thường được coi là **đã xử lý/được ACK**, nên sẽ **không** đi qua broker DLX theo cơ chế reject. Đây là sự khác biệt lớn với `RejectAndDontRequeueRecoverer`.

Với sự kiện quan trọng, lưu ý thêm:

- Publish sang error exchange cũng có thể lỗi hoặc có kết quả chưa chắc chắn.
- Nên cấu hình confirms, returns, mandatory và xử lý lỗi republish theo mục tiêu tin cậy.
- Headers chứa exception phải được lọc để không phát tán thông tin nhạy cảm; stacktrace có thể rất lớn.
- Không tạo một vòng retry/republish vô hạn từ error queue trở về business queue.

### 11.4. Default recoverer khác giữa các cơ chế cấu hình

Không được mặc định “hết retry là vào DLQ” trong mọi trường hợp. Tài liệu Spring AMQP lưu ý một **MessageRecoverer mặc định** có thể chỉ ghi WARN và tiêu thụ lỗi; trong khi **Spring Boot auto-configuration khi bật listener retry** có thể dùng `RejectAndDontRequeueRecoverer` làm recoverer mặc định. Cần phân biệt **interceptor tự tạo** và **retry tự động do Spring Boot cấu hình**, kiểm tra cấu hình runtime và thử bằng một message lỗi vĩnh viễn.

## 12. Bốn trường hợp gây sai số lần retry

### 12.1. Message thiếu `messageId`

Producer không cấp ID, consumer bật stateful retry; tùy cấu hình, consumer dừng hoặc message bị reject. Không giải quyết bằng cách dùng `deliveryTag` làm ID. Bổ sung ID tại nguồn, hoặc chọn key generator lấy từ business event ID ổn định.

### 12.2. Message bị publish lại với ID mới

Producer có một sự kiện `evt-42` nhưng khi timeout tự tạo `evt-43` để publish lại. Stateful retry coi đây là key khác; consumer cũng khó deduplicate. Cần lưu `eventId` trước lần gửi đầu và dùng lại cho **cùng logical event**.

### 12.3. Consumer chuyển pod giữa các lần redelivery

Pod A đã thất bại hai lần; sau requeue, pod B nhận cùng `messageId` nhưng cache nội bộ của B chưa có context. Lịch sử retry có thể bắt đầu lại. Vì thế cần retry state bền vững nếu giới hạn attempt phải có hiệu lực xuyên pod/restart.

### 12.4. Recoverer nuốt lỗi

Một custom recoverer chỉ log và return có thể khiến container ACK message gốc. Nếu thông điệp cần được điều tra, phải lưu/cấp đường xử lý lỗi có kiểm chứng, hoặc throw exception phù hợp để broker thực hiện reject và dead-letter.

## 13. Retry interceptor không thay consumer idempotency

Cùng một event nghiệp vụ có thể được xử lý lại dù retry đã đúng, chẳng hạn khi database commit thành công nhưng ACK bị mất. Ví dụ:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Payment Consumer
    participant D as Database
    Q->>C: evt-42
    C->>D: BEGIN; apply evt-42; mark processed; COMMIT
    D-->>C: committed
    Note over C,Q: Kết nối đứt trước ACK
    Q->>C: redelivery evt-42
    C->>D: check processed_events(evt-42)
    D-->>C: already processed
    C-->>Q: ACK without duplicate side effect
```

Cơ chế phổ biến là lưu unique key `(consumer_name, event_id)` trong cùng transaction với cập nhật nghiệp vụ:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Pseudo-flow:

```text
BEGIN transaction
  INSERT (consumer_name, event_id)
    nếu conflict -> bỏ qua tác động nghiệp vụ trùng
  nếu mới -> thực hiện business UPDATE / INSERT
COMMIT
ACK delivery
```

Với API bên ngoài như thanh toán, SMS hoặc email, cần thêm idempotency key phía đích hay một quy trình lưu ý định và trạng thái kết quả; unique database record không thể tự rollback tác động bên ngoài đã xảy ra.

**Vai trò khác nhau:**

- `messageId`/`eventId`: giúp **nhận dạng message/sự kiện**.
- Stateful retry context: giúp **theo dõi nỗ lực xử lý** của cùng message trong một interceptor.
- Consumer idempotency: giúp **không lặp lại hiệu ứng nghiệp vụ** qua duplicate/redelivery.
- Publisher confirm và outbox: giúp **giảm nguy cơ mất message khi gửi**.

Không cơ chế nào trong các cơ chế trên một mình bảo đảm end-to-end exactly-once.

## 14. Retry, backoff và giới hạn luồng nghiệp vụ

Retry giúp vượt lỗi tạm thời nhưng cũng tạo thêm tải. Nếu một queue đang nhận 100 message/giây mà mỗi message lỗi bị thử bốn lần, downstream có thể nhận tới khoảng 400 lời gọi/giây trong thời gian lỗi, chưa tính redelivery ngoài interceptor.

Ví dụ ngân sách:

| Tham số | Giá trị khởi đầu để thử tải | Lưu ý |
| --- | --- | --- |
| Số attempt | 3–4 | Gồm lần xử lý đầu, theo semantics của version đang dùng |
| Backoff đầu | 500 ms | Cho lỗi tạm thời, cần đo theo SLO |
| Multiplier | 2 | Tăng khoảng chờ, tránh dồn tải |
| Max interval | 5 s | Giới hạn trì hoãn nội bộ |
| Prefetch/consumer | 2–10 | Cần đo cùng thời gian xử lý |
| DLQ | Có, được giám sát | Lưu lỗi hết retry và không xử lý im lặng |
| Idempotency | Theo `eventId` | Không giả định retry chỉ gọi business một lần |

Với lỗi HTTP `429`, đọc thông tin `Retry-After` nếu phù hợp; chỉ tăng concurrency có thể làm vấn đề nghiêm trọng hơn. Với lỗi dữ liệu vĩnh viễn, nên phân loại exception và đưa sang DLQ sớm thay vì lặp hết budget. Spring Retry hỗ trợ các `RetryPolicy` tinh chỉnh theo loại lỗi; nếu cần hơn cấu hình builder cơ bản, xây dựng policy riêng có kiểm thử.

### Backoff nội bộ và retry qua broker

- Stateless retry với backoff thường giữ một consumer trong quá trình thử lại.
- Stateful retry có rollback/redelivery, nhưng không đồng nghĩa broker cung cấp một **lịch trì hoãn bền vững**. Nếu broker requeue liên tục, vẫn có thể gây tải cao.
- Retry kéo dài phút/giờ nên dùng retry queue có TTL/DLX phù hợp, cơ chế delayed delivery hoặc scheduler/outbox có thời điểm retry bền vững.

Nếu muốn bảo đảm không quá tải, phải kiểm soát **concurrency**, **prefetch**, quota database và API bên cạnh số retry.

## 15. Theo dõi trạng thái và vận hành

Nên quan sát ít nhất:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `retry_attempt_total` theo listener và exception type | Đang thử lại bao nhiêu lần? |
| `retry_exhausted_total` | Bao nhiêu message hết ngân sách retry? |
| `listener_success_total` / `listener_failure_total` | Mức hoàn tất thực tế |
| `redelivered_total` và broker `redeliver` rate | Mức message được giao lại qua broker |
| `queue_messages_ready` / `messages_unacknowledged` | Backlog và số message chưa ACK |
| `dlq_depth`, tuổi message trong DLQ | Message lỗi có được xử lý sau đó không? |
| `downstream_429_5xx_total`, p95/p99 latency | Retry có đang làm downstream quá tải? |
| `idempotency_duplicate_total` | Có nhiều delivery cùng eventId được bỏ qua? |
| Consumer stopped/restarted events | Phát hiện trường hợp stateful thiếu ID dẫn đến consumer dừng |

Log nên chứa `eventId`/`messageId`, consumer name, exception class, retry attempt, routing key và queue, nhưng tránh lưu payload nhạy cảm. Không nên dùng chỉ `redelivered=true` để suy ra số lần đã xử lý: đây không phải retry counter.

Một cảnh báo thiết thực là **DLQ tăng và không có người xử lý**, cùng **oldest pending age** vượt SLA. Chỉ thấy queue size nhỏ có thể gây hiểu nhầm nếu nhiều message đã được giao và nằm ở trạng thái unacked.

## 16. Thực hành: so sánh hai kiểu retry

**Thiết lập:** có RabbitMQ local, một exchange `app.payment.events`, queue `app.payment.requested.q` và routing key `payment.requested`. Cấu hình consumer `AcknowledgeMode.AUTO` và exception có thể tái hiện trong business service; chuẩn bị DLX/DLQ nếu muốn xác minh reject.

### Kịch bản A — Stateless thành công ở attempt thứ ba

1. Cấu hình `retry.enabled=true`, `stateless=true`, `max-attempts=4` (Spring Boot 3.x).
2. Tạo listener cố ý throw lỗi tạm thời ở lần xử lý thứ nhất và thứ hai, thành công ở lần thứ ba.
3. Gửi message có `messageId=evt-A`.
4. Quan sát listener được gọi ba lần trong một chuỗi xử lý và container ACK khi thành công.
5. Kiểm tra số lần delivery/redelivery trên broker để phân biệt retry nội bộ với broker redelivery.

### Kịch bản B — Stateful retry có messageId

1. Đổi sang `stateless=false`, đảm bảo message có `messageId=evt-B`.
2. Thiết lập transaction phù hợp để thấy attempt thất bại được rollback trước lần thử tiếp.
3. Cố ý throw lỗi ở hai attempt đầu, thành công lần ba.
4. Quan sát redelivery của broker và cùng ID được dùng để nối retry context.
5. Kiểm tra business transaction không giữ trạng thái rollback-only qua lần thử mới.

### Kịch bản C — Message thiếu ID

1. Gửi message không có `messageId` vào queue sử dụng stateful retry.
2. Quan sát hành vi mặc định đối với consumer và thông tin lỗi.
3. Trong môi trường lab, cấu hình `statefulRetryFatalWithNullMessageId=false` trên listener container.
4. Thử lại để quan sát message bị reject và consumer tiếp tục chạy; xem message có tới DLQ hay bị loại theo topology.

### Kịch bản D — Hết retry và message không thể xử lý

1. Tạo một payload luôn gây lỗi xác thực.
2. Cấu hình `RejectAndDontRequeueRecoverer`, giới hạn attempt rõ ràng, và DLX/DLQ.
3. Xác minh message cuối cùng vào DLQ theo broker dead-letter.
4. Thay recoverer bằng `RepublishMessageRecoverer` trong một bài thử riêng, quan sát message lỗi được publish sang error exchange và message gốc không qua broker DLX nếu recoverer hoàn tất bình thường.
5. Kiểm tra message ID, error metadata và không có chu kỳ vô hạn.

### Kịch bản E — Nhiều instance/restart

1. Chạy hai consumer instance với stateful retry, mỗi instance có cache riêng.
2. Tạo lỗi tạm thời để message được requeue và có khả năng chuyển instance.
3. Quan sát số attempt trong log từng instance; không giả định tổng attempt được cộng chung xuyên pod.
4. Khởi động lại một instance giữa các lần thử, xem state cục bộ thay đổi thế nào.
5. Mô tả cách lưu retry state bền vững nếu nghiệp vụ cần giới hạn số lần trên toàn hệ thống.

### Tiêu chí đạt

- Người học chỉ rõ **điểm retry**: invocation nội bộ hay broker redelivery.
- Có **message ID ổn định** hoặc một key generator thật sự duy nhất cho stateful.
- Xác định được **đường đi sau khi hết retry**, bảo đảm message lỗi không mất im lặng khi nghiệp vụ yêu cầu lưu.
- Retry không tạo duplicate side effect nhờ idempotency.
- Hiểu rằng giới hạn attempt trong cache không phải quota bền vững xuyên instance/restart.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ stateless = không có retry context | Hiểu sai vì vẫn có context trong một invocation | Phân biệt phạm vi context và khả năng nối qua redelivery |
| Dùng stateless khi transaction ngoài đã rollback-only | Retry không cứu được giao dịch đã lỗi | Đổi ranh giới transaction hoặc dùng stateful phù hợp |
| Bật stateful nhưng message không có ID | Consumer có thể dừng hoặc message bị reject | Producer cấp ID; hoặc dùng key generator ổn định |
| Dùng `deliveryTag` làm key retry | Key thay đổi theo channel/delivery | Dùng `messageId` hoặc business event ID |
| Tạo ID mới ở mỗi lần publish lại | Mất tính liên kết và khó deduplicate | Giữ ID đã lưu từ đầu |
| Nghĩ stateful cache là bền vững qua restart | Budget retry bị reset | Lưu attempt tại kho bền vững nếu cần |
| Không khai báo recoverer hoặc recovery policy rõ ràng | Message có thể bị coi là xử lý xong hoặc requeue mãi | Quy định reject/DLX/republish, kiểm thử tận cùng |
| Không có DLX nhưng tin mọi message thất bại vào DLQ | Message có thể bị loại | Khai báo DLX và binding, quan sát thực tế |
| Republish recoverer thành công nhưng vẫn chờ broker DLX | Hiểu sai: original có thể được ACK | Kiểm tra đường đi của recoverer |
| Listener bắt exception và không throw | Retry interceptor không nhìn thấy lỗi | Throw lỗi phù hợp sau khi log/classify |
| Dùng retry thay cho idempotency | Side effect có thể lặp khi ACK thất lạc | Unique event ID và idempotent processing |
| Dùng retry vô hạn cho downstream quá tải | Quá tải lan truyền, backlog tăng | Backoff, circuit breaker, rate limit, DLQ |
| Xem Spring Boot 3/4 có cùng key `max-attempts` | Cấu hình có thể bị bỏ qua | Kiểm tra property metadata và phiên bản |
| Dùng retry của `RabbitTemplate` để sửa lỗi `@RabbitListener` | Sai tầng, không ảnh hưởng consumer | Cấu hình retry tại listener container |

## 18. Câu hỏi tự kiểm tra

1. Stateless retry có cần `messageId` để nhớ số attempt trong một lần delivery không? Vì sao?
2. Stateful retry nối retry context qua nhiều lần redelivery bằng dữ liệu nào?
3. Nêu trường hợp mà stateless retry không phù hợp vì transaction đã bị đánh dấu rollback-only.
4. Tại sao stateful retry không tự giới hạn được tổng attempts qua nhiều pod/restart?
5. Khác biệt giữa `messageId` và `deliveryTag` là gì?
6. Với `max-attempts: 4` trong Spring Boot 3.x, kể cả attempt đầu thì tối đa listener có bao nhiêu lần xử lý?
7. `RejectAndDontRequeueRecoverer` có tự tạo DLQ không?
8. Vì sao `RepublishMessageRecoverer` có thể không kích hoạt broker DLX cho message gốc?
9. Nếu broker ACK bị mất sau DB commit, điều gì xảy ra và idempotency giúp gì?
10. Khi nào nên chuyển từ retry interceptor ngắn hạn sang retry queue/scheduler bền vững?

## 19. Ghi nhớ

**Stateless retry** thử lại listener trong cùng một invocation và phù hợp khi transaction không bao ngoài interceptor hoặc mỗi attempt có transaction riêng. **Stateful retry** theo dõi cùng message qua những lần redelivery bằng `messageId` hoặc khóa ổn định, giúp phối hợp với rollback ở tầng cao hơn.

`messageId` có vai trò rất quan trọng nhưng **chưa phải bảo đảm xử lý đúng một lần**. ID phải duy nhất, ổn định, và đi cùng consumer idempotency. Trạng thái retry trong bộ nhớ không tự tồn tại qua restart hoặc đồng bộ giữa nhiều pod. Để xây dựng một hệ thống RabbitMQ đáng tin cậy, cần phối hợp retry policy có giới hạn, recovery rõ ràng, DLX/DLQ, ACK phù hợp, transaction đúng ranh giới, publisher confirms và theo dõi đầy đủ.

## Tài liệu tham khảo

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — RetryInterceptorBuilder Javadoc (3.2)](https://docs.spring.io/spring-amqp/docs/3.2.9/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.StatefulRetryInterceptorBuilder.html)
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot — RabbitMQ AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
