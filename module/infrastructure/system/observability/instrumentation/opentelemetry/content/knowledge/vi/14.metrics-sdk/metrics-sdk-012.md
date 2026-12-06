# Mẫu liên kết (exemplar) và quan hệ với Context của phép đo

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích exemplar là gì và vì sao nó liên kết một phép đo metric với trace.
- Phân biệt exemplar với datapoint tổng hợp, span event và span link.
- Mô tả vai trò của Context tại thời điểm ghi measurement.
- Dùng Context hiện hành hoặc truyền Context tường minh khi ghi Counter và Histogram trong Java.
- Giải thích cách exemplar filter và reservoir quyết định phép đo nào được giữ làm mẫu.
- Nhận biết ảnh hưởng của head sampling, sampled flag và asynchronous instruments đến exemplar.
- Kiểm tra luồng metric-to-trace trong ứng dụng Java/Spring Boot và OpenTelemetry Collector.
- Bảo vệ dữ liệu nhạy cảm, cardinality và chi phí khi sử dụng exemplar.

## 1. Exemplar giải quyết vấn đề gì?

Metrics thường được tổng hợp để mô tả hành vi của hệ thống theo thời gian. Ví dụ, Histogram có thể cho biết độ trễ request theo các bucket, còn Counter cho biết tổng số request đã xử lý. Dữ liệu tổng hợp rất hữu ích để xây dashboard và cảnh báo, nhưng thường không cho biết một phép đo cụ thể đến từ request nào.

Khi một bucket latency tăng bất thường, người vận hành có thể muốn mở một trace đại diện để xem request đã đi qua những dịch vụ nào, span nào chậm và dependency nào gây ra độ trễ.

**Exemplar** là một mẫu phép đo được gắn kèm dữ liệu metric. Exemplar có thể chứa giá trị measurement, thời điểm ghi, một số thuộc tính được lọc và SpanContext nếu có. Nhờ trace ID và span ID, hệ thống quan sát có thể liên kết điểm metric với trace tương ứng.

Ví dụ: một Histogram đo thời gian xử lý HTTP tổng hợp độ trễ của nhiều request. Một exemplar có thể giữ lại một mẫu latency 1.8 giây cùng trace context của request đó. Khi xem bucket có độ trễ cao, backend hỗ trợ exemplar có thể cung cấp liên kết mở trace tương ứng.

~~~text
Nhiều request
  |  12 ms, 35 ms, 48 ms, 1800 ms, ...
  v
Histogram aggregation
  |
  +--> count, sum, bucket counts
  |
  +--> exemplar: value=1800 ms
                     |
                     +--> trace_id
                     +--> span_id
                              |
                              v
                         Trace tương ứng
~~~

Exemplar giúp chuyển từ câu hỏi "metric nào đang bất thường?" sang "một thao tác đại diện đã xảy ra như thế nào?". Nó bổ sung chiều sâu điều tra cho metric mà không biến metric thành một bản ghi riêng cho từng request.

## 2. Exemplar khác datapoint metric như thế nào?

Datapoint metric là kết quả aggregation theo instrument, attributes, thời gian và temporality. Exemplar là một mẫu measurement riêng được giữ kèm datapoint để cung cấp ngữ cảnh bổ sung.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Metric instrument | Ghi measurement | Histogram thời gian request |
| Datapoint | Giá trị tổng hợp được export | Count, sum, bucket counts |
| Exemplar | Mẫu một measurement được chọn | Một giá trị latency cùng trace context |
| Span | Mô tả một thao tác có thời gian bắt đầu/kết thúc | GET /orders |
| Span event | Sự kiện xảy ra trong vòng đời span | cache miss |
| Span link | Liên kết span với một SpanContext khác | Batch span liên hệ nhiều producer |

Exemplar không thay thế datapoint và không tạo một time series mới. Nó cũng không phải một span event. Exemplar thuộc dữ liệu metric; span event thuộc dữ liệu trace.

Một datapoint có thể không có exemplar. Một datapoint cũng không đảm bảo giữ tất cả các phép đo đã ghi. SDK sử dụng cơ chế chọn mẫu và reservoir để giới hạn số exemplar được giữ.

## 3. Nội dung của exemplar

Theo mô hình dữ liệu OpenTelemetry, exemplar có thể chứa:

- **Giá trị measurement:** giá trị số của phép đo được chọn.
- **Thời điểm:** thời điểm measurement được ghi.
- **Filtered attributes:** các thuộc tính của measurement bị loại khỏi attributes của datapoint theo cơ chế giới hạn cardinality; exemplar có thể giữ lại một số thuộc tính này để bổ sung ngữ cảnh.
- **SpanContext:** trace ID và span ID khi Context tại thời điểm ghi có span context phù hợp.

SpanContext giúp nối exemplar với trace. Nếu không có Context chứa span hợp lệ, exemplar vẫn có thể lưu giá trị và thời điểm mà không có trace ID/span ID.

Filtered attributes không phải cách để lưu mọi dữ liệu có cardinality cao. Đây là dữ liệu bổ sung có giới hạn theo cơ chế SDK. Không nên đưa user ID, order ID, token hoặc payload vào measurement với kỳ vọng exemplar sẽ giữ chúng an toàn.

Không phải backend nào cũng hiển thị toàn bộ trường exemplar theo cùng cách. Việc có thể bấm từ datapoint sang trace còn phụ thuộc exporter, Collector, backend và cấu hình lưu trace.

## 4. Context được lấy tại thời điểm ghi measurement

Exemplar có quan hệ trực tiếp với Context tại thời điểm instrument ghi measurement. Nếu span của request đang được kích hoạt, SDK có thể lấy SpanContext từ Context đó để gắn vào exemplar được chọn.

Ví dụ, một request vào Spring Boot tạo server span. Trong khi span đang là Context hiện hành, ứng dụng ghi thời gian xử lý vào Histogram. Measurement có thể mang trace context của request.

~~~text
HTTP request
   |
   v
Server span được kích hoạt
   |
   | Context.current() chứa span
   v
Histogram.record(duration, attributes, Context.current())
   |
   v
SDK aggregation + exemplar filter/reservoir
   |
   v
Datapoint có thể kèm exemplar và SpanContext
~~~

Nếu measurement được ghi ngoài phạm vi Context của request, exemplar sẽ không tự biết request nào đã tạo ra giá trị. Một trace ID được lưu ở biến toàn cục hoặc gắn thủ công không thay thế được Context đúng tại thời điểm measurement.

Điều này đặc biệt quan trọng với executor, callback và các luồng bất đồng bộ. Khi công việc chuyển sang thread khác, Context phải được truyền và kích hoạt đúng cách. Nếu không, metric vẫn được ghi nhưng exemplar có thể thiếu liên kết hoặc mang context không liên quan.

## 5. Ghi measurement với Context hiện hành trong Java

OpenTelemetry Java API cung cấp các overload ghi measurement nhận Context. Nếu không truyền Context tường minh, overload thông thường sử dụng Context hiện hành theo quy tắc API.

Ví dụ với Histogram:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.context.Context;

public class OrderControllerMetrics {
    private static final Attributes ATTRIBUTES =
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), "GET",
            AttributeKey.stringKey("http.route"), "/orders/{orderId}"
        );

    private final Histogram requestDuration;

    public OrderControllerMetrics(Histogram requestDuration) {
        this.requestDuration = requestDuration;
    }

    public OrderView handle(String orderId) {
        long startNanos = System.nanoTime();

        try {
            return loadOrder(orderId);
        } finally {
            double durationMillis =
                (System.nanoTime() - startNanos) / 1_000_000.0;

            requestDuration.record(
                durationMillis,
                ATTRIBUTES,
                Context.current()
            );
        }
    }

    private OrderView loadOrder(String orderId) {
        // Đọc và chuyển đổi dữ liệu đơn hàng.
        return orderRepositoryLoad(orderId);
    }

    private OrderView orderRepositoryLoad(String orderId) {
        // Minh họa lời gọi repository của ứng dụng.
        return null;
    }
}
~~~

Đây là ví dụ minh họa một method được gọi bên trong phạm vi HTTP server span do Java agent hoặc Spring instrumentation tạo. Không tạo thêm một server span trùng cho cùng request. Measurement được ghi trong finally khi request Context vẫn hiện hành; nếu gọi method này ngoài phạm vi request đã instrument, Context có thể không chứa span hợp lệ.

Nếu ứng dụng tự tạo span, hãy đặt thao tác record bên trong Scope của span đó và trước khi Scope đóng. Nếu ghi sau khi Scope đóng, Context hiện hành có thể đã trở về span cha hoặc Context gốc, khiến exemplar không còn gắn với span mong muốn.

Với request đồng bộ, nên dùng span hiện hành do instrumentation quản lý nếu có. Tên route cần được chuẩn hóa; không dùng URL chứa ID đơn hàng cụ thể làm tên span hoặc metric attribute.

## 6. Truyền Context tường minh khi ghi measurement

Khi code không thể dựa vào Context hiện hành hoặc cần thể hiện rõ Context thuộc thao tác nào, truyền Context trực tiếp vào API ghi measurement.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;

public void recordDuration(
        Histogram histogram,
        Context requestContext,
        Attributes attributes,
        double durationMillis) {
    histogram.record(durationMillis, attributes, requestContext);
}
~~~

Ở phía gọi, requestContext phải là Context được capture từ thao tác cần liên kết. Không tạo Context mới chỉ để chèn một trace ID giả. Hãy dùng Context có span context thật do OpenTelemetry quản lý.

Với Counter cũng có thể truyền Context tường minh:

~~~java
requestCounter.add(1, REQUEST_ATTRIBUTES, requestContext);
~~~

Khi ghi measurement ở nhiều lớp, truyền Context tường minh giúp kiểm soát chính xác nguồn ngữ cảnh. Tuy nhiên, không nhất thiết thêm Context vào mọi chữ ký hàm nếu lớp đó không cần nó. Có thể kích hoạt Context bằng Scope tại ranh giới phù hợp để các instrument bên dưới dùng Context.current().

## 7. Exemplar filter và reservoir

Không phải mọi measurement đều được giữ thành exemplar. SDK có hai khái niệm quan trọng:

- **Exemplar filter:** quyết định measurement có đủ điều kiện để được xem xét làm exemplar hay không.
- **Exemplar reservoir:** lưu giữ một số mẫu measurement trong quá trình aggregation, theo chiến lược và giới hạn của SDK.

Filter và reservoir giải quyết hai vấn đề khác nhau. Filter quyết định điều kiện chọn; reservoir kiểm soát số lượng mẫu được giữ.

Một số filter phổ biến trong OpenTelemetry SDK:

| Filter | Ý nghĩa tổng quát |
|---|---|
| always_on | Cho phép mọi measurement đủ điều kiện được xem xét |
| always_off | Không thu thập exemplar |
| trace_based | Ưu tiên measurement gắn với Context có sampled span context |

Tên cấu hình và giá trị mặc định cụ thể cần được xác nhận theo SDK hoặc Java agent đang dùng. Với trace-based filter, phép đo gắn với trace đã được sampling thường phù hợp để tạo liên kết có thể truy cập. Nếu trace bị head sampler loại bỏ, exemplar không nên được coi là cách khôi phục trace đã bị loại.

Reservoir giới hạn số exemplar được giữ. Chiến lược reservoir, số lượng mẫu, cách phân bổ theo instrument hoặc bucket có thể phụ thuộc SDK, aggregation và phiên bản. Vì vậy, không giả định mỗi request hoặc mỗi bucket luôn có đúng một exemplar.

### 7.1. Vì sao cần reservoir?

Một ứng dụng có thể ghi hàng nghìn hoặc hàng triệu measurement trong một khoảng thời gian. Nếu giữ tất cả làm exemplar, lượng dữ liệu sẽ tăng nhanh và làm mất mục tiêu tiết kiệm của metrics.

Reservoir chọn một số mẫu đại diện để gắn với datapoint. Metric vẫn giữ aggregation như count, sum và bucket counts; exemplar chỉ bổ sung một số phép đo cụ thể có ngữ cảnh.

## 8. Quan hệ giữa exemplar và head sampling

Head sampling quyết định việc ghi nhận trace khi span được tạo. Nếu sampler chọn DROP, span không recording và trace context thường không mang sampled flag. Trace-based exemplar filter thường không chọn phép đo đó làm exemplar gắn với trace.

Nếu sampler chọn RECORD_AND_SAMPLE, span recording và sampled flag được đặt. Measurement được ghi trong Context của span có thể đủ điều kiện để trace-based filter xem xét.

Nếu sampler chọn RECORD_ONLY, span recording nhưng sampled flag không được đặt. Measurement có thể được ghi vào aggregation, nhưng trace-based filter thường không chọn nó vì Context không sampled. Hành vi cụ thể còn phụ thuộc filter đang cấu hình.

| Quyết định sampler | Span recording | Sampled flag | Khả năng được trace-based exemplar filter chọn |
|---|---:|---:|---|
| DROP | Không | Không | Thường không |
| RECORD_ONLY | Có | Không | Thường không |
| RECORD_AND_SAMPLE | Có | Có | Có thể, nếu reservoir giữ mẫu |

Đây là khả năng được xem xét, không phải cam kết exemplar sẽ xuất hiện. Reservoir có thể chọn một phép đo khác; datapoint có thể không chứa exemplar trong lần collection đó.

### 8.1. Exemplar không thay thế sampling

Exemplar không làm trace bị DROP xuất hiện trở lại. Nó chỉ tham chiếu đến SpanContext của phép đo đã được chọn. Nếu trace không được export hoặc bị loại ở pipeline, liên kết có thể không mở được trace dù exemplar còn trong metric.

Muốn điều tra request hiếm hoặc lỗi quan trọng, cần thiết kế head sampling, tail sampling và pipeline Collector phù hợp. Exemplar là một điểm vào trace từ metric, không phải cơ chế lưu toàn bộ trace.

## 9. Exemplar và asynchronous instruments

Asynchronous instruments như ObservableGauge thường ghi trạng thái tại thời điểm collection thông qua callback. Callback không nhất thiết gắn với một request cụ thể và có thể chạy trên thread collection của SDK.

Ví dụ queue depth được đọc từ snapshot trong callback. Giá trị đó phản ánh trạng thái queue tại thời điểm collection, không đại diện cho một request đã tạo ra queue depth. Vì vậy, thường không có trace context phù hợp để liên kết exemplar với một request.

Không lấy Context của request gần nhất, lưu Context toàn cục hoặc tự gắn trace ID tùy ý vào callback chỉ để tạo exemplar. Cách đó dễ tạo liên kết sai và có thể làm lộ ngữ cảnh giữa các request.

Exemplar có ý nghĩa rõ nhất với synchronous measurements được ghi tại điểm xảy ra thao tác, ví dụ request duration, database call duration hoặc số lần thử trong một span đang hoạt động. Với asynchronous measurement, chỉ dùng Context nếu thật sự có một thao tác cụ thể và đúng ngữ nghĩa đang được đo; không bịa quan hệ nhân quả.

## 10. Ví dụ kết hợp Histogram, span và Context trong Spring Boot

Trong một ứng dụng Java/Spring Boot, có thể đăng ký Histogram một lần trong bean metrics và ghi duration khi xử lý request. Nếu server instrumentation đã tạo span, Span.current() và Context.current() có thể lấy ngữ cảnh hiện hành.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Component;

@Component
public class RequestMetrics {
    private static final Attributes ORDER_ROUTE =
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), "GET",
            AttributeKey.stringKey("http.route"), "/orders/{orderId}"
        );

    private final Histogram duration;

    public RequestMetrics(Meter meter) {
        this.duration = meter.histogramBuilder("app.request.duration")
            .setUnit("ms")
            .setDescription("Duration of application request handling")
            .build();
    }

    public void record(double durationMillis) {
        Context context = Context.current();
        Span currentSpan = Span.current();

        if (currentSpan.getSpanContext().isValid()) {
            duration.record(durationMillis, ORDER_ROUTE, context);
        } else {
            duration.record(durationMillis, ORDER_ROUTE);
        }
    }
}
~~~

Đoạn mã là ví dụ rút gọn; Meter được inject từ OpenTelemetry. Trong production, không nên tạo một Histogram cho từng request. Instrument phải được đăng ký một lần và tái sử dụng. Việc kiểm tra SpanContext hợp lệ giúp phân biệt phép đo có ngữ cảnh trace với phép đo không có span hiện hành.

Nếu muốn dùng trace-based exemplar filter, hãy xác minh sampled flag của span hiện hành và cấu hình filter trong SDK. Đoạn mã không đảm bảo mỗi lần record sẽ tạo exemplar vì reservoir có quyền chọn mẫu.

## 11. Context trong tác vụ bất đồng bộ

Nếu request submit một tác vụ vào executor rồi ghi metric trong worker thread, Context cần được capture tại thời điểm submit và kích hoạt khi task chạy.

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("order.background-enrichment")
        .setParent(captured)
        .startSpan();

    try (Scope scope = child.makeCurrent()) {
        long duration = performEnrichment();
        enrichmentDuration.record(
            duration,
            ENRICHMENT_ATTRIBUTES,
            Context.current()
        );
    } finally {
        child.end();
    }
}));
~~~

Trong ví dụ, Context được capture từ request và được kích hoạt trong task. Một span con mới được tạo để đại diện công việc nền; measurement được ghi khi span con đang hiện hành nên exemplar có thể liên kết với thao tác enrichment.

Nếu công việc chạy sau khi request đã kết thúc và có vòng đời độc lập, hãy cân nhắc tạo trace mới và liên kết với context ban đầu bằng span link. Không giữ một request span đã kết thúc làm ngữ cảnh cho một tác vụ dài hạn chỉ để exemplar có trace ID.

## 12. Đưa exemplar qua SDK, exporter và Collector

Exemplar được tạo trong metric SDK và đi cùng dữ liệu metric khi được export. Nó không phải một tín hiệu riêng như traces, metrics hoặc logs.

~~~text
Java/Spring Boot
  |
  | Histogram.record(value, attributes, Context)
  v
Meter SDK
  | aggregation
  | exemplar filter
  | exemplar reservoir
  v
MetricData có thể chứa exemplar
  |
  | OTLP metric exporter
  v
OpenTelemetry Collector
  |
  | processors / exporters
  v
Metrics backend
  |
  | exemplar trỏ đến trace ID + span ID
  v
Trace backend
~~~

Để liên kết hoạt động end-to-end:

1. Ứng dụng ghi measurement trong Context đúng.
2. SDK filter và reservoir giữ exemplar.
3. Metric exporter chuyển exemplar trong OTLP.
4. Collector nhận và chuyển tiếp metric mà không làm mất exemplar.
5. Backend metrics hỗ trợ lưu và hiển thị exemplar.
6. Trace tương ứng cũng được export và lưu trong backend trace có thể truy vấn.

Nếu metric backend và trace backend khác nhau, giao diện cần được cấu hình để mở trace theo trace ID/span ID hoặc dùng trace URL template. Chỉ có exemplar trong metric không đủ để bảo đảm liên kết UI hoạt động.

## 13. Cấu hình và kiểm tra exemplar trong Java

Java SDK có thể cấu hình exemplar filter khi xây dựng SdkMeterProvider. Ví dụ minh họa:

~~~java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.ExemplarFilter;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setExemplarFilter(ExemplarFilter.traceBased())
    .build();
~~~

Tên package và khả năng cấu hình có thể thay đổi theo phiên bản SDK; hãy dùng đúng phiên bản dependency của dự án. Nếu Java agent hoặc Spring Boot starter đã quản lý SDK, cấu hình exemplar filter qua cơ chế autoconfigure của integration đó, không tạo MeterProvider thứ hai.

Một số bản Java autoconfigure hỗ trợ biến cấu hình OTEL_METRICS_EXEMPLAR_FILTER với các giá trị như always_on, always_off và trace_based. Hãy xác minh giá trị mặc định và khả năng hỗ trợ trong đúng phiên bản agent/SDK. Không giả định cấu hình có hiệu lực nếu SDK được tạo thủ công và không đọc autoconfigure properties.

### 13.1. Kiểm thử exemplar

Một bài kiểm thử hữu ích cần:

1. Tạo SDK với metric reader kiểm thử và exporter hoặc reader có thể đọc MetricData.
2. Tạo span có sampled context bằng sampler xác định.
3. Kích hoạt span bằng Scope.
4. Ghi một measurement có giá trị dễ nhận biết.
5. Chủ động collect metrics.
6. Kiểm tra datapoint có exemplar nếu filter và reservoir chọn measurement đó.
7. Kiểm tra exemplar chứa trace ID/span ID đúng với span đã tạo.
8. Thử ghi measurement không có span hoặc có parent không sampled để xác nhận filter hoạt động đúng.
9. Kiểm tra datapoint aggregation vẫn đúng dù exemplar không xuất hiện.

Không viết test giả định mọi lần record đều có exemplar. Reservoir có thể chọn mẫu khác hoặc không có mẫu phù hợp trong lần collection. Để test ổn định, dùng cấu hình filter/reservoir hỗ trợ kiểm thử của SDK và kiểm tra hành vi theo hợp đồng phiên bản đang dùng.

## 14. Chẩn đoán khi exemplar không xuất hiện hoặc không mở được trace

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Metric có datapoint nhưng không có exemplar | Filter loại measurement hoặc reservoir không chọn mẫu | Kiểm tra filter, reservoir và loại instrument |
| Exemplar có giá trị nhưng thiếu trace ID/span ID | Measurement được ghi ngoài Context có span hợp lệ | Kiểm tra Context tại thời điểm record |
| Exemplar không được chọn dù span recording | Trace-based filter thấy sampled flag false | Kiểm tra sampler decision và SpanContext.isSampled() |
| Exemplar có trace ID nhưng không tìm thấy trace | Trace bị drop, exporter lỗi hoặc backend không lưu trace | Kiểm tra trace pipeline độc lập với metric pipeline |
| Exemplar mất sau Collector | Processor/exporter hoặc backend không giữ trường exemplar | Kiểm tra OTLP payload và cấu hình pipeline |
| Liên kết mở sai trace | Context bị rò giữa thread hoặc capture sai thời điểm | Kiểm tra Scope và async propagation |
| Exemplar không hiển thị trên dashboard | Backend/UI chưa hỗ trợ hoặc chưa bật exemplar | Kiểm tra khả năng backend và trace URL mapping |
| Có exemplar nhưng không nên liên kết | Context cũ hoặc request span đã kết thúc | Xác định lại ranh giới công việc và Context |

Khi chẩn đoán, tách ba câu hỏi:

- SDK có tạo exemplar không?
- Export pipeline có chuyển exemplar không?
- Backend có thể truy cập trace tương ứng không?

Ba bước này có thể thất bại độc lập. Đừng thay đổi sampling hoặc thêm Context thủ công trước khi xác định chính xác giai đoạn bị lỗi.

## 15. Bảo vệ dữ liệu và cardinality

Exemplar có thể giữ trace ID, span ID và một số filtered attributes. Các trường này hỗ trợ điều tra nhưng cũng cần được quản lý theo chính sách dữ liệu.

Các nguyên tắc:

- Không ghi token, mật khẩu, session cookie hoặc dữ liệu thanh toán vào metric attributes.
- Không dùng request ID, user ID hoặc order ID làm metric dimensions.
- Không dùng exemplar như nơi lưu payload hoặc thông tin cá nhân.
- Kiểm soát baggage và attributes của span trước khi export.
- Giới hạn số lượng exemplar qua filter và reservoir phù hợp.
- Đánh giá ai có quyền truy cập metric và trace backend, vì exemplar có thể mở ra dữ liệu trace chi tiết.
- Áp dụng retention và access control đồng bộ giữa metric và trace nếu cần khả năng điều tra.

Trace ID và span ID là định danh kỹ thuật, nhưng khi liên kết với trace có thể dẫn đến thông tin request chi tiết. Hãy kiểm soát quyền truy cập backend và không công khai đường dẫn trace có chứa định danh nội bộ.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Ghi metric sau khi Scope đã đóng | Exemplar có thể thiếu hoặc dùng sai Context | Ghi measurement trong phạm vi Context mong muốn |
| Dùng Context toàn cục cho mọi request | Exemplar có thể trỏ nhầm trace | Capture Context riêng theo thao tác |
| Cho rằng mỗi measurement đều có exemplar | Test và dashboard kỳ vọng sai | Hiểu filter và reservoir là cơ chế chọn mẫu |
| Cho rằng sampled flag bảo đảm trace đã lưu | Link exemplar có thể trỏ đến trace không tồn tại | Kiểm tra trace exporter và backend |
| Dùng exemplar để thay thế tracing | Mất span chi tiết và quan hệ dependency | Dùng exemplar làm điểm vào trace |
| Gắn trace ID vào metric attribute thủ công | Tạo cardinality rất cao | Dùng exemplar và Context propagation |
| Dùng request Context cũ trong callback async | Link sai hoặc rò context | Capture và kích hoạt Context đúng vòng đời |
| Gắn Context tùy tiện vào ObservableGauge | Gán quan hệ nhân quả không đúng | Để callback đo trạng thái hiện tại |
| Bật filter always_on mà không đánh giá chi phí | Tăng exemplar và dữ liệu liên kết ngoài dự kiến | Chọn filter theo mục tiêu và chính sách |

## 17. Nguyên tắc áp dụng trong Java/Spring Boot

Exemplar hữu ích khi metric được ghi tại một thao tác cụ thể và có Context trace hợp lệ. Với request duration, database call hoặc lời gọi dependency, hãy ghi Histogram/Counter trong lúc span tương ứng đang được kích hoạt hoặc truyền Context tường minh vào API measurement. SDK có thể chọn exemplar từ những measurement đủ điều kiện theo filter và reservoir.

Hãy phân biệt sampled flag với việc span đã được export. Trace-based exemplar filter thường ưu tiên context có sampled flag, nhưng reservoir vẫn có thể không giữ phép đo. Exemplar cũng không đảm bảo backend có trace tương ứng; metric và trace pipeline cần được kiểm tra riêng.

Với Spring Boot, ưu tiên Context do Java agent hoặc instrumentation quản lý. Khi chuyển sang executor, capture Context và tạo span con cho công việc bất đồng bộ. Không dùng Context cũ hoặc toàn cục để tạo liên kết giả. Với ObservableGauge, callback thường đo trạng thái hệ thống thay vì một request cụ thể, nên không gắn Context request tùy tiện.

## Tài liệu tham khảo

- [OpenTelemetry Metrics API — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/api/#exemplars)
- [OpenTelemetry Metrics SDK — Exemplar](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#exemplar)
- [OpenTelemetry Java — Metrics API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Protocol — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)

## Kết luận

Exemplar là mẫu measurement được giữ kèm datapoint metric để liên kết dữ liệu tổng hợp với một trace cụ thể. Context tại thời điểm ghi measurement quyết định SpanContext nào có thể được gắn vào exemplar. Exemplar filter xác định measurement đủ điều kiện, còn reservoir giới hạn mẫu được giữ. Với Java/Spring Boot, hãy ghi metric trong Context đúng, truyền Context tường minh khi cần, quản lý propagation qua executor và kiểm tra riêng metric pipeline cùng trace pipeline. Exemplar giúp mở đường điều tra từ metric sang trace nhưng không thay thế tracing, sampling hay cơ chế export.
