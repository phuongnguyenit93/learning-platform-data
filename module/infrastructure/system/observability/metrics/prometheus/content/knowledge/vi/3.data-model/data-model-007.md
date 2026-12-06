# Nhãn job và instance được hình thành trong quá trình thu thập

## 1. Vì sao Prometheus cần nhãn job và instance?

Prometheus lưu dữ liệu dưới dạng các chuỗi thời gian (time series). Một chuỗi được nhận diện bằng tên metric cùng toàn bộ tập nhãn của nó. Ví dụ:

```promql
http_requests_total{
  job="checkout-api",
  instance="10.20.1.15:8080",
  method="POST",
  status="200"
}
```

Tên metric cho biết đại lượng được đo; các nhãn mô tả chuỗi đó thuộc nhóm thu thập nào, endpoint nào và request có đặc điểm gì. Trong ví dụ trên:

- `job="checkout-api"` cho biết mẫu đến từ nhóm scrape có tên `checkout-api`.
- `instance="10.20.1.15:8080"` nhận diện endpoint cụ thể mà Prometheus scrape.
- `method` và `status` là nhãn do ứng dụng hoặc exporter xuất ra để phân loại request.

Hai nhãn `job` và `instance` thường được Prometheus gắn tự động. Chúng giúp trả lời hai câu hỏi vận hành quan trọng: **Prometheus thu thập dữ liệu từ loại mục tiêu nào?** và **dữ liệu đến từ endpoint cụ thể nào?**

Một job thường có nhiều instance. Chẳng hạn job `checkout-api` có thể scrape ba replica. Nhờ vậy, ta có thể xem trạng thái từng replica hoặc tổng hợp toàn bộ dịch vụ bằng PromQL.

Bài học này giải thích cách hai nhãn được hình thành từ cấu hình scrape, service discovery và relabeling; cách chúng kết hợp với nhãn do exporter cung cấp; và các lỗi thiết kế thường gặp khi thay đổi chúng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định nguồn tạo ra nhãn `job` và `instance`.
- Dự đoán giá trị mặc định của hai nhãn sau target relabeling.
- Dùng nhãn metadata từ service discovery để tạo nhãn target có ích.
- Giải thích xung đột nhãn giữa Prometheus và exporter qua `honor_labels`.
- Phân biệt target relabeling, metric relabeling và external labels.
- Thiết kế nhãn để truy vấn đúng đối tượng và kiểm soát cardinality.

## 2. Mô hình hình thành nhãn trong một lần scrape

Prometheus không lấy nguyên một bộ nhãn duy nhất từ một nguồn. Nhãn của mẫu được hình thành qua nhiều bước:

```mermaid
flowchart TD
    A["scrape_configs: job_name và chính sách scrape"] --> B["Service discovery hoặc static_configs"]
    B --> C["Target labels và nhãn nội bộ __*"]
    C --> D["relabel_configs: chọn target, đổi địa chỉ, tạo nhãn"]
    D --> E["Gán instance mặc định nếu chưa có"]
    E --> F["Active target: job, instance và nhãn target"]
    F --> G["HTTP scrape"]
    G --> H["Mẫu metric và nhãn do exporter xuất"]
    H --> I["Ghép nhãn target với nhãn exporter"]
    I --> J["Giải quyết xung đột theo honor_labels"]
    J --> K["metric_relabel_configs"]
    K --> L["TSDB lưu time series"]
```

Có thể hiểu quy trình theo thứ tự:

1. **Cấu hình job:** Prometheus đọc một entry trong `scrape_configs`. Giá trị `job_name` là nguồn mặc định của nhãn `job`.
2. **Tạo target ứng viên:** `static_configs` hoặc service discovery cung cấp địa chỉ và các nhãn ban đầu. Với discovery động, metadata thường có tiền tố `__meta_`.
3. **Target relabeling:** `relabel_configs` được áp dụng trước khi scrape. Bước này có thể loại target, thay đổi địa chỉ kết nối, đổi `job`, đặt `instance` hoặc sao chép metadata sang nhãn thông thường.
4. **Hoàn thiện nhãn target:** nếu chưa đặt `instance` qua relabeling, Prometheus lấy giá trị `__address__` cuối cùng làm `instance`. Target sau xử lý có bộ nhãn dùng để định danh lần scrape.
5. **Scrape endpoint:** Prometheus lấy các mẫu metric. Mỗi mẫu có thể đã chứa nhãn do ứng dụng hoặc exporter phát ra.
6. **Kết hợp nhãn:** nhãn target được thêm vào mẫu. Nếu nhãn từ exporter trùng tên với nhãn target, `honor_labels` quyết định cách xử lý xung đột.
7. **Metric relabeling:** `metric_relabel_configs` xử lý các mẫu sau scrape và trước khi ingest.
8. **Lưu trữ:** TSDB lưu mẫu cùng tên metric và bộ nhãn cuối cùng.

Cần phân biệt **nhãn target** với **nhãn metric**. Nhãn target mô tả nơi Prometheus thu thập dữ liệu; nhãn metric mô tả đối tượng hoặc chiều phân loại do ứng dụng/exporter cung cấp. Cả hai cùng xuất hiện trên chuỗi thời gian sau khi kết hợp, nhưng được tạo ra ở các giai đoạn khác nhau.

## 3. Nhãn job được hình thành từ job_name

Trong mỗi entry của `scrape_configs`, trường `job_name` xác định tên job:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-01.internal:8080
          - checkout-02.internal:8080
```

Prometheus tự gắn nhãn:

```text
job="checkout-api"
```

Vì vậy, hai target ở trên có cùng nhãn `job`. Nếu không có cấu hình nào thay đổi nhãn `instance`, chúng sẽ có nhãn instance riêng theo địa chỉ:

| Target | Nhãn job | Nhãn instance mặc định |
| --- | --- | --- |
| `checkout-01.internal:8080` | `checkout-api` | `checkout-01.internal:8080` |
| `checkout-02.internal:8080` | `checkout-api` | `checkout-02.internal:8080` |

`job` mô tả **nhóm chính sách scrape** được cấu hình trong Prometheus. Trong thực tế, người vận hành thường đặt tên job theo loại exporter hoặc workload, ví dụ:

- `node-exporter`: thu thập metrics hệ điều hành từ các node.
- `checkout-api`: thu thập metrics từ ứng dụng checkout.
- `prometheus`: thu thập metrics tự giám sát của chính Prometheus.
- `kubernetes-pods`: một job dùng để scrape các Pod được chọn qua Kubernetes discovery.

Tên job nên ổn định, ngắn gọn và có ý nghĩa vận hành. Không nên tạo job mới cho từng replica nếu chúng có cùng chính sách scrape; hãy để `instance` phân biệt từng endpoint.

### 3.1. Nhãn job không đồng nghĩa tên dịch vụ nghiệp vụ

Một service nghiệp vụ có thể được scrape qua nhiều job. Ví dụ, cùng hệ thống checkout có thể có:

- Job `checkout-api` thu thập metrics ứng dụng.
- Job `checkout-blackbox` kiểm tra khả năng truy cập từ bên ngoài.
- Job `checkout-proxy` thu thập metrics của reverse proxy.

Ba job có thể cùng phục vụ một dịch vụ logic, nhưng chúng đo các thành phần khác nhau. Nếu cần tổng hợp ở cấp dịch vụ, hãy dùng thêm nhãn ổn định như `service="checkout"` hoặc `app="checkout"` thay vì giả định mọi job đều có cùng tên.

### 3.2. Target relabeling có thể thay đổi job

`job` được khởi tạo theo `job_name`, nhưng target relabeling có thể sửa giá trị nhãn này. Ví dụ:

```yaml
scrape_configs:
  - job_name: discovered-endpoints
    static_configs:
      - targets:
          - api-a.internal:8080
        labels:
          service: checkout

    relabel_configs:
      - source_labels: [service]
        target_label: job
```

Trong ví dụ, nhãn `job` cuối cùng của target được thay thành `checkout`. Đây là khả năng kỹ thuật hữu ích trong một số cấu hình động, nhưng cần dùng có chủ đích. Khi thay đổi `job`, các truy vấn, dashboard và alert rule lọc theo tên job cũ có thể không còn khớp.

Thông thường nên giữ `job` phản ánh đúng nhóm scrape và dùng nhãn `service`, `app` hoặc `team` để mô tả phân loại nghiệp vụ. Cách này giúp phân biệt chính sách thu thập với danh tính dịch vụ.

## 4. Nhãn instance được hình thành từ địa chỉ target

`instance` nhận diện một target cụ thể. Nếu target relabeling không đặt nhãn `instance`, Prometheus mặc định lấy giá trị `__address__` **sau khi target relabeling hoàn tất**.

Ví dụ:

```yaml
scrape_configs:
  - job_name: node-exporter
    static_configs:
      - targets:
          - node-a.internal:9100
          - node-b.internal:9100
```

Nhãn mặc định:

```text
job="node-exporter", instance="node-a.internal:9100"
job="node-exporter", instance="node-b.internal:9100"
```

`__address__` là nhãn nội bộ chứa địa chỉ kết nối target. Nó thường có dạng `host:port` hoặc địa chỉ IP kèm cổng. Địa chỉ này được Prometheus sử dụng để tạo URL scrape cùng các thông tin nội bộ khác.

### 4.1. Instance mặc định chịu ảnh hưởng của relabeling địa chỉ

Giả sử target ban đầu là `10.42.1.20:9100`. Một quy tắc target relabeling thay đổi địa chỉ thành `node-a.internal:9100`:

```yaml
relabel_configs:
  - source_labels: [__address__]
    regex: "10\\.42\\.1\\.20:9100"
    replacement: "node-a.internal:9100"
    target_label: __address__
```

Sau khi relabeling, nếu chưa có quy tắc đặt `instance` riêng, giá trị mặc định sẽ là:

```text
instance="node-a.internal:9100"
```

Điểm cần nhớ: `instance` mặc định lấy địa chỉ **cuối cùng sau relabeling**, không nhất thiết là chuỗi địa chỉ ban đầu do service discovery trả về.

### 4.2. Đặt instance theo danh tính mong muốn

Có thể chủ động đặt `instance` bằng một trường metadata khác. Chẳng hạn, với Kubernetes, ta có thể dùng tên namespace và Pod để nhận diện replica:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels:
          - __meta_kubernetes_namespace
          - __meta_kubernetes_pod_name
        separator: /
        regex: "(.+)"
        target_label: instance
```

Trong ví dụ này, Prometheus tạo nhãn `instance` theo namespace và tên Pod, chẳng hạn:

```text
job="kubernetes-pods"
namespace="commerce"
pod="checkout-7d8f9b6c5d-abc12"
instance="commerce/checkout-7d8f9b6c5d-abc12"
```

Tên Pod có thể thay đổi khi triển khai lại. Do đó, instance này đại diện cho replica cụ thể trong vòng đời Pod; nó không phải định danh bền vững của dịch vụ checkout.

Nếu cần định danh target riêng biệt, phải đảm bảo cách tạo `instance` không làm nhiều target khác nhau nhận cùng một giá trị trong cùng job. Ví dụ, chỉ dùng tên Pod mà bỏ namespace có thể tạo va chạm nếu nhiều namespace có Pod trùng tên. Ghép namespace và Pod giúp giảm rủi ro đó.

### 4.3. Không nhầm instance với service hoặc host

Một endpoint là đơn vị scrape, vì vậy `instance` thường chứa địa chỉ endpoint. Nó không bắt buộc phải là:

- Tên service nghiệp vụ.
- Tên máy ảo hoặc máy vật lý.
- Tên Pod.
- Địa chỉ IP thuần không có cổng.

Nếu một máy chạy nhiều exporter hoặc nhiều ứng dụng trên các cổng khác nhau, địa chỉ kèm cổng giúp phân biệt chúng. Nếu Prometheus scrape qua proxy, địa chỉ target có thể là địa chỉ proxy; khi đó nên bổ sung nhãn mô tả backend hoặc workload để điều tra chính xác.

## 5. Các nguồn nhãn target trước khi scrape

Target có thể đến từ cấu hình tĩnh hoặc service discovery. Các nguồn này tạo ra nhãn ban đầu khác nhau.

### 5.1. Nhãn từ static_configs

Ta có thể khai báo nhãn chung cho một nhóm target:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-01.internal:8080
          - checkout-02.internal:8080
        labels:
          env: production
          service: checkout
          team: commerce
```

Kết quả có bộ nhãn target tương tự:

| Nhãn | Giá trị | Nguồn |
| --- | --- | --- |
| `job` | `checkout-api` | `job_name` |
| `instance` | `checkout-01.internal:8080` | Mặc định từ `__address__` |
| `env` | `production` | `static_configs.labels` |
| `service` | `checkout` | `static_configs.labels` |
| `team` | `commerce` | `static_configs.labels` |

Các nhãn chung được áp dụng cho mọi target trong nhóm cấu hình đó. Nếu cần giá trị khác nhau cho từng target, có thể chia thành các nhóm `static_configs` riêng hoặc sử dụng discovery/relabeling phù hợp.

### 5.2. Nhãn metadata từ service discovery

Với discovery động, Prometheus nhận thêm metadata tùy nguồn. Ví dụ Kubernetes Pod discovery cung cấp các nhãn nội bộ như:

- `__meta_kubernetes_namespace`: namespace của Pod.
- `__meta_kubernetes_pod_name`: tên Pod.
- `__meta_kubernetes_pod_ip`: địa chỉ IP của Pod.
- `__meta_kubernetes_pod_label_app`: giá trị label Kubernetes tên `app`.
- `__meta_kubernetes_pod_container_port_name`: tên cổng container.

Các nhãn `__meta_*` được dùng trong giai đoạn target relabeling. Muốn chúng xuất hiện trên chuỗi thời gian, cần sao chép sang nhãn thông thường:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod

  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

Sau bước này, dữ liệu có thể được truy vấn bằng `namespace`, `pod` và `app`. Các nhãn nội bộ không phải nhãn metric thông thường và được Prometheus loại khỏi bộ nhãn target sau khi hoàn tất target relabeling.

Không nên sao chép toàn bộ metadata Kubernetes thành nhãn. Chỉ chọn trường cần cho truy vấn và điều tra, vì mỗi nhãn có thể làm tăng số tổ hợp chuỗi thời gian.

## 6. Target labels kết hợp với labels do exporter cung cấp

Giả sử target của job `checkout-api` có nhãn:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
env="production"
service="checkout"
```

Ứng dụng xuất mẫu:

```text
http_requests_total{method="POST",status="200"} 15234
```

Sau khi kết hợp, chuỗi thời gian có thể mang bộ nhãn:

```promql
http_requests_total{
  job="checkout-api",
  instance="checkout-01.internal:8080",
  env="production",
  service="checkout",
  method="POST",
  status="200"
}
```

Trong ví dụ này:

- `job`, `instance`, `env` và `service` là nhãn target.
- `method` và `status` là nhãn do ứng dụng xuất ra.
- Tổ hợp metric name và toàn bộ nhãn xác định một time series.

Các nhãn target được áp dụng cho các mẫu lấy từ target đó. Điều này giúp người vận hành không cần yêu cầu mỗi exporter tự phát ra tên job hoặc địa chỉ endpoint. Prometheus đã biết nguồn thu thập từ cấu hình của nó.

### 6.1. Xung đột nhãn và honor_labels

Xung đột xảy ra khi exporter phát ra nhãn trùng tên với nhãn target. Ví dụ, target có:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
```

Nhưng exporter cũng phát ra:

```text
http_requests_total{
  job="application",
  instance="checkout-worker"
} 100
```

Prometheus điều khiển cách giải quyết bằng tùy chọn `honor_labels` trong scrape config.

**Mặc định `honor_labels: false`**

Nhãn target do Prometheus gắn được ưu tiên. Nếu mẫu exporter có nhãn cùng tên, Prometheus đổi tên nhãn xung đột từ exporter thành `exported_<tên_nhãn>` rồi gắn nhãn target ban đầu.

Ví dụ, mẫu sau xử lý có thể trở thành:

```promql
http_requests_total{
  job="checkout-api",
  instance="checkout-01.internal:8080",
  exported_job="application",
  exported_instance="checkout-worker"
}
```

Như vậy, ta vẫn biết mẫu đến từ target nào, đồng thời giữ lại thông tin nhãn do exporter cung cấp dưới tên `exported_job` và `exported_instance`.

**Khi `honor_labels: true`**

Nhãn từ dữ liệu scrape được ưu tiên khi có xung đột. Các nhãn target trùng tên sẽ không ghi đè lên nhãn exporter trong các mẫu được scrape. Cấu hình này có thể cần trong một số trường hợp đặc biệt, chẳng hạn federation, nhưng cần hiểu rõ hệ quả: nhãn `job` hoặc `instance` của metric exporter có thể khác nhãn dùng để định danh target scrape.

Ví dụ khai báo:

```yaml
scrape_configs:
  - job_name: federated-prometheus
    honor_labels: true
    metrics_path: /federate
    params:
      match[]:
        - '{job=~".+"}'
    static_configs:
      - targets:
          - prometheus-source.internal:9090
```

Với các exporter thông thường, nên giữ mặc định `honor_labels: false` để bộ nhãn target của Prometheus nhất quán. Chỉ bật `true` khi nguồn dữ liệu và cách truy vấn đã được thiết kế để xử lý nhãn do nguồn phát ra.

Lưu ý: `honor_labels` điều khiển xung đột trên các mẫu được scrape. Các metric scrape do Prometheus tự tạo như `up` vẫn phản ánh nhãn target mà Prometheus dùng để theo dõi lần scrape.

## 7. Phân biệt target relabeling và metric relabeling

Hai bước đều có tên relabeling và dùng cấu trúc quy tắc tương tự, nhưng đối tượng xử lý khác nhau.

| Tiêu chí | Target relabeling | Metric relabeling |
| --- | --- | --- |
| Cấu hình | `relabel_configs` | `metric_relabel_configs` |
| Thời điểm | Trước khi scrape | Sau khi scrape, trước khi ingest |
| Đối tượng | Target và nhãn discovery | Từng mẫu metric thu được |
| Có thể loại target? | Có | Không |
| Có thể thay đổi `__address__`? | Có | Không |
| Có thể đổi nhãn `job`/`instance` dùng cho target? | Có | Không thay đổi target đang scrape |
| Có thể bỏ một metric khỏi dữ liệu lưu? | Không trực tiếp | Có |

Ví dụ target relabeling để chỉ giữ target thuộc namespace `production`:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production
```

Ví dụ metric relabeling để bỏ metric có tên bắt đầu bằng `debug_`:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "debug_.*"
```

Metric relabeling xử lý mẫu sau khi target đã được scrape. Nó có thể tác động đến nhãn `job`, `instance` trên các mẫu exporter nếu cấu hình yêu cầu, nhưng không thay đổi danh tính target dùng để thực hiện HTTP scrape. Các series tự tạo như `up` và các scrape metrics không chịu tác động của metric relabeling giống các mẫu exporter.

Nếu mục tiêu là thay đổi địa chỉ hoặc nhãn nhận diện endpoint, hãy dùng target relabeling. Nếu mục tiêu là giảm số mẫu hoặc chuẩn hóa nhãn của mẫu được lưu, hãy cân nhắc metric relabeling.

## 8. External labels: nhãn khi Prometheus giao tiếp với hệ thống khác

`external_labels` là một cơ chế riêng. Chúng được thêm vào time series hoặc alert khi Prometheus giao tiếp với hệ thống bên ngoài, chẳng hạn remote storage, federation hoặc Alertmanager. Chúng giúp phân biệt dữ liệu đến từ cụm hoặc Prometheus nào.

Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-asia-1
    replica: prometheus-a
```

Có thể dùng `cluster` để phân biệt các cụm và `replica` để nhận diện bản Prometheus trong mô hình HA. Tuy nhiên, cần nhớ:

- `external_labels` không phải bước thay thế cho `relabel_configs`.
- Chúng không tự động trở thành nhãn của các chuỗi lưu trong TSDB cục bộ.
- Chúng có ý nghĩa khi dữ liệu/alert được gửi ra ngoài; hệ thống nhận có thể dùng chúng để phân biệt nguồn.
- Nếu cần truy vấn `cluster` trong PromQL cục bộ, hãy tạo nhãn target phù hợp hoặc đưa nhãn vào metric theo thiết kế.

Đừng nhầm `external_labels` với nhãn `cluster` được sao chép từ Kubernetes metadata vào target. Cùng tên nhãn nhưng thời điểm và phạm vi áp dụng khác nhau.

## 9. Kiểm tra nhãn đã hình thành như thế nào

Có thể kiểm tra từ giao diện Prometheus và PromQL.

### 9.1. Trang Status → Targets

Mở **Status → Targets** và chọn job cần kiểm tra. Tại đây có thể xem:

- Endpoint đang được scrape.
- Trạng thái scrape và lỗi gần nhất.
- Bộ nhãn target sau relabeling.
- Các target bị loại (dropped targets), tùy nguồn discovery và giao diện phiên bản.

Nếu `instance` không như dự kiến, hãy xem `__address__` ban đầu, các quy tắc target relabeling và địa chỉ cuối cùng. Nếu thiếu `namespace` hoặc `pod`, kiểm tra source label của discovery và quy tắc sao chép metadata.

### 9.2. Dùng PromQL để xem nhãn

Kiểm tra trạng thái target theo job:

```promql
up{job="checkout-api"}
```

Liệt kê số target theo job:

```promql
count by (job) (up)
```

Đếm target theo job và namespace:

```promql
count by (job, namespace) (up)
```

Xem request rate tổng hợp theo job:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

Xem request rate theo từng instance:

```promql
sum by (job, instance) (
  rate(http_requests_total[5m])
)
```

Nếu có nhãn `exported_job`, kiểm tra xung đột từ exporter:

```promql
count by (job, exported_job) (http_requests_total)
```

Các truy vấn trên giả định metric `http_requests_total` tồn tại và có nhãn tương ứng. Tên nhãn trong PromQL phải khớp với bộ nhãn thực tế sau quá trình scrape và relabeling.

### 9.3. Dùng API để kiểm tra target

Prometheus cung cấp API `/api/v1/targets` để lấy thông tin target. Có thể xem active targets và dropped targets qua tham số `state`:

```bash
curl -G http://localhost:9090/api/v1/targets \
  --data-urlencode 'state=active'
```

Khi tích hợp kiểm tra tự động, nên phân tích các trường địa chỉ scrape, nhãn discovery, nhãn sau relabeling, trạng thái scrape và lỗi. API trả về thông tin hữu ích để tìm ra quy tắc nào khiến target có nhãn khác dự kiến.

## 10. Thiết kế job và instance để tránh lỗi truy vấn

Một bộ nhãn tốt phải giúp người vận hành lọc, nhóm và xác định nguồn dữ liệu nhất quán.

### 10.1. Duy trì job ổn định

Dùng `job` để biểu diễn nhóm scrape có chính sách chung. Ví dụ, một job cho node exporter, một job cho ứng dụng và một job cho blackbox exporter. Tránh đưa tên replica hoặc ID triển khai vào tên job vì điều đó làm tăng số nhóm và khiến dashboard/alert khó tái sử dụng.

### 10.2. Đảm bảo instance phân biệt các target

Trong cùng job, các target cần có danh tính đủ khác biệt để phân biệt nguồn scrape. Nếu hai endpoint cùng được gán `instance="checkout"`, truy vấn theo instance không thể chỉ ra replica nào tạo ra dữ liệu; các mẫu cùng tên metric và bộ nhãn cũng có nguy cơ xung đột.

Nếu thay địa chỉ mặc định bằng tên logic, hãy đảm bảo tên đó duy nhất trong phạm vi job và bổ sung nhãn cần thiết như `namespace` hoặc `cluster` khi vận hành nhiều cụm.

### 10.3. Phân biệt nhãn target với nhãn nghiệp vụ

Nên giữ các chiều nhãn có mục đích rõ:

| Nhãn | Vai trò | Ví dụ |
| --- | --- | --- |
| `job` | Nhóm chính sách scrape | `checkout-api` |
| `instance` | Endpoint cụ thể | `checkout-01.internal:8080` |
| `cluster` | Cụm triển khai | `prod-asia-1` |
| `namespace` | Phạm vi Kubernetes | `commerce` |
| `service` hoặc `app` | Dịch vụ logic | `checkout` |
| `method` | Phương thức HTTP | `POST` |
| `status` | Mã trạng thái HTTP | `200` |

`job` và `instance` giúp tìm nguồn thu thập; `service`, `app`, `cluster` và `namespace` hỗ trợ tổng hợp ở cấp hạ tầng/nghiệp vụ; các nhãn như `method` và `status` phân loại hành vi metric.

Không nên dùng nhãn có giá trị gần như không giới hạn, ví dụ request ID, user ID, session ID, email, URL chứa mã định danh hoặc timestamp. Mỗi giá trị nhãn mới có thể tạo thêm chuỗi thời gian.

### 10.4. Hiểu tác động của thay đổi instance

Giả sử một target ban đầu có:

```text
job="checkout-api"
instance="10.20.1.15:8080"
```

Sau khi đổi cấu hình thành:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
```

Đối với Prometheus, hai bộ nhãn này là hai danh tính chuỗi khác nhau. Dữ liệu cũ không tự đổi nhãn theo cấu hình mới; chuỗi mới bắt đầu được ghi với danh tính mới. Điều này ảnh hưởng đến:

- Dashboard truy vấn chính xác `instance` cũ.
- Alert rule có matcher cố định theo instance cũ.
- So sánh lịch sử trước và sau khi thay đổi.
- Số lượng chuỗi trong giai đoạn chuyển tiếp và staleness.

Khi thay đổi quy ước nhãn trên hệ thống production, hãy rà soát các truy vấn, dashboard, recording rules và alert rules liên quan.

## 11. Một ví dụ hoàn chỉnh: từ target đến PromQL

Giả sử ứng dụng checkout chạy hai replica trong namespace `commerce`. Mỗi Pod có nhãn Kubernetes `app=checkout`, cổng container tên `metrics`. Ta chỉ scrape Pod có nhãn `observability_scrape=true`.

Cấu hình minh họa:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        regex: "true"

      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app

      - source_labels:
          - __meta_kubernetes_namespace
          - __meta_kubernetes_pod_name
        separator: /
        regex: "(.+)"
        target_label: instance
```

Giả sử discovery tìm được hai Pod:

| Pod | IP và cổng metrics | Namespace | App |
| --- | --- | --- | --- |
| `checkout-6c7d8f-a1b2c` | `10.42.1.10:9090` | `commerce` | `checkout` |
| `checkout-6c7d8f-d3e4f` | `10.42.1.11:9090` | `commerce` | `checkout` |

Sau relabeling, Prometheus có hai target:

```text
job="checkout-api"
instance="commerce/checkout-6c7d8f-a1b2c"
namespace="commerce"
pod="checkout-6c7d8f-a1b2c"
app="checkout"

job="checkout-api"
instance="commerce/checkout-6c7d8f-d3e4f"
namespace="commerce"
pod="checkout-6c7d8f-d3e4f"
app="checkout"
```

Giả sử ứng dụng xuất:

```text
http_requests_total{method="GET",status="200"} 1200
http_requests_total{method="POST",status="500"} 8
```

Sau khi ghép nhãn target, mỗi mẫu có thêm `job`, `instance`, `namespace`, `pod` và `app`. Ta có thể thực hiện các truy vấn khác nhau.

**Tổng request rate của dịch vụ checkout:**

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

**Request rate theo từng replica:**

```promql
sum by (namespace, app, instance) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

**Tỷ lệ request lỗi HTTP 5xx theo ứng dụng:**

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api", status=~"5.."}[5m])
)
/
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Truy vấn tỷ lệ lỗi giả định tổng request rate khác 0 và metric có nhãn `status`. Trong hệ thống production, cần xử lý trường hợp không có mẫu hoặc mẫu số bằng 0 theo yêu cầu dashboard/alert.

Ví dụ cho thấy `job` và `instance` được tạo ở lớp thu thập, còn `method` và `status` đến từ ứng dụng. Khi nhóm theo `namespace` và `app`, ta có thể tổng hợp các replica thành một dịch vụ; khi thêm `instance`, ta có thể điều tra từng replica.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không có dữ liệu khi lọc `job="checkout-api"` | `job_name` khác, target relabeling đã đổi `job`, hoặc target chưa active | Xem Targets và nhãn sau relabeling; đối chiếu matcher PromQL với giá trị thực tế |
| `instance` là IP thay vì hostname mong muốn | Chưa đặt instance tùy chỉnh; địa chỉ `__address__` cuối là IP | Kiểm tra target relabeling; sao chép metadata thích hợp sang `instance` nếu cần |
| Nhiều target có cùng `instance` | Quy tắc relabeling tạo danh tính trùng, ví dụ chỉ dùng Pod name ở nhiều namespace | Kết hợp namespace/cluster hoặc một trường duy nhất; xác minh bộ nhãn target cuối |
| Có nhãn `exported_job` hoặc `exported_instance` | Exporter phát nhãn trùng với nhãn target trong khi `honor_labels=false` | Kiểm tra exporter và giữ tên nhãn phù hợp; chỉ bật `honor_labels` nếu chủ động muốn ưu tiên nhãn nguồn |
| Không thấy nhãn `namespace` hoặc `pod` | Chưa sao chép metadata `__meta_*` sang nhãn thường hoặc source label không tồn tại | Xem discovered labels, role SD, regex và target relabeling |
| Dashboard cũ không có dữ liệu sau khi đổi instance | Nhãn mới tạo danh tính chuỗi khác với nhãn lịch sử | Cập nhật matcher; cân nhắc cách chuyển đổi và so sánh lịch sử |
| Cardinality tăng sau khi thêm nhãn | Nhãn có nhiều giá trị hoặc thay đổi thường xuyên | Loại bỏ chiều không cần thiết; ưu tiên nhãn workload ổn định và giới hạn giá trị |

### Quy trình chẩn đoán

1. Mở **Status → Targets**, xác nhận target có active và địa chỉ scrape có đúng không.
2. Kiểm tra nhãn target cuối cùng, đặc biệt `job`, `instance` và các nhãn được sao chép từ metadata.
3. Kiểm tra `honor_labels` nếu thấy `exported_job` hoặc `exported_instance`.
4. Truy vấn `up` theo job và instance để xác định target có scrape thành công.
5. Truy vấn metric exporter mà không thêm matcher quá chặt, sau đó xem các nhãn thực tế.
6. Nếu dữ liệu biến mất sau thay đổi cấu hình, kiểm tra metric relabeling và sự thay đổi của label set.

## 13. Bài tập thực hành

Một Prometheus scrape ba replica của ứng dụng `inventory` trong Kubernetes. Tất cả replica thuộc namespace `warehouse` và có nhãn `app=inventory`. Job được đặt tên `inventory-api`. Hai replica hoạt động trên các Pod IP khác nhau; sau rollout, Pod thứ ba bị thay thế bằng một Pod mới.

1. Nếu không có target relabeling đặt `instance`, giá trị mặc định của nhãn này được lấy từ đâu?
2. Nếu chỉ sao chép `__meta_kubernetes_pod_name` vào `instance`, rủi ro nào xuất hiện khi nhiều namespace có Pod trùng tên?
3. Hãy đề xuất bộ nhãn target để có thể tổng hợp theo ứng dụng nhưng vẫn điều tra được từng replica.
4. Exporter phát ra nhãn `job="inventory-worker"` trong khi target có `job="inventory-api"`. Với `honor_labels=false`, hai nhãn được xử lý ra sao?
5. Nếu thay đổi quy tắc tạo `instance` từ IP:port sang namespace/Pod, tại sao dashboard dùng instance cũ có thể không còn hiển thị dữ liệu mới?

**Gợi ý trả lời:**

1. Prometheus lấy `__address__` sau khi target relabeling hoàn tất.
2. Hai target ở namespace khác nhau có thể nhận cùng instance và khó phân biệt hoặc gây xung đột chuỗi.
3. Dùng `job=inventory-api`, `instance=namespace/pod`, cùng `namespace` và `app`; giữ `pod` nếu cần drill-down.
4. Target label `job` được giữ, nhãn từ exporter được đổi thành `exported_job`.
5. Label set mới là danh tính chuỗi khác; dữ liệu lịch sử vẫn mang nhãn instance cũ và matcher cũ không khớp chuỗi mới.

## 14. Những điểm cần ghi nhớ

- `job` mặc định được hình thành từ `job_name` trong `scrape_configs`; target relabeling có thể thay đổi giá trị này.
- `instance` mặc định được lấy từ `__address__` sau target relabeling nếu chưa được đặt riêng.
- Nhãn target được kết hợp với nhãn do exporter phát ra để tạo label set của từng mẫu.
- `honor_labels` mặc định là `false`, ưu tiên nhãn target và đổi tên nhãn exporter bị xung đột thành `exported_<label>`.
- Target relabeling thay đổi target và nhãn trước scrape; metric relabeling xử lý các mẫu sau scrape; external labels phục vụ giao tiếp với hệ thống ngoài.
- Mỗi thay đổi nhãn có thể tạo danh tính chuỗi mới. Hãy giữ `job` ổn định, `instance` phân biệt target và các nhãn nghiệp vụ có cardinality phù hợp.

### Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) (các mục `scrape_config`, `relabel_config`, `honor_labels`, `external_labels`).
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
