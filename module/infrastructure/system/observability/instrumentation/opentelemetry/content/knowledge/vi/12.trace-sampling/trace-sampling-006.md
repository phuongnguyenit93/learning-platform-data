# Cờ sampled và trạng thái isRecording không phải cùng một khái niệm

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sampled flag trong SpanContext với trạng thái recording của một Span.
- Giải thích ba quyết định sampling DROP, RECORD_ONLY và RECORD_AND_SAMPLE.
- Nhận biết tác động của sampling đến việc ghi attributes, events, status và truyền trace context sang dịch vụ tiếp theo.
- Hiểu vì sao sampled flag không phải bằng chứng rằng dữ liệu đã được export hoặc lưu thành công ở backend.
- Sử dụng Span.isRecording() và SpanContext.isSampled() đúng mục đích trong Java.
- Đánh giá cấu hình head sampling và tail sampling trong kiến trúc Java/Spring Boot cùng OpenTelemetry Collector.
- Chẩn đoán trường hợp trace có sampled flag nhưng thiếu span, hoặc span được ghi nhận nhưng không được backend lưu.

## 1. Hai khái niệm thường bị nhầm lẫn

Trong OpenTelemetry, sampled flag và isRecording() liên quan đến sampling nhưng mô tả hai điều khác nhau.

- **Sampled flag** là một bit trong TraceFlags thuộc SpanContext. Nó cho biết trạng thái sampled được gắn với context của span và được truyền qua các ranh giới dịch vụ, chẳng hạn trong W3C traceparent.
- **isRecording()** là phương thức trên Span hiện tại. Nó cho biết span có đang ghi nhận dữ liệu như attributes, events và status hay không.

Một thuộc tính nằm trong SpanContext, được dùng trong nhận diện và propagation. Thuộc tính còn lại phản ánh khả năng ghi nhận của đối tượng Span đang hoạt động trong tiến trình hiện tại.

Vì vậy, không thể thay thế hai giá trị cho nhau:

| Câu hỏi | API/thuộc tính cần xem |
|---|---|
| Context này có sampled flag không? | SpanContext.isSampled() |
| Span hiện tại có đang ghi attributes/events/status không? | Span.isRecording() |
| Span đã được exporter gửi thành công chưa? | Kiểm tra processor, exporter, Collector và backend |
| Trace có còn đầy đủ sau sampling và xử lý pipeline không? | Kiểm tra toàn bộ trace ở các dịch vụ và backend |

Sampled flag không xác nhận rằng span đã đến backend. isRecording() cũng không xác nhận rằng exporter sẽ gửi dữ liệu hoặc backend sẽ lưu dữ liệu. Mỗi giá trị chỉ mô tả một giai đoạn khác nhau của pipeline.

## 2. Sampled flag nằm ở đâu?

SpanContext chứa thông tin định danh và propagation của span, gồm:

- Trace ID.
- Span ID.
- TraceFlags, trong đó có sampled flag.
- TraceState, nếu có.
- Thông tin cho biết context có hợp lệ và có nguồn từ xa hay không.

Trong Java, có thể kiểm tra sampled flag bằng SpanContext:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

boolean valid = spanContext.isValid();
boolean sampled = spanContext.isSampled();
~~~

Sampled flag được dùng trong quá trình truyền trace context. Với W3C Trace Context, bit sampled nằm trong trace-flags của header traceparent. Ví dụ phần flags thường được biểu diễn là 01 khi sampled và 00 khi không sampled.

Một dịch vụ nhận có thể đọc context đã được inject từ dịch vụ gửi và sử dụng sampled flag làm đầu vào cho sampler của nó. Điều này giúp các dịch vụ phối hợp giữ quyết định sampling nhất quán trên cùng trace, đặc biệt khi dùng parent-based sampler.

Sampled flag không chứa thông tin về việc span có bao nhiêu attributes, có exception event hay không, hoặc exporter đã gửi dữ liệu thành công chưa. Nó cũng không phải mã định danh của một chính sách sampling cụ thể.

## 3. isRecording() phản ánh điều gì?

Span.isRecording() cho biết span hiện tại có ghi nhận dữ liệu hay không. Khi kết quả là true, các thao tác như setAttribute, addEvent, recordException và setStatus có thể được lưu vào span theo khả năng của SDK.

Khi kết quả là false, span không ghi nhận dữ liệu mới thông qua các thao tác trên. Những lời gọi API ghi dữ liệu vẫn có thể an toàn để thực hiện, nhưng thường trở thành no-op.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("inventory.lookup").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("inventory.source", "primary");
    }

    return inventoryClient.lookup(sku);
} finally {
    span.end();
}
~~~

Trong ví dụ, việc kiểm tra isRecording() có thể giúp tránh tính toán giá trị attribute tốn kém nếu span không ghi nhận. Tuy nhiên, không dùng kết quả này để quyết định có thực hiện nghiệp vụ hay không.

Không được bỏ qua kiểm tra quyền truy cập, validation, audit nghiệp vụ hoặc xử lý lỗi chỉ vì span không recording. Sampling chỉ điều khiển telemetry; nó không được thay đổi hành vi chức năng hoặc bảo mật của ứng dụng.

### 3.1. isRecording() không phải trạng thái tồn tại của trace

Một Span có thể không recording nhưng vẫn mang SpanContext hợp lệ để truyền tiếp. Trường hợp này cho phép trace context tiếp tục đi qua các dịch vụ dù span tại tiến trình hiện tại không ghi dữ liệu.

Ngược lại, một span có thể recording trong tiến trình nhưng sampled flag chưa được đặt. Đây là trường hợp RECORD_ONLY của sampler.

Không nên suy luận rằng:

- isRecording() == false nghĩa là trace ID không hợp lệ.
- isRecording() == true nghĩa là sampled flag luôn true.
- sampled == true nghĩa là span hiện tại đang recording.
- sampled == true nghĩa là backend chắc chắn có span.

Hãy đọc từng giá trị theo đúng vai trò của nó.

## 4. Ba quyết định sampling của SDK

OpenTelemetry SDK định nghĩa ba loại quyết định sampling:

| Quyết định | isRecording() trong SDK | Sampled flag | Ý nghĩa |
|---|---:|---:|---|
| DROP | false | false | Không ghi nhận span |
| RECORD_ONLY | true | false | Ghi nhận span nhưng không đặt sampled flag |
| RECORD_AND_SAMPLE | true | true | Ghi nhận span và đặt sampled flag |

Bảng này mô tả các kết quả sampler tiêu chuẩn của SDK khi tạo span. Nó cho thấy RECORD_ONLY là ví dụ trực tiếp chứng minh recording và sampled không phải cùng một khái niệm.

### 4.1. DROP

Với DROP, SDK tạo span không recording và sampled flag không được đặt. Span có thể vẫn mang SpanContext để giữ trace ID và span ID cần thiết cho propagation, tùy cách triển khai API/SDK.

Các thao tác ghi attributes, events hoặc status không được lưu vào span. SpanProcessor không nhận span không recording theo quy tắc SDK.

DROP thường xuất hiện khi sampler quyết định không thu thập trace, chẳng hạn tỷ lệ sampling không chọn trace ID đó hoặc parent-based sampler nhận parent không sampled theo nhánh cấu hình tương ứng.

### 4.2. RECORD_ONLY

Với RECORD_ONLY, SDK ghi nhận span nhưng không đặt sampled flag. Span có thể thu thập attributes, events và status trong tiến trình. Span recording được chuyển đến các SpanProcessor theo quy tắc của SDK.

Sampled flag vẫn false, nên context được truyền tiếp thể hiện trạng thái chưa sampled. Dịch vụ downstream dùng parent-based sampler mặc định thường không chọn recording span theo nhánh parent unsampled, trừ khi sampler được cấu hình khác.

Quyết định này hữu ích trong một số pipeline cần ghi nhận dữ liệu cục bộ hoặc đưa span qua processor để xử lý tiếp. Việc span có được export hay không phụ thuộc vào processor và cấu hình pipeline; không nên suy ra từ sampled flag hoặc isRecording() một cách riêng lẻ.

### 4.3. RECORD_AND_SAMPLE

Với RECORD_AND_SAMPLE, SDK ghi nhận span và đặt sampled flag. Span có thể được chuyển qua processor/exporter theo cấu hình SDK, đồng thời context truyền sang dịch vụ downstream mang sampled flag.

Đây là quyết định thường gặp khi dùng head sampling để chọn trace ngay lúc span gốc được tạo. Parent-based sampler giúp các span con tiếp tục quyết định dựa trên sampled flag của parent.

Sampled flag được đặt không đồng nghĩa dữ liệu đã được lưu. Exporter có thể lỗi, Collector có thể từ chối hoặc lọc dữ liệu, backend có thể hết dung lượng hoặc retention policy có thể loại bỏ dữ liệu sau đó.

## 5. Không suy luận máy móc từ hai Boolean

Ba quyết định sampler tiêu chuẩn tạo ra ba tổ hợp trong bảng trên. Tuy nhiên, sampled flag và isRecording() vẫn là hai phép quan sát độc lập về mặt API:

- Sampled flag là metadata trong SpanContext.
- isRecording() phản ánh khả năng ghi nhận của Span instance tại thời điểm kiểm tra.

Một span không recording vẫn có thể mang SpanContext hợp lệ. Trong một số bối cảnh, sampled flag được kế thừa từ remote parent hoặc được giữ trong context trong khi span cục bộ là no-op. Một span đã kết thúc cũng không còn ghi nhận dữ liệu mới, dù SpanContext của nó vẫn giữ trace flags.

Do đó, khi chẩn đoán, hãy xác định:

1. Span được tạo bởi SDK hay API no-op?
2. Span đang hoạt động hay đã kết thúc?
3. Context đến từ local parent hay remote parent?
4. Sampler đã chọn quyết định nào?
5. Có processor/exporter nào thực sự xử lý span không?

Không dùng một bảng tổ hợp Boolean đơn giản để kết luận trạng thái toàn bộ trace nếu chưa biết vòng đời span và nguồn context.

## 6. Sampled flag và propagation sang dịch vụ khác

Khi ứng dụng gửi HTTP request, gRPC call hoặc message, propagator có thể ghi SpanContext vào carrier. Với W3C Trace Context, traceparent truyền trace ID, parent span ID và trace flags.

Nếu sampled flag được đặt, traceparent thường mang flags 01. Nếu không được đặt, flags thường mang 00.

~~~text
order-service
  |
  | SpanContext:
  | trace ID = T
  | sampled = true
  | isRecording = true
  |
  | inject W3C Trace Context
  v
HTTP traceparent: ...-01
  |
  v
inventory-service
  |
  | extract remote SpanContext
  | parent-based sampler evaluates parent
  v
inventory span
~~~

Phía nhận không thể đọc isRecording() của Span object đang tồn tại trong JVM gửi. Chỉ có các trường được propagator mã hóa và chuyển qua carrier mới đi qua mạng. Vì vậy, isRecording() không phải một cờ được truyền trong traceparent.

Nếu span gửi có RECORD_ONLY, sampled flag vẫn false. Dịch vụ nhận chỉ thấy remote context không sampled qua propagation chuẩn, không biết rằng tiến trình gửi đã recording span. Đây là lý do không nên dùng sampled flag để suy ra chính xác trạng thái ghi nhận ở tiến trình trước.

## 7. Parent-based sampler và quyết định của span con

Parent-based sampler thường được dùng để giữ tính nhất quán của quyết định sampling trong cùng trace. Khi span mới có parent, sampler xem trạng thái sampled của parent và áp dụng nhánh cấu hình tương ứng:

- Local parent sampled.
- Local parent not sampled.
- Remote parent sampled.
- Remote parent not sampled.
- Không có parent.

Với cấu hình mặc định phổ biến, parent sampled dẫn đến RECORD_AND_SAMPLE cho span con; parent không sampled dẫn đến DROP. Nhánh root áp dụng sampler gốc, chẳng hạn always-on hoặc trace ID ratio.

Ứng dụng có thể tùy chỉnh từng nhánh. Vì vậy, không nên giả định mọi parent-based sampler đều dùng đúng một chính sách cho tất cả trường hợp.

Ví dụ cấu hình SDK:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        )
    )
    .build();
~~~

Trong ví dụ, root span được chọn theo tỷ lệ 10%; các span con tuân theo quyết định của parent theo cấu hình mặc định của parentBased. Đây là ví dụ minh họa, không phải tỷ lệ phù hợp cho mọi môi trường.

Nếu một dịch vụ nhận remote parent không sampled, nhưng tổ chức muốn nó vẫn recording để xử lý riêng, có thể cấu hình nhánh remote-parent-not-sampled thành RECORD_ONLY. Khi đó, span ở dịch vụ nhận có thể recording trong khi sampled flag vẫn false. Cần hiểu tác động của cấu hình này đến processor, export và các dịch vụ downstream.

## 8. isRecording() không quyết định việc thực hiện nghiệp vụ

Một lỗi thiết kế là dùng isRecording() như một cổng để chạy logic quan trọng:

~~~java
if (span.isRecording()) {
    validatePayment(payment);
    authorizePayment(payment);
}
~~~

Đây là cách dùng sai. Khi sampler DROP, ứng dụng có thể bỏ qua validation và authorization, làm thay đổi hành vi nghiệp vụ.

Hãy tách logic nghiệp vụ khỏi phần ghi telemetry:

~~~java
validatePayment(payment);
authorizePayment(payment);

if (span.isRecording()) {
    span.setAttribute("payment.flow", "authorized");
}
~~~

Có thể dùng isRecording() để tránh tính toán metadata chỉ phục vụ telemetry và có chi phí đáng kể:

~~~java
if (span.isRecording()) {
    String diagnosticSummary = buildDiagnosticSummary(result);
    span.setAttribute("operation.summary", diagnosticSummary);
}
~~~

Ngay cả trong trường hợp này, diagnosticSummary không được chứa token, dữ liệu thanh toán hoặc thông tin cá nhân không được phép thu thập. Sampling không thay thế chính sách bảo vệ dữ liệu.

## 9. Ghi nhận attributes, events và exception

Các thao tác ghi telemetry nên được gọi theo ngữ nghĩa của chúng. API Span an toàn khi span không recording; tuy nhiên, ứng dụng có thể kiểm tra isRecording() trước khi tính toán giá trị tốn kém.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("inventory.reserve").startSpan();

try (Scope scope = span.makeCurrent()) {
    Reservation result = inventoryClient.reserve(sku);

    if (span.isRecording()) {
        span.setAttribute("inventory.result", "reserved");
    }

    return result;
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Trong đoạn mã, recordException và setStatus có thể được gọi mà không cần kiểm tra isRecording() vì API xử lý an toàn với span không recording. Nếu muốn tránh chi phí chuẩn bị thông tin exception hoặc thông điệp lớn, có thể kiểm tra isRecording() trước khi thực hiện phần chuẩn bị đó. Cần giữ nguyên hành vi ném exception và xử lý nghiệp vụ.

Không ghi một attribute chứa nội dung exception tùy ý nếu nội dung có thể chứa secret. Với lỗi có thể phân loại ổn định, dùng error.type phù hợp thay vì message động.

## 10. Sampled không có nghĩa là đã export

Có nhiều giai đoạn sau quyết định sampling:

~~~text
Sampler
  |
  v
Span recording / non-recording
  |
  v
SpanProcessor
  |
  v
Exporter
  |
  v
OpenTelemetry Collector
  |
  v
Backend / storage
~~~

Sampled flag là một phần của quyết định sampling và propagation. Nó không báo trạng thái của các bước sau.

Một span sampled có thể không xuất hiện trong backend vì:

- SpanProcessor không được cấu hình hoặc bị tắt.
- Batch queue đầy hoặc span bị loại khi shutdown.
- Exporter gặp lỗi mạng, timeout hoặc lỗi xác thực.
- Collector receiver không nhận được dữ liệu.
- Collector processor lọc hoặc loại span.
- Exporter của Collector không gửi được đến backend.
- Backend từ chối dữ liệu hoặc áp dụng retention/filtering.

Một span RECORD_ONLY có thể được xử lý bởi SpanProcessor vì nó là span recording. Tùy processor và pipeline, dữ liệu có thể được chuyển tiếp hoặc xử lý nội bộ. Do đó, sampled flag false không tự chứng minh rằng không có dữ liệu span được ghi hoặc export.

Khi cần xác nhận dữ liệu đã đến nơi, hãy kiểm tra chỉ số exporter, log lỗi, trạng thái Collector và truy vấn backend. Không dùng sampled flag thay cho xác nhận delivery.

## 11. Head sampling và tail sampling

### 11.1. Head sampling

Head sampling đưa ra quyết định khi span gốc được tạo, trước khi biết kết quả cuối cùng của request. Nó có thể giảm lượng dữ liệu ngay tại ứng dụng.

Ưu điểm:

- Giảm chi phí tạo và export telemetry cho trace bị DROP.
- Dễ triển khai với SDK sampler.
- Parent-based sampling giúp giữ quyết định nhất quán giữa dịch vụ.

Giới hạn:

- Quyết định được đưa ra trước khi biết request có lỗi hoặc chậm hay không.
- Một trace bị DROP ở đầu có thể không có dữ liệu để điều tra sự cố phát sinh về sau.
- Tỷ lệ lấy mẫu cố định có thể bỏ sót sự kiện hiếm.

### 11.2. Tail sampling

Tail sampling quyết định giữ hay loại trace sau khi Collector nhận đủ dữ liệu cần thiết để đánh giá, chẳng hạn có span lỗi, thời gian dài hoặc thuộc một nhóm dịch vụ quan trọng.

Luồng khái quát:

~~~text
Java services
  | ghi nhận và gửi spans
  v
OpenTelemetry Collector
  | gom spans theo trace
  | đánh giá điều kiện
  +--> giữ trace lỗi / chậm / quan trọng
  |
  +--> loại trace không phù hợp
  v
Backend
~~~

Tail sampling cần Collector nhận đủ span của trace trong cửa sổ chờ và cần cấu hình memory, decision wait, expected new traces per second cùng giới hạn phù hợp. Trong môi trường nhiều Collector instance, cần định tuyến các span của cùng trace đến cùng tail-sampling instance hoặc dùng kiến trúc hỗ trợ phân phối quyết định.

Nếu SDK head sampler DROP một trace trước khi export, Collector không thể khôi phục những span chưa bao giờ được gửi. Vì vậy, triển khai tail sampling thường yêu cầu cấu hình SDK/agent gửi đủ dữ liệu cần thiết đến Collector, sau đó mới ra quyết định giữ trace tại Collector.

### 11.3. RECORD_ONLY trong bối cảnh tail sampling

RECORD_ONLY cho phép span được ghi nhận trong tiến trình nhưng sampled flag không được đặt. Điều này có thể hữu ích trong các thiết kế cần xử lý span recording trước khi quyết định downstream, nhưng phải xác minh SDK processor và exporter thực sự chuyển các span đó đến Collector.

Không nên giả định chỉ cần đặt RECORD_ONLY là Collector sẽ nhận mọi span. Cần kiểm tra pipeline end-to-end, vì sampler, processor, exporter và cấu hình Collector đều ảnh hưởng kết quả.

## 12. Ví dụ kiểm tra hai giá trị trong Java

Có thể đọc cả hai giá trị trên cùng một span:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span span = Span.current();
SpanContext spanContext = span.getSpanContext();

boolean recording = span.isRecording();
boolean sampled = spanContext.isSampled();

logger.debug(
    "otel span recording={}, sampled={}, valid={}",
    recording,
    sampled,
    spanContext.isValid()
);
~~~

Ví dụ này chỉ phù hợp để minh họa kiểm tra trạng thái. Trong production, không nên log mọi lần kiểm tra hoặc log trace ID cùng dữ liệu nhạy cảm. Nếu cần chẩn đoán, ưu tiên metric hoặc diagnostic log có kiểm soát và tránh ghi quá nhiều dữ liệu.

Một helper có thể dùng khi cần tối ưu phần chuẩn bị telemetry:

~~~java
private void addDiagnosticAttributes(Span span, Result result) {
    if (!span.isRecording()) {
        return;
    }

    span.setAttribute("operation.result", result.category());
    span.setAttribute("operation.retry_count", result.retryCount());
}
~~~

Helper này chỉ bỏ qua việc ghi thuộc tính khi span không recording. Nó không được chứa hoặc điều khiển logic nghiệp vụ.

## 13. Kiểm thử các quyết định sampling

Nên kiểm tra sampler ở cấp SDK bằng các trường hợp đại diện:

| Kịch bản | isRecording() mong đợi | sampled mong đợi |
|---|---:|---:|
| Sampler DROP | false | false |
| Sampler RECORD_ONLY | true | false |
| Sampler RECORD_AND_SAMPLE | true | true |
| Parent-based với remote parent sampled theo nhánh mặc định | true | true |
| Parent-based với remote parent unsampled theo nhánh DROP mặc định | false | false |

Các kết quả parent-based phụ thuộc cấu hình từng nhánh. Nếu tổ chức thay đổi nhánh remote parent unsampled thành RECORD_ONLY, kết quả sẽ khác dòng mặc định trong bảng.

Trong test:

1. Tạo SdkTracerProvider với sampler xác định.
2. Tạo tracer và span.
3. Đọc isRecording() trước khi kết thúc span.
4. Đọc SpanContext.isSampled().
5. Ghi attribute/event và xác minh hành vi processor theo cấu hình.
6. Kết thúc span và kiểm tra exporter test hoặc processor nhận dữ liệu.
7. Tạo child span với parent context tương ứng để kiểm tra propagation và parent-based decision.

Không chỉ kiểm tra hai Boolean. Cần xác minh span có được processor nhận, exporter có nhận dữ liệu và sampled flag có được inject sang carrier đúng hay không.

## 14. Chẩn đoán các tình huống thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| sampled=false nhưng span có attributes trong processor | Sampler trả RECORD_ONLY | Kiểm tra sampler decision và processor |
| sampled=true nhưng isRecording=false | Span no-op, context được kế thừa hoặc span đã kết thúc | Kiểm tra implementation và vòng đời span |
| sampled=true nhưng không thấy span ở backend | Exporter/Collector/backend gặp lỗi hoặc dữ liệu bị lọc | Kiểm tra từng bước export |
| Dịch vụ downstream không ghi span | Remote parent unsampled và parent-based sampler chọn DROP | Kiểm tra traceparent và cấu hình nhánh parent-based |
| Một số span con có sampled khác kỳ vọng | Sampler tùy chỉnh hoặc context không được truyền đúng | Kiểm tra parent context và sampler |
| Tail sampler không thấy trace lỗi | SDK đã DROP trước khi gửi hoặc Collector thiếu một số span | Kiểm tra head sampler, routing và decision wait |
| Span ghi attribute rất tốn CPU dù không recording | Ứng dụng tính giá trị trước khi gọi API | Chỉ tính metadata tốn kém khi span recording |
| Logic nghiệp vụ thay đổi theo tỷ lệ sampling | isRecording được dùng sai như cổng điều kiện nghiệp vụ | Tách telemetry khỏi xử lý nghiệp vụ |

## 15. Nguyên tắc áp dụng trong Java/Spring Boot

Trong ứng dụng Java/Spring Boot, dùng SpanContext.isSampled() khi cần đọc sampled flag được truyền theo trace context. Dùng Span.isRecording() khi cần biết span hiện tại có ghi nhận attributes, events và status hay không. Đừng dùng một giá trị để thay thế giá trị còn lại.

Khi cấu hình parent-based sampler, hiểu rõ nhánh xử lý parent sampled, parent unsampled và root span. Nếu dùng RECORD_ONLY, kiểm tra các SpanProcessor và exporter để xác nhận dữ liệu recording được xử lý theo đúng mục tiêu. Nếu dùng tail sampling ở Collector, bảo đảm SDK không DROP dữ liệu trước khi Collector có cơ hội đánh giá.

Tách mọi quyết định telemetry khỏi logic nghiệp vụ. isRecording() có thể giúp giảm chi phí chuẩn bị thuộc tính chẩn đoán, nhưng không được dùng để bỏ qua validation, authorization, audit hoặc xử lý lỗi. Cuối cùng, sampled flag chỉ cho biết trạng thái sampling trong context; muốn xác nhận span đã được lưu, phải kiểm tra exporter, Collector và backend.

## Tài liệu tham khảo

- [OpenTelemetry Trace API — Span](https://opentelemetry.io/docs/specs/otel/trace/api/#span)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry Java API — Span](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/Span.html)
- [OpenTelemetry Java API — SpanContext](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/SpanContext.html)
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)

## Kết luận

Sampled flag thuộc SpanContext và được truyền qua các dịch vụ; isRecording() phản ánh khả năng ghi nhận dữ liệu của Span hiện tại trong tiến trình. Ba quyết định sampler DROP, RECORD_ONLY và RECORD_AND_SAMPLE cho thấy hai khái niệm này có thể khác nhau. Recording không đảm bảo export thành công, sampled cũng không chứng minh backend đã lưu dữ liệu. Với Java/Spring Boot, hãy dùng từng giá trị đúng mục đích, kiểm tra parent-based sampling và pipeline processor/exporter, đồng thời giữ sampling hoàn toàn độc lập với logic nghiệp vụ.
