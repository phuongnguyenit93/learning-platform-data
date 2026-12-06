# So sánh histogram cổ điển với native histogram trên cùng tải đo

## 1. Mục tiêu: cùng một luồng request, hai cách mô tả phân phối

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta sử dụng Prometheus để thu thập metrics chuỗi thời gian, thiết kế nhãn và cardinality, tính PromQL, ghi recording/alerting rules và xem Grafana. Khi đo **phân phối độ trễ HTTP**, một câu hỏi rất thực tế là: *nên dùng classic histogram hay native histogram, và tại sao cùng tải đo lại có thể cho p95 khác nhau?*

Các câu hỏi cần trả lời bằng dữ liệu thực:

- p50/p90/p95/p99 của toàn dịch vụ, không chỉ một replica, là bao nhiêu?
- Bao nhiêu phần trăm requests hoàn tất trong ngưỡng SLO **300 ms**?
- Khi đổi ngưỡng từ 300 ms sang 600 ms, có phải sửa instrumentation không?
- Mỗi bộ nhãn `route`/`method`/`status` tạo bao nhiêu series và tốn bao nhiêu TSDB?
- Muốn migration an toàn sang native histogram, phải sửa PromQL và cấu hình scrape gì?

**Classic histogram** mô tả phân phối bằng **nhiều float time series** có nhãn `le`, cộng thêm series `_sum` và `_count`. **Native histogram** biểu diễn count, sum và các bucket bên trong **một composite histogram sample** của **một time series cho mỗi bộ nhãn**. Cả hai đều là phép đo phân phối; chỉ **cách lưu và cách truy vấn khác nhau**.

Đừng hiểu “native” là một percentile có độ chính xác tuyệt đối. Cả hai vẫn **ước lượng quantile** từ buckets; sai số phụ thuộc bucket boundaries và giả định nội suy. Native histogram có lợi thế lớn về **độ phân giải linh hoạt** và **chi phí chuỗi**, nhưng không bảo đảm rẻ hơn cho mọi workload và mọi cấu hình. <small>Chương: **Truy vấn phân phối**. Bài tập trung vào cùng một tải đo, so sánh truy vấn và kiểm chứng; không thay thế vòng Content QA chuyên sâu của pipeline.</small>

### Kết quả học tập

1. Phân biệt classic, native exponential và **native histogram with custom bucket boundaries (NHCB)**.
2. Đọc được `_bucket{le}`, `_count`, `_sum` và sample histogram native.
3. Viết PromQL tương đương cho **request rate, mean latency, p95, phần trăm dưới ngưỡng, Apdex**.
4. Tự tính p95 từ bảng bucket và giải thích vì sao khác ground truth.
5. Biết **`rate` trước `sum`**, giữ `le` cho classic và **không thêm `le`** cho native.
6. Lập kế hoạch migration/dual scrape theo phiên bản Prometheus, đo chi phí TSDB và xem warnings.

## 2. Bảng so sánh nhanh

| Thuộc tính | Classic histogram | Native exponential histogram | NHCB |
| --- | --- | --- | --- |
| Bucket | Các ngưỡng cố định, cấu hình trước | Bucket exponential động theo **schema/resolution** | Ngưỡng tùy chỉnh lấy từ classic hoặc nguồn native custom |
| Biểu diễn PromQL | Float series `_bucket{le}`, `_sum`, `_count` | Một series với histogram sample | Một series với histogram sample |
| Nhãn `le` | Có ở các bucket series | Không | Không ở kết quả composite |
| Số series / bộ nhãn | Số buckets + 2 series | Thường 1 | Thường 1 |
| Quantile | Nội suy tuyến tính trong bucket | Nội suy exponential ở bucket chuẩn (linear ở zero bucket) | Nội suy tuyến tính như classic |
| Truy vấn p95 sau gộp | `histogram_quantile(0.95,sum by(le,...)(rate(..._bucket[5m])))` | `histogram_quantile(0.95,sum by(...)(rate(metric[5m])))` | Giống native |
| Phân số dưới ngưỡng | Chính xác theo bucket nếu **ngưỡng tồn tại**; không thì ước lượng | `histogram_fraction` ước lượng theo bucket | `histogram_fraction`, nội suy kiểu classic |
| Hợp nhất replicas | Gộp bucket tương ứng, giữ `le` | Gộp histogram; schema chuẩn có thể hạ độ phân giải để tương thích | Phụ thuộc custom boundaries, không luôn gộp được |
| Thay đổi ngưỡng SLO | Có thể cần đổi bucket layout | Query lại theo ngưỡng mới mà không đổi bucket cố định | Vẫn chịu giới hạn custom boundaries |
| Công cụ/compatibility | Rộng, lâu đời | Cần collector/server/backend/PromQL hỗ trợ | Cần hỗ trợ NHCB trong stack |

Một **native histogram sample chứa nhiều thông tin hơn một float sample**, nên “1 series thay vì 10 series” **không** có nghĩa giảm đúng 10 lần dung lượng RAM/WAL/network. Phải benchmark bằng workload và retention thực tế.

## 3. Sơ đồ: cùng observations đi vào hai dạng histogram

```mermaid
flowchart LR
    R["HTTP requests<br/>latencies: 0.10s, 0.25s, 0.75s"] --> L["Instrumentation / recorder"]
    L --> C["Classic histogram<br/>_bucket{le}, _sum, _count"]
    L --> N["Native histogram<br/>một composite sample"]
    C --> PC["Prometheus float series<br/>TSDB + PromQL"]
    N --> PN["Prometheus native samples<br/>TSDB + PromQL"]
    PC --> QC["rate(bucket) → sum by(le,job)<br/>→ histogram_quantile"]
    PN --> QN["rate(histogram) → sum by(job)<br/>→ histogram_quantile"]
    QC --> G["Grafana / SLO / Alertmanager"]
    QN --> G
```

Một ứng dụng có thể instrument **cùng event** vào hai histogram khác tên để so sánh song song. Khi một thư viện phát ra **cả classic lẫn native cho cùng metric name**, Prometheus có tùy chọn ingest cả hai. Hai phương án có yêu cầu client library và cấu hình scrape khác nhau, không được giả định chúng tự xuất đồng thời.

## 4. Thiết kế một workload chuẩn để so sánh công bằng

Thay vì so sánh hai hệ thống ngẫu nhiên, ta cố định **cùng 1.000 HTTP request durations** trong một cửa sổ quan sát, chia đều giữa hai replicas:

| Duration quan sát | Replica A | Replica B | Tổng số | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| 0,10 s (100 ms) | 250 | 250 | 500 | 50% |
| 0,25 s (250 ms) | 200 | 200 | 400 | 40% |
| 0,75 s (750 ms) | 50 | 50 | 100 | 10% |
| **Tổng** | **500** | **500** | **1.000** | **100%** |

Đây là **dữ liệu mô phỏng giảng dạy**, không phải phép đo của môi trường production. Mỗi request phải được gọi `Observe(duration_seconds)` ở **cả hai định dạng** với **cùng duration**, để tránh sai khác do sampling.

Giả sử các events được phân bố đủ đều trong khoảng 5 phút, hai exporters được scrape ổn định, không reset Counter, và các phép `rate(...[5m])` có đủ samples để giữ tỷ trọng gần với bảng.

### Giá trị tham chiếu (ground truth)

- **Mean:** `(500×0.10 + 400×0.25 + 100×0.75) / 1000 = 0.225 s` = **225 ms**.
- **p50:** 0,10 s theo nearest-rank với các observations đã cho.
- **p90:** 0,25 s.
- **p95:** 0,75 s, vì observations thứ 901–1000 đều có duration 750 ms.
- **Tỷ lệ requests ≤ 300 ms:** `(500+400)/1000 = 0.90` = **90%**.
- **Tỷ lệ requests ≤ 600 ms:** cũng **90%**, vì không có request nào trong (250,750) ms.

Trong dữ liệu thực, hãy dùng **một reference từ raw event logs/traces** hoặc phép tổng hợp event durations được kiểm soát để làm mốc; không mặc định p95 của định dạng nào là “đúng tuyệt đối”.

## 5. Classic histogram: các buckets là Counter tích lũy

Giả sử instrumentation classic đặt ba finite buckets `0.1`, `0.3`, `1.0` (đơn vị **giây**) và bucket `+Inf` do client library cung cấp.

Sau khi mỗi replica quan sát 500 requests, các series của A sẽ tương tự:

```text
# TYPE demo_http_request_duration_classic_seconds histogram
demo_http_request_duration_classic_seconds_bucket{instance="a",le="0.1"} 250
demo_http_request_duration_classic_seconds_bucket{instance="a",le="0.3"} 450
demo_http_request_duration_classic_seconds_bucket{instance="a",le="1.0"} 500
demo_http_request_duration_classic_seconds_bucket{instance="a",le="+Inf"} 500
demo_http_request_duration_classic_seconds_sum{instance="a"} 112.5
demo_http_request_duration_classic_seconds_count{instance="a"} 500
```

Replica B cũng có các số tương tự vì dữ liệu được chia đều. Dòng trên là **trích đoạn exposition minh họa**, có thể có `# HELP` và các nhãn `job`/`service` khác do scrape.

### Vì sao bucket `le="0.3"` là 450, không phải 200?

`le` nghĩa là *less than or equal*. Classic buckets là **cumulative**:

- `le=0.1` chứa 250 requests 100 ms.
- `le=0.3` chứa **250 requests 100 ms + 200 requests 250 ms = 450**.
- `le=1.0` chứa tất cả 500.
- `le=+Inf` chứa tất cả 500.

Không cộng trực tiếp 250+450+500+500 để lấy tổng observations: làm vậy **đếm trùng** vì bucket tích lũy.

### Số series với nhãn gốc cố định

Ba finite thresholds + một `+Inf` tạo **4 bucket series**, thêm `_sum` và `_count` = **6 series cho một bộ nhãn** (ví dụ một replica). Hai replicas như ví dụ = **12 series** cho riêng histogram này, chưa tính series khác.

Nếu có `B` finite buckets, số float series thông thường cho một tổ hợp labels là `B + 3` (thêm `+Inf`, `_sum`, `_count`). Giả định mỗi histogram có đủ các bucket và không có thay đổi đặc biệt do compatibility.

## 6. Native histogram: count, sum và bucket populations cùng một sample

Một native histogram dùng một composite sample gồm:

- `count`: số observations.
- `sum`: tổng giá trị observations.
- `schema`: cách xác định ranh giới bucket.
- Bucket populations cho các khoảng giá trị dương/âm và **zero bucket** (với standard exponential schema).
- Metadata phụ trợ theo quy ước format và client/server.

Biểu diễn sau là **pseudo-JSON giảng dạy**, **không phải format `/metrics` text để copy vào exporter**:

```json
{
  "metric": "demo_http_request_duration_native_seconds",
  "labels": {"instance": "a", "job": "api"},
  "sample": {
    "kind": "native_histogram",
    "count": 500,
    "sum": 112.5,
    "schema": "standard_exponential",
    "buckets": "dynamic populations around 0.10, 0.25 and 0.75 seconds"
  }
}
```

Mỗi replica có **một histogram series** cho một bộ nhãn `job/instance/...`, thay vì 6 float series như classic. Tuy nhiên composite sample chứa **nhiều bucket populations**, có thể cần nhiều bytes hơn một sample float đơn.

**Native histogram không mặc định chỉ dùng OpenMetrics text thông thường.** Việc scrape/định dạng phụ thuộc khả năng của client và protocol negotiation; trên Prometheus 3.x native histogram thường được scrape qua protobuf-compatible exposition. Không “giả” các dòng `_bucket{le}` để tạo một native sample.

### Standard exponential schema và NHCB không giống nhau

- **Native exponential:** các ranh giới bucket xác định theo cấp số nhân, độ phân giải do schema/bucket factor quyết định. Các schema chuẩn cho phép hạ độ phân giải để merge.
- **NHCB (native histogram with custom bucket boundaries):** composite sample nhưng giữ các ranh giới tùy chỉnh. Có thể được tạo bằng cách chuyển đổi classic lúc ingest. Truy vấn bằng các hàm native, nhưng **sai số quantile về cơ bản vẫn như bucket classic ban đầu**.

Đừng tuyên bố “đổi classic thành NHCB là tự nâng độ phân giải” — thao tác ấy **đổi representation**, không thể khôi phục dữ liệu mà classic buckets chưa bao giờ đo.

## 7. Classic p95 trên cùng workload: tự tính kết quả 650 ms

Sau khi gộp hai replicas theo đúng nhãn `le`:

| Bucket boundary | Cumulative observations |
| --- | ---: |
| `le="0.1"` | 500 |
| `le="0.3"` | 900 |
| `le="1.0"` | 1.000 |
| `le="+Inf"` | 1.000 |

Với `φ=0.95` và tổng 1.000 observations, cần tìm vị trí thứ **950**. Bucket chứa quantile là **(0.3,1.0]** vì đến `0.3` chỉ có 900 observations, đến `1.0` có 1.000.

Prometheus `histogram_quantile()` nội suy tuyến tính trong classic bucket. Ước lượng:

\[
q_{0.95}^{classic}
=0.3+\frac{950-900}{1000-900}(1.0-0.3)
=0.65\ \mathrm{s}.
\]

**Kết quả classic p95 ≈ 650 ms**, trong khi **p95 ground truth = 750 ms**. Lý do: bucket (300,1000] ms quá rộng, và `histogram_quantile()` **không biết** 100 observations cuối thực ra đều ở 750 ms.

Đây là **sai số nội suy**, không phải Prometheus mất request. Với bucket đủ hẹp quanh p95, sai số có thể nhỏ hơn. Ngược lại, bucket quá rộng ở vùng SLO có thể làm quantile ước lượng sai đáng kể.

### Cách cải thiện classic

Đặt các finite buckets quanh mức cần phân tích, ví dụ thêm các ngưỡng 0.5, 0.7, 0.8 thay vì chỉ 0.3 và 1.0. Khi p95 rơi vào bucket nhỏ, miền sai số hẹp hơn. Nhưng thêm buckets tạo **thêm float series cho mỗi labelset**, tăng ingestion, TSDB, remote-write và chi phí truy vấn.

**Không được âm thầm đổi bucket layout giữa các replicas** khi vẫn aggregate theo `le`: histogram thiếu bucket tương ứng có thể làm quantile tổng không đầy đủ mà không nhất thiết có cảnh báo rõ.

## 8. Native p95: cùng sự thật, nội suy ở các buckets hẹp hơn

Với native exponential histogram có bucket factor khoảng **1.1** (tùy client), các bucket giá trị dương ở vùng 0.75 s thường **hẹp hơn** nhiều so với classic bucket (0.3,1.0]. Vì vậy:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds{job="api"}[5m])
  )
)
```

thường cho ước lượng **gần 750 ms hơn** trên cùng bộ observations.

**Không viết ra một số p95 native cụ thể khi chưa biết schema, zero threshold và trạng thái buckets thực tế.** Các chi tiết này quyết định vị trí ranh giới và phép nội suy. Tài liệu này chỉ khẳng định ground truth 750 ms và phép tính classic 650 ms đã được xác định; native p95 phải **đo từ native samples thực** trong lab.

### Bảng kết quả nên ghi lại

| Chỉ tiêu | Giá trị tham chiếu | Classic cấu hình ở trên | Native exponential |
| --- | ---: | ---: | --- |
| Mean | 225 ms | Khoảng 225 ms khi dữ liệu đủ | Khoảng 225 ms khi dữ liệu đủ |
| p95 | 750 ms | **650 ms** theo nội suy classic | **Đo thực tế**, kỳ vọng gần 750 ms khi resolution phù hợp |
| Requests ≤ 300 ms | 90% | **90%**, có bucket đúng 0.3 | Ước lượng từ `histogram_fraction` |
| Requests ≤ 600 ms | 90% | Không có bucket 0.6; chỉ nội suy | Ước lượng từ `histogram_fraction` |
| Số series với 2 replicas | — | **12** | **2** |

Các p95/mean khi query bằng `rate(...[5m])` còn chịu hiệu ứng scrape, reset và extrapolation. Để so sánh thực địa, phải đảm bảo cùng **time range, labels, population và sample completeness**.

## 9. PromQL tương đương: p95 classic và native

### Classic: giữ `le` khi tổng hợp

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket{job="api"}[5m])
  )
)
```

Các bước:

1. `_bucket{le}[5m]` trả **range vector các Counter float** theo từng instance và từng boundary.
2. `rate(...)` xử lý reset **trên từng Counter series**.
3. `sum by(job,le)` cộng tốc độ các replicas **cùng boundary**; giữ `le` bắt buộc.
4. `histogram_quantile(0.95,...)` ước lượng p95 từ bucket đã gộp.

### Native: không có nhãn `le`

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds{job="api"}[5m])
  )
)
```

`rate(...)` trên native counter histogram trả **instant vector của histogram samples đã chuyển thành rate**. `sum by(job)` gộp chúng theo job, sau đó `histogram_quantile` tạo một **float value** trên mỗi job.

### Sai lầm cần tránh

```promql
# SAI: sum đã bỏ le, classic histogram mất bucket boundaries.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# SAI: native histogram không có _bucket{le} theo kiểu classic.
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_http_request_duration_native_seconds_bucket[5m])
  )
)
```

Trong thực tế, query sai có thể trả **rỗng hoặc NaN**, không nhất thiết là parser error. Hãy kiểm tra series hiện có và annotations, không chỉ cú pháp.

## 10. Tính p50/p90/p99: thay φ, không thay dữ liệu gốc

Với cùng histogram, bạn có thể yêu cầu nhiều quantiles:

```promql
# Classic p50
histogram_quantile(0.50,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Classic p99
histogram_quantile(0.99,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Native p50
histogram_quantile(0.50,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)

# Native p99
histogram_quantile(0.99,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Không nên lấy **trung bình p95 các replicas**:

```promql
# KHÔNG đúng cho p95 toàn fleet:
avg by (job) (
  histogram_quantile(
    0.95,
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)
```

`histogram_quantile(0.95, rate(classic_bucket[5m]))` tự nó có thể tính **p95 riêng cho từng replica** nếu mỗi replica đủ bucket `le`. Nhưng **quantile không tuyến tính**: lấy `avg` của các p95 riêng lẻ không phải p95 của phân phối gộp (nhất là khi replicas có mức traffic khác nhau). Muốn p95 toàn fleet, cần gộp **bucket counts/histograms theo job và le**, rồi mới lấy quantile.

### Không gộp Counter thô trước `rate`

Nguyên tắc đúng cho cả hai:

```text
classic: rate(từng bucket Counter) -> sum by(job,le) -> quantile
native:  rate(từng counter histogram) -> sum by(job)    -> quantile
```

Nếu cộng Counter tích lũy từ nhiều replicas trước rồi mới `rate`, reset độc lập khi rollout có thể tạo spike hoặc mất reset.

## 11. Mean latency: classic và native có thể gần như tương đương

Mean cần **tổng duration / tổng số observations**, không cần nội suy quantile.

### Classic

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_sum[5m])
)
/
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

### Native

```promql
histogram_avg(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Hoặc tách count/sum:

```promql
histogram_sum(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
/
histogram_count(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Với bộ 1.000 events giả định, mean ground truth là **0.225 s**. Nếu cả hai record cùng observations và scrape nhất quán, chúng thường cho kết quả gần nhau hơn so với p95; mean sử dụng **sum và count** nên không bị ảnh hưởng trực tiếp bởi bucket width.

**Không làm**:

```promql
# KHÔNG đúng cho mean toàn fleet khi traffic replicas khác nhau.
avg by (job) (
  rate(demo_http_request_duration_classic_seconds_sum[5m])
  /
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

Đó là trung bình không trọng số giữa các mean của replicas. Muốn mean toàn fleet, lấy **tổng sum / tổng count**.

### Trường hợp count = 0

Khi không có observations, mẫu số có thể bằng 0 hoặc không có series. Kết quả mean có thể là `NaN`/rỗng; đừng tự gán “latency = 0 ms” như thể đã đo được response.

## 12. Request rate: Counter count của hai dạng histogram

### Classic

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

### Native

```promql
sum by (job) (
  histogram_count(
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Hoặc có thể gộp histogram trước khi trích count:

```promql
histogram_count(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Hai biểu thức native thường tương đương khi các histogram samples merge được, không có warnings/series bị loại và nhóm labels nhất quán.

**Lưu ý:** `histogram_count(v)` nhận **native histogram samples** rồi xuất float count. Áp dụng nó lên `_count` classic (float sample) sẽ không tạo kết quả mong muốn; classic đã có series `_count` riêng.

## 13. SLO ≤ 300 ms: classic bucket chính xác, native cần nội suy

Một SLO có thể là “tối thiểu **95% requests ≤ 0.3 s**”. Trong dataset, tỷ lệ thực tế chỉ **90%**, nên SLO **không đạt**.

### Classic: bucket khớp chính xác ngưỡng

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_bucket{
    le="0.3"
  }[5m])
)
/
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

Vì `le="0.3"` tồn tại trong instrumentation, tỷ lệ này là số observations **≤ 300 ms** chia tổng, về mặt bucket **không phải nội suy**. Khi workload/nhãn/scapes phù hợp, kết quả gần **0.9**.

### Native: fraction từ composite histogram

```promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

`histogram_fraction(0,0.3,...)` ước lượng phần observations có duration trong khoảng **0–0.3s**. Với response duration luôn không âm, đây là cách phù hợp. Vì 0.3 **thường không trùng ranh giới native exponential bucket**, kết quả có thể **không đúng chính xác 90%**, dù resolution cao.

Nếu dữ liệu có giá trị âm hợp lệ, lower boundary nên xét `-Inf` chứ không mặc định `0`.

### Bài học từ ngưỡng nằm đúng boundary

Với **SLO cố định, cứng và có ý nghĩa pháp lý/kỹ thuật**, classic bucket đặt **đúng ngưỡng** có thể đo fraction chính xác hơn native exponential histogram nội suy. Không chọn định dạng chỉ dựa vào “native tốt hơn p95”.

## 14. SLO ≤ 600 ms: native có lợi khi đổi ngưỡng bất kỳ

Trong dataset, không request nào giữa 250 ms và 750 ms; tỷ lệ ≤ 600 ms thật là **90%**.

Classic không có bucket `le="0.6"`. Truy vấn:

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_bucket{
    le="0.6"
  }[5m])
)
```

sẽ **không có series**, bởi exporter chưa từng công bố bucket 0.6. **Không dùng `le="1.0"` rồi tuyên bố đó là ≤ 600 ms**: bucket 1.0 sẽ đếm cả 750 ms và cho **100%**, sai 10 điểm phần trăm.

Có thể dùng `histogram_fraction` trên classic buckets để **nội suy**:

```promql
histogram_fraction(
  0,
  0.6,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)
```

Với cumulative fraction 90% tại 0.3 và 100% tại 1.0, phép nội suy tuyến tính đơn giản sẽ ước lượng:

\[
0.90 + \frac{0.60-0.30}{1.00-0.30}\times 0.10
\approx 0.9429.
\]

Tức **94,29%**, khác ground truth **90%**. Đây là minh họa sai số do bucket rộng khi đánh giá ngưỡng không khớp.

Native:

```promql
histogram_fraction(
  0,
  0.6,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Native exponential có nhiều ranh giới động hơn nên thường ước lượng gần hơn cho ngưỡng tùy ý; **số cụ thể vẫn phụ thuộc resolution và bucket populations**. Nếu SLO thay đổi hàng quý hoặc cần nhiều ngưỡng tùy ý, native histogram giúp giảm nhu cầu định lại buckets ở instrumentation.

### So sánh Apdex khi có ngưỡng “hài lòng” và “chấp nhận được”

Apdex thường chia các requests thành **satisfied** (duration ≤ target `T`), **tolerated** (`T < duration ≤ 4T`) và **frustrated** (duration > `4T`). Công thức là:

\[
\mathrm{Apdex}=\frac{N_{\mathrm{satisfied}}+0.5N_{\mathrm{tolerated}}}{N_{\mathrm{total}}}.
\]

Với `T=0.3s`, ngưỡng tolerated là `1.2s`. Trong workload 1.000 requests ở mục 4, 900 requests satisfied và 100 tolerated, nên **Apdex thật = (900 + 0.5 × 100) / 1000 = 0.95**.

Native histogram ước lượng Apdex bằng hai fractions:

```promql
histogram_fraction(
  0, 0.3,
  sum by (job) (rate(demo_http_request_duration_native_seconds[5m]))
)
+
0.5 * histogram_fraction(
  0.3, 1.2,
  sum by (job) (rate(demo_http_request_duration_native_seconds[5m]))
)
```

Với classic histogram muốn **tính trực tiếp chính xác theo bucket** cho ngưỡng tolerated `1.2s`, cần bổ sung finite bucket `le="1.2"` tại instrumentation (workload hiện tại chỉ có `le=0.1,0.3,1.0,+Inf`). Sau đó:

```promql
(
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket{le="0.3"}[5m])
  )
  +
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket{le="1.2"}[5m])
  )
)
/
(
  2 * sum by (job) (
    rate(demo_http_request_duration_classic_seconds_count[5m])
  )
)
```

Do classic buckets **tích lũy**, biểu thức trên tương đương `(satisfied + 0.5×tolerated)/total`. Nó chỉ tính cho observations đã được histogram ghi lại và không tự biết failed requests có cần loại khỏi Apdex theo hợp đồng SLO hay không. Đây là ví dụ bổ sung cho sự đánh đổi: classic có lợi ở **các ranh giới đặt trước**, còn native cho phép đổi `T` dễ hơn bằng PromQL nhưng có sai số nội suy.

## 15. `histogram_quantile` và `histogram_fraction` có phải giá trị chính xác?

Không. Cả hai hàm lấy thông tin từ **bucket populations**, không giữ mỗi raw event duration riêng trong TSDB.

### Classic interpolation

- Ranh giới buckets do developer chỉ định.
- Nếu quantile nằm **giữa hai boundaries**, Prometheus giả định phân bố đều trong bucket và **nội suy tuyến tính**.
- Sai số tối đa liên quan đến độ rộng bucket chứa quantile.
- Nếu SLO fraction dùng đúng boundary `le`, có thể đếm số observations ≤ threshold mà **không nội suy**.

### Native exponential interpolation

- Bucket boundaries dựa trên **exponential schema**, resolution có thể được điều chỉnh.
- Với bucket dương/âm tiêu chuẩn, Prometheus dùng **exponential interpolation**.
- Với **zero bucket**, Prometheus dùng nội suy tuyến tính; với **NHCB**, cũng dùng nội suy tuyến tính theo custom boundaries.
- Native histogram độ phân giải tốt có thể giảm sai số **tương đối**, nhưng vẫn là ước lượng.

### Thời gian và thuật toán `rate` vẫn ảnh hưởng

`histogram_quantile(0.95,rate(...[5m]))` không sử dụng toàn bộ events từ đầu tiến trình; nó sử dụng **sự tăng của bucket populations trong 5 phút**, có xử lý reset và ngoại suy. Hai histogram cùng tải có thể tạm khác nhau khi một bên scrape lỗi, nhận mẫu muộn hoặc Counter reset không được nhận diện giống nhau.

**Không kết luận “native histogram sai” chỉ vì p95 native khác p95 classic.** Trước tiên xác định: observation inputs có giống nhau không, bucket layout là gì, có cùng khoảng và cùng replicas không, và ground truth từ raw events là bao nhiêu.

## 16. Exponential bucket schema: độ phân giải và chi phí

Native standard buckets dùng cấp số nhân, có thể mô tả khoảng cách giữa ranh giới liên tiếp bằng một **bucket factor**:

```text
factor khoảng 1.50  -> buckets thưa, ít buckets
factor khoảng 1.20  -> buckets dày hơn
factor khoảng 1.10  -> buckets dày hơn nữa
factor khoảng 1.05  -> buckets rất dày ở nhiều vùng giá trị
```

Theo đặc tả Prometheus, nhiều thư viện như Go client cho phép cấu hình `NativeHistogramBucketFactor`. Prometheus chọn schema chuẩn không vượt quá factor yêu cầu trong các giới hạn hỗ trợ. **Factor nhỏ hơn 1 nhưng không hợp lệ; factor phải > 1** để biểu diễn độ phân giải này.

| Mục tiêu | Chọn factor/resolution | Rủi ro |
| --- | --- | --- |
| Sơ bộ xem tail latency | Factor vừa phải | Quantile có sai số lớn hơn |
| SLO p99 nhạy cảm | Factor nhỏ hơn, bucket hẹp | Nhiều populated buckets hơn |
| Durations biến thiên rộng | Dynamic buckets rất tiện | Bucket populations có thể tăng theo dải |
| Bộ nhớ exporter hạn chế | Giới hạn bucket count/schema | Có thể bị giảm resolution hoặc reset histogram |

**Không lấy factor=1.01 làm mặc định production** mà chưa đo chi phí. Mỗi populated bucket có chi phí trong composite sample; nếu range quan sát rất rộng và nhiều labelsets, native histogram vẫn có thể nặng.

### Schema mergeability

Các standard exponential schemas có thể hạ resolution về schema chung (gộp buckets liền kề), giúp merge replicas khác resolution. Nhưng điều này **có thể làm mất một phần độ chi tiết**. Với NHCB custom boundaries khác nhau, gộp thường không dễ và có thể bị PromQL bỏ phần tử kèm warnings.

### Zero bucket, giá trị âm và NaN

Native histogram có zero bucket để biểu diễn vùng quanh 0 và có thể hỗ trợ observations âm. HTTP latency hợp lý không âm; nếu thấy durations âm hoặc `NaN`, kiểm tra instrumentation và tính hợp lệ dữ liệu. `NaN` có thể khiến quantile/fraction xuất annotation hoặc không còn kết quả theo những trường hợp được tài liệu hàm mô tả.

## 17. Cardinality: classic buckets nhân với nhãn, native tiết kiệm series

Giả sử một service có:

- 12 replicas,
- 8 route templates,
- 3 methods,
- 4 status groups,
- classic histogram với 10 finite buckets (cộng `+Inf`),
- instrumentation tạo đầy đủ tất cả tổ hợp nhãn.

Số **labelsets cơ sở tối đa theo tổ hợp**:

\[
L=12\times8\times3\times4=1152.
\]

Classic cần `10 + 3 = 13` float series/labelset:

\[
S_{classic}=1152\times13=14\,976.
\]

Native histogram thường cần một series/labelset:

\[
S_{native}=1152.
\]

| Kiểu | Số series mô hình |
| --- | ---: |
| Classic với 10 finite buckets | **14.976** |
| Native exponential | **1.152** |
| Native + vẫn lưu classic đồng thời | **16.128** |

**Đây là ví dụ upper bound lý thuyết**, không phải số thực tế đã đo: một số tổ hợp labels không phát sinh hoặc được pre-initialize khác nhau. Đồng thời **native sample không cùng kích thước float sample**; số series ít hơn không chứng minh WAL/remote write nhỏ hơn đúng tỷ lệ 13:1.

### Nhãn high cardinality vẫn nguy hiểm

Nếu thêm `user_id`, `order_id`, `trace_id` hoặc URL động vào labels, số labelsets cơ sở tăng cực mạnh. Native histogram giảm hệ số buckets per labelset nhưng **không chữa cardinality không giới hạn**.

Thực hành tốt: dùng route templates như `/orders/{id}`, hạn chế mã lỗi/status groups, tách logs/traces để lưu danh tính request.

## 18. Đo chi phí đúng cách: series, samples, bytes, query cost

Khi đánh giá migration, ghi lại các chỉ số trong **cùng thời gian chạy và tải**:

| Nhóm đo | Cần so sánh | Vì sao |
| --- | --- | --- |
| Series | Số active series do classic/native tạo | Cardinality và index/TSDB |
| Exposition | Response size, HTTP compression và scrape duration | CPU/bandwidth tại exporter và Prometheus |
| Ingestion | Sample rates, lỗi ingest/bucket limits | Khả năng thu thập thực |
| RAM/WAL/TSDB | Memory, bytes/series, chunks, retention | Chi phí vận hành dài hạn |
| Remote write | Bytes sent, queue backlog, receiver compatibility | Chi phí giữa các cụm |
| Query | CPU/latency, số samples processed | Hiệu quả PromQL và Grafana |
| Kết quả phân tích | P95, fractions, mean, missing data | Độ phù hợp với SLO |

PromQL:

```promql
# Khái quát active series của toàn TSDB local
prometheus_tsdb_head_series

# Scrape health theo job
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}

# Số classic bucket series đang hiện diện cho job
count(demo_http_request_duration_classic_seconds_bucket{job="api"})

# Số native histogram series (đếm cả float/histogram nếu bị mixed)
count(demo_http_request_duration_native_seconds{job="api"})
```

**Giới hạn đo:** `count(native_metric)` nói có bao nhiêu series, không nói mỗi native sample có bao nhiêu buckets hay chiếm bao nhiêu bytes. `prometheus_tsdb_head_series` là toàn TSDB chứ không chỉ job, cần đối chiếu thời điểm và workload.

Với sample query costs và query warnings, dùng giao diện/API Prometheus, thông số hỗ trợ theo phiên bản; không rút kết luận tổng chi phí chỉ từ một metric duy nhất.

## 19. Compatibility và cấu hình scrape native histogram theo phiên bản

Theo tài liệu Prometheus hiện hành, native histograms được giới thiệu dạng experimental trong **Prometheus 2.40**, và trở thành **stable từ 3.8**. Tuy nhiên ở các bản **Prometheus 3.x**, việc scrape dữ liệu native cần cấu hình **`scrape_native_histograms: true`** một cách tường minh; không nên nghĩ “đã nâng Prometheus là tự ingest native”.

Ví dụ dùng cho Prometheus 3.8/3.9+ có hỗ trợ các trường dưới đây:

```yaml
scrape_configs:
  - job_name: demo-histograms
    scrape_interval: 15s
    scrape_native_histograms: true
    static_configs:
      - targets: ["demo-api:9101"]
```

Nếu instrumentation cũng xuất **classic parts** của một histogram mà bạn muốn thu **cả hai** trong giai đoạn so sánh:

```yaml
scrape_configs:
  - job_name: demo-histograms-parallel
    scrape_interval: 15s
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["demo-api:9101"]
```

**Điều kiện:** client library thực sự phải expose **native parts và classic parts**, endpoint dùng protocol negotiation hỗ trợ, phiên bản Prometheus nhận các tùy chọn này. Cấu hình `always_scrape_classic_histograms` không tự tạo classic metrics nếu exporter chỉ xuất native.

### Các cờ không nên đoán theo trí nhớ

- Từ Prometheus **3.8**, native histograms là stable, nhưng `scrape_native_histograms` vẫn phải bật theo chính sách 3.x.
- Từ **3.9**, cờ `--enable-feature=native-histograms` không còn tác dụng bật scrape; dùng cấu hình `scrape_native_histograms`.
- Cấu hình `remote_write.send_native_histograms` cũng cần được xét nếu dữ liệu native phải đi sang backend khác. Không mặc định receiver cũ hiểu composite samples.
- Từ phiên bản tương lai, giá trị mặc định có thể đổi; kiểm tra docs/config tương ứng với bản đang chạy.

Nếu đang dùng Prometheus 2.x hoặc một fork/remote backend, phải đối chiếu **đúng phiên bản và lộ trình nâng cấp**; một ví dụ YAML mới có thể bị parser bản cũ từ chối.

### Kiểm tra cấu hình, không thay production khi chưa có kế hoạch

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Sau khi áp dụng đúng quy trình deployment/reload, xác minh Targets, sample type và queries. Bật native trên server **không** làm exporter tự phát ra native; còn cần instrumentation/client library phù hợp.

## 20. NHCB: đổi representation trước khi đổi instrumentation

Prometheus mới hỗ trợ chuyển classic histogram sang **Native Histogram with Custom Bucket boundaries (NHCB)** lúc ingest khi dùng cấu hình phù hợp:

```yaml
scrape_configs:
  - job_name: demo-classic-to-nhcb
    scrape_native_histograms: true
    convert_classic_histograms_to_nhcb: true
    static_configs:
      - targets: ["classic-exporter:9102"]
```

Ý nghĩa:

1. Exporter vẫn công bố **classic buckets** theo các `le` cũ.
2. Prometheus có thể chuyển chúng thành **một NHCB sample** khi ingest.
3. Query NHCB dùng dạng **native PromQL**, ví dụ `histogram_quantile(0.95, rate(metric_base[5m]))`.
4. **Bucket layout và sai số không tự cải thiện**; NHCB có custom boundaries cũ.

### Khi nào hợp lý?

- Chưa thể nâng cấp client library ở ứng dụng, nhưng muốn giảm số series lưu trong TSDB.
- Muốn tập dượt viết lại PromQL native trên dữ liệu giữ custom bucket boundaries.
- Có kế hoạch chuyển sang native exponential instrumentation sau khi đánh giá độ phân giải.

### Lưu ý migration

Nếu cần giữ dashboards classic cũ trong lúc chuyển đổi, xem khả năng `always_scrape_classic_histograms: true` và impact chi phí dual ingest. Khi một series đổi từ classic sang NHCB/native, **dải truy vấn băng qua thời điểm chuyển đổi** có thể thiếu samples hoặc cho cảnh báo vì các kiểu dữ liệu không thể gộp như nhau.

Chỉ bật NHCB sau khi xác minh **phiên bản có hỗ trợ** và cách cấu hình tương tác giữa `scrape_native_histograms`, `convert_classic_histograms_to_nhcb`, `always_scrape_classic_histograms`. Không đưa ba tùy chọn vào một server cũ mà chưa kiểm tra `promtool`.

## 21. Kế hoạch thí nghiệm so sánh “cùng tải” có thể lặp lại

**Mục tiêu thí nghiệm:** đo hai histogram trên **cùng các observations**, không thay đổi đường request giữa các lần chạy.

### Chuẩn bị

1. Một ứng dụng demo có HTTP endpoint hoặc mô phỏng durations.
2. Một client library hỗ trợ **classic và native histogram**.
3. Prometheus tương thích với native samples và đã bật scrape native.
4. Grafana (tùy chọn) để vẽ bốn panels: request rate, mean, p95 và SLO fraction.
5. Một tập durations xác định, ví dụ **1.000 events ở mục 4**, có thể replay ổn định.

### Instrument vào hai metric names độc lập

Pseudocode độc lập ngôn ngữ:

```text
classicHistogram = histogram(
    name="demo_http_request_duration_classic_seconds",
    buckets=[0.1, 0.3, 1.0]
)
nativeHistogram = native_histogram(
    name="demo_http_request_duration_native_seconds",
    resolution="factor approximately 1.1"
)

for each completed request:
    durationSeconds = measuredDurationInSeconds()
    classicHistogram.observe(durationSeconds)
    nativeHistogram.observe(durationSeconds)
```

Đây là **pseudocode về nguyên lý**, không phải một API có thể copy chạy trên mọi client library. Trong Go client_golang, các tùy chọn như `HistogramOpts.Buckets` và `NativeHistogramBucketFactor` có thể được dùng theo phiên bản; trong Java/Micrometer/Spring Boot, cách bật native histograms có thể khác và phải đối chiếu dependency cụ thể.

**Không đưa một request vào hai bộ đo tại hai thời điểm khác nhau** nếu muốn so sánh cùng workload: hai histogram phải nhận **đúng cùng duration**, nhãn cơ sở và số observations.

### Quy trình từng bước

1. Khởi động exporter/ứng dụng trong lab, xác minh hai metric names thực tế được scrape.
2. Replay workload với tỉ lệ durations ở mục 4, chia cho hai replicas có nhãn riêng.
3. Chờ tối thiểu vài scrape cycles; với `rate(...[5m])` cần đủ samples và cửa sổ quan sát phù hợp.
4. Ghi `up`, `scrape_samples_scraped` và count/rate để đảm bảo không thiếu dữ liệu.
5. Chạy các truy vấn tương đương ở các mục 9–14 ở **cùng evaluation timestamp**.
6. Ghi result table gồm p95, mean, fraction, series count, response size, query duration.
7. Lặp thí nghiệm với **factor native nhỏ hơn/lớn hơn** và **classic buckets nhiều hơn/ít hơn**.
8. Kiểm tra sau rolling restart (chỉ môi trường lab) để xem reset và cửa sổ `rate`.

Đừng thực hiện restart hoặc thay đổi configuration production chỉ để chạy lab; thí nghiệm nên tách khỏi nguồn đang được dùng cho alerting thực tế.

## 22. Bảng truy vấn đối chiếu dùng trực tiếp trong Prometheus UI

Thay `job="api"` và metric names theo môi trường lab.

| Mục tiêu | Classic | Native |
| --- | --- | --- |
| Request/s | `sum by(job)(rate(demo_http_request_duration_classic_seconds_count[5m]))` | `sum by(job)(histogram_count(rate(demo_http_request_duration_native_seconds[5m])))` |
| Mean | `sum by(job)(rate(..._sum[5m])) / sum by(job)(rate(..._count[5m]))` | `histogram_avg(sum by(job)(rate(native[5m])))` |
| p95 | `histogram_quantile(0.95,sum by(job,le)(rate(..._bucket[5m])))` | `histogram_quantile(0.95,sum by(job)(rate(native[5m])))` |
| Fraction ≤ 300ms | `sum by(job)(rate(..._bucket{le="0.3"}[5m])) / sum by(job)(rate(..._count[5m]))` | `histogram_fraction(0,0.3,sum by(job)(rate(native[5m])))` |
| Fraction ≤ 600ms | Không có bucket chính xác; `histogram_fraction` nội suy | `histogram_fraction(0,0.6,sum by(job)(rate(native[5m])))` |

**Lưu ý:** `..._sum`, `..._count`, `..._bucket` và `native` ở bảng là **viết tắt giải thích**, không phải tên metric literal có thể copy vào Prometheus. Dùng các ví dụ PromQL **đầy đủ** ở các phần tương ứng để chạy.

### Một bảng kết quả cần ghi cho mỗi lần thử

| Mốc kiểm chứng | Classic | Native | Ground truth / ghi chú |
| --- | --- | --- | --- |
| Tổng observations | ... | ... | 1.000 |
| Tổng durations | ... | ... | 225 giây |
| Request rate / giây | ... | ... | Phụ thuộc cách trải events trong thời gian |
| Mean latency (s) | ... | ... | 0.225 |
| p95 latency (s) | ... | ... | 0.750 |
| Fraction ≤ 0.3s | ... | ... | 0.90 |
| Fraction ≤ 0.6s | ... | ... | 0.90 |
| Series count | ... | ... | Mẫu minh họa 12 vs 2 |
| Query warnings/infos | ... | ... | Phải đọc kèm |

## 23. Alerting và recording rules khi có cả classic lẫn native

### Recording rule: classic p95

```yaml
groups:
  - name: demo-histogram-comparison
    interval: 30s
    rules:
      - record: job:demo_classic_latency_p95_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, le) (
              rate(demo_http_request_duration_classic_seconds_bucket[5m])
            )
          )

      - record: job:demo_native_latency_p95_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job) (
              rate(demo_http_request_duration_native_seconds[5m])
            )
          )
```

Hai recording rules tạo **float series của p95 ước lượng**. Đây là **gauge-like derived metrics**, không phải histogram samples hay Counter. Không đặt tên `_total` cho p95 hoặc dùng `rate(p95[5m])` để “tính lại p95”.

### Alert SLO fraction bằng native histogram

```yaml
groups:
  - name: demo-histogram-slo
    interval: 30s
    rules:
      - alert: ApiNativeLatencySloBelowTarget
        expr: |
          histogram_fraction(
            0, 0.3,
            sum by (job) (
              rate(demo_http_request_duration_native_seconds[5m])
            )
          ) < 0.95
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Phần request <=300 ms đang dưới mục tiêu 95%: {{ $labels.job }}"
```

**Giới hạn:** alert chỉ có ý nghĩa nếu lượng traffic đủ và fraction ước lượng đáng tin. Khi native series vắng mặt hoặc `rate` thiếu samples, biểu thức có thể **rỗng** nên không firing. Luôn có cảnh báo `up==0`/thiếu target/missing required histogram độc lập.

### Cảnh báo migration

Không cắt classic dashboards/alerts ngay khi native p95 lần đầu cho số liệu; nên so sánh **cùng thời điểm, cùng labels và đủ thời gian** qua nhiều tải. Xác định chênh lệch được cho phép theo SLO. Native p95 có thể đúng hơn classic rộng-bucket, nên **không đòi hai đường p95 trùng khít** mới chấp nhận migration.

## 24. Những vấn đề khi classic và native cùng tồn tại

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chỉ có classic `_bucket`, không thấy native base metric | Exporter chưa native, scrape option chưa bật hoặc content negotiation không hỗ trợ | Client config, `scrape_native_histograms`, Targets, endpoint format |
| Có native, classic `_bucket` biến mất | Native được ưu tiên khi cả hai parts hiện diện | `always_scrape_classic_histograms` và khả năng exporter dual expose |
| Query classic p95 trả rỗng | Thiếu `le`, thiếu `+Inf`, thiếu data | Kiểm tra `_bucket` và nhóm `sum by(le,...)` |
| Native `histogram_avg` trả rỗng | Đầu vào không chứa native histogram samples | Kiểm tra sample type, không đưa float `_sum` vào `histogram_avg` |
| Native p95 lệch classic | Bucket layout/resolution và nội suy khác | Đối chiếu raw events, p95 ground truth và schema |
| Native p95 đổi sau giảm resolution | Schema hạ cấp, buckets hợp nhất | Kiểm tra client/TSDB limits và warnings |
| Query sau migration có gaps | Classic/native samples thuộc các khoảng/loại khác nhau | Xem mốc migration, không gộp sai biểu thức |
| `sum(rate(native[5m]))` mất series | Histogram schema/custom buckets không tương thích hoặc mixed float/hist sample | API `warnings`/`infos` |
| Remote backend mất native | Remote write chưa gửi hoặc receiver chưa hỗ trợ | `send_native_histograms`, queue, receiver version |
| TSDB series giảm nhưng bytes không giảm mong đợi | Native samples chứa nhiều populated buckets | Đo bytes/query cost, không dựa chỉ vào series |
| Metric label cardinality vẫn tăng mạnh | Labels động ở route, tenant, user ID | Kiểm tra instrumentation và số tổ hợp nhãn |

### Đọc warnings/infos của PromQL

Prometheus query API có thể trả `status="success"` nhưng kèm `warnings` hoặc `infos` khi một số histogram samples bị bỏ do incompatibility hoặc cần sửa tính monotonicity. Dashboard có thể bỏ qua những thông tin này. Khi migration, nên kiểm tra trực tiếp Query API, Prometheus UI và server logs.

### Classic và native không thể cộng như hai bản sao của cùng sự kiện

Trong thời kỳ dual ingest, đừng viết biểu thức cộng request rate từ **classic _count** và **native histogram_count** rồi gọi đó là tổng traffic. Nếu cả hai đại diện **cùng requests**, bạn đã **double count**.

Chọn một dạng làm **nguồn chính** cho mỗi dashboard/rule; dạng kia chỉ phục vụ so sánh, migration và kiểm thử.

## 25. Một lộ trình migration có kiểm soát

### Giai đoạn A — Inventory

Xác định tất cả classic histograms, bộ nhãn, finite buckets, SLO thresholds, client versions, Prometheus/remote storage versions và queries phụ thuộc `_bucket`/`le`. Ghi số series hiện tại và chi phí scrape.

### Giai đoạn B — Compatibility

Kiểm tra exporter có thể xuất native, server nhận native, remote-write receiver hiểu native, Grafana/PromQL hỗ trợ các functions cần dùng. Bật `scrape_native_histograms` trong môi trường thử nghiệm, không trên toàn fleet cùng lúc.

### Giai đoạn C — Side-by-side

Chạy hai metric names với **cùng observations** hoặc dual exposition của một metric có `always_scrape_classic_histograms`. Đảm bảo không double count khi phân tích và không làm recording rules production sử dụng cả hai.

### Giai đoạn D — Đánh giá kết quả

Với cùng traffic windows, so mean, p95/p99, fraction ở ngưỡng SLO, tình trạng thiếu dữ liệu, schema, bucket count, memory, TSDB series, remote write bytes, query latency. Ghi cả các điểm sai khác được giải thích bằng bucket interpolation.

### Giai đoạn E — Chuyển dashboard/rules

Tạo recording rules mới dùng native queries, đối chiếu labels và đơn vị. Đổi một số dashboard/alerts trước, có rollback. Đọc warnings/infos; không bỏ classic ngay nếu còn dashboard phụ thuộc `le`.

### Giai đoạn F — Cutover và dọn dẹp

Khi native ổn định và đủ coverage, bỏ thu classic nếu không còn consumer; theo dõi chi phí sau khi đổi. Có chiến lược lịch sử trước/sau migration vì các biểu thức classic/native không nhất thiết trả liên tục qua điểm chuyển.

### Tiêu chí rollback minh họa

- Native ingest/remote write có lỗi hoặc tỷ lệ thiếu series vượt ngưỡng.
- Sample count và duration sum không nhất quán với classic trên cùng population.
- Error ratio/latency alerts bị chuyển trạng thái do thiếu dữ liệu, không phải do workload.
- Query runtime/bytes vượt giới hạn vận hành hoặc client bị overload.

Ngưỡng rollback phải là **số đo đã thống nhất cho cụm thật**, không dùng số giả từ ví dụ mà coi là chuẩn chung.

## 26. Bài tập theo bộ dữ liệu chung — có đáp án

### Bài 1 — Đếm classic series

**Đề:** Có 3 finite buckets và `+Inf`, một histogram per replica, 2 replicas. Bao nhiêu float series?

**Đáp án:** `3 + 1 + 2 = 6` series/replica; tổng `6 × 2 = 12`. Native thường là một series/replica nên tổng 2, nhưng sample native không phải một float đơn.

### Bài 2 — Tính classic cumulative bucket

**Đề:** Replica A có 250 events ở 0.10s, 200 ở 0.25s, 50 ở 0.75s. `le="0.3"` bằng bao nhiêu?

**Đáp án:** **450**, vì bucket cumulative gồm cả 250 events ≤0.1 và 200 events ≤0.3.

### Bài 3 — Tính mean

**Đề:** Với 1.000 observations có duration distribution theo mục 4, mean thật?

**Đáp án:** `(500×0.10 + 400×0.25 +100×0.75)/1000 = 0.225s` = **225ms**.

### Bài 4 — Tính p95 classic

**Đề:** Cumulative counts ở 0.3 là 900 và ở 1.0 là 1000, tổng 1000. Classic histogram p95 nội suy bao nhiêu?

**Đáp án:** `0.3 + (950-900)/(1000-900) × (1.0-0.3) = 0.65s`. Ground truth p95 là 0.75s; sai khác do bucket rộng.

### Bài 5 — Vì sao native p95 không có một số mặc định?

**Đáp án:** Phụ thuộc exponential schema, bucket factor, zero threshold, populations và nội suy trong bucket. Không thể tuyên bố giá trị chính xác chỉ từ việc “native”; phải kiểm tra sample/schema thật.

### Bài 6 — Classic có thể đo chính xác tỷ lệ ≤300ms không?

**Đáp án:** Có nếu có `le="0.3"` và _count tương ứng. Theo dataset, `900/1000=0.90`. Độ chính xác này liên quan đến bucket boundary, không chứng minh classic p95 cũng chính xác.

### Bài 7 — SLO đổi sang 600ms

**Đề:** Classic buckets chỉ `0.1,0.3,1.0,+Inf`. Có thể truy vấn `le="0.6"` để lấy tỷ lệ đúng không?

**Đáp án:** Không; series không tồn tại. `histogram_fraction(0,0.6,...)` có thể nội suy classic với sai số. Native exponential thường hỗ trợ ngưỡng tùy ý với resolution linh hoạt nhưng cũng là ước lượng.

### Bài 8 — P95 toàn cluster

**Đề:** Muốn p95 toàn cluster gồm hai replicas, nên lấy trung bình p95 của hai replicas?

**Đáp án:** Không. Phải **gộp phân phối trước, tính quantile sau**:

```promql
# Classic
histogram_quantile(0.95,
  sum by (cluster, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Native
histogram_quantile(0.95,
  sum by (cluster) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

### Bài 9 — Rate trước sum

**Đề:** Replica A reset Counter khi deploy, B không reset. Vì sao phải `rate` trước?

**Đáp án:** Chỉ khi `rate` chạy trên **từng Counter series** mới phát hiện reset độc lập. Nếu cộng Counter thô trước, reset có thể thành spike giả hoặc bị tăng trưởng replica khác che mất.

### Bài 10 — NHCB có tự tăng độ chính xác không?

**Đáp án:** Không. NHCB giữ custom boundaries vốn có của classic và dùng native representation để lưu/truy vấn; sai số nội suy vẫn theo các bucket cũ. Muốn độ phân giải linh hoạt cần instrumentation native exponential hoặc thay bucket layout.

### Bài 11 — Native chỉ có 1 series, vậy chi phí chia 6?

**Đáp án:** Không thể kết luận. Composite native sample chứa count/sum và nhiều populated buckets, chi phí không bằng một float sample. Phải đo bytes, memory, chunks, query time và remote write trên cùng workload.

### Bài 12 — Vì sao không có native metric dù Prometheus đã nâng cấp?

**Đáp án:** Exporter có thể chưa instrument native; `scrape_native_histograms` chưa bật; protocol negotiation hoặc receiver không hỗ trợ; hoặc native parts chưa phát ra. Kiểm tra version, client library, target scrape và tùy chọn ingest.

### Bài 13 — Dual ingest có gây double count không?

**Đáp án:** Chỉ **lưu song song** không phải double count trong từng series, nhưng nếu query cộng `rate(classic_count)` với `histogram_count(rate(native))` cho **cùng observations**, kết quả sẽ đếm trùng. Chỉ dùng một nguồn để tính traffic, nguồn kia để so sánh.

### Bài 14 — Giá trị ground truth của threshold 600ms

**Đề:** Cũng 1.000 observations ở 0.1, 0.25, 0.75s. Fraction ≤0.6s bằng bao nhiêu?

**Đáp án:** **0.90**, vì 500+400 events dưới threshold; 100 ở 0.75s không đạt. Classic nội suy trên bucket (0.3,1.0] có thể ước lượng khoảng 94.3%, cho thấy sai số.

## 27. Checklist trước khi chọn hoặc migration histogram

1. Hai dạng histogram có nhận **đúng cùng observations** và cùng đơn vị seconds?
2. Labels `job`, `instance`, `cluster`, `route`, `method`, `status` có được giữ nhất quán?
3. Có reference từ raw event durations/traces để so sánh mean, p95 và SLO fraction?
4. Đã hiểu classic bucket cumulative và `+Inf`, không đếm trùng?
5. Classic `histogram_quantile` có **`sum by(le,...)`** và `rate` trước aggregation?
6. Native `histogram_quantile` có `rate(native[...])` trước `sum by(...)`, không thêm `le` giả?
7. Với error ratio/throughput có dùng `_count` classic hoặc `histogram_count(rate(native))` đúng kiểu?
8. Mean đã tính `sum(rate(_sum))/sum(rate(_count))` hoặc `histogram_avg(sum(rate(native)))`?
9. Có tránh lấy trung bình p95 từng replica hoặc trung bình mean không trọng số?
10. Ngưỡng SLO của classic có **bucket đúng boundary** hay đang dùng nội suy?
11. Native resolution, bucket factor và zero threshold có phù hợp dải durations?
12. Có hiểu NHCB không tự cải thiện độ phân giải classic?
13. Đã đo **số series lẫn bytes/sample** chứ không suy chi phí từ series count?
14. Có quản lý high-cardinality labels trước khi chuyển sang native?
15. Client library, Prometheus, remote write receiver, data source và Grafana có hỗ trợ native?
16. Trên Prometheus 3.x đã xác minh `scrape_native_histograms` cần bật theo phiên bản?
17. Có cần `always_scrape_classic_histograms` để giữ dashboards cũ trong quá trình so sánh?
18. Có cân nhắc `convert_classic_histograms_to_nhcb` khi chưa nâng được exporter?
19. Khi query bị rỗng/khác thường, có đọc `warnings`/`infos` và kiểm tra mixed samples/schema?
20. Các Counter histograms có reset độc lập, đã tính `rate` trên từng replica trước khi `sum`?
21. Có so sánh query trong **cùng timestamp/time window** và đủ samples sau startup/rollout?
22. Recording rules/alerts có dùng metric names, labels và đơn vị đúng?
23. Có cảnh báo missing histogram, scrape error và replica count riêng với latency SLO?
24. Có phương án rollback, thời gian dual-run và deadline loại bỏ classic sau migration?
25. Đã xác minh không double count classic/native khi cả hai mô tả cùng traffic?

**Tổng kết:** Classic histogram là lựa chọn mạnh khi cần **bucket SLO chính xác tại ranh giới định trước** và cần tương thích rộng; native histogram cung cấp **một composite series**, bucket exponential linh hoạt, độ phân giải cao hơn cho nhiều dải giá trị và PromQL gọn hơn khi gộp replicas. Với **cùng 1.000 requests** trong bài, classic buckets rộng có thể ước lượng **p95 = 650 ms** dù ground truth **750 ms**; native có thể gần hơn nhưng phải đo theo schema thật. Sự khác biệt không phải ngẫu nhiên: đó là **tradeoff của representation, bucket layout và nội suy**. Khi vận hành, hãy lựa chọn dựa trên **SLO, độ phân giải cần thiết, chi phí quan sát, khả năng hỗ trợ của toàn bộ pipeline và kế hoạch migration có kiểm chứng**.

### Tài liệu tham khảo chính thức

- [Prometheus – Histograms and summaries: classic, native và NHCB](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms specification và scrape/migration](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Metric types: histogram float series và composite samples](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Query functions: histogram_quantile, histogram_fraction, histogram_avg/count/sum](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: histogram samples và mixed types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Configuration: scrape_native_histograms, NHCB, classic dual scrape](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Storage và TSDB](https://prometheus.io/docs/prometheus/latest/storage/)
