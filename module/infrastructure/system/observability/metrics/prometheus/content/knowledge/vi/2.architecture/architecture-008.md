# Theo dấu một phép đo từ lúc phát sinh đến khi hiển thị trên biểu đồ

## 1. Một phép đo đi qua những đâu?

Giả sử dịch vụ **checkout** vừa hoàn tất một HTTP request. Người vận hành muốn biết tại sao vài giây sau, biểu đồ số request/giây trong Grafana thay đổi. Để trả lời, phải theo được toàn bộ tuyến dữ liệu: sự kiện nghiệp vụ → instrumentation → endpoint metrics → service discovery → scrape → TSDB → truy vấn PromQL → panel Grafana.

Trong kiến trúc Prometheus thông dụng, ứng dụng **không gửi từng request lên Grafana**. Ứng dụng cập nhật bộ đếm hoặc bộ đo. Prometheus chủ động **scrape** trạng thái bộ đo theo chu kỳ, ghi các samples dạng chuỗi thời gian vào TSDB. Grafana yêu cầu Prometheus tính toán và trả về chuỗi dữ liệu dùng cho biểu đồ.

Bài thuộc chương **Kiến trúc** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu là theo dấu một phép đo từ lúc phát sinh đến khi hiển thị, đồng thời gắn mỗi chặng với thiết kế labels, discovery/relabeling, PromQL, recording/alerting rules, lưu trữ TSDB, cardinality và cách điều tra lỗi hiệu năng.

Sau bài học, bạn có thể:

- Kể lại chính xác đường đi của một sự kiện từ ứng dụng tới biểu đồ.
- Phân biệt **sự kiện**, **giá trị của metric**, **sample được scrape** và **điểm tính toán của truy vấn đồ thị**.
- Xác định nơi Prometheus gắn labels và timestamp, và khác biệt giữa target relabeling với metric relabeling.
- Giải thích cách TSDB, PromQL, HTTP API và Grafana tham gia vào hành trình.
- Dựng một lab và kiểm chứng từng chặng, từ endpoint `/metrics` tới panel.
- Tìm được vị trí xảy ra lỗi khi dashboard trống, kết quả sai hoặc truy vấn chậm.

## 2. Sơ đồ kiến trúc tổng thể

~~~mermaid
flowchart LR
    E["Sự kiện: checkout hoàn tất"] --> I["Instrumentation: tăng Counter / ghi Histogram"]
    I --> X["Ứng dụng /metrics"]
    SD["Service discovery"] --> TR["Target relabeling"]
    TR --> T["Danh sách scrape targets"]
    T --> P["Prometheus scraper"]
    P -->|"HTTP GET /metrics"| X
    X -->|"Exposition response"| P
    P --> MR["Gắn target labels, metric relabeling"]
    MR --> TS[("TSDB: head + WAL + blocks")]
    TS --> Q["PromQL engine / HTTP API"]
    G["Grafana panel"] -->|"Query / query_range"| Q
    Q -->|"Time series query results"| G
    TS --> R["Recording và alerting rules"]
    R -->|"Recording samples"| TS
    R -->|"Alerts"| AM["Alertmanager"]
    AM --> N["Email / chat / on-call"]
~~~

**Đọc đúng chiều:** Prometheus khởi tạo kết nối tới `/metrics`, ứng dụng trả lời bằng metrics. Grafana khởi tạo truy vấn tới Prometheus, rồi nhận kết quả đã tính. Alertmanager **không nằm trên đường đi trực tiếp tới biểu đồ**; nó nhận alerts khi alerting rules của Prometheus thỏa điều kiện.

| Chặng | Thành phần | Công việc |
| --- | --- | --- |
| 1 | Ứng dụng/client library | Chuyển sự kiện thành cập nhật Counter, Gauge, Histogram... |
| 2 | Endpoint hoặc exporter | Công bố số liệu theo định dạng Prometheus để được scrape |
| 3 | Discovery và target relabeling | Xác định đúng target, địa chỉ và nhãn trước khi scrape |
| 4 | Prometheus scraper | Nhận snapshot metrics, gắn timestamp và labels |
| 5 | Metric relabeling và TSDB | Lọc/chỉnh samples rồi lưu lịch sử time series |
| 6 | PromQL và HTTP API | Đọc dữ liệu lịch sử, tính tốc độ/phân vị/tổng hợp |
| 7 | Grafana | Truy vấn và biến kết quả thành biểu đồ có trục thời gian |

**Một request ≠ một sample Prometheus.** Nếu metric là Counter tổng requests, mỗi request chỉ làm tăng Counter trong ứng dụng. Một lần scrape thu một **giá trị tích lũy hiện tại** có thể đã bao gồm hàng trăm request kể từ lần scrape trước.

## 3. Chặng 1 — Từ sự kiện nghiệp vụ tới instrumentation

### 3.1. Biểu diễn traffic và latency bằng metric

Để đo API checkout, ứng dụng có thể công bố:

- Counter `checkout_requests_total`: số request đã hoàn thành, phân loại theo `code`.
- Histogram `checkout_duration_seconds`: phân phối thời gian xử lý request, tính bằng giây.
- Gauge `checkout_requests_in_flight` nếu cần biết số request đang xử lý (khác với Counter).

Ví dụ Python instrumentation:

~~~python
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "checkout_requests",
    "Total completed checkout requests.",
    ["route", "code"],
)

DURATION = Histogram(
    "checkout_duration_seconds",
    "Duration of completed checkout requests in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, float("inf")),
)

def record_checkout(status_code: int, seconds: float) -> None:
    REQUESTS.labels(route="/checkout", code=str(status_code)).inc()
    DURATION.labels(route="/checkout").observe(seconds)
~~~

Client library Python khi tạo `Counter("checkout_requests", ...)` sẽ xuất metric `checkout_requests_total`. Histogram classic xuất nhiều series `_bucket`, `_sum`, `_count`.

**Thời điểm cập nhật quan trọng:** nếu nghiệp vụ muốn đếm request **đã hoàn tất**, chỉ tăng Counter sau khi có kết quả cuối cùng. Đếm ở đầu request có thể hợp lệ nhưng nghĩa là request **đã bắt đầu**. Không dùng chung tên metric cho hai ngữ nghĩa khác nhau.

### 3.2. Một sự kiện không nhất thiết có timestamp riêng trong metrics

Giả sử trước request mới, Counter `checkout_requests_total{route="/checkout",code="200"}` có giá trị 101. Khi request xử lý thành công lúc 10:00:07 UTC, bộ đếm tăng lên 102. Prometheus chỉ scrape lúc 10:00:00 và 10:00:15.

~~~text
UTC:
10:00:00          10:00:07                    10:00:15
    |                 |                           |
 Prometheus       Request 200                 Prometheus
 scrape           Counter: 101 → 102          scrape
 value=101                                    value=106
    |                                             |
    +--- có thêm các request khác giữa hai mốc ---+
~~~

Prometheus nhìn thấy **101 và 106**, không nhất thiết có sample bằng 102 lúc 10:00:07. Khi một panel thể hiện `rate(checkout_requests_total[5m])`, mỗi điểm là ước tính tốc độ từ nhiều samples. Nếu cần truy vết riêng một request, hãy dùng logs/traces và correlation ID; không đưa `request_id` thành Prometheus label vì sẽ tạo quá nhiều series.

## 4. Chặng 2 — Endpoint `/metrics` công bố ảnh chụp trạng thái

Ứng dụng có instrumentation phục vụ metrics trực tiếp qua một HTTP endpoint. Nếu nguồn không có endpoint Prometheus (ví dụ hệ điều hành, database hoặc thiết bị mạng), **exporter** đọc nguồn đặc thù rồi công bố dữ liệu có thể scrape.

Phản hồi text exposition có thể trông như sau:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/checkout",code="200"} 106.0
checkout_requests_total{route="/checkout",code="500"} 3.0

# HELP checkout_duration_seconds Checkout request duration in seconds.
# TYPE checkout_duration_seconds histogram
checkout_duration_seconds_bucket{route="/checkout",le="0.05"} 42
checkout_duration_seconds_bucket{route="/checkout",le="0.1"} 79
checkout_duration_seconds_bucket{route="/checkout",le="0.25"} 105
checkout_duration_seconds_bucket{route="/checkout",le="0.5"} 108
checkout_duration_seconds_bucket{route="/checkout",le="1.0"} 109
checkout_duration_seconds_bucket{route="/checkout",le="+Inf"} 109
checkout_duration_seconds_sum{route="/checkout"} 12.9
checkout_duration_seconds_count{route="/checkout"} 109
~~~

Con số chỉ để minh họa; 106 request HTTP 200 và 3 request HTTP 500 cho tổng 109 quan sát độ trễ. Với classic histogram, các bucket **cộng dồn theo ngưỡng** `le`; không cộng các buckets để đếm tổng số request.

Các dòng `HELP` và `TYPE` mang metadata; dữ liệu là **metric name + labels + value**. Endpoint thông dụng **không ghi timestamp tường minh**: Prometheus tự gắn thời điểm scrape. Một số nguồn có timestamp riêng, cần xét định dạng và cấu hình như `honor_timestamps`.

Endpoint `/metrics` không phải lịch sử 24 giờ: nó thường trình bày giá trị **hiện tại** của bộ đo. Muốn xem giá trị tuần trước phải truy vấn dữ liệu Prometheus đã lưu.

## 5. Chặng 3 — Service discovery và relabeling chọn nơi scrape

Prometheus cần biết địa chỉ các endpoint. Trong hệ thống cố định, có thể dùng `static_configs`. Trong hệ thống biến động, có thể dùng Kubernetes/cloud/file-based discovery để Prometheus theo kịp việc thêm/xóa targets.

Ví dụ `prometheus.yml` dành cho lab:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "checkout"
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets: ["sample-app:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

Prometheus sẽ định kỳ gửi HTTP GET tới `http://sample-app:8000/metrics`. Target hostname phải phân giải được **từ môi trường chạy Prometheus**. Trong Docker Compose, hostname service có thể phân giải qua mạng nội bộ.

### 5.1. Target relabeling và metric relabeling khác nhau

**Target relabeling** áp dụng **trước HTTP scrape**. Nó có thể giữ/bỏ targets, thay địa chỉ hoặc gán nhãn từ metadata discovery. Các nhãn tạm như `__address__` hoặc `__meta_kubernetes_*` thường xuất hiện trong giai đoạn này khi dùng Kubernetes service discovery.

**Metric relabeling** áp dụng **sau khi dữ liệu được tải/parse, trước khi lưu**. Nó giúp bỏ các samples không cần thiết hoặc chuẩn hóa labels, nhưng **không tiết kiệm được chi phí HTTP scrape** vì endpoint đã được truy cập.

Ví dụ drop một họ metric trong job (mẫu cấu hình độc lập; khi áp dụng thật hãy ghép vào job tương ứng):

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["sample-app:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "demo_debug_.*"
        action: drop
~~~

| Đặc điểm | Target relabeling | Metric relabeling |
| --- | --- | --- |
| Chạy khi nào? | Trước scrape | Sau scrape, trước ghi TSDB |
| Quyết định gì? | Địa chỉ, nhãn, giữ/bỏ target | Nhãn metric, giữ/bỏ sample |
| Giảm tải bằng cách nào? | Có thể không scrape target bị bỏ | Giảm series lưu, nhưng vẫn tải endpoint |
| Ví dụ | Chỉ scrape các Pod có annotation phù hợp | Loại metric `demo_debug_*` |

### 5.2. Nhãn của series được tạo từ hai nguồn

Ứng dụng công bố:

~~~text
checkout_requests_total{route="/checkout",code="200"} 106
~~~

Khi lưu, Prometheus có thể gắn thêm target labels:

~~~text
checkout_requests_total{
  route="/checkout",
  code="200",
  job="checkout",
  instance="sample-app:8000",
  service="checkout",
  environment="lab"
}
~~~

`route` và `code` do ứng dụng đặt; `job` và `instance` do scrape config tạo; `service` và `environment` trong ví dụ đến từ `static_configs`. **Tên metric + toàn bộ labels** xác định một time series. Nếu Pod mới có nhãn `instance` khác, dữ liệu có thể xuất hiện thành **series mới**. Trường hợp nhãn ứng dụng trùng target label phải kiểm tra chính sách như `honor_labels`.

## 6. Chặng 4 — Scrape, timestamp, sample và staleness

Trong mỗi chu kỳ, scraper gửi HTTP request, nhận exposition, kiểm tra dữ liệu, gắn labels và timestamp, rồi đẩy samples hợp lệ vào TSDB. Một sample float điển hình có thể được mô tả bằng:

~~~text
Series: checkout_requests_total{job="checkout",instance="sample-app:8000",
                                service="checkout",route="/checkout",code="200"}
Sample: (2026-12-06T10:00:15Z, 106.0)
~~~

**Sample timestamp** thường là thời điểm scrape khi exporter không cung cấp timestamp; đó **không nhất thiết là thời điểm request nghiệp vụ xảy ra**. TSDB dùng timestamps dạng Unix milliseconds nội bộ, trong khi Prometheus HTTP query API biểu diễn Unix timestamps theo giây. Không nhầm hai đơn vị này.

### 6.1. `up` trả lời điều gì?

Prometheus sinh `up{job="checkout",instance="sample-app:8000"}`:

- `up = 1`: lần scrape target thành công.
- `up = 0`: lần scrape target được theo dõi thất bại do timeout, mạng, DNS, auth, TLS, HTTP error...

`up = 1` **không đảm bảo** ứng dụng không có lỗi nghiệp vụ (HTTP 500 vẫn có thể xảy ra). `up = 0` cũng không phải việc Prometheus tự tạo một sample `0` cho mọi Counter của ứng dụng.

Nếu target **biến mất khỏi service discovery**, series `up` của nó có thể ngừng xuất hiện thay vì luôn có giá trị 0. Muốn phát hiện “dịch vụ không còn target nào” cần biết số targets mong đợi và có thể dùng điều kiện hiện diện như `absent()`, `absent_over_time()` cùng nguồn thông tin discovery phù hợp.

### 6.2. Khoảng cách giữa các samples không luôn bằng interval

`scrape_interval: 15s` là lịch scrape mong muốn; vẫn có jitter, lỗi scrape, độ trễ hoặc timeout. Prometheus dùng cơ chế **staleness** và khoảng **lookback mặc định khoảng 5 phút** cho instant-vector selectors (có thể cấu hình) để không giữ giá trị cũ vô hạn. Staleness marker có thể làm một series không còn xuất hiện ở instant query ngay cả khi samples lịch sử còn trong TSDB.

| Tình huống | Diễn giải |
| --- | --- |
| Counter `106 → 106` giữa hai scrape | Có samples mới, giá trị không tăng |
| Không có sample mới của Counter | Có thể scraper thất bại, metric biến mất hoặc bị drop; **không** suy ra value = 0 |
| `up = 0` | Scrape thất bại, cần kiểm tra target |
| Target bị discovery xóa | Series có thể trở thành stale và biến mất trong instant query |
| Grafana `No data` | Cần kiểm tra data source, query, thời gian và nguồn dữ liệu |

Không nên tự lấp mọi khoảng trống bằng `0`, vì có thể làm lỗi thu thập trông giống không có traffic.

## 7. Chặng 5 — TSDB lưu samples thành chuỗi thời gian

Một time series gồm một metric name và bộ labels cố định, đi kèm nhiều samples theo thời gian:

| UTC | Giá trị `checkout_requests_total{...code="200"}` |
| --- | ---: |
| 10:00:00 | 101 |
| 10:00:15 | 106 |
| 10:00:30 | 111 |
| 10:00:45 | 118 |

Prometheus local TSDB giữ dữ liệu đang ghi trong **head**, sử dụng **WAL** (write-ahead log) hỗ trợ phục hồi và quản lý các **data blocks** trên đĩa theo cơ chế compaction/retention. Cách tổ chức này cho phép truy vấn cả dữ liệu gần đây và dữ liệu lịch sử trong thời hạn còn được giữ.

~~~mermaid
flowchart LR
    A["Samples hợp lệ"] --> H["Head / in-memory series"]
    A --> W["WAL cho phục hồi"]
    H --> B["TSDB blocks"]
    B --> C["Compaction / retention"]
    H --> Q["PromQL đọc dữ liệu gần"]
    B --> Q
~~~

Sơ đồ giản lược cơ chế nội bộ. **Grafana không tự quyết định retention metrics**. Nếu Prometheus cục bộ chỉ giữ dữ liệu trong một thời hạn nhất định, dashboard không thể truy vấn dữ liệu đã bị retention xóa. Khi cần lâu dài hoặc qua nhiều cụm, có thể bổ sung remote write/backend lưu trữ dài hạn; đây là nhánh mở rộng, không bắt buộc cho một Prometheus đơn lẻ.

### 7.1. Cardinality quyết định chi phí không chỉ ở ứng dụng

Giả sử một Counter được gắn labels:

- 20 `instance`.
- 50 `route` chuẩn hóa.
- 5 nhóm `code`.

Số tổ hợp tối đa là **20 × 50 × 5 = 5.000 series** cho một tên metric khi tất cả tổ hợp thực sự tồn tại. Scrape mỗi 15 giây tương đương khoảng **20.000 samples/phút** cho tập series đó nếu chúng liên tục được công bố, chưa tính các metrics khác, metadata, churn và overhead.

Thêm `user_id`, `request_id` hoặc đường dẫn chứa ID động vào labels có thể làm số series tăng đột biến. Những dữ liệu mang danh tính từng request nên lưu ở logs/traces; Prometheus thích hợp để tổng hợp theo labels có số giá trị kiểm soát được như `service`, `environment`, `route` chuẩn hóa và `code`.

## 8. Chặng 6 — PromQL tính từ samples ra tốc độ

Panel requests/second cần tốc độ từ Counter, thay vì raw giá trị tích lũy:

~~~promql
sum by (service) (
  rate(checkout_requests_total{route="/checkout"}[5m])
)
~~~

Giải thích từng lớp:

1. Selector `checkout_requests_total{route="/checkout"}[5m]` đọc các float samples trong **cửa sổ 5 phút** của mỗi series phù hợp.
2. `rate(...[5m])` xử lý Counter resets phát hiện được, tính tốc độ tăng trung bình mỗi giây và có ngoại suy ở biên.
3. `sum by (service)(...)` cộng kết quả tốc độ theo service, qua nhiều instances và status codes.
4. Kết quả là **instant vector** các giá trị float, đơn vị `requests/second`.

**Luôn tính `rate()` trên từng series trước rồi `sum()`:** các instances có thể restart ở những thời điểm khác nhau; cộng raw Counters trước sẽ làm mất khả năng xử lý reset riêng.

Một thời điểm biểu đồ có thể hiển thị **1,4 req/s**, dù ứng dụng chưa bao giờ trực tiếp xuất giá trị `1.4` ở `/metrics`. Giá trị ấy là **kết quả tính toán** từ nhiều Counter samples. `rate()` có thể không trả kết quả khi cửa sổ không đủ hai samples, cần chọn range hợp lý với `scrape_interval`.

### 8.1. Nếu phép đo là Histogram

Classic histogram xuất những Counter series `_bucket{le="..."}`, `_count` và `_sum`. Muốn p95 request latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

`rate()` tính tốc độ tăng từng bucket; `sum by (le, service)` tổng hợp qua instances nhưng giữ ranh giới bucket; `histogram_quantile()` ước lượng phân vị 95. Kết quả là thời gian, thường theo **giây**. Không cộng trực tiếp các bucket vì chúng cộng dồn theo ngưỡng.

Nếu ứng dụng thực sự xuất **native histogram**, giá trị sample là cấu trúc histogram, không phải chuỗi float buckets. Khi được hỗ trợ, truy vấn có thể có dạng `histogram_quantile(0.95, sum by (service)(rate(checkout_duration_seconds[5m])))`. Chỉ chọn công thức đúng với loại metric đã được ingest.

### 8.2. Instant query, range query và điểm biểu đồ

Gọi API instant query trên Prometheus local:

~~~bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(checkout_requests_total[5m]))'
~~~

Phản hồi minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"service": "checkout"},
        "value": [1700000000, "1.4"]
      }
    ]
  }
}
~~~

Đối với float samples, `value` gồm `[Unix timestamp theo giây, giá trị số ở dạng chuỗi]`. Timestamp và value này **chỉ để minh họa**, không phải kết quả đo hiện tại.

Với biểu đồ, Grafana thường gửi **range query** đến `/api/v1/query_range`. Prometheus đánh giá cùng biểu thức PromQL ở nhiều mốc `step` rồi trả dữ liệu dạng `matrix`. Những điểm trả về **không đồng nhất với raw samples ở các lần scrape**, nhất là khi query có `rate()` hoặc `histogram_quantile()`.

| Thời điểm đánh giá | Biểu thức PromQL | Giá trị giả lập |
| --- | --- | ---: |
| 10:05:00 | `sum(rate(checkout_requests_total[5m]))` | 1,2 req/s |
| 10:05:30 | Cùng biểu thức tại step khác | 1,4 req/s |
| 10:06:00 | Cùng biểu thức tại step khác | 1,1 req/s |

### 8.3. Recording và alerting rules là nhánh sử dụng dữ liệu

Recording rule có thể tính sẵn tốc độ:

~~~yaml
groups:
  - name: checkout-metrics
    interval: 30s
    rules:
      - record: "service:checkout_requests:rate5m"
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

Prometheus ghi kết quả rule thành **series mới**. Grafana có thể truy vấn trực tiếp `service:checkout_requests:rate5m` khi nhiều panel cần cùng tính toán. Recording rule tốn thêm chi phí đánh giá/lưu trữ, vì vậy chỉ nên dùng cho truy vấn có giá trị tái sử dụng.

Alerting rule cũng dùng PromQL nhưng sinh alert khi điều kiện đúng đủ lâu. Alert được Prometheus gửi đến **Alertmanager**, nơi group, route, silence và gửi notifications. Alertmanager **không truy cập raw samples để tính PromQL**, và không cần tham gia trực tiếp vào hành trình vẽ biểu đồ.

## 9. Chặng 7 — Grafana vẽ đường từ kết quả PromQL

Khi người dùng mở dashboard, Grafana gửi yêu cầu tới Prometheus data source:

1. Người dùng chọn **time range**, ví dụ “Last 1 hour”, cùng tần suất refresh.
2. Panel có query `sum by (service)(rate(checkout_requests_total[5m]))`.
3. Grafana gửi HTTP API query với `start`, `end`, `step` phù hợp cho biểu đồ.
4. Prometheus đọc TSDB và đánh giá PromQL tại từng step.
5. Grafana nhận timestamps + values, vẽ time-series line, đặt đơn vị `req/s` và legend theo `service`.

~~~mermaid
sequenceDiagram
    participant G as Grafana
    participant P as Prometheus HTTP API
    participant T as TSDB
    G->>P: query_range(PromQL, start, end, step)
    loop Mỗi thời điểm đánh giá
      P->>T: Lấy các samples trong cửa sổ PromQL
      T-->>P: Các samples phù hợp
      Note over P: Tính rate và sum
    end
    P-->>G: Matrix: timestamps và values
    Note over G: Vẽ biểu đồ với đơn vị req/s
~~~

Nếu Grafana chạy **trong container Docker Compose cùng mạng** với Prometheus, URL data source thường là `http://prometheus:9090`. `http://localhost:9090` **bên trong container Grafana** lại trỏ tới **chính container Grafana**, dù URL đó có thể hoạt động trên trình duyệt máy host.

### 9.1. Những gì tác động đến hình dạng đường

| Yếu tố | Vì sao quan trọng? |
| --- | --- |
| `scrape_interval` | Quyết định nhịp lấy mẫu đầu vào, không bảo đảm samples luôn cách đều |
| PromQL `[5m]` | Quyết định cửa sổ lịch sử dùng để tính mỗi giá trị |
| `step` / panel resolution | Quyết định mốc thời gian của các điểm tính toán trả về |
| Grouping labels | `sum by (service)` tạo các đường theo service, thay vì theo instance/code |
| Refresh | Quyết định khi nào Grafana lấy kết quả mới |
| Retention | Xác định dữ liệu cũ còn tồn tại để truy vấn hay không |

Thời gian từ sự kiện thật tới lúc người dùng thấy đường cập nhật phụ thuộc vào scrape, xử lý truy vấn, step và refresh; **không có độ trễ cố định chung** cho mọi kiến trúc.

## 10. Lab đầu-cuối: Python → Prometheus → Grafana

Lab dùng Docker Compose để tái hiện toàn tuyến. Cần Docker, Docker Compose và kết nối mạng để tải images/dependencies. Tạo **ba file chỉ trong một thư mục lab riêng** theo ví dụ dưới đây; không cần tạo file khác trong module học.

### 10.1. File `app.py`

~~~python
import random
import time
from prometheus_client import Counter, Histogram, start_http_server

REQUESTS = Counter(
    "checkout_requests",
    "Completed checkout requests.",
    ["route", "code"],
)
DURATION = Histogram(
    "checkout_duration_seconds",
    "Checkout request processing duration in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, float("inf")),
)

REQUESTS.labels(route="/checkout", code="200")
REQUESTS.labels(route="/checkout", code="500")
DURATION.labels(route="/checkout")

start_http_server(8000, addr="0.0.0.0")

while True:
    start = time.monotonic()
    time.sleep(random.uniform(0.02, 0.3))
    seconds = time.monotonic() - start
    code = "500" if random.random() < 0.08 else "200"
    DURATION.labels(route="/checkout").observe(seconds)
    REQUESTS.labels(route="/checkout", code=code).inc()
    time.sleep(0.4)
~~~

Ứng dụng mô phỏng request và có xác suất 8% phát sinh mã 500. Những số liệu này chỉ dành cho lab, không phải SLI production.

### 10.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "checkout"
    static_configs:
      - targets: ["sample-app:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

### 10.3. File `compose.yaml`

~~~yaml
services:
  sample-app:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_PASSWORD: "change-this-local-lab-password"
    volumes:
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  prometheus-data:
  grafana-data:
~~~

Các cổng được bind `127.0.0.1` cho lab tại máy cá nhân. **Đổi mật khẩu ngay** nếu sử dụng cấu hình này; không đưa mật khẩu ví dụ vào production. Khi triển khai thật nên pin image/dependency versions đã kiểm thử, quản lý secrets, bảo vệ endpoints và cấu hình giới hạn tài nguyên. Lệnh `pip install` khi container khởi chạy chỉ nhằm đơn giản hóa lab; production nên build image chứa dependencies cố định.

Khởi động từ thư mục chứa ba file:

~~~bash
docker compose up -d
docker compose ps
~~~

### 10.4. Kiểm chứng từng chặng

| Điểm kiểm tra | Cách làm | Kết quả mong đợi |
| --- | --- | --- |
| Ứng dụng instrument | Mở `http://localhost:8000/metrics` | Có `checkout_requests_total` và các `checkout_duration_seconds_bucket` |
| Scrape targets | Mở `http://localhost:9090/targets` | Jobs `prometheus`, `checkout` chuyển `UP` sau khi services sẵn sàng |
| Nhãn đã gắn | Query `checkout_requests_total` | Thấy `job`, `instance`, `service`, `environment`, `route`, `code` |
| Timestamp | Query `timestamp(checkout_requests_total)` | Unix timestamp của sample được chọn, tính theo giây |
| Counter | Query `checkout_requests_total` | Giá trị tăng dần theo hoạt động mô phỏng |
| Tốc độ | Query `sum by (service)(rate(checkout_requests_total[5m]))` | Request/giây sau khi có đủ samples |
| Histogram | Query `histogram_quantile(0.95, sum by (le,service)(rate(checkout_duration_seconds_bucket[5m])))` | Giá trị p95 độ trễ tính bằng giây |
| Grafana data source | Mở `http://localhost:3000`; đăng nhập admin và thêm Prometheus URL `http://prometheus:9090` | Kiểm tra kết nối thành công |
| Grafana panel | Tạo Time series panel dùng query tốc độ | Có đường req/s theo service, cập nhật sau refresh |

Nếu `rate()` chưa có dữ liệu ngay khi mới chạy, hãy đợi có ít nhất hai samples trong cửa sổ, kiểm tra `/targets`, tên metric/labels và khoảng dashboard. Đầu tiên nên xác minh raw Counter để phân biệt lỗi scrape với lỗi tính toán.

Kết thúc lab:

~~~bash
docker compose down
~~~

Lệnh trên không xóa các named volumes mặc định, vì vậy dữ liệu TSDB và Grafana có thể còn để thực hành lại.

## 11. Khi biểu đồ trống hoặc sai: lần ngược đường đi dữ liệu

Điều tra theo các lớp, từ **hiển thị** về **nguồn phát**, cho đến khi tìm được chặng đầu tiên sai:

| Dấu hiệu | Nơi kiểm tra trước | Nguyên nhân cần xem |
| --- | --- | --- |
| Grafana không kết nối Prometheus | Grafana data source URL, DNS và network giữa containers | Dùng sai `localhost`, cổng, auth, service không chạy |
| Data source kết nối nhưng panel `No data` | Chạy nguyên PromQL trong Prometheus UI | Sai metric name/labels, khoảng thời gian, step, thiếu mẫu |
| Prometheus không thấy metric | `/targets`, rồi truy cập `/metrics` | Job không có target, endpoint sai, metric chưa được instrument |
| `up = 0` | Trang target details, mạng, timeout, TLS, auth | Endpoint unreachable hoặc trả lỗi |
| `up = 1` nhưng một metric biến mất | Exposition tại `/metrics`, metric relabeling | Labelset chưa tạo, exporter không phát, sample bị lọc |
| Tốc độ giật hoặc rỗng | Raw Counter, `scrape_interval`, range của `rate()` | Không đủ samples, scrape chập chờn, Counter reset |
| Counter đột ngột giảm | Restart, raw series theo instance | Dùng `rate()`/`resets()`, xem nhãn có đổi không |
| Số đường tăng đột biến | Labels và `group by` | Nhãn động như request ID, route chưa chuẩn hóa |
| CPU/RAM Prometheus cao | Số series, tần suất ingest, truy vấn tốn kém | Kiểm tra `prometheus_tsdb_head_series`, cardinality, rules |
| Không còn dữ liệu quá khứ | Retention, disk, volume/backend | Dữ liệu đã bị xóa hoặc volume bị thay |

**Ba nhóm lỗi khác nhau:**

1. **Không phát ra:** instrumentation/exporter chưa tạo metric.
2. **Không thu/lưu được:** discovery, relabeling, scrape hoặc TSDB có vấn đề.
3. **Không truy vấn/hiển thị đúng:** PromQL, nhãn, API, Grafana, time range hoặc step.

Không thay mọi giá trị `No data` bằng 0 vì có thể che dấu lỗi giám sát. Không gắn `request_id` làm label để tìm “đúng request”; dùng logging/tracing cho điều tra cấp từng request.

## 12. Câu hỏi tự kiểm tra

1. Request checkout hoàn tất lúc 10:00:07, trong khi Prometheus scrape lúc 10:00:00 và 10:00:15. Vì sao không nhất thiết có một sample lúc 10:00:07?
2. Phân biệt value `106` trong `/metrics` với giá trị `1.4 req/s` trả về từ `rate()`. Chúng có cùng nguồn gốc không và khác đơn vị thế nào?
3. Nhãn `job`, `instance` và `service` có thể được thêm vào một metric từ đâu? Khi Pod mới có `instance` khác, điều gì xảy ra với series?
4. Target relabeling và metric relabeling diễn ra trước/sau HTTP scrape thế nào? Kỹ thuật nào có thể ngăn việc scrape target bị loại?
5. `up=1` có bảo đảm checkout không trả HTTP 500 không? Giải thích.
6. Vì sao cần `rate()` từng Counter series trước khi `sum()`, nhất là khi có restart?
7. Một HTTP range query có thể trả matrix dù biểu thức `sum(rate(...))` là instant vector. Vì sao?
8. Grafana tại `http://localhost:3000` mở được nhưng data source `http://localhost:9090` trong container báo lỗi. Hãy xác định nguyên nhân.
9. Vì sao query p95 classic histogram cần giữ label `le` khi `sum`?
10. Nếu thêm nhãn `request_id`, cardinality và chi phí TSDB thay đổi ra sao?
11. Metrics tuần trước không còn xem được; thành phần nào quyết định retention?
12. Nếu Prometheus có metrics hợp lệ nhưng Grafana hiển thị `No data`, hãy nêu ít nhất ba nguyên nhân có thể nằm ở PromQL/Grafana.

**Điểm cần nhớ:** một sự kiện nghiệp vụ làm thay đổi bộ đo trong ứng dụng; Prometheus scrape snapshot thành samples có timestamp/labels và ghi vào TSDB; PromQL biến nhiều samples thành các giá trị thống kê; Grafana gọi HTTP API rồi vẽ kết quả thành biểu đồ. Hiểu từng chặng và giới hạn của nó là nền tảng để vận hành hệ thống Prometheus, thiết kế cảnh báo và xử lý sự cố có căn cứ.
