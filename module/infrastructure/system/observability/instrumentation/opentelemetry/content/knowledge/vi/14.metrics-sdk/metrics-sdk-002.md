# View: lựa chọn instrument và cấu hình luồng số đo

Một ứng dụng Java/Spring Boot có thể ghi nhận số đơn hàng được tạo, số request đang xử lý, thời gian gọi dịch vụ thanh toán và độ sâu hàng đợi nền. Mỗi loại số liệu cần một instrument phù hợp. Sau khi instrument ghi measurement, OpenTelemetry SDK tổng hợp dữ liệu thành metric stream để MetricReader thu thập và exporter gửi tới Collector hoặc backend.

`Meter` và instrument xác định ứng dụng đo điều gì. **View** quyết định SDK chọn instrument nào và biểu diễn measurement thành metric stream ra sao: giữ tên nào, dùng aggregation nào, giữ những attribute nào và giới hạn cardinality như thế nào. Nhờ View, có thể điều chỉnh cách xuất số liệu mà không phải thay đổi mọi lời gọi ghi measurement trong mã nghiệp vụ.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, phần này tập trung lựa chọn instrument và cấu hình luồng số đo cho traces, metrics và logs có ngữ cảnh thống nhất. Metrics có pipeline riêng; quyết định sampling của traces không quyết định metric measurement nào được tổng hợp.

## 1. Luồng dữ liệu Metrics trong OpenTelemetry SDK

Một metric thường đi qua các lớp sau:

1. Ứng dụng lấy `Meter` từ `OpenTelemetry` theo instrumentation scope.
2. `Meter` tạo instrument như Counter, UpDownCounter, Histogram hoặc Observable Gauge.
3. Mã ứng dụng ghi measurement kèm attributes.
4. SDK áp dụng View để chọn instrument và cấu hình metric stream.
5. Aggregation tổng hợp các measurement thành data points.
6. MetricReader thu thập dữ liệu theo chu kỳ hoặc theo cơ chế reader đã chọn.
7. Exporter chuyển metric tới Collector hoặc backend.

```mermaid
flowchart LR
    A[Application code] --> B[Meter / Instrument]
    B --> C[Measurements + Attributes]
    C --> D[View selection]
    D --> E[Aggregation]
    E --> F[MetricReader]
    F --> G[Exporter / OTLP]
    G --> H[Collector]
    H --> I[Metrics backend]
```

Resource mô tả dịch vụ phát metric, ví dụ `service.name=orders-api`. Instrumentation scope mô tả thư viện tạo metric, ví dụ `com.example.orders.metrics`. Tên metric, unit, description và data point attributes mô tả phép đo. View cấu hình cách các thành phần này trở thành metric stream trước khi được reader thu thập.

## 2. Chọn đúng loại instrument

Chọn instrument theo ý nghĩa của đại lượng cần đo, không chỉ theo kiểu dữ liệu Java.

| Instrument | Quy tắc measurement | Trường hợp sử dụng | Ví dụ |
|---|---|---|---|
| Counter | Chỉ tăng, không giảm | Đếm sự kiện tích lũy | Số đơn hàng tạo thành công |
| UpDownCounter | Có thể tăng hoặc giảm | Đếm số lượng đang tồn tại | Request đang xử lý, task đang chờ |
| Histogram | Ghi nhiều giá trị để tổng hợp phân bố | Thời lượng, kích thước, số lượng | Thời gian xử lý đơn hàng |
| Observable Gauge | Đọc giá trị hiện tại qua callback khi SDK thu thập | Trạng thái tức thời | Độ sâu queue, số connection đang mở |
| Observable Counter | Đọc một tổng tích lũy tăng dần qua callback | Bộ đếm do thư viện ngoài quản lý | Tổng số byte từ một runtime |
| Observable UpDownCounter | Đọc tổng hiện tại có thể tăng/giảm qua callback | Số lượng hiện tại từ nguồn ngoài | Số worker đang hoạt động |

Một số nguyên tắc quan trọng:

- Dùng Counter cho sự kiện xảy ra, không dùng để biểu diễn giá trị hiện tại.
- Dùng UpDownCounter khi ứng dụng chủ động ghi cả phần tăng và giảm.
- Dùng Histogram khi cần phân tích phân bố thay vì chỉ biết tổng hoặc giá trị cuối.
- Dùng Observable Gauge khi giá trị được đọc từ trạng thái hiện tại tại thời điểm collection.
- Tránh tạo instrument mới theo request hoặc theo từng giá trị attribute; instrument nên được tạo một lần và tái sử dụng.

## 3. Tạo Meter và các instrument đồng bộ

Ví dụ một thư viện metrics của dịch vụ đơn hàng:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final String SCOPE_NAME =
            "com.example.orders.metrics";
    private static final String SCOPE_VERSION = "1.3.0";

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final LongCounter createdOrders;
    private final LongUpDownCounter inFlightRequests;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
                SCOPE_NAME,
                SCOPE_VERSION);

        createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Số đơn hàng được tạo thành công")
                .setUnit("{order}")
                .build();

        inFlightRequests = meter.upDownCounterBuilder(
                        "app.requests.in_flight")
                .setDescription("Số request đang được xử lý")
                .setUnit("{request}")
                .build();

        processingDuration = meter.histogramBuilder(
                        "app.order.processing.duration")
                .setDescription("Thời gian xử lý thao tác tạo đơn hàng")
                .setUnit("s")
                .build();
    }

    public void recordCreated(String channel) {
        createdOrders.add(1, Attributes.of(CHANNEL, channel));
    }

    public void requestStarted() {
        inFlightRequests.add(1);
    }

    public void requestFinished() {
        inFlightRequests.add(-1);
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(
                seconds,
                Attributes.of(CHANNEL, channel));
    }
}
```

Trong ví dụ, Meter thuộc scope `com.example.orders.metrics` phiên bản `1.3.0`. Counter đo tổng số đơn hàng được tạo; UpDownCounter theo dõi số request đang chạy; Histogram ghi thời lượng mỗi lần xử lý. Các instrument được tạo trong constructor và tái sử dụng, còn measurement được ghi tại thời điểm nghiệp vụ diễn ra.

Với UpDownCounter, cần bảo đảm mỗi lần tăng đều có đường giảm tương ứng, kể cả khi xử lý thất bại. Trong service thực tế, gọi `requestStarted()` trước khi bắt đầu và `requestFinished()` trong `finally` để tránh số request đang chạy bị tăng mãi.

```java
orderMetrics.requestStarted();
try {
    orderService.submit(command);
} finally {
    orderMetrics.requestFinished();
}
```

## 4. Histogram cho thời lượng và phân bố

Histogram phù hợp khi cần hiểu phân bố latency, kích thước payload hoặc số lượng phần tử. Mỗi lần xử lý ghi một giá trị:

```java
long startedAt = System.nanoTime();
try {
    orderService.submit(command);
} finally {
    double elapsedSeconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;
    orderMetrics.recordDuration(elapsedSeconds, command.channel());
}
```

Không nên chỉ ghi trung bình nếu mục tiêu là phát hiện đuôi phân bố chậm. Histogram có thể tổng hợp count, sum và buckets; backend có thể dùng các buckets để ước lượng quantile theo khả năng của hệ thống lưu trữ. Với latency, chọn unit giây (`s`) và bucket phù hợp với SLO của dịch vụ.

Ví dụ, API checkout có mục tiêu xử lý phần lớn request dưới một giây có thể cần bucket dày hơn quanh 100 ms đến 1.500 ms. Job nền chạy hàng chục giây cần bucket khác. Không dùng một bộ bucket mặc định cho mọi metric nếu phạm vi giá trị khác nhau đáng kể.

## 5. Observable Gauge cho trạng thái hiện tại

Observable instrument không ghi measurement tại mỗi thay đổi. Thay vào đó, SDK gọi callback khi collection để đọc giá trị hiện tại.

```java
import io.opentelemetry.api.metrics.ObservableLongGauge;
import io.opentelemetry.api.metrics.Meter;
import java.util.concurrent.BlockingQueue;

public final class QueueMetrics implements AutoCloseable {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(Meter meter, BlockingQueue<?> queue) {
        queueDepth = meter.gaugeBuilder("app.worker.queue.depth")
                .ofLongs()
                .setDescription("Số task đang chờ trong worker queue")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(queue.size()));
    }

    @Override
    public void close() {
        queueDepth.close();
    }
}
```

Callback cần ngắn, không chặn và không thực hiện side effect. SDK có thể gọi callback trong chu kỳ collection; không dùng callback để đọc mạng, truy vấn database chậm hoặc thay đổi trạng thái nghiệp vụ. Nếu nguồn dữ liệu có thể không sẵn sàng, hãy xác định cách xử lý lỗi và tránh làm chậm toàn bộ quá trình collection.

Giữ tham chiếu tới observable instrument để có thể đóng callback khi component dừng. Với Spring Boot, quản lý vòng đời bean để callback không tiếp tục truy cập tài nguyên đã đóng.

## 6. Attributes là chiều phân tích của metric

Attributes chia metric thành các chuỗi data point theo chiều phân tích. Ví dụ counter đơn hàng có thể được phân nhóm theo `channel=web|mobile` hoặc `result=success|failure`.

Chỉ thêm attribute khi có câu hỏi vận hành cụ thể cần trả lời. Mỗi tổ hợp attribute có thể tạo một data point riêng, vì vậy số lượng tổ hợp tăng rất nhanh khi thêm nhiều chiều.

| Attribute phù hợp | Attribute nên tránh |
|---|---|
| `app.order.channel=web` | `app.order.id=ORD-...` |
| `app.operation.outcome=success` | `user.email=...` |
| `http.route=/orders/{id}` | `url.full=https://.../orders/unique-id` |
| `error.type=TimeoutException` | `exception.message=<nội dung động>` |
| `app.dependency.name=inventory` | `trace.id=<mỗi request một giá trị>` |

Không dùng user ID, order ID, session ID, trace ID, địa chỉ IP hoặc nội dung exception làm metric dimension. Những giá trị này có cardinality cao, tăng số time series, chi phí lưu trữ và có thể làm lộ dữ liệu nhạy cảm.

Đối với HTTP, dùng route template thay vì URL đầy đủ. Đối với lỗi, ưu tiên loại lỗi hoặc mã lỗi có tập giá trị giới hạn. Với các giá trị có thể do người dùng kiểm soát, hãy chuẩn hóa hoặc ánh xạ về enum trước khi ghi.

## 7. View là gì và giải quyết vấn đề nào?

View là quy tắc trong SDK áp dụng cho một hoặc nhiều instrument dựa trên selector. View có thể:

- Chọn instrument theo tên, loại và metadata scope được hỗ trợ.
- Đổi tên metric stream hoặc description.
- Chọn aggregation, ví dụ explicit bucket histogram hoặc drop.
- Lọc các attribute được giữ trong metric stream.
- Đặt giới hạn cardinality cho stream nếu API/phiên bản SDK hỗ trợ.

View không phải instrument và không ghi measurement. Nó cấu hình cách SDK tạo metric stream từ instrument đã được ứng dụng sử dụng. Nếu không đăng ký View phù hợp, SDK áp dụng default aggregation và default attribute behavior theo instrument type.

Ví dụ, mã ứng dụng có thể ghi Histogram `app.order.processing.duration`, trong khi View cấu hình buckets phù hợp với SLO checkout. Khi yêu cầu đo lường thay đổi, nhóm có thể điều chỉnh View mà không cần sửa mọi chỗ gọi `record()`.

## 8. Chọn instrument bằng InstrumentSelector

`InstrumentSelector` xác định instrument mà View áp dụng. Có thể chọn theo tên và loại instrument. Selector càng cụ thể thì càng dễ tránh áp dụng nhầm aggregation cho metric khác.

Ví dụ đăng ký View cho Histogram thời lượng xử lý đơn hàng:

```java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.List;

InstrumentSelector durationSelector = InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("app.order.processing.duration")
        .build();

View durationView = View.builder()
        .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.01, 0.025, 0.05, 0.1, 0.25,
                        0.5, 1.0, 1.5, 2.5, 5.0)))
        .build();
```

Selector yêu cầu instrument có đúng tên và loại Histogram. View chọn explicit bucket aggregation với các ranh giới theo giây. Một số API/SDK version có thể cung cấp thêm điều kiện selector theo meter name, meter version hoặc scope; hãy dùng các điều kiện đó khi nhiều thư viện có instrument trùng tên.

## 9. Đăng ký View trong SdkMeterProvider

View phải được đăng ký trước khi build `SdkMeterProvider`, vì provider dùng các View này khi tạo metric stream.

```java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.List;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(metricReader)
        .registerView(
                InstrumentSelector.builder()
                        .setType(InstrumentType.HISTOGRAM)
                        .setName("app.order.processing.duration")
                        .build(),
                View.builder()
                        .setDescription(
                                "Phân bố thời gian xử lý đơn hàng theo SLO")
                        .setAggregation(Aggregation.explicitBucketHistogram(
                                List.of(0.01, 0.025, 0.05, 0.1, 0.25,
                                        0.5, 1.0, 1.5, 2.5, 5.0)))
                        .build())
        .build();
```

Ví dụ giả định `resource` và `metricReader` đã được khởi tạo. `registerView()` gắn View với selector trước khi provider được tạo. Instrument trong mã ứng dụng vẫn ghi vào cùng tên và kiểu; SDK xuất metric stream với aggregation đã chọn.

Đặt tên View và selector có chủ đích. Nếu selector quá rộng, một View có thể ảnh hưởng tới nhiều instrument ngoài dự kiến. Nếu nhiều View cùng match một instrument, SDK có thể tạo nhiều stream; điều này hữu ích khi có hai cách tổng hợp khác nhau nhưng cũng có thể làm tăng dữ liệu xuất.

## 10. Aggregation quyết định dữ liệu được tổng hợp ra sao

Aggregation chuyển measurement thành data point. Các dạng phổ biến:

| Aggregation | Dữ liệu tạo ra | Khi phù hợp |
|---|---|---|
| Sum | Tổng measurement | Counter và UpDownCounter |
| Last Value | Giá trị mới nhất trong chu kỳ | Gauge hoặc observable instrument |
| Explicit Bucket Histogram | Count/sum và số lượng trong các bucket định trước | Latency, payload size, queue wait |
| Exponential Histogram | Bucket theo thang mũ, thích ứng nhiều bậc độ lớn | Phân bố có dải giá trị rộng |
| Drop | Không xuất stream của instrument được chọn | Loại metric không cần thiết hoặc trùng lặp |

Không chọn histogram aggregation cho mọi counter chỉ vì muốn có nhiều thông tin. Counter đo tổng tích lũy; histogram đo phân bố các lần ghi. Nếu cần phân bố latency, instrument phải là Histogram từ đầu. View có thể điều chỉnh aggregation của stream nhưng không thể biến các measurement bị ghi sai semantics thành dữ liệu đúng.

## 11. Đổi tên và lọc attribute bằng View

View có thể thay đổi tên metric stream hoặc giới hạn attributes được giữ. Ví dụ, thư viện cũ có thể phát instrument với tên nội bộ dài; View có thể đổi tên stream để phù hợp quy ước của hệ thống. Tuy nhiên, đổi tên cần được quản lý như thay đổi schema vì dashboard, alert và truy vấn hiện tại có thể phụ thuộc tên cũ.

Attribute filter hữu ích khi instrument ghi nhiều chiều nhưng backend chỉ cần một tập con. Ví dụ, metric HTTP có thể cần `http.request.method`, `http.route` và `http.response.status_code`, nhưng không cần mọi attribute được thêm bởi một thư viện nội bộ.

Khi lọc:

1. Giữ các chiều cần cho alert và phân tích.
2. Loại ID duy nhất, URL động hoặc dữ liệu nhạy cảm.
3. Kiểm tra View không vô tình bỏ `service` hoặc dimension quan trọng.
4. So sánh stream trước và sau thay đổi bằng test exporter.
5. Cập nhật dashboard/alert nếu metric name hoặc attribute schema thay đổi.

API cấu hình attribute filter có thể thay đổi theo phiên bản OpenTelemetry Java SDK. Kiểm tra chữ ký `View.builder()` trong dependency version của ứng dụng trước khi sử dụng filter trong mã triển khai.

## 12. Cardinality limit và kiểm soát số time series

Cardinality của metric là số tổ hợp giá trị attribute khác nhau. Ví dụ, một counter có 4 channel và 3 outcome có thể tạo tối đa 12 tổ hợp. Nếu thêm `order.id` với hàng triệu giá trị, số data point có thể tăng lên hàng triệu.

View có thể cung cấp cardinality limit cho metric stream trong các phiên bản SDK hỗ trợ. Khi vượt giới hạn, SDK áp dụng cơ chế overflow theo đặc tả để giới hạn số chuỗi được giữ. Cardinality limit là hàng rào bảo vệ cuối; nó không thay thế việc chọn attribute đúng ngay từ đầu.

Hãy thiết kế theo thứ tự:

- Chọn dimension có tập giá trị nhỏ và có ý nghĩa.
- Chuẩn hóa route, provider, outcome và error type.
- Không đưa định danh duy nhất vào metric attributes.
- Đặt cardinality limit phù hợp với giới hạn backend.
- Theo dõi overflow hoặc số series tăng bất thường.

Không tăng limit chỉ để giữ mọi giá trị nếu nguồn cardinality là ID động. Hãy sửa instrument attributes trước.

## 13. MetricReader, exporter và temporality

`MetricReader` quyết định cách SDK thu thập metric. Với OTLP push, `PeriodicMetricReader` thường thu thập theo chu kỳ và gửi dữ liệu qua metric exporter:

```java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import java.time.Duration;

OtlpGrpcMetricExporter metricExporter =
        OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

PeriodicMetricReader metricReader =
        PeriodicMetricReader.builder(metricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build();
```

Chu kỳ 30 giây là ví dụ. Chu kỳ ngắn giúp dữ liệu cập nhật nhanh hơn nhưng tăng số lần export và tải lên backend. Chu kỳ dài giảm overhead nhưng làm dashboard và alert trễ hơn.

Exporter và reader cũng liên quan tới **aggregation temporality**:

- **Cumulative:** data point thể hiện tổng từ một điểm bắt đầu tới hiện tại hoặc tới lần reset.
- **Delta:** data point thể hiện phần tăng trong một khoảng thời gian.

Backend phải hiểu temporality mà exporter gửi. Cùng một metric nhưng nếu backend xử lý cumulative như delta hoặc ngược lại, tổng số liệu có thể bị cộng sai hoặc xuất hiện khoảng trống. Hãy kiểm tra khả năng temporality của exporter và yêu cầu backend, không giả định mọi exporter đều dùng cùng một lựa chọn.

## 14. Resource, scope và metric stream

Một metric stream được nhận diện bởi các metadata như Resource, instrumentation scope và descriptor của metric. Điều này giúp backend phân biệt cùng một metric name được phát từ nhiều dịch vụ hoặc thư viện khác nhau.

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Resource | `service.name=orders-api`, `deployment.environment.name=production` | Dịch vụ và môi trường phát metric |
| Scope | `com.example.orders.metrics`, version `1.3.0` | Thư viện tạo instrument |
| Metric name | `app.order.processing.duration` | Đại lượng được đo |
| Unit | `s` | Đơn vị của measurement |
| Description | `Thời gian xử lý thao tác tạo đơn hàng` | Giải thích ý nghĩa metric |
| Data point attributes | `app.order.channel=web` | Chiều phân tích của từng data point |

Không dùng View để thay thế Resource. `service.name` và môi trường thuộc Resource; tên thư viện thuộc scope; route/channel/outcome thuộc metric attributes. Giữ các lớp tách biệt giúp truy vấn và dashboard nhất quán.

## 15. Metrics pipeline trong OpenTelemetry Collector

Sau khi exporter gửi OTLP metrics, Collector tiếp nhận bằng receiver và xử lý trong pipeline metrics. Một pipeline có thể dùng `memory_limiter`, `batch` và exporter phù hợp:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là ví dụ pipeline metrics tối thiểu. `tail_sampling` là processor dành cho traces, không áp dụng cho metrics. Nếu cần lọc hoặc transform metric attributes, dùng processor phù hợp với phiên bản Collector và kiểm tra tác động lên tên metric, temporality và dimensions.

Trong môi trường thật, cấu hình TLS/xác thực và endpoint theo hệ thống triển khai. `insecure: true` chỉ minh họa cho mạng thử nghiệm được bảo vệ.

## 16. View và Instrument không sửa dữ liệu đã ghi

View áp dụng khi SDK tạo metric stream từ instrument. Nó không thay đổi ý nghĩa của lời gọi `counter.add()` hoặc `histogram.record()` trong mã nguồn. Nếu một instrument được định nghĩa sai loại, View không thể biến nó thành một phép đo đúng.

Ví dụ:

- Ghi số request thành công bằng Counter là đúng.
- Ghi số request đang chạy bằng Counter tăng mãi là sai; nên dùng UpDownCounter hoặc Observable Gauge tùy cách cập nhật.
- Ghi latency bằng Counter tổng thời gian không thể cung cấp phân bố; nên dùng Histogram.
- Dùng Observable Gauge cho queue depth hợp lý vì cần đọc trạng thái hiện tại tại thời điểm collection.

View có thể thay đổi aggregation của một Histogram hoặc loại bỏ một stream, nhưng không thể tái tạo các giá trị latency riêng lẻ nếu ứng dụng chỉ ghi tổng. Vì vậy, chọn instrument đúng trước, sau đó dùng View để điều chỉnh cách xuất.

## 17. Kiểm thử instrument và View

Trước khi triển khai, kiểm tra metric stream bằng in-memory reader hoặc exporter kiểm thử phù hợp với phiên bản SDK. Một số kịch bản nên có:

1. Gọi Counter nhiều lần và xác nhận tổng count cùng attributes.
2. Tăng rồi giảm UpDownCounter và xác nhận giá trị cuối.
3. Ghi Histogram với các giá trị nằm ở hai phía của bucket boundary và xác nhận count/sum/buckets.
4. Cập nhật queue rồi kích hoạt collection để xác nhận Observable Gauge đọc giá trị hiện tại.
5. Đăng ký View selector theo tên và type, xác nhận chỉ instrument mục tiêu bị ảnh hưởng.
6. Kiểm tra attribute filter và cardinality limit không loại dimension quan trọng ngoài dự kiến.
7. Kiểm tra tên metric, unit, description và temporality trong OTLP output.
8. Xác nhận Resource và instrumentation scope được giữ qua Collector tới backend.

Khi thay đổi View trong một bản phát hành, so sánh output trước/sau và kiểm tra dashboard, alert, recording rules. Thay đổi aggregation hoặc metric name có thể làm truy vấn hiện tại không còn khớp.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng Counter cho giá trị đang tăng/giảm | Số liệu chỉ tăng và không phản ánh trạng thái hiện tại | Dùng UpDownCounter hoặc Observable Gauge |
| Dùng Gauge callback để thực hiện I/O chậm | Collection bị chặn hoặc trễ | Callback chỉ đọc trạng thái nhanh, không blocking |
| Dùng Counter để đo latency | Không có phân bố và quantile hữu ích | Dùng Histogram với unit và buckets phù hợp |
| Tạo instrument theo request | Khó quản lý scope và tăng overhead | Tạo instrument một lần và tái sử dụng |
| Thêm ID duy nhất vào attributes | Cardinality tăng mạnh | Dùng dimension có tập giá trị nhỏ |
| Selector của View quá rộng | Aggregation áp dụng nhầm instrument | Chọn rõ name và type, thêm scope nếu cần |
| Nhiều View match ngoài dự kiến | Sinh nhiều metric stream và tăng lưu lượng | Kiểm tra selector overlap và output |
| Chọn bucket không theo SLO | Không phân tích được vùng latency quan trọng | Thiết kế bucket theo phân bố và ngưỡng vận hành |
| Không kiểm tra temporality | Backend tổng hợp sai hoặc có khoảng trống | Đối chiếu exporter, reader và backend |
| Dùng tail sampling cho metrics | Pipeline không hợp lệ hoặc hiểu sai sampling | Sampling trace riêng; metrics dùng reader/exporter/pipeline riêng |

## 19. Quy trình lựa chọn instrument và cấu hình View

1. Xác định câu hỏi vận hành cần trả lời: tổng số, số lượng đang tồn tại, phân bố hay giá trị hiện tại.
2. Chọn Counter, UpDownCounter, Histogram hoặc Observable instrument theo semantics.
3. Đặt tên metric ổn định, mô tả rõ, chọn unit đúng và dùng scope identity của thư viện.
4. Chọn attributes có cardinality thấp, không chứa định danh hoặc dữ liệu nhạy cảm.
5. Xác định aggregation mặc định đã đủ chưa; chỉ tạo View khi cần thay đổi stream.
6. Dùng InstrumentSelector cụ thể theo tên và type; thêm điều kiện scope khi cần.
7. Chọn histogram buckets theo SLO hoặc dùng aggregation phù hợp với phân bố.
8. Đặt attribute filter và cardinality limit khi cần kiểm soát stream.
9. Đăng ký View trước khi build SdkMeterProvider.
10. Cấu hình MetricReader, exporter, chu kỳ và temporality phù hợp backend.
11. Kiểm thử metric output và xác nhận pipeline Collector giữ đúng metadata.
12. Theo dõi số series, overflow, export errors và tác động tới dashboard/alert.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, instrument xác định phép đo có ý nghĩa; View xác định metric stream được chọn và aggregation được áp dụng; MetricReader và exporter quyết định thời điểm, định dạng và đích gửi. Khi ba lớp này được thiết kế rõ ràng, ứng dụng Java/Spring Boot có thể cung cấp metrics ổn định, dễ truy vấn và kiểm soát được cardinality cũng như chi phí vận hành.
