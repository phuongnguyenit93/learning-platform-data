# Ảnh hưởng của lấy mẫu trace tới exemplar và số đo suy ra

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sampling tác động thế nào đến traces, direct metrics và exemplar.
- Phân biệt exemplar eligibility với quyết định cuối cùng của exemplar reservoir.
- Mô tả TraceBased, AlwaysOn và AlwaysOff exemplar filters.
- Giải thích vì sao direct metric vẫn được ghi khi trace bị head sampling loại.
- Phân tích số đo calls và duration do Span Metrics connector tạo từ tập span đã sample.
- Phân biệt metrics trước và sau tail sampling trong Collector.
- Nhận biết khi nào có thể dùng sampling threshold trong tracestate để hiệu chỉnh span-derived metrics.
- Cấu hình exemplar cho Java SDK và Span Metrics connector.
- Thiết kế trace-metric correlation mà không tạo cardinality cao hoặc tham chiếu đến trace không tồn tại.

## 1. Sampling thay đổi dữ liệu nào?

Trong ứng dụng Java/Spring Boot, một request có thể tạo span, ghi metrics và phát log. Ba tín hiệu có thể chia sẻ trace context, nhưng chúng có vòng đời và cơ chế lưu trữ riêng.

Sampling quyết định trace hoặc span nào được xử lý và export. Nếu SDK head sampler loại trace, các span của trace đó không được gửi đến Collector. Tuy vậy, code nghiệp vụ vẫn có thể ghi Counter hoặc Histogram qua Metrics API. Measurement vẫn tham gia phép tổng hợp metric; sampling của trace không tự động xóa measurement.

Điều bị ảnh hưởng là khả năng liên kết measurement đó với trace thông qua exemplar. Với exemplar filter mặc định TraceBased, measurement chỉ đủ điều kiện trở thành exemplar khi được ghi trong context của sampled span. Nếu trace không được sample, measurement vẫn được ghi nhưng thường không tạo exemplar theo bộ lọc mặc định.

Metrics suy ra từ span có đặc điểm khác: Span Metrics connector chỉ tổng hợp các span mà nó nhận. Nếu head sampling đã loại 90% trace trước khi export, connector chỉ thấy phần còn lại và số đo calls/duration phản ánh tập span được gửi đến.

~~~text
Java / Spring Boot
       |
       +---- tạo span -----------------------------+
       |                                            |
       |                                      Head sampler
       |                                            |
       |                                  +---------+---------+
       |                                  |                   |
       |                                DROP                SAMPLE
       |                                  |                   |
       |                           Không export span     Export span
       |                                                      |
       +---- ghi Counter / Histogram                           v
       |                                                 Collector
       |                                                      |
       |                                                Span Metrics
       |                                                 connector
       |                                                      |
       +----------------------------------------------> Metrics backend
~~~

Sơ đồ cho thấy hai đường dữ liệu không đồng nhất. Direct metrics có thể tiếp tục được ghi dù span bị loại; span-derived metrics chỉ được tạo từ span đi đến connector.

## 2. Phân biệt ba khái niệm

Khi nói về exemplar và sampling, cần tách ba bước:

1. **Measurement:** ứng dụng ghi một giá trị vào Counter, Histogram hoặc instrument khác.
2. **Exemplar filter:** SDK quyết định measurement có đủ điều kiện để được xem xét làm exemplar hay không.
3. **Exemplar reservoir:** SDK chọn và lưu một số exemplar từ những measurement đủ điều kiện.

Vì vậy, measurement được ghi không có nghĩa chắc chắn sẽ có exemplar. Measurement có thể bị loại khỏi exemplar filter, hoặc đủ điều kiện nhưng không được reservoir chọn.

Exemplar chứa ngữ cảnh cụ thể cho một metric aggregate, thường gồm giá trị measurement, thời điểm ghi, các attributes cần thiết và trace/span ID khi measurement được ghi trong context của span hợp lệ. Backend có thể dùng trace/span ID để mở trace tương ứng.

Exemplar không phải một metric riêng và cũng không thay thế trace. Nó là mẫu tham chiếu từ một điểm metric đến một thao tác cụ thể.

## 3. Ba exemplar filters của OpenTelemetry

OpenTelemetry SDK định nghĩa ba bộ lọc phổ biến:

| Filter | Measurement đủ điều kiện | Hành vi |
|---|---|---|
| TraceBased | Được ghi trong context của sampled span | Mặc định được khuyến nghị cho trace-metric correlation |
| AlwaysOn | Mọi measurement | Có thể lấy exemplar ngay cả khi trace không được sample |
| AlwaysOff | Không measurement nào | Tắt exemplar sampling |

### 3.1. TraceBased

TraceBased chỉ cho phép measurement được ghi trong context của sampled parent span đi tiếp đến exemplar reservoir. Đây là lựa chọn mặc định được khuyến nghị trong Metrics SDK specification.

Lợi ích:

- Exemplar thường tham chiếu đến trace đã được SDK chọn để export.
- Người vận hành có thể chuyển từ metric sang trace có khả năng tra cứu.
- Số exemplar không tăng chỉ vì measurement được ghi trong một trace không được sample.

Giới hạn:

- Không phải mọi measurement trong sampled span đều trở thành exemplar.
- Reservoir có thể chỉ giữ một số measurement theo từng time series hoặc bucket.
- Nếu Context không được truyền đúng đến nơi ghi metric, exemplar có thể không có trace context.
- Nếu trace bị loại ở một bước downstream như tail sampling, exemplar vẫn có thể tham chiếu đến trace không có trong backend.

### 3.2. AlwaysOn

AlwaysOn làm cho mọi measurement đủ điều kiện được xem xét, bất kể trace context có sampled flag hay không. Reservoir vẫn có quyền chỉ chọn một tập con.

Filter này có thể hữu ích khi muốn giữ exemplar cho measurement ngoài một sampled span. Tuy nhiên, nếu measurement có context của một trace chưa được export, exemplar có thể mang trace ID nhưng không tìm thấy trace ở backend.

AlwaysOn không thay đổi quyết định trace sampler, không bật recording cho span bị drop và không buộc exporter gửi trace. Nó chỉ thay đổi điều kiện xét exemplar.

### 3.3. AlwaysOff

AlwaysOff không cho measurement nào trở thành exemplar. Dùng khi hệ thống không cần trace-metric links hoặc muốn tắt chi phí exemplar sampling.

Việc tắt exemplar không làm tắt metrics hoặc traces. Các measurement vẫn được tổng hợp và export theo cấu hình metric reader/exporter; trace vẫn được xử lý theo trace sampler.

## 4. Cấu hình exemplar filter trong Java

Java SDK hỗ trợ cấu hình exemplar filter bằng system property:

~~~bash
-Dotel.metrics.exemplar.filter=TRACE_BASED
~~~

Hoặc environment variable:

~~~bash
OTEL_METRICS_EXEMPLAR_FILTER=trace_based
~~~

Các giá trị tương ứng:

~~~bash
# Chỉ measurement trong sampled span được xét làm exemplar
OTEL_METRICS_EXEMPLAR_FILTER=trace_based

# Mọi measurement đều đủ điều kiện
OTEL_METRICS_EXEMPLAR_FILTER=always_on

# Không tạo exemplar
OTEL_METRICS_EXEMPLAR_FILTER=always_off
~~~

Giá trị mặc định của Java SDK hiện hành là TRACE_BASED. Hãy kiểm tra tài liệu của phiên bản Java agent/SDK đang chạy vì cách cấu hình có thể khác giữa system property, environment variable và cấu hình lập trình.

## 5. Direct metrics không phụ thuộc trace sampling

Giả sử một endpoint ghi:

- Counter orders.created khi đơn hàng được commit thành công.
- Histogram orders.processing.duration để đo thời gian xử lý nghiệp vụ.
- Một span checkout để theo dõi request và các dependency.

Khi head sampler quyết định DROP cho trace, SDK không export span đó. Nhưng nếu code vẫn chạy đến điểm ghi measurement, Counter và Histogram vẫn được cập nhật. Metrics SDK có reader/exporter riêng và không tự dùng trace sampling để bỏ measurement.

Ví dụ Java:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Counter;
import io.opentelemetry.api.metrics.Histogram;

public final class CheckoutMetrics {
    private final Counter completed;
    private final Histogram duration;

    public CheckoutMetrics(
            io.opentelemetry.api.metrics.Meter meter) {
        completed = meter.counterBuilder("checkout.completed")
            .setUnit("{checkout}")
            .setDescription("Completed checkout operations")
            .build();

        duration = meter.histogramBuilder("checkout.duration")
            .setUnit("s")
            .setDescription("Checkout processing duration")
            .build();
    }

    public void recordCompleted(double seconds) {
        Attributes attributes =
            Attributes.of(
                io.opentelemetry.api.common.AttributeKey
                    .stringKey("checkout.result"),
                "success");

        completed.add(1, attributes);
        duration.record(seconds, attributes);
    }
}
~~~

Gọi phương thức này khi Context của request vẫn đang active, thường do framework instrumentation hoặc code tạo span quản lý. Không cần tạo span mới chỉ để có exemplar. Nếu gọi sau khi span đã kết thúc hoặc từ một tác vụ bất đồng bộ không mang Context, measurement vẫn được ghi nhưng exemplar có thể không có trace/span ID.

Nếu current span có sampled flag, measurement đủ điều kiện theo TraceBased. Nếu current span không được sample, measurement vẫn được ghi nhưng không đủ điều kiện theo filter mặc định.

Lưu ý:

- Measurement phải được ghi ở đúng điểm nghiệp vụ. Ví dụ Counter chỉ tăng sau khi checkout được xác nhận thành công.
- Context cần được truyền qua executor, CompletableFuture hoặc thread boundary nếu measurement được ghi trong tác vụ bất đồng bộ.
- Nếu measurement được ghi sau khi span đã kết thúc hoặc trong callback không có request Context, exemplar có thể không có trace/span ID.
- Exemplar reservoir có thể chọn một số measurement thay vì lưu mọi lần ghi.

## 6. Exemplar không làm tăng metric cardinality như trace ID label

Không thêm trace_id hoặc span_id vào attributes của mọi metric datapoint chỉ để tạo liên kết. Mỗi trace có ID riêng, nên dùng chúng làm metric dimension sẽ tạo số lượng time series rất lớn.

Exemplar giải quyết việc này bằng cách giữ trace context trong một số measurement mẫu, ngoài bộ attributes xác định time series.

Ví dụ:

| Cách liên kết | Tác động |
|---|---|
| metric label có trace_id | Cardinality tăng theo từng trace, chi phí rất cao |
| exemplar giữ trace_id/span_id | Giữ một số liên kết mẫu mà không tạo time series mới cho từng trace |

Exemplar có thể giữ attributes bị loại khỏi metric point do aggregation hoặc View. Vì vậy, khi kết hợp exemplar attributes với metric point attributes, backend có thể giữ thêm ngữ cảnh của measurement ban đầu mà không biến tất cả trường đó thành dimensions.

## 7. Metrics suy ra từ span chịu ảnh hưởng của head sampling

Span Metrics connector nhận spans từ traces pipeline và tổng hợp chúng thành các metrics, thường gồm calls và duration histogram.

Giả sử ứng dụng xử lý 10.000 request:

- Head sampler giữ 10% trace.
- 1.000 trace được export đến Collector.
- Span Metrics connector nhận các span của 1.000 trace này.

Nếu không có cơ chế hiệu chỉnh sampling, calls và duration histogram do connector tạo sẽ dựa trên 1.000 trace đã nhận, không phải toàn bộ 10.000 request.

Ví dụ số liệu:

| Chỉ số | Toàn bộ lưu lượng | Span connector nhận nếu sample 10% |
|---|---:|---:|
| Request | 10.000 | Khoảng 1.000 |
| Span server | 10.000 | Khoảng 1.000 |
| Calls metric | 10.000 nếu đo đủ | Khoảng 1.000 nếu đếm span nhận được |

Đây là ví dụ minh họa cho sampling ngẫu nhiên đều. Số lượng thực tế có thể dao động quanh kỳ vọng.

### 7.1. Duration histogram cũng bị ảnh hưởng

Duration histogram do connector tạo được tính từ thời lượng của các span nhận được. Nếu sample đại diện ngẫu nhiên và không thiên lệch, phân bố quan sát có thể xấp xỉ phân bố toàn bộ lưu lượng khi số mẫu đủ lớn.

Tuy nhiên:

- Mẫu nhỏ làm percentile và bucket counts dao động nhiều.
- Nếu sampler chọn theo điều kiện, mẫu có thể thiên lệch.
- Nếu tail sampler ưu tiên trace lỗi hoặc chậm, histogram của tập trace được giữ không đại diện cho latency của toàn bộ request.
- Nếu filter loại một nhóm span trước connector, histogram không còn bao gồm nhóm đó.

Không coi histogram từ trace đã sample là số đo chính xác của toàn bộ lưu lượng nếu chưa xác định sampling policy và cách hiệu chỉnh.

## 8. Không nhân ngược sampling rate một cách tùy tiện

Một cách ước lượng đơn giản là chia số đo quan sát cho xác suất được sample. Ví dụ, nếu giữ 10% request, có thể nghĩ rằng 1.000 calls quan sát tương ứng 10.000 calls ban đầu.

Phép ước lượng này chỉ hợp lý khi biết xác suất lấy mẫu, sampling có tính đại diện và dữ liệu được xử lý theo một phương pháp thống kê phù hợp. Nó không tự động đúng với mọi sampler.

Không tự nhân calls hoặc histogram counts với 10 trong các trường hợp:

- Tail sampling giữ trace lỗi và latency cao nhiều hơn trace bình thường.
- Nhiều service dùng các tỷ lệ sampling khác nhau nhưng không có sampling metadata.
- Sampling policy thay đổi theo thời gian hoặc theo thuộc tính.
- Span của một trace bị phân tán hoặc mất ở một phần pipeline.
- Backend đã nhận một phần dữ liệu hoặc connector đang tổng hợp một tập không đầy đủ.

Với tail sampling có điều kiện, tập trace được giữ thường có chủ đích thiên lệch. Ví dụ giữ 100% trace lỗi và 1% trace thành công thì không thể dùng một hệ số 100 để khôi phục mọi loại request.

## 9. Sampling threshold trong tracestate và span metrics extrapolation

OpenTelemetry có cơ chế truyền thông tin xác suất sampling trong tracestate. Với consistent probability sampling tương thích, threshold được ghi dưới key OpenTelemetry trong W3C tracestate, thường được biểu diễn bằng sub-key ot.th.

Threshold cho biết xác suất sampling tương ứng. Một downstream component tương thích có thể dùng thông tin này để hiệu chỉnh số đo suy ra từ các span đã sample.

Phiên bản mới của Span Metrics connector có tùy chọn enable_metrics_sampling_method. Khi bật, connector thêm thuộc tính sampling.method để cho biết cách xử lý sampling:

- Metric có sampling.method là extrapolated nếu span mang sampling threshold hợp lệ.
- Metric có sampling.method là counted nếu không có threshold hợp lệ để hiệu chỉnh.

Thuộc tính này là dấu hiệu mô tả trên metric; không nên hiểu nó như một công tắc tự biến mọi kiểu sampling thành phép ước lượng hợp lệ. Khả năng extrapolation phụ thuộc vào phiên bản connector, sampler tạo threshold, tracestate còn nguyên vẹn và semantics của policy.

Ví dụ:

~~~yaml
connectors:
  span_metrics:
    metrics_flush_interval: 15s
    enable_metrics_sampling_method: true
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s]
    exemplars:
      enabled: true
      max_per_data_point: 5
~~~

Tùy chọn này không có nghĩa mọi trace sampling đều có thể extrapolate. Cần thỏa mãn các điều kiện:

- SDK hoặc sampler tạo sampling threshold theo cơ chế tương thích.
- Tracestate được propagate từ ứng dụng đến Collector.
- Processor và exporter không làm mất tracestate cần thiết.
- Span Metrics connector ở phiên bản có hỗ trợ sampling metadata.
- Sampling policy phù hợp với phép hiệu chỉnh mà connector thực hiện.

Nếu chỉ dùng một sampler cũ không ghi threshold, connector không có đủ thông tin để suy ra xác suất sampling. Metric sẽ được đánh dấu counted khi tùy chọn này bật.

Đây là tính năng phụ thuộc phiên bản. Hãy kiểm tra tài liệu Span Metrics connector và SDK đang triển khai trước khi dùng số đo extrapolated cho dashboard hoặc SLO.

## 10. Tail sampling và vị trí của Span Metrics connector

Tail sampling quyết định giữ hoặc loại trace sau khi Collector nhận được các span cần thiết. Vị trí connector trong traces pipeline quyết định metrics được tạo từ tập span nào.

### 10.1. Connector nhận spans trước tail sampling

Nếu connector nhận dữ liệu trước quyết định tail sampling, nó có thể tổng hợp tất cả spans đã đến Collector từ SDK. Trace backend có thể chỉ nhận tập trace được tail sampler giữ.

Ưu điểm:

- Span-derived metrics phản ánh tập span đến Collector trước tail sampling.
- Calls và duration ít bị thiên lệch bởi policy giữ lỗi hoặc latency cao của tail sampler.

Rủi ro:

- Exemplar có thể tham chiếu đến trace mà tail sampler loại.
- Người vận hành bấm vào exemplar có thể không tìm thấy trace tương ứng trong backend.

### 10.2. Connector nhận spans sau tail sampling

Nếu tail sampling chạy trước connector, connector chỉ thấy các span của trace được giữ.

Ưu điểm:

- Exemplars do connector tạo có nhiều khả năng trỏ đến trace đã được giữ trong trace backend, nếu hai nhánh export có cùng policy.

Rủi ro:

- Calls và duration chỉ đại diện cho tập trace được giữ.
- Nếu policy ưu tiên trace lỗi hoặc chậm, số đo sẽ thiên lệch theo policy đó.
- Không thể dùng metrics này như request rate hoặc latency tổng thể nếu không có hiệu chỉnh phù hợp.

### 10.3. Sơ đồ hai nhánh

~~~text
OTLP receiver
      |
      +-------------------------------+
      |                               |
      v                               v
Traces branch for metrics       Traces branch for storage
      |                               |
      v                               v
Span Metrics connector          Tail sampling
      |                               |
      v                               v
Metrics pipeline                Trace exporter
      |                               |
      v                               v
Metrics backend                 Trace backend
~~~

Hai nhánh cho phép chọn rõ population dùng để tạo metrics và population được lưu làm trace. Nếu connector tạo exemplar từ nhánh trước tail sampling, cần chấp nhận rằng một số exemplar có thể trỏ đến trace không được lưu. Nếu ưu tiên mọi exemplar đều mở được trace, có thể đặt connector sau tail sampling và ghi rõ metrics phản ánh tập trace được giữ.

Không chỉ đổi thứ tự processor trong cùng một pipeline nếu mục tiêu là chạy connector trước tail sampling. Collector thực hiện processors trước exporters; hãy thiết kế các pipeline/nhánh độc lập hoặc routing phù hợp và kiểm tra luồng fan-out của bản Collector đang dùng.

## 11. Exemplar của Span Metrics connector

Span Metrics connector có cấu hình exemplar riêng. Trong các phiên bản hiện hành:

- Exemplar bị tắt mặc định.
- Khi bật, connector có thể gắn spans làm exemplars cho metrics.
- Exemplar được giữ trong một flush interval.
- max_per_data_point mặc định là 5 exemplar cho mỗi metric datapoint.

Ví dụ:

~~~yaml
connectors:
  span_metrics:
    metrics_flush_interval: 15s
    exemplars:
      enabled: true
      max_per_data_point: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [span_metrics, otlp/traces]
    metrics:
      receivers: [span_metrics]
      exporters: [otlp/metrics]
~~~

Tên component hiện hành là span_metrics. Tên cũ spanmetrics vẫn có thể hoạt động ở một số phiên bản nhưng đã bị deprecated trong tài liệu hiện hành; hãy dùng tên mới khi distribution hỗ trợ. Connector hiện thuộc Collector Contrib và có mức ổn định alpha cho luồng traces sang metrics; hãy xác nhận trạng thái ổn định của phiên bản trước khi dùng làm nền tảng cho SLO quan trọng.

Exemplar từ connector được lấy từ span mà connector nhận. Vì vậy, head sampling tại SDK đã giới hạn tập exemplar ngay từ trước khi Collector thấy dữ liệu. Nếu tail sampling đứng trước connector, chỉ span của trace được giữ mới có thể trở thành exemplar.

## 12. Exemplar có thể không mở được trace

Một exemplar chứa trace ID không đồng nghĩa trace chắc chắn còn tồn tại trong backend. Các tình huống thường gặp:

- Trace bị head sampling loại nhưng exemplar filter được đặt AlwaysOn.
- Trace được SDK export nhưng tail sampler loại trước trace exporter.
- Trace backend có retention ngắn hơn metric backend.
- Trace export thất bại hoặc bị backend từ chối.
- Metrics và traces được gửi đến hai backend khác nhau nhưng liên kết chưa được cấu hình.
- Trace context bị mất trong tác vụ bất đồng bộ, khiến exemplar không có ID phù hợp.

Để giảm liên kết hỏng:

1. Dùng TraceBased filter nếu muốn exemplar chỉ đến từ sampled span ở SDK.
2. Bảo đảm trace context được truyền đến nơi ghi measurement.
3. Kiểm tra tail sampling và vị trí Span Metrics connector.
4. Căn chỉnh retention giữa metrics và traces.
5. Theo dõi lỗi export và dropped spans.
6. Kiểm thử đường dẫn từ exemplar đến trace trong backend thực tế.

TraceBased chỉ kiểm soát sampled flag ở thời điểm SDK ghi measurement. Nó không biết một tail sampler downstream có loại trace sau đó hay không.

## 13. Logs cũng có thể giữ trace context

Log record được ghi trong Context của span có thể mang trace_id và span_id. Việc trace bị sample drop không nhất thiết làm log record bị loại vì logs có pipeline riêng.

Điều này có hai hệ quả:

- Log vẫn có thể được truy vấn dù trace tương ứng không được lưu.
- Trace ID trong log có thể không mở được trace nếu trace bị head hoặc tail sampling loại.

Nếu muốn logs và traces có thể điều tra cùng nhau, hãy xác định rõ policy lưu log và trace. Không nên mặc định mọi log có trace ID đều có trace tương ứng trong backend.

## 14. Ví dụ cấu hình kết hợp head sampling và direct metrics

Ví dụ Java agent:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_METRICS_EXEMPLAR_FILTER=trace_based
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Trong ví dụ:

- Root trace được chọn theo tỷ lệ mục tiêu 10% bởi sampler đã cấu hình.
- Parent-based sampler giữ tính nhất quán với quyết định của parent span.
- Direct metrics vẫn được ghi theo code nghiệp vụ.
- Exemplar filter chỉ cho measurement trong sampled span đủ điều kiện.
- Metrics export theo MetricReader riêng, không đợi trace exporter quyết định giữ trace.

Đây là cấu hình minh họa; kiểm tra protocol endpoint, exporter transport và phiên bản Java agent. Không dùng tỷ lệ 10% như một con số khuyến nghị chung cho production.

## 15. Ví dụ cấu hình Collector cho span-derived metrics

Ví dụ sau nhận traces, tạo span metrics và export hai tín hiệu:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  span_metrics:
    metrics_flush_interval: 15s
    enable_metrics_sampling_method: true
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s]
    exemplars:
      enabled: true
      max_per_data_point: 5

processors:
  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend.example:4317
    tls:
      insecure: false
  otlp/metrics:
    endpoint: metrics-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [span_metrics, otlp/traces]

    metrics:
      receivers: [span_metrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Đây là pipeline cơ bản không có tail sampling. Connector nhận spans mà OTLP receiver nhận được, tổng hợp calls/duration và phát metrics sang metrics pipeline. Nếu SDK head sampling đã loại trace, connector không thể tổng hợp span chưa được gửi.

Nếu thêm tail_sampling vào traces pipeline trước exporters, connector sẽ nhận đầu ra sau tail sampler và metrics phản ánh tập trace được giữ. Nếu cần metrics từ toàn bộ spans đến Collector trước tail sampling, hãy tạo nhánh riêng cho connector như phần trước và xác minh single-writer behavior.

Tên connector, schema, histogram units và tính năng sampling metadata thay đổi theo phiên bản. Kiểm tra bản Collector Contrib đang triển khai; không sao chép cấu hình từ main branch vào production mà chưa validate.

## 16. Cardinality và số lượng exemplar

Sampling trace không tự giải quyết cardinality của metrics. Dimensions của Span Metrics connector vẫn có thể tạo rất nhiều time series nếu chứa ID hoặc URL động.

Ưu tiên:

- service.name và deployment environment.
- HTTP method.
- HTTP route template.
- Span kind.
- Status code hoặc nhóm kết quả có tập giá trị hữu hạn.

Tránh:

- trace_id và span_id làm metric dimensions.
- user_id, order_id, request_id.
- URL đầy đủ có path parameter.
- Exception message động.

Exemplar reservoir cũng có giới hạn số mẫu. Tăng max_per_data_point không làm tăng độ chính xác của mọi metric một cách vô hạn; nó tăng lượng exemplar có thể gửi và lưu. Chọn giới hạn theo khả năng backend và nhu cầu điều tra.

## 17. Cách đọc số đo khi sampling thay đổi

Khi tỷ lệ trace sampling thay đổi, cần biết metric đang thuộc loại nào:

| Nguồn metric | Tác động khi trace sampling thay đổi |
|---|---|
| Direct Counter/Histogram | Measurement vẫn được ghi; số đo không đổi chỉ vì trace sampler |
| Direct metric exemplar với TraceBased | Số measurement đủ điều kiện làm exemplar thường thay đổi theo tỷ lệ trace sampled |
| Span Metrics connector, không extrapolate | Calls và duration phản ánh span connector nhận; head sampling làm giảm population |
| Span Metrics connector, extrapolate hợp lệ | Connector tương thích có thể hiệu chỉnh dựa trên sampling threshold trong tracestate |
| Span Metrics sau tail sampling | Chỉ phản ánh trace được tail sampler giữ; thường thiên lệch theo policy |

Nếu dashboard calls giảm đúng lúc trace sampling được hạ từ 100% xuống 10%, trước tiên kiểm tra metric có được tạo từ spans hay không. Nếu là direct Counter, tìm nguyên nhân ở code, metric exporter hoặc pipeline metrics thay vì quy cho trace sampling.

Nếu duration histogram thay đổi sau khi tail sampling được bật, kiểm tra connector đang nhận span trước hay sau tail sampler. Một histogram từ trace được chọn theo lỗi/latency không thể dùng như latency distribution của toàn bộ request.

## 18. Quy trình chẩn đoán exemplar không xuất hiện

Khi metric có số liệu nhưng không thấy exemplar:

1. Xác nhận metric instrument là synchronous hay asynchronous.
2. Xác nhận measurement được ghi trong Context có span hiện hành.
3. Kiểm tra span context có valid trace ID và span ID.
4. Kiểm tra sampled flag tại thời điểm record nếu dùng TraceBased.
5. Kiểm tra exemplar filter không bị đặt AlwaysOff.
6. Kiểm tra reservoir và giới hạn exemplar.
7. Với Span Metrics connector, xác nhận exemplars.enabled đã bật.
8. Kiểm tra flush interval và thời điểm query.
9. Kiểm tra exporter và backend có giữ exemplar.
10. Xác minh giao diện truy vấn đã bật hiển thị exemplars.

Không kết luận trace sampler đã drop chỉ vì một metric datapoint không có exemplar. Reservoir có thể không chọn measurement đó dù measurement đủ điều kiện.

## 19. Quy trình chẩn đoán metrics suy ra bị thấp hoặc sai

Khi calls hoặc duration từ Span Metrics connector không khớp số request:

1. So sánh số request ở nguồn với số span server được tạo.
2. Kiểm tra head sampler và tỷ lệ export spans từ Java SDK.
3. Kiểm tra Collector filter trước connector.
4. Kiểm tra connector đứng trước hay sau tail sampling.
5. Xác nhận dimensions không chia một thao tác thành nhiều series ngoài ý muốn.
6. Kiểm tra sampling threshold có được giữ trong tracestate không.
7. Nếu bật enable_metrics_sampling_method, phân biệt sampling.method counted và extrapolated.
8. Kiểm tra connector version có hỗ trợ sampling extrapolation không.
9. So sánh metrics với direct Counter hoặc dữ liệu nghiệp vụ độc lập.
10. Kiểm tra exporter, partial success và dropped telemetry.

Nếu direct Counter đúng nhưng span-derived calls thấp, nguyên nhân thường nằm ở sampling, instrumentation hoặc pipeline traces. Nếu cả hai cùng thấp, kiểm tra code nghiệp vụ, metrics exporter và backend.

## 20. Thiết kế correlation theo mục tiêu

| Mục tiêu | Thiết kế phù hợp |
|---|---|
| Request rate và latency đại diện toàn bộ traffic | Direct metrics hoặc span metrics có extrapolation hợp lệ |
| Chuyển từ metric đến trace mẫu | Exemplar với TraceBased và backend hỗ trợ |
| Giữ trace lỗi/latency cao | Tail sampling, đồng thời xác định connector đứng trước hay sau sampler |
| Đếm sự kiện nghiệp vụ | Direct Counter ghi tại điểm nghiệp vụ xác nhận |
| Quan sát dependency call | Span-derived metrics từ spans client/server |
| Giữ log liên kết trace | Ghi log trong Context và thống nhất policy lưu trace |
| Giảm chi phí trace mà không làm sai business count | Sampling traces, giữ direct metrics độc lập |

Một hệ thống có thể dùng direct metrics cho số liệu tổng hợp, exemplar để mở một số trace đại diện và sampling để giới hạn chi phí trace. Cần ghi rõ metric nào là số đếm đầy đủ, metric nào dựa trên trace sample và metric nào đã được extrapolate.

## 21. Kiểm thử sampling và exemplar

Thực hiện kiểm thử theo các trường hợp:

| Trường hợp | Trace | Direct metric | Exemplar theo TraceBased |
|---|---|---|---|
| Sampled span, reservoir chọn measurement | Được export | Được ghi | Có thể xuất hiện |
| Sampled span, reservoir không chọn | Được export | Được ghi | Không xuất hiện |
| Unsampled span | Không export từ SDK | Được ghi | Không đủ điều kiện |
| Không có current span | Không có trace context tương ứng | Được ghi | Không có liên kết trace |
| AlwaysOn với unsampled span | Không export từ SDK | Được ghi | Có thể đủ điều kiện nhưng trace có thể không tra cứu được |
| AlwaysOff | Theo sampler | Được ghi | Không xuất hiện |

Với Span Metrics connector, kiểm thử thêm:

- Head sampling ở SDK với tỷ lệ đã biết.
- Connector trước và sau tail sampling.
- Tracestate có và không có sampling threshold hợp lệ.
- Exemplar bật và tắt.
- Flush interval khác nhau.
- Backend có và không hỗ trợ exemplar.
- Số liệu connector so với direct Counter làm baseline.

Kiểm thử cần xác nhận cả số measurement, số exemplar và khả năng mở trace. Ba kết quả này có thể khác nhau.

## 22. Nguyên tắc vận hành

Trace sampling giảm số span được xử lý và export. Direct metrics vẫn ghi measurement theo code và Metric SDK; exemplar filter mặc định chỉ xét measurement trong context sampled span. Reservoir tiếp tục chọn một tập con, nên không phải mọi measurement đều có exemplar.

Span-derived metrics chỉ phản ánh span mà connector nhận. Head sampling ở SDK làm giảm population đầu vào; tail sampling trong Collector làm thay đổi population tùy vị trí connector. Với sampler tương thích và tracestate có sampling threshold hợp lệ, phiên bản Span Metrics connector hỗ trợ extrapolation có thể hiệu chỉnh một số số đo; không áp dụng giả định này cho mọi sampler hoặc policy.

Khi thiết kế, xác định metric cần đại diện toàn bộ traffic hay chỉ tập trace được giữ; chọn exemplar filter theo mục tiêu correlation; giữ trace context qua bất đồng bộ; tránh trace ID làm metric label; và kiểm tra exemplar thực sự mở được trace sau các policy sampling downstream.

## Tài liệu tham khảo

- [OpenTelemetry Metrics SDK — Exemplars and Exemplar Filters](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Java — SDK Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Concepts — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry Trace State Probability Sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/)

## Kết luận

Trace sampling không tự loại direct metric measurement, nhưng ảnh hưởng đến khả năng tạo exemplar theo TraceBased filter mặc định. Exemplar chỉ được lưu khi measurement đủ điều kiện và reservoir chọn nó; AlwaysOn có thể tạo liên kết đến trace không được export. Metrics suy ra từ span phụ thuộc population mà Span Metrics connector nhận, nên head sampling và vị trí tail sampling có thể làm thay đổi calls và duration. Một số phiên bản connector hỗ trợ extrapolation khi có sampling threshold hợp lệ trong tracestate. Hãy phân biệt rõ metric đầy đủ, metric đếm từ span đã sample và metric extrapolated; kiểm thử cả số đo lẫn khả năng mở trace từ exemplar trước khi đưa vào dashboard hoặc SLO.
