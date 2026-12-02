# Lựa chọn cách ly bằng namespace, nhóm node hoặc cụm riêng

## 1. Bài toán: nhiều nhóm dùng Kubernetes, nên tách ở đâu?

Một nền tảng Kubernetes đang chạy ba nhóm workload:

- **Đội website nội bộ** cần môi trường dev/test tiết kiệm, rủi ro thấp và thường xuyên tạo Deployment, Job, Service.
- **Dịch vụ thanh toán** có yêu cầu ổn định cao, tránh cạnh tranh CPU/memory và cần kiểm soát ai được triển khai vào tài nguyên chạy ứng dụng.
- **Khách hàng bên ngoài hoặc workload được quản lý độc lập** có yêu cầu kiểm toán, biên giới dữ liệu, độc lập thay đổi và giảm ảnh hưởng khi một tenant bị xâm nhập.

Nếu dùng **một namespace cho tất cả**, quyền truy cập, quota và network policies sẽ khó quản lý. Nếu dùng **một node pool riêng cho từng tenant**, chi phí tăng nhưng tenant vẫn chia sẻ API server, CRDs, admission webhooks và một số thành phần cấp cluster. Nếu dùng **một cluster riêng cho mỗi workload**, vận hành phức tạp và có nguy cơ tài nguyên nhàn rỗi.

Câu hỏi đúng không phải “namespace hay cluster tốt hơn?” mà là:

> **Cần cách ly khỏi loại rủi ro nào, giữa những chủ thể nào, với mức ảnh hưởng chấp nhận được và ngân sách vận hành ra sao?**

Bài thuộc chương **Cách ly và hạn mức** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối Pod, Deployment, Service, networking, storage, scheduler, RBAC, autoscaling và vận hành an toàn theo cơ chế desired state.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **logical isolation** bằng namespace, **compute placement isolation** bằng node pool và **control-plane isolation** bằng cluster riêng.
2. Nhận diện lớp nào thực sự giới hạn **RBAC, mạng, CPU/memory, dữ liệu, kernel, API server và blast radius**.
3. Giải thích vì sao namespace **không phải một security boundary tuyệt đối** và node pool **không tự chứng minh hard multi-tenancy**.
4. Thiết kế bộ chính sách namespace gồm RoleBinding, ServiceAccount, ResourceQuota, LimitRange, Pod Security Admission và NetworkPolicy khi phù hợp.
5. Dùng `nodeSelector`/`nodeAffinity` kết hợp taints và tolerations để mô tả placement lên node pool chuyên biệt.
6. Phân biệt **toleration** với **đảm bảo được schedule**; phân biệt nhãn node với một ranh giới tin cậy được kiểm soát.
7. Xác định khi nào cần cluster riêng cho compliance, tenant không tin cậy, control-plane ownership hoặc khống chế blast radius.
8. Ước lượng trade-off chi phí, nâng cấp, quota cloud, observability, incident response và tính sẵn sàng.
9. Thực hành khảo sát hiện trạng chỉ đọc và tạo namespace lab với ResourceQuota/LimitRange, có kiểm thử admission an toàn.
10. Lập hồ sơ ra quyết định, kế hoạch triển khai từng bước và runbook khi workload bị Pending/Forbidden/QuotaExceeded.

> **An toàn:** Chỉ làm lab trên cluster dev/lab được phê duyệt; không thay labels/taints của node thật, không tạo/xóa node pool hoặc cluster cloud, không sửa ClusterRoleBindings hay admission policies cấp cluster. Các manifest node affinity là **mẫu phân tích hoặc server dry-run**, không áp lên production. Namespace lab chỉ được xóa sau khi xác minh ownership và không có tài nguyên người khác.

## 2. Định nghĩa “cách ly” trước khi chọn công cụ

### 2.1. Có nhiều lớp cách ly, không chỉ một nút bật/tắt

| Khía cạnh | Câu hỏi cần trả lời |
| --- | --- |
| **Danh tính và quyền API** | Tenant A có thể `get/list/update` resource của B không? Có thể tạo Pod dùng ServiceAccount mạnh không? |
| **Mạng** | Pod của A có thể mở kết nối tới B, DNS, database, metadata service hay API server không? |
| **Năng lực tính toán** | A có thể chiếm CPU/memory của B, làm B `Pending` hoặc gây `DiskPressure` không? |
| **Kernel và node** | Pod của A và B có chạy chung Linux kernel, kubelet, runtime, device hay filesystem không? |
| **Lưu trữ và dữ liệu** | PVC, Secret, key, snapshot, bucket, backup có cùng quyền cloud IAM không? |
| **Control plane** | A có thể ảnh hưởng API server, CRD, admission webhook, scheduler, etcd hoặc upgrade của B không? |
| **Vận hành và sự cố** | Nâng cấp, lỗi CNI/CSI, autoscaler, sai cấu hình cluster ảnh hưởng bao nhiêu tenant? |
| **Địa lý và tuân thủ** | Dữ liệu/keys/logs có đúng vùng, pháp lý, hệ quản trị và quy trình audit không? |
| **Chi phí** | Ai chi trả node, phí control plane, monitoring, networking, capacity dự phòng? |

Một namespace có thể tách **tên đối tượng** và phần lớn RBAC namespaced, nhưng không tạo kernel riêng. Một node pool tách nơi Pod chạy, nhưng vẫn thường nằm trong **cùng cluster, cùng API server và policy nền tảng**. Một cluster riêng tăng mức phân tách control plane, nhưng không tự tách cloud account, VPC, IAM, registry hay hệ giám sát.

### 2.2. Ba cấp lựa chọn

```mermaid
flowchart TB
    ORG["Một tổ chức / nhiều workload"] --> A["Lựa chọn A: Namespace khác nhau"]
    ORG --> B["Lựa chọn B: Namespace + Node pool chuyên biệt"]
    ORG --> C["Lựa chọn C: Cluster riêng"]
    A --> A1["Chung cluster, scheduler, nodes, control plane"]
    B --> B1["Chung control plane; ưu tiên phân tách nodes"]
    C --> C1["Tách Kubernetes control plane và node fleets"]
    A1 --> POLICY["RBAC + Quota + PSA + NetworkPolicy"]
    B1 --> POOL["Taints/tolerations + affinity + policy + capacity"]
    C1 --> CLOUD["Tách IAM, mạng, key, dữ liệu và governance nếu cần"]
```

Đây là một **phổ lựa chọn**, không phải ba mô hình loại trừ hoàn toàn. Mô hình node pool chuyên biệt **vẫn nên dùng namespace**, và cluster riêng vẫn cần namespaces, RBAC, quotas, admission, network policies để vận hành bên trong cluster đó.

### 2.3. Soft multi-tenancy và hard multi-tenancy

- **Soft multi-tenancy**: nhiều đội thuộc một tổ chức hoặc mức tin cậy tương đương, có chính sách và quy trình dùng chung. Namespace + quotas + RBAC thường là điểm bắt đầu hợp lý.
- **Hard multi-tenancy**: các tenant có thể không tin cậy lẫn nhau hoặc yêu cầu security/compliance độc lập. Namespace và node pool thuần túy **thường không đủ** nếu threat model có kẻ tấn công chiếm container, tác động shared kernel/control plane hoặc quản trị viên của tenant khác.
- **Node isolation bổ sung**: dedicated nodes giúp giảm đồng cư trú workload và phần nào giảm rủi ro/ảnh hưởng ở node, nhưng không tách API cluster.
- **Cluster isolation bổ sung**: giảm chia sẻ control plane và node; vẫn cần kiểm tra hệ thống cloud/IAM/network/KMS/observability nằm ngoài cluster.

Đừng gọi một namespace hoặc một node pool là “cách ly tuyệt đối”. Phải mô tả **loại tài nguyên và tác nhân bị cách ly**.

## 3. Namespace: ranh giới tổ chức và API object

### 3.1. Namespace làm tốt điều gì?

Một namespace chứa nhiều resource có phạm vi namespaced như:

- `Pod`, `Deployment`, `StatefulSet`, `DaemonSet`, `Job`, `CronJob`.
- `Service`, `Ingress`, `NetworkPolicy`.
- `ServiceAccount`, `Role`, `RoleBinding`.
- `Secret`, `ConfigMap`, `PersistentVolumeClaim`.
- `HorizontalPodAutoscaler`, `ResourceQuota`, `LimitRange`.

Bạn có thể tạo namespaces `dev-team-a` và `dev-team-b`, sau đó dùng RoleBindings để cho từng nhóm quyền trên resource **trong namespace được quản lý**. Tên ConfigMap `app-config` có thể tồn tại ở cả hai namespace mà không trùng resource identity.

Ví dụ đọc hiện trạng:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespaces --show-labels
kubectl --context=kind-lab-k8s -n dev-team-a get deployments,pods,services
kubectl --context=kind-lab-k8s -n dev-team-b get deployments,pods,services
```

`kind-lab-k8s` là context ví dụ, không mặc định tồn tại trên máy người học. Luôn xác minh context thật và quyền trước khi chạy.

### 3.2. Namespace **không** tách mọi thứ

Resource **cluster-scoped** như `Node`, `Namespace`, `PersistentVolume`, `StorageClass`, `ClusterRole`, `ClusterRoleBinding`, `CustomResourceDefinition` và `APIService` không thuộc namespace của ứng dụng.

Nhiều namespaces trong một cluster thường chia sẻ:

- API server/control plane và API availability.
- Các node nếu scheduler không được cấu hình placement riêng.
- CNI/CSI, kube-proxy hoặc data plane networking theo kiến trúc.
- Admission webhooks và CRDs cấp cluster.
- Node autoscaler, telemetry pipeline và DNS hạ tầng.
- Rủi ro thay đổi cluster-wide, network/kernel/driver nếu được chia sẻ.

**Một namespace không tạo “mini cluster” độc lập.** Một tenant có quyền sửa webhook cấp cluster hoặc một controller chạy cluster-admin vẫn có thể ảnh hưởng nhiều namespaces. Ngược lại, tenant chỉ có quyền namespace không mặc nhiên xem Secrets của namespace khác theo RBAC đúng.

### 3.3. DNS và Service không tự giới hạn ở namespace

Một Service trong namespace khác vẫn có thể được phân giải theo DNS dạng:

```text
api.team-b.svc.cluster.local
```

Tên và namespace giúp **định vị** Service, không phải một cơ chế chặn kết nối. Nếu network path cho phép, Pod team A có thể kết nối đến Service team B, tùy NetworkPolicy/CNI/firewall và bảo vệ ở cấp ứng dụng.

**Không nhầm** RBAC hạn chế `get services` với chặn TCP tới Service ClusterIP. Đọc metadata của Service và gửi lưu lượng tới Service là hai kiểu quyền khác nhau.

### 3.4. Namespace và bảo mật dữ liệu

`Secret` thuộc namespace, nhưng vẫn có rủi ro:

- Role/RoleBinding/ClusterRoleBinding rộng có thể cho phép xem Secret.
- Người có quyền tạo/patch Pod để mount Secret hoặc dùng SA mạnh có thể tạo đường lấy dữ liệu tùy ràng buộc platform.
- External Secrets operator, KMS, cloud IAM và backup có thể vượt scope namespace.
- Logs/metrics/traces tập trung có thể chứa dữ liệu nhiều tenant.

Do đó namespace isolation chỉ là **một lớp**. Cần RBAC ít quyền, ServiceAccount riêng, Pod Security, admission, tách cloud credentials và audit.

## 4. Bảo vệ namespace bằng RBAC và danh tính workload

### 4.1. RoleBinding cho namespace, ClusterRoleBinding có thể rộng toàn cluster

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: reader
    namespace: team-a
roleRef:
  kind: Role
  name: config-reader
  apiGroup: rbac.authorization.k8s.io
```

Mẫu chỉ cấp `get` ConfigMap `team-a/public-settings` cho SA `team-a/reader` nếu resources thật tồn tại. **Không apply mẫu vào namespace người khác**; lab sau dùng manifest riêng.

Một `RoleBinding` có thể trỏ `ClusterRole` dùng chung, nhưng vẫn giới hạn quyền **trên namespaced resources trong namespace của binding**. `ClusterRoleBinding` có thể cấp quyền rộng hơn theo rules của ClusterRole. Hãy review các nhóm `system:serviceaccounts` và `system:authenticated`; binding theo nhóm có thể vô tình ảnh hưởng tenant khác.

### 4.2. Chọn ServiceAccount theo ứng dụng

- Pod không chỉ định `serviceAccountName` thông thường dùng `ServiceAccount/default` của namespace.
- Không cấp quyền ứng dụng rộng cho `default` vì các Pod dùng chung sẽ hưởng quyền.
- Ứng dụng cần Kubernetes API thì dùng SA riêng, Role/RoleBinding đúng verb/resource/name.
- Ứng dụng không gọi API thì cân nhắc `automountServiceAccountToken: false`.
- Không lưu bearer token dài hạn trong image/ConfigMap; dùng projected bound token và client rotation khi cần.

Một tenant có quyền `create pods` nên được kiểm soát khả năng chọn ServiceAccount/volume hoặc truy cập workload đặc quyền. Namespace không tự ngăn mọi cách dùng credentials nếu tenant được quyền tạo workload bất kỳ.

### 4.3. Quyền namespace không suy ra quyền cluster

Ví dụ:

```text
kubectl get pods -n team-a  # LIST pods scope team-a
kubectl get pods -n team-b  # LIST pods scope team-b
kubectl get pods -A         # LIST pods cluster-wide
kubectl get nodes           # LIST nodes cluster-scoped
```

RoleBinding ở `team-a` không tự cho phép các lệnh còn lại. Ngay cả RoleBindings ở hai namespaces cũng không bảo đảm quyền một request `list pods -A`. Tách rõ API scope khi viết role và khi thiết kế monitoring collector.

## 5. ResourceQuota và LimitRange: hạn mức namespace chứ không phải tường ngăn kernel

### 5.1. Quota giải quyết bài toán gì?

`ResourceQuota` là policy **theo namespace**, được admission kiểm tra khi tạo/sửa resource phù hợp. Nó có thể hạn chế:

- Số lượng `pods` hoặc các đối tượng namespaced theo quota keys.
- Tổng `requests.cpu`, `requests.memory`.
- Tổng `limits.cpu`, `limits.memory`.
- Số lượng PVC, storage requests, một số object counts.
- Các scope/scopeSelector theo capabilities Kubernetes và phiên bản.

Ví dụ:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a
spec:
  hard:
    pods: "5"
    requests.cpu: "1"
    requests.memory: "1Gi"
    limits.cpu: "2"
    limits.memory: "2Gi"
    count/configmaps: "10"
```

Quota ở đây **không đặt trước một node riêng cho team A**. Nó giới hạn tổng quyền **xin tài nguyên hoặc số object** được chấp nhận ở namespace team A; scheduler sau đó vẫn phải tìm capacity node thực.

### 5.2. LimitRange bổ sung default/min/max

`LimitRange` có thể yêu cầu hoặc mặc định hóa requests/limits cho từng container, Pod hoặc PVC theo `type`, min/max và các rule được hỗ trợ.

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "50m"
        memory: "64Mi"
      default:
        cpu: "150m"
        memory: "192Mi"
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
```

Ý nghĩa:

- Thiếu requests/limits có thể được LimitRange **điền giá trị mặc định**.
- Request/limit không đạt min/max có thể bị **từ chối ở admission**.
- Quota tổng có thể tiếp tục từ chối Pod dù mỗi container đạt LimitRange.
- Default limits không thay thế sizing theo profiling và SLO.

**Không suy:** “Có LimitRange/ResourceQuota nghĩa CPU/RAM đã được bảo lưu trên một node.” Scheduling và runtime enforcement là giai đoạn khác.

### 5.3. HPA và quota tương tác thế nào?

HPA có thể đề xuất từ 3 lên 12 replicas theo CPU/custom metric. Nếu namespace đã gần `ResourceQuota.hard.pods` hoặc tổng requests quota, ReplicaSet có thể gặp **`FailedCreate` hoặc `exceeded quota`** khi tạo Pod mới.

Tình huống:

```text
HPA desiredReplicas: 12
Deployment desiredReplicas: 12
ResourceQuota hard.pods: 5
Pods thực tế được tạo: tối đa trong quota/điều kiện khác
```

**HPA cập nhật desired state không được quyền vượt quota**. Cần quan sát HPA conditions, Deployment/ReplicaSet Events, Quota used/hard và Pod readiness. Không xử lý bằng cách xóa quota trên production.

### 5.4. Quota không đo mọi mức tiêu thụ

- `requests.cpu` và `limits.cpu` dựa trên khai báo cấu hình; ứng dụng có thể có CPU usage dao động.
- Memory limit có thể dẫn tới OOMKilled nếu process vượt hạn mức thực thi theo runtime.
- Local ephemeral storage, node disk/inodes, network bandwidth và I/O cần cơ chế riêng tùy hạ tầng.
- Namespace quota không hạn chế tất cả loại tài nguyên cluster-scoped (ví dụ Nodes).
- Quota không đảm bảo “fair share” control plane hoặc chống noisy neighbor trong mọi đường I/O/network.

Nên kết hợp quota với capacity planning, node-level requests/limits, QoS, priority/preemption có governance, monitoring và admission.

## 6. NetworkPolicy: cách ly lưu lượng trong cluster khi CNI hỗ trợ

### 6.1. Mặc định Pod không bị NetworkPolicy cô lập tự động

Trong Kubernetes, nếu không có NetworkPolicy chọn Pod ở một hướng nhất định, lưu lượng thường **không bị cô lập bởi NetworkPolicy** theo hướng đó. Nếu có policy chọn Pod, các policy được **cộng gộp allow rules**; muốn kết nối thành công, hướng **egress của nguồn** và **ingress của đích** phải được cho phép nếu chúng được cô lập.

**Điều kiện bắt buộc:** CNI/network plugin phải **thực thi NetworkPolicy**. Chỉ tạo object NetworkPolicy mà CNI không hỗ trợ enforcement sẽ không bảo vệ được lưu lượng.

### 6.2. Default-deny ingress làm gì?

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Mẫu này, **nếu CNI thực thi**, làm các Pods trong `team-a` bị cô lập về **ingress** và không cho ingress nào theo policy này, trừ khi một NetworkPolicy khác bổ sung allow. Nó **không tự chặn egress**, không cấm API users tạo Pod và không thiết lập TLS.

**Không apply mặc định vào ứng dụng thật**: có thể cắt traffic từ Ingress/Gateway/Prometheus/health probes, tùy đường mạng và CNI. Trong lab, chỉ server dry-run mẫu để kiểm tra admission; không áp dụng policy network khi chưa có kế hoạch connectivity test và rollback.

### 6.3. Cho phép có chọn lọc từ namespace khác

Ví dụ mang tính thiết kế:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-team-a: "approved"
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Sự kết hợp `namespaceSelector` và `podSelector` trong cùng phần tử `from[]` là phép AND**: nguồn phải thuộc namespace có nhãn tương ứng **và** Pod có `role=frontend`. Nếu tách thành hai phần tử `from[]` độc lập, nghĩa sẽ rộng hơn (OR). Kiểm soát ai có quyền sửa nhãn namespace; nhãn do tenant tự đổi không nên là security trust anchor duy nhất.

### 6.4. DNS, kube-apiserver và external dependencies

Nếu cấu hình **default-deny egress**, Pod có thể không gọi DNS/CoreDNS, Kubernetes API, service discovery, database hoặc endpoints ngoài cluster nữa. Cần policy egress rõ cho DNS và các đích được duyệt, hiểu CNI implementation và cách Service IP/Node traffic được xử lý.

NetworkPolicy Kubernetes tiêu chuẩn tập trung vào layer 3/4; nó **không thay thế** mTLS, application authorization, HTTP routing policy, WAF hoặc mã hóa storage. Một Pod có thể có đường mạng hợp lệ nhưng bị API app trả 403; đó là **application auth**, không phải NetworkPolicy.

## 7. Pod Security, admission và runtime isolation cho namespace

### 7.1. Pod Security Admission theo nhãn namespace

Namespace có thể có:

```yaml
# Minh họa metadata Namespace; không áp vào namespace shared
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Các chính sách `privileged`, `baseline` và `restricted` là Pod Security Standards. Với Linux, Restricted thường yêu cầu non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` và seccomp phù hợp. **`readOnlyRootFilesystem: true` là hardening khuyến nghị nhưng không phải điều kiện mặc định bắt buộc của PSS Restricted**.

Không sửa `enforce` trên namespace đã có workload chỉ để lab pass; có thể khiến Pods mới của Deployment/StatefulSet/Job không được admission chấp nhận.

### 7.2. Namespace không tự hạn chế host access

Nếu một principal được phép tạo `privileged` Pods, sử dụng `hostPath`, `hostPID` hoặc các host namespaces và runtime classes nguy hiểm, ranh giới namespace có thể trở nên yếu nghiêm trọng.

Cần policy/admission kiểm soát:

- `privileged`, Linux capabilities như `SYS_ADMIN`.
- HostNetwork/hostPID/hostIPC và hostPath.
- Unsafe sysctls, device access, proc mount theo threat model.
- ServiceAccount token/credentials và khả năng exec vào workload nhạy cảm.
- Image provenance, update policy và resource limits.
- Các exception có owner, TTL và audit.

**RBAC + NetworkPolicy + PSA + quotas** giúp giảm rủi ro, nhưng vẫn chia sẻ kernel/node/control plane nếu không tách hạ tầng.

### 7.3. Namespace labels cần governance

Labels dùng cho PSA, NetworkPolicy namespaceSelector, admission policies và billing/team ownership phải được quản lý bởi principal có quyền phù hợp. Nếu tenant tự do thay label `access-team-a=approved` hoặc hạ `pod-security.kubernetes.io/enforce`, các ranh giới chính sách dựa vào nhãn có thể bị vô hiệu.

Điều này quan trọng đặc biệt trong shared cluster: **policy chỉ đáng tin khi đối tượng và labels dùng cho policy cũng được bảo vệ**.

## 8. Nhóm node chuyên biệt: tách nơi đặt workload

### 8.1. Node pool là tập node do hạ tầng quản lý

Một **node pool / node group** thường là tập các nodes có cấu hình tương đồng theo cloud provider/autoscaler: instance type, vùng sẵn sàng, AMI/node image, architecture, GPU, disk, taints/labels, autoscaling bounds, maintenance policy.

Kubernetes core API có `Node`, labels, taints, scheduler, nhưng khái niệm **managed node pool** và cơ chế tạo/xóa node do nền tảng cloud/cluster provisioning cung cấp. Không có một `kind: NodePool` tiêu chuẩn áp dụng cho tất cả Kubernetes clusters; tên CRD nếu có thuộc một hệ thống cụ thể.

### 8.2. Vì sao dùng node pool chuyên biệt?

- **Giảm noisy neighbor** do CPU/memory/disk pressure của workload khác trên cùng node.
- Chọn phần cứng phù hợp: GPU, high-memory, NVMe, architecture, compliance configuration.
- Tách maintenance/reboot/upgrade một số nodes.
- Giảm chia sẻ Linux kernel và kubelet giữa những workload được phân tách.
- Đặt cost attribution/capacity budget theo nhóm nodes.
- Dùng dedicated node images/hardening và network routing khác khi hạ tầng hỗ trợ.

Tuy nhiên, nodes trong cùng cluster vẫn dùng chung control plane, admission, CRDs và nhiều controllers. Không coi dedicated node pool là tương đương cluster riêng.

### 8.3. Ba công cụ thường đi cùng

1. **Node labels:** mô tả đặc tính node, dùng cho `nodeSelector`/`nodeAffinity`.
2. **Taints:** yêu cầu Pod phải có toleration phù hợp mới được scheduler chọn node trong các trường hợp `NoSchedule/PreferNoSchedule`; `NoExecute` còn ảnh hưởng Pods đang chạy theo quy tắc eviction.
3. **Tolerations:** cho Pod *được phép cân nhắc* node bị taint; **không buộc Pod phải chọn node đó**.

Cần phối hợp để vừa đưa workload A vào đúng pool, vừa hạn chế workload khác tự động được schedule vào pool.

## 9. Taints, tolerations và node affinity: vị trí đặt đúng

### 9.1. Chỉ toleration là **chưa đủ**

Giả sử node pool thanh toán có taint:

```text
dedicated=payments:NoSchedule
```

Pod:

```yaml
# Trích đoạn Pod.spec
tolerations:
  - key: dedicated
    operator: Equal
    value: payments
    effect: NoSchedule
```

Pod này **được phép schedule lên node có taint tương ứng**, nhưng vẫn có thể schedule lên node không bị taint nếu resource và rules khác cho phép.

**Sai lầm điển hình:** “Có toleration nên Pod sẽ chạy ở node payments.” Toleration chỉ gỡ một rào cản, **không phải chỉ định đích**.

### 9.2. Required node affinity chọn pool

```yaml
# Trích đoạn Pod.spec
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: workload-pool
              operator: In
              values:
                - payments
```

Đây là yêu cầu **cứng lúc scheduling**: scheduler chỉ cân nhắc nodes có label `workload-pool=payments`, cùng các ràng buộc khác.

`requiredDuringSchedulingIgnoredDuringExecution` không có nghĩa Pod đã chạy sẽ tự bị đuổi nếu label node bị thay. Nó nói điều kiện cần **khi lên lịch** và phần `IgnoredDuringExecution` không tự xử lý việc label drift khi đang chạy.

`preferredDuringSchedulingIgnoredDuringExecution` chỉ là **ưu tiên mềm**, không bảo đảm isolation. Với chính sách đòi hỏi node pool nhất định, cần required affinity/selector.

### 9.3. Kết hợp cả hai trong một Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-simulated
  namespace: workload-example
spec:
  nodeSelector:
    workload-pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo planned; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ minh họa**; không apply trên cluster shared hoặc production. Pod còn phải đáp ứng resource quota, image policy và Pod Security policy. Trong trường hợp node pool chưa có label/taint tương ứng, Pod có thể Pending do **không có node thỏa**.

### 9.4. NodeSelector hay NodeAffinity?

| Công cụ | Vai trò | Khi thích hợp |
| --- | --- | --- |
| `nodeSelector` | AND giữa các label key/value đơn giản | Chọn một node pool label cố định |
| `requiredDuringSchedulingIgnoredDuringExecution` | AND/OR theo NodeSelectorTerms/MatchExpressions, hỗ trợ nhiều operators | Placement cứng theo nhiều thuộc tính |
| `preferredDuringSchedulingIgnoredDuringExecution` | Score ưu tiên node phù hợp | Mục tiêu tối ưu, không phải isolation bắt buộc |
| `taints: NoSchedule` | Tránh scheduling Pod không có toleration phù hợp | Giữ pool cho workload dự kiến |
| `taints: NoExecute` | Có thể evict Pod không có toleration và chặn Pod mới theo semantics | Tình huống cần enforcement lúc chạy, phải xem disruption |
| `topologySpreadConstraints` | Phân phối Pod theo topology domains | Chống dồn replica vào một node/zone khi có capacity |

Taints/tolerations và affinity **không tự là authorization/security boundary**. Người có quyền tạo Pod có thể khai báo toleration hoặc nodeSelector khác nếu không bị admission/policy kiểm soát.

### 9.5. `nodeName` là một góc khó trong threat model

Nếu người tạo Pod có thể đặt `spec.nodeName` trực tiếp, họ có thể **bỏ qua scheduler** và một số scheduling constraints thông thường (chẳng hạn `NoSchedule`) không được xử lý theo cùng đường. Taint `NoExecute` có cơ chế eviction riêng; không nên dựa một mình vào nó.

Vì vậy muốn node pool trở thành một ranh giới đáng tin, phải có **authorization/admission** kiểm soát ai được chỉ định nodeName, tolerations, affinity và những fields liên quan. Không xem scheduler policy là lớp bảo vệ duy nhất trước tenant chủ động tìm cách vượt ranh giới.

## 10. Bảo vệ node labels và tính toàn vẹn của placement

### 10.1. Nhãn node là một tuyên bố phải có nguồn đáng tin

Nếu node mang label `workload-pool=payments`, ai có quyền sửa label đó? Nếu một node bị xâm nhập có thể tự gắn label “trusted”, scheduler có thể điều hướng workload nhạy cảm vào node sai.

Kubernetes có cơ chế **Node authorizer** và **NodeRestriction admission plugin** để hạn chế những gì kubelet có thể sửa; các nhãn có prefix được bảo vệ có thể dùng trong chiến lược isolation.

Ví dụ label key tham khảo:

```text
example.com.node-restriction.kubernetes.io/isolated=payments
```

Cần xác nhận Node authorizer/NodeRestriction và quy trình provisioning thực sự hoạt động đúng. Một prefix nhãn **không tự chứng minh độ tin cậy của hardware hoặc chủ thể quản trị**; platform admins vẫn có thể sửa label theo quyền và security posture. Label cũng không phải attestation cryptographic.

### 10.2. Mẫu required node affinity với nhãn được bảo vệ

```yaml
# Trích đoạn Pod.spec để thảo luận, không áp
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: example.com.node-restriction.kubernetes.io/isolated
              operator: In
              values:
                - payments
```

Nhãn trong ví dụ **không tồn tại sẵn** trên cluster. Không tự gắn vào node hoặc tạo node pool trong lab. Với production, platform team phải quản lý node provenance, permissions, autoscaler templates, scale up/down và posture của node.

### 10.3. Những thành phần vẫn có thể đồng cư trú trên node pool

Ngay cả dedicated node pool cũng có thể chạy:

- DaemonSet CNI, log/metrics agents, CSI node plugins, security agents.
- System components hoặc Pod có tolerations phổ biến.
- Pod được gán bằng đặc quyền nodeName nếu governance cho phép.
- Runtime/kubelet processes và hệ điều hành node.

Mức cô lập cần được đo theo **danh sách Pods thực chạy trên nodes**, không chỉ tên node pool trong cloud console. Trong các hệ dùng sandboxed runtime/VM per Pod, threat model có thể thay đổi nhưng cần xác minh cơ chế và chi phí, không giả định tự có.

## 11. Khi nào nên dùng node pool chuyên biệt?

### 11.1. Workload cần profile phần cứng đặc biệt

Ví dụ:

- GPU inference/training cần driver/accelerator.
- ETL/batch cần CPU hoặc RAM lớn, có thể dễ gây noisy neighbor.
- Stateful/low-latency workload dùng disk local NVMe với thiết kế dữ liệu rõ.
- Workload xử lý dữ liệu có yêu cầu node image, kernel settings và maintenance schedule riêng.

Node pool chuyên biệt thường hợp lý khi **nguyên nhân chính là placement, performance hoặc node hardening**, không phải yêu cầu tách hẳn Kubernetes control plane.

### 11.2. Vấn đề capacity và bin packing

Một pool dành riêng không tự đảm bảo Pod luôn chạy:

- Nodes có thể ít, không đủ CPU/memory hoặc không thuộc topology/zone mà PVC yêu cầu.
- Autoscaler cần biết taints/labels/templates và có quyền tăng đúng node group.
- Cloud quotas, IP exhaustion hoặc instance availability có thể chặn scale up.
- PodDisruptionBudget có thể ảnh hưởng voluntary drain/upgrade.
- Requests/limits quá lớn khiến Pod không vừa trên node dù CPU usage hiện tại thấp.
- Taints và affinity sai có thể tạo `FailedScheduling`, không phải lỗi admission.

**Dùng requests/limits theo đo đạc**, quota namespace, node capacity planning và SLO; không chỉ đặt taint rồi kết luận có isolation tốt.

### 11.3. Noisy neighbor vẫn có thể tồn tại ở lớp khác

Node pool riêng giúp tách CPU/memory/disk kernel resources ở node. Nhưng các tenants còn có thể chung:

- Database/queue/backend service.
- VPC/NAT/gateway, load balancer và network quotas.
- Cloud API quotas, IAM account, registry rate limits.
- API server/etcd, admission webhooks, metrics pipeline.
- Shared external storage và observability backend.

Nếu bottleneck thật là database chung, việc tạo node pool riêng không giải quyết vấn đề. Hãy đo đúng nơi phát sinh contention.

## 12. Cluster riêng: ranh giới control plane và vận hành

### 12.1. Cluster riêng tách được những gì?

Một Kubernetes cluster riêng thường có:

- API server/control plane và datastore quản trị Kubernetes riêng.
- Tập Nodes, kubelet và runtime riêng.
- Hệ Namespaces/ServiceAccounts/RBAC objects riêng.
- CRDs, admission webhooks/policies, scheduler/controller-manager theo cluster riêng.
- Lịch nâng cấp, thay đổi phiên bản và rollout policy có thể quản trị độc lập.
- Phạm vi lỗi của một số thành phần nội bộ cluster giảm khi cluster khác không chia sẻ chúng.

Đây là lợi ích mạnh khi tenant không tin cậy lẫn nhau, cần audit/compliance rạch ròi hoặc muốn giới hạn impact của cluster-wide configuration mistake.

### 12.2. Cluster riêng **chưa đủ** nếu cloud dependencies còn chung

Hai cluster có thể vẫn dùng chung:

| Lớp ngoài cluster | Rủi ro nếu chia sẻ |
| --- | --- |
| Cloud account/subscription/project | IAM policy sai hoặc quota cloud có thể ảnh hưởng cả hai |
| VPC/subnets/NAT/VPN/DNS | Network incident hoặc cấu hình firewall sai lan rộng |
| KMS keys/Secret backend | Rò rỉ/cấp quyền key, backup, token dùng chung |
| Container registry/CI/CD | Image supply-chain attack hoặc pipeline bị chiếm |
| Object storage/database/queue | Cross-tenant data access và service rate limits |
| Central logging/metrics/traces | Data leakage, noisy-neighbor ingestion/cost |
| SSO/IdP và break-glass credentials | Một danh tính tổ chức quá mạnh có thể quản cả hai cluster |
| GitOps controller/automation | Automation bị lỗi có thể cập nhật đồng thời nhiều cluster |

Muốn cô lập mạnh, cần xem cả **mạng, IAM, tài khoản cloud, KMS, backup, data retention và operator access**. Cluster riêng không tự tương đương tài khoản cloud/VPC riêng, càng không tự bảo đảm máy chủ vật lý riêng.

### 12.3. Khi nào cluster riêng có cơ sở rõ?

Một số tín hiệu:

- Tenant bên ngoài có quyền deploy workloads khó tin cậy và threat model yêu cầu loại bỏ shared Kubernetes control plane/kernel.
- Quy định pháp lý hoặc hợp đồng đòi hạ tầng quản trị, data boundary, keys, audit và incident response độc lập.
- Vòng nâng cấp và thay đổi API/CRD/admission cần độc lập vì rủi ro xung đột cao.
- Một nhóm workload có SLO/availability cực kỳ nhạy cảm với lỗi control plane hoặc plugin cấp cluster.
- Yêu cầu region/sovereignty/data residency không phù hợp một cluster chung.
- Ranh giới bảo mật phải được audit độc lập bởi một đội hoặc khách hàng khác.

Vẫn cần xác minh bằng kiến trúc và compliance owner; **không tự hứa rằng cluster riêng đủ thỏa mọi chuẩn**.

### 12.4. Chi phí và gánh nặng vận hành

Cluster riêng thường tăng:

- Phí control plane của dịch vụ managed (tùy nhà cung cấp).
- Nodes nền tảng, capacity dư, Autoscaler/Ingress/DNS/observability.
- Quản lý CNI/CSI/CRDs/certificates/admission/backup.
- Số cluster phải nâng cấp và bảo trì.
- Quy trình secrets/keys, GitOps, incident runbooks, release gates và inventory.
- Chi phí cross-cluster networking, routing, replication, data egress và vận hành đa vùng.

Không nên chọn cluster riêng chỉ vì “trông an toàn hơn” mà chưa có threat model, budget và owner sẵn sàng duy trì.

## 13. Ma trận quyết định: namespace, node pool hay cluster riêng?

### 13.1. Bảng so sánh tổng hợp

| Tiêu chí | Namespace trong cluster chung | Namespace + node pool chuyên biệt | Cluster riêng |
| --- | --- | --- | --- |
| **Tách tên API object** | Có với namespaced resources | Có | Có, thêm ranh giới API cluster |
| **RBAC theo đội** | Có qua RoleBinding/SA | Có, vẫn cần RBAC | Có, quản độc lập mỗi cluster |
| **Quota namespace** | Có | Có | Có, thêm capacity/quota cloud theo cluster |
| **NetworkPolicy** | Cần CNI thực thi | Vẫn cần CNI/policy | Vẫn cần security/network controls |
| **Tách CPU/RAM node** | Không nếu chạy chung node | Có khi placement thực sự được thực thi | Có theo node fleet cluster |
| **Tách Linux kernel node** | Không nếu đồng cư trú | Có giữa các node chuyên biệt, không loại bỏ shared control plane | Có theo nodes của mỗi cluster |
| **Tách API server/etcd** | Không | Không | Thường có |
| **Tách CRDs/admission cluster** | Không | Không | Có theo cluster |
| **Blast radius node failure** | Có thể ảnh hưởng nhiều tenants | Tách tốt hơn nếu placement nghiêm | Tách theo cluster, tùy external dependencies |
| **Blast radius policy/control-plane error** | Chung | Chung | Giảm nếu quản trị/automation độc lập |
| **Chi phí** | Thường thấp nhất | Trung bình; có capacity chuyên biệt | Thường cao hơn |
| **Độ phức tạp** | Thấp đến trung bình | Trung bình đến cao | Cao |
| **Tenant không tin cậy** | Cần threat model bổ sung, thường chưa đủ | Tốt hơn ở node nhưng chưa hard isolation | Thường phù hợp hơn, vẫn cần IAM/network tách biệt |

**Không đánh dấu “an toàn tuyệt đối” ở cột nào.** Mỗi chọn lựa chỉ thay ranh giới nhất định, còn quyền Cloud IAM, observability, network và ứng dụng vẫn cần thiết kế.

### 13.2. Quy trình chọn nhanh

```mermaid
flowchart TD
    START["Định nghĩa tenant, dữ liệu, quyền và threat model"] --> TRUST{"Tenant không tin cậy / bắt buộc tách control plane?"}
    TRUST -->|Có| CL["Ưu tiên đánh giá cluster riêng + IAM/network/data isolation"]
    TRUST -->|Không| PERF{"Noisy-neighbor hoặc yêu cầu node đặc biệt?"}
    PERF -->|Có| NP["Namespace + dedicated node pool + policy placement"]
    PERF -->|Không| NS["Namespace + RBAC + Quota + PSA + NetworkPolicy"]
    CL --> REVIEW["Review compliance, chi phí, vận hành, rollback"]
    NP --> REVIEW
    NS --> REVIEW
    REVIEW --> TEST["Kiểm chứng thực tế bằng positive/negative tests"]
```

Đây là heuristic để **mở đầu đánh giá**, không thay quy định của security/compliance hoặc kiểm toán. Có những hệ yêu cầu cụm riêng vì vòng đời điều hành độc lập dù tenant cùng tổ chức.

### 13.3. Scorecard định lượng trước khi quyết định

Gợi ý chấm mức **thấp/trung bình/cao**:

| Câu hỏi | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Rủi ro tenant xâm nhập | Chỉ đội nội bộ có cùng quyền | Nhiều đội với API access khác nhau | Tenant ngoài / code không tin cậy |
| Nhạy cảm dữ liệu | Dev/test không nhạy cảm | Dữ liệu nội bộ quan trọng | Dữ liệu regulated/đặc biệt |
| Noisy-neighbor sensitivity | Tolerate latency dao động | Có SLO ổn định | Latency cực nhạy / GPU / disk I/O |
| Cần thay đổi control plane độc lập | Không | Một số CRD/operator khác | Lịch upgrade/CRD/policy đối nghịch |
| Khả năng chấp nhận downtime lan rộng | Cao | Trung bình | Thấp |
| Ngân sách & đội vận hành | Rất hạn chế | Có platform team | Có đội/on-call, nhiều cluster |

Không cộng điểm kiểu “> 10 thì cluster riêng” nếu không xác định trọng số được phê duyệt. Ví dụ requirement pháp lý bắt buộc có thể **ghi đè** mọi tiêu chí chi phí.

## 14. Lab A — Khảo sát ranh giới hiện hữu (chỉ đọc)

### 14.1. Preflight context và quyền

Chỉ chạy trên cluster dev/lab được phê duyệt. Thay `kind-lab-k8s` bằng context đã được xác nhận; không chạy trên production nếu không có quyền/authorization.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i list namespaces
kubectl --context=kind-lab-k8s auth can-i list nodes
kubectl --context=kind-lab-k8s auth can-i list networkpolicies -A
```

Nếu không có quyền đọc một loại resource, ghi lại `Forbidden`; **không cấp cluster-admin để làm lab**. `auth can-i` ở đây kiểm tra principal trong kubeconfig, không giả lập quyền của ServiceAccount trong Pod.

### 14.2. Khảo sát namespace policies

```bash
kubectl --context=kind-lab-k8s get namespaces --show-labels
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get resourcequotas,limitranges,networkpolicies
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get roles,rolebindings
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccounts
```

Thay `APP_NAMESPACE` bằng namespace lab/app được phép đọc. Ghi nhận:

- PSA labels `enforce`, `warn`, `audit`; có thể có admission policy khác.
- ResourceQuota `hard/used`, LimitRange defaults/min/max.
- NetworkPolicy `podSelector`, `policyTypes`, ingress/egress rules; **CNI có thực thi** không?
- RoleBindings và ServiceAccounts, đặc biệt những grant tới `default` hoặc group rộng.
- Các PVC và Secrets nhạy cảm tồn tại ở phạm vi namespace (không cần đọc secret values).

Không sửa các policies đang tồn tại.

### 14.3. Khảo sát placement nếu được phép

```bash
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes --show-labels
kubectl --context=kind-lab-k8s describe node NODE_NAME
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\n"}{end}'
```

`NODE_NAME` phải lấy từ danh sách có thật; chỉ đọc nếu quyền phù hợp. Tìm labels của pool, taints, node capacity/allocatable, pods đang chạy trên node, scheduler placement và `topology.kubernetes.io/zone`.

**Không chạy `kubectl taint nodes ...`, `kubectl label nodes ...` hoặc mở cloud console tạo pool** trong bài này. Đây là quyền sửa hạ tầng dùng chung.

### 14.4. Bản ghi kết quả

```text
Cluster/context:
Namespace/owner:
Risk classification: internal / external / regulated:
RBAC/ServiceAccount boundaries:
ResourceQuota hard/used và LimitRange:
PSA/enforcement và NetworkPolicy/CNI:
Node pool labels/taints:
Pod placements và noisy-neighbor evidence:
Cluster-wide components được chia sẻ:
Cloud IAM/VPC/storage/logging dependencies:
Chọn namespace / node pool / cluster riêng:
Khoảng trống cần platform/security kiểm chứng:
```

**Lab A hoàn tất** khi bạn có thể mô tả rõ “đang tách những gì, chưa tách những gì” dựa trên quan sát, không phải dựa vào tên namespace hoặc node pool.

## 15. Lab B — Hai namespaces và hạn mức tài nguyên (dev/lab)

Lab này tạo **hai namespaces riêng** để quan sát namespace scope và admission của ResourceQuota/LimitRange. Không tạo nodes, cloud disks, privileged Pod, NetworkPolicy chặn lưu lượng hay các binding cấp cluster.

### 15.1. Kiểm tra quyền và ownership trước

Ví dụ namespaces:

- `isolation-lab-team-a`: có quota và LimitRange.
- `isolation-lab-team-b`: đối chứng namespace riêng, **không tự nhận là không bị policy** vì cluster có thể đặt mặc định khác.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s get namespace isolation-lab-team-b
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Hai lệnh GET namespace chỉ được phép trả `NotFound` hoặc trả object đã có. **Nếu tồn tại, dừng và kiểm tra owner**; không tái sử dụng namespace của nhóm khác. Sau khi xác nhận cả hai chưa tồn tại và được phê duyệt:

```bash
kubectl --context=kind-lab-k8s create namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s create namespace isolation-lab-team-b
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create resourcequotas
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create limitranges
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create pods
```

Nếu thiếu quyền, **không tự mở quyền**. Dùng Lab A và các ví dụ dry-run chỉ khi được phép.

### 15.2. Quota + LimitRange dành cho team A

Lưu `team-a-guardrails.yaml`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-a-budget
  namespace: isolation-lab-team-a
spec:
  hard:
    pods: "2"
    requests.cpu: "200m"
    requests.memory: "256Mi"
    limits.cpu: "400m"
    limits.memory: "512Mi"
    count/configmaps: "5"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-a-container-defaults
  namespace: isolation-lab-team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "25m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "128Mi"
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "250m"
        memory: "256Mi"
```

Giải thích:

- ResourceQuota giới hạn **tổng** requests/limits của các Pods và object counts trong namespace.
- LimitRange điều chỉnh **mỗi container** theo min/max/default.
- CPU `200m` là **0,2 CPU core** theo đơn vị Kubernetes; memory `256Mi` khác `256M`.
- `count/configmaps` có thể bao gồm ConfigMap hạ tầng được tạo tự động như `kube-root-ca.crt`, vì vậy đừng đoán số lượng còn lại chỉ bằng số ConfigMap bạn tạo.
- Quota không cấp phát trước 200m CPU trên một node; scheduler vẫn cần capacity thực.

Áp sau khi dry-run thành công:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f team-a-guardrails.yaml
kubectl --context=kind-lab-k8s apply \
  -f team-a-guardrails.yaml
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe quota team-a-budget
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe limitrange team-a-container-defaults
```

Nếu server dry-run bị admission/restrictions từ chối, không áp thật; xem policy và yêu cầu platform sửa theo quy trình.

### 15.3. Manifest Pod có giới hạn nhỏ, không dùng token API

Lưu `team-a-small-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: small-check
  namespace: isolation-lab-team-a
  labels:
    lesson: isolation-001
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'isolated namespace lab'; sleep 60"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

Pod này không tạo Service public, PVC, hostPath hoặc privileged container. Có thể hoàn thành lab chỉ bằng **server dry-run**; apply Pod thật là tùy chọn nếu cluster dev/lab, quota, registry và ownership đều được phê duyệt.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f team-a-small-pod.yaml
```

Nếu muốn quan sát Quota usage sau một Pod thực (tùy chọn):

```bash
kubectl --context=kind-lab-k8s apply -f team-a-small-pod.yaml
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get pod small-check -o wide
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe quota team-a-budget
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get events --sort-by=.metadata.creationTimestamp
```

Nếu Pod `Pending` vì không có node/image/quota/admission, đó là dữ liệu troubleshooting; không sửa node pool hoặc quota toàn tổ chức để ép Pod chạy.

### 15.4. Negative test A: LimitRange min/max

Lưu `team-a-below-min.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: below-min-dryrun
  namespace: isolation-lab-team-a
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "5m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

`5m` thấp hơn `LimitRange.min.cpu=10m`. Chỉ gửi server dry-run:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f team-a-below-min.yaml
```

Kỳ vọng trên cluster có LimitRanger admission: request bị từ chối vì tối thiểu CPU. Nếu thất bại do policy khác, đọc chính xác reason/message; **không đánh dấu test LimitRange PASS khi chưa có bằng chứng từ lỗi**. **Không apply** manifest dưới min.

### 15.5. Negative test B: ResourceQuota tổng CPU

Lưu `team-a-over-quota.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: over-quota-dryrun
  namespace: isolation-lab-team-a
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "210m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
```

`210m` **nằm trong LimitRange.max.cpu=250m**, nhưng **vượt ResourceQuota.hard.requests.cpu=200m** ngay cả khi namespace chưa có Pod nào khác. Chỉ thử bằng server dry-run:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f team-a-over-quota.yaml
```

Kỳ vọng nếu ResourceQuota admission đánh giá đầy đủ request dry-run theo cấu hình cluster: `exceeded quota` hoặc thông báo tương ứng. **Không suy** một dry-run thành công rằng apply thật được phép vì admission/webhooks, quota accounting và cluster state có thể thay đổi. Không apply Pod vượt hạn mức chỉ để ép lỗi.

### 15.6. Khác biệt của namespace B

Namespace `isolation-lab-team-b` không được bài tạo `ResourceQuota/team-a-budget` hay `LimitRange/team-a-container-defaults`. Kiểm tra:

```bash
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get resourcequota,limitrange
kubectl --context=kind-lab-k8s -n isolation-lab-team-b \
  get resourcequota,limitrange
```

Đây là cách thấy **policy resource namespaced** không tự lan sang namespace khác. Tuy nhiên namespace B vẫn có thể chịu defaults/quota/admission do tổ chức đã áp từ trước; **không** dùng B làm nơi apply workload vi phạm quota chỉ để chứng minh điều đó.

### 15.7. Dọn lab theo ownership

Trước cleanup:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get pods,resourcequotas,limitranges,configmaps
kubectl --context=kind-lab-k8s -n isolation-lab-team-b \
  get pods,resourcequotas,limitranges,configmaps
kubectl --context=kind-lab-k8s \
  get namespace isolation-lab-team-a isolation-lab-team-b
```

**Chỉ khi cả hai namespace được tạo riêng cho lab, không có tài nguyên/dữ liệu của người khác và đã được phép xóa**:

```bash
kubectl --context=kind-lab-k8s delete namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s delete namespace isolation-lab-team-b
```

Xóa namespace sẽ yêu cầu xóa **mọi resource namespaced** trong đó, không chỉ resources bài tạo. Nếu namespace có owner khác, **không xóa namespace**; chỉ dọn đúng resource của bài đã xác minh quyền sở hữu. Không xóa node, taints/labels, ClusterRoles, PV hoặc cloud resources trong cleanup này.

## 16. Lab C — Thiết kế node pool placement bằng YAML, không thay node thật

### 16.1. Yêu cầu an toàn

Lab C là **bài phân tích và server dry-run**. Không tạo node pool, không chạy `kubectl taint nodes`, không gắn labels mới vào Nodes và **không apply Pod thật** vào pool dành riêng.

Nhiệm vụ: phác thảo pool `payments` gồm nodes đã được platform cấu hình với:

```text
Label: example.com.node-restriction.kubernetes.io/isolated=payments
Taint: dedicated=payments:NoSchedule
```

Những giá trị này **chỉ mô phỏng**, không được bảo đảm tồn tại. Platform phải xác minh NodeRestriction/Node authorizer, taints trong node group template và quyền quản labels.

### 16.2. Manifest placement mẫu

Lưu `payments-placement-review.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-placement-review
  namespace: isolation-lab-team-a
  labels:
    lesson: isolation-001
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: example.com.node-restriction.kubernetes.io/isolated
                operator: In
                values:
                  - payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo planned; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

### 16.3. Chỉ kiểm tra schema/admission

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s apply --dry-run=client \
  -f payments-placement-review.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f payments-placement-review.yaml
```

Kỳ vọng server dry-run chấp nhận nếu namespace, quota, API và policy phù hợp. **Server dry-run không chạy scheduler**, do đó không chứng minh Pod sẽ được schedule hoặc có node payments. Nếu API trả Forbidden vì RBAC/PSA/quota, cần ghi đúng tầng lỗi.

### 16.4. Kiểm tra vì sao Taint + Toleration + Affinity là cần thiết

| Thiết kế | Hành vi scheduling dự kiến | Rủi ro |
| --- | --- | --- |
| Chỉ toleration `dedicated=payments` | Pod có thể chạy cả ở node khác không taint | Không bảo đảm Pod nằm trong pool |
| Chỉ required affinity pool=payments | Pod nhắm đúng pool label nhưng có thể bị taint chặn | Pod Pending nếu thiếu toleration |
| Chỉ taint ở nodes pool | Workload khác không toleration thường bị chặn | App cũng bị chặn nếu thiếu toleration |
| Affinity + toleration | Pod hợp lệ cho pool và có ràng buộc vị trí | Vẫn cần quota, node capacity và admission |
| Dùng `nodeName` tùy tiện | Bỏ qua một số bước scheduler | Không thể coi scheduler placement là security boundary |

**Không apply thật** manifest để “xem nó Pending hay không”. Khả năng apply được không chứng minh isolation vì nó có thể chạy nếu node labels/taints trùng vô tình hoặc bị scheduling theo cách khác.

## 17. Ba trường hợp kiến trúc minh họa

### 17.1. Trường hợp A: nhiều microservices của một đội nội bộ

**Bối cảnh:** 15 microservices cùng nhóm sở hữu, dev/staging data không nhạy cảm, có CI/CD chung, ưu tiên tiết kiệm.

Thiết kế thường hợp lý:

- Một hoặc vài namespaces theo môi trường/đội.
- RoleBindings theo GitOps owner, SA riêng theo workload.
- ResourceQuota/LimitRange, requests/limits và default Pod Security.
- NetworkPolicy chỉ cho traffic cần thiết, CNI phải hỗ trợ.
- Chung node pool với capacity, monitoring và fair-share phù hợp.

**Không cần lập tức tạo 15 node pools hoặc clusters**, trừ khi dữ liệu/threat model thực tế yêu cầu.

### 17.2. Trường hợp B: thanh toán và analytics cùng tổ chức

**Bối cảnh:** payment API nhạy latency, batch analytics có burst CPU, cùng platform/security ownership.

Thiết kế đáng đánh giá:

- Namespace `payments` và `analytics` riêng.
- Node pool payments với cấu hình dedicated + admission kiểm soát placement.
- Node pool analytics có autoscaling, budgets và taints riêng.
- Quota/capacity/pool budgets, PDB, topology spread và rollout kiểm soát.
- Isolation mạng đến database/broker, SA/IAM riêng.
- Quan sát compute/node pressure và backend dependencies.

**Vẫn chia sẻ control plane**, do đó change tới CRD/PSA/webhook hoặc cloud quota có thể ảnh hưởng cả hai. Nếu yêu cầu compliance đòi độc lập quản trị cluster, phải đánh giá cluster riêng.

### 17.3. Trường hợp C: khách hàng bên ngoài triển khai code không tin cậy

**Bối cảnh:** multi-tenant SaaS cho phép khách hàng upload container workloads, dữ liệu giữa tenants nhạy cảm và yêu cầu hợp đồng độc lập.

Điểm xuất phát: threat model có host/kernel/control-plane attack. Namespace isolation đơn thuần thường quá yếu để tuyên bố hard tenancy. Node pool chuyên biệt giảm đồng cư trú với workload khác nhưng vẫn cùng API server/admission/cluster admin.

Thiết kế nên đánh giá **cluster riêng theo tenant hoặc theo trust domain**, cùng với:

- Cloud project/account/VPC/IAM/KMS boundaries phù hợp.
- Dedicated secrets/data stores hoặc scopes được chứng minh.
- Security admission, sandboxed runtimes nếu chọn và được xác minh.
- Giới hạn tenant API permissions, image/runtime constraints, network egress.
- Cost attribution, monitoring, patch/upgrade và incident response độc lập.
- Chính sách operator access và break-glass có audit.

Không có một số replicas hoặc số khách hàng cố định nào tự động bắt buộc cluster riêng; phụ thuộc **mức tin cậy và compliance contract**.

## 18. Troubleshooting: cách ly sai tầng và tác động phụ

### 18.1. Bảng tình huống

| Triệu chứng | Khả năng | Kiểm tra đúng |
| --- | --- | --- |
| Team A xem Pod Team B qua kubectl | RoleBinding/ClusterRoleBinding/group grants quá rộng | `kubectl auth can-i` đúng principal, RBAC scope |
| Team A gọi được Service của B dù không đọc Service object | Network path chưa bị policy chặn | NetworkPolicy, CNI, DNS/service routing, app auth |
| Pod Team A không vào pool chuyên biệt | Thiếu required affinity/selector | Pod spec, labels nodes, scheduler Events |
| Pod có toleration nhưng chạy ở node chung | Toleration không ép placement | Required affinity/nodeSelector |
| Pod affinity đúng vẫn Pending | Node taints khác, insufficient CPU/memory, volume topology | `describe pod`, nodes taints/allocatable, PVC |
| Node pool dành riêng vẫn có Pod hệ thống | DaemonSet/tolerations system pods | Danh sách Pod trên node, platform design |
| Một Pod tự chỉ định nodeName ngoài pool | Bỏ qua scheduler | Admission guardrails, quyền tạo Pod, nodeName policy |
| HPA muốn tăng nhưng ReplicaSet FailedCreate | Quota/PSA/admission từ chối Pod | ReplicaSet Events, ResourceQuota hard/used |
| ResourceQuota báo exceeded | Tổng requests/limits/count namespace đã vượt | `describe quota`, Pod templates |
| CPU throttling dù quota còn | Container CPU limit/CFS, node contention | CPU limits/requests, runtime metrics |
| Memory OOMKilled | Container limit, app memory usage | `describe pod`, memory metrics |
| Pod Pending sau autoscaler scale-up | Node group giới hạn, cloud quota, IP shortage, affinity | Node autoscaler/provider Events |
| Pod Ready nhưng latency cao | Backend shared DB/queue/network hoặc CPU throttling | SLO tracing, data-plane metrics |
| Pod bị PSA deny | Non-root/capabilities/seccomp/host access không hợp policy | API error/ReplicaSet Events |
| NetworkPolicy không chặn traffic | CNI không enforce hoặc allow rules bổ sung | CNI config, NetworkPolicy union, connectivity test |
| Service-to-service lỗi sau default deny | DNS/egress/ingress chưa allow | NetworkPolicy cả hai hướng, DNS |
| PV/PVC khác namespace gây lỗi | PVC namespaced, PV/StorageClass cluster-scoped, binding topology | PVC Events, StorageClass, PV, scheduler |
| Hai clusters vẫn ảnh hưởng nhau | Cloud IAM/VPC/backend/quota/logging chung | Inventory dependencies ngoài cluster |
| Tài nguyên bị xóa dù cluster “tách” | GitOps/CI principal chung hoặc policy sai | Audit logs, GitOps scope, IAM ownership |
| Node label thay mà Pod không bị chuyển | `IgnoredDuringExecution` | Scheduler semantics; rollout/reschedule theo quy trình |

### 18.2. Runbook ngắn

1. **Context và workload:** xác minh cluster/context, namespace, Deployment/Pod/owner và thời điểm.
2. **Phạm vi mong đợi:** team/service chỉ nên ở namespace, pool hoặc cluster nào?
3. **RBAC:** principal nào đang gọi API, grant từ đâu, có cross-namespace/ClusterRoleBinding không?
4. **Admission:** quota, LimitRange, PSA, webhook có từ chối API write không?
5. **Scheduler:** Pod có nodeSelector/affinity/tolerations đúng? Có taints/labels/resources/PV topology phù hợp?
6. **Node/runtime:** Pod có chạy đồng cư trú ngoài dự kiến? Có node pressure, OOM/evictions không?
7. **Mạng:** CNI có enforce NetworkPolicy? Ingress/egress cho phép gì? DNS/NAT/cloud firewall thế nào?
8. **Dữ liệu/IAM:** Storage/Secrets/KMS/cloud role và backup có bị chia sẻ ngoài dự kiến?
9. **Control-plane/cluster:** API server, webhook, CRD, autoscaler, GitOps có phạm vi ảnh hưởng chung?
10. **Khắc phục/rollback:** sửa manifest/source of truth trong change process; không tự taint node/xóa namespace/cloud pool để chữa nhanh.

Lệnh đọc tình huống:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deploy,rs,pods,resourcequotas,limitranges,networkpolicies
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe pod POD_NAME
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s get nodes -o wide
```

Thay tên thật/được phép đọc. Không coi `get nodes` thất bại vì RBAC là dấu hiệu nodes không tồn tại.

## 19. Checklist thiết kế và migration

### 19.1. Trước khi chuyển từ namespace chung sang node pool

- Xác định nguyên nhân: noisy-neighbor, hardware đặc biệt, security hardening hay compliance?
- Inventory workloads: CPU/memory requests/limits, storage locality, DaemonSets, ServiceAccounts.
- Đặt node labels đáng tin, taints có governance, autoscaler node templates tương thích.
- Bắt buộc placement bằng required affinity/nodeSelector; toleration cần thiết và đầy đủ.
- Admission policy ngăn tenant tùy tiện dùng `nodeName`/labels/tolerations ngoài phạm vi.
- Capacity planning, zones, PDB, topologySpreadConstraints, drain/upgrade SLO.
- Networking/data dependencies, endpoints và Service không đổi vì node pool chuyển chỗ.
- Thử canary, kiểm tra Pod `spec.nodeName`, nodes labels/taints và runtime health.
- Giám sát Pending, FailedScheduling, autoscaler errors, eviction và cost.
- Rollback kế hoạch Pod template, **không taint lại node live không có kiểm soát**.

### 19.2. Trước khi tách cluster

- Viết threat model và lý do cần độc lập control plane.
- Chọn account/VPC/IAM/KMS/registry/CI/CD/data scope phù hợp compliance.
- Dựng cluster mới theo IaC/GitOps, kiểm soát API endpoint, RBAC, admission, audit.
- Thiết kế CNI/CSI, DNS/Ingress/Gateway, certs, cloud load balancers và node autoscaler.
- Xác định nơi lưu Secret/PVC/backup, quy trình cutover và consistency dữ liệu.
- Lập kế hoạch API compatibility/CRD versions và việc di chuyển workloads.
- Kiểm thử traffic, performance, rollback route/DNS, HPA, quotas và node capacity.
- Bố trí on-call, SLO, alerts, upgrade cycles, disaster recovery drill và phí cluster nền.
- Chuyển nguồn cấu hình trong GitOps tránh hai controller cùng quản hoặc hai cluster cùng xử lý queue/job.
- Chốt audit evidence và data deletion/retention theo chính sách.

### 19.3. Mẫu Architecture Decision Record

```text
ADR: Lựa chọn mức cách ly cho workload ...
Tenant và chủ sở hữu:
Threat model / compliance constraints:
Data classification / residency:
Yêu cầu API/RBAC/ServiceAccount:
Network ingress/egress và app auth:
Compute/scheduling/noisy-neighbor SLO:
Storage/backup/KMS/cloud IAM:
Control-plane blast radius:
Lựa chọn: namespace / node pool / cluster riêng:
Các lớp vẫn cần bổ sung:
Chi phí dự tính và capacity dự phòng:
Các lựa chọn bị loại và lý do:
Evidence/test plan + negative tests:
Migration/canary/rollback:
Policy/owner/approval:
Thời điểm review lại quyết định:
```

Một quyết định có thể thay đổi khi sản phẩm lớn lên: namespace phù hợp khi là một nhóm nội bộ, nhưng yêu cầu khách hàng, dữ liệu và quyền vận hành có thể khiến tenant đó cần node pool hoặc cluster riêng về sau.

## 20. Bài tập tình huống và tài liệu tham khảo

### Bài 1 — Ba tenant, ba lựa chọn

Một đội dev, một dịch vụ thanh toán SLO nghiêm ngặt và một khách hàng ngoài được quyền chạy container riêng cùng đề nghị lên cluster. Chọn mức cách ly sơ bộ cho từng nhóm và nêu rõ những rủi ro còn lại.

### Bài 2 — Namespace có chặn network không?

Team A không có quyền RBAC `get services` ở Team B nhưng vẫn gọi HTTP `api.team-b.svc.cluster.local` thành công. Giải thích khác biệt giữa API authorization và data-plane networking; đề xuất NetworkPolicy/CNI và app authentication.

### Bài 3 — ResourceQuota không giữ chỗ node

Namespace `team-a` có quota `requests.cpu=2`. Node pool chung chỉ còn 100m CPU allocatable. Pod xin 500m bị Pending hay admission deny? Xác định những điều kiện có thể gây mỗi kết quả và cách quan sát.

### Bài 4 — LimitRange và HPA

Namespace có `pods=5`, HPA muốn 12 replicas. Vì sao Deployment desired có thể là 12 nhưng số Pod thực thấp hơn? Nêu Events và quota fields cần xem.

### Bài 5 — Toleration không phải placement

Pod có toleration `dedicated=payments:NoSchedule` nhưng chạy ở node chung. Có bug scheduler không? Hãy bổ sung required node affinity và giải thích vì sao hai trường có vai trò khác.

### Bài 6 — NodeSelector là security boundary?

Một tenant có quyền tạo Pod tùy ý đặt `nodeName` vào node payment hoặc tự thêm tolerations. Vì sao scheduler constraints không đủ chống tenant chủ động? Đề xuất admission và quyền cần kiểm soát.

### Bài 7 — NodeRestriction

Giải thích vai trò của nhãn `example.com.node-restriction.kubernetes.io/isolated`, Node authorizer/NodeRestriction và đội quản lý provisioning. Vì sao label không thay thế hardware attestation?

### Bài 8 — NetworkPolicy mặc định

Tạo NetworkPolicy `podSelector: {}` chỉ có `policyTypes: [Ingress]` trong namespace A. Hướng egress có bị chặn không? Policy khác có thể bổ sung allow ingress không? Điều kiện CNI là gì?

### Bài 9 — NamespaceSelector + PodSelector

NetworkPolicy ingress có một phần tử `from[]` chứa cả `namespaceSelector` và `podSelector`. Nó là AND hay OR? Nếu tách thành hai phần tử from riêng, rủi ro mở rộng scope thế nào?

### Bài 10 — Namespace labels do ai sửa?

Nếu developers có thể tự gắn nhãn `access=trusted` vào namespace của họ, policy chỉ dựa vào nhãn đó có còn đáng tin để bảo vệ database không? Đề xuất governance và defense in depth.

### Bài 11 — Pod Security Restricted và node pool

Một Pod privileged chạy trong namespace có Restricted enforcement. Nó có chạy được chỉ vì dùng node pool “trusted” không? Phân biệt admission policy và scheduler placement.

### Bài 12 — PVC và cụm riêng

Hai clusters được tách nhưng cùng dùng object storage bucket và KMS key. Điều đó có thể vi phạm mục tiêu data isolation thế nào? Đề xuất IAM, key/backup và audit boundary phù hợp.

### Bài 13 — Noisy neighbor đến từ database

Payment service dùng dedicated pool nhưng latency tăng khi batch ETL chạy. Metrics cho thấy CPU nodes khỏe, database chung quá tải. Vì sao thêm node payment không xử lý bottleneck? Cần thay đổi gì ở downstream/capacity?

### Bài 14 — Một lỗi webhook lan nhiều nhóm

Một ValidatingAdmissionWebhook fail-closed match mọi Pod CREATE trong cluster, rồi backend down. Các node pools tách riêng có bảo vệ việc tạo Pod mới không? Cluster riêng thay đổi blast radius thế nào?

### Bài 15 — Chi phí cluster riêng

Một đội muốn tạo một cluster cho mỗi microservice để “an toàn tối đa”. Liệt kê phí control plane/node base, monitoring, upgrades, certs, cloud network, CI/GitOps và quy trình incident; khi nào quyết định ấy có căn cứ?

### Bài 16 — Lab quota với 210m

ResourceQuota yêu cầu tổng requests.cpu ≤ 200m, LimitRange cho container max.cpu 250m. Pod mới xin 210m request và 250m limit. Rule nào phải phân biệt? Vì sao 210m hợp lệ theo LimitRange nhưng có thể bị quota deny?

### Bài 17 — Pod ở zone sai

Pod có required node affinity pool=payments nhưng PVC Bound có node affinity trong zone khác. Vì sao Pod Pending? Có nên xóa PVC hoặc đổi node label để ép scheduling? Đề xuất cách chẩn đoán an toàn.

### Bài 18 — Kế hoạch nâng mức cách ly

Một ứng dụng từ namespace chung chuyển sang dedicated pool, rồi khách hàng yêu cầu cluster riêng. Viết ADR ngắn và migration plan theo từng bước, bao gồm DNS/data, IAM, placement, HPA, GitOps và rollback.

### Bài 19 — Audit quyền xuyên namespace

Một ServiceAccount tenant A đọc được Secrets của tenant B. Hãy xác định các đường grant khả dĩ: RoleBinding ở B trỏ subject A, ClusterRoleBinding, group bindings hoặc controller/service credential. Vì sao chỉ xem Role của A là chưa đủ?

### Bài 20 — Kiểm chứng end-to-end

Thiết kế bộ kiểm thử **PASS / FAIL / INCONCLUSIVE** cho một tenancy boundary: RBAC deny đúng namespace, network policy egress/ingress, quota admission, PodSecurity, node placement/taints, data IAM, control-plane blast radius. Bước nào kiểm thử được ở lab, bước nào cần platform/security và cloud account riêng?

### Ghi nhớ

- **Namespace** tách tên API objects và là nơi đặt RBAC, quotas, LimitRange, Pod Security và NetworkPolicy, nhưng không tự tách node/kernel/control plane.
- **Node pool chuyên biệt** giải quyết placement và contention ở node; phải kết hợp **taints/tolerations + required node affinity/selector**, capacity và admission policy. Toleration đơn lẻ không ép đặt Pod.
- **Cluster riêng** tăng mức cách ly control plane/node và vòng đời vận hành, nhưng phải tách tiếp **IAM/VPC/KMS/data/CI/observability** theo threat model.
- **ResourceQuota** kiểm tra hạn mức namespace ở admission; không bảo đảm node có CPU/RAM thật. LimitRange đặt default/min/max cho từng container.
- **NetworkPolicy** chỉ thực thi khi CNI hỗ trợ; mặc định không có policy không đồng nghĩa mạng đã bị chặn.
- **RBAC không lọc lưu lượng TCP; Pod Security không cấp node riêng; dedicated node không đổi quyền trên API server.** Thiết kế nhiều lớp theo đúng tầng.
- **Một lựa chọn tốt là lựa chọn có bằng chứng**: threat model, SLO, compliance, quan sát hiện trạng, kiểm thử dương/âm, cost và rollback.

### Tài liệu chính thức

- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Kubernetes — Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Cluster Autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/)
- [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Node Restriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction)
