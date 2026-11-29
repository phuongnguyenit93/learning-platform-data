# ServiceAccount mặc định và cấp danh tính riêng theo ứng dụng

## 1. Vấn đề: hai Pod chạy được nhưng có nên dùng chung danh tính?

Một nhóm triển khai ba thành phần Kubernetes: frontend chỉ trả HTML, worker đọc một ConfigMap chứa feature flags, và controller nội bộ cần đọc trạng thái một số Pod. Cả ba Pod đều được tạo thành công mà manifest không có `serviceAccountName`. Khi kiểm tra, cả ba đang chạy với **ServiceAccount `default` của namespace**. Một developer nhận xét: “Pod đã có danh tính Kubernetes rồi, cứ dùng `default` cho đơn giản.”

Đây là quyết định dễ gây rủi ro. Kubernetes **gán danh tính mặc định cho Pod**, nhưng danh tính đó không đồng nghĩa có quyền phù hợp, cũng không có nghĩa mọi ứng dụng nên dùng chung quyền. Nếu sau này ai đó gắn một RoleBinding có quyền đọc Secrets vào `default`, **mọi Pod trong namespace dùng ServiceAccount này** có thể hưởng quyền đó. Một ứng dụng bị xâm nhập có thể sử dụng credential gắn trong Pod để yêu cầu Kubernetes API trong phạm vi quyền được cấp.

Nguyên tắc phù hợp hơn là **cấp một ServiceAccount riêng cho mỗi ứng dụng hoặc nhóm workload có cùng yêu cầu quyền**, cấp RBAC tối thiểu và chỉ mount token API khi cần.

Bài thuộc chương **Danh tính và xác thực** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối danh tính của Pod với Deployment, namespace, Kubernetes API, RBAC, Secret, Service, networking, workload lifecycle, giám sát và khắc phục sự cố theo nguyên tắc **desired state** và vận hành an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ServiceAccount là gì và khác tài khoản người dùng/nhóm trong hệ thống IAM.
2. Mô tả cách Pod nhận `default` ServiceAccount khi không khai báo `serviceAccountName`.
3. Phân biệt **identity**, **authentication**, **authorization** và ảnh hưởng của Role/RoleBinding.
4. Nêu dạng định danh Kubernetes `system:serviceaccount:<namespace>:<name>` và các nhóm tương ứng.
5. Hiểu token hiện đại kiểu **projected, bounded, có thời hạn** và lý do không sử dụng token Secret dài hạn theo thói quen cũ.
6. Quyết định khi nào dùng `automountServiceAccountToken: false` trên Pod hoặc ServiceAccount.
7. Cấp danh tính riêng và quyền `get` một ConfigMap duy nhất cho ứng dụng, không cấp quyền rộng cho `default`.
8. Kiểm chứng sự khác biệt giữa Pod dùng `default`, Pod dùng ServiceAccount riêng và Pod không mount token.
9. Chẩn đoán `Unauthorized` (401), `Forbidden` (403), token sai audience, token hết hạn, API unreachable, RBAC sai scope.
10. Thiết kế quy trình chuyển workload sang ServiceAccount riêng, audit và rollback an toàn.

> **Giới hạn an toàn:** Không chỉnh RoleBinding/ClusterRoleBinding của namespace production, không dùng `cluster-admin` để làm lab, không in/copy ServiceAccount token vào terminal, Git, chat hoặc log. Lab dùng duy nhất namespace riêng `identity-sa-lab` và ConfigMap chứa dữ liệu giả. Nếu admission hoặc RBAC của cluster không cho phép một bước, ghi nhận và dừng thay vì cố vượt quyền.

## 2. ServiceAccount là danh tính của workload, không phải người dùng

### 2.1. ServiceAccount là tài nguyên namespaced

`ServiceAccount` là Kubernetes object tên và namespace xác định một **danh tính không phải con người** để một Pod/workload tương tác với Kubernetes API hoặc tích hợp với cơ chế xác thực được cấu hình tương ứng.

Ví dụ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments
```

Danh tính này được Kubernetes API nhận diện dưới dạng:

```text
system:serviceaccount:payments:payments-api
```

Các nhóm thông thường bao gồm:

```text
system:serviceaccounts
system:serviceaccounts:payments
system:authenticated
```

Một policy RoleBinding có thể áp lên đúng ServiceAccount, nhưng cũng có thể áp lên **cả nhóm**. Vì vậy khi chẩn đoán quyền, không chỉ tìm RoleBinding trỏ trực tiếp tới tên SA; cần xét cả quyền được gán qua nhóm và ClusterRoleBindings nếu được phép đọc.

### 2.2. ServiceAccount khác human identity

| Loại danh tính | Thường dùng bởi | Nguồn credential | Đặc điểm |
| --- | --- | --- | --- |
| Người dùng/nhóm | Engineer, CI operator được xác thực | OIDC, client certificate, kubeconfig/credential plugin | Quản qua IdP/IAM và policy tổ chức |
| ServiceAccount Kubernetes | Pod/controller chạy workload | Projected ServiceAccount token qua TokenRequest hoặc cách cấp token được phê duyệt | Namespace/name gắn với Kubernetes workload |
| Cloud workload identity | Pod gọi cloud API | Federation của token SA sang IAM cloud, nếu nền tảng cấu hình | Phải có mapping/trust/role cloud riêng |
| Application identity | Service gọi service khác | mTLS, JWT/OAuth hoặc cơ chế ứng dụng | Không tự phát sinh từ Kubernetes RBAC |

**ServiceAccount không phải User object Kubernetes để quản lý nhân viên.** Việc tạo SA `payments-api` cũng không tạo user ở cloud provider hoặc cấp quyền gọi database.

### 2.3. Một ServiceAccount có thể được nhiều Pod sử dụng

Một ServiceAccount không tương ứng một-một với Pod. Nhiều replica trong một Deployment có thể dùng cùng `serviceAccountName`; mỗi Pod có projected token gắn với chính Pod đó theo cơ chế hiện đại.

Điều này phù hợp nếu các replica có **cùng quyền tối thiểu**. Nhưng nếu frontend không cần Kubernetes API còn worker cần đọc ConfigMap, dùng một SA có quyền chung cho cả hai là **mở rộng bề mặt tấn công**. Nên tách danh tính khi yêu cầu quyền khác nhau.

### 2.4. Namespace là ranh giới tên của ServiceAccount

Pod có thể tham chiếu ServiceAccount bằng **tên trong cùng namespace**. Không có cú pháp tiêu chuẩn kiểu `serviceAccountName: other-namespace/reader` để dùng SA từ namespace khác.

Tuy nhiên, một RoleBinding trong namespace đích có thể tham chiếu ServiceAccount **ở namespace nguồn** làm subject để cấp quyền truy cập tài nguyên namespace đích. Đây là cấp quyền **cross-namespace qua RBAC**, không phải Pod dùng SA khác namespace. Chỉ làm khi có yêu cầu kiến trúc, quyền và kiểm soát cụ thể.

## 3. ServiceAccount `default`: cơ chế tự gán và giới hạn

### 3.1. Mỗi namespace thông thường có một SA tên `default`

Khi một namespace mới được tạo, Kubernetes ServiceAccount controller thông thường tạo `ServiceAccount/default` trong namespace đó. Việc tạo có tính bất đồng bộ nên ngay sau khi tạo namespace, SA có thể chưa xuất hiện tức thời.

Kiểm tra:

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccount default -o yaml
```

Thay `APP_NAMESPACE` bằng namespace đã xác nhận. Nếu chưa có, kiểm tra namespace và controller trạng thái thay vì tự tạo `default` trên namespace hệ thống.

### 3.2. Pod không khai báo `serviceAccountName` dùng `default`

Manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: shop
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

Sau admission, nếu Pod được tạo hợp lệ trong namespace `shop`, `spec.serviceAccountName` thông thường là `default`.

```mermaid
flowchart LR
  POD["Pod frontend không ghi serviceAccountName"] --> ADM["ServiceAccount admission"]
  ADM --> SA["shop / ServiceAccount default"]
  SA --> ID["Identity: system:serviceaccount:shop:default"]
  ID --> RBAC["API authorization theo quyền được bind"]
```

**Không viết `serviceAccountName` không đồng nghĩa chạy “không có danh tính Kubernetes”.** Trong Pod hiện đại thông thường, danh tính mặc định còn có thể được cấp token qua projected volume, trừ khi automount bị tắt hoặc admission/platform policy thay đổi hành vi.

### 3.3. `default` không tự có quyền admin

Trong cluster dùng RBAC chuẩn và không có grant mở rộng, `default` **không mặc nhiên được quyền đọc Secrets, tạo Deployment hay quản lý tất cả Pod**. Nó có thể truy cập một số endpoint API discovery theo quyền của các nhóm `system:authenticated`, nhưng **không** nên suy điều đó thành quyền đọc workload.

Tuy nhiên, quyền thực tế có thể thay đổi do:

- RoleBinding trong namespace trỏ `default` hoặc nhóm `system:serviceaccounts:<namespace>`.
- ClusterRoleBinding trỏ SA hoặc nhóm `system:serviceaccounts`/`system:authenticated`.
- Authorization webhook, ABAC hoặc admission policy mà nền tảng sử dụng.
- Các tích hợp/extension cấp quyền bên ngoài Kubernetes RBAC.

**Không coi “default SA hiện tại không có quyền” là một cam kết vĩnh viễn.** Quyền có thể mở rộng khi người khác sửa RoleBindings.

### 3.4. Rủi ro khi gắn quyền vào `default`

Giả sử ba workload trong namespace `shop` đều dùng `default`. Một nhóm tạo RoleBinding cho `default` với quyền `get/list secrets` để một controller chạy nhanh.

Hệ quả: ứng dụng frontend, worker không liên quan và controller dùng cùng SA **cùng được hưởng quyền** đó. Một container bị khai thác có thể truy vấn các Secret mà trước đây nó không cần.

**Lựa chọn tốt hơn:** tạo `ServiceAccount/secret-reader` chỉ cho controller cần thiết, giới hạn resource/verb/namespace và đặt `serviceAccountName` trên Pod template của controller. Giữ `default` không có grant đặc biệt.

## 4. Đường đi authentication và authorization của Pod tới API server

### 4.1. Danh tính không tự tạo quyền

```mermaid
flowchart LR
  APP["Container trong Pod"] --> TOK["Projected SA token"]
  TOK --> API["Kubernetes API server"]
  API --> AUTHN{"Authentication: token hợp lệ?"}
  AUTHN -->|Không| R401["HTTP 401 Unauthorized"]
  AUTHN -->|Có| AUTHZ{"Authorization: RBAC/webhook cho phép?"}
  AUTHZ -->|Không| R403["HTTP 403 Forbidden"]
  AUTHZ -->|Có| REQUEST["Thực hiện API request"]
```

- **Identity:** Pod đang đại diện cho SA nào?
- **Authentication:** Token này có hợp lệ, đúng issuer/audience/thời hạn/binding không?
- **Authorization:** Danh tính đã xác thực có quyền `verb` trên `resource` trong `namespace` hay không?
- **Admission:** Sau authn/authz, request được phép ở cấp API có thể còn trải qua các policy/admission trước khi ghi resource.

Một HTTP `403` khi token hợp lệ thường có nghĩa SA đã được nhận diện nhưng **không được cấp quyền** cho hành động ấy. HTTP `401` thường gợi ý thiếu/sai/hết hạn token hoặc vấn đề authentication. Đường mạng/TLS hỏng có thể gây timeout/connection errors **không phải** HTTP 401/403.

### 4.2. Hình thức identity trong audit và RBAC

Ví dụ Pod chạy với `ServiceAccount/data-reader` thuộc namespace `analytics` được API nhận diện:

```text
user:   system:serviceaccount:analytics:data-reader
groups: system:serviceaccounts
        system:serviceaccounts:analytics
        system:authenticated
```

API audit logs (nếu có và được phép đọc) có thể dùng identity này để xác định ai đã gọi `get configmaps` hoặc `list pods`. Không log bearer token vào báo cáo sự cố; token là credential chứ không phải chuỗi để đối chiếu bằng mắt.

### 4.3. Kubernetes RBAC là quyền trên resource/verb

Một quyền RBAC thường gồm:

- `apiGroups`: ví dụ `""` cho core resources `pods`, `configmaps`, `secrets`.
- `resources`: loại object.
- `verbs`: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`…
- `resourceNames` nếu muốn giới hạn một vài object theo tên và verb hỗ trợ.
- Phạm vi namespace khi gắn bằng RoleBinding hay cấp cluster khi gắn ClusterRoleBinding.

Cần nhớ `get` một ConfigMap **không** tự cấp `list` tất cả ConfigMaps. Trường `resourceNames` giới hạn GET theo tên, nhưng với `list/watch` phải hiểu thêm field-selector semantics; trong lab chỉ cấp `get` để tránh nhầm.

## 5. Cấp ServiceAccount riêng cho từng ứng dụng

### 5.1. Vì sao cấp riêng khi nhu cầu khác nhau?

| Workload | Cần Kubernetes API? | Thiết kế danh tính |
| --- | --- | --- |
| Frontend tĩnh | Không | SA ít quyền; `automountServiceAccountToken: false` |
| Worker đọc một ConfigMap | Có, chỉ `get` theo tên | `worker-config-reader` + Role/RoleBinding giới hạn |
| Controller quan sát Pod | Có, `get/list/watch pods` theo scope | SA riêng cho controller, quyền review kỹ |
| Job chỉ xử lý file CSV trong PVC | Không | SA ít quyền, không automount token |
| Operator cấp cluster | Có thể cần cluster-scope theo chức năng | SA riêng, ClusterRole review từng quyền; không tự cấp `cluster-admin` |

Một SA riêng không tự làm ứng dụng an toàn nếu RoleBinding quá rộng. Sự khác biệt quan trọng là **danh tính rõ ràng + quyền tối thiểu + token exposure tối thiểu + audit**.

### 5.2. Manifest SA và quyền `get` ConfigMap đúng tên

Ví dụ chính xác trong namespace `identity-sa-lab`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-config-reader
  namespace: identity-sa-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-sa-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-feature-flags"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-config-reader-binding
  namespace: identity-sa-lab
subjects:
  - kind: ServiceAccount
    name: app-config-reader
    namespace: identity-sa-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
```

Phân tích:

1. `app-config-reader` là SA của ứng dụng, **không** phải tên user.
2. Role chỉ cho `get` **một ConfigMap** tên `public-feature-flags`, không cho `list configmaps`, không cho `get secrets`.
3. RoleBinding trỏ đúng SA qua `subjects[]`, nằm ở namespace chứa tài nguyên cần truy cập.
4. Không grant bất kỳ quyền ứng dụng nào cho `default`.
5. `automountServiceAccountToken: true` ở SA là một lựa chọn để minh họa API client trong lab; production chỉ bật khi app thực cần API token.

Nếu application không cần gọi API, không nên cấp sẵn Role chỉ để “dự phòng”. Mở quyền theo nhu cầu đã xác nhận và audit.

### 5.3. `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`

| Tài nguyên | Phạm vi bản thân | Dùng khi nào |
| --- | --- | --- |
| `Role` | Namespace | Định nghĩa quyền trên namespaced resources thuộc phạm vi |
| `RoleBinding` | Namespace | Cấp quyền Role hoặc ClusterRole **trong namespace của binding** |
| `ClusterRole` | Cluster | Định nghĩa rule có thể dùng cluster-wide hoặc tái sử dụng |
| `ClusterRoleBinding` | Cluster | Cấp ClusterRole trên toàn phạm vi phù hợp, có thể tác động nhiều namespace |

Một `ClusterRole` được gắn bằng **RoleBinding** có thể giới hạn quyền namespaced theo namespace của RoleBinding; **không tự biến binding thành cluster-wide**. Ngược lại, `ClusterRoleBinding` có thể là thay đổi quyền lớn, cần review kỹ.

### 5.4. Tham chiếu SA trong Pod/Deployment

Pod trực tiếp:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-client
  namespace: identity-sa-lab
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: true
  containers:
    - name: client
      image: python:3.12-alpine
      command: ["python", "-c", "print('client starting')"]
```

Đoạn này minh họa `serviceAccountName` và automount; Pod đơn không có controller tự khôi phục.

Với Deployment, đặt SA ở **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker
  namespace: identity-sa-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: worker
  template:
    metadata:
      labels:
        app: worker
    spec:
      serviceAccountName: app-config-reader
      automountServiceAccountToken: true
      containers:
        - name: worker
          image: example.invalid/worker:version
```

`example.invalid/worker:version` là image giả, **không apply** manifest này. Điều cần học là vị trí `spec.template.spec.serviceAccountName`; không đặt field ở `Deployment.spec.serviceAccountName`.

### 5.5. SA phải tồn tại trước khi Pod sử dụng

Nếu Pod tham chiếu `app-config-reader` nhưng namespace không có SA này, việc tạo Pod có thể bị admission từ chối. Đừng khắc phục bằng việc bỏ `serviceAccountName` để “quay về default” khi ứng dụng cần quyền riêng; hãy tạo SA/RoleBinding đúng kế hoạch trước khi rollout workload.

Tên SA của Pod **không được đổi trực tiếp trên Pod đã tạo** theo cách rollout thông thường. Để chuyển Deployment từ `default` sang SA riêng, sửa **Pod template** để Deployment tạo Pod mới qua rolling update, theo dõi rollout và rollback nếu cần.

## 6. ServiceAccount token: projected, ngắn hạn và giới hạn audience

### 6.1. Cách token đi vào Pod hiện đại

Kubernetes thường dùng **projected ServiceAccount token volume** được kubelet quản lý, với token cấp qua cơ chế `TokenRequest` và gắn với vòng đời Pod. Token được mount tại đường dẫn chuẩn:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
├── token
├── ca.crt
└── namespace
```

Thực tế volume thường tên giống `kube-api-access-xxxxx` trong Pod spec, kết hợp `serviceAccountToken` projection, ConfigMap CA và Downward API. Tên volume là generated, **không nên hardcode** trong automation.

- `token` là credential bearer; ai lấy được token hợp lệ có thể gọi API với quyền SA tương ứng.
- `ca.crt` giúp client kiểm tra TLS certificate của Kubernetes API.
- `namespace` chứa tên namespace của Pod.
- Kubelet có thể tự làm mới token hết hạn/đến thời điểm xoay vòng.
- Token thường có thời hạn và được ràng buộc với Pod; khi Pod bị xóa, token bound với nó mất hiệu lực theo cơ chế tương ứng.

**Không coi token hiện đại là chuỗi vĩnh viễn** để copy vào ConfigMap, environment variable, source code hay external ticket.

### 6.2. TokenRequest và audience

TokenRequest có thể tạo token với:

- `audiences[]`: dịch vụ nhận token dự định là ai.
- `expirationSeconds`: yêu cầu thời gian sống, có thể bị API server giới hạn/điều chỉnh.
- `boundObjectRef`: ràng buộc với đối tượng như Pod theo API/controller.
- Identity tương ứng SA đã cấp.

Ví dụ **projection minh họa** cho một relying party bên ngoài Kubernetes API:

```yaml
# Trích đoạn Pod.spec; không phải manifest hoàn chỉnh
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: false
  volumes:
    - name: external-identity
      projected:
        sources:
          - serviceAccountToken:
              path: external-token
              audience: inventory.internal.example
              expirationSeconds: 3600
  containers:
    - name: app
      image: example.invalid/app:version
      volumeMounts:
        - name: external-identity
          mountPath: /var/run/identity
          readOnly: true
```

**Chỉ minh họa:** một token audience `inventory.internal.example` được thiết kế cho dịch vụ đó, **không tự có hiệu lực để gọi Kubernetes API**. Dịch vụ external phải kiểm chứng issuer, audience, chữ ký và vòng đời/token binding theo tích hợp thực. Nếu dùng cloud workload identity, còn cần cấu hình federation/IAM riêng.

### 6.3. Vì sao token Secret dài hạn không còn là mặc định?

Trên Kubernetes hiện đại (từ những thay đổi quanh v1.24), việc tạo ServiceAccount mới **không còn mặc định tự tạo một Secret token dài hạn** như các phiên bản cũ. Token dựa trên TokenRequest/projected volume là cách được khuyến nghị cho phần lớn workload.

Có thể vẫn gặp:

- Cluster/SA cũ có Secret token kiểu legacy.
- Token Secret được tạo thủ công theo một quy trình tương thích.
- Những hệ thống chưa chuyển khỏi credential dài hạn.
- Cơ chế kiểm soát/vô hiệu hóa token legacy thay đổi theo phiên bản Kubernetes.

Vì vậy, **`kubectl get sa ... -o yaml` có `secrets: []` hoặc không liệt kê Secret token không có nghĩa Pod không có token**. Hãy xem Pod spec/projected volumes theo quyền đọc và configuration thực tế.

### 6.4. `kubectl create token` và nguy cơ lộ credential

Cú pháp phổ biến của Kubernetes:

```bash
# MINH HỌA CÚ PHÁP; KHÔNG CHẠY TRONG LAB NÀY.
kubectl -n identity-sa-lab create token app-config-reader --duration=10m
```

Lệnh thường **in credential vào stdout**. Không dán output vào chat, terminal recording, shell history mở rộng, CI log hoặc ticket; không chạy khi không có nhu cầu và quyền `create serviceaccounts/token` phù hợp.

Lab sau **không dùng lệnh này**. Thay vào đó, client trong Pod đọc projected token **trong bộ nhớ**, gọi API qua TLS và chỉ in HTTP status — không in token hay nội dung ConfigMap.

### 6.5. Rotation và ứng dụng chạy lâu

Một ứng dụng đọc token một lần lúc khởi động rồi giữ trong memory vô hạn có thể gặp `401` khi token hết hạn hoặc bị thay. Dùng Kubernetes client library với **in-cluster configuration** hoặc cơ chế đọc lại token/projection để xoay vòng an toàn.

Không tự disable expiration hoặc chuyển sang Secret dài hạn chỉ để tránh sửa ứng dụng. Cần xem version client library, cách refresh credential và failure/retry behavior.

## 7. `automountServiceAccountToken`: tắt token khi không cần

### 7.1. Hai vị trí có thể cấu hình

Trên ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-client
  namespace: shop
automountServiceAccountToken: false
```

Trên Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: static-web
  namespace: shop
spec:
  serviceAccountName: no-api-client
  automountServiceAccountToken: false
  containers:
    - name: web
      image: nginx:stable-alpine
```

**Quy tắc ưu tiên:** nếu Pod đặt `automountServiceAccountToken` tường minh, **giá trị ở Pod được ưu tiên** so với ServiceAccount. Nếu Pod không đặt, giá trị ở SA có thể được dùng; nếu cả hai không đặt, cơ chế thông thường là automount token.

### 7.2. Tắt automount không xóa identity của Pod

Pod vẫn có `serviceAccountName` và vẫn được admission/controller nhận diện theo SA. `automountServiceAccountToken: false` nhằm **không tự đưa Kubernetes API token tiêu chuẩn vào container**.

Nó **không tự**:

- Xóa SA hoặc thu hồi Role/RoleBinding đã cấp.
- Chặn kết nối mạng TCP tới Kubernetes API server.
- Xóa credential khác mà ứng dụng tự cung cấp.
- Ngăn một token projection **được khai báo tường minh** với audience riêng.
- Vô hiệu tất cả cơ chế cloud workload identity của mọi nền tảng.

Nếu ứng dụng không cần Kubernetes API, vừa **không cấp quyền**, vừa **tắt automount** để giảm khả năng credential bị lấy trộm khi container bị xâm nhập.

### 7.3. Khi nào nên bật token?

| Workload | Quyết định điển hình | Lưu ý |
| --- | --- | --- |
| Static frontend hoặc API chỉ nhận HTTP | `automountServiceAccountToken: false` | Không cần gọi Kubernetes API để phục vụ request |
| Operator/controller Kubernetes | Bật token cho SA riêng | RBAC tối thiểu, audit và client library hỗ trợ rotation |
| Job xử lý batch chỉ đọc PVC/data file | Thường tắt | Không mặc định cần quyền list Pod hay Secrets |
| Pod dùng Kubernetes API để đọc ConfigMap động | Bật cho SA reader riêng | Chỉ get/watch đúng resource theo nhu cầu |
| Pod dùng federation với cloud IAM | Theo tài liệu nền tảng, có thể dùng projection audience riêng | Không đồng nghĩa bật automount API token mặc định |
| Pod đang debug lỗi auth | Không tự bật token/Role rộng | Ghi nhận cause, dùng test namespace/SA được phép |

Không ghi “mọi Pod phải automount false” một cách máy móc: Pod thực sự gọi Kubernetes API sẽ cần credential tương ứng. Mục tiêu là **ít credential cần thiết nhất**.

## 8. RBAC tối thiểu: cấp vừa đủ, kiểm tra đúng quyền

### 8.1. Vai trò của `RoleBinding`

Một RoleBinding gắn một subject với một Role hoặc ClusterRole. Ví dụ trong lab, `app-config-reader` chỉ được `get configmaps/public-feature-flags` tại `identity-sa-lab`.

Hệ quả dự kiến trong cluster dùng RBAC và không có grant mở rộng:

| Danh tính | `get public-feature-flags` | `get private-config` | `list configmaps` |
| --- | --- | --- | --- |
| `identity-sa-lab/app-config-reader` | **200 / cho phép** | **403 / từ chối** | **403 / từ chối** |
| `identity-sa-lab/default` | **403 / từ chối** | **403 / từ chối** | **403 / từ chối** |

Đây là **kỳ vọng khi kiểm thử sạch**, không phải lời hứa tuyệt đối cho cluster có ClusterRoleBinding/webhook cấp quyền rộng. Nếu `default` bất ngờ nhận HTTP 200, phải điều tra **quyền đã cấp**, không sửa bài bằng cách tạo thêm permission.

### 8.2. Không cấp `get secrets` chỉ để đọc ConfigMap

Secrets và ConfigMaps là tài nguyên khác nhau:

- `get configmaps` không tự cho `get secrets`.
- `get secrets` có thể làm lộ credential/password/private key.
- `list/watch secrets` có thể trả dữ liệu nhạy cảm trên phạm vi lớn.
- `create pods`, `exec pods` hoặc sửa workload có thể là một đường leo quyền gián tiếp nếu không có ranh giới bổ sung.
- `create rolebindings` hoặc `escalate/bind` có thể ảnh hưởng quyền cao hơn.

Không cấp `cluster-admin` hoặc một ClusterRole “view everything” chỉ để ứng dụng đọc một ConfigMap.

### 8.3. Cách suy từ yêu cầu sang RBAC

Ví dụ ứng dụng thực sự chỉ cần một giá trị ConfigMap lúc khởi động:

1. Hỏi liệu có thể **mount ConfigMap dưới dạng volume/env** mà không cần gọi Kubernetes API hay không.
2. Nếu không cần watch/get động, **không cấp token API** chỉ để đọc dữ liệu vốn có thể mount.
3. Nếu phải truy vấn runtime, tạo SA riêng, Role `get` đúng resource name và namespace.
4. Nếu cần `watch`/`list`, hiểu giới hạn RBAC `resourceNames` và field selectors; không thêm verb mà chưa review.
5. Xác minh behavior bằng client dùng SA thật, không chỉ nhìn YAML.

**Một cách giải quyết tốt hơn có thể là không cần quyền Kubernetes API.** ConfigMap volume trong Pod được kubelet thiết lập theo cơ chế control plane, không đồng nghĩa container cần token và RBAC get ConfigMap.

### 8.4. Không chỉ dựa vào một RoleBinding

Khi phân tích effective permissions, còn phải xem:

- Các RoleBindings khác trong namespace.
- ClusterRoleBindings áp lên SA hoặc nhóm SA.
- Quyền cấp qua `system:authenticated`.
- Hệ thống authorization ngoài RBAC nếu cluster bật.
- Admission policy có thể chặn một request dù RBAC cho phép.

Với quyền đọc hạn chế, đội platform/security có thể cung cấp báo cáo hiệu lực quyền. **Đừng giả định** mọi thứ chỉ có trong Role/RoleBinding của bài lab.

## 9. ImagePullSecrets và danh tính gọi cloud API: những điểm dễ nhầm

### 9.1. ImagePullSecrets không phải RBAC cho ứng dụng

Một ServiceAccount có thể có `imagePullSecrets`, ví dụ:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: image-reader
  namespace: shop
imagePullSecrets:
  - name: registry-credentials
automountServiceAccountToken: false
```

Ở đây, credential dùng để **kubelet pull image từ registry** theo cấu hình. Nó không tự cấp quyền Kubernetes API `get secrets` cho process trong container, và `automountServiceAccountToken: false` không đồng nghĩa image pull sẽ bị vô hiệu.

Tuy nhiên, registry credentials vẫn là dữ liệu nhạy cảm; kiểm soát ai được tạo Pod sử dụng SA, quyền quản lý Secret và registry. Không đặt credential trong manifest bài học.

### 9.2. Kubernetes SA không tự trở thành cloud IAM role

Nếu workload cần gọi object storage, managed database hoặc message queue của cloud:

- Có thể sử dụng workload identity federation/OIDC theo nền tảng.
- Cần cấu hình trust giữa issuer token của cluster và IAM cloud.
- Cần gán role/policy cloud tối thiểu cho danh tính workload.
- Có thể cần projected token với audience đặc thù.
- Cần xác minh client SDK/credential rotation và quyền mạng.

**Tạo một Kubernetes ServiceAccount không tự cấp quyền truy cập S3/GCS/Blob storage.** Đây là một lớp identity integration riêng, không được suy từ RBAC `RoleBinding`.

### 9.3. Token audience phải khớp bên nhận

Token có audience dành cho hệ external không nên được chấp nhận tùy tiện bởi Kubernetes API nếu API không thuộc audience đó. Ngược lại, external service không nên nhận token mặc định cho Kubernetes API nếu không kiểm tra audience của mình.

Điều này ngăn token được cấp cho mục tiêu A dễ bị tái sử dụng ở mục tiêu B. Đọc tài liệu nền tảng về issuer, audience, JWT verification, JWKS/discovery và token lifetime trước khi tích hợp.

## 10. Lab A — Quan sát ServiceAccount `default` (chỉ đọc)

Lab A không sửa cluster. Cần quyền đọc Pod/ServiceAccount trong namespace dev/lab và biết context thật. Các lệnh giả định context `kind-lab-k8s`: **thay bằng context thực tế đã phê duyệt**.

### 10.1. Xác nhận context và quyền

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i get serviceaccounts \
  -n APP_NAMESPACE
kubectl --context=kind-lab-k8s auth can-i get pods \
  -n APP_NAMESPACE
```

Thay `APP_NAMESPACE`. `kubectl auth can-i` **không có `--as`** ở đây chỉ đánh giá quyền của **người đang dùng kubectl**, không phải quyền của ServiceAccount chạy trong Pod.

### 10.2. Đọc `default` và một Pod đã có

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccount default -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'
```

Chỉ thay tên Pod khi có quyền đọc. Nếu `automountServiceAccountToken` không xuất hiện trong Pod spec, đó là field **chưa đặt trực tiếp**; cần xem SA/admission mặc định, không diễn giải là `false`.

### 10.3. Nhận diện projected volume mà không xem token

Trong `kubectl get pod -o yaml`, có thể thấy:

```yaml
# Trích đoạn Pod sau admission; tên volume chỉ minh họa
spec:
  serviceAccountName: default
  volumes:
    - name: kube-api-access-abcd1
      projected:
        sources:
          - serviceAccountToken:
              expirationSeconds: 3607
              path: token
          - configMap:
              name: kube-root-ca.crt
          - downwardAPI:
              items:
                - path: namespace
                  fieldRef:
                    fieldPath: metadata.namespace
```

Thứ tự/chi tiết fields phụ thuộc phiên bản cluster. **Không chạy `cat /var/run/secrets/kubernetes.io/serviceaccount/token`** và không dán credential vào báo cáo.

Nếu không có projected token, kiểm tra `automountServiceAccountToken`, admission policy và cách Pod được tạo trước khi quy lỗi. Với workload không cần API, không có token có thể là trạng thái **mong muốn**.

### 10.4. Ghi kết quả Lab A

```text
Context / namespace:
Pod / owner / serviceAccountName:
ServiceAccount mặc định có tồn tại không:
Pod có automountServiceAccountToken explicit không:
SA có automountServiceAccountToken explicit không:
Có projected token volume không (chỉ metadata):
Ứng dụng có thực sự cần Kubernetes API không:
Các RoleBindings cho SA/nhóm đã được platform xác minh chưa:
Kết luận về identity, credential exposure và quyền:
```

Không xem chỉ một Pod là đại diện cho tất cả workload namespace; một Deployment khác có thể chỉ định SA riêng.

## 11. Lab B — Tạo danh tính riêng và kiểm chứng quyền bằng HTTP 200/403

Đây là lab chính. Tạo một namespace riêng, hai ConfigMap **không chứa dữ liệu nhạy cảm**, một ServiceAccount riêng, Role/RoleBinding giới hạn và hai Pod API client. Mỗi Pod dùng Python chuẩn để gửi request HTTPS tới API server **từ trong Pod**, chỉ in status code, **không in token hoặc nội dung ConfigMap**.

### 11.1. Điều kiện preflight

- Cluster dev/lab sử dụng RBAC hoặc cơ chế authorization có khả năng kiểm chứng tương đương.
- Bạn có quyền tạo Namespace, ConfigMap, ServiceAccount, Role, RoleBinding và Pod trong namespace lab.
- Pod có đường HTTPS tới `kubernetes.default.svc` theo network policy của cluster.
- Image `python:3.12-alpine` có thể pull; lab không dùng privileged Pod.
- Namespace `identity-sa-lab` mới, không có workload/RoleBinding của người khác.
- Không có ClusterRoleBinding/webhook mở quyền quá rộng cho `default` hoặc toàn bộ ServiceAccounts; nếu có, negative control cần được đánh giá lại và điều tra.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s create namespace identity-sa-lab
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create serviceaccounts
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create roles.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create pods
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccount default
```

Nếu namespace đã tồn tại, **dừng** và xác minh ownership trước khi dùng; không dùng `apply` để ghi đè resource trong namespace của người khác.

### 11.2. Manifest hai ConfigMap và SA/RBAC

Lưu file `identity-sa-access.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-feature-flags
  namespace: identity-sa-lab
data:
  version: "v1"
  rolloutEnabled: "false"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: private-config
  namespace: identity-sa-lab
data:
  example: "not-sensitive-lab-data"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-config-reader
  namespace: identity-sa-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-sa-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-feature-flags"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-config-reader-binding
  namespace: identity-sa-lab
subjects:
  - kind: ServiceAccount
    name: app-config-reader
    namespace: identity-sa-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
```

Đây là **các resource được phép tạo trong namespace lab** nếu preflight đạt; không có ClusterRoleBinding, không chỉnh `default`, không cấp quyền Secrets hoặc Pods.

Áp dụng:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-access.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-access.yaml
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccounts,roles,rolebindings,configmaps
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe role read-one-configmap
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe rolebinding app-config-reader-binding
```

**Lưu ý:** `get configmaps` chỉ kiểm tra object tồn tại theo quyền của người đang chạy kubectl, không chứng minh SA nào được phép. Phải chạy Pod với token của SA thật để kiểm chứng.

### 11.3. Script kiểm tra API **không in token**

Lưu file `identity-sa-script.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-access-check-script
  namespace: identity-sa-lab
data:
  check.py: |
    import os
    import ssl
    import sys
    from pathlib import Path
    from urllib.error import HTTPError
    from urllib.request import Request, HTTPSHandler, ProxyHandler, build_opener

    root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
    token = (root / "token").read_text(encoding="utf-8").strip()
    context = ssl.create_default_context(cafile=str(root / "ca.crt"))
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    namespace = "identity-sa-lab"
    expected_public = int(os.environ["EXPECT_PUBLIC"])
    cases = [
        ("public-feature-flags", expected_public),
        ("private-config", 403),
    ]
    passed = True

    for name, expected in cases:
        url = (
            "https://kubernetes.default.svc/api/v1/namespaces/"
            + namespace + "/configmaps/" + name
        )
        request = Request(
            url, headers={"Authorization": "Bearer " + token}
        )
        try:
            with opener.open(request, timeout=10) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        except Exception as error:
            print("Transport/client error:", type(error).__name__)
            sys.exit(2)

        print(name + ": HTTP " + str(status)
              + " (expected " + str(expected) + ")")
        if status != expected:
            passed = False

    print("RBAC_API_TEST=" + ("PASS" if passed else "FAIL"))
    sys.exit(0 if passed else 1)
```

Script chỉ đọc token **bên trong Pod** và dùng ngay trong HTTPS request. Không in token, nội dung ConfigMap hoặc HTTP Authorization header; cũng không ghi credential ra file tạm. `ProxyHandler({})` tránh chuyển request nội bộ qua proxy từ environment không chủ ý.

**Quan trọng:** Mã chạy trong container vẫn giữ token trong bộ nhớ và gửi nó đến Kubernetes API hợp lệ. Đó là cách sử dụng credential bình thường, không phải bảo đảm container tuyệt đối an toàn; vì vậy chỉ dùng trên cluster lab, với SA có quyền tối thiểu.

### 11.4. Hai Pod dùng hai ServiceAccount

Lưu `identity-sa-client-pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dedicated-sa-check
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: dedicated
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-client
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: EXPECT_PUBLIC
          value: "200"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: script
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: script
      configMap:
        name: api-access-check-script
---
apiVersion: v1
kind: Pod
metadata:
  name: default-sa-check
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: default
spec:
  # Không khai báo serviceAccountName:
  # ServiceAccount admission sử dụng SA "default" của namespace.
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-client
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: EXPECT_PUBLIC
          value: "403"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: script
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: script
      configMap:
        name: api-access-check-script
```

**Điểm đối chứng chính:** Hai Pod chạy **cùng script và image**, chỉ khác ServiceAccount thực tế và giá trị expected. Cả hai dùng projected token hợp lệ, nên HTTP 200/403 phân biệt quyền truy cập API theo identity thay vì phụ thuộc lỗi không mount token.

Đặt `automountServiceAccountToken: true` tường minh ở hai Pod test để đảm bảo script có token mặc dù SA namespace có thể được cấu hình automount khác. Đây là **bật token có chủ đích trong lab**; không nên sao chép máy móc vào mọi ứng dụng production.

### 11.5. Áp manifest và thu kết quả

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-script.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-script.yaml

kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-client-pods.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-client-pods.yaml

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod default-sa-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Chờ hai Pod đạt phase `Succeeded` hoặc `Failed` rồi đọc logs; chúng là Pod `restartPolicy: Never` nên không phải Deployment:

```bash
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check default-sa-check
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  logs pod/dedicated-sa-check -c api-client
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  logs pod/default-sa-check -c api-client
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod default-sa-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

Nếu Pod đang Pending/ContainerCreating, chưa có exit code để đọc; kiểm tra `describe pod` và Pod Events. Không biến thông báo `NotFound` hoặc `ImagePullBackOff` thành kết luận RBAC.

### 11.6. Kết quả mong đợi

Pod dùng **SA riêng**:

```text
public-feature-flags: HTTP 200 (expected 200)
private-config: HTTP 403 (expected 403)
RBAC_API_TEST=PASS
```

Pod dùng **SA default**:

```text
public-feature-flags: HTTP 403 (expected 403)
private-config: HTTP 403 (expected 403)
RBAC_API_TEST=PASS
```

| API action | Dedicated SA | Default SA | Bằng chứng |
| --- | --- | --- | --- |
| GET ConfigMap `public-feature-flags` | 200 | 403 | Role chỉ bind dedicated SA |
| GET ConfigMap `private-config` | 403 | 403 | Không có allow rule trong lab |
| Pod phase | Succeeded nếu code kiểm tra đạt | Succeeded nếu code kiểm tra đạt | Script trả exit 0 |
| Token output | Không in | Không in | Logs chỉ chứa status |

**Không suy từ mẫu này rằng mọi cluster mặc định có cùng kết quả.** Nếu default SA nhận 200, cần xem ClusterRoleBindings/group permissions hoặc authorization khác. Nếu cả hai nhận 401, kiểm tra token mount/authentication/audience; nếu request timeout/TLS lỗi, kiểm tra API Service/DNS/CA/network policy.

### 11.7. Vì sao hai Pod không cần `kubectl create token`?

ServiceAccount admission/kubelet cung cấp projected token cho mỗi Pod theo configuration. Script chỉ dùng token **trong Pod** để gọi API và không phải cấp token từ máy người học. Đây là đường kiểm tra gần hơn với ứng dụng thực tế và tránh copy bearer token qua môi trường bên ngoài.

## 12. Lab C — Tắt automount nhưng giữ nguyên danh tính ServiceAccount

Lab này chứng minh **không tự mount token** khác với **không có ServiceAccount identity**. Có thể thực hiện sau Lab B trong cùng namespace.

### 12.1. Pod không cần Kubernetes API

Lưu `identity-sa-no-token.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-no-api-token
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: no-token
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
```

Pod vẫn dùng `app-config-reader`. Nhưng vì `automountServiceAccountToken: false`, Kubernetes không tự mount API token mặc định tại đường dẫn tiêu chuẩn.

### 12.2. Áp và kiểm tra **sự vắng mặt** của token

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-no-token.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-no-token.yaml

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  wait --for=condition=Ready pod/app-no-api-token \
  --timeout=180s

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod app-no-api-token \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  exec pod/app-no-api-token -c sleeper -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "UNEXPECTED: API token path exists"; exit 1; else echo "EXPECTED: API token not automounted"; fi'
```

Kỳ vọng:

```text
app-config-reader
false
EXPECTED: API token not automounted
```

**Giới hạn:** Kết quả chứng minh đường token **tự mount mặc định** không tồn tại trong Pod lab. Nó không chứng minh Pod không thể có credential khác hoặc không kết nối được TCP tới API server. `RoleBinding` của `app-config-reader` vẫn tồn tại; để thu hồi quyền thật phải sửa/xóa grant đúng quy trình.

### 12.3. So sánh ba trạng thái

| Pod | `serviceAccountName` | Automount API token | Quyền RBAC gắn với SA |
| --- | --- | --- | --- |
| `dedicated-sa-check` | `app-config-reader` | Bật trong Pod | Có quyền get một ConfigMap |
| `default-sa-check` | `default` | Bật trong Pod | Không được grant quyền lab |
| `app-no-api-token` | `app-config-reader` | **Tắt** trong Pod | Vẫn có RBAC của `app-config-reader`, nhưng không có API token tự mount |

Tắt automount giúp giảm bề mặt lộ credential; cấp SA riêng giúp giới hạn và audit identity; RBAC giúp giới hạn hành động. **Ba cơ chế bổ sung nhau, không thay thế nhau.**

## 13. `kubectl auth can-i` và giới hạn khi kiểm chứng quyền của SA

### 13.1. Lệnh không có `--as` kiểm tra người đang dùng kubectl

```bash
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmaps
```

Lệnh này kiểm tra **principal của kubeconfig**, không phải `app-config-reader` hoặc `default`. Nếu người vận hành là admin, kết quả `yes` không chứng minh ứng dụng cũng có quyền.

### 13.2. Impersonation khi được phép

Người có quyền Kubernetes **impersonate** tương ứng có thể kiểm tra:

```bash
# Chỉ dùng khi được phê duyệt quyền impersonation;
# nếu Forbidden, không tự nâng quyền.
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmap/public-feature-flags \
  --as=system:serviceaccount:identity-sa-lab:app-config-reader

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmap/public-feature-flags \
  --as=system:serviceaccount:identity-sa-lab:default
```

Đây là một cách hỏi authorization bằng **user impersonation**, có thể bị từ chối nếu người chạy không có quyền impersonate hoặc thiếu quyền liên quan. Không cấp `cluster-admin` hay quyền `impersonate` rộng chỉ để lab pass.

### 13.3. Vì sao Pod HTTP test có giá trị khác?

- `auth can-i --as` kiểm tra quyết định authorization theo danh tính giả lập trong phạm vi quyền impersonation, **không** chứng minh Pod có token còn hạn.
- HTTP test **từ Pod thật** qua projected token kiểm tra thêm token issuance, TLS tới API, authentication và authorization.
- HTTP test thành công **không** chứng minh một workload production khác có network policy, runtime hoặc API server endpoint giống lab.
- Token mount/rotation và RBAC là các thành phần độc lập cần điều tra riêng.

Nên kết hợp static review, `auth can-i` khi được phép và hành vi thực tế từ Pod test an toàn.

## 14. Xử lý lỗi authentication/authorization

### 14.1. Ma trận triệu chứng

| Triệu chứng | Nguồn đáng kiểm tra | Cách xử lý an toàn |
| --- | --- | --- |
| Pod báo SA không tồn tại | `spec.serviceAccountName`, namespace, SA lifecycle | Tạo SA đúng namespace trước Pod; không bỏ về default tùy tiện |
| Pod chạy với `default` ngoài dự kiến | Pod/Deployment template thiếu `serviceAccountName` | Sửa template, rollout kiểm soát |
| Pod thiếu file token | `automountServiceAccountToken` ở Pod/SA, admission, volume projection | Chỉ bật khi API client thực sự cần |
| API trả HTTP 401 | Token thiếu/hết hạn/sai audience/issuer/binding, client giữ token cũ | Kiểm tra token projection config, rotation, authn logs; không in token |
| API trả HTTP 403 | Role/RoleBinding/ClusterRoleBinding thiếu quyền, admission/authorization khác | Xác định verb/resource/namespace; cấp tối thiểu |
| API timeout | DNS Service `kubernetes.default.svc`, NetworkPolicy, CNI, API endpoint | Phân biệt network với auth; không mở all egress vô cớ |
| TLS certificate verify failed | CA/projected bundle không phù hợp, proxy interception | Sửa CA/API endpoint; không dùng `-k` hay insecureSkipVerify |
| `kubectl auth can-i` trả yes nhưng Pod bị 403 | Lệnh đang kiểm tra human principal, SA/group khác | Dùng đúng impersonation có quyền hoặc Pod test |
| `default` đọc được ConfigMap không mong muốn | RoleBinding/ClusterRoleBinding cho `default` hoặc nhóm rộng | Audit effective permissions, thu hẹp grants theo change process |
| Pod mới không có quyền dù RoleBinding tồn tại | Subject namespace/name sai, roleRef sai, binding ở namespace khác | Kiểm tra metadata, subject và scope |
| Pod token có nhưng Service bên ngoài từ chối | Audience/issuer/federation mapping sai | Kiểm tra relying party và trust config |
| Token Secret không còn tự được tạo | Cluster hiện đại dùng TokenRequest/projected tokens | Không tạo Secret token dài hạn chỉ để trở lại hành vi cũ |
| HTTP 200 tới ConfigMap nhưng app vẫn fail | App parsing/config logic, credential khác, API rate limits | Kiểm tra app logs và dependency tiếp theo |
| Tắt automount nhưng app cần Kubernetes API | Deployment bị đổi config làm mất credential | Khôi phục đúng SA/token theo least privilege và rollout an toàn |
| Token bị leak qua logs/CI | Debug vô tình in credential | Thu hồi/rotate theo quy trình incident, xóa/redact logs theo policy |

### 14.2. Runbook mười bước

1. **Đúng context/namespace?** Ghi Pod name, owner, UID và thời điểm xảy ra lỗi.
2. **Pod đang dùng SA nào?** Đọc `spec.serviceAccountName`, Deployment Pod template và SA tồn tại.
3. **Automount được bật/tắt ra sao?** Đọc cả Pod và ServiceAccount, ưu tiên Pod khi explicit.
4. **Token hiện diện đúng theo thiết kế?** Xem projected volume metadata hoặc kiểm tra **chỉ sự tồn tại**, không đọc token content.
5. **Network/TLS hoạt động?** DNS `kubernetes.default.svc`, Service/network policy và CA.
6. **Phân biệt HTTP 401 và 403.** 401 thường là authn; 403 thường là authz/admission.
7. **Tìm quyền cụ thể thiếu:** API group, resource, subresource, verb, namespace, name.
8. **Kiểm tra grant có hiệu lực:** Role, RoleBinding, ClusterRoleBinding và group permissions; có thể có webhook authorization.
9. **Sửa source of truth và rollout:** SA/Role/RoleBinding/Pod template đúng owner, không patch admin tạm trên production.
10. **Xác minh sau sửa:** hành vi từ Pod, Kubernetes audit/Events, ứng dụng readiness và rollback nếu mở quyền rộng hơn dự kiến.

### 14.3. Các lệnh đọc an toàn

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccounts -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get roles,rolebindings
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe pod dedicated-sa-check
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Nếu có quyền đọc cluster bindings, đội platform/security có thể kiểm tra quyền gán cho nhóm `system:serviceaccounts`. Worker/app owner không nên tự dùng `kubectl get secrets -o yaml` hoặc in token chỉ để chẩn đoán.

### 14.4. Ghi nhận incident mà không tiết lộ credential

```text
Context / namespace / Pod UID:
Deployment/Pod template version:
ServiceAccount name:
Automount value at Pod / SA:
Có projected token metadata không:
API endpoint / target verb-resource-name:
HTTP status hoặc network/TLS error:
Role / RoleBinding / ClusterRoleBinding liên quan:
Authorization group/namespace scope:
Điều kiện khác (admission, NetworkPolicy, token audience):
Cách sửa qua source of truth:
Kết quả kiểm chứng sau sửa:
```

**Không ghi bearer token, raw Authorization header, secret data hoặc kubeconfig chứa credential** vào ticket/report.

## 15. Bảo vệ ServiceAccount trong production

### 15.1. Áp dụng nguyên tắc quyền tối thiểu

- Tạo SA riêng cho ứng dụng có nhu cầu API khác nhau.
- Không bind quyền ứng dụng vào SA `default` chỉ vì ít thao tác.
- Nếu ứng dụng cần một ConfigMap, cấp `get` đúng tên; đừng cấp `list secrets`.
- Ưu tiên `RoleBinding` theo namespace; chỉ dùng ClusterRoleBinding khi thực sự cần cluster scope.
- Review group grants; một ClusterRoleBinding cho `system:serviceaccounts` có thể tác động rất rộng.
- Đặt `automountServiceAccountToken: false` cho những container/Pod không cần API token.
- Hạn chế người có quyền tạo Pod/exec vào Pod dùng SA đặc quyền; các quyền đó có thể trở thành đường sử dụng token của SA.
- Dùng admission/policy để bảo vệ tên SA và yêu cầu token mount nếu tổ chức cần.
- Audit thay đổi RoleBindings và identity sử dụng API; theo dõi quyền bất thường.

### 15.2. Lớp phòng vệ khi Pod bị xâm nhập

Nếu attacker chiếm được container đang mount token, attacker có thể dùng token để gọi API trong phạm vi credential và quyền cho phép. Rào chắn nên gồm:

```mermaid
flowchart LR
  ATT["Container compromise"] --> TOKEN{"Có token API tự mount?"}
  TOKEN -->|Không| S1["Giảm một đường credential exposure"]
  TOKEN -->|Có| SA["Danh tính ServiceAccount riêng"]
  SA --> RBAC["RBAC least privilege"]
  RBAC --> API["API audit + admission + network policy"]
  API --> DET["Detection / credential rotation / incident response"]
```

Không có một cơ chế nào thay thế mọi cơ chế khác. `automount false` giảm credential mặc định; RBAC giảm quyền nếu token lộ; Pod Security, NetworkPolicy, admission, monitoring và secret handling giảm nguy cơ tổng thể.

### 15.3. Token audience/expiration và credential hygiene

- Không tạo/ghi token dài hạn nếu không có yêu cầu tương thích được phê duyệt.
- Không copy token từ Pod này sang Pod khác; bounded token có vòng đời/ràng buộc riêng.
- Không lưu token trong ConfigMap, image layer, Dockerfile hoặc CI artifacts.
- Dùng client library hỗ trợ rotation; không giữ token cũ vô hạn.
- Với external integrations, dùng audience riêng và federation an toàn, không để cloud SDK đoán credential sai.
- Khi phát hiện lộ token, xử lý theo incident policy: giảm quyền, thu hồi credential/bound Pod nếu cần, kiểm tra audit và tác động; **đừng** chỉ xóa một file log rồi coi như hết rủi ro.

### 15.4. Có thể không cần token API dù cần ConfigMap

Nếu frontend chỉ cần feature flags tại startup, mount ConfigMap:

```yaml
# Trích đoạn Pod.spec cho ứng dụng không gọi Kubernetes API
spec:
  serviceAccountName: static-app
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/app:version
      volumeMounts:
        - name: flags
          mountPath: /etc/app/flags
          readOnly: true
  volumes:
    - name: flags
      configMap:
        name: public-feature-flags
```

Đây là **đoạn trích**, không phải Pod hoàn chỉnh. Ứng dụng đọc file được mount, không cần làm `GET configmaps` qua API. Kiểm tra cơ chế cập nhật ConfigMap volume và cách ứng dụng reload nếu cần; environment variable từ ConfigMap thường không tự cập nhật trong process khi ConfigMap thay đổi.

## 16. Chuyển Deployment từ `default` sang SA riêng an toàn

### 16.1. Quy trình thay đổi

Một kế hoạch với workload production:

1. Inventory workloads hiện dùng `default` và API operations thật sự cần.
2. Phân tích audit/metrics để biết calls đến Kubernetes API; không cấp quyền từ suy đoán.
3. Tạo SA riêng, Role/RoleBinding tối thiểu **trước** khi đổi Pod template.
4. Nếu workload không cần API, xét `automountServiceAccountToken: false` ngay từ staging.
5. Kiểm tra manifest dry-run, đúng namespace/subject/roleRef.
6. Thử ở staging bằng API client thực, có negative tests cho quyền ngoài phạm vi.
7. Sửa `Deployment.spec.template.spec.serviceAccountName` và automount trong GitOps/Helm.
8. Rollout có kiểm soát và theo dõi Pod creation, readiness, API 401/403, app SLO.
9. Rollback Pod template nếu application mất quyền cần thiết; không lập tức grant cluster-admin.
10. Sau migration, review bindings cũ của `default` và thu hồi **chỉ khi** không còn workload hợp lệ phụ thuộc chúng.

### 16.2. Tránh hai controller cùng quản replica/Pod template

Deployment controller tạo Pod từ template; thay `serviceAccountName` trực tiếp trên Pod hiện hữu không phải cách migration an toàn. Cần thay template để rollout, tránh chỉnh Pod đã chạy và tránh thay đổi thủ công bị GitOps ghi đè.

Với StatefulSet/Job/CronJob, vị trí SA cũng nằm dưới Pod template tương ứng; nhưng hành vi rollout/replace workload khác Deployment. Cần hiểu job đang chạy có thể tiếp tục dùng SA cũ đến khi Pod kết thúc.

### 16.3. Rollback và mở quyền tạm

Nếu rollout với SA mới gây `403`:

- Đọc đúng verb/resource/namespace bị từ chối.
- Xác nhận có phải application thay đổi API calls hay role thiếu.
- Cân nhắc cấp allow rule **tối thiểu**, được review, hoặc rollback template.
- Không thay `RoleBinding` của `default` để “chữa tất cả Pod”.
- Không xóa hết token mount/SA đang dùng nhằm thử lại trên production.

Nếu quyền sai gây gián đoạn, rollback cần khôi phục chức năng nhưng không mở bề mặt bảo mật vượt yêu cầu.

## 17. Dọn dẹp namespace lab có kiểm soát

Chỉ cleanup nếu namespace `identity-sa-lab` **được tạo riêng cho bài** và không có dữ liệu/workload của người khác.

Kiểm tra trước:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods,serviceaccounts,roles,rolebindings,configmaps
kubectl --context=kind-lab-k8s get namespace identity-sa-lab
```

Nếu đúng owner và được phép dọn toàn bộ tài nguyên namespaced:

```bash
kubectl --context=kind-lab-k8s delete namespace identity-sa-lab
```

**Cảnh báo:** Xóa namespace yêu cầu xóa **mọi resource namespaced bên trong**, không chỉ những resource của bài. Nếu namespace đã dùng chung, **không xóa**; chỉ dọn đúng ConfigMap, Pod, Role, RoleBinding và SA bài đã xác minh ownership.

**Không xóa** `ServiceAccount/default` hoặc sửa ClusterRoleBinding/ServiceAccount controller cấp cluster để cleanup. Các resource cluster-wide không được lab tạo ra.

## 18. Bài tập và tình huống

### Bài 1 — Mặc định không có nghĩa vô danh

Một Pod không khai báo `serviceAccountName` nhưng chạy bình thường. Nó dùng identity nào? Vì sao không nên kết luận Pod không có credential API? Cần xem hai field nào để kiểm tra automount?

### Bài 2 — Quyền của `default` bị mở rộng

Ba Deployment cùng dùng `default`. Một developer bind quyền `get/list secrets` cho `default` để sửa worker. Phân tích ảnh hưởng đến frontend và một job không liên quan. Đề xuất thiết kế SA/RoleBinding thay thế.

### Bài 3 — HTTP 401 và 403

Pod có token auto-mounted nhưng gọi API trả `401`. Pod khác dùng SA riêng, GET ConfigMap trả `403`. Các lớp lỗi và bước chẩn đoán khác nhau thế nào? Vì sao không nên sửa cả hai bằng cách cấp `cluster-admin`?

### Bài 4 — Pod override SA automount

`ServiceAccount/reader` có `automountServiceAccountToken: false`, nhưng Pod chọn SA ấy và đặt `automountServiceAccountToken: true`. Pod có thể được auto-mount token không? Field nào ưu tiên?

### Bài 5 — RBAC theo tên resource

Role chỉ cho `get configmaps/public-feature-flags`. App thực hiện `get configmaps/private-config` và `list configmaps`. Dự đoán các kết quả theo RBAC chuẩn. Nếu app cần watch thay vì get, những giới hạn của `resourceNames` phải xem xét?

### Bài 6 — Tắt token nhưng giữ quyền

Một Pod có `serviceAccountName: app-config-reader` và `automountServiceAccountToken: false`. Nó còn dùng SA nào? RBAC của SA có bị xóa không? Nếu container có một credential khác, automount false bảo đảm điều gì và không bảo đảm điều gì?

### Bài 7 — Cloud identity không tự xuất hiện

Một Pod có SA `payments-worker` và RoleBinding đọc ConfigMap. Nó có tự gọi object storage cloud được không? Hãy mô tả thêm federation, audience, cloud IAM policy và SDK credential handling cần thiết.

### Bài 8 — Secret token cũ và TokenRequest

Một ứng dụng legacy đòi `ServiceAccount.secrets[0].name` để lấy bearer token dài hạn. Trên cluster hiện đại, field này rỗng. Điều đó có nghĩa Pod không thể dùng Kubernetes API không? Hãy đề xuất chuyển sang projected token và token rotation.

### Bài 9 — Kiểm thử impersonation

`kubectl auth can-i get configmaps` trả `yes` với kubeconfig admin, nhưng Pod chạy SA `worker` nhận 403. Vì sao hai kết quả không mâu thuẫn? Khi nào `--as=system:serviceaccount:...` hữu ích và cần quyền gì?

### Bài 10 — Quyền nhóm quá rộng

Một ClusterRoleBinding trỏ `system:serviceaccounts` và cấp quyền `list secrets`. Vì sao mọi SA, kể cả SA mới của namespace test, có thể bị ảnh hưởng? Hãy đề xuất điều tra và kế hoạch thu hẹp không làm hỏng controllers hợp lệ.

### Bài 11 — Token không được in trong lab

Hãy giải thích vì sao script lab dùng `ssl.create_default_context`, đọc token trong bộ nhớ, không log Authorization header, có hai ConfigMap đối chứng và so sánh HTTP 200/403. Nếu Pod trả timeout, nên kiểm tra điều gì trước khi đánh giá RBAC?

### Bài 12 — ConfigMap volume thay cho API call

Một frontend chỉ cần đọc file cấu hình. So sánh (A) mount ConfigMap không token với (B) cho SA quyền `get configmaps` rồi gọi Kubernetes API. Nêu ưu/nhược, vòng đời cập nhật config và bề mặt credential exposure.

### Bài 13 — Rollout sang SA mới

Một Deployment production hiện dùng `default` với quyền rộng. Lập kế hoạch migration: thống kê API calls, tạo SA riêng và Role, cập nhật Pod template, thử staging, rollout, giám sát 401/403, rollback và thu hồi quyền cũ. Vì sao không patch trực tiếp `serviceAccountName` trên Pod đang chạy?

### Bài 14 — Thiết kế least-privilege cho ba workload

Cho ba ứng dụng: (1) nginx frontend không gọi Kubernetes API, (2) controller chỉ `watch` Pod trong namespace, (3) worker cần get một ConfigMap. Đề xuất SA, automount, Role/RoleBinding, kiểm tra dương/âm và cảnh báo audit riêng cho từng ứng dụng.

## 19. Ghi nhớ trọng tâm và tài liệu tham khảo

- **ServiceAccount là danh tính workload namespaced**. Pod không chỉ định `serviceAccountName` thông thường dùng `default` của namespace.
- **Danh tính không đồng nghĩa quyền.** Authentication xác nhận SA/token; authorization/RBAC quyết định verb/resource/namespace nào được phép.
- **`default` không mặc định có quyền admin**, nhưng bất kỳ RoleBinding/ClusterRoleBinding nào cấp cho nó hoặc nhóm SA đều có thể mở rộng quyền của nhiều Pod dùng chung.
- **Cấp ServiceAccount riêng theo nhu cầu quyền**, không cấp quyền ứng dụng rộng cho default SA để tiện chạy.
- **Role/RoleBinding namespace là lựa chọn phù hợp cho quyền namespaced tối thiểu**. `ClusterRoleBinding` có ảnh hưởng lớn hơn, chỉ dùng khi thật sự cần.
- **Token hiện đại thường là projected, có thời hạn và gắn vòng đời Pod**; việc SA không có Secret token tự tạo không đồng nghĩa Pod thiếu API credential.
- **`automountServiceAccountToken: false` giảm credential exposure**, nhưng không xóa SA, RBAC hoặc mọi đường credential khác. Pod setting ưu tiên hơn SA setting khi explicit.
- **ImagePullSecrets và cloud workload identity là các cơ chế riêng**; tạo SA không tự cấp quyền image registry, Kubernetes Secrets hoặc cloud API.
- **Không in bearer token** để debug. Đọc trạng thái SA/Pod, projected volume metadata, API status, RBAC và Events; kiểm chứng qua client trong Pod khi được phép.
- **Luôn tách expected 200 và expected 403** khi thiết kế lab authorization; nếu Pod lỗi network/TLS, kết quả chưa chứng minh RBAC.
- **Vận hành an toàn:** kiểm tra context, thay Pod template qua rollout, không tự cấp cluster-admin, có audit/rollback và cleanup đúng namespace.

### Tài liệu tham khảo

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)
- [Kubernetes — ServiceAccount Token Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection)
- [Kubernetes — ServiceAccount Token Security Improvements](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Kubernetes — Use an ImagePullSecret](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
