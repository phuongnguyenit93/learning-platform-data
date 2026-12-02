# Cài đặt bằng Datadog Operator hoặc Helm

Cài Datadog trên Kubernetes là triển khai một hệ thống thu thập có nhiều thành phần và quyền truy cập, không chỉ tạo một pod chạy Agent. Cần xác định ai quản lý cấu hình, Agent có chạy trên các node cần quan sát không, Cluster Agent có đọc được dữ liệu cluster và telemetry có tới đúng tổ chức Datadog không.

Bài này trình bày hai nhánh thực hành: dùng Datadog Operator với resource `DatadogAgent`, hoặc dùng Helm chart để quản lý cấu hình Agent. Chọn một nhánh cho một lab Linux thông thường; không cài cả hai bộ Agent lên cùng cluster để làm theo bài. Các cluster có hạn chế riêng như Autopilot, serverless nodes, Windows hoặc OpenShift cần cấu hình theo distribution tương ứng.

## 1. Hai phương pháp khác nhau ở nguồn cấu hình

| Tiêu chí | Operator và `DatadogAgent` | Helm chart Agent |
| --- | --- | --- |
| Cấu hình chính của Agent | Custom resource `DatadogAgent` | Values của Helm release |
| Thành phần quản lý | Controller reconcile trạng thái mong muốn | Helm render/apply resource khi install/upgrade theo cách triển khai |
| Nơi xem kết quả ban đầu | Custom resource status, Operator logs và workloads | Helm status, resources cùng workload status |
| Cách thay đổi lâu dài | Sửa resource khai báo do nhóm quản lý | Sửa values/chart version trong nguồn quản lý |
| Điều dễ nhầm | Cài Operator chưa đồng nghĩa Agent đã được khai báo | Helm release thành công chưa đồng nghĩa dữ liệu đã tới backend |

Datadog hiện khuyến nghị Operator cho triển khai mới; Helm vẫn là phương án được hỗ trợ. Operator reconcile cấu hình liên tục, còn Helm quản lý objects dựa trên chart và values. [Tài liệu Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/).

Helm cũng có thể được dùng để cài chính Operator. Vì vậy, “có Helm release” không đủ để kết luận Agent đang được Helm quản lý trực tiếp hay được Operator quản lý qua custom resource. Phải xác định release đó cài chart nào và workloads có owner nào.

Một số phiên bản chart Agent có thể kèm Operator hoặc đường migration. Đọc chart đã pin và kiểm tra manifest render; không suy rằng chart hiện tại giống một bài hướng dẫn từ trước. Lab bên dưới giữ chủ sở hữu cấu hình rõ ràng ở từng nhánh.

## 2. Hiểu các thành phần được triển khai

```mermaid
flowchart TD
    C[Cấu hình khai báo: DatadogAgent hoặc Helm values] --> W[Workloads và RBAC trong Kubernetes]
    W --> N[Node Agent trên node đủ điều kiện]
    W --> D[Cluster Agent]
    N --> K[Kubelet, runtime, host và container data]
    D --> A[Kubernetes API và metadata cấp cluster]
    N --> S[Datadog site]
    D --> S
```

Node Agent thường được triển khai bằng DaemonSet để thu dữ liệu cục bộ của node/container. Cluster Agent xử lý dữ liệu và metadata cấp cluster, đồng thời hỗ trợ làm giảm việc mỗi Node Agent trực tiếp truy vấn API server. [Tài liệu Cluster Agent](https://docs.datadoghq.com/containers/cluster_agent/).

Các thành phần không thay thế nhau:

- Có Operator pod không chứng minh Node Agents đã được tạo.
- Có một Node Agent không chứng minh mọi node cần theo dõi được phủ.
- Có Node Agent CPU metrics không chứng minh Kubernetes state metrics đầy đủ.
- Có Cluster Agent không có nghĩa mọi ứng dụng đã được instrument APM.

DaemonSet chạy trên tập node phù hợp với cấu hình scheduling; số desired không tự bằng mọi node trong cluster. Node selector, taints/tolerations, OS và điều kiện khác ảnh hưởng tập đó. [Tài liệu Kubernetes DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/).

Trong lab, định nghĩa trước tập node Linux cần thu. Điều này giúp phát hiện một DaemonSet nhìn có vẻ khỏe nhưng chỉ được lên lịch trên một phần cluster ngoài ý định.

## 3. Preflight: đúng context, quyền và hiện trạng

Các lệnh shell trong bài dùng Bash. Kiểm tra trước:

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
helm version
helm list -A
```

Đọc kết quả để xác nhận đang ở cluster lab dự định. Tìm các triển khai Datadog hiện có và chủ sở hữu trước khi thêm một bộ mới. Không gỡ/sửa Agent của nhóm khác để tạo chỗ cho ví dụ.

Các điểm cần biết:

| Phạm vi | Điều cần xác định |
| --- | --- |
| Kubernetes version/distribution | Có được hỗ trợ bởi Agent, Cluster Agent, chart và Operator đã chọn? |
| Nodes | Linux/Windows, node pool, taints và nhóm cần phủ |
| Quyền triển khai | Namespace, workloads, RBAC và CRDs khi dùng Operator |
| Admission policies | HostPath, security context và các quyền được tính năng yêu cầu |
| Mạng | Registry image, Kubernetes API, kubelet và Datadog egress |
| Hiện trạng | Agent/Operator/Helm release đã có và người quản lý |

Bảng tương thích cùng hướng dẫn theo distribution nằm trong tài liệu cài đặt Datadog. Không dùng một số Kubernetes tối thiểu trong ví dụ cũ làm bảo đảm mọi tính năng của phiên bản mới đều hoạt động. [Tài liệu cài Agent trên Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

Nếu môi trường không cho host access theo mẫu thông thường, chọn cấu hình được hỗ trợ thay vì bỏ admission policy hoặc thêm quyền rộng để làm pod chuyển sang Running.

## 4. Chọn namespace, identity và credentials

Lab dùng namespace `datadog`, cluster name `lab-observability` và site ví dụ `datadoghq.com`. Thay site bằng site thật của tổ chức trước khi triển khai.

Cluster name phải ổn định và phân biệt được các cluster trong cùng hệ thống quan sát. Không dùng cùng tên `kubernetes` cho nhiều cluster độc lập rồi kỳ vọng mọi query sẽ phân tách đúng.

Kiểm tra namespace:

```bash
kubectl get namespace datadog
```

Nếu chưa có và được dùng cho lab này, tạo namespace:

```bash
kubectl create namespace datadog
```

Chuẩn bị API key bằng cơ chế secret của môi trường. Với lab có một file local được bảo vệ chứa đúng raw API key, không có ký tự xuống dòng ngoài ý định:

```bash
kubectl -n datadog create secret generic datadog-secret \
  --from-file=api-key=./datadog-api-key.txt
```

Tệp ví dụ phải được tạo bằng editor/cơ chế cấp secret phù hợp, giữ ngoài Git và không đưa vào output chia sẻ. Lệnh trên dành cho Secret chưa tồn tại; nếu đã có, xác định chủ sở hữu và quy trình cập nhật thay vì xóa rồi tạo lại tùy tiện.

Kubernetes Secret là object có phạm vi namespace và cần được bảo vệ bằng quyền truy cập/cấu hình cluster. Base64 của trường `data` không phải mã hóa bí mật. [Tài liệu Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Thu metrics cơ sở cần API key; một số tính năng như external metrics/autoscaling có thể cần application key và quyền riêng. Không đưa thêm app key vào lab chỉ vì thấy nó trong ví dụ nâng cao.

## 5. Chọn và pin chart version

Thêm repository chính thức và cập nhật index:

```bash
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm search repo datadog/datadog-operator --versions
helm search repo datadog/datadog --versions
```

Chọn version sau khi đối chiếu compatibility và môi trường. Chart version, Operator version và Agent image version là các khái niệm khác nhau; số của chúng không phải luôn trùng nhau.

Các lệnh tiếp theo dùng biến Bash chứa chart version đã chọn:

```text
DATADOG_OPERATOR_CHART_VERSION: version chart Operator cho nhánh A
DATADOG_AGENT_CHART_VERSION: version chart Agent cho nhánh B
```

Gán biến tương ứng trong shell trước khi dùng. Ví dụ lệnh có `${VAR:?thông báo}` sẽ dừng khi bạn chưa đặt version, thay vì vô tình chọn bản mới nhất.

Đọc values của đúng chart đã chọn:

```bash
helm show values datadog/datadog-operator \
  --version "${DATADOG_OPERATOR_CHART_VERSION:?Chon version chart Operator}"
```

Hoặc ở nhánh Helm Agent:

```bash
helm show values datadog/datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}"
```

Chỉ tạo file overrides với các giá trị cần thay. Không sao chép toàn bộ defaults thành file tự quản lý rồi quên chúng khi nâng cấp. Kiểm tra tính năng mới, deprecated fields và defaults theo version, nhất là khi một chart có thể cài thêm controller hoặc webhook.

## 6. Nhánh A: cài Datadog Operator

Cài chart Operator vào namespace lab:

```bash
helm upgrade --install datadog-operator datadog/datadog-operator \
  --namespace datadog \
  --version "${DATADOG_OPERATOR_CHART_VERSION:?Chon version chart Operator}" \
  --wait --timeout 5m
```

Nếu cần cấu hình Operator khác defaults, lưu chúng trong một file values riêng và truyền qua `-f`. Tên release `datadog-operator` ở đây là tên quản lý trong lab, không phải tên bắt buộc của mọi triển khai.

Kiểm tra:

```bash
helm -n datadog status datadog-operator
kubectl -n datadog get deployment,pod
kubectl get crd datadogagents.datadoghq.com
kubectl wait --for=condition=Established \
  crd/datadogagents.datadoghq.com --timeout=120s
```

Cần nhìn thấy controller hoạt động và API `DatadogAgent` đã có. Cài Operator chỉ tạo cơ chế quản lý; bước tiếp theo mới khai báo deployment Agent mong muốn. [Hướng dẫn Getting Started with Datadog Operator](https://docs.datadoghq.com/getting_started/containers/datadog_operator/).

Nếu CRD chưa có, không sửa `apiVersion` ngẫu nhiên cho tới khi `kubectl apply` hết lỗi. Kiểm tra chart version, quyền cài CRD và resource do chart thực sự tạo.

Trong một cluster đã có Operator, không cài thêm controller có phạm vi reconcile trùng chỉ để dùng tên release của bài. Trước tiên xem cấu hình watch namespace cùng chủ sở hữu các custom resources.

## 7. Nhánh A: khai báo `DatadogAgent`

Tạo `datadog-agent.yaml`:

```yaml
apiVersion: datadoghq.com/v2alpha1
kind: DatadogAgent
metadata:
  name: datadog
  namespace: datadog
spec:
  global:
    clusterName: lab-observability
    site: datadoghq.com
    tags:
      - env:lab
      - team:platform
    credentials:
      apiSecret:
        secretName: datadog-secret
        keyName: api-key
  features:
    kubeStateMetricsCore:
      enabled: true
    logCollection:
      enabled: false
    apm:
      enabled: false
    admissionController:
      enabled: false
```

Mẫu tập trung vào dữ liệu hạ tầng/state. Nó chủ động chưa bật logs, APM hoặc admission-based instrumentation để một lần thực hành có phạm vi dễ xác minh. Những feature khác còn phụ thuộc defaults của Operator/version đã chọn; đọc resource đã reconcile và workloads thực tế.

Các fields của CRD phải khớp schema do Operator đang chạy cung cấp. Tham khảo spec của phiên bản tương ứng, không mặc định tài liệu nhánh `main` luôn đúng cho một bản cũ đã pin. [Tham chiếu cấu hình DatadogAgent v2alpha1](https://github.com/DataDog/datadog-operator/blob/main/docs/configuration.v2alpha1.md).

Kiểm tra với API server rồi áp dụng:

```bash
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
kubectl -n datadog get datadogagent datadog
kubectl -n datadog describe datadogagent datadog
```

Dry-run thành công kiểm tra một phần schema/admission tại thời điểm đó; nó không chứng minh controller đã tạo đủ workloads hoặc telemetry đã được nhận.

Khi Operator reconcile, đọc status/conditions và các resources được tạo. Nếu schema không có một field, giải quyết sự không khớp version/schema trước, thay vì tiếp tục với giả định field vẫn có hiệu lực.

## 8. Nhánh B: cấu hình chart Agent bằng Helm values

Nếu chọn nhánh Helm, không áp thêm `DatadogAgent` ở nhánh A để tạo cùng bộ Agents. Dùng `datadog-values.yaml` cho release Agent:

```yaml
datadog:
  apiKeyExistingSecret: datadog-secret
  clusterName: lab-observability
  site: datadoghq.com
  tags:
    - env:lab
    - team:platform
  kubeStateMetricsCore:
    enabled: true
  logs:
    enabled: false
    containerCollectAll: false
  apm:
    portEnabled: false
    socketEnabled: false
    instrumentation:
      enabled: false
  operator:
    enabled: false

clusterAgent:
  enabled: true
  admissionController:
    enabled: false
```

`apiKeyExistingSecret` tham chiếu Secret trong namespace triển khai, với key `api-key`. Cluster name, site và tags cần tương ứng mục tiêu của bạn.

Trong các chart có `datadog.operator.enabled`, mẫu tắt dependency này để lab minh họa quyền quản lý Agent trực tiếp bằng Helm. Kiểm tra field và defaults của chart đã chọn; chart có thể thay đổi theo phiên bản. Các giá trị KSM Core/APM/logs cũng phải được kiểm tra trong schema/values đúng version. [Values chính thức của chart Datadog](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Không hiểu các trường Helm values như fields của `DatadogAgent`: `datadog.logs.enabled` và `spec.features.logCollection.enabled` thuộc hai schema khác nhau. Chúng có mục tiêu tương tự nhưng không thể sao chép nguyên vị trí giữa hai file.

Một unknown values key có thể bị bỏ qua nếu chart không dùng nó; việc Helm nhận file YAML không đủ chứng minh một toggle đã có hiệu lực. Kiểm tra manifest render và cấu hình runtime.

## 9. Nhánh B: render và triển khai release

Render trước để đọc các workloads dự định tạo:

```bash
helm template datadog-agent datadog/datadog \
  --namespace datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}" \
  -f datadog-values.yaml
```

Vì mẫu tham chiếu existing Secret, không cần nhúng raw API key trong values. Vẫn kiểm soát output render, vì cấu hình khác có thể chứa thông tin nội bộ hoặc secret khi bạn mở rộng ví dụ.

Kiểm tra các điểm:

```text
Namespace và tên resources
DaemonSet cho Node Agents
Deployment/Service của Cluster Agent
Secret reference đúng tên/key
ServiceAccounts và RBAC
Host mounts, scheduling và tài nguyên
Webhook/controller có được tạo như mục tiêu không
Các features đã bật hoặc chủ động tắt
```

Triển khai:

```bash
helm upgrade --install datadog-agent datadog/datadog \
  --namespace datadog \
  --version "${DATADOG_AGENT_CHART_VERSION:?Chon version chart Agent}" \
  -f datadog-values.yaml \
  --wait --timeout 5m
```

Sau đó:

```bash
helm -n datadog status datadog-agent
kubectl -n datadog get daemonset,deployment,pod -o wide
```

`--wait` và timeout giúp theo dõi một số điều kiện triển khai Kubernetes; không kiểm tra API key đã được Datadog chấp nhận hay mọi metric mong muốn đã xuất hiện. Hành vi flags phải khớp Helm version của môi trường. [Tham chiếu Helm upgrade](https://helm.sh/docs/helm/helm_upgrade/).

Giữ tên release, namespace và file values trong bản ghi triển khai. Các lệnh upgrade/uninstall sau này phải nhắm đúng release, không chỉ một namespace có nhiều công cụ.

## 10. Kiểm tra workloads và độ phủ node

Cả hai nhánh đều cần kiểm tra kết quả chung:

```bash
kubectl get nodes
kubectl -n datadog get daemonset
kubectl -n datadog get deployment
kubectl -n datadog get pods -o wide
kubectl -n datadog get events --sort-by=.metadata.creationTimestamp
```

Đối chiếu:

| Điều cần xác minh | Cách suy luận |
| --- | --- |
| DaemonSet desired | Tập node Kubernetes cho rằng cần Agent theo cấu hình scheduling |
| Ready/available | Những pod đã đáp ứng điều kiện sẵn sàng |
| Node trong pod list | Agent thực sự nằm trên node nào |
| Node kỳ vọng chưa được phủ | Xem selectors, OS, taints, tolerations và chính sách |
| Cluster Agent replicas | Có đủ pod sẵn sàng theo cấu hình mong muốn |
| Restarts | Có crash/OOM hoặc lỗi startup đang lặp lại không |

Ví dụ lab có ba worker Linux nhưng DaemonSet desired là hai. Không kết luận cài thành công chỉ vì Ready cũng bằng hai. Cần giải thích node thứ ba có chủ động loại trừ hay bị thiếu vì selector/taint ngoài ý định.

Ngược lại, số Agent pod không nhất thiết bằng số worker cộng một trong mọi cluster. Control-plane nodes, virtual nodes, node groups và cấu hình lựa chọn thay đổi tập đủ điều kiện.

Nếu pod Pending, đọc Events và scheduling constraints trước. Nếu CrashLoopBackOff, đọc logs container lỗi. Nếu ImagePullBackOff, kiểm tra registry/reference/egress. Không sửa mọi nhóm lỗi bằng cách tăng quyền cluster-admin cho Agent.

## 11. Kiểm tra bên trong Node Agent và Cluster Agent

Chọn đúng tên pod từ output thực tế, rồi thay các placeholder trong lệnh:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
kubectl -n datadog exec <CLUSTER_AGENT_POD> -- datadog-cluster-agent status
```

Nếu pod có nhiều container hoặc container names khác, chọn container phù hợp được khai báo trong pod spec. Đừng chạy `agent status` trong Operator container rồi kết luận binary thiếu là lỗi Node Agent.

Node Agent cần được kiểm tra về:

```text
Hostname/node identity
Kubelet/runtime access
Check hệ thống/container mong đợi
Kết nối tới Cluster Agent nếu được dùng
Submission/forwarding và lỗi liên quan
Các chức năng thực sự được bật
```

Cluster Agent cần được kiểm tra về API access, metadata/cluster checks liên quan và các lỗi quyền hoặc kết nối. Status có dữ liệu không đồng nghĩa mọi tính năng nâng cao đã được bật.

Lấy logs ở đúng nơi:

```bash
kubectl -n datadog logs <NODE_AGENT_POD> -c agent --tail=100
kubectl -n datadog logs <CLUSTER_AGENT_POD> --tail=100
```

Với nhánh Operator, khi resources không được tạo hoặc không theo desired state, xem thêm Operator pod logs và `DatadogAgent` status. Với nhánh Helm, đối chiếu values/render với resource live. Hai cách đi này giúp tìm đúng lớp quản lý đang có lỗi.

Không chia sẻ nguyên env hoặc Secret để chẩn đoán. Ghi version, symptom, timestamp, lỗi liên quan đã được loại bí mật.

## 12. Xác minh dữ liệu ở Datadog

Mở đúng organization/site, tìm cluster theo cluster name đã khai báo. Xem dữ liệu có timestamp sau lần triển khai, không dùng historical data của một lần thử cũ làm bằng chứng.

Một chuỗi kiểm tra phù hợp:

1. Có host/node identity đúng và các metric hệ thống mới.
2. Có container/pod data trong scope cluster lab.
3. Có metadata namespace/workload tương ứng.
4. Có state metrics của workload hoặc node theo các collectors đã cấu hình.
5. Tags environment/team và cluster giúp phân biệt dữ liệu đúng.

Tên metric và tags phụ thuộc nguồn cùng phiên bản; chọn từ Metrics Explorer/Catalog thực tế thay vì tự đoán. Một query quan sát CPU user minh họa:

```text
avg:system.cpu.user{env:lab} by {host}
```

Bổ sung cluster scope bằng tag thực sự có trong dữ liệu nếu môi trường có nhiều cluster lab. `env:lab` một mình chưa đủ phân biệt mọi cluster.

Kubernetes state metrics và runtime usage metrics trả lời hai câu hỏi khác nhau. Có CPU/memory usage không chứng minh số desired/available replicas hoặc pod readiness đã được thu đúng. Hãy chọn ít nhất một state signal của workload biết trước để đối chiếu với Kubernetes.

Đối với logs/APM, mẫu cơ sở đang chưa triển khai mục tiêu đó. Đừng tìm logs rồi gọi cài đặt metrics thất bại, cũng đừng ghi “đã quan sát toàn ứng dụng” khi mới kiểm tra CPU/node data.

## 13. RBAC, kubelet và network cần được chẩn đoán riêng

Ba luồng quyền/kết nối dễ bị gộp nhầm:

| Luồng | Vấn đề thường gặp |
| --- | --- |
| Operator/Helm → Kubernetes API | Không đủ quyền tạo CRD, RBAC, workloads hoặc bị admission chặn |
| Agent/Cluster Agent → nguồn dữ liệu cluster | Không đọc được kubelet/API/runtime theo cấu hình |
| Agent/Cluster Agent → Datadog | Sai site/key, DNS, proxy, TLS hoặc outbound bị chặn |

Một Kubernetes Secret được mount thành công không chứng minh key đúng với organization. Một pod gọi được API server không chứng minh kubelet endpoint cũng truy cập được.

Nếu log báo `Forbidden`, xác định component, service account, resource và verb đang bị từ chối. So với RBAC được chart/Operator tạo và tính năng cần dùng. Không cấp một quyền rộng tùy ý rồi dừng chẩn đoán khi warning biến mất.

Nếu kubelet TLS lỗi, đối chiếu địa chỉ node, certificate và trust configuration theo distribution. Không lấy việc bỏ TLS verification làm cấu hình mặc định để đạt trạng thái xanh.

Nếu submission lỗi, kiểm tra site/key và đường mạng của pod/node tương ứng. Proxy cho image pull của container runtime không tự tương đương proxy của Agent khi gửi telemetry.

Các policy có thể tác động khác nhau lên Node Agent, Cluster Agent, Operator và webhooks. Giữ thông tin component trong ghi nhận thay vì chỉ ghi “Datadog không kết nối”.

## 14. Bật logs và APM sau khi có baseline

Sau khi hạ tầng/state đã được xác minh, mở rộng từng tính năng có mục tiêu cụ thể:

| Tính năng | Các phần cần thêm |
| --- | --- |
| Container logs | Bật Logs Agent, chọn workload/source, mounts và xử lý log phù hợp |
| APM | Receiver/transport, instrumentation ứng dụng và service tags |
| Admission instrumentation | Webhook, phạm vi namespace/workload và hỗ trợ SDK/runtime |
| Integration ứng dụng | Template/annotation, endpoint và credential |
| External metrics/HPA | Cluster Agent metrics provider, app key/quyền và HPA config |

Không bật tất cả toggles chỉ để tạo nhiều dữ liệu hơn trong lab đầu. Một thay đổi tốt có workload thử, tín hiệu mong đợi, tiêu chí nhận dữ liệu và cách quay lại.

Ví dụ bật logs cho một namespace thử, phát marker biết trước và xác minh service/source cùng thời gian. Với APM, tạo một request thử và tìm trace đúng service/version; nhìn thấy receiver port không đủ chứng minh request đã được instrument.

Ở nhánh Operator, sửa `spec.features` hoặc cấu hình đúng trường trong custom resource. Ở nhánh Helm, sửa values tương ứng. Giữ thay đổi trong nguồn quản lý; không vá trực tiếp DaemonSet được controller sinh rồi kỳ vọng nó tồn tại qua lần reconcile/upgrade.

Tag `env`, `service`, `version` của ứng dụng cũng cần được cấu hình theo cách truyền telemetry thực tế. Một global host tag không tự phân biệt mọi service chạy trong cluster.

## 15. Nâng cấp phải quản lý nhiều phiên bản

Ghi ít nhất:

```text
Kubernetes/distribution version
Helm CLI version
Chart version
Operator image version nếu có
DatadogAgent API/schema version nếu có
Node Agent image version
Cluster Agent image version
Nguồn cấu hình và revision đang áp dụng
```

Với Operator, nâng chart/controller, CRDs và Agent deployment là các phần cần hiểu riêng. Không mặc định nâng Operator sẽ đổi mọi Agent image theo đúng phiên bản bạn muốn, hoặc rollback controller sẽ tự rollback custom resource/schema.

Với Helm Agent, pin chart và xem defaults/image changes trước khi upgrade. `--reuse-values` có thể giữ cấu hình cũ khác ý định khi defaults thay đổi; dùng một bộ values được quản lý rõ và đọc kết quả render.

CRDs có lifecycle đặc thù. Helm có quy tắc riêng cho CRDs trong chart; chart Datadog cụ thể có thể dùng cơ chế quản lý bổ sung. Theo quy trình nâng cấp của đúng chart/Operator version, thay vì giả định mọi CRD tự được cập nhật và rollback như Deployment. [Tài liệu Helm về CRDs trong charts](https://helm.sh/docs/topics/charts/#custom-resource-definitions-crds).

Sau upgrade, kiểm tra lại coverage node, hostname, một host metric, một state signal và những chức năng đã bật. “Helm revision tăng” hay “Operator pod đã rollout” chưa thay thế việc xác minh dữ liệu.

Nếu có GitOps, thay đổi revision trong nguồn khai báo và quan sát controller/GitOps sync. Một lệnh thủ công ngoài luồng có thể bị hệ thống quản lý hoàn tác.

## 16. Bảng chẩn đoán theo giai đoạn

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| `no matches for kind DatadogAgent` | CRD, API version và context cluster |
| Operator Running nhưng chưa có Agents | Có custom resource chưa, watch scope, status và quyền reconcile |
| Secret not found hoặc key thiếu | Namespace, secret name và key `api-key` |
| Helm báo ownership conflict | Resource đã có, release/Operator sở hữu nào |
| Unknown field trong custom resource | Schema CRD không khớp manifest/version |
| Values được nhận nhưng toggle không hiệu lực | Đường key đúng version và manifest render |
| Agent Pending | Taints/tolerations, selectors, resources và admission |
| ImagePullBackOff | Image/reference/registry/egress và pull credentials |
| Agent Running nhưng state metrics thiếu | Cluster Agent, KSM Core, API/RBAC và collectors |
| Metrics có nhưng không có logs | Feature/source collection chưa bật hoặc chưa cấu hình |
| Dữ liệu đi sang host/cluster khác | Cluster name, hostname/resource identity và tags |
| Rollout tạo hai bộ Agent | Hai nguồn quản lý, migration hoặc release scope bị chồng |
| Xóa pod rồi nó xuất hiện lại | Workload controller còn quản lý desired state |

Đi theo chuỗi: nguồn cấu hình → resource được tạo → scheduling/readiness → Agent/check → submission → backend query. Không sửa query dashboard để che lỗi Agent chưa có quyền đọc nguồn.

Khi cần nhờ hỗ trợ, cung cấp method, versions, namespace/release/resource, thời gian lỗi cùng output liên quan đã loại secret. Điều đó hữu ích hơn một ảnh chỉ có số pod Running.

## 17. Dọn lab đúng theo chủ sở hữu

Nếu dùng Operator, xóa đúng `DatadogAgent` lab trước khi gỡ controller quản lý nó:

```bash
kubectl -n datadog delete datadogagent datadog
```

Quan sát quá trình dọn resources/finalization. Nếu resource bị kẹt, kiểm tra Operator, events và dependency; không tự xóa finalizer để che một quá trình cleanup chưa hoàn tất.

Chỉ khi Operator release là của lab này và không quản lý resource nào khác, gỡ:

```bash
helm -n datadog uninstall datadog-operator
```

Nếu dùng Helm Agent release riêng của lab:

```bash
helm -n datadog uninstall datadog-agent
```

Secret được tạo ngoài Helm hoặc CRDs có thể có lifecycle khác. Xác minh ownership và người dùng còn lại trước khi dọn. Không xóa toàn namespace hoặc tất cả Datadog CRDs để làm sạch một bài thử: namespace có thể chứa công cụ khác, CRDs có phạm vi cluster và custom resources có thể còn được dùng.

Dừng bộ thu sẽ làm dữ liệu mới từ bộ đó ngừng đến; lịch sử hoặc dữ liệu cloud integration có thể vẫn tồn tại. Đừng gọi uninstall thất bại chỉ vì còn nhìn thấy historical host/metric trong Datadog.

## 18. Bài thực hành và tiêu chí hoàn thành

Chọn một nhánh rồi ghi lại:

| Bằng chứng | Điều cần chứng minh |
| --- | --- |
| Context/namespace | Đúng cluster lab và phạm vi triển khai |
| Chart/image versions | Có thể giải thích cấu hình đã chạy |
| Source config | `DatadogAgent` hoặc Helm values là nguồn quản lý rõ |
| Secret reference | Đúng namespace/name/key, không lộ raw credential |
| Workloads | Node Agents và Cluster Agent đáp ứng thiết kế |
| Node coverage | Mọi node cần phủ được đối chiếu, ngoại lệ có lý do |
| Runtime status | Check/kết nối cần thiết hoạt động |
| Datadog data | Có host metric và state signal mới, đúng cluster |
| Feature scope | Biết logs/APM hoặc chức năng nào chưa được cấu hình |
| Lifecycle | Biết nâng cấp/đổi config/dọn lab theo đúng chủ sở hữu |

Một bài thử hoàn chỉnh không cần bật toàn bộ sản phẩm. Bạn cần triển khai được một bộ thu có nguồn quản lý rõ, chứng minh dữ liệu mới từ cluster lab và giải thích vì sao một node không được phủ nếu có.

Cuối cùng, so sánh hai phương pháp bằng câu hỏi vận hành: cấu hình mong muốn nằm ở đâu, ai reconcile nó, xem lỗi ở đâu và thay đổi/rollback phần nào. Trả lời được các câu hỏi đó giúp bạn chọn cách cài phù hợp và tiếp tục quản lý Datadog sau lần triển khai đầu tiên.