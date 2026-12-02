# Chứng chỉ, token và tích hợp nhà cung cấp danh tính theo cấu hình cụm

Một kỹ sư chạy `kubectl get pods` thành công trên cluster phát triển nhưng gặp `Unauthorized` ở cluster production. Một Pod khác có thể gọi Kubernetes API bằng token của ServiceAccount, còn một nhân viên mới đăng nhập qua trình duyệt của doanh nghiệp và được cấp quyền trong namespace của nhóm. Ba trường hợp đều liên quan đến **danh tính và xác thực (authentication)**, nhưng không nhất thiết sử dụng cùng loại credential hoặc cùng nguồn định danh.

Trong Kubernetes, **API server là điểm kiểm tra danh tính của các yêu cầu đến Kubernetes API**. Nó có thể xác thực client bằng chứng chỉ X.509, bearer token, ServiceAccount token, JSON Web Token (JWT) từ nhà cung cấp danh tính phù hợp hoặc một số cơ chế được cấu hình khác như authentication webhook và authenticating proxy. Sau khi biết “ai đang gọi”, các bộ phận **authorization** và **admission** mới tiếp tục quyết định yêu cầu có được thực hiện hay không.

Điểm cần nhớ ngay từ đầu:

- **TLS server certificate** bảo vệ kết nối tới API server và giúp client kiểm tra đang kết nối đúng server; không tự cấp quyền cho user.
- **X.509 client certificate** có thể xác thực người/ứng dụng nếu API server tin CA đã ký certificate đó; CN/Organization trong subject có ý nghĩa đặc biệt với Kubernetes X.509 authenticator.
- **Bearer token** là chứng thư có thể bị sử dụng bởi bất kỳ ai lấy được nó; token cần audience, issuer, thời hạn, phạm vi và quy trình bảo vệ phù hợp.
- **ServiceAccount token** dành cho workload/service identity; không phải cách mặc định để phát tài khoản lâu dài cho nhân viên.
- **External identity provider (IdP)** như một hệ thống OIDC doanh nghiệp có thể xác thực con người và cấp JWT được API server kiểm tra theo cấu hình cụm; Kubernetes **không tự biết** mọi JWT của mọi nhà cung cấp danh tính.
- **Authentication ≠ authorization**: token hợp lệ vẫn có thể nhận `Forbidden` vì chưa có RBAC permission. Ngược lại, một RoleBinding viết đúng không làm API server tin một token sai issuer/signature.

Bài thuộc chương **Danh tính và xác thực** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm điều phối Kubernetes từ Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

**Sau bài học, bạn có thể:**

1. Vẽ được đường đi của yêu cầu API: TLS → authentication → authorization → admission → xử lý resource.
2. Phân biệt CA tin cậy, API server certificate, kubelet certificate, client certificate và kubeconfig key material.
3. Giải thích X.509 username/groups, thời hạn certificate, chứng chỉ hết hạn và rủi ro của các nhóm quyền cực cao.
4. Phân biệt ServiceAccount projected bound token, TokenRequest token, legacy long-lived Secret token và bootstrap token của kubeadm/kubelet.
5. Hiểu JWT claims `iss`, `sub`, `aud`, `exp`, `nbf`, `groups` và cách API server dùng issuer/JWKS/audience để xác thực token OIDC.
6. Nắm cách cấu hình tùy loại cluster: OIDC/JWT authenticators hoặc webhook ở cluster tự quản, cơ chế IAM/identity integration của managed provider.
7. Dùng kubeconfig/`exec` credential plugin an toàn, không đẩy token/client private key vào Git, log hoặc command history.
8. Tách lỗi TLS, `401 Unauthorized`, `403 Forbidden`, RBAC denied, JWT validation và lỗi kết nối tới IdP.
9. Thực hành tạo một ServiceAccount có Role nhỏ nhất và Pod dùng token được project theo audience/thời hạn, **không in token**.
10. Xây dựng quy trình onboarding/offboarding, rotation, kiểm tra thời hạn và ứng phó rò rỉ credential.

> **Phạm vi:** bài tập trung vào **danh tính được xác thực với Kubernetes API**, không giả định đây cũng là hệ thống đăng nhập người dùng của ứng dụng chạy bên trong Pod. Một HTTP API đặt sau Ingress/Gateway cần cơ chế xác thực người dùng của **chính ứng dụng/Gateway**, độc lập với việc kube-apiserver có tin credential của người quản trị cluster hay không.

## 1. Chuỗi xử lý một yêu cầu Kubernetes API

~~~mermaid
flowchart LR
    C["kubectl / Controller / Pod"] --> TLS["TLS: xác minh API server"]
    TLS --> AUTHN["Authentication: xác định user + groups"]
    AUTHN --> AUTHZ["Authorization: RBAC/Node/Webhook/..."]
    AUTHZ --> ADM["Admission: validate/mutate policy"]
    ADM --> API["API operation + resource state"]
    AUTHN -.->|"Không xác thực được"| U401["401 Unauthorized"]
    AUTHZ -.->|"Không được phép"| F403["403 Forbidden"]
~~~

Sơ đồ mô tả logic ở mức khái niệm; admission có các giai đoạn và chi tiết khác theo request/version. Điều quan trọng là **authentication xác định caller, không tự cấp quyền cho thao tác**.

| Lớp | Câu hỏi | Thành phần/cơ chế | Dấu hiệu lỗi |
| --- | --- | --- | --- |
| **Transport/TLS** | Client đang kết nối đúng API server qua kênh an toàn? | HTTPS, CA trust, server cert, SAN | `x509: certificate signed by unknown authority`, hostname mismatch, expired certificate |
| **Authentication** | Caller là ai và thuộc các nhóm nào? | Client X.509, bearer tokens, SA tokens, JWT/OIDC, webhook/proxy theo cấu hình | `401 Unauthorized` hoặc cấu hình authentication invalid |
| **Authorization** | Danh tính đó được phép `get/list/create/delete` tài nguyên này? | RBAC, Node authorizer, webhook, cơ chế đã bật | `403 Forbidden` / `cannot list ...` |
| **Admission** | Yêu cầu được phép theo validation/mutation/policy? | Admission controllers, admission webhooks, Pod Security Admission | Thông báo deny từ admission webhook/constraint/quota |
| **Application data** | User của ứng dụng có quyền với bản ghi/hóa đơn cụ thể? | Authn/authz bên trong app, API Gateway, OIDC app client | HTTP 401/403 của ứng dụng, **không phải** kube-apiserver RBAC |

### 1.1. Kubernetes user không nhất thiết là API object

Kubernetes có **ServiceAccount** như resource trong namespace, nhưng người dùng thông thường (human user) **không có resource `kind: User` chuẩn để tạo bằng `kubectl apply`**. API server nhận thông tin user từ các authenticators được cấu hình:

~~~text
username
UID (nếu authenticator cung cấp)
groups[]
extra attributes (nếu có)
~~~

Ví dụ sau khi xác thực:

~~~text
username = engineer@example.test
groups   = ["engineering", "system:authenticated"]
~~~

Đây là **dữ liệu minh họa**, không phải danh tính của một tài khoản thực. RBAC RoleBinding có thể tham chiếu username/group; nhưng binding đó không tạo user hay phát credential.

### 1.2. Danh tính có thể đến từ nhiều authenticator

Một cluster có thể được cấu hình nhiều cách xác thực. Client certificate của quản trị viên, ServiceAccount token của Pod, JWT OIDC của nhân viên và credential plugin của cloud provider có thể cùng dùng để gọi **một API server**, nếu control plane đã bật và cấu hình đúng các cơ chế tương ứng.

**Không tự kết luận** một cluster có OIDC chỉ vì kubeconfig ghi `auth-provider: oidc` hoặc có nút đăng nhập SSO trong cloud console: kubeconfig plugin, identity broker và API server authentication configuration là những khâu có thể khác nhau.

### 1.3. Nhóm mặc định và danh tính hệ thống

Sau authentication thành công, Kubernetes thường gán nhóm `system:authenticated` cho caller được xác thực. Request anonymous (nếu được cho phép theo cấu hình) có danh tính/nhóm riêng như `system:anonymous`/`system:unauthenticated`; không nên dựa vào anonymous access cho workloads.

Các tài khoản hệ thống có tên như `system:serviceaccount:<namespace>:<name>` hoặc `system:node:<node>`. Đừng tự tạo user names có tiền tố `system:` cho nhân viên hay ánh xạ nhóm IdP thành các nhóm hệ thống có đặc quyền. Đặc biệt nhóm `system:masters` có quyền cực cao; **không dùng cho định danh hằng ngày hoặc claims groups lấy trực tiếp từ IdP**.

## 2. TLS và PKI: certificate nào chứng minh điều gì?

Trong một lời gọi `kubectl` tới kube-apiserver qua HTTPS, có ít nhất **chứng chỉ máy chủ**; nếu dùng phương án client certificate, phía client cũng xuất trình chứng chỉ để API server xác thực caller.

~~~mermaid
sequenceDiagram
    participant CLI as kubectl client
    participant API as kube-apiserver
    CLI->>API: Mở HTTPS tới server URL
    API-->>CLI: TLS server certificate + chain
    CLI->>CLI: Kiểm CA, SAN/hostname và thời hạn
    Note over CLI,API: Nếu dùng X.509 client auth
    CLI->>API: X.509 client certificate và bằng chứng giữ private key
    API->>API: Kiểm client CA, validity, client auth usage
    API->>API: Trích CN thành username, O thành groups
    API-->>CLI: Tiếp tục authorization/admission nếu authenticated
~~~

### 2.1. CA, server certificate và SAN

`certificate-authority-data` hoặc `certificate-authority` trong kubeconfig cho client biết CA (hoặc trust chain) dùng để xác minh **API server certificate**. Chứng chỉ của API server phải hợp lệ, còn hạn, có DNS/IP **Subject Alternative Name (SAN)** phù hợp với địa chỉ mà client kết nối.

Ví dụ client gọi:

~~~text
https://api.cluster.example.test:6443
~~~

Server certificate cần có SAN phù hợp `api.cluster.example.test`; một chứng chỉ chỉ cấp cho `other.example.test` không được xem là hợp lệ chỉ vì cùng tổ chức.

**Không sửa lỗi chứng chỉ bằng `--insecure-skip-tls-verify` hoặc `curl -k` trong quy trình thông thường**. Nó loại bỏ bước xác minh danh tính máy chủ, khiến client có thể đưa credential tới máy chủ giả mạo.

### 2.2. X.509 client certificate

Khi API server cấu hình tin một **client CA** (ví dụ qua `--client-ca-file` trong mô hình control plane tự quản), client có thể xác thực bằng certificate/key được CA đó ký.

~~~yaml
# Kubeconfig: ví dụ cấu trúc, KHÔNG chứa khóa/cert thật.
apiVersion: v1
kind: Config
clusters:
  - name: demo
    cluster:
      server: https://api.cluster.example.test:6443
      certificate-authority: /approved/path/to/ca.crt
users:
  - name: demo-user
    user:
      client-certificate: /approved/path/to/client.crt
      client-key: /approved/path/to/client.key
contexts:
  - name: demo-context
    context:
      cluster: demo
      user: demo-user
      namespace: demo-namespace
current-context: demo-context
~~~

Các đường dẫn là **placeholder**, không apply kubeconfig vào bất kỳ cluster nào. Private key `client.key` là bí mật, không gửi qua chat/ticket, không commit Git. Với kubeconfig chứa `client-key-data` dạng base64, dữ liệu vẫn là private key có thể giải mã, **không phải mã hóa bảo mật**.

### 2.3. Kubernetes dùng CN/O để ánh xạ X.509 client identity

Với cơ chế client certificate authentication phổ biến:

- **Common Name (CN)** trong X.509 subject là **username**.
- **Organization (O)** của subject được ánh xạ thành **groups**.
- Kubernetes authorization đánh giá quyền của username/groups này sau khi authentication hợp lệ.

Ví dụ một client certificate với `CN=dev-reader,O=team-platform` có thể được nhận dạng là username `dev-reader` thuộc group `team-platform` nếu API server tin đúng CA và chứng chỉ hợp lệ. Giá trị certificate **không tạo RoleBinding**; nếu chưa có quyền, caller vẫn nhận `403 Forbidden`.

**Không phát client certificate có `O=system:masters` cho người dùng thông thường**. Đây là nhóm mang quyền rất cao, phù hợp nhất với các quy trình break-glass được kiểm soát chặt chẽ; mất private key có thể trở thành sự cố nghiêm trọng.

### 2.4. Client CA và server CA có thể khác nhau

Không nhầm:

| Trust relation | Ai tin ai? | Dùng để |
| --- | --- | --- |
| `kubeconfig.cluster.certificate-authority(-data)` | Client tin API server cert | TLS server authentication |
| `kube-apiserver --client-ca-file` | API server tin client cert do CA đó cấp | X.509 client authentication |
| `kube-apiserver --tls-cert-file/--tls-private-key-file` | API server trình diện certificate/private key | HTTPS server identity |
| `kubelet client certificates` | Kubelet chứng minh danh tính node với API server | Node authentication/authorization |
| `front-proxy/requestheader client CA` | API server tin authenticating proxy theo cấu hình riêng | Request-header authentication, không đồng nghĩa user client CA |
| `etcd CA/certs` | Thành phần control plane tin kênh tới etcd | Bảo vệ API server–etcd, không là user login mặc định |

Cụm được quản trị bởi cloud provider có thể không cho phép xem/sửa các flag hoặc CA này. **Không tự sửa manifest kube-apiserver trong `/etc/kubernetes/manifests` hoặc thay CA của production** chỉ để thử đăng nhập.

### 2.5. Hết hạn, rotation và revoke certificate

X.509 client/server certificates có thời hạn. Khi hết hạn có thể phát sinh:

~~~text
x509: certificate has expired or is not yet valid
x509: certificate signed by unknown authority
x509: certificate is valid for ..., not ...
the server has asked for the client to provide credentials
~~~

Các thông báo có thể do TLS server validation hoặc client authentication; cần xác định **đang kiểm chứng phía nào**. Kiểm tra thời gian hệ thống, CA trust, SAN, chain, key–cert pair và expiry.

Một chứng chỉ X.509 đã cấp không phải lúc nào cũng có cơ chế revoke từng credential tức thời qua Kubernetes API. Giảm rủi ro bằng **thời hạn ngắn hợp lý**, quy trình cấp/rotate, quản lý CA/trust, bảo vệ private key và **break-glass lifecycle**. Nếu private key lộ, cần incident response theo PKI/cluster owner: đánh giá việc thu hồi trust/CA, rotate credentials, audit sử dụng và thay đổi quyền; không chỉ xóa một RoleBinding rồi coi credential đã vô hiệu ở mọi nơi.

## 3. Kubeconfig: cấu hình kết nối không phải nơi lưu credential tùy tiện

`kubectl` dùng kubeconfig để xác định cluster API server, context namespace/user và cách lấy credential. Một kubeconfig có thể trộn dữ liệu **không bí mật** (cluster URL/context) với **bí mật** (client private key, bearer token, exec plugin environment).

### 3.1. Những lệnh đọc an toàn

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl auth whoami
~~~

`kubectl config view` thường **che thông tin nhạy cảm theo mặc định**; không thêm `--raw` và không copy output chứa `client-key-data`, `token` hoặc access tokens vào ticket/log. `kubectl auth whoami` cần API SelfSubjectReview được cluster hỗ trợ và caller có thể truy cập tương ứng; khi không hỗ trợ, kiểm tra `kubectl auth can-i`, kết quả request và cấu hình hiện tại.

### 3.2. Phân biệt current-context với credential thực

~~~text
current-context: production-team-a
context:
  cluster: production
  user: sso-engineer
  namespace: team-a
~~~

Chỉ nhìn tên context không chứng minh user thực đã authenticated như tên đó. Trường `users[].name` trong kubeconfig là **bí danh cấu hình cục bộ**; API server identity đến từ credential đã được xác thực, có thể khác alias. Một context dễ đặt tên sai hoặc trỏ nhầm cluster; phải xác nhận `current-context` và endpoint trước thao tác thay đổi production.

### 3.3. exec credential plugin và bảo mật

Với SSO/IdP, kubeconfig thường dùng `user.exec` để gọi plugin lấy credential ngắn hạn:

~~~yaml
# CẤU TRÚC THAM KHẢO, không phải plugin có thật:
users:
  - name: corporate-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: /approved/path/to/company-login-plugin
        interactiveMode: IfAvailable
        provideClusterInfo: false
        args:
          - get-credential
          - --cluster=demo
~~~

`exec` plugin có thể chạy chương trình cục bộ khi `kubectl` cần credential. **Không mở/chạy kubeconfig lấy từ nguồn không tin cậy**: nó có thể là đường thực thi mã và truy cập môi trường đăng nhập của bạn. Chỉ dùng plugin được tổ chức xác minh, kiểm tra đường dẫn/binary, quyền hệ điều hành, caching và quy trình update.

Plugin có thể trả **ExecCredential** chứa token ngắn hạn hoặc certificate phù hợp. `kubectl` không tự phát JWT OIDC khi không có client/plugin/login flow được cấu hình. Một số môi trường vẫn dùng cấu hình legacy `auth-provider`; khi nâng cấp, phải đối chiếu phiên bản client/cluster và chuyển sang phương án được platform hỗ trợ thay vì copy token tĩnh.

### 3.4. Không nhầm kubeconfig với identity provider

Kubeconfig chỉ mô tả **client sẽ kết nối thế nào và lấy credential ở đâu**. IdP (nếu có) thực hiện login và cấp token; API server, authentication webhook hoặc cloud integration phải **tin và xác minh** loại credential đó. Chỉnh `users[].name` hay thêm một `exec` command không tự cấu hình API server tin IdP mới.

## 4. Bearer token và JWT: cái gì được xác minh?

Một bearer token là chuỗi bí mật mà bên giữ token có thể trình diện qua:

~~~http
Authorization: Bearer <REDACTED_TOKEN>
~~~

**Không bao giờ đưa token thật vào ví dụ, terminal history, URL query, log, issue tracker hay file Markdown.** Một bearer token bị lộ có thể bị tái sử dụng cho tới khi hết hạn hoặc cơ chế thu hồi có hiệu lực. HTTPS bảo vệ token **trên đường truyền được bảo vệ**, không bảo vệ token đã bị in ra stdout hoặc lưu vào image.

### 4.1. JWT là định dạng; không phải mọi JWT đều được Kubernetes chấp nhận

JWT thường chứa header, payload và signature:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Phần payload có thể được giải mã để đọc, **không tự được mã hóa bí mật**. Ví dụ claims **giả lập, không phải token hợp lệ**:

~~~json
{
  "iss": "https://idp.example.test/realms/platform",
  "sub": "opaque-user-id-123",
  "aud": ["kubernetes-api"],
  "exp": 1999999999,
  "nbf": 1900000000,
  "groups": ["team-a:readers"]
}
~~~

| Claim | Ý nghĩa | Bài học bảo mật |
| --- | --- | --- |
| `iss` | Issuer đã phát token | Phải khớp issuer được API server tin theo cấu hình |
| `sub` | Subject ID do issuer định nghĩa | Không mặc định là email hay Kubernetes username |
| `aud` | Audience mà token nhắm tới | Ngăn dùng token cấp cho service khác để gọi API server khi validation đúng |
| `exp` | Thời hạn token | Không chấp nhận token hết hạn; lưu ý clock skew theo hệ thống |
| `nbf` | Không hợp lệ trước thời điểm nhất định | Token tương lai chưa được phép dùng |
| `iat` | Thời điểm phát | Hữu ích kiểm tra độ mới/token rotation |
| `groups` | Nhóm do issuer cung cấp nếu có | Chỉ map groups được tin, hạn chế privilege escalation |
| `kid` trong JWT header | Key identifier phục vụ chọn public key | JWKS/rotation phải phục vụ key phù hợp |

API server/adapter phải xác minh **chữ ký, issuer, audience và những claims bắt buộc/điều kiện khác**. Không chấp nhận token chỉ vì decode payload ra JSON đẹp. Token do một IdP cấp cho **ứng dụng web khác** có thể không có `aud` dành cho Kubernetes API và **phải bị từ chối**, ngay cả khi user đăng nhập SSO hợp lệ.

### 4.2. Authentication token khác authorization policy

Token có thể chứng minh:

~~~text
username = engineer@example.test
groups   = team-a:readers, system:authenticated
~~~

Nhưng khi gọi:

~~~bash
kubectl -n payments get secrets
~~~

RBAC vẫn phải xét identity có `get/list secrets` ở namespace `payments` hay không. Nếu không, API server trả **Forbidden**, không phải token bị sai chữ ký. **Không cấp `cluster-admin` để “sửa” một lỗi issuer/audience/signature.**

## 5. ServiceAccount: danh tính workload bên trong cluster

`ServiceAccount` là tài nguyên namespaced dùng để định danh **process/workload** khi nó cần gọi Kubernetes API hoặc dịch vụ tin vào danh tính workload đó. Pod có thể chỉ định:

~~~yaml
spec:
  serviceAccountName: audit-reader
~~~

Kubernetes ServiceAccount authenticator thông thường ánh xạ credential hợp lệ thành:

~~~text
username: system:serviceaccount:<namespace>:<serviceaccount-name>
groups:
  - system:serviceaccounts
  - system:serviceaccounts:<namespace>
  - system:authenticated
~~~

**Tên ServiceAccount không phải user đăng nhập của công ty.** Một Pod có thể chạy theo ServiceAccount nhưng vẫn phục vụ HTTP requests từ nhiều users; ứng dụng phải có authentication/authorization cho những users ấy ở tầng riêng.

### 5.1. Tạo ServiceAccount không tự cấp quyền API rộng

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: identity-auth-lab
~~~

ServiceAccount này là một identity có thể dùng với RBAC. Nếu cần chỉ đọc danh sách Pod trong namespace lab, hãy tạo Role/RoleBinding rõ ràng thay vì gắn ClusterRole `cluster-admin`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-can-read-pods
  namespace: identity-auth-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là ví dụ **quyền tối thiểu trong namespace**. `RoleBinding` không trao quyền truy cập ServiceAccount token; nó nói khi identity này được xác thực, Kubernetes RBAC cho phép một số verbs lên resources đã chỉ định.

### 5.2. Token của ServiceAccount hiện đại đến từ TokenRequest/projection

Trên Kubernetes hiện đại, Pod thường nhận **projected ServiceAccount token** có hạn dùng, được kubelet lấy/gia hạn qua **TokenRequest API** và gắn vào filesystem của Pod. Token thường chứa các claims như issuer, audience, subject và thông tin binding tới đối tượng liên quan; cluster đối chiếu danh tính/hiệu lực khi dùng.

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet
    participant API as kube-apiserver
    participant S as ServiceAccount controller/authenticator
    K->>API: TokenRequest cho ServiceAccount / audience / lifetime / binding
    API->>API: Kiểm authorization và cấu hình token issuer/signing
    API-->>K: Token có thời hạn và phạm vi
    K->>P: Project token vào volume, làm mới trước khi hết hạn
    P->>API: HTTPS + Bearer token
    API->>API: Kiểm chữ ký/issuer/audience/expiry/binding
    API->>S: Nhận identity system:serviceaccount:ns:name
    API->>API: Authorization + admission nếu cần
~~~

Sơ đồ giản lược: API server/ServiceAccount admission, controller, kubelet và signer có những trách nhiệm riêng theo phiên bản. Điều quan trọng là **token projected không cần sống vô hạn và không cần tạo Secret token thủ công**.

### 5.3. Vì sao không nên dùng Secret token dài hạn kiểu cũ?

Trước đây các cluster thường tạo Secret type `kubernetes.io/service-account-token` gắn với ServiceAccount. Những **legacy long-lived tokens** có thể tồn tại lâu, khó thu hồi, dễ bị copy vào CI/CD hoặc lộ khi sao lưu Secret. Trên Kubernetes hiện đại, **không mặc định sinh Secret token cho mọi ServiceAccount** theo mô hình cũ.

Ưu tiên:

1. **Projected, bound, short-lived token** cho Pod theo audience cần thiết.
2. **TokenRequest API** khi một client được phê duyệt thực sự cần token ngắn hạn.
3. **Workload identity federation** hoặc identity của cloud/secret manager nếu Pod cần truy cập dịch vụ ngoài Kubernetes.
4. **Không** tạo legacy long-lived ServiceAccount token chỉ vì một tutorial cũ yêu cầu có Secret.

Nếu hệ thống legacy đang dùng Secret token dài hạn, cần inventory consumers, thời hạn thay thế, revoke/rotation và kế hoạch migration theo khả năng của cluster. Không xóa Secret đang phục vụ production mà chưa biết client nào dùng.

### 5.4. automountServiceAccountToken

Pod có thể vô hiệu **tự động** gắn token API:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-no-api
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

Điều này giảm khả năng token bị lộ khi process không cần gọi Kubernetes API. Nó **không làm workload không còn ServiceAccount identity** ở metadata và **không cấm** ai đó cấu hình credential từ một volume/cơ chế khác. Trường tương tự ở ServiceAccount cũng có thể kiểm soát mặc định, và **Pod-level setting có thể ghi đè ServiceAccount-level setting**.

> **Bẫy:** `automountServiceAccountToken: false` không đồng nghĩa “kubelet bị cấm mọi token projection”. Pod có thể cấu hình **explicit projected serviceAccountToken volume** khi thật sự cần token và cluster cho phép. “Tắt tự động mount” và “không cho chạy workload với identity” là hai quyết định khác nhau.

### 5.5. Explicit projected token, audience và lifetime

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: client-with-explicit-token
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: kube-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: kube-token
      projected:
        sources:
          - serviceAccountToken:
              path: api-token
              expirationSeconds: 3600
              # Bỏ audience để dùng audience mặc định dành cho Kubernetes API.
~~~

Pod khai báo token projection rõ ràng, thay vì dựa vào automatic mount. `expirationSeconds` là **thời hạn được yêu cầu**; server có thể áp các giới hạn khác. Kubelet thường tự xoay projected token trong volume; ứng dụng nên **đọc lại token khi cần** hoặc dùng client library hỗ trợ refresh thay vì giữ một bản token cũ mãi trong RAM.

Trong ví dụ, không khai báo `audience` để token dành cho **audience mặc định của API server**. Nếu ứng dụng cần token gọi **một external service** được cấu hình tin ServiceAccount issuer và một audience khác, phải ghi audience phù hợp **bên nhận**:

~~~yaml
# Trích nguồn projected serviceAccountToken cho external audience.
- serviceAccountToken:
    path: external-token
    expirationSeconds: 1800
    audience: example-external-api
~~~

Đừng dùng token `audience: example-external-api` để gọi Kubernetes API rồi kết luận API server authentication hỏng: audience mismatch nên bị từ chối nếu API server không cấu hình chấp nhận audience đó.

### 5.6. TokenRequest từ kubectl: tránh phát tán token

Khi platform cho phép, `kubectl create token` gọi TokenRequest API để lấy token tạm thời:

~~~bash
# MINH HỌA CÚ PHÁP; KHÔNG chạy khi không có nơi lưu token an toàn.
kubectl -n identity-auth-lab create token audit-reader --duration=10m
~~~

**Lệnh này in credential nhạy cảm ra stdout.** Không thực hiện trong terminal được ghi hình/log, không paste output vào chat/ticket/README và không gán token thật vào history. `--duration` là giá trị yêu cầu, không bảo đảm control plane sẽ cấp đúng thời lượng; có thể bị giới hạn theo cấu hình.

Không dùng lệnh này để “đăng nhập như nhân viên” bằng ServiceAccount dùng chung. Đối với người dùng, IdP + short-lived credentials + RBAC theo danh tính cá nhân thường có khả năng audit/offboarding tốt hơn.

### 5.7. Bound token và thu hồi quyền

TokenRequest có thể ràng buộc token với đối tượng Kubernetes như Pod/ServiceAccount hoặc object được hỗ trợ; token projected cho Pod thường có thông tin binding liên quan. Khi đối tượng bị xóa hoặc token hết hạn, nó có thể trở nên không hợp lệ theo semantics và kiểm tra của API server. **Đừng hứa xóa Pod sẽ cắt mọi token trên mọi hệ thống ngoài Kubernetes tức thời**: hệ thống ngoài có thể cache JWT/JWKS hoặc không kiểm trạng thái object để revoke.

Nếu token lộ:

- Cô lập workload, thu thập bằng chứng/audit theo quyền và chính sách.
- Đánh giá audience/expiry, quyền RBAC thực tế, các API calls đáng ngờ.
- Thu hồi/rotate các credential liên quan và vô hiệu consumer theo thiết kế.
- Giảm blast radius bằng token ngắn hạn, audience hẹp, RoleBinding tối thiểu.
- Không xóa bừa ServiceAccount/Secret nếu sẽ phá nhiều workload không liên quan; dùng runbook.

## 6. Kubelet bootstrap token và node certificates khác token người dùng

Khi thêm node vào cluster tự quản bằng kubeadm, một quy trình thường dùng **bootstrap token** để node mới bắt đầu quá trình tham gia cluster và xin client certificate. Token bootstrap không phải OIDC token nhân viên hay token ServiceAccount dành cho business application.

~~~mermaid
flowchart TD
    JOIN["kubeadm join / kubelet bootstrap"] --> BOOT["Bootstrap credential có quyền giới hạn"]
    BOOT --> CSR["Kubelet gửi CertificateSigningRequest"]
    CSR --> APPROVE["CSR signing/approval theo policy cụm"]
    APPROVE --> NODECERT["Kubelet client certificate"]
    NODECERT --> ID["Danh tính node: system:node:<name>"]
    ID --> AUTHZ["Node authorizer + NodeRestriction nếu cấu hình"]
~~~

### 6.1. Bootstrap không đồng nghĩa cấp quyền vận hành cho nhân viên

Bootstrap tokens kiểu kubeadm thường có thời hạn, được quản lý qua cơ chế `bootstrap.kubernetes.io/token` và tham gia quá trình discovery/TLS bootstrap/CSR theo RBAC được cấu hình. Không trao token join cluster cho developer chỉ để họ chạy `kubectl get pods`.

**Không in token `kubeadm join` vào tài liệu, CI logs hoặc chat**, không đặt TTL quá dài nếu không cần, và không tự chạy `kubeadm token create` trên control plane production để thử khi chưa được owner phê duyệt.

### 6.2. Kubelet client certificate

Kubelet thường xác thực với API server bằng danh tính node dạng `system:node:<nodeName>`, groups hệ thống liên quan, và có thể tự động rotate client certificate theo cơ chế cluster. Node authorizer/NodeRestriction giúp giới hạn hoạt động của node identity khi được bật đúng. Một certificate node không dùng như tài khoản admin cá nhân.

### 6.3. Kubelet server certificate không phải kubelet client certificate

Kubelet có thể cần certificate **server** cho kết nối kube-apiserver/metrics-server đến kubelet, và certificate **client** cho kết nối kubelet đến API server. Chúng có đối tượng xác minh và mục đích riêng; cấu hình CSR signing/rotation khác nhau tùy cluster và managed provider. Khi gặp lỗi TLS giữa metrics-server và kubelet, không tự kết luận OIDC của human users sai.

## 7. OIDC/IdP: tích hợp đăng nhập tổ chức với Kubernetes API

**OpenID Connect (OIDC)** là lớp xác thực dựa trên OAuth 2.0. Một IdP có thể xác thực người dùng bằng mật khẩu/MFA/device policy và cấp **ID token JWT** phù hợp để client trình diện với Kubernetes API, nếu API server có OIDC/JWT authenticator tin issuer/audience đó.

Các tổ chức có thể dùng Keycloak, Dex, hệ thống IAM/OIDC của cloud hoặc các IdPs doanh nghiệp khác. **Kubernetes không tự tạo user accounts trong IdP** và không mặc định tích hợp mọi nhà cung cấp; việc hỗ trợ phụ thuộc cluster/control plane và phương án platform.

### 7.1. Luồng đăng nhập OIDC (khái niệm)

~~~mermaid
sequenceDiagram
    participant U as Kỹ sư
    participant CLI as kubectl + login exec plugin
    participant IDP as OIDC identity provider
    participant API as kube-apiserver
    participant RBAC as Kubernetes RBAC
    U->>CLI: kubectl get pods
    CLI->>IDP: Đăng nhập theo flow được phê duyệt
    IDP-->>CLI: JWT/credential phù hợp, có expiry/audience
    CLI->>API: HTTPS + Bearer JWT
    API->>API: Verify iss / aud / exp / signature / claims
    API->>RBAC: username + groups đã ánh xạ
    RBAC-->>API: Allow / Deny
    API-->>CLI: Kết quả hoặc 401/403
~~~

**Không phải mọi lần chạy `kubectl` đều mở browser**: plugin có thể lưu cache token và refresh theo thời hạn. API server thường xác minh JWT thông qua key/issuer đã cấu hình; **không nhất thiết gọi IdP mỗi request**. IdP outage có thể ảnh hưởng đăng nhập hoặc refresh trước khi ảnh hưởng việc xác minh những token đã được cache và còn hạn, tùy kiến trúc.

### 7.2. Các thành phần phải khớp

| Thành phần | Ví dụ minh họa | Yêu cầu |
| --- | --- | --- |
| Issuer URL | `https://idp.example.test/realms/platform` | Phải khớp chính xác issuer JWT/metadata mà API server cấu hình tin |
| OIDC discovery | `.well-known/openid-configuration` | Metadata issuer, JWKS URI và endpoints theo OIDC |
| JWKS | Public signing keys của issuer | Xác minh chữ ký; rotation key phải được đồng bộ |
| Client ID / audience | `kubernetes-api` | Token `aud` phải chứa audience được chấp nhận |
| Username claim | `sub` (ưu tiên ID ổn định) hoặc email theo policy | Không cho identity collision, không dùng namespace `system:` |
| Groups claim | `groups` nếu IdP phát | Tên/format groups phải map đúng và có trust boundary |
| Prefix mapping | `idp:` hoặc tên prefix có quản trị | Tránh trùng nhóm Kubernetes hệ thống |
| RBAC bindings | Group→Role/ClusterRole được phê duyệt | Quyền ở namespace/cluster đủ nhỏ |
| Client plugin | Executable `kubectl exec` login | Nhận token hợp lệ, cache/rotate an toàn |

**Chỉ tạo group `engineering` trong IdP không cấp quyền Kubernetes** nếu API server không map groups đó hoặc chưa có RoleBinding. Ngược lại, RoleBinding tới `idp:engineering` không làm ID token sai audience được chấp nhận.

### 7.3. ID token, access token và opaque token

Một số hệ thống OIDC trả **ID token JWT** để xác nhận user identity; OAuth2 **access token** có thể là JWT hoặc chuỗi opaque, với audience/scope dành cho API khác. API server OIDC/JWT authenticator chỉ chấp nhận credential nếu **format, issuer, signature, audience và claim mapping** phù hợp cấu hình. Không tự lấy access token cấp cho cloud management API rồi đưa vào `Authorization: Bearer` của Kubernetes API với kỳ vọng tự hoạt động.

**Không xác minh JWT bằng cách decode payload rồi tin nội dung**; verification cần signature, issuer, audience, expiry và các điều kiện bổ sung. Nếu là opaque token, cần một cơ chế webhook/provider tương ứng, không thể giả định API server tự biết cách introspect.

### 7.4. Subject ổn định và nhóm quyền

Email của nhân viên có thể đổi; `sub` thường là ID ổn định do issuer quản lý trong phạm vi issuer. Khi chọn mapping username, cân nhắc:

- Dùng issuer-scoped stable subject để tránh tên trùng hoặc thay khi email đổi.
- Đặt prefix cho identity/group ở nơi có nhiều nguồn authentication.
- Nếu dùng email làm username, phải xác minh claim đáng tin và chính sách email verification của IdP.
- Không map IdP group trực tiếp tới `system:masters` hoặc nhóm hệ thống đặc quyền.
- Nhận group membership từ nguồn tin cậy, giới hạn số lượng groups trong token và xử lý user đã rời tổ chức.

Kubernetes RBAC **không tự truy vấn IdP để bổ sung nhóm** ngoài identity đã được authenticator cung cấp. Nếu user bị xóa khỏi nhóm ở IdP nhưng token cũ còn hạn, quyền dựa trên groups trong token có thể tiếp tục cho tới khi token hết hiệu lực/được thu hồi theo cơ chế hỗ trợ. Do đó token TTL, cache và offboarding phải được thiết kế đồng bộ.

## 8. Cấu hình authentication theo loại cluster: không có một YAML dùng cho mọi nơi

Kubernetes không mặc định có một cấu hình “bật IdP” chung mà một user có thể `kubectl apply` vào mọi cluster. Xác thực yêu cầu tới API server được quyết định bởi **cấu hình control plane** và các hệ thống tích hợp đã được cài, nhiều khi do cloud provider hoặc platform owner quản lý.

### 8.1. Cluster tự quản: OIDC flags truyền thống

Một phương án lịch sử và vẫn cần hiểu khi gặp cluster đang dùng là các cờ `kube-apiserver`:

~~~text
# MINH HỌA OPTIONS CHO OWNER CONTROL PLANE.
# Không chạy như shell command và không sửa production static Pod manifest.
--oidc-issuer-url=https://idp.example.test/realms/platform
--oidc-client-id=kubernetes-api
--oidc-username-claim=sub
--oidc-username-prefix=idp:
--oidc-groups-claim=groups
--oidc-groups-prefix=idp:
~~~

Ý nghĩa:

- `issuer-url` định danh issuer, cần khớp `iss`/discovery metadata.
- `client-id` xác định audience/client ID chấp nhận trong token.
- `username-claim` chỉ claim dùng làm Kubernetes username.
- `groups-claim` chọn claim nhóm nếu IdP cấp nhóm theo format controller hỗ trợ.
- `username-prefix`, `groups-prefix` tránh đụng namespace các danh tính hệ thống hoặc nguồn IdP khác.

Ví dụ nếu JWT có `sub=dev-42` và `groups=["team-a-readers"]`, mapping có thể tạo username `idp:dev-42` và group `idp:team-a-readers`. RoleBinding cần tham chiếu **đúng chuỗi sau mapping**, không phải tên group không có prefix.

Các tùy chọn khác có thể cần như CA trust riêng (`--oidc-ca-file`) và rule yêu cầu claim; danh sách cờ, deprecated options và support phụ thuộc phiên bản. **Không thay cấu hình kube-apiserver production để kiểm tra một token lỗi**, nhất là trên cluster HA có nhiều control-plane replicas.

### 8.2. Cluster tự quản: structured AuthenticationConfiguration

Trên các phiên bản Kubernetes có hỗ trợ structured authentication configuration, API server có thể được trỏ tới file cấu hình các JWT authenticators qua `--authentication-config`. Ví dụ **cấu trúc khái niệm**, cần đối chiếu schema/API version và feature support trước khi áp dụng:

~~~yaml
# FILE DÀNH CHO KUBE-APISERVER TRÊN CLUSTER TỰ QUẢN.
# KHÔNG phải Kubernetes namespaced resource để kubectl apply.
apiVersion: apiserver.config.k8s.io/v1
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://idp.example.test/realms/platform
      audiences:
        - kubernetes-api
    claimMappings:
      username:
        claim: sub
        prefix: "idp:"
      groups:
        claim: groups
        prefix: "idp:"
~~~

Các phiên bản hỗ trợ còn có các rule kiểm tra claim/user bằng CEL và lựa chọn khác như certificate authority/discovery settings. Trường `claimMappings` là một phần **policy biến JWT claims thành Kubernetes user.Info**, không phải RoleBinding. Nếu nhóm được map thành `idp:team-a-readers`, RBAC phải đánh giá group ấy; những groups không được IdP cung cấp sẽ không tự xuất hiện.

**Chú ý vận hành:**

- File này cần được API server process đọc theo cách deployment quản trị; **không** phải ConfigMap tự động có tác dụng chỉ vì tạo trong namespace.
- Kiểm tra Kubernetes version và API version được hỗ trợ; **không copy nguyên văn YAML minh họa** vào production.
- Trên các phiên bản dùng `--authentication-config`, không giả định có thể bật đồng thời với bộ `--oidc-*` cũ; các tổ hợp cấu hình không hợp lệ có thể khiến API server **không khởi động**.
- Khi thay đổi cấu hình authentication, cần kế hoạch HA, rollback, giám sát API server health và **một phương án break-glass được quản trị** để tránh tự khóa quyền quản trị cluster.
- Thay đổi mapping username/groups có thể khiến RoleBindings hiện có không còn khớp; kiểm tra policy trước rollout.

### 8.3. Webhook token authentication

Một số cluster dùng **authentication webhook**: kube-apiserver chuyển thông tin token theo giao thức `TokenReview` đến hệ thống authentication tin cậy, nhận kết quả username/groups/extra rồi tiếp tục authorization. Cơ chế này hữu ích khi token không được xử lý trực tiếp bởi JWT authenticator hoặc cần tích hợp identity platform đặc thù.

Điểm cần quản lý:

- TLS/CA và auth của kết nối API server ↔ webhook.
- Availability, timeout, cache TTL và failure handling.
- Không ghi bearer token vào webhook logs.
- Không để webhook tạo identity hoặc groups có quyền hệ thống cực cao từ dữ liệu client không được xác minh.
- Khả năng kiểm thử/rollback khi hệ thống webhook hoặc IdP bị lỗi.

`TokenReview` là API dùng để kiểm chứng token trong những tích hợp phù hợp; không phải một lệnh tự động cấp token hoặc cấp RBAC. Không dùng TokenReview để debug bằng cách paste production token vào tài liệu hoặc gửi cho công cụ không được tin cậy.

### 8.4. Authenticating proxy và request headers

Kube-apiserver có thể tin một **authenticating proxy** được cấu hình bằng request-header authentication. Proxy đã xác thực caller rồi truyền thông tin username/groups qua headers được chỉ định.

Ranh giới bảo mật cực kỳ quan trọng: API server chỉ được tin **proxy đã được xác thực bằng certificate/cấu hình trust**; không bao giờ tin header `X-Remote-User` do mọi client Internet gửi tới. Cần xem CA dành cho front-proxy, giới hạn certificate names được tin và chặn bypass trực tiếp đến API server theo mô hình tổ chức.

**Không nhầm `X-Forwarded-User` của HTTP application Ingress với Kubernetes request-header authentication.** Một header do người dùng tự gắn không tự biến người đó thành Kubernetes user.

### 8.5. Managed Kubernetes: cloud IAM, SSO và identity broker

Với managed Kubernetes, provider có thể giữ quyền cấu hình `kube-apiserver`, authentication endpoint hoặc credential admission, và cung cấp **IAM/SSO provider integration**, access entries/group mappings hoặc login plugins theo sản phẩm. Người vận hành namespace có thể không được phép sửa `--oidc-issuer-url` hoặc truy cập CA/private keys của control plane.

~~~text
Người dùng
  → Đăng nhập cloud IAM / organization SSO
  → Cloud CLI/exec plugin lấy credential ngắn hạn
  → kube-apiserver/provider authentication integration
  → Kubernetes user/groups
  → RBAC / provider access management
  → API result
~~~

**Không suy từ tên sản phẩm rằng mọi cluster do provider ấy quản lý có cùng mode authentication.** Các dịch vụ managed có phiên bản, access mode, IAM plugin và khả năng OIDC riêng; đọc tài liệu cluster/provider cụ thể, danh sách group mappings, RBAC bindings và quyền của operator.

Nếu platform yêu cầu thao tác qua IAM, **không tự thay đổi kube-apiserver static Pod manifests** để bật OIDC giống tutorial kubeadm. Những manifests có thể không tồn tại hoặc không phải nguồn quản lý cluster.

## 9. RBAC sau authentication: group mapping và quyền tối thiểu

Giả sử IdP đã cấp token hợp lệ và API server nhận:

~~~text
username: idp:dev-42
groups:   idp:team-a-readers, system:authenticated
~~~

Để nhóm đọc danh sách Pod ở namespace `team-a`, namespace owner có thể tạo:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-a-pod-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-idp-team-a-pod-readers
  namespace: team-a
subjects:
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: team-a-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Ví dụ này **không tạo namespace `team-a`**, không cấu hình IdP và không tự cấp được quyền khi không có mapping group tương ứng. Không apply vào namespace production nếu chưa được chủ nhóm/cluster RBAC phê duyệt.

### 9.1. Authentication OK, RBAC deny là trạng thái hợp lệ

Ví dụ:

~~~text
User "idp:dev-42" cannot list resource "secrets"
in API group "" in the namespace "team-a"
~~~

Điều này thường là **`403 Forbidden`**, nghĩa là user identity đã được xác thực nhưng **không được cấp quyền list Secrets**. Cách giải quyết đúng là hỏi resource/verb có thật sự cần không; nếu cần, xin least-privilege Role/RoleBinding qua quy trình. **Không sửa OIDC issuer hoặc đổi user sang admin certificate** khi lỗi chỉ nằm ở authorization.

### 9.2. Phân biệt user, group và ServiceAccount subjects

~~~yaml
# Trích subjects khác nhau của RoleBinding; KHÔNG áp dụng độc lập.
subjects:
  - kind: User
    name: idp:dev-42
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
~~~

User/group names đến từ authenticator; ServiceAccount là API resource namespaced. Không tạo cả ba subjects trong một RoleBinding nếu không có lý do rõ: ví dụ chỉ để minh họa **ba kiểu đối tượng RBAC có thể tham chiếu**.

### 9.3. Kiểm tra quyền hiện tại mà không thu thập token

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
~~~

Các lệnh `can-i` hỏi API server liệu **identity hiện tại** có được phép hành động hay không; không yêu cầu in token. `whoami` cung cấp danh tính theo khả năng API server/phiên bản và quyền truy cập. Những kết quả này có thể chịu ảnh hưởng các authorization modes khác RBAC nếu cluster bật chúng, nên xem policy tổng thể thay vì chỉ một RoleBinding.

### 9.4. Không impersonate nếu không được phép

Kubernetes hỗ trợ impersonation khi caller có quyền `impersonate` tương ứng:

~~~bash
# CHỈ DÀNH CHO NGƯỜI ĐƯỢC CẤP QUYỀN IMPERSONATE;
# đây là truy vấn kiểm tra, không phải cách lấy token ServiceAccount.
kubectl auth can-i list pods -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader
~~~

Người dùng thông thường có thể bị từ chối trước khi đánh giá quyền target identity vì không có quyền impersonate. **Không xin quyền impersonate trên `system:masters` hoặc toàn bộ users chỉ để debug**; điều này có thể trở thành đường leo thang đặc quyền.

### 9.5. Cảnh báo group collisions

Nếu mapping IdP cho phép người dùng tự sửa `groups` thành `system:masters`, khi API server tin claims ấy có thể tạo **privilege escalation nghiêm trọng**. Vì vậy:

- Áp **username/group prefix** rõ ràng, tránh namespace `system:`.
- Dùng issuer đáng tin và kiểm signature/audience/claims.
- Chỉ tin group claim khi được hệ thống IAM quản trị, không là claim tùy ý client tự set.
- Review RoleBindings/ClusterRoleBindings có subject là nhóm quá rộng.
- Chặn cấp quyền `bind`/`escalate` hoặc impersonate ngoài vai trò quản trị đã được phê duyệt.

## 10. Phân biệt ServiceAccount token, OIDC JWT và các thông tin định danh khác

| Tiêu chí | X.509 client cert | ServiceAccount projected token | OIDC/IdP JWT cho human user | Bootstrap token |
| --- | --- | --- | --- | --- |
| Dành cho | Người/ứng dụng có cert, node tùy mục đích | Pod/workload identity | Người dùng tổ chức/CLI đăng nhập SSO | Node tham gia cluster/CSR bootstrap |
| Issuer/trust | Client CA mà API server tin | Kubernetes ServiceAccount token issuer/signing keys | IdP issuer/JWKS hoặc platform integration | Bootstrap authentication configuration |
| Danh tính | CN=username, O=groups | `system:serviceaccount:ns:name` | Subject/username/groups theo mapping | Bootstrap identity/groups giới hạn |
| Credential | Chứng chỉ + private key | Signed bearer JWT được project/rotate | Signed JWT/credential ngắn hạn | Bootstrap credential, không dùng lâu dài |
| Thời hạn | X.509 NotBefore/NotAfter | TokenRequest expiry/binding | JWT exp + client refresh | TTL và lifecycle bootstrap |
| Thu hồi | PKI/trust/expiry/rotation; không luôn tức thời | Token expiry/binding và đối tượng liên quan | Token expiry/revocation theo IdP/integration | Xóa/expire bootstrap credential theo owner |
| RBAC | Theo username/groups đã auth | Theo ServiceAccount/RoleBinding | Theo mapped user/groups/RoleBinding hoặc provider permissions | Quyền bootstrap tối thiểu |
| Nguy cơ khi lộ | Private key có thể bị tái sử dụng lâu | Bearer token dùng được cho tới khi invalid | Bearer JWT bị tái sử dụng khi còn hiệu lực | Kẻ lạ có thể thử join/CSR theo permissions |
| Khuyến nghị | Short-lived/managed PKI, không dùng cert admin chung | Projected token, audience phù hợp, automount tối thiểu | SSO/MFA, exp ngắn, prefix + least privilege | Rotate/expire, chỉ dùng bootstrap có kiểm soát |

### 10.1. ServiceAccount issuer ≠ nhà cung cấp đăng nhập nhân viên

Kubernetes có thể công bố thông tin public signing keys/issuer discovery cho ServiceAccount tokens để một hệ thống ngoài xác minh workload identity theo mô hình federation được hỗ trợ. Nhưng **ServiceAccount issuer của cluster** là nguồn cho **workloads**, không có nghĩa đã cấu hình **OIDC SSO cho nhân viên**.

Nếu một external service tin token có issuer Kubernetes và audience của chính nó, nó vẫn cần kiểm tra claims/expiry/binding theo giải pháp; không chỉ decode JWT rồi coi đó là Kubernetes authorization. RBAC là policy của Kubernetes API server, **không tự cấp quyền trên cloud database hoặc SaaS API**.

### 10.2. Cloud workload identity federation

Nhiều nền tảng cho phép Pod sử dụng ServiceAccount/projected token để trao đổi lấy **credential ngắn hạn của cloud API** bằng workload identity federation. Khi đó:

~~~text
Pod → projected token với audience cụ thể
    → cloud identity federation/exchange
    → cloud credential ngắn hạn
    → object store/database/cloud API
~~~

Quan hệ trust phải ràng buộc **issuer, audience và ServiceAccount namespace/name/subject** theo provider. Chỉ có `serviceAccountName` không tự cho quyền cloud, và `RoleBinding` Kubernetes không thay cloud IAM roles. Cần lưu ý hai lớp quyền: **Kubernetes RBAC** cho Kubernetes API và **cloud IAM/application policy** cho dịch vụ đích.

### 10.3. Không dùng cùng token cho mọi API

Một token cấp cho Kubernetes API có audience dành cho API server; mang sang external service có thể bị từ chối vì `aud` khác. Đây là một **biện pháp chống dùng sai đích**, không phải lỗi. Nếu muốn một Pod gọi hai dịch vụ, thiết kế credential với audience phù hợp **từng bên** thay vì tắt audience validation.

## 11. Credential lifecycle: cấp phát, refresh, rotation và offboarding

### 11.1. Nhân viên mới

~~~text
1. IAM/HR cấp danh tính tổ chức, MFA/device policy
2. Gán group theo team/project, thời hạn quyền
3. Login plugin nhận credential từ IdP qua flow được phê duyệt
4. API server xác minh issuer/audience/signature/claims
5. RoleBinding/ClusterRoleBinding cho quyền tối thiểu
6. kubectl auth whoami và can-i để xác minh
7. Audit theo username/group, không dùng shared admin kubeconfig
~~~

Không gửi file kubeconfig chứa **client private key hoặc bearer token dùng chung** cho cả nhóm. Nếu hệ thống cần một access workflow đặc biệt, hãy dùng SSO/exec plugin và cấp quyền theo từng danh tính có thể thu hồi/điều tra.

### 11.2. Chuyển nhóm hoặc nghỉ việc

Đổi group membership trong IdP/permission mapping, thu hồi session/refresh credentials theo policy, kiểm RoleBindings còn cấp quyền qua group cũ không, giám sát các JWT còn hạn và audit accesses. Do token bearer/JWT có thể được xác minh ngoại tuyến cho đến expiry, **IdP logout hoặc đổi mật khẩu không bảo đảm mọi token cũ bị từ chối ngay trên mọi API server**; cần TTL ngắn, cơ chế revoke nếu có và quy trình xử lý khẩn.

### 11.3. ServiceAccount rotation

Project token tự được kubelet quản lý theo hạn dùng; workload phải xử lý refresh. Nếu app copy token một lần khi startup và giữ suốt nhiều ngày, nó có thể gặp `401 Unauthorized` khi token cũ hết hạn dù file được kubelet cập nhật. Ưu tiên Kubernetes client libraries hoặc cơ chế đọc lại token từ projected volume khi kết nối/request được refresh.

Nếu credential cũ là static Secret token, cần migrate từng consumer, kiểm soát sự gián đoạn và revoke dần; không giả định chỉ xóa Pod là đã làm mọi bản sao token vô hiệu.

### 11.4. PKI/certificate rotation

Chuẩn bị inventory certificate và expiry, CA chain, SANs, certificate signer, Kubernetes API/control-plane HA topology, kubelet client/server certificates, etcd/front-proxy certificates và người sở hữu trust store. Trên cluster kubeadm có công cụ quản trị certificate tương ứng, nhưng **không chạy lệnh renew/rotate/reset control plane** chỉ vì bài lab cần một chứng chỉ.

Một thay đổi CA trust có thể khiến toàn bộ kubeconfigs/kubelets/addons không kết nối được. Cần kế hoạch rollover đồng thời các bên **cấp cert** và **tin cert**, maintenance window, backup an toàn và rollback.

### 11.5. Bảo vệ secret material

| Tài sản | Bảo vệ tối thiểu |
| --- | --- |
| X.509 client private key | Permission file hạn chế, storage được mã hóa, rotation, không commit |
| Client certificate | Quan sát expiry/SAN, gắn owner và trust policy |
| Bearer JWT/SA token | Thời hạn ngắn, audience hẹp, không log/copy vào artifact |
| OIDC refresh token | Plugin cache bảo vệ, endpoint/token revocation policy |
| ServiceAccount signing key | Chỉ platform/control-plane owner, không phân phối cho tenants |
| TLS CA trust bundle | Integrity và quy trình update/rollback |
| Kubeconfig `exec` plugin | Chỉ tin executable, update/provenance kiểm tra |
| IdP group mappings | IAM ownership, prefixes, least-privilege review |

Đừng coi **base64** là mã hóa. Token JWT payload/cert metadata có thể đọc được; chỉ giữ ít dữ liệu nhạy cảm trong claims và không lưu bất kỳ credential thật nào vào logs/docs.

## 12. Lab an toàn: ServiceAccount, projected token và RBAC trong một namespace

Mục tiêu của lab:

1. Tạo namespace riêng với một ServiceAccount `audit-reader`.
2. Cấp đúng `get/list pods` **trong namespace đó**, không cấp cluster-admin hay quyền đọc Secrets.
3. Chạy một Pod **không có token tự động**, để thấy có thể vô hiệu automount.
4. Chạy Pod khác **tự khai báo projected ServiceAccount token** có thời hạn, kiểm tra **file tồn tại mà không in nội dung**.
5. Tùy quyền admin, kiểm thử authorization qua `kubectl auth can-i --as` với impersonation được cho phép, **không cần lấy token**.
6. Xóa toàn bộ lab khi hoàn thành.

**Điều kiện:** cluster thử nghiệm, `kubectl` đăng nhập bằng user đã được cấp quyền tạo Namespace/ServiceAccount/Role/RoleBinding/Pod và thực hiện `pods/exec` trong namespace lab. Cluster có thể có admission policy/Pod Security/ResourceQuota riêng; nếu thiếu quyền, hãy dùng namespace lab được platform chuẩn bị hoặc bỏ qua phần đó. **Không nâng quyền để vượt qua chính sách tổ chức.**

### 12.1. Kiểm tra context và quyền hiện tại

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl auth can-i create serviceaccounts --namespace=identity-auth-lab
kubectl auth can-i create roles --namespace=identity-auth-lab
kubectl auth can-i create rolebindings --namespace=identity-auth-lab
kubectl auth can-i create pods --namespace=identity-auth-lab
~~~

`can-i` kiểm quyền **caller hiện tại**; câu trả lời có thể `no` vì namespace chưa tồn tại hoặc do scope cụm. Nếu không được phép tạo Namespace, nhờ platform cấp namespace riêng theo quy trình. Không dùng `--as=system:masters` hoặc admin kubeconfig chia sẻ để vượt hạn chế.

Tạo namespace nếu được phê duyệt:

~~~bash
kubectl create namespace identity-auth-lab
kubectl get namespace identity-auth-lab
~~~

**Nếu namespace đã tồn tại và không do bạn sở hữu, không ghi đè hoặc xóa nó.** Dùng tên mới đã được duyệt và thay đồng nhất tên namespace trong các manifest bên dưới.

### 12.2. Manifest ServiceAccount, Role, RoleBinding và hai Pods

Lưu thành `identity-auth-lab.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: identity-auth-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-can-read-pods
  namespace: identity-auth-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: no-auto-token
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: explicit-projector
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: projected-api-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: projected-api-token
      projected:
        sources:
          - serviceAccountToken:
              path: api-token
              expirationSeconds: 3600
              # Không khai báo audience: dùng audience mặc định của API server.
~~~

Trong ví dụ:

- `audit-reader` bị đặt `automountServiceAccountToken: false` ở ServiceAccount level, và cả hai Pods cũng explicit tắt automatic mount.
- `no-auto-token` không khai báo projected volume, nên **không nên có file token API tự động**.
- `explicit-projector` vẫn có **một projected token tự yêu cầu** ở path `/var/run/secrets/tokens/api-token`. Tắt automatic mount không cấm khai báo nguồn token projection một cách tường minh.
- Quyền `get/list pods` thuộc **RoleBinding**, không đến từ việc có file token.
- Token được project có hạn sử dụng, và kubelet có trách nhiệm hỗ trợ refresh theo semantics; **không cần/không nên cat file token ra terminal**.

Áp dụng:

~~~bash
kubectl apply -f identity-auth-lab.yaml
kubectl -n identity-auth-lab get serviceaccounts,roles,rolebindings,pods
kubectl -n identity-auth-lab wait \
  --for=condition=Ready pod/no-auto-token --timeout=180s
kubectl -n identity-auth-lab wait \
  --for=condition=Ready pod/explicit-projector --timeout=180s
~~~

Nếu Pod không Ready do image registry, scheduling hoặc admission, đọc `kubectl describe pod` và điều chỉnh image/security settings theo quy trình platform. Không chỉnh quyền ServiceAccount hay dùng privileged Pod chỉ để bypass chính sách.

### 12.3. Kiểm tra token tồn tại mà không tiết lộ credential

**Không dùng `cat /var/run/secrets/tokens/api-token`.** Kiểm thử chỉ trả lời “có file chứa dữ liệu hay không”:

~~~bash
kubectl -n identity-auth-lab exec explicit-projector -- \
  sh -c 'if test -s /var/run/secrets/tokens/api-token; then echo "projected token present"; else echo "projected token missing"; fi'

kubectl -n identity-auth-lab exec no-auto-token -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "unexpected automatic token"; else echo "automatic token absent"; fi'
~~~

Kỳ vọng có `projected token present` với Pod explicit và `automatic token absent` ở Pod no-auto-token. Không có JWT thực nào được in ra. Nếu một admission webhook/sidecar thêm volume khác hoặc platform token projection bị lỗi, kết quả có thể khác; xem `spec.volumes`, Pod Events và CSI/kubelet configuration theo quyền quan sát được cấp.

### 12.4. Kiểm tra identity hiện tại khác ServiceAccount của Pod

~~~bash
# Danh tính và quyền của KUBECTL USER hiện tại, không phải Pod ServiceAccount:
kubectl auth whoami
kubectl auth can-i list pods -n identity-auth-lab

# Xem trạng thái và cấu hình RBAC của ServiceAccount:
kubectl -n identity-auth-lab get serviceaccount audit-reader -o yaml
kubectl -n identity-auth-lab get role pod-reader -o yaml
kubectl -n identity-auth-lab get rolebinding audit-reader-can-read-pods -o yaml
~~~

`kubectl auth whoami` xác nhận **credential của người chạy kubectl**, không “chuyển sang” Pod service account chỉ vì Pod đã được tạo. ServiceAccount cùng RBAC RoleBinding có thể cấp `list pods`, nhưng caller hiện tại có quyền khác.

### 12.5. Tùy chọn: can-i dưới danh tính ServiceAccount với quyền impersonate hợp lệ

Nếu một platform administrator **đã có quyền impersonate** và được phép thực hiện negative authorization test trong namespace lab:

~~~bash
# Không dùng/không xin quyền impersonate chỉ để chạy lab.
kubectl auth can-i list pods -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader

kubectl auth can-i list secrets -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader
~~~

Với các RoleBindings đúng như manifest lab và **không có grants khác**, kết quả kỳ vọng là `yes` cho `list pods` và `no` cho `list secrets`. Tuy nhiên, nếu cluster có ClusterRoleBindings hoặc authorization modes cấp thêm quyền cho nhóm `system:serviceaccounts`/anonymous, kết quả có thể khác. Nếu chính caller **không có quyền impersonate**, API server có thể từ chối mà không kiểm quyền của target identity. Đây là **tính năng bảo vệ**, không phải lỗi ServiceAccount.

### 12.6. Tách authentication với authorization khi thu hồi RoleBinding

Nếu muốn quan sát thay đổi **authorization** trong namespace lab mà **không cần in token**, có thể xóa RoleBinding test:

~~~bash
kubectl -n identity-auth-lab delete rolebinding audit-reader-can-read-pods
kubectl -n identity-auth-lab get serviceaccount audit-reader
kubectl -n identity-auth-lab get pod explicit-projector -o wide
~~~

Pod và ServiceAccount có thể vẫn còn, projected token file có thể vẫn tồn tại; nhưng quyền `get/list pods` từ RoleBinding này đã bị thu hồi. Nếu thực hiện kiểm thử `can-i --as` hợp lệ, kết quả có thể chuyển `no` sau khi authorization state hội tụ, miễn không có grant khác.

**Bài học:** thu hồi quyền bằng RBAC **khác** thu hồi/rotate token. Người gọi có thể vẫn authenticated nhưng bị Forbidden cho action này. Nếu cần tiếp tục demo, apply lại manifest có kiểm soát:

~~~bash
kubectl apply -f identity-auth-lab.yaml
~~~

### 12.7. Dọn lab

Chỉ khi chắc chắn namespace dành riêng cho bài học, không có workloads hoặc data của người khác:

~~~bash
kubectl delete namespace identity-auth-lab
~~~

Lệnh này xóa ServiceAccount, Role, RoleBinding và hai Pods lab; kubelet sẽ ngừng phục vụ projected token cho các Pods bị xóa theo lifecycle. **Không dùng xóa namespace như một cam kết vô hiệu mọi JWT đã bị copy vào hệ thống ngoài**; token expiry, audience, validation và cache của bên nhận vẫn có thể tác động.

## 13. Chẩn đoán theo lớp: TLS, authentication, authorization và admission

### 13.1. Runbook đọc-only trước khi thay quyền

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth whoami
kubectl auth can-i get pods -n <NAMESPACE>
kubectl auth can-i list pods -n <NAMESPACE>
~~~

Sau đó phân nhánh:

~~~text
1. Client có kết nối được HTTPS API server không?
    Không → DNS, routing, firewall, proxy, TLS handshake
    Có
    ↓
2. Server certificate đúng CA/SAN/expiry không?
    Không → sửa trust chain/cert thông qua PKI owner
    Có
    ↓
3. Credential client được API server authenticate không?
    Không → 401: client cert, token, JWT issuer/audience/expiry/signature,
             kubeconfig exec plugin hoặc provider identity
    Có
    ↓
4. Caller có authorization cho resource/verb/namespace không?
    Không → 403: RBAC/authorizer, group mapping, impersonation
    Có
    ↓
5. Admission/quota/policy có từ chối object không?
    Có → validation/admission webhook, Pod Security, ResourceQuota
    Không
    ↓
6. API operation được chấp nhận; workload còn phải reconcile/schedule/Ready.
~~~

**Không đưa token thật vào câu lệnh debug hoặc log.** Mọi kiểm chứng JWT thực phải thực hiện bằng tooling/IdP/platform đã được duyệt, tránh upload credential vào dịch vụ web ngoài tổ chức.

### 13.2. Bảng lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | CA kubeconfig không tin API server hoặc server đổi chain | server URL, CA path/data, PKI owner, certificate chain |
| `x509: certificate is valid for X, not Y` | Server cert SAN không khớp URL/IP | kubeconfig cluster.server, certificate SAN, LB endpoint |
| `certificate has expired or is not yet valid` | Client hoặc server cert hết hạn, clock skew | phân biệt phía client/server, expiry, system time |
| `You must be logged in to the server` | Authentication không thành công | kubeconfig credential, token issuer/audience/expiry, plugin |
| `401 Unauthorized` với token SA | Token hết hạn, wrong audience, SA/Pod binding không còn hợp lệ | projected volume config, TokenRequest lifetime, serviceAccountName |
| `401 Unauthorized` với OIDC | Issuer/audience/signature/claim mapping không khớp | IdP metadata, control-plane config, JWT validation logs đã redact |
| OIDC JWT có `kid` mới nhưng API từ chối | Signing key rotation/JWKS cache/discovery problem | IdP JWKS health, API server auth logs, rollout policy |
| `403 Forbidden: cannot list pods` | Authn OK nhưng thiếu RBAC verb/resource/namespace | `kubectl auth whoami` + `can-i`, RoleBindings |
| User có group IdP nhưng RBAC không match | Username/group prefix, claim name, group mapping không khớp | AuthenticationConfiguration/flags và RoleBinding subjects |
| Pod không có mounted token | `automountServiceAccountToken:false`, no projection, admission policy | PodSpec/ServiceAccountSpec, Pod volumes |
| Pod có projected token nhưng gọi API 401 | Wrong audience, expiry, app giữ token cũ, wrong issuer | Token projection, app refresh, server token config |
| `kubectl exec plugin: executable not found` | CLI chưa có plugin hoặc kubeconfig path sai | kubeconfig user.exec, installed plugin, platform setup |
| Login browser thành công nhưng `kubectl` bị 401 | IdP session thành công nhưng token không dành cho K8s API | token audience/issuer, exec plugin output, provider policy |
| Login có thể gọi get pods nhưng không get secrets | RBAC least privilege đang hoạt động | `can-i` và Role/RoleBinding |
| Lỗi `impersonate users` khi chạy `--as` | Caller không có quyền impersonate | RBAC impersonate permissions, dùng user thật |
| Auth webhook unavailable | Webhook endpoint/TLS/timeout/cache lỗi | platform/controller events/logs theo quyền |
| Managed cluster cloud CLI credential expired | IAM SSO session/token cache hết hạn | provider login/plugin hướng dẫn chính thức |
| Kubelet không join được cluster | Bootstrap token hết hạn, discovery/CSR approval/TLS lỗi | node bootstrap/CSR events theo owner |
| Request bị admission webhook deny | Authn/RBAC có thể OK; policy admission từ chối | thông báo webhook/quota/Pod Security |
| `connect: connection refused` hoặc timeout | API server/LB/firewall/network, không nhất thiết JWT | API endpoint, DNS, route, LB/control-plane health |
| Token bị copy vào CI log | Credential exposure | Incident response/rotation/audit, không chỉ sửa RBAC |

### 13.3. Khi nào dùng `kubectl auth whoami`?

Khi nghi ngờ kubeconfig plugin đang cung cấp danh tính khác dự kiến (đặc biệt với nhiều contexts, nhiều IdPs hoặc cloud credential cache). So sánh username/groups mà API server nhìn thấy với subject của RoleBinding. Nếu lệnh này không được hỗ trợ/được phép theo cluster API, không cần lấy token để decode bằng tay trên trang web ngoài; nhờ admin xem authentication/audit logs đã được redact.

### 13.4. Điều tra 401 OIDC mà không paste token

Kiểm tra theo thứ tự:

1. Đang dùng **đúng cluster context** và đúng login plugin/profile của IdP?
2. IdP issuer URL có khớp control-plane configuration và metadata `iss` không?
3. Token audience có đúng Kubernetes API/client ID được cấu hình không?
4. Token có còn hạn `exp`, hợp lệ theo `nbf` và clock không lệch?
5. JWT header/signature algorithm và `kid` có key tương ứng trong JWKS không?
6. Username/groups claim mappings và validation rules có hợp lệ không?
7. API server có fetch/refresh issuer discovery/JWKS qua đúng trust CA/network không?
8. Authentication provider/cache/webhook có khỏe không?

Chỉ sau khi token đã authenticated mới chuyển sang kiểm RBAC. **Không mở rộng RoleBinding để xử lý lỗi JWT issuer hoặc signature**.

### 13.5. Điều tra 403 sau khi token đã được nhận

Kiểm tra:

~~~bash
kubectl auth whoami
kubectl auth can-i list pods -n <NAMESPACE>
kubectl -n <NAMESPACE> get roles,rolebindings
~~~

Nếu có quyền read-only phù hợp, xem `ClusterRoleBindings` cấp quyền cho nhóm dùng chung. So sánh từng thành phần **verb, resource, API group, namespace, subresource**; ví dụ `pods/exec` khác `pods`. Với impersonation audit, cũng kiểm tra caller có quyền impersonate phù hợp.

Một Role cho `get/list pods` **không** cho `get secrets`, `create deployments`, `pods/exec` hoặc `create serviceaccounts/token`. Không suy rằng mọi thao tác “liên quan Pod” đều thuộc một RBAC verb.

### 13.6. Phân biệt API audit logs với application logs

Kubernetes audit logs có thể ghi user, groups, verb, resource, response status; cấu hình audit policy/retention phụ thuộc cluster. Chúng giúp xác định liệu API server đã thấy `system:serviceaccount:...`, `idp:...` hay client cert user nào.

Không bật logging toàn bộ headers/body ở production để “tìm token”; điều đó có thể làm lộ credential và dữ liệu nhạy cảm. Access logs của API application phía sau Gateway **không tự là Kubernetes audit logs** và không nhất thiết dùng cùng user identity.

## 14. Case study: nhân viên đăng nhập SSO thành công nhưng `kubectl` vẫn Unauthorized

**Bối cảnh:** nhân viên mới đăng nhập IdP qua browser, MFA đã thành công. Kubeconfig chạy exec plugin và gửi credential tới Kubernetes API. API server trả:

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

**Bằng chứng đã xác nhận:**

~~~text
IdP issuer: https://idp.example.test/realms/platform
API server JWT audience: kubernetes-api
Credential mà plugin gửi:
  token type: JWT (đã xác minh bằng công cụ nội bộ)
  aud: browser-portal
  iss: https://idp.example.test/realms/platform
  exp: còn hạn
~~~

Đây là thông tin **giả lập**, không chứa token thật. Lỗi chủ yếu nằm ở **audience**: token dành cho `browser-portal`, không phải `kubernetes-api`.

### Phân tích từng lớp

1. Browser login/MFA thành công không bảo đảm CLI nhận token có audience mà Kubernetes tin.
2. Issuer và expiry có vẻ đúng nhưng API server còn phải kiểm `aud` và signature.
3. Token không được authenticate nên **RoleBinding vẫn chưa được đánh giá**.
4. Cách sửa đúng: điều chỉnh IdP OAuth/OIDC client/plugin flow theo platform owner để nhận credential dành cho Kubernetes API, không sửa token JSON hoặc tắt audience verification.
5. Sau khi xác thực thành công, dùng `kubectl auth whoami`/`can-i` xác nhận group mapping và quyền.

**Không làm:** cấp ClusterRoleBinding `cluster-admin` cho user hoặc sửa `--oidc-client-id` sang audience của web portal chỉ để token hiện tại “chạy được”. Cả hai đều mở rộng trust boundary ngoài ý định.

## 15. Case study: Pod có token hợp lệ nhưng thiếu quyền đọc ConfigMap

**Bối cảnh:** Deployment trong namespace `orders` dùng ServiceAccount `orders-reader` với projected token còn hạn. Ứng dụng gọi Kubernetes API để đọc ConfigMap `orders-settings` và nhận `403 Forbidden`.

~~~text
User "system:serviceaccount:orders:orders-reader"
cannot get resource "configmaps"
in API group "" in the namespace "orders"
~~~

### Phân tích

- Token đã được **authentication** đủ để API server biết đúng ServiceAccount username.
- Không có RBAC `get configmaps` hợp lệ cho subject này, nên **authorization** từ chối.
- Không cần đổi certificate, ServiceAccount issuer, OIDC settings hay TokenRequest lifetime.

Nếu ứng dụng thật sự cần đọc đúng ConfigMap đó, một Role có thể hạn chế vào tên object:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-settings
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-reader-config-access
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-reader
    namespace: orders
roleRef:
  kind: Role
  name: read-orders-settings
  apiGroup: rbac.authorization.k8s.io
~~~

Ví dụ chỉ mang tính định hướng, **không apply vào namespace orders production nếu chưa qua review**. `resourceNames` kết hợp `get` phù hợp mục tiêu đọc một object; không tự suy nó bảo vệ mọi list/watch operations theo cùng cách. Nếu app chỉ cần **nội dung ConfigMap** và không cần tự gọi Kubernetes API, cân nhắc mount ConfigMap qua volume hoặc inject environment theo thiết kế thay vì cấp Pod token với quyền API.

**Bài học:** giảm nhu cầu gọi Kubernetes API thường là cách giảm rủi ro hiệu quả hơn việc phát thêm quyền.

## 16. Case study: kubeconfig exec plugin không đáng tin

**Bối cảnh:** một đồng nghiệp gửi “kubeconfig production đã cấu hình sẵn”, có mục:

~~~yaml
users:
  - name: company-user
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: ./helper-from-unknown-source
        interactiveMode: IfAvailable
~~~

Nếu mở file và chạy `kubectl`, client có thể cố thực thi `./helper-from-unknown-source` để lấy credential. Đây là **mã được chạy trên máy người nhận**, không chỉ là chuỗi cấu hình kết nối. Trên máy có cloud credentials, browser SSO cache hoặc private keys, một executable không đáng tin có thể gây hậu quả nghiêm trọng.

### Quy trình đúng

1. Kiểm tra nguồn phát kubeconfig và quyền được phép dùng; tuyệt đối không chạy plugin lạ.
2. Xác minh đường dẫn/chữ ký/version của login plugin đã được platform phê duyệt.
3. Không copy client-key-data/token từ kubeconfig dùng chung nếu có lựa chọn SSO.
4. Đăng nhập bằng identity cá nhân và `kubectl auth whoami` để xác nhận.
5. Khi nghi ngờ đã chạy mã không tin cậy, báo security owner và xoay các credential có thể bị truy cập theo incident response.

**Bài học:** kubeconfig là một **cấu hình có khả năng kích hoạt thực thi lệnh cục bộ**, nên quy trình phân phối và review phải được coi là một phần của supply-chain security.

## 17. Case study: nhóm OIDC vô tình trùng nhóm hệ thống

**Bối cảnh:** nhóm platform thử tích hợp một IdP. OIDC authenticator lấy claim `groups` trực tiếp, không đặt prefix. Một token có nhóm mang tên đặc biệt của Kubernetes, trong khi có ClusterRoleBindings cấp quyền rộng cho nhóm hệ thống tương ứng.

### Rủi ro và cách phòng ngừa

Nếu nguồn group claim không được quản trị chặt chẽ hoặc thiếu prefix, một nhóm người dùng bên ngoài có thể va vào namespace danh tính của cluster, làm tăng nguy cơ leo thang đặc quyền.

Hướng thiết kế:

- Dùng prefix như `idp:` cho username và groups, có quy trình đặt tên thống nhất.
- Bảo đảm JWT `iss`/`aud`/signature và các validation rules được kiểm đúng.
- Giới hạn ai được sửa group membership trong IdP và ánh xạ groups vào Kubernetes.
- Không cấp `system:masters` hoặc nhóm hệ thống có quyền cao cho người dùng ngày thường.
- Rà mọi RoleBindings/ClusterRoleBindings có subject rộng như `system:authenticated` hoặc các nhóm multi-tenant.
- Kiểm thử negative access: user cùng IdP nhưng không thuộc group phê duyệt phải **không** được phép sửa/xóa resources nhạy cảm.

Không tạo một token giả và thử bypass authentication trên production. Mục tiêu bài học là **ngăn cấu hình trust sai ngay từ lúc thiết kế**, không mô phỏng tấn công.

## 18. Runbook thay đổi hoặc khắc phục authentication an toàn

### Bước 1 — Phân loại cơ chế hiện hành

Xác định cluster dùng kubeadm/self-managed client cert/OIDC flags, structured JWT config, token webhook, proxy authentication hay managed IAM integration. Không tự phỏng đoán từ tên cloud provider, kubeconfig user alias hoặc một video tutorial.

### Bước 2 — Kiểm tra điểm tin cậy và người sở hữu

Liệt kê API server URL/CA, client CA, ServiceAccount issuer/signing policy, IdP issuer/JWKS, token audiences và trust roots. Mỗi tài sản phải có owner, change log và quy trình rotation. Không tải private keys/real tokens vào hệ thống tài liệu.

### Bước 3 — Tách authentication khỏi RBAC

Với caller đã đăng nhập, dùng `kubectl auth whoami`, `kubectl auth can-i` và error message để phân biệt 401 với 403. Xác định username/groups API server thực thấy, rồi kiểm subjects của RoleBinding, verbs/resources/namespace. Không cấp admin chỉ để “thử cho hết lỗi”.

### Bước 4 — Kiểm tra token lifetime và audience

Với ServiceAccount, ưu tiên TokenRequest/projected tokens, đảm bảo ứng dụng refresh. Với OIDC, kiểm IdP discovery/JWKS, `iss`/`aud`/`exp`, username/group mappings, token cache và clock. Với certificate, kiểm SAN/CA/expiry và private key integrity.

### Bước 5 — Triển khai thay đổi qua staging/canary

Trước khi đổi API server authentication config/CA của production, thử trên cluster/canary phù hợp, đo tỷ lệ login thành công và `401/403`, kiểm break-glass credential, rollout HA/rollback. Trên managed Kubernetes, làm theo công cụ/provider control plane chính thức.

### Bước 6 — Theo dõi ảnh hưởng đến workloads

Một thay đổi ServiceAccount issuer/verification key có thể ảnh hưởng Pods đang dùng tokens, admission webhooks, CI/CD, operators hoặc cloud workload identity. Một thay đổi IdP group prefix có thể ảnh hưởng mọi RoleBindings tham chiếu tên nhóm cũ. Inventory tất cả consumers trước khi rollout.

### Bước 7 — Giữ lại bằng chứng, giảm tối đa bí mật trong logs

Audit hành động với user/group/verb/resource/status, thời điểm, client IP và context theo chính sách; không bật debug logs chứa bearer headers hoặc private keys. Nếu credential lộ, phân loại phạm vi audience, expiry, RBAC và IAM permissions, xoay/thu hồi theo owner và theo dõi misuse.

### Bước 8 — Kiểm thử và đóng sự cố

Kiểm cả positive/negative cases: user hợp lệ có quyền, user hợp lệ thiếu quyền, token sai audience, expired token, certificate không tin, nhóm IdP không được phê duyệt và ServiceAccount không được phép đọc secrets. Đóng sự cố khi **đúng danh tính có đúng quyền và danh tính không được phép bị từ chối**, không chỉ khi một lệnh `kubectl get pods` chạy thành công.

## 19. Câu hỏi tự kiểm tra

**1. RoleBinding có tạo Kubernetes User object để nhân viên đăng nhập không?**  
Không. User identity đến từ authenticator; RoleBinding chỉ cấp quyền cho username/group đã xác thực.

**2. TLS server certificate và client X.509 certificate có cùng chức năng không?**  
Không. Server certificate giúp client xác minh API server; client certificate giúp API server xác thực caller khi client CA được cấu hình.

**3. Trong Kubernetes X.509 client authentication, CN và O thường được dùng làm gì?**  
CN là username; Organization (O) cung cấp groups.

**4. `O=system:masters` trong client certificate có an toàn cho nhân viên dùng hàng ngày không?**  
Không. Đây là nhóm đặc quyền cực cao; phải bảo vệ qua quy trình break-glass/PKI nghiêm ngặt.

**5. Token JWT có ba đoạn base64url thì Kubernetes có tự chấp nhận không?**  
Không. API server phải tin authenticator phù hợp và kiểm chữ ký, issuer, audience, expiry/claims.

**6. Tại sao token cấp cho `browser-portal` không được dùng để gọi Kubernetes API?**  
Audience không đúng API server; dùng lại token sai đích cần bị từ chối khi validation đúng.

**7. Một user đăng nhập SSO thành công nhưng gọi `kubectl get secrets` bị Forbidden. Cần kiểm đâu?**  
RBAC/authorizer, username/group mapping, verb/resource/namespace. Không vội đổi issuer/certificate.

**8. `401 Unauthorized` và `403 Forbidden` khác nhau thế nào?**  
401 thường cho thấy authentication không thành công; 403 thường cho thấy caller đã được xác thực nhưng không có quyền cho thao tác.

**9. ServiceAccount token có mặc định là tài khoản nhân viên không?**  
Không. Nó định danh workload/process trong namespace, thường dùng projected short-lived token.

**10. Vì sao `automountServiceAccountToken:false` hữu ích?**  
Giảm việc tự đưa credential API vào Pod không cần Kubernetes API, hạn chế phạm vi lộ token khi app bị compromise.

**11. Pod đã tắt automount có thể vẫn khai báo explicit serviceAccountToken projected volume không?**  
Có. Tắt automatic mount không cấm explicit token projection nếu cluster/policy hỗ trợ.

**12. TokenRequest/projected token có cần Secret token dài hạn kiểu cũ không?**  
Thông thường không. Kubelet/API server cấp và gia hạn token ngắn hạn qua cơ chế hiện đại.

**13. Nếu Pod vẫn giữ trong RAM token cũ sau khi kubelet cập nhật file, lỗi gì dễ gặp?**  
Token cũ hết hạn và API server trả 401. App nên dùng client library/refresh logic phù hợp.

**14. `kubectl create token` có an toàn để dán kết quả vào issue không?**  
Không. Nó in bearer credential ra stdout, có thể bị sử dụng lại trong thời hạn hiệu lực.

**15. Bootstrap token của kubeadm có phải cách đăng nhập chuẩn cho developer không?**  
Không. Nó phục vụ quá trình node TLS bootstrap/CSR theo quyền hạn giới hạn.

**16. OIDC IdP cấp group `team-a-readers`, nhưng API server thêm prefix `idp:`. RoleBinding nên ghi tên nào?**  
`idp:team-a-readers` sau mapping, nếu đó là username/group thật mà API server xác nhận.

**17. `exec` trong kubeconfig có thể chạy executable cục bộ không?**  
Có. Chỉ dùng kubeconfig/plugin đáng tin; không chạy binary từ nguồn lạ.

**18. Managed Kubernetes có luôn cho sửa `--oidc-issuer-url` không?**  
Không. Provider có thể quản lý API server authentication và cung cấp IAM/SSO integration riêng.

**19. Có ReferenceGrant hay NetworkPolicy nào tự cấp Kubernetes authentication không?**  
Không. Chúng giải quyết reference authorization/network traffic ở phạm vi khác, không làm API server tin credential.

**20. `kubectl auth whoami` kiểm tra identity của Pod vừa tạo hay identity của người chạy lệnh?**  
Credential của **người chạy kubectl**, trừ khi client thực sự được cấu hình dùng credential khác.

**21. ServiceAccount signing key và OIDC human IdP issuer có phải cùng một thứ không?**  
Không. Chúng là các nguồn/trust models khác nhau dù cùng có thể dùng JWT.

**22. Nếu token bị lộ nhưng đã xóa RoleBinding, có thể tuyên bố sự cố chấm dứt ngay không?**  
Không. Cần đánh giá token expiry, audience, các quyền khác, cache bên nhận, credential rotation và audit.

**23. JWT group membership thay đổi ở IdP có hiệu lực lập tức trên mọi API server không?**  
Không nhất thiết. Token đã cấp có thể còn group claims cũ cho tới khi hết hạn/refresh hoặc bị thu hồi theo cơ chế hỗ trợ.

**24. Tại sao một Role cho `get/list pods` không cho `pods/exec`?**  
`pods/exec` là subresource có RBAC permission riêng; quyền phải được cấp tường minh nếu thật sự cần.

**25. Có nên bật `--insecure-skip-tls-verify` để khắc phục CA mismatch không?**  
Không cho kết nối thông thường; cần sửa CA/certificate trust, hostname/SAN và chứng chỉ thông qua platform PKI owner.

## 20. Checklist và tài liệu tham khảo

| Mục tiêu | Cấu hình hoặc cách kiểm tra |
| --- | --- |
| Đúng cluster/context? | `kubectl config current-context`, `config get-contexts` |
| API server endpoint và trust CA | kubeconfig `cluster.server` / `certificate-authority(-data)` |
| Không lộ key/token trong kubeconfig | Tránh `--raw`, quản lý file permissions, exec plugin đáng tin |
| Xác minh caller hiện tại | `kubectl auth whoami` khi cluster hỗ trợ |
| Quyền API của caller | `kubectl auth can-i <verb> <resource> -n <namespace>` |
| X.509 client identity | CN username, O groups, client CA tin cậy |
| TLS server identity | Trusted CA, certificate SAN, expiry, đúng API endpoint |
| JWT validation | Issuer, audience, signature/JWKS, exp/nbf, claim mapping |
| Human SSO integration | IdP/exec plugin, OIDC/JWT config hoặc provider IAM |
| Group prefix | Không trùng `system:`; RoleBinding subject đúng mapped group |
| ServiceAccount identity | `system:serviceaccount:<ns>:<sa>` |
| Giảm token mặc định | `automountServiceAccountToken:false` |
| Projected bound token | `volumes[].projected.sources[].serviceAccountToken` |
| Token audience/expiry | `audience`, `expirationSeconds`, TokenRequest policy |
| Quyền ServiceAccount | Role/RoleBinding least privilege |
| Node bootstrap | kubeadm bootstrap token, CSR signing/approval theo owner |
| Node identity | Kubelet X.509 client cert, Node authorizer/NodeRestriction |
| Authentication 401 | Token/cert invalid, issuer/aud/exp/signature/CA |
| Authorization 403 | RBAC verbs/resources/namespace, groups, impersonation |
| Admission denied | Webhook/Pod Security/ResourceQuota riêng |
| Managed control plane | Theo provider IAM/access integration, không sửa apiserver flags tùy ý |
| Credential lifecycle | Short-lived, refresh, rotation, offboarding, audit |
| Production change safety | Staging, break-glass, rollback, HA, no secret logs |
| Lab cleanup | Chỉ xóa namespace riêng `identity-auth-lab` |

Tài liệu tham khảo chính thức để đối chiếu **phiên bản Kubernetes, cơ chế cluster, IdP và nhà cung cấp thực tế**:

- [Kubernetes Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — X.509, ServiceAccount, OIDC, webhooks, anonymous, authentication config.
- [Kubernetes Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — giai đoạn authorization sau authentication.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, Groups, ServiceAccounts và impersonation controls.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — danh tính workload và các quyền liên quan.
- [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount, projected tokens, TokenRequest.
- [Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection) — audience và expiration.
- [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-account-admin/) — ServiceAccount token issuer và lifecycle.
- [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — cấu trúc contexts, users và clusters.
- [Kubernetes client-go Credential Plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins) — exec plugins và credential flow.
- [Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/) — CSR và certificate approval.
- [TLS Bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/) — kubelet và node identity.
- [Bootstrap Tokens](https://kubernetes.io/docs/reference/access-authn-authz/bootstrap-tokens/) — token bootstrap/join node.
- [Kubeadm Certificate Management](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/) — cert inventory/renewal trong cluster kubeadm.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit request identity và authorization result.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) — issuer, ID token và OIDC identity claims.

**Kết luận:** Kubernetes có thể nhận danh tính qua **X.509 client certificates**, **ServiceAccount/TokenRequest tokens**, **JWT/OIDC từ IdP**, webhook hoặc cơ chế managed-provider tích hợp, nhưng **chỉ những nguồn được API server tin và cấu hình đúng** mới xác thực thành công. TLS bảo vệ và xác minh server; authentication xác định **ai đang gọi**; RBAC/authorizers quyết định **được làm gì**; admission quyết định yêu cầu có phù hợp chính sách hay không. Vận hành an toàn đòi hỏi **credential ngắn hạn, audience/issuer/signature được xác minh, client keys được bảo vệ, group mappings không leo thang quyền, projected tokens tối thiểu, quy trình rotation/offboarding và kiểm tra riêng 401/403**. Đừng sửa control plane hoặc phát quyền admin để chữa lỗi authentication, và đừng coi một token hợp lệ là chứng nhận workload/ứng dụng đã an toàn.




