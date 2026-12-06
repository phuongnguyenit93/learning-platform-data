# Đo gửi, nhận và xử lý thông điệp

Trong ứng dụng Java/Spring Boot, thông điệp thường đi qua một broker như Kafka, RabbitMQ hoặc một hệ thống JMS. Một request có thể tạo ra message ở service checkout, message nằm trong queue một khoảng thời gian, rồi được consumer xử lý ở service khác. Muốn chẩn đoán toàn bộ luồng, cần đo được ba giai đoạn riêng: **gửi**, **nhận** và **xử lý** thông điệp.

OpenTelemetry cung cấp Tracing API, Context Propagation và Metrics API để instrument các thao tác này. Producer span mô tả việc gửi message; consumer span mô tả việc nhận hoặc xử lý; trace context được inject vào message headers ở phía gửi và extract ở phía nhận. Metrics bổ sung số lượng message, thời gian xử lý và tỷ lệ lỗi. Khi thiết kế đúng, trace có thể nối các bước xuyên dịch vụ mà không cần đặt Trace ID thủ công trong payload nghiệp vụ.

## 1. Ba giai đoạn của vòng đời message

Một message thường trải qua các giai đoạn sau:

~~~text
Producer service
    |
    | 1. send / publish
    v
Message broker
    |
    | 2. receive / poll
    v
Consumer service
    |
    | 3. process / handle
    v
Business operation
    |
    | 4. acknowledge / reject
    v
Broker
~~~

| Giai đoạn | Ý nghĩa | Điều cần quan sát |
|---|---|---|
| Send / publish | Producer gửi message đến destination | Thời gian gửi, kết quả broker xác nhận, destination |
| Receive / poll | Consumer lấy message từ broker | Số message nhận, batch size, thời gian chờ hoặc poll |
| Process / handle | Ứng dụng thực hiện công việc từ payload | Thời gian xử lý, kết quả nghiệp vụ, exception |
| Settle / acknowledge | Consumer xác nhận, từ chối hoặc yêu cầu gửi lại | Kết quả ack/nack, retry và dead-letter |

Cần phân biệt thời gian message nằm trong broker với thời gian consumer xử lý message. Một message có thể được nhận nhanh nhưng chờ lâu trước khi handler chạy; ngược lại, handler có thể xử lý chậm dù broker giao message ngay lập tức. Nếu gộp các khoảng thời gian này thành một duration duy nhất, khó xác định bottleneck nằm ở queue hay ở ứng dụng.

### 1.1. Send không đồng nghĩa với process

Producer thường chỉ biết broker đã nhận hoặc chấp nhận thao tác gửi. Điều đó không chứng minh consumer đã xử lý thành công. Consumer có thể chạy ở service khác, xử lý sau nhiều giây hoặc retry nhiều lần.

Vì vậy, producer span và consumer span có vòng đời độc lập. Chúng được liên kết qua trace context truyền trong message headers. Không giữ producer span mở cho đến khi consumer xử lý xong; hai thao tác có thể cách nhau rất lâu và chạy trên hai process khác nhau.

### 1.2. Receive và process cũng là hai thao tác khác nhau

Với consumer kiểu polling, một lần poll có thể trả về nhiều message. Receive span có thể mô tả lần lấy dữ liệu từ broker hoặc lần poll. Process span mô tả công việc thực tế trên một message hoặc một batch.

Nếu chỉ cần đo thời gian handler, hãy tạo process span quanh handler. Nếu cần chẩn đoán broker, poll và queue delivery, hãy quan sát receive operation riêng theo khả năng của client instrumentation.

## 2. Messaging semantic conventions

OpenTelemetry Semantic Conventions định nghĩa các thuộc tính chung để backend hiểu telemetry từ nhiều messaging system. Tên thuộc tính cụ thể có thể thay đổi theo phiên bản convention và instrumentation đang dùng; cần giữ cùng một bộ convention trong pipeline.

Một số thuộc tính thường gặp:

| Attribute | Ý nghĩa | Ví dụ |
|---|---|---|
| `messaging.system` | Hệ thống messaging | `kafka`, `rabbitmq`, `jms` |
| `messaging.destination.name` | Queue, topic hoặc destination | `orders` |
| `messaging.operation.name` | Tên thao tác cụ thể của client | `send`, `publish`, `poll` |
| `messaging.operation.type` | Loại thao tác theo convention | `send`, `receive`, `process`, `settle` |
| `messaging.consumer.group.name` | Nhóm consumer | `checkout-workers` |
| `messaging.message.id` | Định danh message nếu có | ID do broker hoặc producer cấp |
| `messaging.batch.message_count` | Số message trong batch | `20` |

`messaging.system` và `messaging.destination.name` giúp so sánh trace giữa các thư viện. Không dùng tên topic hoặc queue động theo từng request. Nếu destination được tạo theo tenant hoặc ID, cần xem xét chuẩn hóa và chính sách dữ liệu trước khi đưa vào telemetry.

### 2.1. Đặt tên span theo thao tác và destination

Tên span nên cho biết thao tác và nơi message được gửi hoặc xử lý, ví dụ:

- `send orders`
- `receive orders`
- `process orders`
- `settle orders`

Tên chính xác cần tuân theo Semantic Conventions của phiên bản đang sử dụng. Các thuộc tính `messaging.operation.name` và `messaging.operation.type` bổ sung ngữ nghĩa máy đọc được; không nên chỉ dựa vào span name để phân loại.

### 2.2. SpanKind cho producer và consumer

OpenTelemetry cung cấp các loại span phù hợp với messaging:

- `SpanKind.PRODUCER`: thao tác gửi message.
- `SpanKind.CONSUMER`: thao tác nhận hoặc xử lý message.
- `SpanKind.INTERNAL`: công việc nội bộ khác trong service, không đại diện trực tiếp cho thao tác messaging.

Chọn SpanKind theo vai trò của thao tác. Không gán `CLIENT` cho mọi lời gọi broker nếu semantic convention của messaging yêu cầu producer hoặc consumer span.

## 3. Truyền trace context qua message headers

HTTP thường truyền trace context qua `traceparent` và `tracestate` headers. Với messaging, producer cần inject context vào message headers và consumer cần extract context khi nhận message.

OpenTelemetry dùng `TextMapPropagator` để thực hiện việc này. Propagator lấy từ `OpenTelemetry` instance đang được cấu hình, nên ứng dụng không phải tự phân tích chuỗi `traceparent`.

~~~text
Producer
  |
  | Context.current()
  |    |
  |    +-- tạo producer span
  |    |
  |    +-- inject trace context
  v
Message headers
  |
  | traceparent / tracestate
  v
Broker
  |
  v
Consumer
  |
  | extract trace context
  |    |
  |    +-- tạo consumer/process span
  v
Trace liên kết xuyên dịch vụ
~~~

### 3.1. Carrier là gì?

Carrier là cấu trúc mà propagator dùng để đọc hoặc ghi các cặp key-value. Trong messaging, carrier thường là message headers hoặc metadata của broker.

Ví dụ trong bài này dùng `Map<String, String>` để minh họa. Với Kafka, RabbitMQ, JMS hoặc client cụ thể, cần viết `TextMapSetter` và `TextMapGetter` tương ứng với kiểu headers thực tế.

~~~java
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Collections;
import java.util.Map;

private static final TextMapSetter<Map<String, String>> SETTER =
    (carrier, key, value) -> carrier.put(key, value);

private static final TextMapGetter<Map<String, String>> GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };
~~~

Setter ghi các propagation fields vào carrier; getter đọc chúng từ carrier. Carrier phải được tạo và gắn vào message trước khi gửi. Nếu broker giới hạn kích thước header hoặc kiểu dữ liệu, hãy tuân theo quy tắc của broker.

### 3.2. Dùng propagator đã cấu hình

Lấy propagator từ cùng OpenTelemetry instance dùng để tạo span:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

Trong hệ thống dùng W3C Trace Context, propagator cần hỗ trợ `traceparent` và `tracestate`. Baggage có thể được truyền nếu ứng dụng đã cấu hình và có nhu cầu, nhưng không đưa dữ liệu bí mật hoặc thông tin cá nhân vào baggage.

Không tự tạo header trace riêng như `x-my-trace-id` để thay thế chuẩn propagation. Nếu hệ thống có header legacy, hãy có kế hoạch chuyển đổi rõ ràng và tránh tạo hai nguồn context mâu thuẫn.

## 4. Instrument thao tác gửi message

Producer span bao quanh thao tác gửi message. Span cần mang destination, messaging system và operation type. Trước khi gửi, inject Context chứa producer span vào message headers để consumer có thể tiếp tục trace.

Ví dụ dưới đây giả định sender trả về `CompletionStage`, nghĩa là broker xác nhận thao tác gửi bất đồng bộ:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletionStage;

public class OrderPublisher {
    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final MessageSender sender;

    public OrderPublisher(
        OpenTelemetry openTelemetry,
        MessageSender sender
    ) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.propagator =
            openTelemetry.getPropagators().getTextMapPropagator();
        this.sender = sender;
    }

    public CompletionStage<SendResult> publish(Order order) {
        Map<String, String> headers = new HashMap<>();

        Span span = tracer.spanBuilder("send orders")
            .setSpanKind(SpanKind.PRODUCER)
            .setAttribute("messaging.system", "kafka")
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.operation.name", "send")
            .setAttribute("messaging.operation.type", "send")
            .startSpan();

        Context sendContext = Context.current().with(span);
        CompletionStage<SendResult> completion;

        try (Scope scope = sendContext.makeCurrent()) {
            propagator.inject(sendContext, headers, SETTER);
            completion = sender.send(order, headers);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Message send failed");
            span.end();
            throw error;
        }

        return completion.whenComplete((result, error) -> {
            try (Scope scope = sendContext.makeCurrent()) {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR, "Broker send failed");
                }
            } finally {
                span.end();
            }
        });
    }
}
~~~

`MessageSender`, `Order`, `SendResult` là kiểu minh họa cho adapter của messaging client. Trong ứng dụng thật, thay chúng bằng kiểu producer API của broker.

Các bước quan trọng:

1. Tạo producer span với `SpanKind.PRODUCER`.
2. Đặt các messaging attributes có giá trị ổn định.
3. Tạo Context chứa producer span.
4. Inject Context vào message headers trước khi gửi.
5. Giữ span mở đến khi thao tác gửi bất đồng bộ hoàn tất.
6. Ghi exception và status ERROR nếu broker báo lỗi.
7. Kết thúc span đúng một lần khi thao tác gửi hoàn tất.

### 4.1. Vì sao phải inject Context của producer span?

Nếu inject Context trước khi tạo producer span, consumer có thể nhận context của span cha thay vì span send. Khi inject `sendContext`, consumer process span có thể được nối với thao tác gửi cụ thể.

Producer span cần được kết thúc khi việc gửi được xác nhận hoặc thất bại theo hợp đồng của client. Không giữ span mở cho đến khi message được consumer xử lý, vì consumer có thể chạy muộn hoặc retry.

### 4.2. Gửi message đồng bộ

Với API gửi đồng bộ, có thể kết thúc span ngay sau khi lệnh gửi trả về hoặc ném exception, nếu return thực sự biểu thị kết quả của thao tác gửi:

~~~java
Span span = tracer.spanBuilder("send orders")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

Context sendContext = Context.current().with(span);

try (Scope scope = sendContext.makeCurrent()) {
    propagator.inject(sendContext, headers, SETTER);
    sender.sendAndWait(order, headers);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Message send failed");
    throw error;
} finally {
    span.end();
}
~~~

Nếu API chỉ xác nhận message đã được đưa vào buffer cục bộ và broker ack đến sau, span nên theo dõi completion callback hoặc future của broker thay vì chỉ đo thời gian gọi hàm.

## 5. Instrument thao tác nhận và xử lý message

Consumer thường có hai thời điểm cần quan sát:

- Nhận hoặc poll message từ broker.
- Bắt đầu xử lý payload trong application handler.

Với một message đơn lẻ, consumer extract trace context từ headers rồi tạo process span có parent là context đã extract.

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;

public class OrderConsumer {
    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final OrderHandler handler;

    public OrderConsumer(
        OpenTelemetry openTelemetry,
        OrderHandler handler
    ) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.propagator =
            openTelemetry.getPropagators().getTextMapPropagator();
        this.handler = handler;
    }

    public void process(Message<Order> message) {
        Context extracted = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );

        Span span = tracer.spanBuilder("process orders")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .setAttribute("messaging.system", "kafka")
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.operation.name", "process")
            .setAttribute("messaging.operation.type", "process")
            .setAttribute("messaging.message.id", message.id())
            .setAttribute("messaging.consumer.group.name", "checkout-workers")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            handler.handle(message.payload());
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Message processing failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

`Message<Order>` và `OrderHandler` là kiểu minh họa. Consumer adapter thực tế cần đọc headers và payload từ message object của broker.

### 5.1. Extract từ Context.root()

Consumer thường chạy trên worker thread được tái sử dụng. Dùng `Context.root()` làm base context giúp tránh vô tình kế thừa span không liên quan còn sót lại trên thread đó. Propagator sau đó đọc trace context từ message headers.

Nếu message không có trace context hợp lệ, span process sẽ trở thành root span theo cách hoạt động của SpanBuilder với parent context không hợp lệ. Không tự tạo Trace ID giả để lấp chỗ trống.

### 5.2. Giữ Context trong thời gian handler chạy

Đặt process span làm current bằng `makeCurrent()` giúp span con, log và các lời gọi downstream kế thừa đúng trace context.

Khi handler gọi database hoặc HTTP client, auto instrumentation có thể tạo các span con. Khi handler ghi log, logging integration có thể gắn Trace ID và Span ID của process span vào log.

Scope phải được đóng sau khi handler hoàn tất. Với xử lý bất đồng bộ, phải truyền Context sang callback hoặc tạo span kết thúc ở terminal stage; không đóng span ngay sau khi đăng ký callback.

### 5.3. Tạo receive span quanh thao tác poll

Với consumer polling, có thể tạo receive span quanh lời gọi lấy message. Span này đo thời gian client chờ và nhận dữ liệu từ broker; phần xử lý payload sẽ được instrument bằng process span riêng sau khi poll hoàn tất.

~~~java
public List<Message<Order>> poll(Duration timeout) {
    Span span = tracer.spanBuilder("receive orders")
        .setSpanKind(SpanKind.CONSUMER)
        .setAttribute("messaging.system", "kafka")
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "poll")
        .setAttribute("messaging.operation.type", "receive")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        List<Message<Order>> messages = receiver.poll(timeout);
        span.setAttribute("messaging.batch.message_count", messages.size());
        return messages;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Message receive failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Đoạn code là adapter minh họa cho poll API. Xử lý message sau khi phương thức trả về để receive span không bao trùm thời gian handler. Nếu broker instrumentation đã tạo receive span cho cùng lời gọi poll, hãy dùng span có sẵn và tránh tạo thêm một span trùng ranh giới.

## 6. Phân biệt receive, process và settle

Không phải messaging client nào cũng có API nhận message giống nhau. Có client gọi callback khi message đến; có client polling theo batch; có client tự động ack sau khi handler hoàn tất.

| Operation | Khi nào tạo span | Lưu ý |
|---|---|---|
| `receive` | Bao quanh thao tác lấy message hoặc poll | Có thể trả về batch hoặc không có message |
| `process` | Bao quanh handler xử lý payload | Thường là nơi đo thời gian xử lý nghiệp vụ |
| `settle` | Bao quanh ack, nack hoặc reject nếu cần quan sát riêng | Có thể ảnh hưởng retry và redelivery |
| `send` | Bao quanh thao tác producer gửi message | Kết thúc theo kết quả gửi/ack của client |

Nếu receive là long poll, span có thể bao gồm thời gian chờ broker. Đây là đặc tính của thao tác nhận; không nên dùng nó làm thời gian xử lý nghiệp vụ.

Nếu framework đã tự động tạo receive/process spans, không tạo thêm span bao quanh đúng cùng ranh giới chỉ để lặp dữ liệu. Có thể bổ sung business span ở bước domain bên trong handler.

## 7. Xử lý message theo batch

Một lần poll có thể trả về nhiều message từ nhiều producer trace khác nhau. Trong trường hợp đó, không nên chọn ngẫu nhiên Context của message đầu tiên làm parent cho toàn batch. Span xử lý batch có thể dùng **Span Links** để liên kết với các producer span context của từng message.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.context.Context;

import java.util.ArrayList;
import java.util.List;

public void processBatch(List<Message<Order>> messages) {
    List<SpanContext> producerContexts = new ArrayList<>();

    for (Message<Order> message : messages) {
        Context extracted = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );

        SpanContext producerContext =
            Span.fromContext(extracted).getSpanContext();

        if (producerContext.isValid()) {
            producerContexts.add(producerContext);
        }
    }

    SpanBuilder builder = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .setAttribute("messaging.system", "kafka")
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "process")
        .setAttribute("messaging.operation.type", "process")
        .setAttribute("messaging.batch.message_count", messages.size());

    for (SpanContext producerContext : producerContexts) {
        builder.addLink(producerContext);
    }

    Span span = builder.startSpan();

    try (Scope scope = span.makeCurrent()) {
        for (Message<Order> message : messages) {
            handler.handle(message.payload());
        }
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Batch processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Span Links thể hiện quan hệ với nhiều producer contexts mà không ép các message khác trace vào cùng một cây cha-con. Đây là lựa chọn phù hợp cho batch có nhiều nguồn.

Nếu cần biết message nào trong batch thất bại, có thể tạo process span riêng cho từng message hoặc ghi event/attributes ở mức phù hợp. Một span batch duy nhất chỉ cho biết kết quả tổng thể của batch.

### 7.1. Khi nào dùng parent-child và khi nào dùng links?

| Tình huống | Mô hình phù hợp |
|---|---|
| Một message được xử lý độc lập | Process span có parent từ context của message |
| Một batch chỉ có một producer context chung | Có thể dùng parent-child nếu semantics và convention phù hợp |
| Một batch chứa nhiều message từ nhiều trace | Dùng links đến các producer contexts |
| Consumer xử lý message theo lịch riêng, không có context hợp lệ | Tạo root span cho lần xử lý |
| Retry cùng message | Tạo span cho lần xử lý mới; giữ liên hệ đến context gốc theo chính sách propagation |

Links giúp biểu diễn quan hệ khi một span phụ thuộc nhiều trace hoặc khi quan hệ cha-con không mô tả đúng mô hình xử lý. Không nên gắn hàng triệu links vào một span; giới hạn batch size và số context liên kết theo khả năng SDK/backend.

## 8. Đo metrics cho messaging

Tracing giải thích một lần gửi hoặc xử lý cụ thể. Metrics cho biết xu hướng trên toàn hệ thống: số message gửi, số message xử lý, tỷ lệ lỗi và thời gian xử lý.

Có thể tạo Counter và Histogram bằng Metrics API:

~~~java
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

public class MessagingMetrics {
    private final LongCounter sent;
    private final LongCounter received;
    private final LongCounter processed;
    private final LongCounter failed;
    private final DoubleHistogram sendDuration;
    private final DoubleHistogram receiveDuration;
    private final DoubleHistogram processingDuration;

    public MessagingMetrics(Meter meter) {
        sent = meter.counterBuilder("app.messaging.messages.sent")
            .setDescription("Number of messages sent by the application")
            .setUnit("{message}")
            .build();

        received = meter.counterBuilder("app.messaging.messages.received")
            .setDescription("Number of messages received by the application")
            .setUnit("{message}")
            .build();

        processed = meter.counterBuilder("app.messaging.messages.processed")
            .setDescription("Number of messages processed by the application")
            .setUnit("{message}")
            .build();

        failed = meter.counterBuilder("app.messaging.messages.failed")
            .setDescription("Number of message processing failures")
            .setUnit("{message}")
            .build();

        sendDuration = meter.histogramBuilder("app.messaging.send.duration")
            .setDescription("Message send duration")
            .setUnit("s")
            .build();

        receiveDuration = meter.histogramBuilder("app.messaging.receive.duration")
            .setDescription("Message receive or poll duration")
            .setUnit("s")
            .build();

        processingDuration = meter
            .histogramBuilder("app.messaging.process.duration")
            .setDescription("Message processing duration")
            .setUnit("s")
            .build();
    }

    public void recordSent(
        String system,
        String destination,
        long messageCount,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        sent.add(messageCount, dimensions);
        sendDuration.record(durationSeconds, dimensions);
    }

    public void recordReceived(
        String system,
        String destination,
        long messageCount,
        double pollDurationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        received.add(messageCount, dimensions);
        receiveDuration.record(pollDurationSeconds, dimensions);
    }

    public void recordProcessed(
        String system,
        String destination,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        processed.add(1, dimensions);
        processingDuration.record(durationSeconds, dimensions);
    }

    public void recordFailed(
        String system,
        String destination,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        failed.add(1, dimensions);
        processingDuration.record(durationSeconds, dimensions);
    }

    private Attributes attributes(String system, String destination) {
        return Attributes.of(
            AttributeKey.stringKey("messaging.system"), system,
            AttributeKey.stringKey("messaging.destination.name"), destination
        );
    }
}
~~~

Tên metric trong ví dụ là metric tùy chỉnh của ứng dụng. Nếu instrumentation hoặc Semantic Conventions đã cung cấp metric chuẩn tương đương, hãy ưu tiên tái sử dụng metric đó thay vì tạo metric trùng ý nghĩa.

### 8.1. Đo duration đúng thời điểm

Đo thời gian xử lý bằng đồng hồ monotonic như `System.nanoTime()`:

~~~java
long startedAt = System.nanoTime();

try {
    handler.handle(message.payload());
    metrics.recordProcessed(
        "kafka",
        "orders",
        (System.nanoTime() - startedAt) / 1_000_000_000.0
    );
} catch (RuntimeException error) {
    metrics.recordFailed(
        "kafka",
        "orders",
        (System.nanoTime() - startedAt) / 1_000_000_000.0
    );
    throw error;
}
~~~

Ví dụ ghi nhận duration cho cả lần xử lý thành công và thất bại. Nếu muốn histogram chỉ phản ánh các lần thành công, hãy dùng instrument riêng hoặc lọc theo thuộc tính kết quả có cardinality thấp để định nghĩa rõ cách đọc dữ liệu.

Với poll trả về một batch, `recordReceived()` nhận `messageCount` bằng số message thực tế trong batch và ghi một mẫu vào `receiveDuration` cho thời gian của lần poll. Với thao tác send, `recordSent()` nhận số message được gửi thành công và ghi thời gian theo kết quả xác nhận của producer API. Nếu một lần gửi chứa nhiều message, truyền số lượng message thực tế thay vì chỉ đếm số lần gọi API.

### 8.2. Chọn metric dimensions có cardinality thấp

Nên dùng các dimensions ổn định:

- `messaging.system`: kafka, rabbitmq, jms.
- `messaging.destination.name`: tên topic/queue có tập hữu hạn.
- `messaging.operation.type`: send, receive, process.
- `messaging.consumer.group.name`: nhóm consumer ổn định.
- `error.type`: loại lỗi đã chuẩn hóa nếu cần phân loại.

Không dùng message ID, correlation ID, user ID, order ID hoặc trace ID làm metric attributes. Các giá trị này gần như duy nhất theo message và có thể tạo số lượng time series rất lớn. Dùng trace/log để điều tra từng message cụ thể.

### 8.3. Đo queue delay và processing duration riêng

Nếu message có timestamp tạo hoặc timestamp broker, có thể đo khoảng từ lúc message được tạo/đưa vào queue đến lúc consumer bắt đầu xử lý. Đây là queue delay hoặc delivery lag, tùy định nghĩa của hệ thống.

Processing duration đo khoảng từ khi handler bắt đầu đến khi hoàn tất. Hai metric này giúp phân biệt:

- Queue delay tăng, processing duration ổn định: consumer có thể thiếu năng lực hoặc broker đang backlog.
- Queue delay ổn định, processing duration tăng: logic handler hoặc dependency đang chậm.
- Cả hai tăng: tải tăng hoặc sự cố ở nhiều lớp.

Chỉ so sánh timestamp giữa các máy khi đồng hồ đã được đồng bộ đủ tốt. Nếu timestamp không đáng tin cậy, ưu tiên broker-provided lag metrics hoặc phép đo monotonic trong cùng process.

## 9. Retry, redelivery và dead-letter

Một message có thể được giao nhiều lần nếu consumer lỗi, ack timeout hoặc broker thực hiện retry. Mỗi lần xử lý là một attempt có thời lượng và kết quả riêng.

Có thể ghi attributes hoặc events để nhận diện attempt theo convention/client metadata hỗ trợ. Không đưa attempt number không giới hạn hoặc message ID vào metric dimensions. Với trace, có thể ghi `messaging.message.id` và attempt metadata nếu hữu ích và phù hợp chính sách dữ liệu.

Khi retry:

- Tạo span mới cho lần xử lý mới.
- Ghi nhận exception và kết quả của từng attempt.
- Giữ propagation context của message theo semantics của broker.
- Phân biệt lỗi tạm thời với lỗi cuối cùng dẫn đến dead-letter.
- Tránh tạo một span kéo dài qua nhiều lần retry nếu các lần thử cách nhau lâu.

Nếu broker tạo message mới cho retry hoặc dead-letter, context propagation cần được inject/extract theo cách broker/client hỗ trợ. Không giả định message retry luôn giữ nguyên headers.

## 10. Kết hợp messaging spans với business spans

Một consumer process span có thể bao quanh nhiều bước nghiệp vụ. Nếu handler có các bước quan trọng, có thể tạo span INTERNAL con:

~~~text
process orders (CONSUMER)
    |
    +-- order.validate (INTERNAL)
    |
    +-- inventory.reserve (INTERNAL)
    |
    +-- payment.authorize (INTERNAL)
    |
    +-- order.persist (INTERNAL)
~~~

Các span kỹ thuật như JDBC hoặc HTTP client có thể nằm dưới span nghiệp vụ tương ứng. Trace khi đó cho biết cả message được xử lý như thế nào và dependency nào làm chậm từng bước.

Không tạo thêm producer/consumer span thủ công nếu Java Agent hoặc broker instrumentation đã tạo đúng span cho cùng operation. Hãy kiểm tra span name, SpanKind, instrumentation scope và parent relationship để biết span hiện tại đến từ đâu.

## 11. Bảo mật và giới hạn dữ liệu

Message headers được truyền qua broker và có thể được lưu trữ, replicate hoặc chuyển qua nhiều dịch vụ. Chỉ inject các propagation fields cần thiết theo cấu hình. Không dùng baggage để truyền credential, token, email hoặc dữ liệu cá nhân.

Payload và headers không nên được ghi nguyên văn vào span hoặc log. Nếu cần chẩn đoán message, ưu tiên ghi metadata có giới hạn như destination, operation, batch size và loại kết quả.

Cần chú ý:

- Không đưa payload nhạy cảm vào span attributes hoặc log.
- Không dùng message ID làm metric label.
- Không ghi token hoặc authorization metadata vào headers tự tạo.
- Giới hạn kích thước và số lượng attributes/events.
- Giữ chính sách sampling và retention phù hợp với dữ liệu trace.
- Áp dụng quyền truy cập phù hợp cho log và trace backend.

Trace context là metadata correlation, không phải cơ chế xác thực message. Consumer vẫn phải xác minh nguồn gửi và tính hợp lệ của payload theo cơ chế bảo mật của broker/ứng dụng.

## 12. Kiểm thử instrumentation gửi, nhận và xử lý

Kiểm thử nên xác nhận cả trace context và kết quả nghiệp vụ. Có thể dùng SDK test exporter hoặc test broker để xác minh dữ liệu.

Các trường hợp cần kiểm tra:

1. Producer tạo span với SpanKind.PRODUCER.
2. Message headers chứa trace context sau khi inject.
3. Consumer extract đúng Trace ID và tạo process span.
4. Process span có parent hoặc link phù hợp với producer context.
5. Exception làm span có event exception và status ERROR.
6. Span được kết thúc sau khi send/handler hoàn tất.
7. Batch có nhiều producer contexts dùng links thay vì chọn một parent tùy tiện.
8. Metrics sent/processed/failed tăng đúng.
9. Processing duration đo đúng cả đường thành công và thất bại theo định nghĩa.
10. Retry và redelivery tạo attempt spans dễ phân biệt.

### 12.1. Kiểm tra propagation qua broker

Một test tích hợp có thể gửi message qua broker thử nghiệm:

~~~text
Test producer
   |
   | inject trace context
   v
Test broker
   |
   | giữ nguyên headers
   v
Test consumer
   |
   | extract context
   v
In-memory span exporter
   |
   v
Assert trace_id và parent/link relationship
~~~

Test cần xác nhận broker không làm mất hoặc sửa các propagation headers. Nếu headers bị đổi tên, chuyển kiểu hoặc lọc bởi middleware, consumer có thể không nối được trace.

### 12.2. Kiểm tra đường lỗi và ack

Thử cả trường hợp broker từ chối send, handler ném exception, ack thất bại và message được redeliver. Đảm bảo mỗi span thể hiện đúng giai đoạn xảy ra lỗi. Nếu handler thành công nhưng ack thất bại, process span có thể thành công trong khi settle operation thất bại; không gộp hai kết quả thành một trạng thái không rõ nghĩa.

## 13. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Producer và consumer nằm ở hai trace khác nhau | Không inject hoặc extract trace context | Kiểm tra propagator và message headers |
| Consumer có Trace ID nhưng parent không đúng | Inject context trước khi tạo producer span hoặc extract sai carrier | Inject Context của producer span và kiểm tra parent |
| Consumer log không có Span ID | Process span chưa được đặt current | Dùng Scope quanh handler |
| Span send kết thúc quá sớm | API gửi bất đồng bộ nhưng span kết thúc khi hàm trả về | Kết thúc trong completion callback |
| Span send tồn tại rất lâu | Chờ consumer xử lý thay vì chờ broker xác nhận send | Chốt ranh giới send theo producer API |
| Batch trace có parent tùy tiện | Chọn context của message đầu tiên | Dùng Span Links cho nhiều producer contexts |
| Processing duration quá lớn | Đo cả thời gian nằm trong queue | Tách queue delay và handler duration |
| Message được đếm nhiều lần | Retry/redelivery không được phân biệt | Xác định metric đếm lần gửi, lần giao hay lần xử lý |
| Trace bị đứt sau retry | Broker hoặc ứng dụng không giữ propagation headers | Kiểm tra quy tắc retry và dead-letter |
| Metrics tăng số time series nhanh | Dùng message ID hoặc correlation ID làm attributes | Chỉ dùng dimensions có cardinality thấp |
| Có span producer/consumer trùng nhau | Auto instrumentation và custom instrumentation cùng bao operation | Chọn một lớp sở hữu span operation |
| Sampled flag bật nhưng không có trace | Exporter, Collector hoặc backend không lưu trace | Kiểm tra toàn bộ pipeline trace |

## 14. Checklist triển khai messaging instrumentation

- [ ] Xác định broker, client library và kiểu nhận message đang sử dụng.
- [ ] Phân biệt send, receive, process và settle.
- [ ] Dùng SpanKind.PRODUCER cho send và SpanKind.CONSUMER cho receive/process.
- [ ] Đặt messaging.system, messaging.destination.name và operation attributes theo convention.
- [ ] Inject trace context vào message headers trước khi gửi.
- [ ] Extract trace context từ headers khi nhận.
- [ ] Dùng Context đã extract làm parent cho xử lý một message.
- [ ] Dùng Span Links khi một batch liên kết với nhiều producer traces.
- [ ] Giữ producer span đến khi thao tác gửi hoàn tất theo API.
- [ ] Giữ process span đến khi handler hoàn tất.
- [ ] Đo send, processed, failed và processing duration bằng metrics.
- [ ] Không đưa message ID hoặc trace ID vào metric attributes.
- [ ] Đo queue delay riêng với processing duration.
- [ ] Phân biệt retry, redelivery, ack và dead-letter.
- [ ] Kiểm tra propagation, parent/link relationship và status trên trace thực tế.
- [ ] Tránh span trùng với auto instrumentation.
- [ ] Không ghi payload hoặc thông tin bí mật vào telemetry.

## Kết luận

Đo gửi, nhận và xử lý thông điệp cần tách rõ producer operation, consumer receive và message processing. Producer span mô tả việc gửi và inject trace context vào headers; consumer extract context để tạo process span hoặc dùng links khi xử lý batch từ nhiều trace. Metrics bổ sung số lượng, tỷ lệ lỗi và processing duration, trong khi queue delay cần được đo riêng để xác định backlog. Khi dùng messaging semantic conventions, giữ Context đúng và tránh span trùng với instrumentation tự động, trace sẽ mô tả được hành trình message xuyên broker và các dịch vụ Java/Spring Boot.
