# Vị trí admission trong luồng ghi tài nguyên vào API

## 1. Bài toán: YAML hợp lệ và RBAC đã cho phép, vì sao vẫn tạo Pod thất bại?

Một nhóm phát triển dùng `kubectl apply -f deployment.yaml` triển khai ứng dụng lên Kubernetes. User có quyền `create deployments.apps`, API server nhận request, nhưng Pod mới không xuất hiện vì chính sách yêu cầu container không chạy root. Một nhóm khác tạo Deployment thành công nhưng các Pod do ReplicaSet sinh ra liên tục bị từ chối. Trên môi trường thứ ba, một Mutating Admission Webhook tự thêm label và sidecar trước khi tài nguyên được lưu.

Điểm chung: **admission** là một cổng kiểm soát **sau authentication và authorization** trong đường xử lý các yêu cầu ghi API, nhưng **trước khi thay đổi được chấp nhận và lưu trữ**. Admission có thể **thay đổi object (mutation)**, **từ chối object (validation)** hoặc thực hiện các kiểm tra policy tích hợp. Một request đã vượt RBAC vẫn có thể thất bại ở admission.

Bài thuộc chương **Admission và chính sách** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung liên hệ quá trình tạo/cập nhật Pod, Deployment, Service, lưu trữ, scheduling, RBAC, security và autoscaling, nhằm vận hành cluster dựa trên trạng thái mong muốn mà không nhầm API admission với quá trình reconcile của các controller.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ đúng vị trí admission trong luồng `authentication → authorization → admission → persistence → reconciliation`.
2. Phân biệt **mutating** và **validating admission** với API schema/defaulting, RBAC và controller reconcile.
3. Nhận biết các thao tác `CREATE`, `UPDATE`, `DELETE` và `CONNECT` mà admission có thể áp dụng, đồng thời giải thích vì sao `GET/LIST/WATCH` không qua admission kiểm tra object theo cùng cách.
4. Mô tả vai trò của các built-in admission controllers như `NamespaceLifecycle`, `LimitRanger`, `ResourceQuota` và `PodSecurity`.
5. Hiểu `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicy` (CEL) và mối quan hệ với API aggregation/extension.
6. Giải thích `failurePolicy`, `timeoutSeconds`, `sideEffects`, `namespaceSelector`, `objectSelector`, `reinvocationPolicy` và các rủi ro vận hành.
7. So sánh `--dry-run=client` với `--dry-run=server`; phân biệt **server-side validation** với **tài nguyên đã được lưu và controller triển khai**.
8. Phân tích tình huống **Deployment được tạo nhưng Pod bị admission từ chối** và tìm Events của ReplicaSet.
9. Kiểm chứng admission bằng lab chỉ đọc và namespace riêng, **không cài webhook, không sửa policy cấp cluster**.
10. Thiết kế rollout policy theo hướng audit/warn trước, deny sau, có ownership, metrics, ngoại lệ được review và rollback.

> **An toàn:** Bài thực hành chỉ tạo Namespace/ConfigMap trong namespace `admission-flow-lab` mới dành riêng cho lab. Không tạo `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicy` hoặc `ValidatingAdmissionPolicyBinding` cấp cluster; không thay policy của production, không dùng `cluster-admin` để vượt admission, không tạo Pod privileged. Bài kiểm tra một Pod chưa đạt Restricted chỉ chạy **server dry-run**; **không apply thật**.

## 2. Toàn cảnh một API write request

### 2.1. Từ người dùng đến đối tượng được lưu

```mermaid
flowchart TD
    A["kubectl / Controller / CI gửi API request"] --> B["API server: parse request và xác thực"]
    B --> C{"Authentication thành công?"}
    C -->|Không| E401["401 Unauthorized"]
    C -->|Có| D{"Authorization cho verb/resource/scope?"}
    D -->|Không| E403["403 Forbidden"]
    D -->|Có| PRE["Chuẩn hóa, defaulting, kiểm tra schema theo API"]
    PRE --> MUT["Mutating Admission"]
    MUT --> VAL["Validating Admission"]
    VAL --> DEC{"Object hợp lệ, policy cho phép?"}
    DEC -->|Không| ERR["Trả lỗi, không commit thay đổi"]
    DEC -->|Có| SAVE["Persistence vào storage (thường etcd)"]
    SAVE --> RESP["API response thành công"]
    SAVE --> CTRL["Controllers quan sát desired state"]
    CTRL --> POD["Tạo Pod / schedule / attach / chạy ứng dụng"]
```

Đây là **sơ đồ logic để học**, không phải danh sách chính xác từng hàm nội bộ của mọi phiên bản kube-apiserver. API defaulting, schema/conversion, mutating/validating plugins và các lượt webhook có thứ tự/chi tiết phụ thuộc Kubernetes version và loại tài nguyên. **Điều cốt lõi không thay đổi:** authentication/authorization được xét trước admission; mutation diễn ra trước các kiểm tra validation cuối cùng; khi request được chấp nhận và lưu, các controller mới tiếp tục hiện thực hóa desired state.

### 2.2. Những gì admission không làm

Admission **không phải**:

- **Authentication**: không có nhiệm vụ xác nhận kubeconfig hay ServiceAccount token hợp lệ.
- **Authorization/RBAC**: không phải nơi thay RoleBinding/ClusterRoleBinding để cấp quyền API.
- **Scheduler**: không chọn node cho Pod; có thể kiểm tra/biến đổi Pod trước khi scheduler thấy nó.
- **Deployment controller**: không duy trì replicas; nó chỉ tham gia khi có request ghi tài nguyên.
- **kubelet/CRI**: không pull image hoặc chạy container.
- **NetworkPolicy**: không lọc các kết nối TCP/UDP giữa Pod.
- **CSI provisioner**: không tự tạo volume; admission có thể validate một PVC hoặc các policy liên quan.
- **Runtime application policy**: không kiểm tra từng HTTP business request của ứng dụng.

Admission có thể **từ chối hoặc sửa desired state trước khi lưu**; controller và runtime thực hiện các công việc sau đó. Vì vậy “`kubectl apply` thành công” không đồng nghĩa “Pod Running/Ready”.

### 2.3. Authentication, authorization, admission: ba kết luận khác nhau

| Lớp | Câu hỏi | Ví dụ lỗi / bằng chứng |
| --- | --- | --- |
| Authentication | Credential này đại diện principal nào? | Token thiếu/hết hạn/sai audience → thường HTTP 401 |
| Authorization | Principal được `create pods` ở namespace này không? | RBAC deny → thường HTTP 403 với User/verb/resource/namespace |
| Admission | Object được phép tạo/sửa/xóa theo policy không? Có cần mutate trước không? | PodSecurity reject, quota, webhook deny, CEL validation |
| Schema/API validation | Resource/field/enum/type có hợp lệ theo API không? | Field không hợp lệ, type sai, immutable field, validation error |
| Persistence | Request có được ghi thành công vào storage không? | API response, object `resourceVersion`/UID, subsequent GET |
| Reconciliation | Có controller tạo workload thật theo desired state không? | Deployment/ReplicaSet Events, Pod scheduling, image pull, probes |

HTTP status code **một mình không đủ** phân loại mọi trường hợp. Một webhook policy có thể trả `Forbidden`, còn một API validation lỗi thường trả `Invalid`. Luôn đọc **reason/message, resource, operation, tên webhook/policy và Events liên quan**.

## 3. Admission được gọi cho loại thao tác nào?

### 3.1. Các operation theo API AdmissionReview

Admission webhooks thường khai báo các operations:

```text
CREATE
UPDATE
DELETE
CONNECT
```

Ví dụ:

- `CREATE`: tạo Pod, Deployment, Service, PVC, ConfigMap.
- `UPDATE`: thay đổi object đã tồn tại bằng PUT hoặc PATCH theo API semantics.
- `DELETE`: xóa resource; một webhook có rule phù hợp có thể kiểm tra request xóa.
- `CONNECT`: các kết nối tới subresources hỗ trợ, ví dụ luồng exec/portforward tùy cấu hình API và webhook.

**Lưu ý:** Trong `rules[].operations` của admission webhook **không có operation tên `PATCH` riêng**. Một HTTP PATCH hoặc `kubectl apply` cập nhật object đã tồn tại có thể được xử lý như admission operation `UPDATE`. Ngược lại, apply lên object chưa tồn tại có thể đi theo tạo mới và operation `CREATE`.

### 3.2. GET/LIST/WATCH không bị admission kiểm tra object theo đường ghi

```text
GET   /api/v1/namespaces/apps/pods/api-1
LIST  /api/v1/namespaces/apps/pods
WATCH /api/v1/namespaces/apps/pods?watch=true
```

Những request **đọc** này vẫn chịu authentication/authorization và các cơ chế API khác, nhưng **không qua mutating/validating object admission như create/update/delete**.

Hệ quả:

- Không thể dùng một ValidatingAdmissionWebhook để “chặn đọc Secret” theo cách nó chặn tạo Pod.
- Muốn giới hạn `get/list/watch secrets`, dùng **RBAC/authorization**, không dựa vào admission policy của Pod.
- Webhook admission không phải nơi ghi log mọi `GET` trong cluster; cần Kubernetes audit, API server metrics và policy khác.

### 3.3. PATCH, server-side apply và generated writes

`kubectl apply -f deployment.yaml`:

- Nếu object chưa tồn tại: có thể dẫn tới một operation tạo.
- Nếu object đã tồn tại: có thể dẫn tới một operation cập nhật (PATCH/server-side apply).
- Admission đánh giá **đối tượng tương ứng ở operation CREATE/UPDATE**, không chỉ “file YAML ban đầu”.
- Mutation/validation có thể làm object đã lưu **khác manifest người gửi**.
- Webhook có thể chạy cho object được các **controller tạo sau đó**, như ReplicaSet/Pod.

Không suy rằng chỉ có một admission event cho cả hành trình “apply Deployment → 3 Pods”. Đó có thể là **nhiều API writes độc lập**.

### 3.4. Xóa object còn liên quan finalizers

Một `DELETE` request được admission cho phép **không đồng nghĩa tài nguyên biến mất ngay**. Finalizers, owner references, garbage collection và controller cleanup có thể trì hoãn việc thực sự xóa object.

Ngược lại, admission webhook từ chối operation `DELETE` có thể khiến lệnh xóa không được chấp nhận. Khi resource ở `Terminating`, cần xem `deletionTimestamp`, finalizers, namespace controller, storage/networking dependencies, **không đổ mọi lỗi xóa cho admission**.

## 4. API request được xử lý theo trạng thái mong muốn

### 4.1. Admission diễn ra trước khi controller thực thi

Một Deployment manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: example.invalid/api:version
```

Manifest này **để minh họa, không apply** vì image giả. Khi API nhận tạo Deployment:

1. Xác thực principal và kiểm tra quyền tạo Deployments ở namespace.
2. Áp các bước API validation/defaulting/admission phù hợp với resource Deployment.
3. Nếu thành công, lưu Deployment.
4. Deployment controller quan sát và tạo ReplicaSet bằng **một request API khác**.
5. ReplicaSet controller tạo Pod bằng **các request API khác**, có thể bị chính sách admission về Pod từ chối.

**Deployment `Created` không chứng minh Pod `Created`.** Một policy chỉ match `pods` có thể không từ chối Deployment ban đầu nhưng từ chối Pod do ReplicaSet sinh ra.

### 4.2. Cùng ý định, nhiều giai đoạn kiểm soát

```mermaid
sequenceDiagram
    participant U as Developer
    participant API as API Server
    participant ADM as Admission
    participant DC as Deployment Controller
    participant RS as ReplicaSet Controller
    U->>API: CREATE Deployment
    API->>ADM: Kiểm tra Deployment
    ADM-->>API: Cho phép hoặc từ chối
    API-->>U: Deployment được lưu (nếu cho phép)
    DC->>API: CREATE ReplicaSet
    API->>ADM: Kiểm tra ReplicaSet
    ADM-->>API: Cho phép hoặc từ chối
    RS->>API: CREATE Pod
    API->>ADM: Kiểm tra Pod
    ADM-->>API: Cho phép hoặc từ chối
    Note over RS,API: Pod bị deny -> ReplicaSet FailedCreate Event
```

Sơ đồ rút gọn để thể hiện **nhiều điểm admission**, không diễn tả chi tiết nội bộ API. Khi có lỗi, kiểm tra cả Deployment, ReplicaSet và Pod Events. Nếu Pod chưa từng được API server chấp nhận, sẽ **không có Pod object** để `kubectl logs`.

### 4.3. Admission không sửa được tài nguyên quá khứ một cách tự động

Khi đội platform bật policy mới, policy thường ảnh hưởng đến **những requests mới phù hợp**. Một Pod đang chạy có thể tiếp tục chạy dù cấu hình sẽ bị từ chối nếu tạo mới hôm nay. Nó có thể gây vấn đề khi rollout, autoscaler tăng replicas hoặc node failure khiến Pod mới phải được tạo.

Vì vậy rollout policy cần inventory **cả object hiện hữu** và **đường tái tạo object** (Deployment, DaemonSet, StatefulSet, Jobs, CronJobs, operators).

## 5. Mutating admission: thay đổi object trước khi lưu

### 5.1. Mutation là gì?

Mutating admission có thể:

- Điền labels/annotations mặc định của tổ chức.
- Thêm một số fields `securityContext` khi policy thiết kế cho phép.
- Inject sidecar hoặc env vars vào Pod.
- Chuẩn hóa metadata, default resources trong các điều kiện phù hợp.
- Bổ sung thông tin để các validating policies xét sau đó.

Ví dụ người gửi:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: apps
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

Một mutating webhook được cấu hình có thể thêm:

```yaml
# Minh họa phần metadata sau mutation, không phải Pod manifest đầy đủ
metadata:
  labels:
    app.kubernetes.io/managed-by: platform
    owner-team: web-platform
```

Đó chỉ là **ví dụ nếu cluster có policy tương ứng**. Kubernetes không tự thêm hai labels này cho mọi Pod.

### 5.2. Mutation không đồng nghĩa được phép vượt validation

Một webhook thêm `securityContext.allowPrivilegeEscalation: false` có thể giúp Pod đáp ứng policy. Nhưng nếu webhook thêm cấu hình không hợp lệ, các bước validation cuối có thể từ chối object.

Khi điều tra dữ liệu “bị tự sửa”, so sánh:

1. Manifest đã render ở client (Helm/Kustomize/GitOps).
2. Server-side dry-run result.
3. Object được lưu qua `kubectl get -o yaml`.
4. `managedFields`, annotations của controller, thông tin audit/owner nếu sẵn có.

Không mặc định mọi khác biệt là mutating webhook: **API defaulting**, conversion, field management và controller updates cũng có thể thay đổi object.

### 5.3. Mutation có thể chạy nhiều lượt

Kubernetes có cơ chế `reinvocationPolicy: IfNeeded` cho mutating webhooks trong tình huống phù hợp. Một mutator có thể được gọi lại nếu mutation trước/sau làm đối tượng thay đổi theo điều kiện.

Do đó webhook nên được thiết kế **idempotent**:

```text
mutate(mutate(object)) == mutate(object)
```

Ví dụ injection sidecar không được tạo **sidecar trùng** nếu webhook được gọi lại. Không dựa vào thứ tự gọi tùy ý giữa các webhook độc lập để tạo business dependency; phải thiết kế logic có thể kiểm tra và ổn định.

### 5.4. Khi nào KHÔNG nên mutation?

Mutation làm thay đổi cấu hình workload một cách tự động. Những trường hợp sau cần đặc biệt thận trọng:

- Inject container phụ có resource requests/limits và lifecycle riêng, ảnh hưởng scheduling.
- Inject token/secret/credential không thuộc quyền của ứng dụng.
- Tự thay image registry/tag mà không có policy provenance.
- Tự tăng CPU/memory/quota khiến cluster tốn tài nguyên.
- Sửa Pod selector, volume mount hoặc các immutable fields gây lỗi update.
- Mutation phụ thuộc request ngoài cluster với latency/timeout không kiểm soát.

Đối với những yêu cầu bảo mật cần thông báo rõ ràng, có thể chọn **validation yêu cầu cấu hình explicit** thay vì “sửa âm thầm” manifest của developer.

## 6. Validating admission: cho phép hoặc từ chối object

### 6.1. Validation đánh giá object sau các mutation phù hợp

Validating admission kiểm tra object theo rules của admission plugins hoặc extension. Nó có thể từ chối object vì:

- Chạy `privileged: true` trái Pod Security policy.
- Không đủ `requests/limits` theo LimitRange/ResourceQuota.
- Image không được phép theo tổ chức.
- Thiếu nhãn ownership bắt buộc.
- Cố tạo tài nguyên trong namespace đang Terminating.
- Một custom validation rule không đạt (CEL/webhook).
- Xóa object bị policy quản trị dữ liệu cấm.

Một validating admission webhook trả allow/deny; **nó không phải chỗ sửa trực tiếp object theo JSONPatch** như mutating webhook.

### 6.2. Validation không phải toàn bộ business correctness

Một Pod đạt admission vẫn có thể:

- Image pull thất bại (`ImagePullBackOff`).
- Thiếu storage backend, PVC Pending.
- Lỗi readiness/liveness, app panic.
- Không schedule được vì node affinity/taints/resources.
- Bị NetworkPolicy chặn truy cập DB.
- Gọi Kubernetes API bị RBAC 403.
- Có cấu hình bảo mật hợp lệ nhưng ứng dụng mắc lỗ hổng.

**Admission PASS là một cổng kiểm soát cấu hình**, không phải end-to-end workload QA.

### 6.3. Deny có thể do nhiều nguyên nhân

| Tình huống | Kiểm tra |
| --- | --- |
| User không có quyền tạo Pod | **Authorization/RBAC**, không phải validation |
| Có quyền tạo Pod nhưng policy cấm hostNetwork | **Admission validation** |
| Trường YAML có kiểu sai | **API schema/validation** |
| Pod đúng spec nhưng node thiếu memory | **Scheduler**, sau admission |
| PVC có quota đủ nhưng CSI hết cloud quota | **Provisioning/controller**, sau admission |
| Webhook không kết nối được, `failurePolicy: Fail` | **Admission infrastructure failure** |
| Webhook explicit deny và `failurePolicy: Ignore` | **Vẫn deny** vì đó là quyết định policy, không phải lỗi gọi webhook |

Không dùng câu “admission từ chối” để che mất nguyên nhân. Ghi rõ **policy/webhook nào, operation nào, trường nào** gây lỗi.

## 7. Built-in admission controllers

### 7.1. Một số controller tích hợp thường gặp

| Admission controller | Vai trò khái quát | Ví dụ |
| --- | --- | --- |
| `NamespaceLifecycle` | Ngăn hành vi tạo tài nguyên vào namespace đang xóa hoặc không hợp lệ | Namespace Terminating |
| `ServiceAccount` | Gán `default` SA nếu Pod không chỉ định và xử lý cấu hình liên quan | `spec.serviceAccountName`, token projection |
| `LimitRanger` | Áp default/min/max tài nguyên theo LimitRange | Điền default requests/limits, từ chối ngoài min/max |
| `ResourceQuota` | Kiểm soát tổng mức sử dụng tài nguyên namespace | Hết số Pod/PVC hoặc requests.cpu quota |
| `PodSecurity` | Áp Pod Security Admission theo nhãn namespace | Enforce/warn/audit các Pod Security Standards |
| `MutatingAdmissionWebhook` | Gọi mutating webhooks được cấu hình | Injection/defaulting tổ chức |
| `ValidatingAdmissionWebhook` | Gọi validating webhooks | Kiểm tra image/policy tổ chức |
| `ValidatingAdmissionPolicy` | Đánh giá policy khai báo bằng CEL khi có cấu hình/binding | Kiểm tra labels/fields theo rules |

Danh sách controller khả dụng và trạng thái bật phụ thuộc **phiên bản/cấu hình control plane**; không tự coi mỗi plugin đều đã bật trên cluster thật.

### 7.2. `LimitRanger` và `ResourceQuota` khác nhau

`LimitRanger` có thể mặc định hóa và kiểm tra yêu cầu resources của Pod/container. `ResourceQuota` đánh giá sử dụng tài nguyên ở namespace so với quota.

Ví dụ:

- Pod thiếu `resources.requests.cpu` có thể được LimitRange cung cấp default (nếu đã cấu hình).
- Một Pod hợp lệ về CPU request riêng lẻ vẫn có thể bị từ chối khi tổng requests trong namespace vượt quota.
- Ngay cả khi admission cho phép tạo Pod, scheduler vẫn có thể không tìm node có đủ CPU/memory.

Đừng nhầm **quota namespace** với **node capacity** hoặc **cloud storage quota**. Các giới hạn này kiểm soát các giai đoạn khác nhau.

### 7.3. `NamespaceLifecycle`

Nếu namespace ở `Terminating`, một số CREATE requests namespaced có thể bị từ chối; điều này không nhất thiết liên quan RBAC hoặc webhook bảo mật. Cần đọc:

```bash
kubectl get namespace TARGET_NAMESPACE -o yaml
```

Thay tên namespace được phép kiểm tra. Không cố gỡ namespace finalizers hoặc tạo lại namespace đang Terminating để né policy; phải điều tra cleanup/ownership đúng quy trình.

## 8. Pod Security Admission (PSA): policy theo namespace

### 8.1. Ba cấp Pod Security Standards

- **Privileged**: mức ít hạn chế nhất.
- **Baseline**: ngăn các cấu hình đặc quyền phổ biến, như privileged container và nhiều capabilities nguy hiểm.
- **Restricted**: chặt hơn, thường yêu cầu Linux non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` và seccomp phù hợp.

Một sai lầm phổ biến là cho rằng `readOnlyRootFilesystem: true` là **điều kiện mặc định của PSS Restricted**. Nó là hardening tốt nhưng **không bắt buộc trong bộ điều kiện Restricted chuẩn**; tổ chức có thể bổ sung chính sách riêng để yêu cầu.

### 8.2. Ba chế độ enforce, warn, audit

Namespace có thể có nhãn:

```yaml
# Trích đoạn metadata.labels của Namespace; KHÔNG APPLY trên namespace dùng chung
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

- `enforce`: từ chối request tạo/cập nhật Pod không đáp ứng chính sách tương ứng, với các ngoại lệ theo PSS/PSA.
- `warn`: trả cảnh báo về vi phạm trong API response khi request được kiểm tra.
- `audit`: ghi annotation/audit evidence theo cấu hình để quan sát vi phạm.
- `*-version`: chọn version PSS tương ứng hoặc `latest`.

**Cần phân biệt:** Pod Security Admission đánh giá workload và Pod template theo cách riêng của plugin; các workload controller như Deployment có thể được cảnh báo/audit về Pod template, nhưng **enforcement khi controller thực sự tạo Pod** là nơi thường quan sát lỗi FailedCreate. Đừng giả định mọi Deployment luôn bị chặn ngay từ request tạo Deployment.

### 8.3. Namespace labels không cấp quyền vượt RBAC

Một người có quyền gắn labels vào namespace có thể ảnh hưởng PSA nếu policy/governance không ngăn. Vì vậy quyền cập nhật `namespaces` là quyền **cluster-scoped nhạy cảm**. Không nên cho application teams tùy ý thay `pod-security.kubernetes.io/enforce` của namespace dùng chung.

Ngoài ra, PSA có các khả năng cấu hình exemptions ở control plane; không xem một nhãn `restricted` là bằng chứng chắc chắn mọi Pod đều bị kiểm tra như nhau. Cần xét policy thực tế và audit.

### 8.4. Khi PSA không được bật

Nếu cluster không sử dụng PSA hoặc đã triển khai Kyverno/Gatekeeper thay thế, gắn `pod-security.kubernetes.io/warn=restricted` vào lab namespace có thể **không sinh cảnh báo**. Đây là **kết quả kiểm tra cấu hình môi trường**, không phải lý do tự cài admission controller hoặc sửa cluster.

## 9. Dynamic admission webhooks: mở rộng policy

### 9.1. Webhook được đăng ký bằng object cấp cluster

Các resource:

- `MutatingWebhookConfiguration`: cấu hình một hoặc nhiều mutating webhooks.
- `ValidatingWebhookConfiguration`: cấu hình một hoặc nhiều validating webhooks.

Đây là **cluster-scoped resources**. Một cấu hình có thể ảnh hưởng tới requests từ nhiều namespace/kinds nếu matching quá rộng.

```mermaid
flowchart LR
    APIS["kube-apiserver"] --> MATCH["Match webhook: operation/group/version/resource/selector"]
    MATCH -->|"match"| SERVICE["Admission webhook HTTPS service"]
    SERVICE --> REVIEW["AdmissionReview response"]
    REVIEW -->|Mutating allowed + patch| APIS
    REVIEW -->|Validating allowed/denied| APIS
    MATCH -->|"không match"| SKIP["Bỏ qua webhook này"]
```

Webhook server cần TLS hợp lệ, Service endpoint reachable từ API server và độ trễ/khả dụng được kiểm soát. Một policy webhook không phải chỉ là YAML; nó còn là **một dependency đồng bộ trong đường API write**.

### 9.2. Cấu trúc `rules` và matching

Trích đoạn **không đầy đủ, chỉ để đọc**:

```yaml
webhooks:
  - name: validate-pods.platform.example
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 3
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
```

Một `ValidatingWebhookConfiguration` hoàn chỉnh còn cần `clientConfig`, selectors và các fields theo API. **Đừng apply fragment này**. Quan trọng là:

- `operations`: CREATE/UPDATE/DELETE/CONNECT.
- `apiGroups/apiVersions/resources`: match đúng API group/version/resource.
- `scope`: `Namespaced`, `Cluster` hoặc `*` theo API.
- `matchPolicy: Equivalent`: hỗ trợ matching các versions tương đương theo cơ chế API; không có nghĩa mọi resource/kind đều tương đương.
- `timeoutSeconds`: giới hạn thời gian gọi.
- `failurePolicy`: xử lý khi webhook invocation bị lỗi, không phải quyết định explicit deny.
- `sideEffects`: khai báo khả năng gây side effects để hỗ trợ dry-run.

### 9.3. `namespaceSelector` và `objectSelector`

`namespaceSelector` có thể chọn requests theo labels của namespace chứa resource namespaced; với Namespace resource, matching có quy tắc áp trên labels của Namespace object. `objectSelector` kiểm tra labels của object phù hợp trong create/update.

Hai selectors này hữu ích để rollout canary, ví dụ chỉ xét namespace có label `policy.platform.example/enabled=true`. Tuy nhiên **không được dùng một object label dễ tự gắn/bỏ như ranh giới bảo mật duy nhất** nếu đối tượng muốn bị kiểm soát có quyền tự sửa labels. Một actor có thể đổi labels để tránh webhook nếu policy matching chỉ phụ thuộc nhãn họ kiểm soát.

Nếu dùng `namespaceSelector` cho policy an ninh, phải quản trị ai được gắn/sửa namespace labels. Với critical policies, cần review exemptions, selectors và coverage của CREATE/UPDATE/DELETE.

### 9.4. `reinvocationPolicy` của mutating webhook

Một mutating webhook có thể khai báo `reinvocationPolicy: IfNeeded`. Khi được gọi lại theo quy tắc, nó phải:

- Idempotent và không inject trùng.
- Không phụ thuộc thứ tự bất kỳ của các webhook ngoài contract.
- Xử lý object có thể đã bị webhook khác sửa.
- Không giả định một request chỉ có một lần mutation.
- Giới hạn độ trễ và số thao tác bên ngoài.

Không dùng webhook để tạo cloud resources hoặc gửi email trực tiếp vì admission request có thể được thử `dryRun`, retry hoặc bị từ chối sau đó. Thiết kế webhook **không có side effects** và tách async reconciliation khi cần.

### 9.5. `AdmissionReview` là contract của webhook

Webhook thường nhận JSON có dạng khái niệm:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "example-request-uid",
    "operation": "CREATE",
    "namespace": "apps",
    "resource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "dryRun": true
  }
}
```

Đây là **mẫu rút gọn**, không phải toàn bộ AdmissionReview hợp lệ để gửi bằng tay: một request thật còn chứa userInfo, object/oldObject, options và các fields theo operation. Webhook response cần trả **cùng request UID**, quyết định allowed và, nếu là mutating webhook, patch theo định dạng hỗ trợ khi phù hợp.

**Bảo mật:** AdmissionReview có thể chứa nội dung object được gửi, bao gồm dữ liệu nhạy cảm với resource như Secret. Không log raw AdmissionReview, bearer tokens, Secret.data hoặc dữ liệu người dùng không cần thiết.

## 10. Webhook fail-open/fail-closed: tác động vận hành

### 10.1. `failurePolicy: Fail`

Khi webhook **không được gọi thành công** (timeout, TLS/certificate, Service endpoint unavailable, invalid response, network error), `failurePolicy: Fail` có thể khiến request bị từ chối.

Ưu điểm: chính sách không bị bỏ qua chỉ vì webhook down.

Rủi ro: nếu webhook match quá rộng và lỗi, nhiều CREATE/UPDATE trên cluster có thể ngừng, ảnh hưởng Deployments, autoscaling, controllers, namespace và vận hành khẩn cấp.

### 10.2. `failurePolicy: Ignore`

Khi webhook invocation gặp lỗi, `Ignore` cho phép API server **bỏ qua lỗi của webhook đó và tiếp tục pipeline** theo cơ chế phù hợp.

Ưu điểm: giảm nguy cơ outage toàn cluster vì webhook mất kết nối.

Rủi ro: các requests có thể không được kiểm tra theo chính sách đang mong đợi, tạo khoảng trống enforcement.

**Cực kỳ quan trọng:** `failurePolicy: Ignore` **không có nghĩa bỏ qua quyết định `allowed: false`** nếu webhook trả về explicit deny hợp lệ. Nó áp dụng cho **lỗi gọi/evaluation**, không chuyển mọi vi phạm policy thành allowed.

### 10.3. Chọn theo rủi ro của từng policy

| Chính sách | Trade-off cần đánh giá |
| --- | --- |
| Chặn privileged Pods ở vùng nhạy cảm | Fail-closed có thể phù hợp, nhưng cần HA và break-glass được quản trị |
| Tự động thêm label không quan trọng | Có thể ưu tiên khả dụng, tùy yêu cầu audit |
| Kiểm tra image provenance bắt buộc | Cân bằng fail-closed, caching, outage scenario và cơ chế emergency |
| Webhook inject telemetry sidecar | Nếu unavailable, có nên chặn mọi app rollout không? |
| Webhook theo tất cả ConfigMaps/Secrets | Rất nhạy cảm về scale, availability và data exposure |

Không có một `failurePolicy` luôn đúng cho mọi use case. Cần có SLO, owner, on-call, thử outage và kế hoạch rollback của webhook.

### 10.4. Timeout/TLS/Service endpoint

Một webhook đường API write phụ thuộc:

- `clientConfig.service.name/namespace/path/port` đúng.
- Service có EndpointSlices và Pod Ready.
- API server truy cập được Service qua network/control-plane path.
- Webhook TLS certificate và `caBundle` hợp lệ; chứng chỉ có SAN đúng.
- `timeoutSeconds` đủ cho xử lý bình thường nhưng không kéo dài request không giới hạn.
- RBAC/service account của webhook đủ quyền đọc dữ liệu cần kiểm tra, không được cấp quá rộng.
- Backend query không làm webhook treo khi dependency bên ngoài lỗi.

Khi timeout hoặc TLS lỗi, **không tự đặt `insecureSkipTLSVerify` hay tắt cả policy** để chữa nhanh. Với admission webhooks, cần sửa CA/certificate, networking hoặc provider health trong quy trình platform.

## 11. ValidatingAdmissionPolicy: validation khai báo bằng CEL

### 11.1. Vai trò của ValidatingAdmissionPolicy

`ValidatingAdmissionPolicy` (VAP) dùng **Common Expression Language (CEL)** để biểu diễn một số quy tắc validation ngay trong Kubernetes admission pipeline, thay vì gọi một webhook server tùy chỉnh cho mọi request.

Trong các phiên bản Kubernetes hiện đại có API `admissionregistration.k8s.io/v1` tương ứng, VAP được dùng cho các điều kiện validation trên object và request; kiểm tra tài liệu phiên bản cluster của bạn để xác định trạng thái hỗ trợ.

VAP **không phải mutating webhook** và không tự chỉnh object. Nó phù hợp với một số policy tĩnh/deterministic, ví dụ:

- Bắt buộc có labels ownership.
- Cấm một số field cụ thể trong manifests.
- Yêu cầu giới hạn thông số được biểu diễn bằng CEL.
- Kiểm tra tương quan giữa các trường của object.
- Ràng buộc một loại tài nguyên và phạm vi namespace nhất định.

Những trường hợp cần dữ liệu ngoài cluster, truy vấn mạng hay logic side effects phức tạp có thể cần kiến trúc khác; không giả định CEL gọi được mọi dịch vụ bên ngoài.

### 11.2. Policy và Binding là hai tài nguyên khác nhau

- `ValidatingAdmissionPolicy`: định nghĩa rule, match constraints, validations và failure policy.
- `ValidatingAdmissionPolicyBinding`: liên kết policy với scope/params tương ứng và `validationActions`.

Cả hai là **cluster-scoped resources**, không tạo trong lab này.

Ví dụ **chỉ đọc, không apply**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-team-label-on-configmaps
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
  validations:
    - expression: "has(object.metadata.labels) && 'team' in object.metadata.labels"
      message: "ConfigMap must have metadata.labels.team"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-team-label-in-training
spec:
  policyName: require-team-label-on-configmaps
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy.platform.example/training: "true"
```

Ví dụ mô tả logic:

1. Policy kiểm tra CREATE/UPDATE ConfigMap và yêu cầu `metadata.labels.team`.
2. Binding chỉ chọn namespace có label `policy.platform.example/training="true"`.
3. `validationActions: [Warn, Audit]` giúp quan sát trước khi chuyển sang cơ chế từ chối.
4. Để enforce, cần binding/action phù hợp như `Deny` theo quy định API và được review.
5. **Manifest không tự áp dụng trong bài**; tên/nhãn chỉ minh họa chính sách tổ chức.

Không giả định mọi VAP có thể thay thế mọi dynamic webhook. Admission policy/version support, paramKind, matchConditions và các semantics evaluation phải được kiểm tra theo cluster đang vận hành.

### 11.3. `Warn`, `Audit`, `Deny` và `failurePolicy`

| Khái niệm | Ý nghĩa |
| --- | --- |
| `validationActions: [Warn]` | Cảnh báo về validation violation trong API response |
| `validationActions: [Audit]` | Ghi thông tin vào audit annotations theo khả năng hệ thống |
| `validationActions: [Deny]` | Từ chối request khi validation fail |
| `failurePolicy: Fail` | Với lỗi đánh giá policy theo điều kiện tương ứng, thiên về không bỏ qua |
| `failurePolicy: Ignore` | Bỏ qua lỗi evaluation theo semantics API, không có nghĩa rule boolean false sẽ luôn được phép |

Không kết hợp bừa `Deny` và `Warn` trong một binding; API có giới hạn về các tổ hợp actions vì cảnh báo và nội dung deny có thể trùng lặp. Mọi policy cần review cả biểu thức, match scope, semantics fail/deny và quyền thay đổi Binding.

### 11.4. CEL giảm dependency ngoài nhưng không bỏ qua quản trị policy

VAP không cần webhook server riêng cho rule CEL đơn giản, nên có thể giảm một số điểm lỗi mạng/TLS. Nhưng policy quá rộng hoặc biểu thức sai vẫn có thể từ chối nhiều requests. Các nguyên tắc rollout vẫn cần:

- Dùng match scope hẹp, canary namespace.
- Kiểm tra expression với object có/không có optional fields.
- Quan sát `Warn/Audit` trước `Deny` khi phù hợp.
- Kiểm thử CREATE lẫn UPDATE và các trường hợp delete nếu policy bao phủ.
- Có owner, version control, approval và rollback.
- Không cho application team tự tạo/sửa VAPBindings cluster-wide nếu không có quản trị.

## 12. Dry-run: đi qua admission nhưng không lưu trạng thái

### 12.1. Client dry-run và server dry-run khác nhau thế nào?

| Chế độ | Hành vi chính | Không chứng minh |
| --- | --- | --- |
| `--dry-run=client` | Dựng/yield object ở phía client, **không thực hiện server-side admission của request ghi** | RBAC/admission/quotas trên API server sẽ cho phép |
| `--dry-run=server` | Gửi request `dryRun` tới API server, qua authentication/authorization, defaulting/schema/admission phù hợp | Object đã được persist, Pod được tạo, app Ready |
| Apply thật | Gửi request ghi để API server có thể lưu object | Controller đã reconcile thành công |
| `kubectl get ... -o yaml` sau ghi | Đọc object đã lưu | Workload data plane khỏe hoặc security được đảm bảo |

**Nuance:** Một số lệnh client dry-run vẫn có thể liên hệ API server cho discovery/schema tùy kubectl/flags. Nhưng chúng **không gửi request ghi để admission xử lý** như server dry-run.

### 12.2. Ví dụ với ConfigMap

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=client -f cm-admission-demo.yaml -o yaml

kubectl --context=kind-lab-k8s create \
  --dry-run=server -f cm-admission-demo.yaml -o yaml
```

Server dry-run là cách kiểm tra **API server thực** có chấp nhận object theo policy hiện tại hay không, trong giới hạn yêu cầu/operation thử. Nó không bảo đảm apply thật sau một khoảng thời gian sẽ có cùng kết quả: policy, quota, namespace, webhook health và object state có thể đổi giữa hai lần.

### 12.3. Webhook side effects và dry-run

Với một webhook match request dry-run:

- `sideEffects: None`: webhook cam kết không có side effects.
- `sideEffects: NoneOnDryRun`: webhook biết cách tránh side effects khi request `dryRun=true`.
- Những khai báo side effects không tương thích có thể làm API server **từ chối dry-run request**, thay vì chạy webhook có tác dụng ngoài ý muốn.

Một webhook đúng phải tôn trọng `AdmissionReview.request.dryRun` và không tạo tác dụng phụ khi xử lý dry-run. Đây là lý do **không dùng admission webhook để gửi email, tạo disk cloud, chỉnh DB nghiệp vụ hoặc trigger một workflow ngoài API**.

### 12.4. Mutation và quota trong server dry-run

Server dry-run có thể trả một object sau admission/defaulting mà chưa ghi state. Một số kiểm tra admission vẫn chạy và có thể từ chối; request không commit resource và không thực hiện tác động persistence thông thường.

Không dùng “dry-run PASS” làm bằng chứng quota/backend luôn còn đủ cho lần apply thật. Nó cũng không kiểm tra image pull, CSI attach, Pod scheduler hoặc readiness.

### 12.5. Tách validation khỏi rollout

Một quy trình tốt:

```text
Render manifest (Helm/Kustomize)
       |
       v
Client syntax/schema checks
       |
       v
Server dry-run ở cluster/namespace đích
       |
       v
Review object sau defaulting/mutation
       |
       v
Apply thật theo change process
       |
       v
GET object đã lưu, đọc Events/controllers
       |
       v
Runtime/probes/SLO kiểm chứng workload
```

Đừng bỏ qua đoạn “GET object đã lưu” vì server dry-run chưa chứng minh object tồn tại.

## 13. Phân tích ví dụ: một Pod khác trước và sau admission

### 13.1. Trường hợp một mutating webhook thêm defaults

Giả định cluster có policy điền label `owner-team` và bổ sung securityContext phù hợp. Người dùng gửi:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: team-a
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

Server dry-run có thể cho thấy:

```yaml
# Trích đoạn kết quả giả định sau defaulting/mutation
metadata:
  labels:
    owner-team: team-a
spec:
  containers:
    - name: web
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

Nếu sau mutation Pod vẫn không đáp ứng một validating rule, request có thể bị từ chối **và không lưu Pod**. Không suy mọi cluster đều có mutator này; ví dụ chỉ để phân tích.

### 13.2. Trường hợp schema sai

Manifest `Pod.spec.containers` không phải list hoặc `containerPort` nhận string thay số có thể thất bại ở schema/API validation.

Đây **không nhất thiết là admission policy**. Tương tự, một field immutable bị sửa không hợp lệ có thể bị API validation từ chối dù không có webhook nào.

### 13.3. Trường hợp RBAC thiếu quyền

User không có `create pods` ở `team-a` thì API có thể trả `Forbidden` **trước khi object admission có ý nghĩa**. Đừng thay PSA labels hoặc webhook vì một lỗi “User X cannot create resource pods”.

### 13.4. Trường hợp admission deny

User có quyền create Pod, object hợp schema, nhưng PSA Restricted nhận container có `allowPrivilegeEscalation: true` hoặc thiếu `capabilities.drop ALL`: policy có thể từ chối. Phải sửa **Pod template/image/securityContext**, không cấp thêm quyền RBAC vì authorization đã thành công.

### 13.5. Trường hợp Deployment thành công nhưng ReplicaSet FailedCreate

Triệu chứng:

```text
deployment.apps/payments-api created
kubectl rollout status deployment/payments-api -> timeout
kubectl get pods -> không có Pod mới
ReplicaSet Events -> FailedCreate: violates PodSecurity...
```

Khi đó:

1. Đọc Deployment và ReplicaSet owner/desired replicas.
2. Đọc `kubectl describe replicaset` và Events.
3. Đối chiếu Pod template với PSS/admission policy.
4. Sửa manifest/source of truth; rollout lại.
5. Không tìm Pod log nếu Pod chưa được API server tạo.

Đây là bằng chứng thực tế rằng admission nằm **trên từng API write**, không chỉ trên lệnh `kubectl apply` đầu tiên.

## 14. Lab A — Quan sát admission cấu hình sẵn (chỉ đọc)

### 14.1. Điều kiện và preflight

- Dùng cluster **dev/lab** đã được phép, không phải production.
- Có `kubectl` với context xác định.
- Có quyền đọc API discovery/namespace và có thể đọc webhooks/VAP nếu platform cho phép.
- **Không sửa** resource cấp cluster khi tìm thấy policy ảnh hưởng workload.

Các lệnh sau sử dụng tên context **`kind-lab-k8s`** làm placeholder; thay bằng context thật đã xác minh.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s get namespace default --show-labels
```

Đọc labels `pod-security.kubernetes.io/enforce/warn/audit` nếu có. Không mặc định namespace không có labels nghĩa là không có admission: control plane defaults, policy engine khác hoặc exemptions vẫn có thể áp dụng.

### 14.2. API discovery và admission resources

```bash
kubectl --context=kind-lab-k8s \
  get --raw /apis/admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
```

Nếu các API VAP không tồn tại trên cluster cũ hoặc feature không được bật, ghi nhận version/capability thay vì tạo CRD thủ công. Kubernetes built-in APIs không nên được “cài” bằng CRD do người học tự tạo.

### 14.3. Đọc webhooks nếu được phép

```bash
kubectl --context=kind-lab-k8s get validatingwebhookconfigurations
kubectl --context=kind-lab-k8s get mutatingwebhookconfigurations
kubectl --context=kind-lab-k8s \
  get validatingwebhookconfiguration APPROVED_WEBHOOK -o yaml
```

Thay `APPROVED_WEBHOOK` bằng tên thật và chỉ khi được phép xem. Đọc:

- `webhooks[].name` và owner/team vận hành.
- `rules.operations/apiGroups/apiVersions/resources/scope`.
- `namespaceSelector/objectSelector`.
- `failurePolicy` và `timeoutSeconds`.
- `sideEffects` và `reinvocationPolicy` nếu là mutating.
- `clientConfig.service`, `caBundle` **không cần sao chép certificate vào báo cáo**.
- `matchConditions` nếu có.

Không đọc/ghi secrets của webhook backend hoặc chỉnh webhook để cho lab pass.

### 14.4. Đọc ValidatingAdmissionPolicy nếu API được hỗ trợ

```bash
kubectl --context=kind-lab-k8s \
  get validatingadmissionpolicies
kubectl --context=kind-lab-k8s \
  get validatingadmissionpolicybindings
```

Nếu lệnh báo `the server doesn't have a resource type` hoặc `Forbidden`, phân loại đúng: **API không được phục vụ** khác **thiếu quyền đọc**. Không nâng quyền và không suy từ một kết quả rằng mọi admission đã tắt.

### 14.5. Bảng ghi nhận

| Nhóm cơ chế | Đã xác minh tồn tại? | Scope/rule cần quan sát | Rủi ro nếu cấu hình sai |
| --- | --- | --- | --- |
| Namespace/PSA labels | Có/không | enforce/warn/audit/version | Pod mới bị từ chối hoặc policy bị bỏ qua |
| Mutating webhooks | Có/không/không có quyền | operations, selectors, sideEffects | Inconsistent injection, timeout |
| Validating webhooks | Có/không/không có quyền | operations, failurePolicy, match | Deny diện rộng hoặc fail-open |
| VAP/CEL | Có/không/không hỗ trợ | validations, bindings, actions | Deny/warn ngoài scope |
| LimitRange/Quota | Theo namespace, nếu được phép đọc | defaults, limits, quotas | Admission reject do capacity/quota |
| Owner/monitoring | Theo platform | On-call, SLO, failover | Outage không có người xử lý |

**Lab A PASS** khi bạn phân biệt được cơ chế/phiên bản nào thực sự hiện diện và vị trí trong API write pipeline; không cần có tất cả loại admission.

## 15. Lab B — Server dry-run rồi mới ghi ConfigMap an toàn

### 15.1. Quyền và namespace riêng

Chỉ thực hiện trên cluster dev/lab và khi tên namespace **chưa có owner khác**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace admission-flow-lab
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Nếu `get namespace admission-flow-lab` trả `NotFound` và có quyền, mới tạo:

```bash
kubectl --context=kind-lab-k8s create namespace admission-flow-lab
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  auth can-i create configmaps
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  auth can-i update configmaps
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmaps
```

Nếu namespace đã tồn tại, **không dùng nó** trước khi xác minh ownership, quotas và các chính sách hiện có. Không chọn namespace production thay thế.

### 15.2. Manifest ConfigMap không chứa dữ liệu nhạy cảm

Lưu `cm-admission-demo.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: admission-demo
  namespace: admission-flow-lab
  labels:
    app.kubernetes.io/name: admission-demo
    lesson: admission-002
data:
  message: "safe-api-write-demo"
  version: "v1"
```

ConfigMap này không chứa Secret, token hoặc dữ liệu nghiệp vụ. Nó giúp quan sát admission của operation `CREATE` mà không cần chạy container hoặc tạo persistent volume.

### 15.3. Bước một: client dry-run

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=client -f cm-admission-demo.yaml -o yaml
```

Kỳ vọng nhận cấu trúc ConfigMap ở phía client. **Không có bằng chứng** từ bước này rằng API server, RBAC và admission của cluster cho phép tạo ConfigMap.

### 15.4. Bước hai: server dry-run

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f cm-admission-demo.yaml -o yaml
```

Kỳ vọng nếu policy/permission hợp lệ: API server trả đối tượng dry-run (có thể có server defaulted/mutated fields). Nếu từ chối, **dừng** và đọc lý do: RBAC, quota, policy, schema hoặc webhook failure.

Kiểm tra chưa persist:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo
```

Kỳ vọng `NotFound` **nếu không có một actor khác tạo object cùng tên**. `NotFound` là bằng chứng phù hợp rằng dry-run chưa lưu ConfigMap.

### 15.5. Bước ba: tạo thật khi server dry-run đã hợp lệ

```bash
kubectl --context=kind-lab-k8s create \
  -f cm-admission-demo.yaml

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'
```

Bây giờ resource có UID/resourceVersion và hiện diện qua GET. **Đây là trạng thái khác hoàn toàn** server dry-run. Không cần chạy Pod để hoàn thành lab.

### 15.6. Bước bốn: thử UPDATE/annotation với server dry-run

Một UPDATE cũng đi qua authorization/admission phù hợp. Thử trên ConfigMap lab:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  annotate configmap admission-demo \
  lesson.example.invalid/reviewed=yes \
  --dry-run=server -o yaml
```

Nếu hợp lệ, output có annotation mới **trong đối tượng dry-run**; GET lại object có thể chưa thấy annotation vì không persist:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml
```

Khi đã được phép cập nhật object lab thật:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  annotate configmap admission-demo \
  lesson.example.invalid/reviewed=yes

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml
```

Nếu webhook/validation từ chối update, dừng và đọc thông báo. Không xóa/sửa webhooks để chỉ vì một annotation lab không được cho phép.

### 15.7. Bảng kết quả

| Giai đoạn | API write được commit? | Admission server-side có tham gia? | Điều cần xác minh |
| --- | --- | --- | --- |
| Client dry-run | Không | Không đối với request ghi | YAML client hiển thị |
| Server dry-run CREATE | Không | Có, theo matching/policy và giới hạn dry-run | Response/error, object chưa xuất hiện |
| CREATE thật | Có nếu được chấp nhận | Có | ConfigMap GET tồn tại, UID/resourceVersion |
| Server dry-run UPDATE | Không | Có | Annotation chỉ ở dry-run result |
| UPDATE thật | Có nếu được chấp nhận | Có | Annotation xuất hiện ở GET |

**Lab B PASS** khi có thể chỉ ra sự khác biệt giữa **cho phép request**, **thay đổi object** và **lưu object vào API**; không cần phải có mutating/validating webhook đặc thù để hoàn thành bài.

## 16. Lab C — Quan sát Pod Security warnings bằng dry-run, không tạo Pod rủi ro

### 16.1. Chỉ bật cảnh báo trong namespace lab

Lab này tùy chọn và chỉ thực hiện khi `admission-flow-lab` thuộc quyền sở hữu riêng. Nếu được phép sửa labels của namespace **chính bạn tạo**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s \
  get namespace admission-flow-lab --show-labels
kubectl --context=kind-lab-k8s \
  label namespace admission-flow-lab \
  pod-security.kubernetes.io/warn=restricted
```

**Không thay `enforce`**, không sửa namespace khác, không hạ policy vì lab bị deny. Nếu namespace đã có `warn` label hoặc org không cho sửa namespace labels, bỏ qua Lab C. Nhãn `warn` không tự thay authorization và không chứng minh `enforce` của cluster đang ở mức nào.

### 16.2. Manifest Pod để kiểm tra Warning — KHÔNG APPLY

Lưu `pod-psa-review-only.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-review-only
  namespace: admission-flow-lab
  labels:
    lesson: admission-002
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 60"]
```

Manifest này thiếu một số securityContext fields mà Restricted yêu cầu, nhưng **không xin đặc quyền privileged**. Dù vậy nó **chỉ dành cho server dry-run**, không triển khai thật.

### 16.3. Chỉ chạy server dry-run

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f pod-psa-review-only.yaml -o yaml
```

Kết quả có thể:

- Trả warning từ PSA `warn=restricted` về thiếu `allowPrivilegeEscalation: false`, `drop ALL`, `runAsNonRoot`, seccomp và fields liên quan.
- Bị từ chối nếu `enforce` hoặc policy khác đang chặn.
- Không có warning nếu PSA không được bật, có exemptions hoặc môi trường khác thiết kế.
- Lỗi từ webhook/RBAC/namespace nếu phụ thuộc khác không hợp lệ.

**Không nhất thiết mọi cluster đều xuất cùng thông báo hoặc cùng PSS version**. Không dùng `--validate=false` để cố vượt server admission. Lệnh dry-run này **không tạo Pod**.

### 16.4. Positive control: Pod đáp ứng Restricted theo Linux fields cơ bản

Lưu `pod-psa-compliant-dry-run.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-compliant-review
  namespace: admission-flow-lab
  labels:
    lesson: admission-002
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
      args: ["sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Chạy **dry-run**, không tạo Pod:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f pod-psa-compliant-dry-run.yaml -o yaml
```

Kỳ vọng mẫu compliant **ít hoặc không có** cảnh báo Restricted nếu môi trường dùng PSS phù hợp. Nếu policy tổ chức yêu cầu bổ sung image registry, resources, specific labels hoặc các constraints khác, lệnh vẫn có thể bị từ chối. Không coi một dry-run PASS là bằng chứng container đã chạy an toàn.

### 16.5. Quan sát việc dry-run không tạo Pod

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get pod admission-review-only
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get pod admission-compliant-review
```

Kỳ vọng `NotFound` nếu không có actor khác tạo Pod trùng tên. Cả hai ví dụ lab chỉ gửi request **dry-run**, không có Pod được scheduling hoặc image pull.

### 16.6. Diễn giải Lab C

| Kiểm tra | Bằng chứng mong đợi | Hạn chế |
| --- | --- | --- |
| Namespace label `warn=restricted` | Metadata của namespace lab | Không xác nhận enforce hay policy ngoài PSA |
| Pod chưa đáp ứng Restricted | Warning hoặc deny khi server dry-run | Lỗi phụ thuộc môi trường; không có Pod thật |
| Pod secure tương ứng | Ít/không warning Restricted | Không kiểm chứng runtime |
| GET Pod sau dry-run | NotFound | Không có sự tồn tại để lấy logs |
| Không sửa policy cấp cluster | Không có thay đổi webhook/VAP/PSA config | Chỉ lab namespace thay nhãn warn |

**Không gọi Lab C là “thử xâm nhập admission”**: đây chỉ là kiểm tra đường write request và quan sát policy bằng request không persist.

### 16.7. Dọn dẹp namespace lab an toàn

Trước khi dọn, xác minh lại context và resource hiện hữu:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace admission-flow-lab
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmaps,pods,deployments,services
```

Nếu chỉ muốn dọn ConfigMap do Lab B tạo và namespace phải được giữ lại, chỉ xóa **đúng object của bài** sau khi xác minh owner:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  delete configmap admission-demo
```

**Chỉ khi** namespace `admission-flow-lab` do bạn tạo riêng cho các lab, không có bất kỳ tài nguyên/dữ liệu nào của người khác và đã được phép xóa toàn bộ namespace, mới thực hiện:

```bash
kubectl --context=kind-lab-k8s delete namespace admission-flow-lab
```

Xóa namespace sẽ yêu cầu xóa **mọi resource namespaced** trong đó, không chỉ ConfigMap của bài. Nếu namespace dùng chung hoặc chưa xác minh ownership, **không xóa namespace**; chỉ dọn resource thuộc bài đã được phê duyệt. Các dry-run Pods ở Lab C không được tạo thật nên không có Pod để xóa.

**Không sửa/xóa** Pod Security Admission settings cấp cluster, MutatingWebhookConfiguration, ValidatingWebhookConfiguration, ValidatingAdmissionPolicy/Binding hoặc RBAC hệ thống để cleanup. Bài học không tạo các resource cấp cluster này.

## 17. Runbook: phân loại lỗi khi tạo/cập nhật resource

### 17.1. Bắt đầu từ thông báo API chính xác

Đừng tự sửa YAML/RoleBinding ngay. Ghi:

1. Cluster context và namespace.
2. API group/version/kind và tên resource.
3. Request verb: CREATE/UPDATE/DELETE/CONNECT; lưu ý `kubectl apply` có thể là create/update.
4. Principal đang gọi (user/ServiceAccount nếu biết).
5. HTTP status + Kubernetes Status reason/message.
6. Tên admission webhook/VAP/PSA/Quota nếu có trong lỗi.
7. Thời điểm, controller owner và resourceVersion nếu có.
8. Server dry-run/client dry-run khác nhau thế nào.
9. Object có được persist không; nếu có, downstream controller Events ra sao.
10. Ownership, rollback plan và dữ liệu/secret cần bảo vệ.

### 17.2. Bảng phân loại lỗi

| Triệu chứng | Lớp có khả năng | Điều tra đúng |
| --- | --- | --- |
| `Unauthorized`, token missing/expired | Authentication | Kubeconfig/SA token issuer/audience/rotation |
| `User ... cannot create resource ...` | Authorization/RBAC | Subject, Role/Binding, verb, namespace |
| `violates PodSecurity "restricted"` | Pod Security Admission | Pod template, runAsNonRoot, APE, capabilities, seccomp |
| `exceeded quota` | ResourceQuota admission | Namespace quota và requests/limits |
| `minimum cpu usage per Container...` | LimitRange | Resource requests/limits và defaulting |
| `admission webhook "x" denied the request` | Validating admission webhook | Policy name, object fields, webhook owner |
| `failed calling webhook ... context deadline exceeded` | Webhook infrastructure | Timeout, Service endpoints, API server connectivity |
| `x509: certificate signed by unknown authority` | Webhook TLS/CA | caBundle, serving cert, SAN, rotation |
| `failed to call webhook ... no endpoints available` | Webhook Service/backend | Endpoints, Pod readiness, DNS/network |
| `validation failed due to CEL expression ...` | VAP/CEL admission | Expression, match/binding/actions, optional fields |
| `unknown field`/wrong type | Schema/strict decoding | Manifest structure/API version |
| `field is immutable` | API validation | Không patch field immutable; recreate theo quy trình |
| Deployment created nhưng không có Pod | Controller→Pod write bị deny hoặc lỗi khác | Describe ReplicaSet, FailedCreate Events |
| Pod tồn tại, `ImagePullBackOff` | Kubelet/registry sau admission | Image pull secret, registry auth, network |
| Pod tồn tại, `Pending` | Scheduling/PVC/quota/runtime | Scheduler Events, node requests, PV/PVC |
| GET Secret 403 | Authorization | Admission không chặn read path; kiểm tra RBAC |
| DELETE accepted nhưng object Terminating | Finalizer/Garbage Collector/controller | Owner/finalizers, cleanup, data retention |
| Server dry-run lỗi vì sideEffects | Admission webhook dry-run compatibility | Webhook sideEffects, owner, dry-run behavior |
| Mutation không xuất hiện | No matching webhook, selector/version, defaulting | Webhook matching, dry-run object, admission policy |
| Mutation xuất hiện hai lần | Mutator thiếu idempotency/reinvocation | Webhook code, reinvocation policy, object diff |
| Một namespace pass, namespace khác deny | NamespaceSelector, PSA labels, RBAC/quota khác | So namespace labels, bindings, quotas |

### 17.3. Lệnh quan sát read-only

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deploy,rs,pods -o wide

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe deployment DEPLOYMENT_NAME

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe replicaset REPLICASET_NAME

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context=kind-lab-k8s \
  get namespace APP_NAMESPACE --show-labels
```

Thay `APP_NAMESPACE/DEPLOYMENT_NAME/REPLICASET_NAME` bằng đối tượng thực có quyền đọc. Nếu ReplicaSet có `FailedCreate` do policy, **không có Pod mới để `kubectl logs`**; lấy Events và policy message.

### 17.4. Đừng vô hiệu admission để chữa lỗi ứng dụng

Khi gặp webhook outage hoặc policy deny production, các lựa chọn cần đi qua incident/change process:

- Xác minh owner của policy và scope thật.
- Kiểm tra webhook availability, TLS, endpoints, quota/timeouts.
- Rollback **bản policy/webhook** lỗi theo change ownership.
- Sử dụng cơ chế break-glass **được thiết kế trước** nếu tổ chức có.
- Chọn ngoại lệ hẹp, có thời hạn và audit khi business thật sự cần.
- Không chuyển `failurePolicy: Ignore` cho mọi webhook, gỡ `enforce` trên toàn cluster hoặc cấp cluster-admin hàng loạt.

Nếu lỗi do YAML không đáp ứng quy tắc hợp lý, sửa workload manifest chứ không hạ mức bảo mật của cluster.

## 18. Thiết kế và rollout admission policy an toàn

### 18.1. Bắt đầu từ yêu cầu, không từ một biểu thức deny

Ví dụ policy “mọi Pod phải non-root” cần trả lời:

- Áp lên Pod CREATE, UPDATE hay cả controller templates?
- Linux và Windows có cùng schema/securityContext không?
- Có system workloads hoặc CSI/Network agents cần ngoại lệ?
- Ai kiểm soát namespace labels và object labels?
- RuntimeClass, user namespace, init/sidecar containers có được xét không?
- Nếu webhook unavailable, fail-open hay fail-closed theo rủi ro?
- Triển khai policy ở staging trước hay có canary namespaces?
- Làm sao kiểm chứng một Deployment mới và một rollout trên workload cũ?
- Có audit log để giải thích deny và rollback được không?
- Policy có tác động tới automation/HPA/Job controllers không?

Một policy “bắt tất cả Pod trong cluster” thường có blast radius lớn hơn tưởng tượng, kể cả các controllers của Kubernetes.

### 18.2. Lộ trình từ quan sát tới enforce

```mermaid
flowchart TD
    A["Inventory object/namespace và policy scope"] --> B["Chọn cơ chế: PSA / CEL / Webhook"]
    B --> C["Canary namespace và positive/negative tests"]
    C --> D["Warn / Audit: thu bằng chứng vi phạm"]
    D --> E{"Violation hợp lệ đã được xử lý?"}
    E -->|Chưa| F["Sửa image/templates, xét ngoại lệ hẹp"]
    F --> D
    E -->|Rồi| G["Enable Deny/enforce có phê duyệt"]
    G --> H["Observe API latency, webhook errors, controller FailedCreate"]
    H --> I{"SLO / rollout ổn?"}
    I -->|Không| J["Rollback từ source of truth"]
    I -->|Có| K["Mở rộng rollout theo pha"]
```

Đối với webhook thuần không có built-in warn/audit action giống VAP/PSA, đội platform có thể xây **chế độ quan sát riêng**, audit-only policy hoặc staging canary; không coi `failurePolicy: Ignore` là một cách “warn mode” hoàn chỉnh, vì explicit deny vẫn bị deny.

### 18.3. Phân chia ownership

| Thành phần | Owner hợp lý | Trách nhiệm |
| --- | --- | --- |
| PSA labels/policy | Platform/security cùng namespace owner | Phạm vi enforce, exemptions, rollout |
| ValidatingAdmissionPolicy/Binding | Platform/security | CEL logic, actions, match scope, version |
| Webhook configuration | Platform | TLS, Service, match/failure policies |
| Webhook service/controller | Platform hoặc team cung cấp policy | HA, metrics, timeout, availability |
| Workload manifests | Application team | Đáp ứng chính sách, probes, rollback |
| RBAC/Authn | Security/platform/IAM | Identity, quyền API, audit |
| Monitoring | Platform/SRE | API errors, latency, denied requests, outage alerts |
| Production exceptions | Security/change owner | Approval, TTL, audit, thu hồi |

### 18.4. Chỉ số cần quan sát

- Tỷ lệ/số lượng requests admission bị từ chối theo policy/namespace/resource.
- Webhook latency, timeout, 5xx, Service endpoints unavailable.
- API server request duration/availability, đặc biệt CREATE/UPDATE Pod/Deployment.
- `FailedCreate` Events của ReplicaSets/Jobs/DaemonSets.
- Tỷ lệ rollout fail, Pod Pending do các nguyên nhân khác và thời gian phục hồi.
- Số policy exceptions, tuổi ngoại lệ, ai đã phê duyệt.
- Tỷ lệ rules/labels không match ngoài dự kiến.
- Sự trôi cấu hình giữa GitOps/rendered manifest và object sau mutation.

Tên metrics cụ thể có thể thay đổi theo phiên bản control plane/adapter. Khi tích hợp Prometheus, đọc metrics thực của hệ thống thay vì hardcode một tên từ tài liệu không khớp cluster.

### 18.5. Policy có thể ảnh hưởng scheduling, storage và autoscaling gián tiếp

- **Pod scheduling:** admission reject Pod → scheduler chưa nhận Pod để đặt node.
- **HPA:** HPA tăng desired replicas nhưng ReplicaSet tạo Pod bị admission deny → không scale-out thực.
- **Jobs/CronJobs:** Job được tạo nhưng Pod bị deny → batch có thể thất bại/hết deadline.
- **Storage:** PVC admission/quota deny → controller/CSI không có claim hợp lệ để provision.
- **Service/Ingress:** API chấp nhận Service/Ingress nhưng data plane controller có thể chưa reconcile.
- **RBAC:** quyền `create` được cấp nhưng policy vẫn deny spec.
- **NetworkPolicy:** Pod được tạo hợp lệ vẫn có thể bị chặn kết nối do network policy.

**Phân chia đúng tầng lỗi** là điều kiện để xử lý sự cố nhanh, không mở quyền không cần thiết.

## 19. Bài tập và tình huống tự đánh giá

### Bài 1 — Sắp xếp luồng API

Hãy sắp xếp: authenticate, authorize, mutate, validate, persist, controller reconcile, kubelet chạy container. Ở giai đoạn nào một webhook có thể thêm label? Ở đâu image pull mới xảy ra?

### Bài 2 — RBAC hay admission?

User có `create pods` trong namespace nhưng tạo Pod `privileged: true` bị từ chối. Giải thích vì sao cấp ClusterRoleBinding mới có thể không giải quyết vấn đề và những object/Events cần kiểm tra.

### Bài 3 — Read requests có qua admission không?

Một team muốn dùng ValidatingAdmissionPolicy để từ chối `GET secrets` của developer. Vì sao cơ chế đó không đúng? Hãy chọn RBAC và audit hợp lý.

### Bài 4 — PATCH có phải webhook operation không?

Một `kubectl apply` cập nhật Deployment hiện có. Trong `ValidatingWebhookConfiguration.rules.operations`, bạn nên match `PATCH` hay `UPDATE`? Điều gì thay đổi nếu object được tạo mới?

### Bài 5 — Deployment Created, Pod FailedCreate

Deployment được lưu, ReplicaSet có `FailedCreate: violates PodSecurity`, không có Pod mới. Hãy xác định các API writes riêng và lệnh điều tra theo thứ tự; vì sao `kubectl logs` không giúp ích?

### Bài 6 — Mutation và Validation

Một mutating webhook thêm `owner-team=platform`, validating webhook yêu cầu label này. Điều gì có thể xảy ra nếu mutator không match namespace, timeout hoặc tạo label sai? Vì sao các webhooks cần idempotency?

### Bài 7 — Server dry-run không phải apply

Client dry-run thành công, server dry-run bị từ chối do quota; apply thật sẽ diễn ra thế nào nếu điều kiện không đổi? Server dry-run thành công có bảo đảm Pod Running không?

### Bài 8 — SideEffects và dry-run

Một webhook cũ khai báo side effects không phù hợp, server dry-run bị API từ chối. Vì sao không nên bỏ `--dry-run=server` hoặc ép webhook có side effects chạy? Thiết kế webhook an toàn hơn như thế nào?

### Bài 9 — FailurePolicy

So sánh `failurePolicy: Fail` và `Ignore` khi webhook **timeout** và khi webhook **trả explicit deny**. Vì sao Ignore không phải một cơ chế warn-only?

### Bài 10 — Một namespace có policy, namespace khác không

Hai namespace cùng deploy một Pod manifest, một bên bị webhook deny. Nêu những nguyên nhân từ `namespaceSelector`, PSA labels, webhook matching, quota/RBAC hoặc exemptions; thiết kế hai phép kiểm chứng đối chứng.

### Bài 11 — ObjectSelector có rủi ro bypass

Webhook chỉ match Pods có `metadata.labels.enforce=true` nhưng developer có quyền tạo/sửa labels. Vì sao đây có thể không phải security boundary đủ mạnh? Đề xuất cách quản trị selector tốt hơn.

### Bài 12 — CEL ValidatingAdmissionPolicy

Thiết kế VAP bắt buộc ConfigMap có label `team`, Binding chỉ chọn namespace lab và actions `Warn/Audit`. Khi nào cân nhắc chuyển sang `Deny`? Vì sao VAP và Binding là resource cấp cluster cần quyền cao?

### Bài 13 — Rootfs RO và Pod Security Restricted

Một Pod đạt PSA Restricted nhưng vẫn có `readOnlyRootFilesystem: false`. Có nhất thiết là bug của PSA không? Nếu tổ chức yêu cầu rootfs RO, nên dùng cơ chế bổ sung nào và rollout ra sao?

### Bài 14 — Webhook timeout gây outage

Webhook fail-closed match tất cả Pod CREATE, Service endpoint không còn Ready. HPA tăng replicas và một node chết, nhưng Pod mới không được tạo. Viết runbook gồm API error, webhook deployment, TLS, endpoints, SLO, rollback và exception có kiểm soát.

### Bài 15 — Không có warning ở Lab C

Bạn gắn `pod-security.kubernetes.io/warn=restricted` trên lab namespace, server dry-run Pod thiếu securityContext không báo warning. Hãy liệt kê các giả thuyết (PSA unavailable, exemptions, config/version, policy ngoài PSA, client output) mà không sửa global admission.

### Bài 16 — Controller ngoài ý muốn

Một webhook mutate mọi ConfigMap và tự gọi API tạo một ConfigMap khác khi được gọi. Những nguy cơ recursion, side effects, dry-run, latency và API load nào tồn tại? Kiến trúc an toàn hơn là gì?

### Bài 17 — Audit vs Enforce

Một chính sách mới cấm Pods thiếu image digest. Team muốn bật `Deny` trên toàn cluster ngay. Thiết kế plan inventory, warn/audit/canary, exceptions, controller workloads, cost và rollback theo pha.

### Bài 18 — Phân loại ba lỗi

(A) `User X cannot create deployments`, (B) `admission webhook denied because required label missing`, (C) Deployment tạo được nhưng Pod `ImagePullBackOff`. Với mỗi lỗi, chỉ ra tầng cần sửa, ai là owner và một lệnh kiểm chứng.

### Bài 19 — Admission và DELETE/finalizers

DELETE PVC được API chấp nhận nhưng PVC ở `Terminating` do protection finalizer. Có phải webhook deny không? Hãy phân biệt admission DELETE với deletion lifecycle, data owner và reclaim policy.

### Bài 20 — Thiết kế rubric xác minh

Đề xuất kết quả **VERIFIED / FAILED / INCONCLUSIVE** cho một workflow: render YAML → client dry-run → server dry-run → apply → GET object → controller Events → Pod Ready. Không đánh dấu VERIFIED nếu chưa được kiểm chứng ở những tầng mà bài test tuyên bố.

## 20. Tổng kết và tài liệu tham khảo

- **Admission nằm trong API write path sau authentication và authorization, trước khi request được chấp nhận và lưu**. Mutation trước validation, sau đó controller mới reconcile trạng thái.
- **Admission không kiểm soát GET/LIST/WATCH như request ghi**. Quyền đọc thuộc authorization/RBAC và audit, không phải ValidatingAdmissionWebhook thông thường.
- **CREATE/UPDATE/DELETE/CONNECT** là các operation match của webhook. Một HTTP PATCH tương ứng admission UPDATE, không có webhook operation PATCH riêng.
- **Mutating admission thay đổi object**; **validating admission cho phép/từ chối**. Defaulting/schema validation và controller updates cũng có thể làm object khác manifest.
- **Built-in admission** bao gồm NamespaceLifecycle, ServiceAccount, LimitRanger, ResourceQuota và PodSecurity tùy cluster.
- **PSA** dùng enforce/warn/audit theo namespace; **PSS Restricted không tự bắt rootfs read-only**.
- **Dynamic webhooks** chạy đồng bộ qua HTTPS; quan trọng là Service/TLS/timeout/matching/sideEffects/failurePolicy và idempotency.
- **`failurePolicy: Ignore` chỉ xử lý lỗi invocation/evaluation phù hợp, không ghi đè explicit deny**.
- **ValidatingAdmissionPolicy/CEL** cho phép một số validation khai báo không cần server webhook riêng nhưng vẫn cần Binding/actions/scope và quản trị cluster.
- **Server dry-run đi qua server-side checks/admission thích hợp nhưng không persist**. Thành công dry-run không đồng nghĩa controller sẽ tạo Pod Ready.
- **Deployment tạo được không bảo đảm Pod được tạo**: Pod do ReplicaSet tạo có admission riêng; đọc ReplicaSet Events khi gặp FailedCreate.
- **Vận hành an toàn:** quan sát/warn/audit trước deny diện rộng, kiểm soát selectors và group permissions, có owner/SLO/rollback, chỉ thử trong namespace riêng và dọn theo ownership.

### Tài liệu Kubernetes chính thức

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — API Overview](https://kubernetes.io/docs/reference/using-api/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Kubernetes — Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run)
