# Thiếu số đo do reader, chu kỳ thu thập hoặc callback

Một metric instrument có thể đã được tạo trong Java nhưng vẫn không xuất hiện ở backend. Nguyên nhân thường nằm ở một mắt xích sau khi instrument được khai báo: instrument không được ghi, `Meter` thuộc một `MeterProvider` khác, không có `MetricReader` phù hợp, chu kỳ collection chưa đến, callback không chạy hoặc không ghi measurement, hay dữ liệu bị thay đổi trong quá trình aggregation/export. Việc kiểm tra theo thứ tự này giúp phân biệt lỗi instrumentation với lỗi reader và lỗi đường truyền.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot cần xuất metrics cùng traces và logs qua OpenTelemetry SDK và Collector. Bài này hướng dẫn khoanh vùng trường hợp thiếu datapoints do reader, collection cadence hoặc observable callback; phân biệt push và pull; kiểm tra lifecycle của `MeterProvider`/`MetricReader`; xử lý callback lỗi, stale snapshot và concurrency; cùng các ví dụ Java và quy trình xác minh end-to-end.

## 1. Phân biệt không có metric với không có datapoint mới

Trước khi điều tra, xác định chính xác biểu hiện:

- Metric name không tồn tại trong backend.
- Metric series tồn tại nhưng không có datapoint trong khoảng thời gian mới.
- Counter không tăng dù request đã chạy.
- Observable gauge luôn bằng 0 hoặc giữ giá trị cũ.
- Metric xuất hiện sau một khoảng trễ cố định.
- Chỉ metrics từ một instance hoặc một signal reader bị thiếu.
- Metrics xuất hiện ở endpoint Prometheus nhưng không đến OTLP backend, hoặc ngược lại.

Các tình huống này có nguyên nhân khác nhau. Ví dụ, counter không tăng có thể do code chưa gọi `add()`, trong khi observable gauge không đổi có thể do callback đọc cache cũ. Metric có thể đã được export nhưng backend query sai tên, tenant hoặc time range.

Ghi lại các thông tin sau trước khi thay đổi cấu hình:

1. Metric name, instrument type và Meter instrumentation scope.
2. Service name/version/environment và instance/pod.
3. Reader đang dùng: periodic push, Prometheus pull hay manual/test reader.
4. Export interval hoặc scrape interval.
5. Thời điểm instrument được ghi hoặc callback được gọi.
6. Collector metrics pipeline và backend query.

## 2. Lần theo đường đi của một datapoint

```mermaid
flowchart TD
    A[Business code / observable callback] --> B[Instrument]
    B --> C[Meter from MeterProvider]
    C --> D[Aggregation and View]
    D --> E[MetricReader collection]
    E --> F[Exporter or scrape endpoint]
    F --> G[OTLP / Prometheus transport]
    G --> H[Collector metrics pipeline]
    H --> I[Backend ingest and query]
```

Mỗi bước có thể khiến metric bị thiếu hoặc trông như bị thiếu. Một `Meter` tạo từ provider không có reader export sẽ không tự gửi dữ liệu. Một reader chỉ thu thập theo chu kỳ sẽ không export ngay tại thời điểm `counter.add()`. Một observable callback chỉ được gọi khi reader thực hiện collection.

## 3. Synchronous instruments và observable instruments

Chọn đúng instrument theo semantics của số đo:

| Instrument | Cách cập nhật | Ví dụ | Khi nào có datapoint |
|---|---|---|---|
| Counter | Code gọi `add()` | Số request đã xử lý | Khi reader collection sau khi có lần ghi |
| UpDownCounter | Code gọi `add()` với giá trị tăng/giảm | Số job đang chạy | Khi reader collection sau khi có lần ghi |
| Histogram | Code gọi `record()` | Thời lượng request | Khi reader collection sau khi có measurement |
| ObservableGauge | Callback ghi giá trị hiện tại | Số thread đang sống | Khi callback được gọi trong collection |
| ObservableCounter | Callback báo giá trị tích lũy | Tổng bytes hoặc events từ nguồn bên ngoài | Khi callback được gọi trong collection |
| ObservableUpDownCounter | Callback báo trạng thái tích lũy có thể tăng/giảm | Số connection hiện tại nếu semantics phù hợp | Khi callback được gọi trong collection |

Synchronous instrument không tự sinh measurement chỉ vì instrument đã được tạo. Observable instrument cũng không tự có giá trị nếu callback không ghi measurement.

### 3.1. Kiểm tra code có ghi số đo hay không

Ví dụ counter:

```java
private final LongCounter requests;

public CheckoutMetrics(Meter meter) {
    this.requests = meter.counterBuilder("checkout.requests")
        .setDescription("Số request checkout đã xử lý")
        .build();
}

public void onRequestCompleted() {
    requests.add(1);
}
```

Nếu chỉ tạo `requests` mà không gọi `add()`, SDK không có measurement để export. Kiểm tra method được gọi trên luồng nghiệp vụ thật, nhánh exception, feature flag và điều kiện return sớm.

Ví dụ histogram:

```java
private final DoubleHistogram duration;

public void recordDuration(double seconds) {
    duration.record(seconds);
}
```

Nếu code tính duration nhưng không gọi `record()`, metric sẽ không có sample tương ứng. Với instrument đồng bộ, hãy kiểm tra vị trí ghi và bảo đảm mọi nhánh cần đo đều đi qua đó.

## 4. Kiểm tra MeterProvider mà instrument đang sử dụng

Một lỗi phổ biến là tạo một `MeterProvider` có reader/exporter, nhưng custom instrumentation lại lấy `Meter` từ provider khác. Instrument vẫn hoạt động trong bộ nhớ nhưng không xuất đến backend mong muốn.

Kiểm tra:

- Ứng dụng có dùng SDK `SdkMeterProvider` hay API no-op provider?
- Reader đã được đăng ký trên đúng provider chưa?
- Custom `Meter` được lấy từ chính provider đang export chưa?
- Spring bean, starter và Java agent có cùng chia sẻ provider hay tạo provider riêng?
- Có provider thứ hai được tạo trong test/configuration class không?
- Provider có bị shutdown trước khi metric được collect không?

Nên quản lý một provider theo application lifecycle và inject `OpenTelemetry`/`Meter` vào các component cần instrument. Tránh tạo provider mới trong từng service class.

## 5. Đăng ký MetricReader với SdkMeterProvider

Với push OTLP, `PeriodicMetricReader` thu thập metrics theo chu kỳ và gửi qua metric exporter. Reader phải được đăng ký khi build `SdkMeterProvider`.

Ví dụ tối giản:

```java
OtlpGrpcMetricExporter exporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(exporter)
    .setInterval(Duration.ofSeconds(15))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("com.example.checkout");
LongCounter requests = meter.counterBuilder("checkout.requests").build();
```

Các import, endpoint TLS và cách quản lý provider cần khớp với OpenTelemetry Java SDK/exporter version của ứng dụng. Ví dụ dùng endpoint gRPC; nếu dùng OTLP/HTTP, chọn exporter và endpoint HTTP tương ứng.

Nếu quên `.registerMetricReader(reader)`, provider không có reader đó để collect/export metrics. Nếu reader được đăng ký trên provider A nhưng instrument lấy Meter từ provider B, metric ghi vào B sẽ không xuất qua reader của A.

### 5.1. Kiểm tra Reader và Exporter là hai vai trò khác nhau

- **MetricReader** quyết định cách và thời điểm SDK collection được thực hiện.
- **MetricExporter** chuyển metric data đến đích, ví dụ OTLP exporter.
- **MeterProvider** quản lý instruments, views, aggregation và các readers.

Có exporter trong dependency tree không chứng minh exporter đã được reader sử dụng. Có reader cũng không bảo đảm backend nhận dữ liệu nếu exporter endpoint hoặc network sai.

## 6. Push periodic và pull Prometheus có chu kỳ khác nhau

Hai mô hình thu thập metrics thường gặp:

| Mô hình | Ai khởi tạo collection? | Chu kỳ do ai điều khiển? | Đường đi |
|---|---|---|---|
| OTLP push với `PeriodicMetricReader` | SDK trong ứng dụng | Reader export interval | App SDK → OTLP Collector → backend |
| Prometheus pull | Prometheus scraper hoặc Prometheus receiver | Scrape interval của scraper | Scraper/Collector → app metrics endpoint |

Không nhầm export interval của periodic reader với scrape interval của Prometheus. Nếu ứng dụng expose Prometheus endpoint, việc callback được gọi thường gắn với lần scrape/collect của endpoint. Nếu ứng dụng dùng periodic OTLP reader, collection diễn ra theo reader schedule.

### 6.1. Prometheus receiver scrape không thay thế MetricReader push

Khi Collector `prometheus` receiver scrape `/actuator/prometheus` hoặc một endpoint Prometheus của ứng dụng, Collector chủ động pull số liệu. Khi đó cần kiểm tra:

- Endpoint metrics của app có hoạt động không.
- Scrape target có UP không.
- Scrape interval và timeout có phù hợp không.
- Collector có scrape đúng path/port không.
- Endpoint có thực sự chứa instrument mà ứng dụng ghi không.

Một Java SDK push OTLP và một Prometheus endpoint pull có thể cùng tồn tại, nhưng phải hiểu rõ mỗi reader/exporter tạo đường dữ liệu nào. Tránh thu cùng một metric qua cả hai đường nếu backend không mong muốn duplicate.

## 7. Chu kỳ collection và độ trễ xuất hiện metric

Với `PeriodicMetricReader`, measurement thường được thu thập ở lần collection tiếp theo sau khi được ghi. Vì vậy, metric có thể không xuất hiện ngay lập tức khi request hoàn tất.

Ví dụ reader interval 30 giây:

- Request ghi counter lúc 10:00:05.
- Lần collection tiếp theo có thể diễn ra gần 10:00:30.
- Export và backend indexing tiếp tục thêm độ trễ.

Nếu dashboard truy vấn trong time range quá hẹp hoặc chưa chờ qua interval/index delay, datapoint có thể chưa xuất hiện.

### 7.1. Chọn interval theo nhu cầu

| Reader interval | Tần suất collection | Tác động thường gặp |
|---|---:|---|
| 5 giây | 12 lần/phút | Dữ liệu mới nhanh hơn, tăng callback/encode/export work |
| 15 giây | 4 lần/phút | Cân bằng độ mới và overhead trong nhiều hệ thống |
| 60 giây | 1 lần/phút | Giảm export overhead nhưng dữ liệu cập nhật chậm hơn |

Đây là ví dụ minh họa, không phải giá trị mặc định hoặc khuyến nghị chung. Interval hiệu lực có thể đến từ code, Java agent/autoconfigure properties hoặc environment variables. Kiểm tra cấu hình thực tế của process.

### 7.2. Cấu hình interval bằng Java hoặc environment

Trong code, `PeriodicMetricReader.builder(exporter).setInterval(Duration.ofSeconds(15))` đặt chu kỳ trực tiếp.

Với Java agent/autoconfigure, có thể có property hoặc environment variable như `otel.metric.export.interval` hoặc `OTEL_METRIC_EXPORT_INTERVAL` tùy phiên bản. Đơn vị và precedence phải được kiểm tra theo tài liệu của đúng SDK/agent version. Không giả định thay đổi biến môi trường sẽ ghi đè reader được tạo thủ công trong code.

## 8. Callback chỉ chạy khi reader collection

Observable instrument đăng ký callback; callback không chạy ngay khi `buildWithCallback()` được gọi và cũng không chạy theo từng request. Reader gọi callback khi thực hiện collection.

Ví dụ:

```java
ObservableLongGauge activeThreads = meter.gaugeBuilder("jvm.threads.live")
    .ofLongs()
    .setDescription("Số thread JVM đang sống")
    .buildWithCallback(measurement -> {
        measurement.record(ManagementFactory.getThreadMXBean().getThreadCount());
    });
```

Nếu reader chưa collection, callback chưa có lý do để chạy. Với periodic push, chờ lần collection tiếp theo. Với Prometheus pull, thực hiện scrape endpoint. Trong test, dùng reader/collector test phù hợp để chủ động kích hoạt collection.

## 9. Kiểm tra callback có thực sự ghi measurement

Callback có thể được gọi nhưng không tạo datapoint nếu:

- Callback không gọi `measurement.record(...)`.
- Nhánh điều kiện không chạy.
- Callback đọc nguồn dữ liệu và nhận giá trị null/không hợp lệ rồi bỏ qua.
- Exception xảy ra trước lệnh record.
- Callback ghi vào instrument/measurement khác với instrument đang kiểm tra.
- Attributes không như mong đợi khiến query lọc mất series.

Ví dụ callback có nhánh bỏ qua:

```java
observableGauge.buildWithCallback(measurement -> {
    PoolSnapshot current = snapshot.get();
    if (current == null) {
        return; // Không có datapoint trong lần collection này.
    }
    measurement.record(current.activeConnections());
});
```

Đây có thể là policy đúng nếu không có số đo hợp lệ. Tuy nhiên, backend sẽ không thấy datapoint mới cho lần collection đó. Cần có metric riêng để báo snapshot chưa sẵn sàng hoặc quá cũ, thay vì diễn giải việc thiếu datapoint thành giá trị zero.

## 10. Callback lỗi hoặc chạy quá lâu

Callback có thể gặp lỗi khi nguồn đã đóng, snapshot lỗi hoặc code chuyển đổi dữ liệu phát sinh exception. Một callback bị block bởi database/network/lock có thể làm chậm toàn bộ collection.

Thực hành:

- Giữ callback ngắn và bounded.
- Không truy vấn database, gọi REST/gRPC hoặc Kubernetes API trong callback.
- Không chờ `Future.get()`/`join()` không có timeout.
- Không giữ lock dài trong khi đọc số đo.
- Ghi nhận lỗi bằng log an toàn hoặc metric trạng thái riêng.
- Không log connection string, token hoặc payload nhạy cảm.
- Dùng background polling và snapshot nếu nguồn dữ liệu đắt tiền.

Không catch rồi bỏ qua mọi lỗi mà không để lại dấu hiệu. Nếu callback thất bại, người vận hành cần biết số liệu thiếu vì nguồn lỗi hay vì reader không chạy.

## 11. Snapshot cũ có thể làm metric trông như bị đóng băng

Một callback có thể chạy đều nhưng luôn đọc cùng một snapshot cũ. Ví dụ polling task đã dừng hoặc truy vấn nguồn thất bại, trong khi callback vẫn ghi giá trị cuối cùng.

Nên lưu cả giá trị và thời điểm cập nhật:

```java
record PoolSnapshot(long active, Instant updatedAt) {}

private final AtomicReference<PoolSnapshot> snapshot =
    new AtomicReference<>(new PoolSnapshot(0, Instant.EPOCH));

void collect(ObservableLongMeasurement active,
             ObservableLongMeasurement snapshotAge) {
    PoolSnapshot current = snapshot.get();
    active.record(current.active());
    snapshotAge.record(Duration.between(current.updatedAt(), Instant.now()).toSeconds());
}
```

Ví dụ này minh họa ý tưởng; cần xử lý snapshot chưa từng được cập nhật và clock semantics trong ứng dụng. Có thể phát thêm counter `metric.source.refresh.errors` hoặc gauge `metric.source.snapshot.age` để phân biệt giá trị thực với dữ liệu cũ.

Không thay lỗi truy cập nguồn bằng 0 nếu zero cũng là giá trị hợp lệ. Không gắn timestamp chính xác hoặc error message tự do làm metric attribute vì sẽ tạo cardinality cao.

## 12. Callback concurrency và lifecycle

Không giả định callback chỉ được gọi trên một thread. State dùng chung cần thread-safe; callback không nên sửa mutable state nghiệp vụ hoặc giữ reference đến request đã kết thúc.

Kiểm tra:

- Callback có được đăng ký đúng một lần không.
- Có nhiều SDK/provider hoặc Spring application contexts tạo callback trùng không.
- Observable instrument handle có được quản lý theo lifecycle không.
- Scheduler/poller có tiếp tục chạy sau khi datasource đóng không.
- Callback có dùng `AtomicReference`, `AtomicLong` hoặc snapshot an toàn không.
- Có deadlock hoặc lock contention giữa request thread và collection thread không.

Với Java API trả về handle có thể đóng, đóng handle khi component dừng. Đóng `SdkMeterProvider` theo application lifecycle để reader/exporter flush và shutdown theo semantics của SDK version.

## 13. Views, aggregation và cardinality có thể làm thay đổi kết quả

Reader không phải nguyên nhân duy nhất khiến metric thiếu. View có thể đổi aggregation hoặc attribute keys; cardinality limit có thể loại hoặc overflow các attribute combinations; instrument name/type không phù hợp có thể khiến query tìm sai.

Kiểm tra:

- Có View nào match instrument và đổi aggregation không.
- Histogram có bị cấu hình thành aggregation khác không.
- Attribute filter có xóa dimension mà dashboard đang dùng không.
- Cardinality limit có bị chạm không.
- Metric name, unit và instrumentation scope có khác môi trường trước không.
- Counter temporality có phải cumulative hay delta và query có phù hợp không.
- Backend có đổi tên metric khi chuyển Prometheus naming conventions không.

Đặc biệt, một counter cumulative thường được truy vấn bằng `rate()`/`increase()` hoặc phép toán tương đương theo backend. Nhìn giá trị counter không đổi trong một khoảng thời gian ngắn không nhất thiết là exporter lỗi nếu không có event mới.

## 14. Force flush, shutdown và test collection

Periodic reader có thể chưa đến chu kỳ tiếp theo khi test kết thúc hoặc ứng dụng shutdown. Trong kiểm thử hoặc shutdown có kiểm soát, có thể gọi `forceFlush()` trên provider trước khi đóng, tùy API/SDK version.

Ví dụ lifecycle:

```java
try {
    runApplicationWorkload();
    meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
} finally {
    meterProvider.close();
}
```

Ví dụ minh họa cách chờ flush; kiểm tra method signature và result handling trong SDK version đang dùng. `forceFlush()` không bảo đảm backend đã index dữ liệu, nhưng yêu cầu SDK đẩy dữ liệu đang chờ qua reader/exporter theo lifecycle contract. `close()`/`shutdown()` nên được gọi khi ứng dụng kết thúc để giải phóng scheduler, reader và exporter.

Không gọi force flush trên mỗi request nghiệp vụ. Việc đó làm mất lợi ích batching, tăng latency và tạo tải export không cần thiết.

## 15. Kiểm thử riêng reader và callback

Để tách lỗi reader khỏi Collector/network, test SDK trong process với reader test hoặc exporter in-memory phù hợp với phiên bản.

Test synchronous counter:

1. Tạo `SdkMeterProvider` có test reader.
2. Lấy `Meter` từ provider đó.
3. Tạo counter và gọi `add(1)`.
4. Chủ động collect metrics.
5. Kiểm tra metric name, datapoint value và attributes.

Test observable gauge:

1. Tạo observable instrument với callback tăng một invocation counter trong test.
2. Gọi collection thủ công.
3. Xác nhận callback đã chạy.
4. Xác nhận callback đã gọi `record()` và datapoint xuất hiện.
5. Thử nhánh null/error/stale snapshot.

Các test reader như `InMemoryMetricReader` có thể có trong testing artifacts của OpenTelemetry Java SDK. Không đưa testing exporter vào production runtime chỉ để kiểm tra.

### 15.1. Phân biệt callback không chạy với callback không ghi

Trong test, giữ hai bằng chứng riêng:

- `callbackInvocationCount`: số lần callback được gọi.
- Datapoint value/attributes: kết quả callback đã ghi.

Nếu invocation count bằng zero, điều tra reader/collection trigger. Nếu invocation count tăng nhưng không có datapoint, điều tra callback logic, điều kiện return, exception và measurement record.

## 16. Kiểm tra Collector metrics pipeline sau khi SDK đã export

Nếu in-memory test reader có datapoint nhưng backend không có, chuyển sang kiểm tra đường export:

1. SDK có OTLP metric exporter không.
2. Exporter endpoint/protocol có đúng không.
3. Collector OTLP receiver có bật protocol tương ứng không.
4. Receiver có được tham chiếu trong `service.pipelines.metrics` không.
5. Processor có filter/drop datapoints hoặc xóa attributes không.
6. Exporter backend có gửi thành công và queue không bị đầy không.
7. Backend query có đúng metric name, Resource, temporality và time range không.

Ví dụ pipeline:

```yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
```

Khai báo receiver và exporter ở top-level chưa đủ; chúng phải được tham chiếu trong metrics pipeline. Pipeline traces hoặc logs không tự chuyển metrics.

## 17. Kiểm tra cấu hình Java agent/autoconfigure

Với Java agent hoặc SDK autoconfigure, kiểm tra các cấu hình hiệu lực:

| Cấu hình | Vai trò | Lỗi có thể gặp |
|---|---|---|
| `OTEL_METRICS_EXPORTER` | Chọn metrics exporter | Đặt `none` hoặc exporter không phù hợp |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint chung | Sai host/port/protocol |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Endpoint metrics riêng | Metrics bị gửi đến endpoint sai |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Chọn gRPC hoặc HTTP/protobuf | Không khớp receiver |
| `OTEL_METRIC_EXPORT_INTERVAL` | Chu kỳ periodic export nếu autoconfigure hỗ trợ | Đặt sai đơn vị hoặc bị code override |
| `OTEL_METRIC_EXPORT_TIMEOUT` | Giới hạn thời gian export nếu autoconfigure hỗ trợ | Timeout quá ngắn hoặc không có thời gian hoàn tất |

Tên property, đơn vị, default và precedence phụ thuộc Java SDK/agent version. Kiểm tra tài liệu phiên bản và startup logs. Nếu reader được tạo thủ công trong code, environment property autoconfigure có thể không điều khiển reader đó.

## 18. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Metric name không xuất hiện | Không ghi measurement, provider no-op hoặc không có reader | Kiểm tra code, MeterProvider và reader registration |
| Counter không tăng | Không gọi `add()` hoặc nhánh code không chạy | Kiểm tra call sites và điều kiện nghiệp vụ |
| Histogram không có sample | Không gọi `record()` hoặc instrument khác provider | Kiểm tra measurement và provider ownership |
| Observable callback không chạy | Reader chưa collection, chưa đăng ký hoặc pull scrape không diễn ra | Kiểm tra reader và collection trigger |
| Callback chạy nhưng không có datapoint | Không gọi `measurement.record()`, nhánh return hoặc exception | Kiểm tra callback logic và invocation count |
| Metric xuất hiện trễ | Periodic interval, batch/export hoặc backend indexing | Điều chỉnh time range và chờ đúng cadence |
| Gauge giữ giá trị cũ | Poller dừng hoặc snapshot stale | Thêm snapshot age và refresh error metrics |
| Chỉ thiếu một signal | Reader/exporter riêng của signal bị thiếu | Kiểm tra metrics exporter và metrics pipeline |
| Endpoint Prometheus có metric nhưng backend không có | Scrape target/pipeline hoặc pull interval sai | Kiểm tra target UP, path, port và Collector pipeline |
| Metric có nhưng query không tìm thấy | Sai name, attributes, temporality, Resource hoặc tenant | Tìm theo tên và khoảng thời gian rộng hơn |
| Metrics bị thiếu sau cardinality tăng | Cardinality limit hoặc attribute filter | Kiểm tra SDK limits/views và Collector processors |
| Test không có dữ liệu trước shutdown | Periodic interval chưa đến | Chủ động collect/forceFlush trong test |

## 19. Runbook khoanh vùng thiếu số đo

Thực hiện theo thứ tự:

1. Chọn một metric cụ thể, ghi lại instrument name/type, service và time range.
2. Xác nhận code thực sự gọi `add()`/`record()` hoặc observable callback được đăng ký.
3. Xác nhận instrument lấy từ MeterProvider đang được export.
4. Kiểm tra `MetricReader` đã được đăng ký và đúng loại push/pull.
5. Kiểm tra collection/export interval hoặc Prometheus scrape interval.
6. Với callback, đo invocation count, duration, exceptions và số lần `measurement.record()`.
7. Kiểm tra snapshot age, background poller và thread safety.
8. Kiểm tra View, aggregation, cardinality limit và attribute filters.
9. Trong test, chủ động collect/forceFlush để loại trừ độ trễ cadence.
10. Kiểm tra SDK exporter endpoint/protocol và Collector metrics receiver/pipeline.
11. Kiểm tra exporter queue/retry, backend ingest và query.
12. Ghi nhận boundary cuối cùng đã thấy datapoint và thay đổi từng lớp một.

Không giảm export interval ngay khi thấy metric trễ. Trước hết xác định trễ do reader cadence, callback, batch, exporter retry hay backend indexing.

## 20. Những điểm cần ghi nhớ

- Tạo instrument không đồng nghĩa đã ghi measurement; counter cần `add()`, histogram cần `record()`.
- `Meter` phải thuộc `MeterProvider` có reader/exporter đúng.
- `MetricReader` quyết định thời điểm collection; `MetricExporter` chuyển dữ liệu đến đích.
- `PeriodicMetricReader` push theo export interval; Prometheus pull theo scrape interval.
- Observable callback được gọi khi collection, không phải khi đăng ký và không phải cho từng request.
- Callback phải gọi `measurement.record()`; nhánh return hoặc exception có thể khiến lần collection không có datapoint.
- Callback bị block hoặc đọc snapshot cũ có thể làm metric chậm hoặc đóng băng.
- Không truy cập database/network/Kubernetes API trong callback; dùng background polling và snapshot.
- Kiểm tra callback concurrency, lifecycle và provider shutdown.
- Views, aggregation, cardinality limits, temporality và attribute filters có thể làm kết quả khác mong đợi.
- Dùng manual/test reader và forceFlush trong kiểm thử; không force flush trên mỗi request.
- Sau khi xác nhận SDK có datapoint, tiếp tục kiểm tra Collector metrics pipeline, exporter và backend query.
