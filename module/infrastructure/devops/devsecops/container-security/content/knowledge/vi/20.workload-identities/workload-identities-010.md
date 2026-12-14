# Rà soát quyền hiệu lực và phát hiện quyền thừa

Một Pod chạy non-root, dùng image đã ký, không mount Docker socket và chỉ được gọi qua HTTPS vẫn có thể trở thành điểm khởi đầu cho một sự cố nghiêm trọng nếu ServiceAccount của nó được cấp quyền quá rộng. Ví dụ, một API chỉ cần đọc một ConfigMap nhưng lại được bind vào `edit` hoặc `cluster-admin`; khi ứng dụng bị RCE, kẻ tấn công có thể dùng chính danh tính hợp lệ của Pod để đọc Secrets, tạo workload mới hoặc sửa cấu hình trong phạm vi quyền được cấp.

Vì vậy, review một file `Role` riêng lẻ chưa đủ. Cần xác định **danh tính thật của request, toàn bộ grants áp dụng cho danh tính đó, phạm vi resource, authorization chain và những đường gián tiếp biến quyền tưởng như vô hại thành quyền điều khiển workload khác**. Đây là nội dung của bài **“Rà soát quyền hiệu lực và phát hiện quyền thừa”**, thuộc chương **Danh tính workload** của module `DEVSECOPS_CONTAINER_SECURITY`.

Module xây dựng tư duy bảo mật container xuyên suốt quá trình build, phân phối và chạy workload, từ thiết kế image, quét lỗ hổng, SBOM đến bảo vệ registry; người học thực hành giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trong bối cảnh đó, quyền Kubernetes là một phần của blast radius sau khi container bị compromise. Mục tiêu không chỉ là “Role nhìn có vẻ nhỏ”, mà là **mỗi workload chỉ có thể thực hiện đúng những hành động cần thiết, trên đúng tài nguyên, trong đúng phạm vi và có bằng chứng kiểm tra lặp lại được**.

> **Nguyên tắc cốt lõi:** quyền hiệu lực là kết quả của **identity + toàn bộ grants + scope + authorizer chain + admission/policy controls liên quan**. RBAC grants được cộng dồn; một Role hẹp không triệt tiêu quyền rộng được cấp qua binding khác. Kiểm tra đúng danh tính và hành động cụ thể, không suy luận từ tên Role hoặc từ quyền của người đang chạy `kubectl`.

Các tên cluster, namespace, ServiceAccount, workload và image trong bài đều là ví dụ. Không chạy lệnh thay đổi quyền trên production chỉ để hoàn thành lab. Các bài thực hành dùng namespace sandbox được cấp phép, ưu tiên read-only inspection, `kubectl auth can-i`, dry-run và policy review; không tạo `cluster-admin`, không impersonate danh tính ngoài phạm vi, không đọc nội dung Secret và không thử khai thác privilege escalation trên cluster thật.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt authentication, authorization, admission và application-level authorization.
2. Xác định đúng username, groups và ServiceAccount identity của một request.
3. Tính quyền RBAC hiệu lực từ Role, ClusterRole, RoleBinding, ClusterRoleBinding, group grants và aggregated roles.
4. Phân tích scope namespace/cluster, API groups, resources, subresources, verbs, `resourceNames` và non-resource URLs.
5. Phát hiện wildcard grants, built-in roles rộng, `system:` grants và quyền được kế thừa qua groups.
6. Nhận diện đường leo thang quyền gián tiếp qua `create pods`, sửa workload template, mount Secrets, chọn ServiceAccount, `exec`, `bind`, `escalate`, `impersonate` và node access.
7. Dùng `kubectl auth can-i` và authorization review đúng subject, đúng verb/resource/namespace mà không lấy dữ liệu nhạy cảm.
8. Hiểu giới hạn của `SelfSubjectRulesReview`, `SubjectAccessReview`, RBAC inspection và các authorizers ngoài RBAC.
9. Thiết kế quy trình inventory, policy-as-code, admission controls, audit và drift detection để phát hiện quyền thừa.
10. Hoàn thành các bài lab an toàn, lập báo cáo quyền hiệu lực, xử lý phát hiện và xây dựng checklist production.

## 1. Quyền hiệu lực là gì?

### 1.1. Không thể đánh giá chỉ bằng một Role

Giả sử ServiceAccount `orders-reader` có Role sau:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
~~~

Role này chỉ mô tả một grant: đọc ConfigMap có tên `orders-settings` trong namespace `payments`, nếu được cấp qua một binding thích hợp. Nhưng cùng ServiceAccount có thể còn:

- Một `RoleBinding` khác cấp `edit` trong namespace.
- Một `ClusterRoleBinding` cấp quyền cluster-wide.
- Quyền thông qua group `system:serviceaccounts:payments`.
- Quyền bổ sung do authorizer khác trong control plane.
- Quyền gián tiếp vì một actor có thể tạo Pod dùng ServiceAccount mạnh hơn.

Do đó, **Role hẹp không đồng nghĩa principal có quyền hẹp**.

### 1.2. Định nghĩa thực dụng

Với một request, cần xác định ít nhất:

| Thành phần | Câu hỏi |
| --- | --- |
| Identity | Request được xác thực thành username/groups nào? |
| API action | Verb là gì: get, list, watch, create, update, patch, delete...? |
| Target | API group, resource/subresource, object name và namespace nào? |
| RBAC grants | Những Role/ClusterRole rules nào áp dụng qua mọi bindings? |
| Other authorizers | Node, webhook hoặc authorizer khác có tham gia không? |
| Admission | Nếu request được authorize, admission có thể từ chối/mutate object không? |
| Application policy | Ứng dụng/broker có kiểm tenant, role hoặc business permission riêng không? |

**Quyền hiệu lực** là câu trả lời cho một tuple cụ thể, ví dụ: “`system:serviceaccount:payments:orders-reader` có thể `get` ConfigMap `orders-settings` trong `payments` hay không?”. Không có một con số “permission level” đơn giản đại diện chính xác mọi hành động.

### 1.3. Quyền được cho phép khác quyền thực sự sử dụng

Một ServiceAccount có thể được phép `list secrets` nhưng ứng dụng chưa từng gọi hành động đó. Cả hai dữ kiện đều quan trọng:

- **Granted capability:** những gì danh tính có thể làm nếu credential bị sử dụng.
- **Observed behavior:** những gì audit logs/telemetry cho thấy workload thực sự đã làm trong khoảng thời gian quan sát.
- **Required capability:** những gì ứng dụng cần để hoạt động đúng.

Least privilege yêu cầu thu hẹp granted capability về required capability, đồng thời theo dõi observed behavior. Không dùng “chưa thấy gọi” làm bằng chứng tuyệt đối rằng quyền không cần; có thể là chức năng hiếm, failover hoặc job định kỳ chưa chạy trong cửa sổ quan sát.

### 1.4. Quyền hiệu lực có thể thay đổi mà Pod không restart

Khi một `RoleBinding` mới được thêm cho ServiceAccount đang chạy, quyền API có thể thay đổi ngay khi authorizer sử dụng cấu hình mới. Không nhất thiết cần rebuild image hoặc rollout Deployment. Ngược lại, thay `serviceAccountName` trong Pod template thường tạo Pods mới qua rollout. Vì vậy review phải theo dõi **RBAC objects và workload templates** độc lập.

## 2. Authentication, authorization và admission là ba lớp khác nhau

### 2.1. Request đi qua các lớp nào?

~~~mermaid
flowchart TD
  C["Client / Pod / controller"]
  TLS["TLS endpoint"]
  AUTHN["Authentication: xác định username và groups"]
  AUTHZ["Authorization: RBAC / Node / Webhook / ABAC"]
  ADMIT["Admission: validate hoặc mutate object nếu request thuộc scope"]
  API["API operation / persistence"]
  DENY["401 / 403 / admission rejection"]
  C --> TLS --> AUTHN --> AUTHZ
  AUTHN -->|credential không hợp lệ| DENY
  AUTHZ -->|không được phép| DENY
  AUTHZ -->|được phép| ADMIT
  ADMIT -->|bị policy từ chối| DENY
  ADMIT -->|được chấp nhận| API
~~~

Sơ đồ đơn giản hóa; thứ tự và thành phần cụ thể phụ thuộc request type, API server configuration và các extension. Điều cần nhớ:

- **Authentication** xác định caller là ai; nó không cấp quyền đọc resource.
- **Authorization** đánh giá caller có được thực hiện hành động cụ thể hay không.
- **Admission** kiểm tra/mutate những API objects nằm trong phạm vi admission; nó không thay thế mọi authorization checks và không chạy cho mọi request.
- **Application authorization** có thể kiểm tenant/role/action sau khi request đã qua Kubernetes API hoặc tới một service khác.

### 2.2. 401, 403 và admission rejection

| Kết quả | Diễn giải thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` | Credential thiếu, sai, hết hạn hoặc không được chấp nhận | Authentication method, token/cert, issuer, audience, expiry |
| `403 Forbidden` | Identity đã được xác định nhưng authorization từ chối, hoặc một policy trả về forbidden | Username/groups, verb/resource/scope, authorizer và audit |
| Admission rejection | Authorization có thể đã cho phép nhưng object không qua policy validation | Admission webhook/policy, Pod Security, field violations |
| `404 NotFound` | Object/API path không tồn tại hoặc bị che theo behavior của endpoint | API group/version/path, namespace, object name |

Không “chữa 403” bằng cách cấp `cluster-admin`. Không tắt admission policy chỉ vì một object bị từ chối. Hãy tìm **request tuple và policy cụ thể** trước khi thay đổi.

### 2.3. Admission không làm một Role trở nên hẹp

Ví dụ Role cho phép `create pods` trong namespace, còn Pod Security Admission cấm `privileged: true`. Admission có thể ngăn một Pod privileged, nhưng Role vẫn cho phép caller tạo Pods khác trong namespace. Caller có thể dùng Pod thường để chọn ServiceAccount khác, mount Secret hoặc khai báo volumes nếu các chính sách liên quan không chặn. Review cả RBAC capability lẫn admission guardrails.

### 2.4. Application role không tự ánh xạ thành Kubernetes RBAC

Quyền `admin` trong ứng dụng web, Kubernetes ClusterRole `admin` và cloud IAM `AdministratorAccess` là ba khái niệm khác nhau. Không ánh xạ tên giống nhau thành quyền giống nhau. Một ứng dụng có thể cần quyền quản lý tenant trong database nhưng **không cần quyền sửa Kubernetes Deployments**.

## 3. Xác định đúng danh tính: user, group và ServiceAccount

### 3.1. Kubernetes authorizer đánh giá username và groups

Sau authentication, request có identity context gồm username, groups và có thể có extra attributes. RBAC có thể bind:

- `kind: User`: username do authenticator cung cấp.
- `kind: Group`: group membership từ authenticator.
- `kind: ServiceAccount`: một SA cụ thể theo namespace/name.

Đối với SA, username thường có dạng:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Ví dụ:

~~~text
system:serviceaccount:payments:orders-reader
~~~

Không tự suy groups chỉ từ username; xem authenticator/cluster identity mapping và audit evidence.

### 3.2. Các nhóm ServiceAccount đặc biệt

Những group names thường gặp:

| Group | Phạm vi |
| --- | --- |
| `system:serviceaccounts` | Các ServiceAccounts trong cluster |
| `system:serviceaccounts:<namespace>` | ServiceAccounts của namespace cụ thể |
| `system:authenticated` | Những identities đã được xác thực, tùy authenticator |

Binding cho `system:serviceaccounts` hoặc `system:authenticated` có thể mở quyền rất rộng. Một RoleBinding trong namespace chỉ cấp quyền namespaced trong namespace của binding, nhưng group subject vẫn có thể làm nhiều SA cùng namespace được hưởng quyền. ClusterRoleBinding cho group rộng có thể ảnh hưởng toàn cluster.

### 3.3. Đừng quên groups từ OIDC/IdP

Người vận hành có thể được map từ OIDC groups như `platform-admins`, `developers` hoặc `read-only-auditors`. Nếu một group được bind `edit` ở nhiều namespaces, một user mới được thêm vào group có thể nhận quyền đó mà không có thay đổi Kubernetes RBAC objects. Vì vậy:

- Review IdP group membership và sync process.
- Xác định username/group claim mapping, prefix và case sensitivity.
- Theo dõi thay đổi group membership ở IdP.
- Không cấp quyền cluster-wide cho group chỉ dựa vào tên có chữ “developer” hoặc “operator”.

### 3.4. `system:masters` và nhóm đặc quyền

`system:masters` là một nhóm đặc biệt có đặc quyền rất cao trong Kubernetes và có thể bypass các authorization checks thông thường theo cấu hình/control-plane behavior. Không dùng group này cho người dùng hay workload thông thường; credentials thuộc nhóm này cần được bảo vệ như break-glass superuser credentials. Một `kubectl auth can-i` review thường không thay thế việc audit cách cluster phân phối credential thuộc nhóm đặc quyền.

### 3.5. Quyền impersonation làm thay đổi identity được đánh giá

Khi người gọi được phép impersonate user/group/ServiceAccount, họ có thể gửi request dưới identity khác. Quyền `impersonate` cần được xem là đặc quyền nhạy cảm:

- Có thể impersonate `users`, `groups`, `serviceaccounts` và một số extra attributes.
- Phạm vi có thể bị giới hạn bằng `resourceNames` trong rule phù hợp.
- Một grant rộng cho `system:masters` hoặc nhóm admin có thể phá vỡ audit attribution nếu không kiểm soát.
- Audit cần giữ cả identity gốc (người impersonate) và identity được impersonate theo thông tin audit.

### 3.6. Quyền của Pod creator cũng là một phần của workload identity review

Một developer không có quyền `get secrets` trực tiếp vẫn có thể có đường truy cập gián tiếp nếu họ được tạo Pod tùy ý trong namespace chứa Secret hoặc ServiceAccount mạnh. Phải kiểm **ai được tạo/sửa Pods, Deployments, Jobs, CronJobs, StatefulSets và RoleBindings**, không chỉ permissions của SA hiện tại.

## 4. Mô hình RBAC: rules, roles và bindings

### 4.1. Rule mô tả một tập hành động

Một rule gồm:

- `apiGroups`: nhóm API; core API dùng chuỗi rỗng `""`.
- `resources`: resources hoặc subresources, ví dụ `pods`, `pods/log`.
- `verbs`: hành động như `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`.
- `resourceNames` (tùy chọn): giới hạn một số hành động vào tên resource cụ thể.
- `nonResourceURLs` (trong ClusterRole): các API paths không phải Kubernetes resource objects.

Ví dụ:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
~~~

Rule không nói “được phép đọc mọi thứ có tên settings”; nó nói `get` một resource type cụ thể, thuộc API group cụ thể, trong scope của binding áp dụng.

### 4.2. Role và ClusterRole

| Object | Phạm vi định nghĩa | Ghi chú |
| --- | --- | --- |
| `Role` | Namespaced | Rules áp dụng trong namespace của Role khi được RoleBinding cấp |
| `ClusterRole` | Cluster-level object | Có thể mô tả quyền cluster-scoped hoặc quyền namespaced dùng lại |

Một ClusterRole có thể được bind qua RoleBinding để áp dụng cho namespaced resources trong namespace của RoleBinding. Nếu bind qua ClusterRoleBinding, quyền được cấp theo scope cluster của rules. **Đọc cả loại role lẫn loại binding**; chỉ nhìn tên `ClusterRole` không đủ xác định quyền cuối cùng.

### 4.3. RoleBinding và ClusterRoleBinding

| Binding | Subject | Phạm vi grant |
| --- | --- | --- |
| `RoleBinding` tham chiếu `Role` | User/Group/ServiceAccount | Resource trong namespace của RoleBinding |
| `RoleBinding` tham chiếu `ClusterRole` | User/Group/ServiceAccount | Namespaced resources trong namespace của RoleBinding theo rules được tham chiếu |
| `ClusterRoleBinding` tham chiếu `ClusterRole` | User/Group/ServiceAccount | Cluster-wide scope của ClusterRole rules |

RoleBinding subject ServiceAccount phải nêu namespace. Một binding có thể chứa nhiều subjects; mỗi subject nhận grant tương ứng. Một subject có thể được cấp quyền qua nhiều bindings.

### 4.4. RBAC grants cộng dồn, không có deny rule để trừ quyền

Kubernetes RBAC thông thường chỉ định các allow rules; **không có rule deny để một RoleBinding hẹp ghi đè RoleBinding rộng**. Nếu một user có:

- RoleBinding A cho `get configmaps`.
- RoleBinding B cho `edit`.
- ClusterRoleBinding C cho `view` trên cluster.

Quyền được phép là hợp của các grants mà authorizer áp dụng. Muốn loại bỏ quyền thừa, phải gỡ hoặc thu hẹp grant nguồn, không tạo một Role “deny secrets”.

### 4.5. RoleBinding không phải role inheritance

Kubernetes RBAC không tự suy ra `admin` bao gồm `view` vì tên role. Built-in roles và aggregated ClusterRoles có rules được xác định trong API objects/controller; quyền của subject phát sinh từ bindings thực tế. Không dùng tên role làm bằng chứng thay cho đọc `rules` và `roleRef`.

## 5. Phân tích scope: namespace và cluster

### 5.1. Namespaced resources

Pods, ConfigMaps, Secrets, Deployments, Jobs, Services, PVCs và nhiều resources khác thuộc namespace. Một RoleBinding trong `payments` chỉ cấp quyền namespaced tương ứng trong `payments`, ngay cả khi nó tham chiếu ClusterRole.

### 5.2. Cluster-scoped resources

Nodes, Namespaces, PersistentVolumes, StorageClasses, CustomResourceDefinitions và nhiều resource khác có scope cluster. Một Role namespaced không thể cấp quyền thực tế trên cluster-scoped resource như thể resource đó nằm trong namespace. Quyền với cluster-scoped resources thường cần ClusterRole được bind qua ClusterRoleBinding.

### 5.3. Namespace scope không tự là tenant boundary hoàn chỉnh

Một RoleBinding hẹp trong namespace `team-a` không tự ngăn principal:

- Tạo Pods chọn ServiceAccount mạnh hơn trong cùng namespace.
- Đọc Secrets bằng cách mount chúng vào workload nếu có quyền tạo Pod và admission không ngăn.
- Dùng `pods/exec` vào Pod khác nếu được cấp subresource permissions.
- Truy cập node/host qua privileged Pod hoặc hostPath nếu Pod Security/admission không chặn.
- Sửa RoleBindings hoặc workload templates nếu được cấp quyền tương ứng.

Với multi-tenant clusters, cần kết hợp namespace isolation, Pod Security Admission, NetworkPolicy/CNI, quotas, storage isolation, admission policy, node separation và RBAC.

### 5.4. Cross-namespace grants

Một ClusterRoleBinding có thể cấp quyền trên namespaced resources ở nhiều namespaces. Một RoleBinding chỉ giới hạn trong namespace của binding, nhưng có thể được lặp lại nhiều namespace; tổng hợp các binding vẫn tạo quyền rộng. Inventory nên thống kê **principal × namespace × resource × verb**, không chỉ đếm số Roles.

## 6. Verbs, resources, subresources và non-resource URLs

### 6.1. Đừng đánh đồng get, list, watch

| Verb | Ý nghĩa thực tế |
| --- | --- |
| `get` | Đọc một object theo tên |
| `list` | Đọc một collection, thường gồm nhiều objects |
| `watch` | Theo dõi thay đổi của collection/resources |
| `create` | Tạo object hoặc gọi operation được ánh xạ tới create |
| `update` | Thay thế object theo API semantics |
| `patch` | Cập nhật một phần object |
| `delete` | Xóa object |
| `deletecollection` | Xóa collection nếu API/resource hỗ trợ |

`list`/`watch` có thể tiết lộ nhiều object hơn `get` một object. `watch` còn tạo luồng metadata/data thay đổi liên tục. Chỉ cấp các verbs ứng dụng thực sự cần; không cấp `*` cho tiện.

### 6.2. Subresources là bề mặt quyền riêng

Một số ví dụ:

| Resource/subresource | Rủi ro cần xem |
| --- | --- |
| `pods/log` | Có thể tiết lộ logs, kể cả credential nếu app log sai |
| `pods/exec` | Cho phép tương tác process/shell trong container theo request semantics |
| `pods/attach` | Kết nối tới process streams |
| `pods/portforward` | Tạo đường truy cập network tới Pod |
| `pods/proxy`, `services/proxy` | Proxy tới workload/service |
| `nodes/proxy` | Có thể mở đường tới kubelet/node endpoints; rất nhạy cảm |
| `serviceaccounts/token` | Gọi TokenRequest để yêu cầu token theo policy/audience |
| `certificatesigningrequests/approval` | Phê duyệt CSR, ảnh hưởng identity/certificate lifecycle |

Verb cụ thể phụ thuộc HTTP/API method và resource; review phải nhìn cả `resources` lẫn subresources, không suy rằng quyền `get pods` đồng nghĩa quyền `pods/exec`.

### 6.3. Non-resource URLs

Kubernetes API còn có paths không phải resource object, ví dụ một số discovery/health endpoints. ClusterRole có thể chứa `nonResourceURLs` và verbs như `get`. Đây là scope khác với `resources: ["pods"]`. Một rule wildcard URL như `/*` cần được review cẩn thận và không cấp cho app thông thường.

### 6.4. `resourceNames` hữu ích nhưng có giới hạn

`resourceNames` có thể giới hạn một số operations tới tên object cụ thể. Tuy nhiên:

- `get`, `update`, `patch`, `delete` có thể được giới hạn theo tên.
- `list`/`watch` với resourceNames thường yêu cầu client dùng field selector `metadata.name=<name>` để request được authorize.
- `create` thường không thể bị giới hạn theo resource name bằng `resourceNames`, vì tên object chưa được dùng theo cùng cách trong authorization decision.
- Một số subresources/operations có semantics riêng.

Không coi `resourceNames` là cơ chế tenant isolation hoàn chỉnh. Hãy test đúng request pattern mà client thực sự gửi.

## 7. Wildcard và built-in roles: những grants dễ bị bỏ sót

### 7.1. Wildcard làm quyền nở theo API tương lai

~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~

Rule này rộng vì nó cho phép mọi verbs trên mọi resources trong mọi API groups nằm trong scope binding. Khi cluster cài thêm CRDs/operators, wildcard có thể áp dụng tới những resource types mới mà người tạo Role không dự đoán lúc đầu. Vì vậy wildcard có **future expansion risk**, không chỉ quyền đang tồn tại hôm nay.

Wildcard ở các vị trí khác cũng cần review:

- `apiGroups: ["*"]`: áp dụng trên nhiều API groups.
- `resources: ["*"]`: áp dụng trên resources/subresources theo semantics RBAC.
- `verbs: ["*"]`: bao gồm cả các hành động mới/ít dùng.
- `nonResourceURLs: ["*"]` hoặc `["/*"]`: mở rộng API paths ngoài resource objects.

Nếu một controller thực sự cần quyền rộng trên một API group, cân nhắc liệt kê resources/verbs cụ thể, tách Role và đặt review date. Ngoại lệ wildcard phải có owner, lý do, blast-radius assessment và hạn rà soát.

### 7.2. Built-in ClusterRoles phổ biến

| Role | Mục đích/đặc điểm | Rủi ro khi cấp sai |
| --- | --- | --- |
| `cluster-admin` | Quyền quản trị rất rộng; dùng cho cluster administrators/break-glass theo policy | Compromise có thể ảnh hưởng toàn cluster |
| `admin` | Quản trị phần lớn resources trong một namespace khi bind qua RoleBinding | Có thể quản lý workload/RoleBinding và tạo đường gián tiếp |
| `edit` | Đọc/sửa nhiều resources namespaced, có thể truy cập Secrets và chạy Pods dưới ServiceAccounts trong namespace | Thường quá rộng cho ứng dụng chỉ đọc config |
| `view` | Read-only phần lớn namespaced resources, thường loại trừ Secrets và một số quyền nhạy cảm | Vẫn có thể lộ metadata/config; không mặc định phù hợp cho mọi SA |

Built-in roles là **bộ quyền chuẩn có thể thay đổi theo Kubernetes version và aggregation**. Đọc rules thực tế trong cluster. Không dùng `view` cho mọi workload chỉ vì không có write verbs; metadata và ConfigMaps vẫn có thể nhạy cảm.

### 7.3. Built-in role `edit` và đường truy cập gián tiếp

`edit` không chỉ là “đọc và sửa object vô hại”. Trong namespace, quyền quản lý workloads và truy cập Secrets có thể giúp actor:

- Thay đổi Deployment/Job để chạy code do họ kiểm soát.
- Tạo Pod dùng ServiceAccount khác trong namespace.
- Mount Secret vào Pod nếu admission không ngăn.
- Đọc/sửa data trong một số resources namespaced.

Vì thế, bind `edit` cho CI runner, bot hoặc application controller có thể cho phép privilege escalation ngay cả khi subject không có quyền `get secrets` trực tiếp trong Role mà reviewer đang nhìn.

### 7.4. Built-in `view` không phải bằng chứng “không có dữ liệu nhạy cảm”

Một `view` grant có thể đọc Pods, Deployments, ConfigMaps và metadata. ConfigMap có thể bị dùng sai để lưu password/token; Pod spec có thể lộ env references, image paths, volume names và topology. Review cần kiểm data classification, logging và workload metadata, không chỉ xem built-in role label.

### 7.5. Không chỉnh built-in `system:` roles trực tiếp

Nhiều ClusterRoles/Bindings bắt đầu bằng `system:` được Kubernetes tạo và có thể được **auto-reconcile** khi API server khởi động. Thay đổi trực tiếp có thể bị khôi phục hoặc làm hỏng chức năng control plane. Tạo custom Role/ClusterRole riêng và binding có owner; không sửa `system:node`, `system:discovery` hoặc role hệ thống để “thử” quyền.

## 8. Aggregated ClusterRoles và quyền kế thừa từ labels

### 8.1. Aggregation là cách ghép rules

Một ClusterRole có thể có `aggregationRule` chọn các ClusterRoles khác theo labels. ClusterRole aggregation controller tổng hợp rules vào `rules` của role đích. Ví dụ một role dành cho UI có thể nhận rules từ các custom roles mang label được chỉ định.

~~~yaml
# Ví dụ cấu trúc minh họa; không apply lên cluster dùng chung.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: team-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
~~~

Một ClusterRole khác mang label selector tương ứng có thể đóng góp rules. Khi review quyền, phải xem:

1. `aggregationRule` của role đích.
2. Labels trên mọi ClusterRoles được chọn.
3. `rules` hiện tại sau aggregation.
4. Controller/actor có quyền tạo hoặc patch ClusterRoles/labels.

### 8.2. Label mutation có thể làm quyền thay đổi

Nếu một actor có quyền patch ClusterRole labels, họ có thể khiến một role mới được aggregation vào một role đã được bind rộng. Quyền hiệu lực thay đổi **qua label selection**, dù binding subject không đổi. Bảo vệ labels và quyền quản trị ClusterRoles là một phần của RBAC review.

### 8.3. Built-in aggregation labels

Kubernetes có một số labels tiêu chuẩn dùng để aggregate custom rules vào built-in roles như `view`, `edit` hoặc `admin`. Chỉ thêm label `rbac.authorization.k8s.io/aggregate-to-view: "true"` khi thực sự hiểu ai nhận role đó và data nào sẽ được đọc. Một custom CRD có thể chứa credential/tenant data; aggregate quyền đọc CRD vào `view` có thể làm lộ dữ liệu cho nhóm người xem rộng.

### 8.4. Kiểm chứng aggregation

~~~sh
# Chỉ đọc cluster roles; cần quyền list/get clusterroles.
kubectl get clusterroles
kubectl get clusterrole team-observer -o yaml
kubectl get clusterroles --show-labels
~~~

Không dựa vào file Git riêng nếu có operators hoặc administrators tạo ClusterRoles trực tiếp trên cluster. So sánh desired vs actual và kiểm `rules` sau khi controller reconcile.

## 9. Authorization modes ngoài RBAC

### 9.1. Authorization chain có thể có nhiều authorizers

Kubernetes API server có thể cấu hình nhiều authorizers, ví dụ:

- **Node authorizer:** kiểm quyền của kubelet/node identity đối với resources liên quan node/Pods được gắn.
- **RBAC authorizer:** đánh giá Role/ClusterRole bindings.
- **Webhook authorizer:** gửi authorization review tới external policy service.
- **ABAC authorizer:** policy dựa attributes trong các cluster cũ hoặc cấu hình đặc thù.
- Các cơ chế/authorizers khác theo phiên bản và distribution.

Thứ tự và decision semantics phụ thuộc API server configuration. Một authorizer có thể trả `Allow`, `Deny` hoặc `NoOpinion`; cách ghép nhiều authorizers phải đọc theo cấu hình thực. Không giả định RBAC là nguồn quyền duy nhất nếu cluster còn webhook/ABAC/Node authorizer.

### 9.2. `kubectl auth can-i` kiểm điều gì?

`kubectl auth can-i` gửi một **SelfSubjectAccessReview** để hỏi authorizer xem identity hiện tại có được phép thực hiện một request tuple không. Khi dùng `--as`, lệnh yêu cầu impersonation; nếu được chấp nhận, kiểm tra theo identity được impersonate. Đây là công cụ tốt cho câu hỏi cụ thể, nhưng không phải lúc nào cũng liệt kê toàn bộ mọi capability có thể tồn tại.

### 9.3. SelfSubjectRulesReview có thể không đầy đủ

`kubectl auth can-i --list` sử dụng SelfSubjectRulesReview để liệt kê rules cho namespace. Kết quả có thể có `incomplete`/`evaluationError` khi authorizer không thể đưa ra danh sách đầy đủ. Một số authorizers không hỗ trợ enumerate rules như RBAC. Vì vậy:

- Dùng `can-i` theo từng hành động nhạy cảm cụ thể.
- Đọc `incomplete`/`evaluationError` thay vì bỏ qua.
- Kiểm RBAC objects và external policy sources.
- Không coi danh sách rỗng hoặc thiếu rules là bằng chứng tuyệt đối không có quyền.

### 9.4. SubjectAccessReview và quyền tạo review

`SubjectAccessReview` cho phép một service/administrator hỏi API server về authorization của một subject cụ thể. Đây là API hữu ích cho external authorization integrations nhưng caller cần quyền tạo loại review đó và phải bảo vệ request/response. Với người dùng tự kiểm quyền hiện tại, `SelfSubjectAccessReview` phù hợp hơn. Không cấp `create subjectaccessreviews` cho mọi Pod chỉ để chạy audit.

### 9.5. Admission policy không phải authorizer

ValidatingAdmissionPolicy, admission webhooks và Pod Security Admission kiểm object requests trong admission phase. Một policy có thể cấm Pod `privileged` dù RBAC cho phép `create pods`, nhưng nó không làm Role grant mất đi. Review phải ghi:

- RBAC authorization result.
- Admission policies/webhooks được gọi.
- Policy mode: audit, warn hay enforce.
- Namespace/selector/exception coverage.
- Ai có quyền sửa hoặc tắt policy.

### 9.6. Node authorizer và quyền truy cập kubelet

Node authorizer dành cho kubelet identity, không phải lý do để cấp `nodes/proxy` cho app. Quyền đọc/sửa Node, proxy tới kubelet hoặc truy cập node filesystem có thể tạo đường thoát khỏi ranh giới namespace. Kiểm `nodes/proxy`, `nodes/stats`, `nodes/log`, `nodes/metrics`, `nodes/spec` và các subresources/endpoint liên quan theo cluster version. Không cấp quyền node proxy cho workload trừ khi có use case platform được phê duyệt.

## 10. Đường leo thang quyền gián tiếp cần phát hiện

### 10.1. Quyền `create pods` có thể là quyền dùng identity khác

Nếu actor có thể tạo Pod tùy ý trong namespace, họ có thể chọn một ServiceAccount quyền cao hơn bằng `spec.serviceAccountName`, trừ khi admission policy hạn chế. Điều này biến “không có `get secrets`” thành chưa đủ để bảo vệ Secrets. Cần đánh giá Pod Security, allowed SA list, Secret mounts, volume sources, host namespaces và image trust.

### 10.2. Sửa workload templates có thể thay code chạy dưới SA hiện hữu

Quyền patch/update Deployments, StatefulSets, DaemonSets, Jobs hoặc CronJobs có thể cho phép thay image/command/volumes/SA selection. Nếu workload đang dùng SA mạnh, actor có thể thay code để chạy trong cùng trust boundary. Review `patch`/`update` trên controllers như một quyền thực thi code, không chỉ quyền sửa metadata.

### 10.3. Đọc Secrets trực tiếp và mount Secrets gián tiếp

`get/list/watch secrets` là quyền nhạy cảm. Nhưng người có quyền tạo Pods trong namespace có thể mount Secret vào Pod và đọc nó qua process, nếu admission và policy không ngăn. Vì vậy:

- Không chỉ hỏi `can-i get secrets?`.
- Kiểm `can-i create pods`, patch workloads và `pods/exec`.
- Kiểm admission controls cho Secret references/ServiceAccount use.
- Tách namespaces theo trust boundary và không dùng chung Secrets giữa tenants.

### 10.4. `pods/exec`, `pods/attach`, `pods/portforward`

Các quyền này có thể cho phép tương tác với workload đang chạy:

- `pods/exec`: truy cập process/container context, files và credentials mà process đọc được.
- `pods/attach`: kết nối streams của process.
- `pods/portforward`: mở đường mạng tới service ports trong Pod.

Không cấp các quyền này cho app runtime chỉ để “debug tiện”. Dùng break-glass access có thời hạn, audit, approval và session recording theo policy.

### 10.5. `bind` và `escalate`

RBAC có các verbs đặc biệt:

- `bind`: cho phép bind một Role/ClusterRole mà caller không có đủ quyền để tự bind theo quy tắc chống privilege escalation.
- `escalate`: cho phép tạo/cập nhật Role/ClusterRole với quyền vượt quá quyền caller đang có.

Quyền `bind`/`escalate` thường chỉ dành cho platform administrators và các controllers rất đặc thù. Review mọi grant có các verbs này cùng `roleRef`, resource names và scope.

### 10.6. `impersonate`

`impersonate` user/group/ServiceAccount cho phép request được gửi dưới danh tính khác. Nếu subject có thể impersonate principal đặc quyền, họ có thể kế thừa quyền của principal đó trong các request được impersonate. Giới hạn resourceNames/namespace/subject, kiểm audit identity gốc và không cấp impersonation cho application SAs.

### 10.7. TokenRequest: `serviceaccounts/token`

Quyền tạo token qua subresource `serviceaccounts/token` có thể cho phép caller yêu cầu token cho ServiceAccount trong phạm vi được phép, với audience/expiration theo API policy. Đây không phải quyền “đọc metadata SA”; nó là quyền phát hành credential. Kiểm chính xác SA names, namespace, audience và caller rights. Không cấp rộng cho controllers không cần mint tokens.

### 10.8. CSR approval và certificate identities

Quyền approve CertificateSigningRequests có thể ảnh hưởng cấp phát client certificates. Một certificate được ký có thể được ánh xạ thành username/groups theo authenticator/certificate subject. Review `certificatesigningrequests/approval`, signerName, usages và approver policy. Không bind quyền approve CSR cho workloads thông thường.

### 10.9. Node/host paths và workload execution

Các quyền kết hợp như tạo Pod, privileged Pod, hostPath, hostPID/hostNetwork, `nodes/proxy` hoặc runtime socket access có thể mở đường tới node. Admission controls/Pod Security Standards có thể giảm một số cấu hình, nhưng cần kiểm enforcement và exemptions. Không coi namespace boundary bảo vệ được node khi Pod spec được phép mount host resources.

### 10.10. Tóm tắt đường leo thang

| Quyền ban đầu | Đường rủi ro | Kiểm soát chính |
| --- | --- | --- |
| `create pods` | Chọn SA/Secret/volume trong namespace | Admission allowed SAs, namespace isolation, Pod Security |
| `patch deployments` | Thay image/command/SA của workload | GitOps controls, approvals, image verification |
| `get secrets` | Lấy credential trực tiếp | Không cấp nếu không cần, Secret separation/audit |
| `pods/exec` | Đọc file/token hoặc điều khiển app process | Break-glass, short-lived access, audit |
| `pods/portforward` | Tạo đường truy cập service nội bộ | Hạn chế RBAC, approvals, audit |
| `bind`/`escalate` | Tạo binding/Role quyền cao | Chỉ platform security admins |
| `impersonate` | Gọi API dưới principal mạnh | Scope subject, audit origin/target |
| `serviceaccounts/token` | Mint token cho SA | Audience/SA scope, least privilege |
| CSR approval | Cấp certificate identity | Signer/usages policy, approval workflow |
| `nodes/proxy` | Tiếp cận kubelet/node APIs | Không cấp cho app, node hardening |

## 11. Quy trình rà soát quyền hiệu lực

### 11.1. Bắt đầu bằng workload và hành vi cần thiết

Không bắt đầu bằng cách chọn một built-in role rồi cố chứng minh nó phù hợp. Bắt đầu từ ứng dụng:

1. Tên workload, namespace, owner, image digest và môi trường.
2. Pod/Deployment/Job thực tế dùng ServiceAccount nào?
3. Workload có thật sự gọi Kubernetes API không?
4. Nếu có, request tuples nào được ứng dụng gửi trong các luồng chính, scheduled jobs và failover?
5. Tài nguyên nào có dữ liệu nhạy cảm hoặc ảnh hưởng cluster?
6. Ai có thể tạo/sửa workload chạy dưới SA đó?
7. Những quyền nào được cấp trực tiếp, qua groups hoặc thông qua các bindings khác?

Thu thập evidence từ audit logs, application client configuration và code review. Không lấy token ra để “xem nó là ai”; Pod spec, SA object và API audit identity thường đủ để xác định principal.

### 11.2. Lập inventory theo subject và binding

| Field | Ví dụ |
| --- | --- |
| Subject kind/name/namespace | ServiceAccount / orders-reader / payments |
| Username/groups | `system:serviceaccount:payments:orders-reader` và groups tương ứng |
| Binding | `payments-read-config`, `platform-observer` |
| Role reference | Role hoặc ClusterRole |
| Scope | Namespace `payments` hoặc cluster-wide |
| Rules | API groups, resources, subresources, verbs, resourceNames |
| Grant source | SA direct, namespace group, IdP group, ClusterRoleBinding |
| Owner | Team/platform controller |
| Last review / expiry | Ngày và kỳ hạn |
| Required? | Required / unused / unknown |

Một subject có thể xuất hiện trong nhiều bindings. Một group grant có thể áp dụng cho nhiều subjects. Một ClusterRole có thể được aggregation từ các ClusterRoles khác. Phải resolve **toàn bộ quan hệ**, không chỉ tìm Role có tên giống SA.

### 11.3. Quy trình 8 bước

~~~text
1. Resolve actual identity:
   Pod -> serviceAccountName -> namespace -> authenticated username/groups

2. Inventory direct and group grants:
   RoleBindings + ClusterRoleBindings + subjects

3. Resolve referenced roles:
   Role + ClusterRole rules + aggregation selectors + labels

4. Resolve request surface:
   apiGroup/resource/subresource/verb/namespace/name/nonResourceURL

5. Inspect other authorization sources:
   Node, webhook, ABAC, custom policy, authenticator group mapping

6. Identify indirect privilege paths:
   pod/workload create or patch, exec, secrets, bind/escalate/impersonate,
   token request, CSR approval, nodes/proxy, cloud federation

7. Validate targeted permissions:
   can-i / review API / audit evidence / approved runtime tests

8. Compare required vs granted vs observed:
   remove unnecessary grants with owner, canary, rollback and retest
~~~

### 11.4. Phân loại phát hiện

| Mức | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Critical | App SA có cluster-admin; untrusted tenant impersonate admin; unrestricted bind/escalate | Incident/urgent privilege reduction |
| High | SA đọc/list Secrets rộng; có thể tạo Pod dùng privileged SA; nodes/proxy | Giới hạn ngay theo change control |
| Medium | Wildcard resource/verb trong namespace; exec/portforward rộng; group grant lớn | Lập kế hoạch thu hẹp và theo dõi |
| Low/Informational | Read metadata rộng, role chưa có observed use nhưng chưa đủ cửa sổ quan sát | Xác nhận owner/retention, kiểm tra nhu cầu |

Mức độ phải dựa vào **impact, exposure, subject trust, scope và data sensitivity**, không chỉ số lượng rules.

## 12. Dùng kubectl để kiểm tra an toàn

### 12.1. Inventory namespaced RBAC

~~~sh
# Chỉ trong namespace bạn được phép review.
kubectl -n payments get serviceaccounts
kubectl -n payments get roles
kubectl -n payments get rolebindings
kubectl -n payments get rolebindings -o wide
~~~

### 12.2. Inventory cluster-scoped bindings và roles

~~~sh
# Cần quyền đọc cluster-scoped RBAC objects.
kubectl get clusterroles
kubectl get clusterrolebindings
kubectl get clusterrolebindings -o wide
~~~

Không dump toàn bộ objects trên production nếu output chứa metadata nội bộ ngoài scope. Chọn namespace/subject cụ thể; lưu evidence trong kho có access controls.

### 12.3. Đọc đúng roleRef và subject

~~~sh
kubectl -n payments get rolebinding payments-read-config -o yaml
kubectl get clusterrolebinding platform-observer -o yaml
kubectl get clusterrole read-configmaps -o yaml
~~~

Kiểm tra:

- Subject `kind`, `name`, `namespace`.
- `roleRef.kind`, `roleRef.name`, `roleRef.apiGroup`.
- Namespace của RoleBinding.
- Role/ClusterRole `rules`.
- Label selectors/aggregationRule của ClusterRole.
- `resourceNames`, wildcard và subresources.

### 12.4. Kiểm quyền của user/SA cụ thể

Với quyền impersonation đã được phê duyệt:

~~~sh
kubectl auth can-i get configmaps \
  --resource-name=orders-settings \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i list secrets \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i patch deployments.apps \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

Các câu hỏi này không đọc nội dung ConfigMap/Secret và không tạo Pod. Nếu impersonation bị từ chối, ghi `UNKNOWN: reviewer cannot impersonate`; không xin quyền cluster-wide để vượt qua.

### 12.5. Kiểm subresources

~~~sh
kubectl auth can-i get pods/log \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods/exec \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader

kubectl auth can-i create pods/portforward \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

Lệnh minh họa các resource/subresource tuples; API method/verb mapping có thể cần xác nhận theo operation và client. Không thử mở shell, port-forward hay đọc logs thực tế chỉ để chứng minh một permission; `can-i` là đủ cho authorization question.

### 12.6. `--list` hữu ích nhưng không phải chứng nhận đầy đủ

~~~sh
kubectl auth can-i --list \
  -n payments \
  --as=system:serviceaccount:payments:orders-reader
~~~

Đọc kỹ warning/incomplete/evaluation errors. SelfSubjectRulesReview có thể không enumerate được grants từ mọi authorizers; ngoài ra kết quả còn cần đối chiếu group membership, impersonation và effective cluster scope. `--list` không thay targeted checks cho `get secrets`, `create pods`, `bind`, `impersonate` hoặc subresources.

### 12.7. Không dùng `kubectl auth can-i` của chính mình thay cho workload

~~~sh
# Kiểm danh tính kubectl context hiện tại, KHÔNG mặc định là Pod SA.
kubectl auth can-i --list -n payments
~~~

Ghi rõ ai đang chạy lệnh, kubeconfig context, cluster và thời điểm. Nếu reviewer dùng admin kubeconfig, kết quả của reviewer không đại diện workload.

### 12.8. Những lệnh không nên dùng trong review thông thường

~~~text
ANTI-PATTERN:
  kubectl get secrets -A -o yaml
  kubectl get secret <name> -o jsonpath='{.data.token}'
  kubectl create token <privileged-serviceaccount>
  kubectl exec <production-pod> -- cat /var/run/secrets/...
  kubectl auth can-i --as=system:masters ...
~~~

Các lệnh trên có thể đọc hoặc tạo credential, làm lộ dữ liệu hoặc giả lập danh tính siêu quyền. Một permission review có thể thực hiện bằng metadata, manifests, targeted authorization checks và audit evidence; không cần truy cập bí mật thật.

## 13. SubjectAccessReview và kiểm tra quyền bằng API

### 13.1. Ba review APIs thường gặp

| API | Câu hỏi |
| --- | --- |
| `SelfSubjectAccessReview` | Tôi (identity của request hiện tại) có được phép làm hành động này không? |
| `SelfSubjectRulesReview` | Những rules nào có thể liệt kê cho tôi trong namespace? |
| `SubjectAccessReview` | Một subject cụ thể có được phép làm hành động này không? |

`kubectl auth can-i` là giao diện CLI thuận tiện cho targeted authorization checks; `--list` dựa vào rules review. Các review APIs hỏi authorizer của cluster, nhưng caller và quyền sử dụng review APIs khác nhau.

### 13.2. Khi nào dùng SubjectAccessReview?

Một policy service hoặc platform controller có thể cần hỏi quyền của một subject khác. Nó gửi `SubjectAccessReview` với user/groups và resource attributes. API này cần quyền tạo review tương ứng; response cho biết allowed/denied/reason/evaluationError theo API semantics. Không cấp quyền tạo SAR cho mọi app runtime chỉ để họ tự kiểm quyền của mình.

### 13.3. `allowed`, `denied` và `evaluationError`

- `allowed: true`: authorizer cho phép request theo kết quả đánh giá.
- `denied: true`: authorizer từ chối rõ.
- `evaluationError`: có lỗi khi đánh giá; không được coi là deny hay pass đơn giản nếu chưa hiểu API response.
- Nếu cả hai trạng thái allow/deny không được khẳng định, cần xem lý do và các authorizers.

Review tooling nên fail closed cho các thao tác nhạy cảm khi kết quả `UNKNOWN` hoặc evaluation incomplete, nhưng không biến lỗi hạ tầng thành khẳng định “principal chắc chắn không có quyền”.

### 13.4. SelfSubjectRulesReview không phải inventory hoàn chỉnh cho mọi authorizer

Một authorizer có thể đánh giá từng request nhưng không thể liệt kê toàn bộ rules. Trong trường hợp đó `SelfSubjectRulesReview` có thể đánh dấu incomplete. Do vậy, dùng nó như một **gợi ý kiểm kê**, không phải nguồn duy nhất. RBAC objects, IdP groups, external webhook policies và targeted `can-i` checks vẫn cần được kiểm tra.

### 13.5. Impersonation cần governance

`--as` là impersonation thật ở API request, không phải flag vô hại. Chỉ người được cấp quyền phù hợp mới dùng được. Hãy:

- Dùng identity test trong namespace sandbox.
- Giới hạn người được impersonate và scope.
- Ghi audit origin/target.
- Không impersonate `system:masters` hoặc admin principal trong lab.
- Không dùng impersonation để thực hiện hành động phá hoại.

## 14. Đọc audit logs để tìm quyền thừa

### 14.1. Audit logs cho biết observed behavior

Kubernetes audit logs có thể giúp xác định:

- User/ServiceAccount username và groups.
- Verb, API group, resource/subresource, namespace và object name.
- Request URI, source IP, user agent và timestamp.
- Stage/result/status code theo audit policy.
- Request/response metadata hoặc body tùy audit level.

Không phải mọi cluster đều bật audit ở mức giống nhau. Audit policy có thể chỉ ghi `Metadata`, `Request` hoặc `RequestResponse`; không giả định có đầy đủ body. Tránh ghi Secrets hoặc raw credentials vào audit storage.

### 14.2. Tìm quyền thừa từ log

Ví dụ workload chỉ cần đọc ConfigMap nhưng audit trong 30 ngày cho thấy:

- `get configmaps` thường xuyên: có observed need.
- `list secrets` chưa từng xuất hiện: có thể là grant thừa, nhưng cần xác nhận code paths/failover.
- `create pods` không có use case: high-risk grant cần điều tra.
- `patch deployments` xuất hiện từ SA runtime: cần xác minh controller design.

**Không observed ≠ không required.** Dùng application code, release history, scheduled job windows, disaster recovery exercises và owner confirmation để quyết định.

### 14.3. Phát hiện bất thường

Các patterns đáng xem xét:

- SA gọi API resources chưa từng được workload dùng.
- `list`/`watch` toàn bộ Secrets/Pods/ConfigMaps khi chỉ cần `get` một object.
- API calls từ source IP/node/region bất thường.
- Pod SA bắt đầu `create pods`, `patch rolebindings` hoặc `impersonate`.
- RoleBinding/ClusterRoleBinding thay đổi ngoài GitOps deployment window.
- Một SA có nhiều API calls sau khi image digest thay đổi.
- Một token/SA được dùng từ nhiều workloads hoặc nguồn không dự kiến.

Kết hợp audit với Pod UID, image digest, namespace, node, deployment revision và incident timeline.

### 14.4. Audit policy có trade-off

Audit level quá thấp có thể bỏ sót evidence; `RequestResponse` cho tất cả requests có thể làm tăng storage, chi phí và rủi ro lộ data. Thiết kế policy theo sensitivity:

- Metadata cho inventory/attribution thông thường.
- Request/response body chỉ cho use cases được đánh giá và redact phù hợp.
- Exclude/omit các endpoints/objects nhạy cảm theo policy có căn cứ, nhưng không làm mất security events cần thiết.
- Bảo vệ audit backend bằng IAM/RBAC, encryption, retention và immutability.

## 15. Ma trận quyền hiệu lực: required, granted, observed

### 15.1. Một ma trận review có ích

| Subject | Namespace | Resource/action | Required | Granted | Observed | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| orders-reader | payments | get configmaps/orders-settings | Yes | Yes | Yes | Keep |
| orders-reader | payments | list secrets | No | Yes | No | Remove after owner confirmation |
| orders-reader | payments | create pods | No | Yes via edit | No | High priority removal |
| orders-reader | cluster | nodes/proxy | No | No | No | No grant |
| payments-operator | payments | patch deployments | Yes | Yes | Yes | Keep with audit |

`Required` được xác nhận từ application owner/design, `Granted` từ effective authorization, `Observed` từ audit/telemetry trong một cửa sổ đủ rộng. Decision có thể là keep, narrow, remove, exception hoặc unknown.

### 15.2. Đánh giá mức độ quyền thừa

Không chỉ đếm verbs. Hãy xét:

- Data sensitivity: Secrets, customer data, keys, control-plane config.
- Scope: một object, một namespace hay toàn cluster.
- Mutability: read, write, delete, execute, impersonate, issue credentials.
- Reachability: Pod có network path/API endpoint và credential không?
- Indirect paths: tạo Pod, exec, mount volumes, workload updates.
- Exposure: public app, internal-only service, untrusted CI, multi-tenant.
- Duration: static/legacy token, short-lived token, group membership.
- Detection/revocation: audit coverage, alerts, response time.

Một quyền `get` ConfigMap cluster-wide có thể ít nguy hiểm hơn `create pods` trong namespace chứa privileged SA; mức độ phải dựa vào tác động thực.

### 15.3. Xử lý quyền chưa rõ nhu cầu

Nếu một grant chưa thấy sử dụng:

1. Gắn `UNKNOWN` thay vì xóa ngay.
2. Xác định owner và chức năng liên quan.
3. Mở rộng quan sát qua batch/failover/release cycles.
4. Kiểm code/client API calls và runbooks.
5. Thử thu hẹp ở sandbox/canary.
6. Giữ rollback plan và theo dõi 401/403/SLO.
7. Chỉ remove sau approval và evidence.

## 16. Phát hiện và quản trị drift

### 16.1. Những thay đổi cần theo dõi

- Role/ClusterRole `rules`, labels và `aggregationRule`.
- RoleBinding/ClusterRoleBinding `subjects`, `roleRef`, namespace.
- ServiceAccount/Pod `serviceAccountName` và automount.
- Deployments/Jobs/StatefulSets/DaemonSets Pod templates.
- Namespace labels, OIDC group mappings và external identity provider changes.
- Admission policy, webhook configuration và exemptions.
- Cloud workload identity annotations/trust policies.
- API server authorizer modes/configuration.

### 16.2. Desired state và actual state

GitOps repo có thể mô tả Role hẹp nhưng cluster còn binding do thao tác thủ công hoặc controller cũ. Ngược lại, controller có thể aggregate rules vào ClusterRole sau khi một custom role được tạo. Cần so:

1. Git/desired manifests.
2. API objects thực tế sau admission/controllers.
3. Effective `can-i` results cho những actions nhạy cảm.
4. Audit events ghi ai thay đổi và thời điểm.
5. IdP/cloud identity mappings ngoài Kubernetes API.

### 16.3. Policy-as-code kiểm những gì?

CI/admission có thể flag:

- `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`.
- `cluster-admin` binding cho app ServiceAccounts.
- `system:serviceaccounts`/`system:authenticated` groups được bind quyền nhạy cảm.
- `get/list/watch secrets` không có exception/owner.
- `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, CSR approval.
- `nodes/proxy`, `pods/exec`, `pods/portforward`.
- Pod creators có thể chọn privileged SA hoặc mount sensitive Secrets.
- ClusterRole aggregation labels được thêm ngoài policy.
- Built-in/system roles bị thay đổi thủ công.

Linter manifest không tự biết IdP groups, webhook authorizers, actual cluster bindings hoặc cloud IAM. Cần runtime reconciliation và access review.

### 16.4. Pseudocode rà quyền

~~~text
for each workload:
  resolve actual serviceAccountName and namespace
  resolve authenticated username and groups
  gather all RoleBindings and ClusterRoleBindings matching subject/groups
  resolve each roleRef to Role/ClusterRole rules
  include ClusterRole aggregation and selected labels
  include external authorizer / IdP / cloud trust context

  for each required API operation:
    evaluate identity + verb + apiGroup + resource/subresource
      + namespace + name/nonResourceURL
    compare can-i / authorization review result
    compare with application required behavior and audit observations

  enumerate escalation paths:
    pod/workload create or patch, exec, secrets, bind, escalate,
    impersonate, token request, CSR, nodes/proxy

  mark every grant:
    REQUIRED / EXCESS / EXCEPTION / UNKNOWN
  require owner + expiry for every exception
  emit findings with evidence and remediation proposal
~~~

### 16.5. Không tự động xóa mọi wildcard hoặc built-in bindings

Một controller hệ thống có thể thực sự cần quyền rộng. Việc xóa binding không hiểu rõ có thể làm cluster/network/storage controllers ngừng hoạt động. Policy nên có phase:

1. Audit/report.
2. Owner review.
3. Warning và remediation window.
4. Enforce cho workload categories có baseline rõ.
5. Exception có scope, owner, expiry và monitoring.

## 17. Incident response khi phát hiện quyền hiệu lực quá rộng

### 17.1. Dấu hiệu kích hoạt

- Workload SA có `cluster-admin` hoặc wildcard grants ngoài thiết kế.
- Actor không tin cậy có thể tạo Pod dùng privileged ServiceAccount.
- App runtime SA đọc/list Secrets hoặc patch RoleBindings bất thường.
- Quyền `bind`, `escalate`, `impersonate`, `nodes/proxy` xuất hiện cho principal không được duyệt.
- ClusterRole aggregation labels thay đổi và làm role rộng hơn.
- Audit cho thấy token/SA gọi API từ Pod/image/source không mong đợi.
- Cloud workload identity principal có IAM permissions lớn hơn use case.

### 17.2. Giai đoạn 1 — Xác minh và giữ evidence

1. Ghi cluster, namespace, username/groups, Pod UID, SA, image digest và thời điểm.
2. Snapshot các Role/ClusterRole/Bindings liên quan qua kênh audit có kiểm soát.
3. Xác định request tuples thực tế và allowed/denied outcomes.
4. Kiểm group membership từ IdP, external authorizer và cloud trust policies.
5. Kiểm ai có thể create/patch workload hoặc chọn SA đặc quyền.
6. Correlate audit events với releases, runtime alerts và source IP.
7. Bảo vệ evidence; không in raw tokens hoặc đọc Secret values nếu không cần cho incident scope.

### 17.3. Giai đoạn 2 — Giảm quyền có kiểm soát

| Phát hiện | Containment có thể cân nhắc |
| --- | --- |
| App SA bind `cluster-admin` | Gỡ grant quá rộng theo change/incident approval, cấp Role tối thiểu nếu cần |
| Group grant quá rộng | Thu hẹp IdP group/binding, xác nhận users còn lại |
| `create pods` cho untrusted tenant | Tạm giới hạn workload creation, enforce allowed SA/admission |
| `pods/exec`/portforward quá rộng | Hạn chế break-glass grants, kiểm session/audit |
| `bind`/`escalate`/`impersonate` | Gỡ quyền trái policy, kiểm Role/Binding changes đã xảy ra |
| `get/list secrets` | Thu hẹp access; rotate credentials đã bị truy cập nếu có evidence |
| Cloud role quá rộng | Thu hẹp IAM trust/actions, revoke downstream sessions nếu phù hợp |
| Aggregation label drift | Xác định contributor ClusterRole, rollback label/rules theo owner |

Không gỡ hàng loạt system roles hoặc built-in bindings. Nếu cần thay đổi production, xác định controllers phụ thuộc quyền đó, canary/rollback và người phê duyệt.

### 17.4. Giai đoạn 3 — Xác định quyền đã bị sử dụng hay chưa

- Audit records: API action, object, status code, identity, source.
- Secrets/data: credential nào có thể đã bị đọc, rotate/revoke theo impact.
- Workloads: Pod/Job mới, image changes, command/volume/SA changes.
- RBAC: RoleBinding/ClusterRoleBinding modifications, aggregation label changes.
- Identity: impersonation, token requests, CSR approvals.
- Node: kubelet/node proxy, privileged Pod, hostPath/runtime socket.
- Cloud: IAM role assumptions, token exchanges, data access.

Phân biệt **excess grant tồn tại**, **actor có thể sử dụng**, **request đã thử**, **request thành công** và **tài sản đã bị truy cập**.

### 17.5. Giai đoạn 4 — Khôi phục và phòng ngừa tái diễn

1. Xây Role/Binding tối thiểu dựa trên required operations.
2. Chuyển workload dùng ServiceAccount riêng, chặn auto-mount nếu không cần.
3. Hạn chế Pod creator chọn privileged SA qua admission/namespace controls.
4. Bảo vệ RBAC mutation và aggregation labels bằng GitOps/approvals.
5. Bổ sung targeted `can-i` tests và CI policy checks.
6. Bật audit/alerts cho high-risk verbs và resource changes.
7. Kiểm image provenance, RCE root cause, secrets và downstream cloud identity.
8. Canary rollout, kiểm positive/negative permissions và application SLO.

### 17.6. Điều kiện đóng incident

Đóng khi đã xác định source grant, scope, actual use, data impact; quyền thừa được thu hẹp; các action hợp lệ vẫn hoạt động; action cấm bị deny; audit/alerts có coverage; owner/expiry của exception được ghi và RCA có corrective actions. Nếu thiếu audit evidence, ghi rõ khoảng trống thay vì khẳng định “không bị lạm dụng”.

## 18. Lab A — Inventory RBAC trong namespace sandbox

### 18.1. Mục tiêu và phạm vi

Học viên lập bản đồ một ServiceAccount và mọi grants có thể thấy trong namespace sandbox `rbac-lab`. Lab chỉ đọc API objects. Không tạo/sửa RoleBinding, không đọc Secret data, không gọi `exec` và không impersonate identity ngoài scope.

### 18.2. Lệnh inventory

~~~sh
# Namespace sandbox được cấp quyền đọc.
kubectl -n rbac-lab get serviceaccounts
kubectl -n rbac-lab get roles
kubectl -n rbac-lab get rolebindings
kubectl -n rbac-lab get rolebindings -o yaml

# Cluster-level RBAC inventory chỉ khi được cấp quyền đọc.
kubectl get clusterroles
kubectl get clusterrolebindings
~~~

### 18.3. Bảng làm việc

Với mỗi RoleBinding, điền:

| Binding | Subject kind/name/namespace | RoleRef kind/name | Binding namespace |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

Sau đó resolve rules của từng Role/ClusterRole:

| Subject | API group | Resource/subresource | Verbs | Names | Scope |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

Nếu không có quyền đọc cluster-wide bindings, đánh dấu phần đó `UNKNOWN`; không suy từ RoleBinding trong namespace rằng SA không có ClusterRoleBinding.

### 18.4. Câu hỏi

1. SA có bao nhiêu bindings trực tiếp?
2. Có group grants nào bao gồm SA không?
3. RoleBinding có tham chiếu ClusterRole không?
4. Có wildcard, Secret read, workload create/patch hoặc subresources nhạy cảm không?
5. Có aggregated ClusterRole nào đóng góp rules không?
6. Đã kiểm group membership/authorizers ngoài RBAC chưa?

### 18.5. Điều kiện PASS

Bảng inventory chỉ rõ các nguồn grants đã kiểm và những phần chưa có quyền đọc. Không cần truy cập token hoặc Secret contents. PASS không đồng nghĩa review toàn cluster nếu scope chỉ là namespace.

## 19. Lab B — Kiểm quyền cụ thể bằng kubectl auth can-i

### 19.1. Mục tiêu

Cho ServiceAccount `orders-reader`, người học xác minh một quyền được phép và các quyền nhạy cảm bị từ chối, không tạo/đọc dữ liệu thật. Lab cần namespace `rbac-lab`, ServiceAccount `orders-reader` và Role/RoleBinding do giảng viên/platform cung cấp sẵn.

### 19.2. Ma trận hành động

| Request | Kỳ vọng theo thiết kế |
| --- | --- |
| `get configmaps/orders-settings` trong `rbac-lab` | Allow |
| `get configmaps/other-settings` trong `rbac-lab` | Deny |
| `list secrets` trong `rbac-lab` | Deny |
| `create pods` trong `rbac-lab` | Deny |
| `patch deployments.apps` trong `rbac-lab` | Deny |
| `get nodes` ở cluster scope | Deny |

Kết quả dự kiến chỉ đúng nếu không có grants khác và authorizer behavior phù hợp.

### 19.3. Kiểm bằng can-i

~~~sh
kubectl auth can-i get configmaps \
  --resource-name=orders-settings \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i get configmaps \
  --resource-name=other-settings \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i list secrets \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader

kubectl auth can-i create pods \
  -n rbac-lab \
  --as=system:serviceaccount:rbac-lab:orders-reader
~~~

Nếu `--as` bị từ chối, không xin thêm impersonation rights ngoài lab. Hãy nhờ reviewer được cấp quyền chạy hoặc chuyển sang manifest analysis và ghi test runtime là `UNKNOWN`.

### 19.4. Đọc kết quả đúng

- `yes`: authorizer cho phép tuple được hỏi tại thời điểm test.
- `no`: request không được cho phép theo kết quả authorization review.
- Lỗi impersonation: reviewer không có quyền kiểm dưới identity đó; chưa có kết luận về SA.
- Lỗi API/timeout/evaluation: `UNKNOWN`, cần retry theo quy trình và kiểm authorizer.

### 19.5. Điều kiện PASS

Có positive test và negative tests cho đúng namespace/resource/verb, ghi rõ cluster/context/reviewer và thời điểm. Không lấy Secret data, không thực hiện action thật chỉ để chứng minh `can-i` đã nói yes.

## 20. Lab C — Tabletop: phát hiện đường leo thang qua workload creation

### 20.1. Bối cảnh giả định

Namespace `team-a` có:

- ServiceAccount `report-viewer` được bind Role đọc ConfigMap.
- ServiceAccount `release-operator` được cấp quyền cập nhật Deployments và đọc một số Secrets theo nhiệm vụ platform.
- Developer group có `create pods` và `patch deployments` trong namespace.
- Pod Security Admission đang ở chế độ `warn` thay vì `enforce` cho namespace này.

Không có lệnh khai thác trong lab; đây là sơ đồ quyền để phân tích.

### 20.2. Nhiệm vụ

1. Developer không có `get secrets`; có thể vẫn có đường đọc Secret không?
2. Developer có thể tạo Pod với `serviceAccountName: release-operator` không?
3. Có thể patch Deployment dùng `release-operator` để thay image/command không?
4. Admission ở chế độ warn có ngăn Pod cấu hình nguy hiểm không?
5. Những evidence nào cần xem để xác nhận đường này?
6. Kiểm soát nào cần áp dụng ở RBAC, admission và namespace?

### 20.3. Hướng phân tích

Quyền create Pod/patch Deployment có thể cho phép sử dụng ServiceAccount hoặc sửa code chạy dưới SA nếu không có policy hạn chế. `get secrets=no` không đủ chứng minh Secret không thể bị mount vào workload. `warn` chỉ cảnh báo, không phải enforce. Cần kiểm Pod template, allowed SA policy, Secret volume references, workload controllers, namespace trust boundary và audit.

### 20.4. Phương án khắc phục

- Tách platform operator vào namespace riêng, không chia sẻ SA quyền cao với tenant.
- Hạn chế ai có thể patch Deployments/Jobs và ai có thể chọn ServiceAccount.
- Enforce Pod Security và admission policy cho SA/Secret references.
- Dùng Role tối thiểu cho `report-viewer`; bỏ quyền workload mutation không cần.
- Bảo vệ CI/CD pipeline, image digests và approval của release operator.
- Theo dõi RoleBinding, Deployment template và Pod creation events.

### 20.5. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Phát hiện quyền gián tiếp qua Pod/workload creation | 3 |
| Phân biệt warn với enforce | 2 |
| Nêu được evidence và phạm vi | 2 |
| Đề xuất controls ở RBAC/admission/namespace | 3 |
| **Tổng** | **10** |

## 21. Lab D — Review thay đổi RBAC và audit trail

### 21.1. Bối cảnh

GitOps PR thay đổi RoleBinding của `orders-reader` từ `read-configmaps` sang ClusterRole `edit` trong namespace `payments`. Đồng thời audit log ghi nhận một thay đổi trực tiếp trên cluster ngoài pipeline.

### 21.2. Nhiệm vụ review PR

- So sánh `roleRef.kind`, `roleRef.name` và subjects trước/sau.
- Resolve rules của ClusterRole `edit` trong cluster version hiện tại.
- Kiểm RoleBinding namespace scope; không nhầm với ClusterRoleBinding.
- Kiểm các binding khác và group grants của `orders-reader`.
- Xác định app có cần đọc Secrets, sửa workloads hoặc tạo Pods không.
- Kiểm audit event: người thay đổi, thời gian, source, object UID và response.
- Kiểm drift: actual cluster object khác Git desired state ở đâu?

### 21.3. Decision template

~~~text
RBAC CHANGE REVIEW
Subject:
Old binding and role:
New binding and role:
Binding namespace:
New verbs/resources/subresources:
Secrets/workload mutation rights:
Other effective grants:
Observed workload requirements:
Audit actor and change source:
Admission/namespace guardrails:
Decision: APPROVE / REJECT / NEEDS_CHANGES / UNKNOWN
Owner and expiry:
Rollback:
~~~

### 21.4. PASS

Reviewer chỉ ra được thay đổi quyền thực tế, nguồn grant ngoài PR và audit attribution. Không áp PR vào production trong bài lab. Nếu cluster objects không thể đọc, ghi unknown và chỉ định owner.

## 22. Các ngộ nhận thường gặp khi review quyền Kubernetes

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một Role hẹp nghĩa ServiceAccount chỉ có quyền hẹp.” | Grants từ tất cả bindings/groups/authorizers có thể cộng dồn. |
| “RBAC có deny rule để chặn grant khác.” | RBAC chủ yếu là allow; phải gỡ grant nguồn để giảm quyền. |
| “Tên Role `view`/`edit`/`admin` nói chính xác nó cho phép gì.” | Đọc rules thực tế theo version và aggregation. |
| “RoleBinding tham chiếu ClusterRole luôn cấp cluster-wide.” | RoleBinding vẫn giới hạn namespaced resources trong namespace của binding. |
| “ClusterRole chỉ dành cho cluster-scoped resources.” | ClusterRole cũng có thể định nghĩa quyền namespaced để bind qua RoleBinding. |
| “`get pods` đồng nghĩa `pods/exec`.” | Subresources cần rules riêng. |
| “`get` và `list` đều chỉ là đọc.” | List/watch có thể lộ toàn bộ collection và thay đổi liên tục. |
| “`resourceNames` giới hạn cả create.” | Create thường không thể bị giới hạn theo tên theo cách đó; semantics từng verb khác nhau. |
| “`system:serviceaccounts` chỉ là một SA.” | Đây là group bao gồm nhiều ServiceAccounts. |
| “`system:authenticated` là nhóm an toàn để bind quyền nhạy cảm.” | Nó có thể bao gồm nhiều authenticated identities. |
| “`system:masters` chỉ là group bình thường.” | Đây là group đặc quyền rất cao; bảo vệ như break-glass. |
| “`kubectl auth can-i --list` liệt kê mọi quyền từ mọi authorizer.” | SelfSubjectRulesReview có thể incomplete hoặc không enumerate được external grants. |
| “Không có output nghĩa chắc chắn không có quyền.” | Cần xem evaluation errors, authorizer support và external policy. |
| “`can-i` của admin nói được quyền của Pod.” | Không; phải kiểm đúng identity hoặc impersonate có phê duyệt. |
| “Impersonation chỉ là mô phỏng cục bộ.” | Đây là request API thực dưới identity khác và cần RBAC permission. |
| “Pod Security Admission thay RBAC.” | Admission kiểm object policy; RBAC vẫn cấp capability tạo/sửa object. |
| “Không có `get secrets` nghĩa không thể mount Secret.” | Pod creation/workload mutation có thể mở đường gián tiếp. |
| “`create pods` là quyền thấp vì chỉ tạo object.” | Có thể chọn SA, Secret, volumes và runtime context nếu policy cho phép. |
| “Patch Deployment chỉ thay metadata.” | Có thể thay image/command/SA/volumes và code chạy. |
| “`edit` an toàn cho app vì không quản lý ClusterRoles.” | Có thể truy cập Secrets và chạy Pods dưới SA trong namespace. |
| “`view` không lộ dữ liệu nhạy cảm.” | Metadata/ConfigMaps/Pod specs có thể nhạy cảm. |
| “ClusterRoleBinding và RoleBinding giống scope.” | ClusterRoleBinding có phạm vi cluster; RoleBinding chỉ namespace của binding. |
| “Built-in `system:` roles có thể chỉnh tùy ý.” | Auto-reconciliation có thể khôi phục và việc sửa có thể phá control plane. |
| “ClusterRole aggregation chỉ là metadata.” | Labels có thể làm rules được cộng vào role đã bind. |
| “Wildcard chỉ ảnh hưởng API hiện có.” | Có thể mở quyền cho CRDs/API groups được thêm trong tương lai. |
| “Webhook authorizer không liên quan nếu RBAC YAML hẹp.” | Authorization chain có thể có authorizers khác; cần kiểm API server config. |
| “Admission policy enforce đồng nghĩa RBAC grant biến mất.” | Admission từ chối object; RBAC grant vẫn tồn tại. |
| “Audit không thấy action nghĩa subject không có quyền.” | Chỉ nói chưa quan sát thấy trong cửa sổ và coverage đó. |
| “Xóa RoleBinding ngay luôn an toàn.” | Controller/workloads có thể phụ thuộc; cần owner, canary và rollback. |
| “Quyền `bind`/`escalate` giống quyền update thông thường.” | Đây là verbs nhạy cảm cho privilege escalation trong RBAC. |
| “`impersonate` chỉ dùng cho debug.” | Có thể cho phép dùng quyền của principal khác. |
| “`serviceaccounts/token` chỉ đọc SA metadata.” | Đây là quyền yêu cầu phát hành token. |
| “CSR approval chỉ là thao tác certificate bình thường.” | Có thể cấp identity/certificate mới; signer/usages phải được kiểm. |
| “Namespace là tenant boundary tuyệt đối.” | Pod creation, hostPath, privileged workloads và cross-namespace grants có thể phá boundary. |
| “Nếu workload không cần API token thì RBAC không cần review.” | Pod creator và other identities vẫn có thể chọn SA hoặc sử dụng grants gián tiếp. |
| “Cloud IAM và Kubernetes RBAC là cùng một hệ quyền.” | Federation có trust mapping, IAM policies và credential lifecycle riêng. |
| “Một lần `can-i no` chứng minh không có đường leo thang.” | Chỉ kiểm một tuple; cần kiểm Pod creation, group grants, other bindings và external policies. |
| “Một permission count nhỏ nghĩa blast radius nhỏ.” | Một quyền `create pods` có thể nguy hiểm hơn nhiều quyền đọc metadata. |
| “Không cần review lại khi chỉ thêm CRD.” | Wildcard/aggregation có thể làm effective permissions mở rộng. |

## 23. Câu hỏi ôn tập và gợi ý trả lời

**1. Quyền hiệu lực là gì?**  
Là quyết định authorization cho một identity và request tuple cụ thể sau khi xét grants, scope và authorizer chain liên quan.

**2. Vì sao một Role hẹp không chứng minh SA có quyền hẹp?**  
SA có thể được cấp thêm quyền qua RoleBindings, ClusterRoleBindings, groups, aggregated roles hoặc authorizers khác.

**3. Authentication khác authorization thế nào?**  
Authentication xác định caller; authorization quyết định caller được phép thực hiện hành động nào.

**4. Admission khác authorization thế nào?**  
Authorization cho phép/từ chối request; admission validate/mutate object requests trong scope của nó.

**5. RBAC grants có cộng dồn không?**  
Có. Không có deny rule RBAC để một grant hẹp ghi đè grant rộng.

**6. RoleBinding tham chiếu ClusterRole có cấp cluster-wide không?**  
Không; nó cấp quyền namespaced trong namespace của RoleBinding cho các namespaced resources theo rules.

**7. ClusterRoleBinding khác gì?**  
Nó cấp ClusterRole grants theo scope cluster, có thể ảnh hưởng resources trong nhiều namespaces và cluster-scoped resources.

**8. `get`, `list`, `watch` khác nhau ra sao?**  
Get đọc một object; list đọc collection; watch theo dõi changes. List/watch thường có phạm vi dữ liệu lớn hơn.

**9. `pods/exec` có phải tự động có khi `get pods`?**  
Không. Subresource cần rule riêng với verb phù hợp.

**10. `resourceNames` có thể giới hạn mọi create operations không?**  
Không. Create thường không thể được giới hạn theo resource name trong authorization theo cách của get/update/delete.

**11. Vì sao wildcard nguy hiểm?**  
Nó mở nhiều resources/verbs/API groups và có thể tự mở rộng khi CRDs mới xuất hiện.

**12. `edit` có thể tạo đường truy cập Secret gián tiếp không?**  
Có, thông qua quyền quản lý workload và tạo Pods dùng ServiceAccounts/mounts trong namespace theo policy.

**13. `view` có nghĩa không thể lộ dữ liệu nhạy cảm?**  
Không. Metadata, Pod specs và ConfigMaps có thể chứa thông tin nhạy cảm.

**14. `system:serviceaccounts` là gì?**  
Group bao gồm các ServiceAccounts trong cluster; binding cho group này có thể ảnh hưởng rất rộng.

**15. `system:masters` cần xử lý thế nào?**  
Bảo vệ như break-glass superuser group, không bind cho app hoặc user thông thường.

**16. `kubectl auth can-i` làm gì?**  
Gửi SelfSubjectAccessReview để hỏi authorizer về một hành động cụ thể của identity request hiện tại hoặc identity được impersonate.

**17. `kubectl auth can-i --list` có đủ để audit?**  
Không; SelfSubjectRulesReview có thể incomplete và không enumerate được mọi authorizer.

**18. `--as` có yêu cầu quyền không?**  
Có. Caller cần impersonation permission; lỗi impersonation không chứng minh target identity không có quyền.

**19. SubjectAccessReview dùng khi nào?**  
Khi service/administrator cần hỏi authorization của một subject cụ thể; caller cần quyền tạo review và bảo vệ response.

**20. `create pods` có thể làm gì ngoài tạo object?**  
Có thể cho phép chọn SA, mount Secret/volume và chạy code dưới trust context khác nếu admission không hạn chế.

**21. Vì sao patch Deployment nhạy cảm?**  
Có thể thay image/command/SA/volumes, tức thay code và danh tính thực thi.

**22. `bind` là gì?**  
Verb đặc biệt cho phép bind Role/ClusterRole trong trường hợp caller không có quyền bind theo kiểm tra chống escalation.

**23. `escalate` là gì?**  
Cho phép tạo/cập nhật Role/ClusterRole có permissions vượt quyền caller, theo RBAC escalation safeguards.

**24. `impersonate` nguy hiểm ở đâu?**  
Cho phép request chạy dưới identity user/group/SA khác; cần scope và audit origin/target.

**25. `serviceaccounts/token` đại diện quyền gì?**  
Quyền yêu cầu TokenRequest token cho ServiceAccount, là credential issuance capability.

**26. Tại sao CSR approval nhạy cảm?**  
Có thể cấp certificate identity; phải kiểm signerName, usages và policy của approver.

**27. ClusterRole aggregation là gì?**  
Controller chọn ClusterRoles theo labels và tổng hợp rules vào role đích.

**28. Vì sao ClusterRole label có thể làm quyền thay đổi?**  
Label có thể làm role được chọn vào aggregation, thêm rules cho subjects đã bind role đích.

**29. Tại sao không chỉnh built-in `system:` roles?**  
Chúng có thể auto-reconcile; sửa trực tiếp có thể bị khôi phục hoặc phá control-plane functions.

**30. Node authorizer dùng cho ai?**  
Kubelet/node identities, không phải application Pod.

**31. `nodes/proxy` có rủi ro gì?**  
Có thể mở đường tới kubelet/node APIs; không cấp cho app thông thường.

**32. Audit logs cho biết điều gì?**  
Observed API activity: identity, verb, resource, namespace, object, source, time và result theo audit policy.

**33. Không thấy một quyền được dùng có đủ để xóa?**  
Không. Cần xem code paths, batch/failover windows, owner confirmation và test canary.

**34. Vì sao kiểm IdP group membership?**  
Group grants có thể cấp quyền mà không thay đổi Kubernetes RoleBindings.

**35. Admission warn khác enforce thế nào?**  
Warn chỉ cảnh báo; enforce có thể từ chối object. Cần kiểm actual mode/exemptions.

**36. Một Pod không mount SA token có thể dùng privileged SA theo cách khác không?**  
Actor có quyền tạo Pod khác chọn SA đó có thể tạo workload mới; phải kiểm workload creation/admission.

**37. Quyền cloud IAM có được tính trong Kubernetes RBAC không?**  
Không. Workload identity federation và cloud IAM policy là trust/authorization layers riêng.

**38. Khi có quyền thừa, cách sửa đúng là gì?**  
Xác định source binding/group/authorizer rồi gỡ/thu hẹp grant đó; không tạo deny Role.

**39. Khi nào một review nên trả UNKNOWN?**  
Khi thiếu quyền đọc cluster bindings, IdP groups, external authorizer, audit coverage hoặc impersonation permission để kiểm target identity.

**40. Tiêu chí đóng finding là gì?**  
Effective rights đã thu hẹp, positive/negative checks đúng, workload vẫn hoạt động, audit/owner/exception/monitoring có bằng chứng.

## 24. Checklist production: review quyền hiệu lực

### 24.1. Identity và scope

- [ ] Đã xác định cluster, namespace, workload, owner, image digest và ServiceAccount thực.
- [ ] Đã xác định username/groups từ authenticator, không suy chỉ từ SA name.
- [ ] Đã kiểm IdP group membership, group mapping và `system:` groups liên quan.
- [ ] Đã inventory mọi RoleBindings/ClusterRoleBindings khớp subject hoặc groups.
- [ ] Đã resolve Role/ClusterRole rules và `roleRef` thực tế.
- [ ] Đã kiểm binding namespace, cluster scope và cross-namespace grants.
- [ ] Đã kiểm ClusterRole `aggregationRule`, labels và contributor roles.
- [ ] Đã kiểm built-in roles theo version; không chỉ dựa tên `view`/`edit`/`admin`.
- [ ] Đã kiểm `system:masters` và system role exceptions theo break-glass policy.
- [ ] Đã xem external authorizers/ABAC/webhook và authorization chain.

### 24.2. Rules và hành động nhạy cảm

- [ ] Không có wildcard `*` không cần thiết trong apiGroups/resources/verbs/nonResourceURLs.
- [ ] `get`, `list`, `watch` được tách đúng theo dữ liệu và API behavior.
- [ ] Subresources `pods/log`, `pods/exec`, `pods/attach`, `pods/portforward`, `nodes/proxy` được review.
- [ ] `resourceNames` được dùng đúng và không bị hiểu nhầm với create/list/watch semantics.
- [ ] `get/list/watch secrets` chỉ cấp khi có business need và data classification phù hợp.
- [ ] `create pods`, patch/update workload controllers được coi là khả năng thực thi code.
- [ ] `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, CSR approval được hạn chế.
- [ ] Không có workload ServiceAccount được bind `cluster-admin` ngoài exception có kiểm soát.
- [ ] Quyền tạo Role/RoleBinding và ClusterRole/ClusterRoleBinding được bảo vệ.
- [ ] Không sửa built-in `system:` roles trực tiếp.

### 24.3. Escalation và guardrails

- [ ] Đã kiểm actor nào có thể tạo/sửa Pod, Deployment, Job, CronJob, StatefulSet, DaemonSet.
- [ ] Đã kiểm khả năng chọn ServiceAccount khác và mount Secrets/volumes.
- [ ] Pod Security Admission đang ở mode dự kiến; warn/audit không bị nhầm với enforce.
- [ ] Admission policies kiểm privileged/hostPath/host namespaces và allowed ServiceAccounts.
- [ ] Namespace/tenant boundaries được kết hợp NetworkPolicy, quotas, storage và node isolation.
- [ ] Runtime SA không được quyền exec/portforward rộng không cần thiết.
- [ ] Cloud workload identity annotations/trust/IAM grants được review riêng.
- [ ] Registry pull/push credentials không bị nhầm với Kubernetes API permissions.

### 24.4. Validation và audit

- [ ] `kubectl auth can-i` được chạy cho đúng identity và request tuple, có quyền impersonate hợp lệ nếu cần.
- [ ] `--list`/SelfSubjectRulesReview incomplete/evaluationError đã được xem.
- [ ] Có positive test cho hành động được phép và negative test cho hành động cấm.
- [ ] Reviewer không đọc Secret values hoặc raw token trong permission audit.
- [ ] Audit policy ghi đủ metadata để correlate identity/action/source/time.
- [ ] Log/traces redacted credentials và có retention/access control.
- [ ] Desired Git state so với actual cluster objects đã được đối chiếu.
- [ ] IdP/cloud mappings và webhook authorizer policies có owner/evidence.
- [ ] Drift alerts cho Role/Binding/labels/Pod templates/SA changes đã bật.
- [ ] Không kết luận PASS khi phần quyền chưa kiểm được; UNKNOWN có owner/deadline.

### 24.5. Remediation và governance

- [ ] Mọi grant có owner và purpose; exception có expiry.
- [ ] Quyền thừa được thu hẹp tại đúng nguồn binding/group/authorizer.
- [ ] Canary/rollback plan được duyệt trước thay đổi production.
- [ ] Workload SLO và controller functionality được kiểm sau khi thu hẹp.
- [ ] RBAC tests được thêm vào CI/policy-as-code.
- [ ] Review định kỳ và trigger review khi thêm CRD/operator/API group.
- [ ] Incident runbook bao gồm RBAC reduction, Pod creator containment và downstream cloud identity.
- [ ] RCA ghi quyền nào đã được cấp, ai cấp, ai dùng và evidence còn thiếu.

### 24.6. Mẫu phiếu review

~~~text
EFFECTIVE PERMISSION REVIEW
Review ID / UTC timestamp:
Cluster / version / API server authorizer modes:
Namespace / workload / owner / image digest:

IDENTITY
  Pod serviceAccountName:
  Authenticated username:
  Groups / IdP source:
  Identity evidence:

GRANTS
  Matching RoleBindings:
  Matching ClusterRoleBindings:
  Referenced Roles/ClusterRoles:
  Aggregated roles and labels:
  Group grants:
  External authorizers / webhook policies:

REQUEST SURFACE
  API groups:
  Resources/subresources:
  Verbs:
  Namespace/object names:
  Non-resource URLs:
  Sensitive actions:

INDIRECT ESCALATION
  create/patch workload permissions:
  Secret mount paths:
  ServiceAccount selection:
  pods/exec / portforward:
  bind / escalate / impersonate:
  token request / CSR / nodes/proxy:
  cloud workload identity:

VALIDATION
  can-i positive tests:
  can-i negative tests:
  impersonation authorized?:
  SelfSubjectRulesReview incomplete?:
  Audit evidence and time window:
  Desired vs actual drift:

ASSESSMENT
  Required grants:
  Excess grants:
  Exceptions and expiry:
  Unknowns and owners:
  PASS / FAIL / UNKNOWN:

REMEDIATION
  Change / owner / approver:
  Canary and rollback:
  Re-test / SLO evidence:
  Next review date:
~~~

Không ghi token, Secret values hoặc dữ liệu người dùng trong phiếu. Dùng evidence references trong kho được phân quyền.

### 24.7. Kết quả review phải có phạm vi

- **PASS:** danh tính, grants, scope và authorizer chain đã được kiểm đủ cho phạm vi; positive/negative checks đúng; exception có owner.
- **FAIL:** có quyền thừa hoặc đường escalation trái policy; cần remediation.
- **UNKNOWN:** thiếu quyền đọc cluster bindings, IdP groups, external authorizer, audit coverage hoặc impersonation permission. Ghi owner/deadline và biện pháp giảm rủi ro tạm thời.

Không báo “toàn cluster least privilege” nếu chỉ kiểm một namespace. Ghi rõ cluster, namespace, subject, request tuples, time window và nguồn dữ liệu.

## 25. Tài liệu tham khảo chính thức

Các nguồn dưới đây là tài liệu upstream Kubernetes để đối chiếu semantics. Khi review production, chọn trang/version phù hợp cluster distribution, không mặc định mọi phiên bản có cùng defaults hoặc feature flags.

| Nguồn | Nội dung |
| --- | --- |
| [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) | Roles, ClusterRoles, bindings, rules, default roles và aggregation |
| [Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) | Authorization modes, authorizer decisions và request attributes |
| [Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) | Users, groups, ServiceAccounts và authentication |
| [Checking API Access](https://kubernetes.io/docs/reference/access-authn-authz/authorization/#checking-api-access) | SelfSubjectAccessReview, SelfSubjectRulesReview và `kubectl auth can-i` |
| [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, workload creation và privilege escalation risks |
| [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) | ServiceAccount identities và token use |
| [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Admission guardrails bổ trợ RBAC |
| [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policy, levels và event evidence |

### 25.1. Những điểm cần xác nhận theo cluster version

- Built-in `view`, `edit`, `admin` và `system:` rules có thể thay đổi theo release/distribution.
- Aggregated ClusterRoles có thể nhận rules từ labels và controllers.
- API groups/subresources thay đổi khi CRDs/operators được cài.
- API server authorizer modes/order/configuration không giống nhau giữa mọi cluster.
- OIDC group claims/prefixes và webhook authorizers là cấu hình riêng.
- Pod Security Admission labels/modes/exemptions có thể khác giữa namespaces.
- Một số API review responses có thể không liệt kê được toàn bộ grants.
- Cloud federation/identity integrations có semantics riêng của provider.

### 25.2. Cách trích dẫn evidence trong nội bộ

Ghi tên tài liệu, version, cluster build, API object UID/resourceVersion, Git commit hoặc audit event IDs. Không chỉ ghi “theo Kubernetes docs” mà không chỉ ra **quy tắc cụ thể** và phiên bản được dùng. Với authorizer tùy chỉnh, lưu policy revision và owner.

## 26. Kết luận: review quyền theo hành động thực, không theo nhãn Role

Rà soát quyền hiệu lực bắt đầu từ **đúng danh tính và request tuple**, sau đó hợp nhất tất cả Role/ClusterRole rules, RoleBindings/ClusterRoleBindings, group memberships, aggregation labels và authorizers có liên quan. RBAC grants cộng dồn; `view`, `edit`, `admin` hay `cluster-admin` là tên của bộ rules chứ không phải chứng nhận mức an toàn. Những quyền như `create pods`, sửa workload templates, `pods/exec`, đọc Secrets, `bind`, `escalate`, `impersonate`, TokenRequest, CSR approval và `nodes/proxy` có thể tạo đường leo thang gián tiếp, đặc biệt trong namespace đa tenant.

`kubectl auth can-i` là công cụ tốt để kiểm **một hành động cụ thể** dưới đúng identity; `--list`/SelfSubjectRulesReview hữu ích cho inventory nhưng có thể incomplete khi authorizer không enumerate được rules. Vì vậy cần kết hợp API objects, IdP groups, external authorization policies, audit logs, actual workload templates và cloud identity. So sánh **required, granted và observed** giúp thu hẹp quyền mà không vô tình phá các chức năng hiếm hoặc failover.

Trong DevSecOps container security, least privilege của Linux process phải đi cùng least privilege của Kubernetes identity. Một container non-root vẫn có thể dùng token quyền cao; một image đã ký vẫn có thể chạy dưới ServiceAccount thừa quyền; NetworkPolicy không thay RBAC và admission không xóa capability được cấp. Hãy review định kỳ, bảo vệ các đường tạo/sửa workload và quyền quản trị RBAC, phát hiện drift, canary khi thu hẹp và giữ audit evidence.

Mục tiêu cuối cùng là **mỗi workload chỉ được làm điều cần thiết, trên phạm vi cần thiết; mọi quyền nhạy cảm đều có owner, lý do, bằng chứng và vòng đời**, để một container bị compromise không dễ trở thành quyền kiểm soát namespace, cluster hoặc cloud**.

