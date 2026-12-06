# Ranh giới bucket tường minh và mục tiêu đo độ trễ

Histogram là instrument phù hợp để đo phân bố thời lượng request, thời gian truy vấn database, độ trễ gọi dịch vụ hoặc kích thước payload. Tuy nhiên, histogram chỉ hữu ích cho vận hành khi các bucket phản ánh đúng khoảng giá trị mà nhóm phát triển cần phân tích. Nếu ranh giới bucket quá rộng quanh ngưỡng SLO, dashboard khó cho biết bao nhiêu request đáp ứng mục tiêu. Nếu có quá nhiều bucket, dữ liệu xuất ra tăng và việc vận hành tốn tài nguyên hơn.

OpenTelemetry SDK cho phép cấu hình **explicit bucket histogram** bằng các ranh giới do ứng dụng lựa chọn. Mỗi ranh giới là một upper bound của bucket. Thiết kế bucket nên bắt đầu từ mục tiêu độ trễ (latency objective/SLO), sau đó bổ sung các khoảng đủ chi tiết để phân tích phân bố, nhận diện tail latency và so sánh giữa các dịch vụ.

Bài này tập trung vào việc chọn ranh giới bucket cho metrics độ trễ trong Java/Spring Boot, cấu hình View và Aggregation trong OpenTelemetry Java SDK, đo thời lượng đúng đơn vị, diễn giải bucket count, xây dựng truy vấn SLO/percentile và kiểm thử các giá trị nằm ngay tại hoặc quanh ranh giới.

## Histogram và explicit bucket aggregation

Histogram nhận nhiều measurement của cùng một đại lượng rồi tổng hợp chúng thành dữ liệu phân bố. Với explicit bucket histogram, SDK đếm số measurement rơi vào từng khoảng dựa trên danh sách ranh giới đã cấu hình.

Ví dụ ranh giới [0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0] với unit là giây tạo các khoảng:

| Bucket | Khoảng giá trị | Diễn giải |
|---|---|---|
| 1 | (-∞, 0.05] | Từ giá trị nhỏ nhất đến 50 ms |
| 2 | (0.05, 0.1] | Trên 50 ms đến 100 ms |
| 3 | (0.1, 0.2] | Trên 100 ms đến 200 ms |
| 4 | (0.2, 0.3] | Trên 200 ms đến 300 ms |
| 5 | (0.3, 0.5] | Trên 300 ms đến 500 ms |
| 6 | (0.5, 1.0] | Trên 500 ms đến 1 giây |
| 7 | (1.0, 2.0] | Trên 1 giây đến 2 giây |
| 8 | (2.0, +∞) | Lớn hơn 2 giây |

Ranh giới là upper bound và được tính bao gồm giá trị bằng chính ranh giới đó. SDK cũng có bucket tràn cho giá trị lớn hơn ranh giới cuối; không cần thêm +Infinity vào danh sách ranh giới. Các ranh giới phải tăng dần và không trùng nhau.

~~~mermaid
flowchart LR
    A["≤ 50 ms"] --> B["50–100 ms"]
    B --> C["100–200 ms"]
    C --> D["200–300 ms"]
    D --> E["300–500 ms"]
    E --> F["500 ms–1 s"]
    F --> G["1–2 s"]
    G --> H["> 2 s"]
~~~

Explicit bucket histogram cho phép kiểm soát độ chi tiết của phân bố. Cấu hình này đặc biệt hữu ích khi nhóm vận hành cần biết tỷ lệ request nằm dưới một ngưỡng cụ thể, ví dụ 99% request có latency không vượt quá 300 ms.

## Bắt đầu từ mục tiêu độ trễ

Không nên chọn bucket chỉ vì một thư viện hoặc dashboard có sẵn một dãy mặc định. Trước hết hãy xác định mục tiêu cần đo:

- **Latency objective:** thời lượng mục tiêu cho một thao tác, ví dụ request không vượt quá 300 ms.
- **SLO dạng tỷ lệ:** tỷ lệ request phải nằm trong ngưỡng, ví dụ ít nhất 99% request hoàn tất trong 300 ms.
- **Percentile objective:** phân vị mục tiêu, ví dụ p95 không vượt quá 500 ms trong cửa sổ đo.
- **Tail latency:** phần request chậm bất thường, ví dụ p99 hoặc các request kéo dài nhiều giây.

Các dạng mục tiêu này liên quan nhưng không đồng nghĩa. SLO “99% request không vượt quá 300 ms” là một tỷ lệ good events trên tổng số events. Mục tiêu “p95 không vượt quá 300 ms” là một percentile. Một histogram có bucket đúng tại 300 ms giúp tính tỷ lệ request ở dưới ngưỡng trực tiếp hơn; percentile vẫn là ước lượng dựa trên phân bố bucket.

Ví dụ, một API có mục tiêu:

| Mục tiêu | Giá trị | Vai trò khi chọn bucket |
|---|---:|---|
| SLO latency | 300 ms | Phải có ranh giới chính xác tại 0.3 s |
| Vùng thường gặp | 50–200 ms | Cần nhiều bucket để quan sát thay đổi nhỏ |
| Vùng chậm cần cảnh báo | 500 ms–1 s | Cần ranh giới quanh 0.5 s và 1 s |
| Tail rất chậm | Trên 2 s | Cần bucket tràn và một vài mốc cao hơn nếu cần phân tích |

Nếu mục tiêu SLO là ≤ 300 ms, ranh giới 0.3 giây là cần thiết. Khi tổng hợp bucket, có thể lấy số request có duration nhỏ hơn hoặc bằng 0.3 s chia cho tổng số request. Nếu không có bucket tại đúng ngưỡng, số request dưới ngưỡng phải được nội suy hoặc chỉ ước lượng từ bucket rộng hơn, làm kết quả kém chính xác.

## Chọn ranh giới bucket theo phân bố thực tế

Một bộ bucket tốt thường kết hợp các khoảng hẹp ở vùng latency quan trọng và các khoảng rộng hơn ở tail:

1. Đặt ranh giới chính xác tại các ngưỡng SLO cần tính tỷ lệ.
2. Tạo nhiều ranh giới hơn quanh vùng latency thường gặp để nhận ra hồi quy nhỏ.
3. Bổ sung mốc quanh ngưỡng cảnh báo hoặc timeout.
4. Có khoảng tail đủ rộng để phát hiện request rất chậm.
5. Dùng cùng một bộ ranh giới giữa các instance và dịch vụ có cùng ý nghĩa metric để dữ liệu có thể tổng hợp.
6. Tránh thêm quá nhiều ranh giới nếu chúng không phục vụ một câu hỏi vận hành cụ thể.

Ví dụ với API có latency thường nằm trong 50–250 ms, SLO 300 ms và timeout 3 giây:

~~~text
0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.25, 0.3,
0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0
~~~

Các ranh giới này là ví dụ khởi đầu, không phải bộ chuẩn cho mọi API. Cần dùng dữ liệu thực tế để điều chỉnh. Nếu latency của một service thường chỉ vài millisecond, các mốc 50–300 ms có thể quá thô. Nếu một batch job kéo dài nhiều phút, dãy bucket trên không phù hợp.

Có thể phân nhóm thao tác theo đặc tính latency, nhưng không nên dùng cùng tên metric với ý nghĩa hoặc unit khác nhau. Nếu các loại thao tác có mục tiêu rất khác, cân nhắc metric riêng theo semantic convention hoặc instrumentation scope rõ ràng.

## Cấu hình explicit bucket histogram trong OpenTelemetry Java SDK

Trong Java SDK, View xác định cách một instrument được thu thập và Aggregation xác định cách measurements được tổng hợp. Có thể dùng InstrumentSelector để chọn histogram theo tên rồi áp dụng explicit bucket boundaries:

~~~java
List<Double> latencyBoundariesSeconds = List.of(
    0.025,
    0.05,
    0.075,
    0.1,
    0.15,
    0.2,
    0.25,
    0.3,
    0.4,
    0.5,
    0.75,
    1.0,
    1.5,
    2.0,
    3.0
);

InstrumentSelector selector = InstrumentSelector.builder()
    .setType(InstrumentType.HISTOGRAM)
    .setName("http.server.request.duration")
    .build();

View latencyView = View.builder()
    .setAggregation(
        Aggregation.explicitBucketHistogram(latencyBoundariesSeconds)
    )
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, latencyView)
    .registerMetricReader(metricReader)
    .setResource(resource)
    .build();
~~~

Ví dụ sử dụng các API View/Aggregation của OpenTelemetry Java SDK. Các import và cách tạo metricReader, resource phụ thuộc cấu hình SDK của ứng dụng. Đăng ký View trước khi MeterProvider được build. InstrumentSelector nên giới hạn đúng loại và tên instrument để không vô tình áp dụng bucket latency cho một histogram khác.

Tạo histogram có unit giây:

~~~java
DoubleHistogram requestDuration = meter.histogramBuilder(
        "http.server.request.duration")
    .setDescription("Thời gian xử lý HTTP server request")
    .setUnit("s")
    .build();
~~~

Tên http.server.request.duration và unit s theo Semantic Conventions HTTP hiện hành. Nếu Java Agent hoặc Spring Boot instrumentation đã tự tạo metric này, không tạo instrument trùng để đo cùng request. Hãy xác minh instrumentation đang sở hữu metric và cấu hình View áp dụng cho đúng MeterProvider.

Nếu mã ứng dụng đo một thao tác nghiệp vụ riêng, có thể dùng tên metric riêng, description và unit phù hợp. Không đổi tên một metric chuẩn chỉ để khớp với một dashboard cũ mà không đánh giá ảnh hưởng đến consumer.

## Đo thời lượng bằng monotonic clock

Độ trễ là khoảng thời gian, vì vậy nên dùng System.nanoTime() thay vì đồng hồ lịch System.currentTimeMillis(). Đồng hồ lịch có thể được điều chỉnh bởi đồng bộ thời gian hoặc thao tác hệ thống; monotonic clock phù hợp để tính chênh lệch.

~~~java
long startedAt = System.nanoTime();
try {
    orderService.process(order);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    requestDuration.record(
        elapsedSeconds,
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), method,
            AttributeKey.stringKey("http.route"), route
        )
    );
}
~~~

Đặt record() ở finally để ghi nhận thời lượng cả khi thao tác ném exception, nếu metric có ý nghĩa đo mọi request được xử lý. Nếu chỉ đo request hoàn tất thành công, cần đặt measurement ở nhánh thành công và đặt tên/description thể hiện rõ phạm vi. Với metric HTTP server chuẩn, hãy tuân theo ngữ nghĩa của Semantic Conventions và tránh tự tạo một định nghĩa khác cho cùng đại lượng.

Không ghi duration bằng millisecond trong khi instrument khai báo unit là seconds. Ví dụ 300 với unit s sẽ bị hiểu là 300 giây thay vì 300 ms. Nên chuyển về một đơn vị ngay tại điểm ghi và dùng nhất quán trong toàn bộ hệ thống.

## Bucket count, count và sum

Histogram thường cung cấp ba nhóm dữ liệu quan trọng:

- **Bucket counts:** số measurement rơi vào từng khoảng.
- **Count:** tổng số measurement đã ghi.
- **Sum:** tổng các giá trị measurement.

Với explicit bucket boundaries, bucket count thường là số đếm riêng cho từng khoảng; khi backend biểu diễn histogram kiểu Prometheus cổ điển, các chuỗi _bucket{le="..."} thường là số đếm tích lũy đến upper bound. Cần hiểu định dạng backend đang dùng trước khi viết truy vấn.

Ví dụ có 1.000 request trong cửa sổ:

| Khoảng duration | Số request trong bucket | Tổng tích lũy đến upper bound |
|---|---:|---:|
| ≤ 0.05 s | 120 | 120 |
| (0.05, 0.1] s | 180 | 300 |
| (0.1, 0.2] s | 350 | 650 |
| (0.2, 0.3] s | 250 | 900 |
| (0.3, 0.5] s | 70 | 970 |
| (0.5, 1.0] s | 20 | 990 |
| > 1.0 s | 10 | 1.000 |
| **Tổng** | **1.000** | — |

Với SLO ≤ 0.3 s, có 900 request tốt trên tổng 1.000 request, tương ứng 90%. Tỷ lệ này tính trực tiếp được vì ranh giới 0.3 s tồn tại trong histogram. Nếu không có ranh giới tại 0.3 s, không thể tách chính xác số request tốt chỉ từ hai bucket bao quanh ngưỡng.

## Tính SLO latency từ bucket

Một SLO dạng tỷ lệ có thể được diễn giải:

**Good ratio = số request có duration ≤ T / tổng số request**

Trong đó T là ngưỡng latency của SLO. Với ví dụ 99% request không vượt quá 300 ms, cần bucket boundary tại 0.3 s và tính:

**Good ratio = cumulative bucket count tại 0.3 / histogram count**

Truy vấn Prometheus minh họa nếu exporter/backend biểu diễn histogram thành classic histogram với tên metric đã chuẩn hóa:

~~~promql
sum(rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_server_request_duration_seconds_count[5m]))
~~~

Tên metric thực tế phụ thuộc exporter và quy tắc chuẩn hóa tên. Nếu có nhiều route hoặc service, thêm cùng tập label vào cả tử số và mẫu số để tính SLO theo đúng nhóm. Không cộng lẫn các nhóm có mục tiêu khác nhau.

Với SLO 99%, có thể so sánh good ratio với 0.99 và chuyển phần vi phạm thành error budget đã tiêu thụ. Cần xác định rõ request nào được tính vào denominator: loại trừ health check, request bị client hủy hoặc route nội bộ có thể là quyết định chính sách SLO, không phải quyết định của histogram.

## Ước lượng percentile và tail latency

Histogram cũng hỗ trợ ước lượng percentile như p50, p95 và p99. Ví dụ PromQL:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Đây là percentile ước lượng từ bucket, không phải thời gian chính xác của request thứ 95%. Khi bucket quá rộng quanh vùng p95/p99, kết quả nội suy có thể kém chính xác. Muốn cải thiện, tăng mật độ bucket quanh vùng latency thường gặp và các ngưỡng quan trọng, nhưng phải cân nhắc chi phí dữ liệu.

Tail latency thường cần các bucket lớn hơn để phân biệt request kéo dài 1.5 s, 2 s, 3 s hoặc vượt timeout. Nếu chỉ có bucket đến 1 s rồi bucket tràn, mọi request chậm hơn 1 s bị gom chung và nhóm vận hành không biết tail dài đến đâu.

Không nên thêm hàng trăm bucket để cố đạt độ chính xác tuyệt đối. Histogram bucket là biểu diễn phân bố đã lượng tử hóa; cần chọn độ chi tiết đủ trả lời câu hỏi vận hành. Nếu cần phân tích từng request, dùng traces; histogram là công cụ tổng hợp.

## Đồng bộ ranh giới giữa các instance và dịch vụ

Khi nhiều instance cùng phát một metric, các bucket boundaries nên thống nhất. Nếu instance A dùng [0.1, 0.2, 0.3, 0.5] còn instance B dùng [0.05, 0.1, 0.25, 0.5], việc tổng hợp phân bố hoặc tính percentile có thể không còn tương thích hoặc phải chuyển đổi phức tạp.

Các nguyên tắc:

- Cấu hình cùng bucket boundaries cho các instance phát cùng metric và cùng ý nghĩa.
- Dùng cùng unit, name, description và semantic convention.
- Nếu đổi bucket, triển khai có kế hoạch và theo dõi dữ liệu cũ/mới trong thời gian chuyển tiếp.
- Không dùng cùng metric name cho các service có latency objective hoàn toàn khác mà không có quy ước phân nhóm rõ.
- Nếu View chọn theo tên instrument, kiểm tra scope và selector để tránh áp dụng ngoài ý muốn.

Thay đổi bucket boundaries không nhất thiết thay đổi tên metric, nhưng nó thay đổi schema aggregation và độ chi tiết dữ liệu. Dashboard, alert và truy vấn percentile có thể cho kết quả khác sau khi rollout. Nên ghi lại version cấu hình và thời điểm thay đổi để giải thích chênh lệch.

## Cardinality và chi phí của số lượng bucket

Số bucket nhiều hơn không trực tiếp tạo thêm một attribute dimension, nhưng mỗi time series histogram cần mang nhiều bucket counts hơn. Khi số tổ hợp attributes tăng, chi phí này nhân lên theo số series.

Ví dụ một metric có 20 route, 4 method và 5 status class có thể có tối đa 400 tổ hợp trước khi tính thêm Resource dimensions. Nếu mỗi series có 20 bucket thay vì 8, lượng dữ liệu histogram phải xử lý tăng đáng kể.

Để kiểm soát chi phí:

- Giữ attributes có cardinality thấp.
- Không dùng request ID, trace ID, user ID hoặc URL động làm metric attributes.
- Chỉ thêm bucket phục vụ SLO, cảnh báo hoặc phân tích tail cụ thể.
- Dùng View để lọc attributes không cần thiết nếu phù hợp.
- Theo dõi số series, kích thước OTLP payload, CPU collection và dung lượng backend.
- Đánh giá lại bucket sau khi có dữ liệu vận hành, thay vì cấu hình quá chi tiết ngay từ đầu.

## Kiểm thử ranh giới bucket

Kiểm thử cần tập trung vào giá trị nằm đúng tại upper bound và ngay hai phía của nó. Với ranh giới 0.3 s, tối thiểu nên ghi:

| Giá trị đo | Bucket mong đợi |
|---:|---|
| 0.299 s | Bucket (0.2, 0.3] |
| 0.300 s | Bucket (0.2, 0.3] |
| 0.301 s | Bucket (0.3, 0.5] |

Ngoài ra, kiểm tra:

- Giá trị nhỏ hơn ranh giới đầu.
- Giá trị bằng ranh giới đầu.
- Giá trị nằm giữa hai ranh giới.
- Giá trị bằng ranh giới cuối.
- Giá trị vượt ranh giới cuối và đi vào overflow bucket.
- Tổng bucket counts khớp với histogram count.
- Sum phản ánh đúng tổng các measurement.
- View selector chỉ áp dụng cho instrument mong muốn.

Có thể dùng InMemoryMetricReader trong OpenTelemetry Java SDK testing để thu MetricData mà không cần Collector. Tạo MeterProvider với View explicit bucket, ghi một tập measurement đã biết, gọi collect rồi kiểm tra HistogramPointData: explicit bounds, bucket counts, count và sum. Dùng artifact testing cùng version line với SDK để tránh khác biệt API.

## Thay đổi bucket mà không làm hỏng SLO

Khi thay đổi ranh giới, cần xem đây là thay đổi cách biểu diễn dữ liệu:

1. Ghi lại bucket hiện tại, unit và các truy vấn đang dùng.
2. Xác định mục tiêu SLO/percentile nào chưa được hỗ trợ bởi bucket hiện tại.
3. Thiết kế bộ bucket mới và kiểm tra có ranh giới chính xác tại các SLO threshold.
4. Kiểm thử View và dữ liệu histogram bằng InMemoryMetricReader.
5. Cập nhật dashboard, alert và truy vấn nếu tên/label hoặc định dạng backend thay đổi.
6. Triển khai canary, so sánh count/sum/bucket và tỷ lệ good events.
7. Mở rộng rollout khi dữ liệu nhất quán; ghi nhận thời điểm cấu hình mới có hiệu lực.

Nếu backend giữ dữ liệu lịch sử theo bucket cũ, không nên cộng trực tiếp bucket counts cũ và mới như thể chúng có cùng ranh giới. Có thể cần tách theo thời gian triển khai, chuyển đổi dữ liệu hoặc đợi cửa sổ retention cũ hết trước khi so sánh dài hạn.

## Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tính chính xác được SLO ở 300 ms | Không có bucket boundary tại 0.3 s | Thêm đúng ngưỡng SLO vào explicit boundaries |
| p95/p99 thay đổi mạnh khi chỉnh bucket | Percentile là ước lượng và bucket quanh vùng tail quá thưa | Tăng mật độ bucket quanh vùng phân vị cần quan sát |
| Instance không tổng hợp được histogram | Các instance dùng ranh giới hoặc unit khác nhau | Đồng bộ View, instrument name và unit |
| Mọi request trên 1 s trông giống nhau | Bucket cuối quá thấp, overflow gom mọi giá trị lớn | Thêm một số upper bound cao hơn quanh timeout/tail |
| Histogram export rất lớn | Quá nhiều bucket kết hợp với nhiều attribute series | Giảm dimensions và chỉ giữ bucket có giá trị vận hành |
| SLO ratio vượt 100% hoặc sai mẫu số | Tử số/mẫu số dùng label hoặc cửa sổ khác nhau | Dùng cùng filter, group và time window |
| Latency ghi sai bậc độ lớn | Ghi millisecond vào instrument khai báo seconds hoặc ngược lại | Chuẩn hóa unit tại điểm record |
| View không áp dụng | Selector sai instrument name/type hoặc provider được dùng khác provider đã cấu hình | Kiểm tra selector và MeterProvider thực tế |

## Checklist thiết kế explicit bucket cho latency

- Xác định rõ latency objective, SLO threshold và percentile cần theo dõi.
- Chọn unit nhất quán, ưu tiên seconds theo Semantic Conventions HTTP.
- Đặt boundary chính xác tại mọi ngưỡng SLO cần tính good ratio.
- Tăng mật độ bucket quanh vùng latency thường gặp và percentile quan trọng.
- Có bucket tail quanh warning threshold, timeout và các giá trị chậm bất thường.
- Bảo đảm ranh giới tăng dần, không trùng và không thêm infinity thủ công.
- Cấu hình View/Aggregation trước khi build MeterProvider.
- Dùng InstrumentSelector đủ cụ thể để View áp dụng đúng histogram.
- Đo duration bằng System.nanoTime() và ghi đúng unit.
- Đồng bộ bucket giữa các instance có cùng metric semantics.
- Kiểm soát attributes và số series để tránh chi phí quá lớn.
- Kiểm thử giá trị ngay dưới, đúng tại và ngay trên mỗi boundary quan trọng.
- Xác minh count, sum, bucket counts và truy vấn SLO/percentile ở backend.
- Ghi lại thời điểm thay đổi bucket để diễn giải dữ liệu trước và sau rollout.

Explicit bucket boundaries biến mục tiêu độ trễ thành cấu hình aggregation có thể kiểm chứng. Ranh giới đúng tại SLO threshold cho phép tính tỷ lệ request đáp ứng mục tiêu; các bucket dày hơn quanh vùng latency quan trọng giúp theo dõi hồi quy; bucket tail hỗ trợ phát hiện request rất chậm. Trong OpenTelemetry Java, View và Aggregation điều khiển cách histogram được tổng hợp, còn instrument ghi measurement bằng một unit nhất quán. Khi đồng bộ cấu hình giữa các instance, kiểm soát attributes và kiểm thử các giá trị ở sát ranh giới, metrics latency sẽ hỗ trợ SLO và điều tra hiệu năng đáng tin cậy hơn.
