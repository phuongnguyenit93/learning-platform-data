# DatadogAgent resource, values.yaml và Kubernetes Secret

Khi triển khai Datadog trên Kubernetes, cần phân biệt cấu hình mong muốn của Agent, công cụ biến cấu hình đó thành workload và nơi cung cấp credentials. Ba thứ thường xuất hiện là tài nguyên `DatadogAgent`, file Helm values và Kubernetes `Secret`.

Chúng không phải ba định dạng thay thế trực tiếp cho nhau. Hiểu đúng vai trò sẽ giúp bạn sửa đúng nơi, tránh chạy trùng Agent và vận hành được việc đổi cấu hình hoặc luân chuyển khóa.

## 1. Ba thành phần có trách nhiệm khác nhau

| Thành phần | Được đọc bởi | Chứa gì | Cách sử dụng |
|---|---|---|---|
| `DatadogAgent` resource | Datadog Operator | Trạng thái Agent mong muốn theo CRD | Gửi đến Kubernetes API |
| Helm values | Helm chart tương ứng | Các giá trị chart dùng để render manifests | Truyền bằng `-f` khi render/install/upgrade |
| Kubernetes `Secret` | Kubernetes và workload/controller được cấu hình | Dữ liệu nhạy cảm hoặc thông tin xác thực | Tham chiếu theo tên và key |

Datadog Operator liên tục reconcile tài nguyên `DatadogAgent`. Chart Agent dùng values để render các Kubernetes objects tại thời điểm triển khai/nâng cấp. [Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/).

Một quy ước vận hành dễ hiểu là:

- Cấu hình thu thập nằm trong manifest hoặc values được quản lý phiên bản.
- Giá trị secret được cung cấp qua cơ chế quản lý secret.
- Cấu hình triển khai chỉ giữ tham chiếu đến secret.
- Workload do controller hoặc release nào quản lý phải được ghi rõ.

### Hai luồng cơ bản

```mermaid
flowchart TD
    OV[Operator chart values] --> O[Datadog Operator]
    D[DatadogAgent resource] --> O
    O --> W1[Agent workloads do Operator quản lý]
    AV[Datadog Agent chart values] --> H[Helm render và release]
    H --> W2[Agent workloads do Helm quản lý]
    S[Kubernetes Secret] --> W1
    S --> W2
```

Sơ đồ thể hiện hai phương án để học và so sánh. Trong một phạm vi node/workload cụ thể, chọn chủ sở hữu Agent rõ ràng; không triển khai cả hai phương án như hai bộ Agent độc lập chỉ để “đủ cấu hình”.

## 2. Phân biệt hai chart cùng có thể dùng values.yaml

Hai tên chart thường gặp:

| Chart | Vai trò chính |
|---|---|
| `datadog/datadog-operator` | Cài và cấu hình Operator |
| `datadog/datadog` | Cài Agent trực tiếp theo chart Agent |

Cả hai đều có thể nhận file tên `values.yaml`, nhưng schema của chúng khác nhau.

Ví dụ file `operator-values.yaml` dùng để cấu hình controller không tự biến một key của chart Agent thành cấu hình Agent. Trong hướng Operator, phần lớn cấu hình Agent nằm trong tài nguyên `DatadogAgent` được controller quản lý.

Tài liệu cài đặt Datadog trình bày Operator và Helm như các đường triển khai riêng. [Install the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

### Tên file không xác định ý nghĩa

Các tên sau chỉ là quy ước:

```text
operator-values.yaml
datadog-values.yaml
datadog-agent.yaml
datadog-credentials
```

Một file tên `datadog-agent.yaml` có thể chứa sai schema nếu nội dung được sao chép nhầm. Luôn đọc cấu trúc và xác định công cụ nào tiêu thụ nó.

| Kiểm tra | DatadogAgent manifest | Agent chart values |
|---|---|---|
| `apiVersion` và `kind` | Có ở tài nguyên | Không bắt buộc theo dạng values |
| `spec.global.clusterName` | Đường dẫn Operator | Không phải key Agent chart |
| `datadog.clusterName` | Không phải đường dẫn spec | Key Agent chart |
| Cách đưa vào hệ thống | `kubectl apply` hoặc GitOps cho resource | `helm ... -f` hoặc GitOps Helm |
| Validation chính | CRD schema và controller | Chart schema/templates và Kubernetes API |

## 3. Chọn phạm vi, namespace và phiên bản trước

Trước khi chuẩn bị manifest, ghi lại:

- Kubernetes context và cluster đích.
- Namespace dành cho Datadog.
- Datadog site của organization.
- Cluster name ổn định.
- Phiên bản Operator/chart/Agent dự kiến.
- Nguồn cấp credentials.
- Tính năng cần bật ở đợt đầu.
- Cơ chế quản lý thay đổi và rollback.

Ví dụ dùng xuyên suốt bài:

```text
Namespace: observability
DatadogAgent name: datadog
Helm Agent release nếu chọn hướng Helm: datadog-agent
Secret name: datadog-credentials
Secret API key field: api-key
Cluster name: learning-staging
Datadog site: điền theo organization thực tế
```

Namespace là phần của định danh tài nguyên. Một Secret tên `datadog-credentials` ở `default` không tự đáp ứng tham chiếu trong `observability`.

Giữ Secret và Agent consuming resource trong namespace được thiết kế cho chúng. Không dùng việc “Secret có tồn tại đâu đó trong cluster” làm bằng chứng tham chiếu hợp lệ.

### Phân biệt các phiên bản

Chart version, Operator version, Agent version và Kubernetes API version không phải một con số.

Một chart mới có thể sinh manifest khác dù values bạn giữ nguyên. Một field có trong tài liệu mới có thể chưa được CRD/controller đang cài hỗ trợ. Chọn phiên bản cụ thể, xem schema tương ứng và kiểm chứng trước khi nâng cấp.

## 4. Kubernetes Secret: tên object và tên key khác nhau

Một Secret có thể minh họa cấu trúc như sau:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: datadog-credentials
  namespace: observability
type: Opaque
stringData:
  api-key: "<DATADOG_API_KEY_FROM_APPROVED_SECRET_SOURCE>"
```

Placeholder không phải khóa hợp lệ. Manifest này dùng để hiểu cấu trúc; không commit bản có giá trị khóa thật vào repository.

| Thành phần | Ý nghĩa |
|---|---|
| `metadata.name` | Tên Secret object |
| `metadata.namespace` | Namespace của object |
| `api-key` | Tên trường dữ liệu bên trong Secret |
| Giá trị của `api-key` | Nội dung Datadog API key |

Kubernetes `stringData` nhận chuỗi và chuyển vào `data`; `data` dùng giá trị base64. Base64 là biểu diễn dữ liệu, không phải mã hóa bảo mật. Bảo vệ Secret còn cần quyền truy cập và cơ chế bảo vệ lưu trữ phù hợp. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### Secret không thay API key bằng tên của nó

Ví dụ:

```text
Secret object: datadog-credentials
Data key: api-key
Secret value: khóa thật do hệ thống quản lý credentials cung cấp
```

Không dùng chuỗi `datadog-credentials` làm giá trị API key. Đó chỉ là tên để tra cứu object.

Tương tự, `api-key` không phải tên Secret trừ khi bạn chủ đích đặt như vậy. Giữ tên dễ phân biệt giúp giảm lỗi khi vận hành.

## 5. Tạo Secret mà không đưa khóa vào câu lệnh

Trong môi trường thực tế, ưu tiên cơ chế quản lý secret của tổ chức: đồng bộ từ secret manager, controller quản lý secret hoặc pipeline cung cấp dữ liệu với quyền phù hợp.

Nếu cần tạo Secret cho bài thực hành và đã có một file credentials được cấp theo quy trình an toàn, ví dụ shell:

```bash
kubectl create secret generic datadog-credentials --namespace observability --from-file=api-key=/run/credentials/datadog-api-key --dry-run=client -o yaml | kubectl apply -f -
```

Đường dẫn là file trên máy hoặc môi trường chạy `kubectl`, không phải tự động là file trong Pod. File phải chứa đúng giá trị cần dùng; kiểm tra định dạng tại nguồn mà không in khóa ra màn hình.

Pipeline trên chuyển manifest Secret qua stdin của lệnh apply. Nó không tạo quyền bảo mật mới và không thay cơ chế kiểm soát log của CI. Tránh bật shell tracing hoặc lưu đầu ra chứa Secret.

Nếu Secret đã chứa nhiều key, không dùng thao tác thay thế thiếu dữ liệu để vô tình xóa các key khác. Cập nhật bằng cơ chế quản lý secret đang sở hữu object.

### Những cách dễ làm lộ dữ liệu

- Đặt khóa thật trong `--set datadog.apiKey=...`.
- Dán khóa vào một manifest rồi commit.
- Đưa toàn bộ Secret YAML vào ticket.
- In environment của Agent khi debug.
- Lưu rendered output có inline Secret vào log CI.

Đối với cấu hình triển khai có thể chia sẻ, giữ tên Secret và key cần tham chiếu là đủ.

## 6. Hướng A: Operator và tài nguyên DatadogAgent

Hướng này cần Operator/controller và CRD tương ứng trước khi Kubernetes chấp nhận tài nguyên `DatadogAgent`.

Ví dụ tài nguyên tối thiểu cho credentials và nhận diện:

```yaml
apiVersion: datadoghq.com/v2alpha1
kind: DatadogAgent
metadata:
  name: datadog
  namespace: observability
spec:
  global:
    clusterName: learning-staging
    site: "<DATADOG_SITE>"
    credentials:
      apiSecret:
        secretName: datadog-credentials
        keyName: api-key
```

Thay `<DATADOG_SITE>` bằng site thật, chẳng hạn `datadoghq.com` hoặc `datadoghq.eu` theo organization. Không chọn site dựa riêng trên vị trí đặt Kubernetes cluster.

Trong schema Operator:

- `secretName` là tên Secret.
- `keyName` là trường bên trong Secret.
- `clusterName` và `site` nằm dưới `spec.global`.

Cấu trúc credentials được tài liệu Operator mô tả tại `global.credentials.apiSecret`. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

### Trình tự triển khai minh họa

Các lệnh sau dùng cho môi trường đã chọn và được phép triển khai. Đây là hướng dẫn bài học, chưa phải kết quả triển khai thực tế.

```bash
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm upgrade --install datadog-operator datadog/datadog-operator --namespace observability --create-namespace --version "<OPERATOR_CHART_VERSION>"
```

Thay version placeholder bằng phiên bản đã chọn. Nếu môi trường đã có Operator được nền tảng quản lý, dùng Operator đó theo phạm vi được cấu hình; không cài thêm controller chỉ vì bắt đầu một bài thực hành.

Sau khi Operator/CRD sẵn sàng và Secret đã tồn tại đúng namespace:

```bash
kubectl get crd datadogagents.datadoghq.com
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
```

Dry-run server kiểm tra khả năng Kubernetes API tiếp nhận tài nguyên trong môi trường đó. Nó không chứng minh API key hợp lệ hoặc Agent gửi được dữ liệu.

### Reconcile khác với sửa Pod trực tiếp

Operator pattern dùng controller đưa trạng thái thực tế về trạng thái mong muốn. Vì vậy cấu hình bền vững nằm ở resource mà controller quản lý. [Kubernetes Operator pattern](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/).

Sửa trực tiếp DaemonSet/Pod do Operator sinh có thể bị reconcile thay lại. Để thay Agent, cập nhật `DatadogAgent` hoặc điểm override được schema hỗ trợ.

## 7. Hướng B: chart Agent và datadog-values.yaml

Nếu chọn chart `datadog/datadog`, một file values cơ bản có thể là:

```yaml
datadog:
  clusterName: learning-staging
  site: "<DATADOG_SITE>"
  apiKeyExistingSecret: datadog-credentials
```

Không đặt cấu trúc `spec.global.credentials.apiSecret` vào file này. Helm chart không tự chuyển schema Operator thành schema values.

Trong chart Datadog, `apiKeyExistingSecret` tham chiếu Secret có trường `api-key`. Trường dành cho application key là `appKeyExistingSecret`, dùng key `app-key`. [Datadog Agent chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

### Render trước khi triển khai

```bash
helm show values datadog/datadog --version "<AGENT_CHART_VERSION>"
helm template datadog-agent datadog/datadog --namespace observability --version "<AGENT_CHART_VERSION>" -f datadog-values.yaml
```

Dùng version cụ thể và kiểm tra rendered objects, secret references cùng feature settings. Nếu cấu hình còn chứa inline credentials, rendered output có thể chứa dữ liệu nhạy cảm; xử lý đầu ra theo chính sách bảo mật.

```bash
helm upgrade --install datadog-agent datadog/datadog --namespace observability --create-namespace --version "<AGENT_CHART_VERSION>" -f datadog-values.yaml
```

Secret cần có ở namespace release trước khi các workload cần nó khởi động. `--create-namespace` không tự tạo Secret mà bạn tham chiếu.

### Values là đầu vào của chart

Helm kết hợp default values của chart với giá trị do người triển khai cung cấp. File truyền bằng `-f` và tham số `--set` có vai trò override theo quy tắc của Helm. [Helm values files](https://helm.sh/docs/chart_template_guide/values_files/).

Chỉ ghi những giá trị bạn chủ đích quản lý, thay vì sao chép toàn bộ defaults rồi vô tình giữ một tập mặc định cũ khi nâng chart.

Không dùng `kubectl apply -f datadog-values.yaml` như thể đây là manifest Kubernetes. Values cần được chart render trước.

## 8. Đối chiếu cùng một ý định giữa hai schema

| Ý định | DatadogAgent | Agent chart values |
|---|---|---|
| Tên cluster | `spec.global.clusterName` | `datadog.clusterName` |
| Datadog site | `spec.global.site` | `datadog.site` |
| Secret API key | `spec.global.credentials.apiSecret.secretName` | `datadog.apiKeyExistingSecret` |
| Key bên trong Secret API | `apiSecret.keyName` | `api-key` theo chart |
| Bật logs | `spec.features.logCollection.enabled` | `datadog.logs.enabled` |
| Thu logs mọi container mặc định | `spec.features.logCollection.containerCollectAll` | `datadog.logs.containerCollectAll` |
| App key reference khi cần | `spec.global.credentials.appSecret` | `datadog.appKeyExistingSecret` |

Đối chiếu các field của phiên bản đang dùng trước khi áp dụng. Bảng giúp hiểu vị trí, không thay schema đầy đủ.

### Ví dụ mở logs có chủ đích

Operator:

```yaml
spec:
  features:
    logCollection:
      enabled: true
      containerCollectAll: false
```

Helm Agent chart:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
```

Đây là các fragment để hợp nhất vào cấu hình hiện có. Khi collect-all tắt, cần cấu hình nguồn logs tường minh cho workload được chọn. Bật log collection không tự chứng minh mọi container đã có logs. [Kubernetes log collection](https://docs.datadoghq.com/containers/kubernetes/log/).

Không bật nhiều tính năng cùng lúc chỉ để giống một ví dụ “all features”. Mỗi tính năng có yêu cầu dữ liệu, quyền, tài nguyên và phạm vi thu thập riêng.

## 9. API key, application key và Cluster Agent token

Các giá trị này có mục đích khác nhau:

| Credential | Mục đích | Nơi dùng trong ví dụ |
|---|---|---|
| API key | Agent gửi dữ liệu vào Datadog | Secret key `api-key` |
| Application key | Gọi Datadog API cho tính năng cần quyền tương ứng | Secret key `app-key` khi tính năng yêu cầu |
| Cluster Agent token | Xác thực trao đổi nội bộ Agent–Cluster Agent | Cấu hình riêng do triển khai quản lý |
| Image pull secret | Truy cập private image registry | Pod/image pull configuration |

Datadog phân biệt API key cho intake với application key cho truy cập API. Application key cần quyền/scopes phù hợp tính năng; không tự dùng quyền quản trị rộng cho một tác vụ chỉ đọc metrics. [API and application keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Không đưa API key vào trường Cluster Agent token hoặc dùng image-pull Secret để thay Secret credentials Datadog.

### Application key chỉ thêm khi cần

Ví dụ external metrics server phục vụ autoscaling cần application key theo hướng dẫn tương ứng.

Operator fragment:

```yaml
spec:
  global:
    credentials:
      appSecret:
        secretName: datadog-application-credentials
        keyName: app-key
  features:
    externalMetricsServer:
      enabled: true
```

Agent chart fragment:

```yaml
datadog:
  appKeyExistingSecret: datadog-application-credentials
clusterAgent:
  enabled: true
  metricsProvider:
    enabled: true
```

Các fragment được hợp nhất với cấu hình API key đã có. Secret application key cũng phải được cung cấp đúng cách. [Further configure the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/configuration/).

Không thêm app key chỉ để khắc phục mọi lỗi gửi logs. Trước hết xác định thành phần lỗi đang dùng loại credential nào.

## 10. Xác minh theo ba tầng

Một lần triển khai hoàn tất không chỉ là lệnh trả về thành công.

### Tầng 1: cấu hình được chấp nhận

Với Operator:

```bash
kubectl get datadogagents -n observability
kubectl describe datadogagent datadog -n observability
```

Xem status, conditions, events và thông báo lỗi có trong phiên bản. Không coi resource tồn tại là bằng chứng controller đã reconcile xong.

Với Helm:

```bash
helm list -n observability
helm status datadog-agent -n observability
```

Xác nhận release và chart version đúng. Release deployed chưa chứng minh mọi Agent workload đã khỏe hoặc đã xuất dữ liệu.

### Tầng 2: workloads và tham chiếu credentials hoạt động

```bash
kubectl get daemonsets,deployments,pods -n observability
kubectl get events -n observability --sort-by=.metadata.creationTimestamp
```

Đối chiếu số Agent Pods với phạm vi node được phép chạy, cùng trạng thái workloads khác đã cấu hình.

Kiểm tra Secret object đúng namespace mà không yêu cầu in giá trị:

```bash
kubectl get secret datadog-credentials -n observability
```

Sự tồn tại của object chưa chứng minh bên trong có đúng key. Xác minh danh sách tên key qua công cụ của nguồn secret hoặc định dạng chỉ in tên trường; không đưa `data` hoặc `stringData` vào output chia sẻ.

Nếu Agent Pod báo `CreateContainerConfigError`, xem events để biết có thiếu Secret/key hay nguyên nhân khác. Nếu ImagePullBackOff, kiểm tra registry/image pull credentials; đó là đường xác thực khác với API key Datadog.

### Tầng 3: dữ liệu đến đúng organization/site

- Agent status có check cần thiết và không lỗi xác thực liên tục.
- Host/container dữ liệu mới xuất hiện theo cluster dự kiến.
- Tags và site đúng.
- Một workload thử có telemetry mong đợi.
- Tính năng chưa bật được phân biệt với tính năng lỗi.

Pod Running chỉ chứng minh một phần của vòng đời Kubernetes. Nó không xác nhận toàn bộ đường gửi telemetry.

## 11. Namespace và quyền là phần của tham chiếu

Một bộ ví dụ nhất quán:

```text
DatadogAgent:
  namespace = observability

Agent Helm release nếu chọn hướng Helm:
  namespace = observability

Secret:
  namespace = observability
  name = datadog-credentials
  data key = api-key
```

Không dựa vào namespace mặc định của terminal, vì context có thể trỏ đến namespace khác. Đưa namespace vào manifest và lệnh quan trọng.

### Phạm vi Operator theo dõi

Operator phải được cấu hình để quản lý namespace/resource tương ứng. Nếu `DatadogAgent` tồn tại nhưng không có workload mới hoặc status phù hợp, kiểm tra controller đang chạy, watch scope và quyền.

Không cấp quyền rộng hơn ngay khi gặp lỗi. Xác định thao tác bị từ chối và thành phần thực hiện nó: người chạy kubectl, Helm, Operator hay Agent ServiceAccount.

### Secret access không chỉ là quyền get

Kubernetes lưu ý quyền list/watch Secrets có thể đọc dữ liệu Secret trong phạm vi đó. Quyền tạo workload trong namespace cũng cần được quản lý theo ranh giới bảo mật của tổ chức. [Information security for Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#information-security-for-secrets).

Không coi một Secret là an toàn chỉ vì người dùng không được chạy lệnh get cụ thể nhưng vẫn có quyền đủ để đưa secret vào workload của họ.

## 12. Luân chuyển khóa: cập nhật Secret và xác nhận consumer

Thay giá trị trong Secret là một bước của luân chuyển, không tự chứng minh mọi tiến trình đã dùng giá trị mới.

Kubernetes phân biệt Secret được mount thành file với Secret dùng làm biến môi trường. Secret cập nhật không tự thay biến môi trường đã nạp trong container đang chạy; cần cơ chế cập nhật consumer phù hợp. [Distribute credentials securely using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

### Một quy trình có thể kiểm chứng

1. Chuẩn bị khóa mới theo quyền quản lý của tổ chức.
2. Cập nhật đúng Secret qua hệ thống đang sở hữu nó.
3. Xác định cách Agent nhận credentials trong deployment thực tế.
4. Xác nhận Operator/chart và workloads đã xử lý thay đổi theo phiên bản.
5. Nếu cần rollout, thực hiện bằng cơ chế quản lý đúng owner.
6. Kiểm tra dữ liệu mới gửi thành công.
7. Chỉ thu hồi khóa cũ khi đã xác nhận các consumer cần thiết chuyển xong.

Không mặc định Operator luôn tự restart tất cả Agent khi Secret thay đổi. Cũng không mặc định mọi Agent đều cần thao tác giống nhau. Kiểm tra hành vi và kết quả thực tế.

Nếu Secret được external controller đồng bộ, sửa thủ công object có thể bị controller ghi đè. Cập nhật tại nguồn chuẩn.

### Tham chiếu không đổi nhưng dữ liệu đã đổi

Khi Secret vẫn tên `datadog-credentials` và key vẫn `api-key`, manifest có thể không thay đổi. Vì vậy một diff không có thay đổi ở values chưa chứng minh credentials chưa xoay.

Ngược lại, đổi tên Secret trong values không chứng minh Secret mới đã được tạo hoặc có khóa hợp lệ.

## 13. Quản lý cấu hình nhiều môi trường

Nên tách các giá trị không nhạy cảm theo môi trường, đồng thời giữ schema đúng công cụ.

Ví dụ:

```text
Staging:
  clusterName = learning-staging
  site = site của organization staging
  Secret reference = datadog-credentials-staging

Production:
  clusterName = learning-production
  site = site của organization production
  Secret reference = datadog-credentials-production
```

Namespace hoặc cluster khác nhau có thể dùng cùng tên Secret; cần định danh đầy đủ khi quản lý.

### Helm values theo lớp

Bạn có thể có values nền và values môi trường theo chính sách triển khai:

```bash
helm template datadog-agent datadog/datadog --namespace observability --version "<AGENT_CHART_VERSION>" -f values-base.yaml -f values-staging.yaml
```

Đọc quy tắc merge của Helm và xem kết quả render. Không giả định các danh sách như environment variables luôn được nối theo ý muốn, hoặc một file nhỏ sẽ tự giữ mọi giá trị từng được đặt bằng CLI.

Tránh phụ thuộc vào những `--set` không được ghi nhận. Nguồn cấu hình của release cần đủ để người khác tái tạo và review.

### Operator manifests theo môi trường

Trong hướng Operator, môi trường có thể được tổ chức bằng công cụ quản lý manifest mà nhóm đã chọn. Dù dùng cách nào, kết quả cần là một `DatadogAgent` hợp lệ với site, cluster, secret references và feature settings rõ ràng.

Không trộn template chứa placeholder chưa được thay với tài nguyên đã sẵn sàng apply. Kiểm tra bản cuối trước khi gửi đến API server.

## 14. Upgrade và rollback có nhiều đối tượng

Với Operator, một lần thay đổi có thể liên quan:

- Chart/controller Operator.
- CRD và schema.
- DatadogAgent spec.
- Agent/Cluster Agent images.
- Secret hoặc nguồn đồng bộ secret.

Với chart Agent, thay đổi có thể liên quan chart version, values, images và Secret references.

Helm upgrade hỗ trợ cập nhật release theo chart và values đã chọn. Các lựa chọn tái sử dụng values cần được dùng có chủ đích. [Helm upgrade](https://helm.sh/docs/helm/helm_upgrade/).

### Đừng coi rollback release là khôi phục mọi thứ

Rollback một Helm release không tự phục hồi giá trị của Secret được quản lý bên ngoài. Thu hồi khóa cũ cũng không được đảo ngược chỉ bằng rollback workload.

Tương tự, downgrade controller cần được đánh giá cùng CRD/schema và tài nguyên hiện có, không chỉ đổi image tag.

Một bản ghi trước đổi cấu hình nên có:

| Hạng mục | Nội dung |
|---|---|
| Owner | Controller/release quản lý Agent |
| Version | Chart, Operator, Agent và API schema |
| Cấu hình | Manifest/values được review |
| Credentials | Tên nguồn Secret và references, không giá trị |
| Phạm vi | Cluster, namespace, node groups |
| Kiểm chứng | Tín hiệu và điều kiện khỏe |
| Rollback | Artifact/cấu hình và giới hạn khôi phục |

Giữ một thay đổi có thể quan sát ở phạm vi nhỏ khi phù hợp. Đừng thay đồng thời site, credentials, chart major version và toàn bộ feature settings rồi cố chẩn đoán một lỗi xuất dữ liệu.

## 15. Tránh hai chủ sở hữu cùng quản lý Agent

Có thể dùng Helm để cài Operator và Operator để quản lý Agent. Điều đó không đồng nghĩa đang chạy hai bộ Agent.

Nguy cơ xuất hiện khi:

```text
Helm release A triển khai Agent trực tiếp trên các node
                     +
DatadogAgent resource B yêu cầu Operator triển khai thêm Agent
                     +
Hai tập cùng thu cùng workload ngoài chủ đích
```

Hệ quả có thể là thu thập trùng, cạnh tranh cổng/tài nguyên và khó xác định cấu hình hiệu lực.

Trước khi cài thêm, kiểm kê releases, DatadogAgent resources và DaemonSets/Deployments hiện tại. Xác định owner references hoặc labels quản lý tương ứng.

Nếu cần chuyển cách quản lý, lập kế hoạch riêng: phạm vi canary, mapping tính năng, credentials, khoảng chuyển và điều kiện ngừng đường cũ. Không xóa tùy tiện các workload mà chưa xác định owner.

## 16. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không nhận kind DatadogAgent | CRD đã cài chưa, apiVersion có được hỗ trợ không |
| Resource tồn tại nhưng không có Agent | Operator health, watch scope, quyền và status |
| Field không có hiệu lực | Đúng schema/chart version không, có bị override không |
| Secret not found | Namespace và secretName |
| Không tìm thấy key trong Secret | `api-key`, `app-key` hoặc keyName đã khai báo |
| Agent lỗi xác thực | Giá trị credential, site, trạng thái khóa |
| ImagePullBackOff | Image reference, registry, network và imagePullSecrets |
| Pod Running nhưng không có dữ liệu | Agent checks, egress, endpoint/site và credentials |
| Đổi Secret nhưng lỗi vẫn tiếp tục | Consumer đã nhận giá trị mới chưa |
| Cấu hình tự quay lại | Controller/GitOps/external secret manager sở hữu object |
| Logs chưa xuất hiện | Tính năng và nguồn logs đã cấu hình chưa |
| Hai bộ Agent cùng chạy | Operator resources và Helm releases chồng phạm vi |

Không dùng việc tắt TLS verification hoặc cấp cluster-admin làm bước sửa mặc định. Chẩn đoán cần bám vào lỗi cụ thể của từng thành phần.

Khi chia sẻ thông tin, có thể gửi resource status, versions, event đã che dữ liệu và references. Không cần gửi Secret value để mô tả “namespace sai” hoặc “keyName sai”.

## 17. Case study: Helm upgrade thành công nhưng Agent không khởi động

Nhóm dùng chart Agent trực tiếp. Values khai báo:

```yaml
datadog:
  apiKeyExistingSecret: datadog-credentials
```

Release ở namespace `observability`, nhưng Secret cùng tên lại được tạo ở `default`. Helm nhận values và tạo manifests, nhưng Agent workload không lấy được Secret cần thiết.

### Điều tra

Nhóm kiểm tra:

1. Namespace của release.
2. Pod events.
3. Namespace của Secret.
4. Key bên trong Secret.
5. Đường secret reference trong manifest được render.

Không cần decode hoặc gửi khóa cho người hỗ trợ để xác định lỗi namespace.

### Sửa tại nguồn

Cấp Secret đúng namespace bằng cơ chế quản lý secret của môi trường, rồi xác nhận workload khởi động và gửi dữ liệu.

Nếu chỉ sửa tên Secret trong một Pod đang chạy, thay đổi có thể không bền vững và không giải quyết nguồn cấu hình.

### Bằng chứng hoàn thành

- Secret reference đúng namespace/name/key.
- Workload khỏe.
- Agent không còn lỗi credentials liên quan.
- Dữ liệu mới đến đúng site và cluster.
- Manifest/values cùng nguồn secret được quản lý nhất quán.

## 18. Bài tập thực hành

Chọn một hướng triển khai trong môi trường học: Operator hoặc chart Agent.

Chuẩn bị các đầu ra:

1. Bảng phiên bản và namespace.
2. Secret schema với tên object/key, không chứa giá trị thật trong tài liệu.
3. DatadogAgent manifest hoặc Agent chart values đúng schema.
4. Kết quả render hoặc server-side validation phù hợp.
5. Trạng thái controller/release và Agent workloads.
6. Bằng chứng telemetry mới đến đúng cluster.
7. Kế hoạch đổi một feature setting.
8. Kế hoạch luân chuyển credentials có bước kiểm chứng consumer.
9. Danh sách dữ liệu được phép chia sẻ khi troubleshooting.

Sau đó giải thích:

- Vì sao `apiSecret.keyName` và `apiKeyExistingSecret` không phải cùng loại giá trị?
- Vì sao một file values không được apply trực tiếp như resource?
- Vì sao dùng Helm để cài Operator vẫn có thể là mô hình một chủ sở hữu Agent?
- Vì sao Secret cập nhật chưa chứng minh Agent đang dùng khóa mới?
- Vì sao rollback release không tự khôi phục credentials bên ngoài?

Kết quả tốt là một cấu hình có owner rõ ràng, tham chiếu credentials đúng, có thể tái tạo và kiểm chứng được từ Kubernetes resource đến dữ liệu trong Datadog.