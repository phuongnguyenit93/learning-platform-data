# Chuyển đổi histogram hoặc thư viện ứng dụng theo lộ trình có dữ liệu đối chứng

## 1. Tình huống: thư viện mới báo p95 tốt hơn, nhưng hệ thống có thực sự nhanh hơn?

Nhóm vận hành dịch vụ `checkout` chuẩn bị nâng thư viện instrument metrics từ phiên bản cũ sang phiên bản mới. Ở bản cũ, ứng dụng phát **classic histogram** với cận bucket `0.1, 0.3, 1.0, +Inf` giây; bản mới thêm bucket `0.85` gần vùng độ trễ mục tiêu. Sau rollout, dashboard báo p95 giảm từ khoảng `959ms` xuống `818ms`. Product manager nhận định hiệu năng tăng 15%; đội SRE nghi đó chỉ là **sai số nội suy thay đổi**.

Một ca khác còn nguy hiểm hơn: SDK mới vô tình bỏ qua các request chậm khi ghi histogram. Trên dashboard, p95 của metric mới giảm mạnh, nhưng `_count` và `_sum` không còn khớp với metric cũ. Nếu cắt chuyển cảnh báo ngay, hệ thống có thể báo **SLO tốt giả**.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, phạm vi vận hành gồm scrape, discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Chủ đề này thuộc chương **Quản lý thay đổi**: đưa một thay đổi instrumentation/histogram vào production **có lộ trình, baseline, dữ liệu đối chứng, tiêu chí dừng và rollback**.

**Nguyên tắc cốt lõi:** *một metric mới chạy được và một dashboard có dữ liệu không chứng minh phép đo tương đương*. Cần xác minh **cùng đối tượng quan sát, cùng đơn vị và thời gian, đủ instance, count/sum tương thích, bucket/schema đúng, sai số có giải thích và cảnh báo không bị gián đoạn**.

### Mục tiêu học tập

Sau bài này, bạn sẽ có thể:

1. Phân loại thay đổi: thư viện client, metric names, label contract, bucket layout, classic/native histogram, OTel mapping, Prometheus/remote backend version.
2. Thiết lập **measurement contract** trước chuyển đổi và định nghĩa golden traffic fixture.
3. Phân biệt **đổi số đo do mô hình bucket** với **regression của ứng dụng** hoặc **mất observations**.
4. So count/sum/mean/latency SLO fractions giữa hai histograms cùng luồng events.
5. Tính p95 ước lượng của bucket cũ/mới và sai số với p95 thật.
6. Viết PromQL giữ đúng `le` với classic và dùng đúng sample type cho native histogram.
7. Xây **shadow/dual instrumentation, canary, wave rollout, gate và rollback** an toàn.
8. Kiểm tra metrics/alerts/recording rules/Grafana/remote write trong giai đoạn cùng tồn tại.
9. Thực hành một lab Docker Compose với 2 replicas và 2 histogram families, kèm negative test gây mất observations ở candidate.
10. Viết và đọc các assertions `promtool test rules`, runbook, checklist và 30 bài tập có đáp án.

## 2. Những loại thay đổi thường bị gọi chung là “nâng thư viện”

| Nhóm thay đổi | Ví dụ | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **SDK/client library** | Java Micrometer, Prometheus client, Go client, Python client | Metric naming, HELP/TYPE, exemplars, counters, default buckets |
| **Bucket layout** | Thêm cận 0.85s cạnh 1s | p95 nội suy khác dù request durations không đổi; cardinality tăng |
| **Classic → native** | Float `_bucket{le}` → histogram sample tại metric gốc | Sample type/query/schema/remote-write compatibility |
| **OTel Collector mapping** | Explicit-boundary histogram → classic hoặc NHCB/native | Units, temporality, resource attributes, `target_info` |
| **Labels** | `uri` → `route`, `status` → `status_class` | Series identity, aggregation, routing, dashboard selectors |
| **Units/names** | milliseconds → seconds, `http_server_*` → `http_*` | “Giảm 1000 lần” giả tạo và data gaps |
| **Scrape/protocol** | OpenMetrics, protobuf, native histogram negotiation | Payload support, errors, missing samples |
| **Rules/dashboards** | Chuyển `histogram_quantile` sang new family | Missing data, stale expressions, duplicate alerts |
| **Backend** | Prometheus version, Thanos/Mimir, Remote Write 1/2 | Type preservation, native support, partial results, tenant isolation |

Không có một checklist “chỉ cần check `up=1`” cho mọi loại. Nếu **đơn vị** đổi, phải chuẩn hóa trước khi so. Nếu **cùng events nhưng bucket khác**, p95 khác là điều có thể dự đoán; cần so **count và sum** để phát hiện mất quan sát. Nếu **cả source và SDK cùng đổi**, phải dùng traffic replay/canary hoặc tracing fixture độc lập thay vì giả định hai bản có cùng tập requests.

## 3. Năm tầng đối chứng trong một lần migration

Một “so sánh” đáng tin phải chỉ rõ **đối tượng được so**:

| Tầng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| L0 — Source | Hai metric đo cùng request events hay chỉ hai nhóm traffic tương tự? | Instrumentation flow, synthetic fixture, trace/event sampling có quyền |
| L1 — Exposure | SDK/exporter phát đúng metric name/type/unit/labels? | Raw `/metrics`, client registry, schema tests |
| L2 — Ingestion | Prometheus nhận cả hai families từ đủ replicas? | `up`, `/targets`, `scrape_samples_*`, `/series` |
| L3 — Semantics | `_count`, `_sum`, SLO bucket fractions và quantile estimate có giải thích? | PromQL compare, golden fixtures, `promtool test rules` |
| L4 — Operation | Rules/alerts/dashboards/cost/rollback hoạt động khi chuyển traffic? | Canary gates, SLO dashboards, audit, TSDB cardinality |

Nếu L0 sai, việc “p95 của version A bằng version B” **không phải parity test**: chúng có thể đang thấy 2 populations khác nhau. Nếu L1/L2 sai, L3 có thể tính trên tập dữ liệu thiếu. Nếu L3 đúng nhưng L4 chưa đạt, vẫn chưa được cắt chuyển cảnh báo production.

### Sơ đồ ra quyết định

```mermaid
flowchart LR
  C["Contract + golden fixtures"] --> P["CI preflight"]
  P --> D["Dual export / shadow ingest"]
  D --> V{"Count + sum + coverage đạt?"}
  V -->|"Không"| STOP["Chặn promotion; rollback"]
  V -->|"Có"| Q{"Quantile/error & SLO giải thích được?"}
  Q -->|"Không"| DIAG["Review bucket, units, interpolation"]
  Q -->|"Có"| CANARY["Canary + observability gates"]
  CANARY --> R{"Gates production đạt?"}
  R -->|"Có"| PROMOTE["Promote queries/alerts"]
  R -->|"Không"| STOP
  PROMOTE --> REMOVE["Retire old metrics theo kế hoạch"]
```

## 4. Measurement contract phải được khóa trước khi so

Trước khi thay bất kỳ dependency nào, ghi một **metric contract** có version:

```yaml
# Minh họa tài liệu contract, không phải prometheus.yml
metric_family:
  legacy: demo_http_request_duration_seconds
  candidate: demo_http_request_duration_v2_seconds
  type: classic_histogram
  unit: seconds
  event: one completed HTTP request (success and failure)
  population: checkout service, all replicas, non-health requests
  allowed_labels: [service, route, method, status_class]
  legacy_finite_buckets: [0.1, 0.3, 1.0]
  candidate_finite_buckets: [0.1, 0.3, 0.85, 1.0]
  slo_threshold_seconds: 0.3
  comparison_window: 5m
  evaluation_step: 30s
  rollback_owner: observability-oncall
```

### Những điều phải định nghĩa rõ

- **Observation event:** khi nào gọi `observe(duration)`? Sau khi request kết thúc? Có tính timeout/cancel? HTTP redirects/retries có tính từng attempt?
- **Duration start/end:** đo từ ingress tới response hoàn tất hay business handler? Clock monotonic hay wall clock?
- **Population:** có trừ health checks, internal routes, gRPC streams, async jobs, shadow traffic không?
- **Units:** `_seconds` theo giây, không phải milliseconds nhưng đặt tên cũ.
- **Labels:** `method,route,status_class` có cùng ý nghĩa và số lượng values được kiểm soát không?
- **Buckets:** cùng SLO boundary `le="0.3"` để đối chiếu good-ratio trực tiếp không?
- **Temporality:** classic histogram Counters cumulative; OTel delta/cumulative conversion có được xử lý nhất quán không?
- **Sink:** classic float bucket samples hay native histogram samples; nơi nào trong pipeline hỗ trợ?

Định nghĩa **observed truth** cũng cần phiên bản. Với p95, một thống kê nearest-rank trên raw fixture có thể khác linear-interpolated percentile trong Python/Numpy. Không thể gọi SDK lỗi chỉ vì hai thư viện chọn quy ước percentile khác nhau mà không ghi rõ mục tiêu.

## 5. Cửa sổ đối chứng: đừng so hai bên khác giờ/khác traffic

Để so hợp lệ, các truy vấn phải sử dụng:

1. **Cùng thời điểm đánh giá** (`query_range` start/end/step hoặc cùng instant evaluation timestamp).
2. **Cùng range** chẳng hạn `[5m]`, đủ mẫu để `rate` ổn định.
3. **Cùng source population**; các bên dual-export **một observation** vào cả legacy và candidate là lý tưởng.
4. **Cùng tập instances**; không để old có 10 replicas mà candidate chỉ có 1 canary rồi so tổng count thô.
5. **Cùng label grouping** khi normalize metric names và labels.
6. **Cùng ingestion path nếu có thể**: Query API ở cùng Prometheus/backend tránh lệch do remote delays hoặc partial responses.

### Hai mô hình so sánh khác nhau

**Dual instrumentation:** một process gọi `observe(duration)` cho cả hai metrics, nên có parity count/sum đáng kỳ vọng sau warm-up, miễn cả hai được scrape và không drop series.

**Canary A/B traffic:** bản cũ và mới nhận **những requests khác nhau**, nên raw counts/sums thường **không bằng nhau**; phải so tỷ lệ/latency distribution sau khi phân tầng theo route/status, cân nhắc traffic weighting, sample size, seasonality và causal differences. **Không đặt count_ratio=1** giữa hai nhóm A/B độc lập.

## 6. Classic histogram, native histogram và Summary: các phép toán khác nhau

**Classic histogram** xuất `_bucket{le}` cumulative Counters, `_sum` và `_count`. Mỗi cận `le` là một time series riêng trong cùng family.

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

**Native histogram** chứa histogram sample ở metric gốc (không cần float `_bucket{le}` cho từng cận); aggregation khác:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Đếm và tổng độ trễ từ native samples:

```promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

```promql
sum by (service) (
  histogram_sum(rate(http_request_duration_seconds[5m]))
)
```

**Summary** có thể xuất client-computed quantiles `{quantile="0.95"}`; không thể lấy trung bình các per-instance Summary quantiles để thu global p95. `_count`/`_sum` của Summary có thể dùng cho mean khi contract phù hợp, nhưng quantiles có error properties khác Histogram.

### Những khác biệt dễ bị bỏ sót

- Classic quantile và native custom-bucket quantile dùng **linear interpolation** trong bucket.
- Native histogram **standard exponential buckets** có **exponential interpolation** ở các bucket không phải zero bucket; không sao chép công thức classic lên mọi native sample.
- **Native Histogram with Custom Buckets (NHCB)** có thể được tạo bởi một số ingestion paths chuyển classic/OTel explicit histograms sang native representation. Cần xác minh tính năng, Prometheus release và backend hỗ trợ.
- `rate` phải áp trước aggregation đối với **Counter histograms** để xét resets của từng series/source.
- Khi native histogram sample bị backend bỏ qua/chuyển kiểu, queries có thể thành empty/missing/khác estimate; xem warnings/info annotations, ingestion metrics và supported protocols.

## 7. Golden fixture: hai replicas nhưng cùng một event stream cho old/new

Trong lab, chúng ta tạo **bộ events giả cố định**, gồm hai replicas có traffic không đều:

| Replica | Requests/chu kỳ | Events 0.08s | Events 0.80s | Tổng duration |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 95 | 5 | 11.6s |
| B | 900 | 45 | 855 | 687.6s |
| **Fleet** | **1.000** | **140** | **860** | **699.2s** |

Với định nghĩa **nearest-rank p95** cho 1.000 observations, vị trí `ceil(0.95×1000)=950` thuộc nhóm 0.80s:

\[
p95_{\text{exact}}=0.8000\,\mathrm{s}.
\]

Mean thực từ events:

\[
\overline{x}=\frac{140\cdot0.08+860\cdot0.8}{1000}=0.6992\,\mathrm{s}.
\]

SLO fraction ≤300ms (upper bound inclusive):

\[
f_{\leq0.3}=\frac{140}{1000}=0.14=14\%.
\]

**Dữ liệu đầu vào được coi là nguồn sự thật của lab**, không phải “cùng p95 trên hai histogram”. Chúng ta sẽ ghi **cả legacy và candidate trên cùng tập events**, vì vậy count/sum/good-ratio phải tương đương, mặc dù quantile estimates có thể khác.

## 8. Giải thích thay đổi p95 chỉ do bucket layout

**Legacy** finite buckets: `0.1, 0.3, 1.0` giây, cộng `+Inf`. **Candidate** có thêm `0.85`:

| Cận trên `le` | Legacy fleet count | Candidate fleet count |
| --- | ---: | ---: |
| 0.1 | 140 | 140 |
| 0.3 | 140 | 140 |
| 0.85 | *không có bucket* | 1000 |
| 1.0 | 1000 | 1000 |
| +Inf | 1000 | 1000 |

Histogram không lưu chính xác mọi observation. `histogram_quantile` classic giả định observations phân bố đều trong bucket chứa vị trí cần tìm:

\[
\hat q=L+\frac{\phi N-C_{\text{before}}}{C_{\text{after}}-C_{\text{before}}}(U-L).
\]

Legacy p95 nằm trong bucket `(0.3,1.0]`:

\[
\hat p95_{\text{old}}=0.3+\frac{950-140}{1000-140}\cdot0.7
=0.9593023256\,\mathrm{s}.
\]

Candidate p95 nằm trong bucket `(0.3,0.85]`:

\[
\hat p95_{\text{new}}=0.3+\frac{950-140}{1000-140}\cdot0.55
=0.8180232558\,\mathrm{s}.
\]

| Phép đo | Kết quả | Sai số so exact 0.80s |
| --- | ---: | ---: |
| Ground truth nearest-rank p95 | 0.8000s | 0ms |
| Legacy histogram estimate | ≈0.9593s | ≈159.3ms |
| Candidate histogram estimate | ≈0.8180s | ≈18.0ms |

**Không có thay đổi hiệu năng nào trong fixture.** Chênh lệch ~141ms giữa legacy và candidate là **thay đổi sai số ước lượng**, không phải thời gian phục vụ request đã giảm. Một rollout làm p95 thay đổi do bucket resolution cần được đánh dấu/annotate trên dashboard, điều chỉnh alert thresholds có cơ sở và bảo tồn historical trend context.

## 9. Gate quan trọng nhất: count parity và sum parity

Trong **dual instrumentation của cùng process**, hai Histogram families phải nhận **cùng sự kiện**. Với counters đã có đủ samples và cùng cửa sổ truy vấn, so:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng **gần 1**, khác biệt nhỏ có thể do scrape timing, reset, ingestion/lost series; trong một nguồn dual-export có cùng process, các changes `_count` lý tưởng bằng nhau. Đặt tolerance theo tải và kỹ thuật thu thập thực tế, không tự cho phép 20% event loss chỉ vì đang canary.

Tương tự với tổng durations theo giây:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_sum[5m])
)
```

Kỳ vọng **gần 1** nếu units và duration boundaries tương đương. Nếu sum ratio lệch 1000 lần nhưng count ratio bằng 1, nghi ngờ **milliseconds ↔ seconds**. Nếu count giảm nhưng mean giảm mạnh, nghi ngờ **missing slow requests** hoặc filters khác nhau.

### Vì sao chỉ kiểm tra p95 chưa đủ?

Hai phân phối rất khác có thể cho **p95 giống nhau**, nhất là với buckets thưa. Một SDK mới có thể ghi 50% requests nhưng vẫn cho p95 gần 0.8s, khiến một dashboard percentile đơn lẻ không phát hiện mất data. **Observation-count parity** là gate bắt buộc trước khi diễn giải quantile changes.

### Chia cho zero và no-data

PromQL chia cho zero có thể tạo `+Inf`/`NaN`; nếu denominator series absent, kết quả có thể rỗng. **Không ép missing/no-data thành ratio=1**. Điều kiện release phải kiểm tra đồng thời:

- `up` của tất cả expected source instances;
- old và new `_count` đều hiện diện, per-instance;
- request throughput đủ để phép so có ý nghĩa;
- ratio trong tolerance khi dữ liệu đủ.

Đối với môi trường ít lưu lượng, có thể đối chiếu `increase(...[30m])` hoặc synthetic probes định kỳ. Nếu SLO cần bảo đảm ở low traffic, phải đánh giá phương pháp thống kê và nguồn events độc lập chứ không chỉ một rule `rate[5m]`.

## 10. Mean parity: cách nhận biết thay đổi đơn vị hoặc bỏ sót events

Classic Histogram mean theo service:

```promql
sum by (service) (
  rate(demo_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Candidate:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

Nếu hai Histograms nhận **cùng observations** và units là giây, hai mean phải khớp trong precision của measurement. Với fixture, cả hai bằng **0.6992s**.

### Dấu hiệu lỗi qua cặp count/sum

| Count ratio new/old | Mean mới so cũ | Gợi ý đầu tiên |
| ---: | --- | --- |
| ≈1 | ≈1 | Có thể parity về count/mean; vẫn phải xem buckets/labels |
| ≈1 | ≈1000 lần | Đơn vị chuyển giây↔ms hoặc đo đoạn code khác |
| ≈0.15 | Thấp mạnh | Có thể bỏ qua request chậm hoặc scope mới hẹp |
| ≈2 | Gần cũ | Candidate `observe` bị gọi hai lần / duplicate ingest |
| ≈1 | Khác vừa phải | Duration timing khác hoặc events distribution khác |
| Không có sample | Không có sample | Metric naming/ingest/relabel sai; không thể kết luận |

**Không lấy mean parity thay bucket contract.** Hai phân phối khác nhau có thể cùng mean và count; p95, tail mass và SLO fractions có thể khác. Parity phải là tập nhiều bằng chứng độc lập.

## 11. SLO threshold fraction: mốc bất biến khi thay buckets

Legacy và candidate của fixture đều có bucket `le="0.3"`:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_seconds_bucket{
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Candidate:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_v2_seconds_bucket{
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

Kỳ vọng **0.14** ở cả hai families. Đây là **tỷ lệ requests có duration ≤300ms**, khác với “p95 = 300ms”.

### Nếu candidate không còn bucket trùng SLO

Giả sử bản SDK mới tạo boundaries 0.25 và 0.5 nhưng bỏ 0.3. Không thể trực tiếp đếm đúng ≤300ms từ classic histogram đó. `histogram_fraction` có thể cho estimate nhờ nội suy, nhưng không tương đương một bucket chính xác tại 0.3. Nếu SLO dựa vào threshold chính xác, cần giữ boundary tương ứng trong contract hoặc thiết kế phép đo khác đã được phê duyệt.

### SLO alert có bị thay khi chuyển p95 model?

Nếu SLO là `99% requests ≤300ms`, tốt hơn alert theo **bad ratio = 1 - good ratio** trong cửa sổ và sử dụng burn-rate policy (kèm minimum traffic và coverage). Không nên thay ngưỡng alert p95 một cách tùy tiện để tạo “parity” khi histogram resolution đã đổi. Các phép đo có thể phục vụ **mục tiêu khác nhau**: percentiles phục vụ latency diagnosis, threshold fractions phục vụ SLO accounting.

## 12. Kết quả giữa nhiều instance: không average p95

Trong fixture, A xử lý 100 events, B xử lý 900 events. Legacy per-instance estimated p95:

- A khoảng `0.100s`;
- B khoảng `0.963s`.

Trung bình hai số khoảng `0.532s`, **không phải** p95 toàn hệ thống. Dù weighted-average theo số requests, kết quả cũng không bằng fleet p95. Phải gộp bucket rates đúng thứ tự:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Tương tự candidate:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_v2_seconds_bucket[5m])
  )
)
```

**`rate` trước `sum`** xử lý Counter reset theo từng source. Giữ `le` để classic histogram có đầy đủ cumulative bounds. Nếu two old/new families được gộp chung trong một aggregate chỉ vì cùng `service` label, sẽ **đếm đôi cùng events**.

### Canary là một bài toán population khác

Khi chỉ 1/10 replicas xuất candidate metrics, không so `sum(rate(candidate_count))` với `sum(rate(old_count))` toàn fleet rồi kết luận candidate thiếu 90%. Phải so **trên chính canary instances** (old/new dual-export cùng source) hoặc normalize canary vs control traffic theo thiết kế đo lường và chỉ số phân tầng; giữ `instance`/deployment identity tới khi chứng minh tính tương đương.

## 13. Label contract: khác tên nhãn là khác tập dữ liệu

Ví dụ legacy thư viện HTTP phát:

```text
http_server_requests_seconds_count{
  method="GET",uri="/orders/{id}",status="200",exception="None"
} 1000
```

Thư viện mới có thể phát:

```text
http_server_request_duration_seconds_count{
  http_request_method="GET",
  http_route="/orders/{id}",
  http_response_status_code="200",
  service_name="checkout"
} 1000
```

Đây là **minh họa về khả năng thay đổi schema**, không khẳng định mọi phiên bản Micrometer/Spring Boot/OTel luôn xuất tên đúng như ví dụ. Đối với công cụ thật, **xem raw `/metrics` và release notes đúng dependency version**. Chỉ vì metric mới có Count bằng old chưa đủ nếu scope, labels hay event definition khác.

### Mapping có thể kiểm chứng

| Legacy | Candidate | Hành động |
| --- | --- | --- |
| `uri` với route template | `http_route` | Normalize tên và kiểm tra **values** giống nhau |
| `status="200"` | `http_response_status_code="200"` | Mapping explicit, tránh mất 4xx/5xx |
| `exception` string | `error_type` enum | Có thể không one-to-one; cần ký tên contract |
| `method` | `http_request_method` | Validate allowed HTTP methods |
| `instance` theo Pod | Instance mới theo sidecar endpoint | Xác định source equivalence trước so |
| Raw path chứa IDs | Route template | Đây là **schema sửa lỗi cardinality**, không chỉ rename |

### Bẫy `label_replace` khi mapping

PromQL `label_replace` có thể tạo nhãn đích mới, nhưng không tự gộp các series và không tự biết route semantics. Nếu mapping nhiều-to-một, cần xem Counter aggregation, duplicate series, labels giữ lại và nguy cơ high cardinality. Tốt hơn là chuẩn hóa **trong instrumentation/Collector** rồi test `/metrics` và TSDB trước khi dùng trick trong query production.

### Một contract chuẩn không mang PII

Nhãn `user_id,request_id,trace_id,session_id,full_url` không phù hợp cho mọi metric series; dùng route template, status class, method và service finite values. Migrations thư viện là dịp phát hiện và sửa nhãn dynamic, nhưng phải đo tác động tới cardinality và alert coverage thay vì âm thầm đổi nhãn giữa rollout.

## 14. Java/Spring Boot, Micrometer và OpenTelemetry: kiểm tra thật thay vì suy theo tên thư viện

Với Java Spring Boot/Micrometer, đường đo có thể đi từ `Timer`/`DistributionSummary` tới Prometheus exposition hoặc OTel instrumentation. Khi nâng dependency, kiểm tra:

- Histogram có đang **bật** không? Có thay đổi mặc định buckets/percentile histogram hoặc SLO buckets?
- `Timer` ghi durations theo **đơn vị nào** vào Prometheus? Metric đã có hậu tố `_seconds`?
- Tên metric/tag có đổi qua version hoặc thay đổi semantic conventions của OTel?
- Một request có `record()` đúng một lần không, kể cả exception/cancellation?
- Prometheus client registry có duplicate metric descriptors giữa SDK cũ/mới không?
- Có **hai instrumentation middleware** cùng đo một request và đếm đôi không?
- Exporter có hỗ trợ OpenMetrics/native histograms và content negotiation với Prometheus đang chạy không?
- Trên CPU/memory, dual metrics có làm label cardinality hoặc scrape payload tăng quá budget không?

### Ví dụ pseudo-code về dual instrumentation

```java
// Pseudo-code, không phải lớp Micrometer hoàn chỉnh.
void onRequestFinished(double elapsedSeconds, Route route, Status status) {
    // Hai instrument khác tên nhận CÙNG một duration đã tính.
    legacyHistogram.observe(elapsedSeconds, route.template(), status.group());
    candidateHistogram.observe(elapsedSeconds, route.template(), status.group());
}
```

**Điểm bất biến:** tính elapsed duration **một lần** từ monotonic timer, rồi record cùng giá trị vào cả hai. Nếu mỗi Histogram tự start/end timer ở hai thời điểm khác nhau, sum/mean parity bị nhiễu bởi instrumentation overhead; phải ghi nguồn chênh lệch.

### OTel temporality và attribute transformation

OTel explicit-bucket histograms có thể được chuyển thành classic/NHCB; OTel exponential histograms có thể thành native histogram tùy receiver/feature/version. Kiểm tra cumulative/delta temporality, resource attribute promotion, service identity và `target_info`. “Collector đã nhận dữ liệu” không tự chứng minh Prometheus backend đã ingest sample type mới hoặc Grafana có query phù hợp.

Tham khảo chính thức: https://prometheus.io/docs/practices/histograms/ và https://prometheus.io/docs/guides/opentelemetry/.

## 15. Classic → native histogram: kế hoạch riêng cho compatibility

Native Histogram có thể giảm số float bucket series cho một histogram family, nhưng không bảo đảm **giảm cardinality của các nhãn dynamic**, không bảo đảm sai số luôn nhỏ hơn và không phải mọi backend đều hỗ trợ ngang nhau.

### Bốn lớp phải kiểm tra

1. **Source SDK:** client library và protocol exposition thực sự phát native histogram samples? Zero bucket, schema/resolution, reset hint có đúng?
2. **Prometheus scrape/ingestion:** binary/version/feature configuration có nhận kiểu sample đó? Có đổi classic sang native custom buckets (NHCB) ở ingest?
3. **Remote storage:** protocol version, receiver capabilities, type compatibility, downsampling/conversion policy?
4. **Query/rules/Grafana:** `histogram_quantile`, `histogram_sum`, `histogram_count`, `histogram_fraction` và range queries hoạt động với histogram samples, không chỉ floats?

### Vì sao so quantile cần tolerance theo schema?

Classic/custom buckets dùng **linear interpolation**; native standard exponential buckets dùng mô hình khác ở các bucket không-zero. Vì vậy **p95 chênh một lượng hợp lý** có thể do resolution/model, chứ không phải latency regression. Để quyết định, vẫn cần event truth fixture, count/sum parity và SLO fractions với boundaries phù hợp.

### Một số query native cần biết

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

```promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

```promql
sum by (service) (
  histogram_sum(rate(http_request_duration_seconds[5m]))
)
```

```promql
histogram_fraction(
  -Inf,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

`histogram_fraction` có thể **ước lượng** nếu 0.3 không trùng boundary của native schema. Không tuyên bố phần trăm ≤300ms chính xác như một classic bucket đã instrument chính 0.3s.

## 16. Lộ trình migration có cổng kiểm soát, không thay một lần toàn fleet

Một lộ trình dùng được cho cả bucket layout và client library:

| Pha | Hành động | Cổng kiểm chứng trước khi tiếp |
| --- | --- | --- |
| P0 — Inventory | Liệt kê metrics, labels, SDK/Prometheus/backend versions, SLIs, alerts | Có owner, acceptance criteria, baseline và rollback |
| P1 — CI fixture | Dùng synthetic events, unit tests, schema/golden output | Count/sum/threshold/quantile error tests PASS |
| P2 — Staging dual | Ghi old/new cùng events, không thay source dashboard | Both exposed/ingested, parity và cost trong budget |
| P3 — Canary 1–5% | Bật candidate trên một số replicas/traffic; legacy vẫn authoritative | Source/route coverage, no errors, parity theo canary |
| P4 — Gradual rollout | Tăng canary 10→25→50→100% theo policy | Gates lặp lại mỗi wave; rollback độc lập |
| P5 — Query/alert promotion | Rules/dashboard switch sang new family có kiểm soát | New SLIs/alerts đúng, old vẫn được giữ làm fallback |
| P6 — Shadow hold | Giữ old/new cùng tồn tại trong thời gian quan sát đã định | Không có rollback trigger, costs chấp nhận được |
| P7 — Retire legacy | Dừng phát old metric và xóa dependencies đã migrate | Không còn dashboard/rule/alert/consumer cần old |

Các phần trăm và thời gian chỉ là **ví dụ kế hoạch**, không phải default Prometheus. Với một service xử lý thanh toán hoặc alerting critical, có thể cần canary dài hơn và approval từ owner SLO.

### Tách hai trục thay đổi

**Library rollout** (new binary/code) và **dashboard/query cutover** (new measurement semantics) là hai hành động khác nhau. Giữ chúng ở hai release/change ticket hoặc hai feature flags giúp rollback dễ: có thể tạm rollback queries về legacy ngay mà chưa cần rollback application binary. Ngược lại, khi library đã ngừng xuất metric cũ, query rollback có thể không hoạt động.

### Không tự động tiến pha vì chỉ có HTTP 200

Thành công của deployment controller, `up=1` hay `prometheus_config_last_reload_successful=1` là **điều kiện cần** nhưng không đủ. Đòi bằng chứng: sources đủ, metrics đúng, old/new parity, SLO/tail, alerts, cardinality, query/remote backend và timeline.

## 17. Dual instrumentation và shadowing: ghi hai lần nhưng đếm một tập requests

Trong giai đoạn chuyển đổi, legacy và candidate là **hai phép đo cùng một tập observation**, không phải “hai nửa traffic”. Dùng **hai metric names khác nhau** để tránh duplicate metadata/series:

```text
demo_http_request_duration_seconds_bucket{le="0.3",...}
demo_http_request_duration_v2_seconds_bucket{le="0.3",...}
```

### Quy tắc kỹ thuật

1. Từ **một duration đã tính**, ghi vào hai Histograms trước khi response lifecycle kết thúc.
2. Cùng **route template/method/status** và quyết định có ghi request hay không.
3. Histogram cũ vẫn phục vụ các production alerts/dashboards đến khi candidate đủ điều kiện.
4. Candidate có metric name riêng, không override hoặc ghi đè old Histogram family.
5. Không gộp `old_bucket` và `new_bucket` trong cùng `sum` rồi hiểu đó là traffic tăng đôi.
6. Không xuất labels `metric_version=GitSHA` trên tất cả business metrics trong mỗi rollout nếu không có cardinality budget.
7. Canary phải có **process identity** tách biệt để so on-source, không chỉ so global fleet values.

### Chi phí của dual export

Với classic Histogram cũ có 3 finite buckets, mỗi labelset có 3+1+2=**6 series**; candidate 4 finite buckets có **7 series**. Trong dual period, cùng labelsets sẽ có **13 series**, so với 6 của bản cũ: hơn gấp đôi series cho histogram đó. Đây là đánh đổi có thời hạn để lấy **bằng chứng đối chứng**.

Đối với một service nhiều routes/status/replicas, 7 series thêm trên mỗi labelset có thể làm tăng Head/WAL/remote-write throughput đáng kể. Phải có **dual instrumentation TTL** và ngân sách để tránh shadow metrics tồn tại vô hạn.

## 18. Thiết kế gate có số đo cụ thể

Một bản change proposal có thể định nghĩa:

| Gate | Cách đo | Ví dụ tiêu chí PASS |
| --- | --- | --- |
| G1 — Availability | `up`, expected targets, scrape failures | 100% expected canary endpoints có data |
| G2 — Count parity | `sum(rate(new_count))/sum(rate(old_count))` | 0.99–1.01 khi có đủ traffic |
| G3 — Mean parity | `mean_new - mean_old` | Absolute difference ≤25ms |
| G4 — SLO fraction parity | `good_ratio_new - good_ratio_old` tại 0.3s | Absolute difference ≤0.5 percentage point |
| G5 — Quantile error | So old/new p95 với **golden event truth** | Candidate error nằm trong bound được duyệt |
| G6 — Tail | `+Inf`, p99, highest finite bound, native schema | Không có mass ngoài range bất ngờ |
| G7 — Cost | TSDB Head series, created rate, scrape bytes, CPU/RSS | Trong dual period budget |
| G8 — Operational continuity | Alerts, recording rules, Grafana, remote backend | Không có no-data, duplicate alerts hoặc silent loss |

**Các ngưỡng 1%, 25ms, 0.5pp là minh họa.** Khi hai Histograms nhận cùng event một lần và cùng duration, regression về count/sum phải gần 0 ngay trong fixture deterministic; chỉ nên nới tolerance cho môi trường scrape bất đồng bộ theo lý do đo lường cụ thể.

### Gate fail phải dẫn đến hành động

Một change plan hữu ích ghi rõ:

```text
G1 fail  -> hold rollout; sửa discovery/scrape/ingest
G2 fail  -> hold; kiểm tra observe() mất hoặc gọi hai lần
G3 fail  -> hold; kiểm tra unit/timer boundaries/truncation
G4 fail  -> hold; kiểm tra SLO bucket và route population
G5 fail  -> review bucket/resolution/model, không tự phán performance regression
G7 fail  -> giảm candidate scope/rollback dual instrumentation
G8 fail  -> restore old query/rules, kiểm tra end-to-end
```

**Gate không phải status xanh cố định:** mỗi wave có source inventory và thời gian mới; khi rollback, phải xác nhận các query/alerts quay về active family và data không bị gián đoạn.

## 19. PromQL đối chứng được chuẩn hóa theo service

Các biểu thức dưới đây giả định classic Histograms **dual-export trên cùng requests** với labels `service` giống nhau.

### A. Raw observation throughput

```promql
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

### B. Observation-count ratio

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

### C. Mean absolute delta tính bằng giây

```promql
(
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_sum[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_count[5m])
  )
)
-
(
  sum by (service) (
    rate(demo_http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_seconds_count[5m])
  )
)
```

### D. SLO good-ratio delta

```promql
(
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_count[5m])
  )
)
-
(
  sum by (service) (
    rate(demo_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_seconds_count[5m])
  )
)
```

### E. Estimated p95 delta (không phải performance delta)

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_v2_seconds_bucket[5m])
  )
)
-
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Trong fixture dự kiến khoảng `-0.141279s`. Một delta âm **không chứng minh service nhanh hơn** khi buckets khác nhau. So golden truth 0.8s và count/sum/threshold parity để phân biệt.

### F. Khi nhãn khác nhau, phải normalize scope trước

Nếu old có `uri` và new có `http_route`, phép `sum by(service)` có thể làm lộ một số mismatch population nhưng **che mất lỗi từng route**. Trước promotion cần parity per-route/per-status sau khi map semantics; nếu không thể map one-to-one, đánh dấu migration là **breaking measurement change** và không đặt automated parity=1 trên những dimensions không tương đương.

## 20. Recording/alerting rules cho dual period

Trong production, một nhóm recording rules có thể giữ cả old/new measurements trước khi cutover:

```yaml
groups:
  - name: histogram-migration-parity
    interval: 30s
    rules:
      - record: service:migration_count_ratio:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_count[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_seconds_count[5m])
          )

      - record: service:migration_mean_delta_seconds:5m
        expr: |
          (
            sum by (service) (
              rate(demo_http_request_duration_v2_seconds_sum[5m])
            )
            /
            sum by (service) (
              rate(demo_http_request_duration_v2_seconds_count[5m])
            )
          )
          -
          (
            sum by (service) (
              rate(demo_http_request_duration_seconds_sum[5m])
            )
            /
            sum by (service) (
              rate(demo_http_request_duration_seconds_count[5m])
            )
          )

      - record: service:migration_p95_legacy_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(demo_http_request_duration_seconds_bucket[5m])
            )
          )

      - record: service:migration_p95_candidate_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(demo_http_request_duration_v2_seconds_bucket[5m])
            )
          )

      - record: service:migration_good_ratio_legacy:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_seconds_bucket{le="0.3"}[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_seconds_count[5m])
          )

      - record: service:migration_good_ratio_candidate:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_bucket{le="0.3"}[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_count[5m])
          )

      - alert: HistogramMigrationCountMismatch
        expr: abs(service:migration_count_ratio:5m - 1) > 0.01
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Histogram observation count mismatch for {{ $labels.service }}"

      - alert: HistogramMigrationMeanMismatch
        expr: abs(service:migration_mean_delta_seconds:5m) > 0.025
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Histogram mean delta exceeded tolerance for {{ $labels.service }}"
```

**Giới hạn:** các alert ví dụ cần minimum traffic floor, source coverage checks và default no-data policy trước khi dùng production. Khi cả hai `_count` rỗng, ratio expression **không tự tạo alert**; không được coi đó là PASS. Tolerance là giả định lab. Các recording rule names dùng dấu hai chấm như naming convention của derived series.

### Một cảnh báo khác cần có

Nếu rollout chỉ đi qua một số instances, nên xây **parity theo instance của canary** hoặc external inventory. Một rule `sum by(service)` có thể che mất lỗi của instance A bằng sự thừa dữ liệu ở instance B. Release gate phải xem **fleet-wide** và **per-instance**.

## 21. Dashboard và alert continuity khi đổi định nghĩa measurement

Dashboard migration nên có các panels **cùng timeframe**:

| Panel | Old | Candidate | Ý nghĩa |
| --- | --- | --- | --- |
| Observations/s | `rate(old_count)` | `rate(new_count)` | Event parity |
| Duration sum/s | `rate(old_sum)` | `rate(new_sum)` | Unit/timer parity |
| Mean | Sum / Count | Sum / Count | Không để p95 che khác biệt |
| SLO good ratio | `le=0.3` / Count | `le=0.3` / Count | Contract threshold |
| p50/p95/p99 | `histogram_quantile` old buckets | Candidate buckets/native | Xem model error |
| Source coverage | expected instances / `up` | expected candidates | Chặn partial fleet |
| Cost | TSDB series/WAL/CPU/RSS | Incremental shadow costs | Tránh dual instrumentation quá hạn |
| Alerts | Old rules active | Candidate rules shadow | Kiểm tra cả hai trước cutover |

### Đánh dấu mốc thay đổi

Khi candidate p95 estimate ≈818ms thay legacy ≈959ms nhưng events không đổi, nên thêm **deployment annotation**: “Metric quantile model changed; historical p95 not directly comparable”. Không vẽ line nối 2 series như một performance improvement nếu estimator/bucket schema đã khác.

### Cắt chuyển alert trong hai bước

1. Để **old alert authoritative**, candidate chỉ ở shadow/preview (không page on-call).
2. Khi parity/canary/threshold tests đạt, chuyển **authoritative rule** sang candidate và xác minh Alertmanager routing/dedup. Giữ khả năng quay về old rule trong rollback window.

Tránh kích hoạt cả old và new alerts cùng nhãn/routing nếu sẽ **page đôi** cho một sự kiện. Cũng không được xóa old ngay sau switch khi các dashboards/consumers/long-window rules còn phụ thuộc.

## 22. Lab thực hành: hai replicas, hai Histograms, một điểm cắt chuyển

Lab sử dụng Docker Compose với:

- **`demo-a`** tạo 100 observations mỗi 5 giây: 95 nhanh 0.08s, 5 chậm 0.80s.
- **`demo-b`** tạo 900 observations mỗi 5 giây: 45 nhanh 0.08s, 855 chậm 0.80s.
- Mỗi exporter phát **cùng observations vào hai Histogram families**: legacy (coarse) và candidate (fine).
- **Prometheus** scrape cả hai exporters, tự scrape chính nó, đánh giá recording/alerting rules.
- **`CANDIDATE_DROP_SLOW`** là một flag giả lập **lỗi instrument SDK mới**. Mặc định `false`; khi bật riêng cho B, candidate bỏ qua 855 slow observations mỗi burst. Các chỉ số old không đổi, gate phải fail trước khi promotion.

```mermaid
flowchart LR
  A["Exporter A\n100 events/burst"] --> P["Prometheus"]
  B["Exporter B\n900 events/burst"] --> P
  A --> OLD["Legacy Histogram"]
  A --> NEW["Candidate Histogram"]
  B --> OLD
  B --> NEW
  OLD --> P
  NEW --> P
  P --> RULES["Parity rules & alerts"]
  RULES --> GATE{"Count / mean / SLO parity?"}
  GATE -->|"PASS"| PROMOTE["Candidate promotion"]
  GATE -->|"FAIL"| ROLLBACK["Hold / rollback"]
```

**Sơ đồ logic** minh họa hai families; trong Compose, exporters **mỗi bên chỉ có một `/metrics` endpoint** chứa cả old và new. Các lệnh bên dưới là hướng dẫn cho người học tự chạy ở lab cô lập; **không phải kết quả đã thực thi bởi worker**.

### Dự kiến kết quả theo pha

| Trạng thái | Candidate count / old count | Mean candidate - old | Candidate p95 |
| --- | ---: | ---: | ---: |
| Parity đúng, mọi events được ghi | ≈1.000 | ≈0s | ≈0.818s |
| Candidate B cố ý bỏ 855 slow events | ≈0.145 | ≈-0.594s | ≈0.098s |
| Khôi phục candidate B | ≈1.000 | ≈0s | ≈0.818s |

Trường hợp lỗi cho thấy **candidate p95 trông “tốt lên” rất nhiều nhưng thật ra mất 85.5% observations toàn fleet**. Count parity gate sẽ chặn migration.

## 23. Tạo thư mục và xác định các tệp của lab

Máy học cần Docker Engine/Desktop, Docker Compose V2, `curl` và terminal (Windows PowerShell có thể cần điều chỉnh lệnh Bash).

```bash
mkdir -p prometheus-histogram-migration-lab/app
mkdir -p prometheus-histogram-migration-lab/config
cd prometheus-histogram-migration-lab
```

Sơ đồ:

```text
prometheus-histogram-migration-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── rules.yml
    └── migration.test.yml
```

### Image và bảo mật lab

| Image | Công dụng | Giới hạn |
| --- | --- | --- |
| `python:3.12-alpine` | Synthetic exporters dùng Python stdlib | Không có customer requests thật |
| `prom/prometheus:v3.5.0` | Prometheus server + promtool | Cố định tag; production cần pin digest |

Prometheus host port `127.0.0.1:9090` chỉ dành cho máy local; exporters không publish host ports. Không có Remote Write, Alertmanager receiver, admin API hay credentials. Không reuse TSDB volumes từ bài khác hoặc production.

### Contract cho synthetic observations

```text
METRIC_LEGACY = demo_http_request_duration_seconds
METRIC_NEW    = demo_http_request_duration_v2_seconds
COMMON_LABELS = service, replica
UNIT          = seconds
PERIOD        = 5 seconds / burst
LEGACY_BUCKETS   = 0.1, 0.3, 1.0, +Inf
CANDIDATE_BUCKETS= 0.1, 0.3, 0.85, 1.0, +Inf
EXPECTED_FLEET_COUNT_PER_BURST = 1000
EXPECTED_FLEET_SUM_PER_BURST   = 699.2 seconds
EXPECTED_GOOD_COUNT_LE_0_3     = 140
```

Synthetic exporter không nhận HTTP traffic thật để sinh events: nó mô phỏng **cumulative snapshots** theo uptime, giúp dễ tính thủ công. Real production cần bảo đảm instrumentation ghi mỗi event đúng một lần và không dựa vào đồng hồ tròn 5s.

## 24. Python exporter: dual histogram trên cùng source, có flag mô phỏng regression

Tạo `app/exporter.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

REPLICA = os.getenv("REPLICA", "a")
PROFILES = {
    "a": (95, 5),     # 100 observations / burst
    "b": (45, 855),   # 900 observations / burst
}
if REPLICA not in PROFILES:
    raise ValueError("REPLICA must be 'a' or 'b'")

FAST, SLOW = PROFILES[REPLICA]
BUG_DROP_SLOW = (
    os.getenv("CANDIDATE_DROP_SLOW", "false").lower() == "true"
)
START = monotonic()
BURST_SECONDS = 5.0
FAST_SECONDS = 0.08
SLOW_SECONDS = 0.80
SERVICE = "checkout"

# Boundaries dưới dạng strings cho nhãn le ổn định.
LEGACY_BOUNDS = ("0.1", "0.3", "1.0")
CANDIDATE_BOUNDS = ("0.1", "0.3", "0.85", "1.0")
LEGACY_NAME = "demo_http_request_duration_seconds"
CANDIDATE_NAME = "demo_http_request_duration_v2_seconds"


def histogram_lines(name, bounds, bursts, n_fast, n_slow):
    labels = f'service="{SERVICE}",replica="{REPLICA}"'
    count_per_burst = n_fast + n_slow
    sum_per_burst = n_fast * FAST_SECONDS + n_slow * SLOW_SECONDS
    lines = [
        f"# HELP {name} Synthetic request durations in seconds.",
        f"# TYPE {name} histogram",
    ]

    for bound in bounds:
        limit = float(bound)
        events_within = (
            (n_fast if FAST_SECONDS <= limit else 0)
            + (n_slow if SLOW_SECONDS <= limit else 0)
        )
        lines.append(
            f'{name}_bucket{{{labels},le="{bound}"}} '
            f"{bursts * events_within}"
        )

    lines.append(
        f'{name}_bucket{{{labels},le="+Inf"}} '
        f"{bursts * count_per_burst}"
    )
    lines.append(f"{name}_sum{{{labels}}} {bursts * sum_per_burst:.6f}")
    lines.append(f"{name}_count{{{labels}}} {bursts * count_per_burst}")
    return lines


def generate_metrics():
    bursts = max(0, int((monotonic() - START) // BURST_SECONDS))
    lines = histogram_lines(
        LEGACY_NAME, LEGACY_BOUNDS, bursts, FAST, SLOW,
    )

    candidate_slow = 0 if BUG_DROP_SLOW else SLOW
    lines.extend(
        histogram_lines(
            CANDIDATE_NAME,
            CANDIDATE_BOUNDS,
            bursts,
            FAST,
            candidate_slow,
        )
    )

    # Đây là Gauge mô tả expected workload, không phải Counter nghiệp vụ.
    labels = f'service="{SERVICE}",replica="{REPLICA}"'
    lines.extend([
        "# HELP demo_migration_expected_per_burst Expected observations.",
        "# TYPE demo_migration_expected_per_burst gauge",
        f"demo_migration_expected_per_burst{{{labels}}} {FAST + SLOW}",
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        body = generate_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

### Tại sao flag lỗi chỉ ảnh hưởng candidate?

Với `CANDIDATE_DROP_SLOW=true` trên replica B:

- Legacy B vẫn ghi `45 fast + 855 slow = 900` observations/burst.
- Candidate B chỉ ghi `45 fast`, bỏ 855 slow.
- Legacy/candidate A đều ghi đủ 100.
- Tổng candidate count trở thành 145, trong khi old count vẫn 1.000.
- Candidate total duration per burst `11.6 + 3.6 = 15.2s`, còn old là 699.2s.

Đây là **cố ý tạo instrumentation bug trong dữ liệu giả**, không làm chậm hay làm mất request thật. Qua đó các gates count, sum, mean, SLO sẽ phát hiện dù một biểu đồ p95 candidate có thể nhìn đẹp hơn.

### Không suy luận exact numbers từ vài giây đầu

Mỗi process tính bursts từ monotonic uptime riêng. Exporters A/B start lệch thời điểm và Prometheus scrape có jitter; `rate(...[5m])` có extrapolation, nên live results sẽ **tiệm cận** các con số golden khi đủ window, không nhất thiết bằng đúng mọi chữ số. `promtool` unit fixture sẽ giúp test deterministic hơn.

## 25. Cấu hình Prometheus scrape cả hai nguồn và nạp rules

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 30s
  external_labels:
    cluster: histogram-migration-lab

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-migration
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets:
          - demo-a:8000
          - demo-b:8000
```

`external_labels.cluster` hỗ trợ remote/federation identity; trong local TSDB, nó không nhất thiết là nhãn trên mọi instant raw series được query, nên các rules lab group theo `service` thay vì tự giả định `cluster` được inject vào từng sample.

### Kiểm tra target coverage

```promql
up{job="demo-migration"}
```

Kỳ vọng hai series `instance="demo-a:8000"` và `"demo-b:8000"` đều bằng 1 sau startup. Một query p95 chỉ trả một giá trị không chứng minh cả hai source còn hiện diện; phải giữ expected inventory (trong lab là đúng 2 targets).

### Những thay đổi không được âm thầm thực hiện

Không dùng `metric_relabel_configs` drop `le="+Inf"`, `_sum` hoặc `_count` từ chỉ một metric family. Không xóa `replica`/`instance` làm các source Counters va chạm. Không bật remote receiver/admin APIs cho lab.

## 26. Docker Compose có thể bật negative test bằng một biến

Tạo `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: a
      CANDIDATE_DROP_SLOW: "false"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: b
      CANDIDATE_DROP_SLOW: "false"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Những điều quan trọng

- `prometheus-data` chỉ thuộc Compose project của lab, không gắn volume production.
- `./config:/etc/prometheus:ro` chứa cả `rules.yml` và `migration.test.yml` để promtool chạy trong image, Prometheus chỉ nạp `rule_files: /etc/prometheus/rules.yml`.
- Exporters không có `ports` trên host, tránh tạo thêm endpoint HTTP công khai.
- `depends_on` không đảm bảo exporters ready trước scrape lần đầu; một số `up=0` transient có thể xuất hiện.
- Không bật `--web.enable-lifecycle` hoặc admin APIs; thay environment variables của demo-b bằng Compose recreate, không phải reload Prometheus configuration.
- Thay `CANDIDATE_DROP_SLOW` **trong lab** cần recreate container để process đọc giá trị mới.

## 27. Preflight: hoàn thiện rules file, validate và khởi động lab

Tạo `config/rules.yml` bằng **toàn bộ YAML `groups: ...` ở mục 20**, không chỉ copy một biểu thức PromQL rời rạc. File này chứa sáu recording rules và hai alerts:

```text
service:migration_count_ratio:5m
service:migration_mean_delta_seconds:5m
service:migration_p95_legacy_seconds:5m
service:migration_p95_candidate_seconds:5m
service:migration_good_ratio_legacy:5m
service:migration_good_ratio_candidate:5m
HistogramMigrationCountMismatch
HistogramMigrationMeanMismatch
```

### Validate cấu hình với cùng Prometheus image

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

Nếu một bước fail, **không** chạy lab/đẩy production và không tự sửa expected values để pass. `docker compose config` kiểm tra Compose syntax, còn `promtool` kiểm tra Prometheus config/rules; cả hai không thay runtime semantic tests.

### Start

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=70 prometheus
docker compose logs --tail=40 demo-a
docker compose logs --tail=40 demo-b
```

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

**Không nhầm readiness với parity.** Prometheus có thể ready nhưng `demo-a` hoặc `demo-b` vẫn DOWN, Histogram candidate bị drop bởi relabel hoặc recording rules chưa có output do chưa đủ samples.

### Đọc raw exposition qua một container

```bash
docker compose exec demo-a python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Xác nhận đủ legacy/candidate `_bucket`, `_sum` và `_count`, nhãn `service="checkout",replica="a"` và `le="+Inf"`. Trong production, không dump raw label values chứa PII hay secrets vào CI logs.

## 28. Thí nghiệm baseline: dựng bảng parity trước khi thay bất cứ thứ gì

Sau khi có đủ scrape samples trong cửa sổ `[5m]` và rules đã evaluate, chạy:

```promql
service:migration_count_ratio:5m
```

```promql
service:migration_mean_delta_seconds:5m
```

```promql
service:migration_p95_legacy_seconds:5m
```

```promql
service:migration_p95_candidate_seconds:5m
```

```promql
service:migration_good_ratio_legacy:5m
```

```promql
service:migration_good_ratio_candidate:5m
```

### Golden expected của lab

| Rule | Kỳ vọng sau warm-up |
| --- | ---: |
| Count ratio new/old | Gần **1** |
| Mean delta candidate−legacy | Gần **0s** |
| Legacy p95 estimate | Gần **0.959302s** |
| Candidate p95 estimate | Gần **0.818023s** |
| Legacy good ratio at ≤0.3s | Gần **0.14** |
| Candidate good ratio at ≤0.3s | Gần **0.14** |

### Kiểm tra per-instance trước khi tin aggregate

```promql
sum by (instance, service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (instance, service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Kỳ vọng ratio gần 1 cho cả `demo-a` và `demo-b`. Nếu một instance thiếu candidate metrics, query per-instance có thể **không xuất row**, không nhất thiết ra 0. Đối chiếu với expected inventory `up{job="demo-migration"}` và các series `_count` ở cả hai families.

### Test SLO boundary exact hơn test p95 parity

Trong fixture, p95 estimates **khác nhau có chủ đích**; good-ratio tại bucket cận 0.3s giữ nguyên. Điều này chứng minh **không nên đặt gate “p95 cũ phải bằng p95 mới”** cho một bucket layout migration. Gate phù hợp là: count/sum/good-ratio parity **và** candidate p95 có sai số đã định nghĩa trước theo event fixture.

## 29. Negative test: làm candidate “nhanh giả” bằng cách bỏ quan sát chậm

**Chỉ trong Compose lab.** Trong `compose.yaml`, ở service `demo-b` đổi:

```diff
  demo-b:
    environment:
      REPLICA: b
-     CANDIDATE_DROP_SLOW: "false"
+     CANDIDATE_DROP_SLOW: "true"
```

Áp dụng riêng demo-b:

```bash
docker compose up -d --force-recreate demo-b
docker compose ps
```

Việc recreate gây **Counter reset** trong cả legacy và candidate của B. Trong vài phút đầu, `rate(...[5m])` có thể trộn dữ liệu trước/sau reset; đợi đủ fresh scrapes và một cửa sổ mới để đọc steady-state.

### Kết quả expected sau warm-up

Legacy cả A+B vẫn tạo 1.000 observations/burst; candidate chỉ tạo:

\[
100 + 45 = 145\ \text{observations/burst}.
\]

Do đó:

\[
\text{count ratio}_{new/old}=145/1000=0.145.
\]

Mean candidate:

\[
\overline{x}_{new}=\frac{11.6 + 45\cdot0.08}{145}
=15.2/145\approx0.104828\mathrm{s}.
\]

Mean delta:

\[
0.104828-0.6992\approx-0.594372\,\mathrm{s}.
\]

SLO good-ratio mới:

\[
140/145 \approx 0.965517=96.55\%,
\]

trong khi legacy chỉ 14%. Candidate p95 estimate trở nên **rất thấp**, khoảng 0.098s do rank 95% rơi trong bucket thấp nhất (chỉ còn 5 request chậm ở A).

### Điều kiện phải FAIL

- `HistogramMigrationCountMismatch` phải đánh giá **true** khi ratio 0.145, sau `for: 2m` có thể firing.
- `HistogramMigrationMeanMismatch` phải đánh giá **true** khi delta ≈-0.594s.
- `service:migration_good_ratio_candidate:5m` rất khác legacy, dù p95 candidate nhìn tốt.
- Per-instance ratio của B xấp xỉ 45/900=0.05, A vẫn ≈1.
- **Không được cắt chuyển production alert SLO sang candidate** trong trạng thái này.

### Tại sao đây là negative test mạnh?

Nếu dashboard chỉ so “candidate p95 thấp hơn old p95”, nó sẽ **thưởng cho SDK bị lỗi** vì bỏ các slow observations. Count/mean/threshold parity và per-instance coverage phát hiện điều đó trước khi on-call bị báo SLO tốt giả.

## 30. Restore và rollback: giữ old authoritative cho tới khi gate xanh

Khôi phục `demo-b` về:

```yaml
environment:
  REPLICA: b
  CANDIDATE_DROP_SLOW: "false"
```

Sau đó:

```bash
docker compose up -d --force-recreate demo-b
docker compose ps
```

Khi Counter windows đã ổn định, verify:

```promql
service:migration_count_ratio:5m
```

```promql
service:migration_mean_delta_seconds:5m
```

```promql
up{job="demo-migration"}
```

Count ratio phải trở lại gần 1, mean delta gần 0, hai targets UP. Đừng gọi một alert vừa về inactive là bằng chứng đầy đủ: phải xác nhận cả **candidate series đã xuất đủ, SLO good ratio, per-instance parity và release state**.

### Quy trình rollback thực tế

1. **Hold further rollout**; ghi lại instance/version/build flags, issue và time window.
2. **Giữ old metrics/rules authoritative** nếu vẫn là nguồn tin cậy.
3. Nếu candidate SDK gây resource/functional issue, rollback canary binary/feature flag; nếu chỉ new query sai, rollback recording/alerting/dashboard trước.
4. Validate lại `promtool`, active config/alerts, source coverage và PromQL parity.
5. Xác nhận old alert routing vẫn hoạt động; tránh duplicate page/no-data.
6. Lưu golden fixtures, failed gate evidence và issue trong change record.
7. Chỉ thử lại sau khi có fix + regression tests/owner review; không tự động tăng rollout wave.

### Hai điều không phải rollback

**Không xóa TSDB/WAL** để làm biến mất series candidate; dữ liệu lịch sử vẫn hữu ích cho audit và điều tra. **Không thay old p95 threshold bằng một số tiện lợi** chỉ để che sai số/interpolation mà chưa có điều khoản SLO được phê duyệt.

## 31. `promtool test rules`: positive fixture với exact observations

Live Compose có scrape jitter nên các rules kiểm tra tolerance. Để xây gate deterministic hơn, `promtool test rules` dùng chuỗi Counters theo mốc 1 phút, không cần exporter thật.

### Hướng dẫn tạo file

Tạo `config/migration.test.yml` và tham chiếu **file `rules.yml` ở mục 20**. File test có hai groups: positive (đủ observations) và negative (candidate B mất slow events).

Trong positive group, `'0+95x10'` nghĩa 11 samples bắt đầu từ 0 và tăng 95 mỗi phút, từ 0m tới 10m. Ở `eval_time: 10m`, `rate[5m]` có đủ input samples. Các Counter sample values không có labels `job` vì `sum by(service)` trong rules không phụ thuộc `job`; trong production phải filter đúng job/tenant để tránh trộn unrelated metrics.

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: positive-dual-export-parity
    interval: 1m
    input_series:
      # Legacy A: 95 fast, 5 slow, total 100
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'

      # Legacy B: 45 fast, 855 slow, total 900
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

      # Candidate A, thêm cận 0.85, vẫn 100 events
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.85"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'

      # Candidate B, thêm cận 0.85, vẫn 900 events
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.85"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

    promql_expr_test:
      - expr: 'service:migration_count_ratio:5m'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 1

      - expr: 'round(1000 * service:migration_mean_delta_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0

      - expr: 'round(1000 * service:migration_p95_legacy_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 959

      - expr: 'round(1000 * service:migration_p95_candidate_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 818

      - expr: 'round(100 * service:migration_good_ratio_legacy:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

      - expr: 'round(100 * service:migration_good_ratio_candidate:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

    alert_rule_test:
      - eval_time: 10m
        alertname: HistogramMigrationCountMismatch
        exp_alerts: []
      - eval_time: 10m
        alertname: HistogramMigrationMeanMismatch
        exp_alerts: []
```

### Tại sao kiểm tra integer milliseconds?

`rate` và `histogram_quantile` sử dụng float arithmetic; assert đầy đủ hàng chục chữ số thập phân có thể bị ảnh hưởng bởi rounding của implementation. `round(1000*p95)` giữ điều cần kiểm tra: **959ms và 818ms**, đồng thời `round(100*good_ratio)` xác nhận **14%**. Đối với production, cần numeric tolerance theo SLO/canary policy chứ không phụ thuộc chỉ vào `round`.

## 32. `promtool` negative fixture: thiếu 855 slow observations ở B

**Nối block test group thứ hai dưới `tests:`** của file `config/migration.test.yml` (cùng indentation như `positive-dual-export-parity`). Không tạo YAML document thứ hai và không để `rule_files` bị khai báo hai lần.

```yaml
  - name: negative-candidate-drops-slow-observations
    interval: 1m
    input_series:
      # Legacy A và B vẫn đủ observations.
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

      # Candidate A đủ 100, candidate B chỉ còn 45 fast.
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="b"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="b"}'
        values: '0+3.6x10'

    promql_expr_test:
      - expr: 'round(1000 * service:migration_count_ratio:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 145

      - expr: 'round(1000 * service:migration_mean_delta_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: -594

    alert_rule_test:
      - eval_time: 10m
        alertname: HistogramMigrationCountMismatch
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Histogram observation count mismatch for checkout"

      - eval_time: 10m
        alertname: HistogramMigrationMeanMismatch
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Histogram mean delta exceeded tolerance for checkout"
```

### Giới hạn có chủ đích của negative fixture

Negative group chỉ khai báo `_count`/`_sum`, vì nó kiểm tra count/mean parity và alerts; không kỳ vọng p95 recording rules có output trong group này vì không cung cấp bucket samples. **Không lấy empty p95 làm bằng chứng một bản SDK bị lỗi**; chính test count/mean phải có positive expected values mới đủ ý nghĩa.

### Chạy test bằng promtool cùng image

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/migration.test.yml
```

Nếu PASS, chứng minh **các rules phù hợp với fixtures đã chỉ định** trong test engine; không tự chứng minh SDK/Collector/remote-write production. Nếu FAIL, điều tra actual vs expected, syntax/version mismatch, group evaluation order, labels, time windows và interpolation, **không sửa expected để che regression**.

Tham khảo: https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/

## 33. Production canary: điều kiện so sánh và coverage trước mỗi wave

Lab dual-export từ cả A/B giúp có parity toàn fleet. Trong production, migration thường bật candidate trên **một tập canary replicas**, nên **G1 coverage** phải được kiểm tra theo tập nguồn thực sự đang phát candidate.

### Mô hình canary đúng

Giả sử service có 20 replicas, chỉ 2 replicas canary dual-export. Khi đó:

- **Old** có data từ 20 replicas.
- **Candidate** có data từ 2 replicas.
- Ratio tổng candidate/old xấp xỉ traffic share của canary, **không** bằng 1.
- Nếu chỉ nhìn ratio global, rollback gate sẽ báo lỗi giả vì scope khác.

**Cách kiểm đúng:** tách instance identity của 2 canary và so old/new trên **chính hai instances đó**. Có thể khai báo một inventory metric `migration_canary_target_info{service,instance}=1` từ deployment controller đáng tin cậy, hoặc đưa danh sách instance canary vào allowlist selector được đồng bộ theo release.

Ví dụ khi có nhãn `rollout_group="canary"` trên cả legacy và candidate metrics ở canary:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_v2_seconds_count{
      rollout_group="canary"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    demo_http_request_duration_seconds_count{
      rollout_group="canary"
    }[5m]
  )
)
```

**Chỉ dùng khi `rollout_group` thực sự được gắn nhất quán vào cả hai families.** Nếu old chưa có nhãn này, selector old trả empty; không coi đó là parity. Trường hợp thay canary instances theo thời gian, phải quản lý label churn và stale series trong window.

### Gate per-instance giúp tránh lỗi được “bù trừ”

```promql
sum by (service, instance) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service, instance) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Nếu instance B candidate ghi ít và instance A candidate ghi nhiều, fleet aggregate có thể gần 1 dù **cả hai** sai. Vì vậy cần kiểm tra distribution của per-instance ratios, count of invalid/missing sources, chứ không chỉ một giá trị `sum by(service)`.

### Khi A/B thực sự nhận traffic khác nhau

Nếu phiên bản thư viện mới chỉ chạy trên canary pods **không dual-export**, bạn không có cùng-population parity guarantee. Hãy dùng **request cohorts**, route/status stratification, traffic allocation logs, confidence intervals và kiểm chứng source behavior độc lập. Trong trường hợp lưu lượng canary ít, p99 có thể không đủ observations để ước lượng đáng tin; kéo dài measurement window hoặc thử controlled load, không cộng quantiles của hai populations.

## 34. Cắt chuyển query/alert và ngừng metric cũ đúng thời điểm

Promotion nên là một change riêng có rollback dễ, không phải hành động “xóa old metrics” trong cùng commit.

### Giai đoạn A — Shadow dashboard

Giữ dashboard production cũ làm nguồn xác nhận chính thức; thêm candidate panels với tên rõ `shadow_p95_candidate`, old/new count ratio, mean delta, SLO ratio delta và expected canary instances. Giải thích rõ **p95 candidate có thể khác do bucket resolution**.

### Giai đoạn B — Shadow alerts

Candidate rules đánh giá nhưng chưa page. So kết quả Pending/Firing với old trên cùng evaluation windows; nếu candidate alert khác vì SLO threshold/bucket layout, điều tra bằng fixtures. Tránh gửi hai alert cùng một sự cố hoặc silence candidate bằng cách xóa monitoring coverage.

### Giai đoạn C — Promote authoritative source

Khi gates PASS và owner phê duyệt:

1. Chuyển recording rule canonical sang candidate expression, giữ **tên/đơn vị output rõ** và lưu change revision.
2. Chuyển alerting rules/page routing sang candidate, xác minh Alertmanager receiver/dedup và absence checks.
3. Chuyển Grafana datasources/panels, variables, Explore queries, reports và consumers.
4. Đặt mốc annotation trên dashboards: **measurement implementation changed**.
5. Giữ fallback old queries trong rollback window, đo impact của dual instrumentation.

### Giai đoạn D — Retire old producer và consumer

Chỉ khi không còn downstream dependencies, ngừng ghi old metric tại applications/SDK. Kể cả sau khi ngừng phát, các old series còn trong TSDB blocks/history tới retention; không “trả lại” chúng thành data candidate. Nếu cần historical SLO comparisons, dùng dual-run overlap period để ghi chú discontinuity và thể hiện **hai series tách biệt**, không nối liền như cùng estimator.

### Nguyên tắc đặt tên recording rule

Một derived metric `service:request_duration:p95_seconds` có thể vẫn giữ tên khi underlying estimator được thay, **nếu semantic contract được giữ rõ** và change record/dashboards ghi đổi phương pháp. Tuy nhiên khi p95 estimate lịch sử không comparable, nên cân nhắc versioned derived metric trong transition, rồi deprecate old hợp lý thay vì im lặng đổi công thức và coi dashboard lịch sử là trực tiếp so được.

## 35. Lỗi ngoài bucket layout: SDK, OpenTelemetry và backend

Khi chuyển đổi thư viện, điều tra ít nhất các lỗi sau:

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần thu |
| --- | --- | --- |
| Count ratio ≈2 | Middleware instrument hai lần, duplicate scrape targets | Raw `/metrics`, target inventory |
| Count ratio ≪1 | Candidate bỏ exception/timeout, recording scope hẹp | Source code, per-instance counts |
| Count ratio 1, mean delta ×1000 | Units ms vs seconds | Metric HELP/name, raw sum |
| P95 khác nhưng count/sum/good ratio bằng | Bucket interpolation/resolution | Boundary sets, golden truth |
| P95 khác mạnh và good ratio khác | Population/filter/bucket SLO mismatch | Raw events, route/status contract |
| One Pod missing candidate | Canary not deployed, SDK flag off, relabel drop | `/targets`, `/series`, release events |
| Both old/new absent after upgrade | Scrape/protobuf/OpenMetrics negotiation lỗi | Scrape logs, content types, `up` |
| Native samples lost in remote backend | Backend/protocol/native support mismatch | Backend ingest errors, query type |
| Candidate metrics duplicate labels | Cardinality/labelmap, naming collision | TSDB status top labels, scrape errors |
| Historical p95 step-change at promotion | Measurement changed not latency | Deployment annotation, dual-run truth |
| Series created rate surges | Dynamic labels or more buckets | `scrape_series_added`, TSDB Head |
| Alert absent but dashboard p95 exists | Rules refer old name/label, wrong group/`for` | `/api/v1/rules`, `/api/v1/alerts` |

### Native schema/remote-write corner cases

- Một native histogram có thể có schema giảm độ phân giải để phù hợp storage/backend; p95 không nhất thiết bitwise equal giữa source và long-term query.
- Mixed float/native samples trong một time series hoặc một range có thể dẫn tới warnings/omitted results tùy function/Prometheus version. Đọc API warnings/info, không coi empty vector = 0ms.
- Khi ingest classic histogram thành **native custom-bucket** ở một backend, label `le` có thể không còn dưới dạng float series. Đừng giữ nguyên rule `sum by(le)(rate(..._bucket))` rồi bảo lỗi nằm ở data.
- Với OTel delta temporality, Collector/stateful conversion/restarts có thể thay đổi interpretation của Counter-like histograms, tạo reset/overcount. Cần golden tests qua toàn pipeline.
- `histogram_fraction` ước lượng khi threshold không khớp boundaries; giữ SLO count contract với đúng schema.
- Đừng gửi cả classic và native representations của **cùng observations** tới một downstream aggregator rồi tính như hai nguồn traffic độc lập.

### Khi chỉ có candidate histogram ở một phần population

Query range có thể chứa cũ/mới labelsets hoặc metric types trong cùng deployment wave, nên một p95 hợp lệ về cú pháp có thể là trên **subset sources**. Source coverage, expected replica inventory và per-route counts phải là gating signals riêng.

## 36. Chi phí đổi Histogram: cardinality, payload, queries và TSDB

Classic Histogram với `B` finite buckets thường có **B+3 series trên một tổ hợp labels**: `B` finite bucket series, một `+Inf`, một `_sum` và một `_count`.

Trong lab:

| Family | Finite buckets | +Inf | Sum/Count | Series/labelset |
| --- | ---: | ---: | ---: | ---: |
| Legacy | 3 | 1 | 2 | **6** |
| Candidate | 4 | 1 | 2 | **7** |
| Dual total | 7 | 2 | 4 | **13** |

Với 200 replicas × 20 route templates × 5 status classes = 20.000 labelsets:

\[
\text{Legacy}=20{,}000\times6=120{,}000\ \text{series}.
\]

\[
\text{Candidate}=20{,}000\times7=140{,}000\ \text{series}.
\]

\[
\text{Dual}=260{,}000\ \text{series cho cùng family logic}.
\]

Nếu thêm label `user_id`/raw URL trên mọi bucket, số series có thể tăng theo tổng distinct IDs; đây là **instrumentation anti-pattern**, không phải vấn đề có thể chữa chỉ bằng chuyển native histogram.

### Dashboard về cost gate

Theo dõi:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
scrape_samples_scraped{job="demo-migration"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-migration"}
```

và CPU/RSS/cgroup memory, WAL/remote write throughput/query duration. `prometheus_tsdb_head_series` là **tổng series của Prometheus**, không phải riêng Histogram candidate. Để ước lượng phần tăng do migration, đối chiếu TSDB Status top metric families, on-source sample counts và rollout timeline.

### Native không miễn phí

Native histogram có thể giảm **số classic float bucket series**, nhưng mỗi histogram sample còn chứa buckets/schema, có yêu cầu serialization/remote backend/cost khác. Đo actual memory/WAL/storage/query overhead trên deployment thật; không gán universal ratio “native luôn nhẹ hơn N lần”.

### Chi phí phát sinh do dual instrumentation

Một giai đoạn dual-run kéo dài vô hạn sẽ giữ cả old/new series, tăng scrape payload và TSDB footprint. Change record cần **ngày/điều kiện hết shadow**, owner, rollback window, các dashboards còn dùng old và kế hoạch retirement. Nếu không, “migration an toàn” có thể thành rủi ro cardinality mới.

## 37. Runbook khi migration dữ liệu đo sai hoặc alerts lệch

### Chẩn đoán theo thứ tự

1. **Nhận diện change:** ai deploy, lúc nào, versions/digests của SDK, exporter, Prometheus, Collector và backend; metrics/contracts nào đổi?
2. **Khoanh vùng source:** hai Histograms có đo cùng requests không hay đang A/B canary khác traffic? Kiểm tra expected instances, service/route/status dimensions.
3. **Kiểm tra raw exporter:** HELP/TYPE, units, bucket `le`, `_count`/`_sum`, `+Inf`, labels và số times `observe` được gọi.
4. **Xác minh ingestion:** `up`, `/targets`, `/series`, scrape samples, metric relabel, native scrape protocol, Remote Write warnings.
5. **Tính parity:** count ratio/mean delta/good ratio delta trên cùng window; kiểm tra per-instance để không bị bù trừ.
6. **Đánh giá percentile:** so golden event truth, bucket bounds, interpolation/quantile definition; đừng kết luận ứng dụng cải thiện chỉ từ p95 giảm.
7. **Kiểm tra alert/rule:** `promtool check rules` và `test rules`, `/api/v1/rules`, `/api/v1/alerts`, Alertmanager routing.
8. **Kiểm tra tài nguyên:** TSDB series count, created rate, scrape payload, RSS/CPU, remote queues và backend query performance.
9. **Contain:** hold rollout và query cutover; quay về old authoritative khi candidate gates fail. Nếu SDK làm application chậm hoặc có lỗi nghiệp vụ, rollback application binary/feature flag.
10. **Verify recovery:** source availability, old SLO/alerts, parity khi sửa, dashboards/reporting, no-data và rollback windows.
11. **Audit:** ghi số liệu/timestamp/fixture/change approval/đường dẫn quy tắc bị ảnh hưởng, không dump secrets/PII.
12. **Prevent recurrence:** thêm unit tests/CI schema/label budget, canary gating và documentation về bucket changes/quantile discontinuity.

### Bảng hành động theo triệu chứng

| Bằng chứng | Hành động đầu tiên | Điều không nên làm |
| --- | --- | --- |
| `up=0` ở canary | Sửa scrape/ingest, không đánh giá parity thiếu nguồn | Ép no-data thành ratio=1 |
| `count_ratio=0.145`, p95 candidate thấp | Chặn migration; điều tra missed observations | Gọi là latency improvement |
| `count_ratio=1`, mean delta ×1000 | Kiểm tra unit conversion | Sửa alert threshold 1000 lần mà không review |
| Count/mean/good ratio bằng, p95 khác | Kiểm tra bucket interpolation với fixture | Rollback ngay vì p95 không equal |
| Candidate chỉ có trên 10% replicas | So trong canary cohort | So candidate fleet count với full old fleet |
| p99 native khác classic | Kiểm tra schema/resolution/data type | Trung bình p99 per instance |
| Alertmanager page hai lần | Kiểm tra duplicate old/new routing | Tắt tất cả monitoring |
| TSDB Head tăng sau dual export | Đo budget; giảm scope/retire khi có thể | Xóa WAL hoặc drop metrics critical |
| Remote backend thiếu native | Rollback ingest/query cutover hoặc dùng được classic path | Tuyên bố source latency bằng 0 |
| Old metric bị tắt sớm | Khôi phục old exporter/rules hoặc chuyển fallback có test | Để alert no-data im lặng |

### Evidence tối thiểu để đóng issue

Trong change record, lưu **release revision, source population, instances included, windows, count/sum/mean/threshold/quantile comparisons, expected truth, error budget, cost delta, alerts behavior, rollback outcome và owner approval**. Không cần dump raw customer IDs hoặc toàn bộ confidential config để chứng minh measurement gate PASS.

## 38. Bài tập và đáp án: đánh giá migration theo bằng chứng

Tất cả tình huống dùng synthetic fixture của bài hoặc dữ liệu giả lập được nêu rõ. Không dùng các con số này làm báo cáo production.

### Bài 1 — Gate nào cần PASS trước p95?

Hai Histograms cũ/mới trong một process cùng được ghi một lần mỗi HTTP request. Những phép đo nào cần parity trước khi so p95?

**Đáp án:** Observation `_count`, duration `_sum`, mean `rate(_sum)/rate(_count)`, good-ratio ở SLO boundary và instance coverage. P95 có thể khác do bucket resolution.

### Bài 2 — Hai nhóm A/B khác lưu lượng

Old nhận 90% traffic, candidate chỉ 10% canary. Global count ratio≈0.11; có thể kết luận candidate bỏ 89% events không?

**Đáp án:** **không**. Hai populations khác nhau. Phải dual-export cùng traffic trên canary instances hoặc normalize cohorts/traffic, rồi mới đặt parity gates.

### Bài 3 — Ground truth p95

A có 95 observations 0.08s và 5 observations 0.8s; B có 45 observations 0.08s và 855 observations 0.8s. Nearest-rank p95 fleet?

**Đáp án:** Tổng 1.000, có 140 nhanh và 860 chậm; rank `ceil(0.95×1000)=950` thuộc nhóm chậm → **0.8000s**.

### Bài 4 — Mean duration

Tính mean của 140 requests 0.08s và 860 requests 0.8s.

**Đáp án:** `(140×0.08+860×0.8)/1000=699.2/1000=0.6992s`.

### Bài 5 — Legacy p95 nội suy

Legacy cumulative counts 140 tại `le=0.3` và 1000 tại `le=1.0`. P95 estimated?

**Đáp án:** `0.3+(950-140)/(1000-140)×(1.0-0.3)≈0.959302s`. Khác true 0.8s vì bucket rộng.

### Bài 6 — Candidate p95

Candidate thêm bucket `le=0.85` có cumulative count 1000. P95 estimated?

**Đáp án:** `0.3+(950-140)/(1000-140)×(0.85-0.3)≈0.818023s`.

### Bài 7 — Sai số trước/sau

P95 truth=800ms, legacy estimate≈959.3ms, candidate≈818.0ms. Absolute errors?

**Đáp án:** Legacy≈**159.3ms**, candidate≈**18.0ms**. Candidate gần truth hơn **trong fixture này**; không suy ứng dụng thực sự nhanh hơn.

### Bài 8 — “SDK nâng cấp tăng tốc 141ms”

Một dashboard cho p95 candidate thấp hơn 141ms nhưng events không đổi. Có đủ bằng chứng về performance improvement?

**Đáp án:** **không**. Chênh lệch giải thích bằng bucket layout và interpolation; cần event truth/measurement độc lập để kết luận latency thay đổi.

### Bài 9 — Tỷ lệ đáp ứng SLO

Bucket `le="0.3"` đếm 140 trong 1000 requests. Good-ratio là bao nhiêu?

**Đáp án:** `140/1000=0.14=14%`, với upper boundary inclusive. Nếu old/new có cùng bucket boundary và events, ratio phải parity.

### Bài 10 — Mất cận SLO

SDK mới chỉ phát buckets 0.25 và 0.5, không còn 0.3. Có suy chính xác tỷ lệ requests ≤0.3s từ classic Histogram không?

**Đáp án:** **không**. Cần cận 0.3s hoặc một nguồn count/observation phù hợp; interpolation chỉ cho estimate, không phải exact threshold count.
### Bài 11 — Count parity nhưng mean lệch 1000 lần

Hai families có count ratio≈1, nhưng mean candidate lớn gấp 1000 lần. Ưu tiên kiểm tra gì?

**Đáp án:** Units milliseconds/seconds, metric name/HELP, timing start/end và sự biến đổi `_sum`; không tự nâng SLO threshold 1000 lần để che lỗi.

### Bài 12 — SDK ghi hai lần

Candidate `_count` gấp đôi legacy, mean gần bằng. Có khả năng nào?

**Đáp án:** Instrumentation middleware hoặc callbacks `observe()` được gọi hai lần, hay target/ingest duplicate. Kiểm tra request lifecycle, registry và scrape discovery, không coi là request traffic tăng đôi.

### Bài 13 — Fleet parity che lỗi trên từng Pod

Instance A candidate bỏ 10% events, B candidate ghi thêm 10%, nhưng fleet count ratio gần 1. Gate đã đủ chưa?

**Đáp án:** **chưa**. Phải kiểm tra count/sum/good-ratio theo từng source/route/status và source coverage; các lỗi trái dấu có thể bù nhau khi aggregate.

### Bài 14 — PromQL p95 classic

Viết expression p95 fleet cho legacy Histogram theo service.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

`rate` phải áp trước `sum` để xử lý Counter resets, giữ `le` cho classic histogram.

### Bài 15 — Không average percentile

Replica A p95 estimate≈0.1s và B≈0.963s, requests A:B=100:900. Average≈0.532s có phải p95 fleet?

**Đáp án:** **không**. Percentile không tuyến tính theo tập con. Cần gộp bucket rates theo `service,le` trước khi tính `histogram_quantile`.

### Bài 16 — Native histogram p95

Viết PromQL native p95 cho metric `http_request_duration_seconds` theo service.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Không dùng float `_bucket{le}` khi đầu vào là native histogram samples.

### Bài 17 — Native histogram observation rate

Hàm nào trả số observations mỗi giây từ native Counter Histogram?

**Đáp án:**

```promql
histogram_count(rate(http_request_duration_seconds[5m]))
```

Nên tính `rate` trên histogram trước `histogram_count` để dùng reset semantics của native Counter histograms.

### Bài 18 — Thay Histogram bằng Summary

Library mới chỉ phát Summary quantile `{quantile="0.95"}` theo từng instance. Có thể lấy average để có fleet p95 không?

**Đáp án:** **không**. Summary client quantiles không aggregate thành global quantile. Nếu cần fleet p95, giữ/thiết kế Histogram hợp lệ hoặc dùng nguồn raw observations được phép truy cập.

### Bài 19 — Dual instrumentation chi phí

Legacy có 3 finite bucket boundaries, candidate có 4. Tổng classic series trên một labelset khi phát cả hai families?

**Đáp án:** Legacy `3+1(+Inf)+2(sum/count)=6`, candidate `4+1+2=7`; tổng **13 series/labelset** chưa tính exporter metadata bổ sung.

### Bài 20 — Budget 20.000 labelsets

Hệ có 200 replicas × 20 routes × 5 status classes. Dual instrumentation tạo tối đa bao nhiêu classic series trên một Histogram logic?

**Đáp án:** 20.000 labelsets ×13 = **260.000 series** nếu mọi label combinations tồn tại. Đo Head/WAL/query costs và có dual-run TTL.
### Bài 21 — Canary coverage và count ratio

Old phát trên 20 replicas, candidate dual-export trên 2 replicas. Có nên alert `candidate_count/old_count <0.99` nếu cả hai sums là toàn fleet?

**Đáp án:** **không**. Ratio này so hai populations khác nhau. Chỉ so old/new trên **cùng hai canary replicas**, hoặc thiết kế randomized traffic cohorts với normalization và confidence intervals.

### Bài 22 — Bị mất observations chậm

Ở lab negative test, candidate B chỉ giữ 45 fast events, bỏ 855 slow events, A vẫn đủ. Candidate/old count ratio?

**Đáp án:** Candidate=`100+45=145`, old=`100+900=1000`, ratio `145/1000=0.145`. Gate count parity phải FAIL.

### Bài 23 — Mean candidate sau regression

Trong negative test, candidate A sum=11.6s, B sum=3.6s và candidate count=145. Mean candidate và delta so legacy?

**Đáp án:** Mean=`15.2/145≈0.104828s`; legacy mean=0.6992s; delta≈**-0.594372s**. Đây là sai số nghiêm trọng do mất observations.

### Bài 24 — SLO tốt giả

Candidate khi lỗi có 140 observations ≤300ms trên tổng 145; old có 140/1000. Candidate good-ratio bao nhiêu?

**Đáp án:** `140/145≈96.55%`, so legacy **14%**. Đây không phải performance gain mà là **mất 855 slow events**. Cần count/sum coverage gates trước khi đổi alert.

### Bài 25 — Không có data trong PromQL

Count ratio expression trả empty vector sau rollout. Có thể coi ratio=1 để gate PASS không?

**Đáp án:** **không**. Có thể thiếu input series, một family bị drop, insufficient samples hoặc target missing. Phải có no-data failure/coverage rule riêng, không ép missing thành healthy.

### Bài 26 — Native histogram backend không hỗ trợ

Source phát native histograms nhưng remote backend chỉ lưu classic floats/không hỗ trợ loại sample mới. Dashboard mới trả empty. Biện pháp?

**Đáp án:** Hold query cutover, kiểm tra version/protocol/schema/ingestion errors; rollback sang source/representation được hỗ trợ hoặc nâng backend theo canary. Không coi empty p95 là 0ms.

### Bài 27 — Nhãn `uri` đổi thành `http_route`

Legacy dùng route template trong `uri`, candidate dùng `http_route`. Có đủ nếu `sum by(service)` count ratio≈1?

**Đáp án:** **chưa**. Mapping labels/values phải được xác minh theo route/status, đặc biệt các trường hợp error/unknown và PII/raw path. Aggregate có thể che lỗi phân nhóm ở một route.

### Bài 28 — Test `promtool` golden

Positive fixture mong đợi các values `round(1000×p95_old)`, `round(1000×p95_candidate)` và `round(100×good_ratio)` là bao nhiêu?

**Đáp án:** **959, 818 và 14**. Đồng thời count ratio=1, mean delta≈0 và hai parity alerts không firing.

### Bài 29 — Khi nào được tắt old metric?

Đã chuyển Grafana dashboard sang candidate, nhưng một critical alert bên Prometheus khác vẫn dùng legacy family. Được xóa old chưa?

**Đáp án:** **không**. Phải kiểm kê toàn bộ downstream consumers, alerts, recording rules, remote backends và rollback requirements. Chỉ retire sau gate/approval và khi không còn dependency.

### Bài 30 — Viết kế hoạch migration đầy đủ

Liệt kê ít nhất 10 bước để nâng Histogram/client library cho service có SLO critical.

**Đáp án:** (1) inventory consumers/versions; (2) khóa metric measurement contract; (3) định nghĩa golden fixtures và tolerance; (4) test source SDK/exporter và PromQL/`promtool`; (5) bảo đảm native/OTel/backend compatibility nếu liên quan; (6) dual-export cùng events trên staging; (7) đo count/sum/mean/good-ratio parity; (8) giải thích p95 error bằng ground truth; (9) canary theo source và expected replica coverage; (10) đo cardinality/CPU/RSS/WAL/remote costs; (11) wave rollout với stop gates; (12) promote rules/dashboards/alerts trong change riêng; (13) giữ rollback window và old authoritative fallback; (14) retire old khi hết consumers; (15) hậu kiểm và lưu audit evidence.
## 39. Checklist production: dữ liệu đối chứng, cổng kiểm soát và rollback

### A. Khóa measurement contract và baseline

- [ ] Owner của metrics, SLO, recording/alerting rules và change window đã được chỉ định.
- [ ] Có xác nhận rõ migration là **bucket layout**, **SDK**, **units/names/labels**, **classic/native**, **OTel mapping** hay **backend**, hoặc phối hợp những thay đổi đó.
- [ ] Legacy và candidate metric families/names được ghi trong contract và version history.
- [ ] Event được `observe` định nghĩa rõ (request hoàn tất, retries, failures, timeouts, cancellations).
- [ ] Mọi duration được đo bằng **giây** sau khi normalize; không chỉ tin hậu tố `_seconds`.
- [ ] Các labels có tập values hữu hạn, không đưa raw request_id, trace_id, session_id, customer_id, full URL/query.
- [ ] Có mapping rõ giữa old/new labels (`uri`/`route`, `status`/`status_class`, `method`).
- [ ] Có golden fixture raw events với quantile definition và exact known truth.
- [ ] Đã ghi bucket boundaries cũ/mới, `+Inf`, `_sum`, `_count` và các SLO thresholds.
- [ ] Đã xác định nguồn và thời gian đối chứng, tránh so các tập requests khác nhau.
- [ ] Có baseline series cardinality, scrape sample count, TSDB Head, RSS, CPU và remote backend.
- [ ] Có release note/dependency BOM cho SDK, exporter, Collector, Prometheus và Grafana.
- [ ] Có acceptance tolerances **trước khi chạy test**, không sửa sau khi thấy kết quả.

### B. SDK/exporter/ingestion preflight

- [ ] Một HTTP request chỉ được instrument **đúng một lần trên mỗi Histogram family**.
- [ ] Dual metric old/new nhận **cùng duration và cùng decision to record** trong cùng process.
- [ ] Raw `/metrics` có đúng metric names, HELP/TYPE, units, labels và bucket schema.
- [ ] Classic bucket counts **không giảm theo `le`**, có `+Inf` và `+Inf` count khớp `_count`.
- [ ] Histogram candidates có boundaries giữ được SLO threshold accuracy hoặc có phương án tương đương.
- [ ] Labels của hai families đủ khác tên để không collision nhưng không double count một observation.
- [ ] Không có scrape metric relabel rule âm thầm drop `_count`/`_sum`/`+Inf` ở một phía.
- [ ] Version Prometheus/client SDK có hỗ trợ exposition protocol/OpenMetrics/protobuf dự kiến.
- [ ] `promtool check config` và `promtool check rules` PASS trên đúng version mục tiêu.
- [ ] `promtool test rules` PASS với positive và negative fixtures, không thay expected một cách tùy tiện.
- [ ] Không có exporter scrape failures hoặc duplicate metric-descriptor/labelset errors.
- [ ] Với OTel, histogram temporality, resource attribute mapping và `target_info` được kiểm tra.
- [ ] Với native histograms, sample types/schema, source native support và Remote Write/receiver support được test end-to-end.
- [ ] Kiểm tra API warnings/info annotations về monotonicity, incompatible native schema và mixed sample types.

### C. Data parity và SLO gate

- [ ] Old/new `_count` có rate tương thích **trên cùng instances** khi dual-export.
- [ ] Old/new `_sum` có rate và unit tương thích.
- [ ] Mean delta được tính bằng `rate(_sum)/rate(_count)`, không bằng trung bình p95.
- [ ] SLO fraction tại `le=0.3` (hoặc boundary chính thức) parity trên cùng population.
- [ ] `histogram_quantile` classic dùng `sum by(service,le)(rate(..._bucket[5m]))`.
- [ ] `histogram_quantile` native dùng histogram samples, không giả lập float buckets khi không có.
- [ ] Không average hoặc weighted average p95 của instances để suy global p95.
- [ ] Các comparisons dùng cùng start/end/step/window và đủ sample counts.
- [ ] Old/new được đối chiếu per-instance, per-route/per-status, tránh aggregate bù trừ bugs.
- [ ] **Empty vector/NaN/zero traffic** không bị chuyển thành gate PASS.
- [ ] Missing instance được xác định qua expected inventory, không chỉ `sum(up)` của targets còn thấy.
- [ ] p95/p99 differences được ghi cùng golden truth và mô hình nội suy/schema.
- [ ] Với candidate bucket đổi, không yêu cầu p95 old/new bằng nhau vô lý.
- [ ] Với threshold-based SLO, có counts/ratios trực tiếp chứ không chỉ percentile line.
- [ ] Candidate signal không đánh dấu service nhanh hơn khi count parity chưa đạt.
- [ ] Khi dual-export chỉ trên canary, so old/new trên đúng **canary population**, không toàn fleet.

### D. Canary/wave rollout và kiểm tra vận hành

- [ ] Có phê duyệt P0 Inventory → CI → Staging → Canary → Waves → Promotion → Retirement.
- [ ] Canary rollout cohort và version/digest được ghi rõ, có source identity ổn định.
- [ ] Các gates G1–G8 có threshold, owner, on-fail action và pause/rollback policy.
- [ ] Từng wave kiểm tra count/sum/mean/SLO/quantiles cùng source availability/cost.
- [ ] Deployment có rollback action cụ thể cho application binary/feature flag.
- [ ] Recording rules và dashboards có rollback action riêng, không bị trộn vào SDK rollout.
- [ ] Old SLO alerts vẫn authoritative trong shadow period; candidate alerts không page đôi.
- [ ] Alertmanager routing, silences, `for` state và no-data policies được xác minh.
- [ ] Grafana panels có annotation khi estimator/bucket model thay đổi.
- [ ] Recording rules/dashboards/drilldown kiểm tra đúng datasource/cluster/timezone.
- [ ] Remote write/storage, query cache và tenant isolation không làm dữ liệu hai phía khác scope.
- [ ] Có canary hold time đủ dài để đo tail/rare failures, không chỉ vài phút nhiều request nhanh.
- [ ] Có continuous alert về source missing và count ratio mismatch.
- [ ] Kết quả production queries được đối chiếu trực tiếp với đúng instance/backend, không nhầm load-balanced endpoint.

### E. Cardinality và performance budget

- [ ] Đã tính dual-series overhead từ finite buckets + `+Inf` + `_sum` + `_count`.
- [ ] Đã đo `prometheus_tsdb_head_series` và `head_series_created_total` trước/sau.
- [ ] Đã đo `scrape_samples_scraped`, payload size và scrape duration của exporters.
- [ ] Đã đo CPU/RSS/cgroup memory, Go heap/GC và remote write queue/WAL impact.
- [ ] Không tăng label cardinality do rollout-group/GitSHA/user IDs trên mọi samples.
- [ ] Với native histogram, đã đo actual sample bytes/chunks/query cost, không giả định native luôn rẻ.
- [ ] Dual-export TTL và retirement budget đã ghi trong change record.
- [ ] Khi cost gate fail, có thể giảm canary scope hoặc rollback candidate instrumentation.
- [ ] Không giảm TSDB retention/xóa WAL như cách “chữa” dual-series budget không được duyệt.
- [ ] Có query/recording rule performance tests với source sizes đại diện production.

### F. Lab fixture và negative tests

- [ ] `docker compose config`, `promtool check config` và `check rules` PASS.
- [ ] Exporters A và B đều ở trạng thái UP, không dùng data khi một source mất.
- [ ] A phát 95 fast +5 slow, B phát 45 fast+855 slow mỗi burst.
- [ ] Legacy và candidate phát cùng counts/sums khi `CANDIDATE_DROP_SLOW=false`.
- [ ] Count ratio≈1, mean delta≈0 và SLO good ratios≈0.14.
- [ ] P95 true 0.8s, legacy estimate≈0.9593s, candidate≈0.8180s.
- [ ] Positive `promtool` test assert rounded p95 959/818ms và good-ratio 14%.
- [ ] Positive test không firing hai parity alerts.
- [ ] Negative fixture candidate B ghi chỉ 45 fast, bỏ 855 slow.
- [ ] Negative count ratio≈0.145 và mean delta≈-0.594s.
- [ ] Negative test làm cả count và mean mismatch alerts firing theo `for`.
- [ ] Candidate p95 giảm trong negative test **không** được coi là performance gain.
- [ ] Restore flag về false, recreate demo-b rồi xác minh đủ fresh samples.
- [ ] Không dùng lab hay sample flags để gây mất request/metric production.
- [ ] Không public exporter/Prometheus port, không chứa PII/secrets hoặc sử dụng volumes production.
- [ ] Kết quả trong bài là expected synthetic outcomes, chưa phải phép chạy thực của người viết.

### G. Retirement, audit và phòng tái diễn

- [ ] Có danh sách tất cả consumers: Grafana, alerts, recording rules, reports, Remote Write và external queries.
- [ ] Candidate query/alert promotion được phê duyệt riêng với SDK rollout.
- [ ] Old metrics giữ đủ thời gian rollback; không xóa cũ trong cùng commit cắt chuyển.
- [ ] Khi retire, không nối p95 history của hai estimators như một trend latency thuần.
- [ ] Dữ liệu historical old có retention và owner rõ, không phá TSDB/WAL để “dọn” nhanh.
- [ ] Có change record với timeline, source scope, numeric parity, quantile error, cost delta, owner approval.
- [ ] Postmortem của failed migration chứa negative fixtures và action sửa code/policy.
- [ ] CI chặn label/schema/unit regression và bảo vệ threshold SLO boundaries.
- [ ] Có hạn cuối xóa dual instrumentation để không nuôi double-cost vô thời hạn.
- [ ] Không coi “đã publish bài/đã viết YAML” là xác nhận đã chạy production migration.
## 40. Tài liệu chính thức, kết thúc lab và tổng kết

### A. Tài liệu Prometheus về Histograms

- **Histograms and summaries — mô hình classic/native, aggregating percentile, accuracy vs bucket shape, NHCB và OTel:** https://prometheus.io/docs/practices/histograms/
- **Metric Types — cấu trúc Histogram classic `_bucket`/`_sum`/`_count` và native histogram samples:** https://prometheus.io/docs/concepts/metric_types/
- **Querying Functions — `histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_fraction`, `rate` và thông báo data quality:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Native Histograms specification — schema, zero bucket, reset semantics, interpolation và custom buckets:** https://prometheus.io/docs/specs/native_histograms/
- **Querying Basics — range vectors, staleness, native/float sample behavior:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Instrumentation best practices — metric semantics, count/sum, labels và aggregation:** https://prometheus.io/docs/practices/instrumentation/
- **Metric and Label Naming — units, label-value budgets và stable schema:** https://prometheus.io/docs/practices/naming/

### B. Tài liệu Prometheus về CI, rules và vận hành

- **Unit testing for rules — `promtool test rules`, input_series, exp_samples, alert expectations:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Recording rules — cấu trúc rule groups, expressions, validation và naming:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules — `for`, labels/annotations và template evaluation:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Configuration — scrape, metric relabeling, feature flags và remote write:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **HTTP API — `/api/v1/query`, `query_range`, targets, series, rules và warnings/info:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Storage/TSDB — Head, WAL, retention, blocks và lifecycle:** https://prometheus.io/docs/prometheus/latest/storage/
- **Remote Write tuning — queues, buffers và ingestion cost:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Security Model — bảo vệ HTTP/Query APIs và data surfaces:** https://prometheus.io/docs/operating/security/

### C. Tài liệu SDK, OTel và Grafana

- **Prometheus as OpenTelemetry backend — resource attribute promotion, translation, `target_info` và histogram mapping:** https://prometheus.io/docs/guides/opentelemetry/
- **OpenTelemetry Collector configuration — pipelines/processors/exporters:** https://opentelemetry.io/docs/collector/configuration/
- **OpenTelemetry Metrics — metric instruments, temporality và aggregation:** https://opentelemetry.io/docs/specs/otel/metrics/
- **Micrometer — reference documentation:** https://docs.micrometer.io/micrometer/reference/
- **Spring Boot — observability guidance (theo version ứng dụng):** https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Grafana Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Alerting:** https://grafana.com/docs/grafana/latest/alerting/

### D. Cảnh báo về phiên bản và phạm vi khẳng định

Các đường dẫn `latest` thay đổi theo release; **không** mặc định một tính năng có trong tất cả bản SDK, Prometheus, OTel Collector hoặc remote backend đang chạy. Trước production:

1. Lấy `prometheus_build_info`, `/api/v1/status/buildinfo`, SDK/Collector/remote backend versions và deployment image digests thực tế.
2. Kiểm tra client library có thể xuất classic, native, NHCB hoặc Summary và protocol được negotiate tại scrape.
3. Dùng `promtool` cùng version server mục tiêu; không chỉ check YAML bằng tool mới nhất trên laptop.
4. Xác minh `histogram_quantile` với **loại sample đúng** và kiểm tra các warnings/info annotations.
5. Xác minh convert temporality/units và resource label promotion khi qua OTel; không chỉ thấy HTTP receiver 200.
6. Đặt quantile error budget bằng **milliseconds/seconds**, không tự nói “p95 được chính xác 95%”.
7. Không dùng average của per-instance quantiles hoặc một candidate p95 rất thấp làm bằng chứng hiệu năng khi `_count` chưa parity.
8. Đừng trộn classic và native samples hoặc cùng observation được xuất hai representations vào một tổng đếm mà không kiểm tra semantics.
9. Những snippet, số đo và flags của lab là **hướng dẫn dự kiến**, không có nghĩa đã chạy trên máy người học hoặc được thử end-to-end trong production.

### E. Dừng lab và quản lý dữ liệu

Trong thư mục `prometheus-histogram-migration-lab`:

```bash
docker compose down
```

Lệnh dừng containers/network nhưng mặc định **giữ volume** `prometheus-data`. Nếu muốn thử lại từ trạng thái sạch, dùng Compose project mới hoặc chỉ dọn đúng named volume **của lab đã xác minh ownership**. Không xóa TSDB/WAL của Prometheus production hoặc shared environments để “quay về legacy”. Nếu vừa bật `CANDIDATE_DROP_SLOW=true`, hãy khôi phục về `false` trong Compose trước lần thực hành tiếp theo.

### F. Mười điều cần nhớ

1. **Migration phải có metric contract:** event population, units, labels, thresholds, buckets, source instances và owners.
2. **Dual-export phải đo cùng events** nếu muốn đòi count/sum parity. Canary A/B traffic khác nhau cần phương pháp so khác.
3. **Quan sát đủ quan trọng hơn p95 đẹp:** candidate mất slow observations có thể làm p95 giảm mạnh nhưng sai.
4. **Old/new p95 khác không tự là regression** khi bucket resolution/interpolation/schema khác; đối chiếu golden ground truth.
5. **SLO threshold boundary** giúp đo good/bad ratio trực tiếp và có thể ổn định hơn quantile estimate.
6. **`rate` trước `sum` và giữ `le`** với classic histogram; native histogram có sample type và các hàm riêng.
7. **Per-instance parity + expected source coverage** ngăn lỗi bị aggregate che mất.
8. **Dual instrumentation tăng series/payload** và cần chi phí được duyệt, stop gate và ngày retirement.
9. **Dashboard/alert promotion phải tách khỏi library rollout**, có shadow, no-data checks, versioned audit và rollback.
10. **Chỉ ngừng legacy sau khi consumers hết phụ thuộc**; historical metrics/quantile estimator khác phải được ghi chú.

### G. Kết quả golden fixture cần lưu trong change record

| Phép kiểm | Parity đúng | Candidate regression |
| --- | ---: | ---: |
| Count events/burst (legacy) | 1000 | 1000 |
| Count events/burst (candidate) | 1000 | 145 |
| Candidate/legacy count ratio | **1.000** | **0.145** |
| Legacy mean | 0.6992s | 0.6992s |
| Candidate mean | 0.6992s | ≈0.104828s |
| Mean delta | ≈0s | ≈-0.594372s |
| Legacy good ratio ≤0.3s | 14% | 14% |
| Candidate good ratio ≤0.3s | 14% | ≈96.55% |
| Exact p95 của event fixture | 0.8000s | **Không cùng population** |
| Legacy histogram p95 estimate | ≈0.9593s | ≈0.9593s |
| Candidate histogram p95 estimate | ≈0.8180s | ≈0.0984s |
| Cổng cho phép promotion | **Có thể PASS** sau đủ điều kiện khác | **FAIL — hold/rollback** |

**Kết luận:** **Chuyển đổi histogram hoặc thư viện ứng dụng theo lộ trình có dữ liệu đối chứng** là bài toán **quản trị tính đúng đắn của phép đo** trước khi là bài toán rollout dependency. Một lộ trình đáng tin cậy khóa contract và golden events từ đầu, dual-export trên cùng observations, kiểm tra **count/sum/mean/SLO fractions/source coverage**, đánh giá **p95/p99 với sai số bucket/native interpolation**, rồi canary theo từng nguồn và mở rộng qua các gates có rollback. Các dashboards, recording/alerting rules và consumers chỉ được chuyển khi candidate đã vượt kiểm thử ý nghĩa, chi phí cardinality nằm trong ngân sách và fallback hoạt động. Nếu một SDK mới cho p95 giảm xuống 98ms bằng cách bỏ 855 request chậm, **đó là regression instrumentation**, không phải thành công sản phẩm. Đo đúng, có bằng chứng và có đường quay lại là tiêu chuẩn cuối cùng của một thay đổi Prometheus an toàn.
