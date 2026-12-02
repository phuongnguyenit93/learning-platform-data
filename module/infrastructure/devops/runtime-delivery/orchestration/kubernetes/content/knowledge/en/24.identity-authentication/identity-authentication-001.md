# Phân biệt danh tính người dùng với ServiceAccount của workload

> **Chương: Danh tính và xác thực.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn**. Trọng tâm: **người dùng (human identity)** và **ServiceAccount của workload** đều có thể được API server xác thực, nhưng khác nhau về nguồn danh tính, cách cấp credential, vòng đời, phạm vi và cách phân quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **danh tính người dùng** (nhân viên, admin, tài khoản CI bên ngoài) với **ServiceAccount** được Kubernetes quản lý theo namespace.
2. Giải thích chuỗi **authentication → authorization → admission → thực thi**, hiểu tại sao xác thực thành công không đồng nghĩa có quyền thực hiện hành động.
3. Đọc `kubeconfig` ở mức cấu trúc và giải thích certificate, bearer token, OIDC/exec credential plugin; không nhầm entry `users:` của kubeconfig với đối tượng `User` trong Kubernetes API.
4. Nêu cách ServiceAccount được định danh dưới dạng `system:serviceaccount:<namespace>:<name>`, nhóm `system:serviceaccounts`, `system:serviceaccounts:<namespace>` và vai trò của `serviceAccountName` trong Pod.
5. Hiểu token ServiceAccount hiện đại thường là **projected, có thời hạn, có audience**, được API server cấp qua TokenRequest; phân biệt với legacy Secret-based token dài hạn.
6. Thiết kế RBAC tối thiểu bằng Role/RoleBinding/ClusterRole/ClusterRoleBinding, tránh cấp `cluster-admin` hoặc nhầm quyền namespace với quyền toàn cluster.
7. Kiểm soát việc tự động mount token bằng `automountServiceAccountToken`, khi nào cần token cho workload và khi nào không.
8. Thực hành lab hai ServiceAccount: một SA được phép `list pods` trong một namespace, một SA không được cấp quyền đó; so sánh phản hồi `HTTP 200/403` mà **không in token**.
9. Chẩn đoán `401 Unauthorized`, `403 Forbidden`, lỗi audience/issuer/certificate, token hết hạn, Pod bị thay hoặc RBAC gắn sai subject.
10. Phân biệt Kubernetes ServiceAccount với cloud workload identity, xác thực ứng dụng, NetworkPolicy và Service thông thường.

## 1. Mô hình tư duy: ai đang gửi request tới Kubernetes API?

Trong một cluster, có nhiều chủ thể gọi API server:

- **Người vận hành** dùng `kubectl` để xem Pod, triển khai Deployment, tra logs hoặc cập nhật NetworkPolicy.
- **GitOps controller** đồng bộ các manifest theo quyền được cấp.
- **Ứng dụng bên trong Pod** gọi Kubernetes API để watch ConfigMap, liệt kê Pod hoặc cập nhật Lease khi thực sự cần.
- **Controller và thành phần control plane** đối soát trạng thái mong muốn.
- **Kubelet/node** gọi API theo danh tính riêng, không phải luôn dùng ServiceAccount của một Pod bất kỳ.

Cùng một hành động “`GET /api/v1/namespaces/team-a/pods`” có thể được gửi bởi **nhân viên A** hoặc **ServiceAccount team-a/reader**. API server không dựa vào tên Pod hay IP của request để mặc định cấp quyền. Nó cần xác thực thông tin credential, xây dựng thông tin subject và đánh giá authorization tương ứng.

```mermaid
flowchart LR
    HUMAN["Người dùng / kubectl<br/>OIDC, client cert, exec plugin"] --> API["Kubernetes API server"]
    POD["Pod workload<br/>ServiceAccount token"] --> API
    API --> AUTHN["Authentication<br/>Xác nhận danh tính"]
    AUTHN --> AUTHZ["Authorization<br/>RBAC / cơ chế được cấu hình"]
    AUTHZ --> ADMIT["Admission<br/>validate / mutate request"]
    ADMIT --> OBJECT["Đối tượng API / controller<br/>reconcile desired state"]
```

**Authentication trả lời “Bạn là ai?”**  
**Authorization trả lời “Danh tính đó được phép làm việc này không?”**  
**Admission đánh giá/chỉnh sửa request cụ thể theo chính sách** sau khi authn/authz phù hợp, nhất là thao tác ghi. Không coi một ServiceAccount có token hợp lệ là có quyền đọc tất cả Secret hoặc tạo Deployment.

### 1.1 Một danh tính hợp lệ không phải giấy thông hành vô hạn

| Tình huống | Authentication | Authorization | Kết quả thường gặp |
|---|---|---|---|
| Người dùng có OIDC token hợp lệ, được RoleBinding cho `get pods` | Thành công | Cho phép `get` trong phạm vi phù hợp | API trả tài nguyên nếu tồn tại. |
| ServiceAccount có projected token hợp lệ nhưng không có quyền `list pods` | Thành công | Từ chối `list pods` | **403 Forbidden**. |
| Token hết hạn hoặc không được API server chấp nhận | Thất bại | Không có subject đã xác thực phù hợp | Thường **401 Unauthorized**, tùy cấu hình anonymous/authn và response. |
| Người dùng có quyền tạo Pod nhưng admission policy từ chối image | Thành công | Có quyền tạo Pod | Request vẫn bị từ chối ở admission. |
| HPA controller được phép chỉnh scale target | Thành công theo danh tính controller | Có quyền update/patch `scale` | Desired replicas thay; Pod thực vẫn phụ thuộc scheduler. |

**401 và 403 không phải định luật tuyệt đối cho mọi proxy/cluster**: API server có thể cho phép anonymous authentication, proxy upstream có thể thay đổi mã lỗi hoặc auth layer khác có thể can thiệp. Luôn xem **message, audit và request path** khi chẩn đoán.

## 2. Bảng phân biệt danh tính người dùng và ServiceAccount

| Khía cạnh | Danh tính người dùng (human / external identity) | Kubernetes ServiceAccount của workload |
|---|---|---|
| Chủ thể thường gặp | Nhân viên, SRE, admin, hệ thống CI có danh tính ngoài cluster. | Pod/Job/Deployment controller hoặc workload cần gọi Kubernetes API. |
| Nguồn định danh | IdP/OIDC, client certificate, webhook, authenticating proxy hay tích hợp được cluster cấu hình. | API object `ServiceAccount` tồn tại **trong namespace**. |
| Có đối tượng `User` API gốc để tạo bằng YAML? | **Không** có API object `User` thông thường dùng `kubectl create user`. | **Có**: `apiVersion: v1`, `kind: ServiceAccount`. |
| Phạm vi tên | Tên người dùng/UID/groups do authenticator trả về; không bị ràng buộc một namespace vì “tên user”. | Tên nằm trong namespace, ví dụ `reader` ở `team-a` khác `reader` ở `team-b`. |
| Dạng username API thường thấy | Ví dụ OIDC `alice@example.org` hoặc issuer/subject mapping cụ thể, không có format duy nhất. | `system:serviceaccount:team-a:reader`. |
| Groups | Nhóm từ IdP/cert/authenticator; thường bao gồm `system:authenticated` sau xác thực. | `system:serviceaccounts`, `system:serviceaccounts:team-a`, `system:authenticated` trong mô hình chuẩn. |
| Credential | Token IdP, client cert, plugin lấy credential ngắn hạn, cơ chế khác. | Projected token (thường JWT) cấp từ Kubernetes TokenRequest, có audience/thời hạn/binding. |
| Credential thường nằm ở đâu? | Trong kubeconfig/credential helper, không nên nhúng token cố định vào Git. | Token được mount vào Pod nếu bật automount hoặc khai báo projected volume phù hợp. |
| Vòng đời | Do IdP, CA, tổ chức và account lifecycle quản lý; quyền có thể bị thu hồi khi nhân sự rời tổ chức. | Gắn với SA namespace; token/projected token có expiry, có thể ràng buộc Pod và bị vô hiệu khi đối tượng bound bị xóa. |
| RBAC | RoleBinding/ClusterRoleBinding tham chiếu subject `User` hoặc `Group`. | RoleBinding/ClusterRoleBinding tham chiếu subject `ServiceAccount` hoặc group SA phù hợp. |
| Quyền mặc định | Phụ thuộc cấu hình cluster/RBAC và nhóm identity. | Thường rất hạn chế; **không mặc định có quyền admin** chỉ vì Pod có token. |
| Mục tiêu | Truy cập API phục vụ công việc con người hay tài khoản ngoài được quản trị. | Truy cập API từ workload với quyền tối thiểu, tách biệt từng app/controller. |
| Rủi ro chính | Token/cert bị lộ, stale offboarding, group binding quá rộng. | Token bị lấy qua container bị chiếm, tự động mount không cần thiết, nhiều Pod dùng chung SA quyền lớn. |

**Cần nhớ:** ServiceAccount cũng là một dạng **user identity trong thông tin xác thực của API server** theo nghĩa requester; nhưng nó không phải “người dùng thật” có tài khoản nhân sự. Việc một người khai báo `kind: ServiceAccount` không tạo tài khoản OIDC, và việc thêm user vào kubeconfig không tạo API ServiceAccount.

## 3. Danh tính người dùng: Kubernetes thường ủy quyền xác thực cho hệ thống bên ngoài

Kubernetes không cung cấp một tài nguyên `User` chuẩn để bạn tạo người dùng bằng manifest giống `Pod`. Thông thường, API server được cấu hình để nhận một hoặc nhiều phương thức xác thực, ví dụ:

- **OIDC/JWT** với issuer, audience và mapping claim để lấy username/groups theo cấu hình;
- **Client certificate** đã được CA thích hợp tin cậy, với ánh xạ subject từ chứng chỉ;
- **Authenticating proxy** có header danh tính đáng tin theo cấu hình;
- **Webhook/token authenticator** hoặc các phương thức identity tích hợp được hỗ trợ;
- **Exec credential plugin** trong kubeconfig lấy credential từ SSO/cloud provider theo thời điểm dùng.

Tổ chức có thể thay đổi chính sách đăng nhập mà không chỉnh sửa từng Pod/ServiceAccount. Ngược lại, việc cấp một user identity từ IdP **không tự cấp quyền Kubernetes API**: quyền vẫn phụ thuộc RBAC/authorizer.

### 3.1 Kubeconfig không phải database người dùng của cluster

Tệp `kubeconfig` gồm các mục cấu hình phía client:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: training-cluster
    cluster:
      server: https://api.training.example.test:6443
      certificate-authority: /path/to/cluster-ca.crt
users:
  - name: staff-session
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: staff-training
    context:
      cluster: training-cluster
      user: staff-session
      namespace: team-a
current-context: staff-training
```

Đây là **cấu trúc minh họa**, không phải kubeconfig dùng được: địa chỉ/CA/exec plugin đều là placeholder. Không tải hay chạy `approved-sso-helper` nếu chưa được tổ chức phê duyệt.

**Ba đối tượng trong kubeconfig:**

- `clusters[]`: endpoint API server và cấu hình tin cậy TLS.
- `users[]`: **cách client cung cấp credential**; tên entry như `staff-session` là alias phía máy client, không nhất thiết trùng username thật API server sẽ thấy.
- `contexts[]`: ghép cluster, user entry và namespace mặc định cho kubectl.

Việc chọn namespace trong context **không** tự biến người dùng thành tài khoản thuộc namespace đó hoặc cấp quyền tương ứng. Namespace mặc định chỉ giúp kubectl biết đặt yêu cầu tới đâu nếu lệnh không có `-n`.

### 3.2 Kiểm tra context nhưng không tiết lộ credential

```bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
```

`kubectl config view --minify` có thể hiển thị thông tin endpoint, certificate path và thông tin cấu hình. **Không dùng `--raw` rồi đưa kết quả vào ticket hoặc chat**: kubeconfig có thể chứa dữ liệu credential, kể cả trường nhúng certificate/key/token. Khi phải chia sẻ cấu hình, hãy **loại bỏ token, client-key, chứng chỉ cá nhân và định danh nhạy cảm**.

### 3.3 Client certificate: danh tính không phải một ServiceAccount

Khi cluster hỗ trợ xác thực client certificate, API server ánh xạ nội dung chứng chỉ như Common Name và Organization theo phương thức đó. Ví dụ cấu trúc:

```text
Client certificate:
  CN = platform-operator
  O  = example-platform-team

API server (trong mô hình xác thực client cert):
  username ~ platform-operator
  groups   ~ example-platform-team
```

Thực tế còn phụ thuộc CA cấu hình, chứng chỉ hợp lệ, expiry/revocation và chính sách cluster. Điều này **không** tạo ServiceAccount có namespace/name tương đương. Nếu rò client private key, kẻ khác có thể mạo danh người dùng theo phạm vi của chứng chỉ đến khi bị thu hồi/hết hạn và backend xác thực cập nhật.

Không khuyến nghị cấp chứng chỉ client dài hạn cho mọi nhân viên khi tổ chức có SSO/OIDC và credential ngắn hạn được kiểm soát tốt hơn.

### 3.4 OIDC: user/groups đến từ identity provider

Ví dụ người dùng đăng nhập qua IdP, nhận token với subject và group claims. API server kiểm tra issuer, audience, signature, expiry cùng mapping username/groups theo **cấu hình cluster**. Một RoleBinding có thể cấp quyền cho group `dev-team` hoặc user cụ thể.

**Không suy rằng email trong claim chính là username Kubernetes**: ánh xạ claims/username prefix có thể khác. Khi `kubectl auth can-i` trả “no”, cần phân biệt người dùng hiện được nhận thành username/groups nào và binding đang tham chiếu đúng hay sai. Chỉ đội có quyền audit/auth config mới có thể kiểm tra đầy đủ các thông tin đó.

## 4. ServiceAccount: một danh tính Kubernetes được quản lý theo namespace

ServiceAccount là API resource namespaced:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-reader
  namespace: team-a
```

Từ ServiceAccount này, API server có thể nhận diện requester dưới username:

```text
system:serviceaccount:team-a:app-reader
```

Groups thông thường của ServiceAccount đó:

```text
system:serviceaccounts
system:serviceaccounts:team-a
system:authenticated
```

**Các chuỗi `system:...` có ý nghĩa đặc biệt.** Không đặt tên người dùng bên ngoài hoặc OIDC username để mạo danh namespace system reserved; tổ chức phải cấu hình identity prefix/claim mapping tránh xung đột. Không cấp quyền rộng cho group `system:serviceaccounts` nếu ý định chỉ cho một workload.

### 4.1 Hai ServiceAccount cùng tên ở namespace khác

| Tài nguyên | Kubernetes requester username | Có là cùng danh tính? |
|---|---|---|
| `team-a/app-reader` | `system:serviceaccount:team-a:app-reader` | Không với SA ở namespace khác. |
| `team-b/app-reader` | `system:serviceaccount:team-b:app-reader` | Không. |
| `team-a/default` | `system:serviceaccount:team-a:default` | Khác `team-a/app-reader`. |

Mỗi namespace thường có ServiceAccount tên `default`. Nếu Pod không chỉ định `serviceAccountName`, Kubernetes thường gán `default` của namespace đó.

**Không nên sử dụng `default` làm danh tính admin chung** cho mọi ứng dụng. Tạo ServiceAccount riêng theo workload hoặc nhóm workload có cùng quyền, đồng thời xét quyền RBAC và quyền cloud access.

### 4.2 Pod dùng ServiceAccount nào?

Trong PodSpec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader-pod
  namespace: team-a
spec:
  serviceAccountName: app-reader
  containers:
    - name: app
      image: registry.example.test/approved-app:1.0
```

Đây chỉ là **trích đoạn ví dụ**; image domain là placeholder và Pod production còn cần resource requests, probes, securityContext, image digest, v.v.

Điều quan trọng:

- Pod và ServiceAccount phải thuộc **cùng namespace** cho việc gán bằng `serviceAccountName`.
- `serviceAccountName` chọn danh tính **của Pod** cho các lệnh gọi API bằng credential đó; không tạo một RoleBinding hay tự cấp quyền.
- ServiceAccount được đặt ở `spec.template.spec.serviceAccountName` với Deployment/DaemonSet/StatefulSet/Job template thích hợp.
- Thay đổi ServiceAccount trong Pod template thường dẫn đến **Pod mới** khi controller rollout; không kỳ vọng đổi danh tính cho một Pod đang chạy theo cách thông thường.
- Một Pod có thể gắn nhiều container; projected ServiceAccount credential thường khả dụng cho các container mà admission mount token tương ứng, nên **sidecar bị chiếm cũng có thể truy cập cùng danh tính** nếu được mount.

### 4.3 Tên ServiceAccount và Service khác nhau

Một `ServiceAccount` **không phải** Kubernetes `Service` (`ClusterIP/NodePort/LoadBalancer`):

| Khái niệm | Dùng cho | Ví dụ |
|---|---|---|
| `kind: ServiceAccount` | Danh tính workload gọi API. | `app-reader`. |
| `kind: Service` | Địa chỉ ổn định để client tìm Pod backend qua DNS/network. | `api-web:8080`. |
| `serviceAccountName` | Chọn requester identity trong PodSpec. | `team-a/app-reader` theo namespace Pod. |
| `Service.spec.selector` | Chọn Pod endpoint cho lưu lượng ứng dụng. | `app=api-web`. |

ServiceAccount có token **không tự mở network path** tới kube-apiserver; NetworkPolicy, DNS, Service routing, firewall và TLS vẫn phải cho phép kết nối. Và Service cho phép network **không cấp quyền RBAC**.

## 5. Xác thực, phân quyền và admission là ba quyết định riêng

### 5.1 Authentication tạo thông tin requester

Sau khi nhận request HTTPS tới Kubernetes API, lớp xác thực xác minh credential qua phương thức đã cấu hình:

- Client TLS certificate đáng tin;
- bearer token do IdP/Kubernetes cấp;
- webhook/proxy/các authenticator khác.

Nếu hợp lệ, API server có một **UserInfo** tương ứng, thường gồm username, UID/groups và extra fields tùy authenticator. Kể cả khi đã xác thực, danh tính đó có thể không có quyền đọc tài nguyên nào ngoài API discovery được cấp bởi binding mặc định của cluster.

### 5.2 Authorization kiểm tra verb/resource/scope

Ví dụ một request:

```text
GET /api/v1/namespaces/team-a/pods
Requester = system:serviceaccount:team-a:app-reader

Kubernetes authorization attributes:
  resource = pods
  verb     = list
  namespace= team-a
```

RBAC Role/RoleBinding và các authorizer được cluster bật sẽ xác định quyền. **“Get pods” và “list pods” là hai verb khác nhau**. Một Role chỉ cho `get` không tự cho `list`. Quyền `pods/log` cũng là **subresource khác** với `pods`. Tương tự, `create pods` không đồng nghĩa `patch deployments/scale`.

### 5.3 Admission kiểm tra request dù đã có quyền

Giả sử ServiceAccount có quyền `create Pod`, nhưng PodSpec dùng privileged container/hostPath bị policy của nền tảng cấm. Admission (như Pod Security Admission hoặc validating webhook tương ứng) vẫn có thể từ chối request.

Do đó:

- **Authn:** token hợp lệ hay không.
- **Authz:** có quyền `create Pod` tại namespace này không.
- **Admission:** Pod được tạo có đáp ứng chính sách image, securityContext, quota, schema khác không.
- **Controller/runtime:** sau khi Pod tồn tại, có node/volume/image thích hợp để chạy không.

Không dùng việc một `kubectl apply` thành công làm bằng chứng Pod đã Running, cũng không dùng một lỗi admission để kết luận ServiceAccount token sai.

## 6. RBAC: cấp quyền cho đúng subject, đúng phạm vi

Kubernetes RBAC dùng bốn tài nguyên thường gặp:

| Tài nguyên | Scope của object | Vai trò |
|---|---|---|
| **Role** | Namespaced | Tập quy tắc quyền trong phạm vi namespace. |
| **ClusterRole** | Cluster-scoped | Tập quyền có thể áp cho tài nguyên cluster-scoped hoặc được bind vào namespace/cluster theo cách phù hợp. |
| **RoleBinding** | Namespaced | Gắn Role hoặc ClusterRole cho một subject **trong phạm vi namespace của RoleBinding**. |
| **ClusterRoleBinding** | Cluster-scoped | Gắn ClusterRole ở phạm vi cluster theo quy tắc tài nguyên; có thể cấp quyền rộng trên nhiều namespace. |

**Một RoleBinding tham chiếu ClusterRole vẫn chỉ cấp các quyền namespaced phù hợp trong namespace chứa RoleBinding**, không biến nó thành ClusterRoleBinding. Ngược lại, ClusterRoleBinding có thể cấp rất rộng, nên cần thận trọng với tài nguyên `secrets`, `pods/exec`, `serviceaccounts/token` và quyền `impersonate`.

### 6.1 Ví dụ least privilege: chỉ đọc metadata Pod

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-pod-reader
  namespace: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-list-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: api-pod-reader-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: api-pod-reader
    namespace: team-a
roleRef:
  kind: Role
  name: pod-list-reader
  apiGroup: rbac.authorization.k8s.io
```

Các điểm quan trọng:

- `apiGroups: [""]` là **core API group**, không phải “mọi API group”.
- `resources: ["pods"]` không bao gồm `secrets`, `pods/log`, `pods/exec` hoặc `deployments`.
- `verbs: ["get","list"]` không cấp `create`, `update`, `patch`, `delete`.
- RoleBinding nằm ở `team-a`, nên quyền đọc Pod theo Role này chỉ áp ở `team-a`.
- SA `team-a/api-pod-reader` dù có token hợp lệ cũng không mặc nhiên list được Pod ở `team-b`.
- Không có trường `namespace` trong một `ServiceAccount` subject RoleBinding không phải cách tốt để diễn đạt cross-namespace; dùng namespace rõ ràng.

### 6.2 RoleBinding cho ServiceAccount từ namespace khác

Giả sử ứng dụng trong namespace `build-bot` phải đọc danh sách Pod trong namespace `release-a`. Chủ sở hữu namespace đích `release-a` có thể tạo Role/RoleBinding trong `release-a` với subject:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-build-bot-list-pods
  namespace: release-a
subjects:
  - kind: ServiceAccount
    name: pipeline-reader
    namespace: build-bot
roleRef:
  kind: Role
  name: pod-list-reader
  apiGroup: rbac.authorization.k8s.io
```

Điều này yêu cầu Role `release-a/pod-list-reader` **đã tồn tại**. ServiceAccount `build-bot/pipeline-reader` không cần chuyển namespace; token vẫn thể hiện username `system:serviceaccount:build-bot:pipeline-reader`.

**Không cần ReferenceGrant** để RBAC RoleBinding tham chiếu một SA khác namespace; ReferenceGrant là cơ chế cho một số tham chiếu Gateway API, giải quyết vấn đề khác.

### 6.3 User và Group cũng là subject của RBAC

RoleBinding có thể gắn cho user/group mà authenticator trả về:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-viewer
  namespace: team-a
subjects:
  - kind: Group
    name: example-team-viewers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

Đây là ví dụ cấu trúc: group thực phụ thuộc OIDC/authenticator và ClusterRole `view` thực tồn tại/được cấu hình trên cluster. ClusterRole chuẩn `view` có thể cho nhiều quyền hơn Role Pod tối thiểu; **không dùng làm ví dụ least privilege tuyệt đối**.

Không gắn RoleBinding một group tự suy đoán nếu không biết exact username/group mapping từ IdP. Nếu employee đã rời tổ chức, việc xóa RoleBinding mà không xử lý tài khoản/tokens ở IdP có thể chưa hoàn tất toàn bộ offboarding.

### 6.4 Không cấp quyền rộng qua group ServiceAccount

Một số mẫu rủi ro cần tránh:

- `ClusterRoleBinding` cho `system:serviceaccounts` với quyền gần `cluster-admin`;
- quyền `list/get secrets` cho tất cả workloads mà không có nhu cầu thật;
- `create serviceaccounts/token` không giới hạn, cho phép mint credential của SA đặc quyền;
- quyền `impersonate users/groups/serviceaccounts` rộng;
- `pods/exec`, `pods/attach` và quyền tạo Pod trong namespace nhạy cảm không được kiểm soát;
- dùng cùng một SA quyền lớn cho ingress controller, web app và batch job không liên quan.

**Lưu ý nâng cao:** quyền tạo Pod trong namespace có SA đặc quyền có thể tạo đường **leo thang gián tiếp**, vì người tạo Pod có thể chọn `serviceAccountName` của một SA hiện hữu trong namespace, trừ khi có admission policy hạn chế. Bảo vệ cả quyền tạo Pod, quyền dùng SA, token projection và binding; không chỉ xem Role của workload.

## 7. Token ServiceAccount hiện đại: projected, ngắn hạn, có audience

Đây là khác biệt lớn so với một số tài liệu Kubernetes cũ.

Trong mô hình hiện đại, kubelet/API server có thể cung cấp **projected ServiceAccount token** cho Pod thông qua **TokenRequest API**; token thường có:

- thông tin issuer và chữ ký phù hợp để verifier tin cậy;
- subject ServiceAccount, dạng `system:serviceaccount:<namespace>:<name>`;
- `aud` (audience), tức dịch vụ dự định nhận token;
- thời hạn sử dụng (expiration);
- có thể có liên kết với Pod hoặc đối tượng bound phù hợp (với token do TokenRequest cấp theo trường hợp);
- cơ chế kubelet yêu cầu/refresh token khi cần theo cách Kubernetes triển khai.

Một vị trí thường gặp trong container:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
  token
  ca.crt
  namespace
```

**Không mặc định token trên file đó có thể dùng mãi hoặc không thể bị thu hồi**. Kubelet có thể thay/rotate file token, và ứng dụng cần có khả năng đọc lại token sau thời gian dài. Token có audience không phù hợp với API server hoặc dịch vụ đích có thể bị từ chối dù chữ ký đúng.

### 7.1 TokenRequest và legacy Secret-based tokens

| Tiêu chí | TokenRequest/projected token | Legacy Secret-based SA token |
|---|---|---|
| Thời hạn | Thường ngắn hạn, có expiration; giới hạn theo policy server. | Trước đây thường dài hạn, dễ trở thành credential tồn đọng. |
| Audience | Có thể chỉ định/kiểm tra audience. | Nhiều token cũ không có ràng buộc audience tương đương. |
| Ràng buộc đối tượng | Có thể được bound vào Pod/đối tượng được hỗ trợ. | Nhiều token cũ không có lifecycle binding như token projected. |
| Rotation | Projected token có thể được kubelet làm mới tự động. | Secret token cố định cần quản lý/rotation khác. |
| Nơi lưu thông thường | Projected volume/file trong Pod. | Secret object chứa token; có thể được mount/copy. |
| Khuyến nghị | Ưu tiên token ngắn hạn, audience phù hợp, ít quyền. | Tránh tự tạo credential dài hạn khi không bắt buộc. |

**Lưu ý phiên bản:** từ Kubernetes v1.24, việc **tự động tạo Secret token dài hạn cho mỗi ServiceAccount** không còn là mặc định theo cách cũ. Nhưng một cluster vẫn có thể chứa Secret token kiểu cũ do nâng cấp, quản trị viên tạo thủ công, hoặc phần mềm legacy. **Đừng khẳng định “không còn loại token Secret”** chỉ dựa trên phiên bản.

TokenRequest là API cho Kubernetes cấp token. Người dùng có quyền phù hợp có thể dùng lệnh `kubectl create token`, song kết quả là **credential nhạy cảm**. Lab bài này **không cần in token lên màn hình**.

### 7.2 Minh họa tạo token thủ công: không đưa output vào chat/log

Lệnh sau **chỉ là tham khảo**, **không chạy trong bước lab thông thường**:

```bash
# Lệnh này in credential vào stdout. Chỉ người được ủy quyền mới dùng.
# Không chạy trong terminal có session recording/logging không phù hợp.
kubectl create token app-reader \
  -n team-a \
  --duration=10m
```

Thời hạn token thực tế có thể bị API server điều chỉnh theo cấu hình. Quyền tạo token cho ServiceAccount là một quyền nhạy cảm, thường gắn subresource `serviceaccounts/token`; không cấp cho mọi Pod tùy tiện.

Không nhúng kết quả lệnh vào Git, pipeline logs, issue tracker, URL, shell history hoặc ảnh chụp màn hình. Không dùng token SA production để demo trên laptop cá nhân nếu có thể dùng credential SSO được quản lý tốt hơn.

### 7.3 Token audience bảo vệ đúng bên nhận

Một token dự định gửi cho **Kubernetes API server** không nên tự động được **dịch vụ ngoài** chấp nhận. Với cơ chế federation hoặc một API nội bộ xác thực SA token, cần chỉ định audience phù hợp, verifier kiểm tra issuer, signature, expiration, bound claims khi có, và danh tính được phép.

Ví dụ projected token riêng cho một đối tượng nhận token ngoài (chỉ mô tả PodSpec, không đồng nghĩa dịch vụ đã tin cậy issuer):

```yaml
volumes:
  - name: external-identity-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: api.example.test
            expirationSeconds: 3600
```

Khi đó container phải mount volume và ứng dụng dùng **đúng token cho đúng audience**. API server và dịch vụ bên ngoài có thể có bộ kiểm tra khác nhau; đừng copy một token sang nhiều nơi hoặc bỏ bước xác minh audience. Token audience không tự cấp quyền RBAC hay quyền cloud.

### 7.4 Vì sao token có thể lỗi dù Pod còn Running?

- Token hết hạn và ứng dụng cache chuỗi token cũ trong bộ nhớ, không đọc lại file đã rotate.
- Token có audience dành cho một hệ thống khác.
- ServiceAccount hoặc Pod bound bị xóa/thay thế; token cũ không còn hợp lệ theo lifecycle.
- API server issuer/signing key/CA configuration thay đổi.
- Kubelet/projection không hoạt động, volume chưa mount hoặc permission file sai.
- API server clock/clock skew hoặc xác minh chứng chỉ/TLS lỗi.
- Application gửi token sai header hoặc có dấu xuống dòng/thừa khoảng trắng.

Không xử lý bằng cách tạo token “không hết hạn” cho production ngay lập tức. Phải xác định nguyên nhân refresh, audience và lifecycle.

## 8. Automount token: token có được đặt trong Pod hay không?

Mặc định, Kubernetes thường tự gắn credential ServiceAccount cho Pod qua projected volume nếu không có cài đặt tắt. Có thể quản lý bằng:

- `ServiceAccount.automountServiceAccountToken`;
- `Pod.spec.automountServiceAccountToken`.

**Trường ở cấp Pod có ưu tiên hơn trường trên ServiceAccount** khi cả hai cùng được chỉ định.

### 8.1 Khi workload không cần gọi Kubernetes API

Ví dụ một web app chỉ phục vụ HTTP cho client và gọi database bằng endpoint ứng dụng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-no-kube-api
  namespace: team-a
spec:
  serviceAccountName: web-identity
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.test/approved-web:1.0
```

Đây là manifest minh họa, chưa sẵn sàng để triển khai vì image placeholder và thiếu requests/health/securityContext.

**Lý do tắt automount:** nếu container bị tấn công, không có token API server được tự động đặt trong filesystem theo cách thông thường. Tuy nhiên điều đó **không có nghĩa Pod không còn ServiceAccount identity** trong toàn bộ cấu hình: admission, identity federation, node/cloud hoặc sidecar có thể có cơ chế khác và phải kiểm tra riêng.

Đừng sử dụng token ServiceAccount làm credential đăng nhập ứng dụng giữa các microservice nếu kiến trúc xác thực của ứng dụng dùng OAuth/mTLS riêng mà không có verifier/tin cậy token phù hợp.

### 8.2 Khi workload thật sự cần gọi Kubernetes API

Ví dụ controller cần watch ConfigMap/Lease/Pod theo quyền tối thiểu:

- tạo SA riêng cho controller;
- Role/RoleBinding chỉ những verb/resource cần thiết;
- cho phép projection token phù hợp;
- chạy Pod non-root và giới hạn filesystem/network theo thiết kế;
- cấu hình Kubernetes client library đọc token/CA đúng cách, hỗ trợ token rotation;
- không log token hoặc nhúng credential vào image;
- giám sát API audit và hành vi truy cập.

Nếu token tự động được mount vào nhiều container trong cùng Pod, cân nhắc **giới hạn mount theo container bằng custom projected volumes** khi kiến trúc cần cách ly tốt hơn. `automountServiceAccountToken: false` ở Pod rồi tạo projected volume riêng cho một container cần token là một hướng thiết kế có thể áp dụng, nhưng phải kiểm thử admission/runtime và không giả định mọi SDK/sidecar đọc đường mount tùy chỉnh tự động.

### 8.3 Token không thay NetworkPolicy hoặc TLS

Một workload có token và Role cho `list pods` vẫn cần đi tới API endpoint qua network. Nếu NetworkPolicy egress chặn đường tới Kubernetes API/Service DNS, request có thể timeout; **không** phải 403 RBAC.

Ngược lại, mở egress tới API server không cho một SA chưa có RoleBinding quyền `list pods`. **Authentication credential, authorization RBAC và network reachability là ba lớp riêng**.

## 9. Lab có kiểm soát: hai ServiceAccount, hai mức quyền

> **Phạm vi:** chỉ chạy trên **cluster lab/namespace riêng đã được cấp quyền**. Lab tạo 2 ServiceAccount, 1 Role, 1 RoleBinding và 3 Pod nhỏ. Không cấp ClusterRoleBinding, không yêu cầu cluster-admin, không tạo token dài hạn và không in giá trị JWT trong output. Nếu cluster không cho phép image/curl, có thể thực hiện phần kiểm tra RBAC bằng các lệnh đọc hoặc thảo luận giả định; không hạ Pod Security để cố chạy.

### 9.1 Bước 1 — Kiểm tra cluster và namespace

```bash
kubectl config current-context
kubectl get nodes
kubectl get namespace identity-lab
kubectl auth can-i create serviceaccounts -n identity-lab
kubectl auth can-i create roles -n identity-lab
kubectl auth can-i create rolebindings -n identity-lab
kubectl auth can-i create pods -n identity-lab
```

Nếu namespace `identity-lab` chưa tồn tại và bạn được phép tạo trên **cluster lab**:

```bash
# LỆNH GHI chỉ trong cluster lab:
kubectl create namespace identity-lab
```

Nếu namespace chưa tồn tại, các lệnh `kubectl auth can-i` theo namespace có thể vẫn trả lời dựa trên thuộc tính request nhưng không thay điều kiện về tài nguyên thực; chạy lại sau khi namespace đã được tạo. Không sử dụng một namespace dùng chung mà chưa được owner đồng ý.

### 9.2 Bước 2 — Tạo hai SA và một Role chỉ cho phép list/get Pod

Lưu thành `identity-lab-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reader-sa
  namespace: identity-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: unbound-sa
  namespace: identity-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-reader-sa
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: reader-sa
    namespace: identity-lab
roleRef:
  kind: Role
  name: read-pods-only
  apiGroup: rbac.authorization.k8s.io
```

**Dự kiến quyền:**

| Subject | `list pods` trong identity-lab? | `list secrets`? | Vì sao |
|---|---|---|---|
| `reader-sa` | **Được phép** theo RoleBinding này. | **Không được cấp** theo Role này. | Rule chỉ `pods:get/list`. |
| `unbound-sa` | **Không được cấp** theo manifest lab. | **Không được cấp** theo manifest lab. | Không có RoleBinding nào gắn subject đó. |
| Human user dùng kubectl | Phụ thuộc RBAC/IdP riêng của người dùng. | Phụ thuộc RBAC/IdP riêng. | Các SA RoleBinding không tự thay quyền user. |

**Điều kiện kiểm thử:** cluster lab có thể đã có ClusterRoleBinding rộng gắn vào group `system:serviceaccounts` hoặc `system:authenticated`. Trong trường hợp đó `unbound-sa` có thể vẫn được phép `list pods` và kết quả 403 **không** xảy ra. Phải đọc các binding liên quan và chọn cluster lab có chính sách phù hợp; **không xóa binding production để ép kết quả**.

Kiểm tra YAML, xem khác biệt rồi mới apply:

```bash
kubectl apply --dry-run=server -f identity-lab-rbac.yaml
kubectl diff -f identity-lab-rbac.yaml

# LỆNH GHI chỉ trên namespace lab:
kubectl apply -f identity-lab-rbac.yaml

kubectl get serviceaccounts -n identity-lab
kubectl get role,rolebinding -n identity-lab
```

`kubectl diff` có thể trả exit code 1 khi có khác biệt dự kiến. Server dry-run chỉ kiểm tra schema/admission; không chứng minh network hay JWT token projection hoạt động.

### 9.3 Bước 3 — Pod dùng các ServiceAccount

Lưu vào `identity-lab-pods.yaml`. Trong ví dụ, hai Pod dùng credential để gọi API; Pod thứ ba dùng cùng `reader-sa` nhưng **tắt automount**.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-reader
  namespace: identity-lab
  labels:
    app: identity-demo
    role: reader
spec:
  serviceAccountName: reader-sa
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-unbound
  namespace: identity-lab
  labels:
    app: identity-demo
    role: unbound
spec:
  serviceAccountName: unbound-sa
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-no-token
  namespace: identity-lab
  labels:
    app: identity-demo
    role: no-token
spec:
  serviceAccountName: reader-sa
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Chú ý image:** `curlimages/curl:8.11.1` là ví dụ công cụ HTTP đơn giản, không phải image tổ chức đã kiểm định. Trên cluster cần pin digest/registry mirror, Pod Security và image policy, dùng image được platform cho phép. Nếu không thể chạy image này, dừng lab tại kiểm tra RBAC thay vì cấp privileged, bỏ TLS verification hoặc sửa admission production.

**Không gắn token vào thư mục dùng chung** giữa các Pod, không mount hostPath và không truyền JWT qua môi trường/command arguments.

### 9.4 Bước 4 — Dry-run, triển khai và đọc Pod identity

```bash
kubectl apply --dry-run=server -f identity-lab-pods.yaml
kubectl diff -f identity-lab-pods.yaml

# LỆNH GHI trong lab:
kubectl apply -f identity-lab-pods.yaml

kubectl get pods -n identity-lab -o wide
kubectl get pod pod-reader -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl get pod pod-unbound -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl get pod pod-no-token -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{" / "}{.spec.automountServiceAccountToken}{"\n"}'
```

Đợi ba Pod ở trạng thái Running. Nếu Pending, xem events/image policy/quota/scheduling, không vội kết luận SA token sai.

### 9.5 Bước 5 — Kiểm tra file mount, không đọc nội dung token

Trong Pod có automount:

```bash
kubectl exec -n identity-lab pod-reader -- \
  sh -c 'test -r /var/run/secrets/kubernetes.io/serviceaccount/token && echo "token file present"'

kubectl exec -n identity-lab pod-unbound -- \
  sh -c 'test -r /var/run/secrets/kubernetes.io/serviceaccount/token && echo "token file present"'
```

Trong Pod tắt automount:

```bash
kubectl exec -n identity-lab pod-no-token -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo "token path exists; inspect Pod mounts"; else echo "no auto-mounted token"; fi'
```

**Không chạy `cat /var/run/secrets/kubernetes.io/serviceaccount/token` trong terminal có log hoặc đưa JWT lên màn hình.** Cần biết file có tồn tại hay không, **không cần xem giá trị**. Nếu admission injector/custom volume đặc biệt vẫn tạo token path cho Pod tắt automount, cần đọc manifest sau admission và volume mounts; đây không phải cơ chế automount chuẩn.

### 9.6 Bước 6 — Kiểm tra authorization bằng người dùng có quyền impersonate (tùy chọn)

Lệnh `kubectl auth can-i` có thể tự kiểm tra khi **người gọi được phép impersonate subject**:

```bash
kubectl auth can-i list pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:reader-sa

kubectl auth can-i list pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:unbound-sa

kubectl auth can-i list secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:reader-sa
```

**Dự kiến nếu user được phép impersonate và không có binding phụ khác:** lần lượt `yes`, `no`, `no`. Nếu người dùng **không có quyền impersonate**, API có thể trả `Forbidden` **vì chính hành động impersonation bị từ chối**, không phải do reader-sa thiếu quyền. Không xin quyền `impersonate` toàn cluster chỉ để chạy lab; dùng phương án kiểm tra trong Pod ở bước tiếp theo nếu policy cho phép.

Impersonation qua `--as` **không đòi bạn biết token ServiceAccount**; đó là chức năng API chỉ dành cho caller có quyền impersonate tương ứng, nên phải được kiểm soát và audit.

### 9.7 Bước 7 — Thử request từ chính Pod, chỉ xuất HTTP status

Mục tiêu là **không lộ JWT** trong log/output. Script dưới đây đọc token **bên trong Pod**, đưa header tới `curl` qua **stdin config** thay vì đưa chuỗi token vào đối số command line, rồi chỉ in mã HTTP.

```bash
# Test Pod reader-sa, kỳ vọng HTTP 200 nếu RoleBinding hợp lệ.
kubectl exec -n identity-lab pod-reader -- sh -c '
  token_file=/var/run/secrets/kubernetes.io/serviceaccount/token
  ca_file=/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
  token=$(cat "$token_file") || exit 1
  printf "header = \"Authorization: Bearer %s\"\n" "$token" |
    curl --silent --show-error \
      --output /dev/null --write-out "HTTP %{http_code}\n" \
      --cacert "$ca_file" \
      --config - \
      https://kubernetes.default.svc/api/v1/namespaces/identity-lab/pods
  unset token
'

# Test Pod unbound-sa, kỳ vọng HTTP 403 nếu không có binding khác.
kubectl exec -n identity-lab pod-unbound -- sh -c '
  token_file=/var/run/secrets/kubernetes.io/serviceaccount/token
  ca_file=/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
  token=$(cat "$token_file") || exit 1
  printf "header = \"Authorization: Bearer %s\"\n" "$token" |
    curl --silent --show-error \
      --output /dev/null --write-out "HTTP %{http_code}\n" \
      --cacert "$ca_file" \
      --config - \
      https://kubernetes.default.svc/api/v1/namespaces/identity-lab/pods
  unset token
'
```

**Điểm bảo mật của ví dụ:**

- Token **không được in**, không đưa thành URL hay command-line argument của `curl`.
- Header được truyền qua pipe vào cấu hình `curl`; vẫn là credential **trong bộ nhớ tiến trình**, vì thế chỉ chạy trong Pod lab tin cậy, tắt shell tracing và không bật HTTP verbose/header dump.
- `--cacert` giữ xác minh TLS; **không dùng `-k/--insecure`**.
- `--output /dev/null` tránh in metadata danh sách Pod; `--write-out` chỉ in mã HTTP.
- `HTTP 200` chứng minh yêu cầu cụ thể đọc Pod list thành công tại thời điểm đó, không chứng minh SA có quyền rộng hơn.
- `HTTP 403` phù hợp với thiếu quyền RBAC, nhưng cần đọc thêm nếu có proxy/middleware.
- `HTTP 000`, DNS lookup lỗi, cert error hoặc timeout thường là **network/TLS**, chưa thể suy về RBAC.
- `HTTP 401` thường cần xem validity/audience/issuer/token, không tự tạo ClusterRoleBinding.

Khi cluster dùng custom CNI/NetworkPolicy chặn Pod egress tới API server, cả hai request có thể timeout; lab không được yêu cầu mở truy cập toàn mạng để chứng minh authorization.

### 9.8 Bước 8 — Đối chiếu với RBAC và PodSpec

```bash
kubectl get serviceaccount reader-sa unbound-sa -n identity-lab -o yaml
kubectl get role read-pods-only -n identity-lab -o yaml
kubectl get rolebinding bind-reader-sa -n identity-lab -o yaml
kubectl describe pod pod-reader -n identity-lab
kubectl describe pod pod-no-token -n identity-lab
```

Đọc:

1. `reader-sa` có tồn tại trong namespace `identity-lab` không?
2. RoleBinding subjects có đúng `kind: ServiceAccount`/`name: reader-sa`/`namespace: identity-lab` không?
3. `roleRef` có đúng Role `read-pods-only` không?
4. Role có `apiGroups: [""]`, `resources: ["pods"]`, `verbs: ["get","list"]` không?
5. Pod `pod-reader` dùng `serviceAccountName: reader-sa` không?
6. Pod `pod-no-token` có `automountServiceAccountToken: false` không?
7. Có RoleBinding/ClusterRoleBinding khác cấp quyền ngoài dự kiến không?
8. Có network/TLS chặn request trước khi đến authorization không?

**Không in nguyên vẹn JWT** qua bất kỳ lệnh debug nào. `ServiceAccount -o yaml` hiện đại thường không chứa token trực tiếp, nhưng Secret hoặc annotation liên quan có thể cung cấp metadata nhạy cảm; chia sẻ output theo chính sách tổ chức.

### 9.9 Bước 9 — Cleanup đúng namespace

Chỉ với tài nguyên lab đã được bạn xác nhận sở hữu:

```bash
# LỆNH GHI: xóa Pod trước khi tháo identity của chúng.
kubectl delete pod pod-reader pod-unbound pod-no-token \
  -n identity-lab --ignore-not-found

# Xóa binding và Role chỉ thuộc lab:
kubectl delete rolebinding bind-reader-sa \
  -n identity-lab --ignore-not-found
kubectl delete role read-pods-only \
  -n identity-lab --ignore-not-found

# Xóa hai ServiceAccount lab:
kubectl delete serviceaccount reader-sa unbound-sa \
  -n identity-lab --ignore-not-found
```

Không tự xóa namespace dùng chung, không xóa `default` ServiceAccount, không sửa nhóm RBAC cluster và không xóa account OIDC của con người trong bài lab. Với GitOps, nên chỉnh nguồn manifest trước, tránh tài nguyên bị tái tạo.

## 10. Các trường hợp workload cần ServiceAccount quyền đặc biệt

### 10.1 Controller theo dõi Pod hoặc Lease

Một controller có thể cần:

- `get/list/watch` một loại resource;
- `create/update/patch` resource do nó quản lý;
- dùng Lease để leader election theo namespace;
- update `status` hoặc `finalizers` theo subresource/permission riêng.

Nên tách theo namespace/resource và kiểm tra chính xác verbs/subresources. Không cấp `edit` hoặc `cluster-admin` vì “controller cần nhiều quyền” khi chỉ dùng một nhóm tài nguyên cụ thể.

### 10.2 Ứng dụng thông thường không gọi Kubernetes API

Một API web, batch ETL hoặc worker gửi request tới DB/queue thường **không cần** quyền list Pod hoặc đọc Secret từ Kubernetes API. Nó có thể nhận cấu hình qua env/ConfigMap/Secret được mount bởi kubelet và không cần quyền gọi API trực tiếp.

Trong trường hợp đó:

- dùng `automountServiceAccountToken: false`;
- tạo SA riêng nếu cần phân biệt identity/policy của Pod;
- không cấp RoleBinding đọc Secret cho ứng dụng chỉ cần một Secret được mount;
- bảo vệ các Secret/ConfigMap qua Pod admission, RBAC người tạo Pod và storage policy riêng.

**Kubernetes API RBAC không kiểm soát nội dung ứng dụng đọc từ filesystem đã được mount**: nếu Pod được cấu hình mount Secret, tiến trình được phép đọc file đó theo quyền hệ điều hành mà không cần mỗi lần đọc đều gọi Kubernetes API.

### 10.3 GitOps/CI: user identity hay ServiceAccount?

Có hai mô hình khác nhau:

1. **External CI** gọi API server từ ngoài cluster qua kubeconfig/SSO/workload identity liên kết, credential ngắn hạn và RBAC được quản trị.
2. **In-cluster controller/CI runner Pod** có thể dùng ServiceAccount kèm Role/RoleBinding phù hợp.

Không mặc định “CI thì phải là ServiceAccount”. Một pipeline ngoài cluster có thể xác thực như external principal qua IdP; một Pod chạy trong cluster lại dùng SA. Cần chọn mô hình ít secret tĩnh, dễ audit/offboarding và phù hợp boundary.

### 10.4 Controller cloud integration không đồng nhất Kubernetes RBAC

Một ServiceAccount có thể được liên kết với cloud workload identity để gọi S3/GCS/Key Vault hoặc API cloud. Nhưng Kubernetes RBAC và cloud IAM là **hai hệ thống quyền riêng**:

- **Kubernetes RBAC:** `get pods`, `list configmaps`, `patch deployments`.
- **Cloud IAM / federation:** truy cập bucket/object, key vault, queue hoặc API cloud theo principal/provider.

Gắn cloud role cho SA **không tự cấp** `get secrets` từ Kubernetes API. Cấp RoleBinding Kubernetes **không tự cấp** quyền cloud bucket. Cấu hình federation còn phải kiểm tra audience, issuer, trust relationship, SA namespace/name subject, IAM permissions và vòng đời token theo provider.

### 10.5 Không sử dụng Kubernetes API token làm “chìa khóa chung” cho microservice

Một service nhận JWT từ client không nên chấp nhận mọi Kubernetes SA token chỉ vì có chữ ký đúng. Phải kiểm tra:

- token được cấp bởi issuer tin cậy;
- audience đúng service nhận token;
- expiration và binding/revocation semantics phù hợp;
- workload subject và quyền ứng dụng được phép;
- kết nối TLS/mTLS, replay risk và logs/secret hygiene.

Kubernetes authorization (RBAC) chỉ quyết định quyền **đối với Kubernetes API**; không thay hệ thống phân quyền người dùng/nhóm trong ứng dụng doanh nghiệp.

## 11. Lỗi xác thực và phân quyền: 401, 403, timeout, admission

### 11.1 Bảng phân loại nhanh

| Triệu chứng | Lớp khả nghi | Hướng kiểm tra |
|---|---|---|
| `kubectl` báo cần đăng nhập lại, token expired | Human identity/IdP/exec plugin. | Kubeconfig context, plugin, SSO, token expiry; không chép token mới vào Git. |
| `kubectl get pods` trả `Forbidden` | RBAC/authorizer cho user/group hiện tại. | `kubectl auth can-i`, RoleBinding/ClusterRoleBinding, group mapping. |
| Pod gọi Kubernetes API nhận 401 | SA token invalid, expired, audience/issuer sai hoặc request không có credential. | Token file tồn tại, rotation, audience, issuer, Pod UID/lifecycle, API response. |
| Pod gọi API nhận 403 | Credential hợp lệ nhưng thiếu verb/resource/namespace hoặc authorizer khác chặn. | Subject, Role/RoleBinding, chính xác verb/subresource. |
| Pod gọi API timeout | NetworkPolicy/DNS/Service/route/firewall hoặc API unavailable. | DNS, TCP/TLS connect từ đúng Pod, NetworkPolicy egress. |
| X509 certificate validation fail | CA/SAN/serving certificate hoặc proxy TLS. | CA bundle, endpoint hostname, rotation; không bỏ TLS verification. |
| Pod Running nhưng token path không tồn tại | Automount tắt, custom projection, admission/runtime hoặc volume mount. | `spec.automountServiceAccountToken`, SA setting, Pod volumes/mounts. |
| Token file có nhưng client vẫn dùng token cũ | Ứng dụng cache token, không đọc lại sau rotation. | SDK/refresh logic, expiration, đường mount. |
| Pod được phép create nhưng admission từ chối | PodSecurity/Quota/ValidatingAdmissionPolicy/webhook. | Admission message và policy, không đổi SA token. |
| `kubectl auth can-i --as=...` bị Forbidden | Caller không có quyền impersonate. | RBAC impersonation của **người gọi**, không suy SA thiếu quyền. |
| SA bị ràng buộc Role nhưng vẫn không list được | Sai namespace, subject, verb, RoleRef hoặc resource group; RBAC delay. | Compare exact YAML, `auth can-i`, audit/events. |
| Token SA cũ vẫn dùng được trong tình huống bất ngờ | Legacy token hoặc token chưa hết hạn/claim binding khác. | Token issuance type, signing keys, audience/expiry, policy rotation. |
| SA gọi API được nhưng app không gọi DB | RBAC Kubernetes không quyết định DB authorization/network. | App credentials, network, DB grants và TLS. |
| Con người dùng kubeconfig được nhưng Pod không | Hai identity/credentials/permissions/network paths khác nhau. | So user/group vs SA, RoleBindings và Pod egress. |

### 11.2 Trình tự chẩn đoán một request từ Pod

1. Xác nhận **context/namespace/Pod UID** và `Pod.spec.serviceAccountName`.
2. Kiểm tra **Pod có projected token mount không**, nhưng **không đọc nội dung token ra output**.
3. Kiểm tra **network DNS/TLS** từ Pod đến API server. Nếu timeout, điều tra NetworkPolicy/CNI/Service/firewall.
4. Xem HTTP status và message: 401/403 có ý nghĩa khác nhau.
5. Nếu 401: kiểm tra token expiration, audience, issuer, token rotation, bound Pod/SA lifecycle và CA/TLS. Không cấp RoleBinding để chữa token không hợp lệ.
6. Nếu 403: kiểm tra username `system:serviceaccount:<ns>:<name>`, verb/resource/subresource/namespace, các RoleBindings/ClusterRoleBindings và chính sách authorizer bổ sung.
7. Nếu authn/authz đã pass nhưng create/update vẫn bị từ chối: xem admission/ResourceQuota/PodSecurity.
8. Nếu API ghi object thành công nhưng workload không chạy: xem scheduler, image pull, probes, network, storage — không còn là lỗi SA RBAC nguyên thủy.
9. Sau khi sửa, kiểm thử **đúng thao tác cần cấp** chứ không chỉ `get pods` khi app cần `watch leases`.
10. Ghi lại permission delta theo nguồn GitOps, dùng rollback có kiểm soát và quan sát audit.

### 11.3 Không dùng quyền admin để “thử cho chạy”

Một cách chữa sai thường gặp:

```yaml
# KHÔNG áp trong production/lab để chữa lỗi 403.
kind: ClusterRoleBinding
roleRef:
  kind: ClusterRole
  name: cluster-admin
```

Trích đoạn trên chỉ minh họa **rủi ro**, không phải manifest đầy đủ. Quyền cluster-admin cho workload biến một lỗi RoleBinding nhỏ thành bề mặt tấn công lớn; nếu Pod bị chiếm, kẻ tấn công có thể điều khiển các tài nguyên quan trọng của cluster.

Thay bằng Role cho **đúng verbs/resources/namespace**, thêm quyền có chứng cứ theo audit. Với controller cluster-scoped thực sự cần đọc Node hoặc namespace, tạo ClusterRole tối thiểu và binding được duyệt; không mặc định mọi controller là admin.

## 12. User identity và ServiceAccount trong audit, offboarding

### 12.1 Tách theo owner giúp truy vết

Ví dụ một audit event của API có thể chứa các trường về:

- requester username/groups;
- verb, resource, namespace, name;
- thời gian, response status, request source IP (theo cấu hình audit);
- userAgent và metadata khác.

Nếu requester là `system:serviceaccount:payments:reconciler`, SRE có thể liên hệ workload/controller sử dụng SA đó. Nếu là human user từ SSO, có thể liên hệ người dùng/nhóm từ IdP.

**Không dùng chung một token admin** cho cả người và automation: audit khó phân biệt actor, việc thu hồi quyền của một bên có thể ảnh hưởng cả hai và bề mặt rủi ro lớn hơn.

### 12.2 Offboarding người dùng

Khi nhân viên rời tổ chức hoặc đổi vai trò:

- IdP/SSO disable account và revoke sessions/tokens theo chính sách;
- thu hồi certificate/credential tĩnh nếu còn;
- cập nhật group membership và RoleBindings/ClusterRoleBindings;
- xóa credential khỏi secrets/config management nơi đã lưu không đúng;
- xem audit bất thường, đặc biệt sau ngày rời quyền.

Chỉ xóa kubeconfig ở laptop **không bảo đảm** credentials đã bị vô hiệu tại phía server.

### 12.3 Thu hồi quyền ServiceAccount

Khi workload không còn cần truy cập Kubernetes API:

- gỡ RoleBinding/ClusterRoleBinding vượt nhu cầu;
- ngừng/đổi Pod template sang SA ít quyền hơn;
- tắt automount nếu không cần token;
- tránh giữ token tĩnh/legacy Secret;
- thu hồi cloud workload identity binding riêng nếu có;
- kiểm tra Pod hiện hữu, token expiry và audit access sau thay đổi.

**Không giả định xóa RoleBinding đồng nghĩa token hết hiệu lực**: token có thể vẫn xác thực danh tính, nhưng authorization cho hành động tương ứng sẽ bị từ chối. Ngược lại, xóa/đổi SA token không tự gỡ quyền một subject khác vẫn đang được bind.

## 13. Các rủi ro leo thang quyền cần nhận diện

### 13.1 Dùng chung ServiceAccount đặc quyền

Nếu nhiều Pod của các ứng dụng không liên quan dùng cùng SA quyền cao, một ứng dụng bị chiếm có thể dùng token để gọi Kubernetes API trong phạm vi cao đó. Nên:

- chia SA theo workload;
- bind Role đúng namespace/resource;
- tắt automount cho Pod không cần API;
- giới hạn network egress và mount token;
- cân nhắc audit/token lifespan;
- review thường xuyên những binding mới.

### 13.2 RoleBinding sai subject namespace

Một RoleBinding muốn cấp cho `build-bot/pipeline-reader` nhưng khai báo subject namespace `release-a` sẽ cấp quyền cho **SA khác**, nếu nó tồn tại, hoặc không có tác dụng với subject mong đợi. Luôn đối chiếu **namespace của ServiceAccount** chứ không chỉ namespace của RoleBinding.

### 13.3 Nhầm `get pods` với `pods/exec` và `secrets`

Một Role cho `get/list pods` không đồng nghĩa được truy cập shell container qua `pods/exec`. Ngược lại, quyền create Pod hoặc exec Pod có thể mang rủi ro cao hơn đọc metadata vì có thể tiếp cận filesystem/Secret mounted trong Pod. Phân tích cả các hành động **gián tiếp** dẫn tới sử dụng credential hoặc đọc dữ liệu.

### 13.4 Mint token của ServiceAccount khác

Quyền gọi TokenRequest subresource `serviceaccounts/token` là quyền có thể dùng để lấy credential cho một SA khác theo phạm vi/kiểm soát của API và RBAC. Không cấp quyền này cho mọi workload; hạn chế theo `resourceNames`/scope và admission khi phù hợp.

TokenRequest có thể tạo token thời hạn ngắn, nhưng **thời hạn ngắn không làm một quyền cấp token quá rộng trở nên vô hại**.

### 13.5 Impersonation và audit

Các cờ `--as` / `--as-group` trong kubectl phục vụ kiểm tra RBAC khi được ủy quyền, nhưng quyền `impersonate` cũng rất nhạy cảm. Một account có thể impersonate admin là đường leo thang tương đương đặc quyền đáng kể. Nên bảo vệ RBAC impersonation và theo dõi audit, không dùng nó như mẹo bỏ qua phân quyền.

### 13.6 Group bindings rộng

RoleBinding cho `system:authenticated` hoặc `system:serviceaccounts` có thể áp vào **nhiều requester hơn dự kiến**. Không dùng group hệ thống rộng khi yêu cầu thực là một SA trong một namespace. Với human identity, tránh dùng group từ IdP quá rộng như “mọi nhân viên” cho quyền chỉnh sửa workload.

## 14. Tình huống vận hành

### Tình huống A — Nhân viên đăng nhập được nhưng không đọc Pod

Người dùng đăng nhập SSO thành công, `kubectl get pods -n orders` báo Forbidden.

**Phân tích:** authentication đã hoạt động; hãy kiểm tra current context, username/group mapping và RoleBinding/ClusterRoleBinding trong scope. Không tạo ServiceAccount mới cho nhân viên như cách chữa lỗi.

### Tình huống B — Pod có token nhưng API trả 403

Pod `orders/reconciler` mount token, gửi request `list secrets`, API trả Forbidden.

**Phân tích:** SA đã xác thực nhưng RBAC có thể không cho `list secrets`; chỉ cấp quyền nếu ứng dụng thực sự cần và security owner duyệt. Nếu app chỉ cần đọc một Secret để khởi động, cân nhắc mount Secret dưới kiểm soát Pod/admission thay vì cấp quyền list tất cả Secrets.

### Tình huống C — Hai SA cùng tên

Có `ops/reader` và `app/reader`; RoleBinding trong namespace `ops` cho `ops/reader`, nhưng Pod ở `app` dùng `app/reader`.

**Phân tích:** hai username khác nhau. Namespace trong subject phải chính xác; không dùng tên `reader` đơn độc để suy quyền.

### Tình huống D — Không có token trong Pod web

Pod dùng `web-sa` và `automountServiceAccountToken: false`, SDK Kubernetes client báo không có credentials.

**Phân tích:** đây có thể là thiết kế an toàn khi web không cần Kubernetes API. Nếu workload thực sự cần gọi API, phải quyết định quyền và cách cung cấp token phù hợp, không bật automount cho mọi Pod.

### Tình huống E — Projected token hết hạn

Controller giữ token đọc một lần từ filesystem khi khởi động, chạy nhiều giờ rồi API trả 401.

**Phân tích:** token được refresh theo cơ chế projected volume nhưng client vẫn dùng chuỗi cũ. Sửa client/SDK để đọc lại credentials và xử lý token rotation; không mặc định cấp token dài hạn.

### Tình huống F — Cross-namespace RoleBinding không hoạt động

RoleBinding ở `release-a` muốn cấp quyền cho SA `build-bot/pipeline-reader`, nhưng subject namespace bị ghi `release-a`.

**Phân tích:** binding nhắm sai danh tính. Sửa subject namespace đúng, giữ namespace của RoleBinding tại nơi cấp quyền.

### Tình huống G — Human user và CI dùng chung một certificate

Khi nhân viên nghỉ, chứng chỉ vẫn dùng trong pipeline nên tổ chức không dám revoke.

**Phân tích:** thiết kế credential chung khiến offboarding và audit không an toàn. Tách identity, dùng IdP/short-lived credentials cho human và workload/CI identity riêng, có kế hoạch thay đổi không làm đứt pipeline.

### Tình huống H — SA gọi cloud storage được nhưng Kubernetes API không được

Pod có cloud workload identity để đọc object storage; cùng Pod gọi `list pods` thì Forbidden.

**Phân tích:** cloud IAM và Kubernetes RBAC là hai authorization systems; cấp một quyền không tạo quyền kia.

### Tình huống I — Pod có Role nhưng không truy cập API vì timeout

RoleBinding hợp lệ, `kubectl auth can-i --as ...` trả yes, nhưng app timeout khi gọi `https://kubernetes.default.svc`.

**Phân tích:** test RBAC không kiểm tra network từ Pod. Cần DNS, NetworkPolicy, TLS, Service/endpoint và kube-apiserver reachability.

### Tình huống J — Tạo Pod được nhưng Pod bị admission từ chối

SA có quyền `create pods` trong namespace lab, nhưng Pod privileged/hostPath không được Pod Security policy cho phép.

**Phân tích:** authorization đã pass nhưng admission từ chối request. Không tăng RBAC để chữa policy vi phạm; sửa PodSpec.

## 15. Câu hỏi tự kiểm tra

1. Kubernetes có đối tượng `User` core API tương đương `ServiceAccount` để tạo bằng YAML không?
2. ServiceAccount là tài nguyên namespaced hay cluster-scoped?
3. Tên API requester của ServiceAccount `team-a/reader` thường là gì?
4. Hai ServiceAccount cùng tên ở hai namespace có phải một danh tính không?
5. Pod bỏ `serviceAccountName` thường dùng SA nào?
6. Người dùng đặt tên `users: - name: dev` trong kubeconfig có tạo user trên cluster không?
7. Kubeconfig context chứa những tham chiếu gì?
8. Tại sao OIDC email không phải lúc nào cũng bằng username API server nhìn thấy?
9. Authentication và authorization khác nhau ở đâu?
10. Admission có thể từ chối request khi RBAC đã cho phép không?
11. Token hợp lệ nhưng không được phép `list pods` thường dẫn tới loại response nào?
12. Token hết hạn/không hợp lệ thường dẫn tới loại response nào, và có ngoại lệ nào?
13. `system:serviceaccounts` khác `system:serviceaccounts:team-a` ra sao?
14. RoleBinding có thể tham chiếu ServiceAccount ở namespace khác không?
15. RoleBinding tham chiếu ClusterRole có tự cấp quyền toàn cluster không?
16. ClusterRoleBinding có rủi ro gì nếu dùng cho một ServiceAccount quyền lớn?
17. Trong RBAC, `apiGroups: [""]` có nghĩa gì?
18. Quyền `get pods` có tự bao gồm `list pods` và `pods/exec` không?
19. Vì sao Pod có quyền tạo Pod có thể gây rủi ro liên quan ServiceAccount khác?
20. Projected token và legacy Secret token khác nhau về thời hạn/rotation thế nào?
21. Vì sao không nên in kết quả `kubectl create token` vào CI logs?
22. Token audience cần khớp với ai?
23. Tại sao token có thể bị từ chối dù chữ ký đúng?
24. `automountServiceAccountToken: false` đặt ở Pod có ưu tiên gì so với ServiceAccount?
25. Khi nào nên tắt token automount?
26. Một ứng dụng không gọi Kubernetes API có cần Role `list secrets` chỉ để nhận Secret mount sẵn không?
27. SA có quyền Kubernetes RBAC có tự có quyền cloud IAM không?
28. Một Pod có cloud workload identity có tự được `get pods` trên Kubernetes API không?
29. `kubectl auth can-i --as=...` yêu cầu quyền đặc biệt nào của người dùng gọi?
30. Khi `kubectl auth can-i --as` trả Forbidden vì caller không được impersonate, kết luận được gì về quyền của SA đích?
31. Vì sao `HTTP 000`/timeout khi Pod gọi API không đủ chứng minh thiếu RBAC?
32. Nếu Pod token file đã rotate mà app vẫn 401, nên xem phần nào của ứng dụng?
33. Hai container cùng Pod có thể chia sẻ credential ServiceAccount không?
34. Tại sao `system:authenticated` là subject nguy hiểm nếu gắn quyền rộng?
35. Khi ngừng workload, xóa RoleBinding có tự làm token hết hiệu lực ngay không?
36. Kiểm tra gì trước khi gắn quyền `serviceaccounts/token` cho một workload?
37. Vì sao không dùng token admin chung cho nhân viên và CI?
38. Khi nào ServiceAccount phù hợp hơn external user identity cho automation?
39. Cần phân biệt những tầng nào khi yêu cầu Kubernetes API bị từ chối?
40. Nêu ít nhất năm kiểm soát an toàn cho ServiceAccount của controller production.

**Gợi ý đáp án tóm tắt:** (1) Không có User core API thông thường. (2) Namespaced. (3) `system:serviceaccount:team-a:reader`. (4) Không. (5) SA `default` của namespace. (6) Không. (7) Cluster, user credential entry, namespace. (8) Do cấu hình claim mapping. (9) Xác thực danh tính vs cấp phép hành động. (10) Có. (11) Thường 403. (12) Thường 401, tùy anonymous/proxy/config. (13) Group của tất cả SA vs chỉ một namespace. (14) Có, subject ghi namespace SA. (15) Không, RoleBinding chỉ cấp trong namespace của nó cho quyền namespaced thích hợp. (16) Cấp quá rộng/leo thang nếu Pod bị chiếm. (17) Core API group. (18) Không. (19) Có thể tạo Pod chọn SA có quyền lớn nếu thiếu policy ngăn. (20) Projected có thời hạn/audience/refresh, token Secret legacy có thể dài hạn. (21) Là credential nhạy cảm. (22) Bên nhận token. (23) Audience/expiry/issuer/binding không hợp lệ. (24) Cấp Pod có ưu tiên. (25) Khi không cần Kubernetes API token. (26) Không, đọc file Secret mount không dùng SA RBAC đọc API tại thời điểm ứng dụng đọc. (27–28) Không; hai hệ thống quyền riêng. (29) Impersonate. (30) Chỉ biết caller thiếu quyền impersonate, chưa kết luận quyền SA. (31) Có thể DNS/network/TLS. (32) Credential refresh/re-read. (33) Có nếu token mount vào các container. (34) Bao gồm nhiều danh tính xác thực. (35) Không, token có thể còn hợp lệ nhưng mất quyền theo authz. (36) Phạm vi mint token, subject, RBAC, expiry/audience và audit. (37) Khó audit/revoke/offboard. (38) Khi chạy in-cluster cần API identity namespaced/least privilege. (39) Network/TLS → authentication → authorization → admission → runtime. (40) SA riêng, Role tối thiểu, token ngắn hạn, automount có chủ đích, bảo vệ projection/network, audit/rotation và GitOps review.

## Tài liệu tham khảo chính thức

- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — UserInfo, client certificates, OIDC, bearer token, ServiceAccount authentication.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — danh tính workload, namespace, token và cách sử dụng.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — `serviceAccountName`, automount, projected token và vòng đời.
- [Kubernetes: ServiceAccount Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection) — audience/expiration/token mount.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, ClusterRoles, ClusterRoleBindings và subject groups.
- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#kubectl-auth-reconcile) — quản lý binding theo trạng thái mong muốn.
- [Kubernetes: API Access from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/) — API URL, ServiceAccount token và CA trong Pod.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — xử lý admission sau authentication/authorization.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — giới hạn quyền workload, độc lập với RBAC.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — kiểm tra hành vi requester và tài nguyên bị thao tác.
- [Kubernetes: TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — cấp token ServiceAccount qua API, expiration, audiences và binding.

## Kết luận

**Danh tính người dùng và ServiceAccount đều có thể xác thực tới Kubernetes API, nhưng thuộc hai mô hình quản trị khác nhau.** Người dùng thường được xác thực qua IdP/OIDC, certificate hoặc credential plugin; kubeconfig chỉ cấu hình cách client dùng credential, **không tạo đối tượng User trên cluster**. ServiceAccount là đối tượng namespaced với requester username `system:serviceaccount:<namespace>:<name>`, thường được Pod chọn qua `serviceAccountName` và dùng **projected token có thời hạn/audience** khi cần. **Có credential không đồng nghĩa có quyền**: RBAC Role/RoleBinding quyết định verbs/resources/scope; admission và network/TLS tiếp tục là các lớp độc lập. Vận hành an toàn yêu cầu **ServiceAccount riêng theo workload, quyền tối thiểu, hạn chế automount, tránh token dài hạn, kiểm soát mint token/impersonation, phân biệt Kubernetes RBAC với cloud IAM, audit và rollback theo GitOps**. Hãy chẩn đoán 401, 403, network timeout và admission denial theo đúng tầng, thay vì cấp `cluster-admin` cho Pod để “thử chạy”.
