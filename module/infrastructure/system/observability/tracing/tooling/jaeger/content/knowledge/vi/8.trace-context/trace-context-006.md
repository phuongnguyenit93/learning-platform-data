# Đọc trace qua hàng đợi thông điệp bằng quan hệ cha con hoặc span link

Khi một dịch vụ gửi message vào Kafka, RabbitMQ, Amazon SQS hoặc một message broker khác, công việc của producer và consumer thường diễn ra ở hai tiến trình, hai thời điểm và thậm chí hai trace khác nhau. Nếu chỉ instrument HTTP hoặc RPC, Jaeger có thể hiển thị trace kết thúc ở bước publish nhưng không nối được với xử lý message phía sau.

Để giữ mối liên hệ đó, producer cần đưa trace context vào metadata của message. Consumer đọc metadata này, khôi phục context và tạo span cho thao tác nhận hoặc xử lý message. Tùy mô hình xử lý, span consumer có thể là con của span producer hoặc liên kết với span producer bằng **span link**. OpenTelemetry khuyến nghị dùng link làm cách liên hệ mặc định cho messaging vì một consumer có thể xử lý nhiều message cùng lúc và bản thân span chỉ có một parent.

Jaeger v2 nhận trace theo OTLP và lưu các span cùng quan hệ của chúng. Jaeger không tự đọc header trong Kafka hay message broker để dựng quan hệ. Việc truyền và trích xuất context phải được thực hiện bởi ứng dụng, SDK hoặc instrumentation của hệ thống messaging.

## 1. Đường đi của trace context qua message broker

Một luồng bất đồng bộ điển hình gồm các bước:

1. Producer nhận một request hoặc một sự kiện đầu vào, tạo span cho thao tác gửi message.
2. Producer inject trace context hiện tại vào header hoặc metadata của message.
3. Broker lưu và chuyển tiếp message. Các intermediary cần giữ nguyên metadata truy vết gắn với message.
4. Consumer nhận message, extract trace context từ header.
5. Consumer tạo span cho thao tác xử lý message, sử dụng context đã extract làm parent hoặc tạo link tới context đó.
6. SDK xuất các span qua OTLP tới Jaeger hoặc OpenTelemetry Collector; Jaeger lưu và cho phép truy vấn trace.

~~~text
HTTP request
    |
    v
Producer service
    |
    | span: publish orders
    | inject traceparent / tracestate
    v
Message broker (Kafka / RabbitMQ / SQS)
    |
    | giữ message headers
    v
Consumer service
    |
    | extract message context
    | span: process orders
    | parent hoặc link tới producer
    v
OTLP receiver -> Jaeger v2 -> Trace storage -> Jaeger UI
~~~

Context phải được gắn vào chính message. Việc producer gửi một HTTP request tới broker có trace context không có nghĩa consumer sẽ tự nhận được context của request đó. Consumer có thể poll broker bằng một request khác, được broker gọi qua callback hoặc nhận message sau nhiều lần chuyển tiếp. Vì vậy, metadata truy vết cần đi cùng message qua các bước lưu trữ, retry và giao nhận.

## 2. Context nào cần được truyền

OpenTelemetry dùng propagator để mã hóa và giải mã context thành các cặp khóa/giá trị có thể mang theo message. Với W3C Trace Context, những trường thường gặp là:

| Trường | Ý nghĩa |
| --- | --- |
| **traceparent** | Phiên bản định dạng, trace ID, parent span ID và trace flags |
| **tracestate** | Dữ liệu trạng thái bổ sung của các hệ thống tracing tham gia |
| **baggage** | Metadata key/value tùy chọn được truyền xuyên suốt luồng xử lý |

**traceparent** giúp consumer biết message bắt nguồn từ trace nào và span nào. **tracestate** giữ thông tin vendor-specific nếu có. **baggage** có thể truyền thông tin nghiệp vụ cần thiết cho các thành phần phía sau, nhưng không nên dùng thay cho span attributes và không nên chứa token, mật khẩu, dữ liệu cá nhân hoặc thông tin nhạy cảm.

Không tự tạo một header chỉ chứa trace ID rồi kỳ vọng Jaeger ghép trace. Việc khôi phục context cần cả trace ID, span ID, flags và các trường liên quan theo định dạng propagator. Dùng cùng propagator ở producer và consumer để tránh sai khác về tên header hoặc cách mã hóa.

Các broker thường có vùng metadata riêng:

| Hệ thống | Nơi có thể mang context |
| --- | --- |
| Apache Kafka | Record headers |
| RabbitMQ / AMQP | Message properties hoặc headers |
| Amazon SQS | Message attributes |
| Google Cloud Pub/Sub | Message attributes |
| Azure Service Bus | Application properties |

Tên API và giới hạn kích thước metadata khác nhau theo broker. Khi dùng client library, hãy kiểm tra cách ghi và đọc header của đúng phiên bản client; đừng đưa trace context vào payload nghiệp vụ nếu broker đã có vùng metadata phù hợp.

## 3. Tạo span ở phía producer

Với một message đơn lẻ, span gửi message có thể đồng thời làm creation context của message. Producer tạo span với kind **PRODUCER**, đặt span đó thành context hiện hành rồi inject context vào header trước khi publish.

Ví dụ Java dưới đây dùng một **Map<String, String>** làm carrier trung gian để minh họa API OpenTelemetry. Trong ứng dụng thực tế, thay map bằng header hoặc message properties của Kafka, RabbitMQ, SQS hay SDK tương ứng.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.api.OpenTelemetry;

import java.util.HashMap;
import java.util.Map;

final class MessageTracing {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    static void publishOrder(
        OpenTelemetry openTelemetry,
        Tracer tracer,
        Broker broker,
        String orderId
    ) throws Exception {
        TextMapPropagator propagator =
            openTelemetry.getPropagators().getTextMapPropagator();

        Map<String, String> headers = new HashMap<>();
        Span sendSpan = tracer.spanBuilder("send orders")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();

        try (Scope scope = sendSpan.makeCurrent()) {
            sendSpan.setAttribute("messaging.destination.name", "orders");
            sendSpan.setAttribute("order.id", orderId);

            // Inject the current producer span into message metadata.
            propagator.inject(Context.current(), headers, SETTER);

            broker.publish(
                "orders",
                new Message(orderId, headers)
            );
        } catch (Exception exception) {
            sendSpan.recordException(exception);
            sendSpan.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            sendSpan.end();
        }
    }
}
~~~

**Broker** và **Message** trong đoạn code là kiểu giao diện minh họa cho adapter của ứng dụng, không phải lớp có sẵn trong OpenTelemetry. Phần quan trọng là thứ tự: tạo span producer, make current, inject vào metadata và sau đó mới gửi message. Nếu inject trước khi span gửi được tạo, message có thể mang context của span cha thay vì span gửi.

Trong ví dụ consumer, **Message** cũng là kiểu dữ liệu minh họa; **handleOrder** đại diện cho logic nghiệp vụ của ứng dụng. Khi chuyển sang Kafka hoặc RabbitMQ, adapter cần đọc đúng header của record/message và chuyển chúng thành carrier mà propagator có thể sử dụng.

Nếu gửi nhiều message trong một batch, mỗi message có thể cần một creation context riêng. Khi đó, instrumentation có thể tạo một span **create** cho từng message, inject context tương ứng vào từng message, rồi tạo span **send** cho thao tác batch và liên kết span send với các creation span. Nếu dùng chung một send span làm context cho tất cả message, consumer chỉ có thể truy về cùng một điểm tạo chung chứ không phân biệt từng message.

## 4. Extract context và tạo span ở phía consumer

Consumer dùng cùng propagator để extract context từ metadata của message. Với xử lý một message, có hai cách biểu diễn quan hệ:

- **Parent-child:** span xử lý đặt message creation context làm parent. Cách này có thể phù hợp với xử lý đơn message, khi không có một context hiện hành khác cần giữ lại.
- **Span link:** span xử lý giữ parent theo context hiện hành của consumer (nếu có) và thêm link tới message creation context. Đây là lựa chọn mặc định được khuyến nghị trong semantic conventions của OpenTelemetry.

Ví dụ Java extract context và tạo span consumer có link:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.api.OpenTelemetry;

import java.util.Map;

final class OrderConsumerTracing {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier == null ? java.util.List.of() : carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier == null ? null : carrier.get(key);
            }
        };

    static void process(
        OpenTelemetry openTelemetry,
        Tracer tracer,
        Message message
    ) {
        TextMapPropagator propagator =
            openTelemetry.getPropagators().getTextMapPropagator();

        Context messageContext = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );
        SpanContext creationContext =
            Span.fromContext(messageContext).getSpanContext();

        var builder = tracer.spanBuilder("process orders")
            .setSpanKind(SpanKind.CONSUMER)
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.message.id", message.id());

        if (creationContext.isValid()) {
            builder.addLink(
                creationContext,
                Attributes.of(
                    AttributeKey.stringKey("messaging.message.id"),
                    message.id()
                )
            );
        }

        // Preserve an active callback/request span as the parent, if present.
        Span processSpan = builder.startSpan();
        try (Scope scope = processSpan.makeCurrent()) {
            handleOrder(message);
        } catch (RuntimeException exception) {
            processSpan.recordException(exception);
            processSpan.setAttribute("error.type", exception.getClass().getName());
            processSpan.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            processSpan.end();
        }
    }
}
~~~

Trong ví dụ, **Context.root()** được dùng làm context nền khi extract để tránh vô tình trộn message context với context của thread đang chạy. Span consumer được tạo sau đó mà không gọi **setParent**; vì vậy OpenTelemetry dùng context hiện hành tại thời điểm tạo span làm parent. Nếu callback đang chạy trong một span HTTP hoặc một span khác, quan hệ đó được giữ lại, còn link thể hiện message đã dẫn tới công việc xử lý.

Nếu ứng dụng xử lý đúng một message trong một worker độc lập và không có ambient context cần giữ, có thể chọn parent-child trực tiếp:

~~~java
Span processSpan = tracer.spanBuilder("process orders")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .addLink(creationContext)
    .startSpan();
~~~

Chỉ dùng cách này khi mô hình xử lý và instrumentation đã xác định rõ parent của span consumer là creation context của message. Link vẫn được ghi để biểu diễn rõ message creation context theo messaging conventions. Không đặt message context làm parent một cách máy móc nếu consumer đang xử lý trong một request, callback hoặc workflow có context hiện hành quan trọng.

## 5. Khi nào dùng parent-child, khi nào dùng span link

Parent-child thể hiện một quan hệ phân cấp trực tiếp. Mỗi span chỉ có một parent, do đó quan hệ này phù hợp với một message và một nhánh xử lý có nguồn gốc rõ ràng. Producer và consumer có cùng trace ID khi consumer dùng creation context làm parent.

Span link thể hiện mối liên hệ nhân quả mà không ép hai span vào cùng một cây cha-con. Link có thể trỏ tới span thuộc trace khác. Một consumer span có thể có nhiều link tới nhiều message producer, trong khi vẫn giữ parent của context hiện hành.

| Tình huống | Quan hệ phù hợp | Lý do |
| --- | --- | --- |
| Một message được xử lý trong worker độc lập, không có parent khác | Có thể dùng parent-child | Mô hình một nguồn tạo và một thao tác xử lý |
| Consumer nhận một message trong callback của HTTP server span | Giữ HTTP span làm parent và link tới producer | Bảo toàn cả request kích hoạt callback và message gây ra công việc |
| Một consumer poll hoặc xử lý batch nhiều message | Span link tới từng creation context | Một span không thể có nhiều parent |
| Một message được nhiều consumer độc lập xử lý | Link hoặc parent tùy mô hình single-message | Không ép các nhánh consumer vào cùng một chuỗi thời gian |
| Fan-in từ nhiều queue hoặc nhiều producer | Span link | Một thao tác tổng hợp có nhiều nguyên nhân đầu vào |
| Công việc được lên lịch hoặc chạy sau một khoảng thời gian dài | Span link thường phù hợp | Quan hệ nhân quả tồn tại dù không cần kéo dài một trace cha-con |

Theo messaging semantic conventions, process/receive span nên link tới creation context của từng message mà nó xử lý. Chỉ trong trường hợp một message, process span mới có thể chọn creation context làm parent. Nếu xử lý diễn ra dưới một span hiện hành khác, cách mặc định là giữ span hiện hành làm parent và link tới message context.

~~~text
Một message:

Producer span
     |
     | parent-child (tùy chọn)
     v
Consumer process span

Batch hoặc ambient context:

HTTP / worker span ------ parent ------> Consumer batch span
                                             ^       ^
                                             |       |
                                       link tới A  link tới B
                                             |       |
                                       Producer A Producer B
~~~

Parent-child thường giúp đọc một trace đơn giản trong cùng trace view. Link giúp mô tả đồ thị phụ thuộc phức tạp hơn, có thể nối các trace khác nhau. Không nên tạo một span khổng lồ chỉ để làm mọi message trở thành con của một trace kéo dài; hãy chọn cấu trúc phản ánh đúng ranh giới công việc và thời gian xử lý.

## 6. Xử lý batch và nhiều message

Một lần poll của Kafka hoặc một lần nhận batch từ broker có thể trả về nhiều message. Mỗi message có creation context riêng, nhưng thao tác poll hoặc xử lý batch chỉ có một span. Vì vậy, consumer tạo một span cho batch và thêm link tới từng message context hợp lệ.

Ví dụ rút gọn:

~~~java
var builder = tracer.spanBuilder("process orders batch")
    .setSpanKind(SpanKind.CONSUMER);

for (Message message : messages) {
    Context extracted = propagator.extract(
        Context.root(),
        message.headers(),
        GETTER
    );
    SpanContext messageContext =
        Span.fromContext(extracted).getSpanContext();

    if (messageContext.isValid()) {
        builder.addLink(
            messageContext,
            Attributes.of(
                AttributeKey.stringKey("messaging.message.id"),
                message.id()
            )
        );
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    for (Message message : messages) {
        processOne(message);
    }
} finally {
    batchSpan.end();
}
~~~

Span link có thể mang attributes để nhận diện message liên quan, ví dụ message ID hoặc partition/offset. Chỉ đưa các thuộc tính cần thiết vào link; không sao chép payload hoặc dữ liệu nhạy cảm. Một số đường chuyển đổi hoặc API Jaeger legacy có thể không giữ đầy đủ link attributes; hãy giữ các ID cần truy vấn thêm trên span attributes của consumer. Với batch lớn, số lượng link cũng làm tăng kích thước span, vì vậy cần đặt giới hạn và cân nhắc chia batch theo khả năng xử lý.

Nếu mỗi message trong batch có một span xử lý riêng, có thể tạo một process span cho từng message và link từng span với creation context tương ứng. Cách này tăng độ chi tiết nhưng cũng tăng số lượng span. Chọn mô hình dựa trên yêu cầu chẩn đoán, chi phí telemetry và khả năng instrumentation của client library.

## 7. Thuộc tính messaging giúp đọc trace

Ngoài trace context, span producer/consumer cần có attributes mô tả hệ thống message và thao tác. Tên thuộc tính phụ thuộc phiên bản semantic conventions và instrumentation; các quy ước messaging hiện hành có thể khác tên thuộc tính của instrumentation cũ.

Những thuộc tính thường hữu ích:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **messaging.system.name** | kafka, rabbitmq, aws.sqs | Hệ thống messaging |
| **messaging.destination.name** | orders, payments | Queue hoặc topic |
| **messaging.operation.name** | send, process, receive | Tên thao tác cụ thể |
| **messaging.operation.type** | send, process, receive | Nhóm thao tác |
| **messaging.message.id** | msg-8f21 | Định danh message |
| **messaging.consumer.group.name** | order-workers | Consumer group |
| **messaging.destination.partition.id** | 4 | Partition nếu hệ thống có khái niệm partition |

Các thao tác messaging thường được mô tả bằng các span khác nhau. **create** và **send** thường dùng kind **PRODUCER**; **receive** trong mô hình pull thường dùng kind **CLIENT**; **process** trong callback hoặc handler thường dùng kind **CONSUMER**; **settle** cho ack/nack thường dùng kind **CLIENT**. Việc tách receive và process giúp phân biệt thời gian lấy message khỏi broker với thời gian chạy logic nghiệp vụ.

Với Kafka, có thể bổ sung thông tin hệ thống như topic, partition, offset hoặc consumer group theo semantic conventions dành riêng cho Kafka. Với RabbitMQ, thông tin exchange, routing key và queue có thể hữu ích. Chỉ ghi các giá trị có ý nghĩa chẩn đoán; tránh dùng payload, nội dung message hoặc mã định danh cá nhân làm span name.

Semantic conventions cho messaging vẫn có thể thay đổi theo phiên bản instrumentation. Một số bản cũ phát ra tên thuộc tính như **messaging.system**; quy ước mới có thể dùng **messaging.system.name**. Khi nâng cấp OpenTelemetry instrumentation, kiểm tra phiên bản semantic conventions được phát ra và cấu hình chuyển đổi nếu hệ thống truy vấn phụ thuộc vào tên cũ.

## 8. Retry, redelivery và dead-letter queue

Message broker có thể giao lại cùng một message sau timeout, lỗi consumer hoặc mất xác nhận. Các lần xử lý cần được nhận diện là những attempt khác nhau, nhưng vẫn phải giữ liên hệ với creation context ban đầu.

Một cách biểu diễn:

- Producer tạo message và inject context một lần vào message metadata.
- Mỗi lần consumer xử lý, tạo process span mới và link tới cùng message creation context.
- Nếu consumer retry nội bộ, tạo span hoặc event riêng cho từng attempt để phân biệt thời gian và kết quả.
- Khi chuyển message sang dead-letter queue, tạo span cho thao tác chuyển tiếp và giữ context ban đầu trong metadata của message mới.

Không ghi đè trace context ban đầu bằng context của một lần retry mà không có chủ đích. Nếu middleware tạo một span retry mới, có thể tạo context riêng cho lần chuyển tiếp và thêm link tới context gốc để giữ được cả hai mối quan hệ. Điều này giúp phân biệt nguyên nhân ban đầu với hành động retry hoặc dead-letter.

Khi phân tích, hãy xem:

1. Producer span có kết thúc thành công hay lỗi khi publish?
2. Message có được broker nhận và giữ metadata hay không?
3. Consumer có extract được trace context hợp lệ?
4. Có bao nhiêu lần process span được tạo cho cùng message ID?
5. Attempt nào thất bại, attempt nào hoàn tất, và message có bị chuyển sang dead-letter queue không?
6. Trace context có còn nguyên sau retry hoặc chuyển queue không?

Nếu broker tạo message mới khi redelivery hoặc chuyển dead-letter, message ID có thể thay đổi. Dùng thêm thuộc tính nghiệp vụ hoặc correlation ID không nhạy cảm để hỗ trợ điều tra, nhưng không thay thế trace context bằng một correlation ID tự chế.

## 9. Sampling và các trace bị đứt

Truyền đúng context không đồng nghĩa mọi span chắc chắn xuất hiện trong Jaeger. Head-based sampling có thể loại trace ngay khi producer bắt đầu; trace flags được truyền trong **traceparent** giúp downstream SDK áp dụng quyết định sampling tương ứng. Nếu producer không ghi trace, consumer có thể tiếp tục context nhưng Jaeger vẫn thiếu span ở đầu luồng.

Khi dùng span link giữa các trace khác nhau, sampling của từng trace có thể độc lập. Link không tự động ép Jaeger lưu trace nguồn hoặc trace đích. Nếu yêu cầu là giữ trace có lỗi hoặc một số loại message quan trọng, hãy thiết kế sampling ở SDK/Collector phù hợp và bảo đảm pipeline giữ đủ dữ liệu cần thiết cho tail sampling.

Khi trace producer có nhưng consumer không có:

- Kiểm tra consumer có thực sự nhận message không.
- Kiểm tra header traceparent có được broker giữ nguyên không.
- Kiểm tra propagator ở consumer có cùng định dạng với producer không.
- Kiểm tra sampling flags và cấu hình sampler ở hai dịch vụ.
- Kiểm tra exporter OTLP của consumer, receiver và processor trong pipeline Jaeger/Collector.
- Kiểm tra consumer span có được tạo trước khi xử lý hoặc sau khi context đã bị mất không.

Khi consumer span có nhưng không liên kết được với producer, kiểm tra span links trong dữ liệu xuất và trace ID/span ID được extract. Nếu producer và consumer được instrument bằng các SDK hoặc thư viện messaging khác nhau, hãy xác minh cả hai phía đang dùng cơ chế propagation tương thích.

## 10. Đọc parent và links trong Jaeger

Jaeger v2 dùng thuật ngữ OpenTelemetry cho dữ liệu trace. Trong giao diện, mở trace và chọn span để xem attributes, events, Resource và Links nếu span có khai báo. Một link có thể tham chiếu span thuộc trace ID khác, do đó link không có nghĩa hai span nhất thiết nằm trong cùng một trace tree.

Jaeger có mô hình tham chiếu lịch sử từ OpenTracing. Khi chuyển đổi dữ liệu, span links của OpenTelemetry được biểu diễn bằng span references với quan hệ **FOLLOWS_FROM** trong mô hình Jaeger legacy. UI Jaeger v2 dùng nhãn OpenTelemetry **Links**; API hoặc storage cũ có thể vẫn thể hiện thuật ngữ reference.

Khi đọc trace:

1. Mở producer trace và xác định span gửi message, destination, message ID và thời điểm publish.
2. Mở consumer trace hoặc span xử lý và xem parent của nó.
3. Kiểm tra Links để tìm trace ID/span ID của message creation context.
4. So sánh timestamp giữa producer, thời điểm message được nhận và process span để ước lượng thời gian chờ trong broker.
5. Với batch, xác nhận consumer span có nhiều link tới các message đầu vào.
6. Với retry, so sánh các process span theo message ID và các thuộc tính attempt nếu ứng dụng ghi nhận.

Nếu UI không hiển thị link theo cách mong đợi, kiểm tra OTLP payload hoặc dữ liệu trả về từ Query API để xác định link có được tạo và giữ qua pipeline hay không. Processor có thể lọc span hoặc biến đổi dữ liệu; exporter và storage cũng cần hỗ trợ mô hình trace đang dùng.

## 11. Chẩn đoán các lỗi propagation thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Producer trace không nối với consumer | Context không được inject vào message | Kiểm tra header/metadata sau khi publish |
| Consumer có trace mới với trace ID khác | Consumer không extract được message context hoặc tạo span không dùng context đã extract | Kiểm tra propagator, getter và cách khởi tạo SpanBuilder |
| Consumer span có parent sai | Context hiện hành của thread bị dùng nhầm làm parent | Extract từ Context.root và chọn parent/link theo mô hình xử lý |
| Batch chỉ liên kết với một producer | Dùng một parent hoặc một context chung cho cả batch | Tạo link tới creation context của từng message |
| Trace bị đứt sau retry | Middleware không giữ header hoặc tạo message mới mà bỏ metadata cũ | Kiểm tra header trên message retry và dead-letter |
| Có trace nhưng không thấy span consumer | Consumer không xử lý message, sampling loại span hoặc exporter lỗi | Kiểm tra consumer logs, sampler, OTLP exporter và Collector |
| Links mất sau Collector | Processor lọc span/link hoặc dữ liệu bị chuyển đổi | So sánh span trước/sau pipeline và kiểm tra exporter/storage |
| Có nhiều span producer/consumer lặp lại | Instrumentation tự động và instrumentation thủ công cùng tạo span cho một operation | Chọn một lớp instrumentation chịu trách nhiệm hoặc cấu hình loại trừ |

Khi dùng OpenTelemetry Java Agent, kiểm tra thư viện Kafka/RabbitMQ tương ứng có instrumentation được hỗ trợ và phiên bản client có tương thích không. Nếu instrumentation tự động đã inject/extract context, không thêm một lớp thủ công thứ hai mà không kiểm tra hành vi, nếu không có thể tạo span trùng hoặc ghi đè header.

## 12. Bài thực hành

Tạo hai ứng dụng Java: **order-producer** và **order-consumer**. Producer nhận request HTTP, tạo span gửi message vào topic **orders** và inject trace context vào message headers. Consumer nhận message, extract context và tạo span xử lý. Dùng Jaeger v2 hoặc OpenTelemetry Collector để nhận trace qua OTLP.

Thực hiện các tình huống:

1. Gửi một message và cấu hình consumer dùng message creation context làm parent. Xác nhận producer và consumer nằm trong cùng trace.
2. Chuyển consumer sang cách tạo span có parent hiện hành và link tới producer. Xác nhận link trỏ tới creation context của message.
3. Gửi một batch gồm nhiều message với creation context riêng. Tạo một consumer batch span và thêm link tới từng message context.
4. Gửi message trong một HTTP callback hoặc một workflow đang có span hiện hành. Giữ ambient span làm parent và thêm link tới message.
5. Mô phỏng lỗi consumer rồi retry. Quan sát các process span, message ID và link tới producer.
6. Chuyển một message sang dead-letter queue và kiểm tra trace context có được giữ trong metadata không.
7. Tắt propagation ở consumer, so sánh trace trước và sau để nhận biết dấu hiệu mất context.

Kết quả mong đợi là người học có thể giải thích vì sao message cần mang trace context riêng, biết cách inject/extract bằng OpenTelemetry Java API, chọn parent-child hoặc span link theo mô hình xử lý, đọc được batch và retry trong Jaeger, và xác định được chặng làm mất quan hệ producer-consumer.

## 13. Tài liệu tham khảo

- [OpenTelemetry – Semantic conventions for messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): context propagation, producer/consumer spans, links và batch.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): cách truyền context qua ranh giới tiến trình và dịch vụ.
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/): định dạng traceparent và tracestate dùng trong propagation.
- [OpenTelemetry Java – TextMapPropagator](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/propagation/TextMapPropagator.java): API inject/extract context vào carrier.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): SpanContext, parent, span links và SpanBuilder.
- [Jaeger v2.23 – Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/): cách Jaeger ánh xạ OpenTelemetry Links và Resource.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): gửi OTLP trace và xem dữ liệu trong Jaeger UI.
