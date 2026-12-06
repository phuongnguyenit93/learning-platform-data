# Vai trò Sampler trong SDK và quyết định lúc tạo span

Sampler là thành phần của OpenTelemetry SDK quyết định một span có được ghi nhận và đánh dấu sampled hay không. Quyết định được đưa ra khi span bắt đầu, tức lúc mã gọi `SpanBuilder.startSpan()`. Với head sampling, SDK cần quyết định sớm vì dữ liệu có thể được tạo ở nhiều dịch vụ và được gửi đến Collector trong suốt quá trình xử lý.

Trong ứng dụng Java/Spring Boot, Sampler thường được cấu hình trên `SdkTracerProvider` hoặc qua biến môi trường khi dùng Java agent/autoconfigure. Một cấu hình phổ biến là **ParentBased + TraceIdRatioBased**: trace mới được chọn theo tỷ lệ, còn span con kế thừa quyết định từ parent. Cách này giữ các span trong cùng trace nhất quán khi context được truyền đúng.

## 1. Sampler nằm ở đâu trong trace pipeline?

Sampler thuộc trace SDK và tham gia vào quá trình tạo span. Nó không phải exporter, processor hay Collector. Sampler quyết định dữ liệu span có được ghi nhận hay không; các thành phần phía sau xử lý span đã được ghi nhận theo quyết định đó.

```mermaid
flowchart LR
    A[Application / Instrumentation] --> B[SpanBuilder.startSpan]
    B --> C[Sampler]
    C -->|Decision| D[Span]
    D --> E[SpanProcessor]
    E --> F[SpanExporter]
    F --> G[OpenTelemetry Collector]
```

Vai trò từng thành phần:

| Thành phần | Trách nhiệm |
| --- | --- |
| SpanBuilder | Khai báo tên, kind, parent, attributes ban đầu và tạo span |
| Sampler | Quyết định DROP, RECORD_ONLY hoặc RECORD_AND_SAMPLE |
| Span | Mang SpanContext, thời gian, attributes, events và status |
| SpanProcessor | Nhận span theo lifecycle và chuyển tiếp khi span kết thúc |
| SpanExporter | Gửi span đến Collector hoặc backend |
| Collector | Tiếp nhận, xử lý, có thể tail-sample và định tuyến dữ liệu |

Sampler không quyết định metric hay log pipeline. Cấu hình sampling trace không tự động tắt metrics hoặc logs.

## 2. Thời điểm SDK gọi Sampler

Sampler được gọi khi một span mới được tạo bằng `startSpan()`. SDK truyền cho Sampler thông tin đã biết tại thời điểm đó, thường gồm:

- Parent Context: span cha hoặc Context được truyền vào.
- Trace ID của span mới.
- Tên span.
- SpanKind như INTERNAL, SERVER, CLIENT, PRODUCER hoặc CONSUMER.
- Các attributes đã được đặt trên SpanBuilder trước khi gọi `startSpan()`.
- Các Span Links đã được khai báo trên builder.

Ví dụ:

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("payment.provider", "bank-a")
    .startSpan();
```

Các thuộc tính `payment.provider` đã được khai báo trước `startSpan()`, vì vậy một custom Sampler có thể nhận chúng trong đầu vào. Nếu gọi `span.setAttribute(...)` sau khi span đã bắt đầu, thuộc tính đó không thể quay ngược thời gian để thay đổi quyết định head sampling.

Điểm này quyết định loại chính sách có thể triển khai ở Sampler. Sampler có thể dựa trên thông tin sẵn có khi bắt đầu span; nó không thể biết trước thời lượng cuối cùng, exception xảy ra sau đó hoặc status cuối cùng của thao tác.

## 3. Ba SamplingDecision

OpenTelemetry SDK định nghĩa ba loại quyết định:

| Decision | Recording | Sampled flag | Ý nghĩa |
| --- | --- | --- | --- |
| DROP | Không | Không | Không ghi dữ liệu span |
| RECORD_ONLY | Có | Không | Ghi span trong tiến trình nhưng không đánh dấu sampled |
| RECORD_AND_SAMPLE | Có | Có | Ghi span và đánh dấu sampled để được giữ trong trace |

### 3.1 DROP

Với DROP, span không ghi nhận dữ liệu. SpanContext vẫn có thể tồn tại để giữ trace ID/span ID và phục vụ quan hệ Context, nhưng span không ghi attributes, events hoặc thời lượng như một span recording thông thường.

Đây là lựa chọn tiết kiệm tài nguyên nhất cho trace không được chọn. Nó phù hợp với các trace bị loại bởi chính sách head sampling.

### 3.2 RECORD_ONLY

Với RECORD_ONLY, span ở trạng thái recording nhưng sampled flag không được bật. Điều này có thể hữu ích cho một số processor tùy chỉnh hoặc xử lý cục bộ cần quan sát span mà không đánh dấu nó là sampled để truyền tiếp.

Không nên giả định RECORD_ONLY sẽ xuất hiện ở backend OTLP như RECORD_AND_SAMPLE. Các exporter và processor tiêu chuẩn thường dựa vào sampled flag khi quyết định xuất. Nếu dùng RECORD_ONLY, hãy xác minh hành vi của processor/exporter cụ thể và mục đích của chính sách.

### 3.3 RECORD_AND_SAMPLE

Với RECORD_AND_SAMPLE, span được ghi nhận và SpanContext có sampled flag. Đây là quyết định thường thấy khi trace được chọn để xuất đến backend.

Khi parent-based sampling được dùng, sampled flag của parent giúp các dịch vụ phía sau đưa ra quyết định tương ứng. Vì vậy, việc truyền W3C Trace Context chính xác là điều kiện quan trọng để trace không bị chia thành các phần có quyết định sampling khác nhau.

## 4. ParentBased Sampler

ParentBased Sampler ưu tiên quyết định của parent. Nếu span có parent, sampler xem trạng thái sampled của parent để quyết định span con. Nếu không có parent, nó dùng root sampler đã cấu hình.

Luồng quyết định khái quát:

```mermaid
flowchart TD
    A[New span] --> B{Has parent?}
    B -->|No| C[Apply root sampler]
    B -->|Yes| D{Parent sampled?}
    D -->|Yes| E[RECORD_AND_SAMPLE]
    D -->|No| F[DROP]
    C --> G[Create span with decision]
    E --> G
    F --> G
```

ParentBased có thể phân biệt parent local và remote, sampled và not sampled. Các nhánh này có thể được cấu hình riêng trong SDK. Cấu hình thông dụng dùng root sampler để quyết định trace mới và kế thừa quyết định của parent cho các span con.

Lợi ích:

- Các span trong cùng trace có quyết định sampling nhất quán.
- Dịch vụ downstream không tự chọn lại tỷ lệ độc lập khi đã nhận parent context.
- Trace có thể đi qua nhiều dịch vụ mà vẫn giữ sampled flag.
- Backend ít gặp trace bị thiếu span do mỗi dịch vụ tự áp dụng tỷ lệ khác nhau.

Nếu mất propagation, dịch vụ downstream có thể coi span là root mới và áp dụng root sampler độc lập. Khi đó trace có thể bị chia đoạn hoặc có các span không nhất quán.

## 5. TraceIdRatioBased Sampler

TraceIdRatioBased Sampler chọn một tỷ lệ trace dựa trên Trace ID. Ví dụ tỷ lệ 0,10 tương ứng mục tiêu chọn khoảng 10% trace root trong dài hạn.

```java
Sampler sampler = Sampler.traceIdRatioBased(0.10);
```

Sampler dùng Trace ID để đưa ra quyết định xác định (deterministic) cho cùng một ID. Khi kết hợp với ParentBased, quyết định root được kế thừa cho span con.

Tỷ lệ không có nghĩa mỗi khoảng thời gian cố định sẽ luôn chọn đúng 10% request. Đây là tỷ lệ thống kê trên tập trace đủ lớn. Với lưu lượng nhỏ, số lượng trace được chọn trong một khoảng ngắn có thể dao động.

Không nên tạo một tỷ lệ độc lập cho từng span nếu mục tiêu là lấy mẫu theo trace. Dùng ParentBased với root ratio sampler để các span con theo quyết định của trace cha.

## 6. Cấu hình ParentBased + TraceIdRatioBased trong Java SDK

Ví dụ cấu hình SDK:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        )
    )
    .build();
```

Trong ví dụ này:

- Trace mới không có parent được chọn theo tỷ lệ 10%.
- Span con của parent sampled được ghi nhận và sampled.
- Span con của parent không sampled bị loại theo nhánh parent-based mặc định.
- Quyết định được áp dụng tại thời điểm mỗi span bắt đầu.

Nếu cần dùng SDK này trong ứng dụng, hãy gắn provider vào `OpenTelemetrySdk` và quản lý lifecycle tập trung. Khi Java agent hoặc Spring Boot starter đã sở hữu SDK, cấu hình sampling qua cơ chế của agent/starter thay vì tạo thêm một provider độc lập.

## 7. Cấu hình qua Java agent hoặc SDK autoconfigure

Khi dùng Java agent hoặc SDK autoconfigure, có thể cấu hình sampler bằng biến môi trường:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Một số giá trị sampler thường gặp:

| Giá trị | Hành vi |
| --- | --- |
| `always_on` | Chọn mọi trace root |
| `always_off` | Loại mọi trace root |
| `traceidratio` | Chọn trace root theo tỷ lệ |
| `parentbased_always_on` | ParentBased với root sampler luôn chọn |
| `parentbased_always_off` | ParentBased với root sampler luôn loại |
| `parentbased_traceidratio` | ParentBased với root sampler theo tỷ lệ |

Tên và khả năng hỗ trợ cần được kiểm tra theo phiên bản Java agent/SDK đang triển khai. `OTEL_TRACES_SAMPLER_ARG` là tham số cho sampler tương ứng; với ratio sampler, giá trị thường nằm trong khoảng từ 0 đến 1.

Ví dụ cấu hình theo môi trường:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

Cấu hình này nhắm đến tỷ lệ 5% cho trace root mới. Các span con sẽ tuân theo quyết định của parent nếu context được truyền đúng. Endpoint, protocol và TLS cần khớp với Collector receiver trong môi trường thực tế.

## 8. Sampling decision và W3C Trace Context

W3C Trace Context truyền trace ID, parent span ID và trace flags qua header `traceparent`. Sampled flag cho biết trace context đang được đánh dấu sampled hay không.

Ví dụ dạng header:

```http
traceparent: 00-<trace-id>-<parent-span-id>-01
```

Byte cuối chứa trace flags; bit sampled được bật trong ví dụ trên. Nếu parent không sampled, giá trị flags tương ứng sẽ không bật bit đó.

Khi dịch vụ A gọi dịch vụ B:

1. Dịch vụ A tạo hoặc nhận trace context.
2. Sampler quyết định root span nếu chưa có parent.
3. HTTP instrumentation inject trace context vào `traceparent`.
4. Dịch vụ B extract context.
5. ParentBased Sampler của B đọc quyết định parent và xử lý span con tương ứng.

Việc truyền trace context không đảm bảo backend có dữ liệu nếu trace bị DROP ở đầu luồng. Tuy nhiên, nó vẫn giữ quan hệ trace context để các thành phần có thể tuân theo quyết định sampling.

## 9. Attributes ban đầu và giới hạn của Sampler

Sampler có thể nhận các attributes được đặt trước `startSpan()`. Điều này hữu ích nếu quyết định cần dựa trên loại thao tác đã biết ngay khi tạo span.

Ví dụ:

```java
Span span = tracer.spanBuilder("order.submit")
    .setAttribute("order.channel", "partner")
    .setAttribute("operation.priority", "high")
    .startSpan();
```

Một custom Sampler có thể xem tên span, SpanKind và các attributes ban đầu. Tuy nhiên, cần giữ chính sách đơn giản, ổn định và tránh đưa dữ liệu nhạy cảm vào đầu vào sampler.

Sampler không thể dựa vào:

- HTTP response status chưa xuất hiện.
- Exception chỉ xảy ra sau khi xử lý.
- Thời lượng span cuối cùng.
- Attributes được thêm sau `startSpan()`.
- Kết quả của một span con chưa được tạo.

Nếu cần giữ trace dựa trên lỗi cuối cùng, latency thực tế hoặc thuộc tính chỉ biết sau khi request hoàn tất, head sampler ở SDK không có đủ thông tin tại thời điểm quyết định.

## 10. Head sampling và tail sampling

Head sampling quyết định khi span bắt đầu. Tail sampling quyết định sau khi Collector đã nhận được đủ dữ liệu của trace hoặc sau một khoảng chờ được cấu hình.

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm | Khi span bắt đầu trong SDK | Sau khi Collector nhận dữ liệu |
| Thông tin có thể dùng | Parent, Trace ID, tên, kind, attributes ban đầu | Kết quả, lỗi, latency và dữ liệu span đã nhận |
| Giảm tải trước khi gửi | Có | Không; dữ liệu đã đi đến Collector |
| Giữ trace lỗi theo kết quả cuối | Không trực tiếp | Có thể |
| Vị trí cấu hình | SDK/Java agent | Collector processor |

Ví dụ: muốn lấy 5% trace bình thường nhưng giữ mọi trace có lỗi hoặc thời gian vượt ngưỡng. Head sampling không thể biết trước kết quả cuối, nên có thể cần gửi tỷ lệ phù hợp đến Collector rồi dùng tail sampling.

Tail sampling yêu cầu Collector nhận đủ các span của cùng trace. Nếu các span của một trace bị phân tán đến nhiều Collector instance mà không có cơ chế routing theo trace, chính sách tail sampling có thể đánh giá thiếu dữ liệu.

Một thiết kế thường gặp là head sampling có tỷ lệ đủ rộng để kiểm soát tải, sau đó tail sampling chọn trace quan trọng trong tập đã đến Collector. Tỷ lệ head quá thấp sẽ loại trace trước khi tail sampler có cơ hội xem xét.

## 11. Sampling và chi phí

Sampling giảm số lượng span được ghi nhận và xuất, qua đó giảm network, storage và chi phí truy vấn. Tuy nhiên, sampling không loại bỏ toàn bộ chi phí instrumentation:

- Agent vẫn có thể thực hiện các hook cần thiết ở thư viện.
- Sampler vẫn được gọi khi tạo span.
- Các lời gọi API và thao tác Context vẫn có chi phí.
- Metrics và logs không tự động giảm theo trace sampling.
- Span bị DROP không cung cấp chi tiết để điều tra sau đó.

Khi chọn tỷ lệ, cân nhắc:

- Lưu lượng request và số span trung bình mỗi trace.
- Chi phí backend và thời gian lưu trữ.
- Mức độ quan trọng của trace lỗi hoặc giao dịch quan trọng.
- Khả năng điều tra incident hiếm.
- Yêu cầu bảo mật và chính sách lưu trữ.
- Tác động đến dashboard, SLO và phân tích phân vị.

Không chọn tỷ lệ chỉ dựa trên một thời điểm tải thấp. Hãy đo trên traffic đại diện và xem xét cả đỉnh tải.

## 12. Kiểm tra hành vi Sampler trong ứng dụng

Có thể kiểm tra sampler bằng các tình huống có kiểm soát:

1. Cấu hình AlwaysOn trong môi trường thử nghiệm và xác nhận trace root được ghi nhận.
2. Cấu hình AlwaysOff và xác nhận span không được export.
3. Cấu hình ParentBased + ratio với tỷ lệ thấp, gửi nhiều request và quan sát tỷ lệ thống kê.
4. Tạo một span con dưới parent sampled và xác nhận span con cũng sampled.
5. Tạo một span con dưới parent không sampled và xác nhận quyết định được kế thừa.
6. Kiểm tra header `traceparent` giữa hai dịch vụ.
7. Thay đổi tỷ lệ và xác nhận cấu hình được nạp sau khi restart/rollout.
8. Kiểm tra log exporter và Collector để phân biệt bị DROP ở SDK với lỗi gửi dữ liệu.

Không đánh giá tỷ lệ bằng một vài request. Với mẫu nhỏ, kết quả có thể lệch đáng kể so với tỷ lệ cấu hình.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Trace bị thiếu span ở downstream | Propagation mất hoặc mỗi dịch vụ tự sampling độc lập | Dùng ParentBased và kiểm tra traceparent |
| Trace lỗi không xuất hiện | Head sampler đã DROP trước khi biết kết quả lỗi | Dùng tail sampling hoặc tăng head sampling |
| Tỷ lệ thực tế khác tỷ lệ cấu hình trong một khoảng ngắn | Số lượng trace nhỏ hoặc traffic không đồng đều | Đo trên tập đủ lớn |
| Span con không theo parent | Parent context không được extract hoặc sampler không parent-based | Kiểm tra propagator và sampler |
| Attributes thêm sau start không ảnh hưởng sampling | Sampler đã ra quyết định trước đó | Đặt attribute ban đầu trên SpanBuilder hoặc dùng tail sampling |
| Collector không thấy trace | Span bị DROP, exporter lỗi hoặc endpoint sai | Kiểm tra SDK decision, exporter và receiver |
| Chỉ thấy một phần trace | Một số dịch vụ không propagate hoặc cấu hình sampler không nhất quán | Kiểm tra trace context qua mọi hop |
| Tắt traces nhưng metrics vẫn còn | Sampling chỉ áp dụng trace pipeline | Cấu hình metrics exporter riêng nếu cần |

Khi điều tra trace bị thiếu, cần phân biệt ba tình huống: Sampler đã DROP span; span được sample nhưng exporter không gửi được; Collector nhận được nhưng pipeline/backend không lưu hoặc hiển thị. Ba tình huống này cần cách xử lý khác nhau.

## 14. Checklist cấu hình Sampler

- [ ] Xác định mục tiêu lấy mẫu theo trace hay theo từng thao tác.
- [ ] Chọn root sampler phù hợp với tải và chi phí.
- [ ] Dùng ParentBased để span con kế thừa quyết định parent.
- [ ] Cấu hình tỷ lệ qua SDK hoặc `OTEL_TRACES_SAMPLER_ARG`.
- [ ] Kiểm tra `traceparent` và propagation xuyên dịch vụ.
- [ ] Đặt attributes cần cho head sampling trước `startSpan()`.
- [ ] Không dựa vào lỗi hoặc latency cuối cùng trong head sampler.
- [ ] Dùng tail sampling khi quyết định cần thông tin sau khi span kết thúc.
- [ ] Định tuyến các span của cùng trace đến cùng tail-sampling Collector.
- [ ] Đánh giá riêng tác động lên traces, metrics và logs.
- [ ] Kiểm tra tỷ lệ trên traffic đủ lớn.
- [ ] Theo dõi lỗi exporter và Collector để phân biệt sampling với mất dữ liệu.

Sampler là điểm quyết định sớm trong trace SDK. Khi được cấu hình bằng ParentBased và root sampler phù hợp, ứng dụng Java/Spring Boot có thể kiểm soát lượng trace được ghi nhận mà vẫn giữ các span con nhất quán xuyên dịch vụ. Hiểu rõ thời điểm `startSpan()`, ba loại SamplingDecision và giới hạn thông tin có sẵn giúp chọn đúng head sampling hoặc tail sampling cho mục tiêu quan sát.
