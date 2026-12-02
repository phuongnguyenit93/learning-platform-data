# Scatter-gather và theo dõi các phản hồi cùng yêu cầu

> **Chương:** RPC và mẫu tích hợp  
> **Phạm vi:** RabbitMQ với AMQP 0-9-1, Java/Spring Boot, Spring AMQP; xử lý một yêu cầu gửi tới nhiều dịch vụ và tập hợp nhiều phản hồi bất đồng bộ.

## 1. Bài toán và mục tiêu học tập

Một hệ thống báo giá cần trả về kết quả tổng hợp cho đơn hàng. Để tính một báo giá, ba dịch vụ độc lập cùng tham gia:

- **Shipping:** tính phí vận chuyển.
- **Tax:** tính thuế.
- **Risk:** đánh giá rủi ro giao dịch.

Nếu gọi các dịch vụ lần lượt, độ trễ có thể gần bằng tổng thời gian xử lý của chúng. Mẫu **scatter-gather** giúp gửi một yêu cầu tới nhiều bên xử lý song song (**scatter**) rồi thu các phản hồi thuộc **cùng yêu cầu** để đưa ra kết quả chung (**gather**).

Ví dụ: yêu cầu có mã `req-7` được gửi tới ba dịch vụ. Shipping phản hồi sau 80 ms, Risk sau 130 ms, Tax sau 500 ms. Aggregator phải biết ba phản hồi thuộc `req-7`, chờ đủ những dịch vụ bắt buộc hoặc hết thời hạn, rồi phát hành đúng **một kết quả tổng hợp** cho người gọi.

Sau bài này, bạn có thể:

1. Phân biệt **scatter-gather** với RPC một request–một reply và publish/subscribe thông thường.
2. Thiết kế exchange, queue, `replyTo`, `correlationId`, `responderId` và chính sách kết thúc một nhóm phản hồi.
3. Cài đặt aggregator với `RabbitTemplate`, `@RabbitListener`, `ConcurrentHashMap`, `CompletableFuture` và deadline.
4. Xử lý phản hồi thiếu, trùng, đến muộn, sai correlation và race giữa timeout với phản hồi cuối.
5. Đánh giá tác động của retry, acknowledgement, publisher confirm, scale nhiều replica và khôi phục sau restart.

## 2. Cách hoạt động và các thành phần

```mermaid
flowchart LR
    A["API / Quote orchestrator"] -->|"1 request, correlationId=req-7"| X{{"fanout: quote.requests"}}
    X --> Q1[("shipping.requests")]
    X --> Q2[("tax.requests")]
    X --> Q3[("risk.requests")]
    Q1 --> S["Shipping worker"]
    Q2 --> T["Tax worker"]
    Q3 --> R["Risk worker"]
    S -->|"replyTo + correlationId"| QR[("quote.replies.demo")]
    T -->|"replyTo + correlationId"| QR
    R -->|"replyTo + correlationId"| QR
    QR --> G["Reply collector / Aggregator"]
    G -->|"đủ điều kiện hoặc deadline"| A
```

Có hai đường di chuyển dữ liệu:

**Đường request:** Publisher gửi một message tới fanout exchange. RabbitMQ chuyển một **bản sao** vào mỗi queue đã bind. Mỗi dịch vụ nhận từ queue riêng của mình; nếu có ba replica cùng consume một queue của Shipping thì thông thường chỉ **một replica** xử lý mỗi delivery, chứ không phải cả ba đều tạo phản hồi.

**Đường reply:** Mỗi dịch vụ gửi một AMQP message phản hồi tới địa chỉ `replyTo` của request. Aggregator đọc queue phản hồi, tra `correlationId` để tìm nhóm cần cập nhật và dùng `responderId` để quyết định bên nào đã trả lời.

Một chuỗi thời gian minh họa:

```mermaid
sequenceDiagram
    participant C as Client / Aggregator
    participant X as RabbitMQ
    participant S as Shipping
    participant T as Tax
    participant R as Risk
    C->>X: publish request (corr=req-7, replyTo=quote.replies.demo)
    par Ba queue riêng
        X->>S: request req-7
        X->>T: request req-7
        X->>R: request req-7
    end
    S-->>X: reply (corr=req-7, responder=shipping)
    X-->>C: shipping result
    R-->>X: reply (corr=req-7, responder=risk)
    X-->>C: risk result
    T-->>X: reply (corr=req-7, responder=tax)
    X-->>C: tax result
    Note over C: Đủ ba responder duy nhất → hoàn thành
```

**Điểm cốt lõi:** Broker chỉ chuyển message theo exchange/binding/routing. RabbitMQ **không tự biết** yêu cầu nào đòi ba phản hồi, không tự đếm số dịch vụ bắt buộc và không tự gộp kết quả. Chính aggregator hoặc một framework tích hợp phải quản lý trạng thái đó.

## 3. Scatter-gather khác gì các mẫu gần giống?

| Mẫu | Ai được nhận request? | Bên gọi chờ điều gì? | Cách theo dõi |
| --- | --- | --- | --- |
| RPC thông thường | Một service xử lý một request | Thường một reply | Một correlation ID → một reply |
| Competing consumers | Nhiều replica cùng đọc **một queue** | Một worker trong nhóm xử lý mỗi delivery | Không tạo N phản hồi chỉ vì có N replica |
| Publish/subscribe | Nhiều subscriber được phát bản sao | Thường không chờ phản hồi | Event ID phục vụ xử lý độc lập |
| **Scatter-gather** | Nhiều service/queue cần tham gia | N phản hồi, tập bắt buộc, quorum hoặc deadline | Một correlation ID → một **nhóm phản hồi** |

Với Spring AMQP, `RabbitTemplate.sendAndReceive(...)`, `convertSendAndReceive(...)` và `AsyncRabbitTemplate` giải quyết request/reply thông dụng theo quan hệ **một yêu cầu – một phản hồi được tương quan**. Chúng không mặc nhiên tập hợp ba reply thành một danh sách. Nếu dùng cùng một request để gửi tới nhiều worker mà chờ bằng một lời gọi `convertSendAndReceive`, phản hồi đầu tiên có thể làm thao tác hoàn tất; các phản hồi sau không biến thành một aggregate.

Tương tự, `amq.rabbitmq.reply-to` (Direct Reply-to) được tối ưu cho RPC reply nhanh, có đặc tính delivery khác queue thường. Với nhiều reply, yêu cầu timeout và chính sách xử lý trễ rõ ràng, ví dụ này dùng **queue phản hồi có tên** và một listener chuyên thu thập.

Nếu có Spring Integration, bạn cũng có thể kết hợp `scatter-gather`, `Aggregator`, `CorrelationStrategy`, `ReleaseStrategy` và `MessageGroupStore`. Dù dùng framework đó hay tự viết, vẫn cần định nghĩa rõ số lượng/định danh responder mong đợi và chính sách cho reply thiếu hoặc đến trễ.

## 4. Hợp đồng request/reply: không chỉ có correlation ID

Cấu trúc hợp đồng đơn giản cho thí nghiệm:

| Field | Vị trí | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `correlationId` | AMQP message property | `req-7` | ID chung để **ghép các reply với một lần request** |
| `replyTo` | AMQP message property trên request | `quote.replies.demo` | Queue nơi worker gửi trả kết quả |
| `messageId` | AMQP message property | `req-7` / `reply-123` | ID của từng message để log và dedup ở tầng thích hợp |
| `responderId` | Header trên reply | `shipping` | Nhận diện dịch vụ tham gia; một dịch vụ được tính một lần |
| `deadlineEpochMs` | Header trên request | `...` | Thời điểm kết thúc yêu cầu; worker có thể bỏ xử lý quá hạn |
| Body | Payload | `order-42` / `shipping=45000` | Dữ liệu nghiệp vụ, phải có schema thống nhất |

Hai ID dễ nhầm:

- `correlationId` là khóa nhóm. **Cả ba reply** cho một request phải giữ **cùng** giá trị này.
- `messageId` có thể khác nhau ở mỗi reply. Nó không thay cho responder ID và cũng không đủ để đếm số dịch vụ đã phản hồi.

Trong hệ thống sản xuất, nên có body có version, ví dụ JSON chứa `requestId`, `responderId`, `status`, `amount`, `currency`, `errorCode` và `completedAt`. Đừng ghép chuỗi bằng ký tự phân cách nếu dữ liệu có thể chứa chính ký tự đó; ví dụ ở dưới dùng chuỗi ngắn để tập trung vào cơ chế AMQP.

**Bảo mật:** `replyTo` và các header do bên gửi/worker khai báo không tự có tính xác thực. Chỉ chấp nhận responder ID thuộc tập dự kiến, giới hạn quyền write vào reply queue, xác minh nguồn theo biên tin cậy; nếu một worker nhận request từ nguồn không tin cậy, cần giới hạn địa chỉ `replyTo` hợp lệ để tránh bị lợi dụng gửi dữ liệu ra ngoài.

## 5. Thiết kế khi nào nhóm phản hồi hoàn thành?

Đây là một **quyết định nghiệp vụ**, không phải thuộc tính tự có của RabbitMQ:

| Chính sách | Điều kiện release | Khi nên dùng |
| --- | --- | --- |
| All | Đủ **mọi responder bắt buộc** | Báo giá chỉ hợp lệ khi cả ba cấu phần được tính |
| Quorum | Nhận ít nhất K **responder duy nhất** | Quyết định tổng hợp có thể chấp nhận thiếu một số nguồn |
| Mandatory + optional | Có đủ tập bắt buộc; optional có thể trả trước deadline | Risk là bắt buộc, gợi ý bổ sung là tùy chọn |
| First successful | Một responder thành công hợp lệ là đủ | Nhiều nguồn thay thế cùng cung cấp một khả năng |
| Deadline/partial | Hết thời hạn, trả kết quả đã có và danh sách thiếu | UX ưu tiên giới hạn độ trễ |
| Deadline/error | Hết thời hạn nhưng không đủ bắt buộc → thất bại | Kết quả thiếu sẽ làm sai quyết định nghiệp vụ |

**Không dùng `replies.size() == 3` nếu chưa deduplicate theo `responderId`.** Nếu Shipping gửi cùng reply ba lần do redelivery, đó vẫn là **một responder**.

Mỗi request cần có thời hạn riêng, ví dụ 2,5 giây; không giữ vô hạn các entry trong `ConcurrentHashMap`. Hết hạn phải giải phóng state và tránh trả hai kết quả khi timeout trùng thời điểm reply cuối cùng đến.

## 6. Chuẩn bị dự án và topology RabbitMQ

Ví dụ dưới đây triển khai trong **một ứng dụng Spring Boot** để chạy thử; khi triển khai thật, các listener Shipping/Tax/Risk có thể nằm ở những service khác nhau. Yêu cầu Java 17+ và Spring AMQP AMQP 0-9-1. Với Spring Boot 3.x, dùng starter `org.springframework.boot:spring-boot-starter-amqp`; với dòng Spring Boot 4.x, chọn starter RabbitMQ đúng phiên bản (Boot 4.2+ là `spring-boot-starter-rabbitmq`).

Chạy broker phục vụ thực hành:

```bash
docker run -d --name rabbit-scatter-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Cổng AMQP là `5672`, Management UI là `http://localhost:15672`; tài khoản `guest/guest` chỉ dùng ở môi trường local. Ví dụ `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Định nghĩa một fanout exchange, ba queue nhận request và một queue gom reply. Lớp `QuoteTopology.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuoteTopology {
    public static final String REQUEST_EXCHANGE = "quote.requests";
    public static final String SHIPPING = "quote.req.shipping";
    public static final String TAX = "quote.req.tax";
    public static final String RISK = "quote.req.risk";
    public static final String REPLY_QUEUE = "quote.replies.demo";

    @Bean
    FanoutExchange quoteRequests() {
        return new FanoutExchange(REQUEST_EXCHANGE, true, false);
    }

    @Bean
    Queue shippingQueue() {
        return QueueBuilder.durable(SHIPPING).build();
    }

    @Bean
    Queue taxQueue() {
        return QueueBuilder.durable(TAX).build();
    }

    @Bean
    Queue riskQueue() {
        return QueueBuilder.durable(RISK).build();
    }

    @Bean
    Queue quoteReplyQueue() {
        return QueueBuilder.durable(REPLY_QUEUE).build();
    }

    @Bean
    Binding shippingBinding(
            @Qualifier("shippingQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }

    @Bean
    Binding taxBinding(
            @Qualifier("taxQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }

    @Bean
    Binding riskBinding(
            @Qualifier("riskQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }
}
```

Fanout exchange bỏ qua routing key. Một publish tới `quote.requests` sẽ được sao tới **mỗi queue đã bind**, chứ không bảo đảm mỗi service đã hoàn tất xử lý. Queue `quote.replies.demo` chỉ nhận phản hồi qua **default exchange** (`""`) với routing key bằng tên queue.

**Giới hạn của topology demo:** `quote.replies.demo` được dùng bởi **một instance aggregator** có state trong RAM. Nếu chạy hai instance aggregator cùng consume queue này, RabbitMQ có thể gửi reply tới instance không giữ correlation ID tương ứng; chúng sẽ đánh rơi reply như “unknown”. Mục 11 trình bày cách triển khai nhiều instance an toàn hơn.

## 7. Worker gửi phản hồi giữ nguyên correlation ID

Ba responder nhận request qua queue riêng rồi gửi reply về `replyTo`. Mọi reply cần sao chép `correlationId` và cung cấp `responderId`.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class QuoteResponders {
    private final RabbitTemplate rabbitTemplate;

    public QuoteResponders(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @RabbitListener(queues = QuoteTopology.SHIPPING)
    public void shipping(Message request) {
        reply(request, "shipping", "shipping=45000");
    }

    @RabbitListener(queues = QuoteTopology.TAX)
    public void tax(Message request) {
        reply(request, "tax", "tax=12000");
    }

    @RabbitListener(queues = QuoteTopology.RISK)
    public void risk(Message request) {
        reply(request, "risk", "risk=APPROVED");
    }

    private void reply(Message request, String responderId, String payload) {
        var props = request.getMessageProperties();
        String replyTo = props.getReplyTo();
        String correlationId = props.getCorrelationId();

        if (replyTo == null || correlationId == null) {
            throw new AmqpRejectAndDontRequeueException(
                    "Request lacks replyTo or correlationId");
        }

        // Với hệ thống thực: kiểm tra replyTo thuộc tập địa chỉ cho phép.
        rabbitTemplate.convertAndSend("", replyTo, payload, response -> {
            var p = response.getMessageProperties();
            p.setCorrelationId(correlationId);
            p.setHeader("responderId", responderId);
            return response;
        });
    }
}
```

Đây là dữ liệu **mô phỏng**; ba service thật sẽ có thuật toán, permission và runtime riêng. `@RabbitListener` ở chế độ `AUTO` ACK request khi method chạy thành công. Việc `convertAndSend` của reply trả về bình thường **không tự bảo đảm broker đã xác nhận reply**, vì publisher confirm có thể tới sau. Với phản hồi có giá trị cao, cần xử lý publisher confirm hoặc outbox trước khi coi công việc của responder hoàn tất.

**Vì sao worker không dùng `return "..."` của `@RabbitListener`?** Spring AMQP có hỗ trợ gửi reply tự động qua return value, phù hợp RPC một reply. Ở ví dụ này gửi bằng `RabbitTemplate` tường minh giúp thấy rõ `replyTo`, `correlationId` và `responderId`; tránh nhầm việc ba reply được Spring tự gộp lại.

## 8. Aggregator quản lý nhiều request đồng thời

### 8.1. Cấu trúc trạng thái

Một aggregator không được dùng biến toàn cục như `int repliesReceived` cho tất cả request. Nó cần một **nhóm trạng thái riêng** cho từng correlation ID:

```text
pending:
  req-7:
    expected = [shipping, tax, risk]
    replies = {shipping: "...", risk: "..."}
    deadline = T + 2500 ms
    future = chưa hoàn tất

  req-8:
    expected = [shipping, tax, risk]
    replies = {tax: "..."}
    deadline = T + 2500 ms
    future = chưa hoàn tất
```

Quy tắc xử lý một reply:

1. Lấy `correlationId` từ AMQP property; thiếu thì ghi metric và xử lý theo chính sách malformed reply.
2. Lấy `responderId`; chỉ chấp nhận nếu nằm trong tập expected của **request đó**.
3. Tìm nhóm pending theo `correlationId`; nếu đã kết thúc/không tồn tại, ghi nhận late/unknown rồi bỏ qua.
4. Nếu responder đã có reply, bỏ qua bản trùng; không tăng số lượng.
5. Nếu đủ điều kiện release, đóng nhóm đúng một lần và hoàn thành future.
6. Nếu deadline đến trước, trả kết quả partial hoặc lỗi theo hợp đồng và xóa state.

### 8.2. Scheduler dành cho deadline

Trong cấu hình `QuoteGathererConfig.java`:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuoteGathererConfig {
    @Bean(destroyMethod = "shutdown")
    ScheduledExecutorService quoteGatherScheduler() {
        return Executors.newScheduledThreadPool(2);
    }
}
```

Scheduler có nhiệm vụ dọn state quá hạn. `CompletableFuture.orTimeout(...)` có thể làm future hết hạn, nhưng **tự nó không xóa entry trong map**; cần lifecycle cleanup rõ ràng.

### 8.3. Dịch vụ gather dùng map theo correlation ID

`QuoteGatherer.java` — ví dụ tối thiểu có thể triển khai với Spring Boot, chính sách **all-or-partial-after-timeout**:

```java
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuoteGatherer {
    private static final Set<String> EXPECTED =
            Set.of("shipping", "tax", "risk");
    private static final long WAIT_MS = 2_500L;

    public record GatherResult(
            String correlationId,
            Map<String, String> replies,
            Set<String> missing,
            boolean timedOut) {}

    private static final class Pending {
        final Map<String, String> responses = new HashMap<>();
        final CompletableFuture<GatherResult> future =
                new CompletableFuture<>();
        ScheduledFuture<?> timeoutTask;
        boolean closed;
    }

    private final RabbitTemplate rabbitTemplate;
    private final ScheduledExecutorService scheduler;
    private final ConcurrentMap<String, Pending> pending =
            new ConcurrentHashMap<>();

    public QuoteGatherer(
            RabbitTemplate rabbitTemplate,
            ScheduledExecutorService scheduler) {
        this.rabbitTemplate = rabbitTemplate;
        this.scheduler = scheduler;
    }

    public CompletableFuture<GatherResult> requestQuote(String orderId) {
        String id = UUID.randomUUID().toString();
        long deadline = System.currentTimeMillis() + WAIT_MS;
        Pending bucket = new Pending();

        // Đăng ký trạng thái TRƯỚC khi publish để không bỏ lỡ reply nhanh.
        pending.put(id, bucket);
        try {
            bucket.timeoutTask = scheduler.schedule(
                    () -> expire(id, bucket), WAIT_MS, TimeUnit.MILLISECONDS);
            rabbitTemplate.convertAndSend(
                    QuoteTopology.REQUEST_EXCHANGE,
                    "",                  // fanout bỏ qua routing key
                    orderId,             // String payload cho demo
                    message -> {
                        var props = message.getMessageProperties();
                        props.setCorrelationId(id);
                        props.setReplyTo(QuoteTopology.REPLY_QUEUE);
                        props.setMessageId(id);
                        props.setHeader("deadlineEpochMs", deadline);
                        return message;
                    });
        } catch (RuntimeException ex) {
            failRequest(id, bucket, ex);
        }

        return bucket.future;
    }

    // Được gọi bởi listener của queue phản hồi.
    public void acceptReply(Message reply) {
        String id = reply.getMessageProperties().getCorrelationId();
        Object header = reply.getMessageProperties()
                .getHeaders().get("responderId");

        if (id == null || !(header instanceof String responder)
                || !EXPECTED.contains(responder)) {
            // Malformed / unauthorized reply: ghi metric và ACK hoặc cách ly.
            return;
        }

        Pending bucket = pending.get(id);
        if (bucket == null) {
            // Reply đến trễ, correlation lạ hoặc request đã hết hạn.
            return;
        }

        String payload = new String(reply.getBody(), StandardCharsets.UTF_8);
        GatherResult completed = null;

        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            if (bucket.responses.putIfAbsent(responder, payload) != null) {
                return; // Cùng responder đã được tính.
            }

            if (bucket.responses.size() == EXPECTED.size()) {
                bucket.closed = true;
                pending.remove(id, bucket);
                bucket.timeoutTask.cancel(false);
                completed = snapshot(id, bucket, false);
            }
        }

        if (completed != null) {
            bucket.future.complete(completed);
        }
    }

    private void expire(String id, Pending bucket) {
        GatherResult partial;
        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            bucket.closed = true;
            pending.remove(id, bucket);
            partial = snapshot(id, bucket, true);
        }
        bucket.future.complete(partial);
    }

    private void failRequest(
            String id, Pending bucket, RuntimeException cause) {
        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            bucket.closed = true;
            pending.remove(id, bucket);
            if (bucket.timeoutTask != null) {
                bucket.timeoutTask.cancel(false);
            }
        }
        bucket.future.completeExceptionally(cause);
    }

    private GatherResult snapshot(
            String id, Pending bucket, boolean timedOut) {
        Set<String> missing = new HashSet<>(EXPECTED);
        missing.removeAll(bucket.responses.keySet());
        return new GatherResult(
                id, Map.copyOf(bucket.responses),
                Set.copyOf(missing), timedOut);
    }
}
```

**Vì sao dùng cả `ConcurrentHashMap` và `synchronized (bucket)`?** Map ngoài bảo đảm tìm/đăng ký các request đồng thời, còn lock riêng cho từng request bảo đảm phản hồi cuối và timer **không thể cùng đóng một bucket**. Nếu không có bước nguyên tử này, hai thread có thể đều nhìn thấy nhóm đủ điều kiện và phát hai kết quả. `Map.copyOf` tạo snapshot bất biến để callback khác không còn sửa dữ liệu đã trả cho người gọi.

Ví dụ này dùng deadline tương đối tính ở phía aggregator. Header `deadlineEpochMs` để worker tham khảo; **TTL trên queue không thay thế deadline ứng dụng**, vì TTL chủ yếu kiểm soát message đang đợi trong broker, không dừng một worker đã nhận request và đang xử lý. Ở production, cần xét chênh lệch đồng hồ giữa service, clock skew, network delay và ngân sách thời gian của API đầu vào.

**Giới hạn demo:** State chỉ nằm trong RAM; ứng dụng restart sẽ mất những request đang đợi. Mã chưa giới hạn số pending tối đa, chưa lưu durable correlation state, chưa xử lý publisher confirm/return bất đồng bộ và chưa có DLQ/metric. Các chức năng đó được phân tích ở các mục tiếp theo.

### 8.4. Listener tập hợp reply

`QuoteReplyListener.java`:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuoteReplyListener {
    private final QuoteGatherer gatherer;

    public QuoteReplyListener(QuoteGatherer gatherer) {
        this.gatherer = gatherer;
    }

    @RabbitListener(queues = QuoteTopology.REPLY_QUEUE)
    public void onReply(Message message) {
        gatherer.acceptReply(message);
    }
}
```

Listener này nhận **tất cả reply** thuộc mọi request trong instance demo. Khi `acceptReply` trở về bình thường, container với `AcknowledgeMode.AUTO` ACK delivery. Việc bỏ qua reply không rõ correlation, quá hạn hoặc trùng là quyết định có chủ đích cho **demo**; môi trường thực cần đếm metric, có thể lưu audit hoặc đưa malformed reply vào nơi cách ly theo chính sách. Không nên ném lỗi rồi requeue vô hạn đối với phản hồi đã quá hạn.

### 8.5. Gọi thử từ một runner

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ScatterGatherDemo {
    @Bean
    ApplicationRunner demoScatterGather(QuoteGatherer gatherer) {
        return args -> gatherer.requestQuote("order-42")
                .thenAccept(result -> System.out.println(result));
    }
}
```

Khi ba listener cùng hoạt động và trả lời kịp thời, dự kiến nhận một `GatherResult` có ba key `shipping`, `tax`, `risk`; `missing` rỗng, `timedOut=false`. Thứ tự các reply **không được bảo đảm**, vì vậy dùng map theo responder thay vì phụ thuộc thứ tự nhận.

Lớp ví dụ nằm trong cùng package hoặc khai báo `package`/`import` tương ứng cấu trúc dự án. Không cần REST endpoint để chạy thí nghiệm.

## 9. Diễn giải các tình huống lỗi

### 9.1. Thiếu phản hồi và deadline

Nếu Shipping và Risk về sau 100 ms, Tax bị treo đến 4 giây, aggregator không thể chờ vô hạn chỉ vì expected có ba phần tử. Sau 2,5 giây, nó trả:

```json
{
  "correlationId": "req-7",
  "replies": {
    "shipping": "shipping=45000",
    "risk": "risk=APPROVED"
  },
  "missing": ["tax"],
  "timedOut": true
}
```

Đây là **ví dụ cấu trúc**; `GatherResult` thực tế tạo UUID ngẫu nhiên và tập `missing` không có thứ tự cố định. Ứng dụng đầu cuối phải quyết định trả HTTP 206/202/504, dùng fallback, hay báo “chưa thể báo giá” tùy hợp đồng. Chỉ vì đã nhận 2/3 phản hồi không có nghĩa kết quả đủ hợp lệ nếu Risk hoặc Tax là bắt buộc.

### 9.2. Một responder gửi reply hai lần

```text
req-7:
  shipping trả lần 1 -> thêm shipping
  shipping trả lần 2 -> thấy responderId=shipping đã có, bỏ qua
  risk trả              -> thêm risk
  tax trả               -> thêm tax, hoàn thành

unique responder count = 3
raw reply message count = 4
```

Duplicate có thể xuất hiện khi worker gửi reply thành công nhưng crash **trước khi ACK request**, khiến broker redeliver request và worker gửi reply lần nữa. Vì vậy cả responder lẫn aggregator nên idempotent. Trong ví dụ, aggregator giữ reply đầu tiên; nếu các phiên bản phản hồi của một responder có thể khác nhau, phải xây dựng chính sách version/sequence hợp lệ thay vì luôn lấy bản đầu tiên.

### 9.3. Reply đến muộn

Khi timer đã xóa `pending[req-7]`, Tax trả về. Collector không tìm được nhóm và bỏ qua, rồi ACK message. Điều này tránh hồi sinh nhóm cũ làm kết quả bị trả lần thứ hai. Nếu cần lưu lịch sử/kết quả muộn, ghi vào audit hoặc database tách biệt; **đừng tự tạo lại nhóm chỉ vì nhận một reply lạ**.

### 9.4. Sai correlation hoặc responder ID

Một reply có `correlationId=req-8` không được tính cho `req-7`, cho dù payload có cùng `orderId`. Một reply có `responderId=shipping` trong tập expected `{shipping,tax,risk}` được tính tối đa một lần. Một reply tự nhận là `unknown-service` phải bị cách ly hoặc bỏ qua theo chính sách.

Nếu hệ thống nhận từ nhiều tenant, chỉ mỗi correlation ID có thể chưa đủ: cần kiểm tra tenant/account, reply destination và quyền của người gửi để tránh trộn dữ liệu xuyên miền tin cậy.

### 9.5. Timer chạy đồng thời với reply cuối

Hai thread có thể tới gần nhau:

```text
Thread A: acceptReply(tax)      Thread B: expire(req-7)
            \                  /
             synchronized(bucket)
                    |
             đúng một thread đóng bucket
                    |
           một CompletableFuture được hoàn thành
```

Race được giải quyết bằng trạng thái `closed` đặt dưới lock. Nếu timeout thắng, phản hồi cuối bị coi là muộn; nếu reply thắng trước deadline, nhóm đủ ba responder. Đây là chính sách ranh giới thời gian cần nhất quán và đo đạc được.

## 10. Publisher confirm, acknowledgement và độ tin cậy

Scatter-gather tạo **nhiều chặng** có thể lỗi độc lập:

```mermaid
flowchart LR
    P["Request publisher"] -->|"publish"| X["Request exchange"]
    X -->|"3 bản sao"| Q["3 request queues"]
    Q --> W["3 workers"]
    W -->|"reply publish"| R["Reply queue"]
    R --> A["Reply collector"]
    A --> G["Aggregate result"]
```

| Tín hiệu | Nó xác nhận điều gì? | Nó **không** xác nhận điều gì? |
| --- | --- | --- |
| Request publisher confirm ACK | Broker xử lý publish theo mức bảo đảm của queue/exchange | Mọi worker đã xử lý và reply |
| Publisher return với `mandatory=true` | Request không định tuyến được tới **bất kỳ queue nào** | Thiếu một trong ba queue vẫn có thể publish thành công |
| Worker consumer ACK | Request delivery của worker được xác nhận | Reply đã được caller nhận/aggregate |
| Reply publisher confirm ACK | Broker xử lý publish reply | Aggregator đã đưa reply vào kết quả |
| Collector consumer ACK | Delivery reply đã được xác nhận | Kết quả đã được caller nhận và lưu bền vững |

**Đặc biệt với fanout:** Nếu chỉ có hai trong ba queue bind với exchange, request vẫn có thể route được đến hai queue. `mandatory` publisher return không báo “thiếu responder thứ ba”; cần xác minh topology và phát hiện thiếu qua expected set/deadline/metrics.

Các failure mode quan trọng:

- **Publisher mất confirm:** không biết chắc request đã tới broker hay chưa. Publish lại cùng request có thể dẫn đến bản trùng ở ba queue.
- **Worker chết sau xử lý nhưng trước ACK:** broker có thể redeliver request, tạo reply trùng. Xử lý nghiệp vụ bên worker cần idempotency theo request ID.
- **Worker ACK request trước khi reply được lưu chắc chắn:** mất reply có thể khiến aggregator timeout dù nghiệp vụ đã thực hiện.
- **Collector ACK reply nhưng process chết trước khi lưu aggregate state:** state trong RAM mất; khi restart không thể tiếp tục nhóm đang dở.
- **Queue reply tồn tại nhưng không có listener:** phản hồi tích tụ; deadline vẫn hết ở ứng dụng, phần reply còn trong queue dễ trở thành reply quá hạn.

Với nghiệp vụ cần khôi phục qua restart, một phương án bền vững là **lưu trạng thái nhóm vào database** trước publish: `requestId`, tập responder mong đợi, deadline, status và các reply đã nhận. Collector ghi mỗi responder với unique constraint như `(request_id, responder_id)`, cập nhật trạng thái nhóm trong transaction, rồi mới ACK delivery. Sau restart, worker có thể khôi phục nhóm chưa hết hạn và xử lý message redelivery. Cần thêm quy trình hoàn tất một lần (compare-and-set trạng thái) và cleanup lịch sử.

RabbitMQ không cung cấp transaction nguyên tử chung với database. Mục tiêu thực tế thường là **at-least-once delivery + idempotency**, không phải hứa hẹn exactly once end-to-end.

## 11. Scale nhiều instance mà không đánh rơi reply

Một điểm rất dễ mắc lỗi là chạy hai aggregator replica, cả hai chia sẻ `quote.replies.demo` nhưng **mỗi replica giữ một `ConcurrentHashMap` riêng**:

```text
replica A gửi req-7, chỉ A có pending[req-7]
reply cho req-7 nằm trong quote.replies.demo
RabbitMQ giao reply cho replica B (competing consumer)
B không biết req-7, bỏ qua và ACK
A đợi đến timeout dù reply đã tới broker
```

Có ba hướng thiết kế:

| Hướng | Cách làm | Đánh đổi |
| --- | --- | --- |
| Reply queue riêng **mỗi replica** | Mỗi instance có queue trả lời và `replyTo` riêng, listener chỉ đọc queue của mình | Quản lý vòng đời queue và xử lý request mất state khi replica chết |
| Reply queue chung + **shared durable store** | Mọi replica đọc reply, ghi kết quả nhóm vào Redis/DB với khóa correlation và thao tác nguyên tử | Cần tránh hoàn thành trùng, thiết kế timeout, TTL và recovery |
| Orchestrator/workflow service | Một dịch vụ chuyên quản lý group state bền vững, deadline và kết quả | Thêm thành phần vận hành và chi phí tích hợp |

Đối với queue riêng mỗi replica, có thể dùng queue tạm/exclusive/auto-delete trong vòng đời instance hoặc queue đặt tên riêng, tùy yêu cầu độ bền. Không đặt cùng tên queue exclusive cho nhiều replica. Với queue riêng nhưng state chỉ trong RAM, những reply tới sau khi instance chết cũng không được tự động kết hợp vào request cũ.

**Không dùng request ID đơn độc làm khóa ở distributed store nếu có nhiều tenant hoặc có nguy cơ trùng ID.** Thường cần khóa chứa tenant + request ID hoặc UUID toàn cục, cùng unique constraint và chính sách bảo vệ truy cập.

## 12. Chọn deadline, backpressure và tài nguyên

Giả sử hệ thống nhận 800 request/giây, mỗi request tối đa đợi 2,5 giây. Ở trạng thái ổn định có thể có khoảng `800 × 2,5 = 2.000` nhóm đang chờ; mỗi nhóm chứa map reply, future và timer. Nếu lưu thêm payload rất lớn hoặc timeout bị bỏ quên, RAM tăng nhanh.

Kiểm soát theo nhiều lớp:

| Thành phần | Cần giới hạn/giám sát |
| --- | --- |
| API/producer | Số request scatter-gather đồng thời; reject/throttle khi quá tải |
| Pending registry | Số nhóm sống, kích thước reply, TTL, cleanup, số timeout |
| RabbitMQ | Queue depth, unacked, số consumer, routing/binding, memory/disk alarms |
| Responder | Prefetch, concurrency, deadline, xử lý idempotent, circuit breaker |
| Reply collector | Tốc độ nhận reply, duplicate, unknown/late, DLQ, exception |
| Database/state store | Unique constraint, throughput ghi reply, timeout eviction |
| Client | Deadline end-to-end, điều kiện partial/full, ngữ nghĩa retry |

Không nên đặt timeout bằng một giá trị lớn cố định chỉ để giảm tỷ lệ partial. Lựa chọn dựa vào p95/p99 của **từng responder**, thời gian mạng/queue và latency budget của API. Một responder chậm có thể khiến phần lớn nhóm đợi dù các dịch vụ khác rất nhanh. Thử nghiệm riêng chính sách quorum hoặc mandatory+optional trước khi thay đổi deadline.

Worker nhận được header `deadlineEpochMs` có thể bỏ yêu cầu đã quá hạn để giảm tải; nhưng đây chỉ là **tín hiệu ứng dụng**. Ngay cả khi worker bỏ qua, aggregator vẫn phải tự quản lý timeout. Không dựa vào message TTL để hủy công việc đang chạy.

## 13. Xử lý lỗi nghiệp vụ theo từng responder

Không phải reply nào cũng là thành công. Ví dụ Risk có thể từ chối, Shipping có thể báo không hỗ trợ khu vực, Tax có thể timeout. Nên quy định response có **trạng thái rõ ràng**:

```json
{
  "requestId": "req-7",
  "responderId": "risk",
  "status": "REJECTED",
  "result": null,
  "errorCode": "RISK_LIMIT",
  "retryable": false
}
```

Cần phân biệt:

- **Responder trả về kết quả thất bại có chủ đích:** vẫn là một reply hợp lệ được ghi nhận cho responder đó; aggregator quyết định có kết thúc sớm hoặc chuyển lỗi lên client không.
- **Responder không thể publish reply:** có thể retry publish theo chính sách, dùng outbox, hoặc để request redeliver; cần idempotency.
- **Responder chết không phản hồi:** aggregator không nhận được response và sẽ áp dụng deadline/fallback.
- **Reply không thể parse:** collector không được tính là phản hồi thành công; nên log metric và chuyển DLQ hoặc cách ly, tránh infinite requeue.

Một lỗi ở Tax không nên tự động làm xóa các reply Shipping/Risk đã có. Đổi trạng thái request từ pending sang completed/failed/partial là quyết định cuối cùng của aggregator, cần được thực hiện nguyên tử khi có nhiều consumer/instance.

## 14. Scatter-gather bằng Spring Integration

Khi ứng dụng đã dùng Spring Integration, có thể dùng endpoint **scatter-gather** để phát message đến nhiều recipient/channel rồi dùng **aggregator** để gộp kết quả. Các khái niệm tương ứng:

| Khái niệm | Trong bài tự cài đặt | Spring Integration |
| --- | --- | --- |
| Xác định nhóm | `correlationId` làm khóa `pending` | `CorrelationStrategy` / header correlation |
| Quy tắc đủ kết quả | So expected responder IDs | `ReleaseStrategy` |
| Lưu phản hồi | `Map<requestId, Pending>` trong RAM | `MessageGroupStore` (in-memory hoặc persistent) |
| Quá hạn | `ScheduledExecutorService` | Group timeout/expiry, reaper |
| Partial result | `GatherResult.missing` + `timedOut` | `sendPartialResultOnExpiry` và release policy |
| Reply đến muộn | Không tạo lại nhóm đã đóng | Nhóm đã hoàn tất, discard channel hoặc store policy |

Spring Integration thường quản lý thêm header `sequenceNumber` / `sequenceSize` và các tiêu chí release theo sequence. Tuy nhiên, với message đi qua RabbitMQ hoặc các service độc lập, **không tự giả định mọi responder đều có sequence header chính xác hoặc đều sẽ trả lời**. Trên hệ thống phân tán, cần thiết lập correlation, expected responders và chính sách expiry phù hợp ngay từ đầu.

Lưu ý rằng một aggregator có thể giữ metadata của nhóm đã hoàn tất để nhận diện reply muộn; việc giữ vô hạn có thể làm tràn store. Cần lịch dọn theo thời gian lưu giữ và yêu cầu audit.

## 15. Kiểm chứng qua các thí nghiệm

Các thí nghiệm dùng topology và code mục 6–8; chạy trên broker test. Mỗi kết quả phải được kiểm tra qua **correlation ID** và **responder ID**, không chỉ qua số lượng dòng log.

1. **Đủ ba reply:** bật cả Shipping, Tax, Risk. Gửi `order-42`. Kiểm tra ba key unique, `missing=[]`, `timedOut=false` và chỉ một kết quả tổng hợp.
2. **Thiếu một responder:** tắt riêng listener Tax, gửi request mới. Sau khoảng 2,5 giây, kiểm tra `timedOut=true` và `missing` có `tax`. Bật lại Tax; reply muộn không được làm future cũ hoàn thành lần hai.
3. **Reply trùng:** cho Shipping gửi lại cùng reply hoặc mô phỏng request bị redeliver. Kiểm tra số message reply có thể tăng nhưng `replies` trong kết quả chỉ có một entry `shipping`.
4. **Hai request đồng thời:** gọi `requestQuote("order-42")` và `requestQuote("order-43")` trước khi reply về. Ghi hai correlation ID và xác minh mọi reply được ghép vào nhóm riêng của nó, dù thứ tự đến xen kẽ.
5. **Sai correlation:** gửi một message vào `quote.replies.demo` với `correlationId` chưa tồn tại. Kiểm tra collector không đưa reply vào nhóm khác; có metric/audit thích hợp.
6. **Race deadline:** làm Tax trả sát thời hạn. Lặp test nhiều lần, kiểm tra mỗi request chỉ có một lần finalization; kết quả có thể full hoặc partial tùy thread nào tới trước nhưng không bị sửa sau finalization.
7. **Missing binding:** tháo một binding trong môi trường thử nghiệm. Quan sát publisher confirm có thể vẫn ACK vì các queue khác nhận được, nhưng aggregator cuối cùng ghi nhận thiếu responder tương ứng.
8. **Nhiều replica:** chạy hai aggregator cùng đọc một reply queue để mô phỏng lỗi; sau đó thiết kế lại bằng reply queue riêng hoặc store chung và kiểm tra không mất reply.

**Tiêu chí hoàn thành:** Học viên chứng minh được một request có thể có N reply, mô tả chính xác cách định danh nhóm và responder duy nhất, trả kết quả partial đúng hạn, bỏ qua duplicate/late reply và giải thích rủi ro khi scale nhiều aggregator.

## 16. Các lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Chỉ thấy một reply dù có ba service | Dùng `convertSendAndReceive` cho nhiều reply hoặc các service cùng consume **một queue** | Chữ ký RPC và topology/binding |
| Thỉnh thoảng timeout dù RabbitMQ có reply | Hai replica chung reply queue nhưng state riêng; reply đến nhầm instance | Consumer của reply queue và vị trí pending state |
| Kết thúc sau ba reply Shipping | Đếm raw message thay vì responder ID unique | Set/map theo `responderId` |
| Reply nằm ở queue quá lâu | Không có reply listener, nghẽn prefetch hoặc worker publish quá nhanh | Consumer count, ready, unacked |
| Request thành công nhưng thiếu Tax | Tax queue chưa bind hoặc worker lỗi; publisher confirm vẫn ACK | Binding, queue depth, worker log |
| Reply muộn làm thay đổi kết quả đã trả | Không có `closed`/deadline cleanup | State transition nguyên tử, timeout task |
| RAM tăng liên tục | Pending không bị remove khi timeout/cancel hoặc store giữ nhóm vô hạn | In-flight gauge, expiry/reaper |
| Chỉ fail khi broker restart | State in-memory mất, redelivery và confirm không chắc chắn | Durable group store, idempotency, outbox |
| Timeout gây retry request hàng loạt | Client retry không giới hạn, fanout tăng tải lên ba worker | Rate limit, backoff, requestId và deadline |

## 17. Câu hỏi tự kiểm tra

1. Vì sao một request gửi qua fanout exchange tới ba queue có thể nhận 0, 1, 2 hoặc nhiều hơn 3 **message reply**, nhưng nhiều nhất là 3 **responder duy nhất** trong ví dụ?
2. `correlationId` và `responderId` giải quyết hai câu hỏi khác nhau nào?
3. Vì sao ba replica cùng consume một queue Shipping không tương đương ba service Shipping/Tax/Risk trả lời?
4. `RabbitTemplate.convertSendAndReceive` có tự tập hợp nhiều reply không? Nếu không, thiết kế gì cần thêm?
5. Nếu reply của Risk tới ngay sau deadline, có nên mở lại một nhóm đã hoàn tất không? Khi nào cần lưu riêng dữ liệu đến muộn?
6. Nếu hai thread timeout và reply cuối cùng chạy đồng thời, cần bảo đảm bất biến gì?
7. Tại sao publisher confirm ACK không chứng minh ba responder đã nhận hoặc xử lý?
8. Vì sao shared reply queue với hai aggregator chỉ giữ state trong RAM có thể làm mất kết quả dù không mất message ở broker?
9. Quorum 2/3 có đủ để tạo báo giá nếu Risk là responder bắt buộc không? Hãy viết release strategy phù hợp.
10. Nếu worker đã gửi reply nhưng chưa ACK request rồi bị crash, những tình huống duplicate nào có thể xuất hiện?
11. Cơ chế nào giúp khôi phục nhóm scatter-gather dở dang sau khi aggregator restart?
12. Nếu kết quả gửi cho API caller đã hoàn tất, cần đo gì để phát hiện reply trễ, phản hồi thiếu và quá tải hệ thống?

## Tài liệu tham khảo

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Reply Management for @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html)
- [RabbitMQ — AMQP 0-9-1 Exchanges (fanout)](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — RPC Tutorial (reply_to, correlation_id, duplicates)](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [Spring Integration — Aggregator, Correlation and Release Strategy](https://docs.spring.io/spring-integration/reference/aggregator.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
