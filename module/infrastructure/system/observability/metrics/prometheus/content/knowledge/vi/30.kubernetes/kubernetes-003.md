# ServiceMonitor, PodMonitor và quan hệ với nhãn chọn tài nguyên

## Mục tiêu bài học

Trong Kubernetes, một ứng dụng có thể xuất metric ở `/metrics` và Service đã hoạt động bình thường nhưng Prometheus vẫn không thu thập được mẫu nào. Nguyên nhân thường nằm ở **nhiều tầng label selector độc lập**: Prometheus Operator phải chọn đúng đối tượng `ServiceMonitor`/`PodMonitor`, rồi Monitor mới chọn Service hoặc Pod cần scrape. Cùng một từ `selector` nhưng **đối tượng được chọn ở từng tầng khác nhau**.

Bài thuộc chương **Kubernetes** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape/discovery và relabeling đến PromQL, rules, TSDB, Grafana, hiệu năng và cardinality.

Sau bài này, người học sẽ:

1. Phân biệt vai trò của `Prometheus` CR, `ServiceMonitor`, `PodMonitor`, Kubernetes `Service` và `Pod`.
2. Vẽ đúng chuỗi chọn tài nguyên **Prometheus → Monitor → Service/Pod → endpoint → samples**.
3. Biết label nào nằm ở `metadata.labels` của Monitor, Service, Pod và Namespace.
4. Giải thích bốn selector ở `Prometheus.spec` và `selector`/`namespaceSelector` của mỗi Monitor.
5. Phân biệt `null`/selector vắng mặt với selector rỗng `{}` và các semantics khác nhau của chúng.
6. Viết manifest ServiceMonitor chọn **Service theo nhãn** và `endpoints.port` theo **tên port của Service**.
7. Viết manifest PodMonitor chọn **Pod theo nhãn** và `podMetricsEndpoints.port` theo **tên port của Pod/container**.
8. Kiểm tra cross-namespace selection, RBAC cho Operator/Prometheus và dịch vụ discovery tương ứng.
9. Chẩn đoán ba trạng thái: **Monitor chưa được chọn**, **Monitor được chọn nhưng không có target**, **target có nhưng DOWN**.
10. Tránh duplicate scrape, label collisions, cardinality tăng ngoài kiểm soát và sự cố quyền bảo mật.
11. Đọc generated config, Service Discovery, Targets, scrape self-metrics và PromQL để xác minh.
12. Thực hành các ví dụ có giới hạn, bài tập tình huống và checklist production.

**Thông điệp chính:** `ServiceMonitor.spec.selector` **không chọn Pod trực tiếp**; nó chọn **Service**. `PodMonitor.spec.selector` mới chọn **Pod** trực tiếp. Còn `Prometheus.spec.serviceMonitorSelector` và `podMonitorSelector` **chọn đối tượng Monitor**, không chọn endpoint ứng dụng.

## 1. Prometheus Operator thêm những tầng điều khiển nào?

### 1.1. Phân biệt Prometheus Server và Prometheus Operator

**Prometheus Server** thực thi scrape jobs, service discovery, relabeling, lưu mẫu vào TSDB và phục vụ PromQL.

**Prometheus Operator** là Kubernetes controller quan sát các Custom Resources (CR) và sinh cấu hình/khối workload phù hợp. Operator không tự là một Prometheus Server thứ hai thực hiện HTTP GET `/metrics` cho mọi ứng dụng.

Những CR có liên quan:

| Kubernetes resource | Vai trò | Có phải scraper không? |
|---|---|---|
| `Prometheus` (CRD) | Khai báo một workload Prometheus và Monitor selectors | Không; Operator dựng Server tương ứng |
| `ServiceMonitor` | Khai báo cách tìm **Services** và scrape endpoints tương ứng | Không; Operator sinh scrape job |
| `PodMonitor` | Khai báo cách tìm **Pods** và scrape container/pod ports | Không; Operator sinh scrape job |
| `Service` (core/v1) | Trừu tượng hóa tập Pods, định nghĩa tên port/targetPort | Không; là nguồn endpoint selection |
| `Pod` (core/v1) | Workload thực chạy exporter/application | Là endpoint được scrape khi phù hợp |
| `EndpointSlice`/`Endpoints` | Phản ánh endpoints của Service theo discovery role | Không; hỗ trợ service discovery |
| `PrometheusRule` | Khai báo recording/alerting rules được chọn bởi Prometheus | Không tham gia chọn target của Monitor |

Prometheus Operator phải được cài cùng CRDs và có đủ quyền. Nếu Kubernetes API báo “no matches for kind ServiceMonitor”, đó là vấn đề **CRD/operator installation**, không phải do `spec.selector` không match.

### 1.2. Đường đi tổng thể

~~~mermaid
flowchart TB
  P["Prometheus CR<br/>serviceMonitorSelector / podMonitorSelector<br/>Monitor namespace selectors"]
  SM["ServiceMonitor CR<br/>metadata.labels"]
  PM["PodMonitor CR<br/>metadata.labels"]
  SS["ServiceMonitor.spec.selector<br/>+ namespaceSelector"]
  PS["PodMonitor.spec.selector<br/>+ namespaceSelector"]
  S["Kubernetes Service<br/>metadata.labels / port name"]
  D["Kubernetes Pod<br/>metadata.labels / container port name"]
  EP["EndpointSlice / Endpoints"]
  C["Operator-generated scrape configs"]
  PR["Prometheus Server<br/>SD + relabel + scrape"]
  P --> SM
  P --> PM
  SM --> SS --> S --> EP
  PM --> PS --> D
  EP --> C
  D --> C
  C --> PR
~~~

Sơ đồ giản lược cơ chế reconcile; **Prometheus Operator** tạo/điều chỉnh scrape configuration, **Prometheus Server** mới là tiến trình scrape. Một số phiên bản dùng role Endpoints hoặc EndpointSlice khác nhau; cần kiểm tra phiên bản Operator/Prometheus và RBAC tương ứng.

### 1.3. Không có hành động “Service tự đăng ký với Prometheus”

Trong Prometheus Operator, việc chỉ tạo Service hoặc thêm annotation `prometheus.io/scrape: "true"` **không tự đảm bảo** sẽ có scrape target. Annotation chỉ có ý nghĩa nếu một Monitor hoặc scrape config được cấu hình đọc/lọc nó. Một số Helm charts thêm annotation-based jobs mặc định/tuỳ chọn, nhưng hành vi đó thuộc **chart hoặc cấu hình triển khai**, không phải luật của mọi Prometheus Operator.

## 2. Hai tầng label selector: một bảng để tránh nhầm

### 2.1. Tầng A — Prometheus chọn Monitor CR

Trong một đối tượng `Prometheus`:

~~~yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
  podMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  podMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
~~~

Ý nghĩa:

- `serviceMonitorSelector` kiểm tra **metadata.labels của ServiceMonitor**.
- `serviceMonitorNamespaceSelector` kiểm tra **labels của Namespace chứa ServiceMonitor**.
- `podMonitorSelector` kiểm tra **metadata.labels của PodMonitor**.
- `podMonitorNamespaceSelector` kiểm tra **labels của Namespace chứa PodMonitor**.

Nếu `serviceMonitorNamespaceSelector` chỉ chọn namespace `apps`, một ServiceMonitor nằm trong `monitoring` có nhãn `monitoring-owner: platform` vẫn **không được chọn**, dù nó nhắm Services ở `apps`.

### 2.2. Tầng B — Monitor chọn Service hoặc Pod

Một ServiceMonitor:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  namespaceSelector:
    matchNames:
      - apps
  endpoints:
    - port: metrics
~~~

`spec.selector` kiểm tra **metadata.labels của Service** ở namespace được phép, không xét nhãn của ServiceMonitor hay Pod trực tiếp.

Một PodMonitor:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: batch-worker
  namespaceSelector:
    matchNames:
      - apps
  podMetricsEndpoints:
    - port: metrics
~~~

`spec.selector` kiểm tra **metadata.labels của Pod**, không cần tạo Kubernetes Service để làm nguồn discovery.

### 2.3. Bốn câu hỏi liên tiếp

1. **Prometheus CR nhìn namespace chứa Monitor chưa?** — `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector`.
2. **Prometheus CR có chọn chính Monitor chưa?** — `serviceMonitorSelector`/`podMonitorSelector` đối chiếu `Monitor.metadata.labels`.
3. **Monitor có nhìn đúng namespace tài nguyên đích?** — `Monitor.spec.namespaceSelector`.
4. **Monitor có chọn Service/Pod và port đúng không?** — `Monitor.spec.selector` đối chiếu metadata labels của đích, rồi cấu hình `endpoints`/`podMetricsEndpoints`.

Chỉ khi cả bốn bước hợp lệ mới có cơ sở kỳ vọng scrape target được đưa vào cấu hình/runtime. Sau đó vẫn cần kiểm tra RBAC, network, TLS, exporter và ingestion.

### 2.4. Ma trận đối tượng được chọn

| Trường | Nằm ở đâu | Chọn đối tượng gì | Label nguồn |
|---|---|---|---|
| `serviceMonitorSelector` | `Prometheus.spec` | ServiceMonitor objects | `ServiceMonitor.metadata.labels` |
| `serviceMonitorNamespaceSelector` | `Prometheus.spec` | Namespace chứa ServiceMonitors | `Namespace.metadata.labels` |
| `podMonitorSelector` | `Prometheus.spec` | PodMonitor objects | `PodMonitor.metadata.labels` |
| `podMonitorNamespaceSelector` | `Prometheus.spec` | Namespace chứa PodMonitors | `Namespace.metadata.labels` |
| `selector` | `ServiceMonitor.spec` | Services | `Service.metadata.labels` |
| `namespaceSelector` | `ServiceMonitor.spec` | Namespace chứa Services | Namespace name qua `matchNames` hoặc `any` |
| `selector` | `PodMonitor.spec` | Pods | `Pod.metadata.labels` |
| `namespaceSelector` | `PodMonitor.spec` | Namespace chứa Pods | Namespace name qua `matchNames` hoặc `any` |
| `selector` | `Service.spec` | Pods làm backend Service | `Pod.metadata.labels` |

**Điểm dễ nhầm:** `Prometheus.spec.*NamespaceSelector` là một **Kubernetes LabelSelector** chọn Namespace theo labels; `ServiceMonitor/PodMonitor.spec.namespaceSelector` là **NamespaceSelector của Operator** với `matchNames`/`any`. Chúng không có cùng schema.

## 3. `null`, `{}` và phạm vi namespace: những giá trị không thể hoán đổi

### 3.1. Resource selectors tại Prometheus CR

Theo API reference của Prometheus Operator đối với `serviceMonitorSelector` và `podMonitorSelector`:

| Giá trị | Ý nghĩa |
|---|---|
| Không khai báo hoặc `null` | Không chọn Monitor objects qua selector đó |
| `{}` | Chọn tất cả Monitor objects **trong các namespace đã được selector namespace cho phép** |
| `matchLabels: {monitoring-owner: platform}` | Chọn Monitor có nhãn đúng điều kiện |
| `matchExpressions` | Chọn theo tập điều kiện `In`/`NotIn`/`Exists`/`DoesNotExist` |

**Ngoại lệ cần biết:** Nếu tất cả resource selectors `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector` và `scrapeConfigSelector` đều null, các bản Operator có hành vi **unmanaged configuration** (đã được đánh dấu deprecated): người dùng chịu trách nhiệm cung cấp config Secret. Đừng chủ ý dựa vào trường hợp này làm “tắt hết scrape”; cần dùng cấu hình được hỗ trợ trong bản CRD đang triển khai.

### 3.2. Namespace selectors tại Prometheus CR

Đối với `serviceMonitorNamespaceSelector` và `podMonitorNamespaceSelector`:

| Giá trị | Ý nghĩa |
|---|---|
| Không khai báo/`null` | Chỉ tìm Monitor trong **namespace của Prometheus CR** |
| `{}` | Tìm Monitor trong **tất cả namespaces** |
| `matchLabels: {monitoring-scope: enabled}` | Chỉ tìm Monitor trong Namespace được gắn nhãn tương ứng |

Điểm mấu chốt: `serviceMonitorSelector: {}` **không tự tìm Monitor ở mọi namespace** nếu `serviceMonitorNamespaceSelector` còn null. Nó chọn mọi **Monitor đang nằm trong phạm vi namespace được duyệt**, mặc định chỉ cùng namespace Prometheus CR.

### 3.3. NamespaceSelector trong ServiceMonitor/PodMonitor

Đối với `Monitor.spec.namespaceSelector`:

~~~yaml
# Không khai báo namespaceSelector:
# Chỉ khám phá Service/Pod trong cùng namespace với Monitor.
~~~

~~~yaml
namespaceSelector:
  matchNames:
    - apps
    - platform
~~~

~~~yaml
namespaceSelector:
  any: true
~~~

- Không khai báo: chỉ xét Service/Pod trong **namespace chứa Monitor**.
- `matchNames`: danh sách namespace đích rõ ràng.
- `any: true`: khám phá ở mọi namespace theo quyền/giới hạn của hệ thống.
- `namespaceSelector: {}` trên Monitor **không tương đương** `any: true`; trong cách diễn giải CRD thông dụng, object rỗng cũng không bật chọn mọi namespace. Trước khi dùng rộng, hãy kiểm tra schema/behavior của đúng phiên bản.

### 3.4. Tổng hợp “cặp selector độc lập”

| Tình huống | Monitor có được Prometheus chọn? | Service/Pod có thể được tìm? |
|---|---|---|
| Monitor có nhãn đúng nhưng nằm ngoài Prometheus monitor namespace scope | Không | Không, vì Monitor chưa được dùng |
| Monitor đúng namespace nhưng metadata.labels không match Prometheus monitor selector | Không | Không |
| Monitor được chọn nhưng `Monitor.spec.namespaceSelector` không bao gồm namespace Service/Pod | Có | Không |
| Monitor được chọn, target namespace hợp lệ, nhưng `Monitor.spec.selector` không match Service/Pod | Có | Không |
| Monitor và Service/Pod match nhưng port name sai | Có | Có thể thấy discovery data nhưng không ra target scrape đúng |
| Tất cả selector/port đúng nhưng Prometheus SA thiếu RBAC | Có trên CR-level | Runtime SD có thể không có targets hoặc lỗi |
| Target được tạo, exporter trả 403/timeout | Có | Có, nhưng `up=0` |

**Khuyến cáo:** Tránh `{}`/`any:true` mở toàn cluster mà không cân nhắc RBAC, multi-tenancy, secrets, network policy và chi phí cardinality. Phạm vi càng rộng, một Monitor gắn sai nhãn càng có thể tạo scrape ngoài dự kiến.


## 4. Ví dụ end-to-end: Prometheus chọn ServiceMonitor và Service

Giả sử hệ thống lab có hai namespaces:

~~~text
monitoring/     Prometheus CR, Prometheus Server, Prometheus Operator (tuỳ cách cài)
apps/           orders-api Pods, orders-api Service, orders-api ServiceMonitor
~~~

Mục tiêu: Prometheus ở `monitoring` chọn ServiceMonitor ở `apps`, Monitor chọn Service tên `orders-api` theo nhãn, Service chọn Pods của ứng dụng, rồi scrape port `metrics` tại `/metrics`.

### 4.1. Service có nhãn và port được đặt tên

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: apps
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: commerce
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: metrics
      port: 9102
      targetPort: metrics
      protocol: TCP
~~~

Ở đây có **hai selector khác nhau**:

- `Service.metadata.labels.app.kubernetes.io/name` để **ServiceMonitor** match Service.
- `Service.spec.selector.app.kubernetes.io/name` để **Service** tìm Pods backend.

Chúng có thể trùng khóa/giá trị theo convention, nhưng **không phải cùng field**. Nếu Service metadata labels match Monitor mà `Service.spec.selector` không match Pods, Service tồn tại nhưng **không có ready endpoints**; Monitor có thể được chọn mà không có target cần scrape.

### 4.2. Pod của orders-api phải có container port tương ứng

Một đoạn *spec* minh họa (không phải Pod manifest hoàn chỉnh):

~~~yaml
metadata:
  namespace: apps
  labels:
    app.kubernetes.io/name: orders-api
spec:
  containers:
    - name: orders-api
      image: registry.example.invalid/orders-api:example
      ports:
        - name: metrics
          containerPort: 9102
          protocol: TCP
~~~

`targetPort: metrics` trong Service tham chiếu **named container port** trên Pod; `port: 9102` là Service port số. Image `example.invalid` chỉ là placeholder; không chạy đoạn này mà thiếu image thật, securityContext, probes, resources và Deployment controller.

### 4.3. ServiceMonitor chọn nhãn Service

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: apps
  labels:
    monitoring-owner: platform
    team: commerce
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
~~~

Cách đọc chính xác:

- `metadata.labels.monitoring-owner: platform` là nhãn để **Prometheus CR chọn ServiceMonitor**.
- `spec.selector.matchLabels.app.kubernetes.io/name: orders-api` là điều kiện trên **Service.metadata.labels**.
- Không khai báo `spec.namespaceSelector` nên ServiceMonitor chỉ tìm **Services trong namespace `apps`** của chính Monitor.
- `spec.endpoints[0].port: metrics` phải khớp **Service.spec.ports[].name: metrics**, không phải số `9102`.
- `path` và `interval` chỉ áp dụng **sau khi** đã tìm được endpoint.
- `scrapeTimeout` không lớn hơn `interval`; phù hợp giới hạn của config/version.
- ServiceMonitor **không chọn trực tiếp một Deployment** theo tên `orders-api`; nó dùng Services.

### 4.4. Prometheus CR chọn ServiceMonitor đang ở namespace khác

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s-observability
  namespace: monitoring
spec:
  replicas: 1
  serviceAccountName: prometheus
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  serviceMonitorNamespaceSelector: {}
  podMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  podMonitorNamespaceSelector: {}
~~~

Trong ví dụ:

- `serviceMonitorNamespaceSelector: {}` cho phép **xét các ServiceMonitors ở mọi namespace**.
- `serviceMonitorSelector.matchLabels.monitoring-owner: platform` chỉ chọn **Monitors có nhãn phù hợp** trong phạm vi trên.
- `PodMonitor` cũng có quy tắc tương tự, sẽ dùng ở mục tiếp theo.
- Một Prometheus CR tối thiểu còn phụ thuộc operator-installed CRDs, cluster RBAC, storage, resources, ServiceAccount và runtime defaults. Đây là **mẫu logic selector**, không phải mẫu production “copy là chạy”.

**Bảo mật:** Chọn mọi namespace rồi chỉ lọc theo nhãn `monitoring-owner: platform` có thể bị lạm dụng nếu các teams khác được phép tự gắn nhãn Monitor. Với multi-tenant, có thể dùng `*MonitorNamespaceSelector` chỉ cho namespaces có quyền, kết hợp admission policy và RBAC.

### 4.5. Dò lại chuỗi label bằng tay

| Bước | Nơi khai báo | Giá trị phải khớp |
|---|---|---|
| Prometheus thấy Monitor namespace | `Prometheus.spec.serviceMonitorNamespaceSelector` | `apps` nằm trong phạm vi |
| Prometheus nhận Monitor | `Prometheus.spec.serviceMonitorSelector` | `ServiceMonitor.metadata.labels.monitoring-owner=platform` |
| Monitor thấy target namespace | `ServiceMonitor.spec.namespaceSelector` vắng | Service nằm cùng namespace `apps` |
| Monitor nhận Service | `ServiceMonitor.spec.selector` | `Service.metadata.labels.app.kubernetes.io/name=orders-api` |
| Service tìm Pod endpoints | `Service.spec.selector` | `Pod.metadata.labels.app.kubernetes.io/name=orders-api` |
| Monitor chọn Service port | `ServiceMonitor.spec.endpoints.port` | `Service.spec.ports[].name=metrics` |
| Kubernetes định tuyến tới Pod | `Service.spec.ports[].targetPort` | `Pod.spec.containers[].ports[].name=metrics` |
| HTTP scrape | `path: /metrics` | App lắng nghe đúng port/path và trả metrics |

Cả tám dòng đều đúng mới tạo một đường scrape có khả năng hoạt động; nhưng exporter vẫn có thể DOWN do network/TLS/auth/application errors.

## 5. Ví dụ PodMonitor: chọn Pod mà không cần Service

### 5.1. Khi nào cần PodMonitor?

`PodMonitor` hữu ích khi cần scrape Pods **không có Service riêng cho metrics**, chẳng hạn batch workers, daemon exporters hoặc một workload nội bộ mà Service discovery không cần thiết.

Không có nghĩa PodMonitor là “phiên bản luôn tốt hơn ServiceMonitor”: Pod churn cao, network policies, label uniqueness và khả năng truy cập IP Pod giữa mạng vẫn cần xử lý. Chọn loại CRD phù hợp cấu trúc endpoint và ownership thực.

### 5.2. Pod được chọn theo metadata.labels

Một Pod chạy worker có thể có:

~~~yaml
metadata:
  namespace: apps
  labels:
    app.kubernetes.io/name: batch-worker
    app.kubernetes.io/component: telemetry
spec:
  containers:
    - name: worker
      image: registry.example.invalid/batch-worker:example
      ports:
        - name: metrics
          containerPort: 9103
~~~

Đây là **đoạn minh họa**, không phải Pod manifest hoàn chỉnh/được triển khai. Tên container port `metrics` được tham chiếu bởi `podMetricsEndpoints.port`.

### 5.3. PodMonitor chọn Pods đúng label

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: batch-worker
  namespace: apps
  labels:
    monitoring-owner: platform
    team: commerce
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: batch-worker
      app.kubernetes.io/component: telemetry
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
~~~

Giải thích:

- `PodMonitor.metadata.labels.monitoring-owner=platform` để Prometheus CR chọn **PodMonitor**.
- `PodMonitor.spec.selector` match **Pod.metadata.labels**, không match Service labels.
- `podMetricsEndpoints[].port: metrics` tham chiếu **tên port trên Pod/container**, không phải `Service.spec.ports[].name`.
- Vì không khai báo `spec.namespaceSelector`, PodMonitor tìm Pods ở **namespace `apps`** của chính CR.
- Không cần Kubernetes Service để chọn target, nhưng Kubernetes SD, RBAC và network tới Pod vẫn phải hợp lệ.

### 5.4. PodMonitor không tự bảo đảm pod-port tồn tại

Một Pod có labels match nhưng container không khai báo named port `metrics` có thể không tạo target đúng, dù tiến trình trong container thật sự đang listen `9103`. Khi dùng named `port`, hãy khai báo port tương ứng trong Pod spec.

Các phiên bản Operator có trường `portNumber`/`targetPort` với semantics và trạng thái deprecation khác nhau. Không chuyển sang số port một cách đoán mò: hãy đọc **CRD API reference của phiên bản đang chạy**; ví dụ trong bài cố ý dùng **tên port** vì dễ kiểm tra và nhất quán.

### 5.5. Hai Monitor cho cùng Pods có thể gây duplicate scrape

Nếu cùng ứng dụng có ServiceMonitor chọn `orders-api` qua Service và PodMonitor lại chọn các Pods `orders-api` trực tiếp, Prometheus có thể tạo **hai scrape jobs** cho cùng endpoint.

Hệ quả:

- Exporter nhận thêm HTTP GET mỗi chu kỳ.
- TSDB sample ingest/network có thể tăng.
- Labels `job`/`instance` có thể khác nhau; data bị nhân đôi về ngữ nghĩa.
- Nếu labels bị relabel để giống hệt, có nguy cơ collision/duplicate samples.
- Aggregation `sum(rate(...))` trên hai copies có thể đếm đôi.
- Cardinality/series churn có thể cao khi pods thay đổi.

Chọn ownership rõ cho từng metric endpoint. Nếu cố ý scrape cùng endpoint ở hai jobs cho hai nhu cầu, cần **định nghĩa labels và cách aggregate** rõ ràng, không xem duplicate scrape là miễn phí.

## 6. Nhãn trên Monitor không đồng nghĩa nhãn trên time series

### 6.1. Ba vai trò của một label

Một nhãn có thể phục vụ:

1. **Chọn cấu hình Monitor:** `ServiceMonitor.metadata.labels.monitoring-owner`.
2. **Chọn target:** `Service.metadata.labels.app` hoặc `Pod.metadata.labels.app`.
3. **Gắn vào samples:** `job`, `instance`, `namespace` hoặc nhãn được thêm qua relabeling/targetLabels/podTargetLabels.

Không có quy tắc rằng **mọi metadata label của ServiceMonitor tự trở thành label của mọi sample**. CRD metadata labels chủ yếu phục vụ lựa chọn Monitor.

### 6.2. ServiceMonitor dùng targetLabels một cách có chọn lọc

Ví dụ Service có:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    team: commerce
    service_tier: gold
~~~

ServiceMonitor có thể yêu cầu copy một số Service labels tới targets:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  targetLabels:
    - service_tier
  endpoints:
    - port: metrics
~~~

`targetLabels` là danh sách **tên nhãn từ Service** để đưa vào metrics, không có nghĩa tất cả Service labels được copy. Với PodMonitor, `podTargetLabels` có vai trò tương ứng cho Pod metadata labels. Những lựa chọn này chịu giới hạn/override của Prometheus CR và version Operator.

### 6.3. Nguy cơ cardinality khi copy nhãn động

Đừng copy các nhãn có giá trị không giới hạn (pod UID, image digest thay liên tục, user ID, raw path, task ID, deployment hash) lên mọi metric một cách mặc định.

Giả sử exporter có 1.000 series ổn định. Nếu một target label `pod_uid` đổi sau mỗi deployment, sẽ tạo **tập identity mới** cho 1.000 series sau mỗi lần đổi. Trên nhiều Pods, retention/churn có thể tăng đáng kể.

Cách thiết kế tốt:

- Chỉ đưa labels cần cho truy vấn/SLO, routing hoặc điều tra vào series.
- Dùng nhãn hữu hạn như `team`, `service`, `namespace` một cách nhất quán.
- Giữ `pod`/`instance` khi cần xác định replica, nhưng review overhead.
- Không dùng `labeldrop` để “gộp metrics” nếu hành động làm hai targets có cùng identity mà chưa aggregate ở nguồn.

### 6.4. Relabelings có thể đổi identity

`endpoints[].relabelings`/`podMetricsEndpoints[].relabelings` thao tác **target labels/discovery labels** trước scrape; `metricRelabelings` thao tác labels/metric samples sau scrape trước ingest. Thứ tự tác động đến cả lựa chọn target và identity series.

Ví dụ drop một metric debug không cần thiết:

~~~yaml
endpoints:
  - port: metrics
    metricRelabelings:
      - sourceLabels: [__name__]
        regex: 'debug_request_by_id_.*'
        action: drop
~~~

Lưu ý trường CRD dùng **camelCase** như `sourceLabels`, `metricRelabelings`; cú pháp raw Prometheus configuration sinh ra thường dùng **snake_case** `source_labels`, `metric_relabel_configs`. Không copy nguyên một stanza raw Prometheus vào Monitor spec mà không đổi schema.


## 7. Cross-namespace: chọn Monitor và chọn target là hai quyết định

### 7.1. Hai chiều namespace khác nhau

Giả sử:

~~~text
monitoring/      Prometheus CR và ServiceMonitor team-platform
apps/            Service orders-api, Pods orders-api
payments/        Service billing-api
~~~

Tình huống A: Prometheus ở `monitoring` chọn một ServiceMonitor cũng ở `monitoring`:

~~~yaml
# Prometheus ở namespace monitoring:
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  # serviceMonitorNamespaceSelector không khai báo:
  # chỉ chọn Monitor objects trong monitoring.
~~~

ServiceMonitor có thể trỏ tới Service trong `apps`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: monitoring
  labels:
    monitoring-owner: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  endpoints:
    - port: metrics
~~~

Đây là **Monitor ở monitoring → Service ở apps**. Không cần mở `Prometheus.serviceMonitorNamespaceSelector` ra mọi namespace vì Monitor đã nằm cùng namespace Prometheus; chỉ Monitor.spec.namespaceSelector cần trỏ sang `apps`.

Tình huống B: Monitor ở `apps` cùng Service đích:

- Prometheus phải cho phép namespace `apps` bằng `serviceMonitorNamespaceSelector`.
- Monitor metadata labels phải match `serviceMonitorSelector`.
- Monitor có thể bỏ `namespaceSelector`, vì Service ở cùng namespace với Monitor.

Hai mô hình đều hợp lệ khi RBAC/network hỗ trợ; chọn mô hình theo ownership/team boundaries và chính sách multi-tenant.

### 7.2. Dùng Namespace labels thay vì mở toàn cluster

Nếu muốn team Platform chỉ chọn Monitors ở namespaces được duyệt:

~~~yaml
# Metadata mẫu của Namespace apps:
apiVersion: v1
kind: Namespace
metadata:
  name: apps
  labels:
    monitoring-scope: enabled
~~~

Prometheus CR:

~~~yaml
spec:
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
  podMonitorNamespaceSelector:
    matchLabels:
      monitoring-scope: enabled
~~~

Điều kiện này chọn **Namespace.metadata.labels**, không chọn ServiceMonitor/PodMonitor metadata.labels. Bên cạnh đó vẫn cần `serviceMonitorSelector`/`podMonitorSelector` để lọc **Monitor objects**.

**Cẩn trọng:** Đổi Namespace labels ảnh hưởng nhiều controllers/NetworkPolicies khác, nên manifest trên chỉ là minh họa. Không tự apply lên namespace production chưa hiểu quyền và chính sách. Hãy dùng Namespace labels dành riêng cho monitoring scope và quản lý bằng GitOps/admission.

### 7.3. Một Monitor có thể lấy targets từ nhiều namespace

Ví dụ:

~~~yaml
namespaceSelector:
  matchNames: [apps, payments]
~~~

hoặc:

~~~yaml
namespaceSelector:
  any: true
~~~

Tuy nhiên `any: true` không “vượt qua” RBAC của Prometheus ServiceAccount hoặc network policy. Có label selector đúng nhưng runtime không list/watch được Services/Pods/EndpointSlices ở namespaces khác, targets vẫn có thể vắng.

Đừng dùng `any: true` làm cách chữa ngắn hạn cho tất cả vấn đề discovery: nó tăng phạm vi quan sát và tạo nguy cơ scrape nhầm workloads chứa metrics nhạy cảm.

### 7.4. Hai selector namespace không dùng chung cú pháp

**Đúng:** Prometheus CR chọn namespaces có nhãn:

~~~yaml
serviceMonitorNamespaceSelector:
  matchLabels:
    monitoring-scope: enabled
~~~

**Đúng:** ServiceMonitor chọn namespace đích theo tên:

~~~yaml
namespaceSelector:
  matchNames:
    - apps
~~~

**Không đúng schema khi đem nhầm:** Đặt `matchNames` vào `Prometheus.spec.serviceMonitorNamespaceSelector` hay đặt `matchLabels` vào `ServiceMonitor.spec.namespaceSelector`. Validator/CRD có thể từ chối hoặc prune dữ liệu tùy version; luôn kiểm tra OpenAPI schema và manifest đã thực sự lưu.

## 8. Helm/kube-prometheus-stack: giá trị chart khác CRD đã được render

### 8.1. Vì sao cùng `serviceMonitorSelector: {}` mà kết quả không giống mong đợi?

Helm chart như `kube-prometheus-stack` có tầng **template + values** trước khi tạo đối tượng `Prometheus` thực tế. Một số chart versions sử dụng logic gắn nhãn `release` vào `serviceMonitorSelector` hoặc mặc định các Monitor phải có release label.

Ví dụ Values ở một release có thể chứa:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
    podMonitorSelector: {}
~~~

Nhưng **CR Prometheus đã được render** có thể chứa:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
~~~

Nếu Monitor chỉ có:

~~~yaml
metadata:
  labels:
    monitoring-owner: platform
~~~

nó **không match `release: monitoring-stack`**, dù người triển khai tưởng values `{}` có nghĩa lấy tất cả.

### 8.2. Không copy cờ Helm cũ mà không kiểm tra chart version

Trong các chart versions cũ có tên values:

~~~text
serviceMonitorSelectorNilUsesHelmValues
podMonitorSelectorNilUsesHelmValues
~~~

Tài liệu nâng cấp kube-prometheus-stack **62.x → 63.x** nêu việc đơn giản hóa lựa chọn rỗng và deprecate các `*SelectorNilUsesHelmValues`, với cách biểu diễn mới qua selector/matchLabels. Vì vậy, **đừng mặc định mọi chart hiện hành đều dùng cùng một cờ**.

Quy trình chuẩn:

1. Xác định chart và version thực (`helm list -n monitoring` hoặc release metadata).
2. Đọc values được release áp dụng, không chỉ values ở repo.
3. Đọc đối tượng `Prometheus` thực sự được tạo trong Kubernetes.
4. So `serviceMonitorSelector`/`podMonitorSelector` cuối cùng với `Monitor.metadata.labels`.
5. Review upgrade notes trước khi đổi selector behavior.
6. Kiểm thử số targets/scrape jobs sau rollout; mở rộng selection có thể tăng ingest nhanh.

### 8.3. Lệnh read-only để xem hiện trạng

~~~bash
helm list -n monitoring

kubectl -n monitoring get prometheus
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl get servicemonitors -A \
  -l monitoring-owner=platform

kubectl get podmonitors -A \
  -l monitoring-owner=platform
~~~

Nếu Prometheus CR có tên khác mẫu `k8s-observability` thì thay đúng tên trong `kubectl get prometheus`. Một số charts có nhiều instances và nhiều namespaces; đừng suy nhãn release từ tên chart mà không đọc CR.

### 8.4. Vì sao không nên “mở hết Monitors” để chữa no-data?

Đổi:

~~~yaml
serviceMonitorSelector: {}
serviceMonitorNamespaceSelector: {}
~~~

thực tế có thể thêm hàng trăm Monitors từ nhiều teams, tạo targets trùng, sử dụng nhiều credentials hoặc scrape metrics high-cardinality. Kết quả là vấn đề bảo mật, chi phí TSDB/WAL hoặc sụt hiệu năng.

Chỉ mở namespace/Monitor scope có chủ đích, dùng tenancy policy và kiểm tra ngưỡng capacity. `{}` không phải “giá trị vô hại cho debugging”.

## 9. Port name: một dấu lệch chữ cũng khiến không có target

### 9.1. ServiceMonitor dùng tên Service port

Service:

~~~yaml
spec:
  ports:
    - name: prom-metrics
      port: 9102
      targetPort: metrics
~~~

ServiceMonitor phải dùng:

~~~yaml
spec:
  endpoints:
    - port: prom-metrics
~~~

**Không dùng**:

~~~yaml
spec:
  endpoints:
    - port: "9102"
~~~

dù `9102` là một string hợp lệ về YAML và số port thật. `endpoints.port` của ServiceMonitor định danh **tên Kubernetes Service port**. Khi tên không match, target có thể không được hình thành hoặc không scrape đúng endpoint.

Nếu cần chọn port bằng cách khác, Operator API có fields thay thế và version constraints; tránh tự suy `port: 9102` sẽ hiểu là TCP port number.

### 9.2. PodMonitor dùng tên Pod/container port

Pod:

~~~yaml
spec:
  containers:
    - name: worker
      ports:
        - name: metrics
          containerPort: 9187
~~~

PodMonitor:

~~~yaml
spec:
  podMetricsEndpoints:
    - port: metrics
~~~

Đây **không** phải tên Service port, vì PodMonitor không cần Service. Chọn `port: 9187` theo kiểu “số cổng” có thể không có semantics như mong đợi; ưu tiên named container port, hoặc field `portNumber` nếu CRD/version cho phép và đã kiểm tra schema.

### 9.3. Phân biệt lỗi port name và HTTP lỗi

| Hiện tượng | Nghi vấn |
|---|---|
| Monitor đã được Operator chọn nhưng Targets không có endpoint mong đợi | Service/Pod label, namespace, port name, Endpoints/EndpointSlice/RBAC |
| Target tồn tại nhưng `up=0`, connection refused | Port/container listener sai, Service routing hoặc network |
| Target tồn tại nhưng `up=0`, HTTP 404 | `path` không đúng |
| Target tồn tại nhưng `up=0`, HTTP 401/403 | Authentication/authorization/NetworkPolicy |
| Target tồn tại nhưng `up=0`, TLS handshake error | `scheme`/TLS CA/cert/SNI không đúng |
| Target `up=1` nhưng metric nghiệp vụ thiếu | Exporter chưa xuất metric, metricRelabelings drop, query labels sai |

Đừng sửa port name trước khi xác định đang ở **lỗi discovery** hay **lỗi scrape HTTP**.

### 9.4. Service selector và EndpointSlice cần khớp

Service có `spec.selector` chọn Pods nhưng Pods không Ready hoặc không có backend:

~~~bash
kubectl -n apps get service orders-api -o yaml
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=orders-api
kubectl -n apps get pods \
  -l app.kubernetes.io/name=orders-api -o wide
~~~

Tùy phiên bản, hệ thống có thể dùng Endpoints hoặc EndpointSlice cho discovery. Trong Kubernetes mới, **EndpointSlice** là API được khuyến nghị thay thế legacy Endpoints; xem role thực của Prometheus Operator/Prometheus và RBAC tương ứng.

### 9.5. Không nhầm Service port với Endpoint HTTP path

`port: metrics` xác định endpoint **địa chỉ/cổng**; `path: /metrics` xác định đường HTTP. Nếu exporter xuất ở `/internal/prometheus` thì cấu hình path phải đổi theo exporter. Cả hai đều không liên quan trực tiếp đến label selector, nhưng đều quyết định target có `up=1` hay không.


## 10. Operator reconciliation, generated config và thứ tự kiểm tra

### 10.1. Không phải cứ `kubectl apply` thành công là Prometheus đã scrape

Có ít nhất sáu trạng thái khác nhau:

~~~mermaid
flowchart TD
  A["CRD hợp lệ<br/>Monitor được lưu trong API"]
  B["Prometheus CR chọn Monitor<br/>qua metadata labels + namespace"]
  C["Operator reconcile thành<br/>scrape config hợp lệ"]
  D["Prometheus Kubernetes SD<br/>nhìn thấy Service/Pod/Endpoints"]
  E["Target trở thành active<br/>HTTP scrape tới /metrics"]
  F["Samples vào TSDB<br/>query được bằng PromQL"]
  A --> B --> C --> D --> E --> F
~~~

Lỗi ở mỗi tầng có triệu chứng khác. Nếu vẫn chưa đến tầng C, thử đổi đường dẫn `/metrics` không giúp được gì; nếu đã đến E nhưng HTTP 403, sửa `serviceMonitorSelector` không giải quyết auth.

### 10.2. Bước 0 — CRDs và resources có tồn tại không?

~~~bash
kubectl api-resources \
  --api-group=monitoring.coreos.com

kubectl -n monitoring get prometheus
kubectl get servicemonitors -A
kubectl get podmonitors -A
~~~

Nếu thiếu CRD, cần đội vận hành cài/khôi phục Operator/CRD theo đúng phiên bản. Không tự cài một CRD khác lên production chỉ để tránh lỗi của bài thực hành.

### 10.3. Bước 1 — Prometheus CR chọn Monitor nào?

~~~bash
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl -n apps get servicemonitor orders-api -o yaml
kubectl -n apps get podmonitor batch-worker -o yaml
~~~

So:

- Namespace Prometheus CR và Namespace Monitor.
- `spec.serviceMonitorNamespaceSelector` / `podMonitorNamespaceSelector`.
- `spec.serviceMonitorSelector` / `podMonitorSelector`.
- `metadata.labels` của từng Monitor.
- Nếu selector dùng Namespace labels, kiểm tra `kubectl get namespace -L monitoring-scope`.

Một Monitor không có trong phạm vi Prometheus CR **không được reconcile thành scrape job của instance ấy**. Đừng kiểm tra nhầm một Prometheus CR khác trong cùng cluster.

### 10.4. Bước 2 — Operator có chấp nhận Monitor không?

Prometheus Operator có thể từ chối cấu hình invalid và ghi **Kubernetes Events** liên quan resource.

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=orders-api

kubectl -n monitoring get pods \
  -l app.kubernetes.io/name=prometheus-operator
~~~

Label filter của Operator Pod **phụ thuộc chart**, có thể không phải `app.kubernetes.io/name=prometheus-operator`. Nếu không thấy Pods, dùng labels/thông tin deployment thực. Xem logs đúng operator/controller có ownership; trên cluster nhiều Operators, cần kiểm tra `controller-id` và phạm vi quản lý.

Không suy “không có Event” nghĩa cấu hình đã được reconcile: Events có TTL và Operator version/flags khác nhau.

### 10.5. Bước 3 — Generated config có scrape job của Monitor chưa?

Prometheus Operator tạo scrape configuration cho Prometheus instance; trong các bản thông dụng, config nằm trong Secret `prometheus-<Prometheus-CR-name>` của namespace tương ứng, với data key `prometheus.yaml.gz`.

Một lối kiểm tra **đọc config đã nạp** qua Prometheus API nếu có quyền:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Nếu được phép, tìm job gắn Monitor namespace/name, ví dụ tên generated job có dạng:

~~~text
serviceMonitor/apps/orders-api/0
podMonitor/apps/batch-worker/0
~~~

Tên chính xác do Operator tạo **phụ thuộc phiên bản**. Sử dụng `namespace/name` và kiểm tra job config thực thay vì hardcode một cách đặt tên.

Nếu Monitor **không có trong generated config**:

- Xem selectors, namespace scope, nhãn, resource validity.
- Xem Operator logs/events.
- Đảm bảo đang đọc config của đúng Prometheus CR/replica.
- Kiểm tra có Helm template/admission policy ghi đè selectors không.

**Bảo mật:** Config và Secret có thể chứa credentials, bearer token paths, internal endpoints hoặc metadata nhạy cảm. Không đưa toàn bộ YAML config/Secret lên ticket hay chat công khai. Nếu cần phân tích, redact trước.

### 10.6. Bước 4 — Monitor có nhưng Service/Pod không match

Đọc metadata cụ thể:

~~~bash
kubectl -n apps get services \
  -l app.kubernetes.io/name=orders-api --show-labels

kubectl -n apps get pods \
  -l app.kubernetes.io/name=batch-worker \
  --show-labels
~~~

Đừng chỉ kiểm tra `Pod.labels.app=orders-api` khi đang debug ServiceMonitor: **ServiceMonitor.spec.selector match Service metadata labels**, không match Pod trực tiếp. Với ServiceMonitor cũng cần kiểm tra Service `spec.selector` có tạo Endpoints/EndpointSlices phù hợp hay không.

Nếu Monitor nằm trong `monitoring` nhưng service ở `apps`, xem `Monitor.spec.namespaceSelector.matchNames`; không nhầm với Prometheus CR `serviceMonitorNamespaceSelector`.

### 10.7. Bước 5 — Target đã được discover nhưng bị relabel drop?

Prometheus UI **Service Discovery** hiển thị discovered labels và targets sau target relabeling; **Targets** cho biết active target, health và last error. Trong các bản hỗ trợ:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Xem `activeTargets`, `droppedTargets` (nếu được ghi/cấu hình giữ lại), `discoveredLabels` và `labels`. Không coi “không thấy target ở Targets” luôn là lỗi Monitor selection: target có thể đã discovery nhưng bị `relabelings.action=drop` hoặc mất port/namespace.

Bên cạnh đó, nếu việc chọn target dựa trên Service/Pod labels đã lọc ở Kubernetes SD role selectors, những targets không match có thể **không xuất hiện** như một dropped target trong UI. Cần đọc generated job và operator/version behavior.

### 10.8. Bước 6 — Target UP nhưng business metric vẫn vắng?

~~~promql
up{job=~".*orders-api.*"}
~~~

~~~promql
scrape_samples_scraped{job=~".*orders-api.*"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job=~".*orders-api.*"}
~~~

`job` được Operator sinh từ monitor/jobLabel hoặc labels; regex là **minh họa** để tìm trong lab, không đảm bảo tên job có `orders-api` mọi bản. Đọc labels thật trên Targets rồi query theo đúng `job` và `instance`.

Nếu `up=1` nhưng metrics ứng dụng thiếu:

- Endpoint có thật sự xuất metric đó không?
- `metricRelabelings` có drop tên/labels không?
- Metric có xuất hiện trong request nhưng bị vượt `sampleLimit`/`targetLimit` không?
- PromQL đang dùng nhãn `namespace`/`service`/`pod` không tồn tại?
- Có remote write/federation/filter khiến datasource Grafana khác local?
- Metric là counter/histogram mới chưa xuất vì chưa có sự kiện?

Không dùng `up=1` để chứng minh đủ mọi raw metrics hoặc tính chính xác SLI.

## 11. RBAC, EndpointSlice và Kubernetes SD: chọn đúng vẫn có thể không tìm thấy

### 11.1. Ai cần đọc cái gì?

Thường có **hai identities**:

1. **Prometheus Operator ServiceAccount**: cần quyền quan sát các Monitor CRs và reconcile tài nguyên/config.
2. **Prometheus Server ServiceAccount** (ví dụ `system:serviceaccount:monitoring:prometheus`): cần Kubernetes discovery permissions như `get/list/watch` đối với `Services`, `Pods`, `Endpoints` hoặc `EndpointSlices` và `Namespaces` phù hợp theo role và phạm vi.

Không nhầm quyền của Operator với quyền của Prometheus Server. Operator tạo scrape job hợp lệ vẫn có thể dẫn tới **Prometheus Kubernetes SD fail** vì ServiceAccount của Prometheus không list/watch được tài nguyên đích.

### 11.2. Kiểm tra quyền theo đúng danh tính

Khi có quyền impersonation, có thể hỏi API server mà **không chỉnh RBAC**:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices \
  --api-group=discovery.k8s.io -n apps \
  --as=system:serviceaccount:monitoring:prometheus
~~~

Thay namespace, service account name và discovery role theo triển khai thực. Nếu thao tác impersonation bị `Forbidden`, bạn cần quyền kiểm tra RBAC từ cluster admin; **không suy thiếu RBAC chỉ vì không được impersonate**.

Đối với kiểm tra quyền Operator quan sát Monitor CRs, dùng Operator SA thực và:

~~~bash
kubectl auth can-i list servicemonitors \
  --api-group=monitoring.coreos.com -n apps \
  --as=system:serviceaccount:monitoring:prometheus-operator
~~~

Operator SA name ở trên chỉ là placeholder. Một cluster có nhiều Operators có controller-ID filtering/namespace watch phạm vi riêng.

### 11.3. Chuyển từ Endpoints sang EndpointSlice

Tài liệu troubleshooting của Prometheus Operator nêu việc Kubernetes mới deprecate legacy `v1 Endpoints`, khuyến nghị EndpointSlice. Việc chuyển role discovery cần đồng bộ:

- Version Prometheus và Operator hỗ trợ vai trò `EndpointSlice` tương ứng.
- Quyền `get/list/watch endpointslices.discovery.k8s.io` cho **Prometheus SA**.
- Quyền Operator SA với EndpointSlice khi nó quản lý/discover một số resources hệ thống như kubelet.
- `ServiceMonitor.spec.serviceDiscoveryRole: EndpointSlice` hoặc cấu hình mặc định phù hợp của Prometheus CR/Operator.
- Service/EndpointSlice tồn tại trong namespace được phép.
- Test targets thực trước khi xóa legacy Endpoints/config cũ.

**Không chỉ thêm một flag** rồi chuyển toàn production sang EndpointSlice mà chưa cập nhật RBAC; phát sinh “Monitor tồn tại nhưng target không xuất hiện” là triệu chứng rất điển hình.

### 11.4. NetworkPolicy và TLS/auth là các lớp khác

Khi đã có target nhưng `up=0`:

- NetworkPolicy có cho phép egress từ Prometheus Pod tới target Pod IP:port không?
- Có mTLS/service mesh sidecar làm thay đổi path/port hoặc yêu cầu auth không?
- Endpoint thật là HTTP hay HTTPS? Cấu hình `scheme` và `tlsConfig` đúng chưa?
- Bearer token/ServiceAccount token/Secret có đúng namespace và quyền?
- Metrics endpoint có bind `127.0.0.1` thay vì `0.0.0.0` trong container không?
- Container port khai báo tên đúng nhưng tiến trình app có thực sự listen cổng không?

Khi thấy `connection refused` hoặc `403`, không nên “sửa” bằng `serviceMonitorSelector: {}`. Đó là rủi ro mở rộng discovery mà không giải quyết lỗi kết nối.

### 11.5. ServiceMonitor vs PodMonitor trong multi-tenant

| Yêu cầu | ServiceMonitor | PodMonitor |
|---|---|---|
| Đội ứng dụng công bố Service ổn định | Phù hợp | Có thể nhưng cần quyết định |
| Không có Service, scrape trực tiếp batch pods | Cần tạo Service hoặc mô hình khác | Phù hợp |
| Tận dụng Service port name | Có | Không dùng Service port |
| Theo dõi Pod riêng theo Pod labels | Qua Service selector/Endpoints | Trực tiếp |
| Cross-namespace | `namespaceSelector.matchNames/any` | `namespaceSelector.matchNames/any` |
| Giới hạn owner qua Monitor CR labels | `serviceMonitorSelector` | `podMonitorSelector` |
| Để team tự tạo Monitor tùy ý | Cần admission/namespace policy | Cần policy tương tự |
| Tránh duplicate scrape | Chọn ownership rõ | Tránh trùng với ServiceMonitor |

## 12. Security và chi phí vận hành của selector quá rộng

### 12.1. Selector là ranh giới thu thập dữ liệu

Khi Prometheus được cấu hình:

~~~yaml
serviceMonitorNamespaceSelector: {}
serviceMonitorSelector: {}
~~~

nó có thể chọn **mọi ServiceMonitor CR** mà Operator thấy, không chỉ Monitor của một team. Monitor còn có `namespaceSelector.any: true` có thể nhắm tới Services ở mọi namespace. Việc này làm tăng vùng ảnh hưởng của một manifest sai hoặc không được review.

Nguy cơ:

- Scrape nhầm endpoint vốn chỉ dành cho quản trị nội bộ.
- Tải/băng thông tăng mạnh khi nhiều teams tạo Monitor trùng.
- Metric labels có thông tin môi trường, topology hoặc user identifiers bị gửi ra remote backend.
- Một team tác động tới cardinality/CPU/RAM của Prometheus chung.
- Secret authentication hoặc TLS config nằm ngoài ownership được cấp.
- Một Monitor có `relabelings` rộng có thể xóa labels phân biệt nguồn.

Kubernetes RBAC chặn việc đọc/ghi API; **label selectors tự chúng không phải biện pháp authorization**. Phải phối hợp Kubernetes RBAC, AdmissionPolicy/Gatekeeper/Kyverno tùy hệ thống, namespace scoping, network policy và storage tenant isolation.

### 12.2. Phân tách quyền các team

Một chiến lược:

1. Team Platform quản lý Prometheus CR và selector namespaces.
2. Các namespace ứng dụng được dán nhãn khi đã được duyệt cho monitoring.
3. Team ứng dụng chỉ được tạo ServiceMonitor/PodMonitor trong namespace được phép.
4. Admission kiểm tra `namespaceSelector.any`, endpoint URL/port/path/auth fields và labels theo policy.
5. Chỉ một tập Monitor metadata labels được Platform chấp nhận.
6. Giám sát số targets, samples/s, new series/s và rejected config events.
7. Có review nếu thêm cross-namespace target hoặc cho phép exporter high-cardinality.

Không mặc định rằng gắn nhãn `release: monitoring` đủ tạo ranh giới bảo mật: một tenant có quyền sửa metadata.labels của chính Monitor có thể tự gắn nhãn ấy nếu không bị policy ngăn.

### 12.3. Selector càng rộng, cardinality càng dễ tăng

Ví dụ một Monitor chọn 2 Services, mỗi Service có 3 Pods và exporter xuất 500 metrics ổn định:

~~~text
2 Services × 3 Pods × 500 series = 3,000 raw series (xấp xỉ)
~~~

Nếu đổi `selector: {}` làm nó chọn 200 Services thay vì 2, số targets và metrics có thể tăng hai bậc độ lớn, đặc biệt khi Services có nhiều Pods, histograms hoặc labels không giới hạn.

Đừng lấy ví dụ này làm công thức chính xác cho mọi service discovery role: số endpoints phụ thuộc Pods/ports/scrape job dedup, target selectors và mỗi exporter. Hãy đo trên staging hoặc so `scrape_samples_scraped` và TSDB cardinality/series churn thực.

### 12.4. Monitor được chọn không có nghĩa mọi label được lưu

Chọn Service/Pod bằng label selector là **bước discovery**. Việc có nhãn nào trên stored samples còn phụ thuộc:

- Target relabeling và metadata labels được copy.
- `targetLabels`/`podTargetLabels`.
- `metricRelabelings` và external labels.
- Scrape target identity `job`/`instance`.
- Recording rules và remote write relabeling.

Không tăng số labels của mọi series chỉ để “dễ xem” Kubernetes metadata. Hãy chọn số chiều hữu hạn phục vụ dashboards/alerts thật.


## 13. Những dạng label selector ngoài `matchLabels`

### 13.1. `matchLabels` là phép AND trên các cặp

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      monitoring: enabled
~~~

ServiceMonitor với selector trên chỉ chọn Service có **cả hai** nhãn và đúng giá trị. Một Service chỉ có `monitoring=enabled` nhưng app name khác không match. Với PodMonitor, quy tắc tương tự nhưng xét **Pod.metadata.labels**.

Nhiều người nhìn thấy một label đúng rồi kết luận “đã match”; cách kiểm tra phải đọc **toàn bộ** selector, không chỉ một key.

### 13.2. `matchExpressions` cho danh sách/điều kiện

~~~yaml
spec:
  selector:
    matchExpressions:
      - key: app.kubernetes.io/component
        operator: In
        values:
          - api
          - worker
      - key: monitoring
        operator: Exists
~~~

Ví dụ này chọn Service/Pod có component thuộc `api/worker` **và** có nhãn `monitoring`. Các expressions trong một selector được kết hợp theo semantics Kubernetes LabelSelector; `matchLabels` nếu đồng thời có mặt cũng là một phần điều kiện kết hợp.

Các operators của Kubernetes include `In`, `NotIn`, `Exists`, `DoesNotExist`. Không nhầm `Exists` với “giá trị bằng true”: chỉ cần label key tồn tại, kể cả khi giá trị là `"false"`.

### 13.3. Không dùng selector như một biểu thức PromQL

Kubernetes label selector:

~~~yaml
selector:
  matchLabels:
    status: ready
~~~

khác với PromQL label matcher:

~~~promql
up{status="ready"}
~~~

Phần đầu quyết định **Kubernetes objects nào được chọn**; phần sau lọc **time series đã ingest**. Chạy một PromQL selector phù hợp không xác nhận CRD Monitor đã được selected; và gắn `status: ready` vào Service metadata không tự tạo target label `status="ready"` trong TSDB.

### 13.4. Selector rỗng và matchExpressions rỗng

Một label selector object rỗng `{}` trên `ServiceMonitor.spec.selector` có thể chọn **tất cả Services trong target namespace scope**. Khi dùng rộng có thể vô tình scrape nhầm hàng trăm Services hoặc không có port `metrics`. Trên Prometheus CR, `serviceMonitorSelector: {}` chọn mọi Monitor **trong Monitor namespace scope**.

Ngược lại `spec.selector: null` ở các fields **bắt buộc** của ServiceMonitor/PodMonitor có thể bị validator từ chối; không dùng phép so sánh nil/empty của Prometheus CR để suy rằng thiếu `Monitor.spec.selector` hợp lệ.

### 13.5. Đặt namespace và Monitor labels rõ mục đích

Một convention có thể dùng:

~~~text
Namespace label: monitoring-scope=enabled
Monitor label:   monitoring-owner=platform
Service label:   app.kubernetes.io/name=orders-api
Pod label:       app.kubernetes.io/name=orders-api
Target label:    service=orders-api
~~~

Những label names/values là **ví dụ contract**, không phải chuẩn bắt buộc của Prometheus Operator. Team Platform cần thống nhất ai được gắn/chỉnh từng nhãn, vì đổi một label ở Namespace có thể **đồng thời** làm rất nhiều Monitors xuất hiện hoặc biến mất.

## 14. Runbook: ServiceMonitor/PodMonitor có mà Prometheus không thấy target

### 14.1. Checklist 12 bước theo đúng thứ tự

1. **Xác nhận CRD và instance:** `kubectl get prometheus -A`, `kubectl get servicemonitors -A`, `kubectl get podmonitors -A`.
2. **Chọn Prometheus CR đúng:** đọc `spec.serviceMonitorSelector`/`podMonitorSelector` và namespace selectors; đừng nhầm với Prometheus replica ở instance khác.
3. **So Monitor metadata labels:** Monitor có đủ `matchLabels`/`matchExpressions` theo Prometheus CR không?
4. **So namespace chứa Monitor:** được Prometheus CR namespace selector cho phép không?
5. **Kiểm tra Operator reconcile:** resource có bị reject, lỗi validation/events hoặc Operator logs không?
6. **Kiểm tra generated scrape config:** Monitor namespace/name có thành job trong loaded config chưa?
7. **So target namespace scope:** `Monitor.spec.namespaceSelector` có bao gồm nơi Service/Pod đang tồn tại không?
8. **So target metadata labels:** ServiceMonitor match Service labels; PodMonitor match Pod labels.
9. **Nếu dùng ServiceMonitor:** Service có endpoint backend từ `spec.selector` không, và Service port name có đúng `endpoints.port` không?
10. **Nếu dùng PodMonitor:** Pod có named container port đúng `podMetricsEndpoints.port` không?
11. **Kiểm tra K8s SD/RBAC/network:** Prometheus SA có list/watch resources ở namespace đó không, có EndpointSlice hay Endpoints, TLS/path/auth đúng không?
12. **Xác minh PromQL/TSDB:** target đã active/up chưa, metric có bị filter/drop, datasource/labels/time range đúng không?

Nên ghi trạng thái từng bước **PASS/FAIL/UNKNOWN**. Chỉ thay đổi cấu hình ở tầng xác định được nguyên nhân; tránh mở `{}`/`any:true` hàng loạt rồi tuyên bố “đã sửa”.

### 14.2. Một bảng phân nhánh nhanh

| Điều thấy được | Bước kế tiếp |
|---|---|
| Không có CRD `servicemonitors.monitoring.coreos.com` | Xác minh Operator/CRD installation |
| Monitor không tồn tại trong namespace dự kiến | Kiểm tra namespace/apply/GitOps |
| Monitor tồn tại nhưng không có trong config của Prometheus | Kiểm tra **Prometheus Monitor selectors, namespace scope, Operator events** |
| Job có trong config nhưng Service Discovery không có target | Kiểm tra **Monitor selector, target namespace, Service/Pod metadata, EndpointSlice, RBAC** |
| SD có target nhưng Active Targets không có | Kiểm tra target relabelings/dropped targets/port role |
| Target Active nhưng DOWN | Xem `lastError`: network, HTTP, TLS, auth, path |
| Target UP nhưng metric không có | Exporter content, metricRelabelings, query selector, scrape limits |
| Có 2 jobs cùng scrape 1 endpoint | So ServiceMonitor và PodMonitor/duplicate Monitors |
| Tạo Monitor ở namespace khác mới bị mất | Xem Prometheus `*MonitorNamespaceSelector` và Monitor `namespaceSelector` |
| Sau Helm upgrade đột nhiên Monitor biến mất | So rendered Prometheus CR selectors và chart upgrade notes |

### 14.3. Tự ghi evidence phục vụ incident

~~~text
Prometheus CR name/namespace/version:
Operator version/controller-id:
Monitor kind/name/namespace:
Monitor metadata.labels:
Prometheus monitor selector:
Prometheus monitor namespace selector:
Monitor.spec.selector:
Monitor.spec.namespaceSelector:
Matched Services or Pods:
Port name, path and scrape interval:
Generated job present?:
Discovery target present?:
Active target health/lastError:
RBAC/EndpointSlice status:
PromQL query and datasource:
Change that introduced the issue:
Root cause and minimal fix:
~~~

Không đính kèm Secrets, bearer tokens, full config có credentials hoặc metadata nhạy cảm vào ticket công khai.

### 14.4. Cách sửa ít rủi ro theo từng tầng

**Monitor không được chọn:** gắn đúng metadata label vào Monitor **hoặc** thay selector của Prometheus CR theo policy đã duyệt. Không thay Service labels lúc này nếu service đang được chọn đúng ở tầng sau.

**Monitor đã được chọn, Service không match:** sửa `Service.metadata.labels` hoặc `ServiceMonitor.spec.selector` cho đúng contract; kiểm tra không làm Service selector backend bị ảnh hưởng vì `metadata.labels` và `spec.selector` là hai field khác nhau.

**Service match nhưng không có Endpoints:** kiểm tra `Service.spec.selector`, Pods/Ready conditions và `EndpointSlice`. Không sửa `ServiceMonitor.metadata.labels` vì nó đã được chọn.

**Target DOWN do HTTP 404:** sửa `endpoints.path`/`podMetricsEndpoints.path` theo exporter thật. Không mở namespace selector.

**Target DOWN do 403:** kiểm tra auth, TLS, network policy và quyền endpoint; không tự bỏ xác thực để thử trên production.

**Metric missing sau metricRelabelings:** kiểm tra rule drop/filter và metric contract, giữ `up`/scrape health để phát hiện lỗi.

### 14.5. Phân biệt trách nhiệm giữa Operator và Prometheus

- Operator không chọn Monitor: xử lý **CR selectors/reconciliation**.
- Operator chọn Monitor và sinh job: xử lý **Service/Pod discovery, RBAC và relabeling**.
- Prometheus có Active target nhưng scrape lỗi: xử lý **network/TLS/app endpoint**.
- Scrape khỏe nhưng query sai: xử lý **metric labels, PromQL, relabeling/TSDB/datasource**.

Tách đúng vai trò giúp không lãng phí thời gian sửa exporter khi chính Monitor chưa từng được chọn.

## 15. Lab: xác minh hai tầng selector bằng thao tác read-only

### 15.1. Điều kiện tiên quyết

Lab giả định:

- Cluster **thử nghiệm** đã cài Prometheus Operator CRDs.
- Có namespace `monitoring` và `apps`.
- Prometheus CR tên `k8s-observability` ở `monitoring`.
- Service `orders-api` và ServiceMonitor `orders-api` ở `apps`.
- PodMonitor `batch-worker` chọn một Pod test ở `apps`.
- Người học có quyền **đọc** CRs/Service/Pod/API và truy cập Prometheus UI theo chính sách.

Những tên resources là **giả định**, không phải dữ liệu đã biết về cluster. Toàn bộ commands bên dưới là read-only, ngoại trừ tùy chọn port-forward mở một tunnel local tạm thời; không có lệnh nào được thực thi ở production.

### 15.2. Bước A — Đối chiếu selectors trên CR

~~~bash
kubectl -n monitoring get prometheus k8s-observability -o yaml

kubectl -n apps get servicemonitor orders-api -o yaml
kubectl -n apps get podmonitor batch-worker -o yaml
~~~

Điền:

~~~text
serviceMonitorSelector:
serviceMonitorNamespaceSelector:
podMonitorSelector:
podMonitorNamespaceSelector:
ServiceMonitor.metadata.labels:
PodMonitor.metadata.labels:
Monitor.spec.namespaceSelector:
~~~

Nếu selector của Prometheus có nhãn `monitoring-owner: platform`, cả hai Monitors phải có nhãn đó và nằm trong namespace scope cho phép.

### 15.3. Bước B — Kiểm tra Services và Pods match

~~~bash
kubectl -n apps get services \
  -l app.kubernetes.io/name=orders-api --show-labels

kubectl -n apps get pods \
  -l app.kubernetes.io/name=batch-worker --show-labels

kubectl -n apps get service orders-api -o yaml

kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=orders-api
~~~

So bảng:

| Đối tượng | Label cần thấy | Port cần thấy |
|---|---|---|
| Service orders-api | `app.kubernetes.io/name=orders-api` | `spec.ports[].name=metrics` |
| Pods orders-api | `app.kubernetes.io/name=orders-api` | `containerPort` được Service targetPort tham chiếu |
| Pods batch-worker | `app.kubernetes.io/name=batch-worker` | `containers[].ports[].name=metrics` |

Một Pod có nhãn đúng nhưng không được Service chọn nếu `Service.spec.selector` khác. Một Service có nhãn đúng nhưng port `web` thay vì `metrics` cũng không match `ServiceMonitor.endpoints.port=metrics`.

### 15.4. Bước C — Kiểm tra quyền ở tầng discovery

Nếu có quyền impersonation, thử:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices -n apps \
  --api-group=discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prometheus
~~~

Nếu quyền impersonation bị chặn, báo chủ quản RBAC; đừng nâng quyền cho Prometheus bừa bãi. Nếu `serviceDiscoveryRole` đang dùng legacy Endpoints, cần kiểm tra tài nguyên/permissions đúng role thực.

### 15.5. Bước D — Xác minh job và targets trên UI

Nếu có Service port tới Prometheus và được phép port-forward:

~~~bash
kubectl -n monitoring port-forward \
  svc/prometheus-operated 9090:9090
~~~

Tên Service `prometheus-operated` là **ví dụ thường thấy**, không đảm bảo tồn tại. Kiểm tra `kubectl -n monitoring get services` để tìm đúng Service. Port-forward chỉ mở tunnel local trong thời gian chạy, dừng bằng Ctrl+C.

Ở terminal khác:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

Xác định job generated của `ServiceMonitor/apps/orders-api` và `PodMonitor/apps/batch-worker`, rồi kiểm tra active target health/lastScrape/lastError. Đừng đưa config full vào logs công khai.

### 15.6. Bước E — Query PromQL từ đúng Prometheus instance

~~~promql
up
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

Nếu có metric ứng dụng ổn định:

~~~promql
rate(http_requests_total[5m])
~~~

Các biểu thức là mẫu kiểm tra; hãy lọc `job`/`instance` theo những labels thực trên Targets thay vì đoán. Đặc biệt, raw `up` do scrape engine tạo có thể còn ngay cả khi metric ứng dụng bị metricRelabelings drop.

### 15.7. Bước F — Trả lời ba câu hỏi của lab

1. **ServiceMonitor đã được Prometheus CR chọn chưa?** Bằng chứng là selector match và có job trong loaded config.
2. **Service/Pod đích đã được discover và scrape chưa?** Bằng chứng là metadata labels/Endpoints và target health.
3. **Samples có vào TSDB không?** Bằng chứng là metric cụ thể qua PromQL đúng labels/time range.

Nếu không có nguồn quan sát một trong ba tầng, ghi `UNKNOWN` và giải thích quyền/API thiếu. Không coi việc thấy ServiceMonitor object trong Kubernetes đã là đủ để kết luận scrape thành công.


## 16. Tình huống thực tế và bảng chẩn đoán nhanh

### 16.1. Tình huống A — ServiceMonitor đúng nhãn Service nhưng không có trong config

~~~yaml
# Prometheus CR nằm ở monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-owner: platform
  # serviceMonitorNamespaceSelector: không khai báo

# ServiceMonitor nằm ở apps
metadata:
  labels:
    monitoring-owner: platform
~~~

ServiceMonitor có nhãn đúng nhưng ở **namespace apps**, trong khi Prometheus mặc định chỉ tìm ServiceMonitors ở **namespace monitoring** khi namespace selector null. Khắc phục bằng cách cho phép namespace apps qua `serviceMonitorNamespaceSelector` theo policy, hoặc đặt Monitor trong monitoring và chọn target namespace phù hợp.

**Không phải lỗi** của `ServiceMonitor.spec.selector` vì Monitor chưa được Prometheus chọn.

### 16.2. Tình huống B — Prometheus chọn Monitor, Service vẫn không match

~~~yaml
# ServiceMonitor.spec.selector
matchLabels:
  app.kubernetes.io/name: orders-api

# Service.metadata.labels
app.kubernetes.io/name: orders
~~~

Chỉ một khác biệt `orders-api` vs `orders` đủ khiến Service không match. Hãy sửa metadata label của Service hoặc selector Monitor theo contract. Không đổi `Service.spec.selector` trừ khi Pods backend cũng đang bị chọn sai.

### 16.3. Tình huống C — Service match, không có endpoints

Service có `metadata.labels` đúng nhưng `spec.selector.app=orders`, còn Pod có `app=checkout`. ServiceMonitor chọn Service, nhưng Service không có endpoint backend phù hợp.

**Fix đúng tầng:** sửa `Service.spec.selector`/Pod labels để Service có ready endpoints, đồng thời giữ tính đúng của routing ứng dụng. Không tăng `Prometheus.serviceMonitorSelector`.

### 16.4. Tình huống D — Tên port không khớp

~~~yaml
# Service.spec.ports
- name: http-metrics
  port: 9102

# ServiceMonitor.spec.endpoints
- port: metrics
~~~

Cả Monitor và Service đều có thể match labels, nhưng `metrics` không phải tên Service port. Sửa `endpoints.port: http-metrics` hoặc đổi Service port name có kế hoạch. Đừng thay bằng `port: "9102"` nếu đang dùng trường yêu cầu **tên**.

### 16.5. Tình huống E — PodMonitor không có Service vẫn scrape được

Pod `batch-worker` có labels match và container port tên `metrics`. PodMonitor có `spec.selector` và `podMetricsEndpoints.port: metrics`. Kubernetes Service chưa được tạo.

**Kết luận:** Điều này **có thể hợp lệ**. PodMonitor trực tiếp chọn Pod; không phải cứ thiếu Service là phải đổi sang ServiceMonitor.

### 16.6. Tình huống F — Monitor chọn target ở namespace khác nhưng RBAC thiếu

ServiceMonitor ở monitoring có `spec.namespaceSelector.matchNames: [apps]`. Generated config đã có job, nhưng Prometheus ServiceAccount không list/watch được `EndpointSlices` ở apps.

**Fix đúng tầng:** xác nhận discovery role và cấp RBAC tối thiểu theo quyền đã duyệt. Không dùng `any: true` để bypass RBAC; label selector không cấp quyền Kubernetes API.

### 16.7. Tình huống G — Helm values có `{}` nhưng rendered CR yêu cầu nhãn release

Kube-prometheus-stack render:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    release: observability
~~~

Monitor chỉ có `team: commerce` nên không được chọn. Sửa label trên Monitor hoặc cấu hình chart values **theo đúng chart version**, sau đó kiểm tra lại Prometheus CR. Đừng copy cờ `serviceMonitorSelectorNilUsesHelmValues` từ chart cũ khi chưa kiểm tra upgrade notes.

### 16.8. Tình huống H — ServiceMonitor và PodMonitor cùng scrape một endpoint

Có hai jobs trên Targets cùng một `PodIP:9102/metrics`, khác `job` label.

**Hệ quả:** scrape traffic, sample ingest và cardinality tăng; query gộp theo service có thể đếm đôi. Review ownership, loại Monitor không cần và đo samples/series rate trước/sau. Không cố dùng `sum without(job)` để “sửa” duplication.

### 16.9. Tình huống I — Service tồn tại, target UP, metric nghiệp vụ vắng

`up=1` nhưng `http_requests_total` không thấy. Các khả năng gồm exporter chưa emit metric, metric name thay đổi, `metricRelabelings` drop, nhãn PromQL không match hoặc đang query backend khác.

**Không phải lỗi chắc chắn** của selector. Đọc một mẫu `/metrics` đã được phép, compare `scrape_samples_scraped` với `scrape_samples_post_metric_relabeling`, rồi query raw metric.

### 16.10. Tình huống J — Monitor mới khiến TSDB tăng cardinality quá nhanh

Monitor có `spec.selector: {}` và `namespaceSelector.any: true`, vô tình match nhiều Services. Operator sinh jobs rộng, Prometheus tăng targets và samples/s; một số exporters xuất nhãn `request_id` khiến series churn vọt.

**Bài học:** Resource selector là quyết định **capacity/security**. Rollback/thu hẹp selection theo quy trình, sửa instrumentation unbounded labels và theo dõi `prometheus_tsdb_head_series` cùng created rate, không chỉ thay scrape interval để che triệu chứng.

### 16.11. Bảng triệu chứng → tầng lỗi

| Triệu chứng | Tầng nghi ngờ | Kiểm tra ưu tiên |
|---|---|---|
| Kubernetes không nhận kind ServiceMonitor | CRD installation | `kubectl api-resources` |
| Monitor object không tồn tại | Namespace/GitOps/apply | `kubectl get servicemonitors -A` |
| Monitor không vào generated config | Prometheus selectors / Operator validation | `Prometheus.spec.*Selector`, events/logs |
| Monitor metadata labels đúng, vẫn không được chọn | Monitor namespace scope hoặc chart template | `*MonitorNamespaceSelector`, rendered CR |
| Monitor được chọn nhưng không có Service | `ServiceMonitor.spec.selector` / target namespace | `kubectl get svc -l ...` |
| Service match nhưng không có Pods | `Service.spec.selector` / Pod readiness | Pods và EndpointSlices |
| PodMonitor không có target | `PodMonitor.spec.selector` / container port | Pod labels/ports/namespace |
| Port bằng số nhưng target không có | `endpoints.port`/`podMetricsEndpoints.port` semantics | Named Service/Pod port |
| Target ở SD nhưng không active | Target relabel drop | DiscoveredLabels vs labels |
| Target DOWN với HTTP 404 | Exporter path | `path` và web handler |
| Target DOWN với 401/403 | Auth/TLS/authorization | Scheme/secret/credentials |
| Target DOWN với timeout | NetworkPolicy, DNS, routing, timeout | Probe network từ đúng Prometheus Pod |
| Target không có ở namespace khác | Namespace selection hoặc RBAC | matchNames/any, ServiceAccount permissions |
| Một số targets mất sau chuyển EndpointSlice | RBAC/role migration | `serviceDiscoveryRole`, permissions |
| `up=1` nhưng metric thiếu | Exporter/metric relabeling/query | `/metrics`, sample counts, raw PromQL |
| Metrics xuất hai lần | Duplicate ServiceMonitor/PodMonitor | Job/endpoint inventory |
| Thấy nhiều targets bất thường | Selector mở rộng quá mức | `{}`, `any:true`, labels |
| Sau Helm upgrade Monitor biến mất | Values→rendered CR thay đổi | Helm history/chart notes/Prometheus CR |
| Kết quả PromQL bị lẫn cluster | Target/external labels không nhất quán | `job`, `instance`, `cluster` |
| Config thay đổi nhưng Targets không đổi | Operator reject/reconcile hoặc reload chưa thành | Events, loaded config, operator logs |
| Monitor không được ghi trong Secret config | Prometheus Monitor selection | Monitor namespace + labels + CRD |
| Không thấy RBAC lỗi trong `kubectl auth can-i` | Thử sai SA hoặc thiếu quyền impersonate | Xác định identity thực và logs |
| Metadata labels có email/user IDs | Quy tắc cardinality/security | Review targetLabels/podTargetLabels |
| Alert mất sau đổi Service selector | Scrape metric không còn | Targets, rule expressions, raw data |
| Query rỗng chỉ ở Grafana | Datasource/labels/query time | So local Prometheus API và backend |
| Một exporter quá nhiều bucket series | Histogram label/bucket cardinality | TSDB status, samples per scrape |

### 16.12. Ba mức chẩn đoán không được gộp làm một

**Mức 1 — Đối tượng Monitor được chọn:** Có generated job và config hợp lệ chưa?

**Mức 2 — Kubernetes target được discover:** Có Service/Pod + endpoint đúng chưa? Monitor.spec.selector, namespace, port name, RBAC có đúng không?

**Mức 3 — Metrics đã scrape và lưu:** Target active/UP? `/metrics` có data? PromQL và labels đúng?

Một tài liệu incident tốt ghi rõ đang fail ở mức nào, thay vì chỉ mô tả “Prometheus không thấy ứng dụng”.

## 17. Bài tập có đáp án

### Bài A — Selector Prometheus chọn object nào?

Prometheus CR có:

~~~yaml
serviceMonitorSelector:
  matchLabels:
    team: platform
~~~

Nhãn trên **Service** của app là `team: platform`, nhưng `ServiceMonitor.metadata.labels` chỉ có `team: commerce`. Monitor có được chọn không?

**Đáp án:** **Không.** `serviceMonitorSelector` match ServiceMonitor.metadata.labels, không match Service.metadata.labels. Đổi nhãn Monitor hoặc Prometheus selector theo policy, không lấy nhãn Service làm bằng chứng.

### Bài B — Monitor đúng nhãn, sai namespace

Prometheus ở monitoring có `serviceMonitorSelector: {}` và không khai báo `serviceMonitorNamespaceSelector`. ServiceMonitor ở apps có được chọn mặc định không?

**Đáp án:** Không. Resource selector rỗng match tất cả **Monitors trong phạm vi namespace**, nhưng namespace selector null mặc định chỉ cùng namespace `monitoring`.

### Bài C — Resource selector nil khác rỗng

Prometheus CR có `podMonitorSelector: {}` và `podMonitorNamespaceSelector: {}`. Nó chọn những PodMonitors nào?

**Đáp án:** Tất cả PodMonitors trong **mọi namespace**, nếu không có các ràng buộc khác. Đây là phạm vi rộng cần kiểm soát RBAC/admission và capacity. `podMonitorSelector: null` thì không chọn objects qua selector ấy.

### Bài D — Prometheus namespace selector nào theo labels?

Muốn Prometheus chọn Monitors ở namespaces có nhãn `monitoring-scope=enabled` thì dùng field nào?

**Đáp án:** `serviceMonitorNamespaceSelector.matchLabels` hoặc `podMonitorNamespaceSelector.matchLabels` ở **Prometheus.spec**, tùy loại Monitor. Nó match `Namespace.metadata.labels`.

### Bài E — Monitor target namespace theo tên

ServiceMonitor ở monitoring muốn tìm Service ở apps. Dùng:

~~~yaml
namespaceSelector:
  matchNames: [apps]
~~~

trong `ServiceMonitor.spec` có phù hợp không?

**Đáp án:** Có. Còn Prometheus `serviceMonitorNamespaceSelector` quyết định nó có chọn **ServiceMonitor ở monitoring** hay không, không quyết định trực tiếp Service ở apps.

### Bài F — ServiceMonitor chọn nhãn nào?

ServiceMonitor có `spec.selector.matchLabels.app=api`. Service có `metadata.labels.app=web` nhưng Pod có `metadata.labels.app=api`. Monitor có chọn Service không?

**Đáp án:** Không. ServiceMonitor chọn **Service.metadata.labels**, không chọn Pod. Pod label chỉ liên quan tới `Service.spec.selector` và backend endpoints.

### Bài G — Service selector quyết định cái gì?

Service.metadata.labels match ServiceMonitor, nhưng Service.spec.selector không match bất kỳ Pod. Điều gì có thể xảy ra?

**Đáp án:** Monitor có thể đã được chọn nhưng Service không có ready backend endpoints, nên không tạo được các scrape targets hữu ích. Phải sửa Service-to-Pod selection/EndpointSlices, không sửa Monitor metadata labels.

### Bài H — Service port tên khác số

Service có `ports: [{name: web-metrics, port: 9102}]`. ServiceMonitor `endpoints.port: "9102"` có đúng ý nghĩa không?

**Đáp án:** Không. `ServiceMonitor.endpoints.port` tham chiếu **tên Service port**, phải là `web-metrics`. `"9102"` vẫn là chuỗi nhưng không match tên port đang có.

### Bài I — PodMonitor chọn port ở đâu?

Pod có containerPort số `9187` và tên `metrics`. PodMonitor `podMetricsEndpoints.port: metrics` dựa vào Service port name hay Pod/container port name?

**Đáp án:** Tên port được khai báo trên **Pod/container**. PodMonitor không cần Kubernetes Service.

### Bài J — Có cần Service để dùng PodMonitor?

Một batch worker Pod không có Service, nhưng có metrics endpoint ở named container port và labels match. PodMonitor có thể tạo scrape target không?

**Đáp án:** Có, nếu namespace/discovery/RBAC/network và endpoint config đúng. Đó là mục đích của PodMonitor.

### Bài K — Monitor namespaceSelector rỗng

PodMonitor ở apps khai báo `namespaceSelector: {}` nhưng target Pod ở payments. Có tự chọn toàn cluster không?

**Đáp án:** Không mặc định. Theo CRD NamespaceSelector dùng trong Monitor, chọn mọi namespace là `any: true`; còn không chỉ định hoặc object rỗng không có `any:true` thì không nên suy nó bật all namespaces. Dùng `matchNames: [payments]` khi cần giới hạn.

### Bài L — Nhiều matchLabels

Monitor selector yêu cầu đồng thời `app=api` và `monitoring=enabled`. Service chỉ có `app=api`. Có match không?

**Đáp án:** Không, vì các điều kiện `matchLabels` được kết hợp **AND**.

### Bài M — matchExpressions Exists

Monitor selector có:

~~~yaml
matchExpressions:
  - key: monitoring
    operator: Exists
~~~

Service có `monitoring: "false"`. Có match không?

**Đáp án:** Có. `Exists` chỉ yêu cầu **key tồn tại**, không đánh giá chuỗi `"false"` như boolean false.

### Bài N — Helm chart render khác values

Helm values thể hiện `serviceMonitorSelector: {}` nhưng Prometheus CR thực có `matchLabels.release=monitoring-stack`. Monitor thiếu nhãn `release`. Tầng nào đang chặn?

**Đáp án:** **Prometheus CR chọn Monitor**, do chart template/rendered selector. Xem chart version/upgrade notes và CR thực, không chỉ raw Helm values.

### Bài O — Annotation có đủ không?

Service có annotation `prometheus.io/scrape: "true"`, chưa có Monitor hoặc scrape config đọc annotation. Prometheus Operator có bắt buộc tự scrape không?

**Đáp án:** Không. Annotation chỉ có tác dụng khi cấu hình discovery/relabeling thực sử dụng nó. Operator không biến mọi annotation thành ServiceMonitor tự động.

### Bài P — RBAC thiếu, selector đúng

Generated scrape job đã có và Service match, nhưng Prometheus SA không list/watch được EndpointSlices ở namespace apps. Đổi `ServiceMonitor.spec.selector: {}` có sửa được không?

**Đáp án:** Không. Phải xác nhận discovery role và quyền của đúng Prometheus ServiceAccount; label selector không cấp quyền Kubernetes API.

### Bài Q — Target đã active nhưng DOWN

Targets có `orders-api:9102` và `lastError: server returned HTTP status 404`. Đây có phải bằng chứng `serviceMonitorSelector` chưa match?

**Đáp án:** Không. Target đã active nên ít nhất discovery pipeline đã tạo target. Lỗi nằm ở HTTP path/handler hoặc proxy; kiểm tra `endpoints.path` và exporter.

### Bài R — Target UP nhưng thiếu metric

`up=1`, `scrape_samples_scraped=500` và `scrape_samples_post_metric_relabeling=300`. Điều gì cần điều tra?

**Đáp án:** Một phần samples đã bị metric relabeling/filter; xem `metricRelabelings` và metric name/labels. Nhưng không phải mọi chênh lệch đều là lỗi; nếu drop có chủ đích vẫn hợp lệ.

### Bài S — Duplicate scrape

ServiceMonitor và PodMonitor đều scrape cùng endpoint ứng dụng, hai jobs cùng tồn tại. `sum(rate(requests_total[5m]))` có thể bị gì?

**Đáp án:** Có thể đếm đôi về ngữ nghĩa nếu hai bản series cùng dữ liệu được aggregate. Phải xác định ownership/loại trùng, không tự chia 2 kết quả vì khi một source biến mất phép chia sai.

### Bài T — Nhãn metadata có tự vào series?

ServiceMonitor có `metadata.labels.team=commerce`. Có chắc mọi `http_requests_total` samples mang `team=commerce`?

**Đáp án:** Không. Nhãn Monitor phục vụ lựa chọn Monitor; metrics target labels phụ thuộc target relabeling/`targetLabels`/`podTargetLabels`/exporter. Phải query raw series và config thực.

### Bài U — EndpointSlice role migration

Sau đổi sang `serviceDiscoveryRole: EndpointSlice`, targets biến mất, trong khi Service và Monitor vẫn đúng. Nên kiểm tra gì?

**Đáp án:** Prometheus SA có `get/list/watch endpointslices.discovery.k8s.io` không, Operator/Prometheus versions có hỗ trợ role, EndpointSlices tồn tại, và generated config đang dùng role tương ứng chưa.

### Bài V — Mở hết namespaces có vô hại?

Team đổi `serviceMonitorNamespaceSelector: {}` và `serviceMonitorSelector: {}` để “cho tiện”, sau đó samples/s và series created/s tăng mạnh. Vì sao?

**Đáp án:** Mở phạm vi tới nhiều Monitors/targets, có thể scrape trùng và high-cardinality exporters; đây là thay đổi **chi phí và bảo mật**, không đơn thuần sửa label. Cần thu hẹp scope và kiểm toán targets.

### Bài W — Ba mức kiểm tra

ServiceMonitor object đã có trong Kubernetes. Chưa có generated job, chưa có target và chưa có sample. Tầng đầu tiên cần điều tra là gì?

**Đáp án:** Monitor **có được Prometheus CR chọn và Operator reconcile** không: Monitor metadata labels, Monitor namespace selector của Prometheus CR, chart rendering, validation/events. Chưa cần debug exporter network.

### Bài X — Hai monitors khác nhau trong cùng namespace

Prometheus có `serviceMonitorSelector.matchLabels.team=platform` và `podMonitorSelector.matchLabels.team=platform`. Một PodMonitor metadata.labels.team=commerce; ServiceMonitor metadata.labels.team=platform. Điều gì được chọn?

**Đáp án:** Chỉ ServiceMonitor match trong phạm vi namespaces được phép. Hai selectors là **độc lập cho hai loại CRDs**, không vì ServiceMonitor match mà PodMonitor tự được chọn.


## 18. Checklist production: ServiceMonitor, PodMonitor và label selectors

### 18.1. Cấu trúc Operator và CRDs

- [ ] Prometheus Operator/CRDs tương thích với phiên bản Prometheus và Kubernetes đang chạy.
- [ ] Biết **Prometheus CR nào** quản lý scrape jobs của hệ thống cần kiểm tra.
- [ ] Phân biệt Operator controller với Prometheus Server thực scrape targets.
- [ ] Có owner cho từng ServiceMonitor/PodMonitor và namespace chứa CR.
- [ ] Có chuẩn đặt tên nhãn chọn Monitor, target và nhãn metric riêng biệt.
- [ ] Thực hiện change review cho các thay đổi scope selector.
- [ ] Có dashboard hoặc external monitor cho Operator reconcile/failed resources.
- [ ] Không giả định annotation `prometheus.io/scrape` tự kích hoạt scrape trong mọi setup.

### 18.2. Prometheus chọn Monitor

- [ ] `serviceMonitorSelector` match `ServiceMonitor.metadata.labels`, không phải Service labels.
- [ ] `podMonitorSelector` match `PodMonitor.metadata.labels`, không phải Pod labels.
- [ ] `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector` cho phép namespace **chứa Monitor**.
- [ ] Đã hiểu `null` khác `{}` cho resource selectors.
- [ ] Đã hiểu namespace selector null của Prometheus mặc định chỉ namespace của Prometheus CR; `{}` có thể chọn mọi namespaces.
- [ ] Đã kiểm tra các selector còn lại để không rơi vào unmanaged configuration case khi tất cả resource selectors null.
- [ ] Nếu dùng Helm/kube-prometheus-stack, đã kiểm tra **Prometheus CR render thực**, không chỉ values gốc.
- [ ] Không copy chart values `*SelectorNilUsesHelmValues` từ bản khác mà không đọc upgrade notes.
- [ ] Những Monitors của team không được chọn do nhãn release/ownership đã được giải thích trong runbook.
- [ ] Quyền thay đổi Monitor metadata labels/namespace labels được kiểm soát bằng RBAC/admission.

### 18.3. Monitor chọn Service hoặc Pod

- [ ] ServiceMonitor.`spec.selector` match **Service.metadata.labels**.
- [ ] PodMonitor.`spec.selector` match **Pod.metadata.labels**.
- [ ] Service.`spec.selector` match Pods backend độc lập với ServiceMonitor selector.
- [ ] Đã kiểm tra `matchLabels` là AND, và `matchExpressions` theo Kubernetes LabelSelector.
- [ ] `Monitor.spec.namespaceSelector` được hiểu đúng với `matchNames`, `any:true` và mặc định cùng namespace.
- [ ] Không nhầm `Monitor.spec.namespaceSelector` với `Prometheus.spec.*MonitorNamespaceSelector`.
- [ ] Có Services/Pods thật và namespace đúng với selector.
- [ ] EndpointSlice/Endpoints đúng với Service backends và readiness.
- [ ] ServiceMonitor.`endpoints[].port` là **tên Service port**, không phải số port.
- [ ] PodMonitor.`podMetricsEndpoints[].port` là **tên Pod/container port** theo ví dụ được duyệt.
- [ ] `path`, `scheme`, `interval`, `scrapeTimeout`, TLS/auth phù hợp exporter thật.
- [ ] Nếu dùng fields `targetPort`/`portNumber` hoặc EndpointSlice role, đã kiểm tra support/deprecation theo CRD version.

### 18.4. Quyền, mạng và bảo mật

- [ ] Operator SA có quyền đọc Monitor CRs và reconcile đúng namespace/controller-ID.
- [ ] Prometheus SA có `get/list/watch` Services/Pods/EndpointSlices/Namespaces theo discovery role.
- [ ] Test `kubectl auth can-i` dùng **đúng ServiceAccount**; lưu ý cần quyền impersonate nếu dùng `--as`.
- [ ] NetworkPolicy/firewall/service mesh cho phép Prometheus kết nối tới Pod IP:port cần scrape.
- [ ] Credentials/certificates được quản lý qua Secret/identity phù hợp, không xuất hiện trong logs công khai.
- [ ] Cross-namespace Monitor không lách RBAC hoặc tenant isolation.
- [ ] Không mở `serviceMonitorSelector: {}`/`namespaceSelector.any:true` nếu chưa review blast radius.
- [ ] Có hạn mức/giám sát targets, samples, label cardinality và series churn.
- [ ] Không copy nhãn nhạy cảm, user IDs hoặc dynamic IDs sang mọi series bằng `targetLabels`/`podTargetLabels`.
- [ ] Monitor.spec.relabelings không drop những nhãn duy nhất phân biệt targets quan trọng.

### 18.5. Discovery, scrape và query

- [ ] Monitor xuất hiện trong generated config/loaded config của đúng Prometheus instance.
- [ ] Operator logs/events không có tài nguyên Monitor bị reject.
- [ ] UI Service Discovery nhận đúng Services/Pods, hoặc giải thích được tại sao một target bị relabel drop.
- [ ] API `/api/v1/targets` có target active với health/lastScrape/lastError đúng mong đợi.
- [ ] `up` được hiểu là tình trạng scrape, không phải bảo đảm mọi business metrics có mặt.
- [ ] `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling` được kiểm tra khi thiếu metrics.
- [ ] Có raw PromQL query theo labels thực, không đoán sẵn tên `job`/`instance`.
- [ ] Grafana/remote backend dùng đúng datasource, thời gian và nhãn chọn.
- [ ] Không có ServiceMonitor/PodMonitor trùng scrape cùng endpoint ngoài chủ đích.
- [ ] Khi Monitor mới được thêm, đo số targets/samples/series mới để phát hiện bùng nổ ingestion.
- [ ] Khi đổi selectors, có baseline và rollback plan để không làm mất alerts/SLI.

### 18.6. Quy trình triển khai và xác minh

- [ ] Manifest được kiểm tra bằng schema/OpenAPI của CRD version tương ứng.
- [ ] Đã test ở staging hoặc namespace lab có RBAC/network giống môi trường đích.
- [ ] Có kiểm tra Service metadata labels **và** Service.spec.selector; không gộp hai khái niệm.
- [ ] Có kiểm tra Pod metadata labels/named container ports với PodMonitor.
- [ ] Có kiểm tra rendered chart và Prometheus CR sau Helm rollout.
- [ ] Có kiểm tra tất cả Monitor CRs trong namespace scope, không chỉ những resource cùng tên.
- [ ] Các thay đổi mở rộng Namespace selector được quản lý như thay đổi security/capacity.
- [ ] Nếu có lỗi, dùng runbook phân tầng và ghi PASS/FAIL/UNKNOWN ở từng bước.
- [ ] Chỉ khi thấy raw series mới/metric và sample freshness hợp lệ mới xác nhận scrape hoạt động end-to-end.
- [ ] Đã ghi team owner, root cause và contract nhãn vào tài liệu để tránh lặp lại.

**Tổng kết:** Khi một ServiceMonitor hoặc PodMonitor không sinh target, hãy lần theo **ba tầng**: (1) Prometheus CR chọn **Monitor metadata labels + namespace**, (2) Monitor chọn **Service/Pod metadata labels + target namespace + named port** rồi Kubernetes SD/EndpointSlice/RBAC hình thành endpoints, (3) Prometheus scrape HTTP và lưu samples có thể query. Sửa đúng tầng, giới hạn phạm vi selector và kiểm tra ingestion thực tế trước khi kết luận hoàn thành.

## 19. Tài liệu tham khảo

1. [Prometheus Operator — Design: ServiceMonitor, PodMonitor và resource selectors](https://prometheus-operator.dev/docs/getting-started/design/)
2. [Prometheus Operator — Getting Started: ví dụ ServiceMonitor, PodMonitor và Prometheus selectors](https://prometheus-operator.dev/docs/developer/getting-started/)
3. [Prometheus Operator — API reference: PrometheusSpec, ServiceMonitorSpec, PodMonitorSpec và namespace selectors](https://prometheus-operator.dev/docs/api-reference/api/)
4. [Prometheus Operator — Troubleshooting: Monitor selection, port name, generated config, EndpointSlice](https://prometheus-operator.dev/docs/platform/troubleshooting/)
5. [Prometheus Operator — Running Exporters: relabeling, PodMonitor/ServiceMonitor examples](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/user-guides/running-exporters.md)
6. [Prometheus Operator — RBAC configuration](https://prometheus-operator.dev/docs/platform/rbac/)
7. [Prometheus Community — kube-prometheus-stack README](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/README.md)
8. [Prometheus Community — kube-prometheus-stack UPGRADE, selector changes](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
9. [Kubernetes — Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)
10. [Kubernetes — Service: metadata labels, spec.selector, named ports](https://kubernetes.io/docs/concepts/services-networking/service/)
11. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
12. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
13. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
14. [Prometheus — Configuration: scrape, target/metric relabeling và sample limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
15. [Prometheus — HTTP API: targets, status/config và query](https://prometheus.io/docs/prometheus/latest/querying/api/)
16. [Prometheus — Data model: label identity của time series](https://prometheus.io/docs/concepts/data_model/)
17. [Prometheus — Best practices for metric and label naming](https://prometheus.io/docs/practices/naming/)
18. [Prometheus — Querying basics: vector selectors và lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
19. [Prometheus — Storage: TSDB cardinality, WAL và chi phí local ingestion](https://prometheus.io/docs/prometheus/latest/storage/)

**Ghi chú phiên bản:** Bài được biên soạn theo tài liệu Prometheus Operator/CRD, Kubernetes và kube-prometheus-stack được đối chiếu tại ngày 06/12/2026. Những đặc điểm như `serviceDiscoveryRole`, `portNumber`/`targetPort`, behavior của Helm chart selector và generated scrape job name có thể phụ thuộc Operator/chart/Prometheus version. Khi thực hiện, ưu tiên **CRD OpenAPI của cluster, Helm manifest đã render, loaded config và endpoint/labels thật**. Các lệnh và manifest trong bài là minh họa cho môi trường lab; không có thay đổi nào lên Kubernetes cluster hoặc một hệ thống production được thực thi khi viết bài này.
