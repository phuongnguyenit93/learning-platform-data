# Managed Service for Prometheus và thu thập metric Kubernetes

## 1. Vì sao cần quan sát Kubernetes bằng metric?

Một hệ thống chạy trên Kubernetes có thể có tất cả Pod ở trạng thái **Running** nhưng người dùng vẫn nhận HTTP 500, độ trễ tăng hoặc đơn hàng xử lý thất bại. Ngược lại, một Pod bị khởi động lại có thể chỉ là triệu chứng của thiếu bộ nhớ, cấu hình sai hoặc ứng dụng gặp lỗi. Muốn vận hành ổn định, chúng ta phải quan sát **hành vi người dùng**, **trạng thái workload** và **mức dùng tài nguyên** cùng lúc.

**Managed Service for Prometheus** là dịch vụ metric Prometheus được quản lý trên Alibaba Cloud. Dịch vụ hỗ trợ thu thập, lưu trữ và truy vấn metric theo chuỗi thời gian, tích hợp với **Container Service for Kubernetes (ACK)** và các công cụ dashboard/cảnh báo phù hợp. Tùy loại cụm và phiên bản, collector, cách bật tích hợp, giới hạn và chính sách tính phí có thể khác nhau; phải xác minh khả năng của môi trường cụ thể.

Bài học nằm trong chương **Quan sát hệ thống** của module **CLOUD_PROVIDERS_ALIBABA**. Nội dung gắn với mục tiêu xây dựng và vận hành ứng dụng trên Alibaba Cloud an toàn, mở rộng được, có giám sát và kiểm soát chi phí. Ta sẽ thực hành thu thập metric từ Pod, Node, Kubernetes API và ứng dụng, sau đó dùng PromQL để tìm nguyên nhân lỗi và đặt cảnh báo.

Sau bài học, người học có thể:

1. Giải thích đường đi của metric từ ACK tới Managed Service for Prometheus.
2. Phân biệt metric container, trạng thái Kubernetes và metric ứng dụng.
3. Expose metric HTTP và cấu hình scrape đúng target.
4. Viết PromQL cho CPU, memory, restart, replica, request rate, lỗi và p95.
5. Thiết kế dashboard/cảnh báo, khắc phục lỗi thu thập và tránh cardinality quá cao.

## 2. Prometheus và các khái niệm nền tảng

### 2.1. Time series, metric và label

Prometheus biểu diễn số liệu dưới dạng **time series**. Một chuỗi được nhận diện bởi **tên metric** và tập **nhãn (labels)**, đồng thời chứa giá trị và thời điểm đo.

~~~text
http_requests_total{service="orders",method="GET",status="200"} 1842
container_memory_working_set_bytes{namespace="shop",pod="orders-7ccf"} 268435456
~~~

Trong ví dụ này, service và status là chiều phân tích. Nếu status từ 200 đổi thành 500 thì đó là một chuỗi riêng. Mỗi tổ hợp nhãn làm tăng tổng số chuỗi, nên chất lượng thiết kế labels ảnh hưởng trực tiếp đến chi phí và hiệu năng truy vấn.

| Loại metric | Đặc điểm | Ví dụ | Cách sử dụng |
| --- | --- | --- | --- |
| Counter | Giá trị thường chỉ tăng, reset khi tiến trình khởi động lại | http_requests_total | rate(), increase() |
| Gauge | Có thể tăng, giảm tức thời | container_memory_working_set_bytes | Quan sát hiện tại và xu hướng |
| Histogram | Phân bố quan sát theo bucket, count, sum | http_server_requests_seconds_bucket | Tính quantile ước lượng với histogram_quantile() |
| Summary | Tóm tắt quan sát từ phía ứng dụng | Summary do client phát ra | Sử dụng count/sum; không cộng trực tiếp quantile giữa Pod |

Tên và loại metric thực tế thay đổi theo SDK, exporter, cấu hình và phiên bản. Không giả định mọi cụm đều có mọi metric trong bảng.

### 2.2. Scrape, exporter và backend

Trong mô hình Prometheus truyền thống, **collector/scraper** định kỳ gọi endpoint HTTP của target để lấy metric (*pull*). **Exporter** là thành phần chuyển trạng thái của hệ thống thành metric Prometheus, ví dụ node-exporter cho Node và kube-state-metrics cho trạng thái đối tượng Kubernetes. **Backend** lưu trữ và trả lời truy vấn PromQL.

~~~mermaid
flowchart LR
    subgraph K["ACK / Kubernetes"]
        A["Ứng dụng /metrics"]
        B["kube-state-metrics"]
        C["Kubelet / cAdvisor"]
        D["node-exporter"]
        E["Collector / Scraper"]
        A --> E
        B --> E
        C --> E
        D --> E
    end
    E --> M["Alibaba Cloud\nManaged Service for Prometheus"]
    M --> Q["PromQL"]
    Q --> G["Dashboard / Grafana"]
    Q --> R["Alert rules"]
    R --> N["Thông báo / runbook"]
~~~

Một ứng dụng đã expose endpoint **/metrics** chưa chắc được scrape: collector còn phải phát hiện đúng target, có quyền truy cập cổng và gửi dữ liệu thành công. Ngược lại, đã bật giám sát ACK không có nghĩa mọi metric nghiệp vụ được tự động sinh ra.

### 2.3. Các khái niệm vận hành

- **Target:** địa chỉ và đường dẫn mà collector scrape, thường gắn với một endpoint của Pod hoặc exporter.
- **Scrape interval:** chu kỳ lấy mẫu, ví dụ 30 giây. Giảm interval thường tăng số mẫu và overhead.
- **Scrape timeout:** giới hạn chờ mỗi lần scrape; nên nhỏ hơn interval.
- **Service discovery:** phát hiện động Pod, Service và EndpointSlice khi workload scale hoặc rollout.
- **Relabeling:** chọn/chỉnh nhãn target và metric; cấu hình sai có thể loại nhầm dữ liệu.
- **Retention:** khoảng thời gian dữ liệu được lưu; cần tính đến mục tiêu điều tra sự cố, chính sách và giá.
- **Recording rules:** tính trước biểu thức PromQL thường dùng để giảm chi phí truy vấn hoặc chuẩn hóa chỉ số.
- **Alert rules:** đánh giá biểu thức theo thời gian để thông báo vi phạm điều kiện.

## 3. Các nguồn metric trong Kubernetes

Kubernetes có nhiều nguồn metric với vai trò khác nhau:

| Nguồn | Loại dữ liệu | Ví dụ metric | Lưu ý |
| --- | --- | --- | --- |
| Kubelet/cAdvisor | CPU, memory, I/O container | container_cpu_usage_seconds_total, container_memory_working_set_bytes | Khả năng truy cập và nhãn phụ thuộc phiên bản/cấu hình |
| kube-state-metrics | Trạng thái đối tượng từ Kubernetes API | kube_deployment_status_replicas_available, kube_pod_container_status_restarts_total | Không đo tốc độ HTTP hoặc CPU thực của ứng dụng |
| node-exporter | CPU, RAM, filesystem, network hệ điều hành Node | node_cpu_seconds_total, node_filesystem_avail_bytes | Có thể cần cài exporter; managed nodes có giới hạn riêng |
| Ứng dụng/Micrometer | Request, lỗi, độ trễ, JVM, nghiệp vụ | http_server_requests_seconds_count, jvm_memory_used_bytes | Ứng dụng phải instrument và expose |
| Exporter dịch vụ khác | Database, Redis, ingress, queue | Tùy exporter | Kiểm tra quyền đọc dữ liệu và chi phí |
| Kubernetes control plane | API server, scheduler, controller | Tùy loại cluster | Control plane ACK do nhà cung cấp quản lý có thể không expose như cluster tự quản |

Nên chia dashboard thành ba tầng:

1. **Cluster/Node:** Node readiness, CPU/memory/disk saturation, Pod Pending.
2. **Workload:** replicas mong muốn và khả dụng, container restart, OOMKilled, throttling, lịch sử rollout.
3. **Ứng dụng:** request rate, tỷ lệ lỗi 5xx, latency p95/p99, queue size và tỷ lệ hoàn thành tác vụ nghiệp vụ.

Ví dụ Pod ở trạng thái Running nhưng **readiness** đang false thì Service có thể không chuyển traffic đến Pod đó. Vì vậy, trạng thái Running không thay thế số replica khả dụng hoặc tỷ lệ lỗi mà người dùng gặp phải.

## 4. Kích hoạt Managed Service for Prometheus cho ACK

### 4.1. Điều kiện chuẩn bị

Trước khi cấu hình, cần xác định **cụm ACK**, **region**, namespace, workload cần giám sát, quyền RAM/Kubernetes và ngân sách dự kiến. Kiểm tra khả năng hỗ trợ của sản phẩm cho loại cụm, phiên bản Kubernetes, mô hình mạng và collector đang sử dụng. Đảm bảo collector có đường mạng đến Pod/exporter và đến backend nếu kiến trúc triển khai yêu cầu.

Các lệnh Kubernetes chỉ đọc để xác nhận cluster:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl get pods -A
kubectl get services -A
~~~

Luôn kiểm tra context đang trỏ đến **đúng cluster**, đặc biệt khi cùng một máy quản trị nhiều môi trường.

### 4.2. Quy trình tích hợp tổng quát

1. Mở khu vực **Managed Service for Prometheus** trong Alibaba Cloud Console hoặc tích hợp quan sát trong **ACK Console**.
2. Chọn đúng region và cụm ACK. Thiết lập/khởi tạo liên kết với Prometheus instance hoặc workspace theo cách sản phẩm hỗ trợ.
3. Làm theo hướng dẫn sản phẩm để cài/kiểm tra collector hoặc add-on cần thiết. Không tự cài nhiều collector với cùng cấu hình scrape khi chưa có kế hoạch chống trùng lặp.
4. Kiểm tra trạng thái thu thập và sử dụng PromQL/dashboard để xác nhận metric mới của cluster xuất hiện.
5. Bổ sung target ứng dụng bằng cơ chế discovery hoặc scrape configuration phù hợp với collector đang chạy.
6. Thiết lập kiểm soát quyền truy cập, cảnh báo, retention và theo dõi số mẫu/cost.

Tên nút, add-on và màn hình có thể khác giữa các phiên bản sản phẩm. Điều kiện xác nhận tích hợp thành công là **backend nhận được metric có timestamp mới và labels phù hợp**, không chỉ là thao tác bật dịch vụ thành công.

### 4.3. Managed Service for Prometheus khác Prometheus tự quản lý thế nào?

| Khía cạnh | Managed Service for Prometheus | Prometheus tự vận hành |
| --- | --- | --- |
| Backend và lưu trữ | Phần lớn được Alibaba Cloud quản lý theo tính năng/gói dịch vụ | Nhóm vận hành phải quản lý TSDB, backup, retention, scaling |
| Collector và target | Vẫn phải kiểm tra cấu hình thu thập trên cluster | Nhóm vận hành tự cấu hình và duy trì |
| Query/cảnh báo | Có tích hợp truy vấn, dashboard hoặc cảnh báo tùy sản phẩm | Cần tự dựng/duy trì thành phần tương ứng |
| Chi phí | Theo cơ chế tính phí, hạn mức và tùy chọn dịch vụ đang dùng | Compute, storage, network và nhân lực vận hành |
| Ràng buộc | Phụ thuộc vùng, quyền, cấu hình tích hợp và giới hạn dịch vụ | Phụ thuộc năng lực phần cứng và cấu hình của nhóm |

Không có lựa chọn nào tự động loại bỏ yêu cầu **instrument ứng dụng** và **kiểm soát cardinality**.

## 5. Instrument ứng dụng Spring Boot để xuất metric

Giả sử nhóm triển khai API quản lý đơn hàng bằng **Spring Boot 3.x** trong namespace **demo**. Trước khi định cấu hình collector, ứng dụng phải cung cấp metric HTTP hợp lệ.

### 5.1. Thêm Micrometer Prometheus Registry

Với Maven, dùng các dependency có phiên bản phù hợp với BOM Spring Boot:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

Ví dụ cấu hình **application.yml**:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Điều này yêu cầu bật histogram cho metric HTTP trong các phiên bản Micrometer hỗ trợ. Nếu sử dụng Spring Security, endpoint Actuator có thể yêu cầu cấu hình quyền riêng. Nên chỉ cho collector truy cập qua mạng nội bộ hoặc phương thức xác thực được hỗ trợ; tuyệt đối không mở toàn bộ endpoint quản trị nhạy cảm ra Internet.

Khi ứng dụng đang chạy, thử:

~~~bash
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

Nên thấy các mẫu metric như **jvm_memory_used_bytes** hoặc **http_server_requests_seconds_count** sau khi có request thực tế. Metric histogram dạng **_bucket** chỉ xuất hiện nếu cấu hình xuất histogram tương ứng hoạt động; không mặc định có sẵn.

### 5.2. Deployment và Service minh họa

Ví dụ dưới đây giả định đã có namespace **demo**, image ứng dụng có thể truy cập và Actuator readiness endpoint đã được cấu hình. Địa chỉ **registry.example.com** là placeholder, phải thay bằng registry/image của môi trường lab.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: demo-api
          image: registry.example.com/demo/demo-api:1.0
          ports:
            - name: http-metrics
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: demo
  labels:
    app: demo-api
spec:
  selector:
    app: demo-api
  ports:
    - name: http-metrics
      port: 8080
      targetPort: http-metrics
  type: ClusterIP
~~~

Nếu Spring Boot chưa bật readiness probe, hãy bật tính năng tương ứng hoặc chỉnh lại probe theo endpoint thật. Trong môi trường lab, có thể tạo namespace nếu chưa có rồi áp dụng manifest với quyền phù hợp. Không triển khai image mẫu chưa được thay thế vào hệ thống sản xuất.

Các lệnh kiểm tra sau triển khai:

~~~bash
kubectl -n demo get deployment demo-api
kubectl -n demo get pods -l app=demo-api
kubectl -n demo get service demo-api
kubectl -n demo get endpointslice -l kubernetes.io/service-name=demo-api
kubectl -n demo port-forward svc/demo-api 9090:8080
~~~

Trong terminal thứ hai:

~~~bash
curl -fsS http://127.0.0.1:9090/actuator/prometheus
~~~

Port-forward chỉ kiểm tra endpoint có metric; nó không cấu hình collector. Khi có hai Pod, cần đảm bảo collector thu thập **từng Pod/endpoint riêng**; nếu chỉ lấy metric từ địa chỉ Service được cân bằng tải mà không discovery từng Pod, dữ liệu Counter từ các replica có thể bị trộn sai.

## 6. Cấu hình target discovery và scrape

### 6.1. ServiceMonitor và PodMonitor

Trong hệ sinh thái **Prometheus Operator**, ServiceMonitor chọn Service và endpoint theo nhãn, còn PodMonitor chọn Pod. Tuy nhiên, **không phải mọi tích hợp Managed Service for Prometheus đều tự động đọc hai CRD này**. Cần xác nhận collector của ACK hiện tại có hỗ trợ CRD, cơ chế selector và namespace tương ứng.

Nếu đã có CRD ServiceMonitor và collector được cấu hình đọc CRD, ví dụ:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: demo-api
  namespace: monitoring
  labels:
    observability: demo
spec:
  namespaceSelector:
    matchNames:
      - demo
  selector:
    matchLabels:
      app: demo-api
  endpoints:
    - port: http-metrics
      path: /actuator/prometheus
      interval: 30s
      scrapeTimeout: 10s
~~~

Trước khi áp dụng:

1. CRD **servicemonitors.monitoring.coreos.com** phải tồn tại; nếu không, Kubernetes sẽ từ chối manifest.
2. Namespace **monitoring** phải tồn tại hoặc phải đổi metadata.namespace sang namespace được collector theo dõi.
3. **ServiceMonitor selector** phía collector phải chấp nhận label **observability=demo**.
4. Collector phải được phép discovery trong namespace **demo**, có kết nối đến Pod/Service trên cổng 8080.
5. Không có rule scrape khác đang thu thập trùng toàn bộ các target trên.

Nhãn **job**, **instance**, **namespace**, **cluster** của series sau scrape phụ thuộc cấu hình discovery và relabel; hãy xem dữ liệu thực tế trước khi viết query. Nếu collector được quản lý dùng giao diện cấu hình khác, hãy thiết lập tương đương: namespace, Service/Pod selector, metrics path, port, interval, timeout và bảo mật. Không cần tự cài một Prometheus Operator mới chỉ để dùng được ví dụ này.

### 6.2. Scrape không đồng nghĩa push

Prometheus thường dùng cơ chế pull phù hợp với Deployment chạy lâu. Một số ứng dụng job ngắn, pipeline OpenTelemetry hoặc collector chuyên dụng có thể dùng cơ chế gửi khác khi kiến trúc hỗ trợ. Không nên buộc mọi Pod liên tục đẩy metric vào Pushgateway: cách đó dễ giữ lại chuỗi của Pod đã bị xóa và làm mất khả năng theo dõi target scrape.

Nếu kết hợp OpenTelemetry Collector với collector Prometheus, phải xác định pipeline và tránh ghi trùng bộ metric vào backend.

## 7. Thực hành PromQL với metric Kubernetes

Trước khi áp dụng các truy vấn, mở nơi khám phá metric và kiểm tra **tên**, **labels**, **kiểu metric** và khoảng thời gian có dữ liệu thực. Các mẫu dưới đây dùng metric thường gặp; nếu môi trường không xuất tên hoặc label tương ứng, điều chỉnh theo exporter đang cài.

### 7.1. Collector có scrape target thành công không?

~~~promql
up
~~~

Thông thường **up=1** nghĩa là lần scrape cuối thành công, **up=0** nghĩa là target đã được phát hiện nhưng scrape thất bại. Nếu target **chưa được phát hiện**, có thể không có chuỗi up; không nên coi việc không có up=0 là bằng chứng hệ thống tốt.

Nếu collector gắn label namespace:

~~~promql
up{namespace="demo"}
~~~

Không phải mọi cấu hình đều cung cấp namespace trên series up. Nếu kết quả trống, kiểm tra labels thay vì kết luận Pod lỗi.

### 7.2. CPU Pod theo số core sử dụng

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo", container!="", image!=""
  }[5m])
)
~~~

Kết quả thường biểu diễn **CPU core** trung bình trong cửa sổ 5 phút; 0,5 gần bằng nửa CPU core. CPU usage khác với throttling. Nếu exporter không phát nhãn image hoặc cấu trúc container khác, cần điều chỉnh bộ lọc để không vô tình bỏ toàn bộ series.

### 7.3. Working set memory theo Pod

~~~promql
sum by (pod) (
  container_memory_working_set_bytes{
    namespace="demo", container!="", image!=""
  }
)
~~~

Working set không nhất thiết bằng RSS hoặc toàn bộ bộ nhớ Node. Khi điều tra OOM, đối chiếu memory limit, trạng thái kết thúc container và các thời điểm đột biến, không chỉ nhìn một giá trị tức thời.

### 7.4. Restart container trong một giờ

~~~promql
sum by (pod) (
  increase(
    kube_pod_container_status_restarts_total{namespace="demo"}[1h]
  )
)
~~~

increase() dùng phép nội suy theo khoảng thời gian nên kết quả có thể là số thập phân, dù sự kiện restart thực tế là rời rạc. Không suy ra lỗi nếu một Pod vừa được rollout có thêm một lần restart do hoạt động bảo trì theo kế hoạch; cần xem event và log.

### 7.5. Replica mong muốn và khả dụng

~~~promql
kube_deployment_spec_replicas{
  namespace="demo", deployment="demo-api"
}
~~~

~~~promql
kube_deployment_status_replicas_available{
  namespace="demo", deployment="demo-api"
}
~~~

Nếu available thấp hơn desired kéo dài, cần điều tra readiness, image pull, scheduling, quota, resource requests và lỗi container. Khi deployment cố ý scale về 0, cần xử lý trường hợp desired=0 trong biểu thức tỷ lệ để tránh chia cho 0 và cảnh báo sai.

### 7.6. Request rate của ứng dụng

Nếu Micrometer đã phát metric HTTP và collector gắn label **service=demo-api**, truy vấn:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    service="demo-api"
  }[5m])
)
~~~

Đơn vị là **request/second**. Nếu collector dùng nhãn khác, ví dụ job, hãy thay bộ lọc. Không bỏ bộ lọc service khi cluster chạy nhiều ứng dụng, vì tổng request sẽ bị gộp lẫn.

### 7.7. p95 độ trễ HTTP từ classic histogram

Nếu metric histogram **http_server_requests_seconds_bucket** có tồn tại và là classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      service="demo-api"
    }[5m])
  )
)
~~~

Kết quả thường là **giây**. Cách gom **sum by (le)** tính phân phối trên toàn service. Muốn phân tích theo route, bổ sung label route đã chuẩn hóa vào grouping khi nó thực sự tồn tại. Không cộng trực tiếp quantile p95 của từng Pod rồi chia trung bình. Với native histogram hoặc summary, cấu trúc truy vấn sẽ khác, cần xem loại dữ liệu thực tế.

### 7.8. Tỷ lệ lỗi HTTP 5xx

Giả định metric có label status là mã HTTP:

~~~promql
sum(rate(http_server_requests_seconds_count{
  service="demo-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    service="demo-api"
  }[5m])), 1e-9
)
~~~

Kết quả là tỷ lệ 0–1 khi có lưu lượng. Nếu không có request, việc chống chia cho 0 chỉ giúp biểu thức tính được; **không có lưu lượng không đồng nghĩa lỗi 0% hoặc dịch vụ chắc chắn khỏe**. Dashboard và alert nên xử lý riêng tình huống lưu lượng bằng 0.

## 8. Dashboard và cảnh báo có ý nghĩa vận hành

Một dashboard hữu ích cho nhóm trực vận hành nên trả lời lần lượt: **Người dùng có bị ảnh hưởng không?**, **workload nào?**, **tài nguyên hay dependency nào là nguyên nhân?**

| Dashboard | Panel quan trọng | Mục tiêu |
| --- | --- | --- |
| Tổng quan cluster | Node readiness, CPU/memory, Pod Pending | Phát hiện thiếu năng lực hạ tầng |
| Workload | desired/available replicas, restart, OOM, throttling | Xác định Deployment bất ổn |
| Ứng dụng | request rate, lỗi 5xx, p50/p95/p99, queue | Xác định chất lượng phục vụ |
| Dependency | database connections, cache errors, timeout | Tìm nguyên nhân phía sau |
| Pipeline metric | scrape target, up, ingestion rate, cardinality | Đảm bảo hệ thống giám sát đáng tin |

CPU cao một mình chưa chứng minh lỗi người dùng; HTTP 500 tăng khi CPU thấp vẫn đáng ưu tiên. Chọn cảnh báo ưu tiên cao cho tỷ lệ lỗi và độ trễ vi phạm SLO, còn restart và thiếu replica hỗ trợ điều tra nguyên nhân.

### 8.1. Ví dụ alert rule theo định dạng Prometheus

Nếu hệ thống hỗ trợ Prometheus rule syntax, có thể xây một nhóm quy tắc như sau:

~~~yaml
groups:
  - name: demo-kubernetes
    rules:
      - alert: DemoPodRestarts
        expr: |
          sum by (namespace, pod) (
            increase(
              kube_pod_container_status_restarts_total{
                namespace="demo"
              }[15m]
            )
          ) > 3
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Pod {{ $labels.pod }} khởi động lại liên tục"

      - alert: DemoDeploymentReplicaShortage
        expr: |
          kube_deployment_status_replicas_available{
            namespace="demo",deployment="demo-api"
          }
          <
          kube_deployment_spec_replicas{
            namespace="demo",deployment="demo-api"
          }
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment demo-api thiếu replica khả dụng"
~~~

Đây là cú pháp minh họa. Cách khai báo, kích hoạt, nhãn, routing và template annotation trên Managed Service for Prometheus có thể khác theo tính năng alerting đang dùng. **for: 5m** đòi hỏi điều kiện liên tục đúng trong khoảng thời gian đó để giảm nhiễu, nhưng làm tăng độ trễ cảnh báo. Với lỗi nghiêm trọng, cần chọn ngưỡng và thời gian phù hợp nhu cầu khôi phục.

### 8.2. SLO và quản lý cảnh báo

Ví dụ một API đơn hàng đặt mục tiêu minh họa **99,9% yêu cầu hợp lệ thành công** và **p95 dưới 500 ms** trong giờ cao điểm. Cần định nghĩa rõ cửa sổ thời gian, mẫu số, lỗi phía client/server, mức lưu lượng tối thiểu và phạm vi service. Cảnh báo dựa trên cả cửa sổ ngắn và dài có thể giúp phát hiện sự cố nhanh mà không quá nhạy với dao động.

Mọi alert quan trọng nên có **severity**, người nhận, đường dẫn dashboard liên quan, runbook, cách xác nhận đã khôi phục và cách giảm nhiễu trong maintenance. Thiết lập riêng cảnh báo **missing metrics**: lỗi collector không được hiểu là ứng dụng khỏe mạnh.

## 9. Khi không thấy metric: kiểm tra theo từng tầng

~~~mermaid
flowchart TD
    Q["PromQL không có dữ liệu"] --> A{"Exporter/ứng dụng\ncó trả metrics?"}
    A -->|Không| A1["Kiểm tra process, cổng,\nđường dẫn và quyền truy cập"]
    A -->|Có| B{"Collector có\nphát hiện target?"}
    B -->|Không| B1["Kiểm tra selector, namespace,\nCRD và quyền discovery"]
    B -->|Có| C{"Scrape thành công?"}
    C -->|Không| C1["Kiểm tra Service, EndpointSlice,\nNetworkPolicy, TLS, timeout"]
    C -->|Có| D{"Metric có trong backend?"}
    D -->|Không| D1["Kiểm tra relabel/drop,\ningestion, quota, remote write"]
    D -->|Có| E["Kiểm tra tên metric, labels,\ntime range và dashboard query"]
~~~

| Hiện tượng | Nguyên nhân khả dĩ | Việc cần kiểm tra |
| --- | --- | --- |
| Không thấy series up cho service | Target chưa được discovery hoặc dữ liệu chưa tới backend | Target list, selector, namespace, scrape config |
| up=0 | Endpoint sai, timeout, TLS, NetworkPolicy, 401/403/404 | Scrape error, port, path, reachability từ collector |
| up=1 nhưng thiếu metric ứng dụng | Metric chưa phát sinh, bị drop hoặc tên khác | Nội dung endpoint, relabeling, SDK version |
| Dashboard trống | Lọc sai nhãn, cluster, vùng hoặc khoảng thời gian | Query không filter, danh sách labels, đồng hồ |
| Dữ liệu sai khi scale replica | Scrape vào Service load-balanced thay vì mỗi Pod | Danh sách target thực, label instance/pod |
| Số series tăng đột biến | Nhãn động, thêm exporter/bucket hoặc duplicate scrape | Thống kê cardinality và cấu hình target |
| Alert không firing | Rule không nạp, thiếu dữ liệu, for chưa đủ, route lỗi | Trạng thái rule, pending/firing, notification |

Với NetworkPolicy, phải kiểm tra luồng kết nối **từ Pod collector tới endpoint metric của Pod/Service**, không chỉ từ laptop qua port-forward. Với TLS hoặc authentication, dùng secret và cơ chế cấp quyền theo hướng dẫn chính thức; không commit token vào file manifest.

Nên kiểm tra cả hoạt động của collector: scrape failures, hàng đợi, trạng thái gửi mẫu và lỗi backend. Nếu chính đường quan sát bị hỏng, sự vắng mặt của dữ liệu không nói lên tình trạng ứng dụng.

## 10. Cardinality, chi phí và độ tin cậy dữ liệu

### 10.1. Chi phí của nhãn động

Mỗi tổ hợp labels tạo một time series riêng. Một metric có 4 phương thức HTTP, 5 nhóm status và 50 route có thể tạo tối đa:

~~~text
4 × 5 × 50 = 1.000 chuỗi
~~~

Con số chưa tính Pod, instance hoặc bucket histogram. Nếu thêm **user_id** có 100.000 giá trị, cardinality tiềm năng tăng rất mạnh. Các nhãn chứa email, số đơn hàng, URL đầy đủ, session token, IP client hoặc trace ID vừa gây chi phí cao vừa có thể làm lộ dữ liệu nhạy cảm.

Nhãn nên giữ các chiều ổn định và có ích khi tổng hợp, như **cluster, namespace, service, HTTP method, status class, route template**. Thay route động dạng **/orders/12345** bằng template **/orders/{id}** trong nhãn; giữ request_id và trace_id ở log/trace được kiểm soát.

### 10.2. Ước lượng lượng mẫu mỗi ngày

Nếu có **10.000 series hoạt động** và interval **30 giây**, ước lượng lý thuyết:

~~~text
Scrape/ngày = 86.400 / 30 = 2.880
Samples/ngày ≈ 10.000 × 2.880 = 28.800.000
~~~

Công thức này giả định mỗi series có một mẫu ở mọi chu kỳ. Thực tế thay đổi theo target churn, mẫu stale, exporter lỗi, relabeling, native histogram và pipeline thu thập. **Không dùng con số mẫu làm hóa đơn chính thức**: kiểm tra bảng giá Alibaba Cloud theo region/gói, retention, số mẫu, storage, traffic và các khoản có thể phát sinh.

Nếu đổi interval từ 30 giây sang 15 giây ở cùng tập series, số lần scrape gần như tăng gấp đôi. Việc lấy mẫu dày hơn có lợi cho phát hiện biến động nhanh nhưng cũng tăng overhead và có thể tăng phí. Cần căn cứ SLO và mức độ thay đổi của metric.

### 10.3. Biện pháp kiểm soát

1. Thu thập có chủ đích: chỉ bật exporter và namespace thực sự cần giám sát.
2. Tránh nhãn động và dữ liệu định danh; dùng route template thay URL đầy đủ.
3. Chọn bucket histogram phù hợp yêu cầu độ chính xác thay vì tạo quá nhiều bucket.
4. Chọn scrape interval, retention dựa trên nhu cầu vận hành thực tế.
5. Tránh nhiều collector hoặc nhiều rule cùng scrape một target.
6. Kiểm tra target relabeling và metric relabeling; cấu hình drop nhầm có thể làm mất toàn bộ metric.
7. Theo dõi số series, samples ingested, scrape failures và chi phí theo team/namespace nếu có cơ chế phân bổ.

### 10.4. Phân biệt metric, log và trace

Metric cho biết **mức độ và xu hướng**: p95 tăng trong 10 phút, lỗi 5xx tăng 4 lần, replica thiếu. Nhưng để biết request nào chậm và câu SQL nào gây nghẽn, cần đối chiếu **trace** và **log**.

Một luồng điều tra:

1. Dùng PromQL xác định khoảng thời gian và service có lỗi.
2. Xem dashboard theo Pod, version, namespace, route để khoanh vùng.
3. Dùng trace ứng dụng (nếu đã instrument) để tìm span chậm.
4. Dùng log có cấu trúc (chẳng hạn qua **Simple Log Service - SLS** nếu đã triển khai) và Kubernetes events để tìm lỗi, OOMKilled, rollout.
5. Kiểm tra lại các metric sau khi khắc phục để xác nhận phục hồi.

Alibaba Cloud có những dịch vụ quan sát khác như **ARMS** và **SLS**; tích hợp cụ thể giữa metric, tracing và logging phụ thuộc cấu hình đã triển khai. Không mặc định mọi dashboard đều tự nối đến trace nếu thiếu instrumentation và cơ chế correlation.

## 11. Bài thực hành trên ACK

**Tình huống:** dịch vụ **demo-api** có hai replica, cần phát hiện Pod restart, thiếu replica, lỗi HTTP 5xx và p95 HTTP vượt ngưỡng.

### Bước 1. Chuẩn bị

Chọn cluster và region có quyền thao tác, namespace **demo**, image ứng dụng hợp lệ, phương thức truy cập Managed Service for Prometheus. Ghi lại mục tiêu chất lượng phục vụ và phạm vi thử nghiệm. Không dùng cluster sản xuất để gây lỗi thử nghiệm.

### Bước 2. Xác nhận metric Kubernetes

Bật tích hợp phù hợp trên ACK. Kiểm tra trong backend Prometheus có metric trạng thái workload từ kube-state-metrics và metric tài nguyên container nếu nguồn tương ứng được thu thập. Ghi lại nhãn cluster, namespace, pod thực tế.

### Bước 3. Xác nhận metric ứng dụng

Bật Actuator Prometheus, triển khai Deployment/Service, kiểm tra endpoint qua port-forward. Chọn cơ chế scrape phù hợp với collector (ServiceMonitor khi được hỗ trợ, hoặc cấu hình discovery của dịch vụ). Xác nhận target có trạng thái scrape thành công.

### Bước 4. Lập dashboard và alert

Tạo panel request rate, error rate, p95 latency, desired/available replicas, Pod CPU/memory và restart. Đặt rule với thời gian xác nhận rõ ràng, định tuyến đến kênh cảnh báo được phép.

### Bước 5. Mô phỏng tình huống

Trong lab được phép, tạo traffic tới endpoint thử nghiệm hoặc giảm replica có kiểm soát. Quan sát metric thay đổi, rule chuyển pending/firing nếu đủ điều kiện và trạng thái trở lại bình thường sau khi khôi phục.

### Bước 6. Bàn giao bằng chứng

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| Endpoint metric | Response của /actuator/prometheus và mẫu metric |
| Discovery | Danh sách target và trạng thái scrape thành công |
| Cluster/workload | Metric CPU, memory, restart, replica theo cấu hình đã bật |
| Ứng dụng | Request rate, error rate, latency thay đổi khi có tải |
| Alert | Tên rule, ngưỡng, for, trạng thái và kênh nhận |
| Chi phí | Target count, interval, ước lượng samples/ngày và nhận xét cardinality |

**Tự đánh giá:** Vì sao endpoint metric trả HTTP 200 nhưng backend Prometheus vẫn không có dữ liệu? Vì sao số replica khả dụng đáng tin hơn chỉ xem Pod Running? Vì sao rate() thường phù hợp hơn giá trị Counter thô? Khi p95 tăng mà CPU thấp, nên xem trace, database và queue metric thế nào?

## 12. Checklist vận hành

- [ ] Collector và Managed Service for Prometheus được liên kết đúng ACK cluster/region, có mẫu metric mới.
- [ ] Đã phân biệt metric của Node, kube-state-metrics, container và ứng dụng.
- [ ] Endpoint metric nội bộ được bảo vệ, không lộ credential hoặc dữ liệu nhạy cảm qua labels.
- [ ] Mỗi target cần thiết được scrape đúng cách, không trùng lặp giữa collector.
- [ ] Tên metric, đơn vị và label schema đã được thống nhất trong dashboard/alert.
- [ ] Dashboard có request rate, error rate, latency, workload health và resource saturation.
- [ ] Cảnh báo có ngưỡng, thời gian xác nhận, kênh nhận và runbook.
- [ ] Có theo dõi scrape failures, missing data và trạng thái pipeline metric.
- [ ] Đã ước lượng sample volume, retention và đối chiếu chi phí thực tế.
- [ ] Mỗi lần rollout, đổi collector hoặc SDK đã kiểm tra lại discovery và PromQL.

**Kết luận:** Managed Service for Prometheus cung cấp nền tảng lưu trữ và truy vấn metric trên Alibaba Cloud; chất lượng giám sát phụ thuộc vào cách instrument ứng dụng, phát hiện target, thiết kế nhãn, xây dashboard và tổ chức cảnh báo. Khi kết hợp metric Kubernetes với log, trace và vận hành ACK, nhóm có thể phát hiện tác động đến người dùng sớm hơn và xác định nguyên nhân sự cố có hệ thống.
