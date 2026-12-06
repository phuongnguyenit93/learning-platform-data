# Aggregation: sum, last value, histogram và các lựa chọn phù hợp

Trong OpenTelemetry Metrics, instrument ghi nhận các measurement, còn SDK aggregation quyết định cách những measurement đó được tổng hợp thành metric data point để xuất đi. Cùng một tập measurement có thể được biểu diễn thành tổng tích lũy, giá trị gần nhất hoặc phân bố theo các bucket. Chọn sai aggregation có thể làm dashboard cộng dồn sai, bỏ mất thông tin biến động hoặc tạo histogram không phù hợp với câu hỏi vận hành.

Trong ứng dụng Java/Spring Boot, các instrument như Counter, UpDownCounter, Histogram và ObservableGauge có ngữ nghĩa khác nhau. SDK thường chọn aggregation mặc định phù hợp với từng loại instrument, nhưng View cho phép thay đổi aggregation, chọn instrument cụ thể hoặc loại bỏ metric không cần xuất. Aggregation cũng cần được phân biệt với temporality: aggregation quyết định phép tổng hợp measurement, còn temporality xác định điểm dữ liệu biểu diễn khoảng thời gian hay toàn bộ thời gian tích lũy.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào Sum, LastValue, Histogram và các lựa chọn aggregation trong OpenTelemetry SDK. Mục tiêu là chọn cách tổng hợp phù hợp với ý nghĩa dữ liệu, kiểm soát cardinality, cấu hình View trong Java/Spring Boot và hiểu dữ liệu được MetricReader xuất qua OTLP đến Collector.

## 1. Measurement, aggregation và data point

Một instrument nhận measurement từ ứng dụng. SDK nhóm các measurement theo metric stream và tập thuộc tính (attribute set), sau đó áp dụng aggregation để tạo data point.

~~~mermaid
flowchart TD
    A["Instrument trong mã ứng dụng"] --> B["Measurements"]
    B --> C["Phân nhóm theo attributes"]
    C --> D["SDK Aggregation"]
    D --> E["Metric data points"]
    E --> F["MetricReader"]
    F --> G["OTLP Exporter"]
    G --> H["OpenTelemetry Collector"]
~~~

Ví dụ, một service ghi nhận thời lượng xử lý đơn hàng:

~~~java
processingDuration.record(0.18, Attributes.of(
    AttributeKey.stringKey("operation"), "validate"
));

processingDuration.record(0.42, Attributes.of(
    AttributeKey.stringKey("operation"), "validate"
));

processingDuration.record(0.31, Attributes.of(
    AttributeKey.stringKey("operation"), "persist"
));
~~~

SDK không nhất thiết xuất từng lần gọi `record()` như một sự kiện riêng. Với Histogram, nó tổng hợp các measurement theo thuộc tính thành số lượng quan sát, tổng, và các bucket. Với một Sum instrument, các giá trị được cộng dồn theo thuộc tính. Với LastValue, SDK giữ giá trị gần nhất được quan sát cho mỗi thuộc tính.

Các khái niệm cần phân biệt:

| Khái niệm | Vai trò |
|---|---|
| Instrument | API ứng dụng gọi để ghi measurement |
| Measurement | Giá trị được ghi tại một thời điểm |
| Attribute set | Nhóm chiều dữ liệu dùng để phân biệt các data point |
| Aggregation | Quy tắc tổng hợp measurement thành data point |
| MetricReader | Thu thập metric data từ SDK theo chu kỳ hoặc theo cơ chế reader |
| Exporter | Chuyển metric data đến Collector hoặc backend |
| Temporality | Cách data point biểu diễn khoảng đo: cumulative hay delta |

Aggregation là quyết định về ngữ nghĩa dữ liệu. Nó không chỉ là cách nén số liệu. Nếu dữ liệu là số request phát sinh, Sum có ý nghĩa; nếu dữ liệu là số worker đang hoạt động tại thời điểm quan sát, LastValue có ý nghĩa; nếu dữ liệu là thời lượng cần phân tích p95, Histogram thường phù hợp.

## 2. Sum aggregation

Sum aggregation cộng các measurement thuộc cùng metric stream và cùng attribute set. Đây là lựa chọn phù hợp với các đại lượng có thể cộng gộp như số request, số byte hoặc số tác vụ hoàn tất.

### 2.1 Counter và UpDownCounter

Counter là instrument đồng bộ, chỉ tăng hoặc ghi nhận giá trị không âm. Ví dụ:

~~~java
LongCounter requests = meter.counterBuilder("http.server.request.count")
    .setDescription("Number of completed HTTP requests")
    .setUnit("{request}")
    .build();

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
));
~~~

Các lần gọi add() với cùng tập thuộc tính được cộng thành Sum. Nếu có 50 request POST trên route /orders trong khoảng đo, data point thể hiện tổng 50 theo temporality mà reader sử dụng.

UpDownCounter cũng dùng Sum aggregation mặc định nhưng cho phép measurement dương hoặc âm. Nó phù hợp với đại lượng thay đổi theo hai chiều như số kết nối đang mở: mở kết nối cộng 1, đóng kết nối trừ 1. Đây là sum của các thay đổi, không phải LastValue của một snapshot.

~~~java
LongUpDownCounter activeConnections =
    meter.upDownCounterBuilder("db.client.connections.active")
        .setDescription("Current active database connections")
        .setUnit("{connection}")
        .build();

activeConnections.add(1);
activeConnections.add(-1);
~~~

Cần bảo đảm mỗi lần tăng/giảm phản ánh đúng sự kiện vòng đời. Nếu ứng dụng bỏ mất thao tác giảm, tổng tích lũy sẽ lệch khỏi số kết nối thực tế.

### 2.2 ObservableCounter và ObservableUpDownCounter

Các instrument quan sát bất đồng bộ nhận giá trị qua callback khi SDK thu thập metrics. ObservableCounter có ngữ nghĩa tăng đơn điệu; ObservableUpDownCounter cho phép giá trị quan sát thay đổi theo hai chiều. Cả hai thường được tổng hợp bằng Sum theo loại instrument.

Không nhầm callback trả về một giá trị quan sát với LastValue aggregation. ObservableCounter có thể được cộng dồn theo ngữ nghĩa counter, trong khi ObservableGauge thường dùng LastValue để phản ánh snapshot.

### 2.3 Khi nào không nên dùng Sum?

Không dùng Counter cho một giá trị có thể giảm như số thread đang chạy hoặc số kết nối hiện tại. Nếu cộng các snapshot 12, 14, 11, kết quả 37 không còn là số thread đang chạy. Dùng ObservableGauge hoặc một instrument phù hợp với snapshot.

Không dùng Sum để cộng thời lượng từng request nếu câu hỏi cần phân bố hoặc percentile. Sum duration có thể cho tổng thời gian xử lý, nhưng không cho biết p50, p95 hay mức biến thiên. Hãy dùng Histogram nếu cần phân bố.

## 3. LastValue aggregation

LastValue giữ lại measurement mới nhất cho mỗi attribute set trong lần collection. Nó phù hợp với giá trị mô tả trạng thái hoặc snapshot tại thời điểm thu thập, ví dụ số thread hiện tại, dung lượng heap đang dùng hoặc độ dài queue được quan sát.

### 3.1 ObservableGauge

ObservableGauge là instrument bất đồng bộ thường gắn với LastValue aggregation. Callback đọc snapshot từ nguồn trạng thái trong mỗi lần collection:

~~~java
meter.gaugeBuilder("jvm.worker.pool.active")
    .ofLongs()
    .setDescription("Number of active worker threads")
    .setUnit("{thread}")
    .buildWithCallback(measurement -> {
        measurement.record(
            workerPool.getActiveCount(),
            Attributes.of(
                AttributeKey.stringKey("pool.name"), "application"
            )
        );
    });
~~~

Callback được gọi trong quá trình collection, không phải ở mỗi request. Nó nên đọc trạng thái nhanh, không chặn thread collection và không thực hiện I/O chậm. Với mỗi attribute set, hãy phát một snapshot rõ ràng trong một lần collection; tránh ghi nhiều giá trị mâu thuẫn cho cùng một tập thuộc tính.

### 3.2 LastValue không phải giá trị trung bình

Giả sử một ObservableGauge quan sát lần lượt 10, 15 và 12 trong các lần collection liên tiếp. LastValue ở lần collection cuối thể hiện giá trị mới nhất là 12. Nó không phải:

- Tổng: 37.
- Trung bình: 12,33.
- Giá trị lớn nhất: 15.

Nếu cần trung bình hoặc phân bố các giá trị trong chu kỳ, hãy chọn aggregation/instrument khác hoặc xử lý ở backend theo dữ liệu phù hợp. LastValue chỉ trả lời “giá trị được quan sát gần nhất là bao nhiêu?”.

### 3.3 Giới hạn diễn giải snapshot

Một gauge có thể được thu thập theo chu kỳ. Nếu giá trị thay đổi giữa hai lần collection, backend chỉ thấy snapshot tại các thời điểm lấy mẫu. Nó không ghi lại mọi trạng thái trung gian. Vì vậy, LastValue thích hợp cho dashboard trạng thái hiện tại, nhưng không đủ để tính mọi đỉnh ngắn hạn nếu chu kỳ collection quá thưa.

Nếu cần theo dõi đỉnh hoặc biến thiên trong một khoảng, cân nhắc Histogram, metric chuyên biệt hoặc ghi nhận sự kiện theo một thiết kế khác.

## 4. Histogram aggregation

Histogram tổng hợp nhiều measurement thành phân bố. Đây là lựa chọn quan trọng cho latency, kích thước payload, thời gian xử lý hoặc các đại lượng liên tục cần phân tích percentile.

Một explicit bucket histogram thường cung cấp:

- Count: số measurement đã ghi.
- Sum: tổng các measurement.
- Bucket counts: số measurement nằm trong từng khoảng.
- Có thể có min/max nếu SDK và định dạng xuất hỗ trợ.

Ví dụ ghi thời lượng xử lý:

~~~java
DoubleHistogram requestDuration =
    meter.histogramBuilder("orders.request.duration")
        .setDescription("Duration of order request processing")
        .setUnit("s")
        .build();

requestDuration.record(0.12);
requestDuration.record(0.38);
requestDuration.record(1.25);
requestDuration.record(2.40);
~~~

SDK nhóm các giá trị theo bucket. Backend có thể sử dụng bucket counts để ước lượng percentile hoặc so sánh phân bố. Histogram không giữ lại từng measurement gốc như một danh sách event.

### 4.1 Explicit bucket histogram

Explicit bucket histogram dùng các ranh giới bucket do cấu hình xác định. Ví dụ:

~~~text
Boundaries: 0.1, 0.25, 0.5, 1, 2.5, 5 seconds

Bucket:
  <= 0.1
  > 0.1 and <= 0.25
  > 0.25 and <= 0.5
  > 0.5 and <= 1
  > 1 and <= 2.5
  > 2.5 and <= 5
  > 5
~~~

Các bucket cần phù hợp với ngưỡng vận hành. Với API có SLO latency 300 ms và 1 giây, ranh giới bucket nên đủ chi tiết quanh các ngưỡng đó. Nếu tất cả request đều nằm trong một bucket rộng, histogram sẽ không đủ độ phân giải để phân tích p95 gần ngưỡng.

### 4.2 Đọc histogram đúng cách

Giả sử một chu kỳ có 100 request và bucket cumulative cho biết:

| Ranh giới | Số request <= ranh giới |
|---|---:|
| 100 ms | 20 |
| 250 ms | 65 |
| 500 ms | 90 |
| 1 s | 98 |
| 2 s | 100 |

Ta biết 65 request hoàn tất không quá 250 ms, 90 request không quá 500 ms. Percentile có thể được ước lượng từ bucket, nhưng độ chính xác phụ thuộc độ rộng bucket và phương pháp nội suy của backend. Không thể suy ra latency chính xác của từng request chỉ từ bucket counts.

### 4.3 Chọn ranh giới bucket theo SLO

Nên chọn ranh giới bucket dựa trên:

- SLO và ngưỡng cảnh báo thực tế.
- Phạm vi latency thường gặp và phần đuôi.
- Độ phân giải cần thiết cho p50/p95/p99.
- Số bucket và chi phí lưu trữ.
- Khả năng tổng hợp histogram giữa nhiều instance.

Không chọn quá ít bucket khiến mất độ phân giải; cũng không chọn hàng trăm bucket cho mọi metric nếu backend và nhu cầu phân tích không cần. Ranh giới cần nhất quán giữa các service/instance để dữ liệu có thể được gộp đúng.

## 5. ExponentialHistogram và các lựa chọn histogram khác

Ngoài explicit buckets, SDK có thể hỗ trợ Base2 Exponential Histogram. Loại histogram này sử dụng bucket theo thang lũy thừa cơ số 2 và scale để điều chỉnh độ phân giải. Nó có thể biểu diễn dải giá trị rộng với cấu trúc bucket thích nghi hơn, hữu ích khi latency hoặc kích thước có phạm vi biến thiên lớn.

Đặc điểm khái quát:

| Loại | Cách biểu diễn | Ưu điểm | Cân nhắc |
|---|---|---|---|
| Explicit bucket histogram | Ranh giới cố định do cấu hình | Dễ hiểu, phù hợp SLO cụ thể, tương thích rộng | Chọn boundary trước; nhiều bucket làm tăng kích thước |
| Base2 Exponential Histogram | Bucket theo thang lũy thừa và scale | Biểu diễn dải giá trị rộng linh hoạt | Backend/exporter phải hỗ trợ và diễn giải đúng |
| LastValue | Một giá trị gần nhất | Tốt cho snapshot | Không biểu diễn phân bố |
| Sum | Tổng measurement | Tốt cho đếm hoặc thay đổi cộng gộp | Không giữ phân bố |

Không phải mọi backend hoặc đường export đều hỗ trợ mọi loại histogram giống nhau. Trước khi chọn ExponentialHistogram, xác minh SDK, OTLP pipeline, Collector processors và backend đều hỗ trợ loại dữ liệu đó. Nếu cần tương thích rộng hoặc bucket gắn trực tiếp với SLO, explicit bucket histogram thường dễ vận hành hơn.

## 6. Default aggregation và cách SDK chọn mặc định

SDK có thể chọn aggregation mặc định dựa trên loại instrument. Mục đích là giữ ngữ nghĩa hợp lý mà ứng dụng không phải cấu hình từng metric.

Bảng định hướng thường gặp:

| Instrument | Aggregation mặc định thường dùng | Ý nghĩa |
|---|---|---|
| Counter | Sum | Cộng số lần/số lượng tăng đơn điệu |
| UpDownCounter | Sum | Cộng các thay đổi dương/âm |
| ObservableCounter | Sum | Tổng giá trị quan sát đơn điệu |
| ObservableUpDownCounter | Sum | Tổng giá trị quan sát có thể tăng/giảm |
| ObservableGauge | LastValue | Snapshot mới nhất |
| Histogram | Explicit bucket histogram | Phân bố measurement |

Default aggregation là điểm bắt đầu, không phải yêu cầu mọi metric phải dùng mặc định. View có thể thay đổi aggregation cho một metric cụ thể khi cần, nhưng phải giữ đúng ý nghĩa của dữ liệu.

Ví dụ, đổi một Histogram latency thành LastValue sẽ làm mất phân bố trong chu kỳ. Đổi ObservableGauge snapshot thành Sum sẽ cộng các snapshot và tạo ra một con số không có ý nghĩa. Cấu hình View nên dựa trên semantics của instrument và câu hỏi vận hành.

## 7. Cấu hình View để chọn aggregation trong Java SDK

View cho phép chọn các instrument phù hợp và định nghĩa aggregation cho metric stream. Có thể dùng View để đặt tên/description phù hợp, giới hạn attribute hoặc chọn aggregation khác với mặc định.

Ví dụ minh họa cấu hình explicit bucket histogram cho một instrument cụ thể:

~~~java
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;

InstrumentSelector selector = InstrumentSelector.builder()
    .setName("orders.request.duration")
    .build();

View latencyView = View.builder()
    .setAggregation(Aggregation.explicitBucketHistogram())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, latencyView)
    .build();
~~~

Cấu hình cụ thể và các overload của Aggregation có thể thay đổi theo phiên bản OpenTelemetry Java SDK. Hãy dùng BOM để đồng bộ phiên bản và đối chiếu API của artifact đã chọn. View áp dụng cho metric stream khớp selector; selector càng cụ thể thì phạm vi thay đổi càng dễ kiểm soát.

### 7.1 Chọn aggregation cho metric cụ thể

Ví dụ, một ObservableGauge cần giữ snapshot gần nhất, còn counter giữ Sum mặc định. Nếu muốn chủ động khai báo LastValue:

~~~java
InstrumentSelector queueSelector = InstrumentSelector.builder()
    .setName("messaging.queue.depth")
    .build();

View queueView = View.builder()
    .setAggregation(Aggregation.lastValue())
    .build();
~~~

Đối với metric không cần xuất, SDK có thể dùng Drop aggregation thông qua View. Đây là cách kiểm soát metric stream ở SDK; cần thận trọng vì metric bị drop sẽ không đến Collector để xử lý tiếp.

~~~java
InstrumentSelector noisySelector = InstrumentSelector.builder()
    .setName("debug.internal.measurement")
    .build();

View dropView = View.builder()
    .setAggregation(Aggregation.drop())
    .build();
~~~

Chỉ drop metric khi đã xác nhận nó không cần cho vận hành, alert hoặc điều tra. Nếu muốn giữ metric nhưng giảm dimensions, ưu tiên cấu hình attribute filter hoặc thiết kế instrument gọn hơn thay vì drop toàn bộ.

### 7.2 InstrumentSelector và phạm vi View

Một View có thể chọn theo tên instrument và các tiêu chí hỗ trợ khác như loại, unit hoặc instrumentation scope tùy phiên bản SDK. Tránh tạo nhiều View chồng lấn cho cùng một metric mà không hiểu cách SDK tạo các metric stream tương ứng.

Đặt tên metric ổn định và có unit rõ ràng. Không tạo tên metric động theo tenant, request hoặc ID; dùng attributes hữu hạn để phân loại.

## 8. Attribute sets, cardinality và aggregation

Aggregation được tính riêng theo attribute set. Nếu một Counter ghi cùng metric name nhưng các attributes khác nhau, SDK tạo các data point riêng cho từng tổ hợp thuộc tính.

Ví dụ:

~~~java
requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders"
));

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
));
~~~

Hai tập thuộc tính khác nhau tạo hai chuỗi data point riêng. Điều này hữu ích khi phân tích theo method hoặc route template.

Nếu thêm `user.id`, `order.id`, `request.id` hoặc URL đầy đủ có ID vào metric attributes, số tổ hợp có thể tăng rất nhanh. Cardinality cao làm tăng bộ nhớ SDK, payload export và chi phí backend. Hãy dùng route template thay URL cụ thể, nhóm status thành lớp hữu hạn và tránh ID duy nhất cho từng request.

### 8.1 Cardinality limit và overflow

SDK có thể áp dụng giới hạn cardinality cho metric stream. Khi số attribute set vượt giới hạn, một số measurement có thể được gộp vào overflow aggregation point thay vì tạo data point riêng cho từng tổ hợp. Hành vi và cách biểu diễn overflow phụ thuộc phiên bản SDK/spec implementation.

Giới hạn cardinality là hàng rào bảo vệ tài nguyên, không phải giải pháp thay thế cho thiết kế attributes tốt. Nếu dashboard cần phân tích theo dimensions có ý nghĩa, hãy chọn dimensions hữu hạn ngay từ đầu và theo dõi metric về overflow/dropped measurements nếu SDK cung cấp.

### 8.2 Attribute filter trong View

View có thể giới hạn các attributes được giữ lại cho metric stream. Điều này giúp bỏ các dimension không cần thiết, giảm cardinality và giảm dữ liệu xuất. Khi filter, cần bảo đảm không loại bỏ dimension cần cho alert hoặc phân tích.

Không nên đưa dữ liệu nhạy cảm vào metric attributes rồi trông chờ View loại bỏ sau cùng. Dữ liệu có thể đã tồn tại trong SDK hoặc pipeline trước khi View được áp dụng; tốt nhất là không ghi nó ngay từ instrument.

## 9. Aggregation khác temporality

Aggregation và temporality thường bị nhầm vì cả hai ảnh hưởng đến hình dạng metric data được xuất.

- **Aggregation**: cách measurement được tổng hợp, ví dụ Sum, LastValue, Histogram.
- **Temporality**: cách điểm dữ liệu biểu diễn thời gian, ví dụ cumulative hoặc delta.

Một Sum aggregation có thể được xuất với cumulative temporality hoặc delta temporality tùy MetricReader/exporter và cấu hình. Aggregation vẫn là Sum; temporality thay đổi phạm vi giá trị được báo cáo.

### 9.1 Cumulative temporality

Với cumulative temporality, data point thường thể hiện tổng kể từ thời điểm bắt đầu collection series hoặc reset tương ứng. Counter có thể tăng dần qua các lần export. Backend cần xử lý reset và start time đúng cách.

### 9.2 Delta temporality

Với delta temporality, data point thể hiện phần thay đổi trong một khoảng collection. Sau khi export, chu kỳ tiếp theo báo phần mới phát sinh. Backend cần cộng các delta nếu muốn có tổng theo thời gian.

Ví dụ minh họa với Counter:

| Chu kỳ | Measurement mới | Delta | Cumulative |
|---|---:|---:|---:|
| 1 | 5 | 5 | 5 |
| 2 | 3 | 3 | 8 |
| 3 | 4 | 4 | 12 |

Không cộng cumulative 5 + 8 + 12 thành 25; cumulative ở chu kỳ 3 đã bao gồm các chu kỳ trước. Ngược lại, nếu nhận delta 5, 3, 4, có thể cộng để được 12 trong toàn cửa sổ.

Temporality cần tương thích giữa exporter, Collector và backend. Khi điều tra số liệu bị nhân đôi hoặc reset, kiểm tra temporality và cách backend xử lý trước khi kết luận aggregation sai.

## 10. MetricReader và exporter: thu thập rồi mới xuất

SDK aggregation tạo metric data point trong pipeline. MetricReader quyết định thời điểm thu thập và cách dữ liệu được đọc; exporter gửi dữ liệu ra ngoài. Hai thành phần này không phải aggregation.

Ví dụ cấu hình PeriodicMetricReader và OTLP exporter:

~~~java
import java.time.Duration;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();
~~~

Trong cấu hình đầy đủ, gắn Resource vào MeterProvider và đăng ký View trước khi build. PeriodicMetricReader thu thập theo chu kỳ; OTLP exporter chuyển metric data đến Collector. Collector có thể xử lý tiếp bằng processor và gửi tới backend.

Một chu kỳ 30 giây là ví dụ. Chu kỳ ngắn làm metric mới xuất hiện nhanh hơn nhưng tăng tần suất export; chu kỳ dài giảm overhead nhưng tăng độ trễ quan sát. Chọn chu kỳ theo yêu cầu alert, tải và năng lực backend.

## 11. Tích hợp aggregation với Spring Boot

MeterProvider thường được quản lý như singleton bean trong ứng dụng. View và MetricReader cần được cấu hình trước khi provider được build; sau khi provider chạy, không nên tạo provider mới cho từng request.

~~~java
@Configuration
public class MetricsConfiguration {
    @Bean(destroyMethod = "close")
    SdkMeterProvider meterProvider(Resource resource) {
        OtlpGrpcMetricExporter exporter =
            OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        PeriodicMetricReader reader =
            PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .build();

        InstrumentSelector selector = InstrumentSelector.builder()
            .setName("orders.request.duration")
            .build();

        View view = View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram())
            .build();

        return SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(reader)
            .registerView(selector, view)
            .build();
    }
}
~~~

Các import và factory Resource được lược bỏ để tập trung vào cấu hình metrics. Spring gọi close() khi context dừng, giúp provider và reader giải phóng tài nguyên, flush dữ liệu còn chờ theo khả năng của implementation.

Service nghiệp vụ nhận Meter hoặc instrument qua constructor injection. Không tạo MeterProvider riêng trong từng service hoặc từng request; việc đó làm metric stream bị phân tán và tăng chi phí.

## 12. Chọn aggregation theo câu hỏi vận hành

| Câu hỏi | Instrument/aggregation phù hợp | Vì sao |
|---|---|---|
| Có bao nhiêu request đã hoàn tất? | Counter + Sum | Đếm sự kiện cộng gộp |
| Số kết nối đang mở thay đổi ra sao? | UpDownCounter + Sum hoặc ObservableGauge + LastValue | Có thể biểu diễn thay đổi hoặc trạng thái snapshot |
| Độ sâu queue hiện tại là bao nhiêu? | ObservableGauge + LastValue | Cần snapshot mới nhất |
| Latency request có phân bố thế nào? | Histogram | Cần count, buckets và percentile |
| Payload size phân bố ra sao? | Histogram | Cần quan sát dải giá trị |
| Heap đang dùng hiện tại bao nhiêu? | ObservableGauge + LastValue | Giá trị snapshot |
| Tổng byte gửi trong khoảng đo? | Counter + Sum | Đại lượng cộng gộp đơn điệu |
| Một metric nội bộ không còn cần? | View + Drop | Không xuất metric stream đó |

Trước khi chọn aggregation, hãy hỏi:

1. Measurement là sự kiện tăng dần, thay đổi hai chiều, snapshot hay quan sát phân bố?
2. Cần tổng, giá trị hiện tại, hay percentile?
3. Có cần phân nhóm theo attributes nào?
4. Số tổ hợp attributes có thể tăng đến mức nào?
5. Backend có hỗ trợ aggregation/histogram format đã chọn không?
6. Temporality của reader/exporter có phù hợp với backend không?
7. View có làm mất dimension hoặc metric cần cho alert không?

## 13. Kiểm thử aggregation và chẩn đoán

Có thể kiểm thử metrics bằng reader/exporter in-memory trong SDK testing artifact, không cần backend production. Kiểm tra loại aggregation và kết quả sau collection thay vì chỉ xác nhận instrument được tạo thành công.

Một bộ kiểm thử nên xác minh:

- Counter với nhiều lần add tạo Sum đúng theo attribute set.
- UpDownCounter cộng đúng cả giá trị dương và âm.
- ObservableGauge phản ánh snapshot mới nhất.
- Histogram có count, sum và bucket counts đúng.
- View selector chỉ áp dụng cho metric stream dự kiến.
- Drop aggregation loại đúng stream được chọn.
- Attribute filter và cardinality limit không làm mất dimension quan trọng.
- Reader/exporter sử dụng temporality mà backend mong đợi.

Bảng chẩn đoán:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Counter bị cộng hai lần | Backend cộng cumulative như delta hoặc ingest trùng | Kiểm tra temporality, start time và export retries |
| Gauge hiển thị tổng tăng dần | Dùng Sum cho dữ liệu snapshot | Chọn LastValue hoặc instrument gauge phù hợp |
| Histogram không có p95 | Backend không nhận histogram đúng hoặc query sai | Kiểm tra metric type, buckets và backend support |
| p95 quá thô | Bucket boundaries quá rộng | Điều chỉnh boundaries theo SLO |
| Metric stream biến mất | View không khớp selector hoặc dùng Drop | Kiểm tra selector, View và metric name |
| SDK dùng nhiều bộ nhớ | Cardinality cao hoặc quá nhiều attribute sets | Giảm dimensions, đặt giới hạn và theo dõi overflow |
| Metric giữa các service không gộp được | Unit, name hoặc bucket boundaries không nhất quán | Chuẩn hóa semantic conventions và View |
| Metric đến chậm | Collection interval quá dài hoặc export bị nghẽn | Kiểm tra reader interval, queue và Collector |

## 14. Quy trình cấu hình aggregation cho một metric mới

Khi thêm metric vào Spring Boot:

1. Định nghĩa câu hỏi vận hành cần trả lời.
2. Chọn instrument có ngữ nghĩa phù hợp: Counter, UpDownCounter, ObservableGauge hoặc Histogram.
3. Chọn aggregation mặc định hoặc tạo View khi cần thay đổi.
4. Chọn attributes có cardinality hữu hạn và không chứa dữ liệu nhạy cảm.
5. Với Histogram, xác định bucket boundaries hoặc exponential format theo SLO và backend support.
6. Gắn Resource thống nhất vào MeterProvider.
7. Đăng ký MetricReader và exporter với temporality phù hợp.
8. Kiểm thử kết quả aggregation và attribute sets.
9. Xác minh dữ liệu tại Collector và backend.
10. Theo dõi cardinality, export errors và độ trễ collection trong production.

Aggregation quyết định cách measurement trở thành metric data point. Sum phù hợp với đại lượng cộng gộp, LastValue phù hợp với snapshot, Histogram phù hợp với phân bố, còn ExponentialHistogram hữu ích khi cần biểu diễn dải giá trị rộng. Khi chọn aggregation đúng ngữ nghĩa, cấu hình View có phạm vi rõ ràng và kiểm soát cardinality/temporality, metrics của Java/Spring Boot sẽ cung cấp số liệu tin cậy cho dashboard, alert và phân tích vận hành.
