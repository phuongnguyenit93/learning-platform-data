# Thu thập số đo có kiểm soát để kiểm tra instrument và View

Khi viết instrumentation cho ứng dụng Java/Spring Boot, cần kiểm tra rằng mỗi instrument ghi đúng loại dữ liệu, đúng đơn vị và đúng attributes. Đồng thời, cần xác nhận OpenTelemetry SDK áp dụng View như dự kiến: chọn đúng instrument, đổi aggregation, giới hạn attribute keys hoặc cardinality khi cần. Nếu chỉ kiểm tra dashboard ở backend, một lỗi ở SDK, exporter, Collector hoặc backend có thể làm kết quả khó xác định.

Cách kiểm thử có kiểm soát là tạo một `SdkMeterProvider` riêng cho test, đăng ký `InMemoryMetricReader`, ghi các measurement có giá trị đã biết rồi chủ động gọi `collectAllMetrics()`. Test đọc `MetricData` ngay trong bộ nhớ và so sánh kết quả với kỳ vọng. Cách này không cần OTLP endpoint hoặc backend bên ngoài, giúp phân biệt lỗi instrument/View với lỗi vận chuyển telemetry.

## 1. Các lớp cần kiểm tra

Một metric được tạo ra qua nhiều lớp:

1. **Instrumentation API:** code gọi Counter, Histogram, Gauge hoặc instrument khác với giá trị và attributes.
2. **SDK aggregation:** SDK gom measurements theo instrument kind và attribute set.
3. **View:** selector chọn instrument; View thay đổi metric stream, aggregation, tên, description, attribute keys hoặc cardinality limit.
4. **MetricReader:** thu thập các metric data points theo temporality và aggregation đã cấu hình.
5. **Exporter:** chuyển MetricData ra ngoài, ví dụ qua OTLP.
6. **Collector/backend:** nhận, xử lý, chuyển đổi, lưu và truy vấn metrics.

```mermaid
flowchart LR
    A[Instrument API calls] --> B[SDK aggregation]
    B --> C[InstrumentSelector + View]
    C --> D[MetricReader]
    D --> E[MetricData]
    E --> F[Exporter]
    F --> G[Collector]
    G --> H[Metrics backend]
    E --> T[Test assertions]
```

`InMemoryMetricReader` kiểm tra kết quả ở phía SDK, trước network exporter, Collector và backend. Nếu test này pass nhưng dashboard không có metric, hãy điều tra các lớp phía sau. Nếu test thất bại, tập trung vào instrument, selector, View hoặc aggregation trước.

## 2. Instrument nào cần được kiểm thử?

OpenTelemetry Metrics API cung cấp các instrument đồng bộ và bất đồng bộ. Mỗi loại có semantics riêng, vì vậy cần chọn phép đo phù hợp.

| Instrument | Cách ghi | Trường hợp sử dụng | Điều cần kiểm tra |
|---|---|---|---|
| Counter | `add()` giá trị không âm | Số request, số lần retry, số sự kiện | Tổng tăng đúng; không ghi giá trị âm |
| UpDownCounter | `add()` số dương hoặc âm | Số request đang hoạt động, số item trong queue | Tăng/giảm đúng và có thể trở về 0 |
| Histogram | `record()` từng observation | Request duration, payload size | Count, sum, boundaries và bucket counts |
| Gauge | Ghi giá trị tức thời qua callback | Số kết nối hiện tại, queue depth | Callback được gọi khi collection và giá trị phản ánh trạng thái hiện tại |
| ObservableCounter | Callback cung cấp tổng tích lũy | Tổng số sự kiện do thành phần bên ngoài quản lý | Callback được gọi và giá trị không giảm |
| ObservableUpDownCounter | Callback cung cấp số hiện tại có thể tăng/giảm | Số worker hoặc task đang hoạt động | Giá trị callback đúng tại thời điểm collection |

Không kiểm thử mọi instrument bằng cùng một kỳ vọng. Counter đo tổng tích lũy, Histogram đo phân bố, còn Observable Gauge phản ánh trạng thái tại thời điểm reader thu thập.

## 3. Vì sao dùng số đo có kiểm soát?

Một test tốt tạo đầu vào xác định và biết trước kết quả cần nhận. Ví dụ:

- Gọi Counter với `1`, sau đó `2`; tổng phải bằng `3`.
- Ghi Histogram với `0.08` và `0.22` giây; count phải bằng `2`, sum phải gần `0.30` giây.
- Ghi hai request có `request.id` khác nhau nhưng cùng route; View chỉ giữ `http.route` thì hai observation phải gộp vào cùng data point.
- Thay giá trị của một `AtomicLong` trước lần collection; Observable Gauge phải phản ánh giá trị mới.

Các test này tránh phụ thuộc vào thời gian thực, lưu lượng mạng, backend, lịch chạy batch hoặc dữ liệu ngẫu nhiên. Chỉ thêm integration test khi cần xác minh các thành phần bên ngoài SDK.

## 4. Thêm dependency kiểm thử

`InMemoryMetricReader`, `OpenTelemetryExtension` và các assertion helpers được cung cấp trong artifact `opentelemetry-sdk-testing`. Quản lý phiên bản bằng OpenTelemetry BOM để API, SDK và testing artifact dùng cùng một release.

Ví dụ Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")

    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
}
```

`$otelVersion` là version được quản lý trong build của dự án. Không trộn `opentelemetry-sdk-testing` của một release với SDK/API release khác. Nếu Spring Boot starter hoặc Java Agent đã sở hữu SDK ở runtime, không thêm một SDK production thứ hai chỉ để viết test; test có thể tạo SDK riêng trong phạm vi test.

## 5. Tạo SDK và InMemoryMetricReader

`InMemoryMetricReader` đọc MetricData từ SDK khi test gọi `collectAllMetrics()`. Nó không gửi dữ liệu qua mạng.

```java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("order-service.metrics-test");
```

Sau khi ghi measurement:

```java
Collection<MetricData> metrics = reader.collectAllMetrics();
```

Reader thu thập metric data points tại thời điểm được gọi. Với instrument bất đồng bộ, callback cũng được gọi trong quá trình collection. Đóng `SdkMeterProvider` ở cuối test để giải phóng reader và tài nguyên SDK.

## 6. Kiểm thử Counter

Ví dụ một Counter đếm request theo outcome:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.sdk.metrics.data.MetricData;
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import java.util.Collection;

InMemoryMetricReader reader = InMemoryMetricReader.create();
SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

try {
    LongCounter requests = provider.get("checkout")
        .counterBuilder("app.checkout.requests")
        .setUnit("{request}")
        .build();

    AttributeKey<String> outcomeKey = AttributeKey.stringKey("outcome");
    Attributes success = Attributes.of(outcomeKey, "success");
    Attributes failure = Attributes.of(outcomeKey, "failure");

    requests.add(1, success);
    requests.add(2, success);
    requests.add(1, failure);

    Collection<MetricData> metrics = reader.collectAllMetrics();
    MetricData data = metrics.stream()
        .filter(metric -> metric.getName().equals("app.checkout.requests"))
        .findFirst()
        .orElseThrow();

    long total = data.getLongSumData().getPoints().stream()
        .mapToLong(point -> point.getValue())
        .sum();

    assertEquals(4L, total);
    assertEquals(2, data.getLongSumData().getPoints().size());
} finally {
    provider.close();
}
```

Test kiểm tra tổng Counter và số attribute sets riêng biệt: `success` có tổng `3`, `failure` có tổng `1`. Nếu chỉ kiểm tra tổng `4`, test có thể bỏ sót lỗi gắn nhầm attribute hoặc gộp hai nhóm outcome.

## 7. Kiểm thử Histogram và bucket aggregation

Histogram thường dùng để đo thời gian hoặc kích thước. View có thể thay đổi explicit bucket boundaries so với default aggregation.

Ví dụ View chọn một Histogram cụ thể:

```java
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import java.util.List;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(
        InstrumentSelector.builder()
            .setName("app.http.server.duration")
            .setType(InstrumentType.HISTOGRAM)
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.1, 0.3, 0.5)))
            .build())
    .build();
```

Ghi hai observation có kiểm soát:

```java
DoubleHistogram duration = provider.get("http-server")
    .histogramBuilder("app.http.server.duration")
    .setUnit("s")
    .build();

duration.record(0.08);
duration.record(0.22);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.duration"))
    .findFirst()
    .orElseThrow();

HistogramPointData point = data.getHistogramData().getPoints().iterator().next();
assertEquals(2L, point.getCount());
assertEquals(0.30, point.getSum(), 0.000001);
assertEquals(List.of(0.1, 0.3, 0.5), point.getBoundaries());
assertEquals(List.of(1L, 1L, 0L, 0L), point.getCounts());
```

Với boundaries `[0.1, 0.3, 0.5]`, có bốn bucket counts. Observation `0.08` nằm trong bucket đầu; `0.22` nằm trong bucket thứ hai. Tổng bucket counts phải bằng `count`. Các getter trên là API MetricData của Java SDK; cần import `MetricData` và `HistogramPointData` từ package `io.opentelemetry.sdk.metrics.data`.

## 8. Kiểm thử View attribute filtering

View có thể giữ lại một allowlist attribute keys cho metric stream. Điều này hữu ích khi instrumentation tạo nhiều attributes nhưng metrics chỉ cần một số dimensions có cardinality thấp.

Ví dụ:

```java
View view = View.builder()
    .setAttributeFilter(Set.of("http.route", "outcome"))
    .build();

InstrumentSelector selector = InstrumentSelector.builder()
    .setName("app.http.server.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();

SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(selector, view)
    .build();

DoubleHistogram duration = provider.get("http-server")
    .histogramBuilder("app.http.server.duration")
    .setUnit("s")
    .build();
```

Ghi measurements với cùng route/outcome nhưng request ID khác nhau:

```java
AttributeKey<String> routeKey = AttributeKey.stringKey("http.route");
AttributeKey<String> outcomeKey = AttributeKey.stringKey("outcome");
AttributeKey<String> requestIdKey = AttributeKey.stringKey("request.id");

Attributes first = Attributes.builder()
    .put(routeKey, "/orders/{orderId}")
    .put(outcomeKey, "success")
    .put(requestIdKey, "req-a")
    .build();

Attributes second = Attributes.builder()
    .put(routeKey, "/orders/{orderId}")
    .put(outcomeKey, "success")
    .put(requestIdKey, "req-b")
    .build();

duration.record(0.08, first);
duration.record(0.22, second);
```

Sau collection, View loại `request.id` khỏi metric attributes. Hai measurements có cùng tập keys còn lại nên được tổng hợp vào cùng data point. Test cần xác nhận:

- Chỉ có một data point cho route/outcome đó.
- `count` bằng `2`.
- Attributes còn `http.route` và `outcome`.
- `request.id` không xuất hiện trong data point.

Filtering ở View tác động tới metric stream của SDK. Nếu cần giữ request ID để điều tra, ghi nó trong trace/log theo chính sách dữ liệu; không giữ ID duy nhất trong metric dimensions.

## 9. Kiểm thử selector của View

`InstrumentSelector` có thể chọn instrument theo tên, loại, meter name, meter version và schema URL. Selector quá rộng có thể áp dụng View ngoài dự kiến; selector quá hẹp hoặc sai tên có thể không match instrument nào.

Ví dụ selector theo tên và loại:

```java
InstrumentSelector selector = InstrumentSelector.builder()
    .setName("app.payment.processing.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();
```

Các test nên bao gồm:

1. Instrument có đúng tên và đúng loại phải nhận View.
2. Instrument có tên khác không bị ảnh hưởng.
3. Instrument cùng tên nhưng loại khác không bị match khi selector giới hạn type.
4. Meter scope khác chỉ match khi selector cho phép.
5. Metric output có tên, description, aggregation và attributes như dự kiến.

Một lỗi phổ biến là đổi metric name trong code nhưng quên cập nhật selector. Khi đó SDK có thể dùng default aggregation thay vì View đã định nghĩa. Hãy assert tên metric và boundaries trong MetricData, không chỉ assert rằng `registerView()` đã được gọi.

## 10. Kiểm tra View đổi tên và description

View có thể thay tên metric stream và description:

```java
View view = View.builder()
    .setName("app.http.request.duration")
    .setDescription("HTTP server request duration")
    .setAggregation(Aggregation.explicitBucketHistogram(
        List.of(0.05, 0.1, 0.3, 1.0)))
    .build();
```

Sau collection, kiểm tra `MetricData.getName()` và `getDescription()` cùng aggregation. Đảm bảo tên mới không xung đột với metric stream khác và vẫn tuân theo quy ước đặt tên của module.

View không sửa tên instrument trong API code; nó điều khiển metric stream được tạo từ instrument. Nếu nhiều View cùng match một instrument, các View là additive và có thể tạo nhiều metric streams riêng. Chúng không tự hợp nhất các thay đổi tên, aggregation và filter thành một cấu hình duy nhất. Nên dùng selector cụ thể và test kết quả khi nhiều View cùng match.

## 11. Kiểm thử Drop aggregation

Nếu một metric không cần export, View có thể chọn `Aggregation.drop()`:

```java
SdkMeterProvider provider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .registerView(
        InstrumentSelector.builder()
            .setName("app.debug.unused")
            .build(),
        View.builder()
            .setAggregation(Aggregation.drop())
            .build())
    .build();
```

Ghi measurement cho instrument đó rồi gọi `collectAllMetrics()`. Kết quả không nên chứa metric stream bị drop. Đồng thời kiểm tra các metric khác vẫn được thu thập để tránh View selector quá rộng làm mất dữ liệu ngoài ý muốn.

Drop View là quyết định ở SDK aggregation. Nó không giống Collector filter: nếu SDK đã drop metric thì Collector không bao giờ nhận metric đó. Vì vậy, test phải đặt tại lớp SDK để xác nhận chính sách drop.

## 12. Kiểm thử cardinality limit

Cardinality limit giới hạn số tổ hợp attribute sets được giữ cho một metric stream. Giới hạn giúp bảo vệ SDK và backend khi instrumentation vô tình tạo quá nhiều dimensions.

Ví dụ:

```java
View view = View.builder()
    .setCardinalityLimit(10)
    .build();
```

Để kiểm thử, ghi nhiều measurements với cùng instrument nhưng khác attribute values. Sau collection, xác nhận số data points bị giới hạn theo cấu hình và kiểm tra cơ chế overflow của SDK đang dùng. Không giả định mọi measurement vượt giới hạn đều biến mất; SDK có thể gom vào overflow aggregation theo semantics của Metrics SDK.

Cardinality limit là lớp bảo vệ cuối. Thiết kế chính vẫn cần dùng attribute allowlist và tránh request ID, user ID, trace ID hoặc raw URL làm metric dimensions. Khi test limit, dùng nhiều attribute combinations có chủ đích và xác nhận các series thông thường cùng overflow behavior theo SDK version.

## 13. Kiểm thử Observable Gauge

Observable instruments không ghi giá trị ngay khi tạo callback. Callback được SDK gọi trong quá trình collection. Vì vậy, test phải gọi `collectAllMetrics()` sau khi cập nhật state.

Ví dụ:

```java
AtomicLong activeRequests = new AtomicLong(2);

meter.gaugeBuilder("app.http.server.active_requests")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(activeRequests.get()));

MetricData firstCollection = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

assertEquals(2L, firstCollection.getLongGaugeData()
    .getPoints().iterator().next().getValue());

activeRequests.set(5);

MetricData secondCollection = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

assertEquals(5L, secondCollection.getLongGaugeData()
    .getPoints().iterator().next().getValue());
```

Ví dụ dùng `AtomicLong` để test có thể thay đổi trạng thái một cách xác định. Trong code thật, callback nên đọc một snapshot nhanh và không thực hiện I/O chậm, gọi service từ xa hoặc giữ lock lâu. Nếu callback ném exception, metric có thể không được thu thập như dự kiến; thêm test cho trường hợp lỗi nếu callback có logic phức tạp.

## 14. Kiểm thử UpDownCounter cho số request đang hoạt động

UpDownCounter phù hợp cho số lượng có thể tăng và giảm, ví dụ request đang xử lý. Test cần xác nhận giá trị cuối phản ánh đúng số lượng hoạt động:

```java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "app.http.server.active_requests")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
activeRequests.add(1);
activeRequests.add(-1);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("app.http.server.active_requests"))
    .findFirst()
    .orElseThrow();

long current = data.getLongSumData().getPoints().iterator().next().getValue();
assertEquals(1L, current);
```

UpDownCounter dùng Sum aggregation; instrument cho phép số dương và âm. Nếu mục tiêu là giá trị tức thời do callback cung cấp, Observable Gauge có thể phù hợp hơn. Chọn instrument theo semantics chứ không chỉ theo cách backend hiển thị.

## 15. Kiểm thử Resource và instrumentation scope

MetricData được gắn Resource và instrumentation scope. Khi ứng dụng có nhiều meter hoặc service identity khác nhau, test nên xác nhận:

- `service.name` đúng.
- `service.version` và environment đúng nếu có cấu hình.
- Meter scope name/version/schema URL đúng.
- Hai service không vô tình dùng cùng một Resource identity nếu cần phân biệt.
- View selector theo meter scope chỉ tác động tới meter dự kiến.

Ví dụ tạo provider với Resource cụ thể:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service",
        AttributeKey.stringKey("service.version"), "1.2.0")));

SdkMeterProvider provider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(reader)
    .build();
```

Sau collection, kiểm tra `MetricData.getResource().getAttributes()` có đúng `service.name` và version. Không đặt request ID hoặc user ID vào Resource vì Resource mô tả nguồn telemetry, không phải từng request.

## 16. Kiểm thử temporality và collection lặp lại

MetricReader quyết định aggregation temporality. Với cumulative temporality, các lần collection tiếp theo thường thể hiện tổng tích lũy từ start time; với delta temporality, mỗi collection thể hiện measurements trong khoảng kể từ lần collection trước.

Test nên:

1. Ghi một measurement rồi collect.
2. Ghi thêm measurement rồi collect lần hai.
3. Xác nhận cumulative reader trả tổng tích lũy.
4. Nếu dùng delta reader, xác nhận lần hai chỉ chứa phần mới trong interval.
5. Không cộng các điểm cumulative liên tiếp như thể chúng là delta.

`InMemoryMetricReader.create()` dùng cấu hình mặc định; có thể dùng factory/selector tương ứng trong SDK testing để kiểm tra delta nếu cần. Xác minh API và aggregation temporality selector của đúng phiên bản SDK. Đừng dùng `Thread.sleep()` để chờ metric collection trong unit test khi reader có thể thu thập theo yêu cầu.

## 17. Dùng OpenTelemetryExtension trong JUnit 5

`OpenTelemetryExtension` từ `opentelemetry-sdk-testing` là lựa chọn tiện lợi khi test code tạo nhiều loại telemetry. Extension khởi tạo SDK với in-memory exporters/readers, W3C trace context propagation và reset telemetry giữa các test.

Ví dụ:

```java
import static io.opentelemetry.sdk.testing.assertj.OpenTelemetryAssertions.assertThat;

import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.sdk.testing.junit5.OpenTelemetryExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;

class CheckoutMetricsTest {
    @RegisterExtension
    static final OpenTelemetryExtension otel = OpenTelemetryExtension.create();

    @Test
    void recordsCheckoutMetric() {
        LongCounter counter = otel.getOpenTelemetry()
            .getMeter("checkout-tests")
            .counterBuilder("app.checkout.completed")
            .build();

        counter.add(1);

        assertThat(otel.getMetrics()).isNotEmpty();
    }
}
```

Extension phù hợp để kiểm tra telemetry được tạo bởi code dùng OpenTelemetry instance do test cung cấp. Nếu code gọi `GlobalOpenTelemetry`, extension có thể đăng ký global instance cho test và reset dữ liệu giữa các test. Tránh tự tạo nhiều global SDK trong cùng JVM; test phải đóng/reset tài nguyên đúng lifecycle.

Với test View cần cấu hình `SdkMeterProvider` riêng, `InMemoryMetricReader` trực tiếp thường rõ ràng hơn vì test kiểm soát chính xác selector, View và reader.

## 18. Kiểm thử instrument trong Spring Boot

Trong Spring Boot, metrics có thể được tạo bởi Micrometer Observation, Micrometer MeterRegistry, OpenTelemetry API instrumentation, Java Agent hoặc starter. Trước khi test, xác định ai sở hữu MeterProvider và registry.

Một số trường hợp:

- **Code dùng OpenTelemetry API trực tiếp:** inject `Meter` hoặc `OpenTelemetry` từ cấu hình test; dùng SDK test riêng và reader trong bộ nhớ.
- **Code dùng Micrometer:** dùng `MeterRegistry` test để xác minh meter/tags; nếu cần kiểm tra OTel View, cần test đường bridge/SDK tương ứng.
- **Java Agent auto-instrumentation:** unit test không tự chứng minh agent đã được nạp. Cần integration test chạy JVM với agent và gửi request thật.
- **Spring Boot starter:** dùng context test theo cấu hình starter; tránh tự đăng ký thêm provider nếu starter đã quản lý SDK.

Không khởi tạo một `SdkMeterProvider` mới trong test rồi kết luận View của Java Agent production đã hoạt động. Hai provider độc lập có cấu hình và lifecycle riêng.

## 19. Kiểm thử auto-instrumentation bằng integration test

Để xác minh Java Agent tạo metric cho HTTP server hoặc client, cần chạy ứng dụng trong JVM có agent thực sự được nạp. Quy trình kiểm thử có thể gồm:

1. Khởi động Spring Boot test app với agent và cấu hình exporter hướng tới OTLP test receiver hoặc Collector test.
2. Gửi request HTTP có method, route template và status đã biết.
3. Xác nhận metric HTTP tương ứng được tạo với đúng Resource và attributes.
4. Gửi request lỗi hoặc chậm để kiểm tra status/latency aggregation.
5. Xác nhận route dùng template, không dùng raw path ID.
6. Kiểm tra View được áp dụng cho đúng instrument name/type.
7. Kiểm tra metric đã tới receiver/backend test nếu test bao gồm export path.

Nếu dùng test Collector, cấu hình một receiver/exporter có thể quan sát được MetricData và cô lập môi trường. Không dùng production backend làm nơi test dữ liệu giả. Integration test này chậm hơn unit test nhưng cần thiết để xác minh agent, framework instrumentation, exporter và cấu hình runtime.

## 20. Phân biệt unit test, integration test và performance test

| Loại test | Phạm vi | Nên xác minh |
|---|---|---|
| Unit test instrument | API call và SDK trong bộ nhớ | Giá trị, type, attributes, count/sum/buckets |
| Unit test View | Selector và aggregation trong SDK | Filter, name, description, boundaries, cardinality |
| Spring context test | Wiring của application context | Meter/Observation được đăng ký và dùng đúng provider |
| Agent integration test | JVM thật có Java Agent | Instrumentation thư viện/framework và Resource |
| Collector integration test | OTLP receiver và pipeline | Protocol, processor, transform, exporter routing |
| Backend acceptance test | Hệ thống ingest/query | Metric name, labels, temporality và query result |
| Performance test | Tải và overhead | CPU, allocation, latency, contention và export throughput |

Không thay thế performance test bằng unit test. In-memory reader chứng minh semantics của aggregation nhưng không đo được chi phí network, exporter, Collector hoặc backend.

## 21. Kiểm thử cardinality và attribute schema

Metrics cần dimensions có tập giá trị hữu hạn. Test nên tạo nhiều request IDs/user IDs khác nhau nhưng giữ route, method và outcome cố định để xác nhận View filter hoặc instrumentation không tạo series theo ID.

Các kiểm tra nên có:

- `request.id`, `trace_id`, `span_id`, `user.id` không xuất hiện trong metric attributes.
- `http.route` là route template, không phải raw URL.
- `http.request.method`, status code và outcome có tập giá trị được kiểm soát.
- View filter chỉ giữ allowlist keys dự kiến.
- Cardinality limit hoạt động theo cấu hình.
- Attribute values có kiểu dữ liệu nhất quán giữa các code path.

Không chỉ kiểm tra một request. Tạo nhiều attribute combinations có chủ đích để phát hiện series explosion trước khi triển khai production.

## 22. Kiểm thử metric name, unit và semantic conventions

Instrument name và unit là một phần của hợp đồng telemetry. Test nên phát hiện thay đổi ngoài ý muốn:

- Metric name tuân thủ naming convention của ứng dụng hoặc semantic conventions.
- Unit dùng đúng, ví dụ `s` cho duration và `{request}` cho số request.
- Description giải thích đại lượng được đo.
- Attribute keys dùng semantic conventions khi phù hợp.
- Route template, method và status được chuẩn hóa.
- Không tạo hai instrument cùng ý nghĩa chỉ khác tên.

Nếu đổi metric name hoặc unit, dashboard, alert và query có thể bị ảnh hưởng. Test contract giúp phát hiện thay đổi trước khi release.

## 23. Những lỗi thường gặp khi test

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có MetricData | Chưa gọi collect, instrument chưa được ghi hoặc View drop | Ghi measurement và gọi `collectAllMetrics()` |
| View không đổi boundaries | Selector không match tên/type/scope | Kiểm tra instrument name, type và meter selector |
| Attribute không bị loại | View filter không match hoặc provider test khác provider runtime | Kiểm tra allowlist và SDK ownership |
| Có nhiều metric streams cùng tên gần giống | Nhiều View cùng match instrument | Thu hẹp selector và assert toàn bộ stream output |
| Histogram count sai | Kỳ vọng bucket semantics hoặc unit sai | Kiểm tra boundaries, `B+1` bucket counts và số observations |
| Observable Gauge không cập nhật | Chưa collect lại hoặc callback đọc state cũ | Gọi collection sau khi cập nhật state |
| Test pass nhưng backend không có metric | Chỉ test SDK trong bộ nhớ | Thêm exporter/Collector integration test |
| Metric bị nhân đôi | Nhiều provider/agent/starter instrument cùng thao tác | Xác định SDK owner và tránh instrumentation chồng lấn |
| Test phụ thuộc thời gian | Dùng sleep và periodic reader trong unit test | Dùng in-memory reader collect theo yêu cầu |
| Test không ổn định giữa các lần chạy | Global SDK hoặc state dùng chung | Tạo provider riêng, reset extension và đóng tài nguyên |

## 24. Quy trình kiểm thử instrument và View

Một quy trình thực tế:

1. Xác định metric contract: name, unit, description, instrument type và attributes.
2. Xác định provider/SDK owner trong ứng dụng.
3. Tạo `InMemoryMetricReader` và `SdkMeterProvider` riêng cho test.
4. Đăng ký View selector cụ thể cho instrument cần kiểm tra.
5. Ghi các measurement có giá trị và attributes đã biết.
6. Gọi `collectAllMetrics()` để kích hoạt collection.
7. Tìm MetricData theo tên và kiểm tra Resource/scope.
8. Kiểm tra type, temporality, count/sum/buckets hoặc gauge value.
9. Kiểm tra View đổi tên, aggregation, attribute filter và cardinality limit.
10. Lặp collection để xác minh observable instruments và temporality.
11. Đóng provider/reader và bảo đảm test không chia sẻ state.
12. Bổ sung integration test cho Java Agent, Spring context, OTLP exporter và Collector khi cần.

## 25. Checklist trước khi merge instrumentation

- [ ] Instrument kind phù hợp với đại lượng cần đo.
- [ ] Counter không nhận giá trị âm; UpDownCounter được dùng cho đại lượng tăng/giảm.
- [ ] Histogram có unit, boundaries và aggregation được kiểm tra.
- [ ] Observable callbacks trả giá trị đúng khi collection.
- [ ] View selector chọn đúng instrument name/type/scope.
- [ ] View aggregation, name, description và attribute filter đúng kỳ vọng.
- [ ] Cardinality limit được kiểm tra với nhiều attribute combinations.
- [ ] Resource và instrumentation scope đúng.
- [ ] Temporality được hiểu và kiểm tra qua nhiều lần collection.
- [ ] Không có request/user/trace IDs trong metric attributes.
- [ ] Unit tests dùng in-memory reader, không phụ thuộc backend/network.
- [ ] Integration tests xác minh agent/starter/Collector nếu nằm trong phạm vi thay đổi.
- [ ] SDK/provider được đóng và global state được reset sau test.
- [ ] Có performance test riêng nếu thay đổi ảnh hưởng hot path hoặc cardinality lớn.

## 26. Nguyên tắc thiết kế

Thu thập số đo có kiểm soát bằng `InMemoryMetricReader` giúp kiểm tra trực tiếp MetricData do Java SDK tạo ra mà không cần gửi tới backend. Ghi những measurement xác định, gọi `collectAllMetrics()` rồi kiểm tra metric type, attributes, count, sum, histogram buckets, Resource và scope. Dùng View selector cụ thể để xác minh aggregation, đổi tên, attribute filtering và cardinality limit.

Với instrument bất đồng bộ, nhớ rằng callback được gọi khi reader collection. Trong Spring Boot, xác định rõ SDK owner: test SDK riêng không chứng minh Java Agent hoặc starter runtime đang dùng cùng cấu hình. Kết hợp unit test cho instrument/View với integration test cho agent, exporter và Collector sẽ giúp tìm lỗi đúng lớp. Giữ test độc lập, không phụ thuộc thời gian thực hoặc backend và đóng provider sau mỗi test để kết quả ổn định.

## Tài liệu tham khảo

- [OpenTelemetry Java SDK — Manage Telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
