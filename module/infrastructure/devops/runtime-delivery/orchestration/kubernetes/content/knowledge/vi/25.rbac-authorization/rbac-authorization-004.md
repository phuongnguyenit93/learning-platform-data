# Gán quyền cho user, group hoặc ServiceAccount

> **Chương:** Phân quyền RBAC  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Dùng `RoleBinding` và `ClusterRoleBinding` để gán các quyền trong `Role` hoặc `ClusterRole` cho **User**, **Group** hoặc **ServiceAccount**. Phân biệt danh tính, phạm vi namespace/cluster, quy tắc cộng dồn, kiểm thử `kubectl auth can-i` và các giới hạn bảo mật trong vận hành Kubernetes.

Kubernetes hỗ trợ triển khai, cập nhật, scheduling, networking, lưu trữ, giám sát và autoscaling workload theo **trạng thái mong muốn**. Nhưng không phải mọi người dùng hoặc mọi Pod đều được phép tạo Deployment, đọc Secret, sửa Service hay điều chỉnh HPA. **Role-Based Access Control (RBAC)** giúp kiểm soát **chủ thể nào** có thể thực hiện **hành động nào** trên **tài nguyên nào**, trong **phạm vi nào**.

Điểm cốt lõi:

- **Role/ClusterRole mô tả quyền** như `get`, `list`, `watch`, `create`, `update` hoặc `delete` đối với các loại tài nguyên.
- **RoleBinding/ClusterRoleBinding nối quyền với chủ thể** được liệt kê trong `subjects`.
- Chủ thể có thể là **User**, **Group** hoặc **ServiceAccount**. User/Group thường là danh tính từ hệ thống xác thực (x.509 client certificate, OIDC/IdP, webhook...); **Kubernetes không có API object User/Group thông thường để tạo bằng YAML RBAC**. ServiceAccount là Kubernetes API resource có namespace, thường đại diện danh tính của workload Pod.
- **RoleBinding cấp quyền trong namespace nơi binding tồn tại**, kể cả khi `roleRef` trỏ tới ClusterRole. **ClusterRoleBinding có phạm vi cluster**, có thể cấp quyền trên mọi namespace hoặc tài nguyên cluster-scoped theo rules của ClusterRole.
- Nhiều binding **cộng dồn quyền**; Kubernetes RBAC chuẩn **không có quy tắc deny ưu tiên để phủ quyết một allow khác**.

**Đừng chỉ hỏi "người này có role gì?".** Cần hỏi rõ: danh tính mà API server thật sự xác thực là gì, thuộc những groups nào, binding nào tham chiếu tới chủ thể đó, roleRef định nghĩa rules gì và quyền được cấp trong namespace hay toàn cluster.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication**, **authorization (RBAC)** và **admission**, biết quyền cấp ở RBAC không bảo đảm thao tác cuối cùng thành công.
2. Viết một `Role` giới hạn tài nguyên và verbs, rồi gán qua `RoleBinding` cho User, Group hoặc ServiceAccount.
3. Hiểu `kind`, `name`, `namespace` và `apiGroup` trong `subjects`; nhận biết tên User/Group do bộ phận xác thực cung cấp, không tự tạo từ YAML.
4. Phân biệt `RoleBinding` và `ClusterRoleBinding`, kể cả trường hợp RoleBinding tham chiếu `ClusterRole` để cấp quyền chỉ trong một namespace.
5. Biết ServiceAccount được định danh dạng `system:serviceaccount:<namespace>:<name>` và thường thuộc các groups ServiceAccount tương ứng.
6. Đọc đúng API group, resource, subresource, verb, `resourceNames` và non-resource URL trong Role/ClusterRole rules.
7. Phân tích tính **cộng dồn** của nhiều bindings, rủi ro quyền quá rộng và cách thay đổi quyền không cần chỉnh workload.
8. Sử dụng `kubectl auth whoami`, `kubectl auth can-i`, `kubectl describe rolebinding` và các API kiểm tra hiệu lực khi được phép.
9. Thực hành với ServiceAccount trong namespace riêng: đọc danh sách Pod được phép, đọc Secrets bị từ chối, rồi thêm binding thứ hai để mở đọc ConfigMap.
10. Xây dựng checklist least privilege, quản lý owner/IdP groups, ServiceAccount tokens, quyền impersonation, chống privilege escalation và runbook giải thích lỗi `Forbidden`.

## 1. RBAC đứng ở đâu trong luồng request Kubernetes?

### 1.1. Ba cửa kiểm soát

Một request gửi tới Kubernetes API server thông thường đi qua:

~~~mermaid
flowchart LR
    CLIENT["kubectl / Pod / Controller"] --> AUTHN["Authentication\nAi đang gọi?"]
    AUTHN --> AUTHZ["Authorization\nĐược phép làm gì?"]
    AUTHZ --> ADMISSION["Admission\nCó được chấp nhận theo policy?"]
    ADMISSION --> API["Thực thi API\nETCD / Controllers"]
    AUTHN -->|Không xác thực| UNAUTH["401 hoặc lỗi xác thực"]
    AUTHZ -->|Không được phép| FORBIDDEN["403 Forbidden"]
    ADMISSION -->|Không đạt policy| REJECTED["Request bị từ chối"]
~~~

1. **Authentication:** API server xác định request thuộc user/service account nào và các group/extra claims liên quan. Nguồn có thể là client certificate, token, authentication webhook hoặc OIDC integrations theo cấu hình cluster.
2. **Authorization:** Một hoặc nhiều authorizers (RBAC, Node, Webhook...) quyết định request có được thực hiện hay không. **RBAC** là cơ chế chính được dùng trong bài.
3. **Admission:** Dù authorization cho phép tạo Pod, Pod Security, ValidatingAdmissionPolicy, admission webhooks, ResourceQuota và các chính sách khác vẫn có thể từ chối manifest.

**RBAC trả lời quyền trên Kubernetes API, không phải mọi quyền trong ứng dụng.** Cho phép `get pods` không tự cho quyền gọi HTTP `GET /admin` vào web API của Pod; ứng dụng phải có authentication/authorization riêng.

### 1.2. Chủ thể, hành động, đối tượng và phạm vi

Ví dụ một câu yêu cầu:

> “Cho phép nhóm `team-dev` xem Pod và Pod logs của namespace `checkout-staging`, nhưng không được sửa Deployment hoặc đọc Secret.”

Ta tách thành:

~~~text
WHO?    Group "team-dev"
WHAT?   verbs: get, list, watch
ON?     resources: pods, pods/log
WHERE?  namespace "checkout-staging"
HOW?    Role + RoleBinding trong checkout-staging
~~~

Với Pod ứng dụng:

~~~text
WHO?    ServiceAccount "report-reader" thuộc namespace "reports"
WHAT?   verbs: get, list
ON?     resources: configmaps
WHERE?  namespace "reports"
HOW?    Role + RoleBinding trong reports
~~~

Từ bốn câu hỏi này mới thiết kế YAML. Không cấp `cluster-admin` để “thử cho chạy” khi chưa xác minh quyền thực sự cần.

### 1.3. RBAC quản lý các API verbs, không phải tất cả giao thức

Trong Kubernetes, việc `kubectl get pods` tạo HTTP request tới API server. Authorizer phân tích:

- **Verb RBAC:** `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`, `impersonate`, `bind`, `escalate`... tùy tài nguyên.
- **API group:** ví dụ `""` (core API) cho Pods/Services/Secrets/ConfigMaps; `apps` cho Deployments; `batch` cho Jobs; `autoscaling` cho HPA; `rbac.authorization.k8s.io` cho Role/Binding.
- **Resource/subresource:** `pods`, `pods/log`, `pods/exec`, `deployments/scale`, `pods/portforward`.
- **Namespace:** nơi request resource namespaced thuộc về.
- **Resource name:** chỉ khi rule áp `resourceNames` phù hợp.

Lệnh `kubectl exec` dùng API subresource `pods/exec` và thường cần `create` đối với subresource này; **quyền `get pods` không đồng nghĩa quyền exec vào container**. Đọc logs thường cần `get` trên `pods/log`; nó khác quyền exec hoặc quyền đọc Secret.

### 1.4. RBAC không phải NetworkPolicy

| RBAC | NetworkPolicy |
| --- | --- |
| Kiểm soát requests tới Kubernetes API | Kiểm soát kết nối Pod network tại datapath nếu CNI hỗ trợ |
| Ví dụ `create deployments`, `get pods/log` | Ví dụ frontend→API TCP/8080 |
| Subjects là Users, Groups, ServiceAccounts | Peers qua Pod/Namespace selectors, IPBlock |
| RoleBinding/ClusterRoleBinding quyết định phạm vi | NetworkPolicy resource namespaced, chọn Pod |
| Không thay authentication ứng dụng hay network encryption | Không thay API authorizer |

Pod có thể **không có quyền đọc Secret qua Kubernetes API** nhưng vẫn gửi HTTP request tới Service được mạng cho phép. Ngược lại, Pod có `get services` trong RBAC nhưng NetworkPolicy có thể chặn kết nối đến Pod backend. Đây là **hai lớp bảo vệ độc lập và bổ trợ**.

## 2. Bốn đối tượng RBAC và quy tắc phạm vi

### 2.1. Bảng vai trò chính

| Kubernetes resource | Phạm vi bản thân object | Nội dung | Quyền có hiệu lực |
| --- | --- | --- | --- |
| **Role** | Namespaced | Tập `rules` cho resource API trong namespace | Chưa cấp cho ai cho đến khi có binding |
| **ClusterRole** | Cluster-scoped | Tập `rules` cho namespaced/cluster resources hoặc non-resource URLs | Chưa cấp cho ai cho đến khi có binding |
| **RoleBinding** | Namespaced | `subjects` + `roleRef` (Role hoặc ClusterRole) | Cấp quyền **trong namespace của binding** |
| **ClusterRoleBinding** | Cluster-scoped | `subjects` + `roleRef` (ClusterRole) | Cấp quyền trong **phạm vi cluster** theo rules |

**Một Role không tự cấp quyền** chỉ vì nó tồn tại. Binding chính là cầu nối giữa quyền và danh tính; RoleBinding và ClusterRoleBinding **khác phạm vi**.

### 2.2. Sơ đồ namespace và cluster

~~~mermaid
flowchart TD
    USER["User, Group hoặc ServiceAccount"] --> RB["RoleBinding\nnamespace dev"]
    RB --> ROLE["Role hoặc ClusterRole"]
    RB --> NS["Quyền trên resource trong namespace dev"]
    USER --> CRB["ClusterRoleBinding\ncluster-scoped"]
    CRB --> CR["ClusterRole"]
    CRB --> ALL["Quyền trên resource theo scope ClusterRole\ncó thể nhiều namespaces / cluster"]
~~~

Ví dụ:

~~~text
RoleBinding "pod-readers" trong namespace staging:
  roleRef = ClusterRole "view"
  subject = Group "dev-readers"

→ Group dev-readers được cấp phần quyền tương ứng trong staging.
→ Không tự được cấp các quyền đó trong production.
~~~

Ngược lại:

~~~text
ClusterRoleBinding "pod-readers-global":
  roleRef = ClusterRole "view"
  subject = Group "dev-readers"

→ Những quyền namespaced trong ClusterRole có hiệu lực rộng trên
  mọi namespace, và scope của ClusterRole còn có thể gồm cluster resources.
~~~

**Khác nhau chỉ một chữ “Cluster” trong Binding nhưng có thể thay đổi rất lớn về bề mặt quyền.**

### 2.3. Role đơn giản: chỉ đọc Pod

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Role này định nghĩa quyền đọc danh sách/chi tiết/watch Pod thuộc namespace `checkout-staging`. Nó **chưa được gán cho User/Group/ServiceAccount** nào. Nó không bao gồm `pods/log`, `pods/exec`, `secrets`, `deployments` hay `pods/portforward`.

### 2.4. RoleBinding nối Role với một hoặc nhiều subjects

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-to-developers
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-dev
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Ở đây:

- `metadata.namespace` xác định **phạm vi quyền** của RoleBinding.
- `subjects[0].kind: Group` nói quyền áp dụng cho nhóm xác thực tên `team-dev`.
- `roleRef.kind: Role` + `name: pod-reader` tham chiếu Role **cùng namespace**.
- `roleRef` là điểm trỏ tới **tập rules**, không phải đối tượng User/Group.

Nếu `team-dev` không phải tên group thực được API server gắn cho người dùng, RoleBinding có thể tồn tại hợp lệ nhưng **không ai nhận được quyền mong đợi**.

### 2.5. ClusterRoleBinding chỉ tham chiếu ClusterRole

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: platform-auditors-view
subjects:
  - kind: Group
    name: platform-auditors
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
~~~

**Ví dụ để phân tích, không áp dụng nguyên xi.** ClusterRoleBinding làm quyền của ClusterRole `view` có hiệu lực **toàn cluster** đối với group. Nội dung ClusterRole `view` cụ thể có thể thay đổi bởi cấu hình cluster và aggregated ClusterRoles; phải kiểm tra rules thực trước khi quyết định.

Không thể cấu hình `ClusterRoleBinding.roleRef.kind: Role` để cấp một Role namespaced trực tiếp cho cả cluster. Muốn cấp quyền trong một namespace, chọn RoleBinding.

### 2.6. RoleBinding có thể dùng lại một ClusterRole

Ví dụ ClusterRole custom:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: pod-observer-shared
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~

Và RoleBinding trong `team-a`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: use-shared-observer
  namespace: team-a
subjects:
  - kind: Group
    name: observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: pod-observer-shared
  apiGroup: rbac.authorization.k8s.io
~~~

**ClusterRole định nghĩa rules ở phạm vi cluster object**, nhưng RoleBinding **giới hạn quyền sử dụng rules đó trong namespace `team-a`**. Muốn group `observers` có quyền ở `team-b`, tạo RoleBinding tương ứng trong `team-b` (theo owner/approval). Điều này giúp tái sử dụng policy mà không phải cấp ClusterRoleBinding toàn cluster.

### 2.7. Resources cluster-scoped không được biến thành namespaced nhờ RoleBinding

Ví dụ ClusterRole có `resources: ["nodes"]` hoặc `resources: ["namespaces"]`. Các resources này là **cluster-scoped**. Một RoleBinding trong namespace `team-a` **không cấp** quyền cluster-scoped `get nodes` theo cách nó cấp `get pods` namespaced. Để cấp quyền cho cluster resources cần ClusterRoleBinding phù hợp và review bảo mật chặt chẽ.

## 3. Ba loại chủ thể: User, Group, ServiceAccount

### 3.1. Bảng so sánh

| Subject kind | Danh tính đến từ đâu? | Có đối tượng Kubernetes thường dùng `kind: ...` để tạo? | Trường trong `subjects` |
| --- | --- | --- | --- |
| **User** | Client certificates, OIDC/IdP hoặc auth webhook | **Không có User API object RBAC chuẩn** | `kind: User`, `name`, `apiGroup: rbac.authorization.k8s.io` |
| **Group** | Membership/claims từ hệ thống xác thực | **Không có Group API object RBAC chuẩn** | `kind: Group`, `name`, `apiGroup: rbac.authorization.k8s.io` |
| **ServiceAccount** | Kubernetes `ServiceAccount` namespaced, thường được Pod dùng | **Có**: `apiVersion: v1; kind: ServiceAccount` | `kind: ServiceAccount`, `name`, `namespace`; không cần `apiGroup` (core group) |

**User/Group không phải đối tượng bạn tạo bằng `kubectl create user` rồi tự xuất hiện trong API server theo RBAC chuẩn.** Gán quyền User/Group chỉ nối tên danh tính; việc định danh xác thực thuộc thiết lập authn/IdP.

### 3.2. User: tên phải khớp chính xác

Ví dụ:

~~~yaml
subjects:
  - kind: User
    name: dev.user@example.com
    apiGroup: rbac.authorization.k8s.io
~~~

Đây là **tên User minh họa**, không phải email được Kubernetes xác minh tự động. Một cluster có thể dùng username `dev.user@example.com`, cluster khác dùng ID ổn định `oidc:1234abcd` hoặc prefix theo OIDC; tên thực phải được xác nhận từ authenticator.

**Không coi địa chỉ email trong YAML là bằng chứng người sở hữu email sẽ đăng nhập với tên đó.** Nếu IdP mapping dùng username khác, binding không khớp.

### 3.3. Group: membership đến từ authentication

~~~yaml
subjects:
  - kind: Group
    name: team-payments-readers
    apiGroup: rbac.authorization.k8s.io
~~~

Kubernetes dùng **group names mà authenticator chuyển cho API server**. Group có thể đến từ OIDC claims, client certificate organization (theo cách cấu hình), authentication webhook hoặc mapping của platform. Một thay đổi membership ở IdP có thể làm quyền Kubernetes **của người dùng thay đổi dù RBAC YAML không đổi**.

Nên gán quyền cho Group khi nhiều nhân sự có cùng chức năng (developers, on-call, auditors), để onboarding/offboarding do IdP quản lý. Với quyền ngắn hạn/nhạy cảm, cần quy trình approval, audit và time-bounded access.

### 3.4. ServiceAccount: danh tính của workload

Ví dụ tạo ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reports
~~~

Danh tính username thường là:

~~~text
system:serviceaccount:reports:report-reader
~~~

Những group tiêu biểu mà ServiceAccount được nhận diện:

~~~text
system:serviceaccounts
system:serviceaccounts:reports
system:authenticated
~~~

Đây là nhóm hệ thống có ý nghĩa đặc biệt; không tạo trùng các tên `system:*` cho nhóm người dùng tùy ý. Một binding tới `system:serviceaccounts` có thể ảnh hưởng **rất nhiều ServiceAccount ở nhiều namespace**.

### 3.5. User và Group đều có thể khớp một request

Một request được xác thực có:

~~~text
Username = dev.user@example.com
Groups   = ["team-dev", "system:authenticated"]
~~~

Nếu RoleBinding A cấp `get pods` cho User đó và RoleBinding B cấp `list configmaps` cho Group `team-dev`, user **có cả hai quyền** trong phạm vi được binding cấp. Không cần một RoleBinding duy nhất chứa tất cả; quyền được **cộng dồn**.

### 3.6. Subject không phải “trỏ tới” tài nguyên namespace của User/Group

Trong `subjects`:

~~~yaml
- kind: User
  name: dev.user@example.com
  apiGroup: rbac.authorization.k8s.io
~~~

Không có `namespace` dành cho User và Group theo semantics RBAC chuẩn. Những danh tính này tồn tại ở lớp authentication, không phải một API object User/Group namespaced.

Trong khi đó:

~~~yaml
- kind: ServiceAccount
  name: report-reader
  namespace: reports
~~~

Trường `namespace` xác định **ServiceAccount nào** được chọn. Nó **không nhất thiết bằng namespace của RoleBinding**; phải hiểu rõ trường hợp khác namespace để không mở nhầm quyền.

## 4. Gán quyền cho User: quyền cá nhân và giới hạn namespace

### 4.1. Ví dụ một người được đọc Pods và logs trong staging

Yêu cầu: User `dev.user@example.com` được xem Pod, danh sách Pod, theo dõi trạng thái và đọc logs trong namespace `checkout-staging`, nhưng **không có quyền exec, sửa Deployment hoặc đọc Secret** nhờ các rules này.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-log-reader
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources:
      - pods
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources:
      - pods/log
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-log-reader-user
  namespace: checkout-staging
subjects:
  - kind: User
    name: dev.user@example.com
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-log-reader
~~~

Chính sách **chưa được xác minh đối với một User thực** chỉ bằng việc đặt tên email. Platform/IdP owner phải xác nhận `dev.user@example.com` là username mà API server nhận, và namespace đã tồn tại. **Không apply minh họa cho người thật ngoài quy trình phê duyệt.**

### 4.2. Phân tích từng lệnh kubectl

Theo đúng namespace và nếu User không có các binding khác:

| Hành động | API permission cần | Kỳ vọng từ Role trên |
| --- | --- | --- |
| `kubectl -n checkout-staging get pods` | `list pods` | Được cấp |
| `kubectl -n checkout-staging get pod my-pod` | `get pods` | Được cấp |
| `kubectl -n checkout-staging logs my-pod` | `get pods/log`; thực tế client có thể cần truy vấn Pod metadata | Được cấp các quyền liên quan |
| `kubectl -n checkout-staging exec my-pod -- sh` | `create pods/exec` (thường) | **Không được cấp** |
| `kubectl -n checkout-staging get secrets` | `list secrets` | **Không được cấp** |
| `kubectl -n checkout-staging scale deployment/api --replicas=5` | `update deployments/scale` | **Không được cấp** |
| `kubectl -n checkout-production get pods` | `list pods` trong production | **Không được cấp từ binding này** |

**Cột “không được cấp” không nhất thiết đồng nghĩa request bị từ chối tuyệt đối** nếu User có RoleBinding/ClusterRoleBinding khác, authorizer khác hoặc quyền nhóm bổ sung. Phải xét **tổng quyền thực tế**.

### 4.3. Khi nào nên gán cho User trực tiếp?

Cấp trực tiếp User phù hợp hơn trong tình huống đặc biệt như tài khoản kiểm toán ngắn hạn có username ổn định, nhưng thường khó quản lý ở quy mô tổ chức:

- Người đổi email/username khiến binding cũ không khớp; hoặc quyền cũ bị bỏ quên.
- Onboarding/offboarding phải cập nhật nhiều bindings.
- Quyền riêng không phản ánh role chức năng và khó audit toàn cảnh.
- Có nguy cơ gán nhầm cho một danh tính gần giống tên thật.

**Ưu tiên Group có quy trình IdP membership được kiểm soát** cho quyền chung, chỉ dùng User binding trực tiếp khi có lý do rõ, owner và hạn kết thúc.

### 4.4. Username là chuỗi chính xác, không phải pattern

`subjects[].name` dành cho User không tự hỗ trợ wildcard:

~~~yaml
subjects:
  - kind: User
    name: dev-*
    apiGroup: rbac.authorization.k8s.io
~~~

Không nên hiểu `dev-*` là tất cả user bắt đầu bằng `dev-`; API sẽ so khớp **tên subject cụ thể** theo semantics của nó, không tự mở wildcard cho username. Muốn cấp cho một nhóm người, dùng **Group do authenticator cấp**.

## 5. Gán quyền cho Group: đơn giản hóa quản trị nhân sự

### 5.1. Một nhóm được xem workload ở staging

Giả sử IdP của tổ chức cung cấp group thực tên `team-checkout-observers`. Ta tạo Role trong namespace và RoleBinding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-observer
  namespace: checkout-staging
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-observer-group
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-checkout-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-observer
~~~

Tất cả user **được authenticator gắn group đó** sẽ hưởng quyền này trong namespace `checkout-staging`. Người không thuộc group không được cấp từ binding này. Nếu namespace `checkout-prod` cần policy khác, phải có binding có chủ đích ở đó.

### 5.2. Tại sao Group nên được quản lý ngoài RBAC?

RBAC YAML chỉ nói:

~~~text
Group "team-checkout-observers" → Role "checkout-observer"
~~~

Nó **không quy định ai được thêm/bớt vào group**. IdP, SSO và security governance cần:

1. Xác thực người dùng và quản lý membership.
2. Quyền phê duyệt join/leave group, kết thúc quyền khi nghỉ việc.
3. Mapping các claims từ token/certificate thành group trong Kubernetes.
4. Thời gian cập nhật group token và thời điểm cần login lại.
5. Audit quyền truy cập và thay đổi membership.

Một user mới được thêm group có thể cần **nhận credentials/token mới** để group claims cập nhật tùy hệ thống xác thực. Đừng kết luận RoleBinding lỗi chỉ vì chỉnh group trong IdP rồi token cũ chưa phản ánh.

### 5.3. Groups hệ thống cần đặc biệt thận trọng

Ví dụ có những group tên `system:authenticated`, `system:unauthenticated`, `system:serviceaccounts` và `system:serviceaccounts:<namespace>`.

**Không tạo binding nhạy cảm cho `system:authenticated`** chỉ vì “chúng tôi chỉ có người nội bộ”. Group này có thể bao gồm rất nhiều chủ thể đã xác thực, kể cả ServiceAccounts trong cluster.

**Không gán `cluster-admin` cho `system:serviceaccounts` hoặc `system:authenticated`** để “chữa quyền” — thao tác này có thể mở toàn cluster cho hầu hết workloads/clients.

Group đặc quyền như `system:masters` có semantics đặc biệt trong một số cấu hình và tuyệt đối không dùng làm group tùy ý. Tên nhóm hệ thống phải được hiểu theo chính sách Kubernetes và thiết lập authn của cluster.

### 5.4. Quyền từ nhiều group cộng dồn

Một User có groups `team-checkout-observers` và `oncall-checkout`. Nếu nhóm thứ nhất được đọc Pod và nhóm thứ hai được `patch deployments` trong cùng namespace, User có thể thực hiện **cả hai** thao tác; không có logic ưu tiên nhóm “observer” phủ quyết nhóm “oncall”.

~~~text
Group observer  → allow get/list/watch Pods
Group oncall    → allow patch Deployments
User thuộc cả hai
→ quyền tổng là hợp của các grants
~~~

Đây là lý do membership nhóm rộng, nhóm chéo tổ chức và group có `cluster-admin` phải được audit ngay cả khi một RoleBinding cụ thể trông rất hẹp.

### 5.5. Pattern nhóm theo chức năng và môi trường

| Group chức năng | Scope hợp lý | Quyền mẫu |
| --- | --- | --- |
| `team-checkout-viewers` | Namespace staging | Get/list/watch workloads và Pod logs |
| `team-checkout-deployers` | Staging hoặc namespace được owner phê duyệt | Patch/update một số workload theo quy trình |
| `team-checkout-oncall` | Production, có hạn/approval | Quan sát và thao tác khắc phục có kiểm soát |
| `platform-auditors` | Những namespace cần audit | Read-only dữ liệu đã xác định, tránh Secrets nếu không cần |
| `platform-cluster-admins` | Cluster-wide với phê duyệt đặc biệt | Quản trị hạ tầng, bảo vệ mạnh credentials |

Bảng chỉ mô tả **thiết kế minh họa**, không phải cấp quyền sẵn có. Kể cả `read-only` trên Secrets vẫn là quyền nhạy cảm vì có thể đọc credentials.

## 6. Gán quyền cho ServiceAccount: danh tính cho Pod

### 6.1. ServiceAccount không phải human user

`ServiceAccount` là danh tính Kubernetes được tạo/đặt trong namespace. Nó phù hợp cho:

- Controller/operator cần watch Kubernetes objects.
- CI runner hoặc Job được cấp quyền chính xác cho một namespace.
- Ứng dụng cần đọc một ConfigMap/Lease cụ thể qua API.
- Monitoring agent cần quan sát tài nguyên được phê duyệt.

**Nhiều ứng dụng không cần gọi Kubernetes API** và không cần ServiceAccount token được mount. Đừng cấp quyền API chỉ vì Pod chạy trong Kubernetes.

### 6.2. Tạo ServiceAccount riêng thay vì dùng `default`

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-controller
  namespace: billing
  labels:
    app.kubernetes.io/name: invoice-controller
~~~

Mỗi namespace thường có ServiceAccount tên `default`. Pod không khai báo `serviceAccountName` thường chạy dưới `default`. Dùng ServiceAccount chuyên dụng giúp:

- Phân biệt quyền theo workload.
- Tránh gán quyền quá rộng cho mọi Pod sử dụng default SA.
- Dễ xác định owner và truy vết audit.
- Dễ thu hồi hoặc thay đổi binding của một ứng dụng.

Chỉ tạo SA không tự cấp quyền đọc Secret hay sửa Deployment. Quyền đến từ RoleBinding/ClusterRoleBinding và các authorizers khác.

### 6.3. RoleBinding cho ServiceAccount trong cùng namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: invoice-job-reader
  namespace: billing
rules:
  - apiGroups: ["batch"]
    resources: ["jobs"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-controller-jobs
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-controller
    namespace: billing
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: invoice-job-reader
~~~

**`subjects[].namespace` là nơi ServiceAccount tồn tại**; `metadata.namespace` của RoleBinding là nơi quyền được cấp. Trong ví dụ hai giá trị cùng là `billing`.

### 6.4. Gắn ServiceAccount vào Pod

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker
  namespace: billing
spec:
  serviceAccountName: invoice-controller
  automountServiceAccountToken: true
  containers:
    - name: worker
      image: example.invalid/invoice-worker:1.0
      command: ["/app/worker"]
~~~

Ví dụ trên **chỉ minh họa fields**, image là placeholder và chưa có security/resources; không áp trực tiếp. Khi Pod chạy, danh tính API mà token ServiceAccount đại diện thường là:

~~~text
system:serviceaccount:billing:invoice-controller
~~~

Gán RoleBinding cho SA nhưng Pod dùng `serviceAccountName: default` thì Pod **không nhận quyền của SA invoice-controller**. Phải kiểm tra Pod spec thực tế, không đoán từ tên Deployment.

### 6.5. ServiceAccount token: sử dụng ngắn hạn và giới hạn phạm vi

Trên Kubernetes hiện đại, ServiceAccount token được cấp qua **TokenRequest API** và thường được mount bằng **projected volume** có vòng đời/rotation được quản lý. Không nên dùng pattern cũ tạo Secret chứa token tồn tại vô thời hạn cho mọi Pod. Token là **credential nhạy cảm**:

- Không in token ra logs, terminal recordings, artifact hoặc commit Git.
- Không đưa token vào ConfigMap/ứng dụng chỉ để dễ dùng.
- Không cấp ClusterRoleBinding rộng cho ServiceAccount token được ứng dụng Internet-facing giữ.
- Nếu ứng dụng không cần Kubernetes API, đặt `automountServiceAccountToken: false` trong Pod/SA theo chính sách.
- Dùng audience/expiration phù hợp qua TokenRequest khi cần truy cập API, và tuân thủ OIDC/platform token management.
- Có kế hoạch thu hồi/thay ServiceAccount binding nếu workload bị compromise.

**`automountServiceAccountToken: false` không làm ServiceAccount mất danh tính RBAC**; nó chỉ ngăn mount token mặc định vào Pod trong trường hợp đó. Nếu workload không có credential phù hợp, nó sẽ không thể xác thực request API theo ServiceAccount qua đường mặc định.

### 6.6. Chia sẻ ServiceAccount giữa nhiều Pods tạo quyền chung

Nếu tất cả 10 Pods của một Deployment cùng `serviceAccountName: invoice-controller`, tất cả có cùng identity dùng để truy cập API và được cấp tổng quyền qua binding. Không có ràng buộc “Pod tên A được quyền, Pod tên B không” mặc định trong RBAC theo tên Pod.

Nếu hai workload cần quyền khác nhau:

~~~text
invoice-api   → ServiceAccount invoice-api   → RoleBinding đọc ConfigMap
invoice-job   → ServiceAccount invoice-job   → RoleBinding tạo một loại Job
invoice-migrator → ServiceAccount invoice-migrator → quyền migration có hạn
~~~

Thiết kế tách SA giúp giảm blast radius. Nhưng cũng cần kiểm soát **ai có quyền tạo Pod dùng ServiceAccount có quyền mạnh**: chỉ quyền tạo workload trong namespace đôi khi đã đủ để gián tiếp sử dụng token của SA đó.

### 6.7. ServiceAccount không có nghĩa cần đọc Secrets

Một ứng dụng gọi API không nhất thiết cần:

~~~yaml
resources: ["secrets"]
verbs: ["get", "list"]
~~~

Kubernetes có nhiều cách đưa Secret được phép vào Pod theo volume hoặc env; quyền `get/list secrets` qua API là khả năng đọc **nhiều dữ liệu nhạy cảm** trong namespace. Nếu không thật sự cần lập trình API Kubernetes để đọc Secret, **đừng thêm quyền này cho ServiceAccount**.

## 7. Phạm vi namespace của RoleBinding không phụ thuộc namespace của ServiceAccount

### 7.1. Ví dụ cross-namespace có chủ đích

Một Pod đọc báo cáo ở namespace `reports` cần đọc ConfigMap được lưu tại namespace `shared-config`. Theo Kubernetes RBAC, có thể cấp quyền **chỉ trong shared-config** cho ServiceAccount của Pod tại `reports`.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: shared-report-config-reader
  namespace: shared-config
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get"]
    resourceNames: ["report-settings"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-reports-to-read-settings
  namespace: shared-config
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: shared-report-config-reader
~~~

Đọc:

~~~text
ServiceAccount nguồn:
  namespace = reports
  name      = report-reader

RoleBinding chứa quyền:
  namespace = shared-config

Role được tham chiếu:
  namespace = shared-config

Quyền được cấp:
  get ConfigMap "report-settings" trong shared-config
~~~

Điều này **không phải cho Pod mount PVC hay ServiceAccount ở namespace khác**. Đây là quyền **gọi Kubernetes API** tới ConfigMap namespaced ở namespace đích. Pod phải có credential, DNS/network path tới API server và yêu cầu API đúng namespace.

### 7.2. Dễ nhầm: binding namespace so với subject namespace

Sai ý định nếu viết:

~~~yaml
metadata:
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: shared-config
~~~

Với đoạn trên, RoleBinding nằm ở `reports` và chọn **ServiceAccount thuộc shared-config**. Nó **không** có nghĩa cấp quyền vào `shared-config` cho SA `reports/report-reader`. Chỉ một lỗi đảo hai namespace có thể tạo quyền cho **sai workload**.

### 7.3. RoleBinding không tham chiếu Role ở namespace khác

`Role` là namespaced. Trong RoleBinding, `roleRef.kind: Role` trỏ tới Role **cùng namespace với RoleBinding**; không có trường `roleRef.namespace` để tham chiếu Role ở nơi khác.

Muốn dùng chung rules cho nhiều namespace:

1. Tạo **ClusterRole** có rules phù hợp (chưa gán cho ai).
2. Tạo **RoleBinding** ở từng namespace cần cấp quyền, `roleRef` tới ClusterRole đó.
3. Xem lại phạm vi nếu ClusterRole bị thay đổi vì các bindings tham chiếu cùng ClusterRole có thể cùng bị ảnh hưởng.

### 7.4. Một RoleBinding có thể nhiều subjects

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: namespace-observers
  namespace: checkout-staging
subjects:
  - kind: Group
    name: team-checkout-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: User
    name: qa.lead@example.com
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: observer-bot
    namespace: checkout-staging
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-observer
~~~

Tất cả subjects được liệt kê nhận **cùng tập quyền** trong namespace `checkout-staging`. Danh sách subjects là **OR của các chủ thể đủ điều kiện**, không yêu cầu một request đồng thời là User, Group và ServiceAccount.

### 7.5. Một ServiceAccount có thể được cấp quyền ở nhiều namespace

Ví dụ:

~~~text
RoleBinding ns-a/observer → SA monitoring/metrics-reader → read pods ở ns-a
RoleBinding ns-b/observer → SA monitoring/metrics-reader → read pods ở ns-b
RoleBinding ns-c/observer → SA monitoring/metrics-reader → read pods ở ns-c
~~~

Mô hình này phù hợp cho một controller cần quan sát có giới hạn nhiều namespaces. Nhưng mỗi namespace đích phải được owner phê duyệt, và quyền tạo RoleBinding trong namespace đó phải được kiểm soát.

**Không dùng ClusterRoleBinding như cách rút gọn vô điều kiện** nếu controller chỉ cần ba namespace. Một ClusterRoleBinding tương đương có thể mở quyền tới **toàn bộ namespace hiện tại và tương lai**, vượt phạm vi mong muốn.

## 8. Đọc Role rules chính xác: API group, resources, verbs và subresources

### 8.1. Core API group là chuỗi rỗng

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
~~~

`apiGroups: [""]` biểu thị **core API group**. Các resources như Pods, Secrets, Services, ConfigMaps, Namespaces thuộc core API; chúng không có tên group `"core"` trong manifest RBAC.

### 8.2. API group khác nhau

~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "statefulsets", "daemonsets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["batch"]
    resources: ["jobs", "cronjobs"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources: ["networkpolicies", "ingresses"]
    verbs: ["get", "list", "watch"]
~~~

Lệnh `kubectl api-resources` giúp tra **resource name, API group và namespaced hay không** theo cluster, trong phạm vi quyền được phép:

~~~bash
kubectl api-resources
kubectl api-resources --namespaced=true
kubectl api-resources --api-group=apps
kubectl explain role.rules
~~~

**Không đoán API group từ tên lệnh kubectl**. Ví dụ `kubectl scale deployment` liên quan subresource `deployments/scale` trong API group `apps`, không chỉ resource `horizontalpodautoscalers`.

### 8.3. Một số verbs cần phân biệt

| Verb | Ý nghĩa tổng quát | Ví dụ thao tác |
| --- | --- | --- |
| `get` | Đọc một object theo tên | `kubectl get pod foo` |
| `list` | Liệt kê nhiều objects | `kubectl get pods` |
| `watch` | Theo dõi thay đổi theo luồng | `kubectl get pods -w` |
| `create` | Tạo object/subresource | `kubectl create job`, `pods/exec` theo API |
| `update` | Cập nhật object bằng PUT hoặc subresource tương ứng | Thay đổi Scale target |
| `patch` | Sửa từng phần object | `kubectl patch deployment` |
| `delete` | Xóa một object | `kubectl delete pod foo` |
| `deletecollection` | Xóa tập nhiều object | DeleteCollection API theo API/server |

`watch` không tự bao hàm `list`; `get` không tự bao hàm `list`. **Đừng đặt `verbs: ["*"]`** nếu workload chỉ cần một vài thao tác quan sát.

### 8.4. Subresources là quyền riêng

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Không bằng:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
~~~

Một `get pods/log` phục vụ việc đọc logs, còn `pods/exec` có thể cho phép chạy lệnh **trong container**. Pod có thể đang giữ token, volume chứa Secret, filesystem hoặc kết nối network nhạy cảm; `exec` có tác động bảo mật lớn hơn quyền xem metadata.

Tương tự:

- `pods/portforward` cho phép mở kết nối tới port trong Pod thông qua API; tùy client/protocol có thể liên quan `create` subresource hoặc phương thức khác. Đừng nghĩ chỉ là quyền đọc Pod.
- `deployments/scale` tách khỏi `deployments`; quyền scale có thể thay đổi năng lực ứng dụng, chi phí và traffic.
- `pods/status`, `deployments/status` thường là các subresources được controller cập nhật; không gộp nhầm với quyền sửa toàn object.
- `serviceaccounts/token` liên quan TokenRequest, **quyền create ở đây có thể tạo credential cho ServiceAccount**; cần giới hạn rất chặt.

### 8.5. Quyền xem Secret là quyền nhạy cảm

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
~~~

Quyền này có thể cho phép đọc **Secret data** trong namespace, có khả năng chứa passwords, API keys, TLS private keys hoặc các credentials. Dữ liệu Secret dưới dạng base64 không phải mã hóa để giữ bí mật với user đã được quyền đọc.

**“Read-only Role” không đồng nghĩa an toàn nếu cho phép đọc Secrets.** Hãy kiểm tra cả ClusterRoles tích hợp/aggregated roles xem có `secrets` hay subresources nhạy cảm hay không trước khi binding.

### 8.6. Giới hạn theo resourceNames

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
~~~

Rule chỉ cho phép một ConfigMap cụ thể tên `app-settings` đối với các verbs phù hợp. Nhưng có các giới hạn:

- `create` không được giới hạn theo `resourceNames` theo cách thông thường vì tên resource chưa xác định ở giai đoạn authorization; **không dùng resourceNames để kỳ vọng giới hạn create**.
- `list`/`watch` với resourceNames đòi request có `metadata.name` field selector phù hợp theo semantics Kubernetes; `kubectl get configmaps` không tự trở thành liệt kê một object.
- `deletecollection` không phải phương tiện để giới hạn xóa từng object bằng resourceNames.
- Người có quyền `create` một loại resource không tự bị chặn bởi rule `resourceNames` của một verb khác.

Ví dụ để test rõ một resource:

~~~bash
kubectl -n checkout-staging get configmap app-settings
kubectl -n checkout-staging get configmaps \
  --field-selector metadata.name=app-settings
~~~

Lệnh chỉ có ý nghĩa khi đúng Role/Binding và ConfigMap tồn tại; kết quả còn phụ thuộc quyền thực tế của người chạy. **Không coi resourceNames là sandbox tổng quát ngăn mọi biến thể API thao tác tới tài nguyên khác.**

### 8.7. Wildcard `*` và tài nguyên bổ sung sau này

~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

Tập quyền này rất rộng, có thể bao gồm API resources mới do cluster cài CRDs trong tương lai và nhiều subresources nhạy cảm. Chỉ dùng trong policy quản trị đặc biệt đã được phê duyệt, **không để tiện phát triển ứng dụng**.

Ngay cả wildcard resources hoặc verbs đơn lẻ cũng có rủi ro mở rộng khi platform nâng Kubernetes version hay cài CRD; ưu tiên **liệt kê cụ thể**.

### 8.8. Non-resource URLs

Một số API endpoints không phải resource namespaced, ví dụ `/healthz`, `/readyz` hoặc đường dẫn discovery `/version` (tùy cấu hình và quyền khác). Quyền cho chúng sử dụng `nonResourceURLs` trong **ClusterRole**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: custom-api-health-reader
rules:
  - nonResourceURLs: ["/healthz"]
    verbs: ["get"]
~~~

Các quyền non-resource URL có scope cluster; dùng **ClusterRoleBinding** phù hợp khi thật sự cần. Một RoleBinding trong namespace không cấp quyền non-resource URL toàn cluster tương ứng. Các endpoints health có thể có các cơ chế truy cập khác của API server; kiểm tra nhu cầu thực, không tự mở cho công chúng.

### 8.9. Quyền API không đồng nghĩa quyền kết nối trực tiếp

Một controller có `list pods` nhưng NetworkPolicy ngăn Pod gọi API server sẽ gặp lỗi mạng, **không nhất thiết là RBAC Forbidden**. Ngược lại, mạng cho phép TCP/443 đến API server nhưng thiếu RoleBinding sẽ nhận 403 ở API authorization.

Sự phân biệt này quan trọng khi troubleshoot ServiceAccounts trong workloads có default-deny egress.

## 9. Quyền RBAC cộng dồn và các giới hạn thực tế

### 9.1. Nhiều RoleBindings là phép hợp quyền

Giả sử ServiceAccount `reports/report-reader` có:

~~~text
Binding A trong reports:
  Role pods-read      → get/list/watch pods

Binding B trong reports:
  Role configmap-read → get/list configmaps

Binding C trong reports:
  Role job-create     → create jobs
~~~

Quyền tổng trong namespace `reports`:

~~~text
{get/list/watch pods}
UNION {get/list configmaps}
UNION {create jobs}
~~~

Kubernetes RBAC chuẩn không có một RoleBinding mới với `deny secrets` để phủ quyết một binding cũ đang `get secrets`. Nếu một binding rộng gây nguy cơ, **thu hồi/sửa nguồn cấp quyền**, không thêm tên `deny-all` rồi kỳ vọng có ưu tiên.

### 9.2. Group và User bindings cũng cộng dồn

Một user có thể đồng thời nhận:

- Binding theo username trực tiếp.
- Binding qua một hoặc nhiều groups trong danh tính xác thực.
- ClusterRoleBindings áp dụng toàn cluster.
- Quyền từ các authorizers khác nếu cluster bật chúng.

Khi người dùng có quyền ngoài dự kiến, cần xem **tất cả grants phù hợp** và mapping groups thực tế; không chỉ một RoleBinding chứa tên user.

### 9.3. RoleBinding tới ClusterRole tích hợp

Một số ClusterRoles mặc định như `view`, `edit`, `admin` và `cluster-admin` tồn tại trong nhiều cluster. Quy tắc của các ClusterRoles mặc định/aggregated có thể được cập nhật hoặc mở rộng bởi cơ chế aggregation.

Hệ quả:

- **RoleBinding → ClusterRole `view`** thường cấp read-only nhiều namespaced resources, nhưng cần xem rules thực, đặc biệt resources nhạy cảm.
- **RoleBinding → ClusterRole `admin` hoặc `edit`** có thể rộng hơn nhiều người tưởng, kể cả khả năng tác động workloads có quyền nhạy cảm.
- **ClusterRoleBinding → `cluster-admin`** mang quyền rất rộng; không dùng cho debug thông thường.

Đừng giả định một tên role nghĩa là chính sách bất biến giữa các cluster. **Kiểm tra `kubectl get clusterrole <name> -o yaml` trong quyền đọc được phép** và xem ảnh hưởng aggregated CRDs.

### 9.4. Một binding rộng có thể che mọi binding hẹp

Ví dụ group đã có ClusterRoleBinding tới quyền đọc Pods toàn cluster. Sau đó bạn xóa RoleBinding đọc Pod ở namespace `dev`. User vẫn có thể đọc Pods ở `dev` vì **ClusterRoleBinding rộng còn hiệu lực**.

Tương tự, nếu RoleBinding chỉ cấp `get pods` nhưng user vẫn có thể `delete pods`, có thể họ đang nhận một quyền delete từ group khác. **Xóa một grant không bảo đảm thu hồi hiệu quả nếu còn grant chồng lắp**.

### 9.5. RBAC allow không tự vượt qua policy khác

RBAC authorizer là mô hình cho phép theo rules và không tự cung cấp deny precedence. Nhưng Kubernetes API server có thể dùng **nhiều authorizers và admission policies**. Một request được RBAC cho phép vẫn có thể thất bại vì:

- RBAC không phải authorizer duy nhất hoặc có cơ chế policy khác theo cấu hình cluster.
- Admission webhook/Pod Security/ValidatingAdmissionPolicy từ chối manifest.
- Namespace quota hoặc LimitRange.
- API validation, object immutability, resourceVersion conflicts.
- Thiếu network reachability hoặc token hợp lệ.

Vì vậy **“RBAC nói yes” không có nghĩa mọi API action đã thành công**. Phải đọc reason/message của lỗi.

## 10. Các đường leo thang đặc quyền cần kiểm soát

### 10.1. Cấp Role/Binding không phải thao tác không có rủi ro

Giả sử một người chỉ được tạo RoleBinding, nhưng không có quyền đọc Secrets. Nếu họ có thể tự tạo binding tới ClusterRole đọc Secret, họ có thể **tự mở quyền**. Kubernetes có các cơ chế kiểm tra chống privilege escalation khi tạo/cập nhật Role/ClusterRole và RoleBinding/ClusterRoleBinding.

Theo cơ chế chuẩn:

- Khi tạo/cập nhật Role hoặc ClusterRole, API server thường kiểm tra người thao tác đã có những permissions được định nghĩa trong rules chưa, hoặc có quyền đặc biệt `escalate` phù hợp.
- Khi tạo/cập nhật binding tới Role/ClusterRole, API server kiểm tra người thao tác đã có tất cả permissions của role được bind ở scope phù hợp hay có quyền `bind` trên role tương ứng.
- Các cơ chế này nhằm ngăn chủ thể chỉ có quyền chỉnh objects RBAC **tự gán cho mình đặc quyền chưa sở hữu**.

**Không coi kiểm tra này là lá chắn duy nhất**: quản trị viên hoặc một user có quyền `bind`, `escalate`, quyền impersonate, quyền tạo Pod sử dụng ServiceAccount mạnh, quyền sửa webhook... có thể có đường leo thang khác. RBAC phải được review theo **khả năng thực tế** của tất cả grants.

### 10.2. `bind`, `escalate` và `impersonate`

| Verb đặc biệt | Tài nguyên liên quan | Nguy cơ |
| --- | --- | --- |
| `bind` | Roles/ClusterRoles | Cho phép tạo binding tham chiếu role có permissions mà người tạo chưa có, nếu quyền bind đủ scope |
| `escalate` | Roles/ClusterRoles | Có thể tạo/cập nhật rules mở rộng beyond quyền hiện có |
| `impersonate` | Users/Groups/ServiceAccounts hoặc identity fields phù hợp | Có thể gửi API request mang danh tính chủ thể khác trong phạm vi được cho phép |

Không cấp những verbs này cho ServiceAccount thông thường để “tự quản role”. Chúng làm **mất hiệu lực mục tiêu least privilege** nếu dùng rộng.

### 10.3. Quyền tạo Pod có thể gián tiếp khai thác ServiceAccount mạnh

Một điểm rất quan trọng:

> Trong một namespace, nếu người dùng có thể tạo Pod và chọn `serviceAccountName` là ServiceAccount mạnh, họ có thể có khả năng chạy workload với credential của SA đó, dù không trực tiếp được cấp quyền của SA.

Ví dụ nguy hiểm:

~~~text
User "developer":
  create Pods trong namespace team-a

ServiceAccount "ops-admin":
  ClusterRoleBinding tới quyền quản trị rộng

Developer tạo Pod dùng serviceAccountName=ops-admin
→ Pod có thể nhận credential được mount và gọi API với quyền rộng.
~~~

**Vì vậy bảo vệ ServiceAccount không chỉ bằng việc khóa sửa RoleBinding.** Cần kiểm soát quyền tạo Pod/Deployment/Job, admission chính sách ServiceAccount usage, image trust, token mounts và tách workloads mạnh sang namespace/tenancy có ranh giới phù hợp.

### 10.4. Quyền `pods/exec` và `pods/portforward` cũng nhạy cảm

`exec` có thể giúp đọc filesystem chứa mounted Secrets/tokens hoặc thao tác trong Pod có network access đặc biệt. `portforward` có thể mở đường tới admin port nội bộ. Những quyền này khác đáng kể với `get pods`, dù đôi khi đội ngũ gọi chung là “quyền quan sát Pod”.

Nên:

- Chỉ cấp `get pods/log` cho nhu cầu logs thông thường.
- Cấp `pods/exec` cho on-call có approval/audit trong môi trường phù hợp.
- Không cấp `pods/portforward` cho mọi user nếu có endpoints quản trị nhạy cảm.
- Hạn chế Pod labels/owners, ServiceAccount permissions và network egress.
- Ghi nhận thao tác qua audit/tracing phù hợp, không lộ Secret nội dung logs.

### 10.5. `secrets`, `serviceaccounts/token` và quyền giả định

Quyền `get/list secrets` có thể tiết lộ credentials. Quyền `create serviceaccounts/token` có thể cho phép tạo ServiceAccount token trong phạm vi được cấp, tùy API admission và requester policies. Quyền `create pods` cùng khả năng chọn ServiceAccount có thể là đường sử dụng một danh tính khác.

Do đó một Role không có wildcard **vẫn có thể rất mạnh** nếu cấp sai resource/subresource. Mỗi rule cần review tác động bảo mật, không chỉ đếm số verbs.

### 10.6. `roleRef` bất biến sau khi tạo binding

`roleRef` trên RoleBinding/ClusterRoleBinding **không cho phép sửa trực tiếp như một field bình thường** theo semantics API Kubernetes. Nếu muốn chuyển binding sang role khác, cách thường dùng là **xóa rồi tạo lại binding** (hoặc công cụ hỗ trợ reconcile có kiểm soát), với thời gian chuyển tiếp/review phù hợp.

Ví dụ:

~~~text
RoleBinding subject = Group team-dev
roleRef = Role pod-reader

Muốn đổi roleRef → Role deployment-editor
→ lập kế hoạch thay binding, không patch roleRef nóng.
~~~

**Đừng dùng deletion/recreation vội trên production** vì có thể tạo một khoảng bị mất quyền hoặc tạm mở quyền ngoài dự kiến. Trong GitOps, quản lý thay đổi qua PR, kiểm tra rendered YAML và kế hoạch rollback.

### 10.7. Thay đổi rules của Role cũng thay quyền cho mọi binding

Giả sử Role `shared-viewer` đang được năm RoleBindings tham chiếu. Thêm `get secrets` vào `shared-viewer` có thể mở quyền đọc Secret cho **mọi subjects** của cả năm bindings trong namespace liên quan.

Muốn mở quyền chỉ cho một nhóm, thường nên tạo Role riêng hẹp và binding chỉ nhóm đó thay vì thêm permission nhạy cảm vào Role dùng chung.

### 10.8. ClusterRole aggregation có thể mở rộng quyền

ClusterRoles có thể được **tổng hợp qua `aggregationRule`** dựa trên labels của các ClusterRoles khác. Một ClusterRole tích hợp/tổng hợp có thể thay đổi rules khi component/CRD thêm ClusterRole có labels phù hợp.

Điều này đặc biệt quan trọng với những RoleBinding tham chiếu ClusterRole tích hợp `view`/`edit`/`admin`. Review:

~~~bash
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
~~~

Chỉ dùng khi có quyền xem và cần thiết. **Không sửa các ClusterRoles hệ thống** để chữa quyền của một ứng dụng nhỏ; tạo custom Role/ClusterRole tối thiểu theo nhu cầu.

## 11. Kiểm chứng danh tính và quyền bằng kubectl

### 11.1. Kiểm tra current context trước

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
~~~

**Không chia sẻ nội dung kubeconfig chứa client credentials hoặc exec auth tokens ra bên ngoài.** `kubectl config view --minify` hữu ích để biết context/namespace đang chọn nhưng output vẫn cần được xử lý an toàn.

Một nhầm context từ staging sang production có thể dẫn đến **thao tác lên nhầm cluster**, ngay cả khi RBAC cho phép. Tất cả lệnh thay đổi ở lab phải xác nhận context/namespace và owner.

### 11.2. `kubectl auth whoami`

Nếu phiên bản client/server hỗ trợ:

~~~bash
kubectl auth whoami
~~~

Lệnh này có thể cho biết username và groups mà API server nhận diện cho request hiện tại, tùy quyền và plugin xác thực. Ví dụ minh họa:

~~~text
ATTRIBUTE   VALUE
Username    dev.user@example.com
Groups      [team-checkout-observers system:authenticated]
~~~

**Không đoán group chỉ từ thông tin trong IdP dashboard nếu token/kubeconfig gửi lên API server đang dùng claims khác**. Xác định đúng username/groups giúp giải thích tại sao RoleBinding khớp hoặc không khớp.

### 11.3. `kubectl auth can-i` cho chính mình

Các lệnh kiểm tra **không thực hiện thao tác create/delete thực**, chỉ hỏi authorizer:

~~~bash
kubectl auth can-i get pods -n checkout-staging
kubectl auth can-i list pods -n checkout-staging
kubectl auth can-i get pods/log -n checkout-staging
kubectl auth can-i create pods/exec -n checkout-staging
kubectl auth can-i get secrets -n checkout-staging
kubectl auth can-i patch deployments -n checkout-staging
kubectl auth can-i update deployments/scale -n checkout-staging
kubectl auth can-i get nodes
~~~

Kết quả thường là `yes` hoặc `no`. Khi request thuộc các authorizers/admission đặc biệt, **can-i có thể không dự đoán toàn bộ kết quả cuối của một request thực**: ví dụ admission/quota có thể chặn dù authorization trả yes.

### 11.4. `kubectl auth can-i --list`

~~~bash
kubectl auth can-i --list -n checkout-staging
~~~

Lệnh có thể cung cấp bản tổng hợp quyền trong namespace theo `SelfSubjectRulesReview`, giúp phát hiện wildcard hoặc resource privileges rộng. Nhưng output **có thể không đầy đủ/không được biểu diễn toàn bộ** với một số authorizers hoặc quyền phức tạp, và không thay thế việc kiểm tra explicit actions.

**Không dùng `can-i --list` rồi kết luận user không thể làm bất cứ việc gì không liệt kê** khi cluster có authorizers ngoài RBAC hoặc quyền impersonation đặc biệt.

### 11.5. Cẩn thận với `--as` và `--as-group`

Ví dụ:

~~~bash
# Chỉ chạy nếu người thực hiện ĐƯỢC PHÉP impersonate user này.
kubectl auth can-i get pods -n checkout-staging \
  --as=dev.user@example.com

# Chỉ chạy nếu đã có quyền impersonate identity và group tương ứng.
kubectl auth can-i get pods -n checkout-staging \
  --as=dev.user@example.com \
  --as-group=team-checkout-observers
~~~

**`--as` không phải “xem quyền user khác miễn phí”.** Nó yêu cầu người gọi có quyền `impersonate` phù hợp; nếu thiếu, kết quả thường là `Forbidden` do không được impersonate, **không phải bằng chứng User đích thiếu quyền get pods**.

Đối với ServiceAccount:

~~~bash
# CŨNG yêu cầu quyền impersonate; không chạy mặc định cho user thường.
kubectl auth can-i list pods -n reports \
  --as=system:serviceaccount:reports:report-reader
~~~

Không cấp `impersonate` rộng chỉ để tiện lab. Phần thực hành ở dưới dùng **Pod với ServiceAccount token riêng trong namespace lab** để kiểm tra API theo đúng identity mà không cần impersonation từ user cá nhân.

### 11.6. Đọc RoleBinding, ClusterRoleBinding và rules

~~~bash
kubectl -n checkout-staging get roles,rolebindings
kubectl -n checkout-staging describe rolebinding checkout-observer-group
kubectl -n checkout-staging get role checkout-observer -o yaml
kubectl -n checkout-staging get rolebinding checkout-observer-group -o yaml

# Cluster-scoped chỉ khi có quyền đọc:
kubectl get clusterrolebindings
kubectl get clusterroles
~~~

Nếu thiếu quyền list ClusterRoleBindings, **không mặc định không có binding cấp quyền toàn cluster**. Hãy nhờ platform/security owner thực hiện truy vấn có quyền phù hợp và cung cấp bản tổng hợp được phép.

### 11.7. Phân biệt `whoami` với `can-i`

~~~text
kubectl auth whoami
  → Tôi được xác thực là AI? Thuộc nhóm nào?

kubectl auth can-i get pods -n staging
  → Request GET Pod trong namespace staging có được authorize?

kubectl get pods -n staging
  → API action thật; còn chịu network/admission/API availability/semantics.
~~~

**Để chẩn đoán đúng, cần cả danh tính thực, quyền tại scope đúng và lỗi request thực.**

## 12. Lab có kiểm soát: gán quyền cho ServiceAccount, kiểm chứng 200 và 403

### 12.1. Mục tiêu và phạm vi an toàn

Trong **namespace thử riêng** `rbac-subjects-lab`, bạn sẽ:

1. Tạo ServiceAccount `api-observer`.
2. Tạo Role `pod-observer` cho phép `get/list/watch pods` và `get pods/log`.
3. Tạo RoleBinding `pod-observer-to-sa` trỏ tới ServiceAccount.
4. Tạo Pod `authz-client` dùng ServiceAccount đó, có **projected token được mount chỉ để làm lab**.
5. Từ Pod gọi API server qua HTTPS: kiểm chứng **list Pods** được phép nhưng **list Secrets** và **list ConfigMaps** chưa được cấp.
6. Tạo Role/RoleBinding thứ hai cho phép đọc ConfigMaps; chứng minh **quyền cộng dồn** mà không sửa Role cũ.
7. Kiểm chứng Secrets vẫn không được cấp, rồi dọn đúng các tài nguyên lab.

**Lab không cần quyền cluster-admin, không cần tạo ClusterRoleBinding và không yêu cầu impersonation.** Nhưng để `kubectl exec` vào Pod lab, chính người chạy phải có `create pods/exec` trong namespace. Nếu không có, **bỏ bước exec** và nhờ platform reviewer được ủy quyền xác minh; không tự cấp thêm quyền cho mình.

Không chạy trên production hoặc namespace dùng chung. Không đọc dữ liệu Secret nào; chỉ hỏi API list Secrets và **chỉ quan sát HTTP status** để phân biệt quyền, không in payload/credential. Không tạo long-lived ServiceAccount token Secrets.

### 12.2. Preflight chỉ đọc

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace rbac-subjects-lab

# Các quyền sẽ cần trong namespace lab, tùy cluster policy.
kubectl auth can-i create serviceaccounts -n rbac-subjects-lab
kubectl auth can-i create roles -n rbac-subjects-lab
kubectl auth can-i create rolebindings -n rbac-subjects-lab
kubectl auth can-i create pods -n rbac-subjects-lab
kubectl auth can-i create pods/exec -n rbac-subjects-lab
~~~

`get namespace` có thể trả NotFound nếu chưa tạo. `auth can-i` trên namespace chưa tồn tại chỉ là kiểm tra authorizer, không đảm bảo namespace creation, quota/admission hoặc image pull sẽ thành công.

Chỉ khi được phép và namespace chưa thuộc quyền sở hữu của người khác:

~~~bash
kubectl create namespace rbac-subjects-lab
kubectl -n rbac-subjects-lab get roles,rolebindings,serviceaccounts,pods
~~~

Nếu namespace đã tồn tại, **xác minh owner trước** hoặc chọn namespace lab khác và thay thống nhất trong manifest/commands. Không áp tên trùng vào tài nguyên đang do nhóm khác quản lý.

### 12.3. Manifest ServiceAccount, Role và RoleBinding

Lưu thành `rbac-base.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-to-sa
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
~~~

**Phân tích quyền:**

~~~text
WHO:   system:serviceaccount:rbac-subjects-lab:api-observer
WHAT:  get/list/watch Pods; get pods/log
WHERE: rbac-subjects-lab
NOT:   list Secrets, list ConfigMaps, create pods/exec, edit Deployment
~~~

Chữ **NOT** ở trên có nghĩa **các quyền đó không được cấp bởi binding này**; vẫn cần xét binding/global authorizer khác nếu cluster đã cấu hình quyền rộng cho ServiceAccounts.

### 12.4. Pod kiểm chứng dùng token tạm của ServiceAccount

Lưu thành `rbac-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: authz-client
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
    role: authz-client
spec:
  serviceAccountName: api-observer
  # Cố ý bật trong lab để gọi Kubernetes API bằng danh tính thật.
  automountServiceAccountToken: true
  restartPolicy: Never
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Pod này có các bảo vệ:

- Chạy non-root, không privileged, không hostPath/hostNetwork.
- CPU/memory request/limit nhỏ, không tạo Service public.
- Chỉ giữ Pod thử tạm, không ghi token thành file khác.
- Dùng Kubernetes projected ServiceAccount token và CA bundle theo cơ chế Pod.
- Token được gửi qua HTTPS tới **chính Kubernetes API Service**, không gửi ngoài cluster.

Đây là **ngoại lệ có chủ đích** với khuyến nghị thông thường `automountServiceAccountToken: false`. Sau lab phải xóa Pod; workloads không gọi Kubernetes API không nên bật token mount chỉ vì copy ví dụ.

### 12.5. Áp dụng và xác nhận identity trong Pod spec

~~~bash
kubectl config current-context
kubectl -n rbac-subjects-lab get serviceaccounts,roles,rolebindings,pods

kubectl apply -f rbac-base.yaml
kubectl apply -f rbac-client.yaml

kubectl -n rbac-subjects-lab get serviceaccount api-observer
kubectl -n rbac-subjects-lab describe rolebinding pod-observer-to-sa
kubectl -n rbac-subjects-lab get pod authz-client -o wide
kubectl -n rbac-subjects-lab wait pod/authz-client \
  --for=condition=Ready --timeout=120s

# Xác nhận SA name, không cần lấy token.
kubectl -n rbac-subjects-lab get pod authz-client \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

Kết quả mong đợi từ `jsonpath` là `api-observer`. Nếu Pod Pending/ImagePullBackOff/Forbidden do admission, xem Events/quota/image policy, **không sửa bindings thành cluster-admin**.

### 12.6. Gọi API server an toàn: chỉ in HTTP status

**Điều kiện:** người chạy có `create pods/exec` trên namespace lab. Lệnh dưới **không in token và không in nội dung response**. Pod tự đọc token và CA bundle từ volume mặc định, rồi hỏi ba API URLs nội bộ qua HTTPS:

~~~bash
kubectl -n rbac-subjects-lab exec authz-client -c client -- \
  sh -c '
    set -eu
    SA=/var/run/secrets/kubernetes.io/serviceaccount
    API=https://kubernetes.default.svc
    request_status() {
      curl --silent --show-error \
        --cacert "$SA/ca.crt" \
        --header "Authorization: Bearer $(cat "$SA/token")" \
        --output /dev/null \
        --write-out "%{http_code}\n" \
        "$API$1"
    }
    echo "GET Pod list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/pods
    echo "GET ConfigMap list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/configmaps
    echo "GET Secret list:"
    request_status /api/v1/namespaces/rbac-subjects-lab/secrets
  '
~~~

**Kỳ vọng nếu cluster không có grants rộng khác:**

~~~text
GET Pod list:
200
GET ConfigMap list:
403
GET Secret list:
403
~~~

Ý nghĩa:

- `200`: API server chấp nhận danh tính và cấp quyền `list pods` trong namespace.
- `403`: request đã được xác thực nhưng **không được phép list** resource tương ứng theo authorizer; đây là kết quả mong đợi của least privilege trong lab.
- `401`: token/audience/expiration hoặc authentication thất bại.
- `000` hoặc curl error: DNS, TLS, network, Service endpoint hoặc token file có vấn đề; không thể kết luận RBAC.

**Ghi chú về token trong process:** lệnh `curl` tạo header từ token trong quá trình chạy, không in stdout nhưng credential có thể xuất hiện trong process arguments/diagnostics ngắn hạn. Chỉ dùng trong Pod demo đơn mục đích, không sử dụng trên workload production. Ứng dụng thật nên dùng **in-cluster Kubernetes client library** để quản lý token và TLS an toàn, không ghép shell header trong jobs.

**Nếu kết quả Secret list là 200 dù Role không cấp**, có thể cluster có RoleBinding/ClusterRoleBinding khác hoặc authorizer khác cấp quyền cho ServiceAccount/groups hệ thống. Không xóa các binding đó khi chưa xác minh owner; đây là dấu hiệu cần security review.

### 12.7. Tạo Role và RoleBinding thứ hai để thấy quyền cộng dồn

Lưu thành `rbac-extra-configmap.yaml`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configmap-reader-to-sa
  namespace: rbac-subjects-lab
  labels:
    app.kubernetes.io/name: rbac-subjects-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configmap-reader
~~~

Áp dụng vào lab đã phê duyệt:

~~~bash
kubectl apply -f rbac-extra-configmap.yaml
kubectl -n rbac-subjects-lab get rolebindings
kubectl -n rbac-subjects-lab describe rolebinding configmap-reader-to-sa
~~~

Chạy lại đúng phép thử API ở bước 12.6. Kỳ vọng:

~~~text
GET Pod list:       200
GET ConfigMap list: 200
GET Secret list:    403
~~~

Phân tích:

~~~text
RoleBinding pod-observer-to-sa:
  {get/list/watch pods; get pods/log}

RoleBinding configmap-reader-to-sa:
  {get/list configmaps}

Quyền ServiceAccount api-observer:
  hợp hai tập trên, trong namespace rbac-subjects-lab

Không binding nào thêm list secrets.
~~~

**Không cần restart Pod** để các quy tắc RBAC mới áp dụng về mặt authorization; các thay đổi policy được API server dùng khi xử lý requests sau khi cập nhật. Tuy vậy có thể có propagation/cache delay ở authorizers/IdP hoặc client; dùng request mới và ghi thời điểm kiểm thử.

### 12.8. Thu hồi quyền bổ sung mà giữ quyền gốc

Chỉ xóa binding **được lab tạo**:

~~~bash
kubectl -n rbac-subjects-lab delete rolebinding configmap-reader-to-sa
~~~

Sau khi quyền thay đổi có hiệu lực, phép thử list ConfigMaps phải trở về **403** nếu không còn grant khác. Pod list vẫn **200** vì RoleBinding `pod-observer-to-sa` còn.

**Không xóa Role chính để “làm mọi thứ deny” trước khi tính các bindings khác**; xóa một binding không thu hồi quyền được cấp bởi binding khác.

### 12.9. So sánh tương đương User và Group mà không cần impersonate

Trong namespace lab, xét ba phương án `subjects`:

~~~yaml
# Phương án A: User (không apply nếu không biết username thật).
subjects:
  - kind: User
    name: analyst@example.com
    apiGroup: rbac.authorization.k8s.io
~~~

~~~yaml
# Phương án B: Group (không apply nếu chưa xác minh IdP group thật).
subjects:
  - kind: Group
    name: team-analysts
    apiGroup: rbac.authorization.k8s.io
~~~

~~~yaml
# Phương án C: ServiceAccount (đã thực hành).
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: rbac-subjects-lab
~~~

**Cùng một RoleRef, nhưng nhận quyền bởi những identity khác nhau**. RBAC không tự tạo User/Group khi áp một RoleBinding mới, trong khi ServiceAccount cần API resource tồn tại để Pod sử dụng identity đó.

### 12.10. Dọn lab và xác minh

~~~bash
kubectl config current-context
kubectl -n rbac-subjects-lab get pods,serviceaccounts,roles,rolebindings

# Gỡ Pod trước để không còn sử dụng token lab.
kubectl delete -f rbac-client.yaml --ignore-not-found

# Nếu còn Role/Binding mở ConfigMaps, gỡ đúng file lab.
kubectl delete -f rbac-extra-configmap.yaml --ignore-not-found

# Gỡ Role/RoleBinding/ServiceAccount gốc.
kubectl delete -f rbac-base.yaml --ignore-not-found

kubectl -n rbac-subjects-lab get pods,serviceaccounts,roles,rolebindings
~~~

Namespace thường còn ServiceAccount `default` và các role/bindings hệ thống do admission/platform cài, **không tự xóa**. Chỉ xóa namespace `rbac-subjects-lab` nếu chính bạn tạo riêng, xác nhận không có resource thuộc người khác và được phép xóa namespace.

### 12.11. Trường hợp lab không cho phép `exec` hoặc API egress

Nếu không có quyền `pods/exec`, **không cấp cho mình** và không dùng impersonation vượt quyền:

- Người học vẫn có thể đọc `Role`, `RoleBinding` và lập bảng quyền mong đợi.
- Owner có quyền xem `auth can-i --as=system:serviceaccount:...` có thể thực hiện kiểm thử khi được phê duyệt.
- Nếu platform có sandbox/test harness dùng SelfSubjectAccessReview với ServiceAccount riêng, dùng theo hướng dẫn nội bộ.
- Nếu network policy chặn egress từ Pod tới Kubernetes API, báo **BLOCKER: API server không reachable** thay vì suy luận RoleBinding sai.

Lab đã đạt mục tiêu lý thuyết ngay khi bạn biết **nguyên tắc cấp quyền và phép hợp**; việc không đủ quyền cluster để thực thi không phải lý do mở rộng RBAC ngoài phạm vi được duyệt.

## 13. Thiết kế phân quyền RBAC theo nguyên tắc least privilege

### 13.1. Bắt đầu từ use case, không bắt đầu từ role mạnh nhất

Thay vì:

~~~text
Ứng dụng bị Forbidden
→ bind cluster-admin
→ ứng dụng hoạt động
→ để nguyên vĩnh viễn
~~~

Hãy làm:

~~~text
Ứng dụng bị Forbidden
→ xác định username/group/SA thực tế
→ xác định đúng verb + resource + apiGroup + namespace
→ tạo hoặc sửa Role/RoleBinding hẹp theo approval
→ kiểm chứng action cần thiết hoạt động
→ kiểm chứng action nhạy cảm ngoài nhu cầu vẫn bị từ chối
→ lưu manifest và owner trong GitOps
~~~

**Permission hẹp và kiểm thử tiêu cực** quan trọng như kiểm thử quyền cần thiết.

### 13.2. Tách danh tính theo môi trường

Ví dụ:

~~~text
checkout-staging:
  SA checkout-api-staging
  Group checkout-developers

checkout-production:
  SA checkout-api-prod
  Group checkout-oncall
~~~

Không dùng cùng một ServiceAccount có ClusterRoleBinding quá rộng cho cả hai môi trường chỉ vì cùng tên ứng dụng. Tách namespaces và RBAC bindings theo trust boundary giúp giảm nguy cơ một token staging làm lộ production.

Lưu ý **ServiceAccount identity gồm namespace và tên**, nên `system:serviceaccount:checkout-staging:checkout-api` khác `system:serviceaccount:checkout-production:checkout-api` dù cùng local name.

### 13.3. Role cho ứng dụng chỉ cần một loại API resource

Một controller chỉ cần đọc Leases để quan sát leader status:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: leader-lease-reader
  namespace: controllers
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["get", "list", "watch"]
~~~

Nếu controller thực sự cần cập nhật `Lease` để leader election, phải thêm `create/update/patch` theo API operations và quy trình thiết kế phù hợp. **Đừng tự cấp write từ đầu** khi chưa xác minh cách thư viện sử dụng Lease.

### 13.4. Tách xem logs khỏi exec

Role đọc logs:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Không có `pods/exec` hoặc `pods/portforward`. Đây là pattern tốt cho người chỉ cần chẩn đoán log. Với on-call cần exec, nên tạo một role/binding khác, phạm vi rõ, review quyền và ghi audit thay vì gộp exec vào mọi role quan sát.

### 13.5. Mô hình “ClusterRole template + RoleBinding per namespace”

Khi tổ chức có nhiều namespaces:

~~~text
ClusterRole "workload-metadata-reader"
  get/list/watch Pods, Deployments, Services (không Secrets)

RoleBinding trong team-a
  group team-a-viewers → ClusterRole workload-metadata-reader

RoleBinding trong team-b
  group team-b-viewers → ClusterRole workload-metadata-reader
~~~

Lợi ích là rules chuẩn hóa và các namespaces chỉ cấp cho subjects được phê duyệt. Nhưng **ClusterRole là object dùng chung**: nếu sửa rules của ClusterRole, quyền mọi bindings tới nó có thể cùng thay đổi. Đặt owner và quy trình review thay đổi quy mô cluster.

### 13.6. Quyền của CI/CD

CI/CD cần deploy ứng dụng nhưng không tự động cần `cluster-admin`. Một thiết kế nên:

- Dùng workload identity/token ngắn hạn nếu tích hợp hỗ trợ, tránh lưu kubeconfig có quyền rộng lâu dài.
- Tách CI deploy staging và production.
- Cấp trong namespace mục tiêu những verbs/resources thực cần bởi manifest/rendered template.
- Giới hạn quyền sửa RBAC/ServiceAccounts/Secrets/NetworkPolicy nếu pipeline không được ủy quyền.
- Lưu audit actor, workflow run, commit SHA và approval.
- Kiểm tra Helm/operator có tạo **cluster-scoped resources** không; những tác động này cần quy trình riêng.
- Tránh để pipeline có thể sửa RoleBinding nhằm tự cấp quyền admin.

**Cẩn thận:** quyền `create/patch deployments` có thể gián tiếp chạy container với ServiceAccount sẵn có trong namespace. Dù Role không liệt kê `secrets`, khả năng tạo workload có thể mở đường tiếp cận dữ liệu nếu không có admission và isolation phù hợp.

### 13.7. Quyền cho monitoring

Monitoring thường cần:

- Đọc discovery hoặc resource metadata của các Pod/Services/EndpointSlices phù hợp.
- Đọc metrics từ endpoints được mạng cho phép.
- Có thể đọc `pods/log` nếu thực sự thu logs qua API.

Không tự cấp:

- `get/list/watch secrets`.
- `pods/exec`.
- `create/patch/delete deployments`.
- `create serviceaccounts/token`.
- `*` resources/verbs trong mọi API groups.

Nếu monitoring thu metrics từ tất cả namespace, **ClusterRoleBinding read-only** có thể phù hợp trong một số kiến trúc, nhưng phải review rules và phương án restrict hơn (RoleBindings chọn namespaces, ServiceMonitor discovery theo tenancy) trước.

### 13.8. Quyền ServiceAccount và Pod Security

Tổ chức nên kết hợp:

1. **RBAC:** ai có thể thao tác Kubernetes API.
2. **Pod Security/admission:** Pod được chạy với securityContext/capabilities/host access nào, ServiceAccount nào được dùng theo chính sách.
3. **NetworkPolicy:** Pod có thể kết nối tới API server/đích mạng nào khi CNI hỗ trợ.
4. **Secrets management:** credential được phát hành/rotate/sử dụng ra sao.
5. **Audit:** yêu cầu API nhạy cảm được ghi nhận phù hợp.

Một lớp không thay thế lớp khác. **RBAC binding nhỏ không cứu được cluster nếu Pod vẫn có hostPath/privileged và token có quyền rộng**. Ngược lại, một Pod bị NetworkPolicy chặn traffic không có nghĩa token bị thu hồi nếu nó bị lấy cắp.

### 13.9. Inventory quyền theo workload

Một bảng vận hành:

| Workload/đối tượng | Identity | Scope | Rules tối thiểu | Owner |
| --- | --- | --- | --- | --- |
| `checkout-api` | SA `checkout/api` | `checkout` | Không cần API hoặc chỉ ConfigMap cụ thể | Checkout team |
| `invoice-controller` | SA `billing/invoice-controller` | `billing` | Get/list/watch Jobs | Billing team |
| `log-viewer` | Group `dev-observers` | `staging` | Get Pods và `pods/log` | Platform |
| `metrics-agent` | SA `observability/agent` | Namespaces được phê duyệt | Read-only discovery | Observability |
| `cluster-operator` | Group admin có bảo vệ | Cluster | Quản trị theo approval | Platform/security |

Đây là bảng mẫu, **không phải danh sách quyền có sẵn**. Khi audit, so sánh desired policy trong GitOps với bindings thực của cluster và IdP group membership; ghi rõ ngoại lệ hết hạn.

### 13.10. Tránh “quyền trôi” theo thời gian

Quyền drift có thể xuất phát từ:

- Một RoleBinding khác được tạo khẩn cấp rồi không xóa.
- Một User chuyển team nhưng vẫn giữ Group membership.
- Một ClusterRole aggregated nhận thêm rules khi cài CRD mới.
- Một ServiceAccount bị nhiều workloads dùng chung.
- Một group name OIDC thay đổi case/prefix, binding cũ không khớp hoặc khớp nhầm.
- Một Namespace được tạo mới và ClusterRoleBinding rộng tự có hiệu lực ở đó.
- Controller/Helm chart tự sinh RBAC rộng trong mỗi upgrade.

Giải pháp: inventory định kỳ, policy-as-code, audit binding changes, owner/TTL cho emergency access, least-privilege review và test quyền từ identity thật.

## 14. Runbook: User/Group/ServiceAccount bị Forbidden

### 14.1. Phân biệt 401, 403 và lỗi admission

| Lỗi | Tầng nghi vấn | Việc cần kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` hoặc token invalid/expired | Authentication | Credential, token audience/expiration, OIDC mapping |
| `403 Forbidden`: "User ... cannot list resource ..." | Authorization | Username/groups, binding, roleRef, rules, namespace |
| `Forbidden` do Pod Security/admission webhook | Admission | Pod security settings, policy, owner approval |
| `connection refused`/timeout khi tới API server | Network/API availability | DNS, CNI, NetworkPolicy, endpoint, TLS, kube-apiserver health |
| `resource not found` | API/resource/namespace | Tên đúng, apiGroup, resource existence, API discovery |
| `roleRef cannot be changed` | Binding validation | RoleBinding/ClusterRoleBinding roleRef immutable |
| `attempting to grant RBAC permissions not currently held` | RBAC escalation protection | Actor permissions, `bind`/`escalate`; cần owner phê duyệt |

Một thông báo lỗi **Forbidden** có thể do policy admission chứ không riêng RBAC; đọc **reason/message đầy đủ**, không áp một runbook cho mọi trường hợp.

### 14.2. Bước 1 — Ghi chính xác request bị từ chối

Ví dụ giả định:

~~~text
Error from server (Forbidden):
pods is forbidden: User "system:serviceaccount:billing:invoice-controller"
cannot list resource "pods" in API group "" in the namespace "billing"
~~~

Tách:

~~~text
WHO:         system:serviceaccount:billing:invoice-controller
VERB:        list
RESOURCE:    pods
API GROUP:   "" (core)
NAMESPACE:   billing
~~~

Sau đó xem Pod đó có thực sự cần `list pods` không. Nếu chỉ cần theo dõi một Job cụ thể, có thể thiết kế permission hẹp hơn thay vì cấp list toàn bộ Pods.

### 14.3. Bước 2 — Xác minh danh tính thật

Nếu đang kiểm tra quyền người dùng:

~~~bash
kubectl config current-context
kubectl auth whoami
~~~

Nếu đang kiểm tra ServiceAccount:

~~~bash
kubectl -n billing get pod TEN_POD \
  -o jsonpath='{.spec.serviceAccountName}'
kubectl -n billing get serviceaccount invoice-controller
~~~

Trường `serviceAccountName` cần khớp tên SA được binding; nếu Pod dùng `default`, binding cấp cho `invoice-controller` không liên quan.

Nếu user dùng OIDC, kiểm tra group claims thực đến API server qua công cụ được phép, không dựa vào tên nhóm nội bộ trong một tài liệu khác.

### 14.4. Bước 3 — Xác minh namespace của RoleBinding

~~~bash
kubectl -n billing get rolebindings
kubectl -n billing get rolebinding TEN_BINDING -o yaml
kubectl -n billing describe rolebinding TEN_BINDING
~~~

Kiểm tra:

- `metadata.namespace` của RoleBinding có đúng **billing** không?
- `subjects[].kind` là User/Group/ServiceAccount đúng không?
- `subjects[].name` có khớp identity tên thực không?
- Với ServiceAccount, `subjects[].namespace` có đúng namespace **của SA** không?
- `roleRef.kind` trỏ Role hay ClusterRole, `roleRef.name` có tồn tại không?

**Sai RoleBinding namespace là lỗi rất phổ biến**: một RoleBinding ở `reports` không cấp quyền list Pods trong `billing`, dù ServiceAccount subject có namespace billing.

### 14.5. Bước 4 — Xác minh Role/ClusterRole rules

~~~bash
kubectl -n billing get role TEN_ROLE -o yaml
kubectl get clusterrole TEN_CLUSTERROLE -o yaml
~~~

Lệnh nào được chạy phụ thuộc `roleRef.kind` và RBAC quyền đọc của người dùng. Kiểm tra:

~~~text
apiGroups chứa đúng group?
resources chứa đúng resource/subresource?
verbs có đúng list/get/watch/create/patch?
resourceNames có đang giới hạn tên?
Rule nằm trong Role/ClusterRole thực mà binding tham chiếu?
~~~

Nếu được cấp `get pods` nhưng lệnh yêu cầu `list pods`, phải thêm `list` khi thực sự cần. Không gộp cả `verbs: ["*"]` chỉ để giảm số lần sửa.

### 14.6. Bước 5 — Kiểm tra `can-i` theo scope

Với chính identity hiện tại:

~~~bash
kubectl auth can-i list pods -n billing
kubectl auth can-i get pods/log -n billing
kubectl auth can-i get secrets -n billing
~~~

Với ServiceAccount, nếu user **không được impersonate**, không chạy `--as` như kiểm tra mặc định. Có thể dùng Pod sandbox với SA thực như lab ở Mục 12, hoặc nhờ owner có quyền impersonate xác minh bằng công cụ được phê duyệt.

### 14.7. Bước 6 — Tìm mọi grant chồng lắp

Nếu request **được phép ngoài dự kiến**, xem:

- RoleBindings trong namespace.
- ClusterRoleBindings có thể áp dụng User/Groups/ServiceAccount.
- User thuộc nhiều groups, kể cả `system:authenticated` hoặc group hệ thống.
- Binding cho `system:serviceaccounts` hoặc `system:serviceaccounts:<namespace>`.
- Role hoặc ClusterRole đã được sửa/aggregate gần đây.
- Admission/authorization stack ngoài RBAC chuẩn.

Một binding `default-deny-role` tự đặt tên không phủ quyết ClusterRoleBinding `allow-global`. **RBAC không có deny precedence giữa RoleBindings**.

### 14.8. Bước 7 — Trường hợp RoleBinding vừa tạo nhưng vẫn 403

Có thể do:

1. User/Group name không khớp xác thực.
2. RoleBinding ở namespace sai.
3. `roleRef` trỏ Role không tồn tại hoặc không có rule phù hợp.
4. `apiGroups` sai; ví dụ dùng core group `""` nhưng object là `apps/deployments`.
5. Thiếu subresource như `pods/log` hoặc `deployments/scale`.
6. Chỉ có `get` nhưng thao tác thật là `list`.
7. `resourceNames` giới hạn tên mà request không match.
8. Có admission/authorizer khác từ chối.
9. API request được gửi bằng credential khác Pod/ServiceAccount dự kiến.
10. Token/group membership chưa được refresh hoặc authn mapping khác.

Không nên giải quyết bằng ClusterRoleBinding `cluster-admin`. Phải sửa **đúng điểm sai** trong identity, binding hoặc rules.

### 14.9. Bước 8 — Đọc audit log, nhưng giữ dữ liệu nhạy cảm

Kubernetes audit logs (nếu bật và được phân quyền) thường giúp xác định:

- `user.username`, `user.groups`.
- Verb/resource/subresource/namespace/name của API request.
- `responseStatus` và reason.
- Thời điểm và UserAgent/request context.

Chỉ platform/security owner được phép truy cập audit logs tương ứng. **Không dump audit logs có tokens/Secrets/PII vào bài lab**. Redact thông tin nhạy cảm khi gửi cho nhóm hỗ trợ.

### 14.10. Tài liệu hóa một quyết định cấp quyền

Mẫu có thể dùng trong PR:

~~~text
WHO:
  Kind: ServiceAccount
  Identity: system:serviceaccount:billing:invoice-controller

PURPOSE:
  Controller chỉ cần quan sát Job status để cập nhật nghiệp vụ.

GRANT:
  namespace: billing
  apiGroup: batch
  resources: jobs
  verbs: get,list,watch

OUT OF SCOPE:
  secrets read, pods/exec, delete jobs, cluster-scoped resources

VALIDATION:
  positive: list jobs = allowed
  negative: list secrets = denied

OWNER/APPROVAL:
  Billing team và platform security review
~~~

Quyền cần vừa đủ cho chức năng và có thể thu hồi khi workload không còn nhu cầu.

## 15. Case study: một ClusterRoleBinding vô tình mở quyền toàn cluster

### 15.1. Bối cảnh

Một nhóm phát triển xây dựng `release-observer` ở namespace `observability` để xem Pod health trong **hai namespace được ủy quyền**:

~~~text
Ứng dụng:
  ServiceAccount = observability/release-observer

Nhu cầu:
  list/watch Pods ở namespace checkout-staging
  list/watch Pods ở namespace inventory-staging

Không cần:
  get/list/watch Pods ở mọi namespace khác
  đọc Secrets
  exec vào Pods
  update Deployments
  tạo ClusterRoleBinding
~~~

Nhóm tạo ClusterRole reusable:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: release-pod-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

ClusterRole **chưa tự cấp quyền** cho ServiceAccount. Việc quyết định mức phạm vi đến từ **loại binding**.

### 15.2. Sai sót trong một PR

Một kỹ sư dùng ClusterRoleBinding để khỏi phải tạo hai RoleBindings:

~~~yaml
# MẪU SAI PHẠM VI — KHÔNG APPLY.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: release-pod-observer-global
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

Kết quả: ServiceAccount này được quyền `get/list/watch Pods` ở **mọi namespace** theo ClusterRoleBinding, không chỉ hai staging namespaces. Nó có thể đọc Pod metadata ở production, hệ thống platform hoặc namespaces mới được tạo sau này, trừ khi một lớp authorization khác có ràng buộc riêng.

**Chính xác cùng ClusterRole** nhưng **loại binding khác** tạo sự khác biệt cực lớn về scope.

### 15.3. Sửa bằng hai RoleBindings namespaced

Tạo RoleBinding ở `checkout-staging`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-observer-checkout
  namespace: checkout-staging
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

Tạo RoleBinding khác ở `inventory-staging`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-observer-inventory
  namespace: inventory-staging
subjects:
  - kind: ServiceAccount
    name: release-observer
    namespace: observability
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: release-pod-observer
~~~

**Cùng ClusterRole reusable**, mỗi RoleBinding chỉ cấp quyền trong namespace chứa binding. `subjects[].namespace: observability` chọn SA ở namespace nguồn, không kéo toàn bộ namespace observability vào phạm vi data access.

### 15.4. Không “sửa bằng cách thêm hai RoleBindings” rồi giữ ClusterRoleBinding cũ

Nếu ClusterRoleBinding rộng vẫn còn:

~~~text
ClusterRoleBinding global:
  release-observer → list Pods ở mọi namespace

RoleBinding checkout-staging:
  release-observer → list Pods ở checkout-staging

RoleBinding inventory-staging:
  release-observer → list Pods ở inventory-staging

HỢP QUYỀN = vẫn list Pods ở mọi namespace
~~~

RoleBindings hẹp **không phủ quyết** ClusterRoleBinding rộng. Muốn thu hẹp quyền thực, cần thu hồi quyền nguồn từ ClusterRoleBinding rộng theo quy trình owner/approval và xác minh không có binding khác cấp quyền tương đương.

### 15.5. Kế hoạch khắc phục an toàn

1. Xác nhận tất cả RoleBindings/ClusterRoleBindings đang áp dụng cho `release-observer` và các groups hệ thống.
2. Xác nhận scope nghiệp vụ được ủy quyền: `checkout-staging`, `inventory-staging`.
3. Tạo hai RoleBindings namespaced như trên qua GitOps, kiểm tra đúng ClusterRole rules.
4. Kiểm thử tích cực: ServiceAccount vẫn `list pods` được trong hai namespaces.
5. Phối hợp platform owner **gỡ ClusterRoleBinding global** sau khi thay thế hẹp hoạt động.
6. Kiểm thử tiêu cực: ServiceAccount **không** list được Pods ở namespace ngoài scope (trừ grants khác).
7. Xem audit logs để kiểm tra có truy cập ngoài phạm vi đã phê duyệt trong khoảng quyền rộng tồn tại không.
8. Bổ sung policy-as-code chặn ClusterRoleBinding tới ServiceAccounts của ứng dụng thông thường nếu chưa được review.

**Không tự xóa global bindings trên production khi chưa xác định ownership**; có thể gây outage cho workloads khác. Giới hạn permissions bằng thay đổi có kiểm soát, chuẩn bị rollback và kiểm chứng hiệu lực thực.

### 15.6. Bài học từ case study

Sai sót không nằm ở verbs `get/list/watch` (dù chúng vẫn có thể làm lộ metadata nhạy cảm), mà ở **phạm vi ClusterRoleBinding**. Một ClusterRole có thể được gắn bằng RoleBinding chỉ trong namespaces cần, vì vậy “tái sử dụng role” **không có nghĩa phải cấp quyền toàn cluster**.

Khi gán quyền cho user, group hoặc ServiceAccount, **loại Binding là một quyết định bảo mật ngang hàng với rules của Role**.

## 16. Những ngộ nhận về gán quyền RBAC

**"Tạo Role đã cấp quyền cho User."** Sai. Cần RoleBinding/ClusterRoleBinding khớp identity và scope.

**"RoleBinding và ClusterRoleBinding chỉ khác tên object."** Sai. Một cái giới hạn namespace, một cái có scope cluster.

**"ClusterRole chỉ cấp được bằng ClusterRoleBinding."** Sai. RoleBinding có thể tham chiếu ClusterRole để cấp quyền namespaced trong đúng namespace.

**"RoleBinding ở namespace A có thể trỏ Role ở namespace B."** Sai theo Kubernetes RBAC chuẩn. RoleRef trỏ Role cùng namespace hoặc ClusterRole global.

**"subjects[].namespace xác định nơi quyền có hiệu lực."** Sai với SA. `metadata.namespace` của RoleBinding mới xác định phạm vi quyền; subject namespace chọn SA danh tính.

**"User/Group là object Kubernetes phải tạo trước."** Sai. Tên User/Group đến từ authenticator; Kubernetes RBAC không có resource User/Group chung để tạo.

**"Name email trong subject nghĩa Kubernetes xác thực email đó."** Sai. Chỉ là chuỗi username được so khớp với danh tính đã xác thực.

**"Group role là danh sách thành viên ghi trong YAML."** Sai. Group membership do IdP/authn quản lý.

**"Một User chỉ nhận được quyền từ binding ghi đích danh User."** Sai. User còn nhận quyền qua groups và ClusterRoleBindings tương ứng.

**"Nhiều RoleBindings có deny/allow priority."** Sai. RBAC chuẩn cộng dồn quyền cho phép, không có deny rules trong Role để phủ quyết.

**"Không có binding ở namespace A thì user chắc chắn không có quyền ở đó."** Không chắc. Có thể tồn tại ClusterRoleBinding rộng hoặc authorizer khác.

**"ServiceAccount là tài khoản người dùng cho đăng nhập bằng password."** Sai. Nó là identity cho workloads/API, thường thông qua projected tokens.

**"Pod dùng ServiceAccount bất kỳ trong cluster qua serviceAccountName."** Sai. Pod serviceAccountName thông thường tham chiếu ServiceAccount trong **cùng namespace**.

**"Tạo ServiceAccount tên observer làm Pod tự dùng nó."** Sai. Pod phải dùng `serviceAccountName: observer`; nếu bỏ thì thường dùng `default`.

**"ServiceAccount không cần API vẫn phải được auto-mount token."** Sai. Nên tắt mount khi không cần, giảm diện tích lộ credential.

**"ServiceAccount token không nhạy cảm vì là Kubernetes nội bộ."** Sai. Nó là credential để gọi API theo RBAC của SA.

**"Có get pods là có exec vào Pod."** Sai. `pods/exec` là subresource riêng với quyền tương ứng.

**"Đọc logs và đọc Secrets đều chỉ là read-only nên an toàn giống nhau."** Sai. Secret data là credential nhạy cảm; Pod logs cũng có thể chứa dữ liệu nhạy cảm.

**"get pods đủ để kubectl get pods liệt kê cả namespace."** Sai. `get` một object khác `list` collection.

**"ResourceNames giới hạn được create mọi resource trong namespace."** Sai. `create` có ngữ nghĩa tên chưa xác định và không được giới hạn theo cách đó.

**"apiGroups: ['core'] đúng cho Pods."** Sai. Core API group là chuỗi rỗng `""`.

**"ClusterRoleBinding có thể roleRef tới Role namespaced."** Sai. ClusterRoleBinding tham chiếu ClusterRole.

**"Đổi roleRef bằng kubectl patch là thao tác thường."** Sai. RoleRef là trường bất biến trong binding; cần kế hoạch thay binding nếu muốn đổi.

**"Một Role có rules wildcard chỉ ảnh hưởng các resources hiện có."** Không an toàn. Wildcards có thể bao gồm thêm APIs/CRDs khi cluster được mở rộng.

**"kubectl auth can-i --as không cần quyền gì."** Sai. Impersonation cần permission phù hợp; thiếu quyền có thể khiến chính kiểm tra bị Forbidden.

**"Kubectl auth can-i yes nghĩa API request nhất định thành công."** Sai. Admission/quota/validation/network và thời điểm có thể làm request thất bại.

**"RoleBinding giúp ServiceAccount từ namespace A có quyền ở namespace B thì Pod tự mount PVC của B."** Sai. Quyền API và mount PVC cross-namespace là hai cơ chế khác.

**"Gán cluster-admin để chữa Forbidden là cách debug nhanh, sau đó có thể quên."** Sai. Nó mở đặc quyền nghiêm trọng và làm mất khả năng kiểm chứng least privilege.

**"Người tạo được Pod không có get Secrets chắc chắn không thể đụng Secrets."** Không đủ. Quyền tạo workload/mount Secret/dùng ServiceAccount có quyền mạnh có thể là đường gián tiếp; cần admission và tenancy isolation.

**"Giảm quyền bằng thêm Role tên deny."** Sai. RBAC chỉ cấp thêm allow; phải thu hồi grant rộng tại nguồn.

**"Group membership đổi trong IdP sẽ hiện trong token cũ ngay lập tức."** Không chắc. Cần xét token claims, thời hạn/refresh và mapping.

**"Xóa một RoleBinding là đã thu hồi toàn bộ quyền."** Không chắc. Các bindings khác và ClusterRoleBindings có thể còn cấp quyền.

## 17. Bài tập tự kiểm tra và đáp án gợi ý

### Bài tập 1 — Ai, quyền gì, ở đâu?

Một yêu cầu nói: “Cho phép QA xem Pod logs trong namespace `shop-staging`.” Bạn cần xác định những dữ kiện nào trước khi viết YAML?

**Gợi ý đáp án:** Chủ thể (User hay Group QA; đúng username/group từ authenticator), verbs và resources (`get pods/log`, có thể cần `get pods` theo client), namespace `shop-staging`, Role/RoleBinding owner và những quyền đã tồn tại.

### Bài tập 2 — Role không có binding

Bạn tạo Role `pod-reader` đúng rules trong namespace `team-a`, nhưng User vẫn bị Forbidden khi list Pods. Có thể vì sao?

**Gợi ý đáp án:** Chưa có RoleBinding/ClusterRoleBinding cấp rules đó cho identity/group tương ứng; kiểm tra identity, RoleBinding namespace, `roleRef` và grants hiện có.

### Bài tập 3 — Phân biệt RoleBinding và ClusterRoleBinding

Group `dev-readers` chỉ cần đọc Pods trong `staging`. Nên chọn loại binding nào để tránh mở quyền mọi namespace?

**Gợi ý đáp án:** **RoleBinding trong `staging`**, tham chiếu Role local hoặc ClusterRole reusable. Không cần ClusterRoleBinding toàn cluster.

### Bài tập 4 — ClusterRole qua RoleBinding

ClusterRole `workload-viewer` có `get/list/watch pods`. RoleBinding trong `team-a` trỏ đến ClusterRole ấy. Group subject có thể tự list Pod trong `team-b` nhờ binding này không?

**Gợi ý đáp án:** Không. RoleBinding vẫn chỉ cấp quyền **trong namespace `team-a`**; cần binding khác ở `team-b` hoặc quyền rộng khác.

### Bài tập 5 — ClusterRoleBinding tới Role

Manifest `ClusterRoleBinding.roleRef.kind: Role` có hợp lệ để cấp Role namespace `team-a` cho mọi namespace không?

**Gợi ý đáp án:** Không theo API RBAC chuẩn. ClusterRoleBinding tham chiếu **ClusterRole**, không Role namespaced.

### Bài tập 6 — User không phải API object

Bạn thêm subject `kind: User, name: alice@example.com`. Có cần chạy `kubectl create user alice` trước không?

**Gợi ý đáp án:** Không có User API object RBAC chuẩn như vậy. Username phải khớp danh tính do authenticator chuyển đến API server.

### Bài tập 7 — Group không phải danh sách trong YAML

RoleBinding tới group `data-analysts`. Ai quyết định Bob thuộc group đó?

**Gợi ý đáp án:** IdP/SSO/authentication mapping và token claims, không phải RoleBinding YAML. Security/IdP owner quản lý membership.

### Bài tập 8 — Sai username

IdP gửi username `oidc:alice-123` nhưng RoleBinding ghi `alice@example.com`. Có thể user bị Forbidden không?

**Gợi ý đáp án:** Có. RBAC match chính xác subject name; phải đối chiếu username thực (ví dụ `kubectl auth whoami` nếu được hỗ trợ).

### Bài tập 9 — Nhiều group cộng dồn

User thuộc group A (đọc Pod) và group B (patch Deployment) trong cùng namespace. Binding A chỉ là read-only; user có patch Deployment được không?

**Gợi ý đáp án:** Có thể được, nhờ quyền từ group B. RBAC grants **cộng dồn**, group A không phủ quyết group B.

### Bài tập 10 — Subject ServiceAccount đầy đủ

RoleBinding ở namespace `shared-data` muốn cấp `get configmaps` cho SA `worker` ở namespace `jobs`. Điền namespace của RoleBinding và của subject.

**Gợi ý đáp án:** `metadata.namespace: shared-data`, `subjects[].namespace: jobs`, `subjects[].name: worker`.

### Bài tập 11 — Sai namespace ServiceAccount

RoleBinding trong `reports` ghi SA name `reader`, namespace `report` (thiếu chữ s), nhưng Pod dùng SA `reports/reader`. Điều gì xảy ra?

**Gợi ý đáp án:** Subject không khớp identity thực; binding không cấp quyền cho SA `reports/reader`. Sửa YAML có kiểm soát đúng SA namespace.

### Bài tập 12 — Role khác namespace

RoleBinding ở `team-b` muốn dùng Role `reader` tạo trong `team-a`. Có thể viết `roleRef.namespace: team-a` không?

**Gợi ý đáp án:** Không. RoleRef tới Role cùng namespace binding. Nếu cần dùng chung rules, tạo ClusterRole và RoleBinding ở từng namespace.

### Bài tập 13 — RoleBinding nhiều subjects

Một RoleBinding có subjects User Alice, Group QA và SA bot. Request có phải đồng thời khớp cả ba để nhận quyền?

**Gợi ý đáp án:** Không. Mỗi subject khớp riêng đều có thể nhận quyền của roleRef; chúng được xem là **OR** đối với các chủ thể.

### Bài tập 14 — Core API group

Role muốn `get pods`. `apiGroups` nên là `["core"]` hay `[""]`?

**Gợi ý đáp án:** `[""]` là core API group. `"core"` không phải group chuẩn cho Pods.

### Bài tập 15 — Deployment API group

Role muốn `list deployments`. `apiGroups` và `resources` cần gì?

**Gợi ý đáp án:** `apiGroups: ["apps"]`, `resources: ["deployments"]`, `verbs: ["list"]` (có thể thêm get/watch theo nhu cầu).

### Bài tập 16 — get khác list

User được `get pods` nhưng `kubectl get pods` vẫn Forbidden. Vì sao?

**Gợi ý đáp án:** Lệnh liệt kê toàn namespace yêu cầu `list pods`, khác `get` một Pod theo tên. Kiểm tra actual API operation.

### Bài tập 17 — Pod logs khác Pod exec

Ứng dụng cần đọc logs của Pod, nhưng Role chỉ có `get pods`. Cần thêm resource/verb nào?

**Gợi ý đáp án:** `get pods/log` (và quyền Pods metadata cần thiết theo client), **không** thêm `pods/exec` hoặc wildcard.

### Bài tập 18 — Quyền exec nguy hiểm

User chỉ cần xem Pod status, đồng nghiệp đề xuất `create pods/exec` để debug dễ hơn. Vì sao không nên?

**Gợi ý đáp án:** Exec có thể chạy lệnh trong container, tiếp cận mounted Secrets/token/file/network. Chỉ cấp quyền hẹp như `get/list pods`; exec cần approval/audit riêng.

### Bài tập 19 — ResourceName và list

Role có `resourceNames: ["config-a"]` và verbs `get/list` trên ConfigMaps. `kubectl get configmaps` không selector có tự được allow không?

**Gợi ý đáp án:** Không mặc định. `list/watch` kèm `resourceNames` phải có `metadata.name` field selector phù hợp; lấy một object bằng tên có thể dùng `get configmap config-a`.

### Bài tập 20 — resourceNames và create

Bạn muốn cho user chỉ tạo ConfigMap tên `config-a` bằng Role chứa `resourceNames: ["config-a"]`, `verbs: ["create"]`. Có phải cơ chế giới hạn create đáng tin không?

**Gợi ý đáp án:** Không. `create` không được ràng buộc bởi `resourceNames` theo cách mong muốn. Cần admission controls/thiết kế khác; không dựa vào rule đó làm ranh giới an ninh.

### Bài tập 21 — Quyền read-only Secret

Vì sao `get/list secrets` không nên có trong Role quan sát Pod mặc định?

**Gợi ý đáp án:** Secrets có thể chứa API keys/password/private keys; quyền đọc là truy cập credentials nhạy cảm. Chỉ cấp theo use case thực và approval.

### Bài tập 22 — ServiceAccount default

Deployment có Pod không ghi `serviceAccountName`. Bạn gán RoleBinding cho SA `app-reader`, nhưng app vẫn Forbidden. Vì sao?

**Gợi ý đáp án:** Pod thường dùng ServiceAccount `default` nếu không chỉ rõ; cần đặt `serviceAccountName: app-reader` cho Pod và xác minh template thực.

### Bài tập 23 — No automount

Pod dùng `serviceAccountName: app-reader` nhưng `automountServiceAccountToken: false`, code cố đọc token path mặc định. Điều gì xảy ra?

**Gợi ý đáp án:** Token thường không được auto-mount; code không có credential ở path đó nên không thể xác thực theo SA qua cách này. RBAC binding vẫn tồn tại; cần cơ chế credential được phê duyệt nếu app thật sự cần API.

### Bài tập 24 — ServiceAccount group

Binding tới Group `system:serviceaccounts` có phạm vi tác động như thế nào?

**Gợi ý đáp án:** Có thể ảnh hưởng **mọi ServiceAccount** trên cluster theo scope binding. Rất rộng, không nên gán quyền nhạy cảm cho group này.

### Bài tập 25 — system:authenticated

Một ClusterRoleBinding cấp quyền `list secrets` cho Group `system:authenticated`. Có an toàn vì mọi request đều đã xác thực không?

**Gợi ý đáp án:** Không. Group bao gồm nhiều identities, kể cả workloads; cấp cluster-wide Secret read là rủi ro nghiêm trọng. Cần thu hồi theo owner/security change process.

### Bài tập 26 — Quyền add role

User có `create rolebindings` nhưng không có quyền đọc Secrets. Họ muốn tự bind ClusterRole đọc Secrets. API server có kiểm soát leo thang không?

**Gợi ý đáp án:** Có các kiểm tra binding/escalation và quyền đặc biệt `bind` để hạn chế tự cấp permissions chưa sở hữu. Nhưng cần review toàn diện rights và escape paths khác.

### Bài tập 27 — Impersonation

`kubectl auth can-i get pods --as=system:serviceaccount:ns:bot` trả Forbidden. Có thể kết luận bot không có `get pods` không?

**Gợi ý đáp án:** Không. Người kiểm tra có thể **không có quyền impersonate bot**, nên chính request kiểm tra bị từ chối. Cần xem lỗi chi tiết/owner được ủy quyền.

### Bài tập 28 — roleRef đổi

Bạn muốn đổi một RoleBinding từ Role `viewer` sang `editor` bằng `kubectl patch rolebinding ... roleRef`. Điều gì cần nhớ?

**Gợi ý đáp án:** `roleRef` immutable. Phải lập kế hoạch thay binding (xóa/tạo mới hoặc reconciler phù hợp) với approval và quản lý cửa sổ quyền.

### Bài tập 29 — Xóa grant nhưng vẫn truy cập

User vẫn `list pods` được dù đã xóa RoleBinding của group `dev-reader`. Nêu hai nguồn quyền còn lại.

**Gợi ý đáp án:** Có thể UserBinding khác, GroupBinding khác, ClusterRoleBinding toàn cluster, hoặc authorizer khác cấp allow. Phải kiểm kê tổng permissions thực.

### Bài tập 30 — Cluster-scoped Nodes

RoleBinding trong `team-a` tham chiếu ClusterRole chứa `get nodes`. Có cấp được quyền get node cluster-scoped chỉ nhờ RoleBinding ấy không?

**Gợi ý đáp án:** Không. RoleBinding namespace không làm cluster resource như Nodes trở thành namespaced; cần ClusterRoleBinding hợp lệ theo quy trình quản trị.

### Bài tập 31 — CRD mới và wildcard

ClusterRole có `apiGroups: ["*"], resources: ["*"], verbs: ["*"]`. Khi cài CRD mới, quyền có thể mở thêm không?

**Gợi ý đáp án:** Có thể. Wildcard có thể áp dụng resources mới; đó là một lý do tránh wildcard khi muốn least privilege.

### Bài tập 32 — Gán quyền cho Pod từ namespace khác

Một SA `monitoring/scraper` cần đọc Pod trong `payments` nhưng không ở `inventory`. Nên dùng RoleBinding hay ClusterRoleBinding?

**Gợi ý đáp án:** RoleBinding ở **payments**, subject trỏ SA `monitoring/scraper`, roleRef tới Role local hoặc ClusterRole reusable. Không cấp global cho mọi namespace.

### Bài tập 33 — Gọi API 401 hay 403

Pod gọi API server bằng token đã hết hạn, nhận 401. Thêm RoleBinding có giải quyết đúng nguyên nhân không?

**Gợi ý đáp án:** Không. Đây là lỗi authentication/token; phải kiểm tra token audience/expiration/mount/refresh. RBAC xử lý khi danh tính đã được xác thực.

### Bài tập 34 — `can-i yes` nhưng create Pod vẫn bị từ chối

`kubectl auth can-i create pods -n staging` trả yes nhưng `kubectl apply` Pod bị Pod Security admission từ chối do privileged container. Có mâu thuẫn không?

**Gợi ý đáp án:** Không. RBAC authorization cấp quyền API verb, admission vẫn kiểm tra Pod policy và có thể từ chối.

### Bài tập 35 — Phân tích tình huống tổng hợp

Một ServiceAccount `observability/metrics-agent` có các grants:

~~~text
RoleBinding ở staging → ClusterRole workload-reader
  get/list/watch pods

RoleBinding ở production → Role metrics-only
  get pods/log

ClusterRoleBinding cũ → ClusterRole global-reader
  list pods
~~~

Agent có thể list Pods ở `production` không? Xóa RoleBinding `staging` có thu hồi khả năng list Pods production không?

**Gợi ý đáp án:** ClusterRoleBinding global-reader đã cấp `list pods` toàn cluster, nên **có thể list Pods production** theo RBAC chuẩn; xóa RoleBinding staging **không thu hồi** quyền global đó. Phải xử lý grant rộng theo owner và xác minh các grants còn lại.

## 18. Checklist vận hành và tổng kết

### 18.1. Trước khi cấp quyền

- [ ] Xác định **request API thật**: verb, apiGroup, resource/subresource, namespace, resourceName nếu có.
- [ ] Xác định danh tính thực: User, Group hoặc ServiceAccount; không suy từ tên Pod/email theo cảm tính.
- [ ] Với User/Group, xác nhận username và group claims do authenticator/IdP cung cấp.
- [ ] Với ServiceAccount, xác nhận namespace, name và `Pod.spec.serviceAccountName`.
- [ ] Xác định **RoleBinding** có đủ cho một namespace hay thật sự cần **ClusterRoleBinding**.
- [ ] Tránh `ClusterRoleBinding` khi chỉ cần cấp quyền cho vài namespaces.
- [ ] Phân biệt `metadata.namespace` của binding với `subjects[].namespace` của ServiceAccount.
- [ ] Dùng `Role`/`ClusterRole` có rules tối thiểu, không thêm wildcard chỉ để hết Forbidden.
- [ ] Kiểm tra quyền nhạy cảm: Secrets, ServiceAccount token, pods/exec, pods/portforward, deployments/scale, RBAC bind/escalate/impersonate.
- [ ] Kiểm tra quyền tạo Pod/Deployment có thể dẫn tới sử dụng ServiceAccount có quyền mạnh.
- [ ] Kiểm kê bindings/grants hiện có để tránh tăng quyền ngoài nhu cầu.
- [ ] Ghi owner, approval, mục đích và thời hạn đối với quyền tạm thời.

### 18.2. Khi viết manifests

- [ ] `apiVersion: rbac.authorization.k8s.io/v1` cho Role/ClusterRole/RoleBinding/ClusterRoleBinding.
- [ ] `rules[].apiGroups` đúng, core API dùng `[""]`.
- [ ] `rules[].resources` ghi resource/subresource đúng tên API, tránh nhầm `pods` với `pods/log` hay `pods/exec`.
- [ ] `rules[].verbs` đúng theo hoạt động: get khác list/watch; update khác patch.
- [ ] Dùng `resourceNames` khi có thể và hiểu hạn chế với create/list/watch.
- [ ] RoleBinding trỏ Role cùng namespace hoặc ClusterRole global; ClusterRoleBinding trỏ ClusterRole.
- [ ] Subject User/Group dùng `apiGroup: rbac.authorization.k8s.io`, tên đúng danh tính authn.
- [ ] Subject ServiceAccount có `kind: ServiceAccount`, `name` và `namespace` đúng.
- [ ] Không tự tạo YAML `kind: User` hoặc `kind: Group` như resource Kubernetes nếu hệ thống không có CRD chuyên biệt.
- [ ] Không sửa `roleRef` trực tiếp khi muốn thay role; lập kế hoạch replace binding.
- [ ] Kiểm tra rendered Helm/Kustomize manifests, đặc biệt wildcard và ClusterRoleBinding.
- [ ] Không thêm token/credentials vào Git, ConfigMap, logs hoặc artifacts.

### 18.3. Khi cấp cho ServiceAccount dùng trong Pod

- [ ] Chỉ tạo ServiceAccount riêng khi workload cần danh tính/permissions riêng.
- [ ] Xác nhận Pod thật dùng `serviceAccountName` mong muốn, không vô tình dùng `default`.
- [ ] Tắt `automountServiceAccountToken` nếu workload không cần Kubernetes API.
- [ ] Nếu cần token, dùng projected token/TokenRequest với lifecycle/rotation phù hợp.
- [ ] Không dùng long-lived ServiceAccount token Secrets như giải pháp mặc định.
- [ ] Hạn chế quyền của controllers theo verb/resource/namespace thật cần.
- [ ] Phối hợp admission để bảo vệ ServiceAccounts có quyền mạnh khỏi workload chưa được phép sử dụng.
- [ ] Đánh giá NetworkPolicy cho phép API egress khi workload cần; phân biệt lỗi mạng với Forbidden.
- [ ] Có audit/incident runbook nếu token hoặc Pod bị compromise.

### 18.4. Khi gặp Forbidden

- [ ] Xác định lỗi authentication 401, authorization 403 hay admission/validation khác.
- [ ] Dùng `kubectl config current-context` tránh chẩn đoán nhầm cluster.
- [ ] Dùng `kubectl auth whoami` khi được hỗ trợ để xác nhận username/groups hiện tại.
- [ ] Dùng `kubectl auth can-i <verb> <resource> -n <ns>` cho identity của chính mình.
- [ ] Không dùng `--as`/`--as-group` nếu không được ủy quyền impersonate.
- [ ] Đọc RoleBinding namespace/subjects/roleRef và Role rules.
- [ ] Kiểm tra `apiGroups`, `resources`/subresources, `verbs` và `resourceNames`.
- [ ] Với ServiceAccount, xác minh token mounted/valid và Pod spec đúng SA.
- [ ] Nếu request bị chặn, **không cấp cluster-admin** như cách sửa nhanh.
- [ ] Nếu request được phép ngoài dự kiến, tìm mọi GroupBinding/ClusterRoleBinding chồng lắp.
- [ ] Xem audit log qua quyền được phê duyệt; không lộ data/Secret.
- [ ] Sau sửa, thử **hành động hợp lệ** và **hành động nhạy cảm không được phép**.

### 18.5. Khi đưa vào GitOps/production

- [ ] Role/Binding manifests được quản lý theo source of truth và owner.
- [ ] Mọi thay đổi `ClusterRole` dùng chung được review ảnh hưởng tới tất cả bindings.
- [ ] ClusterRole aggregation và CRDs mới được xét trong quyền wildcard/roles tích hợp.
- [ ] Có chiến lược cập nhật binding khi `roleRef` bất biến, tránh ngắt quyền ngoài dự kiến.
- [ ] Emergency privileges có time limit/owner và được rà soát sau sự cố.
- [ ] Group membership được quản trị bởi IdP và có offboarding/audit.
- [ ] Kiểm tra cross-namespace grants, đặc biệt cho ServiceAccounts trung tâm.
- [ ] Không tạo ClusterRoleBinding để thay cho nhiều RoleBindings chỉ vì tiện.
- [ ] Không cho CI/CD tự có `bind`, `escalate` hoặc `impersonate` khi không có use case và review.
- [ ] RBAC, admission/Pod Security, NetworkPolicy, secret management và audit phối hợp thành nhiều lớp bảo vệ.

### 18.6. Bảng ghi nhớ nhanh

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| **Ai được gán quyền?** | Subject `User`, `Group` hoặc `ServiceAccount` |
| **User/Group tạo ở đâu?** | Danh tính từ authentication/IdP, **không có API object User/Group RBAC chuẩn** |
| **SA có namespace không?** | Có, username dạng `system:serviceaccount:ns:name` |
| **Quyền nằm ở đâu?** | `Role.rules` hoặc `ClusterRole.rules` |
| **Ai nối quyền với subject?** | `RoleBinding` hoặc `ClusterRoleBinding` |
| **RoleBinding cấp ở đâu?** | Namespace trong `metadata.namespace` của RoleBinding |
| **Subject SA namespace nói gì?** | Namespace nơi **ServiceAccount** tồn tại |
| **RoleBinding có tham chiếu ClusterRole?** | **Có**, nhưng quyền vẫn namespaced |
| **ClusterRoleBinding tham chiếu Role?** | **Không**, tham chiếu ClusterRole |
| **Nhiều bindings cộng dồn thế nào?** | Hợp các quyền cho phép; không có deny precedence chuẩn |
| **`get pods` có bao gồm `list pods`?** | Không |
| **`get pods` có bao gồm exec/logs?** | Không; subresources riêng |
| **`get secrets` có nhạy cảm?** | Có, có thể đọc credentials |
| **`can-i --as` dùng tự do?** | Không, cần quyền impersonate |
| **`roleRef` chỉnh sửa trực tiếp?** | Bất biến; cần thay binding có kiểm soát |
| **Gán permission thành công = thao tác API chắc thành công?** | Không; authn, admission, validation, quota, network vẫn ảnh hưởng |

### 18.7. Tư duy kiểm tra theo năm câu hỏi

Với mỗi request cần quyền, hỏi theo thứ tự:

1. **Ai đang gửi request?** Username, groups thực và ServiceAccount của Pod.
2. **Request thực là gì?** Verb, API group, resource/subresource, namespace, tên resource.
3. **Quyền nào đã được định nghĩa?** Đọc rules, không đoán từ tên `viewer`/`editor`.
4. **Binding nào cấp quyền và ở phạm vi nào?** RoleBinding hay ClusterRoleBinding, đúng subject và `roleRef`; xét cả grants chồng lắp.
5. **Có lớp nào khác tác động?** Authentication, admission, NetworkPolicy, tokens, quota, API availability, audit và ownership.

### 18.8. Kết luận

**Gán quyền trong Kubernetes RBAC là kết nối ba thành phần: danh tính (`User`/`Group`/`ServiceAccount`), tập quyền (`Role`/`ClusterRole`) và phạm vi thực thi (`RoleBinding`/`ClusterRoleBinding`).** User/Group thường do nền tảng xác thực bên ngoài xác định; ServiceAccount là Kubernetes resource có namespace và thường đại diện Pod. Nhầm tên chủ thể, API group, subresource hoặc namespace binding có thể khiến quyền **không hoạt động**, còn nhầm RoleBinding với ClusterRoleBinding có thể mở quyền **toàn cluster** ngoài ý định.

RBAC chuẩn **cộng dồn các quyền cho phép**; nó không có deny rule để phủ quyết một grant rộng. Muốn bảo vệ hệ thống, cần quản lý User/Group membership, thiết kế ServiceAccounts riêng, gán verbs/resources chính xác, kiểm soát `bind`/`escalate`/`impersonate`, tránh cấp `secrets`/`pods/exec` hoặc wildcard bừa bãi, và kiểm thử cả quyền cần thiết lẫn hành vi phải bị từ chối.

Trong quy trình triển khai, cập nhật, scheduling, autoscaling và troubleshooting Kubernetes, RBAC không đứng riêng: quyền API phối hợp với **authentication, admission, NetworkPolicy, Secret management, CSI/storage, Service routing và audit**. Một chính sách tốt cho phép workload và đội vận hành làm **đúng công việc trong đúng namespace**, đồng thời giảm phạm vi tác động khi tài khoản hoặc Pod bị compromise. Đó là nền tảng vận hành cluster theo trạng thái mong muốn **và nguyên tắc đặc quyền tối thiểu**.








