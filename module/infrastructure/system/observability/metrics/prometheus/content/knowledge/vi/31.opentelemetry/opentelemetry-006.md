# Ánh xạ histogram và kiểm tra khả năng hỗ trợ ở từng thành phần

Một ứng dụng phát **OTLP Histogram** cho thời gian xử lý HTTP. OpenTelemetry Collector nhận thành công, Prometheus hoạt động bình thường, nhưng dashboard Grafana dùng biểu thức **histogram_quantile** lại không có dữ liệu. Một pipeline khác nhận **ExponentialHistogram** và xuất qua **Prometheus remote write**; việc receiver trả HTTP 2xx không đồng nghĩa mọi histogram mẫu đã đi hết pipeline, nhất là khi một component chỉ hỗ trợ float hoặc không chấp nhận delta temporality.

Bài thuộc chương **OpenTelemetry** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong toàn bộ hành trình vận hành Prometheus — từ scrape, discovery, relabeling, thiết kế nhãn và PromQL tới recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality — histogram là loại dữ liệu dễ sai khi chuyển giữa mô hình OpenTelemetry và Prometheus.

**Mục tiêu học tập:**

1. Hiểu và phân biệt **OTel Histogram (explicit bounds)**, **OTel ExponentialHistogram**, **Prometheus classic histogram**, **Prometheus native histogram** và **NHCB (native histogram with custom buckets)**.
2. Tự ánh xạ **bucketCounts không cộng dồn** của OTLP sang các chuỗi **_bucket{le=...} cộng dồn** của classic Prometheus, kèm **_sum** và **_count**.
3. Nêu được khi nào **ExponentialHistogram** có thể đi vào native histogram, các giới hạn scale/zero threshold, và vì sao không thể biến bucket precision đã mất trở lại như ban đầu.
4. Phân biệt **delta/cumulative temporality**, timestamps, reset và cách xử lý converter mang trạng thái.
5. Kiểm tra từng chặng **SDK → OTLP receiver → processors → exporter → Prometheus ingress/scrape → remote write → backend → PromQL/Grafana**.
6. Cấu hình các pipeline thông dụng với **OTLP/HTTP**, **Prometheus scrape exporter**, **Prometheus remote write exporter** và **Prometheus receiver** trong Collector.
7. Dùng PromQL đúng cho classic và native, kiểm tra count/sum/rates/quantiles/SLO thay vì dựa vào việc metric có tên gần giống nhau.
8. Thực hiện thí nghiệm tương thích, xác định chặng drop/convert mẫu, kiểm soát chi phí/labels và có runbook giải quyết sự cố.

## 1. Xem histogram như hợp đồng dữ liệu xuyên pipeline

### 1.1. Một metric đi qua nhiều lớp

~~~mermaid
flowchart LR
  App["Application + OTel SDK"] -->|"OTLP HTTP/gRPC"| Rec["Collector OTLP Receiver"]
  Rec --> Proc["Processors: batch/temporality/attributes"]
  Proc --> Exp["Exporter: OTLP, Prometheus hoặc remote write"]
  Exp --> In["Prometheus/remote backend ingestion"]
  In --> TSDB["TSDB: classic / native / NHCB"]
  TSDB --> Q["PromQL + Grafana"]
~~~

**Mỗi mũi tên có contract riêng**: kiểu dữ liệu được nhận, giao thức, temporality, metadata, labels, exemplars và trạng thái bắt lỗi. Một Collector receiver có thể chấp nhận OTLP ExponentialHistogram nhưng exporter cuối pipeline lại không hỗ trợ hoặc biến đổi dạng mẫu. Một Prometheus đã nhận native histograms cũng chưa chắc remote backend nhận tiếp nếu remote-write sender/receiver không tương thích.

### 1.2. “Có histogram” là câu hỏi chưa đủ

Cần trả lời **đủ sáu câu hỏi**:

1. Ứng dụng phát **Histogram** hay **ExponentialHistogram**, có Count, Sum, boundaries và exemplars hợp lệ không?
2. Data points có **aggregation temporality = CUMULATIVE** hay **DELTA**?
3. Collector có receiver, processor và exporter tương thích **đúng binary/version/distribution** không?
4. Ngõ ra là **Prometheus text exposition**, **protobuf scrape**, **OTLP/HTTP** hay **Prometheus Remote Write protobuf**?
5. Server/backend lưu **classic float series**, **native histogram sample**, **NHCB sample**, hay drop?
6. PromQL/Grafana đang query theo **_bucket** hay **metric name không suffix**, và có aggregation semantics đúng không?

Một HTTP 200 ở một chặng chỉ nói **request đã được xử lý theo giao thức của chặng đó**, không thay cho kiểm tra kiểu mẫu ở chặng cuối.

### 1.3. Ba cách thiết kế phổ biến

~~~text
A. OTel SDK -> OTLP HTTP -> Prometheus built-in OTLP receiver
B. OTel SDK -> OTLP -> Collector prometheus exporter -> Prometheus scrape /metrics
C. OTel SDK -> OTLP -> Collector prometheus_remote_write exporter -> Remote backend
D. Prometheus exporter -> Collector prometheus receiver -> OTLP exporter -> Backend
~~~

A, B, C, D **khác hẳn nhau** về receiver, đường gửi, temporality và cách expose histogram. Không sao chép một tùy chọn cấu hình từ đường B sang A mà mặc định nó có cùng tác dụng.

### 1.4. Tên gọi dễ gây nhầm

| Tên | Đây là gì? | Không nên hiểu nhầm |
|---|---|---|
| OTel **Histogram** | OTLP data points với **explicitBounds + bucketCounts** | Không phải ngay lập tức là các Prometheus _bucket series |
| OTel **ExponentialHistogram** | OTLP buckets theo **scale/offset/zeroCount** | Không phải classic histogram có le labels |
| Prometheus **classic histogram** | Các float counter series **_bucket/_sum/_count** | Không phải một native histogram sample |
| Prometheus **native histogram** | Một histogram sample có phân bố buckets, sum/count | Không phải mảng float _bucket riêng |
| **NHCB** | Native histogram dùng **custom bucket boundaries** | Không có cùng precision/semantics với native exponential buckets |
| **OTLP receiver của Prometheus** | Endpoint nhận OTLP/HTTP metrics | Không phải Prometheus remote-write receiver |
| Collector **prometheus exporter** | Cung cấp **/metrics** cho Prometheus pull | Không phải exporter đẩy remote_write |
| Collector **prometheus_remote_write exporter** | Đẩy protobuf remote write tới backend | Không phải một server /metrics để scrape |
| Collector **prometheus receiver** | Chủ động scrape Prometheus exposition | Không phải server nhận Prometheus remote_write |

### 1.5. Quy tắc đo kiểm

Khi nói “histogram được hỗ trợ”, phải có **bằng chứng một data point có Count/Sum/Buckets** đi từ source tới **query cuối** với đúng labels và timestamps. **Có metric name trong autocomplete** hay **có panel Grafana** không chứng minh toàn bộ series và bucket distribution đã được giữ.

## 2. OTel Histogram: nội dung và temporality

### 2.1. Điểm dữ liệu explicit-bucket

Một OTLP Histogram data point có các trường như:

~~~text
Metric name: http.server.request.duration
Unit: s
AggregationTemporality: CUMULATIVE
Attributes: http.route="/checkout", http.request.method="GET"
TimeUnixNano: ...
StartTimeUnixNano: ...
Count: 10
Sum: 3.40
ExplicitBounds: [0.1, 0.5, 1.0]
BucketCounts: [2, 3, 4, 1]
Min/Max: tùy chọn
Exemplars: tùy chọn
~~~

**Mọi số liệu ở đây là giả định cho bài lab.** Với N explicit bounds, OTLP có **N+1 bucket counts**. Các counts là **số quan sát trong từng khoảng bucket riêng**, không cộng dồn.

### 2.2. Cách hiểu ranh giới bucket

Với explicit bounds [0.1, 0.5, 1.0], theo OTel histogram convention:

| Bucket index | Khoảng giá trị (seconds) | BucketCount riêng |
|---|---|---:|
| 0 | x ≤ 0.1 | 2 |
| 1 | 0.1 < x ≤ 0.5 | 3 |
| 2 | 0.5 < x ≤ 1.0 | 4 |
| 3 | x > 1.0 | 1 |
| Tổng | Mọi observations | **10** |

Các bounds trong ví dụ không bao gồm -Inf hoặc +Inf như một phần tử riêng trong ExplicitBounds. Prometheus classic biểu diễn bucket cuối với **le="+Inf"** tự suy ra.

### 2.3. Count và sum

**Count** là số observations, **Sum** là tổng các observations (đơn vị cùng measurement). Sum có thể được biểu diễn tùy chọn trong OTLP và có thể có quy tắc đặc biệt với giá trị âm/NaN. Không mặc định mọi exporter/backend có thể xuất **_sum** hoặc native histogram khi nguồn không có trường sum; hãy kiểm tra quy tắc chuyển đổi. Không tự suy Sum bằng cách lấy trung điểm bucket nhân counts: làm vậy chỉ là **ước lượng** và có thể sai nhiều.

### 2.4. Cumulative và delta

~~~text
CUMULATIVE:
  Interval 00:00..00:30 => count=10
  Interval 00:00..01:00 => count=18
  Interval 00:00..01:30 => count=25

DELTA:
  Interval 00:00..00:30 => count=10
  Interval 00:30..01:00 => count=8
  Interval 01:00..01:30 => count=7
~~~

Cùng một tập events nhưng ý nghĩa của ba con số ở hai streams khác nhau. **Prometheus classic buckets/count thường có counter semantics**, tăng tích lũy, để rate() và increase() có thể tính đúng. Nếu nhét **delta 10,8,7** vào một chuỗi counter cumulative thì PromQL có thể coi giảm 10→8 là **counter reset**, dẫn đến rates sai.

### 2.5. StartTimeUnixNano và TimeUnixNano

OTel data model có **TimeUnixNano** xác định thời điểm data point được ghi nhận và **StartTimeUnixNano** (thời điểm bắt đầu khoảng/chuỗi tích lũy, có thể không được cung cấp ở một số stream). Start timestamp giúp receiver diễn giải resets và continuity.

Trạng thái exporter restart/collector restart, start time đổi hoặc stream mất một interval không thể được xử lý đúng chỉ bằng cách sắp xếp các data points theo TimeUnixNano. Converter delta→cumulative thường cần **state per series**.

### 2.6. Exemplars không phải một bucket count khác

Exemplar liên kết một observation nổi bật với context như **trace_id/span_id** khi đường truyền và storage hỗ trợ. Nó không thay đổi Count/Sum/BucketCounts về mặt tổng hợp thống kê. Khi pipeline không hỗ trợ exemplar, exemplar có thể bị drop dù histogram counts vẫn đúng. Cần kiểm tra exemplar path riêng, không coi việc Grafana không hiện trace link là mất toàn bộ histogram.

### 2.7. OTLP metric identity không chỉ có tên

Một metric stream còn có **Resource attributes**, instrumentation scope, data point attributes, name, unit, type và temporality. Khi ánh xạ sang Prometheus, resource attributes có thể thành **job/instance**, **target_info** hoặc labels được promote. Hai OTel streams có cùng metric name nhưng khác units/types không được gộp bừa sau name translation: có thể dẫn đến **series collision**, mixed sample types hoặc quantiles sai.

## 3. Explicit histogram → classic Prometheus histogram

### 3.1. Chuyển bucket riêng thành bucket tích lũy

Với OTel **[2,3,4,1]**:

~~~text
OTel bucket 0 = 2    -> Prom le="0.1" = 2
OTel bucket 1 = 3    -> Prom le="0.5" = 2+3 = 5
OTel bucket 2 = 4    -> Prom le="1.0" = 2+3+4 = 9
OTel bucket 3 = 1    -> Prom le="+Inf" = 2+3+4+1 = 10
~~~

**Công thức:** CumulativeBucket(i) = tổng BucketCounts(0..i). Đây là chuyển đổi **không làm mất thông tin counts** nếu mọi buckets, count và metadata đều được giữ chính xác.

### 3.2. Exposition classic giả định

Theo default normalization thông dụng, metric OTel **http.server.request.duration** với unit s có thể trở thành **http_server_request_duration_seconds**; cách dịch tên/phụ tố phụ thuộc translation_strategy và phiên bản, không phải một tên bất biến.

~~~text
# HELP http_server_request_duration_seconds Request duration
# TYPE http_server_request_duration_seconds histogram
http_server_request_duration_seconds_bucket{http_route="/checkout",le="0.1"} 2
http_server_request_duration_seconds_bucket{http_route="/checkout",le="0.5"} 5
http_server_request_duration_seconds_bucket{http_route="/checkout",le="1.0"} 9
http_server_request_duration_seconds_bucket{http_route="/checkout",le="+Inf"} 10
http_server_request_duration_seconds_sum{http_route="/checkout"} 3.40
http_server_request_duration_seconds_count{http_route="/checkout"} 10
~~~

**Bản này chỉ minh họa đúng về cấu trúc**: data point OTel phải là **CUMULATIVE** tương ứng. Đừng cầm 10 observations của một delta window rồi expose lặp theo mỗi scrape như cumulative counter. Dấu nháy/names/units cần được xác minh ở exporter thật.

### 3.3. Số series và cardinality

Classic histogram với **B explicit bounds** thường sinh:

~~~text
B+1 bucket series (gồm +Inf)
+1 _sum
+1 _count
= B+3 float time series / labelset
~~~

Với 10 explicit bounds và 12.000 labelsets:

~~~text
13 series × 12.000 = 156.000 active series
~~~

Chưa kể series churn, exemplars, target_info và những metrics khác. Khi migrate sang NHCB/native histogram, số lượng series có thể giảm nhưng **không tự xóa chi phí buckets, query CPU hoặc dữ liệu historical blocks đang giữ**.

### 3.4. Quy tắc kiểm định của classic

- Các **_bucket{le}** trong một labelset không được giảm khi le tăng (monotonic cumulative buckets).
- **_bucket{le="+Inf"}** phải phù hợp với **_count**, theo cùng identity/time.
- **_sum** có unit của measurement, còn _count là observations.
- Với counter histogram thu thập thời lượng dương, qua thời gian **bucket counts** thường tăng trừ khi counter reset.
- Histogram có giá trị âm: không mặc định _sum là counter đơn điệu; cần hiểu semantics trước khi áp rate cho sum.

### 3.5. Một số lỗi chuyển đổi kinh điển

| Lỗi | Hậu quả |
|---|---|
| Đưa [2,3,4,1] trực tiếp vào le buckets | Bucket le=0.5 giảm? Histogram không hợp lệ |
| Không có +Inf bucket | histogram_quantile trả thiếu/sai; kiểm tra count |
| Dùng _count=9 thay vì 10 | Mất observation cuối và sai denominator |
| Đổi unit ms→s không nhất quán giữa bounds và sum | Quantile lệch 1000 lần |
| _bucket là delta nhưng đặt thành cumulative | rate() tưởng counter reset, error budget sai |
| Labels khác nhau giữa bucket/sum/count | Không ghép được cùng histogram identity |
| Tự tạo histogram_quantile(avg(p95 từng pod)) | Không phải p95 toàn population |

### 3.6. PromQL cho classic

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**le** phải giữ trong aggregation để histogram_quantile nhận biết ranh giới. **rate trước sum** giúp xử lý counter resets từng series. Đối với tỷ lệ requests nhanh hơn threshold bằng một bucket có sẵn, có thể lấy rate bucket đã chọn chia rate count theo service.

### 3.7. Không suy được raw observations

Histogram chuyển đổi giữ thống kê **đếm/sum và bucket distribution**, không giữ từng raw request latency. Từ 10 observations gom trong buckets, không thể khôi phục chính xác p95 nếu percentile nằm bên trong bucket; histogram_quantile phải **ước lượng/interpolate** trong bucket. Việc đổi classic↔NHCB không làm xuất hiện lại raw events đã bị gom.

## 4. ExponentialHistogram → Prometheus native histogram

### 4.1. Cấu trúc khác explicit bounds

OpenTelemetry ExponentialHistogram sử dụng những buckets mà ranh giới được quyết định bằng **scale**. Bucket growth factor:

~~~text
base = 2 ^ (2 ^ (-scale))
~~~

Với scale=0, base=2. Với scale=3, base≈1.0905, nghĩa là giữa 1 và 2 có 8 buckets. Scale cao hơn cho độ phân giải lớn hơn, đổi lại khả năng cần nhiều buckets/bộ nhớ.

Một OTLP ExponentialHistogram data point có thể gồm:

~~~text
AggregationTemporality: CUMULATIVE
Count: 500
Sum: 104.5
Scale: 3
ZeroCount: 5
ZeroThreshold: 0
Positive: Offset, BucketCounts[]
Negative: Offset, BucketCounts[]
StartTimeUnixNano / TimeUnixNano
Min/Max: optional
Exemplars: optional
~~~

**Ví dụ chỉ minh họa các trường**, không phải một payload có bucket counts hợp lệ đầy đủ cho count=500.

### 4.2. Dạng buckets khác classic

| Thuộc tính | OTel explicit histogram | OTel exponential histogram |
|---|---|---|
| Ranh giới | Danh sách **ExplicitBounds** | Tính từ **Scale, Offset**, zero bucket |
| BucketCounts | Số mỗi bucket, không tích lũy | Số mỗi bucket, không tích lũy |
| Dải âm và dương | Theo explicit boundaries | Positive/Negative riêng, ZeroCount |
| Bucket precision | Phụ thuộc bounds đã chọn | Sai số tương đối theo scale |
| Prometheus representation | Classic _bucket/_sum/_count hoặc NHCB | Native histogram chuẩn exponential |
| Query classic _bucket | Có khi output classic | **Không có tự động** nếu output native |
| Count/sum trong PromQL | _count/_sum | histogram_count()/histogram_sum() |

OTel ExponentialHistogram **không có một nhãn le** ứng với mỗi bucket như classic Prometheus; muốn sử dụng classic queries phải thực hiện conversion được backend hỗ trợ, với một bucket layout approximated/selected và mất một phần precision.

### 4.3. Scale compatibility và downscaling

Theo native histogram spec, Prometheus chuẩn hóa standard exponential schemas trong phạm vi **-4..8**:

- OTel scale **3** có thể ánh xạ sang native schema 3.
- OTel scale **>8** được **downscale** về schema tương thích, thường 8, làm giảm độ phân giải nhưng có thể giữ tổng phân bố qua cộng buckets.
- OTel scale **< -4** không được một số converter/native schema tiếp nhận, có thể bị **drop/reject**.
- Có thể có các giới hạn zero threshold, số buckets, negative/positive buckets và các lựa chọn ingestion cụ thể theo phiên bản.

Không cố “nâng scale lại sau ingest” để phục hồi precision đã bị gộp trước đó. Khi ép một ExponentialHistogram về classic explicit boundaries, phải đánh giá sai số/luật bucket rounding, không hứa đó là phép đổi chính xác.

### 4.4. Conversion preserving semantics không đơn giản là đổi tên

OpenTelemetry scale/offset dùng dense bucket arrays; Prometheus native dùng sparse spans/deltas, có hệ quy chiếu bucket indexes và counter reset hints khác. Converter còn phải xử lý ZeroCount, Sum, Count, timestamps, NaN, negative observations và cumulative temporality.

Trong OTel→native, **không chỉ thay metric name**. Một exporter không có implementation conversion tương thích thì mặc định phải coi histogram type **chưa hỗ trợ**, dù exporter nhận OTLP message.

### 4.5. Native histogram có một metric name chính

Một stream native histogram thường được query với base name:

~~~promql
http_server_request_duration_seconds
~~~

Không mặc định có các float series cùng tên kèm **_bucket, _sum, _count**. Các chức năng tính Count/Sum từ native histogram là:

~~~promql
histogram_count(http_server_request_duration_seconds)
~~~

~~~promql
histogram_sum(http_server_request_duration_seconds)
~~~

Và rate theo thời gian:

~~~promql
histogram_count(
  rate(http_server_request_duration_seconds[5m])
)
~~~

Đây là khác biệt quan trọng nhất khi migrates classic→native: dashboard cũ query **_bucket** có thể rỗng dù dữ liệu native đã được ingest hợp lệ.

### 4.6. PromQL native p95 toàn service

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Không thêm **le** vì native histogram không dùng le label như classic. Aggregation **sum** áp lên native histogram samples và có điều kiện tương thích bucket schemas/boundaries. Để tính mean latency:

~~~promql
sum by (service) (
  histogram_sum(rate(http_server_request_duration_seconds[5m]))
)
/
sum by (service) (
  histogram_count(rate(http_server_request_duration_seconds[5m]))
)
~~~

**Mean** là average observation, không phải p95. Khi denominator bằng 0, expression cần cách xử lý phù hợp dashboards/alerts thay vì giả số 0ms.

### 4.7. Exponential histogram và negative observations

OTel ExponentialHistogram có Positive, Negative và Zero buckets. Không mọi client/backend cũ đều hỗ trợ đầy đủ negative ranges; việc conversion không hợp lệ có thể drop một phần/series, ảnh hưởng **Count** và quantile.

Latency measurements thông thường không âm, nhưng metric về biến thiên signed values có thể âm. Không áp chính sách “all observations >=0” cho mọi histogram metrics chỉ vì người dùng thường đo duration.

### 4.8. Exemplars trên native path

Ngay cả khi Collector **prometheus exporter** hỗ trợ ExponentialHistogram→native, README hiện hành ghi **native histogram exemplars chưa được exporter đó hỗ trợ**. Một pipeline khác có thể hỗ trợ exemplars ở chặng riêng.

Khi kiểm chứng, chia điều kiện:

1. Native bucket/count/sum giữ đúng.
2. Exemplars còn/không còn theo component cụ thể.
3. Trace context liên kết đúng trong Grafana/backend.
4. Không đánh dấu histogram data loss chỉ vì exemplar chưa hiện.

### 4.9. Native histogram ổn định không đồng nghĩa mọi ingest path tự bật

Prometheus native histogram được đưa vào từ v2.40 dưới dạng experimental và trở thành **stable từ v3.8**. Nhưng trong các phiên bản 3.x, **scrape native histograms qua /metrics vẫn cần điều kiện scrape_native_histograms và giao thức hỗ trợ**; những cờ cũ có thể trở thành no-op ở phiên bản mới.

Dữ liệu **OTLP/HTTP vào built-in receiver** là một ingress path khác, không dùng scrape config đó như công tắc chung. Phải kiểm tra **đường vào thực tế**, không chỉ server version.

## 5. NHCB: native histogram với custom buckets

### 5.1. NHCB là gì?

NHCB (*Native Histogram with Custom Buckets*) lưu bucket layout của **classic/OTel explicit histogram** dưới dạng một **native histogram sample**. Không cần phát sinh B+3 float series cho mỗi labelset khi chỉ ingest NHCB; trong query engine, nó dùng cùng nhóm hàm native histogram.

Có thể hiểu:

~~~text
OTel Histogram explicit bounds
  -> classic Prometheus histogram (default truyền thống)
  hoặc
  -> NHCB native sample (khi conversion được bật/hỗ trợ)
~~~

NHCB **không** biến explicit boundary layout thành exponential schema. Error của quantile vẫn dựa trên **explicit bucket widths**, còn độ hiệu quả lưu trữ/query có thể tương tự native histogram hơn.

### 5.2. Ví dụ chuyển đúng một explicit histogram

OTel:

~~~text
ExplicitBounds = [0.1, 0.5, 1.0]
BucketCounts   = [2, 3, 4, 1]
Count          = 10
Sum            = 3.40
~~~

Classic output:

~~~text
..._bucket{le="0.1"} = 2
..._bucket{le="0.5"} = 5
..._bucket{le="1.0"} = 9
..._bucket{le="+Inf"}= 10
..._sum              = 3.40
..._count            = 10
~~~

NHCB output (khái niệm):

~~~text
NativeHistogramSample:
  custom boundaries: [0.1, 0.5, 1.0]
  bucket counts: [2, 3, 4, 1]
  sum: 3.40
  count: 10
~~~

**NHCB không phải Prometheus text exposition với sáu dòng này**; đây là bảng minh họa internal sample, không phải format truyền có thể paste lên /metrics.

### 5.3. Cấu hình built-in Prometheus OTLP receiver

Với Prometheus phiên bản hỗ trợ tùy chọn này:

~~~yaml
otlp:
  convert_histograms_to_nhcb: true
~~~

Điều này điều khiển conversion của **OTLP explicit-bucket Histogram** khi Prometheus trực tiếp ingest OTLP. Default trên các tài liệu config hiện hành là **false** (classic); phải xác nhận đúng phiên bản server.

**Không nhầm** với:

~~~yaml
scrape_configs:
  - job_name: legacy-apps
    convert_classic_histograms_to_nhcb: true
~~~

Tùy chọn thứ hai chuyển **classic histograms được scrape** từ /metrics sang NHCB khi ingest, không phải OTLP push receiver switch. Hai flags khác vị trí và xử lý hai ingress paths khác nhau.

### 5.4. Migration classic→NHCB có thể làm panel rỗng

Nếu trước khi chuyển:

~~~promql
sum by (le, service) (
  rate(http_server_request_duration_seconds_bucket[5m])
)
~~~

được dùng rộng rãi, sau khi bật **convert_histograms_to_nhcb**, metric chính có thể chỉ tồn tại dạng histogram sample, còn **_bucket** float series không tiếp tục tăng hoặc chỉ còn lịch sử cũ.

Cần migrate queries sang:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds[5m])
)
~~~

rồi bọc histogram_quantile() khi cần percentile. Không kết luận mất dữ liệu trước khi kiểm tra base metric ở query API và sample type.

### 5.5. Tránh song song hai hình thức mà cộng đôi

Trong giai đoạn migration, một số collector/exporter hoặc Prometheus scrape settings có thể giữ **cả classic và NHCB**. Nếu dashboard cộng count từ cả hai phía:

~~~text
classic count rate = 100 requests/s
NHCB histogram_count(rate(...)) = 100 requests/s
sum cả hai = 200 requests/s  (double count!)
~~~

Hai representations có thể mô tả **cùng observations**. Phải chọn một làm nguồn chính cho SLO, và dùng dual representation để kiểm tra đối chiếu trong một khoảng rollout có thời hạn.

### 5.6. Custom bucket boundary mismatch

NHCB vẫn sử dụng explicit boundaries; nếu hai instances có boundaries khác nhau, việc aggregation có thể gặp vấn đề về compatibility, annotations hoặc giảm chất lượng phân bố. Thiết kế **bucket schema thống nhất** theo service/team trước khi sum across instances.

Native exponential schema thường có đặc tính downscale để merge tốt hơn, nhưng vẫn cần version và backend hỗ trợ. “Lưu dưới native representation” không đồng nghĩa mọi histogram với boundaries tùy ý đều merge hoàn hảo.

### 5.7. Khi nào chọn NHCB?

- Sẵn có explicit-bucket SDK histograms, muốn giảm số series float và giữ boundaries.
- Query/reporting layer, storage, remote-write path đã kiểm thử native/NHCB.
- Có lịch chuyển dashboards từ **_bucket/_sum/_count** sang histogram functions.
- Có cách kiểm tra no-double-count khi dual-write và kế hoạch rollback.

Không chọn NHCB chỉ vì giảm cardinality nếu backend export cuối còn chỉ hiểu classic histogram floats.

## 6. DELTA/CUMULATIVE và tính liên tục của histogram

### 6.1. Counter semantics của Prometheus cần chuỗi tích lũy

Ví dụ bốn khoảng thời gian, 5 seconds mỗi khoảng:

| T | Số requests trong khoảng | OTel DELTA Count | OTel CUMULATIVE Count |
|---|---:|---:|---:|
| 00:05 | 10 | 10 | 10 |
| 00:10 | 8 | 8 | 18 |
| 00:15 | 7 | 7 | 25 |
| 00:20 | 15 | 15 | 40 |

Nếu receiver ghi trực tiếp 10,8,7,15 vào counter _count, rate() có thể tưởng các lần giảm 10→8 và 8→7 là **resets**. Để có cumulative stream hợp lệ, converter phải duy trì **state** theo identity, cộng các delta windows và xử lý reset/start timestamp.

### 6.2. Delta→cumulative là bộ xử lý có trạng thái

~~~text
OTLP Histogram DELTA:
  T1: buckets A/B/C; count 10
  T2: buckets A/B/C; count 8

Stateful accumulator:
  T1: cumulative count 10
  T2: cumulative count 18

Prometheus classic _count:
  T1: 10
  T2: 18
~~~

Khi Collector restart hoặc cùng một stream bị chia qua hai Collector replicas không chia sẻ state, bộ tích lũy có thể **thiếu previous history**, không phân biệt mất interval và reset. Vì vậy loại processor, persistence, routing theo metric stream và nhiều replicas đều thuộc **hợp đồng chuyển đổi**.

### 6.3. Bộ xử lý Collector phù hợp

Collector contrib có **deltatocumulative processor** để chuyển delta data points sang cumulative (alpha/beta status, tên cấu hình và chi tiết phiên bản cần xác minh theo bản đang chạy). Ví dụ cấu hình nguyên tắc:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  delta_to_cumulative: {}

exporters:
  otlphttp/backend:
    endpoint: "https://otlp-backend.example.net"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative]
      exporters: [otlphttp/backend]
~~~

**Chú ý:** README của Collector contrib dùng **delta_to_cumulative** làm tên component trong phần cấu hình. Thư mục triển khai/source có tên **deltatocumulativeprocessor** nhưng đó không phải tên field YAML. Hãy dùng đúng **delta_to_cumulative** trong ví dụ này và xác minh binary/distribution của Collector thật sự chứa processor trước khi khởi động.

### 6.4. Cấu hình processor cần kiểm tra distribution

Một Collector contrib có processor tương ứng có thể dùng:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
~~~

Đây là phần cấu hình processor độc lập; chỉ kích hoạt khi được liệt kê trong **service.pipelines.metrics.processors** và binary thật có processor đó. Nhiều collectors phân phối tối giản không chứa mọi contrib processor. Tính năng này còn ở mức **alpha** theo tài liệu component đã tham chiếu; cần kiểm thử riêng việc duy trì state khi restart, late arrivals và HA.

**Trạng thái:** bộ tích lũy giữ samples gần đây trong memory và có thể mất state khi restart; max_stale điều khiển stream không hoạt động. Cần kiểm thử reset/duplicate intervals/late arrivals trong kiến trúc HA.

### 6.5. Đừng nhầm processor chiều ngược

- **deltatocumulative**: cộng DELTA thành CUMULATIVE — phù hợp khi đích kỳ vọng Counter cumulative.
- **cumulativetodelta**: lấy chênh giữa CUMULATIVE points để tạo DELTA — phù hợp hệ thống chỉ nhận delta, nhưng lại tạo stream không tương thích với exporter yêu cầu cumulative nếu đặt sau nó.

Một collector pipeline có cả hai processors mà không có lý do dữ liệu rõ ràng dễ sinh state gaps hoặc thay đổi reset semantics. Xác định **nguồn phát temporality**, đích nhận yêu cầu gì, rồi thêm tối thiểu phép chuyển đổi cần thiết.

### 6.6. Collector prometheus_remote_write exporter và delta

Theo README hiện hành, **Prometheus Remote Write Exporter** của Collector **drop non-cumulative monotonic, histogram, summary OTLP metrics**. Đây là ranh giới rất dễ bị bỏ sót.

Tình huống:

~~~text
SDK sends DELTA Histogram
  -> OTLP receiver: OK
  -> batch processor: OK
  -> prometheus_remote_write exporter: DROP non-cumulative
  -> remote backend: không thấy histogram
~~~

Nếu thêm delta→cumulative processor đúng, có thể bảo toàn histogram data để xuất, **nhưng cần route ổn định theo stream** và kiểm chứng phiên bản. Không dùng ý kiến “HTTP receiver trả 200” làm chứng cứ remote_write đã lưu dữ liệu.

### 6.7. Prometheus built-in OTLP receiver: trường hợp khác

Prometheus OTLP receiver có đường chuyển delta→cumulative **experimental** sau khi bật feature flag tương thích, theo hướng dẫn của Prometheus hiện hành. Không mặc định nó được bật hay ổn định trên mọi version:

~~~text
--web.enable-otlp-receiver
--enable-feature=otlp-deltatocumulative
~~~

Một phương án vận hành thường dễ kiểm soát hơn là phát **CUMULATIVE từ SDK** khi phù hợp, hoặc đặt converter stateful ở Collector có test và topology đúng. Khi dùng flag experimental, bắt buộc có thử nghiệm với restart/HA và phiên bản thật.

### 6.8. Chuyển cumulative→delta làm gì?

Nếu một backend khác chỉ chấp nhận delta, processor cumulativetodelta có thể chuyển cumulative counters/histograms dựa trên previous value. Bộ xử lý này cũng có state, initial value policies, reorder/restart concerns.

Không đưa output delta đó ngay vào Prometheus remote_write exporter mà mong classic _bucket/_count counter đúng, trừ khi có một bước delta→cumulative đúng sau đó — và nên tránh vòng chuyển đổi không cần thiết.

### 6.9. Reset khác mất interval

Hai tình huống:

~~~text
Case A: application restarts and new cumulative count begins at 0
Case B: Collector misses an OTLP interval but application continues
~~~

Case A cần nhận diện reset; Case B là gap, không tự cộng lại 0. OTel **StartTimeUnixNano** giúp biểu diễn tính liên tục, nhưng Collector/receiver implementation phải tôn trọng quy tắc temporal aggregation. Đánh giá test với restart, missing intervals và late points trước khi áp alert SLO.

### 6.10. Out-of-order và nhiều Collector replicas

Nhiều Collector replicas gửi cùng stream tới Prometheus có thể làm timestamp samples tới không theo thứ tự. Tài liệu Prometheus có hướng dẫn **storage.tsdb.out_of_order_time_window** để chấp nhận một số out-of-order samples trong OTLP ingestion, nhưng đây là **quyết định tốn tài nguyên và có tác động dữ liệu**, không phải sửa lỗi tạm thời theo kiểu tăng hạn lên vô hạn.

Việc receiver cho phép out-of-order **không khôi phục** data points đã bị exporter drop vì temporality sai và không xử lý HA dedup một cách tổng quát.

## 7. Ma trận hỗ trợ theo từng thành phần

### 7.1. Không có một ô “supports histogram = yes” cho toàn hệ thống

| Thành phần / đường dữ liệu | OTel explicit histogram | OTel ExponentialHistogram | Điều kiện mấu chốt |
|---|---|---|---|
| **OTel SDK** | Có nếu instrument/reader/aggregator hỗ trợ | Có nếu SDK view/aggregator hỗ trợ | Kiểm tra default aggregation/temporality theo SDK language |
| **Collector OTLP receiver** | Nhận OTLP point type | Nhận OTLP point type | Thành công ở receiver không bảo đảm exporter chuyển tiếp |
| **Collector processors** | Có thể batch/filter/transform/convert temporality | Tương tự | Sai type, filter hoặc state reset có thể drop/biến đổi |
| **Collector prometheus exporter** | Xuất classic exposition tùy translator | Có chuyển thành native histogram | Native cần protobuf scrape và Prometheus hỗ trợ; native exemplars có giới hạn |
| **Collector prometheus_remote_write exporter** | Classic hoặc NHCB tùy option/version | Native samples qua RW nếu receiver hỗ trợ | **Non-cumulative** OTLP histograms bị drop theo README; RW1/RW2 compatibility |
| **Collector prometheus receiver** | Scrape classic → OTLP Histogram | Scrape native → OTLP ExponentialHistogram | Cần scrape_native_histograms + PrometheusProto; gauge histograms có giới hạn |
| **Prometheus built-in OTLP receiver** | Classic mặc định hoặc NHCB có option | Native histogram | OTLP/HTTP flag; delta handling có điều kiện |
| **Prometheus scrape manager** | Classic hoặc convert NHCB | Native nếu scrape protocol/config cho phép | Đường /metrics khác built-in OTLP receiver |
| **Prometheus TSDB + PromQL** | Classic float series hoặc NHCB | Native histogram sample | Đúng query functions, schema, labels và phiên bản |
| **Prometheus remote_write sender** | Gửi classic floats; NHCB theo khả năng backend | Gửi native histogram nếu hỗ trợ/config | Xem send_native_histograms, RW message version |
| **Remote backend** | Thường có classic, NHCB tùy backend | Tùy backend/version/schema | Cần kiểm tra ingest, retention, query, remote dedup |
| **Grafana datasource/panel** | Query classic histogram via PromQL | Query native histogram qua backend | Panel/transform/query editor có thể có giới hạn; kiểm tra query trực tiếp |

Ma trận là **khung kiểm tra chứ không thay thế bảng phiên bản cụ thể**. Một thành phần có hỗ trợ OTLP Metrics nhưng chưa hỗ trợ native histogram ở exporter là tình huống có thật, và có thể giữ được metrics thông thường trong khi histogram bị drop.

### 7.2. “Nhận” và “xuất” là hai vai trò khác nhau

**OTLP Receiver** xử lý message và chuyển thành internal metrics, còn **Prometheus Exporter** chọn cách biểu diễn samples ra HTTP /metrics. **Prometheus Remote Write Exporter** lại đóng gói request protobuf và đẩy tới receiver remote.

Không suy “OTel Collector có Prometheus receiver” thì tự động có Prometheus remote-write receiver. Các components có **ID, binary inclusion, config và version khác nhau**.

### 7.3. Prometheus version là điều kiện cần nhưng không đủ

Một Prometheus server hiện đại có thể hỗ trợ native histograms ổn định, nhưng:

- Native scrape qua protobuf có thể chưa bật.
- OTLP HTTP receiver chưa bật flag.
- Collector exporter đang drop delta.
- Remote-write receiver không hiểu NHCB/native.
- Grafana panel đang query tên _bucket cũ.
- Query engine có mixed float/native samples trong một range (PromQL rate() có thể bỏ element kèm cảnh báo).
- Histogram schema thay đổi khiến aggregation warning.

Từng hop cần **test một histogram mẫu**, không dùng một dòng “Prometheus >= v3.x” để bảo đảm end-to-end.

### 7.4. Bộ thông tin cần thu thập khi kiểm tra compatibility

~~~text
Source:
  SDK language + version, instrument + aggregation/View
  Histogram type, unit, explicit bounds hoặc scale
  Temporality + StartTimeUnixNano, resource/attributes, exemplars

Collector:
  binary distribution/version + component names/versions
  receivers, processors, exporters, feature gates
  Pipeline ordering, retries, sending queue, batch/dedup

Transport:
  OTLP/gRPC hay OTLP/HTTP; scrape protocol hay RW1/RW2
  TLS/auth, endpoint path, payload format

Prometheus/backend:
  version, flags, OTLP config, scrape config
  native/NHCB ingest, remote-write send/receive support
  retention, query API, TSDB warnings

Query:
  classic _bucket hay native sample
  dashboard query, aggregation, panel version
  data gaps, sample types, units và result warnings
~~~

Chỉ khi có các giá trị trên mới xác định được một sự cố là **không hỗ trợ**, **chưa bật**, **cấu hình sai**, **drop**, **label mismatch** hay **query không phù hợp**.

## 8. Pipeline A: OTLP/HTTP trực tiếp vào Prometheus

### 8.1. Built-in OTLP receiver khác remote-write receiver

Prometheus có endpoint nhận **OTLP Metrics HTTP**, mặc định không mở. Khi server chạy với:

~~~text
--web.enable-otlp-receiver
~~~

nó cung cấp:

~~~text
POST /api/v1/otlp/v1/metrics
~~~

Đây **không phải** /api/v1/write của Prometheus Remote Write và **không phải OTLP/gRPC port 4317**. SDK/Collector phải gửi OTLP/HTTP protobuf đến đúng endpoint, trừ khi có gateway chuyển đổi giao thức.

### 8.2. Cấu hình Prometheus lab

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - service.name
    - service.namespace
    - service.instance.id
    - deployment.environment.name
    - k8s.namespace.name
  convert_histograms_to_nhcb: false

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

Đây là YAML minh họa cho phiên bản hỗ trợ các fields, chưa phải deployment production đầy đủ. Flag **--web.enable-otlp-receiver** cần cấu hình ở lệnh khởi động riêng.

- **convert_histograms_to_nhcb: false** chuyển OTel explicit histogram theo đường OTLP thành **classic histogram** (default hiện hành).
- ExponentialHistogram cumulative chuyển thành **native histogram** khi nhận/convert thành công.
- **translation_strategy** quyết định normalize metric names, units, suffixes và label keys.
- **promote_resource_attributes** giúp group theo service/namespace nhưng tăng cardinality với IDs biến động.

Đổi sang **convert_histograms_to_nhcb: true** là một thay đổi representation lớn, phải migrate queries và kiểm tra backend tương thích.

### 8.3. SDK và endpoint base

Ví dụ biến môi trường lab:

~~~bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:9090/api/v1/otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
export OTEL_SERVICE_NAME=checkout
~~~

Theo hướng dẫn Prometheus, endpoint metrics này dùng như **base path**, exporter thêm **/v1/metrics** để gọi:

~~~text
http://localhost:9090/api/v1/otlp/v1/metrics
~~~

Cách nối path phụ thuộc exporter/SDK cụ thể, đặc biệt khi phân biệt per-signal endpoint và generic endpoint. Xác minh URL thực qua logs; không thêm trùng path tín hiệu hoặc dùng nhầm OTLP/gRPC.

### 8.4. Collector nhận gRPC, xuất OTLP/HTTP

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  otlphttp/prometheus:
    endpoint: "http://prometheus-lab:9090/api/v1/otlp"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/prometheus]
~~~

Exporter **otlphttp** dùng base endpoint, không phải endpoint remote-write protobuf. HTTP plaintext chỉ dành cho lab có network cô lập; production cần TLS, authz và giới hạn ingress.

**batch processor không sửa DELTA thành CUMULATIVE**. Nếu source gửi delta, cần xử lý đúng tại Collector hoặc receiver experimental feature.

### 8.5. Kiểm tra sample type

Với OTLP explicit histogram **classic**:

~~~promql
http_server_request_duration_seconds_bucket
~~~

~~~promql
http_server_request_duration_seconds_count
~~~

Với **NHCB** hoặc **native exponential histogram**:

~~~promql
http_server_request_duration_seconds
~~~

~~~promql
histogram_count(http_server_request_duration_seconds)
~~~

Nếu một metric được migrate classic→native, query dạng **_bucket** có thể rỗng trong khi base histogram sample vẫn đúng. Kiểm tra sample type trong query API/PromQL thay vì chỉ autocomplete.

### 8.6. Resource attributes và labels

OTel Resource ví dụ:

~~~text
service.name=checkout
service.instance.id=pod-123
k8s.namespace.name=payments
deployment.environment.name=prod
~~~

Không có bảo đảm **k8s_namespace_name** xuất hiện trên mọi histogram metric nếu receiver/exporter không promote attribute. Prometheus có cơ chế **target_info** giữ metadata của OTel Resource, đồng thời chuẩn hóa các identifying service attributes thành job/instance theo chính sách OTLP receiver.

Promote tất cả resource attributes có thể gây series churn khi Pod/instance IDs đổi. Chọn nhãn cần thiết cho PromQL và để các thuộc tính không cần trên target_info khi phù hợp.

### 8.7. Delta handling có điều kiện

Prometheus có feature **otlp-deltatocumulative** experimental cho OTLP receiver:

~~~text
--enable-feature=otlp-deltatocumulative
~~~

Không mặc định **--web.enable-otlp-receiver** khiến mọi DELTA Histogram được chuyển an toàn trên mọi version. Khi bật stateful converter, cần test restart, replicas, late points và reset behavior.

### 8.8. Out-of-order ingestion là vấn đề khác

~~~yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
~~~

Tài liệu Prometheus nêu 30 phút như ví dụ khi Collector batching/multi replicas gây lệch thứ tự. Đây là **quyết định tốn tài nguyên**, không tự sửa temporality sai, nhãn trùng hay data points đã bị drop.

### 8.9. Kiểm tra payload đúng format

OTLP/HTTP protobuf endpoint cần payload hợp lệ, không phải Prometheus text exposition hoặc JSON tùy ý. Một curl POST text sai mà bị 400/415 không chứng minh receiver không hỗ trợ histogram. Dùng SDK/Collector đúng protocol và kiểm tra status, logs, sample type sau ingest. HTTP 2xx ở Collector không bảo đảm samples đã được backend lưu nếu exporter có retry/drop.

## 9. Pipeline B: Collector prometheus exporter → Prometheus scrape

### 9.1. Đây là đường pull

~~~mermaid
flowchart LR
  App["OTel SDK"] -->|"OTLP"| R["Collector OTLP receiver"]
  R --> P["Processors"]
  P --> E["Collector prometheus exporter<br>/metrics"]
  E -->|"Prometheus scrape"| PM["Prometheus TSDB"]
  PM --> Q["PromQL / Grafana"]
~~~

Collector **expose** /metrics, còn Prometheus chủ động **scrape**. Không sử dụng built-in Prometheus OTLP receiver hoặc Prometheus remote-write receiver trừ khi đã cấu hình riêng.

### 9.2. Collector exporter dạng pull

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: "0.0.0.0:9464"
    enable_open_metrics: true
    send_timestamps: false
    translation_strategy: UnderscoreEscapingWithSuffixes

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
~~~

Các fields dựa trên Collector prometheus exporter README; phải xác minh binary chứa exporter và tên option theo version.

- **enable_open_metrics: true** ảnh hưởng OpenMetrics exposition và exemplars theo tài liệu, **không tự bật native histogram scrape** ở Prometheus.
- **send_timestamps: false** khiến Prometheus dùng scrape time khi exporter không cung cấp explicit sample timestamps.
- Một Collector prometheus exporter thường giữ cache các metrics gần nhất để phục vụ pull; nếu source ngừng gửi, expiration/staleness behavior cần kiểm tra.
- OTLP DELTA vẫn cần kiểm chứng temporality, không mặc định mọi SDK mode sẽ chuyển thành classic cumulative hợp lệ.

### 9.3. Prometheus scrape job cho classic

~~~yaml
scrape_configs:
  - job_name: otel-collector-prometheus
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["otel-collector-lab:9464"]
~~~

Prometheus có thể ingest classic **_bucket/_sum/_count** từ exposition hợp lệ, sau đó query theo tên đã được translation.

### 9.4. Nếu cần scrape native histogram từ Collector

Collector prometheus exporter có hỗ trợ **OTel ExponentialHistogram → Prometheus native histogram**. Để Prometheus scrape native sample (trong các phiên bản yêu cầu protobuf):

~~~yaml
scrape_configs:
  - job_name: otel-collector-native
    scrape_interval: 15s
    scrape_native_histograms: true
    scrape_protocols:
      - PrometheusProto
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets: ["otel-collector-lab:9464"]
~~~

Bắt buộc kiểm tra **Collector exporter version**, khả năng content negotiation và Prometheus scrape protocol thực. Không tin rằng text exposition cũ có thể mang native histogram đầy đủ chỉ vì metric name tồn tại.

### 9.5. Native exemplars có giới hạn riêng

README Collector prometheus exporter hiện ghi **không hỗ trợ exemplars cho native histogram** trên exporter này. Vì vậy một pipeline có thể bảo toàn native count/sum/buckets nhưng không còn exemplar/trace link.

Không nhầm mất exemplar với mất toàn bộ histogram. Nếu trace exemplars là yêu cầu, chọn đường đi hỗ trợ exemplars end-to-end và kiểm tra nó độc lập.

### 9.6. Multiple Collector replicas có thể nhân đôi dữ liệu

Hai Collector replicas cùng nhận một OTel metric rồi cùng expose /metrics:

~~~text
Collector A /metrics -> Prometheus target instance=A
Collector B /metrics -> Prometheus target instance=B
~~~

Nếu Prometheus scrape cả hai và hai streams cùng quan sát một workload, query aggregate có thể **double-count**. Nếu các requests được load-balanced giữa collectors theo nhiều intervals mà exporter có state, stream có thể bị ngắt/thiếu. Cần sticky routing, sharding hoặc dedup theo kiến trúc được chứng minh, không mặc định HA receiver replicas tự xử lý.

### 9.7. Khi nào dùng đường pull?

- Đã có Prometheus scrape infrastructure, muốn OTel metrics được expose như một target.
- Muốn cấu hình discovery, relabeling, scrape timeout/limits từ Prometheus.
- Collector exporter có support và chuyển đổi histogram đúng.
- Chấp nhận việc OTLP source export cadence và Prometheus scrape cadence **không trùng**; một exporter có thể expose lại point gần nhất nhiều lần hoặc chờ point mới.

Không dùng đường này nếu yêu cầu là giữ **mọi OTLP sample timestamp** không bị resample khi scrape hoặc cần ingest push với rất nhiều collectors mà không thể quản lý targets.

## 10. Pipeline C: Collector prometheus_remote_write exporter

### 10.1. Đường đẩy samples vào backend remote

~~~mermaid
flowchart LR
  App["OTel SDK"] -->|"OTLP"| R["Collector OTLP receiver"]
  R --> Proc["Batch / delta→cumulative nếu cần"]
  Proc --> PRW["prometheus_remote_write exporter"]
  PRW -->|"Remote Write protobuf HTTP"| Backend["Remote metrics backend"]
  Backend --> Query["PromQL API / Grafana"]
~~~

Exporter này gửi **Prometheus Remote Write request** tới backend, không expose /metrics và không tự là một backend TSDB. Receiver đích phải hỗ trợ protocol version, sample type, labels, ingestion limits và retention đã cam kết.

### 10.2. Một cấu hình Collector căn bản

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"

processors:
  batch: {}

exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-backend.example.net/api/v1/write"
    translation_strategy: UnderscoreEscapingWithSuffixes
    convert_explicit_histograms_to_nhcb: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus_remote_write]
~~~

Địa chỉ và đường dẫn giả định; endpoint thực có thể thuộc backend khác, ví dụ Cortex/Mimir. HTTPS/auth/TLS/tenant header phải được cấu hình theo chính sách. Binary Collector và component version phải hỗ trợ **prometheus_remote_write** (tên có gạch dưới theo tài liệu hiện hành; alias cũ có thể deprecated).

### 10.3. Ngưỡng rơi data DELTA

README Collector prometheus_remote_write exporter hiện cảnh báo **non-cumulative monotonic, histogram và summary OTLP metrics bị drop**.

~~~text
SDK sends DELTA Histogram
  -> OTLP Receiver: success
  -> Batch: success
  -> PRW exporter: drops non-cumulative
  -> Receiver backend: no histogram series
~~~

Cần đổi nguồn sang CUMULATIVE hoặc thêm **delta_to_cumulative** processor có state và route ổn định:

~~~yaml
processors:
  delta_to_cumulative:
    max_stale: 5m
  batch: {}

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative, batch]
      exporters: [prometheus_remote_write]
~~~

Đây là **đoạn mở rộng** để ghép vào config mục 10.2, không phải một cấu hình độc lập đầy đủ. Bộ processor còn alpha theo tài liệu; cần test Collector restart, nhiều replicas và missing intervals.

### 10.4. Explicit histogram: classic hay NHCB?

Exporter có tùy chọn:

~~~yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-backend.example.net/api/v1/write"
    convert_explicit_histograms_to_nhcb: true
    keep_classic_histograms: false
~~~

Khi bật, OTel explicit-bucket Histogram có thể xuất thành **NHCB** thay vì classic _bucket/_sum/_count. Khi backend chỉ hiểu classic, giữ **false**. Tùy chọn **keep_classic_histograms: true** có thể phát cả classic và NHCB trong thời kỳ migration, nhưng cần tránh double-count và bảo đảm backend nhận cả hai.

Nếu OTLP histogram **không có Sum**, tài liệu exporter nêu một số conversion sang NHCB không thực hiện; cần kiểm tra dropped/failed data points thay vì mặc định count vẫn được giữ.

### 10.5. ExponentialHistogram → native qua Remote Write

OpenTelemetry ExponentialHistogram có thể được translator thành Prometheus native histogram. Nhưng để đến backend cần:

1. OTel exporter nhận **cumulative** ExponentialHistogram hợp lệ.
2. Translator hỗ trợ **scale/zeroCount/signed buckets**; scale ngoài phạm vi có thể được downscale/drop.
3. Remote Write protobuf message được chọn có khả năng mang native histogram.
4. Backend receiver chấp nhận native histogram schema/feature.
5. Query frontend/storage giữ native samples và PromQL functions đúng.
6. Labels/unit/timestamps không bị thay gây collision.

Với **Remote Write 1.0**, native histogram fields được mở rộng và backend cần hỗ trợ; với **Remote Write 2.0**, việc mang histogram và metadata là phần định dạng mới nhưng compatibility giữa collector exporter và receiver phải được kiểm tra đặc biệt.

### 10.6. Remote Write 1.0/2.0 không được suy đoán hỗ trợ

Collector exporter README hiện nêu default protobuf message là **prometheus.WriteRequest** (RW1). Option **io.prometheus.write.v2.Request** cho RW2 còn có feature-gate/implementation maturity constraints và không thể bật vô điều kiện trong mọi binary.

Không chọn RW2 chỉ vì nó hỗ trợ native histograms về mặt specification. Nếu receiver chỉ hỗ trợ RW1 hoặc phiên bản exporter RW2 chưa đầy đủ, việc nâng message có thể làm request bị reject và mất data qua queue/retry horizon.

### 10.7. Không copy nhầm cờ của Prometheus server

**Prometheus server** dùng remote_write config có option như **send_native_histograms** theo version. **Collector prometheus_remote_write exporter** là một component khác, với option **convert_explicit_histograms_to_nhcb**, **keep_classic_histograms**, queue và protobuf_message.

Không đặt **send_native_histograms** trong Collector exporter rồi kỳ vọng nó có tác dụng trừ khi schema của component phiên bản ấy thực sự có field đó.

### 10.8. Queue/retry không tạo full backup

Collector exporter có queue, retry và tùy chọn WAL, nhưng nếu không cấu hình persistence hoặc outage vượt giới hạn, samples có thể bị drop. HTTP 2xx ở backend chỉ chứng minh request được nhận theo contract, không phải backup đầy đủ mọi interval.

Một **histogram bị drop vì temporality** không được phục hồi chỉ bằng tăng số consumers, queue size hoặc retry backoff. Phải sửa semantic converter hoặc input temporality.

### 10.9. Kiểm tra backend nhận native/NHCB

Một acceptance test tốt:

~~~text
Input CUMULATIVE explicit histogram
  expect classic OR NHCB per chosen export option
Input CUMULATIVE exponential histogram
  expect native histogram sample
Input DELTA explicit histogram
  expect explicit conversion or documented drop
Input with exemplar
  expect documented exemplar path, not assumed
Input with unknown schema/scale
  expect error/reject/downscale behavior documented
~~~

Phải query backend theo **actual metric name, labels, timestamps** và compare Count/Sum/buckets. Không chỉ xem metrics ingestion counter trên Collector mà kết luận native histogram được lưu bền vững.

## 11. Pipeline D: Collector prometheus receiver → OTLP exporter

### 11.1. Một hướng ngược với các pipeline OTLP push

~~~mermaid
flowchart LR
  M["Application /metrics"] -->|"Prometheus scrape"| R["Collector prometheus receiver"]
  R -->|"Internal OTel metrics"| E["OTLP exporter"]
  E -->|"OTLP HTTP/gRPC"| B["OTLP backend"]
~~~

Collector prometheus receiver **scrape Prometheus exposition** rồi tạo OTLP data points. Nó không phải endpoint nhận Prometheus remote write và không tự chạy alert rules, recording rules hoặc remote_read như một Prometheus server hoàn chỉnh.

### 11.2. Collector receiver scrape classic và native

Một ví dụ lab với backend OTLP/HTTP:

~~~yaml
receivers:
  prometheus:
    config:
      global:
        scrape_interval: 15s
        scrape_native_histograms: true
        scrape_protocols:
          - PrometheusProto
          - OpenMetricsText1.0.0
          - PrometheusText0.0.4
      scrape_configs:
        - job_name: application
          static_configs:
            - targets: ["app-lab:9091"]

processors:
  batch: {}

exporters:
  otlphttp/backend:
    endpoint: "https://otlp-backend.example.net"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlphttp/backend]
~~~

Ví dụ này giả định Collector distribution có **prometheus receiver**, exporter otlphttp và backend hỗ trợ OTLP/HTTP. Target và TLS credentials chỉ minh họa. Native scrape yêu cầu protobuf path/flag đúng theo version.

### 11.3. Classic→OTLP explicit histogram: phải trừ các buckets

Một classic sample family:

~~~text
le="0.1" 2
le="0.5" 5
le="1.0" 9
le="+Inf" 10
_sum=3.40
_count=10
~~~

Receiver chuyển thành OTLP Histogram:

~~~text
ExplicitBounds = [0.1,0.5,1.0]
BucketCounts = [2,3,4,1]
Count=10
Sum=3.40
~~~

Tức là **sai phân hai cumulative buckets liên tiếp** để lấy counts riêng. Không copy [2,5,9,10] thành OTLP bucketCounts vì sẽ nhân tổng Count lên 26, sai dữ liệu.

### 11.4. Native→OTLP ExponentialHistogram: có điều kiện

README Collector prometheus receiver hiện mô tả native integer **counter** histograms được chuyển sang **OTLP ExponentialHistogram** khi scrape native enabled với supported protobuf protocol. **Native gauge histograms** có hạn chế và có thể bị drop; khi source expose cả classic+native, receiver có chính sách ưu tiên native.

Một số chọn lựa như **always_scrape_classic_histograms** có thể ảnh hưởng data path; cần version-specific test. Không nói mọi native sample flavor sẽ chuyển ngược hoàn chỉnh sang OTLP.

### 11.5. Không phải Prometheus server thay thế toàn bộ

Collector prometheus receiver hỗ trợ scrape/discovery/relabeling, nhưng README nêu các cấu hình nâng cao như **alerting, remote_read, remote_write, rule_files** không được receiver này dùng như một Prometheus full server.

Ngoài ra, nếu chạy nhiều Collector replicas với cùng scrape config, có thể **scrape targets nhiều lần** trừ khi có target allocator/sharding phù hợp. Khi gửi tất cả outputs tới cùng backend OTLP, trùng target identity có thể double-count. Phải chứng minh cách phân chia targets hoặc HA dedup ở backend.

### 11.6. Kiểm tra đúng chặng reverse translation

Theo thứ tự:

1. Source /metrics có classic buckets/sum/count hoặc native protobuf đúng.
2. Collector prometheus receiver thực sự scrape target (không chỉ process running).
3. Receiver output có **OTLP Histogram** hay **ExponentialHistogram** như kỳ vọng.
4. Delta/cumulative temporality output có ý nghĩa đúng.
5. OTLP exporter và backend nhận đúng type.
6. Backend query Count/Sum và histogram distribution đúng.
7. No duplicate do Collector replicas/counter reset.

**Collector prometheus receiver có native support** không tự chứng minh backend OTLP đích còn hỗ trợ ExponentialHistogram; phải test cả hai đầu.

## 12. Truy vấn PromQL, SLO và migration classic/native

### 12.1. Một histogram, hai nhóm biểu thức

**Classic float histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histogram (gồm NHCB):**

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Khác biệt quan trọng: classic cần **le**, native không có **le**. Cả hai chỉ đúng khi metric name/labels thật và stream thuộc **counter histogram** có cumulative temporality, có các mẫu đủ trong cửa sổ 5 phút.

### 12.2. Requests per second

Classic:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

Native:

~~~promql
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Các biểu thức đo **observations/s** của histogram; chúng có thể là requests/s nếu mỗi request tạo đúng một observation. Không tự coi histogram duration bao phủ mọi requests nếu instrumentation sampling hoặc filter chỉ ghi subset.

### 12.3. Mean duration

Classic:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

Native:

~~~promql
sum by (service) (
  histogram_sum(
    rate(http_server_request_duration_seconds[5m])
  )
)
/
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Đơn vị là seconds/observation nếu source unit đúng là seconds. Một đơn vị OTLP ms hoặc s bị dịch sai có thể làm biểu đồ lệch 1.000 lần mà mọi requests đều HTTP 2xx.

### 12.4. Tỷ lệ request không vượt 0.5s

Giả sử classic bucket có **le="0.5"**:

~~~promql
sum by (service) (
  rate(http_server_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
~~~

Đây là tỷ lệ observations có duration **≤ 0.5s**, với dữ liệu và labels đã chọn. Nếu bucket 0.5 không tồn tại, query rỗng không có nghĩa mọi requests vi phạm SLO.

Với native histogram có thể dùng:

~~~promql
histogram_fraction(
  -Inf, 0.5,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

Tùy bucket boundaries và schema, tỷ lệ native có thể là **ước lượng** khi threshold không trùng boundary; không tự kỳ vọng ra số chính xác tới nhiều chữ số thập phân.

### 12.5. Không lấy trung bình p95 của hai services

Giả sử:

~~~text
Service A: 1000 requests, p95=0.2s
Service B:   10 requests, p95=2.0s
Mean p95: 1.1s
~~~

**1.1s không phải p95 của 1.010 requests gộp lại.** Histogram quantile không gộp tuyến tính. Cần tổng hợp bucket distributions/histogram samples **trước** gọi histogram_quantile, giữ đúng service/region/tenant grouping.

Khi muốn SLO toàn service, sum các histograms (sau rate) cùng service across instances, không sum các p95 float kết quả.

### 12.6. Mixed float/native ở cùng một range

Trong quá trình migration có thể xảy ra:

~~~text
12:00 metric abc là float series
12:05 metric abc trở thành native histogram sample
12:10 query rate(abc[15m])
~~~

PromQL rate() với một range vector chứa **cả float và histogram samples** trong cùng element có thể **bỏ element** và đánh dấu warn-level annotation. Vì vậy dashboard rỗng ngay sau conversion không nhất thiết là mất toàn bộ data; cần kiểm tra query annotations và tách giai đoạn migration.

Không tái sử dụng cùng base metric name với loại data khác mà không có chiến lược chuyển dashboard/rules và quan sát warnings.

### 12.7. Các quy tắc aggregation cho native histograms

Khi sum native histograms, cần compatibility về bucket schema. Với standard exponential native histograms có thể downscale về schema chung trong điều kiện hợp lệ, nhưng custom-bucket NHCB có thể không tương thích khi boundaries khác nhau. Kết quả có thể bị bỏ/flag annotation hoặc đánh đổi độ phân giải.

Không ghi một số p95 không có thông báo lỗi rồi kết luận mọi input histograms đã được gộp thành công. Xem query warnings/annotations nếu có.

### 12.8. Recording rules cho hai representations

**Classic recording rule:**

~~~yaml
groups:
  - name: latency-classic
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (service, le) (
            rate(http_server_request_duration_seconds_bucket[5m])
          )
~~~

**Native recording rule:**

~~~yaml
groups:
  - name: latency-native
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service) (
            rate(http_server_request_duration_seconds[5m])
          )
~~~

Không tạo **hai rules cùng recording metric name** để mô tả classic bucket float và native histogram sample khi labels có thể collision. Đặt tên/loại rõ, kiểm tra rule evaluator của Prometheus version hỗ trợ histogram outputs.

### 12.9. Grafana và backend type support

Grafana Prometheus datasource có thể query Prometheus native histograms trên phiên bản được hỗ trợ, nhưng còn tùy backend, query editor, panel và transformations. Không đánh đồng:

- **Grafana query returns vector of histogram samples**;
- **Panel renders a p95 float from histogram_quantile**;
- **Heatmap supports histogram data representation**;
- **Exemplar trace link displays**.

Một panel đơn giản có thể không trực tiếp hiển thị histogram sample; thường dùng PromQL **histogram_quantile**, **histogram_count** hoặc **histogram_sum** tạo float result đúng ý nghĩa.

### 12.10. Migration plan classic → NHCB/native

Một quy trình không gây mất cảnh báo:

1. Inventory nguồn: OTLP explicit/exponential, temporality, unit, labels, boundaries.
2. Inventory consumers: Grafana dashboards, alerts, recording rules, downsampling/backfill, remote backend.
3. Kiểm chứng native ingest/query trên environment thử nghiệm.
4. Chọn cách migration: dual representation có hạn định hoặc cutover rõ giờ.
5. Dùng query classic và query native **so Count/Sum/quantile trên cùng population/time**.
6. Tránh cộng cả classic và native vào một aggregate.
7. Theo dõi mixed float/native annotations và OOO/rejection.
8. Đổi dashboards/recording rules/alerts có test.
9. Ghi start/end time của migration và retention lịch sử.
10. Có rollback config + query; đừng hứa convert ngược data đã lưu không mất thông tin.

### 12.11. So Count/Sum trước quantile

Một percentile có thể khác một ít do bucket interpolation nhưng **Count/Sum rates** nên phù hợp (trong độ trễ/temporal alignment cho phép) giữa pipeline classic và native khi cùng input.

Nếu Count rate khác 40% giữa hai bên, đừng so p95 trước: kiểm tra drop/duplicate, temporality, label grouping và sample timestamps. Nếu Count/Sum tương đương nhưng p95 khác, kiểm tra bucket schema và quantile interpolation.

### 12.12. Bảng truy vấn để điều tra nhanh

| Mục tiêu | Classic | Native/NHCB |
|---|---|---|
| Data tồn tại | base_bucket | base |
| Count | base_count | histogram_count(base) |
| Sum | base_sum | histogram_sum(base) |
| Observation rate | rate(base_count[5m]) | histogram_count(rate(base[5m])) |
| Mean | rate(base_sum)/rate(base_count) | histogram_sum(rate(base))/histogram_count(rate(base)) |
| p95 | histogram_quantile(.95, sum by(le,...)(rate(base_bucket[5m]))) | histogram_quantile(.95, sum by(...)(rate(base[5m]))) |
| Fraction ≤ threshold | bucket le=threshold / count | histogram_fraction(lower, upper, rate(base)) |
| Bucket count | Số series theo le | Bên trong histogram sample |
| Query warning kiểm tra | Non-monotonic bucket correction | Mixed type/incompatible histogram aggregation |

**Base** là placeholder cho metric name thật sau OTel→Prometheus translation, không phải tên metric literal. Đừng paste bảng trực tiếp thành PromQL mà không thay đúng tên.

## 13. Runbook: histogram mất, sai loại hoặc sai giá trị

### 13.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bằng chứng |
|---|---|---|
| OTLP receiver nhận nhưng backend không có | Exporter drop DELTA hoặc không hỗ trợ histogram type | Temporality, exporter logs, sent/failed |
| ExponentialHistogram không có sau scrape | Chưa bật native protobuf scrape | scrape_native_histograms, scrape_protocols |
| Classic _bucket rỗng sau bật NHCB | Representation đổi thành native | Query base metric/histogram_count |
| Native base metric rỗng nhưng classic có | Converter đang xuất classic | Exposition và ingress settings |
| _count ở backend nhỏ hơn nguồn | Drop/late/rejection/filter hoặc duplicate identity | Count/Sum theo T/labels |
| p95 lệch 1.000 lần | ms ↔ s, unit/bounds mismatch | OTLP unit và metric suffix |
| p95 khác dù Count/Sum giống | Bucket layout/interpolation khác | Explicit bounds, native scale, NHCB |
| rate() rỗng lúc cutover | Float/native mixed range | Query annotations và migration timeline |
| Rate nhảy bất thường sau restart | Reset hoặc delta→cumulative state mất | StartTimeUnixNano và processor state |
| Backend reject sample | RW protobuf/schema, OOO, auth/quota | HTTP status, receiver logs |
| Exemplars mất, histogram còn | Exemplar unsupported trên hop | Exporter docs và exemplar API |
| Grafana No data, PromQL có data | Panel query/type/transform sai | Grafana Query Inspector |
| Một service mất riêng | Labels/OTel Resource collision hoặc filter | Dữ liệu sau translator |
| HTTP 2xx nhưng histogram rỗng | Receiver thành công, chặng sau drop | End-to-end Count/Sum audit |

### 13.2. Bước 1 — xác định một data point chuẩn

Ghi lại:

~~~text
OTel metric name + unit:
Histogram type: explicit / exponential
Temporality: DELTA / CUMULATIVE
ExplicitBounds or Scale/ZeroCount/Offsets:
BucketCounts:
Count:
Sum present? value:
StartTimeUnixNano / TimeUnixNano:
Resource + data-point attributes:
Exemplars:
Sample timestamp T:
Expected final backend/datasource:
~~~

Dùng data point **nhỏ, có số đếm và ranh giới rõ**, không debug bằng cách bật detailed logs cho hàng triệu datapoints production.

### 13.3. Bước 2 — kiểm tra SDK output thật

OTel SDK View/Aggregator/Reader có thể chọn explicit hoặc exponential histogram, aggregation temporality và boundaries khác nhau theo language SDK. Kiểm tra SDK version, exporter protocol, metric temporality preference nếu được hỗ trợ.

Đừng suy dữ liệu chỉ từ tên Histogram instrument. Trên lab, có thể dùng Collector **debug exporter**:

~~~yaml
exporters:
  debug:
    verbosity: detailed
~~~

Bật exporter qua service.pipelines.metrics và chỉ dùng nơi có quyền, vì logs có thể chứa attributes/identifiers nhạy cảm và rất lớn.

### 13.4. Bước 3 — kiểm tra đường transport

~~~text
OTLP/gRPC: Collector receiver thường dùng 4317 khi cấu hình
OTLP/HTTP: Collector receiver thường dùng 4318/v1/metrics
Prometheus OTLP/HTTP receiver: /api/v1/otlp/v1/metrics
Prometheus pull: GET /metrics
Prometheus Remote Write: backend-specific write URL
~~~

Các ports là defaults thông dụng, không phải bắt buộc. Lỗi HTTP 404/405/415 hoặc gRPC Unimplemented thường là sai endpoint/protocol/Content-Type; chưa liên quan histogram bucket semantics.

### 13.5. Bước 4 — kiểm tra pipeline components thực sự active

Một processor chỉ khai báo ở mục processors nhưng **không nằm trong service.pipelines.metrics.processors** sẽ không chạy. Kiểm tra đúng component IDs theo distribution (đặc biệt **delta_to_cumulative**) và thứ tự pipeline.

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [delta_to_cumulative, batch]
      exporters: [prometheus_remote_write]
~~~

Đây là phần pipeline minh họa, không phải config độc lập. Converter phải hoạt động trước exporter để histogram đúng cumulative khi destination yêu cầu.

### 13.6. Bước 5 — xem counters lỗi ở Collector

Collector internal telemetry thường có metrics về **receiver accepted/refused metric points**, **exporter sent/failed metric points**, queue size/capacity và processor dropped points. Tên/labels có thể thay theo version và internal telemetry config; hãy mở /metrics của đúng Collector binary trước khi viết alert expressions.

Receiver accepted tăng không chứng minh histogram còn ở exporter. Đối chiếu logs/metrics ở sau converter, exporter và backend; nếu cần dùng debug branch chỉ trong lab để kiểm tra intermediate type.

### 13.7. Bước 6 — kiểm tra /metrics nếu dùng prometheus exporter

~~~bash
curl -fsS http://otel-collector-lab:9464/metrics
~~~

Nếu classic, tìm các **_bucket, _sum, _count** và le=+Inf. Với native via protobuf, curl text không nhất thiết cho thấy native representation đầy đủ: kiểm tra negotiated scrape protocol, Prometheus query sample type và Collector exporter version.

### 13.8. Bước 7 — kiểm tra Prometheus đúng ingress path

- **Built-in OTLP:** flag receiver, request path, translation_strategy, convert_histograms_to_nhcb.
- **Prometheus scrape:** Targets up, sample count, scrape_native_histograms, scrape_protocols.
- **Remote Write:** sender/receiver message versions, retry/rejection, native/NHCB support.
- **Collector Prometheus receiver:** native counter hist support, gauge histogram caveats, scrape protocol.

Các lựa chọn tương tự tên có thể **khác tầng và không thay nhau**, ví dụ OTLP convert_histograms_to_nhcb khác scrape convert_classic_histograms_to_nhcb.

### 13.9. Bước 8 — xác nhận metric name, labels, unit và timestamp

~~~text
Original OTLP name/unit:
Actual Prometheus metric name:
Original resource/data-point attributes:
Prometheus output labels/job/instance:
Histogram sample type:
First/last sample timestamps:
Frontend tenant/datasource:
~~~

OTLP histogram đã được lưu có thể không có label **service** nếu nguồn chỉ mang service.name được chuyển thành job/target_info. Một query có selector sai trả rỗng, không có nghĩa histogram mất. Không xóa mọi labels để vô tình cộng chéo tenant.

### 13.10. Bước 9 — so toán học Count/Sum/Buckets

Với mẫu:

~~~text
ExplicitBounds: 0.1, 0.5, 1.0
OTLP BucketCounts: 2,3,4,1
OTLP Count: 10
OTLP Sum: 3.40
~~~

Expected classic:

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 9
le=+Inf -> 10
_count -> 10
_sum -> 3.40
~~~

NHCB/native cần **Count=10, Sum=3.40** và phân bố tương ứng. Không copy cumulative [2,5,9,10] thành OTLP BucketCounts (sai tổng 26).

### 13.11. Bước 10 — kiểm tra PromQL annotations và Grafana

Nếu đổi classic→native, kiểm tra:

- Dashboard cũ vẫn gọi **_bucket**.
- Range vector chứa float/native mixed nên rate() bỏ element.
- Bucket schema NHCB khác nhau dẫn đến aggregation warnings.
- Query bị lọc bởi labels/unit/tenant sai.
- Có dual classic + NHCB nên bị double-count.
- Panel Grafana không render trực tiếp histogram sample nhưng có thể render float từ histogram_quantile.

Không xoá TSDB để “sửa No data” trước khi chứng minh lỗi thực sự ở ingest.

### 13.12. Bước 11 — ghi kết luận và rollback

~~~text
Incident:
  Source SDK/temporality:
  OTLP payload type + sample values:
  Collector receiver/processor/exporter behavior:
  Prometheus ingress format/config:
  Remote backend type/schema support:
  Count/Sum/bucket comparison:
  Query expression, annotations:
  Grafana datasource and panel:
  Data gap or loss scope:
  Root cause:
  Change + regression test + rollback:
~~~

Một kết luận có căn cứ: **“Source explicit Histogram vẫn đủ Count=10, Sum=3.40; pipeline chuyển sang NHCB, dashboard truy vấn _bucket nên rỗng.”** Một kết luận thiếu chứng cứ: **“Collector nhận HTTP 200 nên chắc Grafana lỗi.”**

## 14. Performance, cardinality và bảo mật đường histogram

### 14.1. Số series classic không là số buckets native

Với classic histogram có **B=15 explicit bounds**, và **L=10.000 labelsets**:

~~~text
Classic float series ≈ (15+3) × 10.000 = 180.000 series
~~~

Trong native/NHCB, số time-series identities có thể gần **10.000**, nhưng mỗi native sample chứa histogram buckets, Count/Sum, schema và các trường bổ trợ. Không được tuyên bố dung lượng/CPU giảm chính xác **18 lần**: phải đo chunks/bytes, head memory, WAL, remote payload và query performance thực.

### 14.2. Cross-product của labels và bucket counts

Giả sử:

~~~text
100 instances
10 routes
4 HTTP methods
5 status classes
= 100 × 10 × 4 × 5 = 20.000 labelsets
~~~

Với 12 explicit bounds và classic series:

~~~text
20.000 × (12+3) = 300.000 float series
~~~

Đây là **upper bound giả định**, không phải số thật nếu không phải mọi combination xuất hiện. Nếu thêm raw URL path/user ID/session ID, cardinality có thể tăng nhiều hơn. Chọn normalized route patterns, không dùng high-cardinality attributes làm time series labels.

### 14.3. Exp histogram scale là một tradeoff

OTel ExponentialHistogram scale cao hơn tăng precision nhưng có thể tạo nhiều buckets/native sample bytes. Prometheus converter có thể downscale scale>8. Scale quá thấp hoặc negative/zero data không được hỗ trợ có thể gây drop hoặc mất độ phân giải.

Không chọn scale chỉ dựa trên một biểu đồ p95 đẹp: cần **SLO error tolerance**, latency range, bucket memory, max bucket count, receiver compatibility và aggregation behavior.

### 14.4. Explicit bucket boundaries phải bám SLO

Nếu SLO là **95% requests ≤ 300ms**, nên có ranh giới tương ứng **0.3 seconds** trong explicit histogram (nếu unit seconds), để có thể tính fraction trực tiếp bằng bucket đó với sai số từ đo đếm thấp.

Nếu chỉ có bounds 0.1 và 1.0, việc ước lượng fraction tại 0.3 có thể có sai số đáng kể; chuyển classic→NHCB không cải thiện độ chính xác đã mất do bucket quá rộng.

### 14.5. Không xem histograms là raw events

Histogram là **population aggregate**, không giữ từng request observation. Nó không phải trace store hay event log; exemplar nếu được phát chỉ gắn một số observations với trace context, không phải toàn bộ requests.

Không kỳ vọng từ Count/Sum/buckets tái tạo chính xác mọi latency hay p99.99 trong các buckets rất thưa.

### 14.6. Tác động của labels từ OTel Resource

Có nhiều lựa chọn:

- Prometheus built-in receiver **promote_resource_attributes**.
- Collector prometheus exporter **resource_constant_labels** hoặc transform processor.
- Collector prometheus_remote_write exporter **resource_constant_labels** hoặc target_info.
- Query join với **target_info** khi chỉ cần một số resource metadata ít thường xuyên.

Nếu promote k8s.pod.uid, service.instance.id, container id hoặc cloud instance id không có budget, series churn tăng khi deploy. Không gọi một giảm series từ classic→native là đủ để xóa mọi rủi ro cardinality.

### 14.7. Tải pipeline khác nhau

| Path | Bottleneck thường gặp | Cách quan sát |
|---|---|---|
| OTLP SDK → Collector | Export interval, payload/batch, receiver throughput | Accepted/refused metric points, queue |
| Collector processors | Stateful conversion, memory, CPU | Dropped points, stream count, logs |
| Collector prometheus exporter | /metrics payload, scrape cadence | Target up, scrape duration, samples scraped |
| Collector prometheus_remote_write | Queue/backlog/retries, receiver rejects | Failed, pending, lag, HTTP status |
| Prometheus built-in OTLP receiver | Ingest CPU/TSDB/OOO, translated labels | Ingestion logs, TSDB series, query |
| Remote backend | Native schema compatibility, per-tenant quota | Receiver errors, ingestion SLO |
| Grafana | Query/step/cardinality/panel transforms | Query Inspector, backend latency |

Không tăng **scrape_timeout** để sửa exporter drop DELTA Histogram và không tăng **remote write queue** để sửa nhãn sai do resource translation.

### 14.8. Bảo mật của OTLP write endpoints

Built-in OTLP receiver và Collector OTLP receiver là **ngõ ghi dữ liệu**. Nếu public không kiểm soát, bên ngoài có thể bơm metrics/cardinality lớn hoặc tên nhãn nhạy cảm. Cần TLS, auth, network allowlists, tenant isolation và limits theo policy.

Exemplar trace IDs/span IDs cũng có thể có giá trị nhạy cảm với hệ thống truy vết; không log detailed payload dài hạn. Không nhúng token/password vào bài học hoặc sample YAML.

### 14.9. Budget cần đo thay vì đoán

Một bảng đo thực tế cho một ngày:

~~~text
SDK Histogram points/second:
Average explicit bounds or populated exponential buckets:
OTLP source dimensions and cardinality:
Collector processor drops/queue/restarts:
Scrape sample counts, scrape protocol:
Prometheus native vs classic time series count:
WAL/TSDB bytes per day:
Remote backend ingest accepted/rejected:
PromQL histogram_quantile query duration:
Grafana panel response latency:
Latest successful end-to-end Count/Sum audit:
~~~

Sự khác biệt giữa **metrics accepted**, **histogram samples stored** và **queryable correct distributions** là lý do cần kiểm tra theo hop khi thay đổi kiến trúc.

## 15. Lab: đối chiếu histogram từ nguồn đến PromQL

### 15.1. Phạm vi và dữ liệu thử

Lab chỉ chạy trên môi trường có quyền hoặc làm bài tính tay; không đổi config production. Input giả định:

~~~text
Name: http.server.request.duration
Unit: s
Temporality: CUMULATIVE
ExplicitBounds: [0.1, 0.5, 1.0]
BucketCounts: [2,3,4,1]
Count: 10
Sum: 3.40
~~~

Expected classic:

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 9
le=+Inf -> 10
_count -> 10
_sum -> 3.40
~~~

Expected NHCB: native sample Count=10, Sum=3.40 và custom boundaries [0.1,0.5,1.0].

### 15.2. Bài A — chuyển classic thành explicit OTLP

Nếu classic buckets [2,5,9,10], OTLP bucketCounts là:

~~~text
[2, 5-2, 9-5, 10-9] = [2,3,4,1]
~~~

**Đáp án:** [2,3,4,1]; không copy nguyên cumulative counts vì tổng sẽ là 26 thay vì 10.

### 15.3. Bài B — classic buckets bị sai

~~~text
le=0.1 -> 2
le=0.5 -> 5
le=1.0 -> 4
le=+Inf -> 10
~~~

**Đáp án:** Sai vì bucket theo le không thể giảm (5→4). Kiểm tra translator, aggregate labelsets và timestamps trước khi dùng histogram_quantile.

### 15.4. Bài C — Count và +Inf mismatch

~~~text
le=+Inf -> 9
_count -> 10
~~~

**Đáp án:** Histogram không nhất quán tại cùng labelset/timestamp, cần kiểm tra missing bucket/data point/merge logic. Không giả vờ có percentile đáng tin.

### 15.5. Bài D — đổi OTLP convert_histograms_to_nhcb

~~~yaml
otlp:
  convert_histograms_to_nhcb: true
~~~

**Đáp án:** Explicit Histogram chuyển sang NHCB nếu phiên bản Prometheus hỗ trợ; Grafana classic query base_bucket có thể rỗng trong tương lai. ExponentialHistogram có đường native riêng, không bị flag này biến thành classic.

### 15.6. Bài E — nhầm OTLP/gRPC và remote write

SDK gửi OTLP/gRPC tới Prometheus /api/v1/write. **Đáp án:** Sai protocol/endpoint. Built-in Prometheus OTLP receiver dùng HTTP /api/v1/otlp/v1/metrics khi bật flag; OTLP/gRPC cần Collector/gRPC server hoặc gateway.

### 15.7. Bài F — Delta Histogram bị drop ở Collector PRW exporter

~~~text
T1 DELTA Count 10
T2 DELTA Count 8
T3 DELTA Count 7
~~~

**Đáp án:** Non-cumulative Histogram có thể bị drop ở prometheus_remote_write exporter. Đúng cumulative counts cho chuỗi liên tục là 10,18,25. Cần delta_to_cumulative processor hoặc đổi source temporality, và test restart/multi replicas.

### 15.8. Bài G — native ExponentialHistogram scale

~~~text
Scale=3
Base=2^(2^(-3))=2^(1/8)≈1.0905
~~~

**Đáp án:** Có thể ánh xạ sang Prometheus standard native schema 3. Scale>8 có thể downscale; scale<-4 có thể drop theo converter. Không upscale chính xác lại dữ liệu đã bị gộp.

### 15.9. Bài H — tính p95 từ classic và native

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

**Đáp án:** Classic phải giữ le; native thì không. Cần có cumulative histogram data với rate trước sum.

### 15.10. Bài I — requests per second từ native

~~~promql
sum by (service) (
  histogram_count(
    rate(http_server_request_duration_seconds[5m])
  )
)
~~~

**Đáp án:** Observation rate là requests/s khi mỗi request tạo một observation. Đây không phải classic base_count series.

### 15.11. Bài J — double-count dual representation

~~~text
Classic Count rate = 100 req/s
NHCB histogram_count(rate(...)) = 100 req/s
~~~

**Đáp án:** Không cộng hai stream thành 200 req/s; có thể chúng là hai representations của cùng requests, dùng đối chiếu migration.

### 15.12. Bài K — Grafana No data sau NHCB

Trước cutover dashboard dùng **rate(base_bucket[5m])**, sau cutover chỉ còn native sample. **Đáp án:** kiểm tra base native và histogram_count(rate(base[5m])), histogram_quantile, query warnings; không mặc định TSDB mất samples.

### 15.13. Bài L — native scrape chưa bật

Collector prometheus exporter expose native histogram protobuf nhưng Prometheus scrape chưa bật **scrape_native_histograms: true**. **Đáp án:** Native sample có thể chưa được scrape; bật option và negotiated PrometheusProto theo phiên bản, không nhầm cờ này với OTLP HTTP receiver.

### 15.14. Bài M — exemplar thiếu

Count/Sum native đã đúng nhưng Grafana không hiện trace exemplar. **Đáp án:** Collector prometheus exporter có giới hạn native exemplar support; kiểm tra đường exemplar riêng trước khi nói histogram mất.

### 15.15. Bài N — tính cardinality

~~~text
B=12 explicit boundaries
L=20.000 labelsets
Classic = (12+3) × 20.000 = 300.000 float series
~~~

**Đáp án:** 300.000 series theo mô hình lý tưởng, không suy bytes/native cost giảm chính xác 15 lần.

### 15.16. Bài O — tỷ lệ dưới threshold

~~~text
Bucket rate le=0.5: 92 req/s
Count rate: 100 req/s
Fraction = 92/100 = 92%
~~~

**Đáp án:** 92% trong cùng window/population. Với native dùng histogram_fraction(-Inf,0.5,rate(native)), lưu ý interpolation nếu threshold không khớp bucket boundary.

### 15.17. Bài P — Count/Sum giống nhưng p95 khác

Hai paths có Count=1000, Sum=250 seconds, nhưng path A explicit boundaries 0.1,0.2,0.3,0.5,1.0 và path B exponential scale 3.

**Đáp án:** Quantiles ước lượng có thể khác do layout và interpolation; so sai số với tolerance, không tự khẳng định mất observations.

### 15.18. Bài Q — Prometheus receiver chiều ngược

Classic buckets [2,5,9,10] cần chuyển về OTLP Histogram. **Đáp án:** explicitBounds [0.1,0.5,1.0], bucketCounts [2,3,4,1]. Native counter histogram có thể thành OTLP ExponentialHistogram nếu receiver/đường protobuf tương thích.

### 15.19. Bài R — OTel Histogram thiếu Sum

Một Histogram có Count/BucketCounts nhưng không có Sum. **Đáp án:** một số NHCB converter không hỗ trợ conversion thiếu Sum, có thể drop; cần xem logs/component docs và chọn fallback phù hợp, không tự bịa Sum bằng bucket midpoint.

### 15.20. Mẫu báo cáo test

~~~text
SDK/type/temporality:
Input Count/Sum/bounds/scale:
Collector receiver/processors/exporter:
Output protocol and representation:
Prometheus/backend version and flags:
Output Count/Sum/buckets:
PromQL expressions/warnings:
Grafana result/exemplars:
PASS / CONDITIONAL / FAIL:
Rollback and follow-up:
~~~

Lab đạt khi kết quả chứng minh **histogram type, temporality, conversion và query** ở từng hop, không chỉ một metric name.

## 16. Câu hỏi kiểm tra có đáp án

### 16.1. Câu 1 — phân biệt OTel histogram types
**Hỏi:** Histogram và ExponentialHistogram khác nhau ở đâu?

**Đáp án:** Histogram dùng ExplicitBounds + BucketCounts riêng cho từng khoảng; ExponentialHistogram dùng Scale/Offsets, các Positive/Negative ranges và ZeroCount.

### 16.2. Câu 2 — mapping thuận
**Hỏi:** OTLP BucketCounts [2,3,4,1] với bounds [0.1,0.5,1.0] thành classic le values?

**Đáp án:** [2,5,9,10], do mỗi le chứa số quan sát tích lũy ≤ upper bound.

### 16.3. Câu 3 — mapping ngược
**Hỏi:** Classic le values [4,6,11,15] trở về OTLP counts?

**Đáp án:** [4,2,5,4]. Bỏ +Inf khỏi ExplicitBounds, Count=15.

### 16.4. Câu 4 — Sum từ buckets
**Hỏi:** Histogram chỉ có Count/BucketCounts thì tính chính xác Sum được không?

**Đáp án:** Không. Bounds không giữ từng raw observation; midpoint estimation không phải Sum thực.

### 16.5. Câu 5 — delta/cumulative
**Hỏi:** DELTA Counts 5,7,3 với intervals liên tiếp thành CUMULATIVE nào?

**Đáp án:** 5,12,15, nếu không reset hoặc thiếu interval. Không ghi delta trực tiếp thành Prometheus cumulative counter.

### 16.6. Câu 6 — converter state
**Hỏi:** Delta→cumulative có stateless khi Collector restart/HA không?

**Đáp án:** Không. Cần per-series state, lifecycle/reset logic và routing phù hợp; test missing intervals, retry và replicas.

### 16.7. Câu 7 — Collector PRW exporter
**Hỏi:** OTLP receiver đã nhận DELTA Histogram nhưng remote backend không có. Chặng nào đáng nghi?

**Đáp án:** Collector prometheus_remote_write exporter có thể drop non-cumulative Histogram, theo README; kiểm tra temporality/processor/exporter.

### 16.8. Câu 8 — exponential growth factor
**Hỏi:** Exponential scale=3 có base bao nhiêu?

**Đáp án:** 2^(1/8)≈1.0905, với 8 buckets giữa hai powers of 2.

### 16.9. Câu 9 — scale out of range
**Hỏi:** OTel scale=10 có được giữ nguyên native standard schema trên Prometheus không?

**Đáp án:** Không mặc định. Converter có thể downscale về schema 8; scale<-4 có thể bị drop/reject.

### 16.10. Câu 10 — negative observations
**Hỏi:** Có thể bỏ Negative buckets của mọi ExponentialHistogram không?

**Đáp án:** Không. Histogram signed measurements có thể có giá trị âm, bỏ đi làm sai Count và phân bố.

### 16.11. Câu 11 — NHCB nghĩa là gì?
**Hỏi:** NHCB có nhất thiết mang exponential scale không?

**Đáp án:** Không. NHCB là native histogram sample với custom boundaries lấy từ explicit histogram; quantile error phụ thuộc boundaries gốc.

### 16.12. Câu 12 — classic series count
**Hỏi:** 10 explicit bounds, 1.000 labelsets tạo bao nhiêu classic series trong mô hình lý tưởng?

**Đáp án:** (10+3)×1.000=13.000 float series.

### 16.13. Câu 13 — native observation count
**Hỏi:** Native-only histograms có float _count metric tự động không?

**Đáp án:** Không. Dùng histogram_count(base) hoặc histogram_count(rate(base[5m])) để lấy count/observation rate.

### 16.14. Câu 14 — classic p95
**Hỏi:** Vì sao classic histogram_quantile phải giữ nhãn le trong sum?

**Đáp án:** le xác định từng bucket boundary; sum by(service) bỏ le không tạo histogram classic hợp lệ để quantile.

### 16.15. Câu 15 — native p95
**Hỏi:** Native histogram_quantile có cần le label không?

**Đáp án:** Không. Native sample tự chứa buckets; dùng sum by(service)(rate(base[5m])).

### 16.16. Câu 16 — p95 toàn hệ thống
**Hỏi:** Trung bình p95 của các service có phải p95 toàn requests không?

**Đáp án:** Không. Phải merge distributions (với đúng grouping, no HA duplicate) trước khi tính quantile.

### 16.17. Câu 17 — OTLP receiver disabled
**Hỏi:** Prometheus chưa có --web.enable-otlp-receiver nhưng SDK gửi OTLP/HTTP, có tự ingest không?

**Đáp án:** Không. Phải bật receiver và gửi đúng endpoint OTLP/HTTP với protocol, auth/network phù hợp.

### 16.18. Câu 18 — nhầm endpoint
**Hỏi:** Prometheus remote write URL /api/v1/write có đồng nghĩa OTLP/HTTP receiver không?

**Đáp án:** Không. Built-in OTLP metrics HTTP nằm tại /api/v1/otlp/v1/metrics khi receiver được bật.

### 16.19. Câu 19 — Collector prometheus exporter
**Hỏi:** Collector prometheus exporter push metrics vào Prometheus TSDB?

**Đáp án:** Không. Nó expose /metrics; Prometheus chủ động scrape, có scrape interval/protocol riêng.

### 16.20. Câu 20 — native scrape format
**Hỏi:** Collector exporter có native data nhưng Prometheus chỉ dùng text scrape cũ. Có chắc lưu được native không?

**Đáp án:** Không. Cần scrape_native_histograms và protobuf content negotiation đúng version.

### 16.21. Câu 21 — native exemplars
**Hỏi:** Native Count/Sum đúng nhưng không thấy exemplars, có chắc histogram mất?

**Đáp án:** Không. Collector prometheus exporter có hạn chế native exemplar support; hai thứ phải kiểm tra riêng.

### 16.22. Câu 22 — Prometheus receiver chiều ngược
**Hỏi:** Collector prometheus receiver chuyển classic histogram thành OTLP gì?

**Đáp án:** OTLP Histogram explicit boundaries; cumulative le buckets chuyển ngược bằng hiệu giữa các buckets.

### 16.23. Câu 23 — native gauge histogram
**Hỏi:** Prometheus receiver của Collector có bảo đảm chuyển gauge histograms sang ExponentialHistogram?

**Đáp án:** Không. Receiver có type limitations với native gauge histograms; kiểm tra README và logs.

### 16.24. Câu 24 — double-count migration
**Hỏi:** Classic Count rate=200/s và NHCB Count rate=200/s cho cùng workload, nên sum ra 400/s không?

**Đáp án:** Không. Hai representations mô tả cùng observations, phải chọn một cho SLO.

### 16.25. Câu 25 — mixed types
**Hỏi:** rate() có thể bỏ một element khi range có float và native samples không?

**Đáp án:** Có, kèm warn-level annotation trong PromQL; xem cutover timeline và metric sample types.

### 16.26. Câu 26 — Resource labels
**Hỏi:** OTel k8s.namespace.name chắc có thành k8s_namespace_name trên mọi histogram metric không?

**Đáp án:** Không. Tùy promotion/target_info/translation; cần kiểm tra labelsets thật.

### 16.27. Câu 27 — unit mismatch
**Hỏi:** Source latency milliseconds nhưng output boundaries được hiểu là seconds thì sao?

**Đáp án:** SLO và quantile lệch 1000 lần; sửa conversion nhất quán cho Sum, boundaries và metric unit.

### 16.28. Câu 28 — RW2 interoperability
**Hỏi:** Có nên bật RW2 ở Collector chỉ vì spec hỗ trợ native histogram khi receiver chỉ biết RW1 không?

**Đáp án:** Không. Exporter feature gates và backend protocol compatibility phải được kiểm chứng riêng.

### 16.29. Câu 29 — threshold interpolation
**Hỏi:** histogram_fraction tại 0.3s trên native buckets không có ranh giới 0.3 có chính xác tuyệt đối không?

**Đáp án:** Không. Hàm có thể nội suy trong bucket, nên kết quả là ước lượng, cần error tolerance.

### 16.30. Câu 30 — HTTP 2xx
**Hỏi:** OTLP receiver trả 2xx có chứng minh histogram truy vấn được ở Grafana không?

**Đáp án:** Không. Cần chứng minh type/temporality/labels/timestamps/Count/Sum/buckets ở exporter, backend và PromQL.

### 16.31. Câu 31 — Count và p95
**Hỏi:** Hai paths có Count/Sum bằng nhau nhưng p95 khác. Có chắc data loss không?

**Đáp án:** Không. Bucket schema/scale/interpolation có thể làm quantile khác; cần so distribution và tolerance.

### 16.32. Câu 32 — định nghĩa PASS
**Hỏi:** Khi nào kết luận pipeline hỗ trợ histogram end-to-end?

**Đáp án:** Khi đã xác minh actual binary/versions, sample type, temporality, bucket/Count/Sum, resource labels, transport, receiver, query functions và warnings trên cùng data point/time.

### 16.33. Tiêu chí đạt

Người học cần chứng minh được **explicit↔classic mapping hai chiều**, phân biệt exponential/native/NHCB, xử lý DELTA đúng state, chọn protocol và query đúng, kiểm tra hỗ trợ từng hop và không mắc lỗi double-count, mixed types hoặc cardinality.

## 17. Checklist nghiệm thu và tài liệu tham khảo

### 17.1. Checklist OTel SDK và source

- [ ] Đã xác định rõ instrument, SDK language/version, MetricReader và View/Aggregation được sử dụng?
- [ ] Nguồn đang phát **Histogram** hay **ExponentialHistogram**, không chỉ dựa vào metric name?
- [ ] Đã ghi **unit**, count, sum (có hay không), explicit bounds hoặc exponential scale, zero bucket/negative buckets?
- [ ] Đã xác định aggregation temporality thực: CUMULATIVE hay DELTA?
- [ ] Có StartTimeUnixNano, TimeUnixNano và xử lý reset/missing intervals theo contract?
- [ ] Cùng metric name không xuất hiện với type/unit khác nhau gây series collision?
- [ ] Resource attributes và data-point attributes có cardinality budget?
- [ ] Có bản OTLP payload/data point test nhỏ cho acceptance comparison?
- [ ] Nếu cần trace exemplars, source đã phát exemplar với trace/span context hợp lệ?

### 17.2. Checklist Collector

- [ ] Collector binary/distribution thực tế có receivers/processors/exporters đang khai báo?
- [ ] Mọi component được bật trong **service.pipelines.metrics** đúng thứ tự?
- [ ] OTLP gRPC/HTTP receiver dùng đúng port/path/protocol/Content-Type?
- [ ] Batch processor không bị hiểu nhầm là một bộ chuyển DELTA→CUMULATIVE?
- [ ] Nếu đích yêu cầu cumulative, đã xử lý DELTA bằng processor có state và được kiểm thử?
- [ ] Deltatocumulative converter có route ổn định theo stream, handling khi restart và nhiều Collector replicas?
- [ ] Collector prometheus exporter thực sự hỗ trợ native histogram trên phiên bản sử dụng?
- [ ] Nếu dùng prometheus exporter, native exemplars limitation được đánh dấu rõ?
- [ ] Collector prometheus_remote_write exporter có nhận cumulative histograms; có giám sát dropped non-cumulative?
- [ ] Đã quyết định convert_explicit_histograms_to_nhcb và keep_classic_histograms có chủ đích?
- [ ] Đã xác minh RW1/RW2 protobuf message, feature gates và receiver backend compatibility?
- [ ] Queue/retry/WAL/backlog và HTTP rejects được giám sát?
- [ ] Nếu dùng Collector prometheus receiver, đã kiểm tra native protobuf scrape và unsupported gauge flavor?
- [ ] Không chạy nhiều Collector prometheus receivers scrape cùng targets ngoài chủ ý?

### 17.3. Checklist Prometheus ingest

- [ ] Có chỉ rõ đường vào là **OTLP/HTTP**, **scrape /metrics** hay **Remote Write**?
- [ ] Khi nhận OTLP trực tiếp, server có **--web.enable-otlp-receiver** và đúng path?
- [ ] Có kiểm tra OTLP translation_strategy/metric names/unit suffixes?
- [ ] Resource attributes cần group query đã được promote hoặc join target_info đúng?
- [ ] Với explicit histograms, đã chọn classic hay NHCB ở đúng đường vào?
- [ ] Không nhầm otlp.convert_histograms_to_nhcb với scrape convert_classic_histograms_to_nhcb?
- [ ] Với native scrape, đã kiểm tra scrape_native_histograms và PrometheusProto negotiated?
- [ ] Prometheus server version/flags/ingest có hỗ trợ native histograms theo yêu cầu?
- [ ] Nếu dùng OTLP delta experimental feature, đã có test startup/restart/HA/gaps?
- [ ] Không dùng out_of_order_time_window để che loss do exporter drop temporality?
- [ ] Nếu remote_write native, sender/receiver có hỗ trợ histogram schema và message version?
- [ ] TSDB/query không có collisions/mixed types ngoài migration policy?
- [ ] Đã ghi rõ khi nào classic _bucket/_sum/_count không còn sau cutover?

### 17.4. Checklist query/SLO/Grafana

- [ ] Classic: các buckets tích lũy không giảm theo le và +Inf phù hợp _count?
- [ ] Native: Count/Sum và histogram sample type có thể query được bằng histogram_count/sum?
- [ ] PromQL classic p95 giữ nhãn **le**, native p95 không cần le?
- [ ] Đã dùng rate() trước sum() để nhận diện resets của từng series?
- [ ] Mean và p95 không bị đánh đồng?
- [ ] Không average p95 các service thành p95 toàn population?
- [ ] Threshold SLO có boundary đủ phù hợp, hoặc ghi nhận histogram_fraction là ước lượng?
- [ ] Count/Sum rates của classic và native được so tại cùng population/time?
- [ ] Nếu dual representation, không sum hai dòng metrics rồi double-count?
- [ ] Query warnings/annotations do mixed float/native hoặc schema mismatch được theo dõi?
- [ ] Grafana datasource/backend version và Query Inspector được kiểm tra?
- [ ] Không tuyên bố data loss chỉ vì Grafana panel không hiển thị trace exemplar?

### 17.5. Checklist hiệu năng và bảo mật

- [ ] Có dự tính B+3 classic series mỗi labelset và chi phí buckets của native/NHCB?
- [ ] Đã tránh labels raw URL/user ID/session ID tạo unbounded series cardinality?
- [ ] Có ngân sách scale/explicit bounds theo SLO tolerance?
- [ ] Collector receiver accepted/refused, exporter sent/failed, queue và dropped được theo dõi?
- [ ] Có giới hạn OTLP receiver ingress về auth, TLS, tenant và network?
- [ ] Có giới hạn /metrics scrape clients và remote write credentials?
- [ ] Debug detailed logs được dùng tạm trên lab, không ghi secrets/PII production?
- [ ] Đã đo sample loss/lag và time-range completeness khi backend down?
- [ ] Đã kiểm tra name translation và attributes không làm các OTel streams khác nhau va chạm Prometheus labelsets?
- [ ] Có rollback query/config, và không thay đổi dữ liệu production để chạy lab?

### 17.6. Ma trận quyết định nhanh

| Input và mục tiêu | Phương án chính | Điểm phải xác minh |
|---|---|---|
| OTel explicit → Prometheus classic | OTLP receiver classic default hoặc Collector prometheus exporter | Bucket cumulative, _sum/_count, units |
| OTel explicit → Prometheus NHCB | otlp.convert_histograms_to_nhcb hoặc exporter conversion tương thích | Backend/native support, migration queries |
| OTel exponential → native | OTLP receiver/native translator | Scale -4..8, delta/cumulative, labels |
| OTel explicit DELTA → remote write | Stateful delta_to_cumulative trước PRW exporter | Processor state, resets, no drop |
| OTel → Collector /metrics → Prom scrape | Collector prometheus exporter + scrape job | Content negotiation, native scrape, freshness |
| OTel → Collector RW backend | prometheus_remote_write exporter | Receiver RW version/tenant, native/NHCB support |
| Prometheus classic → OTel | Collector prometheus receiver | Cumulative buckets trở thành per-bucket counts |
| Prometheus native counter → OTel exponential | Collector prometheus receiver | Protobuf/native enabled, gauge limitations |
| Dashboard classic p95 | rate(_bucket) + sum by(le) + histogram_quantile | le label và bucket schema |
| Dashboard native p95 | rate(base) + sum(histograms) + histogram_quantile | Native sample types và schema |
| Native observation rate | histogram_count(rate(base)) | Không truy vấn _count classic |
| Missing trace exemplars | Exemplar capability audit | Không suy histogram data loss |
| Migration classic→NHCB | Dual-verify rồi cutover | No double count, annotations, rollback |

### 17.7. Biên bản nghiệm thu mẫu

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Ánh xạ histogram và kiểm tra khả năng hỗ trợ ở từng thành phần

SOURCE:
  SDK and version:
  Original metric name/unit:
  OTel data type:
  Temporality:
  Explicit bounds or Scale/ZeroCount:
  Source Count/Sum/BucketCounts:
  Resource and point labels:
  Exemplars:

COLLECTOR:
  Binary/distribution/version:
  Receiver:
  Processor order and state:
  Exporter:
  OTLP/RW/scrape protocol:
  Dropped/failed/retried data:

PROMETHEUS/BACKEND:
  Ingest path/version/flags:
  Classic / native / NHCB:
  Native scrape and RW compatibility:
  Metric name and labels after translation:
  Count/Sum/Histogram at T:
  Backend ingest/query warnings:

QUERY/GRAFANA:
  Queries classic/native:
  p95/mean/fraction comparison:
  Grafana datasource/panel:
  Exemplars:
  Missing labels or time ranges:

DECISION:
  PASS / CONDITIONAL / FAIL:
  Known limitations:
  RPO/freshness/latency impacts:
  Change owner/rollback:
~~~

**Không đánh dấu PASS** nếu chỉ có Receiver status 2xx nhưng chưa chứng minh output Count/Sum/buckets ở backend và PromQL.

### 17.8. Tài liệu Prometheus chính thức

1. [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): native data model, stable version, OTLP/remote write, NHCB, scrape protocols, schema mapping.
2. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic, native và NHCB, quantile errors, migration và observations.
3. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile, histogram_count, histogram_sum, histogram_fraction và mixed sample behavior.
4. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): otlp.convert_histograms_to_nhcb, scrape_native_histograms, remote_write, translation strategies.
5. [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): built-in OTLP HTTP receiver, endpoint, out-of-order ingestion, resource labels, delta experimental path.
6. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): transport semantics và native histogram extensions.
7. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): protobuf v2, metadata, created timestamps và histograms.
8. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series labels/timestamps và sample identity.
9. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, range vectors, staleness và float/native sample model.

### 17.9. OpenTelemetry specifications và Collector components

10. [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Histogram/ExponentialHistogram, bucket inclusivity, Count/Sum, Scale, temporality và reset.
11. [OpenTelemetry — Prometheus and OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): mapping hai chiều explicit/classic, native/exponential, delta requirements và conversion.
12. [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters và pipeline wiring.
13. [Collector prometheus exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): /metrics exposition, native conversion, translation strategy và exemplar limitation.
14. [Collector prometheus_remote_write exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): cumulative requirements, RW1/RW2, explicit→NHCB, queue/WAL/retry.
15. [Collector prometheus receiver README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/prometheusreceiver/README.md): native scrape protobuf, native→exponential, limitations, duplicate scrapes.
16. [Collector Delta-to-Cumulative Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/deltatocumulativeprocessor/README.md): stateful conversion, max_stale và alpha status.
17. [Collector Cumulative-to-Delta Processor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/cumulativetodeltaprocessor/README.md): processor chiều ngược, statefulness và initial value behavior.
18. [OpenTelemetry — OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/): endpoint/protocol và per-signal exporter environment variables.
19. [OpenTelemetry — Metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/metrics/): metric names/units/attributes và ngữ nghĩa các phép đo.
20. [OpenTelemetry — Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/): Aggregation, View, MetricReader và temporality selection.

### 17.10. Grafana và vận hành

21. [Grafana — Prometheus datasource configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): version/backend capability và native histogram support.
22. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): querying instant/range results.
23. [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra actual queries, frames, datasource responses.
24. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue, WAL lag và retry khi dùng external storage.

**Lưu ý phiên bản:** Tính năng native histograms của Prometheus đã ổn định ở một số phiên bản 3.x, nhưng việc scrape, OTLP receive, NHCB conversion, Remote Write và các Collector components có thể có defaults/feature gates khác nhau. Với Collector contrib, README ở nhánh main mô tả trạng thái hiện hành; trước production phải đối chiếu **tag release và component registry của binary thực tế**. Đặc biệt processor delta_to_cumulative và exporter RW2 có ràng buộc maturity; đừng biến ví dụ trong bài thành cam kết hỗ trợ ở mọi version.

**Kết luận:** Ánh xạ histogram giữa OpenTelemetry và Prometheus không chỉ là đổi tên metric. **OTel explicit Histogram** có per-bucket counts cần chuyển sang classic **cumulative le buckets**, hoặc NHCB khi pipeline hỗ trợ; **OTel ExponentialHistogram** cần chuyển thành native histogram theo Scale/Offset/zero buckets. **Temporality CUMULATIVE/DELTA** và stateful conversion quyết định Count/Sum/rate có đúng hay không. Mỗi **receiver, processor, exporter, transport, storage backend và query frontend** phải được kiểm chứng bằng cùng một data point, cùng labels/time, Count/Sum/buckets và truy vấn PromQL phù hợp. Chỉ khi đó mới nên khẳng định một pipeline OTel→Prometheus **hỗ trợ histogram end-to-end**.
