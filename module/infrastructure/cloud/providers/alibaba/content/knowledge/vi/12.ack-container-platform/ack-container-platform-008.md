# Tích hợp RAM, RBAC và danh tính cho Pod trên Alibaba Cloud ACK

> **Chương:** Nền tảng container ACK
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Tìm hiểu xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Một nền tảng học trực tuyến chạy nhiều ứng dụng Spring Boot trong **Alibaba Cloud Container Service for Kubernetes (ACK)**: `course-api` đọc metadata từ RDS, `media-worker` tải object từ OSS, `billing-api` ghi hóa đơn, còn các kỹ sư cần vận hành Deployments trong namespace của nhóm. Nếu toàn bộ Pod trên một node dùng chung quyền của ECS worker role, một Pod bị chiếm quyền có thể gọi Alibaba Cloud API với phạm vi lớn hơn chức năng của nó. Nếu cấp Kubernetes `cluster-admin` cho mọi kỹ sư, một lỗi thao tác có thể ảnh hưởng cả cluster.

Cần tách **ba lớp danh tính/ủy quyền**: (1) **Resource Access Management (RAM)** cho người hoặc pipeline thao tác tài nguyên Alibaba Cloud; (2) **Kubernetes Role-Based Access Control (RBAC)** cho hành động lên tài nguyên trong cluster; (3) **RAM Roles for Service Accounts (RRSA)** dùng OpenID Connect (OIDC) và Security Token Service (STS) để Pod nhận credential tạm với quyền Alibaba Cloud phù hợp. Ba lớp này bổ sung nhau, **không thay thế cho nhau**.

Bài học tập trung ACK managed/ACK Pro và các biến thể được tài liệu RRSA hỗ trợ. Các tài nguyên, tên bucket, account ID, cluster ID, image và Region trong ví dụ đều là **placeholder/lab**; không chạy thay đổi quyền trong production nếu chưa có thẩm quyền. Hướng dẫn dựa trên tài liệu Alibaba Cloud cập nhật năm 2026; giao diện, quota và SDK có thể đổi theo Region/cluster.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **RAM identity**, **Kubernetes user**, **Kubernetes ServiceAccount**, **RAM role**, **OIDC provider**, **STS token** và **ECS worker role**.
2. Phân loại đúng yêu cầu quyền: **RAM/ACK API**, **Kubernetes API/RBAC**, hay **cloud service API từ Pod**.
3. Cấp quyền cho RAM user/role truy cập ACK cluster và thao tác tài nguyên theo đúng namespace mà **không cấp cluster-admin đại trà**.
4. Tạo `Role`, `RoleBinding`, `ClusterRole` và `ClusterRoleBinding`; hiểu các rủi ro `secrets`, `pods/exec`, `serviceaccounts` và quyền tạo Pod.
5. Bật RRSA trên ACK, lấy **OIDC issuer URL** và **OIDC provider ARN**, tạo RAM role có trust policy ràng buộc chính xác `oidc:sub`.
6. Sử dụng `ack-pod-identity-webhook`, ServiceAccount annotation và STS credentials tạm để Pod gọi OSS/API mà không ghi AccessKey tĩnh.
7. Kiểm tra **allow/deny** giữa namespace, ServiceAccount và cloud role, biết đọc lỗi 401/403 từ Kubernetes/STS/OSS.
8. Giảm nguy cơ lộ credential qua node metadata, container privileged/hostNetwork, kubeconfig, logs hoặc khả năng chiếm quyền ServiceAccount.
9. Thiết kế audit, rotation/revocation, recovery, kiểm soát chi phí và quy trình bàn giao cấu hình production.

## 2. Tình huống: ba ứng dụng, ba nhóm quyền

Giả sử ACK cluster `ack-learning-lab` trong một VPC, có ba namespace:

| Namespace | Workload | Nhu cầu Kubernetes | Nhu cầu Alibaba Cloud |
|---|---|---|---|
| `courses` | Spring Boot `course-api` | Đọc ConfigMap cùng namespace, không quản lý cluster | Chỉ đọc object `courses/private/*` trong một OSS bucket |
| `media` | `media-worker` | Xem Job/Pod của chính namespace theo phân công | Chỉ ghi object vào `media/processed/*` |
| `billing` | `billing-api` | Không cần gọi Kubernetes API từ process ứng dụng | Đọc secret từ dịch vụ quản lý bí mật hoặc quyền cloud API được phê duyệt |
| `platform` | Người vận hành | Đọc đa namespace, quản lý node pool bằng vai trò được giao | Quyền RAM trên ACK/ECS/VPC theo nhiệm vụ |

Nếu cấp một RAM role có toàn quyền OSS cho **cả ba Pod**, ranh giới giữa `courses`, `media` và `billing` bị mất. Nếu cấp một `RoleBinding` cho `course-api` quyền xem Pods, **điều đó không tự cấp** quyền đọc OSS. Nếu cấp RAM `oss:GetObject` cho Pod, **điều đó không tự cấp** quyền `kubectl get secrets`. Phân tách này là nền tảng của thiết kế least privilege.

### 2.1. Bảng “ai làm gì, cần quyền nào?”

| Chủ thể | Hành động | Lớp kiểm soát chính |
|---|---|---|
| Kỹ sư đăng nhập ACK console và xem danh sách clusters | Gọi ACK OpenAPI, xem cloud resources | RAM policy cho người/role |
| Kỹ sư dùng `kubectl get deployments -n courses` | Gọi Kubernetes API vào một namespace | Kubernetes RBAC, cộng đường xác thực ACK phù hợp |
| CI/CD tạo Deployment ở `courses` | Gọi Kubernetes API tạo resources | RAM/SSO identity + RBAC, hoặc Kubernetes identity/credential chuyên biệt |
| `course-api` gọi `OSS GetObject` | Gọi OSS cloud API từ container | RAM role cho Pod qua RRSA/STS và OSS bucket policy |
| `course-api` liệt kê Pods trong namespace | Gọi Kubernetes API trong cluster | Kubernetes ServiceAccount và RBAC |
| kubelet/CSI/CCM thao tác ECS, SLB, cloud disks | Dịch vụ hạ tầng điều khiển tài nguyên cloud | ACK service roles hoặc worker RAM role phù hợp |
| Internet user gọi `/api/courses` | HTTP vào ứng dụng | Application authn/authz + Ingress/ALB/WAF; không phải ACK RBAC |
| Spring Boot gọi RDS MySQL | TCP/JDBC và quyền dữ liệu | Network/SG/whitelist, database user/TLS/secret; RAM chỉ khi thao tác cloud API |

**Không nhầm RBAC với HTTP authorization:** Kubernetes RBAC chỉ quản lý request tới **Kubernetes API server**. Nó không biết người dùng nào được mua khóa học hoặc xem hóa đơn trong Spring Boot.

## 3. Kiến trúc danh tính nhiều lớp

```mermaid
flowchart TB
    Human["Kỹ sư / CI với IAM/SSO + MFA"] --> RAM["Alibaba Cloud RAM policies\nQuyền ACK OpenAPI"]
    RAM --> ACKAUTH["ACK cluster authentication"]
    ACKAUTH --> K8S["Kubernetes RBAC\nRole / ClusterRole + Bindings"]
    K8S --> KAPI["Kubernetes API\nPods / Deployments / Secrets"]

    subgraph Cluster["ACK cluster trên VPC"]
      Pod["Pod course-api\nserviceAccountName: course-oss-reader"]
      SA["Kubernetes ServiceAccount\ncourses/course-oss-reader"]
      Token["Projected OIDC token\nshort-lived, bound to SA"]
      Pod --> SA
      SA --> Token
    end
    Token --> STS["Alibaba Cloud STS\nAssumeRoleWithOIDC"]
    STS --> Trust["RAM role trust policy\nOIDC issuer / aud / sub"]
    Trust --> Role["RAM role permission policy\nOSS GetObject cho đúng prefix"]
    Role --> OSS["OSS private bucket / object"]
    K8S -.->|"Không cấp OSS access"| OSS
    Role -.->|"Không cấp Kubernetes API verbs"| KAPI
```

### 3.1. Hai hệ thống RBAC/RAM có “role” nhưng không giống nhau

| Thuật ngữ | Hệ thống | Nội dung |
|---|---|---|
| RAM user | Alibaba Cloud RAM | Danh tính lâu dài của người hoặc ứng dụng cũ; nên ưu tiên role/SSO |
| RAM role | Alibaba Cloud RAM/STS | Chính sách cho phép gọi cloud API; được assume qua trust và cấp credentials tạm |
| Kubernetes ServiceAccount | Kubernetes | Danh tính **workload** gắn với một namespace |
| Kubernetes Role | Kubernetes RBAC | Bộ quyền trên tài nguyên **namespace-scoped** |
| Kubernetes ClusterRole | Kubernetes RBAC | Bộ quyền có thể dùng cluster-wide hoặc được binding trong namespace |
| RoleBinding | Kubernetes RBAC | Gắn Role hoặc ClusterRole cho subject trong **một namespace** |
| ClusterRoleBinding | Kubernetes RBAC | Gắn ClusterRole cho subject trên **toàn cluster** |
| ECS instance RAM role | Alibaba Cloud/ECS | Quyền cloud API của node, thường dùng cho hạ tầng và một số tác vụ node |
| OIDC provider | RAM federation | Nguồn tin cậy xác thực Kubernetes ServiceAccount token |
| STS AssumeRoleWithOIDC | Alibaba Cloud STS | Đổi OIDC token hợp lệ lấy credential RAM role tạm |

**Không có cơ chế tự động** để một Kubernetes `RoleBinding` gắn một RAM role cloud thành quyền OSS. Khi cùng dùng từ “role”, luôn hỏi **role đó do RAM hay Kubernetes quản lý**.

### 3.2. Luồng đăng nhập của người và luồng danh tính workload

**Người vận hành:** SSO/RAM → được phép gọi API/nhận kubeconfig theo RAM → ACK xác thực principal → Kubernetes RBAC quyết định `get/list/create/update/delete` trên từng resource.

**Pod:** Scheduler tạo Pod với `serviceAccountName` → ACK mount projected OIDC token → Pod/SDK gọi STS → STS xét **trust policy** của RAM role → credentials tạm → OSS/RAM policy và bucket policy quyết định hành động cloud API.

Một Pod có thể **không có RBAC verbs đáng kể** mà vẫn đọc đúng object OSS khi RRSA được cấp. Ngược lại, một service account có `list pods` không đồng nghĩa có credentials để đọc OSS.

## 4. Lớp RAM: cho phép ai quản trị ACK và tài nguyên cloud?

### 4.1. RAM quản lý gì?

RAM dùng system policies hoặc custom policies cho các hành động như tạo/list/upgrade/delete ACK clusters, node pools, xem/đổi một số thông số mạng, logging/monitoring và các cloud APIs phụ thuộc.

Với RAM user hoặc RAM role **chưa được cấp quyền**, không được mặc định là có quyền gọi ACK OpenAPI. Alibaba Cloud account có quyền cloud mặc định rộng, nhưng không nên dùng root account để vận hành hàng ngày. ACK sử dụng các service-linked roles để tự thao tác cloud resources theo chức năng; những role đó **không phải quyền của ứng dụng Spring Boot**.

Ví dụ nguyên tắc:

- RAM role `ack-platform-viewer`: chỉ đọc thông tin cluster được giao, không xóa cluster.
- RAM role `ack-developer-deploy`: gọi APIs cần lấy kubeconfig và thực hiện triển khai, không tự cấp quyền trên toàn account.
- RAM role `ack-operator`: quản lý các node pools/cluster resources được phê duyệt.
- RAM role `ack-identity-admin`: quản lý quyền RAM và trust policies với thay đổi được review.
- RAM role `course-oss-reader`: dành riêng cho **ServiceAccount workload**, không phải role để kỹ sư đăng nhập ACK.

### 4.2. Không cấp AliyunCSFullAccess theo thói quen

Policy hệ thống `AliyunCSFullAccess` cung cấp quyền ACK API rộng nhưng **không tự cấp mọi Kubernetes RBAC permission**. Dùng cho lab hoặc người có trách nhiệm quản trị thật sự, không coi đó là policy mặc định cho tất cả developers.

Đối với nhu cầu hẹp, dùng custom RAM policies tham khảo tài liệu ACK **Grant cluster and cloud resource access with RAM**. Một số hành động như xem kubeconfig hoặc console terminal có API permission riêng (ví dụ `cs:DescribeClusterUserKubeconfig`). Phải đối chiếu **action, resource ARN và dependent permissions** theo bảng API chính thức trước khi tạo policy; đừng sao chép ARN của một dịch vụ khác rồi thử bằng AdministratorAccess.

### 4.3. Cấp RAM rồi cấp RBAC đúng thứ tự

Để một developer đọc/triển khai tài nguyên:

1. Chọn danh tính người dùng **RAM role/SSO** thay vì đưa AccessKey lâu dài.
2. Cấp RAM permissions **tối thiểu** để truy cập cluster/API cần thiết.
3. Vào **ACK console → Authorizations (Authorization Management)**.
4. Chọn **RAM Users** hoặc **RAM Roles**, chọn đúng principal.
5. Thêm permission cho **đúng cluster/namespace**, chọn predefined `Developer`, `Restricted User` hoặc `Custom`.
6. Đăng nhập dưới principal thực và chạy `kubectl auth can-i` để kiểm đúng ALLOW/DENY.
7. Kiểm thêm nếu principal cần console exec/logs hoặc API khác — không nâng quyền tất cả chỉ vì một action thiếu.

Theo cơ chế ACK, console **bind custom ClusterRole**, nhưng không bind custom **Role** cho RAM user/role trực tiếp qua trang này. Với Kubernetes ServiceAccount nội bộ, bạn vẫn có thể dùng `Role` và `RoleBinding` theo Kubernetes chuẩn.

## 5. Lớp Kubernetes RBAC: quyền trong cluster

### 5.1. Authentication khác authorization

Kubernetes API server trước hết xác định principal là ai (xác thực), sau đó RBAC xem hành động có được phép không (ủy quyền). Ví dụ lỗi:

```text
Error from server (Forbidden):
pods is forbidden: User "system:serviceaccount:courses:course-api"
cannot list resource "pods" in API group "" in the namespace "billing"
```

Khi thấy `Forbidden`, không nên kết luận cluster DNS hay OSS network lỗi. Principal đã đến Kubernetes API nhưng không được phép theo chính sách hiện hành.

RBAC có các thành phần:

| Resource | Scope | Công dụng |
|---|---|---|
| `Role` | Một namespace | Định nghĩa verbs/resources trong namespace đó |
| `RoleBinding` | Một namespace | Binding Role hoặc ClusterRole tới user/group/ServiceAccount trong namespace |
| `ClusterRole` | Toàn cluster (định nghĩa) | Quyền trên resource cluster-scoped hoặc mẫu dùng nhiều namespace |
| `ClusterRoleBinding` | Toàn cluster | Gắn ClusterRole trên tất cả namespaces/cluster-scoped resources |

**Chú ý:** Một `ClusterRole` **không tự cấp quyền**. Nếu nó được bind bằng `RoleBinding` trong namespace `courses`, quyền namespaced chỉ có hiệu lực **ở courses**; bind bằng `ClusterRoleBinding` mới mở rộng toàn cluster.

### 5.2. Kubernetes RBAC chỉ có quy tắc Allow

Trong Kubernetes RBAC, `rules` là danh sách quyền **được cho phép**; không có explicit `Deny` rule. Nếu principal nhận quyền từ nhiều bindings, quyền được **cộng dồn**. Một RoleBinding hẹp **không thể phủ quyết** ClusterRoleBinding `cluster-admin` có sẵn.

Khi thu hồi quyền, phải tìm **tất cả bindings** của principal. Với RAM user/role có quyền qua ACK console, xem cả preset và custom bindings do ACK tạo; không kết luận “đã xóa một RoleBinding là an toàn”.

### 5.3. Verbs/resources/subresources

Ví dụ:

- Core `pods` sử dụng `apiGroups: [""]`.
- `deployments` thuộc `apiGroups: ["apps"]`.
- `pods/log` và `pods/exec` là **subresources khác `pods`**.
- `get`, `list`, `watch`, `create`, `update`, `patch`, `delete` là các verbs độc lập.
- Quyền `create pods/exec` có thể cho phép chạy lệnh trong container, mở đường đọc environment/config/files hoặc làm thay đổi dữ liệu.

**Không cấp `secrets/get/list` cho ứng dụng chỉ cần đọc ConfigMap.** Kubernetes Secret có thể chứa database credentials, image pull token và các dữ liệu cần hạn chế. Một principal có quyền tạo Pod trong namespace vẫn có thể tăng ảnh hưởng nếu sử dụng ServiceAccount/quyền đang tồn tại hoặc mount tài nguyên bí mật; cần xem Kubernetes admission policy và phân quyền tạo workload, không chỉ đọc RBAC YAML.

### 5.4. Role và RoleBinding tối thiểu

Ví dụ một **ServiceAccount kiểm tra trạng thái** trong namespace `courses` chỉ được xem Pods, Pod logs và Deployments:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-observer
  namespace: courses
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observe-courses
  namespace: courses
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: course-observer-readonly
  namespace: courses
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: observe-courses
subjects:
  - kind: ServiceAccount
    name: course-observer
    namespace: courses
```

Chỉ áp dụng YAML sau khi namespace `courses` tồn tại. `automountServiceAccountToken: true` là để demo client dùng Kubernetes API; **không nên bật cho mọi ứng dụng**. Nếu Spring Boot không cần gọi Kubernetes API, ưu tiên không tự mount token Kubernetes API vào container; RRSA có cơ chế projected OIDC token riêng cho cloud credentials theo add-on.

Ví dụ kiểm tra với quyền cluster admin **chỉ trong lab**:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list deployments.apps \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get secrets \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i delete pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list pods \
  --as=system:serviceaccount:courses:course-observer -n billing
```

`kubectl auth can-i --as=...` cần quyền Kubernetes `impersonate` của người chạy; **operator bình thường có thể bị từ chối impersonate** dù cấu hình RBAC đúng. Thực hiện bằng tài khoản administrator lab hoặc kiểm bằng một Pod thực dùng ServiceAccount đó; không cấp quyền impersonate rộng chỉ để test.

Kết quả kỳ vọng: hai câu đầu `yes`; ba câu sau `no` nếu không có bindings khác.

## 6. ServiceAccount là danh tính Kubernetes, không phải RAM role

Mỗi Pod thường chỉ định `spec.serviceAccountName`. Nếu bỏ trống, Pod có thể dùng ServiceAccount `default` của namespace. ServiceAccount thuộc namespace, nên hai ServiceAccounts cùng tên ở hai namespaces là **hai danh tính khác nhau**:

```text
system:serviceaccount:courses:course-api
system:serviceaccount:billing:course-api
```

RRSA phải ràng buộc **đầy đủ namespace và tên** trong claim `oidc:sub`. Chỉ đặt điều kiện “ServiceAccount tên course-api” mà không xét namespace sẽ tạo rủi ro cross-namespace nếu trust policy quá rộng.

### 6.1. Hai loại token khác mục đích

| Token | Dùng để làm gì? | Không được hiểu là |
|---|---|---|
| Kubernetes API ServiceAccount token | Xác thực Pod với Kubernetes API server, xét tiếp RBAC | RAM credentials để gọi OSS |
| RRSA projected OIDC token | Chứng minh ServiceAccount với Alibaba Cloud STS theo trust policy | Alibaba Cloud AccessKey tĩnh |
| STS temporary credentials | Gọi OSS/ACK/SLS hoặc cloud API theo RAM role policy | Quyền `kubectl create deployment` |
| Kubeconfig của kỹ sư | Cung cấp cluster endpoint và thông tin xác thực tới Kubernetes API | Bí mật được đưa vào image ứng dụng |

OIDC token là **bearer credential**, không phải thông tin công khai. Nếu ai có thể đọc token file khi còn hiệu lực, người đó có thể thử assume role theo trust policy. Không ghi nội dung token vào log, ConfigMap, K8s Secret dùng chung hoặc ticket. Role ARN/OIDC provider ARN không phải password, nhưng cũng không thay thế yêu cầu giới hạn quyền truy cập.

## 7. Vì sao không dùng chung ECS worker RAM role cho mọi Pod?

Trong ACK chạy trên ECS, node có thể có một **worker RAM role** để kubelet và thành phần hạ tầng gọi cloud APIs. Nếu ứng dụng tự lấy thông tin credentials qua **ECS instance metadata** của node, nhiều Pod trên cùng node có nguy cơ dùng chung quyền node.

Đặc biệt ở môi trường đa nhóm:

- Pod xử lý media chỉ cần `oss:PutObject` vào prefix `media/processed/*`.
- Pod API khóa học chỉ cần `oss:GetObject` vào prefix `courses/private/*`.
- Pod không cần gọi cloud API không nên có đường lấy quyền RAM node.
- Node role thường có quyền hạ tầng rộng hơn nhu cầu một Pod ứng dụng.

**RRSA** cấp role theo ServiceAccount nên giảm phụ thuộc quyền node. Tuy nhiên không nên nói RRSA “tự chặn mọi truy cập metadata”: Pod đặc quyền, `hostNetwork` hoặc mạng/metadata không được cô lập có thể vẫn tạo đường rủi ro. Phải áp dụng least privilege cho worker role, hạn chế pod privilege/hostPath, network/admission controls và các cơ chế bảo vệ metadata phù hợp với ACK/node image.

### 7.1. Cách lựa chọn credential cho Pod

| Phương án | Mức độ khuyến nghị | Vấn đề |
|---|---|---|
| AccessKey ID/Secret hardcode trong `application.yml` | **Tránh** | Rò qua Git/image/log, khó rotate |
| AccessKey lâu dài trong Kubernetes Secret | Chỉ khi bắt buộc và có kiểm soát chặt | Secret là dữ liệu cần mã hóa/RBAC; rotate phức tạp |
| Credential lấy từ ECS node RAM role | Chỉ cho phần thực sự là node-level | Có thể chia sẻ quyền quá rộng giữa workloads |
| **RRSA (ServiceAccount → OIDC → STS role)** | **Ưu tiên** với Pod cần Alibaba Cloud API | Cần trust đúng, webhook/SDK hỗ trợ, STS connectivity |
| Identity của người vận hành trong kubeconfig | Không dùng cho Pod chạy thường xuyên | Rò quyền người, sai lifecycle, khó audit |

## 8. RRSA hoạt động như thế nào?

**RAM Roles for Service Accounts (RRSA)** là mô hình liên kết danh tính Kubernetes ServiceAccount tới một **RAM role** bằng OIDC.

```mermaid
sequenceDiagram
    participant Pod as Pod course-api
    participant SA as ServiceAccount + projected token
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role trust policy
    participant OSS as OSS private bucket
    SA-->>Pod: OIDC token file (rotated)
    Pod->>STS: AssumeRoleWithOIDC(token, role ARN, provider ARN)
    STS->>RAM: Verify issuer, audience, subject, signature
    RAM-->>STS: Allow if trust conditions match
    STS-->>Pod: Temporary AccessKeyId/Secret/SessionToken
    Pod->>OSS: GetObject with STS signed request
    OSS->>RAM: Evaluate RAM policy + OSS bucket policy
    RAM-->>OSS: Allow or deny
    OSS-->>Pod: File bytes or 403
```

Các bước:

1. ACK cluster bật **RRSA OIDC**, tạo OIDC issuer riêng và RAM OIDC provider (IdP) cho cluster.
2. Pod chạy dưới một ServiceAccount cụ thể.
3. Với projection/token injection, Pod có OIDC token chứa issuer, audience và subject.
4. Ứng dụng/SDK dùng token gọi STS `AssumeRoleWithOIDC` cho một RAM role.
5. STS kiểm **trust policy** của role, xác minh token và trả STS credentials **có thời hạn**.
6. SDK dùng credentials đó gọi OSS/SLS/ACK APIs; **permission policy** của role cùng chính sách tài nguyên quyết định ALLOW/DENY.

Có **hai lượt cấp quyền** không được nhầm:

- **Trust policy** trả lời: *Ai được assume RAM role này?*
- **Permission policy** trả lời: *Sau khi assume role, được gọi API nào trên tài nguyên nào?*

Nếu trust quá rộng (`oidc:sub` match cả namespace), một Pod không nên có quyền có thể nhận credentials. Nếu trust đúng nhưng role gắn `AliyunOSSFullAccess`, Pod hợp lệ lại được quyền OSS quá lớn.

## 9. Điều kiện và thiết lập RRSA một lần cho ACK cluster

Tài liệu ACK cập nhật 13/10/2026 yêu cầu Kubernetes **1.22 trở lên** cho RRSA trên những loại ACK được hỗ trợ (Basic/Pro/Serverless/Edge theo điều kiện). Cần quyền quản trị hợp lệ ở ACK và RAM. Không mặc định mọi cluster cũ/Region đều hỗ trợ cùng workflow.

### 9.1. Bật RRSA OIDC

Với cluster mới:

1. Trong ACK cluster creation, mở **Cluster Configurations → Advanced Options**.
2. Bật **RRSA OIDC** nếu cluster type hỗ trợ ngay khi tạo.
3. Chờ cluster sẵn sàng, kiểm tính năng đã Enabled.

Với cluster đã tồn tại:

1. Vào **ACK console → Clusters → chọn cluster**.
2. Mở **Cluster Information → Basic Information → Security and Auditing**.
3. Chọn **Enable** tại mục `RRSA OIDC`, xác nhận thao tác.
4. Chờ cluster hết trạng thái `Updating` về `Running`.
5. Ghi lại **OIDC issuer URL** và **OIDC provider ARN** từ mục RRSA OIDC đã Enabled.

Không suy đoán OIDC provider ARN dựa trên cluster name: đọc trực tiếp từ console/API. Alibaba Cloud thường tạo IdP có tên `ack-rrsa-<cluster_id>`. Nếu sửa trust policy bằng cách chép URL từ một cluster khác, STS có thể báo issuer/provider mismatch.

### 9.2. Cài ack-pod-identity-webhook

Trong ACK console, chọn cluster → **Add-ons → Security → ack-pod-identity-webhook → Install**. Add-on sử dụng Kubernetes **MutatingAdmissionWebhook** để tự động inject projected OIDC token volume và các biến môi trường:

```text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
```

Một số phiên bản còn hỗ trợ `ALIBABA_CLOUD_STS_ENDPOINT` và `ALIBABA_CLOUD_STS_REGION` để chọn STS endpoint nội bộ; cấu hình injection có thể phụ thuộc annotation/phiên bản webhook.

**Không nhầm:** kích hoạt RRSA OIDC **không tự biến mọi Pod thành có cloud role**. Cần **RAM role trust + permission policy + ServiceAccount annotation + injection/SDK đúng**. Có thể dùng projected volume và env vars thủ công nếu không muốn webhook, nhưng cấu hình phải khớp chuẩn.

### 9.3. Cơ chế cấp token và vòng đời

Projected OIDC tokens có thời hạn ngắn. Theo tài liệu ACK, sau khi bật RRSA, token ServiceAccount mới có thời hạn tối đa **12 giờ**. Add-on hỗ trợ annotation thời hạn token khoảng **600–43200 giây** với mặc định **3600 giây** theo phiên bản tương ứng.

- Kubelet tự thay/rotate projected token trước khi hết hạn.
- Khi SDK cần assume role lần tiếp theo, **đọc token từ file hiện thời**, không giữ mã token cũ trong bộ nhớ mãi.
- STS credentials có **expiration riêng** với OIDC token và cần được SDK làm mới.
- Không log token hoặc credential values để debug; chỉ log trạng thái/RequestId/role ARN đã rút gọn.
- Nếu thay đổi role trust/policy, app có thể tiếp tục dùng STS credential đã cấp đến khi hết hạn; phải tính propagation và thời hạn TTL khi thu hồi khẩn cấp.

## 10. Tạo RAM role có trust policy ràng buộc đúng ServiceAccount

### 10.1. Định nghĩa mục tiêu

Trong lab:

```text
ACK cluster      : ack-learning-lab
Namespace        : courses
ServiceAccount   : course-oss-reader
RAM role name    : ack-course-oss-reader-lab
OIDC provider    : lấy ARN thật từ ACK console
OIDC issuer URL  : lấy URL thật từ ACK console
OSS bucket       : oss-identity-lab-REPLACE_ME
Object prefix    : courses/private/
```

Trust policy phải chỉ cho **đúng ServiceAccount trong đúng namespace** assume role. Mẫu **RAM role trust policy** theo tài liệu RRSA (điền placeholders thực tế, không áp dụng nguyên xi):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": [
          "acs:ram::1234567890123456:oidc-provider/ack-rrsa-REPLACE_CLUSTER_ID"
        ]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<OIDC_ISSUER_URL_FROM_CLUSTER>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:courses:course-oss-reader"
        }
      }
    }
  ]
}
```

**Vì sao `Action` trong trust policy là `sts:AssumeRole`?** Đây là cấu trúc trust policy mà tài liệu Alibaba Cloud RRSA hiển thị cho federated OIDC. API được ứng dụng gọi vẫn là **`AssumeRoleWithOIDC`**. Không tự đổi action theo cảm tính khi chưa đọc hướng dẫn RAM của phiên bản hiện hành.

Nếu dùng RAM console tạo role:

1. **RAM console → Roles → Create Role**.
2. Chọn principal type **Identity Provider / OIDC**.
3. Chọn IdP `ack-rrsa-<cluster_id>` do ACK tạo.
4. Kiểm `oidc:iss` và `oidc:aud`; **thêm điều kiện `oidc:sub` dạng `StringEquals`** với `system:serviceaccount:courses:course-oss-reader`.
5. Đặt tên `ack-course-oss-reader-lab` và lưu.
6. Kiểm trust policy đã lưu, không có statement rộng ngoài nhu cầu.

Nếu role đã tồn tại, **đừng ghi đè bỏ các statement hợp lệ của dịch vụ khác**. Đánh giá thêm statement RRSA đúng danh tính và giảm phạm vi; role dùng chung nhiều SA làm mất mục tiêu cô lập.

### 10.2. Dùng ack-ram-tool để liên kết role (tùy chọn)

Alibaba Cloud cung cấp `ack-ram-tool` để tự động hóa association trong lab:

```bash
# Pseudocommand theo tài liệu ACK; chạy chỉ với cluster/role lab
ack-ram-tool rrsa associate-role \
  --cluster-id <ACK_CLUSTER_ID> \
  --namespace courses \
  --service-account course-oss-reader \
  --role-name ack-course-oss-reader-lab \
  --create-role-if-not-exist
```

Cần cài đúng phiên bản `ack-ram-tool`, có RAM permissions tạo/sửa role và hiểu hiệu ứng lên trust policy. Không chạy với role production vì tên role trùng nhưng trust hiện có có thể phức tạp hơn kịch bản lab.

## 11. Gắn permission policy OSS tối thiểu cho RAM role

Tạo **permission policy** riêng và attach vào `ack-course-oss-reader-lab`. Chỉ cho ứng dụng đọc các object đã biết trong prefix `courses/private/` của bucket lab:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:oss-identity-lab-REPLACE_ME/courses/private/*"
      ]
    }
  ]
}
```

Điểm cần hiểu:

- `oss:GetObject` trên path prefix **không tự cho `oss:PutObject`/`oss:DeleteObject`**.
- Không cho `oss:ListObjects` nếu ứng dụng đã biết object key và chỉ cần GetObject. Nếu cần liệt kê, thường phải cấp quyền trên **bucket ARN** và giới hạn prefix bằng condition phù hợp theo OSS RAM policy.
- Nếu bucket có **bucket policy explicit deny**, RAM role allow vẫn có thể bị chặn; cần xem cả hai.
- Nếu bucket mã hóa bằng KMS, phải kiểm thêm quyền KMS và key policy phù hợp với cách SSE/KMS đang dùng.
- Nếu mục tiêu **không đọc data ngoài prefix**, thử cả `courses/private/file-a` và `courses/other/file-b`.
- Role nên tách môi trường `dev/staging/prod`, không gắn OSS full access account-wide.

**Permission policy không quyết định ai được assume role.** Trust policy vẫn phải kiểm OIDC subject đúng. Một role GetObject rất hẹp nhưng được mọi ServiceAccount assume cũng là cấu hình sai mục tiêu isolation.

## 12. Cấu hình Kubernetes ServiceAccount và webhook injection

### 12.1. Metadata annotation cần đúng tên

Add-on `ack-pod-identity-webhook` nhận:

- **Namespace label:** `pod-identity.alibabacloud.com/injection: "on"` để bật cơ chế inject theo namespace.
- **ServiceAccount annotation:** `pod-identity.alibabacloud.com/role-name: <RAM_ROLE_NAME>`.
- **Token expiration annotation (tùy chọn):** `pod-identity.alibabacloud.com/service-account-token-expiration: "3600"`.

Một số phiên bản hỗ trợ bật/tắt injection theo Pod label và yêu cầu thứ tự ưu tiên khác nhau; kiểm release notes. Chỉ bật injection trong những namespace cần RRSA, không bật “on” toàn cluster rồi cấp role mặc định quá rộng.

### 12.2. Ví dụ manifest ServiceAccount và Pod thử nghiệm

Ví dụ thực hiện **sau khi tạo trust/permission policy RAM và cài webhook**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: courses
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-oss-reader
  namespace: courses
  annotations:
    pod-identity.alibabacloud.com/role-name: ack-course-oss-reader-lab
    pod-identity.alibabacloud.com/service-account-token-expiration: "3600"
---
apiVersion: v1
kind: Pod
metadata:
  name: rrsa-inspection
  namespace: courses
  labels:
    app: rrsa-inspection
spec:
  serviceAccountName: course-oss-reader
  restartPolicy: Never
  containers:
    - name: inspector
      image: registry.cn-hangzhou.aliyuncs.com/acs/ack-ram-tool:1.3.0
      imagePullPolicy: IfNotPresent
      args: ["rrsa", "demo"]
```

**Giới hạn của Pod thử nghiệm này:** lệnh `ack-ram-tool rrsa demo` từ hướng dẫn chính thức **gọi ACK DescribeClustersForRegion**, nên **sẽ bị RAM 403** nếu role chỉ có `oss:GetObject` như policy mục 11. Đây **không phải lỗi RRSA/OIDC**. Để xác thực end-to-end đúng, hãy chọn một trong hai cách:

1. **Phương án A (khuyến nghị cho bài OSS):** dùng container ứng dụng/OSS SDK thử `GetObject` đúng object key, không cần quyền ACK API.
2. **Phương án B (lab minh họa của Alibaba):** tạo **RAM role demo riêng** cho `ack-ram-tool rrsa demo` với `AliyunCSReadOnlyAccess` tạm thời trong cluster lab, bind tới ServiceAccount `rrsa-demo-sa` khác, sau đó gỡ policy. Không attach `AliyunCSReadOnlyAccess` lên role OSS production chỉ để cho tool demo in được cluster list.

Điều này quan trọng vì **nhận credential thành công** và **có quyền API mục tiêu** là hai phép thử khác nhau.

### 12.3. Kiểm Pod có được inject đúng không

Sau khi tạo **Pod mới**:

```bash
kubectl -n courses get sa course-oss-reader -o yaml
kubectl -n courses get pod rrsa-inspection -o yaml

# Không cần in token. Chỉ xem TÊN các biến môi trường được inject.
kubectl -n courses get pod rrsa-inspection \
  -o jsonpath='{.spec.containers[0].env[*].name}{"\n"}'

# Xem volume names, không đọc nội dung token
kubectl -n courses get pod rrsa-inspection \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

Tìm thấy `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE` và projected token volume. Nếu thiếu, kiểm namespace label/SA annotation, webhook admission, Pod đã được tạo **trước hay sau** khi bật injection, image/operator và version add-on.

**Thay annotation trên ServiceAccount đang dùng không làm webhook quay lại mutate Pod đang chạy.** Sau thay cấu hình, tạo Pod mới hoặc rolling restart Deployment được phê duyệt, rồi kiểm lại spec.

## 13. RRSA trong Spring Boot/Java SDK: không hardcode credentials

### 13.1. Dùng SDK hỗ trợ OIDC role ARN

Theo Alibaba Cloud ACK RRSA docs, Alibaba Cloud Credentials for Java **0.2.10 trở lên** hỗ trợ OIDC role ARN. Sử dụng SDK/generic credential provider theo **các env vars và projected token file** do webhook tạo; đọc tài liệu SDK version chính xác trước khi copy code.

Một ví dụ cấu trúc tích hợp (pseudocode, **không phải Java SDK chạy ngay**):

```java
// PSEUDOCODE: cấu trúc ứng dụng, không khóa vào một SDK version cụ thể.
public final class CourseObjectReader {
    private final OssClient oss;
    private final String bucket;

    public CourseObjectReader(OssClientFactory factory, String bucket) {
        // Factory dùng Alibaba Cloud default credential chain hỗ trợ OIDC role ARN:
        // ALIBABA_CLOUD_ROLE_ARN
        // ALIBABA_CLOUD_OIDC_PROVIDER_ARN
        // ALIBABA_CLOUD_OIDC_TOKEN_FILE
        // KHÔNG sử dụng AccessKey hardcoded hoặc credential node mặc định.
        this.oss = factory.fromOidcRoleArnEnvironment();
        this.bucket = bucket;
    }

    public byte[] readApprovedCourse(String key, UserContext user) {
        authorizeBusinessUser(user, key);       // Quyền nghiệp vụ vẫn phải check.
        requirePrefix(key, "courses/private/"); // Chặn lỗi ứng dụng trước OSS.
        return oss.getObject(bucket, key);      // RAM role/bucket policy kiểm lại.
    }
}
```

**Không nhầm authn của user ứng dụng với RAM role của Pod:** RAM role cho phép process gọi GetObject trong prefix, nhưng app vẫn phải kiểm user A có quyền đọc khóa học B hay không. Nếu RAM role đọc được mọi file ở `courses/private/*`, lỗi application authorization vẫn có thể để lộ dữ liệu.

### 13.2. Token và SDK refresh

- Dùng SDK hỗ trợ **AssumeRoleWithOIDC** và auto-refresh STS credentials.
- Kiểm file token đúng và đọc lại khi cần refresh. Tránh cache raw OIDC token mãi.
- Không tự tạo AccessKey một lần khi container start rồi giữ tới khi Pod bị kill; credentials có TTL.
- Đồng bộ clock/NTP; token có `iat/exp` và STS xét thời gian.
- Hạn chế log IAM token, temporary AccessKeySecret, SessionToken và HTTP authorization header.
- Nếu STS service không kết nối được, Pod có thể chạy web server nhưng OSS calls thất bại; cần application health/metric tách quyền và network.

### 13.3. Cấu hình ứng dụng tách endpoint và secret

```yaml
spring:
  application:
    name: course-api

app:
  oss:
    bucket: oss-identity-lab-REPLACE_ME
    prefix: courses/private/
    region: ap-southeast-1

# Không đặt accessKeyId, accessKeySecret hoặc STS token vào YAML.
# Credentials được lấy qua RRSA/OIDC provider của SDK và RAM instance/workload role.
```

Bucket và Region không phải secrets, nhưng vẫn là thông tin phải quản lý theo environment. Với môi trường private VPC, kiểm OSS internal endpoint, DNS, route/SG và STS endpoint phù hợp.

## 14. Phương án không cài webhook: projected token thủ công

Webhook giảm lỗi vận hành, nhưng ACK hỗ trợ cấu hình thủ công trong Pod spec khi đội nền tảng muốn quản lý chặt những gì được inject.

Ví dụ **rút gọn** phần Pod (thay ARN OIDC và RAM role bằng giá trị thật):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: manual-rrsa-demo
  namespace: courses
spec:
  serviceAccountName: course-oss-reader
  restartPolicy: Never
  containers:
    - name: app
      image: registry.cn-hangzhou.aliyuncs.com/acs/ack-ram-tool:1.3.0
      args: ["rrsa", "demo"]
      env:
        - name: ALIBABA_CLOUD_ROLE_ARN
          value: "acs:ram::1234567890123456:role/ack-course-oss-reader-lab"
        - name: ALIBABA_CLOUD_OIDC_PROVIDER_ARN
          value: "acs:ram::1234567890123456:oidc-provider/ack-rrsa-REPLACE_CLUSTER_ID"
        - name: ALIBABA_CLOUD_OIDC_TOKEN_FILE
          value: /var/run/secrets/ack.alibabacloud.com/rrsa-tokens/token
      volumeMounts:
        - name: rrsa-oidc-token
          mountPath: /var/run/secrets/ack.alibabacloud.com/rrsa-tokens
          readOnly: true
  volumes:
    - name: rrsa-oidc-token
      projected:
        sources:
          - serviceAccountToken:
              audience: sts.aliyuncs.com
              expirationSeconds: 3600
              path: token
```

Mẫu này thể hiện **projected OIDC token** và ba biến môi trường. Thay namespace, audience, issuer/role ARNs và image theo cluster. **Vẫn cần** RRSA OIDC enabled, RAM role trust/permission đúng và SDK hỗ trợ STS. Nếu webhook đang bật, tránh **inject trùng** env/volume thủ công gây lỗi Pod spec; chọn một phương thức cho workload.

Một lần nữa, image `ack-ram-tool rrsa demo` không thể list clusters khi role chỉ có OSS GetObject. Dùng role demo có `cs:DescribeClustersForRegion` theo bài test được phê duyệt, hoặc thay container bằng OSS client thực tế.

## 15. Kubernetes RBAC không đủ để cô lập một Pod bị chiếm quyền

RRSA thu hẹp cloud API permission, nhưng Pod compromise vẫn có rủi ro trong namespace và trên node. Thiết kế phòng thủ nhiều lớp:

### 15.1. Chặn các đường leo thang quyền

1. **Đừng cấp `cluster-admin` cho ServiceAccount ứng dụng.** Một Pod không cần tự quản trị Kubernetes API thường không nên có RBAC verbs.
2. **Giảm tự mount Kubernetes API token** khi ứng dụng không gọi Kubernetes API. Nếu RRSA dùng projected OIDC token, đừng vô tình xóa phần OIDC projection cần thiết khi hardening.
3. **Quản lý quyền tạo Pod và dùng ServiceAccount.** Một người có quyền tạo workload trong namespace có thể chạy Pod mang `serviceAccountName` của role mạnh trong cùng namespace nếu không có admission control; RBAC không có một quyền “use this ServiceAccount” phổ quát tự chặn tình huống đó. Tách namespace/tenant hoặc áp admission policies thích hợp.
4. **Giới hạn `pods/exec`, `pods/attach`, `pods/portforward` và `secrets`.** Những quyền này có thể truy cập process environment, mounted credentials hoặc dữ liệu nhạy cảm.
5. **Không để Pod `privileged` hoặc mount hostPath tùy tiện**; hạn chế host namespaces, hostNetwork, capabilites, root và quyền truy cập instance metadata.
6. **Bật Pod Security Admission/ACK security policies** theo cluster version và kiểm các ngoại lệ của daemonsets/system namespaces.
7. **Dùng NetworkPolicy và SG** kiểm egress tới STS, OSS, metadata endpoint, DNS, Kubernetes API và dịch vụ nội bộ. Policy mạng không tự thay thế RAM/RBAC.
8. **Chỉ cho phép trusted images** từ Registry được duyệt, ký/scan image, kiểm supply chain trước deploy.
9. **Bật mã hóa Kubernetes Secrets at rest** khi dùng, giới hạn RBAC và retention logs. RRSA không có nghĩa mọi Secret khác đã được bảo vệ.
10. **Tách worker RAM role theo node pool** khi cần, giảm quyền node đến mức tối thiểu.

### 15.2. Quyền truy cập network khác quyền API

Pod có RRSA `oss:GetObject` nhưng không có DNS/route/egress tới OSS hoặc STS sẽ thất bại ở **network**. Pod có quyền network gọi STS vẫn bị **STS 403** nếu trust không cho assume role. Pod đã assume thành công vẫn bị **OSS 403** nếu permission policy/bucket policy/KMS deny.

Khi debug cần ghi rõ ranh giới nào sai; không “sửa” một lỗi STS bằng cách mở `0.0.0.0/0` ingress trên ECS/ALB hay bật public bucket.

### 15.3. Token theft, role naming và namespace isolation

- **OIDC token file là credential**, phải mount read-only và không in ra.
- ServiceAccount name và role name có thể bị người triển khai thay nếu họ có quyền sửa namespace/Deployment/SA; dùng GitOps review, admission và IAM separation.
- Trust condition `oidc:sub` phải khớp **exact namespace/SA**, không dùng wildcard vô ý.
- Với multi-tenant, mỗi tenant hoặc workload có SA/role riêng và namespace/cluster boundary phù hợp.
- Với production, ưu tiên **role per workload** hơn role dùng chung cho cả cụm. Đặt tên phân biệt prod/dev để giảm gắn nhầm.

## 16. Lab A — Kiểm Kubernetes RBAC ALLOW/DENY

**Mục tiêu:** chứng minh ServiceAccount chỉ được quan sát Pods/Deployments trong namespace được cấp, không thể đọc Secrets và không truy cập namespace khác.

**Môi trường:** ACK lab có hai namespaces `courses` và `billing`; người thực hiện có quyền admin **trong lab** để tạo Role/RoleBinding và giả lập danh tính cho `kubectl auth can-i`.

### 16.1. Chuẩn bị và triển khai

```bash
# CHỈ sử dụng kubeconfig và context của cluster lab.
kubectl config current-context

# Xác nhận namespaces, tạo nếu chưa có theo quyền lab
kubectl get ns courses billing
```

Nếu chưa có namespace, người quản trị tạo trước. Áp YAML ở mục 5.4, kiểm:

```bash
kubectl -n courses get serviceaccount course-observer
kubectl -n courses get role observe-courses -o yaml
kubectl -n courses get rolebinding course-observer-readonly -o yaml
```

### 16.2. Kiểm quyền có bằng chứng

```bash
# Dùng kubeconfig admin lab có quyền impersonate
kubectl auth can-i get pods \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get pods/log \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i get secrets \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i delete deployments.apps \
  --as=system:serviceaccount:courses:course-observer -n courses

kubectl auth can-i list pods \
  --as=system:serviceaccount:courses:course-observer -n billing
```

Kỳ vọng: `yes` cho hai quyền đọc đã cấp, `no` cho secrets/delete/namespace khác. Nếu khác, kiểm thêm `ClusterRoleBinding`/RoleBinding khác có thể đang **cộng quyền**.

Kết thúc lab, chỉ xóa role/binding do bài lab tạo; **không xóa role hệ thống của ACK** hoặc namespaces được hệ thống khác đang dùng.

## 17. Lab B — RRSA cấp quyền cloud API theo ServiceAccount

**Mục tiêu:** Pod dùng ServiceAccount riêng lấy STS credential tạm, gọi được **OSS GetObject trong một prefix**, nhưng không được OSS PutObject hoặc đọc prefix khác.

### 17.1. Kiểm tài nguyên

- Một **ACK cluster lab** chạy Kubernetes 1.22+ và RRSA enabled.
- RAM OIDC provider do ACK tạo, đọc được issuer URL/ARN.
- `ack-pod-identity-webhook` đã cài đúng phiên bản.
- Bucket OSS **private** riêng cho lab, có object giả `courses/private/hello.txt` và `courses/public/other.txt`.
- RAM role `ack-course-oss-reader-lab` trust chính xác `courses/course-oss-reader` và có GetObject prefix `courses/private/*`, không có OSS FullAccess.
- Một **container test/OSS Java SDK** sử dụng RRSA credential provider (hoặc image demo riêng đã có quyền ACK read-only nếu chỉ kiểm STS/OIDC).
- Một RAM/admin operator đủ quyền tạo role/attach policies và triển khai Pod, nhưng không dùng root AccessKey hardcoded.

### 17.2. Chuỗi thao tác

1. Bật RRSA, cài webhook, đọc OIDC issuer và provider ARN.
2. Tạo role/trust với claim `system:serviceaccount:courses:course-oss-reader`.
3. Attach policy `oss:GetObject` giới hạn `courses/private/*`.
4. Tạo namespace/SA có annotation role-name và Pod bằng YAML mục 12; với bài OSS thay container demo bằng client test GetObject.
5. Kiểm Pod mới có ba biến `ALIBABA_CLOUD_*` và projected OIDC token volume, **không in token value**.
6. Từ ứng dụng/SDK, gọi GetObject `courses/private/hello.txt` → kỳ vọng ALLOW.
7. Gọi GetObject `courses/public/other.txt` → kỳ vọng DENY (OSS 403) nếu không có policy khác.
8. Thử PutObject vào prefix được đọc → kỳ vọng DENY.
9. Deploy một Pod mới dưới ServiceAccount **không được trust**, ví dụ `courses/no-cloud-role`; nếu thử trực tiếp assume role với OIDC token của SA đó, STS phải DENY.
10. Kiểm role không có quyền `kubectl list secrets`; OSS policy không cấp Kubernetes RBAC.
11. Đánh giá logs STS/ActionTrail/OSS access logs và chỉ ghi request ID, error type, role/SA rút gọn.
12. Gỡ resources lab theo thứ tự an toàn; không xóa OIDC provider nếu cluster khác đang phụ thuộc.

### 17.3. Test với image ack-ram-tool chính thức (tùy chọn)

Nếu muốn chứng minh riêng luồng **OIDC → STS**, dùng image và command `ack-ram-tool rrsa demo` của Alibaba Cloud. **Lưu ý demo đó gọi API liệt kê ACK clusters**. Vì vậy tạo **role test riêng** `ack-rrsa-inspector-lab` với quyền ACK read-only cần thiết, bind tới ServiceAccount `rrsa-inspector` khác, chỉ dùng cho lab. Sau demo, xóa/thu hồi quyền và Pod.

Nếu chạy demo bằng role OSS-only và thấy `cs:DescribeClustersForRegion forbidden`, điều đó **có thể chứng minh STS đã cấp credential thành công và RAM đang DENY đúng hành động không được cấp**. Đừng “chữa” bằng cách gắn `AliyunCSFullAccess`.

### 17.4. Ma trận kiểm chứng

| ID | Chủ thể / hành động | Kết quả mong đợi |
|---|---|---|
| R1 | `course-observer` get Pod `courses` | ALLOW theo RBAC |
| R2 | `course-observer` get Secret `courses` | DENY theo RBAC |
| R3 | `course-observer` list Pods `billing` | DENY nếu không có binding khác |
| R4 | `course-oss-reader` assume role với đúng OIDC issuer/aud/sub | ALLOW từ STS |
| R5 | `no-cloud-role` assume cùng role nhưng `oidc:sub` khác | DENY từ STS |
| R6 | Role OSS-only GetObject `courses/private/hello.txt` | ALLOW nếu bucket/network đủ |
| R7 | Role OSS-only GetObject `courses/public/other.txt` | DENY theo RAM/bucket policy |
| R8 | Role OSS-only PutObject ngay trong `courses/private/` | DENY theo RAM/bucket policy |
| R9 | Pod có RAM role OSS nhưng không có K8s RBAC | Không vì thế được list Secrets/Pods |
| R10 | Pod có Kubernetes `RoleBinding` nhưng không có RAM role | Không vì thế được GetObject |
| R11 | Webhook disabled hoặc SA annotation thiếu | Không được inject OIDC/env như mong đợi |
| R12 | Pod tạo trước khi bật webhook | Có thể không có injection; cần tái tạo |
| R13 | STS endpoint không truy cập được | Network/timeout, không tự kết luận IAM DENY |
| R14 | Trust đúng nhưng permission policy thiếu `oss:GetObject` | STS có thể OK, OSS DENY |
| R15 | RAM policy allow nhưng bucket policy explicit deny | OSS DENY |
| R16 | Token bị hết hạn nhưng SDK không refresh | Lỗi credential; kiểm token projection và SDK |
| R17 | Developer có RAM ACK permission nhưng chưa có RBAC | Có thể xem cloud resources, nhưng Kubernetes API operation DENY |
| R18 | Developer có RBAC binding nhưng thiếu RAM/API cần lấy kubeconfig | Không thực hiện đủ luồng truy cập ACK console/API |
| R19 | Role có wildcard `oidc:sub` theo namespace khác | Không chấp nhận trong security review |
| R20 | Pod có quyền tạo Pod hoặc exec SA role cao trong namespace | Có nguy cơ leo thang; cần hạn chế workload creation/admission |

**Chỉ chạy test với bucket/cluster/role lab**. Không giả lập đánh cắp token, không đọc credentials của Pod khác và không kiểm thử quyền với dữ liệu khách hàng.

## 18. Troubleshooting theo thứ tự danh tính → mạng → chính sách

| Triệu chứng | Vị trí lỗi có thể | Cách chẩn đoán |
|---|---|---|
| RAM user mở ACK console không thấy cluster | RAM/Resource Group/Account | Kiểm account/Region, RAM permission và resource group filter |
| `kubectl get pods` trả Forbidden | Kubernetes RBAC | Kiểm principal thực, namespace, Role/ClusterRoleBinding và `can-i` |
| `kubectl auth can-i --as` bị Forbidden impersonate | RBAC kiểm principal chạy lệnh | Chỉ admin lab dùng impersonation; không cấp rộng |
| Operator có RAM FullAccess nhưng thiếu Kubernetes RBAC | Hai lớp độc lập | Cấp RBAC namespace cần thiết, không cấp cluster-admin bừa |
| Pod không có `ALIBABA_CLOUD_ROLE_ARN` | Injection/ServiceAccount | Kiểm namespace label, role-name annotation, webhook, Pod được tạo lại |
| Pod có env nhưng không có token volume | Webhook/projected volume | Kiểm admission logs, token projection, Pod spec |
| `AuthenticationFail.OIDCToken.IssuerConfigurationBroken` | OIDC provider/issuer | Bật RRSA, xác minh issuer URL/ARN và tạo Pod mới |
| `AuthenticationFail.NoPermission` khi STS | Role trust `sub/aud/iss` sai hoặc role không tin IdP | Kiểm trust, exact namespace/SA và OIDC provider |
| `EntityNotExist.Role` | Role ARN sai hoặc role bị xóa | Kiểm account ID, role name và ARN |
| `InvalidIdentityToken` / token expired | Token file/clock/audience | Kiểm expiration, OIDC projection và SDK refresh; không log token |
| STS timeout / DNS failure | Network, egress, STS endpoint | Kiểm endpoint/Region, DNS, NetworkPolicy/SG/NAT/VPC route |
| STS OK, OSS `AccessDenied` | Permission policy/bucket/KMS | Kiểm RAM role ARN, OSS ARN prefix, explicit deny, SSE-KMS |
| OSS trả `NoSuchKey` | Object/key/Region | Kiểm bucket/key chính xác; không tăng quyền IAM |
| Spring Boot crash do credential provider | SDK không nhận RRSA env/OIDC mode | Dùng Alibaba Cloud Credentials SDK hỗ trợ OIDC, kiểm auto-refresh |
| Quyền đổi nhưng Pod còn được gọi cloud API | STS credentials còn hiệu lực | Xác định token/STS TTL và propagation, xử lý revocation |
| Không truy cập Kubernetes API dù RRSA role OSS OK | RBAC/ServiceAccount token | Tạo RoleBinding đúng hoặc giữ deny nếu app không cần |
| Không thể dùng service account của role khác | RBAC/admission/isolation | Kiểm quy tắc namespace, quyền tạo Pod và admission restrictions |
| Pod lấy quyền worker node thay vì RRSA | Credential chain fallback/metadata access | Kiểm SDK provider precedence, RRSA env và node metadata controls |
| `pods/exec` bị từ chối nhưng `get pods` được | Thiếu subresource permission | Cân nhắc `pods/exec create` rất hẹp hoặc giữ deny |
| ActionTrail không có lệnh `kubectl` chi tiết | Nhầm audit source | Kubernetes API audit riêng, ActionTrail theo cloud APIs |

### 18.1. Quy trình điều tra 8 bước

1. **Xác nhận principal thật**: RAM user/role nào, Kubernetes ServiceAccount nào, namespace nào.
2. **Xác nhận API đích**: ACK OpenAPI, Kubernetes API hay OSS/SLS/STS API.
3. **Xác nhận layer authn**: kubeconfig, Kubernetes token hoặc OIDC token; hết hạn/issuer/audience.
4. **Xác nhận layer authz**: RAM policy/bucket policy, RoleBindings, OIDC trust policy.
5. **Xác nhận Pod manifest thực tế**: SA name, namespace labels, webhook injection, env/volume.
6. **Xác nhận đường mạng**: DNS/VPC/NAT/NetworkPolicy/STS/OSS endpoints.
7. **Đọc mã lỗi và RequestId**, liên hệ logs đúng nguồn thay vì in credential.
8. **Test quyền ALLOW/DENY cụ thể**, sửa đúng layer và thu hồi mọi quyền tạm dùng để debug.

**Không giải quyết lỗi bằng cách gắn `AliyunOSSFullAccess` hoặc `cluster-admin` “để cho chạy”** trên production: làm vậy che đi nguyên nhân và mở rộng blast radius.

## 19. Vòng đời danh tính: thu hồi, xoay và tránh downtime

### 19.1. Khi ứng dụng cần thêm quyền

1. Viết yêu cầu theo **action + resource + business reason**. Ví dụ `oss:GetObject` trên `courses/private/*`.
2. Kiểm policy hiện tại; thêm chính xác permission cần thiết, tránh wildcard.
3. Test bằng Pod lab với đúng SA/role, cả ALLOW và DENY.
4. Review ảnh hưởng application/prefix và bucket policy/KMS.
5. Đẩy qua GitOps/change process, lưu policy version và audit events.
6. Theo dõi runtime và AccessDenied rate sau deploy.

**Tăng quyền khác với tăng trust.** Thêm quyền OSS vào role không cần mở `oidc:sub` cho ServiceAccount khác. Nếu workload mới cần cùng loại API, thường tạo **role riêng** hoặc có lý do chính đáng để chia sẻ.

### 19.2. Thu hồi quyền khi role bị lạm dụng

- Gỡ RAM permission policy hoặc thu hẹp explicit resource scope.
- Thu hồi trust statement của ServiceAccount bị xâm phạm, hoặc xóa association nếu an toàn.
- Cân nhắc tạm dừng Pod/Deployment và hạn chế NetworkPolicy/egress khi có dấu hiệu chiếm quyền.
- Xóa/rotate secrets mà Pod đã từng đọc và xử lý credential tạm có thể còn hiệu lực đến expiration.
- Kiểm ActionTrail STS AssumeRoleWithOIDC, OSS access logs và logs trong cluster.
- Điều tra khả năng attacker đã đọc dữ liệu, tạo object, tạo Pod khác hoặc truy cập node metadata.
- Khôi phục từ image/version tin cậy, review admission/image provenance.

**Xóa ServiceAccount hay sửa trust không chắc làm các STS credentials đã phát hành hết hiệu lực ngay**. Cần xử lý timeline cấp token, hạn sử dụng và thu hồi theo tài liệu STS/RAM; điều tra hoạt động trong khoảng thời gian credentials còn dùng được.

### 19.3. Thay tên SA hoặc di chuyển namespace

Do trust `oidc:sub` chứa cả namespace và SA:

```text
Trước: system:serviceaccount:courses:course-oss-reader
Sau:   system:serviceaccount:course-prod:course-oss-reader
```

Đây là **hai subjects khác nhau**. Khi migrate:

1. Tạo namespace/SA mới, gắn role tạm theo trust được duyệt.
2. Cấp trust cho subject mới và kiểm môi trường mới.
3. Deploy Pod mới có injection hoạt động, chạy ALLOW/DENY.
4. Chuyển traffic bằng Service/Ingress/ALB phù hợp.
5. Thu hồi trust subject cũ, xóa Pod cũ và audit mọi credential còn hiệu lực.
6. Không dùng wildcard `system:serviceaccount:*:course-oss-reader` như đường tắt trừ khi có phân tích bảo mật thật sự.

## 20. Audit, giám sát và chi phí

### 20.1. Quan sát ba lớp quyền

| Nguồn | Quan sát gì? | Không quan sát gì? |
|---|---|---|
| **ActionTrail/RAM/STS** | Thay đổi RAM role/policy, assume role API events theo khả năng ghi sự kiện | Không tự ghi toàn bộ `kubectl get pods` |
| **Kubernetes API audit** | Ai tạo/xóa/sửa Kubernetes resources, namespace, ServiceAccount, RoleBinding | Không thay OSS audit |
| **OSS access logs / SLS** | API Get/Put/DeleteObject, errors, requester và request time | Không giải thích user cuối trong Spring Boot nếu app không log correlation |
| **ACK console/Events/Add-on logs** | Webhook mutate, cluster state, workload errors | Không chứng minh mọi policy quyền cloud đúng |
| **Application logs** | User business, action, object key đã ẩn nhạy cảm, request ID, latency | Không được chứa token/AccessKey/authorization headers |
| **CloudMonitor/Prometheus** | STS error rate, OSS 403, retries, credential refresh, startup failures | Không thay thế kiểm thử quyền chủ động |

Với hệ thống nhiều Pod dùng chung một RAM role, ActionTrail có thể không dễ truy ra Pod cụ thể nếu session naming không phân biệt. Vì vậy định danh **role per workload** và application correlation IDs là hữu ích cho forensic và chi phí.

### 20.2. Metric cần có

- Tỷ lệ `STS AssumeRoleWithOIDC` thành công/thất bại và latency.
- OSS `403 AccessDenied` theo role/workload và object prefix (không ghi object key nhạy cảm nguyên dạng vào public logs).
- Số Pod không có OIDC injection khi namespace yêu cầu RRSA.
- Số RoleBindings/ClusterRoleBindings gắn `cluster-admin` hoặc `secrets/list`.
- Số namespace/ServiceAccount dùng cùng RAM role rộng.
- Expired/invalid OIDC token và STS credential refresh failures.
- Thay đổi OIDC provider/trust policies, RAM role attachments, serviceaccount annotations.
- Quotas/throttling của STS, egress đến STS/OSS và backend readiness khi auth cloud lỗi.

### 20.3. Những hạng mục chi phí và vận hành

Cấu hình RBAC thường không có phí riêng, nhưng **ACK cluster/node compute**, OSS requests/traffic, logs/SLS retention, KMS encryption, STS/API quotas, NAT/VPC egress và hoạt động vận hành có thể ảnh hưởng chi phí.

- Không cố giảm STS request bằng cách cache **raw OIDC token vô hạn** hoặc dùng static AccessKey.
- Tối ưu refresh STS credentials bằng SDK chuẩn, cache hợp lý trong thời hạn được cấp.
- Khi dùng private endpoints, xem phí mạng/route/NAT/endpoint nếu có.
- Không bật full Kubernetes audit payload cho mọi request trong thời gian dài nếu không có retention/privacy policy; logs chứa thông tin nhạy cảm.
- Theo dõi bucket read/write cost khi thay policy làm application retry 403 quá nhiều.

**Phí thực tế phụ thuộc Region, cluster type và sản phẩm bật kèm.** Không suy ra RRSA “miễn phí toàn hệ thống” chỉ vì bản thân feature không có một đơn giá tách biệt trong bài.

## 21. Bài tập tổng hợp: mô hình danh tính cho nền tảng học trực tuyến

**Tình huống:** công ty quản lý ACK cluster có ba namespaces `courses`, `media` và `billing`. Kỹ sư thuộc nhóm khóa học được phép xem và deploy vào `courses`; Pod `course-api` chỉ đọc OSS object trong `courses/private/*`; Pod `media-worker` chỉ ghi ảnh resize vào `media/processed/*`. Nhà vận hành phải có khả năng theo dõi incident trên nhiều namespaces mà không có quyền sửa RAM trust policies. Hệ thống phải chặn lỗi cấu hình khiến Pod truy cập nhầm credentials của node.

### 21.1. Yêu cầu nộp

1. Vẽ hai luồng: human `RAM → ACK → Kubernetes RBAC` và Pod `SA → OIDC → STS → OSS`.
2. Lập ma trận principal, namespace, verbs và cloud API; phân loại chính xác đâu là RAM và đâu là RBAC.
3. Dùng RAM custom policy phù hợp cho người vận hành; cấp ACK namespace-level RBAC qua console.
4. Tạo `Role` và `RoleBinding` để `course-observer` xem Pods/logs mà không đọc Secrets hay Pod trong `billing`.
5. Bật RRSA OIDC và cài `ack-pod-identity-webhook` theo tài liệu cluster/Region.
6. Tạo RAM role `ack-course-oss-reader-lab`, trust `oidc:sub` exact, permission chỉ `oss:GetObject` trong một prefix bucket lab.
7. Tạo ServiceAccount với annotation role-name và Pod, xác nhận env/volume injection **không in OIDC token**.
8. Dùng OSS client phù hợp thử GetObject được phép; chứng minh PutObject và GetObject ngoài prefix bị từ chối.
9. Thử ServiceAccount không được trust và ghi STS DENY.
10. Đọc kết quả `kubectl auth can-i` trên Kubernetes; nhấn mạnh đây là phép thử khác cloud API.
11. Kiểm giả định khi developer có quyền tạo Pod dùng SA role mạnh: thiết kế admission/namespace controls bổ sung.
12. Viết runbook khắc phục 403 theo từng layer: kubeconfig/RAM, RBAC, OIDC trust, STS network, OSS policy.
13. Thiết kế kế hoạch rotation/migration ServiceAccount và thu hồi quyền khi Pod bị lộ token.
14. Đề xuất giám sát ActionTrail, Kubernetes audit, OSS access logs và thời gian retention.
15. Ước tính chi phí ACK, OSS/API requests, logs và hoạt động STS/egress; dọn resources lab an toàn.

### 21.2. Bảng chấm điểm

| Tiêu chí | Bằng chứng đạt |
|---|---|
| Tách RAM và RBAC | Biết principal nào được phép ACK OpenAPI và resource verbs |
| ServiceAccount scope | Hiểu `namespace/name` và không dùng `default` chung cho cloud API |
| OIDC trust chính xác | Có `oidc:iss`, `oidc:aud`, `oidc:sub` exact |
| Least privilege | Role OSS đọc một prefix, không thể ghi/xóa |
| RBAC đúng phạm vi | Có RoleBinding namespace, Secret/namespace khác bị deny |
| Injection hoạt động | Pod mới có env/volume RRSA, không in token |
| SDK refresh đúng | Dùng credentials tạm, không static AccessKeys |
| Cô lập node metadata | Có kế hoạch giảm worker role và pod privileges |
| Ứng cứu/thay đổi | Có rollback policy/SA, audit và TTL/revocation |
| Vận hành thực tế | Biết test lỗi STS/OSS/RBAC và tác động chi phí |

### 21.3. Câu hỏi tự kiểm tra

1. **RAM role và Kubernetes Role có giống nhau không?** Không; RAM role cấp quyền Alibaba Cloud APIs, Kubernetes Role cấp quyền tới Kubernetes API trong namespace.
2. **Cấp `AliyunCSFullAccess` cho RAM user đã đủ `kubectl delete pods` chưa?** Chưa; phải có Kubernetes RBAC phù hợp.
3. **Một RoleBinding gắn ClusterRole có phạm vi toàn cluster không?** Không, RoleBinding giới hạn quyền namespaced trong namespace của binding.
4. **Kubernetes RBAC có explicit deny rule không?** Không, chỉ cộng các allow rules.
5. **Vì sao `pods/exec` có nguy cơ cao hơn `pods/get`?** Vì có thể chạy lệnh trong container, đọc môi trường/files và dữ liệu ứng dụng.
6. **ServiceAccount có tự cấp quyền đọc OSS không?** Không; cần RRSA/STS với role RAM policy tương ứng.
7. **`oidc:sub` nên có dạng gì?** `system:serviceaccount:<namespace>:<serviceaccount>`.
8. **STS gọi API nào để nhận credentials tạm từ OIDC token?** `AssumeRoleWithOIDC`.
9. **Role trust cho phép assume có đồng nghĩa OSS GetObject được phép không?** Không; cần permission policy và bucket/KMS policy.
10. **Có thể lấy một AccessKey tĩnh từ ConfigMap để đơn giản hóa không?** Không nên; dùng RRSA credentials tạm, ConfigMap không phải nơi chứa secrets.
11. **Pod có RAM role OSS nhưng thiếu RoleBinding có đọc Pods Kubernetes không?** Không, cloud RAM role không cấp Kubernetes verbs.
12. **Webhook mới bật có mutate Pod đã chạy không?** Không; cần tạo Pod mới hoặc rolling restart theo kế hoạch.
13. **Vì sao image `ack-ram-tool rrsa demo` có thể báo 403 với role OSS-only?** Vì demo gọi ACK `DescribeClustersForRegion`, không phải OSS GetObject.
14. **Một developer có quyền tạo Pod có thể làm gì nếu namespace chứa SA mạnh?** Có nguy cơ tạo Pod dùng SA đó; phải kiểm admission, namespace boundaries và workload permissions.
15. **Nếu STS nhận token rồi OSS trả 403, lỗi thường ở đâu?** Permission policy, bucket policy, KMS hoặc object scope, không nhất thiết OIDC trust.
16. **Có nên log OIDC token để debug expiry không?** Không; log metadata/expiry không nhạy cảm và RequestId, tránh in bearer token.
17. **Xóa ServiceAccount có thu hồi mọi STS credentials đã cấp ngay không?** Không bảo đảm; credential cũ có thể còn hiệu lực đến expiration.
18. **CloudTrail/ActionTrail có thay Kubernetes audit được không?** Không; cần logs ở cả cloud API và Kubernetes API.
19. **Pod không cần gọi Kubernetes API có nên tự mount API token?** Thường không; nhưng RRSA projected OIDC token vẫn phải tồn tại nếu Pod cần cloud API.
20. **Có thể dùng một RAM role full access cho mọi Pod để dễ vận hành không?** Không; làm mất isolation, tăng blast radius và khó audit.

## 22. Tài liệu chính thức Alibaba Cloud

Các link dưới đây dẫn tới tài liệu chính thức đã đối chiếu theo bản cập nhật trong năm 2026. Với ACK Basic/Pro/Serverless/Edge, hãy dùng trang đúng sản phẩm và Region; một số tính năng khác nhau giữa các biến thể.

1. [ACK — Authorization overview: RAM and RBAC](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/): hai lớp quyền người dùng, RAM system/custom policies, role mappings và cảnh báo `cluster-admin`.
2. [ACK — Use RBAC to authorize cluster resources](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles): cấp quyền theo RAM principal, preset Administrator/Developer/Restricted User và scope.
3. [ACK — Custom RBAC roles](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/customize-an-rbac-role): `Role`/`ClusterRole`/`RoleBinding`/`ClusterRoleBinding`, `pods/exec` và kubectl.
4. [ACK — Best practices for authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-of-authorization): least privilege và phân công operator/developer/security admin.
5. [ACK — Grant cluster and cloud resource access with RAM](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-custom-ram-policy): RAM system policies, custom action/resource scopes.
6. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): cluster RRSA OIDC, role trust, RAM/STS, CLI, token injection và SDK.
7. [ACK — ack-pod-identity-webhook](https://www.alibabacloud.com/help/en/ack/product-overview/ack-pod-identity-webhook): namespace label, ServiceAccount annotations, token expiration và phiên bản add-on.
8. [ACK — FAQ about authorization management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-authorization-management): lỗi kubeconfig/RAM/RBAC, quyền console terminal và CloudSSO role.
9. [ACK — Configure RBAC for cloud services](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/permissions-for-other-cloud-products-to-access-ack-clusters): service-linked identities và custom Kubernetes permissions.
10. [ACK — Restrict worker RAM role permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/restrict-worker-ram-role-permissions): thu hẹp quyền node để giảm rủi ro workload dùng metadata.
11. [Alibaba Cloud Credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/manage-access-credentials): SDK credentials provider và OIDC Role ARN/STS temporary credentials.
12. [RAM — AssumeRoleWithOIDC](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc): điều kiện issuer/audience/subject, role trust và nhận credentials tạm.
13. [OSS — Configure RAM policies for object access](https://www.alibabacloud.com/help/en/oss/user-guide/common-examples-of-ram-policies): GetObject theo resource scope/prefix, bucket policy và phương án STS.

**Ghi nhớ:** với ACK, thiết kế quyền tốt phải trả lời **ai quản trị cloud resources (RAM), ai thao tác Kubernetes objects (RBAC), và Pod nào được assume RAM role để gọi dịch vụ cloud (RRSA/OIDC/STS)**. Tách ba lớp, ràng buộc đúng `namespace/ServiceAccount`, dùng credential tạm và xác minh cả phép thử **ALLOW** lẫn **DENY** giúp triển khai Spring Boot/OSS an toàn mà không cần phát tán AccessKey cho các container.
