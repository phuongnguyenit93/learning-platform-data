# isRecording, span không ghi nhận và ngữ cảnh vẫn được truyền

Trong một ứng dụng Java/Spring Boot, không phải mọi span đều được ghi lại và xuất tới backend. Sampling có thể quyết định bỏ một trace để giảm chi phí, nhưng ứng dụng vẫn cần giữ trace context khi gọi dịch vụ tiếp theo. Nếu nhầm lẫn giữa “span có ghi dữ liệu hay không” và “context có hợp lệ hay không”, mã instrumentation có thể vô tình làm đứt trace xuyên dịch vụ.

OpenTelemetry cung cấp `Span.isRecording()` để kiểm tra span hiện tại có đang ghi attributes, events và trạng thái hay không. `SpanContext.isValid()` cho biết context có trace ID và span ID hợp lệ; `SpanContext.isSampled()` cho biết sampled flag có được đặt hay không. Đây là ba câu hỏi khác nhau. Một span có thể không recording nhưng vẫn mang SpanContext hợp lệ, nhờ đó propagator tiếp tục truyền trace ID và sampling decision tới dịch vụ downstream.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, phân biệt ba trạng thái này giúp tối ưu công việc instrumentation mà vẫn giữ quan hệ giữa traces, metrics và logs trong ứng dụng Java/Spring Boot.

## 1. `isRecording()` kiểm tra điều gì?

`Span.isRecording()` trả về `true` khi span đang ghi nhận thông tin như attributes, events và status. Khi trả về `false`, các thao tác ghi dữ liệu lên span không tạo thêm thông tin có thể quan sát được.

Một span không recording có thể xuất hiện trong các tình huống:

- Sampler quyết định `DROP`, nên SDK tạo span không ghi nhận dữ liệu.
- Ứng dụng đang dùng no-op implementation hoặc tracing chưa được cấu hình SDK để ghi dữ liệu.
- Span đã kết thúc, vì vậy không còn ở trạng thái ghi nhận.

Không nên hiểu `isRecording() == false` là lỗi ứng dụng. Với sampling, đây có thể là quyết định có chủ đích nhằm giảm CPU, bộ nhớ, băng thông và chi phí lưu trữ.

Ví dụ:

```java
Span span = tracer.spanBuilder("order.enrich").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("app.order.source", source);
        span.addEvent("order.enrichment.started");
    }

    enrichOrder(order);
} finally {
    span.end();
}
```

Logic nghiệp vụ `enrichOrder(order)` luôn chạy. Chỉ phần bổ sung telemetry được kiểm tra bằng `isRecording()`. Đây là cách dùng đúng: sampling có thể giảm dữ liệu quan sát, nhưng không được làm thay đổi kết quả xử lý đơn hàng.

## 2. Phân biệt recording, sampled và valid

`isRecording()`, `isSampled()` và `isValid()` mô tả ba thuộc tính riêng:

| Kiểm tra | Câu hỏi | Ý nghĩa khi `false` |
|---|---|---|
| `span.isRecording()` | Span có đang ghi attributes/events/status không? | Không có dữ liệu span mới được ghi ở thời điểm kiểm tra |
| `span.getSpanContext().isSampled()` | Sampled flag của context có được bật không? | Context không đánh dấu trace được sample để downstream theo quyết định W3C |
| `span.getSpanContext().isValid()` | Context có trace ID và span ID hợp lệ không? | Không có định danh trace/span hợp lệ để propagate |

Các tổ hợp thường gặp:

| Recording | Sampled | Valid | Cách hiểu |
|---|---|---|---|
| `true` | `true` | `true` | Span đang ghi và được đánh dấu sampled |
| `false` | `false` | `true` | Span không ghi, nhưng context hợp lệ và có thể tiếp tục truyền |
| `true` | `false` | `true` | Có thể xảy ra với quyết định `RECORD_ONLY`: ghi trong tiến trình nhưng không bật sampled flag |
| `false` | `false` | `false` | No-op/invalid context; không có trace context hợp lệ để truyền |

Vì vậy, không thay `isRecording()` bằng `isSampled()` hoặc `isValid()`. Khi muốn tránh tính toán attributes tốn kém, kiểm tra `isRecording()`. Khi muốn biết có thể propagate trace context hay không, kiểm tra `isValid()`. Khi cần quan sát sampling decision, kiểm tra sampled flag.

## 3. Sampling có thể tạo span không recording

Sampler được hỏi khi một span mới bắt đầu. Nó nhận thông tin như parent context, trace ID, tên span, SpanKind và attributes ban đầu, rồi trả về một quyết định. Các quyết định phổ biến trong SDK là:

- **DROP:** không ghi span. SpanContext vẫn có thể hợp lệ và mang trace ID/span ID, nhưng sampled flag không được bật.
- **RECORD_ONLY:** ghi nhận span trong tiến trình nhưng không bật sampled flag. Không nên giả định span này sẽ được lưu ở mọi backend hoặc tiếp tục được sample ở downstream.
- **RECORD_AND_SAMPLE:** ghi nhận span và bật sampled flag để biểu thị trace được chọn.

Với head sampling, quyết định thường được đưa ra khi span gốc bắt đầu. Các dịch vụ tiếp theo nhận trace context và có thể dùng parent-based sampler để tôn trọng sampled flag từ upstream.

```mermaid
flowchart TD
    A[Start span] --> B[Sampler decision]
    B -->|DROP| C[Non-recording span]
    B -->|RECORD_ONLY| D[Recording, sampled=false]
    B -->|RECORD_AND_SAMPLE| E[Recording, sampled=true]
    C --> F[Valid SpanContext may still propagate]
    D --> G[Context propagates with sampled flag off]
    E --> H[Context propagates with sampled flag on]
```

`DROP` không đồng nghĩa với việc xóa trace ID khỏi context. Nếu SDK đã tạo một SpanContext hợp lệ cho span không recording, context đó vẫn có thể được dùng làm parent cho span tiếp theo và được inject vào request đi ra.

## 4. Span không recording vẫn có thể có SpanContext hợp lệ

Trong OpenTelemetry Java, `Span.current()` trả về span gắn với `Context.current()`. Span đó có thể là span đang ghi hoặc một non-recording span. Hãy đọc `SpanContext` để biết định danh trace:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

if (spanContext.isValid()) {
    String traceId = spanContext.getTraceId();
    String spanId = spanContext.getSpanId();
    boolean sampled = spanContext.isSampled();
    // Context có định danh hợp lệ; sampled cho biết quyết định sampling.
}
```

Nếu `isRecording()` là `false` nhưng `isValid()` là `true`, không nên thay context bằng `Context.root()` hoặc tạo một trace mới chỉ vì span không ghi dữ liệu. Làm vậy sẽ phá quan hệ với trace ban đầu.

Một cách kiểm tra an toàn:

```java
Span span = Span.current();
SpanContext context = span.getSpanContext();

if (span.isRecording()) {
    span.setAttribute("app.processing.stage", "inventory-check");
}

if (context.isValid()) {
    // Có thể tiếp tục dùng Context.current() cho propagation.
}
```

Không cần tạo span recording mới để giữ context. Parent context hợp lệ có thể được truyền cho child span builder, kể cả khi parent là non-recording.

## 5. Vì sao context vẫn được truyền khi span không recording?

Propagation và recording là hai trách nhiệm khác nhau:

- **Recording** quyết định span có lưu attributes, events, status và các dữ liệu span khác trong SDK hay không.
- **Propagation** chuyển trace context qua ranh giới tiến trình, thường bằng HTTP headers hoặc message headers.

W3C Trace Context propagator đọc `SpanContext` từ `Context.current()`. Nó không cần span phải recording để biết trace ID, span ID và trace flags. Nếu context hợp lệ, propagator có thể inject header `traceparent` ngay cả khi `Span.isRecording()` trả về `false`.

Định dạng `traceparent` có trường flags. Bit sampled thường được biểu diễn bằng:

- `01`: trace được đánh dấu sampled.
- `00`: trace không được đánh dấu sampled.

Ví dụ minh họa:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

Trong ví dụ, trace ID và parent span ID vẫn hiện diện; flags `00` cho biết trace không được đánh dấu sampled. Dịch vụ downstream vẫn biết request thuộc trace nào và có thể áp dụng chính sách parent-based sampling tương ứng.

## 6. Inject context vào HTTP request mà không phụ thuộc `isRecording()`

Trong ứng dụng thực tế, Java Agent hoặc HTTP client instrumentation thường inject context tự động. Nếu cần minh họa thao tác bằng API, propagator có thể ghi context hiện tại vào một carrier:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;

import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();
TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

Context currentContext = Context.current();
SpanContext spanContext = Span.fromContext(currentContext).getSpanContext();

if (spanContext.isValid()) {
    W3CTraceContextPropagator.getInstance()
            .inject(currentContext, headers, setter);
}

// Gửi headers cùng HTTP request tới dịch vụ downstream.
```

Điều kiện ở đây là `spanContext.isValid()`, không phải `span.isRecording()`. Một context không recording nhưng hợp lệ vẫn được inject. Trong code sản xuất, thường nên cấu hình `ContextPropagators` trên `OpenTelemetry` và để instrumentation HTTP dùng propagator đã cấu hình, thay vì tự inject ở từng nơi.

## 7. Downstream tạo child span từ parent không recording

Khi dịch vụ downstream nhận request, propagator extract `traceparent` thành một Context. Nếu span cha có sampled flag tắt, parent-based sampler ở downstream thường tiếp tục quyết định không sample root span của dịch vụ đó. Dù span con không recording, context mới vẫn giữ cùng trace ID và có span ID riêng.

Ví dụ extract từ HTTP headers:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.Scope;
import java.util.Map;

Map<String, String> headers = receiveRequestHeaders();

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<Map<String, String>>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context extracted = W3CTraceContextPropagator.getInstance()
        .extract(Context.root(), headers, getter);

Span child = tracer.spanBuilder("inventory.reserve")
        .setParent(extracted)
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

try (Scope scope = child.makeCurrent()) {
    reserveInventory();
} finally {
    child.end();
}
```

Nếu parent context mang sampled flag tắt và sampler downstream là parent-based, child thường không recording. Tuy vậy, `child.getSpanContext()` vẫn có thể hợp lệ và tiếp tục được inject sang dịch vụ kế tiếp. Đây là cách trace ID đi qua nhiều dịch vụ dù một phần hoặc toàn bộ spans không được ghi lại.

## 8. Dùng `isRecording()` để tránh công việc telemetry tốn kém

Một số thuộc tính cần tính toán hoặc serialize dữ liệu trước khi gắn vào span. Nếu span không recording, làm công việc đó có thể lãng phí CPU và bộ nhớ.

```java
Span span = tracer.spanBuilder("report.generate").startSpan();
try (Scope scope = span.makeCurrent()) {
    Report report = reportService.generate();

    if (span.isRecording()) {
        span.setAttribute("app.report.row_count", report.rowCount());
        span.setAttribute("app.report.summary", summarizeForTelemetry(report));
    }

    return report;
} finally {
    span.end();
}
```

Hãy chỉ tính toán phần dữ liệu bổ sung phục vụ telemetry bên trong điều kiện recording. Không đặt thao tác nghiệp vụ, kiểm tra quyền, ghi dữ liệu hoặc gửi message bên trong điều kiện đó.

Ngoài ra, `isRecording()` không phải một cơ chế bảo vệ dữ liệu nhạy cảm. Dù span không recording ở thời điểm hiện tại, code vẫn nên áp dụng quy tắc lọc và phân loại dữ liệu trước khi gọi `setAttribute()` để tránh lỗi khi sampling hoặc cấu hình thay đổi.

## 9. Không dùng recording để quyết định logic nghiệp vụ

Các anti-pattern sau dễ làm hệ thống hoạt động sai:

| Anti-pattern | Vì sao sai | Cách làm đúng |
|---|---|---|
| Chỉ gọi dịch vụ thanh toán khi `span.isRecording()` | Sampling thay đổi hành vi nghiệp vụ | Luôn thực hiện thanh toán; chỉ telemetry mới phụ thuộc recording |
| Không inject header nếu span không recording | Trace bị đứt dù context còn hợp lệ | Inject dựa trên Context/SpanContext hợp lệ |
| Tạo root span mới khi parent không recording | Làm thay đổi trace ID và tách hành trình | Dùng context hiện tại hoặc context đã extract làm parent |
| Coi `isSampled() == false` là context invalid | Nhầm sampling decision với định danh | Kiểm tra `isValid()` riêng |
| Serialize toàn bộ payload trước khi kiểm tra recording | Tốn tài nguyên khi span bị drop | Chỉ tính phần telemetry tốn kém khi `isRecording()` là true |
| Bỏ qua metric/log vì span không recording | Các tín hiệu khác có chính sách riêng | Quản lý sampling traces độc lập với metrics và logs |

Sampling traces không có nghĩa mọi metric hoặc log tương ứng cũng bị bỏ. Metric thường tiếp tục tổng hợp toàn bộ lưu lượng theo cấu hình reader/exporter; logs có đường xuất và chính sách riêng. Không dùng số trace được sample làm mẫu số cho tỷ lệ request hoặc tỷ lệ lỗi tổng thể.

## 10. Kiểm tra propagation khi span bị drop

Để xác minh context vẫn được truyền, tạo một tình huống thử với sampler không ghi trace hoặc một parent có sampled flag tắt:

1. Gửi request tới dịch vụ A và xác nhận sampler có thể tạo non-recording span.
2. Trong dịch vụ A, kiểm tra `Span.current().isRecording()` và `Span.current().getSpanContext().isValid()` riêng biệt.
3. Gửi request tới dịch vụ B bằng HTTP client instrumentation hoặc propagator đã cấu hình.
4. Kiểm tra header `traceparent` có trace ID hợp lệ và sampled flag phù hợp.
5. Trong dịch vụ B, extract context và tạo child span; xác nhận trace ID vẫn giống trace ID từ dịch vụ A.
6. Lặp lại qua dịch vụ C để xác nhận trace context không bị mất ở một hop trung gian.

Kết quả mong đợi khi parent bị drop theo parent-based sampling: `isRecording()` có thể là false ở A và B; `isValid()` vẫn true; trace ID giữ nguyên qua các dịch vụ; sampled flag vẫn tắt. Backend có thể không hiển thị các spans đó vì chúng không được sample để xuất.

Nếu trace ID thay đổi giữa các dịch vụ, kiểm tra context được inject/extract, header có bị gateway xóa hoặc ghi đè không, và client/server instrumentation có cùng propagator hay không. Nếu trace ID giữ nguyên nhưng backend không có span, kiểm tra sampled flag và sampler policy trước khi kết luận propagation bị lỗi.

## 11. Checklist triển khai

- Dùng `isRecording()` chỉ để tránh ghi hoặc tính toán telemetry không cần thiết.
- Dùng `SpanContext.isValid()` để xác định context có thể được propagate.
- Dùng `SpanContext.isSampled()` để đọc sampled flag, không thay thế cho `isRecording()`.
- Không để sampling thay đổi logic nghiệp vụ hoặc luồng xử lý request.
- Không tạo root span mới chỉ vì parent là non-recording.
- Dùng W3C Trace Context hoặc propagator đã thống nhất giữa các dịch vụ.
- Xác nhận `traceparent` vẫn được inject khi context hợp lệ và span không recording.
- Giữ metric và logs theo chính sách riêng; không suy ra sampling của chúng từ span.
- Lọc dữ liệu nhạy cảm trước khi ghi attributes/events.
- Kiểm tra trace ID và sampled flag qua nhiều hop trong một bài thử đầu-cuối.

`isRecording()` cho biết span có đang lưu dữ liệu quan sát hay không. `isValid()` cho biết định danh trace/span có hợp lệ để tiếp tục truyền hay không. `isSampled()` cho biết trace có được đánh dấu chọn để ghi nhận hay không. Khi giữ riêng ba ý nghĩa này, một span không recording vẫn có thể duy trì trace context qua HTTP và messaging, giúp các dịch vụ Java/Spring Boot tiếp tục cùng một hành trình quan sát mà không buộc mọi span phải được xuất tới backend.
