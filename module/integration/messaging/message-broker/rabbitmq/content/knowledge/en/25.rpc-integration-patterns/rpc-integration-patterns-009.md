# Luồng xử lý nhiều giai đoạn và chuyển thông điệp giữa các queue

## 1. Bài toán: một yêu cầu đi qua nhiều dịch vụ

Trong một hệ thống đặt hàng, một yêu cầu có thể phải đi qua các bước **kiểm tra đơn hàng → giữ tồn kho → hoàn tất quy trình**. Mỗi bước có thời gian xử lý, khả năng lỗi và nhu cầu mở rộng riêng. Nếu ghép tất cả thành một lời gọi RPC đồng bộ kéo dài, client phải chờ, các sự cố dễ lan truyền và rất khó tiếp tục từ bước đã hoàn thành khi một dịch vụ bị gián đoạn.

Một lựa chọn khác là **luồng xử lý nhiều giai đoạn qua RabbitMQ** (*multi-stage message workflow*). Mỗi giai đoạn nhận message từ queue của mình, xử lý nghiệp vụ và phát một message mới để kích hoạt giai đoạn tiếp theo. Các dịch vụ độc lập có thể tăng số consumer, retry hoặc đưa công việc lỗi sang dead-letter queue (DLQ) mà không giữ kết nối RPC chờ toàn bộ quy trình.

Bài này thuộc chương **RPC và mẫu tích hợp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, có mục tiêu xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ; hiểu exchange, queue, binding, routing và gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn sẽ có thể:

1. Giải thích cách một worker **chuyển công việc sang giai đoạn khác** thông qua publish mới, thay vì nghĩ RabbitMQ tự chuyển message từ queue này sang queue khác.
2. Thiết kế topology exchange, queue và binding cho một pipeline gồm ba bước độc lập.
3. Mang theo `workflowId`, `eventId`, `causationId`, phiên bản schema và metadata nhằm truy vết một yêu cầu xuyên các giai đoạn.
4. Viết ví dụ Spring Boot/Spring AMQP với ba `@RabbitListener`, mỗi listener phát thông điệp kích hoạt bước kế tiếp.
5. Nhận ra lỗ hổng độ tin cậy khi **publish bước kế tiếp rồi ACK bước hiện tại** và lựa chọn outbox, idempotency, publisher confirms hoặc cơ chế bù trừ phù hợp.
6. Thiết kế retry/DLX và giới hạn tải để tránh vòng lặp, mất thông điệp hoặc xử lý trùng.

## 2. Một queue không tự đẩy message sang queue khác

RabbitMQ định tuyến message **từ exchange tới queue** bằng binding và routing key. Khi consumer đọc message từ queue A, RabbitMQ không mặc nhiên biết giai đoạn tiếp theo là queue B. **Chính ứng dụng** phải quyết định kết quả xử lý và publish một message tiếp theo đến exchange/routing key phù hợp.

```mermaid
flowchart LR
    IN[API / Order Service] -->|workflow.validate| X{{Direct exchange<br/>workflow.steps.x}}
    X -->|workflow.validate| V[(workflow.validate.q)]
    X -->|workflow.reserve| R[(workflow.reserve.q)]
    X -->|workflow.finalize| F[(workflow.finalize.q)]
    V --> WV[Validation worker]
    WV -->|publish workflow.reserve| X
    R --> WR[Reservation worker]
    WR -->|publish workflow.finalize| X
    F --> WF[Finalization worker]
    WF --> DONE[(Workflow completed)]
```

Sơ đồ có ba **delivery ở ba queue**; worker tại mỗi bước nhận delivery của bước mình rồi tạo message **mới** cho bước sau. Không có một delivery tag dùng chung qua toàn bộ pipeline.

| Khái niệm | Thuộc RabbitMQ hay ứng dụng? | Tác dụng |
| --- | --- | --- |
| `Exchange`, `queue`, `binding`, `routingKey` | Broker và topology contract | Chọn queue nhận message của từng bước. |
| `basicAck` hoặc ACK từ listener container | Consumer xác nhận với broker | Hoàn tất **delivery tại queue hiện tại**; không xác nhận cả workflow. |
| `RabbitTemplate.convertAndSend(...)` | Ứng dụng Spring AMQP | Phát một message mới để kích hoạt bước khác. |
| `workflowId`, `stage`, `eventId` | Contract ứng dụng | Liên kết các message thuộc một quy trình và xác định bước cần xử lý. |
| Publisher confirms | Broker → publisher | Xác nhận publish ở mức broker, không chứng minh worker kế tiếp đã hoàn thành. |
| DLX/DLQ | Broker | Chuyển message thất bại khỏi queue đang xử lý theo chính sách. |

**Điểm cần nhớ:** Tên chương có chữ “RPC”, nhưng một pipeline nhiều giai đoạn **không nhất thiết là RPC**. Nếu caller không cần đợi kết quả tức thì, nên trả `workflowId` hoặc `jobId` rồi cung cấp endpoint tra trạng thái hoặc phát một event hoàn thành. Chỉ dùng request-reply với `replyTo`/`correlationId` nếu caller thật sự cần một response trong thời hạn rõ ràng.

## 3. Hai cách điều phối phổ biến

### 3.1. Choreography: mỗi bước tự phát sự kiện tiếp theo

Mỗi worker biết điều kiện hoàn thành và publish sự kiện cho bước sau. Ví dụ:

```text
OrderSubmitted -> OrderValidated -> InventoryReserved -> WorkflowCompleted
```

Ưu điểm là các service ít phụ thuộc vào một bộ điều phối trung tâm. Nhược điểm là **logic toàn quy trình bị phân tán**: khi có 10 giai đoạn, rẽ nhánh, retry hoặc bù trừ, rất khó nhìn từ một chỗ để biết quy trình đang ở đâu và ai chịu trách nhiệm kết thúc.

### 3.2. Orchestration: một coordinator quyết định bước tiếp theo

Một service điều phối giữ trạng thái workflow, phát command tới các queue, đợi sự kiện kết quả và quyết định bước kế tiếp hoặc hành động bù trừ. Mô hình này thuận lợi khi quy trình có trạng thái phức tạp, timeout và nhiều nhánh, nhưng coordinator phải đáng tin cậy và trạng thái cần được lưu bền vững.

| Tiêu chí | Choreography | Orchestration |
| --- | --- | --- |
| Ai chọn bước tiếp theo? | Worker sau khi xử lý một sự kiện. | Coordinator / state machine. |
| Trạng thái toàn cục | Cần tổng hợp từ event/store. | Thường nằm ở kho trạng thái của coordinator. |
| Độ phức tạp khi thêm nhánh | Dễ tăng coupling ngầm giữa các event. | Dễ biểu diễn hơn nếu state machine rõ. |
| Bù trừ khi một bước thất bại | Mỗi service phối hợp theo event contract. | Coordinator có thể chủ động phát command bù trừ. |
| Điểm nghẽn | Hệ thống phân tán, khó theo dõi. | Coordinator cần mở rộng và chịu lỗi tốt. |

Bài thực hành dưới đây dùng **choreography tuyến tính** để làm rõ cách chuyển message giữa các queue; phần cuối phân tích cách nâng lên orchestration hoặc Saga khi cần giao dịch nhiều bước.

## 4. Contract dữ liệu xuyên các giai đoạn

Không nên chỉ chuyển `orderId` rồi dựa vào log để đoán message nào thuộc workflow nào. Với hệ thống có retry, duplicate delivery, nhiều order đồng thời và nhiều phiên bản ứng dụng, cần một envelope tối thiểu:

```json
{
  "workflowId": "wf-73a1",
  "orderId": "order-1001",
  "stage": "RESERVE",
  "eventId": "wf-73a1:RESERVE",
  "causationId": "wf-73a1:VALIDATE",
  "schemaVersion": 1
}
```

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `workflowId` | ID ổn định của toàn bộ quy trình. | Dùng để tra trạng thái/tracing; giữ nguyên qua các giai đoạn. |
| `orderId` | Định danh đối tượng nghiệp vụ. | Không nhất thiết duy nhất cho mọi workflow của một order. |
| `stage` | Bước mà message hiện tại yêu cầu xử lý. | Kiểm tra khớp với queue/handler, tránh xử lý nhầm contract. |
| `eventId` | ID logic **của message ở giai đoạn này**. | Giúp idempotency; cùng một bước được phát lại phải giữ ID. |
| `causationId` | ID của message kích hoạt bước hiện tại. | Dựng chuỗi nguyên nhân khi phân tích lỗi. |
| `schemaVersion` | Phiên bản cấu trúc payload. | Phục vụ tương thích ngược và triển khai cuốn chiếu. |

Ví dụ tạo `eventId = workflowId + ":" + stage` chỉ đúng khi **mỗi stage xuất hiện tối đa một lần trong workflow tuyến tính**. Nếu một bước có thể được thực hiện nhiều lượt hợp lệ (vòng lặp phê duyệt, chia lô, tách nhánh), phải thêm `stepExecutionId` hoặc số lần thực hiện hợp lệ vào khóa idempotency; đừng gộp các lần thực thi hợp lệ thành duplicate.

Trong AMQP, có thể gắn `correlationId = workflowId`, `messageId = eventId` và header như `x-workflow-id` để thuận tiện quan sát. Broker **không sử dụng các ID này để chọn queue**; nó vẫn dùng exchange/routing key. `correlationId` dùng để truy vết workflow ở đây cũng không tự tạo cơ chế request-reply; nếu có RPC lồng trong quy trình, phải quản lý correlation của từng request/reply rõ ràng.

## 5. Topology và điểm dừng cho message lỗi

Chúng ta tạo:

- Direct exchange `workflow.steps.x`.
- Ba queue bền vững: `workflow.validate.q`, `workflow.reserve.q`, `workflow.finalize.q`.
- Ba binding tương ứng với `workflow.validate`, `workflow.reserve`, `workflow.finalize`.
- Dead-letter exchange `workflow.dlx` cùng terminal queue `workflow.failed.q`, nhận các delivery bị reject với `requeue=false`.

```mermaid
flowchart TB
    X{{workflow.steps.x}} -->|workflow.validate| V[(workflow.validate.q)]
    X -->|workflow.reserve| R[(workflow.reserve.q)]
    X -->|workflow.finalize| F[(workflow.finalize.q)]
    V -. reject / nack false .-> DX{{workflow.dlx}}
    R -. reject / nack false .-> DX
    F -. reject / nack false .-> DX
    DX -->|workflow.failed| D[(workflow.failed.q)]
    D --> H[Điều tra / redrive thủ công]
```

Không cấu hình `workflow.failed.q` tự chuyển về các queue chính. Như vậy poison message có **điểm dừng**, thay vì quay lại đúng worker luôn thất bại. Trong môi trường thật, DLX thường có thể được thiết lập bằng RabbitMQ policy và cần thống nhất quyền sở hữu topology. Queue quorum, TTL, queue length limit và dead-letter strategy phải được lựa chọn theo yêu cầu lưu trữ, broker version và hạ tầng vận hành.

## 6. Chuẩn bị dự án Spring Boot

Ví dụ dùng Java 17+, Spring Boot 3.x và Spring AMQP 3.x. Không chạy nhiều ứng dụng Java có component scan bao trùm các lớp demo cùng tên của những bài khác; hãy đặt trong package/project thực hành riêng `example.workflow`.

### 6.1. Dependency

Với Maven đã dùng Spring Boot parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

Hoặc Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("org.springframework.retry:spring-retry")
}
```

`spring-boot-starter-amqp` đưa `RabbitTemplate`, listener infrastructure và RabbitMQ Java Client vào dự án. `jackson-databind` cho phép `Jackson2JsonMessageConverter` ánh xạ body JSON thành Java record; điều này đặc biệt cần nếu dự án không có sẵn Jackson qua starter khác. `spring-retry` cung cấp hạ tầng cho cấu hình retry của listener ở phần kế tiếp. Phiên bản do Spring Boot BOM quản lý trong cấu hình ví dụ, không tự ghép một phiên bản không tương thích.

### 6.2. Cấu hình môi trường

File `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
```

Các credentials phải được cấp qua môi trường/secret manager. `localhost` chỉ đúng khi broker truy cập được từ môi trường chạy ứng dụng; container Docker/Kubernetes thường dùng service hostname. Port AMQP không TLS thường là `5672`; khi dùng TLS cần cấu hình TLS và listener phù hợp, thường là `5671`. Port HTTP quản trị `15672` không phải cổng AMQP.

Mặc định đặt `dynamic: false` để tránh vô tình tạo queue/exchange ở production. Trong **local/test được phép tự khai báo**, thêm `application-local.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true
```

Và kích hoạt `SPRING_PROFILES_ACTIVE=local` với một vhost/broker **riêng cho thực hành**. Không bật `local` cho production. Những queue ở ví dụ phải được provision trước ở staging/production; `@RabbitListener(queues=...)` không tự định nghĩa đầy đủ mọi exchange, queue và binding.

`acknowledge-mode: auto` trong Spring nghĩa là listener container thường ACK **sau khi handler thành công**, không phải broker tự ACK ngay lúc giao message. Retry trong ví dụ giới hạn **ba attempts cho một delivery**, gồm lần đầu. Khi xử lý cuối cùng vẫn thất bại, `default-requeue-rejected: false` giúp container reject không requeue để message có thể vào DLQ. Không lồng thêm `@Retryable` hay custom retry interceptor vô hạn cho cùng một handler.

## 7. Ví dụ triển khai pipeline ba bước

### 7.1. Record biểu diễn message

Tạo `src/main/java/example/workflow/WorkflowEvent.java`:

```java
package example.workflow;

public record WorkflowEvent(
        String workflowId,
        String orderId,
        String stage,
        String eventId,
        String causationId,
        int schemaVersion
) {
    public WorkflowEvent advanceTo(String nextStage) {
        return new WorkflowEvent(
                workflowId,
                orderId,
                nextStage,
                workflowId + ":" + nextStage,
                eventId,
                schemaVersion
        );
    }
}
```

`advanceTo()` tạo **message mới** cho bước kế tiếp và giữ `workflowId`. `eventId` được xác định theo stage để lần gửi lại cùng bước có cùng idempotency key. Với quy trình có vòng lặp/nhánh, công thức ID này phải được mở rộng như phần 4.

### 7.2. Khai báo exchange, queue, binding và DLQ

Tạo `src/main/java/example/workflow/LocalWorkflowTopology.java`:

```java
package example.workflow;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LocalWorkflowTopology {
    public static final String EXCHANGE = "workflow.steps.x";
    public static final String DLX = "workflow.dlx";
    public static final String VALIDATE_QUEUE = "workflow.validate.q";
    public static final String RESERVE_QUEUE = "workflow.reserve.q";
    public static final String FINALIZE_QUEUE = "workflow.finalize.q";
    public static final String FAILED_QUEUE = "workflow.failed.q";
    public static final String VALIDATE_KEY = "workflow.validate";
    public static final String RESERVE_KEY = "workflow.reserve";
    public static final String FINALIZE_KEY = "workflow.finalize";
    public static final String FAILED_KEY = "workflow.failed";

    @Bean
    public Declarables workflowDeclarations() {
        DirectExchange steps = new DirectExchange(EXCHANGE, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue validate = QueueBuilder.durable(VALIDATE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        Queue reserve = QueueBuilder.durable(RESERVE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        Queue finalizeQueue = QueueBuilder.durable(FINALIZE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        // Terminal DLQ: không có DLX đưa ngược về queue xử lý.
        Queue failed = QueueBuilder.durable(FAILED_QUEUE).build();

        return new Declarables(
                steps, dead,
                validate, reserve, finalizeQueue, failed,
                BindingBuilder.bind(validate).to(steps).with(VALIDATE_KEY),
                BindingBuilder.bind(reserve).to(steps).with(RESERVE_KEY),
                BindingBuilder.bind(finalizeQueue).to(steps).with(FINALIZE_KEY),
                BindingBuilder.bind(failed).to(dead).with(FAILED_KEY)
        );
    }
}
```

`Declarables` nhóm các đối tượng cần khai báo; `RabbitAdmin` có thể tìm và khai báo chúng khi auto declaration được bật trong môi trường local. Các queue thực tế nằm trên broker, không nằm trong `Declarables` của JVM. Nếu queue cùng tên đã tồn tại với `durable`, `x-queue-type`, DLX hoặc arguments khác không tương thích, broker có thể trả `PRECONDITION_FAILED`; thay đổi kiểu queue cần migration riêng, không sửa bằng redeclare.

### 7.3. JSON converter cho publisher và consumer

Tạo `src/main/java/example/workflow/WorkflowMessagingConfiguration.java`:

```java
package example.workflow;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkflowMessagingConfiguration {
    @Bean
    public MessageConverter messageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

Trong cấu hình auto-configuration Spring Boot 3.x điển hình, bean converter này được dùng cho `RabbitTemplate` và listener container mặc định. Nếu tự tạo `RabbitTemplate` hoặc `RabbitListenerContainerFactory`, cần kiểm tra converter đã được gắn vào cả phía gửi và nhận. Với nhiều ngôn ngữ/service, nên dùng JSON schema và logical type mapping ổn định thay vì phụ thuộc lâu dài vào tên package Java trong header `__TypeId__`.

### 7.4. Publisher phát message mở đầu hoặc chuyển giai đoạn

Tạo `src/main/java/example/workflow/WorkflowPublisher.java`:

```java
package example.workflow;

import java.util.UUID;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class WorkflowPublisher {
    private final RabbitTemplate rabbitTemplate;

    public WorkflowPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String start(String orderId) {
        String workflowId = UUID.randomUUID().toString();
        WorkflowEvent initial = new WorkflowEvent(
                workflowId, orderId, "VALIDATE",
                workflowId + ":VALIDATE", null, 1);
        publish(initial, LocalWorkflowTopology.VALIDATE_KEY);
        return workflowId;
    }

    public void publish(WorkflowEvent event, String routingKey) {
        rabbitTemplate.convertAndSend(
                LocalWorkflowTopology.EXCHANGE,
                routingKey,
                event,
                message -> {
                    message.getMessageProperties().setMessageId(event.eventId());
                    message.getMessageProperties().setCorrelationId(event.workflowId());
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setHeader(
                            "x-workflow-id", event.workflowId());
                    return message;
                }
        );
    }
}
```

`convertAndSend()` ở đây **chỉ phát message và trở về sau thao tác gửi của client**. Tuy đã bật `publisher-confirm-type: correlated` trong YAML, ví dụ chưa gắn `CorrelationData` và chưa chờ/ghi kết quả confirm từng lần publish. Bởi vậy **không được coi đoạn `publish(...)` này là một bước bàn giao công việc an toàn tuyệt đối**. Phần 8 sẽ phân tích chính xác lỗ hổng và cách xử lý ở production.

### 7.5. Ba listener xử lý và chuyển bước

Tạo `src/main/java/example/workflow/WorkflowStages.java`:

```java
package example.workflow;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkflowStages {
    private final WorkflowPublisher publisher;

    public WorkflowStages(WorkflowPublisher publisher) {
        this.publisher = publisher;
    }

    @RabbitListener(queues = LocalWorkflowTopology.VALIDATE_QUEUE)
    public void validate(WorkflowEvent event) {
        requireStage(event, "VALIDATE");
        requireOrderId(event);

        // Demo: đặt logic xác thực đơn hàng tại đây.
        System.out.println("Validated " + event.orderId());
        publisher.publish(event.advanceTo("RESERVE"),
                LocalWorkflowTopology.RESERVE_KEY);
    }

    @RabbitListener(queues = LocalWorkflowTopology.RESERVE_QUEUE)
    public void reserve(WorkflowEvent event) {
        requireStage(event, "RESERVE");

        // Demo: chưa gọi database giữ tồn kho thật.
        System.out.println("Reserved inventory for " + event.orderId());
        publisher.publish(event.advanceTo("FINALIZE"),
                LocalWorkflowTopology.FINALIZE_KEY);
    }

    @RabbitListener(queues = LocalWorkflowTopology.FINALIZE_QUEUE)
    public void finalizeWorkflow(WorkflowEvent event) {
        requireStage(event, "FINALIZE");

        // Demo: thực tế phải lưu trạng thái COMPLETED bền vững.
        System.out.println("Workflow completed: " + event.workflowId());
    }

    private static void requireStage(WorkflowEvent event, String expected) {
        if (!expected.equals(event.stage()) || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Invalid stage or schema version");
        }
    }

    private static void requireOrderId(WorkflowEvent event) {
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}
```

Với listener `AUTO` ack, Spring container ACK delivery sau khi method kết thúc thành công. Nếu method ném exception, retry và requeue/reject phụ thuộc cấu hình listener. Code chỉ log, chưa có database, transaction, idempotency store hoặc outbox; mục đích là minh họa **cách tạo một message mới để chuyển sang queue kế tiếp**.

### 7.6. Entry point và cách chạy thử

Tạo `src/main/java/example/workflow/WorkflowApplication.java`:

```java
package example.workflow;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class WorkflowApplication {
    public static void main(String[] args) {
        SpringApplication.run(WorkflowApplication.class, args);
    }
}
```

Chuẩn bị broker/vhost local, tạo credentials, bật profile `local`, khởi chạy ứng dụng. Từ endpoint dành cho dev hoặc integration test, gọi:

```java
String workflowId = workflowPublisher.start("order-1001");
System.out.println("Submitted workflow=" + workflowId);
```

Đoạn trên là lệnh minh họa trong thành phần có inject `WorkflowPublisher`, **không phải mã tự chạy trong `main()`**. Tránh tự động tạo workflow giả mỗi lần khởi động hoặc deploy service.

Khi broker có đủ binding và các listener hoạt động, log có thể xuất hiện:

```text
Validated order-1001
Reserved inventory for order-1001
Workflow completed: 7d72f4e9-... (UUID thực tế khác)
```

Mỗi giai đoạn chỉ bắt đầu sau khi message của nó đã được publish và giao tới queue tương ứng. Trong điều kiện redelivery hoặc chạy nhiều worker, có thể xuất hiện **log lặp**; không dựa vào số dòng log để chứng minh exactly-once. Kết quả từ API khởi tạo nên là `workflowId` và trạng thái `ACCEPTED/PENDING`, không trả `COMPLETED` ngay khi `start(...)` vừa chạy.

## 8. Vấn đề khó nhất: publish bước kế tiếp và ACK bước hiện tại

Giả sử worker vừa xử lý giai đoạn `VALIDATE`, phải phát message cho `RESERVE` và ACK delivery đã lấy từ `workflow.validate.q`. Hai thao tác thuộc **hai dòng xác nhận khác nhau**:

```mermaid
sequenceDiagram
    participant B as Broker
    participant V as Validation worker
    participant DB as Business DB

    B->>V: Delivery VALIDATE
    V->>DB: Ghi trạng thái VALIDATED
    V->>B: Publish RESERVE
    Note over V,B: Publish và ACK inbound không phải một transaction phân tán
    V-->>B: ACK delivery VALIDATE
```

Hai cửa sổ lỗi quan trọng:

| Thời điểm xảy ra sự cố | Khả năng | Hậu quả |
| --- | --- | --- |
| Worker ACK `VALIDATE` sau khi gọi `convertAndSend`, nhưng publish `RESERVE` chưa được broker xác nhận | Message tiếp theo có thể không đến broker. | **Mất bước**: validate đã ack nhưng reserve không được kích hoạt. |
| Broker đã nhận `RESERVE`, nhưng worker mất kết nối trước khi ACK `VALIDATE` đến broker | `VALIDATE` có thể được giao lại. | **Trùng bước**: một worker khác có thể publish thêm `RESERVE`. |
| DB commit thành công, worker chết trước khi publish `RESERVE` | Inbound được giao lại nếu chưa ACK, nhưng side effect trong DB đã xảy ra. | Cần idempotency và cơ chế phát tiếp an toàn. |

**Không có bảo đảm exactly-once chỉ bằng `RabbitTemplate.convertAndSend()` và `@RabbitListener` AUTO.** Ngay cả khi đợi publisher confirm ACK trước khi trả khỏi handler, vẫn tồn tại cửa sổ xác nhận publish đã đến broker nhưng ACK inbound chưa được broker nhận. Publisher confirm giảm bất định của **lần gửi**, không gộp ACK và publish thành một atomic operation.

### 8.1. Hướng xử lý đơn giản: publisher confirms + idempotency

Với workload nhỏ, worker có thể gửi với `CorrelationData`, đợi confirm cùng timeout, kiểm tra `ReturnedMessage` nếu dùng `mandatory` và returns, rồi mới kết thúc handler. Nếu broker không xác nhận, ném exception để listener retry có giới hạn. Đồng thời mọi handler phải **idempotent** theo `eventId`/khóa nghiệp vụ để xử lý redelivery.

Ví dụ phần gửi có chờ confirm (đoạn minh họa, sử dụng `RabbitTemplate` đã cấu hình correlated confirm và returns):

```java
CorrelationData correlation = new CorrelationData(
        java.util.UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        LocalWorkflowTopology.EXCHANGE,
        LocalWorkflowTopology.RESERVE_KEY,
        nextEvent,
        correlation
);

CorrelationData.Confirm confirm = correlation.getFuture()
        .get(10, java.util.concurrent.TimeUnit.SECONDS);

if (!confirm.isAck() || correlation.getReturned() != null) {
    throw new IllegalStateException("Next-stage publish not confirmed/routed");
}
```

Đoạn trên là **mảnh logic của một method**: cần khai báo/import `CorrelationData`, xác định `nextEvent`, xử lý `InterruptedException`/`ExecutionException`/`TimeoutException` và phân biệt outcome chưa rõ khi timeout. Dùng một `CorrelationData` mới cho mỗi attempt. Không chặn worker vô hạn; nếu dùng `future.get()` cần giới hạn concurrency vì listener thread đang chờ. `mandatory=true` và `publisher-returns=true` phải được bật đúng trên template/connection factory thì `getReturned()` mới hữu ích khi phát hiện unroutable message.

Giải pháp này **vẫn không tạo atomicity** giữa database, publish và ACK inbound. Với workflow quan trọng, nên dùng hướng dưới đây.

### 8.2. Hướng production: transactional outbox + consumer idempotency

Mô hình outbox ghi thay đổi nghiệp vụ và **ý định gửi bước kế tiếp** trong **cùng một transaction database**; một publisher nền sau đó gửi outbox record tới RabbitMQ và đánh dấu đã gửi **sau khi broker confirm**. Khi tiến trình chết, bản ghi outbox chưa hoàn tất vẫn còn để gửi lại.

```mermaid
flowchart TD
    IN[(Main queue)] --> CON[Stage consumer]
    CON --> TX[DB transaction]
    TX --> STATE[(Business state + processed_event_id)]
    TX --> OUT[(Outbox next-stage event)]
    CON --> ACK[ACK inbound sau commit]
    OUT --> RELAY[Outbox relay]
    RELAY -->|publish + confirm| EX{{workflow.steps.x}}
    EX --> NEXT[(Next-stage queue)]
```

Quy trình tối thiểu:

1. Consumer đọc event, lấy `eventId`; bắt đầu transaction DB.
2. Kiểm tra một khóa unique như `(consumer_name, eventId)` hoặc khóa xử lý nghiệp vụ phù hợp. Nếu đã xử lý, không thực hiện lại side effect.
3. Áp dụng thay đổi nghiệp vụ và chèn **một** outbox record cho `nextEvent.eventId` bằng thao tác idempotent trong cùng transaction.
4. Commit database. Sau đó container có thể ACK inbound. Nếu chết trước ACK, broker redeliver; bước kiểm tra unique ngăn ghi trùng.
5. Outbox relay gửi bản ghi chưa gửi tới exchange với routing key tương ứng, theo dõi publisher confirm/returns và retry có backoff. Chỉ đánh dấu outbox đã gửi khi có xác nhận mong đợi.
6. Nếu relay đã publish nhưng chết trước khi cập nhật outbox, nó có thể publish lại. Consumer của bước sau **cũng phải idempotent**.

Outbox giảm nguy cơ **mất bước sau DB commit** và giúp phục hồi khi tiến trình tắt đột ngột, nhưng **không đảm bảo exactly-once delivery**. Cần schema unique constraint, retry có giới hạn/quarantine, giám sát bản ghi tồn đọng và chính sách xử lý dữ liệu không hợp lệ.

### 8.3. Chuyển tiếp không có side effect DB thì sao?

Ngay cả một bước “chỉ tính toán rồi publish” vẫn có thể gặp lost/duplicate khi publish và ACK không nguyên tử. Có thể chấp nhận at-least-once cùng idempotent downstream trong bài toán ít rủi ro, hoặc lưu checkpoint/trạng thái chuyển bước để biết đã xử lý tới đâu. Không sử dụng một `ConcurrentHashMap` trong RAM làm bằng chứng bền vững rằng message đã được chuyển tiếp thành công.

## 9. Retry, DLQ và xử lý thất bại theo từng bước

Khác với một RPC ngắn, workflow có thể gặp lỗi ở các giai đoạn khác nhau. Không nên dùng một chính sách retry không giới hạn cho tất cả lỗi.

| Nhóm lỗi | Ví dụ | Phương án xử lý |
| --- | --- | --- |
| Tạm thời | Database timeout, network lỗi ngắn, API kho quá tải. | Retry ngắn với backoff; nếu còn lỗi, chuyển DLQ hoặc delayed retry với ngân sách hữu hạn. |
| Dữ liệu vĩnh viễn | `orderId` rỗng, schema version không hỗ trợ, stage không khớp. | Reject không requeue, đưa DLQ/quarantine; không retry nóng. |
| Lỗi publish bước sau | Broker chưa confirm, exchange/routing sai, mất kết nối. | Không ACK inbound như thành công khi chưa có cơ chế durable handoff; dùng confirm/outbox. |
| Đã làm side effect nhưng bị redeliver | ACK inbound bị mất hoặc relay gửi lại outbox. | Idempotency dựa trên event/step execution ID. |
| Giai đoạn cần hủy công việc trước | Giữ tồn kho xong nhưng thanh toán thất bại. | Saga/compensation có ghi trạng thái và retry bù trừ; không tự hoàn nguyên dữ liệu bằng cách xóa message. |

`default-requeue-rejected: false` kết hợp queue đã khai báo DLX giúp message lỗi chuyển tới `workflow.failed.q` khi container reject không requeue. Trong Spring listener `AUTO`, retry advice và error handler quyết định đường xử lý cuối; lỗi conversion có thể xảy ra trước business method, do đó không phải lúc nào handler cũng chạy đủ `max-attempts`.

**Không tự cấu hình DLQ để TTL rồi quay về queue nguồn vô hạn.** Một thông điệp sai schema sẽ lặp không có điểm dừng. Nếu cần retry trì hoãn, thiết kế retry queue/hẹn giờ có **retry budget được thực thi** và terminal DLQ. Header `x-death` của broker ghi lịch sử dead-letter, không phải số lần Spring Retry gọi lại handler trong cùng một delivery.

### Khi muốn xử lý lại một workflow đã thất bại

Trước khi redrive từ DLQ, operator hoặc quy trình tự động phải xác định:

1. Bước nào bị lỗi (queue nguồn/`stage`) và nguyên nhân thực tế.
2. Side effect của bước đó đã commit hay chưa; hệ thống idempotent ra sao.
3. Workflow còn được phép tiếp tục không; có quá deadline hoặc đã chuyển sang `CANCELLED` không.
4. Thông điệp có đúng schema/version hiện hành và quyền dữ liệu phù hợp không.
5. Số lần redrive tối đa là bao nhiêu; khi nào chuyển sang xử lý thủ công.

Không nên ACK bản DLQ chỉ vì đã gửi một tác vụ republish vào thread pool; nếu công cụ redrive cần bảo đảm bàn giao, chờ publisher confirm hoặc ghi durable command rồi mới xác nhận xóa message DLQ.

## 10. Thứ tự, song song và giới hạn tải

Nhiều queue giúp mở rộng từng giai đoạn theo nhu cầu. Nhưng **thứ tự xử lý nghiệp vụ không tự nhiên là thứ tự toàn workflow** nếu mỗi queue có nhiều consumer, message bị retry hoặc một workflow rẽ nhiều nhánh.

| Vấn đề | Ví dụ | Lựa chọn thiết kế |
| --- | --- | --- |
| Bước A chậm, B đang rảnh | Validation backlog lớn; reserve queue còn trống. | Tăng năng lực validation trong giới hạn database, không tăng vô hạn consumer. |
| Một message bị retry lâu | Consumer giữ delivery chưa ack, worker bận. | Prefetch phù hợp; retry ngắn nội bộ, retry dài qua queue/scheduler có budget. |
| Duplicate/out-of-order | `FINALIZE` tới khi chưa có trạng thái `RESERVED`. | State machine kiểm tra precondition; idempotency; bỏ qua/để chờ/retry có kiểm soát. |
| Mỗi workflow phải tuần tự | Hai lệnh cùng `orderId` có thể chạy đồng thời. | Phân vùng theo khóa, single-active-consumer khi thích hợp, optimistic locking/transaction và thiết kế trạng thái. |
| DLQ liên tục tăng | Nhiều message vĩnh viễn lỗi. | Cảnh báo theo tốc độ/depth/age, không tự redrive tất cả. |

Đo `messages_ready`, `messages_unacknowledged`, consumer count, throughput, thời gian xử lý từng giai đoạn, tuổi message và outbox lag. `prefetch=5` trong ví dụ là điểm bắt đầu để thử tải, không phải giá trị tối ưu cho mọi broker hay quy mô workload. Nếu một stage gọi dịch vụ downstream chậm, hãy áp dụng timeout, giới hạn thread/in-flight và circuit breaker/bulkhead phù hợp thay vì chỉ tăng concurrency.

### Tại sao phải kiểm tra trạng thái trước khi xử lý?

Xét trường hợp `workflowId=wf-73a1`: event `RESERVE` được giao hai lần do mất ACK. Nếu hai worker cùng cập nhật tồn kho mà không kiểm tra trạng thái hoặc khóa idempotency, tồn kho có thể bị trừ hai lần. Một state transition đáng tin cậy nên xác minh **trạng thái hiện tại + version**, cập nhật có điều kiện trong transaction và ghi nhận ID event đã xử lý.

Một workflow bị đánh dấu `CANCELLED` không nên tiếp tục chuyển sang `FINALIZE` chỉ vì còn message cũ trong queue. Sự kiện đến muộn cần được kiểm tra với trạng thái lưu trữ; broker không thể thay ứng dụng quyết định quy tắc nghiệp vụ này.

## 11. Kết quả cho caller: trả workflow ID, không giữ RPC chờ quá lâu

Nếu API nhận yêu cầu từ người dùng, một cách thiết kế dễ chịu lỗi là:

```text
POST /orders
  -> lưu yêu cầu + workflowId
  -> trả 202 Accepted { "workflowId": "wf-73a1" }

GET /workflows/wf-73a1
  -> { "status": "RESERVING" }

Khi hoàn thành:
  -> { "status": "COMPLETED" }
```

Đây là **mẫu contract**, không phải lệnh HTTP do bài này tạo sẵn. Phản hồi `202 Accepted` chỉ nghĩa yêu cầu đã được **chấp nhận theo cam kết của API**; nếu đã phát qua RabbitMQ nhưng chưa có broker confirm/outbox, cần cẩn trọng khi nói đã lưu bền vững. Trạng thái nên được lưu trong database hoặc workflow store, không được suy từ việc message không còn trong queue.

Nếu thật sự cần RPC request-reply, có thể dùng `replyTo` và `correlationId` cho yêu cầu cụ thể, nhưng không nên giữ reply queue/client future chờ một workflow mất hàng giờ. Khi kết quả có thể đến muộn, event hoàn thành, webhook hoặc polling theo `workflowId` thường phù hợp hơn. `correlationId` của một lời gọi RPC không thay thế `workflowId` bền vững của toàn quy trình.

## 12. Khi cần hoàn tác: Saga và compensation

Một workflow nhiều bước không phải một transaction ACID xuyên các service. Ví dụ:

1. Validation thành công.
2. Inventory reservation thành công.
3. Payment authorization thất bại và không thể retry tiếp.

Hệ thống có thể cần một command/event **ReleaseInventoryReservation** để bù trừ bước 2, sau đó đánh dấu workflow `FAILED` hoặc `CANCELLED`. Compensation là **nghiệp vụ mới**, không phải broker tự rollback message hay cơ sở dữ liệu của một service khác.

Các yêu cầu quan trọng của Saga:

- Mỗi bước và bước bù trừ đều **idempotent**; message có thể bị giao lại.
- Lưu trạng thái, thứ tự và quyết định bù trừ bền vững để khôi phục sau restart.
- Định nghĩa timeout cho bước đang chờ, chiến lược retry bù trừ và cách xử lý bù trừ thất bại.
- Phân biệt hành động có thể bù trừ (giải phóng tồn kho) với hành động không thể đảo ngược hoàn toàn (gửi email đã đến người dùng).
- Bảo đảm quan sát được nguyên nhân, workflow ID, event ID và hoạt động của từng service.

Khi quy trình có nhiều nhánh điều kiện hoặc compensation phức tạp, orchestration với một durable state machine có thể rõ ràng hơn choreography thuần. RabbitMQ cung cấp phương tiện chuyển thông điệp; **logic đúng của trạng thái và bù trừ vẫn thuộc ứng dụng**.

## 13. Kiểm thử luồng nhiều giai đoạn

Thực hiện trong vhost/broker test riêng, tránh sửa queue đang có dữ liệu production.

| Ca kiểm thử | Hành động | Kỳ vọng |
| --- | --- | --- |
| **T1 — Happy path** | Start workflow cho `order-1001`. | `VALIDATE` → `RESERVE` → `FINALIZE`; log cùng `workflowId`. |
| **T2 — Thiếu binding** | Trong vhost test, bỏ binding `workflow.reserve`. | Message tới bước sau không được định tuyến; cần returns/confirm hoặc outbox để phát hiện, không coi ACK inbound là thành công. |
| **T3 — Lỗi dữ liệu** | Gửi `orderId` rỗng tới queue validate. | Listener xử lý lỗi theo chính sách; sau số lần retry hữu hạn, đưa vào terminal DLQ. |
| **T4 — Restart giữa bước** | Tạm dừng worker sau khi stage xử lý nhưng trước ACK trong test fault injection. | Có thể redeliver; idempotency ngăn side effect lặp. |
| **T5 — Lặp message** | Publish hai bản có cùng `eventId` tại một stage. | Trong bản production có idempotency store, chỉ một side effect/transition được commit. |
| **T6 — Broker chậm** | Giảm tốc độ broker/downstream, quan sát prefetch/backlog. | Có cảnh báo độ trễ, giới hạn in-flight và không tăng thread vô hạn. |
| **T7 — Outbox relay restart** | Dừng relay sau publish nhưng trước đánh dấu `SENT`. | Khi restart có thể publish lại; consumer bước sau chống trùng. |
| **T8 — Redrive DLQ** | Chọn một message đã sửa lỗi và phát lại có kiểm soát. | Workflow chỉ tiếp tục nếu trạng thái cho phép; không hình thành vòng lặp vô hạn. |

### Lỗi thường gặp khi triển khai

| Triệu chứng | Khả năng cần kiểm tra | Biện pháp |
| --- | --- | --- |
| Bước `VALIDATE` xong nhưng không có `RESERVE` | Publish tiếp theo thất bại/không route, `convertAndSend()` chưa được confirm, worker ACK quá sớm. | Correlated confirms, mandatory returns, outbox và cảnh báo theo stage. |
| Một bước chạy hai lần | ACK bị mất, broker redelivery hoặc relay gửi lại. | Idempotency, unique constraint, state transition có điều kiện. |
| DLQ không có message lỗi | DLX/binding/vhost sai, chưa có quyền, lỗi bị nuốt và container ACK. | Kiểm tra topology, listener error handler, ack mode và broker logs. |
| Workflow không kết thúc dù các queue đều trống | Message thất lạc, state store lỗi hoặc bước cuối chưa ghi COMPLETED. | Durable workflow state, audit event/outbox và đối soát theo `workflowId`. |
| Message cũ làm hỏng trạng thái mới | Out-of-order/redelivery sau khi workflow cancelled. | Validate precondition và version mỗi transition, không tin stage trong payload là trạng thái hiện tại. |
| Khi deploy báo `PRECONDITION_FAILED` | Queue đã có loại/arguments khác, như classic vs quorum hoặc DLX. | Đồng thuận ownership và migration; không redeclare mù quáng. |

## 14. Checklist triển khai thực tế

- [ ] Mỗi stage có **queue, routing key, owner và schema** rõ ràng; không nhầm queue với exchange.
- [ ] Có `workflowId` để theo dõi toàn quy trình, `eventId` để chống trùng và `causationId` để truy nguyên bước trước.
- [ ] Mỗi handler kiểm tra stage/schema/state, chỉ chuyển bước khi các điều kiện nghiệp vụ đã thỏa.
- [ ] Handoff giữa bước hiện tại và bước kế tiếp có chiến lược độ tin cậy: confirm/returns, idempotency và, nếu cần, transactional outbox.
- [ ] Retry có giới hạn; khi thất bại có terminal DLQ/quarantine và công cụ redrive có kiểm soát.
- [ ] Không coi ACK một delivery là toàn bộ workflow đã hoàn thành, cũng không coi `publisher confirm ACK` là downstream xử lý thành công.
- [ ] Không tự động khai báo/sửa topology production ngoài quy trình; dùng user/vhost permissions tối thiểu, TLS và secret management.
- [ ] Giới hạn prefetch/concurrency/in-flight; giám sát backlog, thời gian từng stage, DLQ, outbox lag và tỷ lệ retry.
- [ ] Với các side effect cần hoàn tác, định nghĩa Saga/compensation idempotent và trạng thái bền vững.
- [ ] API trả `workflowId` để theo dõi các bước dài; không giữ một RPC reply future vô hạn.

## 15. Câu hỏi tự kiểm tra

1. Khi worker đọc một message từ queue A, RabbitMQ có tự chuyển message ấy sang queue B khi worker gọi `basicAck` không? Nếu không, ai phát message tiếp theo?
2. Vì sao `workflowId`, `eventId`, `causationId` có vai trò khác nhau? Khi retry cùng bước, ID nào nên ổn định?
3. Một handler gọi `convertAndSend` rồi trả về thành công dưới Spring `AUTO` ack có thể làm mất bước kế tiếp trong tình huống nào?
4. Tại sao chờ publisher confirm trước khi ACK inbound vẫn không tạo atomic transaction giữa hai queue và database?
5. Transactional outbox giảm nguy cơ gì? Vì sao vẫn cần idempotency ở consumer kế tiếp?
6. Nếu DLQ có TTL tự đưa poison message trở lại queue chính, điều gì xảy ra khi message vẫn lỗi vĩnh viễn?
7. Khi workflow chuyển sang `CANCELLED`, làm sao ngăn một message `FINALIZE` đến muộn thay đổi trạng thái thành `COMPLETED`?
8. Khi nào choreography phù hợp, khi nào nên có orchestration và Saga compensation?
9. Vì sao một API gọi workflow kéo dài nhiều phút thường nên trả `202 Accepted` kèm `workflowId` thay vì đợi RabbitMQ request-reply đến hết?

**Tiêu chí hoàn thành:** thiết kế được ba queue/giai đoạn gắn với exchange và binding, giải thích chính xác cách consumer publish message mới sang bước sau, chạy được ví dụ Spring AMQP, đọc được metadata xuyên bước và phân tích được cửa sổ lỗi giữa **xử lý nghiệp vụ → publish bước tiếp → ACK bước hiện tại**. Đồng thời, người học phải đề xuất được idempotency, outbox/confirm, retry/DLQ và kiểm soát trạng thái workflow để triển khai một chuỗi xử lý nhiều giai đoạn an toàn hơn với RabbitMQ.
