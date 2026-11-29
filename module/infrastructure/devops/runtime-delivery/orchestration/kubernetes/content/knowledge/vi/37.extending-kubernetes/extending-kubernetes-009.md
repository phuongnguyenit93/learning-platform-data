# Đánh giá Operator bên thứ ba theo quyền, khả năng nâng cấp và phụ thuộc

## Mục tiêu

Trong chương **Mở rộng Kubernetes**, Operator là cách đóng gói tri thức vận hành thành một bộ điều khiển tự động. Một Operator bên thứ ba có thể theo dõi **Custom Resource (CR)**, tạo hoặc sửa Deployment, StatefulSet, Service, PVC và các tài nguyên khác, rồi liên tục cố gắng đưa hệ thống về **trạng thái mong muốn**. Nó giúp cài đặt, mở rộng, nâng cấp và khôi phục phần mềm phức tạp — nhưng cũng trở thành một thành phần có quyền, có phiên bản và có phụ thuộc mới bên trong cluster.

Khi đánh giá một Operator, câu hỏi không chỉ là “cài được không?” mà là:

1. **Nó có quyền làm những gì, trên tài nguyên nào và trong phạm vi nào?**
2. **Khi Kubernetes hoặc chính Operator được nâng cấp, các CRD, dữ liệu CR, controller và webhook có còn tương thích?**
3. **Nếu một phụ thuộc của Operator ngừng hoạt động, tác động chỉ nằm ở ứng dụng do nó quản lý hay lan ra Kubernetes API và các workload khác?**

Sau bài này, bạn có thể:

- Phân biệt CRD, Custom Resource, controller/Operator, operand và các thành phần cài đặt bổ sung.
- Kiểm tra RBAC, ServiceAccount, quyền cluster-scoped, Pod Security và đường đi của admission/conversion webhook.
- Đánh giá ma trận tương thích Kubernetes–Operator–CRD–operand, chiến lược nâng cấp và giới hạn rollback.
- Lập dependency graph cho registry, cert, webhook, storage, API server, CNI, DNS, cloud API và tài nguyên bên ngoài.
- Thiết kế quy trình kiểm tra, thí điểm, triển khai và giám sát có thể dừng/khôi phục.
- Đưa ra quyết định **GO / CONDITIONAL GO / NO-GO** dựa trên bằng chứng thay vì quảng cáo của nhà cung cấp.

Bài học liên hệ trực tiếp tới vận hành Kubernetes an toàn: RBAC, deployment, storage, networking, autoscaling, quan sát và troubleshooting theo mô hình reconciliation.

## 1. Hiểu đúng “Operator bên thứ ba” đang cài những gì

Một Operator thường gồm **controller chạy dưới dạng Pod** và một hoặc nhiều CRD. Tùy sản phẩm, gói cài đặt có thể còn chứa ServiceAccount, Role/ClusterRole, RoleBinding/ClusterRoleBinding, admission webhook, conversion webhook, Service, Secret/certificate, PodDisruptionBudget, APIService, Job và các tài nguyên khác.

**Operand** là phần mềm hoặc dịch vụ mà Operator thực sự quản lý, ví dụ một database cluster hoặc hệ thống message broker. Operator và operand có thể có **phiên bản, quyền, SLO và vòng đời** khác nhau.

```mermaid
flowchart TD
    U["GitOps / người vận hành"] --> CR["Custom Resource<br/>spec: trạng thái mong muốn"]
    CRD["CRD<br/>schema, versions, conversion"] --> API["kube-apiserver"]
    CR --> API
    API <-->|"watch / get / patch"| OP["Operator Controller<br/>ServiceAccount + RBAC"]
    OP --> O["Operand<br/>StatefulSet, Deployment, PVC ..."]
    OP --> ST["CR status, conditions, events"]
    WH["Admission / conversion webhook<br/>nếu có"] <-->|"API calls"| API
    DEP["DNS / CNI / CSI / registry / certs<br/>cloud API / storage"] --> OP
    DEP --> O
```

Một Operator khỏe không bảo đảm operand khỏe. Ngược lại, nếu Operator tạm dừng, các Pod operand đang chạy **có thể tiếp tục phục vụ**, nhưng self-healing, rotation chứng chỉ hoặc thay đổi cấu hình có thể bị đình trệ. Nếu Operator còn cung cấp admission hoặc conversion webhook, lỗi của nó **có thể trực tiếp làm thất bại request API** ngay cả khi operand chưa thay đổi.

### Ranh giới cần kiểm kê

| Ranh giới | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| API | CRD group/version, custom resources, webhook | Thay đổi toàn cluster hoặc tác động request API |
| Quyền | ServiceAccount và RBAC bindings | Quyết định phạm vi đọc bí mật, sửa workload và nâng quyền |
| Runtime | Pod controller, securityContext, image, Node placement | Ảnh hưởng khả năng bị khai thác, sự sẵn sàng và chi phí |
| Operand | Database, cache, gateway, broker | Chứa dữ liệu và phục vụ traffic thực tế |
| Hạ tầng | PV/CSI, CNI, DNS, cloud IAM/API | Một sự cố bên ngoài có thể chặn reconcile |
| Vòng đời | Operator version, CRD storage version, schema, data migration | Upgrade/rollback có thể không thuận nghịch |

**Nguyên tắc:** đánh giá **toàn bộ manifest và hành vi sau cài đặt**, không chỉ Deployment của controller.

## 2. Mô hình rủi ro: một Operator là bộ điều khiển có quyền

Operator nhận sự kiện, đọc resource và ghi thay đổi qua API server. Một lỗi logic hoặc xâm nhập image có thể khiến nó thực thi những hành động đã được RBAC cho phép.

Ví dụ một Operator quản lý database trong namespace `data-system` có thể cần quyền tạo StatefulSet, Service, PVC và cập nhật `DatabaseCluster/status`. Điều đó **không tự động biện minh** cho `cluster-admin` trên toàn cluster.

### 2.1. Nguồn quyền phải kiểm tra

- **ServiceAccount nào** được controller Pod sử dụng (`spec.serviceAccountName`)?
- Các **RoleBinding** và **ClusterRoleBinding** liên kết ServiceAccount đó với Role/ClusterRole nào?
- Các **verbs** nào được cấp: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`?
- Quyền áp dụng cho **API group/resource/subresource** nào, ở namespace nào hay toàn cluster?
- Operator có quản lý **CRD**, webhook configuration, RBAC, Node, Pod, Secret hoặc APIService không?
- Controller Pod có mount token của ServiceAccount và có cần nó không?
- Có **quyền bên ngoài Kubernetes** qua cloud workload identity, kubeconfig, secret, cloud API hoặc node-level access không?

Một Operator có thể được cài trong namespace riêng nhưng có **ClusterRoleBinding** cho phép đọc/ghi tài nguyên trên mọi namespace. **Namespace cài đặt không tạo ra ranh giới quyền tuyệt đối.**

### 2.2. Nhận biết quyền có sức ảnh hưởng lớn

| Quyền hoặc hành vi | Vì sao phải đánh giá kỹ |
| --- | --- |
| `cluster-admin` hoặc `apiGroups/resources/verbs: ["*"]` | Có thể thao tác trên phạm vi rất rộng, kể cả các tài nguyên không cần thiết |
| `get/list/watch secrets` trên nhiều namespace | Có nguy cơ đọc thông tin xác thực và khóa của workload khác |
| `create pods`, sửa Deployments/DaemonSets | Có thể chạy code trong container với ServiceAccount, volume hoặc runtime security context khác |
| `create/update clusterrolebindings`, RBAC `bind` hoặc `escalate` | Có thể thay đổi hoặc mở rộng quyền truy cập |
| `impersonate` | Có thể thực hiện request dưới danh tính khác trong phạm vi quyền được cấp |
| Sửa `validatingwebhookconfigurations` hoặc `mutatingwebhookconfigurations` | Có thể thay đổi chính sách admission của tài nguyên khác |
| Sửa CRD/APIService | Có thể ảnh hưởng hợp đồng API hoặc tuyến truy cập cluster-wide |
| Sửa Node, DaemonSet, Namespace hoặc NetworkPolicy | Có thể ảnh hưởng nhiều workload và ranh giới mạng |
| `privileged`, `hostPath`, `hostNetwork`, `hostPID` | Có thể mở rộng phạm vi tác động từ Pod lên Node hoặc hệ thống host |
| Cloud IAM role quyền rộng | Có thể thao tác tài nguyên ngoài cluster: storage, DNS, secrets, VM |

Không phải mọi quyền trên đều là lỗ hổng nếu Operator thật sự cần. Tuy nhiên, **quyền mạnh cần lý do, giới hạn blast radius và biện pháp kiểm soát tương ứng**. Hãy phân biệt quyền của controller, quyền của operand và quyền dùng khi cài đặt/nâng cấp.

### 2.3. RBAC namespace-scoped khi có thể

Ví dụ minh họa cho Operator chỉ quản lý tài nguyên trong `demo-ops`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sample-operator
  namespace: demo-ops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sample-operator
  namespace: demo-ops
rules:
  - apiGroups: ["sample.example.com"]
    resources: ["samples"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["sample.example.com"]
    resources: ["samples/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sample-operator
  namespace: demo-ops
subjects:
  - kind: ServiceAccount
    name: sample-operator
    namespace: demo-ops
roleRef:
  kind: Role
  name: sample-operator
  apiGroup: rbac.authorization.k8s.io
```

Đây chỉ là **mẫu minh họa ranh giới quyền**, không phải manifest cài được một Operator thật. Controller thực tế có thể cần thêm `delete`, Event, finalizer hoặc resource khác. Mục tiêu là **chứng minh nhu cầu trước khi mở rộng quyền**, đồng thời giữ quyền ghi `/status` tách biệt khỏi quyền sửa `spec`.

Một ClusterRole cũng có thể được ràng buộc bằng **RoleBinding trong một namespace** nếu resource có scope phù hợp. Khi cần watch toàn cluster, phải cân nhắc rằng ClusterRoleBinding làm tăng blast radius đáng kể.

### 2.4. Quyền thực tế còn gồm Pod Security và mạng

Ngay cả khi RBAC hẹp, image Operator có thể:

- Chạy với root, Linux capabilities dư thừa hoặc filesystem có thể ghi tùy ý.
- Mount `hostPath` hoặc truy cập socket container runtime trên Node.
- Sử dụng token ServiceAccount từ projected volume hoặc credential qua Secret.
- Kết nối tới Internet, metadata service, API cloud hoặc các namespace khác do NetworkPolicy chưa hạn chế.

Xem `securityContext`, `automountServiceAccountToken`, `volumes`, `hostNetwork`, `hostPID`, `tolerations` và các NetworkPolicy. Không mặc định một Pod chạy non-root là an toàn nếu vẫn có quyền ghi tài nguyên cluster-wide.

## 3. Kiểm kê quyền bằng lệnh chỉ đọc

Giả sử Operator tên `sample-operator` được cài trong namespace `demo-ops`. Thay bằng tên thực và **chỉ đọc ở cluster được cấp phép**.

### 3.1. Tìm controller và ServiceAccount

```bash
kubectl config current-context
kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide

kubectl get deployment sample-operator -n demo-ops -o yaml

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl get serviceaccounts -n demo-ops
```

Nếu `serviceAccountName` bỏ trống, Pod thường dùng ServiceAccount `default` của namespace. Cần kiểm tra Pod spec thực tế vì admission/mutation có thể làm kết quả khác template gốc.

Đừng in toàn bộ giá trị Secret, ServiceAccount token hoặc biến môi trường có chứa credential trong báo cáo.

### 3.2. Lần ngược từ binding tới quyền

```bash
# Liệt kê binding, sau đó chọn tên liên quan để describe chi tiết
kubectl get rolebindings -n demo-ops
kubectl get clusterrolebindings

kubectl describe rolebinding <rolebinding-name> -n demo-ops
kubectl describe clusterrolebinding <clusterrolebinding-name>

kubectl describe role <role-name> -n demo-ops
kubectl describe clusterrole <clusterrole-name>
```

Một ServiceAccount có thể được liên kết thông qua **nhiều binding ở nhiều namespace**; chỉ nhìn `rolebindings -n demo-ops` là chưa đủ. Nếu RBAC cho phép, kiểm tra binding liên quan ở những namespace Operator quản lý:

```bash
kubectl get rolebindings -A
```

Với operator đã xác định, lập bảng:

| Danh tính | Binding | Role/ClusterRole | Verbs | API resource và scope | Được giải thích? |
| --- | --- | --- | --- | --- | --- |
| `system:serviceaccount:demo-ops:sample-operator` | RoleBinding trong `demo-ops` | `sample-operator` | `get/list/watch/patch` | CR + Deployment trong `demo-ops` | Có |
| Cùng ServiceAccount | ClusterRoleBinding bất kỳ | ClusterRole rộng | `*` | Tất cả namespace/cluster | **Chưa** |

Bảng trên là ví dụ đánh giá, **không phải kết quả từ cluster thật**.

Một lệnh như `kubectl auth can-i --as=system:serviceaccount:...` có thể giúp xác minh quyền theo danh tính mục tiêu **chỉ khi người vận hành được cấp quyền impersonate**. Nếu bị `Forbidden`, đó là giới hạn quyền hợp lệ; không tự nâng quyền để hoàn tất đánh giá.

### 3.3. Kiểm tra cấu hình Pod có ảnh hưởng Node và secrets

```bash
kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{" SA\n"}{.spec.template.spec.hostNetwork}{" hostNetwork\n"}{.spec.template.spec.hostPID}{" hostPID\n"}'

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" image="}{.image}{"\n"}{end}'
```

Đọc manifest Pod template để đánh giá `securityContext`, `volumes`, `envFrom`, `imagePullPolicy`, probes và resources. Nếu công cụ hiển thị giá trị nhạy cảm trong env, phải che trước khi lưu/chia sẻ.

**Không suy đoán** một ServiceAccount chỉ có token khi có Secret kiểu `kubernetes.io/service-account-token`. Nhiều cluster hiện đại dùng **projected, time-bound ServiceAccount tokens**, và thông tin này không xuất hiện như một Secret token lâu dài.

## 4. CRD, webhook và tác động API toàn cluster

Một Operator đặt tại namespace riêng vẫn có thể cài CRD ở phạm vi **cluster**. CRD quyết định những kiểu dữ liệu CR có thể được lưu, cách schema validate, default, convert và các subresource `/status` hoặc `/scale`.

### 4.1. Các câu hỏi về CRD trước khi cài

- CRD tên `plural.group` có trùng tài nguyên đã cài không?
- Group và các versions nào đang `served`, version nào `storage`?
- Schema có chặt chẽ, có giữ unknown fields hay mở rộng tùy ý không?
- Dữ liệu CR có chứa Secret hoặc thông tin nhạy cảm không?
- CR có `finalizer` và phụ thuộc bên ngoài không?
- Operator có thay CRD không cần phê duyệt khi tự cập nhật?
- Nếu xóa Operator, CR và CRD còn hay mất? Ai chịu trách nhiệm cleanup?

```bash
kubectl get crds
kubectl get crd <crd-name> -o yaml

kubectl get crd <crd-name> \
  -o jsonpath='{.spec.group}{"\n"}{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'

kubectl get crd <crd-name> \
  -o jsonpath='{.status.storedVersions}{"\n"}'
```

**Xóa CRD có thể xóa tất cả CR thuộc kiểu đó** khi quá trình xóa hoàn tất. Do đó, rollback hoặc gỡ Operator không bao giờ được mặc định bao gồm `kubectl delete crd`.

### 4.2. Admission webhook: điểm lỗi trên đường ghi API

Operator có thể cài **ValidatingWebhookConfiguration** hoặc **MutatingWebhookConfiguration**. Khi webhook match một request API, kube-apiserver có thể gọi Service hoặc URL của webhook trước khi chấp nhận request.

```mermaid
flowchart LR
    C["kubectl / controller request"] --> A["kube-apiserver"]
    A --> M{"Webhook match<br/>resource / operation?"}
    M -- "Có" --> W["Service webhook<br/>DNS / TLS / Endpoints / Pod"]
    W --> R{"Trả lời kịp và hợp lệ?"}
    R -- "Có" --> S["Tiếp tục admission<br/>và xử lý request"]
    R -- "Không" --> P["failurePolicy và timeout<br/>quyết định hệ quả"]
    M -- "Không" --> S
```

Kiểm tra:

| Trường | Điều cần hiểu |
| --- | --- |
| `rules` | Các resource, operations, API groups/versions nào bị match |
| `namespaceSelector` / `objectSelector` | Webhook có tác động mọi namespace/đối tượng hay chỉ phạm vi hẹp |
| `failurePolicy` | `Fail` có thể chặn request khi webhook lỗi; `Ignore` có thể cho qua nhưng bỏ qua kiểm tra tương ứng |
| `timeoutSeconds` | Mức chờ tối đa mỗi lời gọi webhook; góp vào latency API |
| `clientConfig.service` hoặc `url` | Đích webhook, TLS, DNS, endpoint phụ thuộc |
| `sideEffects` | Hợp đồng hành vi và dry-run compatibility |
| `matchPolicy` / `matchConditions` nếu có | Cách match request theo API/version và điều kiện |

Webhook có `failurePolicy: Fail` có thể trở thành **điểm lỗi làm gián đoạn các request match** nếu Service webhook mất Ready endpoints, TLS certificate hết hạn hoặc mạng từ API server không tới được webhook. Webhook `Ignore` làm tăng khả năng nhận request trong sự cố nhưng giảm bảo vệ validation/mutation; phải xác định ý nghĩa chính sách, không chuyển sang Ignore như giải pháp mặc định.

```bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations

kubectl describe validatingwebhookconfiguration <name>
kubectl describe mutatingwebhookconfiguration <name>
```

Hãy xem webhook nào thật sự thuộc Operator, tên Service/namespace và backend Deployment/Pod/PDB tương ứng. Không quy một webhook theo tên gần giống là của Operator khi chưa đối chiếu owner/manifest cài đặt.

### 4.3. Conversion webhook và vòng đời của CRD

Một CRD có nhiều API versions có thể dùng conversion webhook để đổi hình dạng dữ liệu khi client đọc/ghi version khác với storage version. Lỗi conversion webhook có thể làm **GET/LIST/WATCH/UPDATE CR liên quan gặp lỗi**, kể cả khi controller của Operator đã dừng từ trước.

Kiểm tra:

```bash
kubectl get crd <crd-name> \
  -o jsonpath='{.spec.conversion.strategy}{"\n"}'

kubectl get crd <crd-name> -o yaml
```

Nếu `spec.conversion.strategy: Webhook`, cần lập rõ dependency tới Service webhook, chứng chỉ, CA bundle, DNS, readiness và sự tương thích của các phiên bản. **Không gỡ webhook Service hoặc controller phục vụ conversion trước khi biết API không còn phụ thuộc nó**.

### 4.4. APIService và API aggregation

Một số gói mở rộng đăng ký `APIService` để phục vụ aggregated API. Đây là cơ chế khác CRD, có backend Service và condition `Available` riêng:

```bash
kubectl get apiservices
kubectl describe apiservice <apiservice-name>
```

Chỉ đánh giá `APIService` nếu gói Operator thực sự triển khai nó; không phải Operator nào cũng có thành phần này. Aggregated API backend lỗi có thể ảnh hưởng các resource do APIService đó cung cấp, cần phân biệt với lỗi CRD.

## 5. Kiểm kê phụ thuộc: điều gì xảy ra khi từng mắt xích hỏng?

Operator thường là hệ thống phân tán thu nhỏ: controller, webhook, API, volume, registry và dịch vụ bên ngoài tương tác với nhau.

| Phụ thuộc | Cần xác minh | Failure mode |
| --- | --- | --- |
| Kubernetes API server, watch và RBAC | QPS, lỗi 429/403, retry/backoff, watch relist | Reconcile đình trệ hoặc gây thêm tải API |
| CRD và schema/conversion | Versions, storage, conversion endpoint | Client không đọc/ghi CR được |
| Admission webhook | HA, readiness, timeout, failurePolicy, TLS | API mutate/create/update bị chặn hoặc validation bị bỏ qua |
| DNS/Service/EndpointSlice/CNI | API server kết nối được tới webhook? Pod đi được tới cloud API? | Timeout, TLS lỗi, request API thất bại |
| Certificate management/CA | Issuer, rotation, thời hạn, bootstrap | Webhook/manager TLS hết hạn, mất khả dụng |
| Image registry và provenance | Mirror, digest, khả năng pull, credentials | Operator/operand không khởi động khi thay Pod |
| CSI/PV/StorageClass | Zone, attach/detach, topology, snapshot | Stateful operand kẹt Pending hoặc mất quorum |
| Cloud API/IAM | Permission, quota, rate limit, sự cố vùng | Không tạo LB, volume, DNS, node hoặc backup |
| Secret/KMS/credential rotation | Ai phát hành, TTL, quyền đọc, thu hồi | Không kết nối được phụ thuộc hoặc lộ bí mật |
| Cert/controller/Operator khác | Thứ tự cài đặt, API versions | Đặt hoặc nâng Operator A có thể làm Operator B ngừng hoạt động |
| Metrics/logging/tracing | Lỗi và queue metrics có sẵn không? | Không phát hiện kịp reconcile lỗi hoặc lag |
| HPA/node provisioning | Headroom CPU/RAM, Pod slots, topology | Operator hoặc operand không schedule lại được |

### 5.1. Lập sơ đồ “phụ thuộc tới hạn”

```mermaid
flowchart TD
    K["kube-apiserver"] --> AW["Admission webhook<br/>Fail / timeout"]
    K --> CW["CRD conversion webhook"]
    AW --> S["Webhook Service/EndpointSlice"]
    CW --> S
    S --> P["Controller / webhook Pod"]
    P --> CERT["Chứng chỉ / CA rotation"]
    P --> REG["Registry / image pull"]
    P --> DNS["DNS / CNI / NetworkPolicy"]
    P --> IAM["Cloud IAM / API"]
    P --> ST["Operand storage / CSI"]
```

Với mỗi mũi tên, hỏi: **nếu thành phần đích mất 30 phút, hành động Kubernetes nào bị chặn?** Mất dashboard monitoring không giống mất conversion webhook trong API path. Mất controller có thể chặn scale/repair nhưng không làm Pod cũ dừng; mất admission webhook Fail có thể chặn ngay việc tạo Pod hoặc Deployment trên phạm vi match.

### 5.2. Sự phụ thuộc vòng tròn nguy hiểm

Ví dụ giả định:

- Operator A cung cấp certificate/webhook TLS cho Operator B.
- Operator B quản lý workload giúp Operator A khởi động, hoặc chứa một phần networking mà webhook A cần.
- Khi nâng cấp B, webhook A mất endpoints và chặn Pod CREATE cần thiết để khôi phục B.

Đây là **bootstrap/deadlock dependency**. Cần phân tách thành phần nền cốt lõi, cung cấp đường phục hồi độc lập hoặc xác nhận cơ chế failover/restore. Thiết kế HA không chỉ đếm replica; phải xem **chuỗi phụ thuộc khi mọi thành phần cần khởi động lại**.

## 6. Đánh giá chuỗi cung ứng và mức tin cậy

Một Operator bên thứ ba chạy code trong cluster, thường có thông tin xác thực API. Vì vậy không nên chỉ dựa vào danh tiếng dự án hoặc một lượt `helm install` thành công.

### Các bằng chứng nên có

| Nhóm | Câu hỏi kiểm tra |
| --- | --- |
| Nguồn phát hành | Dự án/nhà cung cấp có kênh phát hành chính thức, lịch sử duy trì và chính sách hỗ trợ? |
| Hình ảnh container | Image có được pin bằng digest, chữ ký/attestation được kiểm chứng theo quy trình của tổ chức? |
| SBOM và lỗ hổng | Có danh mục thành phần, quy trình xử lý CVE và thời gian khắc phục rõ ràng? |
| Artifact triển khai | Helm chart/manifests/operator bundle có nguồn đáng tin cậy và phiên bản cố định? |
| License & compliance | Giấy phép code, phụ thuộc và chính sách sử dụng phù hợp với tổ chức? |
| Telemetry & dữ liệu | Có gửi dữ liệu/metadata ra ngoài cluster? Thu thập log/diagnostic gì? |
| Security disclosure | Có quy trình báo cáo lỗ hổng, ký phát hành và thông báo thay đổi quyền? |
| Phản ứng sự cố | Khi Operator bị lỗi hoặc bị xâm nhập, có cách vô hiệu hóa và thu hồi credential không? |

**Image tag không phải định danh bất biến tuyệt đối.** Một tag có thể được publish lại; lưu digest/artifact nguồn và quy trình xác thực để bảo đảm môi trường thử nghiệm và production sử dụng cùng bản build.

Một image được ký không tự chứng minh an toàn. Cần kiểm tra đúng identity của publisher, chính sách ký, nội dung artifact, cập nhật bảo mật và RBAC runtime.

### Kiểm tra quyền thay đổi giữa các bản release

Khi nâng Operator, so manifest trước/sau về:

- Thêm ClusterRole/ClusterRoleBinding hoặc tăng verbs/resources.
- Thêm webhook hoặc mở rộng `rules`, `namespaceSelector`.
- Chuyển image, registry, entrypoint, `securityContext` hoặc volume mount.
- Bổ sung CRD group/version, conversion webhook và `storedVersions`.
- Thêm quyền cloud IAM hoặc Secrets.
- Thay finalizer, cleanup, ownership và chính sách backup.

**Release notes “minor” không chứng minh quyền và hợp đồng dữ liệu không đổi.** Thay đổi RBAC hoặc webhook match scope cần được duyệt như thay đổi bảo mật, dù số phiên bản tăng ít.

## 7. Tính tương thích: không chỉ nâng phiên bản image Operator

Operator có nhiều lớp version:

| Lớp | Ví dụ biến thay đổi | Tác động |
| --- | --- | --- |
| Kubernetes cluster | API removal, validation, admission, CSI/CNI behavior | Controller/client có thể dùng API bị xóa hoặc khác ngữ nghĩa |
| Operator/controller | Logic reconcile, flags, dependencies | Thay đổi cách tạo/điều chỉnh operand |
| CRD/API version | `served`, `storage`, OpenAPI schema, conversion | Client cũ và dữ liệu CR cũ có thể không tương thích |
| Custom Resource spec | Field, default, required/enum, semantic | Manifest GitOps cũ có thể bị reject hoặc hiểu khác |
| Operand software | Database engine, broker, CRD-backed software | Data format hoặc quorum có thể cần migration |
| Webhook/certificate | API versions, TLS và backend endpoint | Admission/conversion có thể lỗi khi thay phiên bản |
| Helm/OLM/GitOps tooling | Cách quản lý CRD, subscription, plan và ownership | Install/upgrade/uninstall có thể khác nhau |

Đọc **support matrix chính thức của nhà cung cấp** cho tập phiên bản **Kubernetes × Operator × operand**, không dùng suy luận “Operator mới nhất sẽ hỗ trợ mọi Kubernetes”. Nếu version đang chạy đã hết hỗ trợ, cần đánh giá đường nâng theo từng bước chứ không nhảy tùy tiện.

### 7.1. CRD version và data migration

Một CRD có thể phục vụ nhiều version nhưng chỉ chọn một **storage version** tại một thời điểm. Khi chuyển storage version, dữ liệu CR đã lưu trước đó không nhất thiết tự được rewrite ngay. `status.storedVersions` giúp nhận biết những version đã từng lưu.

Các rủi ro:

1. Controller mới chỉ hiểu schema mới nhưng CR cũ vẫn dùng field/semantics cũ.
2. Conversion webhook phiên bản cũ bị gỡ quá sớm, khiến dữ liệu CR không đọc được.
3. Schema mới bắt buộc trường chưa có trong object cũ.
4. Đổi default làm thay đổi hành vi với CR không khai báo rõ giá trị.
5. Migration thay format dữ liệu của operand và không thể rollback bằng cách đổi image.

**Không sửa thủ công `status.storedVersions` hoặc tắt conversion webhook để “ép upgrade thành công”**. Cần kế hoạch chuyển đổi, đọc lại dữ liệu và backup theo tài liệu phiên bản.

### 7.2. Helm, OLM và GitOps có hành vi khác nhau

- Với **Helm**, CRD đặt trong thư mục `crds/` có cơ chế quản lý đặc biệt: thường được cài khi chưa có, nhưng Helm không tự nâng cấp/xóa những CRD đó trong vòng đời chart theo cách tương tự template thông thường. Cần xem chart thực tế và quy trình CRD upgrade do vendor cung cấp.
- Với **Operator Lifecycle Manager (OLM)**, gói Operator có thể dùng CatalogSource, Subscription, InstallPlan hoặc ClusterServiceVersion tùy môi trường. Phải xem upgrade channel, approval policy, dependency resolution và trạng thái chuyển version; **không mặc định** tất cả Operator dùng OLM.
- Với **GitOps**, áp dụng thứ tự CRD → CR → controller/webhook phải theo khả năng tương thích và dependency thực tế. Nếu CRD có conversion webhook mới, đôi khi cần dựng backend webhook tương thích **trước** khi chuyển CRD sang cấu hình phụ thuộc vào webhook đó.

Không có một thứ tự apply cố định phù hợp mọi Operator. Trình tự được chấp nhận phải dựa vào **đường nâng cấp do nhà cung cấp kiểm thử**, có kế hoạch xử lý cả trạng thái API và dữ liệu operand.

## 8. Nâng cấp an toàn theo pha

```mermaid
flowchart TD
    A["1. Inventory + risk review"] --> B["2. Backup / export CR và dữ liệu"]
    B --> C["3. Thử upgrade trên staging<br/>với object/dữ liệu tương tự"]
    C --> D{"Đạt tương thích,<br/>reconcile và SLO?"}
    D -- "Không" --> H["Dừng / sửa blocker"]
    D -- "Có" --> E["4. Đóng băng thay đổi xung đột<br/>và chuẩn bị rollback"]
    E --> F["5. Nâng theo thứ tự vendor<br/>webhook / CRD / controller / operand"]
    F --> G["6. Kiểm tra API, status, logs,<br/>workload, storage và traffic"]
    G --> I{"Đạt tiêu chí?"}
    I -- "Không" --> J["Pause, đánh giá restore/<br/>rollback theo khả năng dữ liệu"]
    I -- "Có" --> K["7. Mở rộng rollout và giám sát"]
```

### 8.1. Pha 1 — Thu thập trạng thái hiện tại

Ghi lại:

- Cluster Kubernetes version, Node/pool architecture, admission/Pod Security policy.
- Phiên bản controller image **digest**, chart/bundle, flags, replicas, resources, PDB, ServiceAccount.
- CRD tên/group, `served/storage` versions, `storedVersions`, số lượng CR và loại dữ liệu nhạy cảm.
- RBAC, webhook configuration, endpoint Service và certificate lifecycle.
- Phiên bản operand và trạng thái ứng dụng/dữ liệu thực tế.
- Dependency map, metric/error rate và thời gian reconcile baseline.

Không dùng `kubectl get secrets -o yaml` để đưa thẳng credential vào tài liệu baseline.

### 8.2. Pha 2 — Phương án backup và restore được thử nghiệm

Backup **CR và configuration** chưa chắc đủ với hệ thống có dữ liệu ngoài Kubernetes:

- Snapshot/backup dữ liệu operand (database/PV) với cơ chế nhất quán phù hợp.
- Export versioned manifests CRD/CR và policy từ hệ thống quản lý cấu hình; bảo vệ dữ liệu nhạy cảm.
- Ghi cấu hình conversion/webhook và chứng chỉ nếu cần cho quá trình khôi phục.
- Kiểm tra backup có thể **restore vào môi trường thử nghiệm** với version tương thích, không chỉ tạo được file.
- Xác định RPO/RTO và ai ra quyết định dừng/khôi phục.

Etcd snapshot là hoạt động control-plane có quyền cao; không coi nó là cách backup nghiệp vụ mặc định dành cho mọi người dùng. Trên managed cluster thường phải dùng cơ chế backup được nhà cung cấp/tổ chức hỗ trợ.

### 8.3. Pha 3 — Staging và canary

Trong môi trường thử nghiệm:

1. Cài đúng artifact được pin, trùng digest/values với phương án production.
2. Tạo CR với các schema/version hiện đang tồn tại ở production, kể cả edge cases.
3. Thực hiện update spec, scale, delete, rotation cert và tình huống phụ thuộc lỗi có kiểm soát.
4. Kiểm tra controller reconcile idempotent và không xóa dữ liệu ngoài dự kiến.
5. Kiểm tra migration/rollback nếu có; khôi phục bản backup trên staging.
6. Đánh giá PDB, topology, resource headroom và security policy.

Nếu CRD là cluster-scoped, một “canary trong namespace production” vẫn có thể tác động **toàn cluster**. Muốn canary thực sự cô lập thường cần **cluster staging riêng**, hoặc một cơ chế version/feature gate được nhà cung cấp hỗ trợ mà không thay đổi API chung ngoài phạm vi kiểm soát.

### 8.4. Pha 4 — Nâng cấp và xác minh từng cổng

| Gate | Bằng chứng cần có |
| --- | --- |
| Trước khi nâng | SLO bình thường, quorum/dữ liệu ổn định, backup được thử |
| Sau chuẩn bị webhook/certs | Backend Ready, TLS/CA hợp lệ, API call match webhook không lỗi |
| Sau CRD/schema update | CRD `Established=True`, API discovery, CR cũ đọc được, conversion hoạt động |
| Sau controller update | Pod Ready, leader election ổn, reconcile error/queue không tăng bền vững |
| Sau operand migration | Quorum/replication, PVC, data check, backup và traffic đạt tiêu chí |
| Trước mở rộng rollout | Không còn lỗi API 5xx/429 bất thường, webhook latency và workload Ready đáp ứng SLO |

Không tiếp tục sang bước mới chỉ vì một Job cài đặt có status `Succeeded`. Phải kiểm chứng **hành vi API và ứng dụng**.

### 8.5. Rollback không luôn bằng `helm rollback`

Một số thay đổi có thể rollback image/controller tương đối dễ; các thay đổi sau **có thể không đảo ngược tự động**:

- Schema CRD hoặc stored version đã chuyển.
- Conversion webhook mới tạo dữ liệu không tương thích controller cũ.
- Database/operand đã nâng data format.
- PVC/PV hoặc object ngoài Kubernetes đã bị xóa/tạo theo trạng thái mới.
- Finalizer/owner reference và credential được rotate.
- Webhook failurePolicy/rules hoặc RBAC đã đổi.

Kế hoạch phải phân biệt: **rollback code**, **rollback CRD/API contract**, **rollback dữ liệu** và **khôi phục dịch vụ**. Nếu dữ liệu không thể downgrade, hướng phục hồi có thể là restore từ backup hoặc tiếp tục upgrade lên bản sửa lỗi, tùy runbook.

## 9. Khả dụng của Operator và ảnh hưởng tới workload

### 9.1. Một replica controller có đủ không?

Không có đáp án chung. Một Operator đơn replica có thể chạy ổn cho workload ít thay đổi, nhưng khi Pod chết sẽ có khoảng trống reconcile. Nếu controller hỗ trợ nhiều replica, cần bảo đảm leader election/concurrency và idempotency đúng. **Tăng replicas mà không hỗ trợ leader election** có thể gây ghi trùng hoặc cạnh tranh tài nguyên.

Kiểm tra:

- Readiness/liveness/startup probes có phản ánh khả năng xử lý của controller?
- Có PDB, topology spread, requests/limits và capacity dự phòng?
- Có leader election và graceful shutdown khi chuyển leader?
- Workqueue backlog/latency, reconcile retry/error và thời gian phục hồi sau restart?
- Khi controller tạm dừng, operand có tiếp tục phục vụ không? Ai xử lý thất bại bảo trì/backup/certificate rotation?

### 9.2. Nếu webhook cùng Pod với controller

Một số Operator gộp controller và webhook trong cùng Pod. Khi nâng controller hoặc drain Node, webhook có thể mất Ready endpoint. Nếu webhook match các request quan trọng với `failurePolicy: Fail`, nâng cấp Operator có thể gây lỗi API cho workload khác.

Cần cân nhắc:

- Replicas và phân bố Node/zone của webhook.
- PDB và rollout maxUnavailable/maxSurge của chính Operator/webhook.
- Readiness endpoint của Service webhook, certificate validity/rotation.
- APIServer-to-webhook networking thực tế, không chỉ Pod-to-Pod.
- Thời gian timeout và mô hình failurePolicy theo mức bảo vệ cần thiết.

Một webhook có hai Pod nhưng cả hai đặt cùng Node hoặc cùng zone vẫn có chung failure domain. Kế hoạch node rotation cần tính cả Pod Operator, webhook và operand.

### 9.3. Các SLI quan sát tối thiểu

| SLI | Ý nghĩa |
| --- | --- |
| Controller `Ready` và restart count | Tiến trình còn hoạt động và có dấu hiệu crash loop không? |
| Reconcile success/error rate | Có liên tục thất bại khi đồng bộ CR không? |
| Workqueue depth, queue wait và retry | Có backlog tích tụ? |
| `observedGeneration` so với `metadata.generation` | CR status đã phản ánh spec mới chưa? |
| CR conditions `Ready/Progressing/Degraded` | Operand có được báo cáo chính xác không? |
| Admission/conversion webhook request errors/latency | API path có bị chặn hoặc chậm không? |
| API rate/errors/429 do controller gây ra | Operator có tạo tải quá lớn lên kube-apiserver? |
| Backup/restore, cert expiry, PV/DB health | Các phụ thuộc quan trọng có còn an toàn? |
| Client-facing error/latency | Người dùng có thực sự được phục vụ? |

Không phải mọi Operator công bố đầy đủ metrics hoặc status conditions. Thiếu metrics không tự chứng minh lỗi, nhưng làm tăng rủi ro vận hành và cần được phản ánh trong điểm đánh giá.

## 10. Ma trận rủi ro để ra quyết định

Không nên dùng một nhãn “đã qua security review” nếu chưa biết bằng chứng. Có thể chấm từng chiều theo mức độ **rủi ro tồn dư**:

| Điểm | Diễn giải |
| ---: | --- |
| 0 | Rủi ro thấp; có bằng chứng và kiểm soát đã thử nghiệm |
| 1 | Rủi ro chấp nhận được, còn hạn chế nhỏ có chủ sở hữu |
| 2 | Rủi ro cao, phải có biện pháp giảm rủi ro trước production |
| 3 | Chưa kiểm chứng hoặc nguy cơ nghiêm trọng; không được phê duyệt mặc định |

Ví dụ bảng trọng số cho review nội bộ (chỉ là **gợi ý**, phải hiệu chỉnh theo tổ chức):

| Chiều đánh giá | Trọng số | Bằng chứng tối thiểu |
| --- | ---: | --- |
| RBAC, runtime security, supply chain | 30% | Role/Binding, SecurityContext, image provenance |
| Nâng cấp, versioning, rollback/data migration | 25% | Compatibility matrix, upgrade/restore test |
| Phụ thuộc và blast radius API | 20% | CRD, webhook, TLS, dependency graph |
| HA/khả dụng, headroom, quan sát | 15% | PDB, readiness, SLI, failure test |
| Duy trì, hỗ trợ, chính sách vận hành | 10% | Release cadence, support window, incident runbook |

Ví dụ một ứng viên nhận điểm rủi ro `2, 3, 2, 1, 1` theo thứ tự các chiều trên. Điểm tổng minh họa:

```text
0.30 × 2 + 0.25 × 3 + 0.20 × 2 + 0.15 × 1 + 0.10 × 1
= 2.00 / 3.00
```

Điểm số **không được dùng để làm mờ blocker nghiêm trọng**. Có thể xác định trước một số tiêu chí **NO-GO bắt buộc**:

- Không giải thích được nhu cầu `cluster-admin` hoặc quyền đọc toàn bộ Secret.
- Webhook `failurePolicy: Fail` ảnh hưởng diện rộng nhưng không có HA hoặc phương án khôi phục API path.
- Không có đường nâng cấp được hỗ trợ giữa Kubernetes/Operator/CRD/operand hiện tại.
- Có migration dữ liệu không thuận nghịch nhưng không có backup/restore đã kiểm chứng.
- Image/artifact không xác định nguồn hoặc nhà cung cấp không có chính sách xử lý lỗ hổng phù hợp.
- Operator cần quyền cloud IAM quá rộng, không thể giới hạn và không được phê duyệt.
- Không có người chịu trách nhiệm trực vận hành/can thiệp sự cố.

### GO, CONDITIONAL GO và NO-GO

| Quyết định | Điều kiện |
| --- | --- |
| **GO** | Không có blocker, evidence đầy đủ, rủi ro tồn dư nằm trong ngưỡng đã duyệt, có runbook và monitoring |
| **CONDITIONAL GO** | Chỉ thí điểm ở staging/cluster cô lập hoặc trong phạm vi hạn chế, có hạn chót giải quyết rủi ro và owner |
| **NO-GO** | Có blocker bảo mật, tương thích, dữ liệu hoặc dependency chưa được kiểm soát |

**Điểm rủi ro là công cụ ra quyết định, không phải chứng minh kỹ thuật tự thân.** Báo cáo phải giữ đường dẫn/bằng chứng cho từng đánh giá và nêu rõ ai chấp thuận rủi ro còn lại.

## 11. Bài thực hành chỉ đọc: audit một Operator đã cài

Bài lab này **không cài, nâng cấp, xóa CRD hoặc thay webhook/RBAC**. Chọn một Operator có sẵn trong cluster học tập hoặc được người quản trị cho phép quan sát. Trong lệnh minh họa, thay `demo-ops`, `sample-operator` và `<...>` bằng tên thực. Nếu không được phép xem tài nguyên cluster-scoped, ghi rõ khoảng trống bằng chứng và dừng phần kiểm tra cần quyền cao; không tự nâng quyền.

### 11.1. Xác định bản cài và ServiceAccount

```bash
kubectl config current-context

kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{.spec.replicas}{" replicas; serviceAccount="}{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl get deployment sample-operator -n demo-ops \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

kubectl describe deployment sample-operator -n demo-ops
```

Ghi: namespace, image tag/digest (ưu tiên digest), ServiceAccount, số replica và securityContext/probes/resources. **Không sao chép toàn bộ Pod env/log** vào báo cáo nếu có Secret hoặc credential.

### 11.2. Xác định quyền

```bash
kubectl get rolebindings -n demo-ops
kubectl get clusterrolebindings
kubectl get rolebindings -A

# Với các binding đã xác nhận tham chiếu đúng ServiceAccount
kubectl describe rolebinding <rolebinding-name> -n <namespace>
kubectl describe clusterrolebinding <clusterrolebinding-name>

# Với các Role/ClusterRole được binding tham chiếu
kubectl describe role <role-name> -n <namespace>
kubectl describe clusterrole <clusterrole-name>
```

Điền bảng:

| Resource/verb | Scope | Có thực sự cần? | Bằng chứng vendor | Phương án giảm phạm vi |
| --- | --- | --- | --- | --- |
| `get/list/watch` CR | Namespaced/all namespaces | Cần xác minh | Controller watch scope | Namespace watch limit |
| `create/patch` StatefulSet | Namespace operand | Có nếu quản lý DB | Reconcile contract | Role giới hạn namespace |
| `get secrets` | Namespace hay toàn cluster | Rủi ro cao | Chức năng TLS/credential | Thu hẹp namespace/secret ref |
| `*` trên `*` | Cluster | **Chưa chấp nhận** | Cần giải trình | RBAC cụ thể và kiểm thử |

Không kết luận “có ClusterRole thì chắc chắn nguy hiểm”; phải đọc **rules + binding + subjects + scope**. Tuy nhiên ClusterRoleBinding và các verbs quyền cao cần giải trình.

### 11.3. Kiểm kê CRD và webhook

```bash
kubectl get crds

# Chỉ inspect CRD đã xác nhận thuộc Operator
kubectl describe crd <crd-name>
kubectl get crd <crd-name> -o yaml

kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
```

Với webhook đã xác nhận thuộc Operator:

```bash
kubectl describe validatingwebhookconfiguration <webhook-config-name>

# Hoặc với MutatingWebhookConfiguration nếu đúng loại
kubectl describe mutatingwebhookconfiguration <webhook-config-name>
```

Xác định resource/operation bị match, `failurePolicy`, `timeoutSeconds`, destination Service, cert/CA, backend Pod và khả năng chịu mất một Node. Khi xem full YAML, tránh đưa `caBundle` hay dữ liệu nhạy cảm không cần thiết vào báo cáo; bản thân `caBundle` thường là chứng chỉ CA public, nhưng báo cáo chỉ cần mô tả cấu hình và tình trạng hợp lệ.

### 11.4. Kiểm tra tính sẵn sàng và phụ thuộc

```bash
kubectl get deployments -n demo-ops
kubectl get pods -n demo-ops -o wide
kubectl get services -n demo-ops
kubectl get endpointslices -n demo-ops
kubectl get pdb -n demo-ops

kubectl get events -n demo-ops \
  --sort-by=.metadata.creationTimestamp
```

Nếu Operator quản lý StatefulSet/PVC, xem workload và storage trong namespace operand (khi có quyền) thay vì chỉ Pod controller. Ghi lại quy trình backup, chứng chỉ, registry và cloud IAM qua tài liệu/metadata được phép truy cập, **không thử lấy khóa bí mật**.

### 11.5. Đánh giá nâng cấp ở mức tài liệu, không chạy upgrade

Dựa trên support matrix và release notes chính thức do vendor cung cấp, điền:

| Thành phần | Version hiện tại | Version đích | Tương thích đã kiểm thử? | Ghi chú |
| --- | --- | --- | --- | --- |
| Kubernetes | Điền thực tế | Kế hoạch cluster | Có/không/chưa rõ | API deprecation |
| Operator controller | Image/chart/bundle hiện tại | Release dự kiến | Có/không/chưa rõ | RBAC/webhook diff |
| CRD storage | `storage` + `storedVersions` | Schema đích | Có/không/chưa rõ | Conversion/migration |
| Operand | Engine/app version | Release đích | Có/không/chưa rõ | Data format/quorum |
| Dependency | certs/CSI/cloud API | Version đích | Có/không/chưa rõ | Ownership và fallback |

Không có support matrix đủ rõ thì **không tự kết luận “đang chạy được” là sẽ nâng được**.

### 11.6. Đưa quyết định cho ba tình huống giả định

**Tình huống A:** Operator xin `cluster-admin`, Pod chạy `privileged` và có `hostPath` tới filesystem Node; vendor không giải thích nhu cầu. Dù controller Ready, kết luận phù hợp là **NO-GO cho production** cho tới khi có lý do/giới hạn quyền, review bảo mật và thử nghiệm phù hợp.

**Tình huống B:** Operator có Role namespace-scoped, image pin digest và CRD ổn; nhưng conversion webhook `failurePolicy` theo thiết kế cần backend TLS, chỉ có một Pod không có PDB hoặc node spread. Đưa **CONDITIONAL GO** cho staging, ưu tiên kiểm thử mất backend, bổ sung HA và runbook trước production.

**Tình huống C:** Operator có quyền hợp lý, webhook HA, backup được kiểm tra; nhưng operand mới cần migration không thể đảo ngược và restore chưa từng thử. **NO-GO cho đợt upgrade** cho tới khi DR test đạt RPO/RTO, dù cài Operator hiện tại đang ổn.

### 11.7. Mẫu báo cáo đánh giá

| Mục | Ghi nhận cần có |
| --- | --- |
| Nhận diện | Operator, publisher, artifact digest, môi trường |
| Nhiệm vụ | Loại CRD/operand được quản lý, lợi ích kinh doanh |
| RBAC | ServiceAccount, Binding, quyền nhạy cảm, scope và giải trình |
| Pod Security / supply chain | Privileged/hostPath, image provenance, SBOM/CVE, IAM |
| API blast radius | CRD, webhook match, failurePolicy, conversion, APIService |
| Dependency graph | DNS/CNI/CSI, certs, cloud API, registry, external service |
| Upgrade path | Kubernetes/Operator/CRD/operand matrix, dữ liệu và migration |
| Backup & rollback | Restore test, RPO/RTO, giới hạn rollback |
| HA và quan sát | Replicas, PDB/spread, readiness, error/latency/reconcile metrics |
| Blockers và owner | Bằng chứng, kế hoạch giảm rủi ro, người chịu trách nhiệm |
| Quyết định | GO / CONDITIONAL GO / NO-GO và phạm vi áp dụng |

Dữ liệu nhạy cảm như token, credential, private key, nội dung Secret và dữ liệu khách hàng phải được bảo vệ; chỉ đưa thông tin tối thiểu cần thiết vào biên bản đánh giá.

## 12. Troubleshooting sau khi cài Operator

| Triệu chứng | Giả thuyết | Bước kiểm tra |
| --- | --- | --- |
| CR được tạo nhưng `status.observedGeneration` không cập nhật | Controller không watch, lỗi RBAC, queue/reconcile thất bại | Deployment/Pod logs, Role, events, CR status |
| Operator `CrashLoopBackOff` | Config/cert/secret thiếu, runtime error, image | `kubectl describe pod`, logs `--previous` |
| CRD `Established=False` | Schema/tên group xung đột hoặc manifest không hợp lệ | CRD conditions, validation errors |
| API create/update timeout trên resource nhất định | Admission webhook `Fail` không có endpoint, TLS, network | Webhook rules, Service/EndpointSlice, API logs |
| CR GET/LIST lỗi sau upgrade | Conversion webhook hoặc stored version không tương thích | CRD conversion, webhook readiness, version matrix |
| Operator Ready nhưng operand không Ready | Scheduling/PVC/CNI/image/quorum/ứng dụng | Operand Pods, Events, StatefulSet status, storage |
| Operator chỉ xử lý một namespace | Watch scope/config hoặc RBAC không bao phủ namespace khác | Operator flags, bindings, controller logs |
| Workqueue/retries tăng | API throttling, dependency lỗi, reconcile non-idempotent | Metrics, logs, API 429, credential expiry |
| Uninstall bị kẹt | Finalizer/cleanup chưa xong | CR finalizers, controller health, external resources |
| Nâng xong nhưng không rollback được dữ liệu | Operand format/CRD storage migration | Backup, restore runbook, compatibility matrix |

Một số lệnh chẩn đoán mẫu, **không gây thay đổi**:

```bash
kubectl describe deployment sample-operator -n demo-ops

kubectl get pods -n demo-ops -o wide
kubectl get events -n demo-ops \
  --sort-by=.metadata.creationTimestamp

# Chọn Pod/container thực tế; log có thể chứa dữ liệu nhạy cảm
kubectl logs <operator-pod> -n demo-ops \
  -c <container-name> --tail=100 --timestamps=true

kubectl get crd <crd-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{"\n"}{end}'
```

Nếu controller logs có credential hoặc thông tin khách hàng, không chia sẻ raw logs. Đối với CR có finalizer, đừng gỡ finalizer để “mở khóa” khi chưa kiểm tra cleanup, nhất là nếu Operator quản lý storage hay tài nguyên cloud bên ngoài.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Operator chỉ chạy trong namespace riêng nên quyền bị giới hạn ở đó” | ClusterRoleBinding, CRD, webhook và cloud IAM có thể tạo ảnh hưởng toàn cluster |
| “RBAC `get secrets` chỉ đọc nên không nguy hiểm” | Đọc bí mật có thể dẫn đến chiếm quyền, truy cập dữ liệu và mở rộng phạm vi tấn công |
| “CRD chỉ là schema, đổi/xóa thoải mái” | CRD là API contract và chứa dữ liệu CR trên cluster; xóa có thể phá hủy CR |
| “Controller Ready là mọi operand đã khỏe” | Phải kiểm tra CR conditions, Pod, PV, Service và ứng dụng |
| “Có PDB là webhook không bao giờ down” | PDB chủ yếu bảo vệ gián đoạn tự nguyện, không chống mất Node/zone hoặc crash |
| “Webhook `Ignore` luôn an toàn hơn `Fail`” | Ignore có thể bỏ qua chính sách validation/bảo vệ quan trọng |
| “Operator mới nhất sẽ tương thích Kubernetes hiện tại” | Phải kiểm tra support matrix của từng phiên bản |
| “Rollback image sẽ rollback CRD và dữ liệu” | Migration/schema/storage/operand data có thể không đảo ngược |
| “Helm tự động upgrade/delete mọi CRD cùng chart” | CRD trong `crds/` có vòng đời đặc biệt; phải kiểm tra chart và tài liệu |
| “Có nhiều replica controller là HA” | Cần leader election/concurrency an toàn, trải Node và phụ thuộc webhook |
| “Một Pod webhook đủ nếu có auto restart” | Trong thời gian phục hồi, request API match webhook có thể bị chặn |
| “Không có metrics nghĩa Operator không có lỗi” | Thiếu quan sát làm tăng rủi ro; cần logs/conditions và test đầy đủ |
| “Xóa finalizer là sửa được uninstall” | Có thể bỏ dở cleanup, rò rỉ resource cloud hoặc mất tính nhất quán dữ liệu |
| “Đổi sang `cluster-admin` sẽ giải quyết mọi lỗi RBAC” | Tăng blast radius và che vấn đề quyền thiếu cụ thể; cần sửa tối thiểu |

## 14. Checklist phê duyệt trước production

| Câu hỏi | PASS khi |
| --- | --- |
| Nguồn cung cấp đáng tin cậy? | Artifact có provenance, policy security, cách xử lý CVE và owner rõ |
| Cần những RBAC nào? | ServiceAccount, rules, bindings, scope được giải thích; không có quyền dư thừa chưa duyệt |
| Pod có quyền host/secret/cloud gì? | SecurityContext/IAM/NetworkPolicy được giới hạn và thử nghiệm |
| Có CRD/webhook/APIService nào? | Tác động cluster-wide, TLS và failure behavior đã được lập bản đồ |
| Có tương thích phiên bản không? | Support matrix Kubernetes–Operator–CRD–operand và dependency rõ |
| Upgrade có chạy được trên staging? | Migration, reconciliation, webhook và operand pass |
| Backup và restore có thật sự dùng được? | Restore test đạt RPO/RTO, giới hạn rollback được ghi nhận |
| Có đủ HA và headroom? | Operator/webhook/operand readiness, PDB, topology và capacity hợp lý |
| Có kiểm tra sự cố phụ thuộc? | Webhook down, cert expiry, API 429, Node loss và registry outage được đánh giá |
| Có thể quan sát và xử lý sự cố? | Metrics/log/status/events, runbook, alert, owner trực |
| Có kế hoạch dừng và gỡ cài đặt? | Không vô tình xóa CRD/CR/volume, cleanup/finalizer được hiểu rõ |

**Tóm lược:** Đánh giá Operator bên thứ ba là đánh giá một **tác nhân có quyền tự động điều chỉnh cluster**, không chỉ một gói YAML. Phải cùng lúc xét **RBAC và runtime security**, **khả năng nâng cấp API/dữ liệu**, **phụ thuộc có thể làm hỏng đường API**, cùng **tính sẵn sàng và cách khôi phục**. Chỉ khi các điều kiện này được chứng minh bằng manifest, thử nghiệm và telemetry phù hợp mới nên cho Operator tham gia vòng đời vận hành Kubernetes production.

### Tài liệu tham khảo

- [Operator pattern — Kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [CustomResourceDefinition versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
- [Helm Custom Resource Definitions best practices](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)
