# Công việc tách rời, xử lý theo lô và lựa chọn trace mới

Trong ứng dụng Java/Spring Boot, một request có thể tạo ra công việc tiếp tục chạy sau khi HTTP response đã được trả về. Ví dụ, dịch vụ đơn hàng ghi nhận đơn mới rồi đưa thông điệp vào queue để gửi email, cập nhật chỉ mục tìm kiếm hoặc đồng bộ kho. Một worker khác nhận thông điệp sau vài giây hoặc vài phút. Với xử lý theo lô, một worker có thể gom nhiều message từ nhiều request khác nhau và xử lý trong cùng một lần chạy.

Các tình huống này đặt ra câu hỏi về cách tổ chức trace: công việc nền nên tiếp tục trace của request ban đầu, bắt đầu một trace mới có liên kết tới nguồn kích hoạt, hay tạo một trace mới hoàn toàn độc lập? Câu trả lời phụ thuộc vào quan hệ nhân quả, thời gian tách rời, số lượng nguồn đầu vào và mục tiêu chẩn đoán.

## Công việc tách rời thay đổi cấu trúc trace như thế nào?

Với lời gọi đồng bộ, span con thường là cách tự nhiên để mô tả một thao tác nằm trong thời gian xử lý của span cha. Nhưng công việc được đưa vào queue có thể bắt đầu sau khi span request đã kết thúc. Giữ request span mở chỉ để chờ worker thường làm sai lệch thời lượng request, giữ tài nguyên lâu và gắn vòng đời của hai tiến trình vào nhau.

Ví dụ, `order-service` nhận request, lưu đơn hàng và publish message. `notification-worker` xử lý message ở thời điểm sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant Q as Message Broker
    participant W as Notification Worker
    C->>O: POST /orders
    Note over O: SERVER span: POST /orders
    O->>Q: Publish OrderCreated + trace context
    O-->>C: 202 Accepted
    Note over W: Worker bắt đầu khi message được nhận
    Q->>W: Deliver OrderCreated
    W->>W: Process notification
```

Span của worker có thể liên hệ với span producer theo hai cách chính:

- **Parent-child:** worker span tiếp tục trace gốc khi công việc là phần tiếp nối trực tiếp của thao tác ban đầu và một parent duy nhất mô tả đúng quan hệ.
- **Span link:** worker span có trace riêng nhưng liên kết tới span producer khi công việc đã tách rời về thời gian/vòng đời, hoặc khi có nhiều message đầu vào cùng tạo nên một lần xử lý.

Với batch gồm nhiều message, một span không thể có nhiều parent. Span links biểu diễn nhiều quan hệ nhân quả mà không ép các message thành một cây parent-child giả tạo.

## Khi nào tiếp tục trace bằng parent-child?

Dùng parent-child khi công việc nền là một phần trực tiếp của thao tác hiện tại và việc giữ cùng trace giúp trả lời câu hỏi đầu cuối. Ví dụ, một tác vụ async bắt đầu ngay từ request, thời gian xử lý ngắn, và nhóm muốn thấy nó như một nhánh trong cùng trace.

```text
Trace: POST /orders
└── SERVER: POST /orders
    └── INTERNAL: order.create
        └── INTERNAL: order.prepare-receipt
```

Trong trường hợp này, `order.prepare-receipt` là span con nếu context của request được capture lúc submit và restore khi worker chạy. Dùng parent-child giúp người vận hành thấy thao tác nền trong cùng trace với request.

Tuy nhiên, không phải cứ công việc được khởi tạo từ request thì phải là span con. Nếu worker chỉ xử lý sau một khoảng trì hoãn, có retry độc lập, được lưu bền vững hoặc có thể chạy sau khi request đã hoàn tất từ lâu, một trace riêng có link tới nguồn tạo công việc thường phản ánh vòng đời tốt hơn.

## Khi nào bắt đầu trace mới và dùng span link?

Bắt đầu trace mới khi công việc có vòng đời độc lập với request ban đầu, cần được quan sát riêng hoặc có thể được kích hoạt bởi nhiều nguồn. Span mới có trace ID riêng; link lưu quan hệ với span đã tạo công việc.

Các trường hợp phù hợp gồm:

- Message được xử lý sau một khoảng chờ dài trong broker.
- Tác vụ có retry hoặc redelivery độc lập sau khi request gốc đã kết thúc.
- Một worker gom nhiều message từ nhiều trace để xử lý theo lô.
- Một job được kích hoạt bởi lịch chạy, nhưng cần liên kết với các sự kiện hoặc dữ liệu đầu vào đã thu thập trước đó.
- Một pipeline xử lý nhiều bước độc lập, trong đó một bước hợp nhất dữ liệu từ nhiều nguồn.

Ví dụ một worker batch nhận ba message từ ba request khác nhau:

```text
Trace A: POST /orders ── producer span A ─┐
Trace B: POST /orders ── producer span B ─┼── links
Trace C: POST /orders ── producer span C ─┘
                                           |
                                           v
                                New trace: batch.process
```

Span `batch.process` là root span của trace mới và có links tới các producer span. Người vận hành có thể mở trace batch để xem xử lý tổng thể, sau đó theo link quay lại từng trace tạo message.

## Truyền context qua message metadata

Để consumer có thể tiếp tục trace hoặc tạo link, producer phải truyền context trong message headers hoặc metadata. Với HTTP, W3C Trace Context thường dùng `traceparent` và `tracestate`; với message broker, các giá trị tương ứng được đặt vào carrier mà client thư viện cung cấp.

OpenTelemetry dùng `TextMapPropagator` để inject context vào carrier và extract context từ carrier. Ví dụ producer inject context vào map headers:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.Map;

public final class MessageTraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    public static void inject(OpenTelemetry openTelemetry,
                              Map<String, String> headers) {
        openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);
    }
}
```

Đoạn mã sử dụng propagator được cấu hình trong `OpenTelemetry` để inject các trường như `traceparent`, `tracestate` và baggage nếu propagator tương ứng được bật. Trong ứng dụng thực tế, carrier có thể là Kafka headers, RabbitMQ properties hoặc metadata của một thư viện messaging khác; cần chuyển đổi kiểu dữ liệu header theo API của client.

Không tự ghép trace ID hoặc span ID thành header theo định dạng riêng. Dùng propagator để đảm bảo định dạng, flags và state tương thích giữa các dịch vụ.

## Consumer tiếp tục trace bằng parent context

Với message đơn lẻ khi muốn tiếp tục trace của producer, consumer extract context rồi đặt nó làm parent cho consumer span:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Map;

public void consumeOne(Map<String, String> headers, Message message) {
    TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

    Context extracted = openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), headers, getter);

    Span span = tracer.spanBuilder("orders.process")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        process(message);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

`Context.root()` là context nền để extract, tránh vô tình kế thừa context không liên quan từ thread worker. `setParent(extracted)` đặt context producer làm parent. Span consumer và producer vì vậy thuộc cùng trace. Ví dụ rút gọn bỏ qua phần khai báo dependency và kiểu `Message`; trong ứng dụng thật nên tái sử dụng getter/propagator thay vì tạo lại ở mỗi message.

## Consumer tạo trace mới và liên kết producer bằng span link

Nếu công việc cần trace độc lập, consumer vẫn extract context để lấy `SpanContext`, nhưng không đặt nó làm parent. Thay vào đó, tạo span mới với `setNoParent()` và thêm link:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext producerContext = Span.fromContext(extracted).getSpanContext();

var builder = tracer.spanBuilder("orders.process-detached")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent();

if (producerContext.isValid()) {
    builder.addLink(producerContext);
}

Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    process(message);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`setNoParent()` yêu cầu SDK tạo span không có parent; `addLink()` lưu quan hệ tới producer span. Trace ID của consumer span sẽ mới, còn link giữ thông tin trace/span nguồn. Chỉ thêm link khi `SpanContext` hợp lệ. Nếu message không có context hợp lệ, consumer vẫn có thể tạo trace mới nhưng không có link nguồn.

Link không phải parent và không làm span consumer trở thành span con trong cây của producer. Backend có thể hiển thị links ở phần liên kết của span; khả năng truy vấn hoặc điều hướng theo link tùy backend.

## Xử lý theo lô với nhiều nguồn đầu vào

Khi một worker nhận một batch gồm nhiều message, mỗi message có thể mang một context khác nhau. Không chọn tùy tiện context của message đầu tiên làm parent cho cả batch vì các message còn lại có thể thuộc trace khác.

Mô hình thường phù hợp là một root span mới cho lần xử lý batch và một link cho mỗi context nguồn hợp lệ:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processBatch(List<Message> messages) {
    var builder = tracer.spanBuilder("orders.batch.process")
            .setSpanKind(SpanKind.CONSUMER)
            .setNoParent();

    for (Message message : messages) {
        Context extracted = extractContext(message.headers());
        SpanContext source = Span.fromContext(extracted).getSpanContext();
        if (source.isValid()) {
            builder.addLink(source);
        }
    }

    Span batchSpan = builder.startSpan();
    try (Scope scope = batchSpan.makeCurrent()) {
        batchSpan.setAttribute("messaging.batch.message_count", messages.size());
        processMessages(messages);
    } catch (RuntimeException exception) {
        batchSpan.recordException(exception);
        batchSpan.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        batchSpan.end();
    }
}
```

Ví dụ dùng một root span cho batch và thêm links tới từng producer span. Thuộc tính số lượng message mô tả batch; không ghi payload hoặc dữ liệu nhạy cảm của từng message vào span. Với batch rất lớn, số lượng links cũng cần được giới hạn và đánh giá theo giới hạn SDK/backend.

Nếu xử lý từng message bên trong batch có thời gian hoặc kết quả cần quan sát riêng, có thể tạo span con cho từng đơn vị xử lý hoặc nhóm con. Cần cân bằng số span với kích thước batch để trace không trở nên quá lớn. Một lựa chọn khác là tạo event cho các mốc tổng hợp như batch bắt đầu, batch hoàn tất hoặc số message lỗi, đồng thời dùng metrics cho số lượng và tỷ lệ thành công.

## Chọn parent, link hay trace độc lập

| Tình huống | Mô hình phù hợp | Lý do |
| --- | --- | --- |
| Tác vụ async ngắn, là phần trực tiếp của request | Parent-child | Cùng một lần xử lý đầu cuối, một nguồn cha rõ ràng. |
| Message được xử lý sau khi request đã kết thúc | Trace mới + link | Worker có vòng đời độc lập nhưng cần truy ngược nguồn tạo message. |
| Batch gom message từ nhiều trace | Trace mới + nhiều links | Một span không thể có nhiều parent; links biểu diễn nhiều nguồn. |
| Job định kỳ không có request/message kích hoạt | Trace mới độc lập | Không có parent nguồn; mỗi lần chạy là một lần thực thi mới. |
| Tác vụ nền có context nguồn nhưng không cần truy vết ngược | Trace mới độc lập | Chỉ dùng khi chủ đích vận hành không cần liên kết nguồn; cân nhắc mất khả năng điều tra quan hệ nhân quả. |
| Consumer xử lý message ngay và muốn một trace xuyên producer-consumer | Parent-child | Trace biểu diễn toàn bộ hành trình message. |

Không có ngưỡng thời gian cố định để quyết định parent hay link. Hãy xét vòng đời nghiệp vụ, khả năng retry, độ trễ queue, số nguồn đầu vào và cách nhóm muốn điều tra sự cố. Một message được xử lý nhanh vẫn có thể là công việc tách rời; một tác vụ kéo dài vẫn có thể là parent-child nếu nó thực sự là phần tiếp nối của một thao tác duy nhất và giữ request span mở là phù hợp với mô hình vận hành.

## Retry, redelivery và idempotency

Message có thể được giao lại nhiều lần do timeout, worker crash hoặc chính sách retry. Mỗi lần xử lý nên có span riêng để phân biệt lần thử, thời lượng và kết quả. Có thể liên kết span của lần retry với context producer ban đầu hoặc với span lần thử trước, tùy câu hỏi cần trả lời.

Không tái sử dụng cùng một span đã kết thúc cho nhiều lần xử lý. Mỗi attempt là một lần thực thi mới và cần span mới. Dùng attributes có kiểm soát như số lần thử hoặc loại kết quả; tránh đưa message ID có cardinality cao vào metric labels. Bảo đảm logic nghiệp vụ idempotent vì tracing chỉ giúp quan sát, không ngăn message được xử lý lặp.

Khi retry tạo ra một trace mới cho mỗi attempt, links giúp giữ quan hệ tới producer hoặc lần xử lý trước. Khi retry là một phần trong cùng một lần xử lý đang diễn ra, có thể dùng span con cho mỗi attempt. Hãy chọn một mô hình nhất quán và đặt tên span rõ ràng, ví dụ `orders.process` với thuộc tính `messaging.message.delivery_attempt` nếu Semantic Conventions của phiên bản đang dùng quy định thuộc tính đó.

## Context và Baggage trong công việc tách rời

Trace context giúp xác định quan hệ giữa span. Baggage có thể mang thêm một số metadata nhỏ như `workflow.name=checkout` hoặc `request.class=priority` nếu downstream thực sự cần. Khi truyền qua message broker, propagator có thể inject cả trace context và baggage vào headers.

Không truyền token, session, dữ liệu cá nhân hoặc payload nghiệp vụ trong Baggage. Message broker có thể lưu metadata lâu hơn vòng đời request; dữ liệu không cần thiết có thể tiếp tục tồn tại trong queue, log hoặc hệ thống downstream. Chỉ dùng allowlist và giới hạn kích thước header.

Nếu consumer tạo trace mới nhưng vẫn cần một giá trị Baggage để xử lý, có thể extract context rồi đọc giá trị được cho phép, sau đó đưa nó vào context mới theo chính sách. Không mặc định copy toàn bộ Baggage nguồn vào mọi trace mới.

## Những lỗi thiết kế thường gặp

- **Giữ request span mở để chờ queue:** làm thời lượng request phản ánh thời gian chờ worker, giữ tài nguyên và ghép hai vòng đời không cần thiết.
- **Luôn dùng parent-child cho mọi message:** batch có nhiều nguồn không thể biểu diễn đúng bằng một parent duy nhất.
- **Không truyền context vào message:** consumer mất khả năng liên hệ với producer dù trace vẫn được tạo ở hai phía.
- **Dùng context của message đầu tiên làm parent cho cả batch:** các message khác trace bị gắn vào một cây không chính xác.
- **Tạo trace mới nhưng không link nguồn:** công việc độc lập nhưng mất đường truy ngược nguyên nhân kích hoạt.
- **Tái sử dụng span giữa các lần retry:** span đã kết thúc không đại diện cho lần thực thi mới.
- **Tạo quá nhiều span cho từng record:** batch trace quá lớn; cân nhắc nhóm, event hoặc metrics.
- **Đưa payload hoặc dữ liệu nhạy cảm vào headers/Baggage:** tăng rủi ro rò rỉ và kích thước message.

## Kiểm chứng mô hình trace

Trong môi trường thử nghiệm, hãy tạo một request phát message rồi kiểm tra consumer trace ở Collector hoặc backend:

1. Xác nhận producer inject `traceparent` vào message headers.
2. Xác nhận consumer extract được `SpanContext` hợp lệ.
3. Với parent-child, kiểm tra producer và consumer span có cùng Trace ID và parent span ID đúng.
4. Với trace mới + link, kiểm tra consumer span có Trace ID mới và link trỏ tới producer Trace ID/Span ID.
5. Với batch, kiểm tra một batch span có links tới các context nguồn hợp lệ; không có một parent tùy tiện đại diện cho tất cả message.
6. Thử message không có context, context sai định dạng và redelivery để xác minh consumer vẫn xử lý an toàn.
7. Kiểm tra span được kết thúc khi thành công, exception, timeout hoặc cancellation.

Hãy quan sát cả hai phía producer và consumer. Nếu Trace ID không liên tục, kiểm tra header mapping và propagator. Nếu link không xuất hiện, kiểm tra `SpanContext.isValid()` và việc builder được cấu hình trước `startSpan()`. Nếu batch có quá nhiều links, giới hạn số nguồn hoặc chia batch theo nhóm có ý nghĩa.

## Nguyên tắc triển khai trong Java/Spring Boot

- Dùng parent-child cho tác vụ async trực tiếp có một nguồn cha rõ ràng và vòng đời liên quan chặt.
- Dùng trace mới cùng span link cho công việc tách rời, xử lý trễ hoặc có nhiều nguồn đầu vào.
- Dùng một root span cho mỗi lần chạy job độc lập; không tái sử dụng span giữa các lần chạy.
- Inject/extract context qua message headers bằng OpenTelemetry propagator, không tự định dạng trace header.
- Với batch, thu thập các `SpanContext` hợp lệ và thêm links thay vì chọn một parent tùy tiện.
- Tạo span riêng cho mỗi lần retry và giữ logic nghiệp vụ idempotent.
- Giới hạn kích thước batch, số links, attributes và Baggage để kiểm soát chi phí.
- Kết thúc span ở mọi đường đi và kiểm tra trace thực tế ở cả producer lẫn consumer.

Công việc tách rời và xử lý theo lô cần mô hình trace phản ánh đúng quan hệ nhân quả. Parent-child phù hợp khi công việc là phần tiếp nối trực tiếp của một thao tác; trace mới cùng span links phù hợp khi worker có vòng đời độc lập hoặc hợp nhất nhiều message. Trong Java/Spring Boot, hãy truyền context qua message metadata bằng propagator, chọn parent/link theo ngữ nghĩa công việc và kiểm tra trace đầu cuối để bảo đảm người vận hành có thể đi từ kết quả xử lý về đúng nguồn kích hoạt.
