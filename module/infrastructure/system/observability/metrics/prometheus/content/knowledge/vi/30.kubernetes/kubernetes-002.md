# Prometheus Operator và tài nguyên Prometheus

## 1. Vì sao cần Prometheus Operator trên Kubernetes?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus đảm nhiệm chu trình thu thập metrics theo thời gian: service discovery, scrape, target/metric relabeling, TSDB, truy vấn PromQL, recording/alerting rules, tích hợp Grafana và xử lý các vấn đề hiệu năng/cardinality. Khi triển khai trên Kubernetes, các workload và endpoint thay đổi thường xuyên vì Pod được tạo/xóa, replica được scale, Service chuyển endpoint và node được thay thế.

Có thể tự viết một `Deployment` hoặc `StatefulSet` cùng file `prometheus.yml` để chạy Prometheus. Tuy nhiên cách vận hành thủ công làm phát sinh hàng loạt câu hỏi:

- Khi thêm một ứng dụng cần scrape, ai cập nhật `scrape_configs` và reload Prometheus?
- Khi đổi số replicas, tài nguyên CPU/RAM hoặc PVC, ai đảm bảo workload và cấu hình thực tế đồng bộ?
- Khi rollout khiến Pod được thay thế, metrics có còn trong ổ đĩa không?
- Làm sao tách phạm vi giám sát giữa các team/namespace mà không trao quyền sửa trực tiếp toàn bộ file cấu hình?
- Khi monitoring thay đổi theo GitOps, làm sao phát hiện và điều chỉnh sai lệch giữa trạng thái mong muốn với trạng thái đang chạy?

**Prometheus Operator** là một Kubernetes controller giúp triển khai và quản lý Prometheus theo mô hình khai báo. Thay vì tự chỉnh StatefulSet, Secret cấu hình và command-line flags mỗi lần thay đổi, người vận hành tạo tài nguyên Kubernetes loại **`Prometheus`** và những tài nguyên giám sát liên quan. Operator theo dõi chúng, sinh cấu hình và điều phối các đối tượng Kubernetes tương ứng.

Ví dụ, khai báo `spec.replicas: 2` cho một `Prometheus` custom resource không phải một lệnh chạy hai processes ngay trong YAML: nó là **trạng thái mong muốn** mà Operator sẽ đối chiếu với cluster và thực hiện các cập nhật cần thiết.

> **Trọng tâm bài học:** hiểu chính xác vòng đời **Prometheus custom resource (CR)** dưới sự quản lý của Prometheus Operator, bao gồm selector, namespace, StatefulSet, storage, cấu hình, bảo mật, nâng cấp và gỡ lỗi. Đây không phải hướng dẫn cài một chart cụ thể theo kiểu sao chép lệnh rồi tin rằng hệ thống đã production-ready.

### 1.1. Mục tiêu học tập

Sau bài trong chương **Kubernetes**, bạn có thể:

1. Phân biệt **Prometheus binary/server**, **Prometheus Operator controller**, **Prometheus CRD** và **Prometheus custom resource**.
2. Giải thích vòng lặp reconciliation từ `Prometheus.spec` đến StatefulSet, Pods, Secrets và cấu hình Prometheus.
3. Đọc và thiết kế một tài nguyên `Prometheus` với `replicas`, `resources`, `storage`, `retention`, `scrapeInterval` và `evaluationInterval`.
4. Hiểu quan hệ giữa `Prometheus`, `ServiceMonitor`, `PodMonitor`, `Probe`, `ScrapeConfig` và `PrometheusRule`.
5. Giải thích **hai tầng selector**: Prometheus chọn monitor nào, rồi monitor đó chọn Service/Pod nào; phân biệt *namespace selector của monitor* với *namespace selector của target*.
6. Tránh bẫy giữa **selector `null` và `{}`**, đồng thời không mặc định chart Helm nào cũng chọn monitor như nhau.
7. Xác minh cấu hình đã được Operator sinh, target thực sự `UP`, rule đã nạp, PVC đã bind và dữ liệu còn tồn tại sau restart.
8. Chẩn đoán lỗi RBAC, Service port, selector mismatch, Pod Pending, OOMKilled, full disk và thay đổi trực tiếp bị Operator ghi đè.
9. Áp dụng kiến thức để review một bản thay đổi GitOps/Helm và xây tiêu chí nghiệm thu có bằng chứng.

**Phạm vi áp dụng:** các manifest sử dụng API `monitoring.coreos.com/v1` của Prometheus Operator, với những ví dụ `namespace=monitoring` và `namespace=apps`. Tên đối tượng, StorageClass, version và labels đều là **ví dụ lab**; phải xác minh phiên bản CRD/Operator và quyền truy cập thực tế trước khi áp dụng cho production.

## 2. Bốn khái niệm phải phân biệt

| Khái niệm | Bản chất | Ví dụ | Ai xử lý |
| --- | --- | --- | --- |
| **Prometheus server** | Process chạy binary Prometheus, lưu TSDB và thực thi PromQL | Container `prometheus` trong Pod | Kubernetes chạy container; Prometheus tự thực thi |
| **Prometheus Operator** | Kubernetes controller giám sát custom resources và điều phối đối tượng | Deployment của Operator | Operator thực hiện reconciliation |
| **Prometheus CRD** | Định nghĩa API/schema cho loại tài nguyên `Prometheus` | `prometheuses.monitoring.coreos.com` | Kubernetes API server và cơ chế quản lý CRD |
| **Prometheus CR** | Một **instance** khai báo mong muốn theo CRD | `kind: Prometheus, metadata.name: observability` | Operator quan sát và triển khai |

### 2.1. CRD không phải một Prometheus instance

Việc cài CRD:

```text
prometheuses.monitoring.coreos.com
```

chỉ làm Kubernetes hiểu và lưu các đối tượng `kind: Prometheus`. Nó **không tự tạo một Pod Prometheus**. Muốn có workload, cần một Prometheus CR hợp lệ và **Operator đang chạy với quyền theo dõi/điều phối namespace chứa CR đó**.

### 2.2. CR không phải file `prometheus.yml`

Một CR có cấu trúc Kubernetes:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  replicas: 2
  scrapeInterval: 30s
```

Trong khi cấu hình Prometheus thuần có dạng:

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: application
    static_configs:
      - targets: ['app:8080']
```

**Không thể chép nguyên file `prometheus.yml` vào `spec` của CR rồi kỳ vọng Kubernetes chấp nhận.** Operator có schema riêng, chuyển các trường CR cùng ServiceMonitor/PodMonitor/PrometheusRule thành cấu hình thích hợp.

### 2.3. Operator không thay Prometheus engine

Operator không thực thi PromQL thay Prometheus, không giữ TSDB thay Prometheus và không tự tính rate hay alerts. Nó quản lý **vòng đời Kubernetes và cấu hình**. Các câu hỏi như “vì sao `rate()` sai”, “có bao nhiêu active series” hoặc “query vượt max samples” vẫn thuộc Prometheus engine/TSDB và biểu thức PromQL.

### 2.4. Operator khác kube-prometheus-stack

Một **Helm chart** như `kube-prometheus-stack` có thể đóng gói Operator, CRDs, Prometheus, Alertmanager, Grafana, node exporter, kube-state-metrics và một tập ServiceMonitor/PrometheusRule có sẵn. Nhưng:

- Prometheus Operator là **controller**.
- Helm là công cụ **đóng gói/phát hành manifest**.
- `Prometheus` custom resource là **đối tượng cấu hình có hiệu lực** được tạo ra trong cluster.
- Labels và selector defaults do Helm templates sinh ra có thể khác một file CR viết tay.

**Không sửa StatefulSet do Operator quản lý để thay cấu hình lâu dài**, và cũng không mặc định sửa Helm values đã đúng nếu chưa xác minh CR cuối cùng được render/apply.

## 3. Vòng lặp reconciliation: từ trạng thái mong muốn tới workload

Một hệ thống có:

```mermaid
flowchart TD
    G["Git / Helm / kubectl<br/>Prometheus CR"] --> API["Kubernetes API server"]
    API --> OP["Prometheus Operator<br/>watch + reconcile"]
    SM["ServiceMonitor / PodMonitor<br/>Probe / ScrapeConfig"] --> OP
    RULE["PrometheusRule"] --> OP
    OP --> STS["StatefulSet(s)<br/>theo shard"]
    OP --> SEC["Secret/Config<br/>Prometheus config"]
    OP --> SRV["Services / objects<br/>được quản lý"]
    STS --> POD["Prometheus Pod(s)<br/>với PVC"]
    SEC --> POD
    POD --> RL["Config reloader sidecar<br/>khi cấu hình thay đổi"]
    RL --> PROM["Prometheus server<br/>scrape, TSDB, PromQL, rules"]
```

**Lưu ý:** sơ đồ biểu diễn chức năng; các resource names, init containers/sidecars, services và cách controller triển khai phụ thuộc phiên bản/option. Theo API chính thức, Operator tạo **một StatefulSet cho mỗi shard** của Prometheus resource, mặc định một shard, và liên tục quản lý cấu hình scrape/rules cùng sidecar reload.

### 3.1. Các bước reconciliation

1. **Nhận khai báo:** API server lưu CR `Prometheus/observability` theo schema CRD đã cài.
2. **Quan sát:** Operator đang watch namespace/CR này nhận event hoặc resync.
3. **Tính trạng thái mong muốn:** từ `spec.replicas/shards/image/resources/storage`, cùng những ServiceMonitor/PodMonitor/Rule được chọn.
4. **Tạo/cập nhật Kubernetes workloads:** StatefulSet(s), Pods qua StatefulSet, Secrets/Config và các đối tượng liên quan.
5. **Cấu hình Prometheus:** Operator sinh Prometheus config và rule files, reloader kích hoạt reload khi thích hợp.
6. **Đánh giá thực tế:** nếu một đối tượng được quản lý không đúng theo spec, Operator có thể reconcile lại, tùy loại thay đổi và quyền.

Khi thay một trường như `spec.replicas: 1 → 2`, Operator không nhất thiết tạo một Deployment mới. Nó điều phối StatefulSet sao cho số Pods phù hợp với spec và shard topology.

### 3.2. Desired state không phải một lần chạy script

Mô hình Operator khác:

```text
kubectl edit statefulset ...
```

Sửa trực tiếp StatefulSet có thể tạm có tác dụng nhưng **bị Operator ghi đè** trong lần reconcile sau. Quy tắc vận hành:

> Khi muốn thay cấu hình Prometheus thuộc phạm vi Operator quản lý, hãy thay **Prometheus CR hoặc nguồn GitOps/Helm khai sinh CR đó**, không chỉnh Pod/StatefulSet bằng tay như nguồn chân lý.

Với một cluster dùng GitOps, sửa CR trực tiếp bằng `kubectl edit prometheus` cũng có thể bị Argo CD/Flux/Helm reconciliation ghi đè. Cần tìm **nguồn cấu hình ưu tiên**.

### 3.3. Ba mặt phẳng trạng thái cần so sánh

| Mặt phẳng | Dữ liệu cần kiểm tra | Ví dụ |
| --- | --- | --- |
| **Desired** | Nội dung CR mong muốn từ Git/Helm/manifest | `spec.replicas: 2`, `retention: 15d` |
| **Kubernetes actual** | StatefulSet, Pods, PVC, Service, Secret, conditions | StatefulSet 2/2? Pod Running? PVC Bound? |
| **Prometheus runtime** | Targets, config status, rule load, TSDB/API | Query `up` có data? Rule groups loaded? |

Một CR hợp lệ cú pháp **không chứng minh** source scrape đang UP. Một Pod Running **không chứng minh** Prometheus đã nạp đủ rules. Một target UP **không chứng minh** disk và retention sẽ đáp ứng SLO.

## 4. Tài nguyên `Prometheus`: manifest mẫu có giải thích

Ví dụ dưới đây dùng tên tài nguyên `Prometheus/observability` trong namespace `monitoring`. Nó nhằm minh họa **khung quản trị**, không phải manifest hoàn chỉnh cho production hoặc một Helm release bất kỳ.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
  labels:
    app.kubernetes.io/name: prometheus
spec:
  serviceAccountName: prometheus-observability

  replicas: 2
  shards: 1

  scrapeInterval: 30s
  scrapeTimeout: 10s
  evaluationInterval: 30s

  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled

  podMonitorSelector:
    matchLabels:
      monitoring-team: platform
  podMonitorNamespaceSelector:
    matchLabels:
      observability: enabled

  ruleSelector:
    matchLabels:
      monitoring-team: platform
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled

  externalLabels:
    cluster: test-east
    environment: lab

  resources:
    requests:
      cpu: 500m
      memory: 2Gi
    limits:
      memory: 4Gi

  retention: 15d
  retentionSize: 80GB

  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

**Điều kiện trước khi thử:** namespace `monitoring`, ServiceAccount và StorageClass `standard` phải thực sự tồn tại; các namespaces cần có label `observability=enabled` và các monitors/rules phải có label `monitoring-team=platform`. Các tên, quota CPU/RAM, dung lượng disk và retention chỉ là **giá trị mô phỏng**.

### 4.1. Hiểu từng nhóm trường trong spec

| Trường | Chức năng | Cảnh báo |
| --- | --- | --- |
| `serviceAccountName` | Danh tính Kubernetes của Prometheus Pods | SA/RBAC thiếu thì discovery có thể không hoạt động |
| `replicas` | Số Pod replicas **trên mỗi shard** | Hai replicas HA scrape cùng targets; không nhân đôi traffic thật |
| `shards` | Chia tập targets thành nhiều shards | Khác HA; tăng shards không tạo HA đầy đủ cho mỗi target |
| `scrapeInterval` | Chu kỳ scrape mặc định | Không thấp hơn khả năng exporter/backend đáp ứng |
| `scrapeTimeout` | Thời hạn scrape mặc định | Phải hợp lệ so với interval |
| `evaluationInterval` | Chu kỳ mặc định thực thi rules | Đủ gần SLO phát hiện và không làm quá tải |
| `serviceMonitorSelector` | Chọn **ServiceMonitor objects** bằng labels | `{}` khác `null`; selector label không đúng = không chọn monitor |
| `serviceMonitorNamespaceSelector` | Chọn **namespaces chứa ServiceMonitor objects** | Khác namespace chứa target Service |
| `podMonitorSelector` | Chọn **PodMonitor objects** | Không phải chọn Pod trực tiếp trong trường này |
| `podMonitorNamespaceSelector` | Namespaces chứa PodMonitor objects | RBAC vẫn cần có quyền discover targets |
| `ruleSelector`/`ruleNamespaceSelector` | Chọn PrometheusRule objects/namespaces | Rule không match sẽ không được nạp |
| `externalLabels` | Nhãn ngoài dùng khi giao tiếp các hệ thống khác | Giữ `cluster/replica` identity đúng khi remote write/Thanos |
| `resources` | Requests/limits của container Prometheus | Memory quá thấp dễ OOMKilled; không phải target sample limits |
| `retention` | Giới hạn thời gian lưu TSDB | Không phải bảo đảm cứng data luôn đủ 15 ngày |
| `retentionSize` | Giới hạn dung lượng retention theo TSDB | Không thay PVC capacity, cần headroom WAL/compaction |
| `storage.volumeClaimTemplate` | Mẫu PVC per Pod/replica | Nếu bỏ storage config, Operator có thể dùng `emptyDir` |

### 4.2. Một vài giới hạn và trách nhiệm

Manifest chưa mô tả:

- Quyền RBAC của Operator và ServiceAccount Prometheus.
- NetworkPolicy/TLS/auth cho scrape và truy vấn.
- Pod placement, tolerations, anti-affinity, PodDisruptionBudget và zone spread.
- Alertmanager endpoints, remote write config và Secret cho credentials.
- Tập ServiceMonitor/PodMonitor/PrometheusRule thật.
- Prometheus version/image, operator-compatibility matrix và upgrade/rollback.
- SLO, cardinality budget, cảnh báo đầy disk, backup và long-term strategy.

Đây đều là những thành phần phải được thiết kế cho production; **không suy rằng CR mẫu đã tạo monitoring hoàn chỉnh chỉ vì `kubectl apply` thành công**.

### 4.3. Verify API schema thay vì đoán field

Trên cluster có quyền read-only:

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl explain prometheus.spec
kubectl explain prometheus.spec.storage
kubectl explain prometheus.spec.serviceMonitorSelector
```

Tài liệu API reference là nguồn chung, còn CRD **đang được cài trong cluster** quyết định các fields/validation thực tế. Khi một field mới chưa có trong CRD cũ, Kubernetes có thể reject hoặc prune field theo schema/validation; đừng khẳng định patch đã có hiệu lực nếu chưa đọc lại CR.

## 5. Prometheus chọn monitor nào? Hai tầng selector và namespace

Đây là phần dễ gây lỗi **“ServiceMonitor đã apply nhưng Targets không thấy target”** nhất. Kubernetes/Operator thực hiện **hai bước chọn khác nhau**:

1. **Prometheus CR chọn những ServiceMonitor objects** bằng `spec.serviceMonitorSelector` và `spec.serviceMonitorNamespaceSelector`.
2. **Mỗi ServiceMonitor được chọn mới chọn các Kubernetes Services/endpoints** bằng `ServiceMonitor.spec.selector` và `ServiceMonitor.spec.namespaceSelector`.

```mermaid
flowchart TD
    PR["Prometheus CR<br/>namespace=monitoring"] --> SEL["Chọn ServiceMonitor objects<br/>labels + namespace labels"]
    SEL --> SM["ServiceMonitor CR<br/>namespace=apps"]
    SM --> SSEL["ServiceMonitor.spec.selector<br/>+ namespaceSelector"]
    SSEL --> SVC["Kubernetes Service<br/>namespace=apps, app=checkout"]
    SVC --> EPS["EndpointSlice/Endpoints<br/>Pod IP : named port"]
    EPS --> PROM["Prometheus scrape<br/>HTTP /metrics"]
```

Nếu bất kỳ tầng nào không match hoặc không có quyền Kubernetes discovery, target có thể **không xuất hiện** — không nhất thiết hiển thị `DOWN`.

### 5.1. Prometheus chọn ServiceMonitor bằng nhãn của object

Từ manifest mục 4:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
```

Điều này nghĩa là:

- ServiceMonitor **phải có nhãn metadata** `monitoring-team: platform`.
- Namespace **chứa ServiceMonitor object** phải có nhãn metadata `observability: enabled`.
- Không phải Pod hay Service cần nhãn `monitoring-team: platform`, trừ khi chính `ServiceMonitor.spec.selector` chọn như thế.
- Kubernetes namespace chứa **target Service** còn phụ thuộc `ServiceMonitor.spec.namespaceSelector`.

Ví dụ object cần match:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

Muốn Prometheus ở `monitoring` chọn ServiceMonitor nằm ở `apps`, bản thân **namespace `apps`** cần label `observability: enabled` theo cấu hình minh họa. Và ServiceMonitor phải được Operator nhìn thấy trong scope mà Operator được cấu hình watch.

### 5.2. ServiceMonitor chọn Service, không chọn Deployment

Giả sử ứng dụng có Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: apps
  labels:
    app: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: metrics
      port: 8080
      targetPort: metrics
```

ServiceMonitor:

```yaml
spec:
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
```

**Tầng chọn:**

1. `ServiceMonitor.spec.selector.matchLabels.app` match **nhãn của Service object**, không phải nhãn Deployment.
2. `Service.spec.selector.app` chọn **Pod labels** để tạo EndpointSlices/Endpoints.
3. `ServiceMonitor.spec.endpoints[].port` phải trỏ tới **tên port của Service** `metrics`, không phải số port container bất kỳ.
4. Kubernetes và Prometheus discovery xác định các địa chỉ Pod endpoint để scrape.

Nếu Pod mở container port 8080 nhưng Service đặt tên port là `http-metrics`, ServiceMonitor dùng `port: metrics` sẽ không tìm đúng port, dù mọi Pod đều Running.

### 5.3. Ba namespace cần phân biệt

| Namespace | Chứa gì? | Selector liên quan |
| --- | --- | --- |
| `monitoring` | Prometheus CR và Prometheus Pods | `metadata.namespace` của Prometheus |
| `apps` | ServiceMonitor object | `Prometheus.spec.serviceMonitorNamespaceSelector` |
| `apps` hoặc namespace khác | Kubernetes Service/Pod được scrape | `ServiceMonitor.spec.namespaceSelector` |

Trong ví dụ cả monitor object và Service đều ở `apps`, nhưng **không bắt buộc** cùng namespace: một ServiceMonitor trong `monitoring` có thể chọn Services ở `apps` khi cấu hình namespace selector và RBAC phù hợp.

### 5.4. `null` và `{}` là hai hành vi khác nhau

Trong API Prometheus Operator hiện hành:

| Trường | `null`/không khai báo | `{}` (selector rỗng) | Selector cụ thể |
| --- | --- | --- | --- |
| `serviceMonitorSelector` | Không match ServiceMonitor objects theo selector đó | Match **mọi** ServiceMonitor trong namespaces được phép | Match labels khai báo |
| `serviceMonitorNamespaceSelector` | Chỉ namespace của Prometheus CR | Match **mọi namespace** | Match namespaces theo labels |
| `podMonitorSelector` | Không match PodMonitor objects theo selector đó | Match mọi PodMonitor trong namespaces được phép | Match object labels |
| `podMonitorNamespaceSelector` | Chỉ namespace của Prometheus CR | Match mọi namespace | Match namespace labels |
| `ruleSelector` | Không chọn PrometheusRule objects theo selector đó | Match mọi PrometheusRule trong namespaces được phép | Match object labels |
| `ruleNamespaceSelector` | Chỉ namespace của Prometheus CR | Match mọi namespace | Match namespace labels |

**Trường hợp đặc biệt:** nếu **tất cả** `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector` và `scrapeConfigSelector` đều `null`, CR có thể vào **chế độ cấu hình Prometheus unmanaged**, trong đó người dùng chịu trách nhiệm cung cấp config Secret thô. Cách làm này **đã bị deprecated** trong API hiện hành; không nên dùng tình cờ bằng cách xóa hết selectors. Muốn Operator quản lý config bình thường, khai báo selector phù hợp và dùng những cơ chế bổ sung được hỗ trợ khi cần.

Không suy từ mô tả “nil selects none” rằng **toàn bộ trường hợp all-nil** chỉ tạo một Prometheus tự động với không có targets: nó liên quan đến chế độ unmanaged đã nêu.

### 5.5. Helm chart có thể thay đổi kết quả cuối

Khi dùng `kube-prometheus-stack`, một Helm values key như:

```yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
```

có thể được chart template diễn giải cùng các cờ/giá trị chọn label của release, chẳng hạn chế độ “nil uses Helm values” ở một số chart versions. Vì vậy:

1. Đọc phiên bản chart và values thực tế.
2. Kiểm tra **Prometheus CR đã được render** và lưu trong Kubernetes, không chỉ một snippet Helm values.
3. Kiểm tra nhãn của ServiceMonitor và namespace.
4. Không đánh đồng cú pháp `{}` trong Helm values với kết quả CR cuối cùng nếu chart thay nó bằng một selector khác.

### 5.6. ServiceMonitor có nhưng không có target: phân loại ngay

| Tình trạng | Vấn đề có thể xảy ra |
| --- | --- |
| Không xuất hiện trong cấu hình Prometheus đã generate | Prometheus CR không chọn ServiceMonitor, selector namespace không match, Operator/RBAC |
| Có scrape job sinh ra nhưng target không xuất hiện | Service labels, namespaceSelector, Service port, EndpointSlice/Endpoints, discovery RBAC |
| Target xuất hiện nhưng `DOWN` | HTTP/network/TLS/auth/timeout/exporter trả lỗi |
| Target `UP` nhưng metric kỳ vọng rỗng | Exporter không xuất metric, `metricRelabelings`, PromQL selector, staleness |

Một Kubernetes object tên `ServiceMonitor` có mặt trong API server **không chứng minh** Operator đã chọn nó.

## 6. Các CRD liên quan tới Prometheus và nhiệm vụ của chúng

Operator quản lý nhiều custom resources, nhưng **không phải tất cả thay thế nhau**.

| Loại tài nguyên | Trả lời câu hỏi gì? | Có tạo Prometheus instance không? |
| --- | --- | --- |
| `Prometheus` | Chạy Prometheus ở đâu, với replicas/storage/limits/selectors nào? | **Có**, thông qua Operator |
| `ServiceMonitor` | Chọn Kubernetes Services và endpoints nào để scrape? | Không |
| `PodMonitor` | Chọn Pods nào và pod metrics endpoints nào để scrape? | Không |
| `Probe` | Thực hiện blackbox probing những target nào qua prober? | Không |
| `ScrapeConfig` | Khai báo scrape config qua CRD cho các trường hợp hỗ trợ? | Không |
| `PrometheusRule` | Định nghĩa recording/alerting rules nào? | Không |
| `Alertmanager` | Triển khai Alertmanager cluster như thế nào? | Tạo Alertmanager, **không** tạo Prometheus |
| `AlertmanagerConfig` | Định nghĩa routes/receivers/inhibition trong phạm vi được chọn? | Không |
| `PrometheusAgent` | Vận hành Prometheus Agent thiên về ingest/remote write? | Tạo agent workload, khác Prometheus server đầy đủ |
| `ThanosRuler` | Chạy rule evaluations sử dụng query endpoints khác? | Tạo Thanos Ruler, không tạo Prometheus |

Phạm vi CRD và một số fields thay đổi theo bản Operator/CRD đang cài. Trong bài, chúng ta tập trung vào **Prometheus CR** và quan hệ trực tiếp với monitor/rule objects.

### 6.1. ServiceMonitor và PodMonitor khác nhau

**ServiceMonitor** thường là lựa chọn đầu tiên nếu ứng dụng đã có một Kubernetes Service với port đặt tên rõ ràng. Nó giúp gắn monitoring vào lớp Service ổn định, còn endpoint Pods có thể thay đổi.

**PodMonitor** chọn Pods trực tiếp theo Pod labels và `podMetricsEndpoints`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-worker
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-worker
  podMetricsEndpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

`podMetricsEndpoints[].port` liên quan tới **tên port trong Pod/container** theo API của PodMonitor, không phải Service port. Nếu chọn cùng một Pod/endpoint qua cả ServiceMonitor và PodMonitor, có thể **scrape trùng** nếu không có ý định thiết kế rõ.

### 6.2. Probe khác scrape metrics thông thường

Một `Probe` CR thường liên kết với blackbox exporter để kiểm tra HTTP/TCP/ICMP/DNS theo khả năng prober. Nó không yêu cầu ứng dụng tự công bố Prometheus `/metrics` giống ServiceMonitor.

Ví dụ use case: HTTP availability của public endpoint, TLS certificate expiry, kiểm tra đường mạng từ vị trí Prometheus tới API gateway. Nếu `Probe` không được Prometheus CR chọn qua `probeSelector/probeNamespaceSelector`, tạo Probe object cũng không tự sinh target.

### 6.3. ScrapeConfig CRD và raw additionalScrapeConfigs

Ở những bản Operator hỗ trợ, `ScrapeConfig` CRD cho phép biểu diễn các kiểu scrape không thuận tiện qua ServiceMonitor/PodMonitor, với selector `scrapeConfigSelector` và `scrapeConfigNamespaceSelector` trong Prometheus CR.

`additionalScrapeConfigs` tham chiếu tới **Secret chứa các scrape jobs Prometheus thuần** để append vào config được Operator sinh. Nó hữu ích khi cần trường chưa có trong CRD, nhưng:

- Phải tuân đúng schema phiên bản Prometheus đang chạy.
- Có thể làm cấu hình bị reject sau upgrade.
- Có thể mở rộng targets ngoài những lựa chọn ServiceMonitor.
- Không thay thế quyền review/security của Prometheus owner.

**Đừng mặc định cấu hình raw sẽ tự được CRD validate đầy đủ.** Ưu tiên các CRDs được hỗ trợ và dùng additionalScrapeConfigs khi có lý do rõ, có kiểm thử/rollback.

## 7. PrometheusRule: gắn recording/alerting rules với Prometheus

Các rules không nằm trong `ServiceMonitor`. Chúng được định nghĩa bằng một `PrometheusRule` CR, rồi **Prometheus CR chọn** qua `ruleSelector` và `ruleNamespaceSelector`.

### 7.1. Một rule object minh họa

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  groups:
    - name: checkout-service
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                namespace="apps",
                service="checkout"
              }[5m])
            )
        - alert: CheckoutHigh5xxRatio
          expr: |
            (
              sum by (namespace, service) (
                rate(http_requests_total{
                  namespace="apps",
                  service="checkout",
                  code=~"5.."
                }[5m])
              )
              /
              sum by (namespace, service) (
                rate(http_requests_total{
                  namespace="apps",
                  service="checkout"
                }[5m])
              )
            ) > 0.05
          for: 10m
          labels:
            severity: warning
```

Đây là **nội dung lab** với metric/labels giả định; ngưỡng 5% và `for=10m` phải được thiết kế theo SLO thật. Nếu hệ thống không export 5xx counter series khi chưa có lỗi, cần xử lý vắng series để tránh alert im lặng.

### 7.2. Rule không được chọn sẽ không được nạp

Nếu Prometheus CR:

```yaml
ruleSelector:
  matchLabels:
    monitoring-team: platform
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
```

thì `PrometheusRule/checkout-rules` trong `apps` cần nhãn `monitoring-team: platform` và **namespace `apps`** cần nhãn `observability: enabled`.

Nếu không match, API server vẫn lưu PrometheusRule object, nhưng Prometheus runtime **không có recording rule hoặc alert** tương ứng. Tạo một PrometheusRule object không đủ để nói đã bật alerting.

### 7.3. Rule evaluation và alert delivery là hai bước khác nhau

Prometheus engine đánh giá rules; khi alert firing, Prometheus gửi alert tới các Alertmanager endpoints đã cấu hình. Các Alertmanager CR, AlertmanagerConfig, routing và receivers là **mặt phẳng riêng**.

Ví dụ tham chiếu Alertmanager trong Prometheus CR:

```yaml
spec:
  alerting:
    alertmanagers:
      - name: alertmanager-operated
        namespace: monitoring
        port: web
```

Đây là cấu hình minh họa: tên Service/port của Alertmanager phải tồn tại và match đúng trong cluster. Rule đã firing **không đồng nghĩa** notification đã đến người trực; còn cần kiểm tra Alertmanager targets, routing, credentials, silence và delivery.

### 7.4. Tối ưu rules và tránh quá tải

Một PrometheusRule có biểu thức đắt (regex chọn hàng triệu series, histogram query rất dài, join many-to-many) có thể khiến rule evaluation quá thời gian interval, phát sinh missed iterations hoặc trễ alerts. Operator **không tự tối ưu PromQL** chỉ vì rule được khai báo qua CRD.

Giữ nhất quán:

- Chọn metric scope đúng cluster/namespace/service.
- Tính `rate()` trên counter series trước khi aggregate.
- Không đưa nhãn động như `request_id` vào rule output.
- Kiểm tra Prometheus rule evaluation metrics, errors và `rule_group_iterations_missed_total`.
- Không làm alert P0 phụ thuộc duy nhất vào một recording rule/nguồn context đang thường xuyên mất dữ liệu.

## 8. RBAC và ServiceAccount: ai được xem tài nguyên nào?

Prometheus Operator thường có **ít nhất hai danh tính cần phân biệt**:

1. **Operator ServiceAccount:** quyền get/list/watch custom resources và tạo/cập nhật workload, Secrets/Config và các Kubernetes objects mà controller quản lý.
2. **Prometheus Pod ServiceAccount:** quyền discover targets, đọc Services/Pods/EndpointSlices/Endpoints/Nodes và những Kubernetes API resources cần thiết cho các scrape jobs đã cấu hình.

Việc Operator chạy bình thường **không bảo đảm** Prometheus Pod có RBAC phù hợp để discover targets khác namespace.

### 8.1. Một ServiceAccount cho Prometheus Pod

Ví dụ Kubernetes object:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-observability
  namespace: monitoring
```

Prometheus CR tham chiếu:

```yaml
spec:
  serviceAccountName: prometheus-observability
```

Role/ClusterRole/RoleBinding tương ứng phải được provision bởi platform team theo phạm vi thực. **Đừng tự cho ServiceAccount này `cluster-admin` để chữa lỗi discovery.** Chỉ cấp `get/list/watch` cho đúng resources/namespaces cần scrape khi khả thi.

### 8.2. Quyền xem ServiceMonitor khác quyền xem target

Operator cần có quyền quan sát ServiceMonitor CR ở namespace `apps` để chọn object. Prometheus runtime cần quyền khám phá Kubernetes Services và endpoint Pods ở namespace chứa targets.

Ví dụ:

```text
Prometheus/observability: namespace=monitoring
ServiceMonitor/checkout-api: namespace=apps
Service/checkout-api: namespace=apps
Pod/checkout-xxx: namespace=apps
```

Có thể xảy ra:

- Operator đọc được ServiceMonitor và đã sinh scrape job.
- Prometheus Pod không có quyền list EndpointSlices/Pods ở `apps`.
- Kết quả: không discover được targets hoặc discovery báo lỗi API, dù CR và ServiceMonitor đều tồn tại.

Tùy Kubernetes version/Prometheus service discovery, permissions đối với `endpoints` và `endpointslices.discovery.k8s.io` có thể cần khác nhau. Kiểm tra chức năng đang sử dụng thay vì copy một ClusterRole từ nhiều năm trước.

### 8.3. Kiểm tra quyền không phá hệ thống

Để xem tài nguyên và danh tính:

```bash
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n monitoring get serviceaccount prometheus-observability
kubectl -n monitoring describe prometheus observability
```

Một người có quyền kiểm tra impersonation:

```bash
kubectl auth can-i list pods \
  -n apps \
  --as=system:serviceaccount:monitoring:prometheus-observability

kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n apps \
  --as=system:serviceaccount:monitoring:prometheus-observability
```

Kết quả `yes` cho một resource là **một bằng chứng về quyền**, không chứng minh toàn bộ target discovery hoạt động; phải xem Prometheus Targets/Service Discovery và logs. Phép `--as` có thể yêu cầu quyền impersonate mà người chạy lệnh không có; đừng coi lỗi Forbidden của lệnh kiểm tra là bằng chứng ServiceAccount Prometheus chắc chắn không có quyền.

### 8.4. Quyền không chỉ nằm ở RBAC

Các yếu tố khác cần cân nhắc:

- **NetworkPolicy:** Pod Prometheus có được kết nối tới target `PodIP:port` không?
- **TLS và authentication:** endpoint exporter yêu cầu token/mTLS hoặc bearer token?
- **Pod Security Admission/PSA:** securityContext, volumeMount, filesystem permissions có được phép?
- **Tenant boundary:** một namespace không nên vô tình tạo monitor scrape tất cả namespace khác.
- **Throttling:** Kubernetes API server request limits nếu Prometheus discover quá nhiều objects.

**Nguyên tắc:** chỉ vì `ServiceMonitor.spec.namespaceSelector.matchNames` trỏ sang `apps` không có nghĩa Kubernetes tự cấp quyền đọc Pod/Service ở `apps`.

## 9. StatefulSet, PVC, TSDB và retention

Prometheus là stateful workload: TSDB có **WAL, Head và các persistent blocks**. Vì thế trong production, trạng thái dữ liệu và dung lượng lưu trữ cần được thiết kế khác một Pod stateless thông thường.

### 9.1. StatefulSet đem lại gì?

Theo API reference Prometheus Operator, mỗi `Prometheus` CR tạo **một StatefulSet trên mỗi shard**. Một StatefulSet quản lý Pods có danh tính ổn định theo ordinal và cơ chế tạo PVC từ `volumeClaimTemplate`.

Ví dụ với:

```yaml
spec:
  shards: 1
  replicas: 2
```

sẽ có **hai Prometheus Pods trong một shard** theo trạng thái mong muốn (trừ khi bị pending/reconcile lỗi). Tên thực tế phụ thuộc Operator/release, thường thể hiện Prometheus name và ordinal.

### 9.2. PVC tạo ra từ volumeClaimTemplate

Một cấu hình:

```yaml
spec:
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

Khi StatefulSet tạo Pod cho replica A và replica B, **mỗi Pod cần vùng lưu trữ TSDB riêng**. Không cho hai Prometheus processes ghi chung một data directory với kỳ vọng “nó giống shared database” — có nguy cơ hỏng dữ liệu và lock contention.

Với hai replicas, 100Gi trong template thường có nghĩa **mỗi replica yêu cầu một PVC 100Gi**, không phải 100Gi tổng chia cho hai. StorageClass, PVC binding, zone topology, reclaim policy và provisioner ảnh hưởng khả năng tạo Pod.

### 9.3. Nếu không khai báo storage?

Theo StorageSpec của Operator, khi không có lựa chọn storage cụ thể, mặc định có thể dùng **`emptyDir`**. Điều này nghĩa là dữ liệu gắn với vòng đời Pod/volume tạm; khi Pod bị loại/được thay thế, dữ liệu local có nguy cơ mất.

Đừng chấp nhận:

```yaml
spec:
  retention: 30d
```

rồi mặc định hệ thống **giữ 30 ngày lịch sử** nếu dữ liệu đang nằm trên `emptyDir` có thể biến mất khi Pod được thay. Retention chỉ áp dụng lên data còn tồn tại; nó **không tạo persistence**.

### 9.4. Time retention và size retention

Ví dụ:

```yaml
spec:
  retention: 15d
  retentionSize: 80GB
```

Hệ thống có hai ràng buộc:

- Giữ các blocks còn trong khoảng thời gian phù hợp với `15d`, khi đủ điều kiện.
- Dọn blocks nếu cơ chế size retention cho thấy cần giới hạn disk usage khoảng `80GB` theo accounting TSDB.

**Không suy rằng `retentionSize: 80GB` là giới hạn byte cứng cho toàn PVC**. WAL/Head, snapshots, compaction temporary files và overhead filesystem có thể khiến disk thực tế cao hơn; retention thực thi theo blocks/chu kỳ, không phải xóa từng sample tức thời.

Nếu dung lượng hay rate ingest quá cao, dữ liệu có thể bị xóa **sớm hơn 15 ngày** vì size retention, còn free disk vẫn cần headroom. Ngược lại `retention: 15d` không bảo đảm có dữ liệu đủ 15 ngày nếu PVC bị mất hoặc scrape đã gián đoạn.

### 9.5. Ước lượng capacity trước khi chọn PVC

Một mô hình thô cho samples/giây:

```text
Active series = 500.000
Scrape interval = 30 giây
Samples/s ≈ 500.000 / 30 ≈ 16.667
Samples/day ≈ 16.667 × 86.400 ≈ 1,44 tỷ
```

Storage thực tế phụ thuộc nén TSDB, labels/index, WAL, cardinality churn, native histograms, exemplars, downsampling/remote write và compaction. Không dùng duy nhất phép nhân “số samples × 8 bytes” để dự báo PVC; cần đo sau một thời gian chạy thực tế.

Nếu cần 15 ngày retention, tính **theo dữ liệu ghi thật** trên một Prometheus replica, cộng headroom cho WAL/Head/compaction và tăng trưởng series. Với hai replicas, chi phí local storage **thường gần gấp hai** vì mỗi replica lưu một bản scrape HA, trừ khi topology có thiết kế khác.

### 9.6. PVC Bound không đồng nghĩa application healthy

Cần kiểm tra:

```bash
kubectl -n monitoring get pvc
kubectl -n monitoring get pods
kubectl -n monitoring get statefulsets
```

Các trạng thái:

| Hiện tượng | Nghi vấn |
| --- | --- |
| PVC Pending | StorageClass không tồn tại, quota, provisioner, topology/zone |
| Pod Pending | PVC chưa bind, thiếu CPU/RAM, node selectors/taints |
| Pod CrashLoopBackOff | Config invalid, permission, TSDB lock, disk errors, image/runtime |
| Pod OOMKilled | Memory limit thấp, Head cardinality cao, query load |
| Pod Running nhưng queries rỗng | Targets/rules bị selector loại, ingest chưa có, sai PromQL |
| PVC Bound nhưng disk gần đầy | Cardinality, retentionSize, WAL/blocks và compaction headroom |

**Không xóa PVC để “sửa Prometheus không khởi động” nếu chưa xác định data có cần giữ hay không.** Xóa claim có thể dẫn tới mất TSDB local, tùy reclaim policy và backup.

### 9.7. Khi đổi PVC size

Đổi yêu cầu storage của volumeClaimTemplate trong StatefulSet có thể bị Kubernetes từ chối hoặc không trực tiếp resize PVC hiện hữu, tùy storage/controller/version. Cách mở rộng an toàn thường liên quan tới:

- Kiểm tra StorageClass hỗ trợ `allowVolumeExpansion`.
- Đánh giá driver CSI, filesystem online/offline expansion và phân vùng.
- Quản lý từng PVC hiện hữu theo quy trình được hỗ trợ, có backup và rollback.
- Xem controller/Operator có chiến lược cụ thể nào cho chỉnh template và recreate StatefulSet.

**Không mặc định thay `spec.storage.volumeClaimTemplate.spec.resources.requests.storage` trên Prometheus CR là mọi PVC hiện hữu tự động được expand.** Việc migrate/local SSD/storage class còn phức tạp hơn resize.

## 10. Replicas, sharding và HA: những khái niệm khác nhau

Ba thuật ngữ cần tách biệt:

| Thuật ngữ | Tác dụng | Có gì không tự xảy ra? |
| --- | --- | --- |
| `replicas` | Chạy nhiều bản Prometheus cho mỗi shard để HA scrape | Không tự khử trùng lặp series khi sum queries từ nhiều replicas |
| `shards` | Chia targets để giảm tải scrape/ingest trên một Prometheus instance | Không tự tạo redundancy khi một shard mất |
| Thanos/Mimir/long-term query layer | Có thể cung cấp query hợp nhất và HA dedup theo cấu hình | Không tự có chỉ vì đặt `replicas: 2` |

### 10.1. Bảng ví dụ số Pods

Theo mô hình Operator **một StatefulSet cho mỗi shard**, với `replicas` là số replicas trên mỗi shard:

| Shards | Replicas/shard | Số Pod mong muốn | Điểm cần nhớ |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | Không có HA replica |
| 1 | 2 | 2 | Hai copies scrape cùng tập target |
| 2 | 1 | 2 | Hai phần targets, nhưng mỗi phần chưa có HA |
| 2 | 2 | 4 | Hai shards, mỗi shard có hai replicas |
| 3 | 2 | 6 | Tăng số Pods, PVC và tài nguyên đáng kể |

Đây là số Pods theo topology mong muốn, **không phải đảm bảo tất cả Running/Ready**, vì còn scheduling, quota và storage binding.

### 10.2. Tại sao tăng replicas có thể tăng ingest

Hai HA replicas thường scrape **cùng target set** độc lập. Nếu mỗi replica scrape 100.000 series mỗi 30 giây, toàn cụm có thể thực hiện hai lần requests/samples. Ưu điểm là redundancy nếu một replica hỏng; đổi lại chi phí CPU, network và local TSDB xấp xỉ tăng theo số replicas.

Do đó với `replicas: 2`:

- Grafana truy vấn một replica cụ thể có thể thấy số liệu bình thường.
- Một query layer thu thập **cả hai replicas** cần chính sách HA dedup để không double count.
- Một metric `up` riêng ở mỗi replica phản ánh scrape thành công/không thành công tại replica đó.
- Không đọc HA availability chỉ từ count Pods Running; cần kiểm tra queryability và scrape targets.

### 10.3. Sharding không tương đương replication

Khi `shards: 3`, Operator phân chia targets cho các shards theo thuật toán của phiên bản đang dùng. Một target thường được scrape bởi một shard và tất cả replicas thuộc shard đó, theo chính sách đã cấu hình.

Điều này giảm số series/ingest trên từng shard nhưng tạo yêu cầu về **query tổng hợp** nếu muốn xem dữ liệu của cả ba shards. Một query vào một Prometheus Pod thuộc một shard **không nhất thiết thấy mọi target của cả cụm**.

Khi thay số shards, phân bố targets có thể thay, gây chuyển nguồn series và những khoảng trống/tác động cache nếu không có kế hoạch. Không xem sharding như một toggle có thể bật/tắt không rủi ro.

### 10.4. HA Pod placement

Hai replicas trên cùng một node không phải HA trước node failure. Production nên xét:

- `podAntiAffinity` hoặc topology spread constraints.
- Zone distribution và node failure domains.
- PodDisruptionBudget và maintenance/drain strategy.
- PVC zone binding: một PVC đã gắn một zone có thể giới hạn việc relocate Pod sang zone khác.
- CPU/memory headroom để replica còn lại tiếp tục phục vụ queries/rules khi một bản mất.

**Không tin rằng `replicas: 2` tự bảo đảm availability qua mọi loại sự cố**. Nếu chung một node/zone/storage controller hoặc cùng Operator/config issue, cả hai vẫn có thể ngừng.

### 10.5. External labels và HA dedup

Prometheus Operator hỗ trợ các cơ chế gắn label để phân biệt Prometheus/replica, bên cạnh `spec.externalLabels` cho cluster/environment. Khi dữ liệu đi qua remote write/Thanos, cần xác minh actual labels và policy của backend để:

1. Hai replicas được nhận diện là cùng workload nhưng khác replica identity.
2. Hai clusters độc lập không bị gộp nhầm.
3. Các query aggregations không cộng HA copies như hai nguồn traffic.

Không xóa label replica một cách tùy tiện bằng relabeling trước khi đã biết ingest-time hay query-time dedup ở backend. Và không chia tổng metric cho 2 như biện pháp “dedup” lâu dài.

### 10.6. Hạn chế khi chạy recording/alerting rules trên HA replicas

Với `replicas: 2`, cả hai Prometheus có thể đánh giá cùng rule groups. Nếu cùng gửi alerts tới Alertmanager, **Alertmanager cần thực hiện dedup/grouping/routing** theo labels ổn định; các nhãn replica thêm sai chỗ có thể khiến alerts bị nhìn thành hai alerts khác nhau.

Với recording rules đẩy remote write, backend cũng cần HA dedup để tránh ingest hai bản ghi và làm sai query. **Không suy “Operator đã bật HA” nghĩa là toàn bộ rule outputs, Alertmanager notifications và remote storage đều tự dedup hoàn chỉnh.**

## 11. Operator sinh cấu hình Prometheus và reload như thế nào?

Prometheus server vẫn cần cấu hình tương đương `global`, `scrape_configs`, `rule_files`, `alerting` và remote write. Operator chuyển **mô hình tài nguyên Kubernetes** sang cấu hình thực sự mà process đọc.

### 11.1. Hai nguồn cấu hình phải được phân biệt

**Nguồn declarative:**

```text
Prometheus CR
+ selected ServiceMonitors
+ selected PodMonitors
+ selected Probes / ScrapeConfigs
+ selected PrometheusRules
+ referenced Secrets / ConfigMaps
```

**Kết quả ở runtime:**

```text
Generated configuration Secret
  → mounted into Prometheus Pod
  → config reloader
  → Prometheus runtime configuration
  → Targets / Rules / TSDB
```

Nếu bạn chỉ nhìn `ServiceMonitor.spec` mà không kiểm tra generated config và Prometheus runtime, rất dễ bỏ sót lỗi selector/RBAC.

### 11.2. Secret chứa cấu hình tự sinh

Trong triển khai Operator theo tài liệu chính thức, cấu hình Prometheus sinh ra thường nằm trong Secret:

```text
Namespace:  <namespace của Prometheus CR>
Name:       prometheus-<tên Prometheus CR>
Data key:   prometheus.yaml.gz
```

Ví dụ `Prometheus/observability` trong `monitoring` thường tương ứng Secret `prometheus-observability`.

Với môi trường Unix có `kubectl`, `base64` và `gzip`:

```bash
kubectl -n monitoring get secret prometheus-observability \
  -o jsonpath='{.data.prometheus\.yaml\.gz}' \
  | base64 --decode \
  | gunzip \
  | grep 'checkout-api'
```

Đây là **lệnh minh họa phục vụ kiểm chứng**, không nên in/log toàn bộ Secret nếu cấu hình chứa credentials/token. Trên Windows/PowerShell, pipeline giải mã và công cụ `base64/gunzip` có thể khác; chọn cách đọc an toàn phù hợp máy vận hành.

**Đừng sửa trực tiếp Secret sinh tự động** để thêm một job. Operator có thể ghi đè ở lần reconcile kế tiếp; nếu đi vào chế độ unmanaged cũ, các ràng buộc và trách nhiệm khác hẳn.

### 11.3. Reload không phải khởi động lại mọi lần

Khi thay ServiceMonitor hoặc PrometheusRule được chọn:

1. Operator sinh lại cấu hình/rule files.
2. Reloader sidecar phát hiện thay đổi và yêu cầu Prometheus nạp lại những phần có thể reload.
3. Prometheus cập nhật targets/rules khi cấu hình hợp lệ.

Tuy nhiên một số thay đổi về **PodSpec, image, resources, command-line flags, volumes** yêu cầu StatefulSet rollout và Pod restart. Không mặc định “mọi trường trong CR hot reload” hoặc “mọi thay đổi đều restart”.

Nếu cấu hình mới sai, Operator/webhook hoặc Prometheus có thể từ chối nó; target/rule runtime có thể không phản ánh bản mong muốn. Cần kiểm tra **events, Operator logs, config reloader logs và Prometheus status/config**.

### 11.4. Đối chiếu cấu hình đang chạy qua HTTP API

Khi đã có quyền tới Prometheus:

```http
GET /api/v1/status/config
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/status/flags
```

Ví dụ sau khi port-forward an toàn trong lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep checkout-api

curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

Với production, giữ API sau auth/TLS/private network, không public `/api/v1/status/config` hoặc config Secret tùy tiện.

### 11.5. Tại sao generated config là nguồn kiểm chứng tốt?

Ví dụ ServiceMonitor có tên `checkout-api` và metadata label đúng, nhưng không xuất hiện trong generated config:

- Prometheus CR selector có thể không match ServiceMonitor labels.
- Namespace label selector không match namespace chứa monitor.
- Operator watch scope hoặc RBAC không cho Operator đọc monitor.
- Monitor bị từ chối hoặc cấu hình không hợp lệ.
- Một thành phần GitOps đã thay CR sau khi bạn đọc bản khác.

Nếu generated config **có job** mà runtime target không xuất hiện, hãy chuyển sang tầng Kubernetes Service/Endpoint discovery, quyền Pod ServiceAccount, named ports và selectors; đừng tự kết luận Operator không nhìn thấy ServiceMonitor.

## 12. Configuration extensions, Secrets và ranh giới trách nhiệm

Không phải mọi lựa chọn Prometheus đều có thể đưa nguyên dạng vào CR. Operator cung cấp **các trường typed** và cơ chế tham chiếu cấu hình bí mật/bổ sung.

### 12.1. Các lựa chọn được mô hình hóa trực tiếp trong Prometheus CR

Tùy phiên bản Operator, các nhóm trường có thể gồm:

- `remoteWrite`, `remoteRead` và cấu hình credentials/TLS tương ứng.
- `alerting.alertmanagers` và các endpoint gửi alerts.
- `additionalScrapeConfigs` tham chiếu Secret để append scrape jobs.
- `secrets`/`configMaps` bổ sung những files được mount và truy cập đúng cách.
- `enableAdminAPI`, `externalURL`, `routePrefix`, `web` options, query limits và một số flags khác.
- `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector` và `scrapeConfigSelector`.

**Không tự suy field tên snake_case của Prometheus thành field trong Prometheus CR.** Ví dụ `global.scrape_interval` trong `prometheus.yml` tương ứng với `spec.scrapeInterval`, nhưng không phải option nào cũng có ánh xạ 1:1.

### 12.2. Remote write Secret và credentials

Ví dụ chỉ cấu trúc ý tưởng:

```yaml
spec:
  remoteWrite:
    - url: https://metrics.example.org/api/v1/push
      authorization:
        type: Bearer
        credentials:
          name: remote-write-token
          key: token
```

Field `authorization.credentials` là Kubernetes SecretKeySelector theo API Operator ở các bản hỗ trợ. Secret cần thuộc namespace thích hợp và đủ quyền để Prometheus Pod sử dụng. URL là **placeholder**, không phải destination thực.

Không lưu bearer token trực tiếp dưới dạng plaintext trong Git/Helm values; đừng đưa credential vào annotation hoặc log. Nếu backend dùng tenant header, cấu hình header/auth phải tuân policy nhà cung cấp và API Operator phiên bản đó.

### 12.3. additionalScrapeConfigs dùng trong trường hợp nào?

Giả sử phải scrape một endpoint không tiện mô hình hóa bằng ServiceMonitor/PodMonitor/ScrapeConfig CRD trên phiên bản đang dùng. Operator hỗ trợ tham chiếu Secret:

```yaml
spec:
  additionalScrapeConfigs:
    name: prometheus-extra-scrapes
    key: additional-scrape-configs.yaml
```

Secret key đó chứa **danh sách các `scrape_config` jobs theo format Prometheus gốc**:

```yaml
- job_name: external-receiver-metrics
  static_configs:
    - targets:
        - receiver-metrics.monitoring.svc:8080
```

Đây là **hai mảnh dữ liệu ở hai đối tượng khác nhau**, không phải đặt list này trực tiếp dưới CR `spec.additionalScrapeConfigs`. Operator append các jobs vào config đã sinh.

Rủi ro:

- Cấu hình không hợp lệ có thể ngăn Prometheus nạp config.
- Một job ngoài policy có thể scrape rất rộng, làm tăng cardinality và rủi ro bảo mật.
- Sau upgrade Prometheus, cú pháp cũ có thể không còn tương thích.
- Giá trị nhạy cảm phải được dẫn bằng Secret/file theo cơ chế đúng, không hard-code.

Ưu tiên ServiceMonitor/PodMonitor/ScrapeConfig CRD khi chúng bao phủ yêu cầu; dùng raw config khi đã review và có test/rollback.

### 12.4. Admin API phải được bảo vệ

Prometheus CR có field:

```yaml
spec:
  enableAdminAPI: false
```

Theo API chính thức, bật Admin API cho phép các thao tác **thay đổi dữ liệu**, gồm xóa series/shutdown và các endpoint quản trị khác. **Không bật chỉ vì muốn query, xem targets hoặc reload configuration.**

Nếu tổ chức thật sự cần Admin API, phải có authorization, network restriction, audit và quy trình change management riêng. Không dùng browser public ingress để expose Admin API với quyền rộng.

### 12.5. “Nội dung YAML hợp lệ” khác “cấu hình thực sự hiệu lực”

Một CR có thể pass Kubernetes validation nhưng tham chiếu Secret không tồn tại, version chưa hỗ trợ field, một ServiceMonitor không match hoặc một monitor tạo jobs chứa port sai. Vì vậy phải xác minh **ít nhất ba nơi**:

1. CR/Secret được Kubernetes lưu sau apply.
2. Operator đã tạo và nạp config mong muốn, không có lỗi reconcile.
3. Prometheus runtime nhận config, targets/rules phản ánh thay đổi và metrics xuất hiện.

## 13. Nâng cấp Operator/CRD/Prometheus và GitOps

Có **ba loại version không thể đánh đồng**:

- **Prometheus Operator version:** controller được triển khai.
- **CRD schema version:** tập custom resources/fields Kubernetes API server chấp nhận.
- **Prometheus server version/image:** binary thực thi PromQL/TSDB và các flags.

Một Helm chart version là **lớp đóng gói thứ tư**: nó có thể mang phiên bản Operator, CRDs và mặc định khác; không suy từ chart version rằng Prometheus server cùng số phiên bản.

### 13.1. Quy trình thay đổi một Prometheus CR an toàn

Với GitOps hoặc Helm:

1. **Xác định nguồn chân lý** của CR hiện tại: Git manifest, Helm release, Argo CD, Flux, hay quy trình khác.
2. Ghi **baseline**: version, replicas/shards, retention/PVC, active series, scrape duration, query duration, rule health.
3. Kiểm tra CRD/Operator/Prometheus compatibility và Kubernetes version hỗ trợ.
4. Render/diff manifest để hiểu **cái gì thật sự thay đổi**, đặc biệt selector/labels và storage.
5. Kiểm tra schema bằng `kubectl explain` hoặc dry-run phù hợp; thử trên staging có data/labels tương đương.
6. Rollout có kiểm soát, theo dõi StatefulSet revision, Pod readiness, config reload, target count và rule evaluation.
7. Đọc lại CR, runtime flags/config và so metrics với baseline.
8. Có **rollback plan**, nhất là khi thay image/TSDB version hoặc storage.

Không áp dụng lệnh `kubectl delete crd` hoặc gỡ Operator CRDs như cách “khởi động lại monitoring”: nó có thể xóa custom resources và ảnh hưởng data/workloads theo lifecycle.

### 13.2. CRD schema khác chart values

Helm values có thể chứa:

```yaml
prometheus:
  prometheusSpec:
    replicas: 2
```

Nhưng đối tượng Kubernetes thực phải là:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
spec:
  replicas: 2
```

Không viết trực tiếp `prometheus.prometheusSpec.replicas` vào Prometheus CR. Đây là đường trong Helm values, không phải field của API `monitoring.coreos.com/v1`.

### 13.3. Khi đổi image/version

Một Prometheus image mới có thể:

- Thay schema/behavior của flags.
- Thay semantics và cấu trúc dữ liệu TSDB.
- Hỗ trợ hoặc ngừng hỗ trợ tính năng experimental.
- Thay native histogram handling, query behavior hoặc HTTP API.
- Yêu cầu điều chỉnh rules/recording rule names hoặc security posture.

Cần theo **release notes và compatibility matrix**, backup dữ liệu quan trọng, kiểm thử PromQL/rules và có lộ trình rollback thực tế. Với TSDB format migrations, “đổi image cũ lại” không nhất thiết là rollback đơn giản hoặc luôn được hỗ trợ.

### 13.4. Không dùng paused như nút “an toàn tuyệt đối”

Một số version Operator có `spec.paused` để hạn chế hành động reconciliation; API reference lưu ý hành vi liên quan đối tượng bị xóa vẫn có thể tiếp diễn. Không sử dụng paused để thay thế backup hay freeze changes mà chưa đọc semantics của phiên bản cụ thể.

Quy trình thay đổi phải kiểm soát cả **GitOps, Helm, Operator và Kubernetes controllers**, vì chúng có thể cùng reconcile.

### 13.5. Cài đặt phụ thuộc Kubernetes version

Tài liệu cài Prometheus Operator ghi rằng các bản Operator mới có thể yêu cầu mức Kubernetes tối thiểu do **CRD schema/CEL validation**, khác với một bản Operator cũ. Nếu CRD upgrade thất bại do API server không hỗ trợ schema, việc deploy lại controller mới không giải quyết vấn đề.

Trước upgrade, kiểm tra:

```bash
kubectl version
kubectl get crd prometheuses.monitoring.coreos.com
kubectl -n monitoring get prometheus observability -o yaml
```

Đối chiếu version từ **cluster thực tế**, không dựa vào một Helm values snippet hoặc screenshot dashboard cũ.

## 14. Runbook: từ CR hợp lệ đến target thực sự UP

Khi “Prometheus Operator đã cài nhưng không thấy metrics”, nên đi từ **control plane đến data plane**, không đổi ngẫu nhiên selector, RBAC, port và limits cùng lúc.

```mermaid
flowchart TD
    A["Không thấy metric ở Prometheus"] --> B{"Prometheus CR tồn tại, Operator watch?"}
    B -->|Không| C["Kiểm tra CRD, Operator Deployment,<br/>namespace watch, RBAC, events"]
    B -->|Có| D{"StatefulSet/Pod/PVC healthy?"}
    D -->|Không| E["Kiểm tra scheduling, PVC,<br/>image, resources, logs"]
    D -->|Có| F{"ServiceMonitor nằm trong generated config?"}
    F -->|Không| G["Kiểm tra Prometheus object selector,<br/>monitor namespace labels, Operator logs"]
    F -->|Có| H{"Target xuất hiện trong /targets?"}
    H -->|Không| I["Kiểm tra Service labels, Service port,<br/>namespaceSelector, EndpointSlice, RBAC"]
    H -->|Có| J{"Target UP?"}
    J -->|Không| K["Kiểm tra Pod IP/port, exporter,<br/>network, TLS, auth, timeout"]
    J -->|Có| L{"Metric/query/rule đúng?"}
    L -->|Không| M["Kiểm tra metric relabeling,<br/>counter/rate, timestamps, ruleSelector"]
    L -->|Có| N["Kiểm tra Grafana datasource,<br/>query time range, dashboard variables"]
```

### 14.1. Lớp A — CRD và Operator controller

Các lệnh **read-only**:

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl get prometheus -A
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n monitoring describe prometheus observability
```

Kiểm tra Operator Deployment ở **namespace thực tế của Operator**, không mặc định nó luôn ở `monitoring`:

```bash
kubectl get deployments -A
```

Operator running nhưng CR không được reconcile có thể do controller watch namespaces bị giới hạn, RBAC không đủ hoặc CRD schema/validation không khớp phiên bản.

**Không kết luận** chỉ từ Pod Operator Running rằng một Prometheus CR cụ thể đã được xử lý.

### 14.2. Lớp B — StatefulSet, Pods và PVC

```bash
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

Để điều tra một Pod cụ thể, dùng tên thực tìm từ `get pods`:

```bash
kubectl -n monitoring describe pod <prometheus-pod-name>
kubectl -n monitoring logs <prometheus-pod-name> -c prometheus --tail=100
```

Tên container có thể khác tùy phiên bản/Operator. Quan sát readiness, OOMKilled, volume mount errors, network problems, image pull errors và Prometheus startup logs. Tránh dùng `kubectl delete pod` lặp lại để che nguyên nhân, đặc biệt khi PVC/TSDB gặp lỗi.

### 14.3. Lớp C — Monitor objects đã được chọn?

Kiểm tra:

```bash
kubectl get servicemonitors -A
kubectl get podmonitors -A
kubectl -n apps get servicemonitor checkout-api -o yaml
kubectl -n apps get namespace apps --show-labels
```

**Lưu ý:** `kubectl -n apps get namespace apps` vẫn là cluster-scoped resource, nhưng thêm `-n` không làm thay đổi bản chất; có thể viết đơn giản:

```bash
kubectl get namespace apps --show-labels
```

Đối chiếu:

1. Prometheus `serviceMonitorSelector` với **metadata.labels của ServiceMonitor**.
2. Prometheus `serviceMonitorNamespaceSelector` với **metadata.labels của namespace chứa ServiceMonitor**.
3. Operator watch scope và quyền đọc những CRDs trong namespace đó.

Nếu không khớp, **ServiceMonitor không được chọn**, dù Service/Pod bên ứng dụng có đầy đủ labels.

### 14.4. Lớp D — Monitor có nhưng target không được discover

```bash
kubectl -n apps get service checkout-api -o yaml
kubectl -n apps get endpointslice
kubectl -n apps get pods --show-labels
```

Kiểm tra:

- Service labels khớp `ServiceMonitor.spec.selector`.
- Namespace chứa Service nằm trong `ServiceMonitor.spec.namespaceSelector`.
- Port tên `metrics` có trên **Service.spec.ports[].name**; không nhầm container port.
- Service selector tìm đúng Pods có IP/ready endpoints.
- Prometheus ServiceAccount có quyền đọc Kubernetes discovery APIs cần thiết.

Nếu monitor có trong generated config mà `/targets` vẫn không có endpoints, **đừng lập tức thêm một ServiceMonitor khác**. Nó có thể tạo scrape jobs trùng mà không sửa vấn đề Service/EndpointSlice.

### 14.5. Lớp E — Target đã xuất hiện nhưng DOWN

Prometheus HTTP API:

```http
GET /api/v1/targets?state=active
```

Trường `lastError` và `scrapeUrl` thường cho biết:

| Thông báo/tình trạng | Hướng chẩn đoán |
| --- | --- |
| Connection refused | Pod không listen port, sai targetPort/servicePort, exporter crash |
| i/o timeout | NetworkPolicy, route/DNS, exporter slow, scrape timeout |
| HTTP 404 | Sai path `/metrics` hoặc URL rewrite |
| HTTP 401/403 | Authentication/authorization, secret/token |
| TLS verify error | CA, SAN/hostname, clock/cert expiry |
| Sample limit exceeded | Exporter cardinality, metricRelabelings/sample limit |
| Response decode/parser error | Format/OpenMetrics, Content-Type, exporter payload |

**Target DOWN không luôn là lỗi Operator.** Operator có thể tạo config đúng, nhưng data plane giữa Prometheus và exporter có vấn đề.

### 14.6. Lớp F — Target UP nhưng query không có dữ liệu

Kiểm tra PromQL từ đơn giản đến phức tạp:

```promql
up{namespace="apps"}
```

```promql
{__name__=~"http_requests_total|process_cpu_seconds_total",namespace="apps"}
```

```promql
rate(http_requests_total{namespace="apps"}[5m])
```

Nếu exporter chưa từng khởi tạo `http_requests_total` hoặc không gắn nhãn `namespace` theo cấu hình thực tế, query có thể rỗng dù `up=1`. Hãy xem metrics nguyên gốc từ endpoint, nhãn sau target relabeling và metric relabeling.

Một metric label có thể được đổi thành `exported_namespace` do conflict hoặc bị loại ở relabeling. Không thêm `or vector(0)` chỉ để dashboard có số 0 nếu dữ liệu thật sự vắng.

### 14.7. Lớp G — Rule object có nhưng rule runtime không có

```bash
kubectl -n apps get prometheusrule checkout-rules -o yaml
```

Kiểm tra `ruleSelector/ruleNamespaceSelector`. Sau đó kiểm tra:

```http
GET /api/v1/rules
GET /api/v1/alerts
```

Nếu rule có trong Prometheus nhưng đánh giá lỗi, xem expression, recording rule dependency, cardinality và query engine errors. Nếu rule firing nhưng không có notification, xem Alertmanager config/routing/tuyến mạng riêng.

### 14.8. Lớp H — Các sự kiện Operator và config reload

Khi thay CR nhưng workload/runtime không thay:

- Kiểm tra Operator logs và Kubernetes events có reconcile errors không.
- Kiểm tra generated config Secret và config reloader sidecar logs.
- So `/api/v1/status/config` và CR selector hiện hành.
- Kiểm tra GitOps/Helm có vừa ghi đè CR thủ công không.
- Kiểm tra Prometheus server version có hỗ trợ option đang khai báo không.

**Chỉ báo cuối cùng:** target/rule đúng trong Prometheus runtime và dữ liệu thực sự ingest/query được, không chỉ “kubectl apply succeeded”.

## 15. Tích hợp Grafana và tự giám sát Operator/Prometheus

Một Grafana data source sử dụng HTTP query API của **Prometheus server**, không phải URL của Operator controller. Operator không đóng vai trò PromQL gateway mặc định.

### 15.1. Chọn endpoint query

Ví dụ trong cluster có một Service do chart/operator triển khai để truy vấn Prometheus:

```text
http://prometheus-operated.monitoring.svc:9090
```

Tên Service và khả năng load balancing/replica access **phải xác minh** trong cluster thực tế; đây chỉ là ví dụ. Với `shards>1`, một endpoint tới một shard không trả toàn bộ metrics nếu không có query aggregation layer. Với HA, query vào một replica cụ thể có thể có gaps/lag khác replica còn lại.

Đối với lab, có thể dùng port-forward sau khi tìm đúng service:

```bash
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

Lệnh này mở cổng trên máy người chạy theo cơ chế kubectl, không phải expose public Internet; vẫn cần kiểm tra quyền và tránh để dashboards dùng port-forward làm endpoint production.

### 15.2. Một dashboard nền tảng tối thiểu

Nên có:

- **Scrape health:** target `up` theo job/namespace.
- **Prometheus resource:** process RSS, CPU, Go GC, query duration.
- **TSDB:** `prometheus_tsdb_head_series`, samples ingestion rate, WAL/retention/disk.
- **Recording/alerting:** evaluation duration, missed iterations, failures.
- **Kubernetes:** Pod restart count, PVC usage/Free space, StatefulSet available/ready replicas.
- **Operator:** reconciliation errors/logs, controller health và số CRs được quản lý.

Để xem TSDB Head cardinality:

```promql
prometheus_tsdb_head_series
```

Để xem CPU process (trên job scrape Prometheus runtime):

```promql
rate(process_cpu_seconds_total{job=~".*prometheus.*"}[5m])
```

Regex trên chỉ là **placeholder**: sử dụng label selectors thật từ môi trường, tránh match quá rộng và không suy `job` luôn chứa từ "prometheus".

### 15.3. Alert “Prometheus Pod không Ready” và “target scrape fail” khác nhau

Kubernetes `Pod Ready=0` có thể làm một replica biến mất, nhưng những replicas khác vẫn phục vụ queries. Trong khi đó một exporter target có `up=0` cho biết scrape không thành công — không nhất thiết Pod Prometheus hỏng.

Các alert nên tách:

1. **Prometheus workload availability:** Pod/StatefulSet thiếu replicas hoặc container restart liên tục.
2. **Target scrape availability:** job/namespace/instance theo kỳ vọng `up=0` hoặc target bị xóa khỏi discovery.
3. **Rule/query health:** evaluation failures, missed iterations, query timeouts và rule delivery.
4. **Storage capacity:** PVC gần đầy, TSDB retention ngắn hơn yêu cầu, WAL pressure.
5. **Operator/controller health:** reconcile failures hoặc Operator Deployment không Ready.

Đừng để chỉ một alert `up==0` đại diện cho toàn bộ monitoring platform.

### 15.4. Scrape Operator metrics

Operator thường có endpoint tự xuất metrics về reconciliation và runtime controller, nhưng tên Service/port và metrics phụ thuộc cách cài đặt. Khi monitor Operator chính nó, cần ServiceMonitor/PodMonitor được một Prometheus **thực sự chọn**.

Nếu Operator ngừng hoạt động, Prometheus Pods hiện có vẫn có thể tiếp tục scrape/query trong thời gian phù hợp; nhưng thay đổi CR/monitor/rule mới có thể **không được reconcile**. Do đó phải giám sát **cả Operator lẫn Prometheus runtime**.

### 15.5. SLO không chỉ là số Pod đang chạy

Một tình huống:

```text
Operator: Running
Prometheus StatefulSet: 2/2 Pods Ready
Prometheus query endpoint: HTTP 200
Targets của Checkout: 0
PrometheusRule Checkout: không được chọn
```

Hạ tầng Kubernetes nhìn có vẻ khỏe nhưng monitoring app **không hoạt động theo mục tiêu**. Kiểm tra completeness (expected targets/rules), độ mới samples và query correctness mới đủ để đánh giá.

## 16. Bài lab đối chứng: từ Prometheus CR tới metrics Checkout


**Mục tiêu:** trên một cluster hoặc namespace lab có Prometheus Operator đã được cài, xác minh từng tầng từ Prometheus CR, StatefulSet, PVC, ServiceMonitor và EndpointSlice cho tới target/rule trong Prometheus. Bài lab dùng **lệnh đọc là mặc định**; mọi thay đổi manifest chỉ thực hiện ở sandbox đã được cho phép, có bản sao cấu hình và kế hoạch rollback.

### 16.1. Điều kiện đầu vào

Giả định:

```text
Monitoring namespace:       monitoring
Application namespace:      apps
Prometheus CR:              observability
ServiceMonitor:             checkout-api
Application Service:        checkout-api
Named metrics port:         metrics
Expected service:           checkout-api
Expected metrics:           up, process_cpu_seconds_total
```

Đây là **tên giả định**, không khẳng định những đối tượng ấy tồn tại trong cluster người học. Trước khi lab:

1. Có quyền đọc namespaces, CRDs, Prometheus CR, ServiceMonitor/PodMonitor/PrometheusRule, Pods, Services và PVC.
2. Operator đã được cài và đang watch namespace được yêu cầu.
3. Nếu có ý định apply YAML, phải có **cluster/namespace thử nghiệm riêng** và quyền được platform owner phê duyệt.
4. Prometheus ServiceAccount có RBAC, StorageClass có thật và Pod có đủ quota CPU/RAM.
5. Không tạo token hoặc đưa kubeconfig/Secrets lên tài liệu hoặc ticket.
6. Không tạo thêm một Prometheus process trỏ vào cùng một data path của instance đang chạy.

Nếu không có hạ tầng lab, hãy hoàn thành các câu hỏi phân tích và ghi runtime results là **NOT TESTED**, không tự khai báo PASS.

### 16.2. Bước 1 — Kiểm tra đúng Kubernetes context

```bash
kubectl config current-context
kubectl get namespace monitoring
kubectl get namespace apps --show-labels
```

Ghi lại cluster context/namespace. Nếu context đang trỏ production khác với lab đã được cấp quyền, **không chạy apply/delete/patch**. Một namespace `monitoring` có thể tồn tại trong rất nhiều clusters.

### 16.3. Bước 2 — Kiểm tra CRDs và API schema

```bash
kubectl get crd prometheuses.monitoring.coreos.com
kubectl get crd servicemonitors.monitoring.coreos.com
kubectl get crd podmonitors.monitoring.coreos.com
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl explain prometheus.spec
```

**Đáp án mong đợi:** CRDs tồn tại; schema hiển thị các trường được cài. Nếu không thấy một field mới, không đoán là Operator sẽ hỗ trợ; phải đối chiếu CRD/Operator compatibility.

### 16.4. Bước 3 — Đọc Prometheus CR thực tế

```bash
kubectl -n monitoring get prometheus observability -o yaml
```

Ghi các trường:

```text
replicas, shards
scrapeInterval, evaluationInterval
serviceMonitorSelector, serviceMonitorNamespaceSelector
podMonitorSelector, podMonitorNamespaceSelector
ruleSelector, ruleNamespaceSelector
storage, resources, retention, retentionSize
```

So với hợp đồng lab. Nếu selector trong cluster thực khác ví dụ, phải đánh giá theo **giá trị đang có**, không sửa production cho khớp bài học.

### 16.5. Bước 4 — Kiểm tra namespace labels

```bash
kubectl get namespace apps --show-labels
```

Nếu CR có:

```yaml
serviceMonitorNamespaceSelector:
  matchLabels:
    observability: enabled
```

thì namespace chứa ServiceMonitor phải có label `observability=enabled`. **Không gắn nhãn này lên hàng loạt namespaces production**, vì có thể làm Prometheus bắt đầu chọn nhiều monitors ngoài ý muốn.

### 16.6. Bước 5 — Kiểm tra ServiceMonitor object

```bash
kubectl -n apps get servicemonitor checkout-api -o yaml
```

Đối chiếu:

- `metadata.labels.monitoring-team=platform` match Prometheus CR.
- `spec.namespaceSelector.matchNames` bao gồm namespace của target Service.
- `spec.selector.matchLabels.app=checkout-api` match **nhãn Service**, không chỉ Pod.
- `spec.endpoints[].port=metrics` match **tên cổng của Service**.
- `spec.endpoints[].path=/metrics` đúng với đường dẫn exporter.

Một ServiceMonitor hợp lệ cú pháp nhưng sai port name không có nghĩa Prometheus sẽ tự tìm container port.

### 16.7. Bước 6 — Kiểm tra Service và EndpointSlice

```bash
kubectl -n apps get service checkout-api -o yaml
kubectl -n apps get pods --show-labels
kubectl -n apps get endpointslices
```

So Service selector với Pod labels; Service port name với ServiceMonitor endpoint.port; targetPort với Pod container port; EndpointSlice có endpoint ready không. Nếu Service không có endpoints, tăng `scrape_timeout` không giúp.

### 16.8. Bước 7 — Kiểm tra StatefulSet, Pods và PVC

```bash
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

Với `replicas=2, shards=1`, kỳ vọng hai Pods được quản lý theo Prometheus CR, và với `volumeClaimTemplate` mỗi Pod có storage riêng. Không dùng số Pods toàn namespace nếu có nhiều Prometheus CR khác; tìm owner/labels đúng.

Nếu PVC Pending hoặc Pod OOMKilled, ghi nguyên nhân thay vì tiếp tục thử PromQL.

### 16.9. Bước 8 — Kiểm tra config tự sinh

Trong lab có quyền đọc Secret:

```bash
kubectl -n monitoring get secret prometheus-observability \
  -o jsonpath='{.data.prometheus\.yaml\.gz}' \
  | base64 --decode | gunzip | grep checkout-api
```

Đường dẫn và Secret name cần xác minh theo Operator/chart. Không in toàn bộ Secret ra log chia sẻ. Nếu không có `checkout-api` trong generated config, quay lại **selector chọn ServiceMonitor** và Operator logs; nếu job có nhưng không thấy target, sang tầng service discovery.

### 16.10. Bước 9 — Kiểm tra runtime Targets

Nếu Service Prometheus đúng tên trong lab:

```bash
kubectl -n monitoring port-forward svc/prometheus-operated 9090:9090
```

Trong terminal khác:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

Ghi URL, health, lastError. Nếu Service có tên khác, tìm đúng tên thay vì tạo public LoadBalancer. Không kết luận ServiceMonitor thiếu nếu target có mà DOWN: vấn đề có thể là network, TLS, exporter hoặc path.

### 16.11. Bước 10 — Kiểm tra metrics bằng PromQL

```promql
up
```

Sau khi xem labels thực tế, lọc scope phù hợp:

```promql
up{namespace="apps"}
```

```promql
rate(process_cpu_seconds_total{namespace="apps"}[5m])
```

Label `namespace` không mặc định xuất hiện trên mọi metric, và exporter có thể chưa tạo `process_cpu_seconds_total`; chỉ dùng query thứ hai khi có metric thật. `rate()` cần đủ mẫu trong cửa sổ thời gian. `up=1` không chứng minh **mọi** metric mong đợi đều được exporter cung cấp.

### 16.12. Bước 11 — Kiểm tra rules được chọn và nạp

```bash
kubectl -n apps get prometheusrule checkout-rules -o yaml
curl -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  | jq '.data.groups[] | {name, file}'
```

Nếu rule group `checkout-service` không tồn tại, kiểm tra `ruleSelector`, `ruleNamespaceSelector` và cấu hình đã generate. Nếu rule có nhưng không firing, điều kiện có thể chưa đủ; nếu firing nhưng không có notification, debug Alertmanager routing riêng.

### 16.13. Bước 12 — Ghi baseline tài nguyên và storage

Thu thập:

- CPU/RAM của Prometheus process và memory limits Pod.
- `prometheus_tsdb_head_series` và rate ingest.
- Dung lượng PVC thực đã sử dụng, WAL và TSDB blocks.
- Số replicas Ready và placement theo node/zone.
- `retention/retentionSize` và tốc độ tăng series.
- Số targets, target scrape duration và rule evaluation health.

**Không tuyên bố retention 15 ngày đã được kiểm chứng** chỉ vì Prometheus mới chạy 5 phút. Cần historical data đủ tuổi hoặc một quy trình thử nghiệm lưu trữ riêng.

### 16.14. Bước 13 — Phân tích một thay đổi sai selector

Trên một **bản sao manifest lab hoặc trên giấy**, đổi:

```yaml
serviceMonitorSelector:
  matchLabels:
    monitoring-team: other-team
```

trong khi ServiceMonitor giữ `monitoring-team: platform`.

Dự đoán:

1. CR vẫn có thể hợp lệ về schema.
2. ServiceMonitor của Checkout không còn được chọn.
3. Job tương ứng có thể biến mất khỏi generated config sau reconciliation.
4. Target Checkout không còn trong service discovery của Prometheus này.
5. Series đã có có thể trở nên **stale**, không có nghĩa giá trị chuyển về 0.
6. Prometheus Pods có thể vẫn Running/Ready dù monitor mất.

Không áp dụng lỗi có chủ đích vào production chỉ để học.

### 16.15. Bước 14 — Bảng ghi kết quả lab

| Kiểm tra | Bằng chứng | Trạng thái |
| --- | --- | --- |
| Kubernetes context đúng | Output context và namespace | PASS/FAIL |
| CRDs có | Danh sách CRDs và API explain | PASS/FAIL |
| Prometheus CR được reconcile | CR, events, StatefulSet | PASS/FAIL |
| PVC và Pods sẵn sàng | `Bound`, Ready replicas | PASS/FAIL |
| ServiceMonitor được chọn | Metadata/namespace selectors, generated config | PASS/FAIL |
| Service/endpoints đúng | Labels, port name, EndpointSlices | PASS/FAIL |
| Scrape target UP | HTTP `/targets` và `lastError` | PASS/FAIL |
| Metrics có samples | PromQL result và timestamp | PASS/FAIL |
| PrometheusRule được nạp | HTTP `/rules` | PASS/FAIL |
| Tài nguyên trong SLO | CPU/RAM/disk measurements | PASS/FAIL/NOT TESTED |
| Retention đủ tuổi | Historical dataset đủ tuổi | PASS/FAIL/NOT TESTED |
| HA failover phù hợp | Evidence qua replica/node failure lab | PASS/FAIL/NOT TESTED |

Bài lab đạt khi có **bằng chứng end-to-end** thay vì chỉ `kubectl apply succeeded`. Nếu không có cluster, ghi **NOT TESTED** cho runtime steps, không điền số liệu mô phỏng thành kết quả đo.


## 17. Case study: Prometheus Pods Ready nhưng Checkout không có metrics

Một đội triển khai `kube-prometheus-stack` để giám sát ứng dụng Checkout. Triệu chứng ban đầu:

```text
Operator Deployment: 1/1 Ready
Prometheus StatefulSet: 2/2 Ready
Prometheus UI: HTTP 200
Checkout App Pods: 4/4 Running
ServiceMonitor checkout-api: tồn tại namespace apps
Prometheus query: up{job="checkout-api"} = vector rỗng
```

Một đồng nghiệp đề xuất tăng `scrapeTimeout` từ 10s lên 60s và restart Prometheus. Chưa đủ cơ sở: **khi target hoàn toàn không được khám phá, timeout không phải vấn đề chính**.

### 17.1. Tầng đầu: Prometheus CR có chọn đúng ServiceMonitor?

Prometheus CR trong `monitoring`:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring-team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
```

ServiceMonitor trong `apps`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
```

Nhưng namespace `apps` có nhãn:

```text
team=checkout
environment=staging
# không có observability=enabled
```

Kết quả: ServiceMonitor có đúng **object label**, nhưng **namespace chứa ServiceMonitor không match namespace selector của Prometheus**. Operator không chọn monitor này để sinh scrape job. Vì vậy:

- Pods Prometheus vẫn Ready.
- ServiceMonitor object vẫn tồn tại trên Kubernetes API.
- Generated config không có scrape job Checkout.
- Query `up{job="checkout-api"}` có thể rỗng do chưa từng tạo target.
- Tăng timeout hoặc sửa exporter không giải quyết bước chọn object.

**Hướng sửa:** trong lab, platform owner quyết định gắn namespace label hoặc chỉnh policy selector theo phạm vi được phép. Không áp dụng label `observability=enabled` hàng loạt trên production; nó có thể kéo thêm ServiceMonitors không được review.

### 17.2. Tầng thứ hai: ServiceMonitor được chọn nhưng sai named port

Sau khi sửa scope chọn monitor, generated config chứa job Checkout. Tuy nhiên:

```text
ServiceMonitor.spec.endpoints[].port: metrics
Service.spec.ports[].name:            http-metrics
Pod containerPort name:               metrics
```

ServiceMonitor chọn **port name của Service**, nên giá trị `metrics` trong ServiceMonitor không khớp Service port `http-metrics`. Một cấu hình có thể đúng về Pod/container port mà vẫn sai ở tầng ServiceMonitor.

**Hướng sửa:** đồng bộ `ServiceMonitor.spec.endpoints[].port` với Service `spec.ports[].name`, rồi xem EndpointSlice/Targets. Không cần thay toàn bộ Prometheus CR hoặc restart Operator.

### 17.3. Tầng thứ ba: target xuất hiện nhưng HTTP 404

Sau khi port đúng, Prometheus phát hiện target và cố gọi:

```text
http://<pod-ip>:8080/metrics
```

Nhưng Checkout là Spring Boot có Actuator Prometheus endpoint:

```text
/actuator/prometheus
```

Target báo `DOWN` hoặc HTTP 404. Đây là lỗi **đường dẫn exporter** khi scrape, không phải lỗi discovery. ServiceMonitor cần:

```yaml
spec:
  endpoints:
    - port: http-metrics
      path: /actuator/prometheus
```

Đường dẫn thực tế có thể khác do `management.endpoints.web.base-path`, management port và Spring Boot configuration. Luôn xác minh từ application config/exporter, không mặc định mọi Spring app có `/metrics`.

### 17.4. Tầng thứ tư: target UP nhưng rule không xuất hiện

Sau khi sửa path, `up=1` và `scrape_samples_scraped` có samples. Team vẫn không thấy recording rule `service:http_requests:rate5m`.

Kiểm tra:

```yaml
# Prometheus CR
ruleSelector:
  matchLabels:
    monitoring-team: platform
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
```

PrometheusRule nằm trong namespace `apps`, nhưng metadata label là `team: checkout`, không phải `monitoring-team: platform`. Rule không được chọn. **Giải pháp** là sửa label/policy đúng chủ đích, rồi xác minh `/api/v1/rules` và PromQL recording rule; không tạo thêm scrape jobs.

### 17.5. Timeline có thể kiểm chứng

| Mốc | Trạng thái | Evidence |
| --- | --- | --- |
| T0 | Không match namespace monitor | Generated config thiếu checkout |
| T1 | Namespace được chọn | Generated config có scrape job |
| T2 | Service named port đúng | Targets có endpoint checkout |
| T3 | Endpoint path đúng | Target UP, scrape có samples |
| T4 | Rule labels/namespace đúng | Rule group có trong HTTP /rules |
| T5 | Grafana nhìn đúng query | Service/QPS dashboard có dữ liệu |

Các mốc là **mô phỏng**. Trong một sự cố thật, ghi timestamps, git commit, object resourceVersions, generated config diff, target status và rule evidence. Không điền những bước chưa kiểm tra thành PASS.

### 17.6. Biến thể Helm: values không phản ánh CR cuối cùng

Một team thấy trong Helm values:

```yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector: {}
```

và kết luận chắc chắn mọi ServiceMonitor sẽ được chọn. Nhưng tùy chart và cấu hình release, manifest render có thể chứa:

```yaml
serviceMonitorSelector:
  matchLabels:
    release: monitoring-stack
```

Nếu ServiceMonitor của team không có `release: monitoring-stack`, nó không được chọn. Trước khi thêm label theo suy đoán, hãy kiểm tra:

1. Phiên bản chart và values đang có.
2. Prometheus CR thực sự đã render trong API server.
3. ServiceMonitor metadata labels.
4. Namespace labels và Operator watch scope.
5. Generated Prometheus config và runtime targets.

**Kết luận case study:** một hệ thống Operator/Pods “xanh” không có nghĩa service metrics đã hoạt động. Phải xác minh riêng **object selection, endpoint discovery, HTTP scrape và rule selection**. Đây là lý do thiết kế runbook theo tầng hiệu quả hơn thay đổi một cờ timeout tùy tiện.


## 18. Bài tập vận dụng có đáp án

### Bài 1 — CRD có tạo Pod Prometheus ngay không?

Một admin chỉ cài `prometheuses.monitoring.coreos.com` CRD và thấy không có Prometheus Pods.

**Đáp án:** Bình thường. CRD chỉ định nghĩa **API/schema**. Cần một `kind: Prometheus` custom resource và Prometheus Operator controller hoạt động với quyền đúng thì mới điều phối workload.

### Bài 2 — Prometheus CR có giống prometheus.yml?

Một đồng nghiệp đặt `global.scrape_interval` trực tiếp vào `spec` của Prometheus CR.

**Đáp án:** Không đúng schema. Prometheus CR dùng trường camelCase như `spec.scrapeInterval`; Operator sinh Prometheus config tương ứng. Phải dùng `kubectl explain prometheus.spec`/API reference để biết field hợp lệ.

### Bài 3 — Vì sao sửa StatefulSet bằng tay không bền?

Một người thay container memory limit ở StatefulSet do Operator tạo. Hôm sau giá trị quay lại như cũ.

**Đáp án:** Operator **reconcile desired state** từ Prometheus CR, có thể ghi đè thay đổi trên managed StatefulSet. Nếu dùng GitOps/Helm, sửa cả source-of-truth của CR; không dùng `kubectl edit statefulset` làm bản cấu hình lâu dài.

### Bài 4 — Kubernetes Operator và Prometheus engine khác nhau thế nào?

Operator Pod Ready nhưng PromQL query `rate()` báo sai kiểu dữ liệu.

**Đáp án:** Operator quản lý resource/config, không thực thi PromQL. Lỗi query thuộc **Prometheus engine, metric type và expression semantics**. Kiểm tra runtime Prometheus, không phải tăng quyền Operator.

### Bài 5 — Prometheus chọn ServiceMonitor qua nhãn nào?

Prometheus:

```yaml
serviceMonitorSelector:
  matchLabels:
    monitoring-team: platform
```

ServiceMonitor có `metadata.labels.team=checkout`.

**Đáp án:** **Không match**. Tên field chọn **labels của ServiceMonitor object**; ServiceMonitor cần `monitoring-team=platform` hoặc policy selector phải được chỉnh đúng chủ đích. Service labels chưa xét ở bước này.

### Bài 6 — Namespace selector của Prometheus chọn gì?

Prometheus `serviceMonitorNamespaceSelector.matchLabels.observability=enabled`, ServiceMonitor ở `apps`, namespace `apps` thiếu label đó.

**Đáp án:** Không chọn ServiceMonitor dù object label match. Namespace selector ở **Prometheus CR** chọn **namespace chứa ServiceMonitor**, không phải namespace Service target (lớp thứ hai).

### Bài 7 — Namespace selector của ServiceMonitor khác ra sao?

ServiceMonitor nằm ở `monitoring` nhưng muốn scrape Service `checkout-api` ở `apps`.

**Đáp án:** `ServiceMonitor.spec.namespaceSelector` phải bao phủ `apps`, và `spec.selector` phải match nhãn **Service** ở `apps`. Đồng thời Prometheus CR phải chọn chính ServiceMonitor object ở `monitoring`.

### Bài 8 — `serviceMonitorSelector: {}` chọn gì?

Khi Prometheus CR có `serviceMonitorSelector: {}` và `serviceMonitorNamespaceSelector: {}`, ngữ nghĩa theo API là gì?

**Đáp án:** Selector object rỗng match **mọi ServiceMonitor objects**; namespace selector rỗng match **mọi namespaces** trong phạm vi Operator/RBAC. Đây có thể mở rất rộng scope, nên production thường cần selectors/namespace policy cụ thể.

### Bài 9 — Nếu tất cả monitor selectors là nil?

CR không khai báo `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector` và `scrapeConfigSelector`.

**Đáp án:** Trong API hiện hành, có trường hợp đặc biệt **unmanaged Prometheus configuration**, và người dùng chịu trách nhiệm Secret config thô; hành vi này đã **deprecated**. Không xem đó là một cách an toàn để “tự động chọn không monitor nào”, và không sử dụng khi chưa kiểm tra CRD/version.

### Bài 10 — Một ServiceMonitor chọn Deployment trực tiếp?

ServiceMonitor.spec.selector match label Deployment, nhưng Kubernetes Service không có label ấy.

**Đáp án:** Không đúng: **ServiceMonitor chọn Service object bằng Service labels**. Sau đó Service selector dẫn tới Pods/EndpointSlices. Sửa nhãn/selector tại đúng tầng.

### Bài 11 — Named port dùng loại nào?

Service có port name `http-metrics`, Pod có container port name `metrics`, ServiceMonitor dùng `port: metrics`.

**Đáp án:** ServiceMonitor `endpoints[].port` phải match **Service port name**, tức `http-metrics` ở ví dụ. PodMonitor `podMetricsEndpoints[].port` mới theo named port phía Pod.

### Bài 12 — CR hợp lệ nhưng target hoàn toàn không có

Prometheus Pods Ready và ServiceMonitor CR tồn tại, nhưng `/targets` không có job Checkout. Bước đầu kiểm tra gì?

**Đáp án:** Xem Prometheus CR monitor selectors/namespace selector và generated config. Nếu config thiếu job, điều tra chọn monitor/Operator; nếu config có job, kiểm tra Service labels, EndpointSlice và RBAC. Không tăng scrape timeout khi chưa có target.

### Bài 13 — Target đã có nhưng `DOWN` HTTP 404

ServiceMonitor đặt `path: /metrics`, Spring Boot exporter dùng `/actuator/prometheus`.

**Đáp án:** Sửa `spec.endpoints[].path` theo endpoint thật. Lỗi HTTP 404 là **scrape data-plane path**, không tự chứng minh Operator/controller sai.

### Bài 14 — Target UP nhưng HTTP counter rỗng

Exporter chỉ xuất `jvm_memory_used_bytes`, không xuất `http_requests_total`.

**Đáp án:** `up=1` xác nhận scrape thành công, không đảm bảo mọi metric mong đợi tồn tại. Kiểm tra exporter/instrumentation/metric relabeling và nhãn selector; không gán `or vector(0)` tùy ý để che missing data.

### Bài 15 — Quyền của Operator có thay Prometheus Pod RBAC?

Operator list được ServiceMonitor CR nhưng Prometheus Pod bị `Forbidden` khi list EndpointSlices ở `apps`.

**Đáp án:** Không. Operator và Prometheus Pod có **ServiceAccounts/phạm vi quyền khác nhau**. Cấp quyền discover cần thiết theo least privilege cho Prometheus runtime; không tự gán cluster-admin.

### Bài 16 — Rule object có nhưng rules API không thấy

PrometheusRule/checkout-rules đã apply, nhưng `/api/v1/rules` không có group Checkout.

**Đáp án:** Kiểm tra `ruleSelector` và `ruleNamespaceSelector` cùng object/namespace labels. Rule CR có trên API server không đồng nghĩa Prometheus CR đã chọn và reloader đã nạp nó.

### Bài 17 — Rule firing có bảo đảm gửi notification?

Prometheus `/api/v1/alerts` hiển thị alert firing, nhưng không ai nhận thông báo.

**Đáp án:** Chưa đủ. Prometheus phải gửi tới Alertmanager endpoint được cấu hình; Alertmanager routing/receivers, group/silence/inhibit, auth và network còn là các bước riêng. Operator không tự tạo đúng notification recipients cho mọi môi trường.

### Bài 18 — `replicas=2, shards=3` có bao nhiêu Pods?

Giả sử Operator topology thông thường và cả cluster đủ tài nguyên.

**Đáp án:** **2 replicas/shard × 3 shards = 6 Prometheus Pods** mong muốn, thường nằm trong **3 StatefulSets** (một mỗi shard). Con số không bảo đảm mọi Pods Ready/PVC Bound.

### Bài 19 — Tăng shards có tạo HA không?

Đội tăng `shards: 1 → 3` nhưng giữ `replicas: 1` và nói có HA ba bản.

**Đáp án:** **Không.** Sharding chia target set giữa các shards; mỗi shard chỉ có một replica thì bản thân target set của shard đó chưa có redundancy. Muốn HA cần replicas/shard và đánh giá failure domains/query completeness.

### Bài 20 — Hai replicas có được dùng chung một PVC?

Một người muốn cả hai Pods ghi vào cùng một TSDB directory để giảm dung lượng.

**Đáp án:** **Không.** Hai Prometheus processes không được cùng ghi chung local TSDB data path. Mỗi replica cần storage riêng. Dùng remote storage/query dedup để chia sẻ dữ liệu qua cơ chế được hỗ trợ, không dùng shared writable directory.

### Bài 21 — `retention: 30d` có bảo đảm giữ đủ 30 ngày?

Một Prometheus dùng `emptyDir`, trong lúc upgrade Pod được thay.

**Đáp án:** **Không.** Retention không tạo persistence; `emptyDir` có thể mất dữ liệu khi Pod bị thay. Để bền cần PVC/backup/long-term storage phù hợp; ngay cả PVC cũng cần kiểm tra quy trình phục hồi.

### Bài 22 — retentionSize có bằng dung lượng PVC không?

PVC 100Gi, `retentionSize: 80GB`, người quản trị khẳng định disk không thể vượt 80GB.

**Đáp án:** **Sai.** RetentionSize chi phối dọn TSDB blocks theo cơ chế storage, không phải quota cứng trên toàn filesystem. WAL, Head, snapshots, compaction và overhead vẫn cần headroom. 80GB còn khác 80Gi theo đơn vị.

### Bài 23 — Ước lượng samples/giây

Có 300.000 active series, scrape mỗi 30 giây. Tốc độ trung bình lý thuyết?

**Đáp án:** `300000/30 = 10000 samples/second` **trên một replica** nếu mỗi series cung cấp một sample mỗi scrape. Hai HA replicas cùng scrape sẽ có khoảng 20.000 samples/s tổng về mặt công việc, chưa tính churn/remote write hoặc sampling khác.

### Bài 24 — Vì sao PVC 100Gi vẫn Pending?

StorageClass `standard` không tồn tại và cluster không có default class.

**Đáp án:** PVC không thể được provision đúng, Pod có thể Pending. Kiểm tra StorageClass, quota, CSI provisioner, topology/zones. Không sửa PromQL hoặc timeout để chữa lỗi storage binding.

### Bài 25 — Sửa PVC size trong CR đã đủ?

Một admin đổi template requests.storage từ 100Gi lên 200Gi và tin rằng mọi PVC hiện hữu tự tăng.

**Đáp án:** **Không bảo đảm.** StatefulSet template có hạn chế bất biến, CSI/storage expansion có điều kiện. Cần quy trình do Operator/platform hỗ trợ, xem `allowVolumeExpansion`, PVC thực tế, backup và maintenance/rollback.

### Bài 26 — Operator lỗi nhưng Prometheus còn chạy?

Operator Pod down, Prometheus Pods vẫn Ready và query trả dữ liệu. Có mâu thuẫn không?

**Đáp án:** Không. Prometheus runtime có thể tiếp tục scrape/query với config đã nạp, nhưng thay đổi CR/ServiceMonitor/PrometheusRule có thể không được reconcile. Cần giám sát **cả controller và server**.

### Bài 27 — Sửa Config Secret tự sinh có bền không?

Một người sửa Secret `prometheus-observability` để thêm scrape job, lúc sau job mất.

**Đáp án:** Operator quản lý generated config Secret và có thể ghi đè. Dùng ServiceMonitor/PodMonitor/ScrapeConfig hoặc additionalScrapeConfigs được review, sửa nguồn chân lý GitOps/Helm/CR, không sửa Secret managed trực tiếp.

### Bài 28 — Grafana trỏ vào một Pod thuộc một shard

Có `shards: 3` và Grafana chỉ query một Pod của shard 0. Dashboard mất hai phần targets.

**Đáp án:** Một shard không nắm toàn bộ target set. Cần query aggregation layer được thiết kế đúng hoặc một mô hình query toàn cụm; không coi endpoint shard 0 là tất cả metrics.

### Bài 29 — Vì sao không nên bật Admin API cho dashboard?

Người dùng muốn query PromQL và xem targets nên bật `enableAdminAPI: true`.

**Đáp án:** Không cần; query/status API thông thường không yêu cầu bật Admin API. Admin API cho phép các thao tác thay đổi/xóa dữ liệu và cần bảo vệ chặt. Không bật chỉ để xem dashboard.

### Bài 30 — Cách chứng minh rollout thành công

Sau khi thay `serviceMonitorSelector`, `kubectl apply` trả success.

**Đáp án:** Đây chỉ là bước lưu desired state. Cần xác minh Operator reconcile, generated config có job mong đợi, target xuất hiện/UP, PromQL trả samples, rule groups đã nạp, Pods/PVC khỏe và không có biến động series ngoài dự kiến. **Chưa đo thì chưa PASS.**


## 19. Checklist triển khai và vận hành Prometheus CR trên production

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| **Nguồn cấu hình xác định?** | Biết CR được quản lý bởi Git, Helm, Argo CD, Flux hay platform workflow |
| Kubernetes version tương thích? | Đối chiếu yêu cầu của Operator và CRD/CEL |
| Operator version rõ? | Ghi version đang chạy, không suy từ tên Helm chart |
| CRD schema phù hợp? | `kubectl explain` thấy fields mong dùng, validation pass |
| CR được Operator theo dõi? | Watch namespace/RBAC và reconciliation healthy |
| CR name/namespace rõ? | Không nhầm Prometheus CR với Service hoặc Deployment |
| RBAC Operator đủ và tối thiểu? | Chỉ quyền controller cần để quản lý resource |
| Prometheus ServiceAccount rõ? | `spec.serviceAccountName` tồn tại, không dùng default thiếu kiểm soát |
| Prometheus runtime RBAC đủ? | Discover Pods/Services/EndpointSlices/Nodes theo đúng scope |
| Namespace selector được review? | Không dùng `{}` để chọn mọi namespace khi không được phép |
| Null selector được hiểu? | Tránh unintended unmanaged configuration khi mọi selector null |
| ServiceMonitor object labels đúng? | Match `spec.serviceMonitorSelector` |
| ServiceMonitor namespace đúng? | Namespace metadata labels match Prometheus selector |
| Service target namespace đúng? | Match `ServiceMonitor.spec.namespaceSelector` |
| Service target labels đúng? | Match `ServiceMonitor.spec.selector` |
| Named port khớp? | `endpoints[].port` khớp Service port name |
| EndpointSlice/Pod ready? | Có địa chỉ target thực |
| PodMonitor policy rõ? | Không scrape trùng target ngoài ý muốn |
| Probe/ScrapeConfig policy rõ? | Chỉ bật/được chọn khi cần và CRD hỗ trợ |
| Rules đã chọn? | `ruleSelector` và `ruleNamespaceSelector` đúng |
| Rules đánh giá khỏe? | Không có syntax/evaluation/missed iterations errors |
| Alertmanager route đã test? | Alert firing được route/notify qua đường được phê duyệt |
| Secrets/credentials được bảo vệ? | Không lưu plaintext vào Git/logs |
| Generated config được verify? | Job đúng xuất hiện, không lộ Secret khi debug |
| Reload/rollout được hiểu? | Biết thay đổi nào hot reload, thay đổi nào restart Pod |
| CPU requests phù hợp? | Pod schedulable, không bị throttling quá mức |
| RAM limits phù hợp? | Head cardinality/query workload không gây OOM |
| TSDB persistence rõ? | PVC per replica; không phụ thuộc `emptyDir` khi cần retention |
| StorageClass và zone rõ? | PVC Bound, provisioner/volume topology phù hợp |
| Disk headroom phù hợp? | WAL, Head, blocks, compaction và snapshots được dự phòng |
| `retention` được hiểu đúng? | Time bound không hứa có dữ liệu bị mất vì outage |
| `retentionSize` được hiểu đúng? | Không coi là quota cứng cho PVC |
| HA replicas đúng topology? | Replicas trên failure domains khác nhau khi cần |
| Sharding đúng mục tiêu? | Biết shard nào chứa targets nào, có query aggregation khi cần |
| HA dedup ở read/remote layer? | Không double count metrics/rules do nhiều replicas |
| Alert redundancy đúng? | Alertmanager dedup/routing và replica labels đã kiểm tra |
| NetworkPolicy/TLS phù hợp? | Query/scrape/admin endpoints không public ngoài policy |
| Admin API được bảo vệ? | Mặc định không bật nếu không cần |
| Exporters có đúng metrics? | Targets UP và có metric quan trọng thực sự |
| Metrics cardinality có budget? | Giới hạn dynamic labels, series count, sample rate |
| Self-monitoring hoạt động? | Operator, Prometheus, rule health, TSDB/disk được theo dõi |
| Dashboard có data source đúng? | Không query nhầm shard hoặc replica/tenant |
| Config thay đổi có review? | Manifest diff và compatibility checks được duyệt |
| Upgrade thử staging? | Kiểm tra Operator/CRD/Prometheus compatibility |
| Rollback và backups? | Có khôi phục data/config phù hợp với version |
| Không sửa StatefulSet/Secret managed bằng tay? | Mọi thay đổi đi từ source-of-truth |
| Không xóa PVC/CRD để debug? | Có đánh giá tác động và data protection |
| Kết quả lab có bằng chứng? | CR → StatefulSet → monitor → target → PromQL → rules |
| Nghiệm thu SLO theo thực tế? | Query availability, freshness, retention, alert timeliness |

**Quy tắc an toàn:** đối với hệ thống metrics production, **một thành phần Ready không thể thay thế bằng chứng dữ liệu đúng**. Prometheus Operator được đánh giá cả ở **control plane** (reconciliation) lẫn **data plane** (scrape, TSDB, PromQL, alerting).

## 20. Tóm tắt và mô hình tư duy

### 20.1. Luồng kiểm soát từ YAML tới metrics

```text
Git/Helm/GitOps source-of-truth
             |
             v
Prometheus CR (monitoring.coreos.com/v1)
             |
             v
Prometheus Operator (watch + reconcile)
             |
             +----> StatefulSet(s) -> Pods per shard/replica
             |                         |
             |                         +--> PVC per replica -> TSDB
             |
             +----> Generated configuration Secret
             |                |
             |                v
             |           Config reloader
             |                |
             +----> selected ServiceMonitor / PodMonitor / Rule
                              |
                              v
                      Prometheus runtime
                      /targets, /rules, PromQL
                              |
                              v
                      Grafana / Alertmanager
```

### 20.2. Sáu nguyên tắc nên nhớ

1. **CRD, CR, Operator và Prometheus server là bốn thứ khác nhau.** CRD đăng ký loại resource, CR khai báo desired state, Operator reconcile, Prometheus runtime thực thi scrape/TSDB/PromQL. Có CRD không đồng nghĩa đã có Pod Prometheus.
2. **Selector có hai tầng.** Prometheus CR chọn monitor objects theo labels và **namespace chứa monitor**; ServiceMonitor/PodMonitor mới chọn Services/Pods ở namespace mục tiêu. Phân biệt `null`, `{}` và selector cụ thể; đừng quên all-nil unmanaged mode đã deprecated.
3. **StatefulSet và PVC quyết định độ bền.** `replicas` tạo HA copies, `shards` chia targets; `retention` không thay thế storage persistence và `retentionSize` không phải quota cứng cho filesystem.
4. **Operator quản lý cấu hình, không tự giải quyết mọi lỗi metrics.** Generated config có job không có nghĩa target UP; target UP không nghĩa metric mong đợi có sample; PrometheusRule tồn tại không nghĩa rule được nạp. Điều tra từ CR tới runtime.
5. **Sửa nguồn chân lý thay vì object được tạo tự động.** Thay CR/GitOps/Helm và theo dõi reconciliation; không sửa StatefulSet hay Secret managed rồi tin thay đổi sẽ tồn tại. Thử trên staging và bảo vệ PVC/TSDB.
6. **Vận hành là chuỗi bằng chứng end-to-end.** Kiểm tra Operator, ServiceAccount/RBAC, selector, Service port, EndpointSlice, Pod/PVC, generated config, HTTP Targets/Rules, PromQL, Grafana và Alertmanager theo SLO của người dùng.

### 20.3. Tiêu chí hoàn thành bài học

Bạn thực sự hiểu Prometheus Operator và tài nguyên Prometheus khi có thể giải thích, **không cần chạy lệnh phá hệ thống**, vì sao:

- Prometheus Operator đang chạy nhưng ServiceMonitor không được chọn.
- ServiceMonitor được chọn nhưng target không xuất hiện do Service labels hoặc port name.
- Target UP nhưng PrometheusRule vẫn không được nạp.
- Hai replicas không đồng nghĩa hai shards, và PVC không được dùng chung.
- Thay retention trong CR không cứu dữ liệu đã mất do Pod chạy trên `emptyDir`.
- Sửa Helm values không đủ để khẳng định selector trong CR cuối đã thay.
- Một query Grafana rỗng có thể xuất phát từ monitor selector, RBAC discovery, endpoint scrape, metric relabeling, rule loading hoặc chính PromQL.

Đó là nền tảng để vận hành metrics cho Kubernetes an toàn: **khai báo rõ ràng, quyền tối thiểu, nguồn dữ liệu nhất quán, TSDB bền vững và kiểm chứng bằng runtime evidence.**

### Tài liệu tham khảo chính thức

- [Prometheus Operator — Introduction](https://prometheus-operator.dev/docs/getting-started/introduction/): khái niệm Operator, CRDs và deployment lifecycle.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/): Prometheus, Alertmanager và các custom resources liên quan.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus CR schema, selectors, NamespaceSelectors, StatefulSet, StorageSpec, resources, query/retention options, all-nil unmanaged mode.
- [Prometheus Operator — Platform guide](https://prometheus-operator.dev/docs/platform/platform-guide/): RBAC, ServiceAccount và cách triển khai Prometheus trong cluster.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor selection, generated config, discovery và named port.
- [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/): quản lý TSDB/PVC/storage options theo Operator.
- [Prometheus Operator — High Availability](https://prometheus-operator.dev/docs/platform/high-availability/): replicas và HA.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): sharding, StatefulSets và query topology.
- [Prometheus Operator — Installation](https://prometheus-operator.dev/docs/getting-started/installation/): CRD/Operator compatibility, Kubernetes minimum versions và phương án cài đặt.
- [Prometheus Operator — Additional Scrape Configuration](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/additional-scrape-config.md): Secret cho raw scrape jobs, config append và nguy cơ upgrade.
- [Prometheus Operator — Running Exporters](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/user-guides/running-exporters.md): ServiceMonitor/PodMonitor examples, ports, relabeling.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): đối chiếu Prometheus config runtime với fields do Operator sinh.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, WAL/Head, compaction và retention.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): Targets, Rules, Alerts, Status Config/Flags và PromQL query.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): ổn định Pod identity và volume claim templates.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC, StorageClass, access modes và expansion constraints.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): phân quyền API với ServiceAccount.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): kết quả Service discovery và readiness.
