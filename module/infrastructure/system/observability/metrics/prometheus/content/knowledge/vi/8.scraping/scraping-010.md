# Thu thập từng instance và rủi ro khi đặt cân bằng tải trước endpoint metric

## 1. Mục tiêu của bài học

Trong hệ thống vận hành **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus lấy mẫu số liệu dạng chuỗi thời gian từ nhiều ứng dụng và exporter thông qua cơ chế *scrape*. Mỗi lần lấy mẫu được gắn với một **target** cụ thể. Cách xác định target có ảnh hưởng trực tiếp đến ý nghĩa của metric, tính chính xác của PromQL, recording/alerting rules, biểu đồ Grafana và độ tin cậy của dữ liệu trong TSDB.

Một lỗi thiết kế thường gặp là để Prometheus scrape địa chỉ của **load balancer** hoặc một **Kubernetes Service ClusterIP** thay vì từng instance ứng dụng. Endpoint `/metrics` phía sau địa chỉ đó vẫn trả HTTP 200, dashboard vẫn có dữ liệu, nhưng các lần scrape có thể đến từ những tiến trình khác nhau. Kết quả là các mẫu không còn biểu diễn nhất quán một chuỗi thời gian, lỗi của một replica có thể bị che khuất và việc tính tốc độ counter trở nên sai lệch.

Sau bài này, người học có thể:

1. Giải thích vì sao metric theo tiến trình cần được scrape ở **đúng từng instance/replica**.
2. Nhận diện rủi ro của round-robin, sticky session và health-check load balancer đối với endpoint `/metrics`.
3. Cấu hình target trực tiếp bằng `static_configs` hoặc khám phá Pod trong Kubernetes.
4. Viết PromQL để kiểm tra độ phủ scrape, xác định target mất kết nối và điều tra bất thường của counter.
5. Phân biệt trường hợp một collector thực sự xuất metric tổng hợp với việc load balancer chỉ chuyển request đến một backend bất kỳ.

## 2. Prometheus cần một target có danh tính ổn định

Prometheus lưu dữ liệu theo chuỗi thời gian (*time series*). Một chuỗi được xác định bằng **tên metric và toàn bộ tập nhãn**. Một mẫu trên chuỗi có timestamp và giá trị. Với metric sau:

```text
http_requests_total{
  job="checkout",
  instance="10.10.0.21:8080",
  method="POST",
  route="/orders",
  code="200"
} 15230
```

`job` thể hiện nhóm target được cấu hình; `instance` mặc định thường lấy từ địa chỉ target sau target relabeling nếu không được gán riêng. Nhãn `method`, `route` và `code` là các chiều do instrumentation cung cấp. Khi cùng một instance được scrape nhiều lần, mẫu mới nối tiếp mẫu cũ trên cùng series.

Điều này có ý nghĩa đặc biệt với **counter**, chẳng hạn `http_requests_total` hoặc `process_cpu_seconds_total`: giá trị của cùng một tiến trình thường tăng theo thời gian và có thể về 0 khi tiến trình khởi động lại. Hàm `rate()` nhận diện thay đổi của một counter **trong cùng series** để ước lượng tốc độ và xử lý reset được quan sát. Nếu series bị ghép từ nhiều tiến trình độc lập, phép tính không còn phản ánh một counter liên tục.

Quy tắc thiết kế:

> **Một target scrape nên biểu diễn một nguồn metric có danh tính và ngữ nghĩa ổn định qua các lần lấy mẫu.** Với metric của từng tiến trình, đó thường là một Pod, container, máy chủ hoặc instance exporter cụ thể.

Không phải mọi metric đều mang tính per-instance: một hệ thống thu thập tổng hợp có thể xuất số liệu toàn cụm. Tuy nhiên, tổng hợp phải được **thực hiện có chủ đích bởi thành phần cung cấp metric**, với ngữ nghĩa thống nhất, chứ không tự phát sinh khi gửi các yêu cầu đến nhiều backend bằng load balancer.

## 3. Hai kiến trúc nhìn giống nhau nhưng cho kết quả rất khác

### 3.1. Cách sai thường gặp: chỉ scrape địa chỉ cân bằng tải

```mermaid
flowchart LR
    P[Prometheus] -->|GET /metrics mỗi 15s| LB[Load balancer<br/>checkout.example:8080]
    LB -->|lần 1| A[Replica A<br/>counter A]
    LB -->|lần 2| B[Replica B<br/>counter B]
    LB -->|lần 3| C[Replica C<br/>counter C]
```

Nếu Prometheus cấu hình đúng **một** target `checkout.example:8080`, Prometheus chỉ biết nó đang scrape target đó. Khi load balancer chuyển các request HTTP liên tiếp tới A, B rồi C, các mẫu từ nhiều tiến trình có thể mang cùng nhãn `job` và `instance` của target load balancer.

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ['checkout.example:8080']
```

Đây là cấu hình có thể scrape thành công ở mức HTTP nhưng **không phù hợp cho metric riêng của từng replica**. Prometheus không tự biết backend nào đã trả response, trừ khi backend công bố thêm thông tin và thiết kế nhãn xử lý nó một cách có chủ đích.

### 3.2. Cách đúng: scrape từng replica trực tiếp

```mermaid
flowchart LR
    P[Prometheus]
    P -->|GET /metrics| A[Replica A<br/>10.10.0.21:8080]
    P -->|GET /metrics| B[Replica B<br/>10.10.0.22:8080]
    P -->|GET /metrics| C[Replica C<br/>10.10.0.23:8080]
    A --> SA[Series instance=A]
    B --> SB[Series instance=B]
    C --> SC[Series instance=C]
```

Trong mô hình này, Prometheus đăng ký **ba target**, mỗi target có danh tính riêng. Lỗi của một replica được quan sát riêng; các counter có tiến trình dữ liệu liên tục và có thể được tổng hợp an toàn sau khi tính tốc độ trên từng series.

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - '10.10.0.21:8080'
          - '10.10.0.22:8080'
          - '10.10.0.23:8080'
        labels:
          environment: staging
          service: checkout
```

Với cấu hình trên, series `up{job="checkout"}` có thể xuất hiện ba lần, mỗi lần mang một `instance` khác nhau. Một target lỗi sẽ có `up=0` trong khi các target còn lại vẫn có thể là `up=1`.

## 4. Hậu quả định lượng: counter bị trộn làm sai `rate()`

Giả sử hai replica A và B đều công bố cùng metric `http_requests_total{route="/orders"}` nhưng chúng là **hai counter độc lập**. Load balancer luân phiên trả response cho Prometheus, trong khi target và tập nhãn sau scrape không thay đổi:

| Thời điểm | Backend thực sự trả lời | Counter của backend | Series mà Prometheus nhìn thấy |
| --- | --- | ---: | --- |
| 12:00:00 | A | 10.000 | `http_requests_total{instance="checkout.example:8080"}=10000` |
| 12:00:15 | B | 1.200 | `http_requests_total{instance="checkout.example:8080"}=1200` |
| 12:00:30 | A | 10.080 | `http_requests_total{instance="checkout.example:8080"}=10080` |
| 12:00:45 | B | 1.250 | `http_requests_total{instance="checkout.example:8080"}=1250` |

Prometheus thấy **một series** thay đổi từ 10.000 xuống 1.200, lên 10.080, rồi xuống 1.250. Với counter, những cú giảm lớn có thể bị `rate()`/`increase()` diễn giải như reset. Kết quả là tốc độ request không phản ánh A hoặc B và có thể tăng đột biến giả.

Lưu ý: `rate()` không biết nguyên nhân giảm là tiến trình restart hay bộ cân bằng tải chuyển backend. Ngay cả khi backend B tình cờ có counter lớn hơn A nên chuỗi không giảm, phép đo vẫn sai vì nó ghép các thời điểm của hai nguồn độc lập.

Truy vấn thường dùng khi **đã** scrape riêng từng instance:

```promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Ở mô hình đúng, `rate()` được áp dụng **trước** `sum`, vì mỗi counter được xử lý theo series của chính nó. Nếu nguồn đã trộn từ load balancer, thay đổi thứ tự phép tổng hợp không thể khôi phục các mẫu từng replica đã bị mất hoặc gắn sai.

### 4.1. Gauge và histogram cũng bị ảnh hưởng

| Loại metric | Triệu chứng khi scrape qua load balancer | Vì sao kết luận có thể sai |
| --- | --- | --- |
| Counter: `http_requests_total` | Giá trị bất ngờ giảm/tăng, `rate()` biến động vô lý | Các counter độc lập bị ghép trong một series |
| Gauge: `process_resident_memory_bytes` | Đồ thị bộ nhớ nhảy giữa 90 MiB và 800 MiB | Mỗi lần đo là bộ nhớ của một replica khác; không phải xu hướng bộ nhớ của một tiến trình |
| Classic histogram: `http_request_duration_seconds_bucket` | Bucket lên xuống không phù hợp với tính chất bộ đếm | Bucket của nhiều tiến trình bị ghép; phân vị từ `histogram_quantile()` sai lệch |
| `process_start_time_seconds` | Thời điểm khởi động nhảy qua lại | Có thể trông như ứng dụng restart liên tục dù chỉ đổi backend |
| `up` | Luôn là `1` khi load balancer còn định tuyến đến ít nhất một backend khỏe | Không phản ánh đầy đủ tình trạng của các replica đang tồn tại |

Classic histogram dùng các bucket cộng dồn theo thời gian; mỗi bucket thực chất có tính chất counter. Vì thế **histogram cũng cần series ổn định theo instance** trước khi tính tốc độ trên bucket và tổng hợp:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

Đây là ví dụ cho **classic histogram**. Với native histogram, cách biểu diễn và truy vấn khác, nhưng yêu cầu nhất quán nguồn dữ liệu vẫn giữ nguyên.

## 5. Load balancer che giấu lỗi riêng của replica

Hãy xét một Deployment có ba replica:

```text
checkout-a: /metrics OK
checkout-b: /metrics lỗi 500
checkout-c: /metrics OK
```

Một load balancer có health check có thể loại `checkout-b` khỏi nhóm backend khỏe. Từ góc nhìn của Prometheus nếu chỉ scrape địa chỉ load balancer:

```promql
up{job="checkout"}
```

Kết quả có thể chỉ là:

```text
up{job="checkout",instance="checkout.example:8080"} 1
```

Metric `up` có nghĩa **lần scrape gần nhất của target thành công**, không phải mọi replica phía sau load balancer đều khỏe mạnh. Một backend bị loại khỏi health check thậm chí có thể không bao giờ nhận request scrape và lỗi đó không xuất hiện trên `up` của target chung.

Nếu scrape riêng từng replica, kết quả có thể là:

```text
up{job="checkout",instance="10.10.0.21:8080"} 1
up{job="checkout",instance="10.10.0.22:8080"} 0
up{job="checkout",instance="10.10.0.23:8080"} 1
```

Khi ấy ta biết cụ thể backend nào đang không thể scrape. Tuy nhiên `up=1` **không bảo đảm API nghiệp vụ của replica không lỗi**; có thể `/metrics` hoạt động trong khi `/orders` trả 500. Vẫn cần metric nghiệp vụ, ví dụ tỷ lệ lỗi hoặc latency.

### 5.1. Đừng nhầm `up=0` với target biến mất

Nếu replica vẫn nằm trong tập target được Prometheus quản lý nhưng scrape lỗi, `up` thường có giá trị `0`. Nếu replica biến mất khỏi service discovery (ví dụ Pod bị xóa), series `up` có thể **không còn xuất hiện trong instant query** sau khi Prometheus xử lý staleness. Vì vậy kiểm tra độ phủ phải kết hợp trạng thái `up` với **số target được phát hiện** và **số replica mong muốn** từ hệ thống điều phối.

Một bộ cân bằng tải chung che khuất cả hai tình huống: Prometheus nhìn thấy một target logic dù phía sau có hai hay hai trăm replica.

## 6. Sticky session, backend tự gắn nhãn và round-robin có giải quyết được không?

**Sticky session / session affinity** có thể khiến request từ Prometheus thường xuyên tới cùng một backend. Điều đó giảm khả năng chuyển nguồn giữa các lần scrape trong một khoảng, nhưng không đảm bảo mỗi replica được quan sát. Khi backend được thay, session hết hạn hoặc load balancer đổi bảng định tuyến, series lại có thể nhận dữ liệu từ tiến trình khác. Mặt khác, dù sticky hoạt động hoàn hảo, các backend không được chọn vẫn bị bỏ sót.

**Backend phát nhãn riêng `pod` hoặc `backend_id`** có thể giúp phân biệt series metric từ những backend khác nhau nếu các nhãn đó được giữ lại. Nhưng Prometheus vẫn chỉ lấy **một** backend mỗi chu kỳ, khiến các series xuất hiện thưa và không đều. Nhãn `instance` của target vẫn có thể là địa chỉ load balancer; metric `up` cũng chỉ mô tả target chung. Bổ sung nhãn không bảo đảm tất cả replica đều được thu thập.

**Gọi nhiều lần qua load balancer** cũng không bảo đảm bao phủ mọi backend, vì chính sách chọn backend, tình trạng phiên kết nối, locality và health check có thể làm một số backend được chọn lặp lại. Prometheus không được thiết kế để “lắc đều” một load balancer cho đến khi đã gặp mọi replica.

**Fan-out một request tới nhiều backend rồi ghép response** cũng không tự hợp lệ: nếu không xử lý định danh series, duplicate samples và ngữ nghĩa của counter/histogram một cách rõ ràng, phản hồi có thể chứa những mẫu xung đột hoặc số liệu bị đếm trùng.

## 7. Cấu hình scrape trực tiếp theo instance

### 7.1. Hạ tầng tĩnh hoặc ít thay đổi

Với các máy chủ hoặc instance có địa chỉ tương đối cố định, có thể dùng `static_configs` như ở phần 3.2. Nếu cần gắn nhãn khu vực, sử dụng các nhóm target có nhãn khác nhau:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ['checkout-az1-1.internal:8080', 'checkout-az1-2.internal:8080']
        labels:
          service: checkout
          zone: az1
      - targets: ['checkout-az2-1.internal:8080']
        labels:
          service: checkout
          zone: az2
```

Các hostname là ví dụ. Mỗi target phải ánh xạ đến **một instance nhất quán**, không phải tên DNS có nhiều bản ghi được luân phiên qua nhiều tiến trình theo cách làm thay đổi nguồn sau từng scrape.

Khi số instance thay đổi liên tục, không nên chỉnh danh sách thủ công. Cơ chế service discovery có thể cập nhật target tự động và giúp giảm khoảng trống quan sát khi scale.

### 7.2. Kubernetes: Pod/endpoint discovery, tránh scrape Service ClusterIP

Một Kubernetes Service kiểu ClusterIP thường phân phối request giữa những Pod phía sau. Nếu `targets` chỉ chứa `checkout.default.svc.cluster.local:8080`, Prometheus có thể nhìn thấy đúng **một địa chỉ Service** và nhận metric của Pod khác nhau sau mỗi lần scrape. Điều này phù hợp cho traffic nghiệp vụ, nhưng có rủi ro cho metric của từng Pod.

Một phương án với Prometheus tự cấu hình là khám phá **Pod** và chọn cổng metric được đặt tên `metrics`. Ví dụ Pod được gắn nhãn/annotation và khai báo cổng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-example
  namespace: shop
  annotations:
    prometheus.io/scrape: "true"
spec:
  containers:
    - name: checkout
      image: example.invalid/checkout:demo
      ports:
        - name: metrics
          containerPort: 9090
```

Manifest trên chỉ **minh họa metadata và cổng**, không phải cấu hình triển khai production. Image `example.invalid` là placeholder, không dùng để chạy ứng dụng. Trong hệ thống thực tế, Pod thường được tạo bởi Deployment hoặc controller tương đương.

Job Prometheus có thể dùng:

```yaml
scrape_configs:
  - job_name: checkout-pods
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]
    relabel_configs:
      # Chỉ giữ Pod chủ động cho phép scrape qua annotation.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      # Chỉ giữ container port tên metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      # Gắn nhãn bối cảnh để truy vấn theo Pod/namespace.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Ở chế độ `role: pod`, Prometheus khám phá target theo địa chỉ Pod và port phù hợp. Sau relabeling, các target riêng có thể là `10.244.1.10:9090`, `10.244.1.11:9090` và `10.244.2.15:9090`. `instance` mặc định thường gắn với từng địa chỉ Pod:port, còn `pod` và `namespace` giúp quan sát theo tên Pod.

**Các điều kiện vận hành:**

- Prometheus phải có quyền đọc thông tin discovery liên quan qua Kubernetes API (RBAC) và có tuyến mạng đến địa chỉ Pod/cổng metric.
- NetworkPolicy, cấu hình TLS hoặc xác thực của endpoint phải cho phép thành phần scrape tương ứng.
- Tên cổng `metrics` và annotation phải nhất quán giữa các workload; rule `keep` sai có thể làm target biến mất trước khi có lần scrape nào.
- Pod được tạo/xóa khi rollout nên tập target có thể thay đổi. Việc thiếu một Pod trong instant query `up` có thể do discovery/relabeling, không chỉ vì scrape thất bại.
- Không gắn nhãn có cardinality vô hạn như request ID, user ID hoặc trace ID vào metric. Nhãn Pod hữu ích khi điều tra nhưng cần theo dõi số series khi triển khai quy mô lớn.

Nếu hệ thống sử dụng **Prometheus Operator**, có thể dùng `PodMonitor` hoặc `ServiceMonitor` để mô tả cách chọn Pod/endpoint mà operator sinh ra cấu hình scrape. Đây là **CRD của operator**, không phải trường native có thể đặt trực tiếp vào `scrape_configs` của Prometheus. Với `ServiceMonitor` đúng cách, controller có thể khám phá **các endpoint phía sau Service**, thay vì scrape một ClusterIP load-balanced; cần xác minh target thực tế trong giao diện Prometheus.

### 7.3. Các nền tảng thay đổi IP ngoài Kubernetes

Nguyên tắc tương tự áp dụng với EC2/VM auto scaling, container orchestrator khác hoặc các service mesh: dùng discovery lấy **địa chỉ từng node/instance/endpoint** (hoặc exporter riêng cho từng nguồn). Nếu DNS/service registry chỉ trả về một VIP phía trước load balancer, nó không tự cung cấp danh tính của từng backend.

Prometheus hỗ trợ nhiều cơ chế SD và `file_sd_configs` cho danh sách target động. Dù dùng phương án nào, hãy kiểm tra danh sách target đã được tạo **sau target relabeling**; một cấu hình nhìn có vẻ khám phá nhiều endpoint vẫn có thể vô tình gộp chúng về một địa chỉ hoặc một bộ nhãn giống nhau.

## 8. Nhãn đúng giúp phân tích đúng

Khi mỗi replica có target riêng, thiết kế nhãn nên tách mục tiêu **định danh nguồn** và **tổng hợp theo nghiệp vụ**:

| Nhãn | Mục đích | Lưu ý |
| --- | --- | --- |
| `job` | Nhóm công việc scrape | Thường giống nhau cho nhiều target cùng loại |
| `instance` | Danh tính endpoint scrape | Mặc định là địa chỉ target; phải đủ phân biệt giữa các nguồn metric độc lập |
| `service` | Tên dịch vụ nghiệp vụ | Dùng cho tổng hợp dashboard và alert |
| `namespace`, `pod` | Bối cảnh workload Kubernetes | Hữu ích cho điều tra sự cố Pod; Pod có vòng đời ngắn |
| `zone`, `cluster` | Phân vùng hạ tầng | Hữu ích khi đối chiếu lỗi theo zone/cụm |
| `route`, `method`, `code` | Chiều của metric HTTP do ứng dụng công bố | Dùng route template (`/orders/{id}`), tránh URL có ID thực |

**Tránh loại bỏ nhãn định danh instance quá sớm.** Nếu nhiều target công bố cùng tên metric và có cùng toàn bộ nhãn sau relabeling, Prometheus có thể không phân biệt được nguồn, dẫn tới xung đột mẫu hoặc phân tích sai. Việc `sum without(instance, pod)(...)` trong **truy vấn PromQL** là khác với việc xóa `instance` trước khi dữ liệu được lưu: phép tổng hợp truy vấn thực hiện trên dữ liệu có nguồn gốc đã được tách đúng.

Ví dụ tỷ lệ HTTP 5xx tổng hợp từ mọi replica, giả sử exporter công bố counter `http_requests_total` với nhãn `code`:

```promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Mẫu số cần có traffic trong cửa sổ; khi mẫu số bằng 0 hoặc thiếu dữ liệu, cần xử lý trạng thái không xác định rõ ràng trong dashboard/rules. Không xem `no data` là `0% lỗi` nếu chưa có định nghĩa nghiệp vụ.

## 9. Làm sao kiểm tra thực tế đã scrape đúng từng replica?

### 9.1. Xem Targets và Service Discovery

Trong giao diện Prometheus:

1. Mở **Status → Targets** để xem **số target**, `endpoint`, `labels`, trạng thái `UP/DOWN`, thời lượng và lỗi scrape.
2. Mở **Status → Service Discovery** nếu sử dụng cơ chế discovery, để so sánh target trước/sau relabeling.
3. Đối chiếu số target đang được quản lý với số replica mong đợi từ Deployment, autoscaling group hoặc công cụ quản lý hạ tầng.

Nếu có năm Pod chạy nhưng Prometheus chỉ hiển thị **một target** trỏ tới `checkout.default.svc:9090`, đó là dấu hiệu cần xem lại kiến trúc. Ngược lại, năm target không tự bảo đảm đủ đúng năm Pod: có thể có target trùng, target cũ hoặc target trỏ nhầm port.

### 9.2. PromQL kiểm tra tình trạng và độ phủ

**Liệt kê kết quả scrape theo target:**

```promql
up{job="checkout-pods"}
```

**Đếm target mà Prometheus hiện đang thấy:**

```promql
count(up{job="checkout-pods"})
```

**Đếm target đang scrape thành công:**

```promql
sum(up{job="checkout-pods"})
```

Vì `up` thường chỉ có giá trị `0` hoặc `1`, tổng các giá trị `up` là số target có lần scrape gần nhất thành công; `count()` là số series `up` hiện có trong kết quả tức thời. Nếu danh sách target thay đổi hoặc một target biến mất, số đếm có thể giảm mà không hiển thị thêm một `up=0`.

**Xem riêng replica thất bại:**

```promql
up{job="checkout-pods"} == 0
```

**Tình trạng theo Pod, nếu đã gắn nhãn `pod`:**

```promql
max by (namespace, pod) (up{job="checkout-pods"})
```

Nếu một Pod có nhiều target/port được scrape, `max` cho biết có ít nhất một target của Pod đang thành công, **không có nghĩa tất cả endpoint trong Pod đều khỏe**. Khi cần kiểm tra từng endpoint, giữ cả nhãn `instance` hoặc nhãn container/port phù hợp.

**Kiểm tra tỷ lệ lần scrape thất bại trong 10 phút ở từng target:**

```promql
avg_over_time(up{job="checkout-pods"}[10m])
```

Với series `up` tồn tại xuyên suốt cửa sổ, kết quả gần `1` nghĩa là gần như mọi lần scrape thành công; gần `0` là phần lớn thất bại. Đây là trung bình **các mẫu ghi nhận được**, không đo số replica bị mất khỏi discovery. Nếu mất target, không thể kết luận chỉ từ chỉ số này rằng hệ thống vẫn đủ replica.

**Tìm reset bất thường của counter theo instance:**

```promql
sum by (instance) (
  resets(http_requests_total{job="checkout-pods"}[30m])
)
```

`resets()` phản ánh số lần giảm được nhận diện theo quy tắc counter; restart hợp lệ cũng gây reset. Kết quả cao bất thường, nhất là khi target scrape qua load balancer, là đầu mối điều tra **chứ không phải bằng chứng duy nhất** của việc tráo backend.

### 9.3. Đối chiếu với nguồn trạng thái replica mong muốn

Prometheus không thể tự suy ra số Pod phải có chỉ từ một series `up` của load balancer. Khi giám sát Kubernetes, có thể thu thập trạng thái từ `kube-state-metrics` nếu đã triển khai và truy vấn các metric tương ứng, hoặc đối chiếu trực tiếp với trạng thái Deployment từ Kubernetes API. Ví dụ `kube_deployment_spec_replicas` và `kube_deployment_status_replicas_available` đo những khía cạnh khác nhau của số replica; chúng không thay thế kiểm tra target scrape thực sự.

Một alert giám sát độ phủ cần xác định rõ đối tượng: **target đang đăng ký nhưng DOWN**, **target bị mất khỏi discovery**, hay **replica không đạt trạng thái sẵn sàng**. Đây là ba tình huống khác nhau và có thể cần ba nguồn dữ liệu để cảnh báo chính xác.

## 10. Quy trình chuyển từ scrape load balancer sang per-instance

Giả sử đang có cấu hình:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.example:8080']
```

Để chuyển sang giám sát từng replica một cách có thể kiểm chứng:

1. **Xác định loại metric:** nếu exporter tạo metric theo tiến trình (request counter, CPU, GC, memory, histogram HTTP), mỗi replica phải có endpoint riêng. Ghi nhận URL, sơ đồ mạng và số replica hiện tại.
2. **Tìm nguồn discovery thực tế:** dùng danh sách endpoint/Pod/node trong hệ thống điều phối. Xác minh mỗi địa chỉ tương ứng một tiến trình hoặc exporter cụ thể; không nhầm IP của Service/VIP với IP của Pod.
3. **Thiết kế nhãn:** giữ `job`/`service` ổn định, để `instance` phân biệt target; bổ sung `namespace`, `pod`, `cluster`, `zone` theo nhu cầu. Không biến URL có ID người dùng thành label.
4. **Chuyển job sang danh sách target riêng:** dùng `static_configs`, `kubernetes_sd_configs`, `file_sd_configs` hoặc operator tương ứng. Trong quá trình chuyển, tránh để hai job cùng thu thập một nguồn nhưng bị cộng trùng trên dashboard/rule mà không có phân tách rõ ràng.
5. **Kiểm tra cấu hình:** chạy `promtool check config prometheus.yml`. Reload theo phương án deployment đã hỗ trợ, kiểm tra trạng thái reload và danh sách target sau relabeling.
6. **Kiểm tra metric và alert:** xem số target `up`, so sánh số replica kỳ vọng; kiểm tra các truy vấn `rate`, `histogram_quantile` và recording rules có đang nhóm theo nhãn phù hợp.
7. **Theo dõi tài nguyên:** chuyển từ một target sang nhiều target làm tăng tổng số mẫu/s, số series, CPU và dung lượng TSDB. Điều chỉnh interval, nhãn và retention theo nhu cầu thực tế.

### 10.1. Lưu ý khi chuyển đổi dashboard/recording rules

Nếu trước đây biểu đồ đọc:

```promql
rate(http_requests_total{job="checkout"}[5m])
```

Khi chuyển sang per-instance, kết quả có thể là **nhiều series**. Một biểu đồ tổng lưu lượng dịch vụ nên dùng:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Để tìm replica bất thường, giữ nhãn `instance`:

```promql
sum by (instance) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
```

Đặt `rate()` **trước** khi cộng các counter từ nhiều tiến trình. Khi thay đổi nhãn `job` hoặc `service`, cần cập nhật bộ lọc tương ứng để tránh biểu đồ trống hoặc vô tình đếm cả job cũ và job mới.

## 11. Khi nào vẫn có thể dùng một endpoint chung?

Không phải mọi endpoint chung đều sai. Cần phân biệt **chọn ngẫu nhiên backend** với **một nguồn số liệu tổng hợp có định nghĩa rõ**.

| Trường hợp | Đánh giá | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Load balancer phân phối `/metrics` tới một replica bất kỳ | **Không phù hợp** cho metric per-instance | Dữ liệu trộn/mất replica; chuyển sang scrape từng backend |
| Một exporter/collector **thực sự tổng hợp** số liệu toàn cụm và công bố tập series ổn định | Có thể phù hợp | Có quy tắc tổng hợp đúng, tránh đếm trùng, nhãn/timestamp nhất quán, khả năng phục hồi rõ ràng |
| Nhiều replica của collector trả **cùng một tập dữ liệu logic** từ nguồn dùng chung | Chỉ cân nhắc khi hành vi được bảo đảm | Tính nhất quán giữa replica, dữ liệu không đổi nghĩa khi failover, tránh trùng lặp/nhảy counter |
| Load balancer đứng trước **Prometheus HTTP API/Grafana data source** để người dùng truy vấn | Là bài toán khác với scrape target | Xử lý HA, tính nhất quán truy vấn, deduplication theo kiến trúc |
| Load balancer trước endpoint nhận **remote write** | Là đường ghi khác, không tự làm đúng việc scrape | Routing/sharding, retry, deduplication và ngữ nghĩa ingestion phía nhận |

Ví dụ một exporter đo tổng số đơn hàng từ **một cơ sở dữ liệu dùng chung** có thể công bố giá trị toàn hệ thống. Nhưng nếu mỗi replica của exporter ghi thêm bộ đếm riêng từ lần khởi động và load balancer đổi replica, giá trị đó vẫn không ổn định. Nhãn và ngữ nghĩa metric phải được phân tích từ nguồn, không từ hình dạng URL.

Ngoài ra, **blackbox exporter** có thể được Prometheus gọi qua một endpoint exporter để kiểm tra nhiều đích bên ngoài bằng tham số `target`; khi thiết kế đúng, mỗi đích kiểm tra mang nhãn nhận diện riêng. Đó là mô hình chủ động thăm dò đối tượng từ một exporter, không tương đương việc đọc metric tiến trình qua load balancer của các ứng dụng được thăm dò.

## 12. Hiệu năng và an toàn khi scrape từng instance

Giám sát đủ replica thường làm tăng số target. Nếu có `N` target, trung bình mỗi target tạo `S` mẫu được ingest/lần và interval là `T` giây, tốc độ ghi mẫu xấp xỉ:

```text
samples_per_second ≈ N × S / T
```

Ví dụ một dịch vụ có **60 replica**, mỗi replica trả khoảng **2.000 mẫu** sau lọc, scrape mỗi **15 giây**:

```text
60 × 2.000 / 15 ≈ 8.000 samples/s
```

Đây là ước lượng tải mẫu, chưa bao gồm chi phí đọc HTTP, parse, WAL, chỉ mục TSDB, remote write hoặc các series metadata/metric nội bộ. Thay vì quay lại dùng một load balancer để giảm tải, nên kiểm soát lượng metric, thiết kế label, chọn interval hợp lý, chia phạm vi scrape hoặc sử dụng kiến trúc lưu trữ phù hợp.

Các nguyên tắc vận hành:

- Chỉ expose endpoint metric tới mạng/đối tượng scrape cần thiết; kiểm soát NetworkPolicy, firewall, TLS hoặc xác thực tùy môi trường.
- Tránh nhãn `request_id`, `user_id` và đường dẫn chứa định danh thay đổi liên tục; cardinality tăng là chi phí bền vững của từng series.
- Quan sát `scrape_duration_seconds` và số mẫu theo target; một exporter chậm có thể ảnh hưởng độ tin cậy dữ liệu của **chính target đó**.
- Đặt `scrape_timeout` không lớn hơn interval hiệu lực. Tùy nhóm workload mà điều chỉnh interval riêng, nhưng không đánh đổi việc nhận diện từng replica.
- Khi triển khai Prometheus HA, nhiều replica Prometheus có thể scrape cùng các target để tăng khả dụng; cần thiết kế nhãn replica và deduplication phù hợp ở tầng tổng hợp/lưu trữ từ xa. Đây là chuyện khác với việc dùng load balancer để thay thế các target của ứng dụng.

## 13. Thực hành: sửa cấu hình một dịch vụ có bốn replica

### Tình huống

Dịch vụ `inventory` có bốn instance, mỗi instance xuất metric tiến trình tại cổng `9100`:

```text
inventory-1.internal:9100
inventory-2.internal:9100
inventory-3.internal:9100
inventory-4.internal:9100
```

Hiện tại Prometheus chỉ scrape `inventory.service.internal:9100`, một hostname trỏ tới load balancer. Dashboard hiển thị `up=1`, nhưng `rate(inventory_requests_total[5m])` đôi khi tăng rất mạnh. Một replica thường xuyên lỗi nhưng không xuất hiện trong cảnh báo scrape.

**Yêu cầu:**

1. Giải thích vì sao `up=1` chưa đủ để kết luận bốn replica đều khỏe.
2. Viết lại `scrape_configs` để thu thập từng instance với interval `20s` và timeout `6s`.
3. Viết PromQL đếm target hiện diện, đếm target có lần scrape gần nhất thành công và tính tổng requests/giây.
4. Nếu một instance bị loại khỏi danh sách discovery, kết quả `up=0` có tự động xuất hiện cho instance đó không?
5. Khi số replica tăng lên 40, vì sao nên chuyển sang service discovery và cần theo dõi chỉ số tài nguyên nào?

### Lời giải tham khảo

**Cấu hình:**

```yaml
scrape_configs:
  - job_name: inventory
    scrape_interval: 20s
    scrape_timeout: 6s
    static_configs:
      - targets:
          - 'inventory-1.internal:9100'
          - 'inventory-2.internal:9100'
          - 'inventory-3.internal:9100'
          - 'inventory-4.internal:9100'
        labels:
          service: inventory
```

**PromQL:**

```promql
# Số target hiện thấy trong instant query
count(up{job="inventory"})
```

```promql
# Số target có lần scrape gần nhất thành công
sum(up{job="inventory"})
```

```promql
# Tổng tốc độ yêu cầu theo dịch vụ; giả sử metric là counter
sum(rate(inventory_requests_total{job="inventory"}[5m]))
```

Các dòng bắt đầu bằng `#` là ghi chú trong tài liệu. Khi nhập vào giao diện chỉ hỗ trợ biểu thức đơn, dùng phần PromQL thực tế mà không kèm chú thích. `up=1` ở target load balancer chỉ cho biết **một request scrape tới endpoint chung đã thành công**; nó không kiểm tra từng replica.

Khi một instance biến mất khỏi discovery, `up` của target đó có thể biến mất khỏi instant query theo cơ chế staleness; **không tự xuất hiện `up=0`** nếu target không còn được scrape. Khi scale lên 40 replica, discovery tự động giúp cập nhật target mà không sửa danh sách thủ công. Cần theo dõi tổng số target, samples/s, số series, thời lượng scrape, CPU/bộ nhớ, WAL, dung lượng TSDB và remote write nếu có.

### Kiểm tra trước khi xác nhận hoàn thành

Sau khi chạy `promtool check config prometheus.yml` và reload cấu hình theo quy trình triển khai, xác minh trong **Status → Targets** có bốn target khác nhau. Kiểm tra chúng có nhãn `instance` riêng và thực sự liên hệ đến bốn tiến trình. Có thể thử ngắt endpoint **trong môi trường lab** của một instance để xác nhận chỉ `up` của instance đó chuyển sang `0`, còn những target khác giữ nguyên khi còn hoạt động.

## 14. Ghi nhớ

**Load balancing cho lưu lượng nghiệp vụ và scraping metric theo instance giải quyết hai bài toán khác nhau.** Khi một địa chỉ `/metrics` được load balancer phân phối tới nhiều tiến trình, Prometheus có thể ghép các counter độc lập vào cùng series, che giấu replica bị lỗi và làm sai tính toán PromQL. Cách đáng tin cậy là khám phá, scrape và giữ danh tính của **từng target**, rồi **tổng hợp qua PromQL** sau khi các series riêng đã được lưu chính xác. Đối với nguồn metric thật sự được tổng hợp ở phía exporter, cần định nghĩa rõ tính nhất quán và danh tính logic trước khi quyết định có thể scrape qua một endpoint chung.

### Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `static_configs`, `relabel_configs`, Kubernetes SD và cách xác định target.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa của `job`, `instance` và `up`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `resets()`, `histogram_quantile()` và các quy tắc làm việc với counter.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): thiết kế metric và nhãn có ý nghĩa vận hành.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor` và `PodMonitor` khi dùng Prometheus Operator.
