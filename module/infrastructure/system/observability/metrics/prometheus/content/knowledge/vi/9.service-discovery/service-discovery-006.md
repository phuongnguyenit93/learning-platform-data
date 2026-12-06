# Nhãn metadata từ cơ chế khám phá và thời điểm được sử dụng

## Mục tiêu bài học

Trong hệ thống có nhiều máy ảo, container và Pod, danh sách địa chỉ `/metrics` không còn cố định. **Service discovery** giúp Prometheus phát hiện các target theo trạng thái hạ tầng. Quan trọng hơn, cơ chế khám phá cung cấp **metadata tạm thời** về target: tên Pod, namespace, Kubernetes labels, annotations, tên cổng, nguồn file discovery, v.v. Prometheus dùng các thông tin đó để **quyết định scrape target nào, ở đâu và gắn nhãn nào lên dữ liệu**.

Bài học này thuộc chương **Khám phá dịch vụ** của module **OBSERVABILITY_METRICS_PROMETHEUS**, trong lộ trình vận hành Prometheus từ scrape, discovery, relabeling, thiết kế labels đến PromQL, recording/alerting rules, TSDB, Grafana và xử lý cardinality. Trọng tâm là trả lời: **Nhãn metadata có từ đâu, có hiệu lực ở giai đoạn nào và làm sao giữ lại những thông tin thật sự cần cho việc quan sát?**

Sau bài học, bạn có thể:

1. Phân biệt `__meta_*`, nhãn nội bộ `__*` và nhãn thông thường như `namespace`, `service`, `instance`.
2. Mô tả vòng đời của metadata từ discovery qua `relabel_configs` cho đến scrape và TSDB.
3. Chọn, loại hoặc chuyển metadata Kubernetes và file-based discovery thành target labels bằng những quy tắc có thể kiểm chứng.
4. Giải thích vì sao metadata thường không xuất hiện trực tiếp trong PromQL, dù thấy nó ở trang Service Discovery.
5. Chẩn đoán target bị loại khỏi discovery/relabeling, target vẫn tồn tại nhưng scrape thất bại và cardinality tăng do promote quá nhiều metadata.

## 1. Metadata trong service discovery dùng để làm gì?

Giả sử dịch vụ `checkout` chạy trên Kubernetes. Lúc 10:00 có ba Pod; lúc 10:05 tăng lên năm Pod; lúc 10:10 một Pod bị thay mới với địa chỉ IP khác. Nếu cấu hình `static_configs` thủ công, người vận hành phải sửa các địa chỉ liên tục. `kubernetes_sd_configs` cho phép Prometheus đọc trạng thái API và phát hiện tập target mới.

Kubernetes còn cung cấp ngữ cảnh để lựa chọn target:

- Pod thuộc namespace nào?
- Pod mang nhãn ứng dụng `app=checkout` hay `app=payments`?
- Container có cổng tên `metrics` không?
- Pod có annotation `prometheus.io/scrape: "true"` không?
- Pod nằm trên node nào? Tên Pod là gì? Pod đang ở pha nào?

Những thông tin này xuất hiện trong **nhãn metadata khám phá**, chẳng hạn:

```text
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_name="checkout-7bd8c9f6cf-abc12"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_annotation_prometheus_io_scrape="true"
__meta_kubernetes_pod_container_port_name="metrics"
```

Đây là **ví dụ minh họa**: các nhãn nào xuất hiện tùy vai trò discovery, thuộc tính thực của tài nguyên và phiên bản Prometheus. Tên nhãn/annotation Kubernetes có ký tự đặc biệt được chuẩn hóa cho tên `__meta_*`; ví dụ `prometheus.io/scrape` trở thành hậu tố `prometheus_io_scrape`.

Chỉ nhìn các nhãn trên **chưa thể kết luận** Prometheus sẽ lưu các nhãn đó trong TSDB. Phần lớn metadata chỉ có trong giai đoạn **target relabeling** để giúp quyết định việc thu thập.

## 2. Vòng đời: khám phá → relabel target → scrape → lưu mẫu

```mermaid
flowchart TD
  A["Service discovery: Kubernetes / file_sd / cloud"] --> B["Target + __meta_* + các nhãn nội bộ"]
  B --> C["relabel_configs (theo thứ tự)"]
  C --> D{"Target được giữ?"}
  D -->|Không| X["Dropped target: không scrape"]
  D -->|Có| E["Bỏ nhãn __* còn lại; hoàn tất target labels"]
  E --> F["HTTP scrape /metrics"]
  F --> G["Mẫu từ exporter + target labels"]
  G --> H["metric_relabel_configs"]
  H --> I["Local TSDB"]
  I --> J["PromQL / Grafana / recording & alerting rules"]
```

Để hiểu chính xác **thời điểm sử dụng metadata**, phân chia thành các bước:

| Thời điểm | Dữ liệu sẵn có | Có thể làm gì? |
|---|---|---|
| **T0 — Discovery** | Target và `__meta_*` do nguồn khám phá tạo; các nhãn nội bộ của scrape job | Biết target đến từ đâu, có thuộc tính nào, địa chỉ/cổng nào được phát hiện. |
| **T1 — `relabel_configs`** | Bộ nhãn target đang chứa `__meta_*`, `__address__`, `__scheme__`, `__metrics_path__`,... | Dùng `keep`/`drop` để lọc target, `replace`/`labelmap` để giữ nhãn quan sát, sửa URL scrape. |
| **T2 — Kết thúc target relabeling** | Những target được giữ, đã xác định nhãn thông thường | Prometheus **loại các nhãn bắt đầu bằng `__` khỏi label set**; metadata không được chủ động chuyển đổi sẽ mất khỏi nhãn target cuối. |
| **T3 — Scrape** | URL/định danh target đã hoàn tất; body metrics từ ứng dụng/exporter | Thực hiện request, tạo chỉ số scrape và kết hợp nhãn target với các mẫu. |
| **T4 — `metric_relabel_configs`** | Mẫu metrics đã scrape và nhãn có thể ingest | Lọc/đổi nhãn mẫu metrics; **không còn `__meta_*` gốc** để tra cứu trong giai đoạn này. |
| **T5 — TSDB, PromQL, Grafana** | Những metric name và nhãn đã lưu | Truy vấn theo các nhãn được giữ như `namespace`, `app`, `pod`, `job`, `instance`. |

**Quy tắc cốt lõi:** Nhãn bắt đầu bằng `__meta_` chỉ hữu dụng khi Prometheus **đang xử lý target trước scrape**. Muốn đưa `__meta_kubernetes_namespace` vào dashboard thì phải **sao chép/đổi tên** thành `namespace` tại `relabel_configs`. Nếu không làm, truy vấn:

```promql
up{__meta_kubernetes_namespace="production"}
```

không phải cách đúng để tìm các target Kubernetes đã ingest. Thay vào đó, nếu đã promote metadata thành nhãn `namespace`:

```promql
up{job="kubernetes-pods",namespace="production"}
```

Lưu ý: `up` được tạo cho target đang được scrape, không phải chỉ cho những target *đã từng* được discovery nhưng bị loại ở relabeling.

## 3. Phân biệt các nhóm nhãn theo vòng đời

### 3.1. Nhãn metadata `__meta_*`

Được **service discovery** sinh ra từ nguồn hạ tầng. Chúng thường là đầu vào của quy tắc relabel target:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_label_app
__meta_kubernetes_pod_annotation_prometheus_io_scrape
__meta_filepath
```

Kubernetes, file SD, cloud SD và các tích hợp khác có **tập meta labels khác nhau**. Không được suy đoán rằng mọi `__meta_*` đều tồn tại ở tất cả target.

### 3.2. Nhãn nội bộ `__address__`, `__scheme__`, `__metrics_path__`

Prometheus tự đặt các nhãn phục vụ định nghĩa URL scrape. Ví dụ:

```text
__address__="10.42.0.18:8080"
__scheme__="http"
__metrics_path__="/metrics"
job="kubernetes-pods"
```

Có thể thay đổi các giá trị nội bộ ở **target relabeling**:

| Nhãn | Vai trò | Ví dụ |
|---|---|---|
| `__address__` | Địa chỉ `host:port` để scrape | `10.42.0.18:8080` |
| `__scheme__` | HTTP hay HTTPS | `https` |
| `__metrics_path__` | Đường dẫn endpoint metrics | `/internal/metrics` |
| `__param_<name>` | Giá trị đầu tiên của query parameter tương ứng | `__param_module` cho blackbox exporter |
| `__scrape_interval__` / `__scrape_timeout__` | Lịch scrape/timeout theo target, với các phiên bản có hỗ trợ ghi đè qua relabel | `15s` / `10s` |
| `__tmp*` | Nhãn trung gian do người viết rules tạo ra | `__tmp_app` |

Sau relabel, nhãn bắt đầu bằng `__` bị loại khỏi **nhãn lưu trên series**, nhưng giá trị đã được áp dụng để xác định URL và hành vi scrape. Khi `instance` chưa được gán bằng relabel, Prometheus thường đặt mặc định `instance` theo `__address__` **sau** giai đoạn target relabeling.

### 3.3. Nhãn thông thường được giữ trong TSDB

Ví dụ: `job`, `instance`, `namespace`, `app`, `environment`, `team`, `pod`. Những nhãn này có thể đến từ:

- Nhãn mặc định từ scrape job (`job` và thường là `instance`).
- `labels` gán bởi `static_configs` hoặc các nguồn khác.
- Metadata được chuyển thành nhãn bằng `relabel_configs`.
- Nhãn có sẵn bên trong mẫu metric do exporter trả về, sau khi Prometheus giải quyết xung đột nhãn với target.

Ví dụ:

```text
# Trước khi relabel
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_label_app="checkout"
__address__="10.42.0.18:8080"
job="kubernetes-pods"

# Sau khi áp dụng quy tắc chuyển metadata
namespace="production"
app="checkout"
job="kubernetes-pods"
instance="10.42.0.18:8080"
```

Đây là **biểu diễn dễ hiểu**, không phải log runtime thật. Metadata còn lại biến mất; tên và giá trị `namespace`, `app` tồn tại vì đã chủ động được chuyển đổi.

## 4. Metadata đến từ những cơ chế khám phá nào?

### 4.1. Kubernetes service discovery

Prometheus có nhiều role như `pod`, `service`, `node` và `endpointslice`. **Role quyết định loại target được phát hiện và bộ metadata**.

| Role | Một số metadata thường gặp | Tình huống |
|---|---|---|
| `pod` | `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_name`, `__meta_kubernetes_pod_ip`, `__meta_kubernetes_pod_label_app`, `__meta_kubernetes_pod_annotation_<name>`, `__meta_kubernetes_pod_container_port_name`, `__meta_kubernetes_pod_phase` | Scrape metrics của container/Pod. |
| `service` | `__meta_kubernetes_service_name`, `__meta_kubernetes_service_port_name`, `__meta_kubernetes_service_label_<name>`, `__meta_kubernetes_namespace` | Theo dõi endpoint được công bố dưới dạng Service. |
| `node` | `__meta_kubernetes_node_name`, `__meta_kubernetes_node_label_<name>`, `__meta_kubernetes_node_address_<type>` | Khám phá target liên quan tới Node. |
| `endpointslice` | Các `__meta_kubernetes_endpointslice_*` và metadata endpoint/target liên quan | Khám phá endpoint thực sau các Service. |

**Chú ý đến quy tắc chuẩn hóa tên:** Kubernetes label `app.kubernetes.io/name` không trở thành `__meta_kubernetes_pod_label_app.kubernetes.io/name`. Vì ký tự không hợp lệ được đổi thành dấu gạch dưới, meta label có dạng:

```text
__meta_kubernetes_pod_label_app_kubernetes_io_name
```

Khi chưa biết chắc tên cụ thể, mở **Status → Service Discovery** để xem danh sách nhãn mà Prometheus thực sự phát hiện.

#### Metadata không phải lúc nào cũng được attach

Các thông tin bên ngoài tài nguyên chính của role, như namespace labels hoặc node labels trên Pod target, có thể yêu cầu:

```yaml
kubernetes_sd_configs:
  - role: pod
    attach_metadata:
      namespace: true
      node: true
```

Cần quyền Kubernetes API tương ứng để Prometheus **list/watch** thêm tài nguyên Namespace/Node. Phần cấu hình trên **không tự cấp RBAC**. Nếu không bật hoặc không có quyền, các nhãn phụ thuộc vào `attach_metadata` có thể không xuất hiện. Đừng nhầm điều đó với một lỗi regex.

### 4.2. File-based service discovery

`file_sd_configs` đọc danh sách target từ những file YAML/JSON. Mỗi target từ file có metadata:

```text
__meta_filepath="/etc/prometheus/targets/checkout-production.yml"
```

Nhãn `__meta_filepath` cho biết **file nào chứa target** và chỉ tồn tại khi relabeling; nó có thể dùng để chọn environment theo tên file, hoặc chỉ định thêm nhãn nguồn, nếu cấu trúc file nhất quán.

Khác với `__meta_filepath`, các nhãn được khai báo **trực tiếp** trong `labels:` của một target group là nhãn target thông thường, ví dụ `environment: production`; chúng không cần được promote từ `__meta_*` mới tồn tại.

### 4.3. Cloud, DNS, Consul và nguồn khác

Các nguồn cloud/discovery cung cấp metadata riêng như vùng triển khai, ID instance, tags, dịch vụ và các thuộc tính máy. Mẫu tên thường bắt đầu bằng `__meta_<source>_...` nhưng **không phải contract chung giữa tất cả nguồn**.

Nên tham khảo phần service discovery cho **nguồn và phiên bản Prometheus đang chạy**, rồi viết relabel rules dựa trên meta labels thực tế. Không đưa hàng loạt tag cloud vào series chỉ vì chúng có mặt trong discovery.

## 5. Sử dụng metadata ở `relabel_configs`

Một scrape job chạy các relabel rules **theo đúng thứ tự cấu hình**. Mỗi rule đọc bộ nhãn hiện tại, có thể giữ/bỏ target, thêm/đổi một nhãn hoặc chuẩn hóa nhãn cho quy tắc tiếp theo.

### 5.1. `keep` và `drop`: chọn target

Ví dụ giả định đã dùng `kubernetes_sd_configs: [{role: pod}]`:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: production
    action: keep

  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    regex: "true"
    action: keep

  - source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
    action: keep
```

Chỉ những target **đồng thời** thuộc namespace `production`, có annotation `prometheus.io/scrape: "true"` và có container port tên `metrics` mới đi tiếp. Đây là cơ chế **lọc trước scrape**, tiết kiệm cả request tới target không cần quan sát.

Định dạng regex ở relabeling dùng RE2 và **được neo toàn bộ chuỗi**; `regex: production` khớp đúng `production`, không tự động khớp `production-a`. Khi một nhãn nguồn không tồn tại, Prometheus đọc nó như chuỗi rỗng `""`. Vì vậy `action: keep` với `regex: "true"` cũng bỏ những target không có annotation.

Để loại namespace cụ thể, có thể dùng:

```yaml
- source_labels: [__meta_kubernetes_namespace]
  regex: development|sandbox
  action: drop
```

**Cảnh báo thiết kế:** bỏ target có thể khiến chuỗi `up` của target đó không còn tồn tại; điều này **khác** với target đang được scrape nhưng thất bại và trả `up=0`. Quyết định lọc namespace/Pod nên phù hợp với mục tiêu phát hiện sự cố.

### 5.2. `replace`: chuyển metadata thành nhãn bền vững

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - source_labels: [__meta_kubernetes_pod_label_app]
    regex: (.+)
    target_label: app
    action: replace

  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
    action: replace
```

Sau relabel, các series từ target có thể mang:

```text
namespace="production"
app="checkout"
pod="checkout-7bd8c9f6cf-abc12"
```

Ở rule thứ hai, `regex: (.+)` chỉ nhận giá trị không rỗng; nó giúp tránh tạo nhãn `app` khi metadata không có nội dung. `replace` chỉ tạo/thay nhãn đích khi regex khớp.

Điều này **không biến toàn bộ Kubernetes metadata thành series labels**. Chỉ ba thuộc tính đã chọn được đưa vào label set cuối. Nên chọn những chiều phân tích có mục đích, ổn định và phù hợp giới hạn cardinality.

### 5.3. `labelmap`: chuyển cả nhóm tên nhãn (sử dụng có chọn lọc)

Nếu muốn giữ hai nhãn Kubernetes `app` và `team`, có thể dùng:

```yaml
relabel_configs:
  - action: labelmap
    regex: __meta_kubernetes_pod_label_(app|team)
    replacement: $1
```

Quy tắc này duyệt **tên nhãn nguồn** và sao chép các giá trị khớp thành `app`, `team`. `labelmap` không hoạt động giống `replace` trên giá trị duy nhất từ `source_labels`.

Hạn chế cấu hình quá rộng:

```yaml
# Tránh sử dụng rộng trong production khi chưa kiểm soát nhãn:
- action: labelmap
  regex: __meta_kubernetes_pod_label_(.*)
```

Quy tắc như trên có thể mang theo hàng chục nhãn, làm tăng cardinality và có rủi ro trùng tên nhãn sau chuẩn hóa. Nên có danh sách nhãn allowlist và đánh giá ảnh hưởng trước khi triển khai.

### 5.4. `__tmp`: lưu trạng thái giữa các rule

Khi nhiều bước cùng cần một giá trị trung gian, dùng tiền tố `__tmp`:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: __tmp_app

  - source_labels: [__tmp_app]
    regex: checkout|payments
    action: keep

  - source_labels: [__tmp_app]
    target_label: service
```

`__tmp_app` chỉ tồn tại để truyền giá trị giữa các bước. Sau target relabeling, nhãn tạm bị bỏ cùng những nhãn bắt đầu bằng `__` khác; `service` mới là nhãn muốn lưu. `__tmp` được dành cho mục đích của người viết relabel rules, tránh trùng với nhãn nội bộ do Prometheus tự tạo.

### 5.5. Metadata dùng để đổi URL scrape

Không phải lúc nào metadata cũng được sao chép thành nhãn thông thường. Nó có thể giúp **đặt chính xác endpoint**:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
    regex: (/.+)
    target_label: __metrics_path__
    action: replace
```

Khi Pod có annotation `prometheus.io/path: /internal/metrics`, quy tắc trên ghi `__metrics_path__=/internal/metrics`. Giá trị này ảnh hưởng đến **HTTP URL** được scrape; nó **không xuất hiện thành label tên `__metrics_path__` trong TSDB**.

Một trường hợp khác là sửa `__address__` bằng IP/cổng lấy từ metadata. Cần kiểm chứng địa chỉ cuối có đủ `host:port`, đường mạng từ Prometheus đến target và các quy tắc khác không ghi đè. Với Kubernetes `pod` role, các container có cổng đã khai báo thường được discovery tạo target sẵn với địa chỉ IP và cổng; chỉ thay `__address__` khi có yêu cầu thực tế.

## 6. Ví dụ đầy đủ: chỉ scrape Pod có annotation và port `metrics`

Giả sử cụm Kubernetes có những Pod sau:

| Pod | Namespace | App label | Annotation scrape | Container port name |
|---|---|---|---|---|
| `checkout-a` | `production` | `checkout` | `true` | `metrics` |
| `checkout-b` | `production` | `checkout` | `true` | `metrics` |
| `checkout-test` | `development` | `checkout` | `true` | `metrics` |
| `payments-a` | `production` | `payments` | *không có* | `metrics` |
| `worker-a` | `production` | `worker` | `true` | `http` |

Ta muốn scrape **chỉ hai target đầu tiên**. Ví dụ trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: kubernetes-pods
    metrics_path: /metrics
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # 1. Giữ đúng namespace cần giám sát
      - source_labels: [__meta_kubernetes_namespace]
        regex: production
        action: keep

      # 2. Giữ Pod chủ động bật scrape
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      # 3. Giữ đúng cổng được đặt tên metrics
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      # 4. Chỉ giữ Pod ở pha Running
      - source_labels: [__meta_kubernetes_pod_phase]
        regex: Running
        action: keep

      # 5. Chuyển một số metadata hữu ích thành target labels
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: (.+)
        target_label: app
```

**Điều kiện thực hiện:** Prometheus cần có thông tin kết nối/Kubernetes API và quyền RBAC để discovery Pod; endpoint `/metrics` phải hoạt động ở đúng cổng `metrics`, và Prometheus phải kết nối được tới Pod IP từ vị trí nó chạy. Nếu ứng dụng dùng TLS, authentication hoặc metrics path khác, cần cấu hình thêm phù hợp.

### 6.1. Phân tích từng target

| Target | Sau namespace | Sau annotation | Sau port | Kết quả |
|---|---|---|---|---|
| `checkout-a` | Giữ | Giữ | Giữ | **Scrape**, chuyển `namespace`, `app`, `pod` |
| `checkout-b` | Giữ | Giữ | Giữ | **Scrape**, chuyển `namespace`, `app`, `pod` |
| `checkout-test` | **Loại** | — | — | Không scrape |
| `payments-a` | Giữ | **Loại** | — | Không scrape |
| `worker-a` | Giữ | Giữ | **Loại** | Không scrape |

Khi hai Pod thành công, mỗi target có thể sinh một chuỗi:

```promql
up{job="kubernetes-pods",namespace="production",app="checkout"}
```

Nếu hai target đều khỏe, có hai chuỗi với `pod`/`instance` khác nhau, mỗi chuỗi bằng `1`. Nếu một target vẫn nằm trong danh sách nhưng scrape lỗi, chuỗi của target ấy có giá trị `0`. Nếu một target bị loại hoàn toàn, nó **không có chuỗi `up` tương ứng** trong kết quả hiện tại.

**Lựa chọn quan trọng:** Rule giữ Pod ở pha `Running` có thể khiến Pod `Pending` hoặc `Failed` không có trong danh sách scrape. Nếu mục tiêu là giám sát lỗi vòng đời Pod, cần **một nguồn metrics trạng thái Kubernetes riêng** (chẳng hạn kube-state-metrics) và thiết kế cảnh báo dựa trên số Pod mong đợi. Một filter discovery quá chặt không thay thế được giám sát trạng thái hạ tầng.

### 6.2. Vì sao nên quan sát từ PromQL bằng nhãn thông thường?

```promql
# Đếm target còn có series up trong mỗi ứng dụng/namespace
count by (namespace, app) (
  up{job="kubernetes-pods"}
)

# Đếm target có lần scrape gần nhất thành công
sum by (namespace, app) (
  up{job="kubernetes-pods"}
)

# Target còn được scrape nhưng lần cuối thất bại
up{job="kubernetes-pods"} == 0
```

**Diễn giải đúng:** `count(up)` đếm các series `up`, bao gồm target đang có `up=0`; `sum(up)` đếm target có giá trị `1` nếu mọi `up` chỉ nhận `0` hoặc `1`. Cả hai **không tự biết số Pod kỳ vọng** nếu target bị loại bởi discovery/relabeling. Đừng sử dụng chúng đơn độc để kết luận hệ thống không thiếu replica.

## 7. Ví dụ file SD: `__meta_filepath` xuất hiện và biến mất khi nào?

Trường hợp không dùng Kubernetes, ứng dụng cập nhật danh sách endpoint qua file:

```yaml
# /etc/prometheus/targets/checkout-production.yml
- targets:
    - checkout-1:8080
    - checkout-2:8080
  labels:
    service: checkout
```

Job Prometheus:

```yaml
scrape_configs:
  - job_name: checkout-discovered
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/checkout-*.yml

    relabel_configs:
      - source_labels: [__meta_filepath]
        regex: '.*/checkout-(production|staging)\.yml'
        target_label: environment
        replacement: '$1'
```

Khi discovery đọc file `checkout-production.yml`:

1. File SD tạo target với `__meta_filepath` trỏ tới đường dẫn file.
2. Rule `replace` lấy phần `production` từ đường dẫn và tạo nhãn `environment="production"`.
3. Sau target relabeling, `__meta_filepath` bị bỏ khỏi nhãn target cuối.
4. Các sample đã ingest có thể mang `job="checkout-discovered"`, `service="checkout"` và `environment="production"`, nhưng không có `__meta_filepath`.

Ví dụ quy ước tên file chỉ phù hợp khi chính sách đặt tên được quản lý chặt. Nếu tên file thay đổi ngoài pattern, `regex` không khớp và nhãn `environment` có thể không được thêm. Trong vận hành, khai báo thẳng `environment` ở `labels` của file SD thường **đơn giản hơn** nếu hệ thống sinh file đã biết environment.

Khi file hoặc một target trong file bị xóa, discovery cập nhật và target có thể biến mất khỏi tập scrape. Điều đó vẫn khác với endpoint còn trong discovery nhưng request HTTP thất bại.

## 8. Những bẫy về thời điểm và xung đột nhãn

### 8.1. Dùng `__meta_*` trong `metric_relabel_configs`

Cấu hình sau **không tạo nhãn `namespace` như dự định**:

```yaml
metric_relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
```

Lý do: `metric_relabel_configs` chạy sau khi scrape, trong khi `__meta_kubernetes_namespace` đã bị loại ở cuối **target relabeling**. Phải chuyển đoạn quy tắc ấy sang `relabel_configs`.

So sánh nhanh:

| Vấn đề muốn xử lý | Đúng thời điểm | Cấu hình |
|---|---|---|
| Chỉ scrape Pod thuộc namespace `production` | Trước scrape | `relabel_configs` với `__meta_kubernetes_namespace` |
| Gắn nhãn `namespace` cho tất cả sample của target | Trước scrape | `relabel_configs` chuyển `__meta_kubernetes_namespace` sang `namespace` |
| Bỏ metric `debug_*` từ endpoint đã scrape | Sau scrape, trước ingest | `metric_relabel_configs` với `__name__` |
| Lọc mẫu cần gửi ra remote storage | Sau quá trình ingest/chuẩn bị remote write | `write_relabel_configs` trong cấu hình remote write |

Ngoài ra `metric_relabel_configs` **không ảnh hưởng các series tự sinh của lần scrape** như `up` theo cách nó lọc những mẫu từ exporter. Muốn loại bỏ một target khỏi scrape, cần dùng **target relabeling**.

### 8.2. `labelmap` mọi metadata và hệ quả cardinality

Giả sử mỗi Pod có labels `app`, `team`, `version`, `tenant_id`, `build_sha`, `deployment_id` và hơn 10 annotations. Dùng `labelmap` trên toàn bộ `__meta_kubernetes_pod_label_(.*)` có thể đưa cả nhãn biến động nhanh vào TSDB.

Ví dụ một metric có 5 `route`, 4 `status`, 20 Pod và 100 giá trị `tenant_id` (nếu mỗi Pod thực sự xuất nhiều tenant series), số tổ hợp có thể lên tới:

```text
5 routes × 4 status × 20 pod × 100 tenant
= 40.000 time series cho một metric
```

Con số là **giới hạn giả định nếu tất cả tổ hợp xuất hiện**, không phải dự đoán số series thật. Với target labels, `tenant_id` chỉ có **một giá trị trên mỗi target tại một thời điểm**; không được nhân thêm 100 nếu đó chỉ là metadata của Pod và mỗi Pod không mang nhiều giá trị. Cardinality thực phụ thuộc vào **các tổ hợp nhãn thực sự được ingest**, histogram buckets, số metric và các thay đổi theo thời gian.

Chọn nhãn có ý nghĩa vận hành (ví dụ `namespace`, `app`, `environment`, đôi khi `pod`), tránh đưa thông tin định danh người dùng, request, build ngắn hạn hay nhiều nhãn động thành series labels chỉ để tiện tìm kiếm. Dùng logs/traces khi cần thông tin từng request.

### 8.3. Xung đột giữa nhãn của exporter và nhãn target

Giả sử exporter xuất:

```text
http_requests_total{job="internal",route="/checkout"} 10
```

Nhưng job của Prometheus là `kubernetes-pods`. Với `honor_labels: false` (mặc định), Prometheus ưu tiên **target label** khi có xung đột và đổi nhãn của exporter thành `exported_job`:

```text
http_requests_total{
  job="kubernetes-pods",
  exported_job="internal",
  route="/checkout",
  namespace="production"
}
```

Nếu `honor_labels: true`, nhãn trùng của mẫu từ exporter được giữ và target label xung đột có thể bị bỏ; chỉ dùng khi thật sự hiểu ảnh hưởng. `honor_labels` không làm metadata `__meta_*` tự xuất hiện trong dữ liệu đã lưu.

### 8.4. Thứ tự relabel rules

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: __tmp_app

  - source_labels: [__tmp_app]
    regex: checkout
    action: keep

  - source_labels: [__tmp_app]
    target_label: app
```

Rule thứ hai dựa vào kết quả của rule thứ nhất. Nếu đổi thứ tự, `__tmp_app` chưa được thiết lập và rule `keep` có thể loại toàn bộ target. Khi phát hiện không có target, hãy xem **quá trình relabel theo từng bước**, thay vì chỉ đọc final labels.

## 9. Quan sát và gỡ lỗi metadata trên Prometheus

### 9.1. Trang **Status → Service Discovery**

Trang Service Discovery (tên/vị trí giao diện tùy phiên bản) cho phép đối chiếu **discovered labels** với **labels sau relabeling**, cũng như target bị loại. Những phiên bản mới có công cụ trực quan hóa từng bước target relabeling, giúp xác định rule nào đổi nhãn hoặc drop target.

Trình tự khi nghi ngờ metadata không được xử lý:

1. Kiểm tra scrape job có xuất hiện trong **Status → Configuration** không, và `kubernetes_sd_configs` / `file_sd_configs` đúng.
2. Vào **Service Discovery**, tìm target và quan sát bộ nhãn `__meta_*` thực tế.
3. Xác nhận tên metadata trong `source_labels` **trùng chính xác**, kể cả ký tự gạch dưới đã chuẩn hóa.
4. Kiểm tra từng rule `keep`, `drop`, `replace`, `labelmap` theo thứ tự; xác định target có bị loại hay không.
5. Nếu target được giữ, xem **final labels** và URL scrape ở **Status → Targets**.
6. Truy vấn `up{job="..."}` và một metric thực tế để xác minh nhãn `namespace`, `app` đã vào TSDB.

Không phải UI ở mọi phiên bản đều hiển thị cùng mức chi tiết; khi cần có thể dùng **HTTP API** để kiểm tra.

### 9.2. API target: discovered labels khác final labels

Prometheus cung cấp endpoint API tương ứng, ví dụ:

```bash
curl -sS 'http://localhost:9090/api/v1/targets?state=any'
```

Trong response JSON, các đối tượng target có thể mang hai nhóm thông tin khác nhau:

```json
{
  "discoveredLabels": {
    "__address__": "10.42.0.18:8080",
    "__meta_kubernetes_namespace": "production",
    "__meta_kubernetes_pod_label_app": "checkout"
  },
  "labels": {
    "job": "kubernetes-pods",
    "instance": "10.42.0.18:8080",
    "namespace": "production",
    "app": "checkout"
  }
}
```

Đây là **trích đoạn minh họa các trường**, không phải JSON đầy đủ của API. `discoveredLabels` thể hiện dữ liệu trước target relabeling; `labels` là nhãn target cuối. Endpoint có thêm thông tin như scrape URL, trạng thái và lỗi gần nhất đối với target đang hoạt động.

**Giới hạn:** target đã bị drop có thể có biểu diễn khác target đang hoạt động; số lượng dropped targets được giữ trong bộ nhớ và hiển thị phụ thuộc cấu hình/giới hạn. Không coi số phần tử API trả về là kiểm kê tuyệt đối của mọi object Kubernetes.

### 9.3. Kiểm tra cấu hình và hành vi thực

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Lệnh kiểm tra giúp phát hiện YAML và schema không hợp lệ; nó **không xác minh** Kubernetes RBAC, kết nối API, DNS/Pod IP hay metadata có xuất hiện ở target thật. Sau khi áp dụng/reload cấu hình, cần kiểm tra trạng thái discovery, target và số series thực.

Một số câu hỏi thường gặp:

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy `__meta_kubernetes_namespace` | Đang xem **final labels** thay vì discovered labels; hoặc role/nguồn khác | Mở Service Discovery, kiểm tra role và loại target |
| Không thấy namespace labels của Kubernetes Namespace | Chưa bật `attach_metadata.namespace` hoặc thiếu quyền RBAC | Kiểm tra SD config, quyền list/watch Namespaces |
| `__meta_kubernetes_pod_label_app` không có | Pod không đặt label `app`, hoặc dùng tên `app.kubernetes.io/name` | Xem labels thật của Pod và tên meta sau chuẩn hóa |
| Không có target checkout | Rule `keep` regex sai hoặc thiếu annotation/port, source label rỗng | Xem discovered labels và từng rule |
| Target có mặt nhưng `up=0` | URL metrics, TLS, credentials, exporter hoặc kết nối lỗi | Xem Last Error trong Targets |
| Target `up=1` nhưng không thấy `namespace` | Chưa chuyển `__meta_kubernetes_namespace` bằng target relabel | Kiểm tra final labels, `relabel_configs` |
| Số series tăng sau thêm `labelmap` | Mang theo các nhãn biến động hoặc quá nhiều tổ hợp nhãn | Thu hẹp regex, kiểm tra nhãn đã lưu và `prometheus_tsdb_head_series` |
| Dùng `metric_relabel_configs` với `__meta_*` không có tác dụng | Metadata đã bị loại sau target relabeling | Chuyển sang `relabel_configs` |

## 10. Bài thực hành: dự đoán bộ nhãn sau discovery và relabeling

**Bối cảnh:** Prometheus phát hiện ba target Kubernetes:

| Target | `__address__` | Namespace | `app` | Annotation scrape |
|---|---|---|---|---|
| A | `10.1.1.10:8080` | `production` | `checkout` | `true` |
| B | `10.1.1.11:8080` | `staging` | `checkout` | `true` |
| C | `10.1.1.12:8080` | `production` | `billing` | *không có* |

Các cột namespace/app/annotation phía trên tương ứng với `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_label_app` và `__meta_kubernetes_pod_annotation_prometheus_io_scrape` trong label set ban đầu. Job name là `kubernetes-pods`.

Áp dụng các rule:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: production
    action: keep

  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    regex: "true"
    action: keep

  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

**Yêu cầu:**

1. Target nào được giữ để scrape? Target nào bị loại ở rule thứ mấy?
2. Những nhãn nào còn lại ở target được giữ sau relabeling?
3. Truy vấn PromQL nào chọn tất cả target `app=checkout` ở `production`?
4. Nếu A còn trong discovery nhưng endpoint trả HTTP 500, `up` là bao nhiêu?
5. Nếu A bị xóa khỏi Kubernetes SD, có thể kỳ vọng `up=0` mãi không? Vì sao?
6. Nếu muốn giữ nhãn Pod tên `__meta_kubernetes_pod_name`, phải thêm quy tắc tại giai đoạn nào?

### Lời giải tham khảo

1. **A** được giữ. **B** bị loại ở rule thứ nhất vì namespace `staging`. **C** qua rule thứ nhất nhưng bị loại ở rule thứ hai vì không có annotation tương ứng (giá trị thiếu thành chuỗi rỗng).
2. A có những nhãn thông thường như `job="kubernetes-pods"`, `instance="10.1.1.10:8080"`, `namespace="production"`, `app="checkout"`. Các `__meta_*` bị bỏ. `instance` ở đây là mặc định khi chưa chủ động thay đổi trong relabeling.
3. Truy vấn: `up{job="kubernetes-pods",namespace="production",app="checkout"}`.
4. Nếu request scrape tới target A trả lỗi HTTP 500, lần scrape thất bại, `up=0`.
5. **Không**: khi target không còn được discovery, Prometheus ngừng scrape nó; chuỗi `up` của target đó không tiếp tục cập nhật như target hiện diện và có thể trở thành stale/không xuất hiện trong instant query. Cần giám sát số replica kỳ vọng và discovery để phát hiện mất target.
6. Trong `relabel_configs`, dùng `replace` từ `__meta_kubernetes_pod_name` thành nhãn `pod` **trước khi metadata bị loại**.

**Tiêu chí hoàn thành:** giải thích đúng nguồn và thời điểm sử dụng `__meta_*`; không nhầm dropped target với failed scrape; biết promote một vài metadata hữu ích thành target labels và tránh mở rộng cardinality vô kiểm soát.

## 11. Ghi nhớ

- **Service discovery** tìm target và sinh **metadata tạm thời**. Nhãn `__meta_*` phụ thuộc cơ chế khám phá và chỉ sẵn có trong **target relabeling**.
- `relabel_configs` chạy **trước scrape**, theo thứ tự; dùng `keep`/`drop` để chọn target, `replace`/`labelmap` để chuyển metadata thành nhãn thông thường hoặc đổi cấu hình URL qua nhãn nội bộ.
- Nhãn có tiền tố `__` bị loại **sau target relabeling**. Muốn truy vấn metadata bằng PromQL, **phải chủ động chuyển** nó thành `namespace`, `app`, `pod` hoặc nhãn thông thường khác.
- `metric_relabel_configs` chạy **sau scrape, trước ingest**, khi `__meta_*` gốc không còn trong nhãn target; không dùng nó để lọc Pod hoặc chọn namespace trước scrape.
- **Dropped target không đồng nghĩa `up=0`**. Với target biến mất khỏi discovery hoặc bị relabel drop, có thể không còn series `up` để truy vấn.
- Chỉ giữ metadata đáp ứng câu hỏi giám sát; dùng `labelmap` có allowlist, kiểm soát cardinality, và dựa vào logs/traces cho các định danh biến động theo sự kiện.
- Khi xảy ra lỗi, kiểm tra **discovered labels → các bước relabeling → final labels → scrape → TSDB/PromQL**, kết hợp UI, API và `promtool`.

## Tài liệu tham khảo

- [Prometheus — Configuration và relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): nguồn, vòng đời nhãn nội bộ, `__meta_*`, `__tmp`, regex và các action.
- [Prometheus — Kubernetes service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): từng role và danh sách metadata labels.
- [Prometheus — File service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config): cấu trúc target files và `__meta_filepath`.
- [Prometheus — HTTP API / Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): `discoveredLabels`, `labels` và thông tin scrape.
- [Prometheus — Visualizing Target Relabeling Rules](https://prometheus.io/blog/2025/12/02/visualizing-target-relabeling-rules-in-the-prometheus-ui/): kiểm tra diễn biến relabeling trên giao diện ở các phiên bản hỗ trợ.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt tên, nhãn và kiểm soát cardinality.
