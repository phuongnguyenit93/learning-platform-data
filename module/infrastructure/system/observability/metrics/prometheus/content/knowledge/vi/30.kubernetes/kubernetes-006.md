# RBAC cho khám phá dịch vụ và quyền đọc tài nguyên cần thiết

## 1. Tại sao Prometheus thấy Pods bằng kubectl nhưng không khám phá được target?

Một hệ thống Kubernetes chạy Prometheus để scrape metrics từ ứng dụng, node exporters và các dịch vụ nội bộ. Người vận hành triển khai cấu hình:

```yaml
scrape_configs:
  - job_name: app-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["payments"]
```

Trong Kubernetes, các Pod ở namespace `payments` đang chạy khỏe, nhưng giao diện Prometheus không có target nào; logs xuất hiện lỗi tương tự:

```text
Failed to list *v1.Pod:
pods is forbidden:
User "system:serviceaccount:monitoring:prometheus-sd"
cannot list resource "pods" in API group ""
in the namespace "payments"
```

Đó thường không phải lỗi của exporter hay PromQL. **Tiến trình Prometheus chưa được Kubernetes API server cho phép đọc danh sách Pods của namespace cần khám phá.**

Muốn sửa chính xác, cần hiểu ba ranh giới:

1. **Xác thực:** Kubernetes API server biết Prometheus đang gọi với danh tính nào, thường là `ServiceAccount` của Pod chạy Prometheus.
2. **Phân quyền Kubernetes RBAC:** ServiceAccount được phép `get`, `list` và `watch` những API resources nào, trong namespace nào?
3. **Scraping metrics:** Sau khi tìm ra địa chỉ target, Prometheus có kết nối HTTP(S) tới endpoint `/metrics` được không, có cần token, CA hoặc network policy riêng không?

**RBAC khám phá dịch vụ không đồng nghĩa quyền truy cập endpoint metrics của ứng dụng.** Nó chỉ kiểm soát việc đọc Kubernetes API objects.

### Mục tiêu học tập

Bài thuộc chương **Kubernetes**, chủ đề **“RBAC cho khám phá dịch vụ và quyền đọc tài nguyên cần thiết”** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Module hướng đến vận hành metrics time series từ scrape, service discovery và relabeling đến PromQL, TSDB, recording/alerting rules, Grafana và xử lý cardinality/hiệu năng.

Sau bài, người học có thể:

- Phân biệt `ServiceAccount`, `Role`, `ClusterRole`, `RoleBinding` và `ClusterRoleBinding`.
- Giải thích vì sao Kubernetes service discovery dùng các verbs `list` và `watch`.
- Ánh xạ `kubernetes_sd_configs.role` sang API group và tài nguyên cần đọc.
- Cấp quyền cho `pod`, `service`, `endpoints`, `endpointslice`, `node` và `ingress` với đúng scope.
- Hiểu tài nguyên bổ trợ khi dùng `attach_metadata.node`, `namespace`, `deployment`, `job` và `cronjob`.
- Cấu hình Prometheus chỉ khám phá namespace cần thiết bằng một ServiceAccount riêng.
- Viết manifest **namespaced RBAC** và **cluster-wide RBAC** với mức tối thiểu phù hợp.
- Kiểm tra quyền bằng `kubectl auth can-i` và xác định ServiceAccount thực của Prometheus.
- Phân biệt Kubernetes API RBAC với kubelet metrics auth, API server `/metrics`, ServiceMonitor selection và Prometheus Operator RBAC.
- Chẩn đoán 401/403, thiếu endpointslices, sai namespaces, target dropped, target down, TLS và NetworkPolicy.
- Áp dụng nguyên tắc least privilege, thu hẹp watch scope và thiết kế runbook thay đổi RBAC an toàn.

## 2. Đường đi của một target: từ API object đến sample trong TSDB

```mermaid
flowchart TD
    K["Kubernetes API Server"] -->|"LIST ban đầu / WATCH thay đổi<br/>Bearer ServiceAccount"| SD["Prometheus Kubernetes SD"]
    RB["RBAC: Role + Binding"] -->|"Authorize resources + verbs"| K
    SA["Pod serviceAccountName"] -->|"Mounted identity/token"| SD
    SD --> META["Metadata labels __meta_kubernetes_*"]
    META --> REL["relabel_configs: keep/drop/replace"]
    REL --> T["HTTP(S) metrics target"]
    T -->|"Scrape /metrics"| ING["Parse + metric relabel + ingest"]
    ING --> TS["Local TSDB"]
    TS --> Q["PromQL / recording rules / Grafana"]
```

### 2.1. Các quyền nằm ở những bước khác nhau

| Bước | Cần gì? | RBAC `pods` có giải quyết không? |
| --- | --- | --- |
| Prometheus biết Kubernetes API endpoint | In-cluster config hoặc `api_server`/`kubeconfig_file` | Không |
| API xác minh danh tính caller | ServiceAccount token/CA, kubeconfig | Không |
| Đọc Pod/Service/EndpointSlice objects | RBAC `get/list/watch` đúng namespace và API group | **Có**, với đúng resource |
| Chuyển objects thành targets | `kubernetes_sd_configs` và relabeling | Không trực tiếp |
| Mở kết nối tới `podIP:port/metrics` | Pod/Service network route, NetworkPolicy, HTTP auth/TLS | Không |
| Scrape kubelet/Control Plane | Endpoint authorization/token/CA, có thể thêm Kubernetes API RBAC phụ | Không chỉ `pods` |
| Query series vừa ingest | TSDB, PromQL, label identity | Không |

### 2.2. Kubernetes SD là quá trình theo dõi trạng thái

Prometheus không chỉ chạy `kubectl get pods` một lần rồi giữ địa chỉ mãi mãi. Nó dùng cơ chế API discovery để lấy danh sách ban đầu, sau đó theo dõi biến động:

```text
LIST: lấy snapshot các objects hiện có
  |
  +-- WATCH: nhận events ADDED / MODIFIED / DELETED
  |
  +-- Khi watch bị đóng/hết thời gian/compaction:
      khôi phục việc theo dõi bằng list/watch phù hợp
```

Pod có thể đổi IP, Service chuyển EndpointSlices, Deployment rolling update hoặc node bị cordon. Nếu không có `watch`, Prometheus có thể không cập nhật targets liên tục; nếu không có `list`, nó không có snapshot ban đầu.

### 2.3. Vì sao dùng get/list/watch mà không cần create/update/delete?

Prometheus Kubernetes SD **đọc** API objects, không quản lý hay sửa chúng. Một role thông dụng:

```yaml
verbs: ["get", "list", "watch"]
```

- `list`: lấy tập objects để khởi tạo informers/watchers.
- `watch`: theo dõi thay đổi objects.
- `get`: đọc một object cụ thể khi implementation cần; nhiều mẫu triển khai cấp đủ ba verbs đọc.

**Không cấp** `create`, `patch`, `update`, `delete`, `deletecollection`, `bind`, `escalate` hoặc `impersonate` chỉ cho mục đích service discovery. Không trao `secrets` read vì muốn xem nhãn Pods.

## 3. Xác thực khác phân quyền: ServiceAccount được gắn vào Pod

Kubernetes `ServiceAccount` là danh tính dành cho workload/automation, thuộc một namespace. Nếu Prometheus chạy trong cluster và dùng in-cluster configuration, nó có thể sử dụng thông tin API server, CA và token ServiceAccount tại:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

### 3.1. Pod và ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
# Trích Pod/Deployment template minh họa; không phải manifest hoàn chỉnh.
spec:
  serviceAccountName: prometheus-sd
  automountServiceAccountToken: true
```

Đối với Deployment, `serviceAccountName` nằm ở `spec.template.spec.serviceAccountName`. Đối với Pod trực tiếp, nằm ở `spec.serviceAccountName`. Đừng áp nguyên trích đoạn `spec` phía trên như một Kubernetes object độc lập.

### 3.2. Token hiện đại là token ngắn hạn

Kubernetes dùng projected ServiceAccount tokens ngắn hạn, được kubelet xoay vòng khi thích hợp; mặc định với Pod có token mount, ứng dụng có thể dùng token file được cập nhật. Không tạo Secret chứa token vĩnh viễn hoặc copy token vào ConfigMap để “dễ scrape”.

Nếu `automountServiceAccountToken: false` hoặc quá trình container không có file token do policy, in-cluster discovery có thể không xác thực được. Khi đó phải thiết kế credential injection hợp lệ, **không** bật Anonymous auth trên API server.

### 3.3. Danh tính chính xác khi gọi API

Một ServiceAccount tên `prometheus-sd` thuộc namespace `monitoring` được Kubernetes xác thực với username:

```text
system:serviceaccount:monitoring:prometheus-sd
```

Nếu logs báo:

```text
system:serviceaccount:monitoring:default
```

thì Pod có thể đang chạy bằng `default` ServiceAccount, chứ không phải `prometheus-sd` như trong RBAC manifest. Kiểm tra workload Pod thật:

```bash
kubectl -n monitoring get pod <prometheus-pod-name> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Thay `<prometheus-pod-name>` bằng Pod do bạn được phép kiểm tra. Tránh in ServiceAccount token ra terminal/logs.

### 3.4. Không phải mọi Pod đều cần quyền Kubernetes API

Một Pod exporter chỉ expose `/metrics` cho Prometheus có thể không cần gọi Kubernetes API. Đừng cấp API read permissions cho tất cả exporters hoặc cho ServiceAccount `default` của namespace; cấp đúng ServiceAccount của Prometheus discovery component.

## 4. Mô hình RBAC: Role, ClusterRole, RoleBinding, ClusterRoleBinding

```mermaid
flowchart TD
    SA["ServiceAccount monitoring/prometheus-sd"] --> B["Binding"]
    R["Role namespace payments"] --> B
    CR["ClusterRole read-resource-pattern"] --> B
    B -->|"RoleBinding in payments"| N["Chỉ namespaced resources của payments"]
    CR --> CBR["ClusterRoleBinding"] --> CL["Quyền toàn cluster theo rules"]
```

### 4.1. Role

`Role` là tập rules nằm trong **một namespace**, có thể cho phép đọc resources trong namespace đó. Không cấp quyền đối với cluster-scoped resources như `nodes` hoặc `namespaces` bằng namespaced Role.

### 4.2. ClusterRole

`ClusterRole` là tập rules không nằm trong một namespace, dùng cho cluster-scoped resources, non-resource URL paths, hoặc làm mẫu rules namespaced tái sử dụng.

**Chỉ tạo ClusterRole không có nghĩa quyền đã được cấp cho ServiceAccount.** Cần binding.

### 4.3. RoleBinding

`RoleBinding` tồn tại trong một namespace; nó cấp các quyền của Role cùng namespace, hoặc các quyền **namespaced** của ClusterRole được tham chiếu, **chỉ trong namespace của RoleBinding**.

Điều quan trọng: RoleBinding ở `payments` có thể trỏ đến `ServiceAccount monitoring/prometheus-sd`, dù subject ServiceAccount nằm ở namespace `monitoring`. Quyền được cấp **ở payments**, không phải monitoring.

### 4.4. ClusterRoleBinding

`ClusterRoleBinding` gắn ClusterRole với ServiceAccount/users/groups **trên toàn cluster** đối với rules hợp lệ. Nó có thể cho phép đọc Pods ở mọi namespace hoặc cluster-scoped nodes nếu role chứa rules đó.

Không dùng ClusterRoleBinding khi yêu cầu chỉ là đọc Pods của một namespace ứng dụng.

### 4.5. Bảng phạm vi

| Tài nguyên/mục đích | Role + RoleBinding | ClusterRole + RoleBinding | ClusterRole + ClusterRoleBinding |
| --- | --- | --- | --- |
| Pods trong namespace `payments` | **Có** | **Có** | Có, nhưng rộng hơn cần thiết |
| Pods ở nhiều namespaces đã chọn | Một RoleBinding tương ứng mỗi namespace | Một ClusterRole tái sử dụng + RoleBinding từng namespace | Có, nhưng cho phép toàn cluster |
| EndpointSlices trong namespace `payments` | **Có** | **Có** | Có, nhưng rộng |
| Nodes (cluster-scoped) | **Không** | **Không**, RoleBinding không cấp quyền cluster-scoped | **Có** |
| Namespaces metadata (cluster-scoped) | **Không** | **Không** | **Có** |
| API server non-resource URL `/metrics` | **Không** | **Không** | **Có**, qua nonResourceURLs rule |

### 4.6. Quy tắc nên chọn

**Nếu chỉ cần một số namespaces, ưu tiên Role/RoleBinding hoặc ClusterRole được bind theo từng namespace.** Nếu thật sự cần all-namespaces discovery hoặc node/namespace metadata, mới đánh giá ClusterRoleBinding cluster-wide với từng rule chính xác.

## 5. Bảng quyền tương ứng với kubernetes_sd_configs.role

Prometheus Kubernetes SD hỗ trợ các roles `pod`, `service`, `endpoints`, `endpointslice`, `node`, `ingress`. Quyền cụ thể phụ thuộc phiên bản, metadata và target discovery strategy; bảng sau mô tả tài nguyên chính/những tài nguyên bổ trợ thường dùng.

| SD role | API group/resource chính | Scope tài nguyên | Khi nào cần quyền bổ trợ? |
| --- | --- | --- | --- |
| `pod` | Core API group `""`, `pods` | Namespace | Nếu attach node/namespace/deployment/job/cronjob metadata |
| `service` | `""`, `services` | Namespace | Nếu attach namespace metadata |
| `endpoints` | `""`, `endpoints` | Namespace | Thường cần `pods` và `services` để bổ sung target metadata |
| `endpointslice` | `discovery.k8s.io`, `endpointslices` | Namespace | Thường cần `pods`/`services` để join metadata |
| `node` | `""`, `nodes` | Cluster | Không tự bao hàm quyền kubelet metrics |
| `ingress` | `networking.k8s.io`, `ingresses` | Namespace | Nếu attach namespace metadata |
| Pod + `attach_metadata.node: true` | `""`, `nodes` | Cluster | Read/list/watch node objects |
| Role được attach namespace metadata | `""`, `namespaces` | Cluster | Read/list/watch namespace objects |
| Pod + `attach_metadata.deployment: true` | `apps`, `replicasets` | Namespace | List/watch owner ReplicaSets để lấy Deployment metadata |
| Pod + `attach_metadata.job: true` | `batch`, `jobs` | Namespace | List/watch Jobs |
| Pod + `attach_metadata.cronjob: true` | `batch`, `jobs` | Namespace | List/watch Jobs để truy vết CronJob owner |

**Các quyền là cho Prometheus Kubernetes SD đọc API; không phải quyền của Prometheus Operator controller để tạo/sửa resources.**

### 5.1. Role pod

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
```

Cần đọc `pods` trong `payments` để tìm các container ports và metadata pod. Prometheus tạo target cho các container ports được công bố; nếu container không khai báo port, role có thể tạo target chưa có port để bạn gán qua relabeling.

### 5.2. Role service

```yaml
kubernetes_sd_configs:
  - role: service
    namespaces:
      names: ["payments"]
```

Cần đọc `services` trong `payments`. Role service khám phá targets từ Service ports/addresses theo semantics Prometheus, **không tự tương đương lấy từng Pod endpoint**. Nếu cần target per endpoint, dùng `endpointslice` hoặc `endpoints`.

### 5.3. Role endpoints (API cũ)

```yaml
kubernetes_sd_configs:
  - role: endpoints
    namespaces:
      names: ["payments"]
```

Cần đọc `endpoints`; Prometheus còn dùng `pods` và `services` để bổ sung labels/ports cho targets liên quan. Kubernetes Endpoints API đã bị đánh dấu deprecated ở các release mới (v1.33+ theo tài liệu Prometheus); **ưu tiên EndpointSlice cho cấu hình mới**.

### 5.4. Role endpointslice (khuyến nghị mới)

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: ["payments"]
```

Quyền chính:

```yaml
apiGroups: ["discovery.k8s.io"]
resources: ["endpointslices"]
verbs: ["get", "list", "watch"]
```

Role này yêu cầu Kubernetes API `discovery.k8s.io/v1`, được tài liệu Prometheus ghi hỗ trợ từ Kubernetes v1.21. Phải đưa `endpointslices` vào **đúng API group**; không thêm nhầm vào `apiGroups: [""]`.

Nếu scrape muốn service labels, pod labels và extra container ports, cấp thêm `services`/`pods` phù hợp scope. Nếu cần node/namespace/deployment metadata, thêm đúng quyền bổ trợ.

### 5.5. Role node

```yaml
kubernetes_sd_configs:
  - role: node
```

`nodes` là cluster-scoped. Namespaced RoleBinding không thể cấp quyền đọc node. Cần ClusterRole và ClusterRoleBinding chứa `nodes: get/list/watch`; **không nhất thiết** cấp `nodes/metrics` chỉ để biết tên/địa chỉ nodes.

### 5.6. Role ingress

```yaml
kubernetes_sd_configs:
  - role: ingress
    namespaces:
      names: ["payments"]
```

Cần `ingresses` ở API group `networking.k8s.io`. Role này có thể hữu ích cho blackbox probes theo Ingress hosts/paths, nhưng **không** làm Prometheus scrape ứng dụng qua Pod IP tự động.

## 6. Quyền đọc thêm khi attach_metadata

Một số bài Kubernetes SD chỉ dùng `__meta_kubernetes_pod_name`/`__meta_kubernetes_namespace`, không cần xem mọi API object liên quan. Tùy chọn `attach_metadata` yêu cầu **những API watches bổ sung**.

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
    attach_metadata:
      node: true
      namespace: true
      deployment: true
      job: true
      cronjob: true
```

Ví dụ trên là **cấu hình nhiều metadata để minh họa nhu cầu**, không phải mặc định nên bật. Nếu chỉ cần `pod` và `namespace` là string cơ bản, có thể không cần bật thêm gì.

### 6.1. Node metadata

`attach_metadata.node: true` cho `pod`, `endpoints`, `endpointslice` yêu cầu quyền `list/watch` `nodes` trên toàn cluster. Kubernetes Node labels có thể rất nhiều, và quyền đọc Nodes là cluster-wide; cần thẩm định trước khi bật.

### 6.2. Namespace metadata

`attach_metadata.namespace: true` cho các roles namespace-capable yêu cầu quyền `list/watch` `namespaces`. `namespaces` là cluster-scoped, nên RoleBinding namespaced không đủ.

**Lưu ý:** mặc định không attach thêm namespace labels/annotations, nhưng meta label `__meta_kubernetes_namespace` mô tả tên namespace của object vẫn có thể tồn tại. Đừng nhầm tên namespace với việc phải watch Namespace objects.

### 6.3. Deployment metadata

`attach_metadata.deployment: true` cho `role: pod` yêu cầu list/watch `replicasets.apps` để truy qua owner reference của Pod sang Deployment.

Đừng vội cấp `deployments` read vì tên tính năng là deployment; theo cấu hình docs Prometheus, quyền bổ trợ được mô tả là **ReplicaSets**, không phải bắt buộc xem mọi Deployment object.

### 6.4. Job và CronJob metadata

`attach_metadata.job: true` hoặc `cronjob: true` cho `role: pod` yêu cầu `list/watch jobs.batch`. CronJob metadata có thể được suy ra từ owner references qua Jobs. Đừng thêm `cronjobs.batch` vì đoán rằng tên tùy chọn phải trùng resource; kiểm tra docs/version nếu implementation thay đổi.

### 6.5. Cẩn trọng khi attach nhiều labels

Meta labels `__meta_kubernetes_*` tồn tại để relabel targets; không phải mọi meta label nên trở thành time-series label. Copy toàn bộ Pod labels/annotations có thể gây cardinality explosion, nhất là Pod UID, build ID hoặc generated hashes. Chỉ chọn labels ổn định cần cho query/recording rules.

## 7. Thiết kế tối thiểu: một Prometheus chỉ đọc Pods của payments

Yêu cầu:

- Prometheus Pod chạy trong namespace `monitoring`.
- Dùng ServiceAccount `monitoring/prometheus-sd`.
- Chỉ cần `kubernetes_sd_config role: pod` cho namespace `payments`.
- Không cần list Nodes, Namespaces, Secrets, ConfigMaps, Endpoints/EndpointSlices.
- Chỉ cần đọc, không mutate resources.

### 7.1. ServiceAccount và Role/RoleBinding

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-pod-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pod-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**Đọc chính xác các namespace trong manifest:** Role và RoleBinding ở `payments`; subject ServiceAccount ở `monitoring`. Đây là trường hợp cross-namespace binding hợp lệ.

### 7.2. Prometheus job tương ứng

```yaml
scrape_configs:
  - job_name: payments-pods
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - payments
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Giả định container ứng dụng khai báo `containerPort` có tên `metrics` và ứng dụng expose tại đường `/metrics` qua HTTP. Nếu port có tên khác, rule `keep` sẽ drop target dù RBAC đúng; xem mục chẩn đoán target dropped.

**Không cần tự cấp `services` hoặc `endpointslices`** cho job `role: pod` đơn giản trên đây.

### 7.3. Đối chiếu quyền

```bash
kubectl auth can-i list pods \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch pods \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list secrets \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

Kỳ vọng `yes`, `yes`, `no` nếu không có bindings khác. Quyền impersonation `--as` cần được admin/operator cấp cho **người kiểm tra**; nếu lệnh bị `Forbidden` vì không được impersonate, chưa thể kết luận ServiceAccount không có quyền.

### 7.4. Không ngầm giả định có quyền ở namespace khác

```bash
kubectl auth can-i list pods \
  --namespace=inventory \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

Nếu ServiceAccount chỉ có binding ở `payments`, kết quả kỳ vọng là `no` (trừ khi đã có binding khác). Đây là cách xác minh least privilege thay vì chỉ kiểm tra quyền cần thiết.

## 8. Dùng ClusterRole tái sử dụng nhưng bind theo namespace

Nếu cùng Prometheus cần đọc Pods trong `payments` và `inventory`, có thể tạo một ClusterRole read-only tái sử dụng rồi tạo **hai RoleBindings**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-namespaced-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pods
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-namespaced-pod-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pods
  namespace: inventory
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-namespaced-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**ClusterRole không tự làm quyền thành cluster-wide**. Ở ví dụ này, scope của mỗi RoleBinding chỉ là `payments` hoặc `inventory`. Đừng thay bằng ClusterRoleBinding nếu không muốn Prometheus đọc mọi namespace.

Prometheus config phải giới hạn cùng phạm vi:

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments", "inventory"]
```

### 8.1. Quyền tối thiểu và target selection là hai lớp

- RBAC giới hạn **Prometheus có quyền xem objects nào**.
- `namespaces.names` giới hạn **Prometheus yêu cầu watch objects nào**.
- `selectors`/`relabel_configs` tiếp tục quyết định **targets nào được scrape**.

Một `relabel_configs.action=drop` **không** thu hẹp quyền đọc Kubernetes API; Pod metadata vẫn có thể đã đi qua list/watch trước khi relabel drop.

## 9. Khi thực sự cần cluster-wide discovery

Một Prometheus nền tảng được giao giám sát toàn cluster có thể cần biết Pods/Services/EndpointSlices/Nodes ở mọi namespaces. Khi đó cluster-wide RBAC có thể hợp lý — nhưng chỉ cấp những resources/verbs tương ứng với job đã bật.

### 9.1. Mẫu ClusterRole dành cho nhiều discovery roles

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-kubernetes-discovery
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
      - nodes
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-kubernetes-discovery
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-kubernetes-discovery
  apiGroup: rbac.authorization.k8s.io
```

Mẫu trên **không phải cấu hình nhỏ nhất** cho một job duy nhất. Nó phục vụ tình huống thật sự cần Pod, Service, EndpointSlice và Node discovery xuyên namespace. Nếu không dùng `role: node` hoặc `attach_metadata.node`, cân nhắc bỏ `nodes`.

### 9.2. Khi cần thêm ingress hoặc endpoints cũ

Có thể thêm **chỉ khi scrape config có role tương ứng**:

```yaml
- apiGroups: ["networking.k8s.io"]
  resources: ["ingresses"]
  verbs: ["get", "list", "watch"]

- apiGroups: [""]
  resources: ["endpoints"]
  verbs: ["get", "list", "watch"]
```

Hai đoạn là **các rule entries để ghép vào `rules`**, không phải manifest hoàn chỉnh.

### 9.3. Không thêm Secret read “cho chắc”

```yaml
# KHÔNG ĐỀ XUẤT cho Kubernetes SD đơn thuần
- apiGroups: [""]
  resources: ["secrets"]
  verbs: ["get", "list", "watch"]
```

Kubernetes Secrets có thể chứa DB credentials, API tokens và private keys. Discovery Pods/Services/EndpointSlices thông thường không cần `list secrets`. Một Prometheus Operator controller có thể có riêng quyền quản lý Secrets phục vụ cấu hình; **đó không phải lý do cho Prometheus server ServiceAccount xem mọi Secrets**.

## 10. EndpointSlice thực tế: API group, bổ trợ và migration

Kubernetes hiện đại ưu tiên EndpointSlice thay cho legacy Endpoints để biểu diễn những backend addresses của Service.

### 10.1. Mẫu RBAC namespace cho EndpointSlice

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-endpointslice-reader
  namespace: payments
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-endpointslice-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-endpointslice-reader
  apiGroup: rbac.authorization.k8s.io
```

Quyền `services` và `pods` ở ví dụ dành cho **join metadata/extra ports** của `endpointslice` role. Nếu dùng cơ chế khác hoặc metadata ít hơn, đối chiếu actual API requests của Prometheus version trước khi loại.

### 10.2. Scrape config EndpointSlice

```yaml
scrape_configs:
  - job_name: payments-endpointslice
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: ["payments"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app]
        regex: checkout
        action: keep
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
```

Giả định Service có label `app=checkout` và EndpointSlice port được đặt tên `metrics`. Nếu target không xuất hiện, kiểm tra labels metadata thực của Prometheus version và tab **Service Discovery** trước khi thêm quyền rộng hơn.

### 10.3. Cách kiểm chứng API group chính xác

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list services \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

Nếu list `endpoints` (core group) được phép nhưng list `endpointslices.discovery.k8s.io` bị từ chối, một job `role: endpointslice` vẫn có thể lỗi. **Quyền hai API không thay thế nhau.**

### 10.4. Một lỗi migration phổ biến

Bạn chuyển Prometheus Operator `ServiceMonitor` discovery từ Endpoints sang EndpointSlice nhưng chỉ thay cấu hình Prometheus, chưa bổ sung RBAC cho ServiceAccount Prometheus.

Kết quả:

```text
endpointslices.discovery.k8s.io is forbidden:
User "system:serviceaccount:monitoring:prometheus-sd"
cannot watch resource "endpointslices"
in API group "discovery.k8s.io"
in the namespace "payments"
```

Sửa bằng quy tắc EndpointSlice ở đúng namespace hoặc ClusterRoleBinding khi thực sự cần all namespaces. Không cấp `cluster-admin` hoặc `edit` chỉ để chấm dứt 403.

## 11. Node discovery khác quyền đọc kubelet/Control Plane metrics

Với `role: node`, Kubernetes SD cần đọc `nodes` để khám phá node addresses và metadata. Nhưng **biết địa chỉ Node không tự cấp quyền lấy metrics**.

### 11.1. Node discovery

```yaml
- job_name: kubernetes-nodes-discovery
  kubernetes_sd_configs:
    - role: node
```

Quyền `nodes get/list/watch` cho phép API object discovery.

### 11.2. Kubelet metrics qua API server proxy

Một số triển khai scrape kubelet bằng đường:

```text
https://kubernetes.default.svc/api/v1/nodes/<node-name>/proxy/metrics
```

Ở đây có **hai lớp riêng**:

- Kubernetes API discovery nodes cần `nodes get/list/watch`.
- API proxy tới kubelet có thể cần `nodes/proxy` hoặc quyền liên quan được cluster authorizer yêu cầu; `nodes/metrics` có thể áp dụng với đường metrics/kubelet authorization nhất định.

Không cấp `nodes/proxy` mặc định chỉ vì cần kubelet metrics: đây là quyền nhạy cảm, cần đánh giá rủi ro và authorization mode thực của cụm. Đường scrape trực tiếp `https://node:10250/metrics` lại do kubelet authentication/authorization và network policy quyết định.

### 11.3. API server `/metrics` không phải Pod discovery

Quyền sau:

```yaml
nonResourceURLs: ["/metrics"]
verbs: ["get"]
```

cho phép API server non-resource URL `/metrics` theo cơ chế RBAC áp dụng. Nó **không cần** nếu chỉ list/watch Pods hay EndpointSlices. Ngược lại, quyền list/watch Pods không tự cấp quyền GET API server `/metrics`.

### 11.4. Rủi ro khi cấp node proxy rộng

`nodes/proxy` có thể cung cấp truy cập tới nhiều kubelet API operations qua proxy, rộng hơn ý định “chỉ đọc metrics”. Phải đánh giá theo cluster hardening, kubelet authorization modes và security policy; không mở vì thấy bài hướng dẫn cũ copy một ClusterRole khổng lồ.

## 12. Prometheus Operator có quyền riêng, không thay RBAC của Prometheus

Nhiều cụm dùng **Prometheus Operator**. Controller Operator dùng một ServiceAccount để theo dõi các CRDs như `Prometheus`, `ServiceMonitor`, `PodMonitor`, quản lý configuration Secrets và workloads. **Pod Prometheus runtime thường dùng ServiceAccount khác** để list/watch Kubernetes API objects.

```mermaid
flowchart TD
    OP["Prometheus Operator SA"] -->|"Watch monitoring CRDs<br/>reconcile workload/config"| API["Kubernetes API"]
    API --> P["Prometheus Pod<br/>SA prometheus-sd"]
    P -->|"LIST/WATCH pods/endpointslices..."| API
    P -->|"HTTP scrape /metrics"| S["Pod / Service target"]
```

Đừng cấp quyền controller như `create/patch Secrets` hay `update StatefulSets` cho Prometheus runtime chỉ vì Operator có chúng. Và nếu Operator có quyền đọc EndpointSlices nhưng Pod Prometheus **không có**, runtime service discovery vẫn lỗi `Forbidden`.

### 12.1. ServiceMonitor được chọn khác với quyền đọc tài nguyên

Các selectors cần phân biệt:

- `Prometheus.spec.serviceMonitorSelector`: những **ServiceMonitor objects** nào được Operator đưa vào config.
- `Prometheus.spec.serviceMonitorNamespaceSelector`: **namespaces chứa ServiceMonitor** nào được xét.
- `ServiceMonitor.spec.namespaceSelector`: **namespaces chứa Services đích** nào sẽ được discover.
- `ServiceMonitor.spec.selector`: chọn Service targets theo Kubernetes labels.
- `PodMonitor` có cơ chế tương tự cho Pods.

Một `ServiceMonitor` tồn tại nhưng không được chọn thì không tạo scrape job; thêm RBAC sẽ không tự sửa selector. Ngược lại ServiceMonitor đã được chọn nhưng `endpointslices.discovery.k8s.io` bị `Forbidden` là lỗi **runtime RBAC**.

### 12.2. CR minh họa

```yaml
# Trích từ Prometheus CRD, không phải manifest đầy đủ.
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceAccountName: prometheus-sd
  serviceMonitorSelector:
    matchLabels:
      team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring: enabled
```

```yaml
# Trích ServiceMonitor, cần có CRD/operator đúng version.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: platform
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames: [payments]
  endpoints:
    - port: metrics
```

Để hai mảnh này làm việc với nhau, `payments` phải match namespace selector của Prometheus CR, Service có label `app=checkout` và named port `metrics`, ServiceMonitor được chọn, cùng lúc Prometheus runtime SA có quyền API discovery phù hợp.

### 12.3. EndpointSlice migration với Operator

Khi chuyển sang `EndpointSlice`, cần đồng bộ:

1. Operator/CRD version hỗ trợ lựa chọn EndpointSlice, ví dụ `serviceDiscoveryRole: EndpointSlice` trong những phiên bản tương ứng.
2. Operator sinh ra `kubernetes_sd_configs.role: endpointslice` trong generated Prometheus config.
3. **Prometheus runtime ServiceAccount** được cấp `get/list/watch endpointslices.discovery.k8s.io` ở watched namespaces.
4. Nếu Operator cần **tạo/điều chỉnh** kubelet EndpointSlice, đó là **quyền của Operator controller** và có thể chứa create/update/delete, khác quyền chỉ đọc của Prometheus.
5. Không xóa Endpoints RBAC cũ nếu vẫn có jobs chọn `role: endpoints`.

### 12.4. Null và empty selectors

Prometheus Operator CRD phân biệt selectors null và empty trong một số fields. `serviceMonitorNamespaceSelector` null thường giới hạn trong namespace của Prometheus CR; empty selector có thể match mọi namespaces. Phải xác minh CRD version, Helm chart template và configuration **đã render**, không đoán từ một `values.yaml` của phiên bản khác.

## 13. Giới hạn namespaces ở cả RBAC và Prometheus config

### 13.1. Chỉ namespace payments

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [payments]
```

Đi kèm RoleBinding ở `payments`. Nếu không chỉ định namespaces, cấu hình discovery cho namespaced role có thể yêu cầu các objects trên **mọi namespace**. Một ServiceAccount chỉ có quyền `payments` sẽ không đáp ứng được request list all-namespaces.

### 13.2. Own namespace

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      own_namespace: true
```

Nếu Prometheus Pod ở `monitoring`, nó khám phá `monitoring`, **không phải namespace ứng dụng `payments`**.

### 13.3. Nhiều namespaces

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: [payments, inventory]
```

Các RoleBindings phải cho phép đọc trong **cả payments và inventory**. Một namespace có quyền và namespace khác không có có thể tạo partial discovery/Forbidden ở namespace còn thiếu.

### 13.4. Node role không thuộc namespace

`nodes` là cluster-scoped. `namespaces.names` hay RoleBinding namespaced không cho phép bạn đọc nodes bằng quyền namespaced. Dùng ClusterRole/ClusterRoleBinding cho `nodes` nếu thật sự cần.

### 13.5. Hai lớp giới hạn độc lập

- RBAC giới hạn **identity có quyền đọc gì**.
- `kubernetes_sd_configs.namespaces` giới hạn **client request scope**.
- `relabel_configs` lọc targets **sau discovery**.

Một relabel rule drop tất cả Pod ngoài `payments` không làm giảm quyền API nếu client đang có ClusterRoleBinding all-namespaces.

## 14. Kubernetes selectors và hiệu năng watch

Prometheus SD hỗ trợ `selectors` theo label/field trên API resources.

```yaml
scrape_configs:
  - job_name: payments-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [payments]
        selectors:
          - role: pod
            label: "app=checkout"
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
```

### 14.1. Server-side selection không phải authorization

`selectors.label: "app=checkout"` yêu cầu API trả subset Pods, nhưng Kubernetes RBAC thông thường **không** biến quyền `list pods` thành “chỉ list Pods có label app=checkout”. Nếu SA có `list pods` ở namespace, một workload dùng SA đó vẫn có thể đọc Pods khác qua API.

Muốn hard isolation, dùng namespaces/identities hoặc authorization policy đủ mạnh, không chỉ discovery selectors.

### 14.2. Nhiều selectors có thể tăng API load

Theo docs Prometheus, mỗi tổ hợp selectors khác nhau có thể ngăn informer/list-watch reuse giữa các scrape configs. Có khi hẹp hơn giúp giảm objects, nhưng quá nhiều combinations tạo thêm watchers. Cần đo số requests của API server và memory Prometheus, không mặc định “selectors luôn rẻ hơn relabel”.

### 14.3. resourceNames không giải quyết lọc theo labels

`resourceNames` trong RBAC thường không phù hợp LIST/WATCH nhiều Pods, trừ khi có tên cụ thể và fieldSelector hỗ trợ cho hoạt động đó. Nó không là cơ chế label-based allowlist thông dụng của Kubernetes SD.

## 15. Relabeling và cardinality không thay quyền API

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: payments
    action: keep
```

Đây là **target filter sau discovery**, không phải quy tắc RBAC. Nếu discovery watch mọi namespace, metadata có thể đã được đọc trước khi rule drop.

Thứ tự ưu tiên giảm tải/giảm quyền:

1. ServiceAccount riêng cho Prometheus.
2. Role/RoleBindings theo namespaced resources cần.
3. `namespaces.names`/`own_namespace` phù hợp.
4. `selectors` có kiểm chứng số lượng watches.
5. `relabel_configs` giữ đúng named port/annotations.
6. `metric_relabel_configs` chỉ lọc samples **sau scrape**, không thay đổi API discovery.

Đừng dùng `labelmap` để copy tất cả Pod annotations/labels vào time series. Những labels như Pod UID, build ID, raw URL hoặc request ID gây cardinality churn.

## 16. Phân biệt không có target với up=0

| Quan sát | Tầng lỗi nhiều khả năng | Hành động |
| --- | --- | --- |
| `pods is forbidden`, không discover targets | Kubernetes API RBAC | SA, namespace, resource/verb |
| SD metadata có, active targets rỗng | Relabel target drop | Status → Service Discovery |
| Active targets có nhưng `up=0` | Scrape HTTP/network/TLS/auth | Targets UI, scrape errors |
| `up=1` nhưng metric kỳ vọng vắng | Exporter/metric relabel | Exposition và metric names |
| `ServiceMonitor` tồn tại nhưng không có job | Operator selectors | CR selectors/namespaces |
| `endpointslices is forbidden` | Sai API group/RoleBinding | discovery.k8s.io permission |
| `role: node` có target nhưng kubelet 403 | Kubelet endpoint authorization | Không phải chỉ `nodes list` |
| Watch success nhưng targets tụt | Selector/metadata/ports | SD events/target labels |

### 16.1. Kiểm tra Prometheus UI

- **Status → Service Discovery:** thấy discovered targets, relabel drops.
- **Status → Targets:** active targets, last scrape và error text.
- **Status → Configuration:** confirm job `kubernetes_sd_configs` đã được nạp.
- Logs: tìm `Forbidden`, `Unauthorized`, `Failed to list/watch`.
- `/metrics` của Prometheus: giám sát Kubernetes SD, scrape và target counts; tên metrics cần kiểm tra theo binary version.

**`up=1` của một target đã discover không chứng minh RBAC cho toàn namespace đúng**; có thể một số watchers bị lỗi nhưng targets cached còn tạm scrape được.

## 17. HTTP 401 khác 403 ở Kubernetes API

### 17.1. Unauthorized (401)

```text
Unauthorized
the server has asked for the client to provide credentials
```

Nguyên nhân có thể: token không mount (`automountServiceAccountToken:false`), credential hết hạn/sai audience, kubeconfig mismatch, API endpoint/TLS vấn đề. Chỉ thêm RoleBinding **không** giúp nếu caller chưa được xác thực.

### 17.2. Forbidden (403)

```text
User "system:serviceaccount:monitoring:prometheus-sd"
cannot watch resource "endpointslices"
in API group "discovery.k8s.io"
in namespace "payments"
```

Caller đã được nhận diện nhưng bị từ chối **authorization**. Dùng chính resource, API group, verb và namespace trong lỗi để tạo rule hẹp.

### 17.3. HTTP 401/403 ở chính metrics target

Một application `https://checkout:8443/metrics` có thể trả 401/403 cho Prometheus scraper. Đây là authorization của **ứng dụng/kubelet target**, không nhất thiết là Kubernetes API server RBAC. Kiểm tra `authorization.credentials_file`, `tls_config` và policy ứng dụng thay vì cấp thêm `secrets list`.

## 18. Runbook kiểm tra Kubernetes API permissions

### Bước 1 — Nhận diện ServiceAccount runtime

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pod <prometheus-pod> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Nếu lỗi ghi identity `monitoring/default`, RBAC cho `monitoring/prometheus-sd` không tự giúp.

### Bước 2 — Lấy lỗi đúng context

Tìm `pods/endpointslices/nodes/namespaces`, `list/watch`, API group và namespace trong Prometheus logs. Không đề xuất `cluster-admin` khi log đã cho biết chỉ thiếu `list pods -n payments`.

### Bước 3 — Dùng kubectl auth can-i với impersonation

```bash
kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

**Chú ý:** người chạy `kubectl --as` phải có quyền impersonation; lỗi impersonation của operator không phải bằng chứng SA Prometheus thiếu quyền.

### Bước 4 — Đọc binding đã áp dụng

```bash
kubectl -n payments get role,rolebinding
kubectl -n payments describe rolebinding prometheus-pod-reader
```

Xem `subjects`, `roleRef` và namespace. Nếu dùng ClusterRole, kiểm tra role đã có nhưng phải có binding đúng identity/scope.

### Bước 5 — Test negative scope

```bash
kubectl auth can-i list pods -n inventory \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list secrets -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

Nếu thiết kế chỉ cho Pods ở payments, kỳ vọng `no`/`no` nếu không có binding khác. Kết quả `yes` là dấu hiệu cần review quyền dư.

### Bước 6 — Kiểm tra runtime discovery và scrape

- Config Prometheus đã nạp đúng namespaces/roles chưa?
- Error LIST/WATCH biến mất chưa?
- SD có targets trước relabel không?
- Targets sau relabel có port/path đúng?
- HTTP scrape trả 200 hay lỗi auth/TLS/NetworkPolicy?

## 19. Runbook riêng cho EndpointSlice migration

Nếu chuyển `role: endpoints` sang `role: endpointslice` rồi gặp:

```text
cannot list resource "endpointslices" in API group
"discovery.k8s.io" in namespace "payments"
```

thực hiện:

1. Xác minh generated job đã dùng `endpointslice`.
2. Xác minh ServiceAccount của **Pod Prometheus**, không phải Operator controller.
3. Cấp `endpointslices` `get/list/watch` ở **discovery.k8s.io** tại đúng namespaces.
4. Với metadata pod/service, đảm bảo `pods/services` read phù hợp.
5. Chạy `kubectl auth can-i` list/watch endpointslices đúng SA.
6. Kiểm tra actual EndpointSlice objects ở namespace và selectors.
7. Đối chiếu targets/`up` sau RBAC change.
8. Chỉ rút legacy Endpoints RBAC sau khi không còn job dùng nó.

Quyền `endpoints` thuộc core group **không tự thay thế** quyền `endpointslices` thuộc `discovery.k8s.io`. Nếu `can-i=yes` nhưng không có target, kiểm tra objects/ports/selector trước khi cấp quyền rộng.

## 20. Watch load và rate limiting lên API server

Ở cluster lớn, mỗi Prometheus replica, mỗi namespace/selector combination và mỗi enabled `attach_metadata` có thể tạo thêm API LIST/WATCH workload.

Giảm tải bằng:

- Namespaced scope thật sự cần thiết.
- Ít ServiceAccounts/RoleBindings đủ dùng, không unbounded cross-namespace discovery.
- Chọn EndpointSlice phù hợp architecture cho Service targets.
- Chỉ bật attach metadata được dùng.
- Tối ưu selectors có đo thực tế.
- Dùng recording rules/metric relabeling đúng chỗ để giảm TSDB cardinality.
- Theo dõi API server latency/429, Prometheus discovery sync/target count.

**Tăng RBAC lên `cluster-admin` không làm API server hết throttling/429.** Nếu đã được phép đọc, điều tra request volume và APIServer capacity.

## 21. Lab cô lập: ServiceAccount chỉ được đọc Pods của một namespace

Lab này minh họa **least-privilege RBAC** trên một cluster thử nghiệm kind/minikube hoặc staging được cấp quyền. Người học tạo một namespace riêng, một ServiceAccount, một Role, một RoleBinding và một Prometheus Pod chạy trong namespace đó.

**Không thực thi trong production, không thay RBAC của hệ thống đang phục vụ người dùng.** Các lệnh ở đây là hướng dẫn, Worker không chạy chúng trên cluster.

### 21.1. Mục tiêu nghiệm thu

1. SA có quyền `list/watch pods` trong `rbac-sd-lab`.
2. SA **không** có quyền `list secrets` cùng namespace.
3. SA **không** có quyền `list nodes` toàn cluster.
4. Prometheus chạy bằng đúng SA, `role: pod` discovery hoạt động.
5. Prometheus nhìn thấy Pod chính nó với named container port `metrics` và scrape `/metrics` thành công.
6. Thử đổi `role: endpointslice` nhưng chưa cấp quyền thì thấy denied, sau đó bổ sung đúng rule để thành công.
7. Không dùng `cluster-admin` hoặc ClusterRoleBinding trong lab Pod-only.

### 21.2. Tạo namespace riêng

```bash
kubectl create namespace rbac-sd-lab
```

Nếu namespace đã tồn tại, chọn tên lab khác và thay toàn bộ namespace trong YAML; không xóa namespace không phải của bạn. Kiểm tra kubeconfig context trước khi tạo:

```bash
kubectl config current-context
```

### 21.3. Tạo ServiceAccount, Role và RoleBinding

Lưu YAML dưới đây thành `lab-rbac.yaml` trên máy **người học**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prom-sd-lab
  namespace: rbac-sd-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-pod-reader
  namespace: rbac-sd-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pod-reader
  namespace: rbac-sd-lab
subjects:
  - kind: ServiceAccount
    name: prom-sd-lab
    namespace: rbac-sd-lab
roleRef:
  kind: Role
  name: prometheus-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Áp dụng vào **cluster lab**:

```bash
kubectl apply -f lab-rbac.yaml
```

Manifest không tạo quyền xem Secrets, Nodes, Service hoặc EndpointSlices.

### 21.4. Kiểm tra bằng impersonation

Dùng tài khoản admin/lab owner có quyền impersonate ServiceAccounts:

```bash
kubectl auth can-i list pods \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i watch pods \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i list secrets \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i list nodes \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab
```

Kỳ vọng:

| Kiểm tra | Kết quả nếu không có quyền khác |
| --- | --- |
| `list pods -n rbac-sd-lab` | `yes` |
| `watch pods -n rbac-sd-lab` | `yes` |
| `list secrets -n rbac-sd-lab` | `no` |
| `list nodes` | `no` |

Nếu `kubectl auth can-i` báo caller không được impersonate, **không** tự cấp `impersonate` rộng cho người dùng. Nhờ cluster admin kiểm tra hoặc dùng kiểm tra từ Pod được cấp phép.

### 21.5. ConfigMap Prometheus chỉ scrape Pod có nhãn app cụ thể

Tạo file `prometheus-lab.yml` trên máy người học:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: self-discovered-pod
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - rbac-sd-lab
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: prometheus-sd-lab
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Nạp file vào ConfigMap:

```bash
kubectl -n rbac-sd-lab create configmap prometheus-sd-config \
  --from-file=prometheus.yml=./prometheus-lab.yml
```

**Chú ý:** ConfigMap được tạo bởi **người triển khai có quyền**, không phải do SA của Prometheus tạo. Prometheus Pod chỉ đọc volume đã mount; `kubernetes_sd_configs` không yêu cầu quyền API `get configmaps`.

### 21.6. Deployment lab

Lưu thành `prometheus-sd-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-sd-lab
  namespace: rbac-sd-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-sd-lab
  template:
    metadata:
      labels:
        app: prometheus-sd-lab
    spec:
      serviceAccountName: prom-sd-lab
      automountServiceAccountToken: true
      securityContext:
        fsGroup: 65534
      containers:
        - name: prometheus
          image: prom/prometheus:v3.5.0
          imagePullPolicy: IfNotPresent
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
          ports:
            - name: metrics
              containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: data
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-sd-config
        - name: data
          emptyDir: {}
```

Mẫu dùng `emptyDir` vì không cần retention ngoài thời gian thực hành; **không dùng cho production**. Image tag `v3.5.0` dùng để minh họa một phiên bản có thật trong dòng v3; xác nhận registry/CPU architecture và chính sách image của cluster. Production cần volume lâu dài, requests/limits, readiness/liveness, security context, NetworkPolicy và version pin được quản lý.

Chạy trong lab:

```bash
kubectl apply -f prometheus-sd-lab.yaml
kubectl -n rbac-sd-lab rollout status deployment/prometheus-sd-lab
```

### 21.7. Kiểm tra workload đang dùng SA nào

```bash
kubectl -n rbac-sd-lab get deploy prometheus-sd-lab \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl -n rbac-sd-lab get pods -l app=prometheus-sd-lab
```

Kỳ vọng `prom-sd-lab` và Pod Ready. Nếu Pod CrashLoop, kiểm tra image pull, ConfigMap, file path và quyền ghi `/prometheus`; **đừng** cấp `cluster-admin` để chữa lỗi filesystem.

### 21.8. Query Prometheus qua localhost

Tạo port-forward từ terminal được phép:

```bash
kubectl -n rbac-sd-lab port-forward \
  deployment/prometheus-sd-lab 19090:9090
```

Terminal khác:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="self-discovered-pod"}'
```

Kỳ vọng có `up=1` cho Pod prometheus-sd-lab, vì Prometheus Kubernetes SD list/watch Pods, chọn Pod có label `app=prometheus-sd-lab` và port tên `metrics`, rồi scrape chính endpoint của nó.

Nếu query rỗng:

- Đã chờ một vài `scrape_interval` chưa?
- Pod template có `app` và named `metrics` port đúng không?
- Pod token được mount không, Prometheus logs có Forbidden không?
- RoleBinding subject đúng `prom-sd-lab`?
- Service Discovery UI có target rồi bị relabel drop không?

### 21.9. Kết quả có label namespace mà không cần get namespaces

```promql
up{job="self-discovered-pod",namespace="rbac-sd-lab"}
```

`namespace` được sao chép từ `__meta_kubernetes_namespace` của Pod object. **Không cần `list namespaces`** để biết tên namespace này; `attach_metadata.namespace:true` mới kéo thêm namespace labels/annotations và yêu cầu quyền cluster-scoped.

### 21.10. Thử phân biệt SD error và scrape error

Trong namespace lab riêng, bạn có thể:

- Tạm gỡ RoleBinding rồi kiểm tra logs Forbidden và watch reset, sau đó `kubectl apply -f lab-rbac.yaml` để khôi phục.
- Đổi `relabel_configs` thành regex không khớp để thấy target bị drop **dù RBAC vẫn đủ**.
- Đổi port sai để thấy active target hoặc scrape failed, **không đổi RBAC**.

Chỉ thực hiện thử nghiệm gây gián đoạn trong namespace lab không có người dùng khác, và ghi lại config trước/sau.

### 21.11. Dọn lab an toàn

Dừng port-forward và ghi nhận các resources đã tạo:

```bash
kubectl -n rbac-sd-lab get all,role,rolebinding,serviceaccount
```

**Không có lệnh xóa tự động** trong bài để tránh xóa nhầm. Chỉ xóa namespace khi xác minh chắc chắn đó là namespace test do bạn tạo, không chứa workloads/Secrets của người khác; thao tác xóa một namespace là phá hủy dữ liệu Kubernetes.

## 22. Lab nâng cao: từ Pod SD chuyển sang EndpointSlice

Dùng lại namespace `rbac-sd-lab` đã tạo trong lab. Mục tiêu: chứng minh **Role đọc Pods** không tự có quyền đọc EndpointSlices.

### 22.1. Kiểm tra trước khi thêm quyền

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab
```

Kỳ vọng `no` trong lab ban đầu.

### 22.2. Mở rộng Role (chỉ ở lab)

```yaml
# Thay rules của Role prometheus-pod-reader trong lab:
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Những dòng trên là snippet Role rules, không phải object hoàn chỉnh. Tích hợp vào `lab-rbac.yaml` rồi áp dụng lại bằng `kubectl apply -f`.

### 22.3. Tạo Service chọn Prometheus lab Pod

```yaml
apiVersion: v1
kind: Service
metadata:
  name: prometheus-sd-lab
  namespace: rbac-sd-lab
  labels:
    app: prometheus-sd-lab
spec:
  selector:
    app: prometheus-sd-lab
  ports:
    - name: metrics
      port: 9090
      targetPort: metrics
```

Kubernetes EndpointSlice controller sẽ tạo các EndpointSlice tương ứng nếu control plane hoạt động.

### 22.4. Job endpointslice

```yaml
scrape_configs:
  - job_name: endpointslice-self
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: ["rbac-sd-lab"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app]
        regex: prometheus-sd-lab
        action: keep
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
        action: keep
```

Mẫu giả định EndpointSlice có metadata Service và port name `metrics`, phù hợp khi controller Service/EndpointSlice vận hành. Khi đổi config qua ConfigMap, phải restart/reload lab Prometheus theo cơ chế được phép và bảo đảm Pod đang dùng config mới. Không áp rộng thay đổi này trong production.

### 22.5. Kết quả học tập

- `role: pod` có thể dùng `pods` read mà không có `endpointslices` read.
- `role: endpointslice` cần `endpointslices.discovery.k8s.io` read và thường `services/pods` để enrich target metadata.
- Nếu `kubectl auth can-i list endpoints` trả `no` mà endpointslices `yes`, không phải lỗi nếu job đã chuyển hẳn sang EndpointSlice.
- `promtool check config` hợp lệ không chứng minh target/RoleBinding thành công — phải xem runtime discovery.

## 23. Security review: đọc API objects vẫn là quyền nhạy cảm

### 23.1. Pod specs có thể chứa thông tin quan trọng

Pods metadata và specs cho biết service topology, container image versions, env vars ghi trực tiếp trong Pod specs, host paths, volumes, resource limits và nội dung annotations. Dù không có `list secrets`, quyền list Pods vẫn là quyền đọc operational data đáng bảo vệ.

### 23.2. Những quyền thường không cần cho Kubernetes SD

```yaml
# KHÔNG dùng làm ServiceAccount của Prometheus chỉ để discover targets.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Tránh `cluster-admin`, `secrets list`, `pods/exec`, `create pods`, `patch namespaces`, `escalate`, `bind`, `impersonate`. Các quyền này có thể gây privilege escalation hoặc lộ dữ liệu, không hỗ trợ mục tiêu list/watch Pods.

### 23.3. Node metadata vượt scope namespace

`nodes` là cluster-scoped và có thể cung cấp metadata về toàn cluster. Với Prometheus chỉ giám sát `payments` Pods, `attach_metadata.node:true` có thể không đáng mở rộng quyền.

### 23.4. Tách identities của từng thành phần

| Component | Identity nên quản lý riêng | Mục tiêu |
| --- | --- | --- |
| Prometheus runtime | `prometheus-sd` SA | Đọc API objects cho discovery |
| Prometheus Operator | Operator controller SA | Quản lý CRDs/Prometheus config/workloads |
| kube-state-metrics | Exporter SA | Đọc Kubernetes objects để expose metrics |
| Node Exporter | Agent/DaemoSet identity | Expose OS metrics, không mặc định cần Kubernetes API read |
| Grafana | Data source credentials | Query Prometheus API, không mặc định cần Kubernetes API SD |
| CI/CD/GitOps | Deploy identity | Apply RBAC/manifests theo review |

Không gộp tất cả quyền vào ServiceAccount `default`.

### 23.5. NetworkPolicy và API RBAC là hai lớp khác

- RoleBinding đủ nhưng API server NetworkPolicy/egress bị chặn → discovery vẫn thất bại.
- Network đến API server được phép nhưng caller không có `list pods` → HTTP 403.
- Target discovery thành công nhưng NetworkPolicy chặn PodIP `/metrics` → target `up=0`.
- Kubelet 403 hoặc application 401 không tự sửa bằng list/watch Pods.

### 23.6. Audit và rollback

Thay đổi RBAC nên đi qua GitOps/review, ghi lại subject/resource/verb/scope; trước khi rút quyền phải biết jobs/metadata nào đang sử dụng. Không xóa quyền `endpoints` nếu còn legacy discovery jobs, không bật ClusterRoleBinding rộng để che lỗi selector.

## 24. Một checklist vận hành khi mở rộng từ một sang nhiều namespaces

Giả sử team bắt đầu scrape `payments`, sau đó thêm `inventory` và `fulfillment`.

1. Cập nhật ServiceAccount nào chịu trách nhiệm discovery (không dùng default SA).
2. Cấp RoleBinding tương ứng ở **inventory** và **fulfillment** trước khi bật discovery.
3. Cập nhật `namespaces.names` trên job, không chỉ relabeling.
4. Nếu dùng Operator, kiểm tra ServiceMonitor namespace selection và **ServiceMonitor target namespace selection** riêng.
5. Xác minh EndpointSlices, Services/Pods, và named ports thật sự tồn tại.
6. Chạy can-i list/watch với identity Prometheus cho cả ba namespaces.
7. Check target count/cardinality trước/sau, không copy arbitrary labels vào metrics.
8. Cấu hình chỉ những labels cần thiết cho PromQL/recording rules/Grafana.
9. Giám sát API server LIST/WATCH load khi tăng scope.
10. Roll back namespace addition nếu ingest sample/series vượt capacity, giữ nguyên quyền tối thiểu cho namespaces còn hoạt động.

## 25. Bảng lỗi nhanh: vì sao Prometheus không thấy targets?

| Triệu chứng | Xác minh đầu tiên | Nguyên nhân có thể |
| --- | --- | --- |
| `pods is forbidden` | SA + RoleBinding ở đúng namespace | Thiếu `list/watch pods` |
| `endpointslices is forbidden` | discovery.k8s.io Role rules | Thiếu EndpointSlice RBAC |
| `nodes is forbidden` | ClusterRoleBinding | Nodes là cluster-scoped |
| `namespaces is forbidden` | `attach_metadata.namespace` | Thiếu Namespace read cluster-scoped |
| `replicasets is forbidden` | `attach_metadata.deployment` | Thiếu `replicasets.apps` |
| `jobs is forbidden` | `attach_metadata.job/cronjob` | Thiếu `jobs.batch` |
| `Unauthorized` | Token mount/rotation/CA | Chưa authenticate |
| `Forbidden` | resource/verb/namespace | RBAC denial |
| `ServiceMonitor` không được chọn | Prometheus CR selectors | Operator config selection |
| Job tồn tại nhưng 0 target | relabel/port/labels | Target dropped |
| Target `up=0` | scrape error/network | Target HTTP/TLS/NetworkPolicy |
| Target `up=1` nhưng không có ứng dụng metric | exporter/metric relabel | Exposition vấn đề |
| API server 429 | watchers/API throttling | Quá tải, không do RBAC thiếu |
| Một namespace có targets, namespace khác không | can-i từng namespace | RoleBinding thiếu |
| Node discovery OK, kubelet 403 | kubelet/auth proxy | Không phải `nodes list` |
| API server /metrics 403 | `nonResourceURLs: /metrics` | Khác Kubernetes SD |
| Secret access denied | Expected least privilege | Discovery thường không cần secret list |

## 26. Tóm lược ba cấp quyền cần quản lý

```text
1. Kubernetes API authentication
   ServiceAccount token / CA / kubeconfig
            ↓
2. Kubernetes RBAC authorization
   resource + API group + verb + namespace + binding
            ↓
3. HTTP scrape target authorization
   network policy + endpoint auth + TLS + exporter permissions
```

**Không dùng một cấp để sửa lỗi thuộc cấp khác.** Ví dụ role pod `list/watch` không sửa application `/metrics` 401; token hợp lệ không tự có quyền list Pods; và ServiceMonitor được Operator chọn không bảo đảm Pod Prometheus có quyền đọc EndpointSlices.

## 27. Các tình huống kiến trúc và quyết định RBAC

### 27.1. Trường hợp A: chỉ scrape Pods của checkout tại payments

Yêu cầu: một Prometheus chuyên dụng trong namespace `monitoring` chỉ theo dõi Pods `app=checkout` ở namespace `payments`.

Thiết kế:

- SA riêng `monitoring/prometheus-checkout`.
- Role `pods get/list/watch` tại `payments`.
- RoleBinding tại `payments` tham chiếu SA ở `monitoring`.
- `kubernetes_sd_configs.role: pod` và `namespaces.names: [payments]`.
- `selectors` chọn `app=checkout` nếu phù hợp; `relabel_configs` chọn đúng named port.
- **Không cần** `secrets`, `nodes`, `namespaces` hay ClusterRoleBinding.

Khi thiếu target, kiểm tra RBAC và selector, **không** nâng SA lên quyền toàn cluster.

### 27.2. Trường hợp B: Prometheus nền tảng theo dõi Services toàn cluster

Yêu cầu: Prometheus platform phải discover EndpointSlices và target service labels ở mọi namespace.

Thiết kế:

- SA riêng `monitoring/prometheus-platform`.
- ClusterRole `endpointslices.discovery.k8s.io`, `services`, `pods` read-only.
- ClusterRoleBinding cluster-wide vì yêu cầu all namespaces đã được đánh giá.
- Chỉ thêm `nodes`, `namespaces`, `replicasets`, `jobs` nếu thực sự bật metadata/options hoặc jobs cần.
- Đặt target labels cardinality budget, sample limit và monitoring API-server watchers.
- Nếu dùng Operator, phân biệt permissions của controller với runtime Prometheus.

### 27.3. Trường hợp C: chỉ cần Pod labels và node name

Pod SD thường có meta label chỉ ra node name của Pod mà không cần bật toàn bộ Node metadata. Nếu bạn chỉ cần node name, kiểm tra các `__meta_kubernetes_pod_node_name` labels từ target discovery trước khi bật `attach_metadata.node:true`; đừng cấp quyền cluster-wide `nodes list/watch` khi chỉ cần một chuỗi tên node có sẵn từ Pod object.

### 27.4. Trường hợp D: lọc theo namespace label

Muốn chọn Pods ở namespaces gắn label `team=payments`, bạn có thể cần đọc Namespace object metadata hoặc một discovery/Operator selector ở cấp namespace.

Nếu bật `attach_metadata.namespace:true`, phải cấp `namespaces get/list/watch` ở cấp cluster. Nhưng việc thêm metadata **không** thay thế policy namespace authorization; SA vẫn cần quyền đọc Pods tương ứng. Cân nhắc mô hình namespace danh sách cố định nếu không muốn grant cluster-scoped namespaces.

### 27.5. Trường hợp E: app chạy ở khác cluster

Prometheus chạy ngoài Kubernetes có thể dùng `kubeconfig_file` hoặc cấu hình API endpoint/auth, tùy version và môi trường. Nhưng Kubernetes API RBAC vẫn gắn với **identity đã xác thực**; không thể dùng `--as` bằng local workstation mà giả định Prometheus ngoài cluster cũng dùng identity đó.

Khi dùng external kubeconfig/cert/token:

- Bảo vệ file credentials, không commit Git.
- Kết nối HTTPS kiểm tra API server certificate.
- Dùng credential ngắn hạn/rotation và permission scope hẹp.
- Xác minh `kubernetes_sd_configs` nhận đúng cluster/API address.
- Kiểm tra network/firewall reachability riêng.

## 28. Đánh giá compliance và least privilege

### 28.1. Trước khi thêm một RBAC rule, trả lời năm câu hỏi

1. **Ai** sẽ dùng quyền này? Identity `system:serviceaccount:<namespace>:<name>` nào?
2. **Đọc cái gì?** API group + resource cụ thể, ví dụ `endpointslices.discovery.k8s.io`?
3. **Ở đâu?** Một namespace, nhiều namespaces hay toàn cluster?
4. **Đọc bằng cách nào?** `get`, `list`, `watch` thực sự cần?
5. **Để phục vụ tính năng nào?** SD role hay `attach_metadata`/Operator controller/kubelet metrics?

Không có câu trả lời rõ thì chưa nên thêm ClusterRoleBinding.

### 28.2. Những dấu hiệu thiết kế quyền quá rộng

- `resources: ["*"]` hoặc `verbs: ["*"]` cho Prometheus SD.
- ServiceAccount `default` có `cluster-admin`.
- `list secrets` dù job chỉ `role: pod`.
- `nodes/proxy` được cấp chỉ vì muốn hiển thị node labels.
- `create/patch deployments` được cấp cho Prometheus runtime.
- ClusterRoleBinding được tạo khi chỉ giám sát một namespace.
- Quyền `namespaces get/list/watch` nhưng không có `attach_metadata.namespace` hay tính năng tương ứng.
- Không có chủ sở hữu cho remote clusters, ServiceAccounts và token rotation.

### 28.3. Quyền dư không phải chỉ vấn đề bảo mật

Quyền all-namespaces kết hợp config không giới hạn có thể khiến Prometheus discover quá nhiều targets, tăng series cardinality, API server LIST/WATCH load và memory. Least privilege còn giúp giảm blast radius khi cấu hình Prometheus bị sai hoặc token bị lộ.

### 28.4. Audit thay đổi

Giữ bản ghi:

- Git commit/PR sửa RBAC.
- ServiceAccount/Role/Binding trước và sau.
- Các namespaces được thêm/bớt.
- Prometheus jobs/ServiceMonitors cần resource.
- Kết quả `kubectl auth can-i` dương và âm.
- Target count/scrape health/API server load trước và sau.
- Rollback plan nếu metadata/targets bị mất.

## 29. Checklist triển khai thực tế

### 29.1. Đúng ServiceAccount và Token

- [ ] Pod Prometheus đang dùng SA chuyên dụng, không dùng default vì tiện.
- [ ] Namespace SA và tên SA đúng với `subjects` của binding.
- [ ] Projected ServiceAccount token được mount và refresh theo chính sách.
- [ ] `automountServiceAccountToken` phù hợp; không tạo static token vĩnh viễn.
- [ ] Client đang dùng đúng `api_server`/`kubeconfig_file` hoặc in-cluster config.
- [ ] TLS CA/hostname/API endpoint xác thực hợp lệ, không dùng insecure bỏ xác minh.

### 29.2. Quyền Kubernetes SD

- [ ] Chỉ dùng `get/list/watch` khi Prometheus chỉ cần discovery.
- [ ] `role: pod` có quyền `pods`.
- [ ] `role: service` có quyền `services`.
- [ ] `role: endpoints` có quyền `endpoints`, và các quyền Pod/Service cần cho metadata.
- [ ] `role: endpointslice` có quyền `endpointslices` đúng `discovery.k8s.io`.
- [ ] `role: node` có quyền `nodes` cluster-scoped khi cần.
- [ ] `role: ingress` có quyền `ingresses.networking.k8s.io`.
- [ ] `attach_metadata.node` được cấp `nodes` khi bật.
- [ ] `attach_metadata.namespace` được cấp `namespaces` khi bật.
- [ ] `attach_metadata.deployment` được cấp `replicasets.apps` khi bật.
- [ ] `attach_metadata.job/cronjob` được cấp `jobs.batch` khi bật.
- [ ] Không có read Secrets wildcard, create/update/delete/impersonate không phục vụ SD.

### 29.3. Phạm vi Namespaces và Bindings

- [ ] RoleBinding được tạo trong đúng **namespace mục tiêu**.
- [ ] ClusterRole + RoleBinding không bị nhầm thành cluster-wide grant.
- [ ] ClusterRoleBinding chỉ khi nhiệm vụ thật sự đòi cluster scope.
- [ ] `namespaces.names` hoặc `own_namespace` tương ứng với RBAC đã cấp.
- [ ] Nếu nhiều namespaces, SA được allow tại tất cả phạm vi cần.
- [ ] `selectors` giúp thu hẹp request; relabel chỉ chọn targets sau discovery.
- [ ] Không sao chép mọi `__meta_kubernetes_*` labels vào metrics làm tăng cardinality.

### 29.4. Prometheus Operator và runtime

- [ ] Nếu dùng Operator, biết SA của Operator khác SA của Prometheus runtime.
- [ ] `ServiceMonitor`/`PodMonitor` được chọn bởi đúng Prometheus CR selectors.
- [ ] Namespace chứa Monitor khác namespace chứa target có được xử lý đúng?
- [ ] EndpointSlice discovery được bật đúng Operator version khi dùng.
- [ ] Generated scrape config và ConfigMap/Secret mount đã được nạp.
- [ ] Quyền controller create/write không bị vô tình cấp cho runtime Prometheus.

### 29.5. Nghiệm thu trước khi thông báo hoàn thành

- [ ] `kubectl auth can-i list/watch` đúng resource, group, SA và namespace trả `yes`.
- [ ] Negative test `list secrets`/namespace không liên quan trả `no` nếu không có quyền khác.
- [ ] Logs không còn LIST/WATCH `Forbidden`/`Unauthorized`.
- [ ] Service Discovery hiển thị targets và meta labels đúng.
- [ ] Relabel giữ đúng target/port/scheme/metrics_path.
- [ ] Targets active, `up=1` với dữ liệu kỳ vọng.
- [ ] Target label cardinality và API-server watch load trong ngân sách.
- [ ] HTTP metrics endpoints được bảo vệ riêng bằng TLS/auth/NetworkPolicy nếu cần.
- [ ] Có owner và rollback plan cho RBAC/scrape config.

## 30. Bài tập suy luận có đáp án

**Câu 1.** Một Prometheus chạy SA `monitoring/prom-sd`, job `role: pod` chỉ đọc `payments`. Cần RBAC gì?

*Đáp án:* Namespaced Role `pods get/list/watch` ở `payments` và RoleBinding ở `payments` tham chiếu SA `monitoring/prom-sd`.

**Câu 2.** ClusterRole `pods get/list/watch` đã có nhưng không có binding. Prometheus có quyền chưa?

*Đáp án:* Chưa. Phải có RoleBinding hoặc ClusterRoleBinding gán role cho ServiceAccount.

**Câu 3.** ClusterRole được tham chiếu bởi RoleBinding ở `payments` cho quyền Pods phạm vi nào?

*Đáp án:* Chỉ `payments`, không tự toàn cluster.

**Câu 4.** Cấu hình `role: node` có thể cấp bằng RoleBinding ở `payments` không?

*Đáp án:* Không. `nodes` là cluster-scoped; cần ClusterRole và ClusterRoleBinding cho SA.

**Câu 5.** Pod SD đã có nhãn `__meta_kubernetes_namespace`, có cần list Namespace objects không?

*Đáp án:* Không chỉ để biết **tên namespace**. Cần Namespace read nếu bật `attach_metadata.namespace:true` để lấy labels/annotations của Namespace object.

**Câu 6.** Đổi `role: endpoints` sang `role: endpointslice` và gặp 403. Thêm quyền gì?

*Đáp án:* `get/list/watch` `endpointslices` trong API group `discovery.k8s.io` ở namespaces được watch; nếu cần service/pod metadata, cấp các quyền tương ứng.

**Câu 7.** `attach_metadata.deployment:true` theo docs Prometheus cần API resource nào?

*Đáp án:* `replicasets.apps` list/watch để suy owner Deployment của Pod.

**Câu 8.** `attach_metadata.cronjob:true` cần quyền nào?

*Đáp án:* `jobs.batch` list/watch theo Prometheus docs hiện hành.

**Câu 9.** Vì sao không cấp `secrets list` cho Prometheus chỉ để tìm Pod port?

*Đáp án:* Kubernetes SD role pod chỉ cần Pod API objects; Secrets chứa thông tin nhạy cảm và không cần cho discovery.

**Câu 10.** SA `monitoring/prom-sd` có RoleBinding ở `payments`, nhưng job dùng all-namespaces discovery. Có chắc hoạt động không?

*Đáp án:* Không. API all-namespace list/watch có thể bị deny; giới hạn `namespaces.names` hoặc cấp quyền đúng từng phạm vi khi thực sự cần.

**Câu 11.** `relabel_configs` chỉ giữ `namespace=payments`. Có làm quyền của SA bị giới hạn ở payments không?

*Đáp án:* Không. Relabel chỉ xử lý targets sau API discovery, RBAC không thay đổi.

**Câu 12.** Prometheus logs báo `Unauthorized`, nên thêm ClusterRoleBinding?

*Đáp án:* Trước tiên kiểm tra token/CA/authentication. ClusterRoleBinding không sửa credential không hợp lệ.

**Câu 13.** Prometheus logs báo `Forbidden` đối với `endpointslices`. Sửa ở đâu?

*Đáp án:* Subject SA/Role/RoleBinding và rule API group `discovery.k8s.io`, verb list/watch và namespace đúng.

**Câu 14.** `kubectl auth can-i --as=...` lỗi vì người dùng không được impersonate. Có nghĩa SA thiếu quyền không?

*Đáp án:* Không đủ kết luận. Đó là quyền của người kiểm tra; cần cluster admin hoặc cơ chế test dưới SA hợp lệ.

**Câu 15.** ServiceMonitor tồn tại nhưng job không xuất hiện. Chỉ thêm RBAC có giúp không?

*Đáp án:* Không chắc. Có thể Prometheus CR selector/namespace selector không chọn ServiceMonitor; cần kiểm tra Operator selection.

**Câu 16.** ServiceMonitor được chọn và job hiện diện, nhưng Kubernetes SD không list EndpointSlices. Khả năng cao?

*Đáp án:* SA **runtime Prometheus** thiếu quyền `discovery.k8s.io/endpointslices`, không phải do Operator controller SA.

**Câu 17.** Target đã được phát hiện, `up=0` vì TLS error. Cần mở `list secrets`?

*Đáp án:* Không mặc định. Sửa HTTP target TLS/CA/auth/NetworkPolicy theo scrape config.

**Câu 18.** SA list Nodes được nhưng scrape kubelet `/metrics` 403. Điều gì cần xem?

*Đáp án:* Kubelet/API proxy authorization, token, `nodes/metrics`/`nodes/proxy` nếu đường đó yêu cầu và network/TLS; `nodes list` chỉ discovery.

**Câu 19.** Vì sao role `endpointslice` có thể cần `pods` và `services`?

*Đáp án:* Prometheus thường join Pod/Service metadata và extra container ports vào discovered EndpointSlice targets.

**Câu 20.** Tại sao `apiGroups:[""]` không đủ cho `endpointslices`?

*Đáp án:* EndpointSlice thuộc group `discovery.k8s.io`, không thuộc core group.

**Câu 21.** Một namespace có 1000 Pods, nhưng user muốn scrape chỉ 10 Pods. Chỉ dùng `labelmap` có giảm API reads không?

*Đáp án:* Không. Dùng server-side selectors hoặc namespace scope có cân nhắc watch reuse; labelmap tạo labels, không giới hạn API discovery.

**Câu 22.** Khi nào dùng ClusterRoleBinding?

*Đáp án:* Khi thật sự cần cluster-scoped resources (Nodes/Namespaces) hoặc read namespaced resources trên toàn cluster, sau khi review least privilege.

**Câu 23.** Node name có thể nằm trong Pod metadata, có luôn cần `attach_metadata.node:true`?

*Đáp án:* Không. Nếu chỉ cần `__meta_kubernetes_pod_node_name` đã có, không cần Node object watch.

**Câu 24.** RBAC thiếu quyền `watch` nhưng `get/list` có. Discovery vẫn ổn định không?

*Đáp án:* Không thể dựa vào đó. Prometheus cần theo dõi events để cập nhật targets; cấp đúng `watch` theo scope và kiểm tra logs.

## 31. Câu hỏi phỏng vấn vận hành

**1.** Phân biệt `ServiceAccount`, `Role` và `RoleBinding` trong Kubernetes SD.

*Gợi ý:* SA là identity; Role định nghĩa permissions; RoleBinding cấp permissions trong namespace của binding.

**2.** Tại sao Prometheus cần `list/watch` thay vì chỉ `get pods`?

*Gợi ý:* Discovery cần snapshot targets và stream thay đổi Pod/Service IP, endpoints, rollout.

**3.** ClusterRoleBinding và RoleBinding khác nhau về phạm vi?

*Gợi ý:* RoleBinding namespaced; ClusterRoleBinding cluster-wide cho ClusterRole rules.

**4.** Khi nào PodMonitor/ServiceMonitor không xuất hiện trong generated Prometheus config dù RBAC đủ?

*Gợi ý:* Prometheus CR selectors/namespaceSelector, labels/namespaces.

**5.** Tại sao Kubernetes SD và HTTP scrape là hai lớp bảo mật khác nhau?

*Gợi ý:* Kubernetes API RBAC đọc metadata; target endpoint tự có TLS/auth/network policy.

**6.** Các tài nguyên bổ trợ của `attach_metadata.deployment/job/cronjob`?

*Gợi ý:* ReplicaSets hoặc Jobs API, không đoán từ tên tính năng.

**7.** Vì sao Endpoints và EndpointSlices cần hai RBAC rules khác API group?

*Gợi ý:* Core group vs `discovery.k8s.io`.

**8.** Tại sao `get/list/watch namespaces` là quyền cluster-scoped?

*Gợi ý:* Namespace object không nằm trong namespace khác.

**9.** Làm sao test least privilege, không chỉ chức năng?

*Gợi ý:* `kubectl auth can-i` cho phép quyền cần và từ chối quyền dư/namespace khác.

**10.** Nếu Kubernetes API server 429 và watch storm, nên tăng ClusterRoleBinding?

*Gợi ý:* Không. Giảm watches/selector cardinality, giới hạn scope và đo API server load.

**11.** Một Prometheus Pod được chạy bằng `default` SA dù đã tạo `prom-sd`. Sửa gì?

*Gợi ý:* Workload `serviceAccountName`/Operator CR, không cấp quyền cho default SA để chữa nhanh.

**12.** Vì sao RBAC cluster-wide có thể cần cho Node labels nhưng không nên bật tùy tiện?

*Gợi ý:* Quyền đọc metadata toàn cluster, security exposure và performance.

## 32. Tổng kết

- Kubernetes service discovery của Prometheus là quá trình **LIST/WATCH API objects** và theo dõi sự thay đổi để cập nhật targets.
- ServiceAccount là **identity**; RBAC Role/ClusterRole xác định **resource, API group, verb, scope**; binding thực sự cấp quyền cho identity.
- `RoleBinding` trong namespace `payments` có thể tham chiếu ServiceAccount ở `monitoring`; `ClusterRoleBinding` mới cấp cluster-wide cho ClusterRole.
- `role: pod/service/endpoints/endpointslice/node/ingress` tương ứng với các API resources khác nhau. **EndpointSlices thuộc `discovery.k8s.io`**, không phải core group.
- `attach_metadata.node/namespace/deployment/job/cronjob` có thể yêu cầu Node/Namespace/ReplicaSet/Job watches bổ sung; **không bật chỉ để lấy một nhãn có sẵn**.
- **RBAC cho runtime Prometheus khác RBAC của Prometheus Operator.** Monitor selectors và target discovery permissions cũng là hai bước khác nhau.
- `namespaces.names` và `selectors` thu hẹp client request scope, nhưng **không thay Kubernetes authorization policy**. Relabeling lọc targets sau discovery.
- Quyền `list pods` không tự cho phép scrape application `/metrics` qua TLS/auth, và `nodes list` không tự cấp kubelet metrics access.
- Phân biệt **401 authentication**, **403 authorization**, **target relabel drop**, **`up=0` scrape error** và **API throttling 429** trước khi sửa.
- Thiết kế **least privilege**: SA chuyên dụng, `get/list/watch` đúng API group, namespaced bindings khi có thể; không cấp Secrets read hoặc cluster-admin cho discovery thông thường.
- Nghiệm thu cần **can-i dương/âm, logs, SD targets, active target `up` và API server load**; không chỉ kiểm tra YAML hợp lệ.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration: Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): roles `pod`, `service`, `endpoints`, `endpointslice`, `node`, `ingress`, `namespaces`, `attach_metadata` và selectors.
- [Prometheus — Kubernetes example configuration](https://github.com/prometheus/prometheus/blob/main/documentation/examples/prometheus-kubernetes.yml): mẫu scrape configs và relabeling.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole, RoleBinding, ClusterRoleBinding, API groups, resources và verbs.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity, ServiceAccount token projection, `automountServiceAccountToken`, least privilege.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): SA username `system:serviceaccount:namespace:name`, tokens và client credentials.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization review, default deny và impersonation.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): kiểm tra quyền của ServiceAccount bằng `--as`.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): `discovery.k8s.io/v1`, Service endpoint representation.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): kiểm soát traffic tới API/metrics endpoints.
- [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/): RBAC của Prometheus server và phân biệt Operator/controller.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`/`PodMonitor` selectors, `serviceDiscoveryRole` và runtime settings.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor selection, generated config, EndpointSlice migration/RBAC.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): bảo vệ các metrics endpoints và credentials.
- [Prometheus — Relabeling/configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `relabel_configs` và `metric_relabel_configs`, không thay Kubernetes RBAC.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, cardinality/retention và samples.
