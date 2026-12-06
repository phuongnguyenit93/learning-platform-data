# Khám phá Kubernetes theo Pod, Service hoặc EndpointSlice

## 1. Vì sao Prometheus cần khám phá dịch vụ trong Kubernetes?

Trong Kubernetes, một ứng dụng có thể được nhân bản thành nhiều Pod, bị thay thế sau triển khai hoặc chuyển sang node khác. Địa chỉ IP của Pod thường thay đổi, nên việc khai báo thủ công từng địa chỉ trong `static_configs` nhanh chóng trở nên lỗi thời.

**Kubernetes service discovery (Kubernetes SD)** cho phép Prometheus đọc thông tin qua Kubernetes API, theo dõi những thay đổi của đối tượng và tạo danh sách **scrape targets** động. Tuy nhiên, “khám phá được đối tượng” chưa đồng nghĩa “scrape được metrics”: target còn phải đúng địa chỉ, cổng, đường dẫn, giao thức, quyền truy cập và điều kiện relabeling.

Bài học nằm trong chương **Khám phá dịch vụ** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Đây là phần quan trọng trong việc vận hành Prometheus từ chuỗi thời gian, scrape và discovery đến PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana, hiệu năng và kiểm soát cardinality.

Sau bài học, bạn có thể:

1. Phân biệt chính xác `role: pod`, `role: service` và `role: endpointslice` trong `kubernetes_sd_configs`.
2. Dự đoán target mà mỗi role sinh ra với ứng dụng có nhiều Pod, nhiều cổng và Service.
3. Viết cấu hình scrape/relabeling giữ lại đúng workload, namespace, metrics port và nhãn quan trọng.
4. Thiết kế quyền RBAC tối thiểu để Prometheus có thể `list/watch` Kubernetes objects.
5. Chẩn đoán trường hợp target không xuất hiện, xuất hiện nhưng `up=0`, scrape trùng hoặc làm tăng cardinality.
6. Giải thích vì sao việc scrape thông qua Service load balancing khác với scrape từng Pod.

## 2. Hình dung một ứng dụng chạy trong cluster

Giả sử namespace `production` có Deployment `checkout` gồm hai Pod:

~~~text
Namespace: production

  Deployment checkout (replicas = 2)
           |
           +---- Pod checkout-a
           |       10.20.1.11
           |       app HTTP :8080
           |       /metrics :9100
           |
           +---- Pod checkout-b
                   10.20.1.12
                   app HTTP :8080
                   /metrics :9100

  Service checkout
           port web     80  -> Pod port 8080
           port metrics 9100 -> Pod port 9100

  EndpointSlice(s) của Service checkout
           10.20.1.11:8080, 10.20.1.12:8080
           10.20.1.11:9100, 10.20.1.12:9100
           (biểu diễn đơn giản cho ví dụ)
~~~

Mỗi Pod có nhãn `app=checkout`. Container khai báo hai cổng tên `http` và `metrics`; Service cũng có hai cổng tên `web` và `metrics`, trong đó cổng `metrics` dùng `targetPort: metrics` để trỏ vào named container port.

Một Service có selector thường được Kubernetes kết nối tới những endpoint Pod phù hợp thông qua một hoặc nhiều **EndpointSlice**. EndpointSlice không phải “bản sao nguyên vẹn của Service”: nó liệt kê các endpoint thực tế, cổng và trạng thái, và một Service có thể tương ứng với nhiều EndpointSlice.

Sơ đồ quan hệ:

~~~mermaid
flowchart LR
    P1["Pod checkout-a<br/>10.20.1.11:9100"]
    P2["Pod checkout-b<br/>10.20.1.12:9100"]
    S["Service checkout<br/>checkout.production.svc:9100"]
    E["EndpointSlice<br/>addresses + ports + conditions"]
    K["Kubernetes API<br/>LIST/WATCH"]
    SD["Prometheus<br/>Kubernetes SD"]
    T["Relabeling<br/>và scrape targets"]
    P1 --> E
    P2 --> E
    S --> E
    K --> SD
    SD --> T
    T -. "role: pod" .-> P1
    T -. "role: pod" .-> P2
    T -. "role: service" .-> S
    T -. "role: endpointslice" .-> E
~~~

Các mũi tên từ target là minh họa về **đơn vị Prometheus chọn để scrape**, không mô tả Service phải chuyển tiếp traffic tới Prometheus. Trên thực tế Prometheus chủ động gửi HTTP request đến địa chỉ target.

## 3. So sánh ba role cần biết

Prometheus khai báo kiểu đối tượng cần theo dõi thông qua trường `role` bên trong `kubernetes_sd_configs`.

| Câu hỏi | `role: pod` | `role: service` | `role: endpointslice` |
| --- | --- | --- | --- |
| Đơn vị khám phá chính | Pod và cổng khai báo trong container | Service và từng Service port | Địa chỉ endpoint và port được ghi trong EndpointSlice |
| Địa chỉ scrape thông thường | Pod IP + container port | DNS của Service + Service port | IP endpoint + endpoint port |
| Một target đại diện cho | Một cổng container của Pod | Một cổng Service, có thể chuyển tiếp tới nhiều Pod | Một endpoint backend cụ thể theo cổng |
| Có thể scrape riêng từng replica? | Có | Không ổn định nếu Service cân bằng tải nhiều Pod | Có khi endpoint đại diện từng Pod |
| Phụ thuộc Service? | Không bắt buộc | Có | Thường liên kết Service, nhưng cũng có EndpointSlice được quản lý riêng |
| Metadata nổi bật | Pod name, Pod IP, phase, ready, container port, labels/annotations | Service name, type, port, labels/annotations | EndpointSlice name, endpoint readiness, endpoint port; có thể kèm Service/Pod metadata |
| Tình huống phù hợp | Metrics từ Pod/sidecar độc lập với Service | Blackbox probe địa chỉ Service hoặc endpoint chung | Metrics của từng backend được Service lựa chọn |
| Điều dễ mắc lỗi | Một Pod có nhiều port tạo nhiều target | Chỉ scrape một Pod tình cờ sau Service load balancing | Lọc nhầm port, điều kiện ready hoặc bỏ sót RBAC cho EndpointSlices |

**Chọn role theo thứ cần đo:**

- Cần số liệu **từng Pod** và có thể không tồn tại Service: dùng `pod`.
- Cần kiểm tra **Service có truy cập được qua DNS/HTTP không**: dùng `service`, thường phối hợp blackbox exporter.
- Cần số liệu **từng backend thực tế của Service**: dùng `endpointslice` và lọc đúng metrics port.

Ba role là **ba chiến lược thay thế hoặc bổ sung có chủ đích**. Nếu cùng scrape một endpoint bằng cả `pod` và `endpointslice` mà không kiểm soát, bạn có thể tạo chuỗi trùng nghĩa, tăng số lượng scrape, hoặc cộng đôi số liệu trong PromQL.

## 4. Cơ chế chung của `kubernetes_sd_configs`

Một scrape job có thể khai báo:

~~~yaml
scrape_configs:
  - job_name: example
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - production
~~~

Khi Prometheus chạy **bên trong cluster**, nếu không cấu hình `api_server`/`kubeconfig_file`, Kubernetes SD thường sử dụng môi trường in-cluster, token và CA của ServiceAccount được mount vào Pod Prometheus. Khi chạy ngoài cluster, cần cấu hình kết nối Kubernetes API với chứng thực và chứng chỉ phù hợp.

Quá trình có thể tóm tắt:

1. Kubernetes API trả danh sách và cập nhật đối tượng phù hợp cho role.
2. Prometheus tạo target ban đầu và thêm **discovery metadata** dưới các nhãn nội bộ `__meta_kubernetes_*`.
3. `relabel_configs` chạy **trước scrape** để lọc target, điều chỉnh `__address__`, `__metrics_path__`, `__scheme__` và giữ lại các nhãn cần truy vấn.
4. Prometheus scrape các target còn lại theo khoảng thời gian định nghĩa trong job.
5. Mẫu metrics được gắn nhãn target, trải qua xử lý mẫu nếu có, rồi ghi vào TSDB.

### 4.1. Nhãn nội bộ và nhãn lưu vào TSDB

Ví dụ một target Pod có nhãn ban đầu:

~~~text
__address__="10.20.1.11:9100"
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_name="checkout-a"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_container_port_name="metrics"
__meta_kubernetes_pod_ready="true"
job="kubernetes-pods"
~~~

Những nhãn `__meta_*` phục vụ **relabeling trước scrape**, không tự xuất hiện như nhãn thông thường trong dữ liệu TSDB. Nếu muốn truy vấn theo namespace, tên Pod, Service hoặc vùng, cần tạo nhãn ổn định bằng rule:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

Sau khi relabeling, mỗi sample có thể mang `namespace="production"` và `pod="checkout-a"`. Nên giữ nhãn phục vụ điều tra vận hành; tránh sao chép toàn bộ metadata, annotations hoặc giá trị chứa ID động vì cardinality có thể tăng mạnh.

### 4.2. Giới hạn namespace và selectors

Mặc định, Kubernetes SD có thể khám phá trong mọi namespace được RBAC cho phép. Nếu chỉ quan tâm `production`, giới hạn namespace như ví dụ trên giúp giảm phạm vi và làm rõ quyền truy cập.

Kubernetes SD còn hỗ trợ `selectors` để giới hạn đối tượng qua field/label selector. Selector ở **Kubernetes API** làm giảm số đối tượng được gửi về trong trường hợp lọc tốt, nhưng mỗi tổ hợp selector riêng có thể tạo thêm luồng LIST/WATCH. `relabel_configs` lọc **sau khi discovery** nên không có cùng tác dụng giảm dữ liệu từ API. Chọn cách lọc dựa trên quy mô cluster và số job thực tế.

## 5. `role: pod` — scrape metrics trực tiếp từ từng Pod

Role `pod` lấy danh sách Pod và tạo target cho **mỗi cổng container được khai báo**. Nếu một container không khai báo cổng, Prometheus tạo một target **không có port** để bạn có thể bổ sung port bằng relabeling. Vì vậy, nếu ứng dụng khai báo `http:8080` và `metrics:9100`, phải lọc để không scrape nhầm `:8080/metrics`.

Các metadata hữu ích gồm:

| Nhãn discovery | Ý nghĩa |
| --- | --- |
| `__meta_kubernetes_namespace` | Namespace chứa Pod |
| `__meta_kubernetes_pod_name` | Tên Pod |
| `__meta_kubernetes_pod_ip` | IP Pod |
| `__meta_kubernetes_pod_label_app` | Giá trị label `app` |
| `__meta_kubernetes_pod_annotation_prometheus_io_scrape` | Annotation `prometheus.io/scrape` nếu có |
| `__meta_kubernetes_pod_container_name` | Tên container tương ứng target |
| `__meta_kubernetes_pod_container_port_name` | Tên container port |
| `__meta_kubernetes_pod_phase` | Trạng thái như `Running`, `Pending` |
| `__meta_kubernetes_pod_ready` | Trạng thái Ready dạng `true`/`false` |
| `__meta_kubernetes_pod_node_name` | Node chạy Pod |

### 5.1. Ví dụ scrape từng Pod checkout qua metrics port

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods-checkout
    metrics_path: /metrics
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [production]

    relabel_configs:
      # Chỉ lấy các Pod của ứng dụng checkout.
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: checkout

      # Không scrape các cổng http/health khác của Pod.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # Chính sách ví dụ: chỉ scrape Pod đang Running và Ready.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running
      - source_labels: [__meta_kubernetes_pod_ready]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
~~~

Với hai Pod đều Ready và cổng `metrics` được khai báo, bạn kỳ vọng **hai target** có địa chỉ giống `10.20.1.11:9100` và `10.20.1.12:9100`. Giá trị thực tế còn phụ thuộc tình trạng Pod, metadata, network policy và endpoint metrics có hoạt động hay không.

**Hai điểm cần hiểu:**

- Không bắt buộc có Service để role `pod` hoạt động. Vì thế role này hợp với sidecar hoặc Pod có metrics riêng mà Service không công bố.
- Nếu dùng `keep` theo `pod_ready=true`, Pod chưa Ready **bị loại khỏi danh sách target**. Lúc đó biểu thức `up == 0` **không thể phát hiện sự cố của Pod đã bị lọc**. Muốn giám sát readiness, cần phối hợp thêm kube-state-metrics hoặc chiến lược khám phá/alert phù hợp.

### 5.2. Annotation `prometheus.io/scrape` không có hiệu lực tự động

Một số tổ chức đặt annotations vào Pod:

~~~yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/path: "/metrics"
    prometheus.io/port: "9100"
~~~

Đây là **quy ước cấu hình**, không phải cơ chế Prometheus tự diễn giải mọi annotation. Cần viết relabel rules thì annotation mới ảnh hưởng đến việc chọn target/port/path.

Ví dụ chỉ chọn Pod được đánh dấu scrape:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
    action: keep
    regex: "true"
~~~

Dấu chấm và dấu gạch chéo trong tên annotation được chuẩn hóa thành dấu gạch dưới ở nhãn discovery. Khi muốn đọc `prometheus.io/path` hay `prometheus.io/port`, cần chuyển thành `__metrics_path__` hoặc `__address__` ở bước phù hợp.

**Cạm bẫy:** nếu Pod có nhiều cổng được khai báo và bạn ép *mọi* discovered target về cùng cổng trong annotation, có thể sinh nhiều target với địa chỉ giống nhau. Ưu tiên đặt một container port tên `metrics` và lọc theo port name; chỉ viết quy tắc thay port khi bạn đã hiểu trường hợp container không khai báo port hoặc cấu trúc Pod đặc biệt.

## 6. `role: service` — địa chỉ ổn định của Service

Role `service` sinh **một target cho mỗi Service port**. Địa chỉ có dạng DNS của Service cộng port, ví dụ:

~~~text
checkout.production.svc:80
checkout.production.svc:9100
~~~

Điều quan trọng: Service thường **cân bằng tải** tới các backend Pod. Scrape `checkout.production.svc:9100/metrics` có thể tới Pod A ở lần này, Pod B ở lần khác. Khi theo dõi **counter của từng tiến trình**, việc luân phiên backend có thể gây reset giả theo góc nhìn một series, khiến `rate()` sai lệch và không thu được dữ liệu đầy đủ của cả hai Pod.

Do đó, **không dùng Service load balancing để thay việc scrape riêng từng replica** khi mục tiêu là tổng hợp traffic/latency của mọi Pod.

### 6.1. Cấu hình minh họa Service role

~~~yaml
scrape_configs:
  - job_name: kubernetes-service-checkout
    kubernetes_sd_configs:
      - role: service
        namespaces:
          names: [production]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
~~~

Cấu hình trên chỉ dùng để giải thích cách **Service discovery tạo địa chỉ**. Với Service có nhiều replica, không nên dùng nó làm pipeline chính đo lưu lượng per-Pod. Trường hợp hợp lý là Service có một endpoint scrape toàn cục thực sự hoặc job được thiết kế như một **blackbox probe** kiểm tra địa chỉ Service.

### 6.2. Blackbox monitoring bằng Service role

Một blackbox exporter có thể nhận URL của Service qua tham số `target`, tự thực hiện HTTP probe rồi xuất `probe_success`, `probe_duration_seconds`. Khi đó, ta đo **Service có thể được truy cập**, không phải đọc counter của một Pod bất kỳ.

Ví dụ cho Service có cổng `web`:

~~~yaml
scrape_configs:
  - job_name: kubernetes-services-blackbox
    metrics_path: /probe
    params:
      module: [http_2xx]
    kubernetes_sd_configs:
      - role: service
        namespaces:
          names: [production]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout
      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: web

      # Gửi URL gốc vào tham số target của blackbox exporter.
      - source_labels: [__address__]
        regex: (.+)
        target_label: __param_target
        replacement: 'http://$1'
      - source_labels: [__param_target]
        target_label: instance

      # Prometheus scrape chính blackbox exporter.
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc.cluster.local:9115

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
~~~

Cần triển khai và cấu hình blackbox exporter riêng với module `http_2xx`, bảo đảm Prometheus có quyền truy cập nó và blackbox exporter có quyền kết nối tới Service. Đo `probe_success` từ vị trí của exporter giúp kiểm tra đường mạng ứng dụng; nó **không thay thế** phép đo chi tiết từng backend.

### 6.3. Một Service có thể có nhiều cổng

Nếu Service chứa `web` và `metrics`, role `service` tạo target cho cả hai cổng. Không lọc port name có thể khiến Prometheus gửi `GET /metrics` đến cổng HTTP ứng dụng `web` và nhận mã 404, dẫn tới `up=0`. Hãy xác định cổng bằng `__meta_kubernetes_service_port_name` hoặc số port trước khi scrape.

Với Service kiểu `ExternalName` hoặc Service không có selector, Kubernetes không nhất thiết có endpoint Pod cùng kiểu với Service thông thường. Nếu muốn đo địa chỉ logic, role `service` có thể vẫn phù hợp; nếu cần scrape backend cụ thể, phải kiểm tra EndpointSlice có được tạo và cập nhật hay không.

## 7. `role: endpointslice` — scrape từng backend sau Service

**EndpointSlice** mô tả tập endpoint đang phục vụ một Service hoặc được quản lý theo cơ chế riêng. Nó chứa địa chỉ, port, điều kiện endpoint (như `ready`, `serving`, `terminating`) và thông tin liên hệ đối tượng đích. API `discovery.k8s.io/v1` được hỗ trợ rộng rãi từ Kubernetes v1.21.

Role `endpointslice` của Prometheus khám phá những endpoint được liệt kê trong EndpointSlice. Với endpoint tham chiếu Pod, Prometheus có thể nhìn thấy cả một số cổng container bổ sung **không nằm trong các endpoint port**; vì vậy vẫn cần lọc cổng rõ ràng. Ngoài metadata của EndpointSlice, role thường kèm metadata Service liên quan và Pod được tham chiếu.

### 7.1. Các discovery labels thường dùng

| Discovery label | Giá trị/ý nghĩa |
| --- | --- |
| `__meta_kubernetes_endpointslice_name` | Tên EndpointSlice |
| `__meta_kubernetes_endpointslice_port_name` | Tên endpoint port, ví dụ `metrics` |
| `__meta_kubernetes_endpointslice_port` | Số endpoint port |
| `__meta_kubernetes_endpointslice_endpoint_conditions_ready` | Điều kiện Ready của endpoint |
| `__meta_kubernetes_endpointslice_endpoint_conditions_serving` | Endpoint còn phục vụ traffic hay không |
| `__meta_kubernetes_endpointslice_endpoint_conditions_terminating` | Endpoint có đang kết thúc vòng đời không |
| `__meta_kubernetes_endpointslice_address_target_kind` | Kind của đối tượng đích, thường là `Pod` |
| `__meta_kubernetes_endpointslice_address_target_name` | Tên đối tượng đích |
| `__meta_kubernetes_service_name` | Tên Service liên quan khi có |
| `__meta_kubernetes_pod_name` | Tên Pod cho target có tham chiếu Pod |
| `__meta_kubernetes_namespace` | Namespace của EndpointSlice |

Nhãn meta chỉ tồn tại **trong giai đoạn discovery/relabeling**, cần ánh xạ sang nhãn thường nếu muốn sử dụng trong PromQL. Không nên giữ tên EndpointSlice làm nhãn metric nếu mục tiêu theo dõi lâu dài theo Service/Pod: EndpointSlice có thể được tạo lại hoặc phân bổ lại làm số series tăng mà không mang thêm giá trị nghiệp vụ.

### 7.2. Cấu hình mẫu EndpointSlice cho Service checkout

~~~yaml
scrape_configs:
  - job_name: kubernetes-endpointslices-checkout
    metrics_path: /metrics
    scrape_interval: 15s

    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: [production]

    relabel_configs:
      # Chọn endpoint của Service checkout.
      - source_labels: [__meta_kubernetes_service_name]
        action: keep
        regex: checkout

      # Chỉ chọn endpoint port tên metrics.
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        action: keep
        regex: metrics

      # Ví dụ chỉ scrape backend được công bố ready.
      - source_labels: [__meta_kubernetes_endpointslice_endpoint_conditions_ready]
        action: keep
        regex: "true"

      # Chuyển các thông tin cần truy vấn thành nhãn thường.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
~~~

Với EndpointSlices có hai backend của Service `checkout`, mỗi backend có cổng tên `metrics` và được đánh dấu Ready, mục tiêu là tạo **hai target** theo địa chỉ backend cụ thể: `10.20.1.11:9100` và `10.20.1.12:9100`. Lưu ý EndpointSlice có thể bị phân chia thành nhiều object; không cần khai báo tên từng slice.

**Vì sao phải lọc cổng?** Một Service có cổng web, metrics và có thể một số port container được suy ra. Nếu không lọc `__meta_kubernetes_endpointslice_port_name`, Prometheus có thể thử `/metrics` ở cả cổng không cung cấp metrics hoặc thu thập dữ liệu trùng.

**Vì sao phải cân nhắc Ready?** Nếu bỏ target khi endpoint chưa Ready, bạn sẽ **không có series `up=0` cho target đó**. Hơn nữa, trong Kubernetes, giá trị `ready` của EndpointSlice liên quan `serving` và `terminating`; Service bật `publishNotReadyAddresses` có thể khiến `ready=true` dù Pod chưa sẵn sàng phục vụ theo cách thông thường. Hãy chọn chính sách lọc theo mục tiêu đo lường và hiểu ý nghĩa field trong phiên bản Kubernetes đang dùng.

### 7.3. EndpointSlice không chỉ là phiên bản khác của `role: pod`

Đối với Pod không được Service lựa chọn, role `pod` vẫn có thể thấy Pod, trong khi role `endpointslice` không nhất thiết thấy nó.

Ngược lại, một EndpointSlice được tạo và quản lý thủ công có thể chứa địa chỉ đích **không tham chiếu Pod**. Role `endpointslice` có thể khám phá backend này nhưng các nhãn `__meta_kubernetes_pod_*` sẽ không có. Nếu trong relabeling bạn bắt buộc phải có `pod`, hãy dùng rule lọc phù hợp với kiểu đích; không mặc định mọi EndpointSlice target đều là Pod.

## 8. RBAC: Prometheus đọc được Kubernetes API nhưng có scrape được Pod không?

Prometheus chạy với danh tính ServiceAccount và cần quyền **list/watch** các resource mà từng role sử dụng. RBAC thiếu có thể làm job không có target ngay cả khi Pod, Service hoặc EndpointSlice tồn tại và exporter hoạt động tốt.

Trong ví dụ Prometheus chạy bằng ServiceAccount `prometheus` ở namespace `monitoring`, chỉ khám phá namespace `production`. Có thể thiết lập Role và RoleBinding theo phạm vi namespace như sau:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-discovery
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-discovery
  namespace: production
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-discovery
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là cấu hình **RBAC minh họa dành cho ba role đang xét**. Nó giả định namespace `monitoring` đã tồn tại và Pod Prometheus dùng đúng `serviceAccountName: prometheus`. Để khám phá nhiều namespace, cần phân quyền phù hợp ở từng namespace hoặc ClusterRole/ClusterRoleBinding tùy thiết kế. Nếu bật `attach_metadata` cho Node, Namespace, Deployment hoặc Job thì có thể cần **quyền bổ sung** đối với các resource liên quan. Không cấp cluster-admin chỉ để sửa lỗi discovery.

Kiểm tra danh tính và quyền:

~~~bash
kubectl -n monitoring get serviceaccount prometheus

kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production

kubectl auth can-i list services \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus \
  -n production
~~~

Lệnh `kubectl auth can-i --as` thực hiện kiểm tra bằng cách mạo danh cho mục đích chẩn đoán; tài khoản người chạy cũng phải có quyền impersonation hoặc có cách xác minh tương đương. Ngoài `list`, phải kiểm tra `watch`: discovery cần cập nhật động sau khi workload thay đổi.

**Hai lớp quyền tách biệt:**

- **Quyền Kubernetes API:** ServiceAccount có quyền LIST/WATCH đối tượng hay không.
- **Quyền và khả năng kết nối scrape:** từ Pod Prometheus có đi qua DNS, NetworkPolicy, mesh, TLS, auth để GET `http(s)://<target>/metrics` hay không.

Kubernetes API đọc được Pod không có nghĩa HTTP scrape tới Pod IP chắc chắn thành công. Ngược lại, exporter truy cập được bằng `curl` chưa có nghĩa Kubernetes SD có quyền khám phá.

## 9. Quan sát trạng thái discovery và scrape

### 9.1. Kiểm tra Kubernetes objects

Với ví dụ ở namespace `production`:

~~~bash
kubectl -n production get pods -l app=checkout -o wide

kubectl -n production get service checkout -o yaml

kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide

kubectl -n production describe pod <ten-pod>
~~~

Các lệnh này xác nhận Pod có IP/Ready, Service có ports và EndpointSlice có địa chỉ/port tương ứng. Nếu Service selector sai, EndpointSlice tự quản lý có thể không có backend mong đợi dù Pod vẫn chạy.

### 9.2. Kiểm tra phía Prometheus

Trong Prometheus UI, so sánh:

- **Service Discovery:** các discovered targets, nhãn `__meta_kubernetes_*` và quyết định relabeling (được giữ hoặc loại).
- **Targets:** danh sách target sau relabeling, endpoint scrape, Last Scrape, duration và lỗi scrape.
- **Status / Configuration:** cấu hình thực tế Prometheus đã nạp, không chỉ nội dung file đang lưu trên đĩa.

Các câu PromQL:

~~~promql
# Target đang tồn tại và scrape thành công: 1; thất bại: 0.
up{job="kubernetes-endpointslices-checkout"}

# Số target xuất hiện theo service/namespace trong TSDB.
count by (namespace, service) (
  up{job="kubernetes-endpointslices-checkout"}
)

# Số mẫu exporter trả về trước metric relabeling.
scrape_samples_scraped{job="kubernetes-endpointslices-checkout"}

# Traffic trên từng Pod, giả sử exporter phát counter này.
sum by (namespace, service, pod) (
  rate(http_requests_total{
    job="kubernetes-endpointslices-checkout"
  }[5m])
)

# Tổng traffic của Service, gộp các Pod.
sum by (namespace, service) (
  rate(http_requests_total{
    job="kubernetes-endpointslices-checkout"
  }[5m])
)
~~~

Những ví dụ giả định metric `http_requests_total` tồn tại và nhãn được giữ như trong cấu hình trên. Nếu exporter đổi tên metric hoặc cần tính theo mã trạng thái, điều chỉnh selector tương ứng.

**Phân biệt hai trường hợp rất quan trọng:**

- `up{...} == 0`: Prometheus **biết target**, nhưng lần scrape gần nhất thất bại.
- Truy vấn `up{...}` không trả series: target có thể **chưa được discover**, bị drop bởi relabeling, không có quyền xem API, Pod không Ready và bị lọc, hoặc nhãn truy vấn không khớp.

Đừng coi “không có alert up=0” là bằng chứng ứng dụng đang khỏe mạnh. Với workload quy định phải có hai replica, cần kết hợp số replica mong đợi từ Kubernetes/kube-state-metrics và số target khám phá được.

## 10. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách tìm và xử lý |
| --- | --- | --- |
| `role: endpointslice` không có target | ServiceAccount thiếu quyền LIST/WATCH `endpointslices.discovery.k8s.io`; không có EndpointSlice; namespace sai | Kiểm tra `kubectl get endpointslices`, RBAC, discovery logs |
| Pod có metrics nhưng role `pod` không thấy | Không có cổng được khai báo; lọc `port_name` không khớp; Pod bị lọc theo phase/ready | So sánh container ports và nhãn discovery; điều chỉnh lọc hoặc port |
| Service role chỉ tạo một target trong khi có 10 Pod | Role `service` tạo target theo Service port, không theo Pod | Dùng `pod` hoặc `endpointslice` khi cần từng replica |
| `up=0` trên cổng HTTP ứng dụng | Scrape nhầm `web/http` thay vì `metrics`; sai path/TLS | Lọc theo port name, kiểm tra URL scrape và lỗi HTTP |
| Target biến mất khi Pod chưa Ready | Có `keep ready=true` hoặc EndpointSlice chưa công bố backend | Quyết định lại chính sách readiness; giám sát readiness bằng dữ liệu riêng |
| Pod Ready nhưng scrape vẫn thất bại | NetworkPolicy, TLS/auth, sidecar, DNS, exporter chưa bật | Kiểm tra từ mạng Prometheus đến target, endpoint và logs |
| Có nhiều target giống nhau | Dùng đồng thời pod + endpointslice; quên lọc port; Pod có nhiều container | So sánh `job`, `instance` và label sets, giữ đúng một chiến lược scrape |
| `sum(rate(...))` lớn gấp đôi sau migration | Cả job cũ và mới đang scrape cùng backend và được cộng chung | So sánh job labels, canary migration và loại job cũ có kiểm soát |
| EndpointSlice có target nhưng thiếu nhãn `pod` | Endpoint không tham chiếu Pod | Giữ nhãn service/endpointslice hoặc thiết kế selector phù hợp |
| Metadata `__meta_kubernetes_*` không hiện trong Grafana | Nhãn meta chỉ tồn tại khi discovery | Map sang `namespace`, `service`, `pod` trong target relabeling |
| Sau khi bật selectors, API server tăng tải | Mỗi selector combination có thể thêm luồng LIST/WATCH | Kiểm kê selectors, gom job phù hợp và đo chi phí API |
| `up=1` nhưng traffic ứng dụng bằng 0 | Endpoint vẫn scrape được nhưng không có request hoặc instrumentation sai | Kiểm tra counter, logs, traces, routing và SLO; không đồng nhất scrape với sức khỏe nghiệp vụ |

## 11. Tối ưu số targets, cardinality và tải API

Số **scrape targets** và số **time series** là hai đại lượng khác nhau. Một target có thể phát hàng nghìn series; một target sai cổng không nhất thiết tiêu thụ nhiều TSDB nhưng vẫn gây request lỗi; một job trùng có thể tăng gấp đôi scrape và dữ liệu liên quan.

Ví dụ ứng dụng có 20 Pod, mỗi Pod phát 1.000 series và scrape 15 giây/lần:

~~~text
20 Pod × 1.000 series = khoảng 20.000 series
20 Pod / 15 giây = khoảng 1,33 lượt scrape/giây
~~~

Nếu scrape cùng Pod lần nữa bằng một job khác và các nhãn `job` khác nhau, số series được lưu có thể tăng lên khoảng 40.000 (giả sử các tổ hợp nhãn khác nhau và đều phát dữ liệu). Nếu label set giống hệt giữa các nguồn scrape, nguy cơ trùng mẫu/timestamp lại xuất hiện. Cả hai trường hợp đều cần tránh bằng thiết kế job có chủ đích.

Các nguyên tắc:

1. **Lọc đúng cổng metrics** bằng `container_port_name`, `service_port_name` hoặc `endpointslice_port_name`; đây thường là cách giảm target sai hiệu quả nhất.
2. **Giữ nhãn hữu ích, ổn định** như `namespace`, `service`, `pod`, `cluster` khi cần. Không tự động map mọi annotation hoặc label có giá trị thay đổi liên tục.
3. **Không tạo label từ ID động** như request ID, user ID hoặc URL nguyên bản. Dùng route chuẩn hóa như `/orders/{id}`.
4. **Giới hạn discovery hợp lý**, nhưng kiểm soát số selector riêng biệt để tránh làm Kubernetes API quá tải.
5. **Chọn interval theo nhu cầu**, scrape dày hơn làm tăng số sample, kết nối và chi phí remote write; scrape quá thưa có thể khó quan sát sự cố ngắn.
6. **Quản lý migration** giữa roles theo giai đoạn, đo số target và series trước/sau, tránh cùng scrape một workload quá lâu.

Đối với EndpointSlice, Kubernetes có thể chia endpoints thành nhiều slice và quá trình cập nhật có thể khiến cùng địa chỉ endpoint hiện diện ở nhiều slice trong một khoảng ngắn. Khi thiết kế thu thập và phân tích duplicates, cần quan sát label sets và khả năng tạo target trùng, nhất là lúc rolling update.

## 12. Bài thực hành: từ Service có hai Pod tới dashboard PromQL

Giả sử hệ thống checkout có hai Pod Ready, hai cổng `http` và `metrics`, Service `checkout` công bố cổng `metrics`.

**Bước 1 — Lấy ảnh chụp hiện trạng.** Dùng `kubectl get pods`, `get service` và `get endpointslices` để ghi lại địa chỉ Pod và endpoint port. Xác nhận tên port chính xác là `metrics`, không dựa vào việc mặc định số 9100.

**Bước 2 — Chọn một chiến lược scrape.** Nếu muốn chỉ quan sát một Pod cụ thể qua Pod IP, dùng `role: pod`. Nếu muốn thống kê tất cả backend của Service, chọn `role: endpointslice` và lọc service name + port name. Nếu muốn biết URL Service còn truy cập được, chọn `role: service` + blackbox probe.

**Bước 3 — Cấu hình và kiểm tra cú pháp.** Sao lưu cấu hình, viết job tương ứng và chạy:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Nếu dùng tệp rules, kiểm tra chúng riêng bằng `promtool check rules` khi cần. Sau đó dùng cơ chế reload phù hợp (chẳng hạn SIGHUP hoặc POST `/-/reload` nếu lifecycle endpoint đã được bật và bảo vệ).

**Bước 4 — Kiểm tra Service Discovery.** Trong UI Prometheus, xác nhận discovered labels, số target ban đầu và nguyên nhân nếu target bị dropped. Kiểm tra RBAC trước khi kết luận lỗi PromQL.

**Bước 5 — Kiểm tra Targets.** Đối với EndpointSlice, mong đợi hai target `:9100` nếu cả hai Pod được endpoint công bố là Ready. Đảm bảo cả hai có `up=1` và sample của ứng dụng xuất hiện.

**Bước 6 — Kiểm tra PromQL/Grafana.** Chạy các truy vấn ở mục 9, so sánh thông lượng từng Pod và tổng. Nếu số target hoặc lưu lượng khác kỳ vọng, đối chiếu với metrics ứng dụng, điều kiện readiness và các job có thể scrape trùng.

**Bước 7 — Thử rolling update.** Thay phiên bản ứng dụng ở môi trường thử nghiệm. Quan sát Pod IP cũ biến mất, IP mới xuất hiện, EndpointSlice thay đổi và target được tái phát hiện. Kiểm tra dashboard vẫn tính đúng theo `service`, trong khi nhãn `pod` có thể đổi theo vòng đời ReplicaSet.

**Bước 8 — Mô phỏng lỗi.** Chặn kết nối từ Prometheus tới cổng metrics hoặc tắt exporter ở một Pod. Trường hợp Pod còn trong discovery nhưng không scrape được sẽ xuất hiện `up=0`; nếu Pod bị loại hoàn toàn bởi relabeling, chuỗi `up` của nó biến mất. Thiết kế alert cho cả **scrape failure** và **thiếu target mong đợi**.

## 13. Câu hỏi kiểm tra kiến thức

**Câu 1.** Service `checkout` có một cổng metrics và 12 Pod backend. Nếu dùng `role: service`, Prometheus tạo bao nhiêu target liên quan đến cổng metrics?

*Gợi ý:* Thông thường **một target cho cổng Service**. Nó không tạo 12 target riêng cho 12 Pod; nếu cần từng Pod hãy xem `role: pod` hoặc `role: endpointslice`.

**Câu 2.** Một Pod có hai cổng container tên `http` và `metrics`. Role `pod` có tự động chọn đúng cổng metrics không?

*Gợi ý:* Không. Role `pod` khám phá các cổng được khai báo. Cần `keep` theo `__meta_kubernetes_pod_container_port_name="metrics"` hoặc quy tắc tương đương.

**Câu 3.** Sau khi chuyển sang EndpointSlice, Prometheus có `up{job="kubernetes-endpointslices-checkout"}` rỗng. Trước khi sửa PromQL, cần kiểm tra gì?

*Gợi ý:* EndpointSlices thực tế, namespace, RBAC cho resource `endpointslices`, service name, endpoint port name, điều kiện Ready và các target đã bị relabel drop.

**Câu 4.** Vì sao không nên tính tỷ lệ lỗi bằng cách scrape counter từ ClusterIP Service có nhiều Pod?

*Gợi ý:* Mỗi request có thể tới một backend khác nhau; counter và histogram của từng tiến trình không thể được quan sát ổn định bằng một series đại diện Service. Cần scrape mỗi backend rồi tổng hợp phù hợp bằng PromQL.

**Câu 5.** Bạn muốn giữ nhãn `namespace` và `service` trong TSDB. Chỉ dựa vào `__meta_kubernetes_service_name` trong discovered labels có đủ không?

*Gợi ý:* Chưa. Discovery metadata phải được chuyển sang label thông thường qua `relabel_configs` nếu muốn truy vấn sau ingest.

**Câu 6.** Pod bị remove khỏi EndpointSlice lúc rollout. Có nhất thiết tạo `up=0` không?

*Gợi ý:* Không. Target đã biến mất có thể không còn series `up` mới. Cần kết hợp số target hiện hữu, số Pod mong đợi và tín hiệu workload từ Kubernetes để phát hiện thiếu giám sát.

## 14. Checklist vận hành

- [ ] Xác định rõ mục đích: per-Pod metrics, theo backend Service hay Service blackbox.
- [ ] Chọn đúng `role` và chỉ bật những job cần thiết cho workload.
- [ ] Đã xác nhận Service selectors, container ports, Service ports và EndpointSlice ports.
- [ ] Có RBAC `list/watch` đúng resource và namespace; ServiceAccount được gắn vào Prometheus.
- [ ] Relabeling lọc cổng metrics, namespace, workload và điều kiện endpoint theo mục tiêu giám sát.
- [ ] Nhãn `namespace`, `service`, `pod` được chuẩn hóa cho dashboard/alerts; không lạm dụng metadata.
- [ ] Kiểm tra `promtool check config` và cấu hình thực tế Prometheus đang dùng.
- [ ] Service Discovery hiển thị target đúng; Targets hiển thị scrape thành công và URL chính xác.
- [ ] Dashboard PromQL không cộng trùng dữ liệu giữa hai job scrape cùng backend.
- [ ] Có cảnh báo mất scrape và cơ chế phát hiện thiếu target/Pod dự kiến.
- [ ] Đã quan sát hệ thống khi rollout, Pod thay IP, EndpointSlice thay đổi và backend chưa Ready.
- [ ] Theo dõi tài nguyên Prometheus, tốc độ scrape, số active series và chi phí remote write.
- [ ] Có giới hạn quyền API, bảo vệ endpoint metrics và không đưa thông tin nhạy cảm vào labels.

**Ghi nhớ:** `role: pod` bắt đầu từ Pod và container ports; `role: service` bắt đầu từ địa chỉ Service/Service ports; `role: endpointslice` bắt đầu từ các backend endpoints thực tế. Chọn đúng role quyết định **đơn vị dữ liệu bạn đang đo**, còn relabeling, RBAC, port selection và truy vấn PromQL quyết định dữ liệu có đúng, đầy đủ và đáng tin cậy hay không.

## Tài liệu tham khảo

- [Prometheus — Kubernetes service discovery trong cấu hình](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config)
- [Prometheus — Relabeling và cấu hình scrape](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Jobs và instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Prometheus — Operator](https://prometheus-operator.dev/) — Tham khảo khi dùng ServiceMonitor/PodMonitor thay cho scrape config thuần
