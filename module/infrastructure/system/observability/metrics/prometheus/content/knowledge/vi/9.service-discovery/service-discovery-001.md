# Đích tĩnh và nhãn bổ sung trong `static_configs`

## 1. Đích tĩnh giải quyết nhu cầu gì?

Prometheus thu thập metrics theo mô hình **pull**: theo chu kỳ, Prometheus chủ động gửi HTTP request tới endpoint của ứng dụng hoặc exporter, thường là `/metrics`. Muốn scrape, trước tiên Prometheus phải biết **địa chỉ của các targets** — những endpoints cần theo dõi.

`static_configs` là cách khai báo danh sách targets trực tiếp trong cấu hình Prometheus. Nó thích hợp cho self-scrape, bài thực hành, các exporter có địa chỉ ít thay đổi và hạ tầng có danh sách endpoints được quản lý thủ công. Ngoài danh sách `targets`, mỗi nhóm đích tĩnh có thể mang **labels bổ sung** như `service`, `environment`, `team` hoặc `region`. Những nhãn này cho phép phân tích, tạo dashboard và định tuyến cảnh báo theo bối cảnh vận hành.

Bài thuộc chương **Khám phá dịch vụ** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Nắm vững static targets là nền tảng để vận hành toàn bộ luồng **discovery → target relabeling → scrape → metric relabeling → TSDB → PromQL → Grafana/recording/alerting rules**, cũng như chuyển tiếp sang file-based, DNS hoặc Kubernetes service discovery khi hệ thống mở rộng.

Sau bài, người học có thể:

- Viết cấu hình `scrape_configs` chứa một hoặc nhiều static target groups.
- Dùng `labels` trong từng group để gắn ngữ cảnh chung cho những targets tương ứng.
- Giải thích nguồn gốc `job`, `instance` và khác biệt giữa nhãn target và nhãn do ứng dụng xuất.
- Phân biệt `relabel_configs` (trước scrape) với `metric_relabel_configs` (sau scrape).
- Xác minh bằng `/targets`, HTTP API và PromQL `up`; nhận diện lỗi DNS, port, labels và cấu hình chưa được nạp.
- Lựa chọn nhãn ít biến động, có cardinality hợp lý và không chứa thông tin nhạy cảm.

## 2. Cú pháp cơ bản của `static_configs`

Ví dụ tối thiểu để Prometheus tự thu thập metrics của chính nó:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - "localhost:9090"
~~~

| Khóa cấu hình | Ý nghĩa |
| --- | --- |
| `global.scrape_interval` | Chu kỳ scrape mặc định nếu job không override |
| `scrape_configs` | Danh sách các scrape jobs |
| `job_name` | Tên job, mặc định sinh label `job` của target |
| `metrics_path` | Đường dẫn lấy metrics, mặc định là `/metrics` |
| `static_configs` | Danh sách những nhóm static targets |
| `targets` | Mảng các địa chỉ endpoint được scrape, thường là `host:port` |
| `labels` | Các nhãn chung được gắn vào những targets trong cùng group |

**Một phần tử của `static_configs` là một static target group.** Một job có thể chứa nhiều groups, và một group có nhiều targets. Mỗi target được scrape riêng dù dùng chung labels.

### 2.1. Target là địa chỉ, không phải URL đầy đủ

~~~yaml
scrape_configs:
  - job_name: node-exporters
    static_configs:
      - targets:
          - "node-a.internal.example:9100"
          - "node-b.internal.example:9100"
          - "10.10.20.30:9100"
~~~

Mục `targets` thông thường chứa hostname/IP kèm cổng; không nhập `https://host:port/metrics` trực tiếp vào đó. Nếu muốn dùng HTTPS, đường dẫn khác hoặc timeout cụ thể, đặt các thuộc tính đó **ở cấp job**:

~~~yaml
scrape_configs:
  - job_name: secure-exporters
    scheme: https
    metrics_path: /custom/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "metrics-a.internal.example:9443"
          - "metrics-b.internal.example:9443"
~~~

Khi ấy Prometheus dùng URL như `https://metrics-a.internal.example:9443/custom/metrics`. Các targets cần `scheme`, `metrics_path`, chứng thực, TLS hoặc lịch scrape khác nhau nên được **tách jobs** cho dễ kiểm soát. Label trong `static_configs.labels` không thể thay thế khóa cấu hình `scrape_timeout` hoặc `scheme`.

**Quy tắc địa chỉ:** endpoint phải có thể được truy cập **từ môi trường chạy Prometheus**, không chỉ từ trình duyệt máy người học.

### 2.2. Vì sao `localhost` thường gây nhầm?

`localhost:9090` là hợp lý để **self-scrape Prometheus**: process đang chạy sẽ truy cập lại chính cổng HTTP của mình. Nhưng khi Prometheus chạy trong Docker container, `localhost:8000` là cổng 8000 bên trong **container Prometheus**, không phải trong container ứng dụng. Với Docker Compose, nếu ứng dụng mang tên service `sample-app` và chạy cùng mạng, target đúng thường là `sample-app:8000`.

Tương tự trong Kubernetes, `localhost` của Pod Prometheus không tự trỏ sang Pod exporter. Nếu target là IP hoặc hostname của môi trường khác, phải xét DNS, firewall, network policy, TLS và cổng mạng từ vị trí scraper.

## 3. Gắn nhãn bổ sung bằng `static_configs.labels`

### 3.1. Nhiều targets dùng chung labels

Giả sử ba replicas checkout ở môi trường staging:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    static_configs:
      - targets:
          - "checkout-01.internal.example:8000"
          - "checkout-02.internal.example:8000"
          - "checkout-03.internal.example:8000"
        labels:
          service: checkout
          environment: staging
          team: payments
~~~

Tất cả ba targets được gắn `service="checkout"`, `environment="staging"` và `team="payments"`. Chúng vẫn có địa chỉ `instance` khác nhau; ba endpoint riêng sẽ nhận các lần HTTP scrape riêng. Thông tin `team` hoặc `environment` không nhất thiết phải được instrument trong ứng dụng.

Giả sử exporter ở target đầu tiên phát:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/checkout",result="success"} 1250
~~~

Khi Prometheus ingest, series có thể mang đầy đủ nhãn:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="checkout-01.internal.example:8000",
  service="checkout",
  environment="staging",
  team="payments",
  route="/checkout",
  result="success"
} 1250
~~~

Đây là biểu diễn **nhiều dòng để giải thích**. Tên metric và **toàn bộ labels** tạo thành định danh series; giá trị `1250` là sample của Counter tại lần scrape.

### 3.2. Nhiều nhóm tĩnh trong cùng một job

Nếu nhóm staging và production có cùng giao thức, path, timeout và scrape interval nhưng khác nhãn môi trường, dùng hai groups:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - "staging-checkout-01.internal.example:8000"
          - "staging-checkout-02.internal.example:8000"
        labels:
          service: checkout
          environment: staging
          team: payments

      - targets:
          - "prod-checkout-01.internal.example:8000"
          - "prod-checkout-02.internal.example:8000"
        labels:
          service: checkout
          environment: production
          team: payments
~~~

Vẫn chỉ có **một** `job_name: checkout-api`; các static groups khác nhau cung cấp labels riêng. Trong production, nếu cần mTLS, credentials, scrape policy hoặc interval khác staging, cân nhắc **tách hai scrape jobs**. Label `environment` không tự đổi cơ chế bảo mật cho từng target.

### 3.3. Vai trò của `job` và `instance`

| Label | Nguồn thông thường | Vai trò |
| --- | --- | --- |
| `job` | Từ `job_name`, trừ khi target relabeling điều chỉnh | Nhóm các targets được cấu hình scrape |
| `instance` | Mặc định dùng địa chỉ target sau target relabeling, nếu chưa được gán | Nhận diện từng target |
| `service` | `static_configs.labels` hoặc metadata discovery | Nhóm theo dịch vụ để tính SLI/traffic |
| `environment` | Nhãn tĩnh/discovery | Phân biệt dev, staging, production |
| `team` | Nhãn tĩnh/discovery | Chủ sở hữu vận hành |
| `route`, `result` | Thường do ứng dụng xuất ở endpoint `/metrics` | Đặc trưng của phép đo nghiệp vụ |

`job` và `instance` rất hữu ích để định vị lỗi:

~~~promql
up{job="checkout-api",instance="checkout-01.internal.example:8000"}
~~~

Có thể override `job` hoặc `instance` bằng relabeling/nhãn cố định theo chủ đích, nhưng cần giữ **định danh phân biệt được targets**. Không gán cùng một `instance` cho nhiều replicas rồi vô tình khiến các series có bộ labels giống nhau, tạo xung đột dữ liệu hoặc làm khó phát hiện instance hỏng.

## 4. Thứ tự target discovery, relabeling và scrape

~~~mermaid
flowchart TD
    SC["static_configs: targets + labels"] --> T["Target labels: __address__, job, custom labels"]
    T --> R["relabel_configs: target relabeling"]
    R --> K{"Target có được giữ?"}
    K -->|Không| D["Không gửi scrape tới target này"]
    K -->|Có| H["HTTP GET /metrics"]
    H --> X["Exporter trả tên metric, labels, values"]
    X --> M["Ghép target labels, xử lý collision"]
    M --> MR["metric_relabel_configs: xử lý samples trước ingest"]
    MR --> TS[("TSDB lưu series/samples")]
    TS --> Q["PromQL / Grafana / rules"]
~~~

Thứ tự khái quát:

1. Prometheus đọc `static_configs` và xây danh sách các targets cùng nhãn khai báo.
2. Nó có các nhãn đặc biệt dùng nội bộ như `__address__`, cùng thông tin job và labels tùy chỉnh.
3. `relabel_configs` chạy **trước scrape**, có thể đổi địa chỉ, sửa nhãn hoặc loại target.
4. Với target được giữ, scraper gửi request HTTP đến endpoint và nhận exposition.
5. Nhãn từ target và từ metric được kết hợp; các nhãn trùng tên được xử lý theo `honor_labels`.
6. `metric_relabel_configs` chạy **sau scrape, trước ingest**, có thể lọc metrics hoặc sửa nhãn.
7. Samples còn lại được ghi vào TSDB để PromQL, Grafana, recording/alerting rules sử dụng.

Các nhãn đặc biệt có tiền tố `__` như `__address__` là nhãn phục vụ pipeline; thường không xuất hiện trên samples lưu trong TSDB. Muốn giữ metadata cần dùng relabeling ánh xạ nó sang label công khai có ý nghĩa.

### 4.1. Target relabeling và metric relabeling khác nhau

| | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Thời điểm | Trước HTTP scrape | Sau HTTP scrape, trước TSDB ingest |
| Đối tượng | Targets và nhãn target | Samples/nhãn metric |
| Có thể bỏ cả HTTP request không? | Có | Không; endpoint đã được tải về |
| Ví dụ | Giữ lại targets production, chuẩn hóa `instance` | Drop metrics debug không cần lưu |

Ví dụ chỉ giữ targets có `environment="production"`:

~~~yaml
scrape_configs:
  - job_name: checkout-production-only
    static_configs:
      - targets: ["prod-01.internal.example:8000"]
        labels:
          environment: production
      - targets: ["staging-01.internal.example:8000"]
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

Target staging bị loại **trước khi scraper kết nối**. Với danh sách nhỏ đã biết trước, đưa riêng target production vào `static_configs` sẽ đơn giản hơn; ví dụ chỉ nhằm minh họa thứ tự relabeling.

### 4.2. Khi target label va chạm với label của exporter

Giả sử exporter xuất:

~~~text
checkout_requests_total{environment="local",route="/checkout"} 100
~~~

Nhưng cấu hình target có `environment="production"`. Mặc định `honor_labels: false`, label của target được ưu tiên; label trùng từ exposition có thể được đổi thành `exported_environment="local"`. Nếu `honor_labels: true`, label do exporter xuất được ưu tiên khi trùng tên và target label xung đột không được dùng cho series đó.

Điều này có thể làm dashboard hoặc alerts lọc sai môi trường. Nên **phân quyền sở hữu labels**: hạ tầng quản lý `environment` và `team`, ứng dụng quản lý `route`/`result`. Chỉ dùng `honor_labels` khi hiểu rõ tác động.

### 4.3. PromQL aggregation không sửa nhãn đã lưu

~~~promql
# Tổng request/giây theo service và môi trường.
sum by (service, environment) (
  rate(checkout_requests_total[5m])
)
~~~

Query này tổng hợp **kết quả** theo labels, không đổi nhãn của raw series trong TSDB. Nếu metric có `user_id` hay `request_id` nhạy cảm, phép `sum by` không xóa dữ liệu đã ingest. Cần sửa instrumentation/ingest policy từ nguồn.

## 5. Truy vấn trên những targets tĩnh

### 5.1. Metric `up` và ý nghĩa của việc “target tồn tại”

Giả sử ba targets checkout đã được nạp, kết quả:

~~~text
up{job="checkout-api",instance="checkout-01.internal.example:8000",environment="staging"} 1
up{job="checkout-api",instance="checkout-02.internal.example:8000",environment="staging"} 1
up{job="checkout-api",instance="checkout-03.internal.example:8000",environment="staging"} 0
~~~

`up = 1` nghĩa là scrape gần nhất thành công; `up = 0` nghĩa là scrape thất bại. `up = 1` **không** chứng minh nghiệp vụ checkout không lỗi HTTP 500.

~~~promql
# Targets đang scrape thất bại.
up{job="checkout-api"} == 0

# Số targets có series up theo environment.
count by (environment) (up{job="checkout-api"})

# Tổng số targets scrape thành công theo environment.
sum by (environment) (up{job="checkout-api"})

# Thời gian scrape gần nhất (giây).
scrape_duration_seconds{job="checkout-api"}

# Số mẫu trong lần scrape gần nhất.
scrape_samples_scraped{job="checkout-api"}

# Timestamp của sample up được chọn (Unix seconds).
timestamp(up{job="checkout-api"})
~~~

**Chú ý:** `count(up)` đếm số series `up` có mặt, bao gồm cả giá trị 0; `sum(up)` cộng các giá trị 0/1 đang có. Nếu một target bị xóa hẳn khỏi cấu hình, series `up` của nó có thể trở nên stale và **biến mất** khỏi instant query, không phải tiếp tục trả 0. Muốn phát hiện thiếu replicas, phải so với số targets kỳ vọng hoặc theo dõi từ nguồn discovery độc lập.

### 5.2. Labels tĩnh hỗ trợ tổng hợp PromQL

Ứng dụng xuất Counter `checkout_requests_total{route="/checkout",result="success"}`; Prometheus bổ sung labels `service` và `environment`:

~~~promql
# Tốc độ request/giây theo service và environment.
sum by (service, environment) (
  rate(checkout_requests_total[5m])
)

# Tốc độ lỗi theo instance.
sum by (service, instance) (
  rate(checkout_requests_total{result="error"}[5m])
)

# Tổng số request tăng thêm trong 10 phút (ước lượng).
sum by (environment) (
  increase(checkout_requests_total{route="/checkout"}[10m])
)
~~~

Counter có thể reset mỗi khi instance restart; vì thế **`rate()`/`increase()` phải được tính theo từng series trước khi `sum()`**. Lấy tổng Counter thô rồi mới tính tốc độ có thể che hoặc tạo ra biến động sai khi các replicas restart độc lập.

### 5.3. Vì sao thay nhãn tĩnh tạo một series mới?

Series identity là **metric name + toàn bộ labels**. Thay `environment="staging"` thành `environment="production"` trong cấu hình không thay đổi lịch sử đã lưu; lần scrape mới sẽ tạo series mang nhãn mới. Dữ liệu cũ có thể vẫn được truy vấn trong phạm vi retention nhưng series cũ không nhận samples mới nữa.

Do đó labels phải có ngữ nghĩa rõ ràng và **ổn định theo thời gian**. Những thay đổi vô tình ở `team`, `region` hoặc `instance` có thể gây churn, tăng series lưu trữ, làm biểu đồ có nhiều đường hoặc bị “đứt” theo từng nhóm.

## 6. Lab Docker Compose: hai jobs và nhãn tĩnh

Lab minh họa **Prometheus self-scrape** và **một ứng dụng Python phát metrics**. Tất cả các file dưới đây là ví dụ người học tạo trong **thư mục lab riêng**, không phải tệp cần ghi thêm trong module tài liệu. Yêu cầu Docker/Compose và khả năng tải image cùng thư viện `prometheus-client`.

### 6.1. File `app.py`

~~~python
import random
import time
from prometheus_client import Counter, Gauge, start_http_server

REQUESTS = Counter(
    "checkout_requests",
    "Total completed simulated checkout requests.",
    ["route", "result"],
)
IN_FLIGHT = Gauge(
    "checkout_requests_in_flight",
    "Number of requests being processed.",
)

REQUESTS.labels(route="/checkout", result="success")
REQUESTS.labels(route="/checkout", result="error")
start_http_server(8000, addr="0.0.0.0")

while True:
    IN_FLIGHT.inc()
    try:
        time.sleep(random.uniform(0.05, 0.3))
        result = "error" if random.random() < 0.1 else "success"
        REQUESTS.labels(route="/checkout", result=result).inc()
    finally:
        IN_FLIGHT.dec()
    time.sleep(0.3)
~~~

Đáng chú ý: ứng dụng chỉ instrument labels `route` và `result`. Các nhãn `environment`, `team`, `job` và `instance` sẽ được Prometheus bổ sung khi scrape.

### 6.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          environment: lab
          team: platform

  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - "sample-app:8000"
        labels:
          service: checkout
          environment: lab
          team: payments
~~~

**Giải thích:** `localhost:9090` ở job `prometheus` dùng để self-scrape từ chính container Prometheus. `sample-app:8000` ở job `checkout-api` là tên service trong Docker Compose, có thể phân giải trong mạng Compose. Những labels trong cấu hình là cố định cho group, không phải dữ liệu phát từ ứng dụng.

### 6.3. File `compose.yaml`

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

volumes:
  prometheus-data:
~~~

Trong lab, bind port về `127.0.0.1` để tránh vô tình công bố endpoint ra mạng ngoài. Hai containers trong cùng Compose network vẫn có thể trao đổi qua hostname service. Không sử dụng cấu hình mở HTTP API không có bảo vệ trên Internet; production nên pin phiên bản image, build dependencies cố định, bảo vệ network/API và cấp đủ tài nguyên/retention.

Khởi chạy từ thư mục có ba file:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 prometheus
~~~

Kiểm tra cấu hình trong container:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check config` kiểm tra cú pháp và cấu trúc nhưng **không** chứng minh target có thể kết nối. Ứng dụng Python cần cài dependency khi container lần đầu chạy; target có thể tạm thời `DOWN` trước khi `sample-app` thực sự sẵn sàng.

### 6.4. Kiểm tra Targets và nhãn trong Prometheus

Mở từ host:

~~~text
http://127.0.0.1:9090/targets
~~~

| Job | Endpoint scrape | Nhãn cần thấy |
| --- | --- | --- |
| `prometheus` | `http://localhost:9090/metrics` | `job="prometheus"`, `instance="localhost:9090"`, `environment="lab"`, `team="platform"` |
| `checkout-api` | `http://sample-app:8000/metrics` | `job="checkout-api"`, `instance="sample-app:8000"`, `service="checkout"`, `environment="lab"`, `team="payments"` |

Sau khi ứng dụng sẵn sàng và scrape thành công, cả hai targets nên hiển thị **UP**. Có thể kiểm tra ngay trong PromQL:

~~~promql
up

up{job="checkout-api",service="checkout",environment="lab"}

checkout_requests_total{job="checkout-api"}

sum by (service, environment) (
  rate(checkout_requests_total{job="checkout-api"}[1m])
)

checkout_requests_in_flight{job="checkout-api"}
~~~

Với một metric Counter, cần có ít nhất hai samples thích hợp trong cửa sổ trước khi `rate()` trả kết quả có ích. Vì lab scrape 10 giây/lần, chờ vài vòng rồi kiểm tra truy vấn. Kết quả raw `checkout_requests_total` có thể tách thành series `result="success"` và `result="error"`; chúng đều mang labels target từ `static_configs`.

Kiểm tra API:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
~~~

Một target active trong API thường có các trường `discoveredLabels`, `labels`, `scrapeUrl`, `health`, `lastError`. Nội dung thay đổi theo phiên bản Prometheus; hãy đối chiếu labels **trước/sau relabeling** và lỗi của lần scrape thực tế.

### 6.5. Thử đổi nhãn và hiểu series churn

Trong **lab**, đổi `team: payments` thành `team: checkout-platform` ở `prometheus.yml` rồi kiểm tra và nạp lại:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
~~~

Sau một vài vòng scrape, chạy `checkout_requests_total{job="checkout-api"}`. Bạn sẽ thấy series mới với `team="checkout-platform"`. Series cũ mang `team="payments"` có thể vẫn xem được trên biểu đồ quá khứ nhưng sẽ ngừng nhận samples mới.

**Vì sao?** Việc thay target label tạo một **series identity khác**. Prometheus không cập nhật nhãn quá khứ đã lưu trong TSDB. Hãy tránh thay labels không cần thiết trong production để giảm churn.

Kết thúc lab:

~~~bash
docker compose down
~~~

`docker compose down` mặc định **không xóa named volumes**; dữ liệu của lab có thể được giữ. Không thêm tùy chọn xóa volume nếu cần bảo toàn TSDB.

## 7. Giới hạn của danh sách targets tĩnh

`static_configs` phù hợp cho số lượng endpoints ít và tương đối ổn định, nhưng không tự động thêm/xóa địa chỉ khi:

- Kubernetes Pod được thay bằng Pod có IP mới.
- Autoscaling tạo hoặc xóa replicas.
- Hạ tầng VM/chuyển vùng thay đổi DNS hoặc port.
- Một đội vận hành quản lý hàng trăm/millions endpoints và không thể cập nhật YAML thủ công.

**Cẩn trọng với load balancer:** scrape một địa chỉ đứng trước nhiều replicas **không** đồng nghĩa đang thu thập riêng mọi replica. Mỗi lần scrape có thể tới một backend khác; Counter từ những replicas độc lập có thể lên/xuống bất thường trong cùng series `instance`, làm sai `rate()`. Khi cần metrics ở cấp replica, scrape **từng replica** với nhãn nhận diện ổn định.

### 7.1. So sánh các cách khám phá targets

| Cơ chế | Cách có danh sách targets | Sử dụng khi nào? |
| --- | --- | --- |
| `static_configs` | Targets và labels viết trực tiếp trong `prometheus.yml` | Self-scrape, lab, dịch vụ ít biến động |
| `file_sd_configs` | Đọc target groups từ file JSON/YAML, tự cập nhật theo cơ chế file watch/refresh | Có hệ thống tự sinh danh sách endpoints |
| `dns_sd_configs` | Lấy targets từ DNS records | Endpoints được công bố động bằng DNS phù hợp |
| `kubernetes_sd_configs` | Discovery bằng Kubernetes API và metadata | Pods/services/endpoints biến động thường xuyên |
| Cloud discovery khác | Lấy danh sách qua API của nền tảng | VM, autoscaling hoặc cloud-native |

Chuyển sang dynamic discovery không làm mất yêu cầu thiết kế labels. Các metadata discovery phải được map qua `relabel_configs` thành những nhãn an toàn và ít churn; không tự động lưu toàn bộ metadata có cardinality cao vào TSDB.

### 7.2. Ví dụ ý tưởng tương đương bằng file SD

Với `file_sd_configs`, thay vì khai báo toàn bộ targets trong `prometheus.yml`, có thể tham chiếu file:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/checkout-targets.json
        refresh_interval: 1m
~~~

Nội dung file `checkout-targets.json`:

~~~json
[
  {
    "targets": [
      "checkout-01.internal.example:8000",
      "checkout-02.internal.example:8000"
    ],
    "labels": {
      "service": "checkout",
      "environment": "staging",
      "team": "payments"
    }
  }
]
~~~

Cấu trúc target group **targets + labels** tương tự `static_configs`, nhưng nguồn danh sách nằm trong file bên ngoài. Nếu dùng Docker/Kubernetes, phải mount file tại **đường dẫn mà Prometheus process nhìn thấy** và cấp quyền đọc phù hợp. Không cấu hình scrape trùng cùng endpoints ở cả static và file discovery nếu không thực sự muốn ingest trùng lặp.

## 8. Cardinality và an toàn dữ liệu của labels

Nhãn tĩnh được gắn vào nhiều metrics của một target. Nếu một exporter công bố 500 series và Prometheus scrape 10 instances, có thể có khoảng 5.000 series phân biệt bằng `instance`. Thêm nhãn `environment="production"` cố định không tự nhân số series hiện tại lên hai lần; nhưng thay giá trị nhãn sẽ tạo **series mới**, tăng churn trong lịch sử.

Ví dụ 20 instances × 50 route templates × 5 status classes = **5.000 series** nếu mọi tổ hợp xuất hiện. Scrape mỗi 15 giây tương đương khoảng **20.000 samples/phút** cho một metric ấy khi tất cả series liên tục được xuất, chưa tính những metrics khác và overhead.

| Label | Nên làm gì? | Ghi chú |
| --- | --- | --- |
| `service` | Dùng tên được quản lý, ổn định | Phục vụ tổng hợp SLI |
| `environment` | Dùng tập nhỏ: dev/staging/production | Phân tích và kiểm tra khác biệt môi trường |
| `team` | Dùng khi cần routing/ownership | Cần quy ước rõ khi thay chủ sở hữu |
| `region`/`cluster` | Dùng khi có nhu cầu phân tích vùng/cụm | Giới hạn tập giá trị |
| `instance` | Giữ phân biệt targets; ưu tiên mặc định khi phù hợp | Không gán một giá trị cho mọi replicas |
| `user_id`, `request_id`, `email` | **Không đưa vào labels** | Dễ lộ PII và cardinality cao |
| `password`, `token`, `api_key` | **Tuyệt đối không đưa vào labels** | Có thể bị lưu trong TSDB/API/alerts |
| `deployment_id` đổi liên tục | Cân nhắc kỹ | Tạo series churn không cần thiết |

Đừng coi `static_configs.labels` là nơi lưu credential. Những thông tin xác thực khi scrape cần được cấu hình trong các trường chuyên biệt như `basic_auth.password_file` hoặc `authorization.credentials_file`, với quyền filesystem phù hợp và đường truyền bảo mật.

## 9. Khắc phục sự cố theo từng chặng

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra/xử lý |
| --- | --- | --- |
| `promtool check config` báo lỗi | YAML indent sai, `labels` ở sai mức, `targets` không phải danh sách | Sửa cấu trúc scrape job/static group |
| Job không thấy trên `/targets` | Cấu hình không được nạp, mount nhầm file, chưa reload | Kiểm tra `--config.file`, logs, trạng thái config |
| Target tồn tại nhưng `DOWN` | DNS, port, timeout, TLS/auth, endpoint HTTP trả lỗi | Xem `lastError` và `scrapeUrl` |
| Target là `localhost` trong container | Địa chỉ trỏ về Prometheus container | Thay bằng hostname/địa chỉ reachable từ Prometheus |
| `UP` nhưng không có metric app | Ứng dụng chưa xuất metric, metric relabel drop, selector sai | Kiểm tra `/metrics`, raw metric, `metric_relabel_configs` |
| `service`/`environment` bị thiếu | Đặt labels sai group, target relabel drop | Đối chiếu `discoveredLabels` và `labels` |
| Nhãn `environment` mâu thuẫn | Collision với label do exporter xuất; `honor_labels` | Quy định nguồn nhãn; quan sát `exported_environment` |
| Query `up{job="..."}` rỗng | Tên job sai, target bị drop/chưa scrape hoặc stale | Xem raw `up` và Targets |
| Counter có spike/reset khi scrape một LB | Mỗi lần scrape tới replica khác | Scrape riêng từng replica, không dùng chung identity |
| Dashboard có đường cũ và mới khi đổi team | Đổi nhãn làm đổi series identity | Hạn chế label churn, kiểm tra time range |
| TSDB/CPU tăng sau thêm targets | Quá nhiều series, labels động hoặc scrape trùng | Xem `prometheus_tsdb_head_series`, scrape samples, config |

**Quy trình điều tra nhanh:** trước tiên kiểm tra config và target discovery, tiếp đến target labels và trạng thái `up`, sau đó raw metrics, PromQL, Grafana và rules. Không sửa biểu thức `rate()` khi nguyên nhân thực sự là target address sai hoặc không scrape được.

## 10. Tích hợp với recording và alerting rules

### 10.1. Recording rule tận dụng labels tĩnh

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

Recording rule tạo series mới mang tốc độ `requests/second` theo `service` và `environment`. Nó không biến Counter nguồn thành Counter khác; đây là đại lượng có thể tăng/giảm. Cần kiểm soát labels của kết quả để tránh phát sinh thêm cardinality lớn.

### 10.2. Alerting rule cho target DOWN

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutTargetDown
        expr: |
          up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được checkout tại {{ $labels.instance }}"
          description: "Environment={{ $labels.environment }}; xem Targets để kiểm tra endpoint."
~~~

Prometheus đánh giá rule và gửi alerts đến Alertmanager theo cấu hình; Alertmanager có thể route theo `team`, `severity` hoặc `environment` nếu các labels tương ứng có mặt trong alert.

**Giới hạn:** nếu target bị loại hẳn khỏi cấu hình, có thể **không có series `up=0`** để kích hoạt alert này. Nếu Prometheus dừng hoàn toàn, nó cũng không thể tự đánh giá và gửi alert. Production nên có các điều kiện expected targets/replicas hoặc giám sát bên ngoài thích hợp.

### 10.3. Grafana phân tích theo môi trường

~~~promql
sum by (service, environment) (
  rate(checkout_requests_total{job="checkout-api"}[5m])
)
~~~

Với labels từ static groups, Grafana có thể vẽ một đường request rate cho mỗi `service/environment` mà ứng dụng không cần tự biết địa điểm triển khai. Nếu biểu đồ `No data`, thử raw metric trên Prometheus, xác minh labels và range trước khi điều chỉnh Grafana.

## 11. Bài tập và câu hỏi tự kiểm tra

**Bài 1.** Viết một job `inventory-api` chứa hai targets staging và hai targets production, đều có `service=inventory`, `team=core` nhưng khác `environment`. Vì sao dùng hai groups trong cùng job?

**Bài 2.** Ứng dụng chỉ xuất `http_requests_total{route="/health",status="200"}`. Job có `job_name: inventory-api`, target `inventory-01:8000` và nhãn tĩnh `environment: staging`. Kết quả có thể mang những labels nào sau scrape?

**Bài 3.** Prometheus và exporter chạy trong hai containers trên cùng Compose network. Tại sao `targets: ["localhost:8000"]` thất bại dù browser host mở `http://localhost:8000/metrics`?

**Bài 4.** `static_configs` có staging và production targets, nhưng `relabel_configs` chỉ giữ `environment="production"`. Những targets nào còn được HTTP scrape?

**Bài 5.** Exporter xuất `environment="local"` trong khi static group đặt `environment="production"`. Phân biệt `honor_labels: false` và `honor_labels: true`.

**Bài 6.** Một metric có 12 instances × 20 route templates × 4 status classes. Tính tổng series tối đa và samples/phút nếu tất cả series được xuất mỗi 30 giây.

**Bài 7.** Vì sao đổi `team` từ `payments` thành `checkout-platform` tạo series mới? Dữ liệu cũ có bị viết lại không?

**Bài 8.** Vì sao alert `up{job="checkout-api"} == 0` không chắc phát hiện tất cả targets bị xóa khỏi config? Gợi ý một nguồn đối chiếu độc lập.

**Bài 9.** Vì sao scrape một load balancer trước ba replicas có thể khiến Counter biến động bất thường? Cần thay đổi mô hình target thế nào?

**Bài 10.** Khi nào nên chuyển từ `static_configs` sang `file_sd_configs` hoặc Kubernetes service discovery?

**Gợi ý đáp án:** (1) Nhóm theo labels chung; một job vẫn dùng cùng scrape settings. (2) `route`/`status` từ app, `job`/`instance` mặc định, `environment` từ static group. (3) `localhost` trỏ về namespace mạng của container Prometheus. (4) Chỉ production. (5) Mặc định target label được giữ và metric label có thể đổi thành `exported_environment`; `honor_labels: true` ưu tiên giá trị exporter. (6) `12 × 20 × 4 = 960 series`, hai lần scrape/phút ≈ **1.920 samples/phút**. (7) Labels là thành phần identity, lịch sử không được đổi. (8) Target mất khỏi danh sách sẽ không còn `up=0`, cần expected-replica/discovery source hoặc giám sát ngoài. (9) Các replicas có Counter độc lập, nên scrape từng replica và giữ `instance` riêng. (10) Khi số địa chỉ/replicas đổi liên tục, cần cập nhật tự động hoặc có metadata discovery hữu ích.

## 12. Kết luận và tài liệu tham khảo

`static_configs` là cơ chế đơn giản nhất để cung cấp **targets + labels** cho Prometheus. Mỗi static group gom những targets có labels chung, còn mỗi scrape job quy định cách tiếp cận endpoint (interval, scheme, path, authentication...). Các labels tĩnh trở thành một phần của series identity và là chìa khóa để phân tích theo service, environment, region và team, nhưng cần tránh secrets, PII và biến động nhãn quá nhiều.

Hãy nhớ pipeline **static targets → target relabeling → scrape → ghép labels → metric relabeling → TSDB → PromQL**. Xác minh trên `/targets` và `up` trước khi kết luận query hoặc Grafana bị lỗi. Khi hạ tầng autoscaling, chuyển sang dynamic discovery nhưng vẫn giữ các nguyên tắc về labels, cardinality và định danh instance.

Tài liệu Prometheus chính thức để đối chiếu cú pháp theo phiên bản đang sử dụng:

- [Configuration: scrape_config, static_config, relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [File-based service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config).
- [Metric and label naming practices](https://prometheus.io/docs/practices/naming/).
