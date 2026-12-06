# Ánh xạ tên metric và tag từ Micrometer sang định dạng Prometheus

Trong một ứng dụng Java/Spring Boot, lập trình viên có thể đăng ký meter tên `checkout.payment.duration` cùng tag `operation=charge`. Nhưng khi Prometheus scrape endpoint `/actuator/prometheus`, nó có thể thấy những series như `checkout_payment_duration_seconds_count{operation="charge"}`, `checkout_payment_duration_seconds_sum{operation="charge"}` và `checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"}`. Đây **không phải ba tên meter độc lập** trong code: chúng là các time series được xuất từ một Micrometer `Timer` theo quy ước của Prometheus.

Nếu nhầm giữa **tên meter gốc**, **tên time series sau chuyển đổi**, **tag của Micrometer** và **label được Prometheus thêm lúc scrape**, người vận hành dễ viết sai PromQL, cấu hình nhầm histogram, tạo metric trùng tên, hoặc đánh giá sai cardinality.

Bài thuộc chương **Java và Spring Boot** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Từ góc nhìn vận hành scrape/discovery/relabeling, PromQL, recording/alerting rules, Grafana và TSDB, chúng ta sẽ theo dõi hành trình của một meter từ **Micrometer API → registry → Prometheus exposition → target labels → time series**; đồng thời chỉ ra những điều phụ thuộc phiên bản Spring Boot, Micrometer và Prometheus Java Client.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Micrometer `Meter.Id`, `NamingConvention` và vì sao tên dạng `dot.notation` trong Java trở thành tên metric Prometheus theo `snake_case`.
2. Ánh xạ `tag key/value` thành Prometheus `label name/value` và phân biệt tags của ứng dụng với nhãn `job`, `instance` của scraper.
3. Nhận diện cách `Counter`, `Gauge`, `Timer`, `DistributionSummary` được xuất thành `_total`, `_count`, `_sum`, `_max`, `_bucket`, `_seconds` hoặc hậu tố đơn vị.
4. Giải thích vì sao cùng tên meter có thể sinh nhiều series và vì sao hai tên meter khác nhau có thể **va chạm** sau chuẩn hóa.
5. Cấu hình Spring Boot Actuator, common tags, histogram/SLO và `MeterFilter`; thiết kế tag hữu hạn, tránh raw URL/user ID.
6. Kiểm chứng ánh xạ bằng `/actuator/metrics`, `/actuator/prometheus`, `/api/v1/targets` và PromQL.
7. Chẩn đoán các trường hợp query rỗng, sai tên/hậu tố, thiếu label, histogram không có bucket, series trùng tên hoặc cardinality tăng bất thường.

## 2. Toàn bộ pipeline từ Java đến PromQL

```mermaid
flowchart LR
    APP["Java code / Spring Observations<br/>meter + tags"] --> REG["Micrometer MeterRegistry<br/>Meter.Id + Filters"]
    REG --> NC["Prometheus naming convention<br/>name, base unit, suffixes"]
    NC --> EP["Spring Actuator<br/>GET /actuator/prometheus"]
    EP --> SCR["Prometheus scrape<br/>target labels + metric relabel"]
    SCR --> TSDB["TSDB<br/>metric name + labelset"]
    TSDB --> QUERY["PromQL / rules / Grafana"]
```

Ba lớp tên rất dễ bị nhầm:

| Lớp | Ví dụ | Ai quyết định? |
|---|---|---|
| **Tên meter trong Micrometer** | `checkout.payment.duration` | Code Java, Spring instrumentation hoặc `MeterFilter` |
| **Tên metric/series Prometheus** | `checkout_payment_duration_seconds_count` | `PrometheusMeterRegistry`, loại meter, đơn vị, định dạng exposition và version |
| **Tên label Prometheus** | `operation="charge"`, `job="checkout"`, `instance="10.0.0.5:8080"` | Micrometer tags được chuyển đổi; Prometheus thêm target labels trong scrape |

**Quy tắc quan trọng:** với Prometheus, mỗi time series có định danh là **tên metric cộng toàn bộ tập nhãn**. Hai samples cùng tên nhưng khác nhãn thuộc hai series khác nhau; cùng một meter trong Micrometer có thể tạo hàng nghìn series nếu tag values không được kiểm soát.

### Meter, measurement, series là ba đối tượng khác nhau

- **Meter:** đối tượng Micrometer đăng ký trong `MeterRegistry`, có `Meter.Id` gồm tên, tags, base unit, description và type.
- **Measurement:** giá trị Micrometer ghi nhận từ Counter, Gauge, Timer, Summary, v.v.
- **Series:** tên Prometheus sau khi chuyển đổi **cộng** labelset, ví dụ `checkout_payments_total{result="success"}`.

Không có quan hệ bắt buộc **1 meter = 1 Prometheus series**. Timer và histogram thường sinh nhiều series theo thành phần của chúng.

## 3. NamingConvention: dấu chấm trở thành snake_case

Micrometer khuyến nghị **tên meter chữ thường, phân đoạn bằng dấu chấm** để có thể xuất sang nhiều backend với naming convention riêng:

```java
registry.counter("checkout.payments", "result", "success");
registry.timer("checkout.payment.duration", "operation", "charge");
```

Khi sử dụng Prometheus registry, quy ước tên thường chuyển:

| Micrometer meter name | Tên cơ sở theo Prometheus | Ghi chú |
|---|---|---|
| `checkout.payments` | `checkout_payments` | Counter có thể được thêm `_total` |
| `checkout.queue.depth` | `checkout_queue_depth` | Gauge không có hậu tố `_total` |
| `checkout.payment.duration` | `checkout_payment_duration` | Timer xuất theo đơn vị giây và hậu tố thành phần |
| `checkout.payload` với `baseUnit("bytes")` | `checkout_payload_bytes` | DistributionSummary/Counter có thể thêm hậu tố đơn vị phù hợp |
| `jvm.memory.used` | Thường là `jvm_memory_used_bytes` | Phụ thuộc `baseUnit` và instrumentation JVM |
| `http.server.requests` | Tên Prometheus sau convention có thể khác theo instrumentation/version | **Không suy tên PromQL từ chuỗi Java mà không kiểm tra scrape** |

Đặc biệt với HTTP server auto-instrumentation, một số bản Micrometer/Spring Boot cho series `http_server_requests_seconds_count`, trong khi các naming/semantic conventions mới có thể dẫn tới tên có `_duration_seconds`. Tên trong code và tên Prometheus còn phụ thuộc **meter convention** và registry sử dụng. Hãy dùng `/actuator/prometheus` để xác nhận **tên thực sự trên phiên bản đang chạy**, không coi một ví dụ trên Internet là hợp đồng cố định.

### 3.1. NamingConvention không chỉ thay dấu chấm

Prometheus đặt quy tắc cho tên metric/label; registry có thể loại hoặc chuyển một số ký tự không phù hợp, chuẩn hóa tên theo backend, gắn hậu tố đơn vị và áp dụng logic cho Counter/Timer. Vì thế:

- `checkout.payment.duration` không phải tên mà PromQL thường dùng trực tiếp.
- `checkout.payment.duration` và `checkout_payment_duration` có thể **va chạm** sau chuẩn hóa nếu được đăng ký như hai meter độc lập.
- Sự khác nhau giữa chữ hoa/chữ thường, dấu `:`, dấu chấm hoặc ký tự Unicode phụ thuộc cả quy ước Prometheus và phiên bản Prometheus Java Client. Đừng tự quy định phép thay ký tự bằng một regex “luôn đúng cho mọi bản”.
- Dùng chữ thường, dấu chấm cho meter gốc; label key ổn định và đơn vị rõ ràng để hạn chế khả năng va chạm.

### 3.2. Đừng tự thêm mọi hậu tố của Prometheus vào tên Java

Giả sử:

```java
registry.counter("checkout.payments").increment();
registry.counter("checkout.payments.total").increment();
```

Người viết có thể nghĩ sẽ có `checkout_payments_total` và `checkout_payments_total_total`. **Không nên giả định vậy**. Prometheus Java Client 1.x có các hậu tố dành riêng như `_total`, `_bucket`, `_info`, `_created`; tên được chuẩn hóa/loại hậu tố trước khi sinh metric family. Hai meter khác tên có thể cùng ánh xạ tới một tên Prometheus.

Trong **Micrometer 1.17+**, các tên khác nhau nhưng va chạm ở Prometheus registry có thể bị từ chối đăng ký, kèm warning; các phiên bản cũ có trường hợp một meter bị ghi đè/không xuất như dự kiến. Cũng có thể gặp lỗi duplicate labels lúc scrape nếu hai loại meter cùng sinh một series. **Không chữa bằng cách đổi thứ tự đăng ký meter**: sửa lại tên, loại đo, đơn vị và tags để không tạo cùng tên xuất.

Một thay đổi đáng chú ý khác: từ Micrometer 1.16 với Prometheus Java Client 1.4.x, ký tự dấu hai chấm `:` không còn bị chuẩn hóa thành `_` ở một số trường hợp như trước. Nếu hệ thống đang dùng các tên chứa ký tự đặc biệt, **đánh giá lại output sau nâng cấp** và ưu tiên tên đơn giản để tránh migration không mong muốn.

## 4. Tag của Micrometer trở thành label của Prometheus

Trong Micrometer, `Tags` hoặc `Tag.of(key, value)` mô tả các chiều phân tích. Ví dụ:

```java
Counter success = Counter.builder("checkout.payments")
    .tag("result", "success")
    .tag("customer.tier", "business")
    .register(registry);

success.increment();
```

Đầu ra Prometheus tương ứng (minh họa cho registry dùng naming convention thông thường):

```text
# HELP checkout_payments_total ...
# TYPE checkout_payments_total counter
checkout_payments_total{result="success",customer_tier="business"} 1
```

**Giá trị tag** `business` được giữ làm giá trị của label; **tên tag** `customer.tier` có thể được chuẩn hóa thành `customer_tier`. Không nhầm giá trị `success` thành hậu tố tên metric. Đối với Prometheus, `result="success"` và `result="error"` là **hai series khác nhau**, nhưng vẫn thuộc cùng một metric family.

### 4.1. Phân biệt label của ứng dụng và label của Prometheus

Một ứng dụng có thể xuất:

```text
checkout_payments_total{result="success",customer_tier="business"} 120
```

Khi target được Prometheus scrape, series trong local TSDB có thể thành:

```text
checkout_payments_total{
  result="success",
  customer_tier="business",
  job="checkout-api",
  instance="10.10.0.8:8080",
  environment="production"
}
```

Nhãn `result`/`customer_tier` đến từ **Micrometer**. Nhãn `job`/`instance` thường đến từ **Prometheus target config/discovery**. Nhãn `environment` có thể đến từ `static_configs.labels`, target relabeling hoặc Micrometer common tag tùy kiến trúc; cần phân biệt nguồn để tránh xung đột.

| Nguồn label | Ví dụ | Khi nào thêm? | Hệ quả vận hành |
|---|---|---|---|
| Micrometer tag | `result="success"` | Khi đăng ký/ghi nhận meter và xuất `/actuator/prometheus` | Có trong exporter response |
| Micrometer common tag | `application="checkout"` | Registry configuration của Spring Boot | Áp dụng rộng trên meters |
| Prometheus target label | `job="checkout-api"`, `instance="..."` | Discovery và target relabeling | Có trong TSDB sau scrape |
| Prometheus external label | `cluster="prod-eu"` | Prometheus external_labels | Dùng trong giao tiếp ngoài như remote write/alerts theo ngữ cảnh; **không mặc định hiện trên mọi query local** |
| Metric relabel label | `team="payments"` | Sau scrape, trước ingest | Áp dụng cho local samples được giữ lại |

Nếu exporter tự xuất `job`/`instance` mà Prometheus cũng thêm các nhãn này, hành vi xung đột phụ thuộc `honor_labels`. Mặc định Prometheus ưu tiên target labels; tên nhãn nguồn có thể được chuyển thành `exported_job`, `exported_instance`. Không khuyến khích tạo các tag tên `job`/`instance` trong Micrometer khi scrape/discovery đã sở hữu chúng.

### 4.2. Tag value phải có miền giá trị kiểm soát được

**Tốt:**

```text
checkout_payments_total{result="success",method="card",region="eu"}
checkout_payments_total{result="failure",method="card",region="eu"}
```

**Xấu:**

```text
checkout_payments_total{user_id="458132",request_id="d20c...",raw_uri="/orders/458132"}
checkout_payments_total{user_id="458133",request_id="d20d...",raw_uri="/orders/458133"}
```

Mỗi bộ tên metric + nhãn + giá trị nhãn khác nhau tạo một series. Chẳng hạn 3 values của `result` × 4 `method` × 5 `region` × 20 instances = **1.200 series** cho Counter. Thêm `request_id` có 50.000 giá trị có thể đẩy số tổ hợp lý thuyết tới **60 triệu series** nếu các tổ hợp đó đều xuất hiện.

Đừng dùng user ID, session ID, token, raw URL có số đơn hàng, exception message, transaction ID, timestamp hoặc email làm label. Để điều tra từng request, dùng **logs/traces** gắn trace ID; metrics chỉ giữ các chiều ổn định như route template `/orders/{id}`, nhóm HTTP status, kết quả hoặc loại nghiệp vụ đã kiểm soát.

## 5. Micrometer Counter → Prometheus `_total`

Micrometer `Counter` đo số sự kiện tích lũy, tăng khi sự kiện xảy ra. Ví dụ:

```java
Counter.builder("checkout.payments")
    .description("Payments completed.")
    .tag("result", "success")
    .register(registry)
    .increment();
```

Prometheus thường thấy:

```text
# TYPE checkout_payments_total counter
checkout_payments_total{result="success"} 128
```

Hậu tố `_total` là quy ước Counter; **không nhất thiết hiện nguyên trong tên meter Java**. Query tỷ lệ yêu cầu/giây phải dùng **tên đã xuất**:

```promql
sum by (result) (
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

Nếu ứng dụng restart, Counter có thể reset; `rate()`/`increase()` có xử lý các reset thông thường. Không tính request/s bằng `rate(checkout_payments[5m])` chỉ vì meter Java là `checkout.payments` nếu tên `checkout_payments` không tồn tại trong TSDB.

**Lưu ý:** Micrometer có `FunctionCounter`, và cách expose có thể khác Counter thông thường tùy dữ liệu nguồn; luôn xác nhận `# TYPE` cùng tên đầu ra thay vì suy từ tên class.

## 6. Micrometer Gauge → Prometheus series trạng thái

`Gauge` đọc một **trạng thái tại thời điểm scrape**: backlog, in-flight, số connection đang mở. Ví dụ:

```java
private final AtomicInteger queueDepth = new AtomicInteger(0);

public CheckoutMetrics(MeterRegistry registry) {
    Gauge.builder("checkout.queue.depth", queueDepth, AtomicInteger::get)
        .description("Jobs waiting to be handled.")
        .register(registry);
}

public void setQueueDepth(int value) {
    queueDepth.set(Math.max(0, value));
}
```

Đầu ra:

```text
# TYPE checkout_queue_depth gauge
checkout_queue_depth 17
```

`Gauge` **không có hậu tố `_total`** vì có thể tăng/giảm. Query `rate(checkout_queue_depth[5m])` nếu PromQL chạy được cũng chỉ là độ biến thiên giá trị, **không đại diện throughput**. Muốn đo số job vào/ra theo giây, instrument Counter riêng.

**Chú ý reference:** Micrometer Gauge thường giữ **weak reference** tới object được đo. Nếu object không còn strong reference từ ứng dụng, Gauge có thể báo `NaN` hoặc mất giá trị. Trong ví dụ, field `queueDepth` giữ strong reference để giá trị tiếp tục được đọc.

## 7. Micrometer Timer → nhiều series thời gian tính bằng giây

Một `Timer` ghi nhận **số lần sự kiện kết thúc**, **tổng thời gian** và thống kê khác. Lập trình viên làm việc với `Duration` hoặc đơn vị thời gian trong Java; Prometheus convention sử dụng đơn vị **seconds**.

```java
Timer timer = Timer.builder("checkout.payment.duration")
    .description("Checkout payment processing duration.")
    .tag("operation", "charge")
    .register(registry);

timer.record(Duration.ofMillis(185));
```

Các time series thường thấy:

```text
checkout_payment_duration_seconds_count{operation="charge"} 120
checkout_payment_duration_seconds_sum{operation="charge"} 21.2
checkout_payment_duration_seconds_max{operation="charge"} 0.65
```

| Prometheus series | Ý nghĩa | Kiểu/cách query |
|---|---|---|
| `checkout_payment_duration_seconds_count` | Tổng số lần đo | Counter-like; `rate()` / `increase()` |
| `checkout_payment_duration_seconds_sum` | Tổng thời lượng tính bằng **giây** | Counter-like với thời lượng không âm; `rate()` |
| `checkout_payment_duration_seconds_max` | Giá trị lớn nhất trong **cửa sổ rolling/buffer của Micrometer** | Gauge; không dùng `rate()` làm tốc độ |
| `checkout_payment_duration_seconds_bucket{le="..."}` | Số observation ≤ ranh giới bucket | Chỉ xuất khi bật histogram/SLO thích hợp |

**Không suy `_max` là “giá trị lớn nhất từ lúc khởi động”**. Micrometer Timer thường có time-window max, cửa sổ quay vòng có thể làm `_max` về 0 nếu không có observation mới theo cấu hình. Muốn p95 toàn cụm qua thời gian, dùng histogram buckets, không dùng average của `_max`.

### 7.1. Throughput và trung bình từ Timer

```promql
# Số lần xử lý mỗi giây.
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

```promql
# Thời gian xử lý trung bình (giây) trên tất cả replica.
sum by (operation) (
  rate(checkout_payment_duration_seconds_sum[5m])
)
/
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

Không tính “trung bình của các trung bình instance” nếu số request của các instance khác nhau; dùng `sum(rate(_sum)) / sum(rate(_count))` để có trung bình có trọng số theo observations. Khi denominator = 0, query có thể rỗng/NaN và cần xử lý phù hợp trong Grafana/alert.

### 7.2. Bật histogram để tính p95 toàn dịch vụ

Timer mặc định **không nhất thiết xuất `_bucket`**. Phải bật histogram/định nghĩa SLO buckets:

```java
Timer timer = Timer.builder("checkout.payment.duration")
    .tag("operation", "charge")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1))
    .register(registry);
```

Một fragment output có thể như:

```text
# TYPE checkout_payment_duration_seconds histogram
checkout_payment_duration_seconds_bucket{operation="charge",le="0.1"} 80
checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"} 113
checkout_payment_duration_seconds_bucket{operation="charge",le="1.0"} 120
checkout_payment_duration_seconds_bucket{operation="charge",le="+Inf"} 120
checkout_payment_duration_seconds_count{operation="charge"} 120
checkout_payment_duration_seconds_sum{operation="charge"} 21.2
```

Đây là **minh họa**, không phải danh sách đầy đủ buckets của `publishPercentileHistogram()`. Micrometer có thể tạo thêm nhiều bucket tùy minimum/maximum expected values và thuật toán; không giả định chỉ có bốn buckets như ví dụ. Dùng output thật để biết có `le="0.3"` hay không.

PromQL p95 theo operation sau khi cộng các replicas:

```promql
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(checkout_payment_duration_seconds_bucket[5m])
  )
)
```

Tỷ lệ observations hoàn thành trong 300 ms **chỉ khi bucket ranh giới 0.3s tồn tại**:

```promql
sum by (operation) (
  rate(checkout_payment_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (operation) (
  rate(checkout_payment_duration_seconds_count[5m])
)
```

Classic Histogram dùng `le` và buckets tích lũy, do đó không cộng tất cả bucket để tính count. Nếu dùng native histogram ở phiên bản Micrometer/Prometheus hỗ trợ, sample type và PromQL sẽ khác: native không dựa vào selector `_bucket`; phải kiểm chứng đường export và scrape chứ không giả định bật `publishPercentileHistogram()` đồng nghĩa đã có native.

### 7.3. Percentile publish tại client không giống histogram

`publishPercentiles(0.95, 0.99)` có thể xuất các series quantile tính ở ứng dụng. Không được cộng hoặc lấy trung bình `quantile="0.95"` của các replicas để gọi là p95 toàn cụm: quantile cục bộ **không tổng hợp chính xác**. Nếu SLO cần p95 giữa nhiều instances, thiết kế Histogram có buckets/phân giải phù hợp, rồi aggregate trước khi gọi `histogram_quantile()`.

## 8. DistributionSummary, TimeGauge và LongTaskTimer

Không phải mọi meter đo “duration” đều là Timer; cũng không phải mọi số đo theo chuỗi thời gian đều mang suffix `_seconds`.

| Micrometer type | Ví dụ Java meter | Kết quả Prometheus điển hình | Lưu ý |
|---|---|---|---|
| `Counter` | `checkout.payments` | `checkout_payments_total` | Sự kiện tích lũy |
| `Gauge` | `checkout.queue.depth` | `checkout_queue_depth` | Giá trị tức thời |
| `Timer` | `checkout.payment.duration` | `checkout_payment_duration_seconds_count`, `_sum`, `_max`; tùy chọn `_bucket` | Quan sát thời gian, Prometheus tính giây |
| `DistributionSummary` | `checkout.payload` với base unit bytes | `checkout_payload_bytes_count`, `_sum`, `_max`; nếu bật histogram có `_bucket` | Phân phối kích cỡ/số đo không phải duration |
| `TimeGauge` | `checkout.token.age` | Thường là một gauge với `_seconds` nếu base unit time | Giữ đúng đơn vị sau chuyển đổi |
| `LongTaskTimer` | `checkout.long.running` | Series đo các tác vụ **đang chạy**, tên và dạng `count/sum/max` phụ thuộc chế độ histogram | Không giống Timer chỉ đo việc đã hoàn thành |

Với DistributionSummary:

```java
DistributionSummary payloadSize = DistributionSummary
    .builder("checkout.payload")
    .baseUnit("bytes")
    .description("Payload size for checkout requests.")
    .register(registry);

payloadSize.record(2048);
```

Đầu ra có thể chứa `checkout_payload_bytes_count` (số observations), `checkout_payload_bytes_sum` (tổng byte) và `checkout_payload_bytes_max`. Với `serviceLevelObjectives(...)` hoặc `publishPercentileHistogram()` có thể thêm `checkout_payload_bytes_bucket`. Không tự động áp `rate()` cho `_max` vì đó là giá trị rolling maximum, không phải Counter.

Trong mọi trường hợp, **đơn vị base unit ảnh hưởng tới tên series**; đổi base unit sau khi dashboard/rules đã viết có thể tạo **metric mới**, khiến các selector cũ rỗng và lịch sử bị chia tách thành hai tên.

## 9. Spring Boot Actuator: nơi kiểm tra tên Micrometer và tên Prometheus

Với Spring Boot có Actuator và Prometheus registry, bạn có hai endpoint khác mục đích:

| Endpoint | Nội dung | Dùng tên nào? |
|---|---|---|
| `/actuator/metrics` | Danh sách meters mà Micrometer quản lý và measurements tổng hợp | **Tên Micrometer gốc**, ví dụ `checkout.payment.duration` |
| `/actuator/metrics/{meter.name}` | Drill-down một meter, tùy chọn `tag=KEY:VALUE` | Tên Micrometer gốc và **tag key/value gốc** |
| `/actuator/prometheus` | Exposition text/OpenMetrics dành cho Prometheus scraper | **Tên series đã chuyển đổi**, ví dụ `checkout_payment_duration_seconds_count` |

Ví dụ:

```bash
# Meter gốc (nếu endpoint metrics đã được expose).
curl -fsS http://localhost:8080/actuator/metrics/checkout.payment.duration

# Lọc theo tag gốc.
curl -fsSG \
  --data-urlencode 'tag=operation:charge' \
  http://localhost:8080/actuator/metrics/checkout.payment.duration

# Kiểm tra Prometheus exposition thực tế.
curl -fsS http://localhost:8080/actuator/prometheus
```

`/actuator/metrics/jvm.memory.max` vẫn dùng dấu chấm, **không phải** `/actuator/metrics/jvm_memory_max_bytes`, ngay cả khi Prometheus xuất hậu tố `_bytes`. Đây là một cách debug quan trọng: meter có tồn tại trong registry Java không? Nếu có, nó được xuất ra dưới tên nào? Sau đó mới kiểm tra Prometheus có scrape được hay không.

### 9.1. Dependency tối thiểu

Trong dự án Spring Boot sử dụng BOM/dependency management của Spring, với Gradle Groovy DSL:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Hoặc Maven, để BOM của Spring quản lý versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Spring Boot 3.x/4.x có thay đổi một số package/module auto-configuration; hướng dẫn ở đây không ép thủ công phiên bản Micrometer, vì BOM của Spring Boot đang sử dụng cần giữ các thành phần tương thích. Không kết hợp tùy tiện `micrometer-registry-prometheus` (Prometheus Java Client 1.x) với `micrometer-registry-prometheus-simpleclient` (legacy 0.x) trong cùng ứng dụng để “có đủ hai kiểu output”.

### 9.2. Expose endpoint theo chính sách

Ví dụ `application.yml` cho lab:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: checkout
      region: lab-vn
```

Spring Boot Actuator **không tự expose toàn bộ endpoints qua HTTP**; thêm `prometheus` và, nếu cần debug, `metrics` vào `management.endpoints.web.exposure.include`. Ở production, hãy giới hạn exposure, dùng authentication/authorization, network policy hoặc management port riêng; `/actuator/metrics` có thể lộ thông tin nội bộ. Cấu hình path và port còn phụ thuộc `management.server.port`/base-path và reverse proxy.

Prometheus scrape:

```yaml
scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-app:8080"]
        labels:
          environment: production
```

Sau scrape, target labels như `job`, `instance`, `environment` được áp vào samples bên cạnh tags của ứng dụng `application`, `region`, `operation`. Kiểm tra từ **mạng của Prometheus**, không chỉ từ laptop. Các label nguồn và label target có thể xung đột; cần quy định ai là nguồn sự thật của mỗi chiều.

## 10. Ví dụ Java đầy đủ: custom meters với tên và tags có chủ đích

Một Spring bean được dùng bởi ứng dụng có thể đăng ký Counter, Gauge và Timer:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Counter successPayments;
    private final Counter failedPayments;
    private final Timer paymentDuration;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public CheckoutMetrics(MeterRegistry registry) {
        this.successPayments = Counter.builder("checkout.payments")
            .description("Completed payment attempts.")
            .tag("result", "success")
            .register(registry);

        this.failedPayments = Counter.builder("checkout.payments")
            .description("Completed payment attempts.")
            .tag("result", "failure")
            .register(registry);

        this.paymentDuration = Timer.builder("checkout.payment.duration")
            .description("Time to finish a checkout payment attempt.")
            .tag("operation", "charge")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
            .register(registry);

        Gauge.builder("checkout.queue.depth", queueDepth, AtomicInteger::get)
            .description("Current number of waiting checkout jobs.")
            .register(registry);
    }

    public void recordPayment(boolean successful, Duration elapsed) {
        if (successful) {
            successPayments.increment();
        } else {
            failedPayments.increment();
        }
        paymentDuration.record(elapsed);
    }

    public void updateQueueDepth(int currentDepth) {
        queueDepth.set(Math.max(0, currentDepth));
    }
}
```

**Ngữ nghĩa instrument trong ví dụ:**

- `checkout.payments`: Counter tăng một lần khi attempt hoàn tất, phân biệt kết quả bằng tag `result`. Không dùng Counter cho queue depth vì queue có thể giảm.
- `checkout.payment.duration`: Timer ghi thời gian hoàn tất attempt; dùng histogram cho quantile/SLO có thể gộp nhiều replica.
- `checkout.queue.depth`: Gauge cập nhật từ nguồn queue có thẩm quyền. Nếu queue phân tán và mỗi replica cùng báo số toàn cục, PromQL `sum(queue_depth)` sẽ **đếm lặp**; cần chọn nguồn đo phù hợp.
- `queueDepth` giữ strong reference đến object mà Gauge quan sát. Nếu chỉ tạo `new AtomicInteger()` trong biến tạm rồi mất tham chiếu, Gauge có thể không tiếp tục xuất giá trị có nghĩa.
- `Duration` được Micrometer chuẩn hóa sang đơn vị Prometheus seconds; không nên tự nhân/chia mili-giây trong PromQL nếu output đã có `_seconds`.
- Ví dụ này dùng component Spring để giữ meter lâu dài và giảm việc gọi `registry.counter(...)` trong mỗi request. Tùy use case có thể quản lý cache meter/registrations theo cách khác, nhưng không tạo một meter mới với tag `request_id` cho mỗi request.

### Đầu ra mong đợi sau khi ghi nhận dữ liệu

Ví dụ dưới đây là **fragment minh họa**, không phải một output đầy đủ hay số liệu bảo đảm:

```text
# TYPE checkout_payments_total counter
checkout_payments_total{application="checkout",region="lab-vn",result="success"} 84
checkout_payments_total{application="checkout",region="lab-vn",result="failure"} 16

# TYPE checkout_queue_depth gauge
checkout_queue_depth{application="checkout",region="lab-vn"} 7

# TYPE checkout_payment_duration_seconds histogram
checkout_payment_duration_seconds_bucket{operation="charge",le="0.1"} 65
checkout_payment_duration_seconds_bucket{operation="charge",le="0.3"} 91
checkout_payment_duration_seconds_bucket{operation="charge",le="1.0"} 100
checkout_payment_duration_seconds_bucket{operation="charge",le="+Inf"} 100
checkout_payment_duration_seconds_count{operation="charge"} 100
checkout_payment_duration_seconds_sum{operation="charge"} 19.25
```

Trong ví dụ, các series Timer được rút gọn nhãn để dễ đọc; **ở ứng dụng thật**, `application`/`region` common tags cũng áp lên Timer. Nếu `publishPercentileHistogram()` bật, thường còn **nhiều buckets trung gian** ngoài bốn bucket được liệt kê. Khi viết test, hãy kiểm tra presence/hậu tố/tags thay vì cố khớp đúng toàn bộ dòng của fragment.

## 11. Common tags và MeterFilter: biến đổi trước khi exporter công bố

Micrometer hỗ trợ **common tags**, `MeterFilter` và `NamingConvention`. Chúng không có cùng mục đích.

| Cơ chế | Thay đổi gì? | Ví dụ |
|---|---|---|
| `commonTags` / `management.metrics.tags.*` | Gắn tags vào meters | `application=checkout`, `region=lab-vn` |
| `MeterFilter.map`, `renameTag`, `ignoreTags` | Biến đổi hoặc bỏ Meter.Id/tag keys/values trước khi xuất | Chuẩn hóa tag `result` hoặc bỏ `debug_id` |
| `MeterFilter.maximumAllowableTags` | Giới hạn số **giá trị riêng biệt** của một tag trên nhóm meters | Ngăn tạo quá nhiều `raw_uri` |
| `NamingConvention` | Chuyển tên meter/tag keys theo backend | `checkout.payment.duration` → `checkout_payment_duration...` |
| Spring Observation Convention | Đặt tên/tags khi instrument HTTP/DB/logic nghiệp vụ | `http.server.requests`, `uri`, `method`, `status` |
| Prometheus `relabel_configs`/`metric_relabel_configs` | Đổi/loại target và samples trong Prometheus scrape pipeline | Thêm target `job`, lọc samples |

Các cơ chế **diễn ra ở thời điểm khác nhau**. Sửa ở Micrometer trước khi đăng ký meter thường bảo vệ cardinality từ nguồn tốt hơn việc chỉ drop metrics sau khi exporter đã tạo chúng.

### 11.1. Ví dụ MeterFilter an toàn

Một bean Spring áp dụng MeterFilter lên Spring-managed registry:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricFilters {
    @Bean
    MeterFilter ignoreDebugTag() {
        return MeterFilter.ignoreTags("debug_id");
    }
}
```

Chỉ dùng khi `debug_id` thật sự không cần cho metrics. Nếu hai meters khác nhau **chỉ phân biệt bởi tag đó**, bỏ nó có thể làm mất khả năng phân biệt các phép đo/đăng ký bị hợp nhất; nên sửa instrumentation tại nguồn để thu đúng đại lượng tổng hợp.

### 11.2. Kiểm soát số giá trị của tag

Khi không thể sửa code tạo tag ngay, có thể áp giới hạn với `MeterFilter.maximumAllowableTags`, nhưng **không coi đây là cách tổng hợp dữ liệu**. Các meters vượt ngưỡng có thể bị từ chối (NOOP), khiến traffic thực tế không còn được đo đầy đủ:

```java
@Bean
MeterFilter limitPaymentResultValues() {
    return MeterFilter.maximumAllowableTags(
        "checkout.payments",
        "result",
        4,
        MeterFilter.deny()
    );
}
```

Giá trị `4` là ví dụ cho tag result được kiểm soát; không dùng chung cho `uri`, `exception` hoặc các tags có miền giá trị khác. Nên thiết kế tag từ đầu theo tập hữu hạn, ví dụ chuẩn hóa URI template ở Spring MVC thay vì đưa raw URI vào rồi xử lý bằng filter.

## 12. HTTP server metrics tự sinh và chuyện tên có thể thay đổi

Spring Boot có thể tự instrument request HTTP với meter nền tảng tên `http.server.requests` (tùy bộ Micrometer Observation/semantic convention đang dùng). Những tags thường có **method**, **uri template**, **status**, **exception** và **outcome**; tập tags và convention có thể thay đổi theo Spring Boot version, Spring MVC/WebFlux và thư viện Observation.

Ví dụ concept:

```text
Micrometer:
  name: http.server.requests
  tags:
    method: GET
    uri: /orders/{id}
    status: 200
    outcome: SUCCESS

Prometheus:
  http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200",...}
```

Tên Prometheus trong ví dụ phản ánh một kiểu convention phổ biến; trên version/convention khác có thể có `http_server_requests_duration_seconds_count`. Kiểm tra endpoint `/actuator/prometheus` trước khi hard-code dashboard hoặc alert; không đoán tên từ `http.server.requests`.

### Vì sao uri phải là template?

Nếu ứng dụng ghi:

```text
uri="/orders/10001"
uri="/orders/10002"
uri="/orders/10003"
```

mỗi request khác ID có thể tạo một series mới. Nếu dùng:

```text
uri="/orders/{id}"
```

thì các request cùng route chia sẻ một label value, Counter/Timer vẫn tăng theo số request chứ không cần thêm series cho mỗi ID. Nếu route không match hoặc xảy ra 404, nhiều framework dùng một label gộp như `NOT_FOUND`; kiểm tra phiên bản vì cách đặt nhãn cụ thể khác nhau.

**Không nên bỏ `uri` hoàn toàn** nếu dashboard cần latency per-route; thay vì vậy giới hạn bằng route template và nhóm các path lạ. Nếu muốn SLO theo HTTP status, kiểm soát giá trị `status` (thường là số mã HTTP dạng chuỗi) và nhớ rằng `status` không được nhét vào tên metric.

## 13. PromQL: chọn tên đúng và tổng hợp tags đúng

### 13.1. Throughput và tỷ lệ lỗi từ Counter

```promql
sum by (result) (
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

```promql
sum(
  rate(checkout_payments_total{job="checkout-api",result="failure"}[5m])
)
/
sum(
  rate(checkout_payments_total{job="checkout-api"}[5m])
)
```

Biểu thức thứ hai là tỷ lệ failure từ 0 đến 1 theo các payment attempts đã được instrument, **không mặc định là HTTP 5xx error rate**. Nếu denominator bằng 0 trong khoảng không traffic, giá trị tỷ lệ có thể không có nghĩa.

### 13.2. Latency trung bình và p95

```promql
# Mean duration theo operation.
sum by (operation) (rate(checkout_payment_duration_seconds_sum[5m]))
/
sum by (operation) (rate(checkout_payment_duration_seconds_count[5m]))
```

```promql
# p95 từ classic histogram, tổng hợp buckets qua các replica.
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(checkout_payment_duration_seconds_bucket[5m])
  )
)
```

**Lý do giữ nhãn `le`:** classic histogram có một series theo mỗi giới hạn bucket. Nếu `sum by (operation)` mà bỏ `le` trước khi tính quantile, bạn mất cấu trúc bucket và tính ra giá trị sai hoặc không còn kết quả.

### 13.3. Đừng nhập nhằng label name và metric name

**Sai:**

```promql
rate(checkout.payments[5m])
```

PromQL không dùng tên Micrometer có dấu chấm để tìm series Prometheus. **Đúng** với output Counter của ví dụ:

```promql
rate(checkout_payments_total[5m])
```

**Sai về ngữ nghĩa:**

```promql
rate(checkout_queue_depth[5m])
```

Gauge queue depth có thể lên/xuống; rate của Gauge không phải throughput xử lý. Cần instrument Counter số job enqueue/dequeue riêng.

**Không lấy trung bình p95 của từng replica:** quantile không cộng được theo phép trung bình đơn giản. Dùng histogram buckets, `sum by (le, ...)` rồi `histogram_quantile()`.

## 14. Va chạm tên, thiếu thống nhất tags và tác động của version

Micrometer Prometheus registry có hai họ client cần phân biệt:

| Thành phần | Vai trò | Điều cần kiểm tra |
|---|---|---|
| `micrometer-registry-prometheus` | Registry dùng Prometheus Java Client **1.x** hiện hành | Naming convention, suffix, histogram, duplicate rules, exposition formats |
| `micrometer-registry-prometheus-simpleclient` | Registry dùng Prometheus Java Client **0.x** legacy (đã deprecated trong một số dòng) | Tên và khả năng export có thể khác; không tự pha trộn |
| Spring Boot BOM | Quản lý các version tương thích | Không nâng riêng Micrometer/Prometheus Java Client tùy tiện |
| Spring Observation/convention | Quyết định tên/tags instrumentation HTTP/JVM hiện có | Một thay đổi convention có thể đổi tên time series |

**Những cảnh báo cần nhớ qua các đợt nâng cấp:**

1. **Micrometer 1.13 / Prometheus Java Client 1.x:** các hậu tố dành riêng như `_total`, `_bucket`, `_info`, `_created` có logic riêng; tên meter trong code đã chứa suffix có thể bị chuẩn hóa khác kỳ vọng.
2. **Micrometer 1.16:** thay đổi handling dấu `:` trong tên/tag do Prometheus Java Client 1.4.x hỗ trợ Unicode; tên chứa ký tự đặc biệt cần được đối chiếu lại sau upgrade.
3. **Micrometer 1.17:** Prometheus registry có cách xử lý **duplicate Prometheus names** rõ ràng hơn, có thể không đăng ký meter sau nếu ánh xạ trùng với meter trước. Trường hợp nhiều meter sinh cùng một time series vẫn có thể lỗi lúc scrape.
4. **Các phiên bản sau:** naming/semantic convention và hỗ trợ native histogram có thể tiếp tục thay đổi. Kiểm tra tài liệu đúng version và output thực tế thay vì duy trì giả định cố định.

### 14.1. Những mẫu va chạm thường gặp

| Meter gốc hoặc thiết kế | Va chạm/sai lệch tiềm năng | Cách phòng tránh |
|---|---|---|
| `checkout.payments` Counter và `checkout.payments.total` Counter | Có thể cùng ánh xạ tới `checkout_payments_total` | Chọn một tên meter có nghĩa, không tự thêm suffix |
| `checkout.payment.duration` Timer và Gauge tên `checkout.payment.duration.seconds.max` | Gauge có thể trùng `_seconds_max` do Timer sinh | Không đặt custom meter trùng thành phần đã được Timer xuất |
| `http.requests` với tags `status` ở một chỗ và `result` ở chỗ khác | Một metric family có tập label keys không nhất quán | Chuẩn hóa tập tag keys cho mọi meters cùng tên |
| `result="success"` với `result="Success"` | Tách thành hai series dù ý nghĩa giống nhau | Dùng enum/constant chuẩn hóa giá trị |
| Tag `uri` chứa raw path | Churn/cardinality cao; chi phí TSDB/remote tăng | Dùng route template và giới hạn unknown paths |
| Tự thêm `job`/`instance` trong ứng dụng | Xung đột với labels của Prometheus scrape | Để target/discovery sở hữu hai nhãn này |

Nếu hai meter có cùng tên nhưng khác **tập tag keys**, behavior có thể tùy phiên bản. Không thiết kế dựa vào việc hệ thống “tự bổ sung missing tags”: các series trong cùng metric family cần cùng tập nhãn có ý nghĩa ổn định để truy vấn nhất quán. Khi `/actuator/prometheus` trả 500 hoặc log nêu duplicate samples/labels, đọc log Micrometer Prometheus registry và kiểm tra tất cả nơi đăng ký tên metric đó.

## 15. Quy trình debug ánh xạ từ code đến TSDB

### Tình huống A — `/actuator/metrics` có meter nhưng PromQL rỗng

Kiểm tra theo thứ tự:

1. Gọi `/actuator/metrics/checkout.payment.duration`. Nếu có meter, Spring đang giữ meter theo tên gốc.
2. Gọi `/actuator/prometheus`. Tìm **tên đã chuyển đổi** như `checkout_payment_duration_seconds_count`; đừng tìm nguyên `checkout.payment.duration`.
3. Kiểm tra `management.endpoints.web.exposure.include`, dependencies Prometheus registry và các `MeterFilter` (một filter có thể từ chối meter).
4. Trong Prometheus Targets, xác nhận `metrics_path: /actuator/prometheus`, host/port, auth/TLS và `up{job="checkout-api"} == 1`.
5. Nếu target UP nhưng metric không có, kiểm tra `metric_relabel_configs`, labels trong selector và khả năng metric chỉ được đăng ký **sau sự kiện đầu tiên**.
6. Khi tìm thấy, dùng tên series đã xuất để sửa recording/alerting rules và Grafana variables.

### Tình huống B — Counter không có hậu tố như kỳ vọng

Kiểm tra `# TYPE` và tên thật trên `/actuator/prometheus`. Một meter có tên Java kết thúc `total` không có nghĩa registry sẽ nối `_total` lần nữa. Có thể còn khác biệt giữa legacy simpleclient và registry hiện hành. Không viết hàng loạt PromQL dựa trên một công thức nối chuỗi chưa được kiểm chứng.

### Tình huống C — Timer có `_count`/`_sum` nhưng không có `_bucket`

Nguyên nhân phổ biến: chưa bật percentile histogram hoặc SLO buckets cho đúng meter. Kiểm tra:

- Có `publishPercentileHistogram()`/`serviceLevelObjectives()` ở code, hoặc property `management.metrics.distribution.percentiles-histogram...`/`slo...` được đặt đúng tên meter gốc?
- Có đủ observations để meter đã được đăng ký?
- Có dùng Prometheus registry đúng và loại sample/histogram tương thích?
- Dữ liệu có bị `metric_relabel_configs` drop riêng các series `_bucket` không?

Đừng nhầm `publishPercentiles(0.95)` với một histogram có buckets tổng hợp được qua các replicas.

### Tình huống D — Tag đổi tên hoặc biến mất

Đối chiếu:

1. Tag key/value được tạo trong code.
2. `MeterFilter` và common tags biến đổi tại Micrometer registry.
3. `NamingConvention` chuẩn hóa tag key sang Prometheus label name.
4. `relabel_configs`/`metric_relabel_configs` áp nhãn target và chỉnh samples sau scrape.
5. `honor_labels` khi có xung đột.

Nếu viết `customer.tier` trong code, truy vấn PromQL thường phải dùng `customer_tier` theo output Prometheus. Nếu xóa nhãn ở `metric_relabel_configs`, dữ liệu local cũng không còn nhãn ấy; nếu xóa chỉ tại `write_relabel_configs` thì local vẫn có thể còn nhưng backend từ xa mất.

### Tình huống E — Cardinality/churn tăng sau release

Đối chiếu series count và label values tại TSDB:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Kiểm tra API `/api/v1/status/tsdb` để tìm metric family và label có nhiều giá trị, sau đó đọc `/actuator/prometheus` và instrumentation. Đặc biệt kiểm tra tags `uri`, `user_id`, `session_id`, `error_message`, `order_id`. Không chỉ tăng memory của Prometheus: sửa **nguồn tạo tag động** trước, rồi mới cân nhắc lọc ở scrape/remote pipeline.

## 16. Bài thực hành: ánh xạ ba meter từ Java sang Prometheus

**Điều kiện:** một ứng dụng Spring Boot có Actuator/Prometheus registry, `curl`, Prometheus Server đã cấu hình scrape `/actuator/prometheus`. Nên dùng một phiên bản Spring Boot được quản lý BOM và một môi trường lab; không chạy các thử nghiệm tag cardinality cao trên production.

### Phần A — Khởi tạo và đối chiếu tên

1. Thêm `spring-boot-starter-actuator` và `micrometer-registry-prometheus`.
2. Expose `health`, `metrics`, `prometheus` và thêm common tags `application`, `region`.
3. Đăng ký ba meters: `checkout.payments` (Counter), `checkout.queue.depth` (Gauge), `checkout.payment.duration` (Timer).
4. Gọi endpoints `/actuator/metrics/{meter.name}` để ghi tên meter gốc và tags theo Java.
5. Gọi `/actuator/prometheus`, tìm tên đầu ra `checkout_payments_total`, `checkout_queue_depth` và `checkout_payment_duration_seconds_count`/`_sum`; ghi lại khác biệt nếu naming version không giống ví dụ.

### Phần B — Tạo traffic và bật histogram

1. Tạo ít nhất 100 payment attempts trong lab, có cả success và failure; cập nhật Gauge bằng số job đang chờ.
2. Bật `publishPercentileHistogram()` và SLO bucket 300ms cho Timer; xác nhận `_bucket` và `le="0.3"` xuất hiện nếu version/registry cung cấp.
3. Query `rate(checkout_payments_total[5m])` theo `result`; query `sum(rate(_sum)) / sum(rate(_count))` cho latency trung bình.
4. Query p95 bằng `histogram_quantile(0.95, sum by (le, operation) (rate(..._bucket[5m])))`.
5. Nếu có hai replicas, tổng hợp buckets theo `le, operation` trước khi tính p95. So với p95 của một replica để hiểu sự khác biệt.

### Phần C — Xem tag mapping và kiểm tra collision

1. Đăng ký tag `customer.tier=business` trong một Counter thử nghiệm; kiểm tra output Prometheus và ghi lại **tên label thực tế**.
2. Thay `customer.tier` bằng `customer_tier` trong meter khác và quan sát có khả năng ánh xạ trùng; không sử dụng hai phiên bản này đồng thời trên cùng metric family production.
3. Trong lab riêng, thử hai Counter `collision.test` và `collision.test.total`; kiểm tra warning/log hoặc hành vi registry phiên bản đang dùng. **Không để cấu hình va chạm trong bản ứng dụng cuối**.
4. Thử tag `uri` dạng template `/orders/{id}`, so với raw path trong một bài kiểm tra **rất ít request**; giải thích tại sao raw path làm tăng series.

### Phần D — Kiểm tra qua Prometheus và Grafana

1. Xác minh `up{job="checkout-api"}==1`, kiểm tra `scrapeUrl` đúng endpoint Actuator.
2. Chạy query Counter, Gauge, Timer; chụp lại tên series và labels để tạo dashboard.
3. Thêm alert ví dụ khi `rate(checkout_payments_total{result="failure"}[5m])` cao và p95 từ histogram vượt SLO (ngưỡng theo lab, không dùng cho production nguyên xi).
4. Theo dõi `prometheus_tsdb_head_series` trước/sau thay đổi tag; đối chiếu chi phí đo và khả năng drill-down.
5. Trả lại code sạch: không có raw user ID, token hoặc động hóa tên metric.

### Câu hỏi tự kiểm tra

1. **Meter Java `checkout.payment.duration` có nghĩa PromQL selector dùng nguyên chuỗi này?** Không; dùng tên exposition Prometheus sau naming convention.
2. **Một Timer chỉ tạo một series?** Không; có thể tạo `_count`, `_sum`, `_max` và `_bucket`, mỗi thành phần còn nhân theo các tag values.
3. **Tag `customer.tier` trong Java chắc chắn truy vấn bằng `customer.tier` không?** Không; thường được chuẩn hóa thành `customer_tier`, phải xem output.
4. **`job` và `instance` thường đến từ đâu?** Prometheus target/discovery, không phải bắt buộc từ Micrometer.
5. **Nếu tên Counter Java đã có hậu tố `total`, registry có chắc xuất `_total_total` không?** Không; suffix đặc biệt có logic riêng và còn có nguy cơ collision.
6. **`http.server.requests` có luôn xuất một tên Prometheus bất biến qua mọi phiên bản không?** Không; phụ thuộc Meter/Observation convention và version, cần kiểm chứng.
7. **`publishPercentiles(0.95)` có thay thế histogram bucket khi muốn p95 toàn cụm không?** Không; p95 tại client không cộng được chính xác.
8. **Một tag `request_id` mới cho từng request có ảnh hưởng gì?** Gây time series mới liên tục, tăng cardinality/churn và gánh nặng TSDB.

## 17. Checklist trước khi đưa instrumentation vào production

| Hạng mục | Điều cần xác minh |
|---|---|
| Tên meter | Dạng chữ thường/dot notation nhất quán; có một ý nghĩa đo lường rõ |
| Tên Prometheus | Đã đối chiếu `/actuator/prometheus` trên phiên bản thực tế |
| Suffix và đơn vị | Counter `_total`; Timer `_seconds_*`; DistributionSummary giữ base unit đúng |
| Tags | Keys ổn định, values hữu hạn, không chứa ID/token/email/raw path |
| Ownership labels | Micrometer giữ dimension nghiệp vụ; target/discovery giữ `job`/`instance` |
| Trùng tên | Không có hai Meter.Id khác nhau cùng chuẩn hóa thành một metric Prometheus |
| Histogram | Bật có chủ đích; SLO bucket tồn tại; cardinality theo buckets được tính ngân sách |
| Spring Actuator | Registry dependency và endpoint exposure phù hợp, không public tùy tiện |
| PromQL | Dùng tên output thật, sum/rate đúng loại metric, histogram_quantile giữ `le` |
| Đổi phiên bản | Đã so output trước/sau nâng Micrometer, Prometheus Java Client, Spring Boot |
| Alerting | Không dùng một selector cũ đã biến mất sau đổi naming convention |
| TSDB | Theo dõi series count/churn/scrape size và remote write sau release |

## 18. Tài liệu tham khảo chính thức

- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): dot notation, chuyển tên theo backend, common tags và rủi ro tag values.
- [Micrometer — Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): Meter.Id, Counter/Gauge/Timer/DistributionSummary/LongTaskTimer.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/1.17/implementations/prometheus.html): registry 1.x vs simpleclient, Timers, histogram, `_count`, `_sum`, `_max`, `_bucket`.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): biến đổi tên/tags, ignore/rename, giới hạn giá trị tag, phân phối.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): SLO buckets, `publishPercentileHistogram()` và local percentiles.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `/actuator/metrics`, `/actuator/prometheus`, HTTP metrics, common tags và distribution config.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): tham chiếu khi vận hành ứng dụng Spring Boot 3.x.
- [Micrometer 1.13 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.13-Migration-Guide): suffix đặc biệt của Prometheus Java Client 1.x.
- [Micrometer 1.16 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.16-Migration-Guide): thay đổi ký tự đặc biệt trong naming convention.
- [Micrometer 1.17 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.17-Migration-Guide): duplicate Prometheus names/time series và cách xử lý khi nâng cấp.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tên metric, đơn vị base units, hậu tố và giới hạn cardinality.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cách tính trung bình, p95 và tỷ lệ dưới ngưỡng.

**Ghi nhớ:** **Tên Micrometer không phải tên PromQL**. Micrometer dùng meter name/tags; Prometheus registry chuyển tên, gắn đơn vị/hậu tố và tạo nhiều series tùy loại meter; Prometheus scraper bổ sung target labels. Muốn vận hành đáng tin cậy, hãy kiểm chứng đủ chuỗi **`/actuator/metrics` → `/actuator/prometheus` → Targets/`up` → PromQL**, duy trì tags hữu hạn và kiểm tra va chạm tên sau mỗi lần nâng cấp.
