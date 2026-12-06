# Tính lưu lượng yêu cầu theo dịch vụ, tuyến và phương thức

## 1. Bài toán vận hành: 2.000 request/phút đến từ đâu?

Một dịch vụ `checkout` có lưu lượng tăng đột ngột. Dashboard chỉ hiển thị “2.000 requests/phút” cho toàn hệ thống, nhưng người trực vận hành cần biết:

- Dịch vụ nào tăng tải: `checkout`, `catalog` hay `payment`?
- Route nào tăng mạnh: `/api/orders/{id}`, `/api/checkout` hay `/api/search`?
- Method nào tăng: `GET`, `POST`, `PUT`, `DELETE`?
- Bao nhiêu requests mỗi giây ở từng instance; có replica nào gánh tải mất cân đối?
- Tăng lưu lượng có đi kèm nhiều HTTP 5xx, tỷ lệ lỗi cao hoặc latency p95 xấu đi không?

Prometheus giải được phần lớn câu hỏi này từ **Counter đếm số requests**, phép tính tốc độ `rate()` và tổng hợp `sum by (...)` theo nhãn. Điểm khó không nằm ở cú pháp ngắn, mà ở việc định nghĩa đúng **đơn vị quan sát**, **nhãn route**, **khoảng thời gian** và **phạm vi tổng hợp**.

Bài thuộc chương **Truy vấn vận hành** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung kết nối mô hình time series và scrape, service discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, Grafana, TSDB và các lưu ý hiệu năng/cardinality.

**Đầu ra mong muốn:** từ một metric Counter, xây được dashboard “RPS theo service → route → method”, có drill-down theo instance/status, có runbook khi query rỗng hoặc số liệu bất thường, và có lab thực hành tự kiểm chứng.

## 2. Thống nhất khái niệm trước khi viết PromQL

### 2.1. Request count, throughput và RPS

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Raw Counter | `http_requests_total = 12_000` | Số sự kiện đã ghi nhận tích lũy từ khi tiến trình bắt đầu hoặc reset |
| Request rate | `rate(http_requests_total[5m]) = 15` | Tốc độ ước lượng **15 requests/giây** trong cửa sổ 5 phút |
| Request increase | `increase(http_requests_total[1h]) = 54_000` | Mức tăng Counter ước lượng trong 1 giờ |
| Requests/minute | `60 * rate(http_requests_total[5m])` | Tốc độ quy đổi sang requests/phút, **không phải số sự kiện đã ghi chính xác trong 1 phút lịch** |
| Error ratio | `RPS_5xx / RPS_total = 0.02` | 2% requests bị lỗi 5xx theo định nghĩa và khoảng tính |

**RPS (requests per second)** là tốc độ, không phải giá trị Counter thô. Lệnh `sum(http_requests_total)` cộng các counters tích lũy, có thể giảm khi replica restart hoặc đổi số replicas; **không dùng giá trị đó như traffic hiện tại**.

Trong giao tiếp vận hành, nên ghi rõ “RPS 5m”, “số requests tăng trong 1h”, hay “RPS hiện tại của từng instance”, tránh gọi chung là “request count”.

### 2.2. Một request được tính ở đâu?

Có thể đo tại **ingress/proxy**, **HTTP server ứng dụng**, **API gateway** hoặc **service mesh**. Mỗi điểm đo trả lời câu hỏi khác:

- Ingress đếm requests đi tới gateway, kể cả requests bị chặn trước ứng dụng.
- Application server đếm requests thực sự tới framework/middleware được instrument.
- Proxy có thể đếm một retry là nhiều lượt trao đổi downstream.
- Client-side metric đo những request **gửi ra**, không phải request **nhận vào**.

**Chọn một nguồn sự thật cho mỗi SLI.** Không cộng gateway `requests_total` với application `requests_total` nếu chúng cùng đại diện cho một lượt request của người dùng: rất dễ đếm trùng.

### 2.3. Ví dụ schema Counter phù hợp

Ví dụ một exporter dùng:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",instance="api-a:8000",route="/api/orders/{id}",method="GET",status="200"} 1500
http_requests_total{service="checkout",instance="api-a:8000",route="/api/checkout",method="POST",status="200"} 300
http_requests_total{service="checkout",instance="api-a:8000",route="/api/checkout",method="POST",status="500"} 15
http_requests_total{service="checkout",instance="api-b:8000",route="/api/orders/{id}",method="GET",status="200"} 2700
~~~

Đây là **exposition minh họa**, không phải bản chụp từ lab đang chạy. Tất cả dòng có cùng metric name nhưng khác bộ labels là những **time series khác nhau**.

| Nhãn | Ví dụ | Lý do giữ |
| --- | --- | --- |
| `service` | `checkout` | Tổng hợp và lọc theo dịch vụ logic |
| `environment` | `prod`, `staging` | Không trộn môi trường khi tính RPS |
| `route` | `/api/orders/{id}` | Đọc lưu lượng trên route template |
| `method` | `GET`, `POST` | Chia theo phương thức HTTP |
| `status` | `200`, `404`, `500` | Chia theo HTTP status hoặc nhóm lỗi |
| `instance` | `api-a:8000` | Kiểm tra phân bố tải, trạng thái target |
| `job` | `app-http` | Định danh scrape job/nguồn telemetry |

Nhãn `service`, `environment` và `job` có thể được Prometheus gắn từ **target labels** sau service discovery/relabeling, không nhất thiết do ứng dụng đưa trực tiếp vào mỗi metric.

## 3. Metric name và nhãn HTTP phụ thuộc instrumentation

Không phải tất cả frameworks xuất cùng một tên:

| Nguồn đo phổ biến | Metric Prometheus thường gặp | Route label thường gặp |
| --- | --- | --- |
| Prometheus client tự instrument | `http_requests_total`, hoặc tên Counter tùy code | `route`, `handler`, `endpoint` tùy thiết kế |
| Spring Boot/Micrometer HTTP server Timer | `http_server_requests_seconds_count` | `uri` (thường là route template) |
| Go HTTP instrumentation/custom middleware | Tên do library/ứng dụng chọn, ví dụ `http_requests_total` | `handler` hoặc `route` tùy cấu hình |
| Ingress/gateway hoặc service mesh | Metric riêng của sản phẩm | `route`, `destination_service`, `response_code`... tùy exporter |

Các hậu tố `_count` và `_sum` của **Timer/Histogram** cũng là những Counter series dùng được để đếm requests nếu đúng ngữ nghĩa. Ví dụ Spring Boot:

~~~promql
sum by (application, uri, method) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

Trong ví dụ này, `uri` có vai trò của route template và `application` là nhãn được Spring Boot/Micrometer thêm nếu đã cấu hình. Nếu bạn muốn dùng nhãn `service` thống nhất xuyên hệ thống, có thể cấu hình common tag hoặc gắn nhãn từ scrape/discovery; **không được copy truy vấn `route` sang metric chỉ có `uri` rồi kết luận thiếu lưu lượng**.

**Bước kiểm chứng trước khi làm dashboard:**

~~~promql
# Xem series và labels thực tế.
http_requests_total

# Với Spring Boot/Micrometer nếu dùng HTTP server Timer.
http_server_requests_seconds_count

# Kiểm tra target đang được quản lý và scrape thành công.
up
~~~

Mở Prometheus Table để xem labels, metric name và thực hiện một request thử tới route mong muốn nếu ứng dụng chỉ khởi tạo meter sau lần quan sát đầu tiên.

## 4. Nguyên tắc cốt lõi: rate từng Counter rồi mới sum

### 4.1. Viết đúng từ series tới dịch vụ

Giả sử job `app-http` xuất Counter `http_requests_total`. Để tính RPS:

~~~promql
# RPS của từng time series, vẫn phân biệt status, route, method, instance.
rate(http_requests_total{job="app-http"}[5m])

# RPS tổng theo service.
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)

# RPS tổng theo service và môi trường.
sum by (environment, service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Ba bước tư duy:

1. **Counter → rate:** tính thay đổi/giây riêng trên từng series; xử lý reset Counter từng instance.
2. **Chọn nhãn cần giữ:** dùng `sum by (...)` để cộng các dòng khác labels không cần ở output.
3. **Diễn giải kết quả:** một dòng cho mỗi service hoặc mỗi bộ `(environment,service)`.

~~~mermaid
flowchart LR
    A["Raw http_requests_total: status, route, method, instance"] --> B["rate từng Counter [5m]"]
    B --> C{"Chọn mức tổng hợp"}
    C --> S["sum by(service) → RPS service"]
    C --> R["sum by(service,route) → RPS route"]
    C --> M["sum by(service,route,method) → RPS method"]
    S --> D["Dashboard & alerts"]
    R --> D
    M --> D
~~~

### 4.2. Vì sao không dùng sum thô trước rồi mới rate?

Một số người viết:

~~~promql
# Không khuyến nghị: cộng Counter trước rồi mới xử lý reset.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

Đây là subquery hợp lệ về kiểu, nhưng khi một instance restart/reset Counter trong lúc các instance khác vẫn tăng, tổng Counter thô có thể **che mất reset**. Vì vậy `rate()` trên tổng thô có thể ước lượng sai.

Luôn ưu tiên:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Đặc biệt khi service discovery thay đổi replicas liên tục, chỉ lấy **raw Counter** từ từng target và xử lý reset trước aggregation mới có ngữ nghĩa vững hơn. Nếu series đã biến mất do churn, truy vấn hiện tại vẫn có thể thiếu contributions; cần kiểm tra target inventory song song.

### 4.3. Không nhầm sum() với count()

~~~promql
# Tổng RPS theo service.
sum by (service) (rate(http_requests_total[5m]))

# Đếm số series đang có rate cho service.
count by (service) (rate(http_requests_total[5m]))

# Đếm số targets có up time series.
count by (job) (up)
~~~

`count()` đếm **số phần tử vector**, không đếm requests. Nếu một instance có 12 tổ hợp route/method/status, `count(rate(...))` có thể trả 12 dù service chỉ có 1 instance. `count(up)` đếm targets có `up` đang được chọn, **kể cả `up=0`**.

## 5. Truy vấn lưu lượng theo dịch vụ, tuyến và phương thức

### 5.1. Một chiều: service

~~~promql
sum by (service) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Kết quả mẫu:

~~~text
{service="checkout"}   27.4
{service="catalog"}     7.6
{service="payment"}    12.0
~~~

Mỗi giá trị là **requests/giây**, không phải số requests trong 5 phút. Các con số chỉ để minh họa; đối chiếu với dữ liệu thật khi chạy lab.

### 5.2. Hai chiều: service và route

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Kết quả:

~~~text
{service="checkout",route="/api/orders/{id}"}  20.0
{service="checkout",route="/api/checkout"}       7.4
{service="catalog",route="/api/products/{id}"}   5.6
{service="catalog",route="/api/search"}          2.0
~~~

Nếu có cả GET và POST đến cùng route, query này **cộng mọi methods** của route đó. Đừng hiểu `route="/api/products/{id}"` là một URL từng request: `{id}` là ký hiệu template, giúp hàng nghìn product IDs chỉ tạo một nhóm route.

### 5.3. Ba chiều: service, route và method

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Ví dụ:

~~~text
{service="checkout",route="/api/orders/{id}",method="GET"}  20.0
{service="checkout",route="/api/checkout",method="POST"}       7.4
{service="catalog",route="/api/products/{id}",method="GET"}   5.0
{service="catalog",route="/api/products/{id}",method="POST"}  0.6
{service="catalog",route="/api/search",method="GET"}          2.0
~~~

Đây là dạng **nền tảng** cho bảng RPS theo endpoint trong Grafana. Nếu dashboard chỉ cần top routes, có thể bỏ method; nếu đang điều tra route POST ghi dữ liệu, giữ cả method.

### 5.4. Lọc một phương thức và tuyến

~~~promql
# Tổng POST requests/giây của từng service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",environment="prod",method="POST"
  }[5m])
)

# GET requests/giây của tuyến orders.
sum by (service, route) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    method="GET",
    route="/api/orders/{id}"
  }[5m])
)

# Chỉ các phương thức ghi dữ liệu thường gặp.
sum by (service, method) (
  rate(http_requests_total{
    job="app-http",
    method=~"POST|PUT|PATCH|DELETE"
  }[5m])
)
~~~

PromQL regex matcher `method=~"POST|PUT|PATCH|DELETE"` khớp các giá trị method nguyên vẹn theo quy tắc regex được neo cho label selector. Nhóm này là quy ước vận hành, **không chứng minh mọi POST đều thay đổi dữ liệu hoặc mọi GET đều không có side effects**.

### 5.5. Lọc nhiều tuyến an toàn

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    route=~"/api/orders/\\{id\\}|/api/checkout"
  }[5m])
)
~~~

Khi route chứa ký tự đặc biệt trong regex như `{`, cần escape đúng theo **cả quy tắc chuỗi PromQL và regex**; biểu thức thường khó đọc. Với các tuyến liệt kê cố định, an toàn hơn dùng các matchers tường minh trong những query riêng, hoặc chuẩn hóa thêm một nhãn nhóm hữu hạn như `api_group="orders"` tại instrumentation. **Không tạo một nhãn động theo raw path chỉ để viết regex dễ hơn.**

## 6. Điều tra status code và tỷ lệ lỗi kèm lưu lượng

### 6.1. RPS theo status và status class

~~~promql
# RPS theo service và HTTP status.
sum by (service, status) (
  rate(http_requests_total{job="app-http"}[5m])
)

# RPS 5xx theo route và method.
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",status=~"5.."
  }[5m])
)

# RPS 4xx theo service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",status=~"4.."
  }[5m])
)
~~~

Các nhãn `status` trong ví dụ chứa chuỗi HTTP code 3 chữ số. Nếu exporter chỉ có `status_class="5xx"` hoặc `code="500"`, cần thay selector cho đúng. Không mặc định 4xx luôn là lỗi server: 400/404 có thể do client request, nhưng một số 429 vẫn là tín hiệu quan trọng về capacity/rate limiting.

### 6.2. Error ratio là tổng errors/s chia tổng requests/s

~~~promql
# Tỷ lệ 5xx theo service, giá trị fraction 0–1.
sum by (service) (
  rate(http_requests_total{job="app-http",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Tỷ lệ lỗi theo `service,route,method`:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http",status=~"5.."}[5m])
)
/
sum by (service, route, method) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Đầu vào hai vế phải cùng **phạm vi service/route/method/nguồn và cùng cửa sổ thời gian**. Với Counter labels khác nhau ở `status`, phải bỏ `status` khỏi tập labels aggregation trước khi chia.

**Không lấy trung bình tỷ lệ 5xx theo instance khi muốn tỷ lệ trên tất cả requests.** Một instance xử lý 2 RPS và một instance xử lý 200 RPS không có trọng số như nhau đối với người dùng. Tính **`sum(error RPS)/sum(total RPS)`** mới là ratio theo request.

### 6.3. Đưa về phần trăm mà không nhân đôi

PromQL thường trả `0.025` cho **2,5%**. Grafana có đơn vị **Percent (0.0–1.0)** và sẽ hiển thị 2,5%; nếu query đã nhân 100 thì nên chọn unit tương ứng với giá trị 0–100. Nhân 100 rồi chọn percent fraction dễ khiến dashboard hiển thị 250%.

### 6.4. Khi không có series 5xx

Một số client chỉ khởi tạo Counter label combination `status="500"` sau khi lỗi đầu tiên xảy ra. Nếu hệ thống có traffic nhưng chưa bao giờ ghi 5xx, tử số của phép chia có thể **rỗng**, làm ratio rỗng thay vì 0.

Một phương pháp bù zero **theo những service đã có tổng request rate**:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{job="app-http",status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total{job="app-http"}[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Giải thích:

- Nếu có 5xx series, dùng numerator thật.
- Nếu numerator vắng nhưng denominator service còn tồn tại, tạo một phần tử numerator bằng 0 cho service đó.
- Nếu **denominator cũng vắng** (ví dụ thiếu metrics), biểu thức vẫn rỗng, không tự dựng một service giả.
- Nếu denominator hiện diện nhưng bằng **0**, `0/0` trả `NaN`, không phải 0% lỗi.

**Chú ý:** denominator có thể còn samples cũ trong cửa sổ dù scraper đang lỗi. Cần giám sát `up`/completeness độc lập và có thể thêm ngưỡng traffic tối thiểu cho alerting.

## 7. So sánh tốc độ với tổng số requests trong một khoảng

### 7.1. rate(), increase() và irate()

~~~promql
# Tốc độ RPS trung bình trong cửa sổ 5m.
sum by (service) (
  rate(http_requests_total[5m])
)

# Tổng requests tăng ước lượng trong 1 giờ.
sum by (service) (
  increase(http_requests_total[1h])
)

# RPS dựa trên hai samples gần nhất; dễ nhiễu.
sum by (service) (
  irate(http_requests_total[2m])
)
~~~

| Hàm | Đơn vị output | Tính chất |
| --- | --- | --- |
| `rate(counter[W])` | requests/giây | Trung bình/giây, xử lý Counter reset, ngoại suy theo cửa sổ |
| `increase(counter[W])` | requests tăng trong `W` | Mức tăng ước lượng, có thể không nguyên do ngoại suy |
| `irate(counter[W])` | requests/giây | Tốc độ gần tức thời từ hai samples cuối, nhạy biến động |

Đối với dashboard vận hành, `rate(...[5m])` thường cân bằng độ nhiễu và khả năng phát hiện. `irate()` có thể hữu ích cho đồ thị khám phá những thay đổi rất nhanh, nhưng không nên tự động thay mọi `rate()` trong alerts; dữ liệu hai samples cuối dễ làm rule dao động.

### 7.2. Vì sao cửa sổ quá ngắn khiến query rỗng?

Giả sử scrape interval `S=15s`. Range selector `[15s]` có thể chứa **chỉ một sample** vì khoảng chọn là `(t-15s,t]`. `rate()` cần ít nhất **hai samples thích hợp** để tính, do đó có thể không trả series.

~~~promql
# Dễ thiếu samples khi scrape 15s.
rate(http_requests_total[15s])

# Có nhiều samples hơn nếu scrape ổn định.
rate(http_requests_total[1m])

# Thường ổn định hơn cho biểu đồ tổng hợp.
rate(http_requests_total[5m])
~~~

Một điểm bắt đầu là cửa sổ khoảng **4× scrape interval**, sau đó điều chỉnh theo traffic và SLO. Đây là nguyên tắc thực hành, **không bảo đảm** có đủ samples khi target stale, scrape bị bỏ lỡ hoặc exporter mới khởi động.

### 7.3. Step của biểu đồ không phải scrape interval

Một range query trong Grafana có `step=30s` và PromQL `rate(...[5m])`:

- **Scrape interval** quyết định Prometheus lấy Counter sample mới khi nào.
- **Range selector `[5m]`** quyết định hàm `rate()` đọc bao nhiêu lịch sử tại mỗi lần tính.
- **Graph step 30s** quyết định mỗi 30 giây đánh giá expression một lần để vẽ kết quả.

Giảm step từ 30s xuống 5s **không làm exporter sinh thêm dữ liệu**. Với nhiều series, nó còn làm số lần đánh giá và điểm trả về tăng đáng kể.

### 7.4. Grafana $__rate_interval

Trong panel Grafana dùng Prometheus data source:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http"}[$__rate_interval])
)
~~~

`$__rate_interval` là **template variable của Grafana**, được tính dựa trên độ phân giải panel và scrape interval mà Grafana được cấu hình. Nó giúp tránh cửa sổ rate quá ngắn ở các mức zoom.

Trong recording/alerting rule chạy trực tiếp ở Prometheus, **không dùng `$__rate_interval`**; phải dùng thời lượng cố định như `[5m]`.

## 8. Service discovery, relabeling và nhãn đáng tin cậy

### 8.1. Phân biệt label ứng dụng với target label

Metric có thể xuất từ ứng dụng mà **chưa có `service`/`environment`**:

~~~text
http_requests_total{route="/api/checkout",method="POST",status="200"} 350
~~~

Prometheus có thể thêm:

~~~text
job="app-http"
instance="api-a:8000"
service="checkout"
environment="prod"
~~~

qua cấu hình target scrape. Khi ấy query `sum by(service,route,method)` mới có chiều service để gộp.

Ví dụ cấu hình static targets:

~~~yaml
scrape_configs:
  - job_name: app-http
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: prod

      - targets: ["catalog-a:8000"]
        labels:
          service: catalog
          environment: prod
~~~

Trong Kubernetes, DNS/service discovery và `relabel_configs` có thể thay static targets; nguyên tắc vẫn là **đưa các nhãn phân nhóm từ metadata có kiểm soát**. Nếu label `service` bị ứng dụng ghi không nhất quán và `honor_labels` thay đổi quyền ưu tiên, một service có thể bị tách hoặc gộp sai; nên thống nhất nguồn nhãn.

### 8.2. Kiểm tra nhãn thiếu sau discovery/relabeling

~~~promql
# Xem các target đang được quản lý.
up{job="app-http"}

# Tập services có metrics request count trong thời điểm query.
count by (service) (
  http_requests_total{job="app-http"}
)

# Kiểm tra lỗi nhãn service bị thiếu thông qua selector.
http_requests_total{job="app-http",service=""}
~~~

Trong PromQL, matcher `service=""` cũng có thể match series **không có nhãn service**, nên phù hợp để tìm thiếu nhãn nhưng cần phân biệt với service được đặt thành chuỗi rỗng thật. Nếu nhãn service được gắn từ target metadata không chính xác, sửa discovery/relabeling hoặc instrumentation, **không gắn service từ route bằng regex suy đoán**.

### 8.3. Target relabeling và metric relabeling khác nhau

- `relabel_configs` xử lý **target labels** trước scrape, có thể thay `job`, `instance` hoặc bỏ target khỏi danh sách.
- `metric_relabel_configs` xử lý từng sample sau scrape, có thể xóa hoặc thay nhãn/series được ingest.
- Nếu job bị drop từ target discovery, `up` của nó có thể **không tồn tại**.
- Nếu HTTP Counter bị drop ở metric relabeling, `up=1` vẫn có thể tồn tại nhưng `http_requests_total` **không có dữ liệu**.

Đây là lý do cần đọc `/targets`, `up`, raw exposition và labels trước khi kết luận “service có 0 RPS”.

## 9. Phân bố tải theo instance: tìm lệch cân bằng

### 9.1. Xem RPS từng instance

~~~promql
sum by (service, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Từ đó xem tỷ trọng traffic mà một instance xử lý so với cả service:

~~~promql
sum by (service, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Vế tử có `(service,instance)`, vế mẫu có `service`; `on(service) group_left` cho phép nhiều instances cùng match một tổng service. Kết quả là **fraction 0–1** trên mỗi instance.

**Khác với ratio lỗi:** ở đây dùng `group_left` có chủ đích vì ta muốn **phân bổ tổng service ngược về từng instance**. Không dùng nó để chữa một query lỗi do hai vế aggregate không nhất quán.

### 9.2. Chia traffic theo route và instance

~~~promql
sum by (service, route, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Nếu một replica nhận phần lớn POST checkout nhưng các GET orders được chia đều, có thể route/load balancer/affinity đang phân phối traffic khác nhau. Cần kiểm tra sticky sessions, proxy retries, cache, connection reuse, request routing policy và load balancer trước khi kết luận một instance bị quá tải.

### 9.3. RPS theo instance không tự phản ánh công suất

Hai instances có cùng 100 RPS nhưng khác CPU, GC, DB connections hoặc request complexity. Một POST mất 300 ms không tương đương một GET cache mất 5 ms về tài nguyên. Để đánh giá saturation, ghép RPS với:

- HTTP latency p95 từ histogram.
- CPU, memory, GC, Tomcat worker/async executor hoặc queue.
- HikariCP active/idle/pending, DB query latency.
- HTTP 5xx, timeouts, circuit breaker và downstream errors.

RPS là **lượng công việc đến/được ghi nhận**, không phải trực tiếp số requests đồng thời hoặc khả năng xử lý tối đa.

## 10. Top routes, ranking và tỷ lệ traffic của từng tuyến

### 10.1. Top 5 routes theo RPS

~~~promql
topk(
  5,
  sum by (service, route) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

Query trả **năm phần tử có RPS lớn nhất** trong toàn tập `(service,route)` đang được chọn. Nếu muốn top 5 routes **cho mỗi service**, cần thêm cơ chế nhóm phù hợp và xác minh cú pháp PromQL theo phiên bản:

~~~promql
topk by (service) (
  5,
  sum by (service, route) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

`topk by(service)` xếp hạng trong mỗi service group. Lưu ý với **range query**, các tuyến lọt top có thể thay đổi theo thời gian, nên Grafana có thể vẽ **hợp của nhiều tuyến từng lọt top ở các thời điểm khác nhau**; không mặc định chỉ có đúng 5 đường cho cả biểu đồ.

### 10.2. Phần trăm RPS mỗi route trong service

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="app-http"}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Điều kiện: hai vế dùng **cùng nguồn, phạm vi nhãn và cửa sổ**, denominator service có rate dương. Biểu thức này trả tỷ trọng mỗi route, không phải tỷ lệ lỗi của route. Nếu một route được instrument ở nhiều endpoints hoặc proxy layer khác nhau, kiểm tra tránh đếm trùng.

### 10.3. Top methods theo service

~~~promql
topk by (service) (
  3,
  sum by (service, method) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

Thông thường tập methods có ít giá trị (GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS), nên xếp hạng top methods là thao tác gọn. Nhưng nếu instrumentation tạo `method` từ trường dữ liệu không được xác thực, số giá trị có thể bất thường; cần giới hạn các nhãn theo chuẩn HTTP.

## 11. Zero, No data, target DOWN và mất nhãn

### 11.1. Bốn tình huống nhìn giống “RPS bằng 0”

| Dấu hiệu | Nguyên nhân có thể | Cách đọc đúng |
| --- | --- | --- |
| `rate(counter[5m]) = 0` và series có samples đủ | Counter không tăng trong khoảng | Có dữ liệu, request rate ước lượng bằng 0 |
| `rate(counter[5m])` trả vector rỗng | Không có series hoặc thiếu ≥2 samples trong range | **Không có kết quả**, chưa thể khẳng định RPS bằng 0 |
| `up{job="app-http"} = 0` | Scrape thất bại tại target còn được quản lý | Không chứng minh ứng dụng không nhận request |
| `up{job="app-http"}` rỗng | Target chưa được quản lý, bị loại hoặc không có sample gần đây | Không được tự suy ra target DOWN bằng 0 |

Đặc biệt khi exporter ngừng hoạt động, ứng dụng có thể **vẫn xử lý request** nhưng Prometheus không nhận số liệu. Nếu dashboard điền 0 vào mọi khoảng mất dữ liệu, người xem dễ nhầm “hết traffic”.

### 11.2. Kiểm tra raw metric và độ tuổi sample

~~~promql
# Target scrape success.
up{job="app-http"}

# Request Counter raw theo instance.
http_requests_total{job="app-http"}

# Đếm samples trên từng series Counter trong 5 phút.
count_over_time(http_requests_total{job="app-http"}[5m])

# Thời gian sample gần nhất của target up.
time() - timestamp(up{job="app-http"})
~~~

`count_over_time` đếm **samples trong cửa sổ**, không đếm requests. `time() - timestamp(up)` dùng timestamps theo thời điểm query evaluation; có thể giúp phát hiện mẫu cũ nhưng phải xem staleness và lookback.

### 11.3. Counter reset, deployment và mất series

Khi ứng dụng restart, Counter reset; `rate()` thường xử lý một reset nhận diện được trong range. Nhưng khi một replica **biến mất** hoặc một label đổi (ví dụ pod UID), service aggregate có thể sụt do mất contribution. Điều này không nhất thiết là traffic giảm trên toàn hệ thống — target mới có thể chưa scrape đủ samples.

Khi traffic giảm rất nhanh sau rollout, phải kiểm tra:

1. `up` và số targets expected/actual.
2. Labels `job`, `service`, `route`, `method` trước/sau deploy.
3. Cửa sổ `[W]` có đủ samples cho các replicas mới hay chưa.
4. Scrape errors, metric relabeling, target relabeling và service discovery.
5. Gateway-side traffic để đối chiếu khi application-side metrics bị mất.

### 11.4. Có nên dùng or vector(0)?

~~~promql
# Không phải phép bù 0 tổng quát cho từng service.
http_requests_total{job="app-http"} or vector(0)
~~~

`vector(0)` có một phần tử **không nhãn**, nên có thể tạo thêm dòng 0 vô danh thay vì lấp đúng từng `service`. Nó cũng không chứng minh exporter còn hoạt động. Chỉ bù zero khi có **baseline về sự hiện diện** và hiểu rõ ngữ nghĩa “không có sự kiện”; không che tình trạng mất scrape.

## 12. Từ RPS tới latency, concurrency và capacity

### 12.1. Đọc latency cạnh lưu lượng

Một RPS cao không đủ kết luận bottleneck. Khi metric HTTP Timer/Histogram có classic buckets:

~~~promql
# RPS từ Timer count.
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)

# p95 HTTP latency, giây.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Nếu histogram buckets chưa bật, `_count` có thể vẫn tồn tại trong khi `_bucket` không có. Đừng suy ra p95 từ `_sum/_count`: đó là trung bình, không phải phân vị.

### 12.2. Little's Law: liên hệ gần đúng RPS với concurrency

Trong một hệ thống tương đối ổn định, cùng phạm vi đo và ít rớt/lỗi, Little's Law gợi ý:

\[
L=\lambda \times W,
\]

với `L` là số requests trung bình đang ở trong hệ thống, `λ` là throughput requests/giây và `W` là thời gian ở trong hệ thống tính bằng giây.

Ví dụ `λ=100 RPS`, `W=0,2s` thì concurrency trung bình gần `20 requests`, **nếu** các giả thiết về quần thể và trạng thái ổn định phù hợp. Đây là phép ước lượng, **không thay thế** metrics worker busy, inflight requests hoặc queue depth; với retries, timeouts, asynchronous processing hoặc traffic biến động nhanh, phép tính dễ bị hiểu sai.

### 12.3. Đọc RPS ở đầu vào so với năng lực xử lý

Nếu RPS tăng nhưng p95 và 5xx không đổi, hệ thống có thể còn headroom. Nếu RPS giữ nguyên nhưng p95 và queue tăng, bottleneck có thể ở downstream/DB hoặc CPU/threads. Nếu RPS giảm cùng lúc 5xx và pending requests tăng, có thể hệ thống đang **không hoàn tất** requests nhanh như trước.

Do đó một dashboard vận hành nên ghép **lưu lượng, lỗi, độ trễ và bão hòa** thay vì chỉ một panel RPS.

## 13. Recording rules: xây thước đo RPS dùng lại được

### 13.1. Rule ở cấp service

~~~yaml
groups:
  - name: app-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service_route_method:http_requests:rate5m
        expr: |
          sum by (service, environment, route, method) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",status=~"5.."
            }[5m])
          )
~~~

Các rules chạy khoảng mỗi `30s` theo `interval`, nhưng `[5m]` vẫn là cửa sổ dùng để tính rate. Nhịp rule không làm exporter scrape thêm dữ liệu.

Từ recording series:

~~~promql
service:http_requests:rate5m

service_route_method:http_requests:rate5m

service:http_5xx:rate5m
/
service:http_requests:rate5m
~~~

Query cuối dùng matching mặc định khi hai recording metrics có cùng bộ labels `(service,environment)`. Nếu không có 5xx series, ratio có thể rỗng; tham khảo mục 6 về fallback có điều kiện.

### 13.2. Cân nhắc cardinality khi ghi nhiều chiều

Recording `service_route_method:http_requests:rate5m` giữ ba chiều và có thể tạo rất nhiều output series nếu routes không được chuẩn hóa. Không tạo recording rule cho tất cả tổ hợp `service,route,method,status,instance,pod_uid` trừ khi có nhu cầu và ngân sách TSDB rõ ràng.

Ngược lại, recording quá sớm về một `service` duy nhất sẽ làm mất khả năng điều tra route/method/instance từ **chính recording metric đó**. Raw metrics vẫn có thể được dùng để drill-down nếu còn retention.

## 14. Cảnh báo lưu lượng: tăng đột biến, rơi về thấp và mất quan sát

### 14.1. Alert absolute RPS cho một route

~~~yaml
groups:
  - name: app-traffic-alerts
    rules:
      - alert: CheckoutRouteHighTraffic
        expr: |
          sum by (service, route, method) (
            rate(http_requests_total{
              job="app-http",
              service="checkout",
              route="/api/checkout",
              method="POST"
            }[5m])
          ) > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "RPS POST {{ $labels.route }} cao"
          description: "Kiểm tra gateway limits, latency, 5xx và capacity."
~~~

Ngưỡng `500 RPS` chỉ là **ví dụ**; với một dịch vụ bình thường 5 RPS hoặc 50.000 RPS, ngưỡng này có thể hoàn toàn không hợp lý. Xây cảnh báo dựa trên SLO/normal load/capacity thực tế và tránh hàng nghìn route alerts nếu không có routing/grouping tốt.

### 14.2. Alert traffic sụt nhưng target vẫn UP

~~~yaml
groups:
  - name: app-traffic-presence
    rules:
      - alert: CheckoutTrafficVeryLow
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{
                job="app-http",service="checkout"
              }[5m])
            ) < 0.1
          )
          and on (service)
          (
            sum by (service) (
              up{job="app-http",service="checkout"} == 1
            ) > 0
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Lưu lượng checkout gần bằng 0 dù có target scrape UP"
~~~

Rule này chỉ phù hợp khi **dịch vụ được kỳ vọng luôn có traffic**. Nếu traffic theo giờ hành chính hoặc batch theo lịch, “gần 0” có thể là bình thường. Ngoài ra, `up=1` chỉ chứng minh metrics endpoint scrape thành công, không chứng minh business route khỏe.

### 14.3. Alert mất metrics phải độc lập

~~~yaml
groups:
  - name: app-metrics-presence
    rules:
      - alert: AppScrapeFailed
        expr: up{job="app-http"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: AppJobMissing
        expr: absent(up{job="app-http"})
        for: 5m
        labels:
          severity: critical
~~~

`up == 0` phát hiện targets **còn được quản lý** nhưng scrape lỗi; `absent(up{job="app-http"})` phát hiện không còn bất kỳ `up` series nào của job. Chúng **không** phát hiện thiếu một trong mười replicas khi các replicas khác vẫn được scrape; cần inventory/expected target count độc lập nếu đó là SLO vận hành.

Nếu chính Prometheus dừng, nó không thể tự gửi alert từ rules của mình; cần monitoring bên ngoài hoặc HA.

## 15. Lab Docker Compose: ba exporters, hai services, nhiều routes/methods

Lab dưới đây dùng **synthetic Counters**, không tạo HTTP requests business thật. Mỗi exporter tăng Counter theo một profile cố định sau mỗi 5 giây. Prometheus scrape qua Docker Compose network; người học tính RPS theo từng chiều và kiểm tra bằng số học.

Tạo các file **trong thư mục lab riêng**, không ghi thêm file nào vào cây module Markdown.

### 15.1. Dữ liệu kỳ vọng

Mỗi tick 5 giây, các profiles tăng Counter:

| Exporter | Service | Route | Method | Status | Events/tick |
| --- | --- | --- | --- | --- | ---: |
| `checkout-a` | checkout | `/api/orders/{id}` | GET | 200 | 40 |
| `checkout-a` | checkout | `/api/checkout` | POST | 200 | 10 |
| `checkout-a` | checkout | `/api/checkout` | POST | 500 | 2 |
| `checkout-b` | checkout | `/api/orders/{id}` | GET | 200 | 60 |
| `checkout-b` | checkout | `/api/checkout` | POST | 200 | 20 |
| `checkout-b` | checkout | `/api/checkout` | POST | 500 | 5 |
| `catalog-a` | catalog | `/api/products/{id}` | GET | 200 | 25 |
| `catalog-a` | catalog | `/api/products/{id}` | POST | 201 | 3 |
| `catalog-a` | catalog | `/api/search` | GET | 200 | 10 |

Với chu kỳ tăng lý tưởng 5 giây:

~~~text
checkout-a: 52 events/tick → 10.4 RPS
checkout-b: 85 events/tick → 17.0 RPS
checkout:   137 events/tick → 27.4 RPS
catalog:     38 events/tick → 7.6 RPS
toàn lab:   175 events/tick → 35.0 RPS
~~~

Trong checkout: GET orders `(40+60)/5 = 20 RPS`, POST checkout `(10+2+20+5)/5 = 7,4 RPS`, 5xx `(2+5)/5 = 1,4 RPS`. Error ratio checkout xấp xỉ `7/137 = 5,11%`. Đây là **kỳ vọng số học**, không phải cam kết các giá trị `rate()` luôn chính xác đến từng số lẻ khi có scrape jitter.

### 15.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.getenv("PROFILE", "checkout-a")

PROFILES = {
    "checkout-a": [
        ("/api/orders/{id}", "GET", "200", 40),
        ("/api/checkout", "POST", "200", 10),
        ("/api/checkout", "POST", "500", 2),
    ],
    "checkout-b": [
        ("/api/orders/{id}", "GET", "200", 60),
        ("/api/checkout", "POST", "200", 20),
        ("/api/checkout", "POST", "500", 5),
    ],
    "catalog-a": [
        ("/api/products/{id}", "GET", "200", 25),
        ("/api/products/{id}", "POST", "201", 3),
        ("/api/search", "GET", "200", 10),
    ],
}

if PROFILE not in PROFILES:
    raise ValueError(f"Unknown PROFILE: {PROFILE}")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP request count for PromQL grouping lab.",
    ["route", "method", "status"],
)

# Khởi tạo một tập nhãn nhỏ, đã biết trước.
samples = [
    (requests.labels(route=route, method=method, status=status), count)
    for route, method, status, count in PROFILES[PROFILE]
]

start_http_server(8000, addr="0.0.0.0")

while True:
    for metric, count in samples:
        metric.inc(count)
    time.sleep(5)
~~~

Tên Counter khi xuất sang Prometheus là `demo_http_requests_total`. Code dùng route templates có số giá trị **hữu hạn**; không tạo nhãn theo ID thực hoặc raw URL. Endpoint `/metrics` do `start_http_server` cung cấp; không có HTTP business route trong lab.

### 15.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout-a:8000", "checkout-b:8000"]
        labels:
          service: checkout
          environment: lab

      - targets: ["catalog-a:8000"]
        labels:
          service: catalog
          environment: lab
~~~

Hai exporters checkout có cùng `service="checkout"` nhưng **khác `instance`**, được Prometheus gắn từ target address. Exporter catalog có `service="catalog"`. Điều này tạo đủ labels để `sum by(service,route,method)` hoạt động.

### 15.4. File `compose.yaml`

~~~yaml
services:
  checkout-a:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  checkout-b:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  catalog-a:
    image: python:3.12-slim
    environment:
      PROFILE: catalog-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - checkout-a
      - checkout-b
      - catalog-a

volumes:
  prometheus-data:
~~~

Các exporters **không publish cổng ra host**; Prometheus scrape chúng qua Compose network. Cổng 9090 chỉ bind `127.0.0.1` trên máy chạy lab. Vì mục tiêu học tập, Compose cài `prometheus-client` lúc container khởi động; production nên pin dependencies/image digests và build sẵn, giới hạn quyền, bảo vệ network/TLS/auth.

### 15.5. Chạy và xác minh nguồn

Tại thư mục lab:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 checkout-a
docker compose logs --tail=30 checkout-b
docker compose logs --tail=30 catalog-a

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Kiểm tra:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

count by (service, instance) (
  demo_http_requests_total{job="app-http"}
)
~~~

Mỗi exporter có thể cần thời gian khởi động sau khi cài package; chờ các lần scrape tiếp theo và xem logs nếu target chưa UP. `count by(service,instance)` đếm **số series ứng với các bộ nhãn route/method/status**, không phải RPS.

### 15.6. Bài A — RPS theo service

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng gần:

~~~text
checkout  27.4 RPS
catalog    7.6 RPS
~~~

Tổng lab:

~~~promql
sum(rate(demo_http_requests_total{job="app-http"}[1m]))
~~~

Kỳ vọng khoảng **35 RPS**. Nếu query rỗng khi mới chạy, cần tối thiểu hai samples cho mỗi series trong cửa sổ; dùng `[5m]` hoặc đợi scrape ổn định trong lab.

### 15.7. Bài B — RPS theo service, route và method

~~~promql
sum by (service, route, method) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng gần:

~~~text
checkout /api/orders/{id}    GET    20.0 RPS
checkout /api/checkout       POST    7.4 RPS
catalog  /api/products/{id}  GET     5.0 RPS
catalog  /api/products/{id}  POST    0.6 RPS
catalog  /api/search         GET     2.0 RPS
~~~

Đối chiếu:

~~~promql
# Gộp method, giữ route.
sum by (service, route) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)

# Gộp route, giữ method.
sum by (service, method) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Hai biểu thức trả lời câu hỏi khác nhau. Khi bỏ route, tất cả requests của các routes có cùng method trong service sẽ được cộng. Khi bỏ method, GET/POST của một route được cộng.

### 15.8. Bài C — RPS 5xx và error ratio

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
)

sum by (service) (
  rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng: checkout 5xx khoảng **1,4 RPS**, error ratio khoảng **0,0511 = 5,11%**. Catalog không có Counter 5xx trong lab; vì vậy error ratio query trực tiếp có thể **không trả dòng catalog**, thay vì trả 0.

Thử fallback numerator có điều kiện:

~~~promql
(
  sum by (service) (
    rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(demo_http_requests_total{job="app-http"}[1m])
    )
  )
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Khi có traffic ở catalog và không có 5xx, catalog có thể được hiển thị với **ratio 0**. Không áp kỹ thuật này để che mất scraper; luôn xem `up`.

### 15.9. Bài D — Tỷ trọng một instance trong service

~~~promql
sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
/
on (service) group_left
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Kỳ vọng checkout-a chiếm gần `52/137 ≈ 37,96%`, checkout-b gần `85/137 ≈ 62,04%`; catalog-a chiếm 100% của catalog vì chỉ có một instance. Thảo luận xem có nên cân bằng theo số request thuần hay cân bằng theo chi phí xử lý từng route.

### 15.10. Bài E — Top routes

~~~promql
topk(
  3,
  sum by (service, route) (
    rate(demo_http_requests_total{job="app-http"}[1m])
  )
)
~~~

Xem ba tổ hợp service/route có RPS lớn nhất trong toàn lab. Tiếp tục thử:

~~~promql
topk by (service) (
  2,
  sum by (service, route) (
    rate(demo_http_requests_total{job="app-http"}[1m])
  )
)
~~~

Biểu thức thứ hai chọn tối đa hai routes **trong mỗi service** tại từng thời điểm đánh giá. Với Graph range query, các routes lọt top có thể thay đổi theo thời gian.

### 15.11. Bài F — Một exporter dừng hoặc restart

Thử trong **môi trường lab cô lập**:

~~~bash
docker compose stop checkout-b
~~~

Kiểm tra:

~~~promql
up{job="app-http"}

sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)
~~~

Trong lúc target đang dừng, `up{instance="checkout-b:8000"}` có thể bằng **0**. Các Counter series của exporter ấy có thể stale; tùy cửa sổ, các samples cũ có thể còn ảnh hưởng các hàm range trong một thời gian trước khi ra khỏi cửa sổ. **Không** coi sự sụt RPS trong metrics là bằng chứng business traffic thực sự giảm cùng tỷ lệ.

Khởi động lại:

~~~bash
docker compose start checkout-b
~~~

Các Counter synthetic khởi tạo lại từ 0, tạo reset bình thường. `rate()` tính theo từng Counter giúp xử lý reset, nhưng ngay sau restart có thể chưa đủ samples cho một kết quả ổn định.

### 15.12. Kết thúc lab

~~~bash
docker compose down
~~~

Lệnh này không xóa named volume `prometheus-data` theo mặc định; lịch sử TSDB có thể còn ở lần chạy sau. Nếu cần reset lab, hãy cân nhắc rủi ro mất dữ liệu trước khi sử dụng thao tác xóa volumes.

## 16. Thiết kế dashboard Grafana cho người trực vận hành

| Panel | PromQL mẫu | Vai trò |
| --- | --- | --- |
| Service RPS | `sum by(service)(rate(http_requests_total[5m]))` | Tổng lưu lượng theo service |
| Route RPS | `sum by(service,route)(rate(http_requests_total[5m]))` | Route nào tăng tải |
| Route + method RPS | `sum by(service,route,method)(rate(http_requests_total[5m]))` | Phân biệt GET/POST/PUT trên cùng tuyến |
| Top 10 routes | `topk(10,sum by(service,route)(rate(http_requests_total[5m])))` | Tập trung nhóm traffic lớn nhất |
| Status RPS | `sum by(service,status)(rate(http_requests_total[5m]))` | Phân tách 2xx/4xx/5xx |
| 5xx RPS | `sum by(service)(rate(http_requests_total{status=~"5.."}[5m]))` | Tần suất lỗi tuyệt đối |
| Error ratio | `sum(rate(5xx))/sum(rate(total))` với scope thống nhất | Tỷ lệ lỗi so với tổng traffic |
| RPS per instance | `sum by(service,instance)(rate(http_requests_total[5m]))` | Tải không cân bằng |
| Target scrape health | `up{job="app-http"}` | Đối chiếu mất scrape/mất dữ liệu |
| HTTP p95 | `histogram_quantile(0.95,sum by(service,le)(rate(..._bucket[5m])))` | Đọc độ trễ cạnh lưu lượng |

Trong bảng, `rate(5xx)`, `rate(total)` và `..._bucket` là **viết tắt mô tả**, không phải truy vấn có thể copy nguyên xi. Ở dashboard thật, dùng các biểu thức đầy đủ từ mục 6 và tên metric xác minh tại nguồn.

### 16.1. Dashboard variables

Có thể tạo dropdowns `environment`, `service`, `route`, `method` từ các labels hữu hạn; ràng buộc query panel:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    environment=~"$environment",
    service=~"$service",
    method=~"$method"
  }[$__rate_interval])
)
~~~

Ví dụ dùng multi-value Grafana variables ở dạng regex. **Các biến `$environment`, `$service`, `$method` và `$__rate_interval` chỉ được Grafana thay thế**, không phải cú pháp PromQL chạy độc lập trong Prometheus UI.

Với dashboard thực tế, dùng cách nội suy/escape biến theo hướng dẫn của Grafana và kiểm tra Query Inspector, tránh regex quá rộng hoặc input chứa giá trị nhãn không tin cậy.

### 16.2. Chọn units và legends

- RPS: **requests/second**.
- `increase(counter[1h])`: **requests**.
- Error ratio dạng `0–1`: **percent fraction**.
- Histogram latency: **seconds/milliseconds** phù hợp source.
- Legend: `{{service}} · {{method}} {{route}}` (cú pháp placeholder Grafana thường dùng), không hiển thị raw user identifiers.

Khi chọn dashboard 30 ngày với hàng nghìn service/route/method series, tăng step hợp lý và dùng recording rules để tránh query quá nặng; không giả định panel pixel width là số samples scrape.

## 17. Cardinality, chi phí TSDB và an toàn nhãn

### 17.1. Số lượng series tăng theo tích các chiều

Giả sử 20 services, mỗi service 10 instances, 30 route templates, 5 HTTP methods và 5 status classes:

\[
20 \times 10 \times 30 \times 5 \times 5
=150.000\ \text{series}
\]

cho riêng metric request Counter nếu **mọi tổ hợp** được công bố. Với scrape mỗi 15 giây, ingest xấp xỉ:

\[
150.000 \times \frac{60}{15}
=600.000\ \text{samples/phút}
\]

trước khi tính metrics khác, index/head overhead, histogram buckets, series churn và replication. Đây là **ước tính lý thuyết**; số thực tùy labels/tổ hợp phát sinh.

Lưu ý `sum by(service)` có thể trả chỉ 20 output series nhưng **không xóa 150.000 raw series đã ingest** trong TSDB. Cần giảm cardinality từ instrumentation/label design và cấu hình thu thập khi phù hợp.

### 17.2. Route template là ranh giới cardinality quan trọng

**Không** gắn:

~~~text
route="/api/orders/891723"
route="/api/orders/891724"
route="/api/orders/891725"
~~~

cho từng order ID. Hãy dùng:

~~~text
route="/api/orders/{id}"
~~~

Các giá trị email, session ID, request ID, user ID, token, raw query string, SQL text hoặc exception message cũng không nên trở thành labels của request Counter: chúng vừa tăng series, vừa gây rò rỉ dữ liệu qua Prometheus API/Grafana/alert annotations.

### 17.3. Quy tắc triển khai thực tế

1. Chỉ dùng một tập HTTP methods hợp lệ.
2. Với routes không khớp, đưa vào nhóm hữu hạn như `UNKNOWN` hoặc `NOT_FOUND` theo framework; **không đưa raw path vào label**.
3. Quy định `status` là code 3 chữ số hay `status_class` và dùng thống nhất; tránh tạo cả hai ở mọi metric nếu không cần.
4. Gắn `service`/`environment` từ metadata tin cậy, thống nhất qua discovery.
5. Lọc `job`/`environment` trước khi aggregate; không truy vấn toàn TSDB nếu chỉ điều tra một service.
6. Quan sát `prometheus_tsdb_head_series` và scrape sample count trước/sau thay đổi instrumentation.
7. Dùng recording series theo các chiều người vận hành cần; không copy mọi label của raw metrics vào recording rules.
8. Bảo vệ `/metrics`, Prometheus API và Grafana bằng network policy, quyền truy cập và TLS/auth tương ứng; dữ liệu labels có thể tiết lộ topology và thông tin nghiệp vụ.

## 18. Troubleshooting: khi RPS theo service/route/method sai

| Triệu chứng | Nguyên nhân thường gặp | Kiểm chứng |
| --- | --- | --- |
| RPS trống ngay sau restart | `rate[W]` chưa có ≥2 samples | `count_over_time`, startup timestamp, mở rộng W |
| `up=1` nhưng request Counter không có | Instrumentation chưa tạo meter, tên metric khác, metric_relabel drop | Raw `/metrics`, Prometheus Table, config |
| Query `by(route)` chỉ có nhãn rỗng | Metric dùng `uri`/`handler` thay `route` | Xem labels thực tế; chuẩn hóa dashboard |
| RPS theo service bị gộp prod/staging | Đã bỏ `environment` trong aggregation | Giữ `by(service,environment)` hoặc filter env |
| RPS tăng đột ngột sau deployment | Counter reset bị xử lý sai hoặc mới thêm instrumentation | `resets()`, kiểm tra `sum(rate())`, rollout |
| RPS giảm khi một replica chết | Source metric không còn từ replica, target stale | `up`, expected targets và gateway RPS |
| RPS quá cao so với access logs | Đếm retries, duplicate instrumentation, nhiều sources bị cộng | Chọn source-of-truth, đối chiếu proxy/app |
| RPS theo route tăng số series | Raw path chứa ID, dynamic route labels | Đổi route thành template, kiểm tra cardinality |
| Phương thức POST không xuất hiện | Không có event POST hoặc label là `http_method` | Query raw Counter, nhãn thật |
| Truy vấn lỗi sai nhãn `status` | Exporter dùng `code`/`response_code` | Xem raw labels, chỉnh selector |
| `count(rate(...))` trả 100 nhưng service chỉ có 2 instances | Đang đếm label combinations | Dùng `sum(rate(...))` cho RPS; `count(up)` cho targets hiện diện |
| Error ratio trống dù không có lỗi | Chưa có 5xx Counter series | Bù numerator có điều kiện theo denominator |
| Error ratio NaN hoặc +Inf | Denominator bằng 0 | Kiểm tra total RPS, traffic guard |
| Một phương thức chiếm 100% dù có nhiều route | Aggregation/matching đã bỏ nhầm labels | So `by(service,route,method)` và raw query |
| Topk hơn 5 đường trong Graph | Tập top 5 thay đổi ở mỗi evaluation step | Giải thích temporal topk hoặc dùng instant ranking |
| Grafana báo No data nhưng Prometheus có kết quả | Sai data source, variables, time range, step | Query Inspector, Prometheus Table |
| Cardinality tăng sau thêm status/route | Số tổ hợp labels nhân lên | `prometheus_tsdb_head_series`, sample ingestion |
| Alert “traffic low” không firing dù job mất | Query ratio/rate rỗng, không có alert vector | `up == 0`, `absent(up)`, expected inventory |

### 18.1. Runbook tám bước

1. **Đọc nguồn đo:** có đúng Counter hoặc Timer `_count` cho HTTP server requests không?
2. **Xác minh labels:** `service`, `route/uri`, `method`, `status/code`, `environment` có tên và giá trị thật nào?
3. **Kiểm tra scrape:** `/targets`, `up`, last error, service discovery/relabeling và metric relabeling.
4. **Kiểm tra thời gian:** scrape interval, cửa sổ `[W]`, số samples và Counter resets.
5. **Tính rate per-series:** chạy `rate(counter[5m])` không aggregate, xem output từng instance.
6. **Tổng hợp lần lượt:** `sum by(service)` → `sum by(service,route)` → `sum by(service,route,method)`, đối chiếu tổng các chiều.
7. **Tách status:** so 5xx RPS, total RPS, error ratio; phân biệt zero, vector rỗng và thiếu target.
8. **Kiểm tra presentation/cost:** Grafana variables, query step, recording rules, cardinality, data source và alerts.

Đừng giải quyết mọi trường hợp No data bằng `or vector(0)`. Hãy tìm **chặng đầu tiên** dữ liệu khác kỳ vọng.

## 19. Câu hỏi và bài tập tự kiểm tra

1. Vì sao `http_requests_total` thô không phải RPS?
2. Phân biệt `rate(counter[5m])`, `increase(counter[1h])` và `irate(counter[2m])`.
3. Tại sao phải `rate()` trên từng Counter series trước `sum()` khi có nhiều replicas?
4. Viết query RPS theo mỗi `service` và `environment`.
5. Viết query RPS theo `service,route,method` cho riêng production.
6. Nếu ứng dụng dùng Spring Boot HTTP Timer, metric và route label thường là gì?
7. Khi `route="/orders/123"` và `route="/orders/124"` đều xuất ra metric, rủi ro gì xảy ra? Sửa bằng cách nào?
8. Vì sao `sum by(service,route)` và `sum by(service,route,method)` trả lời hai câu hỏi khác nhau?
9. Làm sao đếm 5xx requests/giây theo `service,route,method`?
10. Vì sao không thể dùng `count(rate(...))` để đo tổng requests?
11. Viết biểu thức tỷ lệ 5xx trên toàn service, tránh avg ratios của instances.
12. Tại sao ratio có thể rỗng nếu không có Counter series nào mang `status="500"`?
13. Khi nào một service có `up=0` nhưng vẫn có thể xử lý traffic thật?
14. Nếu `up` của cả job rỗng, có nghĩa là RPS thật bằng 0 không?
15. Cửa sổ `[15s]` với scrape 15s có vấn đề gì cho `rate()`?
16. Vì sao giảm Grafana Graph step không làm dữ liệu raw scrape dày hơn?
17. Viết query tính tỷ trọng RPS của từng instance trong tổng service; giải thích `group_left`.
18. Viết query lấy top 5 routes toàn hệ thống và top 3 routes theo mỗi service.
19. Với lab, tính checkout-a, checkout-b, catalog-a RPS và RPS toàn hệ thống.
20. Với lab, tính RPS POST checkout và tỷ lệ 5xx checkout.
21. Tại sao catalog trong lab có thể không xuất hiện ở query 5xx ratio nhưng vẫn có traffic?
22. Khi một exporter dừng, tại sao RPS giảm trong Prometheus chưa đủ chứng minh business traffic giảm?
23. Phân biệt metric ingestion từ ingress, application và client-side: điều gì có thể bị đếm trùng?
24. Nêu bốn panels nên có cạnh service RPS để hiểu hệ thống có đang bão hòa không.
25. Tính số series lý thuyết của 20 services × 10 instances × 30 routes × 5 methods × 5 status classes.
26. Thiết kế alert traffic quá thấp cho một dịch vụ có traffic 24/7, đồng thời có cảnh báo scrape failure riêng.

**Đáp án định hướng:**

- (1) Counter là tổng tích lũy, RPS là đạo hàm ước lượng/giây. (2) RPS trung bình / mức tăng ước lượng / tốc độ từ hai samples cuối.
- (3) Để xử lý resets từng series đúng. (4) `sum by(service,environment)(rate(counter[5m]))`. (5) Giữ thêm `route,method` và lọc `environment="prod"`.
- (6) `http_server_requests_seconds_count`, `uri`. (7) Cardinality và có thể lộ ID; dùng route template.
- (8) Một cái cộng methods trong route, một cái giữ từng method. (9) `sum by(service,route,method)(rate(counter{status=~"5.."}[5m]))`. (10) `count` đếm series.
- (11) `sum(rate(5xx))/sum(rate(all))` cùng labels và time window. (12) Tử số không có series để match. (13) Metrics exporter/network lỗi, app business vẫn chạy. (14) Không, có thể target không được quản lý.
- (15) Thường thiếu hai samples. (16) Step là nhịp đánh giá query, không phải scrape. (17) Per-instance rate chia on(service) group_left service rate.
- (18) `topk(5,sum by(service,route)(rate(...)))` và `topk by(service)(3,sum by(service,route)(rate(...)))`.
- (19) `10,4`, `17,0`, `7,6`, tổng `35 RPS`. (20) `7,4 RPS POST`; `7/137≈5,11%`. (21) Chưa có label combination 5xx, tử số rỗng.
- (22) Series có thể stale/không được thu; gateway vẫn có traffic. (23) Cùng request bị quan sát tại nhiều tầng hoặc retries. (24) Latency p95, 5xx ratio, CPU/threads, DB/queue saturation.
- (25) `150.000 series` khi mọi tổ hợp có mặt. (26) Rate thấp và điều kiện scrape hiện hữu; riêng `up==0`/`absent(up)` và inventory.

## 20. Checklist trước khi triển khai truy vấn vào production

- [ ] Xác định nguồn metric đếm **HTTP server requests** hay gateway/client requests; không gộp nhiều sources gây double counting.
- [ ] Đã xác minh tên metric thực, Counter semantics và route label (`route`/`uri`/`handler`).
- [ ] `service` và `environment` lấy từ metadata được quản trị rõ ràng; không trộn staging/prod khi không có chủ đích.
- [ ] `route` được chuẩn hóa thành **template**, không phải raw path mang IDs.
- [ ] `method`, `status` có tập giá trị hữu hạn; không đưa user/request/session/token vào labels.
- [ ] Dùng **`rate()` per-series trước `sum()`** để xử lý Counter resets.
- [ ] Giữ đúng labels `by(service)`, `by(service,route)`, `by(service,route,method)` theo câu hỏi vận hành.
- [ ] Khi lấy tỷ lệ lỗi, dùng `sum(error RPS)/sum(total RPS)`; không avg ratios per-instance theo request SLI.
- [ ] Có định nghĩa cho zero traffic, numerator absent, denominator absent, NaN và target DOWN.
- [ ] Dashboard hiển thị service RPS, route/method breakdown, 5xx rate/ratio, latency và saturation.
- [ ] Đã điều chỉnh window theo scrape interval; không nhầm Graph step với scrape cadence.
- [ ] Grafana `$__rate_interval` dùng đúng ngữ cảnh; recording/alerting rules dùng cửa sổ tường minh.
- [ ] Ghi nhận RPS theo instance và expected target count để nhận ra lệch tải/mất source.
- [ ] Topk có định nghĩa theo mỗi service hay toàn hệ thống; không hiểu nhầm time-varying topk trong Graph.
- [ ] Recording rules giữ đủ nhãn cần thiết nhưng không bùng nổ cardinality.
- [ ] Có cảnh báo riêng cho scrape failure/job missing; traffic low alert chỉ dành cho service được kỳ vọng có traffic.
- [ ] Xem xét series counts, TSDB cardinality, query latency và query_range step trước khi nhân rộng dashboard.
- [ ] Bảo vệ endpoint metrics/API và không để các nhãn tiết lộ PII/secrets.

## 21. Tài liệu tham khảo và kết luận

Đối chiếu theo **phiên bản** Prometheus, exporter và framework đang vận hành:

- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate()`, `increase()`, `irate()`, Counter reset handling.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, `topk`, vector matching và `group_left`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selector labels, range vectors, lookback và staleness.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — đếm events, nhãn và ranh giới nguồn quan sát.
- [Prometheus — Naming practices](https://prometheus.io/docs/practices/naming/) — đơn vị, metric names và labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
- [Spring Boot Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — HTTP server observations và Prometheus registry.
- [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboard query variables và rate interval.

**Kết luận:** Muốn tính lưu lượng HTTP theo từng cấp, hãy bắt đầu từ **Counter đếm requests đúng nguồn**, dùng **`rate(counter[W])` theo từng series**, rồi **`sum by(service)`**, **`sum by(service,route)`** hoặc **`sum by(service,route,method)`**. Nhãn route phải là template, các labels service/environment phải đáng tin cậy; query rate rỗng khác RPS thật bằng 0. Đặt throughput cạnh lỗi, độ trễ và saturation, đồng thời kiểm tra `up`/target inventory để không nhầm mất giám sát với giảm traffic.
