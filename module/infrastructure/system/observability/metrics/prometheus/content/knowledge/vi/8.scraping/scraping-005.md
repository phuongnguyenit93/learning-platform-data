# Nhãn do đích cung cấp, nhãn do Prometheus thêm và honor_labels

## 1. Mục tiêu và bối cảnh

Khi Prometheus scrape một endpoint `/metrics`, mỗi chuỗi thời gian được định danh bởi **tên metric và toàn bộ tập nhãn (labels)**. Một số nhãn xuất hiện ngay trong dữ liệu mà ứng dụng hoặc exporter trả về; số khác được Prometheus gắn vào từ cấu hình scrape, thông tin service discovery và target relabeling. Nếu hai phía cùng định nghĩa một tên nhãn, Prometheus cần một quy tắc xác định giá trị nào được giữ.

Bài học thuộc chương **Thu thập** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Việc hiểu nhãn là nền tảng để vận hành luồng thu thập metrics dạng chuỗi thời gian, scrape, discovery và relabeling; viết PromQL đúng; thiết kế recording/alerting rules, dashboard Grafana; đồng thời kiểm soát TSDB, hiệu năng và cardinality.

Sau bài học, bạn cần có khả năng:

1. Phân biệt **nhãn do target/exporter cung cấp** với **nhãn do Prometheus gắn trong quá trình scrape**.
2. Giải thích cách tạo nhãn mặc định `job` và `instance`, cùng vai trò của những nhãn nội bộ bắt đầu bằng `__`.
3. Dự đoán kết quả khi hai phía cùng cung cấp `job`, `instance`, `team` hoặc một nhãn tùy chỉnh.
4. Sử dụng `honor_labels: false` (mặc định) và `honor_labels: true` đúng trường hợp.
5. Phân biệt `relabel_configs`, `metric_relabel_configs` và `external_labels`; biết phạm vi ảnh hưởng của từng cơ chế.
6. Chẩn đoán chuỗi metric có nhãn bất ngờ, query không khớp hoặc cardinality tăng sau thay đổi.

## 2. Nhãn của một time series đến từ đâu?

Một dòng metric ở endpoint có thể trông như sau:

~~~text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_code="200"} 15349
~~~

Exporter cung cấp:

- **Tên metric:** `http_requests_total`.
- **Nhãn của metric:** `service`, `route`, `method` và `status_code` cùng các giá trị tương ứng.
- **Giá trị mẫu:** `15349`. Vì đây là counter, giá trị này thường tích lũy từ lần khởi động gần nhất, không phải request/giây.

Bản thân đoạn dữ liệu trên **không có** `job` hay `instance`. Khi Prometheus scrape nó từ một target thuộc job `checkout` ở địa chỉ `10.10.0.12:9100`, hai nhãn đó thường được gắn thêm trước khi mẫu được lưu:

~~~text
http_requests_total{
  job="checkout",
  instance="10.10.0.12:9100",
  service="checkout",
  route="/orders/{id}",
  method="GET",
  status_code="200"
} 15349
~~~

Đoạn trên là biểu diễn để dễ đọc; dòng thực tế ở exposition format thường nằm trên một dòng. **`instance` không có nghĩa bắt buộc là tên máy hoặc pod**: theo mặc định nó thường lấy địa chỉ scrape; bạn có thể thay đổi bằng target relabeling.

### 2.1. Ba lớp nhãn cần phân biệt

| Nguồn | Được tạo ở đâu? | Ví dụ | Có sẵn trong `/metrics` gốc? |
| --- | --- | --- | --- |
| **Metric labels của exporter** | Ứng dụng hoặc exporter tự instrument | `method="GET"`, `route="/orders/{id}"` | Có |
| **Target labels của Prometheus** | Job scrape, static config, service discovery và `relabel_configs` | `job="checkout"`, `instance="10.10.0.12:9100"`, `environment="prod"` | Thường không |
| **External labels** | Khối `global.external_labels` ở phía Prometheus | `cluster="apac-1"`, `replica="prometheus-a"` | Không; chủ yếu gắn khi giao tiếp với hệ thống ngoài |

Các lớp này không ngang nhau về thời điểm áp dụng. Đặc biệt, **external labels không được hiểu là nhãn tự động có trên mọi time series trong truy vấn PromQL cục bộ**.

### 2.2. Luồng từ target đến TSDB

~~~mermaid
flowchart TD
    A["Khai báo scrape / service discovery"] --> B["Target labels và nhãn nội bộ __*"]
    B --> C["relabel_configs: thay đổi hoặc loại target"]
    C --> D["HTTP GET endpoint /metrics"]
    E["Metric labels do exporter công bố"] --> D
    D --> F["Hợp nhất metric labels với target labels; honor_labels"]
    F --> G["metric_relabel_configs: lọc / đổi nhãn mẫu"]
    G --> H["TSDB của Prometheus"]
    H --> I["PromQL / recording & alerting rules / Grafana"]
    H --> J["Remote write, với external labels theo cấu hình"]
~~~

Sơ đồ mô tả luồng logic chính. Các metric scrape do Prometheus tạo riêng, ví dụ `up`, có quy tắc xử lý khác với mẫu ứng dụng: **`metric_relabel_configs` không được áp dụng cho các time series tự sinh như `up`**.

## 3. Nhãn Prometheus thêm: `job`, `instance` và nhãn target

Giả sử `prometheus.yml` có một job scrape:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "10.10.0.12:9100"
          - "10.10.0.13:9100"
        labels:
          environment: production
          team: platform
~~~

Khi áp dụng cấu hình này:

- `job_name: checkout` đặt nhãn target `job="checkout"`.
- Mỗi target có một `__address__` nội bộ dùng để xác định địa chỉ kết nối; nếu không thiết lập `instance` qua relabeling, nhãn `instance` thường nhận giá trị từ `__address__` sau relabeling.
- `environment="production"` và `team="platform"` là **target labels**, gắn vào các mẫu thu thập từ các target tương ứng nếu không bị quy tắc xung đột thay đổi.
- Những giá trị nhãn lấy từ service discovery (ví dụ metadata Kubernetes) có thể được chuyển thành target labels bằng `relabel_configs`; không phải tất cả nhãn discovery đều được lưu tự động.

Với cùng một metric `http_requests_total`, hai địa chỉ target tạo ra hai chuỗi thời gian riêng do giá trị `instance` khác nhau. Khi viết PromQL tính tổng lưu lượng dịch vụ, cần tổng hợp qua `instance` nếu muốn xem toàn job.

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Nếu muốn phân tách theo môi trường và mã trạng thái, chỉ giữ các nhãn có ý nghĩa:

~~~promql
sum by (environment, status_code) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Trong PromQL, lọc `job="checkout"` sử dụng **nhãn của mẫu đã lưu trong TSDB**, không phải lúc nào cũng tương đương với tên job trong cấu hình. Sự khác biệt này đặc biệt quan trọng khi bật `honor_labels`.

### 3.1. Các nhãn nội bộ bắt đầu bằng `__`

Trong giai đoạn xác định target, Prometheus dùng một số nhãn đặc biệt:

| Nhãn | Ý nghĩa chính |
| --- | --- |
| `__address__` | Địa chỉ host:port được scrape; là cơ sở mặc định cho `instance` |
| `__scheme__` | Giao thức kết nối, thường HTTP hoặc HTTPS |
| `__metrics_path__` | Đường dẫn metrics, thường `/metrics` |
| `__param_<name>` | Giá trị tham số truy vấn cho scrape HTTP |
| `__meta_*` | Metadata do service discovery cung cấp để dùng trong relabeling |
| `__tmp*` | Vùng nhãn tạm dành cho các bước relabeling |
| `__name__` | Tên metric dưới dạng nhãn đặc biệt khi thao tác trên mẫu, ví dụ metric relabeling |

Các nhãn `__meta_*` và đa số nhãn nội bộ bị loại sau giai đoạn target relabeling; chúng **không tự xuất hiện trong các time series của ứng dụng**. Muốn giữ một metadata ổn định, hãy ánh xạ nó sang nhãn thông thường.

Ví dụ, trong môi trường Kubernetes, một relabel rule có thể biến nhãn pod `app` thành nhãn target `service`:

~~~yaml
# Đoạn cấu hình đặt bên trong một scrape_config dùng kubernetes_sd_configs.
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: service
~~~

Quy tắc chỉ hoạt động khi target thực sự có metadata tương ứng. Một label của Kubernetes bị thiếu sẽ không tự có giá trị; cần kiểm tra **discovered labels** và **target labels** trong giao diện Targets/Service Discovery.

## 4. Quy tắc xung đột nhãn và `honor_labels`

Vấn đề xuất hiện khi exporter **cũng** công bố các nhãn trùng với target labels, đặc biệt là `job`, `instance` hoặc `team`.

Giả sử cấu hình scrape gồm:

~~~yaml
scrape_configs:
  - job_name: checkout-scrape
    honor_labels: false
    static_configs:
      - targets: ["10.10.0.12:9100"]
        labels:
          team: platform
          environment: production
~~~

Endpoint của target trả về:

~~~text
# TYPE orders_processed_total counter
orders_processed_total{job="checkout-app",instance="worker-3",team="payments",result="ok"} 281
~~~

Giữa hai bên có **ba tên nhãn bị trùng**: `job`, `instance` và `team`. Giá trị target và exporter khác nhau.

### 4.1. Mặc định: `honor_labels: false`

Prometheus ưu tiên **nhãn phía target** khi tên nhãn bị trùng. Nó giữ lại giá trị exporter bằng cách đổi tên các nhãn có xung đột thành `exported_<tên_nhãn>`.

Mẫu có thể được lưu với các nhãn như sau (thứ tự nhãn không quan trọng):

~~~text
orders_processed_total{
  job="checkout-scrape",
  instance="10.10.0.12:9100",
  team="platform",
  environment="production",
  exported_job="checkout-app",
  exported_instance="worker-3",
  exported_team="payments",
  result="ok"
} 281
~~~

Giải thích:

- `job="checkout-scrape"` do Prometheus tạo từ `job_name`.
- `instance="10.10.0.12:9100"` mặc định đại diện địa chỉ target.
- `team="platform"` là nhãn được đặt cho target trong `static_configs`.
- `exported_job`, `exported_instance` và `exported_team` giữ lại **các giá trị mà exporter công bố** ở những tên nhãn bị xung đột.
- `result="ok"` không trùng nhãn nào của target nên được giữ nguyên.
- `environment="production"` chỉ đến từ target nên được gắn thêm.

Đây là chế độ mặc định, thường phù hợp khi muốn quản trị nhãn hạ tầng tập trung và phân biệt rõ nhãn từ nguồn scrape với nhãn do ứng dụng tự cung cấp.

### 4.2. Bật `honor_labels: true`

Giữ nguyên các cấu hình khác, chỉ đổi:

~~~yaml
scrape_configs:
  - job_name: checkout-scrape
    honor_labels: true
    static_configs:
      - targets: ["10.10.0.12:9100"]
        labels:
          team: platform
          environment: production
~~~

Khi xung đột, Prometheus **giữ nguyên giá trị nhãn từ exporter** và **bỏ qua giá trị target trùng tên**. Kết quả:

~~~text
orders_processed_total{
  job="checkout-app",
  instance="worker-3",
  team="payments",
  environment="production",
  result="ok"
} 281
~~~

Tức là:

- `job` của mẫu giờ là `checkout-app` dù job scrape vẫn tên `checkout-scrape`.
- `instance` của mẫu là `worker-3`, không phải địa chỉ target.
- `team` là `payments`; giá trị `platform` từ target không được dùng trên mẫu này.
- `environment` vẫn đến từ target vì exporter không cung cấp nhãn đó.
- Không có lý do tạo `exported_job`/`exported_instance`/`exported_team` trong trường hợp xung đột này, vì các giá trị exporter đã được giữ tại tên gốc.

**Điểm rất quan trọng:** bật `honor_labels` **không có nghĩa Prometheus ngừng thêm mọi nhãn target**. Nhãn target vẫn được bổ sung **khi exporter không cung cấp tên nhãn đó**. Chỉ khi hai phía cùng có tên thì ưu tiên mới thay đổi.

### 4.3. Bảng so sánh trực tiếp

| Tên nhãn | Phía exporter | Phía target | `honor_labels: false` | `honor_labels: true` |
| --- | --- | --- | --- | --- |
| `job` | `checkout-app` | `checkout-scrape` | `job=checkout-scrape`; `exported_job=checkout-app` | `job=checkout-app` |
| `instance` | `worker-3` | `10.10.0.12:9100` | `instance=10.10.0.12:9100`; `exported_instance=worker-3` | `instance=worker-3` |
| `team` | `payments` | `platform` | `team=platform`; `exported_team=payments` | `team=payments` |
| `result` | `ok` | Không có | `result=ok` | `result=ok` |
| `environment` | Không có | `production` | `environment=production` | `environment=production` |

Không thể đổi giá trị nhãn cũ của một time series **hồi tố** bằng cách reload config: các mẫu trước đó vẫn nằm trong TSDB theo tập nhãn cũ trong thời gian retention. Thay đổi `honor_labels` có thể làm xuất hiện **các series mới**, khiến truy vấn theo `job`/`instance` hoặc các recording rules có kết quả khác hẳn trước và sau thời điểm thay đổi.

## 5. Khi nào cần bật `honor_labels`?

**Giữ mặc định `false`** là lựa chọn phù hợp trong nhiều job scrape trực tiếp các ứng dụng/exporter:

- Đội vận hành muốn nhãn `job` và `instance` nhất quán với tập target do Prometheus quản lý.
- Exporter thuộc nhiều nhóm khác nhau và có thể tự công bố nhãn `job`/`instance` không đồng nhất.
- Dashboard, alert và recording rules đang phân nhóm theo cấu trúc job scrape.
- Cần dễ dàng nhìn ra giá trị exporter gốc thông qua `exported_<name>` khi có xung đột.

**Cân nhắc `true`** khi dữ liệu exporter thực sự cần giữ danh tính gốc:

- **Federation:** Prometheus cấp trên scrape endpoint `/federate` của Prometheus cấp dưới. Khi đó labels `job` và `instance` trong dữ liệu đã đại diện cho các target của cấp dưới. Bật `honor_labels: true` trên job federation thường được dùng để **không thay toàn bộ nhãn gốc bằng danh tính server cấp dưới**.
- **Pushgateway:** một batch job đẩy metrics tới Pushgateway, nơi các grouping labels có thể mang `job`, `instance` của công việc gốc. Khi Prometheus scrape Pushgateway, bật `honor_labels: true` có thể giữ những nhãn đó thay vì ghi đè bằng danh tính của chính Pushgateway.
- **Các exporter/gateway đáng tin cậy** được thiết kế để chuyển tiếp nhãn định danh của nguồn gốc metrics. Cần định nghĩa hợp đồng nhãn rõ ràng, không chỉ bật vì thấy `exported_job`.

Ví dụ cấu hình một job federation cơ bản:

~~~yaml
scrape_configs:
  - job_name: federate
    scrape_interval: 30s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{job="checkout"}'
    static_configs:
      - targets: ["prometheus-edge.internal:9090"]
~~~

Endpoint `/federate` trả về các series phù hợp selector từ server nguồn. Trường hợp này muốn bảo toàn `job="checkout"` vốn có của series, thay vì biến nó thành `job="federate"` của target trung gian. Với federation, cần xem thêm nhãn phân biệt cluster/replica và quy tắc deduplication ở hệ thống truy vấn trung tâm để tránh cộng trùng dữ liệu.

**Không nên coi `honor_labels: true` là cách chữa mọi vấn đề nhãn.** Nếu exporter phát nhãn động, sai đơn vị hoặc xung đột với hệ thống phân quyền, việc tôn trọng nhãn exporter có thể khiến PromQL và alerts sai lệch. Trước hết cần thống nhất tên và ý nghĩa nhãn giữa các nhóm.

## 6. Phân biệt `honor_labels` với các cơ chế relabeling

Trong Prometheus, từ *relabeling* có thể chỉ các giai đoạn rất khác nhau.

### 6.1. `relabel_configs`: xử lý nhãn target **trước** HTTP scrape

Giả sử muốn gom các port của một node theo địa chỉ host thay vì host:port, bạn có thể đổi nhãn `instance`:

~~~yaml
scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-a.internal:9100"]
    relabel_configs:
      - source_labels: [__address__]
        regex: '([^:]+):[0-9]+'
        target_label: instance
        replacement: '$1'
        action: replace
~~~

Khi đó `instance="node-a.internal"` là **target label đã được thay đổi**. Nếu exporter đồng thời công bố `instance="worker-3"` thì quy tắc `honor_labels` vẫn quyết định cách giải quyết xung đột ở giai đoạn hợp nhất với mẫu.

Đổi `instance` có thể làm nhiều target trở nên khó phân biệt nếu vô tình tạo nhãn giống nhau. Ví dụ target trên cùng host nhưng ở hai port khác nhau, cùng job và cùng bộ nhãn còn lại sẽ có nguy cơ trùng series; chỉ làm như vậy khi đã có nhãn phân biệt hữu ích.

### 6.2. `metric_relabel_configs`: xử lý **mẫu metric** trước ingest

Giả sử một exporter công bố cả metric kiểm thử, bạn có thể loại bỏ chúng:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.internal:9100"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Ở đây tên metric được truy cập qua nhãn đặc biệt `__name__`. Quy tắc trên ảnh hưởng dữ liệu lưu vào TSDB và truy vấn về sau, nhưng không thay đổi kết nối scrape hay danh sách target. Các series tự sinh như `up` không bị `metric_relabel_configs` xử lý.

**Cẩn trọng:** việc bỏ nhãn định danh không ổn định bằng `labeldrop` ở giai đoạn ingest có thể làm nhiều mẫu khác nhau biến thành **cùng một bộ nhãn** trong một lần scrape. Nếu exporter tạo nhãn `user_id`/`request_id`, giải pháp bền vững hơn là sửa instrumentation để không phát các nhãn đó.

### 6.3. `write_relabel_configs`: thay đổi mẫu **chỉ cho remote write**

Một cấu hình `remote_write` có thể dùng `write_relabel_configs` để chọn hoặc điều chỉnh nhãn của mẫu gửi ra backend. Cơ chế này không tự sửa các series đã lưu trong TSDB cục bộ.

~~~yaml
remote_write:
  - url: "https://metrics.example.invalid/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Đoạn này chỉ là minh họa một chiều lọc cho remote write; backend phải hỗ trợ giao thức nhận và được cấu hình xác thực, TLS thích hợp. Nếu muốn loại metrics khỏi TSDB cục bộ thì cần xử lý trước ingest hoặc sửa instrumentation.

### 6.4. Bảng ghi nhớ thứ tự và phạm vi

| Cơ chế | Thời điểm | Nhìn thấy loại nhãn gì? | Hệ quả |
| --- | --- | --- | --- |
| `relabel_configs` | Trước scrape, trên target | Nhãn discovery/target, bao gồm `__meta_*`, `__address__` | Quyết định target được scrape và bộ target labels |
| `honor_labels` | Khi kết hợp mẫu exporter với target labels | Nhãn exporter và target trùng tên | Quyết định giá trị nhãn nào được ưu tiên |
| `metric_relabel_configs` | Sau scrape, trước ingest | Nhãn trên sample, `__name__` | Đổi/lọc mẫu lưu trong TSDB; không áp dụng cho `up` tự sinh |
| `global.external_labels` | Khi truyền dữ liệu/cảnh báo đến hệ thống ngoài theo cấu hình | Các nhãn ngoài bổ sung nếu chưa có trên series/alert | Phân biệt cluster/replica và nguồn gửi tại bên ngoài |
| `write_relabel_configs` | Khi chuẩn bị gửi remote write | Nhãn mẫu của luồng gửi | Chỉ đổi/lọc mẫu gửi tới backend tương ứng |

## 7. `external_labels` không phải là `honor_labels`

Thêm cấu hình:

~~~yaml
global:
  external_labels:
    cluster: "vn-production"
    prometheus_replica: "prometheus-a"
~~~

Đây là nhãn dùng khi Prometheus **giao tiếp với hệ thống ngoài**, chẳng hạn remote storage, federation và Alertmanager. Chúng giúp nhận diện nguồn dữ liệu hoặc replica. Nếu một nhãn đã tồn tại trên series thì external label cùng tên thường **không ghi đè** nhãn hiện có.

Hãy phân biệt:

- `honor_labels` quyết định xử lý **xung đột giữa nhãn metric do target trả về và nhãn của target scrape**.
- `external_labels` bổ sung ngữ cảnh khi **xuất dữ liệu/alert** ra ngoài. Chúng không phải cách khai báo nhãn chung cho tất cả local PromQL series.
- `relabel_configs`/`metric_relabel_configs` điều chỉnh các nhãn sẽ đi vào dữ liệu thu thập ở các giai đoạn riêng.

Ví dụ dashboard Grafana truy vấn trực tiếp Prometheus có thể không thấy `cluster="vn-production"` trong local time series chỉ vì bạn khai báo nó dưới `external_labels`. Khi backend remote nhận dữ liệu, nhãn cluster có thể hiện diện và truy vấn ở backend theo nhãn đó sẽ có kết quả. Vì vậy cần chọn **nơi Grafana truy vấn** rồi mới quyết định viết selector PromQL.

Khi nhiều replica cùng gửi bản sao metrics tới lưu trữ tập trung, nhãn cluster/replica còn ảnh hưởng đến HA deduplication và việc cộng tổng. Nếu không có cơ chế khử trùng lặp phù hợp, tính `sum(rate(...))` trên hai bản sao có thể **nhân đôi traffic**.

## 8. Tác động lên truy vấn PromQL, rules và cardinality

### 8.1. Thay đổi `job` có thể làm query đang chạy mất kết quả

Với ví dụ xung đột ở mục 4, khi `honor_labels: false`:

~~~promql
sum(rate(orders_processed_total{job="checkout-scrape"}[5m]))
~~~

Sau khi đổi sang `honor_labels: true`, mẫu có `job="checkout-app"`. Query cũ không còn khớp các mẫu mới. Cần cập nhật biểu thức tương ứng **sau khi quyết định nhãn chuẩn**, đồng thời xem xét các query/dashboards/rules khác dùng `job` hoặc `instance`.

Trong giai đoạn chuyển đổi, một cửa sổ `rate(...[5m])` có thể tạm thiếu dữ liệu đủ lâu để tính tốc độ vì series mới chỉ vừa xuất hiện. Không ghép bừa hai danh tính nhãn vào cùng tổng vì dữ liệu cũ và mới có thể chồng lấn về thời gian trong retention.

### 8.2. Kiểm tra series sau ingest

Một số truy vấn dùng để xem các nhãn thực tế đang lưu:

~~~promql
# Tổng số chuỗi có metric này (đếm series, không phải số request).
count(orders_processed_total)

# Phân nhóm theo job đang tồn tại trong TSDB.
count by (job) (orders_processed_total)

# Phát hiện nhãn exporter được đổi tên khi honor_labels=false.
count by (job, exported_job) (orders_processed_total)
~~~

Có thể xem nhãn chi tiết bằng Prometheus expression browser, Explore của Grafana hoặc HTTP API, chẳng hạn:

~~~bash
# Chỉ minh họa trong môi trường lab có quyền truy cập API.
curl --get 'http://127.0.0.1:9090/api/v1/series' \\
  --data-urlencode 'match[]=orders_processed_total'
~~~

API trả danh sách **label sets của series phù hợp**, không phải dòng metric gốc từ exporter; số lượng series phản ánh tập chuỗi tồn tại trong phạm vi dữ liệu truy vấn. Để biết exporter đã công bố nhãn nào, phải xem endpoint `/metrics` trực tiếp.

### 8.3. Kiểm soát cardinality

Với mỗi metric, các tổ hợp giá trị nhãn khác nhau tạo ra series khác nhau. Nhãn ổn định `environment`, `service`, `region` và `method` thường hữu ích; nhãn `request_id`, `user_id` hoặc URL nguyên bản thường gây bùng nổ số series.

Giả sử có 4 instance, 20 route chuẩn hóa, 3 method và 5 status code. Trong trường hợp mọi tổ hợp đều phát sinh, riêng một counter có thể tạo tới:

~~~text
4 instance × 20 route × 3 method × 5 status_code = 1.200 series
~~~

Nếu có thêm nhãn `customer_id` với 10.000 giá trị, số tổ hợp lý thuyết có thể tăng thành **12 triệu series**. Thực tế có thể ít hơn do không phải mọi tổ hợp xuất hiện, nhưng nguy cơ bộ nhớ, TSDB, scrape và remote write tăng mạnh là có thật.

`honor_labels` **không giới hạn cardinality**: nó chỉ đổi quy tắc ưu tiên khi nhãn bị trùng. Dùng `exported_user_id` thay cho `user_id` cũng không làm giảm số giá trị duy nhất. Hãy sửa nhãn ngay tại nguồn, chuẩn hóa route thành `/orders/{id}` và chỉ dùng nhãn có số giá trị hữu hạn, phục vụ được một quyết định vận hành.

### 8.4. Xem xét bảo mật và độ tin cậy

Nếu bật `honor_labels: true` cho target bên ngoài hoặc exporter không được quản lý chặt, nguồn scrape có thể tự chọn `job`, `team` hoặc một nhãn định danh mà hệ thống đang dùng để phân loại. Điều này làm dashboard, cảnh báo hoặc chính sách truy vấn dựa trên nhãn bị sai.

- Ưu tiên hợp đồng instrumentation rõ ràng và kiểm soát quyền ai được cấu hình target.
- Phân biệt nhãn nguồn dữ liệu đáng tin và nhãn mà ứng dụng có thể tự khai báo.
- Không nhúng mật khẩu, token, email, định danh người dùng hay dữ liệu cá nhân vào labels.
- Không dùng riêng một nhãn do exporter tự công bố làm cơ chế phân quyền bảo mật của remote backend.
- Khi áp dụng federation/Pushgateway, cần định nghĩa quy tắc và kiểm thử nhãn `job`, `instance`, cluster và replica.

## 9. Thực hành kiểm chứng nhãn từ exporter đến TSDB

Giả sử bạn có một exporter thử nghiệm tại `10.10.0.12:9100` công bố:

~~~text
# TYPE orders_processed_total counter
orders_processed_total{job="checkout-app",instance="worker-3",team="payments",result="ok"} 281
~~~

Bạn thực hiện các bước:

**Bước 1 — Kiểm tra trực tiếp exporter.** Truy cập endpoint từ máy có kết nối phù hợp:

~~~bash
curl --fail --silent --show-error http://10.10.0.12:9100/metrics
~~~

Ghi lại tên metric và các label **có mặt từ nguồn**. Nếu exporter đã tự công bố nhãn `job` và `instance`, ghi nhớ chúng để dự đoán xung đột.

**Bước 2 — Khai báo scrape job mặc định.**

~~~yaml
scrape_configs:
  - job_name: checkout-scrape
    honor_labels: false
    static_configs:
      - targets: ["10.10.0.12:9100"]
        labels:
          team: platform
          environment: production
~~~

Chạy kiểm tra cấu hình:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Đường dẫn chỉ là ví dụ; trong container hoặc Windows hãy dùng đúng đường dẫn mà tiến trình Prometheus đang đọc.

**Bước 3 — Reload cấu hình.** Dùng phương thức reload mà môi trường đã bật, ví dụ HTTP lifecycle endpoint khi Prometheus được khởi chạy với `--web.enable-lifecycle`:

~~~bash
curl --fail --request POST http://127.0.0.1:9090/-/reload
~~~

Hoặc gửi SIGHUP trên nền tảng hỗ trợ. Đừng bật endpoint quản trị công khai chỉ để thực hiện bài tập. Sau reload, kiểm tra log hoặc `prometheus_config_last_reload_successful`, đồng thời xem target có `up=1`.

**Bước 4 — Xem nhãn sau ingest.** Truy vấn:

~~~promql
orders_processed_total{job="checkout-scrape"}
~~~

Kiểm tra nhãn `exported_job`, `exported_instance` và `exported_team`. Dữ liệu chỉ xuất hiện sau một lần scrape thành công; nếu endpoint trống hoặc sample chưa tới, kiểm tra `up{job="checkout-scrape"}` và Target status trước khi chỉnh PromQL.

**Bước 5 — Chuyển sang `honor_labels: true`.** Chỉnh đúng một field, kiểm tra YAML và reload. Truy vấn:

~~~promql
orders_processed_total{job="checkout-app"}
~~~

Bây giờ dự đoán `job="checkout-app"`, `instance="worker-3"`, `team="payments"`, trong khi `environment` vẫn do target thêm. Đồng thời xem:

~~~promql
up{job="checkout-scrape"}
~~~

Vì `up` là metric về **trạng thái scrape target do Prometheus tạo**, nhãn `job` ở đây có thể tiếp tục phản ánh job scrape `checkout-scrape` trong khi metric exporter dùng `job="checkout-app"`. Đây không phải lỗi hệ thống: hai metric có nguồn nhãn khác nhau.

**Bước 6 — Khôi phục chế độ mong muốn.** Quyết định theo mô hình dữ liệu, không theo việc PromQL nào ngắn hơn. Cập nhật dashboard và alerting/recording rules phụ thuộc nhãn, quan sát một vài chu kỳ scrape và đối chiếu sự xuất hiện của các chuỗi mới.

## 10. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Thấy `exported_job` hoặc `exported_instance` | Exporter và target cùng có nhãn; `honor_labels=false` | So sánh dữ liệu `/metrics` và target labels; giữ mặc định nếu muốn phân biệt nguồn |
| Query `{job="checkout-scrape"}` đột ngột mất dữ liệu | Bật `honor_labels=true`, exporter công bố `job` khác | Xem label sets thực tế; thống nhất hợp đồng nhãn và chỉnh selector |
| `up=1` nhưng metric ứng dụng không có | Không phát metric, bị `metric_relabel_configs` drop, tên metric khác hoặc chưa có quan sát | Xem endpoint gốc; kiểm tra metric relabeling và series query |
| `up=0`, không có sample mới | Scrape lỗi mạng/auth/TLS/timeout hoặc exporter lỗi | Kiểm tra Targets, logs, `scrape_duration_seconds` và endpoint |
| `up` có `job` khác metric exporter | `up` do Prometheus tạo, nhãn theo target; exporter metric chịu `honor_labels` | Không suy diễn rằng hai metric phải có cùng `job` khi có xung đột |
| `__meta_kubernetes_*` không hiện trong PromQL | Metadata discovery chỉ phục vụ relabeling | Chuyển metadata cần giữ sang nhãn thông thường bằng `relabel_configs` |
| Grafana truy vấn local không thấy `cluster` trong external labels | `external_labels` áp dụng khi giao tiếp hệ thống ngoài | Xem đúng datasource, hoặc bổ sung nhãn target nếu cần truy vấn local |
| Số series tăng mạnh sau đổi nhãn | Nhãn động từ exporter, relabeling tạo nhiều giá trị, hoặc series đổi danh tính | Kiểm tra tập nhãn, chuẩn hóa route, đo `prometheus_tsdb_head_series` |
| Federation làm mọi sample có `job="federate"` | Job phía trên đang ưu tiên nhãn target | Xem xét `honor_labels: true` ở job federation và xác nhận label sets |
| Remote backend khác local TSDB | External labels hoặc `write_relabel_configs` trên đường remote write | So sánh các lớp nhãn và dữ liệu của hai datasource |

Một chuỗi chẩn đoán hiệu quả là: **(1) xem `/metrics` gốc → (2) xem discovered/target labels → (3) xác nhận `honor_labels` → (4) xem metric relabeling → (5) xem series trong TSDB → (6) đối chiếu remote write và Grafana nếu có**. Quy trình này giúp tránh sửa truy vấn khi nguyên nhân thật là khác biệt ở tầng scrape.

## 11. Câu hỏi ôn tập

**Câu 1.** Job scrape là `inventory`; exporter công bố `inventory_items_total{job="stock-service",zone="a"}`; target có `zone="b"`. Với mặc định `honor_labels=false`, nhãn nào của mẫu được lưu?

*Gợi ý:* `job="inventory"` và `zone="b"` từ target; các nhãn gốc xung đột có thể nằm ở `exported_job="stock-service"` và `exported_zone="a"`. Nếu exporter không tự công bố `instance`, Prometheus gắn `instance` từ target.

**Câu 2.** Nếu đổi sang `honor_labels=true` trong tình huống trên thì nhãn nào thay đổi?

*Gợi ý:* `job="stock-service"` và `zone="a"` từ exporter. `instance` do target thêm nếu exporter không có nhãn đó.

**Câu 3.** Vì sao bật `honor_labels=true` ở job federation thường có ý nghĩa?

*Gợi ý:* Để giữ danh tính `job` và `instance` của **target ở Prometheus nguồn**, không bị thay bằng job/instance của server trung gian mà Prometheus cấp trên đang scrape.

**Câu 4.** Một exporter tạo `user_id` với 100.000 giá trị khác nhau. Bật `honor_labels=false` có giải quyết vấn đề cardinality không?

*Gợi ý:* Không. Xung đột tên nhãn có thể đổi thành `exported_user_id`, nhưng số giá trị duy nhất vẫn lớn. Sửa instrumentation hoặc chỉ giữ số đo đã tổng hợp theo nhãn hữu hạn.

**Câu 5.** Bạn đặt `cluster` trong `global.external_labels` nhưng `sum by (cluster) (...)` truy vấn Prometheus cục bộ không cho phân nhóm như mong muốn. Vì sao?

*Gợi ý:* External labels chủ yếu được dùng khi giao tiếp với hệ thống ngoài, không có nghĩa nhãn `cluster` được gắn vào mọi sample lưu cục bộ.

## 12. Checklist trước khi triển khai

- [ ] Tên nhãn và ý nghĩa của chúng được thống nhất giữa ứng dụng, exporter và đội vận hành.
- [ ] Đã xác định exporter có tự phát `job`, `instance` hoặc các nhãn trùng target hay không.
- [ ] Chỉ bật `honor_labels=true` khi muốn chủ động giữ nhãn của nguồn, ví dụ federation/Pushgateway.
- [ ] Đã kiểm tra `job`, `instance`, cluster/replica trước và sau thay đổi.
- [ ] Không dùng `__meta_*` như nhãn lưu trữ khi chưa có relabeling sang tên thông thường.
- [ ] Biết bước nào dùng `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`.
- [ ] Đã kiểm tra PromQL, Grafana, recording/alerting rules và SLI/SLO dựa trên nhãn có thể đổi.
- [ ] Nhãn có cardinality hữu hạn; không mang ID động hoặc dữ liệu nhạy cảm.
- [ ] Xác nhận `up`, target status, số series và remote write sau reload.
- [ ] Có kế hoạch chuyển đổi label schema để không khiến dashboard/alert mất kết quả bất ngờ.

**Điểm cốt lõi:** `honor_labels` chỉ điều khiển **ưu tiên khi nhãn của exporter trùng tên nhãn của target**. Mặc định `false` giúp Prometheus giữ danh tính scrape và lưu giá trị gốc ở `exported_*`; `true` bảo toàn nhãn do exporter trả về trong trường hợp xung đột. Hiểu thứ tự scrape, relabeling và external labels giúp thiết kế dữ liệu thống nhất, truy vấn đáng tin cậy và kiểm soát chi phí chuỗi thời gian.

## Tài liệu tham khảo

- [Prometheus — Configuration: scrape_config, honor_labels, relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Pushgateway: when to use it](https://prometheus.io/docs/practices/pushing/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
