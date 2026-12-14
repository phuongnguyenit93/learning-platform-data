# Phân biệt danh tính người dùng, node và workload

> **Chương:** Danh tính workload  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container phải gắn hành động với đúng chủ thể: ai build, ký, phát hành image; node nào pull và chạy image; ứng dụng trong Pod dùng quyền gì khi gọi Kubernetes API, kho secrets hoặc dịch vụ cloud. Nếu nhầm danh tính người dùng, node và workload, một token có thể bị cấp nhầm phạm vi, audit không xác định được nguồn hành động và kẻ tấn công có thêm đường di chuyển ngang.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chính xác **human/user identity**, **node/kubelet identity**, **workload/ServiceAccount identity** và **Linux process UID/GID** theo bên cấp, chủ thể sử dụng, phạm vi quyền và dấu vết audit.
2. Mô tả luồng **authentication → authorization → admission** khi một chủ thể gọi Kubernetes API, không coi việc có token hoặc chạy trên node đáng tin là đủ quyền.
3. Giải thích tên danh tính `system:serviceaccount:<namespace>:<name>` và `system:node:<nodeName>`, ý nghĩa của namespace, groups, Node authorizer và NodeRestriction.
4. Quản lý ServiceAccount theo nguyên tắc tối thiểu, phân biệt **ServiceAccount object**, **projected ServiceAccount token**, `automountServiceAccountToken`, TokenRequest, audience, expiration và rotation.
5. Phân biệt RBAC Kubernetes với cloud IAM/workload identity federation; hiểu rủi ro của **node instance credentials, metadata service, long-lived tokens** và cấu hình OIDC trust quá rộng.
6. Thực hành kiểm toán danh tính bằng lệnh **chỉ đọc**, dựng cluster `kind` tách biệt để kiểm RBAC ServiceAccount theo positive/negative tests, và quan sát token projection **mà không in/copy token**.
7. Xây checklist, quy trình phát hiện và ứng phó khi token/danh tính bị lạm dụng, kết hợp image signing, secrets, NetworkPolicy và runtime monitoring.

**Quy tắc an toàn:** Ví dụ chỉ áp dụng cho Kubernetes sandbox/cluster `kind` tự tạo hoặc hoạt động đọc-only trong phạm vi được cấp phép. **Không đăng token JWT, kubeconfig, certificate private key, cloud credentials, Secret hoặc request Authorization header lên terminal log, CI artifact, chat hay Git.** Các Pod bài tập không chứa dữ liệu doanh nghiệp và không dùng quyền production.

## 1. Một hệ thống Kubernetes có nhiều danh tính khác nhau

Một yêu cầu “cho phép app đọc Pod” có thể bị hiểu nhầm nếu không làm rõ **app nào, đang gọi API bằng credential của ai**.

| Loại | Đại diện cho ai/cái gì? | Nguồn xác thực thường gặp | Danh tính Kubernetes thường thấy |
| --- | --- | --- | --- |
| **Người dùng (human)** | Developer, SRE, security engineer, operator | OIDC/SSO, client certificate hoặc cơ chế xác thực ngoài khác | User name do authenticator ánh xạ, ví dụ `alice@example.invalid` |
| **Node (kubelet)** | Kubelet chạy trên một Kubernetes Node | Kubelet client certificate/credential bootstrap được quản lý | `system:node:worker-1`, thường thuộc `system:nodes` |
| **Workload** | Pod/Job/Deployment gọi Kubernetes API hoặc dịch vụ ngoài | Namespace-scoped ServiceAccount với token được phát hành theo nhu cầu, hoặc workload identity cloud | `system:serviceaccount:payments:api-reader` |
| **Process identity** | Tiến trình Linux bên trong container | UID/GID, supplementary groups, capabilities | `uid=10001 gid=10001`; **không phải** API username |
| **Workload bên ngoài Kubernetes** | Job CI, VM app hoặc container Docker độc lập | OIDC token, SPIFFE/SVID, mTLS workload cert hoặc cloud service principal | Không nhất thiết có Kubernetes ServiceAccount |

**Điểm then chốt:** Tên user của Linux trong image, tên Pod, Node, namespace và Kubernetes API username là các thuộc tính **khác nhau**. Chúng có thể được đối chiếu trong audit, nhưng không thay thế nhau.

~~~mermaid
flowchart TD
    H["Người dùng<br/>SSO/OIDC/kubeconfig"] --> A["Kubernetes API server"]
    N["Node kubelet<br/>node client credential"] --> A
    W["Pod app<br/>ServiceAccount token"] --> A
    A --> AUTHN["Authentication<br/>xác định danh tính"]
    AUTHN --> AUTHZ["Authorization<br/>RBAC / Node authorizer..."]
    AUTHZ --> ADMIT["Admission khi phù hợp<br/>validate/mutate"]
    ADMIT --> OBJ["API object / action"]
    W --> CLOUD["Dịch vụ cloud<br/>workload identity riêng"]
    N -.-> META["Node IAM / metadata<br/>không mặc định là Pod identity"]
~~~

Trục **human–node–workload** chủ yếu phân biệt **chủ thể và phạm vi trust**, không phải ba loại JWT luôn tồn tại. Ví dụ người dùng có thể dùng client certificate, kubelet dùng client certificate, còn ServiceAccount token là JWT. Nhà cung cấp cloud có cơ chế bổ sung tùy môi trường.

## 2. Các tầng quyền: authentication, authorization, admission và môi trường thực thi

### 2.1. Authentication — “Bạn là ai?”

Khi request tới Kubernetes API server, cơ chế authentication xác nhận credential và tạo **UserInfo** gồm username, groups, UID (nếu có) và extra fields (nếu được cung cấp). Ví dụ:

~~~text
Human request:
  username = alice@example.invalid
  groups   = [team-platform, system:authenticated]

Kubelet request:
  username = system:node:worker-1
  groups   = [system:nodes, system:authenticated]

Workload request:
  username = system:serviceaccount:payments:report-reader
  groups   = [system:serviceaccounts,
              system:serviceaccounts:payments,
              system:authenticated]
~~~

Các dòng là **giá trị minh họa**. User/group của human tùy IdP và cấu hình API server; kubelet identity tùy bootstrap/cert; ServiceAccount groups có quy tắc Kubernetes xác định. Không viết rule dựa trên một chuỗi ví dụ mà chưa kiểm tình trạng cluster.

### 2.2. Authorization — “Danh tính đó được làm gì?”

Sau xác thực, Kubernetes áp các cơ chế authorization đã bật, như **RBAC** và **Node authorizer** (tùy cấu hình), để quyết định request `verb/resource/namespace/name` được phép hay không.

Ví dụ:

- Human `alice@example.invalid` được `list deployments` trong namespace `team-a` theo RoleBinding của nhóm.
- ServiceAccount `system:serviceaccount:payments:report-reader` được `get,list pods` trong `payments`, nhưng **không** được `get secrets`.
- Kubelet `system:node:worker-1` được thực hiện những thao tác liên quan tới Node/Pod được phân công theo Node authorizer, không nên có quyền cluster-admin.

**ServiceAccount có credential không đồng nghĩa có quyền tùy ý**. Một default ServiceAccount bình thường không tự được cấp quyền rộng để đọc mọi Secret; các quyền đặc biệt thường đến từ Role/RoleBinding/ClusterRoleBinding hoặc cấu hình ngoài mà tổ chức tạo.

### 2.3. Admission — “Object/hành động này có tuân thủ chính sách?”

Admission controllers chạy ở những bước phù hợp của luồng API để kiểm hoặc chỉnh các request tài nguyên; ví dụ Pod Security Admission, validating admission policy hoặc webhook của tổ chức có thể từ chối Pod privileged, image không đúng digest hoặc ServiceAccount không hợp lệ theo chính sách.

**Đừng nhầm:** Admission **không phải** lớp thay RBAC, không chạy cho mọi loại API read và không tự xác thực cloud credential. Tùy lệnh và API operation, request được xử lý khác nhau.

### 2.4. Runtime — “Tiến trình có thể làm gì trên node?”

Sau khi Pod được tạo, process còn chịu Linux permissions, seccomp, capabilities, AppArmor/SELinux, CNI, CSI và giới hạn kubelet/container runtime. RBAC Kubernetes có thể từ chối `get secrets` qua API, nhưng nếu Secret đã được mount thành file mà process có thể đọc, RBAC không tự chặn process đọc file đó.

**Mô hình bảo vệ đầy đủ:** Identity + authorization + admission + runtime + audit. Mỗi lớp cần bằng chứng và trách nhiệm riêng.

## 3. Danh tính người dùng: SSO và Kubernetes API

### 3.1. Kubernetes không quản lý mọi human dưới dạng đối tượng User

Kubernetes thường dựa vào **nguồn xác thực bên ngoài** để nhận diện người dùng: OIDC SSO, client certificates, proxy authentication được bảo vệ hoặc dịch vụ quản lý cluster. API Kubernetes **không có User object chuẩn để tạo bằng `kubectl create user`** tương đương ServiceAccount.

Trong một tổ chức:

1. Nhân viên xác thực tại IdP bằng SSO/MFA.
2. Công cụ `kubectl` dùng token hoặc cơ chế credential plugin trong kubeconfig gửi yêu cầu đến API server.
3. API server ánh xạ thông tin định danh/group từ credential đã tin.
4. RBAC quyết định người đó được xem/sửa tài nguyên nào.
5. Audit log lưu username, groups, source và hành động theo cấu hình chính sách audit.

**Tách biệt khỏi ứng dụng:** Không đưa token kubeconfig của SRE vào container app hoặc biến môi trường CI để “ứng dụng gọi API cho tiện”. Như vậy app được quyền **của con người**, khó audit và có thể vượt scope của workload.

### 3.2. RBAC người dùng qua group

Thay vì gắn quyền vĩnh viễn với từng cá nhân, nhiều tổ chức ánh xạ các nhóm IdP như `team-dev-readonly` hoặc `team-platform-ops` vào RoleBindings/ClusterRoleBindings. Khi nhân sự chuyển team hoặc rời công ty, IdP và quyền Kubernetes cần được thu hồi đồng bộ.

~~~yaml
# Minh họa; tên group do IdP/cấu hình API server quyết định.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-readers
  namespace: example-team
subjects:
  - kind: Group
    name: team-dev-readonly
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Role `pod-reader` cần tồn tại trong namespace tương ứng. Đây không phải manifest đầy đủ hay quyền áp được ngay ở mọi cluster. Một group được tin hay không phụ thuộc IdP và mapping: **không** tự cho phép một HTTP header tùy ý khai group.

### 3.3. Kubeconfig chứa cấu hình, có thể chứa credential nhạy cảm

Một kubeconfig có thể dùng OIDC exec plugin, file cert/key, token hoặc tham chiếu credential. Đừng in `kubectl config view --raw` vào log bài tập; `--raw` có thể tiết lộ credential. Tên `current-context` hoặc username hiển thị không đủ chứng minh quyền hiện tại; cần hỏi API server.

~~~bash
# Chỉ xem tên context, không in credential:
kubectl config current-context

# Tùy phiên bản kubectl/API server có thể dùng:
kubectl auth whoami

# Xác minh quyền cụ thể của CHÍNH identity hiện tại:
kubectl auth can-i list pods -n example-team
kubectl auth can-i get secrets -n example-team
~~~

Các lệnh trên không đọc Secret value. Nếu cluster không hỗ trợ `kubectl auth whoami`, tham khảo công cụ identity của nhà cung cấp hoặc audit/API server theo quyền được cấp; không dùng `config view --raw` làm giải pháp thay thế.

### 3.4. Tối thiểu hóa và truy vết human identity

- Human dùng SSO + MFA + phiên ngắn hạn, không dùng account dùng chung.
- RBAC theo nhóm, namespace và verbs/resources cần thiết; ưu tiên `get/list` thay vì `*`.
- Quyền `impersonate`, `bind`, `escalate`, `create rolebindings`, `exec`, `pods/attach` và `get secrets` phải được đánh giá rủi ro.
- Người có quyền tạo Pod với quyền mount Secret hoặc privileged có thể tiếp cận data theo nhiều đường; RBAC cần xem cùng admission và workload security, không chỉ mỗi verb `get secrets`.
- Tách break-glass admin identity, bật audit, cấp trong khoảng thời gian có phê duyệt.

## 4. Danh tính node: kubelet thay mặt cho một máy, không phải một ứng dụng

### 4.1. Kubelet cần quyền để node hoạt động

Mỗi worker Node thường chạy kubelet để:

- Đăng ký và cập nhật trạng thái Node;
- Quan sát Pod đã được scheduler gán lên Node đó;
- Giao tiếp với API server về trạng thái Pod, lease, volume/Secret liên quan và các công việc được phép;
- Phối hợp container runtime, CNI, CSI trên host.

Trong mô hình bootstrap client certificate, kubelet có thể dùng certificate subject:

~~~text
CN = system:node:worker-1
O  = system:nodes
~~~

Điều này **không** chứng minh có một đối tượng Kubernetes User tên `system:node:worker-1`. Nó là username được authenticator ánh xạ từ kubelet client credential.

### 4.2. Node authorizer và NodeRestriction

**Node authorizer** nhằm giới hạn những API operations và tài nguyên Node/kubelet được phép truy cập, trong đó có dữ liệu liên quan đến Pod được phân công cho node. **NodeRestriction** admission hạn các thao tác kubelet được làm với Node/Pod và các node labels được bảo vệ. Chúng là **hai thành phần khác nhau, bổ sung nhau**, phải được bật/cấu hình theo kiến trúc cluster.

Ví dụ rủi ro:

- Một kubelet bị chiếm cố đọc Secret của Pod **không** nằm trên node của nó; cần kiểm Node authorizer/khác authorization modules.
- Một node yếu tự gắn nhãn `trusted` để lôi Pod có Secret nhạy cảm tới; NodeRestriction với **protected labels** có thể hạn hành động tự đặt nhãn.
- Node credential bị dùng ngoài node để giả mạo `system:node:<name>`; cần certificate rotation, hạn thời gian sống, kiểm nguồn và hành vi.

**Đừng xem NodeRestriction là attestation phần cứng.** Nó giúp hạn một số API writes của kubelet theo danh tính; nếu control plane admin bị chiếm hoặc node OS/runtime độc hại, vẫn cần threat model rộng hơn.

### 4.3. Kubelet credential và Kubernetes API không phải cloud IAM

Trong cluster cloud, một VM Node còn có **instance profile/managed identity** để gọi cloud API: pull image qua registry, attach disk, log hoặc nhiệm vụ hạ tầng khác theo kiến trúc provider. Đó là **cloud principal của node**, khác `system:node:<name>` của Kubernetes API.

Nếu process trong Pod có thể tiếp cận metadata endpoint và lấy node-level cloud credential, app có nguy cơ thừa hưởng quyền của node mà không cần quyền RBAC Kubernetes. Vì vậy:

- Giới hạn node cloud role;
- Dùng workload identity cho app;
- Bảo vệ metadata endpoint theo hướng dẫn provider, host policy, IMDS configuration và các cơ chế dành cho Pod;
- Không nghĩ rằng `automountServiceAccountToken: false` đã chặn được credential cloud metadata.

### 4.4. Node là ranh giới có đặc quyền cao

Kubelet/container runtime trên host có thể quản lý Pod được gán, container lifecycle và nhiều secret/volume cần cho hoạt động. Khi node bị compromise, phải coi các Pod đồng trú, tài nguyên mounted và node identity có thể bị ảnh hưởng, cho dù ServiceAccount RBAC của Pod rất hạn chế.

Do đó:

- Không đặt app untrusted cùng node với signing/critical workloads nếu threat model yêu cầu tách;
- Hạn privileged, hostPath, hostPID, hostNetwork, Docker/containerd socket access;
- Phân vùng node pools theo trust tier, nhưng nhớ pool cùng cluster vẫn có control plane chung;
- Kiểm Node labels, taints, node lifecycle, kubelet credential rotation và audit.

## 5. Danh tính workload: ServiceAccount gắn với Pod

### 5.1. ServiceAccount là gì?

Kubernetes **ServiceAccount** là API object **có namespace** đại diện danh tính cho một workload. Pod có thể khai `spec.serviceAccountName` để API server biết workload đó sử dụng ServiceAccount nào.

Ví dụ tên đầy đủ:

~~~text
namespace: payments
serviceAccount.metadata.name: api-reader
Pod.spec.serviceAccountName: api-reader

Kubernetes API username:
  system:serviceaccount:payments:api-reader
~~~

Một ServiceAccount có thể được nhiều Pod sử dụng trong cùng namespace. Nếu cả hai Pod cùng ServiceAccount, theo Kubernetes RBAC chúng có **cùng danh tính ServiceAccount**; API server không tự cấp RBAC khác nhau cho từng Pod dù projected token có thể bị ràng buộc với từng Pod.

**Khác với Human:** ServiceAccount không phải human login và không nên dùng để cấp quyền `cluster-admin` cho một ứng dụng chỉ cần đọc ConfigMap. **Khác với Node:** ServiceAccount không tự là kubelet certificate và không cần quyền quản trị Node.

### 5.2. Default ServiceAccount không phải lựa chọn lý tưởng cho mọi app

Mỗi namespace thường có ServiceAccount tên `default`; Pod không chỉ rõ `serviceAccountName` sẽ sử dụng default. Cách làm tốt:

1. Tạo **ServiceAccount riêng cho mỗi workload/trust domain** cần gọi API;
2. Gắn Role/RoleBinding tối thiểu theo resource/verb/namespace;
3. Nếu app không cần Kubernetes API, đặt `automountServiceAccountToken: false`;
4. Không dùng chung một ServiceAccount được cấp quyền cao cho hàng loạt Deployment/Job khác nhau;
5. Kiểm cả quyền Kubernetes và các cloud IAM bindings gắn với ServiceAccount.

### 5.3. Quyền do RoleBinding cấp, không phải do tên ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: example-team
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: example-team
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-pods
  namespace: example-team
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: example-team
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

**Cần hiểu đúng:** `automountServiceAccountToken: false` không xóa ServiceAccount hay hủy RoleBinding. Nó điều khiển việc **tự mount API token vào Pod** (và Pod có thể override thuộc tính của ServiceAccount). Nếu một Pod được gắn token hợp lệ bằng cách khác, RBAC vẫn áp cho danh tính đó.

## 6. ServiceAccount token: bearer credential phải được bảo vệ như secret

### 6.1. Token đại diện cho danh tính nào?

Kubernetes có thể phát hành **ServiceAccount JWT** để Pod tự xác thực khi gọi Kubernetes API server hoặc khi một relying party khác được thiết kế để kiểm token. Token không giống mật khẩu con người, cũng không giống Node client certificate.

Trong các Kubernetes phiên bản hiện đại, token thường được phát hành qua **TokenRequest API** và được **projected** vào Pod với lifetime giới hạn. Kubelet có thể quản lý việc lấy mới/rotate token được mount theo cấu hình; ứng dụng nên đọc token từ file khi cần thay vì cache giá trị mãi trong bộ nhớ.

~~~mermaid
sequenceDiagram
    participant P as Pod/ứng dụng
    participant K as Kubelet
    participant API as API server
    participant RB as Authorizer/RBAC
    K->>API: TokenRequest cho ServiceAccount/Pod
    API-->>K: JWT có audience/expiry/binding
    K-->>P: Mount token dưới dạng file
    P->>API: HTTPS + Bearer token
    API->>API: Kiểm issuer, signature, audience, thời hạn, binding
    API->>RB: UserInfo=system:serviceaccount:ns:name
    RB-->>P: Allow/Deny theo verb/resource/scope
~~~

**Bearer** nghĩa là **ai sở hữu token hợp lệ có thể dùng nó** trong phạm vi audience/lifetime/authorization, trừ khi có ràng buộc bổ sung do bên xác thực áp. Token bị copy ra ngoài Pod không tự biết “người giữ token không còn là Pod ban đầu”.

### 6.2. Audience, issuer, subject, expiration, bound object

| Thuộc tính | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| **Issuer (`iss`)** | Bên phát hành token; API server/service account issuer được cấu hình | Chấp nhận bất kỳ issuer nào có URL giống cluster |
| **Subject (`sub`)** | Danh tính, thường `system:serviceaccount:<ns>:<name>` | Dùng tên ServiceAccount không kèm namespace trong trust policy |
| **Audience (`aud`)** | Đối tượng dự định nhận/xác minh token | Dùng token Kubernetes API cho cloud service sai audience hoặc bỏ kiểm audience |
| **Expiration (`exp`)** | Thời điểm hết hạn của token | Giả định token tự có hiệu lực vô thời hạn |
| **Issued at (`iat`)** | Mốc phát hành phục vụ kiểm thời gian | Máy xác minh lệch giờ hoặc bỏ kiểm thời gian |
| **Binding / Kubernetes claims** | Có thể tham chiếu Pod/ServiceAccount/Node object tùy loại token | Chỉ giải mã payload mà không xác minh object/binding với issuer |

**Phân biệt rất quan trọng:** Base64-decode JWT chỉ cho thấy các claims **do token tự khai**, chưa chứng minh chữ ký, audience, issuer, expiry hoặc bound object hợp lệ. Bên xác thực cần dùng API phù hợp, JWKS/trust root và điều kiện kiểm chứng.

### 6.3. Token có thời hạn và token dài hạn

Trước đây Kubernetes thường tạo ServiceAccount token Secret tồn tại dài hạn. Cơ chế hiện đại ưu tiên **bound projected tokens** có tuổi thọ ngắn và rotation. Tuy vậy, một số cluster vẫn có **legacy token Secrets được tạo thủ công**, integrations cũ hoặc token có lifetime dài. Chúng cần inventory, hạn chế, rotate và loại bỏ theo lộ trình; **không** tự tạo Secret token dài hạn cho tiện CI.

Không tuyên bố rằng “Kubernetes không còn token dài hạn” trong mọi version/cấu hình. Hãy kiểm thực tế release, service account issuer, tính năng của cluster và thời gian sống đã cấp.

### 6.4. `automountServiceAccountToken` và manual projection

Giả sử Pod:

~~~yaml
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
~~~

Pod không tự được mount default API token chỉ vì có ServiceAccount name. Nếu ứng dụng **không gọi Kubernetes API**, đây là một biện pháp giảm bề mặt credential. Nhưng:

- Pod có thể khai báo **projected ServiceAccount token** tường minh để dùng vào một purpose được duyệt.
- Một container khác trong cùng Pod có thể có mount/token khác theo manifest.
- Token/secret có thể đến từ env, CSI, cloud metadata hoặc volume khác.
- Pod với UID 0/capabilities/hostPath nguy hiểm vẫn có nhiều đường truy cập host độc lập với token này.

**ServiceAccount identity khác token file:** RBAC gắn vào ServiceAccount principal, còn token là một **credential có vòng đời cụ thể** dùng để chứng minh principal đó với hệ thống xác thực.

### 6.5. Làm thế nào để không làm lộ token khi debug?

- Không chạy `cat /var/run/secrets/kubernetes.io/serviceaccount/token` trong demo/production log.
- Không in `Authorization: Bearer ...`, full JWT hoặc kubeconfig `--raw`.
- Không gửi token qua stdout CI khi dùng `kubectl create token`; nếu thực sự phải tích hợp, dùng cơ chế xuất token vào secret store/bộ nhớ hoặc API chính thức, giới hạn người đọc log.
- Không cho debug container không tin cậy quyền đọc token/projected secret volume của Pod nhạy cảm.
- Giới hạn `kubectl exec`, `pods/ephemeralcontainers` và khả năng sửa Pod vào các workload có token mạnh.
- Khi nghi lộ, xử lý như credential compromise, không đơn thuần “xóa dòng log”.

## 7. RBAC Kubernetes và Cloud IAM: hai hệ quyền độc lập

Một workload có thể gọi **Kubernetes API** để đọc Pod, rồi gọi **cloud object storage** hoặc KMS. Đó là **hai hệ thống xác thực/ủy quyền** riêng.

| Năng lực | RBAC Kubernetes | Cloud IAM / dịch vụ ngoài |
| --- | --- | --- |
| API đích | Kubernetes API server | Cloud storage, message queue, secrets manager, KMS, database... |
| Principal ví dụ | `system:serviceaccount:ns:name` | Cloud role/service account/service principal |
| Phạm vi | Namespace hoặc cluster, verb/resource/name | Account/project/resource/action/condition |
| Credential | ServiceAccount JWT hoặc credential được Kubernetes chấp nhận | Cloud STS/session, federated credentials, mTLS/app token |
| Policy | Role/ClusterRole và bindings, authorizer khác nếu bật | IAM role/policy/trust relationship và resource policies |
| Audit | Kubernetes API audit | Cloud provider audit/STS/IAM service logs |

### 7.1. KSA có quyền RBAC không đồng nghĩa có cloud permission

Tạo:

~~~text
Kubernetes ServiceAccount:
  namespace = payments
  name      = report-reader

Kubernetes Role:
  get, list pods trong payments
~~~

Điều đó **không** mặc nhiên cho phép gọi `cloud-storage:GetObject`. Cloud IAM cần principal/policy/trust được thiết lập riêng.

### 7.2. Cloud role không mặc nhiên có Kubernetes RBAC

Một Pod nhận cloud identity để đọc object store không có quyền Kubernetes `list secrets` trừ khi Kubernetes API authentication và authorization cũng chấp nhận principal đó theo cơ chế được cấu hình. Đừng dùng một câu “workload đã có IAM role” làm bằng chứng RBAC.

### 7.3. Namespace không phải cloud security boundary tuyệt đối

ServiceAccount là namespaced, nhưng cloud role/federation phải ràng buộc **đúng namespace, ServiceAccount, audience, issuer và những điều kiện bổ sung phù hợp**. Nếu trust cho toàn bộ `system:serviceaccount:*:*`, mọi Pod có credential thích hợp từ cùng issuer có thể đủ điều kiện nhận cloud role, làm mất phân tách.

Tách namespace chỉ có giá trị bảo mật khi RBAC/admission ngăn tenant tạo Pod dùng ServiceAccount nhạy cảm, sửa annotations/labels để gắn identity, tạo workload trong namespace tin cậy hoặc thêm projected credential.

## 8. Workload Identity Federation: cấp quyền ngoài cluster mà không lưu cloud key dài hạn

### 8.1. Luồng tổng quát

Trên cloud có hỗ trợ, workload có thể dùng một credential ngắn hạn gắn với danh tính Pod/ServiceAccount/cluster để **đổi lấy quyền cloud role** đã cho phép, tránh đặt static access key trong image hay Kubernetes Secret.

~~~mermaid
sequenceDiagram
    participant P as Pod ứng dụng
    participant O as Kubernetes issuer / identity provider
    participant F as Cloud STS/Federation
    participant C as Cloud service
    P->>O: Nhận token/identity assertion theo cơ chế platform
    O-->>P: Assertion ngắn hạn có issuer/subject/audience
    P->>F: Đổi assertion lấy cloud credential
    F->>F: Kiểm trust issuer/audience/subject và role policy
    F-->>P: Credential tạm, scope giới hạn
    P->>C: Gọi API với credential cloud
    C-->>P: Cho phép / từ chối theo cloud IAM
~~~

**Điểm cốt lõi:** Dịch vụ federation phải xác minh **ai cấp assertion**, **assertion dành cho ai**, **subject là gì**, **hết hạn chưa**, và **principal đó có được map tới role này** hay không. Chỉ có một annotation `role=admin` do app tự khai báo không làm nó thành principal cloud đáng tin.

### 8.2. Các mô hình provider khác nhau

Các nhà cung cấp có triển khai không hoàn toàn giống nhau:

- **Amazon EKS IRSA (IAM Roles for Service Accounts):** trust policy có thể xét OIDC provider, namespace/ServiceAccount `sub` và `aud=sts.amazonaws.com`; ứng dụng dùng AWS SDK để lấy credentials qua cơ chế webhook/projected token. **EKS Pod Identity** là một mô hình khác, có Pod Identity Agent và role association; không được coi hai cơ chế là một.
- **Google Kubernetes Engine Workload Identity Federation for GKE:** gắn danh tính workload Kubernetes với quyền truy cập Google Cloud theo cấu hình IAM và cluster; chi tiết principal/member và identity pool khác so với IRSA.
- **Azure Kubernetes Service Workload ID:** liên kết Kubernetes ServiceAccount, Azure federated identity credentials và app/service principal/managed identity phù hợp; thường có các nhãn, annotations và projected token cần thiết theo phiên bản.
- **Cluster ngoài cloud:** có thể dùng SPIFFE/SPIRE, OIDC federation được xây dựng riêng, workload mTLS certificates hoặc secret broker; không có chuyện một ServiceAccount JWT bất kỳ tự được mọi cloud chấp nhận.

**Không sao chép thẳng cấu hình giữa provider.** Cách lấy token, audience, trust subject, certificate/JWKS, rotation, node metadata isolation và quyền cloud rất khác nhau; phải kiểm hướng dẫn đúng phiên bản.

### 8.3. Ví dụ thiết kế trust relation

Đây là **mô hình điều kiện**, không phải JSON IAM áp dụng ngay:

~~~text
Trusted issuer:
  https://oidc.eks.REGION.amazonaws.com/id/CLUSTER_ID

Expected audience:
  sts.amazonaws.com

Expected subject:
  system:serviceaccount:payments:report-exporter

Allowed cloud permissions:
  object-storage:GetObject trên prefix report-input/
  object-storage:PutObject trên prefix report-output/

Not allowed:
  cloud-secrets-manager:ListSecrets/*
  iam:PassRole / AssumeAnyRole
  object-storage:DeleteBucket
~~~

**Lưu ý:** Chuỗi issuer và tên permission ở ví dụ là pseudocode/trực quan hóa. Trust policy provider phải dùng đúng condition keys, resource ARNs và IAM actions thực tế; việc thay bằng wildcard có thể vô tình cấp quyền cho nhiều namespaces/ServiceAccounts.

### 8.4. Ranh giới giữa workload và node IAM

Workload identity giảm nhu cầu static key và có thể cấp cloud role riêng cho mỗi app. Nhưng **nếu app vẫn lấy được node role qua metadata**, nó có thể có đường phụ vượt quyền dự kiến. Vì vậy cần đồng thời:

1. Node instance role tối thiểu;
2. Metadata isolation theo cơ chế provider;
3. IAM trust mapping hẹp theo workload identity;
4. Kubernetes RBAC/admission hạn ai tạo Pod dùng ServiceAccount;
5. Audit cloud STS, nguồn token, role assumptions và truy cập backend.

## 9. Không nhầm Node Identity, Workload Identity và SPIFFE identity

### 9.1. Khi nào có hơn một “danh tính workload”?

Một Pod có thể đồng thời có:

- Kubernetes ServiceAccount identity để gọi Kubernetes API;
- Cloud identity ngắn hạn để gọi storage/KMS;
- Service mesh/mTLS identity (ví dụ SPIFFE ID) để xác thực giữa các service;
- Linux UID/GID để truy cập mounted data;
- Image signature/provenance nói **artifact nào** được build/ký ở CI.

Các định danh này không có quan hệ 1:1 bắt buộc. Một Pod có nhiều containers có thể chia sẻ ServiceAccount identity ở mức Pod nhưng chạy bằng các UID/GID khác nhau; trong service mesh, danh tính có thể theo workload/service account/namespace theo cách triển khai.

| Câu hỏi | Bằng chứng phù hợp | Bằng chứng **không đủ** |
| --- | --- | --- |
| Ai gọi Kubernetes API? | API audit UserInfo + authorization decision | Tên Pod hoặc Linux UID |
| Node nào đã chạy container? | Pod `spec.nodeName` + Node inventory/attestation | ServiceAccount name |
| Container có đọc file trên PVC được không? | UID/GID, mounts, ACL/SELinux, CSI | RBAC `get pods` |
| Ai gọi cloud KMS? | Cloud IAM principal, session, STS/Cloud audit | Kubernetes `RoleBinding` |
| Client nào gọi service mesh? | Cert/SVID identity, mTLS validation, mesh auth policy | Chỉ địa chỉ IP |
| Image nào được triển khai? | Image digest + signature/provenance và runtime inventory | Tag `latest` hoặc ServiceAccount |

### 9.2. Identity và authorization khác “network location”

Cho phép IP `10.0.0.0/8` gọi API không chứng minh client là ServiceAccount `payments:api-reader`. NetworkPolicy là phân đoạn L3/L4, còn identity-aware policies dùng danh tính được chứng thực. Trong môi trường zero trust, nên kết hợp network allowlist với mTLS/application authorization và least-privilege credentials.

### 9.3. Các trường hợp Docker container ngoài Kubernetes

Docker container chạy trên host thông thường chỉ có Linux process user (`--user`) và network/storage isolation; nó **không tự nhận Kubernetes ServiceAccount** trừ khi được tích hợp vào một hệ thống phát hành credential phù hợp. Docker `USER 10001` không chứng minh dịch vụ có OIDC identity, và mount cloud credential của host vào container có thể tạo đường leo thang tương tự rủi ro metadata.

~~~bash
# Linux process identity trong container demo; không có K8s RBAC liên quan.
docker run --rm --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --network none \
  busybox:1.36 id
~~~

Ví dụ `--network none` chỉ để lab identity offline; không tuyên bố cách này phù hợp mọi app. Danh tính cho dịch vụ thực nên được cấp qua workload identity provider được tin cậy, không phải hard-code access key vào image/Compose env.

## 10. Threat model: những lỗi nhầm lẫn danh tính phổ biến

| Tình huống | Nhầm lẫn | Tác động có thể có | Kiểm soát |
| --- | --- | --- | --- |
| Đưa kubeconfig admin vào app | Human identity được dùng làm workload identity | App compromise → cluster-admin | ServiceAccount riêng, RBAC tối thiểu, không mount kubeconfig |
| App dùng `default` SA được cấp quyền rộng | Mọi Pod cùng namespace có cùng quyền ngoài ý muốn | Lateral movement, đọc/secrets | SA riêng từng app; hạn RoleBindings |
| CI token lâu hạn trong Docker image | Credential được coi là cấu hình bình thường | Lộ khóa từ image/registry | Token ngắn hạn/OIDC, secret scan, ký image |
| Pod lấy node cloud role qua metadata | Node IAM bị hiểu là Pod IAM | Vượt quyền cloud workload | Metadata isolation, node role tối thiểu, federation |
| Cloud OIDC trust wildcard namespace | Trust không ràng buộc subject | Workload lạ có thể assume role | Exact issuer+audience+subject, governance |
| `automountServiceAccountToken: false` rồi tin Pod không có credential nào | Chỉ tắt một mount | Credential từ env/metadata/CSI vẫn tồn tại | Inventory mọi credential source |
| ServiceAccount token decode thấy `sub` đúng | Nhầm decode với signature validation | Token giả có thể được tin | Verify JWT/trust root/audience/expiry/binding |
| App và signer chung ServiceAccount | Không tách quyền nghiệp vụ/CI | App có thể ký image giả | Signing role riêng, protected workflow, KMS IAM |
| Node kubelet có quyền cluster-admin | Node identity quá quyền | Node compromise → cả cluster | Node authorizer/NodeRestriction, rotate credentials |
| Identity audit chỉ xem Pod name | Nhầm object name với actor | Truy vết sai, không phát hiện impersonation | Kubernetes/cloud audit, SA principal, request source |
| RBAC cho `get secrets` vì cần config | Đồng nhất Secret với ConfigMap | Lộ nhiều credential | Secret scope, volumes, secret broker |
| ServiceAccount bị xóa nhưng app vẫn có cloud credential | Nhầm hủy object với hủy cloud session | Credential cũ có thể sống tới expiry/provider revoke | Revoke cloud sessions và verify tokens riêng |

**Nhận định:** Phân biệt đúng danh tính giúp thiết kế **quyền tối thiểu cho từng yêu cầu và từng nguồn credential**. Việc “đổi tên” service account hoặc Pod không thu hồi được bearer token đã bị đánh cắp nếu verifier còn chấp nhận nó.

## 11. Sơ đồ quyết định: workload cần identity nào?

~~~mermaid
flowchart TB
    S["Ứng dụng trong container"] --> Q{"Có cần gọi Kubernetes API?"}
    Q -->|Không| A["Pod: automountServiceAccountToken=false"]
    Q -->|Có| B["ServiceAccount riêng + RBAC hẹp<br/>Token ngắn hạn, audience phù hợp"]
    A --> C{"Có cần cloud API?"}
    B --> C
    C -->|Có| D["Federated workload identity<br/>role/resource scope hẹp"]
    C -->|Không| E["Không cấp cloud credentials"]
    D --> F{"Giao tiếp service-to-service?"}
    E --> F
    F -->|Có| G["TLS/mTLS + service authorization<br/>NetworkPolicy"]
    F -->|Không| H["Giữ quyền mạng tối thiểu"]
    G --> I["Audit identity và runtime"]
    H --> I
~~~

Những câu hỏi cần ghi trong **identity inventory**:

1. Workload/owner nào cần credential, mục tiêu API là gì?
2. Chủ thể được cấp là human, node hay workload? Nguồn issuer/trust root nào?
3. Credential sinh/rotate/expire ở đâu? Có tự mount, ghi log, đặt env hay disk artifact không?
4. Kubernetes RBAC và cloud IAM actions/resources/conditions nào được cấp?
5. Ai có quyền tạo Pod gắn ServiceAccount đó, sửa RoleBinding hay đổi cloud trust policy?
6. Có thể kiểm âm tính: một SA khác không làm được việc, token sai audience không được accept, credentials cũ hết hạn bị từ chối?
7. Có audit ở API server, cloud STS/IAM, service mesh và ứng dụng đủ để gắn hoạt động với principal không?



## 12. Lab A — kiểm toán ba danh tính bằng lệnh chỉ đọc

**Mục tiêu:** Phân biệt human API identity, kubelet Node identity và Pod ServiceAccount identity mà không thu thập credential.

**Điều kiện:** Có `kubectl` và quyền đọc namespace sandbox được ủy quyền. Lab này có thể thực hiện trên cluster công ty nếu chính sách cho phép các lệnh **chỉ đọc**; không dùng `--as` để giả mạo danh tính và không yêu cầu cluster-admin.

### Bước 1. Xác nhận context và user API

~~~bash
NS="security-sandbox"

kubectl config current-context

# Tùy phiên bản kubectl và API server:
kubectl auth whoami

# Các phép hỏi authorization của chính người đang đăng nhập:
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n "$NS"
~~~

**Ghi lại:** API user và groups (nếu lệnh hỗ trợ), namespace, `yes/no` cho từng quyền. `no` khi đọc Secret có thể là **kết quả bảo mật mong muốn**, không phải lỗi cần nâng quyền.

Nếu `kubectl auth whoami` chưa được hỗ trợ, ghi “identity API chưa xác minh bằng phương pháp này”, không in `kubectl config view --raw` hoặc JWT để suy đoán.

### Bước 2. Kiểm ServiceAccount và Pod bindings

~~~bash
# Chỉ tên/namespace, không in nội dung Secret/token.
kubectl get serviceaccounts -n "$NS"

# Nếu đủ quyền list pods và có jq:
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.serviceAccountName // "default"),
      (if .spec.automountServiceAccountToken == false
       then "automount-false"
       elif .spec.automountServiceAccountToken == true
       then "automount-true"
       else "automount-inherited"
       end),
      (.spec.nodeName // "UNSCHEDULED")
    ] | @tsv
  '
~~~

**Điểm cần phân biệt:**

- `serviceAccountName` cho biết principal Kubernetes của workload nếu token phù hợp được dùng, **không chứng minh token thực sự được mount hoặc đã gọi API**.
- `automount-inherited` có nghĩa Pod không đặt field, nên phải xét giá trị ở ServiceAccount và cơ chế admission. Không kết luận `true` chỉ từ null.
- `spec.nodeName` là **vị trí Pod**; đó **không phải** tên user khi ứng dụng gọi Kubernetes API.
- Một Pod có quyền gọi API không có nghĩa mọi process hoặc container bên trong có quyền truy cập token giống nhau; mount/projection và file permissions cũng quan trọng.

### Bước 3. Kiểm một ServiceAccount đã được cấp phép

~~~bash
SA="example-reader"

# Lệnh chỉ đọc khi service account này tồn tại:
kubectl get serviceaccount -n "$NS" "$SA" \
  -o jsonpath='{.metadata.namespace}{" / "}{.metadata.name}{" automount="}{.automountServiceAccountToken}{"\n"}'

# Các RoleBindings được cấu hình trong namespace:
kubectl get rolebindings -n "$NS"
kubectl get roles -n "$NS"
~~~

**Lưu ý:** Danh sách RoleBindings trong namespace chưa cho thấy toàn bộ quyền của SA: ClusterRoleBindings và authorizer khác cũng có thể cấp quyền. Không suy từ việc “không thấy RoleBinding” rằng SA tuyệt đối không có quyền nào.

**Không** chạy `kubectl create token` cho SA production chỉ để xem JWT. Nếu cần kiểm một quyền cụ thể, nhờ chủ sở hữu chạy authorization review chính thức hoặc kiểm audit/permission bằng công cụ được duyệt.

### Bước 4. Phân biệt Node identity với Node object

~~~bash
# Cluster-scoped; chỉ chạy nếu RBAC cho phép:
kubectl auth can-i list nodes
kubectl get nodes -o wide

# Pod đã được scheduler gắn vào Node nào?
kubectl get pods -n "$NS" -o wide
~~~

**Kết luận:** Node name/Pod→Node mapping là inventory cơ sở hạ tầng, **không phải** bằng chứng về kubelet certificate subject hoặc Node authorizer settings. Để xác minh thực sự Node identity, platform team cần đánh giá kubelet bootstrap/cert rotation, API authentication và Node authorization bằng nguồn kiểm soát của họ.

### Bước 5. Bảng kết quả tự điền

| Kiểm tra | Bằng chứng | Kết luận giới hạn |
| --- | --- | --- |
| Human kubectl user | `auth whoami` hoặc IdP audit | Đây là người/credential gọi API từ máy quản trị |
| Human RBAC | `auth can-i get pods` | Chỉ kiểm quyền đã hỏi, không là bảng quyền toàn cluster |
| Pod identity | `spec.serviceAccountName` | Danh tính SA được Pod khai, chưa khẳng định token được dùng |
| Token mounting | Pod/SA automount và volumes projection | Cấu hình dự kiến, cần runtime test nếu được cấp quyền |
| Node placement | `spec.nodeName`, `get nodes` | Vị trí Pod, không phải cloud instance role |
| Cloud identity | IAM/provider audit | Không thể suy từ Kubernetes RoleBinding đơn thuần |

**Tiêu chí PASS:** Người học nêu được ít nhất **ba actor khác nhau**, mỗi actor có credential/permission/audit source riêng; không in token hoặc suy diễn quyền chưa kiểm.

## 13. Lab B — RBAC của ServiceAccount trên cluster `kind` riêng

**Mục tiêu:** Tạo ServiceAccount `report-reader` được `get/list pods` trong namespace lab, nhưng **không** được `get secrets` hoặc tạo Deployment. Dùng **impersonation của kubectl admin trong kind** để kiểm authorizer theo principal, không cần in token.

**Điều kiện:** Docker Engine hoặc container engine được kind hỗ trợ, `kind`, `kubectl`, Bash/WSL/Linux/macOS, khả năng tải cluster image. Tạo cluster dưới tên riêng; không dùng `--as` trên production. Nếu một cluster cùng tên đã tồn tại, dừng và chọn tên khác; không xóa/tác động cluster người khác.

### Bước 1. Tạo cluster sandbox một control-plane node

~~~bash
set -euo pipefail

LAB_CLUSTER="workload-id-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster lab da ton tai; khong ghi de" >&2
  exit 1
fi

mkdir -p "$HOME/workload-identity-lab"
cd "$HOME/workload-identity-lab"

# Một control-plane node là đủ cho lab RBAC.
kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Kỳ vọng:** Có một Node Ready trong cluster `kind-workload-id-lab`. Cluster creation có thể đổi current context, vì vậy **mọi lệnh Kubernetes tiếp theo dùng `--context "$CTX"`**. Không mở rộng quyền quản trị trên cluster khác.

### Bước 2. Tạo namespace, ServiceAccount, Role, RoleBinding

~~~bash
cat > rbac-lab.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: identity-lab
  labels:
    owner: workload-id-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-to-pod-reader
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: identity-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
YAML

kubectl --context "$CTX" apply --dry-run=client -f rbac-lab.yaml
kubectl --context "$CTX" apply -f rbac-lab.yaml
kubectl --context "$CTX" -n identity-lab get sa,role,rolebinding
~~~

**Kết quả mong đợi:** SA `report-reader` tồn tại. Role chỉ có `get/list pods`; RoleBinding chỉ trỏ đến đúng SA `identity-lab/report-reader`, không trỏ cả nhóm `system:serviceaccounts`.

### Bước 3. Kiểm quyền cho phép và từ chối

~~~bash
CTX="kind-workload-id-lab"
SA_USER="system:serviceaccount:identity-lab:report-reader"

# CHỈ chạy khi bạn có quyền cluster-admin trong kind sandbox.
# Lệnh trả yes/no; không dùng token của ServiceAccount.
kubectl --context "$CTX" auth can-i get pods \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i list pods \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i get secrets \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab --as="$SA_USER"
kubectl --context "$CTX" auth can-i list pods \
  -n default --as="$SA_USER"
~~~

**Dãy kết quả mong đợi:** `yes`, `yes`, `no`, `no`, `no`.

Nếu muốn kiểm tự động và phân biệt **deny** với **lỗi API/impersonation**, dùng hàm xác minh trả về chính xác `yes`/`no`:

~~~bash
check_sa_permission() {
  expected="$1"
  shift
  actual="$(kubectl --context "$CTX" auth can-i \
    "$@" --as="$SA_USER")" || {
    echo "ERROR: cannot query authorizer" >&2
    return 1
  }
  if [ "$actual" != "$expected" ]; then
    echo "FAIL: expected=$expected actual=$actual" >&2
    return 1
  fi
  echo "PASS: $expected for $*"
}

check_sa_permission yes get pods -n identity-lab
check_sa_permission yes list pods -n identity-lab
check_sa_permission no get secrets -n identity-lab
check_sa_permission no create deployments.apps -n identity-lab
check_sa_permission no list pods -n default
~~~

**Giới hạn quan trọng:** `--as=system:serviceaccount:...` yêu cầu người chạy có quyền `impersonate`, thường có ở kind admin. Đây là phép hỏi **authorization** cho username được yêu cầu. Nó **không** xác minh signature/issuer/audience/expiration/binding của token thật và cũng không chứng minh Pod đã mount token. Đó là mục đích của Lab C.

### Bước 4. So sánh human/admin và workload identity

~~~bash
CTX="kind-workload-id-lab"

# Kind kubeconfig admin thường có quyền này:
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab

# Cùng hành động với principal ServiceAccount hạn chế:
kubectl --context "$CTX" auth can-i create deployments.apps \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:report-reader
~~~

**Kỳ vọng:** Kind admin được phép, ServiceAccount bị từ chối. **Cùng API operation, khác principal → quyết định authorization khác nhau.** Không đưa kubeconfig admin vào Pod để bỏ qua RBAC.

### Bước 5. Dọn tài nguyên an toàn

**Chưa xóa kind cluster nếu sẽ làm Lab C.** Sau khi hoàn thành cả hai lab:

~~~bash
# Chỉ xóa kind cluster đã tự tạo trong Bước 1.
kind delete cluster --name workload-id-lab
~~~

Không dùng `kubectl delete rolebindings --all -A`, không xóa namespace production và không động tới cluster khác. File YAML có thể giữ để học vì không chứa token hoặc Secret.

## 14. Lab C — token không tự mount và token được project tường minh

**Mục tiêu:** Trên cluster `kind-workload-id-lab` của Lab B, tạo hai Pod **cùng ServiceAccount `report-reader`** nhưng có cấu hình credential mount khác nhau:

- `no-api-token` đặt `automountServiceAccountToken: false` và **không** tạo projected token volume.
- `with-projected-token` cũng đặt `automountServiceAccountToken: false` nhưng khai báo **projected ServiceAccount token volume** rõ ràng, thời hạn yêu cầu ngắn.

**An toàn:** Lab chỉ kiểm **sự hiện diện và metadata file token**, tuyệt đối không in JWT, không lấy token ra ngoài Pod và không gửi token tới dịch vụ ngoài. Vì token là bearer credential, việc `kubectl exec` vào Pod mang token phải được kiểm quyền chặt trong production; không làm việc đó trên Pod thật.

### Bước 1. Kiểm tra đúng cluster và ServiceAccount

~~~bash
CTX="kind-workload-id-lab"
kubectl --context "$CTX" get nodes
kubectl --context "$CTX" -n identity-lab get sa report-reader
~~~

Nếu cluster của Lab B đã bị xóa hoặc context không phải kind sandbox bạn tạo, **dừng**; không chạy manifest trên cluster khác để “kiểm token”.

### Bước 2. Tạo manifest hai Pod demo

~~~bash
cat > tokens-lab.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token
  namespace: identity-lab
  labels:
    app: no-api-token
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: with-projected-token
  namespace: identity-lab
  labels:
    app: with-projected-token
spec:
  serviceAccountName: report-reader
  # Chặn mount tự động, nhưng bên dưới vẫn khai explicit projection:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: projected-identity
          mountPath: /var/run/secrets/identity
          readOnly: true
  volumes:
    - name: projected-identity
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 600
              # Không đặt audience: dùng API audience mặc định
              # của cluster kind cho mục đích mô phỏng.
YAML

kubectl --context "$CTX" apply --dry-run=client -f tokens-lab.yaml
kubectl --context "$CTX" apply -f tokens-lab.yaml

kubectl --context "$CTX" -n identity-lab wait \
  --for=condition=Ready pod/no-api-token --timeout=180s
kubectl --context "$CTX" -n identity-lab wait \
  --for=condition=Ready pod/with-projected-token --timeout=180s
~~~

**Giải thích:**

- Cả hai Pod có **cùng SA identity** vì `serviceAccountName: report-reader`, nhưng token mount khác nhau.
- Token được project qua TokenRequest theo kubelet, giới hạn lifetime yêu cầu `expirationSeconds: 600`. **Thời gian sống thực và rotation do server/kubelet áp theo cấu hình**, không tự suy rằng đúng từng giây.
- `defaultMode: 0440` và `fsGroup: 10001` nhằm giới hạn đường đọc theo nhóm trong Pod trên cấu hình lab hỗ trợ. Quyền file thực tế phụ thuộc runtime, volume plugin và thiết lập bảo mật; phải xem metadata, không đoán.
- Trong production, nếu cần token cho cloud federation, phải chọn audience **đúng relying party**; không mặc định dùng token API audience cho cloud STS.
- Các Pods demo chỉ ngủ, **không sử dụng token để gọi API**. Điều đó cố ý tránh gửi bearer credential trong bài tập.

### Bước 3. Kiểm runtime mà không làm lộ token

~~~bash
CTX="kind-workload-id-lab"

kubectl --context "$CTX" -n identity-lab exec no-api-token \
  -- sh -ec '
    if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
      echo "FAIL: default API token exists unexpectedly" >&2
      exit 1
    fi
    if test -e /var/run/secrets/identity/token; then
      echo "FAIL: manual projection exists unexpectedly" >&2
      exit 1
    fi
    echo "PASS: no mounted API token"
  '

kubectl --context "$CTX" -n identity-lab exec with-projected-token \
  -- sh -ec '
    test -f /var/run/secrets/identity/token
    test -s /var/run/secrets/identity/token
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token

    # Chỉ đọc metadata, KHÔNG chạy cat/head/base64/jq trên token.
    ls -ln /var/run/secrets/identity/token
    echo "PASS: explicit projected token file exists"
  '
~~~

**Kỳ vọng:** Pod `no-api-token` không có token ở hai đường trên; Pod `with-projected-token` có file tại `/var/run/secrets/identity/token` nhưng không có default automount path.

**Chưa chứng minh:** File tồn tại **không chứng minh** JWT có chữ ký hợp lệ cho relying party, chưa chứng minh audience đúng cho cloud service, chưa chứng minh app đã gọi API, và không đảm bảo mọi container trong cùng Pod không thể đọc token. Muốn kiểm TokenReview/API authentication, cần bài kiểm riêng được phê duyệt với token handling, audit và không xuất token công khai.

### Bước 4. Đối chiếu PodSpec và RoleBinding

~~~bash
CTX="kind-workload-id-lab"

# Chỉ xem metadata Pod, không trích xuất credential.
kubectl --context "$CTX" -n identity-lab get pods \
  no-api-token with-projected-token -o custom-columns=\
NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken

kubectl --context "$CTX" -n identity-lab get rolebinding \
  report-reader-to-pod-reader -o yaml
~~~

**Kỳ vọng:** Cả hai cùng `SA=report-reader`, `AUTOMOUNT=false`. RoleBinding ở Lab B vẫn gắn vào SA và không phụ thuộc Pod có mount token hay không. **Dùng đúng identity không đồng nghĩa đã được cấp credential để dùng ngay.**

### Bước 5. Dọn cluster kind

~~~bash
# Chỉ xóa cluster riêng mà chính Lab B tạo.
kind delete cluster --name workload-id-lab
~~~

Nếu người học giữ cluster để kiểm, phải lưu ý Pod `with-projected-token` có credential được kubelet quản lý trong runtime. Không chụp snapshot hoặc xuất filesystem Pod cùng token ra artifact báo cáo.

### Tổng kết ba lab

| Lab | Bằng chứng thu được | Điều **không** được kết luận |
| --- | --- | --- |
| A — đọc-only | Human API identity, SA binding trong Pod, node placement | Không suy ra cloud IAM hoặc credential thật chỉ từ Pod name |
| B — kind RBAC | SA được get/list pods và bị từ chối Secrets/Deployment | Không chứng minh JWT TokenRequest được xác minh |
| C — projected token | Có/không có token mount theo manifest trong Pod | Không chứng minh cloud role, chữ ký token hay authorization ngoài Kubernetes |

## 15. Governance: danh tính phải gắn với owner và vòng đời

### 15.1. Identity inventory tối thiểu

Để quản lý thực tế, mỗi workload trong production nên có hồ sơ:

| Thuộc tính | Ví dụ mô tả | Lý do |
| --- | --- | --- |
| Workload owner | `team-payments`, on-call SRE | Chịu trách nhiệm thay đổi/incident |
| Kubernetes subject | `system:serviceaccount:payments:report-exporter` | Chủ thể RBAC thực |
| API use case | `get/list pods` trong `payments` | Lý do cấp quyền |
| API token policy | Không automount nếu không cần, hoặc token projected/TTL/audience | Hạn credential exposure |
| Cloud principal | IAM role/service principal đã duyệt, nếu có | Tách quyền cloud khỏi RBAC |
| Cloud trust | Issuer, audience, subject và conditions | Ngăn SA khác assume role |
| Network scope | Egress tới Kubernetes API/cloud STS/backend cụ thể | Giảm exfil/lateral movement |
| Runtime context | UID/GID, mount Secret, node pool, securityContext | Ứng phó compromise |
| Artifact trust | Image digest, signature/provenance, scan result | Xác minh code đang chạy |
| Audit/lifecycle | Request IDs, owner, review date, token expiry policy | Điều tra và thu hồi |

### 15.2. Khi ứng dụng thay đổi, quyền cũng phải được xét lại

Nếu app từ “chỉ đọc Pod” chuyển sang “tự tạo Job”, đừng bổ sung ngay `verbs: ["*"]`. Cần:

1. Phân tích lý do cần Kubernetes API và tác động nếu bị chiếm;
2. Tạo Role riêng `create jobs` đúng namespace, kiểm field/labels bằng admission nếu cần;
3. Tách identity của app chính và job controller khi kiến trúc cho phép;
4. Thử quyền được phép và cấm theo **RBAC thực**, không chỉ unit test;
5. Review Cloud IAM, storage, registry và network egress sau thay đổi;
6. Cập nhật runbook/on-call và cảnh báo theo principal.

**Lưu ý:** RBAC `create pods` hoặc `create jobs` có thể giúp chủ thể gián tiếp chạy code với ServiceAccount/volumes/quyền khác trong namespace nếu không có admission/RBAC bổ sung. Đánh giá quyền **theo khả năng thực tế**, không chỉ bảng verbs.

### 15.3. Quyền ServiceAccount và namespace bị xóa

Nếu xóa ServiceAccount:

- Pod đã dùng ServiceAccount đó có thể bị ảnh hưởng theo runtime/token lifecycle; việc xác thực token bound cần xét tình trạng object và phương pháp verifier;
- Cloud STS/session đã phát hành trước đó có thể có **thời hạn riêng**, không nhất thiết biến mất ngay khi xóa đối tượng Kubernetes;
- Secret/legacy token và RBAC/Cloud trust policy phải được audit, cleanup và thu hồi theo cơ chế tương ứng;
- Log/audit lịch sử nên giữ đủ để điều tra nhưng không giữ credential raw.

**Không** hứa một thao tác `kubectl delete serviceaccount` tự thu hồi mọi credential ngoài Kubernetes. Phân biệt revocation đối với Kubernetes API, token validation bởi bên thứ ba và cloud session đã được cấp.

## 16. Kiểm tra an toàn ở CI/CD, admission và runtime

### 16.1. Cổng bảo mật khi review manifest

Các kiểm tra tự động theo policy:

1. **Danh tính:** `serviceAccountName` chỉ rõ cho workload cần Kubernetes API; không dùng chung SA đặc quyền hoặc mặc định cho tất cả ứng dụng.
2. **Không cần token:** `automountServiceAccountToken: false` ở Pod/SA phù hợp; không có projected credential thừa.
3. **Cần token:** có lý do nghiệp vụ, projected token với audience/TTL phù hợp và không log; Role/RoleBinding tối thiểu.
4. **RBAC:** chặn wildcard verbs/resources, quyền `impersonate`, `escalate`, `bind`, `get secrets` không có approval; kiểm cả ClusterRoleBinding.
5. **Cloud trust:** issuer/audience/subject đúng ServiceAccount và namespace; chặn wildcard, node IAM không bị kế thừa bất ngờ.
6. **Runtime:** cấm privileged/hostPath/hostNetwork không được duyệt, không mount kubeconfig/host credentials, hạn `kubectl exec` và debug containers.
7. **Data plane:** NetworkPolicy egress, mTLS/service authorization và Secret scopes tương ứng với quyền của workload.
8. **Supply chain:** image pinned digest đã ký, SBOM/scan và policy runtime; không dùng identity của CI release làm identity của Pod.

### 16.2. Pseudocode admission policy (không apply trực tiếp)

~~~text
FOR each Pod create/update:
  IDENTIFY namespace, owner, serviceAccountName, workload classification
  IF app does not require Kubernetes API:
    REQUIRE automountServiceAccountToken == false
    DENY unintended projected ServiceAccount tokens
  ELSE:
    REQUIRE approved workload ServiceAccount
    REQUIRE projected token configuration per audience/TTL policy

  DENY privileged and unapproved host credential mounts
  DENY use of privileged SA outside approved workloads
  REQUIRE image signature/digest and runtime hardening gates

FOR every Role/RoleBinding/ClusterRoleBinding change:
  CHECK owner, target subjects, verbs/resources, namespaces
  DENY unapproved wildcard or impersonate/escalate/bind capabilities
  AUDIT change with reviewed GitOps commit

FOR cloud workload identity association:
  REQUIRE exact issuer, allowed audience and narrow subject
  REQUIRE minimal role actions/resources and rotation/audit policy
~~~

Đây là **logic chính sách**, không phải CEL/YAML của một engine cụ thể. Admission Kubernetes không thể tự xác nhận IAM cloud provider và cấu hình metadata nếu không tích hợp nguồn chứng cứ bổ sung; cần CI/IaC policy và đánh giá platform.

### 16.3. Audit ServiceAccount đang được dùng (chỉ đọc)

~~~bash
NS="security-sandbox"

# Mỗi dòng chỉ in thông tin cấu hình, không đọc token.
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.serviceAccountName // "default"),
      (.spec.automountServiceAccountToken // "inherit" | tostring),
      (.spec.nodeName // "UNSCHEDULED")
    ] | @tsv
  '

# Liệt kê RoleBindings cho review subject, không trích credential:
kubectl get rolebindings -n "$NS" -o yaml
~~~

**Giới hạn:** `get rolebindings` không bao gồm ClusterRoleBindings, authorization webhooks hoặc quyền cloud; `automountServiceAccountToken` thiếu field có thể kế thừa từ ServiceAccount. Audit chuẩn phải kết hợp RBAC effective permissions, admission, token projection, Cloud IAM và sự kiện thực tế.

### 16.4. Bằng chứng cho một release an toàn

Chỉ nên báo “workload identity ready” khi có:

- **KSA principal** đúng namespace/name và Role/RoleBinding theo least privilege;
- **Token exposure decision** đã được kiểm (không cần token → không mount; cần → audience/TTL/binding phù hợp);
- **Cloud role** nếu cần, trust relation không wildcard và metadata access được kiểm;
- **Runtime** không cấp đặc quyền host/volume/API hơn mục tiêu;
- **Phép thử âm tính** đối với SA khác, namespace khác, quyền Secret và cloud role không hợp lệ;
- **Audit** gắn request tới đúng principal và owner, có playbook revoke/rotate khi lộ credential.

## 17. Phát hiện và ứng phó khi credential bị lộ hoặc danh tính bị lạm dụng

### 17.1. Tín hiệu thường gặp

- API audit cho thấy `system:serviceaccount:namespace:name` đọc nhiều Pod/Secret bất thường, từ IP hoặc thời điểm lạ;
- Một workload không có use case Kubernetes API vẫn liên tục gửi request tới API server;
- Cloud STS ghi nhận workload assume role từ namespace, cluster hoặc ServiceAccount không thuộc allowlist;
- Debug command hoặc CI logs in JWT, kubeconfig, `Authorization` header;
- Node kubelet credential được dùng từ vị trí không phải Node, hoặc một Node đòi đọc tài nguyên ngoài Pod đã gán;
- Pod bất ngờ gắn privileged ServiceAccount, projected token với audience mới hoặc mount host credentials;
- Các egress flows ra ngoài trust domain xuất hiện sau khi app bị RCE.

### 17.2. Playbook xử lý theo nguồn credential

1. **Triage:** xác định đang nghi **human token**, **kubelet/Node credential**, **ServiceAccount token** hay **cloud federated session**; có thể nhiều loại cùng bị ảnh hưởng.
2. **Giữ chứng cứ:** Kubernetes API audit, admission decisions, node kubelet/CRI logs, pod spec, image digest, cloud STS/IAM audit, identity mappings; che/redact token và Secret values.
3. **Khoanh vùng:** actor/namespace/SA/node, affected Pods, endpoints đã gọi, Cloud IAM resource, network destinations, thời gian phát hành/hết hạn/token rotation.
4. **Chặn sử dụng mới:** giới hạn RBAC/RoleBinding, cloud IAM/trust, workload egress hoặc cô lập Pod/Node theo incident policy. **Thao tác đổi/xóa SA, cordon/drain node có thể gián đoạn**; cần người chịu trách nhiệm phê duyệt.
5. **Thu hồi/rotate theo đúng hệ:** human SSO sessions/kubeconfig, node certificates/instance IAM, workload projected tokens/ServiceAccount bindings và cloud STS sessions có thể cần các bước **khác nhau**.
6. **Kiểm tác động:** Pod cùng ServiceAccount, co-resident containers, mounted Secrets, backend data, image registry/signing keys, user impersonation và Cloud API activity.
7. **Phục hồi:** redeploy image digest được tin cậy, tạo ServiceAccount/role có quyền hạn hẹp, khôi phục credential path an toàn, reboot/reprovision Node nếu host compromise.
8. **Xác minh deny:** principal cũ/sai namespace không làm được quyền cũ, Pod không cần API token không được mount, cloud trust mới từ chối audience/subject lạ, audit lại bình thường.
9. **Đóng sự cố:** lưu root cause, owner, khoảng ảnh hưởng, các session còn hiệu lực, cải tiến monitoring, lab/drill và kế hoạch loại bỏ legacy credentials.

### 17.3. Đối chiếu khi token bị lộ

| Credential | Điều cần xem xét khi revoke | Không nên giả định |
| --- | --- | --- |
| Human SSO/OIDC | IdP session, group membership, kubeconfig credential plugin, API audit | Xóa kubeconfig local thu hồi mọi session |
| Node kubelet cert | Certificate lifecycle, node bootstrap, kubelet identity, Node authorizer, node/cloud IAM | Cordon Node tự thu hồi cloud credentials |
| Kubernetes SA JWT | Thời hạn, bound object, RBAC và xác minh TokenReview, legacy secrets | Xóa Pod tự hủy mọi cloud session đã cấp |
| Cloud temporary credential | STS/session TTL, trust role, resource policy, provider revoke mechanisms | Đổi Kubernetes RoleBinding lập tức vô hiệu cloud session |
| Service mesh/mTLS cert | CA trust, cert lifetime/rotation, mesh authorization | Thay KSA name tự đổi cert đã phát hành |

**Nhận thức quan trọng:** “Đổi tên” hoặc “xóa file token” trên container không phải phương pháp thu hồi đáng tin cho bearer credential đã bị copy. Cần đổi **quyền tại nơi xác minh**, xoay credential và xử lý session ở downstream theo khả năng của từng provider.

## 18. Checklist trước khi triển khai production

| Hạng mục | Điều kiện PASS | Bằng chứng cần lưu |
| --- | --- | --- |
| Human identity | SSO/MFA, tài khoản riêng, nhóm/role được duyệt | IdP/RBAC records, API audit |
| Node identity | Kubelet creds có lifecycle, Node authorizer/NodeRestriction phù hợp | Node bootstrap/cert/audit/config |
| Workload SA | SA riêng, đúng namespace, không dùng privileged default | PodSpec + SA inventory |
| RBAC | Verb/resource/namespace hẹp, không wildcard không duyệt | Role/Binding review + tests |
| Impersonation | Quyền `impersonate/bind/escalate` kiểm soát chặt | RBAC/approval/audit |
| Token mount | Không dùng → `automount=false`; dùng → projection có lý do | Pod runtime check |
| Token security | Không log/copy token, hạn TTL/audience, rotation | Static scan/CI logs/review |
| Cloud IAM | Exact issuer+audience+subject, role scope hẹp | STS/IAM trust/config tests |
| Node metadata | Node role tối thiểu, metadata isolation phù hợp | Provider config, negative test |
| Pod hardening | Non-root, cap drop, no privilege escalation, no host mounts | SecurityContext/admission |
| Network | Egress đúng API/STS/service, service auth/mTLS nếu cần | NetworkPolicy + CNI logs |
| Secrets | Không mount kubeconfig admin, Secret scope và file permissions đúng | Secrets policy/mount audit |
| Supply chain | Image digest đã scan/ký, SBOM/provenance | Release gate/verification logs |
| Audit | Kubernetes/cloud/mesh logs truy được principal và thời điểm | Dashboard/retention/runbook |
| Negative tests | SA khác/namespace khác không được Secret/cloud role | Test results không lộ token |
| Lifecycle | Chủ sở hữu, offboarding/rotation/revoke/DR rõ | Identity inventory, incident drill |

**Tiêu chí đạt bài:** Người học giải thích được ba loại principal, không đồng nhất SA name với JWT, biết kiểm RBAC theo principal và kiểm token mount riêng, hiểu Node IAM khác Kubernetes Node identity và xây cloud federation trust hạn issuer/audience/subject. Tất cả bài thực hành không cần xuất token, khóa hay Secret value.

## 19. Câu hỏi tự đánh giá và bài tập tình huống

### Câu hỏi kiến thức

**Câu 1.** Một developer đăng nhập qua SSO chạy `kubectl get pods`. Kubernetes API đang nhận human identity, node identity hay workload identity?

**Câu 2.** Pod chạy với `runAsUser: 10001` và `serviceAccountName: report-reader`. Hai giá trị này quản lý cùng một hệ thống quyền không?

**Câu 3.** Một kubelet sử dụng certificate có `CN=system:node:worker-1`. Nó có tự được quyền cluster-admin không?

**Câu 4.** Kubernetes Namespace `payments` có ServiceAccount `report-reader`. API username chuẩn của nó là gì?

**Câu 5.** Một Pod có `automountServiceAccountToken: false`. Có thể kết luận Pod không có bất kỳ cloud credential hoặc API credential nào khác không?

**Câu 6.** Hai Pod dùng cùng ServiceAccount, nhưng token projected được bound theo từng Pod. RBAC Kubernetes có tự cho hai Pod quyền khác nhau không?

**Câu 7.** Phải kiểm những gì trước khi tin một ServiceAccount JWT đã được mã hóa base64?

**Câu 8.** Tại sao RoleBinding cho phép `get pods` không cấp quyền `GetObject` trên cloud object storage?

**Câu 9.** Một cloud IAM role được liên kết với subject wildcard `system:serviceaccount:*:*`. Vì sao có rủi ro?

**Câu 10.** Một Pod không mount Kubernetes API token nhưng có thể gọi cloud metadata endpoint. Nguy cơ nào vẫn còn?

**Câu 11.** `kubectl auth can-i --as=system:serviceaccount:...` thành công có chứng minh JWT thật của Pod đã có signature/audience đúng không?

**Câu 12.** Khi Pod `no-api-token` không có file mặc định, tại sao vẫn phải kiểm RoleBinding và admission?

**Câu 13.** Nếu attacker đọc được ServiceAccount token từ Pod nhưng không có Kubernetes `get secrets`, liệu có thể còn đường tấn công khác không?

**Câu 14.** Vì sao xóa ServiceAccount hoặc RoleBinding không phải lúc nào cũng thu hồi tức thì cloud sessions?

**Câu 15.** Có nên dùng cùng Kubernetes ServiceAccount cho frontend và signing/release job không? Vì sao?

**Câu 16.** Nhà cung cấp cloud sử dụng STS để đổi OIDC assertion lấy IAM credentials. Tổ chức cần ràng buộc những claim nào?

**Câu 17.** Đổi tên Pod có làm nó trở thành một Kubernetes user mới không?

**Câu 18.** Khi điều tra API audit, cách nào phân biệt request từ kubelet với request từ workload trong Pod?

**Câu 19.** Nếu human SSO user có quyền tạo privileged Pod và mount host credentials, chỉ từ chối `get secrets` đã đủ ngăn đọc dữ liệu nhạy cảm chưa?

**Câu 20.** Một workload có mTLS SPIFFE identity đã được xác thực. Nó có tự được phép gọi Kubernetes API hoặc cloud KMS không?

### Đáp án gợi ý

1. **Human identity.** Kubeconfig/IdP xác thực developer; Pod và Node không đại diện cho lệnh `kubectl` của người đó.
2. **Không.** UID/GID kiểm quyền Linux process/filesystem; ServiceAccount xác thực với Kubernetes API và có RBAC riêng.
3. **Không.** Node authorizer/authorization config phải giới hạn kubelet theo Node/Pod đã phân công; kubelet không nên có cluster-admin.
4. `system:serviceaccount:payments:report-reader`.
5. **Không.** Có thể có explicit projected token, env Secret, CSI credential, host mounts hoặc cloud metadata. Chỉ tắt *automatic* SA token mount.
6. **Không mặc nhiên.** Pod-bound tokens có thể khác token contents/expiration/binding nhưng cùng ServiceAccount username theo RBAC. Muốn khác scope, dùng identity/authorization thiết kế riêng.
7. Kiểm chữ ký, trusted issuer/JWKS, audience, subject, expiry/not-before nếu có, bound object và policy của relying party. **Decode không phải verify.**
8. Vì Kubernetes RBAC và Cloud IAM là hai hệ authorization riêng; cần cloud principal/trust/role policy phù hợp.
9. Vì không giới hạn namespace/ServiceAccount, workload không thuộc allowlist có thể đủ điều kiện assume role nếu issuer/audience khác phù hợp.
10. Pod có thể lấy **node cloud identity** hoặc credential khác qua metadata nếu host/provider không hạn; RBAC và automount không tự chặn.
11. **Không.** `--as` (khi được phép) chỉ kiểm authorizer theo principal được impersonate, không sử dụng JWT thật.
12. RoleBinding xác định quyền **nếu** SA có credential hợp lệ; admission xác định ai được dùng SA và có quyền mount token bằng cách khác.
13. **Có.** Token có thể gọi APIs khác được phép, các API discovery endpoints, hoặc được một relying party khác cấu hình sai tin; compromise còn có thể đọc data qua mount, egress và local privilege.
14. Cloud temporary credentials/sessions có TTL và cơ chế thu hồi riêng. Xóa đối tượng Kubernetes không luôn tác động ngay đến downstream token đã đổi.
15. **Không nên.** Frontend public-facing và signer có trust/threat model khác; chia sẻ SA sẽ làm tăng blast radius của RCE và quyền ký.
16. Exact trusted issuer, audience, subject đúng namespace/SA, thêm điều kiện cluster/provider khi phù hợp; resource/action scope hẹp, không wildcard vô lý.
17. **Không.** Pod name là object metadata; API caller identity phụ thuộc ServiceAccount token/credential hoặc impersonation, không phải tên Pod.
18. Audit UserInfo thường có `system:node:<node>` cho kubelet và `system:serviceaccount:<ns>:<sa>` cho SA; đối chiếu groups, nguồn request và lịch sử cấp credential.
19. **Chưa đủ.** Quyền tạo privileged Pod/mount host hay exec vào Pod có Secret có thể tạo đường truy cập gián tiếp; cần RBAC+admission+runtime isolation.
20. **Không.** SPIFFE/mTLS identity chỉ được cấp quyền ở những relying parties có trust/policy tương ứng; RBAC/Cloud IAM cần xác thực và authorization riêng.

### Bài tập nhóm: phân loại danh tính cho một sự cố

Một Deployment `frontend` chạy Linux UID 10001, dùng ServiceAccount `storefront:web`, được giao cloud object storage role thông qua federation. Developer Alice có quyền `kubectl logs` nhưng không được `kubectl exec`. Node `worker-7` có kubelet cert và cloud instance profile để attach logs/disk. Một API audit báo:

~~~text
username = system:serviceaccount:storefront:web
verb = list
resource = secrets
namespace = storefront
decision = deny
~~~

Hãy trả lời:

1. Actor ở API request là ai? Có thể khẳng định Alice đã gọi API không?
2. Việc request bị từ chối có chứng minh credential của Pod không bị lộ không?
3. UID 10001, Node kubelet certificate và cloud role khác nhau ở điểm nào?
4. Cần xem logs nào để phát hiện quyền cloud bị lạm dụng?
5. Phản ứng nào giảm nguy cơ trước mắt mà không âm thầm nâng quyền?

**Gợi ý:** Actor theo UserInfo là SA `storefront:web`; không suy từ audit một mình ra người điều khiển process. Một request `deny` cho thấy RBAC/action đó bị chặn, **không phủ định** token compromise hoặc các quyền khác. UID kiểm Linux, kubelet cert kiểm node API, cloud role kiểm cloud API. Kiểm cloud STS/role assumptions, object storage audit, Kubernetes API audit, runtime process/network và Secret volume accesses. Giữ bằng chứng, giảm egress và quyền, đánh giá token/role session, vá nguồn exploit, thay thế Pod từ image đã kiểm, xoay credentials theo playbook.

## 20. Tài liệu tham khảo

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính workload, ServiceAccount và phạm vi namespaced.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, automount, token projection và TokenRequest.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): human/ServiceAccount authentication, tokens, issuer/audience và TokenReview.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): các mô hình authorization và quyết định allow/deny.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole, RoleBinding và subject user/group/ServiceAccount.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction và điều kiện bảo vệ Node.
- [Kubernetes — ServiceAccount Token Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, bound tokens, legacy token lifecycle và verification.
- [Kubernetes — User Impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation): ý nghĩa/giới hạn của `--as` và bảo mật impersonation.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit events và policy lưu bằng chứng.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): bảo vệ Secret và quyền truy cập.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hardening workload, hạn privileged và host mounts.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): tạo và xóa cluster sandbox.
- [AWS EKS — IAM Roles for Service Accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): OIDC federation với EKS, audience/subject và trust.
- [AWS EKS — Pod Identities](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html): cơ chế EKS Pod Identity riêng so với IRSA.
- [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): mapping workload với Cloud IAM.
- [Microsoft Learn — AKS Workload Identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview): federated identity credentials và workload identity.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): service identities, SVID và mTLS trust domain.

**Điểm cốt lõi:** **Người dùng, node và workload là ba chủ thể khác nhau**: con người xác thực với SSO/kubeconfig và quyền theo người/nhóm; kubelet xác thực với node credential và chỉ nên có quyền quản lý node/Pod được phân công; ứng dụng dùng ServiceAccount hoặc workload identity để gọi đúng API. **Linux UID, Pod name, Kubernetes RBAC và Cloud IAM không tự thay thế nhau.** Hãy cấp quyền tối thiểu theo từng principal, giới hạn token audience/TTL và đường mount, bảo vệ Node/cloud metadata, kiểm chứng cả trường hợp **ALLOW/DENY**, và giữ audit đủ để phân biệt danh tính thật khi điều tra sự cố container.




