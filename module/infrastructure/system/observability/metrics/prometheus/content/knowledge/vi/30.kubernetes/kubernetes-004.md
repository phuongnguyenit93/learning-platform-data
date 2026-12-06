# Namespace selector và phạm vi khám phá mục tiêu trong Kubernetes

Một Prometheus chạy trong namespace **monitoring**, nhưng cần thu thập metrics của các ứng dụng thuộc **checkout** và **payments**. Một kỹ sư đặt target relabel rule chỉ giữ namespace checkout rồi tưởng Kubernetes API sẽ không còn được gọi cho namespace khác. Người khác cấu hình **ServiceMonitor.namespaceSelector** rồi tưởng Operator sẽ tìm đối tượng ServiceMonitor ở những namespace đó. Cả hai đang nhầm các lớp lựa chọn khác nhau.

Bài thuộc chương **Kubernetes** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nằm trong hành trình vận hành Prometheus từ scrape, discovery, relabeling, PromQL, TSDB đến thiết kế metrics, recording/alerting rules, Grafana và kiểm soát cardinality. Trọng tâm: **namespace selector**, phạm vi **LIST/WATCH** của Kubernetes API, danh sách **targets được discover**, targets được **scrape**, và dữ liệu thực sự **ingest vào TSDB**.

**Mục tiêu học tập:** hiểu namespaces.names và own_namespace của Kubernetes SD; phân biệt pod/service/endpoints/endpointslice/ingress/node; dùng Kubernetes label/field selectors thay vì filter sau discovery khi phù hợp; thiết kế RBAC tối thiểu; phân biệt selectors ba cấp của Prometheus Operator; kiểm chứng bằng Targets/Service Discovery/API; kiểm soát hiệu năng, cardinality, quyền và nguồn dữ liệu đã scrape.

## 1. Namespace có vai trò ở nhiều tầng

### 1.1. Khái niệm namespaced và cluster-scoped

Pod, Service, Endpoints, EndpointSlice, Ingress đều là **namespaced resources**. Node là **cluster-scoped**, không thuộc namespace nào. Namespace đang chứa Pod Prometheus (**monitoring**) chưa chắc là namespace của các Pod cần monitor (**checkout**).

~~~text
Cluster
├─ Namespace monitoring
│  └─ prometheus-0
├─ Namespace checkout
│  ├─ Pods checkout-a, checkout-b
│  ├─ Service checkout
│  └─ EndpointSlices checkout-...
├─ Namespace payments
│  └─ Pods payments-a, payments-b
└─ Nodes worker-1, worker-2 (cluster-scoped)
~~~

Vì vậy không thể giới hạn role **node** bằng cách yêu cầu “node thuộc namespace checkout”. Muốn giới hạn node discovery thì cần chính sách Node riêng, phù hợp cluster-scoped RBAC.

### 1.2. Đường đi của một target

~~~mermaid
flowchart LR
  API["Kubernetes API LIST/WATCH"] --> SD["Kubernetes SD: target groups"]
  SD --> R["relabel_configs: keep/drop/rewrite"]
  R --> S["HTTP scrape /metrics"]
  S --> M["metric_relabel_configs"]
  M --> TSDB["Prometheus TSDB"]
~~~

- **API LIST/WATCH:** chọn Kubernetes resources bằng namespace scope, label/field selectors và quyền API.
- **Service discovery:** biến resource được thấy thành target candidates và gắn nhãn metadata.
- **Target relabeling:** giữ/bỏ target, đổi địa chỉ/port/path và đưa nhãn metadata cần thiết thành nhãn thường.
- **Scrape:** HTTP lấy metrics từ những active targets.
- **Metric relabeling:** xử lý samples sau HTTP scrape, trước khi lưu.

Target bị drop sau discovery **không tự giảm** công việc LIST/WATCH trước đó. Metric bị drop sau scrape **không làm request HTTP scrape biến mất**.

### 1.3. Bảng phân biệt phạm vi

| Cấu hình | Tầng tác động | Nó không thay thế được |
|---|---|---|
| **kubernetes_sd_configs.namespaces** | Namespace của namespaced resources được Kubernetes SD theo dõi | Target relabel và quyền mạng |
| **kubernetes_sd_configs.selectors** | Kubernetes server-side object filtering theo role | RBAC và bảo vệ metrics endpoint |
| **relabel_configs** | Candidates nào biến thành active scrape targets | API LIST/WATCH selection |
| **metric_relabel_configs** | Samples nào được lưu | Target discovery/HTTP scrape |
| **Kubernetes RBAC** | Resource nào được API cho phép GET/LIST/WATCH | Scrape config đúng hoặc availability |
| **NetworkPolicy/TLS/authorization** | Kết nối tới API/metrics endpoint | Cardinality hoặc label grouping |
| **Operator monitor selectors** | CR monitor nào được chọn, target namespace nào | Native kubernetes_sd_configs tương đương một-một |

Một pipeline giới hạn đúng cần kiểm tra **từng tầng**, không chỉ một nhãn cuối cùng trong PromQL.

### 1.4. Namespace có ít nhất ba ý nghĩa

1. **Namespace của chính Prometheus Pod**: chẳng hạn monitoring.
2. **Namespace chứa objects được discover**: chẳng hạn checkout hoặc payments.
3. **Namespace chứa ServiceMonitor/PodMonitor CR** khi dùng Operator: có thể khác namespace chứa Service/Pod được monitor.

Khi dùng **own_namespace: true** trong native Kubernetes SD, ý nghĩa gắn với namespace Prometheus Pod, **không phải** namespace của ServiceMonitor hay namespace trong dashboard.

## 2. Native Kubernetes SD: names và own_namespace

### 2.1. Omit namespaces nghĩa là all namespaces

~~~yaml
scrape_configs:
  - job_name: pods-all
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

Nếu **namespaces** không được cấu hình, Prometheus Kubernetes SD mặc định khám phá các namespaced resources ở **mọi namespace** mà API cho phép. Rule chỉ giữ annotated Pods hoạt động **sau discovery**, không làm Kubernetes API tự giới hạn danh sách Pod ban đầu. Cấu hình này chưa có port/path selection và chưa phải cấu hình production hoàn chỉnh.

### 2.2. Một namespace cố định

~~~yaml
scrape_configs:
  - job_name: checkout-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - checkout
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace
~~~

Kubernetes SD job này chỉ tìm Pod thuộc **checkout**; riêng việc có Pod trong checkout chưa có nghĩa HTTP scrape Pod đã thành công. Nhãn nội bộ **__meta_kubernetes_namespace** chỉ có trong giai đoạn relabel; để sử dụng trong queries về sau cần đưa thành nhãn thường, ví dụ **kubernetes_namespace** như trên.

### 2.3. Nhiều namespace

~~~yaml
scrape_configs:
  - job_name: business-namespaces
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: [checkout, payments, inventory]
~~~

Khi tạo namespace mới, ví dụ support, nó **không tự được thêm** vào danh sách. Nếu tổ chức muốn onboarding tự động, phải sửa và reload config từ nguồn quản lý hoặc dùng thiết kế discovery khác. Không chuyển sang all-namespaces mà bỏ qua RBAC và capacity review.

### 2.4. Namespace hiện tại của Pod Prometheus

~~~yaml
scrape_configs:
  - job_name: own-namespace-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          own_namespace: true
~~~

Nếu Prometheus chạy ở namespace monitoring với thông tin namespace của service account, cấu hình này chỉ tìm các Pod ở **monitoring**. Nó không tìm checkout dù checkout có label team=monitoring. Với từng job, nên chọn ý định **names** hoặc **own_namespace** rõ ràng và không mặc định việc kết hợp cả hai có semantics tương tự Kubernetes label selector.

### 2.5. Điều gì thực sự giảm tải API?

Giả sử cluster có 1.000 namespaces, chỉ 5 namespace cần quan sát:

- **names: [5 namespaces]** giới hạn phạm vi API LIST/WATCH cho namespaced role.
- Bỏ namespaces rồi **relabel keep namespace** vẫn có thể phải theo dõi objects khắp cluster.
- API **selectors** có thể giảm object list/watch payload nhưng việc có nhiều selector combinations cũng tạo thêm watchers, cần đo.
- RBAC **Role + RoleBinding** cho năm namespace giúp giới hạn access; không thể xem relabel là bảo mật.

Nếu cần monitoring tự động mọi namespace mới, dùng all-namespaces SD với RBAC/tenant policy rõ, không mặc định label filtering là cách ly an toàn.

## 3. Role quyết định kind resource được khám phá

| SD role | Kubernetes resources | Namespaced? | Đặc trưng |
|---|---|---|---|
| **pod** | Pods | Có | Pod/container port candidates |
| **service** | Services | Có | Service ports, không bảo đảm có backend Pods |
| **endpoints** | Endpoints | Có | Địa chỉ/ports từ Endpoints objects |
| **endpointslice** | EndpointSlices | Có | Endpoints từ discovery.k8s.io/v1 |
| **ingress** | Ingresses | Có | Ingress host/path candidates |
| **node** | Nodes | **Không** | Một target per Node mặc định, cluster scope |

**endpointslice** dùng API discovery.k8s.io/v1 trên Kubernetes hiện đại; quyền RBAC phải phù hợp resource này. Không dùng cả endpoints và endpointslice để scrape cùng workload mà không xử lý duplicates.

Với role **pod**, meta labels thường gồm:

~~~text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_phase
__meta_kubernetes_pod_label_app
__meta_kubernetes_pod_annotation_prometheus_io_scrape
__meta_kubernetes_pod_container_port_name
__meta_kubernetes_pod_node_name
~~~

Labels/annotations từ Kubernetes được chuẩn hóa ký tự đặc biệt thành dấu gạch dưới trong tên **__meta_...**. Annotation **prometheus.io/scrape** không tự có tác dụng nếu scrape job chưa có relabel rule sử dụng nó.

Role **service** có thể discover một Service dù Service chưa có healthy endpoints; do đó **discovered** và **up=1** là hai chuyện khác nhau. Với **endpointslice**, số target candidates có thể lớn hơn số Pods vì ports và metadata liên quan; phải xem target lists thực tế.

**Node không có namespace**: đừng cho rằng namespace scope của Pod job đồng thời giới hạn node role hoặc tự hạn chế quyền list Nodes.

## 4. API selectors khác target relabeling

### 4.1. Lọc Kubernetes objects bằng label/field selectors

Trong native Kubernetes SD, trường **selectors** có thể hạn chế resource được Kubernetes API LIST/WATCH ngay từ đầu:

~~~yaml
scrape_configs:
  - job_name: checkout-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [checkout]
        selectors:
          - role: pod
            label: "app=checkout,metrics=enabled"
            field: "status.phase=Running"
~~~

Ví dụ này tìm Pod thuộc namespace checkout, có labels app=checkout và metrics=enabled, đang ở phase Running. Kubernetes API label/field selectors **khác cú pháp PromQL label matchers**. Running không đồng nghĩa app sẵn sàng hay HTTP /metrics trả thành công.

### 4.2. Phải dùng selector role hợp lệ

| Native Kubernetes SD role | selectors role hợp lệ theo tài liệu |
|---|---|
| pod | pod; node khi attach_metadata.node=true |
| endpoints | endpoints, pod, service |
| service | service |
| endpointslice | endpointslice |
| ingress | ingress |
| node | node |

Tài liệu Prometheus nhấn mạnh endpoint role hỗ trợ selectors ở pod/service/endpoints; pod role hỗ trợ node selector khi bật attach_metadata.node. Không tùy tiện điền role=namespace hay role=service cho một Pod SD job mà mong lọc đúng.

### 4.3. Cùng ý định nhưng khác tầng thực thi

**Server-side Kubernetes selector:**

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
    selectors:
      - role: pod
        label: "app=checkout"
~~~

**Target relabel sau Kubernetes discovery:**

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    regex: checkout
    action: keep
~~~

Nếu nhãn nguồn phù hợp, hai cách có thể dẫn đến danh sách active targets tương tự. Nhưng server-side selector giảm Pod objects từ Kubernetes API, còn relabel có thể vẫn nhận toàn bộ Pod objects trong checkout trước khi drop.

### 4.4. Selector không phải luôn tối ưu hơn

Kubernetes SD có thể tái sử dụng LIST/WATCH trong nhiều scrape configs. Tài liệu Prometheus cảnh báo rằng mỗi selector combination mới có thể tạo thêm LIST/WATCH riêng và tăng áp lực Kubernetes API server. Với cluster rất lớn và một subset nhỏ, server-side selectors vẫn có thể tốt hơn.

~~~text
Tổng Pods cluster:              80.000
Pods trong checkout:             4.000
Pods app=checkout,metrics=true:    250
Số scrape jobs với selectors riêng: 20
~~~

Không kết luận 20 selectors luôn giảm tải; cần đo API QPS/watchers, memory/CPU Prometheus, discovered targets và network traffic. Nếu chỉ có vài namespace, **namespaces.names** có thể đã là cách thu hẹp đơn giản và hiệu quả.

### 4.5. Field selector theo khả năng Kubernetes API

~~~yaml
selectors:
  - role: pod
    field: "spec.nodeName=worker-01"
~~~

Đây là ví dụ Pod field selector. Không phải mọi field của mọi Kubernetes resource đều hỗ trợ field selection; nếu field không hợp lệ, LIST/WATCH có thể trả lỗi. Một Node có Pods của nhiều tenants, nên field spec.nodeName cũng **không phải boundary đa tenant**.

### 4.6. Chọn đúng port sau object selection

Khi Pod có nhiều container/ports, server-side selector app=checkout có thể vẫn tạo nhiều candidate targets. Dùng target relabel để chọn metrics port và giữ namespace:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
    action: keep
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

Các việc **chọn Pod**, **chọn port** và **gắn nhãn namespace vào time series** là ba thao tác độc lập.

### 4.7. Namespace labels không phải danh sách names

Native **namespaces.names** nhận tên namespace cụ thể, không trực tiếp nhận biểu thức team=checkout để tìm Namespace objects có label đó.

Để lọc dựa trên Namespace object label có thể bật attach_metadata.namespace và relabel, nhưng đó là xử lý metadata sau khi discovery; vẫn cần API quyền và có thể vẫn watch nhiều namespace objects. Một giải pháp khác là tự sinh/reload danh sách names theo policy. Với Operator còn có namespace selector semantics riêng, được trình bày ở phần sau.

## 5. Namespace metadata và nhãn lưu trong TSDB

### 5.1. __meta_kubernetes_namespace không tự xuất hiện trong PromQL

Trong Kubernetes SD, **__meta_kubernetes_namespace** là nhãn nội bộ có trong giai đoạn target relabeling. Nếu muốn thấy namespace khi query:

~~~promql
sum by (kubernetes_namespace) (
  rate(http_requests_total[5m])
)
~~~

hãy gắn nhãn cuối thông qua relabel:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
~~~

Không mặc định rằng metrics có nhãn namespace chỉ vì Prometheus được deploy vào cluster.

### 5.2. attach_metadata.namespace: true

Nếu cần labels và annotations của **Namespace object**, bật:

~~~yaml
scrape_configs:
  - job_name: namespace-labeled-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [checkout, payments]
        attach_metadata:
          namespace: true
    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace_label_observability]
        regex: enabled
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace
~~~

Khi Namespace checkout có label observability=enabled, Pods có thể vượt qua target keep. Đây là **relabel dựa trên namespace label**, không phải server-side chọn namespaces theo label. Prometheus cần quyền **list/watch Namespaces** là cluster-scoped resource để gắn thông tin này, ngoài quyền đối với Pods.

### 5.3. Meta labels được chuẩn hóa

Namespace với:

~~~yaml
metadata:
  labels:
    platform.example.com/monitor: "true"
    business_unit: checkout
~~~

có thể cung cấp meta labels theo mẫu:

~~~text
__meta_kubernetes_namespace_label_platform_example_com_monitor
__meta_kubernetes_namespace_label_business_unit
~~~

Các dấu chấm, gạch ngang và slash trong Kubernetes label keys được chuẩn hóa thành dấu gạch dưới trong tên Prometheus metadata labels. Một số phiên bản còn cung cấp labelpresent/annotation metadata; xem Service Discovery UI để đối chiếu tên label thực.

### 5.4. Pod annotation và Namespace label khác nguồn

| Thông tin | Nơi cấu hình | Meta label ví dụ |
|---|---|---|
| Pod label app | Pod.metadata.labels | __meta_kubernetes_pod_label_app |
| Pod annotation prometheus.io/scrape | Pod.metadata.annotations | __meta_kubernetes_pod_annotation_prometheus_io_scrape |
| Namespace name | metadata.namespace | __meta_kubernetes_namespace |
| Namespace label observability | Namespace.metadata.labels | __meta_kubernetes_namespace_label_observability khi attach |
| Service label app | Service.metadata.labels | __meta_kubernetes_service_label_app cho role phù hợp |

Một Pod có annotation prometheus.io/scrape=true **vẫn có thể bị drop** bởi keep rule dựa trên Namespace label nếu Namespace không được gắn observability=enabled.

### 5.5. Lọc theo namespace sau discovery không thu hẹp LIST/WATCH

~~~yaml
kubernetes_sd_configs:
  - role: pod
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: "checkout|payments"
    action: keep
~~~

Ở cấu hình này Prometheus vẫn thực hiện namespace discovery mặc định trên toàn cluster mà RBAC cho phép. Chỉ active scrape targets bị giới hạn bởi relabel.

### 5.6. Cardinality của nhãn metadata

Chỉ giữ labels cần truy vấn như cluster/namespace/service/workload/instance. Không tự labelmap mọi Pod/Namespace annotation và nhãn UID, session ID, revision hash thành TSDB labels; số series có thể bùng nổ theo rollout và tăng storage, WAL, remote_write cũng như độ trễ PromQL.

Ví dụ khi cần sử dụng app và namespace:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: kubernetes_namespace
  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
~~~

Nếu app label không có trên một Pod, cần xác định policy drop/giữ, không ngầm gộp mọi Pod thiếu app thành một nhóm sai nghiệp vụ.

## 6. RBAC, LIST/WATCH và phạm vi quyền Kubernetes API

### 6.1. Scope cấu hình không tự cấp quyền

Prometheus trong cluster thường dùng ServiceAccount token và CA của Kubernetes để lấy objects qua API. Nếu **namespaces.names: [checkout]** đúng nhưng ServiceAccount **không có list/watch Pods trong checkout**, discovery vẫn fail.

Ngược lại, ClusterRoleBinding rộng chỉ cho phép API calls; Prometheus vẫn có thể bị giới hạn bởi namespaces.names, selectors và relabeling. **Quyền được cấp** và **đối tượng cấu hình muốn quan sát** là hai phạm vi độc lập.

### 6.2. Role/RoleBinding tối thiểu cho Pod discovery

Ví dụ ServiceAccount **prometheus** ở namespace **monitoring** có thể đọc Pods của checkout:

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
  name: prom-pods
  namespace: checkout
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prom-pods
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: monitoring
roleRef:
  kind: Role
  name: prom-pods
  apiGroup: rbac.authorization.k8s.io
~~~

Khi cần checkout và payments, có thể cấp Role/RoleBinding theo từng namespace hoặc dùng ClusterRole định nghĩa loại resource rồi RoleBinding theo namespace. Không mặc định cấp **cluster-admin** chỉ để đọc danh sách Pod.

### 6.3. EndpointSlice có API group riêng

Role cho EndpointSlice discovery, ở checkout, có thể gồm:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-endpointslices
  namespace: checkout
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
~~~

Cần tạo RoleBinding cho ServiceAccount tương ứng. Tùy version và enrichment, role endpointslice có thể cần Pod/Service metadata; chỉ cấp quyền resource endpoints của core API không đủ cho EndpointSlices.

### 6.4. Quyền cluster-scoped

| Cấu hình | Quyền có thể cần |
|---|---|
| role: node | LIST/WATCH Nodes toàn cluster |
| attach_metadata.node: true | LIST/WATCH Nodes |
| attach_metadata.namespace: true | LIST/WATCH Namespaces toàn cluster |
| attach_metadata.deployment/job/cronjob | LIST/WATCH resource bổ trợ theo bản Prometheus |
| Role endpoints/EndpointSlice kèm Pod metadata | LIST/WATCH Pods/Services tương ứng |

Namespace là **cluster-scoped resource**, dù Pod trong namespace là namespaced. Khi bật attach_metadata.namespace, một Role trong checkout không tự cấp quyền list/watch Namespace objects.

### 6.5. Xác minh có kiểm soát bằng kubectl auth can-i

Các lệnh sau là ví dụ **chỉ đọc**, yêu cầu người chạy có quyền impersonate hoặc phương thức xác minh quyền ServiceAccount được phê duyệt:

~~~bash
kubectl auth can-i list pods -n checkout \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i watch pods -n payments \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list endpointslices -n checkout \
  --as=system:serviceaccount:monitoring:prometheus

kubectl auth can-i list namespaces \
  --as=system:serviceaccount:monitoring:prometheus
~~~

Một lỗi không được impersonate là lỗi quyền của **người đang chạy kubectl**, không phải bằng chứng trực tiếp ServiceAccount không được list Pods. Nếu can-i trả yes, nó mới xác nhận API authorization, chưa bảo đảm target /metrics reachable.

### 6.6. NetworkPolicy là tầng khác

~~~text
LIST/WATCH thành công?     RBAC và kết nối Kubernetes API
Có candidate targets?     Discovery role, namespace scope và selectors
Active target?            relabel_configs
Target up=1?              HTTP port/path, TLS, NetworkPolicy, exporter
Metric có trong TSDB?     metric relabeling, ingest, labels và time
~~~

Đừng cấp cluster-admin khi lỗi target TCP timeout; cũng đừng mở NetworkPolicy toàn cluster để chữa lỗi RBAC LIST/WATCH.

## 7. Operator namespace selectors không phải native namespaces.names

### 7.1. Ba tầng ServiceMonitor selection

Prometheus Operator tạo cấu hình từ các CRDs: Prometheus, ServiceMonitor, PodMonitor, Probe và ScrapeConfig. Với ServiceMonitor, đường chọn lựa:

~~~mermaid
flowchart TD
  A["Prometheus.spec.serviceMonitorNamespaceSelector<br>nơi tìm ServiceMonitor CR"]
  A --> B["Prometheus.spec.serviceMonitorSelector<br>chọn ServiceMonitor theo labels của CR"]
  B --> C["ServiceMonitor.spec.namespaceSelector<br>nơi tìm Service đích"]
  C --> D["ServiceMonitor.spec.selector<br>chọn Service theo labels"]
  D --> E["ServiceMonitor.spec.endpoints<br>port/path/scrape interval"]
  E --> F["Generated SD, relabel, scrape"]
~~~

Tầng **A** chọn namespace chứa *ServiceMonitor*, không phải namespace chứa Pods. Tầng **C** chọn namespace chứa *Service*, không phải namespace của Prometheus Pod.

### 7.2. nil và {} có nghĩa khác nhau theo field

| Field | Bỏ trống/null | {} |
|---|---|---|
| Prometheus.spec.serviceMonitorNamespaceSelector | Chỉ namespace Prometheus CR | Mọi namespace chứa ServiceMonitor CR |
| Prometheus.spec.serviceMonitorSelector | Thông thường không chọn ServiceMonitor CR | Tất cả ServiceMonitor CR trong namespace scope |
| Prometheus.spec.podMonitorNamespaceSelector | Chỉ namespace Prometheus CR | Mọi namespace chứa PodMonitor CR |
| Prometheus.spec.podMonitorSelector | Thông thường không chọn PodMonitor CR | Tất cả PodMonitor CR trong namespace scope |
| ServiceMonitor.spec.namespaceSelector | Namespace của chính ServiceMonitor CR | Thường vẫn namespace ServiceMonitor CR |
| PodMonitor.spec.namespaceSelector | Namespace của chính PodMonitor CR | Thường vẫn namespace PodMonitor CR |

**Ngoại lệ:** khi tất cả selector resource loại ServiceMonitor/PodMonitor/Probe/ScrapeConfig của Prometheus CR đều null, một số Operator versions xem configuration là **unmanaged**, hành vi đang bị deprecated. Đừng dùng việc để tất cả null như một chiến lược discovery rõ ràng.

Cùng dấu **{}** nhưng ở Prometheus CR namespace selector nghĩa **all monitor namespaces**, còn ở ServiceMonitor namespace selector nghĩa **chỉ monitor namespace** nếu any=false và matchNames trống. Không dùng semantics của một field để suy field kia.

### 7.3. Ví dụ Prometheus CR chọn ServiceMonitor CR

Giả sử Prometheus CR ở monitoring; ServiceMonitor CR ở namespace observability có namespace label **allow-monitor=enabled** và monitor CR mang label **monitoring=enabled**:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceMonitorNamespaceSelector:
    matchLabels:
      allow-monitor: enabled
  serviceMonitorSelector:
    matchLabels:
      monitoring: enabled
~~~

Đây là **đoạn lựa chọn của Prometheus CR**, không phải manifest cài đặt Prometheus hoàn chỉnh. Namespace observability phải được gắn label allow-monitor=enabled để CR trong đó được xét đến.

### 7.4. ServiceMonitor chọn Service ở checkout

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Đọc đúng:

1. **metadata.namespace: observability** là nơi đặt ServiceMonitor CR.
2. **spec.namespaceSelector.matchNames: checkout** là nơi tìm Service.
3. **spec.selector.matchLabels.app: checkout** kiểm tra **Service.metadata.labels**, không tự kiểm tra Pod labels.
4. **endpoints.port: metrics** là **tên port của Service**, không phải một chuỗi port số tùy ý.

Có ServiceMonitor được chọn không có nghĩa có target: Service có thể không mang label app=checkout hoặc Service port không tên metrics.

### 7.5. ServiceMonitor namespaceSelector.any và matchNames

~~~yaml
spec:
  namespaceSelector:
    matchNames: [checkout, payments]
~~~

chọn Services trong checkout/payments.

~~~yaml
spec:
  namespaceSelector:
    any: true
~~~

chọn Services trên mọi namespace. Nếu **any=true**, nó ưu tiên hơn matchNames. Khi **any=false và matchNames trống**, phạm vi là namespace của chính ServiceMonitor. Không lấy semantics này áp cho **serviceMonitorNamespaceSelector** của Prometheus CR.

### 7.6. PodMonitor tương tự nhưng chọn Pods

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-pods
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
~~~

Prometheus CR phải có **podMonitorSelector** và **podMonitorNamespaceSelector** phù hợp để chọn PodMonitor CR. **PodMonitor.spec.selector** chọn labels của Pod đích; khác ServiceMonitor chọn Service labels.

### 7.7. Selector của Operator không phải RBAC

Ngay cả khi CR selectors đúng, Prometheus ServiceAccount vẫn phải có quyền LIST/WATCH Pod/Service/EndpointSlice tương ứng và kết nối được endpoint. Operator cũng cần quyền CRD/namespace để sinh config. Helm charts có thể thêm release label selectors; hãy kiểm tra **CR đã render và generated scrape config**, không chỉ giá trị trong Helm values.

## 8. Hai cấu hình mẫu: native Pod discovery và Operator ServiceMonitor

### 8.1. Mẫu native: lấy Pod metrics chỉ trong checkout và payments

Một file Prometheus cấu hình tối thiểu minh họa:

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "business-app-pods"
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - checkout
            - payments
        selectors:
          - role: pod
            label: "observability=enabled"

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_phase]
        regex: Running
        action: keep

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: kubernetes_namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
~~~

**Điều kiện giả định:**

- Pod trong checkout/payments được gắn label **observability=enabled**.
- Pod khai báo **named container port metrics**.
- Port HTTP đó phục vụ metrics tại path **/metrics**.
- Pod đang Running và Prometheus có quyền Pod LIST/WATCH, quyền mạng kết nối IP:port.
- Labels namespace/app được giữ để người dùng query.

Nếu exporter không khai báo port trong Pod spec nhưng vẫn listen một cổng nội bộ, role Pod có thể cung cấp candidate khác, nhưng rule keep port name ở trên sẽ không giữ target mong muốn. Khi đó phải sửa Pod spec/Service hoặc thiết kế địa chỉ riêng, không thay bằng action keep bừa.

### 8.2. Manifest Pod minh họa

Một Pod test có container port được đặt tên:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-metrics-demo
  namespace: checkout
  labels:
    app: checkout
    observability: enabled
spec:
  containers:
    - name: demo
      image: example.invalid/checkout-metrics:replace-with-real-image
      ports:
        - name: metrics
          containerPort: 9091
~~~

Đây là manifest **minh họa**; image placeholder không thể triển khai. Để thực hành cần image exporter hợp lệ đã được phê duyệt và app thực sự expose Prometheus metrics tại port 9091. Việc khai báo containerPort **không tự mở network connectivity** hoặc tự chạy HTTP server.

### 8.3. Truy vấn xác minh native config

Sau khi Prometheus reload thành công, có thể xem:

~~~promql
up{job="business-app-pods"}
~~~

~~~promql
count by (kubernetes_namespace, app) (
  up{job="business-app-pods"}
)
~~~

~~~promql
sum by (kubernetes_namespace, app) (
  rate(http_requests_total{
    job="business-app-pods"
  }[5m])
)
~~~

**up=1** cho biết scrape HTTP thành công, không chứng minh app đang xử lý request hoặc metric **http_requests_total** có tồn tại. Nếu Counter không được exporter expose, query rate rỗng dù up=1.

### 8.4. Một cấu hình Operator tương đương về ý định không giống YAML

Ví dụ Service bên checkout:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: checkout
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9091
      targetPort: metrics
~~~

ServiceMonitor:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Operator dùng **Service selector** và **Service port name**, không đòi Pod annotation prometheus.io/scrape hoặc Pod label observability=enabled trừ khi bạn cấu hình tương ứng. Cách chọn của ServiceMonitor ở ví dụ này khác native Pod role về candidate identity và metadata. **Cùng ý định scrape checkout không có nghĩa hai đường sinh chính xác cùng target labels/addresses.**

### 8.5. Tránh chồng lặp scrape jobs

Nếu một Pod được scrape bằng native role Pod và đồng thời qua Operator ServiceMonitor endpoint, Prometheus có thể ingest hai bản time series cùng dữ liệu nguồn dưới nhãn khác nhau. Điều này tăng sample volume, remote_write cost và có thể double-count trong queries aggregate.

Nếu nhãn cuối cùng hoàn toàn giống nhau, hai job có thể gây duplicate sample timing/out-of-order hoặc series collision theo cơ chế ingestion. Đặt trách nhiệm rõ: một metrics endpoint được scrape bởi job nào, trong namespace nào, và các labels phân biệt nguồn hợp lệ nào phải tồn tại.

### 8.6. Dynamic namespace onboarding có điều kiện

Tổ chức có thể muốn ứng dụng mới ở namespace mới tự được monitor khi gắn labels:

- Với **native SD**, mặc định all namespaces và target relabel theo Namespace label là một cách, nhưng có thể cần cluster-wide LIST/WATCH và attach_metadata.namespace.
- Với **Operator**, Prometheus.spec.serviceMonitorNamespaceSelector có thể chọn namespaces chứa ServiceMonitor CR theo Namespace labels; ServiceMonitor.spec.namespaceSelector có thể chỉ định target namespaces theo names/any.
- Muốn lựa chọn tự động targets theo Namespace label dù không có monitor CR, cần additional automation/CR generation hoặc một policy selection được Operator/backend hỗ trợ; không đơn giản ghép hai selectors với nhau rồi gọi là automatic namespaces by label.

Cần kiểm tra namespace onboarding còn đi qua namespace RBAC, NetworkPolicy, default-deny metrics endpoints, Service port naming và tenant ownership.

## 9. Performance, cardinality và giảm tải Kubernetes API server

### 9.1. Một phép tính sizing trước thay đổi

Giả sử:

~~~text
Cluster có 600 namespaces
Mỗi namespace trung bình 150 Pods
Tổng Pods ≈ 90.000
Trong đó 5 namespace production cần monitor
Mỗi namespace production 150 Pods, 2 container ports
Mỗi Pod có 1 port metrics được phép scrape
Scrape interval = 30s
Metrics samples per scrape/target = 400
~~~

**Scope all namespaces** với role Pod có thể phải theo dõi khoảng **90.000 Pod objects** cho discovery, trước khi drop/relabel. **namespaces.names** với 5 namespaces giảm candidate Pods theo giả định xuống khoảng **750 Pods**.

Nếu mỗi Pod có 2 candidate ports và relabel giữ một metrics port, khoảng 750 active targets được scrape. Ước lượng sample ingestion:

~~~text
Samples/giây = 750 × 400 / 30 = 10.000 samples/s
Samples/ngày = 10.000 × 86.400 = 864.000.000 samples/day
~~~

Đây là **ước lượng đơn giản**: một target có thể expose ít/nhiều samples, có Pod churn, missed scrapes, duplicate targets và histograms có kích thước khác. Quan trọng hơn, **giảm namespace discovery chỉ giảm việc quan sát resources**, không tự giảm sample volume nếu số targets cần scrape vẫn là 750.

### 9.2. Server-side selector giảm objects, không phải mọi watcher

Nếu 5 namespace có 750 Pods nhưng chỉ 150 Pods có label observability=enabled, selector:

~~~yaml
selectors:
  - role: pod
    label: "observability=enabled"
~~~

có thể giảm objects được chuyển từ API xuống. Tuy nhiên nhiều scrape jobs với selectors khác nhau có thể tạo nhiều LIST/WATCH watchers không dùng chung cache; cần đo tổng số API requests/connections, không chỉ đếm Pods trong từng response.

### 9.3. Tăng namespace scope có thể thay đổi chi phí ngay cả trước scrape

Namespace mới có nhiều Pods/EndpointSlices có thể làm tăng:

- Số discovered target groups và relabel evaluations.
- Kubernetes API LIST/WATCH payload, object cache, event processing.
- Prometheus memory và CPU cho SD.
- Số active targets nếu relabel/selector cũng match.
- Scrape network throughput, TSDB/WAL samples nếu targets thực sự được scrape.
- Duplicate targets nếu Pod role và EndpointSlice role cùng bao phủ endpoint.

Đừng đợi TSDB disk đầy mới xem namespace selection; có thể thấy SD load tăng trước khi sample ingestion thay đổi.

### 9.4. Các giới hạn có tác dụng ở tầng nào?

| Biện pháp | Chủ yếu bảo vệ |
|---|---|
| namespaces.names | LIST/WATCH resources ở namespaces cụ thể |
| API selectors | Số Kubernetes objects trả theo selection |
| RBAC | API access boundary |
| target relabel keep/drop | Active targets và scrape workload |
| **target_limit** | Số targets chấp nhận ở một scrape config |
| **sample_limit** | Số samples được chấp nhận mỗi scrape |
| **body_size_limit** | Kích thước response scrape |
| metric relabel keep/drop | Samples được ingest sau scrape |
| retention, TSDB cardinality budget | Dung lượng và chi phí lưu trữ |

Khi **sample_limit** hoặc **target_limit** vượt ngưỡng, việc scrape/target acceptance có thể bị đánh dấu failed theo định nghĩa phiên bản, không được giả định chỉ nhận N samples đầu tiên rồi tiếp tục như bình thường. Những limits không thay thế sửa scope sai.

### 9.5. Phân biệt số candidates, active và dropped

~~~text
Discovered Kubernetes objects
  -> candidate target labels
  -> target relabel
      -> active targets
      -> dropped targets
  -> scrape successes / scrape failures
  -> accepted samples
~~~

Bảng thực đo nên có:

~~~text
API watch objects per namespace/role
Discovered target count
Active target count
Dropped target count
Target up/down count
Scrape samples scraped
Samples post metric relabeling
Head series / TSDB and WAL growth
Kubernetes API QPS/watchers
~~~

Một configuration có **10.000 dropped targets** và 50 active targets không có nghĩa nó chỉ đọc 50 objects từ Kubernetes API.

### 9.6. Cảnh báo cardinality từ nhãn namespace/pod

~~~promql
count by (kubernetes_namespace) (
  up{job="business-app-pods"}
)
~~~

và:

~~~promql
topk(
  10,
  count by (kubernetes_namespace) (
    http_requests_total
  )
)
~~~

có thể giúp xem số series hiện tại theo namespace, **không** thay thế TSDB historical series/cardinality analysis. Series từ Pods đã bị xóa trong nhiều lần rollout có thể vẫn nằm trong retention, làm số distinct historical series cao hơn số active hiện tại.

Tránh giữ Pod UID, container ID, raw path/request ID làm nhãn metric không có ngân sách, vì time-series identity thay theo mỗi giá trị label.

### 9.7. Least privilege cũng giảm blast radius

Một Prometheus có quyền cluster-wide LIST/WATCH và scrape endpoint mọi tenant có thể thấy nhiều metadata/labels hơn mức cần thiết. Khi cần isolation, lựa chọn scope + RBAC + NetworkPolicy và quyền endpoint phải thống nhất; relabel ở cuối pipeline không phải cơ chế che giấu dữ liệu đã được truy cập ở tầng trước.

## 10. Runbook: target namespace không xuất hiện hoặc bị scrape thừa

### 10.1. Xác định lỗi nằm ở tầng nào

| Triệu chứng | Khả năng | Kiểm tra |
|---|---|---|
| Không thấy namespace checkout trong candidates | namespaces.names thiếu, own_namespace, RBAC | Native config, API logs |
| Namespace có nhưng một Pod không thấy | API selector Pod labels/phase/field sai | Pod labels và selectors |
| Target ở Dropped | relabel keep/drop/port/annotation | Service Discovery UI |
| Active target nhưng up=0 | Port/path, TLS, NetworkPolicy, app | Targets last scrape error |
| up=1 nhưng metric thiếu | Exporter không expose, metric relabel drop | Raw /metrics, metric relabel |
| PodMonitor CR tồn tại nhưng generated job không có | Prometheus podMonitor selectors sai | Prometheus CR and PodMonitor labels |
| ServiceMonitor được chọn nhưng target rỗng | namespaceSelector/Service labels/port name | Service, endpoints, CR |
| Một service bị scrape hai lần | Pod + EndpointSlice/ServiceMonitor overlap | Targets/labels |
| API báo Forbidden list/watch | RBAC thiếu | ServiceAccount, audit/auth can-i |
| API watch/network timeout | API endpoint, proxy, permissions, load | Kubernetes API connectivity |
| Namespace label filter không có metadata | attach_metadata.namespace false hoặc thiếu Namespaces RBAC | SD meta labels |
| Thêm namespace mới nhưng không có target | names list cố định hoặc CR selectors | Onboarding process |
| Node role không theo namespace | Node cluster-scoped | Role node & RBAC |
| Namespace đổi label, dữ liệu biến mất | API/target selection thay, series stale | namespace labels, rule/scrape |
| Hết sample limit sau mở scope | Target explosion/cardinality | Scrape limit, series count |

### 10.2. Bước 1 — cố định scope kỳ vọng

Ghi rõ:

~~~text
Prometheus name/namespace:
Native Prometheus hay Operator:
Expected target namespace(s):
Kubernetes SD role:
Expected target Service/Pod labels:
Metric endpoint/port/path:
Expected target count:
RBAC ServiceAccount:
Known deny/allow policies:
~~~

Chỉ sau khi xác định **kỳ vọng hợp lệ**, mới quyết định một target thiếu là lỗi hay cố ý không thuộc scope.

### 10.3. Bước 2 — kiểm tra config đang chạy

Với **native Prometheus**, xem configuration loaded, scrape job, kubernetes_sd_configs.namespaces, selectors và relabel configs. Chỉ sửa file không đảm bảo server đã reload; có thể kiểm tra **prometheus_config_last_reload_successful** và xem reload timestamp.

Nếu có quyền trên máy nơi config tồn tại:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Lệnh kiểm tra cú pháp/những quy tắc phù hợp nhưng không kiểm tra ServiceAccount có quyền API hay target endpoint reachable. Cần reload theo cơ chế deployment hoặc lifecycle endpoint đã bật và được ủy quyền.

### 10.4. Bước 3 — kiểm tra CRD khi dùng Operator

~~~bash
kubectl -n monitoring get prometheus platform -o yaml
kubectl -n observability get servicemonitor checkout -o yaml
kubectl -n checkout get svc checkout-metrics -o yaml
kubectl -n checkout get endpointslices
~~~

Cần có CRD Prometheus Operator, names và quyền read tương ứng. Đừng giả định có đối tượng ServiceMonitor ở checkout khi nó thực tế nằm ở observability.

Theo thứ tự: **Prometheus CR namespace selector → CR label selector → ServiceMonitor target namespace selector → Service labels → named ports → RBAC**.

### 10.5. Bước 4 — kiểm tra Pod/Service hiện trạng

~~~bash
kubectl -n checkout get pods \
  -l app=checkout \
  --show-labels

kubectl -n checkout get services \
  -l app=checkout \
  --show-labels

kubectl -n checkout get endpointslices \
  -l kubernetes.io/service-name=checkout-metrics

kubectl get namespace checkout --show-labels
~~~

Nếu Kubernetes selector yêu cầu metrics=enabled mà Pod không có, Pod sẽ không được đưa vào resource selection. Nếu Namespace label keep yêu cầu observability=enabled nhưng namespace không được gắn nhãn, targets có thể bị drop khi relabel.

### 10.6. Bước 5 — kiểm tra API authorization và reachability riêng

Đối chiếu Role/RoleBinding cho ServiceAccount; kiểm tra can-i hoặc API audit nếu có quyền. Nếu đã discover target nhưng HTTP scrape timeout, xem NetworkPolicy/Service port/Pod readiness/TLS, không tăng quyền API một cách vô lý.

Nếu all-namespace discovery được cấu hình mà ServiceAccount chỉ có namespace RoleBindings, các LIST/WATCH requests vượt quyền có thể thất bại; sửa config scope hoặc quyền theo yêu cầu đã được phê duyệt.

### 10.7. Bước 6 — xem Service Discovery và Targets UI

- **Service Discovery:** kiểm tra candidates, discovered labels, dropped targets và relabel reasons khi có.
- **Targets:** kiểm tra active targets, endpoint, last scrape, scrape duration, last error.
- **API /api/v1/targets?state=any:** có thể xem active/dropped target sets theo HTTP API và version.

Không kết luận “không có target” chỉ vì PromQL trả vector rỗng: target có thể chưa scrape thành công hoặc chưa expose metric cần tìm.

### 10.8. Bước 7 — đối chiếu labels và chống scrape trùng

~~~promql
count by (job, kubernetes_namespace, instance) (
  up
)
~~~

Nếu cùng một exporter endpoint có nhiều scrape jobs, query có thể thấy nhiều instance series. Phân loại chúng có phải hai targets cố ý đo những ports/metrics khác nhau hay duplication không mong muốn.

Khi xem relabel, nhớ **internal meta labels biến mất** sau target processing nếu chưa promoted thành nhãn thường.

### 10.9. Bước 8 — xác minh sample ingestion

~~~promql
scrape_samples_scraped{job="business-app-pods"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="business-app-pods"}
~~~

Nếu scrape thành công nhưng post metric relabeling ít bất thường, xem metric_relabel_configs. Nếu metrics endpoint từ app không xuất một metric, Prometheus không thể tự tạo mẫu đó chỉ vì namespace đã được discover.

### 10.10. Bước 9 — thay đổi nhỏ, kiểm tra trước/sau

Thử trên môi trường có quyền, theo thứ tự:

1. Sửa namespace scope đúng yêu cầu, không tự mở all-namespaces.
2. Sửa Pod/Service labels hoặc API selectors.
3. Cập nhật RBAC tối thiểu có phê duyệt.
4. Sửa port/path/NetworkPolicy nếu target up=0.
5. Điều chỉnh relabel selection khi candidates bị drop.
6. Sửa Operator monitor selectors khi CR không được chọn.
7. Đo performance/cardinality trước khi tăng số namespace.

Ghi cả **expected targets và actual targets**, thời điểm sửa, trạng thái reload, rollback và thời điểm dữ liệu bắt đầu xuất hiện. Sau khi một target mới được scrape, Prometheus **không tự backfill lịch sử trước đó**.

## 11. Lab có kiểm soát: đổi phạm vi namespace và dự đoán targets

### 11.1. Phạm vi và ràng buộc an toàn

Lab có **hai chế độ**:

- **Mô phỏng trên giấy** với Kubernetes resources và rules giả định, không cần thực thi.
- **Lab cluster được cấp quyền**, chỉ dùng namespace và ServiceAccount test, không sửa RBAC, NetworkPolicy hay labels production.

Trong quy trình viết bài STEP_4 này, các lệnh Kubernetes/Prometheus bên dưới chỉ là **ví dụ đào tạo**; không thao tác cluster thực tế.

### 11.2. Inventory giả định

~~~text
Prometheus:
  Name: prom-a
  Pod namespace: monitoring
  ServiceAccount: monitoring/prometheus

Pods:
  checkout/checkout-a
    app=checkout, observability=enabled
    phase=Running
    named ports: http:8080, metrics:9091
  checkout/checkout-b
    app=checkout, observability=enabled
    phase=Pending
    named ports: metrics:9091
  payments/payments-a
    app=payments, observability=enabled
    phase=Running
    named ports: metrics:9091
  sandbox/debug-a
    app=debug, observability=enabled
    phase=Running
    named ports: metrics:9091

Namespace labels:
  checkout: observability=enabled
  payments: observability=enabled
  sandbox: observability=disabled
  monitoring: observability=enabled
~~~

Giả sử các Pod có metrics HTTP endpoint hoạt động, trừ Pod checkout-b chưa Running. Mỗi Pod port được khám phá theo Kubernetes Pod role, còn khả năng scrape thành công sẽ được kiểm tra riêng.

### 11.3. Bài A — bỏ namespaces trong pod SD

~~~yaml
kubernetes_sd_configs:
  - role: pod
~~~

**Hỏi:** resource scope là gì?

**Đáp án:** Prometheus có ý định discover Pods ở **tất cả namespaces** nếu có Kubernetes API permissions tương ứng, không chỉ monitoring hay checkout. Những Pod candidates nào thành active targets còn phụ thuộc relabel configuration.

### 11.4. Bài B — names checkout/payments

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout, payments]
~~~

**Hỏi:** Pod sandbox/debug-a có được Kubernetes SD ở job này discover không?

**Đáp án:** Không. Nó ở ngoài danh sách names, không xuất hiện ở candidate set của job, dù có nhãn observability=enabled. Scope discovery khác một relabel drop cuối cùng.

### 11.5. Bài C — own_namespace true

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      own_namespace: true
~~~

**Hỏi:** Prometheus Pod chạy trong monitoring thì Pod checkout-a có được chọn không?

**Đáp án:** Không. own_namespace gắn với namespace **monitoring** của Pod Prometheus, không dùng label của Pod checkout hoặc namespace chứa ServiceMonitor CR.

### 11.6. Bài D — API Pod selector

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout, payments]
    selectors:
      - role: pod
        label: "observability=enabled"
        field: "status.phase=Running"
~~~

**Hỏi:** Pods nào thỏa resource selection theo inventory?

**Đáp án:** checkout-a và payments-a. checkout-b Pending bị API field selector lọc, sandbox nằm ngoài names. Sau đó target port selection còn có thể tạo các candidate ports khác nhau, không phải cứ hai Pod nghĩa là đúng hai active targets.

### 11.7. Bài E — chọn named metrics port

Nếu kết hợp config bài D với:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    regex: metrics
    action: keep
~~~

**Đáp án:** các candidate metrics ports của checkout-a/payments-a được giữ; http:8080 của checkout-a bị drop. Nếu exporter không chạy trên metrics port thực tế, HTTP scrape vẫn có thể fail dù target active.

### 11.8. Bài F — khác biệt giữa namespaces.names và relabel namespace

Cấu hình 1:

~~~yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [checkout]
~~~

Cấu hình 2:

~~~yaml
kubernetes_sd_configs:
  - role: pod
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: checkout
    action: keep
~~~

**Hỏi:** nếu có 100.000 Pods ngoài checkout, chúng tương đương về API workload không?

**Đáp án:** Không. Cấu hình 1 chỉ theo dõi Pods ở checkout; cấu hình 2 có thể LIST/WATCH tất cả Pods trong cluster rồi loại những Pod ngoài checkout ở tầng relabel.

### 11.9. Bài G — bật namespace label metadata

Bổ sung:

~~~yaml
attach_metadata:
  namespace: true
~~~

và:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace_label_observability]
    regex: enabled
    action: keep
~~~

**Hỏi:** permission bổ sung là gì?

**Đáp án:** quyền list/watch **Namespaces** (cluster-scoped) để lấy namespace labels. Một Role chỉ có pods ở checkout không đủ cho attach_metadata.namespace. Nếu Namespace label không được gắn đúng, các targets có thể bị drop dù Pod label tốt.

### 11.10. Bài H — so Operator selectors

Giả sử:

~~~text
Prometheus CR: monitoring/prom-a
ServiceMonitor CR: observability/checkout
Service đích: checkout/checkout-metrics
~~~

Prometheus CR:

~~~yaml
serviceMonitorNamespaceSelector: {}
serviceMonitorSelector:
  matchLabels:
    monitoring: enabled
~~~

ServiceMonitor CR:

~~~yaml
metadata:
  namespace: observability
  labels:
    monitoring: enabled
spec:
  namespaceSelector:
    matchNames: [checkout]
  selector:
    matchLabels:
      app: checkout
~~~

**Đáp án:** Prometheus CR được phép chọn ServiceMonitor ở observability bởi serviceMonitorNamespaceSelector={} và đúng label; ServiceMonitor tìm Services ở checkout theo app=checkout. **Namespace chứa monitor CR và namespace chứa Service đích khác nhau**, và đây là cấu hình hợp lệ khi quyền API/network hỗ trợ.

### 11.11. Bài I — thay Prometheus CR namespaceSelector thành null

Nếu **serviceMonitorNamespaceSelector** bị bỏ/đặt null, theo CRD thông thường Prometheus chỉ xét ServiceMonitor CR cùng namespace Prometheus CR: monitoring. ServiceMonitor checkout đang ở observability sẽ không được chọn trừ khi được di chuyển hoặc thay selector.

**Không sửa ServiceMonitor.spec.namespaceSelector** khi lỗi thực nằm ở việc Prometheus không chọn ServiceMonitor CR.

### 11.12. Bài J — ServiceMonitor.spec.namespaceSelector rỗng

Nếu monitor CR nằm ở observability và spec.namespaceSelector={} thì nó tìm Services trong **observability**, không phải mọi namespace. Muốn tìm checkout, dùng **matchNames: [checkout]**, hoặc any:true khi thực sự được phép tìm toàn cluster.

### 11.13. Bài K — RBAC RoleBinding đặt sai namespace

Giả sử ServiceAccount monitoring/prometheus cần đọc Pods checkout nhưng RoleBinding chỉ đặt ở monitoring và trỏ Role của monitoring. Có thể suy nó đọc được checkout không?

**Đáp án:** Không. RoleBinding namespaced cấp quyền trong namespace nơi RoleBinding tồn tại. Cần quyền checkout tương ứng (RoleBinding ở checkout hoặc ClusterRoleBinding phù hợp policy).

### 11.14. Bài L — Node role và names

~~~yaml
kubernetes_sd_configs:
  - role: node
    namespaces:
      names: [checkout]
~~~

**Hỏi:** có thể coi đây là chính sách chọn “nodes của checkout” không?

**Đáp án:** Không. Node cluster-scoped. Nếu cần phân biệt nodes phục vụ workload, xem node labels/taints/node selector và thiết kế giám sát cluster-scope; không dùng Namespace name để gán Node ownership.

### 11.15. Bài M — cost khi scope đổi

Giả sử 600 namespaces × 150 Pods = 90.000 Pods. Chỉ 5 namespaces cần quan sát, mỗi namespace 150 Pods.

**Đáp án:** 750 Pod objects ở scope năm namespace so với tối đa 90.000 Pod objects khi all namespaces (mô hình đơn giản), tỷ lệ **120 lần** về số objects trong phạm vi. Không suy ngay CPU/query/storage giảm đúng 120 lần vì relabel vẫn có thể chọn cùng active targets và API watch behavior có overhead riêng.

### 11.16. Bài N — cost khi có 750 targets

Mỗi target trả 400 samples, scrape mỗi 30s:

~~~text
750 × 400 / 30 = 10.000 samples/s
10.000 × 86.400 = 864.000.000 samples/ngày
~~~

Đây là sample count lý tưởng, không phải storage bytes. Với float/histogram, retention và churn cần tính thêm TSDB/WAL/remote_write.

### 11.17. Bài O — Operator có monitor nhưng không target

Prometheus chọn đúng ServiceMonitor CR checkout, nhưng Service có **port name web** chứ không phải **metrics** như spec.endpoints.port. Đáp án: monitor có thể không sinh scrape target mong muốn; cần sửa named Service port hoặc endpoint config theo API được hỗ trợ. Không cần cấp quyền cluster-admin.

### 11.18. Bài P — target up=0 dù RBAC yes

Một target xuất hiện ở Targets UI, được giữ sau relabel nhưng scrape timeout do NetworkPolicy chặn egress. Đáp án: vấn đề reachability/TLS/network, không phải thiếu LIST/WATCH. Kiểm tra policy/port/path và dựa vào last scrape error.

### 11.19. Mẫu biên bản lab

~~~text
Prometheus deployment mode: native / Operator
Prometheus Pod namespace and SA:
Expected target namespaces:
Kubernetes SD role:
API namespace scope and selectors:
Expected Kubernetes objects:
Discovered target count:
Dropped target count:
Active target count:
RBAC API access:
Network/metrics endpoint reachable:
PromQL labels/metrics checked:
Unexpected duplicates or gaps:
Sample/cardinality impact:
Change decision and rollback:
~~~

Hoàn thành lab khi có thể giải thích **vì sao một Pod không có trong API discovery**, **vì sao candidate bị relabel drop** và **vì sao target active nhưng chưa có metric**, mà không trộn ba tình huống thành một lỗi.

## 12. Câu hỏi kiểm tra có đáp án

### 12.1. Câu 1 — mặc định khi bỏ namespaces

**Đề:** kubernetes_sd_configs.role=pod mà không có trường namespaces. Nó chỉ tìm namespace Prometheus đang chạy không?

**Đáp án:** Không. Mặc định là **tất cả namespaces** cho resource namespaced, phụ thuộc API access. Chỉ chọn namespace Prometheus đang chạy khi cấu hình own_namespace true hợp lệ.

### 12.2. Câu 2 — own_namespace

**Đề:** Prometheus Pod ở monitoring, own_namespace=true; Pod checkout ở checkout có được discover không?

**Đáp án:** Không. Own namespace ở đây là monitoring, không phụ thuộc tên ServiceMonitor hoặc owner của Pod.

### 12.3. Câu 3 — namespace names list

**Đề:** names=[checkout,payments], sau đó thêm namespace inventory. Có tự discover inventory không?

**Đáp án:** Không. Names là danh sách cố định. Cần cập nhật/reload config, hoặc dùng thiết kế dynamic onboarding có policy rõ.

### 12.4. Câu 4 — role node

**Đề:** Có thể dùng namespace checkout để giới hạn role node chỉ các Nodes phục vụ checkout không?

**Đáp án:** Không. Node là cluster-scoped. Dùng Node labels, node-level filtering và RBAC cluster-scoped theo yêu cầu.

### 12.5. Câu 5 — role service không thấy backend Pods

**Đề:** Một Service không có healthy endpoints nhưng Service SD vẫn có candidate. Có mâu thuẫn không?

**Đáp án:** Không. Role service discover Service ports, không tự chứng minh endpoints ready. HTTP scrape/up có thể thất bại.

### 12.6. Câu 6 — EndpointSlice RBAC

**Đề:** Prometheus dùng role endpointslice nhưng ServiceAccount chỉ có get/list/watch resource endpoints của core API. Đủ không?

**Đáp án:** Không. EndpointSlice thuộc API group **discovery.k8s.io**, cần quyền riêng trên resource **endpointslices**; metadata enrichment có thể cần Pods/Services.

### 12.7. Câu 7 — relabel theo namespace

**Đề:** SD bỏ namespaces, relabel keep namespace=checkout. Nó có ngăn Kubernetes API watch Pods ngoài checkout không?

**Đáp án:** Không. Relabel diễn ra sau discovery. Muốn giảm API scope dùng namespaces.names hoặc API selectors thích hợp.

### 12.8. Câu 8 — API selector khác PromQL

**Đề:** Có thể đặt Kubernetes SD selectors.label thành biểu thức PromQL label matcher theo định dạng {app=~"checkout.*"} không?

**Đáp án:** Không. Kubernetes API selectors dùng cú pháp label selectors Kubernetes, ví dụ **app=checkout** hoặc **app in (checkout,payments)**, không phải PromQL instant vector selector.

### 12.9. Câu 9 — selector và API watchers

**Đề:** Mỗi trong 100 scrape jobs có server-side selector riêng. Có chắc Kubernetes API workload luôn giảm so với không có selectors?

**Đáp án:** Không. Prometheus có thể không reuse LIST/WATCH giữa những selector combinations khác nhau. Cần đo watch connections/QPS; server-side filtering rất có ích khi subset cực nhỏ nhưng không miễn phí.

### 12.10. Câu 10 — attach_metadata.namespace

**Đề:** namespaces.names=[checkout] với attach_metadata.namespace=true. Có phải một Role trong checkout cấp được list/watch Namespaces không?

**Đáp án:** Không. Namespace objects là cluster-scoped; cần quyền cluster-scoped để lấy namespace metadata nếu tính năng này được bật.

### 12.11. Câu 11 — meta label namespace trong TSDB

**Đề:** Prometheus discover Pod ở checkout nhưng metric không có nhãn kubernetes_namespace. Có đúng là namespace bị mất ở API discovery không?

**Đáp án:** Chưa chắc. **__meta_kubernetes_namespace** là nhãn nội bộ, cần target relabel copy sang một nhãn thường như kubernetes_namespace mới thấy trong time series nếu exporter không tự expose.

### 12.12. Câu 12 — metadata namespace label

**Đề:** Muốn dùng __meta_kubernetes_namespace_label_observability, có thể chỉ khai báo role pod không?

**Đáp án:** Thường cần **attach_metadata.namespace: true** để lấy labels của Namespace object, cùng quyền list/watch Namespaces. Nếu thiếu metadata, relabel keep theo label đó có thể drop toàn bộ.

### 12.13. Câu 13 — Pod annotations

**Đề:** Pod có prometheus.io/scrape=true. Prometheus native mặc định tự scrape Pod đó mà không cần scrape job hay relabel rule?

**Đáp án:** Không. Annotation chỉ là metadata; phải có Kubernetes SD job và logic selection tương ứng hoặc một cơ chế Operator/agent khác.

### 12.14. Câu 14 — target port name

**Đề:** Pod có port web và metrics, giữ mọi Pod app=checkout. Có chắc chỉ một target/Pod được scrape?

**Đáp án:** Không. Pod discovery có thể tạo nhiều port candidates. Cần relabel theo port name và kiểm tra actual Service Discovery/Targets.

### 12.15. Câu 15 — relabel vs metric relabel

**Đề:** Muốn không thực hiện HTTP scrape với Pod sandbox, nên dùng relabel_configs hay metric_relabel_configs?

**Đáp án:** **relabel_configs** để drop target trước HTTP scrape. metric_relabel_configs chỉ drop samples sau khi request đã diễn ra; tốt hơn nữa là giới hạn namespace/API scope nếu sandbox hoàn toàn ngoài phạm vi.

### 12.16. Câu 16 — thiếu RBAC

**Đề:** Namespace checkout có Pods phù hợp nhưng Prometheus không được list/watch pods ở checkout. Tăng scrape_timeout có sửa được không?

**Đáp án:** Không. Phải sửa RBAC hoặc scope theo policy. Scrape timeout liên quan HTTP scrape, không cấp quyền Kubernetes API.

### 12.17. Câu 17 — NetworkPolicy

**Đề:** Target active, API discovery khỏe, nhưng up=0 vì connection timeout. Lý do có nhất thiết là namespace selector sai?

**Đáp án:** Không. Có thể NetworkPolicy, port/path, TLS, app/exporter hoặc proxy. Xem last scrape error trước khi thay RBAC/selector.

### 12.18. Câu 18 — Operator namespace selectors

**Đề:** Prometheus CR ở monitoring, ServiceMonitor CR ở observability, target Service ở checkout. Field nào chọn namespace observability?

**Đáp án:** **Prometheus.spec.serviceMonitorNamespaceSelector**. ServiceMonitor.spec.namespaceSelector được dùng để tìm **Service đích**, không phải ServiceMonitor CR.

### 12.19. Câu 19 — null và {} ở Prometheus CR

**Đề:** Prometheus.spec.serviceMonitorNamespaceSelector bị bỏ; nó có chọn ServiceMonitor ở mọi namespace không?

**Đáp án:** Không. Null mặc định chỉ namespace của Prometheus CR; **{}** mới chọn mọi namespace chứa ServiceMonitor CR theo API type của field này.

### 12.20. Câu 20 — null và {} ở ServiceMonitor

**Đề:** ServiceMonitor nằm trong observability, spec.namespaceSelector={} thì tìm mọi Service trong cluster không?

**Đáp án:** Không. Khi any=false và matchNames trống, nó tìm trong **namespace của chính ServiceMonitor**; muốn toàn cluster dùng any:true theo CRD.

### 12.21. Câu 21 — label monitor và label Service

**Đề:** Prometheus.spec.serviceMonitorSelector.matchLabels monitoring=enabled, còn ServiceMonitor.spec.selector.matchLabels app=checkout. Chúng cùng kiểm tra label của đối tượng nào?

**Đáp án:** Không. Selector đầu kiểm tra **metadata labels của ServiceMonitor CR**. Selector sau kiểm tra **labels của Service đích**. Cần cả hai đối tượng mang nhãn phù hợp.

### 12.22. Câu 22 — port trong ServiceMonitor

**Đề:** ServiceMonitor endpoints.port=metrics, Service có port 9091 đặt tên web. Có chắc target scrape đúng không?

**Đáp án:** Không. Endpoints.port thường tham chiếu **tên Service port**, phải là metrics hoặc sửa config theo API đúng.

### 12.23. Câu 23 — PodMonitor và ServiceMonitor

**Đề:** PodMonitor.spec.selector.matchLabels app=checkout có tìm Service có label app=checkout không?

**Đáp án:** Không. PodMonitor chọn **Pods**. ServiceMonitor chọn **Services**. Prometheus CR có selector riêng để chọn từng loại Monitor CR.

### 12.24. Câu 24 — ServiceMonitor CR được chọn nhưng target rỗng

**Đề:** ServiceMonitor đã có trong generated config, target rỗng. Nên sửa serviceMonitorNamespaceSelector đầu tiên không?

**Đáp án:** Không nhất thiết. Khi CR đã được chọn, kiểm tra **ServiceMonitor.spec.namespaceSelector**, **spec.selector**, Service labels/port, endpoints, RBAC và network; lỗi có thể ở tầng mục tiêu.

### 12.25. Câu 25 — toán sizing Pods

**Đề:** 600 namespaces, trung bình 150 Pods, nhưng chỉ 5 namespaces cần monitor. Số Pod objects trong hai scopes xấp xỉ?

**Đáp án:** **90.000** Pods all namespaces so với **750** Pods của 5 namespaces, tỷ số **120 lần** theo giả định. Đây là objects scope, không phải CPU giảm 120 lần hay samples count.

### 12.26. Câu 26 — sample rate

**Đề:** 750 active targets, mỗi target 400 samples/scrape, interval 30s. Bao nhiêu samples/s và samples/day?

**Đáp án:** **10.000 samples/s**, tương đương **864.000.000 samples/ngày** nếu liên tục. Dung lượng thực phụ thuộc labels, float/histograms, retention và compression.

### 12.27. Câu 27 — labels và cardinality

**Đề:** Chép mọi Pod UID và container revision labels thành time series labels có thể gây điều gì?

**Đáp án:** Time-series churn/cardinality tăng mạnh sau mỗi rollout; chi phí TSDB, WAL, remote_write và PromQL tăng. Chỉ giữ dimensions cần thiết và đặt budget.

### 12.28. Câu 28 — scope và bảo mật

**Đề:** Prometheus có ClusterRoleBinding cluster-wide nhưng target relabel drop tất cả Pods ngoài checkout. Có thể khẳng định ServiceAccount chỉ xem được checkout không?

**Đáp án:** Không. RBAC vẫn cho API access rộng; relabel chỉ tác động scrape target sau discovery, không tạo Kubernetes authorization boundary.

### 12.29. Câu 29 — target_limit

**Đề:** Có 20.000 active candidate targets, target_limit của job là 5.000. Có thể đảm bảo Prometheus chỉ ngẫu nhiên scrape 5.000 và bỏ số còn lại không?

**Đáp án:** Không. Prometheus có thể đánh dấu targets/scrape config failed khi vượt trần, theo cơ chế phiên bản; phải giảm số targets bằng selection và sizing đúng, không dựa vào limit như sampling.

### 12.30. Câu 30 — missing metric và up

**Đề:** up{job="business-app-pods"}=1 nhưng http_requests_total rỗng. Đây có phải Kubernetes discovery lỗi?

**Đáp án:** Chưa chắc. Discovery và HTTP scrape có thể thành công nhưng exporter không expose metric đó hoặc metric_relabel_configs drop nó. Kiểm tra raw /metrics và pipeline samples.

### 12.31. Câu 31 — giữ nguyên khối lượng watch khi drop targets

**Đề:** Job bỏ namespaces, discovered=50.000 Pods, relabel chỉ giữ 100. Kubernetes API chỉ cần cung cấp 100 Pod objects?

**Đáp án:** Không. Relabel hoạt động sau LIST/WATCH; discovered scope có thể vẫn 50.000. Muốn giảm API workload, chọn namespaces.names hoặc selectors ở đúng tầng.

### 12.32. Câu 32 — own_namespace và namespace label

**Đề:** Prometheus Pod chạy trong monitoring, own_namespace=true, namespace checkout có label owner=monitoring. Có tìm checkout không?

**Đáp án:** Không. own_namespace là namespace chứa Pod Prometheus, không phải namespace mang nhãn owner trùng tên.

### 12.33. Tiêu chí đạt

Người học đạt yêu cầu khi có thể giải thích **ba phạm vi namespace/monitor/source**, chọn namespace discovery scope và API selectors đúng, kiểm tra RBAC/NetworkPolicy độc lập, đọc đúng Operator selector nil/{}/any/matchNames, tính số objects/samples và xử lý target missing/duplicate theo từng tầng thay vì mở quyền toàn cluster vô điều kiện.

## 13. Checklist vận hành, mẫu kiểm chứng và tài liệu tham khảo

### 13.1. Checklist phạm vi khám phá

- [ ] Đã ghi rõ namespace Prometheus Pod, namespaces target và namespaces Monitor CR (nếu Operator)?
- [ ] Biết role đang dùng: pod, service, endpoints, endpointslice, ingress hay node?
- [ ] Không dùng namespace scope cho Node cluster-scoped như thể Node thuộc một namespace?
- [ ] Với native Kubernetes SD, có quyết định rõ all namespaces, names hay own_namespace?
- [ ] Nếu dùng names list, có quy trình cập nhật/reload khi namespace mới được tạo?
- [ ] Nếu bỏ namespaces, có xác nhận chủ ý all-namespaces cùng RBAC/capacity tương ứng?
- [ ] Nếu dùng API selectors, có kiểm tra đúng Kubernetes label/field syntax và role được hỗ trợ?
- [ ] Không hiểu API selector/target relabel/metric relabel là cùng một tầng?
- [ ] Nếu nhiều selectors khác nhau, có đo API LIST/WATCH overhead thay vì mặc định tối ưu?
- [ ] Có kiểm tra discovered candidates và active targets là hai con số khác nhau?

### 13.2. Checklist metadata, labels và cardinality

- [ ] Đã xác nhận __meta_kubernetes_namespace có trong discovered labels của role namespaced?
- [ ] Muốn query theo namespace, đã tạo nhãn time series cuối như kubernetes_namespace?
- [ ] Phân biệt Pod label/annotation với Namespace object label?
- [ ] Bật attach_metadata.namespace chỉ khi cần Namespace labels/annotations?
- [ ] Khi bật attach_metadata.namespace, đã cấp/quản lý quyền LIST/WATCH Namespaces cluster-scoped?
- [ ] Label keys có dấu chấm/slash đã được chuẩn hóa đúng thành meta label name?
- [ ] Namespace label keep/drop có tình cờ loại những Pod đáng được monitor không?
- [ ] Không dùng labelmap bừa tất cả Pod/Namespace labels có cardinality vô hạn?
- [ ] Đã có budget active/historical series, sample ingestion và remote_write?
- [ ] Tránh duplicate scrape giữa Pod/ServiceMonitor/EndpointSlice roles?

### 13.3. Checklist Prometheus Operator

- [ ] Đã xem **Prometheus.spec.serviceMonitorNamespaceSelector** quyết định nơi tìm ServiceMonitor CR?
- [ ] Đã xem **Prometheus.spec.serviceMonitorSelector** chọn monitor CR qua chính labels của monitor?
- [ ] Đã xem **ServiceMonitor.spec.namespaceSelector** quyết định namespace chứa Service đích?
- [ ] Đã xem **ServiceMonitor.spec.selector** chọn Service theo Service labels?
- [ ] Đã xem **ServiceMonitor.spec.endpoints.port** là named Service port?
- [ ] Với PodMonitor, đã dùng podMonitorNamespaceSelector/podMonitorSelector trên Prometheus CR?
- [ ] Đã hiểu khác biệt nil/{} của Prometheus selector và monitor spec namespaceSelector?
- [ ] Đã xác minh any:true ưu tiên matchNames trong ServiceMonitor/PodMonitor NamespaceSelector?
- [ ] Không nhầm metadata.namespace của Monitor CR với namespace chứa target Service/Pod?
- [ ] CR đã được Operator chọn nhưng không có target: đã kiểm tra labels/port/RBAC?
- [ ] Generated Prometheus config và các CR đã render có khớp Helm values/IaC mong đợi?
- [ ] Đã xác minh Operator và Prometheus ServiceAccount có các quyền khác nhau phù hợp?

### 13.4. Checklist RBAC và kết nối

- [ ] Pod ServiceAccount chính xác là tài khoản dùng để Kubernetes SD?
- [ ] Có list/watch đúng resource và namespace được yêu cầu?
- [ ] EndpointSlice role dùng API group discovery.k8s.io?
- [ ] Role node hoặc attach_metadata.node có quyền Nodes cluster-scoped?
- [ ] attach_metadata.namespace có quyền Namespaces cluster-scoped?
- [ ] Không dùng cluster-admin/ClusterRoleBinding rộng để che một lỗi cấu hình nhỏ?
- [ ] Có phân biệt forbidden LIST/WATCH với HTTP metrics endpoint timeout?
- [ ] NetworkPolicy/Service DNS/Pod IP/port/path/TLS/auth được kiểm tra độc lập?
- [ ] Metrics endpoint không bị public trái policy đa tenant?
- [ ] Khi dùng kubectl auth can-i --as, người chạy có quyền impersonate hoặc cách kiểm tra thay thế?

### 13.5. Checklist độ đúng và hiệu năng sau thay đổi

- [ ] Không chỉ dựa trên **up**, đã xem đúng target list và labels?
- [ ] Discovered, dropped, active targets và các lỗi scrape đã được ghi trước/sau?
- [ ] sample_limit/target_limit/body_size_limit được thiết kế theo capacity?
- [ ] Có theo dõi Kubernetes API watch/list load và Prometheus discovery CPU/RAM?
- [ ] Một namespace mới không làm tràn scrape targets hoặc quota ngoài dự tính?
- [ ] PromQL sử dụng nhãn namespace/cluster/tenant đúng population?
- [ ] Có phát hiện duplicate endpoints nếu nhiều jobs cùng thu thập?
- [ ] Nếu một Pod bị xóa rồi tạo lại, có đánh giá series churn/retention?
- [ ] Khi scope bị thu hẹp, alerts trên namespace bị bỏ có được chuyển trách nhiệm không?
- [ ] Config reload và rollback có thể thực hiện, không chỉ sửa file YAML trên disk?

### 13.6. Ma trận quyết định nhanh

| Tình huống | Cơ chế ưu tiên | Phép kiểm chứng |
|---|---|---|
| Chỉ scrape checkout | namespaces.names:[checkout] | Không discover Pods ngoài checkout |
| Scrape Pod có app=checkout trong checkout | names + API selectors pod label | Số objects/targets đúng |
| Chỉ giữ Pod port metrics | relabel theo Pod container port name | HTTP target đúng port |
| Muốn giữ nhãn namespace trong PromQL | Promote __meta_kubernetes_namespace | Query có kubernetes_namespace |
| Chọn Pod theo Namespace label | attach_metadata.namespace + relabel, hoặc automation phù hợp | Quyền Namespaces + meta labels |
| Prometheus Pod tự monitor namespace của nó | own_namespace:true | Chỉ objects ở own namespace |
| Chọn monitor CR ở namespace observability | Prometheus CR monitorNamespaceSelector | Generated config có monitor CR |
| Chọn Service checkout từ monitor CR ở nơi khác | ServiceMonitor.spec.namespaceSelector | Service target thuộc checkout |
| ServiceMonitor hiện nhưng target vắng | Service labels/named port/target namespace/RBAC | Target discovery và Service endpoint |
| Kubernetes API Forbidden | RBAC Role/RoleBinding/ClusterRole phù hợp | Audit hoặc auth can-i |
| Target up=0 do timeout | NetworkPolicy/endpoint HTTP | Last scrape error, connectivity |
| 50.000 Pod candidates nhưng 100 active | Giới hạn scope/API selector nếu phù hợp | API watch load giảm được đo |
| Một exporter bị scrape hai lần | Loại job/role overlap đúng | Series/targets không duplicate |
| Node metrics theo namespace app | Thiết kế node/cluster-scope riêng | Không suy Node thuộc namespace |

### 13.7. Mẫu biên bản nghiệm thu

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Namespace selector và phạm vi khám phá mục tiêu

Deployment:
  Native Prometheus / Prometheus Operator:
  Version and Kubernetes API version:
  Prometheus namespace / ServiceAccount:
  Target namespace(s) and policy owner:
  Kubernetes SD role:

Selectors:
  Native namespaces.names / own_namespace:
  Native API selectors:
  Operator Prometheus CR monitor NamespaceSelector:
  Operator monitor CR labels:
  ServiceMonitor/PodMonitor target namespaceSelector:
  Target Service/Pod label selector:
  relabel_configs / metric_relabel_configs:

Security and resources:
  API RBAC list/watch:
  Namespace/Node metadata permissions:
  NetworkPolicy / target TLS and auth:
  Discoverable objects:
  Active/dropped targets:
  sample_limit, body_size_limit, target_limit:
  API watch load / CPU / memory:
  TSDB series and samples per second:

Evidence:
  Expected target inventory:
  Discovered labels and API response:
  Target last scrape status:
  Sample labels in PromQL:
  Duplicate or missing targets:
  Change/rollback and approver:
~~~

Nếu chưa xác minh quyền API hoặc đúng population, ghi **NOT VERIFIED**; không ghi PASS chỉ vì một ServiceMonitor đã được tạo.

### 13.8. Tài liệu Prometheus chính thức

1. [Prometheus — Configuration, Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): role, namespaces.names/own_namespace, selectors, attach_metadata và meta labels.
2. [Prometheus — Configuration, relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): target relabel actions và nhãn nội bộ.
3. [Prometheus — Configuration, scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): scrape jobs, timeouts, targets/limits và metric relabel.
4. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets API, config/status và query responses.
5. [Prometheus — Promtool command line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config và kiểm thử định dạng cấu hình.
6. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric label identity và time series cardinality.
7. [Prometheus — Naming practices](https://prometheus.io/docs/practices/naming/): metric/label naming và tránh các dimensions không kiểm soát.
8. [Prometheus — Kubernetes configuration examples](https://github.com/prometheus/prometheus/blob/main/documentation/examples/prometheus-kubernetes.yml): ví dụ Kubernetes discovery và relabeling.

### 13.9. Tài liệu Prometheus Operator chính thức

9. [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): serviceMonitorSelector, serviceMonitorNamespaceSelector, PodMonitor và namespaceSelector semantics.
10. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): kiểm tra ServiceMonitor được chọn, generated configuration, targets và labels.
11. [Prometheus Operator — Design](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/getting-started/design.md): resource selectors, nil versus empty selector và monitor lifecycle.
12. [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/getting-started/introduction/): vai trò CRDs, Operator và Prometheus instances.
13. [Prometheus Operator — API reference, NamespaceSelector](https://prometheus-operator.dev/docs/api-reference/api/#namespaceselector): any và matchNames của ServiceMonitor/PodMonitor.
14. [Prometheus Operator — API reference, ServiceMonitorSpec](https://prometheus-operator.dev/docs/api-reference/api/#servicemonitorspec): selector, namespaceSelector và endpoints.

### 13.10. Tài liệu Kubernetes chính thức

15. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespaced/cluster-scoped resources.
16. [Kubernetes — Label selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/): cú pháp matchLabels, equality và set-based selection.
17. [Kubernetes — Field selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/field-selectors/): fields được API hỗ trợ theo resource.
18. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole, RoleBinding, ClusterRoleBinding và namespace scope.
19. [Kubernetes — Service accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính Kubernetes workloads.
20. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint representation, port/service association.
21. [Kubernetes — Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network reachability và egress restrictions.
22. [Kubernetes — Authorization overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): kiểm tra quyền và ranh giới access.

**Lưu ý về phiên bản:** Kubernetes SD selectors, attach_metadata và EndpointSlice behavior phải được xác minh với **phiên bản Prometheus/Kubernetes hiện dùng**. Với Operator, nil/{} semantics phải đọc theo **phiên bản CRD đang cài**. Helm chart values không thay thế CRs đã render. Những lệnh, namespace và image ví dụ chỉ dùng cho lab có quyền, không phải mệnh lệnh thay đổi production.

**Kết luận:** Một **namespace selector** không có một nghĩa duy nhất trong toàn bộ hệ sinh thái Prometheus. **Native Kubernetes SD namespaces.names/own_namespace** giới hạn resource discovery theo namespace, **API selectors** lọc objects trước relabeling, **relabel_configs** quyết định active scrape targets, và **RBAC/NetworkPolicy** quyết định khả năng truy cập. Với **Prometheus Operator**, phải phân biệt nơi chọn **ServiceMonitor/PodMonitor CR** với nơi chọn **Service/Pod mục tiêu**. Vận hành đúng là chứng minh phạm vi API, candidates, active targets, samples và quyền truy cập **ở từng tầng**, giữ đúng nhãn trong PromQL và kiểm soát cardinality/tenant boundaries trước khi mở rộng khám phá.
