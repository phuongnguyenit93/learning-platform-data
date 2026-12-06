# Exemplar nối điểm số đo với trace đại diện

Exemplar là một mẫu đo được giữ kèm một datapoint của metric để liên kết điểm số đo đó với trace đã tạo ra nó. Thay vì thêm `trace_id` và `span_id` vào mọi metric series, SDK có thể chọn một số measurement đại diện và lưu trace/span context ngay trong exemplar. Khi mở metric trên dashboard, người vận hành có thể đi từ bucket latency hoặc điểm đo bất thường đến trace tương ứng để xem request, span và lỗi cụ thể.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot tạo traces và metrics có ngữ cảnh thống nhất, sau đó gửi qua OTLP đến Collector và backend. Bài này giải thích exemplar data model, reservoir và filter; cách ghi histogram khi span đang current trong Java; đường đi qua SDK, Collector và metrics backend; cách cấu hình liên kết dashboard; cùng các giới hạn do sampling, cardinality, privacy và khả năng hỗ trợ của exporter.

## 1. Exemplar giải quyết vấn đề gì?

Metric cho biết xu hướng tổng thể: latency tăng, số lỗi tăng hoặc throughput giảm. Trace cho biết chi tiết một request: service nào tham gia, span nào chậm và lỗi xuất hiện ở đâu. Exemplar tạo cầu nối giữa hai góc nhìn này.

Ví dụ, histogram `checkout.operation.duration` có bucket 0.5–1 giây tăng đột biến. Metric cho thấy có nhiều operation chậm nhưng không nói request cụ thể nào tạo ra một measurement trong bucket đó. Exemplar có thể giữ một measurement đại diện cùng `trace_id` và `span_id`. Dashboard dùng trace ID để mở trace backend, nơi người vận hành thấy toàn bộ luồng xử lý của request đó.

```mermaid
flowchart TD
    A[Request enters Spring Boot] --> B[Current trace/span context]
    B --> C[Record histogram measurement]
    C --> D[SDK exemplar filter and reservoir]
    D --> E[Metric datapoint + exemplar]
    B --> F[Trace exporter]
    E --> G[Metrics exporter]
    F --> H[Trace backend]
    G --> I[Metrics backend]
    I --> J[Dashboard shows exemplar]
    J --> H
```

Exemplar không thay thế trace hoặc metric. Nó giữ một liên kết tham chiếu từ một datapoint đến một mẫu trace, giúp điều tra chi tiết mà không biến trace ID thành dimension của mọi time series.

## 2. Exemplar chứa những thông tin nào?

Ở mức khái niệm, exemplar có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `time_unix_nano` | Thời điểm measurement được ghi |
| `as_double` hoặc `as_int` | Giá trị measurement được chọn |
| `trace_id` | Trace ID liên kết với measurement, nếu có |
| `span_id` | Span ID liên kết với measurement, nếu có |
| `filtered_attributes` | Một số attributes của measurement được giữ trong exemplar theo filter/reservoir |

Exemplar được gắn vào datapoint của các metric aggregation có hỗ trợ, chẳng hạn histogram hoặc number datapoint. SDK không cần lưu mọi lần gọi `record()`; reservoir chọn một số measurement đại diện theo cấu hình/implementation. Vì vậy một datapoint có thể có ít exemplar hơn nhiều so với tổng số request đã đo.

Exemplar thường có giá trị nhất với histogram latency hoặc distribution, nơi người vận hành muốn chọn một request đại diện trong bucket có vấn đề. Hỗ trợ exemplar cho metric type, exporter, protocol và backend cần được kiểm tra theo phiên bản cụ thể.

## 3. Vì sao không thêm trace_id thành metric attribute?

Nếu mỗi request thêm `trace_id` hoặc `span_id` vào metric attributes, gần như mỗi request sẽ tạo một tổ hợp label mới. Điều đó làm cardinality tăng rất nhanh, khiến backend phải tạo hàng triệu time series và làm giảm hiệu quả aggregation.

So sánh:

| Cách liên kết | Tác động |
|---|---|
| `trace_id` là metric attribute/label | Tạo dimension có cardinality rất cao, khó tổng hợp và tốn tài nguyên |
| `trace_id` nằm trong exemplar | Chỉ một số measurement đại diện mang trace context; metric series vẫn dùng dimensions ổn định |

Metric attributes nên mô tả nhóm operation có cardinality kiểm soát, ví dụ HTTP method, route template, status class hoặc operation type. Trace ID và span ID nên nằm trong exemplar context thay vì label của series.

## 4. Reservoir và exemplar filter

SDK cần quyết định measurement nào sẽ trở thành exemplar. Hai khái niệm quan trọng là reservoir và filter:

- **Reservoir** quyết định cách chọn và giữ measurement đại diện trong một aggregation/window hoặc bucket.
- **Exemplar filter** quyết định measurement nào đủ điều kiện để được xem xét lưu thành exemplar.

Reservoir không lưu mọi request. Một histogram có thể nhận hàng nghìn measurements nhưng chỉ giữ một số exemplar giới hạn. Cách chọn cụ thể phụ thuộc SDK, aggregation và cấu hình reservoir; không nên giả định mọi phiên bản đều dùng cùng một thuật toán hoặc cùng số lượng exemplar.

### 4.1. Các filter thường gặp

OpenTelemetry SDK định nghĩa các chế độ filter phổ biến:

| Filter | Hành vi tổng quát | Khi phù hợp |
|---|---|---|
| `trace_based` | Chỉ chọn measurement có current span context hợp lệ và được sampled | Muốn exemplar dẫn đến trace có khả năng được export |
| `always_on` | Cho phép chọn exemplar mà không yêu cầu sampled trace context | Cần exemplar measurement ngay cả khi không có trace context; liên kết trace có thể không tồn tại |
| `always_off` | Không ghi exemplar | Tắt exemplar để giảm overhead hoặc khi backend không hỗ trợ |

Trong Java SDK/autoconfigure, filter thường có thể được cấu hình bằng thuộc tính tương tự:

```properties
otel.metrics.exemplar.filter=trace_based
```

Tên property, giá trị mặc định và khả năng cấu hình phụ thuộc Java SDK/agent version. Kiểm tra tài liệu đúng phiên bản trước khi đưa vào deployment. `trace_based` thường là lựa chọn phù hợp khi mục tiêu chính là nhảy từ metric sang trace.

### 4.2. Điều kiện để trace_based tạo liên kết hữu ích

Để exemplar chứa trace context có ích:

1. Measurement phải được ghi khi span tương ứng đang là current span hoặc context được truyền tường minh.
2. Span context phải hợp lệ và được đánh dấu sampled theo filter.
3. SDK phải hỗ trợ exemplar cho instrument/aggregation đang dùng.
4. Metric exporter phải truyền exemplar qua định dạng đang dùng.
5. Collector và các processor/exporter trung gian phải giữ exemplar.
6. Metrics backend phải lưu exemplar và trace backend phải có trace tương ứng.

Nếu thiếu một mắt xích, metric vẫn có thể xuất hiện bình thường nhưng thao tác mở exemplar có thể không có trace để hiển thị.

## 5. Ghi measurement khi span đang current trong Java

OpenTelemetry Java API có thể tự lấy `Context.current()` khi ghi measurement. Để rõ ràng và tránh phụ thuộc vào ThreadLocal trong ví dụ, có thể truyền Context tường minh nếu overload của instrument trong phiên bản API đang dùng hỗ trợ.

Ví dụ tạo histogram cho thời lượng một operation trong thư viện/ứng dụng Spring Boot:

```java
public final class CheckoutMetrics {
    private final Tracer tracer;
    private final DoubleHistogram duration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout.instrumentation",
            "1.0.0"
        );

        Meter meter = openTelemetry.getMeter(
            "com.example.checkout.instrumentation",
            "1.0.0"
        );

        this.duration = meter.histogramBuilder("checkout.operation.duration")
            .setDescription("Thời lượng xử lý operation checkout")
            .setUnit("s")
            .build();
    }

    public CheckoutResult process(CheckoutRequest request) {
        Span span = tracer.spanBuilder("checkout.process")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        long startedAt = System.nanoTime();

        try (Scope scope = span.makeCurrent()) {
            try {
                return performCheckout(request);
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR, "Checkout failed");
                throw error;
            } finally {
                double elapsedSeconds =
                    (System.nanoTime() - startedAt) / 1_000_000_000.0;

                Attributes attributes = Attributes.of(
                    AttributeKey.stringKey("checkout.operation"), "process"
                );

                duration.record(elapsedSeconds, attributes, Context.current());
            }
        } finally {
            span.end();
        }
    }

    private CheckoutResult performCheckout(CheckoutRequest request) {
        // Logic nghiệp vụ của checkout.
        return new CheckoutResult();
    }
}
```

Trong ví dụ:

- Span `checkout.process` được tạo và đặt thành current bằng `makeCurrent()`.
- Histogram ghi duration khi Scope còn mở.
- `Context.current()` chứa span context tại thời điểm record, nên SDK có thể chọn measurement làm exemplar theo filter.
- Span được kết thúc sau khi metric measurement đã được ghi.
- Attribute `checkout.operation=process` có tập giá trị nhỏ, không chứa request ID hoặc trace ID.

Nếu dùng overload `record(value, attributes, context)` không có trong phiên bản API của dự án, hãy ghi measurement khi Scope còn mở qua overload `record(value, attributes)`. Khi đó SDK đọc current context theo cơ chế của implementation.

### 5.1. Không ghi measurement sau khi đã đóng Scope

Ví dụ dễ làm mất liên kết:

```java
Span span = tracer.spanBuilder("checkout.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    performCheckout(request);
} finally {
    span.end();
}

duration.record(elapsedSeconds);
```

Ở thời điểm `duration.record()`, span không còn là current span. Với `trace_based` filter, SDK có thể không tìm thấy sampled span context để gắn vào exemplar. Hãy record measurement bên trong Scope hoặc truyền Context đã capture một cách tường minh.

## 6. Context qua asynchronous boundaries

Trong Java, current Context thường được lưu và khôi phục theo execution thread. Nếu operation chuyển sang executor, `CompletableFuture`, `@Async` hoặc Reactor scheduler, Context có thể không tự truyền qua mọi boundary.

Với executor, có thể capture và wrap task:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    long startedAt = System.nanoTime();
    worker.process();
    duration.record(
        (System.nanoTime() - startedAt) / 1_000_000_000.0,
        Attributes.empty(),
        Context.current()
    );
}));
```

Nếu không truyền Context, span và exemplar có thể bị tách khỏi request ban đầu. Với Reactor, dùng integration tương thích với Reactor Context thay vì giả định ThreadLocal luôn được giữ khi scheduler đổi thread. Tránh capture một Context request rồi lưu trong singleton field để dùng lại cho request khác.

## 7. Histogram là điểm bắt đầu phù hợp cho latency exemplars

Histogram tổng hợp phân phối measurements vào các buckets. Khi một bucket có latency bất thường, exemplar giúp chọn một request đại diện trong vùng đó.

Ví dụ metric:

```text
checkout.operation.duration
  unit: s
  attributes:
    checkout.operation = process
```

Một datapoint histogram có thể chứa count, sum, bucket counts và một số exemplar. Exemplar giữ giá trị duration và trace/span context của một measurement đã được chọn.

Các trường hợp hữu ích:

- Latency p95/p99 tăng: mở exemplar trong bucket latency cao.
- Error rate tăng: chọn exemplar có trace context gần thời điểm lỗi nếu instrument/aggregation ghi được measurement tương ứng.
- Một route cụ thể chậm: lọc metric theo route template, sau đó mở exemplar.
- Một service version có regression: lọc theo `service.version`, sau đó xem trace đại diện.

Không phải mọi metric backend đều hiển thị exemplar giống nhau. Hãy kiểm tra metric type, aggregation, exporter format và UI backend.

## 8. Đường đi của exemplar qua SDK, Collector và backend

Để exemplar có thể mở trace, dữ liệu phải được bảo toàn qua cả đường metrics và đường traces.

```mermaid
flowchart TD
    A[Java request span] --> B[Histogram record with current Context]
    B --> C[SDK exemplar filter/reservoir]
    C --> D[OTLP metrics datapoint + exemplar]
    A --> E[OTLP trace export]
    D --> F[Collector metrics pipeline]
    E --> G[Collector traces pipeline]
    F --> H[Metrics exporter]
    G --> I[Trace exporter]
    H --> J[Metrics backend stores exemplar]
    I --> K[Trace backend stores trace]
    J --> L[Dashboard exemplar link]
    L --> K
```

Metrics và traces có thể đi qua hai pipeline độc lập trong Collector. Cả hai cần export thành công đến backend tương ứng. Collector không thể tạo lại trace context nếu SDK không ghi exemplar; cũng không thể khôi phục trace đã bị drop trước khi đến Collector.

### 8.1. Ví dụ Collector nhận và export hai signals

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  otlp/traces-backend:
    endpoint: traces-backend:4317
  otlp/metrics-backend:
    endpoint: metrics-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/metrics-backend]
```

Đây là sơ đồ cấu hình tối giản để minh họa hai đường export. Trong production cần cấu hình TLS/authentication, retry/queue và xác nhận OTLP exporter/backend hỗ trợ exemplar. Nếu processor transform hoặc chuyển đổi signal được thêm vào, kiểm tra nó có giữ exemplar hay không bằng dữ liệu thực tế.

## 9. Prometheus/OpenMetrics và exemplar

Trong hệ sinh thái Prometheus, exemplar có thể được biểu diễn qua định dạng OpenMetrics cùng sample của metric. Exemplar thường mang trace ID dưới dạng filtered attribute để hệ thống metrics có thể tạo liên kết đến trace backend.

Ví dụ minh họa về mặt khái niệm:

```text
http_server_request_duration_seconds_bucket{le="1.0",route="/orders/{id}"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.82
```

Định dạng và khả năng ingest exemplar phụ thuộc Prometheus/OpenMetrics exporter, scrape configuration và backend version. Không phải mọi endpoint Prometheus exposition đều phát exemplar; không phải mọi scraper đều giữ exemplar. Sau khi cấu hình, kiểm tra response thực tế và xác nhận metrics backend lưu exemplar.

Nếu Java SDK export OTLP đến Collector, nên ưu tiên đường OTLP end-to-end nếu backend hỗ trợ exemplar qua OTLP. Nếu chuyển qua Prometheus exposition, cần xác nhận conversion không làm mất trace/span context.

## 10. Sampling ảnh hưởng đến exemplar

Trace-based exemplar filter thường chỉ chọn measurement khi current span context được sampled. Điều này tăng khả năng trace ID trong exemplar trỏ đến trace đã được export, nhưng vẫn cần xét toàn bộ sampling architecture.

### 10.1. Head sampling ở SDK

Nếu SDK head sampler loại trace trước khi span được export, span context có thể không được đánh dấu sampled. `trace_based` filter thường không chọn measurement đó làm exemplar. Đây là hành vi hợp lý khi mục tiêu là liên kết đến trace có thể truy vấn.

### 10.2. Tail sampling ở Collector

Nếu SDK export spans để Collector tail sample, SDK có thể xem spans là sampled và tạo exemplar trước khi Collector đưa ra quyết định cuối cùng. Sau đó tail-sampling processor có thể loại trace nhưng metrics exemplar vẫn được export. Kết quả là exemplar trỏ đến trace không tồn tại trong trace backend.

Để giảm orphan exemplars:

- Đồng bộ chính sách trace sampling và exemplar theo mục tiêu vận hành.
- Cân nhắc head sampling nếu cần bảo đảm trace context được giữ nhất quán từ SDK.
- Nếu dùng tail sampling, xác định rằng exemplar có thể trỏ đến trace bị loại và chấp nhận/giảm thiểu qua policy.
- Không giả định Collector tail sampling có thể tự sửa hoặc xóa mọi exemplar tương ứng trong metrics pipeline độc lập.
- Theo dõi tỷ lệ exemplar mở được trace thành công.

Không có cách tổng quát để metrics backend tự biết một trace bị tail sampler loại ở pipeline khác. Đây là vấn đề phối hợp giữa hai signal pipeline.

## 11. Attributes và privacy trong exemplar

Exemplar có thể giữ filtered attributes ngoài trace/span IDs. Chỉ đưa những giá trị hữu ích và an toàn vào measurement attributes.

Nên ưu tiên:

- Operation name có tập giá trị nhỏ.
- HTTP method và route template.
- Status class hoặc loại operation.
- Một số thuộc tính phân loại đã được kiểm soát.

Tránh:

- User ID, email, session ID hoặc tenant ID nhạy cảm.
- Request ID, order ID hoặc URL chứa định danh duy nhất.
- Access token, cookie, authorization header hoặc payload nghiệp vụ.
- Attributes không có giới hạn cardinality.

Exemplar không phải nơi để vượt qua chính sách bảo vệ dữ liệu. Trace/span IDs có thể liên kết đến trace chứa thông tin nhạy cảm; quyền truy cập metrics và trace backend cần được kiểm soát tương ứng.

## 12. Exemplar không phải metric dimension và cũng không phải span event

| Khái niệm | Mục đích | Phạm vi |
|---|---|---|
| Metric attribute | Chia metric thành series có dimensions ổn định | Datapoint/time series |
| Exemplar | Liên kết một measurement đại diện với trace context | Một mẫu measurement trong datapoint |
| Span event | Ghi một sự kiện xảy ra bên trong span | Timeline của một span |
| Span attribute | Mô tả operation/span | Một span |
| Trace link | Liên kết span với một span/trace khác | Quan hệ giữa spans |

Nếu muốn biết mọi lần gọi một function, hãy dùng spans/events hoặc logs theo yêu cầu. Exemplar chỉ là mẫu được chọn và không thay thế event log hay trace đầy đủ.

## 13. Dashboard: từ metric sang trace

Để liên kết hoạt động trong dashboard:

1. Metrics backend phải ingest và lưu exemplar.
2. Exemplar phải có trace ID hợp lệ.
3. Trace backend phải nhận trace tương ứng và giữ nó trong thời gian cần điều tra.
4. Dashboard phải biết datasource trace và cách ánh xạ trace ID từ exemplar.
5. Người dùng cần quyền truy cập cả metrics và trace datasource.

Trong Grafana hoặc UI tương tự, cấu hình exemplar link/trace datasource mapping theo tên field mà backend lưu, thường là `trace_id`. Một số backend dùng tên attribute hoặc format khác; cần kiểm tra exemplar được lưu thực tế trước khi cấu hình link.

Nếu click exemplar không mở trace, kiểm tra theo thứ tự:

- Exemplar có được export từ SDK không?
- Exemplar có còn sau Collector pipeline không?
- Metrics backend có ingest exemplars không?
- Trace ID trong exemplar có đúng định dạng và tồn tại trong trace backend không?
- Trace backend có giữ trace do sampling policy không?
- Dashboard link có ánh xạ đúng field và datasource không?

## 14. Kiểm thử exemplar trong Java

Unit/integration test nên xác minh cả measurement và exemplar context:

1. Tạo SDK metrics provider và metric reader/exporter hỗ trợ inspect exemplar.
2. Tạo một sampled span và đặt nó làm current.
3. Record histogram measurement trong Scope.
4. Collect metrics sau khi aggregation được flush/collect.
5. Kiểm tra datapoint có exemplar với trace ID/span ID mong đợi.
6. Thử recording ngoài Scope hoặc với unsampled span để xác nhận filter behavior.
7. Kiểm tra đường OTLP đến Collector/backend trong integration test riêng.

API kiểm tra exemplar trong test phụ thuộc Java SDK version và reader/exporter được dùng. Tránh chỉ kiểm tra histogram count; count tăng không chứng minh exemplar được tạo hoặc được giữ qua export.

### 14.1. Test cases nên có

| Trường hợp | Kết quả mong đợi với trace_based filter |
|---|---|
| Measurement trong sampled current span | Có thể được chọn làm exemplar theo reservoir |
| Measurement ngoài span context | Không có trace-linked exemplar |
| Measurement trong unsampled span | Không được chọn theo trace-based filter |
| Span context truyền qua executor đúng cách | Có thể tạo exemplar liên kết đến trace gốc |
| Context bị mất khi đổi thread | Exemplar có thể không có trace context |
| Tail sampler loại trace sau khi metric export | Có thể tạo exemplar không tìm thấy trace |

“Có thể được chọn” là điểm quan trọng: reservoir có giới hạn và không bảo đảm mọi measurement đủ điều kiện đều trở thành exemplar.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Histogram có dữ liệu nhưng không có exemplar | Filter tắt, không có current span hoặc instrument/SDK không hỗ trợ | Kiểm tra exemplar filter và Context tại record time |
| Exemplar không có trace ID | Measurement được ghi ngoài span context hoặc filter/format không giữ context | Ghi trong Scope và kiểm tra exporter |
| Trace ID có nhưng click không mở trace | Trace không được export, bị sampling loại hoặc link datasource sai | Kiểm tra trace backend và dashboard mapping |
| Chỉ một phần metrics có exemplar | Reservoir chọn mẫu, không giữ mọi measurement | Kiểm tra reservoir/aggregation; đây có thể là hành vi bình thường |
| Exemplar mất sau Collector | Processor/conversion/exporter không giữ exemplar | Kiểm tra từng pipeline stage và dùng OTLP path hỗ trợ |
| Prometheus scrape không có exemplar | Endpoint không phát OpenMetrics exemplar hoặc scraper không ingest | Kiểm tra exposition format và backend support |
| Exemplar trỏ đến trace bị tail-sampled | SDK đánh dấu sampled trước quyết định tail sampling | Điều chỉnh sampling architecture hoặc chấp nhận orphan links |
| Metric cardinality tăng mạnh | Trace/span IDs bị thêm thành metric attributes | Chuyển IDs sang exemplar context |
| Exemplar có attributes nhạy cảm | Measurement attributes chứa dữ liệu không phù hợp | Giảm attributes và áp dụng redaction/access controls |

## 16. Quy trình triển khai exemplar cho Spring Boot

1. Chọn metric có ý nghĩa điều tra, thường là histogram duration hoặc distribution.
2. Tạo instrument bằng OpenTelemetry API và dùng metric attributes có cardinality thấp.
3. Đảm bảo operation có span current khi ghi measurement.
4. Cấu hình exemplar filter phù hợp, thường là `trace_based` nếu cần trace link.
5. Xác nhận SDK aggregation/reservoir tạo exemplar cho metric type đó.
6. Bật exporter path hỗ trợ exemplar, ưu tiên OTLP nếu toàn bộ backend hỗ trợ.
7. Kiểm tra Collector processors và exporter có giữ exemplar.
8. Xác nhận metrics backend ingest exemplar và trace backend giữ trace tương ứng.
9. Cấu hình dashboard link theo trace ID field thực tế.
10. Kiểm tra sampling alignment, đặc biệt khi dùng tail sampling.
11. Kiểm thử async Context propagation và trace retention.
12. Kiểm soát attributes, privacy và cardinality.

## 17. Những điểm cần ghi nhớ

- Exemplar là mẫu measurement gắn với datapoint để nối metric sang trace đại diện.
- Exemplar có thể chứa measurement value, timestamp, filtered attributes, trace ID và span ID.
- Reservoir chọn một số measurement; exemplar không được tạo cho mọi lần record.
- `trace_based` filter phù hợp khi muốn exemplar liên kết đến sampled span context; `always_on` và `always_off` có mục đích khác.
- Ghi measurement khi span đang current hoặc truyền Context tường minh để exemplar có trace context.
- Không thêm trace ID/span ID vào metric labels vì cardinality sẽ tăng rất cao.
- Histogram latency là điểm bắt đầu hữu ích để điều tra exemplar.
- SDK, Collector, exporter, metrics backend và trace backend đều phải giữ đúng dữ liệu để liên kết hoạt động.
- Tail sampling có thể loại trace sau khi exemplar đã được tạo, dẫn đến liên kết không tìm thấy trace.
- Dashboard cần ánh xạ exemplar trace ID đến đúng trace datasource.
- Exemplar không thay thế spans, span events, logs hoặc trace links.
- Kiểm thử exemplar end-to-end, sampling và Context propagation; kiểm soát dữ liệu nhạy cảm trong attributes.
