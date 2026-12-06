# Phân biệt DROP, RECORD_ONLY và RECORD_AND_SAMPLE

Trong hệ thống Java/Spring Boot, một request có thể tạo nhiều span khi đi qua controller, service, database và các dịch vụ khác. Nếu lưu mọi span của mọi request, lượng telemetry có thể tăng nhanh theo lưu lượng. **Sampling** quyết định span nào được ghi nhận và span nào được đánh dấu để xuất, giúp cân bằng giữa khả năng điều tra, chi phí lưu trữ và tải xử lý.

OpenTelemetry định nghĩa ba quyết định lấy mẫu chính: `DROP`, `RECORD_ONLY` và `RECORD_AND_SAMPLE`. Ba quyết định này không đơn giản là ba mức tỷ lệ. Chúng thể hiện hai câu hỏi riêng: span có ghi nhận dữ liệu trong tiến trình hay không, và ngữ cảnh trace có được đánh dấu là sampled để các thành phần tiếp theo xử lý như một trace được chọn hay không.

Bài học này giải thích ý nghĩa từng quyết định, cách đọc trạng thái của span, quan hệ với parent-based sampling và W3C Trace Context, cùng cách cấu hình và kiểm tra sampling trong ứng dụng Java/Spring Boot.

## 1. Sampling quyết định điều gì?

Sampler được gọi khi một span mới được tạo. Nó nhận thông tin có sẵn tại thời điểm bắt đầu, chẳng hạn:

- Context của parent span, nếu có.
- Trace ID và tên span.
- Span kind, ví dụ server, client, producer, consumer hoặc internal.
- Attributes được cung cấp ngay khi tạo span.
- Links được cung cấp khi tạo span.

Sampler trả về một `SamplingResult`. SDK dùng kết quả này để quyết định span có recording hay không và sampled flag trong SpanContext có được bật hay không.

Sampling thường được thực hiện ở đầu trace hoặc tại từng span theo chính sách của sampler. Một quyết định ở đầu trace có thể ảnh hưởng đến các dịch vụ phía sau thông qua trace context được truyền trong request.

### 1.1. Hai khái niệm cần tách biệt

**Recording** cho biết span có ghi nhận dữ liệu trong tiến trình hay không. Khi recording, ứng dụng và instrumentation có thể thêm attributes, events, exception và status vào span.

**Sampled** là trạng thái được thể hiện trong `SpanContext` qua trace flags. Sampled flag được truyền cùng trace context để các dịch vụ phía sau biết quyết định sampling mà upstream đã đưa ra.

Hai trạng thái có liên quan nhưng không đồng nhất:

- Một span có thể recording nhưng chưa sampled.
- Một span có thể không recording nhưng vẫn mang SpanContext hợp lệ để giữ định danh trace.
- Sampled flag cho biết quyết định sampling, không chứng minh exporter đã gửi thành công hoặc backend đã lưu dữ liệu.

## 2. Ba quyết định sampling

| Quyết định | Span recording? | Sampled flag? | Hành vi thường thấy |
|---|---:|---:|---|
| `DROP` | Không | Tắt | Không ghi dữ liệu span; không được export bởi pipeline thông thường |
| `RECORD_ONLY` | Có | Tắt | Ghi dữ liệu trong tiến trình nhưng không được đánh dấu sampled |
| `RECORD_AND_SAMPLE` | Có | Bật | Ghi dữ liệu và đủ điều kiện được các span processor/exporter thông thường xuất đi |

### 2.1. DROP: không ghi span

`DROP` yêu cầu SDK tạo span không recording. Span vẫn có thể có SpanContext hợp lệ với Trace ID và Span ID, nhưng SDK không thu thập attributes, events hoặc exception của span đó.

Đặc điểm:

- `Span.isRecording()` trả về `false`.
- `SpanContext.isSampled()` trả về `false`.
- Các lời gọi ghi attribute hoặc event không tạo dữ liệu span được lưu.
- Các processor/exporter thông thường không nhận span này như một span được chọn để xuất.

DROP thường được dùng khi muốn loại bỏ phần lớn request theo tỷ lệ, hoặc khi parent span đã không được chọn và chính sách parent-based yêu cầu các span con kế thừa quyết định đó.

Một span bị DROP vẫn có thể giữ trace context để lời gọi tiếp theo biết trace ID và parent span ID. Vì vậy, DROP không nhất thiết có nghĩa ứng dụng mất toàn bộ thông tin định danh của trace; nó có nghĩa span hiện tại không được ghi nhận.

### 2.2. RECORD_ONLY: ghi nhận nhưng không đánh dấu sampled

`RECORD_ONLY` yêu cầu SDK tạo span có recording, nhưng sampled flag không được bật.

Đặc điểm:

- `Span.isRecording()` trả về `true`.
- `SpanContext.isSampled()` trả về `false`.
- Attributes, events và exception có thể được ghi trong vòng đời span.
- Các span processor/exporter thông thường thường chỉ xuất span có sampled flag bật, nên RECORD_ONLY không đồng nghĩa span sẽ xuất hiện trong backend.

RECORD_ONLY có thể hữu ích khi cần ghi nhận dữ liệu trong tiến trình hoặc cho một processor tùy chỉnh xử lý theo chính sách riêng. Tuy nhiên, không nên chọn quyết định này với kỳ vọng dữ liệu sẽ tự động xuất qua OTLP exporter thông thường.

Vì sampled flag vẫn tắt, dịch vụ phía sau dùng parent-based sampler mặc định thường xem parent là chưa sampled và có thể DROP span con. Nếu muốn các dịch vụ phía sau cũng recording-only, cần cấu hình nhánh parent-not-sampled phù hợp ở các dịch vụ đó.

### 2.3. RECORD_AND_SAMPLE: ghi nhận và đánh dấu sampled

`RECORD_AND_SAMPLE` yêu cầu SDK ghi nhận span và bật sampled flag trong SpanContext.

Đặc điểm:

- `Span.isRecording()` trả về `true`.
- `SpanContext.isSampled()` trả về `true`.
- Attributes, events, exception và status được ghi nhận.
- Span đủ điều kiện được span processor/exporter thông thường chuyển đến Collector hoặc backend.

Đây là quyết định thường dùng cho trace được chọn trong head-based sampling. Khi trace context được truyền sang dịch vụ tiếp theo, sampled flag giúp parent-based sampler ở dịch vụ đó tiếp tục giữ trace theo cùng quyết định.

Sampled flag không bảo đảm dữ liệu chắc chắn đến backend. Exporter có thể gặp timeout, Collector có thể từ chối dữ liệu, hoặc backend có thể lỗi. Sampling quyết định việc chọn dữ liệu; pipeline export chịu trách nhiệm chuyển dữ liệu đã chọn.

## 3. So sánh trạng thái trong Java

Có thể kiểm tra recording và sampled độc lập:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public void inspectCurrentSpan() {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    boolean valid = spanContext.isValid();
    boolean recording = span.isRecording();
    boolean sampled = spanContext.isSampled();

    System.out.println("valid=" + valid);
    System.out.println("recording=" + recording);
    System.out.println("sampled=" + sampled);
}
~~~

Bảng kết quả điển hình:

| Quyết định | `isValid()` | `isRecording()` | `isSampled()` |
|---|---:|---:|---:|
| `DROP` | Có thể `true` | `false` | `false` |
| `RECORD_ONLY` | `true` | `true` | `false` |
| `RECORD_AND_SAMPLE` | `true` | `true` | `true` |

`isValid()` kiểm tra định danh của SpanContext, không cho biết span có recording hoặc sampled. Không dùng một phép kiểm tra thay cho hai phép còn lại.

Ví dụ, nếu `isRecording()` là `false` nhưng `isValid()` là `true`, có thể span đã bị DROP hoặc được tạo từ một context không recording. Nếu recording là `true` nhưng sampled là `false`, có thể sampler trả RECORD_ONLY. Nếu cả hai đều true, span được ghi nhận và đánh dấu sampled.

## 4. Sampling decision được tạo khi nào?

Sampling decision được đưa ra khi span bắt đầu. Sampler có thể dùng các thuộc tính đã biết ở thời điểm đó, nhưng không thể dựa vào thông tin chỉ xuất hiện sau khi span hoàn tất.

Sampler không thể trực tiếp biết trước:

- Span cuối cùng có exception hay không.
- HTTP response status sau khi request xử lý xong.
- Tổng thời lượng span.
- Các event được thêm trong quá trình xử lý.
- Kết quả nghiệp vụ chỉ có sau khi gọi dependency.

Vì vậy, quy tắc như “chỉ lấy mẫu request bị lỗi” không thể được quyết định hoàn chỉnh bằng head sampler thông thường nếu lỗi chỉ xuất hiện ở cuối request. Có thể dùng tail sampling ở Collector để chọn trace dựa trên dữ liệu đã nhận, hoặc chọn trước theo các thuộc tính có sẵn lúc bắt đầu như route, loại thao tác hoặc tenant tier đã được kiểm soát.

### 4.1. Attributes nào có thể ảnh hưởng đến sampler?

Các attributes truyền vào `spanBuilder` trước `startSpan()` có thể được sampler sử dụng. Attributes được thêm sau khi span đã bắt đầu không quay ngược lại để thay đổi quyết định sampling.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", "card")
    .startSpan();
~~~

Sampler có thể nhìn thấy `payment.method` nếu attribute được truyền trước khi span bắt đầu. Nếu ứng dụng gọi `span.setAttribute()` sau `startSpan()`, giá trị đó đến quá muộn để ảnh hưởng đến head sampling decision.

Không nên thêm ID có cardinality cao hoặc dữ liệu nhạy cảm chỉ để phục vụ sampling. Chọn những thuộc tính ổn định, có tập giá trị hữu hạn và có mục đích rõ ràng.

## 5. Parent-based sampling và quyết định của span cha

Trong hệ thống nhiều dịch vụ, một request thường đi qua nhiều process. Nếu mỗi service tự quyết định sampling độc lập, một trace có thể bị chia thành các phần rời rạc: service đầu DROP nhưng service sau lại RECORD_AND_SAMPLE, hoặc service đầu giữ trace nhưng service sau loại bỏ span.

`ParentBased` sampler giúp các span con tôn trọng quyết định sampled của parent. Nó phân biệt parent local/remote và parent sampled/not sampled; các nhánh này có thể được cấu hình bằng sampler riêng.

Với cấu hình parent-based thông dụng:

| Trạng thái parent | Nhánh được chọn | Hành vi thường cấu hình |
|---|---|---|
| Không có parent | Root sampler | Dùng tỷ lệ hoặc chính sách dành cho trace mới |
| Parent sampled | Parent-sampled | RECORD_AND_SAMPLE để giữ trace |
| Parent không sampled | Parent-not-sampled | DROP để loại span con theo quyết định upstream |
| Parent remote sampled | Remote-parent-sampled | Giữ quyết định sampled từ dịch vụ gọi đến |
| Parent remote không sampled | Remote-parent-not-sampled | Tôn trọng trạng thái chưa sampled từ dịch vụ gọi đến |

Các nhánh local và remote có thể được cấu hình riêng. Bảng trên mô tả hành vi thông dụng; sampler cụ thể phụ thuộc cấu hình của ứng dụng.

### 5.1. Ví dụ ParentBased với tỷ lệ 10% cho trace root

Java SDK có thể cấu hình sampler như sau:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();
~~~

Ở đây, root sampler chọn khoảng 10% trace mới dựa trên Trace ID. Các span có parent sẽ theo quyết định sampled của parent theo các nhánh mặc định của ParentBased sampler.

Tỷ lệ 10% chỉ là ví dụ. Hãy chọn tỷ lệ dựa trên lưu lượng, chi phí, yêu cầu điều tra và năng lực Collector/backend. Nếu dùng nhiều service, cấu hình parent-based nhất quán giúp các dịch vụ duy trì cùng quyết định sampling.

### 5.2. Điều gì xảy ra khi parent là RECORD_ONLY?

RECORD_ONLY có recording nhưng sampled flag tắt. Với parent-based sampler, nhánh parent-not-sampled được chọn vì sampled flag không bật.

Nếu nhánh parent-not-sampled mặc định là DROP, span con sẽ bị DROP. Nếu cấu hình nhánh đó là RECORD_ONLY, span con có thể recording nhưng sampled flag vẫn tắt. Việc chọn RECORD_ONLY ở parent không tự động yêu cầu mọi service phía sau ghi nhận hoặc export dữ liệu.

Điều này quan trọng khi thiết kế chính sách xuyên dịch vụ: hãy kiểm tra cả quyết định của root span và các nhánh parent-not-sampled ở service con. Chỉ nhìn `Span.isRecording()` ở một service chưa đủ để biết trace có được export toàn bộ hay không.

## 6. W3C Trace Context và sampled flag

Khi một service gọi service khác qua HTTP, propagator thường truyền trace context bằng header `traceparent`. Header chứa Trace ID, Parent ID và trace flags. Bit sampled trong trace flags cho biết quyết định sampling được truyền đi.

Ví dụ header sampled:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Ví dụ header chưa sampled:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
~~~

Trong ví dụ, byte flags `01` biểu thị sampled flag được bật; `00` biểu thị sampled flag tắt. Trace ID vẫn được giữ nguyên giữa hai header, còn Parent ID thay đổi theo span đang thực hiện lời gọi tiếp theo.

### 6.1. Sampled flag không phải bằng chứng export thành công

Khi traceparent mang sampled flag bật, dịch vụ nhận có thể tiếp tục lấy mẫu theo parent-based policy. Nhưng dữ liệu vẫn có thể mất sau đó do:

- Span processor hoặc exporter lỗi.
- Hàng đợi batch đầy.
- Collector không truy cập được.
- Collector filter hoặc sampling processor loại bỏ trace.
- Backend từ chối hoặc không lưu dữ liệu.

Vì vậy, cần kiểm tra cả trace context, SDK export, Collector pipeline và backend ingestion khi điều tra trace bị thiếu.

### 6.2. Trường hợp parent không sampled nhưng child lại sampled

Nếu service con dùng sampler độc lập thay vì parent-based, nó có thể chọn RECORD_AND_SAMPLE dù parent không sampled. Trace khi đó có thể chỉ chứa span ở service con, trong khi span cha không có trong backend.

Đây có thể là chính sách có chủ đích trong một số hệ thống, nhưng thường làm trace khó hiểu và gây ra trace không đầy đủ. Nếu muốn lấy mẫu nhất quán xuyên dịch vụ, hãy dùng parent-based sampler hoặc một chính sách tương đương được thiết kế rõ ràng.

## 7. Custom sampler và ba quyết định

Khi cần chính sách khác với tỷ lệ cố định, có thể triển khai `Sampler` tùy chỉnh. Sampler nhận thông tin span ở thời điểm bắt đầu và trả một trong ba quyết định.

Ví dụ dưới đây chọn giữ trace cho thao tác thanh toán; các thao tác khác chỉ ghi nhận tại chỗ:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Link;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Context;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.samplers.SamplingDecision;
import io.opentelemetry.sdk.trace.samplers.SamplingResult;

import java.util.List;

public final class PaymentSampler implements Sampler {
    @Override
    public SamplingResult shouldSample(
        Context parentContext,
        String traceId,
        String name,
        SpanKind spanKind,
        Attributes attributes,
        List<Link> parentLinks
    ) {
        if (name.startsWith("payment.")) {
            return SamplingResult.create(
                SamplingDecision.RECORD_AND_SAMPLE
            );
        }

        return SamplingResult.create(
            SamplingDecision.RECORD_ONLY
        );
    }

    @Override
    public String getDescription() {
        return "PaymentSampler";
    }
}
~~~

Ví dụ minh họa ba quyết định ở cấp sampler. Chính sách production cần xem xét parent context và tránh phá vỡ tính nhất quán của trace. Nếu một span con nhận parent sampled, không nên tùy tiện trả DROP hoặc RECORD_ONLY vì có thể làm đứt trace. Thường nên bọc quy tắc tùy chỉnh trong ParentBased sampler hoặc xử lý các nhánh parent một cách tường minh.

### 7.1. Khi nào dùng RECORD_ONLY?

Chỉ dùng RECORD_ONLY khi có mục đích rõ ràng cho dữ liệu recording chưa sampled, ví dụ một processor tùy chỉnh cần quan sát dữ liệu trong tiến trình hoặc một chính sách nội bộ cần giữ trạng thái span mà không đặt sampled flag.

Nếu mục tiêu là gửi trace đến Collector bằng OTLP exporter tiêu chuẩn, RECORD_AND_SAMPLE thường là lựa chọn phù hợp. RECORD_ONLY không phải cách thay thế tỷ lệ sampling và không nên được hiểu là “giữ dữ liệu ở backend nhưng không đánh dấu sampled”.

### 7.2. Khi nào dùng DROP?

Dùng DROP khi không cần ghi span, chẳng hạn:

- Root trace không được chọn bởi tỷ lệ head sampling.
- Parent chưa sampled và chính sách yêu cầu các span con kế thừa quyết định.
- Một loại thao tác không cần quan sát chi tiết theo chính sách đã xác định.

Nếu cần thống kê tổng lưu lượng hoặc số lỗi của cả request đã DROP, hãy dùng metrics. Sampling traces không nên thay thế metric đếm request, error rate hoặc latency distribution.

## 8. Head sampling và tail sampling

**Head sampling** quyết định khi span bắt đầu, thường tại ứng dụng. Nó tiết kiệm tài nguyên sớm vì những span bị DROP không cần được ghi và gửi đi. Tuy nhiên, head sampler chưa biết kết quả cuối cùng của request.

**Tail sampling** quyết định sau khi Collector nhận các span của trace. Collector có thể chọn trace dựa trên thông tin hoàn chỉnh hơn, chẳng hạn trace có lỗi, thời lượng cao hoặc thuộc nhóm dịch vụ quan trọng.

| Tiêu chí | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm | Khi span bắt đầu | Sau khi Collector nhận span |
| Thông tin có thể dùng | Parent, Trace ID, tên, kind và attributes lúc bắt đầu | Dữ liệu span đã nhận, gồm status và duration |
| Vị trí thường gặp | SDK hoặc Java agent | OpenTelemetry Collector |
| Ưu điểm | Giảm lượng dữ liệu ngay tại nguồn | Có thể giữ trace lỗi hoặc chậm dựa trên kết quả cuối |
| Giới hạn | Không biết trước lỗi hoặc latency cuối cùng | Cần bộ nhớ, định tuyến trace và năng lực xử lý tại Collector |

Tail sampling không thể khôi phục span đã bị DROP tại SDK vì span đó chưa được gửi đến Collector. RECORD_ONLY cũng không tự xuất qua exporter thông thường, nên Collector không thể tail-sample dữ liệu chưa nhận được.

Nếu muốn Collector quyết định dựa trên trace hoàn chỉnh, cần bảo đảm các span cần thiết được gửi đến Collector trước khi tail sampling. Có thể dùng tỷ lệ head sampling cao hơn hoặc AlwaysOn ở nguồn trong phạm vi ngân sách cho phép, sau đó áp dụng chính sách tail sampling tại Collector.

## 9. Kiểm tra quyết định sampling trong ứng dụng

Khi debug sampling, hãy kiểm tra cả recording state và sampled flag. Một đoạn kiểm tra ngắn có thể giúp xác định SDK đã tạo loại span nào:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("checkout.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    Span current = Span.current();

    System.out.println(
        "recording=" + current.isRecording()
    );
    System.out.println(
        "sampled=" + current.getSpanContext().isSampled()
    );

    validateOrder();
} finally {
    span.end();
}
~~~

Để kiểm tra hành vi export, dùng exporter kiểm thử như `InMemorySpanExporter` trong môi trường test và xác nhận span nào thực sự được nhận. Không suy luận kết quả export chỉ từ `isRecording()`.

Một ma trận kiểm thử nên có:

| Sampling decision | isRecording | isSampled | Kỳ vọng với exporter thông thường |
|---|---:|---:|---|
| DROP | false | false | Không có span |
| RECORD_ONLY | true | false | Thông thường không xuất |
| RECORD_AND_SAMPLE | true | true | Span được chuyển đến processor/exporter nếu pipeline hoạt động |

Kết quả cụ thể còn phụ thuộc span processor được cấu hình. Nếu dùng processor tùy chỉnh, kiểm tra logic của processor đó để biết RECORD_ONLY có được xử lý theo cách riêng hay không.

## 10. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `isRecording()` false dù Trace ID hợp lệ | Span bị DROP hoặc context không recording | Kiểm tra sampler và parent context |
| Recording true nhưng không thấy span trong backend | Quyết định RECORD_ONLY hoặc lỗi export | Kiểm tra sampled flag, processor và exporter |
| Service con không có span | Parent chưa sampled và ParentBased chọn DROP | Kiểm tra traceparent flags và nhánh parent-not-sampled |
| Trace chỉ có một phần dịch vụ | Các service dùng sampler độc lập hoặc propagation sai | Kiểm tra parent-based policy và traceparent |
| Span lỗi không được giữ | Head sampler không biết lỗi ở thời điểm bắt đầu | Dùng tail sampling hoặc chính sách head dựa trên thông tin có sẵn |
| Collector không thấy trace bị DROP | SDK đã loại span trước export | Kiểm tra sampling tại nguồn |
| Sampled flag bật nhưng backend thiếu trace | Exporter, Collector hoặc backend gặp lỗi | Kiểm tra queue, retry, receiver và exporter |
| Trace volume tăng bất ngờ | Tỷ lệ root sampling hoặc nhánh parent thay đổi | Kiểm tra sampler có hiệu lực và cấu hình giữa các service |

Khi điều tra, lần lượt xác định quyết định tại root span, sampled flag được truyền đi, quyết định tại các span con và trạng thái export. Cách này giúp phân biệt trace bị loại có chủ đích với trace bị mất do lỗi pipeline.

## 11. Nguyên tắc thiết kế sampling

- Phân biệt recording với sampled flag; không dùng `isRecording()` để kết luận span sẽ được export.
- Dùng ParentBased sampler để giữ quyết định nhất quán qua các dịch vụ.
- Chọn root sampling ratio theo lưu lượng và ngân sách telemetry.
- Chỉ dùng RECORD_ONLY khi có mục đích xử lý nội bộ rõ ràng.
- Dùng metrics để đo tổng request, error rate và latency ngay cả khi traces được sampling.
- Dùng tail sampling khi cần chọn theo kết quả cuối như lỗi hoặc thời lượng, đồng thời gửi đủ span đến Collector.
- Không kỳ vọng Collector khôi phục span đã bị DROP ở SDK.
- Kiểm tra traceparent sampled flag ở ranh giới HTTP.
- Kiểm thử cả ba quyết định bằng exporter kiểm thử.
- Theo dõi exporter failure và Collector pipeline để phân biệt sampling với lỗi vận chuyển dữ liệu.

## 12. Checklist trước khi đưa sampling vào production

- [ ] Đã hiểu ý nghĩa `DROP`, `RECORD_ONLY` và `RECORD_AND_SAMPLE`.
- [ ] Đã kiểm tra riêng `Span.isRecording()` và `SpanContext.isSampled()`.
- [ ] Root sampler và tỷ lệ lấy mẫu phù hợp với lưu lượng.
- [ ] ParentBased sampler được cấu hình nhất quán giữa các service.
- [ ] Các nhánh parent sampled và parent not sampled có hành vi rõ ràng.
- [ ] Đã kiểm tra W3C `traceparent` và sampled flag qua lời gọi HTTP.
- [ ] Đã xác định thuộc tính có sẵn lúc bắt đầu span nếu dùng custom sampler.
- [ ] Không dùng head sampling để quyết định dựa trên lỗi hoặc duration chỉ xuất hiện sau khi span kết thúc.
- [ ] Tail sampling được cấp đủ dữ liệu và năng lực xử lý nếu được sử dụng.
- [ ] Metrics vẫn bao phủ tổng lưu lượng và lỗi của cả request không được lấy mẫu.
- [ ] Đã xác nhận span thực sự đến exporter và backend bằng kiểm thử.
- [ ] Đã kiểm tra hành vi khi Collector hoặc backend không sẵn sàng.

## Kết luận

DROP không ghi span; RECORD_ONLY ghi span trong tiến trình nhưng không bật sampled flag; RECORD_AND_SAMPLE vừa ghi span vừa đánh dấu sampled để pipeline thông thường có thể xuất dữ liệu. Span.isRecording() và SpanContext.isSampled() vì vậy trả lời hai câu hỏi khác nhau. Trong hệ thống Java/Spring Boot nhiều dịch vụ, ParentBased sampler và W3C Trace Context giúp các dịch vụ kế thừa quyết định sampling nhất quán. Khi cần chọn trace theo kết quả cuối, hãy cân nhắc tail sampling ở Collector và bảo đảm các span cần thiết đã được gửi đến đó.
