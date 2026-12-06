# Nhãn nội bộ __address__, __scheme__, __metrics_path__ và __param_

## 1. Vì sao phải hiểu các nhãn nội bộ?

Khi thấy một dòng như `http_requests_total{job="checkout",instance="10.0.2.15:9100"} 1245`, ta thường tập trung vào tên metric và các nhãn `job`, `instance`. Nhưng **trước khi Prometheus thực hiện một lần HTTP scrape**, nó phải quyết định: **gửi yêu cầu tới máy nào, dùng HTTP hay HTTPS, đường dẫn nào, và mang những query parameter nào?**

Trong Prometheus, nhiều quyết định này được biểu diễn thành **nhãn nội bộ trên target** để các quy tắc `relabel_configs` có thể chỉnh sửa. Bốn nhóm quan trọng của bài này là:

- `__address__`: địa chỉ host và port của target.
- `__scheme__`: giao thức `http` hoặc `https`.
- `__metrics_path__`: đường dẫn HTTP được gọi để lấy metrics.
- `__param_<tên_tham_số>`: giá trị query parameter được đưa vào yêu cầu scrape, ví dụ `__param_module` hoặc `__param_target`.

Bài học thuộc chương **Tái gán nhãn** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Việc hiểu các nhãn này giúp vận hành Prometheus xuyên suốt discovery, scrape, PromQL, recording/alerting rules, lưu trữ TSDB, Grafana và kiểm soát hiệu năng/cardinality. Đặc biệt, nó giúp bạn phân biệt **đường đi của HTTP request** với **nhãn cuối cùng của mẫu dữ liệu được lưu**.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Trình bày cách Prometheus xây dựng URL scrape từ các nhãn nội bộ.
2. Phân biệt địa chỉ thật của scrape target với nhãn hiển thị `instance`.
3. Viết relabeling để đổi HTTP/HTTPS, đường dẫn metrics và query parameters.
4. Hiểu chính xác luồng Blackbox Exporter dùng `__param_target` và `__address__`.
5. Dùng discovery metadata hoặc nhãn target thông thường làm đầu vào cho relabeling.
6. Phát hiện cấu hình sai ở tầng network trước khi sửa PromQL, dashboard hoặc alerts.

## 2. Bản đồ các nhãn nội bộ

Giả sử bạn có cấu hình:

~~~yaml
scrape_configs:
  - job_name: checkout
    scheme: http
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets:
          - "checkout-1.internal:9100"
        labels:
          environment: production
~~~

Khi target được tạo, các thông tin có thể được nhìn theo dạng:

~~~text
job="checkout"
environment="production"
__address__="checkout-1.internal:9100"
__scheme__="http"
__metrics_path__="/metrics"
__param_format="prometheus"
~~~

Prometheus kết hợp các thành phần này để thực hiện request có ý nghĩa tương đương:

~~~http
GET http://checkout-1.internal:9100/metrics?format=prometheus
~~~

Đây là **biểu diễn logic để học**, không phải một time series được công bố ở endpoint `/metrics`. Các nhãn bắt đầu bằng hai dấu gạch dưới được dùng nội bộ trước scrape và phần lớn bị loại khỏi tập nhãn cuối cùng của mẫu dữ liệu.

| Nhãn nội bộ | Giá trị ban đầu thường đến từ | Vai trò trên HTTP request | Giá trị mẫu |
| --- | --- | --- | --- |
| `__address__` | Target của static/discovery, có thể được relabel | Xác định host:port | `checkout-1.internal:9100` |
| `__scheme__` | `scheme` của scrape config, mặc định `http` | Xác định HTTP hoặc HTTPS | `https` |
| `__metrics_path__` | `metrics_path` của scrape config, mặc định `/metrics` | Xác định đường dẫn | `/internal/metrics` |
| `__param_<name>` | Tham số trong `params`; cũng có thể được đặt bằng relabel | Thiết lập giá trị query parameter `name` | `__param_module="http_2xx"` |
| `__meta_*` | Metadata từ Kubernetes, Consul, EC2 hoặc cơ chế discovery khác | Nguồn để tạo/đổi nhãn, không trực tiếp là URL | `__meta_kubernetes_pod_name` |
| `__tmp*` | Nhãn tạm do các quy tắc relabel tạo ra | Giữ giá trị trung gian giữa các bước | `__tmp_port` |

`__param_<name>` là **một nhóm tên nhãn**, không phải nhãn có tên chính xác là `__param_`. Ví dụ query parameter `module` tương ứng với `__param_module`; query parameter `target` tương ứng với `__param_target`.

### Nhãn nội bộ có xuất hiện trong PromQL không?

Theo luồng target relabeling thông thường, nhãn bắt đầu bằng `__` không được giữ như nhãn của time series đã ingest. Do đó selector:

~~~promql
up{__address__="checkout-1.internal:9100"}
~~~

không phải cách phù hợp để tìm target sau khi dữ liệu đã được lưu. Dùng nhãn `job`, `instance` hoặc nhãn thông thường được ánh xạ rõ ràng. Muốn nhìn các nhãn nội bộ và kết quả relabel, xem phần **Service Discovery** hoặc **Targets** của Prometheus.

Một ngoại lệ về **khái niệm** cần phân biệt là `__name__`: tên nhãn đặc biệt đại diện tên metric trong ngữ cảnh xử lý sample/PromQL. Nó không phải một phần host, path hay tham số URL scrape.

## 3. Vòng đời tạo URL scrape

Các nhãn nội bộ tồn tại tại **giai đoạn xử lý target**. Một luồng rút gọn:

~~~mermaid
flowchart TD
    A["static_configs hoặc service discovery"] --> B["Target labels: job, __address__, __scheme__, __metrics_path__, __param_*"]
    B --> C["relabel_configs: keep/drop/replace/..."]
    C --> D{"Target còn được giữ?"}
    D -->|Không| X["Dropped target: không scrape"]
    D -->|Có| E["Lấy địa chỉ, scheme, path và query params sau relabeling"]
    E --> F["HTTP GET đến endpoint"]
    F --> G["Parser của exposition format"]
    G --> H["Hợp nhất nhãn exporter + target; honor_labels"]
    H --> I["metric_relabel_configs"]
    I --> J["TSDB của Prometheus"]
    J --> K["PromQL, Grafana, rules; remote write nếu cấu hình"]
~~~

**Thứ tự quan trọng:**

1. Cấu hình job và discovery tạo ra target ban đầu.
2. `relabel_configs` được chạy **theo đúng thứ tự khai báo** trên tập nhãn target hiện tại.
3. Nếu target bị loại bởi `keep` hoặc `drop`, Prometheus không gửi scrape request cho target đó.
4. Với target được giữ, Prometheus xác định URL từ các giá trị **sau relabeling**.
5. Sau scrape, nhãn target thông thường được kết hợp với metric labels từ exporter; `metric_relabel_configs` có thể xử lý mẫu **trước ingest**, nhưng đã quá muộn để đổi địa chỉ HTTP request vừa thực hiện.

Bởi vậy một quy tắc sửa `__metrics_path__` trong `metric_relabel_configs` **không làm Prometheus chuyển sang endpoint HTTP khác**. Muốn điều khiển URL, quy tắc phải nằm ở `relabel_configs`.

## 4. `__address__` — Prometheus sẽ kết nối tới đâu?

`__address__` thường chứa địa chỉ mạng của target, ví dụ:

~~~text
__address__="10.20.1.15:9100"
__address__="checkout.production.svc:8080"
__address__="node-exporter.internal:9100"
~~~

Giá trị này thường có dạng **host:port**, không có tiền tố `http://` hay phần đường dẫn. Giao thức được quản lý bởi `__scheme__` và đường dẫn bởi `__metrics_path__`.

### 4.1. `instance` khác gì `__address__`?

- `__address__` là **địa chỉ kết nối scrape**.
- `instance` là **nhãn thông thường** giúp nhận diện nguồn dữ liệu trong TSDB và PromQL.
- Nếu target chưa có nhãn `instance` sau relabeling, Prometheus thường đặt `instance` bằng giá trị cuối cùng của `__address__`.

Ví dụ không có quy tắc tùy biến:

~~~text
__address__="10.20.1.15:9100"
instance="10.20.1.15:9100"    # giá trị mặc định sau target relabeling
~~~

Nhưng hai giá trị này không bắt buộc giống nhau. Khi scrape qua một proxy, ta thường muốn `__address__` là proxy để request đi đúng đích, còn `instance` vẫn mô tả workload gốc.

### 4.2. Đổi địa chỉ scrape bằng relabeling

Ví dụ minh họa: Prometheus phải gọi một exporter/proxy tập trung `metrics-gateway.internal:9443`; target ban đầu là tên workload và gateway hỗ trợ tham số `target`:

~~~yaml
scrape_configs:
  - job_name: proxied-metrics
    scheme: https
    metrics_path: /fetch
    static_configs:
      - targets: ["checkout.internal:9100"]

    relabel_configs:
      # Giữ danh tính workload gốc trước khi thay địa chỉ kết nối.
      - source_labels: [__address__]
        target_label: instance

      # Gateway cần biết endpoint gốc.
      - source_labels: [__address__]
        target_label: __param_target

      # Địa chỉ HTTP thực sự được Prometheus gọi.
      - target_label: __address__
        replacement: metrics-gateway.internal:9443
~~~

Luồng HTTP trở thành:

~~~text
https://metrics-gateway.internal:9443/fetch?target=checkout.internal%3A9100
~~~

Nhãn `instance` vẫn là `checkout.internal:9100`. Ví dụ chỉ hoạt động khi **gateway thực sự hỗ trợ API `/fetch?target=...`**; đây không phải một API mặc định của Prometheus hay exporter thông thường.

Cấu hình sai thường gặp là:

~~~yaml
# Sai: __address__ không phải URL hoàn chỉnh.
- target_label: __address__
  replacement: https://metrics-gateway.internal:9443/fetch
~~~

Cần tách giá trị thành `__address__="metrics-gateway.internal:9443"`, `__scheme__="https"` và `__metrics_path__="/fetch"`.

## 5. `__scheme__` — chọn HTTP hay HTTPS

Trong `scrape_configs`, `scheme` mặc định là `http` nếu không được chỉ định. Bạn cũng có thể khai báo toàn job:

~~~yaml
scrape_configs:
  - job_name: checkout-secure
    scheme: https
    static_configs:
      - targets: ["checkout.internal:9443"]
~~~

Để các target khác nhau trong cùng job dùng giao thức khác nhau, có thể dùng `relabel_configs`:

~~~yaml
scrape_configs:
  - job_name: mixed-exporters
    scheme: http
    static_configs:
      - targets:
          - "exporter-a.internal:9100"
          - "exporter-b.internal:9443"
        labels:
          metrics_scheme: https

    relabel_configs:
      - source_labels: [metrics_scheme]
        regex: (http|https)
        target_label: __scheme__
        replacement: $1
~~~

**Lưu ý phạm vi:** ở ví dụ trên, `metrics_scheme=https` được gắn cho cả hai target vì dùng chung một nhóm `static_configs`. Nếu exporter A chỉ hỗ trợ HTTP, phải tách thành hai nhóm với nhãn `metrics_scheme` riêng hoặc dùng cấu hình scrape job riêng:

~~~yaml
scrape_configs:
  - job_name: mixed-exporters
    scheme: http
    static_configs:
      - targets: ["exporter-a.internal:9100"]
        labels:
          metrics_scheme: http
      - targets: ["exporter-b.internal:9443"]
        labels:
          metrics_scheme: https

    relabel_configs:
      - source_labels: [metrics_scheme]
        regex: (http|https)
        target_label: __scheme__
        replacement: $1
~~~

Kết quả là exporter A được scrape qua HTTP, exporter B qua HTTPS.

**Không nhầm HTTPS với xác thực:** việc đặt `__scheme__="https"` chỉ đổi giao thức kết nối. Kiểm tra CA, certificate, TLS server name, token hoặc Basic Auth phải được cấu hình ở các trường `tls_config`, `authorization`, `basic_auth`... phù hợp với endpoint. Nhãn `__scheme__` không tự cấu hình certificate và không thay thế chính sách truy cập mạng.

Khi gặp thông báo handshake hoặc certificate error, cần kiểm tra cả giá trị `__scheme__` lẫn thông số TLS và địa chỉ target.

## 6. `__metrics_path__` — chọn đường dẫn metrics

Prometheus dùng `/metrics` theo mặc định. Exporter có thể công bố dữ liệu ở một đường dẫn khác như `/internal/metrics`, `/actuator/prometheus` hoặc `/probe`.

Đổi cho toàn job:

~~~yaml
scrape_configs:
  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-app.internal:8080"]
~~~

Đổi theo nhãn của từng target:

~~~yaml
scrape_configs:
  - job_name: mixed-paths
    metrics_path: /metrics
    static_configs:
      - targets: ["spring-app.internal:8080"]
        labels:
          scrape_path: /actuator/prometheus
      - targets: ["node-exporter.internal:9100"]
        labels:
          scrape_path: /metrics
    relabel_configs:
      - source_labels: [scrape_path]
        regex: (/.*)
        target_label: __metrics_path__
        replacement: $1
~~~

Ở đây:

- Giá trị `scrape_path` là **nhãn target bình thường** dùng làm nguồn relabeling.
- `__metrics_path__` là **nhãn nội bộ quyết định HTTP path**.
- Với target không có `scrape_path` hợp lệ, quy tắc `replace` không khớp và đường dẫn mặc định vẫn được giữ.
- Trường `metrics_path` cần là đường dẫn HTTP hợp lệ (thường bắt đầu bằng dấu `/`), không phải URL chứa host và giao thức.

Nếu không muốn giữ `scrape_path` trên mỗi time series, có thể xóa nó sau khi đã lấy giá trị:

~~~yaml
relabel_configs:
  - source_labels: [scrape_path]
    regex: (/.*)
    target_label: __metrics_path__
  - action: labeldrop
    regex: scrape_path
~~~

**Thứ tự hai rule rất quan trọng:** nếu `labeldrop` chạy trước, rule sau không còn `scrape_path` để đọc.

### Sai lầm dễ gặp: gộp query string vào path

Ví dụ exporter cần `/metrics?format=prometheus`. Tốt nhất tách ra:

~~~yaml
scrape_configs:
  - job_name: formatted-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["exporter.internal:9100"]
~~~

Đường dẫn dùng `__metrics_path__`; tham số được biểu diễn qua `__param_format`. Không nên xem query string là phần giá trị nhãn `__metrics_path__` khi cần thao tác động từng tham số.

## 7. `__param_<name>` — điều khiển query parameters

Một URL scrape có thể có tham số truy vấn:

~~~text
http://exporter.internal:9100/metrics?format=prometheus&region=vn
~~~

Trong Prometheus, `params` là map từ tên tham số sang danh sách giá trị:

~~~yaml
scrape_configs:
  - job_name: custom-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
      region: [vn]
    static_configs:
      - targets: ["exporter.internal:9100"]
~~~

Trong quá trình xử lý target, các nhãn nội bộ tương ứng gồm:

~~~text
__param_format="prometheus"
__param_region="vn"
~~~

Nếu một tham số có nhiều giá trị trong `params`, `__param_<name>` đại diện **giá trị đầu tiên** được dùng để relabel; khi sửa tham số có nhiều giá trị, cần kiểm tra URL thực tế và hành vi của exporter thay vì giả định mọi giá trị đều được thay thế giống nhau.

### 7.1. Ghi đè tham số theo metadata của target

Giả sử cùng exporter hỗ trợ lọc vùng qua `?region=<giá_trị>`. Ta muốn Prometheus gán `region` từ nhãn target:

~~~yaml
scrape_configs:
  - job_name: regional-exporter
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["exporter-a.internal:9100"]
        labels:
          region: vn
      - targets: ["exporter-b.internal:9100"]
        labels:
          region: sg

    relabel_configs:
      - source_labels: [region]
        regex: ([a-z]{2})
        target_label: __param_region
        replacement: $1
~~~

Kỳ vọng hai URL:

~~~text
http://exporter-a.internal:9100/metrics?format=prometheus&region=vn
http://exporter-b.internal:9100/metrics?format=prometheus&region=sg
~~~

Exporter phải có hỗ trợ tham số `region`. Prometheus không tự thay đổi logic exporter dựa trên tên `__param_region`.

Nếu `region` trên target là metadata nhạy cảm hoặc có thể bị kẻ khác kiểm soát, phải kiểm soát giá trị trước khi chuyển sang query parameter. Query strings có thể xuất hiện trong access logs, proxy traces và công cụ giám sát; không đưa password, bearer token hoặc dữ liệu riêng tư vào `__param_*`. Dùng cấu hình authentication, TLS và secret management thích hợp.

### 7.2. Mối quan hệ giữa `__param_target` và `__address__`

`__param_target` **không phải nhãn target mặc định của mọi job**. Nó thường xuất hiện khi một exporter nhận một tham số có tên `target` để thực hiện kiểm tra thay mặt Prometheus, điển hình là Blackbox Exporter.

Trong mô hình này có **hai đích khác nhau**:

- **Đích nghiệp vụ cần kiểm tra:** URL app hoặc dịch vụ, được gửi trong query parameter `target`.
- **Đích scrape thực sự của Prometheus:** địa chỉ HTTP của Blackbox Exporter, được đặt vào `__address__`.

Nếu nhầm hai đích, Prometheus sẽ gọi nhầm ứng dụng theo đường dẫn `/probe` hoặc trả về lỗi 404.

## 8. Ví dụ trọng tâm: Blackbox Exporter với `__param_target`

Giả sử muốn kiểm tra hai URL:

~~~text
http://checkout.production.svc:8080/health
http://billing.production.svc:8080/health
~~~

Blackbox Exporter chạy ở `blackbox-exporter.monitoring.svc:9115`. Với module `http_2xx` đã cấu hình trong Blackbox Exporter, Prometheus có job:

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - "checkout.production.svc:8080"
          - "billing.production.svc:8080"

    relabel_configs:
      # 1. Biến địa chỉ target ban đầu thành URL ứng dụng cần probe.
      - source_labels: [__address__]
        regex: (.+)
        target_label: __param_target
        replacement: http://$1/health

      # 2. Giữ danh tính URL cần probe làm nhãn instance.
      - source_labels: [__param_target]
        target_label: instance

      # 3. Prometheus gửi HTTP scrape tới Blackbox Exporter.
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
~~~

### 8.1. Theo dõi từng bước trên target checkout

**Trước relabeling:**

~~~text
job="blackbox-http"
__address__="checkout.production.svc:8080"
__scheme__="http"
__metrics_path__="/probe"
__param_module="http_2xx"
instance=chưa được thiết lập
~~~

**Sau rule 1:**

~~~text
__param_target="http://checkout.production.svc:8080/health"
~~~

**Sau rule 2:**

~~~text
instance="http://checkout.production.svc:8080/health"
~~~

**Sau rule 3:**

~~~text
__address__="blackbox-exporter.monitoring.svc:9115"
~~~

**URL Prometheus gọi:**

~~~text
http://blackbox-exporter.monitoring.svc:9115/probe?module=http_2xx&target=http%3A%2F%2Fcheckout.production.svc%3A8080%2Fhealth
~~~

Thứ tự của các query parameter trên URL thực tế không quan trọng. Ký tự `:`, `/`... trong URL con được URL-encode khi trở thành giá trị tham số `target`.

**Dữ liệu Prometheus lưu** có nhãn thông thường kiểu:

~~~text
probe_success{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 1
probe_duration_seconds{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 0.043
up{job="blackbox-http",instance="http://checkout.production.svc:8080/health"} 1
~~~

Đây là số liệu minh họa, không phải kết quả thực tế từ một cluster đang chạy.

### 8.2. Vì sao phải đặt `instance` trước khi thay `__address__`?

Nếu không tự đặt `instance`, nhãn mặc định có thể được lấy từ **địa chỉ đã relabel** là `blackbox-exporter.monitoring.svc:9115`. Khi đó các probe khác nhau dễ trở nên khó phân biệt hoặc bị trùng bộ nhãn, vì nhiều URL nghiệp vụ cùng đi qua một exporter.

Khi bạn đặt `instance` bằng `__param_target` trước khi thay `__address__`, mỗi probe có danh tính rõ ràng dù chung một Blackbox Exporter.

### 8.3. `up` và `probe_success` trả lời hai câu hỏi khác nhau

Trong job này:

- `up=1` nghĩa là Prometheus scrape **Blackbox Exporter** thành công.
- `probe_success=1` nghĩa là phép probe tới URL nghiệp vụ thành công theo định nghĩa module (ví dụ HTTP status khớp).
- Hoàn toàn có thể có `up=1` nhưng `probe_success=0`: exporter chạy và trả metrics, song dịch vụ được kiểm tra lỗi hoặc không truy cập được từ exporter.

Một biểu thức cảnh báo minh họa:

~~~promql
probe_success{job="blackbox-http"} == 0
~~~

Nên giám sát riêng `up{job="blackbox-http"} == 0` để phát hiện exporter hoặc đường scrape bị hỏng; đồng thời cần phát hiện target đã biến mất khỏi discovery khi có yêu cầu phải giám sát một tập URL cụ thể.

**Lưu ý an toàn:** không biến Blackbox Exporter thành dịch vụ probe mọi URL do người dùng tùy ý gửi đến. Áp dụng phân quyền mạng và cấu hình kiểm soát các đích hợp lệ để tránh lạm dụng exporter làm công cụ truy cập các địa chỉ nội bộ nhạy cảm.

## 9. Ví dụ Kubernetes: đổi scheme và metrics path từ annotations

Kubernetes SD có thể tạo nhiều target với metadata phong phú. Một tổ chức có thể dùng annotations:

~~~yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/scheme: "https"
    prometheus.io/path: "/internal/metrics"
~~~

Các annotations này **không được Prometheus tự động hiểu thành chính sách scrape**. Bạn cần viết relabeling đọc các nhãn discovery tương ứng.

Ví dụ dùng `role: pod`, chỉ scrape container port tên `metrics`:

~~~yaml
scrape_configs:
  - job_name: kubernetes-annotated-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [production]

    relabel_configs:
      # Chỉ giữ Pod đã được đánh dấu scrape.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"
        action: keep

      # Chỉ chọn cổng metrics do container khai báo.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      # Nếu annotation là http/https, thay scheme; rỗng thì giữ mặc định.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scheme
        regex: (http|https)
        target_label: __scheme__
        replacement: $1

      # Nếu annotation là path bắt đầu bằng /, thay metrics path.
      - source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_path
        regex: (/.*)
        target_label: __metrics_path__
        replacement: $1

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
~~~

Nếu Pod có metrics tại `https://10.20.1.15:9100/internal/metrics`, các nội bộ sau relabeling có thể là:

~~~text
__address__="10.20.1.15:9100"
__scheme__="https"
__metrics_path__="/internal/metrics"
namespace="production"
pod="checkout-abcdef"
~~~

Để kết nối HTTPS thành công cần cấu hình TLS và quyền truy cập phù hợp. Với `role: pod`, một Pod có thể khai báo nhiều cổng; việc `keep` port name giúp tránh scrape nhầm cổng ứng dụng.

### Khi cần thay cả port

Nếu ứng dụng không khai báo cổng metrics hoặc port trong annotation khác port được phát hiện, bạn có thể sửa `__address__`. Nhưng việc nối `host:port` bằng regex rất dễ sai với địa chỉ IPv6, trường hợp có nhiều container và port trùng. Một cách bền vững là **khai báo named port `metrics` trong Pod spec** và lọc theo metadata container port.

Nếu buộc thay port theo annotation trong môi trường **chỉ dùng IPv4**, một quy tắc minh họa là:

~~~yaml
# Chỉ đưa vào relabel_configs sau khi đã quyết định một target/Pod.
- source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ";"
  regex: '([0-9.]+);([0-9]+)'
  target_label: __address__
  replacement: '$1:$2'
~~~

Regex này **không dùng nguyên xi cho IPv6** và không tự loại các target sinh ra từ những cổng khác nhau. Kiểm tra số target sau relabeling để tránh trùng. Nếu cần hỗ trợ dual-stack hoặc có Pod phức tạp, thiết kế discovery/relabeling theo địa chỉ IP thực tế của cluster thay vì giả định mọi IP đều có dấu chấm.

## 10. Ngữ nghĩa relabeling cần nắm để tránh lỗi

Một quy tắc relabeling thường có cấu trúc:

~~~yaml
- source_labels: [label_a, label_b]
  separator: ";"
  regex: '(.*);(.*)'
  target_label: target_label_name
  replacement: '$1-$2'
  action: replace
~~~

Ý nghĩa:

- `source_labels`: các nhãn được đọc tại **thời điểm rule chạy**, theo thứ tự.
- `separator`: chuỗi ghép giá trị, mặc định là dấu chấm phẩy `;`.
- `regex`: biểu thức chính quy dùng so khớp giá trị đã ghép; theo semantics của Prometheus, regex trong relabeling được **neo trên toàn chuỗi** theo mặc định, trừ khi chủ động dùng `.*` để cho phép khớp một phần.
- `target_label`: nhãn được ghi hoặc thay đổi, có thể là tên nội bộ `__address__`, `__scheme__`, `__metrics_path__`, `__param_target`.
- `replacement`: giá trị thay thế; `$1`, `$2` dùng các nhóm bắt được bởi regex.
- `action`: mặc định `replace`; các action khác như `keep`, `drop`, `labelmap`, `labeldrop`... phục vụ mục đích riêng.

### 10.1. `replace` không khớp regex thì sao?

Nếu nhãn đầu vào thiếu hoặc không khớp, quy tắc `replace` không cập nhật target label; giá trị hiện có thường được giữ. Ví dụ:

~~~yaml
- source_labels: [preferred_scheme]
  regex: (http|https)
  target_label: __scheme__
~~~

Nếu `preferred_scheme` không có hoặc là `ftp`, rule không thay `__scheme__`. Điều này hữu ích để dùng giá trị mặc định nhưng cũng đòi hỏi kiểm tra dữ liệu đầu vào; không được mặc định mọi annotation đã được áp dụng.

### 10.2. `keep`/`drop` không sửa URL, mà quyết định có scrape hay không

~~~yaml
- source_labels: [environment]
  regex: production
  action: keep
~~~

Target không có `environment=production` sẽ bị loại ngay ở giai đoạn target relabeling. Với target bị loại, sẽ **không có lượt scrape**, và bạn không thể chờ `up=0` xuất hiện cho target đó; xem dropped targets hoặc discovery để xác định nguyên nhân.

### 10.3. `__tmp*` dùng cho giá trị trung gian

Bạn có thể cần trích xuất một giá trị rồi sử dụng trong rule sau:

~~~yaml
- source_labels: [__address__]
  regex: '([^:]+):[0-9]+'
  target_label: __tmp_hostname
  replacement: '$1'

- source_labels: [__tmp_hostname]
  target_label: node
~~~

Đây là ví dụ giả định target dùng host IPv4/DNS và port; regex không đủ tổng quát cho IPv6. Nhãn `__tmp_hostname` là **nhãn tạm nội bộ** và không nên được giữ trong metric labels cuối cùng. Kết quả `node` là nhãn bình thường, có thể dùng trong PromQL.

### 10.4. Khi nào cần cân nhắc `honor_labels`?

`honor_labels` giải quyết xung đột giữa **nhãn do exporter gửi trong mẫu** và **nhãn target mà Prometheus dự định gắn vào mẫu**. Nó không phải công tắc đổi URL và không thay thế `__address__`/`__scheme__`/`__metrics_path__`/`__param_*`.

Ví dụ một exporter tự phát nhãn `instance`; ở chế độ mặc định `honor_labels: false`, Prometheus ưu tiên nhãn target `instance` và có thể đổi giá trị từ exporter thành `exported_instance`. Khi bật `honor_labels: true`, exporter được ưu tiên khi trùng tên. Vì vậy một hệ thống scrape qua proxy phải vừa đặt đúng nhãn `instance` ở target, vừa cân nhắc nhãn exporter, đặc biệt khi dùng federation hoặc Pushgateway.

## 11. Thực hành kiểm tra target và URL thật

Thay đổi relabeling cần đi theo quy trình có thể kiểm chứng.

**Bước 1 — Ghi nhận mục tiêu.** Với mỗi target, xác định bốn câu hỏi: host:port nào, HTTP hay HTTPS, path nào và những query parameter nào. Ghi chúng thành URL dự kiến trước khi chỉnh cấu hình.

**Bước 2 — Cập nhật đúng `relabel_configs`.** Tìm rule đang thay `__address__` hoặc `instance`; không đổi `metric_relabel_configs` nếu mục tiêu là thay URL scrape.

**Bước 3 — Kiểm tra cú pháp trước khi reload.**

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Dùng đường dẫn đúng môi trường; ví dụ chỉ áp dụng khi Prometheus đọc tệp đó. Kiểm tra cú pháp hợp lệ **không chứng minh endpoint có thể truy cập** hoặc exporter hiểu tham số.

**Bước 4 — Reload theo cơ chế triển khai.** Tùy hệ thống, có thể gửi SIGHUP hoặc dùng HTTP lifecycle endpoint (chỉ khi đã bật `--web.enable-lifecycle`):

~~~bash
curl --fail --silent --show-error \
  -X POST http://127.0.0.1:9090/-/reload
~~~

Không mở lifecycle endpoint ra mạng không tin cậy.

**Bước 5 — Đối chiếu Service Discovery và Targets.** Trong UI Prometheus:

- **Service Discovery** hiển thị nhãn ban đầu, nhãn đã relabel và các target bị drop.
- **Targets** cho biết URL scrape thực tế, Last Scrape, scrape duration, target health và thông báo lỗi.
- **Status / Configuration** giúp xác nhận cấu hình đã được nạp. Log và metric tự giám sát giúp phát hiện reload thất bại.

**Bước 6 — Kiểm tra nhãn của metrics sau ingest.**

~~~promql
# Phân biệt target scrape thành công hay không.
up{job="blackbox-http"}

# Trong job blackbox, phép probe có thành công hay không?
probe_success{job="blackbox-http"}

# Xem các instance được tạo bởi cấu hình job.
count by (job, instance) (up{job="blackbox-http"})

# Đếm số series đầu của TSDB, phục vụ kiểm soát cardinality.
prometheus_tsdb_head_series
~~~

**Không mong chờ các nhãn `__*` xuất hiện trong kết quả TSDB.** Cần xem URL ở Targets và discovered labels để xác minh. Nếu `up=1` nhưng `probe_success=0`, vấn đề nằm ở phép kiểm tra đích nghiệp vụ; nếu `up=0`, hãy xem mạng từ Prometheus đến chính exporter.

### Ví dụ ghi nhận trước/sau thay đổi

| Thuộc tính | Trước relabeling | Sau relabeling theo job blackbox |
| --- | --- | --- |
| `__address__` | `checkout.production.svc:8080` | `blackbox-exporter.monitoring.svc:9115` |
| `__scheme__` | `http` | `http` |
| `__metrics_path__` | `/probe` | `/probe` |
| `__param_module` | `http_2xx` | `http_2xx` |
| `__param_target` | Chưa có | `http://checkout.production.svc:8080/health` |
| `instance` | Chưa có | `http://checkout.production.svc:8080/health` |

Bảng này cũng là một cách kiểm tra trước khi đưa cấu hình vào production: nếu kết quả dự đoán khác điều bạn muốn quan sát, hãy sửa relabeling trước khi triển khai.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `up=0` với lỗi HTTP 404 | `__metrics_path__` sai hoặc exporter không có endpoint đó | Mở URL trong Targets, kiểm tra đường dẫn và response |
| TLS handshake fail | `__scheme__` khác giao thức endpoint, cấu hình CA/cert sai | Kiểm tra scheme, TLS config, server name và chứng chỉ |
| `up=0`, connection refused | `__address__` sai host:port, exporter không lắng nghe hoặc bị chặn mạng | Kiểm tra địa chỉ sau relabeling, service/port, DNS và firewall |
| HTTP 400 từ exporter | Sai hoặc thiếu `__param_*`; module không tồn tại | Xem query string thực tế, tài liệu exporter và log của nó |
| Blackbox exporter hoạt động nhưng app lỗi | `up=1` nhưng `probe_success=0` | Điều tra URL nghiệp vụ, routing, DNS, TLS từ phía exporter |
| Nhiều probe có cùng nhãn `instance` | Quên gán `instance` trước khi thay `__address__` thành một gateway chung | Gán `instance` từ `__param_target` trước khi đổi địa chỉ scrape |
| Thay `__metrics_path__` trong `metric_relabel_configs` mà URL không đổi | Rule chạy sau HTTP scrape | Chuyển logic chỉnh URL sang `relabel_configs` |
| Query `{__address__="..."}` không có dữ liệu | Nhãn nội bộ bị loại trước ingest | Dùng `instance`/job hoặc xem Targets |
| Annotation path được sửa mà target vẫn ở `/metrics` | Không có relabel rule, nguồn metadata sai hoặc regex không khớp | Xem discovered labels và thứ tự rules |
| Target biến mất hẳn | Rule `keep`/`drop` loại target | Xem danh sách dropped targets; kiểm tra selector/regex |
| Scrape bị trùng sau thay cổng | Nhiều discovered target được rewrite về cùng host:port | Lọc cổng và đối chiếu số target trước/sau relabeling |
| Cardinality tăng sau thay đổi nhãn | Thay `instance` liên tục hoặc thêm label động | Chuẩn hóa nhãn, đo số series, giới hạn số giá trị |
| Query parameter chứa token lộ qua log | Đưa bí mật vào `__param_*` hoặc URL | Dùng cơ chế xác thực/secret chuyên dụng, kiểm soát logging |
| `up` chỉ có một instance khi có nhiều URL muốn probe | Các URL gốc bị thay bằng chung địa chỉ exporter và không giữ nhãn phân biệt | Giữ `instance`/nhãn target ổn định trước đổi `__address__` |

## 13. Liên hệ với TSDB, PromQL, Grafana và thiết kế nhãn

Thay `__address__` không nhất thiết phải đổi danh tính series, **nếu bạn giữ một nhãn `instance` ổn định**. Ngược lại, nếu dùng địa chỉ kết nối tạm thời làm `instance`, mỗi lần node/Pod thay IP có thể tạo series mới. Các series cũ vẫn còn trong TSDB theo retention, còn series mới cần tích lũy đủ mẫu để tính `rate()` ổn định.

Với Prometheus hoạt động trên nhiều cluster, nên gắn nhãn `cluster`/`namespace`/`service` phù hợp trước hoặc sau discovery theo mục tiêu dashboard. Tuy nhiên cần phân biệt:

- Các nhãn HTTP điều khiển scrape (`__address__`, `__scheme__`, `__metrics_path__`, `__param_*`) là **nội bộ**, không phải nhãn để phân nhóm trong PromQL.
- Nhãn thông thường như `job`, `instance`, `service`, `namespace` là **nhãn dữ liệu**, ảnh hưởng trực tiếp tới tính toán, alerting rules và số series trong TSDB.
- `global.external_labels` được dùng khi giao tiếp với hệ thống ngoài; không mặc nhiên xuất hiện trên mọi series truy vấn cục bộ.
- `metric_relabel_configs` có thể giảm hoặc đổi số sample trước ingest; `write_relabel_configs` chỉ ảnh hưởng luồng remote write tương ứng.

**Đặc biệt lưu ý quyền riêng tư:** không dùng giá trị `__param_target` mang access token trong query string; không copy tham số chứa thông tin nhạy cảm sang `instance`. Nhãn `instance` thường xuất hiện trong dashboard, alert, các API và hệ thống lưu trữ từ xa.

### Tối ưu hiệu năng

Tự động sinh nhiều scrape targets qua discovery làm số HTTP request tăng theo chu kỳ scrape. Đổi `__address__` để đi qua một proxy cũng không xóa chi phí: proxy có thể trở thành nút nghẽn, gây lỗi lan rộng và tạo kết quả giám sát khó phân biệt. Vì thế hãy:

1. Chỉ giữ target hợp lệ bằng relabeling và lọc đúng metrics port.
2. Giới hạn các nhãn có số giá trị không kiểm soát.
3. Tránh nhiều job scrape cùng backend rồi cộng trùng dữ liệu.
4. Chọn scrape interval và timeout phù hợp; giám sát `up`, `scrape_duration_seconds` và số samples.
5. Khi dùng exporter trung gian, giám sát **cả exporter lẫn đối tượng được probe**.

## 14. Bài tập tự kiểm tra

**Bài 1 — Dự đoán URL.**

Cho cấu hình:

~~~yaml
scrape_configs:
  - job_name: order-api
    scheme: http
    metrics_path: /metrics
    params:
      format: [prometheus]
    static_configs:
      - targets: ["order.internal:9100"]
    relabel_configs:
      - target_label: __scheme__
        replacement: https
      - target_label: __metrics_path__
        replacement: /internal/metrics
~~~

Prometheus sẽ scrape URL nào?

*Đáp án:* `https://order.internal:9100/internal/metrics?format=prometheus`. Để thành công, endpoint cần hỗ trợ HTTPS tại port 9100 và các thiết lập TLS phải hợp lệ.

**Bài 2 — Địa chỉ proxy và instance.**

Target ban đầu `api.internal:8080`, sau relabeling `__address__="blackbox.internal:9115"`. Nếu chưa từng gán `instance`, instance mặc định sẽ là gì?

*Đáp án:* Thường là `blackbox.internal:9115`. Để nhận diện đúng URL nghiệp vụ, gán `instance` từ `__param_target` trước khi đổi `__address__`.

**Bài 3 — Nhãn nào không thể dùng trực tiếp trong PromQL?**

Một target Kubernetes có `__meta_kubernetes_namespace="production"` và `__metrics_path__="/metrics"`, nhưng không có rule tạo nhãn thường. Truy vấn `sum by (namespace) (...)` có phân nhóm theo namespace không?

*Đáp án:* Không dựa trên metadata nội bộ đó. Cần ánh xạ `__meta_kubernetes_namespace` thành nhãn `namespace` trong `relabel_configs`.

**Bài 4 — Tại sao `up` không đủ cho blackbox?**

`up=1` và `probe_success=0` đối với URL thanh toán. Có thể kết luận gì?

*Đáp án:* Prometheus đã scrape Blackbox Exporter thành công, nhưng phép kiểm tra URL thanh toán thất bại. Điều tra mạng, DNS, HTTP status và TLS từ exporter đến dịch vụ đích; không chỉ xem availability của exporter.

**Bài 5 — Thay query parameter động.**

Một job scrape một gateway để kiểm tra hai vùng `vn` và `sg`. Hãy phác thảo quy tắc đọc nhãn `region` của target vào query parameter `region`.

*Gợi ý:*

~~~yaml
- source_labels: [region]
  regex: (vn|sg)
  target_label: __param_region
  replacement: $1
~~~

**Bài 6 — Tại sao rule đổi path không có tác dụng?**

Một kỹ sư đặt `target_label: __metrics_path__` vào `metric_relabel_configs` thay vì `relabel_configs`. Prometheus vẫn gọi `/metrics`. Vì sao?

*Đáp án:* Metric relabeling xử lý mẫu sau khi request đã được gửi; chỉ target relabeling trước scrape mới điều khiển URL.

## 15. Checklist triển khai

- [ ] Xác định đúng URL cần scrape: protocol, host:port, path, query params.
- [ ] Phân biệt `__address__` (kết nối) với `instance` (danh tính time series).
- [ ] Chỉ đổi `__scheme__` sang HTTPS khi endpoint và chứng chỉ cho phép.
- [ ] Đường dẫn `__metrics_path__` hợp lệ và exporter thực sự công bố dữ liệu ở đó.
- [ ] `__param_<name>` mang giá trị cần thiết và backend hiểu tên tham số.
- [ ] Không đưa bí mật hoặc URL chứa token vào query params hoặc nhãn truy vấn.
- [ ] Nếu scrape qua Blackbox Exporter, giữ `instance` trước khi đổi `__address__`.
- [ ] Phân biệt `up` của exporter với `probe_success` của đích được kiểm tra.
- [ ] Quy tắc đổi URL nằm trong `relabel_configs`, áp dụng theo đúng thứ tự.
- [ ] Tránh rewrite nhiều discovered targets thành cùng địa chỉ và bộ nhãn gây trùng.
- [ ] Kiểm tra cấu hình bằng `promtool check config`, reload đúng cơ chế và xem kết quả.
- [ ] Xem URL thực tế trong Targets, nhãn nội bộ trong Service Discovery và nhãn thường trong PromQL.
- [ ] Kiểm tra recording/alerting rules, Grafana và ảnh hưởng tới cardinality sau thay đổi.
- [ ] Có kế hoạch khôi phục cấu hình nếu target bị mất hoặc scrape lỗi sau reload.

**Điểm cần nhớ:** `__address__`, `__scheme__`, `__metrics_path__` và `__param_<name>` là các **điều khiển đường scrape** của Prometheus. Các quy tắc target relabeling có thể sửa chúng trước khi gửi HTTP request. Những nhãn này giúp chọn đúng nơi và cách thu thập dữ liệu; còn `job`, `instance` và các nhãn thường quyết định **cách các mẫu được nhận diện, truy vấn và lưu trong TSDB**.

## Tài liệu tham khảo

- [Prometheus — Cấu hình scrape và kubernetes_sd_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Relabeling và nhãn nội bộ](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Jobs và instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Instrumentation: labels](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Blackbox Exporter](https://github.com/prometheus/blackbox_exporter)
