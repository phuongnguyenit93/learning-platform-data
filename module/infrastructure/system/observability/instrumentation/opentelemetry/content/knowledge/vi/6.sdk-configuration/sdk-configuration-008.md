# Cấu hình propagators, sampler và tham số lấy mẫu

Trong hệ thống Java/Spring Boot có nhiều dịch vụ, một request thường đi qua HTTP client, server, database và message broker. Để trace thể hiện được toàn bộ hành trình, mỗi dịch vụ cần truyền context của trace sang dịch vụ kế tiếp. Đồng thời, hệ thống cần quyết định trace nào được ghi nhận để cân bằng khả năng chẩn đoán với chi phí lưu trữ và xử lý.

OpenTelemetry giải quyết hai việc này bằng hai cơ chế riêng: **propagator** truyền context qua ranh giới tiến trình; **sampler** quyết định span nào được ghi nhận. Propagator giúp các span thuộc cùng một request nối thành một trace. Sampler kiểm soát lượng trace được giữ lại. Cấu hình đúng cả hai giúp tránh trace bị đứt đoạn, các dịch vụ đưa ra quyết định lấy mẫu không nhất quán hoặc dữ liệu nhạy cảm bị lan truyền ngoài ý muốn.

## 1. Phân biệt propagation và sampling

Propagation và sampling thường được cấu hình cạnh nhau nhưng giải quyết hai vấn đề khác nhau:

| Cơ chế | Câu hỏi | Thành phần chính | Kết quả |
|---|---|---|---|
| Context propagation | Request hiện tại thuộc trace nào và span nào là cha? | `Context`, `TextMapPropagator`, carrier như HTTP headers | Dịch vụ nhận khôi phục trace context để tiếp tục trace |
| Sampling | Span/trace này có được ghi nhận và xuất đi không? | `Sampler` trong SDK hoặc sampling processor ở Collector | Quyết định giữ, loại hoặc chỉ ghi nhận span theo chính sách |

Một propagator không tự quyết định span có được sample hay không. Nó tuần tự hóa context hiện có, trong đó trace context có thể mang sampled flag. Sampler đọc parent context khi tạo span mới để đưa ra quyết định phù hợp. Tương tự, sampler không tự truyền trace ID qua HTTP; việc đó do propagator và instrumentation thực hiện.

```mermaid
flowchart LR
    A[Service A: server span] --> B[Context hiện hành]
    B --> C[Propagator inject]
    C --> D[HTTP headers]
    D --> E[Propagator extract]
    E --> F[Service B: parent context]
    F --> G[Sampler quyết định span mới]
    G --> H[Span con được ghi nhận hoặc loại]
```

## 2. Context được truyền qua đâu?

`Context` là vùng chứa thông tin đi cùng luồng thực thi. Trong tracing, context có thể chứa span hiện hành; ngoài ra còn có baggage và các giá trị context khác. Khi request đi qua ranh giới tiến trình, các giá trị cần truyền được mã hóa vào một **carrier** — ví dụ HTTP headers, metadata của gRPC hoặc headers của message.

Quy trình gồm hai thao tác:

1. **Inject**: dịch vụ gửi lấy context hiện hành, rồi propagator ghi thông tin cần truyền vào carrier.
2. **Extract**: dịch vụ nhận đọc carrier và khôi phục context để span tiếp theo có quan hệ với trace trước đó.

Với HTTP, Java agent hoặc instrumentation của framework được hỗ trợ thường tự inject context vào request đi ra và extract context từ request đi vào. Mã thủ công chỉ cần thiết khi dùng transport tùy chỉnh, carrier riêng hoặc framework chưa được instrument.

## 3. W3C Trace Context và Baggage

### W3C Trace Context

W3C Trace Context là định dạng chuẩn để truyền thông tin tracing qua các dịch vụ. Hai header phổ biến là:

- `traceparent`: chứa phiên bản định dạng, trace ID, parent span ID và trace flags. Trace flags bao gồm sampled flag để báo trạng thái lấy mẫu được truyền theo trace context.
- `tracestate`: mang thông tin bổ sung theo định dạng vendor-specific, cho phép hệ thống tracing tham gia duy trì trạng thái tương thích.

Ví dụ minh họa một `traceparent`:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong ví dụ, trace ID nhận diện toàn trace, parent span ID nhận diện span ở dịch vụ gửi, còn cờ `01` biểu thị sampled flag được bật. Dịch vụ nhận dùng trace ID đó và tạo span mới với parent là span vừa được truyền. Không tự tạo lại trace ID hoặc tự nối chuỗi header bằng tay; hãy để propagator kiểm tra định dạng và xử lý inject/extract.

### Baggage

Baggage là tập các cặp key-value có thể được truyền cùng context qua nhiều dịch vụ. Nó hữu ích cho metadata xuyên dịch vụ như nhóm khách hàng hoặc phiên bản luồng xử lý khi những thông tin đó thực sự cần thiết ở nhiều thành phần.

Baggage khác span attributes: baggage được thiết kế để truyền qua ranh giới dịch vụ, còn span attributes mô tả một span cụ thể. Việc propagate baggage không tự động biến mọi cặp baggage thành span attribute hoặc metric attribute. Nếu cần ghi một giá trị vào span, mã instrument phải chủ động đọc và đặt attribute phù hợp.

Không đưa token, mật khẩu, dữ liệu thanh toán, email hoặc thông tin cá nhân vào baggage. Giá trị có thể đi qua nhiều dịch vụ và nhiều miền tin cậy. Hãy dùng allowlist các khóa được phép, giới hạn kích thước, kiểm soát giá trị và loại bỏ metadata không cần thiết trước khi gửi ra ngoài.

## 4. Cấu hình propagators trong Java/Spring Boot

Với OpenTelemetry Java agent hoặc SDK autoconfigure, có thể cấu hình propagators bằng biến môi trường:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Giá trị này chọn W3C Trace Context và W3C Baggage. Tên cấu hình và các giá trị được hỗ trợ cần được đối chiếu với phiên bản Java agent/SDK đang dùng. Nếu framework đã được instrument tự động, agent thường sử dụng propagator đã cấu hình cho HTTP hoặc các transport được hỗ trợ.

Khi tự xây dựng SDK, có thể cấu hình composite propagator trong Java:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator textMapPropagator = TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance());

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(textMapPropagator))
        .build();
```

Đoạn mã chỉ minh họa cấu hình propagator; ứng dụng vẫn cần cấu hình tracer provider, meter provider, log pipeline và exporter phù hợp trước khi dùng trong production. Nếu SDK được tạo bởi Java agent hoặc Spring Boot starter, hãy dùng cấu hình của integration đó thay vì đăng ký thêm một SDK toàn cục cạnh tranh.

## 5. Inject và extract context với carrier tùy chỉnh

Ví dụ sau dùng `Map<String, String>` để minh họa carrier. Trong ứng dụng thật, setter/getter cần thao tác trên HTTP headers hoặc metadata của transport tương ứng; map chỉ giúp thấy rõ hai chiều inject và extract.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class HeaderPropagation {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(Map<String, String> carrier, String key) {
                    return carrier.get(key);
                }
            };

    public static Map<String, String> outgoingHeaders(OpenTelemetry otel) {
        TextMapPropagator propagator = otel.getPropagators()
                .getTextMapPropagator();
        Map<String, String> headers = new HashMap<>();
        propagator.inject(Context.current(), headers, SETTER);
        return headers;
    }

    public static void handleIncoming(
            OpenTelemetry otel,
            Map<String, String> incomingHeaders) {
        TextMapPropagator propagator = otel.getPropagators()
                .getTextMapPropagator();
        Context extracted = propagator.extract(
                Context.current(), incomingHeaders, GETTER);

        try (Scope scope = extracted.makeCurrent()) {
            // Xử lý request; span mới sẽ kế thừa context đã extract.
        }
    }
}
```

Khi extract, propagator trả về context mới dựa trên context gốc được truyền vào. Đặt context đó thành current trong phạm vi xử lý request để các span được tạo bên trong có thể kế thừa parent. Luôn đóng `Scope` để khôi phục context trước đó, đặc biệt khi dùng thread pool.

Với HTTP headers, tên header không phân biệt chữ hoa/chữ thường theo giao thức; carrier thực tế cần tuân thủ đặc điểm này. Không dùng map ví dụ trên như một triển khai HTTP production nếu cách lưu trữ header không xử lý đúng quy tắc của transport.

## 6. Sampler quyết định span nào được ghi nhận

Sampler là thành phần của SDK được gọi khi một span mới bắt đầu. Nó xem xét thông tin có tại thời điểm tạo span — chẳng hạn parent context, span name, span kind và các attributes ban đầu — rồi đưa ra quyết định lấy mẫu.

Các lựa chọn phổ biến gồm:

| Sampler | Hành vi | Trường hợp sử dụng |
|---|---|---|
| `always_on` | Sample mọi trace/span mới theo chính sách sampler | Local hoặc môi trường có lưu lượng thấp, cần quan sát đầy đủ |
| `always_off` | Không sample span mới | Tắt tracing có chủ đích trong môi trường cụ thể |
| `traceidratio` | Chọn một tỷ lệ trace dựa trên trace ID | Giảm lượng trace theo một tỷ lệ xác định |
| `parentbased_always_on` | Tuân theo quyết định của parent; trace gốc được sample | Giữ nhất quán quyết định xuyên dịch vụ, sample mọi trace gốc |
| `parentbased_always_off` | Tuân theo parent; trace gốc không được sample | Chính sách tắt tracing mặc định |
| `parentbased_traceidratio` | Tuân theo parent; dùng tỷ lệ cho trace gốc | Lựa chọn phổ biến để lấy mẫu phân tán với tỷ lệ kiểm soát |

### Parent-based sampling

Trong kiến trúc nhiều dịch vụ, parent-based sampler thường là lựa chọn an toàn để giữ tính nhất quán. Nếu span cha đã được sample, span con tiếp tục được sample; nếu span cha không được sample, span con kế thừa quyết định đó. Với trace gốc không có parent, sampler gốc (root sampler) mới đưa ra quyết định.

Ví dụ `parentbased_traceidratio` dùng trace ID ratio sampler cho trace gốc, rồi các dịch vụ phía sau kế thừa trạng thái sampled từ parent context. Điều này giúp các span trong cùng trace không tự đưa ra quyết định tỷ lệ độc lập và làm trace bị chia cắt.

### Trace ID ratio sampling

`traceidratio` chọn trace dựa trên trace ID thay vì tung một quyết định ngẫu nhiên độc lập cho từng span. Vì trace ID ổn định trong một trace, các thành phần áp dụng cùng một tỷ lệ có thể đạt quyết định nhất quán hơn. Tỷ lệ là xác suất mục tiêu, không phải cam kết chính xác rằng mọi cửa sổ thời gian đều giữ đúng phần trăm đó.

Tỷ lệ `0.10` tương ứng mục tiêu sample khoảng 10% trace gốc. `0.0` tương ứng không sample trace gốc; `1.0` tương ứng sample toàn bộ trace gốc. Cần tính đến lưu lượng, kích thước span, chi phí backend và yêu cầu điều tra trước khi chọn tỷ lệ.

## 7. Cấu hình sampler và tham số lấy mẫu

Với Java agent hoặc SDK autoconfigure, có thể cấu hình sampler qua biến môi trường:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

`OTEL_TRACES_SAMPLER` chọn loại sampler. `OTEL_TRACES_SAMPLER_ARG` truyền tham số cho sampler được chọn; với `traceidratio` hoặc `parentbased_traceidratio`, đây là tỷ lệ trong khoảng từ `0.0` đến `1.0`. Tham số không có cùng ý nghĩa cho mọi sampler, vì vậy cần đọc tài liệu cấu hình của phiên bản Java agent/SDK đang dùng.

Một số cấu hình thường gặp:

| Mục tiêu | `OTEL_TRACES_SAMPLER` | `OTEL_TRACES_SAMPLER_ARG` |
|---|---|---|
| Giữ tất cả trace gốc | `parentbased_always_on` | Không cần |
| Không giữ trace gốc | `parentbased_always_off` | Không cần |
| Sample khoảng 10% trace gốc và theo parent | `parentbased_traceidratio` | `0.10` |
| Sample khoảng 25% trace gốc và theo parent | `parentbased_traceidratio` | `0.25` |

Với SDK cấu hình bằng Java, có thể đặt sampler trực tiếp trên `SdkTracerProvider`:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)))
        .build();
```

Trong ví dụ, `0.10` áp dụng cho trace gốc; span có parent tuân theo trạng thái sampling của parent. Khi dùng SDK thủ công, gắn provider này vào `OpenTelemetrySdk` và quản lý vòng đời provider trong ứng dụng. Không cấu hình đồng thời sampler khác nhau ở nhiều lớp mà không xác định rõ lớp nào sở hữu quyết định.

## 8. Head sampling và tail sampling

Sampler của SDK thường thực hiện **head sampling**: quyết định được đưa ra khi span bắt đầu, trước khi biết toàn bộ kết quả của request. Cách này nhẹ và dễ mở rộng vì phần lớn trace bị loại sớm, giảm dữ liệu cần vận chuyển.

**Tail sampling** quyết định sau khi Collector nhận các span của trace và có thể xem kết quả hoàn chỉnh hơn, ví dụ giữ trace có lỗi hoặc có độ trễ cao. Tail sampling có thể hữu ích khi muốn ưu tiên các request bất thường mà head sampling ngẫu nhiên có thể bỏ qua.

| Tiêu chí | Head sampling ở SDK | Tail sampling ở Collector |
|---|---|---|
| Thời điểm quyết định | Khi span bắt đầu | Sau khi Collector nhận span của trace |
| Thông tin dùng để quyết định | Parent context và dữ liệu có lúc bắt đầu span | Có thể dùng trạng thái cuối, lỗi, latency và thuộc tính đã thu thập |
| Chi phí vận chuyển | Có thể loại sớm ở ứng dụng | Phải vận chuyển span đến Collector để đánh giá |
| Yêu cầu phân phối | Parent-based giúp kế thừa quyết định | Các span của cùng trace cần đến cùng đơn vị xử lý tail sampling |

Nếu dùng tail sampling, không được head-sample loại mất những span cần Collector đánh giá. Cần cấu hình sampler SDK để gửi đủ dữ liệu theo thiết kế, bố trí Collector phù hợp và định tuyến theo trace ID để các span của cùng trace được xử lý cùng nhau. Tail sampling cần bộ nhớ và tài nguyên để giữ trạng thái trace trong khoảng chờ; cấu hình timeout, giới hạn bộ nhớ và chính sách fallback là phần vận hành quan trọng.

## 9. Sampler chỉ thấy thuộc tính tại thời điểm tạo span

Quyết định head sampling được đưa ra khi gọi `startSpan()`. Những attributes được gán sau đó bằng `span.setAttribute(...)` không thể quay ngược thời gian để thay đổi quyết định đã đưa ra.

Ví dụ, nếu muốn sampler dựa vào loại request, cần đưa attribute đó vào `SpanBuilder` trước `startSpan()`:

```java
Span span = tracer.spanBuilder("orders.process")
        .setAttribute("order.priority", "high")
        .startSpan();
```

Không phải mọi sampler mặc định đều dùng các attributes này để quyết định; cần một sampler có logic phù hợp nếu muốn policy dựa trên thuộc tính. Với điều kiện chỉ biết sau khi request hoàn tất, tail sampling thường phù hợp hơn.

Không đặt dữ liệu nhạy cảm vào attributes chỉ để phục vụ sampling. Quyết định lấy mẫu không phải cơ chế bảo mật và dữ liệu có thể đã được ghi nhận hoặc truyền đi ở các bước khác.

## 10. Propagation qua tác vụ bất đồng bộ và message broker

Context không tự đi theo mọi thread hoặc message. Khi dùng executor, callback hoặc message broker, cần bảo đảm context được truyền qua đúng ranh giới:

- Với tác vụ Java bất đồng bộ, dùng cơ chế context propagation của OpenTelemetry hoặc instrumentation tương thích để bọc task/callback.
- Với message producer, inject context vào message headers trước khi gửi.
- Với message consumer, extract context từ headers trước khi xử lý và đặt context thành current trong phạm vi consumer.
- Với batch consumer xử lý nhiều message từ nhiều trace, có thể cần span mới và liên kết (`links`) đến các context nguồn thay vì ép mọi message thành một quan hệ cha-con duy nhất.

Không tự giữ một `Context` trong biến static dùng chung giữa các request. Cách đó có thể làm context của request này rò sang request khác khi ứng dụng dùng thread pool.

## 11. Chẩn đoán lỗi propagation và sampling

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Mỗi dịch vụ tạo một trace ID khác | Header không được inject/extract hoặc propagator không thống nhất | Kiểm tra `traceparent`, cấu hình `OTEL_PROPAGATORS`, instrumentation HTTP và carrier |
| Trace ID giống nhau nhưng parent-child sai | Context không được đặt current hoặc bị mất qua async boundary | Kiểm tra `Scope`, executor wrapper và thứ tự extract trước khi tạo span |
| Một số span có sampled flag khác nhau | Sampler không parent-based hoặc parent context bị mất | Kiểm tra sampler, remote parent và trace flags trong `traceparent` |
| Không thấy trace nào ở backend | Sampler `always_off`, ratio bằng 0, SDK chưa được cấu hình hoặc exporter lỗi | Kiểm tra sampler/arg, SDK provider, exporter và Collector pipeline |
| Trace lỗi không được giữ | Head sampling đã loại trace trước khi biết kết quả | Cân nhắc tail sampling và bảo đảm Collector nhận đủ span |
| Baggage không xuất hiện ở dịch vụ nhận | Baggage propagator không được cấu hình hoặc carrier bị lọc | Kiểm tra `OTEL_PROPAGATORS`, header `baggage` và allowlist |
| Baggage có ở context nhưng không có trên span | Baggage không tự động thành span attributes | Chủ động đọc giá trị cần thiết và gắn vào span nếu phù hợp |

Khi điều tra, kiểm tra từng ranh giới theo thứ tự: context hiện hành ở dịch vụ gửi, header sau inject, header đến dịch vụ nhận, context sau extract, parent của span mới, quyết định sampler và cuối cùng là exporter/Collector. Tránh thay đổi sampler trước khi xác nhận propagation hoạt động vì hai vấn đề có thể tạo ra triệu chứng gần giống nhau.

## Checklist cấu hình

- [ ] Dùng W3C Trace Context cho trace ID, parent span ID và trace flags.
- [ ] Cấu hình baggage chỉ khi có nhu cầu truyền metadata an toàn.
- [ ] Các dịch vụ thống nhất propagator và cách inject/extract.
- [ ] Context được giữ qua HTTP, executor, callback và message broker.
- [ ] Dùng parent-based sampler để các span kế thừa quyết định của parent.
- [ ] Chọn trace ID ratio theo lưu lượng và yêu cầu điều tra; ghi rõ ý nghĩa của sampler argument.
- [ ] Không kỳ vọng attributes được đặt sau `startSpan()` thay đổi head sampling decision.
- [ ] Nếu dùng tail sampling, Collector nhận đủ span và định tuyến cùng trace đến cùng đơn vị xử lý.
- [ ] Baggage không chứa secret hoặc dữ liệu cá nhân và được giới hạn theo allowlist.
- [ ] Kiểm tra riêng propagation, sampling và export khi chẩn đoán trace bị thiếu.

Propagator và sampler bổ sung cho nhau để duy trì trace xuyên dịch vụ trong khi kiểm soát lượng dữ liệu được ghi nhận. Propagator giữ quan hệ context qua các ranh giới vận chuyển; sampler quyết định dữ liệu span được giữ theo chính sách. Khi cấu hình W3C propagation, parent-based sampling và tỷ lệ phù hợp, ứng dụng Java/Spring Boot có thể tạo trace nhất quán mà vẫn kiểm soát được chi phí quan sát.
