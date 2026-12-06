# PrometheusRule để quản lý quy tắc ghi hoặc cảnh báo

## 1. Bài toán: đã tạo YAML nhưng tại sao Prometheus không có quy tắc?

Nhóm platform vận hành Prometheus trong Kubernetes và cần hai việc: tính trước tốc độ HTTP requests để dashboard không chạy PromQL nặng lặp lại, và phát cảnh báo khi tỷ lệ lỗi HTTP vượt ngưỡng. Trên máy ảo, họ từng viết:

~~~yaml
groups:
  - name: checkout.rules
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
~~~

Sau đó cấu hình `rule_files` trỏ tới tệp YAML ấy. Nhưng cluster mới dùng **Prometheus Operator** và Helm chart có sẵn; sửa tay cấu hình trong Pod không bền vững vì lần reconcile/deploy sau có thể ghi đè. Họ tạo một tài nguyên Kubernetes tên `PrometheusRule` thay thế — `kubectl apply` báo thành công — rồi mở giao diện `/rules` và **không tìm thấy quy tắc nào**.

Vấn đề có thể không nằm ở biểu thức PromQL. Một tài nguyên `PrometheusRule` phải đi qua **nhiều lớp lựa chọn và đồng bộ**:

1. Kubernetes API server có nhận CRD `PrometheusRule` không?
2. Object có ở **namespace đúng** không?
3. `Prometheus.spec.ruleNamespaceSelector` có chọn namespace ấy không?
4. `Prometheus.spec.ruleSelector` có chọn **metadata.labels** của object không?
5. Operator có reconcile và tạo/mount cấu hình rules không?
6. Prometheus có nạp, đánh giá group/rule và trả chúng qua `/rules` hay không?
7. Biểu thức có **dữ liệu đầu vào** và điều kiện alert có đạt mức `pending/firing` không?

Một `kubectl apply` thành công chỉ chứng minh API server chấp nhận resource; **không** chứng minh Prometheus đã chọn hay thực thi rule.

Bài thuộc chương **Kubernetes** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu module là vận hành Prometheus từ thu thập time-series/scrape/discovery/relabeling, thiết kế labels và PromQL đến recording/alerting rules, local TSDB, Grafana và tối ưu cardinality/hiệu năng. Bài tập trung vào cách quản lý **quy tắc ghi (recording)** và **quy tắc cảnh báo (alerting)** bằng tài nguyên Kubernetes declarative, liên kết với toàn bộ đường dữ liệu trên.

**Kết quả cần đạt:**

- Phân biệt `PrometheusRule` CRD với tệp rule YAML thuần, `Prometheus` CR, `ServiceMonitor`/`PodMonitor` và `AlertmanagerConfig`.
- Viết một object `monitoring.coreos.com/v1, kind: PrometheusRule` chứa cả `record` và `alert` hợp lệ.
- Hiểu `spec.groups[]`, `interval`, `rules[]`, `expr`, `for`, `labels` và `annotations`.
- Kiểm chứng chính xác `ruleSelector` + `ruleNamespaceSelector`, bao gồm khác biệt giữa `null` và `{}`.
- Vận hành vòng đời GitOps/Helm, validation, reconcile, rule reload, alert states và routing.
- Phân biệt lỗi **rule không được chọn**, **rule được nạp nhưng không có dữ liệu**, **alert đang pending**, **alert firing nhưng chưa có thông báo**.
- Viết recording rules có cardinality hữu hạn và alerting rules tránh false positives do thiếu telemetry.
- Thực hành lab an toàn trên cluster đã có Prometheus Operator; không tự sửa hệ thống production.

## 2. PrometheusRule là gì, nằm ở đâu trong kiến trúc?

### 2.1. Một Custom Resource do Prometheus Operator quản lý

`PrometheusRule` là **Kubernetes Custom Resource** (CR), được định nghĩa bởi CRD `prometheusrules.monitoring.coreos.com`. Một object chứa các **rule groups** và **recording/alerting rules** cần được Prometheus hoặc ThanosRuler đánh giá, phụ thuộc selectors và loại rule engine.

~~~text
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-observability
  namespace: monitoring
spec:
  groups: [...]
~~~

Nhóm fields của object Kubernetes là `apiVersion`, `kind`, `metadata`, `spec`. Đây **không** phải tệp rules YAML gốc mà Prometheus đọc trực tiếp từ `rule_files`. Operator chịu trách nhiệm chuyển rule resources được chọn thành nội dung cấu hình cho Prometheus quản lý.

### 2.2. Dòng điều khiển và dòng dữ liệu

~~~mermaid
flowchart TB
    DEV["GitOps / Helm / kubectl"] --> API["Kubernetes API"]
    API --> PR["PrometheusRule objects"]
    API --> PCR["Prometheus CR"]
    PR --> OP["Prometheus Operator"]
    PCR --> OP
    OP --> SEL["ruleSelector + ruleNamespaceSelector"]
    SEL --> CFG["Generated rule files / volumes"]
    CFG --> RELOAD["Prometheus reload / rule manager"]
    EXPORT["Application /metrics"] --> S["Prometheus scrape + local TSDB"]
    S --> RELOAD
    RELOAD --> REC["Recording result → TSDB"]
    RELOAD --> AL["Alert state: inactive / pending / firing"]
    AL --> AM["Alertmanager notification routing"]
    REC --> Q["PromQL / Grafana"]
~~~

**Hai đường khác nhau:**

- **Control plane:** GitOps → API server → Operator selectors/reconcile → rule files → rule manager.
- **Data plane:** exporter/ServiceMonitor → scrape → TSDB → rule evaluation → new samples hoặc alerts.

Một rule được nạp **không tự tạo** metric input. Nếu biểu thức tham chiếu `http_requests_total` mà hệ thống không scrape metric đó, recording rule có thể tạo **không có output series**; alert tương ứng cũng có thể không kích hoạt.

### 2.3. So sánh các tài nguyên thường gặp

| Tài nguyên | Mục đích | Có tạo rule không? |
| --- | --- | --- |
| `Prometheus` CR | Khai báo Prometheus instances và selectors, storage, replicas, rule configuration | Không chứa nội dung `groups[]` trực tiếp theo mẫu `PrometheusRule` |
| `PrometheusRule` CR | Định nghĩa recording/alerting rule groups | **Có**, khi được selector chọn và rule engine nạp |
| `ServiceMonitor` CR | Chọn Services/ports/paths để scrape | **Không**; cung cấp scrape config |
| `PodMonitor` CR | Chọn Pods để scrape | **Không**; cung cấp scrape config |
| `ScrapeConfig` CR | Khai báo scrape configurations linh hoạt (tùy phiên bản) | Không |
| `AlertmanagerConfig` CR | Routing/receivers/inhibition theo khả năng Operator/version | **Không** định nghĩa biểu thức PromQL |
| `Alertmanager` CR | Triển khai Alertmanager | Không định nghĩa điều kiện PromQL |
| `ThanosRuler` CR | Quy định một rule engine trong kiến trúc Thanos | Có thể chọn `PrometheusRule` theo selectors riêng |
| ConfigMap chứa tệp rule tự quản | Tệp YAML thô được mount/sử dụng nếu Prometheus cấu hình `rule_files` đúng | Có thể, nhưng không phải cơ chế CRD đang học |

**PrometheusRule không thay thế ServiceMonitor.** Một cái định nghĩa **cách tính/cảnh báo**; cái kia định nghĩa **cách lấy samples**. Chúng cần cùng tồn tại trong nhiều use cases.

### 2.4. Cơ chế quản lý mong muốn, không phải điều khiển Pod thủ công

Trên cluster dùng Operator, đừng chỉnh trực tiếp:

~~~text
/etc/prometheus/rules/*.yaml
/etc/prometheus/prometheus.yml
~~~

trong Pod rồi xem như đã triển khai. Operator có thể tái sinh file/config và workload rollouts. Quy trình bền vững là quản lý **Kubernetes resources** trong Git/Helm/kustomize, kiểm tra selectors, rồi quan sát Operator reconcile và Prometheus load.

## 3. Cấu trúc PrometheusRule và ý nghĩa từng trường

### 3.1. Ví dụ đầy đủ: recording và alerting trong một CR

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: monitoring
  labels:
    release: obs-stack
    team: payments
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",
                namespace="checkout"
              }[5m])
            )

    - name: checkout.alerting
      interval: 30s
      rules:
        - alert: CheckoutHighErrorRatio
          expr: |
            (
              sum by (namespace, service) (
                rate(http_requests_total{
                  job="checkout-api",
                  namespace="checkout",
                  status=~"5.."
                }[5m])
              )
              /
              sum by (namespace, service) (
                rate(http_requests_total{
                  job="checkout-api",
                  namespace="checkout"
                }[5m])
              )
            ) > 0.05
          for: 10m
          labels:
            severity: warning
            team: payments
          annotations:
            summary: "Tỷ lệ lỗi checkout vượt 5%"
            description: "Namespace {{ $labels.namespace }}, service {{ $labels.service }}; tỷ lệ lỗi hiện tại {{ $value | humanizePercentage }}"
~~~

**Điều kiện áp dụng:** đây là **mẫu nghiệp vụ**, không phải cấu hình copy vào cluster khi chưa có metric/nhãn tương thích. Nó giả định `http_requests_total` là Counter, có `status` với mã HTTP dạng `500`, có `namespace/service/job` theo thiết kế instrumentation, và không double-count HA replicas. Nếu nhãn `service` không tồn tại, nhóm `by(namespace,service)` sẽ có semantics khác; nếu denominator=0 hoặc series rỗng, phải có chính sách no-traffic/missing-data riêng.

Các giá trị `namespace=checkout` và `release=obs-stack` chỉ là ví dụ; thay theo selector/contract thực của Prometheus trên cluster. Không áp dụng quy tắc lỗi 5% trong production trước khi có traffic volume threshold, SLO/cadence rõ và review bởi service owner.

### 3.2. Phân biệt metadata của Kubernetes với labels của metrics/alerts

| Vị trí | Vai trò | Ví dụ |
| --- | --- | --- |
| `metadata.name` | Tên Kubernetes object | `checkout-rules` |
| `metadata.namespace` | Namespace chứa object | `monitoring` |
| `metadata.labels.release` | Nhãn **để Prometheus Operator chọn resource** | `obs-stack` |
| `spec.groups[].name` | Tên group trong rule engine | `checkout.recording` |
| `spec.groups[].rules[].record` | Tên metric **được tạo ra** | `service:http_requests:rate5m` |
| `spec.groups[].rules[].alert` | Tên alert rule/`alertname` | `CheckoutHighErrorRatio` |
| `spec.groups[].rules[].labels` | Các labels thêm/ghi đè vào **output rule/alert** | `severity`, `team` |
| `spec.groups[].rules[].annotations` | Nội dung mô tả/đường dẫn cho alert | `summary`, `description` |

Nhãn `metadata.labels.release` **không tự xuất hiện** trên mọi time series tạo bởi recording rule. Ngược lại, `labels.severity` của alert **không** được dùng để chọn PrometheusRule object. Đây là hai không gian labels khác nhau.

### 3.3. Rule group và chu kỳ đánh giá

~~~yaml
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: sum(rate(http_requests_total[5m]))
~~~

- `groups` là tập nhóm.
- `name` định danh group trong một Prometheus rule configuration.
- `interval` điều khiển tần suất đánh giá group; nếu bỏ, rule engine dùng `evaluation_interval` theo cấu hình Prometheus.
- `rules` là các recording/alerting rules trong nhóm; các rules trong cùng group được đánh giá **theo thứ tự**. Không dựa vào thứ tự giữa **các groups khác nhau** nếu có dependency.

Nếu recording rule B cần output từ recording rule A, đặt trong cùng group với thứ tự A trước B **khi đảm bảo tương thích cadence**, hoặc tách dependency có giám sát/khung thời gian rõ. Tránh các chuỗi dependencies sâu vì một rule chậm/No data sẽ lan lỗi.

### 3.4. `record` và `alert` loại trừ nhau

~~~yaml
# Recording rule:
- record: service:http_requests:rate5m
  expr: sum(rate(http_requests_total[5m]))

# Alerting rule:
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
  for: 5m
~~~

Một rule có **một trong hai** `record` hoặc `alert`, không được vừa là recording vừa là alert. `expr` là biểu thức PromQL cần evaluation; khi kết quả vector rỗng thì **không** có alert instance đang firing, và recording rule có thể không tạo series ở lần đánh giá đó.

### 3.5. `for`, `keep_firing_for` và trạng thái

Với alert:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
  for: 5m
  labels:
    severity: critical
~~~

Sau khi biểu thức trả về một vector element thỏa điều kiện:

~~~text
INACTIVE ── điều kiện có mặt ──> PENDING
PENDING  ── đủ for=5m ────────> FIRING
PENDING  ── điều kiện biến mất ─> INACTIVE
FIRING  ── điều kiện biến mất ─> INACTIVE (hoặc giữ trong khoảng keep_firing_for nếu cấu hình)
~~~

`for` là khoảng thời gian điều kiện phải tồn tại qua các evaluations; nó **không** có nghĩa alert gửi email sau chính xác năm phút kể từ khi exporter thật sự ngừng. Còn scrape interval, evaluation interval, Alertmanager grouping/routing và độ trễ mạng.

`keep_firing_for` là tùy chọn phụ thuộc phiên bản Prometheus/Operator: có thể duy trì trạng thái firing thêm một khoảng sau khi điều kiện biến mất để giảm flapping. Không đưa trường mới vào manifests cho Prometheus version cũ trước khi kiểm tra hỗ trợ.

### 3.6. `annotations` và template

~~~yaml
annotations:
  summary: "Checkout không ổn định"
  description: "Service {{ $labels.service }}: {{ $value | humanizePercentage }}"
  runbook_url: "https://runbooks.internal.example/checkout-errors"
~~~

Annotations hữu ích để đưa **ngữ cảnh và runbook** tới người trực. `$labels` đến từ **output của biểu thức sau aggregation**, không tự có mọi nhãn gốc; chẳng hạn `sum by(service)` bỏ `pod` nên `{{ $labels.pod }}` có thể rỗng. `$value` là giá trị biểu thức tại thời điểm đánh giá; với phép so sánh ngưỡng tỷ lệ dạng 0..1, `humanizePercentage` có thể hiển thị phần trăm hữu ích.

Không chèn tokens/secrets hoặc raw PII vào annotations; chúng có thể được gửi qua Alertmanager tới email/chat/pager.

## 4. Điều kiện tiên quyết trong Kubernetes

### 4.1. Có CRD và controller theo dõi

Các lệnh **chỉ đọc** trước khi làm lab:

~~~bash
kubectl version --client
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl api-resources --api-group=monitoring.coreos.com
kubectl get prometheus -A
kubectl get prometheusrules -A
~~~

Mong đợi:

- Có CRD `prometheusrules.monitoring.coreos.com`, group/version được cluster hỗ trợ.
- Có Prometheus Operator và ít nhất một `Prometheus` CR nếu muốn một engine đánh giá rules.
- Có RBAC đọc namespace/rules trong vùng chọn, và operator đã được cài/quan sát đúng namespaces.

**Không tìm thấy CRD**: `PrometheusRule` chỉ là một kiểu YAML không được Kubernetes biết; cần cài CRD và Operator bằng quy trình platform đã phê duyệt. **Có CRD nhưng không có Prometheus Operator**: Kubernetes vẫn lưu CR nhưng không có controller biến chúng thành rule files cho Prometheus.

### 4.2. Phân biệt kube-prometheus-stack với Operator “trần”

Một hệ thống dùng Helm `kube-prometheus-stack` thường đi kèm Prometheus Operator/CRDs, Prometheus CR, một số PrometheusRules, ServiceMonitors, Grafana/Alertmanager (tùy values). Nhưng:

- Helm release name tùy người cài.
- `release: ...` là quy ước label trong nhiều cấu hình **không phải chuẩn bắt buộc của mọi Prometheus Operator**.
- Chart có thể cấu hình `prometheus.prometheusSpec.ruleSelector`/`ruleNamespaceSelector` qua values, với những default/chart logic khác nhau.
- Prometheus CR và các CRDs vẫn chịu selectors/namespace rules **sau khi Helm render**.

Không đoán tên release là `prometheus` hay `kube-prometheus-stack`. Kiểm tra object thực tế trên cluster; nếu không có quyền xem Helm release, vẫn có thể đọc Prometheus CR và nhãn PrometheusRules thông qua `kubectl`.

### 4.3. Quyền thao tác tối thiểu

Để tạo PrometheusRule trong một namespace riêng, tài khoản triển khai chỉ cần nhóm permissions theo chính sách:

~~~text
apiGroup: monitoring.coreos.com
resource: prometheusrules
verbs: get, list, watch, create, update, patch, delete (chọn cần thiết)
scope: namespace được duyệt
~~~

Không cấp `cluster-admin` chỉ để quản lý rule. Người xem rules cần quyền đọc; pipeline GitOps có thể cần quyền ghi trong namespace ứng dụng; Operator có RBAC riêng để watch namespaces, cập nhật generated configuration và điều khiển Prometheus workload.

**RBAC cho người tạo CR không tự cấp quyền cho Operator**. Nếu Operator không watch được namespace hoặc resources, CR có thể tồn tại nhưng không được reconcile; cần platform owner kiểm tra deployment/permissions đúng.

### 4.4. Không làm lab bằng cách sửa Prometheus production

Lab trong bài có thể **đọc** Prometheus CR hiện có, nhưng việc sửa `ruleSelector` thành `{}` trên production có thể khiến Prometheus nạp **mọi PrometheusRule trong phạm vi namespace đã chọn**, kể cả rules thử nghiệm, sai điều kiện hoặc quá nặng.

Thực hành nên dùng **cluster hoặc Prometheus dành riêng cho đào tạo**, hoặc một namespace/rule metadata được platform owner cho phép mà Prometheus thử nghiệm đã select. Nếu không có môi trường phù hợp, chỉ chạy validation tĩnh với manifests, không tạo alert cố ý firing ở hệ thống đang vận hành.

## 5. Hai selectors quyết định Prometheus có nhận rule không

### 5.1. `ruleSelector` chọn đối tượng PrometheusRule theo metadata labels

Trên `Prometheus` CR:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability-lab
  namespace: monitoring
spec:
  ruleSelector:
    matchLabels:
      release: obs-stack
~~~

Điều này chọn các `PrometheusRule` có:

~~~yaml
metadata:
  labels:
    release: obs-stack
~~~

trong **những namespaces đã được `ruleNamespaceSelector` chọn**. Một rule object có labels:

~~~yaml
metadata:
  labels:
    team: payments
~~~

nhưng thiếu `release: obs-stack` sẽ **không được chọn**, dù nó có cùng namespace và rule PromQL hoàn toàn đúng.

### 5.2. `ruleNamespaceSelector` chọn những namespaces được duyệt

~~~yaml
spec:
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
~~~

Chỉ namespaces có **Kubernetes Namespace metadata label** `monitoring-rules=enabled` được xét khi tìm PrometheusRule objects. Nó **không** chọn theo label trên PrometheusRule object.

Một namespace phù hợp:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-observability
  labels:
    monitoring-rules: "enabled"
~~~

Sau khi namespace được chọn, Operator còn áp dụng `ruleSelector` lên **PrometheusRule metadata.labels**. Hai điều kiện là **giao** (AND), không phải “namespace phù hợp HOẶC object labels phù hợp”.

### 5.3. `null` khác `{}` — bẫy quan trọng

Theo API reference chính thức của Prometheus Operator:

| Selector trong Prometheus CR | `null`/không khai báo | `{}` (label selector rỗng) | `matchLabels` |
| --- | --- | --- | --- |
| `ruleSelector` | **Không chọn PrometheusRule object nào** | Chọn **tất cả** PrometheusRule objects trong namespaces được chọn | Chọn các objects khớp labels |
| `ruleNamespaceSelector` | Chỉ tìm trong **namespace của chính Prometheus CR** | Tìm trong **tất cả namespaces mà Operator có thể quan sát** | Chỉ namespaces khớp labels |

Đặc biệt, hai loại “null” **không có cùng ý nghĩa**. Đừng tự suy rằng thiếu `ruleSelector` tương đương “chọn mọi rule”; cũng đừng mở `ruleNamespaceSelector: {}` trong production chỉ để chữa “No rules”.

**Lưu ý về Helm:** template/chart có thể render từ values thành object không giống bạn suy nghĩ. Hãy đọc **Prometheus CR sau khi được tạo**, không chỉ đọc values file trước render.

### 5.4. Ví dụ selector và kết quả

Giả sử:

~~~yaml
# Prometheus CR trong namespace monitoring
spec:
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
  ruleSelector:
    matchLabels:
      release: obs-stack
~~~

Các trường hợp:

| PrometheusRule namespace | Namespace có `monitoring-rules=enabled`? | PrometheusRule có `release=obs-stack`? | Được chọn? |
| --- | --- | --- | --- |
| `checkout` | Có | Có | **Có** |
| `payments` | Có | Không | **Không** |
| `tools` | Không | Có | **Không** |
| `monitoring` | Không | Có | **Không** nếu namespace selector chỉ lấy enabled |

Namespace của Prometheus **không tự là ngoại lệ** khi bạn đã đặt `ruleNamespaceSelector` dạng `matchLabels` và namespace ấy không khớp.

### 5.5. Phân biệt với ServiceMonitor selectors

`serviceMonitorSelector` và `serviceMonitorNamespaceSelector` quyết định **nguồn scrape**. `ruleSelector` và `ruleNamespaceSelector` quyết định **rule objects được đánh giá**. Chúng độc lập.

Bạn có thể gặp:

- ServiceMonitor được chọn, target `up=1`, nhưng PrometheusRule không được chọn → không có rule trên `/rules`.
- PrometheusRule được chọn và hiện trên `/rules`, nhưng ServiceMonitor không được chọn → rule có thể trả vector rỗng vì thiếu metric input.
- Cả hai được chọn, nhưng alert chưa firing do `for` hoặc biểu thức sai.

Điều tra theo đúng tầng thay vì đổi bừa tất cả selectors.

## 6. Từ tài nguyên Kubernetes đến rule đã nạp: vòng đời reconcile

### 6.1. Chuỗi trạng thái cần kiểm chứng

~~~mermaid
flowchart TD
    A["kubectl apply / GitOps sync"] --> B{"API server nhận PrometheusRule?"}
    B -->|Không| C["CRD/RBAC/schema/admission error"]
    B -->|Có| D{"Namespace selector chọn namespace?"}
    D -->|Không| E["Kiểm tra ruleNamespaceSelector"]
    D -->|Có| F{"Object label selector match?"}
    F -->|Không| G["Kiểm tra ruleSelector vs metadata.labels"]
    F -->|Có| H{"Operator reconcile/validate thành công?"}
    H -->|Không| I["Events / operator logs / generated config"]
    H -->|Có| J{"Prometheus reload và /rules có rule?"}
    J -->|Không| K["Rule volume / config-reloader / Prometheus logs"]
    J -->|Có| L{"PromQL có dữ liệu và alert điều kiện thỏa?"}
    L -->|Không| M["Input metrics / query / for / freshness"]
    L -->|Có| N["Recording series / firing alert"]
    N --> O{"Alertmanager nhận và route?"}
    O -->|Không| P["Alertmanager config / silence / labels / network"]
    O -->|Có| Q["Notification theo routing policy"]
~~~

Với một báo cáo “PrometheusRule không hoạt động”, cần hỏi **đang dừng ở bước nào**. Không quy mọi tình huống thành “Operator bug” hoặc “PromQL sai”.

### 6.2. Kubernetes object tồn tại

~~~bash
kubectl -n monitoring get prometheusrule checkout-rules -o yaml
kubectl -n monitoring describe prometheusrule checkout-rules
kubectl -n monitoring get events --field-selector \
  involvedObject.name=checkout-rules
~~~

Nếu `NotFound`, kiểm tra namespace/context và pipeline sync. Nếu resource tồn tại, xem `metadata.labels` và `spec.groups` sau quá trình Helm templating; Git values có thể khác object thực tế.

Kubernetes Event do Operator/admission tạo ra có thể cho biết resource bị từ chối vì cấu hình không hợp lệ. Event retention có giới hạn và không phải mọi lỗi đều tạo Event tồn tại mãi; cần đối chiếu logs và trạng thái Operator.

### 6.3. Xem Prometheus CR thật

~~~bash
kubectl -n monitoring get prometheus

# Thay PROM_NAME bằng tên thực tế.
kubectl -n monitoring get prometheus PROM_NAME -o yaml
~~~

Tìm:

~~~yaml
spec:
  ruleSelector:
    matchLabels:
      release: obs-stack
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: enabled
~~~

Đối chiếu object `PrometheusRule.metadata.labels` và `Namespace.metadata.labels`. Đừng đọc nhầm `spec.serviceMonitorSelector` rồi kết luận rule đã được chọn.

### 6.4. Operator có thể chọn rule nhưng từ chối vì lỗi ngữ nghĩa

Một CRD schema kiểm tra cấu trúc dữ liệu, nhưng không phải lúc nào cũng bắt được mọi lỗi PromQL hoặc rule group semantics. Prometheus Operator có admission webhook tùy cài đặt, có thể validate `PrometheusRule` khi CREATE/UPDATE; nếu webhook không được cài/không hoạt động, chỉ `kubectl apply --dry-run=server` **không đủ** chứng minh mọi biểu thức đúng.

Ví dụ:

~~~yaml
expr: sum(rate(http_requests_total[5m])
~~~

thiếu dấu `)`. Dữ liệu có thể bị webhook hoặc Operator reject, hoặc rule file bị Prometheus báo parse error nếu chuỗi lỗi lọt qua. Quy trình tốt là **promtool/CI validate trước**, admission validation nếu có, rồi reconcile/load checks sau deploy.

### 6.5. Rule files do Operator quản lý

Operator biến selected `PrometheusRule` objects thành files được Prometheus truy cập, thường qua generated ConfigMaps/volumes theo triển khai hiện đại. Config reloader hoặc cơ chế tương đương khiến Prometheus cập nhật cấu hình/rule files theo thay đổi. **Không đồng nhất “đã có ConfigMap” với “rule manager đã nạp thành công”.**

Kiểm tra qua Prometheus web UI:

~~~text
/rules   → các group/recording rules/alerting rules được nạp
/alerts  → trạng thái các alerts
/status  → phiên bản và trạng thái runtime
~~~

Hoặc HTTP API:

~~~text
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/query?query=...
~~~

Không dựa vào tên ConfigMap/Secret nội bộ của Operator như interface ổn định cho GitOps. Tên/vị trí/volume có thể thay đổi theo version hoặc chart.

### 6.6. Reload không phải điều kiện PromQL có dữ liệu

Sau khi `/rules` hiển thị một rule:

~~~yaml
- record: service:checkout_requests:rate5m
  expr: sum(rate(checkout_requests_total[5m]))
~~~

rule có thể được nạp bình thường nhưng chưa có recording samples vì:

- Input `checkout_requests_total` chưa tồn tại hoặc tên metric thực khác.
- Rate window `[5m]` chưa có đủ hai samples sau khi exporter vừa khởi động.
- Input bị `metric_relabel_configs` drop trước local ingest.
- Vector matching làm kết quả rỗng.
- Query có lỗi ngữ nghĩa/runtime (ví dụ mixed sample types) hoặc rule evaluation thất bại.

Tách **nạp cấu hình** và **đánh giá dữ liệu** thành hai phép kiểm độc lập.

## 7. Recording rules bằng PrometheusRule

### 7.1. Tại sao recording rules hữu ích?

Recording rule tính PromQL theo lịch và lưu kết quả thành **time series mới** trong local TSDB:

~~~text
Input counters → rate() → sum by(service) → ghi service:http_requests:rate5m
~~~

Grafana và downstream alerts có thể query recorded metric thay vì lặp lại truy vấn expensive trên nhiều raw series. Đổi lại, recording result có **cardinality riêng, storage cost, evaluation interval, freshness và độ phụ thuộc metric schema đầu vào**.

### 7.2. Ví dụ tính tốc độ request theo service

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-recording
  namespace: monitoring
  labels:
    release: obs-stack
    app.kubernetes.io/part-of: checkout-observability
spec:
  groups:
    - name: checkout.recording
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",
                namespace="checkout"
              }[5m])
            )
~~~

Đọc:

1. `rate()` được áp dụng cho từng **Counter series** để xử lý resets.
2. `sum by(namespace,service)` tổng hợp sau khi chuyển sang tốc độ.
3. Output series name là `service:http_requests:rate5m`, giá trị **requests/giây**.
4. Output labels giữ những nhãn trong `by(...)` cộng labels do rule chủ động thêm/ghi đè.
5. Evaluation interval 30s, không phải “metric được scrape mỗi 30s”; raw metric vẫn có cadence riêng.

### 7.3. Vì sao `rate` trước `sum`?

**Đúng:**

~~~promql
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
~~~

**Không nên thay bằng:**

~~~promql
rate(
  sum by (namespace, service) (
    http_requests_total
  )[5m]
)
~~~

Ví dụ thứ hai còn không đúng syntax nếu không dùng subquery phù hợp; ngay cả khi sửa bằng subquery, tổng Counters trước `rate()` có thể che reset của từng process, làm sai kết quả. Quy tắc nền tảng: với Counters, **rate từng series trước, aggregate sau**.

### 7.4. Naming convention và units

Quy ước phổ biến:

~~~text
service:http_requests:rate5m
job:http_request_errors:rate5m
namespace:pod_cpu_usage:rate5m
~~~

Tên nên thể hiện **phạm vi aggregation, metric nguồn và phép biến đổi**. Các dấu `:` hợp lệ trong Prometheus metric names truyền thống; tuân theo naming convention và rules của phiên bản thực. Không đặt cùng tên cho Counter raw và recorded Gauge rate vì ý nghĩa khác nhau.

`rate(metric[5m])` có **đơn vị trên giây**, mặc dù group đánh giá mỗi 30 giây. Không gọi output là “số requests trong 5 phút”.

### 7.5. Recording rule có thể làm mất thông tin cần cho alert

Nếu ghi:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

bạn đã bỏ `namespace`, `service`, `status`. Sau đó muốn tính riêng 5xx từ recorded metric này **không thể** khôi phục `status="500"` đã bị tổng hợp mất.

Muốn SLO 5xx, ghi **hai đầu vào cùng population**:

~~~yaml
spec:
  groups:
    - name: checkout.sli.inputs
      interval: 30s
      rules:
        - record: service:http_requests:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
        - record: service:http_5xx:rate5m
          expr: |
            sum by (namespace, service) (
              rate(http_requests_total{
                job="checkout-api",status=~"5.."
              }[5m])
            )
~~~

Trên query layer đã có hai recorded metrics:

~~~promql
service:http_5xx:rate5m
/
service:http_requests:rate5m
~~~

Hai vectors phải có matching labels `namespace/service`. Nếu không có error series vì Counter label `500` chưa từng được tạo, numerator có thể **không có series**, khiến ratio rỗng; muốn diễn giải “0 lỗi trên requests có traffic” cần zero initialization/fallback đúng scope và kiểm tra absence độc lập, thay vì tự ép mọi No data thành 0.

### 7.6. Cảnh giác với cardinality output

Giả sử raw metric có label cardinality:

~~~text
namespace=10
service=100
route=200
status=5
pod=20
~~~

Nếu mọi tổ hợp tồn tại, số series tiềm năng:

\[
10\times100\times200\times5\times20=20.000.000.
\]

Recording rule giữ `by(namespace,service,route,status,pod)` có thể giữ gần nguyên cardinality ấy, chỉ đổi tên metric và tạo thêm storage/CPU. `sum by(namespace,service)` có **tối đa** khoảng 1.000 combinations trong giả định này, đánh đổi mất chi tiết route/status/pod.

Thiết kế output labels từ yêu cầu consumer/SLO, không copy mọi input labels. Group evaluation duration, output series và storage cost phải được benchmark.

### 7.7. Thứ tự rules và dependency

~~~yaml
groups:
  - name: checkout.dependencies
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
      - record: service:http_requests:rate5m_plus_one
        expr: service:http_requests:rate5m + 1
~~~

Trong **cùng group**, rule thứ hai đọc kết quả rule đầu theo thứ tự đánh giá. Đây chỉ là ví dụ dependency; tên `_plus_one` không mang ý nghĩa vận hành nên **không dùng làm production KPI**. Với dependencies qua groups có intervals khác nhau, không suy luận thứ tự chạy bảo đảm; kiểm tra freshness và chọn rules độc lập khi có thể.

### 7.8. Rule limit và sự khác biệt phiên bản

Prometheus Operator có các group fields bổ sung tùy CRD/runtime, ví dụ `limit` (giới hạn output series/active alerts), `query_offset` hoặc group `labels`. Một số yêu cầu **Prometheus version tối thiểu** hoặc không áp dụng cho ThanosRuler.

Đừng sao chép một manifest cho Prometheus mới vào image cũ rồi giả định Kubernetes API server đã xác nhận compatibility với rule engine. Kiểm tra `kubectl explain prometheusrule.spec.groups`, Operator API reference và `prometheus --version` trong Pod.

## 8. Alerting rules bằng PrometheusRule

### 8.1. Từ PromQL điều kiện sang alert instance

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-alerting
  namespace: monitoring
  labels:
    release: obs-stack
spec:
  groups:
    - name: checkout.alerting
      interval: 30s
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout-api",namespace="checkout"} == 0
          for: 5m
          labels:
            severity: critical
            team: payments
          annotations:
            summary: "Một checkout target scrape thất bại"
            description: "Target {{ $labels.instance }} đang UP=0"
~~~

Nếu biểu thức trả:

~~~text
up{job="checkout-api",namespace="checkout",instance="api-1:8080"} 0
~~~

thì alert instance mang các nhãn từ result vector, cộng `severity`, `team` và `alertname=CheckoutTargetDown`. `for: 5m` giúp tránh alert tức thời do lượt scrape lỗi ngắn, tùy SLO.

### 8.2. `up == 0` khác `absent_over_time(up[W])`

~~~promql
up{job="checkout-api",namespace="checkout"} == 0
~~~

chỉ firing nếu **target có series `up=0`**. Nếu ServiceMonitor bị loại hoặc discovery không trả targets, có thể **không có `up`**, khiến biểu thức trên trả rỗng.

Với job quan trọng luôn phải có target:

~~~promql
absent_over_time(
  up{job="checkout-api",namespace="checkout"}[10m]
)
~~~

phát hiện **hoàn toàn không có samples** match selector trong cửa sổ, nhưng không thay `up==0`. Nếu ít nhất một target còn xuất hiện, nó không báo thiếu target khác. Cần expected inventory cho subset targets và xác minh label `namespace` thực sự tồn tại trên `up`.

### 8.3. Alert rule, Alertmanager và notification là ba phần

~~~text
PrometheusRule expr → Prometheus rule manager → PENDING / FIRING
                                                  ↓
                                 Prometheus alerting configuration
                                                  ↓
                                         Alertmanager
                                                  ↓
                                     Route / inhibit / silence
                                                  ↓
                                     Email / Pager / Chat ...
~~~

`PrometheusRule` quy định **điều kiện và labels của alert**, không chứa notification receiver settings. Alert có thể **FIRING** trên `/alerts` nhưng không có tin nhắn vì:

- Prometheus chưa được cấu hình gửi đến Alertmanager.
- Alertmanager không reachable hoặc labels không match route mong muốn.
- Alert đang **silenced/inhibited**.
- Receiver/integration credentials lỗi.
- Grouping `group_wait`, `group_interval` hoặc throttling tạo độ trễ.

Không sửa PromQL khi điều kiện firing đúng nhưng lỗi nằm ở routing/delivery.

### 8.4. Tránh cảnh báo tỷ lệ lỗi trên lưu lượng quá thấp

Một tỷ lệ:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
> 0.05
~~~

có thể dao động khi một request lỗi trên rất ít traffic. Thường cần ràng buộc **lưu lượng đủ lớn**:

~~~promql
(
  sum by (namespace, service) (
    rate(http_requests_total{job="checkout-api",status=~"5.."}[5m])
  )
  /
  sum by (namespace, service) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
) > 0.05
and on (namespace,service)
sum by (namespace,service) (
  rate(http_requests_total{job="checkout-api"}[5m])
) > 1
~~~

`>1` requests/s là **ngưỡng minh họa**, chọn theo service SLO; có thể dùng burn-rate multiwindow. Nếu numerator hoàn toàn không có series vì không có status 500, ratio có thể rỗng. Thiết kế pre-initialize Counter labels hoặc zero matching đúng scope; tuyệt đối không xem mọi No data là 0%.

### 8.5. Labels/annotations cho đúng người trực

~~~yaml
labels:
  severity: warning
  team: payments
  service: checkout
  environment: production
annotations:
  summary: "Checkout error budget có nguy cơ tiêu hao"
  runbook_url: "https://runbooks.internal.example/checkout"
~~~

Alertmanager có thể route theo `team`/`severity`/`environment` nếu routing config khớp. Nếu `labels.service` ghi đè output `service` mang ý nghĩa khác, có thể chuyển alerts nhầm. Labels từ PromQL, labels override của rule và Prometheus external labels cần một contract rõ.

### 8.6. `for` và cadence tạo độ trễ

~~~text
Scrape interval:             15s
Rule interval:               30s
Alert for:                    5m
Alertmanager group_wait:     30s
Network / scheduling jitter: biến động
~~~

Mất target lúc 12:00 không nghĩa người trực nhận lúc đúng 12:05:00. Condition nhận diện ở scrape/evaluation tiếp theo, `for` bắt đầu, sau đó tới Alertmanager. Kiểm thử phải đo **detection và notification latency** end-to-end.

### 8.7. Alert dùng recording metrics và dependency

~~~yaml
groups:
  - name: checkout.sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (service) (rate(http_requests_total[5m]))
      - record: service:http_5xx:rate5m
        expr: sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
      - alert: CheckoutHighErrorRatio
        expr: |
          service:http_5xx:rate5m
          /
          service:http_requests:rate5m
          > 0.05
        for: 10m
~~~

Trong cùng group, rules được đánh giá tuần tự. Nếu metric `500` chưa tồn tại, recorded numerator có thể không có series và alert không firing. Nếu tách rule sang group khác, không suy thứ tự evaluation giữa groups được bảo đảm.

## 9. Naming, ownership và multi-tenant governance

### 9.1. Một CR theo service hay một CR theo cluster?

**Theo service:**

~~~text
checkout-prometheus-rules
payments-prometheus-rules
inventory-prometheus-rules
~~~

Ưu điểm: mỗi team review/rollback riêng. Nhược: cần selector/RBAC/guardrail để tránh rules nguy hiểm.

**Theo nhóm platform:**

~~~text
platform-kubernetes-alerts
platform-prometheus-self-monitoring
platform-slo-recordings
~~~

Ưu điểm: chuẩn hóa; nhược: object quá lớn tăng blast radius change. Chọn theo ownership, mức thay đổi và tiêu chí review, không có yêu cầu mọi rules nằm trong một CR.

### 9.2. Group name cần rõ và ổn định

~~~yaml
groups:
  - name: checkout.http.recording
  - name: checkout.http.alerting
~~~

Tên group xuất hiện ở `/rules`, logs và self-metrics, giúp truy được rule duration và errors. Tránh một tên `default` dùng cho mọi team; không rename group tùy tiện nếu monitoring/automation bên ngoài dùng group name làm khóa.

### 9.3. Tránh ghi trùng metric output

Hai selected `PrometheusRule` objects tạo:

~~~yaml
record: service:http_requests:rate5m
~~~

và output có **cùng label set** trong cùng Prometheus TSDB có thể ghi **trùng series** với timestamps/values không tương thích. Kiểm tra registry tên recording metrics và owners, nhất là khi thay chart/duplicate rule release.

Nếu HA Prometheus replicas đánh giá cùng recording rule, chúng có local TSDB riêng; khi remote write vào global backend phải có `replica`/HA dedup đúng. Kubernetes cho tạo hai CR có rule name giống nhau không chứng minh dữ liệu sẽ đúng.

### 9.4. Namespace enforcement không đồng nghĩa authorization

Prometheus Operator có các options như `enforcedNamespaceLabel` theo CRD/version, giúp gắn namespace origin label trong metrics/alerts rule output. Tuy nhiên:

- Phải xác nhận version và cách áp dụng, không giả định mọi PrometheusRule có sẵn nhãn `namespace`.
- Input metric có `namespace` từ scrape metadata không nhất thiết là namespace của PrometheusRule.
- Không dùng một label tự khai báo để thay authentication/authorization.
- `ruleNamespaceSelector: {}` có thể chọn namespaces ngoài phạm vi mong muốn, làm tăng blast radius.

### 9.5. Labels động tăng cardinality và alert storms

~~~yaml
labels:
  pod_uid: "some-changing-uid"
  run_id: "timestamp-per-deploy"
~~~

nếu đưa vào recording outputs, có thể khiến identities đổi liên tục và tăng churn. Với alerting, labels biến động tạo nhiều alert instances, phá grouping/dedup và gây noise. Không đưa request ID/email/token vào metric labels hoặc alert routing labels; nên dùng logs/tracing và annotations có kiểm soát, tránh PII/secret.

### 9.6. ThanosRuler có những khác biệt

Prometheus Operator có thể chọn `PrometheusRule` cho `ThanosRuler`, nhưng group fields/engine semantics và backend query khác. Một số fields chỉ hỗ trợ Prometheus mới; `partial_response_strategy` dành cho ThanosRuler, bị bỏ qua bởi Prometheus. Không copy manifest sử dụng cả hai engines mà thiếu kiểm chứng version, rule selectors, HA dedup và completeness của multi-cluster queries.

## 10. Validation: ba lớp trước triển khai

### 10.1. Kiểm tra YAML và CRD schema

~~~bash
kubectl apply --dry-run=server -f checkout-rules.yml
~~~

Server dry-run kiểm tra theo API server/CRD/admission trên cluster, **không** đảm bảo Prometheus đã select/nạp rule, cũng không tạo data trong TSDB. Nếu không có webhook semantic validation, một số lỗi PromQL không bị phát hiện.

### 10.2. Prometheus Operator admission webhook

Operator cung cấp webhook tùy chọn giúp **validate `PrometheusRule`** khi CREATE/UPDATE. Nếu bật đúng TLS/certificate, nó có thể reject PromQL invalid. Một webhook configuration đang tồn tại không chứng minh webhook service vẫn khỏe.

Những trường hợp:

- Webhook cert hết hạn hoặc CA bundle sai.
- API server không gọi được webhook service.
- `failurePolicy` quyết định reject hay skip khi webhook không sẵn sàng.
- CR được nhận nhưng Operator vẫn không nạp vì lỗi mà validator không bắt được.

Không tắt webhook production chỉ để “apply thành công”.

### 10.3. `promtool check rules` dùng cho **tệp rule thuần**

Không đưa **nguyên Kubernetes CRD wrapper** vào:

~~~bash
promtool check rules checkout-rules.yml
~~~

trong khi file có `apiVersion`, `kind`, `metadata` và `spec.groups`. `promtool` mong đợi file rule Prometheus có `groups:` ở root, chẳng hạn:

~~~yaml
groups:
  - name: checkout.recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Lưu ví dụ này thành `rules.yml`, rồi chạy:

~~~bash
promtool check rules rules.yml
~~~

Kiểm tra cú pháp/semantic rule expressions theo **promtool version**; không chứng minh rule được Operator chọn hay metric có tồn tại. Với GitOps, có thể tạo rule file thuần từ `spec.groups` trong CI bằng công cụ chuẩn hóa nội bộ, nhưng file bài học này không thực thi bước đó.

### 10.4. Unit test bằng `promtool test rules`

`rules.yml`:

~~~yaml
groups:
  - name: lab.rules
    interval: 1m
    rules:
      - record: lab:heartbeat:constant
        expr: vector(1)
        labels:
          source: promrule-lab
~~~

`rules.test.yml`:

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    promql_expr_test:
      - expr: lab:heartbeat:constant{source="promrule-lab"}
        eval_time: 2m
        exp_samples:
          - labels: 'lab:heartbeat:constant{source="promrule-lab"}'
            value: 1
~~~

Chạy:

~~~bash
promtool test rules rules.test.yml
~~~

Với rules thực, bổ sung test cases Counter resets, no-data, denominator=0, vector matching, thresholds, `for` và status labels. Pin promtool gần phiên bản Prometheus production; unit test pass không thay kiểm chứng selectors/Prometheus runtime/Alertmanager.

### 10.5. Sau deploy phải kiểm tra runtime

1. `kubectl get prometheusrule` thấy object.
2. Operator Events/logs không reject rule.
3. `/api/v1/rules` hiển thị đúng group/name/health.
4. Query recording metric đúng giá trị, input tồn tại.
5. Alert inactive/pending/firing theo tình huống.
6. Alertmanager nhận/routing đúng nếu cần.
7. Rule evaluation duration/output cardinality đạt SLO.

**Ba lớp:** YAML/API/PromQL validity, Operator selection/reconcile, và runtime data/notification behavior.

## 11. Lab Kubernetes an toàn: tạo PrometheusRule và xác minh end-to-end

### 11.1. Mục tiêu lab và phạm vi cho phép

Lab nhằm trả lời **“CR này đã được Prometheus chọn, nạp và thực thi chưa?”** không phụ thuộc exporter hay ServiceMonitor:

~~~text
Kubernetes PrometheusRule (lab)
     ├── record: lab:heartbeat:constant = 1
     ├── record: lab:heartbeat:double   = 2
     └── alert:  LabHeartbeatUnexpected = INACTIVE
                ↓
        Operator selector/reconcile
                ↓
        Prometheus /rules → PromQL query → kết quả
~~~

**Điều kiện bắt buộc trước khi thực hành:**

- Có **cluster thử nghiệm** và Prometheus Operator đã cài; CRD `PrometheusRule` tồn tại.
- Có một `Prometheus` CR đang chạy mà **ruleSelector/ruleNamespaceSelector đã được quản trị viên chủ động cấu hình** cho lab. Không sửa selectors production chỉ để cho lab chạy.
- Có quyền tạo/xóa `PrometheusRule` trong namespace sandbox được cho phép.
- Đã biết Prometheus UI/service của **chính Prometheus được chọn**, tránh xem nhầm Prometheus khác.
- Không có Alertmanager production nhận alert demo từ Prometheus sandbox, hoặc demo alert mặc định luôn inactive.
- Có mức tài nguyên hợp lý; lab chỉ tạo **vài series cố định**.

Nếu cluster chưa có Operator/Prometheus CR hoặc bạn không được phép tạo CR trong namespace, dừng ở phần validation offline; **không tự cài kube-prometheus-stack hay patch production Prometheus**.

### 11.2. Kịch bản selector minh họa

Để ví dụ tái hiện nhất quán, giả sử có Prometheus sandbox:

~~~text
Prometheus CR:
  namespace = monitoring
  name      = lab-prometheus

PrometheusRule:
  namespace = monitoring-lab
  name      = prometheus-rule-lab
~~~

Và admin đã thiết lập trên **Prometheus CR**:

~~~yaml
spec:
  ruleSelector:
    matchLabels:
      release: obs-lab
  ruleNamespaceSelector:
    matchLabels:
      monitoring-rules: "enabled"
~~~

Namespace `monitoring-lab` có label:

~~~yaml
metadata:
  name: monitoring-lab
  labels:
    monitoring-rules: "enabled"
~~~

**Đây là một giả định đã được chuẩn bị**, không phải yêu cầu bạn tự patch Prometheus cluster thật. Nếu Prometheus CR của bạn có selectors khác, thay đúng nhãn/namespace trong lab manifest hoặc nhờ owner cấp sandbox phù hợp. Label `release=obs-lab` không phải giá trị chuẩn áp cho mọi Helm release.

### 11.3. Kiểm tra prerequisites chỉ đọc

~~~bash
kubectl config current-context
kubectl get crd prometheusrules.monitoring.coreos.com
kubectl -n monitoring get prometheus lab-prometheus -o yaml
kubectl get namespace monitoring-lab --show-labels
kubectl -n monitoring-lab get prometheusrules
~~~

Phải xác nhận:

1. `ruleSelector.matchLabels.release=obs-lab` trong **Prometheus CR**.
2. `ruleNamespaceSelector` match namespace label `monitoring-rules=enabled`.
3. Namespace cho phép tạo Rule object nhưng không chứa rules production không kiểm soát.
4. Prometheus Operator watch được namespace ấy, theo kiến trúc deployment/RBAC.

Nếu một điều kiện không đúng, **không apply** rồi đoán rằng Operator sẽ tự nhận rule.

### 11.4. File `prometheus-rule-lab.yml`

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: prometheus-rule-lab
  namespace: monitoring-lab
  labels:
    release: obs-lab
    app.kubernetes.io/part-of: prometheus-rule-training
spec:
  groups:
    - name: lab.kubernetes007.recording
      interval: 30s
      rules:
        - record: lab:heartbeat:constant
          expr: vector(1)
          labels:
            lab: kubernetes-007

        - record: lab:heartbeat:double
          expr: |
            lab:heartbeat:constant{lab="kubernetes-007"} * 2
          labels:
            lab: kubernetes-007

    - name: lab.kubernetes007.alerting
      interval: 30s
      rules:
        - alert: LabHeartbeatUnexpected
          expr: vector(0) == 1
          for: 1m
          labels:
            severity: info
            lab_only: "true"
          annotations:
            summary: "Lab-only, bình thường không firing"
            description: "Kiểm tra rule đã được nạp trên Prometheus sandbox"
~~~

**Tại sao lab này an toàn hơn alert luôn firing?**

- `vector(1)` sinh **một** sample số 1 không phụ thuộc exporter.
- Rule thứ hai trong cùng recording group nhân sample đã ghi bằng 2.
- Alert `vector(0) == 1` trả **vector rỗng**, nên theo biểu thức không có alert instance pending/firing trong điều kiện bình thường.
- Không tạo nhãn động, không giả lỗi service và không gửi notification demo nếu alert không firing.
- `lab_only` chỉ là nhãn để phân loại; **không phải chốt bảo mật**. Nếu sau này bạn đổi biểu thức thành always-firing, label này không bảo đảm Alertmanager sẽ chặn notification.

### 11.5. Server-side validation

~~~bash
kubectl apply --dry-run=server -f prometheus-rule-lab.yml
~~~

Nếu báo:

~~~text
no matches for kind "PrometheusRule" in version "monitoring.coreos.com/v1"
~~~

thì cluster/context không có CRD tương ứng hoặc discovery chưa cập nhật. Nếu `Forbidden`, tài khoản thiếu RBAC. Nếu validation webhook báo parse error, sửa biểu thức trong manifest rồi validate lại; **không tắt webhook**.

### 11.6. Áp dụng trên sandbox đã được cấp quyền

~~~bash
kubectl apply -f prometheus-rule-lab.yml

kubectl -n monitoring-lab get prometheusrule prometheus-rule-lab
kubectl -n monitoring-lab describe prometheusrule prometheus-rule-lab
~~~

Kỳ vọng API server nhận object, nhưng đây **mới là tầng 1**. Không dừng ở dòng `created/configured` để báo hoàn thành bài lab.

### 11.7. Kiểm tra Operator Events

~~~bash
kubectl -n monitoring-lab get events --field-selector \
  involvedObject.name=prometheus-rule-lab
~~~

Nếu có Event nêu rule rejected, kiểm tra chi tiết. Nếu không có Events, đó **không** phải bằng chứng rule đã nạp; Events có thể không được sinh hoặc đã hết hạn. Với quyền/cluster cho phép, xem logs deployment của **Prometheus Operator đã xác định** để tìm lỗi reconciliation. Không dựa trên một tên Deployment đoán mò.

### 11.8. Mở đúng Prometheus sandbox

Xem Services:

~~~bash
kubectl -n monitoring get svc
~~~

Chọn service trỏ đến **lab-prometheus** của kịch bản; mở port-forward:

~~~bash
# Thay PROMETHEUS_SERVICE bằng Service name thực.
kubectl -n monitoring port-forward \
  svc/PROMETHEUS_SERVICE 19090:9090
~~~

Trên máy cục bộ:

~~~text
http://127.0.0.1:19090/rules
http://127.0.0.1:19090/alerts
http://127.0.0.1:19090/api/v1/rules
~~~

Port 19090 chỉ là ví dụ; cần bảo vệ port-forward phiên làm việc. Không expose Prometheus API public để tiện thử.

### 11.9. Bước A — Tìm hai groups trong `/rules`

Trên sandbox, tìm:

~~~text
lab.kubernetes007.recording
lab.kubernetes007.alerting
~~~

Kiểm tra rule names:

~~~text
lab:heartbeat:constant
lab:heartbeat:double
LabHeartbeatUnexpected
~~~

Nếu resource có ở Kubernetes nhưng **không hiện ở `/rules`**:

1. Xem `ruleSelector` và `metadata.labels`.
2. Xem `ruleNamespaceSelector` và namespace labels.
3. Kiểm tra Operator watch scope, Events và logs.
4. Kiểm tra Prometheus config/rule files/reloader logs theo version.
5. Xác nhận đã mở đúng Prometheus CR, không phải một Prometheus khác.

Đừng sửa `expr` ngẫu nhiên trong trường hợp rule còn chưa xuất hiện.

### 11.10. Bước B — Query recording outputs

Trên Prometheus sandbox, chạy:

~~~promql
lab:heartbeat:constant{lab="kubernetes-007"}
~~~

Kỳ vọng có một series giá trị **1** sau evaluation.

~~~promql
lab:heartbeat:double{lab="kubernetes-007"}
~~~

Kỳ vọng giá trị **2**. Nếu rule đã nạp nhưng query rỗng ngay lập tức, kiểm tra group interval và timestamp của evaluation; sau một hoặc vài lần đánh giá đúng, samples sẽ xuất hiện.

Qua API:

~~~bash
curl --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab:heartbeat:constant{lab="kubernetes-007"}'
~~~

Kết quả JSON thành công thường có `status="success"` và một item dạng vector value 1. Không cố viết response JSON cố định vì timestamps thay đổi từng lần query.

### 11.11. Bước C — Quan sát alert inactive

Trên `/rules`, `LabHeartbeatUnexpected` vẫn xuất hiện như một alerting rule đã nạp. Nhưng do:

~~~promql
vector(0) == 1
~~~

trả rỗng, nó không có active alert instance. Trên `/alerts`, có thể không có dòng đang pending/firing cho alert này. **Không có active alert không đồng nghĩa alert rule không được chọn.** Xác minh qua `/rules`/`api/v1/rules`.

### 11.12. Bước D — Tách lỗi “không có metric input” khỏi lỗi selector

Trong sandbox:

~~~promql
lab:heartbeat:constant{lab="kubernetes-007"}

nonexistent_checkout_requests_total
~~~

Query đầu có series 1; query sau trả rỗng vì metric không tồn tại. Đây là **phân biệt giữa rule engine/Operator hoạt động tốt và metric nguồn không có**.

Với một recording rule thật dựa `rate(http_requests_total[5m])`, query lần lượt:

~~~promql
http_requests_total
count_over_time(http_requests_total[5m])
rate(http_requests_total[5m])
~~~

để biết lỗi ở scrape/name, cửa sổ có đủ samples hay PromQL aggregation.

### 11.13. Bước E — Đổi một label của PrometheusRule để quan sát selector

**Chỉ trong Prometheus sandbox**, nếu `ruleSelector` yêu cầu `release=obs-lab`, thử tạo bản canary rule khác với:

~~~yaml
metadata:
  name: prometheus-rule-not-selected
  namespace: monitoring-lab
  labels:
    release: other-release
~~~

Đây là **minh họa lý thuyết**; để chạy thật phải có manifest đầy đủ `spec.groups` và không tạo trùng recording output names. Object khác label selector sẽ tồn tại trên Kubernetes nhưng **không xuất hiện ở `/rules` của lab-prometheus**. Không sửa label CR đang chạy trong môi trường dùng chung nếu khiến alerts nghiệp vụ bị gỡ khỏi rule engine.

### 11.14. Bước F — Thử alert firing chỉ trong sandbox cô lập

Nếu sandbox được xác nhận **không kết nối Alertmanager production** và có phương án chặn notifications, có thể sửa `expr` alert thành:

~~~yaml
- alert: LabHeartbeatUnexpected
  expr: vector(1)
  for: 1m
  labels:
    severity: info
    lab_only: "true"
  annotations:
    summary: "Dữ liệu lab cố ý làm alert firing"
~~~

Quan sát:

~~~text
Ngay sau đánh giá điều kiện: PENDING
Sau khi điều kiện tồn tại đủ 1m: FIRING
Khi đổi biểu thức về vector(0)==1: INACTIVE
~~~

**Không bao giờ đổi sang always-firing trên Prometheus production** chỉ để thử. Alert label `lab_only=true` không tự chặn Alertmanager routing; route/silence phải được thiết lập và xác minh độc lập.

### 11.15. Bước G — Hoàn nguyên và dọn resource lab

Nếu đã chỉnh alert ở sandbox, khôi phục `expr: vector(0) == 1` trước. Khi kết thúc, xóa **đúng CR lab**:

~~~bash
kubectl -n monitoring-lab delete prometheusrule prometheus-rule-lab
~~~

Không xóa namespace nếu nó còn chứa resources khác của team. Xóa PrometheusRule **không lập tức xóa historical recorded samples** trong Prometheus TSDB; chúng có thể còn theo retention và trở nên stale/không có samples mới. Không sửa WAL/blocks bằng tay để “dọn”.

### 11.16. Phiếu kết quả lab

| Kiểm tra | Kỳ vọng |
| --- | --- |
| CRD có trên cluster | `prometheusrules.monitoring.coreos.com` |
| Object được API nhận | `prometheus-rule-lab` xuất hiện |
| Namespace rule hợp lệ | Match `ruleNamespaceSelector` |
| Metadata labels hợp lệ | Match `ruleSelector` |
| Operator/reloader | Không rejected/reload lỗi |
| `/rules` | Có 2 groups và 3 rules |
| `lab:heartbeat:constant` | Value 1, label lab |
| `lab:heartbeat:double` | Value 2, label lab |
| Alert mặc định | Rule loaded nhưng không có active firing instance |
| Gỡ object | Rules bị loại khỏi config sau reconcile; historical samples chịu retention |

## 12. Lab nâng cao: dùng metric thực từ Kubernetes và service

### 12.1. Lý do không bắt đầu bằng metric “tưởng tượng”

PrometheusRule có thể hợp lệ:

~~~yaml
- record: namespace:pod_cpu_usage:rate5m
  expr: |
    sum by (namespace,pod) (
      rate(container_cpu_usage_seconds_total{
        container!="",image!=""
      }[5m])
    )
~~~

Nhưng biểu thức chỉ có kết quả nếu cluster thực sự scrape cAdvisor/container metrics với labels như trên, nguồn không bị drop và metric type là Counter. Một môi trường managed Kubernetes có thể không expose cùng metric name/labels hoặc security policy hạn chế quyền scrape Kubelet.

**Thứ tự đúng:** xác minh raw metric/labels bằng PromQL trước, xác nhận owner và unit, rồi mới định nghĩa recording rule.

### 12.2. Kết nối ServiceMonitor/PodMonitor và PrometheusRule

~~~mermaid
flowchart LR
    SVC["Kubernetes Service / Pod metrics"] --> M["ServiceMonitor / PodMonitor"]
    M --> PS["Prometheus scrape config"]
    PS --> RAW["Raw TSDB samples"]
    PR["PrometheusRule"] --> SEL["ruleSelector / namespace selector"]
    SEL --> RM["Rule manager"]
    RAW --> RM
    RM --> REC["Recorded samples"]
    RM --> FIR["Alert instances"]
~~~

ServiceMonitor/PodMonitor được Prometheus chọn qua **selector khác** rule selector. Một rule `up{job="checkout-api"} == 0` có thể không cảnh báo khi ServiceMonitor không được chọn, vì không có `up` series nào cho exporter. Cần kiểm tra cả discovery/cấu hình scrape và rules.

### 12.3. HTTP Counter và hai ngưỡng kiểm chứng

Giả sử input:

~~~text
http_requests_total{
  namespace="checkout",
  service="payments-api",
  job="checkout-api",
  status="200"
} 12000

http_requests_total{
  namespace="checkout",
  service="payments-api",
  job="checkout-api",
  status="500"
} 300
~~~

Đây là **Counter values tích lũy**, không phải request/s. Nếu 5 phút gần nhất tổng requests tăng 1.500 và lỗi tăng 90:

\[
\mathrm{RPS}\approx\frac{1500}{300}=5,\quad
\mathrm{ErrorRPS}\approx\frac{90}{300}=0{,}3,\quad
\mathrm{ErrorRatio}=\frac{90}{1500}=6\%.
\]

Recording:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (namespace,service) (
      rate(http_requests_total{namespace="checkout"}[5m])
    )
- record: service:http_errors:rate5m
  expr: |
    sum by (namespace,service) (
      rate(http_requests_total{
        namespace="checkout",status=~"5.."
      }[5m])
    )
~~~

Alert:

~~~yaml
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      service:http_errors:rate5m
      /
      service:http_requests:rate5m
    ) > 0.05
    and on (namespace,service)
    service:http_requests:rate5m > 1
  for: 10m
  labels:
    severity: warning
    team: payments
  annotations:
    summary: "HTTP 5xx >5% với lưu lượng đủ lớn"
~~~

**Với ví dụ này**, ratio 6% vượt threshold 5%, tổng RPS≈5 lớn hơn ngưỡng 1 RPS. Nếu điều kiện duy trì đủ `for=10m`, alert có thể firing. Lưu ý biểu thức trả kết quả 6% **theo sample rate**, không phải suy ngay chỉ từ Counter current values 12000/300.

### 12.4. Cảnh giác với rule dependency ở groups khác nhau

Nếu recording group interval 1m nhưng alert group interval 15s, alert có thể đọc recording output cũ hơn và chuyển trạng thái chậm. Các groups không có thứ tự evaluation được bảo đảm. Cần chọn cadence theo latency SLO, đủ traffic/samples và sự ổn định.

### 12.5. Histograms và ngưỡng latency

Với classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Ghi nhận:

- `rate` trước aggregation để xử lý resets của các Counter bucket.
- Giữ label `le` trong group để `histogram_quantile` hoạt động.
- Kết quả quantile là **ước lượng từ bucket boundaries**, không phải exact p95 của raw requests.
- SLO threshold nên có bucket boundary phù hợp khi đo request fraction dưới ngưỡng; bỏ bucket vì cardinality có thể làm hỏng latency SLI.
- Native histograms dùng sample type và cách truy vấn khác; kiểm tra version/capability.

Một rule ghi p95 theo service có thể giảm query cost nhưng cần biết độ lệch bucket/resolution; không cộng hoặc trung bình các per-instance p95 để gọi là global p95.

### 12.6. Alert có thể mất dữ liệu vì thiếu series hoặc labels

Nếu một team đổi tên metric từ `http_requests_total` sang `http_server_requests_seconds_count`, PrometheusRule vẫn load hợp lệ nhưng không có result; chỉ `/rules` không phát hiện được toàn bộ vấn đề. Nên có tests/schema contract và alerts data presence. Đừng thay metrics name trong bài theo giả định mọi Spring Boot/Micrometer versions giống nhau.

## 13. Helm và GitOps: đưa rules vào luồng triển khai có kiểm soát

### 13.1. Đừng suy labels từ tên Helm release

Khi dùng `kube-prometheus-stack`, một số installations yêu cầu nhãn `release` trên PrometheusRule để khớp `ruleSelector`. Nhưng nếu release cài tên `obs` còn rule ghi `release: prometheus`, object có thể tồn tại mà không được chọn.

Đối chiếu:

~~~bash
# Xem trực tiếp Prometheus CR đã được Helm/Operator tạo.
kubectl -n monitoring get prometheus PROM_NAME -o yaml

# Xem labels của objects trong các namespaces.
kubectl get prometheusrules -A --show-labels

# Xem các namespace labels.
kubectl get namespaces --show-labels
~~~

Chỉ sau khi biết `ruleSelector` thực mới đặt `metadata.labels` của PrometheusRule.

### 13.2. Ví dụ values Helm chỉ để minh họa

~~~yaml
prometheus:
  prometheusSpec:
    ruleSelector:
      matchLabels:
        release: obs-stack
    ruleNamespaceSelector:
      matchLabels:
        monitoring-rules: "enabled"
~~~

Trong một Helm installation đang dùng chart tương thích, values có thể được render thành selectors tương ứng. **Không khẳng định tên key/chart default bất biến** theo phiên bản; kiểm tra `helm show values` cho chart version đang dùng, render manifest và xác nhận Prometheus CR sau deploy.

Các tùy chọn như `ruleSelectorNilUsesHelmValues` có thể làm giá trị `nil` render khác suy đoán; không chỉ nhìn values fragment mà bỏ qua logic template.

### 13.3. GitOps source of truth

Một repository ví dụ:

~~~text
observability/
  base/
    checkout-recording.yml
    checkout-alerting.yml
  overlays/
    staging/
      kustomization.yml
    production/
      kustomization.yml
  tests/
    checkout.rules.yml
    checkout.rules.test.yml
  README.md
~~~

Đây là **gợi ý tổ chức source**, không phải file phải tạo trong bài STEP 4 này. Quy trình:

1. Mỗi service/team quản lý rules theo namespace/owner.
2. CI validate YAML/schema, PromQL bằng promtool và unit tests.
3. Review scope, labels, for/threshold và routing cùng service owner.
4. GitOps deploy canary trong staging.
5. Kiểm tra `/rules`, recording output, alert states và notifications.
6. Production rollout theo batch và có rollback commit.

### 13.4. Không dùng `kubectl edit` như nguồn sự thật lâu dài

~~~bash
kubectl -n monitoring edit prometheusrule checkout-rules
~~~

có thể hữu ích trong incident được ủy quyền, nhưng nếu Argo CD/Flux/Helm quản lý object, lần sync tiếp có thể ghi đè thay đổi. Ngoài ra hotfix ngoài Git làm mất review/test/audit trail.

Khi cần emergency change, phải ghi rõ owner, lý do, rollback và chuyển lại vào Git/Helm theo quy trình nội bộ. **Không** thay đổi rules prod chỉ để chứng minh một ví dụ của khóa học.

### 13.5. Thay đổi metadata.labels có thể gỡ rules khỏi engine

Nếu `ruleSelector` là:

~~~yaml
ruleSelector:
  matchLabels:
    release: obs-stack
~~~

và một Helm refactor đổi:

~~~yaml
metadata:
  labels:
    release: obs-stack-v2
~~~

Prometheus CR **không còn chọn object** nếu selectors chưa được thay có chủ đích. Hệ quả:

- Rules có thể biến mất khỏi `/rules` sau reconcile.
- Recording metric ngừng được ghi; historical values có thể còn một thời gian đến khi stale/retention.
- Alerts có thể không còn được đánh giá; không có nghĩa điều kiện đã khỏi.
- Dashboard dependency trên recorded metrics có thể trả No data.

Review labels của Kubernetes resources quan trọng không kém review PromQL khi chart upgrade.

### 13.6. Rollout/rollback theo dữ liệu, không chỉ object state

Một PR làm recording metric thay `sum by(namespace,service)` thành `sum by(service)` vẫn tạo cùng metric name nhưng **series identities thay đổi**, có thể làm dashboard dựa namespace mất dữ liệu hoặc trộn traffic. Rollback làm labels quay lại nhưng không tự viết lại lịch sử TSDB.

Trước rollout, ghi snapshot selectors/labels/query results/alert routing; sau rollout theo dõi series counts/freshness và phân biệt schema mới với cũ. Không xóa TSDB blocks để dọn “dữ liệu cũ” nếu chưa theo quy trình storage.

## 14. HA, sharding và phạm vi đánh giá PrometheusRule

### 14.1. Hai Prometheus replicas cùng đánh giá rules

Prometheus Operator có thể triển khai Prometheus HA với hai replicas cùng scrape targets và cùng rules. Khi chúng đánh giá:

~~~yaml
- alert: CheckoutTargetDown
  expr: up{job="checkout-api"} == 0
~~~

hai replicas có thể gửi **hai phiên bản alert logic** đến Alertmanager. Các labels `replica` từ `external_labels` có thể làm alert identity khác nhau; cần thiết kế `alert_relabel_configs`/Alertmanager HA dedup phù hợp để tránh duplicate notifications.

**Điểm khác:** Alertmanager dedup notifications **không** làm hai metric series HA được dedup khi query global. Không dùng `sum without(replica)` như phép dedup samples.

### 14.2. Sharding làm raw data trong từng Prometheus chỉ là một phần

Nếu 200 pods được chia thành 2 scrape shards:

~~~text
shard 0 scrape: 100 pods
shard 1 scrape: 100 pods
~~~

một recording rule:

~~~yaml
- record: namespace:http_requests:rate5m
  expr: |
    sum by (namespace) (
      rate(http_requests_total[5m])
    )
~~~

được chạy **độc lập trên mỗi shard** chỉ tạo kết quả của tập targets **shard ấy có**. Nếu đưa cả hai recorded outputs vào global backend, có thể cần cộng chúng theo logical partition; nếu mỗi shard có HA replicas, phải dedup replicas trước, không cộng cả bốn bản.

Không gắn nhãn `global` lên một recording metric khi rule engine chỉ thấy dữ liệu một shard.

### 14.3. Global recording/alerting rules nên chạy ở đâu?

Một SLI toàn cluster cần:

- Dữ liệu **từ tất cả shards/regions bắt buộc**.
- HA dedup hoặc source selection để chỉ một logical copy của mỗi target.
- Numerator/denominator tính từ cùng population.
- Coverage checks khi một shard hoặc toàn namespace bị mất telemetry.
- Evaluation intervals/retention/query semantics đúng với SLO.

Một query tier/ThanosRuler phù hợp có thể cung cấp view toàn cluster, nhưng phải cấu hình HA dedup và xử lý partial responses cẩn thận. Không chạy global SLO trong một Prometheus shard rồi gọi đó là tỷ lệ toàn tổ chức.

### 14.4. Hai Prometheus CR có thể chọn cùng một PrometheusRule

`PrometheusRule` không bắt buộc chỉ thuộc một `Prometheus`. Nếu Prometheus A/B có selectors khớp cùng resource, mỗi engine có thể **đánh giá riêng**. Điều này hợp lý khi chúng là HA replicas cùng mục đích; cũng có thể là lỗi nếu staging/prod cùng chọn nhầm namespace rule.

Ngược lại, một Prometheus CR có `ruleSelector: null` sẽ không nhận rules dù các objects tồn tại. Inventory owner nên biểu diễn rõ:

~~~text
Prometheus CR → (ruleNamespaceSelector, ruleSelector) → selected rules
~~~

Không suy “object nằm trong namespace monitoring” là tự được Prometheus nào đó nhận.

### 14.5. Tránh trùng recording output ở remote storage

Nếu hai HA Prometheus replicas có recording result:

~~~text
service:http_requests:rate5m{namespace="checkout",service="payments"}
~~~

và remote write cùng backend, external labels phân biệt replicas nếu được cấu hình, ví dụ `replica=a/b`. Backend phải biết dedup để global query không đếm đôi. Nếu external labels trùng, remote receiver có thể gặp duplicate timestamps/conflicting samples. Không giải quyết bằng cách bỏ labels ngẫu nhiên ở write relabel mà không xác minh semantics.

## 15. Vận hành hiệu năng của rule engine trong Kubernetes

### 15.1. `interval` không phải concurrency budget

Ví dụ có 200 rule groups đánh giá mỗi 15 giây. Dù từng query tương đối nhẹ, tổng chi phí CPU/TSDB reads có thể lớn, ảnh hưởng scrape/compaction. Thay `interval: 1m` giảm evaluation frequency nhưng có thể tăng detection latency. Lựa chọn cần căn cứ SLO/benchmark, không cứ “đặt 15s để nhanh”.

### 15.2. Những self-metrics hữu ích

~~~promql
# Thời gian thực hiện một group, theo labels có sẵn.
prometheus_rule_group_last_duration_seconds

# Khoảng thời gian nhóm được cấu hình để đánh giá, nếu metric có.
prometheus_rule_group_interval_seconds

# Số lượt group evaluation bị bỏ lỡ theo phiên bản.
rate(prometheus_rule_group_iterations_missed_total[5m])

# Các lỗi đánh giá rules, nếu metric có.
rate(prometheus_rule_evaluation_failures_total[5m])

# Local Head active series.
prometheus_tsdb_head_series

# CPU dùng theo cores.
rate(process_cpu_seconds_total[5m])
~~~

Tên metrics/labels có thể thay theo Prometheus version. Xem `/metrics` và `/rules` thực tế trước khi làm monitoring rule dựa các tên trên. Lưu ý `prometheus_rule_group_last_duration_seconds` đo duration một group, không phải thời gian trung bình của tất cả rules của group.

### 15.3. Một benchmark budget minh họa

Giả sử group interval là 30s, 99th percentile evaluation duration 24s tại planned peak:

~~~text
Rule interval:                 30s
Evaluation duration p99:       24s
Headroom (thô, chưa overlap):   6s
~~~

Khoảng 6s còn lại là **headroom mỏng** cho spikes, query contention, WAL/compaction và scheduler. Không đặt một ngưỡng “duration < interval” rồi coi là khỏe; cần kiểm tra **missed iterations, CPU throttling, query concurrency và alert latency**.

### 15.4. Recording rules tạo additional series

Với 100 services ×10 namespaces ×5 statuses, một recording rule giữ cả `namespace,service,status` có thể sinh đến 5.000 series (nếu tất cả tổ hợp có mặt); chỉ giữ `namespace,service` có thể giảm số combination nhưng mất status. Quyết định phải dựa consumers:

- Latency SLI cần bucket boundary hoặc histogram semantics chính xác.
- Error ratio cần tử/mẫu, không nhất thiết phải giữ mọi raw URL.
- Per-pod troubleshooting cần raw metrics tại nguồn gần app, không phải đưa mọi pod ID vào global recording.
- Labels động `pod_uid,request_id,session_id` thường tạo churn và có thể làm lộ dữ liệu.

### 15.5. Không đặt rules đắt trên mọi Prometheus một cách mù quáng

Nếu một PrometheusRule cùng được chọn bởi nhiều Prometheus replicas/shards, mỗi engine sẽ chi CPU/query I/O để đánh giá. Với global PromQL expensive, hãy xác định một query/rule tier có HA và dedup phù hợp, thay vì copy toàn bộ global rules xuống mỗi shard.

### 15.6. Theo dõi rule health khi vừa nâng Prometheus

Khi nâng Operator/Prometheus:

1. Kiểm tra CRD fields còn tương thích.
2. Render/validate manifests và rule syntax bằng promtool đúng version.
3. Canary Prometheus/PrometheusRule trong namespace an toàn.
4. So `/rules`, group duration, output series và alert labels trước/sau.
5. Test rollback, đặc biệt khi rule group fields mới được dùng.

Một YAML được Kubernetes API chấp nhận không tự bảo đảm image Prometheus cũ hỗ trợ query function/keyword mới.

## 16. Security và quyền điều khiển cảnh báo

### 16.1. Ai được tạo PrometheusRule có thể tác động việc giám sát ai?

Nếu Prometheus CR chọn mọi rules từ tất cả namespaces, người có quyền tạo PrometheusRule trong bất cứ namespace được chọn có thể:

- Tạo một rule cố ý firing và gây alert storms.
- Đặt label `severity="critical"` hoặc `team` giả, tác động routing.
- Tạo recorded metric tên trùng với metrics/rules hiện có.
- Chạy biểu thức PromQL rất nặng, làm chậm rule evaluations/queries.
- Gắn annotation chứa thông tin nhạy cảm vào notifications.

Vì vậy permission `create/update prometheusrules` cần được review như quyền **tác động đến pipeline observability**, không coi là “chỉ thêm YAML vô hại”.

### 16.2. Policy tối thiểu ở namespace/team

- Quyền ghi CRD namespace-scoped theo GitOps service account.
- Admission validation về PromQL; thêm policy nội bộ cho annotations, labels, naming, limit và allowed team/severity.
- Giới hạn scope `ruleNamespaceSelector` và `ruleSelector` theo owner/trust boundary.
- Review changes trên Git, signed commits nếu yêu cầu, audit logs/Kubernetes Events.
- Test cảnh báo trước khi cho phép Alertmanager production route chúng.
- Theo dõi rule cardinality/resource usage để phát hiện do cấu hình sai.

### 16.3. Không dùng output label làm cơ chế xác thực

Một rule có:

~~~yaml
labels:
  tenant: payments
  team: security
~~~

không chứng minh người tạo rule thuộc tenant/payments hay được phép gửi notifications đến team/security. Authorization phải được thực thi qua RBAC, admission policies, Git approvals và Alertmanager/query backend; labels chỉ là **dữ liệu tự khai báo nếu không được enforce**.

### 16.4. Đừng đưa PII/secrets vào alert templates

~~~yaml
annotations:
  summary: "Request thất bại"
  description: "Không đưa token/email/raw URL vào đây"
~~~

Annotations có thể tới email, incident system và lịch sử log/notification. Đưa **runbook URL, service ID, cluster, severity** đủ để hành động; dùng logs/traces riêng để điều tra request-level chi tiết theo quyền truy cập.

### 16.5. Rủi ro của `ruleSelector: {}` và cross-namespace

Trong cluster multi-tenant, chọn **mọi rules** của **mọi namespaces** có thể:

- Nạp duplicate alert rules với cùng `alertname` và labels.
- Cho team không được phép ảnh hưởng performance của Prometheus chung.
- Trộn staging/production rule metrics/annotations.
- Tạo recorded metrics trên population không được kiểm soát.

Nên xác định rõ policy namespace labels, ownership và selectors; nếu cần all-namespaces vì thiết kế platform, có admission/RBAC/quotas tương ứng và monitoring rejected resources.

## 17. Troubleshooting: triệu chứng, tầng lỗi và phép kiểm

### 17.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nghi ngờ chính | Kiểm tra an toàn đầu tiên |
| --- | --- | --- |
| `no matches for kind "PrometheusRule"` | CRD chưa cài/context sai | `kubectl get crd prometheusrules.monitoring.coreos.com` |
| `kubectl apply` trả Forbidden | Người triển khai thiếu RBAC | `kubectl auth can-i create prometheusrules -n ...` |
| Apply bị webhook từ chối | PromQL/CR invalid hoặc admission lỗi | Response lỗi, validate offline, webhook health |
| `kubectl get prometheusrule` thấy CR nhưng `/rules` không có | `ruleSelector` không match metadata.labels | Prometheus CR/labels trên object |
| CR cùng namespace nhưng không được chọn | `ruleSelector: null` hoặc label mismatch | Kiểm tra null vs `{}` |
| CR ở namespace khác không được chọn | `ruleNamespaceSelector` null/sai namespace labels | Prometheus namespace, Namespace.labels |
| Rule có trong Git nhưng chưa có ở cluster | GitOps sync/Helm template/namespace | Object thực, GitOps health, rendered YAML |
| CR trong namespace đúng, labels đúng, không xuất hiện `/rules` | Operator watch/reconcile/reloader | Operator Events/logs, runtime config |
| `/rules` có group nhưng health Error | PromQL/runtime evaluation lỗi | Group health/error, Prometheus logs |
| Rule health OK nhưng recording query rỗng | Input metric không có hoặc vector expression rỗng | Raw metric, rate window, labels |
| Recording metric có, giá trị sai | Counter reset/aggregation/cardinality | `rate` trước `sum`, group-by, duplicate input |
| Alert rule có nhưng `/alerts` không có | Biểu thức false/vector rỗng | Query expr trực tiếp; không nhầm loaded với active |
| Alert ở PENDING lâu | `for` chưa thỏa liên tục, expression flaps | Eval timestamps, raw expr, `for`/cadence |
| Alert FIRING nhưng không có pager | Alertmanager route/network/silence/inhibit | Prometheus alerting target, Alertmanager UI |
| Duplicate notifications từ HA | Replica labels khác nhau | Alert labels, Alertmanager grouping, alert relabel |
| SLO đổi sau Kubernetes rollout | Nguồn labels/schema/target inventory đổi | Raw numerator/denominator, scrape coverage |
| CPU tăng sau nạp nhiều rules | Expensive rules, group cadence quá ngắn | Duration/interval, missed iterations, query load |
| Head series tăng đột ngột | Recording output cardinality/labels động | Output labels, `count(...)`, churn metrics |
| Rule mất sau Helm upgrade | Selector/labels/chart logic đổi | Prometheus CR diff, PrometheusRule labels |
| Alert kích hoạt sai namespace/team | Rule output labels bị group-by/drop/override | `/alerts` labels, `enforcedNamespaceLabel` policy |
| Global recording rule double-count | HA replicas chưa dedup | Query by replica, backend dedup config |
| Global SLO trông tốt khi một shard mất | Missing population | Expected source inventory, query coverage |
| Thêm `PrometheusRule` nhưng `up=0` vẫn vậy | Rule không chữa scrape target | ServiceMonitor/targets/network/exporter logs |
| Alert biến mất sau xóa CR | Rule không còn đánh giá | Source GitOps/CR state, Alertmanager resolved behavior |

### 17.2. Khi resource tồn tại nhưng không được chọn

Chạy theo thứ tự:

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus PROM_NAME -o yaml
kubectl -n monitoring-lab get prometheusrule prometheus-rule-lab -o yaml
kubectl get namespace monitoring-lab -o yaml
~~~

Đối chiếu hai phép kiểm:

~~~text
1. Namespace label của monitoring-lab MATCH ruleNamespaceSelector?
2. Metadata labels của PrometheusRule MATCH ruleSelector?
~~~

Nếu một phép thất bại, Operator **không có lý do chọn object**. Sửa source of truth của **đúng nhãn** đã xác nhận; không đổi Prometheus selectors toàn cluster sang `{}` chỉ vì một rule không hiện.

### 17.3. Khi resource được chọn nhưng Operator không reconcile

Các bước:

1. Xem CR syntax và `kubectl describe`/Events.
2. Xem version Prometheus Operator/CRD đã deploy; xác nhận rule fields được hỗ trợ.
3. Kiểm tra admission errors và rule validations.
4. Kiểm tra Operator có quyền watch namespace và Prometheus instance đang được Operator quản lý.
5. Xem Operator logs theo deployment thực tế.
6. Xem Prometheus config/rule manager và config reloader logs theo image phiên bản.
7. Không tự thay generated ConfigMap/Secret hoặc viết vào Pod TSDB để bỏ qua reconcile.

Nếu Operator ghi resource bị reject vì invalid expression, sửa rule ở Git/Helm rồi apply lại. Nếu lỗi CRD/webhook TLS, chuyển platform owner theo quy trình; không bỏ qua security controls.

### 17.4. Khi `/rules` có rule nhưng recorded metric rỗng

Ví dụ:

~~~promql
service:http_requests:rate5m
~~~

không có series. Kiểm tra:

~~~promql
# Nguồn Counter có thực sự tồn tại?
http_requests_total{job="checkout-api"}

# Cửa sổ 5 phút có ít nhất 2 samples?
count_over_time(http_requests_total{job="checkout-api"}[5m])

# Rate từng series có ra kết quả?
rate(http_requests_total{job="checkout-api"}[5m])

# Có nhãn service/namespace thật?
count by (namespace,service) (
  http_requests_total{job="checkout-api"}
)
~~~

Nếu raw metric rỗng, đi điều tra scrape/config/metric name. Nếu Counter có nhưng rate rỗng, xem scrape interval và `[5m]`. Nếu rate có nhưng recording rule rỗng, đối chiếu selectors/aggregate/vector matching, group health, rule evaluation error. **Rule loaded không đồng nghĩa có đầu vào**.

### 17.5. Khi một alert không bao giờ FIRING

Ví dụ:

~~~promql
up{job="checkout-api"} == 0
~~~

trả rỗng; cần phân biệt:

1. Không có target `job=checkout-api` vì ServiceMonitor không match.
2. Có target nhưng `up=1` → điều kiện false.
3. Có `up=0` nhưng alert `for` vẫn pending.
4. Có `up=0` từng lúc nhưng scrape flaps, `for` không liên tục.
5. Rule không được nạp/đang health Error.

Trước khi thay threshold/`for`, query expression trực tiếp tại **chính Prometheus rule engine**. Query trên Grafana datasource khác Prometheus có thể thấy dataset khác.

### 17.6. Khi alert FIRING nhưng Alertmanager không gửi

Xác minh:

- Prometheus `/alerts` có active instance FIRING.
- Prometheus alerting config trỏ Alertmanager endpoints đúng; `/status` hoặc runtime config.
- Network/DNS/TLS/credentials giữa Prometheus và Alertmanager.
- Alertmanager nhận alert và labels đúng; UI/API state.
- Routing matchers, grouping, silences, inhibitions và notification receiver health.
- Alert labels có bị ghi đè hoặc thiếu `team` sau recording aggregation không.

Không sửa `expr` để tạo cảnh báo mới khi notification pipeline lỗi; có thể gây thêm alert storms.

### 17.7. Khi một group quá chậm

Nếu `prometheus_rule_group_last_duration_seconds` gần interval:

1. Xác định group và biểu thức expensive.
2. Query trực tiếp bằng PromQL với range/labels thực để xem series cardinality.
3. Kiểm tra CPU throttling, RAM/OOM, Head cardinality, IOPS/compaction.
4. Tối ưu metric names/label filters/aggregation, recording dependency và query scope.
5. Nếu cần, điều chỉnh group interval sau khi đánh giá alert latency.
6. Nếu TSDB ingest quá lớn, cân nhắc sharding và HA-aware global rule tier.
7. Đo lại duration/iterations missed/output series, không kết luận chỉ từ một thời điểm.

### 17.8. Quy trình an toàn khi có một CR lỗi làm cả rule group không nạp

Rule files có thể chứa nhiều groups từ nhiều CRs. Một lỗi semantic/parse không được chặn kịp có thể ảnh hưởng đến việc nạp config/rule changes tùy implementation. Không xoá hàng loạt rule objects hoặc tự restart toàn bộ Prometheus khi chưa phân vùng nguyên nhân.

Hãy:

1. Lưu thông tin CR gây lỗi, commit và thời điểm deploy.
2. Kiểm tra warning/error từ operator/reloader/Prometheus.
3. Validate/canary một bản sửa chính xác.
4. Rollback **chỉ resource/commit lỗi** trong GitOps nếu cần.
5. Xác minh toàn bộ critical rules còn ở `/rules`, health OK và active alerts/recordings đúng.
6. Ghi lại regression test để lỗi không quay lại.

## 18. Runbook triển khai PrometheusRule từ đầu đến cuối

### 18.1. Mười hai bước vận hành

1. **Xác định mục tiêu:** ghi metrics nào, cảnh báo tình huống nào, ai là owner, SLA/SLO và mức tải kỳ vọng.
2. **Xác minh dữ liệu:** raw input metric exists, labels/type/units đúng, dữ liệu đủ trong range và không bị duplicated HA.
3. **Xác định rule engine:** Prometheus hoặc ThanosRuler, tên CR, namespace, phiên bản, query scope và HA topology.
4. **Kiểm tra selectors:** Prometheus `ruleSelector` và `ruleNamespaceSelector`, object metadata và namespace labels.
5. **Thiết kế recording:** đặt tên metric mới, aggregation labels hữu hạn, rate-before-sum và quyền sở hữu output.
6. **Thiết kế alerting:** expression, `for`, traffic threshold, missing data, labels/annotations/routing.
7. **Kiểm chứng tĩnh:** YAML schema, promtool check/test trên extracted rules, review RBAC/secret/PII.
8. **Canary:** tạo trong Prometheus sandbox đã cấu hình selectors, không route alerts thử sang production.
9. **Kiểm tra reconcile:** CR, Events, Operator logs, generated rules, `/rules` và rule health.
10. **Kiểm tra runtime:** recording output/Alert pending-firing/Alertmanager delivery đúng use case.
11. **Rollout production:** batch nhỏ, GitOps audit, monitoring CPU/Head/cardinality/rule duration/alert latency.
12. **Hậu kiểm/rollback:** so trước/sau metric labels/coverage/SLO, có revert commit và runbook rõ khi rule không được nạp.

### 18.2. Câu hỏi phải trả lời trước khi đóng ticket

- Rule thuộc **Prometheus CR nào** và có chứng cứ selector match?
- Có thấy **đúng group và rule name** trên `/rules` sau rollout không?
- Recording result có giá trị và labels đúng theo test expectations không?
- Alert có đúng conditions, `for`, severity/team và trạng thái không?
- Notification pipeline có được test nếu ticket yêu cầu alert delivery không?
- Không phát sinh duplicate recorded metrics hoặc series churn ngoài dự kiến?
- Khi metric nguồn hoàn toàn biến mất, hệ thống có tín hiệu **No data / coverage degraded** phù hợp?
- Đã kiểm tra Git/Helm values, rendered manifests, RBAC và rollback chưa?

### 18.3. Khi nào không nên go-live?

- `PrometheusRule` chưa được select nhưng đội chỉ nhìn `kubectl apply`.
- Thử nghiệm bắt buộc firing có nguy cơ gửi notification tới đội production.
- Counter ratio tạo false positives khi traffic thấp hoặc thiếu denominator.
- Query runtime ở peak vượt budget, missed evaluations tăng.
- Recording metric output có labels động/PII hoặc trùng tên với output khác.
- Prometheus multi-shard chỉ nhìn một phần target population khi rule giả định toàn cluster.
- Alertmanager routing chưa có team/owner hoặc thiếu khả năng test end-to-end.
- CRD/Operator/runtime versions không hỗ trợ các fields đã thêm.

## 19. Phân tích một số tình huống thực tế

### 19.1. CR có, rule không có

**Quan sát:** `kubectl get prometheusrule` thấy `checkout-rules`; Prometheus `/rules` không có.

**Giả thuyết ưu tiên:** `ruleSelector` không chọn object vì thiếu `release` hoặc `ruleNamespaceSelector` chỉ chọn namespace của Prometheus.

**Kiểm chứng:** đọc Prometheus CR, Namespace labels và PrometheusRule metadata.labels. Nếu mismatched, sửa metadata ở đúng CR, deploy lại, kiểm tra `/rules`. **Không** thay biểu thức.

### 19.2. Rule có, recording rỗng

**Quan sát:** `/rules` có `service:http_requests:rate5m` nhưng PromQL không có output.

**Giả thuyết:** ServiceMonitor không match, metric name đổi hoặc rate window thiếu samples.

**Kiểm chứng:** raw metric → count_over_time → rate → recording; kiểm tra `/targets` và group health. **Không** sửa selector rule nếu group đã hiện.

### 19.3. Alert đang pending

**Quan sát:** expression `up==0` đã trả sample, `/rules` báo PENDING, chưa nhận notification.

**Diễn giải:** `for` chưa đủ; Alertmanager thường chưa nhận notification firing. Xem thời gian condition bắt đầu, cadence và `for`. **Không** coi Pending là rule hỏng.

### 19.4. Alert FIRING nhưng im lặng

**Quan sát:** Prometheus có FIRING, Alertmanager route không gửi.

**Giả thuyết:** thiếu Alertmanager connection, silence/inhibition, labels không match route, receiver auth lỗi.

**Kiểm chứng:** đi từ Prometheus alerting target → Alertmanager active alert → route/receiver logs. **Không** làm biểu thức luôn firing thêm lần nữa.

### 19.5. Helm upgrade làm mất rules

**Quan sát:** rules biến mất sau upgrade mặc dù Prometheus vẫn scrape bình thường.

**Giả thuyết:** chart render `ruleSelector` khác hoặc `release` label của rule resources đổi.

**Kiểm chứng:** so Prometheus CR **trước/sau** (nếu có bản lưu), `kubectl get prometheusrule --show-labels` và Helm release config. Phục hồi selector contract có kiểm soát, không mở `ruleSelector: {}` tràn lan.

### 19.6. Global alert báo khỏe khi mất một shard

**Quan sát:** SLI toàn cụm đẹp hơn trong lúc một Prometheus shard mất telemetry.

**Giả thuyết:** rule evaluation chạy trên partial dataset hoặc query backend trả partial response; missing shard không tham gia numerator/denominator.

**Kiểm chứng:** source inventory, coverage per shard, HA dedup, numerator/denominator population. Không tuyên bố error budget được cải thiện; gắn trạng thái **observability degraded** cho khoảng thiếu dữ liệu.

## 20. Câu hỏi và bài tập tự kiểm tra

1. `PrometheusRule` là Kubernetes CR hay tệp `prometheus.yml`?
2. Group/version/kind cơ bản của PrometheusRule là gì?
3. Vì sao `kubectl apply` thành công không chứng minh rule đã được đánh giá?
4. Phân biệt `Prometheus` CR và `PrometheusRule` CR theo trách nhiệm.
5. `ServiceMonitor` quyết định gì, và có tạo recording rule không?
6. `metadata.labels.release` dùng cho điều gì nếu `ruleSelector` đang match `release`?
7. `spec.groups[].rules[].labels.severity` có tự được `ruleSelector` nhìn thấy không?
8. `spec.groups[]` và `interval` có vai trò gì?
9. Một rule có thể khai báo đồng thời `record` và `alert` không?
10. `record` xác định tên gì và output được lưu ở đâu?
11. `alert` xác định điều gì và kết quả expression phải ra sao để tạo alert instance?
12. `for: 5m` có đảm bảo người trực nhận notification đúng năm phút sau exporter down không?
13. `keep_firing_for` giải quyết vấn đề gì và cần kiểm tra yếu tố nào trước khi dùng?
14. Vì sao metadata labels và output rule labels là hai phạm vi khác nhau?
15. `ruleSelector: null`/bỏ trống chọn bao nhiêu PrometheusRule objects theo Operator docs?
16. `ruleSelector: {}` có tác dụng gì?
17. `ruleNamespaceSelector: null` chỉ chọn những namespaces nào?
18. `ruleNamespaceSelector: {}` có ý nghĩa gì về phạm vi?
19. Một Prometheus CR có `ruleNamespaceSelector.matchLabels.team=platform` và `ruleSelector.matchLabels.release=obs`. CR ở namespace đúng nhưng thiếu `release=obs` được chọn không?
20. Namespace của Prometheus CR có tự được chọn khi `ruleNamespaceSelector` dạng matchLabels không khớp namespace ấy không?
21. `ruleSelector` và `serviceMonitorSelector` có thay thế nhau không?
22. Khi PrometheusRule ở namespace khác với Prometheus, cần kiểm tra cả hai điều gì?
23. CRD có nhưng Operator không chạy có làm rules tự xuất hiện trong Prometheus không?
24. Prometheus Operator admission webhook có phải được cài/bật ở mọi cluster không?
25. `kubectl apply --dry-run=server` có bảo đảm PromQL semantic correctness và runtime loaded không?
26. Vì sao không đưa toàn bộ PrometheusRule CRD wrapper trực tiếp vào `promtool check rules`?
27. `promtool test rules` giúp gì mà đơn thuần check syntax không làm được?
28. Trong lab, `lab:heartbeat:constant` có giá trị gì?
29. Trong lab, `lab:heartbeat:double` có giá trị gì, và tại sao?
30. Vì sao alert `vector(0) == 1` thường không có active instance?
31. Tại sao không bật `expr: vector(1)` cho alert trong Prometheus production?
32. `/rules` và `/alerts` khác nhau khi một alert rule được nạp nhưng inactive?
33. Nếu `/rules` không có một group nhưng `kubectl get prometheusrule` có CR, nên kiểm tra gì trước tiên?
34. Nếu `/rules` có group nhưng recording metric rỗng, nên kiểm tra raw metric hay `ruleSelector` trước?
35. `rate(metric[5m])` cần ít nhất bao nhiêu samples hợp lệ để cho kết quả của một Counter series?
36. Tại sao nên áp dụng `rate()` trước `sum()` cho Counters?
37. Recording metric biểu diễn RPS là Counter hay Gauge theo ngữ nghĩa?
38. Nếu recording rule bỏ label `status`, có thể truy xuất lại error series từ output tổng ấy không?
39. Với labels 10 namespaces ×100 services ×200 routes ×5 statuses ×20 pods, có thể có tối đa bao nhiêu tổ hợp?
40. Vì sao giữ raw route/pod/user ID trong recording output dễ gây cardinality explosion?
41. Nếu một recording group tạo 1.000 output series mỗi 30s, xấp xỉ bao nhiêu new samples/giây được ghi từ group này?
42. `up{job="checkout-api"} == 0` có firing nếu job hoàn toàn không có `up` series không?
43. `absent_over_time(up{job="checkout-api"}[10m])` có phát hiện một target trong số 100 targets bị mất khỏi discovery nếu 99 targets còn?
44. Nếu error ratio 6% trên 5 RPS và threshold 5% với min volume 1 RPS, điều kiện alert có đúng không?
45. Với tổng requests tăng 1.500 và errors tăng 90 trong 300s, tính RPS, error RPS và error ratio.
46. Vì sao một alert có thể PENDING liên tục trước khi FIRING?
47. Nếu alert FIRING nhưng không có notification, cần xem những thành phần nào?
48. Giữa hai HA Prometheus replicas, dedup Alertmanager notifications khác HA dedup metrics thế nào?
49. Nếu Prometheus đang scrape một shard trong hai shards, recording rule `sum(rate(...))` tại nó có là global RPS không?
50. Một PrometheusRule được hai Prometheus CR chọn có thể được đánh giá bao nhiêu lần độc lập?
51. Khi nâng kube-prometheus-stack và mất rules, nên so những object labels/selectors nào?
52. Tại sao `enforcedNamespaceLabel` không phải cơ chế authorization?
53. Một rule có label `run_id=timestamp-per-deploy` có nguy cơ nào?
54. Vì sao cần pin promtool version tương thích Prometheus runtime trong CI?
55. Nêu ba mức bằng chứng rằng PrometheusRule thực sự hoạt động, không chỉ tồn tại.
56. Giải thích tình huống rule đã nạp nhưng biểu thức trả vector rỗng.
57. Vì sao `ruleNamespaceSelector: {}` có thể làm tăng rủi ro trong cluster nhiều tenants?
58. Khi label `service` bị `sum` bỏ khỏi output, annotation `{{ $labels.service }}` có thể hiện gì?
59. Có nên xóa WAL/TSDB blocks để xóa historical recorded metric sau khi xóa PrometheusRule không?
60. Hãy thiết kế checklist canary từ một CR mới đến notification đúng người trực.

**Đáp án và gợi ý kiểm tra:**

- (1) Kubernetes CR. (2) `monitoring.coreos.com/v1`, `PrometheusRule`. (3) API acceptance khác selector/reconcile/runtime evaluation. (4) Prometheus CR định nghĩa instance và selectors; PrometheusRule định nghĩa groups/rules.
- (5) Chọn Services/scrape endpoints, không tạo rule. (6) Nhãn Kubernetes để Operator chọn object. (7) Không, nó là label output alert/recording. (8) Tập rules và chu kỳ evaluation.
- (9) Không, chỉ một trong hai. (10) Metric name mới được ghi vào TSDB của rule engine. (11) Alertname; biểu thức phải trả vector element đúng điều kiện. (12) Không, còn scrape/eval/Alertmanager/network latency.
- (13) Duy trì firing sau condition clear để giảm flapping; check version/semantics. (14) Metadata labels của CR vs sample/alert labels. (15) Không chọn object nào theo semantics Operator hiện hành.
- (16) Match tất cả objects trong selected namespaces. (17) Chỉ namespace của Prometheus CR. (18) Match tất cả namespaces Operator được phép quan sát. (19) Không; phải match cả hai. (20) Không, nếu namespace selector cụ thể không match.
- (21) Không, rules vs scrape sources. (22) `ruleNamespaceSelector` chọn namespace và `ruleSelector` chọn object labels. (23) Không. (24) Không, webhook tùy cài đặt.
- (25) Không; chỉ kiểm tra API/admission có sẵn. (26) Promtool đòi file có root `groups:`, không phải root `apiVersion/kind/spec`. (27) Xác minh kết quả đầu ra với series/tests mô phỏng.
- (28) 1. (29) 2 vì rule thứ hai trong cùng group nhân 1×2. (30) Equality trả rỗng vì 0 không bằng 1. (31) Có thể gây pager thật; label lab_only không tự chặn route.
- (32) `/rules` liệt kê rule kể cả inactive; `/alerts` phản ánh active alerts. (33) Namespace/object selectors, operator Events/reload. (34) Raw metric/expr/group health khi rule đã nạp.
- (35) Ít nhất hai samples đủ điều kiện. (36) Xử lý Counter resets per series trước aggregation. (37) Recorded Gauge giá trị tốc độ trên giây.
- (38) Không, thông tin status đã mất. (39) `10×100×200×5×20=20.000.000`. (40) Dynamic labels nhân/churn series, tốn TSDB.
- (41) `1000/30≈33,3` samples/s nếu mỗi lần eval đủ 1000 series. (42) Không, vector rỗng không firing. (43) Không, vì vẫn có series match trong cửa sổ.
- (44) Có, nếu numerator/denominator vectors tồn tại và condition duy trì. (45) `5 RPS`, `0,3 error RPS`, `6%`.
- (46) `for` chưa đủ thời gian/biểu thức có thể flapping. (47) Prometheus alerting config, Alertmanager availability, silences, inhibitions, routing/receiver delivery.
- (48) Alertmanager dedup alert identities/notifications; metrics query dedup chọn một logical replica stream. (49) Không, chỉ shard-local. (50) Mỗi Prometheus riêng đánh giá rule nếu được chọn.
- (51) Prometheus `ruleSelector/ruleNamespaceSelector`, PrometheusRule metadata labels, Namespace labels. (52) Label tự khai báo không xác thực/ngăn user không có quyền.
- (53) Series churn và alert identity thay đổi sau deploy. (54) Khác functions/fields/parser semantics giữa versions. (55) CR match selectors; xuất hiện ở `/rules`; recording output/alert state đúng.
- (56) Input metric mất, selector sai, cửa sổ thiếu samples, vector matching rỗng. (57) Mở rộng blast radius cho mọi rules của tenants. (58) Có thể rỗng vì label service đã bị loại khỏi result vector.
- (59) Không, để retention xử lý; xóa live TSDB là nguy hiểm. (60) Validate offline → API dry-run → canary selector → `/rules` → test PromQL/state → Alertmanager route → post-deploy metrics/rollback.

## 21. Checklist nghiệm thu PrometheusRule

### 21.1. Namespace, Operator và selector

- [ ] Có CRD `prometheusrules.monitoring.coreos.com` đúng version.
- [ ] Operator thực sự quản lý Prometheus CR đang được chọn.
- [ ] Prometheus instance/namespace/labels được xác định, không đoán Helm release.
- [ ] `ruleSelector` chọn đúng `PrometheusRule.metadata.labels`; biết rõ `null` khác `{}`.
- [ ] `ruleNamespaceSelector` chọn đúng namespace labels; không mở rộng all-namespaces ngoài nhu cầu.
- [ ] Operator có RBAC/watch scope hợp lệ, không có rejection Events/logs.
- [ ] Rule groups xuất hiện ở `/rules` của đúng Prometheus, trạng thái health OK.

### 21.2. Tính đúng của recording rules

- [ ] Raw metric nguồn có thật, type/unit/labels đúng, đủ samples trong cửa sổ.
- [ ] Counter dùng `rate()` trước aggregation, không tính `rate` trên recorded Gauge rate.
- [ ] Recording metric name/labels có data contract, không trùng output owner khác.
- [ ] Giữ đủ labels cho downstream SLI/alerts; không giữ labels động vô hạn.
- [ ] Numerator/denominator lấy cùng population và tránh double-count HA.
- [ ] Rule group interval/rule duration/headroom đáp ứng SLO và capacity.
- [ ] Recorded metric được query kiểm chứng bằng giá trị kỳ vọng, có test no-data/reset.

### 21.3. Tính đúng của alerting rules

- [ ] Alert expression trả đúng các series/conditions, không nhầm No data với OK.
- [ ] `for`/`keep_firing_for` (nếu có) phù hợp phiên bản và thời gian phát hiện.
- [ ] Có chính sách cho `up=0`, target biến mất khỏi discovery và missing-data coverage.
- [ ] Error ratio có min traffic hoặc SLO/burn-rate guardrails phù hợp.
- [ ] Severity/team/service/environment labels đúng Alertmanager routes.
- [ ] Annotations tường minh, có runbook, không chứa PII/secrets.
- [ ] Test pending/firing/notification trong môi trường cô lập, không gây alert storms production.
- [ ] HA Prometheus và Alertmanager dedup notifications theo identity thực.

### 21.4. Triển khai, bảo mật và vận hành

- [ ] Source of truth là GitOps/Helm, có review và revert commit.
- [ ] `kubectl apply --dry-run=server` PASS nhưng không coi đó là đủ.
- [ ] `promtool check rules` chạy trên extracted rule file, unit tests có representative cases.
- [ ] Admission webhook/Operator reconcile/reloader/Prometheus runtime được giám sát.
- [ ] Người tạo/đổi CR có RBAC tối thiểu; cross-namespace trust boundary được bảo vệ.
- [ ] Rule duration/missed iterations, Head series/churn, CPU/RAM/IOPS không vượt budget.
- [ ] Global rules có dữ liệu đủ shards và HA dedup; không chỉ query local shard.
- [ ] Đã có dashboard đối chiếu recording output, alert health và coverage expected.
- [ ] Khi nâng chart/Operator/Prometheus, selectors/fields/runtime functions được regression-test.
- [ ] Có kế hoạch rollback labels/schemas, không sửa live TSDB hoặc generated configs thủ công.

## 22. Tài liệu chính thức và kết luận

Tài liệu tham khảo dưới đây cần đối chiếu với **phiên bản Prometheus Operator, kube-prometheus-stack và Prometheus thực sự triển khai**. Nhiều CRD fields mới có minimum version, có thể khác giữa Prometheus và ThanosRuler:

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `PrometheusRule`, `PrometheusSpec.ruleSelector`, `ruleNamespaceSelector`, Rule/RuleGroup fields và version constraints.
- [Prometheus Operator — Alerting/Deploying Prometheus Rules](https://prometheus-operator.dev/docs/developer/alerting/) — cách Prometheus chọn PrometheusRule theo labels/namespaces, ví dụ null/empty selector.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/) — resource selectors và ngữ nghĩa Kubernetes label selectors.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — resource rejections, Kubernetes Events, generated config/reconcile issues.
- [Prometheus Operator — Admission webhook](https://prometheus-operator.dev/docs/platform/webhook/) — validation/mutation cho `PrometheusRule`, TLS, webhook configuration.
- [Prometheus Operator — GitHub](https://github.com/prometheus-operator/prometheus-operator) — triển khai Operator và CRD definitions theo release.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule file format, evaluation/order và `promtool`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `for`, labels, annotations và alert states.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` và test fixtures.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, staleness và query functions.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `absent_over_time`, `histogram_quantile` và Counter reset behavior.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching, comparison/filtering.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, grouping, silences, inhibition và notification delivery.
- [Prometheus Community — kube-prometheus-stack Helm chart](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) — chart versions/values/templates; xác minh release đang dùng.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRDs, API validation và controller behavior.
- [Kubernetes — Label selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — matchLabels/matchExpressions và namespace/object metadata.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền namespace-scoped cho người triển khai PrometheusRules.

**Kết luận:** `PrometheusRule` giúp quản lý **recording rules** và **alerting rules** như tài nguyên Kubernetes declarative, nhưng việc tạo CR chỉ là bước đầu. Một rule hoạt động khi **Prometheus CR chọn đúng namespace và object labels**, Operator reconcile/validate được, Prometheus nạp group qua rule files, PromQL có dữ liệu đúng phạm vi và Alertmanager nhận/routing đúng nếu cần notification. Hai selectors `ruleSelector` và `ruleNamespaceSelector` có ngữ nghĩa **`null` khác `{}`** cần kiểm tra ngay khi CR tồn tại nhưng `/rules` rỗng. Với production, ưu tiên rules có output labels hữu hạn, rate-before-sum, SLO đủ population, HA dedup/coverage, admission/CI tests, RBAC phù hợp và migration/rollback có kiểm soát. **Một rule Kubernetes được “Accepted” chưa phải rule Prometheus được “Evaluated”; bằng chứng hoàn thành nằm ở dữ liệu, trạng thái alert và đường thông báo thực tế.**
