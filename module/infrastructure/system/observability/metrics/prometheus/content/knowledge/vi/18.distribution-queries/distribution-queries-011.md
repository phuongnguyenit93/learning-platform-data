# Liên kết exemplar với trace khi chuỗi công cụ có hỗ trợ

## Mục tiêu bài học

Trong chương **Truy vấn phân phối** của module **OBSERVABILITY_METRICS_PROMETHEUS**, người vận hành không chỉ muốn biết “p95/p99 độ trễ là bao nhiêu” mà còn muốn **đi từ một sự kiện tiêu biểu trên biểu đồ metrics tới trace tương ứng** để thấy các span, thời gian gọi database, lời gọi HTTP giữa dịch vụ và nguyên nhân một request chậm.

**Exemplar** là dữ liệu gắn với một quan sát/giá trị metrics cụ thể, thường chứa `trace_id` và đôi khi `span_id`. Khi cả pipeline metrics lẫn pipeline tracing đều hỗ trợ, Grafana có thể hiển thị exemplar như một dấu đánh dấu trên biểu đồ và mở trace trong Tempo, Jaeger hoặc backend tương thích. Nhưng việc có Prometheus và Grafana **không tự động đồng nghĩa** sẽ có exemplars hoặc nhấp được trace.

Kết thúc bài, bạn có thể:

1. Phân biệt **metric sample**, **time series labels**, **exemplar labels**, **trace ID**, **span ID**, **span** và **trace**.
2. Giải thích mối liên hệ giữa histogram distribution/quantile và một exemplar là quan sát riêng lẻ; không nhầm exemplar với percentile.
3. Kiểm tra các điều kiện hỗ trợ từ instrumentation, OpenMetrics exposition, scrape, exemplar storage, trace export, backend và Grafana.
4. Đọc một dòng exposition có exemplar, cấu hình Prometheus scrape/lưu trữ và truy vấn `/api/v1/query_exemplars`.
5. Cấu hình liên kết exemplar trong Grafana Prometheus data source tới Tempo/Jaeger bằng **đúng tên label chứa trace ID**.
6. Làm lab tự chứa để thấy exemplar xuất qua OpenMetrics; biết rõ phần nào **chưa thể mở trace** nếu chưa có backend đã nhận cùng trace ID.
7. Chẩn đoán “metric có nhưng exemplar không có”, “exemplar có nhưng không có ngôi sao”, “bấm trace link nhưng not found”, và các sai khác giữa hệ thống có/không hỗ trợ.
8. Áp dụng thực hành an toàn về sampling, nhãn/cardi­nality, bảo mật trace và giới hạn vận hành.

**Phạm vi:** Bài tập trung vào **liên kết metrics → traces bằng exemplar** khi chuỗi công cụ hỗ trợ. Những tính năng như trace-derived metrics, trace → logs, service graph và distributed tracing toàn diện chỉ được nhắc đến ở nơi cần phân biệt; chúng không thay thế exemplar.

## 1. Exemplar là gì?

Xét một histogram HTTP request duration đang được ứng dụng cập nhật:

```text
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 1492
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 1531
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 1540
http_request_duration_seconds_sum{route="/checkout"} 350.8
http_request_duration_seconds_count{route="/checkout"} 1540
```

Những `*_bucket`, `*_sum` và `*_count` là metrics tổng hợp. Nhìn biểu đồ p99, ta thấy vùng trễ tăng, nhưng **không biết request cụ thể nào** đã tạo ra đỉnh đó.

Một exemplar gắn thêm **tham chiếu tới một sự kiện được chọn** vào một quan sát, chẳng hạn:

```text
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 1531 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812 1796551200.125
```

Dòng trên là **ví dụ OpenMetrics exposition**, không phải nội dung bắt buộc mọi client library xuất ra. Phần sau ký hiệu `#` là exemplar:

- `trace_id`: khóa để tìm trace trong tracing backend.
- `span_id`: tham chiếu span cụ thể nếu được công cụ xuất kèm.
- `0.812`: **giá trị quan sát exemplar** (ví dụ request duration 0,812 giây), không phải giá trị bucket counter 1531.
- `1796551200.125`: timestamp exemplar ví dụ, theo giây Unix.
- Các nhãn series thông thường (ví dụ `route`, `le`, `job`, `instance`) vẫn xác định time series; chúng **không biến `trace_id` thành nhãn time series**.

### 1.1. Metrics là thống kê, traces là câu chuyện của một yêu cầu

| Thành phần | Trả lời câu hỏi | Dữ liệu mẫu |
| --- | --- | --- |
| Counter | Tổng sự kiện tích lũy đã được đếm? | `http_requests_total=5000` |
| Histogram | Phân bố độ trễ theo buckets là gì? | `_bucket{le="0.5"}=4200` |
| PromQL `histogram_quantile` | Giá trị p95/p99 **ước tính từ phân bố**? | p99 ≈ 0,82 s |
| Exemplar | Một quan sát đại diện tại thời điểm cụ thể là gì? | duration 0,812 s; trace_id=... |
| Trace | Request cụ thể đi qua những services/spans nào? | Gateway → checkout → payment → database |
| Span | Một thao tác nằm trong trace diễn ra lúc nào, mất bao lâu? | `db.query` = 680 ms |

**Exemplar không phải tất cả requests trong một bucket**. Nó là một **mẫu đại diện/được chọn**, không phải thống kê đầy đủ để tái tạo phân bố. Nhiều requests có thể thuộc cùng bucket nhưng chỉ một số ít có exemplar được giữ lại.

### 1.2. Chỗ quan trọng nhất: exemplar labels không phải metric labels

Một series tiêu chuẩn:

```text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/checkout",
  le="1.0",
  instance="app-a:8081"
}
```

có thể được cập nhật bởi hàng nghìn requests nhưng vẫn là **một time series** với bộ nhãn cố định.

Khi chọn một request có trace ID, thư viện có thể gắn `trace_id` vào **exemplar metadata của observation**, không thêm `trace_id` vào nhãn thường của metric. Do đó, việc dùng exemplar **không nhân cardinality time series theo số trace**; bù lại, exemplars có chi phí riêng cho xuất/thu thập/lưu trữ và bị giới hạn dung lượng.

**Không bao giờ** gắn `trace_id`, `span_id`, `request_id` hoặc `user_id` vào `commonTags`/metric labels để “tự chế” liên kết. Mỗi request có ID riêng có thể làm bùng nổ series count, khiến TSDB, PromQL, alerting và Grafana chậm hoặc quá tải.

### 1.3. Sơ đồ hai pipeline cần gặp nhau tại trace ID

```mermaid
flowchart TD
  A["Ứng dụng được instrument<br/>Counter/Histogram + trace context"] --> B["Endpoint OpenMetrics<br/>exemplar có trace_id/span_id"]
  A --> C["Trace exporter<br/>OTLP / Jaeger / Zipkin"]
  B --> D["Prometheus scrape<br/>exemplar storage được bật"]
  C --> E["Tracing backend<br/>Tempo / Jaeger"]
  D --> F["Grafana Prometheus data source<br/>metrics + exemplars"]
  F --> G["Click exemplar trace_id"]
  G --> H["Grafana tracing data source"]
  H --> E
```

Hai đường dữ liệu phải **khớp trace ID**:

- Metrics đi từ **ứng dụng → OpenMetrics endpoint → Prometheus → Grafana**.
- Traces đi từ **ứng dụng → tracing exporter/collector → backend → Grafana**.

**Prometheus không tự gửi các application traces đến Tempo chỉ vì có exemplar**. Exemplar chứa tham chiếu; trace phải được xuất và lưu bởi pipeline tracing độc lập.

## 2. Khi nào exemplar mang lại giá trị trong truy vấn phân phối?

Một histogram phân phối request duration có thể cho biết p99 tăng từ 300 ms lên 1,2 s trong khoảng vài phút:

```promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

Với **classic histogram**, `rate` tính tốc độ tăng từng bucket, `sum by(le,service,route)` gộp các instances mà vẫn giữ `le`, rồi `histogram_quantile(0.99, ...)` ước tính p99 từ buckets.

Exemplar giúp người vận hành mở **một trace được chọn** gần khoảng tăng độ trễ để điều tra nguyên nhân.

### 2.1. Exemplar không đồng nghĩa trace đúng bằng p99

Giả sử p99 được ước tính 1,2 s, và một exemplar có duration 0,81 s. Điều này **không mâu thuẫn**:

- p99 là thống kê ước lượng từ **phân bố** trong một cửa sổ và nhóm labels.
- Exemplar là **một quan sát** có thể nằm ở bucket khác hoặc thời điểm khác.
- Không phải cứ bật exemplars là công cụ tự chọn chính xác request nằm ở p99.
- Histogram quantile có sai số do cách chia buckets, đặc biệt classic histogram với bucket thưa.

Vì vậy, exemplar là **điểm bắt đầu để đào sâu**, không phải bằng chứng duy nhất về một percentile, một lỗi hoặc một nguyên nhân.

### 2.2. Một số kịch bản phù hợp

| Tình huống trên dashboard | Exemplar giúp gì? | Cần kiểm tra thêm |
| --- | --- | --- |
| p95/p99 latency tăng đột ngột | Mở một trace gần đỉnh để xem span chậm | Trace sampling, số observation được chọn |
| Tỷ lệ HTTP 5xx tăng | Mở trace lỗi nếu metric/instrumentation gắn exemplar | Error status trong trace, lọc metric chính xác |
| Histogram bucket gần ngưỡng SLO tăng | Xem một request cụ thể có duration tương ứng | Không suy rằng exemplar là mọi request vi phạm |
| Độ trễ phụ thuộc database | Từ trace xem db/query spans và downstream calls | Traces đã được export, sampling đủ |
| Sai lệch giữa hai phiên bản deployment | Click exemplar trên route/version đã lọc | Trace có thuộc đúng phiên bản và thời điểm? |
| Memory Gauge cao | Thường không phải mục tiêu exemplar điển hình | Exemplar support của metric type/library khác nhau |

**Không phải mọi metric type đều hỗ trợ exemplar như nhau.** Trong các client libraries và OpenMetrics workflows phổ biến, exemplar thường gắn với Counter/Histogram. Không nên giả định mọi Gauge JVM/process có exemplar clickable.

## 3. Các điều kiện phải đồng thời thỏa mãn

Để từ điểm dữ liệu metrics đi được đến một trace, cần kiểm tra **toàn chuỗi**, không chỉ một plugin.

| Tầng | Điều kiện tối thiểu | Cách xác minh |
| --- | --- | --- |
| Instrumentation | Một Counter/Histogram thực sự gắn exemplar; có trace context | Xem logic meter và span context đang hoạt động |
| Trace export | Trace **được sample và export** tới backend | Tìm trace ID đó trong Tempo/Jaeger |
| Exposition | App xuất OpenMetrics có ký hiệu `# {trace_id=...}` | `curl` với HTTP `Accept: application/openmetrics-text` |
| Scrape | Prometheus scrape đúng endpoint với định dạng hỗ trợ exemplar | Target UP, scrape URL đúng, body từ target |
| Exemplar storage | Prometheus có hỗ trợ và bật lưu exemplar | Cấu hình startup/feature flag, query exemplar API |
| Exemplar API | `/api/v1/query_exemplars` trả exemplar theo metric/time range | Đọc `data[].exemplars[].labels` |
| Grafana metrics | Prometheus data source kết nối được, có exemplar config | Explore Time series bật xem exemplars |
| Grafana traces | Tempo/Jaeger data source kết nối đúng backend | Query trace ID trực tiếp thành công |
| Correlation | Label name và ID format khớp | `trace_id` vs `traceID` vs `traceId`, ID thật |
| Authorization/retention | Người dùng có quyền đọc trace; trace chưa hết TTL | Query trace không bị 403/404 do chính sách |

Nếu thiếu một mắt xích, **metrics có thể vẫn bình thường** nhưng thao tác mở trace không hoạt động. Cụm “khi chuỗi công cụ có hỗ trợ” rất quan trọng: hỗ trợ một thành phần không bảo đảm **toàn pipeline** đã được cấu hình.

### 3.1. Phân biệt bốn mức độ thành công

1. **Metric có dữ liệu:** PromQL query trả series, target `up=1`.
2. **OpenMetrics có exemplar:** body scrape chứa annotation `# {trace_id=...}`.
3. **Prometheus lưu và query được exemplar:** `query_exemplars` trả kết quả theo thời gian/metric thích hợp.
4. **Grafana mở được trace:** Grafana có liên kết tới trace backend, ID được query và trace tồn tại với quyền truy cập phù hợp.

Không ghi nhận “hoàn thành metrics-to-traces” chỉ dựa trên mức 1 hoặc 2.

## 4. Exposition định dạng OpenMetrics và cú pháp exemplar

### 4.1. Dạng minh họa của classic histogram

Một body OpenMetrics có thể chứa các dòng sau (ví dụ rút gọn):

```text
# HELP http_request_duration_seconds Duration of HTTP requests in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 180
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 430
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 455 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812 1796551200.125
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 460
http_request_duration_seconds_sum{route="/checkout"} 97.4
http_request_duration_seconds_count{route="/checkout"} 460
# EOF
```

Đây là **bản minh họa của format**. OpenMetrics còn có các yêu cầu chính thức về nội dung, unit/metadata, naming, escaping, EOF và thứ tự/kiểu dữ liệu; đừng lấy ví dụ rút gọn làm bộ test parser production.

Chú ý:

- Giá trị bucket `455` là **Counter tích lũy tới bucket le=1.0**, không phải duration 455 s.
- Exemplar value `0.812` là **duration của observation gắn exemplar**.
- `trace_id` và `span_id` nằm ở phần exemplar sau `#`, không nằm trong bộ labels `{route,le}` ở trước.
- Exemplar timestamp có thể khác timestamp của một sample được Prometheus scrape; hai timestamps thuộc hai mục đích.
- Ký hiệu `# EOF` là phần kết của OpenMetrics text exposition 1.0, không phải dòng sample.

### 4.2. OpenMetrics và Prometheus text exposition khác nhau

Một endpoint có thể hỗ trợ nhiều media types qua **HTTP content negotiation**. Để xem exemplar, yêu cầu OpenMetrics:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://127.0.0.1:8002/metrics
```

Kiểm tra:

- HTTP status **200**.
- Header `Content-Type` thực tế có giá trị tương thích OpenMetrics.
- Body chứa `# {trace_id="..."}` sau một sample ở loại metric hỗ trợ.
- Body đáp ứng định dạng chứ không chỉ có một dòng “trace_id” trong log.

Ngược lại, yêu cầu định dạng text cũ:

```bash
curl -i \
  -H 'Accept: text/plain; version=0.0.4' \
  http://127.0.0.1:8002/metrics
```

có thể không hiển thị exemplar dù Counter/Histogram vẫn có số liệu. **Không kết luận ứng dụng không hỗ trợ exemplar chỉ vì một lần curl không đặt Accept phù hợp.**

### 4.3. Không phải cứ có `trace_id` trong body là hợp lệ

Sai hướng tiếp cận:

```text
http_request_duration_seconds_bucket{route="/checkout",trace_id="4bf92f3577b34da6a3ce929d0e0e4736",le="1"} 455
```

Nó biến trace ID thành **nhãn metric thường**, gây nguy cơ cardinality cao. Nó không làm cho Grafana mặc nhiên hiểu đây là exemplar.

Đúng hướng tiếp cận: exemplar được client library/serializer hỗ trợ đưa vào **trường exemplar của OpenMetrics**, với trace ID được truy xuất từ span context thực. Không tự tạo từng time series theo trace ID.

### 4.4. Trace ID không phải span ID

Một trace thường bao gồm nhiều spans:

```mermaid
flowchart LR
  T["Trace ID<br/>4bf92f...e4736"] --> S1["Span: HTTP inbound"]
  T --> S2["Span: payment RPC"]
  T --> S3["Span: database query"]
  S1 --> S2
  S2 --> S3
```

- **Trace ID** xác định toàn bộ luồng request phân tán.
- **Span ID** xác định một thao tác cụ thể bên trong trace.
- ID trong exemplar phải cùng cách biểu diễn/propagation mà tracing backend nhận được.

Nhiều backend chấp nhận trace ID dạng hexadecimal tiêu chuẩn (ví dụ 32 ký tự cho 128-bit ID). Độ dài và định dạng có thể thay đổi tùy tracer/backend/legacy integration; không tự biến đổi chữ hoa, padding hay định dạng khi chưa kiểm tra hợp đồng hệ thống.

## 5. Thu thập và lưu trữ exemplar trong Prometheus

Sau khi ứng dụng có OpenMetrics exemplar, Prometheus phải **scrape đúng endpoint** và **bật lưu exemplar**. Metrics được ingest bình thường không bảo đảm exemplar đã được lưu.

### 5.1. Scrape từng instance

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "checkout-a.internal:8081"
          - "checkout-b.internal:8081"
        labels:
          service: checkout
          env: staging
```

Đây là **cấu hình minh họa**. Đường dẫn `/actuator/prometheus` phải thật sự được Spring Boot expose. Hai hostname tượng trưng cho hai instances; cần địa chỉ có thể truy cập từ môi trường Prometheus, không chỉ từ máy lập trình viên. Không scrape một load balancer chung khi cần phân biệt metrics từng JVM.

Prometheus sử dụng HTTP content negotiation để lấy format được target hỗ trợ. Nếu một proxy ép thành `text/plain` cũ hoặc exporter không xuất exemplar, bật storage cũng không tạo ra dữ liệu.

### 5.2. Bật exemplar storage

Tài liệu Prometheus hiện hành mô tả exemplar storage là tính năng **cần feature flag** với các phiên bản tương ứng:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./data \
  --enable-feature=exemplar-storage
```

Đây là **lệnh minh họa shell Unix**. Điều chỉnh đường dẫn, quyền ghi và những flags đã có. Với Docker Compose, thêm flag vào command; với Prometheus Operator, kiểm tra cách cấu hình theo CRD/phiên bản, tránh chỉnh container arguments thủ công rồi bị Operator reconcile.

Không giả định mọi backend Prometheus-compatible như Grafana Mimir, Thanos, dịch vụ managed đều có cùng cờ/tính năng lưu exemplar. Khả năng hỗ trợ phải được xác minh trên **backend thật mà Grafana đang truy vấn**.

### 5.3. Bộ đệm vòng và giới hạn lưu trữ

Prometheus có khối cấu hình:

```yaml
storage:
  exemplars:
    max_exemplars: 100000
```

Đây là fragment ở **cấp root** `prometheus.yml`. Trong tài liệu Prometheus hiện hành, exemplars dùng **bộ đệm vòng trong bộ nhớ** và có giới hạn số entries, mặc định 100000. Khi buffer đầy, exemplar cũ có thể bị thay bằng exemplar mới.

Cần phân biệt ba retention:

- Metric time series: TSDB retention của Prometheus.
- Exemplars: vòng lưu trữ/giới hạn riêng.
- Traces: backend Tempo/Jaeger với retention và sampling riêng.

**Một trace có thể đã bị xóa trong Tempo dù exemplar còn hiện, hoặc exemplar có thể bị evict dù trace vẫn còn.** Tăng `max_exemplars` chỉ làm tăng dung lượng buffer, không làm trace retention dài hơn. Chú ý chi phí RAM trước khi tăng.

### 5.4. Xác minh Prometheus scrape

```bash
promtool check config prometheus.yml
```

Sau khi chạy/reload Prometheus, kiểm tra Targets và:

```promql
up{job="checkout-app"}
scrape_samples_scraped{job="checkout-app"}
```

`up=1` cho biết scrape thành công; `scrape_samples_scraped` đo số sample metrics trong scrape, **không phải số exemplar**. Muốn kiểm tra exemplar, dùng API riêng ở mục sau.

## 6. Query exemplar API và phân biệt với PromQL

Prometheus có endpoint riêng:

```text
GET /api/v1/query_exemplars
POST /api/v1/query_exemplars
```

Nó nhận các tham số `query` (metric selector/PromQL), `start` và `end` (Unix seconds hoặc RFC3339). Khác với `/api/v1/query` và `/api/v1/query_range` trả các samples series, endpoint này trả **exemplars được lưu trong khoảng thời gian**.

### 6.1. Gọi API minh họa

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_exemplar_request_duration_seconds_bucket{job="exemplar-lab"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z'
```

**Thay hai mốc UTC** bằng time range thực sự chứa exemplar đã tạo. Ví dụ response:

```json
{
  "status": "success",
  "data": [
    {
      "seriesLabels": {
        "__name__": "demo_exemplar_request_duration_seconds_bucket",
        "job": "exemplar-lab",
        "instance": "127.0.0.1:8002",
        "route": "/checkout",
        "le": "1.0"
      },
      "exemplars": [
        {
          "labels": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7"
          },
          "value": "0.812",
          "timestamp": 1796551200.125
        }
      ]
    }
  ]
}
```

Đây là **response minh họa**, không phải kết quả đã chạy. `seriesLabels` là nhãn của time series. `exemplars[].labels` là metadata riêng của exemplar. `value` là quan sát riêng được chọn, `timestamp` là thời điểm exemplar.

### 6.2. Response rỗng không nhất thiết là lỗi

Một response `{"status":"success","data":[]}` có thể vì không có exemplar trong khoảng, selector sai, format không hỗ trợ, storage chưa bật, buffer đã evict dữ liệu cũ hoặc một proxy/backend trung gian không hỗ trợ API.

Phân biệt với HTTP 400/422 (tham số hoặc query lỗi), HTTP 401/403 (quyền), 404 (route/backend không hỗ trợ) và 5xx (lỗi server). Đừng sửa instrumentation nếu nguyên nhân là Grafana đang truy vấn nhầm Prometheus endpoint.

### 6.3. Exemplar label không phải PromQL label

Ví dụ sau không tìm exemplar bằng trace ID khi `trace_id` chỉ nằm trong exemplar metadata:

```promql
http_request_duration_seconds_bucket{
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Vì selector PromQL chỉ xét **time series labels**, không xét `exemplars[].labels`.

Ba nơi truy vấn khác nhau:

```text
PromQL metric selector         → time series samples
Prometheus query_exemplars API → exemplar metadata theo metric/time
Tempo/Jaeger Trace ID query    → trace và spans
```

### 6.4. Histogram quantile/recording rule có thể không giữ exemplar

Ví dụ p99 classic histogram:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Không giả định mọi backend và mọi biểu thức aggregate p99 đều có thể trả exemplar giống metric gốc. Khi kiểm tra API, thử **selector gốc của bucket metric** có exemplar:

```promql
http_request_duration_seconds_bucket{route="/checkout"}
```

để tách “không ingest exemplar” khỏi “biểu thức panel không thể gắn exemplar”.

Một recording rule tạo series p99 mới **không tự bảo đảm** exemplar của bucket gốc sẽ được sao chép vào output. Metric samples và exemplar metadata có đường xử lý riêng.

## 7. Cấu hình Grafana mở trace từ exemplar

Grafana cần có **Prometheus data source** kết nối đúng nơi lưu exemplars và **tracing data source** (Tempo/Jaeger) kết nối đúng nơi lưu **cùng trace ID**.

Ví dụ trong cùng Docker Compose network:

```text
Prometheus data source URL: http://prometheus:9090
Tempo data source URL:      http://tempo:3200
```

Những địa chỉ trên chỉ là ví dụ. Nếu Grafana chạy trong container, `localhost` là loopback của chính container Grafana; không tự trỏ tới host/Tempo/Prometheus.

### 7.1. Thiết lập liên kết trong Grafana

Trong phiên bản Grafana có hỗ trợ, mở **Connections → Data sources → Prometheus → Exemplars**:

1. Chọn thêm một **exemplar link**.
2. Bật **Internal link**.
3. Chọn **Data source** là Tempo hoặc Jaeger phù hợp.
4. Ở **Label name**, nhập chính xác label trong exemplar, ví dụ `trace_id`.
5. **URL label** là nhãn hiển thị tùy chọn; nó không đổi tên label dữ liệu.
6. Lưu cấu hình, kiểm tra kết nối và quay lại Explore.

Nếu exporter dùng `traceID` hoặc `traceId` thì phải đặt **Label name** trùng chính xác; đừng nhầm tên hiển thị “Trace” với tên metadata.

Khi dùng **External link**, Grafana có thể dùng URL template và macro `$\{__value.raw\}` để đưa ID vào liên kết. Phải dùng URL format đúng backend và xác nhận quyền truy cập; Internal link thường phù hợp hơn khi đã cấu hình Tempo/Jaeger data source.

### 7.2. Tìm marker và mở trace

1. Mở **Explore** với Prometheus data source.
2. Chạy query metric/histogram liên quan, chọn time range chứa exemplar.
3. Bật hiển thị **Exemplars** nếu phiên bản panel/query editor yêu cầu.
4. Trong đồ thị Time series, tìm ký hiệu exemplar (thường là ngôi sao/điểm nổi bật).
5. Hover để xem labels, observation value và trace ID.
6. Chọn liên kết trace để mở Tempo/Jaeger.
7. Xác nhận trace có spans, service names và timestamp tương ứng.

**Nhìn thấy marker chưa đủ:** chỉ khi backend trả trace đúng ID và người dùng có quyền đọc thì điều hướng metrics → traces mới hoàn tất.

### 7.3. Những khác biệt cần kiểm tra giữa backend/phiên bản

| Thành phần | Vấn đề cần xác nhận |
| --- | --- |
| Grafana OSS/Enterprise/Cloud | Phiên bản hỗ trợ exemplar marker và kiểu panel mong muốn |
| Prometheus data source | Có mục Exemplars và cấu hình link đúng label name |
| Prometheus-compatible backend | Có ingest/store/query exemplar API, không chỉ metrics API |
| Tempo/Jaeger | Truy vấn được trace bằng ID đó |
| Datasource provisioning | Các khóa cấu hình exemplar link đúng plugin schema, UI có thể read-only |
| Permissions | Datasource, tenant và quyền trace query phù hợp |
| Time range | Exemplar và trace cùng nằm trong retention và cửa sổ tìm kiếm |

Không sao chép provisioning YAML giữa các phiên bản Grafana mà chưa kiểm tra tên trường chính xác. Tài liệu UI hiện hành mô tả mục **Label name** để đọc ID từ đối tượng exemplar labels.

## 8. Trace context trong Spring Boot/Micrometer và sampling

Bật Prometheus registry/Actuator chưa đủ: ứng dụng cần **trace context** khi ghi Counter/Histogram, và client library cần hỗ trợ gắn exemplar.

### 8.1. Sampled trace và cùng trace ID

Một request HTTP có thể tạo nhiều spans cùng trace ID:

```mermaid
flowchart TD
  T["Trace ID chung"] --> H["HTTP inbound span"]
  H --> P["Payment RPC span"]
  H --> DB["Database span"]
```

Exemplar thường chứa `trace_id` và có thể chứa `span_id`. Grafana dùng trace ID để mở trace; span ID giúp định vị thao tác cụ thể nếu backend và UI hỗ trợ.

Nhiều integrations chỉ tạo exemplar cho **sampled traces**, bởi một exemplar trỏ tới trace không được lưu sẽ không giúp điều tra. Sampling 10% không bảo đảm mỗi request có exemplar. Nếu Collector/tail sampler drop trace sau khi exemplar được sinh, marker vẫn có thể tồn tại nhưng link trả “trace not found”.

**Không tăng sampling lên 100% trong production chỉ để có thêm marker**. Trong lab có tải nhỏ, có thể tạm tăng sampling với giới hạn rõ rồi đưa về mức thích hợp.

### 8.2. Spring Boot và Micrometer Tracing

Với Spring Boot Actuator:

- Cần Actuator và Prometheus meter registry tương thích.
- Cần Micrometer Tracing (hoặc tracing integration tương ứng) tạo/export trace context.
- Spring Boot/Micrometer có thể cấu hình component `SpanContext` hoặc `SpanContextSupplier` cho Prometheus exemplars khi có tracing.
- Client mới/legacy có API khác nhau; không sao chép constructor `simpleclient` cũ vào client Prometheus mới.
- `management.tracing.exemplars.include` có ảnh hưởng tới chọn sampled traces ở các phiên bản Boot hỗ trợ; tài liệu Spring Boot hiện hành lưu ý giá trị `all` không được hỗ trợ với Prometheus.

Đoạn cấu hình endpoints/sampling minh họa:

```yaml
spring:
  application:
    name: checkout

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  tracing:
    sampling:
      probability: 0.1
```

**Đây chưa phải cấu hình tracing hoàn chỉnh**: cần tracer bridge, exporter và destination OTLP/Zipkin/Tempo đúng phiên bản Spring Boot. Spring Boot 3.x và 4.x có tên starters/properties khác nhau, nên phải đối chiếu tài liệu của bản thực chạy.

### 8.3. Xác minh hai luồng từ ứng dụng

1. Gửi request có trace context đến ứng dụng đang chạy.
2. Kiểm tra app thực sự tạo span và tracing backend nhận trace đó.
3. Yêu cầu OpenMetrics từ `/actuator/prometheus` với header `Accept` phù hợp.
4. Xem `# {trace_id=...}` trên metric hỗ trợ.
5. Xác minh trace ID giống ID trong Tempo/Jaeger.
6. Kiểm tra Prometheus exemplar API.
7. Kiểm tra link Grafana từ exemplar.

Nếu **trace có nhưng metric không có exemplar**: kiểm tra instrumentation, sampled span context, registry và OpenMetrics. Nếu **exemplar có nhưng trace không tìm thấy**: kiểm tra exporter/collector, sampling/retention và quyền truy cập backend.

## 9. Lab từng bước: tạo exemplar qua Python client library

Mục đích lab là **chứng minh exemplar có thể được tạo, xuất qua OpenMetrics và được Prometheus lưu/query**. Phần mở trace thật là **bước có điều kiện**, vì ví dụ tạo trace ID thử nghiệm nhưng **không tự tạo hoặc export một distributed trace**.

**Điều kiện:** Python 3, thư viện `prometheus-client` có hỗ trợ exemplars, Prometheus phù hợp với exemplar storage, cổng 8002 trống, và quyền chỉnh cấu hình Prometheus lab. Không thực hiện trên production để tránh ảnh hưởng đến bảo mật/tải.

### 9.1. Cài Python client trong môi trường thử nghiệm

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
```

Ví dụ kích hoạt này dùng POSIX shell. Trên Windows PowerShell, lệnh kích hoạt môi trường ảo khác; có thể dùng Python hiện đang quản lý dependencies của dự án thay vì copy nguyên đoạn.

### 9.2. Tạo Counter/Histogram gắn exemplar

Tạo file `exemplar_lab.py` trong môi trường lab riêng (file này là **đầu ra bài thực hành do người học tự tạo**, không phải file mà worker hiện tại thay đổi):

```python
import secrets
import time

from prometheus_client import Counter, Histogram, start_http_server

REQUESTS = Counter(
    "demo_exemplar_requests_total",
    "Synthetic checkout requests.",
    ["route"],
)

DURATION = Histogram(
    "demo_exemplar_request_duration_seconds",
    "Synthetic checkout duration, in seconds.",
    ["route"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, float("inf")),
)

def fake_request():
    # Các ID này dùng để minh họa exemplar, KHÔNG phải trace
    # được gửi tới Tempo/Jaeger.
    trace_id = secrets.token_hex(16)  # 128 bit, 32 hex chars
    span_id = secrets.token_hex(8)    # 64 bit, 16 hex chars

    labels = {
        "trace_id": trace_id,
        "span_id": span_id,
    }

    elapsed_seconds = 0.812

    REQUESTS.labels("/checkout").inc(exemplar=labels)
    DURATION.labels("/checkout").observe(
        elapsed_seconds,
        exemplar=labels,
    )

    print(f"event duration={elapsed_seconds}s trace_id={trace_id}")

def main():
    start_http_server(8002, addr="127.0.0.1")
    print("Metrics: http://127.0.0.1:8002/metrics")

    while True:
        fake_request()
        time.sleep(3)

if __name__ == "__main__":
    main()
```

**Giải thích code:**

- `Counter` tăng mỗi lần sự kiện; `Histogram` ghi duration.
- `exemplar=labels` gắn ID vào lần `inc`/`observe` theo API của Python client hỗ trợ exemplars.
- `secrets.token_hex` tạo ID giả hợp format để **kiểm tra serialization và ingest**. Đây **không** phải trace ID của một span đã được export.
- Các nhãn time series ổn định: chỉ có `route="/checkout"`. ID thay đổi liên tục nhưng nằm ở **exemplar metadata**, không thành `route`/`trace_id` metric labels.
- Endpoint chỉ bind loopback host. Prometheus chạy **cùng host/network namespace** có thể scrape; Prometheus trong Docker container hoặc VM khác sẽ cần network topology khác.
- Đoạn code tạo một observation mỗi 3 giây. Exemplar được cập nhật theo sự kiện và có thể chỉ phản ánh exemplar gần nhất được thư viện giữ đến lúc scrape.

Chạy:

```bash
python exemplar_lab.py
```

### 9.3. Kiểm tra OpenMetrics bằng curl

Trong terminal khác:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://127.0.0.1:8002/metrics
```

Tìm:

- `Content-Type` là OpenMetrics.
- Metric `demo_exemplar_requests_total` và histogram `demo_exemplar_request_duration_seconds_bucket`.
- Ký hiệu `# {trace_id="...",span_id="..."}` sau sample Counter/bucket phù hợp.
- `# EOF` cuối body OpenMetrics 1.0.

Ví dụ dòng minh họa:

```text
demo_exemplar_request_duration_seconds_bucket{route="/checkout",le="1.0"} 10.0 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812
```

ID, count và vị trí bucket trong output thật sẽ khác. Client có thể thêm timestamp hoặc dòng metadata. Không kết luận lỗi chỉ vì mẫu không giống nguyên từng ký tự.

Kiểm tra với Prometheus text format cũ:

```bash
curl -i \
  -H 'Accept: text/plain; version=0.0.4' \
  http://127.0.0.1:8002/metrics
```

Có thể thấy metric samples nhưng không thấy exemplar, vì Python client chỉ xuất exemplar ở OpenMetrics format. Đây là **tình huống kiểm chứng content negotiation**, không phải lỗi.

### 9.4. Cấu hình Prometheus scrape và storage

Trong `prometheus.yml` của **môi trường lab**, thêm scrape job:

```yaml
scrape_configs:
  - job_name: exemplar-lab
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8002"]
        labels:
          env: lab
          service: checkout-demo
```

**Đoạn trên là fragment một scrape config.** Nếu `prometheus.yml` đã có `scrape_configs`, chỉ thêm job vào danh sách hiện hữu; không tạo khóa root thứ hai.

Với Prometheus cần exemplar feature flag, dùng:

```text
--enable-feature=exemplar-storage
```

và bảo đảm `storage.exemplars.max_exemplars` không bị đặt 0 nếu muốn giữ dữ liệu.

Kiểm tra cấu hình khi có promtool:

```bash
promtool check config prometheus.yml
```

Khởi động/reload Prometheus theo quy trình lab, xem Targets và:

```promql
up{job="exemplar-lab"}

demo_exemplar_requests_total{job="exemplar-lab"}

rate(demo_exemplar_requests_total{job="exemplar-lab"}[1m])
```

Chỉ cần endpoint hoạt động, những metrics trên có thể xuất bình thường. Nhưng bạn **chưa chứng minh** exemplar đã được lưu.

### 9.5. Query API exemplar đúng khoảng thời gian

Khi đã có nhiều lần scrape, gọi:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_exemplar_request_duration_seconds_bucket{job="exemplar-lab"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z'
```

Đổi `start`/`end` sang khoảng thực tế vừa chạy lab; để tránh lệch múi giờ, dùng timestamp UTC/RFC3339 hoặc Unix seconds chính xác. Nếu API trả `data` có `exemplars[]` cùng `trace_id`, bước **exposer → scrape → storage → query** đã đạt.

**Không gọi lab end-to-end tracing thành công ở đây.** ID tạo bằng `secrets.token_hex` không tương ứng với một trace đã export nên click Grafana sẽ dẫn tới trace không tìm thấy. Điều này **được kỳ vọng** trong lab cơ bản.

### 9.6. Kết quả quan sát kỳ vọng

| Kiểm tra | Kết quả PASS | Khi FAIL cần xem |
| --- | --- | --- |
| HTTP exporter | `200` trên `/metrics` | Process, bind, port, network |
| Accept OpenMetrics | Có `# {trace_id=...}` | Client version, exemplar API, format negotiation |
| Prometheus Targets | `up{job="exemplar-lab"}=1` | Cổng từ network Prometheus, firewall |
| Prometheus query | Có Counter/Histogram samples | Metric name, scraper |
| Query exemplars | Có `exemplars[]` trong time range | Flag/storage, buffer, format, time |
| Grafana marker | Có điểm exemplar trên panel hỗ trợ | Datasource config, query panel/time |
| Mở trace | **Chưa đạt với fake ID** | Cần backend đã lưu trace cùng ID |

### 9.7. Dọn dẹp lab

Khi kết thúc, dừng Python process, gỡ job thử nghiệm khỏi `prometheus.yml` nếu không còn cần, và reload. Các series/exemplars cũ có thể vẫn tồn tại một thời gian theo staleness/retention/buffer; chúng không biến mất ngay chỉ vì process đã dừng.

Không để cổng exporter lab hoặc Grafana/Prometheus API mở ra Internet. Không ghi các trace ID thật vào tài liệu công khai hoặc log chia sẻ nếu ID đó mở đường truy cập dữ liệu nhạy cảm.

## 10. End-to-end thật: dùng span context đã được export

Để **đi từ biểu đồ tới trace thật**, cần thay phần tạo `trace_id` giả của lab bằng **trace context đang hoạt động** của request và bảo đảm trace được gửi đến backend.

### 10.1. Dòng xử lý request có correlation

```mermaid
sequenceDiagram
  participant U as Client
  participant A as Spring Boot app
  participant T as Tracer/Collector
  participant P as Prometheus
  participant G as Grafana
  participant B as Tempo/Jaeger
  U->>A: HTTP /checkout
  A->>A: Tạo/nhận trace context
  A->>A: Ghi duration histogram + exemplar trace_id
  A->>T: Export sampled spans
  T->>B: Lưu trace
  P->>A: GET /actuator/prometheus (OpenMetrics)
  A-->>P: Samples + exemplars
  G->>P: Query metrics và exemplars
  P-->>G: Time series + exemplar ID
  U->>G: Click exemplar
  G->>B: Tìm trace theo ID
  B-->>G: Trace + spans
```

Ở trạng thái này, `trace_id` trong exemplar phải là **ID trace thực** mà backend nhận. Nếu trace sampled ở ứng dụng nhưng bị Collector tail-sampler drop, click vẫn có thể không tìm thấy trace.

### 10.2. Cấu hình Spring Boot theo phiên bản, không trộn starters

Một ứng dụng Spring Boot dùng Micrometer Tracing có thể tự cung cấp span context cho registry Prometheus khi dependencies tương thích. Nhưng các bản phát hành có khác biệt quan trọng:

| Thành phần | Điều cần kiểm tra |
| --- | --- |
| Spring Boot 3.x | Bộ dependencies Micrometer Tracing bridge và OTLP exporter theo tài liệu version 3.x |
| Spring Boot 4.x | Các tracing starters/auto-configuration và properties theo tài liệu version 4.x |
| Prometheus client Micrometer mới | `SpanContext` hỗ trợ exemplar |
| Prometheus legacy simpleclient | `SpanContextSupplier` API khác |
| Sampling | `management.tracing.sampling.probability` hoặc sampler backend đang thực sự dùng |
| Trace exporter | OTLP endpoint/protocol, TLS/auth, collector, tenant |
| Metrics endpoint | OpenMetrics exposition và `/actuator/prometheus` được expose |
| Correlation | Exemplar trace ID trùng với trace query backend |

**Không dùng tên dependency/properties của một Boot version cho version khác** nếu chưa xác minh. Việc có `micrometer-registry-prometheus` mà không có tracer bridge/exporter **không tự tạo** trace có thể mở.

### 10.3. Bước kiểm chứng tối thiểu

1. Dùng một request thử nghiệm có thể tìm được trace trong Tempo/Jaeger theo trace ID.
2. Xác nhận app ghi metric latency/Counter gắn exemplar dựa trên **chính trace context đó**.
3. Trong OpenMetrics response, tìm `trace_id` đã xuất.
4. Trong Prometheus `query_exemplars`, tìm **đúng ID**.
5. Trong Grafana, click marker; kiểm tra trace mở ra có service, route và thời gian phù hợp.
6. Thử một request không sampled và quan sát hành vi thực của instrumentation (thường không có exemplar trỏ trace đó).

Khi cả sáu bước tương ứng đạt, có thể nói **chuỗi metrics-to-traces hoạt động** trong môi trường đang thử. Nếu bước 4 đạt mà bước 5 thất bại, lỗi có thể nằm ở Grafana datasource/link, tracing backend, permissions hoặc retention, không phải Prometheus scrape.

## 11. Dùng exemplars với phân phối/percentiles trong Grafana

### 11.1. Classic histogram latency

Ví dụ ứng dụng xuất metric `http_server_requests_seconds_bucket` (tên cụ thể phụ thuộc Micrometer/Boot và cấu hình):

```promql
histogram_quantile(
  0.95,
  sum by (le, service, uri) (
    rate(
      http_server_requests_seconds_bucket{
        service="checkout",
        uri="/checkout"
      }[5m]
    )
  )
)
```

Cần giữ `le` trong `sum by` cho classic histogram. Đường p95 là **ước tính thống kê từ các bucket rates**; exemplar là **một observation** được attach bởi instrumentation, không mặc định chọn đúng request ở p95.

Một query để kiểm tra buckets thô:

```promql
http_server_requests_seconds_bucket{
  service="checkout",
  uri="/checkout"
}
```

Với API exemplar, hãy thử selector bucket gốc này nếu panel p95 không hiển thị marker. Không phải mọi Grafana backend đều gắn exemplar cho mọi biểu thức aggregation/recording rule.

### 11.2. Native histogram

Nếu app xuất **native histogram**, cách tính p95 có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (service, uri) (
    rate(
      http_server_requests_seconds{
        service="checkout",
        uri="/checkout"
      }[5m]
    )
  )
)
```

Ở đây không cần nhãn `le` vì native histogram chứa cấu trúc buckets bên trong sample. Điều kiện là backend, client library và phiên bản Prometheus hỗ trợ native histogram; nếu metric nguồn chỉ có classic buckets, công thức này không tự hoạt động.

Một số đường đi native histogram/exemplar có giới hạn riêng theo phiên bản và phương thức export. Cần xác minh **API exemplar và Grafana marker** trên backend thật, không suy từ tên metric hoặc việc native histogram query trả p95.

### 11.3. So sánh quantile, exemplar và trace

| Quan sát | Ý nghĩa | Kết luận không nên rút ra |
| --- | --- | --- |
| p95 = 800 ms | 95th percentile ước tính trên cửa sổ | “Mọi exemplar đều 800 ms” |
| Exemplar value = 1,3 s | Một request/observation được chọn mất 1,3 s | “Tất cả requests đều mất 1,3 s” |
| Trace có DB span 900 ms | Một request bị ảnh hưởng lớn bởi DB span | “Chính DB gây toàn bộ p95 tăng” |
| Không có exemplar tại spike | Không có metadata mẫu được lưu/hiển thị ở khoảng đó | “Không có request chậm thật” |
| Nhiều trace sample đều chậm | Có tín hiệu cần điều tra sâu hơn | “Đã chứng minh tỷ lệ chậm toàn dịch vụ” |

**Một trace là bằng chứng định tính của một yêu cầu**, trong khi histogram và error-rate metrics giúp đánh giá tần suất/độ lớn ở quy mô hệ thống. Kết hợp cả hai thay vì dùng một trace để khẳng định nguyên nhân cho mọi request.

## 12. Nếu một mắt xích không hỗ trợ exemplar, nên làm gì?

Chủ đề của bài có điều kiện quan trọng: **“khi chuỗi công cụ có hỗ trợ”**. Trong nhiều môi trường legacy hoặc dùng hệ thống metrics/tracing hỗn hợp, exemplar có thể không đi được hết đường tới Grafana.

### 12.1. Ma trận giải pháp theo điểm giới hạn

| Điểm thiếu hỗ trợ | Hậu quả | Phương án phù hợp |
| --- | --- | --- |
| App/client không xuất exemplar | Metrics có nhưng không có `trace_id` trong OpenMetrics | Nâng cấp instrumentation/client hoặc bổ sung exemplar support ở mức meter |
| App có exemplar nhưng không tạo trace | Có trace ID nhưng backend không lưu trace | Tích hợp tracer/collector hoặc hiểu lab chỉ chứng minh exemplar path |
| Exporter chỉ công bố text 0.0.4 | Không có exemplar trong scrape | Bật OpenMetrics exposition/content negotiation tương thích |
| Prometheus không lưu exemplar | API trả rỗng dù body target có | Kiểm tra phiên bản/feature flag/storage, nâng cấp nếu chính sách cho phép |
| Gateway/remote storage làm mất exemplar | Prometheus nguồn có, backend Grafana không có | Kiểm tra từng hop, query backend trực tiếp và tính năng relay |
| Grafana datasource không hỗ trợ | Không có marker/link | Dùng plugin/backend hỗ trợ hoặc trace search thủ công |
| Trace backend không có dữ liệu | Click link “not found” | Kiểm tra sampling/exporter/collector/retention/auth |
| Trace ID khác chuẩn với backend | Link mở trace sai hoặc không tìm thấy | Thống nhất ID format, label name, tenant và propagation |
| Quy định dữ liệu không cho phép correlation | Bị hạn chế quyền truy cập | Thiết kế RBAC, masking, logging hoặc chỉ cho phép điều tra qua workflow được cấp phép |

**Không chọn giải pháp “thêm trace_id làm label metric”** để bù thiếu exemplar. Đó là một cách làm rất tốn cardinality và có nguy cơ bảo mật.

### 12.2. Trường hợp không có exemplar vẫn có thể điều tra

Ngay cả khi không hỗ trợ exemplar, vẫn có thể:

1. Dùng PromQL metrics để xác định **service, route, HTTP status, thời điểm xảy ra sự cố**.
2. Mở Tempo/Jaeger Explore, tìm traces theo **service/time range/attributes** nếu backend hỗ trợ.
3. Dùng trace ID đã được ghi trong application logs có quyền truy cập, nếu hệ thống có logging correlation an toàn.
4. Đối chiếu với logs tương ứng khi có Loki/ELK và trace ID được lưu đúng cách.

Phương án thay thế này **không phải exemplar linking** và sẽ ít chính xác/thủ công hơn. Cần ghi rõ hạn chế trong runbook thay vì nói hệ thống đã “metrics-to-traces one-click”.

### 12.3. Không nhầm các loại correlation khác nhau

| Tính năng | Hướng đi | Có cần exemplar? |
| --- | --- | --- |
| Exemplar link | **Metrics → trace** từ một observation/trace ID được gắn trên metric | **Có** |
| Trace to metrics | **Trace/span → metrics query** theo service/attributes | Không nhất thiết |
| Trace to logs | **Trace/span → logs** bằng ID/labels | Không nhất thiết |
| Logs to trace | **Log → trace** từ trường trace ID trong log | Không nhất thiết |
| Service graph | Sơ đồ quan hệ services dựa trên traces/metrics | Không nhất thiết |
| Trace-derived metrics | Tạo time series từ spans | Không mặc định tạo exemplar gắn với metric gốc |

Cả hệ thống có “Tempo integration” không có nghĩa đã có Exemplar support. Mỗi luồng có cấu hình, quyền và chi phí riêng.

## 13. Bảo mật, sampling và ảnh hưởng đến cardinality

### 13.1. Exemplar không nhân cardinality metric, nhưng không miễn phí

Metric labels thay đổi theo ID của từng request làm tăng số series. Exemplar labels thì là **metadata bên cạnh sample**, không tạo time series mới cho mỗi ID; đây là mục đích quan trọng của thiết kế.

Tuy nhiên:

- Exemplar serialization và scrape có overhead.
- Prometheus lưu exemplar trong buffer giới hạn, tiêu thụ RAM.
- Tracing backend lưu spans, có ingest/storage/query cost lớn hơn nếu sampling quá cao.
- Click theo trace ID có thể truy cập dữ liệu nhạy cảm về request.
- Việc tăng số requests không tương đương lưu vô hạn exemplars; client/sampler/buffer có thể chỉ chọn một phần.

Chọn sampling và retention phù hợp với tốc độ traffic, mục tiêu điều tra và ngân sách. Tránh tăng 100% sampling trên đường nóng chỉ vì dashboard không có marker đủ dày.

### 13.2. Không đưa dữ liệu nhạy cảm vào exemplar labels

Không gắn những trường sau vào exemplar metadata khi chưa có chính sách bảo mật cho phép:

- `Authorization` header, session token, API key hoặc access token.
- Email, tên người dùng, số điện thoại, thông tin thanh toán/định danh.
- Raw URL chứa ID cá nhân hoặc query string chứa bí mật.
- SQL statement có payload nhạy cảm.
- Stack trace hoặc raw request body có thông tin riêng tư.

Exemplar thường chỉ cần **trace_id** và có thể **span_id**. Những thuộc tính khác nên được điều tra trong backend tracing có RBAC, retention, masking và logging policy phù hợp.

**Trace ID không tự là mật khẩu**, nhưng khả năng tìm trace qua ID có thể tiết lộ request metadata. Bảo vệ API metrics/exemplar và tracing backend theo quyền tối thiểu; không mở public query API nếu không cần.

### 13.3. Kiểm soát tương quan trace và tenant

Trong hệ thống nhiều teams/tenants:

- Prometheus có thể là backend chung cho nhiều clusters/namespaces.
- Tempo/Jaeger có thể tách dữ liệu theo tenant/organization.
- Grafana cần data source đúng tenant và user có quyền.
- Một trace ID đúng nhưng gửi query sai tenant có thể trả “not found”.

Không dùng trace ID một mình để vượt rào quyền truy cập. Khi link lỗi, xác minh datasource mapping và quyền được cấp thay vì tắt auth/TLS.

### 13.4. Điều chỉnh trace sampling phải đo tác động

Có hai chiều:

- **Application/head sampling:** quyết định spans nào được ghi/export ngay khi request bắt đầu.
- **Collector/tail sampling:** có thể giữ/drop traces dựa trên thời lượng, lỗi hoặc attributes sau khi request hoàn thành.

Một exemplar được sinh từ context **trước khi** collector quyết định drop trace có thể trỏ tới một ID không còn tồn tại trong backend. Cần thiết kế chính sách sao cho những exemplar quan trọng có xác suất dẫn tới trace thật đủ cao, hoặc chấp nhận rằng không phải mọi marker đều có trace khả dụng.

Khi giảm sampling, giảm số exemplars trỏ được có thể là hậu quả dự kiến; **không** chứng minh exporter hỏng nếu metrics vẫn tốt.

## 14. Runbook: từ “không thấy ngôi sao” đến “mở trace lỗi”

### 14.1. Chẩn đoán theo từng lớp

| Triệu chứng | Tầng nghi vấn | Hành động đầu tiên |
| --- | --- | --- |
| Histogram/Counter không xuất hiện | Instrumentation/scrape | Kiểm tra meter registry, Actuator exposure và `up` |
| Metric có nhưng curl OpenMetrics không có `# {...}` | App client/tracing | Kiểm tra exemplar API của library, sampled span context |
| curl không ra OpenMetrics dù đã đặt Accept | Exposition/proxy | Xem `Content-Type`, client support và reverse proxy |
| Target UP, OpenMetrics có exemplar nhưng API rỗng | Storage/ingest | Flag, `max_exemplars`, selector/time range |
| API exemplar trả 401/403 | Security | Datasource/API auth và RBAC |
| API trả 404 ở backend khác | Compatibility | Có hỗ trợ `query_exemplars` không? Grafana có trỏ đúng backend? |
| API có exemplars, Grafana không thấy marker | Grafana query/panel | Kiểm tra datasource Exemplars, time range và bật hiển thị |
| Marker có nhưng không có link | Mapping Grafana | `Label name` phải trùng `trace_id`/`traceID` thực |
| Link mở Tempo nhưng trace not found | Trace pipeline | Trace ID có được export, sampled, lưu và còn retention không? |
| Chỉ một số exemplar mở được trace | Sampling/retention/tenant | Phân tích tỷ lệ trace được giữ, collector tail sampling |
| Sau đổi version Boot/Micrometer mất exemplar | Instrumentation compatibility | Kiểm tra client mới/legacy `SpanContext`, OpenMetrics |
| Sau bật remote write Grafana mất exemplar | Transport/backend | Query Prometheus nguồn, so sánh backend đích |
| Một trace ID mở trace khác kỳ vọng | Correlation ID/tenant | Kiểm tra cùng ID, cùng time/tenant, formatter |
| Grafana Time series có gaps | Query step/staleness | Kiểm tra metrics/time range, không tự coi gap là zero |
| p99 tăng nhưng không có exemplar tại đỉnh | Exemplar sampling không bao phủ mọi observation | Tìm traces theo time/route, tăng độ phân giải điều tra |

### 14.2. Thứ tự kiểm tra hiệu quả

**Bước 1 — Metric:** chạy:

```promql
up{job="checkout-app"}

http_request_duration_seconds_count{service="checkout"}
```

Cả hai tên metric/labels chỉ mang tính minh họa; thay bằng tên thực sự của exporter. Nếu metrics không có, sửa instrumentation/scrape trước.

**Bước 2 — Body OpenMetrics:** dùng `curl -i` đặt `Accept`, tìm `Content-Type` và `# {trace_id=...}`. Nếu thiếu, đừng vội chỉnh Grafana.

**Bước 3 — Prometheus exemplar API:** query selector gốc và time range bao trùm sự kiện. Khi trả exemplars, copy **một trace ID** để kiểm tra backend. Đừng dựa trên PromQL ordinary series selector có nhãn trace_id.

**Bước 4 — Backend trace:** mở Tempo/Jaeger bằng trace ID vừa lấy; nếu không thấy, kiểm tra exporter/collector/sampling/tenant/retention.

**Bước 5 — Grafana:** nếu API có exemplar và backend có trace, cấu hình Internal link + đúng Label name rồi bật hiển thị. Như vậy tách được lỗi presentation khỏi lỗi ingest/trace.

### 14.3. Checklist trạng thái khi bàn giao sự cố

Ghi lại những dữ liệu vận hành sau (không cần ghi secrets hoặc full trace payload vào ticket):

- Môi trường, service, metric name, route và thời điểm UTC.
- Prometheus target, `up`, exemplar storage feature status.
- HTTP response content type OpenMetrics hay text cũ.
- `query_exemplars` HTTP status và có/không có exemplar cho time range.
- Grafana datasource version/ID và exemplar label name mapping.
- Trace backend đã được kiểm tra, response tìm trace và quyền truy cập.
- Nghi vấn sampling/retention/tenant.
- Kết luận: lỗi metrics, exemplar export, storage, Grafana link hay trace backend.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Phân biệt label

Một exporter xuất:

```text
http_request_duration_seconds_bucket{route="/pay",le="1.0"} 90 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.7
```

**Hỏi:** `trace_id` có làm số time series tăng theo request không?

**Đáp án:** Trong định dạng exemplar đúng, không. Nó nằm sau `#` như **exemplar metadata**, không trong bộ labels trước sample. Exemplar có chi phí lưu riêng.

### Bài 2 — Có metric nhưng không có exemplar

`up=1`, `histogram_quantile` có p99 nhưng `query_exemplars` trả rỗng.

**Đáp án:** Kiểm tra OpenMetrics exposition từ target trước, rồi storage flag, selector gốc, time range, buffer và backend/Grafana đang trỏ. Không kết luận trace backend lỗi khi chưa xác nhận exemplar được ingest.

### Bài 3 — Có exemplar nhưng link không tìm thấy trace

API trả exemplar chứa `trace_id` nhưng Tempo báo “trace not found”.

**Đáp án:** Kiểm tra trace exporter, collector tail sampling, endpoint/tenant, format ID, thời điểm và retention. Lab tạo ID giả không hề export trace nên link not found là hành vi dự kiến.

### Bài 4 — p99 và exemplar không trùng

p99 của `/checkout` là 1,2 s nhưng exemplar value chỉ 0,8 s.

**Đáp án:** Exemplar là một observation được chọn, không phải percentile chính xác. Histogram quantile là ước lượng từ phân bố. Hai giá trị khác nhau là bình thường.

### Bài 5 — Đổi tên `trace_id` thành `traceID`

Exporter bắt đầu xuất exemplar label `traceID`, Grafana vẫn cấu hình `Label name=trace_id`.

**Đáp án:** Grafana không đọc đúng ID từ metadata để dựng link. Sửa mapping theo label thực, hoặc chuẩn hóa instrumentation; không sửa metric time series labels.

### Bài 6 — Sampling 10%

Mười requests được xử lý nhưng không thấy exemplar trong vài lần scrape. Có phải lỗi không?

**Đáp án:** Không nhất thiết. Chỉ sampled traces thường được gắn exemplar; library có thể chỉ chọn/giữ một exemplar trong thời điểm scrape và buffer có giới hạn. Hãy kiểm tra một request đã xác minh sampled, rồi so luồng metrics và trace.

### Bài 7 — Grafana có Prometheus và Tempo nhưng không có marker

**Đáp án:** Cần kiểm tra exemplar đã được app tạo, xuất qua OpenMetrics, Prometheus lưu/query API, Grafana datasource Exemplars và panel/time range. Chỉ có hai datasources không tự tạo marker.

### Bài 8 — Muốn gắn ID vào `uri` metric label cho tiện

**Đáp án:** Không nên. Một ID duy nhất mỗi request sẽ làm cardinality tăng rất cao. Gắn ID vào **exemplar metadata** khi client hỗ trợ, giữ `uri` là route đã chuẩn hóa.

### Bài 9 — Traces tồn tại nhưng OpenMetrics không có `# {...}`

**Đáp án:** Tracing pipeline chạy nhưng metrics-to-exemplar integration chưa hoạt động. Kiểm tra span context tại thời điểm observe, client/registry hỗ trợ, sampling và format negotiation.

### Bài 10 — Traces 24 giờ, exemplars 1 giờ

User chọn biểu đồ metrics hôm qua và không còn exemplar marker.

**Đáp án:** Exemplar storage buffer/retention riêng, có thể không còn dữ liệu dù metrics/trace còn. Không thể tự suy metrics retention bằng exemplar retention.

### Bài 11 — Dữ liệu qua remote write proxy

Prometheus nguồn có `query_exemplars`, Grafana query backend đích chỉ thấy metrics.

**Đáp án:** Kiểm tra chức năng truyền, lưu và query exemplar ở từng hop/backend, cùng kết nối Grafana. Không giả định remote write metrics tự bảo đảm exemplar được duy trì.

### Bài 12 — Exemplar chứa `trace_id` và `span_id`

Link Grafana yêu cầu chọn field nào cho trace lookup?

**Đáp án:** Thường dùng **trace_id** để mở toàn bộ trace. Span ID chỉ định span trong trace và có thể hỗ trợ điều hướng chuyên biệt nếu tracing datasource/UI cung cấp.

## 16. Checklist nghiệm thu metrics → exemplar → trace

- [ ] Metric phù hợp (Counter/Histogram) có nghĩa và đủ observations.
- [ ] Không đưa `trace_id`, `span_id`, `request_id` vào metric time series labels.
- [ ] Tracing đã được instrument, có sampled span context phù hợp.
- [ ] Trace exporter/collector gửi được trace ID thật vào backend.
- [ ] Exemplar metadata gắn chính trace ID đó khi app ghi observation.
- [ ] Endpoint trả OpenMetrics khi đặt `Accept`, không bị proxy ép về text format cũ.
- [ ] Body có `# {trace_id=...}` trên sample thích hợp.
- [ ] Prometheus scrape đúng từng instance; target `up=1`.
- [ ] Exemplar storage được bật theo phiên bản, buffer phù hợp.
- [ ] `/api/v1/query_exemplars` trả exemplar cho selector/time range đúng.
- [ ] Exemplar ID tìm được trace trong backend Tempo/Jaeger.
- [ ] Grafana Prometheus data source có mục Exemplars và link phù hợp.
- [ ] `Label name` trùng chính xác tên label ID mà exporter công bố.
- [ ] Grafana panel/Explore đã bật hiển thị exemplars ở thời gian đúng.
- [ ] Click marker mở được trace thực, thấy service/spans/time phù hợp.
- [ ] Không coi exemplar observation là p95/p99 hoặc một đại diện thống kê tuyệt đối.
- [ ] Khi không có exemplars, các metrics/alerts vẫn hoạt động và có phương án tìm trace thủ công.
- [ ] Sampling, quotas và buffer được kiểm soát; không tăng 100% tracing vì chỉ thiếu vài marker.
- [ ] RBAC/TLS/tenant/retention được kiểm tra, không mở trace API công khai.
- [ ] Có runbook và owner cho mỗi mắt xích exporter → Prometheus → Grafana → tracing backend.
- [ ] Có ghi rõ hệ thống nào **không** hỗ trợ exemplar để tránh cam kết one-click không đúng.

## 17. Tài liệu tham khảo chính thức

- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): exemplar storage và feature flag.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.exemplars.max_exemplars` và scrape configuration.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): OpenMetrics và exemplar representation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query_exemplars`, các tham số và response structure.
- [Prometheus Python client — Exemplars](https://prometheus.github.io/client_python/instrumenting/exemplars/): `Counter.inc(exemplar=...)`, `Histogram.observe(...,exemplar=...)` và OpenMetrics.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus): `SpanContext`, exemplar metadata và registry.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Prometheus endpoint, exemplar support của Micrometer.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing integration, sampling và export.
- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): exemplar markers, metric-to-trace drill-down.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): Exemplars Internal link, Label name, tracing data source.
- [Grafana — Configure Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): tracing backend connection, query.
- [Grafana Tempo](https://grafana.com/docs/tempo/latest/): traces, spans và metrics-to-traces integrations.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): trường hợp exemplar marker không hiển thị.
