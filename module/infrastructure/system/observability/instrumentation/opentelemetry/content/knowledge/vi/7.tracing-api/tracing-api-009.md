# Thêm liên kết bằng addLink và chọn đúng thời điểm

Trong ứng dụng Java/Spring Boot, không phải mọi quan hệ giữa các thao tác đều phù hợp với mô hình span cha-con. Một tác vụ có thể tổng hợp nhiều message đến từ các trace khác nhau; một công việc nền có thể tiếp tục sau khi request ban đầu đã kết thúc; hoặc một span cần tham chiếu đến một thao tác liên quan mà không trở thành con của thao tác đó. OpenTelemetry cung cấp **span link** để biểu diễn những quan hệ này.

Với OpenTelemetry Java API, ta khai báo liên kết bằng phương thức addLink trên SpanBuilder trước khi gọi startSpan(). Cùng lúc, setStartTimestamp cho phép đặt thời điểm bắt đầu thực tế khi span được tạo muộn hơn sự kiện mà nó đại diện. Chọn đúng giữa parent-child, link và timestamp giúp trace phản ánh đúng quan hệ nhân quả và thời gian xử lý, đặc biệt trong hệ thống bất đồng bộ và messaging.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, bài học tập trung vào cách dùng addLink và timestamp trong Java/Spring Boot để chẩn đoán luồng yêu cầu xuyên dịch vụ. Các ví dụ giả định ứng dụng đã có OpenTelemetry API/SDK hoặc Java agent cung cấp Tracer, context propagation và exporter.

## 1. Parent-child và link biểu diễn hai loại quan hệ khác nhau

Một trace thường có cấu trúc cây. Span con được tạo trong context hiện tại sẽ kế thừa span cha. Cấu trúc này phù hợp khi một thao tác trực tiếp gọi hoặc thực hiện một phần công việc của thao tác khác.

Span link biểu diễn một mối liên hệ đến span khác mà không biến span được liên kết thành parent. Một span có thể chứa nhiều link, vì vậy link phù hợp với các quan hệ một-nhiều hoặc nhiều-một mà cây cha-con không thể diễn tả rõ.

~~~mermaid
flowchart TD
    A["Trace A: HTTP request"] --> B["Span A1: publish message"]
    C["Trace B: HTTP request"] --> D["Span B1: publish message"]
    E["Trace C: HTTP request"] --> F["Span C1: publish message"]
    G["Trace D: Batch consumer span"]
    B -. link .-> G
    D -. link .-> G
    F -. link .-> G
~~~

Trong sơ đồ, batch consumer là một span mới có liên kết đến ba span nguồn. Nó không có ba parent và cũng không phải con của một request duy nhất.

| Đặc điểm | Parent-child | Span link |
|---|---|---|
| Ý nghĩa | Span con là một phần trong luồng thực thi của parent | Span có quan hệ với một span khác |
| Số lượng | Một span có tối đa một parent | Một span có thể có nhiều link |
| Trace ID | Span con thường cùng Trace ID với parent | Link có thể trỏ đến span thuộc trace khác |
| Cấu trúc | Tạo cây span trong trace | Tạo quan hệ tham chiếu giữa các span |
| Ví dụ | Controller gọi service rồi service gọi database | Batch xử lý message từ nhiều trace độc lập |

Không dùng link chỉ vì muốn thêm metadata. Nếu hai thao tác thực sự nằm trong cùng một luồng thực thi và có quan hệ cha-con, hãy truyền context và tạo span con. Link dành cho quan hệ có ý nghĩa nhưng không phù hợp với parent-child.

## 2. Khi nào nên dùng addLink?

Các tình huống thường gặp:

- **Batch hoặc fan-in:** một consumer gom nhiều message từ các request khác nhau rồi xử lý trong một tác vụ. Span xử lý batch có thể liên kết đến context của từng message.
- **Tác vụ nền tách khỏi request:** request tạo công việc nền, sau đó worker xử lý độc lập. Nếu worker bắt đầu một trace mới, link có thể giữ mối liên hệ đến request đã khởi tạo công việc.
- **Workflow phối hợp nhiều nguồn:** một bước tổng hợp kết quả từ nhiều dịch vụ hoặc nhiều trace độc lập.
- **Tham chiếu đến một thao tác liên quan:** một span cần chỉ ra công việc đã kích hoạt nó nhưng không nên kế thừa parent của công việc đó.

Với một message đơn lẻ, nếu consumer tiếp tục context được truyền từ producer, thường nên extract context và đặt nó làm parent của consumer span. Nếu một batch chứa nhiều message với nhiều context, không thể chọn tất cả làm parent; dùng span mới và thêm link cho từng context.

### 2.1 Ví dụ quan hệ cho một message và một batch

~~~text
Một message:
Producer span
  └── Consumer span             (parent-child qua propagation)

Nhiều message từ các trace:
Trace A: Producer A ─────────┐
Trace B: Producer B ─────────┼── Batch consumer span (nhiều links)
Trace C: Producer C ─────────┘
~~~

Mô hình thứ nhất phù hợp khi một message có một context nguồn rõ ràng. Mô hình thứ hai phù hợp khi một thao tác xử lý tổng hợp nhiều nguồn độc lập. Không chọn tùy tiện một message làm parent cho cả batch, vì các message còn lại sẽ mất quan hệ tham chiếu trực tiếp.

## 3. Dùng SpanBuilder.addLink trong Java

Trong Java API, addLink được gọi trên SpanBuilder. Có hai dạng phổ biến:

~~~java
SpanBuilder builder = tracer.spanBuilder("batch.process");
builder.addLink(sourceSpanContext);
~~~

Hoặc thêm attributes mô tả mối liên hệ:

~~~java
builder.addLink(
    sourceSpanContext,
    Attributes.of(
        AttributeKey.longKey("batch.item.index"), 0L
    )
);
~~~

Tham số đầu tiên là SpanContext, chứa Trace ID, Span ID và trace flags của span được liên kết. Tham số thứ hai là Attributes tùy chọn cho link. Link attributes nên mô tả mối quan hệ, ví dụ vị trí message trong batch hoặc loại quan hệ. Tránh đưa payload, token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào attributes.

### 3.1 Lấy SpanContext từ Context đã extract

Khi nhận message, ứng dụng thường trích xuất context từ header bằng propagator. Sau đó lấy SpanContext:

~~~java
Context extractedContext = propagator.extract(
    Context.root(),
    message.headers(),
    getter
);

SpanContext sourceSpanContext =
    Span.fromContext(extractedContext).getSpanContext();

if (sourceSpanContext.isValid()) {
    // Có thể dùng sourceSpanContext làm parent hoặc link.
}
~~~

Span.fromContext(...) lấy span đang nằm trong context. Nếu context không có span hợp lệ, SpanContext sẽ không hợp lệ; cần bỏ qua link đó thay vì tạo một liên kết giả. Không tự tạo Trace ID hoặc Span ID bằng chuỗi ngẫu nhiên để giả lập context.

### 3.2 Tạo batch span với nhiều link

Ví dụ sau tạo một span consumer mới cho batch và liên kết đến context của từng message:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.List;

public void processBatch(List<Message> messages, Tracer tracer) {
    SpanBuilder builder = tracer.spanBuilder("orders.process-batch")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

    for (int index = 0; index < messages.size(); index++) {
        Context messageContext = extractContext(messages.get(index));
        SpanContext source = Span.fromContext(messageContext)
            .getSpanContext();

        if (source.isValid()) {
            builder.addLink(
                source,
                Attributes.of(
                    AttributeKey.longKey("batch.item.index"),
                    (long) index
                )
            );
        }
    }

    Span span = builder.startSpan();
    try (Scope scope = span.makeCurrent()) {
        handleMessages(messages);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Các hàm extractContext, handleMessages và kiểu Message đại diện cho adapter của ứng dụng. Phần quan trọng là:

1. Tạo builder cho một thao tác batch.
2. Dùng setNoParent() để không kế thừa một message context bất kỳ làm parent.
3. Extract context của từng message.
4. Chỉ thêm link khi SpanContext hợp lệ.
5. Thêm link trước startSpan().
6. Bắt đầu span và xử lý batch trong scope.
7. Kết thúc span kể cả khi xử lý gặp lỗi.

Nếu batch rỗng hoặc không có message nào mang context hợp lệ, span vẫn có thể được tạo để đo thao tác batch; nó chỉ không có các link nguồn. Không nên thêm link đến invalid SpanContext.

### 3.3 Link attributes và giới hạn cardinality

Link attributes có thể giúp phân biệt vai trò của các liên kết. Ví dụ batch.item.index chỉ ra vị trí message trong batch. Chọn thuộc tính có ý nghĩa và kích thước nhỏ. Không thêm toàn bộ nội dung message hoặc giá trị có độ biến thiên cao nếu backend phải lập chỉ mục chúng.

Span link vốn đã chứa Trace ID và Span ID của span nguồn. Không cần sao chép các ID này thành attributes thủ công. Nếu cần liên kết với một message ID để tra cứu, hãy đánh giá chính sách lưu trữ, phân quyền và dữ liệu nhạy cảm trước khi ghi.

## 4. Links phải được thêm trước startSpan

Một chi tiết quan trọng của Java API là addLink thuộc SpanBuilder, vì vậy các liên kết cần được cung cấp trước khi gọi startSpan(). Sau khi span đã được tạo, builder không còn điều khiển span đang chạy.

Trình tự đúng:

~~~java
SpanBuilder builder = tracer.spanBuilder("batch.process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER);

builder.addLink(sourceSpanContext);

Span span = builder.startSpan();
~~~

Không có thao tác tương đương để gọi span.addLink(...) trên span đã được bắt đầu trong API này. Nếu quan hệ nguồn chỉ được phát hiện sau khi span đã chạy, cần cân nhắc thiết kế lại thời điểm tạo span hoặc biểu diễn thông tin đó bằng event/attribute phù hợp. Không nên tạo một span giả chỉ để gắn link muộn.

### 4.1 Vì sao thời điểm thêm link có thể ảnh hưởng sampling?

Sampler được gọi khi span được tạo. Thông tin có sẵn ở thời điểm đó có thể bao gồm parent context, SpanKind, tên, attributes và links được cung cấp cho builder. Một sampler tùy chỉnh có thể dùng links để quyết định có ghi nhận span hay không.

Vì vậy, nếu sampling policy cần biết batch đến từ những trace nào, phải thêm links trước startSpan(). Thêm link sau khi sampling đã quyết định là quá muộn. Các sampler mặc định không nhất thiết dùng link để đưa ra quyết định; đây là khả năng dành cho chính sách tùy chỉnh.

### 4.2 Links không thay thế context propagation

Propagation truyền context qua ranh giới tiến trình để dịch vụ nhận có thể tiếp tục trace. Links chỉ mô tả quan hệ giữa các span đã có context. Nếu không inject/extract context, dịch vụ nhận sẽ không có SpanContext nguồn để thêm link.

Đối với HTTP hoặc messaging, dùng TextMapPropagator theo chuẩn đang cấu hình, thường là W3C Trace Context. Không tự parse header traceparent bằng thao tác chuỗi và không tự tạo ID.

## 5. Chọn đúng thời điểm bắt đầu span

Mặc định, startSpan() ghi nhận thời điểm bắt đầu gần thời điểm API được gọi. setStartTimestamp(...) cho phép chỉ định thời điểm bắt đầu khác khi ứng dụng biết thao tác thực tế đã bắt đầu từ trước.

Đây là trường hợp hữu ích khi mã instrumentation tạo span muộn hơn sự kiện mà span đại diện, ví dụ:

- Một callback chỉ được gọi sau khi tác vụ đã bắt đầu.
- Một hệ thống nhận sự kiện đã có timestamp nguồn.
- Một batch được gom trước, sau đó instrumentation mới tạo span để ghi lại thời gian bắt đầu đã được lưu.
- Một adapter nhận được thời điểm bắt đầu từ API hoặc hệ thống bên ngoài.

### 5.1 setStartTimestamp với epoch time

Java API cho phép đặt thời điểm bắt đầu bằng timestamp và đơn vị:

~~~java
import java.util.concurrent.TimeUnit;

Span span = tracer.spanBuilder("checkout.calculate")
    .setStartTimestamp(startedAt.toEpochMilli(), TimeUnit.MILLISECONDS)
    .startSpan();
~~~

Trong ví dụ, startedAt là Instant đã được lưu khi thao tác thực sự bắt đầu. Timestamp phải biểu diễn thời gian theo epoch (thời gian lịch), không phải giá trị đếm thời gian tương đối từ một clock tùy ý.

Có thể kết thúc span bằng thời điểm thực tế nếu instrumentation cũng quan sát completion muộn:

~~~java
span.end(finishedAt.toEpochMilli(), TimeUnit.MILLISECONDS);
~~~

Dùng cùng clock domain và đơn vị nhất quán cho start và end. Nếu chỉ cần đo thời lượng bên trong một tiến trình, có thể dùng System.nanoTime() để tính elapsed duration cho metric; không đưa giá trị System.nanoTime() trực tiếp vào timestamp của span vì nó không phải epoch time.

### 5.2 Ví dụ tạo span sau khi tác vụ đã bắt đầu

Giả sử một callback xử lý đơn hàng được gọi sau khi hệ thống đã ghi lại thời điểm bắt đầu công việc. Có thể truyền Instant đó cùng tác vụ:

~~~java
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public void onTaskStarted(Task task) {
    Instant startedAt = Instant.now();

    scheduler.submit(() ->
        completeTask(task, startedAt)
    );
}

private void completeTask(Task task, Instant startedAt) {
    Span span = tracer.spanBuilder("orders.complete-task")
        .setStartTimestamp(
            startedAt.toEpochMilli(),
            TimeUnit.MILLISECONDS
        )
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        orderService.complete(task);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Ví dụ này phù hợp khi startedAt chính là thời điểm bắt đầu thao tác mà span muốn mô tả. Nếu thời gian chờ trong scheduler không thuộc phạm vi thao tác cần đo, hãy ghi timestamp lúc worker thực sự bắt đầu xử lý thay vì lúc task được enqueue. Có thể tạo một span khác cho queue wait nếu cần quan sát riêng thời gian chờ.

## 6. Chọn timestamp theo ngữ nghĩa của thao tác

Không phải lúc nào cũng nên dùng timestamp sự kiện đầu tiên mà hệ thống biết được. Hãy xác định span đang mô tả giai đoạn nào.

| Span mô tả | Start time nên chọn | Lý do |
|---|---|---|
| HTTP server request | Thời điểm server nhận request | Đo thời gian xử lý request tại service |
| Queue consumer processing | Thời điểm consumer bắt đầu xử lý message | Đo thời gian thực thi của consumer |
| Queue wait | Thời điểm message được enqueue | Đo thời gian chờ trong queue nếu có đủ dữ liệu |
| Batch processing | Thời điểm bắt đầu thao tác xử lý batch | Đo đúng phạm vi batch operation |
| Callback hoàn tất tác vụ đã bắt đầu trước đó | Thời điểm tác vụ thực sự bắt đầu, nếu được lưu đáng tin cậy | Tránh làm ngắn giả tạo thời lượng span do tạo span muộn |

Với messaging, timestamp của producer và consumer có thể đến từ hai host khác nhau. Nếu đồng hồ hai host lệch nhau, lấy thời điểm publish làm start và thời điểm consume làm end có thể tạo duration sai hoặc âm. Mô hình thường rõ ràng hơn là tạo producer span và consumer span riêng, truyền context hoặc dùng link theo quan hệ thực tế, rồi đo queue delay bằng metric hoặc timestamp có clock synchronization phù hợp.

### 6.1 Không nhầm timestamp với elapsed time

Hai khái niệm này khác nhau:

- **Timestamp** là thời điểm trên trục thời gian lịch, thường biểu diễn theo epoch. Nó dùng để đặt start/end của span.
- **Elapsed time** là khoảng thời gian giữa hai sự kiện trong cùng một tiến trình. Nó nên được đo bằng đồng hồ đơn điệu như System.nanoTime().

Ví dụ đo duration bằng đồng hồ đơn điệu:

~~~java
long startedNanos = System.nanoTime();

try {
    paymentGateway.authorize();
} finally {
    long elapsedNanos = System.nanoTime() - startedNanos;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    authorizationDuration.record(elapsedSeconds);
}
~~~

Không dùng System.currentTimeMillis() để tính khoảng thời gian nếu có thể dùng monotonic clock, vì đồng hồ hệ thống có thể được điều chỉnh. Ngược lại, không dùng System.nanoTime() làm timestamp tuyệt đối của span.

### 6.2 Độ chính xác và đồng bộ đồng hồ

Instant.toEpochMilli() làm tròn độ chính xác xuống mili giây. Nếu hệ thống cần độ phân giải cao hơn và API/phiên bản đang dùng hỗ trợ timestamp nanosecond, có thể chuyển đổi sang epoch nanoseconds cẩn thận để tránh tràn số. Dù độ phân giải cao, đồng hồ giữa các host vẫn có thể lệch nhau.

Để so sánh timestamp xuyên dịch vụ:

- Đồng bộ thời gian host bằng cơ chế thời gian của hạ tầng.
- Không suy ra queue duration từ timestamp của hai host nếu chưa hiểu sai số clock.
- Dùng start/end của từng span tại cùng tiến trình để đo duration cục bộ.
- Dùng metric riêng cho queue latency nếu cần theo dõi phân bố thời gian chờ.

## 7. Kết hợp addLink và timestamp trong batch consumer

Một batch consumer có thể vừa cần liên kết đến nhiều producer spans, vừa cần timestamp phản ánh thời điểm batch bắt đầu xử lý. Cả hai thông tin đều được đưa vào builder trước khi tạo span:

~~~java
Instant batchStartedAt = batch.startedAt();

SpanBuilder builder = tracer.spanBuilder("orders.consume-batch")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER)
    .setStartTimestamp(
        batchStartedAt.toEpochMilli(),
        TimeUnit.MILLISECONDS
    );

for (int i = 0; i < batch.messages().size(); i++) {
    Context sourceContext = extractContext(batch.messages().get(i));
    SpanContext source = Span.fromContext(sourceContext).getSpanContext();

    if (source.isValid()) {
        builder.addLink(
            source,
            Attributes.of(
                AttributeKey.longKey("batch.item.index"),
                (long) i
            )
        );
    }
}

Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    process(batch);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Trong ví dụ, batch.startedAt() phải là thời điểm bắt đầu đúng với phạm vi span. Nếu batch được gom từ các message có thời điểm publish khác nhau, không chọn timestamp publish sớm nhất làm start time cho consumer span trừ khi span được định nghĩa rõ là đo toàn bộ vòng đời batch kể từ message đầu tiên. Thông thường, consumer span nên đo giai đoạn consumer thực sự xử lý; queue delay được đo riêng.

## 8. Sampling và số lượng links

Một span có thể mang nhiều links, nhưng không nên tạo hàng nghìn hoặc hàng triệu link trong một span batch. Số lượng lớn làm tăng kích thước span, băng thông, bộ nhớ và chi phí lưu trữ. Với batch rất lớn, cần cân nhắc giới hạn kích thước batch, sampling hoặc một mô hình quan sát tổng hợp khác.

Sampler nhận thông tin links ở thời điểm tạo span. Nếu sampler tùy chỉnh cần giữ batch khi một trong các source span có thuộc tính quan trọng, các link cần được thêm trước startSpan(). Tuy vậy, sampler cũng phải có giới hạn về chi phí và không nên quét hoặc xử lý payload lớn.

Head sampling quyết định sớm ở SDK. Tail sampling tại Collector có thể chọn trace dựa trên dữ liệu đã nhận, nhưng cần bảo đảm các span của cùng trace được định tuyến đúng theo thiết kế. Link giữa hai trace không tự động gộp chúng thành một trace duy nhất trong backend; nó chỉ tạo quan hệ tham chiếu để công cụ quan sát có thể hiển thị hoặc điều hướng nếu hỗ trợ.

## 9. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Batch span chỉ có một parent tùy ý | Chọn một message context làm parent cho toàn batch | Dùng setNoParent() và thêm link cho từng source context |
| Không thấy link trong trace | Gọi addLink sau startSpan() hoặc context nguồn không hợp lệ | Thêm link trên builder trước khi start và kiểm tra SpanContext.isValid() |
| Span không được sampler giữ | Links được thêm sau thời điểm sampler quyết định | Khai báo links trước startSpan() |
| Trace bị tách ở consumer đơn message | Không extract và truyền parent context | Dùng propagator và setParent(extractedContext) |
| Duration của span âm hoặc quá lớn | Trộn timestamp từ host lệch giờ hoặc dùng sai clock | Dùng timestamp đúng clock domain, đo duration cục bộ bằng monotonic clock |
| Span bắt đầu muộn hơn thao tác thật | Span được tạo sau khi callback hoặc completion chạy | Lưu thời điểm bắt đầu thực tế và dùng setStartTimestamp |
| Span chứa quá nhiều dữ liệu | Thêm quá nhiều links hoặc link attributes lớn | Giới hạn batch, giữ attributes nhỏ và ổn định |
| Queue latency không hợp lý | Dùng producer timestamp làm start của consumer span mà không xét clock skew | Tách producer/consumer span và đo queue delay riêng |

Các nguyên tắc cần nhớ:

- Dùng parent-child cho luồng thực thi có quan hệ trực tiếp.
- Dùng links cho quan hệ tham chiếu, fan-in hoặc nhiều nguồn độc lập.
- Gọi SpanBuilder.addLink trước startSpan().
- Kiểm tra SpanContext hợp lệ trước khi thêm link.
- Chọn timestamp theo phạm vi công việc mà span đại diện.
- Dùng epoch timestamp cho start/end và monotonic clock cho elapsed duration.
- Không trộn timestamp của nhiều host nếu chưa kiểm soát clock skew.
- Giới hạn số link và kích thước link attributes.

## 10. Quy trình lựa chọn quan hệ và thời gian

Khi instrument một luồng bất đồng bộ hoặc batch trong Java/Spring Boot, hãy tự trả lời các câu hỏi sau:

1. Thao tác mới có thực sự là phần công việc con của một span đang active không? Nếu có, truyền context và dùng parent-child.
2. Thao tác mới có nhiều nguồn độc lập hoặc chỉ cần tham chiếu đến một trace khác không? Nếu có, tạo span mới và dùng links.
3. Có cần sampling policy xem các links trước khi quyết định không? Nếu có, thêm links vào builder trước khi start.
4. Span mô tả thời gian chờ, thời gian xử lý hay toàn bộ vòng đời tác vụ? Chọn start time theo đúng phạm vi đó.
5. Timestamp lấy từ cùng clock domain hay từ nhiều host? Nếu nhiều host, đánh giá đồng bộ thời gian và sai số.
6. Chỉ cần duration hay cần timestamp tuyệt đối? Dùng monotonic clock cho duration và epoch timestamp cho span start/end.
7. Batch có quá nhiều nguồn không? Giới hạn số link và tránh mang payload vào link attributes.

addLink giúp OpenTelemetry mô tả quan hệ giữa các thao tác mà không ép chúng vào một cây cha-con. setStartTimestamp giúp span phản ánh thời điểm thực tế khi instrumentation được tạo muộn. Khi hai khả năng này được dùng đúng ngữ nghĩa, trace cho batch, worker và messaging trở nên dễ hiểu hơn, đồng thời hỗ trợ sampling và chẩn đoán chính xác hơn trong hệ thống Java/Spring Boot.
