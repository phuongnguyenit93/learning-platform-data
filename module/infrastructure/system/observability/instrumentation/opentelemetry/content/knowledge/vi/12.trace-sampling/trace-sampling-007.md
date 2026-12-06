# Giữ ngữ cảnh liên kết khi span không được xuất

Trong hệ thống phân tán, không phải span nào cũng được ghi lại và gửi tới backend. Sampler có thể quyết định loại một trace để giảm chi phí, hoặc một span đã được tạo nhưng bị mất trong quá trình export. Dù span không xuất hiện trong dữ liệu quan sát, các dịch vụ phía sau vẫn có thể cần biết trace context của thao tác trước để giữ quan hệ nhân quả và truyền tiếp ngữ cảnh.

Điểm quan trọng là **SpanContext và dữ liệu span được ghi nhận là hai thứ khác nhau**. Một span không recording vẫn có thể mang `trace_id`, `span_id` và trace flags hợp lệ. Propagator có thể tiếp tục truyền context đó qua HTTP hoặc message headers. Khi cần tạo một trace mới cho công việc tách rời, ứng dụng còn có thể tạo span mới và liên kết nó với `SpanContext` nguồn bằng span link, kể cả khi span nguồn không được export.

## Phân biệt context, recording và export

Khi một span được tạo, có ba khía cạnh cần phân biệt:

1. **SpanContext:** phần nhận diện span gồm Trace ID, Span ID, trace flags và trace state. Context hợp lệ cho phép liên kết các thao tác và truyền định danh qua ranh giới dịch vụ.
2. **Recording:** span có thu thập attributes, events, status và các thay đổi trong vòng đời hay không. Sampler quyết định điều này khi span bắt đầu.
3. **Export:** dữ liệu span đã ghi có được gửi tới Collector/backend và được lưu lại hay không. Export có thể thất bại sau khi span đã được recording và được chọn để sample.

Do đó, “span không xuất hiện ở backend” có thể có nhiều nguyên nhân. Sampler có thể đã drop span ngay từ đầu; SDK có thể recording nhưng không sample để export; exporter có thể lỗi; queue có thể đầy; Collector hoặc backend có thể loại bỏ dữ liệu. Các trường hợp này không tương đương và cần được chẩn đoán riêng.

| Trạng thái | SpanContext có thể hợp lệ? | Có recording? | Có được gửi tới backend? |
| --- | --- | --- | --- |
| Sampler quyết định DROP | Có | Không | Không |
| Sampler quyết định RECORD_ONLY | Có | Có | Không theo quyết định sampling của SDK |
| Sampler quyết định RECORD_AND_SAMPLE | Có | Có | Có, nếu pipeline export hoạt động thành công |
| Được sample nhưng exporter/Collector gặp lỗi | Có | Có | Có thể không tới backend |

Một span bị drop do sampling vẫn có thể cung cấp context cho span con hoặc cho lời gọi downstream. Ngược lại, nếu span đã được sample nhưng exporter gặp lỗi, sampled flag có thể vẫn là `1` khi context được truyền; dịch vụ sau có thể tiếp tục recording theo parent-based sampler dù span cha không hiện diện trong backend. Đây là lý do phải phân biệt quyết định sampling với lỗi vận chuyển dữ liệu.

## Trace flags trong W3C Trace Context

Khi truyền trace qua HTTP, W3C Trace Context sử dụng header `traceparent`. Header chứa version, Trace ID, Parent ID và trace flags. Bit sampled trong trace flags thể hiện quyết định sampling được truyền tiếp:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

Trong ví dụ, phần flags cuối là `00`, nghĩa là sampled flag chưa được bật. Nếu flags là `01`, sampled flag được bật. Các dịch vụ downstream có thể dùng thông tin này để quyết định có recording/export span tiếp theo hay không, tùy sampler được cấu hình.

Sampled flag không có nghĩa backend chắc chắn đang lưu span. Nó biểu diễn quyết định sampling trong trace context. Span được sample vẫn có thể mất do lỗi mạng, queue hoặc exporter. Tương tự, sampled flag bằng `0` không có nghĩa trace context không hợp lệ; Trace ID và Span ID vẫn có thể được truyền để giữ mối liên hệ.

Không tự sửa trace flags hoặc tự tạo `traceparent` bằng chuỗi thủ công. Dùng OpenTelemetry propagator để inject/extract theo chuẩn, tránh làm sai định dạng hoặc mất trace state.

## Sampler quyết định span nào được recording và sample

OpenTelemetry SDK cung cấp sampler để quyết định cách xử lý span ngay khi span bắt đầu. Các quyết định thường gặp trong Java SDK là:

- **DROP:** không recording span và không sample để export. SDK vẫn có thể tạo một non-recording span mang SpanContext để context propagation tiếp tục hoạt động.
- **RECORD_ONLY:** recording span để thu thập dữ liệu trong tiến trình, nhưng không đánh dấu span được sample để export theo quyết định này.
- **RECORD_AND_SAMPLE:** recording span và đánh dấu được sample để SDK đưa dữ liệu vào pipeline export.

Sampler được gọi khi bắt đầu span; quyết định head sampling không thể dựa trên lỗi hoặc thời lượng chỉ xuất hiện ở cuối span. Khi sampler chọn DROP, các lời gọi `setAttribute`, `addEvent` hoặc `recordException` trên non-recording span không tạo dữ liệu span được export, nhưng mã vẫn có thể sử dụng context của span để truyền tiếp.

## ParentBased sampling giữ quyết định của trace gốc

Với hệ thống nhiều dịch vụ, `ParentBased` sampler thường được dùng để các span downstream tuân theo quyết định sampling của parent. Nếu parent được sample, span con tiếp tục được sample; nếu parent không được sample, span con thường cũng bị drop. Điều này giúp các dịch vụ không tự quyết định độc lập rồi tạo ra trace chỉ có một vài span rời rạc.

Ví dụ cấu hình Java SDK dùng tỷ lệ 10% cho trace gốc và `ParentBased` cho các span có parent:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(
                Sampler.parentBased(
                        Sampler.traceIdRatioBased(0.10)))
        .build();
```

Trong ví dụ, root span được chọn theo tỷ lệ dựa trên Trace ID. Span có parent sẽ kế thừa quyết định sampling theo nhánh parent tương ứng. Các tùy chọn mặc định của `ParentBased` có thể được cấu hình chi tiết hơn nếu cần hành vi riêng cho remote parent sampled/unsampled hoặc local parent. Hãy kiểm tra phiên bản SDK và cấu hình thực tế trước khi thay đổi các nhánh này.

Nếu root span bị DROP, W3C propagator vẫn có thể inject context với sampled flag tắt. Dịch vụ downstream extract được context và tạo non-recording span; khi nó tiếp tục gọi dịch vụ khác, context vẫn được truyền. Vì vậy, trace có thể không có dữ liệu ở backend nhưng quan hệ context không nhất thiết bị đứt ở runtime.

## Truyền context khi span hiện tại không recording

Mã ứng dụng không nên kiểm tra `span.isRecording()` rồi bỏ qua việc inject context. Recording chỉ cho biết span có thu thập dữ liệu hay không; nó không quyết định SpanContext có thể được truyền hay không.

Với HTTP client đã được OpenTelemetry instrument, propagator thường inject context hiện tại tự động. Với carrier tùy chỉnh, gọi propagator trên `Context.current()`:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.Map;

public final class TraceHeaderInjector {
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

Đoạn mã không yêu cầu span hiện tại phải recording. Propagator đọc SpanContext trong context và ghi `traceparent` cùng các trường propagation được cấu hình. Nếu context hiện tại chứa non-recording span hợp lệ, định danh trace vẫn được truyền đi.

Ở phía nhận, extract context từ carrier trước khi tạo span tiếp theo:

```java
Context extracted = openTelemetry.getPropagators()
        .getTextMapPropagator()
        .extract(Context.root(), headers, getter);

Span downstream = tracer.spanBuilder("inventory.reserve")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
```

Nếu remote parent có sampled flag tắt và SDK dùng ParentBased sampler mặc định, span downstream có thể là non-recording. Dù vậy, context của nó vẫn có thể được đặt current và inject vào lời gọi kế tiếp. Không tự tạo Trace ID mới chỉ vì span không recording; làm vậy sẽ cắt quan hệ nhân quả của trace ban đầu.

## Khi nào nên tạo trace mới thay vì tiếp tục trace không sample?

Có những công việc nền cần được quan sát độc lập, ngay cả khi request gốc không được sample. Ví dụ, một message được giữ trong queue lâu, một batch gom nhiều message hoặc một job có vòng đời riêng. Trong trường hợp này, consumer có thể tạo root span mới theo sampler của nó và thêm span link tới context nguồn.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;

Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext source = Span.fromContext(extracted).getSpanContext();

var builder = tracer.spanBuilder("orders.process-detached")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent();

if (source.isValid()) {
    builder.addLink(source);
}

Span consumer = builder.startSpan();
```

`SpanContext.isValid()` kiểm tra định danh nguồn có hợp lệ hay không; không yêu cầu span nguồn phải recording hoặc đã được export. `addLink()` giữ quan hệ tham chiếu tới SpanContext nguồn. Vì builder dùng `setNoParent()`, consumer span có Trace ID mới và quyết định sampling của trace mới không bị buộc theo sampled flag của parent cũ.

Đây là lựa chọn có chủ đích. Trace mới có thể được sample và xuất dù trace nguồn không được sample. Tuy nhiên, backend chỉ có thể điều hướng tới trace nguồn nếu trace nguồn thực sự tồn tại ở backend; link vẫn lưu định danh nguồn nhưng không thể khôi phục dữ liệu span đã bị drop. Người vận hành có thể thấy link tới một context không có trace tương ứng.

## Span link có thể tham chiếu context chưa được export

Span link lưu một `SpanContext` làm quan hệ tới span khác. API không yêu cầu span được tham chiếu phải có bản ghi đã export. Điều này hữu ích khi:

- Consumer tạo trace mới nhưng muốn giữ liên kết tới producer.
- Một batch hợp nhất nhiều message thuộc các trace khác nhau.
- Một công việc được lên lịch từ sự kiện trước đó nhưng chạy độc lập.
- Sampling đã drop trace nguồn, nhưng hệ thống vẫn muốn giữ metadata quan hệ nhân quả ở trace mới.

Ví dụ batch link tới nhiều nguồn:

```java
var builder = tracer.spanBuilder("orders.batch.process")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

for (Message message : messages) {
    Context sourceContext = extract(message.headers());
    SpanContext source = Span.fromContext(sourceContext).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
```

Mỗi link giữ Trace ID, Span ID và trace flags của context nguồn. Một nguồn có sampled flag tắt vẫn có thể được tham chiếu; link không làm nguồn trở thành sampled và cũng không buộc batch span phải bị drop. Quyết định sampling của batch span được thực hiện theo sampler của trace mới.

Với batch lớn, số links cũng có thể tăng cao. Cần giới hạn số context nguồn được gắn, tránh lưu dữ liệu không cần thiết và kiểm tra giới hạn span links của SDK/backend. Không đưa payload message hoặc dữ liệu cá nhân vào link attributes.

## Head sampling và Tail sampling có hệ quả khác nhau

**Head sampling** quyết định ở đầu trace, thường tại SDK khi root span bắt đầu. Nếu root bị drop, context vẫn có thể được truyền nhưng các span downstream theo ParentBased sampler cũng thường không được recording/export. Cách này tiết kiệm chi phí sớm, nhưng không thể giữ lại trace chỉ vì một lỗi hiếm xảy ra ở cuối luồng nếu quyết định drop đã được đưa ra từ đầu.

**Tail sampling** quyết định sau khi Collector đã nhận các span của trace. Ứng dụng có thể gửi span trước, rồi Collector chọn giữ hoặc loại trace dựa trên lỗi, độ trễ hoặc thuộc tính. Tail sampling có thể giữ trace lỗi dù ban đầu chưa biết kết quả cuối cùng, nhưng Collector phải nhận và giữ dữ liệu tạm thời trước khi quyết định. Nếu trace nguồn bị drop ở SDK bằng head sampling, Collector không thể khôi phục những span chưa bao giờ được gửi.

| Đặc điểm | Head sampling | Tail sampling |
| --- | --- | --- |
| Nơi quyết định | SDK/agent khi span bắt đầu | Collector sau khi nhận span |
| Span bị loại | Thường không được gửi tới Collector | Được gửi trước rồi có thể bị loại tại Collector |
| Giữ trace lỗi cuối luồng | Khó nếu root đã bị drop | Có thể chọn theo trạng thái lỗi/độ trễ |
| Chi phí phía ứng dụng | Giảm sớm lượng span cần xử lý/export | Ứng dụng vẫn tạo và gửi span tới Collector |
| Yêu cầu vận hành | Cấu hình sampler nhất quán giữa dịch vụ | Định tuyến cùng trace tới cùng tail-sampling processor và đủ bộ nhớ |

Không nên nhầm một span bị drop bởi head sampler với một span được gửi tới Collector rồi bị tail sampler loại. Trường hợp thứ nhất không có dữ liệu span ở Collector; trường hợp thứ hai Collector đã nhận span nhưng quyết định không xuất trace đó tới backend.

## Tránh làm mất context khi xử lý bất đồng bộ

Trong Java/Spring Boot, context có thể bị mất khi chuyển sang executor, `CompletableFuture`, scheduler hoặc message consumer. Nếu span hiện tại không recording, việc truyền context vẫn cần thiết; đừng chỉ capture context khi `span.isRecording()` trả về true.

Ví dụ capture context khi submit task:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    callDownstreamService();
}));
```

`Context.wrap` khôi phục context đã capture khi task chạy. Nếu context chứa non-recording span, downstream vẫn có thể đọc SpanContext và propagator có thể tiếp tục truyền nó. Với Spring `@Async`, có thể dùng cơ chế propagation được Java agent hỗ trợ hoặc `TaskDecorator` để capture/restore context; cần kiểm tra để tránh áp dụng hai lớp propagation không cần thiết.

Với `CompletableFuture`, capture context trước khi đăng ký callback và khôi phục trong callback chạy trên thread khác. Với messaging, inject context vào headers trước khi publish và extract ở consumer. Không dựa vào ThreadLocal của thread gửi để mong worker tự thấy context.

## Phân biệt sampling drop với lỗi export

Khi trace không xuất hiện ở backend, hãy kiểm tra theo từng lớp:

1. **Sampler:** span có bị DROP hoặc RECORD_ONLY không? Kiểm tra cấu hình sampler và sampled flag trong context.
2. **Propagation:** header `traceparent` có được inject/extract không? Trace ID có được giữ qua các dịch vụ không?
3. **SDK processor:** queue có đầy, batch có được flush và span có được kết thúc không?
4. **Exporter:** endpoint, protocol, timeout, TLS và xác thực có đúng không?
5. **Collector:** receiver có nhận span không; processor hoặc tail sampler có loại trace không?
6. **Backend:** dữ liệu có được lưu, lập chỉ mục và truy vấn bằng đúng Trace ID không?

Nếu sampled flag là `0` và ParentBased sampler đang drop downstream, đây có thể là hành vi đúng theo chính sách head sampling. Nếu sampled flag là `1` nhưng Collector không nhận span, cần kiểm tra exporter/network. Nếu Collector nhận span nhưng backend không có, kiểm tra pipeline Collector, tail sampling và exporter backend.

## Kiểm chứng context vẫn được truyền dù span không recording

Trong môi trường test, có thể cấu hình sampler DROP cho một trace và quan sát header tại lời gọi downstream. Bài kiểm tra nên xác nhận cả định danh lẫn trạng thái recording:

1. Tạo root span với sampler quyết định DROP.
2. Kiểm tra span không recording nhưng `SpanContext.isValid()` vẫn đúng.
3. Inject `Context.current()` vào HTTP hoặc message carrier bằng propagator.
4. Xác nhận header `traceparent` vẫn có Trace ID và Span ID hợp lệ, với sampled flag tắt.
5. Extract header ở dịch vụ nhận và xác nhận SpanContext được khôi phục.
6. Với ParentBased sampler, xác minh downstream span cũng không recording theo quyết định parent.
7. Thử tạo trace mới với `setNoParent()` và link tới context nguồn; xác minh trace mới có quyết định sampling riêng và link vẫn tham chiếu nguồn.

Khi kiểm tra span link, không yêu cầu trace nguồn phải xuất hiện trong backend. Mục tiêu là xác nhận link giữ đúng SpanContext nguồn. Nếu backend không tìm thấy trace nguồn, đó có thể là kết quả mong đợi khi nguồn đã bị sampling drop.

## Nguyên tắc thiết kế

- Không đồng nhất `isRecording()` với tính hợp lệ của SpanContext.
- Luôn dùng propagator để inject/extract context, kể cả khi span hiện tại không recording.
- Dùng ParentBased sampler khi cần giữ quyết định head sampling nhất quán xuyên dịch vụ.
- Dùng parent-child cho công việc tiếp nối trực tiếp và một nguồn cha rõ ràng.
- Dùng trace mới cùng span links cho công việc tách rời hoặc batch có nhiều nguồn.
- Chấp nhận rằng link có thể trỏ tới context không có span đã export; link không khôi phục dữ liệu bị drop.
- Phân biệt head sampling drop với lỗi exporter và tail sampling tại Collector.
- Capture/restore context qua executor, callback và messaging; không phụ thuộc ThreadLocal tự truyền qua thread.
- Theo dõi sampled flags, queue, exporter failures và số trace bị loại ở Collector.

Một span không được recording hoặc export không nhất thiết làm mất ngữ cảnh của luồng xử lý. OpenTelemetry có thể tiếp tục truyền SpanContext hợp lệ qua propagator, và span mới có thể tham chiếu context nguồn bằng links. Với Java/Spring Boot, hãy giữ riêng quyết định sampling, recording và export; chọn parent-child hoặc trace mới + links theo vòng đời công việc; sau đó kiểm chứng trace flags và context ở cả producer lẫn consumer. Cách tiếp cận này duy trì quan hệ nhân quả ngay cả khi một phần span không xuất hiện ở backend.
