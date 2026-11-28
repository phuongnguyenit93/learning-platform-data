# Work queue cho tác vụ nền và phân chia người xử lý

> **Chương:** RPC và mẫu tích hợp  
> **Phạm vi:** Thiết kế hàng đợi công việc với RabbitMQ, producer và nhiều worker Java/Spring AMQP; phân phối tác vụ nền, điều chỉnh concurrency/prefetch, acknowledgement, xử lý lỗi, dead-letter, idempotency và giám sát.

## 1. Work queue giải quyết vấn đề gì?

Giả sử một trang thương mại điện tử nhận yêu cầu tạo báo cáo bán hàng. Việc truy vấn, tổng hợp và xuất file có thể kéo dài từ vài giây tới vài phút. Nếu HTTP request phải chờ xử lý toàn bộ, người dùng dễ gặp timeout, còn web server bị chiếm tài nguyên bởi công việc nặng.

Một giải pháp là **work queue** (hàng đợi công việc): tầng web ghi nhận một yêu cầu công việc, đưa thông báo vào RabbitMQ rồi phản hồi ngay rằng yêu cầu đã được tiếp nhận. Một hoặc nhiều worker riêng nhận message từ queue và thực hiện công việc ở phía sau.

```mermaid
flowchart LR
    U[Người dùng] -->|POST /reports| API[API Service]
    API --> DB[(Job Database)]
    API -->|publish jobId| X{Exchange}
    X --> Q[(report.jobs.q)]
    Q --> W1[Worker instance A]
    Q --> W2[Worker instance B]
    Q --> W3[Worker instance C]
    W1 --> S[(Result Storage)]
    W2 --> S
    W3 --> S
    API -->|202 Accepted + jobId| U
    U -->|GET /reports/jobs/jobId| API
```

Ở đây, **một job trong một queue được giao cho một consumer tại một thời điểm** theo cơ chế competing consumers; nó **không** được phát tới mọi worker như broadcast. Khi một worker nhận và ACK thành công, broker loại delivery đó khỏi queue. Nếu worker chết trước ACK, RabbitMQ có thể phát lại message cho một worker còn sống.

Work queue đặc biệt phù hợp với xử lý ảnh, gửi email theo lô, xuất báo cáo, đồng bộ dữ liệu, tính toán theo yêu cầu, xử lý file hay tác vụ vận hành có thể hoàn tất bất đồng bộ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt work queue với publish/subscribe, RPC và task scheduler.
- Thiết kế luồng producer → exchange → queue → nhiều worker, biết mỗi thành phần chịu trách nhiệm gì.
- Khai báo work queue trong Spring Boot với `Queue`, `DirectExchange`, `Binding` và `@RabbitListener`.
- Cấu hình **manual acknowledgement ở mức broker hoặc AUTO ở mức Spring**, queue durable, message persistent, prefetch và concurrency.
- Thiết kế retry, DLX/DLQ và idempotency cho lỗi tạm thời, lỗi vĩnh viễn, worker crash và message trùng.
- Đo backlog, tốc độ ACK, độ trễ xử lý và giới hạn tài nguyên nghiệp vụ trước khi tăng số worker.

## 2. Work queue khác các mẫu tích hợp khác thế nào?

| Mẫu | Mục đích | Phân phối message | Phản hồi thường gặp |
| --- | --- | --- | --- |
| **Work queue** | Phân chia công việc nền | Một queue; các worker cạnh tranh nhận delivery | Job ID; tra cứu trạng thái hoặc result event |
| Publish/subscribe | Phát cùng một sự kiện cho nhiều dịch vụ | Nhiều queue, mỗi dịch vụ có queue riêng | Không cần trả lời trực tiếp |
| Request/reply (RPC qua RabbitMQ) | Gửi yêu cầu và chờ kết quả tương quan | Request queue + reply destination/correlation ID | Reply message gắn correlation ID |
| Scheduled/delayed job | Xử lý sau một thời điểm hoặc độ trễ | Scheduler, TTL/DLX, delayed exchange hoặc cơ chế riêng | Job chạy sau thời điểm được lập lịch |

**Điểm cốt lõi:** Work queue cho phép **chia tải**, nhưng không bảo đảm trả kết quả ngay. Nếu API cần trả nội dung báo cáo, cách thực tế là trả `jobId` cùng trạng thái `PENDING`, để client theo dõi hoặc nhận thông báo khi job hoàn tất.

Không nên biến mỗi lần gọi HTTP thành một RPC chờ worker làm xong nếu thời gian xử lý không có giới hạn ngắn: khi đó nhiều ưu điểm của xử lý nền bị mất, request timeout và các luồng chờ có thể tăng.

### Competing consumers và broadcast

```mermaid
flowchart TB
    subgraph Work_Queue["Work queue: một queue dùng chung"]
      Q1[(tasks.q)] --> C1[Worker A]
      Q1 --> C2[Worker B]
      Q1 --> C3[Worker C]
    end
    subgraph Fanout["Pub/Sub: mỗi dịch vụ có queue riêng"]
      E{events.exchange} --> QA[(shipping.q)]
      E --> QB[(notifications.q)]
      QA --> WA[Shipping]
      QB --> WB[Notifications]
    end
```

Với work queue, các worker cạnh tranh cho **delivery khác nhau** của cùng queue. RabbitMQ không cam kết một message **chỉ được xử lý một lần trong mọi sự cố**: khi ACK bị mất hoặc consumer crash sau khi hoàn tất tác động nghiệp vụ, message có thể được nhận lại. Vì vậy cần idempotency.

## 3. Vai trò của từng thành phần

Một thiết kế work queue cơ bản gồm:

1. **Producer/submitter:** ghi nhận nhu cầu xử lý, tạo `jobId` duy nhất, tạo payload và publish.
2. **Exchange:** nhận message và định tuyến tới queue dựa vào binding.
3. **Queue:** lưu các job chưa được worker ACK, theo giới hạn và chính sách của broker.
4. **Worker/consumer:** nhận message, thực hiện nghiệp vụ và phản hồi ACK/NACK.
5. **Job store/result store:** lưu trạng thái job và kết quả; nếu nghiệp vụ cần theo dõi được qua restart, kho này nên bền vững.
6. **DLX/DLQ:** giữ message không xử lý được theo chính sách lỗi.
7. **Metrics/alerting:** theo dõi tồn đọng, thời gian xử lý, lỗi, retry và các worker đang hoạt động.

Các thành phần có thể nằm trong một hay nhiều ứng dụng. Production thường triển khai API và workers độc lập để scale theo hai loại tải khác nhau.

### Luồng trạng thái một job

```mermaid
stateDiagram-v2
    [*] --> PENDING: API ghi nhận job
    PENDING --> QUEUED: Publish được xác nhận
    QUEUED --> RUNNING: Worker bắt đầu xử lý
    RUNNING --> SUCCEEDED: Kết quả hoàn tất, ACK
    RUNNING --> RETRY_WAIT: Lỗi tạm thời
    RETRY_WAIT --> QUEUED: Hẹn giờ thử lại
    RUNNING --> FAILED: Lỗi vĩnh viễn / hết retry
    FAILED --> [*]: Kiểm tra / replay có kiểm soát
    SUCCEEDED --> [*]: Retention / cleanup
```

Đây là **trạng thái nghiệp vụ lưu ở job store**, không phải các trạng thái RabbitMQ tự cung cấp. RabbitMQ thường cho biết message `ready` hoặc `unacked`, nhưng không tự biết report đã xuất xong, có URL download chưa hay kết quả nghiệp vụ đã commit hay chưa.

## 4. Đặc điểm của phân chia người xử lý

RabbitMQ có thể phân phối các message đang chờ cho những consumer có khả năng nhận. Khi mọi thứ tương đối đồng đều, các tutorial thường minh họa phân phối xen kẽ giữa hai worker. Tuy nhiên **không nên coi round-robin là một bảo đảm cân bằng thời gian xử lý**.

Ví dụ:

| Job | Worker A | Worker B |
| --- | --- | --- |
| Job #1: chạy 5 giây | Nhận job #1 | — |
| Job #2: chạy 100 ms | — | Nhận job #2 |
| Job #3: chạy 100 ms | Có thể đã được cấp trước nếu còn prefetch credit | Có thể nhận khi còn credit |

Các yếu tố quyết định thực tế gồm:

- Consumer đã đăng ký và đang hoạt động hay chưa.
- Có còn credit nhận message theo **prefetch/QoS** hay không.
- Số message chưa ACK mà consumer đã nhận.
- ACK tới broker lúc nào.
- Queue type, priority, consumer priority, chính sách giới hạn và trạng thái connection.
- Thời gian xử lý từng job và số worker/pod đang chạy.

Một queue với ba consumer không có nghĩa ba bản sao của từng message được xử lý song song. Một message chỉ nên được một worker xử lý ở một thời điểm bình thường; **redelivery có thể khiến cùng business job được thử nhiều lần**.

## 5. Bắt đầu với RabbitMQ trong Spring Boot

Với Spring Boot 3.x, dùng `spring-boot-starter-amqp`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Để worker khởi động, cần RabbitMQ có exchange, queue và binding. Ví dụ sử dụng tên tài nguyên:

| Tài nguyên | Tên |
| --- | --- |
| Direct exchange công việc | `app.jobs.exchange` |
| Work queue | `app.report.jobs.q` |
| Routing key | `report.generate` |
| Dead-letter exchange | `app.jobs.dlx` |
| Dead-letter queue | `app.report.jobs.dlq` |
| Dead-letter routing key | `report.failed` |

Ví dụ `application.yml` cho local:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Một số điểm cần hiểu trước khi chạy:

- `guest/guest` thường chỉ dùng được từ localhost theo mặc định RabbitMQ; production cần tài khoản và quyền riêng.
- `acknowledge-mode: auto` trong **Spring AMQP** nghĩa container **ACK sau khi listener thành công**; không phải broker `autoAck=true`.
- `default-requeue-rejected: false` giúp lỗi không được xử lý đặc biệt bị reject không requeue, có thể vào DLQ nếu cấu hình DLX đúng. **Không bật tùy tiện** nếu chưa có đường xử lý lỗi.
- `publisher-confirm-type: correlated`, `publisher-returns: true` và `mandatory: true` bật cơ chế thu thập phản hồi broker; ứng dụng phải xử lý chúng, không tự động có bảo đảm bền vững chỉ vì bật flag.

## 6. Khai báo topology bằng Spring bean

Cấu hình sau tạo work queue bền vững và đường đi dead-letter cơ bản. Với ví dụ này, các loại exchange đều là direct để dễ xác định routing key.

```java
package com.example.jobs.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkQueueTopology {

    public static final String WORK_EXCHANGE = "app.jobs.exchange";
    public static final String WORK_QUEUE = "app.report.jobs.q";
    public static final String WORK_KEY = "report.generate";

    public static final String DLX = "app.jobs.dlx";
    public static final String DLQ = "app.report.jobs.dlq";
    public static final String DEAD_KEY = "report.failed";

    @Bean
    public DirectExchange jobsExchange() {
        return new DirectExchange(WORK_EXCHANGE, true, false);
    }

    @Bean
    public Queue reportJobsQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Binding reportJobsBinding(
            @Qualifier("reportJobsQueue") Queue queue,
            @Qualifier("jobsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(WORK_KEY);
    }

    @Bean
    public DirectExchange jobsDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    public Queue reportJobsDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    public Binding reportJobsDeadLetterBinding(
            @Qualifier("reportJobsDeadLetterQueue") Queue queue,
            @Qualifier("jobsDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

Trong cấu hình Spring Boot thông dụng, `RabbitAdmin` sẽ khai báo các `Queue`, `Exchange`, `Binding` này khi connection được thiết lập và auto-declaration được bật. Nếu các tài nguyên cùng tên đã tồn tại trên broker với thuộc tính khác, lệnh declare có thể bị từ chối (`PRECONDITION_FAILED`). Đặc biệt, với queue đã tồn tại, việc thêm các `x-arguments` cho DLX cần xem xét khả năng thay đổi; RabbitMQ **policy** thường phù hợp hơn để cấu hình DLX linh hoạt trong vận hành.

Một queue **durable** tồn tại qua restart theo cơ chế lưu trữ của broker, nhưng message vẫn cần phù hợp về delivery mode, publisher confirms và chính sách lưu để đáp ứng mục tiêu tin cậy. Với nhu cầu replication/HA, cân nhắc quorum queue ngay khi thiết kế topology; không đổi queue classic đang tồn tại thành quorum chỉ bằng việc sửa bean.

## 7. Producer: tạo job và gửi vào work queue

Trong ví dụ học tập, payload message chỉ là một **`jobId`**; dữ liệu đầu vào lớn và kết quả công việc đặt ở database hoặc object storage. Cách này tránh truyền file lớn vào broker và giúp worker truy xuất cùng một nguồn dữ liệu.

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReportJobPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ReportJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishExistingJob(String jobId) {
        rabbitTemplate.convertAndSend(
                WorkQueueTopology.WORK_EXCHANGE,
                WorkQueueTopology.WORK_KEY,
                jobId,
                message -> {
                    message.getMessageProperties().setMessageId(jobId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setHeader(
                            "jobType", "report.generate");
                    return message;
                });
    }
}
```

**Quan trọng:** tên method `publishExistingJob` nhắc rằng **job đã được ghi bền vững ở job store trước khi publish**. Đoạn code chỉ minh họa gọi `RabbitTemplate`, chưa phải một quy trình gửi không mất message. `convertAndSend` trả về bình thường không chứng minh broker đã nhận, định tuyến và lưu message.

Nếu API tạo bản ghi job trong database rồi publish trực tiếp, có khoảng lỗi giữa `COMMIT` và publish. Khi job là quan trọng, dùng **transactional outbox**:

1. Trong **cùng transaction database**, ghi job `PENDING` và outbox event chứa `jobId`.
2. Một outbox worker gửi message vào RabbitMQ, chờ publisher confirm và kiểm tra returned message.
3. Chỉ đánh dấu outbox event là đã gửi khi có bằng chứng phù hợp; khi chưa xác nhận, giữ lại để retry.
4. Nếu publish lại do confirm thất lạc, dùng **cùng `jobId`**; consumer phải chống duplicate.

```mermaid
sequenceDiagram
    participant U as HTTP Client
    participant A as API + Database
    participant O as Outbox Publisher
    participant R as RabbitMQ
    U->>A: POST /reports
    A->>A: COMMIT job + outbox record
    A-->>U: 202 Accepted, jobId
    O->>A: Đọc outbox PENDING
    O->>R: basic.publish jobId
    R-->>O: publisher confirm
    O->>A: Mark outbox SENT
```

Đối với request HTTP, `202 Accepted` thường phù hợp khi hệ thống **đã ghi nhận yêu cầu bền vững** nhưng kết quả công việc chưa sẵn sàng. API nên trả `jobId`, URL tra cứu trạng thái và thông tin người dùng có quyền xem job.

### Ví dụ response API

```json
{
  "jobId": "job-8b33",
  "status": "PENDING",
  "statusUrl": "/reports/jobs/job-8b33"
}
```

Response trên mô tả hợp đồng API; RabbitMQ không tự tạo endpoint `GET /reports/jobs/...`. Endpoint này phải được ứng dụng hiện thực dựa trên job store.

## 8. Worker với `@RabbitListener` và ACK sau khi hoàn tất

Spring AMQP cung cấp listener container để quản lý kết nối, consumer, ACK, error handling và concurrency. Với Spring `AcknowledgeMode.AUTO` và listener xử lý **đồng bộ**, ACK được gửi khi method kết thúc thành công.

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ReportJobWorker {

    private final ReportJobService reportJobService;

    public ReportJobWorker(ReportJobService reportJobService) {
        this.reportJobService = reportJobService;
    }

    @RabbitListener(queues = WorkQueueTopology.WORK_QUEUE)
    public void handle(String jobId) {
        reportJobService.process(jobId);
        // Kết thúc thành công -> listener container có thể ACK delivery.
        // Ném exception -> container áp dụng cấu hình xử lý lỗi.
    }
}
```

`ReportJobService` là service do ứng dụng triển khai, chịu trách nhiệm lấy input theo job ID, kiểm soát trạng thái, thực hiện công việc và ghi kết quả. Cần đảm bảo xử lý lại cùng job ID không tạo hiệu ứng sai.

**Không nuốt exception rồi return thành công** nếu job chưa thực sự xử lý xong. Khi đó container có thể ACK message, khiến broker không giao lại dù nghiệp vụ còn thất bại.

### Điều gì xảy ra khi worker chết?

1. Broker giao `job-8b33` cho worker A và đang chờ ACK.
2. A xử lý nửa chừng; process A chết hoặc connection bị đóng.
3. RabbitMQ nhận ra connection/channel không còn, trả message chưa ACK về trạng thái có thể giao lại (tùy tình trạng queue).
4. Worker B có thể nhận `job-8b33` và xử lý lại.
5. Nếu A đã kịp ghi kết quả trước khi ACK nhưng ACK bị mất, B vẫn có thể nhận lại; **idempotency** phải giải quyết trường hợp này.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Worker A
    participant B as Worker B
    participant D as Job Database
    Q->>A: delivery job-8b33
    A->>D: process + commit result
    Note over A,Q: A chết trước khi ACK tới broker
    Q->>B: redelivery job-8b33
    B->>D: Kiểm tra job-8b33 đã hoàn tất?
    D-->>B: SUCCEEDED
    B-->>Q: ACK, không làm lại side effect
```

Message chưa ACK được phát lại khi consumer/channel không còn **không có nghĩa** lần xử lý đầu chắc chắn chưa hoàn thành. Đó là lý do work queue quan trọng thường chọn **at-least-once + idempotent worker**.

## 9. ACK và NACK: chọn thời điểm hợp lý

RabbitMQ dùng consumer acknowledgements để quyết định khi nào một delivery đã được xử lý hoặc cần giao lại. Trong Spring AMQP, có ba chế độ chính:

| `AcknowledgeMode` trong Spring | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `AUTO` | Container ACK sau khi listener thành công | Phù hợp xử lý đồng bộ thông thường |
| `MANUAL` | Code gửi `basicAck` / `basicNack` | Chủ động quyết định xử lý delivery |
| `NONE` | Sử dụng broker auto-ack | Message có thể mất nếu worker chết sau khi broker giao |

Spring `AUTO` **không** đồng nghĩa AMQP `autoAck=true`. Với job nền cần tin cậy, `AUTO` hoặc `MANUAL` thường phù hợp hơn `NONE`.

### Khi nào dùng MANUAL ACK?

Nếu worker cần tự điều phối xử lý lỗi, có thể cấu hình `@RabbitListener(ackMode = "MANUAL")` hoặc đặt mode trên container factory:

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManuallyAcknowledgedWorker {

    private final ReportJobService service;

    public ManuallyAcknowledgedWorker(ReportJobService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = WorkQueueTopology.WORK_QUEUE,
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        String jobId = new String(
                message.getBody(),
                java.nio.charset.StandardCharsets.UTF_8);

        try {
            service.process(jobId);
        } catch (Exception businessError) {
            // Phải có DLX/DLQ hoặc chính sách giữ lỗi phù hợp.
            channel.basicNack(deliveryTag, false, false);
            return;
        }
        // Lỗi I/O khi ACK được xử lý ở tầng channel/connection,
        // tránh coi lỗi ACK như lỗi nghiệp vụ rồi gửi NACK lần nữa.
        channel.basicAck(deliveryTag, false);
    }
}
```

Đây là **phương án thay thế cho listener AUTO ở phần 8**. Không chạy đồng thời cả hai listener trên cùng queue trong lab nếu muốn quan sát rõ kết quả của một phương thức ACK. Mẫu MANUAL trên chuyển tất cả exception sang reject không requeue để minh họa; production cần phân loại lỗi tạm thời, lên lịch retry và bảo đảm message lỗi đến DLQ như thiết kế.

Các tham số:

- `basicAck(deliveryTag, false)`: ACK delivery có tag chỉ định trên chính channel đó.
- `basicNack(deliveryTag, false, true)`: từ chối và cho phép broker requeue; nếu dùng lặp vô hạn dễ tạo poison-message loop.
- `basicNack(deliveryTag, false, false)`: từ chối, không requeue; broker có thể dead-letter nếu queue có DLX.
- `deliveryTag` chỉ có ý nghĩa **trong phạm vi channel nhận delivery**, không phải job ID nghiệp vụ.

**Đừng ACK ngay khi mới nhận message.** Với AUTO, đừng đưa job sang một executor rồi return ngay nếu công việc chưa xong: container có thể ACK trước kết quả thật. Xử lý bất đồng bộ cần cơ chế theo dõi completion/ACK phù hợp với phiên bản Spring AMQP và không được dùng channel sai thread.

## 10. Durable queue, persistent message và publisher confirms

Ba yếu tố thường bị gộp chung nhưng có ý nghĩa khác nhau:

| Cơ chế | Bảo vệ điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| `durable=true` cho queue | Tài nguyên queue được giữ qua restart theo cơ chế broker | Không tự làm mọi message trở thành persistent |
| `deliveryMode=PERSISTENT` cho message | Yêu cầu cơ chế lưu persistent trên queue phù hợp | Producer đã chắc chắn gửi đến broker? |
| Publisher confirms | Broker xác nhận đã nhận trách nhiệm theo loại queue và đường publish | Worker đã hoàn thành nghiệp vụ? |
| Consumer ACK sau commit | Broker được báo xử lý delivery đã xong | Không tự ngăn duplicate nếu ACK bị thất lạc |

Muốn một job quan trọng không mất trong khoảng lỗi producer, broker và worker, cần thiết kế **cả đường gửi lẫn đường nhận**. Đối với trường hợp “broker đã lưu nhưng publisher confirm bị mất”, producer nên giữ event/job trong outbox và retry với cùng job ID; điều này có thể tạo duplicate và phải xử lý ở worker.

Khi dùng `mandatory=true`, publisher cần quan sát `basic.return`: message không có queue đích vẫn có thể được broker xác nhận ở cấp publisher. Không được đánh dấu job “đã vào work queue” chỉ vì publish không ném exception.

## 11. Prefetch và fair dispatch giữa workers

Với nhiều worker, một vấn đề hay gặp là broker giao trước quá nhiều message cho worker chậm. **Prefetch** giới hạn số delivery chưa ACK mà broker có thể cấp cho từng consumer.

```mermaid
sequenceDiagram
    participant Q as report.jobs.q
    participant A as Worker A (prefetch=1)
    participant B as Worker B (prefetch=1)
    Q->>A: job-1
    Q->>B: job-2
    Note over A: Đang làm job nặng
    B-->>Q: ACK job-2
    Q->>B: job-3
    B-->>Q: ACK job-3
    Q->>B: job-4
    Note over A: A vẫn đang bận job-1
```

Với `prefetch=1` và manual acknowledgement, mỗi consumer nhận tối đa một delivery chưa ACK (trong cách QoS thông dụng theo consumer). Worker nhanh hoàn thành và ACK sớm, nên có thể nhận thêm job trong khi worker chậm vẫn đang làm job cũ. Đây là cơ chế thường được gọi là **fair dispatch** trong tutorial.

Cấu hình Spring Boot:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 1
        acknowledge-mode: auto
```

| Workload | Prefetch khởi đầu để thử | Vì sao |
| --- | ---: | --- |
| Job nặng, thời gian khác nhau đáng kể | 1–3 | Giảm số job bị giữ tại worker chậm |
| Job I/O vừa phải | 5–20 | Cân bằng giảm round-trip và mức unacked |
| Job rất ngắn, tốc độ cao | 20–100, đo thực tế | Broker có thể cấp trước để tăng throughput |

Các mức trên chỉ là **điểm thử nghiệm**, không phải cấu hình tối ưu tuyệt đối. Tăng prefetch cho một listener xử lý đồng bộ không làm một consumer chạy nhiều invocation song song; nó chủ yếu tăng số delivery được buffer trước và số message ở trạng thái unacked.

### Ước lượng số message chưa ACK

Nếu có `C` consumer và `P` prefetch cho mỗi consumer, giới hạn unacked xấp xỉ:

```text
max_unacked ≈ C × P
```

Ví dụ 4 worker consumers và prefetch 20 có thể giữ khoảng 80 delivery chưa ACK. Đây không đồng nghĩa 80 tác vụ CPU đang chạy; với listener đồng bộ, số invocation thực chạy thường khoảng bốn.

Khi triển khai nhiều pod và nhiều listener container, phải nhân số consumer theo tổng deployment. Hãy theo dõi cả `messages_ready` và `messages_unacknowledged`: queue ready thấp nhưng unacked cao có thể nghĩa nhiều message đã được worker giữ, chứ không phải backlog đã được xử lý.

## 12. Concurrency và scale-out workers

Có hai cách mở rộng năng lực work queue:

1. **Tăng consumer trong một instance** qua `concurrency`/`max-concurrency` hoặc custom listener factory.
2. **Tăng số instance/pod** cùng tiêu thụ một queue.

Ví dụ cấu hình Simple listener container:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 8
        prefetch: 2
```

Trong SimpleMessageListenerContainer, số consumer có thể thay đổi từ mức ban đầu tới mức tối đa theo điều kiện hoạt động. Một listener khác có thể ghi đè bằng annotation `@RabbitListener(concurrency = "3-5")`. DirectMessageListenerContainer có mô hình `consumersPerQueue` riêng; đừng xem tất cả listener container có cùng cơ chế scale.

### Tính năng lực dựa trên thời gian xử lý

Một ước lượng đơn giản từ throughput mục tiêu:

```text
consumer_count ≈ arrival_rate × mean_processing_time
```

Ví dụ queue nhận trung bình 40 jobs/s và mỗi job xử lý 0,15 giây, hệ thống cần xấp xỉ `40 × 0,15 = 6` tác vụ đồng thời trong điều kiện ổn định và không có bottleneck khác. Nên dự phòng burst, p95/p99 latency, retry và thời gian job tải cao.

Nhưng nếu các job đều gọi một API chỉ hỗ trợ **4 request đồng thời**, tăng lên 20 consumer không làm API nhanh hơn; nó có thể tăng `429`, timeout và vòng retry. Concurrency phải phù hợp các giới hạn:

- CPU, memory và GC của worker.
- Connection pool database.
- Tốc độ và concurrent requests của API phụ thuộc.
- Số tác vụ ghi vào storage và giới hạn I/O.
- Số consumer/channel/connection RabbitMQ.
- Ngân sách retry và tốc độ xử lý những job bị lỗi.

### Giới hạn nghiệp vụ bằng semaphore

Nếu nhiều listener dùng cùng một downstream API, có thể dùng một semaphore chia sẻ trong JVM:

```java
package com.example.jobs.service;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;

@Component
public class ReportCapacityGuard {

    private final Semaphore permits = new Semaphore(4, true);

    public void run(CheckedAction action) throws Exception {
        permits.acquire();
        try {
            action.execute();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CheckedAction {
        void execute() throws Exception;
    }
}
```

Một consumer dùng `capacityGuard.run(() -> reportService.generate(jobId))` sẽ không vào vùng nặng khi bốn permit đang được sử dụng. Semaphore trong một pod **không phải giới hạn toàn cụm**; ba pod mỗi pod bốn permit vẫn có thể tạo 12 tác vụ đồng thời. Nếu downstream chỉ cho bốn request toàn cụm, cần phân bổ quota theo số pod hoặc dùng rate/concurrency limiter tập trung.

Cũng cần phân biệt **rate limit** (jobs/giây) và **concurrency limit** (số job chạy cùng lúc): semaphore chỉ kiểm soát số tác vụ đồng thời, không tự bảo đảm quota requests/giây.

## 13. Worker chết giữa chừng và trách nhiệm lưu trạng thái

Giả sử worker A được giao `job-21`, tạo file báo cáo thành công và ghi URL vào database, nhưng chết trước ACK. RabbitMQ giao lại message cho worker B. Nếu B luôn tạo file mới, có thể sinh hai file, hai email thông báo hoặc tăng số liệu báo cáo hai lần.

Để tránh lỗi này, mỗi job cần ID ổn định, và worker nên có **idempotency** ở nguồn lưu trạng thái:

| Trạng thái nghiệp vụ | Worker nhận message nên làm |
| --- | --- |
| `PENDING` | Cố gắng claim job theo transaction/lease |
| `RUNNING` nhưng có lease hợp lệ của worker khác | Không xử lý song song; chọn cơ chế delay/retry phù hợp |
| `RUNNING` nhưng lease đã hết hạn | Có thể tiếp quản sau khi kiểm tra kết quả cũ |
| `SUCCEEDED` | Không lặp tác động; ACK message trùng |
| `FAILED_RETRYABLE` | Xử lý theo lịch retry có kiểm soát |
| `FAILED_FINAL` | Đưa vào luồng điều tra/replay theo chính sách |

Không nên chỉ kiểm tra `status != SUCCEEDED` bằng một câu SELECT rồi chạy tác vụ: hai worker có thể đọc cùng trạng thái và cùng xử lý. Khi cần chống chạy song song, dùng **claim nguyên tử** (row lock, unique constraint, lease có hạn hoặc distributed lock phù hợp). Với job chạy lâu, lease có thể cần được gia hạn và cần cơ chế fencing/version để worker cũ không commit kết quả sau khi bị worker mới tiếp quản.

### Mẫu SQL cho nghiệp vụ ghi trong một transaction

```sql
-- Mỗi logical job có ID duy nhất.
CREATE TABLE jobs (
    job_id VARCHAR(80) PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    result_url TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ví dụ cập nhật nguyên tử cho một công việc ngắn.
BEGIN;

-- Khóa row cho job khi xử lý business state trong transaction.
SELECT status
FROM jobs
WHERE job_id = :job_id
FOR UPDATE;

-- Nếu status = 'SUCCEEDED', bỏ qua tác động và COMMIT.
-- Nếu chưa thành công, thực hiện cập nhật nghiệp vụ nội bộ transaction.

UPDATE jobs
SET status = 'SUCCEEDED', updated_at = now()
WHERE job_id = :job_id
  AND status <> 'SUCCEEDED';

COMMIT;
-- Listener chỉ return thành công sau khi transaction hoàn tất.
```

Đây là **mẫu ranh giới giao dịch**, không phải SQL workflow hoàn chỉnh cho job kéo dài nhiều phút. Không giữ một transaction database mở hàng phút chỉ để tạo báo cáo: nên claim bằng lease ngắn, thực hiện job ngoài transaction, rồi commit kết quả với điều kiện `lease_owner`/version còn hợp lệ.

Với hiệu ứng bên ngoài database (gửi mail, gọi API thanh toán, upload file), cần thêm idempotency key, tên file kết quả xác định theo job ID hoặc outbox, vì transaction DB không tự rollback được hành động ở hệ thống khác.

## 14. Retry và DLQ cho job thất bại

Phải tách **lỗi tạm thời** và **lỗi không thể khắc phục bằng retry cùng payload**.

| Lỗi | Hướng xử lý |
| --- | --- |
| Downstream timeout/`503` | Retry có giới hạn và backoff; giới hạn concurrent requests |
| Lỗi dữ liệu/job ID không tồn tại | Ghi nhận lỗi, DLQ/quarantine; tránh retry vô hạn |
| Quyền truy cập không đủ | Sửa credential/quyền rồi phát lại có kiểm soát |
| Worker crash | Broker có thể redeliver delivery chưa ACK; worker idempotent |
| Job chạy quá thời gian SLA | Hủy/timeout theo quy tắc nghiệp vụ, lưu trạng thái rõ ràng |
| Job duplicate | Bỏ qua side effect nếu đã hoàn tất, ACK |

Nếu Spring listener có `default-requeue-rejected=true` và exception tiếp tục thoát ra, poison message có thể bị requeue rồi xử lý thất bại vô hạn. Đừng coi prefetch thấp là cơ chế giới hạn retry: prefetch chỉ giới hạn số message **chưa ACK đồng thời**, không giới hạn số lần cùng message được giao lại qua thời gian.

### Tận dụng DLX

Trong cấu hình topology ở phần 6, queue công việc có:

```java
QueueBuilder.durable(WORK_QUEUE)
        .deadLetterExchange(DLX)
        .deadLetterRoutingKey(DEAD_KEY)
        .build();
```

Khi listener/recoverer quyết định reject với `requeue=false`, broker có thể dead-letter message sang `app.jobs.dlx` rồi vào `app.report.jobs.dlq`. Để thực tế an toàn, cần kiểm tra exchange, binding, quyền truy cập, queue type và broker policy.

**DLQ không tự retry có delay**. Nó là nơi giữ message thất bại để phân tích hoặc đưa qua quy trình replay. Với lỗi tạm thời, có thể dùng Spring Retry (stateless/stateful trong thời gian ngắn), retry queue kèm TTL/DLX, cơ chế delayed message hoặc scheduler với `nextAttemptAt` bền vững. Thiết kế cần có:

- Số lần retry tối đa hoặc thời hạn retry.
- Exponential backoff và jitter để tránh tất cả worker retry đồng thời.
- Thông tin lỗi đủ để điều tra nhưng không lộ secrets/PII.
- Luồng thông báo và cơ chế replay có kiểm tra quyền, deduplicate và rate limit.
- Không tạo vòng dead-letter/republish vô hạn không thể quan sát.

### Ranh giới của Spring Retry

Retry interceptor cho `@RabbitListener` thử lại **xử lý consumer**, không giải quyết những message chưa được producer publish thành công. Stateful retry của Spring thường dùng retry context cache phía ứng dụng để nhận diện message qua redelivery, nên cần `messageId` ổn định hoặc một message key generator tương đương. Cache mặc định không là bộ đếm retry bền vững xuyên pod/restart. Với job cần ngân sách retry toàn hệ thống, lưu `attempt_count` và `next_attempt_at` bền vững hoặc dùng cơ chế broker/ứng dụng đã được thiết kế cho mục tiêu đó.

## 15. Work queue không bảo đảm thứ tự hoàn tất

Một queue có thể giữ thứ tự enqueue trong một số điều kiện, nhưng với nhiều consumer, **thời điểm hoàn tất job có thể đảo**:

```text
Đến queue:    generate-report(A), update-report(A)
Worker 1:    generate-report(A)  -> chạy 5 giây
Worker 2:    update-report(A)    -> chạy 200 ms
Kết quả:     update-report(A) có thể hoàn tất trước generate-report(A)
```

Nếu các job cùng tài nguyên bắt buộc có thứ tự, xem xét:

- Partition queue theo khóa nghiệp vụ (`customerId`, `orderId`) để cùng khóa đi qua một luồng xử lý tuần tự.
- Lưu sequence/version và từ chối job cũ nếu trạng thái mới hơn đã được áp dụng.
- Giảm concurrency với workflow thực sự cần tuần tự.
- Dùng `x-single-active-consumer` khi muốn một consumer đang active tại một thời điểm cho **toàn queue**; lưu ý giới hạn throughput và không giải quyết mọi yêu cầu ordering nghiệp vụ khi có redelivery.

Mặc dù queue type và cấu hình có thể hỗ trợ tính năng thứ tự theo các điều kiện nhất định, **không nên suy ra thứ tự hiệu ứng nghiệp vụ chỉ từ thứ tự broker giao message**, nhất là khi có retries, message ưu tiên hoặc nhiều worker.

## 16. Khi nào nên tách nhiều work queue?

Một queue dùng chung phù hợp khi các công việc tương đối giống nhau, có cùng SLA, giới hạn tài nguyên và chính sách retry. Nếu gom mọi thứ vào một queue, một loại job dài có thể chiếm nhiều consumer và khiến job nhỏ chờ lâu (**head-of-line blocking**).

Ví dụ:

| Queue | Loại tác vụ | Chính sách gợi ý |
| --- | --- | --- |
| `report.jobs.q` | Xuất báo cáo vài phút | Prefetch nhỏ, concurrency vừa, timeout dài |
| `image.jobs.q` | Resize ảnh | Concurrency theo CPU, retry storage |
| `email.jobs.q` | Gửi email | Rate limit theo nhà cung cấp, DLQ |
| `critical.jobs.q` | Công việc có SLA ngắn | Resource pool riêng, theo dõi oldest message age |

Việc tách queue giúp scale worker theo tải thật của từng loại job, đặt rate limit/TTL/DLX phù hợp và tránh job lâu làm nghẽn nhóm công việc khẩn cấp. Tuy nhiên càng nhiều queue càng cần quản lý topology, permissions, metrics và chính sách triển khai rõ ràng.

**Không nên mặc định tạo một queue riêng cho mỗi job ID**: điều này thường tạo số lượng queue lớn, khó vận hành và không phù hợp nhu cầu worker pool thông thường. Dùng queue theo loại công việc hoặc theo một số partition hữu hạn.

## 17. Backpressure: chặn quá tải từ producer tới downstream

RabbitMQ tách tốc độ nhận yêu cầu khỏi tốc độ làm việc. Điều này hữu ích khi có traffic đột biến nhưng **backlog không thể tăng vô hạn**.

```mermaid
flowchart TD
    A[API submit rate] --> Q[(Work queue backlog)]
    Q --> C[Prefetch / Consumer concurrency]
    C --> B[Business service]
    B --> D[(Database connection pool)]
    B --> H[External API rate quota]
    D --> ACK[ACK khi hoàn thành]
    H --> ACK
    L[Job admission control / Rate limiter] -.-> A
    M[Metrics + Alerting] -.-> Q
    M -.-> B
```

Các mức bảo vệ nên xem xét:

| Tầng | Biện pháp | Mục đích |
| --- | --- | --- |
| API ingress | Quota theo user/tenant, từ chối khi quá tải có kiểm soát | Không nhận thêm job vượt năng lực cam kết |
| Job store | Unique `jobId`, trạng thái, retention, outbox | Phát lại được và quan sát tiến độ |
| RabbitMQ queue | Durable/quorum, giới hạn độ dài, chính sách overflow rõ | Quản lý tài nguyên broker |
| Consumer | Prefetch, concurrency, timeout | Giới hạn số delivery đang xử lý |
| Business workflow | Semaphore, DB pool, rate limiter | Bảo vệ hệ thống phụ thuộc |
| Failure path | DLQ, backoff, max attempts | Tránh retry storm |
| Operations | Dashboard, cảnh báo theo tuổi backlog | Phát hiện SLA bị vi phạm |

Cần hiểu tác động của queue max-length, TTL và overflow: một số chính sách **có thể loại bỏ message**. Nếu job không được mất, phải quyết định trước cách xử lý rejected publish, overflow hoặc job quá hạn; outbox/job store và cơ chế gửi lại phải thống nhất với bảo đảm nghiệp vụ.

## 18. Giám sát worker pool

Chỉ số trọng tâm không chỉ là “queue còn bao nhiêu message”, mà là **bao lâu job đã chờ và tỷ lệ hoàn tất thành công**.

| Chỉ số | Câu hỏi được trả lời |
| --- | --- |
| `messages_ready` | Bao nhiêu job còn chờ giao? |
| `messages_unacknowledged` | Bao nhiêu delivery đã giao nhưng chưa ACK? |
| `publish_rate`, `deliver_rate`, `ack_rate` | Công việc vào, được giao, hoàn tất nhanh đến đâu? |
| `redeliver_rate` | Có nhiều message phải giao lại không? |
| `consumer_count` | Bao nhiêu consumer đang hoạt động? |
| `job_wait_duration` p50/p95/p99 | Job đợi bao lâu trước khi worker bắt đầu? |
| `job_processing_duration` p50/p95/p99 | Tác vụ thực sự mất bao lâu? |
| `oldest_pending_job_age` | Job lâu nhất chưa hoàn tất có vượt SLA không? |
| `retry_count` và `dlq_depth` | Tỷ lệ lỗi/poison message có tăng không? |
| `worker_cpu`, `memory`, `db_pool_wait` | Nghẽn tài nguyên nằm ở đâu? |
| `downstream_429_5xx` | Tăng worker có đang làm downstream quá tải? |

Có thể sử dụng RabbitMQ Management/Prometheus exporter cùng Spring Boot Actuator/Micrometer; một số metric nghiệp vụ (`job_wait_duration`, `oldest_pending_job_age`) phải được ứng dụng tự instrument. Không giả định mọi tên metric minh họa đều là tên mặc định của RabbitMQ.

**Ví dụ phân tích:**

- `ready` cao, `unacked` thấp, worker CPU thấp: có thể thiếu consumer hoặc connection/routing không hoạt động.
- `unacked` cao, ACK rate thấp, DB pool wait cao: có thể bottleneck ở database, tăng consumer sẽ không giải quyết.
- `redeliver_rate` cao, DLQ tăng: có thể có poison message hoặc retry policy gây storm.
- `ready` giảm nhưng tuổi job pending vẫn cao: có thể có job “kẹt” trong worker hoặc job store chưa được cập nhật.

Mọi log job nên mang theo `jobId`, queue, attempt, worker instance, thời gian bắt đầu/kết thúc, trạng thái lỗi; không log toàn bộ payload bí mật hoặc URL cấp quyền tạm thời.

## 19. Một kịch bản thực hành đầy đủ

**Bối cảnh:** dịch vụ báo cáo nhận job kéo dài từ 0,5 tới 10 giây. Có hai worker instances cùng lắng nghe `app.report.jobs.q`. Job ID được lưu ở database và gửi vào queue; công việc trả kết quả là URL tải file.

### Giai đoạn A: chứng minh competing consumers

1. Khởi động RabbitMQ và ứng dụng Spring Boot với topology ở phần 6.
2. Chạy hai instance của worker, ví dụ với hai port ứng dụng khác nhau nhưng cùng queue.
3. Đặt prefetch 1, mỗi instance có một consumer để quan sát dễ dàng.
4. Gửi 20 job với các `jobId` duy nhất.
5. Ghi log jobId và instance xử lý; xác minh **một job bình thường chỉ được một worker xử lý thành công**.

Tổng số job do các worker hoàn thành phải bằng số job hợp lệ; không yêu cầu hai worker nhận đúng 10/10 vì phân phối phụ thuộc tốc độ và credit.

### Giai đoạn B: kiểm tra worker crash

1. Đặt worker A xử lý job có delay 10 giây.
2. Khi A đã nhận nhưng chưa ACK, tắt process A.
3. Quan sát `messages_unacknowledged` và message được worker khác nhận lại sau khi broker phát hiện connection đóng.
4. Xác nhận worker B dùng cùng `jobId`, cập nhật trạng thái đúng và ACK.
5. Lặp lại với tình huống A đã commit kết quả nhưng chưa ACK; kiểm tra B **không tạo lại kết quả trùng**.

### Giai đoạn C: kiểm tra prefetch và throughput

1. Đặt `prefetch=1` rồi ghi nhận ready, unacked, ACK rate và latency.
2. Đổi sang `prefetch=20` nhưng giữ một consumer/instance; quan sát tăng unacked có tương đương tăng số tác vụ đang chạy hay không.
3. Tăng concurrency từ 1 lên 4 consumer/instance; đo CPU, DB pool wait, API errors.
4. Chọn cấu hình dựa trên throughput **thành công**, p95 latency và quota downstream.

### Giai đoạn D: xử lý lỗi

1. Gửi một job thiếu dữ liệu bắt buộc.
2. Cho worker ném exception, không ACK như thành công.
3. Với `default-requeue-rejected=false` và topology DLX hợp lệ, xác minh message sang `app.report.jobs.dlq`.
4. Đưa thêm một lỗi tạm thời, cấu hình retry có backoff và số lần giới hạn; xác minh job có thể thành công sau lần thử tiếp.
5. Thử replay job lỗi sau khi sửa dữ liệu và theo dõi tránh duplicate.

### Giai đoạn E: submit đáng tin cậy

1. Ghi job và outbox event trong cùng transaction database.
2. Giả lập RabbitMQ tạm dừng khi API đã nhận job.
3. Khôi phục broker; xác minh outbox worker gửi lại job với ID cũ.
4. Mô phỏng publisher confirm thất lạc; xác minh publish lại cùng `jobId` không tạo hai kết quả nghiệp vụ.

### Tiêu chí hoàn thành

- API trả `202 + jobId` và trạng thái tồn tại được qua restart.
- Mỗi job hợp lệ có một kết quả cuối đúng, ngay cả nếu delivery được nhận lại.
- Nhiều worker chia tải từ **một queue**, và khi một worker chết message chưa ACK có thể được giao lại.
- Prefetch và concurrency được giải thích bằng số liệu ready/unacked/ACK rate.
- Message lỗi không tạo requeue loop vô hạn; DLQ và replay có kiểm soát.
- Broker không cần lưu payload lớn; dữ liệu đầu vào và kết quả có kho bền vững phù hợp.

## 20. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng chung một queue nhưng kỳ vọng mọi worker đều nhận mỗi event | Mất bản xử lý của các subscriber khác | Dùng queue riêng cho từng subscriber nếu mục tiêu là pub/sub |
| ACK trước khi job hoàn tất | Job có thể mất khi worker chết | AUTO sau xử lý đồng bộ hoặc MANUAL ACK đúng thời điểm |
| Listener submit vào executor rồi return với AUTO | ACK khi job thật chưa hoàn tất | Dùng cơ chế async completion/ACK đúng lifecycle |
| Không dùng message ID hoặc job ID ổn định | Khó chống duplicate khi redelivery | Lưu jobId trước publish và truyền nguyên vẹn |
| Queue durable nên nghĩ message không thể mất | Producer vẫn có cửa sổ lỗi | Persistent message, publisher confirms, outbox |
| Prefetch cao đồng nghĩa nhiều job chạy đồng thời | Nhiều unacked, không tăng throughput | Tăng concurrency theo capacity và đo đạc |
| Retry liên tục với `requeue=true` | Poison-message loop, downstream quá tải | Backoff, max attempts, DLQ |
| Tăng số pod mà không tính quota API/DB | Hết connection, nhiều `429` | Giới hạn theo toàn deployment |
| Giữ database transaction mở suốt job dài | Lock lâu, timeout, giảm throughput | Lease/claim ngắn và commit kết quả đúng version |
| Nghĩ FIFO queue bảo đảm thứ tự hoàn tất | Nhiều worker có thể hoàn tất khác thứ tự | Serialization theo business key / version check |
| Dùng một queue cho mọi job có SLA khác nhau | Job nặng gây chậm job nhẹ | Tách queue theo workload/SLA |
| Không theo dõi tuổi job | Job có thể kẹt dù queue ready nhỏ | Đo oldest pending age và job processing latency |
| Đồng nhất work queue với RPC chờ response | Request HTTP treo vì job dài | Trả 202 + jobId; result/status riêng |

## 21. Câu hỏi tự kiểm tra

1. Tại sao một queue với bốn worker thường không làm mỗi message được xử lý bốn lần?
2. Khi nào cần nhiều queue cùng bind vào một exchange thay vì nhiều worker cùng lắng nghe một queue?
3. `AcknowledgeMode.AUTO` của Spring AMQP khác AMQP auto-ack như thế nào?
4. Worker đã ghi kết quả vào DB rồi crash trước ACK. Worker nhận lại phải làm gì?
5. `prefetch=1` giúp phân phối tác vụ dài/ngắn như thế nào? Có luôn tối đa throughput không?
6. Nếu hai pod mỗi pod có năm consumer và prefetch 8, tổng unacked lý thuyết khoảng bao nhiêu?
7. Vì sao job tạo trong DB nhưng message chưa publish cần transactional outbox?
8. Khi nào message bị reject với `requeue=false` có thể vào DLQ? Khi nào nó có nguy cơ bị loại?
9. Tại sao một queue với nhiều consumer không bảo đảm thứ tự hoàn tất nghiệp vụ?
10. Khi số message `ready` thấp nhưng `unacked` và DB pool wait cao, nên kiểm tra gì trước khi tăng worker?
11. Khi nào nên trả `202 Accepted` và một `jobId`, thay vì chờ RPC response?
12. Vì sao semaphore trong từng pod không phải hạn mức xử lý toàn cụm?

## 22. Ghi nhớ

**Work queue** là mẫu tích hợp giúp **tách việc nhận yêu cầu khỏi xử lý nền** và **chia tải giữa nhiều worker** bằng cơ chế competing consumers. Với một queue, mỗi delivery bình thường đi tới một consumer, nhưng message có thể được giao lại khi chưa ACK; worker phải xử lý duplicate an toàn.

Để hệ thống RabbitMQ/Java/Spring AMQP vận hành tin cậy, kết hợp **queue durable và message persistent**, publisher confirms và lưu outbox khi cần, **ACK sau khi nghiệp vụ hoàn tất**, prefetch/concurrency theo capacity, retry có giới hạn, DLX/DLQ và job ID ổn định cho idempotency. Khi có nhiều worker, mục tiêu không chỉ tăng tốc mà còn giữ khả năng phục hồi khi worker chết, giảm backlog đúng SLA và bảo vệ database/API phụ thuộc.

## Tài liệu tham khảo

- [RabbitMQ tutorial — Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ tutorial — Work Queues (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-two-spring-amqp)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
