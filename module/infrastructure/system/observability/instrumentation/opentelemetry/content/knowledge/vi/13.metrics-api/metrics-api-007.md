# ObservableCounter, ObservableUpDownCounter và ObservableGauge

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cơ chế asynchronous measurement và thời điểm callback được gọi.
- Phân biệt `ObservableCounter`, `ObservableUpDownCounter` và `ObservableGauge` theo semantics và aggregation.
- Chọn observable instrument phù hợp khi đọc số liệu tích lũy hoặc trạng thái hiện tại từ ứng dụng/thư viện.
- Khai báo observable instruments bằng OpenTelemetry Java API và gắn attributes có cardinality phù hợp.
- Viết callback nhanh, an toàn luồng và không làm thay đổi trạng thái nghiệp vụ.
- Tích hợp observable metrics vào Spring Boot, kiểm thử khi collection và quản lý vòng đời instrument.
- Chẩn đoán các lỗi như số đo giảm ngoài ý muốn, callback chậm, sai aggregation và metric bị trùng.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Metrics có thể được ghi đồng bộ ngay khi sự kiện xảy ra, hoặc được quan sát theo chu kỳ khi SDK thu thập dữ liệu.

Với synchronous instrument, mã ứng dụng gọi `add()` hoặc `record()` tại thời điểm có sự kiện. Với observable instrument, ứng dụng đăng ký callback; callback cung cấp số đo khi SDK thực hiện collection. Cách này phù hợp khi giá trị đã được một thư viện hoặc thành phần khác duy trì, ví dụ tổng số job đã xử lý, số request đang hoạt động hoặc dung lượng bộ nhớ hiện tại.

Ba observable instruments trong bài có semantics khác nhau: `ObservableCounter` biểu diễn tổng đơn điệu, `ObservableUpDownCounter` biểu diễn tổng có thể tăng hoặc giảm, còn `ObservableGauge` biểu diễn giá trị quan sát tại thời điểm collection. Chọn đúng instrument giúp backend tổng hợp và hiển thị dữ liệu chính xác.

## 1. Observable instrument là gì?

Observable instrument là metric instrument bất đồng bộ. Thay vì ghi một measurement tại mỗi sự kiện nghiệp vụ, ứng dụng đăng ký callback để đọc một hoặc nhiều giá trị khi SDK thu thập metrics.

Luồng hoạt động:

1. Ứng dụng lấy `Meter` từ OpenTelemetry.
2. Ứng dụng tạo observable instrument và đăng ký callback.
3. Metric reader yêu cầu SDK collect metrics theo chu kỳ hoặc theo yêu cầu.
4. SDK gọi callback đã đăng ký.
5. Callback đọc snapshot từ nguồn dữ liệu và gọi `measurement.record(...)`.
6. SDK tổng hợp measurement, áp dụng View/aggregation và chuyển dữ liệu qua exporter.

Callback được đăng ký một lần trong vòng đời instrument; không cần tạo lại instrument mỗi lần collection. Callback không phải scheduler nghiệp vụ và không nên dùng để thực hiện công việc nền.

### 1.1. Khi nào dùng observable instrument?

Dùng observable instrument khi:

- Một thư viện hoặc runtime đã duy trì giá trị hiện tại và ứng dụng chỉ cần đọc snapshot.
- Giá trị được cập nhật ở nơi khác, không có một sự kiện phù hợp để gọi `add()`/`record()`.
- Cần lấy số liệu tại thời điểm collection, ví dụ heap usage hoặc queue depth.
- Muốn tránh tạo một luồng cập nhật metrics riêng cho một giá trị vốn đã có sẵn.

Nếu ứng dụng kiểm soát trực tiếp từng sự kiện, synchronous instrument thường đơn giản hơn. Ví dụ, khi một đơn hàng được tạo, gọi `Counter.add(1)` ngay tại điểm nghiệp vụ thường rõ ràng hơn việc duy trì một biến tổng chỉ để callback đọc lại.

### 1.2. Callback được gọi khi collection

Callback thường được thực thi trong quá trình metric reader thu thập dữ liệu. Với `PeriodicMetricReader`, collection diễn ra theo interval cấu hình; với reader khác, thời điểm phụ thuộc cơ chế thu thập của reader.

Không giả định callback chạy đúng mỗi giây hoặc chạy trên request thread. Callback cũng không gắn với một request cụ thể. Vì vậy, không dựa vào `Span.current()` để gắn trace ID hoặc request ID vào observable measurement.

## 2. So sánh ba observable instruments

| Instrument | Kiểu dữ liệu tổng hợp | Đặc tính | Ví dụ phù hợp |
|---|---|---|---|
| `ObservableCounter` | Sum đơn điệu | Giá trị tích lũy chỉ tăng hoặc giữ nguyên trong cùng chuỗi số liệu. | Tổng job đã hoàn tất, tổng byte đã gửi. |
| `ObservableUpDownCounter` | Sum không đơn điệu | Giá trị tích lũy có thể tăng hoặc giảm. | Số request đang hoạt động, số session hiện tại. |
| `ObservableGauge` | Last value | Giá trị được quan sát tại thời điểm collection; không mang semantics cộng dồn. | Heap đang dùng, độ sâu queue tại một điểm đo, nhiệt độ. |

Điểm khác biệt quan trọng nằm ở aggregation, không chỉ ở việc số đo có thể tăng hay giảm. `ObservableUpDownCounter` vẫn là một dạng Sum; `ObservableGauge` dùng last-value aggregation. Điều này ảnh hưởng cách backend tổng hợp dữ liệu giữa các attribute set hoặc resource.

Trong Java API, các kiểu số được thể hiện bằng interface cụ thể như `ObservableLongCounter`, `ObservableDoubleCounter`, `ObservableLongUpDownCounter`, `ObservableDoubleUpDownCounter`, `ObservableLongGauge` và `ObservableDoubleGauge`. Chọn `Long` cho số đếm nguyên và `Double` cho đại lượng cần độ chính xác số thực.

## 3. ObservableCounter

`ObservableCounter` dùng để báo cáo một tổng tích lũy đơn điệu. Callback đọc tổng hiện tại từ nguồn dữ liệu và ghi giá trị đó vào measurement.

### 3.1. Semantics

- Giá trị được báo cáo không giảm trong cùng một chuỗi số liệu và cùng attribute set.
- Measurement phải là giá trị không âm và không giảm theo thời gian trong cùng chuỗi số liệu.
- SDK xử lý instrument như một monotonic sum.
- Callback báo cáo giá trị tích lũy hiện tại, không phải delta của một khoảng thời gian.
- Temporality khi export (cumulative hoặc delta) do metric reader/exporter và cấu hình SDK quyết định; không làm thay đổi semantics của giá trị callback.

Ví dụ phù hợp là tổng số job đã hoàn tất kể từ khi process bắt đầu. Mỗi job hoàn tất làm bộ đếm nguồn tăng; callback chỉ đọc tổng đó khi collection.

### 3.2. Khai báo bằng Java API

```java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongCounter;
import java.util.concurrent.atomic.LongAdder;

public final class JobMetrics {
    private final ObservableLongCounter completedJobs;

    public JobMetrics(Meter meter, LongAdder completedTotal) {
        this.completedJobs = meter.counterBuilder("app.jobs.completed")
            .ofLongs()
            .setDescription("Total number of completed jobs")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(completedTotal.sum()));
    }
}
```

`LongAdder` là nguồn đếm được cập nhật ở nơi job thực sự hoàn tất. Callback đọc `sum()` để báo cáo tổng hiện tại. Mã nghiệp vụ tăng `completedTotal` tại sự kiện hoàn tất; callback không tự tăng bộ đếm.

### 3.3. Không báo cáo delta như thể đó là tổng

Ví dụ sai là callback chỉ báo số job hoàn tất kể từ lần collection trước, trong khi instrument được khai báo là ObservableCounter. Giá trị sẽ có thể giảm về 0 sau mỗi lần đọc và vi phạm semantics monotonic.

Nếu nguồn chỉ cung cấp delta, hãy tích lũy delta thành tổng đơn điệu trước khi callback đọc. Nếu nghiệp vụ thực sự cần giá trị tăng/giảm, chọn `ObservableUpDownCounter` hoặc `ObservableGauge` theo semantics mong muốn.

### 3.4. Reset và restart

Một tổng có thể bắt đầu lại khi process khởi động lại. Resource của process/service và backend thường dùng thông tin resource cùng timestamp để nhận biết vòng đời mới hoặc reset của cumulative stream. Không tự reset bộ đếm trong khi cùng một process/resource vẫn đang báo cáo cùng metric stream.

## 4. ObservableUpDownCounter

`ObservableUpDownCounter` dùng cho tổng có thể tăng hoặc giảm. Callback đọc giá trị hiện tại từ nguồn dữ liệu; giá trị đó có thể thay đổi theo cả hai hướng.

### 4.1. Semantics

- Dữ liệu được tổng hợp như một non-monotonic Sum.
- Giá trị có thể tăng hoặc giảm giữa các lần collection.
- Callback báo cáo giá trị tổng hiện tại, không phải delta tăng/giảm kể từ lần collection trước.
- Thích hợp khi các phần giá trị có thể được cộng lại có ý nghĩa.
- Nếu chỉ cần hiển thị một giá trị quan sát riêng lẻ và không muốn tổng hợp theo phép cộng, `ObservableGauge` thường phù hợp hơn.

Ví dụ, số request đang hoạt động tăng khi request bắt đầu và giảm khi request kết thúc. Nếu ứng dụng đã có một biến đếm active request được cập nhật an toàn, callback có thể đọc snapshot của biến đó.

### 4.2. Khai báo bằng Java API

```java
import io.opentelemetry.api.metrics.ObservableLongUpDownCounter;
import java.util.concurrent.atomic.AtomicLong;

public final class RequestMetrics {
    private final ObservableLongUpDownCounter activeRequests;

    public RequestMetrics(Meter meter, AtomicLong activeRequestCount) {
        this.activeRequests = meter.upDownCounterBuilder("app.requests.active")
            .ofLongs()
            .setDescription("Number of requests currently active")
            .setUnit("{request}")
            .buildWithCallback(measurement ->
                measurement.record(activeRequestCount.get()));
    }
}
```

Biến `activeRequestCount` cần được tăng khi request bắt đầu và giảm trong `finally` khi request kết thúc. Callback chỉ đọc giá trị hiện tại. Nếu có nhiều luồng cập nhật, dùng atomic hoặc cơ chế đồng bộ phù hợp.

### 4.3. Khi nào không nên dùng ObservableUpDownCounter?

Nếu số liệu là một giá trị đơn lẻ như nhiệt độ CPU, heap usage hoặc độ sâu của một queue mà backend chỉ cần hiển thị giá trị mới nhất, `ObservableGauge` thường diễn đạt đúng hơn. Chỉ chọn UpDownCounter khi aggregation dạng Sum không đơn điệu có ý nghĩa với cách dữ liệu sẽ được nhóm và tổng hợp.

## 5. ObservableGauge

`ObservableGauge` dùng để quan sát một giá trị tại thời điểm collection. Nó không biểu diễn tổng tích lũy và không yêu cầu giá trị phải tăng hoặc giảm theo quy tắc của Counter.

### 5.1. Semantics

- Callback báo cáo giá trị hiện tại.
- Aggregation giữ last value cho mỗi tập attributes.
- Không cộng các giá trị theo thời gian như Counter hoặc Sum.
- Phù hợp với trạng thái, mức sử dụng hoặc phép đo tức thời.

Ví dụ: số byte heap đang sử dụng tại thời điểm collection, nhiệt độ cảm biến hoặc số entry của cache.

### 5.2. Khai báo bằng Java API

```java
import io.opentelemetry.api.metrics.ObservableLongGauge;

public final class CacheMetrics {
    private final ObservableLongGauge cacheEntries;

    public CacheMetrics(Meter meter, Cache cache) {
        this.cacheEntries = meter.gaugeBuilder("app.cache.entries")
            .ofLongs()
            .setDescription("Current number of entries in the cache")
            .setUnit("{entry}")
            .buildWithCallback(measurement ->
                measurement.record(cache.estimatedSize()));
    }
}
```

Ví dụ giả định `Cache.estimatedSize()` trả về snapshot nhanh, không thực hiện truy vấn mạng hoặc quét toàn bộ cache tốn kém. Nếu đọc giá trị cần khóa lâu hoặc gọi hệ thống bên ngoài, hãy duy trì snapshot ở một thành phần khác và để callback chỉ đọc snapshot đó.

### 5.3. Nhiều measurement với attributes

Một callback có thể báo cáo nhiều measurement, mỗi measurement gắn với một tập attributes khác nhau.

```java
private static final AttributeKey<String> REGION =
    AttributeKey.stringKey("app.cache.region");

ObservableLongGauge regionalEntries = meter.gaugeBuilder("app.cache.entries")
    .ofLongs()
    .setUnit("{entry}")
    .buildWithCallback(measurement -> {
        Map<String, Long> snapshot = cache.snapshotEntriesByRegion();
        snapshot.forEach((region, count) ->
            measurement.record(count, Attributes.of(REGION, region)));
    });
```

Tập giá trị của `region` cần được giới hạn và ổn định. Không tạo attribute theo cache key, user ID hoặc session ID vì sẽ làm cardinality tăng mạnh.

## 6. Chọn đúng instrument theo câu hỏi

Hãy bắt đầu từ ý nghĩa của dữ liệu và cách backend cần tổng hợp:

| Câu hỏi | Instrument nên cân nhắc | Lý do |
|---|---|---|
| Tổng số message đã xử lý từ khi process bắt đầu? | `ObservableCounter` | Tổng tích lũy đơn điệu được đọc từ nguồn hiện có. |
| Có bao nhiêu request đang chạy ngay lúc này? | `ObservableUpDownCounter` hoặc `ObservableGauge` | UpDownCounter nếu muốn non-monotonic sum có thể cộng; Gauge nếu cần last value của một trạng thái. |
| Heap đang dùng bao nhiêu byte tại thời điểm collect? | `ObservableGauge` | Đây là trạng thái hiện tại, không phải tổng tích lũy. |
| Tổng byte đã gửi đến thời điểm hiện tại? | `ObservableCounter` | Giá trị tích lũy chỉ tăng. |
| Tổng session đang mở trên nhiều worker cần được cộng lại? | `ObservableUpDownCounter` | Non-monotonic Sum có thể cộng các phần giá trị. |
| Nhiệt độ của từng node? | `ObservableGauge` | Last value theo node; cộng nhiệt độ không có ý nghĩa. |

Nếu ứng dụng tự nhận biết từng sự kiện, cân nhắc synchronous `Counter` hoặc `UpDownCounter`. Observable instrument phù hợp khi callback đọc trạng thái hoặc tổng đã được duy trì ở nơi khác.

## 7. Observable callback: nguyên tắc triển khai

Callback chạy trong đường collection metrics, vì vậy chất lượng callback ảnh hưởng trực tiếp đến độ trễ và độ ổn định của pipeline.

### 7.1. Callback phải nhanh và không chặn

Nên:

- Đọc `AtomicLong`, `LongAdder`, snapshot bất biến hoặc giá trị đã cache.
- Tính toán nhỏ, có giới hạn và dễ dự đoán.
- Trả về nhanh để không làm chậm collection của các instrument khác.
- Dùng API thread-safe khi nhiều thread cập nhật nguồn dữ liệu.

Tránh:

- Gọi database, HTTP API hoặc broker trong callback.
- Chờ lock lâu hoặc quét một collection rất lớn.
- Thực hiện retry/backoff trong callback.
- Ghi log cho từng measurement mỗi lần collection.
- Tạo instrument mới hoặc đăng ký callback mới trong callback hiện tại.

Nếu cần lấy số liệu từ hệ thống bên ngoài, hãy thu thập ở một tác vụ riêng và cập nhật snapshot thread-safe; callback chỉ đọc snapshot mới nhất.

### 7.2. Callback không nên thay đổi trạng thái nghiệp vụ

Collection có thể được kích hoạt nhiều lần và thời điểm không gắn với sự kiện nghiệp vụ. Callback không được làm tăng bộ đếm, xóa queue, reset cache hoặc thực hiện hành động nghiệp vụ. Callback chỉ quan sát và ghi measurement.

Ví dụ sai:

```java
meter.counterBuilder("app.jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long delta = completedSinceLastRead.getAndSet(0);
        measurement.record(delta);
    });
```

Đoạn mã trên vừa thay đổi nguồn dữ liệu vừa báo cáo delta qua ObservableCounter; nó có thể làm giá trị giảm ở lần collection tiếp theo. Hãy duy trì tổng tích lũy đơn điệu và đọc tổng đó trong callback, hoặc dùng instrument phù hợp với delta.

### 7.3. Xử lý thread safety

Metric collection và cập nhật nghiệp vụ có thể xảy ra đồng thời. Dùng `AtomicLong`, `LongAdder`, snapshot immutable hoặc cơ chế đồng bộ phù hợp. Không đọc một `HashMap` đang bị sửa đổi đồng thời nếu không có bảo đảm thread safety.

Với nhiều attribute set, tạo snapshot nhất quán trước khi lặp qua dữ liệu. Tránh giữ lock của ứng dụng trong suốt callback nếu thao tác collection có thể bị kéo dài.

### 7.4. Xử lý lỗi callback

Không để callback ném exception không được xử lý. Một lỗi đọc nguồn dữ liệu có thể khiến measurement của instrument bị thiếu ở lần collection đó và tạo log chẩn đoán từ SDK. Hãy xử lý lỗi tại nguồn, cung cấp snapshot hợp lệ gần nhất nếu chính sách cho phép, và theo dõi callback failure. Không báo một giá trị giả như `0` nếu `0` có ý nghĩa nghiệp vụ khác với “không đọc được”.

## 8. Attributes, cardinality và Resource

Observable instruments có thể báo cáo nhiều measurement theo attributes. Mỗi tổ hợp attribute có thể tạo một time series riêng ở backend.

Nên dùng attributes có tập giá trị nhỏ, ổn định:

- `app.cache.region`: `north`, `south`, `central`.
- `app.queue.name`: một danh sách queue được cấu hình trước.
- `app.worker.pool`: tên pool cố định.
- `app.result`: `success`, `failure`, `timeout`.

Tránh:

- User ID, email, session ID hoặc request ID.
- Cache key, message ID hoặc URL chứa giá trị động.
- Timestamp hoặc giá trị số liên tục làm attribute.
- Tạo attribute value mới cho mọi request.

Resource mô tả service/process như `service.name`, `service.version`, `deployment.environment.name`. Instrument attributes mô tả chiều phân loại của metric như region hoặc queue. Không lặp service identity vào từng measurement nếu Resource đã mang thông tin đó.

## 9. Tên metric, description và unit

Tên metric nên ổn định, mô tả đại lượng và tránh gắn thông tin thay đổi theo request. Description giải thích ý nghĩa, còn unit mô tả đơn vị đo.

| Metric | Unit gợi ý | Ý nghĩa |
|---|---|---|
| `app.jobs.completed` | `{job}` | Tổng số job đã hoàn tất. |
| `app.requests.active` | `{request}` | Số request hiện đang hoạt động. |
| `app.cache.entries` | `{entry}` | Số entry cache tại thời điểm collect. |
| `process.runtime.jvm.memory.used` | `By` | Dung lượng bộ nhớ đang dùng. |
| `app.queue.depth` | `{item}` | Số item đang nằm trong queue. |

Tên và unit cần nhất quán giữa các service. Không đổi cùng một metric từ Counter sang Gauge chỉ bằng cách đổi code ở một service trong khi các service khác vẫn phát cùng tên với semantics cũ.

## 10. Tích hợp vào Spring Boot

Trong Spring Boot, có thể đăng ký observable instruments trong một bean quản lý metrics. Bean giữ tham chiếu đến instrument để quản lý vòng đời; callback đọc từ thành phần nghiệp vụ hoặc snapshot thread-safe.

```java
@Component
public final class QueueMetrics {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(OpenTelemetry openTelemetry, QueueState queueState) {
        Meter meter = openTelemetry.getMeter("com.example.orders");

        this.queueDepth = meter.gaugeBuilder("app.queue.depth")
            .ofLongs()
            .setDescription("Current number of items waiting in the order queue")
            .setUnit("{item}")
            .buildWithCallback(measurement ->
                measurement.record(queueState.depthSnapshot()));
    }
}
```

Ví dụ giả định `OpenTelemetry` đã được cấu hình bởi Java agent, Spring Boot starter hoặc SDK bean; `QueueState.depthSnapshot()` trả về snapshot nhanh và thread-safe. Không tạo một `OpenTelemetrySdk` mới trong từng bean nếu ứng dụng đã có một provider dùng chung.

### 10.1. Quản lý vòng đời instrument

Observable instrument gắn callback với Meter/SDK. Giữ tham chiếu đến instrument trong bean sở hữu nó và quản lý lifecycle theo ứng dụng. Khi bean hoặc thành phần sở hữu bị hủy, đóng observable instrument nếu API/phiên bản đang dùng cung cấp thao tác `close()` để hủy đăng ký callback.

Không đăng ký lại cùng callback mỗi lần một request đến. Việc tạo instrument nên diễn ra một lần trong quá trình khởi tạo thành phần, không nằm trong controller hoặc business method.

### 10.2. Kết hợp với Java Agent và Micrometer

Java agent có thể tự thu thập các runtime metrics hoặc framework metrics đã được hỗ trợ. Spring Boot Actuator/Micrometer cũng có thể cung cấp meter riêng. Trước khi thêm observable instrument thủ công, kiểm tra metric đã được agent hoặc registry xuất chưa để tránh trùng tên hoặc trùng ý nghĩa.

Nếu ứng dụng dùng Micrometer làm API metrics chính, hãy xác định rõ registry/bridge nào export dữ liệu. OpenTelemetry Observable instruments thuộc OpenTelemetry Metrics API; không giả định mọi Micrometer registry tự động gọi callback của OTel SDK hoặc ngược lại.

## 11. Collection interval và metric reader

Callback được gọi khi reader collect metrics. Với `PeriodicMetricReader`, interval quyết định tần suất thu thập và export. Interval ngắn giúp quan sát thay đổi nhanh hơn nhưng làm tăng số lần callback, lượng điểm dữ liệu và tải exporter/backend.

Khi chọn interval:

- Cân nhắc tốc độ thay đổi của đại lượng.
- Đảm bảo callback hoàn tất nhanh hơn đáng kể so với khoảng thu thập.
- Tránh interval quá ngắn cho nguồn dữ liệu đắt đỏ.
- Đồng bộ interval với nhu cầu dashboard và cảnh báo.
- Theo dõi collection duration và export failures.

Không dùng observable instrument như một bộ đếm sự kiện chính xác theo từng mili giây. Nếu sự kiện có thể xảy ra và biến mất giữa hai lần collection, callback chỉ nhìn thấy snapshot tại thời điểm thu thập. Dùng synchronous Counter/UpDownCounter nếu cần ghi nhận từng sự kiện.

## 12. Kiểm thử observable instruments

Kiểm thử cần chủ động kích hoạt collection và kiểm tra MetricData được tạo từ callback.

### 12.1. In-memory metric reader

Có thể dùng `InMemoryMetricReader` trong artifact `opentelemetry-sdk-testing` để kiểm tra dữ liệu mà không cần Collector/backend.

Quy trình:

1. Tạo `InMemoryMetricReader` và đăng ký vào `SdkMeterProvider`.
2. Tạo Meter và observable instrument với callback đọc nguồn test.
3. Thay đổi nguồn dữ liệu trước collection.
4. Gọi thao tác collect của reader.
5. Kiểm tra metric name, type, unit, attributes và giá trị.
6. Thay đổi nguồn dữ liệu rồi collect lần nữa để xác minh semantics tăng/giảm/last value.

API đọc MetricData và tên method cụ thể cần khớp phiên bản SDK testing đang dùng. Không dựa vào một exporter OTLP thật cho unit test của callback.

### 12.2. Kiểm thử ObservableCounter

- Collection đầu báo cáo tổng tích lũy ban đầu.
- Sau khi tăng tổng nguồn, collection tiếp theo báo cáo giá trị không giảm.
- Callback không reset hoặc tiêu thụ delta từ nguồn.
- Với cùng attribute set, giá trị không giảm trong vòng đời stream.

### 12.3. Kiểm thử ObservableUpDownCounter

- Giá trị có thể tăng sau khi mở thêm request/session.
- Giá trị có thể giảm sau khi request/session kết thúc.
- Nguồn không âm nếu đại lượng nghiệp vụ không thể âm.
- Aggregation được backend xử lý như non-monotonic Sum.

### 12.4. Kiểm thử ObservableGauge

- Collection phản ánh snapshot mới nhất.
- Thay đổi giá trị không bị hiểu nhầm thành delta hoặc tổng tích lũy.
- Nhiều attribute set được ghi với key/value đúng.
- Callback không thực hiện I/O hoặc giữ lock lâu.

### 12.5. Kiểm thử concurrency và lifecycle

Chạy cập nhật nguồn đồng thời với collection để kiểm tra thread safety. Khởi tạo và hủy bean trong test để xác minh callback không bị đăng ký lặp hoặc tiếp tục truy cập thành phần đã đóng. Nếu instrument hỗ trợ `close()`, kiểm tra callback không còn được gọi sau khi hủy đăng ký.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| ObservableCounter giảm về 0 sau mỗi lần collect | Callback báo cáo delta hoặc reset nguồn. | Duy trì và đọc tổng tích lũy đơn điệu. |
| Giá trị active requests bị cộng sai | Chọn Gauge/UpDownCounter không phù hợp hoặc nguồn cập nhật thiếu cặp tăng/giảm. | Xác định aggregation mong muốn và cập nhật nguồn trong `finally`. |
| Gauge hiển thị tổng không hợp lý | Dùng last-value Gauge cho dữ liệu cần cộng qua nhiều nguồn. | Chọn ObservableUpDownCounter nếu non-monotonic Sum có ý nghĩa. |
| Collection chậm | Callback gọi I/O, lock lâu hoặc quét dữ liệu lớn. | Đọc snapshot thread-safe và tối ưu callback. |
| Metric có quá nhiều time series | Attribute chứa ID hoặc giá trị động. | Giới hạn attribute values và cardinality. |
| Metric xuất hiện hai lần | Agent, Micrometer và OTel SDK cùng instrument một đại lượng. | Xác định instrumentation owner và loại bỏ đăng ký trùng. |
| Không thấy measurement | Reader chưa collect, callback lỗi hoặc instrument chưa được đăng ký đúng. | Kiểm tra reader, callback lifecycle và log SDK. |
| Giá trị sai khi có nhiều thread | Nguồn không thread-safe hoặc snapshot không nhất quán. | Dùng AtomicLong/LongAdder hoặc snapshot đồng bộ. |
| Callback vẫn chạy sau khi component dừng | Callback chưa được deregister hoặc lifecycle không được quản lý. | Giữ instrument handle và đóng khi owner kết thúc nếu API hỗ trợ. |

## 14. Quy trình thiết kế observable metric

1. **Xác định đại lượng.** Đó là tổng tích lũy, tổng tăng/giảm hay giá trị hiện tại?
2. **Chọn instrument.** ObservableCounter cho monotonic sum; ObservableUpDownCounter cho non-monotonic sum; ObservableGauge cho last value.
3. **Xác định nguồn dữ liệu.** Tìm biến, snapshot hoặc API rẻ để đọc giá trị.
4. **Định nghĩa tên, unit và description.** Giữ schema ổn định giữa các service.
5. **Chọn attributes có cardinality thấp.** Không dùng ID duy nhất hoặc dữ liệu nhạy cảm.
6. **Đăng ký callback một lần.** Giữ handle và quản lý lifecycle của instrument.
7. **Làm callback nhanh và an toàn luồng.** Không I/O, không blocking và không thay đổi state nghiệp vụ.
8. **Chọn collection interval.** Cân bằng độ mới của dữ liệu với tải.
9. **Kiểm thử collection.** Xác minh semantics qua nhiều lần collect và khi có concurrency.
10. **Theo dõi vận hành.** Quan sát collection duration, callback failure, cardinality và export pipeline.

## 15. Những nhầm lẫn thường gặp

- **Observable callback chạy khi sự kiện nghiệp vụ xảy ra.** Callback chạy khi SDK collection; nó đọc snapshot ở thời điểm đó.
- **ObservableCounter callback báo delta.** ObservableCounter cần tổng tích lũy đơn điệu.
- **ObservableUpDownCounter và ObservableGauge giống nhau vì cả hai có thể giảm.** UpDownCounter là non-monotonic Sum; Gauge là last value.
- **Có thể dùng Gauge cho mọi giá trị hiện tại.** Chỉ dùng Gauge khi last-value semantics phù hợp; nếu cần cộng các giá trị giữa nhiều nguồn, cân nhắc UpDownCounter.
- **Callback có thể gọi database để lấy số liệu.** Callback nên đọc snapshot nhanh, không chặn collection.
- **Callback được gọi trên request thread.** Không có bảo đảm như vậy; không dựa vào request context hoặc current span.
- **Mỗi collection cần tạo lại instrument.** Instrument và callback được đăng ký trong vòng đời thành phần.
- **Observable instrument ghi nhận mọi sự kiện giữa hai lần collect.** Nó chỉ quan sát snapshot; dùng synchronous instrument nếu cần ghi từng sự kiện.
- **Giảm trace sampling cũng giảm observable metrics.** Trace sampler không điều khiển metrics pipeline.

## 16. Checklist tự đánh giá

- [ ] Tôi giải thích được asynchronous measurement và thời điểm callback chạy.
- [ ] Tôi phân biệt ObservableCounter, ObservableUpDownCounter và ObservableGauge.
- [ ] Tôi hiểu monotonic Sum, non-monotonic Sum và last-value aggregation.
- [ ] Tôi biết ObservableCounter callback phải báo cáo tổng tích lũy.
- [ ] Tôi chọn ObservableUpDownCounter khi cần non-monotonic Sum.
- [ ] Tôi chọn ObservableGauge khi cần last value.
- [ ] Callback nhanh, không blocking, không I/O và không thay đổi state nghiệp vụ.
- [ ] Nguồn dữ liệu thread-safe và snapshot nhất quán.
- [ ] Attributes có cardinality thấp và không chứa dữ liệu nhạy cảm.
- [ ] Instrument được đăng ký một lần và có lifecycle rõ ràng.
- [ ] Tôi kiểm thử bằng metric reader và nhiều lần collection.

## Kết luận

Observable instruments cho phép OpenTelemetry SDK đọc số liệu từ callback khi metric reader thực hiện collection. `ObservableCounter` báo cáo tổng tích lũy đơn điệu; `ObservableUpDownCounter` báo cáo tổng có thể tăng hoặc giảm; `ObservableGauge` báo cáo giá trị mới nhất tại thời điểm thu thập. Chọn instrument dựa trên semantics và aggregation mà backend cần, không chỉ dựa trên việc số đo có thể thay đổi. Callback cần nhanh, thread-safe, không I/O và chỉ đọc snapshot; việc cập nhật state vẫn thuộc về luồng nghiệp vụ. Khi instrument được đặt tên, gắn attributes, quản lý lifecycle và kiểm thử đúng cách, metrics có thể phản ánh trạng thái của ứng dụng Java/Spring Boot mà không làm chậm đường xử lý request.
