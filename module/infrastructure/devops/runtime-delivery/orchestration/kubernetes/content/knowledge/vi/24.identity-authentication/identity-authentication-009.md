# Phân biệt xác thực Kubernetes API với xác thực người dùng của ứng dụng

Một nhân viên dùng `kubectl get pods -n orders` và nhận được danh sách Pod trong cluster. Sau đó, họ mở ứng dụng `https://orders.example.invalid` nhưng nhận HTTP `401 Unauthorized` khi gọi API đọc đơn hàng. Một trường hợp khác: người dùng đăng nhập vào ứng dụng thành công, có quyền xem đơn hàng của mình, nhưng ứng dụng bị lỗi `403 Forbidden` khi cố tạo ConfigMap trên Kubernetes.

Đây không nhất thiết là lỗi cấu hình. **Kubernetes API và API nghiệp vụ của ứng dụng là hai ranh giới tin cậy và hai hệ thống xác thực/phân quyền khác nhau.** Cùng một người có thể được cấp quyền ở một hệ thống nhưng không có quyền ở hệ thống còn lại. Ngay cả khi cả hai dùng chung một Identity Provider (IdP) như hệ thống OIDC của doanh nghiệp, **token, audience, client, scope, group/role và nơi thực thi chính sách** vẫn có thể khác nhau.

> **Xác thực Kubernetes API trả lời “principal nào đang gọi kube-apiserver?”. Xác thực ứng dụng trả lời “người dùng hoặc service client nào đang gọi API nghiệp vụ?”. Kubernetes RBAC kiểm soát thao tác trên tài nguyên Kubernetes; quyền nghiệp vụ như xem đơn hàng, duyệt thanh toán hoặc quản lý dữ liệu khách hàng phải được kiểm soát ở ứng dụng hoặc hệ thống authorization được ủy quyền rõ ràng.**

Bài thuộc chương **Danh tính và xác thực** của mô-đun Kubernetes, gắn với cơ chế điều phối Pod, Deployment, Service, networking, storage, RBAC và autoscaling. Mục tiêu là vận hành workload theo trạng thái mong muốn mà vẫn **tách biệt danh tính quản trị cluster, danh tính workload và danh tính người dùng cuối**, tránh nhầm Kubernetes ServiceAccount với tài khoản người dùng ứng dụng.

Sau khi học, bạn có thể:

- Phân biệt **authentication (AuthN)**, **authorization (AuthZ)** và **admission** tại Kubernetes API với AuthN/AuthZ tại ứng dụng.
- Mô tả luồng `kubectl → kube-apiserver` qua kubeconfig, chứng chỉ client, bearer token hoặc exec credential plugin, sau đó qua authorizer và admission.
- Hiểu vai trò của **ServiceAccount**, projected bound token, `audience`, `expiration` và vì sao workload identity **không phải** end-user identity.
- Phân biệt **OAuth 2.0**, **OpenID Connect (OIDC)**, access token, ID token, session cookie và JWT validation ở ứng dụng.
- Nhận diện nơi đặt chính sách: RBAC Kubernetes, Gateway/Ingress authentication, ứng dụng hoặc policy engine nghiệp vụ.
- Giải thích đúng `401`/`403` trong từng lớp, tránh quy sai lỗi ứng dụng cho Kubernetes RBAC và ngược lại.
- Thiết kế quyền tối thiểu cho Pod chỉ gọi ứng dụng nội bộ hoặc cần gọi Kubernetes API.
- Thực hành trong namespace thử nghiệm: quan sát quyền Kubernetes bằng `kubectl auth can-i` và kiểm tra độc lập một HTTP endpoint **mô phỏng** AuthN ứng dụng, không dùng token thật.
- Xử lý rủi ro token reuse, token audience confusion, identity spoofing, proxy headers, audit và credential leakage.

## 1. Hai ranh giới tin cậy trên cùng một cluster

~~~mermaid
flowchart LR
    H["Nhân viên / kubectl"] -->|"kubeconfig + credentials"| K["Kubernetes API server"]
    K --> KA["K8s AuthN → AuthZ/RBAC → Admission"]
    KA --> OBJ["Pods, Deployments, Secrets, RBAC..."]
    U["Người dùng trình duyệt"] -->|"OIDC login / session / app access token"| EDGE["Ingress / Gateway / LB"]
    EDGE --> APP["Orders application API"]
    APP --> AA["App AuthN + AuthZ<br/>đơn hàng, tài khoản, tenant"]
    AA --> DB["Business database"]
    APP -.->|"Nếu cần Kubernetes API:<br/>workload identity riêng"| K
~~~

Có thể cả người quản trị Kubernetes và người dùng ứng dụng đều đăng nhập qua **cùng một IdP doanh nghiệp**. Điều đó **không tự nối quyền** giữa hai hệ thống: API server cần cấu hình trình xác thực phù hợp; ứng dụng cũng cần tự cấu hình OIDC/token/session validation và kiểm tra quyền nghiệp vụ.

### 1.1. So sánh theo câu hỏi thực tế

| Câu hỏi | Kubernetes API | API ứng dụng |
| --- | --- | --- |
| Endpoint được gọi | `https://kube-apiserver:6443` hoặc endpoint quản lý cluster | `https://orders.example.invalid/api/orders` |
| Ai là principal? | Người dùng/nhóm, ServiceAccount hoặc danh tính được API server công nhận | End user, mobile client, backend service, machine identity của ứng dụng |
| Credential | Client certificate, bearer token, kubeconfig exec plugin, webhook/OIDC theo cấu hình | Session cookie, OAuth/OIDC token, mTLS service identity hoặc cơ chế app được thiết kế |
| Ai xác thực? | **kube-apiserver authentication chain** | App, auth middleware, API gateway/IdP integration theo kiến trúc |
| Ai quyết định quyền? | RBAC hoặc authorizer khác do cluster cấu hình | Quyền nghiệp vụ, scopes/roles/ownership/tenant policy |
| Quyền ví dụ | `get pods`, `create deployments`, `get secrets` | `orders.read`, `orders.approve`, chỉ xem đơn của mình |
| Tài nguyên kiểm soát | API objects và các Kubernetes subresources | Business resources, records, functions và domain operations |
| Audit | Kubernetes API audit logs và controller logs theo cấu hình | Application/auth gateway/IdP audit theo chính sách |
| 401/403 | Token/identity không hợp lệ hoặc API principal thiếu quyền; còn tùy anonymous/authenticator/admission | Chưa đăng nhập/token không hợp lệ hoặc user thiếu quyền nghiệp vụ |

**Kubernetes RBAC không tự chặn HTTP request tới một Service ClusterIP**, còn đăng nhập ứng dụng thành công không tự cấp quyền gọi `kubectl`.

### 1.2. Ba loại danh tính nên ghi riêng trong sơ đồ

| Danh tính | Ví dụ | Phạm vi |
| --- | --- | --- |
| **Cluster administrator/operator identity** | User trong kubeconfig dùng exec plugin SSO | Kubernetes API verbs/resources theo authorizer |
| **Workload identity** | `system:serviceaccount:orders:orders-reader` | Quyền Pod/app gọi Kubernetes API hoặc external service qua federation tương ứng |
| **Application end-user identity** | `sub=customer-42` của IdP riêng cho ứng dụng | Quyền xem/sửa dữ liệu nghiệp vụ sau AuthN/AuthZ |

Nếu một backend cần **vừa** xử lý user request **vừa** gọi Kubernetes API, nó có **hai bối cảnh danh tính** cần quản lý: user identity cho nghiệp vụ và workload/service identity cho hạ tầng. Không gộp chúng thành “token của Pod”.

## 2. Xác thực (AuthN) khác phân quyền (AuthZ)

**Authentication** xác định principal đang gọi là ai; **authorization** xác định principal ấy có được phép thực hiện một thao tác cụ thể hay không.

~~~text
Authentication (AuthN):
  "Token/chứng chỉ này thuộc principal nào?"

Authorization (AuthZ):
  "Principal đó có được làm hành động X trên tài nguyên Y
   trong namespace/tenant Z hay không?"
~~~

Ví dụ:

- Người dùng `alice` được API server xác thực nhưng không có RBAC `delete pods` trong namespace `production` → **AuthN thành công, AuthZ từ chối**.
- Người dùng `customer-42` có session ứng dụng hợp lệ nhưng truy cập đơn hàng của `customer-99` → **AuthN thành công, AuthZ nghiệp vụ phải từ chối**.
- Một request không có token được app chấp nhận ở `/health` nhưng bị từ chối ở `/orders` → route công khai không đồng nghĩa toàn app bỏ xác thực.

### 2.1. Thêm một lớp riêng ở Kubernetes: admission

Kubernetes API có thêm **admission control** sau các bước xác thực/phân quyền phù hợp, áp dụng cho các thao tác API được hỗ trợ. Admission có thể **mutate** hoặc **validate/reject** object, chẳng hạn yêu cầu Pod dùng image được duyệt hoặc cấm privileged containers.

~~~mermaid
flowchart LR
    R["Kube API request"] --> T["TLS / Request parsing"]
    T --> N["Authentication"]
    N --> Z["Authorization<br/>RBAC / Node / Webhook / ..."]
    Z --> A["Admission<br/>mutating / validating"]
    A --> STORE["API operation / etcd"]
    Z -.->|"Forbidden"| DENY["Request rejected"]
    A -.->|"Validation failed"| DENY
~~~

**Admission không thay authentication của ứng dụng.** Một Pod thỏa Pod Security Admission không có nghĩa business endpoint của Pod đã bảo vệ user data. Tương tự, một HTTP 403 do app phát ra không nói gì về Kubernetes admission.

### 2.2. Không đoán lỗi chỉ từ status code

| Biểu hiện | Gợi ý | Không nên kết luận vội |
| --- | --- | --- |
| `kubectl` báo `Unauthorized` | Credential API server không hợp lệ/hết hạn hoặc authentication không thành công | Không phải “người dùng ứng dụng chưa đăng nhập” |
| `kubectl` báo `Forbidden` | Kubernetes authorizer không cho thao tác hoặc cơ chế từ chối khác | Không tự đồng nghĩa token chưa hợp lệ |
| HTTP `401` trên `/api/orders` | App/gateway yêu cầu đăng nhập hoặc token không hợp lệ | Không tự nghĩa Kubernetes RBAC thiếu |
| HTTP `403` trên `/api/orders/123` | App/gateway từ chối quyền trên resource | Không tự nghĩa API server từ chối `get pods` |
| HTTP `503` từ Gateway | Upstream/service/readiness/networking có thể lỗi | Không nhất thiết liên quan AuthN |
| `kubectl port-forward` bị `Forbidden` | Quyền Kubernetes API/subresource portforward thiếu | Không chứng minh ứng dụng đã xác thực đúng |

Một số API server bật/giới hạn **anonymous authentication**. Request không có credential có thể bị từ chối ở bước AuthN hoặc được nhận là `system:anonymous` rồi bị từ chối ở AuthZ; vì vậy `401`/`403` còn tùy cấu hình. Khi debug phải biết **lớp nào trả status** và ai là principal.

## 3. Luồng người dùng/operator gọi Kubernetes API

### 3.1. kubeconfig không phải tài khoản ứng dụng

`kubeconfig` mô tả các mục **cluster**, **user**, **context**:

~~~yaml
# CẤU TRÚC MINH HỌA; không phải credential thật
apiVersion: v1
kind: Config
clusters:
  - name: sandbox
    cluster:
      server: https://cluster.example.invalid:6443
      certificate-authority-data: BASE64_CA_PLACEHOLDER
users:
  - name: operator-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: sandbox-operator
    context:
      cluster: sandbox
      user: operator-sso
      namespace: team-a
current-context: sandbox-operator
~~~

**Đây là dữ liệu giả**, không chạy được nếu thiếu helper và CA hợp lệ. `users[].name` trong kubeconfig là **tên tham chiếu nội bộ của kubeconfig**, không tự là username mà API server sẽ xác thực. Principal thực tế được xác định từ credential/chứng chỉ/token sau khi được API server xác thực.

Một exec credential plugin có thể giúp người dùng lấy token ngắn hạn qua SSO/OIDC, nhưng lệnh plugin phải đến từ nguồn tin cậy; kubeconfig có thể chứa **thông tin đăng nhập hoặc lệnh sẽ được thực thi trên máy người dùng**. Không mở kubeconfig không rõ nguồn và không đưa token vào ticket/log.

### 3.2. Quy trình request thường gặp

~~~mermaid
sequenceDiagram
    actor Dev as Operator
    participant K as kubectl / kubeconfig
    participant IdP as Identity Provider
    participant API as kube-apiserver
    participant Authz as Kubernetes authorizer
    participant Store as API resource
    Dev->>K: kubectl get pods -n team-a
    K-->>IdP: exec auth helper / login nếu cần
    IdP-->>K: Credential phù hợp cho cluster
    K->>API: HTTPS request + credential
    API->>API: TLS + authentication
    API->>Authz: Principal, verb=get, resource=pods, namespace
    Authz-->>API: Allow / Deny / NoOpinion
    alt Allowed
      API->>Store: Thực hiện thao tác API
      API-->>K: Response
    else Denied
      API-->>K: Forbidden/Unauthorized phù hợp
    end
~~~

TLS xác thực **server endpoint** qua CA/hostname và bảo vệ đường truyền. Client authentication với kube-apiserver có thể dùng **client certificate**, **bearer token** hay **webhook/identity provider integration** tùy cluster. Đừng gộp việc tin TLS server certificate với việc cấp quyền Kubernetes API.

### 3.3. Các phương thức xác thực Kubernetes API thường gặp

| Cách xác thực | Chủ thể điển hình | Điều cần nhớ |
| --- | --- | --- |
| X.509 client certificate | Một số admin/operator hoặc thành phần hệ thống | Subject/common name/groups được mapping theo cấu hình; rotation và CA trust quan trọng |
| Bearer token hợp lệ | Người dùng qua IdP hoặc workload | Token cần đúng trình xác thực, audience và thời hạn tương ứng |
| OIDC/JWT qua API server authentication configuration | Người dùng/SSO | API server xác thực issuer/signature/claims theo cấu hình, map username/groups |
| Authentication webhook | Tích hợp hệ thống nhận dạng bên ngoài | API server ủy quyền quyết định xác thực cho endpoint được cấu hình |
| ServiceAccount projected token | Pod gọi API server | Principal dạng `system:serviceaccount:<ns>:<name>`, dùng TokenRequest/audience/expiration |
| Anonymous access nếu được bật | Request không có credential hợp lệ theo điều kiện | Có thể map thành `system:anonymous` và `system:unauthenticated`, cần AuthZ/anonymous config |

**Không phải mọi token JWT từ một IdP đều được Kubernetes API chấp nhận.** API server phải được cấu hình để tin issuer, audience và cơ chế xác thực tương ứng. Một access token dành cho ứng dụng có `aud=orders-api` không tự trở thành token `kubectl`.

### 3.4. Principal và groups của Kubernetes không phải role nghiệp vụ

Sau khi xác thực, API server có thể có danh tính như:

~~~text
username: alice@company.example
groups:
  - platform-readers
  - system:authenticated
~~~

Những giá trị này dùng cho **Kubernetes authorizer**, ví dụ RoleBinding/ClusterRoleBinding. Việc principal thuộc group `platform-readers` không tự cho phép họ đọc mọi đơn hàng trong ứng dụng; chỉ nếu ứng dụng có **quy trình federation và mapping riêng được thiết kế**.

## 4. Kubernetes RBAC quyết định hành động nào?

RBAC làm việc trên **verbs**, **resources/subresources**, **apiGroups**, **namespaces** và **RoleBindings/ClusterRoleBindings**. Nó không phân tích business order ID hoặc hóa đơn.

### 4.1. Role và RoleBinding

~~~yaml
# Ví dụ cấp quyền chỉ đọc Pod trong namespace lab
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-viewer
  namespace: auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-viewer-binding
  namespace: auth-lab
subjects:
  - kind: ServiceAccount
    name: auth-demo-reader
    namespace: auth-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-viewer
~~~

**Chỉ là ví dụ**, không áp tự động trong lab cơ sở. Tạo RoleBinding tăng quyền Kubernetes API cho ServiceAccount được chọn; phải có approval, threat model và quyền RBAC phù hợp. Role này **không cấp HTTP `/orders/read`**, chỉ cấp các thao tác `get/list/watch pods` trong namespace `auth-lab`.

### 4.2. Namespace scope và tài nguyên cluster-scoped

Một RoleBinding ở namespace `auth-lab` không cấp quyền `get nodes` cluster-wide chỉ vì Role chứa một resource name giống vậy. Với tài nguyên cluster-scoped như Nodes, PersistentVolumes hay ClusterRoles, cần loại binding và quyền phù hợp. Dùng quyền tối thiểu, tránh `cluster-admin` cho ứng dụng.

### 4.3. RoleBinding không tạo danh tính

Để principal được kiểm tra quyền, API server phải **xác thực được danh tính của request** trước. Nếu token không hợp lệ, cấp RoleBinding cho username tưởng tượng **không sửa được lỗi authentication**.

Ngược lại, tạo ServiceAccount object không tự cấp quyền đọc Secrets/Pods. Nó tạo một principal tiềm năng; authorizer vẫn cần policy cho phép thao tác cụ thể.

### 4.4. RBAC có ảnh hưởng tới truy cập ứng dụng qua kubectl?

Một số thao tác giúp operator tiếp cận Pod/app qua Kubernetes API:

~~~text
kubectl exec <pod> -- ...
kubectl port-forward service/<svc> 18080:80
kubectl logs <pod>
kubectl get secrets
~~~

Chúng sử dụng Kubernetes API và **các subresources/quyền riêng**, chẳng hạn `pods/exec`, `pods/portforward` hoặc `pods/log`. Một người có quyền exec/port-forward có thể tiếp cận runtime hoặc đường mạng ứng dụng theo cách không tương đương một Internet client bình thường. Vì vậy quyền này nhạy cảm và phải được cấp/audit cẩn thận.

**Ngay cả khi operator được phép port-forward tới ứng dụng, endpoint `/private` vẫn phải xác thực user/token theo thiết kế ứng dụng.** Kubernetes RBAC cho phép tạo đường kết nối không tự tạo session/permission nghiệp vụ.

## 5. ServiceAccount: danh tính workload khi gọi Kubernetes API

Một Pod có thể liên hệ Kubernetes API bằng **ServiceAccount**. Ví dụ, controller nội bộ muốn list ConfigMap trong một namespace; nó không cần dùng token của người quản trị hay danh tính người dùng web.

### 5.1. Danh tính service account theo namespace

Ví dụ:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-controller
  namespace: orders
~~~

Principal khi được API server xác thực thường có username:

~~~text
system:serviceaccount:orders:orders-controller
~~~

và có thể thuộc groups:

~~~text
system:serviceaccounts
system:serviceaccounts:orders
system:authenticated
~~~

Đây là **danh tính gọi Kubernetes API của workload**, không phải user `customer-42` đang gọi `GET /orders/123`. ServiceAccount mặc định của namespace là `default`, nhưng **không nên dùng default ServiceAccount với quyền rộng cho mọi ứng dụng**.

### 5.2. Chỉ gắn token khi thực sự cần

Pod không cần gọi Kubernetes API:

~~~yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
~~~

Image `example.invalid` chỉ là placeholder, không áp trực tiếp. Đặt `automountServiceAccountToken: false` giảm bề mặt lộ token API khi ứng dụng bị khai thác. Nó **không vô hiệu hóa ứng dụng dùng access token nghiệp vụ** từ HTTP client, và **không phải cơ chế chặn mọi đường gọi Kubernetes API**: Pod vẫn có network path/credentials khác nếu được cấp.

Với workload có lý do chính đáng gọi Kubernetes API:

~~~yaml
spec:
  serviceAccountName: orders-controller
  automountServiceAccountToken: true
~~~

Sau đó cấp **Role/RoleBinding tối thiểu** theo verbs/resources/namespace thực sự cần. Không trao quyền `list secrets`, `create pods`, `impersonate` hay `cluster-admin` nếu workflow không đòi hỏi.

### 5.3. TokenServiceAccount hiện đại thường có hạn dùng và audience

Nhiều cluster Kubernetes hiện đại cung cấp ServiceAccount token thông qua **projected volume**, dùng TokenRequest API hoặc cơ chế tương ứng. Token có thể:

- Được cấp **thời hạn ngắn** và kubelet có cơ chế làm mới.
- Có `aud` xác định API/service dự kiến nhận token.
- Có các claims liên kết với ServiceAccount/Pod tùy cách cấp.
- Bị giới hạn bởi issuer/signature và cấu hình validation của API server.
- Không tồn tại như Secret token dài hạn được tạo tự động theo cách cũ ở mọi phiên bản.

Lịch sử Kubernetes có cơ chế legacy ServiceAccount token Secret khác. **Không sao chép token trong `/var/run/secrets/kubernetes.io/serviceaccount/token` vào tài liệu, logs hoặc ticket**, kể cả trên cluster thử nghiệm.

### 5.4. Mỗi audience có mục đích riêng

~~~text
ServiceAccount token:
  sub = system:serviceaccount:orders:orders-controller
  aud = kubernetes API audience

Application access token:
  sub = customer-42
  aud = orders-api

Hai credential phục vụ hai verifier và hai quyền khác nhau.
~~~

Nếu external service định dùng Kubernetes ServiceAccount token làm workload identity, cần token với **audience phù hợp external verifier** và trust/federation đúng cấu hình. Không tái dùng mặc định token dành cho kube-apiserver để vượt qua xác thực người dùng ở backend.

**Kubernetes ServiceAccount token không tự là access token hợp lệ cho mọi ứng dụng**, và token của end user ứng dụng cũng không tự là bearer token hợp lệ cho kube-apiserver.

### 5.5. Khi Pod gọi Kubernetes API thì làm gì?

Ví dụ một ứng dụng Java trong Pod cần đọc ConfigMap để cập nhật runtime:

1. Pod gắn ServiceAccount riêng.
2. Token projected được client Kubernetes SDK dùng qua in-cluster config nếu được cấp.
3. API server xác thực token và nhận principal `system:serviceaccount:...`.
4. Kubernetes authorizer kiểm tra quyền `get configmaps` tại namespace xác định.
5. API server trả dữ liệu hoặc `Forbidden`; token không tự cấp quyền.
6. Ứng dụng vẫn phải xác thực HTTP end users ở **một lớp khác** nếu có endpoint nghiệp vụ.

Nếu app chỉ cần đọc cấu hình tĩnh, **ConfigMap volume** hoặc cơ chế configuration delivery phù hợp có thể tránh yêu cầu API permissions trực tiếp. Không tạo token mount và RBAC dư thừa chỉ để ứng dụng biết một cổng/URL.

## 6. Xác thực người dùng ứng dụng: IdP, token, session và nghiệp vụ

Ứng dụng bên trong Kubernetes vẫn là một ứng dụng web/API thông thường: nó cần xác thực và phân quyền người dùng theo **kiến trúc ứng dụng**. Kubernetes không tự thêm trang đăng nhập, hệ thống user/password, OIDC flow hoặc quyền đọc bản ghi chỉ vì container được Deployment điều phối.

### 6.1. Các pattern phổ biến

| Pattern | Credential giữa client và app | Điểm kiểm tra |
| --- | --- | --- |
| Browser + server-side session | Cookie session ngắn hạn, Secure/HttpOnly/SameSite, CSRF protection | App/backend session store + authorization |
| Browser/mobile + OIDC Authorization Code + PKCE | OAuth/OIDC tokens hoặc session sau login | IdP, token validation và app AuthZ |
| API client dùng OAuth 2.0 access token | Bearer token đúng audience/scope, thời hạn | API gateway và/hoặc resource server |
| Backend service-to-service | OAuth client credentials/mTLS/workload federation | Identity của service, scopes/policy |
| Ứng dụng nhỏ nội bộ dùng basic auth | Header Authorization qua HTTPS nếu thực sự được thiết kế | App/proxy và credential store; không dùng cho hệ thống lớn tùy tiện |

**OIDC (OpenID Connect)** là lớp danh tính xây trên OAuth 2.0; **OAuth 2.0** là framework cấp quyền delegated access. Một **ID token** thường hướng tới client OIDC cần biết user đã đăng nhập, còn **access token** hướng tới resource server/API được bảo vệ. Không dùng ID token dành cho web client thay thế access token nếu API không được thiết kế để nhận nó.

### 6.2. Luồng đăng nhập ứng dụng với OIDC

~~~mermaid
sequenceDiagram
    actor User as End user
    participant Browser as Browser/App client
    participant IdP as OIDC Identity Provider
    participant Gateway as Ingress/Gateway
    participant API as Orders API
    User->>Browser: Mở ứng dụng
    Browser->>IdP: Authorization Code + PKCE
    IdP-->>Browser: Authorization code
    Browser->>IdP: Đổi code/token theo flow an toàn
    IdP-->>Browser: Token/session theo kiến trúc
    Browser->>Gateway: HTTPS GET /api/orders + app credential
    Gateway->>API: Request qua routing đã cấu hình
    API->>API: Validate auth credential + business authorization
    API-->>Browser: 200/401/403 theo quyền nghiệp vụ
~~~

Sơ đồ minh họa flow logic; trong kiến trúc **Backend for Frontend (BFF)**, token exchange và session có thể do server thực hiện thay vì JavaScript frontend nắm token. **Không đưa access/refresh tokens vào URL, query string, logs hoặc browser localStorage theo mặc định**; chọn flow và storage theo threat model, XSS/CSRF considerations và hướng dẫn IdP.

### 6.3. Kiểm tra JWT đúng nghĩa, không chỉ decode

Nếu access token là **JWT**, resource server nên kiểm tra phù hợp:

1. **Chữ ký** với thuật toán được cho phép và key từ issuer tin cậy; không chấp nhận `alg=none` hoặc token tự ký tùy ý.
2. **`iss`** khớp identity provider/tenant được cho phép.
3. **`aud`** đúng API đích (ví dụ `orders-api`); không nhận token dành cho Kubernetes API hoặc một app khác.
4. **`exp`**, `nbf` và quy tắc thời gian phù hợp, clock skew được giới hạn.
5. **`scope`/roles/permissions`** đúng thao tác nghiệp vụ; không mặc nhiên tin mọi claim là quyền.
6. **Tenant/resource ownership** tại từng record, ví dụ user chỉ đọc đơn hàng của mình.
7. Chính sách revoke/session freshness, token replay, key rotation và error handling khi cần.

**Base64-decode JWT payload không phải xác thực.** Bất kỳ ai cũng có thể tạo một chuỗi trông giống JWT; chỉ tin claims sau khi signature, issuer, audience và các điều kiện ngữ cảnh được kiểm tra đầy đủ.

Không phải mọi access token là JWT; có thể là **opaque token** cần introspection bởi authorization server. Đừng cố decode opaque token hoặc dùng `id_token` thay vì access token cho resource server.

### 6.4. Quyền nghiệp vụ không dừng ở vai trò

Giả sử token app có scope `orders.read`. Điều đó có thể cho phép gọi API đọc đơn, nhưng không nhất thiết được đọc **mọi đơn hàng của mọi khách**:

~~~text
User: customer-42
Scope: orders.read
Request: GET /api/orders/123

AuthN: token hợp lệ?             → có
Coarse AuthZ: orders.read?       → có
Resource-level AuthZ:
  order 123.owner == customer-42? → phải kiểm tra
~~~

Thiếu bước cuối dễ dẫn tới **Broken Object Level Authorization (BOLA/IDOR)**. Kubernetes RBAC không làm thay việc kiểm tra `order.owner` hoặc tenant boundary trong database.

## 7. Token audience: cùng chuỗi JWT không có nghĩa cùng mục đích

Một trong những nhầm lẫn nguy hiểm nhất là **token audience confusion**: hệ thống A chấp nhận token vốn được cấp cho hệ thống B. Khi nhiều dịch vụ sử dụng cùng IdP, điều này có thể xảy ra nếu API chỉ kiểm tra chữ ký/issuer mà **bỏ qua audience**.

### 7.1. Hai JWT do cùng IdP phát hành

Ví dụ claims **đã lược bỏ và hoàn toàn giả định**:

~~~json
{
  "iss": "https://login.example.invalid/tenant-one",
  "sub": "employee-42",
  "aud": "kubernetes-api-client",
  "exp": 1999999999
}
~~~

Một token ứng dụng khác:

~~~json
{
  "iss": "https://login.example.invalid/tenant-one",
  "sub": "employee-42",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
~~~

Hai payload trông khá giống nhau, thậm chí có cùng `iss` và `sub`, nhưng **mỗi verifier phải kiểm tra token có được cấp cho chính nó không**. Kube-apiserver không tự nhận token `aud=orders-api`; Orders API không nên nhận token `aud=kubernetes-api-client` chỉ vì signature được cùng issuer ký.

**Chú ý:** tên client, audience và format claims thay đổi theo IdP/API server configuration. Các giá trị trong hai ví dụ là **dữ liệu minh họa**, không đại diện cho một cấu hình Kubernetes OIDC có thật; audience không phải lúc nào cũng là một chuỗi đơn.

### 7.2. Không dùng “IdP chung” để bỏ kiểm tra audience

Anti-pattern:

~~~text
if jwt.signature_valid and jwt.issuer_is_trusted:
    allow_request()
~~~

Chưa đủ, vì còn:

~~~text
jwt.audience_contains_this_api?
jwt.not_expired_and_time_valid?
jwt.token_type_and_scope_appropriate?
request.principal_can_access_this_resource?
~~~

Nếu một API chấp nhận mọi token do IdP công ty ký, token được cấp cho ứng dụng ít quan trọng có thể bị đem tới API nhạy cảm hơn. Đây là rủi ro **cross-service token replay/confused deputy**.

### 7.3. “Identity” và “permission” không tương đương

Một token OIDC có thể chứng minh người dùng đã đăng nhập, nhưng để thực hiện giao dịch, ứng dụng còn phải hỏi:

- User có scope/role hợp lệ cho action?
- User có thuộc tenant đúng không?
- Tài nguyên có thuộc sở hữu hoặc được share với user?
- Tài khoản có bị khóa, bị yêu cầu MFA nâng cao hoặc nằm ngoài điều kiện policy?
- Đối với máy, client có quyền service-to-service cụ thể không?

**`sub` chỉ là một danh tính**, không mặc định có `orders.approve`. Tương tự, ServiceAccount `system:serviceaccount:orders:api` không mặc định có `get secrets`.

## 8. Service, Ingress và Gateway định tuyến, không tự đăng nhập thay ứng dụng

Kubernetes có các đối tượng:

- **Service** tạo địa chỉ logic và ánh xạ tới backend Pod.
- **Ingress/Gateway** dùng controller/implementation để công bố traffic HTTP/TCP/TLS, route theo hostname/path và các tính năng liên quan.
- **NetworkPolicy** mô tả các kết nối L3/L4 giữa Pod/namespace/IP trong phạm vi CNI thực thi.

**Không có cơ chế nào trong các đối tượng này mặc nhiên cấp quyền xem dữ liệu nghiệp vụ.**

~~~mermaid
flowchart LR
    B["Browser / API client"] -->|"HTTPS + app credential"| GW["Ingress/Gateway"]
    GW -->|"Route tới Service"| S["ClusterIP Service"]
    S --> POD["App Pod"]
    POD --> AUTH["Validate token/session"]
    AUTH --> AZ["Business authorization"]
    AZ --> DATA["Data store"]
    SA["ServiceAccount"] -.->|"Chỉ nếu Pod gọi K8s API"| K8S["kube-apiserver"]
    RBAC["K8s RBAC"] --> K8S
~~~

### 8.1. TLS termination khác authentication

Ingress có TLS certificate hợp lệ cho `orders.example.invalid` chỉ chứng minh kết nối HTTPS tới endpoint được cấu hình, giúp mã hóa traffic ở đoạn tương ứng. Nó **không tự chứng minh người dùng đã đăng nhập** hay có quyền đọc đơn hàng.

Trong mô hình TLS termination tại gateway, đoạn gateway → backend có thể dùng HTTP hoặc HTTPS/mTLS tùy kiến trúc. Đội platform phải đánh giá mức tin cậy mạng, TLS end-to-end, certificate rotation và hạn chế truy cập Service.

### 8.2. Gateway có thể thực hiện external authorization, nhưng phải cấu hình

Một số Ingress controller/Gateway implementation hỗ trợ:

- OAuth/OIDC login proxy.
- External authorization filter/service.
- JWT signature/issuer/audience validation.
- mTLS client identities.
- WAF/rate limiting/request policies.

Các chức năng này **phụ thuộc controller, Gateway API extension và cấu hình thực tế**; chỉ khai báo một `kind: HTTPRoute` không tự khiến app nhận danh tính người dùng đã xác thực.

### 8.3. Header `X-User-Id` không phải chứng cứ xác thực

Sai lầm:

~~~text
Client gửi:
  X-User-Id: admin

App:
  đọc X-User-Id → coi là user admin
~~~

Một client có thể tự gửi header giả. Nếu dùng authentication proxy truyền user identity qua headers, cần:

1. Proxy có nguồn danh tính đáng tin và thực hiện AuthN thật.
2. Proxy **xóa/ghi đè** headers danh tính do client tự gửi.
3. App backend **chỉ nhận requests từ proxy đáng tin**, có NetworkPolicy/mTLS hoặc cơ chế xác thực proxy.
4. Đường truy cập trực tiếp Pod/Service bị hạn chế hoặc app tự validate credential.
5. Có quy tắc xử lý multi-proxy, forwarded headers và audit.

Ngay cả khi nhận user identity đã xác thực từ gateway, **app vẫn phải kiểm tra quyền nghiệp vụ theo resource/tenant** nếu gateway không có đủ dữ liệu đưa ra quyết định đó.

### 8.4. Kubernetes NetworkPolicy và app authorization bổ sung nhau

~~~text
NetworkPolicy:
  "Chỉ Pod gateway ở namespace ingress-system
   được kết nối tới app Pod qua TCP 8080."

Application AuthN/AuthZ:
  "Chỉ user có session/token hợp lệ, scope orders.read
   và đúng tenant/owner mới đọc được đơn hàng."
~~~

NetworkPolicy không xem JWT claims hay cookie; application auth không tự ngăn mọi Pod khác trong cluster thử kết nối nếu không có mạng policy phù hợp. Cần cả hai lớp ở những hệ thống có dữ liệu nhạy cảm.

## 9. Một request business có thể dùng hai danh tính khác nhau

Giả sử `orders-api` có endpoint `POST /orders/{id}/dispatch`. Khi user gọi endpoint, backend cần cập nhật trạng thái đơn hàng và điều khiển một Kubernetes Job để xử lý tác vụ.

~~~mermaid
sequenceDiagram
    actor User as User customer-42
    participant Edge as Gateway
    participant App as Orders API Pod
    participant Auth as App authorization
    participant K as kube-apiserver
    participant R as K8s RBAC
    User->>Edge: POST /orders/123/dispatch + app access token
    Edge->>App: HTTPS request theo trust boundary
    App->>Auth: AuthN user + check order ownership/policy
    Auth-->>App: Allow orders.dispatch for order 123
    App->>K: Create Job bằng ServiceAccount của Pod
    K->>R: Can this ServiceAccount create jobs?
    R-->>K: Allow / Deny
    K-->>App: Created / Forbidden
    App-->>User: Kết quả nghiệp vụ phù hợp
~~~

**Hai authorization decisions độc lập:**

1. **App layer:** `customer-42` có quyền dispatch order 123 hay không?
2. **Kubernetes layer:** `system:serviceaccount:orders:orders-dispatcher` có quyền `create jobs.batch` trong namespace liên quan hay không?

Nếu chỉ có bước 2, bất kỳ người gọi được app endpoint cũng có thể lợi dụng ServiceAccount có quyền tạo Job. Đó là dạng **confused deputy**: ứng dụng thực hiện thao tác quyền cao thay mặt caller chưa được kiểm tra đúng.

### 9.1. Không chuyển nguyên access token user sang kube-apiserver như mặc định

Một app access token thường dành cho chính API ứng dụng. Gửi nó tới kube-apiserver:

- Có thể bị từ chối do issuer/audience không phù hợp.
- Nếu API server chấp nhận trong cấu hình federation đặc biệt, phải có thiết kế AuthN/AuthZ tường minh.
- Có nguy cơ token lộ qua logs/proxy hoặc được dùng sai mục đích.

Với backend automation bình thường, **dùng ServiceAccount có quyền tối thiểu** để gọi Kubernetes API, và **kiểm tra quyền nghiệp vụ của end user trước khi gọi**.

### 9.2. Tách ServiceAccount theo chức năng

Ví dụ:

| Workload | Cần gọi Kubernetes API? | Thiết kế ServiceAccount |
| --- | --- | --- |
| Web frontend chỉ trả HTML/JS | Không | `automountServiceAccountToken: false` |
| Orders API chỉ truy vấn database | Không | Không mount API token nếu không cần |
| Controller cập nhật ConfigMap cụ thể | Có | SA riêng, Role cho `get/patch configmaps` hẹp |
| Operator quản lý Jobs trong namespace | Có | SA riêng, Role cho `create/get/watch jobs` phù hợp |
| Backup agent đọc Secrets | Chỉ nếu bài toán thực sự cần | SA/quyền đặc biệt theo audit và threat model |

Không cấp `cluster-admin` để “đỡ phải cấu hình RBAC” và không tái dùng một SA quá rộng cho mọi ứng dụng cùng namespace.

### 9.3. Service-to-service identity cũng không tự là end-user identity

Một service A gọi service B qua mTLS hoặc OAuth client credentials, B có thể biết **service A** đang gọi. Nhưng nếu request thực chất được user U khởi tạo, B có thể cần biết **user context được ủy quyền** để kiểm tra nghiệp vụ.

Không tự suy rằng “service A trusted” nghĩa mọi user phía sau service A đều được quyền làm mọi việc. Đánh giá token exchange/on-behalf-of, delegation, audience và scope theo IdP/architecture. Tránh forward raw user token qua nhiều service không kiểm soát.

## 10. Kubernetes TokenReview và SubjectAccessReview có tác dụng gì?

Kubernetes cung cấp các API để **xem xét danh tính token Kubernetes** và **kiểm tra quyền Kubernetes API**. Chúng thường gây hiểu nhầm là có thể thay toàn bộ authentication/authorization cho ứng dụng web.

### 10.1. TokenReview xác minh credential mà Kubernetes nhận biết

TokenReview API có thể giúp một thành phần đáng tin **ủy quyền cho kube-apiserver xác thực token** mà API server hỗ trợ, ví dụ ServiceAccount token có audience được khai báo phù hợp.

Manifest cấu trúc **minh họa, không apply với token thật**:

~~~yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: REPLACE_WITH_PLACEHOLDER_ONLY
  audiences:
    - example-audience
~~~

Đầu ra TokenReview có thể chứa `status.authenticated`, `status.user.username/groups/uid/extra` và `status.audiences` nếu phù hợp. **TokenReview không tự trả lời người dùng có được đọc order 123 không**, và không đảm bảo mọi app JWT từ mọi issuer có thể được Kubernetes xác minh.

Để gọi TokenReview, client cần quyền Kubernetes API tương ứng; đây là quyền nhạy cảm, thường cluster-scoped, không cấp đại trà. Không nhúng bearer tokens thật trong YAML commit Git hoặc dùng lệnh shell in token ra terminal/lịch sử chat.

### 10.2. SubjectAccessReview kiểm tra quyền Kubernetes

Một SubjectAccessReview có thể hỏi:

~~~text
Principal: system:serviceaccount:orders:orders-controller
Verb: get
Resource: configmaps
Namespace: orders

→ Kubernetes authorizer cho phép hay không?
~~~

Nhưng nó **không biết** business order ownership, API role `orders.approve` hoặc tenant policy. Một ứng dụng chuyên quản lý tài nguyên Kubernetes có thể dùng delegated authn/authz với TokenReview và SubjectAccessReview theo kiến trúc, nhưng điều đó không biến Kubernetes RBAC thành bảng phân quyền nghiệp vụ của mọi ứng dụng.

### 10.3. SelfSubjectAccessReview và kubectl auth can-i

`kubectl auth can-i` thường dùng SelfSubjectAccessReview để hỏi **chính credential hiện tại** có quyền gì trên Kubernetes API:

~~~bash
kubectl auth can-i get pods -n auth-lab
kubectl auth can-i create deployments.apps -n auth-lab
kubectl auth can-i get secrets -n auth-lab
kubectl auth can-i create pods/portforward -n auth-lab
~~~

Các lệnh kiểm tra này **không yêu cầu xóa/sửa tài nguyên** và không có nghĩa người dùng ứng dụng có quyền tương ứng. Kết quả còn phụ thuộc context/current-user/namespace và authorizer đang hoạt động.

Một số `kubectl` phiên bản hỗ trợ `kubectl auth whoami` để xem current authenticated principal; nếu command không có trên phiên bản cũ, dùng metadata/token inspection an toàn qua đội platform thay vì in credentials.

### 10.4. Không tùy tiện dùng impersonation

`kubectl auth can-i --as=<user> ...` hoặc API impersonation có thể dùng để đánh giá quyền của một danh tính khác, nhưng **cần quyền impersonate** tương ứng. Không xem impersonation là cơ chế kiểm thử ai cũng có thể dùng, và không cấp quyền `impersonate users/groups/serviceaccounts` rộng chỉ để làm lab.

Nếu cluster admin có quyền impersonate, phải ghi rõ danh tính, namespace và mục đích thử nghiệm; kết quả chỉ là quyền Kubernetes tại thời điểm kiểm tra, không chứng minh quyền business API.

## 11. Thiết kế Spring Boot API: authentication và authorization đúng lớp

Với một ứng dụng Java Spring Boot triển khai trong Deployment, bảo vệ HTTP API **ở lớp Spring Security/resource server**, không trông chờ Kubernetes RBAC chặn business routes.

### 11.1. Mẫu kiến trúc dùng OAuth 2.0 Resource Server

~~~mermaid
flowchart TD
    USER["Browser / mobile client"] --> IDP["OIDC/OAuth2 IdP<br/>Authorize + PKCE"]
    IDP --> TKN["App access token<br/>issuer + audience + scopes"]
    TKN --> ROUTE["Ingress/Gateway → Service"]
    ROUTE --> SEC["Spring Security Resource Server<br/>JWT verification/introspection"]
    SEC --> PERM["Business policy:<br/>role/scope + tenant/owner"]
    PERM --> HANDLER["OrdersController"]
    HANDLER --> DB["Orders database"]
    SA["ServiceAccount của Pod"] -.->|"Chỉ nếu app phải gọi kube-apiserver"| K["Kubernetes API"]
~~~

Ví dụ **mã Java theo Spring Security 6.x** minh họa một phần cấu hình (không phải project đầy đủ):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}));
        return http.build();
    }
}
~~~

Lưu ý:

- Cần dependency **Spring Security OAuth2 Resource Server/Jose** và cấu hình issuer/JWKs/introspection phù hợp.
- Cấu hình JWT verifier phải kiểm tra **issuer, signature, expiration, audience đúng API**; **không mặc định giả định mọi cấu hình/framework version tự validate audience mong muốn**. Tùy phiên bản, cần JWT validator/audience setting riêng.
- Mapping `scope` → `SCOPE_orders.read` phụ thuộc conventions và claim format của IdP.
- `/health` công khai là lựa chọn minh họa cho health check; endpoint health production không nên tiết lộ chi tiết nhạy cảm.
- Route `/api/orders/**` có scope thôi **chưa đủ** để kiểm tra order owner/tenant; business service phải enforce ownership.
- Mã trên không định nghĩa toàn bộ CSRF/CORS/session/security headers; cần thiết kế theo loại client và threat model thực.

Một request từ user không có `orders.read` nhận 401/403 ở **lớp ứng dụng**, dù ServiceAccount của Pod có quyền Kubernetes API rộng hay hẹp.

### 11.2. Cấu hình issuer và audience là hai việc

Ví dụ **configuration placeholder**, không phải IdP có thật:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.invalid/tenant-one
~~~

Issuer URI giúp resource server xác minh issuer và khám phá JWKs ở nhiều setup, nhưng **phải bổ sung audience validation cho `orders-api` theo framework version**. Đừng kiểm tra chỉ `iss` rồi nhận mọi token cùng issuer.

Đối với backend sử dụng opaque token, cấu hình introspection với quyền IdP phù hợp thay vì coi token nào cũng JWT. Không commit client secret hoặc private key trong source code/ConfigMap không bảo vệ.

### 11.3. Business authorization gắn với owner và tenant

Pseudocode Java minh họa:

~~~java
public Order readOrder(String orderId, AuthenticatedUser user) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    if (!user.hasScope("orders.read")) {
        throw new ForbiddenException();
    }
    if (!order.tenantId().equals(user.tenantId())) {
        throw new ForbiddenException();
    }
    if (!order.ownerId().equals(user.subject())
            && !user.hasBusinessRole("orders.support")) {
        throw new ForbiddenException();
    }
    return order;
}
~~~

Đây là **pseudocode mô tả ý định**, không phải Java program compile độc lập. Nếu use case khác cần policies phức tạp hơn, dùng policy engine/authorization service và versioned decisions. Điều cốt lõi là **không chuyển quyền Kubernetes `get pods` thành quyền đọc bất kỳ order nào**.

## 12. Vấn đề đặc biệt: quyền Kubernetes rất rộng trong Pod bị xâm nhập

Nếu app có lỗ hổng RCE/SSRF/arbitrary file read và container có ServiceAccount token, kẻ tấn công có thể cố lấy token đó và gọi kube-apiserver với **quyền của workload**.

### 12.1. Hai lớp phòng vệ khác nhau

~~~text
App user token bị lấy cắp:
  → ảnh hưởng business API theo token scopes, audience, TTL,
    session revocation và app authorization.

ServiceAccount token bị lấy cắp:
  → ảnh hưởng Kubernetes API theo RBAC, audience, TTL,
    token bound claims và network/API access.
~~~

Cả hai đều nghiêm trọng nhưng **phạm vi ảnh hưởng khác nhau**. Một token API server có quyền `create pods` hoặc `read secrets` có thể mở đường lạm dụng cluster ngay cả khi business endpoints được auth đúng.

### 12.2. Hardening tối thiểu cho Pod không cần API token

~~~yaml
# Đoạn Pod template minh họa cho app chỉ phục vụ HTTP
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Đây chỉ là một phần Pod spec; phải xét ứng dụng cần writable volume, UID, network, probes và Pod Security policy. `automountServiceAccountToken: false` không tự ngăn app gọi API bằng credential khác, nhưng giảm khả năng lộ token mặc định.

### 12.3. Quyền Kubernetes API của ServiceAccount phải hẹp

Ví dụ một controller thực sự cần đọc ConfigMap riêng:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: single-config-reader
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime"]
    verbs: ["get"]
~~~

Nếu cần, gắn Role này tới **ServiceAccount đúng tên** qua RoleBinding với quyền thay đổi được phê duyệt. Một số verbs như `list/watch` với `resourceNames` có điều kiện field selector khi sử dụng; ví dụ chỉ dùng `get` để tránh nhầm.

Điều này không làm app auth nghiệp vụ “thêm một role”: Role chỉ kiểm soát **API call `get configmaps/orders-runtime`**.

### 12.4. Không đưa credential của con người vào image

Anti-pattern:

~~~text
Dockerfile:
  COPY ~/.kube/config /root/.kube/config

ENV KUBERNETES_TOKEN=<token của admin>
~~~

Không thực hiện. Kubeconfig admin, long-lived token, private keys và client secrets không được bake vào image, commit Git, in trong logs hoặc truyền qua URL/query string. Dùng ServiceAccount/workload identity/short-lived credentials và secret management được phê duyệt.

## 13. API server AuthenticationConfiguration và IdP: chỗ nào thực sự nối SSO?

Một cụm Kubernetes có thể cấu hình xác thực người dùng với một hoặc nhiều authentication mechanisms, ví dụ **X.509 client certificates**, **OIDC/JWT authenticators**, **webhook token authentication** hoặc managed identity provider integration. Đội platform là bên quản lý sự tin cậy giữa kube-apiserver và issuer/user directory.

### 13.1. Không thể tự thêm “OIDC” trong app YAML để login kubectl

Khi ứng dụng khai báo:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.invalid/tenant-one
~~~

điều này **chỉ ảnh hưởng ứng dụng Spring**, không tự cập nhật kube-apiserver authentication configuration. Muốn API server tin cùng issuer, đội platform phải cấu hình **API server authenticator**, token audience, claim mapping/group prefixes và các điều kiện liên quan theo phiên bản/distribution.

Không có quyền cấp namespace nào tự sửa được hệ thống AuthN cluster-wide.

### 13.2. Cùng IdP, hai app registrations/audiences

Một thiết kế thường gặp:

| Thuộc tính | kubectl / Kubernetes API | Orders app |
| --- | --- | --- |
| IdP | Corporate SSO | Corporate SSO |
| Client registration | Kubernetes CLI/cluster client | Orders web/API client |
| Audience | API server theo cấu hình | `orders-api` |
| User/group claims | Mapping thành Kubernetes username/groups | Mapping thành app user/roles/scopes |
| Authorization | RBAC/other authorizers | App permissions/tenant policy |
| Session/refresh | Plugin CLI và IdP token handling | Browser session/BFF/token flow |
| Audit | Kube API audit | IdP/app API audit |

**Một user được SSO công nhận không đồng nghĩa mọi app registration có cùng scopes/roles**, và tên nhóm IdP cũng không mặc nhiên trùng Kubernetes GroupBinding lẫn business roles.

### 13.3. Trust boundary của authentication webhook

Kube-apiserver có thể dùng webhook để xác thực bearer token. Authentication webhook ở đây là **thành phần được API server tin dùng để nhận diện Kubernetes principal**, không phải HTTP login middleware tự động trên mọi Service trong cluster.

Tương tự, một **mutating/validating admission webhook** để kiểm tra Pod YAML **không phải authentication webhook**. Các webhook có tên gần nhau nhưng nằm ở **những bước khác nhau** của API server request processing.

## 14. Thực hành A: kiểm tra Kubernetes API identity mà không đọc credential

Phần này **chỉ đọc API hoặc gửi SelfSubjectAccessReview**, không xóa/sửa Pod, Role, RoleBinding hay Secrets. Nó trả lời câu hỏi: **kube-apiserver biết principal nào và cho phép thao tác Kubernetes nào?**

### 14.1. Kiểm tra context an toàn

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
~~~

`kubectl config view --minify` thường che dữ liệu xác thực nhạy cảm mặc định, nhưng output vẫn có thể chứa endpoint/namespace/user-alias. **Không thêm `--raw` để in token/certificate private key ra báo cáo.**

Nếu cluster có `kubectl auth whoami` tương thích:

~~~bash
kubectl auth whoami
~~~

Lệnh này giúp thấy Kubernetes principal được API server xác thực, **không phải tên user web đang đăng nhập vào Orders API**. Nếu lệnh không được hỗ trợ, ghi rõ hạn chế của phiên bản `kubectl`, không tự suy principal từ kubeconfig users[].name.

### 14.2. Hỏi quyền RBAC hiện tại, không thử tạo tài nguyên production

~~~bash
kubectl auth can-i get pods -n default
kubectl auth can-i list deployments.apps -n default
kubectl auth can-i get secrets -n default
kubectl auth can-i delete pods -n default
kubectl auth can-i create pods/portforward -n default
~~~

Kết quả thường là `yes` hoặc `no` theo authorizer. **Không có đáp án đúng sẵn** vì mỗi kubeconfig/principal có quyền khác nhau. Với operator admin, cả `get secrets` có thể là yes; với viewer, có thể là no. Mục tiêu là **quan sát và giải thích**, không phải cố sửa cho tất cả yes.

Nếu môi trường có namespace thử nghiệm riêng, đổi `-n default` thành namespace được phép. Không chạy lệnh `delete pods` thật trong production để “chứng minh can-i”; câu hỏi SelfSubjectAccessReview đã đủ cho bài.

### 14.3. Phân biệt “được phép Kubernetes” với “đăng nhập ứng dụng”

Ghi bảng kết quả thật:

| Kiểm tra | Dữ liệu/Kết quả | Thuộc lớp |
| --- | --- | --- |
| `kubectl auth whoami` | User/groups Kubernetes nếu được hỗ trợ | Kubernetes AuthN |
| `can-i get pods` | yes/no | Kubernetes AuthZ |
| `can-i get secrets` | yes/no | Kubernetes AuthZ |
| `can-i create pods/portforward` | yes/no | Kubernetes AuthZ |
| `GET /api/orders` khi chưa có app token | Cần test riêng, không suy từ can-i | Application AuthN/AuthZ |

**PASS phần A:** người học giải thích được principal, Kubernetes resource verbs và namespace mà **không nhầm chúng với quyền người dùng của ứng dụng**. Nếu bị `Forbidden` ngay khi thực hiện SelfSubjectAccessReview do chính sách cluster, ghi `BLOCKED: cannot query authorization review` và hỏi đội platform, không tự cấp RBAC.

## 15. Thực hành B: ứng dụng HTTP giả lập xác thực riêng trong namespace lab

Lab minh họa:

1. Tạo ServiceAccount cho Pod **nhưng không tự mount Kubernetes API token**.
2. Chạy một HTTP API giả lập với hai endpoints:
   - `GET /health` trả HTTP 200 cho mọi HTTP client tới được service.
   - `GET /private` trả **401** nếu thiếu/sai một **chuỗi demo công khai** trong Authorization header; trả **200** khi có chuỗi demo đúng.
3. Dùng `kubectl port-forward` để kết nối tới Service; riêng lệnh port-forward yêu cầu **Kubernetes API auth/RBAC**, nhưng HTTP API vẫn có **quy tắc riêng**.
4. Kiểm tra rằng **Role/RoleBinding/Kubernetes token không cần thiết cho việc app trả 200/401 theo header demo**.

**Cảnh báo:** Chuỗi `demo-public-only-not-a-credential` trong lab **được công khai và cố ý không phải credential bảo mật**. Phép so sánh header chỉ **mô phỏng** bước kiểm tra authentication nhằm minh họa ranh giới, **không phải triển khai OIDC/JWT/session thật**, không có chống replay, khóa bí mật hay authorization theo user. **Không triển khai server mẫu này lên production/Internet hoặc dùng nó để bảo vệ dữ liệu thật.**

### 15.1. Điều kiện và nguyên tắc an toàn

- Chỉ dùng **cluster thử nghiệm** hoặc namespace được cấp riêng; không sửa Ingress/Gateway/NetworkPolicy production.
- Có quyền tạo namespace hoặc namespace lab riêng, tạo ConfigMap, ServiceAccount, Deployment, Service và thực hiện port-forward.
- Image `python:3.12-alpine` được cho phép qua image policy/registry, hoặc có mirror nội bộ tương đương.
- Tài nguyên test nhỏ, hai GET endpoints, không cần database/Secret/PVC.
- Không dùng token thật, client certificates, tài khoản đăng nhập thật hay password của công ty.
- Chỉ `ClusterIP`, **không tạo LoadBalancer/NodePort/Ingress** để công bố lab.
- Nếu namespace `auth-lab` đã tồn tại và không thuộc quyền sở hữu của bạn, **không dùng lại hoặc xóa nó**; chọn tên khác và sửa nhất quán manifest/lệnh.

Kiểm tra:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace auth-lab
kubectl auth can-i create namespaces
~~~

Nếu được phê duyệt và namespace chưa tồn tại:

~~~bash
kubectl create namespace auth-lab
kubectl auth can-i create serviceaccounts -n auth-lab
kubectl auth can-i create configmaps -n auth-lab
kubectl auth can-i create deployments.apps -n auth-lab
kubectl auth can-i create services -n auth-lab
kubectl auth can-i create pods/portforward -n auth-lab
~~~

Nếu thiếu quyền, ghi `BLOCKED: insufficient lab RBAC`. Không tạo ClusterRoleBinding cho chính mình, không copy kubeconfig admin và không dùng `--as` để cố bypass policy.

### 15.2. Script Python giả lập HTTP authentication

Lưu file `auth-demo.yaml` gồm bốn đối tượng: ConfigMap chứa script, ServiceAccount, Deployment và Service.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: auth-demo-code
  namespace: auth-lab
data:
  server.py: |
    import hmac
    import json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    # PUBLIC TOY VALUE: không phải password/token bảo mật thật.
    DEMO_HEADER = "Bearer demo-public-only-not-a-credential"

    class DemoHandler(BaseHTTPRequestHandler):
        def respond(self, code, message, need_auth=False):
            payload = json.dumps({"message": message}).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            if need_auth:
                self.send_header("WWW-Authenticate", 'Bearer realm="demo-app"')
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/health":
                return self.respond(200, "healthy")
            if self.path == "/private":
                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied, DEMO_HEADER):
                    return self.respond(401, "demo app authentication required", True)
                return self.respond(200, "demo private content: no real data")
            return self.respond(404, "not found")

        def log_message(self, format, *args):
            # Không log Authorization header hoặc cookies.
            return

    ThreadingHTTPServer(("0.0.0.0", 8080), DemoHandler).serve_forever()
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: auth-demo-no-api-token
  namespace: auth-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: auth-demo-api
  namespace: auth-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: auth-demo-api
  template:
    metadata:
      labels:
        app: auth-demo-api
    spec:
      serviceAccountName: auth-demo-no-api-token
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-B", "/app/server.py"]
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: app-code
              mountPath: /app
              readOnly: true
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 32Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-code
          configMap:
            name: auth-demo-code
            defaultMode: 0444
---
apiVersion: v1
kind: Service
metadata:
  name: auth-demo-api
  namespace: auth-lab
spec:
  type: ClusterIP
  selector:
    app: auth-demo-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Giải thích từng ranh giới:**

- ConfigMap chứa mã HTTP **và chuỗi demo công khai**, không chứa Secret hay token thật.
- `automountServiceAccountToken: false` được khai ở ServiceAccount và Pod; Pod không tự có projected Kubernetes API token.
- `ServiceAccount` vẫn là object danh tính workload, nhưng HTTP handler **không tra Kubernetes RBAC** để xác thực người dùng ứng dụng.
- `readOnlyRootFilesystem: true` và `python -B` tránh ghi root filesystem/pycache; script được mount **read-only** từ ConfigMap.
- App chạy UID non-root trên port 8080, không cần privileged, hostPath hoặc cấp API privileges.
- `Service.type: ClusterIP` giữ endpoint ở mạng cluster; người học chỉ dùng port-forward khi được cấp phép.
- `/health` công khai chỉ trả trạng thái giả, không chứa credentials hoặc thông tin hệ thống.
- `/private` chỉ để phân biệt phản hồi 401/200. So sánh với một chuỗi **cố ý public** không phải authentication dùng được ngoài lab.

### 15.3. Triển khai và chờ app Ready

~~~bash
kubectl apply -f auth-demo.yaml
kubectl -n auth-lab rollout status deployment/auth-demo-api --timeout=180s
kubectl -n auth-lab get serviceaccount auth-demo-no-api-token
kubectl -n auth-lab get deployment,pods,services -o wide
kubectl -n auth-lab describe service auth-demo-api
~~~

Nếu Pod không Ready, kiểm tra:

~~~bash
kubectl -n auth-lab describe deployment auth-demo-api
kubectl -n auth-lab get pods -l app=auth-demo-api -o wide
kubectl -n auth-lab get events --sort-by=.lastTimestamp
kubectl -n auth-lab logs deployment/auth-demo-api -c api
~~~

Các lỗi có thể là registry không cho pull image, Pod Security Admission từ chối, Python image khác phiên bản, ConfigMap script mount thất bại hoặc Pod không thể schedule. **Không tắt bảo mật cluster hay sửa image production chỉ để lab xanh.**

### 15.4. Xác nhận Pod không tự mount token Kubernetes

Đọc Pod spec và ServiceAccount:

~~~bash
kubectl -n auth-lab get serviceaccount auth-demo-no-api-token -o yaml
kubectl -n auth-lab get deployment auth-demo-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'
kubectl -n auth-lab get deployment auth-demo-api \
  -o jsonpath='{.spec.template.spec.automountServiceAccountToken}{"\n"}'
~~~

Kỳ vọng ServiceAccount tên `auth-demo-no-api-token`, Deployment khai `automountServiceAccountToken: false`. **Không dùng `kubectl exec ... cat /var/run/secrets/.../token` trong lab**, vì nguyên tắc là không đọc/in bất kỳ bearer token nào.

### 15.5. Kiểm tra quyền port-forward trước khi thử HTTP

~~~bash
kubectl auth can-i create pods/portforward -n auth-lab
kubectl auth can-i get services -n auth-lab
kubectl auth can-i list pods -n auth-lab
~~~

Nếu không có quyền `pods/portforward`, dừng phần truy cập từ máy local hoặc dùng cách truy cập thử nghiệm được đội platform cho phép. **Đừng cấp quyền port-forward toàn cluster** hoặc tạo LoadBalancer công khai để tránh RBAC.

Mở **terminal thứ nhất**, giữ lệnh chạy trong suốt phép thử:

~~~bash
kubectl -n auth-lab port-forward service/auth-demo-api 18080:80
~~~

Port-forward dùng Kubernetes API stream để nối tới backend Pod được Service chọn. Đây là một **quyền Kubernetes API** và có thể cung cấp đường đi trực tiếp khác với một Internet client qua Ingress; vì vậy quyền port-forward/exec cần quản trị kỹ. **Nó không tự tạo app session hay user privileges.**

### 15.6. Gọi ứng dụng bằng HTTP client ở terminal thứ hai

Trên Linux/macOS hoặc môi trường có binary `curl`:

~~~bash
# 1. Endpoint health của app, không cần app credential
curl -i http://127.0.0.1:18080/health

# 2. Endpoint private, không gửi app credential → HTTP 401
curl -i http://127.0.0.1:18080/private

# 3. Chuỗi public sai → HTTP 401
curl -i -H "Authorization: Bearer wrong-public-demo-value" \
  http://127.0.0.1:18080/private

# 4. Chuỗi public đúng của bài lab → HTTP 200
curl -i -H "Authorization: Bearer demo-public-only-not-a-credential" \
  http://127.0.0.1:18080/private
~~~

Trên Windows PowerShell có thể dùng `curl.exe` nếu `curl` là alias của `Invoke-WebRequest`; cách gọi và escaping dấu quote khác nhau theo shell. **Chỉ dùng giá trị demo công khai trong terminal**. Với token thật, không đặt credential trong lệnh command-line dễ ghi vào shell history/process list hoặc terminal logs; dùng cơ chế bảo mật mà tổ chức hỗ trợ.

Kết quả dự kiến:

| Request | App-level credential | HTTP response |
| --- | --- | --- |
| `GET /health` | Không có | **200** với thông điệp `healthy` |
| `GET /private` | Không có | **401**, có `WWW-Authenticate: Bearer` |
| `GET /private` | Chuỗi demo sai | **401** |
| `GET /private` | Chuỗi demo đúng | **200** với dữ liệu giả |

**Điểm chứng minh:** bạn đã được **Kubernetes API** cho phép tạo tunnel port-forward, nhưng app vẫn trả 401 khi không có **credential ở lớp app**. Khi dùng chuỗi demo, app trả 200 **mà không hề tạo RoleBinding hoặc lấy ServiceAccount token**. Hai kiểm tra độc lập.

### 15.7. Diễn giải chính xác hai kiểu thất bại

**Tình huống A:**

~~~text
kubectl port-forward:
  Error from server (Forbidden): pods/portforward ...
~~~

Đây là vấn đề Kubernetes API authorization cho principal hiện tại. Bạn **chưa có tunnel** để kiểm tra HTTP app qua cách này. Không kết luận app `/private` đúng hay sai từ lỗi port-forward.

**Tình huống B:**

~~~text
kubectl port-forward: forwarding established
curl GET /private: HTTP 401
~~~

Kubernetes đã cho phép tunnel; **app** từ chối request do không có giá trị demo trên Authorization header. Tăng RoleBinding Kubernetes không phải giải pháp cho 401 của app.

**Tình huống C:**

~~~text
kubectl port-forward: forwarding established
curl GET /health: HTTP 200
curl GET /private + demo header: HTTP 200
~~~

Đây là **PASS của phép mô phỏng**, không chứng minh app đã triển khai OAuth2/OIDC thật. Lab cố ý dùng một chuỗi đã công khai và không có quyền dữ liệu nhạy cảm.

### 15.8. Không nhầm với xác thực của kube-proxy hay kubelet

Service routing qua ClusterIP và hoạt động port-forward có liên quan networking/kubelet/API stream, nhưng **không biến kubelet hoặc kube-proxy thành hệ thống đăng nhập người dùng ứng dụng**. Chúng là thành phần điều phối/transport ở hạ tầng, không thay AuthN/AuthZ nghiệp vụ.

### 15.9. Bảng bằng chứng cần ghi

| Phép thử | Dấu hiệu PASS | Lớp |
| --- | --- | --- |
| `kubectl auth can-i create pods/portforward` | Kết quả được ghi đúng, yes nếu được cấp quyền | Kubernetes RBAC/AuthZ |
| ServiceAccount tồn tại | `auth-demo-no-api-token` | Workload identity object |
| Deployment không auto-mount token | `automountServiceAccountToken: false` | Credential exposure control |
| Deployment và Pod Ready | Web app chạy, không có crash | Kubernetes workload |
| GET `/health` | HTTP 200 | App route public |
| GET `/private` không token | HTTP 401 | App auth simulation |
| GET `/private` token demo sai | HTTP 401 | App auth simulation |
| GET `/private` token demo công khai đúng | HTTP 200 | App auth simulation |
| Không tạo RBAC binding cho app user | Vẫn có HTTP response theo script | Chứng minh RBAC K8s độc lập |

**Không báo PASS nếu chỉ tạo Pod/Service thành công mà chưa kiểm chứng được các HTTP response.** Nếu thiếu quyền port-forward, báo `BLOCKED: no pods/portforward` thay vì tự tạo đường truy cập khác trái policy.

## 16. Thực hành C — Trả lời các câu hỏi phân quyền mà không tạo token mới

Phần này là **diễn tập trên giấy và quan sát read-only**, không gọi TokenRequest, không trích xuất ServiceAccount bearer token và không cấp thêm RBAC để thí nghiệm.

### 16.1. Phân tích bốn request độc lập

| Request | Principal cần xác thực | Hệ thống nhận credential | Chính sách quyết định |
| --- | --- | --- | --- |
| `kubectl get pods -n auth-lab` | Người dùng trong kubeconfig hiện tại | Kube-apiserver | Kubernetes AuthN + RBAC/authorizer |
| `GET http://127.0.0.1:18080/private` sau khi port-forward | HTTP client của lab | Python demo app | HTTP demo Authorization header |
| `orders-api` Pod gọi `GET /api/v1/namespaces/orders/configmaps` | ServiceAccount (nếu có token được cấp) | Kube-apiserver | Kubernetes AuthN + RBAC |
| Browser gọi `GET /api/orders/123` | End user ứng dụng | App/Gateway + IdP | App AuthN + scope/tenant/owner |

Một user có quyền cluster-admin **không tự được bypass `/private` của lab** khi chỉ gửi HTTP, vì lab không tích hợp Kubernetes identity vào HTTP handler. Một browser có token app hợp lệ **không tự có kubeconfig** hay quyền Kubernetes API.

### 16.2. Hai trường hợp giả định để tránh nhầm “người dùng của Pod”

**Trường hợp 1:** Pod dùng ServiceAccount `orders-reader` có quyền `get pods` trong namespace `orders`; client gửi token app có scope `orders.read`.

~~~text
User app token:
  Có thể xem đơn hàng theo app authz?  → phải kiểm tra.

Pod ServiceAccount:
  Có thể get Pods qua K8s API?         → có nếu RoleBinding cho phép.

Hai câu trả lời không suy ra nhau.
~~~

**Trường hợp 2:** Pod app không mount ServiceAccount token, nhưng user đã đăng nhập qua OIDC hợp lệ.

~~~text
User → Orders API:
  App có thể xác thực token → vẫn phục vụ nghiệp vụ.

Orders API → Kubernetes API:
  Không có credential tự động từ Pod → không thể mặc định gọi K8s API
  bằng ServiceAccount chỉ vì ServiceAccount object tồn tại.
~~~

### 16.3. Nếu có backend Kubernetes controller thật

Đội platform nên thiết kế:

1. Dedicated ServiceAccount cho controller.
2. Projected token hoặc workload federation phù hợp với **audience và expiry**.
3. Chỉ các RBAC verbs/resources/namespaces cần dùng; dùng `resourceNames` khi phù hợp.
4. Phân quyền riêng business caller trước khi controller thực thi tác vụ.
5. Audit Kubernetes API principal; audit app user và correlation ID **không lộ token**.
6. Monitoring cho 401/403, expired tokens, RBAC denied và retry behavior.
7. Phương án thu hồi quyền/rotate token, xử lý long-running clients và error budgets.

Không copy token từ một Pod sang Pod khác để “dùng chung quyền”, không tạo Secret ServiceAccount token legacy dài hạn nếu không có lý do đặc biệt và quy trình bảo mật được chấp thuận.

## 17. Phân biệt lỗi: 401/403 đến từ lớp nào?

Một request end-to-end có thể đi qua nhiều hệ thống:

~~~mermaid
flowchart TD
    Q["Một request thất bại"] --> A{"Lệnh kubectl hay HTTP app?"}
    A -->|kubectl| B{"401/Unauthorized?"}
    B -->|Có| C["Kube API AuthN: token/cert/issuer/audience<br/>expiry, exec plugin, API endpoint"]
    B -->|Không, 403| D["K8s RBAC/authorizer:<br/>principal, verb, resource, namespace"]
    A -->|HTTP app| E{"Response đến từ LB/Gateway hay app?"}
    E -->|Gateway| F["Gateway auth filters, TLS, routing,<br/>external auth service và logs"]
    E -->|App| G{"401 hay 403?"}
    G -->|401| H["App authentication:<br/>cookie/token/issuer/audience/expiry"]
    G -->|403| I["App authorization:<br/>scope, role, tenant, ownership"]
~~~

Sơ đồ tập trung vào các tình huống phổ biến; trong thực tế:

- Admission cũng có thể reject Kubernetes operations sau khi AuthZ cho phép.
- Gateway/Proxy có thể trả 401/403 thay app nếu đã cấu hình auth.
- Một app có thể cố tình trả 404 thay vì 403 để không tiết lộ tài nguyên tồn tại.
- WAF/rate limit/backend/network có thể trả mã 429/5xx.

**Không dùng status code đơn lẻ để xác định nơi phải cấp quyền.** Cần request path, thời điểm, response headers, logs và identity context.

### 17.1. Lệnh kubectl báo Unauthorized

Ví dụ:

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

Kiểm tra theo thứ tự:

1. `kubectl config current-context` có đúng cluster không?
2. kubeconfig đang dùng user reference nào, server endpoint và CA nào?
3. Exec plugin OIDC/SSO có hết phiên/hết hạn không? Có cần login lại theo quy trình tổ chức?
4. Token có đúng issuer/audience cho API server không?
5. Client certificate có hết hạn hoặc CA mismatch không?
6. API server authentication webhook/IdP integration có bị lỗi không?
7. Có vô tình dùng **access token của ứng dụng** làm token kubeconfig không?

**Không sửa bằng cách lấy token từ ServiceAccount privileged hoặc đặt `insecure-skip-tls-verify: true`.** Phải giải quyết đúng credential/CA/issuer.

### 17.2. kubectl báo Forbidden

Ví dụ:

~~~text
pods is forbidden: User "alice@example.invalid"
cannot list resource "pods" in API group ""
in the namespace "team-a"
~~~

Principal có thể đã được API server xác thực, nhưng **authorizer không cấp quyền list pods** ở namespace đó. Kiểm tra:

~~~bash
kubectl auth can-i list pods -n team-a
kubectl auth can-i get pods -n team-a
kubectl config current-context
~~~

`get` và `list` là **hai verbs khác nhau**; có quyền get một Pod không có nghĩa có quyền list cả namespace. Nếu cần quyền, tạo change request cho RoleBinding/ClusterRoleBinding tối thiểu qua owner, không xin `cluster-admin` như phản xạ.

### 17.3. Browser được SSO login nhưng API ứng dụng vẫn 401

Hướng điều tra:

- Client có thật sự gửi session cookie hoặc access token tới API không?
- Browser cookie có `Secure`, `SameSite`, `Domain`, `Path`, TTL và CSRF considerations đúng không?
- Frontend và API có ở cùng origin không? Có vấn đề CORS/credentials hoặc redirect không?
- Có dùng nhầm ID token cho API yêu cầu access token không?
- Access token có `aud` đúng API, `iss` đúng IdP, signature và expiry hợp lệ không?
- IdP key rotation/JWKS caching có hoạt động không?
- Gateway có xóa Authorization header hoặc forward sai không?
- Đồng hồ node/ứng dụng có lệch quá mức cho `exp/nbf` không?

Không xử lý bằng cách cấp thêm quyền `get secrets` cho Pod hoặc tắt Spring Security. Một token không hợp lệ cần được **làm mới hoặc cấp lại đúng flow**, không bypass validation.

### 17.4. App trả 403 khi user đã authenticated

Hướng điều tra:

- Scope/role/permission trong access token có đúng action không?
- User có thuộc tenant và owner của object không?
- Chức năng có yêu cầu MFA step-up hoặc policy bổ sung không?
- App mapping IdP groups/roles có thay đổi không?
- Có denial từ gateway external authorization/policy engine không?
- Có nhầm quyền `RoleBinding` của Kubernetes với role ứng dụng không?

Không “sửa” app 403 bằng `kubectl create clusterrolebinding ... --clusterrole=cluster-admin`. Điều đó chỉ tăng quyền cluster và tạo lỗ hổng nghiêm trọng.

### 17.5. App gọi Kubernetes API bị 403

Ví dụ log có:

~~~text
Forbidden: User "system:serviceaccount:orders:orders-api"
cannot create resource "jobs" in API group "batch"
in the namespace "orders"
~~~

Lỗi này đến từ **Kubernetes RBAC cho ServiceAccount**. Phải hỏi:

1. App có thật sự cần tạo Jobs không, hay architecture nên dùng queue/controller tách biệt?
2. Pod đang dùng ServiceAccount nào, namespace nào?
3. Role/RoleBinding có đúng `apiGroups: ["batch"]`, `resources: ["jobs"]`, `verbs: ["create"]` không?
4. Quyền có quá rộng hơn nghiệp vụ cần không?
5. End user gọi tính năng đã được **app authorize** trước chưa?

Chỉ đội sở hữu quyền và resource mới thay RBAC sau review. **Đừng giải quyết bằng cách forward token user ứng dụng tới kube-apiserver**.

### 17.6. App gọi Kubernetes API bị 401

Khác với 403, lỗi 401 có thể do:

- Workload không có token hợp lệ hoặc `automountServiceAccountToken: false` nhưng code vẫn giả định path token tồn tại.
- Token đã hết hạn và SDK không refresh/reload đúng projected token.
- Token được cấp cho audience external service, không phải API server.
- Token issuer/signer/certificate validation sai.
- API server endpoint/CA/trust config không khớp.

Điều tra **metadata/policy**, không dump bearer token:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'
kubectl -n TEN_NAMESPACE get serviceaccounts
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Lưu ý `automountServiceAccountToken` ở Pod có thể bỏ trống để kế thừa ServiceAccount/default behavior. Không coi output rỗng luôn đồng nghĩa false; kiểm tra ServiceAccount và policy admission thực tế.

## 18. Bảo mật token, session và headers trong môi trường Kubernetes

### 18.1. Không dùng Secret/Kubernetes token sai mục đích

| Điều không nên làm | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Copy kubeconfig admin vào container image | Pod bị xâm nhập có quyền cao lâu dài | Workload SA tối thiểu, token ngắn hạn |
| Log Authorization bearer token đầy đủ | Token có thể bị replay từ log systems | Redact token, log request ID/subject an toàn |
| Chấp nhận app JWT chỉ vì signature hợp lệ | Cross-audience/issuer confusion | Validate issuer, audience, expiry, scopes, tenant |
| Dùng Kubernetes ServiceAccount token làm user session cookie | Sai principal và vòng đời | OIDC/session của ứng dụng |
| Nhét client secret vào ConfigMap công khai | RBAC đọc ConfigMap thường rộng hơn Secret policy | Secret manager/Secrets với ACL, rotation và encryption |
| Chuyển raw user token qua nhiều backend tùy tiện | Token replay/lộ credential, audience mismatch | OBO/token exchange/mTLS theo thiết kế |
| Tin X-User-Id từ client | Client spoof identity | Auth gateway xóa/ghi đè + mTLS/network trust hoặc app validate |
| Dùng `--insecure-skip-tls-verify` để tránh lỗi CA | Có thể kết nối tới server giả | Sửa CA/cert chain và endpoint |
| Cấp `cluster-admin` cho service web | RCE có thể chiếm cluster | RBAC hẹp, chia controller khỏi app |
| Để refresh token trong localStorage mặc định | XSS có thể trộm token | BFF/session cookies và flow phù hợp threat model |

### 18.2. Cookie security khi dùng session

Với browser apps, session cookie thường cần:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: giảm việc JavaScript đọc cookie.
- `SameSite` phù hợp flow login/redirect; không phải CSRF defense duy nhất.
- Path/domain scope tối thiểu; TTL, rotation và logout/session invalidation.
- CSRF protection cho hành động thay đổi state khi dùng cookie tự động đính kèm.
- XSS prevention, CSP/escaping và dependency security.

**Kubernetes Ingress TLS không tự cấu hình cookies theo cách này.** App/BFF và IdP cần thiết kế phiên đúng.

### 18.3. Access token và refresh token khác nhau

- **Access token** thường gửi tới resource server trong phạm vi audience/scope nhất định, có thời hạn ngắn.
- **Refresh token** dùng để xin access token mới theo chính sách IdP, thường nhạy cảm và bị hạn chế cấp/lưu.
- **ID token** hướng tới client OIDC để biết danh tính đăng nhập; không nên dùng làm resource server authorization mặc định.
- **Kubernetes ServiceAccount token** là workload credential có audience/expiry riêng, không thay cả ba loại trên.

Một app có thể dùng BFF/session và không đưa OAuth access token trực tiếp vào browser JavaScript. Chọn flow dựa threat model, không ép mọi hệ thống cùng một cách.

### 18.4. TLS giữa các thành phần không tự xác thực end-user

~~~text
Browser --HTTPS--> Gateway --mTLS--> Orders API
~~~

mTLS ở đoạn Gateway→Orders API chứng minh **kết nối từ một workload/proxy hợp lệ** nếu certificate validation đúng, nhưng app vẫn phải biết user được đăng nhập và có quyền nghiệp vụ qua session/token/delegated identity tin cậy.

**Service identity ≠ end-user identity.** Đây là khác biệt quan trọng nhất khi dùng service mesh, API gateway hoặc zero-trust service-to-service policy.

### 18.5. Cần audit ở cả hai miền

Kubernetes API audit nên trả lời:

~~~text
Principal: system:serviceaccount:orders:orders-controller
Action: create jobs.batch
Namespace: orders
Time: ...
Result: allow/deny
~~~

Application audit nên trả lời:

~~~text
End user: customer-42 (hoặc app subject ID đã được xác thực)
Business action: dispatch order 123
Tenant: tenant-a
Time/correlation: ...
Result: success/denied
~~~

Nếu một request app dẫn đến một Kubernetes Job, có thể nối các audit records bằng **correlation ID** được kiểm soát, nhưng không cần log bearer token/refresh token hay PII không cần thiết. Lưu ý Kubernetes audit policy có thể ghi request/response payload tùy level; chọn mức thu phù hợp để không lộ Secrets/tokens.

## 19. Thẩm định ranh giới và lựa chọn kiểm soát

Một ứng dụng production thường có các đường vào:

~~~text
A. End user Internet / VPN → Gateway → Service → API Pod
B. Internal service / batch job → Service → API Pod
C. Operator → Kubernetes API → kubectl exec/port-forward/logs
D. API Pod → Kubernetes API bằng ServiceAccount
E. API Pod → external cloud/database bằng workload identity/credential
~~~

Mỗi đường cần quyền phù hợp:

| Đường | Authentication | Authorization | Kiểm soát phụ trợ |
| --- | --- | --- | --- |
| **A** | User login/session/OIDC | Business roles/scopes/tenant ownership | TLS, Gateway auth, rate limit, logging |
| **B** | Service identity/mTLS/OAuth token | Service scopes, caller policy, user delegation nếu cần | NetworkPolicy, workload federation, short TTL |
| **C** | Kubeconfig/SSO/client cert | Kubernetes RBAC `pods/exec`, `pods/portforward`, `pods/log` | API audit, approval, least privilege |
| **D** | Bound ServiceAccount token | Kubernetes RBAC theo verbs/resources | Token audience, API access, rotation, Pod hardening |
| **E** | External IAM/workload identity/client credential | Cloud/database IAM hoặc app policy | Egress policy, mTLS/TLS, secrets management |

### 19.1. “Có đường mạng” không đồng nghĩa “có quyền”

- Service DNS resolve và TCP connect thành công chỉ chứng minh **reachability**.
- Ingress/Gateway route hoạt động chỉ chứng minh **routing**.
- TLS server certificate hợp lệ chỉ chứng minh **server identity và kênh mã hóa** theo trust config.
- App token hợp lệ chứng minh **authentication** ở app verifier.
- Scope/tenant/record ownership mới quyết định **authorization nghiệp vụ**.
- Kubernetes RoleBinding chỉ áp cho **Kubernetes API actions**, không thay những quyết định trên.

### 19.2. “Có quyền” không đồng nghĩa đường mạng hoạt động

Một ServiceAccount có quyền `get configmaps` vẫn có thể không reach kube-apiserver do network policy, DNS, TLS CA hoặc API endpoint lỗi. Một user có session app hợp lệ vẫn có thể nhận 503 nếu backend không Ready.

**Không giải quyết mọi lỗi API bằng cấp thêm quyền.** Phải phân loại AuthN, AuthZ, admission, networking, TLS, availability và application errors.

### 19.3. Thứ tự kiểm tra cho luồng user đến ứng dụng

1. DNS/TLS/Gateway route tới đúng app?
2. Identity provider/login/session hoạt động?
3. API có nhận đúng cookie/access token?
4. Token được validate signature/issuer/audience/time/token type?
5. App có check scopes/roles **và resource ownership/tenant**?
6. Pod→database/other services còn network/credentials/quyền không?
7. Nếu app còn gọi Kubernetes API, ServiceAccount có credential và RBAC đúng không?
8. Logs/metrics/audit của **lớp trả lỗi** chỉ rõ nguyên nhân chưa?

Đây là cách điều tra bền vững hơn câu “user không vào được thì thêm RoleBinding”.

## 20. Ma trận chẩn đoán nhanh

| Hiện tượng | Lớp cần kiểm tra | Hành động ưu tiên |
| --- | --- | --- |
| `kubectl` không kết nối được API server | Context, DNS, TLS, network | Kiểm tra endpoint/CA/route, không tắt TLS |
| `kubectl` báo Unauthorized | Kubernetes authentication | Exec plugin, token expiry, x509, issuer/audience |
| `kubectl` báo Forbidden | Kubernetes authorization | `kubectl auth can-i`, RBAC verbs/resources/namespace |
| Apply Pod bị webhook reject | Kubernetes admission | Pod Security/validation webhook và Events |
| `kubectl port-forward` Forbidden | Kubernetes RBAC subresource | Quyền `pods/portforward`; không suy app 401 |
| Port-forward OK, `/private` 401 | Application authentication | Cookie/Authorization header, verifier/token |
| App token hợp lệ nhưng `/orders/123` 403 | Application authorization | Scope, tenant, ownership, policy |
| Browser SSO OK nhưng API 401 | App token/session forwarding | Audience/issuer, cookie scope, proxy headers |
| Gateway trả 401 trước khi tới app | Gateway/external auth | Gateway controller logs và auth integration |
| HTTP 200 ở `/health`, private 401 | Route public riêng, auth riêng | Đúng pattern nếu health được phép public |
| SA Pod không gọi được API: 401 | Workload credential/AuthN | automount, TokenRequest/audience/expiry/rotation |
| SA Pod gọi API: 403 | Kubernetes RBAC | SA principal, Role/RoleBinding, verb, namespace |
| App đọc được ConfigMap nhưng user vẫn 403 | Hai lớp quyền độc lập | Business roles/tenant/owner |
| Có ServiceAccount token nhưng app API public | App không enforce AuthN | Bổ sung Spring Security/Gateway auth phù hợp |
| App JWT của API A dùng được ở API B | Token audience confusion | Kiểm tra đúng aud, iss, token type và scopes |
| App tin `X-User-Id` do client gửi | Header spoofing | Proxy trust/mTLS + strip/overwrite hoặc app validate |
| RCE trên app Pod dùng cluster-admin SA | Cluster privilege escalation | Thu hồi quyền, incident response, least privilege |
| API server audit có SA nhưng không biết user nào kích hoạt | Thiếu app audit/correlation | Ghi end-user context riêng, không log tokens |
| Response 503 khi user đã login | Availability/routing | EndpointSlice, readiness, ingress logs, network |
| Token có chữ ký hợp lệ nhưng API vẫn 401 | Audience/issuer/time/claims mismatch | Kiểm tra verifier và IdP config |
| Kube API token bị đưa vào app Bearer header | Credential type confusion | Token riêng theo audience, từ chối nhầm lẫn |
| ID token được gửi làm access token | OAuth/OIDC token misuse | Dùng access token đúng resource server |
| Kubernetes RBAC chỉ cho get Pod nhưng list thất bại | Verb khác nhau | Phân biệt `get`, `list`, `watch` |
| RoleBinding tạo rồi nhưng vẫn Unauthorized | AuthN chưa thành công | Kiểm tra credential trước AuthZ |
| Namespace lab bị PodSecurity reject | Admission/pod spec | Sửa securityContext/image theo policy, không bypass |
| HTTP auth demo 200 với chuỗi public | Đúng phép mô phỏng, **không phải bảo mật** | Không đưa demo server vào production |

## 21. Quy trình áp dụng vào hệ thống thực tế

Việc triển khai ứng dụng có authentication trong Kubernetes nên chia thành **hai workstream**: nền tảng Kubernetes và bảo mật nghiệp vụ. Hai nhóm phối hợp nhưng không thay phần việc của nhau.

### 21.1. Workstream Kubernetes/platform

1. Xác định kube-apiserver endpoint, CA, API authentication providers và cơ chế SSO/exec plugin.
2. Xác minh mapping **username/groups** tới Kubernetes RBAC/other authorizers.
3. Cấp namespace, Role/RoleBinding/ClusterRoleBinding theo nguyên tắc tối thiểu.
4. Tạo **ServiceAccount riêng** cho workload thật sự cần Kubernetes API; không dùng admin kubeconfig trong Pod.
5. Cấu hình Pod Security, projected token handling, workload identity federation và network segmentation phù hợp.
6. Giới hạn quyền `pods/exec`, `pods/portforward`, `secrets` và `impersonate` vì tác động bảo mật.
7. Bật audit phù hợp và monitoring cho API 401/403, admission failures, denied actions.
8. Có quy trình credential rotation, revocation, cert expiry và incident response.

### 21.2. Workstream ứng dụng

1. Chọn **OIDC/OAuth2/session** phù hợp browser, mobile, SPA, BFF và machine clients.
2. Đăng ký đúng IdP clients/resource servers, issuer, audiences, redirect URIs và PKCE.
3. Xác thực app credential ở **một ranh giới tin cậy**: app hoặc gateway được tích hợp an toàn; không chỉ route.
4. Validate token signature/iss/aud/exp/nbf, token type, key rotation hoặc opaque introspection.
5. Xây authorization theo **scope/role + resource ownership/tenant**, không chỉ route wildcard.
6. Bảo vệ cookies/sessions, CSRF/XSS, CORS, rate limits, refresh/revocation.
7. Dùng TLS/HTTPS và proxy header trust đúng kiến trúc.
8. Ghi audit có business actor, action, resource, result và correlation ID; redact secrets.
9. Thử 401/403/200, token sai audience, token hết hạn, cross-tenant access, logout và service-to-service calls.

### 21.3. Chỗ giao nhau của hai workstream

| Điểm giao | Quyết định chung |
| --- | --- |
| Ingress/Gateway auth | Ai validate user credential; app có tự validate lại không? |
| Header forwarding | Proxy nào đáng tin; có strip/overwrite identity headers không? |
| Application Pod gọi kube-apiserver | Business authz trước; ServiceAccount và RBAC hẹp sau |
| Workload identity federation | Token audience, issuer trust và permissions phía external service |
| Secret storage | App secrets/IdP client credentials được cấp và rotate ra sao? |
| NetworkPolicy | Chỉ client/gateway Pod nào được connect backend; không bỏ app auth |
| Audit | Nối end-user action với SA action khi ứng dụng thực hiện API request |
| Incident response | Lộ app token hay SA token; phải revoke/cắt quyền ở đâu? |

**Không nên có bước “kết nối Kubernetes RBAC với app role” mặc định** chỉ vì đơn giản hóa triển khai. Nếu tổ chức chọn dùng Kubernetes là nền tảng identity/authorization cho một ứng dụng quản trị cluster, đó là **một thiết kế đặc biệt** cần TokenReview/SubjectAccessReview, user delegation, audience, RBAC và threat model riêng.

### 21.4. Một ví dụ phân quyền đúng cho quy trình tạo Job

Giả sử app có chức năng khởi động một Job xử lý báo cáo:

~~~text
HTTP:
  POST /api/reports/weekly/run

App identity:
  user = analyst-42
  required business permission = reports.execute
  tenant = company-a

Kubernetes:
  Pod ServiceAccount = report-launcher
  allowed K8s resource = jobs.batch
  allowed verb = create, get/watch theo nhu cầu
  namespace = reports

Decision:
  [App] user có reports.execute và có quyền tenant này không?
  [Kube API] SA report-launcher có create jobs.batch ở reports không?
~~~

Nếu App kiểm tra business role đúng nhưng SA không có create jobs, request có thể thất bại ở lớp Kubernetes; log riêng lý do để debug. Nếu SA có quyền nhưng user không có reports.execute, app phải trả 403 **trước khi tạo Job**. Hai chính sách là **điều kiện bổ sung**, không thay thế nhau.

### 21.5. Khi nào dùng Kubernetes API trực tiếp từ app?

Không phải mọi ứng dụng chạy trên Kubernetes nên có quyền quản trị Kubernetes API. Cân nhắc:

- **Không cần API access** nếu app chỉ serve HTTP, đọc ConfigMap/Secret được mount theo thiết kế hoặc gọi các services.
- **Có thể cần API access hẹp** cho operator/controller, job launcher, dynamic resource discovery hoặc ứng dụng quản trị cluster.
- **Nên tách controller** nếu quyền cần rất cao nhưng web app exposure lớn: web app ghi task vào queue; controller riêng dùng SA hẹp tạo Kubernetes resources; cả hai có authz, audit và giới hạn input.

Một endpoint public gắn trực tiếp với `create pods` hoặc `create secrets` là bề mặt tấn công nhạy cảm. Không cho business user điều khiển arbitrary YAML/Pod spec chỉ vì họ có role `admin` ở ứng dụng.

## 22. Các hiểu lầm phổ biến

**“Đã login vào Kubernetes thì vào mọi ứng dụng trong cluster được.”** Sai. Kube API login không tự cấp app session/token.

**“Đã login ứng dụng qua corporate SSO thì chạy kubectl được.”** Sai. Kube-apiserver cần trust/credential và RBAC riêng.

**“Cùng IdP nghĩa là token dùng ở đâu cũng được.”** Sai. Issuer chung chưa đủ; audience, token type và scopes khác nhau.

**“Kubernetes RBAC quyết định ai xem được đơn hàng.”** Không mặc định; RBAC kiểm soát Kubernetes API operations, còn app quyết định quyền trên business resources.

**“Một RoleBinding cấp quyền get pods cũng mở GET /orders.”** Sai. Đó là hai HTTP endpoints/hệ thống authorization khác nhau.

**“ServiceAccount chính là end user đang gọi ứng dụng.”** Sai. ServiceAccount đại diện workload khi gọi Kubernetes API hoặc các verifier tin workload identity.

**“Pod có ServiceAccount nên Pod được phép gọi mọi Kubernetes API.”** Sai. AuthN ServiceAccount không tự cấp RBAC quyền rộng.

**“ServiceAccount token luôn tồn tại ở secret dài hạn trong Pod.”** Sai. Projected bounded tokens và expiration/audience phổ biến trong Kubernetes hiện đại; behavior tùy cluster/version.

**“automountServiceAccountToken: false khiến user không thể đăng nhập ứng dụng.”** Sai. App user authentication là một hệ thống khác.

**“Không mount SA token nghĩa là Pod chắc chắn không thể gọi Kubernetes API bằng bất kỳ cách nào.”** Không đủ; workload vẫn có thể nhận credential khác hoặc có đường mạng tới API server.

**“Kubernetes API 401 và app 401 cùng một nguyên nhân.”** Sai. Phải xác định nơi trả status và credential nào bị kiểm tra.

**“Kubernetes 403 luôn có nghĩa token không hợp lệ.”** Không. AuthN có thể thành công nhưng RBAC/authorizer từ chối.

**“App trả 403 thì sửa ClusterRoleBinding.”** Sai trong hầu hết business API cases; cần xem app roles/scopes/ownership.

**“RoleBinding có thể sửa lỗi app JWT sai audience.”** Sai. RoleBinding không thay signature/iss/aud validation của app.

**“Một JWT decode được thì đã xác thực.”** Sai. Cần xác minh chữ ký, issuer, audience, thời hạn và chính sách.

**“Access token và ID token là một.”** Sai. Chúng có mục đích/người nhận khác nhau theo OAuth2/OIDC.

**“Mọi access token đều là JWT.”** Sai. Có thể là opaque token cần introspection.

**“Chỉ có scope orders.read là có thể xem mọi đơn hàng.”** Không. Cần kiểm tra owner/tenant và policy nghiệp vụ.

**“Ingress có TLS thì user đã authenticated.”** Sai. TLS server authentication không thay login/authorization.

**“Khai báo Gateway HTTPRoute tự tạo OAuth login.”** Sai. Cần auth integration/controller configuration tường minh.

**“NetworkPolicy dùng JWT để chặn user.”** Không theo Kubernetes NetworkPolicy chuẩn; đây là cơ chế L3/L4.

**“HTTP header X-User-Id luôn đáng tin.”** Sai. Client có thể giả mạo nếu proxy không strip/overwrite và backend không xác thực proxy.

**“mTLS giữa hai service chứng minh end user là ai.”** Không; nó thường chứng minh service/client identity, không tự chứng minh human user.

**“Có quyền port-forward thì app /private tự trả 200.”** Sai. Port-forward cho phép đường kết nối, app auth vẫn độc lập.

**“Có quyền kubectl exec nghĩa là một user business có quyền admin.”** Không. Đó là quyền Kubernetes subresource rất nhạy cảm, khác app role.

**“Admission webhook là nơi đăng nhập user app.”** Không. Kubernetes admission xử lý API resource changes, không tự xử lý HTTP app login.

**“TokenReview xác thực mọi token từ mọi OIDC provider.”** Không; chỉ token được kube-apiserver hỗ trợ theo cấu hình và audience phù hợp.

**“SubjectAccessReview biết user có quyền đọc order 123.”** Không. Nó kiểm tra quyền Kubernetes API, không có ngữ nghĩa business order.

**“ServiceAccount có quyền tạo Job là user nào cũng được nhờ app tạo Job.”** Không; app phải authorize caller trước, tránh confused deputy.

**“Log bearer token giúp debug nên được in đầy đủ.”** Không. Credential có thể bị replay; log metadata an toàn và correlation IDs.

**“Đặt client secret trong ConfigMap là an toàn vì app chạy private namespace.”** Không nên. Cần secret management, RBAC/ACL và rotation phù hợp.

**“Để mọi namespace dùng default ServiceAccount có cluster-admin sẽ tiện hơn.”** Rất nguy hiểm; làm tăng blast radius khi Pod bị xâm nhập.

**“HTTP app demo dùng public header là hệ thống xác thực an toàn.”** Hoàn toàn không. Nó chỉ giúp học cách phân biệt hai lớp; không dùng ngoài lab.

## 23. Bài tập tự đánh giá

1. Một operator chạy `kubectl get pods` thành công nhưng HTTP `GET /api/orders` trả 401. Điều này có mâu thuẫn không? Vì sao?
2. Người dùng đã login Orders API qua OIDC; họ có mặc định quyền `delete pods` trong namespace production không?
3. Phân biệt AuthN, AuthZ và admission của Kubernetes API.
4. Sự khác nhau giữa Kubernetes RoleBinding và application role `orders.approve` là gì?
5. `users[].name` trong kubeconfig có phải username mà kube-apiserver chắc chắn xác thực không?
6. Vì sao cùng một IdP có thể cấp hai tokens có issuer giống nhưng audience khác?
7. Kube-apiserver có tự chấp nhận mọi JWT do corporate IdP ký không?
8. Điều gì xảy ra khi application resource server nhận JWT đúng signature nhưng `aud` dành cho Kubernetes API?
9. Nếu JWT được Base64-decode ra `role=admin`, có thể tin nó ngay không? Cần những điều kiện nào?
10. Vì sao app phải kiểm tra tenant và order owner ngay cả khi token có scope `orders.read`?
11. ServiceAccount `system:serviceaccount:orders:api` đại diện ai? Có phải user đang bấm “Mua hàng” không?
12. Pod có `automountServiceAccountToken: false` vẫn có thể phục vụ browser user được không?
13. Workload dùng ServiceAccount nhưng API server trả 403 khi `create jobs.batch`. Hệ thống nào đang từ chối?
14. Workload dùng ServiceAccount nhưng API server trả 401. Nêu ít nhất bốn nguyên nhân liên quan credential.
15. Nếu app public endpoint không có AuthN nhưng Pod chỉ dùng ServiceAccount ít quyền, dữ liệu nghiệp vụ đã an toàn chưa?
16. `kubectl auth can-i get secrets -n team-a` kiểm tra điều gì? Nó có kiểm tra user có quyền đọc API `/orders/123` không?
17. Vì sao quyền `pods/exec` và `pods/portforward` nhạy cảm, dù chúng không phải RoleBinding cho end user?
18. Một user có quyền port-forward nhưng `GET /private` trả 401. Nên sửa Kubernetes RBAC hay app authentication?
19. Ingress TLS và app user authentication bảo vệ những khía cạnh nào khác nhau?
20. Một gateway dùng header `X-Authenticated-User`. Phải làm gì để app không bị client spoof header?
21. mTLS giữa service A và B có đủ chứng minh user U có quyền đọc dữ liệu của tenant T không?
22. TokenReview kiểm tra điều gì, và vì sao nó không thay ứng dụng kiểm tra business authorization?
23. SubjectAccessReview có thể trả lời câu hỏi `can create jobs.batch in namespace reports` không? Có thể trả lời `can approve payment 123` không?
24. Application endpoint `POST /jobs` nhận request của user U. Những kiểm tra nào phải diễn ra trước khi app dùng SA tạo Kubernetes Job?
25. Khi app 403 nhưng `kubectl auth can-i get pods` là yes, tại sao không thể kết luận RBAC hoạt động sai?
26. SSO client token dành cho mobile app được gửi tới admin service và vẫn được chấp nhận. Thiếu kiểm tra quan trọng nào?
27. Vì sao access token không nên được ghi vào URL hoặc logs và không nên lưu refresh token trong localStorage như mặc định?
28. `automountServiceAccountToken: false` có phải thay NetworkPolicy hoặc application AuthZ không? Giải thích.
29. Trong lab Python, vì sao chuỗi `demo-public-only-not-a-credential` chỉ được dùng làm mô phỏng, không phải auth production?
30. Hãy vẽ hai đường riêng: `kubectl → kube-apiserver → RBAC` và `browser → Gateway → Orders API → business AuthZ`.
31. Một app có quyền đọc ConfigMap qua SA nhưng chưa kiểm tra app access token. Kẻ tấn công có thể lợi dụng kiểu lỗi gì?
32. Nêu ba điểm khác nhau giữa ID token, OAuth access token và Kubernetes ServiceAccount token.
33. Vì sao HTTP 503 khi login không thể tự động quy cho token expiry hoặc RBAC?
34. Làm sao nối audit user request với Kubernetes Job creation mà không log bearer tokens?
35. Đề xuất checklist tối thiểu cho việc đưa một Spring Boot API mới có OIDC lên Kubernetes an toàn.

### Gợi ý đáp án

- **Câu 1:** không; kubectl AuthN/AuthZ và app AuthN/AuthZ độc lập.
- **Câu 2:** không; Kubernetes principal và RBAC riêng.
- **Câu 3:** AuthN nhận diện caller, AuthZ quyết định API operation, admission validate/mutate các resource changes phù hợp sau đó.
- **Câu 4:** RoleBinding cấp Kubernetes verbs/resources; app role cấp quyền nghiệp vụ theo hệ thống app.
- **Câu 5:** không; đó là alias kubeconfig, principal thực tế do credential/authenticator quyết định.
- **Câu 6:** hai verifier/resource servers có mục đích khác nhau nên cần audience riêng.
- **Câu 7:** không; cần cấu hình trust, issuer, audience, claim mapping/validity.
- **Câu 8:** từ chối theo audience mismatch, không “tin” chỉ vì chữ ký đúng.
- **Câu 9:** không; cần signature/key/alg, iss, aud, exp/nbf, token type và AuthZ.
- **Câu 10:** tránh BOLA/IDOR và cross-tenant data access.
- **Câu 11:** danh tính workload gọi Kube API, không phải end-user.
- **Câu 12:** có; business API auth dùng token/session riêng, không bắt buộc SA token.
- **Câu 13:** Kubernetes authorizer/RBAC ở kube-apiserver (hoặc policy liên quan).
- **Câu 14:** token thiếu/hết hạn, audience sai, SDK không refresh, issuer/trust sai, API endpoint/CA config sai.
- **Câu 15:** chưa; SA ít quyền không bảo vệ dữ liệu app khỏi caller không được AuthN/AuthZ.
- **Câu 16:** Kubernetes permission `get secrets` trong namespace; không xét business endpoint.
- **Câu 17:** cho truy cập runtime/stream/đường network đặc biệt, có thể lộ dữ liệu hoặc bypass lớp kết nối thông thường.
- **Câu 18:** app authentication; port-forward permission đã đủ để tạo tunnel.
- **Câu 19:** TLS bảo mật kênh/server endpoint; app AuthN nhận diện user và AuthZ kiểm soát nghiệp vụ.
- **Câu 20:** proxy thực hiện AuthN thật, xóa/ghi đè header client, backend chỉ tin proxy đã xác thực và vẫn check app AuthZ.
- **Câu 21:** không; service identity khác end-user identity, cần quyền tenant/user riêng.
- **Câu 22:** xác thực token Kubernetes nhận biết theo audience; không có khái niệm order owner/tenant.
- **Câu 23:** có với Kubernetes API operation; không với business payment action.
- **Câu 24:** validate app user token/session, scopes, tenant/permission, input, rate limit; sau đó SA tối thiểu gọi Kube API và audit correlation.
- **Câu 25:** hai authorizers độc lập; app 403 không liên quan permission get pods.
- **Câu 26:** kiểm tra audience đúng resource server, có thể còn token type/scope validation.
- **Câu 27:** nguy cơ replay qua logs/history/XSS, cần credential storage/flow an toàn.
- **Câu 28:** không; chỉ giảm token exposure, NetworkPolicy và app AuthZ bảo vệ điều khác.
- **Câu 29:** token demo công khai, không có issuer/signature/expiry/identity hoặc real permission checks.
- **Câu 30:** một đường xác thực/principal Kube API rồi RBAC; một đường end-user session/token rồi business AuthZ.
- **Câu 31:** confused deputy hoặc business authorization bypass; SA rights có thể bị lạm dụng qua app endpoint.
- **Câu 32:** ID token dành OIDC client identity, access token cho API resource server, SA token cho workload verifier/Kube API audience tương ứng.
- **Câu 33:** 503 có thể do Service/EndpointSlice/upstream/reachability/readiness; xem nơi trả status.
- **Câu 34:** correlation ID, safe subject/action/namespace/time, không ghi bearer tokens hoặc secrets.
- **Câu 35:** OIDC/token validation (iss/aud/exp/JWKS), scope + owner/tenant policy, TLS, SA least privilege/automount false nếu không cần, Pod Security/NetworkPolicy, RBAC, audit, 401/403 tests và rollback.

## 24. Checklist triển khai và vận hành an toàn

| Nhóm | Cần kiểm tra | Dấu hiệu/biện pháp |
| --- | --- | --- |
| Phân định hệ thống | Kubernetes API và application API được ghi rõ endpoint/trust boundary | Hai đường riêng trong kiến trúc |
| Principal | Human operator, ServiceAccount và app end user khác nhau | Không dùng một khái niệm “user” cho cả ba |
| Kubeconfig | Đúng context, API endpoint và CA | Không dùng `--raw` hoặc `insecure-skip-tls-verify` khi báo cáo |
| Kubernetes API AuthN | Client cert, OIDC/SSO exec plugin, webhook hoặc SA token hợp lệ | Issuer/audience/expiry/trust phù hợp |
| Kubernetes API AuthZ | Role/RoleBinding/ClusterRoleBinding tối thiểu | `kubectl auth can-i` theo verb/resource/namespace |
| Quyền nhạy cảm | `secrets`, `pods/exec`, `pods/portforward` và `impersonate` | Có approval và audit |
| Admission | Pod Security, validating/mutating policies đúng | Không nhầm admission với app login |
| ServiceAccount | Workload nào cần Kubernetes API access? | SA riêng và Role hẹp |
| SA token mount | Token chỉ mount khi cần | `automountServiceAccountToken: false` nếu phù hợp |
| SA token lifetime | Projected/short-lived, correct audience, SDK refresh | Không gắn long-lived admin token |
| App AuthN | Browser/API clients dùng flow hợp lệ | OIDC code+PKCE, session/BFF, mTLS theo threat model |
| App token verifier | Signature/JWKS hoặc introspection đáng tin | Không chỉ decode claims |
| App token issuer | `iss` thuộc IdP/tenant được phép | Không tin issuer tùy ý |
| App token audience | `aud` đúng resource server | Chặn token dành cho Kubernetes/API khác |
| App token expiry | `exp`/`nbf`/rotation và clock skew | Không chấp nhận token quá hạn |
| Token type | ID token, access token, refresh token được dùng đúng chức năng | Không dùng ID token để authorize API mặc định |
| App AuthZ | Scope/role **và** tenant/resource ownership | Test BOLA/IDOR, không chỉ route role |
| Gateway auth | AuthN gateway có thật sự cấu hình không? | Không chỉ dựa HTTPRoute/Ingress TLS |
| Proxy header trust | Strip/overwrite identity headers, authenticate proxy | Không tin `X-User-Id` từ client |
| NetworkPolicy | Chỉ đường mạng cần thiết; CNI enforcement được xác minh | Không dùng để thay user auth |
| TLS | TLS ở client edge và internal hops theo yêu cầu | Cert validity, chain, termination, mTLS khi cần |
| Cookies/session | Secure, HttpOnly, SameSite, CSRF, expiry | Không leak session tokens vào JS/logs |
| Secret management | IdP client secret/keys được bảo vệ và rotate | Không đặt vào image/ConfigMap công khai |
| Workload-to-K8s | App authz trước khi dùng quyền SA làm hành động cluster | Chống confused deputy |
| Auth error source | 401/403 được ghi kèm lớp trả lỗi | Không sửa app 403 bằng Kubernetes RBAC |
| Audit | Có API audit và app business audit | Correlation ID, không log bearer token |
| Tests | Test missing/invalid/wrong-audience/expired tokens | Kết quả 401; đúng token + thiếu quyền 403 |
| Tenant tests | Cùng role nhưng khác tenant/owner phải bị từ chối | Không cross-tenant data leak |
| SSO failure | IdP outage, refresh/rotation, key rollover | Có degraded mode/rollback được phê duyệt |
| Incident response | Lộ SA token vs app token xử lý theo hai miền | Revoke/rotate quyền, audit, containment |
| Ownership | Platform quản lý cluster AuthN/RBAC; app team quản lý business AuthZ | RACI và change control rõ |

### 24.1. Test tối thiểu trước khi phát hành ứng dụng

Một bộ acceptance tests an toàn cho app:

~~~text
GET /health
  → 200 nếu endpoint được thiết kế công khai cho health

GET /api/orders không credential
  → 401 theo app authentication policy

GET /api/orders với invalid signature hoặc wrong audience
  → 401

GET /api/orders với token hợp lệ nhưng thiếu scope
  → 403 (hoặc policy-specific denial không lộ thông tin)

GET /api/orders/123 với token hợp lệ, scope đúng, sai owner/tenant
  → 403/404 theo chính sách bảo mật và chống enumeration

GET /api/orders/123 với token hợp lệ, scope đúng, đúng owner/tenant
  → 200 nếu tài nguyên tồn tại

kubectl auth can-i get pods -n <namespace>
  → yes/no theo Kubernetes principal, độc lập với sáu phép thử HTTP
~~~

Không có điều kiện nào trong các HTTP tests yêu cầu cấp `cluster-admin` cho application Pod. Với ứng dụng thật, có thể bổ sung MFA step-up, refresh token/logout, token revocation, rate limiting, CSRF, XSS và session fixation tests.

### 24.2. Một bộ test dành cho workload thật sự gọi kube-apiserver

~~~text
Kubernetes API principal:
  system:serviceaccount:orders:orders-controller

Test:
  - get configmap orders-runtime → allow theo Role hẹp
  - list secrets                → deny nếu không cần
  - create clusterrolebindings  → deny
  - impersonate users           → deny
  - delete namespaces           → deny

Application:
  - user không có reports.execute → app chặn trước khi controller chạy
  - user hợp lệ                   → app tạo request có kiểm soát
  - controller chỉ thao tác namespace/tài nguyên được cho phép
~~~

Đây là **ma trận thiết kế và kiểm tra có điều kiện**, không phải yêu cầu cấp quyền để người học chạy thử các thao tác nguy hiểm. Dùng SelfSubjectAccessReview/SubjectAccessReview phù hợp và môi trường lab được phê duyệt để xác minh deny, không thử xóa tài nguyên thật.

## 25. Dọn dẹp lab theo đúng quyền sở hữu

Nếu bạn chỉ làm **phần A/C**, không có tài nguyên mới nào cần xóa. Nếu đã làm **phần B**, hãy dừng tiến trình `kubectl port-forward` ở terminal riêng rồi kiểm tra namespace:

~~~bash
kubectl config current-context
kubectl -n auth-lab get deployments,pods,services
kubectl -n auth-lab get configmaps,serviceaccounts
kubectl -n auth-lab get pvc
~~~

Nếu `auth-lab` là **namespace dùng chung** do nền tảng cấp, **chỉ xóa những tài nguyên chính bạn tạo**:

~~~bash
kubectl -n auth-lab delete deployment auth-demo-api --ignore-not-found
kubectl -n auth-lab delete service auth-demo-api --ignore-not-found
kubectl -n auth-lab delete configmap auth-demo-code --ignore-not-found
kubectl -n auth-lab delete serviceaccount auth-demo-no-api-token --ignore-not-found
~~~

Nếu namespace `auth-lab` **do chính bạn tạo chỉ cho bài này**, đã xác minh không có PVC, Secret, CustomResource, workload hoặc tài nguyên nào của người khác và được phép dọn, có thể xóa namespace:

~~~bash
kubectl delete namespace auth-lab
~~~

**Không xóa namespace dùng chung**, không xóa ClusterRoles/ClusterRoleBindings, authentication webhooks, IdP configuration, Kubernetes API credentials hoặc Gateway/Ingress tài nguyên production. `kubectl get all` **không liệt kê tất cả loại tài nguyên namespaced**; kiểm tra owner và phạm vi trước khi xóa.

### 25.1. Báo cáo kết quả lab có phân loại bằng chứng

~~~text
CLUSTER_CONTEXT:            <context thực đã được phép>
NAMESPACE:                  auth-lab
KUBE_PRINCIPAL:             <auth whoami, nếu có>
KUBE_AUTHZ_GET_PODS:        yes / no / blocked
KUBE_AUTHZ_PORTFORWARD:     yes / no / blocked
APP_DEPLOYMENT_READY:       yes / no
SERVICE_TYPE:               ClusterIP
SA_TOKEN_AUTOMOUNT:         false
APP_GET_HEALTH:             HTTP 200 / lỗi + lý do
APP_GET_PRIVATE_NO_HEADER:  HTTP 401 / lỗi + lý do
APP_GET_PRIVATE_WRONG_TOY:  HTTP 401 / lỗi + lý do
APP_GET_PRIVATE_TOY:        HTTP 200 / lỗi + lý do
LAB_CREDENTIALS:            public toy only; no real tokens
RUNTIME_ASSESSMENT:         two independent auth boundaries understood
CLEANUP:                    complete / follow-up owner
RESULT:                     PASS / BLOCKED / FAILED + bằng chứng
~~~

Đừng điền kết quả giả hoặc in token thật vào báo cáo. Với STEP 4, đây là **nội dung hướng dẫn được biên soạn**, không tuyên bố các lệnh lab đã được thực thi trên cluster.

## 26. Tổng kết — giữ hai lớp danh tính và quyền tách biệt

**Kubernetes API authentication** nhận diện principal gọi kube-apiserver qua kubeconfig/certificate/SSO bearer token/ServiceAccount token hoặc cơ chế khác mà API server được cấu hình tin; **Kubernetes authorization** như RBAC sau đó quyết định principal được làm thao tác nào trên Pods, Deployments, Secrets, Jobs và các Kubernetes resources. Admission tiếp tục kiểm tra/mutate các API operations phù hợp. Như vậy, `kubectl get pods` thành công **không tự xác thực người dùng đối với ứng dụng chạy trong Pod**.

**Application authentication** thuộc chính ứng dụng hoặc auth gateway được thiết kế, thường dựa vào OIDC/OAuth 2.0, session cookie, JWT access token, introspection hoặc service identity. **Business authorization** phải kiểm tra scopes/roles, tenant, owner và chính sách trên tài nguyên thực. Service, Ingress, Gateway, TLS và NetworkPolicy hỗ trợ routing, transport hoặc ranh giới mạng, nhưng **không tự thay việc đăng nhập và kiểm tra quyền nghiệp vụ**.

**ServiceAccount là danh tính của workload**, không phải tài khoản end user. Nếu ứng dụng dùng quyền ServiceAccount để gọi Kubernetes API, cần **hai quyết định độc lập**: trước tiên ứng dụng phải authorize hành động của caller, sau đó kube-apiserver authorize thao tác của ServiceAccount theo quyền tối thiểu. Token phải có issuer, audience, expiry và bảo vệ phù hợp; không chuyển token Kubernetes thành app session, không tin JWT chỉ vì decode được, và không cấp cluster-admin để chữa lỗi 401/403 của ứng dụng. Với production, hãy kiểm chứng từng lớp bằng bằng chứng riêng, audit an toàn, quản lý credentials và có quy trình rollback. **Phân biệt chính xác ai gọi Kubernetes API và ai gọi API nghiệp vụ là nền tảng thiết kế xác thực, phân quyền và vận hành Kubernetes an toàn.**
