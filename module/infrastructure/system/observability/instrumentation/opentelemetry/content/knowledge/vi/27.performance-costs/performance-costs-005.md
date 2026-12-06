# Chọn bucket histogram và ảnh hưởng tới dung lượng xuất

Histogram là instrument phù hợp để đo phân bố của một đại lượng như thời gian xử lý request, độ trễ truy vấn database, kích thước payload hoặc thời gian chờ queue. Khi ghi một observation, SDK cập nhật count, sum và bucket tương ứng. Cách chọn bucket boundaries quyết định mức chi tiết của phân bố, khả năng tính percentile/SLO và lượng dữ liệu phải export tới OpenTelemetry Collector hoặc backend.

Với ứng dụng Java/Spring Boot, một histogram có thể được cấu hình bằng OpenTelemetry SDK View hoặc thông qua cấu hình instrumentation được hỗ trợ. Không nên thêm thật nhiều bucket chỉ vì muốn biểu đồ chi tiết hơn: mỗi bucket làm tăng dữ liệu trong từng histogram data point, còn mỗi tổ hợp Resource/attributes lại tạo thêm một data point riêng. Nếu backend chuyển histogram sang Prometheus classic format, bucket còn có thể trở thành các time series riêng biệt.

## 1. Histogram ghi nhận điều gì?

Histogram thu thập nhiều giá trị quan sát được rồi tổng hợp chúng thành một phân bố. Ví dụ, với metric thời gian xử lý request, mỗi request ghi một observation như `0.042` giây hoặc `0.310` giây. SDK không cần gửi từng observation riêng lẻ; nó cập nhật aggregation của histogram.

Một histogram data point thường có:

- `count`: tổng số observation.
- `sum`: tổng các giá trị được quan sát.
- `explicit_bounds`: các ranh giới bucket nếu dùng explicit histogram.
- `bucket_counts`: số observation nằm trong từng bucket.
- Resource và attributes xác định service, instrument và dimension của data point.
- Timestamp và temporality để diễn giải khoảng thời gian mà số liệu đại diện.

Ví dụ, một service ghi thời gian xử lý cho `POST /orders/{orderId}`. Histogram cho biết bao nhiêu request hoàn tất trong từng khoảng thời gian, từ đó backend có thể dựng phân bố và ước lượng percentile.

## 2. Explicit bucket boundaries hoạt động thế nào?

Explicit histogram dùng một danh sách ranh giới tăng dần. Với boundaries `[0.1, 0.2, 0.5]`, histogram có bốn bucket:

| Bucket | Khoảng giá trị | Ý nghĩa |
|---|---|---|
| 1 | `(-∞, 0.1]` | Observation không lớn hơn 100 ms |
| 2 | `(0.1, 0.2]` | Trên 100 ms và không lớn hơn 200 ms |
| 3 | `(0.2, 0.5]` | Trên 200 ms và không lớn hơn 500 ms |
| 4 | `(0.5, +∞)` | Lớn hơn 500 ms |

Với `B` ranh giới, số phần tử trong `bucket_counts` là `B + 1`. Bucket cuối cùng chứa các observation lớn hơn ranh giới cuối. Ranh giới phải được sắp xếp tăng dần; tránh trùng lặp hoặc đảo thứ tự.

```mermaid
flowchart LR
    A[Observation] --> B{Giá trị nằm ở đâu?}
    B -->|<= 0.1 s| C[Bucket 1]
    B -->|0.1 - 0.2 s| D[Bucket 2]
    B -->|0.2 - 0.5 s| E[Bucket 3]
    B -->|> 0.5 s| F[Bucket 4]
    C --> G[Histogram aggregation]
    D --> G
    E --> G
    F --> G
```

Trong OpenTelemetry data model, `bucket_counts` là số lượng theo từng khoảng không chồng lấn. Khi backend chuyển sang Prometheus classic histogram, bucket thường được biểu diễn bằng số đếm tích lũy theo nhãn `le`; không nhầm hai cách biểu diễn này với nhau.

## 3. Chọn bucket theo câu hỏi vận hành

Bucket nên trả lời câu hỏi mà nhóm vận hành thực sự cần. Với request duration, các câu hỏi thường gặp là:

- Bao nhiêu request hoàn tất dưới 100 ms?
- Tỷ lệ request đáp ứng mục tiêu 300 ms là bao nhiêu?
- Có bao nhiêu request vượt 1 giây?
- Phân bố có đuôi dài tới 5 hoặc 10 giây không?
- Khi release phiên bản mới, phân bố latency thay đổi ở khoảng nào?

Không có một bộ boundaries tối ưu cho mọi ứng dụng. API đọc cache có thể chủ yếu nằm ở vài millisecond; endpoint thanh toán hoặc báo cáo có thể kéo dài vài giây. Chọn bucket từ phân bố đo được ở staging/production, SLO và yêu cầu điều tra.

Một ví dụ boundaries cho HTTP duration tính bằng giây:

```text
0.005, 0.010, 0.025, 0.050, 0.075,
0.100, 0.200, 0.300, 0.500, 0.750,
1.000, 2.500, 5.000, 10.000
```

Đây là bộ giá trị minh họa. Nếu SLO là 300 ms, có ranh giới `0.300` giúp tính chính xác số observation không vượt ngưỡng đó từ bucket counts. Nếu SLO là 250 ms, nên thêm ranh giới `0.250` thay vì ước lượng tỷ lệ bằng cách nội suy trong bucket `(0.2, 0.3]`.

## 4. Đặt bucket boundary tại ngưỡng SLO

Giả sử mục tiêu là 99% request có thời gian xử lý không quá 300 ms. Nếu histogram có boundary `0.300` giây, có thể tính tỷ lệ observation không vượt ngưỡng từ các bucket ở dưới và bằng boundary đó.

Nếu boundary gần nhất là `0.250` và `0.500`, không thể biết chính xác có bao nhiêu request nằm trong phần `0.250–0.300` chỉ từ bucket aggregate. Backend có thể nội suy percentile, nhưng kết quả ở bên trong bucket là ước lượng, không phải phép đếm chính xác tại ngưỡng.

Vì vậy:

1. Liệt kê SLO latency và các ngưỡng cảnh báo.
2. Đưa từng ngưỡng quan trọng vào boundaries.
3. Bổ sung bucket nhỏ hơn ở vùng phân bố thường gặp nếu cần phân tích hình dạng.
4. Thêm bucket lớn hơn để quan sát đuôi dài và timeout.
5. Không tạo bucket quá dày ở vùng không ảnh hưởng tới quyết định vận hành.

Bucket boundary tại SLO đặc biệt hữu ích cho error budget burn và tỷ lệ đáp ứng latency objective. Hãy bảo đảm query ở backend dùng đúng semantics của histogram và temporality.

## 5. Phân bố latency quyết định độ dày bucket

Một bộ boundaries nên phản ánh nơi các observation thực sự tập trung. Nếu phần lớn request hoàn tất trong 10–100 ms, chỉ có một bucket `[0, 1]` giây sẽ che mất phần lớn khác biệt. Ngược lại, tạo hàng trăm bucket ở vùng 10–100 ms trong khi request chỉ có vài giá trị ở đó sẽ làm tăng payload mà ít cải thiện quyết định.

Một cách thiết kế:

- Dùng bucket dày hơn quanh vùng latency phổ biến và vùng SLO.
- Dùng bucket thưa dần ở phần đuôi dài.
- Bao phủ giá trị lớn hơn timeout dự kiến để phát hiện outlier.
- Đảm bảo bucket cuối không quá thấp so với các giá trị hợp lệ.
- Kiểm tra phân bố thực tế sau khi triển khai và điều chỉnh có chủ đích.

Ví dụ một API có p50 khoảng 40 ms, p95 khoảng 250 ms và thỉnh thoảng chậm tới 8 giây có thể cần nhiều boundary trong vùng dưới 500 ms, rồi các mốc thưa ở 1, 2.5, 5 và 10 giây.

## 6. Histogram và percentile

Histogram không lưu toàn bộ observation gốc. Backend dùng bucket counts, sum và count để ước lượng phân vị như p50, p90, p95 hoặc p99. Độ chính xác phụ thuộc cách phân bố observation trong bucket và thuật toán nội suy của backend.

Nếu p95 nằm trong bucket `(0.2, 0.3]`, histogram không cho biết chính xác các giá trị riêng lẻ bên trong khoảng đó. Backend phải nội suy hoặc dùng thuật toán xấp xỉ. Bucket càng hẹp ở vùng percentile mục tiêu, ước lượng thường càng chi tiết nhưng payload tăng.

Đừng tạo bucket cực nhỏ trên toàn miền chỉ để cải thiện p99. Xác định trước percentile cần theo dõi, SLO và dải giá trị của instrument; tăng độ phân giải ở vùng có ý nghĩa.

## 7. Ảnh hưởng của số bucket tới OTLP payload

Với explicit histogram có `B` boundaries, mỗi data point có:

- `B` giá trị trong `explicit_bounds`.
- `B + 1` số đếm trong `bucket_counts`.
- Các trường cố định như count, sum, timestamp và flags; có thể có min/max nếu được cung cấp.

Do đó, tăng số boundaries làm tăng số phần tử được mã hóa cho mỗi data point. Ở mức xấp xỉ, phần mảng số liệu tăng theo `O(B)` cho mỗi data point; đây chưa tính Resource, attributes, protobuf framing, compression và metadata khác.

Ví dụ:

| Số boundaries (`B`) | Số bucket counts (`B+1`) | Tổng phần tử số trong hai mảng |
|---:|---:|---:|
| 4 | 5 | 9 |
| 8 | 9 | 17 |
| 14 | 15 | 29 |
| 30 | 31 | 61 |
| 50 | 51 | 101 |

Tăng từ 14 lên 50 boundaries làm số phần tử trong hai mảng tăng từ 29 lên 101 cho mỗi data point, tức khoảng 3,5 lần phần mảng bucket. Kích thước request OTLP không nhất thiết tăng đúng tỷ lệ đó vì protobuf encoding, số đếm, compression và các trường khác cũng ảnh hưởng.

Quan trọng: trong OTLP explicit histogram, thêm bucket không tự tạo thêm một metric instrument hoặc một Resource/attribute series. Nó làm data point của mỗi series lớn hơn. Khi chuyển sang Prometheus classic histogram, từng bucket thường được expose thành một time series riêng, nên số series cũng tăng theo số bucket.

## 8. Số series và số bucket là hai yếu tố khác nhau

Tổng lượng dữ liệu histogram phụ thuộc ít nhất hai yếu tố:

1. Số histogram data points theo mỗi chu kỳ, thường tương ứng với số tổ hợp Resource và attributes.
2. Số boundaries của mỗi histogram data point.

Nếu metric có 200 tổ hợp service/route/status và 14 boundaries, mỗi lần collection có thể chứa 200 histogram data points, mỗi điểm có 15 bucket counts. Nếu thêm `request.id` vào attributes và tạo 100.000 tổ hợp mới, số data points tăng mạnh dù số bucket không đổi.

Một mô hình ước lượng đơn giản:

\[
Payload_{histogram} \propto N_{series} \times (2B + 1) \times F
\]

Trong đó:

- `N_series` là số tổ hợp Resource/attributes có data point trong khoảng export.
- `B` là số explicit boundaries.
- `2B + 1` biểu diễn gần đúng số phần tử của explicit bounds và bucket counts (`B + B + 1`).
- `F` là số lần export/collection trong khoảng thời gian xét.

Đây là mô hình so sánh tương đối, không phải công thức byte chính xác. Count, sum, timestamps, Resource, scope, attributes, encoding và compression làm payload thực tế thay đổi.

Kiểm soát cardinality attributes quan trọng không kém chọn bucket. Dùng `http.route` dạng template, method, status code và environment; không dùng request ID, trace ID hoặc user ID làm metric dimensions.

## 9. OTLP explicit histogram và Prometheus classic histogram

OTLP lưu một histogram data point với các arrays `explicit_bounds` và `bucket_counts`. Khi chuyển sang Prometheus classic exposition, mỗi boundary tạo một bucket series với label `le`, thêm bucket `+Inf`, và có các series `_sum`/`_count`.

Với `B` explicit boundaries, một histogram classic thường có khoảng `B + 1` bucket series cộng thêm `_sum` và `_count` cho mỗi tổ hợp label. Như vậy, một histogram với 14 boundaries có thể tạo 17 series cho mỗi tổ hợp labels trong cách biểu diễn classic.

Điều này khác với OTLP backend giữ native histogram data point: ở đó bucket là một phần của data point, không phải một metric name/series độc lập cho từng boundary. Chi phí thực tế phụ thuộc exporter, backend, remote-write path và cách backend lưu histogram.

Khi chuyển OTLP sang Prometheus, kiểm tra:

- Histogram được export dưới dạng classic hay native histogram.
- Có giữ tất cả explicit boundaries hay exporter/backend áp dụng cấu hình khác.
- Label/resource translation có tạo thêm dimensions không.
- `+Inf`, `_sum`, `_count` được biểu diễn thế nào.
- Query percentile dùng đúng bucket semantics.

## 10. Cấu hình explicit buckets bằng OpenTelemetry Java SDK View

Với SDK do ứng dụng sở hữu, có thể dùng View để áp dụng aggregation boundaries cho histogram instrument được chọn. Ví dụ dưới đây cấu hình custom metric thời gian xử lý thanh toán theo giây:

```java
import java.util.Arrays;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(
        InstrumentSelector.builder()
            .setName("app.payment.processing.duration")
            .setType(InstrumentType.HISTOGRAM)
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.005, 0.010, 0.025, 0.050,
                    0.100, 0.200, 0.300, 0.500,
                    1.000, 2.500, 5.000, 10.000)))
            .build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();

Meter meter = openTelemetry.getMeter("payment-instrumentation");
DoubleHistogram duration = meter.histogramBuilder(
        "app.payment.processing.duration")
    .setUnit("s")
    .setDescription("Payment processing duration")
    .build();

duration.record(elapsedNanos / 1_000_000_000.0, attributes);
```

Ví dụ minh họa API của OpenTelemetry Java SDK; cần nối `meterProvider` vào `OpenTelemetrySdk` đang sở hữu pipeline và cung cấp `openTelemetry`, `elapsedNanos`, `attributes` trong ứng dụng thực tế. Xác minh package/API với phiên bản SDK đang dùng. Nếu Java Agent hoặc Spring Boot starter sở hữu SDK, không tạo provider thứ hai chỉ để đăng ký View; dùng cơ chế View/configuration mà phiên bản agent/starter hỗ trợ hoặc quản lý SDK theo một ownership thống nhất.

View selector giới hạn aggregation theo instrument name/type. Đặt boundaries theo unit của instrument: nếu unit là giây, boundary `0.300` là 300 ms; nếu unit là millisecond, cùng ngưỡng phải là `300`. Không trộn đơn vị giữa các service.

## 11. Histogram theo semantic conventions

Với HTTP server request duration, ưu tiên metric và attribute theo OpenTelemetry semantic conventions của phiên bản đang dùng, thay vì tự tạo tên gần giống metric chuẩn. Metric duration HTTP được biểu diễn theo đơn vị giây trong semantic conventions hiện hành. Route nên dùng template như `/orders/{orderId}`, không dùng raw path.

Nếu dùng metric chuẩn do Java Agent hoặc Spring Boot instrumentation tạo, cần xác định cách cấu hình View áp dụng cho instrument đó. Đừng tạo thêm custom histogram song song cho cùng một duration chỉ để có boundaries khác nếu điều đó làm tăng gấp đôi lượng telemetry mà không có mục tiêu rõ ràng.

Khi nhiều service cùng export một metric logic, thống nhất:

- Metric name và unit.
- Attribute keys và kiểu dữ liệu.
- Route template và cách chuẩn hóa status/error.
- Bucket boundaries hoặc aggregation strategy.
- Temporality và cách backend tính percentile.

Nếu mỗi service dùng boundaries khác nhau, backend có thể khó hợp nhất hoặc so sánh phân bố. Một số backend hỗ trợ merge histogram với schema khác nhau, một số có giới hạn hoặc cần chuyển đổi; kiểm tra behavior trước khi triển khai.

## 12. Chọn số bucket theo nhu cầu

Không có ngưỡng số bucket cố định đúng cho mọi metric. Một hướng bắt đầu:

| Nhu cầu | Hướng thiết kế |
|---|---|
| Chỉ cần tỷ lệ đạt một SLO | Boundary tại SLO và vài bucket bao quanh |
| Theo dõi p50/p95/p99 | Bucket dày hơn ở vùng percentile thường xuất hiện |
| Quan sát timeout/đuôi dài | Thêm một số boundary thưa ở vùng lớn |
| So sánh nhiều service | Dùng chung boundaries, unit và attributes |
| Hạn chế network/storage | Giảm bucket không phục vụ query hoặc quyết định |
| Backend Prometheus classic | Cân nhắc số series tăng theo bucket count |
| OTLP native histogram | Đánh giá payload per data point và backend support |

Với histogram duration, 8–15 boundaries có thể là điểm khởi đầu hợp lý cho nhiều trường hợp, nhưng phải đo phân bố và SLO thực tế. Không coi số lượng này là chuẩn bắt buộc.

## 13. Explicit histogram và exponential histogram

Explicit histogram dùng boundaries do người triển khai chọn. Exponential histogram dùng cấu trúc bucket theo lũy thừa với scale, có khả năng bao phủ dải giá trị rộng mà không cần liệt kê mọi boundary cố định.

| Đặc điểm | Explicit histogram | Exponential histogram |
|---|---|---|
| Boundary | Danh sách ranh giới cố định | Bucket theo scale/lũy thừa |
| Kiểm soát ngưỡng SLO cụ thể | Trực tiếp nếu đặt boundary đúng ngưỡng | Không nhất thiết có boundary chính xác tại mọi ngưỡng tùy ý |
| Dải giá trị rộng | Cần tự thêm boundary ở vùng lớn | Có thể bao phủ nhiều bậc độ lớn |
| Payload | Tăng theo số boundaries và bucket counts | Phụ thuộc số bucket dương/âm đang có dữ liệu và scale |
| Hỗ trợ backend | Phổ biến, nhưng mapping khác nhau | Cần backend/exporter hỗ trợ native exponential histogram hoặc chuyển đổi |

Exponential histogram có thể giảm nhu cầu cấu hình một danh sách boundaries dài, nhưng không tự động luôn nhỏ hơn hoặc tốt hơn. Nếu cần đo chính xác tỷ lệ dưới một SLO cụ thể, explicit boundary tại ngưỡng có thể dễ diễn giải hơn. Nếu dải giá trị rất rộng hoặc phân bố thay đổi mạnh, exponential histogram đáng để đánh giá.

Không chuyển đổi histogram giữa các dạng mà chưa kiểm tra độ chính xác, scale, temporality và backend compatibility. Một exporter có thể chuyển exponential histogram sang dạng khác với thay đổi resolution hoặc payload.

## 14. Temporality và chu kỳ export

Histogram có thể được export với cumulative hoặc delta temporality tùy SDK reader/exporter và backend:

- **Cumulative:** bucket counts, count và sum thể hiện tổng tích lũy từ start time của metric stream.
- **Delta:** các giá trị thể hiện observation trong một khoảng collection.

Temporality không thay đổi số boundaries đã cấu hình, nhưng ảnh hưởng cách diễn giải và lưu trữ dữ liệu qua các lần export. Không cộng các điểm cumulative liên tiếp như thể chúng là delta. Khi Collector chuyển tiếp hoặc backend chuyển đổi histogram, phải bảo toàn semantics của temporality.

Chu kỳ collection/export càng dày thì số histogram data points được gửi mỗi giây càng lớn. Nếu có `N` series và collection mỗi `T` giây, số data points trung bình mỗi giây xấp xỉ `N/T` khi các series đều có dữ liệu. Bucket count nhân với số data points tạo ra phần payload tăng theo tần suất export.

Giảm interval có thể làm dashboard cập nhật nhanh hơn nhưng tăng network, CPU, ingest và storage. Chọn interval theo nhu cầu phát hiện thay đổi, không chỉ theo giá trị mặc định.

## 15. Cardinality nhân chi phí của histogram

Số bucket không phải nguồn duy nhất làm metric đắt. Mỗi tổ hợp attributes tạo data point riêng. Nếu metric có dimensions `service.name`, `http.route`, `http.request.method`, `http.response.status_code` và `deployment.environment.name`, số tổ hợp thực tế quyết định số histogram streams.

Không đưa các giá trị gần như duy nhất vào histogram attributes:

- `request.id`
- `trace_id` hoặc `span_id`
- `user.id` hoặc `session.id`
- `order.id`, `payment.id` hoặc transaction ID
- Raw URL/query string hoặc exception message

Những giá trị đó nên nằm trong traces/logs có kiểm soát. Dùng route template và nhóm lỗi hữu hạn để metrics có thể tổng hợp.

Ví dụ nếu một histogram có 12 boundaries, mỗi data point có 13 bucket counts. Với 100 series, một lần collection có 100 data points; nếu thêm request ID và tạo 50.000 series, số data points tăng từ 100 lên 50.000 trong khi mỗi data point vẫn có cùng số bucket. Vì vậy, kiểm soát cardinality và số bucket phải được thực hiện đồng thời.

## 16. Batch và giới hạn payload ở Collector

Collector `batch` processor gom metric data points thành request export lớn hơn. Nó không giảm số bucket trong histogram; mỗi histogram data point vẫn mang boundaries và bucket counts đã được SDK tạo ra.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch/metrics:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 5s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch/metrics]
      exporters: [otlp/metrics_backend]
```

`send_batch_size` là ngưỡng kích hoạt gửi; `send_batch_max_size` là giới hạn số phần tử trong batch, không phải giới hạn byte. Nếu histogram data point lớn vì nhiều boundaries hoặc nhiều attributes, một batch với ít data points vẫn có thể có payload lớn.

Đo request size thực tế, export latency, queue pressure và backend ingest. Không chỉ tăng batch size để giảm request count nếu đã chạm giới hạn message size. Nếu cần, giảm bucket count, cardinality hoặc batch size theo phép đo.

## 17. Ví dụ so sánh hai cấu hình bucket

Giả sử cùng một service có 300 histogram series và export mỗi 10 giây.

| Cấu hình | Boundaries | Bucket counts mỗi data point | Data points mỗi lần export | Tổng bucket count values mỗi lần export |
|---|---:|---:|---:|---:|
| A — gọn | 8 | 9 | 300 | 2.700 |
| B — chi tiết | 24 | 25 | 300 | 7.500 |

Cấu hình B gửi khoảng 2,78 lần số bucket count values so với A, chưa tính mảng boundaries, attributes và overhead. Nếu số series tăng gấp 10 lần do dimensions high-cardinality, cả hai cấu hình đều tăng data volume tương ứng.

Nếu SLO cần boundary tại 300 ms nhưng cấu hình A không có, có thể thêm đúng boundary cần thiết thay vì tăng toàn bộ danh sách từ 8 lên 24. Hãy chọn bucket theo câu hỏi cần trả lời, không tối đa hóa số lượng.

## 18. Quy trình thiết kế bucket

Một quy trình có thể áp dụng cho từng histogram:

1. Xác định đại lượng và unit, ví dụ request duration theo giây.
2. Xác định SLO, ngưỡng cảnh báo và percentile cần theo dõi.
3. Thu thập phân bố thực tế từ test/staging hoặc metric hiện có.
4. Chọn boundaries dày hơn quanh vùng dữ liệu phổ biến và ngưỡng SLO.
5. Bổ sung boundary thưa ở phần đuôi dài.
6. Tính số bucket counts (`B+1`) và ước lượng payload mỗi data point.
7. Ước lượng số series từ Resource/attributes và chu kỳ export.
8. Kiểm tra backend lưu OTLP native histogram hay Prometheus classic series.
9. Cấu hình View hoặc instrumentation phù hợp với SDK/agent owner.
10. Chạy tải đại diện và đo payload bytes, request rate, CPU, memory, ingest/storage cost.
11. So sánh độ chính xác percentile/SLO với chi phí.
12. Chuẩn hóa boundaries giữa các service cùng metric semantics.

## 19. Kiểm thử và quan sát sau triển khai

Kiểm thử histogram cần kiểm tra cả semantics lẫn chi phí:

- Ghi observation ở dưới, đúng bằng và trên từng boundary.
- Xác nhận `count` bằng tổng các bucket counts.
- Xác nhận bucket cuối nhận giá trị lớn hơn boundary cuối.
- Kiểm tra sum và unit nhất quán.
- Kiểm tra SLO threshold có boundary chính xác.
- Kiểm tra p50/p95/p99 với phân bố dữ liệu đã biết.
- Kiểm tra OTLP payload size với số series và bucket count dự kiến.
- Kiểm tra chuyển đổi Prometheus classic/native histogram nếu dùng.
- Kiểm tra attributes không chứa request/user/trace IDs.
- Kiểm tra Collector batch/export queue và backend ingest dưới tải.

Trong production, theo dõi:

- Số histogram streams/data points.
- Kích thước OTLP request và bytes export.
- Export request rate, latency, retry và dropped points.
- Số series và cardinality theo metric/attribute.
- Backend ingest volume, storage growth và query latency.
- Sự thay đổi phân bố bucket theo service version/environment.

Tên internal metrics và cách backend hiển thị histogram thay đổi theo phiên bản. Kiểm tra số liệu từ Collector/exporter/backend thực tế thay vì phụ thuộc vào tên metric hoặc công thức byte cố định.

## 20. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| p95 thay đổi mạnh khi đổi bucket | Percentile nằm trong bucket rộng và backend nội suy khác | Thêm boundary ở vùng percentile/SLO cần quan sát |
| Không tính chính xác tỷ lệ dưới SLO | Không có boundary tại ngưỡng SLO | Thêm boundary đúng ngưỡng và xác minh query |
| OTLP metric payload tăng | Quá nhiều boundaries, series hoặc export frequency | Đo từng yếu tố và giảm phần không cần thiết |
| Prometheus series tăng theo bucket | Classic histogram tạo bucket series riêng | Giảm bucket, xem xét native histogram và kiểm tra backend support |
| Histogram points bị drop | Payload/series vượt giới hạn SDK, Collector hoặc backend | Giảm cardinality/bucket và kiểm tra limits |
| Các service không hợp nhất được histogram | Boundaries, unit hoặc temporality khác nhau | Chuẩn hóa schema và cấu hình View |
| Bucket cuối luôn tăng | Boundary lớn nhất thấp hơn tail latency thực tế | Thêm bucket đuôi dài hoặc điều chỉnh miền đo |
| Payload lớn dù chỉ có ít series | Mỗi data point có nhiều bucket hoặc attributes lớn | Giảm bucket không cần thiết và kích thước attributes |
| Metric có nhiều series bất thường | ID duy nhất được thêm vào attributes | Loại request/user/trace IDs khỏi metric dimensions |
| Dashboard sai sau đổi temporality | Backend diễn giải cumulative như delta hoặc ngược lại | Kiểm tra temporality và query semantics |

## 21. Checklist production

- [ ] Metric có unit và ý nghĩa rõ ràng.
- [ ] Boundaries tăng dần và phù hợp phân bố thực tế.
- [ ] Có boundary tại mỗi ngưỡng SLO quan trọng.
- [ ] Độ phân giải bucket tập trung ở vùng percentile cần theo dõi.
- [ ] Có bucket đuôi dài cho timeout/outlier.
- [ ] Số bucket được đánh giá cùng số series và chu kỳ export.
- [ ] Không đưa request ID, user ID, trace ID hoặc raw URL vào metric attributes.
- [ ] Các service cùng metric semantics dùng unit/boundaries nhất quán.
- [ ] View áp dụng đúng instrument và không tạo SDK/provider trùng.
- [ ] Đã xác định backend lưu OTLP histogram hay Prometheus classic/native.
- [ ] Đã kiểm tra bucket counts, count, sum và temporality.
- [ ] Đã đo payload bytes, export latency, ingest volume và storage growth.
- [ ] Collector batch size không vượt giới hạn payload thực tế.
- [ ] Có theo dõi dropped points, cardinality và export failures.
- [ ] Thay đổi bucket có kế hoạch đánh giá dashboard/query và chi phí.

## 22. Nguyên tắc thiết kế

Chọn histogram boundaries theo SLO, phân bố thực tế và câu hỏi vận hành. Với explicit histogram có `B` boundaries sẽ có `B+1` bucket counts; tăng boundaries làm mỗi data point lớn hơn. Trong OTLP, điều này chủ yếu tăng payload của histogram data point; khi chuyển sang Prometheus classic, bucket còn có thể làm tăng số time series. Tổng chi phí tiếp tục nhân theo số tổ hợp Resource/attributes và tần suất collection/export.

Đặt boundary chính xác tại ngưỡng SLO cần đo, tăng độ phân giải ở vùng percentile quan trọng và dùng ít bucket hơn ở vùng ít giá trị phân tích. Kiểm soát metric cardinality, thống nhất unit/boundaries giữa các service, xác minh View/SDK owner và đo payload thực tế qua Collector tới backend. Chỉ giữ những bucket giúp ra quyết định; phần chi tiết theo từng request nên được điều tra qua traces và logs thay vì biến histogram thành kho lưu sự kiện.
