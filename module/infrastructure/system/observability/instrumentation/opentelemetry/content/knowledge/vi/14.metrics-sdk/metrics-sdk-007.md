# Temporality tích lũy (cumulative) và theo khoảng (delta)

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích temporality và vai trò của start timestamp/end timestamp trong metric data point.
- Phân biệt cumulative temporality với delta temporality bằng dữ liệu Counter, UpDownCounter và Histogram.
- Hiểu vì sao Gauge không dùng phép cộng dồn theo temporality như Sum hoặc Histogram.
- Chuyển đổi delta sang cumulative hoặc cumulative sang delta và nhận biết yêu cầu giữ state.
- Cấu hình temporality preference trong OpenTelemetry Java SDK/OTLP exporter.
- Đánh giá khả năng tương thích của Collector và backend, đồng thời xử lý reset, gap, duplicate và out-of-order data.
- Kiểm thử metric stream để tránh đếm thiếu hoặc đếm trùng khi thay đổi temporality.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Trong Metrics SDK, instrument xác định loại phép đo như Counter, UpDownCounter hoặc Histogram; aggregation xác định cách gom các measurement; temporality xác định mỗi data point biểu diễn dữ liệu tích lũy từ đầu chuỗi hay chỉ phần phát sinh trong một khoảng thời gian.

Hai cách biểu diễn phổ biến là **cumulative** và **delta**. Cùng một Counter có thể được biểu diễn theo một trong hai cách mà không thay đổi ý nghĩa nghiệp vụ của instrument. Tuy nhiên, backend phải hiểu temporality để tính tổng, tốc độ và biểu đồ chính xác. Nếu nhầm delta là cumulative hoặc ngược lại, hệ thống có thể đếm trùng, tạo giá trị giảm bất thường hoặc tính rate sai.

## 1. Temporality là gì?

Temporality mô tả khoảng thời gian mà một metric data point đại diện. Với các aggregation dạng Sum hoặc Histogram, data point thường có:

- **Start timestamp:** thời điểm bắt đầu của khoảng dữ liệu hoặc của chuỗi tích lũy.
- **Time/End timestamp:** thời điểm kết thúc của khoảng dữ liệu được báo cáo.
- **Value/Aggregation:** số liệu được tổng hợp trong khoảng đó.

Temporality trả lời câu hỏi: “Giá trị này là tổng kể từ khi chuỗi bắt đầu, hay chỉ là phần phát sinh kể từ lần báo cáo trước?”

### 1.1. Metric stream identity

Để hiểu một chuỗi số liệu, không thể chỉ nhìn tên metric. Một stream được nhận diện bởi các đặc điểm như:

- Resource attributes, ví dụ `service.name`, `service.instance.id` và môi trường triển khai.
- Instrumentation scope (tên/version của thư viện instrumentation).
- Metric name, description, unit và loại instrument/aggregation.
- Attribute set của data point.

Hai data point chỉ nên được so sánh hoặc cộng dồn khi chúng thuộc cùng một metric stream theo các thuộc tính nhận diện phù hợp. Ví dụ, `app.orders.created` với `region=west` là một stream khác với cùng metric có `region=east`. Không trộn dữ liệu của hai service instance hoặc hai attribute set khi tính delta.

### 1.2. Temporality không phải collection interval

Collection interval là tần suất SDK đọc hoặc export metrics, ví dụ 10 giây. Temporality là cách diễn giải dữ liệu giữa các lần collection. Hai reader có cùng interval vẫn có thể xuất một reader theo cumulative và reader khác theo delta.

Temporality cũng không phải sampling. Sampling quyết định có ghi trace hay không; temporality mô tả khoảng thời gian của metric data point.

## 2. Cumulative temporality

Với cumulative temporality, mỗi data point biểu diễn tổng hợp kể từ start timestamp của chuỗi cho đến end timestamp hiện tại. Start timestamp thường được giữ ổn định trong vòng đời chuỗi, cho đến khi có reset hoặc bắt đầu một chuỗi mới. Nó biểu thị thời điểm sớm nhất mà measurement của stream có thể bắt đầu được ghi nhận; thường gần thời điểm process hoặc SDK khởi tạo stream, nhưng không nên mặc định luôn bằng thời điểm process start.

Ví dụ Counter đếm số đơn hàng được tạo:

| Thời điểm | Số đơn mới trong khoảng | Cumulative value |
|---|---:|---:|
| 10:00:10 | 100 | 100 |
| 10:00:20 | 20 | 120 |
| 10:00:30 | 25 | 145 |

Data point cumulative lần lượt là 100, 120 và 145. Mỗi điểm bao gồm toàn bộ số đơn kể từ lúc chuỗi bắt đầu, không chỉ số đơn trong 10 giây gần nhất.

### 2.1. Ưu điểm

- Mỗi data point tự mang tổng từ đầu chuỗi, thuận tiện cho backend lưu trữ và truy vấn giá trị tích lũy.
- Nếu mất một lần export ở giữa, điểm cumulative tiếp theo vẫn chứa tổng mới nhất.
- Backend có thể phát hiện reset khi start timestamp thay đổi hoặc cumulative value của monotonic sum giảm theo quy tắc reset.
- Phù hợp với hệ thống và giao thức quen xử lý counter tích lũy.

### 2.2. Hạn chế

- Mỗi lần export lặp lại tổng đã tích lũy, dù chỉ có một lượng nhỏ sự kiện mới.
- Backend phải hiểu start timestamp và reset để không diễn giải sai khi process khởi động lại.
- Với nhiều stream và tần suất export cao, dữ liệu lặp lại có thể làm tăng lượng byte truyền.

### 2.3. Cumulative Counter và UpDownCounter

Với Counter monotonic, cumulative value không giảm trong cùng chuỗi trước khi reset. Với UpDownCounter non-monotonic, cumulative value có thể tăng hoặc giảm vì đại lượng được phép thay đổi theo hai hướng.

Ví dụ số request đang hoạt động:

| Thời điểm | Thay đổi trong khoảng | Cumulative value |
|---|---:|---:|
| 10:00:10 | +12 | 12 |
| 10:00:20 | -3 | 9 |
| 10:00:30 | +6 | 15 |

Giá trị 12, 9, 15 là tổng trạng thái tích lũy theo semantics UpDownCounter. Việc giảm từ 12 xuống 9 không phải reset; đó là hành vi hợp lệ của một sum không đơn điệu.

## 3. Delta temporality

Với delta temporality, mỗi data point chỉ biểu diễn phần measurement phát sinh trong một khoảng không chồng lấn. Các khoảng thường được hiểu là `(start, end]`: không bao gồm thời điểm bắt đầu và bao gồm thời điểm kết thúc. Với một stream liên tục, start timestamp của điểm tiếp theo khớp end timestamp của điểm trước; nếu không, có thể tồn tại gap hoặc reset cần được nhận diện. Start timestamp của điểm là ranh giới bắt đầu khoảng đó; end timestamp là thời điểm kết thúc khoảng.

Với cùng ví dụ Counter:

| Khoảng | Số đơn mới trong khoảng | Delta value |
|---|---:|---:|
| 10:00:00–10:00:10 | 100 | 100 |
| 10:00:10–10:00:20 | 20 | 20 |
| 10:00:20–10:00:30 | 25 | 25 |

Data point delta là 100, 20 và 25. Mỗi giá trị chỉ mô tả phần phát sinh trong khoảng tương ứng.

### 3.1. Ưu điểm

- Không cần gửi lại tổng lịch sử trong mỗi data point.
- Mỗi điểm thể hiện trực tiếp lượng thay đổi trong một khoảng.
- Có thể thuận tiện cho pipeline xử lý theo cửa sổ và backend nhận delta.
- Với Histogram, count/sum/buckets mô tả quan sát trong khoảng, thuận tiện khi tính phân phối theo cửa sổ.

### 3.2. Hạn chế

- Nếu một delta bị mất, backend không thể suy ra chính xác phần dữ liệu của khoảng đó chỉ từ delta tiếp theo.
- Backend hoặc processor cần quản lý khoảng thời gian, duplicate và thứ tự điểm.
- Muốn hiển thị tổng tích lũy, downstream phải cộng dồn các delta của cùng stream.
- Restart, thay đổi stream identity hoặc khoảng thời gian bị khuyết cần được xử lý cẩn thận.

### 3.3. Delta Counter và UpDownCounter

Với Counter monotonic, delta thường không âm vì số sự kiện mới không thể âm. Với UpDownCounter, delta có thể dương hoặc âm vì nó biểu diễn mức tăng/giảm trong khoảng.

Ví dụ số request đang hoạt động có delta `+12`, `-3`, `+6`. Nếu backend cộng dồn các delta liên tục, trạng thái lần lượt là 12, 9 và 15.

## 4. So sánh cumulative và delta

| Tiêu chí | Cumulative | Delta |
|---|---|---|
| Ý nghĩa mỗi data point | Tổng từ start timestamp đến end timestamp | Phần phát sinh trong khoảng start–end |
| Start timestamp | Giữ nguyên trong cùng chuỗi cho đến reset | Thay đổi theo từng khoảng liên tiếp |
| Counter monotonic | Thường không giảm, trừ reset | Thường không âm |
| UpDownCounter | Có thể tăng/giảm theo trạng thái tích lũy | Có thể dương/âm theo thay đổi trong khoảng |
| Mất một lần export | Điểm sau vẫn chứa tổng mới nhất | Mất phần delta của khoảng bị mất nếu không có cơ chế phục hồi |
| Backend cần state | Cần xử lý start time/reset và tính rate | Cần ghép các khoảng và cộng dồn nếu muốn tổng |
| Trường hợp phù hợp | Backend quen với counter tích lũy, truy vấn tổng hiện tại | Pipeline xử lý delta, giảm lặp dữ liệu hoặc tính theo cửa sổ |

Không có temporality tốt nhất cho mọi hệ thống. Hãy chọn theo exporter, Collector, backend và khả năng phục hồi khi có gap hoặc restart.

## 5. Ví dụ chuyển đổi cumulative và delta

### 5.1. Delta sang cumulative

Nếu nhận các delta liên tiếp của cùng một stream, có thể cộng dồn để tính cumulative value:

```text
delta:       100, 20, 25
cumulative:  100, 120, 145
```

Pseudocode:

```java
long cumulative = 0;

for (long delta : incomingDeltas) {
    cumulative += delta;
    publishCumulative(cumulative);
}
```

Đây chỉ là minh họa cho một stream monotonic không có gap, duplicate hoặc reset. Trong hệ thống thực, state phải được phân tách theo metric stream identity; không dùng một biến tổng chung cho mọi service hoặc attribute set.

Chuyển đổi delta sang cumulative là thao tác có state. Các delta của cùng stream phải đến một nơi có thể giữ state theo đúng thứ tự thời gian; nếu cùng stream bị xử lý song song ở nhiều nơi, mỗi nơi có thể tạo ra một tổng cumulative khác nhau.

### 5.2. Cumulative sang delta

Nếu nhận cumulative points liên tiếp của cùng một stream, có thể lấy hiệu hai giá trị để tính delta:

```text
cumulative: 100, 120, 145
delta:      100,  20,  25
```

Pseudocode:

```java
long delta = currentCumulative - previousCumulative;
previousCumulative = currentCumulative;
publishDelta(delta);
```

Phép trừ này chỉ đúng khi hai điểm thuộc cùng stream, đúng thứ tự và không có reset chưa xử lý. Nếu start timestamp thay đổi, process restart hoặc giá trị monotonic giảm, cần nhận biết reset thay vì phát một delta âm giả cho Counter.

### 5.3. Không chuyển đổi chỉ bằng tên metric

Một bộ chuyển đổi phải giữ state theo khóa đủ chi tiết, thường bao gồm Resource, instrumentation scope, metric descriptor và attributes của data point. Nếu gộp hai instance có cùng metric name nhưng khác `service.instance.id` hoặc region, phép trừ có thể tạo delta sai.

## 6. Start timestamp, reset và process restart

Start timestamp giúp phân biệt một chuỗi tích lũy đang tiếp tục với một chuỗi mới sau reset. Với cumulative stream, start timestamp được giữ ổn định trong vòng đời chuỗi. Khi process khởi động lại hoặc SDK bắt đầu một stream mới, start timestamp có thể thay đổi.

### 6.1. Reset của monotonic Counter

Ví dụ:

| Điểm | Start time | End time | Cumulative value |
|---|---|---|---:|
| A | 10:00:00 | 10:00:10 | 100 |
| B | 10:00:00 | 10:00:20 | 120 |
| C | 10:00:25 | 10:00:30 | 8 |

Điểm C có start time mới và giá trị 8. Đây có thể là một chuỗi mới sau process restart. Không tính `8 - 120 = -112` như một delta bình thường. Backend cần xử lý reset dựa trên start timestamp và semantics của instrument.

### 6.2. Reset của UpDownCounter

UpDownCounter cho phép giá trị giảm trong hoạt động bình thường. Vì vậy, chỉ nhìn thấy cumulative value giảm không đủ để kết luận reset. Cần xét start timestamp, stream identity và semantics non-monotonic.

### 6.3. Reset và Resource identity

Resource attributes như `service.instance.id` giúp phân biệt các process instance. Khi một instance mới khởi động, stream identity có thể khác; backend không nên gộp cumulative values của hai instance thành một chuỗi trước khi áp dụng aggregation phù hợp.

## 7. Gap, duplicate và out-of-order data

Delta temporality đặc biệt nhạy với việc mất hoặc lặp data point vì mỗi điểm chỉ mang phần thay đổi trong một khoảng.

### 7.1. Gap

Nếu delta của khoảng 10:00:10–10:00:20 bị mất, các điểm còn lại không chứa phần thay đổi đã xảy ra trong khoảng đó. Cộng các delta nhận được sẽ thiếu dữ liệu. Cần theo dõi export failure, retry queue, dropped data và khoảng thời gian bị khuyết.

Với cumulative temporality, điểm sau có thể vẫn chứa tổng mới nhất dù một lần export trước bị mất. Tuy nhiên, backend phải nhận diện đúng chuỗi và reset để tính rate hoặc delta.

Điểm cumulative tiếp theo giúp khôi phục tổng mới nhất và có thể tính rate trên khoảng thời gian dài hơn. Nó không khôi phục được phân bố chính xác của các sự kiện trong từng khoảng collection đã mất.

### 7.2. Duplicate

Nếu một delta được gửi lại hai lần do retry mà backend không nhận diện duplicate, giá trị có thể bị cộng hai lần. Hệ thống cần đảm bảo delivery semantics và xử lý duplicate theo timestamp/stream identity hoặc cơ chế của backend. Không giả định mọi exporter/retry path đều exactly-once.

### 7.3. Out-of-order

Nếu delta của khoảng sau đến trước khoảng trước, backend cần sắp xếp hoặc xử lý theo timestamps. Cộng theo thứ tự arrival có thể tạo biểu đồ sai hoặc trạng thái tạm thời không chính xác. Cumulative points cũng cần xử lý out-of-order và reset; không lấy hiệu theo thứ tự nhận nếu timestamps cho thấy điểm cũ đến muộn.

## 8. Histogram và temporality

Histogram ghi nhận phân phối của các observation, không chỉ một giá trị đơn lẻ. Data point thường chứa count, sum, bucket counts và có thể có min/max tùy aggregation.

Với cumulative Histogram, các trường phản ánh tất cả observation kể từ start timestamp. Với delta Histogram, chúng phản ánh observation trong khoảng hiện tại.

Ví dụ số request duration:

| Khoảng | Count mới | Sum duration mới | Ý nghĩa |
|---|---:|---:|---|
| 10:00:00–10:00:10 | 100 | 42 s | Delta histogram của khoảng đầu. |
| 10:00:10–10:00:20 | 20 | 9 s | Delta histogram của khoảng tiếp theo. |
| Cumulative đến 10:00:20 | 120 | 51 s | Tổng count và sum kể từ start time. |

Bucket counts cũng được cộng dồn tương tự. Không cộng percentile đã tính sẵn từ hai cửa sổ để tạo percentile tổng; cần hợp nhất histogram buckets hoặc dữ liệu phân phối phù hợp rồi tính quantile.

Nếu Histogram có `min` và `max`, cần chú ý thêm: với delta temporality, min/max mô tả khoảng hiện tại; với cumulative temporality, chúng dần ổn định theo toàn bộ chuỗi. Không thể lấy hiệu hai cumulative min/max để khôi phục min/max của một khoảng. Khi chuyển cumulative Histogram sang delta, processor có thể phải bỏ các trường này hoặc giữ chúng bằng một biểu diễn khác.

## 9. Gauge không dùng cumulative/delta temporality như Sum

Gauge biểu diễn giá trị quan sát tại một thời điểm, ví dụ heap usage hoặc queue depth. Nó không có nghĩa “tổng từ khi process bắt đầu” hoặc “lượng thay đổi trong khoảng”. Vì vậy, không áp dụng cumulative/delta như cách diễn giải Sum/Histogram cho Gauge.

Ví dụ queue depth:

| Thời điểm collection | Gauge value |
|---|---:|
| 10:00:10 | 12 |
| 10:00:20 | 9 |
| 10:00:30 | 15 |

Các giá trị là snapshot tại từng thời điểm. Không cộng chúng thành 36 và không lấy 9 trừ 12 để gọi đó là delta của một UpDownCounter. Nếu cần đo thay đổi của queue qua sự kiện, hãy dùng instrument có semantics phù hợp.

## 10. Temporality trong OpenTelemetry Java SDK

Trong Java SDK, MetricReader cung cấp aggregation temporality preference cho các instrument aggregation có hỗ trợ temporality. Reader/exporter và phiên bản SDK quyết định cách preference được cấu hình và áp dụng.

Ví dụ minh họa với `PeriodicMetricReader` và OTLP metric exporter:

```java
import java.time.Duration;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.AggregationTemporalitySelector;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter exporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setAggregationTemporalitySelector(
        AggregationTemporalitySelector.deltaPreferred())
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(exporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();
```

Ví dụ cấu hình selector trên OTLP exporter builder; `PeriodicMetricReader` dùng exporter đó để đọc và gửi metrics. `deltaPreferred()` chọn delta cho Counter, ObservableCounter và Histogram; chọn cumulative cho UpDownCounter và ObservableUpDownCounter. Gauge giữ last-value semantics, không chuyển thành Sum. Cấu hình thực tế cần đồng bộ phiên bản `opentelemetry-sdk` và OTLP exporter. Nếu dùng Spring Boot starter hoặc Java agent, cấu hình reader/exporter có thể do autoconfigure quản lý thay vì tự tạo provider.

### 10.1. Cấu hình bằng biến môi trường

Với OTLP exporter/autoconfigure có hỗ trợ, có thể dùng:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
```

Giá trị `cumulative` yêu cầu cumulative temporality cho các instrument có hỗ trợ temporality. `delta` chọn delta cho Counter, ObservableCounter và Histogram; UpDownCounter cùng ObservableUpDownCounter vẫn cumulative. `lowmemory` chọn delta cho synchronous Counter và Histogram, còn các instrument bất đồng bộ và UpDownCounter giữ cumulative để giảm state mà SDK phải duy trì trong một số trường hợp. Gauge vẫn dùng last-value semantics. Hãy kiểm tra tài liệu phiên bản Java agent/SDK autoconfigure đang dùng trước khi triển khai.

Biến môi trường không nhất thiết điều khiển một `SdkMeterProvider` được tạo thủ công mà không dùng autoconfigure. Nếu ứng dụng tự cấu hình SDK, hãy cấu hình reader trực tiếp và kiểm tra temporality thực tế trong OTLP output.

### 10.2. Temporality theo instrument type

Reader có thể chọn temporality theo loại instrument. Counter, UpDownCounter và Histogram có thể được biểu diễn bằng Sum/Histogram temporality tương ứng. Observable instruments có cùng semantics aggregation với instrument đồng bộ tương ứng. Gauge dùng last-value aggregation, không phải cumulative hoặc delta Sum.

Không giả định mọi exporter hỗ trợ mọi lựa chọn giống nhau. Xem temporality preference như hợp đồng giữa SDK reader, exporter, Collector và backend.

## 11. Collector và backend compatibility

Collector có thể nhận OTLP metrics ở cumulative hoặc delta temporality, nhưng khả năng xử lý và chuyển đổi phụ thuộc component và phiên bản được cài đặt. Một số pipeline/backend ưu tiên cumulative; pipeline khác có thể nhận delta và tự tổng hợp.

Trước khi chọn temporality, cần xác minh:

- OTLP receiver và exporter trong Collector có hỗ trợ dạng dữ liệu đang dùng.
- Processor hoặc connector chuyển đổi temporality có trong distribution và đúng phiên bản.
- Backend hiểu start/end timestamps, reset và stream identity.
- Prometheus-compatible exporter/receiver có yêu cầu hoặc quy tắc chuyển đổi riêng.
- Dashboard và alert đang giả định cumulative counter, delta sum hay rate đã được tính sẵn.

Nếu dùng một processor chuyển delta thành cumulative hoặc ngược lại, cần xác nhận processor giữ state theo đúng stream identity, xử lý reset, gap và duplicate như thế nào. Không đặt một processor chuyển đổi vào pipeline chỉ dựa trên tên component mà chưa kiểm tra semantics và giới hạn phiên bản.

### 11.1. Cumulative backend

Backend quen với cumulative counters có thể tính rate bằng chênh lệch giữa các điểm liên tiếp, đồng thời xử lý reset. Khi export cumulative, điểm mới nhất vẫn thể hiện tổng kể từ start time.

### 11.2. Delta backend

Backend nhận delta có thể cộng các khoảng để tính tổng và rate. Nó cần phân biệt khoảng thời gian, tránh cộng trùng khi retry và xử lý gap khi thiếu một delta.

### 11.3. Không trộn temporality trong cùng stream

Nếu một deployment thay đổi từ cumulative sang delta nhưng backend vẫn coi đó là cùng stream, dữ liệu có thể bị diễn giải sai. Khi thay đổi cấu hình, cần có kế hoạch rollout và kiểm chứng backend nhận dạng ranh giới stream/temporality mới.

## 12. Temporality và tính rate

Rate là tốc độ thay đổi theo thời gian; nó không đồng nghĩa với delta temporality.

Với delta Counter, rate trong khoảng có thể tính:

```text
rate = delta_value / interval_seconds
```

Ví dụ 20 đơn hàng trong 10 giây tương đương trung bình 2 đơn/giây trong khoảng đó.

Với cumulative Counter, rate thường được tính từ chênh lệch hai cumulative points chia cho khoảng thời gian giữa chúng, sau khi xử lý reset:

```text
rate = (current_total - previous_total) / elapsed_seconds
```

Nếu start timestamp thay đổi, không dùng phép trừ trực tiếp qua ranh giới reset. Nếu có gap hoặc out-of-order, cần điều chỉnh cách tính theo timestamps và chính sách backend.

## 13. Chọn temporality theo hệ thống

| Điều kiện | Cumulative có thể phù hợp khi | Delta có thể phù hợp khi |
|---|---|---|
| Backend | Backend quen xử lý cumulative counters và reset. | Backend hỗ trợ delta stream và timestamp intervals. |
| Mất một lần export | Muốn điểm sau vẫn thể hiện tổng hiện tại. | Có cơ chế đảm bảo delivery/replay hoặc chấp nhận gap. |
| Băng thông | Chấp nhận gửi lại cumulative value. | Muốn gửi phần phát sinh trong khoảng. |
| Xử lý phía nhận | Backend tự tính rate từ cumulative points. | Backend cộng dồn delta và tính rate theo interval. |
| Nhiều instance | Resource/instance identity và reset được xử lý đúng. | Stream identity, interval và duplicate được quản lý chặt. |

Không chọn delta chỉ vì payload có vẻ nhỏ hơn; cần tính cả state và khả năng xử lý gap/duplicate ở downstream. Cũng không chọn cumulative nếu backend không hiểu reset hoặc không có cơ chế tính rate chính xác.

## 14. Kiểm thử temporality

Kiểm thử cần xác minh cả giá trị lẫn timestamp và stream identity.

### 14.1. Kiểm thử cumulative Counter

1. Tạo một Counter và phát sinh 100, sau đó thêm 20 rồi thêm 25 sự kiện.
2. Thu thập metrics sau mỗi bước.
3. Xác nhận data points cumulative là 100, 120 và 145.
4. Xác nhận start timestamp giữ ổn định trong cùng vòng đời stream.
5. Khởi động lại process test hoặc tạo stream mới và xác nhận reset được nhận diện.

### 14.2. Kiểm thử delta Counter

1. Dùng reader/exporter được cấu hình delta.
2. Phát sinh 100, 20 và 25 sự kiện trong ba khoảng.
3. Xác nhận data points delta lần lượt là 100, 20 và 25.
4. Xác nhận start/end timestamps biểu diễn các khoảng tương ứng.
5. Mô phỏng mất hoặc gửi lặp một khoảng và kiểm tra downstream không âm thầm đếm sai.

### 14.3. Kiểm thử UpDownCounter và Histogram

- UpDownCounter: xác nhận cumulative values có thể giảm hoặc delta có thể âm.
- Histogram: xác nhận count, sum và bucket counts được hiểu là tích lũy hoặc theo khoảng.
- Kiểm tra reset và stream identity khi Resource/attributes thay đổi.

### 14.4. Kiểm thử Gauge

Xác nhận Gauge phát last value tại mỗi collection và không bị chuyển đổi thành Sum chỉ vì reader có temporality selector. Không cộng snapshot qua thời gian để suy ra tổng.

### 14.5. Kiểm thử pipeline đầu cuối

Gửi OTLP từ Java SDK đến Collector và backend thử nghiệm. Kiểm tra temporality sau từng ranh giới, xác nhận processor không chuyển đổi ngoài ý muốn và dashboard tính rate/tổng đúng. Kiểm thử cả rollout thay đổi temporality để phát hiện stream bị trộn.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Counter tăng gấp nhiều lần | Delta bị diễn giải như cumulative hoặc bị cộng lặp. | Kiểm tra temporality và backend aggregation. |
| Counter giảm bất thường | Cumulative reset chưa được nhận diện hoặc stream identity bị trộn. | Kiểm tra start timestamp, Resource và attributes. |
| Tổng bị thiếu sau một lần export lỗi | Delta interval bị mất. | Kiểm tra retry/queue/delivery và gap handling. |
| Rate âm hoặc tăng đột biến | Out-of-order points, reset hoặc tính sai elapsed time. | Dùng timestamps, phát hiện reset và xử lý điểm đến muộn. |
| Histogram count/sum sai | Cumulative và delta histogram bị cộng/trừ sai. | Kiểm tra temporality, buckets và aggregation ở từng tầng. |
| Thay đổi env var nhưng output không đổi | SDK được tạo thủ công hoặc autoconfigure không đọc biến. | Kiểm tra cách khởi tạo MeterProvider và reader. |
| Collector/backend từ chối metric | Temporality hoặc aggregation không được component hỗ trợ. | Kiểm tra phiên bản và capability của từng component. |
| Gauge bị cộng qua các lần collection | Nhầm last value với Sum temporality. | Giữ Gauge ở last-value aggregation. |

## 16. Quy trình triển khai

1. **Kiểm kê instrument.** Xác định Counter, UpDownCounter, Histogram và Gauge đang được dùng.
2. **Xác định backend contract.** Ghi rõ backend nhận cumulative hay delta và cách tính rate/reset.
3. **Chọn temporality preference.** Cấu hình tại MetricReader/OTLP exporter hoặc autoconfigure tương ứng.
4. **Giữ stream identity ổn định.** Dùng Resource và attributes đúng nghĩa, không gộp instance khác nhau.
5. **Kiểm tra Collector pipeline.** Xác minh receiver, processor, exporter và backend không chuyển đổi ngoài dự kiến.
6. **Kiểm thử timestamps và values.** So sánh các điểm liên tiếp, reset, gap, duplicate và out-of-order.
7. **Rollout có kiểm soát.** Tránh trộn cumulative và delta trong cùng stream khi backend chưa xử lý được.
8. **Theo dõi vận hành.** Giám sát export failures, queue, gaps, reset và sai lệch giữa tổng nguồn với tổng backend.

## 17. Những nhầm lẫn thường gặp

- **Cumulative và delta là hai loại instrument.** Đây là hai cách biểu diễn temporality của aggregation; instrument semantics vẫn là Counter, UpDownCounter hoặc Histogram.
- **Delta là giá trị tổng hiện tại.** Delta chỉ là phần phát sinh trong một khoảng.
- **Cumulative Counter không bao giờ giảm.** Nó có thể bắt đầu lại sau reset/process restart; cần xem start timestamp.
- **UpDownCounter giảm nghĩa là reset.** Giá trị có thể giảm hợp lệ do semantics non-monotonic.
- **Gauge cũng có cumulative/delta như Sum.** Gauge dùng last-value semantics.
- **Delta mất một điểm vẫn có thể phục hồi từ điểm kế tiếp.** Điểm delta tiếp theo không chứa phần đã mất.
- **Cùng metric name nghĩa là cùng stream.** Resource, scope và attributes cũng xác định stream.
- **Temporality quyết định collection interval.** Interval là tần suất collection; temporality là ý nghĩa khoảng thời gian của data point.
- **Rate chính là delta.** Rate là delta chia cho thời lượng khoảng; cumulative backend cũng có thể tính rate bằng chênh lệch.

## 18. Checklist tự đánh giá

- [ ] Tôi giải thích được temporality và start/end timestamps.
- [ ] Tôi phân biệt cumulative với delta bằng ví dụ Counter.
- [ ] Tôi hiểu monotonic Counter khác non-monotonic UpDownCounter.
- [ ] Tôi biết Histogram count/sum/buckets có thể là cumulative hoặc delta.
- [ ] Tôi hiểu Gauge dùng last-value aggregation.
- [ ] Tôi chuyển đổi delta/cumulative chỉ khi có state và stream identity phù hợp.
- [ ] Tôi xử lý reset, gap, duplicate và out-of-order data.
- [ ] Tôi biết cấu hình temporality preference trong Java SDK/OTLP exporter.
- [ ] Tôi xác minh Collector và backend hỗ trợ temporality đã chọn.
- [ ] Tôi kiểm thử giá trị, timestamps, Resource và attributes đầu cuối.

## Kết luận

Cumulative temporality báo cáo tổng từ start timestamp của chuỗi đến thời điểm hiện tại; delta temporality báo cáo phần phát sinh trong từng khoảng. Counter monotonic thường có cumulative value không giảm và delta không âm; UpDownCounter cho phép giá trị tích lũy tăng/giảm hoặc delta dương/âm; Histogram áp dụng cùng nguyên tắc cho count, sum và bucket counts. Gauge biểu diễn last value nên không được diễn giải như Sum cumulative/delta. Trong Java/Spring Boot, temporality được lựa chọn qua MetricReader/exporter hoặc autoconfigure và phải tương thích với Collector/backend. Hãy giữ stream identity, timestamps và reset chính xác; kiểm thử gap, duplicate, out-of-order và rollout để tránh đếm thiếu hoặc đếm trùng khi vận hành metrics phân tán.
