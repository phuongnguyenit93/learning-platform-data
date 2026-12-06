# Cổng endpoint, đường dẫn metric và xác thực khi scrape workload

## Mục tiêu bài học

Một ứng dụng chạy trong Kubernetes trả về metrics tại `http://<pod-ip>:9404/internal/metrics`, còn Service khai báo `port: 9100` và `targetPort: metrics`. Bạn tạo `ServiceMonitor` với `endpoints.port: "9404"` nhưng Prometheus không thấy target; đổi thành `port: metrics` thì target được phát hiện nhưng báo `404 Not Found`. Sau khi sửa `path`, nó lại báo `401 Unauthorized`. Cuối cùng, đổi sang HTTPS và nhận lỗi `x509: certificate is valid for ...`. Các lỗi này thuộc **bốn lớp khác nhau**: tìm endpoint, chọn cổng, xây URL và chứng thực/kiểm tra TLS.

Bài học thuộc chương **Kubernetes** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong bối cảnh vận hành Prometheus từ scrape, service discovery/relabeling và thiết kế nhãn tới PromQL, recording/alerting rules, TSDB, Grafana và quản trị cardinality, bài đi sâu vào **làm sao Prometheus thật sự tới đúng endpoint metrics của một workload**, dù chạy bằng cấu hình scrape thuần, `ServiceMonitor` hay `PodMonitor`.

Sau khi học, bạn sẽ:

1. Xác định đủ bốn thành phần của HTTP scrape: `scheme://host:port/path`, timeout, headers và identity của target.
2. Phân biệt **container port**, **Service port**, **targetPort**, **EndpointSlice port** và **NodePort**, biết cổng nào được dùng trong từng cơ chế discovery.
3. Thiết kế `Service` và `ServiceMonitor` đúng named port, nhãn và namespace; tránh lỗi “không có target” vì selectors không khớp.
4. Thiết kế `PodMonitor` khi muốn scrape Pods trực tiếp, không cần Service; phân biệt `port`/`portNumber` với cách chọn `ServiceMonitor.endpoints.port`.
5. Dùng `kubernetes_sd_configs` với `role: pod` hoặc `role: endpointslice`, hiểu `__address__`, `__metrics_path__`, `__scheme__`, nhãn `__meta_kubernetes_*` và target relabeling.
6. Cấu hình `metrics_path`, `scheme`, `params` và `scrape_interval`/`scrape_timeout` cho workload không dùng URL mặc định `/metrics`.
7. Triển khai **Bearer token**, **Basic Auth**, **OAuth2** hoặc **mTLS** bằng file/Secret phù hợp; phân biệt token truy cập **Kubernetes API** với credentials gọi **workload metrics endpoint**.
8. Hiểu cách xác minh chứng chỉ HTTPS và vì sao `insecure_skip_verify: true` không phải phương án production hợp lệ.
9. Phân tích sự khác nhau giữa `401`, `403`, `404`, `503`, `connection refused`, `timeout`, `x509` và **target không được discovered**.
10. Dùng Prometheus Targets/Service Discovery UI, API, `kubectl` và `promtool check config` để chứng minh từng lớp hoạt động.
11. Thiết kế quyền RBAC/NetworkPolicy tối thiểu, hạn chế lộ token metrics và nguy cơ scrape nhầm endpoints nhạy cảm.
12. Làm lab, bài tập và runbook để rollout có kiểm chứng, không phải thử thay cổng hoặc tắt TLS một cách ngẫu nhiên.

> **Phạm vi & phiên bản:** Các ví dụ dựa trên tài liệu chính thức Prometheus, Kubernetes và Prometheus Operator. Một số trường CRD như `PodMonitor.podMetricsEndpoints.portNumber` phụ thuộc phiên bản Operator/CRD đã cài; `ServiceMonitor.endpoints.port` là **tên Service port**; `PodMonitor.podMetricsEndpoints.port` là **tên Pod port**. Các URL, Secret names, namespaces và phiên bản minh họa không được coi là tài nguyên production có thật. Hãy đối chiếu CRD đang chạy với `kubectl explain` và kiểm tra quyền trước khi triển khai.

## 1. Scrape workload trong Kubernetes thực chất là một HTTP request

### 1.1. Bốn thành phần bắt buộc của URL

Một target Prometheus có URL:

```text
http://10.42.1.25:9404/internal/metrics
└─┬─┘ └───┬───┘ └┬─┘ └──────┬──────┘
scheme      host    port      path
```

Mỗi thành phần phải đúng:

- **Scheme:** `http` hoặc `https`; không đồng nghĩa với việc Service là `ClusterIP` hay `LoadBalancer`.
- **Host:** địa chỉ Pod IP, Service DNS, EndpointSlice address hoặc proxy phù hợp với loại discovery.
- **Port:** TCP port **đang lắng nghe** trong workload/sidecar; không được suy từ tên ứng dụng.
- **Path:** route HTTP thực mà ứng dụng export metrics, có thể là `/metrics`, `/actuator/prometheus`, `/internal/metrics` hoặc một path do team định nghĩa.

Ngoài URL, request có thể cần **Authorization header, Basic Auth, OAuth2 token, client certificate, CA trust và TLS SNI**. Target “UP” chỉ khi Prometheus lấy được response metrics hợp lệ với giới hạn scrape; HTTP `200` nhưng nội dung không theo định dạng Prometheus/OpenMetrics vẫn có thể làm scrape thất bại.

### 1.2. Hai con đường triển khai phổ biến

```mermaid
flowchart TB
  A["Ứng dụng Pod: :9404/internal/metrics"] --> B["Pod port name: metrics"]
  B --> C["Service: port 9100 → targetPort metrics"]
  C --> D["ServiceMonitor: endpoints.port=metrics"]
  B --> E["PodMonitor: podMetricsEndpoints.port=metrics"]
  D --> F["Prometheus Operator sinh scrape_config"]
  E --> F
  F --> G["Prometheus HTTP scraper"]
  G --> A
```

Nếu không dùng Operator, Prometheus có thể dùng `kubernetes_sd_configs` và `relabel_configs` trực tiếp. Cả hai cách cuối cùng đều tạo **một danh sách target URLs** cho HTTP scraper.

### 1.3. Không nhầm discovery thành khả năng truy cập

Target có trong Prometheus Targets UI nghĩa là **discovery và relabeling đã tạo ra một scrape target**. Nó **không chứng minh**:

- Container thật sự lắng nghe TCP port.
- Service có đúng EndpointSlice/backing Pods.
- NetworkPolicy/firewall cho phép Prometheus Pod kết nối.
- URL path đúng hoặc trả nội dung hợp lệ.
- Token/cert của Prometheus có quyền đọc metrics.
- TLS certificate phù hợp với địa chỉ DNS/SNI.

Phân lớp debug:

```text
Không target         → selectors / discovery / RBAC / target relabeling
Target DOWN, TCP fail → Pod listener / port / EndpointSlice / NetworkPolicy
Target DOWN, HTTP 404 → metrics path
Target DOWN, 401/403  → authentication / authorization
Target DOWN, x509     → TLS trust / hostname / certificate
Target DOWN, parse    → metrics payload / protocol / content type
Target UP             → endpoint đã scrape thành công ở lần gần nhất
```

### 1.4. Thử từ đâu?

`kubectl port-forward` từ laptop không có nghĩa **Prometheus Pod** có thể truy cập cùng endpoint. Port-forward chạy qua đường API server và các lớp proxy/kubelet; còn scrape thật đi **từ mạng của Prometheus** tới Pod IP hoặc Service DNS. Chỉ kiểm chứng end-to-end khi probe từ **cùng namespace/network policy context** hoặc một nơi có điều kiện mạng tương đương Prometheus.

## 2. Từ container port tới Service port và EndpointSlice port

### 2.1. Workload minh họa xuyên suốt bài

Ứng dụng `payments-api` được giả định:

| Thành phần | Giá trị minh họa | Vai trò |
|---|---|---|
| Namespace | `apps` | Địa chỉ tài nguyên Kubernetes |
| Pod label | `app: payments-api` | Service/PodMonitor selector |
| App port | `8080`, tên `http` | API nghiệp vụ |
| Metrics port | `9404`, tên `metrics` | HTTP exporter riêng |
| Metrics path | `/internal/metrics` | Không phải mặc định `/metrics` |
| Service name | `payments-api-metrics` | Nhóm Pod endpoints |
| Service port | `9100`, tên `metrics` | Port phía Service |
| Service targetPort | `metrics` | Ánh xạ tới container port tên metrics → 9404 |

### 2.2. Deployment/Pod khai báo cổng metrics

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: app
          image: example.invalid/payments-api:validated-version
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
            - name: metrics
              containerPort: 9404
              protocol: TCP
```

**Quan trọng:** `containerPort: 9404` là metadata khai báo; nó **không tự làm ứng dụng lắng nghe 9404**. Runtime/process trong container phải thật sự bind đúng interface và TCP port. Nếu ứng dụng chỉ bind `127.0.0.1:9404` bên trong Pod, scraper ở Pod khác không thể kết nối qua **Pod IP:9404**. Thường cần listener `0.0.0.0:9404` hoặc interface được phép, kèm hạn chế truy cập mạng thích hợp.

Image chỉ là placeholder: manifest không dùng trực tiếp để deploy. Nếu thực hành, dùng image có exporter thật và xác minh port bằng tài liệu image.

### 2.3. Service ánh xạ named port

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api-metrics
  namespace: apps
  labels:
    app: payments-api
    monitoring: enabled
spec:
  type: ClusterIP
  selector:
    app: payments-api
  ports:
    - name: metrics
      port: 9100
      targetPort: metrics
      protocol: TCP
```

Ý nghĩa:

```text
Service DNS:
  payments-api-metrics.apps.svc.cluster.local:9100
                    │
                    ▼ Service.port → Service.targetPort
EndpointSlice:
  10.42.1.25:9404  (Pod 1, port name metrics)
  10.42.2.19:9404  (Pod 2, port name metrics)
                    │
                    ▼
Workload /internal/metrics
```

`port: 9100` là **cổng Service**. `targetPort: metrics` tham chiếu **named container port**, ở đây `9404`. Với một Service tạo nhiều endpoints, bộ điều khiển Kubernetes quản lý `EndpointSlice` tương ứng các Pods phù hợp.

### 2.4. Vì sao có ba con số nhưng không nhất thiết có ba listeners?

| Khai báo | Có bind socket trong Pod không? | Được dùng trong trường hợp nào? |
|---|---|---|
| `containerPort: 9404` | **Không tự bind**; app phải listen | Metadata giúp tools/Service/PodMonitor nhận diện |
| `Service.spec.ports[].port: 9100` | Không tạo app listener mới trong Pod | Clients gọi ClusterIP/DNS Service trên port 9100 |
| `Service.spec.ports[].targetPort: metrics` | Tham chiếu Pod named port 9404 | Kube-proxy/traffic layer route tới workload |
| `EndpointSlice.ports[].port: 9404` | Trỏ tới backend port trên Pod | Service discovery theo endpointslice |
| `nodePort` (nếu NodePort) | Cổng tiếp nhận trên Node | Không phải mặc định dùng cho pod-level metrics scrape |

Khi scrape **Pod IP hoặc EndpointSlice target**, bạn thường thấy `:9404`. Khi scrape **Service DNS trực tiếp**, bạn thường dùng `:9100`. Khi dùng **ServiceMonitor**, `endpoints[].port` là chuỗi `metrics` — **không phải** `"9100"` hoặc `"9404"`.

### 2.5. Nếu đặt nhầm tên port?

```yaml
# Sai ý định: đây là tên Service port, không phải số.
endpoints:
  - port: "9404"
```

Trong Service mẫu, `spec.ports[0].name` là `metrics`, nên Operator không thể chọn port tên `9404`. Kết quả thường là **không tạo target phù hợp**, không phải HTTP 404. Phải sửa:

```yaml
endpoints:
  - port: metrics
```

### 2.6. Nhiều container, nhiều ports

Một Pod có thể có sidecar exporter riêng:

```text
Pod payments:
  container app:       :8080 /api
  container exporter:  :9404 /metrics
```

Port `metrics` là của **exporter sidecar**. Nếu chỉ scrape cổng `http` 8080, path `/metrics` có thể 404 dù exporter vẫn chạy. Với `role: pod`, mỗi declared container port có thể tạo một target discovery khác nhau; cần `keep` đúng `__meta_kubernetes_pod_container_port_name="metrics"`.

## 3. Chọn mô hình scrape: ServiceMonitor, PodMonitor hay scrape thuần?

### 3.1. Bảng quyết định

| Cách | Đối tượng discovery | Chọn port | Khi nên dùng |
|---|---|---|---|
| `ServiceMonitor` | Services chọn bởi labels rồi endpoints của Service | **Tên Service port** `endpoints[].port` | Ứng dụng có Service ổn định, Prometheus Operator quản lý |
| `PodMonitor` | Pods chọn trực tiếp bằng labels | **Tên Pod/container port** `podMetricsEndpoints[].port` hoặc `portNumber` được hỗ trợ | Workload có port metrics riêng nhưng không muốn tạo Service |
| Prometheus `kubernetes_sd_configs role: pod` | Pods/containers | Metadata `__meta_kubernetes_pod_container_port_*` hoặc target relabeling | Quản lý scrape config trực tiếp, cần logic linh hoạt |
| `role: endpointslice` | EndpointSlices của Services | EndpointSlice backend port + metadata | Muốn scrape từng backend Service, hướng SD mới cho Kubernetes |
| `role: service` | Service DNS/port | Service port | Scrape địa chỉ Service load-balanced; **không** đại diện từng Pod |
| `static_configs` | Host:port cố định | Host:port khai trong config | Lab hoặc trường hợp đặc thù; Pod IP biến động nên không tối ưu lâu dài |

### 3.2. ServiceMonitor không được chọn bằng label của Pod

Khi dùng `ServiceMonitor.spec.selector.matchLabels`, đối tượng được chọn là **Service metadata labels**. Sau đó Service `spec.selector` mới chọn các **Pods**. Hai selector nằm ở **hai lớp khác nhau**.

```text
Prometheus CR selects ServiceMonitor CR
         │
         ▼
ServiceMonitor.spec.selector selects Service metadata labels
         │
         ▼
Service.spec.selector selects Pod labels
         │
         ▼
EndpointSlice enumerates Pod IP + backend port
         │
         ▼
Prometheus targets
```

Đặt nhãn `monitoring: enabled` **chỉ trên Pod** mà không có trên Service sẽ khiến ServiceMonitor selector không match Service, dù Service vẫn route traffic chính xác.

### 3.3. PodMonitor trực tiếp chọn Pod labels

`PodMonitor.spec.selector` chọn Pods. Không cần Service object; nhưng `PodMonitor.podMetricsEndpoints[].port` cần tham chiếu **tên port khai trong Pod spec** (hoặc `portNumber` nếu Operator/CRD hỗ trợ). Nếu Pod không khai port phù hợp, Operator có thể không sinh target cho endpoint đó.

### 3.4. Không cần NodePort/LoadBalancer cho metrics nội bộ

Nếu Prometheus chạy trong cluster và có mạng tới Pod/Service, **ClusterIP và pod/endpoints discovery là đủ**. Mở metrics bằng `NodePort`/`LoadBalancer` ra mạng ngoài chỉ để scrape là tăng bề mặt tấn công không cần thiết. Đặc biệt tránh publicize metrics chứa hostnames, labels tenant hoặc thông tin nội bộ.

## 4. Cấu hình `ServiceMonitor` đúng cổng, path và namespace

### 4.1. Manifest `ServiceMonitor` cho workload mẫu

Giả sử Prometheus Operator đã được triển khai, `Service` chạy ở namespace `apps` và bạn đặt `ServiceMonitor` ở namespace `monitoring`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-api
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      monitoring: enabled
      app: payments-api
  endpoints:
    - port: metrics
      path: /internal/metrics
      scheme: http
      interval: 15s
      scrapeTimeout: 10s
```

**Chuỗi match phải đúng cả ba lớp**:

1. Prometheus CR **chọn ServiceMonitor object** có `metadata.labels.team=payments` trong namespace `monitoring`.
2. ServiceMonitor `spec.namespaceSelector.matchNames=[apps]` **chọn namespace chứa Service**.
3. ServiceMonitor `spec.selector.matchLabels` **chọn Service metadata labels** `monitoring: enabled` và `app: payments-api`.

Khi match, `endpoints.port: metrics` tìm `Service.spec.ports[].name="metrics"`; Service ánh xạ tới Pod container port `9404`. Đường scrape cuối cùng ở từng endpoint là `http://<pod-ip>:9404/internal/metrics` (với nguồn target discovery được Operator sinh phù hợp).

### 4.2. `spec.endpoints[].port` tuyệt đối không phải số port phía Pod

Trong ServiceMonitor:

```yaml
# Đúng với Service ở ví dụ:
endpoints:
  - port: metrics
```

Trong Service:

```yaml
ports:
  - name: metrics
    port: 9100
    targetPort: metrics
```

Trong Pod:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

Tham chiếu theo **tên** sẽ chịu được trường hợp số cổng Pod đổi từ 9404 sang 9405, miễn Service `targetPort: metrics` vẫn trỏ đúng tên Pod port và app đã đổi listener phù hợp.

### 4.3. `ServiceMonitor.endpoints.targetPort` không đồng nghĩa với `Service.targetPort`

Prometheus Operator API có field legacy `ServiceMonitor.spec.endpoints[].targetPort`, có thể chọn **container port name/number** từ Pod metadata trong một số mô hình. Nó **khác** `Service.spec.ports[].targetPort` của Kubernetes Service.

- `ServiceMonitor.endpoints.port`: **tên của Service port**, được khuyến nghị cho Service-backed targets.
- `ServiceMonitor.endpoints.targetPort`: dựa trên Pod container port metadata, **không hoạt động** với endpoints không được Pod backing; có thể gây “no targets” nếu số cổng listener không được khai trong Pod.
- `Service.spec.ports[].targetPort`: backend port mà Service traffic được chuyển đến.

Với workload đã có Service, lựa chọn dễ hiểu nhất là **ServiceMonitor `port: metrics`** và giữ tên Service port nhất quán. Tránh copy `targetPort: 9404` vào ServiceMonitor chỉ vì số cổng thực là 9404 nếu không có lý do và không kiểm chứng đúng CRD.

### 4.4. Một Service có hai ports: cần chọn đúng

```yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: http
    - name: metrics
      port: 9100
      targetPort: metrics
```

Nếu `endpoints.port: http`, Prometheus có thể thử `<pod-ip>:8080/internal/metrics` và nhận `404` hoặc `401` tùy app. Nếu `endpoints.port: metrics`, nó thử `<pod-ip>:9404/internal/metrics`. Không dùng `Service.spec.ports[0]` theo thứ tự mảng để suy cổng metrics.

### 4.5. Mở rộng cho hai metrics endpoints

Một workload có một metrics endpoint của app và một endpoint sidecar:

```yaml
spec:
  endpoints:
    - port: metrics
      path: /internal/metrics
      interval: 15s
    - port: envoy-metrics
      path: /stats/prometheus
      interval: 30s
```

Cần khai cả hai **Service ports** và backend listeners tương ứng. Kiểm tra series uniqueness: đừng để hai endpoints xuất cùng metric name và cùng label set nếu bạn định lưu thành hai time series khác nhau. Mặc định Operator thường tạo các `job`/`endpoint`/`instance` labels phù hợp, nhưng cần nhìn final labels, không đoán.

### 4.6. Prometheus CR chọn chính `ServiceMonitor` như thế nào?

Một phần spec Prometheus CR minh họa:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceAccountName: prometheus
  serviceMonitorSelector:
    matchLabels:
      team: payments
  # Bỏ serviceMonitorNamespaceSelector: chỉ tìm monitors trong
  # namespace của Prometheus CR theo CRD thông dụng.
  # Các trường khác (resources, replicas, storage...) bỏ qua ở ví dụ.
```

Ở đây `serviceMonitorSelector` match **metadata.labels của ServiceMonitor**, không match Service labels. Nếu ServiceMonitor thiếu `team: payments` hoặc Prometheus Helm chart chọn label `release: monitoring-stack` thay vì `team`, monitor có thể **không được nạp vào generated config**.

**Điều kiện triển khai:** Một số Helm charts/Operator setups có selector defaults khác nhau, và `nil` vs `{}` trong một số selectors có ý nghĩa khác nhau; kiểm tra **CR spec đã render** và tài liệu version. Khi chọn monitors ở namespace khác Prometheus, cần cấu hình `serviceMonitorNamespaceSelector` đúng selector namespace, không nhầm với `ServiceMonitor.spec.namespaceSelector`.

### 4.7. Hai loại namespace selector rất dễ nhầm

```text
Prometheus.spec.serviceMonitorNamespaceSelector
    │
    └── Chọn namespace CÓ CÁC ServiceMonitor objects.

ServiceMonitor.spec.namespaceSelector
    │
    └── Chọn namespace CÓ CÁC Service objects được scrape.
```

Ví dụ Prometheus và ServiceMonitor cùng ở `monitoring` nhưng Service ở `apps`: thường không cần selector đa namespace **ở Prometheus CR** để thấy ServiceMonitor; cần `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` để thấy **Service bên apps**. Operator có thể bị cấu hình `ignoreNamespaceSelectors` hoặc policy khác giới hạn chọn tài nguyên cross-namespace; xác minh quyền và config hiệu lực.

### 4.8. Nếu có ServiceMonitor nhưng không xuất hiện trong Targets UI

Đi theo thứ tự:

1. `kubectl -n monitoring get servicemonitor payments-api -o yaml` — CR có tồn tại và `labels.team` đúng không?
2. `kubectl -n monitoring get prometheus platform -o yaml` — `serviceMonitorSelector`/namespace selector có chọn CR không?
3. `kubectl -n apps get service payments-api-metrics -o yaml` — Service metadata labels có match monitor selector không?
4. `kubectl -n apps get endpointslice -l kubernetes.io/service-name=payments-api-metrics` — có backend addresses và named port không?
5. Kiểm tra generated Prometheus config và **Service Discovery UI**, kể cả dropped targets nếu có.
6. Chỉ khi target xuất hiện mới xem HTTP `401`/`404`/`x509`.

Không sửa token/CA để “chữa” một ServiceMonitor chưa từng được Operator chọn — đây là lỗi discovery, không phải scrape HTTP.

## 5. `PodMonitor` — scrape Pods trực tiếp theo declared port

### 5.1. Khi nào phù hợp?

Một exporter/sidecar có `containerPort: 9404` nhưng không có Service riêng, hoặc bạn muốn chọn Pods theo labels mà không phụ thuộc Service selector. `PodMonitor` có thể chọn Pods trực tiếp; nó vẫn cần endpoint có thể kết nối từ Prometheus.

### 5.2. PodMonitor cho ứng dụng payments

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: payments-api
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: payments-api
  podMetricsEndpoints:
    - port: metrics
      path: /internal/metrics
      scheme: http
      interval: 15s
      scrapeTimeout: 10s
```

Khác với ServiceMonitor:

- `spec.selector` match **Pod.metadata.labels** trực tiếp.
- `podMetricsEndpoints.port: metrics` match `Pod.spec.containers[].ports[].name` của một container.
- Không cần Service `payments-api-metrics` để sinh target.
- Prometheus CR phải **chọn PodMonitor object** bằng `podMonitorSelector` và namespace selector tương ứng; chỉ có PodMonitor CR không đảm bảo Prometheus tự nạp nó.

### 5.3. Số port với `portNumber` — phụ thuộc Operator version

API Prometheus Operator hiện hành hỗ trợ:

```yaml
podMetricsEndpoints:
  - portNumber: 9404
    path: /internal/metrics
```

**Điều kiện quan trọng:** Pod phải **khai báo `containerPort: 9404` trong PodSpec**; field không tự tạo target cho một port không khai. Một số CRD/operator versions cũ không có `portNumber`; `kubectl explain podmonitor.spec.podMetricsEndpoints.portNumber` sẽ cho biết. Field legacy `targetPort` được Operator đánh dấu deprecated; ưu tiên tên port hoặc `portNumber` khi CRD hỗ trợ.

### 5.4. Nếu Pod có nhiều containers

`role: pod` có thể tạo một target cho từng declared port. PodMonitor có logic chọn đúng tên/số; nếu hai containers khai trùng tên/port không phù hợp, cần kiểm chứng target thực. Nên đặt **port name duy nhất trong Pod** và thống nhất sidecar ownership.

### 5.5. PodMonitor chọn nhầm container API port

```yaml
podMetricsEndpoints:
  - port: http
    path: /internal/metrics
```

Nếu `http` trỏ tới cổng 8080 còn metrics trên `metrics` 9404, target có thể `DOWN` với HTTP 404/connection reset hoặc một response không phải metrics. Sửa **tên port trong PodMonitor**, không đổi Service port (vì PodMonitor không chọn Service).

### 5.6. Bảng so sánh khi workload thay đổi

| Thay đổi | ServiceMonitor | PodMonitor |
|---|---|---|
| Pod IP đổi khi rolling update | EndpointSlice tự cập nhật khi Service selector đúng | Pod discovery tự cập nhật khi labels đúng |
| Pod metrics port đổi 9404→9500, tên vẫn `metrics` | Service `targetPort: metrics` trỏ theo tên; thường không đổi ServiceMonitor | PodMonitor `port: metrics` vẫn trỏ theo tên |
| Service port name đổi `metrics`→`telemetry` | **Phải đổi ServiceMonitor `port`** | Không ảnh hưởng nếu Pod port name vẫn metrics |
| Không tạo Service | Không có Service để chọn | Vẫn chọn Pods trực tiếp |
| Pod không khai named port metrics | Có thể gặp lỗi target backend mapping hoặc cần `targetPort` khác | `port: metrics` không chọn được target |
| Prometheus không chọn CR | Không có scrape config từ CR | Tương tự, phải match `podMonitorSelector` |

### 5.7. Không tạo cả hai monitors một cách vô tình

Nếu đồng thời có `ServiceMonitor` và `PodMonitor` cùng scrape **một Pod:port/path**:

- Prometheus có thể sinh **hai scrape jobs/targets** cho cùng exporter.
- Samples có thể xuất dưới label sets khác nhau (làm double-count queries) hoặc xung đột identity nếu label normalization giống nhau.
- Tăng scrape traffic, WAL ingest, remote-write cost và high-cardinality churn.

Định nghĩa **ownership** của metrics endpoint: ServiceMonitor hay PodMonitor chính, có overlap nào được chủ ý không; dùng `count by(job, instance, endpoint) (up)` và Target UI để phát hiện duplicate.

## 6. Cổng nào xuất hiện ở `/api/v1/targets`?

### 6.1. Địa chỉ scrape sau target relabeling

Prometheus sử dụng nhãn nội bộ `__address__` làm `host:port`; sau relabeling sẽ tạo scrape URL từ:

```text
__scheme__://__address__/__metrics_path__
```

Nếu không bị thay đổi, `scheme` thường là `http` và `metrics_path` là `/metrics`. Khi dùng ServiceMonitor/PodMonitor Operator, các thông số tương ứng được chuyển thành scrape config rồi target được relabel theo metadata.

### 6.2. Với `role: pod`

Pod:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

Kubernetes pod SD có thể cung cấp target:

```text
__address__="10.42.1.25:9404"
__meta_kubernetes_pod_container_port_name="metrics"
__meta_kubernetes_pod_container_port_number="9404"
__meta_kubernetes_namespace="apps"
__meta_kubernetes_pod_name="payments-api-abc..."
```

Nên dùng `keep` theo `__meta_kubernetes_pod_container_port_name` để không scrape nhầm cổng API.

### 6.3. Với `role: endpointslice`

EndpointSlice của Service metrics có thể chứa `10.42.1.25:9404` và `10.42.2.19:9404`. `role: endpointslice` phát hiện backend endpoint addresses/ports và meta labels Service/EndpointSlice; nó thường giúp scrape **từng backend Pod** thay vì một URL qua ClusterIP load balancing.

**Đừng suy từ Service.port=9100 rằng mọi `endpointslice` target phải là 9100**. EndpointSlice port là backend port dùng cho endpoint; Kubernetes Service ánh xạ từ Service port tới backend.

### 6.4. Với `role: service` hoặc `static_configs` trỏ Service DNS

`role: service` phát hiện targets theo **Service DNS + Service port**; một target `payments-api-metrics.apps.svc:9100` có thể được Kubernetes load balance tới một trong các Pods. Đây **không phải** phương pháp tương đương scrape từng Pod và thường không phải cách mong muốn khi cần per-replica metrics.

Ví dụ phương án đơn giản:

```yaml
scrape_configs:
  - job_name: payments-via-service
    scheme: http
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
```

Trong HA workload có hai Pods, mỗi lần scrape qua ClusterIP có thể tới Pod khác. Time series có `instance` là Service DNS:9100, khiến Counter của hai Pods bị **trộn vào một series với resets/lệch dữ liệu**. Trừ khi Service cung cấp **metrics đã aggregate một cách đúng**, hãy ưu tiên per-Pod endpoints discovery để thu được identity riêng.

### 6.5. Instance label nên phản ánh target thật

Một per-Pod target thường có `instance=10.42.1.25:9404` nếu không set khác. Bạn có thể giữ các nhãn ổn định như `namespace`, `pod`, `container` qua relabeling để query phù hợp; nhưng đừng xóa `instance`/`pod` khiến hai Pods thành một identity.

`__address__` là nhãn nội bộ bị loại sau relabeling, `instance` là nhãn thường gắn vào samples nếu chưa có; không tự ép `instance` bằng một service name chung cho mọi replicas.

## 7. Scrape thuần với `kubernetes_sd_configs` và relabeling

### 7.1. Khi nào dùng cấu hình Prometheus thuần?

Nếu chưa có Prometheus Operator hoặc bạn cần một scrape job linh hoạt, Prometheus có `kubernetes_sd_configs` để theo dõi API server và tạo targets. Hai roles quan trọng:

- `role: pod`: sinh các targets từ Pods/declared container ports, kèm các nhãn `__meta_kubernetes_pod_*`.
- `role: endpointslice`: sinh targets từ EndpointSlices của Services, kèm metadata Service/endpoint và Pod nếu được backing bởi Pod.

Kubernetes `Endpoints` API đã deprecated từ **Kubernetes v1.33** và EndpointSlices là hướng được khuyến nghị; vì vậy không chọn `role: endpoints` cho dự án mới chỉ do copy config cũ, trừ khi có yêu cầu tương thích rõ ràng.

### 7.2. Ví dụ `role: pod` với port name và path mặc định khác

```yaml
scrape_configs:
  - job_name: k8s-pod-metrics
    scrape_interval: 15s
    scrape_timeout: 10s
    scheme: http
    metrics_path: /internal/metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - apps
    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: payments-api
      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Đường đi của một target phù hợp:

```text
Kubernetes pod SD: __address__=10.42.1.25:9404
Pod port name:      __meta_kubernetes_pod_container_port_name=metrics
Pod label app:      __meta_kubernetes_pod_label_app=payments-api
Job-level scheme:   http
Job-level path:     /internal/metrics

→ GET http://10.42.1.25:9404/internal/metrics
→ Local labels: job, instance, namespace, pod và labels từ sample
```

Nếu Pod có cổng API `http=8080`, target của port đó bị `keep` loại, tránh scrape nhầm.

### 7.3. Vai trò của nhãn nội bộ `__meta_*`

Những nhãn `__meta_kubernetes_pod_container_port_name`, `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_annotation_*` là **metadata discovery tạm**. Nếu cần giữ `namespace`/`pod` trên series để query:

```yaml
- action: replace
  source_labels: [__meta_kubernetes_namespace]
  target_label: namespace

- action: replace
  source_labels: [__meta_kubernetes_pod_name]
  target_label: pod
```

Các labels bắt đầu `__` thường bị xóa sau target relabeling, ngoại trừ những label đặc biệt dùng để xây scrape target. Đừng mong dùng `__meta_kubernetes_*` trong PromQL về sau khi chưa copy sang label thường.

### 7.4. Tùy chỉnh path từ Pod annotation

Giả sử Pods có annotations:

```yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/path: "/internal/metrics"
    prometheus.io/scheme: "http"
```

Config:

```yaml
scrape_configs:
  - job_name: annotated-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [apps]
    relabel_configs:
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: 'true'
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_container_port_name
        regex: metrics
      - action: replace
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_path
        regex: '(.+)'
        target_label: __metrics_path__
      - action: replace
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scheme
        regex: '(http|https)'
        target_label: __scheme__
```

Lưu ý:

- `prometheus.io/scrape`, `prometheus.io/path` và `prometheus.io/scheme` chỉ là **quy ước annotation do bạn chọn**, không phải Kubernetes tự bật Prometheus.
- Dấu `.` và `/` trong annotation key được chuẩn hóa thành `_` ở discovery meta label.
- Regex `(.+)` chỉ thay path khi annotation **có giá trị không rỗng**; nếu thiếu, `metrics_path` từ job hoặc mặc định được giữ.
- `__metrics_path__` chỉ nên chứa **đường dẫn** như `/internal/metrics`, không phải full URL.
- `__scheme__` phải là `http` hoặc `https` và phải phù hợp với listener thật.

### 7.5. Nếu buộc dùng annotation chọn port số

Một số cấu hình Pod SD cũ hỗ trợ annotation `prometheus.io/port: "9404"` rồi rewrite:

```yaml
- action: replace
  source_labels:
    - __meta_kubernetes_pod_ip
    - __meta_kubernetes_pod_annotation_prometheus_io_port
  separator: ';'
  regex: '([^;]+);([0-9]+)'
  replacement: '$1:$2'
  target_label: __address__
```

**Không dùng đây làm pattern mặc định**:

- Ví dụ giả định **IPv4 Pod IP**; IPv6 phải xử lý ngoặc và DNS đúng.
- Nếu Pod có nhiều declared ports, relabel có thể khiến **nhiều discovered targets thành cùng `__address__`**, sinh duplicate scrape.
- Nếu annotation chỉ tới cổng không lắng nghe hoặc không được phép, request thất bại.
- Giá trị port phải được review; không để workloads không đáng tin tự chỉ Prometheus tới endpoints nhạy cảm.

Ưu tiên **named Pod port + keep** hoặc `PodMonitor`/`ServiceMonitor`, ít rủi ro hơn việc cho annotation số port quyết định.

### 7.6. `role: endpointslice` với Service port name

Một ví dụ scrape từng backend từ EndpointSlices:

```yaml
scrape_configs:
  - job_name: k8s-endpointslice-payments
    metrics_path: /internal/metrics
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names:
            - apps
    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_service_name]
        regex: payments-api-metrics
      - action: keep
        source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - action: replace
        source_labels: [__meta_kubernetes_service_name]
        target_label: service
```

**Đối chiếu version:** tên metadata labels cụ thể của `endpointslice` phải được xác nhận trong tài liệu Prometheus/Kubernetes SD version đang chạy và Discovery UI. Một số targets phụ được suy từ các Pod ports ngoài EndpointSlice port có thể xuất hiện nếu không có `keep` phù hợp.

### 7.7. `role: service` không thay cho per-Pod scrape

Khi `role: service` được dùng, mục tiêu chủ yếu là **Service DNS/Service port**, không phải từng pod IP. Với Counter/Gauge cần phân biệt replicas, nên dùng `role: pod` hoặc `endpointslice`, hoặc Operator tạo per-endpoint targets.

### 7.8. Thứ tự relabeling ảnh hưởng kết quả

```yaml
relabel_configs:
  - action: keep
    source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
  - action: replace
    source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

Sample chỉ đi qua bước sau nếu bước `keep` match. Một `keep` sai port name có thể làm **0 targets**, dù labels namespace/pod được copy đúng ở rules phía sau. Kiểm tra mọi quy tắc trong Target/Service Discovery UI.

## 8. `metrics_path`, `scheme` và những URL không mặc định

### 8.1. Mặc định `/metrics` không đúng cho mọi framework

| Workload/framework | Path hay gặp | Phải xác nhận gì? |
|---|---|---|
| Go/Prometheus exporter | `/metrics` | Exporter listener và route thật |
| Spring Boot Actuator + Micrometer Prometheus registry | `/actuator/prometheus` | Dependency/management endpoints exposure, path/base-path/port |
| Envoy proxy | `/stats/prometheus` | Admin listener, bảo mật cổng admin |
| App tự thiết kế | `/internal/metrics` | Auth, content type, tenant, route |
| Nginx exporter | Thường `/metrics` trên cổng exporter riêng | Không nhầm Nginx web port với exporter |
| Blackbox exporter | `/probe` với `params.module`/`target` | Không nhầm kết quả probe với scrape chính exporter |

Tên path là **ví dụ thông dụng**; cấu hình thật có thể bị reverse proxy, servlet base path hoặc framework properties thay đổi. Không suy URL từ công nghệ mà thiếu xác nhận.

### 8.2. Với Prometheus scrape thuần

```yaml
scrape_configs:
  - job_name: payments
    scheme: https
    metrics_path: /internal/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ['payments-api-metrics.apps.svc:9100']
```

Job này sẽ thử `https://payments-api-metrics.apps.svc:9100/internal/metrics`. Nếu listener thực chỉ chạy HTTP, bạn sẽ thấy TLS handshake/protocol error — **không thể chỉ đổi `scheme` để tự bật TLS cho ứng dụng**.

### 8.3. Với Operator

```yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      path: /internal/metrics
      interval: 30s
      scrapeTimeout: 10s
```

Phần `spec.endpoints` này thuộc **ServiceMonitor**, còn PodMonitor dùng `spec.podMetricsEndpoints` với các trường tương tự. Phải ghép đúng từng object kind.

### 8.4. HTTP redirects và URL rewriting

Nếu `/metrics` trả `301/302` tới `/login`:

- Mặc định Prometheus có thể follow redirects theo HTTP client config.
- Sau redirect, response `200` chứa HTML login page vẫn **không phải** metrics hợp lệ.
- Nếu redirect sang host khác, cần đánh giá rủi ro chuyển credentials tới nơi không mong muốn theo behavior HTTP client/version.
- Nên đặt **path trực tiếp chính xác** và tránh redirect qua ingress/login khi scrape nội bộ.

Nếu bật HTTPS, certificate validation còn phải đúng ở **hostname được yêu cầu/redirect**.

### 8.5. `params` và query strings

Một số exporters yêu cầu query params, như Blackbox exporter:

```yaml
scrape_configs:
  - job_name: blackbox
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets: ['https://example.invalid/health']
```

Ví dụ trên **chưa đủ** để chạy Blackbox: cần relabeling `__param_target`, `__address__` tới địa chỉ exporter, và module config; mục đích minh họa path/params khác `/metrics`. Không gửi trực tiếp đến URL health của ứng dụng như thể nó trả Prometheus metrics.

### 8.6. `scrape_timeout` không được lớn hơn `scrape_interval`

```yaml
scrape_interval: 15s
scrape_timeout: 10s
```

Nếu workload cần 20 giây để trả một endpoint quá lớn, cách xử lý **không đơn giản chỉ tăng timeout lên 30s khi interval 15s**. Cần tối ưu instrumentation, giảm metrics quá tải, caching/exposition và xem lại interval/timeout phù hợp. Prometheus kiểm tra ràng buộc timeout ≤ interval.

### 8.7. HTTP response `200` chưa chứng minh scrape thành công

Response phải có nội dung đúng định dạng exposition và Content-Type/protocol phù hợp. Ví dụ `200 OK` với HTML login page, JSON hoặc body lỗi HTML từ ingress có thể gây parse error. Kiểm tra cả:

- Response Content-Type, body đầu, status code.
- Số bytes và số samples.
- `scrape_samples_scraped`, `scrape_duration_seconds` và `up`.
- Error reason trong Prometheus Targets UI.

Đừng chỉ test `curl -I` (HEAD) rồi kết luận GET /metrics đúng; endpoint có thể xử lý HEAD và GET khác nhau.

## 9. Hai loại xác thực hoàn toàn khác nhau: Kubernetes discovery và workload scrape

### 9.1. Tầng A — truy cập Kubernetes API để tìm targets

Với `kubernetes_sd_configs`, Prometheus phải gọi Kubernetes API để `list/watch` Pods, Services hoặc EndpointSlices, tùy role. Khi chạy trong cluster, client thường sử dụng **ServiceAccount token và CA certificate của Pod Prometheus** tại:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
```

Việc sử dụng token này là để **xác thực với kube-apiserver và kiểm tra quyền RBAC**. Nó **không tự cấp quyền vào `/internal/metrics` của ứng dụng** nếu ứng dụng có auth riêng.

### 9.2. Tầng B — truy cập HTTP metrics endpoint

Sau discovery, Prometheus gửi request tới workload:

```text
GET /internal/metrics HTTP/1.1
Host: 10.42.1.25:9404
Authorization: Bearer <workload-metrics-token>   # chỉ khi cần
```

Token này được **workload metrics server** xác nhận. Nó có thể là token riêng của platform, một JWT được workload kiểm tra, hoặc credentials của một OAuth2 identity provider. Nếu app trả `401`, quyền RBAC `list pods` ở Kubernetes API **không sửa lỗi**.

### 9.3. Bảng triệu chứng hai tầng

| Vấn đề | Kubernetes API discovery | Workload metrics scrape |
|---|---|---|
| Endpoint cần truy cập | `https://kubernetes.default.svc` | `http(s)://<pod-ip>:<port>/<path>` |
| Danh tính | Prometheus ServiceAccount hoặc kubeconfig | Bearer/Basic/OAuth2/client cert tùy ứng dụng |
| Quyền | RBAC `get/list/watch` đúng resource | Ứng dụng/sidecar/proxy cấp quyền metrics reader |
| Lỗi `403` | RBAC forbidden khi list/watch | Workload xác thực nhưng từ chối truy cập |
| Biểu hiện Targets | Targets không hiện hoặc discovery lỗi | Target hiện nhưng `DOWN` |
| Debug | Kubernetes API permissions, SD logs | HTTP code/TLS headers/app logs |

### 9.4. RBAC ví dụ tối thiểu cho Pod discovery namespace `apps`

Nếu chỉ dùng `role: pod` trong `apps`, một Role + RoleBinding cấp `get/list/watch` Pods cho Prometheus SA ở namespace `monitoring`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-discover-pods
  namespace: apps
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-discover-pods
  apiGroup: rbac.authorization.k8s.io
```

Manifest **chỉ minh họa quyền cho một Pod role trong một namespace**. `role: endpointslice` cần thêm quyền với resource `endpointslices` trong API group `discovery.k8s.io` (và quyền tới Services/Pods nếu discovery/metadata cần); `role: service` dùng `services`. Người vận hành phải đọc API/RBAC logs và cấp quyền tối thiểu thực sự cần, không copy ClusterRole `*/*`.

### 9.5. EndpointSlice cần API group riêng

Một Rule RBAC bổ sung cho EndpointSlices:

```yaml
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Một job `role: endpointslice` cũng có thể cần các resources **services/pods** để gắn metadata/resolve targets; ví dụ trên **không cam kết** là bộ quyền đủ mọi deployment. Đừng xem có `get pods` là tự có quyền đọc EndpointSlices — API groups khác nhau.

### 9.6. Kiểm tra RBAC qua `kubectl auth can-i`

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps
```

Lệnh cần quyền impersonation để giả danh SA. Nếu tài khoản của bạn không có, nhờ admin được ủy quyền hoặc dùng công cụ audit khác. `can-i=yes` chỉ kiểm tra **RBAC** cho câu hỏi đó, không xác nhận Prometheus Pod đã mount token đúng hoặc mạng tới API server thông.

### 9.7. Không gửi Kubernetes ServiceAccount token tùy tiện đến ứng dụng

Một cấu hình nguy hiểm:

```yaml
# Phản ví dụ nếu endpoint là workload chưa được ủy quyền nhận API token:
authorization:
  type: Bearer
  credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token
```

Token ServiceAccount của Prometheus có quyền với Kubernetes API. Nếu gửi nó làm scrape Authorization header tới **một endpoint bất kỳ**, workload đó có thể nhận/cất token có quyền cao hơn nhu cầu đọc metrics. Chỉ dùng token đã được **phê duyệt cho đúng audience/trust boundary**, tốt hơn là cấp credentials **riêng cho metrics** với quyền tối thiểu.

### 9.8. AuthN vs AuthZ

- **Authentication (AuthN):** bạn là ai? Token/cert/password hợp lệ không?
- **Authorization (AuthZ):** danh tính đó có quyền đọc metrics của workload này không?

HTTP `401` thường tương ứng missing/invalid credentials; `403` thường tương ứng credentials có thể đã nhận diện nhưng không đủ quyền. Một số proxies có behavior khác để tránh lộ thông tin; phải xác minh logs cụ thể.

## 10. Bearer token, Basic Auth và OAuth2 cho HTTP scrape

### 10.1. Bearer token trong Prometheus scrape config

```yaml
scrape_configs:
  - job_name: payments-secure
    metrics_path: /internal/metrics
    scheme: https
    static_configs:
      - targets: ['payments-api-metrics.apps.svc:9100']
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/payments-metrics/token
```

Prometheus sẽ đọc token từ file được mount và gửi dạng `Authorization: Bearer <token>`. Không đặt token thật trực tiếp trong YAML hoặc Git; `credentials_file` chỉ hoạt động nếu **file thực sự hiện diện, quyền đọc cho tiến trình Prometheus** và Secret được mount đúng.

**Quan trọng:** `authorization.credentials_file` là field của **Prometheus scrape_config**, không phải cùng cú pháp `ServiceMonitor.endpoints.authorization.credentials` dạng Kubernetes SecretKeySelector. Trộn hai schemas sẽ khiến config invalid hoặc Operator bỏ qua.

### 10.2. Bearer token không giải quyết TLS

Token Bearer qua HTTP **không được mã hóa trên đường truyền**. Nếu workload metrics endpoint có dữ liệu nhạy cảm hoặc token có giá trị quyền, ưu tiên HTTPS + CA validation + least-privilege token. NetworkPolicy làm giảm bên có thể kết nối nhưng **không thay cho TLS** giữa hai endpoints trên mạng không đủ tin cậy.

### 10.3. Basic Auth qua password file

```yaml
scrape_configs:
  - job_name: legacy-metrics
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ['legacy.apps.svc:9443']
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/legacy-metrics/password
```

Basic Auth mang credentials trong Authorization header được base64 encode, **không mã hóa** tự thân; cần HTTPS. Nên dùng credentials chỉ đọc, rotation, tránh reuse admin password. Prometheus hỗ trợ `username_file`/`password_file` khi phù hợp.

### 10.4. OAuth2 client credentials

Nếu metrics gateway yêu cầu OAuth2 client credentials:

```yaml
scrape_configs:
  - job_name: oauth2-metrics
    scheme: https
    static_configs:
      - targets: ['gateway.apps.svc:9443']
    oauth2:
      client_id: metrics-reader
      client_secret_file: /etc/prometheus/secrets/metrics-oauth/client-secret
      token_url: https://idp.example.invalid/oauth2/token
      scopes:
        - metrics.read
```

`token_url` là placeholder; phải kiểm tra issuer, scopes/audience, TLS CA trust và cách gateway xác minh access token. OAuth2 còn tạo dependency đến IdP/token endpoint và thời hạn token. Trên Operator CRD, cấu hình tương ứng dùng **Secret refs** theo schema version, không copy thẳng `client_secret_file` vào mọi CRD.

### 10.5. Không cấu hình nhiều kiểu Authorization xung đột

Theo Prometheus scrape configuration, `authorization`, `basic_auth` và `oauth2` không được kết hợp theo cách xung đột để sinh cùng Authorization header. Chọn **một phương thức auth** phù hợp endpoint.

Trong Operator, `authorization` không được đặt đồng thời với `basicAuth`, `bearerTokenSecret` hay `oauth2` ở cùng endpoint. Đây là lỗi cấu hình, không phải failover giữa các schemes.

### 10.6. Không đưa token vào query string/path

Không dùng kiểu:

```text
/metrics?token=super-secret
```

Query string dễ bị ghi vào logs, traces, access history, dashboard và error reports. Dùng header Auth với file/Secret được quản lý và không log credentials; cấm đưa token vào nhãn metrics hoặc annotations công khai.

### 10.7. Chu kỳ rotation token

Khi rotate Secret/token:

1. Xác minh thời điểm credential mới có hiệu lực ở workload receiver.
2. Đảm bảo Prometheus/Operator đã đọc Secret mới theo behavior version/volume; không giả định mọi field hot reload giống nhau.
3. Quan sát scrape `up`/last error và logs authorization.
4. Duy trì overlap được kiểm soát nếu hệ thống hỗ trợ, để tránh outage giữa việc đổi server token và client token.
5. Revoke token cũ khi không còn client hợp lệ.

Đừng restart hàng loạt Prometheus để ép reload secret mà không kiểm tra cách mounted Secret và tiến trình thực sự đọc file.

## 11. HTTPS, TLS CA, hostname verification và mTLS

### 11.1. Ba lớp thường bị trộn

| Thành phần | Dùng để | Khi sai |
|---|---|---|
| `scheme: https` | Gửi HTTPS, đòi TLS handshake | `server gave HTTP response to HTTPS client` hoặc handshake lỗi |
| `tls_config.ca_file` | Tin CA đã ký chứng chỉ server | `x509: certificate signed by unknown authority` |
| `tls_config.server_name` | Kiểm chứng hostname/SNI so với SAN cert | `x509: certificate is valid for X, not Y` |
| `tls_config.cert_file/key_file` | Client certificate để thực hiện **mTLS** | TLS handshake hoặc app auth fail nếu client cert thiếu/sai |
| `authorization` | HTTP-level token sau TLS | HTTP 401/403 nếu token sai hoặc không đủ quyền |

### 11.2. Scrape HTTPS với CA và hostname verification

```yaml
scrape_configs:
  - job_name: payments-https
    scheme: https
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
    tls_config:
      ca_file: /etc/prometheus/certs/payments-ca.crt
      server_name: payments-api-metrics.apps.svc.cluster.local
      min_version: TLS12
```

TLS certificate của **server đang trả lời** phải hợp lệ đối với `server_name` hoặc tên DNS của URL theo cấu hình đã chọn, và được CA trong `ca_file` tin cậy. Một Service DNS có thể route tới nhiều Pods; tất cả backend Pods cần trình bày cert phù hợp với cách Prometheus xác minh.

### 11.3. Khi scrape qua Pod IP nhưng certificate chỉ có Service DNS

ServiceMonitor thường tạo per-Pod endpoint target, ví dụ:

```text
https://10.42.1.25:9404/internal/metrics
```

Nhưng TLS cert server chỉ có SAN `payments-api-metrics.apps.svc.cluster.local`. Nếu client dùng Pod IP làm server name mặc định, hostname verification có thể fail. Các lựa chọn:

1. Cấp cert có SAN phù hợp với cách scraper **thật sự kết nối** (ví dụ Pod identity/DNS hoặc IP nếu đây là policy của tổ chức).
2. Dùng `tls_config.server_name` đúng DNS được cert ký, **nếu toàn bộ backend Pods thực sự đại diện cho DNS identity đó** và hệ thống chấp nhận trust model này.
3. Thiết kế một secure metrics proxy/gateway có identity hợp lệ, hiểu tradeoff per-Pod scrape.

**Không dùng `insecure_skip_verify: true` để che lỗi SAN/trust trong production.** Tắt xác thực certificate làm mất bảo đảm server identity và mở nguy cơ MITM/rò token.

### 11.4. mTLS — client phải trình chứng chỉ

```yaml
scrape_configs:
  - job_name: payments-mtls
    scheme: https
    metrics_path: /internal/metrics
    static_configs:
      - targets: ['payments-api-metrics.apps.svc.cluster.local:9100']
    tls_config:
      ca_file: /etc/prometheus/tls/ca.crt
      cert_file: /etc/prometheus/tls/client.crt
      key_file: /etc/prometheus/tls/client.key
      server_name: payments-api-metrics.apps.svc.cluster.local
```

Tại đây:

- `ca_file` để Prometheus **xác minh certificate của metrics server**.
- `cert_file/key_file` để Prometheus trình **client certificate** cho metrics server/proxy, nếu server yêu cầu mTLS.
- Server/gateway phải trust CA của client cert và authorize client identity tương ứng.

Nếu server chỉ yêu cầu TLS một chiều, không nhất thiết phải có client certificate. Nếu app vẫn yêu cầu Bearer token sau mTLS, cần cả hai cơ chế theo policy — nhưng phải quản lý/cấp quyền rõ.

### 11.5. Bảo vệ client key

Client private key là bí mật: mount từ Secret/secret manager read-only, giới hạn file permissions/process access, không log hay commit. Nếu ai đó đọc `client.key`, họ có thể giả danh Prometheus client cho tới khi cert bị thu hồi/hết hạn.

### 11.6. Dùng curl để xác định lỗi TLS

Trong một Pod diagnostic **được ủy quyền và có trust material phù hợp**:

```bash
# Kiểm tra CA và tên DNS; không bỏ qua xác minh certificate.
curl -v \
  --cacert /etc/certs/ca.crt \
  https://payments-api-metrics.apps.svc.cluster.local:9100/internal/metrics

# Nếu endpoint bắt buộc mTLS:
curl -v \
  --cacert /etc/certs/ca.crt \
  --cert /etc/certs/client.crt \
  --key /etc/certs/client.key \
  https://payments-api-metrics.apps.svc.cluster.local:9100/internal/metrics
```

Không dùng `-k` làm giải pháp kết thúc: nó **tắt xác minh server cert** và có thể khiến một request “thành công” dù cấu hình Prometheus vẫn sai hoặc không an toàn. Trong debug, nếu dùng insecure mode để cô lập nguyên nhân phải có quyền/giới hạn lab và khôi phục xác minh ngay sau đó; bài khuyến nghị kiểm tra CA/SAN đúng thay vì bỏ xác thực.

### 11.7. TLS và HTTP là hai tầng lỗi

`x509` hoặc handshake failure xảy ra **trước** khi server xử lý request HTTP. Lỗi `401`/`403` là server/proxy đã nhận HTTP request và từ chối auth/authorization. Không thay Bearer token để sửa một lỗi certificate chưa được tin cậy; không thay CA để sửa một token expired.

## 12. Xác thực bằng Secret trong `ServiceMonitor`/`PodMonitor`

### 12.1. Tại sao Operator CRD khác scrape_config thuần?

Operator sinh scrape configs từ CRDs và quản lý mount/Secret references theo API riêng. Một `ServiceMonitor` có:

```yaml
authorization:
  type: Bearer
  credentials:
    name: payments-metrics-token
    key: token
```

Thường đây là **SecretKeySelector**, không phải đường dẫn file. Operator cần đọc Secret trong namespace phù hợp với tài nguyên monitor để kết nối vào cấu hình Prometheus. **Không copy `credentials_file: /...` từ scrape_config vào field `credentials` của ServiceMonitor**, vì schema khác nhau.

### 12.2. Ví dụ ServiceMonitor HTTPS với Bearer token

Giả sử ServiceMonitor ở namespace `monitoring`, Service ở namespace `apps` và workload metrics endpoint yêu cầu HTTPS + token:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-api-secure
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app: payments-api
      monitoring: enabled
  endpoints:
    - port: metrics
      path: /internal/metrics
      scheme: https
      interval: 30s
      scrapeTimeout: 10s
      authorization:
        type: Bearer
        credentials:
          name: payments-metrics-token
          key: token
      tlsConfig:
        serverName: payments-api-metrics.apps.svc.cluster.local
        ca:
          secret:
            name: payments-metrics-ca
            key: ca.crt
```

Điều kiện phải đúng:

1. Operator/CRD hỗ trợ fields `authorization` và `tlsConfig.ca.secret` theo version.
2. Secret `payments-metrics-token` và `payments-metrics-ca` tồn tại ở **namespace của ServiceMonitor** theo quy tắc của Operator, không tự assume namespace `apps`.
3. Operator/Prometheus được phép truy cập/mount Secret theo thiết kế.
4. Workload listener thật ở Pod port `9404` đang dùng HTTPS; tất cả Pods trả cert hợp lệ cho `serverName` đã chọn.
5. Token có quyền đọc path `/internal/metrics`, không phải chỉ có quyền Kubernetes API discovery.
6. Prometheus CR đã chọn ServiceMonitor, Service metadata đã match selector, EndpointSlices có backend.

**Không đưa token value vào manifest hay log.** Secret data vẫn cần encryption at rest, RBAC/permissions và rotation policy; Kubernetes Secret không tự mã hóa end-to-end trong mọi deployment.

### 12.3. Secret nào thuộc namespace nào?

```text
Namespace monitoring:
  Prometheus CR + Prometheus Pod
  ServiceMonitor/payments-api-secure
  Secret/payments-metrics-token (reference của ServiceMonitor)
  Secret/payments-metrics-ca

Namespace apps:
  Service/payments-api-metrics
  Deployment/payments-api
  EndpointSlices
```

Không nhầm `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` với quyền tìm Secret ở apps. Namespace selector đó **chọn Service targets**, không thay vị trí của monitor credentials.

### 12.4. PodMonitor sử dụng cú pháp auth tương tự

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: payments-api-secure
  namespace: monitoring
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app: payments-api
  podMetricsEndpoints:
    - port: metrics
      path: /internal/metrics
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: payments-metrics-token
          key: token
      tlsConfig:
        serverName: payments-api-metrics.apps.svc.cluster.local
        ca:
          secret:
            name: payments-metrics-ca
            key: ca.crt
```

Trong trường hợp PodMonitor target tới Pod IP, `serverName` phải tương thích thực sự với certificate được từng Pod trả về; nếu Pod sử dụng cert identity riêng, cấu hình TLS cần theo thiết kế đó. Nếu Service/Pod đều được monitor cùng lúc thì phải kiểm tra duplicate scraping.

### 12.5. Basic Auth trong Operator

Ví dụ:

```yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      path: /internal/metrics
      basicAuth:
        username:
          name: payments-metrics-basic
          key: username
        password:
          name: payments-metrics-basic
          key: password
```

Đây là trường `ServiceMonitor.spec.endpoints[].basicAuth`. Secret thường ở namespace chứa ServiceMonitor. Nếu Secret chưa có hoặc key sai, Operator có thể báo reconciliation error hoặc generated config không đúng; kiểm tra Operator events/logs, tránh đưa value thật của Secret ra ngoài.

### 12.6. mTLS trong Operator và version-specific TLS fields

API Prometheus Operator có `tlsConfig`/`SafeTLSConfig` và secret/configmap selectors tùy loại endpoint/version. Các trường có thể gồm `ca`, `cert` và `keySecret`; phải xem schema cài đặt:

```bash
kubectl explain servicemonitor.spec.endpoints.tlsConfig
kubectl explain podmonitor.spec.podMetricsEndpoints.tlsConfig
```

Một ví dụ **phác thảo ý định**, chỉ dùng sau khi `kubectl explain` xác nhận version:

```yaml
tlsConfig:
  ca:
    secret:
      name: metrics-client-trust
      key: ca.crt
  cert:
    secret:
      name: prometheus-scrape-client
      key: tls.crt
  keySecret:
    name: prometheus-scrape-client
    key: tls.key
  serverName: payments-api-metrics.apps.svc.cluster.local
```

Nếu CRD không hỗ trợ kiểu Secret refs trên, phải dùng field variant được API reference/version cho phép hoặc cách triển khai khác được quản trị. Không sao chép mù quáng cấu hình file-based `tls_config.cert_file` của Prometheus thuần vào Operator CR.

### 12.7. Không đưa token ServiceAccount có quyền rộng ra một arbitrary scrape target

Prometheus Operator tài liệu cảnh báo việc dùng đường dẫn file tùy ý trong ServiceMonitors/PodMonitors có thể làm lộ file credentials của Pod Prometheus cho malicious targets. Chọn Secret selectors an toàn và dùng policy hạn chế file references; không cho monitor authors không đáng tin dùng `bearerTokenFile` trỏ tới ServiceAccount token có quyền quản trị.

Để bảo vệ control plane:

- Hạn chế ai có quyền tạo/sửa `ServiceMonitor`/`PodMonitor`.
- Hạn chế ServiceMonitor được phép chọn namespaces/targets nào.
- Bật policy ngăn arbitrary file access nếu Operator hỗ trợ và cần.
- Phân quyền Secret access theo least privilege; kiểm tra operator RBAC.
- Quan sát target URLs để tránh SSRF-style scrape sang internal sensitive endpoints.

### 12.8. Secret thay đổi không tự chứng minh scrape tiếp tục khỏe

Sau rotation, xem:

```promql
up{job=~".*payments.*"}

scrape_duration_seconds{job=~".*payments.*"}
```

Đây là selectors minh họa; Operator có thể sinh `job` label khác dự tính. Kiểm tra actual target labels, error text và timestamp cuối. Nếu HTTPS có mTLS + Bearer, có thể cần rotate **hai bộ credentials khác nhau** và certificate CA.

## 13. NetworkPolicy, DNS, service mesh và phạm vi truy cập

### 13.1. NetworkPolicy có thể chặn scraper dù discovery vẫn thấy Pod

Prometheus có quyền Kubernetes API `list/watch` nên thấy Pod nhưng TCP từ namespace `monitoring` tới `apps`:9404 bị chặn bởi NetworkPolicy. Target sẽ xuất hiện **DOWN**, thường với timeout. Đừng sửa ServiceMonitor selector trong trường hợp đó nếu target đã hiện và URL đúng.

### 13.2. Ví dụ NetworkPolicy cho metrics ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-metrics
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 9404
```

Lưu ý:

- `namespaceSelector` và `podSelector` **trong cùng một phần tử `from`** chọn **Pods mang nhãn phù hợp trong namespace phù hợp**.
- `app.kubernetes.io/name: prometheus` phải thật sự hiện trên Prometheus Pods. Label mặc định thay đổi theo chart/operator; xem `kubectl -n monitoring get pods --show-labels`.
- Policy hoạt động khi CNI hỗ trợ NetworkPolicy; nếu không, nó có thể không enforce như kỳ vọng.
- Nếu namespace `monitoring` có **egress deny**, cần thêm egress policy cho Prometheus tới `apps` TCP/9404, và tới DNS/API server theo nhu cầu.
- Nếu TLS terminate tại Service mesh proxy hoặc sidecar ở port khác, cần cho phép đúng port thực của luồng tới workload.

### 13.3. Tách Kubernetes API discovery network khỏi scrape network

```text
Prometheus Pod
    ├─ HTTPS → Kubernetes API :443       (discovery + RBAC)
    ├─ DNS   → cluster DNS :53           (nếu dùng Service DNS)
    └─ HTTP(S) → Pod IP :9404            (metrics scrape)
```

Một egress rule cho API server `443` không tự cho phép metrics TCP/9404; một ingress rule mở 9404 không cấp quyền RBAC list Pods. Đánh giá cả **network connectivity** và **API authorization**.

### 13.4. Service mesh sidecars có thể ép mTLS/auth

Istio/Linkerd hoặc proxy khác có thể áp:

- mTLS giữa workloads.
- AuthorizationPolicy theo service account/namespace.
- Chặn plaintext HTTP từ Prometheus ngoài mesh.
- Tái định tuyến port hoặc chặn admin/metrics port.
- Đưa đường truyền qua sidecar, làm TLS cert/SNI khác trực tiếp tới app.

Nếu Prometheus **không thuộc mesh**, không tự suy nó có thể scrape một endpoint bị strict mTLS. Một số deployments cần Prometheus tham gia mesh, hoặc mở metrics port có policy riêng cho collector. **Không tắt mesh security toàn namespace chỉ để metrics lên**; sửa trust boundary theo tài liệu nền tảng.

### 13.5. Metrics nội bộ không đồng nghĩa không nhạy cảm

Endpoint metrics có thể tiết lộ topology, hostnames, versions, tenant IDs hoặc request route patterns. Giới hạn:

- Ai có thể kết nối tới port metrics.
- Ai có quyền đọc Secret/token scrape.
- Những labels có giá trị nhạy cảm/high-cardinality.
- Rate limit/resource limits để tránh một scraper sai cấu hình gây DoS.
- Data retention và quyền query ở remote/Grafana.

### 13.6. Tại sao `kubectl port-forward` chưa đủ?

Port-forward có thể truy cập Pod qua Kubernetes API, bỏ qua phần routing Service/NetworkPolicy mà Prometheus thật chịu. Nó hữu ích để kiểm tra **listener/path/payload** có tồn tại, nhưng không chứng minh đường đi end-to-end:

```text
Laptop port-forward
    ≠ Prometheus Pod egress
    ≠ Pod metrics ingress
    ≠ DNS resolution/Service routing
    ≠ mTLS/auth identity của scraper
```

Khi debug NetworkPolicy, hãy thử HTTP từ một Pod **được phép** trong cùng môi trường network policy/identity với Prometheus, sử dụng công cụ đã được đội quản trị phê duyệt.

## 14. Chẩn đoán nhanh theo triệu chứng của target

### 14.1. Bảng lỗi từ discovery tới HTTP và TLS

| Hiện tượng | Tầng có vấn đề | Nguyên nhân thường gặp | Kiểm chứng có ích |
|---|---|---|---|
| Không thấy target trong Targets UI | Discovery/selection | Prometheus không chọn `ServiceMonitor`/`PodMonitor`, namespace selector sai | Prometheus CR selectors, Operator logs, generated config |
| Monitor được chọn nhưng 0 targets | Service/Pod/endpoint selection | Service metadata labels sai, Service thiếu EndpointSlices, named port không khớp | `kubectl get service/endpointslice/pod`, Service Discovery UI |
| Target ở Dropped targets | Target relabeling | `keep`/`drop` sai regex, label thiếu | Discovery raw/meta labels vs relabeled labels |
| `connection refused` | TCP listener/port | App không listen, bind localhost, cổng sai, proxy sidecar down | Probe Pod IP:port trong môi trường tương đương |
| `context deadline exceeded` / timeout | Network/latency | NetworkPolicy, egress, DNS, app quá chậm, scrape timeout quá ngắn | Network traces/namespace policy, scrape_duration |
| `no route to host` | Network/routing | Pod IP stale, route/firewall/CNI | EndpointSlice/Pod IP, connectivity |
| `lookup ... no such host` | DNS | Service DNS/namespace sai, DNS egress fail | `nslookup`/DNS resolution từ Pod được phép |
| HTTP `404 Not Found` | HTTP path | `/metrics` thay vì `/internal/metrics`, ingress rewrite sai | GET path đúng trên đúng host:port |
| HTTP `401 Unauthorized` | HTTP authn | Không token, token hết hạn, sai audience | Auth config, workload auth logs; kiểm tra Secret refs |
| HTTP `403 Forbidden` | HTTP authz | Token hợp lệ nhưng không có quyền, service mesh auth policy | Workload/proxy logs và access policy |
| HTTP `301/302` tới login | Reverse proxy | Scrape đi qua app authentication UI | Đọc Location/header, dùng đúng metrics endpoint |
| HTTP `503` | Backend/proxy | Service endpoints chưa ready, upstream overload, sidecar lỗi | Ready endpoints, app/proxy logs |
| TLS `x509 unknown authority` | TLS trust | Thiếu/sai CA, cert chain | CA bundle, server chain |
| TLS `x509 valid for X not Y` | TLS hostname | Scrape Pod IP nhưng cert SAN DNS khác | SNI/serverName, SANs, target URL |
| TLS `first record does not look like a TLS handshake` | TLS/protocol | `https` tới HTTP listener | App listener scheme, Operator `scheme` |
| TLS client cert rejected | mTLS | Thiếu/sai `cert/key`, không được server trust | Client CA policy, cert expiry, handshake |
| HTTP `200` nhưng `up=0` | Exposition/parse | HTML, JSON, invalid metrics, gzip/content-type mismatch | GET body, headers, parse error text |
| `up=1` nhưng metrics ứng dụng thiếu | Instrumentation/labeling | Exporter không phát metric, metric_relabel_configs drop | Raw endpoint, TSDB query, relabel rules |
| Scrape Pod qua Service nhưng số requests bị giật | Target identity | ClusterIP load balancing qua nhiều Pods với cùng `instance` | Per-Pod targets, Pod labels, Counter resets |
| Hai targets cho cùng Pod/port | Duplicate discovery | ServiceMonitor + PodMonitor đồng thời, duplicated scrape jobs | Targets UI, duplicate labels, ingestion rate |
| Cùng job trên một namespace khác không scrape | Namespace selection/RBAC | Namespace selector không match hoặc thiếu list/watch | CR selectors + `kubectl auth can-i` |

### 14.2. Bắt đầu bằng câu hỏi “target có tồn tại không?”

```mermaid
flowchart TD
  A["Metric mong đợi không có"] --> B{"Target có trong Prometheus UI/API?"}
  B -->|Không| C["Prometheus chọn Monitor chưa? Labels/namespace/RBAC/port?"]
  B -->|Có| D{"Target UP hay DOWN?"}
  D -->|DOWN| E{"Last error loại gì?"}
  E -->|TCP/DNS| F["Port, EndpointSlice, NetworkPolicy, listener"]
  E -->|HTTP 404| G["metrics_path / reverse proxy"]
  E -->|HTTP 401/403| H["Token, scope, authorization"]
  E -->|TLS x509| I["CA, SAN, server_name, cert/key"]
  E -->|Parse| J["Exposition format, Content-Type"]
  D -->|UP| K["Instrumentation, metric relabel, query labels/time range"]
```

Nếu đã **không có target**, không nên bắt đầu bằng thay TLS cert. Nếu target `UP` nhưng metric thiếu, không nên cấp thêm Kubernetes API RBAC vô hạn.

### 14.3. Phân biệt không target và target DOWN

- **Không target:** config không được nạp, discovery không có resource, hoặc target bị dropped khi relabel. `up` **không có series** cho target ấy.
- **Target DOWN:** target tồn tại và scrape gần nhất thất bại. Prometheus thường tạo `up=0` cho target này, đồng thời ghi error text/timestamps.
- **Target UP:** scrape gần nhất thành công (`up=1`) nhưng **không bảo đảm** exporter phát mọi metric mà dashboard cần.

Đừng dùng `up==0` để phát hiện mọi workload bị mất: nếu target biến mất khỏi discovery, không còn series để so `up=0`, cần kết hợp expected target inventory hoặc `absent`/`absent_over_time` trong context đúng.

### 14.4. Bảng quyết định theo HTTP status

```text
404 → URL path sai hoặc reverse-proxy không route metrics.
401 → thiếu/hết hạn/sai token, Basic credentials, OAuth2 token.
403 → identity đã được nhận nhưng quyền/scope/policy chưa đủ.
503 → upstream không ready/quá tải/Service selector/proxy.
200 + parse error → nội dung không phải Prometheus exposition hợp lệ.
```

Một số security gateways cố tình trả 404 thay vì 403 để che thông tin. Vì vậy status chỉ định hướng điều tra; dùng app/proxy logs để xác minh.

### 14.5. Lỗi TLS không sửa bằng thay path

TLS handshake xảy ra **trước** GET path, nên một cert không tin cậy vẫn lỗi cho dù `/metrics` đúng. Ngược lại HTTP 404 nghĩa là bạn **đã qua kết nối/handshake** và server trả response, nên ưu tiên sửa route/path.

### 14.6. Khi target bị Dropped, xem input relabel

Ví dụ:

```yaml
- action: keep
  source_labels: [__meta_kubernetes_pod_container_port_name]
  regex: metrics
```

Nếu Pod khai port name `telemetry`, target bị drop. Sửa manifest/monitor để dùng cùng tên hoặc update regex có chủ đích. **Không** thêm `regex: '.*'` chỉ để mọi targets xuất hiện — nó có thể scrape nhầm admin/debug ports.

## 15. Công cụ quan sát: kubectl, Prometheus API, promtool

### 15.1. Kiểm tra Kubernetes resources ở lớp đúng

```bash
kubectl -n apps get pods -l app=payments-api -o wide
kubectl -n apps get pods -l app=payments-api --show-labels
kubectl -n apps get svc payments-api-metrics -o yaml
kubectl -n apps get endpointslice \
  -l kubernetes.io/service-name=payments-api-metrics -o yaml

kubectl -n monitoring get servicemonitor payments-api -o yaml
kubectl -n monitoring get podmonitor payments-api -o yaml
kubectl -n monitoring get prometheus -o yaml
```

Hai lệnh monitor chỉ dùng khi resource **thật sự tồn tại**; có thể chỉ ServiceMonitor **hoặc** PodMonitor. Đừng coi `NotFound` trên PodMonitor là lỗi nếu kiến trúc chỉ dùng ServiceMonitor.

### 15.2. Xác minh các cổng trong Pod và Service

```bash
kubectl -n apps get pod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{range .spec.containers[*].ports[*]}{.name}{":"}{.containerPort}{" "}{end}{"\n"}{end}'

kubectl -n apps get svc payments-api-metrics \
  -o jsonpath='{range .spec.ports[*]}{.name}{":"}{.port}{"->"}{.targetPort}{"\n"}{end}'
```

Với ví dụ, mong đợi `metrics:9404` ở Pod và `metrics:9100->metrics` ở Service. Nếu named port không tồn tại, mapping Service và PodMonitor khó hoạt động đúng.

### 15.3. Kiểm tra tên/namespace của ServiceMonitor

```bash
kubectl -n monitoring get servicemonitor payments-api \
  -o jsonpath='{.metadata.labels}{"\n"}{.spec.selector}{"\n"}{.spec.namespaceSelector}{"\n"}'

kubectl -n monitoring get prometheus platform \
  -o jsonpath='{.spec.serviceMonitorSelector}{"\n"}{.spec.serviceMonitorNamespaceSelector}{"\n"}'
```

`serviceMonitorNamespaceSelector` của Prometheus CR chọn namespace monitor, trong khi `ServiceMonitor.spec.namespaceSelector` chọn Service namespaces. Kiểm tra hai khái niệm riêng.

### 15.4. Kiểm tra cấu hình Prometheus đã được áp dụng

```bash
# Trên máy/Pod được phép truy cập Prometheus:
promtool check config /etc/prometheus/prometheus.yml

# HTTP API chạy ở Prometheus server, quyền truy cập đã được kiểm soát.
curl -fsS 'http://localhost:9090/api/v1/status/config'
curl -fsS 'http://localhost:9090/api/v1/targets'
```

`promtool check config` chỉ kiểm tra tính hợp lệ cấu hình; **không thể biết** Pod đang listen 9404, token có quyền đọc metrics hoặc CA hợp lệ. Operator có thể tạo config ở Secret/volume do nó quản lý; đừng tưởng file YAML local bạn vừa sửa đã được nạp.

### 15.5. Dùng `/api/v1/targets` với phân loại targets

Trong Prometheus API/UI Targets, xem:

- `scrapeUrl`: URL có đúng `scheme://host:port/path` không?
- `labels`: `job`, `instance`, `namespace`, `pod` cuối cùng đúng không?
- `health` và `lastError`: lỗi cụ thể là network, TLS, HTTP hay parse?
- `lastScrape`, `lastScrapeDuration`: scrape cuối cùng khi nào, có timeout không?
- `discoveredLabels`/Service Discovery UI: labels `__meta_*` nào đã có để relabel?
- Dropped targets retention: có thể không hiển thị mọi target bị drop nếu giới hạn cấu hình.

### 15.6. Query PromQL để chẩn đoán

```promql
# Tình trạng scrape hiện tại của workload:
up{namespace="apps", job=~".*payments.*"}

# Số lần scrape thành công gần đây:
count_over_time(up{namespace="apps", job=~".*payments.*"}[10m])

# Thời lượng scrape, hữu ích khi sát timeout:
scrape_duration_seconds{namespace="apps", job=~".*payments.*"}

# Số samples trả về trước relabeling:
scrape_samples_scraped{namespace="apps", job=~".*payments.*"}

# Samples sau metric relabeling, nếu exporter/version xuất metric:
scrape_samples_post_metric_relabeling{namespace="apps", job=~".*payments.*"}

# Query kiểm tra endpoint exporter thật sự có metric:
http_requests_total{namespace="apps"}
```

Các tên metric sau `up` có thể không tồn tại với workload cụ thể; `http_requests_total` là ví dụ ứng dụng, không tự sinh bởi Kubernetes. Operator-generated labels `job`/`namespace` phụ thuộc config; điều chỉnh selectors sau khi nhìn actual target labels.

### 15.7. `up` không có thì sao?

`up==0` bắt **target được discovered và scrape thất bại**, nhưng không bắt target **không tồn tại**. Khi cần kiểm tra expected inventory:

```promql
absent(up{namespace="apps", job="payments-api"})
```

Lệnh chỉ trả một series nếu **toàn bộ selector** vắng ở thời điểm đánh giá; nó **không** tự phát hiện một Pod bất kỳ thiếu trong một nhóm khi các Pods khác vẫn có `up`. Cần inventory kỳ vọng (ví dụ kube-state-metrics/Deployment ready replicas) để kiểm tra thiếu **từng Pod**.

### 15.8. `promtool check service-discovery` có phạm vi riêng

`promtool check service-discovery` giúp kiểm tra **discovery và target relabeling** của một job từ Prometheus config, nếu binary/version hỗ trợ. Nó **không** xác nhận workload TLS/Bearer auth hay nội dung metrics nếu bạn không thực hiện scrape thật.

Với Operator, job config được sinh tự động; muốn dùng promtool thì cần **đúng generated scrape config**, không chỉ ServiceMonitor YAML. Không sửa files Operator quản lý trực tiếp để làm công cụ debug chạy.

### 15.9. Không lộ Secret khi debug

`kubectl get secret -o yaml` có thể hiển thị nội dung base64; base64 **không phải mã hóa bí mật**. Nếu chỉ cần xác minh Secret/key có tồn tại, dùng metadata/key names dưới quyền phù hợp, không copy token/cert private keys vào log, issue tracker hoặc đoạn chat.

Khi cần đo request bằng curl, đừng đặt token thật ngay trên command line có thể lưu shell history/process listing; dùng Secret mount, file permissions và cơ chế redaction do tổ chức cho phép.

## 16. Thiết kế vận hành: scrape interval, replicas, labels và cardinality

### 16.1. Một target cho mỗi Pod, không phải một target cho cả Service

Giả sử workload có ba Pods, mỗi Pod trả:

```text
http_requests_total{status="200"} 1000
http_requests_total{status="500"} 10
```

Nếu scrape Pod IP riêng, Prometheus có các series:

```text
http_requests_total{pod="payments-1",instance="10.42.1.25:9404",status="200"}
http_requests_total{pod="payments-2",instance="10.42.2.19:9404",status="200"}
http_requests_total{pod="payments-3",instance="10.42.3.22:9404",status="200"}
```

Khi cần aggregate:

```promql
sum by (namespace, job, status) (
  rate(http_requests_total{namespace="apps"}[5m])
)
```

Nếu scrape một `Service DNS:9100` mà Service load balance từng scrape đến Pod ngẫu nhiên, bạn không có chuỗi Counter riêng cho từng Pod, và lần scrape kế tiếp có thể lấy Counter từ process khác. Điều này tạo những “Counter resets” giả, lệch throughput và thiếu per-pod diagnostics.

### 16.2. `instance` không nên được normalize thành Service name chung

Phản ví dụ:

```yaml
relabel_configs:
  - target_label: instance
    replacement: payments-api
```

Nếu áp rule này cho **mọi backend Pod** và không còn một nhãn nào khác phân biệt, nhiều targets có thể phát các time series **cùng label set**, tạo collisions/duplicate samples. Nếu vẫn có `pod` label khác nhau, có thể tránh trùng nhưng `instance` đã mất vai trò target identity chuẩn và dashboard cần điều chỉnh.

Nên giữ `namespace`/`pod`/`instance` hoặc một khóa ổn định nhưng unique thích hợp. Khi muốn tổng hợp theo Service, dùng **PromQL aggregation** hay recording rules, không xóa labels rồi tưởng đã sum.

### 16.3. Mức scrape nên dựa trên nhu cầu vận hành

```yaml
endpoints:
  - port: metrics
    path: /internal/metrics
    interval: 30s
    scrapeTimeout: 10s
```

Một ServiceMonitor có interval 30s, hai Pods, mỗi Pod xuất 8.000 samples:

```text
2 Pods × 8,000 samples / 30s
≈ 533 samples/s (chưa tính churn/overhead)
```

Nếu bạn vô tình có cả PodMonitor khác scrape cùng endpoint 15s, khối lượng có thể tăng mạnh và dữ liệu từ hai jobs khác labels có thể bị double-count khi query. Trước khi tăng `interval`, kiểm tra alert latency/SLO requirements.

### 16.4. Độ trễ ứng dụng và scrape timeout

`scrape_duration_seconds` tăng tới gần `scrape_timeout` có thể do exporter tốn CPU tạo metrics hoặc quá nhiều labels/histogram buckets. Nếu tiếp tục tăng timeout không giới hạn, khi workload bị quá tải Prometheus sẽ duy trì nhiều requests lâu hơn.

Khắc phục:

- Dùng instrumentation giảm labels không có ý nghĩa như `request_id`, `session_id`.
- Không liệt kê toàn bộ DB rows/users trong exposition.
- Exporter cần phục vụ metrics nhanh, tránh query database rất nặng mỗi scrape.
- Cân đối interval/timeout/number of targets.
- Theo dõi `scrape_samples_scraped`, `scrape_duration_seconds`, target health.

### 16.5. Đừng để metrics endpoint phụ thuộc login người dùng

Một trang `/metrics` qua Ingress có SSO/MFA redirect không phù hợp cho Prometheus headless HTTP client. Dùng **metrics-specific endpoint** ở đường nội bộ, bảo vệ bằng bearer/mTLS/network policy, tránh đưa cookie phiên người dùng vào scrape job.

### 16.6. Multi-namespace và tenancy

Nếu Prometheus cluster-wide có thể chọn Services ở nhiều namespaces, phải quản lý:

- Prometheus CR `serviceMonitorSelector`/`serviceMonitorNamespaceSelector`.
- ServiceMonitor `namespaceSelector`/Service labels.
- RBAC watch/list namespace/resources phù hợp.
- Quyền tạo ServiceMonitor/PodMonitor trong tenant namespaces.
- Credential/token endpoints của từng tenant, không reuse admin token.
- Label injection `namespace` để query/alert có identity đúng.

**Một ServiceMonitor dùng selector quá rộng** có thể scrape nhầm endpoints trong namespace khác, tạo network load và làm rò metrics. Nên chọn labels cụ thể, kiểm tra generated targets và áp governance.

### 16.7. Namespace và Pod metadata labels

Ví dụ với raw discovery:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

Hai labels này hỗ trợ:

```promql
sum by (namespace, pod) (
  rate(container_http_requests_total[5m])
)
```

Metric name là ví dụ; đừng copy biểu thức khi exporter của bạn không có metric đó. Gắn labels từ discovery khác với instrumentation gắn nhãn per-request quá chi tiết.

### 16.8. Khi mục tiêu là giám sát Service availability

Scrape per-Pod metrics giúp hiểu **từng instance**; nhưng không tự kiểm chứng một client có thể truy cập **Service DNS/Ingress** và nhận HTTP 200 end-to-end. Nếu cần kiểm tra availability của Service, có thể dùng **blackbox probing** song song; đừng thay per-Pod metrics bằng một lần scrape Service ClusterIP ngẫu nhiên.

### 16.9. Observability của chính Prometheus

Ngoài `up`/scrape errors, theo dõi:

- `prometheus_sd_discovered_targets` hoặc chỉ số service discovery khả dụng theo version.
- `prometheus_target_scrape_pool_sync_total` và lỗi config/SD nếu phiên bản có.
- `prometheus_tsdb_head_series`, memory và ingest throughput.
- Count active targets, dropped targets.
- CPU/network để scrape endpoint trả payload lớn.
- Remote-write queue nếu Prometheus có gửi tới backend tập trung.

**Tên metrics Prometheus tự giám sát có thể thay đổi theo phiên bản**; luôn xem `/metrics` của chính binary, không coi danh sách này là schema ổn định tuyệt đối.

## 17. Runbook rollout thay đổi metrics endpoint

### 17.1. Trước khi đổi cổng hoặc path

Giả sử team đổi metrics từ `:9404/internal/metrics` sang `:9500/metrics`:

1. Kiểm tra app phiên bản mới **thực sự lắng nghe 9500 và trả metrics hợp lệ**.
2. Đổi Pod container port declaration (giữ tên `metrics` nếu muốn).
3. Giữ Service `targetPort: metrics` để trỏ theo tên; không bắt buộc đổi `Service.port`/`name` nếu clients không cần.
4. Đổi `ServiceMonitor.endpoints.path` thành `/metrics`; `port: metrics` vẫn đúng.
5. Với PodMonitor, `podMetricsEndpoints.port: metrics` vẫn đúng; đổi `path`.
6. Nếu dùng raw SD và `metrics_path`/`keep port name`, cập nhật path nhưng named-port rule vẫn match.
7. Kiểm tra HTTPS cert/SAN/tokens và NetworkPolicy có cho phép **TCP/9500** không.
8. Triển khai theo thứ tự tương thích với rolling update, tránh để Prometheus truy cập path cũ ở Pod mới quá lâu.
9. Xem Targets UI: có bao nhiêu Pods UP/DOWN trong rollout; so series trước/sau.
10. Có rollback path/port và ứng dụng đã triển khai nếu tỷ lệ DOWN vượt ngưỡng.

### 17.2. Vì sao đổi container port nhưng giữ tên lại dễ hơn?

Với Kubernetes:

```text
Deployment Pod:
  metrics: 9404 → metrics: 9500

Service:
  name: metrics, port: 9100, targetPort: metrics  (không đổi)

ServiceMonitor:
  endpoints.port: metrics  (không đổi)

PodMonitor:
  podMetricsEndpoints.port: metrics  (không đổi)
```

Nhưng **app listener và NetworkPolicy** vẫn phải đổi. Named port là công cụ giảm coupling cấu hình, không làm phép màu biến 9500 thành 9404.

### 17.3. Khi rollout chuyển HTTP sang HTTPS

1. Cấp certificate server phù hợp với **cách Prometheus target Pods/Service**.
2. Cấu hình listener/proxy HTTPS ở cổng dự kiến.
3. Đảm bảo Prometheus tin CA và kiểm tra `server_name` đúng.
4. Mount client cert/key nếu workload bật mTLS; cấp Secret đúng namespace/đường dẫn.
5. Cập nhật `scheme: https` ở ServiceMonitor/PodMonitor hoặc scrape job.
6. Canaries: kiểm tra một vài Pods và Prometheus targets trước khi đổi toàn bộ.
7. Không bật `insecureSkipVerify` rồi bỏ qua yêu cầu SAN/cert trust.

Một rollout thiếu đồng bộ có thể có cả HTTP Pods và HTTPS Pods phía sau cùng một Service port, khiến Prometheus thay phiên thành công/thất bại. Cần chiến lược chuyển đổi có compatibility window hoặc versioned metrics port/service.

### 17.4. Khi rotate Bearer token

1. Tạo token mới với đúng scope/expiry/audience.
2. Cho workload nhận token mới trước hoặc đồng thời theo cơ chế có overlap.
3. Thay Secret reference hoặc Secret value, xác minh Operator/sender đã thấy credential mới.
4. Quan sát HTTP `401`/`403` ở Targets và app logs; không tự cho rằng Secret vừa update là Prometheus đã dùng.
5. Revoke token cũ khi mọi endpoints đã nhận được token mới, có kế hoạch rollback nếu auth policy thay đổi.

Không đưa token vào `kubectl annotate` hoặc shell arguments dễ log ra ngoài.

### 17.5. Khi đổi từ Endpoints sang EndpointSlice discovery

Kubernetes Endpoints API deprecated trong v1.33+, nên có thể có kế hoạch chuyển sang EndpointSlices:

- Xác nhận Prometheus hỗ trợ `role: endpointslice` trong version đang chạy.
- Cấp RBAC `list/watch endpointslices.discovery.k8s.io` và các resources liên quan.
- Đổi meta-label selectors cho port/service sang **EndpointSlice equivalents**; tên `__meta_kubernetes_endpoints_*` không đồng nhất `__meta_kubernetes_endpointslice_*`.
- Test số targets trước/sau và tránh hai jobs `endpoints`/`endpointslice` cùng scrape trùng lâu.
- Quan sát Ready endpoints, retained labels và route đến đúng backend ports.

### 17.6. Không reload config thay thế việc xác minh target

`promtool check config` exit 0 + Prometheus reload thành công chỉ xác minh cấu hình có thể được parse/nạp. **Sau reload bắt buộc nhìn Targets UI** và kiểm tra HTTP response của từng nhóm workloads được thay đổi; một selector hợp lệ nhưng không match gì vẫn không có target.

### 17.7. Nếu incident xảy ra giữa rollout

```text
Không có target → quay về selector/CR/port mapping trước.
404              → kiểm tra app version/metrics path, rollback path nếu cần.
401/403          → kiểm tra token overlap/receiver auth policy.
x509             → giữ TLS verification, sửa CA/SAN/cert rollout.
Timeout          → network policy/Service mesh/listener/CPU và scrape timeout.
Parse errors     → metrics exporter/library/protocol version.
```

Ghi lại mốc triển khai, các target groups bị ảnh hưởng, thời lượng gap và các metrics liên quan để điều chỉnh cảnh báo no-data. Không coi `up=0` của một Pod vừa bị terminating là kết quả đáng hoảng nếu rolling update và expected target inventory được kiểm soát, nhưng cũng không bỏ qua gap kéo dài.

### 17.8. Rollback phải xử lý cả configuration và runtime

Nếu trước rollout có `path=/internal/metrics`, app mới đổi sang `/metrics`, chỉ rollback một bên có thể lại tạo 404. Cần **một bộ version/cặp cấu hình tương thích** giữa app listener, Service mapping, monitor path/scheme, NetworkPolicy và auth credentials.

## 18. Lab: từ Pod metrics port đến Prometheus target UP

> **Chỉ thực hành trong namespace/cluster lab được ủy quyền.** Bài minh họa các manifest/commands nhưng **không giả định** workspace đã có Kubernetes cluster, Prometheus Operator, Secrets hay exporter đúng path. Không tạo Secret/token thật trong ví dụ, không công khai metrics/NodePort, và không tắt xác minh TLS để làm bài đạt.

### 18.1. Sơ đồ lab

```text
Namespace: apps

Deployment: payments-api
  Pod A:       :8080   API
               :9404   /internal/metrics   (named port "metrics")
  Pod B:       :8080   API
               :9404   /internal/metrics
        │
        ▼
Service payments-api-metrics:
  name: metrics, port: 9100, targetPort: metrics
        │
        ▼
EndpointSlice:
  2 backend addresses × 9404

Namespace: monitoring

ServiceMonitor payments-api:
  selector: {app: payments-api, monitoring: enabled}
  namespaceSelector: apps
  endpoints: {port: metrics, path: /internal/metrics}
        │
        ▼
Prometheus CR chọn ServiceMonitor
        │
        ▼
Prometheus /targets: 2 endpoints UP (nếu app/network/auth đúng)
```

### 18.2. Chuẩn bị cluster

Yêu cầu:

1. Một Kubernetes lab có `kubectl` kết nối đúng context.
2. Prometheus Operator đã cài CRDs `ServiceMonitor`/`PodMonitor` và một Prometheus CR đang chạy.
3. Một exporter/app test có thể phục vụ Prometheus exposition tại `/internal/metrics` trên TCP/9404. Nếu image chuẩn của exporter chỉ phục vụ `/metrics` trên 9100, phải **điều chỉnh ví dụ theo listener thật**, không dùng manifest giả định để kết luận sản phẩm hỏng.
4. Quyền tạo resources trong lab namespaces và xem Prometheus UI/Targets.
5. Nếu muốn thử Bearer/HTTPS, một metrics endpoint test hỗ trợ chúng và credentials/certs do lab cấp.

**Không dùng image `example.invalid/...` trong phần mẫu deployment để deploy thật**, vì nó không phải registry image có thể pull. Thay bằng image đã được tổ chức phê duyệt và xác minh port/path.

### 18.3. Kiểm tra listener trước khi tạo monitor

Sau khi triển khai exporter lab, kiểm tra:

```bash
kubectl -n apps get pods -l app=payments-api -o wide
kubectl -n apps get pods -l app=payments-api --show-labels
kubectl -n apps describe pod <pod-name>
```

Thay `<pod-name>` bằng tên Pod thật (không copy nguyên placeholder). Kiểm tra logs nếu app không listen 9404; `containerPort` không đủ làm chứng cứ listener hoạt động.

### 18.4. Kiểm tra Service/EndpointSlice

```bash
kubectl -n apps get service payments-api-metrics -o yaml
kubectl -n apps get endpointslice \
  -l kubernetes.io/service-name=payments-api-metrics -o wide
```

Đối chiếu:

- Service `port.name=metrics` và `port=9100`.
- `targetPort=metrics`.
- EndpointSlice backend `port=9404`.
- Endpoint addresses trùng Pods dự kiến và readiness đúng.

Nếu EndpointSlice không có endpoints, kiểm tra `Service.spec.selector` đối với **Pod labels** và Pod readiness; đừng chỉ thử curl Service DNS liên tục.

### 18.5. Kiểm tra ServiceMonitor và selectors

```bash
kubectl -n monitoring get servicemonitor -o wide
kubectl -n monitoring get servicemonitor payments-api -o yaml
kubectl -n monitoring get prometheus platform -o yaml
```

Tìm sự khớp:

```text
Prometheus.serviceMonitorSelector → metadata.labels của ServiceMonitor.
ServiceMonitor.namespaceSelector → namespace chứa Service (apps).
ServiceMonitor.selector          → metadata.labels của Service.
Service.selector                 → metadata.labels của Pod.
ServiceMonitor.endpoints.port    → Service.spec.ports[].name = metrics.
```

Nếu tất cả match mà vẫn không có target, kiểm tra Operator controller/reconciliation, RBAC service account và generated scrape config.

### 18.6. Xem Prometheus Targets UI và API

Truy cập UI thông qua phương thức bảo mật mà nền tảng cho phép (Service/Ingress đã cấu hình hoặc port-forward lab):

```bash
# Ví dụ CHỈ nếu Service Prometheus của lab có tên và port phù hợp.
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

Sau đó mở `http://127.0.0.1:9090/targets` hoặc:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Mục tiêu: **hai targets per Pod** (nếu deployment 2 replicas và mỗi Pod một metrics endpoint), URL tương ứng `:9404/internal/metrics`, state `UP`. Nếu PodMonitor cũng đang scrape cùng targets, có thể thấy nhiều targets hơn — cần xác minh có intentional duplicate hay không.

### 18.7. Thử lỗi path có kiểm soát

Trên một ServiceMonitor **lab** có owner, đổi path từ `/internal/metrics` sang `/does-not-exist` và xem target `DOWN` với HTTP 404. Sau đó khôi phục path đúng. Không dùng production workloads.

Lập bảng:

| Trạng thái | URL path | Expected |
|---|---|---|
| Baseline | `/internal/metrics` | UP, nếu exporter đúng |
| Thử lỗi | `/does-not-exist` | 404 / DOWN |
| Khôi phục | `/internal/metrics` | UP sau next scrape |

**Không thay port để chữa 404** nếu TCP/HTTPS đã kết nối và status cho thấy path sai. Tập trung đổi đúng thành phần.

### 18.8. Thử lỗi named port

Ở ServiceMonitor lab đổi `endpoints.port: metrics` thành `endpoints.port: not-exist`; kiểm tra trong Service Discovery/Targets rằng target có thể biến mất hoặc bị drop. Khôi phục thành `metrics`.

Điểm học: đây **không phải lỗi HTTP 404** vì scrape job có thể chưa có URL để request.

### 18.9. Thử PodMonitor thay ServiceMonitor

Nếu lab đã có ServiceMonitor, **tạm ngừng chọn** ServiceMonitor trong môi trường thử hoặc dùng job/labels khác cho mục đích so sánh, tránh double scrape không chủ ý. Triển khai PodMonitor chọn `app: payments-api` và `podMetricsEndpoints.port: metrics`. Xác nhận:

- Tạo per-Pod targets trực tiếp.
- Không phụ thuộc Service metadata labels.
- Vẫn phụ thuộc declared Pod port name và network reachability.

Không đồng thời lưu hai bản metrics cùng label sets mà không biết tác động đến remote TSDB.

### 18.10. Thử Bearer authentication

Nếu app test hỗ trợ token, bật auth trên metrics listener rồi:

1. Không cấu hình token tại monitor → dự kiến `401` hoặc `403`, tùy gateway.
2. Tạo **lab Secret** chứa token reader bằng phương pháp quản trị an toàn, không ghi token trong Markdown.
3. Thêm `authorization.credentials.name/key` theo schema monitor.
4. Kiểm tra Operator reconciliation, Prometheus scrape UP.
5. Rotate lab token, xác minh scrape vẫn khỏe sau khi cấu hình đã cập nhật.

Nếu app test **không hỗ trợ auth**, không tự dựng một auth example và coi đã test; dùng phần lý thuyết hoặc proxy lab đúng giao thức.

### 18.11. Thử HTTPS/mTLS

Chỉ với endpoint đã có HTTPS:

1. Kiểm tra certificate SAN và CA trust.
2. Đặt `scheme: https`, `tlsConfig.ca` và `serverName` phù hợp.
3. Nếu mTLS, cung cấp client cert/key bằng Secret refs phù hợp CRD.
4. Khi có lỗi `x509`, kiểm tra CA/SNI/SAN mà không tắt `insecureSkipVerify`.
5. Khi TLS thành công nhưng 401, quay lại auth HTTP, không đổi certificate vô cớ.

### 18.12. Thử NetworkPolicy trong lab

Từ Pod diagnostic được ủy quyền:

```bash
# Chỉ khi có binary curl trong Pod và user được phép exec.
kubectl -n monitoring exec <diagnostic-pod> -- \
  curl -v --max-time 10 http://payments-api-metrics.apps.svc:9100/internal/metrics
```

Nếu không có diagnostic Pod, dùng phương pháp của team platform, đừng tự triển khai privileged Pod tùy tiện. Kết quả qua Service DNS có thể đi tới một Pod; để kiểm chứng per-Pod, cần test từng Pod IP/endpoints theo chính sách mạng.

### 18.13. Kiểm tra metrics qua PromQL

```promql
up{namespace="apps"}

count by (job, namespace, instance) (
  up{namespace="apps"}
)

scrape_samples_scraped{namespace="apps"}

scrape_duration_seconds{namespace="apps"}
```

Nếu không có label `namespace`, nhìn actual target labels và sửa selector. Quan trọng là xác định **đúng số Pods** và không có hai jobs scrape cùng metrics endpoint với labels chồng lấn ngoài ý muốn.

### 18.14. Kết quả cần ghi vào biên bản lab

| Kiểm tra | Baseline mong đợi | Bằng chứng |
|---|---|---|
| Pod container port | `metrics:9404` | Pod spec + listener logs |
| Service mapping | `metrics:9100 → metrics:9404` | Service + EndpointSlice |
| ServiceMonitor selected | Có | Prometheus CR selectors + generated config |
| Target URLs | `:9404/internal/metrics` | Targets UI/API |
| Target health | UP khi network/path/auth/TLS đúng | `up=1` + last error empty |
| Path sai | 404 và DOWN | Targets lastError |
| Port name sai | No target/dropped target | Service discovery |
| Missing auth | 401/403 | Workload logs + Targets |
| CA/SAN mismatch | x509/handshake fail | TLS diagnostic |
| Duplicate monitor | 2 jobs cho cùng endpoint | Targets labels và counts |

### 18.15. Tiêu chí đạt

Người học tự giải thích được **vì sao Service port 9100 và Pod port 9404 đều đúng**, chọn được `ServiceMonitor.endpoints.port: metrics` hoặc `PodMonitor.podMetricsEndpoints.port: metrics` theo đúng schema, xác định path/scheme/auth bằng dữ liệu, và chứng minh Prometheus scrape **từng Pod** thành công mà không cần mở NodePort công khai.

## 19. Hai mươi bài tập có lời giải

**Quy ước:** workload mẫu có hai Pods, mỗi Pod lắng nghe `9404` (tên `metrics`) và trả Prometheus metrics tại `/internal/metrics`; Service tên `payments-api-metrics` ở `apps` có `port.name=metrics`, `port=9100`, `targetPort=metrics`. Giả sử Prometheus Operator đã chọn các monitors trừ khi đề nói khác.

### 19.1. Bài 1 — phân biệt ba con số cổng

Trong manifest:

```yaml
# Pod:
containerPort: 9404

# Service:
ports:
  - name: metrics
    port: 9100
    targetPort: metrics
```

**Hỏi:** nếu Prometheus scrape từng backend Pod qua EndpointSlice, URL nên dùng port nào? Một client gọi Service DNS nên dùng port nào?

**Lời giải:** per-Pod target dùng **Pod/EndpointSlice backend port 9404**, còn client gọi Service DNS dùng **Service port 9100**. Kubernetes Service ánh xạ 9100 tới container port có tên metrics, ở đây là 9404.

### 19.2. Bài 2 — `ServiceMonitor.endpoints.port`

Một ServiceMonitor đặt:

```yaml
endpoints:
  - port: "9404"
```

trong khi `Service.spec.ports[].name=metrics`. Có đúng không?

**Lời giải:** **không**. Trong ServiceMonitor, `endpoints.port` là **tên Service port**, không phải số backend containerPort. Đổi thành `port: metrics`. Nếu target chưa từng được tạo, không điều tra HTTP 401/404 trước.

### 19.3. Bài 3 — `PodMonitor` có giống ServiceMonitor không?

Pod khai:

```yaml
ports:
  - name: metrics
    containerPort: 9404
```

**Hỏi:** `PodMonitor.podMetricsEndpoints.port` nên là gì?

**Lời giải:** `port: metrics`, tham chiếu **tên declared Pod/container port**, không phải tên Service port. Có thể dùng `portNumber: 9404` nếu Operator CRD phiên bản đó hỗ trợ và Pod **khai** containerPort 9404.

### 19.4. Bài 4 — Service port name đổi

Service port name đổi từ `metrics` thành `telemetry`, vẫn `port=9100,targetPort=metrics`. Pod port name giữ `metrics`. Đang có ServiceMonitor và PodMonitor đều dùng `port: metrics`. Cần đổi cái nào?

**Lời giải:** **ServiceMonitor** phải đổi `endpoints.port: telemetry` vì nó chọn Service port name. **PodMonitor** vẫn dùng `podMetricsEndpoints.port: metrics` vì nó chọn Pod port name. Service traffic vẫn route qua backend named port metrics nếu mappings đúng.

### 19.5. Bài 5 — có ServiceMonitor nhưng không target

ServiceMonitor selector:

```yaml
selector:
  matchLabels:
    monitoring: enabled
```

Pod có `monitoring=enabled` nhưng **Service chỉ có `app=payments-api`**. Vì sao không có targets?

**Lời giải:** ServiceMonitor `spec.selector` match **Service.metadata.labels**, không phải Pod labels. Gắn label cần thiết lên Service theo quản trị hoặc sửa selector cho match Service, sau đó kiểm tra Service `spec.selector` chọn Pods. Đây là lỗi discovery/selection, không phải URL path.

### 19.6. Bài 6 — Prometheus CR không chọn ServiceMonitor

ServiceMonitor metadata:

```yaml
labels:
  team: payments
```

Prometheus CR:

```yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
```

**Hỏi:** ServiceMonitor được Prometheus chọn không?

**Lời giải:** **không**, trừ khi ServiceMonitor còn có `release: monitoring-stack` thực tế. Thêm/sửa labels của ServiceMonitor hoặc CR selector theo chính sách. `ServiceMonitor.spec.selector` match Service labels là bước **khác**.

### 19.7. Bài 7 — khác hai namespace selectors

Prometheus CR và ServiceMonitor ở namespace `monitoring`, Service ở `apps`. ServiceMonitor có:

```yaml
namespaceSelector:
  matchNames: [apps]
```

**Hỏi:** có cần bắt buộc đổi `Prometheus.spec.serviceMonitorNamespaceSelector` sang `apps` không?

**Lời giải:** **không**. Prometheus `serviceMonitorNamespaceSelector` chọn **namespace chứa ServiceMonitor objects**; ở đây là monitoring. `ServiceMonitor.spec.namespaceSelector` chọn **namespace chứa Services** được scrape, ở đây apps. Kiểm tra Operator policy cross-namespace và RBAC nếu vẫn không có targets.

### 19.8. Bài 8 — target được phát hiện nhưng DOWN vì HTTP 404

Prometheus target tồn tại, TCP connect tốt nhưng status `DOWN` với HTTP 404. URL hiển thị `http://10.42.1.25:9404/metrics`, ứng dụng chỉ expose `/internal/metrics`.

**Lời giải:** sửa `metrics_path` ở raw scrape job hoặc `path` ở ServiceMonitor/PodMonitor thành `/internal/metrics`. Không thay token, CA hay RBAC Kubernetes discovery để sửa lỗi 404 khi request đang tới đúng Pod/port.

### 19.9. Bài 9 — `scheme: https` với HTTP listener

App đang listen HTTP plaintext ở 9404. Monitor dùng `scheme: https`. Kết quả có thể thế nào?

**Lời giải:** TLS handshake/protocol error trước HTTP request, không phải 404. Chỉ đổi `scheme: http` nếu endpoint chủ đích là HTTP và security policy cho phép; hoặc bật HTTPS đúng ở app/proxy trước khi dùng `https`. Không thể bật TLS chỉ bằng config Prometheus.

### 19.10. Bài 10 — certificate SAN chỉ chứa Service DNS

Prometheus target URL là `https://10.42.1.25:9404/internal/metrics`, cert có SAN `payments-api-metrics.apps.svc.cluster.local` nhưng không có IP SAN. Lỗi?

**Lời giải:** có thể gặp `x509: certificate is valid for ... not 10.42.1.25`. Cần cert hợp lệ cho identity dùng khi kết nối hoặc cấu hình `tls_config.server_name` phù hợp trust model, với toàn bộ Pod backends trình chứng chỉ hợp lệ. Không dùng `insecure_skip_verify: true` để kết thúc xử lý.

### 19.11. Bài 11 — Kubernetes RBAC và HTTP 401

Prometheus SA đã có quyền `list/watch pods` và targets được discovered. Mọi target trả HTTP 401. Tăng ClusterRole lên admin có giải quyết chắc không?

**Lời giải:** **không**. RBAC list/watch phục vụ Kubernetes API discovery. HTTP 401 của metrics endpoint là **xác thực workload**; kiểm tra Bearer/Basic/OAuth2, Secret references, audience/scope/expiry. Cấp Kubernetes admin quyền chỉ tạo rủi ro bảo mật không liên quan.

### 19.12. Bài 12 — Authorization credentials với ServiceMonitor

Một kỹ sư copy cấu hình Prometheus thuần:

```yaml
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/secrets/token
```

vào `ServiceMonitor.spec.endpoints[]` mà không có Secret selector. Có nên dùng nguyên như vậy?

**Lời giải:** **không**, vì ServiceMonitor `authorization` dùng **SafeAuthorization với SecretKeySelector**, thông thường:

```yaml
authorization:
  type: Bearer
  credentials:
    name: metrics-scrape-token
    key: token
```

Secret cần nằm ở namespace được Operator yêu cầu (thường **cùng namespace monitor**) và có key đúng; xác minh CRD/version và operator policy. `credentials_file` là cấu hình khác dành cho Prometheus scrape config thuần.

### 19.13. Bài 13 — vì sao cần cả CA và Bearer token?

HTTPS metrics endpoint đã được Prometheus tin CA nhưng trả 403. Bạn vừa đổi CA, `x509` đã hết, nhưng HTTP 403 vẫn còn. Cần làm gì?

**Lời giải:** CA giải quyết **TLS server identity**, Bearer token/scope hoặc policy giải quyết **HTTP authorization**. Lúc này TLS đã qua; kiểm tra token audience/expiry/permissions, metrics gateway policy hoặc mTLS client identity nếu endpoint dùng nhiều lớp bảo vệ. Không lặp lại thao tác thay CA khi lỗi đã chuyển từ x509 sang 403.

### 19.14. Bài 14 — ClusterIP có thay thế per-Pod scrape?

Workload có ba replicas cùng trả Counter `http_requests_total`; Prometheus scrape `payments-api-metrics.apps.svc:9100` mỗi 15 giây qua ClusterIP load balancing. Có thể dùng rate chính xác cho từng Pod không?

**Lời giải:** **không**. Service có thể chuyển mỗi request đến Pod khác nhưng Prometheus thấy **một target identity** Service DNS, làm Counter của các processes bị trộn và sinh resets giả. Dùng `ServiceMonitor`/`PodMonitor` per-Pod endpoints hoặc một exporter **tổng hợp metrics đúng** đã được thiết kế riêng; không cho rằng load balancing tự aggregate Counter.

### 19.15. Bài 15 — `role: endpointslice` thiếu quyền

Prometheus dùng `kubernetes_sd_configs.role=endpointslice`, đã có `get/list/watch pods` nhưng Kubernetes API trả `forbidden: cannot list resource endpointslices`.

**Lời giải:** thêm quyền tối thiểu `get/list/watch endpointslices` trong API group `discovery.k8s.io` cho ServiceAccount của Prometheus trong namespaces cần thiết. Xem thêm quyền services/pods nếu cần metadata. Đây là **discovery RBAC error**, không phải lỗi credentials HTTP của metrics endpoint.

### 19.16. Bài 16 — NetworkPolicy chặn metrics

Target URL đúng, app listen 9404, Service/EndpointSlice đúng, nhưng Prometheus scrape timeout. Port-forward từ laptop vẫn trả 200. Đã chứng minh network thông chưa?

**Lời giải:** **chưa**. Port-forward đi qua control-plane path khác. Kiểm tra ingress NetworkPolicy trên app Pods, egress NetworkPolicy của Prometheus Pods, pod labels trong policy, CNI/service mesh và mTLS. Thử từ môi trường có network identity tương đương Prometheus, không cấp RBAC admin để giải quyết timeout.

### 19.17. Bài 17 — scrape interval/timeout

`scrape_interval=15s`, `scrape_timeout=20s`. Có hợp lệ không? Workload đang cần 18s để tạo metrics.

**Lời giải:** cấu hình timeout **không được lớn hơn interval**. Phải tối ưu exporter hoặc tăng interval/timeout theo nhu cầu. Giữ scrape 15s mà exporter mất 18s vốn không bền vững; đo `scrape_duration_seconds` và giảm overhead/cardinality.

### 19.18. Bài 18 — `up=1` nhưng metric không có

Target `UP` và HTTP 200 hợp lệ, nhưng Grafana query `http_requests_total{namespace="apps"}` rỗng.

**Lời giải:** có thể exporter không phát metric đó, instrumentation dùng tên khác, `metric_relabel_configs` drop sample, nhãn `namespace` không được gắn hoặc Grafana query nhầm datasource/time range. Query raw endpoint, inspect actual labels/metric names và scrape samples. Đừng thay port/auth khi scrape đã UP.

### 19.19. Bài 19 — hai monitor cùng scrape endpoint

ServiceMonitor và PodMonitor cùng scrape `payments-api` hai Pods qua cổng 9404, path `/internal/metrics`. Count targets thành bốn thay vì hai. Có phải metrics workload tăng thật gấp đôi?

**Lời giải:** không. Có thể đang **duplicate scraping**. Nếu khác job/endpoint labels, remote query `sum(rate(...))` có thể double-count. Nếu label sets giống nhau, có thể collisions/duplicate samples. Giữ một owner scrape path hoặc tách jobs khi có mục đích rõ ràng, so final labels.

### 19.20. Bài 20 — tính load và lập kế hoạch

Có **60 Pods**, mỗi Pod exporter trả **5.000 samples mỗi scrape**, interval **30 giây**. Tính tốc độ ingest giả định? Nếu một PodMonitor thứ hai cũng scrape cùng endpoints mỗi 30s, tốc độ tăng bao nhiêu?

**Lời giải:**

```text
60 Pods × 5,000 samples / 30s = 10,000 samples/s.

Nếu scrape trùng lần thứ hai với tập samples tương đương:
  ≈ 20,000 samples/s trước khi xét relabeling/histogram/churn.
```

Đây là ước lượng, không phải phép đo thực; sử dụng actual `scrape_samples_post_metric_relabeling`, remote write metrics/TSDB ingest, và query dedup để xác nhận.

### 19.21. Bài tổng hợp — triển khai an toàn từ HTTP sang HTTPS

Một workload có:

```text
Pod exporter: :9404 /internal/metrics (HTTP)
Service: name=metrics, port=9100, targetPort=metrics
ServiceMonitor: port=metrics, path=/internal/metrics, scheme=http
Namespace: apps, monitor namespace: monitoring
Prometheus SA có Pod/Service/EndpointSlice discovery permissions.
```

Yêu cầu chuyển sang **HTTPS + Bearer token**, đồng thời app giữ **hai replicas** và không công khai metrics ra Internet. Hãy nêu thứ tự thực hiện và cách chứng minh thành công.

**Lời giải mẫu:**

1. Kiểm tra application/proxy listener ở `:9404` có thể bật TLS và trả `/internal/metrics`; cấp server certificate có SAN tương thích với đường Prometheus scrape (có thể qua Pod IP hoặc DNS identity được thiết kế).
2. Dùng Kubernetes Secret/PKI để cấp CA trust; không tắt hostname verification.
3. Cấp Bearer token riêng **metrics.read** hoặc equivalent, không dùng một Kubernetes admin SA token.
4. Tạo Secret và reference trong namespace của ServiceMonitor theo Operator API, kiểm tra RBAC/Operator đã đọc.
5. Trong ServiceMonitor: giữ `port: metrics` và `path: /internal/metrics`, đặt `scheme: https`, `tlsConfig.ca/serverName` và `authorization.credentials`.
6. NetworkPolicy chỉ cho phép Prometheus Pods kết nối metrics TCP/9404; nếu egress deny thì cho phép egress tương ứng.
7. Kiểm thử canary/rolling update có phương án hỗ trợ HTTP→HTTPS transition; tránh để một Service port có Pods hai protocol không tương thích.
8. Kiểm tra **ServiceMonitor selected**, Service metadata selectors, EndpointSlice backend port 9404 và **hai targets** trong Prometheus.
9. Xác minh TLS trust, HTTP auth và exposition hợp lệ, `up=1` cho cả Pods trong vài scrape intervals.
10. Theo dõi `scrape_duration_seconds`, samples count, alerts/no-data và app resource usage; ghi một kế hoạch rollback bao gồm **app listener + monitor scheme + token/cert + network policy**.

Nếu trong rollout xuất hiện `x509`, kiểm tra CA/SAN/SNI; nếu HTTP 401 sau TLS thành công, kiểm tra credentials/scope. Không kéo dài outage bằng cách thay các trường không liên quan.

## 20. Checklist triển khai workload metrics scraping

### 20.1. Application/exporter readiness

- [ ] Ứng dụng thật sự expose Prometheus/OpenMetrics exposition ở đúng TCP port và path.
- [ ] Đã thử HTTP GET endpoint (không chỉ HEAD) và kiểm tra Content-Type/body hợp lệ.
- [ ] `containerPort` được khai đúng tên/số; ứng dụng bind interface kết nối được qua Pod IP, không chỉ `127.0.0.1` trong Pod.
- [ ] Nếu có sidecar exporter, xác định đúng **container và port** sở hữu endpoint metrics.
- [ ] Không đưa user IDs/emails/secrets hoặc nhãn request-level vô hạn vào metrics.
- [ ] `scrape_duration_seconds` và số samples trong giới hạn tài nguyên/timeout.
- [ ] Có health/diagnostic logs phù hợp để phân biệt exporter không chạy và ứng dụng lỗi.
- [ ] Không expose metrics admin endpoint public chỉ để Prometheus có thể scrape.

### 20.2. Kubernetes Service/EndpointSlice

- [ ] `Service.spec.selector` match **Pod metadata labels** đúng.
- [ ] `Service.metadata.labels` có labels dùng cho ServiceMonitor selector.
- [ ] `Service.spec.ports[].name` là tên ổn định, ví dụ `metrics`.
- [ ] `Service.spec.ports[].port` là client-facing Service port (ví dụ 9100).
- [ ] `Service.spec.ports[].targetPort` trỏ đúng Pod backend port bằng tên hoặc số.
- [ ] Pod declared port name `metrics` thực sự tham chiếu app listener (ví dụ 9404).
- [ ] EndpointSlices có backend addresses/ports/conditions hợp lệ.
- [ ] Dùng per-Pod scrape khi cần Counter/Gauge theo replica; không scrape ClusterIP load-balanced rồi trộn nhiều processes vào một series.
- [ ] Không cần NodePort/LoadBalancer nếu Prometheus có thể truy cập targets trong cluster.
- [ ] Không có Service và PodMonitors scrape trùng ngoài ý muốn.

### 20.3. ServiceMonitor/PodMonitor selection

- [ ] Operator CRDs tương ứng đã cài và version được xác minh qua `kubectl explain`.
- [ ] Prometheus CR `serviceMonitorSelector` hoặc `podMonitorSelector` match **monitor object labels**.
- [ ] Prometheus CR namespace selector cho phép nhìn thấy namespace chứa monitor object.
- [ ] `ServiceMonitor.spec.namespaceSelector` chọn **namespace Services** cần scrape.
- [ ] `PodMonitor.spec.namespaceSelector` chọn **namespace Pods** cần scrape.
- [ ] `ServiceMonitor.spec.selector` match **Service labels**, không phải Pod labels.
- [ ] `PodMonitor.spec.selector` match **Pod labels**.
- [ ] `ServiceMonitor.endpoints[].port` bằng **Service port name**, không phải số container port.
- [ ] `PodMonitor.podMetricsEndpoints[].port` bằng **declared Pod port name**.
- [ ] Chỉ dùng `portNumber` khi CRD hỗ trợ và Pod khai port number tương ứng.
- [ ] Không dựa vào `ServiceMonitor.endpoints[].targetPort` legacy khi `port` có thể giải quyết rõ ràng hơn.
- [ ] Đã kiểm chứng controller reconciliation và generated scrape config, không chỉ thấy manifest tồn tại.

### 20.4. HTTP URL và scrape parameters

- [ ] Đã xem actual scrape URL trong Targets UI: đúng `scheme://host:port/path`.
- [ ] `scheme` là HTTP/HTTPS đúng với listener.
- [ ] `path`/`metrics_path` là endpoint metrics thật; không giả định mọi framework dùng `/metrics`.
- [ ] Nếu cần params, đã khai đúng `params`, không nhét token vào query string.
- [ ] `scrape_timeout≤scrape_interval`; interval phù hợp SLO/detection latency.
- [ ] Nếu metrics có redirect, đã review nơi redirect tới và không scrape HTML login.
- [ ] Response `200` có exposition hợp lệ, không phải JSON/HTML.
- [ ] Nếu dùng annotations để override `__address__`, đã test duplicate targets, IPv4/IPv6 và quyền kiểm soát annotations.
- [ ] Target relabeling không vô tình drop metrics port hoặc sao chép metadata không cần thiết.

### 20.5. Kubernetes API discovery auth/RBAC

- [ ] Prometheus ServiceAccount có đủ, nhưng không thừa, `list/watch` đúng resources/namespaces.
- [ ] Với `role: endpointslice` có quyền phù hợp trong API group `discovery.k8s.io`.
- [ ] Pod Prometheus có Kubernetes API token/CA phù hợp nếu dùng in-cluster discovery.
- [ ] Không nhầm RBAC truy cập kube-apiserver với Authorization của metrics workload.
- [ ] Không gửi Kubernetes API SA token tùy tiện tới một workload metrics HTTP endpoint.
- [ ] Egress Prometheus tới Kubernetes API/DNS được cho phép khi cần.

### 20.6. Scrape authentication, TLS và Secret governance

- [ ] Xác định endpoint dùng no-auth, Bearer, Basic Auth, OAuth2 hay mTLS; không đặt nhiều auth schemes xung đột.
- [ ] Token/password được lưu qua file/Secret selectors đúng schema, **không hardcode Git/logs**.
- [ ] Secret nằm ở namespace mà Operator CRD mong đợi; Secret name/key đúng.
- [ ] Workload thực sự kiểm tra token audience/scope và cấp quyền chỉ đọc metrics.
- [ ] HTTP secrets chỉ gửi trên TLS với certificate validation đúng theo policy.
- [ ] `ca_file`/`tlsConfig.ca` tin CA hợp lệ của server.
- [ ] Cert SAN và `server_name` phù hợp địa chỉ Pod IP/Service DNS mà scraper dùng.
- [ ] mTLS client cert/key là identity đã được server trust; key được bảo vệ/rotate.
- [ ] **Không dùng `insecure_skip_verify` làm cấu hình production**.
- [ ] Không cho arbitrary ServiceMonitor/PodMonitor truy cập file credentials tùy ý trong Prometheus container.
- [ ] Có kế hoạch rotation Secret/cert và quan sát 401/403/x509 sau thay đổi.

### 20.7. Network, service mesh và security

- [ ] Ingress NetworkPolicy cho phép Prometheus tới metrics backend TCP port đúng.
- [ ] Egress NetworkPolicy của Prometheus cho phép tới targets, DNS/API server nếu cần.
- [ ] Pod/namespace selectors trong NetworkPolicy thật sự match labels runtime.
- [ ] Nếu service mesh yêu cầu mTLS, Prometheus thuộc trust boundary phù hợp hoặc có proxy/exception được duyệt.
- [ ] Không đánh đồng `kubectl port-forward` hoạt động với egress scrape của Prometheus Pod.
- [ ] Không route metrics qua public Ingress/SSO nếu đã có metrics endpoint nội bộ bảo mật.
- [ ] Review tenant isolation, credential permissions và quyền tạo monitor objects.

### 20.8. Quan sát và rollout

- [ ] Có baseline số active targets, `up`, `scrape_duration_seconds`, samples/s và error messages.
- [ ] Phân biệt rõ **target không tồn tại**, **target DOWN** và **target UP nhưng thiếu metric**.
- [ ] Sau thay đổi đã xem generated config, Targets UI/API và actual scrape URLs.
- [ ] Đã probe từng Pod/endpoint bằng phương thức không làm lộ Secret.
- [ ] Đã có canary trước khi đổi toàn bộ path/scheme/token/cert.
- [ ] Không sửa nhiều lớp không liên quan cùng lúc, có rollback app listener + Service + Monitor + security.
- [ ] Khi rollout Pod mới, theo dõi EndpointSlice readiness và scrape target churn.
- [ ] Query series labels per-Pod, tránh trộn các Counter của nhiều Pods.
- [ ] Đã kiểm tra có duplicate scrape từ ServiceMonitor + PodMonitor hoặc hai jobs khác.
- [ ] Có alert/no-data detection cho target biến mất hoàn toàn, không chỉ `up==0`.
- [ ] Ghi ownership: ai quản lý exporter endpoint, Service, monitor CRD, Secret, Operator và Prometheus.

## 21. Ghi nhớ và tài liệu tham khảo chính thức

### 21.1. Sáu quy tắc vàng

**1. Cổng workload không phải cổng Service.** `containerPort=9404` là metadata/port backend, `Service.port=9100` là port client-facing, `Service.targetPort=metrics` ánh xạ tới port name metrics. Với per-Pod endpoints, Prometheus thường scrape `:9404`; qua Service DNS thì `:9100`.

**2. `ServiceMonitor.endpoints.port` chọn tên Service port.** `PodMonitor.podMetricsEndpoints.port` chọn tên Pod/container port. Không nhét số 9404 vào field “port” dạng name rồi mong tự được map đúng.

**3. Discovery, network và HTTP/TLS là ba tầng khác nhau.** Không có target → selectors/RBAC/discovery; có target DOWN → TCP, path, auth, TLS, exposition; target UP nhưng thiếu series → instrumentation/relabel/query.

**4. Kubernetes API credential khác workload metrics credential.** SA token có quyền list/watch Pods không tự có quyền GET `/internal/metrics`. Không gửi SA token có quyền rộng cho một metrics endpoint không được phép.

**5. TLS phải xác minh danh tính server.** CA và SAN/SNI phải tương thích với Pod IP hoặc DNS được scraper dùng. Bật HTTPS không chỉ là đổi `scheme`, và không tắt verify để che lỗi.

**6. Scrape từng Pod khi cần metrics của từng instance.** Đừng scrape một ClusterIP load-balanced rồi coi Counter của nhiều Pods là cùng một process. Một ServiceMonitor/PodMonitor đúng cần tạo đủ targets theo workload topology.

### 21.2. Một bảng ghi nhớ trước khi hỏi “vì sao metrics không lên?”

| Câu hỏi | Chỗ cần nhìn |
|---|---|
| Prometheus có chọn ServiceMonitor/PodMonitor chưa? | Prometheus CR selectors, monitor metadata labels, Operator config |
| Monitor chọn đúng Service/Pod chưa? | Namespace selectors, `spec.selector`, labels của Service/Pod |
| Service route tới Pod nào? | `spec.selector`, `ports[].targetPort`, EndpointSlices |
| Target URL trông thế nào? | Prometheus Targets `scrapeUrl` |
| Cổng đúng nhưng 404? | `path`/`metrics_path` |
| 401/403? | Endpoint auth, Secret token, permissions, expiry, service mesh policy |
| x509? | TLS CA, SAN, DNS/IP, `serverName` |
| Timeout/connection refused? | Listener, NetworkPolicy, egress/ingress, port, app CPU |
| 200 nhưng metric thiếu? | Exposition, `metric_relabel_configs`, metric name/labels, query |
| Số series tăng gấp đôi? | Monitor overlap, duplicated jobs, per-Pod identity |

### 21.3. Tài liệu Prometheus

- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `scheme`, `metrics_path`, `scrape_timeout`, `authorization`, `basic_auth`, `oauth2`, `tls_config` và `kubernetes_sd_configs` với roles `pod`/`endpointslice`/`service`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets`, `/api/v1/status/config` và cách đối chiếu target URL/labels/lastError.
- [Prometheus — Relabeling and target labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `__address__`, `__scheme__`, `__metrics_path__`, regex RE2, `__meta_kubernetes_*`, `keep`/`replace`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tránh nhãn high-cardinality và giữ identity của time series.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` và `check service-discovery` để xác minh cấu hình/discovery, không thay thực hiện HTTP scrape.
- [Prometheus — Exporters and integrations](https://prometheus.io/docs/instrumenting/exporters/): chọn exporter cho workload không instrument trực tiếp và xác nhận đúng listener/path.

### 21.4. Tài liệu Kubernetes

- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): `port` vs `targetPort`, named container ports, ClusterIP, NodePort và load balancing.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): backend addresses/ports, readiness và EndpointSlice discovery hiện đại.
- [Kubernetes — Services, ServiceAccounts, RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): phân quyền ServiceAccount và các verbs `list/watch` theo resource/API group.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress và cách namespaceSelector + podSelector kết hợp.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): quản trị credential/cert trong cluster và giới hạn an toàn.
- [Kubernetes — Service accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính Pod khi gọi Kubernetes API, khác token cho workload HTTP endpoint.

### 21.5. Tài liệu Prometheus Operator

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor `Endpoint.port` chọn tên Service port; PodMonitor `PodMetricsEndpoint.port` chọn tên Pod port, `portNumber` và `targetPort`; `authorization.credentials` SecretKeySelector và TLS config.
- [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/developer/getting-started/): mẫu `ServiceMonitor`, `PodMonitor` và Prometheus `serviceMonitorSelector`/`podMonitorSelector`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): kiểm tra monitor được Prometheus chọn, selectors, generated config và nhãn target.
- [Prometheus Operator — Prometheus concepts](https://prometheus-operator.dev/docs/getting-started/introduction/): cách Operator chuyển CRDs thành cấu hình scrape (kiểm tra link và version nếu trang có chuyển hướng).

**Kết luận:** một workload được scrape thành công khi **discovery chọn đúng Pod**, **target URL trỏ đúng port/path/protocol**, **mạng cho phép**, **credential/TLS được xác thực**, và **exporter trả payload hợp lệ**. Hãy kiểm chứng từng bước thay vì tăng quyền, mở công khai port hoặc tắt TLS để che lỗi.
