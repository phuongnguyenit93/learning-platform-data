# Nhóm chỉ số theo lưu lượng, lỗi và độ trễ

Một dashboard ứng dụng thường có rất nhiều panel: CPU, memory, request count, status code, database calls, queue length, logs và traces. Khi sự cố xảy ra, người trực cần một điểm bắt đầu rõ ràng: **ứng dụng đang nhận bao nhiêu traffic, bao nhiêu request thất bại, và người dùng phải chờ bao lâu?**

Bài này hướng dẫn nhóm chỉ số ứng dụng theo phương pháp **RED**: **Rate (lưu lượng), Errors (lỗi), Duration (độ trễ)**. Ba nhóm tạo thành một bức tranh thống nhất về trải nghiệm của request. Các chỉ số saturation như queue depth, connection pool, CPU và memory bổ sung ngữ cảnh để giải thích vì sao RED thay đổi.

Bài thuộc chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

> **Nguyên tắc thiết kế:** Đặt lưu lượng, lỗi và độ trễ cạnh nhau, dùng cùng service/environment/time range và cùng phạm vi request. Mỗi con số phải có tên, đơn vị, bộ lọc và định nghĩa rõ. Khi RED thay đổi, dashboard cần giúp người trực đi tiếp tới route, log line, trace và dependency liên quan.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích RED và mối quan hệ giữa lưu lượng, lỗi, độ trễ trong dashboard ứng dụng.
2. Phân biệt request rate, request count, error count, error rate và error percentage.
3. Chọn đúng loại metric: Counter, Gauge, Histogram và Summary.
4. Thiết kế metric contract với service, environment, route, method và status class.
5. Viết PromQL dùng `rate()`, `increase()`, `sum by()`, `histogram_quantile()` để nhóm dữ liệu.
6. Tính tỷ lệ lỗi với numerator và denominator cùng phạm vi.
7. Đọc p50/p90/p95/p99 và hiểu giới hạn của histogram/quantile.
8. Phân biệt classic histogram với native histogram.
9. Thiết kế dashboard theo các hàng Overview, Traffic, Errors, Latency và Saturation context.
10. Chọn visualization, unit, legend, thresholds và time range phù hợp.
11. Dùng dashboard variables để tái sử dụng dashboard cho nhiều service/environment.
12. Dùng transformations khi cần trình bày dữ liệu, nhưng giữ phép tổng hợp chính ở PromQL.
13. Liên kết RED panels tới Loki logs, Tempo traces và Explore.
14. Thiết kế alert theo triệu chứng người dùng và SLO thay vì chỉ cảnh báo tài nguyên.
15. Nhận diện missing series, zero traffic, query errors, sampling và cardinality.
16. Kiểm tra dashboard bằng lab, Query inspector, Viewer permissions và provisioning.

## 2. RED và bốn tín hiệu vàng

RED là phương pháp quan sát dịch vụ tập trung vào request:

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| **Rate — Lưu lượng** | Hệ thống đang xử lý bao nhiêu request? | requests/s theo service và route |
| **Errors — Lỗi** | Bao nhiêu request thất bại? | failed requests/s, error percentage |
| **Duration — Độ trễ** | Request mất bao lâu? | p50, p90, p95, p99 latency |

RED phù hợp với service/API vì đo trực tiếp các triệu chứng người dùng cảm nhận. Một service có thể có CPU thấp nhưng vẫn trả lỗi do downstream; ngược lại CPU cao chưa chắc người dùng đang bị ảnh hưởng nếu latency/error vẫn tốt.

### 2.1. RED khác USE

| Phương pháp | Tập trung vào | Chỉ số |
|---|---|---|
| RED | Trải nghiệm request của service | Rate, Errors, Duration |
| USE | Mức sử dụng tài nguyên | Utilization, Saturation, Errors |

RED trả lời **người dùng có đang gặp vấn đề không**. USE giúp giải thích **tài nguyên nào có thể đang gây vấn đề**. Dashboard ứng dụng nên ưu tiên RED ở phần đầu và đặt các panel USE/saturation ở phần hỗ trợ chẩn đoán.

### 2.2. Bốn tín hiệu vàng

Bốn Golden Signals gồm:

- **Latency:** thời gian phục vụ request.
- **Traffic:** lượng nhu cầu đang đặt lên hệ thống.
- **Errors:** tỷ lệ request thất bại.
- **Saturation:** mức độ đầy/tắc của hệ thống, chẳng hạn queue, worker pool hoặc connection pool.

Ba nhóm RED tương ứng trực tiếp với Latency, Traffic, Errors. Saturation là nhóm bổ sung quan trọng để giải thích vì sao request chậm hoặc lỗi. Không nên để CPU/memory lấn át các chỉ số người dùng ở hàng đầu dashboard.

### 2.3. Từ câu hỏi vận hành tới panel

| Câu hỏi | Panel nên có |
|---|---|
| Traffic tăng hay giảm? | Request rate theo thời gian |
| Route nào nhận nhiều request? | Top routes theo RPS |
| Request thất bại tăng ở đâu? | Error percentage theo service/route/status class |
| Người dùng chờ lâu ở đâu? | p50/p95/p99 latency |
| Có request chậm bất thường hay không? | Heatmap histogram hoặc trace samples |
| Hệ thống bị nghẽn ở đâu? | Queue depth, active workers, DB pool, CPU/memory |
| Log/trace nào giải thích spike? | Data link từ panel sang Loki/Tempo |

## 3. Chuẩn hóa metric contract trước khi vẽ dashboard

Dashboard chỉ đáng tin khi metrics có định nghĩa thống nhất. Trước khi tạo panel, xác nhận ứng dụng đang phát metrics nào, đơn vị gì, labels nào và mỗi lần tăng counter đại diện điều gì.

### 3.1. Bộ metrics minh họa

Bài dùng một contract Prometheus minh họa:

| Metric | Type | Ý nghĩa | Labels minh họa |
|---|---|---|---|
| `http_server_requests_total` | Counter | Số request HTTP server đã xử lý | `service`, `environment`, `route`, `method`, `status_code` |
| `http_server_request_duration_seconds_bucket` | Histogram bucket | Số quan sát latency nhỏ hơn hoặc bằng bucket boundary | Labels trên + `le` |
| `http_server_request_duration_seconds_sum` | Histogram sum | Tổng duration quan sát | Labels trên |
| `http_server_request_duration_seconds_count` | Histogram count | Tổng số observations | Labels trên |
| `http_server_active_requests` | Gauge | Số request đang xử lý | `service`, `environment` |
| `http_server_inflight_requests` | Gauge | Số request đang in-flight, nếu instrumentation có | `service`, `environment` |
| `process_cpu_seconds_total` | Counter | CPU time của process | `service`, `instance` |
| `process_resident_memory_bytes` | Gauge | Resident memory | `service`, `instance` |

Tên metric và label ở đây là **ví dụ thống nhất cho bài học**, không phải tên bắt buộc của mọi SDK/exporter. Một số ứng dụng dùng `http_requests_total`, OpenTelemetry exporter có thể dịch tên semantic convention thành dạng khác, hoặc phát native histograms. Trước khi sao chép query, kiểm tra metric thực trong Prometheus Explore hoặc Grafana Query inspector.

### 3.2. Counter, Gauge, Histogram và Summary

| Type | Đặc điểm | Dùng cho |
|---|---|---|
| Counter | Chỉ tăng, có thể reset khi process restart | Request count, failed request count, bytes sent |
| Gauge | Tăng/giảm theo trạng thái hiện tại | Active requests, queue length, memory |
| Histogram | Phân phối observations theo buckets, kèm sum/count | Request duration, response size |
| Summary | Quantiles tính ở phía client cùng count/sum | Một số latency use cases, nhưng quantiles thường không aggregate được giữa replicas |

Dùng `rate()` hoặc `increase()` với Counter. Không dùng `rate()` cho Gauge. Histogram giúp tổng hợp latency trên nhiều instances trước khi tính quantile; Summary quantiles từ nhiều replicas không thể được gộp đúng bằng cách lấy trung bình các quantiles.

### 3.3. Chọn labels có giá trị vận hành

Labels phù hợp thường gồm:

- `service`: tên service đã chuẩn hóa.
- `environment`: production, staging, development.
- `route`: route template, ví dụ `/orders/{order_id}`.
- `method`: GET, POST, PUT, DELETE.
- `status_code` hoặc `status_class`: mã HTTP hoặc lớp 2xx/4xx/5xx.
- `cluster`/`region`: nếu cần phân biệt môi trường triển khai.

Không đưa `request_id`, `trace_id`, user ID, email, session ID, raw URL hoặc SQL literal vào labels Prometheus thông thường. Mỗi giá trị mới tạo thêm time series; label có cardinality cao có thể làm tăng chi phí lưu trữ, ingestion và truy vấn.

### 3.4. Route phải được chuẩn hóa

Dùng route template:

- Tốt: `/orders/{order_id}`.
- Không tốt: `/orders/981273`, `/orders/981274`, `/orders/981275`.

Nếu dùng raw path làm label, mỗi ID có thể tạo một series riêng. Điều đó làm panel top routes khó đọc và khiến Prometheus cardinality tăng nhanh. ID cụ thể nên nằm trong logs/traces khi cần điều tra một request.

### 3.5. Định nghĩa request và error thống nhất

Trước khi so sánh metrics, thống nhất:
- Counter tăng một lần cho mỗi incoming request hay cho mỗi outgoing dependency call?
- Retry được đếm là một business request hay nhiều attempts?
- 4xx nào được xem là lỗi dịch vụ, 5xx nào được tính?
- Timeout/cancelled request có được tính vào denominator không?
- Request bị reject trước khi vào application handler có được instrumentation ghi nhận không?
- Duration đo từ lúc nhận request đến lúc response hoàn tất hay chỉ thời gian handler?

Nếu hai service dùng định nghĩa khác nhau, dashboard có thể tạo tỷ lệ sai dù PromQL hợp lệ.

## 4. Nhóm Traffic — đo nhu cầu và thông lượng

Traffic cho biết ứng dụng đang nhận/xử lý bao nhiêu request. Chỉ số chính thường là **requests per second (RPS)** theo service hoặc route.

### 4.1. Request rate tổng

Với Counter `http_server_requests_total`:

```promql
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

Query trả số request trung bình mỗi giây trong cửa sổ 5 phút, theo service. Trong dashboard Grafana, có thể dùng `$__rate_interval` để cửa sổ rate tự điều chỉnh theo time range và scrape interval:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

`rate()` xử lý counter reset khi process restart và ước tính tốc độ tăng theo giây. Cửa sổ quá ngắn có thể nhiễu hoặc không đủ samples; cửa sổ quá dài làm chậm phản ứng trước spike.

### 4.2. Request rate theo route và method

```promql
sum by (service, route, method) (
  rate(http_server_requests_total{
    service=~"checkout|payment",
    environment="production"
  }[$__rate_interval])
)
```

Query này giúp phát hiện route có traffic tăng bất thường. Chỉ group theo dimensions có cardinality thấp và hữu ích cho hành động vận hành. Với dashboard nhiều routes, có thể hiển thị Top N bằng query/transform có kiểm soát hoặc tạo panel Table riêng.

### 4.3. Tổng request trong khoảng thời gian

Nếu cần tổng số request trong 1 giờ:

```promql
sum by (service) (
  increase(http_server_requests_total[1h])
)
```

`increase()` trả lượng tăng của counter trong cửa sổ; kết quả có thể là số thập phân vì Prometheus extrapolate tới biên thời gian. Dùng `rate()` cho biểu đồ tốc độ và alert; dùng `increase()` khi người đọc cần tổng lượng trong một khoảng.

Không nhầm:
- `rate(counter[5m])`: request/giây.
- `increase(counter[1h])`: số request ước tính trong một giờ.
- Giá trị counter hiện tại: tổng tích lũy từ lần khởi động/reset, không phải traffic trong time range dashboard.

### 4.4. Traffic theo status class

```promql
sum by (status_code) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production"
  }[$__rate_interval])
)
```

Panel này cho thấy request rate 2xx/4xx/5xx nếu status code được ghi thành label. Có thể chuẩn hóa thành `status_class` ở instrumentation để bảng gọn hơn. Nếu dùng mã đầy đủ, 100–599 vẫn là tập giá trị hữu hạn; tránh đưa nội dung lỗi tự do vào label.

### 4.5. Traffic không đồng nghĩa với số người dùng

RPS là số request được ghi nhận trong một đơn vị thời gian. Nó không phải:
- Số user đang online.
- Số phiên đăng nhập.
- Số đơn hàng đã tạo.
- Số business transactions thành công.

Một user có thể gửi nhiều requests; một business transaction có thể gọi nhiều endpoints. Nếu dashboard cần business throughput, hãy instrument metric riêng như `orders_created_total` với định nghĩa rõ.

### 4.6. Đọc spike và traffic drop

Khi RPS tăng:
- Xem route/method nào tăng.
- So với lịch chạy batch, campaign, cron hoặc release.
- Kiểm tra error rate và latency có tăng cùng lúc không.
- Xem queue/in-flight requests và downstream saturation.

Khi RPS giảm:
- Xác nhận đây có phải thời điểm ít traffic hay không.
- Kiểm tra ingress/load balancer, routing, DNS và client errors.
- Kiểm tra scrape target/metric series có mất không.
- So với business counters hoặc gateway traffic để phân biệt giảm nhu cầu với telemetry bị thiếu.

Một panel bằng 0 có thể là không có request thật. Một panel No data có thể là metric không tồn tại, target mất scrape, filter không match hoặc query lỗi. Không kết luận traffic bằng 0 chỉ từ một panel trống.
## 5. Nhóm Errors — đo request thất bại

Errors cho biết request nào không hoàn thành theo tiêu chí dịch vụ. Một dashboard tốt cần phân biệt **số lỗi**, **tốc độ lỗi**, **tỷ lệ lỗi** và **loại lỗi**.

### 5.1. Định nghĩa lỗi trước khi viết query

Các nhóm thường gặp:

- HTTP 5xx: server không hoàn tất request như mong đợi.
- HTTP 4xx: client request không hợp lệ, thiếu quyền hoặc không tìm thấy tài nguyên; không phải tất cả 4xx đều là lỗi dịch vụ.
- HTTP 429: rate limit; có thể là hành vi bảo vệ bình thường nhưng vẫn gây tác động người dùng.
- Timeout/cancelled: cần xác định request đã được ghi nhận và status được gán thế nào.
- Business failure: HTTP 200 nhưng nghiệp vụ thất bại, ví dụ thanh toán bị từ chối theo rule. Đây có thể là kết quả hợp lệ hoặc lỗi theo định nghĩa SLI.
- Dependency failure: lỗi từ database/payment provider có thể làm request tổng thất bại; không đếm cùng một sự kiện ở nhiều lớp rồi cộng thành số request lỗi.

Định nghĩa “failed request” phải khớp với SLI/SLO và semantics của ứng dụng. Nếu chỉ dùng 5xx, hãy ghi rõ panel đo **HTTP 5xx rate**, không gọi chung là mọi lỗi nghiệp vụ.

### 5.2. Failed requests per second

Ví dụ xem tốc độ request 5xx:

```promql
sum by (service, route) (
  rate(http_server_requests_total{
    status_code=~"5..",
    environment="production"
  }[$__rate_interval])
)
```

Kết quả là **số request 5xx mỗi giây**, không phải phần trăm. Dùng panel Time series để xem spike theo thời gian và Table để xếp route có failed request rate cao.

Nếu ứng dụng có label `error=true` hoặc `status_class="5xx"`, thay matcher theo metric contract thật. Không giả định mọi exporter dùng cùng tên label.

### 5.3. Error percentage

Tỷ lệ lỗi cần numerator và denominator cùng service, environment, route scope và time window:

```promql
100 *
sum by (service, route) (
  rate(http_server_requests_total{
    status_code=~"5..",
    environment="production"
  }[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_requests_total{
    environment="production"
  }[$__rate_interval])
)
```

Ví dụ kết quả 2.5 nghĩa là khoảng 2.5% requests trong tập được chọn là HTTP 5xx. Nếu muốn tính 429 hoặc business failures, định nghĩa numerator riêng và đặt tên panel tương ứng.

**Không** chia error count của một service cho traffic của toàn hệ thống; không dùng numerator 5xx với denominator chỉ gồm 2xx; không cộng các error percentages của nhiều routes.

### 5.4. Error rate theo status code

```promql
sum by (service, status_code) (
  rate(http_server_requests_total{
    environment="production",
    status_code=~"4..|5.."
  }[$__rate_interval])
)
```

Panel này cho biết request rate 2xx/4xx/5xx nếu status code được ghi thành label. Có thể chuẩn hóa thành `status_class` ở instrumentation để bảng gọn hơn. Nếu dùng mã đầy đủ, 100–599 vẫn là tập giá trị hữu hạn; tránh đưa nội dung lỗi tự do vào label.

### 5.5. Top routes theo tỷ lệ lỗi

Có thể tạo Table theo service/route với numerator và denominator được tổng hợp cùng labels. Ví dụ query cho từng route:

```promql
100 *
sum by (service, route) (
  rate(http_server_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Sắp xếp giảm dần theo error percentage, nhưng hãy hiển thị thêm request rate hoặc request count. Một route chỉ nhận 1 request và có 1 lỗi sẽ có tỷ lệ 100%; một route nhận 10.000 requests với 2% errors có thể gây tác động lớn hơn. Dùng ngưỡng volume tối thiểu hoặc cột RPS để tránh ưu tiên nhầm nhóm mẫu quá nhỏ.

### 5.6. Denominator bằng 0 và No data

Nếu không có request trong cửa sổ, error percentage không xác định vì denominator bằng 0. Đừng tự ép kết quả thành 0% bằng cách thay mọi giá trị thiếu thành zero; điều đó có thể khiến panel báo “không lỗi” khi thực tế không có traffic hoặc telemetry.

Phân biệt:
- **0 failed requests, có traffic:** denominator lớn hơn 0, numerator bằng 0; error percentage hợp lệ là 0%.
- **Không có traffic:** denominator bằng 0; tỷ lệ không xác định.
- **Không có series:** metric chưa được phát, filter không match hoặc target/telemetry bị mất.
- **Query error:** PromQL hoặc datasource lỗi; panel không có kết quả hợp lệ.

Dashboard có thể dùng Stat cho error percentage và một panel Traffic kế bên để cung cấp ngữ cảnh. Khi denominator bằng 0, hiển thị No data/Not applicable theo policy và bổ sung chú thích.

### 5.7. Availability SLI không mặc định bằng 1 trừ error ratio

Một SLI availability thường được định nghĩa bằng tỷ lệ good events trên eligible events. Ví dụ:

```promql
100 *
sum(rate(http_server_requests_total{
  status_code!~"5..",
  environment="production"
}[$__rate_interval]))
/
sum(rate(http_server_requests_total{
  environment="production"
}[$__rate_interval]))
```

Đây chỉ là ví dụ nếu tổ chức định nghĩa mọi status khác 5xx là good. Trong thực tế có thể cần loại trừ health checks, internal calls, synthetic traffic hoặc tính 429/timeout theo policy. Viết rõ **good request** và **eligible request** trước khi công bố availability/SLO.

## 6. Nhóm Duration — đo độ trễ và phân phối latency

Duration mô tả thời gian request được xử lý. Người dùng thường cảm nhận các request chậm ở tail, vì vậy dashboard cần percentile bên cạnh average.

### 6.1. Vì sao dùng Histogram?

Histogram ghi nhận observations vào các bucket và lưu tổng số observations cùng tổng duration. Với classic histogram, Prometheus tạo các series:
- `..._bucket` — số observations nhỏ hơn hoặc bằng bucket boundary `le`.
- `..._sum` — tổng duration.
- `..._count` — tổng số observations.

Histogram cho phép cộng buckets giữa instances rồi mới tính quantile. Đây là điểm quan trọng khi service chạy nhiều replicas.

### 6.2. p50/p90/p95/p99 với classic histogram

Ví dụ p95 latency theo service và route:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_server_request_duration_seconds_bucket{
      environment="production"
    }[$__rate_interval])
  )
)
```

Để vẽ nhiều percentile, có thể tạo query riêng cho 0.50, 0.90, 0.95 và 0.99, hoặc dùng các panel/legend phù hợp. Giữ `le` trong `sum by` khi aggregate classic histogram; nếu bỏ `le`, `histogram_quantile()` không thể tính đúng bucket distribution.

### 6.3. Aggregate buckets trước, tính quantile sau

Thứ tự đúng:

1. Lấy `rate()` của từng bucket counter.
2. Cộng các bucket theo dimensions cần giữ, đồng thời giữ `le`.
3. Gọi `histogram_quantile()` trên histogram đã aggregate.

Không tính p95 riêng từng pod rồi lấy average p95 giữa các pods. Percentile không phải phép cộng/trung bình tuyến tính; cách đó không tạo ra percentile toàn service.

### 6.4. p50, p95 và p99 trả lời các câu hỏi khác nhau

| Percentile | Cách hiểu | Dùng để |
|---|---|---|
| p50 | 50% observations nhanh bằng hoặc nhanh hơn giá trị này | Trải nghiệm request điển hình |
| p90 | 90% observations nhanh bằng hoặc nhanh hơn | Phát hiện nhóm chậm đáng kể |
| p95 | 95% observations nhanh bằng hoặc nhanh hơn | Theo dõi latency tail và SLO phổ biến |
| p99 | 99% observations nhanh bằng hoặc nhanh hơn | Nhìn tail rất chậm, cần đủ traffic |

p95 = 800 ms **không** có nghĩa mọi request mất 800 ms. Nó có nghĩa khoảng 95% observations nằm ở hoặc dưới ngưỡng 800 ms và khoảng 5% nằm phía trên, theo cách ước lượng của histogram.

### 6.5. Average latency vẫn có ích, nhưng không thay percentile

Average duration có thể tính từ histogram sum/count:

```promql
sum by (service, route) (
  rate(http_server_request_duration_seconds_sum[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_request_duration_seconds_count[$__rate_interval])
)
```

Average giúp theo dõi tổng thể, nhưng một nhóm request rất chậm có thể bị che bởi nhiều request nhanh. Dùng average cùng p95/p99, không dùng average làm bằng chứng duy nhất rằng latency tốt.

### 6.6. Native histogram

Nếu Prometheus lưu metric dưới dạng **native histogram**, query có thể không dùng suffix `_bucket` hoặc label `le`. Ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (service, route) (
    rate(http_server_request_duration_seconds[$__rate_interval])
  )
)
```

Đây là mẫu native histogram. Không dùng query classic histogram cho native histogram nếu metric backend/exporter không phát bucket series tương ứng. Xác minh sample type và phiên bản Prometheus/Grafana trước khi đổi query.

### 6.7. Chọn bucket theo SLO và workload

Classic histogram cần bucket boundaries phù hợp với latency thực tế. Ví dụ một API interactive có thể cần buckets quanh 50 ms, 100 ms, 250 ms, 500 ms, 1 s, 2.5 s, 5 s và `+Inf`. Đây chỉ là gợi ý minh họa; chọn boundary dựa trên:
- SLO latency.
- Phân phối latency thực tế.
- Ngưỡng timeout/client expectations.
- Các mức mà người vận hành cần phân biệt.

Nếu SLO là 300 ms, nên có bucket boundary tại hoặc gần 300 ms để tính tỷ lệ request đáp ứng ngưỡng với độ chính xác tốt hơn. Histogram không có bucket phù hợp vẫn có thể nội suy quantile, nhưng độ chính xác có thể thấp.

### 6.8. Ít observations làm percentile thiếu ổn định

Ở traffic thấp, p99 có thể nhảy mạnh vì chỉ vài observations nằm ở tail. Cần hiển thị RPS/request count cùng percentile; có thể dùng time window dài hơn cho low-volume services hoặc ưu tiên p90/p95 nếu số mẫu chưa đủ.

Không diễn giải một điểm p99 duy nhất như xu hướng dài hạn. Kiểm tra histogram bucket counts, time range và scrape completeness.

### 6.9. Summary quantiles không thể aggregate như histogram

Nếu client library phát Summary quantiles, mỗi instance tính quantile riêng. Không thể lấy p95 của các instances rồi `avg()` để có p95 toàn service. Nếu dashboard cần latency percentile tổng hợp cho distributed service, ưu tiên Histogram (classic hoặc native) được instrument nhất quán.
## 7. Bố cục dashboard ứng dụng

Một dashboard RED cần cho người trực nhìn được trạng thái tổng quan trước, rồi đi từ service tới route và request cụ thể. Bố cục tham khảo:

```mermaid
flowchart TD
    A["Dashboard filters: environment / service / region / time range"] --> B["Overview: RPS / Error % / p95 / SLO"]
    B --> C["Traffic: rate / routes / status distribution"]
    B --> D["Errors: failed rate / error % / top failing routes"]
    B --> E["Latency: p50 / p95 / p99 / histogram"]
    C --> F["Saturation context: queue / workers / DB pool / CPU"]
    D --> G["Loki logs / Explore"]
    E --> H["Tempo traces / exemplars"]
    G --> I["Incident detail"]
    H --> I
```

### 7.1. Hàng Overview

Đặt 3–5 Stat panels ở đầu dashboard:

| Stat | Query/nguồn | Unit |
|---|---|---|
| Request rate | Tổng RPS theo service | req/s |
| Error percentage | Failed requests / eligible requests | percent (0–100) |
| p95 latency | Histogram quantile 0.95 | seconds hoặc milliseconds |
| Availability/SLO | Good events / eligible events | percent |
| Saturation | Queue depth hoặc active workers, nếu hữu ích | count/percent |

Mỗi Stat cần:
- Tên thể hiện rõ service và phạm vi.
- Unit chính xác.
- Time range hoặc window đang dùng.
- Threshold có ý nghĩa vận hành.
- Link tới panel/detail dashboard nếu người trực cần phân tích sâu.

Không đặt một con số “Error Rate” mà không cho biết đó là errors/s hay percent. Nếu dashboard tổng hợp nhiều services, hiển thị cả service filter và cách aggregate.

### 7.2. Hàng Traffic

Panel nên có:
1. **RPS over time:** Time series tổng requests/s theo service.
2. **Top routes by RPS:** Table hoặc Bar chart xếp route theo traffic.
3. **Status distribution:** 2xx/4xx/5xx theo thời gian hoặc route.

Tránh stacked area nếu nhiều series làm tổng khó đọc hoặc che mất đường nhỏ. Nếu cần stacked chart, xác nhận tổng các thành phần có cùng đơn vị và không trùng lặp.

### 7.3. Hàng Errors

Panel nên có:
1. **Error percentage over time:** Stat/Time series theo service.
2. **Failed requests/s:** tốc độ 5xx/timeout.
3. **Status code distribution:** phân biệt 401/403/404/429/5xx.
4. **Top failing routes:** route, error percentage, RPS, failed requests.

Luôn hiển thị volume bên cạnh tỷ lệ. Một route ít traffic có thể có error percentage cao nhưng tác động nhỏ; route lớn có error percentage thấp vẫn có thể tạo nhiều failures.

### 7.4. Hàng Latency

Panel nên có:
1. **p50/p95/p99 over time:** so sánh latency điển hình và tail.
2. **Latency heatmap:** quan sát phân phối duration qua các buckets.
3. **Slow routes table:** route, p95, RPS và error percentage.
4. **SLO threshold:** đường tham chiếu tại ngưỡng latency đã cam kết.

Dùng cùng time range, service và route filters cho các percentile so sánh. Nếu p95 tăng nhưng p50 ổn định, nhóm tail đang xấu đi; nếu cả hai tăng, phần lớn traffic có thể đang chậm hơn.

### 7.5. Saturation làm ngữ cảnh chẩn đoán

Đặt panel saturation sau các hàng RED:
- CPU utilization/throttling.
- Memory working set/pressure.
- Queue depth và oldest message age.
- Worker/thread pool utilization.
- Database connection pool usage/waiters.
- Active/in-flight requests.
- Rate limit, circuit breaker hoặc retry count.

Saturation cao là dấu hiệu giải thích tiềm năng, không tự chứng minh nguyên nhân. Ví dụ CPU 90% nhưng p95/error vẫn tốt có thể chưa cần page; ngược lại DB pool saturation tăng cùng p95 và errors là manh mối cần điều tra.

### 7.6. Unit, legend và threshold

| Panel | Unit gợi ý | Legend gợi ý |
|---|---|---|
| Request rate | requests/sec | service, route |
| Failed requests | requests/sec | service, status class |
| Error percentage | percent (0–100) | service, route |
| Latency | seconds hoặc milliseconds | p50, p95, p99 |
| Queue depth | count | queue, consumer group |
| CPU | percent (0–100) | service, instance |
| Memory | bytes/GiB | service, instance |

Đặt threshold theo SLO hoặc baseline được chấp thuận, không chọn màu tùy ý. Thêm panel description giải thích metric, filters, query window và cách đọc. Dùng legend ngắn, tránh hiển thị hàng trăm instance nếu mục tiêu là service-level view.

### 7.7. Dashboard cần kể một câu chuyện

Bố cục hiệu quả dẫn người xem theo trình tự:
1. Có ảnh hưởng người dùng không?
2. Traffic thay đổi thế nào?
3. Errors tập trung ở service/route/status nào?
4. Latency tăng ở đâu?
5. Có saturation hoặc dependency bất thường nào?
6. Log/trace nào giúp xác định request cụ thể?

Không cần đưa mọi metric có thể thu thập lên một dashboard. Nếu panel không giúp trả lời câu hỏi hoặc dẫn tới hành động, cân nhắc đưa nó vào dashboard chuyên sâu khác.

## 8. PromQL và hiệu năng truy vấn

### 8.1. Luôn lấy rate trước khi aggregate counter

Đúng:

```promql
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

Không nên aggregate raw counter trước rồi mới gọi rate. Hàm rate cần nhìn từng time series để nhận diện counter reset khi process restart. Nếu gộp counters trước, reset của một instance có thể bị che bởi tăng trưởng của instance khác và tạo kết quả sai.

### 8.2. Dùng $__rate_interval cho Grafana panels

Grafana cung cấp $__rate_interval để chọn range phù hợp với query resolution và scrape interval. Điều này giảm nguy cơ range quá ngắn khiến Prometheus không có đủ samples cho rate.

- Không thay bằng $__interval một cách máy móc cho mọi counter query.
- Kiểm tra scrape interval của datasource/targets.
- Nếu query là recording rule, chọn window rõ ràng theo alert/dashboard requirement.
- Dùng time range dài hơn khi traffic thấp và scrape thưa.

### 8.3. Giữ labels cần thiết, bỏ labels gây cardinality

Chỉ giữ labels phục vụ panel:
- service/route/status class cho RED overview.
- environment/region khi dashboard cần so sánh.
- instance/pod chỉ ở panel drill-down.

Không group theo trace ID, request ID, user ID hoặc raw URL. Nếu panel có hàng nghìn series, thu hẹp filters hoặc chuyển sang Table/Top N phù hợp.

### 8.4. Query Inspector và Explore

Khi panel không đúng:
1. Mở Query inspector để xem PromQL sau interpolation, query duration và số series.
2. Chạy query trực tiếp trong Explore.
3. Bỏ filters từng bước để tìm label matcher làm kết quả rỗng.
4. Kiểm tra unit/type của metric và scrape freshness.
5. So với panel khác có cùng time range.
6. Ghi lại query thực trong panel description nếu có biến động phức tạp.

Không sửa transformation để che một query sai. Trước hết xác nhận PromQL trả đúng series và đúng đơn vị.

### 8.5. Transformations dùng cho trình bày

Transformations có thể:
- Đổi tên field thành “Requests/s”, “Error %”, “p95 latency”.
- Sắp xếp Table theo RPS/error percentage.
- Join các frames theo service/route khi keys thực sự khớp.
- Ẩn fields nội bộ không cần cho người xem.

Nhưng:
- Không Join theo field không unique.
- Không Join hai query có time range/label scope khác nhau rồi giả định kết quả cùng population.
- Không tính average của percentile đã aggregate theo instance.
- Không dùng Reduce/Group by để biến dữ liệu sai semantics thành một con số đẹp.

Ưu tiên aggregate đúng ở PromQL; dùng Grafana transformations cho cấu trúc hiển thị và tương tác.

### 8.6. Recording rules cho dashboard thường dùng

Nếu dashboard có nhiều panels lặp lại cùng phép tính hoặc query tốn tài nguyên, cân nhắc recording rules:
- Tạo series RPS theo service/route.
- Tạo failed request rate theo service.
- Tạo histogram buckets đã aggregate theo service/route.
- Dùng tên recording rule có convention và tài liệu.

Recording rule phải giữ semantics/labels cần thiết. Không ghi một p95 đã tính theo từng instance rồi average nó ở dashboard. Với classic histogram, recording rules thường ghi lại rate của bucket trước khi tính quantile.

## 9. Variables và tương tác dashboard

Variables giúp một dashboard dùng lại cho nhiều service/environment mà không cần copy dashboard.

### 9.1. Variables gợi ý

| Variable | Nguồn | Mục đích |
|---|---|---|
| `environment` | label values từ request metric | production/staging |
| `service` | label values từ request metric | checkout/payment/catalog |
| `region` hoặc `cluster` | label values từ metrics | phân vùng triển khai |
| `route` | label values theo service | drill-down route |
| `method` | label values | lọc HTTP method |

Ví dụ Prometheus variable query:

```promql
label_values(http_server_requests_total, service)
```

Environment phụ thuộc service:

```promql
label_values(
  http_server_requests_total{service=~"$service"},
  environment
)
```

Cú pháp variable query có thể khác giữa loại variable/Grafana version; chọn query type Prometheus phù hợp trong variable editor và kiểm tra Preview values.

### 9.2. Multi-value và All

Nếu variable cho phép chọn nhiều service, dùng regex matcher:

```promql
service=~"${service:regex}"
```

Nếu dùng equality matcher `service="$service"` với multi-value, query có thể không match như mong đợi. Khi bật All, kiểm tra All value và formatter. Không giả định một chuỗi All tự động có nghĩa “mọi giá trị” nếu variable chưa cấu hình.

### 9.3. Cascading variables

Có thể cho `route` phụ thuộc `service` và `environment`. Khi người xem đổi service:
- Route options được refresh theo service.
- Các panels dùng cùng variable values.
- Table/drill-down giữ cùng scope.

Nếu route values quá nhiều, tránh dropdown lớn; dùng textbox/regex hoặc query hẹp theo service.

### 9.4. Links giữa overview và detail

Dashboard overview có thể link sang dashboard service detail bằng URL variables:

```text
/d/application-service-detail/service?var-environment=${environment:percentencode}&var-service=${__data.fields["service"]:percentencode}&from=${__from}&to=${__to}
```

Đây là ví dụ minh họa. UID, slug và variable names phải khớp dashboard thực. Với Table, dùng row field tương ứng; với Stat/time series, chọn data-link variable phù hợp visualization. Dùng URL encoding cho values có ký tự đặc biệt và giữ from/to để dashboard đích mở đúng time range.

### 9.5. Giữ cùng filter scope

Một dashboard đáng tin cần bảo đảm:
- Traffic, Errors và Latency cùng service/environment/region.
- Cùng dashboard time range.
- Cùng định nghĩa route/method.
- Cùng treatment của health checks và synthetic traffic.
- Các link sang Logs/Traces giữ đúng thời gian và service scope.

Nếu numerator và denominator dùng variable khác nhau hoặc panel có filter ẩn, error percentage có thể sai mà người xem khó nhận ra.

## 10. Liên kết RED với Loki logs và Tempo traces

Metrics chỉ cho biết **điều gì đang xảy ra theo thống kê**. Logs cho nội dung sự kiện; traces cho đường đi của request và thời gian ở từng span.

### 10.1. Từ Errors panel tới Loki

Nếu log stream có labels service/environment và JSON field level/error_code, một Logs panel có thể truy vấn:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
| json
| level="ERROR"
```

Tên labels/fields phụ thuộc log pipeline. Không giả định `service` trong Prometheus tương đương `service_name` trong Loki nếu chưa thống nhất mapping.

Data link từ row error có thể truyền service, route, status class và time range sang dashboard log detail. Nếu muốn tìm một request cụ thể, cần request ID/trace ID ở raw log field; summary row theo route không đại diện cho một log line duy nhất.

### 10.2. Từ latency panel tới Tempo

Tempo giúp mở trace để xem:
- Root span và child spans.
- Service/downstream nào chiếm thời gian.
- Span nào báo ERROR hoặc có exception event.
- Retry, DB call, network wait và các operation song song.
- Trace ID có liên kết với exemplar hoặc log hay không.

Nếu histogram có exemplars và backend/Grafana được cấu hình, người xem có thể mở trace mẫu từ metric point. Exemplars chỉ gắn với một số samples; không phải mọi điểm latency đều có trace ID.

### 10.3. Không suy missing logs/traces thành không có request

Logs có thể bị lọc/retention khác; traces có thể được sample; metrics có thể được tạo trước hoặc sau sampling. Vì vậy:
- RED counter có traffic nhưng không thấy trace không nhất thiết là instrumentation hỏng.
- Có trace nhưng không thấy log có thể do ứng dụng không log hoặc log correlation thiếu.
- Error logs tăng nhưng error counter không tăng có thể do parser/metric instrumentation khác định nghĩa.

So sánh các tín hiệu cùng service, time range, tenant và semantics trước khi kết luận.
## 11. SLO và alert dựa trên RED

Dashboard giúp quan sát; alert cần thông báo khi có triệu chứng đủ nghiêm trọng để người trực hành động.

### 11.1. Định nghĩa SLI trước SLO

Ví dụ SLI:
- **Availability:** tỷ lệ eligible requests hoàn thành theo tiêu chí good.
- **Latency:** tỷ lệ eligible requests có duration nhỏ hơn ngưỡng, ví dụ 300 ms.
- **Throughput:** số business transactions thành công trong một khoảng nếu đó là mục tiêu sản phẩm.

SLO là mục tiêu trong một cửa sổ thời gian, ví dụ 99.9% eligible requests thành công trong 30 ngày. Mốc 99.9% chỉ là ví dụ; chọn mục tiêu theo cam kết dịch vụ và tác động người dùng.

### 11.2. Error budget

Nếu SLO availability là 99.9%, error budget là phần 0.1% requests có thể không đạt SLI trong cửa sổ SLO. Dashboard có thể hiển thị SLI hiện tại, SLO target, error budget remaining/burn rate nếu hệ thống đã định nghĩa, và error ratio theo time window ngắn/dài.

Không tính error budget từ mọi log ERROR nếu SLI được định nghĩa theo requests. Numerator/denominator phải dùng cùng eligible population.

### 11.3. Alert trên triệu chứng

Ưu tiên alert khi:
- Error percentage vượt ngưỡng có ý nghĩa và có đủ traffic.
- p95/p99 vượt SLO trong thời gian đủ dài.
- Availability SLI hoặc error budget burn xấu đi.
- Traffic giảm bất thường nếu đây là tín hiệu có ý nghĩa với dịch vụ.

CPU, memory hoặc queue alert có thể bổ sung chẩn đoán; chúng không thay thế alert về trải nghiệm request.

### 11.4. Ví dụ alert error percentage

PromQL biểu diễn tỷ lệ lỗi 5xx theo service:

```promql
sum by (service) (
  rate(http_server_requests_total{status_code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

Nếu policy yêu cầu page khi tỷ lệ lỗi vượt 5% trong 5 phút, rule có thể dùng điều kiện lớn hơn 0.05 và thời gian giữ trạng thái phù hợp. Con số 5% chỉ minh họa; chọn threshold dựa trên SLO, volume, baseline và mức tác động.

Nên thêm điều kiện traffic tối thiểu để tránh alert từ một hoặc hai requests. Nếu denominator bằng 0, đánh giá No data theo policy thay vì tự coi là 0% lỗi.

### 11.5. Alert latency theo histogram

Nếu SLO yêu cầu 95% requests dưới 300 ms, có thể tính tỷ lệ quan sát nằm trong bucket có boundary 0.3 seconds khi histogram có boundary phù hợp. Ví dụ:

```promql
sum by (service) (
  rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Query chỉ hợp lệ khi histogram có labels/dimensions tương thích và bucket 0.3 seconds tồn tại. Nếu muốn chỉ tính successful requests, phải có status label nhất quán trên cả histogram và denominator. Xác minh metric contract trước khi dùng làm SLI.

### 11.6. Alert cần ngữ cảnh hành động

Một alert hữu ích nên có service/environment và route nếu phù hợp, giá trị hiện tại/threshold/time window, dashboard link với variables/time range, runbook hoặc bước điều tra đầu tiên, owner/team xử lý, và ý nghĩa No data/Error cùng cách silence có kiểm soát.

Alert không nên chỉ ghi “High latency”. Hãy nói rõ service nào, percentile nào, threshold nào và dashboard/runbook nào hỗ trợ điều tra.

## 12. Troubleshooting dashboard RED

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| RPS bằng 0 | Không có traffic, counter không phát, label filter sai | So gateway/business counters, mở Explore |
| RPS No data | Metric/target mất, datasource/query lỗi | Kiểm tra scrape freshness và Query inspector |
| RPS tăng gấp đôi sau deploy | Duplicate instrumentation hoặc double-count retries | Xác minh điểm tăng counter và semantics |
| Error percentage 100% với một request | Volume quá nhỏ | Hiển thị RPS/count và ngưỡng volume |
| Error percentage lớn hơn 100% | Numerator/denominator khác scope hoặc đếm nhiều error events/request | Dùng failed request counter và eligible request counter cùng định nghĩa |
| Error logs tăng nhưng error metric không tăng | Log parser/metric instrumentation khác nhau | So level, status, filters và definitions |
| p95 NaN | Không đủ buckets/samples, thiếu +Inf, filter quá hẹp | Kiểm tra histogram series và volume |
| p95 bằng 0 nhưng logs có request | Metric duration không được phát hoặc query sai histogram type | Xác minh bucket, count, native histogram |
| p95 tăng nhưng p50 ổn | Tail requests chậm | Drill-down route/traces và downstream |
| Average tốt nhưng p99 xấu | Một nhóm nhỏ request rất chậm | Xem percentile/heatmap, không dựa average |
| p95 của service sai sau aggregation | Quantile tính trước khi aggregate | Aggregate bucket rate trước histogram_quantile |
| Percentile giữa pods không hợp lý | Average p95 từ từng pod hoặc Summary quantiles | Dùng histogram aggregate |
| Top route có nhiều series lạ | Raw URL/path ID làm label | Chuẩn hóa route template |
| Panel query chậm | Too many series, regex rộng, time range lớn | Giảm labels, thêm filter, recording rules |
| Traffic và error panels không khớp | Khác time range, variable hoặc filters | Đồng bộ scope và query definitions |
| Dashboard link mở sai service | Variable interpolation hoặc field mapping sai | Kiểm tra URL thực và target variable |
| Logs/trace không mở từ panel | Thiếu correlation field, quyền hoặc retention | Kiểm tra trace ID, tenant, datasource permissions |
| Viewer thấy No data nhưng Editor thấy data | RBAC/data source permissions | Kiểm tra quyền folder và datasource |
| SLO panel báo tốt khi không có traffic | No data bị thay thành 0 | Tách no traffic khỏi 0% errors |
| Dashboard đổi số khi refresh | Rate window/time range/late scrape | Kiểm tra rate interval, scrape và time alignment |

### 12.1. Debug RPS theo từng bước

1. Chạy selector đơn giản trên metric counter.
2. Bỏ service/environment matcher để xác nhận có series.
3. Kiểm tra sample mới nhất và target scrape.
4. Thử rate trên một series.
5. Thêm sum by service sau khi xác nhận rate đúng.
6. So với ingress/gateway hoặc business counter.
7. Kiểm tra counter reset, duplicate instrumentation và retry semantics.

### 12.2. Debug error percentage theo từng bước

1. Chạy numerator failed requests riêng.
2. Chạy denominator eligible requests riêng.
3. Xác nhận labels/service/route/time range của hai query khớp.
4. Kiểm tra numerator không đếm error events nhiều lần trên một request.
5. Kiểm tra denominator không loại nhầm status classes.
6. Chỉ sau đó mới chia và nhân 100.
7. Khi traffic thấp, xem cả count và RPS.

### 12.3. Debug latency theo từng bước

1. Xác nhận metric là Histogram hay Summary/native histogram.
2. Kiểm tra có series bucket, sum, count hoặc native sample.
3. Xem bucket counts và boundary.
4. Tính rate trước khi aggregate.
5. Giữ le khi aggregate classic histogram.
6. Gọi histogram_quantile sau aggregation.
7. So p50/p95 với average và request volume.
8. Mở trace mẫu ở cùng service/route/time range nếu có.

## 13. Tình huống điều tra: checkout tăng traffic, error và latency

### 13.1. Quan sát ban đầu

Trong 15 phút sau một campaign, dashboard checkout cho thấy:

| Chỉ số | Baseline | Hiện tại |
|---|---:|---:|
| Request rate | 120 req/s | 210 req/s |
| HTTP 5xx percentage | 0.3% | 3.8% |
| p50 latency | 90 ms | 130 ms |
| p95 latency | 280 ms | 1.6 s |
| DB connection pool usage | 45% | 92% |

Các con số là **dữ liệu giả lập**. Chúng cho thấy traffic tăng cùng error percentage, tail latency và DB pool usage; chưa đủ để kết luận database là nguyên nhân duy nhất.

### 13.2. Quy trình điều tra

1. Chọn service checkout và environment production.
2. Xác nhận time range bao phủ campaign/release.
3. Mở Traffic panel, xác định route nào tăng RPS.
4. Mở Errors panel, xem status code và route có 5xx tăng.
5. Mở Latency panel, so p50/p95/p99 để biết tail hay toàn bộ request bị chậm.
6. Xem DB pool, queue, active requests và retry metrics.
7. Mở Loki logs theo service/route/status/time range.
8. Chọn một trace chậm từ Tempo/exemplar và đọc checkout → payment → database spans.
9. So sánh nhiều traces để tránh dựa vào một request outlier.
10. Kiểm tra release/config changes, traffic mix và dependency metrics.
11. Ghi bằng chứng, giả thuyết và hành động tiếp theo.

### 13.3. Kết luận đúng mức

Ví dụ kết luận:

> Trong khoảng sau campaign, checkout RPS tăng từ 120 lên 210 req/s; HTTP 5xx tăng lên 3.8% và p95 tăng lên 1.6 s. DB connection pool usage tăng lên 92%. Một số traces mẫu có payment/database spans kéo dài, đồng thời logs ghi nhận timeout. Các tín hiệu này củng cố giả thuyết downstream database/payment đang chịu tải cao; cần đối chiếu thêm pool wait, query latency và thay đổi cấu hình trước khi xác nhận nguyên nhân gốc.

Không kết luận “CPU thấp nên ứng dụng khỏe” hoặc “database chắc chắn là root cause” chỉ từ một panel. RED chỉ ra triệu chứng; trace/log/resource metrics giúp tìm nguyên nhân.

## 14. Bài thực hành: xây dashboard RED cho một service

### Điều kiện lab

Cần Grafana, Prometheus data source và một service hoặc dataset test phát metrics tương tự metric contract ở mục 3. Để thực hành correlation, cần thêm Loki/Tempo datasource và logs/traces có service/environment/time context. Nếu thiếu datasource hoặc quyền, ghi phần tương ứng **NOT TESTED**.

### Phần A — Khám phá metric contract

1. Mở Explore và chọn Prometheus.
2. Tìm http_server_requests_total hoặc metric request counter tương đương.
3. Ghi tên labels và sample type.
4. Xác nhận route là template, không phải raw path.
5. Tìm histogram duration và kiểm tra classic/native type.
6. Kiểm tra scrape interval, service và environment labels.

### Phần B — Tạo variables

1. Tạo dashboard variables environment, service, route.
2. Cấu hình query và Preview values.
3. Bật Multi-value/All nếu dashboard cần.
4. Dùng regex matcher đúng khi multi-select.
5. Kiểm tra panel update khi đổi service/environment.

### Phần C — Tạo Traffic panels

1. Tạo Time series RPS theo service.
2. Tạo Table Top routes by RPS.
3. Tạo status distribution.
4. Dùng rate với $__rate_interval.
5. Thêm unit requests/sec và legend rõ.

### Phần D — Tạo Errors panels

1. Tạo failed requests/s theo service/route.
2. Tạo error percentage với numerator/denominator cùng scope.
3. Tạo status code distribution cho 4xx/5xx.
4. Thêm RPS/count cạnh error percentage.
5. Thử time range không có traffic và kiểm tra No data semantics.

### Phần E — Tạo Latency panels

1. Tạo p50/p95/p99 từ histogram.
2. Aggregate classic buckets theo le, service và route trước khi gọi quantile.
3. Tạo average latency từ histogram sum/count.
4. Thêm Heatmap nếu dữ liệu bucket phù hợp.
5. Kiểm tra bucket boundary quanh SLO target.
6. So sánh p95 với traffic và mở trace mẫu nếu có.

### Phần F — Tạo saturation context

1. Thêm queue depth hoặc active workers.
2. Thêm DB connection pool/latency nếu có.
3. Thêm CPU/memory panels như thông tin chẩn đoán.
4. Đặt saturation sau các hàng RED.
5. Không coi resource spike là bằng chứng root cause nếu không có tương quan phù hợp.

### Phần G — Correlation và permissions

1. Tạo Logs panel Loki theo service/environment.
2. Tạo link từ Errors panel tới log detail với time range phù hợp.
3. Nếu trace ID/exemplar có sẵn, tạo link tới Tempo.
4. Kiểm tra người xem có quyền trên dashboard và cả hai datasources.
5. Thử bằng Viewer role.
6. Save/reload dashboard; nếu provisioned, kiểm tra source-of-truth/readback.

### Phần H — Kiểm tra tình huống biên

1. Counter reset sau restart.
2. Không có request trong time range.
3. Metric series biến mất.
4. Error numerator bằng 0 nhưng denominator có traffic.
5. Denominator bằng 0.
6. p99 thiếu samples.
7. Route label chứa ID động.
8. Multi-value variable chọn nhiều services.
9. Loki có error log nhưng metric error counter không tăng.
10. Tempo trace bị sample/retention hết.

### Phiếu nghiệm thu

| Mã | Tiêu chí đạt |
|---|---|
| **AC-01** | Giải thích được RED và bốn Golden Signals |
| **AC-02** | Metric contract phân biệt Counter/Gauge/Histogram/Summary |
| **AC-03** | Labels service/environment/route được chuẩn hóa |
| **AC-04** | Không dùng request/trace/user ID làm metric labels mặc định |
| **AC-05** | Request rate dùng rate trên Counter |
| **AC-06** | Tổng request dùng increase đúng time window |
| **AC-07** | Error numerator/denominator có cùng scope |
| **AC-08** | Phân biệt errors/s và error percentage |
| **AC-09** | Xử lý đúng denominator bằng 0 và No data |
| **AC-10** | Classic histogram giữ le khi aggregate |
| **AC-11** | Percentile được tính sau aggregation |
| **AC-12** | Native histogram query được phân biệt với classic histogram |
| **AC-13** | Dashboard có Overview, Traffic, Errors và Latency |
| **AC-14** | Saturation được dùng làm ngữ cảnh chẩn đoán |
| **AC-15** | Units, legend, thresholds và panel descriptions rõ |
| **AC-16** | Variables và Multi-value/All hoạt động đúng |
| **AC-17** | Correlation tới Loki/Tempo được thử với quyền Viewer |
| **AC-18** | Save/reload/provisioning và SLO/alert context được kiểm tra |
## 15. Checklist trước khi phát hành dashboard RED

- [ ] Dashboard có mục tiêu rõ: theo dõi trải nghiệm request của service.
- [ ] Traffic, Errors và Latency được nhóm thành các hàng dễ đọc.
- [ ] Saturation được đặt làm ngữ cảnh chẩn đoán.
- [ ] Service/environment/route labels có convention thống nhất.
- [ ] Route dùng template, không dùng raw path có ID động.
- [ ] Counter chỉ tăng theo định nghĩa request đã thống nhất.
- [ ] Rate được tính trước khi aggregate counter.
- [ ] Grafana rate query dùng cửa sổ phù hợp scrape interval.
- [ ] Error numerator và denominator cùng scope/time window.
- [ ] Panel phân biệt failed requests/s với error percentage.
- [ ] 4xx/5xx/429 được diễn giải theo policy ứng dụng.
- [ ] Denominator bằng 0 được hiển thị là không xác định/No data theo policy.
- [ ] Histogram có buckets phù hợp SLO latency.
- [ ] Classic histogram giữ label le khi aggregate.
- [ ] Percentile được tính sau khi aggregate bucket rates.
- [ ] Native histogram được query theo đúng sample type.
- [ ] Không lấy average của percentile từng pod để thành percentile service.
- [ ] RPS/count được hiển thị cạnh error percentage và latency.
- [ ] Unit, legend, panel title, description và threshold rõ.
- [ ] Variables service/environment/route hoạt động với Multi-value/All.
- [ ] Traffic, Errors, Latency dùng cùng filter scope.
- [ ] Query inspector/Explore xác minh query và series.
- [ ] Data links giữ service/time range và mở đúng dashboard detail.
- [ ] Loki/Tempo correlation được thử khi có datasource.
- [ ] Viewer role có quyền cần thiết trên dashboard và datasources.
- [ ] Không có PII/request IDs trong metric labels.
- [ ] Alert dựa trên symptom/SLO và có owner/runbook.
- [ ] Save/reload và provisioning source-of-truth/readback đạt.

## 16. Câu hỏi tự kiểm tra

1. RED gồm những nhóm chỉ số nào?
2. RED khác USE ở câu hỏi vận hành nào?
3. Bốn Golden Signals gồm những gì?
4. Vì sao dashboard ứng dụng nên ưu tiên RED ở phần đầu?
5. Counter khác Gauge ở điểm nào?
6. Vì sao request count thường là Counter?
7. Histogram hỗ trợ tính latency percentile giữa nhiều instances như thế nào?
8. Vì sao Summary quantiles không thể aggregate bằng cách lấy average?
9. Vì sao raw URL hoặc request ID không nên là Prometheus label?
10. RPS khác tổng request trong một giờ như thế nào?
11. Vì sao cần dùng rate trước khi sum counter?
12. Khi nào dùng increase thay vì rate?
13. HTTP 4xx có luôn là lỗi dịch vụ không?
14. Error percentage cần numerator và denominator cùng scope như thế nào?
15. Vì sao error percentage có thể là 100% nhưng tác động thực tế thấp?
16. Khi denominator bằng 0, panel nên thể hiện điều gì?
17. Classic histogram cần giữ label nào khi aggregate?
18. Vì sao không lấy average p95 của các pods?
19. p50/p95/p99 cho biết những khía cạnh latency nào?
20. Native histogram khác classic histogram trong PromQL ra sao?
21. Vì sao cần bucket boundary gần SLO latency?
22. Khi traffic thấp, p99 có thể gây hiểu nhầm như thế nào?
23. Vì sao cần đặt saturation bên cạnh RED nhưng không để nó thay thế RED?
24. Dashboard variable Multi-value cần matcher kiểu nào?
25. Làm thế nào giữ service/time range khi link sang Loki detail?
26. Exemplar giúp mở trace từ metric point như thế nào?
27. Vì sao missing trace không chứng minh request không xảy ra?
28. Alert nên dựa trên triệu chứng nào và cần ngữ cảnh gì?
29. Những điều kiện nào có thể làm RPS tăng gấp đôi sau deploy?
30. Bằng chứng nào cần có trước khi kết luận một dependency là root cause?

## Ghi nhớ

**RED là điểm khởi đầu cho dashboard ứng dụng:** Rate cho biết hệ thống đang xử lý bao nhiêu request, Errors cho biết bao nhiêu request không đạt tiêu chí, Duration cho biết request mất bao lâu. Hãy đặt ba nhóm cạnh nhau, cùng service/environment/time range và cùng định nghĩa request.

Counter cần rate/increase; error percentage cần numerator và denominator cùng scope; latency percentile cần Histogram được aggregate đúng. Với classic histogram, giữ label le và tính quantile sau khi aggregate bucket rates. Với native histogram, dùng query tương ứng sample type. Không dùng average của Summary/pod quantiles để đại diện percentile toàn service.

Saturation, logs và traces bổ sung lời giải thích. Queue/DB pool/CPU giúp tìm dấu hiệu nghẽn; Loki cho nội dung log; Tempo cho đường đi của request. Một dashboard đáng tin phải phân biệt zero với No data, hiển thị đơn vị rõ, tránh cardinality cao, giữ variables/permissions đúng và dẫn người trực tới bằng chứng gốc.

## Tài liệu tham khảo

- [Grafana Docs — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): chiến lược RED/USE/Golden Signals và nguyên tắc thiết kế dashboard.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variables, dropdowns, query values và dashboard interactions.
- [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): liên kết dashboard và truyền variables/time range.
- [Grafana Docs — Alerting best practices](https://grafana.com/docs/grafana/latest/alerting/guides/best-practices/): alert theo triệu chứng, ngữ cảnh và hành động cho người trực.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase và histogram_quantile.
- [Prometheus Docs — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, quantiles và aggregation.
- [Prometheus Docs — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming conventions, units và label cardinality.
- [Prometheus Docs — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): counter/gauge, request metrics và instrumentation patterns.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): query, transformations và data frames.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): truy vấn log và lọc theo labels/fields.
- [Grafana Tempo Docs — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): tìm trace, TraceQL và liên kết tín hiệu.

