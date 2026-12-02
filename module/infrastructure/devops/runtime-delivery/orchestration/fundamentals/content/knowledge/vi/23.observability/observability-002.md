# Liên kết tín hiệu theo ứng dụng, workload, nút và phiên bản

## Vì sao cần liên kết tín hiệu ở nhiều lớp?

Một dịch vụ chạy trên Kubernetes đi qua nhiều lớp: request đến ứng dụng, ứng dụng chạy trong container của Pod, Pod được đặt trên node, và các controller của cluster duy trì trạng thái mong muốn. Khi độ trễ tăng hoặc request thất bại, chỉ nhìn dashboard CPU của node hoặc log của ứng dụng thường chưa đủ để tìm nguyên nhân.

Ví dụ, API có p95 latency tăng sau một lần phát hành. Có thể code mới tạo truy vấn database chậm; một nhóm Pod bị giới hạn CPU; node đang chịu memory pressure; DNS hoặc network có vấn đề; hoặc scheduler đặt Pod mới lên một nhóm node khác. Nếu metrics, logs, traces và sự kiện Kubernetes không dùng chung ngữ cảnh định danh, người vận hành khó nối các dấu hiệu thành một chuỗi nguyên nhân.

Quan sát hệ thống (observability) là khả năng suy ra trạng thái bên trong từ dữ liệu mà hệ thống phát ra. Trong môi trường điều phối container, cần liên kết tín hiệu ở các lớp:

- **Ứng dụng và dịch vụ:** request rate, lỗi, độ trễ, queue, kết nối database và trace của một request.
- **Workload Kubernetes:** Deployment, StatefulSet, Job, Pod, container, rollout, restart và trạng thái Ready.
- **Node và hạ tầng:** CPU, memory, disk, network, pressure condition và tình trạng kubelet/runtime.
- **Phiên bản phát hành:** image version/digest, release ID, commit và thời điểm rollout.
- **Control plane:** scheduler, controller, API server, admission và các event liên quan.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần thiết kế cách gắn định danh nhất quán cho telemetry, thu thập tín hiệu ở các lớp khác nhau và lần theo một sự cố từ biểu hiện ở ứng dụng đến workload, node hoặc phiên bản gây ra vấn đề.

## Bốn loại tín hiệu thường dùng

Một nền tảng quan sát thường kết hợp metrics, logs, traces và events. Mỗi loại trả lời một câu hỏi khác nhau.

| Tín hiệu | Trả lời câu hỏi | Ví dụ trong Kubernetes |
| --- | --- | --- |
| Metrics | Điều gì đang tăng, giảm hoặc vượt ngưỡng theo thời gian? | Request rate, p95 latency, CPU usage, memory working set, Pod restart count |
| Logs | Một tiến trình đã ghi nhận điều gì tại một thời điểm? | Exception, lỗi kết nối database, thông báo ứng dụng khởi động, container log |
| Traces | Một request đi qua những dịch vụ và thao tác nào? | Gateway → API → database, thời gian từng span và dependency chậm |
| Events | Kubernetes đã thực hiện hoặc ghi nhận sự kiện gì? | FailedScheduling, BackOff, Pulled, Killing, ScalingReplicaSet |

Có thể bổ sung **profiles** để xem nơi CPU hoặc memory được tiêu thụ trong tiến trình. Profile giúp tìm hàm tốn CPU hoặc cấp phát bộ nhớ nhiều, nhưng cần công cụ và chính sách thu thập riêng.

### Metrics: đo xu hướng và mức độ ảnh hưởng

Metrics là các phép đo có timestamp được tổng hợp theo thời gian. Những chỉ số ứng dụng thường quan tâm gồm bốn tín hiệu vàng:

- **Traffic:** số request hoặc message xử lý mỗi giây.
- **Errors:** tỷ lệ request thất bại, lỗi theo mã hoặc loại exception.
- **Latency:** thời gian xử lý, thường theo percentile như p50, p95 và p99.
- **Saturation:** mức độ bão hòa của tài nguyên hoặc hàng đợi, chẳng hạn CPU throttling, memory pressure, connection pool và queue depth.

Ở lớp Kubernetes, metrics bổ sung trạng thái desired/current replicas, số Pod Ready, restart, Pending, CPU/memory usage, node capacity và PVC usage. Khi xem một chỉ số, cần biết nó là usage, request, limit hay capacity. Ví dụ CPU usage thấp hơn limit không có nghĩa Pod không bị throttling; quota và CPU request cũng ảnh hưởng cách scheduler đặt Pod.

Metrics giúp nhận biết sự cố và so sánh theo thời gian. Tuy nhiên, một metric tổng hợp thường không cho biết request cụ thể nào gây ra độ trễ; cần drill down sang logs và traces.

### Logs: ghi lại sự kiện và ngữ cảnh lỗi

Logs mô tả điều xảy ra trong tiến trình. Ứng dụng nên phát log có cấu trúc, thường là JSON, thay vì chỉ ghi câu văn tự do. Các trường chung giúp truy vấn xuyên hệ thống:

- timestamp và severity;
- service name, service version và environment;
- cluster, namespace, Pod, container và node;
- trace ID, span ID và request ID nếu có;
- operation hoặc route đã chuẩn hóa;
- error type, error message đã loại bỏ dữ liệu nhạy cảm.

Container runtime thường ghi stdout/stderr và kubelet quản lý log file trên node theo chính sách rotation. Lệnh kubectl logs đọc log container thông qua node; hệ thống log tập trung thường dùng agent hoặc collector trên node để chuyển log đến backend. Không nên dựa vào file log bên trong container như kho lưu trữ lâu dài vì Pod có thể bị thay thế và log cục bộ có thể bị xoay vòng hoặc mất.

### Traces: theo dõi đường đi của request

Distributed trace biểu diễn một request qua nhiều service hoặc component bằng các span có quan hệ cha/con. Mỗi trace có trace ID; mỗi span có span ID. Nếu ứng dụng truyền trace context qua HTTP headers hoặc message metadata, người vận hành có thể mở trace và thấy thao tác nào chiếm thời gian.

Ví dụ một request đặt hàng:

~~~text
Trace: POST /orders
  gateway.receive_request       12 ms
  order-api.validate_order      18 ms
  inventory.reserve_stock      240 ms
    inventory-db.query         218 ms
  payment.authorize             95 ms
  order-api.write_order         32 ms
Total                           397 ms
~~~

Trace cho thấy phần lớn thời gian nằm ở truy vấn database trong inventory service. Metrics có thể cho biết p95 của inventory tăng; log có thể giải thích câu truy vấn timeout; trace liên kết các thao tác trong đúng request đó.

Không phải mọi request đều cần lưu trace đầy đủ. Sampling giúp kiểm soát chi phí, nhưng phải giữ đủ mẫu cho lỗi, latency cao và các luồng quan trọng. Tail-based sampling có thể chọn trace sau khi đã quan sát toàn bộ span; head-based sampling quyết định sớm ở đầu request và tiết kiệm tài nguyên hơn.

### Events: hiểu thay đổi ở control plane

Kubernetes Events ghi nhận những việc như scheduler không tìm được node, image pull thất bại, probe không thành công, volume mount lỗi hoặc controller thay đổi số replica. Events có thời hạn lưu giữ và mức chi tiết phụ thuộc cấu hình cluster; chúng không thay thế logs hoặc audit logs.

Có thể xem event theo namespace và thời gian:

~~~bash
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
kubectl describe node <node-name>
kubectl rollout history deployment/<name> -n <namespace>
~~~

Khi điều tra, ghép timestamp của event với metrics và logs. Ví dụ, Pod restart cùng thời điểm node báo MemoryPressure có thể gợi ý thiếu bộ nhớ ở node; nhưng cần kiểm tra exit reason và container status để xác định có phải OOMKilled hay không.

## Định danh chung để liên kết các lớp

Liên kết tín hiệu bắt đầu từ một bộ thuộc tính (attributes/labels) nhất quán. Cần phân biệt định danh của dịch vụ, workload, instance và hạ tầng.

| Thuộc tính | Ví dụ | Dùng để |
| --- | --- | --- |
| cluster | prod-ap-southeast-1 | Phân biệt các Kubernetes cluster |
| namespace | commerce-prod | Phân vùng môi trường và quyền sở hữu |
| workload kind/name | Deployment/order-api | Xác định controller quản lý Pod |
| service.name | order-api | Nhận diện service ở mức ứng dụng |
| service.namespace | commerce | Nhóm dịch vụ theo miền ứng dụng |
| deployment.environment.name | production | Phân biệt dev, staging và production |
| service.version | 3.2.0 | So sánh các phiên bản ứng dụng |
| Pod name / UID | order-api-7c8d... | Drill down đến instance cụ thể |
| container.name | api | Phân biệt container trong Pod |
| node.name | worker-07 | Liên hệ workload với node |
| image digest | sha256:... | Xác định chính xác image đã chạy |

OpenTelemetry có semantic conventions cho resource attributes như service.name, service.version, deployment.environment.name và các thuộc tính Kubernetes như k8s.cluster.name, k8s.namespace.name, k8s.pod.name, k8s.node.name. Tên và trạng thái ổn định của semantic conventions có thể thay đổi theo phiên bản thư viện; nên chốt phiên bản conventions và chuẩn hóa trong pipeline telemetry.

### Phân biệt service, workload và instance

Một service có thể được triển khai bởi một Deployment, một StatefulSet hoặc nhiều workload khác nhau. Một Deployment có thể tạo nhiều ReplicaSet qua các lần rollout. Mỗi Pod là một instance tạm thời; tên và UID thay đổi khi Pod bị thay thế. Node là nơi Pod được chạy, không phải danh tính của ứng dụng.

Vì vậy, không nên dùng Pod name làm định danh service. Cấu trúc quan hệ hữu ích là:

~~~text
cluster
  └── namespace
       └── workload (kind + name)
            └── Pod (name + UID)
                 ├── container
                 └── node

service.name + service.version
  └── gắn với workload và các Pod instance phục vụ service
~~~

Khi Pod bị thay thế, service.name và workload name vẫn ổn định; Pod UID giúp phân biệt instance cũ và mới. Khi một service có nhiều workload, thêm thuộc tính workload.kind và workload.name để truy ra controller cụ thể.

### Định danh phiên bản cần bất biến

Tag image như latest không đủ để điều tra một lần phát hành vì tag có thể trỏ đến nội dung khác nhau theo thời gian. Nên dùng tag version rõ ràng và lưu image digest thực tế. Có thể ghi release ID hoặc commit SHA vào annotation/label và telemetry resource.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce-prod
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/version: "3.2.0"
    platform.example.com/team: commerce
  annotations:
    platform.example.com/release-id: "rel-2026-12-02.4"
    platform.example.com/git-revision: "a1b2c3d4"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
        app.kubernetes.io/version: "3.2.0"
        platform.example.com/team: commerce
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:3.2.0
~~~

Ví dụ dùng version và release ID giả định. Pipeline nên thay các giá trị bằng dữ liệu thực từ build và phát hành. Với truy vết chính xác, thu thập imageID/digest từ trạng thái container thay vì chỉ dựa vào image tag trong spec. Git revision thường phù hợp với logs/traces hoặc metadata phát hành; không nên đưa mọi commit SHA vào label của metric có lưu lượng lớn nếu điều đó tạo quá nhiều chuỗi thời gian.

## Thiết kế pipeline telemetry cho Kubernetes

Một kiến trúc điển hình thu thập dữ liệu từ ứng dụng, node và Kubernetes API, sau đó làm giàu metadata và chuyển đến các backend tương ứng.

~~~mermaid
flowchart LR
    App[Application instrumentation] --> OTEL[OpenTelemetry Collector]
    Pod[Container stdout/stderr] --> Agent[Node log agent]
    Kubelet[Kubelet / cAdvisor] --> Prom[Prometheus]
    KSM[kube-state-metrics] --> Prom
    Node[Node exporter] --> Prom
    Events[Kubernetes Events] --> Agent
    Agent --> Logs[Log backend]
    OTEL --> Metrics[Metrics backend]
    OTEL --> Traces[Trace backend]
    Prom --> Dash[Dashboards and alerts]
    Metrics --> Dash
    Logs --> Dash
    Traces --> Dash
~~~

Các thành phần thường gặp:

- **Application instrumentation:** thư viện metrics và tracing trong ứng dụng, ví dụ OpenTelemetry SDK.
- **OpenTelemetry Collector:** nhận OTLP, xử lý batch, enrich metadata và export telemetry.
- **Prometheus:** scrape metrics từ ứng dụng và exporter; có thể dùng remote write đến hệ thống lưu trữ dài hạn.
- **kube-state-metrics:** chuyển trạng thái object Kubernetes thành metrics, ví dụ desired replicas, ready replicas, Pod phase và container restart.
- **Node exporter:** cung cấp metrics hệ điều hành như CPU, memory, filesystem và network.
- **Kubelet/cAdvisor metrics:** cung cấp một số phép đo tài nguyên container.
- **Log agent:** thu thập stdout/stderr và Kubernetes metadata từ node.
- **Trace backend:** lưu và truy vấn distributed traces.
- **Dashboard/alerting:** kết hợp tín hiệu để xem tình trạng service, workload, node và release.

Các thành phần này là ví dụ kiến trúc, không phải mặc định có sẵn trong mọi cluster. Cần kiểm tra quyền truy cập API, endpoint metrics, cấu hình kubelet, CNI và chính sách bảo mật trước khi triển khai.

### Làm giàu metadata Kubernetes

Collector có thể bổ sung namespace, Pod, node, container và label từ Kubernetes API bằng processor như k8sattributes. Việc làm giàu metadata giúp log hoặc trace nhận diện được Pod instance ngay cả khi ứng dụng không tự biết tên node.

Một cấu hình rút gọn minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.node.name
        - k8s.deployment.name
  resource/cluster:
    attributes:
      - key: k8s.cluster.name
        value: prod-ap-southeast-1
        action: upsert
  batch: {}

exporters:
  otlp:
    endpoint: telemetry-backend.example.com:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [k8sattributes, resource/cluster, batch]
      exporters: [otlp]
~~~

Đây là cấu hình minh họa rút gọn; endpoint, chứng chỉ TLS, discovery, namespace scope và cấu hình export phải được điều chỉnh theo môi trường. Ví dụ đặt tên cluster bằng resource processor theo cấu hình riêng của cluster; cần thay giá trị này ở từng môi trường. Collector chạy trong Kubernetes cần ServiceAccount cùng RBAC chỉ đọc các metadata cần thiết. Không cấp quyền cluster-admin chỉ để enrich telemetry. Nếu collector không xác định được Pod từ IP hoặc connection context, cần cấu hình resource detection hoặc truyền metadata từ instrumentation theo cách phù hợp.

### Chuẩn hóa metadata giữa các nguồn

Một nguồn metrics có thể dùng label namespace, nguồn khác dùng k8s_namespace_name; dashboard khi đó khó join dữ liệu. Hãy quy định tên thuộc tính chuẩn và ánh xạ ở collector hoặc ingestion pipeline.

Ví dụ quy ước:

| Khái niệm | Tên chuẩn đề xuất | Nguồn |
| --- | --- | --- |
| Cluster | k8s.cluster.name | Collector/resource detection |
| Namespace | k8s.namespace.name | Kubernetes metadata |
| Workload | workload.kind, workload.name | Enrichment hoặc labels có kiểm soát |
| Service | service.name | Application instrumentation |
| Environment | deployment.environment.name | Deployment config/resource |
| Version | service.version | Build metadata |
| Pod | k8s.pod.name, k8s.pod.uid | Kubernetes metadata |
| Node | k8s.node.name | Kubernetes metadata |
| Image | container.image.name, container.image.tag, container.image.id | Container runtime metadata |

Không phải backend nào cũng hỗ trợ join trực tiếp giữa metric, log và trace. Chuẩn hóa thuộc tính ngay khi thu thập giúp truy vấn, dashboard và alert có cùng ngữ nghĩa.

## Metrics ở lớp ứng dụng, workload và node

Một dashboard hữu ích nên đi từ tín hiệu tác động đến người dùng xuống các lớp kỹ thuật.

### Ứng dụng và service

Các metric cơ bản:

- request count theo service, route đã chuẩn hóa, status class và version;
- request duration histogram;
- error count/rate;
- số request đang xử lý;
- queue depth và tuổi message cũ nhất;
- database pool usage, query duration và lỗi kết nối;
- số lần retry và timeout tới dependency.

Route cần dùng template như /orders/{id}, không dùng URL thô có order ID. URL động làm tăng cardinality và có thể lộ dữ liệu nhạy cảm.

Ví dụ truy vấn PromQL cho tỷ lệ request lỗi 5xx:

~~~promql
sum(rate(http_server_requests_total{service="order-api",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_total{service="order-api"}[5m]))
~~~

Tên metric và label phụ thuộc instrumentation; ví dụ giả định metric http_server_requests_total có các label service và status. Cần thay bằng tên thực tế của hệ thống.

p95 latency theo service và version, nếu ứng dụng phát histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, version) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Nếu dùng OpenTelemetry histogram và Prometheus translation, tên metric hoặc label có thể khác. Kiểm tra metric exposition trước khi sao chép truy vấn vào dashboard.

### Workload và Pod

Các metric từ kube-state-metrics giúp so sánh trạng thái mong muốn với trạng thái thực:

- Deployment desired replicas và available/ready replicas;
- StatefulSet ready replicas và current replicas;
- số Pod theo phase;
- số lần restart container;
- trạng thái Job và thời gian hoạt động;
- số lần HPA scale và current/desired replicas;
- PVC pending, bound và dung lượng yêu cầu.

Ví dụ xem số lần container restart trong 15 phút:

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

Ví dụ này hữu ích để drill down, nhưng label Pod có thể tạo nhiều chuỗi thời gian. Dashboard tổng quan nên nhóm theo namespace, workload và container; chỉ mở rộng đến Pod khi điều tra.

Có thể so sánh desired replicas với available replicas để phát hiện workload thiếu capacity. Tên metric cụ thể phụ thuộc kube-state-metrics version và loại controller đang theo dõi.

### Node và container runtime

Node-level metrics giúp xác định workload có đang bị ảnh hưởng bởi hạ tầng hay không:

- CPU usage theo mode, load và CPU throttling;
- memory available, working set, page faults và pressure;
- filesystem usage, inode và disk latency;
- network throughput, drops và errors;
- kubelet/runtime health;
- Node Ready condition và taint;
- pod capacity, allocatable và tài nguyên đã được request.

Ví dụ CPU busy trên node từ node exporter:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Ví dụ container memory working set:

~~~promql
sum by (namespace, pod, container) (
  container_memory_working_set_bytes{container!=""}
)
~~~

Không nên chỉ nhìn CPU usage để kết luận node quá tải. Hãy đối chiếu CPU throttling, requests/limits, scheduler events và mức độ cạnh tranh của các Pod trên node. Tương tự, memory working set cao cần được so với limit và node available memory; OOMKilled có thể do container chạm limit ngay cả khi node vẫn còn bộ nhớ.

## Logs và traces có thể mở từ cùng một ngữ cảnh

Để chuyển từ dashboard sang log hoặc trace, dữ liệu cần chia sẻ các thuộc tính tương quan. Một log JSON có thể có cấu trúc:

~~~json
{
  "timestamp": "2026-12-02T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database query timed out",
  "service.name": "order-api",
  "service.version": "3.2.0",
  "deployment.environment.name": "production",
  "k8s.cluster.name": "prod-ap-southeast-1",
  "k8s.namespace.name": "commerce-prod",
  "k8s.pod.name": "order-api-7c8d9f6b8d-k2m4p",
  "k8s.container.name": "api",
  "k8s.node.name": "worker-07",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error.type": "QueryTimeout"
}
~~~

Giá trị là dữ liệu giả lập. Không ghi password, token, cookie, nội dung thanh toán hoặc dữ liệu cá nhân nhạy cảm vào log. Request ID có thể giúp tìm log trong một hệ thống, nhưng trace ID giúp liên kết các span giữa nhiều dịch vụ.

Khi xem trace, nên có các thuộc tính:

- service.name và service.version;
- namespace, Pod và node;
- HTTP method và route đã chuẩn hóa;
- status code hoặc error type;
- dependency/service đích;
- database system và operation đã được chuẩn hóa;
- release ID hoặc deployment metadata khi cần so sánh phiên bản.

Không đưa raw SQL có tham số nhạy cảm, query string chứa token hoặc payload người dùng vào span attributes. Chỉ ghi thông tin đủ để xác định loại thao tác và vị trí chậm.

### Trace context qua HTTP và message queue

Với HTTP, các service nên tiếp nhận và truyền tiếp W3C Trace Context headers (traceparent và tracestate) qua client/server instrumentation. Với message broker, producer cần gắn context vào message metadata và consumer khôi phục context khi xử lý. Nếu một worker tạo trace mới mà không liên kết với message gốc, đường đi của tác vụ sẽ bị đứt.

Một trace có thể kéo dài qua nhiều dịch vụ và thời gian. Với tác vụ bất đồng bộ, có thể dùng span link khi quan hệ không phù hợp với cây cha/con đơn giản, ví dụ một batch xử lý nhiều message độc lập.

### Exemplar nối metric với trace

Histogram metrics cho biết phân phối latency. Một exemplar có thể gắn một mẫu quan sát với trace ID, giúp người vận hành mở trace đại diện từ biểu đồ latency. Exemplar không thay thế metric label và thường được lưu theo khả năng của client/backend.

Cách này giúp tránh thêm trace ID vào mọi metric time series, vốn sẽ làm cardinality tăng cực lớn. Dùng exemplar hoặc link từ dashboard là cách phù hợp hơn để drill down từ metric sang trace.

## Liên kết workload với node

Khi dashboard service cho thấy chỉ một phần replica bị lỗi, cần xem Pod đó được đặt trên node nào. Pod có thể bị ảnh hưởng bởi:

- Node NotReady hoặc mất heartbeat;
- CPU contention hoặc throttling;
- memory pressure và eviction;
- disk pressure hoặc filesystem đầy;
- CNI, DNS hoặc network path trên node;
- kubelet/container runtime lỗi;
- volume attach/mount chậm hoặc lỗi.

Một dashboard theo node nên hiển thị danh sách Pod đang chạy, namespace, workload, CPU/memory request, usage và restart. Một dashboard theo Pod nên cho phép mở thông tin node, image digest, events, logs và trace liên quan.

Có thể bắt đầu điều tra bằng:

~~~bash
kubectl get pods -n commerce-prod -o wide
kubectl describe pod <pod-name> -n commerce-prod
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Nếu tất cả Pod của một service trên cùng node gặp lỗi, node hoặc network path là hướng kiểm tra đáng ưu tiên. Nếu chỉ một version trên nhiều node bị lỗi, thay đổi ứng dụng hoặc cấu hình release có thể liên quan hơn. Đây là giả thuyết điều tra; cần xác nhận bằng thời gian, log, trace và event.

## Liên kết phiên bản với thay đổi chất lượng dịch vụ

Mọi dashboard service nên cho biết phiên bản nào đang chạy và khi nào phiên bản đó được triển khai. Khi latency hoặc error rate thay đổi, có thể so sánh trước và sau release hoặc giữa hai version đang chạy song song.

Các thông tin nên thu thập:

- service.version từ build metadata;
- image tag và image digest;
- release ID;
- commit SHA;
- deployment start time hoặc rollout revision;
- môi trường, cluster và namespace;
- kết quả canary hoặc rollout status.

Không dùng một label có giá trị mới cho từng request, user hoặc trace. Version có thể dùng làm chiều phân tích nếu số phiên bản đồng thời được kiểm soát; commit SHA và release ID có thể phù hợp hơn với logs/traces hoặc metadata triển khai để tránh cardinality không cần thiết.

Ví dụ truy vấn error rate theo version:

~~~promql
sum by (version) (
  rate(http_server_requests_total{service="order-api",status=~"5.."}[5m])
)
/
sum by (version) (
  rate(http_server_requests_total{service="order-api"}[5m])
)
~~~

Nếu chỉ version 3.2.0 có error rate cao sau rollout, cần drill down vào traces/logs của version đó, kiểm tra Pod template, image digest và các node đang chạy phiên bản mới. Nếu mọi version cùng lỗi, nguyên nhân có thể nằm ở dependency hoặc hạ tầng dùng chung.

### Canary và so sánh trước/sau

Khi rollout canary, dashboard cần tách traffic và SLO theo version hoặc deployment cohort. So sánh p95 latency, error ratio, saturation và business success rate giữa canary và stable. Cần bảo đảm hai nhóm nhận tải đủ tương đương; nếu canary chỉ nhận loại request nặng hơn, so sánh thô có thể gây kết luận sai.

Không chỉ dựa vào CPU để quyết định rollback. Một version có CPU thấp nhưng lỗi nghiệp vụ tăng vẫn là release xấu. Kết hợp tín hiệu kỹ thuật với metric nghiệp vụ như tỷ lệ đơn hàng thành công hoặc message xử lý thành công.

## Cardinality: giữ khả năng truy vấn và chi phí trong tầm kiểm soát

Mỗi tổ hợp label của metric tạo một time series. Nếu thêm các giá trị thay đổi liên tục như user ID, request ID, trace ID, URL đầy đủ, session ID hoặc commit SHA vào metrics, số chuỗi thời gian có thể tăng rất nhanh.

Nguyên tắc chọn chiều dữ liệu:

- **Metrics:** dùng các chiều có tập giá trị hữu hạn và ổn định như service, environment, namespace, workload, status class và version đang hoạt động.
- **Logs:** có thể chứa Pod UID, request ID, trace ID và release ID để điều tra; vẫn cần giới hạn kích thước và loại bỏ dữ liệu nhạy cảm.
- **Traces:** dùng trace/span IDs vốn được thiết kế cho định danh từng request; sampling và retention kiểm soát chi phí.
- **Events:** dùng object reference, reason, namespace và timestamp để tìm sự kiện liên quan.

Pod name có thể hữu ích cho metric drilldown nhưng số Pod thay đổi liên tục làm series churn. Với metric tổng quan, ưu tiên nhóm theo workload và namespace. Khi cần tìm Pod bất thường, dùng dashboard filter hoặc truy vấn logs/traces để lấy instance cụ thể.

Cần theo dõi số active series, ingestion rate, dropped samples, log volume, trace sampling và dung lượng retention. Khi cardinality tăng đột biến, xác định label mới nào tạo ra nhiều giá trị và loại bỏ hoặc chuyển nó sang logs/traces.

## Dashboard theo cấp độ để đi từ triệu chứng đến nguyên nhân

Một hệ thống quan sát dễ dùng nên có các dashboard liên kết theo cùng biến lọc cluster, namespace, service và version.

### Dashboard cluster và node

Hiển thị:

- số node Ready và NotReady;
- CPU, memory, disk, network và pressure condition;
- allocatable so với requests/limits;
- Pod Pending, eviction và scheduling latency;
- kubelet/runtime health;
- PVC và storage health.

Mục tiêu là nhận ra sự cố có phạm vi toàn cluster, node pool hoặc một node.

### Dashboard namespace và workload

Hiển thị:

- desired/available/ready replicas;
- Pod phase, restart count và reason;
- CPU/memory usage so với requests/limits;
- HPA current/desired replicas;
- Job/CronJob success, failure và duration;
- NetworkPolicy, PVC và rollout status;
- top workload theo tài nguyên.

Mục tiêu là xác định controller hoặc workload nào không đạt trạng thái mong muốn và Pod nào chịu ảnh hưởng.

### Dashboard service và version

Hiển thị:

- traffic, error rate, latency percentiles và saturation;
- business success rate;
- dependency latency và error;
- queue depth, retry và timeout;
- phân tách theo version/release;
- link từ metric sang trace và log;
- thời điểm rollout và annotation release.

Mục tiêu là xác định ảnh hưởng đến người dùng, phiên bản liên quan và dependency gây chậm.

Không nên nhồi mọi metric vào một dashboard duy nhất. Các dashboard nên có cùng bộ filter và link điều hướng để người vận hành đi từ cluster đến workload, rồi đến service và trace.

## Cảnh báo dựa trên tác động và quan hệ tín hiệu

Alert tốt nên phát hiện ảnh hưởng cần hành động, tránh cảnh báo cho mọi thay đổi nhỏ. Một số ví dụ:

- Service error ratio vượt ngưỡng trong một cửa sổ đủ dài.
- p95 latency vượt SLO trong khi traffic đủ lớn.
- Deployment không đạt available replicas trong thời gian rollout.
- Container restart liên tục hoặc Pod bị OOMKilled.
- Node NotReady, MemoryPressure hoặc DiskPressure.
- PVC sắp đầy hoặc không thể mount.
- Queue age tăng và worker throughput giảm.
- HPA chạm maxReplicas trong khi request latency hoặc queue depth tiếp tục tăng.

Alert nên có owner, severity, runbook, dashboard link và nhãn service/namespace/cluster. Cảnh báo hạ tầng chỉ nên page khi có tác động hoặc nguy cơ rõ; ví dụ CPU node cao trong vài giây nhưng không ảnh hưởng workload có thể chỉ cần ghi nhận.

Dùng SLO để ưu tiên cảnh báo theo error budget. Một lỗi đơn lẻ hoặc Pod restart đã tự phục hồi có thể không cần page; nhưng tỷ lệ request thất bại kéo dài và nhiều replica mất Ready cần được xử lý ngay.

## Quy trình điều tra một sự cố xuyên nhiều lớp

Giả sử người dùng báo API order chậm sau một lần phát hành. Có thể điều tra theo trình tự:

1. **Xác nhận tác động:** xem traffic, error ratio, p95/p99 và business success rate theo service.
2. **Khoanh vùng phiên bản:** so sánh stable và version mới, đối chiếu thời điểm rollout.
3. **Mở trace chậm:** tìm span có thời gian lớn, dependency đích và error type.
4. **Đọc log tương quan:** lọc theo trace ID, service version, Pod và thời gian.
5. **Kiểm tra workload:** xem Pod Ready, restart, CPU throttling, memory, HPA và rollout events.
6. **Kiểm tra node:** đối chiếu Pod với node, pressure condition, filesystem, network và kubelet.
7. **Kiểm tra dependency:** xem latency/error của database, cache, broker hoặc dịch vụ bên ngoài.
8. **Xác minh giả thuyết:** dùng truy vấn, event hoặc thử nghiệm có kiểm soát để chứng minh nguyên nhân.
9. **Khôi phục và theo dõi:** rollback hoặc sửa cấu hình theo quy trình; theo dõi các tín hiệu đến khi ổn định.
10. **Ghi nhận bài học:** liên kết timeline, release ID, trace, dashboard và hành động khắc phục trong incident review.

Bảng dưới đây gợi ý cách ghép các tín hiệu:

| Triệu chứng | Metrics cần xem | Logs/traces/events cần xem | Hướng điều tra |
| --- | --- | --- | --- |
| p95 tăng ở một version | Latency theo service/version | Trace span chậm, log lỗi của version | Thay đổi code, config hoặc dependency call |
| Pod restart tăng trên một node | Restart, memory, CPU throttling, node pressure | Previous container log, OOMKilled, kubelet events | Node, resource limit hoặc lỗi tiến trình |
| Pod Pending sau rollout | Pending count, allocatable, quota | FailedScheduling event, PVC event | Capacity, taint, affinity, quota hoặc storage |
| Error tăng trên mọi version | Error rate theo service và dependency | Trace đến dependency, logs timeout | Database, network, DNS hoặc dịch vụ dùng chung |
| Queue age tăng nhưng API khỏe | Queue depth/age, worker throughput | Consumer logs, message traces, Job events | Worker capacity, poison message hoặc broker |
| Chỉ Pod trên một node lỗi | Metrics theo node và Pod | Kubelet/CNI events, logs của Pod | Node-local issue hoặc network path |

## Thực hành: nối một request với Pod, node và release

Giả sử service order-api chạy 3 replicas trên cluster production. Sau khi phát hành version 3.2.0, p95 latency tăng từ 180 ms lên 650 ms.

Thực hành:

1. Mở dashboard service và lọc service.name=order-api, environment=production.
2. So sánh request rate, error ratio và latency theo service.version.
3. Xác định version 3.2.0 có p95 cao hơn version trước hay không.
4. Mở một trace chậm của version mới và tìm span database hoặc service dependency chiếm thời gian.
5. Từ trace, mở log theo trace ID; xác nhận Pod, namespace và node đã được gắn vào resource attributes.
6. Từ Pod name, xem Deployment, image digest, restart count, events và resource usage.
7. So sánh các Pod của version mới trên nhiều node để xác định lỗi theo version hay theo node.
8. Kiểm tra metrics database, connection pool, NetworkPolicy và event liên quan.
9. Đưa ra giả thuyết có bằng chứng; nếu cần rollback, thực hiện theo quy trình phát hành và tiếp tục theo dõi.
10. Ghi incident timeline cùng release ID, trace ID đã được làm sạch dữ liệu nhạy cảm và dashboard liên quan.

Tiêu chí hoàn tất:

- Một request trace có thể truy ra service và version.
- Log có trace ID/span ID và metadata Kubernetes phù hợp.
- Pod có thể liên kết với workload và node.
- Dashboard phân biệt được version cũ và mới.
- Có thể xác định tín hiệu ứng dụng, workload hoặc node thay đổi cùng thời điểm.
- Có thể lưu lại timeline và bằng chứng để người khác tái hiện quá trình điều tra.

## Nguyên tắc vận hành

- Chuẩn hóa resource attributes cho cluster, namespace, workload, Pod, container, node, service, environment và version.
- Giữ service identity ổn định qua các lần thay Pod; dùng Pod UID để phân biệt instance.
- Gắn release ID, version và image digest để liên hệ telemetry với lần phát hành.
- Kết hợp metrics, logs, traces và Kubernetes events; mỗi loại tín hiệu trả lời một câu hỏi khác nhau.
- Truyền trace context qua HTTP và message broker để không đứt luồng request.
- Dùng exemplars hoặc dashboard links để chuyển từ metric sang trace thay vì đưa trace ID vào metric labels.
- Giới hạn cardinality và loại bỏ dữ liệu nhạy cảm trước khi gửi telemetry.
- Xây dashboard theo cluster/node, namespace/workload và service/version với các bộ lọc thống nhất.
- Cảnh báo theo tác động đến SLO, có owner và runbook.
- Đối chiếu thời gian giữa release, metrics, logs, traces và events khi điều tra.

Quan sát Kubernetes có hiệu quả khi tín hiệu ở ứng dụng, workload, node và phiên bản phát hành được gắn với cùng một ngữ cảnh. Metrics cho biết điều gì đang thay đổi; logs ghi lại sự kiện; traces chỉ ra đường đi và điểm chậm; events cho biết control plane đã làm gì. Khi định danh nhất quán, dashboard có thể dẫn người vận hành từ ảnh hưởng đến người dùng xuống Pod, node, dependency và release liên quan, giúp chẩn đoán nhanh hơn và có bằng chứng rõ ràng.
