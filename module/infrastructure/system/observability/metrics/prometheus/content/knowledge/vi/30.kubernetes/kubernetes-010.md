# Đối chiếu cấu hình được Operator sinh ra khi đích hoặc quy tắc không xuất hiện

## 1. Bối cảnh: CRD tồn tại nhưng Prometheus không thấy target hoặc rule

Một nhóm triển khai ứng dụng `checkout` trong namespace `apps`. `/actuator/prometheus` đã phục vụ metrics, Kubernetes có Service, ServiceMonitor và PrometheusRule. Nhưng trang Targets không có checkout, một alert test cũng không xuất hiện trong Rules. Lệnh `kubectl get servicemonitor,prometheusrule -A` cho thấy tài nguyên tồn tại nên nhóm cho rằng Prometheus Operator bị hỏng.

Thực tế có ít nhất sáu giai đoạn độc lập:

1. Kubernetes API chấp nhận các custom resources.
2. Prometheus CR chọn ServiceMonitor, PodMonitor và PrometheusRule theo **metadata labels** và **namespace**.
3. Operator validate, reconcile rồi sinh cấu hình scrape/rules.
4. Kubernetes mount Secret/ConfigMap, config-reloader yêu cầu Prometheus reload.
5. Prometheus service discovery tìm Service/Pod/EndpointSlice, thực hiện target relabeling.
6. Prometheus scrape, ingest TSDB và đánh giá recording/alerting rules.

**Một CRD tồn tại không bảo đảm đã được chọn; một job có trong generated config cũng không bảo đảm đã có target; một rule được tải không bảo đảm firing.**

Bài học thuộc chương **Kubernetes** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nối kiến thức scrape, discovery và relabeling với PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Chủ đề cụ thể là **đối chiếu cấu hình Operator đã sinh với cấu hình Prometheus đang chạy** khi mục tiêu hoặc quy tắc không xuất hiện.

### Sau bài học, bạn có thể

- Đọc hai lớp selectors: Prometheus **chọn monitor/rule CR**, còn monitor **chọn Service/Pod đích**.
- Giải thích sự khác biệt giữa null và `{}` đối với resource selectors và namespace selectors.
- Đối chiếu Secret `prometheus-NAME`, các rulefiles ConfigMaps và API live config/rules/targets.
- Kiểm tra Service port name, EndpointSlice, namespaces, target relabel/drop, RBAC và network.
- Chẩn đoán reject/reconcile/config-reloader/reload thất bại khác nhau.
- Nhận ra Helm release labels và chart defaults có thể làm monitor/rule bị bỏ qua.
- Phân biệt rule không được chọn, rule chưa được load, rule không firing và alert bị chặn ở Alertmanager.
- Sử dụng runbook, lệnh read-only, thí nghiệm lab và checklist trước khi mở rộng selector.

## 2. Đường đi của cấu hình và cách tìm tầng lỗi

~~~mermaid
flowchart TD
    P["Prometheus CR<br/>monitor/rule selectors"] --> O["Prometheus Operator<br/>validate/reconcile"]
    M["ServiceMonitor / PodMonitor<br/>Probe / ScrapeConfig"] --> O
    R["PrometheusRule"] --> O
    O --> S["Generated Secret<br/>prometheus-NAME / prometheus.yaml.gz"]
    O --> C["Generated rulefiles ConfigMaps"]
    S --> V["Mounted config"]
    C --> V
    V --> RE["Config-reloader sidecar"]
    RE --> LP["Prometheus process<br/>live config and rules"]
    LP --> SD["Kubernetes service discovery"]
    SD --> RL["Relabeling<br/>active/dropped targets"]
    RL --> H["HTTP scrape / metrics"]
    H --> T["TSDB / PromQL / Grafana"]
    LP --> EV["Rule evaluation / Alerts"]
~~~

Sơ đồ mang tính logic; tên volumes, số ConfigMaps và lệnh reloader có thể khác theo Operator version. Operator **sinh cấu hình**, nhưng Prometheus mới **khám phá targets, scrape và evaluate rules**.

### 2.1. Phân loại triệu chứng trước khi sửa

| Nhóm | Dấu hiệu | Tầng cần xét |
| --- | --- | --- |
| A | Không có job của ServiceMonitor trong generated Secret | Selector / namespace / Operator rejection |
| B | Có job trong Secret nhưng không có job trong live config | Mount / config-reloader / reload |
| C | Có job trong live config, không có target ở Service Discovery | Service/Pod/namespace/endpoint/RBAC |
| D | Target xuất hiện ở Dropped targets nhưng không Active | Target relabel / keep/drop / port |
| E | Target Active, health DOWN và `up=0` | Network, path, scheme, TLS/auth, limits |
| F | PrometheusRule tồn tại nhưng generated rulefiles thiếu | Rule selector / namespace / validation |
| G | Generated rulefiles có, trang Rules thiếu | Mount / rule_files path / reload |
| H | Rules có, alerts không firing | PromQL/series/`for`/evaluation |
| I | Prometheus alert firing, người trực không nhận | Alertmanager routing, silences, receivers |

**Không dùng một thay đổi toàn cluster để xử lý mọi nhóm.** Mở `serviceMonitorSelector: {}` có thể thu thêm hàng trăm targets, tăng cardinality và tạo rủi ro bảo mật hoặc quota.

### 2.2. Tên minh họa xuyên suốt

~~~text
Prometheus namespace: monitoring
Prometheus CR:        k8s
Generated Secret:     prometheus-k8s
Application ns:       apps
Service:              checkout
ServiceMonitor:       checkout
PodMonitor (lab):     checkout-direct
PrometheusRule:       checkout-rules
Helm release:         monitoring-stack (tùy chọn)
~~~

Tên `prometheus-k8s` là ví dụ; phải lấy từ `kubectl get prometheus -A`. Helm release name thường **không trùng** Prometheus CR name. Không dùng những lệnh thay đổi production để chứng minh nội dung bài.

## 3. Hai lớp lựa chọn ServiceMonitor, PodMonitor và PrometheusRule

~~~mermaid
flowchart LR
    P["Prometheus CR"] -->|"serviceMonitorNamespaceSelector<br/>namespace chứa monitor"| N["Namespace apps"]
    P -->|"serviceMonitorSelector<br/>monitor.metadata.labels"| M["ServiceMonitor"]
    M -->|"spec.namespaceSelector"| SN["Namespace chứa Service"]
    M -->|"spec.selector"| S["Service checkout"]
    S -->|"Service.spec.selector"| PD["Pod checkout"]
    S --> EP["EndpointSlice"]
    EP --> X["Scrape target"]
~~~

### 3.1. Prometheus chọn ServiceMonitor CR

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      team: payments
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
~~~

Muốn ServiceMonitor `apps/checkout` được chọn thì:

- `ServiceMonitor.metadata.labels.team=payments`.
- **Namespace apps** có `Namespace.metadata.labels.observability=enabled`.
- Operator có watch/RBAC phù hợp.
- CR không bị Operator từ chối vì invalid spec.

Lúc này vẫn **chưa** kiểm tra Kubernetes Service nào là scrape target.

### 3.2. ServiceMonitor chọn Service chứ không chọn Deployment

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
~~~

Trường `spec.selector.matchLabels` ở trên khớp **Service.metadata.labels**, không phải Deployment/Pod labels. Service mới dùng `spec.selector` riêng để chọn Pods và tạo Endpoints/EndpointSlices.

### 3.3. Ma trận selectors

| Trường | Loại cần chọn | Phải khớp dữ liệu |
| --- | --- | --- |
| `Prometheus.spec.serviceMonitorSelector` | ServiceMonitor CR | `ServiceMonitor.metadata.labels` |
| `Prometheus.spec.serviceMonitorNamespaceSelector` | Namespace chứa ServiceMonitor | `Namespace.metadata.labels` |
| `ServiceMonitor.spec.selector` | Service | `Service.metadata.labels` |
| `ServiceMonitor.spec.namespaceSelector` | Namespace chứa Service | `matchNames/any` |
| `Prometheus.spec.podMonitorSelector` | PodMonitor CR | `PodMonitor.metadata.labels` |
| `Prometheus.spec.podMonitorNamespaceSelector` | Namespace chứa PodMonitor | `Namespace.metadata.labels` |
| `PodMonitor.spec.selector` | Pod | `Pod.metadata.labels` |
| `PodMonitor.spec.namespaceSelector` | Namespace chứa Pod | `matchNames/any` |
| `Prometheus.spec.ruleSelector` | PrometheusRule CR | `PrometheusRule.metadata.labels` |
| `Prometheus.spec.ruleNamespaceSelector` | Namespace chứa PrometheusRule | `Namespace.metadata.labels` |

**Nhãn trong `PrometheusRule.spec.groups[].rules[].labels` không phải tiêu chí mà `ruleSelector` dùng để chọn PrometheusRule CR**. Đó là labels của alert/recorded metric sau evaluation.

## 4. Null, selector rỗng và namespace scope

API reference Prometheus Operator phân biệt rõ:

| Trường Prometheus CR | Null/không khai báo | Giá trị `{}` |
| --- | --- | --- |
| `serviceMonitorSelector` | Không chọn ServiceMonitor | Chọn mọi ServiceMonitor trong namespace scope |
| `podMonitorSelector` | Không chọn PodMonitor | Chọn mọi PodMonitor trong namespace scope |
| `probeSelector` | Không chọn Probe | Chọn mọi Probe trong namespace scope |
| `scrapeConfigSelector` | Không chọn ScrapeConfig | Chọn mọi ScrapeConfig trong namespace scope |
| `ruleSelector` | Không chọn PrometheusRule | Chọn mọi PrometheusRule trong namespace scope |
| `serviceMonitorNamespaceSelector` | Chỉ namespace của Prometheus CR | Chọn mọi namespace |
| `podMonitorNamespaceSelector` | Chỉ namespace của Prometheus CR | Chọn mọi namespace |
| `ruleNamespaceSelector` | Chỉ namespace của Prometheus CR | Chọn mọi namespace |

**Resource selector null và namespace selector null có ý nghĩa khác nhau.** Ví dụ nếu Prometheus ở `monitoring`, ServiceMonitor ở `apps`, chỉ đặt `serviceMonitorSelector: {}` chưa chắc chọn được monitor vì namespace selector null giới hạn ở `monitoring`.

### 4.1. NamespaceSelector bên trong ServiceMonitor là loại khác

Trong `ServiceMonitor.spec.namespaceSelector`:

~~~yaml
namespaceSelector:
  matchNames: [apps, payments]
~~~

chọn Services ở hai namespaces này. Còn:

~~~yaml
namespaceSelector:
  any: true
~~~

chọn Services ở mọi namespace, miễn các quyền và điều kiện khác cho phép. Nếu không khai báo, ServiceMonitor thường chọn Services ở **namespace của chính monitor**.

Đừng viết `matchLabels` cho `ServiceMonitor.spec.namespaceSelector` rồi tưởng nó tương đương `Prometheus.spec.serviceMonitorNamespaceSelector`: hai trường dùng **hai schema/semantics khác nhau**.

### 4.2. Trường hợp cũ: unmanaged Prometheus configuration

Khi **cả bốn selectors** `serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, `scrapeConfigSelector` đều null, API reference mô tả **unmanaged configuration**: người dùng tự cung cấp nội dung gzipped dưới Secret key `prometheus.yaml.gz`. Chế độ này đã **deprecated**. Không đặt bốn selectors null mà không hiểu side effect; dùng managed selectors hoặc phương án `additionalScrapeConfigs` được hỗ trợ khi thực sự cần thêm scrape job.

### 4.3. Mở selector phải đi cùng kiểm soát quyền và tải

~~~yaml
spec:
  serviceMonitorSelector: {}
  serviceMonitorNamespaceSelector: {}
~~~

đặt Prometheus chọn monitors từ mọi namespace. Đây không phải cách sửa mặc định cho một label bị thiếu; nó có thể nhận monitors của teams khác, kéo theo targets và metric families không được đánh giá. Với multi-tenant cluster, phải kiểm tra RBAC, allow-list, credentials, ingest rate và cardinality.

## 5. Ví dụ đối chiếu Service, ServiceMonitor, PrometheusRule

### 5.1. Service phải có label và port đúng

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: apps
  labels:
    app.kubernetes.io/name: checkout
spec:
  selector:
    app.kubernetes.io/name: checkout
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
      protocol: TCP
~~~

Giả định Pod `checkout` có label `app.kubernetes.io/name=checkout` và container port tên `http-metrics`, số `8080`. Phân biệt:

- `Service.metadata.labels`: để **ServiceMonitor** chọn Service.
- `Service.spec.selector`: để **Kubernetes** chọn Pods và tạo EndpointSlices.
- `Service.spec.ports[].name=metrics`: tên port Service mà **ServiceMonitor.endpoints.port** phải tham chiếu.
- `targetPort=http-metrics`: tên **container port** trong Pod.

Tên Service port và container port có thể **khác nhau**. Một ServiceMonitor dùng `port: http-metrics` trong ví dụ này là sai tầng, dù Pod có container port tên `http-metrics`.

### 5.2. ServiceMonitor chọn đúng Service port

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
      scheme: http
~~~

ServiceMonitor `metadata.labels.team=payments` là điều kiện Prometheus CR chọn nó; còn `spec.selector` chọn Service. `/actuator/prometheus` phải tồn tại thật trên ứng dụng, không phải đường dẫn mặc định của mọi exporter.

### 5.3. PrometheusRule lab có metadata label cho Operator

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    team: payments
spec:
  groups:
    - name: checkout.lab.rules
      interval: 30s
      rules:
        - record: checkout:lab:constant
          expr: vector(1)
        - alert: CheckoutLabAlwaysFiring
          expr: vector(1)
          for: 1m
          labels:
            severity: info
          annotations:
            summary: "Alert thử nghiệm, không dùng production"
~~~

Đây là rule luôn đúng trong **lab** để tách lỗi “không load” khỏi “biểu thức không trả series”. Không đưa rule này tới pager production.

### 5.4. Prometheus CR chọn monitors/rules đúng labels và namespaces

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  serviceAccountName: prometheus-k8s
  serviceMonitorSelector:
    matchLabels:
      team: payments
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
  ruleSelector:
    matchLabels:
      team: payments
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
~~~

Đoạn này chỉ cho thấy selectors, không phải Prometheus CR production hoàn chỉnh. Namespace `apps` phải có **namespace metadata label** `observability=enabled`. Việc ServiceMonitor có label `observability=enabled` không thay thế label trên namespace nếu namespace selector đang chọn namespace theo label.

### 5.5. Kiểm tra ba nguồn thật

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus k8s -o yaml
kubectl get ns apps --show-labels
kubectl -n apps get servicemonitor checkout -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
~~~

Không dùng `kubectl apply` hay chỉnh nhãn production để “thử xem có hiện” trước khi xác định nguyên nhân. Các lệnh trên là read-only; endpoint API của cluster phải đúng context và người chạy cần có quyền.

## 6. Resource có được Operator chọn và reconcile?

### 6.1. Kiểm tra Prometheus CR thực tế

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
~~~

Xem:

~~~text
spec.serviceMonitorSelector
spec.serviceMonitorNamespaceSelector
spec.podMonitorSelector
spec.podMonitorNamespaceSelector
spec.ruleSelector
spec.ruleNamespaceSelector
spec.paused
spec.ignoreNamespaceSelectors
~~~

`spec.paused=true` có thể khiến Operator dừng reconcile. `ignoreNamespaceSelectors=true` làm monitor không được mở rộng target discovery cross-namespace như `spec.namespaceSelector` riêng của ServiceMonitor/PodMonitor mô tả.

### 6.2. So nhãn CR với nhãn namespace

~~~bash
kubectl -n apps get servicemonitor checkout --show-labels
kubectl -n apps get prometheusrule checkout-rules --show-labels
kubectl get ns apps --show-labels
~~~

Ví dụ:

~~~text
Prometheus selector: team=payments
ServiceMonitor: team=payments
PrometheusRule: team=checkout
Namespace apps: observability=enabled
~~~

Monitor được chọn nhưng rule bị bỏ qua. Sửa `PrometheusRule.metadata.labels` hoặc chính sách selector theo quy trình; **không** sửa labels bên trong `spec.groups[].rules[].labels` rồi mong rule được chọn.

### 6.3. Kiểm tra rejected resources và Events

Prometheus Operator có thể từ chối ServiceMonitor, PodMonitor, PrometheusRule, Probe hoặc ScrapeConfig không hợp lệ và phát Kubernetes Event:

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules
kubectl -n apps describe servicemonitor checkout
kubectl -n apps describe prometheusrule checkout-rules
~~~

Kubernetes Events có TTL; nếu admission webhook chặn request trước khi tạo object, Operator có thể không có Event cho object đó. Thiếu Event không chứng minh cấu hình hợp lệ.

### 6.4. Operator watch scope, RBAC và logs

Nếu selectors đúng nhưng không reconcile, kiểm tra:

- Operator Deployment args giới hạn watched namespaces.
- ServiceAccount Operator có quyền list/watch monitoring CRDs.
- Operator có quyền create/update Secrets và ConfigMaps.
- API server watch/cache, Prometheus CR status/conditions và controller reconciliation errors.
- Cấu hình trong unmanaged mode hoặc Prometheus bị paused.

Lấy tên Deployment thật trong cluster:

~~~bash
kubectl -n monitoring get deployments
kubectl -n monitoring get pods -o wide
kubectl -n monitoring logs deployment/OPERATOR_DEPLOYMENT \
  --since=30m
~~~

Thay `OPERATOR_DEPLOYMENT` bằng tên thực; đừng giả định tên do chart mặc định. Tìm `forbidden`, `InvalidConfiguration`, failed reconcile, Secret/ConfigMap generation failure, không vội restart toàn bộ stack.

## 7. Xem cấu hình Operator đã sinh trong Kubernetes Secret

### 7.1. Generated Secret nằm ở đâu?

Với Prometheus CR `k8s` ở namespace `monitoring`, Operator thường sinh:

~~~text
Secret name: prometheus-k8s
Secret namespace: monitoring
Key: prometheus.yaml.gz
~~~

Tên lấy từ **Prometheus CR name**, không nhất thiết là Helm release. Hãy liệt kê Prometheus CR thực trước:

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get secret prometheus-k8s
~~~

Đọc danh sách keys (không in nội dung):

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data | keys[]'
~~~

Trong unmanaged mode cũ, Secret có thể được quản lý bởi người dùng thay vì Operator tự sinh; phải kiểm tra CR selectors, annotation/ownership và phiên bản trước khi suy nguyên nhân.

### 7.2. Giải mã `prometheus.yaml.gz`, chỉ đọc

Trong môi trường Linux/macOS có `kubectl`, `jq`, `base64` và `gzip`:

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep -n 'checkout'
~~~

Để đọc chi tiết block cần thiết, chuyển output đã giải mã qua pager/grep cục bộ có quyền thay vì đăng toàn bộ cấu hình lên chat/ticket. File generated có thể chứa thông tin endpoint hoặc material bí mật; không đưa payload đầy đủ lên log công khai.

Các shell trên Windows cần lệnh decode khác hoặc chạy trong môi trường có công cụ Unix. Trước tiên xác nhận key `prometheus.yaml.gz` tồn tại, vì không có key hoặc jq trả `null` sẽ khiến gzip báo lỗi không liên quan scrape.

### 7.3. Cách nhận biết một ServiceMonitor đã được chọn

Operator thường tạo `scrape_configs` với tên job có namespace/name/endpoint index. Ví dụ **minh họa**:

~~~yaml
scrape_configs:
  - job_name: serviceMonitor/apps/checkout/0
    kubernetes_sd_configs:
      - role: endpoints
        namespaces:
          names: [apps]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app_kubernetes_io_name]
        regex: checkout
        action: keep
~~~

Tên job, role `endpoints` hay `endpointslice`, relabel rules và generated label names thay đổi tùy Operator/Prometheus version. Đừng coi một chuỗi cụ thể là contract bất biến. Tìm **tên monitor, namespace, Service label và port matcher** để xác định nó đã được translate.

### 7.4. Diễn giải kết quả ở giai đoạn Secret

| Secret được sinh | Nhận định | Bước tiếp |
| --- | --- | --- |
| Không có Secret | CR/Operator/RBAC/unmanaged edge chưa được xác minh | Prometheus CR, Operator logs, Events |
| Có Secret nhưng không có job liên quan | Resource chưa được chọn hoặc bị từ chối | Selectors, labels, namespace, validation |
| Có job đúng, Service Discovery chưa thấy target | Operator đã translate monitor | Xem live config, Services/EndpointSlices |
| Có job cũ, CR mới chưa phản ánh | Có thể reconcile lỗi hoặc paused | Events, watch permissions, Operator logs |
| Có job đúng nhưng live config không có | Mount/reloader/reload path lỗi | Logs của config-reloader và Prometheus |

**Không sửa trực tiếp generated Secret**: Operator có thể ghi đè các thay đổi thủ công, và bạn sẽ tạo config drift khó tái hiện. Sửa **CR gốc / Helm values được render**, sau đó đợi reconcile và xác minh.

## 8. So Secret mong muốn với live config đang chạy

### 8.1. Truy cập đúng Prometheus Pod

~~~bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring port-forward pod/prometheus-k8s-0 9090:9090
~~~

Pod name ví dụ; StatefulSet replica/shard naming có thể khác. Port-forward vào Pod cụ thể để tránh Service/LB đưa bạn tới một Prometheus khác.

Trong terminal khác:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep -n 'checkout'
~~~

API `/api/v1/status/config` trả cấu hình **đã được Prometheus load**. Nếu generated Secret có `checkout` nhưng live config không có, vấn đề nằm giữa mount, config-reloader và reload. Nếu cả hai cùng có, quay về discovery/target relabeling.

### 8.2. Những nguyên nhân Secret mới nhưng Prometheus còn config cũ

- Secret volume/ConfigMap projection chưa cập nhật vào Pod.
- Sidecar `config-reloader` không chạy, không thấy file thay đổi hoặc không gọi reload được.
- Prometheus từ chối reload do cấu hình/rules sai cú pháp.
- Prometheus đã load file khác với file bạn kiểm tra.
- Bạn port-forward sai Pod/shard/replica hoặc xem stale data qua proxy cache.
- Operator đã ghi Secret mới nhưng controller/pod volume chưa hoàn thành reconcile.

Không restart toàn bộ monitoring stack như bước đầu: có thể làm mất bằng chứng và gây outage ngoài ý muốn.

### 8.3. Metrics reload ở Prometheus

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

Nếu `last_reload_successful=0`, lần reload gần nhất không thành công. Nếu bằng 1, **chỉ chứng minh reload hợp lệ**, không chứng minh có target hay rule firing.

Kiểm tra flag và metadata thông qua API nếu cần:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/flags' | jq '.data'
~~~

Không suy từ file đang nằm trong Secret rằng mọi Prometheus Pod đã load cùng version; trong HA/sharding phải xác minh Pod thuộc đúng instance.

### 8.4. Xem logs của config-reloader và Prometheus

Lấy tên container thực:

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 \
  -o jsonpath='{.spec.containers[*].name}'
~~~

Sau đó dùng tên thật, thường là `config-reloader` và `prometheus`:

~~~bash
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c config-reloader --since=30m
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m
~~~

Tìm reload failures, parse errors, permissions, missing rule file paths hoặc reloader không kết nối được reload endpoint. Nếu Pod được restart, có thể cần `kubectl logs --previous` để đọc logs container trước, tùy lịch sử còn tồn tại.

## 9. Có scrape job nhưng Service Discovery không có Service/Pod

### 9.1. Kiểm tra ServiceMonitor spec và Service labels

~~~bash
kubectl -n apps get servicemonitor checkout -o yaml
kubectl -n apps get services --show-labels
kubectl -n apps get service checkout -o yaml
~~~

Nếu monitor dùng:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
~~~

thì phải có ít nhất một **Service** phù hợp trong namespace được chọn. Một Deployment/Pod có label này **không đủ**, nếu Service metadata không có.

Nếu monitor không khai báo `namespaceSelector`, nó thường tìm Services ở namespace **chứa monitor**; nếu cần namespace khác, dùng `matchNames` hoặc `any` đúng với chính sách tenant/RBAC.

### 9.2. Kiểm tra Service selector → Pods → EndpointSlices

~~~bash
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods \
  -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o yaml
~~~

Một Service tồn tại nhưng `Service.spec.selector` sai có thể không có endpoints. Một Pod chưa Ready có thể không nằm trong danh sách ready endpoints theo chính sách Kubernetes. Một Service không có selector có thể có Endpoints/EndpointSlices được quản lý thủ công; khi đó ServiceMonitor cần cấu hình thích hợp và Operator có các giới hạn riêng cho non-Pod-backed endpoints.

**Chưa có endpoint** khác với **có endpoint nhưng HTTP scrape lỗi**. Đầu tiên xác định Kubernetes đã cung cấp address/port cho Prometheus discovery hay chưa.

### 9.3. ServiceMonitor `endpoints.port` là tên **Service port**

Trong ví dụ:

~~~yaml
apiVersion: v1
kind: Service
spec:
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
~~~

ServiceMonitor đúng:

~~~yaml
spec:
  endpoints:
    - port: metrics
~~~

ServiceMonitor sai:

~~~yaml
spec:
  endpoints:
    - port: http-metrics
~~~

Tên `http-metrics` thuộc Pod/container; tham chiếu khác tầng. Một lỗi port name thường khiến target bị loại trong relabeling hoặc không còn active endpoints. Xem generated relabel configuration và **Dropped targets**, không chỉ Targets Active.

### 9.4. Service endpoint selector khác PodMonitor trực tiếp

Với ServiceMonitor, một Pod matching nhưng Service metadata không matching thì target không xuất hiện. Với PodMonitor, không cần Service nhưng **Pod metadata labels và tên container port** phải khớp; xem phần sau.

### 9.5. Prometheus thực hiện discovery dưới ServiceAccount của nó

Operator chọn một monitor không có nghĩa ServiceAccount của **Prometheus Pod** có đủ quyền list/watch:

- Services.
- Pods.
- Endpoints và/hoặc EndpointSlices (tùy generated SD role).
- Namespaces và các Kubernetes objects cần discovery.

Nếu thiếu quyền, Prometheus có thể báo `forbidden` khi discovery; target sẽ vắng mặc dù generated config hợp lệ. Kiểm tra actual ServiceAccount và quyền ở namespace đích, không chỉ quyền của người đang dùng kubectl.

Một kiểm tra dành cho cluster admin có quyền impersonate:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i watch endpointslices -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s
~~~

Lệnh impersonation có thể bị từ chối nếu người chạy không có quyền impersonate; **kết quả permission denied của người gọi không tự chứng minh ServiceAccount Prometheus thiếu quyền**. Xác nhận ServiceAccount thật từ Pod/CR trước khi dùng.

### 9.6. Kiểm tra Operator/Prometheus namespace restrictions

Ngay cả khi ServiceMonitor `namespaceSelector.any=true`:

- `Prometheus.spec.ignoreNamespaceSelectors=true` có thể buộc discovery về namespace của monitor.
- Kubernetes RBAC có thể chặn discovery ngoài một số namespaces.
- Operator watch restrictions có thể ngăn chọn monitor CR ở namespace khác.
- NetworkPolicy có thể cho discovery nhưng chặn HTTP scrape sau đó.

Vì vậy “đã mở any=true” không đủ để kết luận tất cả Pods sẽ được scrape.

## 10. Service Discovery: target chưa có, đã bị drop hay đang DOWN?

### 10.1. Dùng cả Service Discovery và Targets UI

Sau khi port-forward tới đúng Prometheus:

~~~text
http://127.0.0.1:9090/service-discovery
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/config
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/alerts
~~~

Các paths UI có thể thay đổi nếu Prometheus dùng `--web.external-url` hoặc `route-prefix`; tương ứng có API ổn định hơn theo Prometheus version.

**Service Discovery** giúp xem các targets trước/sau target relabel, đặc biệt meta labels `__meta_kubernetes_*`. **Targets** cho thấy targets active/down, scrape URL, Last Scrape và Last Error. Danh sách Dropped targets có thể có giới hạn hiển thị/cấu hình, vì vậy không thấy target trong Dropped list **không** là bằng chứng chắc chắn không bị drop.

### 10.2. API targets để lấy bằng chứng

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] |
        {labels,discoveredLabels,scrapeUrl,health,lastError,lastScrape}'
~~~

Để xem dropped targets:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets[] | {discoveredLabels,labels}'
~~~

API fields có thể thêm/bớt theo Prometheus version; không nhầm `discoveredLabels` (trước target relabel) với `labels` (sau relabel, định danh series).

### 10.3. Sơ đồ quyết định ở giai đoạn target

~~~mermaid
flowchart TD
    J{"Job có trong live config?"} -->|"Không"| A["Kiểm tra Secret/reload"]
    J -->|"Có"| D{"Discovery có target?"}
    D -->|"Không"| B["Service/Pod/EndpointSlice/namespace/RBAC"]
    D -->|"Có"| DR{"Target bị drop?"}
    DR -->|"Có"| C["Relabel keep/drop, port/labels"]
    DR -->|"Không"| T{"Health UP?"}
    T -->|"Không"| E["HTTP path/TLS/auth/network/limits"]
    T -->|"Có"| F["Scrape OK, kiểm tra metric labels/TSDB"]
~~~

### 10.4. Vì sao target bị drop?

Generated `relabel_configs` có thể:

- Chỉ giữ Services có đúng metadata labels.
- Chỉ giữ **named Service port** mà ServiceMonitor khai báo.
- Giới hạn namespaces hoặc pod readiness/state.
- Lọc targets theo các trường `matchExpressions`, `jobLabel` hoặc custom relabelings.
- Drop targets do người dùng thêm relabeling.

Nhìn **generated config** để biết chuỗi rules thực sự, không chỉ đọc manifest gốc. Relabeling áp dụng theo thứ tự. Khi một keep/drop không match, target biến mất khỏi Active Targets, do đó không có `up=0` cho target ấy.

### 10.5. Có target nhưng DOWN

Ví dụ:

~~~text
Endpoint: http://10.1.2.3:8080/actuator/prometheus
Health: DOWN
Last error: context deadline exceeded
~~~

Đây là **lỗi scrape sau discovery**, khác với selector không khớp. Kiểm tra:

- Có đúng `scheme=http/https` và port không?
- Path `/actuator/prometheus` hay `/metrics` có tồn tại và trả Prometheus text format không?
- NetworkPolicy, firewall, service mesh mTLS/sidecar có cho Prometheus Pod đến Pod IP không?
- HTTP auth token/cert được cấu hình đúng Secret namespace không?
- `scrapeTimeout` có nhỏ hơn/equal interval và đủ cho endpoint không?
- Body/sample/target/label limits có khiến scrape fail không?
- Exporter trả HTTP status không phải 200 hoặc response parse lỗi?

Một lệnh `kubectl port-forward svc/checkout` từ laptop có thể chứng minh **Service phục vụ request từ đường máy bạn**, nhưng không chứng minh **network path từ Prometheus Pod** tới endpoint tương đương; cần kiểm tra Pod network và Security Policies.

### 10.6. `up=0`, không có `up` và metric bị drop khác nhau

| Trạng thái | Truy vấn | Nhận định |
| --- | --- | --- |
| Active target scrape thành công | `up=1` | Kết nối/parse hợp lệ ở lần scrape |
| Active target scrape thất bại | `up=0` | Có target, scrape lỗi |
| Không có target sau discovery/relabel | Không có `up` series đó | Target chưa được scrape hoặc đã biến mất |
| Scrape OK nhưng metric app vắng | `up=1`, metric business rỗng | Instrumentation/path/metric relabel/name/labels |
| PromQL query sai labels | Vector rỗng | Không tự kết luận target down |

Dùng inventory/expected targets để phát hiện “monitor không được chọn”, vì `up==0` **không phát hiện** target không còn trong cấu hình/discovery.

### 10.7. Kiểm tra từng metric name sau scrape

Khi target `UP` nhưng Grafana vẫn No data:

~~~promql
up
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

~~~promql
count({__name__=~"http_server_requests_.*"})
~~~

Hai scrape counters giúp thấy samples **trước** và **sau** metric relabeling. Nếu post-relabel giảm mạnh, xem `metricRelabelings` trong ServiceMonitor; đừng kết luận app không xuất metric chỉ vì TSDB không có nó.

## 11. PodMonitor: cùng kiểu lỗi, nhưng chọn Pod trực tiếp

### 11.1. PodMonitor không yêu cầu Service

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-direct
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  podMetricsEndpoints:
    - port: http-metrics
      path: /actuator/prometheus
      interval: 15s
~~~

Ở đây `podMetricsEndpoints.port=http-metrics` tham chiếu tên **Pod/container port** mà Kubernetes discovery thấy, không phải tên Service port `metrics`.

Phải có `Prometheus.spec.podMonitorSelector` và `podMonitorNamespaceSelector` chọn PodMonitor; tương tự ServiceMonitor nhưng **hai tập selectors độc lập**.

### 11.2. PodMonitor có trong cluster nhưng generated config thiếu

Các nguyên nhân thường gặp:

- Prometheus CR chỉ bật ServiceMonitor, chưa chọn PodMonitor.
- PodMonitor `metadata.labels` không khớp `podMonitorSelector`.
- Namespace chứa PodMonitor không khớp `podMonitorNamespaceSelector`.
- Operator chưa watch namespace đó hoặc reject PodMonitor.
- Helm chart đã render selector thành chỉ match release label.

Không sửa ServiceMonitor để giải quyết PodMonitor bị loại từ bước chọn CR.

### 11.3. Có PodMonitor job nhưng không thấy target

Kiểm tra:

~~~bash
kubectl -n apps get podmonitor checkout-direct -o yaml
kubectl -n apps get pods --show-labels
kubectl -n apps get pod -l app.kubernetes.io/name=checkout -o yaml
~~~

Xác nhận named container port `http-metrics` có trong Pod spec; PodMonitor selector lấy Pod labels, không cần Service metadata labels. Kiểm tra Pod phase, readiness, scope namespace, generated relabelings và target SD role.

### 11.4. Probe và ScrapeConfig cũng có selectors riêng

- **Probe** CR thường phục vụ blackbox-style probing; `Prometheus.spec.probeSelector` và `probeNamespaceSelector` là cổng chọn CR, không đồng nhất với ServiceMonitor.
- **ScrapeConfig** CR cho custom scrape jobs; `scrapeConfigSelector` và `scrapeConfigNamespaceSelector` quyết định nguồn nào được dùng, và level hỗ trợ phụ thuộc Operator version.
- **PrometheusAgent** CR dùng cấu hình scrape tương tự nhưng không có local PromQL/rule evaluation như Prometheus server.
- **AlertmanagerConfig** CR cấu hình routing/inhibition/receivers ở Alertmanager; nó **không tạo** PrometheusRule và không làm rule xuất hiện trong trang Rules.

Chẩn đoán đúng resource type trước khi sửa selector.

## 12. PrometheusRule không xuất hiện: kiểm tra rule pipeline riêng

### 12.1. Có PrometheusRule CR không đồng nghĩa rules đã load

Luồng cơ bản:

~~~mermaid
flowchart LR
    P["Prometheus CR<br/>ruleSelector / namespace"] --> O["Operator selects rules"]
    R["PrometheusRule CR"] --> O
    O --> V["Validation"]
    V --> C["Generated rulefiles ConfigMaps"]
    C --> M["Mounted /etc/prometheus/rules/..."]
    M --> RL["config-reloader"]
    RL --> E["Prometheus active rule groups"]
    E --> A["Rules / Alerts UI"]
~~~

**Rule files và scrape config không giống một file.** Generated Secret `prometheus.yaml.gz` thường chứa `rule_files` globs tham chiếu những thư mục ConfigMap được mount; nội dung `PrometheusRule.spec.groups` được Operator chuyển thành rulefiles trong ConfigMaps.

### 12.2. Cửa 1: match ruleSelector và ruleNamespaceSelector

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl get ns apps --show-labels
~~~

Trong Prometheus:

~~~yaml
ruleSelector:
  matchLabels:
    team: payments
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
~~~

Trong PrometheusRule:

~~~yaml
metadata:
  labels:
    team: payments
~~~

Namespace apps có `observability=enabled`. Nếu `ruleSelector` là null, mặc định **không chọn rule CRs**; nếu `ruleNamespaceSelector` null, chỉ tìm trong namespace của Prometheus CR.

### 12.3. Cửa 2: rejection và admission webhook

Kiểm tra:

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules

kubectl -n apps describe prometheusrule checkout-rules
kubectl -n monitoring logs deployment/OPERATOR_DEPLOYMENT \
  --since=30m
~~~

CR bị admission webhook từ chối có thể **không tồn tại**. Nếu webhook không được dùng hoặc validation khác nhau, Operator có thể từ chối một rule khi reconcile và báo Event. Những lỗi điển hình: PromQL sai cú pháp, tên recording rule không hợp lệ, group/rule spec sai, hoặc constraints của Operator/version.

### 12.4. Cửa 3: generated rulefiles ConfigMaps

Tài liệu và triển khai Operator thường tạo ConfigMaps với tên dạng:

~~~text
prometheus-k8s-rulefiles-0
prometheus-k8s-rulefiles-1
...
~~~

Số lượng, prefix, key names và tên mount tùy Operator/version. **Không mặc định luôn tồn tại rulefiles-0** nếu chưa có rule nào được chọn. Kiểm tra bằng cách liệt kê:

~~~bash
kubectl -n monitoring get configmaps \
  | grep 'prometheus-k8s-rulefiles'

kubectl -n monitoring get configmap \
  prometheus-k8s-rulefiles-0 -o json \
  | jq -r '.data | keys[]'
~~~

Nếu tìm được ConfigMap thích hợp, kiểm tra keys/tên rule theo namespace, CR name và rule group; tránh in toàn bộ contents nếu có annotations nhạy cảm. Nếu selector khớp nhưng ConfigMap thiếu, xem Operator Events/logs và generated volume references.

### 12.5. Cửa 4: `rule_files` trong generated config

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep -A 12 '^rule_files:'
~~~

Ví dụ minh họa:

~~~yaml
rule_files:
  - /etc/prometheus/rules/prometheus-k8s-rulefiles-0/*.yaml
~~~

Nếu ConfigMap chứa rule nhưng `rule_files` không tham chiếu đúng mounted path, Prometheus có thể không load rule. Không tự tạo/sửa generated rulefiles; kiểm tra Operator reconciliation và Pod volumes/config.

### 12.6. Cửa 5: rule đã active trong Prometheus?

Sau port-forward đúng Pod:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules' \
  | jq -r '.data.groups[].name'

curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts'
~~~

Trang `/rules` hiển thị rule groups/recording/alerting rules được load; trang `/alerts` hiển thị alerting state (Inactive/Pending/Firing). Nếu rules xuất hiện nhưng alert **Inactive** thì đó thường không phải lỗi chọn rule.

### 12.7. Không chạy promtool trực tiếp trên CR wrapper

`promtool check rules` kiểm tra định dạng file Prometheus rules bắt đầu bằng `groups:`, còn một Kubernetes `PrometheusRule` manifest có `apiVersion/kind/metadata/spec.groups`.

Muốn kiểm tra bằng promtool phải chuyển **phần spec.groups** thành rule file đúng format hoặc dùng rulefiles mà Operator đã sinh ra trong môi trường an toàn. Chạy thẳng:

~~~bash
promtool check rules prometheusrule-kubernetes-cr.yaml
~~~

có thể báo format lỗi dù bản thân CR hợp lệ. Cũng phải kiểm tra Prometheus/Operator version vì hàm PromQL/field mới có thể không được bản cũ hỗ trợ.

## 13. Rule đã load nhưng không hoạt động đúng: tách evaluation khỏi notification

### 13.1. Recording rule khác alerting rule

Với rule lab:

~~~yaml
groups:
  - name: checkout.lab.rules
    rules:
      - record: checkout:lab:constant
        expr: vector(1)
      - alert: CheckoutLabAlwaysFiring
        expr: vector(1)
        for: 1m
~~~

Thử trên Prometheus đã load rule:

~~~promql
checkout:lab:constant
~~~

và:

~~~promql
ALERTS{alertname="CheckoutLabAlwaysFiring"}
~~~

Recording rule tạo **time series mới** sau evaluation đầu tiên. Alerting rule qua trạng thái **Pending** trong khoảng `for: 1m` trước khi thành **Firing**, nếu expression liên tục đúng. Alert `ALERTS` không phải bằng chứng chắc chắn cho mọi trạng thái nếu rule chưa từng firing, nhãn khác, hoặc range query/retention không khớp; trang Rules/Alerts và API là nguồn kiểm tra trực tiếp hơn.

### 13.2. Rule ở trang Rules nhưng không firing

Kiểm tra theo thứ tự:

1. Query nguyên biểu thức `expr` trong Prometheus **cùng instance** đang evaluate.
2. Xem selector label sets (`job` của ServiceMonitor không luôn bằng tên Service/ứng dụng).
3. Xem range windows, lookback, staleness và `up` có series hay không.
4. Xem `for`: expression vừa đúng vài giây vẫn Pending.
5. Xem interval/evaluation group và metrics rule evaluation failures.
6. Xem các nhãn enforcement/namespace hoặc recording-rule outputs khác mong đợi.
7. Đảm bảo rule ghi đúng `alert` hoặc `record`, không nhầm with Alertmanager config.

Rule “có trong danh sách” chỉ chứng minh **được load**, không chứng minh biểu thức có giá trị dương hoặc alert sẽ notify.

### 13.3. Một số metrics rule evaluation

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

~~~promql
prometheus_rule_group_last_evaluation_timestamp_seconds
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

So `last_duration_seconds` với `prometheus_rule_group_interval_seconds` nếu metrics/labels có trong phiên bản đang chạy. Nếu duration gần hoặc vượt interval, rules có thể bị trễ; đánh giá CPU/query/cardinality.

### 13.4. Firing nhưng không có notification

Nếu Prometheus trang Alerts báo Firing nhưng Alertmanager không gửi:

- Kiểm tra `Prometheus.spec.alerting.alertmanagers`/targets cấu hình.
- Xem Alertmanager active alerts, receivers, routing, grouping, silence và inhibition.
- Kiểm tra HTTP/TLS/auth/network tới Alertmanager.
- Nếu triển khai HA, nhãn replica có thể làm alerts từ hai Prometheus khác nhau; dùng `alert_relabel_configs` phù hợp.
- Không chỉnh `ruleSelector` để sửa Alertmanager routing. Đây là pipeline khác.

**Agent Mode không có local alerting/recording-rule evaluation**, nên đừng tìm trang Rules hoặc chờ PrometheusRule được Agent xử lý như Prometheus server.

## 14. kube-prometheus-stack Helm: CR đang chạy mới là nguồn sự thật

### 14.1. Trường hợp phổ biến: thiếu `release` label

Một số phiên bản và mặc định của kube-prometheus-stack render Prometheus CR tương tự:

~~~yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      release: monitoring-stack
~~~

Khi đó ServiceMonitor cần:

~~~yaml
metadata:
  labels:
    release: monitoring-stack
~~~

Nếu có `metadata.labels.team=payments` mà thiếu `release=monitoring-stack`, nó **không được chọn**. Tuy nhiên đừng luôn thêm label `release` một cách mù quáng: Prometheus CR có thể đã được custom selector theo `team` hoặc schema chart mới.

**Đọc tài nguyên Prometheus CR đã render/đang chạy** để biết chính xác label nào cần match.

### 14.2. Helm values không phải kết quả render cuối

Lệnh read-only:

~~~bash
helm list -n monitoring
helm get values monitoring-stack -n monitoring --all
helm get manifest monitoring-stack -n monitoring
kubectl -n monitoring get prometheus k8s -o yaml
~~~

So:

~~~text
Helm values            -> input người dùng/chart defaults
Helm rendered manifest -> Prometheus CR dự định được tạo
Kubernetes live CR     -> spec thực đang tồn tại
Generated Secret       -> config Operator đã reconcile
Prometheus status API  -> config Prometheus đã load
~~~

Năm tầng này có thể khác vì Helm template, release revision, admission/defaulting, patch/drift, Operator validation hoặc reload failure. Bất kỳ câu “tôi đã đặt values như vậy” nào cũng cần đối chiếu ít nhất **live CR + generated Secret**.

### 14.3. Biến Helm đã cũ: `*SelectorNilUsesHelmValues`

Các chart version cũ từng dùng:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
~~~

Để tránh ngầm dùng Helm release labels và mở selectors theo mong muốn. Nhưng **upgrade guide kube-prometheus-stack từ 62.x lên 63.x** đã deprecate các `*SelectorNilUsesHelmValues` properties và hướng dẫn một cách biểu diễn mới trong chart values:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector:
      matchLabels: null
    podMonitorSelector:
      matchLabels: null
    ruleSelector:
      matchLabels: null
~~~

Ở các phiên bản chart liên quan, `matchLabels: null` trong **Helm values** giúp template render selector rỗng. Điều này **không đồng nghĩa** đặt `serviceMonitorSelector: null` trong **live Prometheus CR**: null ở CR có semantics khác và có thể kích hoạt unmanaged mode khi tất cả các scrape selectors null.

Do sự thay đổi theo phiên bản, phải kiểm tra **chart version và rendered Prometheus spec**. Một hướng dẫn trên mạng cho chart 55.x không nhất thiết phù hợp chart 94.x; không upgrade Helm chart hoặc thay selector trên production chỉ từ ví dụ này.

### 14.4. Giữ đúng release label vs mở chọn tất cả

Hai cách đều có chỗ dùng:

- **Chọn một tập monitors/rules có quản trị:** set `matchLabels` cụ thể và yêu cầu resource metadata labels tương ứng.
- **Chọn tất cả resources trong namespace scope:** dùng selector rỗng `{}` sau khi cân nhắc RBAC, tenancy và cardinality.

Không có cách nào “luôn đúng”. Trong môi trường nhiều team, nên giới hạn selectors có ý nghĩa, deploy bằng chart/version pin và kiểm chứng bằng ConfigMap/Secret render.

### 14.5. Operator, Prometheus và chart có thể khác phiên bản

Nếu Operator hoặc CRD schema cũ, một field monitor/rule mới có thể:

- Bị admission webhook từ chối.
- Bị Operator reject và tạo Event.
- Bị Prometheus parse/reload từ chối vì phiên bản server không hỗ trợ.
- Có behavior khác giữa Endpoints và EndpointSlice discovery.
- Không có các self-metrics/flags như hướng dẫn mới.

Trước khi thay schema phải ghi lại `Prometheus version`, `Operator image/version`, `Helm chart version` và `CRD generation`. Không vội cập nhật cả stack chỉ để sửa một monitor lệch nhãn.

## 15. RBAC và API discovery: chia rõ hai ServiceAccounts

### 15.1. Operator có quyền đọc CRs và ghi config không?

Operator thường cần:

- List/watch `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule` và CRDs khác được dùng.
- Get/list/watch Namespaces tùy watch/selector behavior.
- Create/update/get Secrets và ConfigMaps chứa generated config/rules.
- Reconcile StatefulSets, Services và những objects liên quan.

Thiếu quyền ở đây khiến **không sinh được config/rulefiles**. Operator logs thường ghi RBAC `forbidden` hoặc reconcile error.

### 15.2. Prometheus Pod có quyền Kubernetes service discovery không?

Prometheus **khác** Operator: bản thân Prometheus cần list/watch Services, Pods, Endpoints hoặc EndpointSlices, Namespaces theo SD role được Operator sinh.

Nếu Secret đã có job và live config đã tải nhưng SD không tìm endpoints, kiểm tra ServiceAccount của Prometheus:

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

Sau đó cluster admin có quyền impersonate có thể test:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i watch endpointslices -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i list pods -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s
~~~

Tên SA chỉ là ví dụ, thay bằng output thật. Nếu người kiểm tra **không được phép impersonate**, `kubectl auth can-i --as` có thể từ chối ngay ở quyền impersonation; không coi thông báo đó là kết luận Pod SA thiếu list/watch. Nhờ admin kiểm tra RBAC đúng cluster và namespace.

### 15.3. RBAC thành công chưa đủ chứng minh scrape có thể kết nối

Nếu Kubernetes discovery đã có target, nhưng `up=0`, mạng HTTP thực có thể bị chặn bởi NetworkPolicy, Service Mesh, mTLS, firewall hoặc proxy.

ServiceAccount đủ quyền list/watch **Kubernetes API** không bảo đảm TCP tới Pod IP/port. Đối chiếu health/Last Error, network policies của namespace `monitoring/apps`, security contexts, TLS và metrics endpoint.

### 15.4. Cẩn thận với managed namespace boundaries

- Operator watch namespaces khác Prometheus target scrape namespaces.
- Prometheus CR namespace selectors chọn **nơi chứa monitor CR**, không nhất thiết nơi đặt exporter.
- Monitor namespaceSelector chọn nơi chứa **Service/Pod mục tiêu**.
- `ignoreNamespaceSelectors` và cluster admin policies có thể chặn cross-namespace dù monitor xin `any=true`.
- Tenancy có thể hạn chế monitor CRs để tránh một team cấu hình Prometheus đọc secrets hoặc scrape endpoints ngoài phạm vi được phép.

Đặt bảo mật/tenant ownership vào runbook; không khuyên tắt kiểm soát cross-namespace như bước đầu.

## 16. Runbook chẩn đoán nhanh khi target/rule bị thiếu

### 16.1. Ghi lại phạm vi và tránh thao tác phá bằng chứng

Trước khi sửa config, lưu:

~~~text
Cluster/context:
Namespace của Prometheus:
Prometheus CR name:
Prometheus Pod/replica/shard:
Operator Deployment/version:
Helm release/chart version nếu có:
Resource kind (ServiceMonitor/PodMonitor/PrometheusRule):
Resource namespace/name:
Thời điểm tạo/sửa resource:
Expected job/rule name:
Actual generated config:
Actual live config:
Service Discovery/Targets/Rules state:
Operator events/reloader error:
Owner và canary/rollback plan:
~~~

Không đăng nguyên generated Secret lên ticket công khai; copy chỉ các đoạn không nhạy cảm sau khi redaction. Khi có nhiều Prometheus shards/replicas, hãy điều tra đúng instance mà Grafana hoặc alerting đang dùng.

### 16.2. Nhánh A — ServiceMonitor không có trong generated config

**Thứ tự đọc:**

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get servicemonitor checkout -o yaml
kubectl get ns apps --show-labels
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout
~~~

Hỏi:

1. `serviceMonitorSelector` match metadata labels của ServiceMonitor không?
2. `serviceMonitorNamespaceSelector` cho phép namespace của ServiceMonitor không?
3. Operator có watch và có quyền đọc CR ở namespace này không?
4. Resource có bị reject hoặc có spec invalid không?
5. Prometheus có đang dùng unmanaged config/paused không?
6. Helm CR đã render selector khác values mà team tưởng không?

Sau khi chứng minh selector sai, sửa **nguồn manifest/Helm values thuộc quyền sở hữu**, không sửa generated Secret.

### 16.3. Nhánh B — Secret có job nhưng live config thiếu

Kiểm tra:

~~~bash
kubectl -n monitoring get pods
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c config-reloader --since=30m
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m
~~~

Và live API:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep 'checkout'
~~~

Nếu reload fail, sửa invalid config/rule hoặc volume/mount/reloader root cause. Chỉ restart một Pod theo change procedure nếu cần và đã giữ bằng chứng; không xóa Secret do Operator quản lý.

### 16.4. Nhánh C — Live job có, targets chưa xuất hiện

~~~bash
kubectl -n apps get service checkout --show-labels
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o yaml
~~~

So Service labels với `ServiceMonitor.spec.selector`, namespace target với `ServiceMonitor.spec.namespaceSelector`, Service port name với `endpoints[].port`. Kiểm tra ServiceAccount Prometheus đọc được API và Prometheus Service Discovery có candidates hay không.

### 16.5. Nhánh D — Target bị drop

Mở Prometheus Service Discovery hoặc:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets'
~~~

Đọc `discoveredLabels` và generated relabel chain:

- Label giữ lại có khớp `__meta_kubernetes_service_*` không?
- Port name có được keep không?
- Namespace/role lựa chọn đúng không?
- Có custom `relabelings` nào drop không?

Không thêm `up==0` alert để chữa một target bị drop: khi nó không active, có thể không tồn tại series `up`.

### 16.6. Nhánh E — Target Active nhưng DOWN

Xem Last Error và Last Scrape:

- `connection refused`: port/listener không mở, Pod không lắng nghe IP phù hợp.
- `context deadline exceeded`: timeout, network hoặc endpoint nặng.
- `404`: sai `metrics_path`.
- `401/403`: auth/tenant/token/mTLS.
- `x509`: CA/hostname/TLS.
- `server returned HTTP status 500`: endpoint hỏng.
- `body size/sample limit exceeded`: scrape giới hạn và có thể fail toàn scrape.

Sửa ở target/scheme/path/auth/network/limits phù hợp. Nếu `up=1` nhưng app metric vắng, kiểm tra `metricRelabelings`, đúng metric name và exporter output.

### 16.7. Nhánh F — PrometheusRule không có trong generated rulefiles

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules
kubectl -n monitoring get configmaps \
  | grep 'prometheus-k8s-rulefiles'
~~~

Kiểm tra `ruleSelector`, `ruleNamespaceSelector`, metadata labels, Operator watch scope, admission/rejection. Nếu ConfigMap thiếu, không cần thay scrape/ServiceMonitor port; đó là đường chọn rule độc lập.

### 16.8. Nhánh G — Rulefiles có, Rules page thiếu

Kiểm tra generated `rule_files` globs, Pod volume mounts, config-reloader logs, Prometheus logs, `prometheus_config_last_reload_successful` và `/api/v1/rules`.

Nếu Rule group hiển thị, nhưng alert không firing, query biểu thức trong **Prometheus Pod đó**, đánh giá `for`, evaluation interval, labels và source metrics. Nếu Firing rồi mà không notify, chuyển sang Alertmanager routing, silences và notifications.

### 16.9. Điều kiện đóng incident

Một incident “đã sửa ServiceMonitor” chỉ hoàn tất khi:

1. CR nguồn có selector/namespace/port đúng.
2. Generated Secret đã có job (hoặc ConfigMap đã có rule).
3. Live config/rules API đã tải nội dung tương ứng.
4. Targets có state kỳ vọng trong SD/Targets, hoặc rule group có state kỳ vọng trong Rules.
5. Với target scrape, `up=1` và một metric ứng dụng cần thiết có samples.
6. Với rule, recording series/alert Pending/Firing đúng logic; Alertmanager notification được kiểm tra nếu thuộc mục tiêu.
7. Không có thêm targets/rules ngoài phạm vi mong muốn do mở selector quá rộng.
8. Config/rule changes được lưu ở nguồn Git/Helm theo quy trình và có rollback.

## 17. Bảng lỗi thường gặp để tra cứu

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng quyết định |
| --- | --- | --- |
| CR tồn tại, Secret thiếu job | Prometheus CR selector không match metadata labels | Đối chiếu CR selector và monitor labels |
| Monitor ở namespace apps, CR ở monitoring | Namespace selector chỉ namespace monitoring | Live CR `serviceMonitorNamespaceSelector` |
| ServiceMonitor có label `team` nhưng chart đòi `release` | Helm chart sinh release selector | `kubectl get prometheus -o yaml` |
| Helm values ghi all, CR thực có matchLabels | Chart version/template/drift | `helm get manifest` vs live CR |
| Selector null nhưng mong chọn tất cả | Null resource selector không chọn objects | Operator API reference và CR |
| Selector rỗng nhưng chỉ thấy một namespace | Namespace selector null | Live namespace selector |
| Job có, Service Discovery không có target | Service metadata labels không match | ServiceMonitor.spec.selector vs Service.metadata.labels |
| Service có, EndpointSlice rỗng | Service.spec.selector/Pods readiness sai | Get Service/Pod/EndpointSlice |
| Target candidate bị drop | Service port name sai hoặc relabel keep/drop | Discovered labels + dropped targets + generated config |
| Job không có target cross-namespace | namespaceSelector/ignoreNamespaceSelectors/RBAC | CR + monitor + Prometheus SD logs |
| Target active nhưng `up=0` | HTTP/network/auth/path/timeout | Targets Last Error |
| Target `up=1`, app metric trống | Metric absent, regex/relabel drop, labels khác | Exporter output + post-relabel samples |
| PodMonitor không có job | `podMonitorSelector`/namespace không match | Prometheus CR và PodMonitor labels |
| PodMonitor job có, không có target | Pod labels hoặc container port name sai | Pod spec và podMetricsEndpoints |
| PrometheusRule CR có, rulefiles không | `ruleSelector`/namespace/rejection | CR selectors, Events, generated ConfigMaps |
| Rule ConfigMap có, Prometheus Rules thiếu | Mount/reloader/reload lỗi | generated rule_files + live rules API |
| Rule ở Rules nhưng Inactive | Expression không đúng hoặc source series vắng | PromQL evaluated result |
| Rule Pending mãi | Expression không liên tục đúng trong `for` | Rule state/time series |
| Alert Firing, không notify | Alertmanager route/silence/network | Prometheus Alerts và Alertmanager UI |
| Reconcile liên tục failed | Operator RBAC, invalid resource hoặc API error | Operator logs/events |
| Reload thất bại | Config/rules parse, reloader, mount | Prometheus + reloader logs, reload metric |
| Hàng loạt target mới sau selector `{}` | Chọn quá rộng các monitors | So config job count/cardinality trước/sau |

Lưu ý một lỗi có thể tạo nhiều triệu chứng; cần lần theo **đường ống của đúng resource** thay vì thay nhiều selectors đồng thời.

## 18. Thực hành lab không gây gián đoạn production

**Chỉ làm các thao tác tạo/sửa/xóa resources trong lab hoặc staging có quyền.** Không phá quan hệ giữa Service/monitor/rules trên production để thử giả thuyết.

### Lab A — ServiceMonitor chưa được chọn

1. Tạo Service, exporter và ServiceMonitor có `metadata.labels.team=checkout`.
2. Đặt Prometheus CR `serviceMonitorSelector.matchLabels.team=payments`.
3. Xem generated Secret: không có job của ServiceMonitor.
4. Sửa label trong lab cho khớp.
5. Xác minh job xuất hiện trong Secret, sau đó trong live config.
6. Kiểm tra SD/Targets và `up`.
7. Ghi bằng chứng cho từng giai đoạn; rollback cấu hình thử.

**Tiêu chí đạt:** học viên xác định được lỗi selector ở **metadata.labels của ServiceMonitor**, không ở Service/Pod.

### Lab B — Hai namespace selectors khác nhau

1. Đặt Prometheus ở `monitoring`, ServiceMonitor ở `apps` và Service cũng ở `apps`.
2. Để `serviceMonitorNamespaceSelector` null, chỉ dùng `serviceMonitorSelector: {}`.
3. Xác minh monitor không được chọn vì namespace scope.
4. Dùng selector namespace có nhãn khớp (hoặc `{}` trong lab), chờ reconcile.
5. Đổi riêng `ServiceMonitor.spec.namespaceSelector` để thấy nó chọn **Service namespaces**, không phải nơi Prometheus chọn monitor CR.

**Tiêu chí đạt:** phân biệt hai selectors namespace của hai tầng.

### Lab C — Service port khác container port

1. Service port name = `metrics`, targetPort = `http-metrics`.
2. Đặt ServiceMonitor endpoints.port sai thành `http-metrics`.
3. Quan sát job có trong config nhưng targets bị drop/vắng.
4. Đặt lại `endpoints.port=metrics`.
5. Kiểm tra Active Targets/Last Scrape/`up`.

**Tiêu chí đạt:** hiểu Port field của ServiceMonitor dùng **Service port name**.

### Lab D — PodMonitor khác ServiceMonitor

1. Tạo PodMonitor chọn Pods với label `app.kubernetes.io/name=checkout`.
2. Đặt `podMetricsEndpoints.port=http-metrics`.
3. Kiểm tra Prometheus.spec.podMonitorSelector/NamespaceSelector.
4. So việc PodMonitor tìm Pods trực tiếp với ServiceMonitor tìm Services.
5. Thử thay đổi Service metadata labels trong lab: PodMonitor có thể vẫn tìm đúng Pod nếu Pod labels không đổi.

**Tiêu chí đạt:** không dùng ServiceMonitor selector để sửa PodMonitor job.

### Lab E — Rule được chọn nhưng không firing

1. Tạo PrometheusRule lab có record `checkout:lab:constant=vector(1)`.
2. Dùng selector rule phù hợp.
3. Xem rulefiles ConfigMap, generated `rule_files` và Rules API.
4. Thử alert `expr: vector(0) == 1`: rule có trong Rules nhưng không firing.
5. Đổi thành `expr: vector(1)` trong lab, quan sát Pending rồi Firing sau `for`.
6. Không route thử nghiệm tới pager production.

**Tiêu chí đạt:** phân biệt “rule không load” và “rule active nhưng điều kiện false”.

### Lab F — Config-reloader và rollback

1. Ghi baseline generated Secret và live config hash/timestamp mà không in secrets.
2. Sửa ServiceMonitor hợp lệ ở staging, đo thời gian từ CR change đến Secret mới và live config mới.
3. Xem config-reloader/Prometheus logs và reload metric.
4. Thử cấu hình sai **trong lab** qua cơ chế được phép, quan sát admission/reconcile/reload errors.
5. Khôi phục phiên bản hợp lệ; xác nhận Targets/Rules trở lại và không tăng ngoài ý muốn.
6. Không xóa generated Secrets/ConfigMaps để ép Operator nhận thay đổi.

**Tiêu chí đạt:** nắm rõ ai sở hữu mỗi config và biết cách rollback tại nguồn thay vì patch output.

## 19. Câu hỏi thực hành có đáp án

### Câu 1 — Có ServiceMonitor thì có target ngay?

Một ServiceMonitor đã hiện trong `kubectl get servicemonitor -A`. Có thể kết luận Prometheus đang scrape ứng dụng chưa?

**Đáp án:** Chưa. Prometheus CR phải chọn monitor/namespace; Operator phải sinh config; config phải reload; Service/Pod/Endpoint phải được discovery, relabel và scrape thành công.

### Câu 2 — ServiceMonitor và Pod labels

ServiceMonitor `spec.selector.matchLabels.app=checkout`, Pod có label `app=checkout`, nhưng Service metadata thiếu label đó. Job có thể không có target không?

**Đáp án:** Có. ServiceMonitor chọn **Service.metadata.labels**, không chọn Pod labels trực tiếp. Sửa Service labels theo chính sách hoặc dùng PodMonitor nếu muốn chọn Pod trực tiếp.

### Câu 3 — Service selector

Service có `metadata.labels.app=checkout` nhưng `spec.selector.app=wrong`, không có ready EndpointSlice addresses. Prometheus có thể không scrape được vì sao?

**Đáp án:** ServiceMonitor chọn được Service nhưng Kubernetes không gắn Pods đúng vào Service; cần sửa Service.spec.selector/Pod labels và kiểm tra EndpointSlices/readiness.

### Câu 4 — Port của ServiceMonitor

Service port tên `metrics`, container port tên `http-metrics`. ServiceMonitor dùng `endpoints.port=http-metrics`. Sửa thành gì?

**Đáp án:** `endpoints.port=metrics` vì nó tham chiếu **tên Service port**, không phải container port.

### Câu 5 — Port của PodMonitor

Pod port tên `http-metrics`, Service port tên `metrics`. PodMonitor `podMetricsEndpoints.port` nên là gì?

**Đáp án:** `http-metrics` vì PodMonitor chọn Pod/container port name.

### Câu 6 — Hai lớp namespace

Prometheus ở `monitoring`, ServiceMonitor ở `apps`, Service cũng ở `apps`. Prometheus CR có `serviceMonitorSelector: {}` nhưng không khai báo serviceMonitorNamespaceSelector. Vì sao monitor có thể chưa được chọn?

**Đáp án:** Namespace selector null chỉ xét monitor CRs trong namespace **monitoring**; `{}` ở resource selector chỉ chọn tất cả **trong scope đó**.

### Câu 7 — Khác biệt null và rỗng

Trong Prometheus CR, `serviceMonitorSelector: null` và `serviceMonitorSelector: {}` có giống nhau?

**Đáp án:** Không. Null resource selector không chọn objects; selector rỗng chọn tất cả objects thuộc namespace scope. Khi cả bốn scrape selectors null có thêm unmanaged-mode behavior cũ, đã deprecated.

### Câu 8 — NamespaceSelector của ServiceMonitor

Muốn ServiceMonitor ở `monitoring` scrape Services ở namespace `apps`, trường nào dùng?

**Đáp án:** `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` (nếu được phép), và Service selector phải khớp Service ở `apps`. Ngoài ra Prometheus CR phải chọn ServiceMonitor CR ở `monitoring`.

### Câu 9 — Helm release label

Helm render Prometheus CR với `serviceMonitorSelector.matchLabels.release=monitoring-stack`; ServiceMonitor có mỗi `team=payments`. Vì sao không có job?

**Đáp án:** CR không chọn monitor vì thiếu metadata label `release=monitoring-stack`; cần thống nhất label/selector ở nguồn Helm. Không đổi chart selector theo hướng global all khi chỉ muốn một monitor mà chưa cân nhắc phạm vi.

### Câu 10 — Values khác rendered CR

Helm values ghi selector rỗng nhưng live Prometheus CR vẫn match release label. Nên tin nguồn nào để giải thích Operator đang chọn gì?

**Đáp án:** **Live Prometheus CR** là selector Operator thực thấy; so thêm Helm rendered manifest và chart version để tìm nơi biến đổi hoặc drift.

### Câu 11 — Secret nào?

Prometheus CR `k8s` ở namespace `monitoring`. Theo Operator thông thường, generated config Secret có tên nào/key nào?

**Đáp án:** Secret `prometheus-k8s` ở `monitoring`, key `prometheus.yaml.gz`. Kiểm tra thực tế vì unmanaged config hoặc naming tùy resource state có thể ảnh hưởng.

### Câu 12 — Secret có job mà Targets không có

Generated Secret chứa job `serviceMonitor/apps/checkout/0` nhưng Targets không có checkout. Có thể kết luận selector Prometheus CR không chọn monitor không?

**Đáp án:** Không. Operator đã sinh job; cần xem live config, Service Discovery, Service labels, named port, EndpointSlices, target relabeling và RBAC Prometheus.

### Câu 13 — Secret mới, live config cũ

Operator sinh job mới nhưng `/api/v1/status/config` không chứa. Nên kiểm tra gì?

**Đáp án:** Volume projection, config-reloader logs, Prometheus reload logs/metrics và đúng Pod/shard. Không sửa tay generated Secret.

### Câu 14 — Job có nhưng bị relabel drop

Một target xuất hiện trong Dropped targets và có discoveredLabels đúng. `up=0` cho target ấy có được tạo không?

**Đáp án:** Không nếu nó không active/scraped. Cần sửa relabel keep/drop và kiểm tra target selection, không chờ `up==0`.

### Câu 15 — Target Active và DOWN

Targets hiển thị checkout với health DOWN và `lastError: context deadline exceeded`. Đó là lỗi selector hay lỗi scrape?

**Đáp án:** Là lỗi scrape/connectivity sau discovery; kiểm tra timeout, network policy, app/metrics endpoint, Service mesh và resource pressure.

### Câu 16 — up=1 nhưng metric app không có

`up=1`, `scrape_samples_scraped` lớn hơn nhiều so với `scrape_samples_post_metric_relabeling`, còn app metric trống. Lý do khả dĩ?

**Đáp án:** `metricRelabelings` lọc mẫu trước local ingestion, hoặc metric name/labels khác. Không phải lỗi chọn ServiceMonitor nếu target đã UP.

### Câu 17 — PodMonitor ở namespace khác

Prometheus CR `podMonitorSelector: {}` nhưng `podMonitorNamespaceSelector: null`. PodMonitor ở `apps`, Prometheus ở `monitoring`. Nó được chọn không?

**Đáp án:** Không theo namespace scope mặc định. Cần cho phép namespace chứa PodMonitor rồi match metadata labels.

### Câu 18 — Rule metadata labels

Prometheus CR `ruleSelector.matchLabels.team=payments`; PrometheusRule metadata `team=checkout`, nhưng alert spec.labels có `team=payments`. Rule có được chọn không?

**Đáp án:** Không. Operator chọn bằng **PrometheusRule.metadata.labels**, không phải labels của alert.

### Câu 19 — Rulefiles ConfigMap

PrometheusRule đã được chọn. Nội dung rule được Operator đặt ở đâu?

**Đáp án:** Thường ở generated rulefiles **ConfigMaps** có tên dạng `prometheus-NAME-rulefiles-N`; generated Secret có `rule_files` trỏ đường mount. Tên/số ConfigMaps tùy version.

### Câu 20 — Rulefiles có nhưng Rules thiếu

Rule ConfigMap có nội dung nhưng Prometheus Rules API không thấy group. Kiểm tra gì?

**Đáp án:** `rule_files` globs, Pod volume mount, config-reloader, Prometheus reload/parse errors và đúng Pod. Chưa phải lý do sửa PromQL expression của alert.

### Câu 21 — Rule được load nhưng không firing

Rule tồn tại trên trang Rules, alert trong nhóm Inactive. Có chứng minh Operator bỏ qua PrometheusRule không?

**Đáp án:** Không. Rule đã load; expression có thể không trả series, condition false hoặc `for` chưa đủ. Chạy expression trong Prometheus đúng instance.

### Câu 22 — Alert Firing nhưng không page

Prometheus trang Alerts cho thấy Firing. Alertmanager không notify. Nên kiểm tra selector ServiceMonitor hay Alertmanager trước?

**Đáp án:** Kiểm tra Alertmanager routing/silences/inhibition, receiver auth/network và alert labels trước. Không sửa scrape selector khi alert đã Firing.

### Câu 23 — promtool check rules

Có thể đưa nguyên manifest Kubernetes `kind: PrometheusRule` vào `promtool check rules` để kiểm tra như rulefile Prometheus không?

**Đáp án:** Không theo định dạng trực tiếp. `promtool` mong file rules có top-level `groups:`; cần trích/convert `spec.groups` hoặc kiểm tra rulefiles generated.

### Câu 24 — RBAC hai ServiceAccounts

Operator có quyền list ServiceMonitor và ghi Secret. Prometheus Pod thiếu quyền watch EndpointSlices ở apps. Generated config có thể tồn tại mà target vẫn vắng không?

**Đáp án:** Có. Operator và Prometheus là **hai thành phần với quyền riêng**. Prometheus Kubernetes SD không có quyền có thể không tạo target dù job hợp lệ.

### Câu 25 — Dùng cú pháp chart cũ

Một hướng dẫn chỉ dùng `serviceMonitorSelectorNilUsesHelmValues: false`, nhưng chart đã nâng cấp qua phiên bản 63.x. Nên làm gì?

**Đáp án:** Đọc upgrade guide của chart version, kiểm tra rendered Prometheus CR và dùng schema values phù hợp. Không giả định biến cũ còn tác dụng.

### Câu 26 — Lỗi invalid CR

Một PrometheusRule bị validation webhook từ chối khi apply. Có thể tìm object này bằng `kubectl get prometheusrule` sau đó không?

**Đáp án:** Không nếu API server không lưu resource. Cần xem output của admission request, webhook/Operator logs; Events của object có thể không tồn tại.

### Câu 27 — Operator Event không còn

Không thấy Kubernetes Event báo reject. Có thể chứng minh Operator không từng từ chối resource không?

**Đáp án:** Không. Events có TTL và có thể không phát nếu webhook chặn trước persistence. Xem Operator logs/metrics và cấu hình thật.

### Câu 28 — Helm đổi selector sang tất cả

Thay `serviceMonitorSelector: {}` và `serviceMonitorNamespaceSelector: {}` có chắc là sửa tốt nhất không?

**Đáp án:** Không. Nó có thể chọn hàng loạt monitors ngoài dự kiến, làm tăng targets/cardinality và vượt tenant policy. Cần khắc phục nhãn/namespace cụ thể theo ownership.

### Câu 29 — Reload success bằng 1

`prometheus_config_last_reload_successful=1`, vậy mọi ServiceMonitor đều được chọn và mọi rule đều firing?

**Đáp án:** Không. Chỉ biết lần reload gần nhất hợp lệ. Cần kiểm tra selectors, generated config, targets/rules API và trạng thái thực.

### Câu 30 — Khi nào có thể kết thúc sự cố?

Người vận hành thấy monitor job trong Secret và rulefiles ConfigMap có tên checkout. Có đủ để đóng incident?

**Đáp án:** Chưa. Phải xác minh live config/rules được load, target active/UP hoặc rule evaluated đúng, dữ liệu/alert ở đúng nơi sử dụng và không thu thập vượt phạm vi.

## 20. Checklist thực tế khi đích hoặc rule không xuất hiện

### Khoanh đúng resource và selectors

- [ ] Xác định đúng cluster, context, namespace, Prometheus CR, Pod/shard/replica.
- [ ] Xác định tài nguyên là ServiceMonitor, PodMonitor, Probe, ScrapeConfig hay PrometheusRule.
- [ ] Kiểm tra object tồn tại với `kubectl get`, không suy từ Helm template đã tạo.
- [ ] Đọc **live Prometheus CR**, không chỉ Helm values.
- [ ] Hiểu resource selector null khác selector rỗng `{}`.
- [ ] Hiểu namespace selector null giới hạn namespace của Prometheus CR.
- [ ] Không vô tình bật unmanaged mode cũ với bốn scrape selectors null.
- [ ] So `serviceMonitorSelector` với `ServiceMonitor.metadata.labels`.
- [ ] So `serviceMonitorNamespaceSelector` với namespace metadata labels.
- [ ] So `podMonitorSelector` và namespace selector tương ứng.
- [ ] So `ruleSelector` và `ruleNamespaceSelector` với PrometheusRule CR.
- [ ] Không dùng alert labels để sửa lỗi chọn PrometheusRule.
- [ ] Xem `spec.paused` và `ignoreNamespaceSelectors` nếu có.
- [ ] Kiểm tra Operator watch scope/RBAC, Events và rejected resources.

### Cấu hình do Operator sinh và config live

- [ ] Xác minh Secret `prometheus-CRNAME` và key `prometheus.yaml.gz`.
- [ ] Giải mã chỉ phần scrape job liên quan; không lộ secrets.
- [ ] Tìm monitor/namespace/job trong `scrape_configs` generated.
- [ ] So generated Secret với `/api/v1/status/config` của đúng Pod.
- [ ] Kiểm tra container `config-reloader` và Prometheus logs khi live config khác Secret.
- [ ] Xem `prometheus_config_last_reload_successful` và timestamp.
- [ ] Không sửa generated Secret để ép config tạm thời.
- [ ] Xác minh rulefiles ConfigMaps khi PrometheusRule được chọn.
- [ ] Xem `rule_files` paths/mounts trong generated config.
- [ ] So generated rulefiles với `/api/v1/rules` và trang Rules.
- [ ] Không chạy `promtool check rules` trực tiếp trên Kubernetes CR wrapper.

### Service Discovery, ports và scrape

- [ ] `ServiceMonitor.spec.selector` match **Service.metadata.labels**, không phải Pod labels.
- [ ] `ServiceMonitor.spec.namespaceSelector` chọn đúng namespace của Services.
- [ ] `Service.spec.selector` match Pod labels.
- [ ] Service có EndpointSlices với addresses/ports phù hợp.
- [ ] `ServiceMonitor.endpoints.port` match **Service port name**.
- [ ] `PodMonitor.podMetricsEndpoints.port` match named Pod/container port.
- [ ] Đọc Service Discovery và Dropped targets, không chỉ Targets Active.
- [ ] Xem discoveredLabels và labels sau relabel.
- [ ] Biết target bị drop không tự sinh series `up=0`.
- [ ] Với Active DOWN, xem Last Error, scheme, path, TLS, network policy và limits.
- [ ] Kiểm tra quyền list/watch Kubernetes SD của **Prometheus ServiceAccount**.
- [ ] Không nhầm Operator RBAC với Prometheus Pod RBAC.
- [ ] Khi `up=1` nhưng business metric thiếu, kiểm tra metric relabeling và metric name.

### Rules và Helm chart

- [ ] Phân biệt rule CR không được chọn, không load, evaluate false và firing không notify.
- [ ] Kiểm tra PrometheusRule metadata labels, nhóm rules và PromQL syntax.
- [ ] Dùng Events/Operator logs khi rule bị reject.
- [ ] Xem rule group evaluation metrics nếu rule chậm/lỗi.
- [ ] Kiểm tra Alertmanager routes/silences khi alert đã Firing.
- [ ] Đọc Helm chart version và release; không suy selector từ release label mặc định.
- [ ] Kiểm tra các flags Helm selectors đã deprecated sau chart upgrade.
- [ ] So Helm values → rendered manifest → live CR → generated config → active config.
- [ ] Không mở selector toàn cluster chỉ để chữa một mismatch nhỏ.

### Kiểm chứng trước khi đóng sự cố

- [ ] Có bằng chứng job/rule trong generated output và live Prometheus.
- [ ] Target active/UP hoặc rule loaded/evaluated theo mục tiêu.
- [ ] Metric ứng dụng và rule output có dữ liệu đúng labels trong PromQL.
- [ ] Không có targets/rules ngoài scope vừa bị thêm do selector mở quá rộng.
- [ ] Không phát sinh bùng nổ cardinality, mẫu scrape hay rule-evaluation cost.
- [ ] Có owner, thay đổi nguồn Git/Helm, canary, rollback và diff trước/sau.
- [ ] Hoàn thành thí nghiệm tương tự trong lab nếu phải thay đổi lớn trên production.

**Điểm cốt lõi:** Hãy kiểm tra đường ống theo thứ tự **Prometheus CR chọn resource → Operator sinh Secret/ConfigMap → config-reloader tải vào Prometheus → service discovery/relabeling hoặc rule evaluation**. Cùng một triệu chứng “không thấy target/rule” có thể bắt nguồn từ các tầng khác nhau. Đối chiếu **generated config và live config** giúp phân biệt “Operator không chọn” với “Prometheus chưa tải” và “Prometheus đã tải nhưng discovery/rule expression chưa tạo kết quả”. Không chỉnh tay tài nguyên Operator quản lý; sửa đúng manifest/Helm source, giữ đúng namespace/labels/ports và xác minh bằng dữ liệu thực.

## Tài liệu tham khảo

- [Prometheus Operator — Troubleshooting: ServiceMonitor được chọn, generated Secret, Events và targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — API Reference: Prometheus, ServiceMonitor, PodMonitor, PrometheusRule và selectors](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Design: reconciliation, resource selectors, null và empty selectors](https://prometheus-operator.dev/docs/getting-started/design/)
- [Prometheus Operator — Getting Started: ServiceMonitor và PodMonitor](https://prometheus-operator.dev/docs/developer/getting-started/)
- [Prometheus Operator — Alerting Routes: ruleSelector và ruleNamespaceSelector](https://prometheus-operator.dev/docs/developer/alerting/)
- [Prometheus Operator — RBAC requirements](https://prometheus-operator.dev/docs/platform/rbac/)
- [Prometheus Operator — Custom configuration, unmanaged mode và additional scrape configs](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/custom-configuration.md)
- [kube-prometheus-stack — UPGRADE.md: changes to SelectorNilUsesHelmValues in chart 63.x](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
- [kube-prometheus-stack — README and chart values](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
- [Prometheus — HTTP API: Targets, Status Config, Rules và Alerts](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Configuration and rule files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alerting rules and recording rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — PromQL functions and absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Authorization overview and RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
